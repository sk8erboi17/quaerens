r"""Fuzzing differenziale delle frazioni scritte nelle risposte (18t-e1 di main.c).

Uso: python3 -I fuzz_fraction_signs.py <eseguibile> <seme> <quanti> <cartella di lavoro>

Genera richieste con un parametro, \forall e \in \mathbb{R}\ \{g \in \mathbb{R}
\mid (pe + q)g + (re + s) \mathrel{R} 0\}, con p, q, r, s interi a caso, e
richieste senza parametro \{x \in \mathbb{R} \mid ax^{2} + bx + c \mathrel{R} 0\}.
Il programma risponde con casi sul parametro e con estremi che sono frazioni
(-\frac{29e}{29e - 476} o \frac{29e}{476 - 29e}), o radici di secondo grado.

L'oracolo non usa il programma. Legge la risposta con un lettore suo (numeri,
le lettere e, g, x, \frac, \sqrt, potenze, i confronti anche in catena, \land,
\lor, le parentesi) e la calcola esatta, con le frazioni, in molti punti: per e
valori razionali a caso e gli zeri di pe + q, per g l'estremo vero
-(re + s)/(pe + q) e i suoi vicini; per x le radici, calcolate a 60 cifre, e
punti tra di loro. La risposta deve valere esattamente dove vale la condizione.

Poi la forma: ogni frazione \frac{N}{D} con N e D polinomi in e, con il meno
davanti se c'è, deve avere il numero più piccolo di segni meno tra i quattro
modi di scriverla (N/D, -(-N)/D, (-N)/(-D), -N/(-D)): se ne ha di più è una
riga STYLE, che non è un errore di valore ma una forma diversa da quella dei
libri.

BUG: la risposta riletta non coincide con la condizione in un punto.
SUSPECT: una risposta che qui non si sa leggere. STYLE: vedi sopra.
"""
import decimal
import os
import random
import re
import subprocess
import sys
from fractions import Fraction

MR, SEED, COUNT, WORK = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
rnd = random.Random(SEED)
decimal.getcontext().prec = 60


class Unreadable(Exception):
    pass


# ---------------------------------------------------------------- il lettore
class Reader:
    """Espressioni e condizioni del LaTeX delle risposte, valutate in un ambiente di numeri."""

    TOKEN = re.compile(r"\\frac|\\sqrt|\\left\(|\\right\)|\\le|\\ge|\\ne|\\land|\\lor|\\forall|\\nexists|\\in|\\mathbb\{R\}|\d+|[a-z]|[-+<>=(){}\[\]^]")

    def __init__(self, text):
        text = re.sub(r"\s+", " ", text)
        self.tokens = self.TOKEN.findall(text)
        if "".join(self.tokens) != text.replace(" ", ""):
            raise Unreadable(text[:80])
        self.at = 0

    def peek(self):
        return self.tokens[self.at] if self.at < len(self.tokens) else None

    def take(self, want=None):
        t = self.peek()
        if t is None or (want and t != want):
            raise Unreadable("expected %s" % want)
        self.at += 1
        return t

    # Le espressioni sono funzioni dell'ambiente.
    def expr(self):
        sign = 1
        if self.peek() in ("-", "+"):
            sign = -1 if self.take() == "-" else 1
        first = self.term()
        parts = [(sign, first)]
        while self.peek() in ("+", "-"):
            s = 1 if self.take() == "+" else -1
            parts.append((s, self.term()))
        return lambda env: sum(s * f(env) for s, f in parts)

    def term(self):
        factors = [self.power()]
        while self.peek() is not None and (self.peek() in ("\\frac", "\\sqrt", "\\left(", "(") or self.peek().isdigit() or
                                           (len(self.peek()) == 1 and self.peek().isalpha())):
            factors.append(self.power())

        def value(env):
            out = 1
            for f in factors:
                out = out * f(env)
            return out
        return value

    def power(self):
        base = self.atom()
        if self.peek() == "^":
            self.take()
            self.take("{")
            n = int(self.take())
            self.take("}")
            return lambda env: base(env) ** n
        return base

    def atom(self):
        t = self.take()
        if t.isdigit():
            v = Fraction(int(t))
            return lambda env: v
        if len(t) == 1 and t.isalpha():
            return lambda env: env[t]
        if t in ("(", "\\left("):
            inside = self.expr()
            self.take(")" if t == "(" else "\\right)")
            return inside
        if t == "\\frac":
            self.take("{")
            top = self.expr()
            self.take("}")
            self.take("{")
            bottom = self.expr()
            self.take("}")
            return lambda env: top(env) / bottom(env)
        if t == "\\sqrt":
            self.take("{")
            inside = self.expr()
            self.take("}")
            def root(env):
                v = inside(env)
                if v < 0:
                    raise Unreadable("the square root of a negative number")
                return Fraction((decimal.Decimal(v.numerator) / decimal.Decimal(v.denominator)).sqrt())
            return root
        raise Unreadable(t)

    # Le condizioni: confronti in catena, \land, \lor, parentesi.
    def condition(self):
        parts = [self.conjunction()]
        while self.peek() == "\\lor":
            self.take()
            parts.append(self.conjunction())
        return lambda env: any(p(env) for p in parts)

    def conjunction(self):
        parts = [self.comparison()]
        while self.peek() == "\\land":
            self.take()
            parts.append(self.comparison())
        return lambda env: all(p(env) for p in parts)

    def comparison(self):
        if self.peek() in ("(", "\\left("):
            save = self.at
            t = self.take()
            try:
                inner = self.condition()
                self.take(")" if t == "(" else "\\right)")
                if self.peek() not in ("<", ">", "=", "\\le", "\\ge", "\\ne"):
                    return inner
            except Unreadable:
                pass
            self.at = save
        if self.peek() in ("\\forall", "\\nexists"):
            whole = self.take() == "\\forall"
            self.take()
            self.take("\\in")
            self.take("\\mathbb{R}")
            return lambda env: whole
        sides, relations = [self.expr()], []
        while self.peek() in ("<", ">", "=", "\\le", "\\ge", "\\ne"):
            relations.append(self.take())
            sides.append(self.expr())
        if not relations:
            raise Unreadable("no comparison")
        test = {"<": lambda a, b: a < b, ">": lambda a, b: a > b, "=": lambda a, b: a == b, "\\le": lambda a, b: a <= b,
                "\\ge": lambda a, b: a >= b, "\\ne": lambda a, b: a != b}

        def value(env):
            vals = [s(env) for s in sides]
            return all(test[r](vals[i], vals[i + 1]) for i, r in enumerate(relations))
        return value


def read_condition(text):
    r = Reader(text)
    c = r.condition()
    if r.peek() is not None:
        raise Unreadable("text after the condition")
    return c


# ---------------------------------------------------------------- la forma delle frazioni
def poly_of(text):
    """Il polinomio in e scritto in text, come dizionario grado -> coefficiente, o None."""
    text = text.replace(" ", "")
    if not text or "\\" in text:
        return None
    poly = {}
    for m in re.finditer(r"([+-]?)(\d*)(e(?:\^\{(\d+)\})?)?", text):
        if not m.group(0):
            continue
        if not m.group(2) and not m.group(3):
            return None
        c = int(m.group(2) or 1) * (-1 if m.group(1) == "-" else 1)
        k = 0 if not m.group(3) else int(m.group(4) or 1)
        poly[k] = poly.get(k, 0) + c
    return poly


def written_minus(poly):
    return sum(1 for c in poly.values() if c < 0)


def style_problems(answer):
    """Le frazioni \\frac{N}{D} in e con più segni meno del necessario."""
    out = []
    for m in re.finditer(r"(-?)\\frac\{([^{}]*)\}\{([^{}]*)\}", answer):
        n, d = poly_of(m.group(2)), poly_of(m.group(3))
        if n is None or d is None or not any(k > 0 for k in list(n) + list(d)):
            continue
        neg = lambda p: {k: -c for k, c in p.items()}
        used = (1 if m.group(1) else 0) + written_minus(n) + written_minus(d)
        if m.group(1):
            n = neg(n)   # il valore è (-N)/D
        forms = [written_minus(n) + written_minus(d), 1 + written_minus(neg(n)) + written_minus(d),
                 written_minus(neg(n)) + written_minus(neg(d)), 1 + written_minus(n) + written_minus(neg(d))]
        if used > min(forms):
            out.append(m.group(0))
    return out


# ---------------------------------------------------------------- i casi
def parametric():
    while True:
        p, q, r, s = (rnd.randint(-40, 40) for _ in range(4))
        if p or q:
            break
    rel = rnd.choice(["<", "\\le", ">", "\\ge"])
    lin = lambda a, b: " + ".join(t for t in ["%de" % a if a else "", "%d" % b if b else ""] if t).replace("+ -", "- ") or "0"
    cond = "(%s)g + (%s) %s 0" % (lin(p, q), lin(r, s), rel) if (r or s) else "(%s)g %s 0" % (lin(p, q), rel)
    text = "\\forall e \\in \\mathbb{R}\\ \\{g \\in \\mathbb{R} \\mid %s\\}" % cond
    return text, ("param", p, q, r, s, rel)


def quadratic():
    while True:
        a, b, c = rnd.choice([1, -1]) * rnd.randint(1, 6), rnd.randint(-12, 12), rnd.randint(-12, 12)
        if b * b - 4 * a * c > 0:
            break
    rel = rnd.choice(["<", "\\le", ">", "\\ge"])
    poly = " + ".join(t for t in ["%dx^{2}" % a, "%dx" % b if b else "", "%d" % c if c else ""] if t).replace("+ -", "- ")
    return "\\{x \\in \\mathbb{R} \\mid %s %s 0\\}" % (poly, rel), ("quad", a, b, c, rel)


def holds(v, rel):
    return {"<": v < 0, "\\le": v <= 0, ">": v > 0, "\\ge": v >= 0}[rel]


def check(answer, data):
    text = answer.split(": ", 1)[1]
    text = re.split(r" \((?:roots|k integer|the )", text)[0].strip()
    cond = read_condition(text)
    if data[0] == "param":
        _, p, q, r, s, rel = data
        es = [Fraction(rnd.randint(-200, 200), rnd.randint(1, 9)) for _ in range(12)]
        if p:
            es.append(Fraction(-q, p))
        for e in es:
            gs = [Fraction(rnd.randint(-50, 50), 7)]
            if p * e + q != 0:
                b = -(r * e + s) / (p * e + q)
                gs += [b, b + Fraction(1, 1000), b - Fraction(1, 1000)]
            for g in gs:
                want = holds((p * e + q) * g + (r * e + s), rel)
                if cond({"e": e, "g": g}) != want:
                    return "bug: at e = %s, g = %s the answer says %s" % (e, g, not want)
        return "ok"
    _, a, b, c, rel = data
    d = decimal.Decimal(b * b - 4 * a * c).sqrt()
    roots = sorted([(-b - d) / (2 * a), (-b + d) / (2 * a)])
    for x in [roots[0] - 1, (roots[0] + roots[1]) / 2, roots[1] + 1]:
        xf = Fraction(x)
        if cond({"x": xf}) != holds(a * xf * xf + b * xf + c, rel):
            return "bug: at x = %s the answer is wrong" % x
    return "ok"


def main():
    cases = [parametric() if i % 3 else quadratic() for i in range(COUNT)]
    path = os.path.join(WORK, "fraction_signs_%d.tex" % SEED)
    with open(path, "w", encoding="utf-8") as out:
        out.write("\\begin{enumerate}\n")
        for text, _ in cases:
            out.write("\\item $\\displaystyle %s$\n" % text)
        out.write("\\end{enumerate}\n")
    run = subprocess.run([MR, path], capture_output=True, text=True, errors="replace", timeout=3600)
    lines = [l.split(". ", 1)[1] for l in run.stdout.splitlines() if re.match(r"\s*\d+\. ", l)]
    if len(lines) != COUNT:
        print("BUG: the program answered %d of %d statements" % (len(lines), COUNT))
        return
    if "WARNING" in run.stdout:
        print("BUG: a step failed its independent check")
    tally = {"ok": 0, "bug": 0, "suspect": 0, "style": 0, "other": 0}
    for number, (line, (text, data)) in enumerate(zip(lines, cases), 1):
        if not line.startswith("SOLVED"):
            tally["other"] += 1
            continue
        try:
            outcome = check(line, data)
        except (Unreadable, ZeroDivisionError, decimal.InvalidOperation, KeyError) as error:
            outcome = "suspect: %s" % error
        kind = outcome.split(":")[0]
        tally[kind] += 1
        if kind != "ok":
            print("%s\n   %d: %s\n   %s" % (outcome.upper(), number, text, line[:250]))
        style = style_problems(line)
        if style:
            tally["style"] += 1
            print("STYLE: %d: %s" % (number, ", ".join(style)))
    print("fraction signs seed %d: %s" % (SEED, ", ".join("%s=%d" % kv for kv in tally.items())))


main()
