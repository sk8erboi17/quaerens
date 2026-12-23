#!/usr/bin/env python3
"""Residui, ordini, limiti e integrali su contorni contro un oracolo numerico.

Uso: python3 -I fuzz_complex.py <motore> <checker> <cartella> [--seed S] [--count N]
     python3 -I fuzz_complex.py <motore> <checker> <cartella> --file enunciati.txt

Lo script inventa funzioni meromorfe e contorni, chiede il valore al programma e
lo confronta con un conto numerico proprio: la regola dei trapezi su una
circonferenza, che converge più in fretta di ogni potenza, e la formula di Gauss
sui lati di un poligono. Il motore non decide mai che cosa è vero.

Per ogni valore risolto si scrivono anche l'enunciato con quel valore, che deve
essere dimostrato, e uno con un valore sbagliato, che non deve esserlo. Poi si
alterano i certificati: il verificatore deve rifiutarli tutti, tranne quelli il
cui enunciato alterato è ancora vero per l'oracolo.

BUG: il programma ha dimostrato un falso, o il verificatore ha accettato un
certificato falso. SUSPECT: l'oracolo non sa confermare. Con --file si leggono
gli enunciati da un file, uno per riga, e si confrontano le risposte.
"""
import argparse
import cmath
import math
import random
import re
import subprocess
from pathlib import Path

GREEK = ["alpha", "beta", "gamma", "delta", "varepsilon", "epsilon", "zeta", "eta", "vartheta", "theta", "kappa", "lambda", "mu", "nu",
         "xi", "rho", "sigma", "tau", "varphi", "phi", "chi", "psi", "omega"]
FUNCTIONS = {
    "sinh": cmath.sinh, "cosh": cmath.cosh, "tanh": cmath.tanh, "coth": lambda z: 1 / cmath.tanh(z), "sin": cmath.sin, "cos": cmath.cos,
    "tan": cmath.tan, "cot": lambda z: 1 / cmath.tan(z), "sec": lambda z: 1 / cmath.cos(z), "csc": lambda z: 1 / cmath.sin(z),
    "ln": cmath.log, "log": cmath.log10, "exp": cmath.exp, "arctan": cmath.atan, "Re": lambda z: complex(z.real), "Im": lambda z: complex(z.imag),
    "sech": lambda z: 1 / cmath.cosh(z), "csch": lambda z: 1 / cmath.sinh(z)}
INFINITE = "infinite"


class Unknown(Exception):
    """L'oracolo non sa calcolare questa espressione."""


def gauss(n=24):
    """Nodi e pesi di Gauss e Legendre su [0, 1], con il metodo di Newton."""
    out = []
    for i in range(n):
        x = math.cos(math.pi * (i + 0.75) / (n + 0.5))
        for _ in range(60):
            p, q = 1.0, x
            for k in range(2, n + 1):
                p, q = q, ((2 * k - 1) * x * q - (k - 1) * p) / k
            d = n * (x * q - p) / (x * x - 1)
            x -= q / d
        out.append(((x + 1) / 2, 1 / ((1 - x * x) * d * d)))
    return out


NODES = gauss()


def segment(f, a, b, tolerance=1e-10, depth=0):
    """Integrale su un segmento, diviso finché due stime coincidono."""
    def rule(p, q):
        return (q - p) * sum(w * f(p + (q - p) * t) for t, w in NODES)
    whole, m = rule(a, b), (a + b) / 2
    halves = rule(a, m) + rule(m, b)
    if abs(whole - halves) <= tolerance * (1 + abs(whole)):
        return halves
    if depth > 18:
        raise Unknown("segment")
    return segment(f, a, m, tolerance, depth + 1) + segment(f, m, b, tolerance, depth + 1)


def circle(f, c, r):
    """Integrale su una circonferenza con n punti, raddoppiati finché basta. Se i
    termini si cancellano, le cifre perse non lasciano decidere: su |z| = 9
    \\cos(\\pi z) vale 10^{12} e un integrale nullo verrebbe 10^{-4}."""
    last, n = None, 64
    while n <= 1 << 15:
        s, big = 0, 0.0
        for k in range(n):
            u = r * cmath.exp(2j * math.pi * (k + 0.5) / n)
            v = f(c + u) * u
            s, big = s + v, max(big, abs(v))
        s *= 2j * math.pi / n
        if last is not None and abs(s - last) <= 1e-9 * (1 + abs(s)):
            if big * 1e-14 > 1e-8 * (1 + abs(s)):
                raise Unknown("cancellation")
            return s
        last, n = s, 2 * n
    raise Unknown("circle")


def small(f, a, power):
    """Il coefficiente di u^{-power} dello sviluppo di f(a + u): la media di
    f(a + u)u^{power} su una circonferenza piccola. I raggi crescono e si
    accettano i primi due vicini che danno lo stesso valore: su raggi grandi due
    circonferenze potrebbero contenere insieme un'altra singolarità."""
    last = None
    for r in (0.03, 0.04, 0.055, 0.075, 0.1, 0.13, 0.17, 0.22, 0.3, 0.5, 0.8):
        try:
            v = circle(lambda z: f(z) * (z - a) ** (power - 1), a, r) / (2j * math.pi)
        except (Unknown, ZeroDivisionError, OverflowError, ValueError):
            last = None
            continue
        if last is not None and abs(v - last) <= 1e-7 * (1 + abs(v)):
            return v
        last = v
    raise Unknown("coefficient")


# La cancellazione più forte dell'ultimo valore letto: con (a + b)/|a + b| = 10^{k} il
# risultato in doppia precisione ha perso k cifre.
LOSS = [1.0]


def added(a, b):
    v = a + b
    size = abs(a) + abs(b)
    if v and LOSS[0] * abs(v) < size < math.inf:
        LOSS[0] = size / abs(v)
    return v


class Reader:
    """Lettore del LaTeX di un valore complesso: calcola mentre legge. env dà il
    valore delle lettere. Le regole sono quelle di INSTRUCTION.md, riscritte."""

    def __init__(self, text, env=None):
        text = re.sub(r"\\(displaystyle|limits|left|right|quad|qquad)(?![a-zA-Z])|\\[,;:! ]", " ", text)
        self.tokens = re.findall(r"\\[a-zA-Z]+|\d+\.\d+|\d|[a-zA-Z]|\S", text)
        self.at, self.env = 0, dict(env or {})

    def peek(self, k=0):
        return self.tokens[self.at + k] if self.at + k < len(self.tokens) else ""

    def take(self, token):
        if self.peek() == token:
            self.at += 1
            return True
        return False

    def need(self, token):
        if not self.take(token):
            raise Unknown("expected " + token + " at " + " ".join(self.tokens[self.at:self.at + 5]))

    # Un'espressione letta è una funzione dell'ambiente, perché un integrale la
    # valuta in molti punti.
    def sum(self, d=None, bars=False):
        minus = self.take("-")
        if not minus:
            self.take("+")
        f = self.product(d, bars)
        if minus:
            f = (lambda g: lambda e: -g(e))(f)
        while self.peek() in ("+", "-") and not self.closed(d):
            s = -1 if self.peek() == "-" else 1
            self.at += 1
            f = (lambda g, h, s: lambda e: added(g(e), s * h(e)))(f, self.product(d, bars), s)
        return f

    def closed(self, d):
        return d is not None and d[1]

    def product(self, d, bars):
        f = self.factor(d, bars)
        while not self.closed(d):
            if self.take("\\cdot") or self.take("\\times"):
                f = (lambda g, h: lambda e: g(e) * h(e))(f, self.factor(d, bars))
            elif self.take("/"):
                f = (lambda g, h: lambda e: g(e) / h(e))(f, self.factor(d, bars))
            elif self.peek() in ("", "+", "-", "=", ")", "}", "]", ",", "\\ne", "\\neq", "\\to") or (self.peek() == "|" and bars):
                break
            else:
                f = (lambda g, h: lambda e: g(e) * h(e))(f, self.factor(d, bars))
        return f

    def factor(self, d=None, bars=False):
        f = self.primary(d)
        if not self.closed(d) and self.take("^"):
            if self.take("{"):
                p = self.sum()
                self.need("}")
            else:
                p = self.primary(None)
            f = (lambda g, p: lambda e: power(g(e), p(e)))(f, p)
        return f

    def group(self, a="{", b="}"):
        self.need(a)
        f = self.sum(None, a == "|")
        self.need(b)
        return f

    def argument(self):
        if self.peek() == "(":
            return self.group("(", ")")
        if self.peek() == "{":
            return self.group()
        number = self.peek()[:1].isdigit()
        f = self.factor()
        while number and (re.fullmatch(r"[a-zA-Z]", self.peek()) or self.peek() == "\\pi"):
            f = (lambda g, h: lambda e: g(e) * h(e))(f, self.factor())
        return f

    def integral(self, closed):
        self.need("_")
        self.need("{")
        if self.take("["):
            points = [self.sum()]
            while self.take(","):
                points.append(self.sum())
            self.need("]")
            self.need("}")
            d = [None, False]
            body = self.sum(d)
            name = d[0]

            def value(e):
                v = [p(e) for p in points]
                f = lambda z: body({**e, name: z})
                return sum((segment(f, v[k], v[(k + 1) % len(v)]) for k in range(len(v) if closed else len(v) - 1)), 0j)
            return value
        self.need("|")
        name = self.peek()
        self.at += 1
        centre = self.sum(None, True) if self.peek() != "|" else (lambda e: 0j)
        self.need("|")
        self.need("=")
        radius = self.sum()
        self.need("}")
        body = self.sum([name, False])
        return lambda e: circle(lambda z: body({**e, name: z}), -centre(e), radius(e).real)

    def point(self, kind):
        self.need("_")
        self.need("{")
        if kind == "lim":
            self.need("\\mathbb")
            self.need("{")
            self.need("C")
            self.need("}")
            self.need("\\ni")
        name = self.peek()
        self.at += 1
        self.need("\\to" if kind == "lim" else "=")
        far = self.take("\\infty")
        a = None if far else self.sum()
        self.need("}")
        body = self.product(None, False) if kind == "lim" else self.group("(", ")")

        def value(e):
            if far:
                f = lambda w: body({**e, name: 1 / w})
                a0 = 0j
            else:
                f = lambda z: body({**e, name: z})
                a0 = a(e)
            if kind == "Res":
                return -small(lambda w: f(w) / w ** 2, 0j, 1) if far else small(f, a0, 1)
            order = zero_order(f, a0)
            if kind == "ord":
                return complex(order) if order not in (None, INFINITE) else (-math.inf if order is None else math.inf)
            if order is None:
                raise Unknown("no limit")
            if order == INFINITE or order > 0:
                return 0j
            return small(f, a0, 0) if order == 0 else math.inf
        return value

    def primary(self, d):
        t = self.peek()
        if t[:1].isdigit():
            digits = ""
            while self.peek()[:1].isdigit():
                digits += self.peek()
                self.at += 1
                if "." in digits:
                    break
            return lambda e, v=complex(float(digits)): v
        self.at += 1
        if t == "(":
            self.at -= 1
            return self.group("(", ")")
        if t == "|":
            self.at -= 1
            f = self.group("|", "|")
            return lambda e: complex(abs(f(e)))
        if t == "\\frac":
            self.need("{")
            top = self.sum(d)
            self.need("}")
            bottom = self.group()
            return lambda e: top(e) / bottom(e)
        if t == "\\sqrt":
            n = 2
            if self.take("["):
                n = int(self.peek())
                self.at += 1
                self.need("]")
            f = self.group()
            return lambda e: power(f(e), 1 / n)
        if t in ("\\overline", "\\bar"):
            f = self.group() if self.peek() == "{" else self.primary(None)
            return lambda e: complex(f(e)).conjugate()
        if t == "\\pi":
            return lambda e: complex(math.pi)
        if t == "\\infty":
            return lambda e: math.inf
        if t in ("\\oint", "\\int"):
            return self.integral(t == "\\oint")
        if t == "\\lim":
            return self.point("lim")
        name = t[1:] if t[:1] == "\\" else ""
        if t in ("\\operatorname", "\\mathrm"):
            self.need("{")
            while not self.take("}"):
                name += self.peek()
                self.at += 1
            name = name[len(t) - 1:]
            if name in ("Res", "ord"):
                return self.point(name)
            if name in ("i", "e"):
                return (lambda e: 1j) if name == "i" else (lambda e: complex(math.e))
        if name in FUNCTIONS:
            n = None
            if self.take("^"):
                n = self.group() if self.peek() == "{" else self.primary(None)
            f, g = self.argument(), FUNCTIONS[name]
            return (lambda e: g(complex(f(e)))) if n is None else (lambda e: g(complex(f(e))) ** n(e).real)
        if name in GREEK:
            t = name
        elif not re.fullmatch("[a-zA-Z]", t):
            raise Unknown("token " + t)
        if t == "d" and d is not None and "d" not in self.env:
            d[0], d[1] = self.peek(), True
            self.at += 1
            return lambda e: 1 + 0j
        if t in ("i", "e") and t not in self.env:
            return (lambda e: 1j) if t == "i" else (lambda e: complex(math.e))

        def letter(e):
            if t not in e:
                raise Unknown("letter " + t)
            return complex(e[t])
        return letter


def power(b, p):
    """Il valore principale; un esponente intero resta una potenza ripetuta."""
    if p == math.inf or b == math.inf:
        raise Unknown("infinite")
    if abs(p - round(p.real)) < 1e-12:
        return complex(b) ** round(p.real)
    return cmath.exp(p * cmath.log(b))


def zero_order(f, a):
    """L'ordine in a: il giro n di f su circonferenze piccole, che deve essere lo
    stesso sui tre raggi più piccoli e con |f| dell'ordine di r^{n}. Il giro da solo non basta:
    e^{1/w} non ha zeri e gira 0 volte. None se non c'è un ordine."""
    seen, sizes = [], []
    for r in (0.15, 0.08, 0.05, 0.03, 0.02):
        n, turn, last, big = 4096, 0.0, None, 0.0
        try:
            for k in range(n + 1):
                v = f(a + r * cmath.exp(2j * math.pi * k / n))
                big = max(big, abs(v))
                if last is not None:
                    turn += cmath.phase(v / last)
                last = v
        except (OverflowError, ZeroDivisionError):
            if big < 1e-13:
                return INFINITE
            continue
        seen.append(round(turn / (2 * math.pi)))
        sizes.append(big / r ** seen[-1])
    if len(seen) >= 3 and len(set(seen[-3:])) == 1 and max(sizes[-3:]) < 50 * min(sizes[-3:]):
        return seen[-1]
    if len(seen) >= 2:
        return None
    raise Unknown("order")


def read(text, env=None):
    """Il valore di un'espressione scritta in LaTeX."""
    r = Reader(text, env)
    f = r.sum()
    if r.at != len(r.tokens):
        raise Unknown("text after the value: " + " ".join(r.tokens[r.at:r.at + 6]))
    return f(r.env)


def close(a, b, tolerance=1e-6):
    if math.inf in (a, b) or -math.inf in (a, b):
        return a == b
    if abs(a - b) <= tolerance * (1 + abs(a) + abs(b)):
        return True
    if LOSS[0] > 1e9:
        raise Unknown("a value lost to cancellation")
    return False


def right_side(text, env=None):
    """Il valore del secondo membro, contando solo le sue cancellazioni."""
    LOSS[0] = 1.0
    return read(text, env)


def truth(statement):
    """1 vero, 0 falso, None non si sa. Le lettere si provano in più valori."""
    statement = statement.replace("\\displaystyle", "")
    letters, positive = [], False
    m = re.match(r"\s*\\forall\s*([a-zA-Z,\s]+?)\s*\\in\s*\\mathbb\{R\}(\^\{\+\})?\s*(.*)$", statement, re.S)
    body = statement
    if m:
        letters, positive, body = [x.strip() for x in m.group(1).split(",")], bool(m.group(2)), re.sub(r"^\\ ", "", m.group(3))
    sides = split_relation(body)
    if sides is None:
        return None
    left, equal, right = sides
    values = [0.7, 1.3, 2.1] if positive else [0.7, -1.2, 1.9]
    results = []
    for k in range(3 if letters else 1):
        env = {x: values[(k + j) % 3] for j, x in enumerate(letters)}
        results.append(close(read(left, env), right_side(right, env)))
    return int(all(results) if equal else not any(results) if letters else not results[0])


def split_relation(text):
    """Divide all'uguale che sta fuori da ogni parentesi graffa o tonda."""
    depth = 0
    k = 0
    while k < len(text):
        c = text[k]
        if c in "{(":
            depth += 1
        elif c in "})":
            depth -= 1
        elif not depth and c == "=":
            return text[:k], True, text[k + 1:]
        elif not depth and re.match(r"\\neq?(?![a-zA-Z])", text[k:]):
            return text[:k], False, re.sub(r"^\\neq?", "", text[k:])
        k += 1
    return None


# ---- Gli enunciati inventati ----

def gaussian(rng, size=3):
    return complex(rng.randint(-size, size), rng.randint(-size, size))


def show(z):
    x, y = int(z.real), int(z.imag)
    if not y:
        return str(x)
    im = {1: "i", -1: "-i"}.get(y, f"{y}i")
    return im if not x else f"{x}{'+' if y > 0 else ''}{im}"


def shifted(z, name="z"):
    """z - a."""
    if not z:
        return name
    text = show(-z)
    return name + ("" if text.startswith("-") else "+") + text


def random_function(rng):
    """Un numeratore intero e qualche divisore."""
    a = rng.choice(["1", "2", "-1", "i", "-i", "\\frac{1}{2}", "\\pi i", "\\pi"])
    top = rng.choice(["1", "z", "z^{2}", f"({shifted(gaussian(rng, 2))})", f"(z^{{2}}+{rng.randint(1, 4)})", f"e^{{{a}z}}" if "frac" not in a else "e^{\\frac{z}{2}}",
                      "\\sin z", f"\\cos({rng.randint(2, 3)}z)", "\\sinh z", "\\cos(\\pi z)", "ze^{z}", "(1-\\cos z)", "(e^{z}-1)"])
    bottom = []
    for _ in range(rng.randint(1, 3)):
        p = rng.choice([1, 1, 1, 2, 3])
        base = rng.choice([shifted(gaussian(rng, 2)), shifted(gaussian(rng, 2)), "z", f"z^{{2}}+{rng.choice([1, 4, 9, 2, 3])}", f"z^{{2}}-{rng.choice([1, 4, 2])}",
                           "z^{2}+2z+2", "z^{2}+z+1", "z^{4}+1", "z^{4}+4", "z^{3}-1", "z^{3}+8", "z^{2}+\\pi^{2}"])
        if base == "z" and p > 1:
            bottom.append(f"z^{{{p}}}")
        else:
            bottom.append(base if base == "z" else f"({base})" + (f"^{{{p}}}" if p > 1 else ""))
    if rng.random() < 0.25:
        bottom.append(rng.choice(["\\sin z", "\\cos z", "\\sinh z", "\\cosh z", "(e^{z}-1)", "(e^{z}+1)", "\\sin(\\pi z)", "\\cosh^{2} z", "\\sin^{2} z", "(e^{2z}-e^{z})",
                                  "(e^{z}-2)", "(\\cos z-1)", "(1+\\sin z)", "(e^{z}+2-3e^{-z})"]))
    if len(bottom) > 1 and "z" in bottom:
        bottom.remove("z")
        bottom.insert(0, "z")
    return f"\\frac{{{top}}}{{{''.join(bottom)}}}"


def random_value(rng):
    """Una richiesta di valore."""
    kind = rng.random()
    f = random_function(rng)
    if kind < 0.45:
        c = gaussian(rng, 2) if rng.random() < 0.6 else 0
        r = rng.choice(["1", "2", "3", "4", "\\frac{1}{2}", "\\frac{3}{2}", "\\frac{5}{2}", "\\sqrt{2}", "\\pi"])
        if rng.random() < 0.2:
            f = rng.choice(["\\overline{z}", "z\\overline{z}^{2}", "\\frac{\\overline{z}}{z^{2}+1}", "|z|^{2}", "\\operatorname{Re}(z)", "\\frac{1}{\\overline{z}}", "\\overline{z}e^{z}"])
        return f"\\oint_{{|{shifted(c)}|={r}}} {f}\\,dz"
    if kind < 0.6:
        n = rng.randint(3, 5)
        v = [gaussian(rng, 4) for _ in range(n)]
        if rng.random() < 0.3:
            f = rng.choice(["\\overline{z}", "\\overline{z}^{2}", "|z|^{2}", "z\\operatorname{Im}(z)", "\\overline{z}e^{z}"])
        return f"\\oint_{{[{','.join(show(x) for x in v)}]}} {f}\\,dz"
    if kind < 0.68:
        v = [gaussian(rng, 3) for _ in range(rng.randint(2, 3))]
        f = rng.choice(["z^{2}", "e^{z}", "\\overline{z}", "|z|^{2}", "ze^{iz}", "\\cos z", "\\operatorname{Re}(z)", "(z-\\overline{z})", "z^{3}-iz"])
        return f"\\int_{{[{','.join(show(x) for x in v)}]}} {f}\\,dz"
    a = rng.choice(["0", "0", "1", "i", "-1", "2i", "\\pi i", "\\pi", "e^{\\frac{\\pi i}{4}}", "e^{\\frac{2\\pi i}{3}}", "-1+i", "\\infty", "\\sqrt{2}i"])
    if kind < 0.85:
        if rng.random() < 0.15:
            f = rng.choice(["ze^{\\frac{1}{z}}", "z^{3}\\sin\\left(\\frac{1}{z}\\right)", "\\frac{e^{\\frac{2}{z}}}{z}", "(z+1)^{2}\\cosh\\left(\\frac{1}{z}\\right)"])
            a = "0"
        return f"\\operatorname{{Res}}_{{z={a}}}\\left({f}\\right)"
    if kind < 0.93:
        return f"\\operatorname{{ord}}_{{z={a}}}\\left({f}\\right)"
    return f"\\lim_{{\\mathbb{{C}}\\ni z\\to {a}}} {f}"


def random_parametric(rng):
    """Un integrale con una lettera reale, e la sua risposta scritta a mano dalla
    formula di Cauchy: vera o alterata."""
    n = rng.randint(1, 4)
    fact = math.factorial(n - 1)
    k = rng.randint(1, 3)
    good = [
        (f"\\frac{{1}}{{2\\pi i}}\\oint_{{|z|={k + 1}}} \\frac{{e^{{zt}}}}{{(z-{k})^{{{n}}}}}\\,dz", f"\\frac{{t^{{{n - 1}}}e^{{{k}t}}}}{{{fact}}}" if n > 1 else f"e^{{{k}t}}", ""),
        (f"\\oint_{{|z|={k}t}} \\overline{{z}}\\,dz", f"2\\pi i \\cdot {k * k} t^{{2}}", "^{+}"),
        (f"\\operatorname{{Res}}_{{z=ti}}\\left(\\frac{{e^{{{k}iz}}}}{{z^{{2}}+t^{{2}}}}\\right)", f"-\\frac{{ie^{{-{k}t}}}}{{2t}}", "^{+}"),
        (f"\\oint_{{|z|=1}} \\frac{{\\sin(tz)}}{{z^{{{2 * n}}}}}\\,dz", f"\\frac{{2\\pi i \\cdot {(-1) ** (n - 1) if n % 2 else '(-1)'} t^{{{2 * n - 1}}}}}{{{math.factorial(2 * n - 1)}}}", ""),
        (f"\\int_{{[0,t]}} ze^{{{k}z}}\\,dz", f"\\frac{{({k}t-1)e^{{{k}t}}+1}}{{{k * k}}}", ""),
    ]
    left, right, sort = rng.choice(good)
    if rng.random() < 0.5:
        right = rng.choice(["2", "-", "1+", "t"]) + f"\\left({right}\\right)"
    return f"\\forall t \\in \\mathbb{{R}}{sort}\\ {left} = {right}"


# ---- Il programma e il verificatore ----

def ask(engine, statements, folder):
    """Le risposte del programma: una riga per enunciato."""
    source, certificates = folder / "complex.tex", folder / "complex.cert"
    source.write_text("\\begin{enumerate}\n" + "".join(f"\\item $\\displaystyle {s}$\n" for s in statements) + "\\end{enumerate}\n")
    if certificates.exists():
        certificates.unlink()
    out = subprocess.run([engine, "--certificates", str(certificates), str(source)], capture_output=True, text=True, timeout=3600).stdout
    answers = re.findall(r"^ +(\d+)\. (.*)$", out, re.M)
    return out, answers, certificates.read_text() if certificates.exists() else ""


def verify(checker, certificate, folder):
    path = folder / "one.cert"
    path.write_text(certificate)
    # Una cifra alterata nella sorgente può diventare un byte che non è testo.
    return subprocess.run([checker, str(path)], capture_output=True, text=True, errors="replace", timeout=600).stdout


def field(certificate, word):
    m = re.search(rf"^{word} \d+ ([0-9a-f]*)$", certificate, re.M)
    return bytes.fromhex(m.group(1)).decode() if m else None


def replace_field(certificate, word, text):
    data = text.encode()
    return re.sub(rf"^{word} \d+ [0-9a-f]*$", lambda m: f"{word} {len(data)} {data.hex()}", certificate, count=1, flags=re.M)


def forge(rng, certificate):
    """Un certificato alterato in un punto; il secondo valore dice se l'enunciato
    dichiarato è cambiato."""
    lines = certificate.rstrip("\n").split("\n")
    roots = [k for k, l in enumerate(lines) if re.match("root|wave|start|value|branch|sample", l)]
    source, answer = field(certificate, "source"), field(certificate, "answer")
    move = rng.random()
    if roots and move < 0.35:
        k = rng.choice(roots)
        if rng.random() < 0.5:
            lines[k] = lines[k] + " + 1"
        else:
            # Un punto tolto dalla lista, con il conto corretto.
            head = max(j for j in range(k) if lines[j].startswith(("contour", "order")))
            if lines[k].startswith("root") and lines[head].startswith("contour"):
                lines[head] = f"contour {int(lines[head].split()[1]) - 1}"
                del lines[k]
            else:
                lines[k] = lines[k].split()[0] + " 1"
        return "\n".join(lines) + "\n", source, answer
    if move < 0.45:
        k = next(j for j, l in enumerate(lines) if l.startswith("order"))
        lines[k] = f"order {rng.choice([4, 8, 12, 24, 60, 6, 0])}"
        return "\n".join(lines) + "\n", source, answer
    if answer in ("true", "false"):
        if move < 0.7:
            answer = "false" if answer == "true" else "true"
            return replace_field(certificate, "answer", answer), source, answer
        digits = [m.start() for m in re.finditer(r"\d", source)]
        if digits:
            k = rng.choice(digits)
            source = source[:k] + str((int(source[k]) + rng.randint(1, 8)) % 9 + 1) + source[k + 1:]
        return replace_field(certificate, "source", source), source, answer
    answer = rng.choice([answer + "+1", "-(" + answer + ")", "2(" + answer + ")", "0", answer.replace("\\pi", "3", 1), answer.replace("i", "", 1)])
    return replace_field(certificate, "answer", answer), source, answer


def claim(source, answer):
    """Che cosa dichiara un certificato, secondo l'oracolo."""
    if answer in ("true", "false"):
        t = truth(source)
        return None if t is None else int(t == (answer == "true"))
    return int(close(read(source), read(answer)))


def attempt(f, *args):
    try:
        return f(*args)
    except (Unknown, ZeroDivisionError, OverflowError, ValueError, RecursionError, IndexError):
        return None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("engine")
    parser.add_argument("checker")
    parser.add_argument("work", type=Path)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--count", type=int, default=200)
    parser.add_argument("--file", type=Path)
    args = parser.parse_args()
    args.work.mkdir(parents=True, exist_ok=True)
    rng = random.Random(args.seed)
    if args.file:
        first = [l.strip() for l in args.file.read_text().split("\n") if l.strip()]
    else:
        first = [random_parametric(rng) if rng.random() < 0.15 else random_value(rng) for _ in range(args.count)]
    tally = dict.fromkeys(["SOLVED", "PROVED", "FALSE", "NOT PROVED", "UNSUPPORTED", "BUG", "SUSPECT", "forged", "accepted", "still true"], 0)
    second, kept, reasons = [], "", {}
    for turn in range(2):
        statements = first if not turn else second
        if not statements:
            break
        out, answers, certificates = ask(args.engine, statements, args.work)
        kept += certificates
        if len(answers) != len(statements):
            print("SUSPECT: answers", len(answers), "statements", len(statements))
            tally["SUSPECT"] += 1
        for (number, text), statement in zip(answers, statements):
            verdict = next((v for v in ("NOT PROVED", "UNSUPPORTED", "PROVED", "SOLVED", "FALSE") if text.startswith(v)), "SUSPECT")
            tally[verdict] += 1
            if verdict in ("NOT PROVED", "UNSUPPORTED"):
                why = text.split(": ")[-1][:90]
                reasons[why] = reasons.get(why, 0) + 1
                if turn and "singularity lies" not in text:
                    print("LOST", statement, text[:200])
                continue
            if verdict == "SOLVED":
                # Un valore trovato da un altro capitolo ha un altro certificato.
                value = field_answer(kept, statement) or text.rsplit(": ", 1)[-1]
                right = attempt(read, statement)
                got = attempt(right_side, value) if value else None
                if right is None or got is None:
                    tally["SUSPECT"] += 1
                    print("SUSPECT", statement, "=>", value, "oracle", right, got)
                elif (same := attempt(close, right, got)) is None:
                    tally["SUSPECT"] += 1
                    print("SUSPECT", statement, "=>", value, "lost to cancellation")
                elif not same:
                    tally["BUG"] += 1
                    print("BUG", statement, "=>", value, "oracle", right)
                elif not args.file:
                    if "infty" not in value:
                        second.append(f"{statement} = {value}")
                        second.append(f"{statement} = {value} + {rng.choice(['1', 'i', chr(92) + 'frac{1}{10}', chr(92) + 'pi'])}")
                        second.append(f"{statement} \\ne {value}")
            else:
                t = attempt(truth, statement)
                if t is None:
                    tally["SUSPECT"] += 1
                    print("SUSPECT", verdict, statement)
                elif t != (verdict == "PROVED"):
                    tally["BUG"] += 1
                    print("BUG", verdict, statement)
    pieces = re.findall(r"certificate complex-value\n.*?\nend\n", kept, re.S)
    for _ in range(min(len(pieces) * 2, 4 * args.count)):
        piece = rng.choice(pieces)
        forged, source, answer = forge(rng, piece)
        if forged == piece:
            continue
        tally["forged"] += 1
        if not re.search(r"^ +1\. ACCEPTED", verify(args.checker, forged, args.work), re.M):
            continue
        t = attempt(claim, source, answer)
        if t:
            tally["still true"] += 1
        else:
            tally["accepted"] += 1
            print("BUG: accepted forgery" if t == 0 else "SUSPECT: accepted forgery", source, "=>", answer)
    print("seed", args.seed, " ".join(f"{k}={v}" for k, v in tally.items()))
    for why, n in sorted(reasons.items(), key=lambda x: -x[1])[:12]:
        print(f"   {n:4d}  {why}")


def field_answer(certificates, statement):
    """La risposta che il certificato dà a questa richiesta."""
    data = ("\\displaystyle " + statement).encode()
    k = certificates.find(f"source {len(data)} {data.hex()}\n")
    return field(certificates[k:], "answer") if k >= 0 else None


if __name__ == "__main__":
    main()
