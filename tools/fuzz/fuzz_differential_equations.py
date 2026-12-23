"""Fuzzing differenziale delle equazioni e dei sistemi differenziali (capitoli 170-173 e 590-605 di main.c, 125, 590, 593, 596 e 599-605 di checker.c).

Uso:

  python3 -I fuzz_differential_equations.py fuzz <eseguibile> <seme> <quanti> <cartella di lavoro>
  python3 -I fuzz_differential_equations.py fuzz-variable <eseguibile> <seme> <quanti> <cartella di lavoro>
  python3 -I fuzz_differential_equations.py fuzz-systems <eseguibile> <seme> <quanti> <cartella di lavoro>
  python3 -I fuzz_differential_equations.py fuzz-nonlinear <eseguibile> <seme> <quanti> <cartella di lavoro>
  python3 -I fuzz_differential_equations.py fuzz-transform <eseguibile> <seme> <quanti> <cartella di lavoro>
  python3 -I fuzz_differential_equations.py forge-transform <verificatore> <file .cert> <seme> <quanti> <cartella di lavoro>
  python3 -I fuzz_differential_equations.py fuzz-series <eseguibile> <seme> <quanti> <cartella di lavoro>
  python3 -I fuzz_differential_equations.py forge-series <verificatore> <file .cert> <seme> <quanti> <cartella di lavoro>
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

Con fuzz-nonlinear si scrivono equazioni non lineari del primo ordine: a
variabili separabili ed esatte, di cui si sa qui la relazione C(x, y) = c, poi di
Bernoulli, omogenee, in y + k x e di Riccati. Di quelle con la relazione si scrive
anche l'affermazione vera, e quelle false: un numero della relazione cambiato, una
soluzione costante persa, una funzione in più. Ciò che il programma dimostra o
risolve si giudica in punti a caso, senza guardare i dati della prova: la tangente a
ogni curva della relazione deve risolvere l'equazione, e nessuna soluzione deve
sfuggire toccando una curva esclusa.

Con fuzz-transform si scrivono trasformate e antitrasformate di Laplace di funzioni a
tratti, e problemi su [0, +inf) con il secondo membro a tratti o con impulsi,
costruiti dalla soluzione (la trasformata si calcola qui). Ciò che il programma decide
si giudica con i numeri: l'integrale con la formula di Gauss, l'equazione, i dati e i
raccordi con i getti di Taylor. Con forge-transform si cambia una parola nei certificati
laplace e ode-staged, che contengono l'enunciato, e si giudica ciò che resta accettato.

Con fuzz-series si chiedono le soluzioni di equazioni con una ricorrenza di due
termini, anche in un punto singolare regolare, e i primi coefficienti di equazioni
qualsiasi. L'oracolo calcola le serie con i numeri razionali, termine per termine, dal
testo LaTeX: il residuo dell'equazione fino alla potenza 18, la crescita dei
coefficienti sull'intervallo, i dati, il rango. Gli sviluppi li ricava dal nucleo
dell'equazione su somme di potenze e logaritmi. Le affermazioni false: un numero cambiato, una
costante persa, un ordine di troppo. Con forge-series si cambia un segno nei certificati
ode-power-series e ode-expansion, che contengono l'enunciato.

Con forge i certificati ode, ode-system e ode-implicit scritti dal programma
(--certificates) si alterano in una parola, perdono una riga, o ricevono
l'enunciato di un altro, e il verificatore non deve accettare quelli che l'oracolo
trova falsi.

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
        if t == '\\pi':
            return Jet.const(math.pi)
        if t in ('\\sinh', '\\cosh'):
            exponent = None
            if self.peek() == '^':
                self.take()
                exponent = self.group()
            a = self.atom()
            v = (jexp(a) - jexp(-a) if t == '\\sinh' else jexp(a) + jexp(-a)) * Jet.const(0.5)
            return jpow(v, exponent) if exponent is not None else v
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

# --- Le equazioni non lineari del primo ordine --------------------------------

def side_slope(t, env, name, sign):
    """Il rapporto incrementale di t rispetto a name con un passo piccolo e con uno
    mille volte più piccolo: se cresce molto, t non è lipschitziana lì."""
    base, ratios = tree_jet(t, env).c[0].real, []
    for step in (1e-3, 1e-6):
        moved = dict(env, **{name: Jet.const(env[name].c[0] + sign * step)})
        ratios.append(abs(tree_jet(t, moved).c[0].real - base) / step)
    return ratios

def implicit_certificate_true(body, guards=()):
    """Il giudizio sull'affermazione S = K_1 u ... u T di un certificato
    ode-implicit, senza guardare i dati della prova (factor, cofactor, zero, e il
    perché di ogni avoid): in punti a caso fuori dalle curve escluse la retta
    tangente alla curva R = costante deve risolvere l'equazione; ogni K_j la
    risolve; una retta la risolve se e solo se è elencata o sta in T; e su ogni curva esclusa l'equazione non è definita, o non dà una
    pendenza, o la curva è una soluzione elencata (o con un altro valore
    iniziale) accanto a cui il secondo membro è lipschitziano. guards sono le curve
    escluse dal certificato originale: se una manca, l'equazione vi deve essere
    definita."""
    fields = {}
    for line in body.splitlines():
        words = line.split(None, 1)
        fields.setdefault(words[0], []).append(words[1] if len(words) > 1 else '')
    x, (y, p) = fields['variable'][0], fields['unknown'][0].split()
    ends = numbers_of(fields['interval'][0])
    low = ends[0] if ends[0] is not None else (ends[1] if ends[1] is not None else 0) - 3
    high = ends[1] if ends[1] is not None else low + 5
    if low >= high:
        return False
    E, R = tree_of(fields['equation'][0]), tree_of(fields['relation'][0])
    c = fields.get('constant', [None])[0]
    initial = numbers_of(fields['initial'][0]) if 'initial' in fields else None
    singles = [tree_of(t) for t in fields.get('single', [])]
    avoid = [tree_of('(%s)' % t)[-1] for t in fields.get('avoid', [])]
    rng = random.Random(len(body))
    # Anche i mezzi interi: è lì che le rette incontrano le curve escluse.
    points = sorted({low + (high - low) * (i + 0.5) / 24 for i in range(24)} | {k / 2 for k in range(-20, 21) if low < k / 2 < high})
    at = lambda t, u: tree_jet(t, {x: Jet([complex(u), 1.0])})
    if initial and not low < initial[0] < high:
        return False

    # Le funzioni elencate.
    for K_j in singles:
        for u in points:
            g = at(K_j, u)
            env = {x: Jet.const(u), y: Jet.const(g.c[0]), p: Jet.const(g.c[1])}
            if not vanishes(E, env, {}):
                return False
        if initial and not close(at(K_j, initial[0]).c[0], initial[1]):
            return False

    # Le curve escluse, e quelle che lo erano.
    undefined = []
    for A in avoid + [g for g in guards if g not in avoid]:
        for u in points:
            g = at(A, u)
            env = {x: Jet.const(u), y: Jet.const(g.c[0]), p: Jet.const(0)}
            try:
                rest, lead = tree_jet(E, env).c[0].real, coefficient(E, env, p)
                if abs(rest) > 1e9:
                    raise ZeroDivisionError   # un divisore nullo, a meno degli arrotondamenti
            except (ValueError, ZeroDivisionError, OverflowError):
                if A not in avoid:
                    return False
                undefined.append(A)
                continue
            if A not in avoid or (abs(lead) < 1e-9 and abs(rest) > 1e-9):
                continue
            if not vanishes(E, dict(env, **{p: Jet.const(g.c[1])}), {}):
                return False
            for sign in (1, -1):
                try:
                    near, nearer = side_slope(E, dict(env, **{p: Jet.const(g.c[1])}), y, sign)
                except (ValueError, ZeroDivisionError, OverflowError):
                    continue
                if nearer > 20 * near + 1:
                    return False
            if initial and not close(at(A, initial[0]).c[0], initial[1]):
                continue
            if not any(all(close(at(K_j, v).c[0], at(A, v).c[0]) for v in points) for K_j in singles):
                return False

    def constant_at(env):
        """La c con R = 0 nel punto env, dove R è affine in c. Accanto a un
        esponenziale che si annulla per difetto c supera i numeri in virgola
        mobile: con c infinita ogni confronto passerebbe."""
        flat = dict(env, **{c: Jet.const(0)})
        value = -tree_jet(R, flat).c[0].real / coefficient(R, flat, c)
        if not math.isfinite(value):
            raise OverflowError
        return value

    # Le rette y = m x + q: risolvono l'equazione quelle elencate o in T, e
    # nessun'altra.
    def apart(line, curves):
        gaps = [[at(A, u).c[0].real - line(u) for u in points] for A in curves]
        return not any(close(g, 0) for row in gaps for g in row) and all(min(row) * max(row) > 0 for row in gaps)
    def solves(line):
        return apart(line, undefined) and all(vanishes(E, {x: Jet.const(u), y: Jet.const(line(u)), p: Jet.const(line(1) - line(0))}, {}) for u in points)
    def on_relation(line):
        value = 0
        for i, u in enumerate(points):
            env = {x: Jet.const(u), y: Jet.const(line(u))}
            if c and not i:
                value = constant_at(env)
            if c:
                env[c] = Jet.const(value)
            # Una C piccolissima lungo la retta, come e^{2x + 3y}, non è una C
            # costante: lo scarto si confronta con quello che C fa accanto.
            beside = 0
            for step in (0.25, -0.25):
                try:
                    beside = max(beside, abs(tree_jet(R, dict(env, **{y: Jet.const(line(u) + step)})).c[0]))
                except (ValueError, ZeroDivisionError, OverflowError):
                    pass
            if abs(tree_jet(R, env).c[0]) > 1e-6 * beside + 1e-12 * tree_size(R, env, {}):
                return False
        return apart(line, avoid)
    def holds_for(condition, line):
        try:
            return condition(line)
        except (ValueError, ZeroDivisionError, OverflowError):
            return False
    for m in (0, 1, -1, 2, -2):
        for half in range(-12, 13):
            line = lambda u: m * u + half / 2
            if initial and not close(line(initial[0]), initial[1]):
                continue
            listed = any(all(close(at(K_j, u).c[0], line(u)) for u in points) for K_j in singles)
            if holds_for(solves, line) != (listed or holds_for(on_relation, line)):
                return False

    # Le curve R = costante.
    if not c:
        if not initial:
            return False
        env = {x: Jet.const(initial[0]), y: Jet.const(initial[1])}
        if not vanishes(R, env, {}):
            return False
    seen = 0
    for k in range(400):
        u, v = rng.uniform(low, high), rng.uniform(-1, 1) * rng.choice([1, 3, 6])
        try:
            env = {x: Jet.const(u), y: Jet.const(v)}
            if c:
                env[c] = Jet.const(constant_at(env))
            else:
                # Un punto di R = 0 sopra u, con il metodo di Newton.
                for _ in range(40):
                    slope = coefficient(R, env, y)
                    if abs(slope) < 1e-9:
                        break
                    env[y] = Jet.const(env[y].c[0].real - tree_jet(R, env).c[0].real / slope)
                if not vanishes(R, env, {}):
                    continue
            if any(abs(at(A, u).c[0] - env[y].c[0]) < 1e-3 for A in avoid):
                continue
            down, across = coefficient(R, env, y), coefficient(R, env, x)
            if abs(down) < 1e-6 * (1 + abs(across)):
                continue
            env[p] = Jet.const(-across / down)
            size = tree_size(E, env, {})
            if abs(tree_jet(E, env).c[0]) > 1e-6 * size + 1e-9:
                return False
            seen += 1
        except (ValueError, ZeroDivisionError, OverflowError):
            continue
        if seen == 40:
            break
    return seen >= 5

def nonlinear_problem(rng):
    """Un'equazione del primo ordine, il suo intervallo, e quando si conoscono da
    qui le funzioni singole, le curve escluse e la relazione C = c."""
    k, a, b = rng.choice([1, 2, 3, -1, -2]), rng.randint(-3, 3), rng.randint(-3, 3)
    R, P = '\\mathbb{R}', '(0, \\infty)'
    shift = lambda letter, v: letter if v == 0 else '(%s %s %d)' % (letter, '-' if v > 0 else '+', abs(v))
    kind = rng.choice(['separable', 'power', 'exact', 'factor', 'bernoulli', 'shifted', 'homogeneous', 'riccati'])
    g, G = rng.choice([('x', '\\frac{x^{2}}{2}'), ('x^{2}', '\\frac{x^{3}}{3}'), ('\\cos x', '\\sin x'), ('e^{x}', 'e^{x}'), ('e^{-x}', '-e^{-x}'), ('(2x + 1)', '(x^{2} + x)')])
    if kind == 'separable':
        if a == b:
            b = a + 1
        # y' = k g (y - a)(y - b): (y - a) = c (y - b) e^{k (a - b) G}
        exponent = signed_sum([(k * (a - b), G if G[0] != '-' else '(%s)' % G)])
        return R, "y' = " + signed_sum([(k, g + shift('y', a) + shift('y', b))]), ([str(b)], [str(b)], '%s = c%s e^{%s}' % (shift('y', a), shift('y', b), exponent))
    if kind == 'power':
        m = rng.choice([2, 3, 4])
        return R, "y' = " + signed_sum([(k, '%s%s^{%d}' % (g, shift('y', a), m))]), ([str(a)], [str(a)], '\\frac{1}{%s^{%d}} = %s + c' % (shift('y', a), m - 1, signed_sum([(k * (1 - m), G if G[0] != '-' else '(%s)' % G)])))
    if kind in ('exact', 'factor'):
        # C = x^i y^j + k e^{x} y + a x^2 + b y, derivata termine per termine
        i, j = rng.randint(1, 3), rng.randint(1, 3)
        Cx = signed_sum([(i, 'x^{%d} y^{%d}' % (i - 1, j)), (k, 'e^{x} y'), (2 * a, 'x')])
        Cy = signed_sum([(j, 'x^{%d} y^{%d}' % (i, j - 1)), (k, 'e^{x}'), (b, '')])
        C = signed_sum([(1, 'x^{%d} y^{%d}' % (i, j)), (k, 'e^{x} y'), (a, 'x^{2}'), (b, 'y')]) + ' = c'
        if kind == 'exact':
            return R, "%s + (%s) y' = 0" % (Cx, Cy), ([], [], C)
        return P, "%s (%s) + %s (%s) y' = 0" % ('x^{2}', Cx, 'x^{2}', Cy), ([], [], C)
    if kind == 'bernoulli':
        r = rng.choice([2, 3])
        return P, "xy' = " + signed_sum([(a, 'y'), (k, 'x^{%d} y^{%d}' % (rng.randint(1, 3), r))]), None
    if kind == 'shifted':
        return R, "y' = " + signed_sum([(1, '(%s)^{2}' % signed_sum([(1, 'y'), (k, 'x')])), (rng.randint(-4, 4), '')]), None
    if kind == 'homogeneous':
        return P, "y' = \\frac{%s}{%s}" % tuple(signed_sum([(u, 'x'), (v, 'y')]) for u, v in ((a, b or 1), (rng.choice([1, 2, -1]), rng.choice([1, -1, 2])))), None
    # Riccati con la soluzione a x.
    return R, "y' = " + signed_sum([(1, '(%s)(%s)' % (signed_sum([(1, 'y'), (-a, 'x')]), signed_sum([(k, 'y'), (-k * a, 'x'), (b, '')]))), (a, '')]), None

def fuzz_nonlinear(executable, seed, count, work):
    rng = random.Random(seed)
    os.makedirs(work, exist_ok=True)
    cases = []
    for _ in range(count):
        interval, equation, known = nonlinear_problem(rng)
        S = '\\{y \\in C^{1}(%s) \\mid \\forall x \\in %s\\ (%s)' % (interval, interval, equation)
        cases.append(('request', S + '\\}', equation, True))
        if interval == '\\mathbb{R}':
            value = rng.randint(-3, 3)
            cases.append(('initial', '\\{y \\in C^{1}((-1, 1)) \\mid \\forall x \\in (-1, 1)\\ (%s) \\land y(0) = %d\\}' % (equation, value), equation, True))
        if not known:
            continue
        singles, guards, relation = known
        def claim(singles, guards, relation):
            T = '\\{y \\in C^{1}(%s) \\mid \\exists c \\in \\mathbb{R}\\ \\forall x \\in %s\\ (%s%s)\\}' % (interval, interval, ''.join('y \\ne %s \\land ' % A for A in guards), relation)
            return S + '\\} = ' + ' \\cup '.join(['\\{x \\mapsto %s\\}' % K_j for K_j in singles] + [T])
        cases.append(('claim', claim(singles, guards, relation), equation, True))
        spots = [m for m in re.finditer(r'\d+', relation)]
        spot = rng.choice(spots)
        changed = relation[:spot.start()] + str(int(spot.group()) + 1) + relation[spot.end():]
        cases.append(('changed', claim(singles, guards, changed), equation, None))
        if singles:
            cases.append(('lost', claim([], guards, relation), equation, False))
            cases.append(('spurious', claim(singles + ['x + 7'], guards, relation), equation, False))
    name = os.path.join(work, 'nonlinear_%d.tex' % seed)
    with open(name, 'w') as out:
        out.write('\\begin{enumerate}\n' + ''.join('\\item $\\displaystyle %s$\n' % text for _, text, _, _ in cases) + '\\end{enumerate}\n')
    output = subprocess.run([executable, '--certificates', name[:-4] + '.cert', name], capture_output=True, text=True, timeout=3600).stdout
    verdicts = [line for line in output.split('\n') if re.match(r' *\d+\. ', line)]
    certificates = {}
    with open(name[:-4] + '.cert') as source:
        for block in re.split(r'(?=^certificate ode-(?:implicit-)?source$)', source.read(), flags=re.M):
            found = re.search(r'^source \d+ ([0-9a-f]+)$', block, re.M)
            if found:
                certificates[bytes.fromhex(found.group(1)).decode()] = block
    if len(verdicts) != len(cases):
        print('BUG: %d verdicts for %d statements' % (len(verdicts), len(cases)))
    stats = {}
    for (kind, text, equation, truth), line in zip(cases, verdicts):
        verdict = line.split('.', 1)[1].split()[0]
        stats[kind + ' ' + verdict] = stats.get(kind + ' ' + verdict, 0) + 1
        positive = verdict in ('PROVED', 'SOLVED')
        if positive and truth is False or verdict == 'FALSE' and truth:
            print('BUG: %s is %s: %s' % (kind, verdict, text))
        if os.environ.get('FUZZ_NOTES') and truth and not positive:
            print('NOTE: %s not decided: %s\n  %s' % (kind, text, line.strip()[:200]))
        if not positive:
            continue
        block = certificates.get('\\displaystyle ' + text, '')
        body = re.search(r'^certificate ode-implicit$.*?^end$', block, re.M | re.S)
        if not body:
            stats['explicit'] = stats.get('explicit', 0) + 1
            continue
        try:
            right = implicit_certificate_true(body.group(0)) and same_equation(body.group(0), equation)
        except (KeyError, IndexError, TypeError, ValueError, ZeroDivisionError, OverflowError) as error:
            print('SUSPECT: %s cannot be judged (%s): %s' % (kind, error, text))
            continue
        if not right:
            print('BUG: %s, %s, is not confirmed: %s\n%s' % (kind, verdict, text, body.group(0)))
    print('seed %d: %d statements; %s' % (seed, len(cases), ', '.join('%s %d' % kv for kv in sorted(stats.items()))))

def same_equation(body, equation):
    """1 se l'equazione del certificato è quella scritta nell'enunciato, letta qui e
    calcolata in dieci punti."""
    tree = tree_of(re.search(r'^equation (.*)$', body, re.M).group(1))
    left, right = equation.replace("y'", ' p ').split('=')
    for i in range(10):
        values = {'x': 0.31 + 0.17 * i, 'y': 1.7 - 0.45 * i, 'p': 0.6 + 0.2 * i}
        env = {name: Jet.const(v) for name, v in values.items()}
        mine = Reader(left, env).expr() - Reader(right, env).expr()
        theirs = tree_jet(tree, {'x': env['x'], 'A': env['y'], 'B': env['p']})
        if not close(mine.c[0], theirs.c[0]):
            return False
    return True

# --- Trasformate di Laplace, secondi membri a tratti e impulsi -----------------

def number_at(text):
    """Il valore di un numero scritto in LaTeX."""
    reader = Reader(text, {})
    value = reader.expr()
    if reader.peek() is not None:
        raise ValueError('trailing ' + reader.peek())
    return value.c[0].real

def value_at(text, name, x):
    """Il getto dell'espressione text nella variabile name, in x."""
    reader = Reader(text, {name: Jet([complex(x), 1.0])})
    value = reader.expr()
    if reader.peek() is not None:
        raise ValueError('trailing ' + reader.peek())
    return value

def read_pieces(text, name):
    """I tratti (inizio, fine, testo, inizio compreso) di una funzione su [0, +inf)."""
    text = text.strip()
    if not text.startswith('\\begin{cases}'):
        return [(0.0, math.inf, text, True)]
    if not text.endswith('\\end{cases}'):
        raise ValueError('unfinished cases')
    pieces, last = [], (0.0, True)
    for row in text[len('\\begin{cases}'):-len('\\end{cases}')].split('\\\\'):
        value, guard = row.split('&')
        found = re.fullmatch(r'(.*?)(\\leq?|<) %s (\\leq?|<) (.*)' % name, guard.strip())
        if found:
            low, high = number_at(found.group(1)), number_at(found.group(4))
            closed, ends = found.group(2) != '<', found.group(3) != '<'
        else:
            found = re.fullmatch(r'%s (\\geq?|>|\\leq?|<) (.*)' % name, guard.strip())
            if not found:
                raise ValueError('guard ' + guard)
            low, high, closed, ends = number_at(found.group(2)), math.inf, found.group(1) != '>', False
            if found.group(1).startswith('\\l') or found.group(1) == '<':
                low, high, closed, ends = 0.0, low, True, found.group(1) != '<'
        if abs(low - last[0]) > 1e-9 or closed != last[1] or not low < high:
            raise ValueError('the pieces do not follow one another')
        pieces.append((low, high, value.strip(), closed))
        last = (high, not ends)
    if last[0] != math.inf:
        raise ValueError('the pieces do not cover the half line')
    return pieces

GAUSS = [(0.1488743389816312, 0.2955242247147529), (0.4333953941292472, 0.2692667193099963), (0.6794095682990244, 0.2190863625159820),
         (0.8650633666889845, 0.1494513491505806), (0.9739065285171717, 0.0666713443086881)]

def transform_holds(f, F, a, s, t):
    """Confronta in due punti l'integrale, calcolato con la formula di Gauss a
    pezzetti di mezza unità, con F. Vicino ad a l'integrale deve convergere."""
    pieces = read_pieces(f, t)
    if not abs(value_at(pieces[-1][2], t, 90.0).c[0]) * math.exp(-(a + 0.3) * 90) < 1:
        return False
    for point in (a + 2.3, a + 3.9):
        total = 0.0
        for low, high, text, _ in pieces:
            high, start = min(high, 24.0), low
            while start < high:
                end = min(start + 0.5, high)
                middle, half = (start + end) / 2, (end - start) / 2
                for node, weight in GAUSS:
                    for x in (middle - half * node, middle + half * node):
                        total += half * weight * (value_at(text, t, x).c[0].real * math.exp(-point * x))
                start = end
        if abs(total - value_at(F, s, point).c[0]) > 1e-7 * (1 + abs(total)):
            return False
    return True

def staged_holds(order, smooth, equation, nodes, conditions, answer):
    """La funzione a tratti answer risolve il problema: l'equazione in tre punti di
    ogni tratto, i valori iniziali, i salti nei punti esclusi, e la regolarità in
    ogni altro punto dove cambia una formula."""
    left, right = equation
    y, f = read_pieces(answer, 't'), read_pieces(right, 't')
    piece = lambda pieces, x, side: next(p for p in pieces if (p[0] <= x + 1e-9 if side > 0 else p[0] < x - 1e-9) and (p[1] > x + 1e-9 if side > 0 else p[1] >= x - 1e-9))
    def derivatives(x, side):
        jet = value_at(piece(y, x, side)[2], 't', x)
        return [jet.c[k] * math.factorial(k) for k in range(K)]
    def residual(x, side):
        d = derivatives(x, side)
        env = {'y' + "'" * k: d[k] for k in range(order + 1)}
        text = re.sub(r"y('*)", lambda m: '(Y_%d)' % len(m.group(1)), left)
        reader = Reader(text, {'Y_%d' % k: Jet.const(env['y' + "'" * k]) for k in range(order + 1)})
        value = reader.expr().c[0]
        wanted = value_at(piece(f, x, side)[2], 't', x).c[0]
        return abs(value - wanted) <= 1e-6 * (1 + abs(value) + abs(wanted) + sum(map(abs, d)))
    marks = sorted(set([0.0] + [p[0] for p in y] + [p[0] for p in f] + nodes))
    marks = [m for i, m in enumerate(marks) if not i or m - marks[i - 1] > 1e-9]
    for i, low in enumerate(marks):
        high = marks[i + 1] if i + 1 < len(marks) else low + 3
        if not all(residual(low + (high - low) * part, 1) for part in (0.21, 0.5, 0.83)):
            return False
    start, given = derivatives(0.0, 1), {}
    for k, point, value in conditions:
        if point == 0.0:
            given[k] = value
            if not close(start[k], value):
                return False
    if sorted(given) != list(range(order)):
        raise ValueError('initial values')
    jumps = {}
    for k, point, value in conditions:
        if point != 0.0:
            jumps[min(nodes, key=lambda p: abs(p - point))] = value
    for mark in marks[1:]:
        excluded = any(abs(mark - p) < 1e-9 for p in nodes)
        before, after = derivatives(mark, -1), derivatives(mark, 1)
        size = 1 + sum(map(abs, before)) + sum(map(abs, after))
        for k in range(order + (not excluded)):
            wanted = jumps.get(next((p for p in nodes if abs(p - mark) < 1e-9), None), 0.0) if k == order - 1 else 0.0
            if abs(after[k] - before[k] - wanted) > 1e-6 * size:
                return False
    if (smooth == order - 2) != bool(jumps) and nodes and smooth != order - 1:
        raise ValueError('jumps')
    return True

STAGED = re.compile(r"\\\{y \\in C(?:\^\{(\d+)\})?\(\[0, \\infty\)\) \\mid \\forall t \\in \[0, \\infty\)(?: \\setminus \\\{(.*?)\\\})?\\ \((.*?) = (.*?)\)((?: \\land y[^=]*? = (?:(?! \\land ).)*)+)\\\}")
KERNEL = r'\\int_\{0\}\^\{\\infty\} e\^\{-(\w)(\w)\} (.*?)\\,d(\w)'

def transform_statement_holds(source, answer):
    """Il giudizio dell'oracolo sull'enunciato source, o source = answer."""
    text = source.replace('\\displaystyle ', '').strip()
    if answer:
        text += ' = ' + answer
    found = re.fullmatch(r'\\forall (\w) \\in \((.*?), \\infty\)\\ \(' + KERNEL + r' = (.*)\)', text)
    if found:
        s, a, k1, k2, f, d, F = found.groups()
        return k1 == s and k2 == d and transform_holds(f, F, number_at(a), s, d)
    cut = text.rindex('\\} = \\{')
    left, right = text[:cut + 2], text[cut + 5:]
    mapped = re.fullmatch(r'\\\{(\w) \\mapsto (.*)\\\}', right)
    if not mapped:
        raise ValueError('the right side is not one function')
    letter, body = mapped.groups()
    found = re.fullmatch(r'\\\{(\w) \\in ([CD])\(\[0, \\infty\)\) \\mid \\forall (\w) \\in \((.*?), \\infty\)\\ \(' + KERNEL + r' = (.*)\)\\\}', left)
    if found:
        name, space, s, a, k1, k2, f, d, F = found.groups()
        if f != '%s(%s)' % (name, d) or k1 != s or k2 != d or letter != d:
            raise ValueError('letters')
        pieces = read_pieces(body, d)
        for before, after in zip(pieces, pieces[1:]):
            jump = value_at(after[2], d, after[0]).c[0] - value_at(before[2], d, after[0]).c[0]
            if abs(jump) > 1e-7 and (space == 'C' or not after[3]):
                return False
        return transform_holds(body, F, number_at(a), s, d)
    found = re.fullmatch(r'\\\{(\w) \\in C\(\((.*?), \\infty\)\) \\mid \\forall (\w) \\in \((.*?), \\infty\)\\ \((\w)\((\w)\) = ' + KERNEL + r'\)\\\}', left)
    if found:
        name, a, s, a2, name2, s2, k1, k2, f, d = found.groups()
        if name != name2 or s != s2 or k1 != s or k2 != d or letter != s or number_at(a) != number_at(a2):
            raise ValueError('letters')
        return transform_holds(f, body, number_at(a), s, d)
    found = STAGED.fullmatch(left)
    if not found or letter != 't':
        raise ValueError('not a statement of this kind')
    smooth, nodes, L, f, rest = found.groups()
    conditions = []
    for part in rest.split(' \\land ')[1:]:
        name, value = part.split(' = ')
        marks = len(re.match(r"y('*)", name).group(1))
        points = [number_at(p) for p in re.findall(r"y'*\((.*?)(?:\^\{[+-]\})?\)(?: |$)", name)]
        if len(points) == 2 and abs(points[0] - points[1]) > 1e-9:
            raise ValueError('a jump at two points')
        conditions.append((marks, points[0], number_at(value)))
    order = max(len(m) for m in re.findall(r"y('*)", L))
    return staged_holds(order, int(smooth or 0), (L, f), [number_at(p) for p in nodes.split(', ')] if nodes else [], conditions, body)

def shifted(f, point):
    """Il testo di f(t - point), con f nell'algebra di questo script."""
    return f_tex(f).replace('x', 't' if point == '0' else '(t - %s)' % point)

def power_times(f, n):
    """x^{n} f."""
    return {key: ([Fr(0)] * n + list(P), [Fr(0)] * n + list(Q)) for key, (P, Q) in f.items()}

def transform_tex(f):
    """La trasformata di f, un addendo per ogni potenza: k! (u + ib)^{k + 1} su
    (u^{2} + b^{2})^{k + 1}, con u = s - a."""
    terms = []
    for (a, b), (P, Q) in sorted(f.items()):
        u = 's' if a == 0 else '(s %s %s)' % ('-' if a > 0 else '+', frac_tex(abs(a)))
        for k in range(max(len(P), len(Q))):
            real, imaginary = [Fr(0)] * (k + 2), [Fr(0)] * (k + 2)
            for j in range(k + 2):
                size = Fr(math.comb(k + 1, j) * b ** j * math.factorial(k))
                (imaginary if j % 2 else real)[k + 1 - j] += size * (-1) ** (j // 2)
            top = padd(pscale(real, P[k] if k < len(P) else 0), pscale(imaginary, Q[k] if k < len(Q) and b else 0))
            if any(top):
                bottom = '%s^{%d}' % (u, k + 1) if b == 0 else '(%s^{2} + %d)^{%d}' % (u, b * b, k + 1)
                if b == 0:
                    top = [top[k + 1]]
                terms.append('\\frac{%s}{%s}' % (poly_tex(top).replace('x', u), bottom))
    return ' + '.join(terms) if terms else '0'

def staged_text(pieces):
    """pieces è una lista di (punto, testo): la funzione a tratti."""
    if len(pieces) == 1:
        return pieces[0][1]
    rows = ['%s & %s \\le t < %s' % (text, p, pieces[j + 1][0]) if j + 1 < len(pieces) else '%s & t \\ge %s' % (text, p) for j, (p, text) in enumerate(pieces)]
    return '\\begin{cases} ' + ' \\\\ '.join(rows) + ' \\end{cases}'

def transform_cases(rng):
    """Alcuni enunciati, ognuno con il suo genere e la sua verità (None: la decide
    l'oracolo)."""
    points = rng.sample(['1', '2', '\\frac{5}{2}', '3', '\\frac{\\pi}{2}', '\\pi', '2\\pi'], rng.randint(0, 2))
    points = ['0'] + sorted(points, key=number_at)
    def cumulative(parts):
        out, total = [], ''
        for p, f in zip(points, parts):
            text = shifted(f, p)
            total = text if total in ('', '0') else total if text == '0' else total + ' + ' + text
            out.append((p, total))
        return staged_text(out)
    def bent(text):
        """Cambia un numero di text."""
        spots = [m for m in re.finditer(r'(?<!_\{)(?<!\^\{)\d+', text) if m.group() != '0'] or list(re.finditer(r'\d+', text))
        spot = rng.choice(spots)
        return text[:spot.start()] + str(int(spot.group()) + 1) + text[spot.end():]
    out = []
    if rng.random() < 0.5:
        joined = rng.random() < 0.5
        parts = [random_particular(rng) for _ in points]
        parts = [parts[0]] + [power_times(f, 1) if joined else f for f in parts[1:]]
        f = cumulative(parts)
        F = ' + '.join(transform_tex(g) if p == '0' else 'e^{-%s}(%s)' % ('s' if p == '1' else p + ' s', transform_tex(g)) for p, g in zip(points, parts) if f_tex(g) != '0') or '0'
        a = max([0] + [key[0] for g in parts for key in g]) if f != '0' else 0
        kernel = '\\int_{0}^{\\infty} e^{-st} %s\\,dt'
        name = 'C' if joined or len(points) == 1 else 'D'
        body = f if f.startswith('\\begin') else '(%s)' % f
        forward = '\\{F \\in C((%d, \\infty)) \\mid \\forall s \\in (%d, \\infty)\\ (F(s) = %s)\\}' % (a, a, kernel % body)
        backward = '\\{f \\in %s([0, \\infty)) \\mid \\forall s \\in (%d, \\infty)\\ (%s = %%s)\\}' % (name, a, kernel % 'f(t)')
        integral = '\\forall s \\in (%d, \\infty)\\ (%s = %%s)' % (a, kernel % body)
        out += [('transform', forward, True), ('inverse', backward % F, True), ('true-integral', integral % F, True), ('bent-integral', integral % bent(F), None),
                ('true-inverse', backward % F + ' = \\{t \\mapsto %s\\}' % f, True), ('bent-inverse', backward % F + ' = \\{t \\mapsto %s\\}' % bent(f), None)]
        return out
    n = rng.randint(1, 3)
    p = char_poly(random_roots(rng, n))
    impulses = n > 1 and len(points) > 1 and rng.random() < 0.5
    def problem(f, values, jumps):
        nodes = ' \\setminus \\{%s\\}' % ', '.join(points[1:]) if points[1:] else ''
        smooth = n - 2 if impulses else n - 1
        data = ''.join(" \\land y%s(0) = %s" % ("'" * k, frac_tex(v)) for k, v in enumerate(values))
        for q, w in zip(points[1:], jumps):
            q = '(%s)' % q if q == '2\\pi' or q.startswith('\\frac') else q
            data += " \\land y%s(%s^{+}) - y%s(%s^{-}) = %s" % ("'" * (n - 1), q, "'" * (n - 1), q, frac_tex(w))
        return '\\{y \\in C%s([0, \\infty)) \\mid \\forall t \\in [0, \\infty)%s\\ (%s = %s)%s\\}' % ('^{%d}' % smooth if smooth else '', nodes, operator_tex(p), f, data)
    # Un problema costruito dalla sua soluzione: ogni tratto aggiunge x^m h(x).
    parts = [random_particular(rng)]
    for g in basis_of(random_roots(rng, n)):
        parts[0] = fadd(parts[0], g, rng.randint(-2, 2))
    for _ in points[1:]:
        parts.append(power_times(random_particular(rng), n - 1 if impulses else n))
    values, current = [], parts[0]
    for _ in range(n):
        values.append(at_zero(current))
        current = fder(current)
    jumps = []
    for g in parts[1:]:
        for _ in range(n - 1):
            g = fder(g)
        jumps.append(at_zero(g))
    forcing = cumulative([apply_operator(p, g) for g in parts])
    S = problem(forcing, values, jumps if impulses else [])
    answer = cumulative(parts)
    out += [('built', S, True), ('true-built', S + ' = \\{t \\mapsto %s\\}' % answer, True), ('bent-built', S + ' = \\{t \\mapsto %s\\}' % bent(answer), None)]
    k = rng.randrange(n)
    moved = [v + (j == k) for j, v in enumerate(values)]
    out.append(('moved-start', problem(forcing, moved, jumps if impulses else []) + ' = \\{t \\mapsto %s\\}' % answer, False))
    if impulses:
        out.append(('moved-jump', problem(forcing, values, [jumps[0] + 1] + jumps[1:]) + ' = \\{t \\mapsto %s\\}' % answer, False))
    # Un problema con secondo membro e dati scelti: la soluzione la trova il programma.
    plain = staged_text([(q, f_tex(random_particular(rng)).replace('x', 't') if rng.random() < 0.7 else '0') for q in points])
    out.append(('natural', problem(plain, [Fr(rng.randint(-3, 3)) for _ in range(n)], [Fr(rng.randint(-3, 3)) for _ in points[1:]] if impulses else []), True))
    return out

def transform_blocks(path):
    """I certificati laplace e ode-staged di un file: (tipo, sorgente, risposta, tesi)."""
    with open(path) as source:
        text = source.read()
    out = []
    for m in re.finditer(r'^certificate (laplace|ode-staged)\nversion 1\nsource \d+ ([0-9a-f]+)\nanswer \d+ ([0-9a-f]+|-)\nclaim (.*)\nend$', text, re.M):
        answer = '' if m.group(3) == '-' else bytes.fromhex(m.group(3)).decode()
        out.append((m.group(1), bytes.fromhex(m.group(2)).decode(), answer, m.group(4)))
    return out

def fuzz_transform(executable, seed, count, work):
    rng = random.Random(seed)
    os.makedirs(work, exist_ok=True)
    cases = [case for _ in range(count) for case in transform_cases(rng)]
    name = os.path.join(work, 'transform_%d.tex' % seed)
    with open(name, 'w') as out:
        out.write('\\begin{enumerate}\n' + ''.join('\\item $\\displaystyle %s$\n' % text for _, text, _ in cases) + '\\end{enumerate}\n')
    output = subprocess.run([executable, '--certificates', name[:-4] + '.cert', name], capture_output=True, text=True, timeout=3600).stdout
    verdicts = [line for line in output.split('\n') if re.match(r' *\d+\. ', line)]
    answers = {source.replace('\\displaystyle ', ''): (answer, claim) for _, source, answer, claim in transform_blocks(name[:-4] + '.cert')}
    if len(verdicts) != len(cases):
        print('BUG: %d verdicts for %d statements' % (len(verdicts), len(cases)))
    stats = {}
    for (kind, text, truth), line in zip(cases, verdicts):
        verdict = line.split('.', 1)[1].split()[0]
        stats[kind + ' ' + verdict] = stats.get(kind + ' ' + verdict, 0) + 1
        positive = verdict in ('PROVED', 'SOLVED')
        if os.environ.get('FUZZ_NOTES') and not positive and (truth or truth is None and verdict != 'FALSE'):
            print('NOTE: %s not decided: %s\n  %s' % (kind, text, line.strip()[:200]))
        if verdict not in ('PROVED', 'SOLVED', 'FALSE'):
            continue
        if positive and truth is False or verdict == 'FALSE' and truth:
            print('BUG: %s is %s: %s' % (kind, verdict, text))
        if text not in answers:
            print('BUG: %s without a certificate: %s' % (verdict, text))
            continue
        try:
            right = transform_statement_holds(text, answers[text][0])
        except (KeyError, IndexError, TypeError, ValueError, ZeroDivisionError, OverflowError, StopIteration) as error:
            print('SUSPECT: %s cannot be judged (%s): %s' % (kind, error, text))
            continue
        if right != positive:
            print('BUG: %s, %s, but the oracle disagrees: %s\n  %s' % (kind, verdict, text, answers[text][0]))
    print('seed %d: %d statements; %s' % (seed, len(cases), ', '.join('%s %d' % kv for kv in sorted(stats.items()))))

def forge_transform(checker, path, seed, count, work):
    """Cambia una parola nella sorgente, nella risposta o nella tesi di un certificato
    laplace o ode-staged, e lo dà al verificatore: ciò che accetta deve essere vero per
    l'oracolo, o falso se la tesi è una confutazione."""
    rng = random.Random(seed)
    os.makedirs(work, exist_ok=True)
    blocks = transform_blocks(path)
    print('%d certificates' % len(blocks))
    swaps = {'\\sin': '\\cos', '\\cos': '\\sin', '+': '-', '-': '+', '\\le': '<', '<': '\\le', '\\ge': '>', 't': 's', 's': 't', 'C': 'D', 'D': 'C', '\\pi': '1', "'": "''", 'e': '2'}
    accepted = truths = made = 0
    for _ in range(count):
        kind, source, answer, claim = rng.choice(blocks)
        part = rng.choice(['source', 'answer', 'claim'] if answer else ['source', 'source', 'claim'])
        text = {'source': source, 'answer': answer, 'claim': claim}[part]
        words = re.findall(r"\\[A-Za-z]+|\d+|\s+|.", text)
        spots = [i for i, w in enumerate(words) if re.fullmatch(r'\d+', w) or w in swaps]
        if part == 'claim' and not spots:
            text = 'true' if claim != 'true' else rng.choice(['false 3', 'false residual 1', 'false initial 0', 'false node 1 0'])
        elif spots:
            i = rng.choice(spots)
            words[i] = str(max(0, int(words[i]) + rng.choice([-1, 1, 2]))) if words[i].isdigit() else rng.choice([swaps[words[i]], ''])
            text = ''.join(words)
        changed = {'source': source, 'answer': answer, 'claim': claim, part: text}
        if changed == {'source': source, 'answer': answer, 'claim': claim}:
            continue
        made += 1
        name = os.path.join(work, 'forged_%d.cert' % seed)
        with open(name, 'w') as out:
            encoded = changed['answer'].encode()
            out.write('certificate %s\nversion 1\nsource %d %s\nanswer %d %s\nclaim %s\nend\n' % (kind, len(changed['source'].encode()), changed['source'].encode().hex(), len(encoded), encoded.hex() or '-', changed['claim']))
        result = subprocess.run([checker, name], capture_output=True, text=True, timeout=600).stdout
        if '1 certificates accepted' not in result:
            continue
        accepted += 1
        try:
            right = transform_statement_holds(changed['source'], changed['answer'])
        except (KeyError, IndexError, TypeError, ValueError, ZeroDivisionError, OverflowError, StopIteration) as error:
            print('SUSPECT: cannot be judged (%s): %s = %s (%s)' % (error, changed['source'], changed['answer'], changed['claim']))
            continue
        if right == (changed['claim'] == 'true'):
            truths += 1
        else:
            print('BUG: a false certificate is accepted: %s = %s (%s)' % (changed['source'], changed['answer'], changed['claim']))
    print('seed %d: %d altered certificates, %d accepted, %d of them true' % (seed, made, accepted, truths))

# --- Le serie di potenze -------------------------------------------------------
#
# Una serie in t = x - centro è un dizionario {(potenza, esponente di ln t): coefficiente},
# con coefficienti Fraction, troncato alla potenza SERIES_TOP. Il lettore qui sotto legge
# somme infinite, prodotti e fattoriali e ne calcola i termini uno per uno.

SERIES_TOP = 34    # si tengono le potenze fino a questa

class SeriesUnread(Exception):
    pass

def series_tokens(t):
    t = re.sub(r'\\left|\\right|\\,|\\;|\\cdot', ' ', t)
    out = re.findall(r"\\[a-zA-Z]+|y''|y'|\d+|[a-zA-Z]_\{\d+\}|[a-zA-Z]|[-+*/^_{}()=!,]", t)
    return out

class SeriesReader:
    """Discesa ricorsiva: l'albero è una tupla (operatore, figli)."""
    def __init__(self, text):
        self.t, self.i = series_tokens(text), 0
    def peek(self):
        return self.t[self.i] if self.i < len(self.t) else None
    def take(self, want=None):
        k = self.peek()
        if k is None or (want and k != want):
            raise SeriesUnread('expected %s, found %s at %s' % (want, k, ' '.join(self.t[max(0, self.i - 6):self.i + 6])))
        self.i += 1
        return k
    def group(self):
        self.take('{'); e = self.sum(); self.take('}'); return e
    def sum(self):
        sign = 1
        if self.peek() in ('+', '-'):
            sign = -1 if self.take() == '-' else 1
        e = self.product()
        if sign < 0: e = ('neg', e)
        while self.peek() in ('+', '-'):
            op = self.take()
            e = (op, e, self.product())
        return e
    def product(self):
        e = self.power()
        while self.peek() is not None and self.peek() not in ('+', '-', ')', '}', '=', ',', '\\mid'):
            e = ('*', e, self.power())
        return e
    def power(self):
        e = self.atom()
        while self.peek() in ('^', '!'):
            if self.take() == '!': e = ('!', e)
            else:
                e = ('^', e, self.group() if self.peek() == '{' else ('n', int(self.take())))
        return e
    def atom(self):
        k = self.take()
        if k == '(':
            e = self.sum(); self.take(')'); return e
        if k.isdigit(): return ('n', int(k))
        if k == '\\frac':
            a = self.group(); return ('/', a, self.group())
        if k == '\\ln': return ('ln', self.power())
        if k in ('\\sum', '\\prod'):
            self.take('_'); self.take('{'); name = self.take(); self.take('='); low = self.sum(); self.take('}')
            self.take('^')
            if self.peek() == '{':
                self.take('{')
                if self.peek() == '\\infty': self.take(); high = None
                else: high = self.sum()
                self.take('}')
            else: high = ('v', self.take())
            return (k[1:], name, low, high, self.product())
        if re.fullmatch(r"[a-zA-Z](_\{\d+\})?|y'+", k): return ('v', k)
        raise SeriesUnread('token ' + k)

def series_tree(text):
    r = SeriesReader(text); e = r.sum()
    if r.peek() is not None: raise SeriesUnread('left over: ' + ' '.join(r.t[r.i:r.i + 8]))
    return e

def series_add(a, b, k=1):
    out = dict(a)
    for key, v in b.items():
        out[key] = out.get(key, 0) + k * v
    return {k2: v for k2, v in out.items() if v}

def series_mul(a, b):
    out = {}
    for (p, l), u in a.items():
        for (q, m), v in b.items():
            if p + q <= SERIES_TOP: out[p + q, l + m] = out.get((p + q, l + m), 0) + u * v
    return {k: v for k, v in out.items() if v}

def series_scalar(a):
    if set(a) - {(Fr(0), 0)}: raise SeriesUnread('not a number')
    return a.get((Fr(0), 0), Fr(0))

def series_value(e, env):
    op = e[0]
    if op == 'n': return {(Fr(0), 0): Fr(e[1])} if e[1] else {}
    if op == 'v':
        if e[1] not in env: raise SeriesUnread('letter ' + e[1])
        return env[e[1]]
    if op == 'neg': return series_add({}, series_value(e[1], env), -1)
    if op in '+-': return series_add(series_value(e[1], env), series_value(e[2], env), 1 if op == '+' else -1)
    if op == '*':
        a = series_value(e[1], env)
        return series_mul(a, series_value(e[2], env)) if a else {}
    if op == '/':
        a, b = series_value(e[1], env), series_value(e[2], env)
        if len(b) == 1:
            (p, l), c = next(iter(b.items()))
            if l: raise SeriesUnread('division by a logarithm')
            return series_mul(a, {(-p, 0): 1 / c})
        if not b: raise ZeroDivisionError
        return series_mul(a, series_inverse(b))
    if op == '^':
        k = series_scalar(series_value(e[2], env))
        a = series_value(e[1], env)
        if k.denominator == 1 and k >= 0:
            out = {(Fr(0), 0): Fr(1)}
            for _ in range(int(k)): out = series_mul(out, a)
            return out
        if len(a) != 1:
            if k.denominator == 1:
                return series_powered(series_inverse(a), int(-k))
            raise SeriesUnread('power of a sum')
        (p, l), c = next(iter(a.items()))
        if l or (c != 1 and k.denominator != 1): raise SeriesUnread('power')
        return {(p * k, 0): c ** int(k) if c != 1 else Fr(1)}
    if op == '!':
        n = series_scalar(series_value(e[1], env))
        if n.denominator != 1 or n < 0: raise ZeroDivisionError
        return {(Fr(0), 0): Fr(math.factorial(int(n)))}
    if op == 'ln':
        a = series_value(e[1], env)
        if a != {(Fr(1), 0): Fr(1)}: raise SeriesUnread('logarithm')
        return {(Fr(0), 1): Fr(1)}
    if op in ('sum', 'prod'):
        low = series_scalar(series_value(e[2], env))
        high = series_scalar(series_value(e[3], env)) if e[3] is not None else Fr(SERIES_TOP + 12)
        out = {} if op == 'sum' else {(Fr(0), 0): Fr(1)}
        k = low
        while k <= high:
            v = series_value(e[4], dict(env, **{e[1]: {(Fr(0), 0): k} if k else {}}))
            out = series_add(out, v) if op == 'sum' else series_mul(out, v)
            k += 1
        return out
    raise SeriesUnread(op)

def series_powered(a, k):
    out = {(Fr(0), 0): Fr(1)}
    for _ in range(k): out = series_mul(out, a)
    return out

def series_inverse(b):
    """1/b per una serie senza logaritmi: b = c t^p (1 + u)."""
    p = min(k[0] for k in b)
    if any(l for _, l in b): raise SeriesUnread('division by a logarithm')
    c = b[p, 0]
    u = {(q - p, 0): v / c for (q, _), v in b.items() if q != p}
    out, term, sign = {(Fr(0), 0): Fr(1)}, {(Fr(0), 0): Fr(1)}, 1
    while True:
        term = series_mul(term, u); sign = -sign
        if not term: break
        out = series_add(out, term, sign)
    return series_mul(out, {(-p, 0): 1 / c})

def series_derivative(a):
    out = {}
    for (p, l), v in a.items():
        out = series_add(out, {(p - 1, l): p * v})
        if l: out = series_add(out, {(p - 1, l - 1): l * v})
    return out

def series_around(center):
    c = Fr(center)
    return series_add({(Fr(1), 0): Fr(1)}, {(Fr(0), 0): c} if c else {})

def series_residual(equation, y, center, reach=SERIES_TOP - 14):
    """I termini dell'equazione (testo) sulla serie y fino alla potenza reach."""
    left, right = equation.split('=')
    y1 = series_derivative(y)
    env = {'x': series_around(center), 'y': y, "y'": y1, "y''": series_derivative(y1)}
    r = series_add(series_value(series_tree(left), env), series_value(series_tree(right), env), -1)
    return {k: v for k, v in r.items() if k[0] <= reach}

def series_function(text, center, constants={}):
    env = {'x': series_around(center)}
    for k, v in constants.items(): env[k] = {(Fr(0), 0): Fr(v)} if v else {}
    return series_value(series_tree(text), env)

def series_solution(equation, center, data, order=2, reach=10):
    """La serie di Taylor della soluzione con i dati in center: ogni coefficiente
    nuovo è l'unico che annulla il termine più basso che resta."""
    y = {(Fr(k), 0): Fr(v) / math.factorial(k) for k, v in enumerate(data) if v}
    for n in range(order, reach + 1):
        low = series_residual(equation, y, center).get((Fr(n - order), 0), Fr(0))
        one = series_residual(equation, series_add(y, {(Fr(n), 0): Fr(1)}), center).get((Fr(n - order), 0), Fr(0))
        a = -low / (one - low)
        if a: y[Fr(n), 0] = a
    return y

def series_leading(equation):
    """I coefficienti P_n, ..., P_0 dell'equazione come liste di Fraction."""
    left, right = equation.split('=')
    out = []
    for unknown in ("y''", "y'", 'y'):
        env = {'x': series_around(0), 'y': {}, "y'": {}, "y''": {}}
        rest = series_add(series_value(series_tree(left), env), series_value(series_tree(right), env), -1)
        if rest:
            raise SeriesUnread('not homogeneous')
        env[unknown] = {(Fr(0), 0): Fr(1)}
        v = series_add(series_value(series_tree(left), env), series_value(series_tree(right), env), -1)
        out.append([v.get((Fr(k), 0), Fr(0)) for k in range(int(max([p for p, _ in v] + [0])) + 1)])
    return out

def series_number(text):
    """Il valore di un numero scritto in LaTeX, o None per l'infinito."""
    if '\\infty' in text:
        return None
    return series_scalar(series_value(series_tree(text), {}))

def series_split(text, mark):
    """Taglia text dove mark sta fuori dalle parentesi."""
    out, depth, start, i = [], 0, 0, 0
    while i < len(text):
        c = text[i]
        depth += (c in '({') - (c in ')}')
        if not depth and text.startswith(mark, i):
            out.append(text[start:i])
            i += len(mark)
            start = i
            continue
        i += 1
    return out + [text[start:]]

def series_set(text):
    """Legge S: (ordine, estremi, equazione, {ordine della derivata: valore}, punto)."""
    found = re.fullmatch(r'\s*\\\{y \\in C\^\{(\d)\}\((.*?)\) \\mid \\forall x \\in (.*?)\\ (.*)\\\}\s*', text)
    if not found or found[2] != found[3]:
        raise SeriesUnread('set')
    interval = found[2]
    if interval == '\\mathbb{R}':
        ends = [None, None]
    else:
        ends = [series_number(e) for e in series_split(interval[1:-1], ',')]
    parts = series_split(found[4], '\\land')
    equation = parts[0].strip()[1:-1]
    data, point = {}, None
    for part in parts[1:]:
        m = re.fullmatch(r"\s*y('*)\((.*?)\) = (.*?)\s*", part)
        if not m or len(m[1]) in data:
            raise SeriesUnread('initial condition')
        at, value = series_number(m[2]), series_number(m[3])
        if point is not None and at != point:
            raise SeriesUnread('two points')
        point, data[len(m[1])] = at, value
    return int(found[1]), ends, equation, data, point

def series_regular(equation, order, ends):
    """1 se il coefficiente di y^{(n)} non ha zeri in mezzo a ends: un cambio di segno
    fra 4000 punti, o un valore piccolissimo."""
    P = series_leading(equation)[2 - order]
    if order == 1 and any(series_leading(equation)[0]):
        return False
    low, high = ends
    low = float(low) if low is not None else (float(high) if high is not None else 0) - 60
    high = float(high) if high is not None else low + 120
    if low >= high:
        return False
    size = [abs(float(c)) for c in P]
    before = 0
    for k in range(1, 4000):
        x = low + (high - low) * k / 4000
        v = sum(float(c) * x ** i for i, c in enumerate(P))
        if abs(v) <= 1e-12 * sum(c * abs(x) ** i for i, c in enumerate(size)) or v * before < 0:
            return False
        before = v
    return True

def series_centre(body, ends):
    """Il centro della prima potenza con un indice di somma, o di un logaritmo; se non ce
    ne sono, della prima potenza, o un punto qualsiasi di I."""
    shift = r'(x [-+] (?:\d+|\\frac\{\d+\}\{\d+\}))'
    found = re.search(r'\(' + shift + r'\)\^\{[^{}]*[a-wyz]|\\ln\(' + shift + r'\)', body)
    if not found and not re.search(r'\\sum|\\ln', body):
        found = re.search(r'\(' + shift + r'\)\^\{-?[\\\d]()', body)
        if not found and re.search(r'x\^\{(?:-|\\frac)|\{x', body) is None:
            low, high = ends
            return low if low is not None else high if high is not None else Fr(0)
    if not found:
        return Fr(0)
    return -series_scalar(series_value(series_tree(found[1] or found[2]), {'x': {}}))

def series_radius(equation, order, centre):
    """La distanza fra il centro e lo zero complesso più vicino, diverso dal centro, del
    primo coefficiente: per il teorema di Fuchs lì dentro le serie convergono. Gli zeri si
    trovano con il metodo di Durand e Kerner."""
    p = [complex(c) for c in series_leading(equation)[2 - order]]
    while len(p) > 1 and not p[-1]:
        p.pop()
    n = len(p) - 1
    root = [1.3 * (0.4 + 0.9j) ** k for k in range(n)]
    for _ in range(1500):
        for i in range(n):
            v, d = 0, p[-1]
            for c in reversed(p):
                v = v * root[i] + c
            for j in range(n):
                if j != i:
                    d *= root[i] - root[j]
            root[i] -= v / d
    return min([abs(r - float(centre)) for r in root if abs(r - float(centre)) > 1e-2] + [math.inf])

def series_converges(f, centre, ends, radius):
    """f converge su I: I sta nel cerchio del teorema di Fuchs, oppure la serie finisce,
    oppure i suoi coefficienti crescono al più come quelli di una serie che converge su I,
    |a_n| rho^n <= C n^4."""
    rho = math.inf if None in ends else float(max(abs(e - centre) for e in ends))
    if rho <= radius * (1 + 1e-6):
        return True
    tail = {}
    for (p, l), v in f.items():
        tail[p] = tail.get(p, 0) + abs(v)
    late = sorted(p for p in tail if p > 12)
    if len(late) < 2:
        return True
    if rho == math.inf:
        raise SeriesUnread('convergence on an unbounded interval')
    growth = (float(tail[late[-1]]) / float(tail[late[0]])) ** (1 / float(late[-1] - late[0])) * rho
    return growth <= 1 + 8 / float(late[0])

def series_statement_true(text):
    """La verità di S = F, o di G in S: ogni funzione risolve l'equazione fino alla
    potenza 18, converge su I, ha i dati iniziali, e F ha la dimensione di S. Le
    parentesi \\left( \\right) delle risposte del programma si leggono come ( )."""
    text = text.replace('\\left', '').replace('\\right', '')
    member = re.fullmatch(r'\s*\(x \\mapsto (.*)\) \\in (\\\{.*)', text)
    if member:
        body, names, order_text = member[1], [], member[2]
    else:
        cut = text.index('\\} = \\{x \\mapsto ')
        order_text, family = text[:cut + 2], text[cut + 5:].strip()
        found = re.fullmatch(r'\\\{x \\mapsto (.*?)(?: \\mid (c[^\\]*) \\in \\mathbb\{R\})?\\\}', family)
        body, names = found[1], [re.sub(r'_(\d)$', r'_{\1}', n.strip()) for n in (found[2] or '').split(',') if n.strip()]
        body = re.sub(r'c_(\d)', r'c_{\1}', body)
    order, ends, equation, data, point = series_set(order_text)
    if len(set(names)) != len(names):
        raise SeriesUnread('names')
    if not series_regular(equation, order, ends):
        return False
    centre, radius = series_centre(body, ends), None
    if not re.search(r'\\sum|\\ln', body) and point is not None:
        centre = point
    inside = (ends[0] is None or ends[0] <= centre) and (ends[1] is None or centre <= ends[1])
    if not inside:
        return False
    at = lambda values: series_function(body, centre, dict(zip(names, values)))
    zero = at([0] * len(names))
    basis = [series_add(at([int(i == j) for j in range(len(names))]), zero, -1) for i in range(len(names))]
    twice = at([2 + i for i in range(len(names))])
    for i, b in enumerate(basis):
        twice = series_add(twice, b, -(2 + i))
    if series_add(twice, zero, -1):
        return False
    for f in [zero] + basis:
        if series_residual(equation, f, centre, 18):
            return False
        radius = series_radius(equation, order, centre) if radius is None else radius
        if not series_converges(f, centre, ends, radius):
            return False
        if ends[0] != centre and any(l or p < 0 or p.denominator != 1 for p, l in f):
            return False                # un logaritmo o una radice con il centro dentro I
        for k, v in data.items():
            if point != centre:
                raise SeriesUnread('the data are not at the centre')
            if f.get((Fr(k), 0), Fr(0)) * math.factorial(k) != (v if f is zero else 0):
                return False
    # L'indipendenza: il rango delle righe dei coefficienti.
    rank, rows = 0, [dict(b) for b in basis]
    while rows:
        row = rows.pop()
        if not row:
            continue
        rank += 1
        key = min(row)
        rows = [series_add(r, row, -(r.get(key, 0) / row[key])) for r in rows]
    if rank != len(names):
        return False
    return bool(member) or rank == order - len(data)

def series_low(equation, centre):
    """L'esponente e più basso con L(t^s) = q(s) t^{s + e} + ..., q non nullo."""
    generic = Fr(1, 97)
    return min(p for p, _ in series_residual(equation, {(generic, 0): Fr(1)}, centre)) - generic

def series_solutions(equation, order, centre, start, reach):
    """Una base delle soluzioni vicino al centro, troncate alla potenza reach: si cercano
    fra le somme di t^{start + j} (ln t)^l, l = 0, 1, e le condizioni sono i termini
    dell'equazione che i termini lasciati fuori non toccano."""
    low = series_low(equation, centre)
    unknown = [(start + j, l) for j in range(int(reach - start) + 1) for l in (0, 1)]
    columns = [series_residual(equation, {u: Fr(1)}, centre, SERIES_TOP) for u in unknown]
    top = unknown[-1][0] + low
    keys = sorted({k for c in columns for k in c if k[0] <= top})
    rows = [[c.get(k, Fr(0)) for c in columns] for k in keys]
    return [{u: v for u, v in zip(unknown, vector) if v} for vector in kernel(rows, len(unknown))]

def kernel(rows, n):
    """Una base del nucleo della matrice rows, di n colonne."""
    pivots, chosen = [], []
    for row in rows:
        row = list(row)
        for p, r in zip(pivots, chosen):
            if row[p]:
                k = row[p]
                row = [a - k * b for a, b in zip(row, r)]
        lead = next((i for i, v in enumerate(row) if v), None)
        if lead is None:
            continue
        k = row[lead]
        row = [v / k for v in row]
        chosen = [[a - r[lead] * b for a, b in zip(r, row)] if r[lead] else r for r in chosen]
        pivots.append(lead)
        chosen.append(row)
    out = []
    for free in range(n):
        if free in pivots:
            continue
        vector = [Fr(0)] * n
        vector[free] = Fr(1)
        for p, r in zip(pivots, chosen):
            vector[p] = -r[free]
        out.append(vector)
    return out

def expansion_parts(text):
    """Le parti di un enunciato sugli sviluppi: (lettere, valori o None, per ogni, nomi, S,
    centro, da destra, [(numeratore, divisore)])."""
    letters, values = [], None
    found = re.fullmatch(r'\s*\\\{(\(.*?\)|[a-z](?:_\d)?) \\in \\mathbb\{R\}(?:\^\{(\d+)\})? \\mid (.*?)\\\}(?: = \\\{(.*)\\\})?\s*', text)
    if text.lstrip().startswith('\\{'):
        if not found:
            raise SeriesUnread('request')
        letters = [n.strip() for n in found[1].strip('()').split(',')]
        if len(letters) != int(found[2] or 1) or (found[1][0] == '(') != bool(found[2]):
            raise SeriesUnread('space')
        if found[4] is not None:
            values = [series_number(v) for v in series_split(found[4][1:-1] if len(letters) > 1 else found[4], ',')]
        text = found[3]
    found = re.fullmatch(r'\s*\\(forall|exists) ([^\\]*) \\in (\\\{.*\\\})\\ \((\\lim.*)\)\s*', text)
    if not found:
        raise SeriesUnread('quantifier')
    names = [n.strip() for n in found[2].split(',')]
    if len(set(names + letters)) != len(names + letters):
        raise SeriesUnread('names')
    limits, centre, sided = [], None, None
    for part in series_split(found[4], '\\land'):
        m = re.fullmatch(r'\s*\\lim_\{x \\to (.*?)(\^\{\+\})?\} \\frac\{(.*)\}\{(.*?)\} = 0\s*', part)
        if not m:
            raise SeriesUnread('limit')
        depth, cut = 0, None
        whole = part[part.index('\\frac{') + 5:part.rindex('= 0')].strip()
        for i, c in enumerate(whole):
            depth += (c == '{') - (c == '}')
            if not depth:
                cut = i
                break
        here = series_number(m[1])
        if centre is not None and (here != centre or bool(m[2]) != sided):
            raise SeriesUnread('two points')
        centre, sided = here, bool(m[2])
        limits.append((whole[1:cut], whole[cut + 1:].strip()[1:-1]))
    return letters, values, found[1] == 'forall', names, found[3], centre, sided, limits

def expansion_true(text):
    """La verità di un enunciato sugli sviluppi; di una richiesta senza valori, la n-upla
    unica (o None)."""
    letters, values, every, names, S, centre, sided, limits = expansion_parts(text)
    order, ends, equation, data, point = series_set(S)
    if not series_regular(equation, order, ends) or (centre in ends) != sided or (ends[0] is not None and centre < ends[0]) or (ends[1] is not None and centre > ends[1]) or (sided and centre != ends[0]):
        raise SeriesUnread('interval')
    if data and point != centre:
        raise SeriesUnread('point')
    # I primi esponenti: le radici razionali del polinomio indiciale.
    if sided:
        roots = [Fr(p, q) for q in range(1, 13) for p in range(-14 * q, 14 * q + 1) if math.gcd(p, q) == 1]
        low = series_low(equation, centre)
        first = [r for r in roots if (r + low, 0) not in series_residual(equation, {(r, 0): Fr(1)}, centre)]
        starts = {}
        for r in first:
            starts.setdefault(r % 1, r)
            starts[r % 1] = min(starts[r % 1], r)
    else:
        starts = {Fr(0): Fr(0)}
    env = {'x': series_around(centre)}
    power = []
    for _, below in limits:
        d = series_value(series_tree(below), env)
        if len(d) != 1 or min(d)[1]:
            raise SeriesUnread('divisor')
        power.append(min(d)[0])
    reach = max([0] + power) + 8
    basis = []
    for start in starts.values():
        basis += series_solutions(equation, order, centre, start, start + math.ceil(reach - start))
    if len(basis) != order:
        raise SeriesUnread('dimension %d' % len(basis))
    # Le incognite: i coefficienti di ogni funzione nella base, poi le lettere, poi 1.
    count = len(names) * order + len(letters) + 1
    rows = []
    for j in range(len(names)):
        for k, v in data.items():
            row = [Fr(0)] * count
            for g, b in enumerate(basis):
                row[j * order + g] = b.get((Fr(k), 0), Fr(0)) * math.factorial(k)
            row[-1] = -v
            rows.append(row)
    given = len(rows)
    for (top, _), N in zip(limits, power):
        top = re.sub(r'([a-z])_(\d)', r'\1_{\2}', top)
        for n in names:
            top = top.replace(re.sub(r'_(\d)', r'_{\1}', n) + '(x)', '(%s)' % re.sub(r'_(\d)', r'_{\1}', n))
        tree = series_tree(top)
        def at(j=None, g=None, letter=None):
            local = dict(env)
            for i, n in enumerate(names):
                local[re.sub(r'_(\d)', r'_{\1}', n)] = basis[g] if i == j else {}
            for n in letters:
                local[re.sub(r'_(\d)', r'_{\1}', n)] = {(Fr(0), 0): Fr(1)} if n == letter else {}
            return series_value(tree, local)
        base = at()
        columns = [series_add(at(j, g), base, -1) for j in range(len(names)) for g in range(order)] + [series_add(at(letter=n), base, -1) for n in letters] + [base]
        for key in sorted({k for c in columns for k in c if k[0] <= N}):
            rows.append([c.get(key, Fr(0)) for c in columns])
    owned = len(names) * order
    if every and not letters:
        # Ogni soluzione con i dati deve soddisfare i limiti: le righe dei limiti
        # sono combinazioni di quelle dei dati.
        return rank_of(rows[:given]) == rank_of(rows) and consistent(rows[:given])
    if not letters:
        return consistent(rows)
    if every:
        # Le lettere non dipendono dalla soluzione: le righe si riducono con i dati.
        free = kernel([r[:owned] for r in rows[:given]], owned)
        if any(sum(a * b for a, b in zip(r[:owned], v)) for r in rows[given:] for v in free):
            return None if values is None else False
    answer = unique(rows, owned)
    if values is None:
        return answer
    return answer == values

def reduced(rows):
    """La forma ridotta: (colonna guida, riga)."""
    out = []
    for row in rows:
        row = list(row)
        for p, r in out:
            if row[p]:
                k = row[p]
                row = [a - k * b for a, b in zip(row, r)]
        lead = next((i for i, v in enumerate(row) if v), None)
        if lead is None:
            continue
        k = row[lead]
        row = [v / k for v in row]
        out = [(p, [a - r[lead] * b for a, b in zip(r, row)] if r[lead] else r) for p, r in out] + [(lead, row)]
    return out

def rank_of(rows):
    return len(reduced(rows))

def consistent(rows):
    return not rows or all(p < len(rows[0]) - 1 for p, _ in reduced(rows))

def unique(rows, owned):
    """I valori delle colonne da owned in poi, se il sistema li determina; altrimenti
    None."""
    if not consistent(rows):
        return None
    n = len(rows[0]) - 1
    values = {}
    for p, r in reduced(rows):
        if p >= owned and not any(r[p + 1:n]):
            values[p] = -r[n]
    return [values[i] for i in range(owned, n)] if len(values) == n - owned else None

def rational_tex(q):
    q = Fr(q)
    if q.denominator == 1:
        return str(q.numerator)
    return '%s\\frac{%d}{%d}' % ('-' if q < 0 else '', abs(q.numerator), q.denominator)

def poly_text(p, t):
    """Un polinomio in t, dal grado più basso."""
    out = ''
    for k, c in enumerate(p):
        if not c:
            continue
        size = rational_tex(abs(c))
        term = size if not k else (size if abs(c) != 1 else '') + t + ('^{%d}' % k if k > 1 else '')
        out += (' + ' if c > 0 else ' - ') + term if out else ('-' if c < 0 else '') + term
    return out or '0'

def series_problem(rng):
    """Un'equazione con una ricorrenza di due termini: (equazione, intervallo, dati)."""
    centre = rng.choice([0, 0, 0, 1, -2])
    t = 'x' if not centre else '(x %s %d)' % ('-' if centre > 0 else '+', abs(centre))
    k = rng.choice([1, 2, 2, 3, 4])
    a, a1 = rng.choice([1, 1, 2, 3]), rng.choice([0, 0, 1, -1, 2, -3])
    data = ''
    if rng.random() < 0.4 and k > 1:
        P2, P1, P0 = [a] + [0] * (k - 1) + [a1], [0] * (k - 1) + [rng.randint(-5, 6)], [0] * (k - 2) + [rng.choice([-7, -4, -2, -1, 1, 2, 3, 6])]
        sided = False
        if rng.random() < 0.4:
            data = " \\land y(%d) = %d \\land y'(%d) = %d" % (centre, rng.randint(-3, 3), centre, rng.randint(-3, 3))
    else:
        r1 = Fr(rng.randint(-3, 4), rng.choice([1, 1, 2, 3]))
        r2 = r1 - rng.choice([0, 0, 1, 1, 2, 3, 4, Fr(1, 2), Fr(1, 3)])
        d = (a * (r1 + r2 - 1)).denominator * (a * r1 * r2).denominator
        a, a1 = a * d, a1 * d
        P2 = [0, 0, a] + [0] * (k - 1) + [a1]
        P1 = [0, int(a * (1 - r1 - r2))] + [0] * (k - 1) + [rng.randint(-5, 6)]
        P0 = [int(a * r1 * r2)] + [0] * (k - 1) + [rng.choice([-6, -2, -1, 1, 2, 3, 5])]
        sided = True
    rho = float('inf') if not a1 else (a / abs(a1)) ** (1 / k)
    if rho == float('inf'):
        I = '(%d, \\infty)' % centre if sided else '\\mathbb{R}'
    else:
        r = Fr(max(1, int(rho * 4)), 4) if rho >= 0.25 else Fr(1, 8)
        I = '(%s, %s)' % (rational_tex(centre if sided else centre - r), rational_tex(centre + r))
    terms = [(poly_text(P2, t), "y''"), (poly_text(P1, t), "y'"), (poly_text(P0, t), 'y')]
    equation = ''
    for p, y in terms:
        if p != '0':
            equation += (' + ' if equation else '') + '(%s)%s' % (p, y)
    return equation + ' = 0', I, data, centre, sided

def expansion_problem(rng):
    """Un'equazione a coefficienti polinomiali qualsiasi in un punto ordinario, con dati."""
    centre = rng.choice([0, 0, 1, -1, 2])
    order = rng.choice([1, 2, 2, 2])
    t = 'x' if not centre else '(x %s %d)' % ('-' if centre > 0 else '+', abs(centre))
    P = [[rng.randint(-3, 3) for _ in range(rng.randint(1, 3))] for _ in range(order + 1)]
    P[0] = [rng.choice([1, 2, 3, 4]), rng.choice([0, 1, -1, 2]), rng.choice([0, 0, 1])]
    r = Fr(1, 4) if P[0][1] or P[0][2] else Fr(5)
    names = ["y''", "y'", 'y'][2 - order:]
    equation = ' + '.join('(%s)%s' % (poly_text(p, t), y) for p, y in zip(P, names) if any(p)) + ' = 0'
    data = [rng.randint(-3, 3) for _ in range(order)]
    ini = ''.join(' \\land y%s(%d) = %d' % ("'" * i, centre, v) for i, v in enumerate(data))
    S = '\\{y \\in C^{%d}((%s, %s)) \\mid \\forall x \\in (%s, %s)\\ (%s)%s\\}' % ((order,) + (rational_tex(centre - r), rational_tex(centre + r)) * 2 + (equation, ini))
    return S, equation, centre, t, data, order

def series_answer_changed(rng, text):
    """text con un numero cambiato."""
    spots = [m for m in re.finditer(r'(?<!c_)(?<![\d_])\d+', text)]
    spot = rng.choice(spots)
    return text[:spot.start()] + str(max(0, int(spot.group()) + rng.choice([-1, 1, 2]))) + text[spot.end():]

def fuzz_series(executable, seed, count, work):
    rng = random.Random(seed)
    os.makedirs(work, exist_ok=True)
    def decide(cases, name):
        path = os.path.join(work, '%s_%d.tex' % (name, seed))
        with open(path, 'w') as out:
            out.write('\\begin{enumerate}\n' + ''.join('\\item $\\displaystyle %s$\n' % text for _, text in cases) + '\\end{enumerate}\n')
        output = subprocess.run([executable, '--certificates', path[:-4] + '.cert', path], capture_output=True, text=True, timeout=7200).stdout
        verdicts = [line.split('.', 1)[1].strip() for line in output.split('\n') if re.match(r' *\d+\. ', line)]
        if len(verdicts) != len(cases):
            print('BUG: %d verdicts for %d statements' % (len(verdicts), len(cases)))
        return verdicts
    stats = {}
    def note(kind, verdict):
        key = kind + ' ' + verdict.split()[0]
        stats[key] = stats.get(key, 0) + 1
    def judge(kind, text, verdict, truth):
        """truth: True, False o un errore di lettura dell'oracolo."""
        note(kind, verdict)
        positive = verdict.startswith(('PROVED', 'SOLVED'))
        if isinstance(truth, Exception):
            if positive or verdict.startswith('FALSE'):
                print('SUSPECT: %s cannot be judged (%s), %s: %s' % (kind, truth, verdict[:60], text))
        elif positive and not truth or verdict.startswith('FALSE') and truth:
            print('BUG: %s is %s: %s' % (kind, verdict[:300], text))
        elif os.environ.get('FUZZ_NOTES') and not positive and not verdict.startswith('FALSE'):
            print('NOTE: %s, %s, not decided: %s\n  %s' % (kind, truth, text, verdict[:200]))
    def truth_of(function, text):
        try:
            return function(text)
        except (SeriesUnread, ZeroDivisionError, OverflowError, ValueError, AttributeError) as error:
            return error

    # Le richieste di serie, poi le affermazioni che nascono dalle risposte.
    problems = [series_problem(rng) for _ in range(count)]
    requests = [('series', '\\{y \\in C^{2}(%s) \\mid \\forall x \\in %s\\ (%s)%s\\}' % (I, I, equation, data)) for equation, I, data, _, _ in problems]
    second = []
    for (kind, text), verdict in zip(requests, decide(requests, 'series')):
        if not verdict.startswith('SOLVED'):
            note(kind, verdict)
            if os.environ.get('FUZZ_NOTES'):
                print('NOTE: %s not decided: %s\n  %s' % (kind, text, verdict[:200]))
            continue
        found = re.search(r'\\\{x \\mapsto .*\\\}', verdict)
        claim = text + ' = ' + (found[0] if found else '')
        if not found or not re.search(r'\\sum', found[0]) and not re.fullmatch(r"[-+*/^_{}()\\,.a-z0-9 ]*", re.sub(r'\\(?:frac|ln|mid|mapsto|in|mathbb|sum|prod|infty|\{|\})|R', '', found[0])) or re.search(r'\\(?:sin|cos|sqrt|arctan|cosh|sinh|left)|e\^', found[0]):
            stats['elementary answer'] = stats.get('elementary answer', 0) + 1
            continue
        judge(kind, claim, verdict, truth_of(series_statement_true, claim))
        second.append(('claim', claim))
        for _ in range(2):
            changed = text + ' = ' + series_answer_changed(rng, found[0])
            if changed != claim:
                second.append(('changed claim', changed))
        if 'c_2' in found[0] and ' + c_2' in found[0]:
            second.append(('lost constant', text + ' = \\{x \\mapsto ' + found[0][len('\\{x \\mapsto '):found[0].index(' + c_2')] + ' \\mid c_1 \\in \\mathbb{R}\\}'))

    # Gli sviluppi in un punto ordinario.
    for _ in range(count):
        S, equation, centre, t, data, order = expansion_problem(rng)
        n = rng.randint(order, 6)
        y = series_solution(equation, centre, data, order, n)
        p = [y.get((Fr(k), 0), Fr(0)) for k in range(n + 1)]
        shape = lambda T, N: '\\forall y \\in %s\\ (\\lim_{x \\to %d} \\frac{y(x) - (%s)}{%s^{%d}} = 0)' % (S, centre, T, t, N)
        second.append(('expansion', shape(poly_text(p, t), n)))
        wrong = list(p)
        wrong[rng.randrange(n + 1)] += rng.choice([-1, 1, Fr(1, 2)])
        second.append(('changed expansion', shape(poly_text(wrong, t), n)))
        second.append(('one order more', shape(poly_text(p, t), n + 1)))
        letters = ['a_%d' % k for k in range(n + 1)]
        T = ' + '.join(a + ('' if not k else t + ('^{%d}' % k if k > 1 else '')) for k, a in enumerate(letters))
        second.append(('coefficients', '\\{(%s) \\in \\mathbb{R}^{%d} \\mid %s\\}' % (', '.join(letters), n + 1, shape(T, n))))

    # Gli sviluppi di due soluzioni in un punto singolare, con le lettere e poi con i valori.
    for _ in range(count):
        equation, I, _, centre, sided = series_problem(rng)
        if not sided or centre:
            continue
        extra = '(%s)%s' % (poly_text([0] * rng.choice([1, 2, 3]) + [rng.choice([-2, -1, 1, 3])], 'x'), rng.choice(['y', "xy'"]))
        equation = equation.replace(' = 0', ' + %s = 0' % extra)
        S = '\\{y \\in C^{2}(%s) \\mid \\forall x \\in %s\\ (%s)\\}' % (I, I, equation)
        r = Fr(rng.randint(-6, 8), rng.choice([1, 1, 2, 3]))
        second.append(('Frobenius', '\\{(a, b) \\in \\mathbb{R}^{2} \\mid \\exists y \\in %s\\ (\\lim_{x \\to 0^{+}} \\frac{y(x) - (x^{%s}(1 + ax + bx^{2}))}{x^{%s}} = 0)\\}' % (S, rational_tex(r), rational_tex(r + 2))))
        second.append(('Frobenius', '\\exists y \\in %s\\ (\\lim_{x \\to 0^{+}} \\frac{y(x) - x^{%s}}{x^{%s}} = 0)' % (S, rational_tex(r), rational_tex(r))))
    third = []
    for (kind, text), verdict in zip(second, decide(second, 'claims')):
        if kind not in ('coefficients', 'Frobenius') or not text.startswith('\\{'):
            judge(kind, text, verdict, truth_of(series_statement_true if 'mapsto' in text else expansion_true, text))
            continue
        # Una richiesta: i valori devono essere quelli dell'oracolo.
        values = truth_of(expansion_true, text)
        if isinstance(values, Exception):
            judge(kind, text, verdict, values)
            continue
        found = re.search(r'\\\{\(?(.*?)\)?\\\}', verdict)
        solved = verdict.startswith('SOLVED')
        judge(kind, text, verdict, bool(solved and values is not None and [series_number(v) for v in found[1].split(', ')] == values))
        if solved:
            third += [(kind + ' as a claim', text + ' = ' + found[0]), (kind + ' changed', text + ' = ' + series_answer_changed(rng, found[0]))]
    for (kind, text), verdict in zip(third, decide(third, 'values')):
        judge(kind, text, verdict, truth_of(expansion_true, text))
    print('seed %d: %d statements; %s' % (seed, len(requests) + len(second) + len(third), ', '.join('%s %d' % kv for kv in sorted(stats.items()))))

def series_blocks(path):
    with open(path) as source:
        return [b for b in re.split(r'(?=^certificate )', source.read(), flags=re.M) if re.match(r'certificate ode-(?:power-series|expansion)\n', b)]

def forge_series(checker, path, seed, count, work):
    """Cambia un numero, un segno, una lettera o una parola in un certificato
    ode-power-series o ode-expansion, o scambia le tesi, e giudica ciò che resta
    accettato: 'true' solo su un enunciato vero, 'false ...' solo su uno falso."""
    rng = random.Random(seed)
    os.makedirs(work, exist_ok=True)
    blocks = series_blocks(path)
    accepted = right = 0
    def alter(text):
        words = re.findall(r'\\[a-zA-Z]+|\d+|.', text, re.S)
        spots = [i for i, w in enumerate(words) if w.isdigit() or w in '+-!mnjyx' or w in ('\\sum', '\\prod', '\\forall', '\\exists', '\\ln', '\\infty')]
        i = rng.choice(spots)
        w = words[i]
        if w.isdigit():
            words[i] = str(max(0, int(w) + rng.choice([-1, 1, 2])))
        elif w in '+-':
            words[i] = '-' if w == '+' else '+'
        elif w == '!':
            words[i] = ''
        elif w in 'mnjyx':
            words[i] = rng.choice([o for o in 'mnjyx' if o != w])
        else:
            words[i] = {'\\sum': '\\prod', '\\prod': '\\sum', '\\forall': '\\exists', '\\exists': '\\forall', '\\ln': '', '\\infty': '9'}[w]
        return ''.join(words)
    for _ in range(count):
        block = rng.choice(blocks)
        lines = block.rstrip('\n').split('\n')
        fields = {l.split(' ', 1)[0]: k for k, l in enumerate(lines)}
        source = bytes.fromhex(lines[fields['source']].split()[2]).decode()
        answer = lines[fields['answer']].split()
        answer = '' if answer[1] == '0' else bytes.fromhex(answer[2]).decode()
        choice = rng.random()
        if choice < 0.45:
            source = alter(source)
        elif choice < 0.65 and answer:
            answer = alter(answer)
        elif choice < 0.75:
            other = rng.choice(blocks).split('\n')
            lines[fields['claim']] = next(l for l in other if l.startswith('claim'))
        elif choice < 0.85:
            lines[fields['claim']] = rng.choice(['claim false dimension', 'claim false', 'claim true'] + ['claim false residual %d %d %d' % (i, s, l) for i in (0, 1) for s in (0, 2) for l in (0, 1)] + ['claim false initial 0 0'])
        else:
            k = fields.get(rng.choice(['center', 'late']), fields.get('roots'))
            head, rest = lines[k].split(' ', 1)
            words = rest.split(' ')
            i = rng.choice([i for i, w in enumerate(words) if re.search(r'\d', w)])
            words[i] = re.sub(r'\d+', lambda m: str(int(m[0]) + 1), words[i])
            lines[k] = head + ' ' + ' '.join(words)
        for name, text in (('source', source), ('answer', answer)):
            raw = text.encode()
            lines[fields[name]] = '%s %d %s' % (name, len(raw), raw.hex() or '-')
        name = os.path.join(work, 'forged_series_%d.cert' % seed)
        with open(name, 'w') as out:
            out.write('\n'.join(lines) + '\n')
        if '1 certificates accepted' not in subprocess.run([checker, name], capture_output=True, text=True, timeout=600).stdout:
            continue
        accepted += 1
        statement = re.sub(r'^\\displaystyle ', '', source)
        if answer:
            statement += ' = ' + answer
        claimed = lines[fields['claim']] == 'claim true'
        try:
            truth = (series_statement_true if 'mapsto' in statement else expansion_true)(statement)
        except (SeriesUnread, ZeroDivisionError, OverflowError, ValueError, AttributeError) as error:
            print('SUSPECT: an accepted certificate cannot be judged (%s): %s %s' % (error, lines[fields['claim']], statement))
            continue
        if bool(truth) == claimed:
            right += 1
        else:
            print('BUG: a false certificate is accepted: %s %s' % (lines[fields['claim']], statement))
    print('seed %d: %d altered certificates, %d accepted, %d of them true' % (seed, count, accepted, right))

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
    """Altera una parola dei certificati del file path (scritto con
    --certificates), toglie una riga a un ode-implicit, oppure scambia gli enunciati
    di due di loro, e li dà al verificatore."""
    rng = random.Random(seed)
    os.makedirs(work, exist_ok=True)
    with open(path) as source:
        blocks = [b for b in re.split(r'(?=^certificate ode-(?:system-|implicit-)?source$)', source.read(), flags=re.M) if re.match('certificate ode-(system-|implicit-)?source', b) and '\nclaim equal\n' in b]
    inner = [b[re.search(r'^certificate ode(-system|-implicit)?$', b, re.M).start():b.index('\nend\n') + 5] for b in blocks]
    def holds(body, original=''):
        """Il giudizio dell'oracolo; un certificato malformato non afferma niente."""
        try:
            if body.startswith('certificate ode-implicit'):
                return implicit_certificate_true(body, [tree_of('(%s)' % t)[-1] for t in re.findall(r'^avoid (.*)$', original, re.M)])
            return (system_certificate_true if body.startswith('certificate ode-system') else certificate_true)(body)
        except (KeyError, IndexError, TypeError, ValueError, ZeroDivisionError, OverflowError):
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
                made.append((re.sub(r'(?m)^source .*$', lambda m: other, blocks[i], count=1), None, ''))
            continue
        lines = inner[i].split('\n')
        dropped = [k for k, l in enumerate(lines) if l.split(' ')[0] in ('single', 'avoid', 'zero', 'cofactor')]
        if dropped and rng.random() < 0.2:
            del lines[rng.choice(dropped)]
            made.append(('\n'.join(lines), '\n'.join(lines), inner[i]))
            continue
        k = rng.choice([k for k, l in enumerate(lines) if l.split(' ')[0] in ('equation', 'family', 'derivative', 'slope', 'interval', 'independent', 'initial', 'constants', 'relation', 'single', 'avoid', 'zero', 'factor', 'cofactor')])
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
        elif w in ('solution', 'undefined', 'missed'):
            words[s] = rng.choice(['solution 0', 'undefined', 'missed'])
        else:
            words[s] = rng.choice(['0', '1', '2'])
        lines[k] = head + ' ' + ''.join(words).strip()
        body = '\n'.join(lines)
        if body != inner[i]:
            made.append((body, body, inner[i]))
    accepted = truths = 0
    for text, body, original in made:
        name = os.path.join(work, 'forged_%d.cert' % seed)
        with open(name, 'w') as out:
            out.write(text)
        answer = subprocess.run([checker, name], capture_output=True, text=True, timeout=600).stdout
        if '1 certificates accepted' not in answer:
            continue
        accepted += 1
        if body is not None and holds(body, original):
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
    elif len(sys.argv) == 6 and sys.argv[1] == 'fuzz-nonlinear':
        fuzz_nonlinear(sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5])
    elif len(sys.argv) == 6 and sys.argv[1] == 'fuzz-transform':
        fuzz_transform(sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5])
    elif len(sys.argv) == 7 and sys.argv[1] == 'forge-transform':
        forge_transform(sys.argv[2], sys.argv[3], int(sys.argv[4]), int(sys.argv[5]), sys.argv[6])
    elif len(sys.argv) == 6 and sys.argv[1] == 'fuzz-series':
        fuzz_series(sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5])
    elif len(sys.argv) == 7 and sys.argv[1] == 'forge-series':
        forge_series(sys.argv[2], sys.argv[3], int(sys.argv[4]), int(sys.argv[5]), sys.argv[6])
    elif len(sys.argv) == 7 and sys.argv[1] == 'forge':
        forge(sys.argv[2], sys.argv[3], int(sys.argv[4]), int(sys.argv[5]), sys.argv[6])
    else:
        print(__doc__)
        sys.exit(2)
