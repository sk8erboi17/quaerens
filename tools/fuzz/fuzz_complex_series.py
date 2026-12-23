r"""Fuzz delle serie di numeri complessi (capitolo 506 di main.c, 500n di checker.c).

Uso:
    python3 -I tools/fuzz/fuzz_complex_series.py MOTORE VERIFICATORE CARTELLA [--seed N] [--count M]

Genera enunciati con una serie e la sua somma, giusta o alterata:
    \forall z\in\mathbb{C}\ (|z-1|<2\implies\sum_{n=1}^{\infty}\frac{n(z-1)^{n}}{2^{n}}=\ldots),
sviluppi di Laurent fuori da un disco e in una corona, serie esponenziali, logaritmiche e
trigonometriche, e richieste \sum_{n=0}^{\infty}\ldots senza lettere. Alcune condizioni lasciano
punti in cui la serie diverge.

L'oracolo somma la serie: calcola i termini in doppia precisione in punti che rispettano le
condizioni, si ferma quando sono trascurabili, e se decrescono come una potenza di 1/n
estrapola le somme parziali (Richardson). Una serie i cui termini non tendono a 0 in un punto
rende falso l'enunciato: lì non c'è un valore. L'oracolo non usa formule per le somme.

BUG vuol dire che il programma ha sbagliato, o che il verificatore ha accettato un certificato
alterato di un enunciato falso; SUSPECT che l'oracolo non sa dire. Solo libreria standard.
"""
import cmath
import math
import random
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fuzz_complex as base
import fuzz_complex_identities as identities

Unknown = base.Unknown


class Slow(Unknown):
    """La serie converge troppo piano per i numeri dell'oracolo."""


# ---- L'oracolo ----

def total(body, name, start, env):
    """La somma dei termini body(name = start + k) nell'ambiente env."""
    sums, s, small = [], 0j, 0
    size = 0.0
    for k in range(1601):
        try:
            t = body({**env, name: complex(start + k)})
        except OverflowError:
            raise Slow("overflow")   # z^n e 3^n escono dai double anche quando z^n/3^n è piccolo
        s += t
        sums.append(s)
        size = max(size, abs(t))
        if abs(t) > 1e8 * (1 + abs(sums[0])) and k > 60:
            raise ZeroDivisionError   # la serie diverge: niente valore in questo punto
        small = small + 1 if abs(t) <= 1e-17 * (1 + abs(s)) else 0
        if small > 12:
            base.LOSS[0] = max(base.LOSS[0], size / (1e-300 + abs(s)))
            return s
    tail = [abs(sums[k] - sums[k - 1]) for k in range(1200, 1601)]
    # Senza lettere, termini grandi che non calano dicono che la serie diverge. Con una lettera
    # può essere n^2 q^n con |q| appena sotto 1, che cresce a lungo e converge: non si decide.
    if not env and min(tail) > 1e-4 and max(tail[-100:]) > 0.99 * max(tail[:100]):
        raise ZeroDivisionError
    if max(tail) > 1e-4:
        raise Slow("slow series")
    direct = sums[1600]
    # Da N = 1200 a 1600 una potenza n^-p con p <= 5 cala meno di cinque volte, q^n con |q| < 0.99
    # molto di più: lì l'estrapolazione che segue darebbe un numero sbagliato.
    if max(tail[-50:]) < 0.2 * max(tail[:50]):
        if max(tail[-50:]) > 1e-14 * (1 + abs(direct)):
            raise Slow("slow series")
        return direct
    # I termini calano come una potenza: s_N = s + c_1/N + c_2/N^2 + ..., lungo N = 100, 200, 400, ...
    row = [sums[100 * 2 ** j - 1 - start] for j in range(5)]
    for p in range(1, 5):
        row = [(2 ** p * b - a) / (2 ** p - 1) for a, b in zip(row, row[1:])]
    if abs(row[0] - direct) > 0.05 * (1 + abs(direct)):
        raise Slow("slow series")
    return row[0]


class Reader(base.Reader):
    """Il lettore di base, più \\sum_{n=a}^{\\infty} e il fattoriale."""

    def primary(self, d):
        if self.take("\\sum"):
            self.need("_")
            self.need("{")
            name = self.peek()
            self.at += 1
            self.need("=")
            start = self.sum()
            self.need("}")
            self.need("^")
            group = self.take("{")
            self.need("\\infty")
            if group:
                self.need("}")
            body = self.product(None, False)
            return lambda e: total(body, name, round(start(e).real), e)
        f = super().primary(d)
        if self.take("!"):
            def factorial(e, f=f):
                v = f(e)
                if v.imag or v.real != int(v.real) or not 0 <= v.real <= 170:
                    if v.real > 170:
                        return math.inf
                    raise Unknown("factorial")
                return complex(math.factorial(int(v.real)))
            return factorial
        return f


def relation(text, env):
    """Come identities.relation(), ma n=0 sotto una somma non è una relazione."""
    depth, signs = 0, []
    for m in re.finditer(identities.RELATION.pattern + r"|[{}()]", text):
        if m.group() in "{}()":
            depth += (m.group() in "{(") - (m.group() in "})")
        elif not depth:
            signs.append(m)
    if len(signs) != 1:
        raise Unknown("relation")
    a, b = base.read(text[:signs[0].start()], env), base.read(text[signs[0].end():], env)
    return a - b, 1 + abs(a) + abs(b), signs[0].group()


# ---- Gli enunciati ----

def times(c, text):
    """c text, con c un numero scritto."""
    return text if c == "1" else "-" + text if c == "-1" else f"{c}\\cdot {text}" if text[0].isdigit() else f"{c}{text}"


def ratio(rng):
    """(u, condizioni che danno |u| < 1, potenza u^{e} scritta) per un u con lettere."""
    kind = rng.random()
    a = base.gaussian(rng, 1)
    r = rng.randint(1, 3)
    v = base.shifted(a)
    w = v if v == "z" else f"({v})"
    if kind < 0.35:
        c = rng.choice(["", "", "(-1)", "i"])
        body = {"": v, "(-1)": f"-({v})", "i": f"i({v})"}[c]
        u = body if r == 1 else f"\\frac{{{body}}}{{{r}}}"
        def power(e):
            sign = f"{'(-1)' if c == '(-1)' else c}^{{{e}}}" if c else ""
            return f"{sign}{w}^{{{e}}}" if r == 1 else f"\\frac{{{sign}{w}^{{{e}}}}}{{{r}^{{{e}}}}}"
        good = f"|{v}|<{r}"
        if rng.random() < 0.2:
            good = f"0<|{v}|\\land {good}"
        wide = rng.choice([f"|{v}|<{r + 1}", f"|{v}|\\le {r}"])
        return u, good, wide, power, "z"
    if kind < 0.65:
        u = f"\\frac{{{r}}}{{{v}}}"
        def power(e):
            return rng.choice([f"\\left(\\frac{{{r}}}{{{v}}}\\right)^{{{e}}}", f"\\frac{{{r}^{{{e}}}}}{{{w}^{{{e}}}}}", f"{r}^{{{e}}}{w}^{{-({e})}}"])
        good = f"|{v}|>{r}"
        if rng.random() < 0.3:
            good += f"\\land|{v}|<{r + 2}"
        return u, good, f"|{v}|\\ge {r}", power, "z"
    if kind < 0.8:
        return "zw", "|zw|<1", "|z|<1\\land|w|<2", lambda e: f"z^{{{e}}}w^{{{e}}}", "z,w"
    if kind < 0.9:
        return "\\frac{z}{w}", "|z|<|w|", "z\\ne w\\land w\\ne 0", lambda e: rng.choice([f"\\frac{{z^{{{e}}}}}{{w^{{{e}}}}}", f"\\left(\\frac{{z}}{{w}}\\right)^{{{e}}}"]), "z,w"
    return "z^{2}", "|z|<1", "|z|<2", lambda e: f"z^{{2({e})}}", "z"


def geometric(rng):
    """Una somma di \\sum P(n)u^{n+s}."""
    u, good, wide, power, letters = ratio(rng)
    u = f"({u})" if u[0] == "-" else u
    left, right = [], []
    for _ in range(rng.choice([1, 1, 2])):
        c = rng.choice(["1", "1", "2", "3", "-1", "-2"])
        s, kind = rng.randint(0, 2), rng.randint(0, 3)
        v = f"\\left({u}\\right)"
        e = "n" + (f"+{s}" if s else "")
        if kind < 2:
            start = rng.randint(0, 2)
            term, value = power(e), f"\\frac{{{v}^{{{start + s}}}}}{{1-{u}}}" if start + s else f"\\frac{{1}}{{1-{u}}}"
        elif kind == 2:
            start = rng.randint(0, 1)
            term, value = f"n{power(e)}", f"\\frac{{{v}^{{{s + 1}}}}}{{(1-{u})^{{2}}}}"
        else:
            start = 1
            term, value = f"n^{{2}}{power(e)}", f"\\frac{{{v}^{{{s + 1}}}(1+{u})}}{{(1-{u})^{{3}}}}"
        left.append(times(c, f"\\sum_{{n={start}}}^{{\\infty}}{term}"))
        right.append(times(c, value))
    join = lambda parts: parts[0] + "".join(p if p[0] == "-" else "+" + p for p in parts[1:])
    return join(left), join(right), good, wide, letters


def exponential(rng):
    """\\sum \\frac{u^{sn+f}}{(sn+f)!}, anche per un polinomio in n."""
    a, c = base.gaussian(rng, 1), rng.choice(["", "2", "i", "-"])
    v = base.shifted(a)
    u = v if not c else f"{c}({v})"
    w = f"({u})"
    kind = rng.randint(0, 7)
    if kind == 0:
        return f"\\sum_{{n=0}}^{{\\infty}}\\frac{{{w}^{{n}}}}{{n!}}", f"e^{{{u}}}"
    if kind == 1:
        return f"\\sum_{{n=0}}^{{\\infty}}\\frac{{(-1)^{{n}}{w}^{{2n}}}}{{(2n)!}}", f"\\cos({u})"
    if kind == 2:
        return f"\\sum_{{n=0}}^{{\\infty}}\\frac{{(-1)^{{n}}{w}^{{2n+1}}}}{{(2n+1)!}}", f"\\sin({u})"
    if kind == 3:
        return f"\\sum_{{n=1}}^{{\\infty}}\\frac{{{w}^{{2n-1}}}}{{(2n-1)!}}", f"\\sinh({u})"
    if kind == 4:
        return f"\\sum_{{n=0}}^{{\\infty}}\\frac{{n{w}^{{n}}}}{{n!}}", f"{w}e^{{{u}}}"
    if kind == 5:
        return f"\\sum_{{n=0}}^{{\\infty}}\\frac{{(n^{{2}}+1){w}^{{n}}}}{{n!}}", f"({w}^{{2}}+{w}+1)e^{{{u}}}"
    if kind == 6:
        return f"\\sum_{{n=2}}^{{\\infty}}\\frac{{{w}^{{n}}}}{{n!}}", f"e^{{{u}}}-1-{w}"
    return f"\\sum_{{n=0}}^{{\\infty}}\\frac{{{w}^{{n+1}}}}{{(n+1)!}}", f"e^{{{u}}}-1"


def logarithmic(rng):
    a = base.gaussian(rng, 1)
    v = base.shifted(a)
    w = v if v == "z" else f"({v})"
    minus = base.shifted(-a, "-z") if a else "-z"   # -(z - a) = -z + a
    kind = rng.randint(0, 3)
    good, wide = f"|{v}|<1", f"|{v}|\\le 1"
    if kind == 0:
        return f"\\sum_{{n=1}}^{{\\infty}}\\frac{{{w}^{{n}}}}{{n}}", f"-\\ln(1-{w})", good, wide
    if kind == 1:
        return f"\\sum_{{n=1}}^{{\\infty}}\\frac{{(-1)^{{n+1}}{w}^{{n}}}}{{n}}", f"\\ln(1+{w})", good, wide
    if kind == 2:
        return f"\\sum_{{n=0}}^{{\\infty}}\\frac{{{w}^{{2n+1}}}}{{2n+1}}", f"\\frac{{1}}{{2}}(\\ln(1+{w})-\\ln(1-{w}))", good, wide
    return f"\\sum_{{n=1}}^{{\\infty}}\\frac{{{w}^{{n+1}}}}{{n(n+1)}}", f"{w}+(1-{w})\\ln(1-{w})", good, wide


def constant(rng):
    """Una serie senza lettere, da calcolare."""
    p, q = rng.randint(-3, 3), rng.randint(2, 5)
    kind = rng.randint(0, 5)
    if kind == 0:
        a, b = rng.randint(0, 2), rng.randint(1, 3)
        return f"\\sum_{{n=1}}^{{\\infty}}\\frac{{{rng.randint(1, 4)}}}{{(n+{a})(n+{a + b})}}"
    if kind == 1:
        return f"\\sum_{{n=0}}^{{\\infty}}\\frac{{n^{{2}}+{abs(p)}n+1}}{{{q}^{{n}}}}"
    if kind == 2:
        return f"\\sum_{{n=0}}^{{\\infty}}\\frac{{(n+{abs(p)}){rng.randint(2, 3)}^{{n}}}}{{n!}}"
    if kind == 3:
        return f"\\sum_{{n=0}}^{{\\infty}}\\left(\\frac{{1+{abs(p)}i}}{{{q + 2}}}\\right)^{{n}}"
    if kind == 4:
        return f"\\sum_{{n=1}}^{{\\infty}}\\frac{{1}}{{n{q}^{{n}}}}"
    return f"\\sum_{{n=0}}^{{\\infty}}\\frac{{1}}{{({q}n+1)({q}n+2)}}" if q < 5 else "\\sum_{n=0}^{\\infty}\\frac{1}{(3n)!}"


def alter(rng, left, right):
    """Una serie o una somma sbagliate di poco."""
    move = rng.randint(0, 5)
    if move == 0 and "n=0" in left:
        return left.replace("n=0", "n=1", 1), right
    if move == 1 and "n=1" in left:
        return left.replace("n=1", "n=2", 1), right
    if move == 2 and "(-1)" in left:
        return left.replace("(-1)", "1", 1), right
    if move == 3:
        return left, right + "+1"
    if move == 4 and "n!" in left:
        return left.replace("n!", "(n+1)!", 1), right
    return left, f"-({right})"


def random_statement(rng):
    kind = rng.random()
    if kind < 0.15:
        return constant(rng)
    if kind < 0.22:
        a, name = rng.choice(["\\frac{1}{2}", "\\frac{1}{3}", "r"]), rng.choice(["\\cos", "\\sin"])
        top = f"1-{a}\\cos t" if name == "\\cos" else f"{a}\\sin t"
        left, right = f"\\sum_{{n=0}}^{{\\infty}}{a if a == 'r' else '(' + a + ')'}^{{n}}{name}(nt)", f"\\frac{{{top}}}{{1-2\\cdot {a}\\cos t+{a if a == 'r' else '(' + a + ')'}^{{2}}}}"
        if rng.random() < 0.3:
            left, right = alter(rng, left, right)
        return ("\\forall r\\in(0,1)\\ " if a == "r" else "") + f"\\forall t\\in\\mathbb{{R}}\\ {left}={right}"
    if kind < 0.5:
        left, right = exponential(rng)
        if rng.random() < 0.3:
            left, right = alter(rng, left, right)
        return f"\\forall z\\in\\mathbb{{C}}\\ {left}={right}"
    letters = "z"
    if kind < 0.65:
        left, right, good, wide = logarithmic(rng)
    else:
        left, right, good, wide, letters = geometric(rng)
    if rng.random() < 0.25:
        left, right = alter(rng, left, right)
    elif rng.random() < 0.15:
        good = wide
    return f"\\forall {letters}\\in\\mathbb{{C}}\\ ({good}\\implies {left}={right})"


def truth(statement):
    """1 vero, 0 falso, None non si sa. Un punto ammesso in cui la serie diverge rende falso
    l'enunciato; uno in cui converge troppo piano non dice niente."""
    body, letters = statement.replace("\\displaystyle", "").strip(), []
    while m := re.match(r"\\forall\s*([a-z,]+?)\s*\\in\s*(\\mathbb\{[RC]\}|\(0,1\))\\ (.*)$", body, re.S):
        letters += [(x, m.group(2)) for x in m.group(1).split(",")]
        body = m.group(3)
    premises = []
    if body.startswith("(") and len(sides := identities.split(body[1:-1], "\\implies")) == 2:
        premises, body = identities.split(sides[0], "\\land"), sides[1]
    # I punti dipendono solo dall'enunciato: lo stesso enunciato ha la stessa risposta.
    rng, seen = random.Random(statement), 0
    for turn in range(400 if letters else 1):
        s = rng.choice([0.3, 0.6, 1, 1.5, 2, 3, 4, 5])
        env = {x: complex(rng.random()) if where == "(0,1)" else complex(rng.gauss(0, s), rng.gauss(0, s) if "C" in where else 0) for x, where in letters}
        good = True
        for p in premises:
            gap, size, sign = relation(p, env)
            good &= abs(gap) > 1e-9 if "ne" in sign else (gap.real < 0) == (sign[0] == "<" or sign.startswith("\\le"))
        if not good:
            continue
        try:
            gap, size, sign = relation(body, env)
        except ZeroDivisionError:
            return 0
        except Slow:
            continue
        if size > 1e9 or 1e-9 * size < abs(gap) < 1e-6 * size:
            continue
        if (abs(gap) >= 1e-6 * size) != ("ne" in sign):   # i due membri devono differire solo con \\ne
            return 0
        seen += 1
        if seen == 8:
            return 1
    return 1 if seen > 2 or (seen and not letters) else None


PLAIN_FORGE = base.forge   # main replaces base.forge with the function below


def forge(rng, certificate):
    lines = certificate.rstrip("\n").split("\n")
    where = [k for k, l in enumerate(lines) if re.match("base|given|branch|value|order", l)]
    if rng.random() < 0.5 or not where:
        return PLAIN_FORGE(rng, certificate)
    k = rng.choice(where)
    word, *rest = lines[k].split()
    if word in ("base", "value"):
        lines[k] = f"{word} " + rng.choice(["-(" + " ".join(rest) + ")", " ".join(rest) + "+1", "1", "0", "i", "2(" + " ".join(rest) + ")"])
    elif word == "order":
        lines.insert(k + 1, rng.choice(["base 1", "base z", "void", "base 0"]))
    else:
        del lines[k:k + 2]
    return "\n".join(lines) + "\n", base.field(certificate, "source"), base.field(certificate, "answer")


if __name__ == "__main__":
    base.Reader = Reader
    base.random_value = base.random_parametric = random_statement
    base.truth, base.forge = truth, forge
    base.main()
