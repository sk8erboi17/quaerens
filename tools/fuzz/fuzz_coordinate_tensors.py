"""Tensori in coordinate: identità, componenti e richieste contro un oracolo numerico.

Uso: python3 -I fuzz_coordinate_tensors.py <eseguibile> <verificatore> <seme> <quanti> <cartella>

Si estraggono a caso <quanti> geometrie: una metrica in due, tre o quattro
coordinate (potenze, esponenziali, seni, iperboliche, logaritmi, radici,
funzioni qualsiasi, termini misti), le condizioni che la rendono definita, e
dei tensori dati o qualsiasi. Per ognuna si scrivono:

  - un'identità del calcolo tensoriale (Bianchi, Ricci, compatibilità della
    metrica, derivate di Lie, divergenze) oppure una sua variante guasta: un
    segno, un coefficiente, due indici scambiati, \\partial al posto di
    \\nabla. Chi è vera e chi è falsa lo dice l'oracolo, non il generatore;
  - una richiesta (\\Gamma, Riemann, Ricci, lo scalare, una divergenza, un
    laplaciano), di cui si legge la risposta;
  - le componenti di quella risposta come uguaglianze, giuste e guaste.

Una geometria su quattro porta anche una curva x^{i}(t): le identità sono quelle
della derivata lungo la curva, le richieste chiedono velocità, accelerazione e
derivate di campi, e in più si scrive una disuguaglianza sul quadrato della
velocità, con un verso e una soglia a caso.

Un'altra su quattro porta delle coordinate nuove \\bar{x}^{i} = (...): le identità
sono le leggi di trasformazione (vettori, covettori, metrica, connessione,
derivate, curvatura) e i loro guasti, le richieste le matrici del cambio e le
componenti nel sistema nuovo. A volte la metrica è data in quel sistema.

Un terzo dei casi è per ogni dimensione, \\forall n \\in \\mathbb{N} con x^{i} = (x^{1},
\\dots, x^{n}) e nessuna metrica data: le stesse identità, dei prodotti di
tensori con gli indici accoppiati a caso e riscritti con le simmetrie, giuste e
sbagliate, e le conseguenze di un'ipotesi (curvatura costante, un campo di
Killing o parallelo, una forma chiusa, il segno di g). L'oracolo prova in
dimensione 1, 2, 3 e 4 con metriche a caso, di segnatura qualsiasi, che
soddisfano l'ipotesi.

L'oracolo non chiama il programma. Ogni scalare è uno sviluppo di Taylor
troncato in più variabili, con numeri in virgola mobile, in un punto a caso che
rispetta le condizioni; le funzioni e i tensori qualsiasi sono sviluppi con
coefficienti a caso. Da lì si calcolano \\Gamma, la curvatura e le derivate con
le formule dei libri, sommando su tutti gli indici. Lungo una curva ogni
scalare si compone con lo sviluppo di x^{i}(t), e resta uno sviluppo in t. Una
disuguaglianza si prova in molti valori di t. Un cambio di coordinate si
inverte come serie: x^{i} diventa uno sviluppo nelle \\bar{x}^{i}, ogni campo si
riscrive in quelle, e lì si derivano la metrica nuova e i campi. La matrice
inversa della jacobiana, che il programma usa, qui non compare.

  BUG      il programma dimostra un enunciato che in un punto è falso, dà per
           falso un enunciato che vale in tutti i punti provati, risponde con
           un valore sbagliato o dimentica una componente non nulla, oppure il
           verificatore accetta un certificato falsificato.
  SUSPECT  il programma dà per falsa una disuguaglianza che vale in tutti i
           valori di t provati, o una conseguenza che vale nelle geometrie
           provate, che sono solo alcune di quelle dell'ipotesi: si guarda a
           mano il punto della risposta.
  CRASH    il programma non risponde a una riga.

Alla fine si stampano i verdetti separati per verità secondo l'oracolo: è la
misura di quanto il metodo decide su problemi mai visti.
"""

import math
import random
import re
import subprocess
import sys
from collections import Counter
from fractions import Fraction
from itertools import product
from pathlib import Path

ORDER = 5  # Le derivate che servono: due covarianti della curvatura, e una di riserva.


# ----------------------------------------------------------------------------
# 1. Gli sviluppi di Taylor troncati
# ----------------------------------------------------------------------------

class Space:
    """Gli esponenti di grado <= ORDER in n variabili, e la tabella dei prodotti."""

    known = {}

    def __init__(self, n):
        self.n = n
        self.monomials = [e for e in product(range(ORDER + 1), repeat=n) if sum(e) <= ORDER]
        self.monomials.sort(key=lambda e: (sum(e), e))
        self.at = {e: i for i, e in enumerate(self.monomials)}
        self.pairs = []
        for i, a in enumerate(self.monomials):
            for j, b in enumerate(self.monomials):
                e = tuple(x + y for x, y in zip(a, b))
                if e in self.at:
                    self.pairs.append((i, j, self.at[e]))
        self.down = []
        for k in range(n):
            table = []
            for i, e in enumerate(self.monomials):
                if e[k]:
                    lower = tuple(x - (t == k) for t, x in enumerate(e))
                    table.append((i, self.at[lower], e[k]))
            self.down.append(table)

    @staticmethod
    def of(n):
        if n not in Space.known:
            Space.known[n] = Space(n)
        return Space.known[n]


class Jet:
    """Uno sviluppo: c[i] è il coefficiente del monomio i negli spostamenti dal punto."""

    __slots__ = ("s", "c")

    def __init__(self, s, c):
        self.s, self.c = s, c

    @staticmethod
    def number(s, v):
        c = [0.0] * len(s.monomials)
        c[0] = float(v)
        return Jet(s, c)

    def value(self):
        return self.c[0]

    def zero(self):
        return not any(self.c)

    def __add__(self, o):
        return Jet(self.s, [a + b for a, b in zip(self.c, o.c)])

    def __sub__(self, o):
        return Jet(self.s, [a - b for a, b in zip(self.c, o.c)])

    def scale(self, k):
        return Jet(self.s, [a * k for a in self.c])

    def __mul__(self, o):
        if self.zero() or o.zero():
            return Jet.number(self.s, 0)
        r = [0.0] * len(self.c)
        a, b = self.c, o.c
        for i, j, k in self.s.pairs:
            if a[i] and b[j]:
                r[k] += a[i] * b[j]
        return Jet(self.s, r)

    def derivative(self, k):
        r = [0.0] * len(self.c)
        for i, j, e in self.s.down[k]:
            r[j] = self.c[i] * e
        return Jet(self.s, r)

    def compose(self, taylor):
        """F(self), dove taylor sono i coefficienti di F in self.value()."""
        gap = Jet(self.s, [0.0] + self.c[1:])
        r = Jet.number(self.s, taylor[ORDER])
        for t in reversed(taylor[:ORDER]):
            r = r * gap + Jet.number(self.s, t)
        return r

    def power(self, p):
        """self^p con p reale; self deve essere positivo se p non è intero."""
        if float(p).is_integer() and p >= 0:
            r = Jet.number(self.s, 1)
            for _ in range(int(p)):
                r = r * self
            return r
        x = self.c[0]
        if x <= 0 and not float(p).is_integer():
            raise ValueError("a fractional power of a number that is not positive")
        t, k = [], 1.0
        for i in range(ORDER + 1):
            t.append(k * x ** (p - i))
            k *= (p - i) / (i + 1)
        return self.compose(t)

    def function(self, name):
        x = self.c[0]
        fact = [math.factorial(i) for i in range(ORDER + 1)]
        if name == "exp":
            return self.compose([math.exp(x) / f for f in fact])
        if name in ("sin", "cos"):
            shift = 0 if name == "sin" else 1
            wave = [math.sin(x), math.cos(x), -math.sin(x), -math.cos(x)]
            return self.compose([wave[(i + shift) % 4] / fact[i] for i in range(ORDER + 1)])
        if name in ("sinh", "cosh"):
            pair = [math.sinh(x), math.cosh(x)]
            return self.compose([pair[(i + (name == "cosh")) % 2] / fact[i] for i in range(ORDER + 1)])
        if name == "ln":
            return self.compose([math.log(x)] + [(-1) ** (i + 1) / (i * x ** i) for i in range(1, ORDER + 1)])
        if name == "sqrt":
            return self.power(0.5)
        raise ValueError(name)


# ----------------------------------------------------------------------------
# 2. Gli scalari: scritti in LaTeX e calcolati
# ----------------------------------------------------------------------------

def tex(q):
    q = Fraction(q)
    if q.denominator == 1:
        return str(q.numerator)
    return ("-" if q < 0 else "") + rf"\frac{{{abs(q.numerator)}}}{{{q.denominator}}}"


class Scalar:
    """Un'espressione: il testo, e una funzione che ne dà lo sviluppo in un mondo."""

    def __init__(self, text, jet, sum_like=False):
        self.text, self.jet, self.sum_like = text, jet, sum_like

    def grouped(self):
        return f"({self.text})" if self.sum_like else self.text


class World:
    """Un punto: i valori delle lettere e gli sviluppi delle funzioni e dei tensori."""

    def __init__(self, geometry, rng):
        self.g, self.rng = geometry, rng
        self.s = Space.of(len(geometry.coordinates))
        self.letters = {}
        for name, (low, high) in geometry.ranges.items():
            self.letters[name] = rng.uniform(low, high)
        self.jets, self.memory = {}, {}

    def letter(self, name):
        j = Jet.number(self.s, self.letters[name])
        if name in self.g.coordinates:
            k = self.g.coordinates.index(name)
            j.c[self.s.at[tuple(int(t == k) for t in range(self.s.n))]] = 1.0
        return j

    def function(self, name, arguments, positive):
        """Una funzione qualsiasi di alcune coordinate: uno sviluppo a caso."""
        if name not in self.jets:
            allowed = [self.g.coordinates.index(a) for a in arguments]
            c = []
            for e in self.s.monomials:
                free = all(not x or k in allowed for k, x in enumerate(e))
                c.append(self.rng.uniform(-1, 1) if free else 0.0)
            if positive:
                c[0] = self.rng.uniform(0.6, 2)
            self.jets[name] = Jet(self.s, c)
        return self.jets[name]


def number(q):
    return Scalar(tex(q), lambda w: Jet.number(w.s, Fraction(q)))


def letter(name):
    return Scalar(name, lambda w: w.letter(name))


def times(a, b):
    if b.text[0].isdigit():
        a, b = b, a
    return Scalar(f"{a.grouped()} {b.grouped()}", lambda w: a.jet(w) * b.jet(w))


def plus(a, b, sign=1):
    second = b.grouped() if sign < 0 else b.text
    return Scalar(f"{a.text} {'+' if sign > 0 else '-'} {second}", lambda w: a.jet(w) + b.jet(w).scale(sign), True)


def raised(a, p):
    """a^p; a è una lettera o una somma."""
    return Scalar(f"{a.grouped()}^{{{tex(p)}}}", lambda w: a.jet(w).power(float(p)))


def over(a, b):
    return Scalar(rf"\frac{{{a.text}}}{{{b.text}}}", lambda w: a.jet(w) * b.jet(w).power(-1))


def applied(name, a, square=False):
    simple = re.fullmatch(r"\d*\\?[a-z]+", a.text.replace(" ", ""))
    inside = " " + a.text if simple else f"({a.text})"
    if name == "exp":
        return Scalar(f"e^{{{a.text}}}", lambda w: a.jet(w).function("exp"))
    if name == "sqrt":
        return Scalar(rf"\sqrt{{{a.text}}}", lambda w: a.jet(w).function("sqrt"))
    text = rf"\{name}^{{2}}{inside}" if square else rf"\{name}{inside}"
    return Scalar(text, lambda w: a.jet(w).function(name).power(2 if square else 1))


def unknown(name, arguments, positive=False):
    return Scalar(f"{name}({', '.join(arguments)})", lambda w: w.function(name, arguments, positive))


# ----------------------------------------------------------------------------
# 3. Le geometrie
# ----------------------------------------------------------------------------

def rng_place(rng, count):
    """Un posto dopo le coordinate, che stanno per prime."""
    return rng.randint(1, count)


class Geometry:
    """Coordinate, condizioni, metrica, tensori dati e funzioni qualsiasi."""

    def __init__(self, rng):
        self.rng = rng
        n = rng.choice([2, 2, 2, 3, 3, 4])
        names = [["x", "y", "z"], ["u", "v", "w"], ["r", r"\theta", r"\varphi"]]
        self.coordinates = rng.sample(rng.choice(names), n) if n < 4 else ["t", "x", "y", "z"]
        self.ranges, self.conditions, self.parameters, self.functions = {}, [], [], []
        self.angle = None
        for c in self.coordinates:
            if c == r"\theta" and rng.random() < 0.7:
                self.angle = c
                self.ranges[c] = (0.4, 2.7)
                self.conditions.append(rf"0 < {c} < \pi")
            else:
                self.ranges[c] = (0.5, 1.9)
                self.conditions.append(rng.choice([f"{c} > 0", f"0 < {c}"]))
        if rng.random() < 0.4:
            a = rng.choice(["a", "b", "c"])
            self.parameters.append(a)
            self.ranges[a] = (0.5, 1.9)
            self.conditions.append(f"{a} > 0")
        self.metric = self.make_metric(n)
        self.given = {}
        self.curve = self.change = None

    def positive(self, simple=False):
        """Un'espressione positiva dove valgono le condizioni."""
        rng = self.rng
        x = letter(rng.choice(self.coordinates))
        kind = rng.randrange(6 if simple else 13)
        if kind == 0:
            return number(1)
        if kind == 1:
            return raised(x, rng.choice([2, 2, 1, 4, -2, -1]))
        if kind == 2:
            return applied("exp", times(number(rng.choice([2, 1, -1, -2, Fraction(1, 2)])), x)) if rng.random() < 0.6 else applied("exp", x)
        if kind == 3 and self.angle:
            return applied("sin", letter(self.angle), True)
        if kind == 4:
            return plus(raised(x, 2), number(rng.choice([1, 2])))
        if kind == 5 and self.parameters:
            return raised(letter(self.parameters[0]), 2)
        if kind == 6:
            return applied("cosh", x, True)
        if kind == 7:
            return applied("sinh", x, True)
        if kind == 8:
            p = rng.choice([Fraction(1, 2), Fraction(2, 3), Fraction(-2, 3), Fraction(4, 3), Fraction(3, 2)])
            return raised(x, p)
        if kind == 9 and len(self.functions) < 2:
            name = ["f", "h"][len(self.functions)]
            arguments = [x.text]
            if rng.random() < 0.3 and len(self.coordinates) > 1:
                arguments = rng.sample(self.coordinates, 2)
            self.functions.append((name, arguments))
            f = unknown(name, arguments, True)
            self.conditions.append(f"{f.text} > 0")
            return f
        if kind == 10:
            y = letter(rng.choice(self.coordinates))
            return raised(plus(x, y), rng.choice([1, 2, -2])) if y.text != x.text else x
        if kind == 11:
            return over(number(1), plus(raised(x, 2), number(1)))
        if kind == 12:
            return times(raised(x, 2), self.positive(True))
        return raised(x, 2)

    def make_metric(self, n):
        rng = self.rng
        g = [[None] * n for _ in range(n)]
        minus = 0 if n == 4 or rng.random() < 0.15 else -1
        shared = self.positive() if rng.random() < 0.25 else None
        for i in range(n):
            entry = shared if shared else self.positive(rng.random() < 0.5)
            g[i][i] = Scalar(f"-{entry.grouped()}", lambda w, e=entry: e.jet(w).scale(-1), True) if i == minus else entry
        if rng.random() < 0.25:
            i, j = rng.sample(range(n), 2)
            entry = rng.choice([number(1), number(Fraction(1, 2)), letter(rng.choice(self.coordinates))])
            g[i][j] = g[j][i] = entry
        return g

    def metric_text(self):
        """Tra le ipotesi: un elemento di linea, una tabella o una diagonale."""
        rng, n = self.rng, len(self.coordinates)
        names = "x^{i} = (" + ", ".join(self.coordinates) + ")"
        if self.change and self.change.metric:
            rows = [" & ".join("0" if e is None else e.text for e in row) for row in self.metric]
            return self.change.barred("g") + r"_{ij} = \begin{pmatrix} " + r" \\ ".join(rows) + r" \end{pmatrix}"
        diagonal = all(self.metric[i][j] is None for i in range(n) for j in range(n) if i != j)
        style = rng.randrange(3)
        if style == 0 or (style == 2 and not diagonal):
            terms = []
            for i in range(n):
                for j in range(i, n):
                    e = self.metric[i][j]
                    if e is None:
                        continue
                    body = e.text if i == j and e.sum_like and e.text.startswith("-") else e.grouped()
                    d = f"d {self.coordinates[i]}^{{2}}" if i == j else f"d {self.coordinates[i]} d {self.coordinates[j]}"
                    body = "" if body == "1" else body + " "
                    terms.append(("2 " if i != j else "") + (rf"\cdot {body}" if i != j and re.match(r"\d|\\frac\{\d+\}\{\d+\}", body) else body) + d)
            line = "ds^{2} = " + " + ".join(terms).replace("+ -", "- ")
            return names + r" \land " + line
        if style == 1:
            rows = [" & ".join("0" if e is None else e.text for e in row) for row in self.metric]
            return names + r" \land g_{ij} = \begin{pmatrix} " + r" \\ ".join(rows) + r" \end{pmatrix}"
        return names + r" \land g_{ij} = \operatorname{diag}(" + ", ".join(self.metric[i][i].text for i in range(n)) + ")"

    def statement(self, goal, declared=()):
        reals = ", ".join(self.coordinates + self.parameters)
        text = rf"\forall {reals} \in \mathbb{{R}}"
        for name, arguments in self.functions:
            space = r"\mathbb{R}" if len(arguments) == 1 else rf"\mathbb{{R}}^{{{len(arguments)}}}"
            text += rf"\ \forall {name} \in C^{{\infty}}({space})"
        parts = [self.metric_text()] + self.conditions
        self.rng.shuffle(parts)
        # Un tensore dato per componenti chiede le coordinate già dichiarate.
        if self.change:
            text_of_change = [self.change.text]
            if self.change.metric:
                text_of_change.insert(0, "x^{i} = (" + ", ".join(self.coordinates) + ")")
            parts = text_of_change + parts
        first = next(i for i, p in enumerate(parts) if p.startswith("x^"))
        parts = [parts[first]] + parts[:first] + parts[first + 1:]
        if self.curve:
            text = text.replace(reals, reals + ", " + self.curve.name, 1)
            parts.insert(rng_place(self.rng, len(parts)), self.curve.text)
            parts += self.curve.conditions
        return text + r"\ (" + r" \land ".join(parts + list(declared)) + r" \implies " + goal + ")"


# ----------------------------------------------------------------------------
# 4. Le espressioni tensoriali
# ----------------------------------------------------------------------------

class Tensors:
    """Le componenti in un punto: metrica, connessione, curvatura, campi."""

    def __init__(self, world):
        self.w, self.n = world, len(world.g.coordinates)
        n, s = self.n, world.s
        zero = Jet.number(s, 0)
        self.g = [[world.g.metric[i][j].jet(world) if world.g.metric[i][j] else zero for j in range(n)] for i in range(n)]
        self.up = self.invert(self.g)
        self.gamma_table, self.riemann_table = {}, {}

    def invert(self, g):
        """Gauss-Jordan sugli sviluppi, con il perno di valore più grande."""
        n, s = self.n, self.w.s
        a = [[g[i][j] for j in range(n)] + [Jet.number(s, i == j) for j in range(n)] for i in range(n)]
        for c in range(n):
            p = max(range(c, n), key=lambda r: abs(a[r][c].value()))
            if abs(a[p][c].value()) < 1e-3:
                raise ZeroDivisionError
            a[c], a[p] = a[p], a[c]
            k = a[c][c].power(-1)
            a[c] = [k * e for e in a[c]]
            for r in range(n):
                if r != c and not a[r][c].zero():
                    f = a[r][c]
                    a[r] = [x - f * y for x, y in zip(a[r], a[c])]
        return [row[n:] for row in a]

    def total(self, terms):
        r = Jet.number(self.w.s, 0)
        for t in terms:
            r = r + t
        return r

    def gamma(self, i, j, k):
        key = (i, min(j, k), max(j, k))
        if key not in self.gamma_table:
            g = self.g
            self.gamma_table[key] = self.total(
                self.up[i][m] * (g[m][j].derivative(k) + g[m][k].derivative(j) - g[j][k].derivative(m)) for m in range(self.n)).scale(0.5)
        return self.gamma_table[key]

    def riemann(self, i, j, k, l):
        """R^i_{jkl}."""
        key = (i, j, k, l)
        if key not in self.riemann_table:
            G = self.gamma
            self.riemann_table[key] = G(i, j, l).derivative(k) - G(i, j, k).derivative(l) + self.total(
                G(i, k, m) * G(m, j, l) - G(i, l, m) * G(m, j, k) for m in range(self.n))
        return self.riemann_table[key]

    def ricci(self, i, j):
        return self.total(self.riemann(k, i, k, j) for k in range(self.n))

    def base(self, name, values):
        """Le componenti nella posizione naturale, e quella posizione."""
        w = self.w
        if name == "g":
            return self.g[values[0]][values[1]], (0, 0)
        if name == r"\Gamma":
            return self.gamma(*values), (1, 0, 0)
        if name == "R" and len(values) == 4:
            return self.riemann(*values), (1, 0, 0, 0)
        if name == "R" and len(values) == 2:
            return self.ricci(*values), (0, 0)
        if name == "R":
            return self.total(self.up[i][j] * self.ricci(i, j) for i in range(self.n) for j in range(self.n)), ()
        if name == r"\delta":
            return Jet.number(w.s, values[0] == values[1]), (1, 0)
        if name == "x":
            return w.letter(w.g.coordinates[values[0]]), (1,)
        kind = w.g.given[name]
        if callable(kind):
            return kind(w, values)
        if isinstance(kind, list):
            return kind[values[0]].jet(w), (1,)
        # Un campo qualsiasi, con la sua simmetria: 1, -1 o 0.
        up, symmetry = kind
        key = tuple(values)
        sign = 1
        if symmetry and key[0] > key[1]:
            key, sign = (key[1], key[0]), symmetry
        if symmetry == -1 and key[0] == key[1]:
            return Jet.number(w.s, 0), up
        if (name, key) not in w.jets:
            w.jets[name, key] = Jet(w.s, [w.rng.uniform(-1, 1) for _ in w.s.monomials])
        return w.jets[name, key].scale(sign), up

    def tensor(self, name, slots, values):
        """La componente con gli indici in alto dove slots dice 1."""
        key = (name, tuple(slots), tuple(values))
        if key in self.w.memory:
            return self.w.memory[key]
        natural = self.base(name, [0] * len(values))[1] if values else ()
        wrong = [i for i in range(len(values)) if slots[i] != natural[i]]
        if not wrong:
            r = self.base(name, values)[0]
        else:
            i = wrong[0]
            table = self.up if slots[i] else self.g
            flipped = [u if t != i else 1 - u for t, u in enumerate(slots)]
            r = self.total(table[values[i]][m] * self.tensor(name, flipped, [v if t != i else m for t, v in enumerate(values)]) for m in range(self.n)
                           if not table[values[i]][m].zero())
        self.w.memory[key] = r
        return r


class Tree:
    """Un'espressione con indici. text è il LaTeX, free gli indici liberi con la
    posizione, value(t, e) la componente quando e dà un valore agli indici."""

    def __init__(self, text, slots, body, sum_like=False, factors=1):
        self.text, self.body, self.sum_like, self.factors = text, body, sum_like, factors
        seen = Counter(i for i, _ in slots)
        self.free = [(i, u) for i, u in slots if seen[i] == 1]
        self.bound = [i for i in seen if seen[i] == 2]

    def value(self, t, e):
        if not self.bound:
            return self.body(t, e)
        return t.total(self.body(t, {**e, **dict(zip(self.bound, v))}) for v in product(range(t.n), repeat=len(self.bound)))

    def grouped(self):
        return f"({self.text})" if self.sum_like else self.text

    def alone(self):
        """Il testo sotto una derivata, che prende un solo fattore."""
        return f"({self.text})" if self.sum_like or self.factors > 1 else self.text


def indices(slots):
    text, before = "", None
    for i, up in slots:
        if up != before:
            text += ("}" if before is not None else "") + ("{}" if before is not None else "") + ("^{" if up else "_{")
        text += i
        before = up
    return text + "}" if slots else ""


def T(name, *slots):
    """T("R", "^i", "_j", ...)."""
    s = [(x[1:], int(x[0] == "^")) for x in slots]
    return Tree(name + indices(s), s, lambda t, e: t.tensor(name, [u for _, u in s], [e[i] for i, _ in s]))


def mul(*f):
    slots = [x for a in f for x in a.free]

    def body(t, e):
        r = f[0].value(t, e)
        for a in f[1:]:
            r = r * a.value(t, e) if not r.zero() else r
        return r
    return Tree(" ".join(a.grouped() for a in f), slots, body, factors=len(f))


def add(*terms):
    """Una somma di (coefficiente, albero)."""
    text = ""
    for q, a in terms:
        q = Fraction(q)
        sign = ("-" if q < 0 else "") if not text else (" - " if q < 0 else " + ")
        text += sign + ("" if abs(q) == 1 else tex(abs(q)) + " ") + a.grouped()
    return Tree(text, terms[0][1].free, lambda t, e: t.total(a.value(t, e).scale(float(Fraction(q))) for q, a in terms), len(terms) > 1 or terms[0][0] < 0)


def slope(kind, slot, a):
    """\\nabla o \\partial di a rispetto a un indice."""
    k, up = slot[1:], int(slot[0] == "^")

    def along(t, e, d):
        r = a.value(t, e).derivative(d)
        for i, high in a.free if kind == r"\nabla" else ():
            for m in range(t.n):
                G = t.gamma(e[i], d, m) if high else t.gamma(m, d, e[i])
                if not G.zero():
                    r = r + (G * a.value(t, {**e, i: m})).scale(1 if high else -1)
        return r

    def body(t, e):
        if not up:
            return along(t, e, e[k])
        return t.total(t.up[e[k]][d] * along(t, e, d) for d in range(t.n) if not t.up[e[k]][d].zero())
    return Tree(kind + ("^{" if up else "_{") + k + "} " + a.alone(), [(k, up)] + a.free, body)


def D(slot, a):
    return slope(r"\nabla", slot, a)


def P(slot, a):
    return slope(r"\partial", slot, a)


def lie(name, a):
    def body(t, e):
        here = a.value(t, e)
        r = t.total(t.tensor(name, [1], [m]) * here.derivative(m) for m in range(t.n))
        for i, high in a.free:
            for m in range(t.n):
                moved = a.value(t, {**e, i: m})
                if high:
                    r = r - t.tensor(name, [1], [e[i]]).derivative(m) * moved
                else:
                    r = r + t.tensor(name, [1], [m]).derivative(e[i]) * moved
        return r
    return Tree(rf"\mathcal{{L}}_{{{name}}} {a.alone()}", a.free, body)


ZERO = Tree("0", [], lambda t, e: Jet.number(t.w.s, 0))


def scalar_field(g, rng):
    """Uno scalare: una funzione qualsiasi di due coordinate o un'espressione."""
    if isinstance(g, Every):
        return g.scalar("f")
    if len(g.functions) < 2 and rng.random() < 0.7:
        name = ["f", "h"][len(g.functions)]
        arguments = rng.sample(g.coordinates, min(2, len(g.coordinates)))
        g.functions.append((name, arguments))
        s = unknown(name, arguments)
    else:
        s = times(letter(rng.choice(g.coordinates)), letter(rng.choice(g.coordinates)))
    return Tree(s.text, [], lambda t, e: s.jet(t.w), " " in s.text and "(" not in s.text)


# ----------------------------------------------------------------------------
# 5. Le identità e i loro guasti
# ----------------------------------------------------------------------------

def identity(g, rng):
    """(ipotesi, sinistra, destra): un'identità, forse guasta."""
    pick = rng.randrange(17)
    fault = rng.choice(["none", "none", "none", "sign", "scale", "plain", "order"])
    s = -1 if fault == "sign" else 1
    k = 2 if fault == "scale" else 1
    N = P if fault == "plain" else D
    i, j, l, m = "i", "j", "k", "l"
    if fault == "order":
        l, m = m, l
    declared = []

    def field(name, slots, symmetry=0):
        g.given[name] = (tuple(int(x[0] == "^") for x in slots), symmetry)
        if symmetry:
            a, b = T(name, *slots), T(name, *slots[::-1])
            declared.append(f"{a.text} = {'-' if symmetry < 0 else ''}{b.text}")

    if pick == 0:
        return declared, N("_k", T("g", "_i", "_j")), ZERO
    if pick == 1:
        return declared, add((1, T("R", "_i", "_j", "_k", "_l")), (s, T("R", "_i", "_k", "_l", "_j")), (k, T("R", "_i", "_l", "_j", "_k"))), ZERO
    if pick == 2:
        left = T("R", "_i", "_j")
        return declared, left, add((s * k, T("R", "_j", "_i")))
    if pick == 3:
        return declared, N("_i", T("R", "^i", "_j")), add((Fraction(s, 2 * k), P("_j", T("R"))))
    if pick == 4:
        field("V", ["^i"])
        return declared, add((1, N("_k", N("_l", T("V", "^i")))), (-s, N("_l", N("_k", T("V", "^i"))))), add((k, mul(T("R", "^i", "_j", "_" + l, "_" + m), T("V", "^j"))))
    if pick == 5:
        field("W", ["_i"])
        return declared, add((1, N("_k", N("_l", T("W", "_j")))), (-s, N("_l", N("_k", T("W", "_j"))))), add((-k, mul(T("R", "^i", "_j", "_" + l, "_" + m), T("W", "_i"))))
    if pick == 6:
        field("V", ["^i"])
        return declared, lie("V", T("g", "_i", "_j")), add((1, N("_i", T("V", "_j"))), (s * k, N("_j", T("V", "_i"))))
    if pick == 7:
        field("W", ["_i"])
        return declared, add((1, N("_i", T("W", "_j"))), (-1, N("_j", T("W", "_i")))), add((k, P("_i", T("W", "_j"))), (-s, P("_j", T("W", "_i"))))
    if pick == 8:
        f = scalar_field(g, rng)
        return declared, N("_i", N("_j", f)), add((s * k, N("_j", N("_i", f))))
    if pick == 9:
        field("F", ["^i", "^j"], -s)
        return declared, N("_i", N("_j", T("F", "^i", "^j"))), ZERO
    if pick == 10:
        field("V", ["^i"])
        f = scalar_field(g, rng)
        return declared, N("_i", mul(f, T("V", "^i"))), add((1, mul(f, N("_i", T("V", "^i")))), (s * k, mul(T("V", "^i"), P("_i", f))))
    if pick == 11:
        return declared, T("R", "_i", "_j", "_k", "_l"), add((s * k, T("R", "_" + l, "_" + m, "_i", "_j")))
    if pick == 12 and isinstance(g, Every):
        return declared, T("R"), add((s * k, T("R", "^i", "_i")))
    if pick == 12:
        n = len(g.coordinates)
        return declared, T("R", "_i", "_j"), add((Fraction(s, n * k), mul(T("R"), T("g", "_i", "_j"))))
    if pick == 13:
        field("V", ["^i"])
        return declared, lie("V", T("V", "^i")), add((s - 1 + k - 1, T("V", "^i"))) if s < 0 or k > 1 else ZERO
    if pick == 14:
        field("V", ["^i"])
        field("U", ["^i"])
        return declared, lie("U", T("V", "^i")), add((1, mul(T("U", "^j"), N("_j", T("V", "^i")))), (-s * k, mul(T("V", "^j"), N("_j", T("U", "^i")))))
    if pick == 15:
        return declared, P("_k", T("g", "_i", "_j")), add((1, mul(T("g", "_l", "_j"), T(r"\Gamma", "^l", "_k", "_i"))), (s * k, mul(T("g", "_i", "_l"), T(r"\Gamma", "^l", "_k", "_j"))))
    field("S", ["_i", "_j"], 1)
    return declared, N("_k", T("S", "_i", "_j")), add((s * k, N("_k", T("S", "_j", "_i"))))


def request(g, rng):
    """(ipotesi, albero): una richiesta."""
    pick = rng.randrange(8)
    declared = []
    if pick == 0:
        return declared, T(r"\Gamma", "^i", "_j", "_k")
    if pick == 1:
        return declared, T("R", "_i", "_j", "_k", "_l")
    if pick == 2:
        return declared, T("R", "_i", "_j")
    if pick == 3:
        return declared, T("R")
    if pick == 4:
        f = scalar_field(g, rng)
        return declared, D("^i", D("_i", f))
    if pick == 5:
        return declared, T("R", "^i", "_j", "_k", "_l")
    # Un campo dato per componenti.
    entries = [rng.choice([letter(rng.choice(g.coordinates)), number(1), number(0), times(letter(g.coordinates[0]), letter(g.coordinates[-1]))]) for _ in g.coordinates]
    g.given["V"] = entries
    declared.append("V^{i} = (" + ", ".join(e.text for e in entries) + ")")
    return declared, D("_i", T("V", "^i")) if pick == 6 else D("_i", T("V", "_j"))


# ----------------------------------------------------------------------------
# 5b. Le curve
# ----------------------------------------------------------------------------

class Curve:
    """x^{i}(t): un'espressione in t per ogni coordinata, positiva dove le
    coordinate lo chiedono, e forse una condizione su t."""

    def __init__(self, g, rng):
        self.name = "s" if "t" in g.coordinates else rng.choice(["t", "t", "s"])
        t = letter(self.name)
        half_turn = Scalar(r"\frac{\pi}{2}", lambda w: Jet.number(w.s, math.pi / 2))
        self.entries = []
        for c in g.coordinates:
            if c == g.angle:
                self.entries.append(rng.choice([t, half_turn, times(number(2), t), over(t, number(2))]))
                continue
            choices = [t, raised(t, 2), raised(t, 3), number(rng.choice([1, 2, Fraction(1, 2)])), plus(times(number(2), t), number(1)),
                       plus(raised(t, 2), number(1)), applied("exp", t), over(number(1), t), applied("cosh", t), raised(plus(t, number(1)), 2),
                       applied("sqrt", plus(raised(t, 2), number(1))), raised(t, Fraction(1, 2))]
            if g.parameters:
                choices += [letter(g.parameters[0]), times(letter(g.parameters[0]), t)]
            self.entries.append(rng.choice(choices))
        self.text = rf"x^{{i}}({self.name}) = (" + ", ".join(e.text for e in self.entries) + ")"
        self.low, self.high, self.conditions = 0.3, 1.4, []
        pick = rng.randrange(4)
        if pick < 2:
            self.conditions = [f"{self.name} > 0"]
        elif pick == 2:
            self.high = 1.0
            self.conditions = [f"0 < {self.name} < 1"]


class Line:
    """Il mondo visto da un punto della curva: gli sviluppi sono in t."""

    def __init__(self, g, letters):
        self.g, self.s, self.letters = g, Space.of(1), letters

    def letter(self, name):
        j = Jet.number(self.s, self.letters[name])
        if name == self.g.curve.name:
            j.c[self.s.at[(1,)]] = 1.0
        return j


class Moving:
    """Le componenti lungo la curva, vicino a un valore di t."""

    def __init__(self, g, rng, at=None):
        curve = g.curve
        letters = {p: rng.uniform(*g.ranges[p]) for p in g.parameters}
        letters[curve.name] = rng.uniform(curve.low, curve.high) if at is None else at
        self.w, self.n = Line(g, letters), len(g.coordinates)
        self.path = [e.jet(self.w) for e in curve.entries]
        world = World(g, rng)
        for name in g.parameters:
            world.letters[name] = letters[name]
        for c, x in zip(g.coordinates, self.path):
            v = x.value()
            if v <= 1e-9 or (c == g.angle and v >= math.pi - 1e-9):
                raise ValueError("the curve leaves the domain")
            world.letters[c] = v
        for name, arguments in g.functions:
            world.function(name, arguments, f"{name}({', '.join(arguments)}) > 0" in g.conditions)
        self.base, self.memory = Tensors(world), {}
        self.steps = [Jet(self.w.s, [0.0] + x.c[1:]) for x in self.path]

    def compose(self, jet):
        """Lo sviluppo in t di uno scalare delle coordinate."""
        r = Jet.number(self.w.s, 0)
        for e, c in zip(jet.s.monomials, jet.c):
            if c:
                term = Jet.number(self.w.s, c)
                for k, p in enumerate(e):
                    for _ in range(p):
                        term = term * self.steps[k]
                r = r + term
        return r

    def total(self, terms):
        r = Jet.number(self.w.s, 0)
        for t in terms:
            r = r + t
        return r

    def tensor(self, name, slots, values):
        key = (name, tuple(slots), tuple(values))
        if key not in self.memory:
            self.memory[key] = self.compose(self.base.tensor(name, slots, values))
        return self.memory[key]

    def carry(self, i, m):
        """x'^{j} \\Gamma^{i}_{jm}."""
        return self.total(self.path[j].derivative(0) * self.tensor(r"\Gamma", [1, 0, 0], [i, j, m]) for j in range(self.n))


def on(a):
    """Un'espressione delle coordinate, presa sulla curva."""
    return Tree(a.text, a.free, lambda t, e: t.compose(a.value(t.base, e)), a.sum_like, a.factors)


def speed(i, name, order=1):
    power = "" if order == 1 else "^{2}"
    under = f"d{name}" + power
    return Tree(rf"\frac{{d{power} x^{{{i}}}}}{{{under}}}", [(i, 1)], lambda t, e: t.path[e[i]].derivative(0) if order == 1 else t.path[e[i]].derivative(0).derivative(0))


def transport(a, t, e):
    """La derivata assoluta della componente e di a."""
    r = a.value(t, e).derivative(0)
    for i, high in a.free:
        for m in range(t.n):
            moved = a.value(t, {**e, i: m})
            r = r + t.carry(e[i], m) * moved if high else r - t.carry(m, e[i]) * moved
    return r


def absolute(a, name, plain=False):
    """\\frac{D}{dt} a, o \\frac{d}{dt} a."""
    d = "d" if plain else "D"
    text = rf"\frac{{{d} {a.text}}}{{d{name}}}" if a.factors == 1 and not a.sum_like and re.fullmatch(r"[A-Z][\^_{}a-z]*", a.text) else rf"\frac{{{d}}}{{d{name}}} ({a.text})"
    return Tree(text, a.free, lambda t, e: a.value(t, e).derivative(0) if plain else transport(a, t, e))


def acceleration(i, name):
    v = speed(i, name)
    return Tree(rf"\frac{{D^{{2}} x^{{{i}}}}}{{d{name}^{{2}}}}", [(i, 1)], lambda t, e: transport(v, t, e))


def square(name, i="i", j="j"):
    return mul(T("g", "_" + i, "_" + j), speed(i, name), speed(j, name))


def curve_identity(g, rng):
    """(ipotesi, sinistra, destra) lungo la curva, forse guasta."""
    t, pick = g.curve.name, rng.randrange(8)
    fault = rng.choice(["none", "none", "none", "sign", "scale", "plain"])
    s, k = -1 if fault == "sign" else 1, 2 if fault == "scale" else 1
    plain = fault == "plain"

    def field(name, slot):
        g.given[name] = ((int(slot[0] == "^"),), 0)
        return T(name, slot)
    if pick == 0:
        return [], acceleration("i", t), add((1, speed("i", t, 2)), (s * k, mul(T(r"\Gamma", "^i", "_j", "_k"), speed("j", t), speed("k", t))))
    if pick == 1:
        return [], absolute(field("V", "^i"), t, plain), add((s * k, mul(on(D("_j", T("V", "^i"))), speed("j", t))))
    if pick == 2:
        return [], absolute(field("W", "_i"), t, plain), add((s * k, mul(on(D("_j", T("W", "_i"))), speed("j", t))))
    if pick == 3:
        V, U = field("V", "^i"), field("U", "^i")
        U = T("U", "^j")
        right = add((1, mul(T("g", "_i", "_j"), absolute(V, t, plain), U)), (s * k, mul(T("g", "_i", "_j"), V, absolute(U, t, plain))))
        return [], absolute(mul(T("g", "_i", "_j"), V, U), t, True), right
    if pick == 4:
        return [], absolute(square(t), t, True), add((2 * s * k, mul(T("g", "_i", "_j"), speed("i", t), speed("j", t, 2) if plain else acceleration("j", t))))
    if pick == 5:
        f = scalar_field(g, rng)
        return [], absolute(on(f), t, True), add((s * k, mul(on(P("_i", f)), speed("i", t))))
    if pick == 6:
        V, W = field("V", "^i"), field("W", "_i")
        return [], absolute(mul(V, W), t, True), add((1, mul(absolute(V, t, plain), W)), (s * k, mul(V, absolute(W, t, plain))))
    V = field("V", "^i")
    f = scalar_field(g, rng)
    return [], absolute(mul(on(f), V), t), add((1, mul(on(f), absolute(V, t, plain))), (s * k, mul(absolute(on(f), t, True), V)))


def curve_request(g, rng):
    t, pick = g.curve.name, rng.randrange(4)
    if pick == 0:
        return [], square(t)
    if pick == 1:
        return [], acceleration("i", t)
    if pick == 2:
        return [], speed("i", t)
    entries = [rng.choice([letter(rng.choice(g.coordinates)), number(1), number(0), times(letter(g.coordinates[0]), letter(g.coordinates[-1]))]) for _ in g.coordinates]
    g.given["V"] = entries
    return ["V^{i} = (" + ", ".join(e.text for e in entries) + ")"], absolute(T("V", "^i"), t)


def inequality(g, rng):
    """(sinistra, relazione, soglia)."""
    relation = rng.choice(["<", ">", ">", r"\le", r"\ge", r"\ne"])
    return square(g.curve.name), relation, rng.choice([0, 0, 0, 1, -1, Fraction(1, 2)])


HOLDS = {"<": lambda x: x < 0, ">": lambda x: x > 0, r"\le": lambda x: x <= 0, r"\ge": lambda x: x >= 0, r"\ne": lambda x: x != 0}


def broken_at(g, left, relation, bound, seed):
    """Un valore di t in cui la disuguaglianza è falsa con sicurezza, se c'è."""
    rng = random.Random(seed)
    low, high = (0.0, 4.0) if g.curve.conditions else (-3.0, 4.0)
    if g.curve.high == 1.0:
        high = 1.0
    zeros, others = [], 0
    for k in range(400):
        at = low + (high - low) * (k + 0.5) / 400 if k % 2 else rng.uniform(low, high)
        try:
            gap = left.value(Moving(g, rng, at), {}).value() - float(bound)
        except (ZeroDivisionError, ValueError, OverflowError):
            continue
        if gap == 0.0:
            zeros.append(at)
        else:
            others += 1
        if abs(gap) > 1e-7 and not HOLDS[relation](gap):
            return at
    # Uno zero solo può essere un arrotondamento, uno zero dappertutto no.
    return zeros[0] if zeros and not others and not HOLDS[relation](0) else None


# ----------------------------------------------------------------------------
# 5c. I cambi di coordinate
# ----------------------------------------------------------------------------

class Change:
    """Le coordinate nuove: un'espressione delle vecchie per ognuna. numbered
    sono le lettere degli indici nuovi, che nelle risposte sono numeri; metric
    dice che la metrica è data nel sistema nuovo."""

    def __init__(self, g, rng):
        self.accent = rng.choice([r"\bar", r"\bar", r"\tilde", r"\hat"])
        self.numbered, self.metric = set(), rng.random() < 0.3
        c = [letter(x) for x in g.coordinates]
        kind = rng.randrange(8)
        a, b = c[0], c[1]
        q = number(rng.choice([2, 3, Fraction(1, 2)]))
        if kind == 0 and g.angle and g.angle != g.coordinates[0]:
            t = letter(g.angle)
            new = [times(a, applied("cos", t)), times(a, applied("sin", t))] + [x for x in c[1:] if x.text != g.angle]
        elif kind == 1:
            new = [plus(a, raised(b, 2)), b] + c[2:]
        elif kind == 2:
            new = [times(a, b), raised(b, 2)] + c[2:]
        elif kind == 3:
            new = [applied("exp", plus(a, b)), applied("exp", plus(a, b, -1))] + c[2:]
        elif kind == 4:
            new = [b, plus(times(q, a), raised(b, 3))] + c[2:]
        elif kind == 5:
            new = [applied("ln", a), over(b, a)] + c[2:]
        elif kind == 6:
            new = [plus(a, times(q, b), rng.choice([1, -1])), plus(raised(a, 2), b)] + c[2:]   # può non essere invertibile
        else:
            m = letter(g.parameters[0]) if g.parameters else q
            new = [times(m, a), plus(b, times(m, a))] + c[2:]
        if len(c) == 3 and rng.random() < 0.5:
            new[2] = plus(new[2], raised(a, 2)) if rng.random() < 0.5 else over(number(1), new[2])
        rng.shuffle(new)
        self.entries = new
        self.text = self.barred("x") + "^{i} = (" + ", ".join(e.text for e in new) + ")"

    def barred(self, name):
        return f"{self.accent}{{{name}}}"


class Powers:
    """I monomi di n sviluppi senza termine noto: comporre è sommarli."""

    def __init__(self, steps):
        s = steps[0].s
        self.s, self.table = s, [Jet.number(s, 1)]
        for e in s.monomials[1:]:
            k = next(k for k, p in enumerate(e) if p)
            lower = tuple(p - (t == k) for t, p in enumerate(e))
            self.table.append(self.table[s.at[lower]] * steps[k])

    def compose(self, jet):
        r = [0.0] * len(jet.c)
        for c, term in zip(jet.c, self.table):
            if c:
                r = [x + c * y for x, y in zip(r, term.c)]
        return Jet(self.s, r)


class Renewed(Tensors):
    """Le componenti nel sistema nuovo. Ogni sviluppo è nelle \\bar{x}^{i}."""

    def __init__(self, base):
        self.base_tensors, self.w, self.n = base, base.w, base.n
        n, s = base.n, base.w.s
        self.forward = [e.jet(base.w) for e in base.w.g.change.entries]
        steps = [Jet(s, [0.0] + x.c[1:]) for x in self.forward]
        slope = self.invert([[x.derivative(k) for k in range(n)] for x in steps])
        a = [[e.value() for e in row] for row in slope]
        # u = A^{-1}(w - N(u)), dove N sono i termini di grado almeno due.
        unit = [Jet(s, [1.0 if m == tuple(int(t == k) for t in range(n)) else 0.0 for m in s.monomials]) for k in range(n)]
        curved = [Jet(s, [c if sum(m) > 1 else 0.0 for m, c in zip(s.monomials, x.c)]) for x in steps]
        u = [self.total(unit[j].scale(a[i][j]) for j in range(n)) for i in range(n)]
        for _ in range(ORDER):
            table = Powers(u)
            rest = [unit[j] - table.compose(curved[j]) for j in range(n)]
            u = [self.total(rest[j].scale(a[i][j]) for j in range(n)) for i in range(n)]
        self.path, self.to_new, self.to_old = u, Powers(u), Powers(steps)
        self.memory = {}
        if base.w.g.change.metric:
            given, down = base.g, [[x.derivative(k) for k in range(n)] for x in self.forward]
            base.g = [[self.total(down[r][i] * down[t][j] * given[r][t] for r in range(n) for t in range(n)) for j in range(n)] for i in range(n)]
            base.up = base.invert(base.g)
        self.g = [[self.law("g", [0, 0], [i, j]) for j in range(n)] for i in range(n)]
        self.up = self.invert(self.g)
        self.gamma_table, self.riemann_table = {}, {}

    def law(self, name, slots, values):
        """La legge dei tensori, con le derivate delle due serie."""
        r = []
        for at in product(range(self.n), repeat=len(slots)):
            term = self.to_new.compose(self.base_tensors.tensor(name, slots, list(at)))
            for up, v, m in zip(slots, values, at):
                term = term * (self.to_new.compose(self.forward[v].derivative(m)) if up else self.path[m].derivative(v))
            r.append(term)
        return self.total(r)

    def tensor(self, name, slots, values):
        key = (name, tuple(slots), tuple(values))
        if key not in self.memory:
            if name == r"\Gamma":
                self.memory[key] = self.gamma(*values)
            elif name == "R" and values and sum(slots) == (len(values) == 4):
                self.memory[key] = self.riemann(*values) if len(values) == 4 else self.ricci(*values)
            elif name == "R" and not values:
                self.memory[key] = self.total(self.up[i][j] * self.ricci(i, j) for i in range(self.n) for j in range(self.n))
            elif name == "g" and not sum(slots):
                self.memory[key] = self.g[values[0]][values[1]]
            else:
                self.memory[key] = self.law(name, slots, values)
        return self.memory[key]


class Pair(Tensors):
    """Un punto visto nei due sistemi: gli sviluppi restano nelle x^{i}."""

    def __init__(self, world):
        super().__init__(world)
        self.new = Renewed(self)


def new_tensor(g, name, *slots):
    """Il tensore name con l'accento."""
    s = [(x[1:], int(x[0] == "^")) for x in slots]
    g.change.numbered |= {i for i, _ in s}
    return Tree(g.change.barred(name) + indices(s), s, lambda t, e: t.new.to_old.compose(t.new.tensor(name, [u for _, u in s], [e[i] for i, _ in s])))


def forth(g, i, *down):
    """\\frac{\\partial \\bar{x}^{i}}{\\partial x^{j}}, anche seconda."""
    g.change.numbered.add(i)
    order = "" if len(down) == 1 else "^{2}"

    def body(t, e):
        r = t.new.forward[e[i]]
        for j in down:
            r = r.derivative(e[j])
        return r
    return Tree(rf"\frac{{\partial{order} {g.change.barred('x')}^{{{i}}}}}{{" + " ".join(rf"\partial x^{{{j}}}" for j in down) + "}", [(i, 1)] + [(j, 0) for j in down], body)


def back(g, i, *down):
    """\\frac{\\partial x^{i}}{\\partial \\bar{x}^{j}}, anche seconda."""
    g.change.numbered |= set(down)
    order = "" if len(down) == 1 else "^{2}"

    def body(t, e):
        r = t.new.path[e[i]]
        for j in down:
            r = r.derivative(e[j])
        return t.new.to_old.compose(r)
    return Tree(rf"\frac{{\partial{order} x^{{{i}}}}}{{" + " ".join(rf"\partial {g.change.barred('x')}^{{{j}}}" for j in down) + "}", [(i, 1)] + [(j, 0) for j in down], body)


def new_slope(g, a, k, covariant=False):
    """\\frac{\\partial a}{\\partial \\bar{x}^{k}}, o la derivata covariante a_{;k} nel
    sistema nuovo."""
    g.change.numbered.add(k)

    def body(t, e):
        r = t.new.to_new.compose(a.value(t, e)).derivative(e[k])
        for i, high in a.free if covariant else ():
            for m in range(t.n):
                G = t.new.gamma(e[i], e[k], m) if high else t.new.gamma(m, e[k], e[i])
                r = r + (G * t.new.to_new.compose(a.value(t, {**e, i: m}))).scale(1 if high else -1)
        return t.new.to_old.compose(r)
    # L'indice della derivata è scritto dopo quelli di a.
    text = a.text + f"{{}}_{{;{k}}}" if covariant else rf"\frac{{\partial {a.text}}}{{\partial {g.change.barred('x')}^{{{k}}}}}"
    return Tree(text, a.free + [(k, 0)], body)


def change_identity(g, rng):
    """(ipotesi, sinistra, destra): una legge di trasformazione, forse guasta."""
    pick = rng.randrange(13)
    fault = rng.choice(["none", "none", "none", "sign", "scale", "plain", "order"])
    s, k = -1 if fault == "sign" else 1, 2 if fault == "scale" else 1
    J = (lambda i, r: back(g, i, r)) if fault == "order" else (lambda i, r: forth(g, i, r))
    K = (lambda r, i: forth(g, r, i)) if fault == "order" else (lambda r, i: back(g, r, i))
    new = lambda name, *slots: new_tensor(g, name, *slots)

    def field(name, slots, symmetry=0):
        g.given[name] = (tuple(int(x[0] == "^") for x in slots), symmetry)

    if pick == 0:
        field("V", ["^i"])
        return [], new("V", "^i"), add((s * k, mul(J("i", "p"), T("V", "^p"))))
    if pick == 1:
        field("W", ["_i"])
        return [], new("W", "_i"), add((s * k, mul(K("p", "i"), T("W", "_p"))))
    if pick == 2:
        field("F", ["^i", "_j"])
        return [], new("F", "^i", "_j"), add((s * k, mul(J("i", "p"), K("q", "j"), T("F", "^p", "_q"))))
    if pick == 3:
        return [], new("g", "_i", "_j"), add((s * k, mul(K("p", "i"), K("q", "j"), T("g", "_p", "_q"))))
    if pick == 4:
        first = mul(T(r"\Gamma", "^p", "_q", "_m"), forth(g, "i", "p"), back(g, "q", "j"), back(g, "m", "k"))
        second = mul(back(g, "p", "j", "k"), forth(g, "i", "p"))
        return [], new(r"\Gamma", "^i", "_j", "_k"), first if fault == "plain" else add((1, first), (s * k, second))
    if pick == 5:
        field("V", ["^i"])
        first = mul(P("_q", T("V", "^p")), forth(g, "i", "p"), back(g, "q", "j"))
        second = mul(T("V", "^p"), forth(g, "i", "p", "q"), back(g, "q", "j"))
        return [], new_slope(g, new("V", "^i"), "j"), first if fault == "plain" else add((1, first), (s * k, second))
    if pick == 6:
        field("V", ["^i"])
        return [], new_slope(g, new("V", "^i"), "j", True), add((s * k, mul(J("i", "p"), K("q", "j"), (P if fault == "plain" else D)("_q", T("V", "^p")))))
    if pick == 7:
        return [], new("R"), add((s * k, T("R")))
    if pick == 8:
        return [], new("R", "_i", "_j"), add((s * k, mul(K("p", "i"), K("q", "j"), T("R", "_p", "_q"))))
    if pick == 9:
        g.change.numbered |= {"i", "j"}
        return [], mul(forth(g, "i", "p"), back(g, "p", "j")), add((s * k, T(r"\delta", "^i", "_j")))
    if pick == 10:
        field("V", ["^i"])
        field("W", ["_i"])
        return [], mul(new("V", "^i"), new("W", "_i")), add((s * k, mul(T("V", "^i"), T("W", "_i"))))
    if pick == 11:
        f = scalar_field(g, rng)
        return [], new_slope(g, f, "j"), add((s * k, mul(P("_p", f), K("p", "j"))))
    field("W", ["_i"])
    first = add((1, new_slope(g, new("W", "_i"), "j")), (-s, new_slope(g, new("W", "_j"), "i")))
    return [], first, add((k, mul(back(g, "p", "i"), back(g, "q", "j"), P("_q", T("W", "_p")))), (-1, mul(back(g, "p", "i"), back(g, "q", "j"), P("_p", T("W", "_q")))))


def change_request(g, rng):
    pick = rng.randrange(7)
    if pick == 0:
        return [], forth(g, "i", "j")
    if pick == 1:
        return [], back(g, "i", "j")
    if pick == 2:
        return [], new_tensor(g, "g", "_i", "_j")
    if pick == 3:
        return [], new_tensor(g, r"\Gamma", "^i", "_j", "_k")
    if pick == 4:
        return [], T("g", "_i", "_j") if g.change.metric else back(g, "i", "j", "k")
    entries = [rng.choice([letter(rng.choice(g.coordinates)), number(1), number(0), times(letter(g.coordinates[0]), letter(g.coordinates[-1]))]) for _ in g.coordinates]
    g.given["V"] = entries
    declared = ["V^{i} = (" + ", ".join(e.text for e in entries) + ")"]
    V = new_tensor(g, "V", "^i")
    return declared, V if pick == 5 else new_slope(g, V, "j")


# ----------------------------------------------------------------------------
# 6. La lettura delle risposte
# ----------------------------------------------------------------------------

class Reader:
    """Calcola nel punto un'espressione scritta dal programma."""

    TOKEN = re.compile(r"\s*(\\[a-zA-Z]+|\\ |\d+|[a-zA-Z]|.)")

    def __init__(self, text, tensors):
        self.t, self.w = tensors, tensors.w
        self.items = [m.group(1) for m in self.TOKEN.finditer(text) if m.group(1) not in ("\\ ", " ")]
        self.at = 0

    def peek(self):
        return self.items[self.at] if self.at < len(self.items) else ""

    def take(self, x=None):
        item = self.peek()
        if x is not None and item != x:
            raise ValueError(f"expected {x}, found {item}")
        self.at += 1
        return item

    def sum(self):
        sign = 1
        if self.peek() in ("-", "+"):
            sign = -1 if self.take() == "-" else 1
        r = self.product().scale(sign)
        while self.peek() in ("+", "-"):
            sign = -1 if self.take() == "-" else 1
            r = r + self.product().scale(sign)
        return r

    def product(self):
        r = self.factor()
        while self.peek() and self.peek() not in ("+", "-", "}", ")", ",", "="):
            if self.peek() == r"\cdot":
                self.take()
            r = r * self.factor()
        return r

    def group(self):
        if self.peek() == "{":
            self.take()
            r = self.sum()
            self.take("}")
            return r
        return Jet.number(self.w.s, int(self.take()))

    def exponent(self):
        if self.peek() != "^":
            return 1.0
        self.take()
        return self.group().value()

    def slots(self):
        slots = []
        while self.peek() in ("^", "_", "{"):
            if self.peek() == "{":
                self.take()
                self.take("}")
                continue
            up = int(self.take() == "^")
            self.take("{")
            while self.peek() != "}":
                slots.append((self.w.g.coordinates.index(self.take()), up))
            self.take("}")
        return slots

    def factor(self):
        item = self.peek()
        w = self.w
        if item == "(":
            self.take()
            r = self.sum()
            self.take(")")
        elif item.isdigit():
            r = Jet.number(w.s, int(self.take()))
        elif item == r"\frac":
            self.take()
            top = self.group()
            return top * self.group().power(-1)
        elif item == r"\sqrt":
            self.take()
            r = self.group().function("sqrt")
        elif item == r"\pi":
            self.take()
            r = Jet.number(w.s, math.pi)
        elif item == r"\partial":
            self.take()
            k = self.slots()[0][0]
            return self.factor().derivative(k)
        elif item[1:] in ("sin", "cos", "sinh", "cosh", "ln"):
            self.take()
            p = self.exponent()
            if self.peek() == "(":
                r = self.factor()
            else:
                r = Jet.number(w.s, int(self.take())) if self.peek().isdigit() else Jet.number(w.s, 1)
                r = r * w.letter(self.take())
            return r.function(item[1:]).power(p)
        elif item == "e":
            self.take()
            self.take("^")
            return self.group().function("exp")
        elif item in w.letters:
            r = w.letter(self.take())
        elif any(item == f for f, _ in w.g.functions):
            name = self.take()
            marks = 0
            while self.peek() == "'":
                self.take()
                marks += 1
            r = w.function(name, dict(w.g.functions)[name], False)
            self.take("(")
            arguments = []
            while self.peek() != ")":
                x = self.take()
                if x != ",":
                    arguments.append(x)
            self.take(")")
            if arguments != dict(w.g.functions)[name]:
                raise ValueError("the arguments of a function changed")
            for _ in range(marks):
                r = r.derivative(w.g.coordinates.index(arguments[0]))
        elif item in w.g.given:
            self.take()
            slots = self.slots()
            r = self.t.tensor(item, [u for _, u in slots], [v for v, _ in slots])
        else:
            raise ValueError(f"unknown {item}")
        return r.power(self.exponent()) if self.peek() == "^" else r


def split_answer(text):
    """Le parti separate da virgole fuori dalle parentesi."""
    parts, depth, now = [], 0, ""
    for c in text:
        depth += (c in "({") - (c in ")}")
        if c == "," and not depth:
            parts.append(now)
            now = ""
        else:
            now += c
    return [re.sub(r"^\\ ", "", p).strip() for p in parts + [now]]


# ----------------------------------------------------------------------------
# 7. Gli enunciati per ogni dimensione
# ----------------------------------------------------------------------------

class Every:
    """Un enunciato per ogni n: i nomi che usa, e l'ipotesi hypothesis che le
    geometrie di prova devono soddisfare."""

    curve = change = None

    def __init__(self, rng):
        self.rng, self.functions, self.given, self.conditions, self.letters = rng, [], {}, [], []
        self.hypothesis = rng.choice(["none"] * 5 + ["curvature", "killing", "parallel", "closed", "volume"])
        self.sign = rng.choice([1, -1])

    def scalar(self, name):
        if (name, []) not in self.functions:
            self.functions.append((name, []))
        return Tree(name, [], lambda t, e: t.w.function(name, t.w.g.coordinates, False))

    def constant(self, name):
        if name not in self.letters:
            self.letters.append(name)
        return Tree(name, [], lambda t, e: Jet.number(t.w.s, t.w.letters[name]))

    def statement(self, goal, declared=()):
        text = r"\forall n \in \mathbb{N}"
        for name in self.letters:
            text += rf"\ \forall {name} \in \mathbb{{R}}"
        for name, _ in self.functions:
            text += rf"\ \forall {name} \in C^{{\infty}}(\mathbb{{R}}^{{n}})"
        parts = [r"x^{i} = (x^{1}, \dots, x^{n})"] + self.conditions + list(declared)
        return text + r"\ (" + r" \land ".join(parts) + r" \implies " + goal + ")"


class Sample:
    """La stessa ipotesi in dimensione n: coordinate, metrica e campi a caso."""

    curve = change = None

    def __init__(self, every, n, rng):
        self.coordinates = [f"x{k}" for k in range(1, n + 1)]
        self.functions, self.given, self.metric, self.n, self.rng = every.functions, dict(every.given), None, n, rng
        self.ranges = {c: (-0.6, 0.6) for c in self.coordinates}
        self.ranges.update({k: (0.4, 1.4) for k in every.letters})
        self.signs = [rng.choice([1, 1, -1]) for _ in range(n)]
        if every.hypothesis == "volume" and math.prod(self.signs) != every.sign:
            self.signs[0] = -self.signs[0]

    def world(self, every):
        w = World(self, self.rng)
        s, n, rng = w.s, self.n, self.rng
        x = [w.letter(c) for c in self.coordinates]
        square = Jet.number(s, 0)
        for k in range(n):
            square = square + (x[k] * x[k]).scale(self.signs[k])
        zero = Jet.number(s, 0)
        first = 1 if every.hypothesis == "parallel" else 0

        def free(i, j):
            """Una componente a caso, vicina a quella diagonale."""
            if i < first or j < first:
                return Jet.number(s, self.signs[i] if i == j else 0)
            c = [rng.uniform(-0.6, 0.6) if not first or not e[0] else 0.0 for e in s.monomials]
            c[0] = self.signs[i] * rng.uniform(1.5, 2.5) if i == j else rng.uniform(-0.3, 0.3)
            return Jet(s, c)
        if every.hypothesis == "curvature":
            conformal = (Jet.number(s, 1) + square.scale(w.letters["K"] / 4)).power(-2)
        elif every.hypothesis == "killing":
            conformal = Jet.number(s, 1) + square.scale(rng.uniform(-0.3, 0.3)) + (square * square).scale(rng.uniform(-0.3, 0.3))
        else:
            conformal = None
        table = [[None] * n for _ in range(n)]
        for i in range(n):
            for j in range(i, n):
                jet = free(i, j) if conformal is None else conformal.scale(self.signs[i]) if i == j else zero
                table[i][j] = table[j][i] = Scalar("", lambda w, jet=jet: jet)
        self.metric = table
        if every.hypothesis == "killing":
            # Una rotazione, che conserva \eta_{ij} x^{i} x^{j}.
            a = [[rng.uniform(-1, 1) for _ in range(n)] for _ in range(n)]
            v = []
            for i in range(n):
                r = zero
                for j in range(n):
                    r = r + x[j].scale(self.signs[i] * (a[i][j] - a[j][i]))
                v.append(Scalar("", lambda w, r=r: r))
            self.given["V"] = v
        elif every.hypothesis == "parallel":
            c = rng.uniform(0.5, 1.5)
            self.given["V"] = [Scalar("", lambda w, k=k: Jet.number(w.s, c if k == 0 else 0)) for k in range(n)]
        elif every.hypothesis == "closed":
            potential = [Jet(s, [rng.uniform(-1, 1) for _ in s.monomials]) for _ in range(n)]
            self.given["F"] = lambda w, v: (potential[v[1]].derivative(v[0]) - potential[v[0]].derivative(v[1]), (0, 0))
        return Tensors(w)


def determinant(t, e):
    """Il determinante della metrica, sviluppato lungo la prima riga."""
    def minor(rows, columns):
        if not rows:
            return Jet.number(t.w.s, 1)
        r = Jet.number(t.w.s, 0)
        for k, c in enumerate(columns):
            r = r + (t.g[rows[0]][c] * minor(rows[1:], columns[:k] + columns[k + 1:])).scale(-1 if k % 2 else 1)
        return r
    return minor(list(range(t.n)), list(range(t.n)))


def in_dimension(text, value):
    """Un numero che dipende da n."""
    return Tree(text, [], lambda t, e: Jet.number(t.w.s, value(t.n)), " " in text and text[0] != "(")


def index_product(g, rng):
    """Un prodotto di tensori con gli indici accoppiati a caso, e lo stesso
    prodotto riscritto: fattori in un altro ordine, altri nomi, posizioni
    scambiate, simmetrie. Un guasto è uno scambio di due posti qualsiasi."""
    g.given.update({"V": ((1,), 0), "F": ((0, 0), -1), "S": ((0, 0), 1)})
    shapes = [("R", 4, 0), ("R", 4, 0), ("R", 2, 0), ("V", 1, 0), ("F", 2, 0), ("S", 2, 0), ("V", 1, 1), ("F", 2, 1), ("S", 2, 1)]
    while True:
        chosen = rng.choices(shapes, k=rng.randint(1, 3))
        total = sum(width + slopes for _, width, slopes in chosen)
        if 2 <= total <= 9:
            break
    free = rng.choice([0, 2] if total % 2 == 0 else [1])
    places = [(f, s) for f, (_, width, slopes) in enumerate(chosen) for s in range(width + slopes)]
    rng.shuffle(places)

    def build(order, letters, positions, pairs):
        slots = {}
        for (a, b), letter_, up in zip(pairs, letters, positions):
            slots[a], slots[b] = "^_"[up] + letter_, "_^"[up] + letter_
        for k, place in enumerate(places[:free]):
            slots[place] = "_" + "ij"[k]
        trees = []
        for f in order:
            name, width, slopes = chosen[f]
            own = [slots[f, s] for s in range(width + slopes)]
            tree = T(name, *own[slopes:])
            trees.append(D(own[0], tree) if slopes else tree)
        return mul(*trees)
    rest = places[free:]
    pairs = [(rest[k], rest[k + 1]) for k in range(0, len(rest), 2)]
    names = ["a", "b", "c", "d", "h"]
    left = build(range(len(chosen)), names, [rng.randrange(2) for _ in pairs], pairs)

    # Gli scambi permessi, con il segno; un guasto ne aggiunge uno a caso.
    sign, move = 1, {p: p for p in places}

    def swap(f, a, b):
        move[f, a], move[f, b] = move[f, b], move[f, a]
    for f, (name, width, slopes) in enumerate(chosen):
        for _ in range(3):
            if rng.random() < 0.5:
                continue
            if width == 4:
                kind = rng.randrange(3)
                if kind == 2:
                    swap(f, 0, 2)
                    swap(f, 1, 3)
                else:
                    swap(f, 2 * kind, 2 * kind + 1)
                    sign = -sign
            elif width == 2:
                swap(f, slopes, slopes + 1)
                sign *= -1 if name == "F" else 1
    fault = rng.random()
    if fault < 0.25:
        sign = -sign
    elif fault < 0.55:
        f = rng.choice([f for f, (_, width, slopes) in enumerate(chosen) if width + slopes > 1] or [0])
        width = chosen[f][1] + chosen[f][2]
        if width > 1:
            swap(f, *rng.sample(range(width), 2))
    moved = {move[p]: p for p in places}
    pairs = [(moved[a], moved[b]) for a, b in pairs]
    places[:free] = [moved[p] for p in places[:free]]
    rng.shuffle(names)
    order = list(range(len(chosen)))
    rng.shuffle(order)
    right = build(order, names, [rng.randrange(2) for _ in pairs], pairs)
    used = {name for name, _, _ in chosen}
    declared = [f"{T(n, '_i', '_j').text} = {'-' if n == 'F' else ''}{T(n, '_j', '_i').text}" for n in ("F", "S") if n in used]
    return declared, left, add((sign, right)) if sign < 0 else right


def consequence(g, rng):
    """(ipotesi, sinistra, destra) per l'ipotesi di g, forse guasta."""
    s, k = rng.choice([(1, 1), (1, 1), (1, 1), (-1, 1), (1, 2)])
    V = lambda i: T("V", i)
    if g.hypothesis == "curvature":
        K = g.constant("K")
        g.given["V"] = ((1,), 0)
        full = mul(K, add((1, mul(T("g", "_i", "_k"), T("g", "_j", "_l"))), (-1, mul(T("g", "_i", "_l"), T("g", "_j", "_k")))))
        declared = [f"{T('R', '_i', '_j', '_k', '_l').text} = {full.text}"]
        n, less = in_dimension("n", lambda n: n), in_dimension("(n - 1)", lambda n: n - 1)
        return (declared,) + rng.choice([
            (T("R", "_i", "_j"), add((s * k, mul(less, K, T("g", "_i", "_j"))))),
            (T("R"), add((s * k, mul(n, less, K)))),
            (D("_m", T("R", "_i", "_j", "_k", "_l")), ZERO),
            (mul(T("R", "_i", "_j", "_k", "_l"), T("R", "^i", "^j", "^k", "^l")), add((2 * s * k, mul(n, less, K, K)))),
            (mul(T("R", "_i", "_j"), T("R", "^i", "^j")), add((s * k, mul(n, less, less, K, K)))),
            (add((1, D("_k", D("_l", V("_i")))), (-1, D("_l", D("_k", V("_i"))))), mul(K, add((s, mul(T("g", "_i", "_k"), V("_l"))), (-k, mul(T("g", "_i", "_l"), V("_k")))))),
            (mul(T("R", "_i", "_j", "_k", "_l"), V("^i"), V("^k")), mul(K, add((s, mul(T("g", "_j", "_l"), V("_a"), V("^a"))), (-k, mul(V("_j"), V("_l")))))),
        ])
    if g.hypothesis == "killing":
        declared = [r"\nabla_{i} V_{j} + \nabla_{j} V_{i} = 0"]
        g.given["V"] = ((1,), 0)
        return (declared,) + rng.choice([
            (D("_i", V("^i")), ZERO),
            (D("_i", D("_j", V("_k"))), add((-s * k, mul(T("R", "_j", "_k", "_i", "_l"), V("^l"))))),
            (D("_i", D("^i", V("_j"))), add((-s * k, mul(T("R", "_j", "_k"), V("^k"))))),
            (mul(V("^i"), P("_i", T("R"))), ZERO),
            (lie("V", T("R", "_i", "_j")), ZERO),
            (D("_i", mul(V("_j"), V("^j"))), add((-2 * s * k, mul(V("^j"), D("_j", V("_i")))))),
            (mul(V("^i"), D("_i", V("_j"))), ZERO),
        ])
    if g.hypothesis == "parallel":
        declared = [r"\nabla_{i} V^{j} = 0"]
        g.given["V"] = ((1,), 0)
        return (declared,) + rng.choice([
            (mul(T("R", "_i", "_j", "_k", "_l"), V("^l")), ZERO),
            (mul(T("R", "_i", "_j"), V("^j")), ZERO),
            (mul(V("^i"), P("_i", T("R"))), ZERO),
            (D("_i", V("_j")), ZERO),
            (P("_i", mul(V("_j"), V("^j"))), ZERO),
            (P("_i", V("_j")), ZERO),
            (add((1, P("_i", V("_j"))), (-s, P("_j", V("_i")))), ZERO),
            (T("R"), ZERO),
            (mul(V("^i"), T("R")), ZERO),
        ])
    if g.hypothesis == "closed":
        g.given["F"] = ((0, 0), -1)
        F = lambda i, j: T("F", i, j)
        declared = ["F_{ij} = -F_{ji}", r"\nabla_{k} F_{ij} + \nabla_{i} F_{jk} + \nabla_{j} F_{ki} = 0"]
        return (declared,) + rng.choice([
            (add((1, P("_k", F("_i", "_j"))), (s, P("_i", F("_j", "_k"))), (k, P("_j", F("_k", "_i")))), ZERO),
            (add((1, D("^k", D("_k", F("_i", "_j")))), (s, D("^k", D("_i", F("_j", "_k")))), (k, D("^k", D("_j", F("_k", "_i"))))), ZERO),
            (mul(F("^i", "^j"), D("_k", F("_i", "_j"))), add((2 * s * k, mul(F("^i", "^j"), D("_i", F("_k", "_j")))))),
            (D("_i", D("_j", F("^i", "^j"))), ZERO),
        ])
    # Il segno di g è noto: radici e logaritmi del determinante.
    g.given["V"] = ((1,), 0)
    g.given["F"] = ((0, 0), -1)
    inside = "g" if g.sign > 0 else "-g"
    g.conditions.append("g > 0" if g.sign > 0 else "g < 0")
    root = Tree(rf"\sqrt{{{inside}}}", [], lambda t, e: determinant(t, e).scale(g.sign).function("sqrt"))
    under = Tree(rf"\frac{{1}}{{{root.text}}}", [], lambda t, e: determinant(t, e).scale(g.sign).power(-0.5))
    logarithm = Tree(rf"\ln({inside})", [], lambda t, e: determinant(t, e).scale(g.sign).function("ln"))
    volume = Tree("g", [], determinant)
    declared, f = [], None
    pick = rng.randrange(6)
    if pick == 0:
        sides = (D("_i", V("^i")), add((s * k, mul(under, P("_i", mul(root, V("^i")))))))
    elif pick == 1:
        sides = (T(r"\Gamma", "^i", "_i", "_j"), add((Fraction(s, 2 * k), P("_j", logarithm))))
    elif pick == 2:
        sides = (P("_k", volume), add((s * k, mul(volume, T("g", "^i", "^j"), P("_k", T("g", "_i", "_j"))))))
    elif pick == 3:
        declared = ["F_{ij} = -F_{ji}"]
        sides = (D("_i", T("F", "^i", "^j")), add((s * k, mul(under, P("_i", mul(root, T("F", "^i", "^j")))))))
    elif pick == 4:
        f = g.scalar("f")
        sides = (D("_i", D("^i", f)), add((s * k, mul(under, P("_i", mul(root, T("g", "^i", "^j"), P("_j", f)))))))
    else:
        sides = (mul(T("g", "^i", "^j"), T(r"\Gamma", "^k", "_i", "_j")), add((-s * k, mul(under, P("_i", mul(root, T("g", "^i", "^k")))))))
    return (declared,) + sides


def every_identity(g, rng):
    if g.hypothesis != "none":
        return consequence(g, rng)
    return index_product(g, rng) if rng.random() < 0.65 else identity(g, rng)


def every_request(g, rng):
    """(ipotesi, espressione) di cui si chiede lo sviluppo."""
    g.hypothesis = "none"
    g.given.update({"V": ((1,), 0), "S": ((0, 0), 1)})
    f = g.scalar("f") if rng.random() < 0.3 else None
    if f:
        return [], rng.choice([D("_i", D("_j", f)), D("_i", mul(f, T("V", "^i"))), P("_i", mul(f, T("g", "^i", "^j")))])
    pick = rng.randrange(8)
    if pick == 7:
        return ["S_{ij} = S_{ji}"], rng.choice([D("_k", T("S", "_i", "_j")), lie("V", T("S", "_i", "_j"))])
    return [], [T(r"\Gamma", "^i", "_j", "_k"), P("_k", T("g", "^i", "^j")), D("_i", T("V", "_j")), D("_i", T("V", "^j")), lie("V", T("g", "_i", "_j")),
                mul(T("g", "^j", "^k"), T(r"\Gamma", "^i", "_j", "_k")), mul(T(r"\delta", "^i", "_i"), T("V", "^j"))][pick]


class Expansion:
    """Rilegge la risposta di una richiesta per ogni dimensione."""

    def __init__(self, text, every):
        self.items = [m.group(1) for m in Reader.TOKEN.finditer(text) if m.group(1) not in ("\\ ", " ")]
        self.at, self.every = 0, every

    def peek(self):
        return self.items[self.at] if self.at < len(self.items) else ""

    def take(self, x=None):
        item = self.peek()
        if x is not None and item != x:
            raise ValueError(f"expected {x}, found {item}")
        self.at += 1
        return item

    def sum(self):
        terms = []
        while True:
            sign = -1 if self.peek() == "-" else 1
            if self.peek() in ("+", "-"):
                self.take()
            factors = [self.factor()]
            while self.peek() and self.peek() not in ("+", "-", "}", ")"):
                factors.append(self.factor())
            terms.append((sign, mul(*factors)))
            if self.peek() not in ("+", "-"):
                return add(*terms)

    def integer(self):
        self.take("{")
        value = int(self.take())
        self.take("}")
        return value

    def factor(self):
        item = self.take()
        if item.isdigit():
            return in_dimension(item, lambda n: int(item))
        if item == r"\frac":
            q = Fraction(self.integer(), self.integer())
            return in_dimension(str(q), lambda n: q)
        if item == "n":
            power = 1
            if self.peek() == "^":
                self.take()
                power = self.integer()
            return in_dimension("n", lambda n: n ** power)
        if item == "(":
            r = self.sum()
            self.take(")")
            return r
        if item == r"\partial":
            self.take("_")
            self.take("{")
            k = self.take()
            self.take("}")
            return P("_" + k, self.factor())
        if item == "f":
            return self.every.scalar("f")
        slots = []
        while self.peek() in ("^", "_", "{"):
            if self.peek() == "{":
                self.take()
                self.take("}")
                continue
            up = self.take()
            self.take("{")
            while self.peek() != "}":
                slots.append(up + self.take())
            self.take("}")
        return T(item, *slots)


def samples(every, seed):
    """Una geometria per ogni dimensione da 1 a 4, e una in più per 2 e 3."""
    found, rng = [], random.Random(seed)
    for n in (1, 2, 3, 2, 3, 4):
        for _ in range(20):
            try:
                found.append(Sample(every, n, rng).world(every))
                break
            except (ZeroDivisionError, ValueError, OverflowError):
                continue
    return found


# ----------------------------------------------------------------------------
# 8. Il programma, il verificatore e il confronto
# ----------------------------------------------------------------------------

def run_engine(engine, work, name, formulas):
    source, certificates = work / f"{name}.tex", work / f"{name}.cert"
    source.write_text("\\begin{enumerate}\n" + "\n".join(rf"\item $\displaystyle {f}$" for f in formulas) + "\n\\end{enumerate}\n")
    certificates.unlink(missing_ok=True)
    run = subprocess.run([engine, "--certificates", str(certificates), str(source)], capture_output=True, text=True)
    (work / f"{name}.log").write_text(run.stdout + run.stderr)
    lines = {int(m.group(1)): m.group(2) for m in re.finditer(r"^\s*(\d+)\. (.+)$", run.stdout, re.M)}
    return lines, certificates.read_text() if certificates.exists() else ""


def answers_of(checker, path, blocks):
    """La prima riga del verificatore per ogni certificato, uno alla volta."""
    out = []
    for block in blocks:
        path.write_text(block)
        r = subprocess.run([checker, str(path)], capture_output=True, text=True)
        m = re.search(r"^\s*1\. ([A-Z ]+)", r.stdout, re.M)
        out.append(m.group(1).strip() if m else f"no answer ({r.returncode})")
    return out


def worlds(g, seed, count=4):
    """count punti in cui la metrica non è degenere."""
    if isinstance(g, Every):
        return samples(g, seed)
    rng, found = random.Random(seed), []
    for _ in range(40):
        if len(found) == count:
            break
        try:
            if g.curve:
                found.append(Moving(g, rng))
                continue
            w = World(g, rng)
            for name, arguments in g.functions:
                w.function(name, arguments, f"{name}({', '.join(arguments)}) > 0" in g.conditions)
            found.append(Pair(w) if g.change else Tensors(w))
        except (ZeroDivisionError, ValueError, OverflowError):
            continue
    return found


def difference(points, left, right):
    """Lo scarto relativo più grande tra i due membri, su punti e componenti."""
    shape = right.free if left is ZERO else left.free
    names, worst = [i for i, _ in shape], 0.0
    for t in points:
        if t.n == 4 and isinstance(t.w.g, Sample) and (worst > 1e-6 or len(names) > 2):
            continue  # In dimensione 4 il conto è lungo: solo se serve.
        for v in product(range(t.n), repeat=len(names)):
            e = dict(zip(names, v))
            a, b = left.value(t, e).value(), right.value(t, e).value()
            worst = max(worst, abs(a - b) / max(1.0, abs(a), abs(b)))
    return worst


def encoded(label, text):
    data = text.encode()
    return f"{label} {len(data)} {data.hex()}\n"


def forged(block, rng):
    """Un certificato con la risposta opposta, o con un numero cambiato."""
    m = re.search(r"^answer \d+ ([0-9a-f]*)\n", block, re.M)
    answer = bytes.fromhex(m.group(1)).decode()
    if "tensor-identity" in block:
        used = re.findall(r"^multiplier \d+ [0-9a-f]*\n", block, re.M)
        if used and rng.random() < 0.5:
            # Un'equazione moltiplicata per il doppio: la somma non torna più.
            line = rng.choice(used)
            text = bytes.fromhex(line.split()[2]).decode()
            return block.replace(line, encoded("multiplier", f"2 ({text})"), 1)
        if answer == "true":
            return block.replace(m.group(0), encoded("answer", "false"))
        return block.replace(m.group(0), encoded("answer", "1" if answer == "0" else f"2 ({answer})"))
    if answer == "true":
        point = f"point 0\ncomponent 1 {' '.join(str(rng.randint(1, 2)) for _ in range(rng.randint(0, 4)))}".rstrip()
        return block.replace(m.group(0), encoded("answer", "false")).replace("\nend\n", f"\n{point}\nend\n")
    if answer == "false":
        body = block[: block.index("\npoint ")] + "\nend\n"
        return body.replace(m.group(0), encoded("answer", "true"))
    if answer == "0":
        return block.replace(m.group(0), encoded("answer", "1"))
    parts = split_answer(answer)
    k = rng.randrange(len(parts))
    if rng.random() < 0.3 and len(parts) > 1:
        del parts[k]
    else:
        head, _, value = parts[k].rpartition(" = ")
        parts[k] = f"{head} = 2({value})" if head else f"2({value})"
    return block.replace(m.group(0), encoded("answer", ",\\ ".join(parts)))


def main():
    engine, checker, seed, count, work = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), Path(sys.argv[5])
    work.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)
    bugs, tally, reasons = 0, Counter(), Counter()

    def bug(kind, text, why):
        nonlocal bugs
        bugs += 1
        print(f"{kind} {why}: {text}")

    # Primo giro: le identità e le richieste.
    cases = []
    while len(cases) < count:
        turn = len(cases) % 12
        if turn > 7:
            g = Every(rng)
            if turn % 2:
                declared, tree = every_request(g, rng)
                cases.append((g, g.statement(tree.text, declared), "every request", tree, None))
            else:
                declared, left, right = every_identity(g, rng)
                kind = "every consequence" if g.hypothesis not in ("none", "volume") else "every identity"
                cases.append((g, g.statement(f"{left.text} = {right.text}", declared), kind, left, right))
            continue
        g = Geometry(rng)
        g.curve = Curve(g, rng) if turn in (4, 5) else None
        if g.curve and g.functions and len(cases) % 2:
            continue
        if turn > 5:
            if len(g.coordinates) == 4:
                continue
            g.change = Change(g, rng)
        try:
            if g.curve and rng.random() < 0.3 and not g.functions:
                left, relation, bound = inequality(g, rng)
                cases.append((g, g.statement(f"{left.text} {relation} {tex(bound)}"), "inequality", left, (relation, bound)))
            elif len(cases) % 2:
                declared, tree = (curve_request if g.curve else change_request if g.change else request)(g, rng)
                if tree.free and len(g.coordinates) == 4 and len(tree.free) == 4:
                    continue
                cases.append((g, g.statement(tree.text, declared), "curve request" if g.curve else "change request" if g.change else "request", tree, None))
            else:
                declared, left, right = (curve_identity if g.curve else change_identity if g.change else identity)(g, rng)
                cases.append((g, g.statement(f"{left.text} = {right.text}", declared), "curve identity" if g.curve else "change identity" if g.change else "identity", left, right))
        except (ValueError, IndexError) as e:
            print("GENERATOR", e)
    lines, text = run_engine(engine, work, f"tensors_{seed}", [c[1] for c in cases])
    blocks = [b + "\nend\n" for b in text.split("\nend\n") if "certificate tensor-" in b]
    claims, truths = [], {}
    for at, (g, statement, kind, left, right) in enumerate(cases, 1):
        line = lines.get(at)
        if line is None:
            bug("CRASH", statement, "no verdict")
            continue
        verdict = re.match(r"(PROVED|FALSE|SOLVED|NOT PROVED|UNSUPPORTED)", line)
        verdict = verdict.group(1) if verdict else line[:20]
        points = worlds(g, seed * 100003 + at)
        if not points:
            tally[f"{kind}: no point"] += 1
            continue
        if kind == "inequality":
            at_fault = broken_at(g, left, *right, seed * 100003 + at)
            tally[f"inequality {'true' if at_fault is None else 'false'}: {verdict}"] += 1
            if verdict == "PROVED" and at_fault is not None:
                bug("BUG", statement, f"PROVED, but it fails at {g.curve.name} = {at_fault:.6g}")
            elif verdict == "FALSE" and at_fault is None:
                print(f"SUSPECT no failing value of {g.curve.name} found: {statement} -> {line[:200]}")
        elif kind == "every request":
            tally[f"{kind}: {verdict}"] += 1
            if verdict == "SOLVED":
                try:
                    answer = Expansion(line.split(": ", 1)[1], g).sum()
                    gap = difference(points, left, answer)
                except (ValueError, KeyError, IndexError) as e:
                    bug("BUG", statement, f"the oracle cannot read {line[:200]}: {e}")
                    continue
                if gap > 1e-6:
                    bug("BUG", statement, f"the answer is wrong by {gap:.3g}: {line[:200]}")
        elif kind.endswith("identity") or kind.endswith("consequence"):
            try:
                gap = difference(points, left, right)
            except (OverflowError, ZeroDivisionError):
                continue
            truth = "false" if gap > 1e-6 else "true" if gap < 1e-8 else "unclear"
            tally[f"{kind} {truth}: {verdict}"] += 1
            if isinstance(g, Every):
                truths[statement] = truth
            if kind.endswith("consequence") and verdict == "FALSE" and truth == "true":
                print(f"SUSPECT true in the geometries tried: {statement} -> {line[:200]}")
            elif (verdict == "PROVED" and truth == "false") or (verdict == "FALSE" and truth == "true"):
                bug("BUG", statement, f"{verdict}, but the largest gap is {gap:.3g}")
        else:
            tally[f"{kind}: {verdict}"] += 1
            if verdict == "SOLVED":
                answer = line.split(": ", 1)[1].replace(" (the components that are not listed are zero)", "") if ": " in line else ""
                problem, parts = check_request(points, left, answer)
                if problem:
                    bug("BUG", statement, f"{problem} in {answer[:200]}")
                elif parts:
                    # Le componenti trovate diventano uguaglianze da decidere.
                    head, value = rng.choice(parts)
                    good = rng.random() < 0.5
                    declared = [d for d in [re.search(r"V\^\{i\} = \([^=]*\)(?= \\implies)", statement)] if d]
                    claim = g.statement(f"{head} = {value if good else '2(' + value + ')'}", [d.group(0) for d in declared])
                    claims.append((claim, good))
        if verdict in ("NOT PROVED", "UNSUPPORTED"):
            reasons[line[:150]] += 1

    # Secondo giro: le componenti rilette.
    if claims:
        lines, more = run_engine(engine, work, f"components_{seed}", [c[0] for c in claims])
        blocks += [b + "\nend\n" for b in more.split("\nend\n") if "tensor-components" in b]
        for at, (claim, good) in enumerate(claims, 1):
            verdict = re.match(r"(PROVED|FALSE|NOT PROVED|UNSUPPORTED)", lines.get(at, ""))
            verdict = verdict.group(1) if verdict else "none"
            tally[f"component {'true' if good else 'false'}: {verdict}"] += 1
            if verdict == "none" or verdict == ("FALSE" if good else "PROVED"):
                bug("BUG", claim, f"{verdict} for a component that is {'right' if good else 'wrong'}")
            if verdict in ("NOT PROVED", "UNSUPPORTED"):
                reasons[lines[at][:150]] += 1

    # I certificati, da soli e falsificati.
    path = work / f"one_{seed}.cert"
    alone = Counter()
    for a, b in zip(answers_of(checker, path, blocks), blocks):
        alone[a] += 1
        if a != "ACCEPTED":
            bug("BUG", b[:80], f"the checker alone answers {a}")
    lies = [forged(b, rng) for b in blocks]
    tampered = Counter()
    for a, b in zip(answers_of(checker, path, lies), lies):
        tampered[a] += 1
        if a == "ACCEPTED":
            bug("BUG", b, "a forged certificate is accepted")

    # Il certificato di un enunciato per ogni dimensione, con sopra la sorgente
    # di un altro di verità opposta secondo l'oracolo.
    swapped = []
    for b in blocks:
        m = re.search(r"^source \d+ ([0-9a-f]*)\n", b, re.M)
        truth = truths.get(bytes.fromhex(m.group(1)).decode())
        others = [s for s, v in truths.items() if v == {"true": "false", "false": "true"}.get(truth)]
        swapped += [b.replace(m.group(0), encoded("source", s)) for s in rng.sample(others, min(3, len(others)))]
    moved = Counter()
    for a, b in zip(answers_of(checker, path, swapped), swapped):
        moved[a] += 1
        if a == "ACCEPTED":
            bug("BUG", b, "a certificate is accepted for a statement of the opposite truth")

    for key in sorted(tally):
        print(f"{key}: {tally[key]}")
    for reason, times_seen in reasons.most_common(12):
        print(f"  {times_seen} x {reason}")
    print(f"certificates alone: {dict(alone)}; forged: {dict(tampered)}; other statements: {dict(moved)}")
    print(f"seed {seed}: {len(cases)} statements, {len(claims)} components, {bugs} BUG")
    return 1 if bugs else 0


def check_request(points, tree, answer):
    """(problema, componenti): la risposta contro i valori nei punti."""
    names = [i for i, _ in tree.free]
    parts = split_answer(answer)
    listed = []
    for t in points:
        listed = []
        claimed = {}
        if names and parts != ["0"]:
            for p in parts:
                head, value = p.split(" = ", 1)
                claimed[head] = value
                listed.append((head, value))
        for v in product(range(t.n), repeat=len(names)):
            real = tree.value(t, dict(zip(names, v))).value()
            # Gli indici stanno solo nei gruppi _{...} e ^{...}, anche attaccati.
            numbered = t.w.g.change.numbered if t.w.g.change else ()
            chosen = {i: str(x + 1) if i in numbered else " " + t.w.g.coordinates[x] + " " for i, x in zip(names, v)}
            head = re.sub(r"([_^]\{)([a-z]+)(?=\})", lambda m: m.group(1) + "".join(chosen.get(c, c) for c in m.group(2)), tree.text)
            squeezed = re.sub(r"\s", "", head)
            value = None
            if not names:
                value = answer
            else:
                for h, x in claimed.items():
                    if re.sub(r"\s", "", h) == squeezed:
                        value = x
            try:
                found = 0.0 if value is None else Reader(value, t).sum().value()
            except (ValueError, IndexError) as e:
                return f"the oracle cannot read {value}: {e}", []
            if abs(found - real) / max(1.0, abs(real)) > 1e-6:
                return f"{head.strip()} is {real:.9g}, not {found:.9g} ({value})", []
    return "", listed


if __name__ == "__main__":
    sys.exit(main())
