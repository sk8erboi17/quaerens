r"""Fuzz degli zeri in una regione e dell'indice di un cammino (capitolo 508 di main.c, 500q di checker.c).

Uso:
    python3 -I tools/fuzz/fuzz_complex_zeros.py MOTORE VERIFICATORE CARTELLA [--seed N] [--count M]

Genera enunciati e richieste come
    \operatorname{Zeros}_{\{z\in\mathbb{C}\mid 1<|z-i|<2\}}(z\mapsto z^{3}-2z+i)=2,
    \operatorname{Ind}_{[0,2\pi]\ni t\mapsto e^{2it}+\frac{1}{2}e^{-it}}(\frac{1}{3})=2,
con polinomi di cui si scelgono gli zeri, anche multipli e a volte sul bordo, prodotti con
esponenziali e seni, somme con un termine dominante e una lettera, cerchi, poligoni e curve
trigonometriche.

L'oracolo conta in doppia precisione: somma le variazioni dell'argomento lungo il bordo, con passi
dimezzati finché la funzione cambia poco rispetto al suo modulo. Dove il modulo quasi si annulla
non risponde. Per i polinomi con gli zeri scelti conta anche quelli, uno per uno, e i due conti
devono essere d'accordo.

BUG vuol dire che il programma ha sbagliato, o che il verificatore ha accettato un certificato
alterato di un enunciato falso; SUSPECT che l'oracolo non sa dire. Solo libreria standard.
"""
import cmath
import math
import random
import re
import sys
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fuzz_complex as base
import fuzz_complex_series as series

Unknown = base.Unknown


# ---- L'oracolo ----

def turned(g, a, b, ga, gb, depth=0):
    """La variazione dell'argomento di g fra a e b."""
    m = (a + b) / 2
    gm = g(m)
    small = min(abs(ga), abs(gm), abs(gb))
    if small < 1e-10 * (1 + max(abs(ga), abs(gb))) or depth > 40:
        raise Unknown("a zero on the edge")
    if max(abs(gm - ga), abs(gb - gm)) < 0.4 * small:
        return cmath.phase(gm / ga) + cmath.phase(gb / gm)
    return turned(g, a, m, ga, gm, depth + 1) + turned(g, m, b, gm, gb, depth + 1)


def winding(g, start, end):
    """I giri di g intorno a 0 mentre il parametro va da start a end."""
    at = [start + (end - start) * k / 97 for k in range(98)]
    values = [g(x) for x in at]
    if abs(values[0] - values[-1]) > 1e-9 * (1 + abs(values[0])):
        raise Unknown("an open path")
    turns = sum(turned(g, a, b, u, v) for a, b, u, v in zip(at, at[1:], values, values[1:])) / (2 * math.pi)
    if abs(turns - round(turns)) > 1e-3:
        raise Unknown("not a whole number of turns")
    base.LOSS[0] = 1.0   # il conto dei giri è intero: le cancellazioni nei valori non contano più
    return complex(round(turns))


def broken(corners):
    """La spezzata chiusa, con il parametro da 0 al numero dei vertici."""
    def at(s):
        k = min(int(s), len(corners) - 1)
        a, b = corners[k], corners[(k + 1) % len(corners)]
        return a + (s - k) * (b - a)
    return at


def count(f, region):
    """Gli zeri di f nella regione (kind, centro, limiti)."""
    kind, c, limit = region
    infinity = 1e4
    if kind == "round":
        def disc(r):
            return winding(lambda t: f(c + r * cmath.exp(1j * t)), 0, 2 * math.pi)
        low, high = limit.get(0), limit.get(1)
        total = disc(high if high is not None else infinity)
        return total - (disc(low) if low is not None else 0)
    left, right, bottom, top = (limit.get(k, infinity * (1 if k % 2 else -1)) for k in range(4))
    corners = [complex(left, bottom), complex(right, bottom), complex(right, top), complex(left, top)]
    path = broken(corners)
    return winding(lambda s: f(path(s)), 0, 4)


class Reader(series.Reader):
    """Il lettore di base, più \\operatorname{Zeros} e \\operatorname{Ind}."""

    def closed(self, d):
        return super().closed(d) or self.peek() in ("<", ">", "\\le", "\\ge", "\\leq", "\\geq", "\\land", "\\ni", "\\")

    def number(self):
        return self.sum(None, True)(self.env)

    def region(self):
        """Le disuguaglianze fino a \\}."""
        kind, centre, limit = "round", 0j, {}
        name = self.peek()
        self.at += 1
        self.need("\\in"); self.need("\\mathbb"); self.need("{"); self.need("C"); self.need("}"); self.need("\\mid")

        def side():
            """(tipo, centro) di una quantità, oppure un numero."""
            if self.peek() == "\\operatorname" and self.peek(2) in ("R", "I"):
                which = "re" if self.peek(2) == "R" else "im"
                while self.peek() != "(":
                    self.at += 1
                self.need("("); self.need(name); self.need(")")
                return which, 0j
            if self.peek() == "|" and name in self.tokens[self.at:self.at + 3]:
                self.need("|")
                f = self.sum(None, True)
                self.need("|")
                return "round", -f({**self.env, name: 0j})
            return self.number().real

        while True:
            a = side()
            while True:
                sign = self.peek()
                if sign not in ("<", ">", "\\le", "\\ge", "\\leq", "\\geq"):
                    break
                self.at += 1
                b = side()
                up = sign in ("<", "\\le", "\\leq")
                q, value, below = (a, b, up) if isinstance(a, tuple) else (b, a, not up)
                kind = "round" if q[0] == "round" else "box"
                centre = q[1]
                limit[(2 if q[0] == "im" else 0) + below] = value
                a = b
            if not self.take("\\land"):
                break
        self.need("\\"); self.need("}")
        return kind, centre, limit

    def primary(self, d):
        if self.peek() == "\\operatorname" and self.peek(2) == "Z":
            while self.peek() != "_":
                self.at += 1
            self.need("_"); self.need("{")
            if self.take("\\"):
                self.need("{")
                region = self.region()
            else:
                self.need("\\mathbb"); self.need("{"); self.need("C"); self.need("}")
                region = ("round", 0j, {})
            self.need("}"); self.need("(")
            name = self.peek()
            self.at += 1
            self.need("\\mapsto")
            f = self.sum()
            self.need(")")
            return lambda e: count(lambda z: f({**e, name: z}), region)
        if self.peek() == "\\operatorname" and self.peek(2) == "I" and self.peek(3) == "n":
            while self.peek() != "_":
                self.at += 1
            self.need("_"); self.need("{")
            if self.take("["):
                ends = [self.sum()(self.env)]
                while self.take(","):
                    ends.append(self.sum()(self.env))
                self.need("]")
                if self.take("\\ni"):
                    name = self.peek()
                    self.at += 1
                    self.need("\\mapsto")
                    f = self.sum()
                    path, start, end = (lambda t: f({**self.env, name: complex(t)})), ends[0].real, ends[1].real
                else:
                    path, start, end = broken(ends), 0, len(ends)
            else:
                self.need("|")
                name = self.peek()
                c = -self.sum(None, True)({**self.env, name: 0j})
                self.need("|"); self.need("=")
                r = self.sum()(self.env)
                path, start, end = (lambda t: c + r * cmath.exp(1j * t)), 0, 2 * math.pi
            self.need("}"); self.need("(")
            a = self.sum()
            self.need(")")
            return lambda e: winding(lambda t: path(t) - a(e), start, end)
        return super().primary(d)


# ---- Gli enunciati ----

KNOWN = {}   # enunciato: il numero vero, contato sugli zeri scelti


def half(x):
    return str(x) if x.denominator == 1 else f"\\frac{{{x.numerator}}}{{{x.denominator}}}" if x > 0 else f"-\\frac{{{-x.numerator}}}{{{x.denominator}}}"


def written(re_, im_):
    """Un numero di Q(i)."""
    if not im_:
        return half(re_)
    i = {1: "i", -1: "-i"}.get(im_, half(im_) + "i")
    return i if not re_ else half(re_) + ("" if i[0] == "-" else "+") + i


def polynomial(rng, name="z"):
    """(testo, zeri scelti) di un polinomio."""
    n = rng.choice([1, 2, 2, 3, 3, 4, 5])
    grid = rng.choice([1, 1, 2])
    roots = [(Fraction(rng.randint(-3, 3), grid), Fraction(rng.randint(-3, 3), grid)) for _ in range(n)]
    if n > 1 and rng.random() < 0.25:
        roots[1] = roots[0]
    c = [(Fraction(rng.choice([1, 1, 2, -1, 3])), Fraction(rng.choice([0, 0, 0, 1])))]
    for x, y in roots:   # c(z)(z - a)
        c = [(a[0] - (b[0] * x - b[1] * y), a[1] - (b[0] * y + b[1] * x)) for a, b in zip([(0, 0)] + c, c + [(0, 0)])]
    parts = []
    for k in range(n, -1, -1):
        re_, im_ = Fraction(c[k][0]), Fraction(c[k][1])
        if not re_ and not im_:
            continue
        p = "" if not k else name if k == 1 else f"{name}^{{{k}}}"
        text = written(re_, im_)
        if re_ and im_ and p:
            text = f"({text})"
        elif p and text in ("1", "-1"):
            text = text[:-1]
        parts.append(text + p)
    return parts[0] + "".join(p if p[0] == "-" else "+" + p for p in parts[1:]), roots


def inside(rng, roots):
    """(regione scritta, quanti degli zeri scelti ci stanno, 1 se uno sta sul bordo)."""
    kind = rng.random()
    if kind < 0.12:
        return "\\mathbb{C}", len(roots), 0
    if kind < 0.6:
        a = (Fraction(rng.randint(-2, 2)), Fraction(rng.randint(-2, 2))) if rng.random() < 0.5 else (Fraction(0), Fraction(0))
        r, s = sorted(rng.sample([Fraction(k, 2) for k in range(1, 10)], 2))
        size = [(x - a[0]) ** 2 + (y - a[1]) ** 2 for x, y in roots]
        centre = written(-a[0], -a[1])
        v = "|z|" if a == (0, 0) else f"|z{'' if centre[0] == '-' else '+'}{centre}|"
        form = rng.randint(0, 3)
        lt = rng.choice(["<", "<", "\\le "])
        if form < 2:
            return f"\\{{z\\in\\mathbb{{C}}\\mid {v}{lt}{half(s)}\\}}", sum(q < s * s for q in size), s * s in size
        if form == 2:
            return f"\\{{z\\in\\mathbb{{C}}\\mid {half(r)}{lt}{v}{lt}{half(s)}\\}}", sum(r * r < q < s * s for q in size), s * s in size or r * r in size
        return f"\\{{z\\in\\mathbb{{C}}\\mid {v}>{half(r)}\\}}", sum(q > r * r for q in size), r * r in size
    conditions, member, edge = [], [True] * len(roots), False
    for part, word in enumerate(("Re", "Im")):
        low, high = sorted(rng.sample([Fraction(k, 2) for k in range(-7, 8)], 2))
        q = f"\\operatorname{{{word}}}(z)"
        form = rng.randint(0, 4)
        if form == 0:
            continue
        if form == 1:
            conditions.append(f"{q}>{half(low)}"); high = None
        elif form == 2:
            conditions.append(f"{q}<{half(high)}"); low = None
        else:
            conditions.append(f"{half(low)}<{q}<{half(high)}")
        for k, z in enumerate(roots):
            member[k] &= (low is None or z[part] > low) and (high is None or z[part] < high)
        edge |= any((low is not None and z[part] == low) or (high is not None and z[part] == high) for z in roots)
    if not conditions:
        return "\\mathbb{C}", len(roots), 0
    return "\\{z\\in\\mathbb{C}\\mid " + "\\land ".join(conditions) + "\\}", sum(member), edge


def zeros(rng):
    kind = rng.random()
    f, roots = polynomial(rng)
    region, n, edge = inside(rng, roots)
    if kind < 0.65:
        text = f"\\operatorname{{Zeros}}_{{{region}}}(z\\mapsto {f})"
        shown = rng.choice([n, n, n, n + 1, max(0, n - 1)])
        if rng.random() < 0.3:
            KNOWN[text] = (n, edge)
            return text
        KNOWN[f"{text}={shown}"] = (n == shown, edge)
        return f"{text}={shown}"
    if kind < 0.85:
        # Funzioni trascendenti in una regione limitata.
        while "<" not in region or region.count("<") + region.count("\\le") < (1 if "|" in region else 4):
            region, n, edge = inside(rng, roots)
        c = rng.choice(["1", "2", "\\frac{1}{2}", "i", "3"])
        g = rng.choice([f"e^{{z}}-{c}", "\\sin z", "\\cos(2z)", f"z^{{2}}-e^{{z}}", f"z^{{3}}+{c}\\sin z", f"e^{{iz}}+{c}z", f"({f})e^{{z}}", f"\\cosh z-{c}"])
        text = f"\\operatorname{{Zeros}}_{{{region}}}(z\\mapsto {g})"
        return text if rng.random() < 0.7 else f"{text}={rng.randint(0, 3)}"
    # Un termine dominante, con una lettera.
    n, r = rng.randint(1, 5), rng.choice(["1", "2", "\\frac{1}{2}"])
    small, bound = rng.choice([("e^{z}", f"\\frac{{e^{{{r}}}}}{{({r})^{{{n}}}}}"), ("z+1", f"\\frac{{{r}+1}}{{({r})^{{{n}}}}}"), ("iz^{2}-1", f"\\frac{{({r})^{{2}}+1}}{{({r})^{{{n}}}}}")])
    letter = rng.choice(["R", "C"])
    size = "a" if letter == "R" else "|a|"
    shown = rng.choice([n, n, n, n + 1])
    if rng.random() < 0.2:
        bound = "\\frac{1}{4}"
    return f"\\forall a\\in\\mathbb{{{letter}}}\\ ({size}>{bound}\\implies\\operatorname{{Zeros}}_{{\\{{z\\in\\mathbb{{C}}\\mid |z|<{r}\\}}}}(z\\mapsto az^{{{n}}}+{small})={shown})"


def index(rng):
    a = written(Fraction(rng.randint(-4, 4), 2), Fraction(rng.randint(-4, 4), 2))
    kind = rng.random()
    if kind < 0.2:
        c = base.shifted(base.gaussian(rng, 1))
        path = f"|{c}|={rng.choice(['1', '2', chr(92) + 'frac{3}{2}'])}"
    elif kind < 0.5:
        corners = [base.show(base.gaussian(rng, 3)) for _ in range(rng.randint(3, 7))]
        path = "[" + ",".join(corners) + "]"
    else:
        terms = []
        for k in rng.sample([-3, -2, -1, 1, 2, 3], rng.randint(1, 3)):
            c = rng.choice(["", "2", "\\frac{1}{2}", "i", "3"])
            terms.append(f"{c}e^{{{'' if k == 1 else '-' if k == -1 else k}it}}")
        path = "+".join(terms)
        form = rng.random()
        if form < 0.2:
            path = f"{rng.randint(1, 3)}\\cos t+{rng.randint(1, 3)}i\\sin({rng.randint(1, 3)}t)"
        elif form < 0.35:
            path = f"\\frac{{{path}}}{{{rng.randint(2, 4)}+e^{{it}}}}"
        path = f"[0,2\\pi]\\ni t\\mapsto {path}"
    text = f"\\operatorname{{Ind}}_{{{path}}}({a})"
    return text if rng.random() < 0.6 else f"{text}={rng.randint(-2, 2)}"


def random_statement(rng):
    return zeros(rng) if rng.random() < 0.65 else index(rng)


def truth(statement):
    """Il conto numerico; se gli zeri sono noti, i due conti devono essere d'accordo."""
    text = statement.replace("\\displaystyle", "").strip()
    known = KNOWN.get(text)
    if known and known[1]:
        return int(known[0]) if "=" in text else None
    if "\\forall" in text:
        return series.truth(text)
    sides = base.split_relation(text)
    if sides is None:
        return None
    left, equal, right = sides
    same = base.close(base.read(left), base.read(right))
    if known and equal and int(same) != int(known[0]):
        raise AssertionError("the two counts of the oracle differ: " + text)
    return int(same == equal)


PLAIN_FORGE = base.forge   # main replaces base.forge with the function below


def forge(rng, certificate):
    lines = certificate.rstrip("\n").split("\n")
    where = [k for k, l in enumerate(lines) if l.startswith("zeros")]
    if rng.random() < 0.5 or not where:
        return PLAIN_FORGE(rng, certificate)
    k = rng.choice(where)
    data = lines[k].split()
    j = rng.randint(1, 3)
    data[j] = str(rng.choice([-1, 0, 1, 2, 3, 5, 8, 64]))
    lines[k] = " ".join(data)
    answer = base.field(certificate, "answer")
    out = "\n".join(lines) + "\n"
    if answer not in ("true", "false"):
        answer = str(rng.randint(0, 6))
        out = base.replace_field(out, "answer", answer)
    return out, base.field(certificate, "source"), answer


if __name__ == "__main__":
    base.Reader = Reader
    base.random_value = base.random_parametric = random_statement
    base.truth, base.forge = truth, forge
    base.main()
