#!/usr/bin/env python3
"""Enunciati casuali su uno o due angoli indipendenti (capitolo 288), contro un oracolo numerico.

Uso: python3 -I tools/fuzz/fuzz_angles.py MOTORE SEME QUANTI CARTELLA [--checker VERIFICATORE]

Genera disuguaglianze e identita' fra seni, coseni, tangenti e cotangenti di combinazioni di angoli, in R, in un
intervallo, nel triangolo (a + b + c = \\pi) e con ipotesi lineari o no. La costante del confronto viene dal massimo
calcolato qui: sopra il massimo, uguale quando e' raggiunto in un punto notevole, o poco sotto.

L'oracolo non chiama il motore. Valuta la condizione con i numeri in virgola mobile su una griglia, e poi scende dai
punti peggiori: se trova un punto in cui la condizione e' falsa oltre il margine, l'enunciato e' falso.
  BUG      DIMOSTRATO con un punto falso oltre il margine; FALSO con un controesempio che non smentisce l'enunciato;
           un verdetto senza certificato accettato.
  SUSPECT  FALSO mentre l'oracolo non trova punti falsi: il controesempio si rilegge, e vale se smentisce.
  MISS     non deciso.
Con --checker ogni certificato accettato si altera in un punto a caso (un numero cambiato, una riga tolta) e il
verificatore non deve accettarlo: un'alterazione che dimostra ancora lo stesso enunciato e' ammessa solo se cambia
un dato ridondante (un punto di separazione spostato nella stessa cella), e si conta a parte.
"""
import math, os, random, re, subprocess, sys

MARGIN = 1e-7
PI = math.pi


def num(n, d=1):
    """Il razionale n/d in LaTeX, ridotto."""
    g = math.gcd(n, d)
    n, d = n // g, d // g
    return str(n) if d == 1 else ('-' if n < 0 else '') + '\\frac{%d}{%d}' % (abs(n), d)


class Term:
    """Un'espressione: il suo LaTeX e la sua funzione numerica di un dizionario di lettere (None: non definita)."""

    def __init__(self, tex, f, atom=False):
        self.tex, self.f, self.atom = tex, f, atom

    def wrapped(self):
        return self.tex if self.atom else '(' + self.tex + ')'


def angle(rng, letters, small):
    """Una combinazione lineare delle lettere, con una fase ogni tanto."""
    while True:
        c = [rng.choice([0, 1, 1, 1, -1, 2] if not small else [0, 1, 1, -1]) for _ in letters]
        if any(c):
            break
    half = rng.random() < 0.25
    phase = rng.choice([0] * 6 + [(1, 3), (1, 2), (1, 6), (1, 4), (-1, 3)])
    out = ''
    for k, x in zip(c, letters):
        if k:
            out += ('-' if k < 0 else '+' if out else '') + (str(abs(k)) if abs(k) != 1 else '') + x
    if phase:
        out += ('+' if phase[0] > 0 else '-') + '\\frac{\\pi}{%d}' % phase[1]
    shift = phase[0] * PI / phase[1] if phase else 0.0

    def value(env):
        return (sum(k * env[x] for k, x in zip(c, letters)) + shift) / (2 if half else 1)
    return ('\\frac{%s}{2}' % out if half else out), value


def wave(rng, letters, small, rational):
    """Una funzione goniometrica di un angolo, con una potenza ogni tanto."""
    name = rng.choice(['sin', 'cos'] * 4 + (['tan', 'cot'] if rational else []))
    tex, value = angle(rng, letters, small)
    power = 2 if rng.random() < 0.2 else 1

    def f(env):
        s, c = math.sin(value(env)), math.cos(value(env))
        if name in ('tan', 'cot'):
            top, bottom = (s, c) if name == 'tan' else (c, s)
            if abs(bottom) < 1e-12:
                return None
            v = top / bottom
        else:
            v = s if name == 'sin' else c
        return v ** power
    return Term('\\%s%s(%s)' % (name, '^{2}' if power == 2 else '', tex), f, True)


def combine(op, a, b):
    def f(env):
        x, y = a.f(env), b.f(env)
        if x is None or y is None:
            return None
        return x + y if op == '+' else x - y if op == '-' else x * y
    if op == '*':
        return Term(a.wrapped() + b.wrapped(), f, True)
    return Term(a.tex + ' ' + op + ' ' + (b.tex if b.atom or op == '+' else '(' + b.tex + ')'), f)


def scaled(k, t):
    return t if k == 1 else Term(('-' if k == -1 else str(k)) + t.wrapped(), lambda env: None if t.f(env) is None else k * t.f(env), k > 0)


def expression(rng, letters, small, rational):
    t = None
    for _ in range(rng.choice([1, 2, 2, 3, 3])):
        s = wave(rng, letters, small, rational)
        if rng.random() < 0.25:
            s = combine('*', s, wave(rng, letters, small, rational))
        if rng.random() < 0.12:
            s = Term('|' + s.tex + '|', lambda env, g=s.f: None if g(env) is None else abs(g(env)), True)
        s = scaled(rng.choice([1, 1, 1, 2, 3]), s)
        t = s if t is None else combine(rng.choice('+-'), t, s)
    return t


class Domain:
    """Il dominio: il testo dei quantificatori, l'ipotesi, i punti (due coordinate in [0, 1) ai valori delle lettere)."""

    def __init__(self, rng):
        self.kind = rng.choice(['real', 'real', 'box', 'triangle', 'triangle', 'acute', 'order'])
        self.hypothesis = ''
        if self.kind == 'real':
            self.letters, self.head = ['x', 'y'], '\\forall x, y \\in \\mathbb{R}\\ '
            self.box = [(-PI, PI)] * 2
        elif self.kind in ('box', 'order'):
            n, d = rng.choice([(1, 1), (1, 2), (2, 1), (1, 3)])
            end = '\\pi' if (n, d) == (1, 1) else '2\\pi' if n == 2 else '\\frac{\\pi}{%d}' % d
            closed = rng.random() < 0.5
            self.letters, self.head = ['x', 'y'], '\\forall x, y \\in %s0, %s%s\\ ' % ('[' if closed else '(', end, ']' if closed else ')')
            self.box = [(0.0, n * PI / d)] * 2
            if self.kind == 'order':
                self.hypothesis = 'x < y'
        else:
            end = '\\pi' if self.kind == 'triangle' else '\\frac{\\pi}{2}'
            self.letters, self.head = ['a', 'b', 'c'], '\\forall a, b, c \\in (0, %s)\\ ' % end
            self.hypothesis = 'a + b + c = \\pi'
            top = PI if self.kind == 'triangle' else PI / 2
            self.box = [(0.0, top)] * 2
            self.top = top

    def point(self, s, t):
        """Le lettere, o None fuori dal dominio aperto."""
        p = [lo + (hi - lo) * r for (lo, hi), r in zip(self.box, (s, t))]
        if not (0 < s < 1 and 0 < t < 1):
            return None
        if self.kind == 'order' and not p[0] < p[1]:
            return None
        if len(self.letters) == 3:
            c = PI - p[0] - p[1]
            if not 0 < c < self.top:
                return None
            p.append(c)
        return dict(zip(self.letters, p))


def worst(domain, gap, rng):
    """Il massimo di gap sul dominio: griglia, poi discesa a passi dimezzati dai punti migliori, lontani fra loro."""
    best = []
    n = 40
    for i in range(1, n):
        for j in range(1, n):
            p = domain.point(i / n, j / n)
            v = p and gap(p)
            if v is not None and p:
                best.append((v, i / n, j / n))
    best.sort(reverse=True)
    top, starts = None, []
    for v, s, t in best:
        if all(abs(s - a) + abs(t - b) > 4 / n for a, b in starts):
            starts.append((s, t))
        if len(starts) == 4:
            break
    for s, t in starts:
        v, step, moves = gap(domain.point(s, t)), 1 / n, 0
        while step > 1e-10 and moves < 300:
            moved = False
            moves += 1
            for ds, dt in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)):
                p = domain.point(s + ds * step, t + dt * step)
                w = p and gap(p)
                if p and w is not None and w > v:
                    v, s, t, moved = w, s + ds * step, t + dt * step, True
                    break
            if not moved:
                step /= 2
        if top is None or v > top[0]:
            top = (v, s, t)
    return top


NICE = [(num(n, d), n / d) for d in (1, 2, 3, 4, 8) for n in range(-6 * d, 6 * d + 1) if math.gcd(n, d) == 1 or d == 1]
NICE += [('%s\\sqrt{%d}' % ('' if a == 1 else num(a, b) if b > 1 else str(a), r), a / b * math.sqrt(r)) for r in (2, 3) for b in (1, 2, 4, 8) for a in range(1, 13) if math.gcd(a, b) == 1]


def statement(rng):
    """Un enunciato: testo, dominio, la funzione che deve restare < 0 (o <= 0) e il confronto."""
    while True:
        domain = Domain(rng)
        rational = domain.kind in ('triangle', 'acute') and rng.random() < 0.3
        left = expression(rng, domain.letters, domain.kind != 'real' or rng.random() < 0.7, rational)
        top = worst(domain, left.f, rng)
        if not top or abs(top[0]) > 40:
            continue
        strict = rng.random() < 0.3
        sign = '<' if strict else '\\le'
        bound = top[0]
        near = [x for x in NICE if abs(x[1] - bound) < 1e-6]
        if near and rng.random() < 0.7:
            tex, value = near[0]
        else:
            d = rng.choice([1, 2, 5, 10, 100])
            value = math.ceil(bound * d) + rng.choice([0, 0, 0, -1])
            tex, value = num(value, d), value / d
        body = '%s %s %s' % (left.tex, sign, tex)
        extra = ''
        hypotheses = [domain.hypothesis] if domain.hypothesis else []
        condition = None
        if rng.random() < 0.15:
            h = wave(rng, domain.letters, True, False)
            hypotheses.append('%s > 0' % h.tex)
            condition = h.f
        if hypotheses:
            extra = ' \\land '.join(hypotheses) + ' \\implies '

        def gap(env, left=left, value=value, condition=condition):
            if condition and not condition(env) > 1e-9:
                return None
            v = left.f(env)
            return 1e9 if v is None and condition is None else None if v is None else v - value
        if condition:
            top = worst(domain, gap, rng)
            if not top:
                continue
            bound = top[0] + value
        return domain.head + '(' + extra + body + ')', domain, gap, strict, bound - value


def number(text, pos=0):
    """Il valore di una somma di multipli di \\pi e di arcotangenti, scritta dal motore."""
    s = text.replace(' ', '')

    def braces(i):
        depth, j = 0, i
        while True:
            depth += (s[j] == '{') - (s[j] == '}')
            j += 1
            if not depth:
                return s[i + 1:j - 1], j

    def part(u):
        return number(u)
    total, i, sign = 0.0, 0, 1
    while i < len(s):
        if s[i] in '+-':
            sign = -1 if s[i] == '-' else 1
            i += 1
            continue
        value, start = 1.0, i
        while i < len(s) and s[i] not in '+-':
            if s[i].isdigit():
                j = i
                while j < len(s) and s[j].isdigit():
                    j += 1
                value *= int(s[i:j])
                i = j
            elif s.startswith('\\frac', i):
                a, i = braces(i + 5)
                b, i = braces(i)
                value *= part(a) / part(b)
            elif s.startswith('\\sqrt', i):
                a, i = braces(i + 5)
                value *= math.sqrt(part(a))
            elif s.startswith('\\pi', i):
                value *= PI
                i += 3
            elif s.startswith('\\arctan\\left(', i):
                depth, j = 1, i + 13
                while depth:
                    if s.startswith('\\left(', j):
                        depth += 1
                        j += 6
                    elif s.startswith('\\right)', j):
                        depth -= 1
                        j += 7
                    else:
                        j += 1
                value *= math.atan(part(s[i + 13:j - 7]))
                i = j
            elif s.startswith('\\cdot', i):
                i += 5
            else:
                raise ValueError(s[start:])
        total += sign * value
        sign = 1
    return total


def counterexample(answer, domain, gap, strict):
    """Ritorna 1 se il punto scritto smentisce, 0 se no, None se non si legge (un altro metodo lo scrive in altro modo)."""
    m = re.search(r'counterexample (.*?)(?: \(Greek|; certificate)', answer)
    if not m:
        return None
    env = {}
    try:
        for piece in re.split(r'[;,] (?=[a-z] = )', m.group(1)):
            name, value = piece.split(' = ', 1)
            env[name.strip()] = number(value) if '\\' in value or '/' not in value else float(value.split('/')[0]) / float(value.split('/')[1])
        if set(env) != set(domain.letters):
            return None
    except (ValueError, IndexError):
        return None
    v = gap(env)
    return 1 if v is not None and (v > -1e-9 if strict else v > 1e-9) else 0


def altered(rng, text):
    """Una copia alterata del certificato: un intero cambiato o una riga tolta, dopo la sorgente."""
    lines = text.split('\n')
    first = next(i for i, l in enumerate(lines) if l.startswith('answer')) + 1
    body = [i for i in range(first, len(lines)) if lines[i].strip() and lines[i] != 'end']
    i = rng.choice(body)
    if rng.random() < 0.25:
        return '\n'.join(lines[:i] + lines[i + 1:]), 'dropped ' + lines[i]
    words = lines[i].split(' ')
    places = [k for k, w in enumerate(words) if re.fullmatch(r'-?\d+', w)]
    if not places:
        return None, ''
    k = rng.choice(places)
    words[k] = str(int(words[k]) + rng.choice([-2, -1, 1, 2]))
    return '\n'.join(lines[:i] + [' '.join(words)] + lines[i + 1:]), lines[i] + ' -> ' + ' '.join(words)


def main():
    arguments = [a for a in sys.argv[1:]]
    checker = None
    if '--checker' in arguments:
        k = arguments.index('--checker')
        checker = os.path.abspath(arguments[k + 1])
        del arguments[k:k + 2]
    engine, seed, count, folder = os.path.abspath(arguments[0]), int(arguments[1]), int(arguments[2]), os.path.abspath(arguments[3])
    os.makedirs(folder, exist_ok=True)
    rng = random.Random(seed)
    tally = {}

    def add(k):
        tally[k] = tally.get(k, 0) + 1
    for i in range(count):
        tex, domain, gap, strict, margin = statement(rng)
        name = os.path.join(folder, 's%d_%d' % (seed, i))
        with open(name + '.tex', 'w') as f:
            f.write('\\begin{enumerate}\n\\item $\\displaystyle ' + tex + '$\n\\end{enumerate}\n')
        try:
            p = subprocess.run([engine, '--certificates', name + '.cert', name + '.tex'], capture_output=True, text=True, timeout=300, cwd=folder)
            answer = next((l.strip()[3:] for l in p.stdout.split('\n') if l.strip().startswith('1. ')), 'CRASH')
        except subprocess.TimeoutExpired:
            answer = 'TIMEOUT'
        verdict = answer.split(' ')[0].rstrip(':')
        cells = 'half-angle plane' in answer or (os.path.exists(name + '.cert') and 'angle-cells' in open(name + '.cert').read(200))
        add('statements')
        bug = None
        if verdict in ('PROVED', 'FALSE') and 'certificate checked' not in answer:
            add('without certificate')
        if 'rejected' in answer or verdict == 'CRASH':
            bug = 'rejected certificate or crash'
        elif verdict == 'PROVED':
            add('proved' + (' by cells' if cells else ''))
            if margin > MARGIN:
                bug = 'proved, but false by %g' % margin
        elif verdict == 'FALSE':
            add('false' + (' by cells' if cells else ''))
            good = counterexample(answer, domain, gap, strict)
            if good == 0:
                bug = 'the written counterexample does not refute'
            elif good is None and margin < -MARGIN:
                bug = 'false, but the oracle finds no false point (margin %g)' % margin
            elif good is None and margin < MARGIN:
                print('SUSPECT', tex, '|', answer[:200], flush=True)
                add('suspect')
        else:
            add('undecided')
            print('MISS margin %.3g' % margin, tex, '|', answer[:120], flush=True)
        if bug:
            add('BUG')
            print('BUG', bug, '|', tex, '|', answer[:300], flush=True)
        if checker and cells and verdict in ('PROVED', 'FALSE'):
            text = open(name + '.cert').read()
            for _ in range(4):
                changed, what = altered(rng, text)
                if changed is None or changed == text:
                    continue
                with open(name + '.bad', 'w') as f:
                    f.write(changed)
                p = subprocess.run([checker, name + '.bad'], capture_output=True, text=True, timeout=300)
                add('altered')
                if p.returncode == 0 and '1. ACCEPTED' in p.stdout:
                    # Un punto spostato nella stessa cella, o un punto in piu', dimostra ancora lo stesso enunciato.
                    add('altered and still a proof')
                    print('REDUNDANT', what[:160], '|', tex, flush=True)
            if os.path.exists(name + '.bad'):
                os.remove(name + '.bad')
        if not bug:
            for e in ('.tex', '.cert'):
                if os.path.exists(name + e):
                    os.remove(name + e)
    print('seed', seed, ', '.join('%s %d' % x for x in sorted(tally.items())))


if __name__ == '__main__':
    main()
