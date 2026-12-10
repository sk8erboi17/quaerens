"""Fuzz dell'algebra goniometrica in più angoli (capitoli 80 e 81 di main.c,
51 e 52 di checker.c).

Uso:
    python3 -I tools/fuzz/fuzz_several_angles.py PROGRAM CHECKER MODE SEED COUNT WORKDIR

MODE è uno di:
    identities  identità tra seni e coseni di combinazioni intere di due o
                tre lettere, vere (sviluppate con le formule di addizione) o
                alterate di poco (un segno, un numero, un angolo);
    triangles   le leggi del triangolo sferico (seni, cotangenti, coseni per
                gli angoli, Nepero nel triangolo rettangolo), vere o alterate,
                come implicazioni dalle tre relazioni del teorema dei coseni;
    signs       segni di espressioni su lettere in intervalli con estremi
                multipli di pi/2, veri o falsi.

L'oracolo è indipendente dal programma:
    - per le identità calcola i due membri in punti razionali dei cerchi,
      (2t / (1 + t^2), (1 - t^2) / (1 + t^2)), con le frazioni esatte: un
      punto in cui differiscono dice "falso" con certezza; l'accordo in
      40 punti dice "vero" con alta probabilità (un polinomio non nullo
      raramente si annulla in tanti punti scelti a caso);
    - per i triangoli costruisce triangoli sferici da tre punti della sfera
      in R^3, con i decimali a 60 cifre (le funzioni goniometriche con le
      serie di Taylor), e calcola la tesi;
    - per i segni prova punti dentro gli intervalli, in decimale;
    - un FALSO del programma si ricalcola nel punto che stampa (seni e
      coseni razionali), esattamente.
Il file dei certificati passa infine al verificatore da solo.

Righe dell'uscita: BUG (il programma ha dimostrato un enunciato che
l'oracolo smentisce, o ha smentito con un punto che non è un controesempio,
o il verificatore, da solo, rifiuta un certificato che il programma dice
controllato), SUSPECT (l'oracolo non sa decidere, o smentisce un FALSO
che non sa ricalcolare), e un riassunto. Lo script non altera i
certificati: i certificati sbagliati stanno nei test del capitolo 25. I file vanno in WORKDIR, fuori dal
repository.
"""

import decimal
import fractions
import os
import random
import re
import subprocess
import sys

F = fractions.Fraction
decimal.getcontext().prec = 60
D = decimal.Decimal


# --------------------------------------------------------------------------
# Le espressioni: alberi di tuple, con la loro scrittura LaTeX e due calcoli,
# esatto (frazioni, in un punto razionale dei cerchi) e decimale.

def latex_angle(coef, letters):
    """La combinazione intera sum coef[i] letters[i], scritta."""
    out = ''
    for k, name in zip(coef, letters):
        if not k:
            continue
        sign = '-' if k < 0 else ('+' if out else '')
        size = abs(k)
        piece = name if size == 1 else '%d%s' % (size, name)
        out += (' %s ' % sign if out else sign) + piece
    return out.strip() or '0'


def latex(e, letters):
    kind = e[0]
    if kind == 'num':
        return str(e[1]) if e[1] >= 0 else '(%d)' % e[1]
    if kind in ('sin', 'cos', 'tan'):
        return '\\%s\\left(%s\\right)' % (kind, latex_angle(e[1], letters))
    if kind == 'add':
        return '%s + %s' % (latex(e[1], letters), latex(e[2], letters))
    if kind == 'sub':
        return '%s - \\left(%s\\right)' % (latex(e[1], letters), latex(e[2], letters))
    if kind == 'mul':
        return '\\left(%s\\right)\\left(%s\\right)' % (latex(e[1], letters), latex(e[2], letters))
    raise ValueError(kind)


def rotation_exact(coef, points):
    """sin e cos di sum coef[i] u_i, con (sin u_i, cos u_i) = points[i]."""
    s, c = F(0), F(1)
    for k, (si, ci) in zip(coef, points):
        for _ in range(abs(k)):
            step = si if k > 0 else -si
            s, c = s * ci + c * step, c * ci - s * step
    return s, c


def value_exact(e, points):
    """Il valore esatto, o None dove non è definito."""
    kind = e[0]
    if kind == 'num':
        return F(e[1])
    if kind in ('sin', 'cos', 'tan'):
        s, c = rotation_exact(e[1], points)
        if kind == 'sin':
            return s
        if kind == 'cos':
            return c
        return None if c == 0 else s / c
    a, b = value_exact(e[1], points), value_exact(e[2], points)
    if a is None or b is None:
        return None
    return a + b if kind == 'add' else a - b if kind == 'sub' else a * b


def rational_point(rng):
    t = F(rng.randint(-9, 9), rng.randint(1, 9))
    return (2 * t / (1 + t * t), (1 - t * t) / (1 + t * t))


# --------------------------------------------------------------------------
# Le funzioni goniometriche in decimale, con le serie: l'oracolo non usa le
# funzioni del programma, né quelle in virgola mobile.

PI = D('3.14159265358979323846264338327950288419716939937510582097494459')


def dsin(x):
    x = x % (2 * PI)
    term, total, n = x, x, 1
    while abs(term) > D(10) ** -58:
        term = -term * x * x / ((2 * n) * (2 * n + 1))
        total += term
        n += 1
    return total


def dcos(x):
    return dsin(x + PI / 2)


def dsqrt(x):
    return x.sqrt() if x > 0 else D(0)


def dacos(y):
    """arccos per bisezione su [0, pi]: cos decresce."""
    lo, hi = D(0), PI
    for _ in range(200):
        mid = (lo + hi) / 2
        if dcos(mid) > y:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


# --------------------------------------------------------------------------
# Il programma e il verificatore.

def run_program(program, path, certificates):
    out = subprocess.run([program, '--certificates', certificates, path], capture_output=True, text=True, errors='replace', timeout=3600).stdout
    verdicts = []
    for line in out.split('\n'):
        m = re.match(r'\s*\d+\. (\w+)', line)
        if m:
            verdicts.append(line.strip())
    return verdicts


def run_checker(checker, certificates):
    if not os.path.exists(certificates) or not os.path.getsize(certificates):
        return 0, 0, []
    out = subprocess.run([checker, certificates], capture_output=True, text=True, errors='replace', timeout=3600).stdout
    bad = [line for line in out.split('\n') if re.match(r'\s*\d+\. (REJECTED|CANNOT CHECK)', line)]
    accepted = len([line for line in out.split('\n') if re.match(r'\s*\d+\. ACCEPTED', line)])
    return accepted, len(bad), bad


def printed_point(verdict, letters):
    """I seni e coseni stampati da un FALSO, come frazioni: {lettera: (s, c)}."""
    point = {}
    for name in letters:
        m_s = re.search(r'\\sin %s = (-?)(?:\\frac\{(\d+)\}\{(\d+)\}|(\d+))' % re.escape(name), verdict)
        m_c = re.search(r'\\cos %s = (-?)(?:\\frac\{(\d+)\}\{(\d+)\}|(\d+))' % re.escape(name), verdict)
        if not m_s or not m_c:
            return None

        def number(m):
            v = F(int(m.group(2)), int(m.group(3))) if m.group(2) else F(int(m.group(4)))
            return -v if m.group(1) else v
        point[name] = (number(m_s), number(m_c))
    return point


# --------------------------------------------------------------------------
# I generatori.

LETTERS = ['a', 'b', 'c']


def random_angle(rng, n):
    coef = [rng.randint(-2, 2) for _ in range(n)]
    if not any(coef):
        coef[rng.randrange(n)] = 1
    return coef


def random_expression(rng, n, depth):
    if depth == 0 or rng.random() < 0.3:
        kind = rng.choice(['sin', 'cos', 'sin', 'cos', 'num'])
        if kind == 'num':
            return ('num', rng.randint(-3, 3))
        return (kind, random_angle(rng, n))
    return (rng.choice(['add', 'sub', 'mul']), random_expression(rng, n, depth - 1), random_expression(rng, n, depth - 1))


def expand(e):
    """Una scrittura equivalente: seni e coseni di somme con le formule di
    addizione, un passo alla volta (una sola lettera per volta)."""
    kind = e[0]
    if kind in ('sin', 'cos'):
        coef = e[1]
        nonzero = [i for i, k in enumerate(coef) if k]
        if len(nonzero) < 2:
            return e
        i = nonzero[0]
        first = [k if j == i else 0 for j, k in enumerate(coef)]
        rest = [0 if j == i else k for j, k in enumerate(coef)]
        if kind == 'sin':
            return ('add', ('mul', ('sin', first), expand(('cos', rest))), ('mul', ('cos', first), expand(('sin', rest))))
        return ('sub', ('mul', ('cos', first), expand(('cos', rest))), ('mul', ('sin', first), expand(('sin', rest))))
    if kind == 'num':
        return e
    return (kind, expand(e[1]), expand(e[2]))


def alter(rng, e):
    """Un'alterazione piccola: un numero, un angolo, un segno."""
    kind = e[0]
    if kind == 'num':
        return ('num', e[1] + rng.choice([-1, 1]))
    if kind in ('sin', 'cos'):
        choice = rng.randrange(3)
        if choice == 0:
            return ('cos' if kind == 'sin' else 'sin', e[1])
        coef = list(e[1])
        coef[rng.randrange(len(coef))] += rng.choice([-1, 1])
        return (kind, coef)
    if kind == 'add' and rng.random() < 0.3:
        return ('sub', e[1], e[2])
    side = rng.randrange(2)
    return (kind, alter(rng, e[1]), e[2]) if side == 0 else (kind, e[1], alter(rng, e[2]))


def gen_identity(rng):
    n = rng.choice([2, 3])
    letters = LETTERS[:n]
    left = random_expression(rng, n, 2)
    right = expand(left)
    truth = True
    if rng.random() < 0.5:
        right = alter(rng, right)
        truth = None   # lo decide l'oracolo: l'alterazione può lasciare l'identità vera
    text = '\\forall %s \\in \\mathbb{R}\\ \\left(%s = %s\\right)' % (', '.join(letters), latex(left, letters), latex(right, letters))
    return {'text': text, 'letters': letters, 'left': left, 'right': right, 'claimed': truth, 'kind': 'identity'}


def oracle_identity(case, rng):
    for _ in range(40):
        points = [rational_point(rng) for _ in case['letters']]
        a, b = value_exact(case['left'], points), value_exact(case['right'], points)
        if a is not None and b is not None and a != b:
            return False
    return True


TRIANGLE_HYPOTHESES = ('\\cos a = \\cos b\\cos c + \\sin b\\sin c\\cos x \\land \\cos b = \\cos c\\cos a + \\sin c\\sin a\\cos y '
                       '\\land \\cos c = \\cos a\\cos b + \\sin a\\sin b\\cos z')


def triangle_relations(S, C):
    """Le tre relazioni del teorema dei coseni, che devono valere zero."""
    return [C('a') - C('b') * C('c') - S('b') * S('c') * C('x'),
            C('b') - C('c') * C('a') - S('c') * S('a') * C('y'),
            C('c') - C('a') * C('b') - S('a') * S('b') * C('z')]


# Le tesi: il testo e una funzione di S e C (seno e coseno di una lettera)
# che vale zero dove la tesi vale; la stessa funzione serve al calcolo
# decimale e a quello esatto. Le alterate cambiano un segno o una lettera.
# right dice se il triangolo è rettangolo in x.
TRIANGLE_CLAIMS = [
    ('\\sin x\\sin b = \\sin y\\sin a', lambda S, C: S('x') * S('b') - S('y') * S('a'), False),
    ('\\sin x\\sin c = \\sin z\\sin a', lambda S, C: S('x') * S('c') - S('z') * S('a'), False),
    ('\\sin x\\sin b = \\sin z\\sin a', lambda S, C: S('x') * S('b') - S('z') * S('a'), False),
    ('\\cos a\\sin c\\sin x = \\cos c\\cos y\\sin a\\sin x + \\sin y\\cos x\\sin a',
     lambda S, C: C('a') * S('c') * S('x') - C('c') * C('y') * S('a') * S('x') - S('y') * C('x') * S('a'), False),
    ('\\cos a\\sin c\\sin x = \\cos c\\cos y\\sin a\\sin x - \\sin y\\cos x\\sin a',
     lambda S, C: C('a') * S('c') * S('x') - C('c') * C('y') * S('a') * S('x') + S('y') * C('x') * S('a'), False),
    ('-\\cos x = \\cos y\\cos z - \\sin y\\sin z\\cos a',
     lambda S, C: -C('x') - C('y') * C('z') + S('y') * S('z') * C('a'), False),
    ('-\\cos x = \\cos y\\cos z + \\sin y\\sin z\\cos a',
     lambda S, C: -C('x') - C('y') * C('z') - S('y') * S('z') * C('a'), False),
    ('\\cos y = \\sin z\\cos b', lambda S, C: C('y') - S('z') * C('b'), True),
    ('\\cos y = \\sin z\\cos c', lambda S, C: C('y') - S('z') * C('c'), True),
    ('\\sin b = \\sin a\\sin y', lambda S, C: S('b') - S('a') * S('y'), True),
    ('\\sin b = \\sin a\\sin z', lambda S, C: S('b') - S('a') * S('z'), True),
]


def random_triangle(rng):
    """Un triangolo sferico da tre punti della sfera: i lati sono gli angoli
    tra i vettori, gli angoli dal teorema dei coseni, che qui è una
    costruzione e non un'ipotesi: lo si calcola in decimale."""
    def unit():
        while True:
            v = [D(rng.uniform(-1, 1)) for _ in range(3)]
            norm = dsqrt(sum(x * x for x in v))
            if norm > D('0.2'):
                return [x / norm for x in v]

    def angle(u, v):
        return dacos(max(D(-1), min(D(1), sum(p * q for p, q in zip(u, v)))))
    A, B, C = unit(), unit(), unit()
    a, b, c = angle(B, C), angle(C, A), angle(A, B)
    if min(a, b, c) < D('0.05') or max(a, b, c) > PI - D('0.05'):
        return None
    x = dacos((dcos(a) - dcos(b) * dcos(c)) / (dsin(b) * dsin(c)))
    y = dacos((dcos(b) - dcos(c) * dcos(a)) / (dsin(c) * dsin(a)))
    z = dacos((dcos(c) - dcos(a) * dcos(b)) / (dsin(a) * dsin(b)))
    return {'a': a, 'b': b, 'c': c, 'x': x, 'y': y, 'z': z}


def right_triangle(rng):
    """Un triangolo rettangolo in x: b, c a caso, a dal primo teorema."""
    b, c = D(rng.uniform(0.05, 3.09)), D(rng.uniform(0.05, 3.09))
    a = dacos(dcos(b) * dcos(c))
    x = PI / 2
    y = dacos((dcos(b) - dcos(c) * dcos(a)) / (dsin(c) * dsin(a)))
    z = dacos((dcos(c) - dcos(a) * dcos(b)) / (dsin(a) * dsin(b)))
    return {'a': a, 'b': b, 'c': c, 'x': x, 'y': y, 'z': z}


def gen_triangle(rng):
    claim, function, right = rng.choice(TRIANGLE_CLAIMS)
    hypotheses = ('x = \\frac{\\pi}{2} \\land ' if right else '') + TRIANGLE_HYPOTHESES
    text = '\\forall a, b, c, x, y, z \\in (0, \\pi)\\ \\left(%s \\implies %s\\right)' % (hypotheses, claim)
    return {'text': text, 'letters': ['a', 'b', 'c', 'x', 'y', 'z'], 'claim': function, 'right': right, 'kind': 'triangle'}


def oracle_triangle(case, rng):
    found = 0
    for _ in range(200):
        t = right_triangle(rng) if case['right'] else random_triangle(rng)
        if t is None:
            continue
        found += 1
        if abs(case['claim'](lambda n: dsin(t[n]), lambda n: dcos(t[n]))) > D(10) ** -30:
            return False
        if found >= 40:
            return True
    return None


def triangle_point_refutes(case, point):
    """Ritorna 1 se nel punto stampato (seni e coseni esatti) le ipotesi valgono,
    i sei angoli stanno in (0, pi) e la tesi è falsa."""
    S, C = (lambda n: point[n][0]), (lambda n: point[n][1])
    if any(point[n][0] <= 0 or point[n][0] ** 2 + point[n][1] ** 2 != 1 for n in case['letters']):
        return False
    if any(r != 0 for r in triangle_relations(S, C)) or (case['right'] and C('x') != 0):
        return False
    return case['claim'](S, C) != 0


# I segni: le lettere a e b con i loro intervalli (in unità di pi, con gli
# estremi compresi o no), l'espressione scritta e calcolata, la relazione.
SIGN_CASES = [
    ((0, 1, 0, 0), (0, F(1, 2), 0, 0), '\\sin a\\cos b + \\cos a\\sin b', lambda a, b: dsin(a) * dcos(b) + dcos(a) * dsin(b), '>'),
    ((F(-1, 2), F(1, 2), 0, 0), (F(-1, 2), F(1, 2), 0, 0), '\\cos a\\cos b', lambda a, b: dcos(a) * dcos(b), '>'),
    ((F(-1, 2), F(1, 2), 0, 0), (F(-1, 2), F(1, 2), 0, 0), '\\cos(a + b)', lambda a, b: dcos(a + b), '>'),
    ((0, 1, 0, 0), (0, 1, 0, 0), '\\sin a\\sin b', lambda a, b: dsin(a) * dsin(b), '>'),
    ((0, 1, 0, 0), (0, 1, 0, 0), '\\sin(a + b)', lambda a, b: dsin(a + b), '>'),
    ((0, F(1, 2), 1, 1), (0, F(1, 2), 1, 1), '\\sin a + \\sin b', lambda a, b: dsin(a) + dsin(b), '\\ge'),
    ((0, F(1, 2), 1, 1), (0, F(1, 2), 1, 1), '\\sin a + \\sin b', lambda a, b: dsin(a) + dsin(b), '>'),
    ((1, 2, 0, 0), (0, 1, 0, 0), '\\sin a\\sin b', lambda a, b: dsin(a) * dsin(b), '<'),
    ((1, 2, 0, 0), (0, 1, 0, 0), '\\sin a\\sin b', lambda a, b: dsin(a) * dsin(b), '>'),
    ((0, F(1, 2), 0, 0), (0, F(1, 2), 0, 0), '\\cos(a - b)', lambda a, b: dcos(a - b), '>'),
    ((0, F(1, 2), 0, 0), (0, F(1, 2), 0, 0), '\\cos(a + b)', lambda a, b: dcos(a + b), '>'),
]


def interval_text(domain):
    lo, hi, lo_closed, hi_closed = domain

    def end(v):
        v = F(v)
        if v == 0:
            return '0'
        sign = '-' if v < 0 else ''
        v = abs(v)
        if v == 1:
            return sign + '\\pi'
        if v.denominator == 1:
            return sign + '%d\\pi' % v.numerator
        return sign + '\\frac{%s\\pi}{%d}' % ('' if v.numerator == 1 else v.numerator, v.denominator)
    return '%s%s, %s%s' % ('[' if lo_closed else '(', end(lo), end(hi), ']' if hi_closed else ')')


def gen_sign(rng):
    da, db, text, function, relation = rng.choice(SIGN_CASES)
    prefix = '\\forall a \\in %s\\ \\forall b \\in %s' % (interval_text(da), interval_text(db))
    return {'text': '%s\\ \\left(%s %s 0\\right)' % (prefix, text, relation), 'kind': 'sign', 'letters': ['a', 'b'],
            'domains': (da, db), 'function': function, 'relation': relation}


def oracle_sign(case, rng):
    def sample(domain):
        lo, hi, lo_closed, hi_closed = domain
        lo, hi = D(lo.numerator) / D(lo.denominator) if isinstance(lo, F) else D(lo), D(hi.numerator) / D(hi.denominator) if isinstance(hi, F) else D(hi)
        choice = rng.random()
        if choice < 0.1 and lo_closed:
            return lo * PI
        if choice < 0.2 and hi_closed:
            return hi * PI
        if choice < 0.35:
            return (lo + (hi - lo) * D('0.000001')) * PI
        if choice < 0.5:
            return (hi - (hi - lo) * D('0.000001')) * PI
        return (lo + (hi - lo) * D(rng.random())) * PI
    for _ in range(400):
        v = case['function'](sample(case['domains'][0]), sample(case['domains'][1]))
        relation = case['relation']
        holds = v > 0 if relation == '>' else v < 0 if relation == '<' else v >= 0
        if not holds and abs(v) > D(10) ** -40 or (not holds and relation in ('>', '<')):
            return False
    return True


GENERATORS = {'identities': (gen_identity, oracle_identity), 'triangles': (gen_triangle, oracle_triangle), 'signs': (gen_sign, oracle_sign)}


def main():
    if len(sys.argv) != 7 or sys.argv[3] not in GENERATORS:
        print(__doc__)
        sys.exit(2)
    program, checker, mode, seed, count, workdir = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]), int(sys.argv[5]), sys.argv[6]
    os.makedirs(workdir, exist_ok=True)
    rng = random.Random(seed)
    generate, oracle = GENERATORS[mode]
    cases = [generate(rng) for _ in range(count)]
    path = os.path.join(workdir, 'several_angles_%s_%d.tex' % (mode, seed))
    certificates = os.path.join(workdir, 'several_angles_%s_%d.cert' % (mode, seed))
    with open(path, 'w') as f:
        f.write('\\begin{enumerate}\n')
        for case in cases:
            f.write('\\item $\\displaystyle %s$\n' % case['text'])
        f.write('\\end{enumerate}\n')
    verdicts = run_program(program, path, certificates)
    if len(verdicts) != len(cases):
        print('SUSPECT: %d verdicts for %d statements' % (len(verdicts), len(cases)))
    counts = {'proved': 0, 'false': 0, 'open': 0, 'bug': 0, 'suspect': 0}
    for number, (case, verdict) in enumerate(zip(cases, verdicts), 1):
        truth = oracle(case, rng)
        outcome = verdict.split(' ')[1].rstrip(':')
        if outcome == 'PROVED':
            counts['proved'] += 1
            if truth is False:
                counts['bug'] += 1
                print('BUG: proved a false statement %d: %s' % (number, case['text']))
            elif truth is None:
                counts['suspect'] += 1
                print('SUSPECT: proved, oracle undecided %d: %s' % (number, case['text']))
        elif outcome == 'FALSE':
            counts['false'] += 1
            point = printed_point(verdict, case['letters'])
            if case['kind'] == 'identity' and point:
                values = [point[name] for name in case['letters']]
                a, b = value_exact(case['left'], values), value_exact(case['right'], values)
                if a is not None and b is not None and a == b:
                    counts['bug'] += 1
                    print('BUG: refuted at a point where the statement holds %d: %s' % (number, case['text']))
            elif case['kind'] == 'triangle' and point:
                if not triangle_point_refutes(case, point):
                    counts['bug'] += 1
                    print('BUG: refuted at a point that is not a counterexample %d: %s' % (number, case['text']))
            elif truth is True:
                counts['suspect'] += 1
                print('SUSPECT: refuted, oracle says true %d: %s' % (number, case['text']))
        else:
            counts['open'] += 1
    accepted, refused, bad = run_checker(checker, certificates)
    for line in bad:
        print('BUG: the checker refused a certificate of the program: %s' % line.strip())
    counts['bug'] += refused
    print('Summary: %d statements (%s, seed %d): %d proved, %d false, %d open; checker %d accepted, %d refused; %d BUG, %d SUSPECT'
          % (len(cases), mode, seed, counts['proved'], counts['false'], counts['open'], accepted, refused, counts['bug'], counts['suspect']))


if __name__ == '__main__':
    main()
