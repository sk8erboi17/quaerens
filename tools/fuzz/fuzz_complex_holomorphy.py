#!/usr/bin/env python3
"""Fuzzing dell'olomorfia, delle funzioni armoniche e delle derivate (capitoli 501b e
504a-504d di main.c, 500m di checker.c).

Uso, dalla cartella del progetto, con Python 3 e la sola libreria standard:

    python3 -I tools/fuzz/fuzz_complex_holomorphy.py PROGRAMMA VERIFICATORE CARTELLA [--seed N] [--count N]

Si inventano un dominio aperto e una funzione: polinomi, frazioni con poli dentro, fuori
o sul bordo del dominio, esponenziali, logaritmi, e pezzi con \\overline{z} che a volte si
cancellano. Poi si chiede se è olomorfa, derivabile in un punto, armonica, o quanto vale
la derivata.

L'oracolo non deriva niente e non semplifica. Calcola la funzione in doppia precisione:
le derivate sono differenze centrate in punti a caso del dominio, i poli sono zeri dei
divisori trovati con il metodo di Newton da una griglia, dove la funzione cresce senza
limite, e i tagli sono salti fra punti vicini. Un divisore che si annulla in una
singolarità eliminabile lascia la domanda aperta.

BUG, SUSPECT e i certificati alterati hanno il significato di fuzz_complex.py, di cui
si usano il lettore delle formule e il ciclo principale."""

import cmath
import random
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fuzz_complex as base

Unknown = base.Unknown
WORDS = "Holomorphic|HarmonicConjugates|Harmonic|Differentiable"
RELATION = re.compile(r"\\leq?(?![a-zA-Z])|\\geq?(?![a-zA-Z])|\\neq?(?![a-zA-Z])|<|>|=")
STEP = 2e-3


# ---- Gli enunciati ----

def gauss(rng, size=2):
    return complex(rng.randint(-size, size), rng.randint(-size, size) if rng.random() < 0.7 else 0)


def shift(z, name="z"):
    """name - z."""
    if not z:
        return name
    return f"{name}{base.show(-z) if base.show(-z).startswith('-') else '+' + base.show(-z)}" if z.real == 0 or z.imag == 0 else f"{name}-({base.show(z)})"


def polynomial(rng, name="z", degree=3):
    terms = []
    for k in range(rng.randint(1, degree), -1, -1):
        c = gauss(rng)
        if c:
            terms.append(f"({base.show(c)})" + (f"{name}^{{{k}}}" if k > 1 else name if k else ""))
    return "+".join(terms) or name


def region(rng):
    """Un dominio aperto di C, scritto, e i punti vicino ai quali mettere i poli."""
    kind = rng.random()
    c, r = gauss(rng, 1), rng.randint(1, 3)
    if kind < 0.3:
        return "\\mathbb{C}", [c, gauss(rng)]
    if kind < 0.55:
        holes = list({gauss(rng) for _ in range(rng.randint(1, 3))})
        return "\\mathbb{C}\\setminus\\{" + ",".join(map(base.show, holes)) + "\\}", holes + holes + [gauss(rng)]
    if kind < 0.75:
        return f"\\{{z\\in\\mathbb{{C}}\\mid|{shift(c)}|<{r}\\}}", [c, c + r, c + r * 1j, c + r + 1, c - r - 1j]
    if kind < 0.85:
        part, side = rng.choice(["Re", "Im"]), rng.choice("<>")
        return f"\\{{z\\in\\mathbb{{C}}\\mid\\operatorname{{{part}}}z{side}{c.real:.0f}\\}}", [c, 1j * c, c + 1, c - 1, c + 1j]
    if kind < 0.93:
        return f"\\{{z\\in\\mathbb{{C}}\\mid 1<|{shift(c)}|<{r + 1}\\}}", [c, c + 1, c + r + 1, c - 1.0]
    return "\\mathbb{C}\\setminus(-\\infty,0]", [0, -1, -2, 1]


def function(rng, near, slit):
    """Una funzione di z, che può non essere olomorfa."""
    def piece():
        kind = rng.random()
        if slit and kind < 0.5:
            return rng.choice(["\\ln z", "\\sqrt{z}", "z\\ln z", "\\frac{1}{\\ln z-3}", "\\sqrt{z}\\ln z", "z^{\\frac{1}{3}}"])
        if kind < 0.3:
            return polynomial(rng)
        if kind < 0.6:
            below = "".join(f"({shift(rng.choice(near) if rng.random() < 0.8 else gauss(rng))})" for _ in range(rng.randint(1, 2)))
            return f"\\frac{{{polynomial(rng, degree=2)}}}{{{below}}}"
        if kind < 0.68:
            return f"\\frac{{{polynomial(rng, degree=1)}}}{{z^{{2}}+{rng.randint(1, 5)}}}"
        if kind < 0.8:
            return rng.choice([f"e^{{{polynomial(rng, degree=2)}}}", f"ze^{{{polynomial(rng, degree=1)}}}", "\\sin(z)", "\\cos(2z)", "\\sinh(z)", f"\\sin({polynomial(rng, degree=2)})"])
        if kind < 0.86:
            return rng.choice(["\\tan z", "\\frac{1}{e^{z}-1}", f"e^{{\\frac{{1}}{{{shift(rng.choice(near))}}}}}", f"\\left({shift(rng.choice(near))}\\right)^{{-2}}"])
        if kind < 0.93:
            return rng.choice(["z\\overline{z}-|z|^{2}", "2\\operatorname{Re}(z)-\\overline{z}", "\\operatorname{Re}(z)+i\\operatorname{Im}(z)", "\\overline{(\\overline{z})^{2}}", "\\operatorname{Re}(z^{2})+i\\operatorname{Im}(z^{2})"])
        return rng.choice(["\\overline{z}", "|z|^{2}", "\\operatorname{Re}(z)", "z^{2}\\overline{z}", "\\operatorname{Im}(z^{2})", "|z|", "\\overline{z}^{2}", "e^{\\overline{z}}"])
    text = piece()
    while rng.random() < 0.35:
        text += rng.choice(["+", "-", "+"]) + piece()
    return text


def real_part(rng, n):
    """I coefficienti interi, in x e y, delle parti reale e immaginaria di un polinomio."""
    parts = [{}, {}]
    for k in range(1, n + 1):
        c = gauss(rng)
        row = [1]
        for _ in range(k):
            row = [a + b for a, b in zip([0] + row, row + [0])]
        for j, b in enumerate(row):
            value = c * b * 1j ** j
            for part, v in enumerate((value.real, value.imag)):
                if round(v):
                    parts[part][k - j, j] = parts[part].get((k - j, j), 0) + round(v)
    return parts


def in_plane(p):
    text = ""
    for (a, b), c in sorted(p.items(), reverse=True):
        if c:
            text += ("+" if c > 0 and text else "" if c > 0 else "-") + (str(abs(c)) if abs(c) != 1 or a == b == 0 else "") + (f"x^{{{a}}}" if a > 1 else "x" * a) + (f"y^{{{b}}}" if b > 1 else "y" * b)
    return text or "0"


def harmonic(rng):
    if rng.random() < 0.3:
        a, b = rng.randint(1, 3), rng.randint(1, 3)
        choice = rng.choice([
            ("\\mathbb{R}^{2}", f"e^{{{a}x}}\\cos({b}y)"), ("\\mathbb{R}^{2}", f"\\sin({a}x)\\sinh({b}y)"),
            (f"\\mathbb{{R}}^{{2}}\\setminus\\{{({a},{b})\\}}", f"\\ln((x-{a})^{{2}}+(y-{rng.choice([b, b, 1])})^{{2}})"),
            ("\\{(x,y)\\in\\mathbb{R}^{2}\\mid x>0\\}", f"\\arctan\\left(\\frac{{{rng.choice(['', '', '2'])}y}}{{x}}\\right)"),
            ("\\mathbb{R}^{2}\\setminus\\{(0,0)\\}", f"\\frac{{x{rng.choice(['', '+y', '-2y', '+1'])}}}{{x^{{2}}+y^{{2}}}}")])
        text = f"\\operatorname{{Harmonic}}_{{{choice[0]}}}((x,y)\\mapsto {choice[1]})"
    else:
        u, v = real_part(rng, rng.randint(1, 4))
        for p in (u, v):
            if rng.random() < 0.25 and p:
                p[rng.choice(list(p))] += rng.choice([-1, 1])
        if rng.random() < 0.5:
            text = f"\\operatorname{{Harmonic}}_{{\\mathbb{{R}}^{{2}}}}((x,y)\\mapsto {in_plane(u)})"
        else:
            text = f"\\operatorname{{HarmonicConjugates}}_{{\\mathbb{{R}}^{{2}}}}((x,y)\\mapsto {in_plane(u)},(x,y)\\mapsto {in_plane(v)})"
    return ("\\lnot" if rng.random() < 0.25 else "") + text


def derivative(rng):
    """\\frac{d}{dz}(f) = g, con g giusta o alterata."""
    a, n, c, d = gauss(rng), rng.randint(1, 3), gauss(rng) or 1, rng.randint(2, 4)
    s, k = base.show, shift(a)
    where, f, g = rng.choice([
        ("\\mathbb{C}", f"({s(c)})z^{{{d}}}+z", f"({s(c * d)})z^{{{d - 1}}}+1"),
        ("\\mathbb{C}", f"ze^{{({s(c)})z}}", f"(1+({s(c)})z)e^{{({s(c)})z}}"),
        (f"\\mathbb{{C}}\\setminus\\{{{s(a)}\\}}", f"\\frac{{1}}{{({k})^{{{n}}}}}", f"-\\frac{{{n}}}{{({k})^{{{n + 1}}}}}"),
        (f"\\mathbb{{C}}\\setminus\\{{{s(a)}\\}}", f"\\frac{{z}}{{{k}}}", f"-\\frac{{{s(a)}}}{{({k})^{{2}}}}"),
        ("\\mathbb{C}\\setminus(-\\infty,0]", "z\\ln z", "\\ln z+1"),
        ("\\mathbb{C}\\setminus(-\\infty,0]", "\\sqrt{z}", "\\frac{1}{2\\sqrt{z}}"),
        ("\\mathbb{C}", f"\\sin({d}z)", f"{d}\\cos({d}z)"),
        ("\\mathbb{C}", f"\\cos(z)^{{{d}}}", f"-{d}\\cos(z)^{{{d - 1}}}\\sin(z)"),
        ("\\mathbb{C}", "|z|^{2}", "\\overline{z}")])
    if rng.random() < 0.3:
        g = rng.choice([g + "+1", "2" + (g if g[0] != "-" else f"({g})"), f"-({g})", g + "+z"])
    return f"\\forall z\\in{where}\\ \\frac{{d}}{{dz}}({f})={g}"


def random_statement(rng):
    kind = rng.random()
    if kind < 0.2:
        return harmonic(rng)
    if kind < 0.35:
        return derivative(rng)
    where, near = region(rng)
    f = function(rng, near, "infty" in where)
    if kind < 0.45:
        return f"\\operatorname{{Differentiable}}_{{z={base.show(gauss(rng, 1))}}}(z\\mapsto {f})"
    if kind < 0.55:
        return f"\\forall a\\in{where.replace('z', 'a')}\\ " + rng.choice(["", "\\lnot", "\\lnot"]) + f"\\operatorname{{Differentiable}}_{{z=a}}(z\\mapsto {f})" if not where.startswith("\\{") else random_statement(rng)
    return ("\\lnot" if rng.random() < 0.2 else "") + f"\\operatorname{{Holomorphic}}_{{{where}}}(z\\mapsto {f})"


# ---- L'oracolo ----

def inner(text, start):
    """Il testo fra la parentesi aperta in start e la sua chiusura, e il posto dopo."""
    depth, k = 0, start
    while True:
        depth += (text[k] in "{(") - (text[k] in "})")
        k += 1
        if not depth:
            return text[start + 1:k - 1], k


def split(text, word):
    parts, depth, start, k = [], 0, 0, 0
    while k < len(text):
        depth += (text[k] in "{(") - (text[k] in "})")
        if not depth and text.startswith(word, k):
            parts.append(text[start:k])
            start = k = k + len(word)
            continue
        k += 1
    return parts + [text[start:]]


class Region:
    """Un dominio letto da un testo: names, e member(punto)."""

    def __init__(self, text):
        self.names, self.conditions, self.holes, self.slit = ["z"], [], [], False
        if text.startswith("\\{"):
            head, body = text[2:-2].split("\\mid", 1)
            names, text = head.split("\\in", 1)
            self.names = names.strip("() ").split(",")
            self.conditions = split(body, "\\land")
        self.plane = text.startswith("\\mathbb{R}")
        if (self.plane or len(self.names) > 1) and self.names == ["z"]:
            self.names = ["x", "y"]
        for piece in text.split("\\setminus")[1:]:
            if piece.startswith("("):
                self.slit = True
            elif self.plane:
                self.holes += [complex(*(base.read(c).real for c in p.split(","))) for p in re.findall(r"\(([^()]*)\)", piece)]
            else:
                self.holes += [base.read(p) for p in piece[2:-2].split(",")]

    def env(self, p):
        return {self.names[0]: p.real + 0j, self.names[1]: p.imag + 0j} if self.plane else {self.names[0]: p}

    def member(self, p):
        if any(abs(p - h) < 1e-7 for h in self.holes) or (self.slit and p.real <= 1e-9 and abs(p.imag) < 1e-9):
            return False
        for c in self.conditions:
            signs, sides = RELATION.findall(c), [base.read(t, self.env(p)).real for t in RELATION.split(c)]
            for sign, a, b in zip(signs, sides, sides[1:]):
                if not (a < b - 1e-9 if sign == "<" else a > b + 1e-9 if sign == ">" else abs(a - b) > 1e-9 if sign.startswith("\\ne") else a <= b if sign.startswith("\\l") else a >= b if sign.startswith("\\g") else abs(a - b) < 1e-9):
                    return False
        return True

    def points(self, rng, count):
        found = []
        for size in (2, 4, 12):
            for _ in range(40 * count):
                p = complex(rng.uniform(-size, size), rng.uniform(-size, size))
                if self.member(p):
                    found.append(p)
                if len(found) >= count:
                    return found
        if not found:
            raise Unknown("empty region")
        return found


def along(f, p, h, step=STEP):
    """La derivata di f in p lungo h, None se i conti non sono stabili."""
    def d(s):
        a, b, c, e = (f(p + k * s * h) for k in (2, 1, -1, -2))
        return (8 * (b - c) - (a - e)) / (12 * s)
    one, two = d(step), d(step / 2)
    return two if abs(one - two) < 1e-7 * (1 + abs(two)) else None


def second(f, p, h, step=8e-3):
    def d(s):
        a, b, m, c, e = (f(p + k * s * h) for k in (2, 1, 0, -1, -2))
        return (-a + 16 * b - 30 * m + 16 * c - e) / (12 * s * s)
    one, two = d(step), d(step / 2)
    return two if abs(one - two) < 1e-5 * (1 + abs(two)) else None


def zeros(g):
    """Gli zeri di g trovati con il metodo di Newton in due variabili reali."""
    found = []
    for j in range(-6, 7):
        for k in range(-6, 7):
            p = complex(j / 1.9, k / 1.9)
            try:
                for _ in range(60):
                    v = g(p)
                    if abs(v) < 1e-14:
                        break
                    s = 1e-6
                    a, b = (g(p + s) - g(p - s)) / (2 * s), (g(p + s * 1j) - g(p - s * 1j)) / (2 * s)
                    det = a.real * b.imag - a.imag * b.real
                    if abs(det) < 1e-300:
                        break
                    move = complex((v.real * b.imag - v.imag * b.real) / det, (a.real * v.imag - a.imag * v.real) / det)
                    p -= move
                    if abs(move) < 1e-14 or abs(p) > 50:
                        break
                q = complex(round(p.real * 60) / 60, round(p.imag * 60) / 60)
                if abs(p - q) < 1e-5 and abs(g(q)) < 1e-13:
                    p = q   # le radici doppie convergono piano: si prova il numero semplice vicino
                if abs(g(p)) < 1e-10 and all(abs(p - z) > 1e-4 for z in found):
                    found.append(p)
            except (ZeroDivisionError, OverflowError, ValueError):
                continue
    return found


def divisors(text):
    """Le scritture che non devono annullarsi in text."""
    below = []
    for m in re.finditer(r"\\frac", text):
        _, k = inner(text, m.end())
        below.append(inner(text, k)[0])
    for m in re.finditer(r"\\tan\s*", text):
        below.append("\\cos(z)" if text[m.end()] != "(" else f"\\cos({inner(text, m.end())[0]})")
    for m in re.finditer(r"\)\^\{-", text):
        depth, k = 0, m.start()
        while True:
            depth += (text[k] in "})") - (text[k] in "{(")
            if not depth:
                break
            k -= 1
        below.append(text[k + 1:m.start()])
    return below


def broken(text, where):
    """0 se text ha un polo o una singolarità essenziale in where; None se ha solo punti in
    cui non è definita, o un taglio; 1 se non si trova niente."""
    f = lambda p: base.read(text, where.env(p))
    answer = 1
    for below in divisors(text):
        for p in zeros(lambda q: base.read(below, where.env(q))):
            if not where.member(p):
                continue
            sizes = []
            for r in (1e-2, 1e-3, 1e-4):
                ring = []
                for k in range(8):
                    try:
                        ring.append(abs(f(p + r * cmath.exp(2j * cmath.pi * (k + 0.3) / 8))))
                    except OverflowError:
                        ring.append(1e300)
                sizes.append(max(ring))
            if sizes[2] > 1e200 or sizes[2] > 5 * sizes[1] > 20 * sizes[0]:
                return 0
            answer = None
    if re.search(r"\\ln|\\sqrt|\^\{\\frac", text):
        for word in re.finditer(r"\\ln\s*|\\sqrt|z(?=\^\{\\frac)", text):
            u = "z" if word.group() == "z" or text[word.end()] == "z" else inner(text, word.end())[0]
            for j in range(-30, 30):
                for k in range(-30, 30):
                    p = complex(j + 0.37, k + 0.41) / 9
                    a, b = base.read(u, where.env(p)), base.read(u, where.env(p + 1j / 9))
                    if where.slit and p.real <= 0 and p.imag < 0 < p.imag + 1 / 9:
                        continue
                    if (a.imag > 0) != (b.imag > 0) and a.real < 0 and b.real < 0 and all(where.member(p + 1j * t / 90) for t in range(11)):
                        return None
    return answer


def cauchy_riemann(text, where, points):
    """1 se le derivate lungo 1 e i vanno d'accordo in tutti i punti, 0 se in uno no."""
    f = lambda p: base.read(text, where.env(p))
    seen = 0
    for p in points:
        a, b = along(f, p, 1), along(f, p, 1j)
        if a is None or b is None or abs(f(p)) > 1e6:
            continue
        gap, size = abs(b - 1j * a), 1 + abs(a) + abs(b) + abs(f(p))
        if gap > 1e-4 * size:
            return 0
        if gap > 1e-6 * size:
            raise Unknown("the numbers do not decide")
        seen += 1
    return 1 if seen else None


def truth(statement):
    """1 vero, 0 falso, None non si sa."""
    text = re.sub(r"\\displaystyle|\\left|\\right(?!a)", "", statement).replace("0]", "0)").strip()
    rng, outer = random.Random(text), None
    if text.startswith("\\forall"):
        k, start = text.index("\\in"), 0
        name = text[7:k].strip()
        start = k = k + 3
        while not text.startswith("\\ ", k) or text[:k].count("{") != text[:k].count("}"):
            k += 1
        outer, text = Region(text[start:k].replace(name, "z") if name != "z" else text[start:k]), text[k + 2:]
    if text.startswith("\\frac{d}{dz}"):
        f, k = inner(text, 12)
        if text[k] != "=":
            raise Unknown("derivative")
        g, seen = text[k + 1:], 0
        points = outer.points(rng, 12)
        same = cauchy_riemann(f, outer, points)
        if same is None or not same:
            return None   # un lato non è definito
        for p in points:
            a, b = along(lambda q: base.read(f, outer.env(q)), p, 1), base.read(g, outer.env(p))
            if a is None or abs(b) > 1e6:
                continue
            if abs(a - b) > 1e-4 * (1 + abs(a) + abs(b)):
                return 0
            seen += abs(a - b) < 1e-6 * (1 + abs(a) + abs(b))
        return 1 if seen > 2 else None
    denied = text.startswith("\\lnot")
    m = re.match(rf"(?:\\lnot)?\\operatorname\{{({WORDS})\}}_", text)
    if not m:
        raise Unknown("statement")
    sub, k = inner(text, m.end())
    maps = [p.split("\\mapsto", 1)[1] for p in split(inner(text, k)[0], ",") if "\\mapsto" in p]
    word = m.group(1)
    if word == "Differentiable":
        where = outer or Region("\\mathbb{C}")
        f = maps[0]
        value = sub.split("=", 1)[1]
        if value == "a":
            if not denied:
                good = broken(f, where)
                return good if not good else cauchy_riemann(f, where, where.points(rng, 25))
            # Falso se in un punto le due derivate vanno d'accordo.
            if broken(f, where) != 1:
                return None
            def gap(p):
                a, b = along(lambda q: base.read(f, where.env(q)), p, 1), along(lambda q: base.read(f, where.env(q)), p, 1j)
                if a is None or b is None:
                    raise ZeroDivisionError
                return b - 1j * a
            if cauchy_riemann(f, where, where.points(rng, 25)) == 1:
                return 0
            return 0 if any(where.member(p) and all(abs(p - h) > 1e-3 for h in where.holes) for p in zeros(lambda p: gap(p) if abs(gap(p)) > 1e-9 else 0j)) else 1
        p = base.read(value)
        near = Region("\\mathbb{C}")
        near.member = lambda q: abs(q - p) < 1e-6
        good = broken(f, near)
        good = good if not good else cauchy_riemann(f, where, [p])
        return good if good is None else int(good != denied)
    where = Region(sub)
    if word == "Holomorphic":
        good = broken(maps[0], where)
        same = cauchy_riemann(maps[0], where, where.points(rng, 25))
        good = 0 if same == 0 else good if not good else same
    else:
        f = [lambda p, t=t: base.read(t, where.env(p)) for t in maps]
        good, seen = 1, 0
        for p in where.points(rng, 15):
            if word == "Harmonic":
                rows = [(second(f[0], p, 1), second(f[0], p, 1j), 1)]
            else:
                rows = [(along(f[0], p, 1), along(f[1], p, 1j), -1), (along(f[0], p, 1j), along(f[1], p, 1), 1)]
            if any(a is None or b is None for a, b, _ in rows):
                continue
            seen += 1
            if any(abs(a + s * b) > 1e-3 * (1 + abs(a) + abs(b)) for a, b, s in rows):
                good = 0
        good = good if seen else None
    return good if good is None else int(good != denied)


# ---- I certificati alterati ----

PLAIN_FORGE = base.forge   # main replaces base.forge with the function below


def forge(rng, certificate):
    lines = certificate.rstrip("\n").split("\n")
    where = [k for k, l in enumerate(lines) if re.match("sample|value|branch|apart|at|point|pole|split", l)]
    order = next(k for k, l in enumerate(lines) if l.startswith("order"))
    pick = rng.random()
    if pick < 0.4 or not where:
        return PLAIN_FORGE(rng, certificate)
    k = rng.choice(where)
    word, *rest = lines[k].split()
    if pick < 0.5:
        lines.insert(order + 1, rng.choice(["apart 1 0", "apart 1 1", "apart 1 i", "at\nsample 1 1\nsample 1 1\npole", "at\npoint 0", "at\npoint i\npole", "void"]))
    elif word == "sample":
        lines[k] = f"sample {rng.choice([-2, -1, 0, 0, 1, 1, 3])} {rng.randint(1, 3)}"
    elif word in ("value", "point"):
        lines[k] = f"{word} " + rng.choice(["-(" + " ".join(rest) + ")", " ".join(rest) + "+1", "1", "0", "i"])
    elif word == "apart":
        lines[k] = f"apart {rest[0]} " + rng.choice(["0", "1", "i", "-i", " ".join(rest[1:]) + "+1"])
    else:
        del lines[k:k + 1 + (word == "branch")]
    return "\n".join(lines) + "\n", base.field(certificate, "source"), base.field(certificate, "answer")


if __name__ == "__main__":
    base.random_value = base.random_parametric = random_statement
    base.truth, base.forge = truth, forge
    base.main()
