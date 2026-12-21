#!/usr/bin/env python3
"""Condizioni goniometriche casuali su un intero (capitoli 289 e 290), contro un oracolo numerico.

Uso: python3 -I tools/fuzz/fuzz_angles_integers.py MOTORE SEME QUANTI CARTELLA [--checker VERIFICATORE] [--tails | --arcs]

Genera richieste {n in A | C}, "per ogni n" ed "esiste n", con C fatta di confronti fra funzioni goniometriche di
p(n)\\pi, (-1)^n, radici, congruenze e confronti lineari. L'oracolo non chiama il motore: valuta la condizione con i
numeri in virgola mobile su tutti gli interi di una finestra più larga di due periodi oltre le soglie; due membri
più vicini di 1e-9 sono uguali, e se una differenza cade fra 1e-11 e 1e-7 l'enunciato si scarta.
  BUG      la risposta scritta, o il verdetto, non concorda con la finestra; un verdetto senza certificato.
  MISS     non deciso.
Con --tails l'intero sta al denominatore, come in sin(pi/n) > 2/n: la condizione non si ripete, e l'oracolo la
valuta con 60 cifre decimali su tutti gli interi fino a 400 e su un campione fino a 20000.
Con --arcs l'incognita è un razionale con angoli multipli di \\pi x, o un intero con angoli multipli di n: la risposta
è un'unione di intervalli con un indice intero k, e l'oracolo la confronta con la condizione sui razionali di una griglia
che contiene gli estremi possibili, oppure sugli interi fra -700 e 700.
Con --checker ogni certificato si falsifica: si cambia la risposta (un resto, un modulo, un estremo, una classe in
meno, il valore di verità) o una costante della sorgente. Se l'oracolo dice che la nuova affermazione è falsa, il
verificatore non deve accettarla.
"""
import decimal, fractions, math, os, random, re, subprocess, sys

PI = math.pi
NEAR, LOW, HIGH = 1e-9, 1e-11, 1e-7


class Unclear(Exception):
    """Una differenza troppo piccola per dire se è zero."""


def number(n, d=1):
    g = math.gcd(n, d)
    n, d = n // g, d // g
    return str(n) if d == 1 else ('-' if n < 0 else '') + '\\frac{%d}{%d}' % (abs(n), d)


def phase(rng):
    """Un argomento p(n)\\pi: il testo e il valore di p(n) come frazione esatta (num, den)."""
    d = rng.choice([1, 2, 3, 4, 5, 6, 6, 8, 10, 12])
    a, b, square = rng.choice([1, 1, 1, 2, 3, 5]), rng.choice([0, 0, 0, 1, -1, 2]), rng.random() < 0.15
    name = 'n^{2}' if square else 'n'
    inside = (str(a) if a > 1 else '') + name + ('' if not b else '%+d' % b)
    text = ('(%s)\\pi' % inside if b else inside + '\\pi') if d == 1 else '\\frac{%s\\pi}{%d}' % ('(%s)' % inside if b else inside, d)
    return text, (lambda n: (a * (n * n if square else n) + b, d)), d


def wave(rng):
    text, value, d = phase(rng)
    name = rng.choice(['sin', 'cos', 'sin', 'cos', 'tan', 'cot'])
    power = rng.choice([1, 1, 1, 2])

    def f(n):
        p, q = value(n)
        p %= 2 * q
        s, c = math.sin(PI * p / q), math.cos(PI * p / q)
        zero_sine, zero_cosine = p % q == 0, 2 * p % q == 0 and p % q != 0
        s, c = 0.0 if zero_sine else s, 0.0 if zero_cosine else c
        if name in ('sin', 'cos'):
            return (s if name == 'sin' else c) ** power
        if (zero_cosine if name == 'tan' else zero_sine):
            return None
        return (s / c if name == 'tan' else c / s) ** power
    return '\\%s%s(%s)' % (name, '^{2}' if power == 2 else '', text), f, 2 * d


def term(rng):
    """Un'espressione periodica: testo, funzione, periodo."""
    text, f, period = wave(rng)
    kind = rng.random()
    if kind < 0.25:
        other, g, p = wave(rng)
        op = rng.choice('+-*')
        period = math.lcm(period, p)
        h = (lambda n, f=f, g=g, op=op: None if f(n) is None or g(n) is None else f(n) + g(n) if op == '+' else f(n) - g(n) if op == '-' else f(n) * g(n))
        return (text + other if op == '*' else text + ' ' + op + ' ' + other), h, period
    if kind < 0.35:
        return '(-1)^{n}' + text, (lambda n, f=f: None if f(n) is None else (-1) ** (n % 2) * f(n)), math.lcm(period, 2)
    if kind < 0.45:
        return '|' + text + '|', (lambda n, f=f: None if f(n) is None else abs(f(n))), period
    if kind < 0.5:
        k = rng.choice([1, 2, 3])
        return '\\frac{1}{%d + %s}' % (k, text), (lambda n, f=f, k=k: None if f(n) is None or abs(k + f(n)) < NEAR else 1 / (k + f(n))), period
    return text, f, period


CONSTANTS = [('0', 0.0)] * 4 + [('1', 1.0), ('-1', -1.0), ('\\frac{1}{2}', .5), ('-\\frac{1}{2}', -.5), ('\\frac{\\sqrt{2}}{2}', math.sqrt(2) / 2),
             ('\\frac{\\sqrt{3}}{2}', math.sqrt(3) / 2), ('\\sqrt{3}', math.sqrt(3)), ('\\frac{\\sqrt{5} - 1}{4}', (math.sqrt(5) - 1) / 4),
             ('\\frac{1 + \\sqrt{5}}{4}', (1 + math.sqrt(5)) / 4), ('\\frac{3}{4}', .75), ('-\\frac{\\sqrt{3}}{2}', -math.sqrt(3) / 2)]
RELATIONS = {'=': lambda s: s == 0, '\\ne': lambda s: s != 0, '<': lambda s: s < 0, '\\le': lambda s: s <= 0, '>': lambda s: s > 0, '\\ge': lambda s: s >= 0}


def compare(a, b, relation):
    if a is None or b is None:
        return False
    gap = a - b
    if LOW < abs(gap) < HIGH:
        raise Unclear
    return RELATIONS[relation](0 if abs(gap) < NEAR else 1 if gap > 0 else -1)


def comparison(rng):
    """Un confronto: testo, predicato, periodo, soglia (o None)."""
    kind = rng.random()
    if kind < 0.12:
        c, d, relation = rng.randrange(-9, 10), rng.choice([1, 1, 1, 2]), rng.choice(['<', '\\le', '>', '\\ge', '\\ne'])
        return 'n %s %s' % (relation, number(c, d)), (lambda n: RELATIONS[relation]((n * d > c) - (n * d < c))), 1, abs(c)
    if kind < 0.2:
        m = rng.choice([2, 3, 4, 5])
        r = rng.randrange(m)
        return 'n \\equiv %d \\pmod{%d}' % (r, m), (lambda n: (n - r) % m == 0), m, 0
    text, f, period = term(rng)
    if rng.random() < 0.15:
        other, g, p = term(rng)
        period = math.lcm(period, p)
    else:
        other, value = rng.choice(CONSTANTS)
        g = lambda n: value
    relation = rng.choice(list(RELATIONS) + ['<', '>', '='])
    return '%s %s %s' % (text, relation, other), (lambda n: compare(f(n), g(n), relation)), period, 0


def condition(rng):
    text, f, period, edge = comparison(rng)
    while 'pi' not in text:
        text, f, period, edge = comparison(rng)
    for _ in range(rng.choice([0, 0, 0, 1, 1, 2])):
        other, g, p, e = comparison(rng)
        op = rng.choice(['\\land', '\\lor', '\\land', '\\lor', '\\implies', '\\iff'])
        table = {'\\land': lambda a, b: a and b, '\\lor': lambda a, b: a or b, '\\implies': lambda a, b: not a or b, '\\iff': lambda a, b: a == b}[op]
        f = lambda n, f=f, g=g, t=table: t(f(n), g(n))
        text, period, edge = '(%s) %s (%s)' % (text, op, other), math.lcm(period, p), max(edge, e)
    if rng.random() < 0.08:
        text, f = '\\lnot(%s)' % text, (lambda n, f=f: not f(n))
    return text, f, period, edge


# --- L'intero al denominatore. I valori sono decimali a 60 cifre: due membri più vicini di 1e-45 sono uguali.
decimal.getcontext().prec = 60
DPI = decimal.Decimal('3.14159265358979323846264338327950288419716939937510582097494459230781640628620899862803482534211706798')
D = decimal.Decimal


def dsin(x):
    """Il seno di x, con la serie di Taylor dopo aver tolto i giri interi."""
    x -= (x / (2 * DPI)).to_integral_value() * 2 * DPI
    term = total = x
    k = 1
    while abs(term) > D(10) ** -62:
        term = -term * x * x / ((k + 1) * (k + 2))
        total += term
        k += 2
    return total


def small_angle(rng):
    """Un angolo con n al denominatore: testo e valore."""
    a, b, c = rng.choice([1, 1, 1, 2, 3]), rng.choice([1, 1, 1, 2]), rng.choice([0, 0, 0, 1, 2])
    below = ('' if b == 1 else str(b)) + 'n' + ('' if not c else ' + %d' % c)
    kind = rng.random()
    if kind < 0.45:
        return '\\frac{%s\\pi}{%s}' % ('' if a == 1 else a, below), lambda n: a * DPI / (b * n + c)
    if kind < 0.85:
        return '\\frac{%d}{%s}' % (a, below), lambda n: D(a) / (b * n + c)
    return '\\frac{n\\pi}{%s + %d}' % ('' .join(('' if b == 1 else str(b), 'n')), c + 1), lambda n: n * DPI / (b * n + c + 1)


def guarded(f, n):
    """f(n), o None dove un divisore è nullo o un termine non è definito."""
    try:
        return f(n)
    except (decimal.DivisionByZero, decimal.InvalidOperation, ZeroDivisionError):
        return None


def tail_comparison(rng):
    """Un confronto con n al denominatore: testo e predicato."""
    text, angle = small_angle(rng)
    name = rng.choice(['sin', 'sin', 'cos', 'tan'])

    def wave(n):
        s, c = dsin(angle(n)), dsin(DPI / 2 - angle(n))
        if name == 'tan':
            return s / (c if abs(c) > D(10) ** -45 else D(0))
        return s if name == 'sin' else c
    left, f = '\\%s(%s)' % (name, text), wave
    kind = rng.random()
    if kind < 0.2:
        left, f = 'n' + left, lambda n: n * wave(n)
    elif kind < 0.3:
        left, f = '(-1)^{n}' + left, lambda n: (-1) ** (n % 2) * wave(n)
    k, j, m = rng.choice([1, 1, 2, 3, 5]), rng.choice([1, 1, 2, 3]), rng.choice([1, 1, 2, 3, 6, 7])
    power = '%sn%s' % ('' if m == 1 else m, '' if j == 1 else '^{%d}' % j)
    kind = rng.random()
    if kind < 0.35:
        c, d = rng.choice([(0, 1), (1, 1), (1, 2), (9, 10), (1, 50), (3, 4), (99, 100), (3, 1)])
        right, g = number(c, d), lambda n: D(c) / d
    elif kind < 0.65:
        right, g = '\\frac{%d}{%s}' % (k, power), lambda n: D(k) / (m * n ** j)
    elif kind < 0.85:
        right, g = '1 - \\frac{%d}{%s}' % (k, power), lambda n: 1 - D(k) / (m * n ** j)
    else:
        right, g = '\\frac{1}{n} - \\frac{1}{%dn^{3}}' % (m + 1), lambda n: D(1) / n - D(1) / ((m + 1) * n ** 3)
    relation = rng.choice(['<', '<', '\\le', '>', '>', '\\ge', '='])

    def holds(n):
        a, b = guarded(f, n), guarded(g, n)
        if a is None or b is None:
            return False
        gap = a - b
        if D(10) ** -45 < abs(gap) < D(10) ** -38:
            raise Unclear
        return RELATIONS[relation](0 if abs(gap) <= D(10) ** -45 else 1 if gap > 0 else -1)
    return '%s %s %s' % (left, relation, right), holds


def tail_condition(rng):
    text, f = tail_comparison(rng)
    period = 2
    if rng.random() < 0.4:
        other, g, p, _ = comparison(rng)
        op = rng.choice(['\\land', '\\lor', '\\implies'])
        table = {'\\land': lambda a, b: a and b, '\\lor': lambda a, b: a or b, '\\implies': lambda a, b: not b or a}[op]
        first = f
        f, period = lambda n: table(first(n), g(n)), math.lcm(2, p)
        text = '%s \\implies %s' % (other, text) if op == '\\implies' else '(%s) %s (%s)' % (text, op, other)
    return text, f, period


# --- Gli archi: un razionale x con angoli r \\pi x + c \\pi, o un intero n con angoli r n + c \\pi.
F = fractions.Fraction


def arc_wave(rng, rational, base):
    """Una funzione goniometrica di r w x + c \\pi: testo, valore (None se non definita), r."""
    r = base * rng.choice([1, 1, 1, 2, 3])
    c = rng.choice([F(0)] * 5 + [F(1, 6), F(1, 4), F(1, 3), F(1, 2), F(-1, 3)])
    name = rng.choice(['sin', 'sin', 'cos', 'cos', 'tan'])
    top = ('' if r.numerator == 1 else str(r.numerator)) + ('\\pi x' if rational else 'n')
    text = top if r.denominator == 1 else '\\frac{%s}{%d}' % (top, r.denominator)
    if c:
        text += ' %s \\frac{\\pi}{%d}' % ('+' if c > 0 else '-', c.denominator)

    def value(x):
        if rational:
            turn = (r * x + c) % 2
            s = 0.0 if turn.denominator == 1 else math.sin(PI * turn)
            k = 0.0 if (turn - F(1, 2)).denominator == 1 else math.cos(PI * turn)
        else:
            s, k = math.sin(r * x + PI * c), math.cos(r * x + PI * c)
        if name == 'tan':
            return None if abs(k) < NEAR else s / k
        return s if name == 'sin' else k
    return '\\%s(%s)' % (name, text), value, r, name


ARC_CONSTANTS = {'tan': [('0', 0.0), ('1', 1.0), ('-1', -1.0), ('\\sqrt{3}', math.sqrt(3))],
                 'sin': [('0', 0.0), ('0', 0.0), ('\\frac{1}{2}', .5), ('-\\frac{1}{2}', -.5), ('\\frac{\\sqrt{2}}{2}', math.sqrt(2) / 2),
                         ('\\frac{\\sqrt{3}}{2}', math.sqrt(3) / 2), ('1', 1.0), ('-1', -1.0)]}


def arc_condition(rng):
    """Testo, predicato, passo della griglia dei razionali (None per gli interi)."""
    rational = rng.random() < 0.6
    base = rng.choice([F(1), F(1), F(1), F(1, 2), F(1, 3), F(2), F(2, 3)])
    text, test, step = None, None, 1
    for _ in range(rng.choice([1, 1, 2])):
        left, f, r, name = arc_wave(rng, rational, base)
        step = math.lcm(step, r.numerator)
        if rng.random() < 0.2:
            right, g, r, _ = arc_wave(rng, rational, base)
            step = math.lcm(step, r.numerator)
        else:
            right, constant = rng.choice(ARC_CONSTANTS['tan' if name == 'tan' else 'sin'])
            g = lambda x, constant=constant: constant
        relation = rng.choice(['<', '\\le', '>', '\\ge', '>', '<', '\\ne', '='])
        one = lambda x, f=f, g=g, relation=relation: compare(f(x), g(x), relation)
        if text is None:
            text, test = '%s %s %s' % (left, relation, right), one
        else:
            op = rng.choice(['\\land', '\\lor'])
            text = '%s %s %s %s %s' % (text, op, left, relation, right)
            test = lambda x, a=test, b=one, op=op: (a(x) and b(x)) if op == '\\land' else (a(x) or b(x))
    return text, test, 24 * step if rational else None


def clear(n):
    """Nessun angolo r n, con r fra i coefficienti usati, dista meno di 1/200 da un multiplo di pi/12."""
    for r in (F(1, 3), F(2, 3), F(1, 2), 1, F(3, 2), F(4, 3), 2, 3, 4, 6):
        turns = float(r) * n * 12 / PI
        if abs(turns - round(turns)) * PI / 12 < 5e-3:
            return False
    return True


def arc_place(text):
    """Un estremo scritto: (costante, passo), moltiplicati per \\pi se serve."""
    place = [F(0), F(0)]
    unit = 1 if '\\pi' not in text else PI
    number = r'(?:\\frac\{\d*k?(?:\\pi)?\}\{\d+\}|\d*k?(?:\\pi)?)'
    if not re.fullmatch(r'-?%s(?: [+-] %s)*' % (number, number), text.strip()):
        raise ValueError(text)
    for sign, body in re.findall(r'(-?) ?(%s)' % number, text):
        if not body:
            continue
        m = re.fullmatch(r'\\frac\{(\d*)(k?)(?:\\pi)?\}\{(\d+)\}', body) or re.fullmatch(r'(\d*)(k?)(?:\\pi)?()', body)
        size = F(int(m[1] or 1), int(m[3] or 1))
        place[m[2] == 'k'] += -size if sign else size
    return place[0] * unit, place[1] * unit


def arc_predicate(answer, name):
    """La risposta come funzione di x: c'è un intero k per cui x sta in uno dei pezzi."""
    if answer.startswith('\\forall') or answer.startswith('\\nexists'):
        return lambda x: answer.startswith('\\forall')
    pieces = []
    for piece in answer.split(' \\lor '):
        sides = re.split(r' (<|\\le|=) ', piece)
        if len(sides) == 3 and sides[0] == name and sides[1] == '=':
            pieces.append((arc_place(sides[2]), '\\le', arc_place(sides[2]), '\\le'))
        elif len(sides) == 5 and sides[2] == name:
            pieces.append((arc_place(sides[0]), sides[1], arc_place(sides[4]), sides[3]))
        else:
            raise ValueError(answer)

    def holds(x):
        for (a, step), left, (b, other), right in pieces:
            if not step:
                raise ValueError(answer)
            near = math.floor((x - a) / step)
            for k in range(near - 3, near + 4):
                low, high = a + k * step, b + k * other
                if (low < x or left == '\\le' and low == x) and (x < high or right == '\\le' and x == high):
                    return True
        return False
    return holds


def arcs(engine, checker, rng, count, folder, tally):
    """Le domande sugli archi, e le risposte falsificate."""
    for _ in range(count):
        text, test, grid = arc_condition(rng)
        # 355 dista 3e-5 da un multiplo di pi: li' due membri diversi possono differire meno della tolleranza. Gli interi
        # cosi' vicini a un multiplo di pi/12 (a meno di n = 0) non si usano: in virgola mobile non si decidono.
        points = [F(j, grid) for j in range(-5 * grid, 5 * grid + 1)] if grid else [n for n in range(-700, 701) if not n or clear(n)]
        name, domain = ('x', '\\mathbb{Q}') if grid else ('n', rng.choice(['\\mathbb{Z}', '\\mathbb{Z}', '\\mathbb{N}']))
        if 'N' in domain:
            points = [n for n in points if n > 0]
        try:
            truth = [test(x) for x in points]
        except Unclear:
            tally['skipped'] += 1
            continue
        statement = '\\{%s \\in %s \\mid %s\\}' % (name, domain, text)
        verdict, certificate = run(engine, statement, folder)
        if 'certificate checked: ' not in verdict:
            tally['miss'] += 1
            print('MISS', statement, '=>', verdict[:160])
            continue
        tally['decided'] += 1
        claim = verdict.split('certificate checked: ')[1].replace(' (k integer)', '')
        try:
            written = arc_predicate(claim, name)
            good = all(written(x) == t for x, t in zip(points, truth))
        except ValueError:
            good = False
        if not good:
            tally['bug'] += 1
            print('BUG', statement, '=>', verdict[:400])
            continue
        if not checker or 'angle-arcs' not in certificate:
            continue
        if not check(checker, certificate, folder):
            tally['bug'] += 1
            print('BUG the checker alone does not accept', statement)
        for _ in range(4):
            other = forge(rng, claim)
            if rng.random() < 0.3 and ' < ' in claim:
                other = claim.replace(' < ', ' \\le ', 1)
            if other is None or other == claim:
                continue
            try:
                wrong = any(arc_predicate(other, name)(x) != t for x, t in zip(points, truth))
            except (ValueError, ZeroDivisionError):
                continue
            accepted = check(checker, rewrite(certificate, answer=other), folder)
            tally['forged' if wrong else 'harmless'] += 1
            if wrong and accepted:
                tally['bug'] += 1
                print('BUG forged answer accepted', statement, '=>', other)


def predicate(answer):
    """La risposta scritta dal motore come funzione di n."""
    if answer.startswith('\\forall'):
        return lambda n: True
    if answer.startswith('\\nexists'):
        return lambda n: False
    t = re.sub(r'n \\equiv (\d+) \\pmod\{(\d+)\}', r'((n-\1)%\2==0)', answer)
    t = re.sub(r'(-?\d+) \\le n \\le (-?\d+)', r'(\1<=n<=\2)', t)
    t = re.sub(r'n (\\ge|\\le|=) (-?\d+)', lambda m: '(n%s%s)' % ({'\\ge': '>=', '\\le': '<=', '=': '=='}[m[1]], m[2]), t)
    t = t.replace('\\neg', ' not ').replace('\\land', ' and ').replace('\\lor', ' or ')
    if '\\' in t or re.search('[a-mo-z]{4,}', t):
        raise ValueError(answer)
    return eval('lambda n: bool(%s)' % t, {'__builtins__': {}, 'bool': bool})


def run(engine, statement, folder):
    path = os.path.join(folder, 'statement.tex')
    cert = os.path.join(folder, 'statement.cert')
    open(path, 'w').write('\\begin{enumerate}\n\\item $\\displaystyle %s$\n\\end{enumerate}\n' % statement)
    if os.path.exists(cert):
        os.remove(cert)
    try:
        out = subprocess.run([engine, '--certificates', cert, path], capture_output=True, text=True, timeout=60).stdout
    except subprocess.TimeoutExpired:
        return 'TIMEOUT', ''
    line = [l.strip()[3:] for l in out.split('\n') if l.strip().startswith('1. ')]
    return (line or ['?' + out[-200:]])[0], open(cert).read() if os.path.exists(cert) else ''


def check(checker, certificate, folder):
    path = os.path.join(folder, 'forged.cert')
    open(path, 'w').write(certificate)
    r = subprocess.run([checker, path], capture_output=True, text=True, timeout=60)
    return r.returncode == 0


def rewrite(certificate, source=None, answer=None):
    for word, text in (('source', source), ('answer', answer)):
        if text is not None:
            certificate = re.sub(r'(?m)^%s \d+ [0-9a-f]+$' % word, '%s %d %s' % (word, len(text), text.encode().hex()), certificate, count=1)
    return certificate


def forge(rng, answer):
    """Una risposta vicina, o None."""
    if answer in ('true', 'false'):
        return 'false' if answer == 'true' else 'true'
    if answer.startswith('\\'):
        if answer.startswith('\\neg'):
            return answer[5:-1]
        return ('\\nexists' + answer[7:]) if answer.startswith('\\forall') else ('\\forall' + answer[8:])
    spots = list(re.finditer(r'\d+', answer))
    pieces = answer.split(' \\lor ')
    if rng.random() < 0.3 and len(pieces) > 1 and '(' not in answer:
        del pieces[rng.randrange(len(pieces))]
        return ' \\lor '.join(pieces)
    if not spots:
        return None
    spot = rng.choice(spots)
    value = int(spot[0]) + rng.choice([-1, 1])
    return None if value < 0 else answer[:spot.start()] + str(value) + answer[spot.end():]


def main():
    engine, seed, count, folder = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
    checker = sys.argv[sys.argv.index('--checker') + 1] if '--checker' in sys.argv else None
    tails = '--tails' in sys.argv
    engine = os.path.abspath(engine)
    os.makedirs(folder, exist_ok=True)
    rng = random.Random(seed)
    tally = dict(decided=0, miss=0, bug=0, skipped=0, forged=0, harmless=0)
    if '--arcs' in sys.argv:
        arcs(engine, checker, rng, count, folder, tally)
        count = 0
    for index in range(count):
        text, f, period, edge = tail_condition(rng) + (9,) if tails else condition(rng)
        domain, low = rng.choice([('\\mathbb{Z}', None), ('\\mathbb{Z}', None), ('\\mathbb{N}', 1), ('\\mathbb{N}_{0}', 0)])
        kind = rng.choice('ssssae')
        reach = edge + 2 * period + 5
        window = list(range(-reach if low is None else low, reach + 1))
        if tails:
            far = list(range(1, 401)) + [rng.randrange(401, 20000) for _ in range(60)]
            window = far if low == 1 else [0] + far if low == 0 else [0] + far + [-n for n in far]
        try:
            truth = [f(n) for n in window]
        except Unclear:
            tally['skipped'] += 1
            continue
        statement = {'s': '\\{n \\in %s \\mid %s\\}', 'a': '\\forall n \\in %s\\ (%s)', 'e': '\\exists n \\in %s\\ (%s)'}[kind] % (domain, text)
        verdict, certificate = run(engine, statement, folder)
        claim = None
        if kind == 's' and verdict.startswith('SOLVED'):
            claim = verdict.split('certificate checked: ')[-1] if 'certificate checked: ' in verdict else None
            try:
                g = predicate(claim) if claim else None
                good = claim and all(bool(g(n)) == bool(t) for n, t in zip(window, truth))
            except (ValueError, SyntaxError) as e:
                good = False
        elif kind != 's' and verdict.startswith(('PROVED', 'FALSE')):
            claim = 'true' if verdict.startswith('PROVED') else 'false'
            good = (all(truth) if kind == 'a' else any(truth)) == (claim == 'true') and 'certificate checked' in verdict
        else:
            tally['miss'] += 1
            print('MISS', statement, '=>', verdict[:160])
            continue
        tally['decided'] += 1
        if not good:
            tally['bug'] += 1
            print('BUG', statement, '=>', verdict[:400])
            continue
        if not checker or 'angle-residues' not in certificate:
            continue
        if not check(checker, certificate, folder):
            tally['bug'] += 1
            print('BUG the checker alone does not accept', statement)
        for _ in range(4):
            other = forge(rng, claim)
            if other is None:
                continue
            try:
                wider = window if tails else range(window[0] - 99 if low is None else low, reach + 99)
                wrong = kind != 's' or any(bool(predicate(other)(n)) != bool(f(n)) for n in wider)
            except (ValueError, SyntaxError, ZeroDivisionError, Unclear):
                continue
            accepted = check(checker, rewrite(certificate, answer=other), folder)
            tally['forged' if wrong else 'harmless'] += 1
            if wrong and accepted:
                tally['bug'] += 1
                print('BUG forged answer accepted', statement, '=>', other)
    print('seed %d: %s' % (seed, ', '.join('%s %d' % p for p in tally.items())))
    return 1 if tally['bug'] else 0


if __name__ == '__main__':
    sys.exit(main())
