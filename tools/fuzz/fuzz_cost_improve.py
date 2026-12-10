"""Fuzzing differenziale dei costi e dei miglioramenti (Quaerens CS, capitoli C16-C19 di main.c).

Uso:
    python3 -I fuzz_cost_improve.py <mathresearcher> <seme> <quante> <cartella di lavoro> [thresholds]

Genera richieste

    \\forall ... \\in \\mathbb{Z}\\ \\mathbf{cost}(+) = a, ...;\\ \\mathbf{cost}\\ ?\\ [P]\\ C\\ [Q]
    \\forall ... \\in \\mathbb{Z}\\ \\mathbf{cost}(+) = a, ...;\\ \\mathbf{improve}\\ [P]\\ C\\ [Q]

con un modello di costo a caso (i prezzi delle operazioni tra 0 e 6, la
divisione più cara) e un programma di queste famiglie:

  - F1, una somma: s := 0; i := 0; un ciclo che aggiunge un polinomio di
    grado al più 2 in i; Q dice la somma chiusa (calcolata qui con le
    frazioni);
  - F2, due cicli annidati che contano coppie i < j, con un peso;
  - F3, un polinomio in x di grado 2-4 scritto sviluppato (Horner);
  - F4, due primitive con lo stesso contratto e costi lineari diversi, e
    una chiamata della più cara (lo scambio, anche condizionato).

L'oracolo è indipendente dal motore: un interprete del sottoinsieme del
linguaggio, scritto qui, con il contatore della semantica dei costi
(capitolo C16 di main.c, (a)-(c)), che esegue il programma C e, per un
miglioramento, il programma C' letto dalla risposta, su ingressi fino a
40, oltre la finestra delle esecuzioni del motore.

  - BUG: una risposta RISOLTO che sbaglia: il costo dichiarato di C non è
    quello che l'interprete conta, o C' dà un'uscita diversa da C, o C'
    dove si dice più economico costa di più.
  - SUSPECT: il costo dichiarato di C' non torna con il conto di qui: può
    essere una differenza di lettura dell'albero (il lettore del motore
    piega le costanti), da guardare a mano.
  - OK: tutto torna, o il verdetto non è RISOLTO (non promette nulla).

Con il quinto argomento thresholds le richieste sono tutte della famiglia
F5: due primitive come in F4, con la soglia T oltre la quale la seconda costa
meno messa a caso in tre classi di grandezza (small fino a 100, medium da
10^3 a 10^5, far da 10^6 a 10^12), e un quarto di richieste in cui la seconda
non costa mai meno. Cinque forme: linear (due costi lineari che si
incrociano in T), constant (la prima costa una costante, la seconda scende
con n), offset (la prima costa 200000 + n o un'altra costante grande più n,
la seconda una costante), allowed (la seconda costa sempre meno, ma la sua
precondizione è n \\ge T); e below (dal 10 dicembre 2026: la seconda costa
meno proprio per n \\le T - 1, e più oltre, così lo scambio conviene solo
sotto la soglia; la regione dichiarata ha allora anche n \\le h, e l'oracolo
controlla il costo tra i due estremi). L'interprete controlla le precondizioni delle
primitive: una chiamata fuori dalla sua è un BUG. L'oracolo esegue C e C' anche attorno alla soglia e
lontano (T - 1, T, T + 1, 2T, 10T): la risposta deve dare le stesse uscite, e
costare meno dove dice di costare meno. In fondo, per classe, quante
richieste con un miglioramento lo hanno trovato, e quante senza lo hanno
rifiutato. Il 9 dicembre 2026 lo scambio con la soglia oltre 8192 non si
trovava: il costo di C' nella regione n \\ge T non si osservava mai.

Una riga per richiesta, e il riassunto in fondo. I file vanno nella
cartella di lavoro, mai nel repository.
"""

import os
import random
import re
import subprocess
import sys
from fractions import Fraction

OPS = ["+", "-", "\\cdot", "\\operatorname{div}", ":=", "<", "\\mathbf{while}"]


# --- Il modello di costo --------------------------------------------------------

def random_model(rng):
    """Un modello: un prezzo per ogni operazione nominata."""
    model = {op: rng.randint(0, 6) for op in OPS}
    model["\\operatorname{div}"] = rng.randint(1, 30)
    return model


def model_text(model):
    return ",\\ ".join("\\mathbf{cost}(%s) = %d" % (op, c) for op, c in model.items())


# --- Le espressioni: lettura e valore con il costo ------------------------------

def num(v):
    return ("num", v)


def const(e):
    """Il valore di una costante (un numero o l'opposto di un numero), o None."""
    if e[0] == "num":
        return e[1]
    if e[0] == "neg" and e[1][0] == "num":
        return -e[1][1]
    return None


def binary(op, a, b):
    """Il nodo op(a, b) con le semplificazioni del capitolo C3 di main.c."""
    x, y = const(a), const(b)
    if x is not None and y is not None and op in ("add", "sub", "mul"):
        v = x + y if op == "add" else x - y if op == "sub" else x * y
        return num(v) if v >= 0 else ("neg", num(-v))
    if op == "add" and b[0] == "neg":
        return ("sub", a, b[1])
    if op == "sub" and b[0] == "neg":
        return ("add", a, b[1])
    return (op, a, b)


class Reader:
    """Un lettore del sottoinsieme che le risposte del motore usano."""

    def __init__(self, text):
        self.t = text
        self.p = 0

    def space(self):
        while True:
            moved = False
            while self.p < len(self.t) and self.t[self.p].isspace():
                self.p += 1
                moved = True
            for s in ("\\ ", "\\,", "\\;"):
                if self.t.startswith(s, self.p):
                    self.p += len(s)
                    moved = True
            if not moved:
                return

    def accept(self, word):
        self.space()
        if self.t.startswith(word, self.p):
            end = self.p + len(word)
            if word[-1].isalpha() and end < len(self.t) and self.t[end].isalpha():
                return False
            self.p = end
            return True
        return False

    def expect(self, word):
        if not self.accept(word):
            raise ValueError("expected %s at %r" % (word, self.t[self.p:self.p + 30]))

    def atom(self):
        self.space()
        if self.accept("("):
            e = self.sum()
            self.expect(")")
        elif self.accept("\\operatorname{"):
            end = self.t.index("}", self.p)
            name = self.t[self.p:end]
            self.p = end + 1
            self.expect("(")
            args = [self.sum()]
            while self.accept(","):
                args.append(self.sum())
            self.expect(")")
            e = ("call", name, args)
        elif self.p < len(self.t) and self.t[self.p].isdigit():
            start = self.p
            while self.p < len(self.t) and self.t[self.p].isdigit():
                self.p += 1
            e = num(int(self.t[start:self.p]))
        elif self.p < len(self.t) and self.t[self.p].isalpha():
            e = ("var", self.t[self.p])
            self.p += 1
        else:
            raise ValueError("no atom at %r" % self.t[self.p:self.p + 30])
        if self.accept("^{"):
            start = self.p
            end = self.t.index("}", self.p)
            e = ("pow", e, int(self.t[start:end]))
            self.p = end + 1
        return e

    def term(self):
        e = self.atom()
        while True:
            if self.accept("\\cdot"):
                e = binary("mul", e, self.atom())
            elif self.accept("\\operatorname{div}"):
                e = binary("div", e, self.atom())
            else:
                self.space()
                if self.p < len(self.t) and (self.t[self.p] == "(" or (self.t[self.p].isalpha() and self.t[self.p] != "e")
                                             or self.t.startswith("\\operatorname{", self.p)) and not self.t.startswith("\\operatorname{div}", self.p):
                    e = binary("mul", e, self.atom())
                else:
                    return e

    def sum(self):
        e = ("neg", self.term()) if self.accept("-") else self.term()
        while True:
            if self.accept("+"):
                e = binary("add", e, self.term())
            elif self.accept("-"):
                e = binary("sub", e, self.term())
            else:
                return e

    def cond(self):
        parts = [self.comparison()]
        while self.accept("\\land"):
            parts.append(self.comparison())
        c = parts[0]
        for q in parts[1:]:
            c = ("and", c, q)
        return c

    def comparison(self):
        left = self.sum()
        for rel in ("\\ge", "\\le", "\\ne", "<", ">", "="):
            if self.accept(rel):
                return ("cmp", rel, left, self.sum())
        raise ValueError("no relation at %r" % self.t[self.p:self.p + 30])

    def command(self):
        cmds = [self.simple()]
        while self.accept(";"):
            cmds.append(self.simple())
        return ("seq", cmds)

    def simple(self):
        if self.accept("\\mathbf{if}"):
            test = self.cond()
            self.expect("\\mathbf{then}")
            first = self.command()
            second = ("seq", [])
            if self.accept("\\mathbf{else}"):
                second = self.command()
            self.expect("\\mathbf{fi}")
            return ("if", test, first, second)
        if self.accept("\\mathbf{while}"):
            test = self.cond()
            # Le annotazioni non si eseguono: si salta fino a \mathbf{do}.
            self.p = self.t.index("\\mathbf{do}", self.p) + len("\\mathbf{do}")
            body = self.command()
            self.expect("\\mathbf{od}")
            return ("while", test, body)
        letters = []
        while True:
            self.space()
            letters.append(self.t[self.p])
            self.p += 1
            if not self.accept(","):
                break
        self.expect(":=")
        self.space()
        if self.t.startswith("\\operatorname{", self.p) and not self.t.startswith("\\operatorname{div}", self.p):
            call = self.atom()
            return ("call", letters, call)
        values = [self.sum()]
        while self.accept(","):
            values.append(self.sum())
        return ("assign", letters, values)


class Machine:
    """L'interprete con il contatore: model i prezzi, prims le primitive
    (nome -> (parametri, formula del costo, funzione del risultato))."""

    def __init__(self, model, prims):
        self.model = model
        self.prims = prims
        self.cost = 0

    def pay(self, op, times=1):
        self.cost += self.model.get(op, 0) * times

    def value(self, e, s):
        k = e[0]
        if k == "num":
            return e[1]
        if k == "fn":
            return e[1](s.get("n", 0), s.get("k", 0))
        if k == "var":
            return s[e[1]]
        if k == "neg":
            if e[1][0] != "num":
                self.pay("-")
            return -self.value(e[1], s)
        if k == "pow":
            if e[2] > 1:
                self.pay("\\cdot", e[2] - 1)
            return self.value(e[1], s) ** e[2]
        if k in ("add", "sub", "mul", "div"):
            self.pay({"add": "+", "sub": "-", "mul": "\\cdot", "div": "\\operatorname{div}"}[k])
            a, b = self.value(e[1], s), self.value(e[2], s)
            if k == "div":
                if b == 0:
                    raise ZeroDivisionError
                q = a // b if b > 0 else -((-a) // b)
                return q if a - b * q >= 0 else q + (1 if b < 0 else -1)
            return a + b if k == "add" else a - b if k == "sub" else a * b
        if k == "call":
            params, formula, result = self.prims[e[1]][:3]
            args = [self.value(a, s) for a in e[2]]
            inner = dict(zip(params, args))
            # La precondizione della primitiva, se la famiglia la dà: una chiamata fuori è un errore.
            if len(self.prims[e[1]]) > 3 and not self.prims[e[1]][3](*args):
                raise ValueError("%s called outside its precondition" % e[1])
            self.cost += Machine(self.model, self.prims).value(formula, inner)
            return result(*args)
        raise ValueError(k)

    def holds(self, c, s):
        if c[0] == "and":
            return self.holds(c[1], s) and self.holds(c[2], s)
        self.pay(c[1])
        a, b = self.value(c[2], s), self.value(c[3], s)
        return {"\\ge": a >= b, "\\le": a <= b, "\\ne": a != b, "<": a < b, ">": a > b, "=": a == b}[c[1]]

    def run(self, c, s, steps):
        k = c[0]
        if k == "seq":
            for d in c[1]:
                self.run(d, s, steps)
        elif k == "assign":
            self.pay(":=", len(c[1]))
            vals = [self.value(v, s) for v in c[2]]
            for l, v in zip(c[1], vals):
                s[l] = v
        elif k == "call":
            v = self.value(c[2], s)
            s[c[1][0]] = v
        elif k == "if":
            self.pay("\\mathbf{if}")
            self.run(c[2] if self.holds(c[1], s) else c[3], s, steps)
        elif k == "while":
            while True:
                steps[0] -= 1
                if steps[0] < 0:
                    raise TimeoutError
                self.pay("\\mathbf{while}")
                if not self.holds(c[1], s):
                    break
                self.run(c[2], s, steps)


# --- Le famiglie ------------------------------------------------------------------

def poly_fit(points):
    """Il polinomio (coefficienti Fraction, dal grado 0) per i punti (x, y),
    con l'interpolazione di Lagrange sviluppata."""
    n = len(points)
    coef = [Fraction(0)] * n
    for i, (xi, yi) in enumerate(points):
        basis = [Fraction(1)]
        denom = Fraction(1)
        for j, (xj, _) in enumerate(points):
            if j == i:
                continue
            basis = [Fraction(0)] + basis
            for k in range(len(basis) - 1):
                basis[k] -= xj * basis[k + 1]
            denom *= xi - xj
        for k in range(len(basis)):
            coef[k] += yi * basis[k] / denom
    while len(coef) > 1 and coef[-1] == 0:
        coef.pop()
    return coef


def poly_text(coef, x):
    """d p, scritto con coefficienti interi, e d."""
    d = 1
    for c in coef:
        d = d * c.denominator // __import__("math").gcd(d, c.denominator)
    parts = []
    for k in range(len(coef) - 1, -1, -1):
        c = coef[k] * d
        if c == 0:
            continue
        v = int(c)
        sign = " - " if v < 0 else " + "
        v = abs(v)
        body = ("" if v == 1 and k else str(v)) + ("" if k == 0 else x if k == 1 else "%s^{%d}" % (x, k))
        parts.append((sign, body))
    if not parts:
        return d, "0"
    text = ("-" if parts[0][0] == " - " else "") + parts[0][1] + "".join(s + b for s, b in parts[1:])
    return d, text


def family_sum(rng):
    c = [rng.randint(0, 4) for _ in range(3)]
    if not any(c):
        c[1] = 1
    term = " + ".join(t for t in ["%di^{2}" % c[2] if c[2] else "", "%di" % c[1] if c[1] else "", "%d" % c[0] if c[0] else ""] if t)
    pts = [(n, sum(c[2] * i * i + c[1] * i + c[0] for i in range(n))) for n in range(5)]
    d, closed = poly_text(poly_fit(pts), "n")
    post = "%ss = %s" % (d if d != 1 else "", closed)
    prog = ("s := 0;\\ i := 0;\\ \\mathbf{while}\\ i < n\\ \\mathbf{invariant}\\ 0 \\le i \\le n\\ \\mathbf{decreases}\\ n - i\\ "
            "\\mathbf{do}\\ s := s + %s;\\ i := i + 1\\ \\mathbf{od}" % term)
    return "i, n, s", "", "n \\ge 0", prog, post, ["n"], {}


def family_pairs(rng):
    w, gap = rng.randint(1, 3), rng.randint(1, 2)
    pts = [(n, sum(w for i in range(n) for j in range(i + gap, n))) for n in range(6)]
    d, closed = poly_text(poly_fit(pts), "n")
    post = "%sc = %s" % (d if d != 1 else "", closed)
    prog = ("c := 0;\\ i := 0;\\ \\mathbf{while}\\ i < n\\ \\mathbf{invariant}\\ 0 \\le i \\le n\\ \\mathbf{decreases}\\ n - i\\ \\mathbf{do}\\ "
            "j := i + %d;\\ \\mathbf{while}\\ j < n\\ \\mathbf{invariant}\\ i + %d \\le j \\land i < n \\land (j \\le n \\lor j = i + %d)\\ "
            "\\mathbf{decreases}\\ n - j\\ \\mathbf{do}\\ c := c + %d;\\ j := j + 1\\ \\mathbf{od};\\ i := i + 1\\ \\mathbf{od}" % (gap, gap, gap, w))
    return "i, j, n, c", "", "n \\ge 0", prog, post, ["n"], {}


def family_horner(rng):
    degree = rng.randint(2, 4)
    coef = [rng.randint(1, 9) for _ in range(degree + 1)]
    text = " + ".join(("%dx^{%d}" % (coef[k], k)) if k > 1 else ("%dx" % coef[k]) if k == 1 else str(coef[k]) for k in range(degree, -1, -1))
    return "x, y", "", "\\mathbf{true}", "y := %s" % text, "y = %s" % text, ["x"], {}


def family_exchange(rng):
    a, b, c = rng.randint(10, 60), rng.randint(2, 6), rng.randint(0, 20)
    d, e = rng.randint(100, 3000), rng.randint(1, b - 1)
    k = rng.randint(1, 16)
    decl = ("\\mathbf{cost}(\\operatorname{Load}(n, k)) = %dk + %dn + %d,\\ \\mathbf{cost}(\\operatorname{Map}(n, k)) = %d + %dn;\\ "
            "\\mathbf{method}\\ \\operatorname{Load}(n, k)\\ \\mathbf{returns}\\ (b)\\ \\mathbf{requires}\\ n \\ge 0 \\land k \\ge 1\\ \\mathbf{ensures}\\ b = n\\ "
            "\\mathbf{do}\\ b := n\\ \\mathbf{od};\\ \\mathbf{method}\\ \\operatorname{Map}(n, k)\\ \\mathbf{returns}\\ (b)\\ \\mathbf{requires}\\ n \\ge 1\\ "
            "\\mathbf{ensures}\\ b = n\\ \\mathbf{do}\\ b := n\\ \\mathbf{od};\\ " % (a, b, c, d, e))
    prims = {"Load": (["n", "k"], ("add", ("add", ("mul", num(a), ("var", "k")), ("mul", num(b), ("var", "n"))), num(c)), lambda n, k: n),
             "Map": (["n", "k"], ("add", num(d), ("mul", num(e), ("var", "n"))), lambda n, k: n)}
    return "n, k, b", decl, "n \\ge 0", "b := \\operatorname{Load}(n, %d)" % k, "b = n", ["n"], prims


FAMILIES = [family_sum, family_pairs, family_horner, family_exchange]


def read_cost(text, letter):
    """Il costo dichiarato: un polinomio N o \\frac{N}{d}, come funzione."""
    m = re.match(r"^\\frac\{(.*)\}\{(\d+)\}$", text)
    body, d = (m.group(1), int(m.group(2))) if m else (text, 1)
    e = Reader(body).sum()
    return lambda x: Fraction(Machine({}, {}).value(e, dict(x)), d)


# --- F5: le soglie a ogni distanza ---------------------------------------------------

THRESHOLD_CLASSES = [("small", 2, 100), ("medium", 10 ** 3, 10 ** 5), ("far", 10 ** 6, 10 ** 12)]


def family_threshold(rng):
    """F5: Load e Map con lo stesso contratto; con un miglioramento Map costa meno (o è permessa) proprio per n > T,
    o n >= T per la forma allowed."""
    name, low, high = rng.choice(THRESHOLD_CLASSES)
    threshold = rng.randint(low, high)
    a, k, c = rng.randint(1, 60), rng.randint(1, 16), rng.randint(0, 20)
    pays = rng.random() < 0.75
    shape = rng.choice(["linear", "constant", "offset", "allowed", "below"])
    requires_map = "n \\ge 1"
    if shape == "linear":
        e = rng.randint(1, 3)
        g = rng.randint(1, 5) if pays else -rng.randint(0, 2)
        b = e + g
        d = a * k + c + (g * threshold + rng.randint(0, g - 1) if pays else rng.randint(1, 10 ** 6))
        load = lambda n, kk: a * kk + b * n + c
        load_tex = "%dk%s + %d" % (a, "" if b == 0 else " + %dn" % b if b > 0 else " - %dn" % -b, c)
        mapc, map_tex = (lambda n, kk: d + e * n), "%d + %dn" % (d, e)
    elif shape == "constant":
        # Load costa C0; Map costa C0 + g T + r - g n: meno di Load proprio per n > T (con r < g).
        c0, g = rng.randint(1, 10 ** 6), rng.randint(1, 5)
        r = rng.randint(0, g - 1)
        top = c0 + g * threshold + r if pays else c0 + rng.randint(0, 1000)
        slope = g if pays else 0
        load, load_tex = (lambda n, kk: c0), "%d" % c0
        mapc, map_tex = (lambda n, kk: top - slope * n), ("%d - %dn" % (top, slope)) if slope else "%d" % top
    elif shape == "offset":
        # Load costa O + n, Map la costante O + T: meno di Load proprio per n > T.
        offset = rng.choice([200000, rng.randint(10 ** 5, 10 ** 9)])
        top = offset + threshold if pays else offset + rng.randint(0, 1000)
        load, load_tex = (lambda n, kk: offset + n), "%d + n" % offset
        mapc, map_tex = (lambda n, kk: top), "%d" % top
        if not pays:
            load, load_tex = (lambda n, kk: offset), "%d" % offset
    elif shape == "below":
        # Load costa B + b n, Map (B - g T + r) + (b + g) n con 0 <= r < g:
        # meno di Load proprio per n <= T - 1 (g n < g T - r). Senza
        # miglioramento Map costa B + s + (b + g) n, mai meno.
        g, b = rng.randint(1, 5), rng.randint(1, 3)
        base = g * threshold + rng.randint(0, 1000)
        r = rng.randint(0, g - 1)
        start = base - g * threshold + r if pays else base + rng.randint(0, 1000)
        load, load_tex = (lambda n, kk: base + b * n), "%d + %dn" % (base, b)
        mapc, map_tex = (lambda n, kk: start + (b + g) * n), "%d + %dn" % (start, b + g)
    else:
        # Map costa sempre meno di Load (pays) o mai, ma si può chiamare solo da n >= T.
        c0 = rng.randint(1, 10 ** 6)
        cheaper = rng.randint(1, c0) if pays else -rng.randint(0, 1000)
        load, load_tex = (lambda n, kk: c0 + n), "%d + n" % c0
        mapc, map_tex = (lambda n, kk: c0 - cheaper + n), "%d + n" % (c0 - cheaper)
        requires_map = "n \\ge %d" % threshold
    allowed_from = threshold if shape == "allowed" else 1
    decl = ("\\mathbf{cost}(\\operatorname{Load}(n, k)) = %s,\\ \\mathbf{cost}(\\operatorname{Map}(n, k)) = %s;\\ "
            "\\mathbf{method}\\ \\operatorname{Load}(n, k)\\ \\mathbf{returns}\\ (b)\\ \\mathbf{requires}\\ n \\ge 0 \\land k \\ge 1\\ \\mathbf{ensures}\\ b = n\\ "
            "\\mathbf{do}\\ b := n\\ \\mathbf{od};\\ \\mathbf{method}\\ \\operatorname{Map}(n, k)\\ \\mathbf{returns}\\ (b)\\ \\mathbf{requires}\\ %s\\ "
            "\\mathbf{ensures}\\ b = n\\ \\mathbf{do}\\ b := n\\ \\mathbf{od};\\ " % (load_tex, map_tex, requires_map))
    prims = {"Load": (["n", "k"], ("fn", load), lambda n, kk: n, lambda n, kk: n >= 0 and kk >= 1),
             "Map": (["n", "k"], ("fn", mapc), lambda n, kk: n, lambda n, kk: n >= allowed_from)}
    model = {":=": rng.randint(0, 3)}
    item = "\\forall n, k, b \\in \\mathbb{Z}\\ %s;\\ %s\\mathbf{improve}\\ [n \\ge 0]\\ b := \\operatorname{Load}(n, %d)\\ [b = n]" % (
        model_text(model), decl, k)
    return name + "/" + shape, pays, threshold, item, "b := \\operatorname{Load}(n, %d)" % k, model, prims


def thresholds_main(exe, seed, count, work):
    rng = random.Random(seed)
    cases = [family_threshold(rng) for _ in range(count)]
    path = os.path.join(work, "cost_thresholds_%d.tex" % seed)
    with open(path, "w") as f:
        f.write("\\begin{enumerate}\n")
        for c in cases:
            f.write("\\item $\\displaystyle %s$\n" % c[3])
        f.write("\\end{enumerate}\n")
    out = subprocess.run([exe, "--cs", path], capture_output=True, text=True, timeout=3600).stdout
    lines = [l for l in out.splitlines() if re.match(r"^\s*\d+\. ", l)]
    if len(lines) != len(cases):
        print("BUG: the program answered %d of %d requests" % (len(lines), len(cases)))
        return 1
    tally, bugs = {}, 0
    for (name, pays, threshold, item, prog, model, prims), line in zip(cases, lines):
        row = tally.setdefault(name, [0, 0, 0, 0])   # con miglioramento, trovati, senza, rifiutati
        m = re.search(r"SOLVED: \$(.*?)\$ \((.*)\)$", line)
        row[0 if pays else 2] += 1
        if not m:
            row[3] += not pays
            if pays:
                print("MISSED %s T=%d: %s" % (name, threshold, line.strip()[:160]))
            continue
        row[1] += pays
        problem = None
        try:
            new_prog = Reader(m.group(1)).command()
        except Exception as error:
            print("SUSPECT %s: the answer does not read here: %s" % (name, error))
            continue
        base_prog = Reader(prog).command()
        where = re.search(r"cheaper in the cost model, proved by Quaerens Math, (.*?);", m.group(2))
        region = max([int(v) for v in re.findall(r"n \\ge (-?\d+)", where.group(1))] or [0]) if where else None
        # La regione dichiarata ha anche un estremo superiore, n \le h,
        # per uno scambio che conviene sotto una soglia: il più piccolo.
        tops = [int(v) for v in re.findall(r"n \\le (-?\d+)", where.group(1))] if where else []
        top = min(tops) if tops else None
        never = "never more expensive" in m.group(2)
        points = sorted({v for v in list(range(6)) + [threshold - 3, threshold - 2, threshold - 1, threshold, threshold + 1, threshold + 2,
                                                     threshold // 2, 2 * threshold + 1, 10 * threshold + 3] +
                         ([region, region + 1] if region is not None else []) + ([top - 1, top, top + 1] if top is not None else []) if v >= 0})
        for n in points:
            results = []
            for p in (base_prog, new_prog):
                machine = Machine(model, prims)
                state = {c: 0 for c in "abcdfghijklmnopqrstuvwxyz"}
                state["n"] = n
                try:
                    machine.run(p, state, [100000])
                except ValueError as error:
                    problem = "the run fails at n = %d: %s" % (n, error)
                    break
                results.append((state["b"], machine.cost))
            if problem:
                break
            (b0, c0), (b1, c1) = results
            if b0 != b1:
                problem = "different result at n = %d" % n
            elif region is not None and n >= region and (top is None or n <= top) and c1 >= c0:
                problem = "not cheaper at n = %d: %d against %d" % (n, c1, c0)
            elif never and c1 > c0:
                problem = "more expensive at n = %d, against never more expensive" % n
            if problem:
                break
        if problem:
            bugs += 1
            print("BUG %s T=%d: %s\n   %s" % (name, threshold, problem, line.strip()[:200]))
    for name in sorted(tally):
        row = tally[name]
        print("thresholds seed %d %s: %d with an improvement, %d found; %d without, %d refused" % (seed, name, row[0], row[1], row[2], row[3]))
    print("Summary: %d requests, %d BUG" % (len(cases), bugs))
    return 1 if bugs else 0


def main():
    if len(sys.argv) == 6 and sys.argv[5] == "thresholds":
        os.makedirs(sys.argv[4], exist_ok=True)
        return thresholds_main(sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4])
    if len(sys.argv) != 5:
        print(__doc__)
        return 2
    exe, seed, count, work = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
    os.makedirs(work, exist_ok=True)
    rng = random.Random(seed)
    cases = []
    for k in range(count):
        family = FAMILIES[k % len(FAMILIES)]
        letters, decl, pre, prog, post, inputs, prims = family(rng)
        model = random_model(rng)
        ask = rng.random() < 0.3 and family is not family_exchange
        word = "\\mathbf{cost}\\ ?" if ask else "\\mathbf{improve}"
        item = "\\forall %s \\in \\mathbb{Z}\\ %s;\\ %s%s\\ [%s]\\ %s\\ [%s]" % (letters, model_text(model), decl, word, pre, prog, post)
        cases.append((family.__name__, ask, item, prog, model, prims, inputs))
    path = os.path.join(work, "cost_fuzz_%d.tex" % seed)
    with open(path, "w") as f:
        f.write("\\begin{enumerate}\n")
        for c in cases:
            f.write("\\item $\\displaystyle %s$\n" % c[2])
        f.write("\\end{enumerate}\n")
    out = subprocess.run([exe, "--cs", path], capture_output=True, text=True, timeout=3600).stdout
    lines = [l for l in out.splitlines() if re.match(r"^\s*\d+\. ", l)]
    tally = {"BUG": 0, "SUSPECT": 0, "OK": 0}
    for (name, ask, item, prog, model, prims, inputs), line in zip(cases, lines):
        verdict = "OK"
        why = line.strip()[:160]
        m = re.search(r"SOLVED: \$(.*?)\$ \((.*)\)$", line)
        if m:
            base_prog = Reader(prog).command()
            def run(p, x):
                machine = Machine(model, prims)
                s = {c: 0 for c in "abcdfghijklmnopqrstuvwxyz"}
                s.update(x)
                machine.run(p, s, [100000])
                return s, machine.cost
            points = [{inputs[0]: v} for v in range(0 if name != "family_horner" else -20, 41)]
            if ask:
                claimed = read_cost(m.group(1), inputs[0])
                for x in points:
                    if run(base_prog, x)[1] != claimed(x):
                        verdict, why = "BUG", "the cost claimed at %s differs from the count" % x
                        break
            else:
                try:
                    new_prog = Reader(m.group(1)).command()
                except Exception as error:
                    new_prog, verdict, why = None, "SUSPECT", "the answer does not read here: %s" % error
                words = m.group(2)
                region = re.search(r"for every input with \$(\w) \\ge (-?\d+)\$", words)
                for x in points if new_prog else []:
                    s0, c0 = run(base_prog, x)
                    try:
                        s1, c1 = run(new_prog, x)
                    except Exception as error:
                        verdict, why = "BUG", "the improved program fails at %s: %r" % (x, error)
                        break
                    out_letter = re.match(r"\s*(\w)", m.group(1)).group(1) if "\\mathbf{if}" not in m.group(1) else "b"
                    if s0[out_letter] != s1[out_letter]:
                        verdict, why = "BUG", "different result at %s" % x
                        break
                    if region and x[region.group(1)] >= int(region.group(2)) and c1 >= c0:
                        verdict, why = "BUG", "not cheaper at %s: %d against %d" % (x, c1, c0)
                        break
        tally[verdict] += 1
        print("%s %s %s" % (verdict, name, why))
    print("Summary: %d cases, %d BUG, %d SUSPECT, %d OK" % (len(cases), tally["BUG"], tally["SUSPECT"], tally["OK"]))
    return 1 if tally["BUG"] else 0


if __name__ == "__main__":
    sys.exit(main())
