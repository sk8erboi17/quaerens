"""Equazioni con le matrici (capitoli 309-311): richieste ed enunciati casuali.

Uso: python3 -I fuzz_mequations.py MOTORE CHECKER SEME NUMERO CARTELLA [FAMIGLIE]

FAMIGLIE è un elenco separato da virgole fra: linear, letters, square, entries,
complex, operator, projection, forms, cells, ranks, equivalences. Senza elenco
si usano tutte.

L'oracolo non chiama il motore. Ogni problema nasce con la sua condizione
scritta due volte: in LaTeX per il motore, e come funzione Python che riceve i
valori delle voci. La risposta scritta si rilegge con un lettore proprio e si
confronta con la condizione in due versi:
  - ogni elemento scritto, con lettere libere a caso, soddisfa la condizione;
  - ogni soluzione trovata da sé sta nella risposta: i punti interi di una
    finestra, le soluzioni piantate, per le equazioni lineari la dimensione
    dello spazio (dal rango di una mappa valutata sulla base), per X^2 = A non
    scalare le quattro matrici (A + s I)/t con s^2 = \\det A, t^2 = tr A + 2 s.
Per le richieste con quantificatori (projection) la risposta è una condizione
sui parametri, confrontata punto per punto con il rango dei sistemi.
Per le forme quadratiche con segno (forms, e gli enunciati cells) la verità a
un valore del parametro viene dai quadrati completati uno alla volta, in
aritmetica esatta in Q(\\sqrt{d}); i valori provati sono una griglia e le
radici dei minori di ordine due.
Per il rango al variare di un parametro complesso (ranks) la tabella scritta
si valuta sulle radici dei minori e su una griglia, dove il rango viene
dall'eliminazione.
Per le equivalenze fra condizioni con \\exists e \\forall (equivalences) ogni
lato cambia valore solo in pochi punti noti: si provano quelli e uno generico.
Un disaccordo è un BUG. Poi si falsifica il certificato: si cambia un numero
della risposta, si toglie una famiglia o una riga, si mette la sorgente del
problema di prima; se l'oracolo dice che il nuovo testo è sbagliato, CHECKER
deve rifiutarlo. Quattro alterazioni si rifiutano sempre, senza chiedere
all'oracolo: un \\ne della risposta che diventa >, quando la regola è quella
degli alberi; un divisore che può annullarsi nascosto nella sorgente, 1/(1/v)
al posto di v; una lettera che prende il nome T accanto a una trasposta ^{T};
un numero n scritto 1 n. Infine si altera un numero qualsiasi delle prove: lì
CHECKER può anche accettare (la prova può reggere lo stesso), ma non cadere.
Un CHECKER compilato con -fsanitize=address,undefined è un BUG anche quando
risponde, se scrive una segnalazione.
"""

import cmath
import itertools
import random
import re
import sys
from decimal import Decimal, getcontext
from fractions import Fraction
from math import isqrt
from pathlib import Path
from subprocess import TimeoutExpired, run

EPS = 1e-7


# --- numeri e matrici: scalari Fraction o complex, matrici come liste di righe

def is_matrix(v):
    return isinstance(v, list)


def root(v):
    """Radice quadrata, esatta se v è il quadrato di un razionale."""
    if isinstance(v, Fraction) and v >= 0:
        n, d = isqrt(v.numerator), isqrt(v.denominator)
        if n * n == v.numerator and d * d == v.denominator:
            return Fraction(n, d)
        if Surd.exact:
            return Surd.root(v)
    return cmath.sqrt(complex(v))


class Surd:
    """a + b \\sqrt{d}, con a e b razionali e d > 1 intero senza quadrati. Due
    numeri con radicandi diversi si confrontano con 60 cifre: non possono
    essere uguali se hanno entrambi b != 0. exact dice a root() di usarli."""
    exact = False

    def __init__(self, a, b, d):
        self.a, self.b, self.d = Fraction(a), Fraction(b), d if b else 1

    @staticmethod
    def root(v):
        """\\sqrt{v} per v razionale positivo."""
        n, out = v.numerator * v.denominator, 1
        for k in range(2, 2000):
            while n % (k * k) == 0:
                n, out = n // (k * k), out * k
        r = isqrt(n)
        return Fraction(out * r, v.denominator) if r * r == n else Surd(0, Fraction(out, v.denominator), n)

    @staticmethod
    def of(x):
        return x if isinstance(x, Surd) else Surd(x, 0, 1)

    def pair(self, x):
        x = Surd.of(x)
        assert not (self.b and x.b) or self.d == x.d, 'two radicals in one number'
        return x, self.d if self.b else x.d

    def __add__(self, x):
        x, d = self.pair(x)
        return Surd(self.a + x.a, self.b + x.b, d)

    def __mul__(self, x):
        x, d = self.pair(x)
        return Surd(self.a * x.a + self.b * x.b * d, self.a * x.b + self.b * x.a, d)

    def __neg__(self):
        return Surd(-self.a, -self.b, self.d)

    def __sub__(self, x):
        return self + -x

    def __truediv__(self, x):
        x = Surd.of(x)
        size = x.a * x.a - x.b * x.b * x.d
        return self * Surd(x.a / size, -x.b / size, x.d)

    def __rtruediv__(self, x):
        return Surd.of(x) / self

    def __rsub__(self, x):
        return Surd.of(x) - self

    __radd__, __rmul__ = __add__, __mul__

    def sign(self):
        big = (self.a > 0) - (self.a < 0), (self.b > 0) - (self.b < 0)
        if big[0] * big[1] >= 0:
            return big[0] or big[1]
        return big[0] if self.a ** 2 > self.b ** 2 * self.d else big[1]

    def digits(self):
        getcontext().prec = 60
        return Decimal(self.a.numerator) / self.a.denominator + Decimal(self.b.numerator) / self.b.denominator * Decimal(self.d).sqrt()

    def __lt__(self, x):
        x = Surd.of(x)
        return self.digits() < x.digits() if self.b and x.b and self.d != x.d else (self - x).sign() < 0

    def __eq__(self, x):
        x = Surd.of(x)
        return (self.a, self.b, self.d) == (x.a, x.b, x.d)

    __hash__ = None

    def __gt__(self, x):
        return Surd.of(x) < self

    def __complex__(self):
        return complex(float(self.digits()))

    def __repr__(self):
        return f'({self.a} + {self.b} sqrt {self.d})'


def same(a, b):
    if is_matrix(a) != is_matrix(b):
        a, b = (a, scalar_like(b, a)) if is_matrix(a) else (scalar_like(a, b), b)
    if is_matrix(a):
        return len(a) == len(b) and all(len(r) == len(s) and all(same(x, y) for x, y in zip(r, s)) for r, s in zip(a, b))
    if isinstance(a, (Fraction, Surd)) and isinstance(b, (Fraction, Surd)):
        return Surd.of(a) == b
    return abs(complex(a) - complex(b)) <= EPS * (1 + abs(complex(a)) + abs(complex(b)))


def scalar_like(c, m):
    """0 e c I accanto a una matrice."""
    return [[c if i == j else Fraction(0) for j in range(len(m[0]))] for i in range(len(m))]


def add(a, b):
    if is_matrix(a) != is_matrix(b):
        a, b = (a, scalar_like(b, a)) if is_matrix(a) else (scalar_like(a, b), b)
    return [[x + y for x, y in zip(r, s)] for r, s in zip(a, b)] if is_matrix(a) else a + b


def mul(a, b):
    if is_matrix(a) and is_matrix(b):
        assert len(a[0]) == len(b)
        return [[sum((a[i][k] * b[k][j] for k in range(len(b))), Fraction(0)) for j in range(len(b[0]))] for i in range(len(a))]
    if is_matrix(a):
        a, b = b, a
    return [[a * x for x in r] for r in b] if is_matrix(b) else a * b


def neg(a):
    return mul(Fraction(-1), a)


def transpose(a):
    return [list(c) for c in zip(*a)]


def det(m):
    if len(m) == 1:
        return m[0][0]
    return sum(((-1) ** j * m[0][j] * det([r[:j] + r[j + 1:] for r in m[1:]]) for j in range(len(m))), Fraction(0))


def trace(m):
    return sum((m[i][i] for i in range(len(m))), Fraction(0))


def rank(rows):
    """Rango con i Fraction; con i complex una soglia."""
    rows, r = [list(x) for x in rows], 0
    for c in range(len(rows[0]) if rows else 0):
        p = max(range(r, len(rows)), key=lambda i: abs(complex(rows[i][c])), default=None)
        if p is None or abs(complex(rows[p][c])) < EPS:
            continue
        rows[r], rows[p] = rows[p], rows[r]
        for i in range(len(rows)):
            if i != r and rows[i][c] != 0:
                q = rows[i][c] / rows[r][c]
                rows[i] = [x - q * y for x, y in zip(rows[i], rows[r])]
        r += 1
    return r


# --- il lettore della risposta

class Reader:
    """Legge le espressioni scritte dal motore. env dà i valori delle lettere."""

    def __init__(self, text, env):
        self.t = re.findall(r'\\[A-Za-z]+|\\.|[0-9]+|[A-Za-z]|\S', text.replace('\\displaystyle', ''))
        self.i, self.env = 0, env

    def peek(self, k=0):
        return self.t[self.i + k] if self.i + k < len(self.t) else ''

    def take(self, w):
        if self.peek() == w:
            self.i += 1
            return True
        return False

    def need(self, w):
        assert self.take(w), f'expected {w} at {self.t[self.i:self.i+6]}'

    def phrase(self, text):
        for w in re.findall(r'\\[A-Za-z]+|\\.|[0-9]+|[A-Za-z]|\S', text):
            self.need(w)

    def starts(self, text):
        w = re.findall(r'\\[A-Za-z]+|\\.|[0-9]+|[A-Za-z]|\S', text)
        return self.t[self.i:self.i + len(w)] == w

    def name(self):
        w = self.peek()
        self.i += 1
        if self.take('_'):
            if self.take('{'):
                while not self.take('}'):
                    w += self.peek() if '_' in w else '_' + self.peek()
                    self.i += 1
            else:
                w += '_' + self.peek()
                self.i += 1
        return w

    def primary(self):
        w = self.peek()
        if w.isdigit():
            self.i += 1
            return Fraction(int(w))
        if w == '\\frac':
            self.i += 1
            self.need('{'); n = self.expression(); self.need('}')
            self.need('{'); d = self.expression(); self.need('}')
            return n / d
        if w == '\\sqrt':
            self.i += 1
            self.need('{'); v = self.expression(); self.need('}')
            return root(v)
        if w == '\\begin':
            self.phrase(r'\begin{pmatrix}')
            rows = [[]]
            while True:
                rows[-1].append(self.expression())
                if self.take('&'):
                    continue
                if self.take('\\\\'):
                    rows.append([])
                    continue
                self.phrase(r'\end{pmatrix}')
                return rows
        if w in '([{':
            self.i += 1
            v = [self.expression()]
            while self.take(','):
                v.append(self.expression())
            assert self.take(')') or self.take('}') or self.take(']')
            return v[0] if len(v) == 1 else [[x] for x in v]
        name = self.name()
        if name in self.env:
            return self.env[name]
        if name == 'i':
            return 1j
        if name == 'I':
            return Fraction(1)
        raise AssertionError(f'unknown {name}')

    def factor(self):
        v = self.primary()
        while self.take('^'):
            if self.take('{'):
                e = self.expression()
                self.need('}')
            else:
                e = self.primary()
            p = Fraction(1)
            for _ in range(int(e)):
                p = mul(p, v)
            v = p
        return v

    def term(self):
        v = self.factor()
        while self.peek() and (self.peek()[0].isalnum() or self.peek() in ('(', '\\frac', '\\sqrt', '\\begin', '\\cdot') or
                               (self.peek()[0] == '\\' and self.peek() in self.env) or
                               re.fullmatch(r'\\(alpha|beta|gamma|delta|lambda|mu)', self.peek())):
            self.take('\\cdot')
            v = mul(v, self.factor())
        return v

    def expression(self):
        sign = self.take('-')
        v = self.term()
        if sign:
            v = neg(v)
        while self.peek() in ('+', '-'):
            minus = self.peek() == '-'
            self.i += 1
            w = self.term()
            v = add(v, neg(w) if minus else w)
        return v

    def relation(self):
        a = self.expression()
        good = True
        while self.peek() in ('=', '\\ne', '\\neq', '\\in', '<', '>', '\\le', '\\ge'):
            op = self.peek()
            self.i += 1
            if op == '\\in':
                self.phrase(r'\mathbb{'); self.i += 1; self.need('}')
                continue
            b = self.expression()
            if op == '=':
                good = good and same(a, b)
            elif op in ('\\ne', '\\neq'):
                good = good and not same(a, b)
            else:
                x, y = Surd.of(a), Surd.of(b)
                good = good and {'<': x < y, '>': y < x, '\\le': not y < x, '\\ge': not x < y}[op]
            a = b
        return good

    def conjunction(self):
        good = self.relation()
        while self.take('\\land'):
            good = self.relation() and good
        return good

    def unit(self):
        """Una formula fra parentesi, o una relazione."""
        start = self.i
        if self.take('('):
            try:
                good = self.formula()
                if self.take(')'):
                    return good
            except AssertionError:
                pass
            self.i = start
        return self.relation()

    def formula(self):
        """Congiunzioni e disgiunzioni, con \\land più stretto."""
        result = False
        while True:
            good = self.unit()
            while self.take('\\land'):
                good = self.unit() and good
            result = result or good
            if not self.take('\\lor'):
                return result


class Answer:
    """La risposta: righe (testo della condizione, famiglie); una famiglia è
    (testo dell'elemento, lettere, testo delle condizioni)."""

    def __init__(self, text, params):
        self.params, self.rows = params, []
        text = text.strip()
        if text.startswith(r'\begin{cases}'):
            body = text[len(r'\begin{cases}'):-len(r'\end{cases}')]
            for line in self.split(body, '\\\\'):
                part = self.split(line, '&')
                assert len(part) == 2, line
                self.rows.append((part[1].strip(), self.read_set(part[0])))
        else:
            self.rows.append(('', self.read_set(text)))

    @staticmethod
    def split(text, mark):
        """Divide ai marcatori fuori da ogni parentesi e ambiente."""
        out, depth, start, i = [], 0, 0, 0
        while i < len(text):
            if text.startswith(r'\begin', i) or text.startswith(r'\{', i):
                depth += 1; i += 2
            elif text.startswith(r'\end', i) or text.startswith(r'\}', i):
                depth -= 1; i += 2
            elif text[i] in '({':
                depth += 1; i += 1
            elif text[i] in ')}':
                depth -= 1; i += 1
            elif not depth and text.startswith(mark, i) and not (text + ' ')[i + len(mark)].isalpha() * (mark[-1].isalpha()):
                out.append(text[start:i]); i += len(mark); start = i
            else:
                i += 2 if text[i] == '\\' else 1
        return out + [text[start:]]

    def read_set(self, text):
        families = []
        for part in self.split(text, r'\cup'):
            part = part.strip()
            if part == r'\emptyset':
                continue
            # P + \operatorname{span}_{K}\{A, B\}, la scrittura di altri capitoli.
            at = part.find(r'\operatorname{span}')
            if at >= 0:
                vectors = [v.strip() for v in self.split(part[part.index(r'\{', at) + 2:-2], ',')]
                names = [f't_{k}' for k in range(len(vectors))]
                families.append((part[:at] + ' + '.join(f'{n} {v}' for n, v in zip(names, vectors)), names, ''))
                continue
            assert part.startswith(r'\{') and part.endswith(r'\}'), part
            body = part[2:-2]
            pieces = self.split(body, r'\mid')
            if len(pieces) == 1:
                families += [(e.strip(), [], '') for e in self.split(body, ',')]
                continue
            atoms = self.split(pieces[1], r'\land')
            names = [Reader(x, {}).name() for x in atoms[0].split(r'\in')[0].split(',')]
            families.append((pieces[0].strip(), names, r'\land'.join(atoms[1:]).strip()))
        return families

    def row(self, values):
        """Le famiglie della sola riga che vale per questi parametri."""
        env = dict(zip(self.params, values))
        found = [f for c, f in self.rows if not c or Reader(c, env).conjunction()]
        assert len(found) == 1, f'{len(found)} rows hold at {values}'
        return found[0]

    @staticmethod
    def element(family, env, letters):
        text, names, condition = family
        env = {**env, **dict(zip(names, letters))}
        if condition and not Reader(condition, env).conjunction():
            return None
        reader = Reader(text, env)
        value = reader.expression()
        assert not reader.peek(), text
        return [x for r in value for x in r] if is_matrix(value) else [value]

    def member(self, point, values, rng):
        """Vero se il punto sta nella risposta."""
        env = dict(zip(self.params, values))
        for family in self.row(values):
            names = family[1]
            if not names:
                letters = []
            else:
                letters = self.parameters_of(family, env, point, rng)
                if letters is None:
                    continue
            try:
                e = self.element(family, env, letters)
            except ZeroDivisionError:
                continue
            if e is not None and all(same(x, y) for x, y in zip(e, point)):
                return True
        return False

    def parameters_of(self, family, env, point, rng):
        """I valori delle lettere in un punto: una lettera scritta da sola in
        una voce si legge lì, altrimenti la famiglia deve essere affine."""
        names = family[1]
        free = (family[0], names, '')
        samples = []
        while len(samples) < 2:
            t = [Fraction(rng.randint(5, 400), rng.randint(1, 7)) for _ in names]
            try:
                samples.append((t, self.element(free, env, t)))
            except ZeroDivisionError:
                pass
        place = [next((c for c in range(len(point)) if all(same(e[c], t[k]) for t, e in samples)), None) for k in range(len(names))]
        if None not in place:
            return [point[c] for c in place]
        origin = self.element(free, env, [Fraction(0)] * len(names))
        columns = []
        for k in range(len(names)):
            e = self.element(free, env, [Fraction(int(j == k)) for j in range(len(names))])
            columns.append([x - y for x, y in zip(e, origin)])
        target = [x - y for x, y in zip(point, origin)]
        rows = [[c[i] for c in columns] + [target[i]] for i in range(len(target))]
        pivots, r = [], 0
        for c in range(len(names)):
            p = next((i for i in range(r, len(rows)) if abs(complex(rows[i][c])) > EPS), None)
            if p is None:
                return None
            rows[r], rows[p] = rows[p], rows[r]
            rows[r] = [x / rows[r][c] for x in rows[r]]
            for i in range(len(rows)):
                if i != r:
                    rows[i] = [x - rows[i][c] * y for x, y in zip(rows[i], rows[r])]
            pivots.append(r); r += 1
        return [rows[k][-1] for k in pivots]


# --- i problemi

def latex_number(v):
    v = Fraction(v)
    return str(v.numerator) if v.denominator == 1 else ('-' if v < 0 else '') + r'\frac{%d}{%d}' % (abs(v.numerator), v.denominator)


def latex_matrix(m):
    return r'\begin{pmatrix} ' + r' \\ '.join(' & '.join(x if isinstance(x, str) else latex_number(x) for x in r) for r in m) + r' \end{pmatrix}'


class Problem:
    """source: il LaTeX. gap(valori dei parametri, voci) dà le matrici che
    devono annullarsi, size il numero di voci, window i loro valori interi da
    provare, linear vero se gap è affine nelle voci, known soluzioni piantate
    per ogni valore dei parametri, points i valori dei parametri da provare."""

    def __init__(self, source, size, gap, window=2, linear=False, known=None, params=(), points=((),)):
        self.source, self.size, self.gap, self.window = source, size, gap, window
        self.linear, self.known, self.params, self.points = linear, known, params, points

    def holds(self, p, v):
        return all(zero(m) for m in self.gap(p, v))


class Claim:
    """Un enunciato: truth vero o falso, o None se l'oracolo non lo sa."""

    def __init__(self, source, truth, check=None):
        self.source, self.truth, self.check = source, truth, check


class Shadow:
    """Una richiesta con quantificatori: truth(valori) dice se i valori delle
    lettere names stanno nell'insieme, points sono i valori da provare."""

    def __init__(self, source, names, truth, points):
        self.source, self.names, self.truth, self.points = source, names, truth, points


class Table:
    """Il valore di una funzione del parametro a: truth(a) è quello giusto."""

    def __init__(self, source, truth, points):
        self.source, self.truth, self.points = source, truth, points

    def wrong(self, text):
        body = text[len(r'\begin{cases}'):-len(r'\end{cases}')] if text.startswith(r'\begin{cases}') else ''
        rows = [Answer.split(r, '&') for r in Answer.split(body, '\\\\')] if body else [[text, '']]
        for p in self.points:
            held = [r for r in rows if not r[1] or Reader(r[1], {'a': p}).formula()]
            if not held:
                return f'no row holds at {p}'
            for r in held:
                if not same(Reader(r[0], {'a': p}).expression(), self.truth(p)):
                    return f'the value at {p} is not {r[0]}'
        return None


def small(rng, bound=3):
    return Fraction(rng.randint(-bound, bound))


def matrix(rng, rows, cols, bound=3, singular=False):
    if singular and rows > 1:
        left, right = matrix(rng, rows, 1, 2), matrix(rng, 1, cols, 2)
        return mul(left, right)
    return [[small(rng, bound) for _ in range(cols)] for _ in range(rows)]


def shape(v, rows, cols):
    return [list(v[i * cols:(i + 1) * cols]) for i in range(rows)]


def zero(m):
    return all(same(x, Fraction(0)) for r in m for x in r)


def diff(a, b):
    return add(a, neg(b))


def linear_equation(rng, m, n):
    """Un'equazione lineare in X m x n: (latex, funzione di X, X piantata o None)."""
    planted = matrix(rng, m, n, 2)
    kind = rng.choice(['AX', 'XA', 'AXB', 'SYL'] + (['COM', 'ACOM', 'LYA'] if m == n else []))
    bad = rng.random() < 0.3
    singular = rng.random() < 0.5
    if kind == 'AX':
        a = matrix(rng, rng.choice([m, m, 1, 2]), m, 3, singular)
        left, text = (lambda x: mul(a, x)), latex_matrix(a) + ' X'
    elif kind == 'XA':
        a = matrix(rng, n, rng.choice([n, n, 1, 2]), 3, singular)
        left, text = (lambda x: mul(x, a)), 'X ' + latex_matrix(a)
    elif kind == 'AXB':
        a, b = matrix(rng, m, m, 2, singular), matrix(rng, n, n, 2, rng.random() < 0.3)
        left, text = (lambda x: mul(mul(a, x), b)), latex_matrix(a) + ' X ' + latex_matrix(b)
    elif kind == 'SYL':
        a, b, s = matrix(rng, m, m, 2), matrix(rng, n, n, 2), rng.choice([1, -1])
        left = lambda x: add(mul(a, x), mul(Fraction(s), mul(x, b)))
        text = latex_matrix(a) + ' X ' + ('+' if s > 0 else '-') + ' X ' + latex_matrix(b)
    elif kind == 'LYA':
        a = matrix(rng, m, m, 2)
        left = lambda x: add(mul(a, x), mul(x, transpose(a)))
        text = latex_matrix(a) + ' X + X ' + latex_matrix(a) + '^{T}'
    else:
        a = matrix(rng, m, m, 3)
        s = Fraction(1 if kind == 'COM' else -1)
        return latex_matrix(a) + ' X = ' + ('' if s > 0 else '-') + 'X ' + latex_matrix(a), (lambda x: diff(mul(a, x), mul(s, mul(x, a)))), None
    value = left(planted)
    if bad:
        value = add(value, matrix(rng, len(value), len(value[0]), 1))
    right = '0' if zero(value) else latex_matrix(value)
    return text + ' = ' + right, (lambda x: diff(left(x), value)), None if bad else planted


def linear(rng):
    m, n = rng.choice([(2, 2), (2, 2), (2, 2), (2, 3), (3, 2), (2, 1), (3, 1), (1, 2), (3, 3)])
    text, gap, planted = linear_equation(rng, m, n)
    gaps = [gap]
    if rng.random() < 0.15 and m * n <= 4:
        more, gap2, _ = linear_equation(rng, m, n)
        text, planted = text + r' \land ' + more, None
        gaps.append(gap2)
    both = lambda p, v: [g(shape(v, m, n)) for g in gaps]
    space = r'\mathbb{R}^{%d}' % m if n == 1 and rng.random() < 0.5 else r'\mathbb{%s}^{%d \times %d}' % (rng.choice('RRQ'), m, n)
    flat = [x for r in planted for x in r] if planted else None
    style = rng.random()
    if style < 0.7:
        return Problem(r'\{X \in %s \mid %s\}' % (space, text), m * n, both, 2 if m * n <= 4 else 1, True, lambda p: [flat] if flat else [])
    # Enunciati: c'è una soluzione? la soluzione omogenea è sola?
    rows, constant = affine(both, (), m * n)
    consistent = rank(rows) == rank([r + [c] for r, c in zip(rows, constant)])
    if style < 0.85:
        return Claim(r'\exists X \in %s\ (%s)' % (space, text), consistent)
    a = matrix(rng, rng.choice([m, m, m + 1]), m, 3, rng.random() < 0.5)
    return Claim(r'\forall X \in %s\ (%s X = 0 \implies X = 0)' % (space, latex_matrix(a)), rank(a) == m)


def affine(gap, p, size):
    """La matrice e il termine noto di una mappa affine, dai valori sulla base."""
    flat = lambda v: [x for m in gap(p, v) for r in m for x in r]
    base = flat([Fraction(0)] * size)
    columns = [[x - y for x, y in zip(flat([Fraction(int(j == k)) for j in range(size)]), base)] for k in range(size)]
    return [list(r) for r in zip(*columns)], [-b for b in base]


def square_roots(a):
    """Tutte le X 2 x 2 complesse con X^2 = a, per a non scalare."""
    out = []
    for s0 in (root(det(a)), neg(root(det(a)))):
        t2 = trace(a) + 2 * s0
        if abs(complex(t2)) < EPS:
            continue
        t = root(t2) if isinstance(t2, Fraction) else cmath.sqrt(t2)
        for t in (t, -t):
            x = [(v + (s0 if i in (0, 3) else 0)) / t for i, v in enumerate([y for r in a for y in r])]
            if not any(all(same(p, q) for p, q in zip(x, y)) for y in out):
                out.append(x)
    return out


def square(rng):
    """X^2 = A, X^2 = p X + q I, e le stesse con le lettere."""
    field = rng.choice('RRRC')
    kind = rng.random()
    names = rng.choice([None, ('a', 'b', 'c', 'd'), ('x', 'y', 'z', 'w')])
    unknown = latex_matrix([names[:2], names[2:]]) if names else 'X'
    power = unknown + '^{2}'
    if kind < 0.6:
        a = mul(*(2 * [matrix(rng, 2, 2, 3)])) if rng.random() < 0.5 else matrix(rng, 2, 2, 4)
        if rng.random() < 0.2:
            a = scalar_like(small(rng, 4), a)
        text = power + ' = ' + latex_matrix(a)
        gap = lambda p, v: [diff(mul(shape(v, 2, 2), shape(v, 2, 2)), a)]
        scalar = a[0][1] == a[1][0] == 0 and a[0][0] == a[1][1]
        found = [] if scalar else square_roots(a)
        if field == 'R':
            found = [x for x in found if all(abs(complex(v).imag) < EPS for v in x)]
        known, count = (lambda p: found), None if scalar else len(found)
    else:
        p1, q = small(rng, 3), small(rng, 4)
        text = power + ' = ' + (latex_number(p1) + ' ' + unknown if p1 else '') + (' + ' if p1 and q >= 0 else ' ') + latex_number(q) + ' I'
        gap = lambda p, v: [diff(mul(shape(v, 2, 2), shape(v, 2, 2)), add(mul(p1, shape(v, 2, 2)), scalar_like(q, [[0, 0], [0, 0]])))]
        known, count = None, None
    if rng.random() < 0.3:
        letters = names or ('a', 'b', 'c', 'd')
        body = text if names else text.replace('X', latex_matrix([letters[:2], letters[2:]]))
        truth = None if count is None else count > 0
        if truth is None and any(zero(gap((), v)[0]) for v in itertools.product(map(Fraction, range(-3, 4)), repeat=4)):
            truth = True
        prefix, flip = rng.choice([(r'\exists ', False), (r'\lnot \exists ', True)])
        return Claim(prefix + ','.join(letters) + r' \in \mathbb{%s}\ (%s)' % (field, body), truth if truth is None else truth != flip)
    space = (r'(%s) \in \mathbb{%s}^{4}' % (','.join(names), field)) if names else r'X \in \mathbb{%s}^{2\times 2}' % field
    return Problem(r'\{%s \mid %s\}' % (space, text), 4, gap, 3, False, known)


def letters(rng):
    """Sistemi lineari scritti con le matrici di lettere, anche con parametri."""
    a = [[latex_number(small(rng)) for _ in range(2)] for _ in range(2)]
    params = []
    for name in rng.sample(['a', 'b', 'k'], rng.choice([0, 1, 1, 2])):
        a[rng.randrange(2)][rng.randrange(2)] = name
    flat = [x for r in a for x in r]
    params = [n for n in ('a', 'b', 'k') if n in flat]
    b = matrix(rng, 2, rng.choice([1, 2]), 2)
    cols = len(b[0])
    unknowns = ('x', 'y', 'z', 'w')[:2 * cols]
    at = lambda p: [[dict(zip(params, p))[x] if x in params else Fraction(x) for x in r] for r in a]
    gap = lambda p, v: [diff(mul(at(p), shape(v, 2, cols)), b)]
    table = latex_matrix(shape(unknowns, 2, cols))
    prefix = r'\forall %s \in \mathbb{R}\ ' % ','.join(params) if params else ''
    source = prefix + r'\{(%s) \in \mathbb{R}^{%d} \mid %s %s = %s\}' % (','.join(unknowns), 2 * cols, latex_matrix(a), table, latex_matrix(b))
    grid = [Fraction(n, d) for n, d in ((0, 1), (1, 1), (-1, 1), (2, 1), (-2, 1), (3, 1), (1, 2), (-3, 2), (4, 1), (6, 1), (-4, 1), (-6, 1), (9, 1))]
    points = list(itertools.product(grid, repeat=len(params)))
    # I valori eccezionali: \\det = 0 in una lettera sola.
    for p in list(points)[:60]:
        for k in range(len(params)):
            f = [det(at(p[:k] + (t,) + p[k + 1:])) for t in (Fraction(0), Fraction(1))]
            if f[1] != f[0]:
                points.append(p[:k] + (-f[0] / (f[1] - f[0]),) + p[k + 1:])
    rng.shuffle(points)
    return Problem(source, 2 * cols, gap, 1, True, None, params, points[:60])


def entries(rng):
    """Implicazioni sulle voci: l'oracolo cerca un controesempio intero."""
    names = ['a', 'b', 'c', 'd']
    m = latex_matrix([names[:2], names[2:]])
    hypotheses = [(m + '^{2} = 0', lambda x: zero(mul(x, x))), (m + '^{2} = I', lambda x: zero(diff(mul(x, x), Fraction(1)))),
                  (m + '^{2} = ' + m, lambda x: zero(diff(mul(x, x), x))), (m + '^{3} = 0', lambda x: zero(mul(mul(x, x), x))),
                  (r'\det ' + m + ' = 0', lambda x: det(x) == 0), ('a+d = 0', lambda x: trace(x) == 0),
                  (m + ' ' + m + '^{T} = I', lambda x: zero(diff(mul(x, transpose(x)), Fraction(1)))),
                  (m + ' ' + m + '^{T} = 0', lambda x: zero(mul(x, transpose(x)))), ('b = c', lambda x: x[0][1] == x[1][0]),
                  (r'a \ne d', lambda x: x[0][0] != x[1][1]), (r'\det ' + m + r' \ne 0', lambda x: det(x) != 0)]
    conclusions = [('a+d = 0', lambda x: trace(x) == 0), ('ad-bc = 0', lambda x: det(x) == 0), (m + '^{2} = 0', lambda x: zero(mul(x, x))),
                   (r'\operatorname{tr} ' + m + r' = 2 \lor a+d = 0 \lor a+d = -2', lambda x: trace(x) in (0, 2, -2)), (m + ' = 0', zero),
                   ('(ad-bc)^{2} = 1', lambda x: det(x) ** 2 == 1), ('a+d = 1', lambda x: trace(x) == 1), ('bc = 0', lambda x: x[0][1] * x[1][0] == 0),
                   (r'a+d = 0 \lor a+d = 1 \lor a+d = 2', lambda x: trace(x) in (0, 1, 2)), ('a^{2}+b^{2} = 1', lambda x: x[0][0] ** 2 + x[0][1] ** 2 == 1),
                   (m + '^{2} = I', lambda x: zero(diff(mul(x, x), Fraction(1)))), ('b+c = 0', lambda x: x[0][1] + x[1][0] == 0)]
    used = rng.sample(hypotheses, rng.choice([1, 1, 2]))
    text, conclusion = rng.choice(conclusions)
    counter = next((v for v in itertools.product(map(Fraction, (0, 1, -1, 2, -2, 3)), repeat=4)
                    if all(h(shape(v, 2, 2)) for _, h in used) and not conclusion(shape(v, 2, 2))), None)

    def check(answer):
        """Il controesempio scritto soddisfa le ipotesi e smentisce la tesi."""
        values = dict(re.findall(r'([abcd]) = ([^,;]+)', answer))
        # Il verdetto scrive 1/2 dove le formule scrivono \frac{1}{2}.
        readers = [Reader(re.sub(r'(\d+)/(\d+)', r'\\frac{\1}{\2}', values.get(n, '0')), {}) for n in names]
        x = [r.expression() for r in readers]
        assert not any(r.peek() for r in readers), answer
        x = shape(x, 2, 2)
        fine = lambda f: f([[v if isinstance(v, Fraction) else complex(v) for v in r] for r in x])
        close = all(near(h, x) for _, h in used)
        return close and not near(conclusion, x) if any(not isinstance(v, Fraction) for r in x for v in r) else all(fine(h) for _, h in used) and not fine(conclusion)

    source = r'\forall a,b,c,d \in \mathbb{R}\ (' + r' \land '.join(h for h, _ in used) + r' \implies ' + (text if 'lor' not in text else '(' + text + ')') + ')'
    return Claim(source, False if counter else None, check)


def near(f, x):
    """Con voci irrazionali le uguaglianze esatte di f non hanno senso: si
    arrotonda a un razionale vicino solo se la differenza è di calcolo."""
    class Near(complex):
        def __eq__(self, other): return abs(complex(self) - complex(other)) < EPS
        def __ne__(self, other): return not self == other
        __hash__ = None
        def __add__(self, o): return Near(complex(self) + complex(o))
        __radd__ = __add__
        def __sub__(self, o): return Near(complex(self) - complex(o))
        def __mul__(self, o): return Near(complex(self) * complex(o))
        __rmul__ = __mul__
        def __pow__(self, n): return Near(complex(self) ** n)
    return f([[Near(complex(v)) for v in r] for r in x])


def gaussian(rng, bound=2):
    v = complex(rng.randint(-bound, bound), rng.randint(-bound, bound) if rng.random() < 0.6 else 0)
    r, i = int(v.real), int(v.imag)
    part = {0: '', 1: 'i', -1: '-i'}.get(i, f'{i}i')
    text = str(r) if not i else part if not r else f'{r}{"+" if i > 0 else ""}{part}'
    return v, text


def complex_systems(rng):
    """Sistemi lineari in C^2, anche con un parametro complesso."""
    parametric = rng.random() < 0.5
    a = [[gaussian(rng) for _ in range(2)] for _ in range(2)]
    if rng.random() < 0.3:
        f = gaussian(rng)[0]
        second = [a[0][j][0] * f for j in range(2)]
        a[1] = [(v, '(%d%+di)' % (int(v.real), int(v.imag))) for v in second]
    b = [gaussian(rng) for _ in range(2)]
    places = rng.sample([(0, 0), (0, 1), (1, 0), (1, 1)], rng.choice([1, 2])) if parametric else []
    signs = {p: rng.choice([1, -1]) for p in places}
    at = lambda p: [[signs[i, j] * p[0] if (i, j) in places else a[i][j][0] for j in range(2)] for i in range(2)]
    text = [[('a' if signs[i, j] > 0 else '-a') if (i, j) in places else a[i][j][1] for j in range(2)] for i in range(2)]
    gap = lambda p, v: [diff(mul(at(p), [[v[0]], [v[1]]]), [[b[0][0]], [b[1][0]]])]
    source = (r'\forall a \in \mathbb{C}\ ' if parametric else '') + r'\{v \in \mathbb{C}^{2} \mid %s v = %s\}' % (latex_matrix(text), latex_matrix([[b[0][1]], [b[1][1]]]))
    points = [()]
    if parametric:
        points = [(complex(x, y),) for x in range(-3, 4) for y in range(-2, 3)]
        c = det(at((0j,)))
        f1, f2 = det(at((1 + 0j,))), det(at((-1 + 0j,)))
        qa, qb = (f1 + f2) / 2 - c, (f1 - f2) / 2
        if abs(qa) > EPS:
            s = cmath.sqrt(qb * qb - 4 * qa * c)
            points += [((-qb + s) / (2 * qa),), ((-qb - s) / (2 * qa),)]
        elif abs(qb) > EPS:
            points.append((-c / qb,))
    return Problem(source, 2, gap, 1, True, None, ['a'] if parametric else [], points)


def operator(rng):
    """Sylvester e Lyapunov con un parametro, e le stesse equazioni scritte."""
    a = [[latex_number(small(rng, 2)) for _ in range(2)] for _ in range(2)]
    if rng.random() < 0.6:
        a[1][0] = '0'
    a[rng.randrange(2)][rng.randrange(2)] = 'a'
    at = lambda p: [[p[0] if x == 'a' else Fraction(x) for x in r] for r in a]
    b, c = matrix(rng, 2, 2, 2), matrix(rng, 2, 2, 1)
    if rng.random() < 0.6:
        b[1][0] = Fraction(0)
    kind = rng.choice(['SYL', 'LYA', 'EQ'])
    if kind == 'LYA':
        c = add(c, transpose(c))
        gap = lambda p, v: [diff(add(mul(at(p), shape(v, 2, 2)), mul(shape(v, 2, 2), transpose(at(p)))), c)]
        body = r'\operatorname{Lyapunov}_{\mathbb{R}}(%s,%s)' % (latex_matrix(a), latex_matrix(c))
    else:
        s = 1 if kind == 'SYL' else -1
        gap = lambda p, v: [diff(add(mul(at(p), shape(v, 2, 2)), mul(Fraction(s), mul(shape(v, 2, 2), b))), c)]
        body = r'\operatorname{Sylvester}_{\mathbb{R}}(%s,%s,%s)' % (latex_matrix(a), latex_matrix(b), latex_matrix(c)) if s > 0 else \
            r'\{X \in \mathbb{R}^{2\times 2} \mid %s X - X %s = %s\}' % (latex_matrix(a), latex_matrix(b), latex_matrix(c))
    points = [(Fraction(n, d),) for d in (1, 2, 3) for n in range(-8, 9)]
    return Problem(r'\forall a \in \mathbb{R}\ ' + body, 4, gap, 1, True, None, ['a'], points)


def projection(rng):
    """Per quali parametri un sistema ha soluzioni, o soltanto quella nulla."""
    field = rng.choice('RRC')
    names = rng.choice([['a'], ['a'], ['k'], ['a', 'b']])
    rows, cols = rng.choice([(2, 2), (2, 2), (3, 2), (2, 3)])
    table = [[latex_number(small(rng, 2)) for _ in range(cols)] for _ in range(rows)]
    for name in names + ([names[0]] if rng.random() < 0.5 else []):
        table[rng.randrange(rows)][rng.randrange(cols)] = name
    right = [latex_number(small(rng, 2)) for _ in range(rows)]
    if rng.random() < 0.3:
        right[rng.randrange(rows)] = names[0]
    read = lambda p, row: [dict(zip(names, p))[x] if x in names else Fraction(x) for x in row]
    at = lambda p: [read(p, r) for r in table]
    target = names[0] if len(names) == 1 else '(' + ','.join(names) + ')'
    space = r'\mathbb{%s}' % field + ('^{%d}' % len(names) if len(names) > 1 else '')
    kind = rng.random()
    if kind < 0.45:
        truth = lambda p: rank(at(p)) == rank([r + [c] for r, c in zip(at(p), read(p, right))])
        body = r'\exists v \in \mathbb{%s}^{%d}\ (%s v = %s)' % (field, cols, latex_matrix(table), latex_matrix([[x] for x in right]))
    elif kind < 0.65:
        truth = lambda p: rank(at(p)) == rows
        body = r'\exists X \in \mathbb{%s}^{%d \times %d}\ (%s X = I)' % (field, cols, rows, latex_matrix(table))
    elif kind < 0.85:
        truth = lambda p: rank(at(p)) == cols
        body = r'\forall v \in \mathbb{%s}^{%d}\ (%s v = 0 \implies v = 0)' % (field, cols, latex_matrix(table))
    else:
        truth = lambda p: rank(at(p)) < cols
        body = r'\exists v \in \mathbb{%s}^{%d}\ (%s v = 0 \land v \ne 0)' % (field, cols, latex_matrix(table))
    grid = [Fraction(n, d) for d in (1, 2, 3) for n in range(-7, 8)]
    if field == 'C':
        grid = grid[:15] + [complex(x, y) for x in range(-2, 3) for y in (-2, -1, 1, 2)]
    points = list(itertools.product(grid, repeat=len(names)))
    return Shadow(r'\{%s \in %s \mid %s\}' % (target, space, body), names, truth, points)


def cubic_roots(m, c0, p, q):
    """Le radici complesse del polinomio di grado al più tre che in -1, 0, 1 e
    2 vale m, c0, p, q: Durand e Kerner, poi Newton sulle semplici."""
    c2 = (p + m) / 2 - c0
    odd = (p - m) / 2
    c3 = (q - c0 - 4 * c2 - 2 * odd) / 6
    c = [complex(x) for x in (c0, odd - c3, c2, c3)]
    while c and abs(c[-1]) < EPS:
        c.pop()
    if len(c) < 2:
        return []
    c = [x / c[-1] for x in c]
    value = lambda a: sum(x * a ** k for k, x in enumerate(c))
    root = [(0.4 + 0.9j) ** k for k in range(len(c) - 1)]
    for _ in range(400):
        for k in range(len(root)):
            gap = 1
            for j in range(len(root)):
                gap *= root[k] - root[j] if j != k else 1
            root[k] -= value(root[k]) / gap if gap else 1e-9
    return root


def ranks(rng):
    """\\forall a \\in C (rank M) e (\\det M), oppure (rank M op k) sotto
    \\forall o \\exists: le voci di M sono c + d a con c e d interi di Gauss. Il rango può
    scendere solo alle radici dei minori di ordine due e del determinante:
    provate quelle, con la griglia, il valore di verità è certo."""
    m, n = rng.choice([(2, 2), (2, 2), (2, 3), (3, 2), (3, 3)])
    pick = [[(gaussian(rng, 1), rng.choice([0, 0, 1, 1, -1, 1j])) for _ in range(n)] for _ in range(m)]
    h = [[(c[0], d) for c, d in r] for r in pick]

    def at(a):
        return [[c + d * a for c, d in r] for r in h]

    def entry(c, d):
        tail = {0: '', 1: 'a', -1: '-a', 1j: 'i a'}[d]
        return c[1] if not d else tail if not c[0] else c[1] + (' ' if tail[0] == '-' else ' + ') + tail
    roots = []
    for r in itertools.combinations(range(m), 2):
        for c in itertools.combinations(range(n), 2):
            (p, q), (u, v), (w, x), (y, z) = h[r[0]][c[0]], h[r[0]][c[1]], h[r[1]][c[0]], h[r[1]][c[1]]
            k0, k1, k2 = p * y - u * w, p * z + q * y - u * x - v * w, q * z - v * x
            if k2:
                gap = cmath.sqrt(k1 * k1 - 4 * k2 * k0)
                roots += [(-k1 + gap) / (2 * k2), (-k1 - gap) / (2 * k2)]
            elif k1:
                roots.append(-k0 / k1)
    if m == n == 3:
        roots += cubic_roots(*(det(at(a)) for a in (-1, 0, 1, 2)))
    points = [complex(x) for x in roots] + [complex(x, y) for x in range(-2, 3) for y in range(-2, 3)]
    matrix_text = r'\begin{pmatrix} ' + r' \\ '.join(' & '.join(entry(c, d) for c, d in r) for r in pick) + r' \end{pmatrix}'
    if m == n == 2 and rng.random() < 0.3:
        return Table(f'\\forall a \\in \\mathbb{{C}}\\ (\\det({matrix_text}))', lambda a: complex(det(at(a))), points)
    if rng.random() < 0.6:
        return Table(f'\\forall a \\in \\mathbb{{C}}\\ (\\operatorname{{rank}}_{{\\mathbb{{C}}}}({matrix_text}))', lambda a: complex(rank(at(a))), points)
    k, op = rng.randint(1, min(m, n)), rng.choice(['=', r'\ne', '<', r'\le', r'\ge', '>'])
    test = {'=': lambda r: r == k, r'\ne': lambda r: r != k, '<': lambda r: r < k, r'\le': lambda r: r <= k, r'\ge': lambda r: r >= k, '>': lambda r: r > k}[op]
    claim = {a: test(rank(at(a))) for a in points}
    if rng.random() < 0.5:
        return Claim(f'\\exists a \\in \\mathbb{{C}}\\ (\\operatorname{{rank}}({matrix_text}) {op} {k})', any(claim.values()))
    return Claim(f'\\forall a \\in \\mathbb{{C}}\\ (\\operatorname{{rank}}({matrix_text}) {op} {k})', all(claim.values()))


def quadratic_roots(c, b, a):
    """Le radici reali di a t^2 + b t + c."""
    if not a:
        return [-c / b] if b else []
    gap = b * b - 4 * a * c
    if gap < 0:
        return []
    r = root(gap)
    return [(-b + r) / (2 * a), (-b - r) / (2 * a)]


def least(h, n):
    """(limitata dal basso e mai negativa, minimo, definita) della forma di
    matrice simmetrica h, di cui le prime n lettere sono libere e l'ultima
    vale 1: si completa un quadrato alla volta. Il minimo è il numero che
    resta nell'ultima casella."""
    h = [list(r) for r in h]
    definite = True
    for k in range(n):
        pivot = Surd.of(h[k][k]).sign()
        if pivot < 0 or (not pivot and any(Surd.of(x).sign() for x in h[k][k + 1:])):
            return False, None, False
        definite = definite and pivot > 0
        if pivot > 0:
            for i in range(k + 1, n + 1):
                for j in range(k + 1, n + 1):
                    if i <= j:
                        h[i][j] = h[i][j] - h[k][i] * h[k][j] / h[k][k]
    return Surd.of(h[n][n]).sign() >= 0, Surd.of(h[n][n]).sign(), definite


class Form:
    """Una condizione sul segno di una forma di secondo grado nelle lettere x,
    y, z con coefficienti c + d a. h[i][j] = (c, d) per i <= j; l'ultima riga
    tiene i termini di primo grado e quello noto. kind sceglie la scrittura."""
    KINDS = [r'\ge 0', r'> 0', r'\le 0', r'< 0', 'apart', 'exists']

    def __init__(self, rng, size=None, plain=None):
        self.n = size or rng.choice([1, 2, 2, 2, 3])
        self.kind = rng.choice(Form.KINDS)
        plain = rng.random() < 0.6 if plain is None else plain
        self.bare = self.kind == 'apart' or plain
        n = self.n
        self.h = [[(Fraction(0), Fraction(0)) for _ in range(n + 1)] for _ in range(n + 1)]
        for i in range(n + 1):
            for j in range(i, n + 1):
                if j == n and self.bare:
                    continue
                slope = rng.choice([0, 0, 0, 1]) if i == j else rng.choice([0, 1, 1, -1, 2])
                self.h[i][j] = Fraction(rng.randint(0, 5) if i == j else rng.randint(-2, 2)), Fraction(slope)
        self.letters = rng.sample('xyzuvw', n)

    def at(self, a):
        n = self.n
        return [[self.h[min(i, j)][max(i, j)][0] + self.h[min(i, j)][max(i, j)][1] * a for j in range(n + 1)] for i in range(n + 1)]

    def truth(self, a):
        good, minimum, definite = least(self.at(a), self.n)
        return {r'\ge 0': good, r'\le 0': good, r'> 0': good and minimum > 0, r'< 0': good and minimum > 0, 'apart': definite, 'exists': not good}[self.kind]

    def critical(self):
        """Le radici delle voci e dei minori di ordine due."""
        out = []
        for i in range(self.n + 1):
            c, d = self.h[i][i]
            out += quadratic_roots(c, d, Fraction(0))
            for j in range(i + 1, self.n + 1):
                (p, q), (r, s), (u, v) = self.h[i][i], self.h[j][j], self.h[i][j]
                out += quadratic_roots(p * r - u * u, p * s + q * r - 2 * u * v, q * s - v * v)
        return out

    def latex(self):
        sign = -1 if self.kind in (r'\le 0', r'< 0') else 1
        n, terms = self.n, []
        for i in range(n + 1):
            for j in range(i, n + 1):
                c, d = (sign * (1 if i == j else 2) * x for x in self.h[i][j])
                if not c and not d:
                    continue
                factor = latex_number(d) + ' a' if not c else latex_number(c) if not d else f'({latex_number(c)} + {latex_number(d)} a)'.replace('+ -', '- ')
                power = '' if j == n and i == n else self.letters[i] + ('^{2}' if i == j else '' if j == n else ' ' + self.letters[j])
                terms.append(f'{factor} {power}'.strip())
        body = ' + '.join(terms).replace('+ -', '- ') or '0'
        names = ', '.join(self.letters)
        if self.kind == 'exists':
            return f'\\exists {names} \\in \\mathbb{{R}}\\ ({body} < 0)'
        if self.kind == 'apart':
            away = f'{names} \\ne 0' if self.n == 1 else f'({names}) \\ne ({", ".join("0" * self.n)})'
            return f'\\forall {names} \\in \\mathbb{{R}}\\ ({away} \\implies {body} > 0)'
        return f'\\forall {names} \\in \\mathbb{{R}}\\ ({body} {self.kind})'


def ordered(values):
    out = []
    for v in values:
        at = 0
        while at < len(out) and Surd.of(out[at]) < v:
            at += 1
        if at == len(out) or not Surd.of(out[at]) == v:
            out.insert(at, v)
    return out


def samples(critical):
    """I punti critici, un razionale in ogni intervallo fra due e una griglia."""
    cuts = ordered(critical)
    between = [Fraction(isqrt(0))]
    for p, q in zip(cuts, cuts[1:]):
        low, high = Surd.of(p).digits(), Surd.of(q).digits()
        between.append(Fraction(str((low + high) / 2)).limit_denominator(10 ** 9))
    ends = [Fraction(int(Surd.of(v).digits()) + s) for v in cuts[:1] + cuts[-1:] for s in (-2, 2)]
    return ordered(cuts + between + ends + [Fraction(k, 2) for k in range(-12, 13)])


def forms(rng):
    """\\{a | condizione\\}, a volte insieme a un confronto su a."""
    f = Form(rng)
    critical, side, extra = f.critical(), None, ''
    if rng.random() < 0.3:
        k, op = Fraction(rng.randint(-2, 2)), rng.choice([r'\land', r'\lor'])
        rel = rng.choice(['>', '<', r'\le', r'\ne'])
        test = {'>': lambda a: Surd.of(a) > k, '<': lambda a: Surd.of(a) < k, r'\le': lambda a: not Surd.of(a) > k, r'\ne': lambda a: not Surd.of(a) == k}[rel]
        side, extra, critical = (op, test), f' {op} a {rel} {latex_number(k)}', critical + [k]

    def truth(p):
        good = f.truth(p[0])
        if not side:
            return good
        return (good and side[1](p[0])) if side[0] == r'\land' else (good or side[1](p[0]))
    source = f'\\{{a \\in \\mathbb{{R}} \\mid ({f.latex()}){extra}\\}}' if extra else f'\\{{a \\in \\mathbb{{R}} \\mid {f.latex()}\\}}'
    return Shadow(source, ('a',), truth, [(v,) for v in samples(critical)])


def surd_latex(v):
    v = Surd.of(v)
    if not v.b:
        return latex_number(v.a)
    tail = f'{"" if abs(v.b) == 1 else latex_number(abs(v.b)) + " "}\\sqrt{{{v.d}}}'
    return f'{latex_number(v.a) if v.a else ""} {"-" if v.b < 0 else "+" if v.a else ""} {tail}'.strip()


def cells(rng):
    """\\forall a (condizione \\iff intervalli): gli intervalli giusti vengono
    dall'oracolo; metà delle volte se ne cambia uno."""
    while True:
        f = Form(rng, *((2, True) if rng.random() < 0.6 else (1, False)))
        cuts = ordered(f.critical())
        if 0 < len(cuts) < 4:
            break
    points = [v for v in samples(cuts) if any(Surd.of(v) == c for c in cuts)]
    inside = []
    for k in range(len(cuts) + 1):
        inside.append(next(v for v in samples(cuts) if (not k or Surd.of(cuts[k - 1]) < v) and (k == len(cuts) or Surd.of(v) < cuts[k])))
    row = [f.truth(v) for pair in itertools.zip_longest(inside, points) for v in pair if v is not None]
    want = list(row)
    if rng.random() < 0.5:
        at = rng.randrange(len(want))
        want[at] = not want[at]
    parts = []
    for k, good in enumerate(want):
        if not good:
            continue
        left, right = (cuts[k // 2 - 1] if k > 1 else None), (cuts[k // 2] if k // 2 < len(cuts) else None)
        if k % 2:
            parts.append(f'a = {surd_latex(cuts[k // 2])}')
        else:
            parts.append(f'a < {surd_latex(right)}' if left is None else f'a > {surd_latex(left)}' if right is None else f'{surd_latex(left)} < a < {surd_latex(right)}')
    written = r' \lor '.join(parts) or r'a \ne a'
    return Claim(f'\\forall a \\in \\mathbb{{R}}\\ (({f.latex()}) \\iff ({written}))', want == row)


def equivalences(rng):
    """A \\iff B in cui un lato o tutti e due hanno un quantificatore, spesso
    sulla stessa lettera x. Fuori da special la verità di ogni lato è quella di
    un punto generico: i lati sono combinazioni di uguaglianze a = costante."""
    field, special = rng.choice('CCR'), []

    def affine_in_a():
        c, d = rng.choice([0, 1, 1, 2, -1]), small(rng)
        if c:
            special.append(-d / c)
        body = ' + '.join(x for x in (f'{"" if c == 1 else "-" if c == -1 else c} a'.strip() if c else '', latex_number(d) if d or not c else '') if x)
        return body.replace('+ -', '- '), lambda a: c * a + d

    def side():
        kind = rng.random()
        if kind < 0.55:
            (pt, p), (qt, q) = affine_in_a(), affine_in_a()
            if rng.random() < 0.7:
                return f'\\exists x \\in \\mathbb{{{field}}}\\ (({pt}) x = {qt})', lambda a: p(a) != 0 or q(a) == 0
            return f'\\forall x \\in \\mathbb{{{field}}}\\ (({pt}) x = {qt})', lambda a: p(a) == 0 and q(a) == 0
        if kind < 0.65:
            return ('1 = 0', lambda a: False) if rng.random() < 0.5 else ('1 = 1', lambda a: True)
        c = special[0] if special and rng.random() < 0.7 else small(rng)
        special.append(c)
        if rng.random() < 0.5:
            return f'a = {latex_number(c)}', lambda a: a == c
        return f'a \\ne {latex_number(c)}', lambda a: a != c
    (at, a_holds), (bt, b_holds) = side(), side()
    while 'in' not in at + bt:
        (at, a_holds), (bt, b_holds) = side(), side()
    turned = rng.random() < 0.2
    text = f'({at}) \\iff ({bt})'
    text = f'\\lnot ({text})' if turned else text
    truth = lambda v: (a_holds(v[0]) == b_holds(v[0])) != turned
    points = [(v,) for v in set(special) | {Fraction(1009, 7)}]
    if rng.random() < 0.4:
        return Shadow(f'\\{{a \\in \\mathbb{{{field}}} \\mid {text}\\}}', ('a',), truth, points)
    every = rng.random() < 0.8
    return Claim(f'\\{"forall" if every else "exists"} a \\in \\mathbb{{{field}}}\\ ({text})', (all if every else any)(truth(v) for v in points))


FAMILIES = {'linear': linear, 'letters': letters, 'square': square, 'entries': entries, 'complex': complex_systems, 'operator': operator,
            'projection': projection, 'forms': forms, 'cells': cells, 'ranks': ranks, 'equivalences': equivalences}


# --- il confronto

def verify(problem, text, rng):
    """None se la risposta regge, altrimenti che cosa non va."""
    if isinstance(problem, Table):
        return problem.wrong(text)
    if isinstance(problem, Shadow):
        # Se i quantificatori si eliminano da soli la risposta è un insieme.
        listed = Answer(text, ()) if text.startswith(('\\{', '\\emptyset')) else None
        for p in problem.points:
            if listed:
                if listed.member(list(p), (), rng) != problem.truth(p):
                    return f'the set is wrong at {p}'
                continue
            reader = Reader(text, dict(zip(problem.names, p)))
            written = reader.peek() == '\\forall' if reader.peek() in ('\\forall', '\\nexists') else reader.formula()
            if written != problem.truth(p):
                return f'the condition is {written} at {p}'
        return None
    answer = Answer(text, problem.params)
    field = 'C' if r'\mathbb{C}' in problem.source else 'R'
    for p in problem.points:
        families = answer.row(p)
        env = dict(zip(problem.params, p))
        for family in families:
            # Con un'equazione fra le lettere si cercano fra gli interi piccoli.
            bound = ' = ' in family[2]
            for _ in range(400 if bound else 4):
                t = [Fraction(rng.randint(-2, 2) if bound else rng.randint(-5, 5), 1 if bound else rng.choice([1, 1, 2])) for _ in family[1]]
                try:
                    e = Answer.element(family, env, t)
                except ZeroDivisionError:
                    return f'division by zero in {family[0]} at {p} {t}'
                if e is not None and not problem.holds(p, e):
                    return f'{e} is not a solution at {p}'
                if e is not None and field == 'R' and any(abs(complex(x).imag) > EPS for x in e):
                    return f'{e} is not real'
        if problem.linear:
            rows, constant = affine(problem.gap, p, problem.size)
            if rank(rows) != rank([r + [c] for r, c in zip(rows, constant)]):
                if families:
                    return f'inconsistent system with solutions at {p}'
                continue
            if len(families) != 1 or len(families[0][1]) != problem.size - rank(rows):
                return f'wrong dimension at {p}'
        for x in (problem.known(p) if problem.known else []):
            if not answer.member(x, p, rng):
                return f'missing solution {x} at {p}'
    if problem.window ** problem.size < 700 or not problem.linear:
        for p in problem.points[:4]:
            for x in itertools.product(map(Fraction, range(-problem.window, problem.window + 1)), repeat=problem.size):
                if problem.holds(p, list(x)) and not answer.member(list(x), p, rng):
                    return f'missing solution {x} at {p}'
    return None


def hexed(text):
    return f'{len(text.encode())} {text.encode().hex()}'


def source_line(problem):
    """La riga della sorgente nel certificato, con \\displaystyle del file."""
    return 'source ' + hexed('\\displaystyle ' + problem.source)


def forge(rng, answer):
    """Una risposta alterata: un numero, una famiglia in meno, una condizione,
    un verso di una disuguaglianza."""
    signs = list(re.finditer(r'\\(le|ge|ne)(?![a-z])|[<>=]', answer))
    if signs and 'mid' not in answer and 'cases' not in answer and rng.random() < 0.5:
        turned = {'\\le': '<', '\\ge': '>', '<': '\\le', '>': '\\ge', '=': '\\ne', '\\ne': '='}
        m = rng.choice(signs)
        return answer[:m.start()] + turned[m.group()] + answer[m.end():]
    kind = rng.random()
    numbers = list(re.finditer(r'\d+', re.sub(r'\^\{\d+\}', lambda m: '#' * len(m.group()), answer)))
    if kind < 0.5 and numbers:
        m = rng.choice(numbers)
        return answer[:m.start()] + str(int(m.group()) + 1) + answer[m.end():]
    if kind < 0.7 and r' \cup ' in answer:
        return answer[answer.index(r' \cup ') + 6:] if 'cases' not in answer else answer.replace(r' \cup ', '', 1)
    if kind < 0.85 and ', ' in answer:
        at = rng.choice([m.start() for m in re.finditer(', ', answer)])
        return answer[:at] + answer[at + 2:]
    return answer.replace(' - ', ' + ', 1) if ' - ' in answer else r'\emptyset'


def refused(rng, text, problem, answer):
    """Certificati che non devono mai passare: (che cosa, testo)."""
    out = []
    signs = [m for m in re.finditer(r'\\ne(?![a-z])', answer or '')]
    if signs and 'matrix-system' in text and 'answer ' + hexed(answer) in text:
        m = rng.choice(signs)
        out.append(('order in the answer', text.replace('answer ' + hexed(answer), 'answer ' + hexed(answer[:m.start()] + '>' + answer[m.end():]))))
    # Solo le lettere usate come valori: non quelle di un comando, di un
    # pedice o di una dichiarazione (che darebbe un testo malformato).
    body = problem.source.index(r'\mid') if r'\mid' in problem.source else 0
    used = [m for m in re.finditer(r'(?<![\\A-Za-z_{])[A-HJ-Za-hj-z](?![A-Za-z_])(?!(, ?[a-zA-Z])* \\in)', problem.source) if m.start() > body]
    if used and source_line(problem) in text:
        m = rng.choice(used)
        v = m.group()
        hidden = f'({v}^{{-1}})^{{-1}}' if v.isupper() else f'\\frac{{1}}{{\\frac{{1}}{{{v}}}}}'
        source = problem.source[:m.start()] + hidden + problem.source[m.end():]
        out.append(('a hidden divisor', text.replace(source_line(problem), 'source ' + hexed('\\displaystyle ' + source))))
        if '^{T}' in problem.source and v != 'T':
            source = re.sub(r'(?<![\\A-Za-z])' + v + r'(?![A-Za-z])', 'T', problem.source)
            out.append(('a power read as a transpose', text.replace(source_line(problem), 'source ' + hexed('\\displaystyle ' + source))))
    numbers = list(re.finditer(r'(?<![\d_{])\d+', problem.source))
    if numbers and source_line(problem) in text:
        m = rng.choice(numbers)
        source = problem.source[:m.start()] + '1 ' + problem.source[m.start():]
        out.append(('two adjacent numbers', text.replace(source_line(problem), 'source ' + hexed('\\displaystyle ' + source))))
    return out


def answer_of(checker, cert):
    """Il codice di uscita di CHECKER su cert: 0 accettato, 1 no. Una caduta,
    o una segnalazione dei sanitizer, vale -1."""
    done = run([checker, str(cert)], capture_output=True, text=True, timeout=120)
    if done.returncode not in (0, 1) or 'runtime error' in done.stderr or 'Sanitizer' in done.stderr:
        return -1
    return done.returncode


def main():
    if len(sys.argv) < 6:
        raise SystemExit(__doc__)
    engine, checker = str(Path(sys.argv[1]).resolve()), str(Path(sys.argv[2]).resolve())
    seed, number, folder = int(sys.argv[3]), int(sys.argv[4]), Path(sys.argv[5]).resolve()
    chosen = sys.argv[6].split(',') if len(sys.argv) > 6 else list(FAMILIES)
    folder.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)
    count = {f: {} for f in chosen}
    bugs = forged = altered = 0
    last = {}
    for n in range(number):
        family = chosen[n % len(chosen)]
        Surd.exact = family in ('forms', 'cells')
        problem = FAMILIES[family](rng)
        tex, cert = folder / f'{family}_{seed}_{n}.tex', folder / f'{family}_{seed}_{n}.cert'
        tex.write_text('\\begin{enumerate}\n\\item $\\displaystyle ' + problem.source + '$\n\\end{enumerate}\n')
        cert.unlink(missing_ok=True)
        try:
            out = run([engine, '--certificates', str(cert), str(tex)], capture_output=True, text=True, timeout=120, cwd=folder).stdout
        except TimeoutExpired:
            count[family]['TIMEOUT'] = count[family].get('TIMEOUT', 0) + 1
            print('TIMEOUT', problem.source)
            continue
        line = next((l.strip()[3:] for l in out.split('\n') if l.strip().startswith('1. ')), 'NO OUTPUT ' + out[-200:])
        verdict = re.match(r'[A-Z]+( PROVED)?', line).group()
        count[family][verdict] = count[family].get(verdict, 0) + 1
        wrong, answer = None, None
        if isinstance(problem, Claim):
            if verdict in ('PROVED', 'FALSE') and problem.truth is not None and problem.truth != (verdict == 'PROVED'):
                wrong = 'wrong verdict'
            elif verdict == 'FALSE' and problem.check and 'counterexample' in line and not problem.check(line.split('counterexample', 1)[1]):
                wrong = 'not a counterexample'
            elif verdict in ('PROVED', 'FALSE') and problem.truth is None and not problem.check:
                print('SUSPECT', verdict, problem.source)
        elif verdict == 'SOLVED':
            answer = line.split(': ', 1)[1]
            answer = re.split(r'; certificate|; without', answer)[0].strip().strip('$')
            try:
                wrong = verify(problem, answer, rng)
            except (AssertionError, IndexError, ValueError, TypeError) as error:
                wrong = f'unreadable answer: {error}'
        if verdict in ('UNSUPPORTED', 'NOT PROVED', 'NO'):
            print('OPEN', problem.source, '=>', line[:160])
        if wrong:
            bugs += 1
            print('BUG', problem.source, '=>', line, '::', wrong)
            continue
        if verdict not in ('PROVED', 'FALSE', 'SOLVED'):
            continue
        # Il certificato, e le sue falsificazioni.
        text = cert.read_text() if cert.exists() else ''
        if not text or 'certificate checked' not in line and verdict != 'SOLVED':
            count[family]['no certificate'] = count[family].get('no certificate', 0) + 1
            continue
        if 'matrix-system' not in text and 'parameter-cells' not in text:
            continue
        ask = lambda: answer_of(checker, cert)
        if ask():
            bugs += 1
            print('BUG the checker alone does not accept', problem.source)
        if answer is None:
            good, bad = ('true', 'false') if 'answer ' + hexed('true') in text else ('false', 'true')
            trials = [bad]
        else:
            good, trials = answer, [forge(rng, answer) for _ in range(3)]
        for other in trials:
            if other == good or 'answer ' + hexed(good) not in text:
                continue
            if answer is not None:
                try:
                    if verify(problem, other, rng) is None:
                        continue
                except (AssertionError, IndexError, ValueError, TypeError, ZeroDivisionError):
                    pass
            cert.write_text(text.replace('answer ' + hexed(good), 'answer ' + hexed(other)))
            forged += 1
            if ask() != 1:
                bugs += 1
                print('BUG forged answer accepted', problem.source, '=>', other)
        for what, other in refused(rng, text, problem, answer):
            cert.write_text(other)
            forged += 1
            if ask() != 1:
                bugs += 1
                print('BUG', what, 'accepted', problem.source, '=>', answer)
        # La sorgente del problema di prima, con questa risposta e queste prove.
        before, last[family] = last.get(family), problem
        if before and source_line(problem) in text:
            try:
                other = before.truth is not None and before.truth != (verdict == 'PROVED') if isinstance(problem, Claim) and isinstance(before, Claim) else \
                    not isinstance(problem, Claim) and not isinstance(before, Claim) and verify(before, answer, rng) is not None
            except (AssertionError, IndexError, ValueError, TypeError, ZeroDivisionError):
                other = True
            if other:
                cert.write_text(text.replace(source_line(problem), source_line(before)))
                forged += 1
                if ask() != 1:
                    bugs += 1
                    print('BUG forged source accepted', before.source, '=>', good)
        # Un numero delle prove.
        head = text.index('\nroots')
        numbers = list(re.finditer(r'\d+', text[head:]))
        for m in rng.sample(numbers, min(2, len(numbers))):
            cert.write_text(text[:head + m.start()] + str(int(m.group()) + rng.choice([1, 2, 7])) + text[head + m.end():])
            altered += 1
            if ask() < 0:
                bugs += 1
                print('BUG the checker crashes on an altered proof of', problem.source)
                break
        else:
            cert.write_text(text)
    for f in chosen:
        print(f, dict(sorted(count[f].items())))
    print(f'seed {seed}: {number} problems, {forged} forged certificates, {altered} altered proofs, {bugs} BUG')
    return bugs != 0


if __name__ == '__main__':
    sys.exit(main())
