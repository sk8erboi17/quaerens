"""Medie E[g(X)] e punti di massimo: risposte del programma contro due oracoli numerici.

Uso: python3 -I fuzz_statistics.py <eseguibile> <verificatore> <seme> <quanti> <cartella>

Si generano <quanti> medie e altrettanti massimi. Le leggi, i parametri e le
funzioni si estraggono a caso da una grammatica (potenze, esponenziali,
logaritmi, seni, valori assoluti, massimi, frazioni), e quasi nessuna media è un
momento scritto in una tabella. Gli oracoli non chiamano il programma.

  - Medie: si integra g(x) k(x) con la formula di quadratura a doppia
    esponenziale, su tratti di mezza decade verso i punti in cui g o k non è
    liscia e verso l'infinito, separando la parte positiva e la negativa. Una
    parte che continua a crescere quando si allarga l'intervallo si dice
    infinita.
  - Massimi: la verosimiglianza di un campione di numeri, con un parametro
    scritto in modi diversi (t, t^2, 1/t, e^t, ...), oppure una funzione. Il
    valore in t0 deve superare quello in migliaia di altri punti
    dell'intervallo, vicini a t0 e vicini agli estremi.

Righe stampate: BUG se la risposta è sbagliata o se il verificatore da solo
accetta un certificato con la risposta o l'enunciato alterati; SUSPECT se
l'oracolo non sa decidere; LIMIT se il programma non sa confrontare la propria
risposta con un numero (non è un errore). In fondo, quante richieste sono state
risolte.
"""
from fractions import Fraction
from math import atan, cos, erfc, exp, gamma, inf, isfinite, log, pi, sin, sqrt, sinh, cosh, e
from pathlib import Path
import random
import re
import subprocess
import sys

STEP = 1 / 32
NODES = [k * STEP for k in range(-4 * 32, 4 * 32 + 1)]
DEPTH = 8  # Decadi verso ogni punto delicato e verso l'infinito.


def tex(q):
    """Il razionale q in LaTeX."""
    q = Fraction(q)
    if q.denominator == 1:
        return str(q.numerator)
    return ("-" if q < 0 else "") + rf"\frac{{{abs(q.numerator)}}}{{{q.denominator}}}"


# --- Le leggi: LaTeX, densità k(x), sostegno, punti in cui k non è liscia. ---

def law(rng):
    """Una legge a caso: (nome, densità, sinistra, destra, punti)."""
    kind = rng.choice(["Uniform", "Uniform", "Gamma", "Beta", "N", "Pareto", "Laplace", "Cauchy", "Density"])
    half = lambda top: Fraction(rng.randint(1, 2 * top), 2)
    small = lambda: Fraction(rng.randint(1, 4), rng.randint(1, 3))
    if kind == "Uniform":
        a = Fraction(rng.randint(-3, 3), rng.randint(1, 2))
        b = a + small()
        return rf"\operatorname{{Uniform}}({tex(a)},{tex(b)})", (lambda x: 1 / float(b - a)), float(a), float(b), []
    if kind == "Gamma":
        a, s = rng.choice([Fraction(1), Fraction(2), Fraction(3), half(3)]), small()
        c = gamma(float(a)) * float(s) ** float(a)
        return rf"\operatorname{{Gamma}}({tex(a)},{tex(s)})", (lambda x: x ** float(a - 1) * exp(-x / float(s)) / c), 0.0, inf, []
    if kind == "Beta":
        a, b = (rng.choice([Fraction(1), Fraction(2), Fraction(3), Fraction(1, 2)]) for _ in range(2))
        c = gamma(float(a)) * gamma(float(b)) / gamma(float(a + b))
        return rf"\operatorname{{Beta}}({tex(a)},{tex(b)})", (lambda x: x ** float(a - 1) * (1 - x) ** float(b - 1) / c), 0.0, 1.0, []
    if kind == "N":
        m, v = Fraction(rng.randint(-2, 2)), rng.choice([Fraction(1), Fraction(4), Fraction(1, 2), Fraction(2)])
        return rf"\operatorname{{N}}({tex(m)},{tex(v)})", (lambda x: exp(-(x - float(m)) ** 2 / (2 * float(v))) / sqrt(2 * pi * float(v))), -inf, inf, [float(m)]
    if kind == "Pareto":
        c, k = small(), Fraction(rng.randint(1, 4))
        return rf"\operatorname{{Pareto}}({tex(c)},{tex(k)})", (lambda x: float(k) * float(c) ** float(k) * x ** (-float(k) - 1)), float(c), inf, []
    if kind == "Laplace":
        m, s = Fraction(rng.randint(-2, 2)), small()
        return rf"\operatorname{{Laplace}}({tex(m)},{tex(s)})", (lambda x: exp(-abs(x - float(m)) / float(s)) / (2 * float(s))), -inf, inf, [float(m)]
    if kind == "Cauchy":
        m, s = Fraction(rng.randint(-1, 1)), Fraction(rng.randint(1, 2))
        return rf"\operatorname{{Cauchy}}({tex(m)},{tex(s)})", (lambda x: float(s) / pi / (float(s) ** 2 + (x - float(m)) ** 2)), -inf, inf, [float(m)]
    p, b = rng.randint(1, 3), Fraction(rng.randint(1, 3))
    c = Fraction(p + 1) / b ** (p + 1)
    return rf"\operatorname{{Density}}({tex(c)}X^{{{p}}},0,{tex(b)})", (lambda x: float(c) * x ** p), 0.0, float(b), []


# --- Le funzioni: LaTeX in X, valore, punti in cui non è liscia. ---

def function(rng, low, high):
    """Una funzione a caso, definita quasi ovunque tra low e high."""
    c = Fraction(rng.randint(-2, 3), rng.randint(1, 2))
    t = rng.choice([Fraction(1), Fraction(2), Fraction(1, 2), Fraction(-1), Fraction(1, 3)])
    k = rng.randint(1, 3)
    shift = rf"X-{tex(c)}" if c > 0 else rf"X+{tex(-c)}" if c < 0 else "X"
    choices = [
        (rf"X^{{{k}}}", lambda x: x ** k, []),
        (rf"e^{{{tex(t)}X}}", lambda x: exp(float(t) * x), []),
        (rf"\sin({k}X)", lambda x: sin(k * x), []),
        (rf"\cos(X)", lambda x: cos(x), []),
        (rf"\left|{shift}\right|", lambda x: abs(x - float(c)), [float(c)]),
        (rf"\max({shift},0)", lambda x: max(x - float(c), 0.0), [float(c)]),
        (rf"\min(X,{tex(c)})", lambda x: min(x, float(c)), [float(c)]),
        (rf"\frac{{1}}{{1+X^{{2}}}}", lambda x: 1 / (1 + x * x), []),
        (rf"X e^{{{tex(t)}X}}", lambda x: x * exp(float(t) * x), []),
        (rf"\left|X\right| X^{{{k}}}", lambda x: abs(x) * x ** k, [0.0]),
    ]
    if low >= 0:
        choices += [
            (r"\ln(X)", lambda x: log(x), []),
            (r"\sqrt{X}", lambda x: sqrt(x), []),
            (r"\frac{1}{X}", lambda x: 1 / x, []),
            (r"\frac{1}{\sqrt{X}}", lambda x: 1 / sqrt(x), []),
            (r"X\ln(X)", lambda x: x * log(x), []),
            (rf"\frac{{1}}{{X+{k}}}", lambda x: 1 / (x + k), []),
            (r"\left|\ln(X)\right|", lambda x: abs(log(x)), [1.0]),
        ]
    first = rng.choice(choices)
    if rng.random() < 0.3:
        second, s = rng.choice(choices), rng.randint(1, 3)
        return rf"{first[0]}+{s}\left({second[0]}\right)", (lambda x: first[1](x) + s * second[1](x)), first[2] + second[2]
    return first


# --- L'oracolo. ---

def product(g, k):
    """La funzione g k; dove la densità è zero in macchina il prodotto è zero.

    Se g trabocca dove la densità non è ancora zero, il prodotto è infinito: con
    le leggi e gli esponenti della grammatica succede solo se l'integrale diverge.
    Il segno è quello di g nel primo punto più vicino a zero in cui si calcola.
    """
    def value(x):
        weight = k(x)
        if weight == 0:
            return 0.0
        size = weight
        while True:
            try:
                return g(x) * size
            except OverflowError:
                x, size = x / 2, inf
    return value


def piece(f, a, b):
    """Gli integrali della parte positiva e di quella negativa di f su [a, b]."""
    plus = minus = 0.0
    for u in NODES:
        s = pi / 2 * sinh(u)
        if abs(s) > 340:
            continue
        near = (b - a) / (1 + exp(2 * abs(s)))
        try:
            v = f(a + near if s < 0 else b - near)
        except (ValueError, ZeroDivisionError):
            continue
        w = (b - a) / 2 * (pi / 2 * cosh(u)) / cosh(s) ** 2 * STEP
        if v > 0:
            plus += v * w if w else 0.0
        elif v < 0:
            minus -= v * w if w else 0.0
    return plus, minus


def tracts(a, b, points):
    """I tratti (u, v, profondità) in cui si divide (a, b).

    Verso ogni punto delicato e verso l'infinito i tratti sono mezze decadi:
    profondità n vuol dire distanza 10^-n dal punto, o 10^n verso l'infinito.
    """
    cuts = sorted({p for p in points if a < p < b} | {p for p in (a, b) if isfinite(p)}) or [0.0]
    sides = []
    for i, p in enumerate(cuts):
        left = a if i == 0 else (cuts[i - 1] + p) / 2
        right = b if i == len(cuts) - 1 else (p + cuts[i + 1]) / 2
        sides += [(p, -1, p - left), (p, 1, right - p)]
    for p, way, reach in sides:
        for j in range(-2 * DEPTH, 2 * DEPTH):
            near, far = 10 ** (j / 2), min(10 ** ((j + 1) / 2), reach)
            if near < far:
                yield min(p + way * near, p + way * far), max(p + way * near, p + way * far), max(-j / 2, (j + 1) / 2 if far < reach else 0)


def oracle(f, a, b, points):
    """Le due parti dell'integrale di f: numeri, inf, o None se non si sa."""
    levels = (DEPTH - 4, DEPTH - 2, DEPTH)
    grown = [[0.0] * 3, [0.0] * 3]
    for u, v, depth in tracts(a, b, points):
        for part, value in zip(grown, piece(f, u, v)):
            for i, level in enumerate(levels):
                if depth <= level:
                    part[i] += value
    parts = []
    for low, middle, high in grown:
        if not isfinite(high) or (high - middle > 0.5 * (middle - low) and high - middle > 1e-3 * (1 + high)):
            parts.append(inf)
        else:
            parts.append(high if high - middle < 5e-3 * (1 + high) else None)
    return parts


# --- Il valore di una risposta scritta in LaTeX. ---

TOKEN = re.compile(r"\\left|\\right|\\,|\\cdot|\\[a-zA-Z]+|\d+|\s+|.")
CALLS = {r"\ln": log, r"\sin": sin, r"\cos": cos, r"\arctan": atan, r"\Gamma": gamma,
         r"\Phi": lambda x: erfc(-x / sqrt(2)) / 2}


class Reader:
    """Lettore ricorsivo di espressioni numeriche in LaTeX."""

    def __init__(self, text):
        self.t = [m for m in TOKEN.findall(text) if m.strip() and m not in (r"\left", r"\right", r"\,")]
        self.i = 0

    def peek(self):
        return self.t[self.i] if self.i < len(self.t) else ""

    def take(self, wanted=None):
        token = self.peek()
        if wanted is not None and token != wanted:
            raise ValueError(f"expected {wanted}, got {token}")
        self.i += 1
        return token

    def total(self):
        sign = -1 if self.peek() == "-" else 1
        if self.peek() in "+-" and self.peek():
            self.take()
        value = sign * self.product()
        while self.peek() in ("+", "-"):
            value += self.product() if self.take() == "+" else -self.product()
        return value

    def product(self):
        value = self.power()
        while self.peek() and self.peek() not in ("+", "-", ")", "}", "]", "|"):
            if self.peek() == r"\cdot":
                self.take()
            value *= self.power()
        return value

    def power(self):
        value = self.atom()
        if self.peek() == "^":
            self.take()
            value **= self.group()
        return value

    def group(self):
        if self.peek() != "{":
            return self.atom()
        self.take("{")
        value = self.total()
        self.take("}")
        return value

    def atom(self):
        token = self.take()
        if token.isdigit():
            return float(token)
        if token in ("(", "{"):
            value = self.total()
            self.take(")" if token == "(" else "}")
            return value
        if token == "|":
            value = abs(self.total())
            self.take("|")
            return value
        if token == r"\frac":
            top = self.group()
            return top / self.group()
        if token == r"\sqrt" and self.peek() == "[":
            self.take("[")
            index = self.total()
            self.take("]")
            inside = self.group()
            return abs(inside) ** (1 / index) * (-1 if inside < 0 else 1)
        if token == r"\sqrt":
            return sqrt(self.group())
        if token in CALLS:
            exponent = 1
            if self.peek() == "^":
                self.take()
                exponent = self.group()
            return CALLS[token](self.power()) ** exponent
        if token in (r"\pi", "e"):
            return pi if token == r"\pi" else e
        raise ValueError(f"unknown token {token}")


def answer_value(text):
    """Il numero scritto in text, che deve essere letto per intero."""
    reader = Reader(text)
    value = reader.total()
    if reader.peek():
        raise ValueError(f"left over: {reader.peek()}")
    return value


# --- Il confronto. ---

def altered(certificate, word, change):
    """Il certificato con la voce esadecimale word cambiata da change."""
    def replace(match):
        text = change(bytes.fromhex(match.group(2)).decode()).encode()
        return f"\n{word} {len(text)} {text.hex()}\n"
    return re.sub(rf"\n{word} (\d+) ([0-9a-f]+)\n", replace, certificate, count=1)


# --- I massimi: richiesta, funzione da rendere massima, intervallo. ---

def curve(rng, positive):
    """Un parametro scritto con t: (LaTeX, valore, intervallo LaTeX, sinistra, destra).

    Con positive il parametro deve essere positivo; altrimenti è un numero reale.
    """
    c = Fraction(rng.randint(1, 3), rng.randint(1, 2))
    k = float(c)
    forms = [("t", lambda t: t, "t>0", 0.0, inf), (f"{tex(c)}t", lambda t: k * t, "t>0", 0.0, inf),
             ("t^{2}", lambda t: t * t, "t>0", 0.0, inf), (r"\frac{1}{t}", lambda t: 1 / t, "t>0", 0.0, inf),
             ("e^{t}", exp, r"t\in\mathbb{R}", -inf, inf), (r"\sqrt{t}", sqrt, "t>0", 0.0, inf),
             (f"t+{tex(c)}", lambda t: t + k, "t>0", 0.0, inf), ("t", lambda t: t, f"0<t<{tex(c)}", 0.0, k)]
    if not positive:
        forms = [("t", lambda t: t, r"t\in\mathbb{R}", -inf, inf), (f"t-{tex(c)}", lambda t: t - k, r"t\in\mathbb{R}", -inf, inf),
                 (f"{tex(c)}t", lambda t: k * t, r"t\in\mathbb{R}", -inf, inf), ("t", lambda t: t, f"t<{tex(c)}", -inf, k)]
    return rng.choice(forms)


def likelihood(rng):
    """Una stima di massima verosimiglianza da pochi numeri."""
    kind = rng.choice(["Gamma", "Mean", "Variance", "Laplace", "Shape", "Scale", "Uniform", "Left", "Beta", "Bin", "NegBin", "Poisson"])
    size = rng.randint(1, 4)
    parameter, value, interval, low, high = curve(rng, kind not in ("Mean", "Left"))
    a, b = Fraction(rng.randint(1, 3)), Fraction(rng.randint(1, 4), rng.randint(1, 2))
    p, q = float(a), float(b)
    if kind in ("Bin", "NegBin"):
        parameter, value, interval, low, high = rng.choice([
            ("t", lambda t: t, "0<t<1", 0.0, 1.0), ("1-t", lambda t: 1 - t, "0<t<1", 0.0, 1.0),
            (r"\frac{t}{2}", lambda t: t / 2, "0<t<1", 0.0, 1.0), (r"\frac{e^{t}}{1+e^{t}}", lambda t: 1 / (1 + exp(-t)), r"t\in\mathbb{R}", -inf, inf)])
    data = [Fraction(rng.randint(1, 12), rng.randint(1, 3)) for _ in range(size)]
    if kind in ("Bin", "NegBin", "Poisson"):
        data = [Fraction(rng.randint(0, 5)) for _ in range(size)]
    if kind == "Beta":
        data = [Fraction(rng.randint(1, 6), 7) for _ in range(size)]
    if kind in ("Mean", "Variance", "Laplace"):
        data = [x - 3 for x in data]
    if kind == "Shape":
        data = [x + b for x in data]
    if kind == "Left":
        data = [b - x for x in data]
    minus = lambda x: -inf if x <= 0 else log(x)
    laws = {
        "Gamma": (rf"\operatorname{{Gamma}}({tex(a)},{parameter})", lambda x, v: -p * log(v) - x / v),
        "Mean": (rf"\operatorname{{N}}({parameter},{tex(b)})", lambda x, v: -(x - v) ** 2 / (2 * q)),
        "Variance": (rf"\operatorname{{N}}({tex(a)},{parameter})", lambda x, v: -log(v) / 2 - (x - p) ** 2 / (2 * v)),
        "Laplace": (rf"\operatorname{{Laplace}}({tex(a)},{parameter})", lambda x, v: -log(v) - abs(x - p) / v),
        "Shape": (rf"\operatorname{{Pareto}}({tex(b)},{parameter})", lambda x, v: log(v) + v * log(q) - (v + 1) * log(x)),
        "Scale": (rf"\operatorname{{Pareto}}({parameter},{tex(a)})", lambda x, v: p * log(v) - (p + 1) * log(x) if x >= v * (1 - 1e-12) else -inf),
        "Uniform": (rf"\operatorname{{Uniform}}(0,{parameter})", lambda x, v: -log(v) if x <= v * (1 + 1e-12) else -inf),
        "Left": (rf"\operatorname{{Uniform}}({parameter},{tex(b)})", lambda x, v: -log(q - v) if v < q and x >= v - 1e-12 * (1 + abs(v)) else -inf),
        "Beta": (rf"\operatorname{{Beta}}({parameter},1)", lambda x, v: log(v) + (v - 1) * log(x)),
        "Bin": (rf"\operatorname{{Bin}}(5,{parameter})", lambda x, v: x * minus(v) + (5 - x) * minus(1 - v)),
        "NegBin": (rf"\operatorname{{NegBin}}({tex(a)},{parameter})", lambda x, v: p * minus(v) + x * minus(1 - v)),
        "Poisson": (rf"\operatorname{{Poisson}}({parameter})", lambda x, v: x * log(v) - v),
    }
    name, term = laws[kind]
    numbers = [float(x) for x in data]
    request = rf"\operatorname{{MLE}}_{{{interval}}}({','.join(map(tex, data))}\sim {name})"
    return request, (lambda t: sum(term(x, value(t)) for x in numbers)), low, high


def extremum(rng):
    """Il massimo o il minimo di una funzione di t con pochi termini."""
    bricks = [("t", lambda t: t), ("t^{2}", lambda t: t * t), (r"\ln(t)", log), (r"\frac{1}{t}", lambda t: 1 / t), ("e^{t}", exp), ("e^{-t}", lambda t: exp(-t)),
              (r"\sqrt{t}", sqrt), (r"t\ln(t)", lambda t: t * log(t)), ("t^{3}", lambda t: t ** 3)]
    (u, f), (v, g) = rng.sample(bricks, 2)
    a, b = (Fraction(rng.choice([-3, -2, -1, 1, 2, 3]), rng.randint(1, 2)) for _ in range(2))
    x, y, side = float(a), float(b), rng.choice([1, -1])
    if rng.random() < 0.3:
        text, value = rf"\left({u}\right)\left({v}\right)", lambda t: f(t) * g(t)
    else:
        text, value = rf"{tex(a)}{u}{'' if b < 0 else '+'}{tex(b)}{v}", lambda t: x * f(t) + y * g(t)
    return rf"\operatorname{{arg{'max' if side > 0 else 'min'}}}_{{t>0}}({text})", (lambda t: side * value(t)), 0.0, inf


def beaten(f, low, high, point):
    """Un punto dell'intervallo in cui f non è minore che in point, None se non c'è."""
    if not low < point < high:
        return point
    best = f(point)
    if not isfinite(best):
        return point
    scale = max(abs(point), 1e-3)
    others = [point + side * scale * 10 ** (k / 50 - 2) for k in range(301) for side in (1, -1)]
    others += [end + side * 10 ** (k / 40 - 6) for end, side in ((low, 1), (high, -1)) if isfinite(end) for k in range(300)]
    for t in others:
        if not low < t < high or abs(t - point) < 0.005 * scale:
            continue
        try:
            other = f(t)
        except (OverflowError, ValueError, ZeroDivisionError):
            continue
        if other >= best:
            return t
    return None


def run_engine(engine, work, name, formulas):
    """Le righe del programma per le formule, e i certificati scritti."""
    source, certificates = work / f"{name}.tex", work / f"{name}.cert"
    source.write_text("\\begin{enumerate}\n" + "\n".join(rf"\item $\displaystyle {f}$" for f in formulas) + "\n\\end{enumerate}\n")
    certificates.unlink(missing_ok=True)
    run = subprocess.run([engine, "--certificates", str(certificates), str(source)], capture_output=True, text=True)
    (work / f"{name}.log").write_text(run.stdout + run.stderr)
    lines = {int(m.group(1)): m.group(2) for m in re.finditer(r"^\s*(\d+)\. (.+)$", run.stdout, re.M)}
    return lines, certificates.read_text() if certificates.exists() else ""


def accepted_by(checker, path, blocks):
    """I numeri dei certificati blocks che il verificatore da solo accetta."""
    path.write_text("\n".join(blocks))
    out = subprocess.run([checker, str(path)], capture_output=True, text=True).stdout if blocks else ""
    return [int(m) for m in re.findall(r"^\s*(\d+)\. ACCEPTED", out, re.M)]


def maxima(engine, checker, seed, count, work):
    """Genera i massimi, li confronta con l'oracolo e falsifica i certificati."""
    rng = random.Random(1000003 * seed + 1)
    cases = [likelihood(rng) if rng.random() < 0.7 else extremum(rng) for _ in range(count)]
    lines, text = run_engine(engine, work, f"maxima_{seed}", [c[0] for c in cases])
    bugs, solved, claims = 0, 0, []
    for i, (request, f, low, high) in enumerate(cases, 1):
        found = re.match(r"SOLVED (.*?): (.+)$", lines.get(i, ""))
        if i not in lines:
            bugs += 1
            print(f"BUG no answer for {request}")
        if not found:
            continue
        solved += 1
        answer, _, condition = found.group(2).partition(r"\quad")
        if condition:
            print(f"LIMIT {request}: a condition without letters, {condition}")
        better = beaten(f, low, high, answer_value(answer))
        if better is not None or "certificate checked" not in found.group(1):
            bugs += 1
            print(f"BUG {request} at {answer}; not smaller at {better}")
        claims += [(f"{request}={answer}", "PROVED"), (rf"{request}={answer}+\frac{{1}}{{7}}", "FALSE")]

    # Le uguaglianze con il punto giusto e con uno spostato.
    lines, _ = run_engine(engine, work, f"claims_{seed}", [c[0] for c in claims])
    for i, (claim, wanted) in enumerate(claims, 1):
        verdict = lines.get(i, "")
        if not verdict.startswith(wanted):
            limit = verdict.startswith("NOT PROVED")
            bugs += not limit
            print(f"{'LIMIT' if limit else 'BUG'} {claim} should be {wanted}: {verdict[:60]}")

    # I certificati falsificati: il punto spostato, il campione o la funzione
    # cambiati con lo stesso punto.
    blocks = [b + "\nend\n" for b in re.split(r"\nend\n", text) if b.strip().startswith("certificate maximum")]
    shift = lambda a: rf"{a}+\frac{{1}}{{1000}}"
    forged = [altered(altered(b, "value", shift), "answer", shift) for b in blocks]
    forged += [altered(b, "source", lambda s: s.replace("argmax", "@").replace("argmin", "argmax").replace("@", "argmin")) for b in blocks if "\nstatistic" not in b and b"arg" in bytes.fromhex(re.search(r"source \d+ ([0-9a-f]+)", b).group(1))]
    wrong = accepted_by(checker, work / f"forged_maxima_{seed}.cert", forged)
    replayed = accepted_by(checker, work / f"replay_maxima_{seed}.cert", blocks)
    bugs += len(wrong)
    for k in wrong:
        print(f"BUG forged certificate accepted: {bytes.fromhex(re.search(r'source [0-9]+ ([0-9a-f]+)', forged[k - 1]).group(1)).decode()}")
    print(f"seed {seed}: {count} maxima, {solved} solved, {len(claims)} equalities, {bugs} BUG; "
          f"replayed {len(replayed)}, forged {len(forged)}, accepted forgeries {len(wrong)}")


def expectations(engine, checker, seed, count, work):
    """Genera le medie, le confronta con l'oracolo e falsifica i certificati."""
    rng = random.Random(seed)
    cases = []
    for _ in range(count):
        name, density, low, high, kinks = law(rng)
        text, g, points = function(rng, low, high)
        cases.append((rf"\operatorname{{Mean}}_{{X\sim{name}}}({text})", product(g, density), low, high, kinks + points))
    lines, text = run_engine(engine, work, f"expectations_{seed}", [c[0] for c in cases])
    bugs = suspects = solved = uncertified = 0
    for i, (formula, f, low, high, points) in enumerate(cases, 1):
        line = lines.get(i, "")
        found = re.match(r"SOLVED (.*?): (.+)$", line)
        if not found:
            if not line:
                bugs += 1
                print(f"BUG no answer for {formula}")
            continue
        solved += 1
        uncertified += "certificate checked" not in found.group(1)
        answer = found.group(2)
        plus, minus = oracle(f, low, high, points)
        if answer.startswith(r"\nexists"):
            right = None if None in (plus, minus) else plus == inf and minus == inf
        elif answer.endswith(r"\infty"):
            side, other = (minus, plus) if answer.startswith("-") else (plus, minus)
            right = None if None in (side, other) else side == inf and other != inf
        elif None in (plus, minus):
            right = None
        else:
            value = answer_value(answer.split(r"\quad")[0])
            right = inf not in (plus, minus) and abs(value - (plus - minus)) <= 2e-2 * (1 + plus + minus)
        if right is None:
            suspects += 1
            print(f"SUSPECT {formula} = {answer}; parts {plus}, {minus}")
        elif not right:
            bugs += 1
            print(f"BUG {formula} = {answer}; parts {plus}, {minus}")

    # I certificati falsificati: la risposta spostata o cambiata di natura, e
    # l'enunciato con un'altra funzione.
    blocks = [b + "\nend\n" for b in re.split(r"\nend\n", text) if b.strip().startswith("certificate expectation")]
    forged = []
    for b in blocks:
        finite = lambda a: "\\infty" if a.startswith(r"\nexists") or a == r"-\infty" else "0" if "infty" in a else rf"{a}+\frac{{1}}{{1000}}"
        forged.append(altered(b, "answer", finite))
        forged.append(altered(b, "answer", lambda a: r"-\infty" if a != r"-\infty" else "1"))

        # Una media infinita, o che non esiste, resta tale se si aggiunge 1/7.
        if not re.search("infty|nexists", bytes.fromhex(re.search(r"\nanswer \d+ ([0-9a-f]+)", b).group(1)).decode()):
            forged.append(altered(b, "source", lambda s: re.sub(r"\}\((.*)\)$", r"}(\1+\\frac{1}{7})", s)))
    forged = [f for f in forged if f]
    accepted = accepted_by(checker, work / f"forged_{seed}.cert", forged)
    replayed = len(accepted_by(checker, work / f"replay_{seed}.cert", blocks))
    for k in accepted:
        bugs += 1
        print(f"BUG forged certificate accepted: {bytes.fromhex(re.search(r'source [0-9]+ ([0-9a-f]+)', forged[k - 1]).group(1)).decode()}")
    print(f"seed {seed}: {count} expectations, {solved} solved ({uncertified} without certificate), {bugs} BUG, {suspects} SUSPECT; "
          f"replayed {replayed}, forged {len(forged)}, accepted forgeries {len(accepted)}")


def main():
    """Legge gli argomenti ed esegue i due controlli."""
    engine, checker, seed, count, folder = sys.argv[1:]
    work = Path(folder)
    work.mkdir(parents=True, exist_ok=True)
    expectations(engine, checker, int(seed), int(count), work)
    maxima(engine, checker, int(seed), int(count), work)


if __name__ == "__main__":
    main()
