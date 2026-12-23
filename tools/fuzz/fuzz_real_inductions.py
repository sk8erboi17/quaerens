"""Fuzzing differenziale delle disuguaglianze per induzione con lettere
reali (regola 25f di main.c, sezione 15c di checker.c).

Uso:
    python3 -I fuzz_real_inductions.py <mathresearcher> <seme> <quanti> <cartella di lavoro>

Genera enunciati come

    \\forall n \\in \\mathbb{N}\\ \\forall x \\in \\mathbb{R}\\ (x \\ge -1 \\implies (1 + x)^{n} \\ge 1 + n x)

con forme diverse (Bernoulli con coefficienti cambiati, x^n confrontata con
un numero o con x, il termine del secondo ordine, due lettere), limiti a
caso sulle lettere (inferiore, superiore, entrambi o nessuno, compresi o
esclusi, anche frazioni, scritti a destra o a sinistra), i quantificatori
nei due ordini, i reali o i razionali, n da 1 o da 0, la disuguaglianza
larga o stretta.

L'oracolo non usa nulla del motore: calcola la differenza dei due membri
con le frazioni esatte di Python, per n dal caso base a 30 e per ogni
multiplo di 1/8 tra -12 e 12 dentro i limiti, più gli estremi compresi.

BUG: un enunciato dimostrato per cui l'oracolo trova un controesempio; un
FALSO il cui controesempio (n e i valori delle lettere, letti dalla riga
del verdetto) non rispetta i limiti o non è un controesempio; un
enunciato dimostrato senza il certificato accettato; la riga WARNING.
NOTE: un enunciato non dimostrato per cui l'oracolo trova un controesempio
con n entro dieci dal caso base, che il motore ha i valori per vedere ma
non ha visto (i suoi valori di prova sono pochi: non è un errore, ma va
guardato).
"""
import os
import random
import re
import subprocess
import sys
from fractions import Fraction as F

MR, SEED, COUNT, WORK = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
rnd = random.Random(SEED)


def tex(value):
    """Un razionale in LaTeX."""
    if value.denominator == 1:
        return str(value.numerator)
    sign = "-" if value < 0 else ""
    return r"%s\frac{%d}{%d}" % (sign, abs(value.numerator), value.denominator)


def bounds():
    """I limiti di una lettera: (basso, escluso, alto, escluso), None se manca."""
    low = rnd.choice([None, None, F(-3), F(-2), F(-1), F(-1), F(-1, 2), F(0), F(0), F(1)])
    high = rnd.choice([None, None, None, F(0), F(1), F(1), F(2), F(4)])
    if low is not None and high is not None and low >= high:
        high = None
    return low, rnd.random() < 0.2, high, rnd.random() < 0.2


def hypotheses(letter, limits):
    """Le ipotesi scritte di una lettera, una per limite."""
    low, low_open, high, high_open = limits
    out = []
    if low is not None:
        if rnd.random() < 0.2:
            out.append(r"%s %s %s" % (tex(low), "<" if low_open else r"\le", letter))
        else:
            out.append(r"%s %s %s" % (letter, ">" if low_open else r"\ge", tex(low)))
    if high is not None:
        out.append(r"%s %s %s" % (letter, "<" if high_open else r"\le", tex(high)))
    return out


def inside(value, limits):
    """1 se value rispetta i limiti."""
    low, low_open, high, high_open = limits
    if low is not None and (value < low or (low_open and value == low)):
        return False
    if high is not None and (value > high or (high_open and value == high)):
        return False
    return True


def grid(limits):
    """I valori dell'oracolo dentro i limiti."""
    values = {F(k, 8) for k in range(-96, 97)}
    values |= {v for v in (limits[0], limits[2]) if v is not None}
    return sorted(v for v in values if inside(v, limits))


def make():
    """Un enunciato: il testo, le lettere con i limiti, la differenza come
    funzione di (n, valori), il caso base e se è stretto."""
    strict = rnd.random() < 0.25
    kind = rnd.random()
    letters = ["x"]
    if kind < 0.45:
        # Bernoulli con i coefficienti cambiati: (A + B x)^n contro C + D n x.
        a, b = rnd.choice([1, 1, 1, 2]), rnd.choice([1, 1, -1, 2])
        c, d = rnd.choice([1, 1, 0, 2]), rnd.choice([1, 1, 2, 0])
        left = r"(%d %s %s)^{n}" % (a, "+" if b > 0 else "-", "x" if abs(b) == 1 else "%d x" % abs(b))
        right = "%d + %s" % (c, "n x" if d == 1 else "%d n x" % d) if d else str(c)
        gap = lambda n, v: (a + b * v[0]) ** n - (c + d * n * v[0])
        relation = ">" if strict else r"\ge"
    elif kind < 0.65:
        # x^n confrontata con un numero o con x.
        k = rnd.choice([1, 1, 2])
        if rnd.random() < 0.5:
            left, right, relation = "x^{n}", str(k), "<" if strict else r"\le"
            gap = lambda n, v: k - v[0] ** n
        else:
            left, right, relation = "x^{n}", "x", ">" if strict else r"\ge"
            gap = lambda n, v: v[0] ** n - v[0]
    elif kind < 0.85:
        # Il termine del secondo ordine, con un coefficiente a caso.
        q = rnd.choice([F(1, 2), F(1, 2), F(1), F(1, 4)])
        left = "(1 + x)^{n}"
        right = r"1 + n x + %s n (n - 1) x^{2}" % ("" if q == 1 else tex(q))
        relation = ">" if strict else r"\ge"
        gap = lambda n, v: (1 + v[0]) ** n - 1 - n * v[0] - q * n * (n - 1) * v[0] ** 2
    else:
        # Due lettere.
        letters = ["x", "y"]
        left, right = "(1 + x)^{n} (1 + y)^{n}", "1 + n x"
        relation = ">" if strict else r"\ge"
        gap = lambda n, v: (1 + v[0]) ** n * (1 + v[1]) ** n - 1 - n * v[0]

    limits = [bounds() for _ in letters]
    premise = [h for letter, lim in zip(letters, limits) for h in hypotheses(letter, lim)]
    base = rnd.choice([1, 1, 1, 0])
    integers = r"\forall n \in %s\ " % (r"\mathbb{N}" if base else r"\mathbb{N}_{0}")
    reals = "".join(r"\forall %s \in %s\ " % (l, rnd.choice([r"\mathbb{R}", r"\mathbb{R}", r"\mathbb{Q}"])) for l in letters)
    head = integers + reals if rnd.random() < 0.7 else reals + integers
    claim = "%s %s %s" % (left, relation, right)
    body = "(%s \\implies %s)" % (r" \land ".join(premise), claim) if premise else "(%s)" % claim
    return head + body, letters, limits, gap, base, strict


def oracle(letters, limits, gap, base, strict):
    """Il primo controesempio (n, valori) dell'oracolo, o None."""
    grids = [grid(lim) for lim in limits]
    if not all(grids):
        return None
    for n in range(base, 31):
        points = [[v] for v in grids[0]]
        if len(grids) == 2:
            # Con due lettere una griglia più rada: i multipli di 1/2.
            points = [[u, w] for u in grids[0] if u.denominator <= 2 for w in grids[1] if w.denominator <= 2]
        for values in points:
            d = gap(n, values)
            if d < 0 or (strict and d == 0):
                return n, values
    return None


def run(path, count):
    """Le righe numerate della risposta del programma su path."""
    done = subprocess.run([MR, path], capture_output=True, text=True, errors="replace", timeout=3600)
    lines = [l.split(". ", 1)[1] for l in done.stdout.splitlines() if re.match(r"\s*\d+\. ", l)]
    if len(lines) != count or done.returncode not in (0, 1):
        print("BUG: %d answers for %d items in %s (exit %d)\n%s" % (len(lines), count, path, done.returncode, done.stderr[-2000:]))
        sys.exit(1)
    for line in done.stdout.splitlines():
        if line.startswith("WARNING"):
            print("BUG: %s" % line)
    return lines


def main():
    cases = [make() for _ in range(COUNT)]
    path = os.path.join(WORK, "real_inductions_%d.tex" % SEED)
    with open(path, "w", encoding="utf-8") as out:
        out.write("\\begin{enumerate}\n")
        for case in cases:
            out.write("\\item $\\displaystyle %s$\n" % case[0])
        out.write("\\end{enumerate}\n")
    tally = {}
    for index, (text, (statement, letters, limits, gap, base, strict)) in enumerate(zip(run(path, COUNT), cases), 1):
        found = oracle(letters, limits, gap, base, strict)
        verdict = "P" if text.startswith("PROVED") else "R" if text.startswith("FALSE") else "N"
        tally[(found is None, verdict)] = tally.get((found is None, verdict), 0) + 1
        problem = None
        if verdict == "P" and found:
            problem = "BUG: proved, but the oracle finds a counterexample at n = %d, %s" % (found[0], found[1])
        elif verdict == "P" and "certificate checked" not in text:
            problem = "BUG: proved without an accepted certificate (%s)" % text[:120]
        elif verdict == "R":
            match = re.match(r"FALSE: does not hold for n = (-?\d+)((?:, [a-z] = -?\d+(?:/\d+)?)*)(?:;|$)", text)
            if not match:
                problem = "BUG: a FALSE verdict that does not give n and the letters (%s)" % text[:120]
            else:
                n = int(match.group(1))
                given = dict((k, F(v)) for k, v in re.findall(r"([a-z]) = (-?\d+(?:/\d+)?)", match.group(2)))
                values = [given.get(l) for l in letters]
                if None in values or not all(inside(v, lim) for v, lim in zip(values, limits)) or n < base:
                    problem = "BUG: the counterexample n = %d, %s does not satisfy the hypotheses" % (n, given)
                else:
                    d = gap(n, values)
                    if not (d < 0 or (strict and d == 0)):
                        problem = "BUG: declared false at n = %d, %s, where the statement holds" % (n, given)
        elif found and found[0] <= base + 10:
            problem = "NOTE: not refuted, but the oracle finds n = %d, %s (%s)" % (found[0], found[1], text[:100])
        if problem:
            print("%s\n   %d: %s" % (problem, index, statement))
    print("real inductions seed %d:" % SEED,
          ", ".join("%s/%s=%d" % ("holds" if t else "fails", v, k) for (t, v), k in sorted(tally.items())))


main()
