#!/usr/bin/env python3
"""Fuzz dei verdetti ai limiti di risorse (2a e 59g-1 di main.c).

Uso:
    python3 -I fuzz_resource_verdicts.py <mathresearcher> <seme> <quanti> <cartella di lavoro>

Genera enunciati di famiglie la cui grandezza attraversa un limite del
programma (il grado di un polinomio, la lunghezza del testo, il numero di
insiemi, l'esponente di una matrice, le cifre di un decimale), con la loro
verità calcolata qui, e alcuni enunciati fuori dalla notazione. Li manda al
programma con --graph-json e controlla:

  - BUG: un enunciato falso DIMOSTRATO, o uno vero FALSO (l'oracolo è il
    conto esatto di questo script, che non chiama mai il programma);
  - BUG: una riga NON TRATTATO che nomina un limite di risorse, o una riga
    che nomina una risorsa fuori dai sette nomi;
  - BUG: un enunciato fuori dalla notazione che non è NON TRATTATO;
  - BUG: l'attributo resource del verdetto nel grafo diverso dalla risorsa
    della riga (o presente su un verdetto che non la nomina).

Le altre righe si contano per famiglia: decise, NON DIMOSTRATE con la
risorsa (quale), NON DIMOSTRATE senza, NON TRATTATE. I file scritti stanno
nella cartella di lavoro data, mai nel repository.
"""

from fractions import Fraction
import json
import os
import random
import re
import subprocess
import sys

NAMES = ("work budget", "arithmetic width", "polynomial degree", "problem size", "memory", "text length",
         "recursion depth")
TAG = re.compile(r"\(resource limit: ([a-z ]+)\)")


def polynomial_positivity(rng):
    """x^{2k} + c > 0 su R: vera se e solo se c > 0 (in x = 0 vale c > 0)."""
    k = rng.choice([1, 2, 3, 5, 8, 13, 19, 20, 21, 25, 30, 33, 41, 45])
    c = rng.randint(-3, 3)
    return r"\forall x \in \mathbb{R}\ (x^{%d} %s > 0)" % (2 * k, "+ %d" % c if c >= 0 else "- %d" % -c), c > 0


def long_sum(rng):
    """m volte x, contro m x - d: vera se e solo se d >= 0. Con m grande il
    testo supera i 4096 caratteri dell'enunciato."""
    m = rng.choice([3, 50, 400, 900, 1000, 1100, 1300])
    d = rng.randint(-2, 2)
    body = " + ".join(["x"] * m)
    return r"\forall x \in \mathbb{R}\ (%s \ge %d x %s)" % (body, m, "+ %d" % -d if d <= 0 else "- %d" % d), d >= 0


def set_unions(rng):
    """L'unione di n insiemi, scritta in due ordini (vera), o uguale al primo
    (falsa per n >= 2: basta un elemento in un altro insieme)."""
    n = rng.randint(2, 7)
    letters = "ABCDEFG"[:n]
    left = r" \cup ".join(letters)
    if rng.randrange(2):
        return "%s = %s" % (left, r" \cup ".join(reversed(letters))), True
    return "%s = %s" % (left, letters[0]), False


def matrix_power(rng):
    """[[1, 1], [0, 1]]^k = [[1, j], [0, 1]]: vera se e solo se j = k."""
    k = rng.choice([2, 10, 100, 500, 999, 1000, 1001, 5000])
    j = k if rng.randrange(2) else k + rng.choice([-1, 1])
    return (r"\begin{pmatrix} 1 & 1 \\ 0 & 1 \end{pmatrix}^{%d} = \begin{pmatrix} 1 & %d \\ 0 & 1 \end{pmatrix}" % (k, j),
            j == k)


def long_decimal(rng):
    """0.11...1 (d cifre) confrontato con 1/9: il decimale finito è minore di
    1/9 = 0.111..., sempre."""
    d = rng.choice([3, 20, 100, 1000, 3000, 5000])
    smaller = rng.randrange(2)
    decimal = "0." + "1" * d
    if smaller:
        return r"%s < \frac{1}{9}" % decimal, True
    return r"%s > \frac{1}{9}" % decimal, False


def outside(rng):
    """Enunciati fuori dalla notazione: un operatore che il lettore non
    conosce, una parentesi aperta, un confronto senza quantificatore."""
    k = rng.randint(1, 9)
    return rng.choice([r"\forall x \in \mathbb{R}\ (x \oplus %d = %d)" % (k, k),
                       r"\forall x \in \mathbb{R}\ (x^{2} + %d > 0" % k,
                       r"x^{2} + %d > 0" % k]), None


FAMILIES = (polynomial_positivity, long_sum, set_unions, matrix_power, long_decimal, outside)


def main():
    if len(sys.argv) != 5:
        print(__doc__)
        return 2
    program, seed, count, work = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
    os.makedirs(work, exist_ok=True)
    rng = random.Random(seed)
    items = []
    for i in range(count):
        family = FAMILIES[i % len(FAMILIES)]
        text, truth = family(rng)
        items.append((family.__name__, text, truth))
    data = os.path.join(work, "resource_%d.tex" % seed)
    graph = os.path.join(work, "resource_%d.jsonl" % seed)
    with open(data, "w") as out:
        out.write("\\begin{enumerate}\n")
        for _, text, _ in items:
            out.write("\\item $\\displaystyle %s$\n" % text)
        out.write("\\end{enumerate}\n")
    run = subprocess.run([program, "--graph-json", graph, data], capture_output=True, text=True, timeout=3600)
    rows = re.findall(r"^\s*(\d+)\. (PROVED|FALSE|SOLVED|NOT PROVED|UNSUPPORTED)(.*)$", run.stdout, re.M)
    lines = [json.loads(line) for line in open(graph) if line.strip()][1:]
    bugs, tally = 0, {}
    if len(rows) != len(items) or len(lines) != len(items):
        print("BUG: %d items, %d verdict lines, %d graph lines" % (len(items), len(rows), len(lines)))
        return 1
    for (family, text, truth), (number, verdict, rest), record in zip(items, rows, lines):
        named = TAG.findall(rest)
        nodes = [n for n in record.get("nodes", []) if n.get("kind") == "verdict"]
        attribute = nodes[0].get("resource") if nodes else None
        problem = None
        if truth is False and verdict == "PROVED":
            problem = "a false statement was proved"
        elif truth is True and verdict == "FALSE":
            problem = "a true statement was called false"
        elif truth is None and verdict != "UNSUPPORTED":
            problem = "a statement outside the notation was not UNSUPPORTED"
        elif verdict == "UNSUPPORTED" and named:
            problem = "an UNSUPPORTED verdict names a resource limit"
        elif any(name not in NAMES for name in named):
            problem = "a resource outside the seven names"
        elif verdict in ("NOT PROVED", "UNSUPPORTED") and attribute != (named[0] if named else None):
            problem = "the graph attribute resource (%s) differs from the line (%s)" % (attribute, named[0] if named else None)
        if problem:
            bugs += 1
            print("BUG %s: %s (%s)\n    %s\n    %s %s" % (number, problem, family, text[:200], verdict, rest[:300]))
        kind = verdict if verdict != "NOT PROVED" else "NOT PROVED (%s)" % (named[0] if named else "no resource")
        tally[(family, kind)] = tally.get((family, kind), 0) + 1
    print("resource verdicts seed %d: %s" % (seed, ", ".join("%s/%s=%d" % (f, k, n) for (f, k), n in sorted(tally.items()))))
    print("%d items, %d BUG" % (len(items), bugs))
    return 1 if bugs else 0


if __name__ == "__main__":
    sys.exit(main())
