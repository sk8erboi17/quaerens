#!/usr/bin/env python3
"""Oracolo indipendente per le funzioni goniometriche inverse (capitoli 282-284).

Uso:
  python3 -I tools/fuzz/fuzz_inverse.py --engine MOTORE --checker VERIFICATORE \\
      --work /cartella/fuori/dal/repository [--seed N] [--cases N] [--cpu S] MODO

Sette modi.
  requests: genera richieste {x | C}, con C un confronto tra combinazioni di
    \\arcsin, \\arccos e \\arctan di un'espressione elementare (affine, quadrato,
    radice, potenza di e), una costante, un multiplo di \\pi o una retta, anche
    con un intervallo per dominio; confronta la risposta con la condizione in
    molti punti, e negli estremi scritti con la relazione (stretta o no).
  statements: per ogni richiesta risolta chiede "per ogni x, C se e solo se T"
    con T la risposta, che deve essere provato, e con T guastata (un estremo
    incluso o escluso al contrario, un estremo spostato, un pezzo in meno),
    che non deve mai esserlo; chiede anche "per ogni x dell'intervallo, C".
  certificates: guasta i certificati accettati: un'altra sorgente, un'altra
    risposta, un numero cambiato nel figlio. Con una sorgente o una risposta
    diversa il verificatore deve rifiutare.
  waves: come certificates, con il seno, il coseno o la tangente di un'inversa
    al posto dell'inversa: \\cos(\\arcsin u), \\tan(\\arctan u) (282p).
  folds: come requests, con le inverse di una funzione goniometrica di ax + b
    (capitolo 283): le soluzioni sono famiglie in k, lette con k da -12 a 12;
    poi guasta la risposta nel certificato, che va rifiutato.
  names: riscrive la richiesta con i nomi e le scritture del capitolo 284
    (\\operatorname{arctg}, \\operatorname{sen}, 30^{\\circ}, l'intervallo dentro
    la condizione): la risposta deve essere la stessa della scrittura comune.
  fibres: richieste con due parametri, A y^2 + B y + C in relazione con 0, con
    y = x, \\sin x o \\cos x e a volte un polo (capitolo 284d): legge le righe
    della risposta, vuole che per ogni scelta dei parametri ne valga una sola
    e confronta l'insieme con la condizione calcolata con le frazioni, anche
    nelle radici esatte; poi guasta la risposta, che va rifiutata.

L'oracolo non usa il programma: la condizione nasce insieme al testo da un
albero Python e si calcola con le frazioni finché si può, così che un bordo
del dominio come x = 1 sia esatto, e con la virgola mobile per le funzioni. Un
punto in cui i due lati sono troppo vicini si salta, salvo che sia razionale
con denominatore piccolo: lì un divario sotto 10^{-12} è un'uguaglianza. La
risposta si legge con il lettore Python qui sotto.

L'incognita. In requests, statements, folds e names la richiesta si scrive con
una lettera a caso tra x, k, j, t, r, u e n, e la risposta si riporta a x e
all'indice k prima di leggerla: se il motore usa l'incognita anche come indice
dei periodi, è un BUG. In folds la stessa confusione messa a mano nella
risposta va rifiutata.

Righe stampate: BUG quando una risposta o una prova è falsa, o il
verificatore accetta un certificato falsificato; SUSPECT quando la risposta non
si legge. In fondo il conto di quante si decidono, e di quante con il
certificato legato alla sorgente. Solo la libreria standard; i file prodotti
vanno nella cartella --work.
"""
import argparse
from fractions import Fraction as Q
import math
import os
import random
import re
import resource
import subprocess
import sys


class Undefined(Exception):
    """Nel punto un termine non esiste: il confronto è falso."""


class Close(Exception):
    """Il punto è troppo vicino a un bordo per decidere con i numeri."""


# --- L'albero di una condizione: testo e valore nascono insieme. -------------
def frac(q):
    q = Q(q)
    if q.denominator == 1: return str(q.numerator)
    return ("-" if q < 0 else "") + r"\frac{%d}{%d}" % (abs(q.numerator), q.denominator)


def term(q, body, first):
    """q volte body, come addendo."""
    sign = "-" if q < 0 else "" if first else "+"
    size = abs(Q(q))
    return (sign if first else " %s " % sign) + ("" if size == 1 else frac(size) + " ") + body


def argument(rng):
    """Un argomento elementare: (testo, funzione della frazione x)."""
    kind = rng.randrange(8)
    a = Q(rng.choice([1, 1, 2, 3, -1, -2]), rng.choice([1, 1, 1, 2, 3]))
    b = Q(rng.choice([0, 0, 1, -1, 1, 2]), rng.choice([1, 1, 2, 3]))
    line = term(a, "x", True) + ("" if not b else (" + " if b > 0 else " - ") + frac(abs(b)))
    if kind < 3: return "x", lambda x: x
    if kind < 6: return line, lambda x: a * x + b
    if kind == 6:
        c = rng.choice([0, 1])
        return "x^{2}" + (" - 1" if c else ""), lambda x: x * x - c
    def root(x):
        if x < 0: raise Undefined
        r = math.isqrt(x.numerator * x.denominator) if isinstance(x, Q) else 0
        return Q(r, x.denominator) if isinstance(x, Q) and r * r == x.numerator * x.denominator else math.sqrt(x)
    return r"\sqrt{x}", root


def inverse(name, u):
    if name == "arctan": return math.atan(u)
    if not isinstance(u, Q) and abs(abs(u) - 1) < 1e-12: raise Close
    if abs(u) > 1: raise Undefined
    return math.asin(u) if name == "arcsin" else math.acos(u)


WAVES = {"": lambda v: v, "sin": math.sin, "cos": math.cos, "tan": math.tan}


def constant(rng):
    """Un numero, o un multiplo di pi greco: (testo, valore)."""
    if rng.random() < 0.5:
        q = Q(rng.choice([-3, -2, -1, 0, 1, 1, 2, 3]), rng.choice([1, 2, 3, 4]))
        return frac(q), float(q)
    n, d = rng.choice([1, 1, 2, -1]), rng.choice([2, 3, 4, 5, 6, 12])
    g = math.gcd(n, d)
    n, d = n // g, d // g
    top = {1: r"\pi", -1: r"\pi"}.get(n, r"%d\pi" % abs(n))
    return ("-" if n < 0 else "") + (top if d == 1 else r"\frac{%s}{%d}" % (top, d)), n * math.pi / d


RELATIONS = {">": lambda a, b: a > b, r"\ge": lambda a, b: a >= b, "<": lambda a, b: a < b, r"\le": lambda a, b: a <= b, "=": lambda a, b: a == b}


class Condition:
    """L rel R, con L una o due inverse e R una costante o una retta. Con waves
    ogni inversa sta dentro un seno o un coseno, \\arctan anche in una tangente."""
    def __init__(self, rng, waves=False):
        count = rng.choice([1, 1, 1, 2])
        self.parts = []
        for _ in range(count):
            text, value = argument(rng)
            name = rng.choice(["arcsin", "arcsin", "arccos", "arccos", "arctan"])
            self.parts.append((rng.choice([1, 1, 1, 2, -1]) if count > 1 or rng.random() < 0.3 else 1, name, text, value,
                               rng.choice(["sin", "cos"] + ["tan"] * (name == "arctan")) if waves else ""))
        def side(wave, name, text):
            inner = r"\%s%s" % (name, " x" if text == "x" else "(%s)" % text)
            return r"\%s(%s)" % (wave, inner) if wave else inner
        left = "".join(term(c, side(w, n, t), i == 0) for i, (c, n, t, _, w) in enumerate(self.parts))
        self.slope = Q(0)
        right, self.shift = constant(rng)
        if count == 1 and rng.random() < 0.3:
            self.slope = Q(rng.choice([1, 1, -1, 2]), rng.choice([1, 2, 2, 3]))
            q = Q(rng.choice([0, 0, 1, -1]), rng.choice([2, 3, 4]))
            right, self.shift = term(self.slope, "x", True) + ("" if not q else (" + " if q > 0 else " - ") + frac(abs(q))), float(q)
        self.relation = rng.choice([">", ">", "<", "<", r"\ge", r"\le", "="])
        self.low = self.high = None
        self.domain = r"\mathbb{R}"
        if rng.random() < 0.25:
            self.low, self.high = sorted(rng.sample([Q(-1), Q(0), Q(1), Q(1, 2), Q(-1, 2), Q(2)], 2))
            self.closed = rng.random() < 0.5, rng.random() < 0.5
            self.domain = "%s%s,%s%s" % ("[" if self.closed[0] else "(", frac(self.low), frac(self.high), "]" if self.closed[1] else ")")
        self.left, self.right = left, right
        self.text = "%s %s %s" % (left, self.relation, right)

    def gap(self, x):
        return sum(c * WAVES[w](inverse(n, f(x))) for c, n, _, f, w in self.parts) - float(self.slope) * float(x) - self.shift

    def inside(self, x):
        if self.low is None: return True
        return (x > self.low or (x == self.low and self.closed[0])) and (x < self.high or (x == self.high and self.closed[1]))

    def holds(self, x, exact):
        """La condizione nel punto x; Close se i numeri non bastano."""
        if not self.inside(x): return False
        try: gap = self.gap(x)
        except Undefined: return False
        if abs(gap) < 1e-9:
            if not (exact and abs(gap) < 1e-12): raise Close
            gap = 0.0
        return RELATIONS[self.relation](gap, 0.0)


class Fold(Condition):
    """Una o due inverse di sin u, cos u o tan u, con u = a x + b, a confronto
    con una costante o con la stessa funzione goniometrica."""
    def __init__(self, rng):
        a, b = Q(rng.choice([1, 1, 2, 3, -1, -3]), rng.choice([1, 1, 2])), Q(rng.choice([0, 0, 1, -1, 2]), rng.choice([1, 2, 3]))
        self.u = lambda x: float(a) * float(x) + float(b)
        line = term(a, "x", True) + ("" if not b else (" + " if b > 0 else " - ") + frac(abs(b)))
        self.wave = rng.choice(["sin", "cos", "tan"])
        wave = r"\%s%s" % (self.wave, " x" if line == "x" else "(%s)" % line)
        names = ["arctan"] if self.wave == "tan" else rng.sample(["arcsin", "arccos"], rng.choice([1, 1, 2]))
        self.parts = [(rng.choice([1, 1, 2, -1]), n) for n in names]
        self.square = len(names) == 1 and rng.random() < 0.2
        left = "".join(term(c, (r"(\%s(%s))^{2}" if self.square else r"\%s(%s)") % (n, wave), i == 0) for i, (c, n) in enumerate(self.parts))
        right, self.shift = constant(rng)
        self.same = self.wave != "tan" and rng.random() < 0.15
        if self.same: right, self.shift = wave, 0.0
        self.relation = rng.choice([">", ">", "<", "<", r"\ge", r"\le", "="])
        self.low = self.high = None
        self.domain, self.slope = r"\mathbb{R}", Q(0)
        self.text = "%s %s %s" % (left, self.relation, right)

    def gap(self, x):
        """Le inverse si calcolano riducendo u al suo periodo, senza asin."""
        u = self.u(x)
        turn = math.remainder(u, math.pi if self.wave == "tan" else 2 * math.pi)
        if self.wave == "tan" and abs(abs(turn) - math.pi / 2) < 1e-9: raise Close
        sine = turn if abs(turn) <= math.pi / 2 else math.copysign(math.pi, turn) - turn
        value = {("sin", "arcsin"): sine, ("sin", "arccos"): math.pi / 2 - sine, ("cos", "arccos"): abs(turn),
                 ("cos", "arcsin"): math.pi / 2 - abs(turn), ("tan", "arctan"): turn}
        total = sum(c * value[self.wave, n] ** (2 if self.square else 1) for c, n in self.parts)
        return total - self.shift - (0.0 if not self.same else math.sin(u) if self.wave == "sin" else math.cos(u))


def respelled(c):
    """La stessa richiesta con le scritture del capitolo 284."""
    text = c.text
    for name, other in (("arctan", "arctg"), ("sin", "sen"), ("tan", "tg")):
        text = re.sub(r"\\%s(?![a-z])" % name, lambda _: r"\operatorname{%s}" % other, text)
    for d, q in ((2, 90), (3, 60), (4, 45), (5, 36), (6, 30), (12, 15)):
        text = re.sub(r"\\frac\{(\d*)\\pi\}\{%d\}" % d, lambda m: r"%d^{\circ}" % (q * int(m.group(1) or 1)), text)
    domain = "" if c.low is None else r"x \in %s \land " % c.domain
    return r"\{x \in \mathbb{R} \mid %s%s\}" % (domain, text)


# --- La risposta scritta: un lettore delle sole forme che il programma usa. ---
TOKEN = re.compile(r"\s*(\\[a-zA-Z]+|\\[ ,;:!{}]|\d+|.)")


class Reader:
    def __init__(self, text, roots, k=0):
        self.t = [w for w in TOKEN.findall(text) if w not in ("\\ ", "\\,", "\\;", "\\!", "\\:", "\\left", "\\right")]
        self.i, self.roots, self.k = 0, roots, k
    def peek(self): return self.t[self.i] if self.i < len(self.t) else ""
    def take(self, w=None):
        c = self.peek()
        if w is not None and c != w: raise ValueError("expected %r, found %r" % (w, c))
        self.i += 1
        return c
    def group(self):
        if self.peek() != "{": return self.single()
        self.take("{"); v = self.sum(); self.take("}")
        return v
    def single(self):
        c = self.peek()
        if c.isdigit() and len(c) > 1:
            self.t[self.i] = c[1:]
            return float(c[0])
        return self.primary()
    def primary(self):
        c = self.take()
        if c.isdigit(): return float(c)
        if c == "(":
            v = self.sum(); self.take(")")
            return v
        if c == r"\pi": return math.pi
        if c == "k": return float(self.k)
        if c == "e": return math.e
        if c == r"\frac":
            a = self.group()
            return a / self.group()
        if c == r"\sqrt":
            n = 2
            if self.peek() == "[": self.take(); n = self.sum(); self.take("]")
            v = self.group()
            return -((-v) ** (1 / n)) if v < 0 and n % 2 == 1 else v ** (1 / n)
        if c == "r":
            self.take("_"); self.take("{"); k = int(self.take()); self.take("}")
            return self.roots[k]
        f = {r"\sin": math.sin, r"\cos": math.cos, r"\tan": math.tan, r"\arcsin": math.asin, r"\arccos": math.acos, r"\arctan": math.atan, r"\ln": math.log}.get(c)
        if not f: raise ValueError("unknown token %r" % c)
        return f(self.power())
    def power(self):
        v = self.primary()
        if self.peek() == "^": self.take(); v = v ** self.group()
        return v
    def product(self):
        v = self.power()
        while self.peek() in ("(", "k", r"\frac", r"\sqrt", r"\pi", "e", r"\sin", r"\cos", r"\tan", r"\arcsin", r"\arccos", r"\arctan", r"\ln", r"\cdot") or self.peek().isdigit():
            if self.peek() == r"\cdot": self.take()
            v *= self.power()
        return v
    def sum(self):
        sign = 1
        while self.peek() in "+-" and self.peek(): sign = -sign if self.take() == "-" else sign
        v = sign * self.product()
        while self.peek() in ("+", "-"): v = v + self.product() if self.take() == "+" else v - self.product()
        return v


class Pieces(list):
    """I pezzi (basso, incluso, alto, incluso) di una risposta. isolated ha gli
    intervalli dati per le radici r_{i}: nei pezzi una radice è il punto di
    mezzo, quindi in quegli intervalli il confronto non dice nulla."""
    isolated = ()


def read_answer(text, note):
    """I pezzi della risposta, con gli intervalli delle radici isolate."""
    if text.startswith(r"\nexists"): return []
    if text.startswith(r"\forall"): return [(-math.inf, False, math.inf, False)]
    isolated = {int(k): (float(a), float(b)) for a, k, b in re.findall(r"\((-?[\d.e-]+) < r_\{(\d+)\} < (-?[\d.e-]+)\)", note)}
    roots = {k: sum(ends) / 2 for k, ends in isolated.items()}
    pieces = Pieces()
    pieces.isolated = tuple(isolated.values())
    # Una famiglia in k si legge una volta per ogni k.
    for part, k in [(p, k) for k in (range(-12, 13) if "k" in text else (0,)) for p in text.split(r"\lor")]:
        low, high, closed_low, closed_high = -math.inf, math.inf, False, False
        words = re.split(r"(\\le(?![a-z])|\\ge(?![a-z])|\\ne(?![a-z])|<|>|=)", part)
        at = next(i for i in range(0, len(words), 2) if words[i].strip() == "x")
        value = lambda i: Reader(words[i], roots, k).sum()
        if at + 1 < len(words) and words[at + 1] == "=":
            pieces.append((value(at + 2), True, value(at + 2), True)); continue
        if at + 1 < len(words) and words[at + 1] == r"\ne":
            pieces += [(-math.inf, False, value(at + 2), False), (value(at + 2), False, math.inf, False)]; continue
        for side in (at - 2, at + 2):
            if not 0 <= side < len(words): continue
            relation = words[at - 1] if side < at else words[at + 1]
            if ((relation in ("<", r"\le")) == (side < at)): low, closed_low = value(side), relation in (r"\le", r"\ge")
            else: high, closed_high = value(side), relation in (r"\le", r"\ge")
        pieces.append((low, closed_low, high, closed_high))
    return pieces


def member(pieces, x):
    for low, high in getattr(pieces, "isolated", ()):
        if low <= x <= high: raise Close
    for low, a, high, b in pieces:
        for end in (low, high):
            if not math.isinf(end) and 0 < abs(x - end) < 1e-9: raise Close
        if (low < x or (a and abs(x - low) < 1e-15)) and (x < high or (b and abs(x - high) < 1e-15)): return True
    return False


def disagreement(c, pieces):
    """Un punto in cui la condizione e i pezzi non vanno d'accordo, o None."""
    points = {(Q(k, 16), True) for k in range(-80, 81)} | {(Q(k, d), True) for d in (3, 5, 6) for k in range(-3 * d, 3 * d + 1)}
    ends = [e for p in pieces for e in (p[0], p[2]) if abs(e) < 9]
    points |= {(Q(e) + s * Q(1, 10 ** k), False) for e in ends for s in (-1, 1) for k in (3, 6, 8)}
    for x, exact in sorted(points):
        try:
            if c.holds(x, exact) != member(pieces, float(x)): return float(x)
        except Close: continue
    # Un estremo interno dove i due lati si toccano: incluso se e solo se la relazione lo vuole.
    for low, a, high, b in pieces:
        for end, closed in ((low, a), (high, b)):
            if abs(end) >= 9 or low == high: continue
            try: gap = c.gap(float(end))
            except (Undefined, Close): continue
            if abs(gap) < 1e-11 and c.inside(end) and c.low != end != c.high and closed != (c.relation in (r"\ge", r"\le")): return end
    return None


# --- Gli insiemi con i parametri. -----------------------------------------------
def polynomial(rng, size):
    """Un polinomio in a e b: [(coefficiente, grado in a, grado in b)]."""
    shapes = [(0, 0), (1, 0), (0, 1), (2, 0), (1, 1)]
    return [(rng.choice([-3, -2, -1, 1, 1, 2, 4]), i, j) for i, j in rng.sample(shapes, rng.randint(1, size))]


def written(p):
    """Il testo di un polinomio."""
    out = ""
    for k, (c, i, j) in enumerate(p):
        body = "".join(n + ("^{%d}" % d if d > 1 else "") for n, d in (("a", i), ("b", j)) if d)
        out += ("-" if c < 0 else "" if not k else "+") + (str(abs(c)) if abs(c) != 1 or not body else "") + (" " + body if body else "")
    return out


class Fibre:
    """A y^2 + B y + C in relazione con 0, meno il polo y = P se c'è."""
    def __init__(self, rng):
        zero = [(0, 0, 0)]
        self.part = [polynomial(rng, 2) if rng.random() < q else zero for q in (0.6, 0.8, 0.8)]
        if rng.random() < 0.35:
            # (y + u)(m y + v): due radici razionali nei parametri.
            m, u, v = rng.choice([1, 1, 2, -1, 3]), polynomial(rng, 1), polynomial(rng, 2)
            self.part = [[(m, 0, 0)], [(m * c, i, j) for c, i, j in u] + v, [(c * d, i + k, j + l) for c, i, j in u for d, k, l in v]]
        if self.part[0] == zero and self.part[1] == zero: self.part[1] = [(1, 1, 0)]
        self.pole = polynomial(rng, 1) if rng.random() < 0.2 else None
        self.relation = "=" if self.pole else rng.choice([">", r"\ge", "<", r"\le", "="])
        self.y = rng.choice(["x", r"\sin x", r"\cos x"])
        y2 = "x^{2}" if self.y == "x" else self.y.replace(" x", "^{2} x")
        self.text = r" + ".join("(%s)%s" % (written(p), y) for p, y in zip(self.part, (r"\cdot " + y2, r"\cdot " + self.y, "")) if p != zero)
        if self.pole: self.text = r"\frac{%s}{%s - (%s)}" % (self.text, self.y, written(self.pole))
        self.text += " %s 0" % self.relation
    @staticmethod
    def value(p, a, b): return sum((c * a ** i * b ** j for c, i, j in p), Q(0))
    def holds(self, a, b, y):
        v = [self.value(p, a, b) for p in self.part]
        if self.pole and y == self.value(self.pole, a, b): return False
        v = v[0] * y * y + v[1] * y + v[2]
        return {">": v > 0, r"\ge": v >= 0, "<": v < 0, r"\le": v <= 0, "=": v == 0}[self.relation]
    def points(self, rng, a, b):
        """Valori di y: a caso, e le radici esatte con i loro vicini."""
        A, B, C = (self.value(p, a, b) for p in self.part)
        out = [Q(rng.randint(-40, 40), rng.randint(1, 6)) for _ in range(12)] + [Q(0), Q(10 ** 6), Q(-10 ** 6)]
        roots = [] if A or not B else [-C / B]
        D = B * B - 4 * A * C
        if A and D >= 0:
            r = Q(math.isqrt(D.numerator), math.isqrt(D.denominator))
            if r * r == D: roots += [(-B + r) / (2 * A), (-B - r) / (2 * A)]
        if self.pole: roots.append(self.value(self.pole, a, b))
        for r in roots: out += [r, r + Q(1, 10 ** 4), r - Q(1, 10 ** 4)]
        return out


class FibreReader(Reader):
    """Le espressioni nei parametri, con \\min, \\max e \\pm."""
    def __init__(self, text, env, pm=1):
        super().__init__(text, {}); self.env = env
        self.t = [("+" if pm > 0 else "-") if w == r"\pm" else w for w in self.t]
    def primary(self):
        c = self.peek()
        if c in self.env: self.take(); return float(self.env[c])
        if c in (r"\min", r"\max"):
            self.take(); self.take("("); u = self.sum(); self.take(","); v = self.sum(); self.take(")")
            return (min if c == r"\min" else max)(u, v)
        if c == r"\sqrt":
            self.take(); v = self.group()
            if v < -1e-9: raise Undefined
            return math.sqrt(max(v, 0))
        return super().primary()
    def product(self):
        v = self.power()
        while self.peek() in self.env or self.peek() in ("(", r"\frac", r"\sqrt", r"\cdot", r"\min", r"\max") or self.peek().isdigit():
            if self.peek() == r"\cdot": self.take()
            v *= self.power()
        return v
    def whole(self):
        v = self.sum()
        if self.peek(): raise ValueError("trailing %r" % self.peek())
        return v


def top_split(text, mark):
    """Divide text dove mark sta fuori dalle parentesi, graffe comprese."""
    out, depth, start, i = [], 0, 0, 0
    while i < len(text):
        if depth == 0 and text.startswith(mark, i): out.append(text[start:i]); i += len(mark); start = i; continue
        if text[i] in "([{": depth += 1
        elif text[i] in ")]}": depth -= 1
        i += 1
    return out + [text[start:]]


def in_set(text, env, y):
    """y sta nell'insieme scritto? Per ogni scelta dei parametri vale una riga sola."""
    near = lambda u, v: abs(u - v) < 1e-9 * max(1, abs(v))
    if text.endswith(")") and r"\setminus(" in text:
        body, removed = text[:-1].rsplit(r"\setminus(", 1)
        return in_set(body, env, y) and not in_set(removed, env, y)
    if text.startswith(r"\begin{cases}"):
        found = None
        for row in text[len(r"\begin{cases}"):-len(r"\end{cases}")].split(r"\\"):
            body, guard = row.split("&")
            true = True
            for g in guard.split(r"\land"):
                left, relation, right = re.split(r"(\\le(?![a-z])|\\ge(?![a-z])|\\ne(?![a-z])|<|>|=)", g)
                d = FibreReader(left, env).whole() - FibreReader(right, env).whole()
                d = 0 if abs(d) < 1e-12 else d
                true &= {"<": d < 0, ">": d > 0, "=": d == 0, r"\le": d <= 0, r"\ge": d >= 0, r"\ne": d != 0}[relation]
            if not true: continue
            if found is not None: raise ValueError("two rows hold together")
            found = in_set(body, env, y)
        if found is None: raise ValueError("no row holds")
        return found
    if text == r"\varnothing": return False
    if text.startswith(r"\mathbb{R}"):
        return text == r"\mathbb{R}" or not in_set(text[len(r"\mathbb{R}\setminus"):], env, y)
    if text.startswith(r"\{"):
        return any(near(FibreReader(e, env, pm).whole(), y) for e in top_split(text[2:-2], ",") for pm in (1, -1))
    inside = False
    for piece in re.split(r"\\cup", text):
        low, high = top_split(piece[1:-1], ",")
        if low != r"-\infty":
            v = FibreReader(low, env).whole()
            if near(v, y):
                if piece[0] != "[": continue
            elif y < v: continue
        if high != r"+\infty":
            v = FibreReader(high, env).whole()
            if near(v, y):
                if piece[-1] != "]": continue
            elif y > v: continue
        inside = True
    return inside


def fibre_difference(rng, c, text):
    """Una terna (a, b, y) in cui l'insieme scritto e la condizione differiscono, o None."""
    grid = [(Q(p), Q(q)) for p in range(-3, 4) for q in range(-3, 4)] + [(Q(rng.randint(-20, 20), rng.randint(1, 5)), Q(rng.randint(-20, 20), rng.randint(1, 5))) for _ in range(40)]
    for a, b in grid:
        env = {"a": a, "b": b}
        for y in c.points(rng, a, b):
            try: written_in = in_set(text, env, float(y))
            except (Undefined, ValueError, ZeroDivisionError, IndexError) as e: return (str(a), str(b), repr(e))
            if written_in != c.holds(a, b, y): return (str(a), str(b), str(y))
    return None


def fibre_spoiled(rng, text):
    """Risposte parametriche con un errore solo."""
    out = []
    for old, new in ((r"\min", r"\max"), (r"\max", r"\min"), (">", "<"), ("<", ">"), (">", r"\ge"), ("<", r"\le"), (r"\ge", ">"), (r"\le", "<"), (r"\ne", "="), ("-", "+"), ("+", "-"), ("a", "b"), ("b", "a"),
                     (r"\mathbb{R}", r"\varnothing"), (r"\varnothing", r"\mathbb{R}"), ("(", "["), (")", "]"), ("[", "("), ("]", ")"), (r"\pm", ""), (r"-\sqrt", r"\sqrt"), (r"\sqrt", r"-\sqrt")):
        at = [m.start() for m in re.finditer(re.escape(old) + (r"(?![a-z])" if old[0] == "\\" or old.isalpha() else ""), text) if not old.isalpha() or not re.search(r"\\[a-z]*(\{[a-z]*)?$", text[:m.start()])]
        if at: k = rng.choice(at); out.append(text[:k] + new + text[k + len(old):])
    for m in re.finditer(r"\d+", text): out.append(text[:m.start()] + str(int(m.group()) + 1) + text[m.end():])
    rows = text.split(r"\\")
    if len(rows) > 2: k = rng.randrange(1, len(rows) - 1); out.append(r"\\".join(rows[:k] + rows[k + 1:]))
    return [t for t in out if t != text]


def fibres(o, rng, run):
    """Il modo fibres: ritorna il conto."""
    count = dict(cases=0, decided=0, folded=0, bugs=0, forged=0, rejected=0, harmless=0)
    def bug(*what): count["bugs"] += 1; print("BUG", *what, flush=True)
    for _ in range(o.cases):
        c = Fibre(rng)
        request = r"\forall a, b \in \mathbb{R}\ \{x \in \mathbb{R} \mid %s\}" % c.text
        word, _, _, cert = run.ask(request)
        count["cases"] += 1; count["decided"] += word == "SOLVED"
        if word != "SOLVED" or not cert.startswith("certificate parameter-fibres") or "\nfolded " not in cert:
            print("other", word, cert.split("\n")[0], request); continue
        count["folded"] += 1
        answer = unhex(cert, "answer")
        # Con y = \sin x o \cos x l'insieme di y sta fra "\xi\in(" e ")\cap[-1,1]".
        head, tail = (r"\xi\in(", r")\cap[-1,1]") if r"\xi\in(" in answer else ("", "")
        first = answer.index(head) + len(head); last = answer.rindex(tail) if tail else len(answer)
        where = fibre_difference(rng, c, answer[first:last])
        if where: bug(request, "->", answer, "at", where); continue
        for text in rng.sample(*(lambda s: (s, min(12, len(s))))(fibre_spoiled(rng, answer[first:last]))):
            count["forged"] += 1
            if not run.accepted(rehex(cert, "answer", answer[:first] + text + answer[last:]), "forged.cert"): count["rejected"] += 1
            elif fibre_difference(rng, c, text) is None: count["harmless"] += 1
            else: bug("accepted with another answer:", text, "for", request)
    return count


def renamed(text, old, new):
    """text con la lettera old, da sola, al posto della quale sta new; r_{i} non è la lettera r."""
    return re.sub(r"(?<![A-Za-z\\])%s(?![A-Za-z_])" % old, new, text)


# --- Il programma. -------------------------------------------------------------
class Runner:
    def __init__(self, o): self.o, self.n, self.letter, self.clashes = o, 0, "x", 0
    def spelled(self, text):
        """Un testo in x, con l'indice k, nella lettera del caso."""
        if self.letter == "k": text = renamed(text, "k", "j")
        return renamed(text, "x", self.letter)
    def plain(self, text):
        """Il contrario di spelled()."""
        text = renamed(text, self.letter, "x")
        return renamed(text, "j", "k") if self.letter == "k" else text
    def ask(self, formula):
        """(verdetto, risposta, nota, certificato) di un enunciato in x."""
        formula = self.spelled(formula)
        self.n += 1
        base = os.path.join(self.o.work, "case%d" % self.n)
        with open(base + ".tex", "w") as f: f.write("\\begin{enumerate}\n\\item $\\displaystyle %s$\n\\end{enumerate}\n" % formula)
        if os.path.exists(base + ".cert"): os.remove(base + ".cert")
        limit = lambda: resource.setrlimit(resource.RLIMIT_CPU, (self.o.cpu, self.o.cpu))
        p = subprocess.run([self.o.engine, "--certificates", base + ".cert", base + ".tex"], cwd=self.o.work, capture_output=True, text=True, preexec_fn=limit)
        line = next((l.strip()[3:] for l in p.stdout.splitlines() if l.strip().startswith("1. ")), "")
        cert = open(base + ".cert").read() if os.path.exists(base + ".cert") else ""
        word = line.split(" ")[0].rstrip(":;") if line else "TIMEOUT"
        answer, note = "", line
        if word == "SOLVED":
            answer = line.split(": ", 1)[1]
            cut = re.search(r" \((?=r_\{|the |;|[jk] integer)", answer)
            if cut: answer = answer[:cut.start()]
            if re.search(r"(?<![A-Za-z\\])%s\\pi" % self.letter, answer):
                self.clashes += 1; print("BUG the unknown is the index:", formula, "->", answer, flush=True)
            answer = self.plain(answer)
        return word, answer.strip(), note, cert
    def accepted(self, text, name):
        path = os.path.join(self.o.work, name)
        with open(path, "w") as f: f.write(text)
        p = subprocess.run([self.o.checker, path], capture_output=True, text=True)
        return p.returncode == 0


def spoiled(rng, answer):
    """La risposta con un errore, o None: un estremo girato, spostato o un pezzo in meno."""
    ways = []
    if re.search(r"<|\\le(?![a-z])", answer):
        ways.append(lambda: (lambda m: answer[:m.start()] + (r"\le" if m.group() == "<" else "<") + answer[m.end():])(rng.choice(list(re.finditer(r"<|\\le(?![a-z])", answer)))))
    if r"\lor" in answer:
        pieces = answer.split(r"\lor")
        ways.append(lambda: (lambda k: r"\lor".join(pieces[:k] + pieces[k + 1:]))(rng.randrange(len(pieces))))
    if re.search(r"\d", answer):
        ways.append(lambda: (lambda m: answer[:m.start()] + str(int(m.group()) + 1) + answer[m.end():])(rng.choice(list(re.finditer(r"\d+", answer)))))
    return rng.choice(ways)().strip() if ways else None


def unhex(certificate, key):
    m = re.search(r"^%s (\d+) ([0-9a-f]+)$" % key, certificate, re.M)
    return bytes.fromhex(m.group(2)).decode() if m else None


def rehex(certificate, key, text):
    return re.sub(r"^%s \d+ [0-9a-f]+$" % key, lambda _: "%s %d %s" % (key, len(text.encode()), text.encode().hex()), certificate, count=1, flags=re.M)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--engine", required=True); p.add_argument("--checker", required=True); p.add_argument("--work", required=True)
    p.add_argument("--seed", type=int, default=1); p.add_argument("--cases", type=int, default=60); p.add_argument("--cpu", type=int, default=10)
    p.add_argument("mode", choices=["requests", "statements", "certificates", "folds", "names", "fibres", "waves"])
    o = p.parse_args()
    for name in ("engine", "checker", "work"): setattr(o, name, os.path.abspath(getattr(o, name)))
    os.makedirs(o.work, exist_ok=True)
    # Le lettere hanno un generatore loro: i casi di un seme restano quelli.
    rng, letters, run = random.Random(o.seed), random.Random(o.seed), Runner(o)
    count = dict(cases=0, decided=0, bound=0, isolated=0, bugs=0, suspect=0, statements=0, proved=0, spoiled=0, forged=0, rejected=0, harmless=0)
    def bug(*what): count["bugs"] += 1; print("BUG", *what, flush=True)
    if o.mode == "fibres": count = fibres(o, rng, run)
    for _ in range(0 if o.mode == "fibres" else o.cases):
        c = Fold(rng) if o.mode == "folds" or (o.mode == "names" and rng.random() < 0.4) else Condition(rng, o.mode == "waves")
        request = r"\{x \in %s \mid %s\}" % (c.domain, c.text)
        if o.mode not in ("certificates", "waves"): run.letter = letters.choice("xxkkjtrun")
        word, answer, note, cert = run.ask(request)
        count["cases"] += 1
        if word != "SOLVED":
            print("open", word, request); continue
        count["decided"] += 1
        bound = cert.startswith("certificate inverse-solutions")
        count["bound"] += bound
        count["isolated"] += "r_{" in answer
        try: pieces = read_answer(answer, note)
        except (ValueError, KeyError, StopIteration, ZeroDivisionError) as e:
            count["suspect"] += 1; print("SUSPECT", request, "->", answer, e); continue
        x = disagreement(c, pieces)
        if x is not None: bug(request, "->", answer, "at", x)
        if o.mode == "names":
            other = respelled(c)
            word, same, _, text = run.ask(other)
            count["statements"] += 1; count["proved"] += word == "SOLVED" and same == answer
            if word == "SOLVED" and same != answer:
                try: x = disagreement(c, read_answer(same, note))
                except (ValueError, KeyError, StopIteration, ZeroDivisionError): x = "unreadable"
                if x is not None: bug(other, "->", same, "but", answer, "at", x)
            elif word != "SOLVED": print("open", word, other)
        if o.mode == "folds" and "k" in answer and bound:
            wrong = [spoiled(rng, answer), answer.replace(r"k\pi", r"2k\pi"), answer.replace("2k", "k"), answer.replace("k", "(k+1)"), answer + r" \lor x = k\pi"]
            for text in wrong:
                if not text or text == answer: continue
                count["forged"] += 1
                if not run.accepted(rehex(cert, "answer", run.spelled(text)), "forged.cert"): count["rejected"] += 1; continue
                try: same = disagreement(c, read_answer(text, note)) is None
                except (ValueError, KeyError, StopIteration, ZeroDivisionError): same = False
                if not same: bug("accepted with another answer:", text, "for", request)
                count["harmless"] += same
            count["forged"] += 1
            text = renamed(answer, "k", "x").replace("x", run.letter)
            if not run.accepted(rehex(cert, "answer", text), "forged.cert"): count["rejected"] += 1
            else: bug("accepted with the unknown as the index:", text, "for", request)
        if not bound: print("unbound", request, "->", answer)
        if o.mode == "statements" and "r_{" not in answer and c.domain == r"\mathbb{R}" and pieces and not math.isinf(pieces[0][0] - pieces[-1][2]):
            for text, true in ((answer, True), (spoiled(rng, answer), False)):
                if not text: continue
                word, _, _, _ = run.ask(r"\forall x \in \mathbb{R}\ (%s \iff %s)" % (c.text, text))
                if true: count["statements"] += 1; count["proved"] += word == "PROVED"
                else: count["spoiled"] += 1
                if true and word == "FALSE": bug("a true equivalence refuted:", c.text, "<=>", text)
                # Un guasto che non cambia l'insieme (2/4 per 1/2) non è un errore.
                if not true and word == "PROVED":
                    try: same = disagreement(c, read_answer(text, "")) is None
                    except (ValueError, KeyError, StopIteration, ZeroDivisionError): same = False
                    if not same: bug("a spoiled equivalence proved:", c.text, "<=>", text)
        if o.mode == "statements" and c.low is not None:
            word, _, _, _ = run.ask(r"\forall x \in %s\ (%s)" % (c.domain, c.text))
            inside, holds = [Q(k, 48) for k in range(-96, 97) if c.inside(Q(k, 48))], []
            for x in inside:
                try: holds.append(c.holds(x, True))
                except Close: pass
            count["statements"] += 1; count["proved"] += word == "PROVED"
            if word == "PROVED" and not all(holds): bug("a false universal proved:", c.domain, c.text)
            if word == "FALSE" and all(holds) and disagreement(c, [(float(c.low), c.closed[0], float(c.high), c.closed[1])]) is None: bug("a true universal refuted:", c.domain, c.text)
        if o.mode in ("certificates", "waves") and bound:
            source = unhex(cert, "source")
            others = [source.replace(a, b, 1) for a, b in ((r"\arcsin", r"\arccos"), (r"\arccos", r"\arcsin"), (r"\arctan", r"\arcsin"), (r"\ge", ">"), (r"\le", "<"), (" > ", r" \ge "),
                      (" < ", r" \le "), (r"\mathbb{R}", "[0,1]"), (r"\}", r" \land x > 0\}"), ("x^{2}", "x^{4}"))]
            others += [source[:m.start()] + str(int(m.group()) + 1) + source[m.end():] for m in re.finditer(r"\d+", source)]
            for k, text in enumerate(t for t in others if t != source):
                count["forged"] += 1
                if not run.accepted(rehex(cert, "source", text), "forged.cert"): count["rejected"] += 1; continue
                # x > 0 su un intervallo già positivo non cambia l'insieme.
                same = text.endswith(r" \land x > 0\}") and c.low is not None and (c.low > 0 or (c.low == 0 and not c.closed[0]))
                count["harmless"] += same
                if not same: bug("accepted with another source:", text, "from", source)
            wrong = spoiled(rng, answer)
            if wrong and wrong != answer:
                both = rehex(cert, "answer", wrong)
                for text in (both, both.replace("\nanswer %s\n" % answer, "\nanswer %s\n" % wrong)):
                    count["forged"] += 1
                    if run.accepted(text, "forged.cert"): bug("accepted with another answer:", wrong, "for", source)
                    else: count["rejected"] += 1
            # Un numero del figlio cambiato: se passa, la tesi è ancora quella vera.
            start = cert.index("certificate transcendental")
            places = [m for m in re.finditer(r"(?<![\w.{])-?\d+(?![\w}])", cert) if m.start() > start and "answer" not in cert[cert.rfind("\n", 0, m.start()):m.start()]]
            for m in rng.sample(places, min(6, len(places))):
                count["forged"] += 1
                if run.accepted(cert[:m.start()] + str(int(m.group()) + rng.choice([-1, 1, 2])) + cert[m.end():], "forged.cert"): count["harmless"] += 1
                else: count["rejected"] += 1
    if o.mode != "fibres": count["bugs"] += run.clashes
    print("seed %d %s:" % (o.seed, o.mode), ", ".join("%s %d" % kv for kv in count.items()))
    return 1 if count["bugs"] else 0


if __name__ == "__main__":
    sys.exit(main())
