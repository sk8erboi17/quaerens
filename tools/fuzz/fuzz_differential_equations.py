"""Fuzzing differenziale delle equazioni differenziali lineari (capitoli 170-173 di main.c, 125 di checker.c).

Uso:

  python3 -I fuzz_differential_equations.py fuzz <eseguibile> <seme> <quanti> <cartella di lavoro>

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

L'oracolo non usa il programma. La sua algebra è quella delle funzioni
e^{ax}(P(x) cos bx + Q(x) sin bx) con P, Q polinomi a coefficienti
razionali (Fraction), con la regola della derivata scritta qui; legge le
risposte del programma con un lettore LaTeX suo e le calcola sui getti di
Taylor (le derivate esatte a meno degli arrotondamenti dei float), in tre
punti e con due scelte delle costanti. Due numeri sono diversi se
differiscono oltre 1e-6 della loro grandezza (più 1e-6).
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
        if t in ('\\sin', '\\cos', '\\ln', '\\exp'):
            exponent = None
            if self.peek() == '^':
                self.take()
                exponent = self.group()
            a = self.power() if self.peek() not in ('(', '{') else self.atom()
            v = {'\\sin': jsin, '\\cos': jcos, '\\ln': jlog, '\\exp': jexp}[t](a)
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

if __name__ == '__main__':
    if len(sys.argv) == 6 and sys.argv[1] == 'fuzz':
        fuzz(sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5])
    else:
        print(__doc__)
        sys.exit(2)
