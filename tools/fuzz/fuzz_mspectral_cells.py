#!/usr/bin/env python3
"""Fuzzing differenziale degli spettri con un parametro reale (capitolo 297 di
main.c e di checker.c).

Uso: python3 -I fuzz_mspectral_cells.py <mathresearcher> <seme> <quanti> <cartella di lavoro>

Genera a caso matrici n x n, 2 <= n <= 4, con elementi polinomi in una
lettera, in cinque modi: elementi liberi, a blocchi, triangolari a blocchi,
compagne di un polinomio, simmetriche con una perturbazione. Per ognuna
chiede una di queste cose:
  set:    \\{a | Diagonalizable_K(A(a))\\}, con K = R o C, da sola, con un
          confronto tra polinomi o con la negazione di un'altra;
  family: Spec, AlgebraicMultiplicities o GeometricMultiplicities per ogni a;
  claim:  dopo un insieme risolto, \\forall a (Diagonalizable \\iff risposta),
          che deve essere dimostrato, e una risposta alterata (un estremo
          spostato, un segno con l'uguale aggiunto o tolto, un pezzo
          dimenticato), che l'oracolo conferma diversa e che deve essere FALSE.

L'oracolo non usa il programma e non segue il suo metodo. In un valore t del
parametro, razionale o algebrico reale esatto, calcola il polinomio
caratteristico q con i minori principali di A, la sua parte senza quadrati r,
e decide: A è diagonalizzabile su C se e solo se r(A) = 0; su R se in più r ha
tante radici reali quanto il suo grado (Sturm con segni esatti). La
molteplicità geometrica totale di una classe z è la dimensione del nucleo di
z(A). I valori t sono gli estremi scritti nella risposta, punti vicini a
sinistra e a destra, una griglia di razionali e tutti i valori in cui la
risposta può cambiare, che l'oracolo si calcola da sé (special()): così un
valore isolato dimenticato dalla risposta si vede.

BUG: un insieme o un valore scritto è diverso dall'oracolo in un t, o un
enunciato falso è dimostrato, o uno vero è dichiarato falso. SUSPECT: la
risposta non si legge. Stampa quanti problemi il programma decide.
"""
import random
import re
import subprocess
import sys
from fractions import Fraction as Q
from functools import reduce
from itertools import combinations
from math import gcd, isqrt, sqrt
from pathlib import Path


class Surd:
    """p + q sqrt(s), con s intero positivo non quadrato e p, q razionali."""

    def __init__(self, p, q=0, s=2):
        self.p, self.q, self.s = Q(p), Q(q), s

    def lift(self, o):
        return o if isinstance(o, Surd) else Surd(o, 0, self.s)

    def __add__(self, o):
        o = self.lift(o)
        return Surd(self.p + o.p, self.q + o.q, self.s)

    __radd__ = __add__

    def __neg__(self):
        return Surd(-self.p, -self.q, self.s)

    def __sub__(self, o):
        return self + (-self.lift(o))

    def __rsub__(self, o):
        return self.lift(o) - self

    def __mul__(self, o):
        o = self.lift(o)
        return Surd(self.p * o.p + self.s * self.q * o.q, self.p * o.q + self.q * o.p, self.s)

    __rmul__ = __mul__

    def __truediv__(self, o):
        o = self.lift(o)
        n = o.p * o.p - self.s * o.q * o.q
        return self * Surd(o.p / n, -o.q / n, self.s)

    def __rtruediv__(self, o):
        return self.lift(o) / self

    def __eq__(self, o):
        o = self.lift(o)
        return self.p == o.p and self.q == o.q

    def sign(self):
        a, b = (self.p > 0) - (self.p < 0), (self.q > 0) - (self.q < 0)
        if a == b or b == 0:
            return a
        if a == 0:
            return b
        d = self.p * self.p - self.s * self.q * self.q
        return a if d > 0 else b

    def __float__(self):
        return float(self.p) + float(self.q) * sqrt(self.s)


class Named:
    """L'unica radice di un polinomio in un intervallo aperto: \\alpha_j."""

    def __init__(self, p, low, high):
        self.p, self.low, self.high = p, low, high
        if real_roots_between(p, low, high) != 1 or value(p, low) == 0 or value(p, high) == 0:
            raise ValueError('the named interval does not isolate one root')

    def minus(self, x):
        """Il segno di questa radice meno x, un razionale o un Surd."""
        if sign(x - self.low) <= 0:
            return 1
        if sign(x - self.high) >= 0:
            return -1
        if value(self.p, x) == 0:
            return 0
        return 1 if real_roots_between(self.p, x, self.high) else -1

    def __float__(self):
        if not hasattr(self, 'near'):
            low, high = self.low, self.high
            for _ in range(60):
                middle = (low + high) / 2
                if self.minus(middle) > 0:
                    low = middle
                else:
                    high = middle
            self.near = float(low)
        return self.near


class Algebraic:
    """Un elemento di Q(r), con r una radice Named: un polinomio c modulo r.p,
    che può non essere irriducibile. Vale zero se c, o un suo divisore comune
    con r.p, ha r come radice."""

    def __init__(self, root, c):
        self.root, self.c = root, pdiv(trim(c), root.p)[1]

    def lift(self, o):
        return o if isinstance(o, Algebraic) else Algebraic(self.root, [Q(o)])

    def __add__(self, o):
        return Algebraic(self.root, padd(self.c, self.lift(o).c))

    __radd__ = __add__

    def __neg__(self):
        return Algebraic(self.root, [-x for x in self.c])

    def __sub__(self, o):
        return Algebraic(self.root, padd(self.c, self.lift(o).c, -1))

    def __rsub__(self, o):
        return self.lift(o) - self

    def __mul__(self, o):
        return Algebraic(self.root, pmul(self.c, self.lift(o).c))

    __rmul__ = __mul__

    def __truediv__(self, o):
        o = self.lift(o)
        if o == 0:
            raise ZeroDivisionError('an algebraic denominator is zero')
        p = pdiv(self.root.p, pgcd(self.root.p, o.c))[0]      # contiene ancora r
        a, b, x, y = p, pdiv(o.c, p)[1], [], [Q(1)]
        while len(b) > 1:
            q, rest = pdiv(a, b)
            a, b, x, y = b, rest, y, padd(x, pmul(q, y), -1)
        return self * Algebraic(self.root, [v / b[0] for v in y])

    def __rtruediv__(self, o):
        return self.lift(o) / self

    def __eq__(self, o):
        c = (self - o).c
        if len(c) < 2:
            return not c
        g = pgcd(self.root.p, c)
        return len(g) > 1 and real_roots_between(g, self.root.low, self.root.high) > 0

    def sign(self):
        if self == 0:
            return 0
        low, high = self.root.low, self.root.high
        c = self.c
        while len(c) > 1 and (value(c, low) == 0 or real_roots_between(c, low, high)):
            middle = (low + high) / 2
            if self.root.minus(middle) >= 0:
                low = middle
            else:
                high = middle
        return sign(value(c, high) if len(c) > 1 else c[0])

    def __float__(self):
        if not self.c or self == 0:
            return 0.0
        if len(self.c) == 1:
            return float(self.c[0])
        # Si raffina la radice con razionali e si applica Horner a un
        # intervallo razionale. Arrotondare prima il parametro può perdere
        # tutto il valore per cancellazione fra potenze di grado alto.
        low, high = self.root.low, self.root.high
        for _ in range(256):
            bottom = top = Q(0)
            for c in reversed(self.c):
                products = (bottom * low, bottom * high, top * low, top * high)
                bottom, top = min(products) + c, max(products) + c
            if float(bottom) == float(top):
                return float(bottom)
            middle = (low + high) / 2
            if self.root.minus(middle) > 0:
                low = middle
            else:
                high = middle
        raise ValueError('the algebraic value could not be rounded')


def exact(t):
    """Il valore t come numero con cui fare i conti."""
    return Algebraic(t, [Q(0), Q(1)]) if isinstance(t, Named) else t


def sign(x):
    return x.sign() if isinstance(x, (Surd, Algebraic)) else (x > 0) - (x < 0)


# Polinomi: liste di coefficienti dal grado 0, senza zeri in cima.
def trim(p):
    p = list(p)
    while p and p[-1] == 0:
        p.pop()
    return p


def padd(a, b, k=1):
    n = max(len(a), len(b))
    return trim([(a[i] if i < len(a) else 0) + k * (b[i] if i < len(b) else 0) for i in range(n)])


def pmul(a, b):
    out = [Q(0)] * (len(a) + len(b) - 1) if a and b else []
    for i, x in enumerate(a):
        for j, y in enumerate(b):
            out[i + j] = out[i + j] + x * y
    return trim(out)


def pdiv(a, b):
    a, q = list(a), [Q(0)] * max(0, len(a) - len(b) + 1)
    while len(a) >= len(b):
        c = a[-1] / b[-1]
        k = len(a) - len(b)
        q[k] = c
        for i, y in enumerate(b):
            a[i + k] = a[i + k] - c * y
        a.pop()
        a = trim(a)
    return trim(q), a


def pgcd(a, b):
    while b:
        a, b = b, pdiv(a, b)[1]
    return [x / a[-1] for x in a]


def slope(p):
    return trim([i * p[i] for i in range(1, len(p))])


def value(p, x):
    x, r = exact(x), Q(0)
    for c in reversed(p):
        r = r * x + c
    return r


def sturm(p):
    chain = [p, slope(p)]
    while chain[-1]:
        chain.append([-x for x in pdiv(chain[-2], chain[-1])[1]])
    return chain[:-1]


def changes(signs):
    s = [x for x in signs if x]
    return sum(1 for i in range(1, len(s)) if s[i] != s[i - 1])


def real_roots(p):
    """Numero di radici reali distinte, con la catena di Sturm."""
    chain = sturm(p)
    return changes(sign(c[-1]) * (1 if len(c) % 2 else -1) for c in chain) - changes(sign(c[-1]) for c in chain)


def real_roots_between(p, low, high):
    """Numero di radici distinte in (low, high], che non sono radici doppie."""
    chain = sturm(p)
    return changes(sign(value(c, low)) for c in chain) - changes(sign(value(c, high)) for c in chain)


# Matrici su un campo esatto.
def mmul(a, b):
    n = len(a)
    return [[sum((a[i][k] * b[k][j] for k in range(n)), Q(0)) for j in range(n)] for i in range(n)]


def det(a):
    a, r = [list(x) for x in a], Q(1)
    for c in range(len(a)):
        p = next((i for i in range(c, len(a)) if a[i][c] != 0), None)
        if p is None:
            return Q(0)
        if p != c:
            a[c], a[p] = a[p], a[c]
            r = -r
        r = r * a[c][c]
        for i in range(c + 1, len(a)):
            k = a[i][c] / a[c][c]
            a[i] = [x - k * y for x, y in zip(a[i], a[c])]
    return r


def charpoly(a):
    """I coefficienti sono, a segno alterno, le somme dei minori principali."""
    n, out = len(a), []
    for k in range(n, -1, -1):
        total = Q(0)
        for mask in range(1 << n):
            pick = [i for i in range(n) if mask >> i & 1]
            if len(pick) == k:
                total = total + det([[a[i][j] for j in pick] for i in pick])
        out.append(total if k % 2 == 0 else -total)
    return out


def at_matrix(p, a):
    n = len(a)
    r = [[Q(0)] * n for _ in range(n)]
    for c in reversed(p):
        r = mmul(r, a)
        for i in range(n):
            r[i][i] = r[i][i] + c
    return r


def rank(a):
    a, r = [list(x) for x in a], 0
    for c in range(len(a)):
        p = next((i for i in range(r, len(a)) if a[i][c] != 0), None)
        if p is None:
            continue
        a[r], a[p] = a[p], a[r]
        for i in range(r + 1, len(a)):
            k = a[i][c] / a[r][c]
            a[i] = [x - k * y for x, y in zip(a[i], a[r])]
        r += 1
    return r


def substitute(m, t):
    return [[value(e, t) if e else Q(0) for e in row] for row in m]


def diagonalizable(m, t, field):
    a = substitute(m, t)
    chi = charpoly(a)
    r = pdiv(chi, pgcd(chi, slope(chi)))[0]
    r = [c / r[-1] for c in r]
    if any(x != 0 for row in at_matrix(r, a) for x in row):
        return False
    return field == 'C' or real_roots(r) == len(r) - 1


# I valori in cui la risposta può cambiare.
def roots(p):
    """Le radici reali di p: razionali, oppure Named con il polinomio più
    piccolo che si trova (di secondo grado quando due radici reali hanno somma
    e prodotto razionali)."""
    if len(p) < 2:
        return []
    p = pdiv(p, pgcd(p, slope(p)))[0]
    scale = 1
    for c in p:
        scale = scale * c.denominator // gcd(scale, c.denominator)
    p = [c * scale for c in p]
    top, out = abs(p[-1]), []

    def isolate(q):
        bound = 1 + max(abs(c / q[-1]) for c in q)
        todo, found = [(-bound, bound)], []
        while todo:
            low, high = todo.pop()
            k = real_roots_between(q, low, high)
            if k == 1 and value(q, high) != 0:
                found.append(Named(q, low, high))
            elif k:
                middle = (low + high) / 2
                while value(q, middle) == 0:
                    middle = (middle + high) / 2
                todo += [(low, middle), (middle, high)]
        return found

    def near(x):
        return Q(round(x * float(top)), int(top))

    for r in isolate(p):
        x = near(float(r))
        if value(p, x) == 0:
            out.append(x)
            p = pdiv(p, [-x, Q(1)])[0]
    done = False
    while len(p) > 3 and not done:
        done, reals = True, [float(r) for r in isolate(p)]
        for i, x in enumerate(reals):
            for y in reals[:i]:
                q = [near(x * y), -near(x + y), Q(1)]
                if done and not pdiv(p, q)[1]:
                    out += isolate(q)
                    p, done = pdiv(p, q)[0], False
    return out + (isolate(p) if len(p) > 1 else [])


def poly_det(a):
    """Il determinante di una matrice di polinomi, con lo sviluppo."""
    if not a:
        return [Q(1)]
    out = []
    for j, p in enumerate(a[0]):
        if p:
            out = padd(out, pmul(p, poly_det([r[:j] + r[j + 1:] for r in a[1:]])), -1 if j % 2 else 1)
    return out


def drop(a):
    """Il polinomio che si annulla dove il rango di a scende sotto quello
    generico: il massimo comune divisore dei minori dell'ordine del rango."""
    for k in range(min(len(a), len(a[0])), 0, -1):
        g = []
        for rows in combinations(range(len(a)), k):
            for cols in combinations(range(len(a[0])), k):
                d = poly_det([[a[i][j] for j in cols] for i in rows])
                g = pgcd(g, d) if g and d else g or d
        if g:
            return g
    return [Q(1)]


def interpolate(samples):
    """Il polinomio di grado < len(samples) che passa per i punti dati."""
    x, d, out = [p[0] for p in samples], [p[1] for p in samples], []
    for k in range(1, len(x)):
        for i in range(len(x) - 1, k - 1, -1):
            d[i] = (d[i] - d[i - 1]) / (x[i] - x[i - k])
    for i in range(len(x) - 1, -1, -1):
        out = padd(pmul(out, [-x[i], Q(1)]), [d[i]])
    return out


def special(m):
    """I valori di a in cui gli autovalori distinti di m sono meno, o un
    autovalore multiplo ha più autovettori. Il numero degli autovalori
    distinti è il rango r della matrice di Hankel delle somme delle potenze,
    e vale r dove il suo minore principale di ordine r non è zero. Dove
    quello non si annulla, i polinomi z delle classi (classes()) variano con
    coefficienti polinomi in a, che si trovano interpolando, e la molteplicità
    geometrica cresce dove scende il rango di z(A)."""
    n = len(m)
    power = [[[Q(1)] if i == j else [] for j in range(n)] for i in range(n)]
    product = lambda x, y: [[reduce(padd, (pmul(x[i][k], y[k][j]) for k in range(n)), []) for j in range(n)] for i in range(n)]
    sums = []
    for _ in range(2 * n - 1):
        sums.append(reduce(padd, (power[i][i] for i in range(n)), []))
        power = product(power, m)
    minor = next(d for k in range(n, 0, -1) for d in [poly_det([[sums[i + j] for j in range(k)] for i in range(k)])] if d)
    out, samples, t = roots(minor), [], 0
    while len(samples) < 2 * n + 5:
        t = -t if t > 0 else 1 - t
        if value(minor, Q(t)) != 0:
            samples.append((Q(t), classes(m, Q(t))))
    for k in samples[0][1]:
        if k > 1:
            z = [interpolate([(x, c[k][0][i]) for x, c in samples]) for i in range(len(samples[0][1][k][0]))]
            value_at = [[[] for _ in range(n)] for _ in range(n)]
            for c in reversed(z):
                value_at = product(value_at, m)
                for i in range(n):
                    value_at[i][i] = padd(value_at[i][i], c)
            if any(p for row in value_at for p in row):
                out += roots(drop(value_at))
    return out


def classes(m, t):
    """{molteplicità algebrica: (polinomio delle radici, somma delle geometriche)}"""
    a = substitute(m, t)
    chi = charpoly(a)
    c, out, k = pgcd(chi, slope(chi)), {}, 1
    w = pdiv(chi, c)[0]
    while len(w) > 1:
        y = pgcd(w, c) if c else w
        z = pdiv(w, y)[0]
        if len(z) > 1:
            z = [c / z[-1] for c in z]
            out[k] = (z, len(a) - rank(at_matrix(z, a)))
        w, c, k = y, pdiv(c, y)[0], k + 1
    return out


def poly_tex(p, x='a'):
    out = ''
    for k in range(len(p) - 1, -1, -1):
        c = p[k]
        if c == 0:
            continue
        body = '' if k == 0 else x if k == 1 else f'{x}^{{{k}}}'
        mag = abs(c)
        num = str(mag) if mag.denominator == 1 else f'\\frac{{{mag.numerator}}}{{{mag.denominator}}}'
        out += ('-' if c < 0 else '+' if out else '') + (num if not body or mag != 1 else '') + body
    return out or '0'


def matrix_tex(m):
    return '\\begin{pmatrix} ' + ' \\\\ '.join(' & '.join(poly_tex(e) for e in r) for r in m) + ' \\end{pmatrix}'


def small(rng, span=3):
    return Q(rng.randint(-span, span))


def entry(rng, density=0.45, degree=1):
    if rng.random() > density:
        return trim([small(rng)])
    p = [small(rng, 2) for _ in range(degree + 1)]
    return trim(p)


def random_matrix(rng):
    n = rng.choice([2, 2, 2, 3, 3, 4])
    kind = rng.choice(['free', 'block', 'triangular', 'companion', 'symmetric'])
    if kind == 'free' or n == 2:
        d = rng.choice([1, 1, 2]) if n < 4 else 1
        m = [[entry(rng, 0.45 if n < 4 else 0.2, d) for _ in range(n)] for _ in range(n)]
    elif kind in ('block', 'triangular'):
        m = [[entry(rng) for _ in range(n)] for _ in range(n)]
        for i in range(n):
            for j in range(n):
                if (i < 2) != (j < 2) and (kind == 'block' or i >= 2):
                    m[i][j] = []
    elif kind == 'companion':
        m = [[trim([Q(int(i == j + 1))]) for j in range(n)] for i in range(n)]
        for i in range(n):
            m[i][n - 1] = entry(rng, 0.5)
    else:
        m = [[[] for _ in range(n)] for _ in range(n)]
        for i in range(n):
            for j in range(i, n):
                m[i][j] = m[j][i] = entry(rng, 0.35)
        i, j = rng.sample(range(n), 2)
        m[i][j] = padd(m[i][j], [small(rng, 1)])
    return m


# Lettore delle condizioni scritte.
NUMBER = re.compile(r'\\frac\{((?:[^{}]|\{[^{}]*\})*)\}\{(\d+)\}|\d+')


def constant(text):
    """Un numero p + q sqrt(s) scritto con \\frac e \\sqrt."""
    text = text.strip()
    whole = re.fullmatch(r'(-?)\\frac\{((?:[^{}]|\{[^{}]*\})*)\}\{(\d+)\}', text)
    if whole:
        v = constant(whole.group(2)) / Q(int(whole.group(3)))
        return -v if whole.group(1) else v
    total, s = [Q(0), Q(0)], 2
    text = text.replace(' ', '')
    if not re.fullmatch(r'(?:[+-]?(?:\d+|\\frac\{\d+\}\{\d+\})?(?:\\sqrt\{\d+\})?)+', text) or not text:
        raise ValueError(text)
    for sg, c, root in re.findall(r'([+-]?)(\d+|\\frac\{\d+\}\{\d+\})?(?:\\sqrt\{(\d+)\})?', text):
        if not c and not root:
            continue
        f = re.fullmatch(r'\\frac\{(\d+)\}\{(\d+)\}', c or '')
        v = Q(int(f.group(1)), int(f.group(2))) if f else Q(int(c)) if c else Q(1)
        if sg == '-':
            v = -v
        if root:
            s = int(root)
            total[1] += v
        else:
            total[0] += v
    return Surd(total[0], total[1], s) if total[1] else total[0]


def read_poly(text):
    """Un polinomio scritto in a, con coefficienti razionali."""
    s = text.replace(' ', '')
    if not s or not re.fullmatch(r'(?:[+-]?(?:\d+|\\frac\{\d+\}\{\d+\})?(?:a(?:\^\{\d+\})?)?)+', s):
        raise ValueError(s)
    p = []
    for sg, c, power, e in re.findall(r'([+-]?)(\d+|\\frac\{\d+\}\{\d+\})?(a(?:\^\{(\d+)\})?)?', s):
        if c or power:
            k = int(e) if e else 1 if power else 0
            p = padd(p, [Q(0)] * k + [(constant(c) if c else Q(1)) * (-1 if sg == '-' else 1)])
    return p


ROOT = re.compile(r'\\alpha_\{(\d+)\}=\\operatorname\{Root\}_\{\(([^,]*),([^)]*)\)\}\((.*)\)')


def read_names(text):
    """Separa \\substack{\\alpha_{1}=...}\\quad dal resto della risposta."""
    names = {}
    if text.startswith('\\substack{'):
        head, text = text[len('\\substack{'):].split('}\\quad', 1)
        for line in head.split('\\\\\\alpha'):
            line = line if line.startswith('\\alpha') else '\\alpha' + line
            j, low, high, body = ROOT.fullmatch(line).groups()
            names[f'\\alpha_{{{j}}}'] = Named(read_poly(body), constant(low), constant(high))
    return names, text.strip()


def read_condition(text, names={}):
    """Ritorna (funzione t -> vero/falso, estremi) di una condizione scritta."""
    text = text.strip()
    removed = re.fullmatch(r'\\mathbb\{R\}\\setminus\\\{(.*)\\\}', text)
    if removed:
        text = ' \\land '.join('a \\ne ' + x for x in split_top(removed.group(1), ','))
    listed = re.fullmatch(r'\\\{(.*)\\\}', text)
    if listed:
        text = ' \\lor '.join('a = ' + x for x in split_top(listed.group(1), ','))
    if text in ('\\mathbb{R}', '\\forall a \\in \\mathbb{R}'):
        return (lambda t: True), []
    if text == '\\varnothing':
        return (lambda t: False), []
    ends, parts = [], []
    joint = '\\land' if '\\land' in text else '\\lor'
    for piece in text.split(joint):
        zero = re.fullmatch(r'(.*a.*?) *(\\ne|=) *0', piece.strip())
        if zero and zero.group(1).strip() not in ('a', *names):
            # Un polinomio confrontato con zero, come li scrive il capitolo 33.
            p = read_poly(zero.group(1))
            ends += roots(p)
            parts.append((p, zero.group(2)))
            continue
        tokens = re.split(r'\s*(\\le|\\ge|\\ne|<|>|=)\s*(?=[^a-z]|a\b)', piece.strip())
        terms = [None if x == 'a' else names[x.strip()] if x.strip() in names else constant(x) for x in tokens[0::2]]
        ends += [x for x in terms if x is not None]
        parts.append((terms, tokens[1::2]))

    def holds(t):
        answers = []
        for terms, rel in parts:
            if isinstance(rel, str):
                answers.append((sign(value(terms, t)) == 0) == (rel == '='))
                continue
            ok = True
            for i, r in enumerate(rel):
                x, y = (t if terms[i] is None else terms[i]), (t if terms[i + 1] is None else terms[i + 1])
                d = compare(x, y)
                ok = ok and {'\\le': d <= 0, '\\ge': d >= 0, '\\ne': d != 0, '<': d < 0, '>': d > 0, '=': d == 0}[r]
            answers.append(ok)
        return all(answers) if joint == '\\land' else any(answers)
    return holds, ends


def compare(x, y):
    """Il segno di x - y, anche con radicali diversi (allora sono diversi)."""
    if isinstance(x, Named) and isinstance(y, Named):
        g, low, high = pgcd(x.p, y.p), max(x.low, y.low), min(x.high, y.high)
        if len(g) > 1 and low < high and real_roots_between(g, low, high):
            return 0
        return (float(x) > float(y)) - (float(x) < float(y))
    if isinstance(x, Named):
        return x.minus(y)
    if isinstance(y, Named):
        return -y.minus(x)
    if isinstance(x, Surd) and isinstance(y, Surd) and x.s != y.s:
        k = x.s * y.s
        r = isqrt(k)
        if r * r == k:       # sqrt(x.s) = (r / y.s) sqrt(y.s)
            x = Surd(x.p, x.q * Q(r, y.s), y.s)
        else:
            d = float(x) - float(y)
            return (d > 0) - (d < 0)
    return sign(x - y)


def points(ends, rng):
    out = [Q(k, 2) for k in range(-9, 10)] + [Q(rng.randint(-60, 60), rng.randint(1, 9)) for _ in range(6)]
    for e in ends:
        out.append(e)
        near = Q(round(float(e) * 1000), 1000)
        out += [near + Q(1, 97), near - Q(1, 97), near + Q(1, 2003), near - Q(1, 2003)]
    return out


def number(text, t):
    """Il valore numerico di un autovalore scritto, con a = t."""
    whole = re.fullmatch(r'(-?)\\frac\{((?:[^{}]|\{[^{}]*\})*)\}\{(\d+)\}', text)
    if whole:
        try:
            scale = Q(-1 if whole[1] else 1, int(whole[3]))
            return complex(float(value([x * scale for x in read_poly(whole[2])], t)))
        except ValueError:
            pass
    try:
        return complex(float(value(read_poly(text), t)))
    except ValueError:
        pass
    s = text.replace('\\left', '').replace('\\right', '').replace('\\,', '')
    for _ in range(8):
        s = re.sub(r'\\frac\{((?:[^{}]|\{[^{}]*\})*)\}\{((?:[^{}])*)\}', r'((\1)/(\2))', s)
        s = re.sub(r'\\sqrt\{((?:[^{}])*)\}', r'S(\1)', s)
        s = re.sub(r'\^\{(\d+)\}', r'**\1', s)
    s = re.sub(r'(\d|\)|[aiz])\s*(?=[aizS(])', r'\1*', s.replace(' ', ''))
    s = s.replace('S*(', 'S(')
    return complex(eval(s, {'__builtins__': {}}, {'a': float(t), 'i': 1j, 'S': lambda v: complex(v) ** 0.5, 'z': None}))


def eigen_coefficients(text, parameter):
    """Coefficienti esatti del polinomio scritto in a e lambda, poi arrotondati."""
    monomial = re.compile(r'([+-]?)(\d+|\\frac\{\d+\}\{\d+\})?'
                          r'(a(?:\^\{(\d+)\})?)?(z(?:\^\{(\d+)\})?)?')
    text = text.replace(' ', '')
    coefficients, offset = {}, 0
    while offset < len(text):
        match = monomial.match(text, offset)
        if not match or not (match[2] or match[3] or match[5]) or (offset and not match[1]):
            raise ValueError(text)
        a = int(match[4]) if match[4] else int(bool(match[3]))
        z = int(match[6]) if match[6] else int(bool(match[5]))
        c = constant(match[2]) if match[2] else Q(1)
        coefficients[z] = padd(coefficients.get(z, []), [Q(0)] * a + [-c if match[1] == '-' else c])
        offset = match.end()
    return [float(value(coefficients.get(k, []), parameter)) for k in range(max(coefficients) + 1)]


def split_top(text, separator):
    out, depth, last = [], 0, 0
    for k, c in enumerate(text):
        depth += c in '({'
        depth -= c in ')}'
        if c == separator and depth == 0:
            out.append(text[last:k])
            last = k + 1
    return out + [text[last:]]


def check_value(text, m, t, op, field):
    """None se il valore scritto va bene in t, altrimenti un motivo."""
    want = classes(m, t)
    every = [z for k, (p, geo) in want.items() for z in numeric_roots(p)]
    if any(abs(x - y) < 1e-2 * (1 + abs(x)) for i, x in enumerate(every) for y in every[:i]):
        return None          # due autovalori vicinissimi: il confronto numerico non li distingue
    listed = {}
    described = 0
    for piece in text.split(' \\cup '):
        if piece == '\\varnothing':
            continue
        inner = re.fullmatch(r'\\\{(.*)\\\}', piece.strip(), re.S).group(1)
        if '\\mid' in inner:
            head, cond = inner.split('\\mid')
            mult = re.search(r'\\lambda, (\d+)', head)
            eq = cond.split('\\land')[-1].replace('\\lambda', 'z').replace('= 0', '')
            coefficients = eigen_coefficients(eq, t)
            described += 1
            for k, (z, geo) in want.items():
                for root in numeric_roots(z):
                    if abs(value(coefficients, root)) < 1e-6 * (1 + abs(root)) ** 4 and (field == 'C' or abs(root.imag) < 1e-9):
                        listed[(round(root.real, 5), round(root.imag, 5))] = (root, int(mult.group(1)) if mult else None)
            continue
        for item in split_top(inner, ','):
            item = item.strip()
            mult = None
            if op != 'Spec':
                item, mult = re.fullmatch(r'\((.*), (\d+)\)', item).groups()
                mult = int(mult)
            z = number(item, t)
            key = (round(z.real, 5), round(z.imag, 5))
            if key in listed:
                return 'an eigenvalue is written twice'
            listed[key] = (z, mult)
    count = 0
    for k, (z, geo) in want.items():
        total = 0
        for root in numeric_roots(z):
            if field == 'R' and abs(root.imag) > 1e-9:
                continue
            count += 1
            near = [v for v in listed.values() if abs(v[0] - root) < 2e-4 * (1 + abs(root))]
            if len(near) != 1:
                return f'the eigenvalue {root} is missing or repeated'
            if op == 'AlgebraicMultiplicities' and near[0][1] != k:
                return f'the algebraic multiplicity of {root} is {k}'
            total += near[0][1] or 0
        if op == 'GeometricMultiplicities' and (field == 'C' or real_roots(z) == len(z) - 1) and total != geo:
            return f'the geometric multiplicities of the roots of {z} add up to {geo}'
    if count != len(listed):
        return f'{len(listed)} eigenvalues are written, {count} exist'
    return None


def numeric_roots(p):
    """Radici complesse di p senza radici multiple: Durand-Kerner, e quelle
    reali, contate con Sturm, si ripuliscono dalla parte immaginaria."""
    c = [complex(float(x)) for x in p]
    n = len(c) - 1
    size = 1 + max(abs(x) for x in c[:-1]) if n else 1
    z = [size * (0.4 + 0.9j) ** k for k in range(n)]
    for _ in range(400):
        for i in range(n):
            v, d = 0, c[-1]
            for x in reversed(c):
                v = v * z[i] + x
            for j in range(n):
                if j != i:
                    d *= z[i] - z[j]
            z[i] -= v / d
    z.sort(key=lambda w: abs(w.imag))
    reals = real_roots(p)
    return [complex(w.real, 0) if i < reals else w for i, w in enumerate(z)]


def run(engine, work, tex):
    path = work / 'in.tex'
    path.write_text('\\begin{enumerate}\n\\item $\\displaystyle ' + tex + '$\n\\end{enumerate}\n')
    try:
        out = subprocess.run([engine, str(path)], capture_output=True, text=True, timeout=120, cwd=work).stdout
    except subprocess.TimeoutExpired:
        return 'TIMEOUT'
    line = [x for x in out.split('\n') if x.strip().startswith('1. ')]
    return line[0].strip()[3:] if line else 'NO OUTPUT'


def mutate(text, rng):
    """Una condizione vicina ma, di solito, diversa."""
    choices = []
    for a, b in (('<', '\\le'), ('>', '\\ge'), ('\\le', '<'), ('\\ge', '>')):
        for hit in re.finditer(re.escape(a) + r'(?= )', text):
            choices.append(text[:hit.start()] + b + text[hit.end():])
    for hit in re.finditer(r'(?<![\d{^])\d+(?![\d}])', text):
        choices.append(text[:hit.start()] + str(int(hit.group()) + 1) + text[hit.end():])
    for joint in (' \\lor ', ' \\land '):
        if joint in text:
            pieces = text.split(joint)
            choices.append(joint.join(pieces[1:]))
    return rng.choice(choices) if choices else None


def main():
    engine, seed, count, work = Path(sys.argv[1]).resolve(), int(sys.argv[2]), int(sys.argv[3]), Path(sys.argv[4]).resolve()
    work.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)
    tally = {}

    def note(kind, what):
        tally.setdefault(kind, {}).setdefault(what, 0)
        tally[kind][what] += 1

    for index in range(count):
        m, field = random_matrix(rng), rng.choice('RRC')
        a = matrix_tex(m)
        if rng.random() < 0.6:
            op, atom = 'set', f'\\operatorname{{Diagonalizable}}_{{\\mathbb{{{field}}}}}({a})'
            truth = lambda t: diagonalizable(m, t, field)
            body, change = atom, special(m)
            if rng.random() < 0.15:
                other, inner, joint = random_matrix(rng), truth, rng.choice(['\\land', '\\lor', '\\implies', '\\iff'])
                more = rng.choice('RC')
                body = f'{atom} {joint} \\neg(\\operatorname{{Diagonalizable}}_{{\\mathbb{{{more}}}}}({matrix_tex(other)}))'
                rule = {'\\land': lambda x, y: x and y, '\\lor': lambda x, y: x or y,
                        '\\implies': lambda x, y: not x or y, '\\iff': lambda x, y: x == y}[joint]
                truth = lambda t, inner=inner: rule(inner(t), not diagonalizable(other, t, more))
                change = change + special(other)
            elif rng.random() < 0.2:
                g = trim([small(rng), small(rng), Q(rng.randint(0, 1))]) or [Q(1), Q(1)]
                body, inner = f'{atom} \\land {poly_tex(g)} > 0', truth
                truth = lambda t, inner=inner, g=g: sign(value(g, t)) > 0 and inner(t)
                change = change + roots(g)
            answer = run(engine, work, f'\\{{a \\in \\mathbb{{R}} \\mid {body}\\}}')
            if not answer.startswith('SOLVED'):
                note(op, answer.split(':')[0][:40])
                print(f'[{index}] undecided {body} => {answer[:200]}')
                continue
            text = answer.split(': ', 1)[1]
            try:
                names, plain = read_names(text)
                holds, ends = read_condition(plain, names)
            except (ValueError, AttributeError):
                other = '(1)x^' in text     # le radici scritte dal capitolo 143p
                note(op, 'solved, other notation' if other else 'SUSPECT')
                if not other:
                    print(f'[{index}] SUSPECT unreadable {body} => {text}')
                continue
            wrong = [t for t in points(ends + change, rng) if holds(t) != truth(t)]
            note(op, 'BUG' if wrong else 'solved')
            if wrong:
                print(f'[{index}] BUG {body} => {text} at {float(wrong[0])}')
                continue
            if text in ('\\mathbb{R}', '\\varnothing') or names or 'setminus' in text:
                continue
            back = run(engine, work, f'\\forall a \\in \\mathbb{{R}}\\ ({body.replace(atom, atom)} \\iff ({text}))' if '\\land' not in body
                       else f'\\forall a \\in \\mathbb{{R}}\\ (({body}) \\iff ({text}))')
            note('claim true', back.split(' ')[0].split(':')[0])
            if not back.startswith('PROVED'):
                print(f'[{index}] {"BUG" if back.startswith("FALSE") else "undecided"} true claim {body} iff {text} => {back[:200]}')
            bad = mutate(text, rng)
            if not bad:
                continue
            try:
                other, more = read_condition(bad)
            except (ValueError, AttributeError):
                continue
            if all(other(t) == holds(t) for t in points(ends + more, rng)):
                continue
            back = run(engine, work, f'\\forall a \\in \\mathbb{{R}}\\ (({body}) \\iff ({bad}))')
            note('claim false', back.split(' ')[0].split(':')[0])
            if not back.startswith('FALSE'):
                print(f'[{index}] {"BUG" if back.startswith("PROVED") else "undecided"} false claim {body} iff {bad} => {back[:200]}')
        else:
            op = rng.choice(['Spec', 'AlgebraicMultiplicities', 'GeometricMultiplicities'])
            request = f'\\forall a \\in \\mathbb{{R}}\\ (\\operatorname{{{op}}}_{{\\mathbb{{{field}}}}}({a}))'
            answer = run(engine, work, request)
            if not answer.startswith('SOLVED'):
                note(op, answer.split(':')[0][:40])
                print(f'[{index}] undecided {request} => {answer[:200]}')
                continue
            text = answer.split(': ', 1)[1]
            try:
                names, text = read_names(text)
            except (ValueError, AttributeError):
                note(op, 'solved, other notation')
                continue
            shown = re.fullmatch(r'\\left\(a \\mapsto (.*)\\right\)', text, re.S)
            if not shown:
                note(op, 'solved, other notation')
                continue
            shown = shown.group(1)
            rows = [(shown, '\\mathbb{R}')]
            if shown.startswith('\\begin{cases}'):
                rows = [r.rsplit(' & ', 1) for r in shown[len('\\begin{cases}'):-len('\\end{cases}')].split(' \\\\ ')]
            try:
                read = [(v, *read_condition(c, names)) for v, c in rows]
            except (ValueError, AttributeError):
                note(op, 'SUSPECT')
                print(f'[{index}] SUSPECT unreadable {request} => {text}')
                continue
            problem = None
            unreadable = False
            for t in points([e for r in read for e in r[2]] + special(m), rng):
                here = [v for v, holds, _ in read if holds(t)]
                if len(here) != 1:
                    problem = f'{len(here)} rows hold at {float(t)}'
                else:
                    try:
                        reason = check_value(here[0], m, t, op, field)
                    except (ValueError, AttributeError) as error:
                        note(op, 'SUSPECT')
                        print(f'[{index}] SUSPECT unreadable {request} at {float(t)}: {error}')
                        unreadable = True
                        break
                    problem = reason and f'{reason} at {float(t)}'
                if problem:
                    break
            if unreadable:
                continue
            note(op, 'BUG' if problem else 'solved')
            if problem:
                print(f'[{index}] BUG {request} => {text}: {problem}')
    for kind in sorted(tally):
        print(kind, ', '.join(f'{k}: {v}' for k, v in sorted(tally[kind].items())))


if __name__ == '__main__':
    main()
