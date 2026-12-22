"""Fuzzing differenziale delle equazioni e dei sistemi differenziali lineari (capitoli 170-173 e 590-595 di main.c, 125, 590 e 593 di checker.c).

Uso:

  python3 -I fuzz_differential_equations.py fuzz <eseguibile> <seme> <quanti> <cartella di lavoro>
  python3 -I fuzz_differential_equations.py fuzz-variable <eseguibile> <seme> <quanti> <cartella di lavoro>
  python3 -I fuzz_differential_equations.py fuzz-systems <eseguibile> <seme> <quanti> <cartella di lavoro>
  python3 -I fuzz_differential_equations.py forge <verificatore> <file .cert> <seme> <quanti> <cartella di lavoro>

Costruisce equazioni a coefficienti costanti di ordine da 1 a 4 da radici
scelte qui (intere, anche multiple, e coppie a +- ib), con un termine noto
f = L[y_p] calcolato qui da una soluzione particolare y_p scelta a caso
(polinomio per e^{ax} per cos o sin di bx). Ne scrive:
  - la richiesta della famiglia, e quella del problema con n condizioni
    iniziali in 0 (i valori calcolati qui da una soluzione nota);
  - l'affermazione vera S = F con la base di qui, e quella del problema;
  - le affermazioni false: un esponente con il segno cambiato, una costante
    tolta, un coefficiente di y_p cambiato, una condizione iniziale spostata.
Le fa decidere al programma e confronta. Una riga BUG vuol dire che il
programma ha dimostrato o risolto qualcosa di falso; SUSPECT che una
richiesta risolta non si è potuta ricontrollare (la risposta non si legge
qui); NOTE, con la variabile d'ambiente FUZZ_NOTES, i casi veri non decisi.

Con fuzz-variable le equazioni hanno coefficienti polinomiali (capitoli
590-592): le soluzioni sono u(x) w(g(x)), con u' / u e g' razionali e w
soluzione di un'equazione a coefficienti costanti, e l'operatore si ricava
componendo (1/g')(D - u'/u). Le affermazioni false: una costante tolta, una
funzione di base cambiata, una soluzione particolare spostata, una costante
c scritta c - e^{c}, che non prende tutti i valori, e un'equazione di Eulero
su tutta R, dove le potenze si incollano in 0.

Con fuzz-systems si scrivono sistemi y' = A y + f di due o tre equazioni, con
A = P J P^{-1}, J di Jordan reale scelta qui e P intera di determinante +-1, e
f = y_p' - A y_p; oppure sistemi di Eulero x y' = A y su (0, +inf). A volte le
equazioni si combinano fra loro con una matrice invertibile, e le derivate
non sono più isolate. Le affermazioni false: una costante tolta, una componente di
una funzione di base cambiata, una soluzione particolare spostata, una
costante scritta c - e^{c}, una condizione iniziale cambiata, la stessa costante usata
due volte.

Con forge i certificati ode e ode-system scritti dal programma (--certificates) si
alterano in una parola, o ricevono l'enunciato di un altro, e il
verificatore non deve accettare quelli che l'oracolo trova falsi.

L'oracolo non usa il programma. La sua algebra è quella delle funzioni
e^{ax}(P(x) cos bx + Q(x) sin bx) con P, Q polinomi a coefficienti
razionali (Fraction), con la regola della derivata scritta qui; legge le
risposte del programma con un lettore LaTeX suo e le calcola sui getti di
Taylor (le derivate esatte a meno degli arrotondamenti dei float), in tre
punti e con due scelte delle costanti. Due numeri sono diversi se
differiscono oltre 1e-6 della loro grandezza (più 1e-6). Con fuzz-variable
il residuo dell'equazione si confronta con la somma dei valori assoluti dei
suoi addendi, che possono essere enormi e cancellarsi.
"""
import cmath, math, os, random, re, subprocess, sys
from fractions import Fraction as Fr

# --- L'algebra esatta: termini e^{ax}(P cos bx + Q sin bx) -------------------

def padd(p, q):
    n = max(len(p), len(q))
    return [(p[i] if i < len(p) else 0) + (q[i] if i < len(q) else 0) for i in range(n)]

def pscale(p, c):
    return [c * a for a in p]

def pder(p):
    return [i * p[i] for i in range(1, len(p))] or [Fr(0)]

def fder(f):
    """La derivata di f = {(a, b): (P, Q)}, b >= 0."""
    out = {}
    for (a, b), (P, Q) in f.items():
        c = padd(padd(pscale(P, a), pder(P)), pscale(Q, b))
        s = padd(padd(pscale(Q, a), pder(Q)), pscale(P, -b))
        out[(a, b)] = (c, s)
    return out

def fadd(f, g, k=1):
    out = dict(f)
    for key, (P, Q) in g.items():
        P0, Q0 = out.get(key, ([Fr(0)], [Fr(0)]))
        out[key] = (padd(P0, pscale(P, k)), padd(Q0, pscale(Q, k)))
    return out

def apply_operator(coefficients, f):
    total, d = {}, f
    for c in coefficients:
        total = fadd(total, d, c)
        d = fder(d)
    return total

def at_zero(f):
    return sum((P[0] if P else 0) for (a, b), (P, Q) in f.items())

def frac_tex(q):
    q = Fr(q)
    if q.denominator == 1:
        return str(q.numerator)
    return '%s\\frac{%d}{%d}' % ('-' if q < 0 else '', abs(q.numerator), q.denominator)

def poly_tex(p):
    terms = []
    for i in range(len(p) - 1, -1, -1):
        c = Fr(p[i])
        if c == 0:
            continue
        mono = '' if i == 0 else 'x' if i == 1 else 'x^{%d}' % i
        num = frac_tex(abs(c))
        if mono and abs(c) == 1:
            num = ''
        terms.append(('-' if c < 0 else '+') + ' ' + (num + mono if num or mono else '1'))
    if not terms:
        return '0'
    t = ' '.join(terms)
    return t[2:] if t.startswith('+ ') else '-' + t[2:]

def term_tex(a, b, P, Q):
    e = '' if a == 0 else 'e^{%sx}' % ('' if a == 1 else '-' if a == -1 else frac_tex(a))
    parts = []
    for poly, fn in ((P, 'cos'), (Q, 'sin')):
        if all(c == 0 for c in poly):
            continue
        if b == 0:
            if fn == 'sin':
                continue
            parts.append('(%s)' % poly_tex(poly))
        else:
            arg = 'x' if b == 1 else '%sx' % frac_tex(b)
            parts.append('(%s)\\%s(%s)' % (poly_tex(poly), fn, arg))
    if not parts:
        return ''
    body = ' + '.join(parts)
    return '%s(%s)' % (e, body) if e else '(%s)' % body

def f_tex(f):
    pieces = [term_tex(a, b, P, Q) for (a, b), (P, Q) in sorted(f.items())]
    pieces = [p for p in pieces if p]
    return ' + '.join(pieces) if pieces else '0'

# --- Il lettore LaTeX e i getti di Taylor ------------------------------------

K = 5  # ordine dei getti

class Jet:
    def __init__(self, c):
        self.c = list(c) + [0.0] * (K - len(c))
    @staticmethod
    def const(v):
        return Jet([complex(v)])
    def __add__(s, o): return Jet([a + b for a, b in zip(s.c, o.c)])
    def __sub__(s, o): return Jet([a - b for a, b in zip(s.c, o.c)])
    def __neg__(s): return Jet([-a for a in s.c])
    def __mul__(s, o):
        return Jet([sum(s.c[i] * o.c[k - i] for i in range(k + 1)) for k in range(K)])
    def inv(s):
        r = [0j] * K
        r[0] = 1 / s.c[0]
        for k in range(1, K):
            r[k] = -sum(s.c[i] * r[k - i] for i in range(1, k + 1)) / s.c[0]
        return Jet(r)
    def __truediv__(s, o): return s * o.inv()

def jexp(u):
    r = [0j] * K
    r[0] = cmath.exp(u.c[0])
    for k in range(1, K):
        r[k] = sum(i * u.c[i] * r[k - i] for i in range(1, k + 1)) / k
    return Jet(r)

def jlog(u):
    r = [0j] * K
    r[0] = cmath.log(u.c[0])
    for k in range(1, K):
        r[k] = (u.c[k] - sum(i * r[i] * u.c[k - i] for i in range(1, k)) / k) / u.c[0]
    return Jet(r)

def jsin(u):
    i = Jet.const(1j)
    return (jexp(i * u) - jexp(-(i * u))) / Jet.const(2j)

def jcos(u):
    i = Jet.const(1j)
    return (jexp(i * u) + jexp(-(i * u))) / Jet.const(2)

def jpow(u, v):
    if len([1 for c in v.c[1:] if abs(c) > 0]) == 0 and abs(v.c[0] - round(v.c[0].real)) < 1e-12 and round(v.c[0].real) >= 0:
        r = Jet.const(1)
        for _ in range(int(round(v.c[0].real))):
            r = r * u
        return r
    return jexp(v * jlog(u))

class Reader:
    def __init__(self, text, env):
        t = text.replace('\\left', '').replace('\\right', '').replace('\\cdot', '*').replace('\\,', ' ')
        t = re.sub(r'([A-Za-z])_\{(\d+)\}', r'\1_\2', t)
        self.toks = re.findall(r'\\[A-Za-z]+|[A-Za-z]_\d+|\d+|[A-Za-z]|[{}()^+\-*/|]', t)
        self.i, self.env = 0, env
    def peek(self):
        return self.toks[self.i] if self.i < len(self.toks) else None
    def take(self, t=None):
        tok = self.peek()
        if t is not None and tok != t:
            raise ValueError('expected %s got %s' % (t, tok))
        self.i += 1
        return tok
    def expr(self):
        v = self.term()
        while self.peek() in ('+', '-'):
            v = v + self.term() if self.take() == '+' else v - self.term()
        return v
    def term(self):
        neg = False
        while self.peek() in ('+', '-'):
            neg ^= self.take() == '-'
        v = self.power()
        while True:
            t = self.peek()
            if t == '*':
                self.take()
                v = v * self.power()
            elif t == '/':
                self.take()
                v = v / self.power()
            elif t is not None and t not in ('+', '-', ')', '}', '|', '^', '_'):
                v = v * self.power()
            else:
                break
        return -v if neg else v
    def power(self):
        v = self.atom()
        if self.peek() == '^':
            self.take()
            v = jpow(v, self.group())
        return v
    def group(self):
        if self.peek() == '{':
            self.take('{')
            v = self.expr()
            self.take('}')
            return v
        return self.atom()
    def atom(self):
        t = self.take()
        if t == '(':
            v = self.expr(); self.take(')'); return v
        if t == '{':
            v = self.expr(); self.take('}'); return v
        if t == '|':
            v = self.expr(); self.take('|')
            return v if v.c[0].real >= 0 else -v
        if t.isdigit():
            return Jet.const(int(t))
        if t == '\\frac':
            a = self.group(); b = self.group(); return a / b
        if t == '\\sqrt':
            a = self.group(); return jpow(a, Jet.const(0.5))
        if t in ('\\sin', '\\cos', '\\tan', '\\arctan', '\\ln', '\\exp'):
            exponent = None
            if self.peek() == '^':
                self.take()
                exponent = self.group()
            a = self.power() if self.peek() not in ('(', '{') else self.atom()
            v = {'\\sin': jsin, '\\cos': jcos, '\\tan': lambda u: jsin(u) / jcos(u), '\\arctan': jatan, '\\ln': jlog, '\\exp': jexp}[t](a)
            return jpow(v, exponent) if exponent is not None else v
        if t == 'e':
            if self.peek() == '^':
                self.take(); return jexp(self.group())
            return Jet.const(math.e)
        if t[0].isalpha():
            if t not in self.env:
                raise ValueError('unknown letter ' + t)
            return self.env[t]
        raise ValueError('unexpected token %s' % t)

def evaluate(text, x, constants):
    env = {'x': Jet([complex(x), 1.0])}
    for name, value in constants.items():
        env[name] = Jet.const(value)
    r = Reader(text, env)
    v = r.expr()
    if r.peek() is not None:
        raise ValueError('trailing ' + str(r.peek()))
    return v

def close(a, b):
    return abs(a - b) <= 1e-6 * (1 + abs(a) + abs(b))

# --- La costruzione dei problemi ---------------------------------------------

def basis_of(roots):
    """Le funzioni di base, come termini {(a, b): (P, Q)} e in LaTeX."""
    out = []
    for kind, a, b, m in roots:
        for j in range(m):
            mono = [Fr(0)] * j + [Fr(1)]
            if kind == 'real':
                out.append({(a, 0): (mono, [Fr(0)])})
            else:
                out.append({(a, b): (mono, [Fr(0)])})
                out.append({(a, b): ([Fr(0)], mono)})
    return out

def char_poly(roots):
    poly = [Fr(1)]
    for kind, a, b, m in roots:
        factor = [Fr(-a), Fr(1)] if kind == 'real' else [Fr(a * a + b * b), Fr(-2 * a), Fr(1)]
        for _ in range(m):
            poly = [sum(poly[i] * factor[k - i] for i in range(len(poly)) if 0 <= k - i < len(factor)) for k in range(len(poly) + len(factor) - 1)]
    return poly

def operator_tex(p):
    names = ['y', "y'", "y''", "y'''", 'y^{(4)}', 'y^{(5)}', 'y^{(6)}']
    terms = []
    for k in range(len(p) - 1, -1, -1):
        c = p[k]
        if c == 0:
            continue
        num = '' if abs(c) == 1 else frac_tex(abs(c))
        terms.append(('-' if c < 0 else '+') + ' ' + num + names[k])
    t = ' '.join(terms)
    return t[2:] if t.startswith('+ ') else '-' + t[2:]

def random_roots(rng, n):
    roots, left = [], n
    while left:
        if left >= 2 and rng.random() < 0.35:
            a, b = rng.randint(-2, 2), rng.randint(1, 3)
            if any(k == 'pair' and (aa, bb) == (a, b) for k, aa, bb, mm in roots):
                continue
            roots.append(('pair', a, b, 1))
            left -= 2
        else:
            r = rng.randint(-3, 3)
            m = 1 if left == 1 or rng.random() < 0.7 else 2
            if any(k == 'real' and a == r for k, a, b, mm in roots):
                continue
            roots.append(('real', r, 0, m))
            left -= m
    return roots

def random_particular(rng):
    a = rng.randint(-2, 2)
    b = rng.choice([0, 0, 1, 2])
    P = [Fr(rng.randint(-3, 3)) for _ in range(rng.randint(1, 2))]
    if all(c == 0 for c in P):
        P[0] = Fr(1)
    Q = [Fr(rng.randint(-3, 3)) for _ in range(len(P))] if b else [Fr(0)]
    return {(a, b): (P, Q)}

def solution_set(order, eq, ics=''):
    return '\\{y \\in C^{%d}(\\mathbb{R}) \\mid \\forall x \\in \\mathbb{R}\\ (%s)%s\\}' % (order, eq, ics)

def family_tex(yp, basis, names):
    pieces = [f_tex(yp)] if f_tex(yp) != '0' else []
    for name, f in zip(names, basis):
        pieces.append('%s%s' % (name, f_tex(f)))
    return ' + '.join(pieces) if pieces else '0'

def residual_check(text, p, f, constants, ics, points=(0.3, -0.7, 1.1)):
    """1 se la famiglia text soddisfa L[y] = f (e le condizioni) nei punti."""
    for x in points:
        g = evaluate(text, x, constants)
        lhs = sum(complex(p[k]) * g.c[k] * math.factorial(k) for k in range(len(p)))
        rhs = evaluate(f_tex(f), x, {}).c[0]
        if not close(lhs, rhs):
            return False
    for k, v in ics:
        g = evaluate(text, 0.0, constants)
        if not close(g.c[k] * math.factorial(k), complex(v)):
            return False
    return True

def run(executable, path):
    out = subprocess.run([executable, path], capture_output=True, text=True, timeout=600).stdout
    return [l for l in out.splitlines() if re.match(r'\s*\d+\. ', l)]

def fuzz(executable, seed, count, work):
    rng = random.Random(seed)
    os.makedirs(work, exist_ok=True)
    cases = []
    for c in range(count):
        n = rng.randint(1, 4)
        roots = random_roots(rng, n)
        p = char_poly(roots)
        yp = random_particular(rng)
        f = apply_operator(p, yp)
        if f_tex(f) == '0':
            yp = {}
        basis = basis_of(roots)
        names = ['c_{%d}' % (i + 1) for i in range(n)]
        eq = '%s = %s' % (operator_tex(p), f_tex(f))
        S = solution_set(n, eq)
        fam = '\\{x \\mapsto %s \\mid %s \\in \\mathbb{R}\\}' % (family_tex(yp, basis, names), ', '.join(names))
        # Una soluzione nota con costanti intere, e le sue condizioni in 0.
        d = [rng.randint(-2, 2) for _ in range(n)]
        y = dict(yp)
        for k, g in zip(d, basis):
            y = fadd(y, g, k)
        values, cur = [], y
        for k in range(n):
            values.append(at_zero(cur))
            cur = fder(cur)
        ics = ''.join(" \\land y%s(0) = %s" % ("'" * k if k < 4 else '', frac_tex(v)) for k, v in enumerate(values) if k < 4)
        if n == 4:
            ics = ''.join(" \\land %s(0) = %s" % (['y', "y'", "y''", "y'''"][k], frac_tex(v)) for k, v in enumerate(values))
        S0 = solution_set(n, eq, ics)
        ytex = f_tex(y)
        cases.append(('request', S, p, f, None, True))
        cases.append(('request-ivp', S0, p, f, list(enumerate(values)), True))
        cases.append(('true-family', '%s = %s' % (S, fam), p, f, None, True))
        cases.append(('true-ivp', '%s = \\{x \\mapsto %s\\}' % (S0, ytex), p, f, None, True))
        # Le varianti false.
        if n >= 2:
            fam_short = '\\{x \\mapsto %s \\mid %s \\in \\mathbb{R}\\}' % (family_tex(yp, basis[:-1], names[:-1]), ', '.join(names[:-1]))
            cases.append(('false-constant-missing', '%s = %s' % (S, fam_short), p, f, None, False))
        # Una sola funzione di base con l'esponente cambiato in uno che non è
        # radice: con radici simmetriche (+-2) cambiare il segno a tutte
        # darebbe la stessa famiglia, che è vera.
        def is_root(a, b):
            z = complex(a, b)
            return abs(sum(complex(c) * z ** k for k, c in enumerate(p))) < 1e-9
        (a0, b0), v0 = next(iter(basis[0].items()))
        changed = next((a1, b0) for a1 in (-a0, a0 + 1, a0 + 2, a0 + 3) if a1 != a0 and not is_root(a1, b0))
        flipped = [{changed: v0}] + basis[1:]
        cases.append(('false-sign', '%s = \\{x \\mapsto %s \\mid %s \\in \\mathbb{R}\\}' % (S, family_tex(yp, flipped, names), ', '.join(names)), p, f, None, False))
        wrong = fadd(y, {(7, 0): ([Fr(1)], [Fr(0)])}) if not yp else fadd(y, {k: (pscale(P, Fr(1, 2)), pscale(Q, Fr(1, 2))) for k, (P, Q) in yp.items()})
        cases.append(('false-particular', '%s = \\{x \\mapsto %s\\}' % (S0, f_tex(wrong)), p, f, None, False))
        moved = list(values)
        moved[-1] += 1
        ics_moved = ''.join(" \\land %s(0) = %s" % (['y', "y'", "y''", "y'''"][k], frac_tex(v)) for k, v in enumerate(moved))
        cases.append(('false-initial', '%s = \\{x \\mapsto %s\\}' % (solution_set(n, eq, ics_moved), ytex), p, f, None, False))
    path = os.path.join(work, 'fuzz_ode_%d.tex' % seed)
    with open(path, 'w') as out:
        out.write('\\begin{enumerate}\n')
        for kind, text, *_ in cases:
            out.write('\\item $\\displaystyle %s$\n' % text)
        out.write('\\end{enumerate}\n')
    verdicts = run(executable, path)
    stats = {}
    for (kind, text, p, f, ics, truth), line in zip(cases, verdicts):
        solved = 'SOLVED' in line
        proved = 'PROVED' in line and 'NOT PROVED' not in line
        false = 'FALSE' in line
        key = kind + (' decided' if (solved or proved or false) else ' open')
        stats[key] = stats.get(key, 0) + 1
        if truth and false:
            print('BUG: a true statement is called false: %s\n  %s' % (text, line.strip()))
        if not truth and (proved or solved):
            print('BUG: a false statement is proved: %s\n  %s' % (text, line.strip()))
        if kind.startswith('request') and solved:
            answer = line[line.index('\\{x \\mapsto'):].strip() if '\\{x \\mapsto' in line else ''
            m = re.match(r'\\\{x \\mapsto (.*?)(?: \\mid (.*) \\in \\mathbb\{R\})?\\\}$', answer)
            try:
                body = m.group(1)
                names = [s.strip() for s in m.group(2).split(',')] if m.group(2) else []
                for trial in range(2):
                    constants = {re.sub(r'_\{(\d+)\}', r'_\1', name): (trial + 1) * (i + 2) * 0.37 for i, name in enumerate(names)}
                    if not residual_check(body, p, f, constants, ics or []):
                        print('BUG: a solved request does not satisfy the equation: %s\n  %s' % (text, answer))
                        break
                if kind == 'request' and len(names) != len(p) - 1:
                    print('BUG: a solved request has %d constants for order %d: %s' % (len(names), len(p) - 1, text))
            except Exception as error:
                print('SUSPECT: the answer cannot be read here (%s): %s' % (error, answer))
        elif truth and os.environ.get('FUZZ_NOTES') and not (solved or proved):
            print('NOTE: not decided: %s\n  %s' % (text, line.strip()))
    if len(verdicts) != len(cases):
        print('BUG: %d verdicts for %d statements' % (len(verdicts), len(cases)))
    print('seed %d: %d statements; %s' % (seed, len(cases), ', '.join('%s %d' % kv for kv in sorted(stats.items()))))

# --- Le equazioni lineari a coefficienti variabili (capitoli 590-592) ----------

def ptrim(p):
    p = [Fr(c) for c in p]
    while len(p) > 1 and p[-1] == 0:
        p.pop()
    return p

def pmul(p, q):
    out = [Fr(0)] * (len(p) + len(q) - 1)
    for i, a in enumerate(p):
        for j, b in enumerate(q):
            out[i + j] += a * b
    return ptrim(out)

def pdivide(p, q):
    """Quoziente e resto di p per q."""
    p, q = ptrim(p), ptrim(q)
    quotient = [Fr(0)] * max(1, len(p) - len(q) + 1)
    while len(p) >= len(q) and p != [0]:
        k, c = len(p) - len(q), p[-1] / q[-1]
        quotient[k] = c
        p = ptrim(padd(p, [Fr(0)] * k + pscale(q, -c)))
        if len(q) == 1 and p == [0]:
            break
    return ptrim(quotient), p

def pgcd(p, q):
    p, q = ptrim(p), ptrim(q)
    while q != [0]:
        p, q = q, pdivide(p, q)[1]
    return pscale(p, 1 / p[-1])

def rat(p, q=(1,)):
    """La frazione p/q ridotta, con il denominatore monico."""
    p, q = ptrim(p), ptrim(q)
    g = pgcd(p, q) if p != [0] else q
    p, q = pdivide(p, g)[0], pdivide(q, g)[0]
    return pscale(p, 1 / q[-1]), pscale(q, 1 / q[-1])

def radd(a, b):
    return rat(padd(pmul(a[0], b[1]), pmul(b[0], a[1])), pmul(a[1], b[1]))

def rmul(a, b):
    return rat(pmul(a[0], b[0]), pmul(a[1], b[1]))

def rinv(a):
    return rat(a[1], a[0])

def rder(a):
    return rat(padd(pmul(pder(a[0]), a[1]), pscale(pmul(a[0], pder(a[1])), -1)), pmul(a[1], a[1]))

def rat_tex(a):
    if a[1] == [1]:
        return poly_tex(a[0])
    return '\\frac{%s}{%s}' % (poly_tex(a[0]), poly_tex(a[1]))

def jatan(u):
    d = Jet([(k + 1) * u.c[k + 1] for k in range(K - 1)]) / (Jet.const(1) + u * u)
    return Jet([cmath.atan(u.c[0])] + [d.c[k - 1] / k for k in range(1, K)])

ONE, ZERO = rat([1]), rat([0])
# Le sostituzioni g: g', e^{ag} (a intero) e g in LaTeX.
CHANGES = {
    'x': (rat([1]), lambda a: 'e^{%sx}' % frac_tex(a), 'x', False),
    'x^{2}': (rat([0, 2]), lambda a: 'e^{%sx^{2}}' % frac_tex(a), 'x^{2}', True),
    '1/x': (rat([-1], [0, 0, 1]), lambda a: 'e^{\\frac{%d}{x}}' % a, '\\frac{1}{x}', True),
    'ln x': (rat([1], [0, 1]), lambda a: 'x^{%s}' % frac_tex(a), '\\ln(x)', True),
}

def variable_problem(rng):
    """Un operatore P((1/g')(D - r)) con r = u'/u e g' razionali: le sue
    soluzioni sono u w(g), con w soluzione dell'equazione a coefficienti
    costanti di polinomio P. Ritorna i coefficienti polinomiali A_k, la base
    in LaTeX, u in LaTeX, l'intervallo e tre punti."""
    n = rng.choice([1, 2, 2, 2, 3])
    name = rng.choice(list(CHANGES))
    slope, exponential, inside, singular = CHANGES[name]
    a = rng.choice([Fr(0), Fr(0), Fr(1), Fr(2), Fr(-1), Fr(1, 2), Fr(-1, 2)])
    b = rng.choice([0, 0, 1, -1, 2])
    c, d = rng.choice([0, 0, 1, -1, 2]), rng.choice([0, 0, 0, 1, -1])
    r = radd(radd(rat([a], [0, 1]), rat([b], [1, 1])), rat([c, 2 * d]))
    singular = singular or a != 0
    factors = []
    if a:
        factors.append('x^{%s}' % frac_tex(a))
    if b:
        factors.append('(x + 1)^{%d}' % b)
    if c or d:
        factors.append('e^{%s}' % poly_tex([0, c, d]))
    u = ' '.join(factors) or '1'
    roots = random_roots(rng, n)
    p = char_poly(roots)
    L, total = [ONE], [ZERO] * (n + 1)
    for k in range(n + 1):
        for j, coefficient in enumerate(L):
            total[j] = radd(total[j], rmul(rat([p[k]]), coefficient))
        step = [ZERO] * (len(L) + 1)
        for j, coefficient in enumerate(L):
            step[j] = radd(step[j], radd(rder(coefficient), rmul(rat([-1]), rmul(r, coefficient))))
            step[j + 1] = radd(step[j + 1], coefficient)
        L = [rmul(rinv(slope), coefficient) for coefficient in step]
    common = [Fr(1)]
    for q in total:
        common = pdivide(pmul(common, q[1]), pgcd(common, q[1]))[0]
    A = [pmul(q[0], pdivide(common, q[1])[0]) for q in total]
    content = A[0]
    for q in A[1:]:
        content = pgcd(content, q) if content != [0] else pscale(q, 1 / q[-1])
    A = [pdivide(q, content)[0] for q in A]
    scale = math.lcm(*[c.denominator for q in A for c in q])
    A = [pscale(q, scale) for q in A]
    if singular or b < 0 or any(abs(evaluate(poly_tex(A[-1]), x / 8, {}).c[0]) < 1e-9 for x in range(-80, 81)):
        interval, points = rng.choice([('(0, +\\infty)', (0.4, 1.3, 2.7)), ('(1, +\\infty)', (1.2, 1.9, 3.1)), ('(\\frac{1}{2}, 3)', (0.7, 1.4, 2.6))])
    else:
        interval, points = '\\mathbb{R}', (-0.7, 0.3, 1.1)
    basis = []
    for kind, ra, rb, m in roots:
        for j in range(m):
            front = [u] if u != '1' else []
            if j:
                front.append('(%s)^{%d}' % (inside, j) if j > 1 else inside)
            if ra:
                front.append(exponential(ra))
            for wave in ('cos', 'sin') if kind == 'pair' else (None,):
                pieces = front + (['\\%s(%s)' % (wave, inside if rb == 1 else '%d%s' % (rb, inside))] if wave else [])
                basis.append(' '.join(pieces) or '1')
    return n, A, basis, u, interval, points

def variable_equation(A, multiplier):
    names = ['y', "y'", "y''", "y'''"]
    terms = ['(%s) %s' % (poly_tex(q), names[k]) for k, q in reversed(list(enumerate(A))) if ptrim(q) != [0]]
    body = ' + '.join(terms)
    return '(%s) (%s)' % (multiplier, body) if multiplier else body

def solves(A, text, forcing, constants, points):
    """1 se L y = forcing nei punti, per y scritta in text. Gli addendi di L y
    possono essere enormi e cancellarsi: il residuo si misura su di loro."""
    for x in points:
        g = evaluate(text, x, constants)
        terms = [evaluate(poly_tex(q), x, {}).c[0] * g.c[k] * math.factorial(k) for k, q in enumerate(A)]
        terms.append(-evaluate(forcing, x, {}).c[0])
        if abs(sum(terms)) > 1e-9 * sum(abs(t) for t in terms) + 1e-12:
            return False
    return True

def independent(texts, points):
    """1 se le funzioni texts sono indipendenti: il determinante delle derivate
    in uno dei punti non è nullo."""
    for x in points:
        rows = [[evaluate(t, x, {}).c[k] * math.factorial(k) for k in range(len(texts))] for t in texts]
        det, m = 1, [row[:] for row in rows]
        for i in range(len(m)):
            j = max(range(i, len(m)), key=lambda j: abs(m[j][i]))
            m[i], m[j] = m[j], m[i]
            det *= m[i][i] / max(1e-300, max(abs(v) for v in m[i]))
            if abs(m[i][i]) < 1e-12:
                det = 0
                break
            for j in range(i + 1, len(m)):
                q = m[j][i] / m[i][i]
                m[j] = [v - q * w for v, w in zip(m[j], m[i])]
        if abs(det) > 1e-9:
            return True
    return False

def set_tex(texts, particular):
    names = ['c_{%d}' % (i + 1) for i in range(len(texts))]
    body = ' + '.join(([particular] if particular != '0' else []) + ['%s (%s)' % pair for pair in zip(names, texts)])
    return '\\{x \\mapsto %s%s\\}' % (body or '0', ' \\mid %s \\in \\mathbb{R}' % ', '.join(names) if names else '')

def fuzz_variable(executable, seed, count, work):
    rng = random.Random(seed)
    os.makedirs(work, exist_ok=True)
    cases = []
    for c in range(count):
        n, A, basis, u, interval, points = variable_problem(rng)
        # La soluzione particolare: razionale, oppure u per una frazione.
        particular, forcing = '0', '0'
        if rng.random() < 0.6:
            v = rat([rng.randint(-3, 3) for _ in range(3)], [[1], [1], [0, 1], [1, 1]][rng.randint(0, 3 if interval != '\\mathbb{R}' else 1)])
            if v[0] != [0]:
                value, derivative = ZERO, v
                for q in A:
                    value = radd(value, rmul(rat(q), derivative))
                    derivative = rder(derivative)
                if value[0] != [0]:
                    particular, forcing = '(%s)' % rat_tex(v), rat_tex(value)
        if not all(solves(A, t, '0', {}, points) for t in basis) or not solves(A, particular, forcing, {}, points) or not independent(basis, points):
            print('BUG: the oracle contradicts itself')
            continue
        multiplier = rng.choice(['', '', '', 'e^{x}', '1 + x^{2}', '2 + \\cos x'])
        eq = '%s = %s' % (variable_equation(A, multiplier), forcing if not multiplier or forcing == '0' else '(%s) (%s)' % (multiplier, forcing))
        S = '\\{y \\in C^{%d}(%s) \\mid \\forall x \\in %s\\ (%s)%s\\}'
        whole = S % (n, interval, interval, eq, '')
        at = 1 if interval[:2] != '(1' else 2
        values = [Fr(rng.randint(-3, 3)) for _ in range(n)]
        ics = ''.join(" \\land y%s(%d) = %s" % ("'" * k, at, frac_tex(v)) for k, v in enumerate(values))
        data = (A, forcing, n, points)
        cases.append(('request', whole, data, None, True))
        cases.append(('request-ivp', S % (n, interval, interval, eq, ics), data, (at, values), True))
        cases.append(('true-family', '%s = %s' % (whole, set_tex(basis, particular)), data, None, True))
        if n > 1:
            cases.append(('false-constant-missing', '%s = %s' % (whole, set_tex(basis[1:], particular)), data, None, False))
        bent = '%s x' % basis[0] if basis[0] != '1' else 'x'
        if not solves(A, bent, '0', {}, points):
            cases.append(('false-basis', '%s = %s' % (whole, set_tex([bent] + basis[1:], particular)), data, None, False))
        moved = '%s + %s' % (particular, frac_tex(Fr(1, 7)))
        if not solves(A, moved, forcing, {}, points):
            cases.append(('false-particular', '%s = %s' % (whole, set_tex(basis, moved)), data, None, False))
        # Una costante anche dentro un esponenziale: c - e^{c} non supera -1,
        # e la famiglia, fatta di soluzioni, non le contiene tutte.
        hidden = rng.choice(['(c_{1} - e^{c_{1}})', '(e^{c_{1}} - c_{1})', '(c_{1} - e^{2c_{1}})'])
        cases.append(('false-hidden-constant', '%s = %s' % (whole, set_tex(basis, particular).replace('c_{1}', hidden, 1)), data, None, False))
        # Un punto singolare dentro R: x^a a destra e 0 a sinistra è un'altra
        # soluzione di classe C^n se a > n.
        k = rng.choice([1, 2])
        powers = sorted(rng.sample(range(1, 6), k))
        if powers[-1] <= k:
            powers[-1] = k + 2
        euler = [[0, 1], [-powers[0]]] if k == 1 else [[0, 0, 1], [0, 1 - powers[0] - powers[1]], [powers[0] * powers[1]]]
        glue = variable_equation(list(reversed(euler)), rng.choice(['1 + e^{x}', 'e^{x}', '1 + x^{2}', '2 + \\sin x', '']))
        R = '\\mathbb{R}'
        cases.append(('false-glue', '%s = %s' % (S % (k, R, R, glue + ' = 0', ''), set_tex(['x^{%d}' % e for e in powers], '0')), data, None, False))
    path = os.path.join(work, 'fuzz_ode_variable_%d.tex' % seed)
    with open(path, 'w') as out:
        out.write('\\begin{enumerate}\n')
        for case in cases:
            out.write('\\item $\\displaystyle %s$\n' % case[1])
        out.write('\\end{enumerate}\n')
    verdicts = run(executable, path)
    stats = {}
    for (kind, text, (A, forcing, n, points), ics, truth), line in zip(cases, verdicts):
        solved, false = ' SOLVED ' in line, re.match(r'\s*\d+\. FALSE', line)
        proved = re.match(r'\s*\d+\. PROVED', line)
        key = kind + (' decided' if solved or proved or false else ' open')
        stats[key] = stats.get(key, 0) + 1
        if truth and false:
            print('BUG: a true statement is called false: %s\n  %s' % (text, line.strip()))
        if not truth and (proved or solved):
            print('BUG: a false statement is proved: %s\n  %s' % (text, line.strip()))
        if kind.startswith('request') and solved:
            # La costante sola si chiama c: qui ha il nome delle altre.
            answer = re.sub(r'(?<![A-Za-z\\])c(?![A-Za-z_])', 'c_{1}', line[line.index('\\{x \\mapsto'):].strip())
            m = re.match(r'\\\{x \\mapsto (.*?)(?: \\mid (.*) \\in \\mathbb\{R\})?\\\}$', answer)
            try:
                body = m.group(1)
                names = [re.sub(r'_\{(\d+)\}', r'_\1', s.strip()) for s in m.group(2).split(',')] if m.group(2) else []
                right = solves(A, body, forcing, {name: 0.41 * (i + 2) for i, name in enumerate(names)}, points)
                right = right and len(names) == (0 if ics else n)
                if right and names:
                    zero = {name: 0 for name in names}
                    pieces = ['(%s) - (%s)' % (re.sub(r'c_\{%d\}' % (i + 1), '1', re.sub(r'c_\{(?!%d\})\d+\}' % (i + 1), '0', body)),
                                               re.sub(r'c_\{\d+\}', '0', body)) for i in range(len(names))]
                    right = independent(pieces, points)
                if right and ics:
                    g = evaluate(body, ics[0], {})
                    right = all(close(g.c[k] * math.factorial(k), complex(v)) for k, v in enumerate(ics[1]))
                if not right:
                    print('BUG: a solved request has a wrong answer: %s\n  %s' % (text, answer))
            except Exception as error:
                print('SUSPECT: the answer cannot be read here (%s): %s' % (error, answer))
        elif os.environ.get('FUZZ_NOTES') and truth and not (solved or proved):
            print('NOTE: %s not decided: %s\n  %s' % (kind, text, line.strip()))
    if len(verdicts) != len(cases):
        print('BUG: %d verdicts for %d statements' % (len(verdicts), len(cases)))
    print('seed %d: %d statements; %s' % (seed, len(cases), ', '.join('%s %d' % kv for kv in sorted(stats.items()))))

# --- I sistemi lineari del primo ordine (capitoli 593-595) ---------------------

def unimodular(rng, n):
    """Una matrice intera P di determinante +-1 e la sua inversa, prodotti di
    operazioni elementari e delle loro inverse."""
    P = [[int(i == j) for j in range(n)] for i in range(n)]
    Q = [row[:] for row in P]
    for _ in range(rng.randint(1, 2 * n)):
        i, j = rng.sample(range(n), 2)
        k = rng.choice([-2, -1, 1, 2])
        for r in range(n):
            P[r][j] += k * P[r][i]              # P E, con E = 1 + k e_i e_j^T
        for c in range(n):
            Q[i][c] -= k * Q[j][c]              # E^{-1} Q
    return P, Q

def matmul(A, B):
    return [[sum(A[i][k] * B[k][j] for k in range(len(B))) for j in range(len(B[0]))] for i in range(len(A))]

def system_problem(rng):
    """A = P J P^{-1} e le soluzioni di base di y' = A y come colonne di
    P e^{J x}: elenchi di componenti nell'algebra delle funzioni
    e^{ax}(P cos bx + Q sin bx). Anche se J ha soli blocchi 1x1."""
    n = rng.choice([2, 2, 3])
    J, columns, i, diagonal = [[0] * n for _ in range(n)], [], 0, True
    def term(a, b, P, Q):
        return {(Fr(a), Fr(b)): ([Fr(c) for c in P], [Fr(c) for c in Q])}
    while i < n:
        kind = rng.choice(['real', 'real', 'jordan', 'pair']) if n - i >= 2 else 'real'
        a = rng.randint(-3, 3)
        if kind == 'real':
            J[i][i] = a
            columns.append({i: term(a, 0, [1], [0])})
            i += 1
            continue
        diagonal = False
        if kind == 'jordan':
            J[i][i] = J[i + 1][i + 1] = a
            J[i][i + 1] = 1
            columns += [{i: term(a, 0, [1], [0])}, {i: term(a, 0, [0, 1], [0]), i + 1: term(a, 0, [1], [0])}]
        else:
            b = rng.randint(1, 3)
            J[i][i] = J[i + 1][i + 1] = a
            J[i][i + 1], J[i + 1][i] = b, -b
            columns += [{i: term(a, b, [1], [0]), i + 1: term(a, b, [0], [-1])}, {i: term(a, b, [0], [1]), i + 1: term(a, b, [1], [0])}]
        i += 2
    P, Q = unimodular(rng, n)
    basis = []
    for column in columns:
        vector = []
        for r in range(n):
            f = {}
            for k, g in column.items():
                f = fadd(f, g, P[r][k])
            vector.append(f)
        basis.append(vector)
    return n, matmul(matmul(P, J), Q), basis, diagonal

def nonzero(f):
    return any(any(c != 0 for c in P) or (key[1] != 0 and any(c != 0 for c in Q)) for key, (P, Q) in f.items())

def signed_sum(pieces):
    """Una somma di coppie (coefficiente, fattore): 0 se sono tutte nulle."""
    text = ''
    for c, factor in pieces:
        if c == 0:
            continue
        size = '' if abs(c) == 1 and factor else frac_tex(abs(c))
        text += (' - ' if c < 0 else ' + ' if text else '') + size + (' ' + factor if size and factor else factor)
    return text.strip() or '0'

def splits(text):
    """Le componenti di una coppia ordinata scritta (a, b, ...)."""
    text = text.strip()
    if text.startswith('\\left('):
        text = text[5:-7] + ')'
    parts, depth, start = [], 0, 1
    for i, ch in enumerate(text):
        if ch in '({':
            depth += 1
        if ch in ')}':
            depth -= 1
        if (ch == ',' and depth == 1) or (ch == ')' and depth == 0):
            parts.append(text[start:i])
            start = i + 1
    return parts

def system_solves(A, texts, forcing, constants, points, euler):
    """1 se le funzioni texts risolvono y' = A y + f (o x y' = A y) nei punti,
    con il residuo misurato sui suoi addendi."""
    for x in points:
        y = [evaluate(t, x, constants) for t in texts]
        for i, row in enumerate(A):
            terms = [y[i].c[1] * (x if euler else 1)] + [-float(a) * y[j].c[0] for j, a in enumerate(row)] + [-evaluate(forcing[i], x, {}).c[0]]
            if abs(sum(terms)) > 1e-8 * sum(abs(t) for t in terms) + 1e-12:
                return False
    return True

def numeric_rank(rows):
    """Il rango di una matrice di numeri, con pivot relativo alla riga."""
    m, rank = [row[:] for row in rows], 0
    scale = [max([abs(v) for v in row] + [1e-300]) for row in m]
    for col in range(len(m[0]) if m else 0):
        best = max(range(rank, len(m)), key=lambda j: abs(m[j][col]) / scale[j], default=None)
        if best is None or abs(m[best][col]) < 1e-9 * scale[best]:
            continue
        m[rank], m[best] = m[best], m[rank]
        scale[rank], scale[best] = scale[best], scale[rank]
        for j in range(rank + 1, len(m)):
            q = m[j][col] / m[rank][col]
            m[j] = [v - q * w for v, w in zip(m[j], m[rank])]
        rank += 1
        if rank == len(m):
            break
    return rank

def system_family(particular, basis, names):
    """La famiglia come testo: particular e basis sono elenchi di componenti
    già scritte."""
    out = []
    for i in range(len(particular)):
        pieces = [particular[i]] if particular[i] != '0' else []
        pieces += ['%s (%s)' % (name, vector[i]) for name, vector in zip(names, basis) if vector[i] != '0']
        out.append(' + '.join(pieces) or '0')
    unique = list(dict.fromkeys(names))
    return '\\{x \\mapsto (%s)%s\\}' % (', '.join(out), ' \\mid %s \\in \\mathbb{R}' % ', '.join(unique) if unique else '')

def fuzz_systems(executable, seed, count, work):
    rng = random.Random(seed)
    os.makedirs(work, exist_ok=True)
    cases = []
    for c in range(count):
        n, A, basis, diagonal = system_problem(rng)
        # Con J diagonale anche il sistema di Eulero x y' = A y: x^a per e^{ax}.
        euler = diagonal and rng.random() < 0.3
        particular = [{} for _ in range(n)]
        if not euler and rng.random() < 0.6:
            particular = [random_particular(rng) if rng.random() < 0.8 else {} for _ in range(n)]
        forcing = []
        for i in range(n):
            f = fder(particular[i])
            for j in range(n):
                f = fadd(f, particular[j], -A[i][j])
            forcing.append(f)
        written = [[f_tex(f) if nonzero(f) else '0' for f in vector] for vector in basis]
        if euler:
            written = [[' + '.join('(%s) x^{%s}' % (poly_tex(P), frac_tex(a)) for (a, b), (P, Q) in f.items() if any(P)) or '0' for f in vector] for vector in basis]
        yp = [f_tex(f) if nonzero(f) else '0' for f in particular]
        ft = [f_tex(f) if nonzero(f) else '0' for f in forcing]
        points = (0.4, 1.3, 2.1) if euler else (0.3, -0.7, 1.1)
        data = (A, ft, points, euler)
        # L'oracolo si controlla: le due strade, algebra esatta e getti.
        if not all(system_solves(A, v, ['0'] * n, {}, points, euler) for v in written) or not system_solves(A, yp, ft, {}, points, euler):
            print('BUG: the oracle contradicts itself')
            continue
        # Le equazioni: M y' = M A y + M f con M invertibile, spesso l'identità.
        M = unimodular(rng, n)[0] if rng.random() < 0.3 else [[int(i == j) for j in range(n)] for i in range(n)]
        MA = matmul(M, A)
        names = ['y_{%d}' % (i + 1) for i in range(n)]
        lines = []
        for i in range(n):
            left = signed_sum([(M[i][j], ('x ' if euler else '') + names[j] + "'") for j in range(n)])
            right = signed_sum([(MA[i][j], names[j]) for j in range(n)])
            f = {}
            for j in range(n):
                f = fadd(f, forcing[j], M[i][j])
            if nonzero(f):
                right = f_tex(f) if right == '0' else right + ' + ' + f_tex(f)
            lines.append('%s = %s' % (left, right))
        eq = ' \\land '.join(lines)
        I = '(0, +\\infty)' if euler else '\\mathbb{R}'
        def system(ics=''):
            return '\\{(%s) \\in C^{1}(%s)^{%d} \\mid \\forall x \\in %s\\ (%s)%s\\}' % (', '.join(names), I, n, I, eq, ics)
        constants = ['c_{%d}' % (i + 1) for i in range(n)]
        at = 1 if euler else 0
        # Una soluzione nota: la combinazione con costanti d, e i suoi valori.
        d = [rng.randint(-2, 2) for _ in range(n)]
        solution, values = [], []
        for i in range(n):
            pieces = [yp[i]] if yp[i] != '0' else []
            pieces += ['%s (%s)' % (frac_tex(k) if k >= 0 else '(%d)' % k, v[i]) for k, v in zip(d, written) if k and v[i] != '0']
            solution.append(' + '.join(pieces) or '0')
            if euler:
                values.append(sum(k * sum(P[0] for P, Q in v[i].values()) for k, v in zip(d, basis)))
            else:
                values.append(at_zero(particular[i]) + sum(k * at_zero(v[i]) for k, v in zip(d, basis)))
        def ics(numbers):
            return ''.join(' \\land %s(%d) = %s' % (names[i], at, frac_tex(v)) for i, v in enumerate(numbers))
        whole = system()
        cases.append(('request', whole, data, None, True))
        cases.append(('request-ivp', system(ics(values)), data, (at, values), True))
        cases.append(('true-family', '%s = %s' % (whole, system_family(yp, written, constants)), data, None, True))
        cases.append(('true-ivp', '%s = %s' % (system(ics(values)), system_family(solution, [], [])), data, None, True))
        cases.append(('false-constant-missing', '%s = %s' % (whole, system_family(yp, written[1:], constants[1:])), data, None, False))
        cases.append(('false-constant-repeated', '%s = %s' % (whole, system_family(yp, written, [constants[0]] + constants[:-1])), data, None, False))
        k, i = rng.randrange(n), rng.randrange(n)
        bent = [v[:] for v in written]
        bent[k][i] = '%s + %s' % (bent[k][i], rng.choice(['1', 'x', 'e^{x}'])) if bent[k][i] != '0' else '1'
        if not system_solves(A, bent[k], ['0'] * n, {}, points, euler):
            cases.append(('false-basis', '%s = %s' % (whole, system_family(yp, bent, constants)), data, None, False))
        moved = yp[:]
        moved[i] = '%s + \\frac{1}{7}' % yp[i]
        if not system_solves(A, moved, ft, {}, points, euler):
            cases.append(('false-particular', '%s = %s' % (whole, system_family(moved, written, constants)), data, None, False))
        hidden = rng.choice(['(c_{1} - e^{c_{1}})', '(e^{c_{1}} - c_{1})', '(c_{1}^{2})'])
        cases.append(('false-hidden-constant', '%s = %s' % (whole, system_family(yp, written, constants).replace('c_{1} (', hidden + ' (')), data, None, False))
        wrong = values[:]
        wrong[i] += 1
        cases.append(('false-initial', '%s = %s' % (system(ics(wrong)), system_family(solution, [], [])), data, None, False))
    path = os.path.join(work, 'fuzz_ode_systems_%d.tex' % seed)
    with open(path, 'w') as out:
        out.write('\\begin{enumerate}\n' + ''.join('\\item $\\displaystyle %s$\n' % case[1] for case in cases) + '\\end{enumerate}\n')
    verdicts = run(executable, path)
    stats = {}
    for (kind, text, (A, ft, points, euler), ics, truth), line in zip(cases, verdicts):
        solved, false = ' SOLVED ' in line, re.match(r'\s*\d+\. FALSE', line)
        proved = re.match(r'\s*\d+\. PROVED', line)
        key = kind + (' decided' if solved or proved or false else ' open')
        stats[key] = stats.get(key, 0) + 1
        if truth and false:
            print('BUG: a true statement is called false: %s\n  %s' % (text, line.strip()))
        if not truth and (proved or solved):
            print('BUG: a false statement is proved: %s\n  %s' % (text, line.strip()))
        if kind.startswith('request') and solved:
            answer = line[line.index('\\{x \\mapsto'):].strip()
            m = re.match(r'\\\{x \\mapsto (.*?)(?: \\mid (.*) \\in \\mathbb\{R\})?\\\}$', answer)
            try:
                parts, n = splits(m.group(1)), len(A)
                names = [re.sub(r'_\{(\d+)\}', r'_\1', s.strip()) for s in m.group(2).split(',')] if m.group(2) else []
                right = len(parts) == n and len(names) == (0 if ics else n)
                right = right and system_solves(A, parts, ft, {name: 0.41 * (i + 2) for i, name in enumerate(names)}, points, euler)
                if right and names:
                    zero = [evaluate(p, points[0], {name: 0 for name in names}).c[0] for p in parts]
                    rows = [[evaluate(p, points[0], {name: int(name == one) for name in names}).c[0] - z for p, z in zip(parts, zero)] for one in names]
                    right = numeric_rank(rows) == n
                if right and ics:
                    right = all(close(evaluate(p, ics[0], {}).c[0], complex(v)) for p, v in zip(parts, ics[1]))
                if not right:
                    print('BUG: a solved request has a wrong answer: %s\n  %s' % (text, answer))
            except Exception as error:
                print('SUSPECT: the answer cannot be read here (%s): %s' % (error, answer))
        elif os.environ.get('FUZZ_NOTES') and truth and not (solved or proved):
            print('NOTE: %s not decided: %s\n  %s' % (kind, text, line.strip()))
    if len(verdicts) != len(cases):
        print('BUG: %d verdicts for %d statements' % (len(verdicts), len(cases)))
    print('seed %d: %d statements; %s' % (seed, len(cases), ', '.join('%s %d' % kv for kv in sorted(stats.items()))))

# --- I certificati alterati ---------------------------------------------------

def tree_of(text):
    """L'albero di un'espressione del certificato: liste e parole."""
    stack, top = [], []
    for token in re.findall(r'[()]|[^\s()]+', text):
        if token == '(':
            stack.append(top)
            top = []
        elif token == ')':
            done, top = top, stack.pop()
            top.append(done)
        else:
            top.append(token)
    return top[0]

def numbers_of(line):
    """I numeri chiusi di una voce, scritti come alberi; None per un infinito."""
    return [None if isinstance(t, str) and 'inf' in t else tree_jet(t, {}).c[0].real for t in tree_of('(%s)' % line)]

def tree_jet(t, env):
    if isinstance(t, str):
        return env[t] if t in env else Jet.const(math.pi if t == 'pi' else math.e if t == 'e' else int(t))
    a = [tree_jet(u, env) for u in t[1:]]
    if t[0] in ('sqrt', 'root'):
        index = 2 if t[0] == 'sqrt' else round(a[0].c[0].real)
        if a[-1].c[0].real < 0 and index % 2 == 0:
            raise ValueError('a root of a negative number')
        return jpow(a[-1], Jet.const(1 / index)) if a[-1].c[0].real > 0 else -jpow(-a[-1], Jet.const(1 / index))
    if t[0] == 'ln' and a[0].c[0].real <= 0:
        raise ValueError('the logarithm of a negative number')
    if t[0] == 'lnabs':
        return jlog(a[0] if a[0].c[0].real >= 0 else -a[0])
    if t[0] == '-':
        return a[0] - a[1]
    if t[0] == 'abs':
        return a[0] if a[0].c[0].real >= 0 else -a[0]
    return {'+': lambda u, v: u + v, '*': lambda u, v: u * v, '/': lambda u, v: u / v, '^': jpow, 'neg': lambda u: -u, 'exp': jexp,
            'sin': jsin, 'cos': jcos, 'atan': jatan, 'ln': jlog}[t[0]](*a)

def tree_size(t, env, sizes):
    """La somma dei moduli degli addendi di t: l'errore di arrotondamento del
    suo valore è una piccola frazione di questa. sizes dà la grandezza delle
    lettere che sono già il risultato di un conto."""
    if isinstance(t, str):
        return sizes.get(t, abs(tree_jet(t, env).c[0]))
    if t[0] in ('+', '-', '*', 'neg'):
        parts = [tree_size(u, env, sizes) for u in t[1:]]
        return math.prod(parts) if t[0] == '*' else sum(parts)
    if t[0] == '/':
        return tree_size(t[1], env, sizes) / abs(tree_jet(t[2], env).c[0])
    return abs(tree_jet(t, env).c[0])

def vanishes(t, env, sizes):
    """1 se t vale zero, a meno degli arrotondamenti."""
    return abs(tree_jet(t, env).c[0]) <= 1e-9 * tree_size(t, env, sizes) + 1e-9

def coefficient(t, env, name):
    """La derivata parziale di t rispetto alla lettera name nel punto env: un
    getto che varia solo in name. Sommare 1 al valore di name e sottrarre non
    va bene: accanto a e^{35} l'1 si perde nell'arrotondamento."""
    flat = {k: Jet([v.c[0], 1.0 if k == name else 0.0]) for k, v in env.items()}
    return tree_jet(t, flat).c[1].real

def certificate_true(body):
    """1 se il certificato ode (claim equal) afferma il vero, per quanto si
    vede in 60 punti: la famiglia risolve l'equazione con due scelte delle
    costanti, le derivate scritte sono le sue, il coefficiente della derivata
    più alta non si annulla, le costanti sono tante quanto l'ordine e danno
    funzioni indipendenti."""
    fields = {}
    for line in body.splitlines():
        words = line.split(None, 1)
        fields.setdefault(words[0], []).append(words[1] if len(words) > 1 else '')
    x, unknown = fields['variable'][0], fields['unknown'][0].split()
    order = len(unknown) - 1
    ends = numbers_of(fields['interval'][0])
    low = ends[0] if ends[0] is not None else (ends[1] if ends[1] is not None else 0) - 5
    high = ends[1] if ends[1] is not None else low + 8
    if low >= high:
        return False
    equation, family = tree_of(fields['equation'][0]), tree_of(fields['family'][0])
    derivatives = [tree_of(d.split(None, 1)[1]) for d in fields.get('derivative', [])]
    constants = fields.get('constants', [''])[0].split()
    initial = [numbers_of(line) for line in fields.get('initial', [])]
    if len(constants) != (0 if initial else order):
        return False
    try:
        for choice in range(2):
            values = {name: Jet.const(0.43 * (i + 1) * (1 - 2 * choice) + choice) for i, name in enumerate(constants)}
            for k, at, wanted in initial:
                g = tree_jet(family, dict(values, **{x: Jet([complex(at), 1.0])}))
                if not low < at < high or not close(g.c[int(k)] * math.factorial(int(k)), wanted):
                    return False
            sign = 0
            for i in range(60):
                env = dict(values, **{x: Jet([complex(low + (high - low) * (i + 0.5) / 60), 1.0])})
                g = tree_jet(family, env)
                for k, d in enumerate(derivatives):
                    if not close(tree_jet(d, env).c[0], g.c[k + 1] * math.factorial(k + 1)):
                        return False
                state = {name: Jet.const(g.c[k] * math.factorial(k)) for k, name in enumerate(unknown)}
                sizes = {name: tree_size(t, env, {}) for name, t in zip(unknown, [family] + derivatives)}
                if not vanishes(equation, dict(env, **state), sizes):
                    return False
                lead = coefficient(equation, dict(env, **state), unknown[-1])
                if abs(lead) < 1e-9 or sign * lead < 0:
                    return False
                sign = lead
        middle = Jet([complex(low + (high - low) * 0.37), 1.0])
        zero = tree_jet(family, dict({name: Jet.const(0) for name in constants}, **{x: middle}))
        rows = [(tree_jet(family, dict({name: Jet.const(name == one) for name in constants}, **{x: middle})) - zero).c[:order] for one in constants]
        for i in range(len(rows)):
            j = max(range(i, len(rows)), key=lambda j: abs(rows[j][i]))
            rows[i], rows[j] = rows[j], rows[i]
            if abs(rows[i][i]) < 1e-9 * max(map(abs, rows[i])) or rows[i][i] == 0:
                return False
            for j in range(i + 1, len(rows)):
                q = rows[j][i] / rows[i][i]
                rows[j] = [v - q * w for v, w in zip(rows[j], rows[i])]
    except (ValueError, ZeroDivisionError, OverflowError):
        return False
    return True

def system_certificate_true(body):
    """Lo stesso per un certificato ode-system: le equazioni si annullano sulla
    famiglia, le pendenze sono le derivate, il determinante dei coefficienti
    delle derivate non cambia segno, le costanti sono n - m e danno vettori
    indipendenti."""
    fields = {}
    for line in body.splitlines():
        words = line.split(None, 1)
        fields.setdefault(words[0], []).append(words[1] if len(words) > 1 else '')
    x, letters = fields['variable'][0], fields['unknowns'][0].split()
    values, slopes, n = letters[::2], letters[1::2], len(letters) // 2
    ends = numbers_of(fields['interval'][0])
    low = ends[0] if ends[0] is not None else (ends[1] if ends[1] is not None else 0) - 5
    high = ends[1] if ends[1] is not None else low + 8
    equations, family, slope = ([tree_of(t) for t in fields.get(name, [])] for name in ('equation', 'family', 'slope'))
    constants = fields.get('constants', [''])[0].split()
    if low >= high or not len(equations) == len(family) == len(slope) == n:
        return False
    try:
        initial = []
        for line in fields.get('initial', []):
            k, at, wanted = numbers_of(line)
            initial.append((int(k), at, wanted))
        if len({k for k, at, wanted in initial}) != len(initial) or len({at for k, at, wanted in initial}) > 1 or len(constants) != n - len(initial):
            return False
        for choice in range(2):
            env0 = {name: Jet.const(0.43 * (i + 1) * (1 - 2 * choice) + choice) for i, name in enumerate(constants)}
            for k, at, wanted in initial:
                if not low < at < high or not close(tree_jet(family[k - 1], dict(env0, **{x: Jet([complex(at), 1.0])})).c[0], wanted):
                    return False
            sign = 0
            for i in range(60):
                env = dict(env0, **{x: Jet([complex(low + (high - low) * (i + 0.5) / 60), 1.0])})
                g = [tree_jet(t, env) for t in family]
                if not all(close(tree_jet(d, env).c[0], u.c[1]) for d, u in zip(slope, g)):
                    return False
                state = dict([(v, Jet.const(u.c[0])) for v, u in zip(values, g)] + [(v, Jet.const(u.c[1])) for v, u in zip(slopes, g)])
                sizes = {name: tree_size(t, env, {}) for name, t in zip(values + slopes, family + slope)}
                if not all(vanishes(e, dict(env, **state), sizes) for e in equations):
                    return False
                det = determinant([[coefficient(e, dict(env, **state), v) for v in slopes] for e in equations])
                if abs(det) < 1e-9 or sign * det < 0:
                    return False
                sign = det
        middle = {x: Jet([complex(low + (high - low) * 0.37), 1.0])}
        zero = [tree_jet(t, dict({name: Jet.const(0) for name in constants}, **middle)).c[0] for t in family]
        rows = [[tree_jet(t, dict({name: Jet.const(name == one) for name in constants}, **middle)).c[0] - z for t, z in zip(family, zero)] for one in constants]
        return not constants or numeric_rank(rows) == len(constants)
    except (ValueError, ZeroDivisionError, OverflowError):
        return False

def determinant(rows):
    if len(rows) == 1:
        return rows[0][0]
    return sum((-1) ** j * rows[0][j] * determinant([row[:j] + row[j + 1:] for row in rows[1:]]) for j in range(len(rows)))

def forge(checker, path, seed, count, work):
    """Altera una parola dei certificati ode e ode-system del file path
    (scritto con --certificates), oppure scambia gli enunciati di due di loro,
    e li dà al verificatore."""
    rng = random.Random(seed)
    os.makedirs(work, exist_ok=True)
    with open(path) as source:
        blocks = [b for b in re.split(r'(?=^certificate ode-(?:system-)?source$)', source.read(), flags=re.M) if re.match('certificate ode-(system-)?source', b) and '\nclaim equal\n' in b]
    inner = [b[re.search(r'^certificate ode(-system)?$', b, re.M).start():b.index('\nend\n') + 5] for b in blocks]
    def holds(body):
        """Il giudizio dell'oracolo; un certificato malformato non afferma niente."""
        try:
            return (system_certificate_true if body.startswith('certificate ode-system') else certificate_true)(body)
        except (KeyError, IndexError, TypeError, ValueError):
            return False
    good = [i for i, body in enumerate(inner) if holds(body)]
    print('%d certificates, %d confirmed by the oracle' % (len(blocks), len(good)))
    if not good:
        return
    made = []
    for _ in range(count):
        i = rng.choice(good)
        if rng.random() < 0.15:
            j = rng.choice(good)
            other = re.search(r'^source .*$', blocks[j], re.M).group(0)
            if inner[i] != inner[j] and other not in blocks[i]:
                made.append((re.sub(r'(?m)^source .*$', lambda m: other, blocks[i], count=1), None))
            continue
        lines = inner[i].split('\n')
        k = rng.choice([k for k, l in enumerate(lines) if l.split(' ')[0] in ('equation', 'family', 'derivative', 'slope', 'interval', 'independent', 'initial', 'constants')])
        head, rest = lines[k].split(' ', 1)
        words = re.findall(r'\s+|[()]|[^\s()]+', rest)
        spots = [s for s, w in enumerate(words) if w.strip() and w not in '()' or w in ('+', '-', '*', '/', '^')]
        s = rng.choice(spots)
        w = words[s]
        if re.fullmatch(r'-?\d+', w):
            words[s] = str(int(w) + rng.choice([-2, -1, 1, 2]))
        elif w in ('+', '-', '*', '/'):
            words[s] = rng.choice([o for o in '+-*/' if o != w])
        elif w in ('sin', 'cos', 'exp', 'ln', 'atan'):
            words[s] = rng.choice([o for o in ('sin', 'cos', 'exp', 'ln', 'atan') if o != w])
        elif w in ('-inf', '+inf'):
            words[s] = rng.choice(['0', '1', '-1'])
        elif head == 'constants':
            words[s] = ''
        else:
            words[s] = rng.choice(['0', '1', '2'])
        lines[k] = head + ' ' + ''.join(words).strip()
        body = '\n'.join(lines)
        if body != inner[i]:
            made.append((body, body))
    accepted = truths = 0
    for number, (text, body) in enumerate(made):
        name = os.path.join(work, 'forged_%d.cert' % seed)
        with open(name, 'w') as out:
            out.write(text)
        answer = subprocess.run([checker, name], capture_output=True, text=True, timeout=600).stdout
        if '1 certificates accepted' not in answer:
            continue
        accepted += 1
        if body is not None and holds(body):
            truths += 1
        else:
            print('BUG: a false certificate is accepted:\n%s' % text)
    print('seed %d: %d altered certificates, %d accepted, %d of them true' % (seed, len(made), accepted, truths))

if __name__ == '__main__':
    if len(sys.argv) == 6 and sys.argv[1] == 'fuzz':
        fuzz(sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5])
    elif len(sys.argv) == 6 and sys.argv[1] == 'fuzz-variable':
        fuzz_variable(sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5])
    elif len(sys.argv) == 6 and sys.argv[1] == 'fuzz-systems':
        fuzz_systems(sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5])
    elif len(sys.argv) == 7 and sys.argv[1] == 'forge':
        forge(sys.argv[2], sys.argv[3], int(sys.argv[4]), int(sys.argv[5]), sys.argv[6])
    else:
        print(__doc__)
        sys.exit(2)
