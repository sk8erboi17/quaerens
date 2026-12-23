#!/usr/bin/env python3
"""Fuzzing differenziale degli integrali doppi e tripli su insiemi qualunque
(capitolo 110 di main.c: cambiamenti di variabili e sezioni).

Uso: python3 -I fuzz_change_of_variables.py <mathresearcher> <seme> <quanti> <cartella di lavoro> [<verificatore>]

Genera a caso problemi della famiglia del capitolo 110, mai visti dal
programma: insiemi del piano e dello spazio descritti da disuguaglianze
(cerchi, corone, ellissi con centro e semiassi qualsiasi, semipiani,
parabole; palle, cilindri, coni, paraboloidi, piani), con un'integranda
polinomiale o radiale. Per ognuno scrive la richiesta \\int_{D} f (senza
valore) e un enunciato falso \\int_{D} f = q, con q razionale vicino al
valore vero ma diverso.

L'oracolo integra numericamente, senza il programma e senza cambiamenti di
variabili: in coordinate cartesiane, lettera per lettera, trova le sezioni
dell'insieme cercando i cambi di segno di ogni condizione su una griglia e
raffinandoli per bisezione, e integra ogni intervallo con Gauss-Legendre.
Il valore esatto scritto dal programma si legge con un piccolo lettore di
LaTeX e si confronta con quello dell'oracolo.

Con il <verificatore> si rileggono anche i certificati set-integral (capitolo
530 di checker.c), e se ne falsificano le copie: un valore spostato, una
integranda aumentata di 1/7 (l'insieme ha misura positiva), una riga del corpo
tolta, un numero del corpo cambiato, una cella in dichiarata out. Le ultime tre
cambiano la prova e non la tesi: per renderle false la tesi si sposta con loro.

BUG: il programma risolve con un valore lontano da quello dell'oracolo
(oltre 5e-3 relativo), o dimostra l'enunciato falso; il verificatore rifiuta un
certificato del programma, o ne accetta uno falsificato.
SUSPECT: l'oracolo non è stabile (due griglie differiscono oltre 1e-3
relativo), o il valore è vicino alla tolleranza.
Stampa, per famiglia, quanti problemi il programma decide.
"""
import math
import random
import re
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

# ---------------------------------------------------------------------------
# Lettore del LaTeX dei valori (frazioni, radici, pi greco, logaritmi,
# arcotangenti, potenze, prodotti impliciti).


class Reader:
    def __init__(self, text):
        text = text.replace('\\left', '').replace('\\right', '').replace('\\,', ' ').replace('\\cdot', '*')
        text = text.replace('\\displaystyle', '')
        self.t = re.findall(r'\\[a-zA-Z]+|\d+\.\d+|\d+|[a-zA-Z]|[{}()\[\]^+\-*/|]', text)
        self.i = 0

    def peek(self):
        return self.t[self.i] if self.i < len(self.t) else None

    def take(self, want=None):
        tok = self.peek()
        if want is not None and tok != want:
            raise ValueError('expected %s, found %s' % (want, tok))
        self.i += 1
        return tok

    def expr(self):
        value = self.term()
        while self.peek() in ('+', '-'):
            sign = self.take()
            right = self.term()
            value = value + right if sign == '+' else value - right
        return value

    def term(self):
        if self.peek() == '-':
            self.take()
            return -self.term()
        value = self.factor()
        while True:
            tok = self.peek()
            if tok == '*':
                self.take()
                value *= self.factor()
            elif tok == '/':
                self.take()
                value /= self.factor()
            elif tok is not None and tok not in ('+', '-', ')', '}', ']', '|', '^'):
                value *= self.factor()
            else:
                return value

    def group(self):
        self.take('{')
        value = self.expr()
        self.take('}')
        return value

    def atom(self):
        tok = self.take()
        if tok == '(':
            value = self.expr()
            self.take(')')
            return value
        if tok == '{':
            value = self.expr()
            self.take('}')
            return value
        if tok == '|':
            value = abs(self.expr())
            self.take('|')
            return value
        if re.fullmatch(r'\d+(\.\d+)?', tok):
            return float(tok)
        if tok == '\\pi':
            return math.pi
        if tok == 'e':
            return math.e
        if tok == '\\frac':
            a = self.group()
            return a / self.group()
        if tok == '\\sqrt':
            index = 2.0
            if self.peek() == '[':
                self.take('[')
                index = self.expr()
                self.take(']')
            value = self.group()
            return math.copysign(abs(value) ** (1 / index), value)
        functions = {'\\ln': math.log, '\\log': math.log10, '\\arctan': math.atan, '\\sin': math.sin, '\\cos': math.cos,
                     '\\tan': math.tan, '\\arcsin': math.asin, '\\arccos': math.acos}
        if tok in functions:
            power = None
            if self.peek() == '^':
                self.take()
                power = self.group() if self.peek() == '{' else float(self.take())
            argument = self.factor()
            value = functions[tok](argument)
            return value ** power if power is not None else value
        raise ValueError('unknown token %s' % tok)

    def factor(self):
        value = self.atom()
        while self.peek() == '^':
            self.take()
            exponent = self.group() if self.peek() == '{' else float(self.take())
            value = value ** exponent
        return value


def latex_value(text):
    reader = Reader(text)
    value = reader.expr()
    if reader.peek() is not None:
        raise ValueError('text left: %s' % reader.t[reader.i:])
    return value


# ---------------------------------------------------------------------------
# L'oracolo: integrazione cartesiana per sezioni, con Gauss-Legendre.

def gauss_nodes(n):
    """Nodi e pesi di Gauss-Legendre su [-1, 1], con il metodo di Newton."""
    nodes, weights = [], []
    for i in range(1, n + 1):
        x = math.cos(math.pi * (i - 0.25) / (n + 0.5))
        for _ in range(100):
            p0, p1 = 1.0, x
            for k in range(2, n + 1):
                p0, p1 = p1, ((2 * k - 1) * x * p1 - (k - 1) * p0) / k
            dp = n * (x * p1 - p0) / (x * x - 1)
            step = p1 / dp
            x -= step
            if abs(step) < 1e-15:
                break
        nodes.append(x)
        weights.append(2 / ((1 - x * x) * dp * dp))
    return nodes, weights


NODES, WEIGHTS = gauss_nodes(12)


def intervals(conditions, low, high, grid):
    """Gli intervalli di [low, high] dove tutte le funzioni di conditions
    sono positive: cambi di segno su una griglia, raffinati per bisezione."""
    def inside(t):
        try:
            return all(c(t) > 0 for c in conditions)
        except (ValueError, ZeroDivisionError, OverflowError):
            return False
    points = [low + (high - low) * k / grid for k in range(grid + 1)]
    flags = [inside(p) for p in points]
    out, start = [], None
    for k in range(grid + 1):
        if flags[k] and start is None:
            if k == 0:
                start = points[0]
            else:
                a, b = points[k - 1], points[k]
                for _ in range(60):
                    m = (a + b) / 2
                    if inside(m):
                        b = m
                    else:
                        a = m
                start = b
        if not flags[k] and start is not None:
            a, b = points[k - 1], points[k]
            for _ in range(60):
                m = (a + b) / 2
                if inside(m):
                    a = m
                else:
                    b = m
            out.append((start, a))
            start = None
    if start is not None:
        out.append((start, points[-1]))
    return out


def integrate_line(g, pieces, splits=4):
    """\\int g sugli intervalli pieces, ognuno in splits parti; in ogni parte
    x = m - h \\cos\\theta, che toglie le singolarità a radice quadrata
    agli estremi (dove una sezione nasce o muore)."""
    total = 0.0
    for a, b in pieces:
        for s in range(splits):
            lo, hi = a + (b - a) * s / splits, a + (b - a) * (s + 1) / splits
            half, mid = (hi - lo) / 2, (hi + lo) / 2
            for x, w in zip(NODES, WEIGHTS):
                theta = math.pi / 2 * (1 + x)
                total += math.pi / 2 * w * half * math.sin(theta) * g(mid - half * math.cos(theta))
    return total


def composite(g, low, high, parts):
    """Gauss-Legendre composta su [low, high], in parts pezzi uguali."""
    return integrate_line(g, [(low, high)], parts)


def oracle(problem, grid):
    """L'integrale numerico di problem: lettere, scatola, condizioni (funzioni
    positive dentro l'insieme) e integranda, tutte come funzioni Python. La
    lettera più interna va per sezioni (intervalli esatti a meno della
    bisezione); le altre con Gauss-Legendre composta, perché l'integrale di
    una sezione è una funzione continua delle lettere esterne."""
    box, conds, f = problem['box'], problem['conditions'], problem['f']
    if problem['letters'] == 2:
        (x0, x1), (y0, y1) = box

        def column(x):
            pieces = intervals([lambda y, c=c: c(x, y) for c in conds], y0, y1, grid)
            return integrate_line(lambda y: f(x, y), pieces, 2)
        return composite(column, x0, x1, 4 * grid)
    (x0, x1), (y0, y1), (z0, z1) = box
    g3 = max(grid // 3, 16)

    def highest(h, low, high, points):
        """Il massimo di h su [low, high]: una griglia, poi la sezione aurea
        intorno al punto migliore."""
        grid_points = [low + (high - low) * k / points for k in range(points + 1)]
        best = max(range(points + 1), key=lambda k: h(grid_points[k]))
        a, b = grid_points[max(best - 1, 0)], grid_points[min(best + 1, points)]
        for _ in range(40):
            m1, m2 = b - (b - a) * 0.618, a + (b - a) * 0.618
            if h(m1) < h(m2):
                a = m1
            else:
                b = m2
        return max(h(grid_points[best]), h((a + b) / 2))

    def margin(x, y, z):
        try:
            return min(c(x, y, z) for c in conds)
        except (ValueError, ZeroDivisionError, OverflowError):
            return -1.0

    def zs(x, y):
        found = intervals([lambda z, c=c: c(x, y, z) for c in conds], z0, z1, 2 * g3)
        if found:
            return found
        # Una sezione più stretta della griglia: intorno al massimo del
        # margine, se è positivo, per bisezione dai due lati.
        grid_points = [z0 + (z1 - z0) * k / (2 * g3) for k in range(2 * g3 + 1)]
        best = max(range(len(grid_points)), key=lambda k: margin(x, y, grid_points[k]))
        a, b = grid_points[max(best - 1, 0)], grid_points[min(best + 1, 2 * g3)]
        for _ in range(60):
            m1, m2 = b - (b - a) * 0.618, a + (b - a) * 0.618
            if margin(x, y, m1) < margin(x, y, m2):
                a = m1
            else:
                b = m2
        top = (a + b) / 2
        if margin(x, y, top) <= 0:
            return []
        ends = []
        for outside in (grid_points[max(best - 1, 0)], grid_points[min(best + 1, 2 * g3)]):
            inner, outer = top, outside
            for _ in range(60):
                m = (inner + outer) / 2
                if margin(x, y, m) > 0:
                    inner = m
                else:
                    outer = m
            ends.append(inner)
        return [(min(ends), max(ends))]

    def column_margin(x, y):
        return highest(lambda z: margin(x, y, z), z0, z1, 2 * g3)

    def slab(x):
        ys = intervals([lambda y: column_margin(x, y)], y0, y1, g3)
        return integrate_line(lambda y: integrate_line(lambda z: f(x, y, z), zs(x, y), 1), ys, 2)

    def somewhere(x):
        return highest(lambda y: column_margin(x, y), y0, y1, g3)
    return integrate_line(slab, intervals([somewhere], x0, x1, g3), 3)


# ---------------------------------------------------------------------------
# I generatori: ogni famiglia dà il LaTeX dell'insieme e dell'integranda, e
# le stesse cose come funzioni per l'oracolo.

def frac_tex(q):
    q = Fraction(q)
    if q.denominator == 1:
        return str(q.numerator)
    sign = '-' if q < 0 else ''
    return '%s\\frac{%d}{%d}' % (sign, abs(q.numerator), q.denominator)


def shifted(letter, c):
    """(x - c) in LaTeX."""
    if c == 0:
        return letter
    return '(%s %s %s)' % (letter, '-' if c > 0 else '+', frac_tex(abs(c)))


def poly2(rng, letters):
    """Un polinomio di grado al più 2 a coefficienti interi piccoli."""
    terms, funcs = [], []
    monomials = [()] + [(l,) for l in range(len(letters))] + [(a, b) for a in range(len(letters)) for b in range(a, len(letters))]
    for mono in rng.sample(monomials, rng.randint(1, 3)):
        c = rng.choice([-2, -1, 1, 2, 3])
        names = ''.join(letters[i] for i in mono)
        tex = names.replace('xx', 'x^{2}').replace('yy', 'y^{2}').replace('zz', 'z^{2}')
        terms.append(('%d' % c if not names else ('' if c == 1 else '-' if c == -1 else '%d' % c) + tex))
        funcs.append((c, mono))
    text = ' + '.join(terms).replace('+ -', '- ')
    return text, lambda *v: sum(c * math.prod(v[i] for i in mono) for c, mono in funcs)


def family_annulus(rng):
    """Corona ellittica (o cerchio) con centro e semiassi a caso, tagliata da
    semipiani per il centro: coordinate polari affini."""
    h, k = Fraction(rng.randint(-2, 2), rng.choice([1, 2])), Fraction(rng.randint(-2, 2), rng.choice([1, 2]))
    a, b = rng.choice([1, 2, 3]), rng.choice([1, 2, 3])
    r1, r2 = rng.choice([0, 1]), rng.choice([2, 3])
    quad = '%s%s^{2} + %s%s^{2}' % ('' if a == 1 else '%d ' % a, shifted('x', h), '' if b == 1 else '%d ' % b, shifted('y', k))
    conds_tex = ['%s < %d' % (quad, r2 * r2)]
    q = lambda x, y: a * (x - h) ** 2 + b * (y - k) ** 2
    conds = [lambda x, y: r2 * r2 - q(x, y)]
    if r1:
        conds_tex.insert(0, '%d < %s' % (r1 * r1, quad))
        conds.append(lambda x, y: q(x, y) - r1 * r1)
    for letter, centre, index in (('x', h, 0), ('y', k, 1)):
        if rng.random() < 0.4:
            side = rng.choice([1, -1])
            conds_tex.append('%s %s %s' % (letter, '>' if side > 0 else '<', frac_tex(centre)))
            conds.append(lambda x, y, s=side, c=centre, i=index: s * ((x, y)[i] - c))
    f_tex, f = poly2(rng, 'xy')
    span = r2 / math.sqrt(min(a, b)) + 1
    box = ((float(h) - span, float(h) + span), (float(k) - span, float(k) + span))
    return 2, ' \\land '.join(conds_tex), f_tex, conds, f, box


def family_disk_line(rng):
    """Un cerchio tagliato da una retta qualunque, o una parabola: sezioni
    cartesiane con radici negli estremi."""
    R = rng.choice([1, 2, 3])
    m, c = rng.choice([-1, 0, 1, 2]), Fraction(rng.randint(-2, 2), 2)
    conds_tex = ['x^{2} + y^{2} < %d' % (R * R)]
    conds = [lambda x, y: R * R - x * x - y * y]
    if rng.random() < 0.5:
        conds_tex.append('y > %s' % ('%s%s' % ('' if m in (0,) else ('x' if m == 1 else '-x' if m == -1 else '%dx' % m), ('' if c == 0 else (' + ' if c > 0 or m == 0 else ' - ') + frac_tex(abs(c)) if m else frac_tex(c))) or '0'))
        conds.append(lambda x, y: y - (m * x + float(c)))
    else:
        conds_tex.append('y > x^{2} - %d' % R)
        conds.append(lambda x, y: y - (x * x - R))
    f_tex, f = poly2(rng, 'xy')
    box = ((-R - 1, R + 1), (-R - 1, R + 1))
    return 2, ' \\land '.join(conds_tex), f_tex, conds, f, box


def family_solid(rng):
    """Solidi di rotazione intorno a z: palla, cilindro, cono, paraboloide,
    tagliati da piani orizzontali."""
    kind = rng.choice(['ball', 'cone', 'paraboloid', 'cylinder'])
    H = rng.choice([1, 2])
    if kind == 'ball':
        conds_tex = ['x^{2} + y^{2} + z^{2} < %d' % (H * H)]
        conds = [lambda x, y, z: H * H - x * x - y * y - z * z]
        if rng.random() < 0.5:
            conds_tex.append('z > 0')
            conds.append(lambda x, y, z: z)
    elif kind == 'cone':
        conds_tex = ['\\sqrt{x^{2} + y^{2}} < z', 'z < %d' % H]
        conds = [lambda x, y, z: z - math.sqrt(x * x + y * y), lambda x, y, z: H - z]
    elif kind == 'paraboloid':
        conds_tex = ['x^{2} + y^{2} < z', 'z < %d' % H]
        conds = [lambda x, y, z: z - x * x - y * y, lambda x, y, z: H - z]
    else:
        conds_tex = ['x^{2} + y^{2} < %d' % H, '0 < z', 'z < %d' % (H + 1)]
        conds = [lambda x, y, z: H - x * x - y * y, lambda x, y, z: z, lambda x, y, z: H + 1 - z]
    f_tex, f = poly2(rng, 'xyz')
    box = ((-H - 1, H + 1), (-H - 1, H + 1), (-H - 1, H + 2))
    return 3, ' \\land '.join(conds_tex), f_tex, conds, f, box


FAMILIES = [('annulus', family_annulus), ('disk_line', family_disk_line), ('solid', family_solid)]


def statement(letters, conds_tex, f_tex, value=None):
    space = '(x, y) \\in \\mathbb{R}^{2}' if letters == 2 else '(x, y, z) \\in \\mathbb{R}^{3}'
    ds = '\\, dx \\, dy' if letters == 2 else '\\, dx \\, dy \\, dz'
    text = '\\int_{\\{%s \\mid %s\\}} (%s) %s' % (space, conds_tex, f_tex, ds)
    return text + (' = %s' % value if value is not None else '')


# ---------------------------------------------------------------------------
# I certificati e le loro falsificazioni.

def set_integral_blocks(text):
    """I certificati set-integral contenuti in text."""
    return re.findall(r'(?m)^certificate set-integral\n(?:.*\n)*?end\n', text)


def field(block, name, change):
    """block con il testo esadecimale del campo name passato a change."""
    found = re.search(r'(?m)^%s \d+ ([0-9a-f]+)$' % name, block)
    if not found:
        return None
    new = change(bytes.fromhex(found.group(1)).decode())
    if new is None:
        return None
    data = new.encode()
    return block[:found.start()] + '%s %d %s' % (name, len(data), data.hex()) + block[found.end():]


def moved(block, gap):
    """La stessa prova con una tesi falsa: la risposta, o il valore scritto
    nell'enunciato, spostati di gap. Una confutazione dice che il valore scritto è
    sbagliato, e spostarlo di solito la lascia vera: lì si dice che è giusto, senza i
    numeri dei parametri che lo smentivano. Sotto \\forall il valore finisce prima
    dell'ultima parentesi."""
    shift = lambda a: '%s + %s' % (a, gap)
    if '\nresult false\n' in block:
        return re.sub(r'\n(at .*\n)?result false\n', '\nresult true\n', block)
    if '\nanswer ' in block:
        return field(block, 'answer', shift)
    return field(block, 'source', lambda s: None if ' = ' not in s else shift(s[:-1]) + ')' if '\\forall' in s else shift(s))


def forgeries(rng, block):
    """Copie di block con una tesi falsa."""
    out = [moved(block, '\\frac{1}{7}'), moved(block, '\\frac{1}{1000000}')]
    if '\nresult true\n' in block:
        out.append(block.replace('\nresult true\n', '\nresult false\n'))
    out.append(field(block, 'source', lambda s: re.sub(r'\}\} \((.*?)\) \\,', lambda m: '}} (%s + \\frac{1}{7}) \\,' % m.group(1), s, count=1)))
    false = moved(block, '\\frac{1}{7}')
    if false:
        lines = false.split('\n')
        body = [i for i, l in enumerate(lines) if l and not re.match('certificate|version|source|answer|result|end', l)]
        for _ in range(6):
            i, now = rng.choice(body), list(lines)
            kind = rng.randrange(4)
            numbers = list(re.finditer(r'(?<![\w.])\d+', now[i]))
            if kind == 0:
                del now[i]
            elif kind == 1 and numbers:
                m = rng.choice(numbers)
                now[i] = now[i][:m.start()] + str(int(m.group()) + rng.choice([1, 2])) + now[i][m.end():]
            elif kind == 2:
                now.insert(i, rng.choice([lines[j] for j in body]))
            else:
                # L'ultimo valore, spostato quanto la tesi.
                last = max((j for j in body if lines[j].startswith('value ')), default=None)
                if last is None:
                    continue
                now[last] = 'value (+ %s (/ 1 7))' % lines[last][6:]
            out.append('\n'.join(now))
    return [f for f in out if f and f != block]


def verdicts(checker, path, blocks):
    """Per ogni certificato di blocks, 1 se il verificatore lo accetta. Uno per
    file: un corpo rotto non deve nascondere quello dopo."""
    accepted = []
    for block in blocks:
        path.write_text(block)
        said = subprocess.run([checker, str(path)], capture_output=True, text=True, timeout=300).stdout
        accepted.append(bool(re.search(r'(?m)^\s*1\. ACCEPTED', said)))
    return accepted


def replay(rng, checker, saved, also=lambda block: []):
    """Rilegge con il verificatore i certificati set-integral del file saved, e ne prova le
    falsificazioni, con quelle di also. Scrive le righe BUG e ritorna quanti ne ha
    riletti, quanti accettati, quante falsificazioni, e quante accettate."""
    count = [0, 0, 0, 0]
    one = saved.with_suffix('.one')
    for n, block in enumerate(set_integral_blocks(saved.read_text()) if saved.exists() else []):
        false = forgeries(rng, block) + [f for f in also(block) if f]
        good, bad = verdicts(checker, one, [block])[0], verdicts(checker, one, false)
        count = [c + d for c, d in zip(count, (1, good, len(false), sum(bad)))]
        if not good:
            print('BUG the checker refuses certificate %d of the program: %s' % (n + 1, saved))
        for k, accepted in enumerate(bad):
            if accepted:
                kept = saved.with_suffix('.forged_%d_%d' % (n, k))
                kept.write_text(false[k])
                print('BUG forged certificate accepted: %s' % kept)
    return count


def main():
    program, seed, count, work = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), Path(sys.argv[4])
    checker = sys.argv[5] if len(sys.argv) > 5 else None
    replayed = [0, 0, 0, 0]
    work.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)
    tally = {}
    for n in range(count):
        name, family = FAMILIES[n % len(FAMILIES)]
        letters, conds_tex, f_tex, conds, f, box = family(rng)
        problem = {'letters': letters, 'box': box, 'conditions': conds, 'f': f}
        coarse, fine = oracle(problem, 64 if letters == 2 else 48), oracle(problem, 128 if letters == 2 else 72)
        if abs(coarse - fine) > 1e-3 * (1 + abs(fine)):
            print('SUSPECT oracle unstable %r %r: %s' % (coarse, fine, statement(letters, conds_tex, f_tex)))
            continue
        true = fine
        wrong = Fraction(round(true * 64), 64) + Fraction(1, 7)
        path = work / ('cv_%d_%d.tex' % (seed, n))
        path.write_text('\\begin{enumerate}\n\\item $\\displaystyle %s$\n\\item $\\displaystyle %s$\n\\end{enumerate}\n' %
                        (statement(letters, conds_tex, f_tex), statement(letters, conds_tex, f_tex, frac_tex(wrong))))
        saved = path.with_suffix('.cert')
        saved.unlink(missing_ok=True)
        try:
            out = subprocess.run([program, '--certificates', str(saved), str(path)], capture_output=True, text=True, timeout=300).stdout
        except subprocess.TimeoutExpired:
            print('TIMEOUT %s' % path)
            continue
        lines = [l for l in out.splitlines() if re.match(r'\s*\d+\. ', l)]
        solved = [l for l in lines if l.strip().startswith('1. SOLVED')]
        stats = tally.setdefault(name, [0, 0, 0, 0])
        stats[0] += 1
        stats[3] += len(set_integral_blocks(saved.read_text())) if saved.exists() else 0
        if checker:
            replayed = [a + b for a, b in zip(replayed, replay(rng, checker, saved))]
        if solved:
            text = solved[0].rsplit(': ', 1)[1]
            try:
                value = latex_value(text)
            except (ValueError, IndexError, ZeroDivisionError, OverflowError) as error:
                print('SUSPECT unreadable value %r (%s) in %s' % (text, error, path))
                continue
            gap = abs(value - true) / (1 + abs(true))
            if gap > 5e-3:
                print('BUG solved %r, oracle %r: %s' % (value, true, path))
            elif gap > 1e-3:
                print('SUSPECT solved %r, oracle %r (near the tolerance): %s' % (value, true, path))
            else:
                stats[1] += 1
        if len(lines) > 1 and lines[1].strip().startswith('2. PROVED'):
            print('BUG proved the false value %s: %s' % (frac_tex(wrong), path))
        elif len(lines) > 1 and lines[1].strip().startswith('2. FALSE'):
            stats[2] += 1
    for name, (total, decided, refuted, certified) in tally.items():
        print('%s: %d problems, %d solved with the right value, %d false statements refuted, %d certificates' % (name, total, decided, refuted, certified))
    if checker:
        print('replayed %d certificates, %d accepted; forged %d, %d accepted' % tuple(replayed))


if __name__ == '__main__':
    main()
