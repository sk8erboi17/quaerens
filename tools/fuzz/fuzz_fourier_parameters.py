#!/usr/bin/env python3
"""Fuzzing del calcolo esponenziale con parametri (capitoli 620 di main.c e checker.c).

Uso:
    python3 -I fuzz_fourier_parameters.py PROGRAMMA CHECKER CARTELLA SEME QUANTI
    python3 -I fuzz_fourier_parameters.py --oracle FILE

Genera enunciati sugli integrali e sulle somme, finite o geometriche, di
polinomi esponenziali con lettere reali e intere, e sulle serie di funzioni
razionali per esponenziali periodici: identita' vere costruite per una via
diversa da quella del programma, e loro alterazioni. L'oracolo legge
il testo LaTeX dell'enunciato con un lettore scritto qui e confronta i due
membri in punti presi a caso, con la quadratura di Gauss e Legendre e sommando
i termini uno per uno: non chiama mai il programma.

    BUG      il programma dimostra un enunciato che l'oracolo smentisce, o
             smentisce un enunciato che l'oracolo trova vero in ogni punto, o
             il checker accetta un certificato alterato;
    SUSPECT  l'oracolo non ha trovato punti che soddisfano le ipotesi, o una
             quadratura non e' precisa: va guardato a mano;
    MISSED   un enunciato vero non e' dimostrato: non e' un errore, misura la
             copertura.

Con --oracle ogni riga del file e' un enunciato: stampa il suo giudizio.
Solo la libreria standard. I file prodotti vanno nella cartella data.
"""
import cmath, math, os, random, re, subprocess, sys

# ---------------------------------------------------------------------------
# Il lettore dell'oracolo: dal testo a funzioni di un ambiente {nome: numero}
# ---------------------------------------------------------------------------
TOKEN = re.compile(r'\\mathbb\{?([A-Z])\}?(_\{?0\}?|_\{>0\})?|\\begin\{cases\}|\\end\{cases\}|\\left|\\right|\\[a-zA-Z]+|\\\\|\\[{}|,;!: ]|\d+(?:\.\d+)?|[a-zA-Z]|\S')
SPACES = {'\\left', '\\right', '\\,', '\\;', '\\!', '\\:', '\\ ', '\\quad', '\\displaystyle'}
FUNCTIONS = {'\\sin': cmath.sin, '\\cos': cmath.cos, '\\tan': cmath.tan, '\\cot': lambda z: cmath.cos(z) / cmath.sin(z),
             '\\sinh': cmath.sinh, '\\cosh': cmath.cosh, '\\tanh': cmath.tanh, '\\coth': lambda z: cmath.cosh(z) / cmath.sinh(z),
             '\\exp': cmath.exp, '\\ln': cmath.log}
GREEK = {'\\alpha', '\\beta', '\\gamma', '\\delta', '\\lambda', '\\mu', '\\nu', '\\omega', '\\xi', '\\theta', '\\sigma', '\\tau', '\\rho', '\\varphi', '\\phi'}
RELATIONS = {'=': lambda d: abs(d) < 1e-9, '\\neq': lambda d: abs(d) > 1e-9, '\\ne': lambda d: abs(d) > 1e-9,
             '<': lambda d: d.real < -1e-12, '\\le': lambda d: d.real <= 1e-12, '\\leq': lambda d: d.real <= 1e-12,
             '>': lambda d: d.real > 1e-12, '\\ge': lambda d: d.real >= -1e-12, '\\geq': lambda d: d.real >= -1e-12}


class Unread(Exception):
    """Il testo e' fuori dalla notazione dell'oracolo."""


class Undefined(Exception):
    """Il valore non e' definito in questo punto."""


def tokens(text):
    out = []
    for m in TOKEN.finditer(text):
        t = m.group(0)
        if t in SPACES:
            continue
        out.append(t)
    return out


class Reader:
    """Un enunciato: letters [(nome, insieme)], guards [condizioni], claims [(sinistra, destra)]."""

    def __init__(self, text):
        self.t, self.at = tokens(text), 0
        self.functions, self.letters, self.guards, self.claims = {}, [], [], []
        self.integrals = self.bars = 0
        self.body()
        if self.at != len(self.t):
            raise Unread('text after the statement: ' + ' '.join(self.t[self.at:self.at + 5]))

    def peek(self, k=0):
        return self.t[self.at + k] if self.at + k < len(self.t) else ''

    def take(self, t):
        if self.peek() == t:
            self.at += 1
            return True
        return False

    def need(self, t):
        if not self.take(t):
            raise Unread('expected %s, found %s' % (t, self.peek()))

    # Il livello degli enunciati.
    def closing(self, at):
        depth = 0
        for k in range(at, len(self.t)):
            depth += (self.t[k] in ('(', '{', '[', '\\{', '\\begin{cases}')) - (self.t[k] in (')', '}', ']', '\\}', '\\end{cases}'))
            if depth < 0:
                return k
        return len(self.t)

    def arrow(self):
        depth = 0
        for k in range(self.at, self.closing(self.at)):
            depth += (self.t[k] in ('(', '{', '[', '\\{', '\\begin{cases}')) - (self.t[k] in (')', '}', ']', '\\}', '\\end{cases}'))
            if depth == 0 and self.t[k] == '\\implies':
                return True
        return False

    def body(self):
        while True:
            if self.take('\\forall'):
                names = [self.letter()]
                while self.take(','):
                    names.append(self.letter())
                self.need('\\in')
                start = self.at
                for n in names:
                    self.at = start
                    whole, inside = self.set()
                    self.letters.append((n, whole, inside))
                continue
            if self.arrow():
                if re.fullmatch('[a-zA-Z]', self.peek()) and self.peek(1) == '(' and self.peek(3) == ')' and self.peek(4) == '=':
                    name, var = self.peek(), self.peek(2)
                    self.at += 5
                    self.functions[name] = (var, self.sum())
                else:
                    self.guards.append(self.condition())
                self.need('\\implies')
                continue
            if self.peek() == '(' and self.is_condition(self.at + 1, self.closing(self.at + 1)):
                self.at += 1
                self.body()
                self.need(')')
            else:
                left = self.sum()
                self.need('=')
                while True:
                    right = self.sum()
                    self.claims.append((left, right))
                    left = right
                    if not self.take('='):
                        break
            if not self.take('\\land'):
                return

    def is_condition(self, a, b):
        depth = 0
        for k in range(a, b):
            depth += (self.t[k] in ('{', '\\begin{cases}')) - (self.t[k] in ('}', '\\end{cases}'))
            if depth == 0 and (self.t[k] in RELATIONS or self.t[k] in ('\\in', '\\notin', '\\mid', '\\nmid', '\\equiv', '\\implies', '\\forall')):
                return True
        return False

    def letter(self):
        t = self.peek()
        if re.fullmatch('[a-zA-Z]', t) and t not in 'ie' or t in GREEK:
            self.at += 1
            return t
        raise Unread('a letter was expected at ' + t)

    def set(self):
        t = self.peek()
        whole, inside = False, lambda v, env: True
        m = re.fullmatch(r'\\mathbb\{?([NZR])\}?(_\{?0\}?|_\{>0\})?', t)
        if m:
            self.at += 1
            whole = m.group(1) != 'R'
            low = {'N': 0 if m.group(2) else 1}.get(m.group(1))
            if low is not None:
                inside = lambda v, env, low=low: v >= low
            elif m.group(2) == '_{>0}':
                inside = lambda v, env: v > 0
        elif t in ('(', '['):
            self.at += 1
            a = self.end()
            self.need(',')
            b = self.end()
            close = self.peek()
            self.at += 1
            inside = lambda v, env: ((v > a(env).real if t == '(' else v >= a(env).real - 1e-12)
                                     and (v < b(env).real if close == ')' else v <= b(env).real + 1e-12))
        else:
            raise Unread('an unknown set at ' + t)
        if self.take('\\setminus'):
            self.need('\\{')
            points = [self.sum()]
            while self.take(','):
                points.append(self.sum())
            self.need('\\}')
            before = inside
            inside = lambda v, env: before(v, env) and all(abs(v - p(env)) > 1e-9 for p in points)
        return whole, inside

    def end(self):
        # Il segno appartiene al solo \\infty: -\\pi + 1 non e' -(\\pi + 1).
        if self.peek(self.peek() in ('-', '+')) == '\\infty':
            sign = -1 if self.take('-') else 1
            self.take('+')
            self.need('\\infty')
            return lambda env: complex(sign * math.inf)
        return self.sum()

    def condition(self):
        parts = [self.all()]
        while self.take('\\lor'):
            parts.append(self.all())
        out = lambda env: any(p(env) for p in parts)
        out.switches = [s for p in parts for s in p.switches]
        return out

    def all(self):
        parts = [self.atom()]
        while self.take('\\land'):
            parts.append(self.atom())
        out = lambda env: all(p(env) for p in parts)
        out.switches = [s for p in parts for s in p.switches]
        return out

    def atom(self):
        if self.peek() == '(' and self.is_condition(self.at + 1, self.closing(self.at + 1)):
            self.at += 1
            c = self.condition()
            self.need(')')
            return c
        a = self.sum()
        integer = lambda z: abs(z.imag) < 1e-9 and abs(z.real - round(z.real)) < 1e-9
        if self.take('\\notin'):
            self.at += 1
            out = lambda env: not integer(a(env))
        elif self.take('\\in'):
            whole, inside = self.set()
            out = lambda env: (not whole or integer(a(env))) and inside(a(env).real, env)
        elif self.peek() in ('\\mid', '\\nmid'):
            positive = self.peek() == '\\mid'
            self.at += 1
            b = self.sum()
            out = lambda env: integer(b(env) / a(env)) == positive
        elif self.peek() in ('\\equiv', '\\not'):
            positive = not self.take('\\not')
            self.need('\\equiv')
            b = self.sum()
            self.need('\\pmod')
            m = self.group()
            out = lambda env: integer((a(env) - b(env)) / m(env)) == positive
        else:
            chain, switches = [], []
            while self.peek() in RELATIONS:
                r = RELATIONS[self.peek()]
                self.at += 1
                b = self.sum()
                chain.append((a, r, b))
                switches.append(lambda env, a=a, b=b: a(env) - b(env))
                a = b
            if not chain:
                raise Unread('a condition needs a relation')
            out = lambda env: all(r(x(env) - y(env)) for x, r, y in chain)
            out.switches = switches
            return out
        out.switches = []
        return out

    # Il livello delle espressioni. Ogni funzione porta switches, le
    # quantita' il cui cambio di segno rompe la regolarita' in un integrale.
    @staticmethod
    def make(f, *parts):
        f.switches = [s for p in parts for s in getattr(p, 'switches', [])]
        return f

    def sum(self):
        sign = 1
        while self.peek() in ('-', '+'):
            sign = -sign if self.peek() == '-' else sign
            self.at += 1
        first = self.term()
        out = first if sign == 1 else self.make(lambda env: -first(env), first)
        while self.peek() in ('+', '-'):
            minus = self.peek() == '-'
            self.at += 1
            a, b = out, self.term()
            out = self.make((lambda env, a=a, b=b: a(env) - b(env)) if minus else (lambda env, a=a, b=b: a(env) + b(env)), a, b)
        return out

    def starts(self):
        t = self.peek()
        if self.integrals and t == 'd' and (re.fullmatch('[a-zA-Z]', self.peek(1)) or self.peek(1) in GREEK):
            return False
        if t == '|':
            return not self.bars
        return bool(re.fullmatch(r'[a-zA-Z]|\d+(\.\d+)?|[({]', t)) or t in FUNCTIONS or t in GREEK or t in (
            '\\pi', '\\frac', '\\dfrac', '\\tfrac', '\\sqrt', '\\int', '\\sum', '\\begin{cases}', '\\hat', '\\overline', '\\infty')

    def term(self):
        out = self.power()
        while True:
            if self.peek() in ('\\cdot', '\\times', '/'):
                divide = self.peek() == '/'
                self.at += 1
                minus = self.take('-')
                b = self.power()
                a = out
                s = -1 if minus else 1
                if divide:
                    out = self.make(lambda env, a=a, b=b, s=s: s * self.over(a(env), b(env)), a, b)
                else:
                    out = self.make(lambda env, a=a, b=b, s=s: s * a(env) * b(env), a, b)
            elif self.starts():
                a, b = out, self.power()
                out = self.make(lambda env, a=a, b=b: a(env) * b(env), a, b)
            else:
                return out

    @staticmethod
    def over(a, b):
        if abs(b) < 1e-11:
            raise Undefined()
        return a / b

    @staticmethod
    def raised(a, b):
        if abs(b.imag) < 1e-12 and abs(b.real - round(b.real)) < 1e-12:
            n = int(round(b.real))
            if n < 0 and abs(a) < 1e-11:
                raise Undefined()
            return a ** n if abs(n) < 400 else cmath.exp(n * cmath.log(a))
        if abs(a) < 1e-14:
            if b.real > 0:
                return 0j
            raise Undefined()
        if abs(a.imag) < 1e-12 and a.real < 0:
            raise Undefined()
        return cmath.exp(b * cmath.log(a))

    def power(self):
        base = self.primary()
        if self.take('^'):
            e = self.group()
            return self.make(lambda env: self.raised(base(env), e(env)), base, e)
        return base

    def group(self):
        if self.take('{'):
            return self.wrapped('}')
        t = self.peek()
        if re.fullmatch(r'\d+', t) and len(t) > 1:
            self.t[self.at:self.at + 1] = list(t)
        return self.primary()

    def wrapped(self, close):
        keep = self.integrals, self.bars
        self.integrals = self.bars = 0
        f = self.sum()
        self.integrals, self.bars = keep
        self.need(close)
        return f

    def primary(self):
        t = self.peek()
        self.at += 1
        if re.fullmatch(r'\d+(\.\d+)?', t):
            v = complex(float(t))
            return lambda env: v
        if t == '(':
            return self.wrapped(')')
        if t == '{':
            return self.wrapped('}')
        if t == '\\pi':
            return lambda env: complex(math.pi)
        if t == 'i':
            return lambda env: 1j
        if t == 'e':
            return lambda env: complex(math.e)
        if t in FUNCTIONS:
            return self.function(FUNCTIONS[t])
        if t in ('\\frac', '\\dfrac', '\\tfrac'):
            a, b = self.group(), self.group()
            return self.make(lambda env: self.over(a(env), b(env)), a, b)
        if t == '\\sqrt':
            a = self.group()
            return self.make(lambda env: self.raised(a(env), 0.5 + 0j), a)
        if t == '\\overline':
            a = self.group()
            return self.make(lambda env: a(env).conjugate(), a)
        if t == '|':
            keep, self.bars = self.bars, 1
            a = self.sum()
            self.bars = keep
            self.need('|')
            out = lambda env: complex(abs(a(env)))
            out.switches = getattr(a, 'switches', []) + [a]
            return out
        if t == '\\begin{cases}':
            rows = []
            while True:
                v = self.sum()
                self.need('&')
                rows.append((v, self.condition()))
                if not self.take('\\\\'):
                    break
            self.need('\\end{cases}')
            return self.cases(rows)
        if t == '\\int':
            return self.integral()
        if t == '\\sum':
            return self.series()
        if t == '\\hat':
            braces = self.take('{')
            name = self.letter()
            if braces:
                self.need('}')
            self.need('(')
            return self.hat(name, self.wrapped(')'))
        self.at -= 1
        name = self.letter()
        if name in self.functions:
            var, f = self.functions[name]
            self.need('(')
            a = self.wrapped(')')
            out = lambda env: f({**env, var: a(env)})
            out.switches = [lambda env, s=s: s({**env, var: a(env)}) for s in getattr(f, 'switches', [])]
            return out

        def value(env):
            if name not in env:
                raise Unread('a free letter ' + name)
            return env[name]
        return value

    def cases(self, rows):
        def f(env):
            good = [v for v, c in rows if c(env)]
            if len(good) != 1:
                raise Undefined()
            return good[0](env)
        f.switches = [s for v, c in rows for s in getattr(v, 'switches', []) + c.switches]
        f.rows = rows
        return f

    def function(self, g):
        e = self.group() if self.take('^') else None
        if self.take('('):
            a = self.wrapped(')')
        elif self.take('{'):
            a = self.wrapped('}')
        else:
            number = re.fullmatch(r'\d+', self.peek())
            a = self.power()
            while number and self.starts() and (re.fullmatch('[a-zA-Z]', self.peek()) or self.peek() == '\\pi' or self.peek() in GREEK):
                x, y = a, self.power()
                a = self.make(lambda env, x=x, y=y: x(env) * y(env), x, y)

        def f(env):
            try:
                z = g(a(env))
            except (ValueError, ZeroDivisionError, OverflowError):
                raise Undefined()
            return z ** int(round(e(env).real)) if e else z
        return self.make(f, a)

    def bound(self, sign):
        self.need(sign)
        if self.peek() == '{':
            self.at += 1
            f = self.end()
            self.need('}')
            return f
        return self.group()

    def integral(self):
        a, b = self.bound('_'), self.bound('^')
        self.integrals += 1
        keep, self.bars = self.bars, 0
        differential = self.peek() == 'd' and not self.starts()
        f = (lambda env: 1 + 0j) if differential else self.sum()
        self.bars = keep
        self.integrals -= 1
        self.need('d')
        var = self.letter()
        return lambda env: integrate(f, var, a(env), b(env), env)

    def series(self):
        self.need('_')
        self.need('{')
        var = self.letter()
        if self.take('\\in'):
            self.need('\\mathbb{Z}')
            a, b = (lambda env: complex(-math.inf)), (lambda env: complex(math.inf))
            self.need('}')
        else:
            self.need('=')
            a = self.end()
            self.need('}')
            b = self.bound('^')
        f = self.term()

        def total(env):
            lo, hi = a(env).real, b(env).real
            if any(math.isfinite(x) and abs(x - round(x)) > 1e-9 for x in (lo, hi)):
                raise Undefined()
            value = lambda k: f({**env, var: complex(k)})
            if math.isfinite(lo) and math.isfinite(hi):
                return sum((value(k) for k in range(round(lo), round(hi) + 1)), 0j)
            if math.isinf(lo) and math.isinf(hi):
                return tail(value, 0, 1) + tail(value, -1, -1)
            return tail(value, round(lo), 1) if math.isfinite(lo) else tail(value, round(hi), -1)
        return total

    def hat(self, name, u):
        var, f = self.functions[name]

        def value(env):
            ends = []
            for _, c in getattr(f, 'rows', []):
                # Gli estremi di una riga: le radici delle sue condizioni.
                for s in c.switches:
                    p, q = s({**env, var: 0j}), s({**env, var: 1 + 0j})
                    if abs(q - p) > 1e-12:
                        ends.append((p / (p - q)).real)
                    ends += [-x for x in ends[-1:]] if abs(s({**env, var: 1 + 0j}) - s({**env, var: -1 + 0j})) < 1e-12 else []
            w = u(env)
            if ends:
                a, b = min(ends), max(ends)
                g = lambda e: f(e) * cmath.exp(-2j * math.pi * w * e[var] / (b - a))
                g.switches = getattr(f, 'switches', [])
                return integrate(g, var, complex(a), complex(b), env) / (b - a)
            g = lambda e: f(e) * cmath.exp(-2j * math.pi * w * e[var])
            g.switches = getattr(f, 'switches', [])
            return integrate(g, var, complex(-math.inf), complex(math.inf), env)
        return value


def smooth(x):
    """1 fino a 1/2, 0 da 1 in poi, e infinitamente derivabile."""
    if x <= 0.5 or x >= 1:
        return 1.0 if x <= 0.5 else 0.0
    a, b = math.exp(-1 / (2 * x - 1)), math.exp(-1 / (2 - 2 * x))
    return b / (a + b)


def tail(value, start, step):
    """La serie dei termini start, start + step, ... Se i termini diventano presto
    trascurabili si sommano. Se no si pesano con smooth(k/N): la parte che oscilla
    sparisce piu' in fretta di ogni potenza di N, e il resto si sviluppa in potenze
    di 1/N, che N, 2N, 4N, ... eliminano una alla volta (Richardson). La serie
    converge solo se i termini tendono a zero e le stime si stabilizzano."""
    terms, total, quiet, size = [], 0j, 0, 3200
    for k in range(size):
        x = value(start + step * k)
        terms.append(x)
        total += x
        quiet = quiet + 1 if abs(x) < 1e-13 * (1 + abs(total)) else 0
        if quiet == 40:
            return total
    if max(abs(x) for x in terms[-64:]) > 0.02 * (1 + max(abs(x) for x in terms[:8])):
        raise Undefined()
    row = [sum((x * smooth(k / n) for k, x in enumerate(terms[:n])), 0j) for n in (200, 400, 800, 1600, 3200)]
    last = []
    for power in range(1, 5):
        last.append(row[-1])
        row = [(2 ** power * b - a) / (2 ** power - 1) for a, b in zip(row, row[1:])]
    if abs(row[0] - last[-1]) > 1e-8 * (1 + abs(row[0])):
        raise Undefined()
    return row[0]


# ---------------------------------------------------------------------------
# La quadratura: Gauss e Legendre a 12 punti su pannelli corti
# ---------------------------------------------------------------------------
def gauss(n):
    nodes = []
    for k in range(1, n + 1):
        x = math.cos(math.pi * (k - 0.25) / (n + 0.5))
        for _ in range(60):
            p, q = 1.0, 0.0
            for j in range(1, n + 1):
                p, q = ((2 * j - 1) * x * p - (j - 1) * q) / j, p
            d = n * (x * p - q) / (x * x - 1)
            x -= p / d
        nodes.append((x, 2 / ((1 - x * x) * d * d)))
    return nodes


NODES = gauss(12)
WIDTH = [0.45]                  # larghezza dei pannelli: judge() la stringe per misurare l'errore


def panels(f, var, a, b, env, width):
    """La somma dei pannelli su [a, b], divisi dove cambia segno uno switch."""
    cuts = [a, b]
    # Le prove vanno fin quasi agli estremi: un cambio li' vicino conta.
    places = [a + (b - a) * t for t in [1e-7] + [(k + 0.317) / 48 for k in range(48)] + [1 - 1e-7]]
    for s in getattr(f, 'switches', []):
        try:
            v = [s({**env, var: complex(x)}).real for x in places]
        except Undefined:
            continue
        for k in range(len(places) - 1):
            if v[k] * v[k + 1] < 0:
                p, q = places[k], places[k + 1]
                for _ in range(60):
                    m = (p + q) / 2
                    if s({**env, var: complex(m)}).real * v[k] > 0:
                        p = m
                    else:
                        q = m
                cuts.append((p + q) / 2)
    cuts.sort()
    total = 0j
    for p, q in zip(cuts, cuts[1:]):
        if q - p < 1e-13:
            continue
        count = max(1, math.ceil((q - p) / width))
        h = (q - p) / count
        for k in range(count):
            mid = p + (k + 0.5) * h
            for x, w in NODES:
                total += w * h / 2 * f({**env, var: complex(mid + x * h / 2)})
    return total


def integrate(f, var, a, b, env):
    a, b = a.real, b.real
    if a > b:
        return -integrate(f, var, complex(b), complex(a), env)
    if math.isfinite(a) and math.isfinite(b):
        if b - a > 400:
            raise Undefined()
        return panels(f, var, a, b, env, WIDTH[0])
    # Un estremo infinito: blocchi via via piu' lunghi finche' non contano.
    if math.isinf(a) and math.isinf(b):
        zero = complex(0)
        return integrate(f, var, complex(a), zero, env) + integrate(f, var, zero, complex(b), env)
    side, start = (1, a) if math.isinf(b) else (-1, b)
    total, length, quiet = 0j, 8.0, 0
    for _ in range(9):
        lo, hi = sorted((start, start + side * length))
        try:
            piece = panels(f, var, lo, hi, env, WIDTH[0])
        except OverflowError:
            raise Undefined()
        total += piece
        start += side * length
        quiet = quiet + 1 if abs(piece) < 1e-11 * (1 + abs(total)) else 0
        if quiet == 2:
            return total
        length *= 1.5
    raise Undefined()


# ---------------------------------------------------------------------------
# Il giudizio
# ---------------------------------------------------------------------------
WHOLE = [-4, -3, -2, -1, 0, 1, 2, 3, 4, 5]
REAL = [0.0, 1.0, -1.0, 2.0, -2.0, 0.5, -0.5, 1 / 3, 0.7, 1.3, -1.7, 0.25, 0.9, 3.0, 2.6, math.pi, -math.pi, math.pi / 2, math.pi / 3, -math.pi / 4, 2 * math.pi, -2 * math.pi]


def point(statement, rng):
    """Valori delle lettere che soddisfano insiemi e ipotesi, o None."""
    for _ in range(3000):
        env = {}
        for name, whole, inside in statement.letters:
            v = rng.choice(WHOLE) if whole else rng.choice(REAL) if rng.random() < 0.6 else rng.uniform(-3.3, 3.3)
            # Le coincidenze tra lettere sono i casi in cui le formule cedono.
            if env and rng.random() < 0.25:
                other = rng.choice(list(env.values())).real * rng.choice((1, -1))
                v = other if not whole or other == round(other) else v
            try:
                if not inside(v, env):
                    env = None
                    break
            except Undefined:
                env = None
                break
            env[name] = complex(v)
        if env is None:
            continue
        try:
            if all(g(env) for g in statement.guards):
                return env
        except (Undefined, OverflowError, ZeroDivisionError):
            pass
    return None


def judge(text, rng, trials=14):
    """'true', 'false' (con il punto), 'undefined', 'suspect' o 'unread'."""
    try:
        s = Reader(text)
    except Unread as why:
        return 'unread', str(why)
    seen = undefined = 0
    for _ in range(trials):
        env = point(s, rng)
        if env is None:
            break
        for left, right in s.claims:
            try:
                a, b = left(env), right(env)
            except (Undefined, OverflowError, ZeroDivisionError):
                undefined += 1
                continue
            except Unread as why:
                return 'unread', str(why)
            seen += 1
            gap = abs(a - b) / (1 + max(abs(a), abs(b)))
            if gap > 1e-8:
                # La differenza conta solo se non viene dalla quadratura.
                WIDTH[0] = 0.31
                try:
                    error = abs(left(env) - a) + abs(right(env) - b)
                finally:
                    WIDTH[0] = 0.45
                found = {k: v.real for k, v in env.items()}
                return ('false' if gap > 1e-6 and error < abs(a - b) / 100 else 'suspect'), found
    if undefined:
        return 'undefined', undefined
    return ('true', seen) if seen else ('suspect', 'no admissible point')


if __name__ == '__main__' and len(sys.argv) == 3 and sys.argv[1] == '--oracle':
    for number, line in enumerate(open(sys.argv[2]), 1):
        if line.strip():
            print(number, *judge(line.rstrip('\n').split('\t')[-1], random.Random(number)))
    sys.exit(0)


# ---------------------------------------------------------------------------
# Gli enunciati: identita' vere per una via che non calcola primitive
# ---------------------------------------------------------------------------
# La via principale parte dalla primitiva: si sceglie F, si scrive F' e
# l'integrale vale F(b) - F(a). Le altre usano una sostituzione, la linearita'
# o la decomposizione dell'intervallo, cioe' uguagliano due integrali.
class Maker:
    def __init__(self, rng):
        self.rng = rng

    def pick(self, *options):
        return self.rng.choice(options)

    def number(self, low=1, high=5):
        n, d = self.rng.randint(low, high), self.pick(1, 1, 1, 2, 3)
        return str(n) if n % d == 0 and n // d * d == n and d == 1 else r'\frac{%d}{%d}' % (n, d)

    def linear(self, names):
        """Una quantita' reale di primo grado nelle lettere: (testo, tra parentesi)."""
        a = self.rng.choice(names)
        return self.pick(a, '2 ' + a, r'\frac{%s}{2}' % a, r'\pi ' + a, '(%s + 1)' % a, '(1 - %s)' % a, '(%s - 2)' % a,
                         *(['(%s - %s)' % (a, b) for b in names if b != a] + ['(%s + %s)' % (a, b) for b in names if b != a] or [a]))

    def polynomial(self, x):
        """(Q, Q') come testi."""
        c = self.number()
        return self.pick(('1', '0'), (x, '1'), (x + '^{2}', '2 ' + x), ('(%s - %s)' % (c, x), '(-1)'),
                         ('(%s^{2} + %s)' % (x, c), '2 ' + x), ('(%s %s^{3} - %s)' % (c, x, x), '(3 \\cdot %s %s^{2} - 1)' % (c, x)))

    def derivative(self, names, x):
        """(F come funzione del testo dell'argomento, F')."""
        p = self.linear(names)
        kind = self.rng.randrange(6)
        q = self.linear(names)
        qx, dq = self.polynomial(x)
        waves = {0: (r'e^{%s X}' % p, p + r' e^{%s X}' % p), 1: (r'\sin(%s X)' % p, p + r' \cos(%s X)' % p),
                 2: (r'\cos(%s X)' % p, '(-%s) ' % p + r'\sin(%s X)' % p), 3: (r'e^{i %s X}' % p, 'i ' + p + r' e^{i %s X}' % p),
                 4: (r'\cosh(%s X)' % p, p + r' \sinh(%s X)' % p),
                 5: (r'e^{(%s + i %s) X}' % (p, q), '(%s + i %s)' % (p, q) + r' e^{(%s + i %s) X}' % (p, q))}
        f, df = waves[kind]
        big = lambda t: '%s \\cdot %s' % (qx.replace(x, '(' + t + ')'), f.replace('X', '(' + t + ')'))
        little = '%s \\cdot %s + %s \\cdot %s' % (dq, f.replace('X', x), qx, df.replace('X', x))
        return big, little

    def sums(self):
        """Identita' tra somme, vere senza calcolare la formula chiusa di una serie geometrica:
        telescopiche, traslazioni dell'indice, divisioni in due, ortogonalita'."""
        rng = self.rng
        way = rng.randrange(8)
        reals = rng.sample(['a', 'b', 'c'], rng.randint(1, 2))
        head = r'\forall N \in \mathbb{N}\ \forall %s \in \mathbb{R}\ ' % ', '.join(reals)
        if way in (0, 1):                            # telescopica: G(k + 1) - G(k), somma anche vuota
            z = self.pick('i %s', 'i 2 \\cdot %s', '%s', '(%s - 1)', 'i (%s - 1)') % reals[0]
            q = self.pick('1', 'K', 'K^{2}', '(K - 2)', '(2 K + 1)')
            big = lambda t: '%s \\cdot e^{%s \\cdot (%s)}' % (q.replace('K', '(' + t + ')'), z, t)
            low, high = self.pick('1', '0', '-N', '2'), self.pick('N', 'N', '2 N', 'N + 1')
            return head + r'(\sum_{k=%s}^{%s} (%s - %s) = %s - %s)' % (low, high, big('k + 1'), big('k'), big(high + ' + 1'), big(low)), 'telescoping'
        if way == 2:                                 # l'indice traslato di una lettera intera
            f = lambda t: self.kept('k', t)
            self.kept = self.keep(reals)
            return head + r'\forall m \in \mathbb{Z}\ (\sum_{k=1}^{N} %s = \sum_{j=1+m}^{N+m} %s)' % (f('k'), f('j - m')), 'index shift'
        if way == 3:                                 # la somma divisa in due
            self.kept = self.keep(reals)
            f = self.kept('k', 'k')
            return head + r'\forall m \in \mathbb{N}\ (\sum_{k=1}^{N+m} %s = \sum_{k=1}^{N} %s + \sum_{k=N+1}^{N+m} %s)' % (f, f, f), 'two pieces'
        if way == 4:                                 # radici dell'unita'
            h = self.pick('1', '2', '3')
            return head + r'\forall m \in \mathbb{Z}\ (\sum_{k=0}^{N-1} e^{\frac{2 \pi i m k}{N}} \cdot (e^{\frac{2 \pi i m}{N}} - %s) = %s \sum_{k=0}^{N-1} e^{\frac{2 \pi i m k}{N}})' % (
                h, '0 \\cdot' if h == '1' else '(1 - %s)' % h), 'roots of unity'
        if way == 5:                                 # la serie geometrica: si toglie il primo termine
            r, t = reals[0], self.linear(reals)
            wave = self.pick(r'\cos(k \cdot %s)', r'\sin(k \cdot %s)', r'e^{i k \cdot %s}') % t
            m = self.pick('1', 'k', '(k + 1)')
            f = r'%s \cdot %s^{k} \cdot %s' % (m, r, wave)
            g = f.replace('k', '(k + 1)') if m == '1' else r'%s \cdot %s^{k+1} \cdot %s' % (m.replace('k', '(k + 1)'), r, wave.replace('k', '(k + 1)'))
            if m == '1':
                g = r'%s^{k+1} \cdot %s' % (r, wave.replace('i k', 'i (k + 1)').replace('(k \\cdot', '((k + 1) \\cdot'))
            return head + r'(0 < %s < 1 \implies \sum_{k=1}^{\infty} %s = \sum_{k=0}^{\infty} %s)' % (r, f, g), 'geometric'
        if way == 6:                                 # il coefficiente di un polinomio trigonometrico
            n = self.pick('n', '(-n)')
            return head + r'\forall n \in \mathbb{Z}\ (\int_{0}^{2\pi} e^{i %s x} \sum_{k=-N}^{N} %s e^{i k x} \, dx = \begin{cases} 2 \pi %s & |n| \le N \\ 0 & |n| > N \end{cases})' % (
                n, reals[0], reals[0]), 'coefficient'
        c = rng.sample(range(-1, 3), 3)              # Parseval in Z(N): il quadrato del modulo
        inside = ' + '.join(r'%s \cdot e^{\frac{2 \pi i \cdot %s k}{N}}' % (w, '(%d)' % f) for w, f in zip((reals[0], reals[-1], '1'), c))
        return head + r'(N > 3 \implies \sum_{k=0}^{N-1} |%s|^{2} = N \cdot (%s^{2} + %s^{2} + 1))' % (inside, reals[0], reals[-1]), 'modulus'

    def series(self):
        """Identita' tra serie di funzioni razionali, vere senza calcolare residui: l'indice
        traslato, le due meta' degli interi, i fratti semplici, la frequenza
        divisa in parte reale e immaginaria, le classi di resto dell'indice."""
        rng = self.rng
        way = rng.randrange(6)
        a, b = rng.sample(['a', 'b', 'c'], 2)
        head = r'\forall %s, %s \in \mathbb{R}\ ' % (a, b)
        bottom = {'real': '((%s + %s)^{2} + %s^{2})' % ('K', self.pick('0', '1', b), a), 'shift': '(%s + %s)^{2}' % ('K', a), 'pair': '(K^{2} + %s^{2})' % a}
        kind = rng.choice(sorted(bottom))
        guard = {'real': '%s > 0' % a, 'shift': '0 < %s < 1' % a, 'pair': '%s > 0' % a}[kind]
        top = self.pick('1', b, '2')
        t = self.pick('0', r'\pi', '1', r'\frac{\pi}{2}', '2')
        f = lambda k, wave='': r'\frac{%s%s}{%s}' % (top, wave.replace('K', '(' + k + ')'), bottom[kind].replace('K', '(' + k + ')'))
        turn = r' e^{i %s K}' % t if t != '0' else ''
        if way == 0:                                 # l'indice traslato
            m = self.pick('1', '2', 'm')
            more = r'\forall m \in \mathbb{Z}\ ' if m == 'm' else ''
            return head + more + r'(%s \implies \sum_{n \in \mathbb{Z}} %s = \sum_{n \in \mathbb{Z}} %s)' % (guard, f('n', turn), f('n - ' + m, turn)), 'series shift'
        if way == 1:                                 # le due meta' degli interi
            return head + r'(%s \implies \sum_{n=0}^{\infty} (%s + %s) = \sum_{n \in \mathbb{Z}} %s)' % (guard, f('n', turn), f('-n - 1', turn), f('n', turn)), 'series halves'
        if way == 2:                                 # fratti semplici
            return head + r'(0 < %s < %s < 1 \implies \sum_{n \in \mathbb{Z}} \frac{%s - %s}{(n + %s)(n + %s)} = \sum_{n=0}^{\infty} (\frac{1}{n + %s} - \frac{1}{n + %s} - \frac{1}{n + 1 - %s} + \frac{1}{n + 1 - %s}))' % (
                a, b, b, a, a, b, a, b, a, b), 'series fractions'
        if way == 3:                                 # il coseno e l'esponenziale, con la frequenza letterale
            return head + r'(0 \le %s \le 2\pi \land %s > 0 \implies \sum_{n \in \mathbb{Z}} \frac{e^{i n %s}}{n^{2} + %s^{2}} = \frac{1}{%s^{2}} + 2 \sum_{n=1}^{\infty} \frac{\cos(n %s)}{n^{2} + %s^{2}})' % (
                b, a, b, a, a, b, a), 'series cosine'
        if way == 4:                                 # il quadrato completato: poli reali doppi
            u = self.pick('1', '2', r'\frac{1}{2}')
            return head + r'(0 < %s < 1 \implies \sum_{n=-\infty}^{\infty} \frac{%s}{n^{2} + 2 %s n + %s^{2}} = %s \frac{\pi^{2}}{\sin^{2}(\pi %s)})' % (a, u, a, a, u, a), 'series square'
        d = self.pick('1', '2', '3')                 # i residui dell'indice modulo d
        each = ' + '.join(r'\frac{1}{(%s n + %d)^{2} + %s^{2}}' % (d, r, a) for r in range(int(d)))
        return head + r'(%s > 0 \implies \sum_{n \in \mathbb{Z}} \frac{1}{n^{2} + %s^{2}} = \sum_{n \in \mathbb{Z}} (%s))' % (a, a, each), 'series classes'

    def keep(self, reals):
        """Un addendo regolare nell'indice, come funzione del testo dell'indice."""
        z = self.pick('i \\cdot %s', '%s', '(%s + i)') % self.linear(reals)
        q = self.pick('1', 'K', '(K^{2} - %s)' % reals[-1])
        shape = self.pick(r'%s \cdot e^{%s \cdot (K)}' % (q, z), r'%s \cdot \cos(%s \cdot (K))' % (q, self.linear(reals)))
        return lambda k, t: shape.replace('K', '(' + t + ')')

    def statement(self):
        """(testo vero, etichetta). Il testo puo' essere falso solo per un errore di questo generatore."""
        rng = self.rng
        which = rng.randrange(3)
        if which:
            return self.sums() if which == 1 else self.series()
        way = rng.randrange(9)
        reals = rng.sample(['a', 'b', 'c'], rng.randint(1, 2))
        whole = rng.sample(['n', 'm'], rng.randint(0, 1) if way else rng.randint(1, 2))
        head = (r'\forall %s \in \mathbb{R}\ ' % ', '.join(reals)) + (r'\forall %s \in \mathbb{Z}\ ' % ', '.join(whole) if whole else '')
        names = reals + whole
        ends = rng.sample(['0', '1', '-1', r'\pi', r'-\pi', r'2\pi', reals[0], reals[-1] + ' + 1', r'\frac{1}{2}'], 2)
        if way <= 2:
            big, little = self.derivative(names, 'x')
            return head + r'(\int_{%s}^{%s} (%s) \, dx = %s - %s)' % (ends[0], ends[1], little, big(ends[1]), big(ends[0])), 'primitive'
        if way == 3:                                 # il dominio infinito: Re z = -p < 0
            p, q = reals[0], self.linear(names)
            k = rng.randint(0, 2)
            top = {0: '1', 1: 'x', 2: 'x^{2}'}[k]
            z = '(%s + (%s) i)' % (p, q)
            return head + r'(%s > 0 \implies \int_{0}^{\infty} %s e^{-%s x} \, dx \cdot %s^{%d} = %d)' % (p, top, z, z, k + 1, math.factorial(k)), 'half-line'
        if way == 4:                                 # valore assoluto con un punto mobile
            c = self.linear(reals)
            return head + r'(\int_{%s}^{%s} |x - %s| \, dx = \frac{(%s - %s) |%s - %s| - (%s - %s) |%s - %s|}{2})' % (
                ends[0], ends[1], c, ends[1], c, ends[1], c, ends[0], c, ends[0], c), 'corner'
        if way == 5:                                 # traslazione: due integrali
            c = self.linear(names)
            f = lambda t: r'e^{%s (%s)} \cdot (%s)' % (reals[0], t, t)
            return head + r'(\int_{%s}^{%s} %s \, dx = \int_{%s + %s}^{%s + %s} %s \, dt)' % (
                ends[0], ends[1], f('x'), ends[0], c, ends[1], c, f('t - ' + c)), 'shift'
        if way == 6:                                 # un gradino in un punto mobile
            p, u, v = reals[0], self.linear(names), self.linear(names)
            w = whole[0] if whole else reals[-1]
            f = r'f(x) = \begin{cases} %s & 0 \le x < %s \\ %s x & %s \le x \le 1 \end{cases}' % (u, p, v, p)
            return head + r'(0 < %s < 1 \implies (%s \implies \int_{0}^{1} f(x) e^{i %s x} \, dx = %s \int_{0}^{%s} e^{i %s x} \, dx + %s \int_{%s}^{1} x e^{i %s x} \, dx))' % (
                p, f, w, u, p, w, v, p, w), 'step'
        if way == 7:                                 # prodotto in somma, con le risonanze
            n, m = whole[0] if whole else reals[0], reals[-1]
            s = self.pick(('cos', 'cos', '+'), ('sin', 'sin', '-'))
            return head + r'(\int_{-\pi}^{\pi} \%s(%s x) \%s(%s x) \, dx = \frac{1}{2} \int_{-\pi}^{\pi} (\cos((%s - %s) x) %s \cos((%s + %s) x)) \, dx)' % (
                s[0], n, s[1], m, n, m, s[2], n, m), 'product'
        p, q = reals[0], self.linear(names)          # il modulo su tutta la retta, simmetrico
        return head + r'(%s > 0 \implies \int_{-\infty}^{\infty} e^{-%s |x|} \cos(%s x) \, dx = 2 \int_{0}^{\infty} e^{-%s x} \cos(%s x) \, dx)' % (p, p, q, p, q), 'even'

    def mutate(self, text):
        r"""Un'alterazione: un segno, un numero, una lettera, una funzione, un'ipotesi. Una
        lettera diventa anche una costante: chi scambiasse \ln \pi per una lettera
        proverebbe un falso."""
        rng = self.rng
        start = text.index('(')
        for _ in range(30):
            kind = rng.randrange(5)
            spots = {0: r'(?<=[ )}]) [+-] ', 1: r'(?<![\w{}])[1-9](?![\w])', 2: r'(?<![\\a-zA-Z{])[abcnmkN](?![a-zA-Z(=])', 3: r'\\(sin|cos)\b', 4: r' > 0 '}[kind]
            found = [m for m in re.finditer(spots, text) if m.start() > start]
            if not found:
                continue
            m = rng.choice(found)
            old = m.group(0)
            names = sorted(set(re.findall(r'\b[abcnmN]\b', text[:start])))
            new = {0: ' - ' if '+' in old else ' + ', 1: str(int(old) + 1) if old.isdigit() else old,
                   2: rng.choice([n for n in names if n != old] + ['(2 %s)' % old, r'\ln(\pi)', r'\ln(2)', r'\pi']), 3: '\\cos' if 'sin' in old else '\\sin', 4: r' \neq 0 '}[kind]
            out = text[:m.start()] + new + text[m.end():]
            if out != text:
                return out
        return text


# ---------------------------------------------------------------------------
# Il confronto
# ---------------------------------------------------------------------------
def certificate(source, result, body):
    raw = source.encode()
    return 'certificate exponential-calculus\nversion 1\nsource %d %s\nresult %s\n%send\n' % (len(raw), raw.hex(), result, body)


def accepts(checker, folder, source, result, body):
    path = os.path.join(folder, 'forged.cert')
    with open(path, 'w') as f:
        f.write(certificate(source, result, body))
    try:
        run = subprocess.run([checker, '--expect', source, result, path], capture_output=True, text=True, timeout=120)
    except subprocess.TimeoutExpired:
        return False
    return run.returncode == 0


def solve(program, folder, text):
    """(verdetto, esito e corpo del certificato di questa famiglia, o None)."""
    path = os.path.join(folder, 'item.cert')
    if os.path.exists(path):
        os.remove(path)
    source = os.path.join(folder, 'item.tex')
    with open(source, 'w') as f:
        f.write('\\begin{enumerate}\n\\item $\\displaystyle %s$\n\\end{enumerate}\n' % text)
    try:
        run = subprocess.run([program, '--certificates', path, source], capture_output=True, text=True, timeout=300)
    except subprocess.TimeoutExpired:
        return 'TIMEOUT', None
    if run.returncode < 0:
        return 'CRASH %d' % -run.returncode, None
    out = run.stdout
    word = 'PROVED' if re.search(r'(?<!NOT )PROVED', out) else 'FALSE' if 'FALSE' in out else 'OPEN'
    kept = None
    if os.path.exists(path):
        m = re.search(r'certificate exponential-calculus\nversion 1\nsource \d+ [0-9a-f]*\nresult (\w+)\n(.*?)end\n', open(path).read(), re.S)
        kept = (m.group(1), m.group(2)) if m else None
    return word, kept


def forgeries(rng, body, names):
    """Alberi per un enunciato falso: quello del vero, uno spoglio, altri a caso."""
    lines = [l for l in (body or 'leaf\n').splitlines() if l]
    out = ['leaf\n', '\n'.join(lines) + '\n']
    a = rng.choice(names)
    b = rng.choice([n for n in names if n != a] or ['1'])
    out.append('zero %s %s - %s ;\nleaf\nleaf\n' % (a, a, b))
    out.append('sign %s - %s ;\nleaf\nzero %s %s - %s ;\nleaf\nleaf\n' % (a, b, a, a, b))
    out.append('zero %s %s ;\nleaf\nsign %s ;\nleaf\nleaf\n' % (a, a, a))
    out.append('multiple %s %s / %s ;\nleaf\nleaf\n' % (a, a, rng.choice(['(2 \\pi)', b, '2', '\\pi'])))
    return out


def fuzz(program, checker, folder, seed, count):
    os.makedirs(folder, exist_ok=True)
    rng = random.Random(seed)
    maker = Maker(rng)
    tally = dict.fromkeys(('proved', 'refuted', 'missed', 'open false', 'suspect', 'unread', 'forged', 'bugs'), 0)
    ways = {}
    for number in range(count):
        text, way = maker.statement()
        altered = rng.random() < 0.45
        parent = text
        if altered:
            text = maker.mutate(text)
        truth, where = judge(text, random.Random(seed * 1000003 + number))
        if truth in ('unread', 'suspect', 'undefined'):
            tally['unread' if truth == 'unread' else 'suspect'] += 1
            if truth == 'unread':
                print('UNREAD', where, text)
            continue
        if not altered and truth != 'true':
            print('GENERATOR', where, text)
            continue
        word, kept = solve(program, folder, text)
        count_way = ways.setdefault(way, [0, 0])
        if word.startswith(('TIMEOUT', 'CRASH')) or (word == 'PROVED' and truth == 'false') or (word == 'FALSE' and truth == 'true'):
            tally['bugs'] += 1
            print('BUG' if not word.startswith('TIMEOUT') else 'SUSPECT', word, 'oracle:', truth, where, text, flush=True)
        if truth == 'true':
            count_way[0] += 1
            count_way[1] += word == 'PROVED'
            tally['proved' if word == 'PROVED' else 'missed'] += 1
            if word == 'OPEN':
                print('MISSED', way, text, flush=True)
        else:
            tally['refuted' if word == 'FALSE' else 'open false'] += 1
        # Certificati che affermano il falso: nessuno deve passare.
        names = sorted(set(re.findall(r'\b[abcnmN]\b', text[:text.index('(')])))
        if truth == 'false':
            _, tree = solve(program, folder, parent) if altered else (None, None)
            trees = forgeries(rng, tree[1] if tree and tree[0] == 'true' else None, names)
            result = 'true'
        else:
            trees = []
            reader = Reader(text)
            for _ in range(3):
                env = point(reader, rng)
                if env:
                    values = {n: env[n].real for n in names}
                    trees.append(''.join('at %s %d/%d ;\n' % (n, *round(v * 12).as_integer_ratio()) if abs(v * 12 - round(v * 12)) > 1e-9 else
                                         'at %s %d/12 ;\n' % (n, round(v * 12)) for n, v in values.items()) + 'leaf\n')
            result = 'false'
        for tree in trees:
            tally['forged'] += 1
            if accepts(checker, folder, text, result, tree):
                tally['bugs'] += 1
                print('BUG forged certificate accepted', result, repr(tree), text, flush=True)
    print('seed', seed, 'statements', count, ' '.join('%s %d' % (k.replace(' ', '-'), v) for k, v in tally.items()))
    print('proved by construction:', ', '.join('%s %d/%d' % (k, v[1], v[0]) for k, v in sorted(ways.items())))
    return tally['bugs']


if __name__ == '__main__':
    if len(sys.argv) != 6:
        sys.exit(__doc__)
    sys.exit(1 if fuzz(sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]), int(sys.argv[5])) else 0)
