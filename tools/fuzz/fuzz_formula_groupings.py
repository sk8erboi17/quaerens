r"""Fuzzing metamorfico delle parentesi che raggruppano formule.

Uso: python3 -I fuzz_formula_groupings.py <eseguibile> <seme> <quanti> <cartella di lavoro>

Il problema. Una parentesi attorno a una formula la raggruppa e basta: (2 =
2), \left(2 = 2\right) e ((2 = 2)) dicono 2 = 2, e lo stesso vale attorno a
una parte di una congiunzione, ai lati di un'implicazione, al corpo di un
quantificatore, alla condizione di una richiesta. Le parentesi di un termine
invece restano del termine: (1 + 2)^{2} = 9, \forall x \in (0, 1)\ (...).

Che cosa genera. Enunciati di cui l'oracolo conosce la verità: confronti tra
interi (anche con termini tra parentesi), \forall x reale su un quadrato più
una costante, la transitività di < con le sue varianti false, induzioni su
2^{n} > n^{2} e sulla somma dei primi n interi, un \exists reale, un
dominio intervallo (0, 1), congiunzioni, disgiunzioni e negazioni di
confronti chiusi, e richieste \{x \in \mathbb{R} \mid ...\}. Ogni enunciato
è scritto due volte: con le sole parentesi necessarie, e con raggruppamenti
in più, scelti a caso in ogni posto in cui sta una formula (tutto
l'enunciato, una parte, un lato, il corpo, la condizione), nelle forme (F),
\left(F\right), ((F)) e \left(\left(F\right)\right).

L'oracolo è metamorfico e indipendente dal programma: i due testi dicono la
stessa cosa, quindi il verdetto (l'esito e la presenza del certificato, e
per una richiesta le soluzioni scritte) deve essere lo stesso; e la verità,
calcolata qui con gli interi di Python o nota per costruzione, non deve
essere smentita.

BUG: un enunciato falso dimostrato, uno vero dichiarato falso.
MISMATCH: lo stesso enunciato con e senza raggruppamenti riceve verdetti
diversi. Alla fine stampa quanti enunciati, quanti MISMATCH e quanti BUG.
"""
import os
import random
import re
import subprocess
import sys


# ---------------------------------------------------------------- le formule
# Una formula è una tupla: ("cmp", testo), ("and", f, g), ("or", f, g),
# ("implies", f, g), ("not", f), ("forall", prefisso, f), ("exists", prefisso, f),
# ("request", prefisso, f). Il prefisso di un quantificatore è il testo prima
# del corpo ("\forall x \in \mathbb{R}\ "), quello di una richiesta il testo
# prima della condizione ("\{x \in \mathbb{R} \mid ").
def closed_comparison(rnd):
    """Un confronto tra interi, anche con termini tra parentesi: (testo, verità)."""
    a, b, c = rnd.randint(-6, 6), rnd.randint(-6, 6), rnd.randint(-6, 6)
    shape = rnd.randrange(4)
    if shape == 0:
        text, value = "%d + %d" % (a, b) if b >= 0 else "%d - %d" % (a, -b), a + b
    elif shape == 1:
        text, value = "(%d + %d)^{2}" % (a, b) if b >= 0 else "(%d - %d)^{2}" % (a, -b), (a + b) ** 2
    elif shape == 2:
        text, value = "%d \\cdot (%d + %d)" % (a, b, c) if c >= 0 else "%d \\cdot (%d - %d)" % (a, b, -c), a * (b + c)
    else:
        text, value = "\\left(%d + %d\\right)(%d + %d)" % (a, abs(b), c, abs(a)), (a + abs(b)) * (c + abs(a))
    target = value + rnd.choice([0, 0, -1, 1, 2])
    rel = rnd.choice(["=", "<", "\\le", "\\neq"])
    truth = {"=": value == target, "<": value < target, "\\le": value <= target, "\\neq": value != target}[rel]
    return ("cmp", "%s %s %d" % (text, rel, target)), truth


def make_case(rnd):
    """Ritorna (formula, verità), con verità None per una richiesta."""
    kind = rnd.randrange(11)
    if kind <= 1:
        return closed_comparison(rnd)
    if kind == 2:
        (f, p), (g, q) = closed_comparison(rnd), closed_comparison(rnd)
        op = rnd.choice(["and", "and", "or"])
        return (op, f, g), (p and q) if op == "and" else (p or q)
    if kind == 3:
        f, p = closed_comparison(rnd)
        return ("not", f), not p
    if kind == 4:
        a, b = rnd.randint(-5, 5), rnd.randint(-4, 4)
        rel = rnd.choice(["\\ge", ">"])
        inner = "x - %d" % a if a >= 0 else "x + %d" % -a
        body = ("cmp", "(%s)^{2} + %d %s 0" % (inner, b, rel) if b >= 0 else "(%s)^{2} - %d %s 0" % (inner, -b, rel))
        return ("forall", "\\forall x \\in \\mathbb{R}\\ ", body), (b >= 0) if rel == "\\ge" else (b > 0)
    if kind == 5:
        conclusion, truth = rnd.choice([("a < c", True), ("a \\le c", True), ("c < a", False), ("a = c", False)])
        body = ("implies", ("and", ("cmp", "a < b"), ("cmp", "b < c")), ("cmp", conclusion))
        return ("forall", "\\forall a, b, c \\in \\mathbb{R}\\ ", body), truth
    if kind == 6:
        k = rnd.randint(1, 7)
        body = ("implies", ("cmp", "n \\ge %d" % k), ("cmp", "2^{n} > n^{2}"))
        return ("forall", "\\forall n \\in \\mathbb{N}\\ ", body), k >= 5
    if kind == 7:
        right, truth = rnd.choice([("\\frac{n(n + 1)}{2}", True), ("\\frac{n(n - 1)}{2}", False)])
        return ("forall", "\\forall n \\in \\mathbb{N}\\ ", ("cmp", "\\sum_{i=1}^{n} i = %s" % right)), truth
    if kind == 8:
        k = rnd.randint(-3, 5)
        return ("exists", "\\exists x \\in \\mathbb{R}\\ ", ("cmp", "x^{2} = %d" % k)), k >= 0
    if kind == 9:
        rel, truth = rnd.choice([("<", True), ("\\le", True), (">", False)])
        return ("forall", "\\forall x \\in (0, 1)\\ ", ("cmp", "x^{2} %s x" % rel)), truth
    a, b = sorted(rnd.sample(range(-6, 7), 2))
    body = ("and", ("cmp", "x > %d" % a), ("cmp", "x^{2} < %d" % (b * b + 1))) if rnd.random() < 0.5 else ("cmp", "x^{2} < %d" % (b * b + 1))
    return ("request", "\\{x \\in \\mathbb{R} \\mid ", body), None


# ---------------------------------------------------------------- la scrittura
def wrap(text, rnd):
    style = rnd.randrange(4)
    if style == 0:
        return "(%s)" % text
    if style == 1:
        return "\\left(%s\\right)" % text
    if style == 2:
        return "((%s))" % text
    return "\\left(\\left(%s\\right)\\right)" % text


def render(f, rnd, extra, top=True):
    """Il testo di f: con extra uguale a 0 solo con le parentesi necessarie; altrimenti con raggruppamenti in più
    nei posti in cui sta una formula, ognuno con probabilità extra."""
    kind = f[0]
    if kind == "cmp":
        text = f[1]
    elif kind in ("and", "or", "implies"):
        word = {"and": "\\land", "or": "\\lor", "implies": "\\implies"}[kind]
        sides = []
        for child in f[1:]:
            side = render(child, rnd, extra, False)
            if child[0] != "cmp":
                side = "\\left(%s\\right)" % side
            sides.append(side)
        text = "%s %s %s" % (sides[0], word, sides[1])
    elif kind == "not":
        text = "\\lnot \\left(%s\\right)" % render(f[1], rnd, extra, False)
    elif kind in ("forall", "exists"):
        text = "%s\\left(%s\\right)" % (f[1], render(f[2], rnd, extra, False))
    else:
        text = "%s%s\\}" % (f[1], render(f[2], rnd, extra, False))
    # La richiesta intera non si raggruppa: \{x \mid ...\} tra parentesi non è più una richiesta.
    if extra and kind != "request" and rnd.random() < (0.6 if top else extra):
        text = wrap(text, rnd)
    return text


def signature(answer):
    """Ciò che deve restare uguale: l'esito, se c'è il certificato, e le soluzioni di una richiesta."""
    outcome = next((w for w in ("PROVED", "FALSE", "SOLVED", "NOT PROVED", "UNSUPPORTED") if answer.startswith(w)), "?")
    solution = answer.split(": ", 1)[1] if outcome == "SOLVED" and ": " in answer else ""
    return outcome, "certificate checked" in answer, solution


def main():
    if len(sys.argv) != 5:
        print(__doc__)
        return 2
    program, seed, count, work = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
    rnd = random.Random(seed)
    os.makedirs(work, exist_ok=True)
    cases = []
    for _ in range(count):
        f, truth = make_case(rnd)
        plain = render(f, rnd, 0)
        grouped = plain
        while grouped == plain:
            grouped = render(f, rnd, 0.5)
        cases.append((plain, grouped, truth))
    path = os.path.join(work, "groupings_%d.tex" % seed)
    with open(path, "w", encoding="utf-8") as out:
        out.write("\\begin{enumerate}\n")
        for plain, grouped, _ in cases:
            out.write("\\item $\\displaystyle %s$\n\\item $\\displaystyle %s$\n" % (plain, grouped))
        out.write("\\end{enumerate}\n")
    run = subprocess.run([program, path], capture_output=True, text=True, errors="replace", timeout=3600)
    with open(os.path.join(work, "groupings_%d.log" % seed), "w", encoding="utf-8") as out:
        out.write(run.stdout + run.stderr)
    lines = [line.split(". ", 1)[1] for line in run.stdout.splitlines() if re.match(r"\s*\d+\. ", line)]
    if len(lines) != 2 * len(cases) or run.returncode not in (0, 1):
        print("BUG: the program answered %d of %d statements (exit %d)" % (len(lines), 2 * len(cases), run.returncode))
        return 1
    bugs = mismatches = 0
    tally = {}
    for number, (plain, grouped, truth) in enumerate(cases):
        for text, answer in ((plain, lines[2 * number]), (grouped, lines[2 * number + 1])):
            if (answer.startswith("PROVED") and truth is False) or (answer.startswith("FALSE") and truth is True):
                bugs += 1
                print("BUG: %s, but the statement is %s\n   %s" % (answer[:120], "true" if truth else "false", text))
        first, second = signature(lines[2 * number]), signature(lines[2 * number + 1])
        tally[first[0]] = tally.get(first[0], 0) + 1
        if first != second:
            mismatches += 1
            print("MISMATCH: %s | %s\n   %s\n   %s" % (lines[2 * number][:110], lines[2 * number + 1][:110], plain, grouped))
    if "WARNING" in run.stdout:
        print("NOTE: the program discarded steps of its own proofs: %s" % [l for l in run.stdout.splitlines() if "WARNING" in l])
    print("seed %d: %d statements, %d MISMATCH, %d BUG; %s" %
          (seed, len(cases), mismatches, bugs, ", ".join("%s=%d" % kv for kv in sorted(tally.items()))))
    return 1 if bugs or mismatches else 0


if __name__ == "__main__":
    sys.exit(main())
