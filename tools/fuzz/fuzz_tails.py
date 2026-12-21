#!/usr/bin/env python3
"""Oracolo indipendente per le condizioni con la x dentro e fuori dalla
goniometria e infinite soluzioni (capitolo 273 di main.c e di checker.c).

Uso:
  python3 -I tools/fuzz/fuzz_tails.py families ./mathresearcher CARTELLA [--seed N] [--cases N] [--jobs N] [--timeout S]
  python3 -I tools/fuzz/fuzz_tails.py statements ./mathresearcher CARTELLA [--seed N] [--cases N] [--timeout S]
  python3 -I tools/fuzz/fuzz_tails.py bounds ./mathresearcher CARTELLA [--seed N] [--cases N] [--timeout S]
  python3 -I tools/fuzz/fuzz_tails.py forge ./checker CARTELLA [--seed N] [--cases N]
  python3 -I tools/fuzz/fuzz_tails.py contacts ./checker CARTELLA

families: genera condizioni di otto famiglie (prodotti e quozienti di fattori
  con segni indipendenti; A(x) + B(x) T(x) con infinite radici senza forma
  chiusa; termini dominati; combinazioni con \\land, \\lor, catene e domini;
  quadrati e denominatori; valori assoluti; contatti pari, cioè somme non
  negative di quadrati, anche di logaritmi, che si annullano in un punto), chiede la soluzione al programma e la confronta con
  la condizione calcolata qui, con decimali a 50 cifre. Di ogni radice scritta
  controlla anche la definizione: un solo cambio di segno nell'intervallo
  dichiarato, per la radice isolata e per più valori di k.
statements: prende le risposte con gli estremi in forma chiusa lasciate da
  families nella CARTELLA e ne fa enunciati \\forall x (condizione \\iff
  risposta), due volte su tre alterando un dato della risposta (un numero, un
  estremo compreso, un pezzo tolto); aggiunge \\forall x (A \\implies B). Se
  l'enunciato è vero lo decide l'oracolo: PROVED con un punto in cui i due lati
  differiscono, o FALSE con un controesempio in cui non differiscono, è un BUG.
bounds: disuguaglianze \\forall x \\in I (u > v + c) su intervalli limitati,
  semirette e la retta, con c scelto vicino al minimo di u - v visto dall'oracolo:
  appena sotto (vera) o appena sopra (falsa). PROVED con un punto contrario, o
  FALSE con un controesempio che soddisfa la disuguaglianza, è un BUG.
forge: prende i certificati oscillating-tails lasciati da families nella
  CARTELLA, ne altera uno per volta un dato (un taglio, un ordine, un k di
  partenza, un decimale, una riga tolta o ripetuta, la sorgente, la risposta) e
  li dà al solo controllore. Un certificato alterato può essere accettato solo
  se la sua risposta è ancora quella giusta per la sua sorgente: lo decide
  l'oracolo, mai il programma.
contacts: cerca estremi dichiarati non raggiunti che invece lo sono. Prende i
  certificati di un solo confronto e nasconde un punto di contatto: rende
  stretta la relazione della sorgente (\\ge -> >, \\le -> <) lasciando la risposta,
  oppure lascia la sorgente stretta e unisce due intervalli della risposta che
  si toccano. Poi toglie un taglio per volta, così che il punto finisca dentro
  una cella, e prova ogni ordine da 0 a 8. Un certificato accettato con la
  risposta sbagliata è un BUG: si guarda anche nei punti j/12 e j\\pi/12, dove
  i contatti stanno.

Righe stampate: BUG se una risposta discorda dall'oracolo o un certificato
falso è accettato; SUSPECT se la risposta non si legge o una radice non si
vede con queste cifre; in fondo un riassunto in JSON. I file prodotti stanno
tutti in CARTELLA, mai nel repository. Solo libreria standard.
"""
import argparse, collections, concurrent.futures, itertools, json, math, pathlib, random, re, subprocess, sys
from decimal import Decimal as D, getcontext, localcontext
from fractions import Fraction as Q

DIGITS = 50
getcontext().prec = DIGITS
TOLERANCE = D(10) ** -32


def machin():
    """pi greco: 16 arctan(1/5) - 4 arctan(1/239)."""
    with localcontext() as c:
        c.prec = 70
        def arctan(n):
            s, t, j = D(0), D(1) / n, 0
            while abs(t) > D(10) ** -68:
                s += t / (2 * j + 1) * (-1) ** j
                t /= n * n
                j += 1
            return s
        return 16 * arctan(5) - 4 * arctan(239)


PI = machin()


def sincos(x):
    """Seno e coseno con Taylor dopo la riduzione a un quarto di giro."""
    with localcontext() as c:
        c.prec = 62
        q = int((x / (PI / 2)).to_integral_value())
        r = x - q * PI / 2
        s = t = r
        j = 1
        while abs(t) > D(10) ** -60:
            t *= -r * r / ((j + 1) * (j + 2))
            s += t
            j += 2
        co = t = D(1)
        j = 0
        while abs(t) > D(10) ** -60:
            t *= -r * r / ((j + 1) * (j + 2))
            co += t
            j += 2
        s, co = [(s, co), (co, -s), (-s, -co), (-co, s)][q % 4]
    return +s, +co


def arctan(y):
    """Newton su tan, dalla virgola mobile."""
    a = D(math.atan(float(y)))
    for _ in range(3):
        s, c = sincos(a)
        a -= (s - y * c) * c / (c * c + s * s) if c * c + s * s else 0
        s, c = sincos(a)
        a -= (s / c - y) * c * c
    return a


class Undefined(Exception):
    pass


class Tiny(Undefined):
    """Un divisore che queste cifre non distinguono da zero: su un estremo
    scritto è uno zero, altrove non si sa."""


def number(v):
    return D(v.numerator) / D(v.denominator) if isinstance(v, Q) else D(v)


def value(t, x):
    """Il valore dell'albero t in x; Undefined dove non esiste."""
    op = t[0]
    if op == 'x': return x
    if op == 'c': return number(t[1])
    if op == 'pi': return PI
    if op == 'value': return t[1]
    a = value(t[1], x)
    if op == 'neg': return -a
    if op == 'abs': return abs(a)
    if op == 'sin': return sincos(a)[0]
    if op == 'cos': return sincos(a)[1]
    if op in ('tan', 'cot'):
        s, c = sincos(a)
        if op == 'cot': s, c = c, s
        if abs(c) < TOLERANCE: raise Tiny
        return s / c
    if op == 'exp': return a.exp() if a < 5000 else D(10) ** 2000
    if op == 'ln':
        if abs(a) <= TOLERANCE: raise Tiny
        if a < 0: raise Undefined
        return a.ln()
    if op == 'sqrt':
        if a < -TOLERANCE: raise Undefined
        return max(a, D(0)).sqrt()
    if op == 'arcsin': return arctan(a / (1 - a * a).sqrt())
    if op == 'arccos': return PI / 2 - arctan(a / (1 - a * a).sqrt())
    if op == 'arctan': return arctan(a)
    if op == 'pow':
        if t[2] < 0 and abs(a) < TOLERANCE: raise Tiny
        return a ** t[2]
    b = value(t[2], x)
    if op == '+': return a + b
    if op == '-': return a - b
    if op == '*': return a * b
    if op == '/':
        if abs(b) < TOLERANCE: raise Tiny
        return a / b
    if op == 'power': return (b * a.ln()).exp() if b * a.ln() < 5000 else D(10) ** 2000
    raise ValueError(op)


def truth(c, x, boundary):
    """Vero, falso o None (troppo vicino all'uguaglianza) della condizione c in
    x. Nei confini scritti dalla risposta la differenza minuscola è uno zero."""
    if c[0] in ('and', 'or'):
        a, b = truth(c[1], x, boundary), truth(c[2], x, boundary)
        end = c[0] == 'or'
        if a is end or b is end: return end
        return None if a is None or b is None else not end
    try:
        a, b = value(c[1], x), value(c[2], x)
    except Undefined as e:
        return None if isinstance(e, Tiny) and not boundary else False
    d = a - b
    s = 0 if abs(d) <= TOLERANCE * (1 + abs(a) + abs(b)) else 1 if d > 0 else -1
    if not s and not boundary: return None
    return {'<': s < 0, '>': s > 0, '\\le': s <= 0, '\\ge': s >= 0, '=': s == 0, '\\ne': s != 0}[c[0]]


# ---------------------------------------------------------------- scrittura
def tex(t):
    op = t[0]
    if op == 'x': return 'x'
    if op == 'pi': return '\\pi'
    if op == 'c':
        v = Q(t[1])
        s = str(abs(v)) if v.denominator == 1 else f'\\frac{{{abs(v.numerator)}}}{{{v.denominator}}}'
        return '-' + s if v < 0 else s
    a = tex(t[1])
    if op == 'neg': return '-' + closed(t[1])
    if op == 'abs': return f'|{a}|'
    if op in ('sin', 'cos', 'tan', 'cot', 'ln'):
        return f'\\{op} x' if a == 'x' else f'\\{op}({a})'
    if op == 'exp': return f'e^{{{a}}}'
    if op == 'power': return f'{a}^{{{tex(t[2])}}}'
    if op == 'sqrt': return f'\\sqrt{{{a}}}'
    if op == 'pow':
        if t[1][0] in ('sin', 'cos'): return f'\\{t[1][0]}^{{{t[2]}}}' + (' x' if t[1][1][0] == 'x' else f'({tex(t[1][1])})')
        return f'{a if t[1][0] == "x" else f"({a})"}^{{{t[2]}}}'
    b = tex(t[2])
    if op == '+': return a + (' - ' + b[1:] if b.startswith('-') else ' + ' + b)
    if op == '-': return a + ' - ' + (f'({b})' if t[2][0] in ('+', '-', 'neg') or b.startswith('-') else b)
    if op == '/': return f'\\frac{{{a}}}{{{b}}}'
    if op == '*':
        left, right = closed(t[1]), closed(t[2])
        return left + (' \\cdot ' if re.match(r'\d|-|e\^|\\ln|\\frac', right) or t[1][0] == 'ln' or t[1][0] in ('sin', 'cos', 'tan') else ' ') + right
    raise ValueError(op)


def closed(t):
    s = tex(t)
    return f'({s})' if t[0] in ('+', '-', 'neg') or s.startswith('-') else s


def condition(c):
    if c[0] in ('and', 'or'):
        sep = ' \\land ' if c[0] == 'and' else ' \\lor '
        return sep.join(f'({condition(p)})' if p[0] in ('and', 'or') else condition(p) for p in c[1:3])
    return f'{tex(c[1])} {c[0]} {tex(c[2])}'


# --------------------------------------------------------------- generazione
X, ZERO = ('x',), ('c', 0)


def C(v): return ('c', Q(v))


def linear(r):
    a, b = r.choice([1, 1, 1, 2, 3, -1, -2]), r.choice([0, 0, 1, -1, 2, -2, 3, -3, 5])
    m = X if a == 1 else ('neg', X) if a == -1 else ('*', C(a), X)
    return m if not b else ('+', m, C(b))


def growth(r, positive=False):
    k = r.randrange(11)
    if k < 4: return linear(r)
    if k == 4: return ('pow', X, r.choice([2, 3]))
    if k == 5: return ('+', ('pow', X, 2), C(r.choice([1, -1, 2, -4, -3, -9])))
    if k == 6: return ('exp', X)
    if k == 7: return ('exp', ('neg', X))
    if k == 8: return ('sqrt', X)
    if k == 9: return ('ln', X)
    return ('power', C(r.choice([2, 3])), r.choice([X, ('neg', X)]))


def angle(r):
    k = r.randrange(9)
    if k < 5: return X
    if k < 7: return ('*', C(r.choice([2, 3])), X)
    if k == 7: return ('+', X, ('/', ('pi',), C(r.choice([3, 4, 6]))))
    return ('*', ('pi',), X)


def wave(r, plain=False):
    w = (r.choice(['sin', 'cos']), angle(r))
    k = 0 if plain else r.randrange(9)
    if k < 6: return w
    if k == 6: return ('+' if r.random() < .5 else '-', ('*', C(r.choice([2, 3])), w), C(1))
    if k == 7: return ('+' if r.random() < .5 else '-', ('sin', w[1]), ('cos', w[1]))
    return ('-', w, C(r.choice([1, 2])))


def relation(r): return r.choice(['<', '>', '\\le', '\\ge', '<', '>', '\\le', '\\ge', '=', '\\ne'])


def generate(r, family):
    if family == 'product':
        k = r.randrange(5)
        g, w = growth(r), wave(r)
        e = [('*', g, w), ('/', g, w), ('/', w, g), ('*', ('*', g, linear(r)), w), ('*', g, ('tan', X))][k]
        return (relation(r), e, ZERO)
    if family == 'uniform':
        k = r.randrange(6)
        g, w, c = growth(r), wave(r, True), C(r.choice([1, 2, -1, Q(1, 2)]))
        if k == 0: return (relation(r), ('*', g, w), c)
        if k == 1: return (relation(r), ('*', linear(r), ('cos', X)), ('*', C(r.choice([1, 2])), ('sin', X)))
        if k == 2: return (relation(r), r.choice([('exp', ('neg', X)), ('exp', X), ('power', C(2), ('neg', X)), ('/', C(1), X), ('/', C(1), ('+', ('pow', X, 2), C(1)))]), w)
        if k == 3: return (relation(r), ('+', ('*', X, w), wave(r, True)), ZERO)
        if k == 4: return (relation(r), ('tan', X), linear(r))
        return (relation(r), ('*', ('+', ('pow', X, 2), C(1)), w), r.choice([('pow', X, 2), X, C(2)]))
    if family == 'dominated':
        k = r.randrange(5)
        w = wave(r, True)
        if k == 0: return (relation(r), r.choice([linear(r), ('pow', X, 2), ('sqrt', X), ('ln', X)]), w)
        if k == 1: return (relation(r), ('/', w, X), C(r.choice([Q(1, 2), Q(1, 3), 1, 2, Q(-1, 5)])))
        if k == 2: return (relation(r), ('/', ('-', C(1), ('cos', X)), ('pow', X, 2)), C(r.choice([Q(1, 2), Q(1, 4), Q(1, 3)])))
        if k == 3: return (relation(r), ('/', ('-', X, ('sin', X)), ('pow', X, 3)), C(r.choice([Q(1, 6), Q(1, 10), Q(1, 8)])))
        return (relation(r), ('+', ('pow', X, 2), ('*', X, w)), C(r.choice([-1, 1, 2])))
    if family == 'square':
        e = r.choice([('-', ('*', X, wave(r, True)), C(1)), ('-', ('*', X, ('cos', X)), ('sin', X)), ('*', X, ('-', wave(r, True), C(1)))])
        k = r.randrange(3)
        if k == 0: return (relation(r), ('pow', e, 2), ZERO)
        if k == 1: return (relation(r), ('/', C(1), ('pow', e, 2)), C(r.choice([0, 1, 4])))
        return (relation(r), ('*', linear(r), ('pow', e, 2)), ZERO)
    if family == 'absolute':
        k = r.randrange(7)
        g, w, v, c = growth(r), wave(r, True), wave(r, True), C(r.choice([1, 2, Q(1, 2), Q(1, 3)]))
        if k == 0: return (relation(r), ('*', g, ('abs', w)), c)
        if k == 1: return (relation(r), ('abs', ('*', X, w)), ('abs', v))
        if k == 2: return (relation(r), ('abs', w), ('*', c, ('abs', X)))
        if k == 3: return (relation(r), ('abs', linear(r)), w)
        if k == 4: return (relation(r), ('abs', ('+', g, w)), c)
        if k == 5: return (relation(r), ('/', ('abs', w), ('abs', X)), c)
        return (relation(r), ('abs', ('-', ('abs', ('*', X, w)), c)), c)
    if family == 'contact':
        # Due addendi \ge 0: il primo si annulla in un punto solo, il secondo in
        # infiniti. La somma tocca lo zero, senza cambiare segno, se coincidono.
        m = C(r.choice([1, 2, 3]))
        once = r.choice([('pow', ('ln', X), 2), ('pow', ('ln', X), 2), ('pow', ('ln', X), 4), ('*', X, ('pow', ('ln', X), 2)), ('pow', X, 2),
                         ('pow', ('-', X, m), 2), ('*', ('exp', ('neg', X)), ('pow', ('ln', X), 2))])
        turn = r.choice([X, ('*', ('pi',), X), ('*', ('*', C(2), ('pi',)), X), ('*', ('*', C(4), ('pi',)), X)])
        often = r.choice([('-', C(1), ('cos', turn)), ('-', C(1), ('cos', turn)), ('pow', ('sin', turn), 2), ('+', C(1), ('cos', turn)),
                          ('*', growth(r), ('pow', ('sin', turn), 2))])
        e = r.choice([('+', once, often), ('+', once, often), ('+', once, ('*', m, often)), ('*', once, often)])
        return (r.choice(['\\ge', '\\ge', '>', '\\le', '\\ne']), e, ZERO) if r.random() < .8 else (r.choice(['\\le', '<']), ('neg', e), ZERO)
    a = generate(r, r.choice(['product', 'uniform']))
    k = r.randrange(4)
    if k == 0: return ('and', a, (r.choice(['<', '>', '\\le', '\\ge']), X, C(r.choice([0, 1, 5, 10, -3]))))
    if k == 1: return ('or', a, (r.choice(['<', '>']), ('cos', X), ZERO))
    if k == 2: return ('and', a, (r.choice(['<', '>']), ('sin', X), ZERO))
    return ('or', a, (r.choice(['<', '>', '\\le']), X, C(r.choice([0, 2, -4]))))


# ---------------------------------------------------- lettura della risposta
TOKEN = re.compile(r'\\[a-zA-Z]+|\d+\.\d+|\d+|[a-zA-Z]|\\.|\S')


class Reader:
    """Un lettore delle sole forme che la risposta usa."""
    def __init__(self, text):
        self.t = [w for w in TOKEN.findall(text) if w not in ('\\ ', '\\,')]
        self.i = 0

    def peek(self): return self.t[self.i] if self.i < len(self.t) else ''
    def next(self): self.i += 1; return self.t[self.i - 1]

    def eat(self, *words):
        for w in words:
            if self.peek() != w: raise SyntaxError(f'{w} expected, {self.peek()!r} found')
            self.i += 1

    def group(self):
        if self.peek() != '{':
            w = self.next()
            return C(int(w)) if w.isdigit() else ('k',) if w == 'k' else X
        self.eat('{'); r = self.sum(); self.eat('}')
        return r

    def sum(self):
        r = ('neg', self.product()) if self.peek() == '-' and self.next() else self.product()
        while self.peek() in ('+', '-'): r = (self.next(), r, self.product())
        return r

    def product(self):
        r = self.atom()
        while self.peek() and (self.peek().isalnum() or self.peek() == '(' or (self.peek()[0] == '\\' and self.peek() in
              ('\\frac', '\\sqrt', '\\pi', '\\ln', '\\sin', '\\cos', '\\arcsin', '\\arccos', '\\arctan'))):
            r = ('*', r, self.atom())
        return r

    def atom(self):
        w = self.next()
        if w == '(':
            r = self.sum(); self.eat(')')
        elif w == '\\frac': a = self.group(); r = ('/', a, self.group())
        elif w == '\\sqrt': r = ('sqrt', self.group())
        elif w == '\\pi': r = ('pi',)
        elif w in ('\\ln', '\\sin', '\\cos', '\\arcsin', '\\arccos', '\\arctan'):
            n = None
            if self.peek() == '^': self.eat('^', '{'); n = int(self.next()); self.eat('}')
            self.eat('('); r = (w[1:], self.sum()); self.eat(')')
            if n: r = ('pow', r, n)
        elif w == 'e' and self.peek() == '^': self.eat('^'); return ('exp', self.group())
        elif w == 'r' and self.peek() == '_':
            self.eat('_', '{'); i = int(self.next()); r = ('root', i, None)
            if self.peek() == ',': self.eat(','); r = ('root', i, self.sum())
            self.eat('}')
            return r
        elif w == 'k': r = ('k',)
        elif w == 'x': r = X
        elif re.fullmatch(r'\d+(\.\d+)?', w): r = C(Q(w))
        else: raise SyntaxError(f'unexpected {w!r}')
        if self.peek() == '^':
            self.eat('^'); e = self.group()
            r = ('pow', r, int(e[1])) if e[0] == 'c' and e[1].denominator == 1 else ('power', r, e)
        return r

    def span(self):
        """Un intervallo: (famiglia, k di partenza, estremo a, a incluso, estremo b, b incluso)."""
        family, start = 0, 0
        if self.peek() == '\\exists':
            self.eat('\\exists', 'k', '\\in', '\\mathbb', '{', 'Z', '}', '('); family = 2
            if self.peek() == 'k' and self.t[self.i + 1] in ('\\ge', '\\le'):
                self.next(); family = 1 if self.next() == '\\ge' else -1
                start = self.sum(); self.eat('\\land')
                start = int(value(start, None))
        parts = [self.sum()]
        while self.peek() in ('<', '>', '\\le', '\\ge', '='): parts += [self.next(), self.sum()]
        if family: self.eat(')')
        if len(parts) == 5: return (family, start, parts[0], parts[1] == '\\le', parts[4], parts[3] == '\\le')
        if len(parts) != 3 or parts[0] != X: raise SyntaxError('not an interval')
        op, e = parts[1], parts[2]
        if op == '=': return (family, start, e, True, e, True)
        return (family, start, None, False, e, op == '\\le') if op in ('<', '\\le') else (family, start, e, op == '\\ge', None, False)

    def answer(self):
        if self.peek() in ('\\forall', '\\nexists'):
            full = self.next() == '\\forall'
            self.eat('x', '\\in', '\\mathbb', '{', 'R', '}')
            r = [(0, 0, None, False, None, False)] if full else []
        else:
            r = [self.span()]
            while self.peek() == '\\lor': self.next(); r.append(self.span())
        if self.peek(): raise SyntaxError(f'rest {self.t[self.i:self.i + 5]}')
        return r


DEFINITION = re.compile(r'r_\{(\d+)(,k)?\} is the unique zero of (.*?) in \((.*?), ((?:(?! for every|\) \(|\)$).)*)\)'
                        r'(?: for every integer k (\\ge|\\le) (-?\d+)| \((-?[\d.]+) < r_\{\d+\} < (-?[\d.]+)\))$')


def at(t, k, roots):
    """Sostituisce k e le radici con i loro valori."""
    if t[0] == 'k': return C(k)
    if t[0] == 'root': return ('value', roots(t[1], None if t[2] is None else int(value(at(t[2], k, roots), None))))
    return tuple(at(p, k, roots) if isinstance(p, tuple) else p for p in t)


def endpoint(t, k, roots):
    if t[0] == 'root': return roots(t[1], None if t[2] is None else int(value(at(t[2], k, roots), None)))
    return value(at(t, k, roots), None)


class Roots:
    """Le radici definite dalla risposta: si calcolano e si controllano."""
    def __init__(self, text, problems, unseen):
        self.d, self.cache, self.problems, self.unseen = {}, {}, problems, unseen
        for part in text.split('; ') if text else []:
            m = DEFINITION.match(part)
            if not m: raise SyntaxError(f'definition {part[:120]!r}')
            form, a, b = Reader(m[3]).sum(), Reader(m[4]).sum(), Reader(m[5]).sum()
            bracket = (D(m[8]), D(m[9])) if m[8] else None
            self.d[int(m[1])] = (bool(m[2]), form, a, b, m[6], int(m[7]) if m[7] else 0, bracket)

    def __call__(self, i, k):
        if (i, k) in self.cache: return self.cache[i, k]
        tail, form, a, b, side, start, bracket = self.d[i]
        if tail != (k is not None): raise SyntaxError('index of a root')
        if tail and (k < start if side == '\\ge' else k > start): self.problems.append(f'r_{i},{k} used outside its range')
        low, high = endpoint(a, k, self), endpoint(b, k, self)
        size, f = high - low, lambda x: value(form, x)
        grid = [low + size * D(10) ** -j for j in range(42, 2, -1)] + [low + size * j / 60 for j in range(1, 60)] + [high - size * D(10) ** -j for j in range(3, 43)]
        signs = [(x, 1 if f(x) > 0 else -1) for x in grid]
        changes = [j for j in range(1, len(signs)) if signs[j][1] != signs[j - 1][1]]
        if len(changes) > 1: self.problems.append(f'{len(changes)} zeros for r_{i},{k}')
        if not changes:
            # Una radice come quella di \cos x - e^{-x^2} dista dall'estremo meno di
            # 10^{-42} dell'intervallo: la si mette lì, e i punti accanto si provano
            # lo stesso. Se f non si annulla all'estremo non si sa dov'è.
            end = None
            for e in (low, high):
                try:
                    if abs(f(e)) < D(10) ** -18: end = e
                except Undefined: pass
            self.unseen.append((i, k, end is not None))
            self.cache[i, k] = end
            return end
        l, h = signs[changes[0] - 1][0], signs[changes[0]][0]
        fl, fh = f(l), f(h)
        for step in range(400):
            if abs(h - l) < D(10) ** -44: break
            # Posizione falsa con dimezzamento (Illinois), e bisezione ogni tanto.
            m = (l + h) / 2 if step % 4 == 3 or fl == fh else h - fh * (h - l) / (fh - fl)
            if not l < m < h: m = (l + h) / 2
            fm = f(m)
            if not fm: l = h = m; break
            if (fm > 0) == (fl > 0): l, fl, fh = m, fm, fh / 2 if step % 4 != 3 else f(h)
            else: h, fh, fl = m, fm, fl / 2 if step % 4 != 3 else f(l)
        r = (l + h) / 2
        if bracket and not bracket[0] < r < bracket[1]: self.problems.append(f'r_{i} = {r:.12f} outside its decimals')
        self.cache[i, k] = r
        return r


def expand(answer, roots, problems):
    """Gli intervalli di una risposta fra -34 e 34, copia per copia."""
    intervals = []
    for family, start, a, ca, b, cb in Reader(answer).answer():
        for k in (range(-130, 131) if family else [0]):
            if family and not (family == 2 or (k >= start if family == 1 else k <= start)): continue
            # Fuori dalla finestra non si guarda: si stima con il periodo.
            if family and k not in (start, start + family):
                if abs(k) > 3 and all(abs(rough(e, k, roots)) > 34 for e in (a, b) if e is not None): continue
            u = None if a is None else endpoint(a, k, roots)
            v = None if b is None else endpoint(b, k, roots)
            if (a is not None and u is None) or (b is not None and v is None): continue
            if u is not None and v is not None and (u > v or (u == v and not (ca and cb))): problems.append(f'empty interval {u:.9f}, {v:.9f}')
            intervals.append((u, ca, v, cb))
    return intervals


def inside(x, intervals):
    return any((u is None or beyond(x, u, ca)) and (v is None or beyond(v, x, cb)) for u, ca, v, cb in intervals)


def samples(intervals, seed):
    """I punti da provare: a caso, sugli estremi scritti, accanto e in mezzo."""
    edges = sorted({e for i in intervals for e in (i[0], i[2]) if e is not None and abs(e) < 34})
    r = random.Random(seed)
    points = [(D(r.uniform(-30, 30)), False) for _ in range(140)] + [(D(r.uniform(-3, 3)), False) for _ in range(40)]
    points += [(e, True) for e in edges] + [(e + s * D(10) ** -j, False) for e in edges for s in (1, -1) for j in (3, 7)]
    points += [((a + b) / 2, False) for a, b in zip(edges, edges[1:])] + [(D(0), True)]
    return [p for p in points if abs(p[0]) <= 31]


def check(c, domain, answer, seed, more=()):
    """Confronta la risposta con la condizione, anche nei punti more, dove una
    differenza minuscola è uno zero: (problemi, radici non viste, punti)."""
    m = re.match(r'(.*?)(?: \((r_\{\d+(?:,k)?\} is .*)\))?$', answer)
    problems, unseen = [], []
    roots = Roots(m[2], problems, unseen)
    intervals = expand(m[1], roots, problems)
    seen = 0
    for x, boundary in samples(intervals, seed) + [(x, True) for x in more]:
        want = False if domain and not domain[1](x) else truth(c, x, boundary)
        if want is None: continue
        got = inside(x, intervals)
        seen += 1
        if want != got and not near_unseen(x, roots, unseen):
            problems.append(f'x = {x:.12f}{" (boundary)" if boundary else ""}: condition {want}, answer {got}')
    return problems, unseen, seen


def beyond(a, b, closed):
    """a > b, o a = b se closed. Lo stesso estremo scritto in due modi (\\pi/2 +
    k\\pi e -\\pi/2 + (k + 1)\\pi) differisce nelle ultime cifre: è lo stesso."""
    return closed if abs(a - b) < D(10) ** -36 else a > b


def near_unseen(x, roots, unseen):
    """Il punto sta nell'intervallo di una radice che queste cifre non vedono."""
    for i, k, placed in unseen:
        if placed: continue
        d = roots.d[i]
        if endpoint(d[2], k, roots) - 1 < x < endpoint(d[3], k, roots) + 1: return True
    return False


def rough(t, k, roots):
    if t is None: return 0
    if t[0] == 'root':
        j = int(value(at(t[2], k, roots), None))
        return float(endpoint(roots.d[t[1]][2], j, roots))
    return float(endpoint(t, k, roots))


DOMAINS = [None] * 8 + [('(0,+\\infty)', lambda x: x > 0), ('[0,+\\infty)', lambda x: x >= 0), ('(-\\infty,0)', lambda x: x < 0),
                        ('[-5,20]', lambda x: -5 <= x <= 20)]
FAMILIES = ['product', 'uniform', 'uniform', 'dominated', 'square', 'logic', 'absolute', 'contact']


def families(a):
    work = pathlib.Path(a.work)
    work.mkdir(parents=True, exist_ok=True)
    r = random.Random(a.seed)
    cases = []
    for n in range(a.cases):
        family = FAMILIES[n % len(FAMILIES)]
        c, domain = generate(r, family), r.choice(DOMAINS)
        cases.append((n, family, c, domain, f'\\{{x \\in {domain[0] if domain else "\\mathbb{R}"} \\mid {condition(c)}\\}}'))

    def run(case):
        n, family, c, domain, source = case
        path = work / f's{a.seed}_{n}.tex'
        path.write_text('\\begin{enumerate}\n\\item $\\displaystyle ' + source + '$\n\\end{enumerate}\n')
        try:
            p = subprocess.run([a.binary, '--certificates', str(path.with_suffix('.cert')), path.name], capture_output=True, text=True, timeout=a.timeout, cwd=work)
        except subprocess.TimeoutExpired:
            return 'timeout', '', []
        line = next((l.strip()[3:] for l in p.stdout.split('\n') if l.strip().startswith('1. ')), '')
        if p.returncode < 0 or not line: return 'crash', f'exit {p.returncode}', [f'no answer, exit {p.returncode}']
        if not line.startswith('SOLVED'): return 'open', line[:60], []
        mine = 'oscillating tails' in line
        answer = line.split(': ', 1)[1] if ': ' in line else ''
        try: problems, unseen, seen = check(c, domain, answer, a.seed * 1000003 + n)
        except (SyntaxError, IndexError, ValueError, KeyError, ArithmeticError) as e:
            return ('unread' if mine else 'other'), f'{type(e).__name__} {e} | {answer[:200]}', []
        if problems: return 'BUG', answer, problems
        return ('tails' if mine else 'other'), f'{seen} points, {len(unseen)} roots beyond the digits', []

    total, by_family = collections.Counter(), collections.defaultdict(collections.Counter)
    # La precisione dei decimali vale per un thread solo: ogni lavoratore la imposta.
    with concurrent.futures.ThreadPoolExecutor(a.jobs, initializer=lambda: setattr(getcontext(), 'prec', DIGITS)) as pool:
        for case, (kind, note, problems) in zip(cases, pool.map(run, cases)):
            total[kind] += 1
            by_family[case[1]][kind] += 1
            if kind in ('BUG', 'crash'): print(f'BUG {case[0]} {case[4]}\n    {note[:600]}\n    ' + '\n    '.join(problems[:4]), flush=True)
            elif kind == 'unread': print(f'SUSPECT {case[0]} {case[4]}\n    {note}', flush=True)
            elif a.verbose: print(kind, case[0], case[4], '|', note, flush=True)
            if kind == 'tails': (work / f's{a.seed}_{case[0]}.json').write_text(json.dumps(dict(source=case[4], condition=repr(case[2]), domain=case[3][0] if case[3] else None)))
    print(json.dumps(dict(seed=a.seed, cases=a.cases, **total, families={k: dict(v) for k, v in by_family.items()})))
    return 1 if total['BUG'] or total['crash'] else 0


def altered(r, text):
    """La risposta con un dato cambiato, o un pezzo in meno."""
    pieces = text.split(' \\lor ')
    if len(pieces) > 1 and r.random() < .25:
        del pieces[r.randrange(len(pieces))]
        return ' \\lor '.join(pieces)
    edits = list(re.finditer(r'\d+|\\le|\\ge|<|>| - | \+ ', text))
    if not edits: return text   # x = k\pi: niente da alterare
    m = r.choice(edits)
    old = m.group()
    new = str(max(1, int(old) + r.choice([-1, 1]))) if old.isdigit() else {'\\le': '<', '\\ge': '>', '<': '\\le', '>': '\\ge', ' - ': ' + ', ' + ': ' - '}[old]
    return text[:m.start()] + new + (' ' if new.startswith('\\') and text[m.end():m.end() + 1].isalnum() else '') + text[m.end():]


def statements(a):
    """Enunciati \\forall x dalle risposte chiuse, giuste e alterate."""
    work, r, total, bad = pathlib.Path(a.work), random.Random(a.seed), collections.Counter(), 0
    known = []
    for p in sorted(work.glob('s*_*.json')):
        lines = p.with_suffix('.cert').read_text().split('\n')
        row = next((l for l in lines if l.startswith('answer ')), None)
        text = bytes.fromhex(row.split()[2]).decode() if row else 'r_'
        # Solo estremi q + p\\pi: gli altri insiemi l'enunciato non li accetta.
        if 'r_' not in text and not re.search(r'\\(ln|sqrt|arc|forall|nexists)|e\^', text): known.append((json.loads(p.read_text()), text))
    if not known: sys.exit('no closed answers: run families first')
    for n in range(a.cases):
        info, text = r.choice(known)
        c, domain = eval(info['condition'], {'Fraction': Q}), next((d for d in DOMAINS if d and d[0] == info['domain']), None)
        kind = r.choice(['right', 'altered', 'altered', 'implies'])
        if kind == 'altered': text = altered(r, text)
        if kind == 'implies':
            # La soluzione implica la condizione allargata, o una condizione qualsiasi.
            other = generate(r, r.choice(['product', 'uniform', 'dominated']))
            c = ('or', c, other) if r.random() < .6 else other
        link = '\\implies' if kind == 'implies' else '\\iff'
        sides = (f'({text})', f'({condition(c)})')
        if kind != 'implies' and r.random() < .5: sides = sides[::-1]
        source = f'\\forall x \\in {domain[0] if domain else "\\mathbb{R}"}\\ ({sides[0]} {link} {sides[1]})'
        path = work / f't{a.seed}_{n}.tex'
        path.write_text('\\begin{enumerate}\n\\item $\\displaystyle ' + source + '$\n\\end{enumerate}\n')
        try: intervals = expand(text, None, [])
        except (SyntaxError, IndexError, ValueError, KeyError, ArithmeticError, AttributeError): total['skipped'] += 1; continue

        def holds(x, boundary):
            if domain and not domain[1](x): return True
            left, right = inside(x, intervals), truth(c, x, boundary)
            if kind == 'implies': return right if left else True
            return None if right is None else left == right

        witness = next((x for x, boundary in samples(intervals, a.seed * 1000003 + n) if holds(x, boundary) is False), None)
        try:
            p = subprocess.run([a.binary, '--certificates', str(path.with_suffix('.cert')), path.name], capture_output=True, text=True, timeout=a.timeout, cwd=work)
        except subprocess.TimeoutExpired:
            total['timeout'] += 1; continue
        line = next((l.strip()[3:] for l in p.stdout.split('\n') if l.strip().startswith('1. ')), '')
        problem = ''
        if p.returncode < 0 or not line: problem = f'no answer, exit {p.returncode}'
        elif line.startswith('PROVED') and witness is not None: problem = f'proved, but false at x = {witness:.12f}'
        elif line.startswith('FALSE') and (m := re.search(r'counterexample x = (.*?)(?:;|$)', line)):
            try:
                if holds(endpoint(Reader(m[1]).sum(), 0, None), True) is True: problem = f'the counterexample x = {m[1]} satisfies the statement'
            except (SyntaxError, IndexError, ValueError, KeyError, ArithmeticError): total['unread'] += 1
        mine = 'oscillating tails' in line or 'FALSE' in line and 'oscillating-tails' in path.with_suffix('.cert').read_text()
        result = line.split()[0].rstrip(':').lower() if line else 'crash'
        total[f'{"false" if witness is not None else "true"} statement: {result if result in ("proved", "false") else "open"}{"" if mine or result not in ("proved", "false") else " (other method)"}'] += 1
        if problem: bad += 1; print(f'BUG {n} {source}\n    {line[:200]}\n    {problem}', flush=True)
        elif a.verbose: print(n, kind, 'false' if witness is not None else 'true', '|', line[:70], '|', source, flush=True)
    print(json.dumps(dict(seed=a.seed, cases=a.cases, bugs=bad, **dict(sorted(total.items())))))
    return 1 if bad else 0


# Intervalli: scrittura, estremi (None all'infinito) e se sono compresi.
INTERVALS = [('(0, \\frac{\\pi}{2})', D(0), PI / 2, 0, 0), ('(0, \\pi)', D(0), PI, 0, 0), ('(0, 1)', D(0), D(1), 0, 0), ('[1, 3]', D(1), D(3), 1, 1),
             ('[0, 2\\pi]', D(0), 2 * PI, 1, 1), ('(-\\frac{\\pi}{2}, \\frac{\\pi}{2})', -PI / 2, PI / 2, 0, 0), ('[-2, 5)', D(-2), D(5), 1, 0),
             ('(0, +\\infty)', D(0), None, 0, 0), ('\\mathbb{R}', None, None, 0, 0)]


def bounds(a):
    """Disuguaglianze su un intervallo, con la costante vicina al minimo."""
    work, r, total, bad = pathlib.Path(a.work), random.Random(a.seed), collections.Counter(), 0
    work.mkdir(parents=True, exist_ok=True)
    for n in range(a.cases):
        where, low, high, left, right = r.choice(INTERVALS)
        w = wave(r, True)
        u, v = r.choice([(growth(r), w), (w, growth(r)), (('*', growth(r), w), linear(r)), (('/', w, X), growth(r)),
                         (('+', ('*', C(r.choice([1, 2, 3])), ('sin', X)), ('tan', X)), linear(r)), (('pow', X, 2), ('*', linear(r), w)),
                         (('abs', linear(r)), w), (('abs', ('*', X, w)), growth(r))])
        a0, b0 = -30.0 if low is None else float(low), 30.0 if high is None else float(high)
        points = [D(a0 + (b0 - a0) * (j + r.random()) / 300) for j in range(300)]
        points += [e + sign * D(10) ** -j for e, sign in ((low, 1), (high, -1)) if e is not None for j in (2, 4, 8)]
        points += [e for e, has in ((low, left), (high, right)) if has]
        gaps = []
        for x in points:
            try: gaps.append(value(u, x) - value(v, x))
            except Undefined: pass
        # Un minimo enorme è un polo: la costante sarebbe solo rumore.
        if len(gaps) < 200 or abs(min(gaps)) > 1000: total['skipped'] += 1; continue
        true = r.random() < .5
        scale = r.choice([2, 10, 100])
        c = Q(math.floor(min(gaps) * scale) - (r.random() < .3) if true else math.floor(min(gaps) * scale) + 1, scale)
        whole = ('>', u, ('+', v, C(c)) if c else v)
        source = f'\\forall x \\in {where}\\ ({condition(whole)})'
        path = work / f'b{a.seed}_{n}.tex'
        path.write_text('\\begin{enumerate}\n\\item $\\displaystyle ' + source + '$\n\\end{enumerate}\n')
        witness = next((x for x in points if truth(whole, x, False) is False), None)
        try:
            p = subprocess.run([a.binary, '--certificates', str(path.with_suffix('.cert')), path.name], capture_output=True, text=True, timeout=a.timeout, cwd=work)
        except subprocess.TimeoutExpired:
            total['timeout'] += 1; continue
        line = next((l.strip()[3:] for l in p.stdout.split('\n') if l.strip().startswith('1. ')), '')
        problem = ''
        if p.returncode < 0 or not line: problem = f'no answer, exit {p.returncode}'
        elif line.startswith('PROVED') and witness is not None: problem = f'proved, but false at x = {witness:.12f}'
        elif line.startswith('FALSE') and (m := re.search(r'counterexample x = (.*?)(?:;|$)', line)):
            try: x = endpoint(Reader(m[1]).sum(), 0, None)
            except (SyntaxError, IndexError, ValueError, KeyError, ArithmeticError, AttributeError, TypeError): x = None; total['unread'] += 1
            if x is not None and ((low is not None and not beyond(x, low, left)) or (high is not None and not beyond(high, x, right))): problem = f'the counterexample x = {m[1]} is outside the interval'
            elif x is not None and truth(whole, x, True): problem = f'the counterexample x = {m[1]} satisfies the inequality'
        mine = 'certificate oscillating-tails' in (path.with_suffix('.cert').read_text() if path.with_suffix('.cert').exists() else '')
        result = line.split()[0].rstrip(':').lower() if line else 'crash'
        total[f'{"false" if witness is not None else "true"} bound: {result if result in ("proved", "false") else "open"}{"" if mine or result not in ("proved", "false") else " (other method)"}'] += 1
        if problem: bad += 1; print(f'BUG {n} {source}\n    {line[:200]}\n    {problem}', flush=True)
        elif a.verbose: print(n, 'false' if witness is not None else 'true', '|', line[:70], '|', source, flush=True)
    print(json.dumps(dict(seed=a.seed, cases=a.cases, bugs=bad, **dict(sorted(total.items())))))
    return 1 if bad else 0


def forge(a):
    """Un'alterazione per volta di certificati accettati."""
    work, r, total, bad = pathlib.Path(a.work), random.Random(a.seed), collections.Counter(), 0
    stems = sorted(p for p in work.glob('s*_*.json'))
    if not stems: sys.exit('no certificates: run families first')
    for n in range(a.cases):
        note = r.choice(stems)
        info, lines = json.loads(note.read_text()), note.with_suffix('.cert').read_text().split('\n')
        while lines and not lines[0].startswith('certificate oscillating-tails'): lines.pop(0)
        if 'end' not in lines: continue
        lines = lines[:lines.index('end') + 1]
        kind = r.choice(['number', 'number', 'number', 'order', 'order', 'drop', 'twice', 'from', 'root', 'answer', 'answer', 'source', 'turn', 'factor', 'swap'])
        body = [i for i, l in enumerate(lines) if l.startswith('to ')]
        i, changed = r.choice(body), list(lines)
        words = changed[i].split()
        by = words.index('by')
        if kind == 'number': j = r.randrange(1, by); words[j] = str(int(words[j]) + r.choice([-1, 1, 2])); changed[i] = ' '.join(words)
        elif kind == 'order':
            end = words.index('root') if 'root' in words else len(words)
            words[r.randrange(by + 1, end)] = r.choice(['-', '0', '1', '2', 't']); changed[i] = ' '.join(words)
        elif kind == 'drop': del changed[i]
        elif kind == 'twice': changed.insert(i, changed[i])
        elif kind == 'swap' and len(body) > 1: j = r.choice(body); changed[i], changed[j] = changed[j], changed[i]
        elif kind == 'from':
            j = r.choice([j for j, l in enumerate(lines) if l.startswith('from ')]); changed[j] = f'from {max(0, int(lines[j].split()[1]) + r.choice([-1, 1, 2]))}'
        elif kind == 'root':
            rows = [j for j in body if ' root ' in lines[j]]
            if not rows: continue
            j = r.choice(rows); w = lines[j].split(); q = w.index('root') + 1 + r.randrange(2)
            w[q] = str(int(w[q]) + r.choice([-1, 1])); changed[j] = ' '.join(w)
        elif kind == 'turn': j = next(j for j, l in enumerate(lines) if l.startswith('turn ')); changed[j] = 'turn 1' if lines[j] == 'turn 2' else 'turn 2'
        elif kind == 'factor':
            j = r.choice([j for j, l in enumerate(lines) if l.startswith('factor ')]); del changed[j]
            f = next(j for j, l in enumerate(changed) if l.startswith('factors ')); changed[f] = f'factors {int(changed[f].split()[1]) - 1}'
        elif kind in ('answer', 'source'):
            j = next(j for j, l in enumerate(lines) if l.startswith(kind + ' '))
            text = bytes.fromhex(lines[j].split()[2]).decode()
            edits = [m for m in re.finditer(r'\d+|\\le|\\ge|<|>|\\sin|\\cos|\\land|\\lor| - | \+ ', text)]
            if not edits: continue   # \forall x \in \mathbb{R}: niente da alterare
            m = r.choice(edits); old = m.group()
            new = str(int(old) + 1) if old.isdigit() else {'\\le': '<', '\\ge': '>', '<': '\\le', '>': '\\ge', '\\sin': '\\cos', '\\cos': '\\sin', '\\land': '\\lor', '\\lor': '\\land', ' - ': ' + ', ' + ': ' - '}[old]
            text = text[:m.start()] + new + (' ' if new.startswith('\\') and text[m.end():m.end() + 1].isalpha() else '') + text[m.end():]
            changed[j] = f'{kind} {len(text.encode())} {text.encode().hex()}'
        if changed == lines: continue
        path = work / f'forged_{a.seed}.cert'
        path.write_text('\n'.join(changed) + '\n')
        p = subprocess.run([a.binary, str(path)], capture_output=True, text=True, timeout=a.timeout)
        accepted = ' 1 certificates accepted, 0 not' in p.stdout
        total[kind + (' accepted' if accepted else ' rejected')] += 1
        if p.returncode < 0: bad += 1; print(f'BUG crash {p.returncode} {kind} {note.name}')
        if not accepted: continue
        text = {w: bytes.fromhex(next(l for l in changed if l.startswith(w + ' ')).split()[2]).decode() for w in ('source', 'answer')}
        if kind in ('source', 'answer'):
            # Una sorgente diversa con la stessa risposta può essere equivalente, come
            # f^{2} \ne 0 e f^{3} \ne 0: la giudica una persona. Una risposta diversa no.
            label = 'SUSPECT' if kind == 'source' else 'BUG'
            bad += kind == 'answer'; keep = work / f'forged_{a.seed}_{n}.cert'; keep.write_text('\n'.join(changed) + '\n')
            print(f'{label} accepted with a changed {kind}: {text["source"]} => {text["answer"][:300]} ({keep.name})')
            continue
        domain = next((d for d in DOMAINS if d and d[0] == info['domain']), None)
        problems, _, _ = check(eval(info['condition'], {'Fraction': Q}), domain, text['answer'], n)
        if problems: bad += 1; print(f'BUG accepted and wrong ({kind}): {text["source"]} => {text["answer"][:300]}: {problems[0]}')
    print(json.dumps(dict(seed=a.seed, forged=sum(total.values()), bugs=bad, **dict(sorted(total.items())))))
    return 1 if bad else 0


def joined(answer):
    """Le risposte con due intervalli che si toccano in un punto escluso uniti."""
    pieces, out = answer.split(' \\lor '), []
    for i in range(len(pieces) - 1):
        left, right = re.fullmatch(r'(?:(.+) < )?x < (.+)', pieces[i]), re.fullmatch(r'(?:(.+) < x < (.+)|x > (.+))', pieces[i + 1])
        if not left or not right or left[2] != (right[1] or right[3]): continue
        low, high = left[1], right[2]
        one = f'{low} < x < {high}' if low and high else f'x > {low}' if low else f'x < {high}' if high else '\\forall x \\in \\mathbb{R}'
        if one[0] != '\\' or len(pieces) == 2: out.append(' \\lor '.join(pieces[:i] + [one] + pieces[i + 2:]))
    return out


def contacts(a):
    """Celle allargate attorno a ogni taglio, con la relazione resa stretta."""
    work, total, bad = pathlib.Path(a.work), collections.Counter(), 0
    more = [D(j) / 12 for j in range(-360, 361)] + [PI * j / 12 for j in range(-118, 119)]
    for note in sorted(work.glob('s*_*.json')):
        info, lines = json.loads(note.read_text()), note.with_suffix('.cert').read_text().split('\n')
        c = eval(info['condition'], {'Fraction': Q})
        if c[0] not in ('\\ge', '\\le', '>', '<', '\ne'): continue
        strict = ({'\\ge': '>', '\\le': '<'}.get(c[0], c[0]),) + c[1:]
        while lines and not lines[0].startswith('certificate oscillating-tails'): lines.pop(0)
        if 'end' not in lines: continue
        lines = lines[:lines.index('end') + 1]
        j = next(j for j, l in enumerate(lines) if l.startswith('source '))
        text = bytes.fromhex(lines[j].split()[2]).decode()
        if text.count(condition(c)) != 1: continue
        text = text.replace(condition(c), condition(strict))
        lines[j] = f'source {len(text.encode())} {text.encode().hex()}'
        j = next(j for j, l in enumerate(lines) if l.startswith('answer '))
        answer = bytes.fromhex(lines[j].split()[2]).decode()
        if '(r_' in answer: continue
        tried, answers = [], joined(answer) + [answer]
        for answer, (i, l) in itertools.product(answers, enumerate(lines)):
            if not l.startswith('to ') or not lines[i + 1].startswith('to '): continue
            # Le righe "cells n" e "arcs n" contano i tagli: ce n'è uno in meno.
            h = next(h for h in range(i, 0, -1) if lines[h].startswith(('cells ', 'arcs ')))
            head = lines[h].split(); head[1] = str(int(head[1]) - 1)
            for n in range(9):
                words = lines[i + 1].split(); by = words.index('by')
                end = words.index('root') if 'root' in words else len(words)
                words[by + 1:end] = [w if w == '-' else str(n) for w in words[by + 1:end]]
                lines[j] = f'answer {len(answer.encode())} {answer.encode().hex()}'
                tried.append(lines[:h] + [' '.join(head)] + lines[h + 1:i] + [' '.join(words)] + lines[i + 2:])
        if not tried: continue
        path = work / 'contacts.cert'
        path.write_text('\n'.join('\n'.join(t) for t in tried) + '\n')
        p = subprocess.run([a.binary, str(path)], capture_output=True, text=True, timeout=a.timeout * 10)
        rows = re.findall(r'^ *(\d+)\. (\w+)', p.stdout, re.M)
        if p.returncode < 0 or len(rows) != len(tried): bad += 1; print(f'BUG {note.name}: {len(tried)} certificates, {len(rows)} answers, exit {p.returncode}'); continue
        accepted = [int(n) - 1 for n, word in rows if word == 'ACCEPTED']
        total['widened'] += len(tried)
        domain = next((d for d in DOMAINS if d and d[0] == info['domain']), None)
        each = len(tried) // len(answers)
        for k, answer in enumerate(answers):
            own = [n for n in accepted if n // each == k]
            if not own: continue
            problems, _, _ = check(strict, domain, answer, 1, more)
            total['accepted, wrong' if problems else 'accepted, right'] += len(own)
            if problems:
                bad += 1; keep = work / f'contact_{note.stem}.cert'; keep.write_text('\n'.join(tried[own[0]]) + '\n')
                print(f'BUG accepted and wrong: {text} => {answer[:200]}: {problems[0]} ({keep.name})', flush=True)
    print(json.dumps(dict(bugs=bad, **total)))
    return 1 if bad else 0


def main():
    p = argparse.ArgumentParser(description='Independent oracle for oscillating tails (chapter 273).')
    p.add_argument('mode', choices=['families', 'statements', 'bounds', 'forge', 'contacts'])
    p.add_argument('binary')
    p.add_argument('work')
    p.add_argument('--seed', type=int, default=1)
    p.add_argument('--cases', type=int, default=60)
    p.add_argument('--jobs', type=int, default=1)
    p.add_argument('--timeout', type=float, default=120)
    p.add_argument('--verbose', action='store_true')
    a = p.parse_args()
    a.binary = str(pathlib.Path(a.binary).resolve())
    sys.exit({'families': families, 'statements': statements, 'bounds': bounds, 'forge': forge, 'contacts': contacts}[a.mode](a))


if __name__ == '__main__':
    main()
