"""Confronta le soluzioni delle condizioni in \\sin p(x), \\cos p(x), con p non affine, con un oracolo numerico.

Uso: python3 -I fuzz_phase.py MOTORE CHECKER SEME NUMERO CARTELLA

Ogni richiesta nasce da una fase p e da una condizione F scelte a caso. L'oracolo
non chiama mai il programma: valuta la condizione scritta con i numeri in virgola
mobile in molti punti, e legge la risposta con un suo lettore.
  - In un punto lontano dai bordi la risposta deve dire quello che dice la condizione.
  - In ogni estremo scritto la risposta deve includere il punto esattamente quando la
    condizione vale lì: per continuità se p esiste e il valore è lontano dalla soglia,
    per il tipo di confronto (< o \\le) se il valore è sulla soglia.
  - Per un'uguaglianza, gli zeri trovati con i cambi di segno devono essere quelli scritti.
Poi altera la risposta dentro il certificato (un estremo, un <, un giro, un pezzo tolto):
il verificatore deve rifiutare ogni alterazione.
"""

import math
import random
import re
import subprocess
import sys
from pathlib import Path


class Undefined(Exception):
    """Un'espressione senza valore reale nel punto."""


# ---------------------------------------------------------------------------
# Le espressioni generate: coppie (testo LaTeX, funzione di x).

def num(q):
    return str(q)


def poly(rng, degree, even=False):
    c = [0]*(degree+1)
    for i in range(degree+1):
        if even and i % 2:
            continue
        c[i] = rng.choice([0, 1, -1, 2, -2, 3, -3, 4])
    c[degree] = rng.choice([1, 1, 1, -1, 2])
    text = ""
    for i in range(degree, -1, -1):
        if not c[i]:
            continue
        a = abs(c[i])
        body = {0: "", 1: "x"}.get(i, f"x^{{{i}}}")
        piece = (str(a) if a != 1 or not body else "")+body
        text += (" - " if c[i] < 0 else " + ") + piece if text else ("-" if c[i] < 0 else "")+piece
    return text or "0", (lambda x, c=tuple(c): sum(a*x**i for i, a in enumerate(c)))


def over(f, g):
    def value(x):
        d = g(x)
        if d == 0:
            raise Undefined
        return f(x)/d
    return value


def root(f, n):
    def value(x):
        v = f(x)
        if v < 0 and n % 2 == 0:
            raise Undefined
        return math.copysign(abs(v)**(1/n), v)
    return value


def log(f, base=math.e):
    def value(x):
        v = f(x)
        if v <= 0:
            raise Undefined
        return math.log(v)/math.log(base)
    return value


def phase(rng, kind):
    """Una fase non affine: testo, funzione, punti singolari da esplorare da vicino."""
    if kind == "quadratic":
        t, f = poly(rng, 2)
        return t, f, []
    if kind == "biquadratic":
        t, f = poly(rng, 4, even=True)
        return t, f, []
    if kind == "power":
        n = rng.choice([3, 4, 5, 6])
        a = rng.choice([0, 1, -2])
        inner = "x" if not a else rf"\left(x {'+' if a > 0 else '-'} {abs(a)}\right)"
        return f"{inner}^{{{n}}}", (lambda x: (x+a)**n), []
    if kind == "polynomial":
        t, f = poly(rng, rng.choice([3, 3, 4, 5]))
        return t, f, []
    if kind == "reciprocal":
        a, b, c = rng.choice([1, 2, -1, 3]), rng.choice([1, 1, 2]), rng.choice([0, 0, 1, -1])
        n = rng.choice([1, 1, 2, 3])
        d, g = (f"{b if b > 1 else ''}x" + (f" + {c}" if c > 0 else f" - {-c}" if c else "")), (lambda x: b*x+c)
        below = d if n == 1 else (f"x^{{{n}}}" if b == 1 and not c else rf"\left({d}\right)^{{{n}}}")
        shift = rng.choice([0, 0, 1, -2])
        t = rf"\frac{{{a}}}{{{below}}}" + (f" + {shift}" if shift > 0 else f" - {-shift}" if shift else "")
        h = over(lambda x: a, lambda x: g(x)**n)
        return t, (lambda x: h(x)+shift), [-c/b]
    if kind == "rational":
        up, f = poly(rng, rng.choice([1, 2, 2]))
        down, g = poly(rng, rng.choice([1, 1, 2]))
        return rf"\frac{{{up}}}{{{down}}}", over(f, g), zeros(g)
    if kind == "fold":
        # La fase torna indietro in 0, dove la formula di secondo grado può dare 0/0.
        a, (down, g) = rng.choice([1, -1, 2, 3]), poly(rng, 2)
        while not g(0):
            down, g = poly(rng, 2)
        up = f"{'' if a == 1 else '-' if a == -1 else a}x^{{2}}"
        return rf"\frac{{{up}}}{{{down}}}", over(lambda x: a*x*x, g), zeros(g)+[0]
    if kind == "sum":
        a, b = rng.choice([1, 2, -1]), rng.choice([1, -1, 2, -2])
        t = f"{'' if a == 1 else '-' if a == -1 else a}x {'+' if b > 0 else '-'} \\frac{{{abs(b)}}}{{x}}"
        return t, (lambda x: a*x+over(lambda y: b, lambda y: y)(x)), [0]
    if kind == "root":
        n = rng.choice([2, 2, 2, 3, 3, 4])
        inner, f = poly(rng, rng.choice([1, 1, 2]))
        sign = "\\sqrt" if n == 2 else rf"\sqrt[{n}]"
        return rf"{sign}{{{inner}}}", root(f, n), zeros(f)
    if kind == "logarithm":
        inner, f, special = rng.choice([("|x|", abs, [0]), ("x", lambda x: x, [0]), ("x^{2} + 1", lambda x: x*x+1, []),
                                        ("x^{2} - 1", lambda x: x*x-1, [1, -1])])
        base = rng.choice([None, None, 2, 3])
        head = r"\ln" if base is None else rf"\log_{{{base}}}"
        return rf"{head}\left({inner}\right)", log(f, base or math.e), special
    if kind == "exponential":
        base = rng.choice(["e", "2", "3", r"\left(\frac{1}{2}\right)"])
        value = {"e": math.e, "2": 2, "3": 3}.get(base, .5)
        shape = rng.choice([0, 1, 2])
        if shape == 0:
            return rf"{base}^{{x}}", (lambda x: value**x), []
        if shape == 1:
            return rf"{base}^{{x}} + {base}^{{-x}}", (lambda x: value**x+value**-x), []
        return rf"{base}^{{2x}} - {base}^{{x}}", (lambda x: value**(2*x)-value**x), []
    if kind == "absolute":
        a, b = rng.choice([1, 2, -1, -3]), rng.choice([1, 2, 3])
        shape = rng.choice([0, 1, 2])
        if shape == 0:
            return rf"\frac{{1}}{{|x| + {b}}}", (lambda x: 1/(abs(x)+b)), [0]
        if shape == 1:
            return rf"x^{{2}} {'+' if a > 0 else '-'} {abs(a)}|x|", (lambda x: x*x+a*abs(x)), [0]
        t, f = poly(rng, 2)
        return rf"|{t}|", (lambda x: abs(f(x))), zeros(f)
    if kind == "scaled":
        t, f, special = phase(rng, rng.choice(["quadratic", "reciprocal", "root", "sum"]))
        return rf"\pi \left({t}\right)", (lambda x: math.pi*f(x)), special
    if kind == "nested":
        t, f, special = phase(rng, rng.choice(["quadratic", "reciprocal"]))
        head = rng.choice(["sqrt", "cube", "ln"])
        if head == "sqrt":
            return rf"\sqrt{{{t}}}", root(f, 2), special+zeros(f)
        if head == "cube":
            return rf"\sqrt[3]{{{t}}}", root(f, 3), special
        return rf"\ln\left({t}\right)", log(f), special+zeros(f)
    raise ValueError(kind)


def zeros(f):
    """Gli zeri e i punti vicini allo zero di f tra -12 e 12, per campionare lì intorno."""
    found, last = [], None
    for i in range(-2400, 2401):
        x = i/200
        try:
            v = f(x)
        except (Undefined, OverflowError, ZeroDivisionError):
            last = None
            continue
        if v == 0 or (last is not None and (v > 0) != (last > 0)):
            found.append(x)
        last = v
    return found[:6]


CONSTANTS = [("0", 0), (r"\frac{1}{2}", .5), (r"-\frac{1}{2}", -.5), (r"\frac{\sqrt{2}}{2}", math.sqrt(.5)), (r"\frac{\sqrt{3}}{2}", math.sqrt(.75)),
             (r"\frac{1}{3}", 1/3), (r"-\frac{3}{4}", -.75), ("1", 1), ("-1", -1), ("2", 2)]
RELATIONS = [("<", lambda d: d < 0, 0), (r"\le", lambda d: d <= 0, 1), (">", lambda d: d > 0, 0), (r"\ge", lambda d: d >= 0, 1), ("=", None, 1)]


def condition(rng, p):
    """Una condizione goniometrica: testo, lista di confronti (gap(u), relazione), connettivo."""
    def atom():
        text, value = rng.choice(CONSTANTS)
        kind = rng.choice(["sin", "sin", "cos", "cos", "tan", "sum", "product", "square", "double"])
        relation = rng.choice(RELATIONS if kind in ("sin", "cos") else RELATIONS[:4])
        a = rf"\left({p}\right)"
        if kind == "sin":
            left, f = rf"\sin{a}", math.sin
        elif kind == "cos":
            left, f = rf"\cos{a}", math.cos
        elif kind == "tan":
            left, f = rf"\tan{a}", math.tan
        elif kind == "sum":
            m, n = rng.choice([(1, 1), (1, 2), (3, 4), (2, 1)])
            left, f = rf"{'' if m == 1 else m}\sin{a} + {'' if n == 1 else n}\cos{a}", (lambda u: m*math.sin(u)+n*math.cos(u))
        elif kind == "product":
            left, f = rf"\sin{a}\cos{a}", (lambda u: math.sin(u)*math.cos(u))
            text, value = rng.choice([("0", 0), (r"\frac{1}{4}", .25)])
        elif kind == "square":
            left, f = rf"\sin^{{2}}{a}", (lambda u: math.sin(u)**2)
            text, value = rng.choice([(r"\frac{1}{4}", .25), (r"\frac{1}{2}", .5), (r"\frac{3}{4}", .75)])
        else:
            left, f = rf"\cos\left(2\left({p}\right)\right) + \sin{a}", (lambda u: math.cos(2*u)+math.sin(u))
        return f"{left} {relation[0]} {text}", (lambda u: f(u)-value), relation

    first = atom()
    if rng.random() < .75:
        return first[0], [first], None
    second = atom()
    word = rng.choice([r"\land", r"\lor"])
    return f"{first[0]} {word} {second[0]}", [first, second], word


# ---------------------------------------------------------------------------
# Il lettore della risposta.

class Reader:
    """Valuta una risposta nel punto x. I confronti danno True, False o None (troppo vicini)."""

    def __init__(self, text, names):
        self.text, self.names, self.edges = text, names, None

    def holds(self, x, laps):
        self.at, self.x, self.k, self.laps = 0, x, None, laps
        value = self.union()
        if self.at != len(self.text):
            raise ValueError("unread answer: "+self.text[self.at:self.at+60])
        return value

    def take(self, word):
        if self.text.startswith(word, self.at):
            self.at += len(word)
            return True
        return False

    def want(self, word):
        if not self.take(word):
            raise ValueError(f"expected {word} at {self.text[self.at:self.at+60]}")

    @staticmethod
    def any(values):
        return True if True in values else None if None in values else False

    def union(self):
        values = [self.meet()]
        while self.take(r" \lor "):
            values.append(self.meet())
        return self.any(values)

    def meet(self):
        values = [self.claim()]
        while self.take(r" \land "):
            values.append(self.claim())
        return False if False in values else None if None in values else True

    def claim(self):
        if self.take(r"\forall x \in \mathbb{R}"):
            return True
        if self.take(r"\nexists x \in \mathbb{R}"):
            return False
        if self.take(r"\exists k \in \mathbb{Z}\ \left("):
            start, values = self.at, []
            for k in range(-self.laps, self.laps+1):
                self.at, self.k = start, k
                values.append(self.union())
            self.k = None
            self.want(r"\right)")
            return self.any(values)
        if self.text.startswith(r"\left(", self.at) and self.is_condition(self.at):
            self.at += 6
            value = self.union()
            self.want(r"\right)")
            return value
        left, value = self.sum(), True
        while True:
            word = next((w for w in (" < ", r" \le ", " = ", r" \ge ", " > ") if self.take(w)), None)
            if not word:
                return value
            right = self.sum()
            if left is None or right is None:
                now = None
            else:
                exact = isinstance(left, int) and isinstance(right, int)
                gap = left-right
                if not exact and abs(gap) <= 1e-9*max(1, abs(left), abs(right)):
                    now = None
                else:
                    now = {"<": gap < 0, r"\le": gap <= 0, "=": gap == 0, r"\ge": gap >= 0, ">": gap > 0}[word.strip()]
                if self.edges is not None and not exact:
                    for side, other in ((left, right), (right, left)):
                        if other is self.x and side is not self.x:
                            self.edges.append((side, word.strip()))
            value = False if False in (value, now) else None if None in (value, now) else True
            left = right

    def is_condition(self, at):
        depth = 0
        while at < len(self.text):
            if self.text.startswith(r"\left(", at):
                depth += 1
            elif self.text.startswith(r"\right)", at):
                depth -= 1
                if not depth:
                    return False
            elif self.text[at] in "<>=" or re.match(r"\\[lg]e\b", self.text[at:]):
                return True
            at += 1
        return False

    def sum(self):
        sign, total = (-1 if self.take("-") else 1), 0
        while True:
            value = self.product()
            total = None if total is None or value is None else total+sign*value
            if self.take(" + "):
                sign = 1
            elif self.take(" - "):
                sign = -1
            else:
                return total

    def product(self):
        value = self.factor()
        while self.take(r" \cdot ") or (self.at < len(self.text) and self.text[self.at] not in " }]" and not self.text.startswith(r"\right)", self.at)):
            other = self.factor()
            value = None if value is None or other is None else value*other
        return value

    def apply(self, f, *values):
        if None in values:
            return None
        try:
            return f(*values)
        except (ValueError, ZeroDivisionError, OverflowError):
            return None

    def factor(self):
        digits = re.compile(r"\d+").match(self.text, self.at)
        if digits:
            self.at = digits.end()
            value = int(digits[0])
        elif self.take(r"\pi"):
            return math.pi
        elif self.take(r"\frac{"):
            a = self.sum()
            self.want("}{")
            b = self.sum()
            self.want("}")
            return self.apply(lambda u, v: u/v, a, b)
        elif self.take(r"\sqrt"):
            n = 2
            if self.take("["):
                n = self.sum()
                self.want("]")
            self.want("{")
            a = self.sum()
            self.want("}")

            def surd(v):
                if v < 0 and n % 2 == 0:
                    if v > -1e-9:
                        return 0.0
                    raise ValueError
                return math.copysign(abs(v)**(1/n), v)
            return self.apply(surd, a)
        elif self.take(r"\ln\left("):
            a = self.sum()
            self.want(r"\right)")
            return self.apply(math.log, a)
        elif self.take(r"\log_{"):
            b = self.sum()
            self.want(r"}\left(")
            a = self.sum()
            self.want(r"\right)")
            return self.apply(lambda u, v: math.log(u)/math.log(v), a, b)
        elif self.take("e^{"):
            a = self.sum()
            self.want("}")
            return self.apply(math.exp, a)
        elif m := re.compile(r"\\arc(sin|cos|tan)\\left\(").match(self.text, self.at):
            self.at = m.end()
            a = self.sum()
            self.want(r"\right)")
            return self.apply(getattr(math, "a"+m[1]), a)
        elif m := re.compile(r"\\rho_\{(\d+)\}\\left\(").match(self.text, self.at):
            self.at = m.end()
            a = self.sum()
            self.want(r"\right)")
            return self.apply(self.names["rho", int(m[1])], a)
        elif m := re.compile(r"r_\{(\d+)\}").match(self.text, self.at):
            self.at = m.end()
            return self.names["r", int(m[1])]
        elif self.take(r"\left("):
            value = self.sum()
            self.want(r"\right)")
        elif self.take("x"):
            value = self.x
        elif self.take("k"):
            return self.k
        else:
            raise ValueError("unknown factor at "+self.text[self.at:self.at+60])
        if self.take("^{"):
            power = self.sum()
            self.want("}")
            return self.apply(lambda u, v: float(u)**v if not isinstance(u, int) or abs(v) > 60 else u**v, value, power)
        return value


def plain(text):
    """Il valore di un'espressione scritta in v, come funzione di v."""
    text = text.replace("v", "x")
    reader = Reader(text, {})

    def value(v):
        reader.at, reader.x, reader.k = 0, v, None
        got = reader.sum()
        if got is None:
            raise Undefined
        return got
    return value


def real_roots(f, degree):
    """Le radici reali di un polinomio, in ordine, anche doppie se lo sono i cambi di segno."""
    edge, steps, found = 64.0, 64000, []
    last_x, last = -edge, f(-edge)
    for i in range(1, steps+1):
        x = -edge+2*edge*i/steps
        v = f(x)
        if v == 0 or (v > 0) != (last > 0):
            a, b = last_x, x
            for _ in range(80):
                m = (a+b)/2
                if (f(m) > 0) == (last > 0):
                    a = m
                else:
                    b = m
            found.append((a+b)/2)
        last_x, last = x, v if v else -last
    return found


def edge_value(text):
    if m := re.fullmatch(r"\(real root number (\d+) of (.*)\)", text):
        return real_roots(plain(m[2]), 0)[int(m[1])-1]
    return float(plain(text)(0))


def names_of(note):
    """Legge le definizioni di \\rho_i e r_j dalla nota che accompagna la risposta."""
    names = {}
    for part in filter(None, note.split("; ")):
        if m := re.fullmatch(r"\\rho_\{(\d+)\}\\left\(t\\right\) is the unique root v of (.*) = t with v in ([\[(])(.*), (.*?)([\])])", part):
            f = plain(m[2])
            low = None if m[4] == r"-\infty" else edge_value(m[4])
            high = None if m[5] == r"+\infty" else edge_value(m[5])
            names["rho", int(m[1])] = inverse(f, low, high)
        elif m := re.fullmatch(r"r_\{(\d+)\} is (.*)", part):
            names["r", int(m[1])] = edge_value(m[2])
        else:
            raise ValueError("unread note: "+part)
    return names


def inverse(f, low, high):
    """L'unica soluzione v di f(v) = t nel ramo, per bisezione."""
    def solve(t):
        base = (low+high)/2 if low is not None and high is not None else low+1 if low is not None else high-1 if high is not None else 0.0
        span = (high-low)/2*(1-1e-13) if low is not None and high is not None else None
        a = low+1e-13*max(1, abs(low)) if low is not None else base-1
        b = high-1e-13*max(1, abs(high)) if high is not None else base+1
        rising = f(base+(1e-3 if span is None else span*1e-3)) > f(base)
        for _ in range(200):
            if low is None and (f(a) > t) == rising:
                a = base-(base-a)*2
            elif high is None and (f(b) < t) == rising:
                b = base+(b-base)*2
            else:
                break
        for _ in range(200):
            m = (a+b)/2
            if (f(m) < t) == rising:
                a = m
            else:
                b = m
        return (a+b)/2
    return solve


# ---------------------------------------------------------------------------
# Il confronto.

def truth(p, atoms, word, x, margin):
    """La verità della condizione in x: True, False, None se un valore è troppo vicino alla soglia."""
    try:
        u = p(x)
    except (Undefined, ZeroDivisionError, ValueError):
        return False, None
    except OverflowError:
        return None, None
    if abs(u) > 1e6:
        return None, None
    values = []
    for _, gap, (name, holds, _) in atoms:
        d = gap(u)
        if abs(d) < margin or abs(d) > 1e7:
            values.append(None)
        else:
            values.append(False if name == "=" else holds(d))
    if word == r"\land":
        return (False if False in values else None if None in values else True), u
    return (True if True in values else None if None in values else False), u


# Il lavoro dell'oracolo: quanti giri prova al più in un punto, e in tutto per una richiesta.
TURNS, WORK = 130, 12000


def compare(case, answer, note, rng):
    """Ritorna (punti confrontati, errore o None)."""
    p, atoms, word, special, window = case
    reader, checked = Reader(answer, names_of(note)), 0
    points = [rng.uniform(-4, 4) for _ in range(60)]+[rng.uniform(-25, 25) for _ in range(40)]
    for s in special:
        points += [s+rng.choice([-1, 1])*10**rng.uniform(-2.5, 0) for _ in range(20)]
    if window:
        points += [rng.uniform(window[0], window[1]) for _ in range(30)]

    def inside(x):
        return not window or ((window[0] < x or (window[0] == x and window[2])) and (x < window[1] or (x == window[1] and window[3])))

    work = 0
    for x in points:
        if work > WORK:
            break
        want, u = truth(p, atoms, word, x, 1e-6)
        if window and min(abs(x-window[0]), abs(x-window[1])) < 1e-6:
            continue
        if not inside(x):
            want, u = False, u
        turns = 3 if u is None else int(abs(u)*len(atoms)/math.pi*2)+6
        if want is None or turns > TURNS:
            continue
        work += turns
        got = reader.holds(x, turns)
        if got is None:
            continue
        checked += 1
        if got != want:
            return checked, f"x = {x!r}: the condition is {want}, the answer is {got}"

    # Gli estremi scritti: compresi o no come dice la condizione.
    reader.edges = edges = []
    reader.holds(0.12345, 6)
    reader.edges = None
    for value, relation in {(round(v, 12), r) for v, r in edges if v is not None and abs(v) < 1e6}:
        included = relation in (r"\le", r"\ge", "=")
        try:
            u = p(value)
        except (Undefined, ZeroDivisionError, ValueError, OverflowError):
            u = None
        if u is None or len(atoms) > 1 or int(abs(u)/math.pi*2)+6 > TURNS or work > 2*WORK:
            continue
        work += 2*TURNS
        # Solo il tratto che contiene davvero value: la k della famiglia può essere fuori dai giri.
        near = [reader.holds(value+d, int(abs(u)/math.pi*2)+6) for d in (-1e-6*max(1, abs(value)), 1e-6*max(1, abs(value)))]
        slope = [abs(p(value+d)-u) if defined(p, value+d) else 9 for d in (-1e-5, 1e-5)]
        if True not in near and relation != "=":
            continue
        if max(slope) > .2:
            continue
        gap = atoms[0][1](u)
        if abs(gap) < 1e-5:
            want = atoms[0][2][2] == 1 and inside(value)
        elif abs(gap) < 1e-3:
            continue
        else:
            want = atoms[0][2][0] != "=" and atoms[0][2][1](gap) and inside(value)
            if near == [True, True]:
                continue
        checked += 1
        if window and min(abs(value-window[0]), abs(value-window[1])) < 1e-9:
            continue
        if want != included:
            return checked, f"endpoint {value!r}: the condition is {want}, the answer writes {relation}"

    # Le uguaglianze: gli zeri dei cambi di segno devono essere scritti.
    if len(atoms) == 1 and atoms[0][2][0] == "=":
        for _ in range(12):
            a = rng.uniform(-5, 5)
            b = a+rng.uniform(.01, .2)
            if not (defined(p, a) and defined(p, b)) or any(a-1e-3 < s < b+1e-3 for s in special) or not (inside(a) and inside(b)):
                continue
            fa, fb = atoms[0][1](p(a)), atoms[0][1](p(b))
            if abs(p(a)) > 300 or abs(p(b)) > 300 or (fa > 0) == (fb > 0):
                continue
            for _ in range(80):
                m = (a+b)/2
                if not defined(p, m):
                    break
                if (atoms[0][1](p(m)) > 0) == (fa > 0):
                    a = m
                else:
                    b = m
            else:
                checked += 1
                if reader.holds(a, int(abs(p(a))/math.pi*2)+6) is False:
                    return checked, f"the zero x = {a!r} is missing"
    return checked, None


def defined(p, x):
    try:
        return math.isfinite(p(x))
    except (Undefined, ZeroDivisionError, ValueError, OverflowError):
        return False


def forge(rng, answer):
    """Una risposta sbagliata di poco, o None."""
    moves = []
    for m in re.finditer(r" < | \\le ", answer):
        moves.append(answer[:m.start()]+(r" \le " if m[0] == " < " else " < ")+answer[m.end():])
    for m in re.finditer(r"\\(ge|le) (-?\d+) \\land", answer):
        moves.append(answer[:m.start(2)]+str(int(m[2])+1)+answer[m.end(2):])
    for m in re.finditer(r"\\frac\{(\d+)\}\{(\d+)\}|\\frac\{\\pi\}\{(\d+)\}", answer):
        i = 1 if m[1] else 3
        moves.append(answer[:m.start(i)]+str(int(m[i])+1)+answer[m.end(i):])
    parts = answer.split(r" \lor ")
    if len(parts) > 1 and "exists" not in answer:
        moves.append(r" \lor ".join(parts[1:]))
    if r"\nexists" in answer:
        moves.append(r"\forall x \in \mathbb{R}")
    if r"\forall" in answer:
        moves.append(r"\nexists x \in \mathbb{R}")
    return rng.choice(moves) if moves else None


KINDS = ["quadratic", "biquadratic", "power", "polynomial", "reciprocal", "rational", "sum", "root", "logarithm", "exponential", "absolute", "scaled", "nested", "fold"]


def generate(rng, index):
    kind = KINDS[index % len(KINDS)]
    text, p, special = phase(rng, kind)
    claim, atoms, word = condition(rng, text)
    window, domain = None, r"\mathbb{R}"
    if rng.random() < .2:
        a, b = rng.choice([0, 1, -2, -3]), rng.choice([2, 3, 5])
        left, right = rng.random() < .5, rng.random() < .5
        window = (a, b, left, right)
        domain = f"{'[' if left else '('}{a}, {b}{']' if right else ')'}"
    return kind, rf"\{{x \in {domain} \mid {claim}\}}", (p, atoms, word, special, window)


def main():
    if len(sys.argv) != 6:
        raise SystemExit(__doc__)
    engine, checker, seed, count, work = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), Path(sys.argv[5])
    work.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)
    cases = [generate(rng, i) for i in range(count)]
    document, certificates = work/f"phase{seed}.tex", work/f"phase{seed}.cert"
    document.write_text("\\begin{enumerate}\n"+"".join(f"\\item $\\displaystyle {q}$\n" for _, q, _ in cases)+"\\end{enumerate}\n")
    run = subprocess.run([engine, "--certificates", str(certificates), str(document)], cwd=work, text=True, capture_output=True)
    (work/f"phase{seed}.log").write_text(run.stdout+run.stderr)
    if run.returncode < 0:
        raise SystemExit(f"BUG: the engine stopped with signal {-run.returncode}")
    rows = re.findall(r"^\s*\d+\. (PROVED|FALSE|SOLVED|NOT PROVED|UNSUPPORTED)([^\n]*)", run.stdout, re.M)
    if len(rows) != count:
        raise SystemExit(f"GAP: {len(rows)} verdicts for {count} requests")
    bugs = solved = others = points = 0
    by_kind = {k: [0, 0] for k in KINDS}
    for i, ((kind, request, case), (verdict, detail)) in enumerate(zip(cases, rows), 1):
        by_kind[kind][1] += 1
        if verdict != "SOLVED":
            continue
        if not detail.startswith(" by families of preimages of a monotone phase, certificate checked: "):
            others += 1
            continue
        solved += 1
        by_kind[kind][0] += 1
        answer = detail.split(": ", 1)[1]
        answer, note = re.match(r"(.*?)(?: \(((?:\\rho_|r_).*)\))?$", answer).groups()
        try:
            checked, error = compare(case, answer, note or "", rng)
        except ValueError as problem:
            checked, error = 0, f"unreadable answer ({problem})"
        points += checked
        if error:
            bugs += 1
            print(f"BUG {i}: {request}\n    {answer}\n    {error}")
        elif checked < 8:
            print(f"SUSPECT {i}: only {checked} comparisons for {request}")

    # I certificati: quelli veri si accettano, quelli alterati no.
    frames = [f for f in re.findall(r"(?ms)^certificate .*?^end$", certificates.read_text()) if f.startswith("certificate phase-preimage\n")]
    wrong = []
    for frame in frames:
        m = re.search(r"(?m)^answer (\d+) ([0-9a-f]+)$", frame)
        bad = forge(rng, bytes.fromhex(m[2]).decode())
        if bad:
            wrong.append(frame[:m.start()]+f"answer {len(bad)} {bad.encode().hex()}"+frame[m.end():])
    for name, group, want in (("right", frames, "ACCEPTED"), ("wrong", wrong, "REJECTED")):
        if not group:
            continue
        path = work/f"phase{seed}-{name}.cert"
        path.write_text("\n\n".join(group)+"\n")
        out = subprocess.run([checker, str(path)], cwd=work, text=True, capture_output=True).stdout
        (work/f"phase{seed}-{name}.log").write_text(out)
        got = len(re.findall(rf"^\s*\d+\. {want}\b", out, re.M))
        if got != len(group):
            bugs += 1
            print(f"BUG: {len(group)-got} of {len(group)} {name} certificates were not {want}")
    print(f"Seed {seed}: {count} requests, {solved} by the phase method, {others} by other methods, {points} comparisons, "
          f"{len(frames)} certificates accepted, {len(wrong)} forged answers rejected, {bugs} BUG")
    print("  solved/asked by phase: "+", ".join(f"{k} {a}/{b}" for k, (a, b) in by_kind.items()))
    raise SystemExit(1 if bugs else 0)


if __name__ == "__main__":
    main()
