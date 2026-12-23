#!/usr/bin/env python3
"""Integrali reali calcolati con i residui contro un oracolo numerico.

Uso: python3 -I fuzz_real_integrals.py <motore> <checker> <cartella> [--seed S] [--count N]
     python3 -I fuzz_real_integrals.py <motore> <checker> <cartella> --file enunciati.txt

Il giro è quello di fuzz_complex.py, che sta nella stessa cartella: valori chiesti
al programma, enunciati veri e falsi costruiti con quei valori, certificati
alterati. Qui cambiano le funzioni inventate e l'oracolo, che non usa residui:
  - su un intervallo limitato la formula di Gauss, divisa finché due stime coincidono;
  - sulla semiretta la regola dei trapezi in u = \\ln x, che per funzioni analitiche
    che decadono converge più in fretta di ogni potenza;
  - se la funzione oscilla, un taglio regolare a distanza X e l'estrapolazione di
    Richardson nelle potenze di 1/X, che elimina la coda non oscillante.
Le lettere si provano in più valori che rispettano domini e ipotesi.

BUG: il programma ha dimostrato un falso, o il verificatore ha accettato un
certificato che lo dichiara. SUSPECT: l'oracolo non sa rispondere.
"""

import importlib.util
import math
import re
from itertools import product
from pathlib import Path

_spec = importlib.util.spec_from_file_location("fuzz_complex", Path(__file__).with_name("fuzz_complex.py"))
base = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(base)
Unknown = base.Unknown


# ---- L'oracolo ----

def guarded(f):
    """f, che vale 0 dove numeratore e denominatore superano i numeri di macchina."""
    def g(x):
        try:
            v = complex(f(x))
        except OverflowError:
            return 0j
        return v if abs(v) < 1e300 else 0j
    return g


def on_logarithms(f):
    """\\int_0^\\infty f con x = e^{u}: trapezi, con nodi che evitano x = 1."""
    last = None
    for h in (0.1, 0.05, 0.025):
        s = 0
        for k in range(int(-90 / h), int(90 / h)):
            x = math.exp((k + 0.37) * h)
            s += f(x) * x
        s *= h
        if last is not None and abs(s - last) < 1e-8 * (1 + abs(s)):
            return s
        last = s
    return None


def with_cutoff(f):
    """\\int_0^\\infty f con un taglio regolare a X = 40, 80, ... e Richardson."""
    def window(t):
        s = 2 * t - 1
        if s <= 0:
            return 1.0
        if s >= 1:
            return 0.0
        y = 1 / (1 - s) - 1 / s
        return 0.0 if y > 700 else 1 / (1 + math.exp(y))
    rows, best = [], None
    for k in range(8):
        x = 40 * 2 ** k
        total = sum(w * f(j + t) * window((j + t) / x) for j in range(x) for t, w in base.NODES)
        row = [total]
        for order in range(1, min(k, 4) + 1):
            row.append(row[-1] + (row[-1] - rows[-1][order - 1]) / (2 ** order - 1))
        rows.append(row)
        if best is not None and abs(row[-1] - best) < 1e-7 * (1 + abs(best)):
            return row[-1]
        best = row[-1]
    raise Unknown("the numerical integral does not settle")


def half_line(f):
    g = guarded(f)
    s = on_logarithms(g)
    return s if s is not None else with_cutoff(g)


class Reader(base.Reader):
    """Aggiunge \\int_{a}^{b} f\\,dx."""

    def end(self):
        if self.peek() == "{":
            return self.group()
        return self.primary(None)

    def integral(self, closed):
        if closed or self.peek(1) == "{" and self.peek(2) == "[":
            return super().integral(closed)
        self.need("_")
        low = self.end()
        self.need("^")
        high = self.end()
        d = [None, False]
        body = self.sum(d)

        def value(e):
            a, b = low(e), high(e)
            f = lambda x: body({**e, d[0]: x})
            if b == math.inf and a == -math.inf:
                return half_line(lambda x: f(x) + f(-x))
            if b == math.inf:
                return half_line(lambda x: f(a.real + x))
            return base.segment(f, a, b)
        return value


def read(text, env=None):
    r = Reader(text, env)
    f = r.sum()
    if r.at != len(r.tokens):
        raise Unknown("text after the value: " + " ".join(r.tokens[r.at:r.at + 6]))
    return f(r.env)


RELATION = re.compile(r"\\leq?(?![a-zA-Z])|\\geq?(?![a-zA-Z])|\\neq?(?![a-zA-Z])|<|>|=")


def holds(chain, env):
    """Una catena a < b \\le c nei valori env."""
    parts, signs = RELATION.split(chain), RELATION.findall(chain)
    v = [read(p, env).real for p in parts]
    test = {"<": lambda a, b: a < b, ">": lambda a, b: a > b, "=": lambda a, b: a == b, "\\n": lambda a, b: a != b, "\\l": lambda a, b: a <= b, "\\g": lambda a, b: a >= b}
    return all(test[s[:2] if s[0] == "\\" else s](v[k], v[k + 1]) for k, s in enumerate(signs))


def truth(statement):
    """1 vero, 0 falso, None non si sa."""
    body = re.sub(r"\\displaystyle|\\left(?![a-zA-Z])|\\right(?![a-zA-Z])", "", statement).strip()
    names, choices, premises = [], [], []
    while body.startswith("\\forall"):
        m = re.match(r"\\forall\s*([^\\]*?|\\[a-z]+)\s*\\in\s*(\\mathbb\{R\}(?:\^\{\+\})?|[\[(][^()\[\]]*[\])])\s*(?:\\ )?\s*(.*)$", body, re.S)
        if not m:
            raise Unknown("quantifier")
        domain, body = m.group(2), m.group(3)
        if domain.startswith("\\"):
            values = [0.7, 1.3, 2.1, 0.4] if domain.endswith("^{+}") else [0.7, -1.2, 1.9, 0.0, -0.4]
        else:
            a, b = (float(read(t).real) if "infty" not in t else math.copysign(4, -1 if "-" in t else 1) for t in domain[1:-1].split(","))
            values = [a + (b - a) * t for t in (0.27, 0.61, 0.83, 0.5)] + [a] * (domain[0] == "[") + [b] * (domain[-1] == "]")
            if a > b:
                values = []
        for n in m.group(1).split(","):
            names.append(n.strip().lstrip("\\"))
            choices.append(values)
    if body.startswith("(") and "\\implies" in body:
        before, body = body[1:].rstrip()[:-1].split("\\implies", 1)
        premises = before.split("\\land")
    sides = base.split_relation(body)
    if sides is None:
        return None
    left, equal, right = sides
    results = []
    for values in product(*choices):
        env = dict(zip(names, values))
        if not all(holds(p, env) for p in premises):
            continue
        results.append(base.close(read(left, env), base.right_side(right, env)))
        if len(results) == 6 or (equal and not results[-1]):
            break
    return int(all(results) if equal else not any(results))


# ---- Gli enunciati inventati ----

def on_a_period(rng):
    k, a = rng.randint(1, 4), rng.randint(2, 5)
    b = rng.randint(1, a - 1) * rng.choice([1, -1])
    even = [f"{a}{b:+d}\\cos t".replace("+1\\", "+\\").replace("-1\\", "-\\"), f"1+{a}\\sin^{{2}}t", "1+\\cos^{2}t", f"{a * a + b * b}{-2 * a * b:+d}\\cos t"]
    odd = [f"{a}{b:+d}\\sin t".replace("+1\\", "+\\").replace("-1\\", "-\\"), f"{2 * a}+\\cos t+\\sin t", f"{a}{b:+d}\\cos({k}t)".replace("+1\\", "+\\").replace("-1\\", "-\\")]
    interval = rng.choice(["_{0}^{2\\pi}", "_{0}^{2\\pi}", "_{-\\pi}^{\\pi}", "_{0}^{\\pi}", "_{0}^{\\frac{\\pi}{2}}", "_{\\pi}^{3\\pi}"])
    whole = "2\\pi" in interval or "-" in interval or "3\\pi" in interval
    top = rng.choice(["1", "1", f"\\cos({k}t)", "\\cos^{2}t", "\\sin^{2}t"] + ([f"\\sin({k}t)", "e^{\\cos t}\\cos(\\sin t)", "e^{2\\cos t}\\cos(t-2\\sin t)", "\\cosh(\\cos t)"] if whole else []))
    bottom = rng.choice(even + (odd if whole else []))
    if rng.random() < 0.3:
        bottom = f"({bottom})^{{2}}"
    if rng.random() < 0.2:
        return f"\\int{interval} {rng.choice(['\\cos^{4}t', '\\sin^{6}t', 'e^{\\cos t}\\cos(\\sin t)', '\\cos(3t)\\cos(t)', '\\cos(\\cos t)\\cosh(\\sin t)'])}\\,dt"
    return f"\\int{interval} \\frac{{{top}}}{{{bottom}}}\\,dt"


def on_the_line(rng):
    w = rng.choice(["x", "2x", "\\pi x", "\\frac{x}{2}", "3x"])
    even = rng.random() < 0.5
    quadratic = [f"x^{{2}}+{rng.choice([1, 2, 3, 4, 9])}"]
    if not even:
        quadratic += ["x^{2}+2x+5", "x^{2}-2x+2", "x^{2}+x+1", "x^{2}+4x+5"]
    high = ["x^{4}+1", "x^{4}+4", "x^{4}+x^{2}+1", "x^{6}+1", "(x^{2}+1)(x^{2}+4)", "(x^{2}+1)^{2}", "(x^{2}+4)^{2}(x^{2}+1)"]
    limits = "_{0}^{\\infty}" if even else "_{-\\infty}^{\\infty}"
    kind = rng.random()
    if kind < 0.35:
        top, bottom = rng.choice([(f"\\cos({w})", rng.choice(quadratic + high)), (f"x\\sin({w})", rng.choice(quadratic + high)), (f"\\cos^{{2}}({w})", rng.choice(quadratic + high)),
                                  (f"x^{{2}}\\cos({w})", rng.choice(high))])
    elif kind < 0.55:
        top, bottom = rng.choice([(f"\\sin({w})", "x"), (f"\\sin^{{2}}({w})", "x^{2}"), (f"\\sin^{{3}}({w})", "x^{3}"), (f"1-\\cos({w})", "x^{2}"), (f"\\sin({w})", "x(x^{2}+1)"),
                                  (f"\\sin({w})\\cos({w})", "x"), ("\\cos x-\\cos(3x)", "x^{2}")])
    elif even:
        top, bottom = rng.choice(["1", "x^{2}", "1+x^{2}"]), rng.choice(high)
    else:
        top, bottom = rng.choice(["1", "x", "1+x", "x^{2}"]), rng.choice(high + ["(x^{2}+2x+2)^{2}", "(x^{2}+x+1)(x^{2}+1)"])
    return f"\\int{limits} \\frac{{{top}}}{{{bottom}}}\\,dx"


def on_the_half_line(rng):
    bottom, degree = rng.choice([("1+x", 1), ("x+2", 1), ("(1+x)^{2}", 2), ("x^{2}+1", 2), ("x^{2}+4", 2), ("x^{2}+x+1", 2), ("x^{3}+1", 3), ("x^{4}+1", 4), ("(x+1)(x+3)", 2),
                                 ("(x^{2}+1)^{2}", 4), ("x^{2}+3x+2", 2)])
    j = rng.choice([0, 0, 1, 1, 2, 3])
    s = rng.choice([x for x in ("0", "\\frac{1}{2}", "-\\frac{1}{2}", "\\frac{1}{3}", "-\\frac{2}{3}", "\\frac{1}{4}", "1", "\\frac{3}{2}")
                    if float(base.read(x).real) < degree - 1])
    power = {"0": "", "1": "x"}.get(s, f"x^{{{s}}}")
    log = "" if not j else rng.choice(["\\ln x", "\\log x"]) if j == 1 else f"(\\ln x)^{{{j}}}"
    if rng.random() < 0.15:
        return rng.choice(["\\int_{0}^{\\infty} \\frac{\\ln x}{x^{2}-1}\\,dx", "\\int_{0}^{\\infty} \\frac{(\\ln x)^{2}}{x^{2}-1}\\,dx", "\\int_{0}^{\\infty} \\frac{\\sqrt{x}-1}{x^{2}-1}\\,dx",
                           "\\int_{0}^{\\infty} \\frac{1}{\\sqrt{x}(1+x)}\\,dx", "\\int_{0}^{\\infty} \\frac{\\sqrt[3]{x}\\ln(2x)}{x^{2}+1}\\,dx"])
    return f"\\int_{{0}}^{{\\infty}} \\frac{{{power}{log if power or log else '1'}}}{{{bottom}}}\\,dx"


def on_waves(rng):
    return rng.choice([
        f"\\int_{{-\\infty}}^{{\\infty}} \\frac{{e^{{\\frac{{x}}{{{rng.randint(2, 5)}}}}}}}{{1+e^{{x}}}}\\,dx",
        f"\\int_{{-\\infty}}^{{\\infty}} \\frac{{e^{{x}}}}{{(e^{{x}}+1)(e^{{x}}+{rng.randint(2, 4)})}}\\,dx",
        f"\\int_{{0}}^{{\\infty}} \\frac{{\\cos({rng.randint(1, 3)}x)}}{{\\cosh x}}\\,dx",
        f"\\int_{{0}}^{{\\infty}} \\frac{{x^{{{rng.choice([2, 4])}}}}}{{\\cosh({rng.choice(['x', '2x', chr(92) + 'pi x'])})}}\\,dx",
        f"\\int_{{0}}^{{\\infty}} \\frac{{x}}{{\\sinh({rng.choice(['x', '3x', chr(92) + 'pi x'])})}}\\,dx",
        f"\\int_{{0}}^{{\\infty}} \\frac{{\\sin({rng.randint(1, 3)}x)}}{{\\sinh x}}\\,dx",
        "\\int_{-\\infty}^{\\infty} \\frac{x^{2}}{\\cosh^{2}x}\\,dx",
        "\\int_{-\\infty}^{\\infty} \\frac{x^{2}e^{x}}{(1+e^{x})^{2}}\\,dx",
        f"\\int_{{-\\infty}}^{{\\infty}} \\frac{{1}}{{e^{{x}}+e^{{-x}}+{rng.randint(1, 3)}}}\\,dx",
        f"\\int_{{0}}^{{\\infty}} \\frac{{\\cosh(\\frac{{x}}{{{rng.randint(2, 4)}}})}}{{\\cosh x}}\\,dx",
        "\\int_{-\\infty}^{\\infty} \\frac{xe^{\\frac{x}{2}}}{1+e^{x}}\\,dx"])


def random_value(rng):
    return rng.choice([on_a_period, on_the_line, on_the_half_line, on_waves])(rng)


def random_parametric(rng):
    """Un integrale con lettere e la formula dei manuali, vera o alterata."""
    n = rng.randint(1, 3)
    good = [
        ("\\forall r \\in (-1,1)", "", f"\\int_{{0}}^{{2\\pi}} \\frac{{\\cos({n}t)}}{{1-2r\\cos t+r^{{2}}}}\\,dt", f"\\frac{{2\\pi r^{{{n}}}}}{{1-r^{{2}}}}"),
        ("\\forall a,b \\in \\mathbb{R}^{+}", "a \\ne b", "\\int_{0}^{\\infty} \\frac{1}{(x^{2}+a^{2})(x^{2}+b^{2})}\\,dx", "\\frac{\\pi}{2ab(a+b)}"),
        ("\\forall a,b \\in \\mathbb{R}", "a > b \\land b > 0", "\\int_{-\\infty}^{\\infty} \\frac{\\cos x}{(x^{2}+a^{2})(x^{2}+b^{2})}\\,dx", "\\frac{\\pi}{a^{2}-b^{2}}\\left(\\frac{e^{-b}}{b}-\\frac{e^{-a}}{a}\\right)"),
        ("\\forall m \\in \\mathbb{R}", "", f"\\int_{{-\\infty}}^{{\\infty}} \\frac{{\\cos(mx)}}{{x^{{2}}+{n * n}}}\\,dx", f"\\frac{{\\pi e^{{-{n}|m|}}}}{{{n}}}"),
        ("\\forall m \\in \\mathbb{R}^{+}", "", f"\\int_{{0}}^{{\\infty}} \\frac{{x\\sin(mx)}}{{x^{{2}}+{n * n}}}\\,dx", f"\\frac{{\\pi e^{{-{n}m}}}}{{2}}"),
        ("\\forall p \\in (0,1)", "", f"\\int_{{0}}^{{\\infty}} \\frac{{x^{{p-1}}}}{{x+{n}}}\\,dx", f"\\frac{{\\pi {n}^{{p-1}}}}{{\\sin(\\pi p)}}"),
        ("\\forall p \\in (-1,1)", "", "\\int_{0}^{\\infty} \\frac{x^{p}}{x^{2}+1}\\,dx", "\\frac{\\pi}{2\\cos\\left(\\frac{\\pi p}{2}\\right)}"),
        ("\\forall p \\in (-1,1)", "", "\\int_{0}^{\\infty} \\frac{\\cosh(px)}{\\cosh x}\\,dx", "\\frac{\\pi}{2\\cos\\left(\\frac{p\\pi}{2}\\right)}"),
        ("\\forall a \\in \\mathbb{R}", "", "\\int_{0}^{\\infty} \\frac{\\cos(ax)}{\\cosh x}\\,dx", "\\frac{\\pi}{2\\cosh\\left(\\frac{a\\pi}{2}\\right)}"),
        ("\\forall a \\in \\mathbb{R}^{+}", "", "\\int_{0}^{\\infty} \\frac{\\ln x}{x^{2}+a^{2}}\\,dx", "\\frac{\\pi\\ln a}{2a}"),
        ("\\forall a \\in \\mathbb{R}^{+}", "", "\\int_{0}^{\\infty} \\frac{1}{x^{4}+a^{4}}\\,dx", "\\frac{\\pi}{2\\sqrt{2}a^{3}}"),
        ("\\forall \\alpha \\in (0,\\pi)", "", "\\int_{0}^{\\infty} \\frac{1}{x^{2}+2x\\cos\\alpha+1}\\,dx", "\\frac{\\alpha}{\\sin\\alpha}"),
        ("\\forall a,b \\in \\mathbb{R}^{+}", "", "\\int_{0}^{\\infty} \\frac{\\cos(ax)-\\cos(bx)}{x^{2}}\\,dx", "\\frac{\\pi(b-a)}{2}"),
    ]
    letters, premise, left, right = rng.choice(good)
    move = rng.random()
    if move < 0.25:
        right = rng.choice(["2", "-", "1+"]) + f"\\left({right}\\right)"
    elif move < 0.4:
        letters = letters.replace("^{+}", "") if "^{+}" in letters else letters
    elif move < 0.5:
        right = right.replace("|m|", "m").replace("(b-a)", "|b-a|").replace("a+b", "a+2b")
    if premise and rng.random() < 0.8:
        return f"{letters}\\ ({premise} \\implies {left} = {right})"
    return f"{letters}\\ {left} = {right}"


# ---- I certificati alterati ----

def forge(rng, certificate):
    """Metà delle volte cambia quello che si dichiara; poi altera anche i dati."""
    source, answer = base.field(certificate, "source"), base.field(certificate, "answer")
    if rng.random() < 0.5:
        if answer in ("true", "false"):
            answer = "false" if answer == "true" else "true"
        else:
            answer = rng.choice([answer + "+1", "-(" + answer + ")", "2(" + answer + ")", "0"])
        certificate = base.replace_field(certificate, "answer", answer)
        if rng.random() < 0.3:
            return certificate, source, answer
    lines = certificate.rstrip("\n").split("\n")
    where = [k for k, l in enumerate(lines) if re.match("root|real|scale|case|split|sample|void|branch|value|order", l)]
    if not where or rng.random() < 0.3:
        return base.forge(rng, certificate)
    k = rng.choice(where)
    word, *rest = lines[k].split()
    if word == "real":
        place = rng.randrange(3)
        rest[place] = str(int(rest[place]) + rng.choice([-1, 1, 2]))
        lines[k] = "real " + " ".join(rest)
        if place == 2 and k + 1 < len(lines) and lines[k + 1].startswith("root"):
            del lines[k + 1]
    elif word in ("case", "split"):
        if rng.random() < 0.5:
            del lines[k]
        else:
            lines[k] = f"{word} {rest[0]}" + (f" {rng.choice([-1, 0, 1])}" if word == "case" else "")
    elif word == "sample":
        lines[k] = f"sample {rng.choice([-3, -1, 0, 1, 2, 7])} {rng.randint(1, 3)}"
    elif word == "void":
        lines[k] = "order 4"
    elif word == "order":
        # Il blocco si dichiara vuoto.
        lines.insert(k + 1, "void")
    elif rng.random() < 0.5:
        lines[k] = f"{word} " + rng.choice(["1", "-1", "2", "i", "0"])
    else:
        lines[k] += rng.choice([" + 1", " + \\pi i", " + 2\\pi i"])
    return "\n".join(lines) + "\n", source, answer


if __name__ == "__main__":
    base.random_value, base.random_parametric, base.read, base.truth, base.forge = random_value, random_parametric, read, truth, forge
    base.main()
