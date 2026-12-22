"""Fuzzing differenziale delle equazioni differenziali lineari (capitoli 170-173 di main.c, 125 di checker.c).

Uso:

  python3 -I fuzz_differential_equations.py fuzz <eseguibile> <seme> <quanti> <cartella di lavoro>
  python3 -I fuzz_differential_equations.py fuzz-variable <eseguibile> <seme> <quanti> <cartella di lavoro>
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

Con forge i certificati ode scritti dal programma (--certificates) si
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
                if not close(tree_jet(equation, dict(env, **state)).c[0], 0):
                    return False
                up = dict(state, **{unknown[-1]: state[unknown[-1]] + Jet.const(1)})
                lead = tree_jet(equation, dict(env, **up)).c[0].real - tree_jet(equation, dict(env, **state)).c[0].real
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

def forge(checker, path, seed, count, work):
    """Altera una parola dei certificati ode del file path (scritto con
    --certificates), oppure scambia gli enunciati di due di loro, e li dà al
    verificatore."""
    rng = random.Random(seed)
    os.makedirs(work, exist_ok=True)
    with open(path) as source:
        blocks = [b for b in re.split(r'(?=^certificate ode-source$)', source.read(), flags=re.M) if b.startswith('certificate ode-source') and '\nclaim equal\n' in b]
    inner = [b[b.index('certificate ode\n'):b.index('\nend\n') + 5] for b in blocks]
    good = [i for i, body in enumerate(inner) if certificate_true(body)]
    print('%d certificates, %d confirmed by the oracle' % (len(blocks), len(good)))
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
        k = rng.choice([k for k, l in enumerate(lines) if l.split(' ')[0] in ('equation', 'family', 'derivative', 'interval', 'independent', 'initial', 'constants')])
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
        if body is not None and certificate_true(body):
            truths += 1
        else:
            print('BUG: a false certificate is accepted:\n%s' % text)
    print('seed %d: %d altered certificates, %d accepted, %d of them true' % (seed, len(made), accepted, truths))

if __name__ == '__main__':
    if len(sys.argv) == 6 and sys.argv[1] == 'fuzz':
        fuzz(sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5])
    elif len(sys.argv) == 6 and sys.argv[1] == 'fuzz-variable':
        fuzz_variable(sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5])
    elif len(sys.argv) == 7 and sys.argv[1] == 'forge':
        forge(sys.argv[2], sys.argv[3], int(sys.argv[4]), int(sys.argv[5]), sys.argv[6])
    else:
        print(__doc__)
        sys.exit(2)
