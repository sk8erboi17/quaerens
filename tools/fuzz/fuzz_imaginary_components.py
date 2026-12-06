"""Fuzzing differenziale delle uguaglianze con l'unità immaginaria e le radici
quadrate di interi, con lettere intere (regola 18g-2 di main.c), e delle
identità senza quantificatori nelle lettere x, y (regola 20c).

Uso: python3 -I fuzz_imaginary_components.py <eseguibile> <seme> <quanti> <cartella di lavoro>

Genera enunciati di quattro famiglie, li fa decidere al programma e confronta
ogni verdetto con un oracolo scritto qui, che non chiama mai il programma e
non divide nulla in componenti come fa il motore: calcola con i numeri.

I numeri. Un numero di Q(\\sqrt{2}, \\sqrt{3}, ..., i) è un dizionario dal
prodotto di radici, un insieme di primi S con la parte immaginaria e (0 o 1),
al suo coefficiente razionale: vale la somma dei c \\sqrt{prod S} i^{e}. Il
prodotto usa \\sqrt{p} \\sqrt{p} = p e i i = -1. È un modo di scrivere i
numeri, non un'ipotesi: due dizionari diversi possono anche essere lo stesso
numero, e per questo l'oracolo, per dire che un numero è zero, lo calcola
anche in virgola mobile con molte cifre e vuole che i due conti concordino.

Le famiglie, con le lettere a, b, c, d intere (le prime quattro) o libere,
x e y (l'ultima):

  - identità: \\forall (P = Q), con P un'espressione a caso e Q il suo
    sviluppo, giusto o con un coefficiente cambiato. Il grado di P in ogni
    lettera è al più D: un polinomio di grado al più D in ogni lettera che si
    annulla su una griglia di D + 1 interi per lettera è il polinomio nullo,
    quindi il conto sulla griglia decide, per certo;
  - esistenza: \\forall \\exists p, q (P = p + q w), con w = i o \\sqrt{k} i.
    Vale se P ha solo le componenti 1 e w, e queste prendono valori interi
    in ogni punto intero: un polinomio di grado al più D in ogni lettera che
    è intero su D + 1 interi consecutivi per lettera lo è ovunque (lo si
    scrive nella base dei binomiali). Anche questo conto è certo;
  - lettere reali: \\forall a, b \\in \\mathbb{R}\\ (a + b \\sqrt{k} + 0 i = 0
    \\implies a = 0), falso con a = -b \\sqrt{k}: la regola non deve valere tra
    i reali, e il programma non deve dimostrarlo;
  - esempio: \\exists (P = Q). L'oracolo cerca un punto su una finestra:
    trovarlo è certo, non trovarlo no.
  - identità libera: P = Q senza quantificatori, come nell'identità, con le
    lettere x e y e l'unità scritta a caso come i libera o come \\mathrm{i}.
    Vale per ogni x e y se e solo se vale sulla griglia, come sopra; un
    controesempio stampato dal programma si ricalcola come sopra.

Un controesempio stampato dal programma viene ricalcolato qui: se P e Q vi
sono uguali è un errore certo.

Stampa BUG quando il verdetto contraddice un fatto certo, SUSPECT quando
contraddice solo ciò che si vede sulla finestra. I file che scrive vanno nella
cartella di lavoro, mai nel repository.
"""
import itertools
import os
import random
import re
import subprocess
import sys
from fractions import Fraction as Fr

MR, SEED, COUNT, WORK = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
rnd = random.Random(SEED)
LETTERS = "abcd"
RADICANDS = [1, 2, 3, 5, 6, 7, 8, 12]
DEGREE = 3

# --- I numeri di Q(radici, i) --------------------------------------------------

def primes_of(n):
    """La scomposizione di n in fattori primi, come dizionario primo -> esponente."""
    out, p = {}, 2
    while p * p <= n:
        while n % p == 0:
            out[p] = out.get(p, 0) + 1
            n //= p
        p += 1
    if n > 1:
        out[n] = out.get(n, 0) + 1
    return out

def number(c=0, primes=(), imag=0):
    return {} if c == 0 else {(tuple(sorted(primes)), imag): Fr(c)}

def root(k, imag):
    """\\sqrt{k} i^{imag}: k = m^2 s con s libero da quadrati."""
    m, s = 1, []
    for p, e in primes_of(k).items():
        m *= p ** (e // 2)
        if e % 2:
            s.append(p)
    return number(m, s, imag)

def add(x, y, sign=1):
    out = dict(x)
    for key, c in y.items():
        out[key] = out.get(key, 0) + sign * c
        if out[key] == 0:
            del out[key]
    return out

def mul(x, y):
    out = {}
    for (s, e), c in x.items():
        for (t, f), d in y.items():
            common = set(s) & set(t)
            coef = c * d
            for p in common:
                coef *= p
            if e and f:
                coef = -coef
            key = (tuple(sorted(set(s) ^ set(t))), (e + f) % 2)
            out[key] = out.get(key, 0) + coef
            if out[key] == 0:
                del out[key]
    return out

def approx(x):
    """Il valore in virgola mobile, come coppia (parte reale, immaginaria)."""
    re_, im = 0.0, 0.0
    for (s, e), c in x.items():
        v = float(c)
        for p in s:
            v *= p ** 0.5
        if e:
            im += v
        else:
            re_ += v
    return re_, im

def is_zero(x):
    re_, im = approx(x)
    small = abs(re_) < 1e-9 and abs(im) < 1e-9
    if (not x) != small:
        raise AssertionError("the two computations of the oracle disagree on %r" % x)
    return not x

# --- Le espressioni ------------------------------------------------------------

def value(tree, env):
    kind = tree[0]
    if kind == "num":
        return number(tree[1])
    if kind == "var":
        return number(env[tree[1]])
    if kind == "unit":
        return root(tree[1], 1)
    if kind == "root":
        return root(tree[1], 0)
    if kind == "pow":
        out = number(1)
        for _ in range(tree[2]):
            out = mul(out, value(tree[1], env))
        return out
    left, right = value(tree[1], env), value(tree[2], env)
    return add(left, right) if kind == "add" else add(left, right, -1) if kind == "sub" else mul(left, right)

def unit_tex(k, imag):
    unit = "\\mathrm{i}" if imag else ""
    return unit if k == 1 else "\\sqrt{%d}%s" % (k, unit)

def tex(tree):
    kind = tree[0]
    if kind == "num":
        return str(tree[1]) if tree[1] >= 0 else "(%d)" % tree[1]
    if kind == "var":
        return tree[1]
    if kind == "unit":
        return unit_tex(tree[1], 1)
    if kind == "root":
        return unit_tex(tree[1], 0)
    if kind == "pow":
        return "(%s)^{%d}" % (tex(tree[1]), tree[2])
    if kind == "mul":
        return "(%s)(%s)" % (tex(tree[1]), tex(tree[2]))
    return "%s %s (%s)" % (tex(tree[1]), "+" if kind == "add" else "-", tex(tree[2]))

def degree(tree, letter):
    kind = tree[0]
    if kind == "var":
        return 1 if tree[1] == letter else 0
    if kind in ("num", "unit", "root"):
        return 0
    if kind == "pow":
        return degree(tree[1], letter) * tree[2]
    if kind == "mul":
        return degree(tree[1], letter) + degree(tree[2], letter)
    return max(degree(tree[1], letter), degree(tree[2], letter))

def leaf(letters):
    r = rnd.random()
    if r < 0.4:
        return ("var", rnd.choice(letters))
    if r < 0.65:
        return ("num", rnd.randint(-3, 3))
    if r < 0.9:
        return ("unit", rnd.choice(RADICANDS))
    return ("root", rnd.choice(RADICANDS[1:]))

def expression(letters, depth):
    if depth == 0 or rnd.random() < 0.25:
        return leaf(letters)
    kind = rnd.choice(["add", "sub", "mul", "mul", "pow"])
    if kind == "pow":
        return ("pow", expression(letters, depth - 1), 2)
    return (kind, expression(letters, depth - 1), expression(letters, depth - 1))

def bounded(letters):
    """Un'espressione di grado al più DEGREE in ogni lettera."""
    while True:
        tree = expression(letters, 3)
        if all(degree(tree, x) <= DEGREE for x in letters):
            return tree

# --- Lo sviluppo, scritto: la somma dei termini coefficiente per monomio -------

def expansion(tree, letters):
    """Il polinomio di tree: dizionario esponenti -> numero, per interpolazione
    sulla griglia 0..DEGREE in ogni lettera."""
    grid = list(itertools.product(range(DEGREE + 1), repeat=len(letters)))
    values = {g: value(tree, dict(zip(letters, g))) for g in grid}
    # Differenze finite in avanti, lettera per lettera: coefficienti nella base
    # dei binomiali, poi sviluppati nella base delle potenze.
    from math import comb
    table = dict(values)
    for axis in range(len(letters)):
        for step in range(1, DEGREE + 1):
            for g in sorted(grid, key=lambda g: -g[axis]):
                if g[axis] >= step:
                    prev = list(g); prev[axis] -= 1
                    table[g] = add(table[g], table[tuple(prev)], -1)
    poly = {}
    falling = {0: {0: Fr(1)}}
    for n in range(1, DEGREE + 1):
        # comb(x, n) come polinomio in x: x (x - 1) ... (x - n + 1) / n!
        prev = falling[n - 1]
        cur = {}
        for e, c in prev.items():
            cur[e + 1] = cur.get(e + 1, 0) + c / n
            cur[e] = cur.get(e, 0) - c * (n - 1) / n
        falling[n] = cur
    for g, delta in table.items():
        if not delta:
            continue
        parts = [falling[n] for n in g]
        for exps in itertools.product(*[list(p.items()) for p in parts]):
            coef = Fr(1)
            for _, c in exps:
                coef *= c
            key = tuple(e for e, _ in exps)
            poly[key] = add(poly.get(key, {}), {k: v * coef for k, v in delta.items()})
    return {k: v for k, v in poly.items() if v}

def coef_tex(x):
    """Il numero x scritto come somma di c \\sqrt{s} i^{e}, tra parentesi."""
    pieces = []
    for (s, e), c in sorted(x.items()):
        k = 1
        for p in s:
            k *= p
        unit = unit_tex(k, e)
        frac = str(c.numerator) if c.denominator == 1 else "\\frac{%d}{%d}" % (c.numerator, c.denominator)
        pieces.append(frac if not unit else "%s%s" % (frac, unit))
    return "(" + " + ".join(pieces).replace("+ -", "- ") + ")"

def poly_tex(poly, letters):
    terms = []
    for exps, c in sorted(poly.items()):
        mono = "".join("%s^{%d}" % (x, e) if e > 1 else x for x, e in zip(letters, exps) if e)
        terms.append(coef_tex(c) + mono)
    return " + ".join(terms) if terms else "0"

# --- Le famiglie ---------------------------------------------------------------

def quantifier(kind, letters, numbers="\\mathbb{Z}"):
    return "\\%s %s \\in %s\\ " % (kind, ", ".join(letters), numbers)

class Identity:
    def __init__(self):
        self.letters = LETTERS[:rnd.randint(1, 3)]
        self.build()

    def build(self):
        """P a caso e il suo sviluppo, giusto o con un coefficiente cambiato."""
        self.left = bounded(self.letters)
        poly = expansion(self.left, self.letters)
        if rnd.random() < 0.5 and poly:
            key = rnd.choice(list(poly))
            change = rnd.choice([number(1), number(-1), root(rnd.choice(RADICANDS), 1)])
            poly[key] = add(poly[key], change)
            poly = {k: v for k, v in poly.items() if v}
        self.right = poly_tex(poly, self.letters)
        self.poly = poly

    def tex(self):
        return quantifier("forall", self.letters) + "(%s = %s)" % (tex(self.left), self.right)

    def difference(self, env):
        right = {}
        for exps, c in self.poly.items():
            term = dict(c)
            for x, e in zip(self.letters, exps):
                for _ in range(e):
                    term = mul(term, number(env[x]))
            right = add(right, term)
        return add(value(self.left, env), right, -1)

    def check(self, verdict, detail):
        grid = itertools.product(range(DEGREE + 1), repeat=len(self.letters))
        true = all(is_zero(self.difference(dict(zip(self.letters, g)))) for g in grid)
        if detail:
            env = dict((m.group(1), int(m.group(2))) for m in re.finditer(r"([a-z]) = (-?\d+)", detail))
            if set(env) >= set(self.letters) and is_zero(self.difference(env)):
                return [("BUG", "the counterexample %s does not falsify the identity" % detail)]
        if verdict == "P" and not true:
            return [("BUG", "proved, but the identity is false")]
        if verdict == "R" and true:
            return [("BUG", "refuted, but the identity is true")]
        return []

class FreeIdentity(Identity):
    """L'identità senza quantificatori nelle lettere x, y (regola 20c)."""
    def __init__(self):
        self.letters = "xy"[:rnd.randint(1, 2)]
        self.build()
        self.plain = rnd.random() < 0.5

    def tex(self):
        text = "%s = %s" % (tex(self.left), self.right)
        return text.replace("\\mathrm{i}", "i") if self.plain else text

class Existence:
    def __init__(self):
        self.letters = LETTERS[:rnd.randint(1, 2)]
        self.k = rnd.choice(RADICANDS)
        self.left = bounded(self.letters)

    def tex(self):
        w = unit_tex(self.k, 1)
        return quantifier("forall", self.letters) + "\\exists p, q \\in \\mathbb{Z}\\ (%s = p + q%s)" % (tex(self.left), w)

    def check(self, verdict, detail):
        w = root(self.k, 1)
        (wkey, wc), = w.items()
        true = True
        for g in itertools.product(range(DEGREE + 1), repeat=len(self.letters)):
            v = value(self.left, dict(zip(self.letters, g)))
            for key, c in v.items():
                if key == ((), 0):
                    good = c.denominator == 1
                elif key == wkey:
                    good = (c / wc).denominator == 1
                else:
                    good = False
                true = true and good
        if verdict == "P" and not true:
            return [("BUG", "proved, but some component is missing or not an integer")]
        if verdict == "R" and true:
            return [("BUG", "refuted, but both components are integers everywhere")]
        return []

class RealLetters:
    def __init__(self):
        self.k = rnd.choice([2, 3, 5, 6, 7])

    def tex(self):
        return "\\forall a, b \\in \\mathbb{R}\\ (a + b\\sqrt{%d} + 0\\mathrm{i} = 0 \\implies a = 0)" % self.k

    def check(self, verdict, detail):
        return [("BUG", "proved, but a = -\\sqrt{%d}, b = 1 is a counterexample" % self.k)] if verdict == "P" else []

class Example:
    def __init__(self):
        self.letters = LETTERS[:rnd.randint(1, 2)]
        self.left, self.right = bounded(self.letters), bounded(self.letters)

    def tex(self):
        return quantifier("exists", self.letters) + "(%s = %s)" % (tex(self.left), tex(self.right))

    def check(self, verdict, detail):
        window = range(-8, 9)
        found = any(is_zero(add(value(self.left, env), value(self.right, env), -1))
                    for env in (dict(zip(self.letters, g)) for g in itertools.product(window, repeat=len(self.letters))))
        if verdict == "R" and found:
            return [("BUG", "refuted, but a solution exists in the window")]
        if verdict == "P" and not found:
            return [("SUSPECT", "proved, but no solution in the window")]
        return []

def main():
    families = [Identity, Identity, Identity, Existence, Existence, RealLetters, Example, FreeIdentity, FreeIdentity]
    cases = [rnd.choice(families)() for _ in range(COUNT)]
    texts = [case.tex() for case in cases]
    path = os.path.join(WORK, "fuzz_imaginary_components_%d.tex" % SEED)
    with open(path, "w", encoding="utf-8") as out:
        out.write("\\begin{enumerate}\n")
        for text in texts:
            out.write("\\item $\\displaystyle %s$\n" % text)
        out.write("\\end{enumerate}\n")
    run = subprocess.run([MR, path], capture_output=True, text=True, timeout=3600)
    lines = [l for l in run.stdout.splitlines() if re.match(r"\s*\d+\. ", l)]
    if len(lines) != len(cases) or run.returncode not in (0, 1):
        print("BUG: the program answered %d of %d statements (exit %d)\n%s" % (len(lines), len(cases), run.returncode, run.stderr[-2000:]))
        return
    tally = {}
    for number_, (case, text, line) in enumerate(zip(cases, texts, lines), 1):
        answer = line.split(". ", 1)[1]
        verdict = "P" if answer.startswith("PROVED") else "R" if answer.startswith("FALSE") else "N" if answer.startswith("NOT PROVED") else "U"
        detail = answer.split("counterexample ", 1)[1].split(";")[0] if "counterexample " in answer else None
        key = (type(case).__name__, verdict)
        tally[key] = tally.get(key, 0) + 1
        for severity, message in case.check(verdict, detail):
            print("%s %d [%s]: %s\n      %s" % (severity, number_, answer[:60], message, text))
    print("seed %d:" % SEED, ", ".join("%s %s=%d" % (k[0], k[1], v) for k, v in sorted(tally.items())))


main()
