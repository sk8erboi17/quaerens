"""Fuzzing differenziale dei divisori e delle fattorizzazioni in Q[x].

Uso: python3 -I fuzz_rational_polynomials.py <eseguibile> <seme> <quanti> <cartella di lavoro> [<checker>]

Genera enunciati a caso nella notazione della sezione 5.16 di
INSTRUCTION.md per \\mathbb{Q}[x] (capitolo 73 di main.c): l'irriducibilità
di un polinomio, l'esistenza di una fattorizzazione con fattori di gradi
dati, l'assenza di divisori di un grado, il massimo comun divisore
attraverso i divisori comuni. Li confronta con un oracolo scritto qui, che
non chiama mai il programma.

L'oracolo conosce i polinomi per costruzione: ognuno è una costante
razionale per un prodotto di fattori presi da un elenco di polinomi
irriducibili in \\mathbb{Q}[x] per un teorema noto (grado 1; grado 2 o 3
senza radici razionali; il criterio di Eisenstein; i polinomi ciclotomici;
x^4 - 10 x^2 + 1, il polinomio minimo di \\sqrt{2} + \\sqrt{3}), primitivi e
diversi tra loro. Per l'unicità della fattorizzazione i divisori monici
sono i sottoprodotti, e l'oracolo decide ogni enunciato sui multinsiemi di
fattori: non fattorizza, non divide polinomi, non conosce limiti di
Mignotte. Le moltiplicazioni servono solo a scrivere il polinomio.

BUG: un verdetto che contraddice l'oracolo, o una risposta mancante.
SUSPECT: un verdetto senza il certificato controllato, o un certificato che
il verificatore, rileggendo il file, non accetta.
NOTE: un enunciato non deciso.
"""
import itertools
import os
import random
import re
import subprocess
import sys
from fractions import Fraction

MR, SEED, COUNT, WORK = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
CHECKER = sys.argv[5] if len(sys.argv) > 5 else None
rnd = random.Random(SEED)

# I fattori irriducibili, coefficienti dal termine noto in su.
IRREDUCIBLE = [
    [0, 1], [-1, 1], [1, 1], [-2, 1], [3, 1], [-1, 2], [1, 2], [-2, 3],
    [1, 0, 1], [-2, 0, 1], [1, 1, 1], [1, -1, 1], [3, 0, 1], [-3, 0, 1], [-3, 0, 2],
    [-2, 0, 0, 1], [1, 1, 0, 1], [1, -3, 0, 1],
    [-2, 0, 0, 0, 1], [1, 0, 0, 0, 1], [1, 1, 1, 1, 1], [1, 0, -10, 0, 1], [2, 2, 0, 0, 1],
    [-2, 0, 0, 0, 0, 1], [1, 0, 0, 1, 0, 0, 1],
]


def mul(a, b):
    r = [0] * (len(a) + len(b) - 1)
    for i, x in enumerate(a):
        for j, y in enumerate(b):
            r[i + j] += x * y
    return r


def product(factors):
    p = [1]
    for f in factors:
        p = mul(p, IRREDUCIBLE[f])
    return p


def degree(factors):
    return sum(len(IRREDUCIBLE[f]) - 1 for f in factors)


def tex(coefficients, scale=Fraction(1)):
    out = []
    for i in range(len(coefficients) - 1, -1, -1):
        c = Fraction(coefficients[i]) * scale
        if c == 0:
            continue
        sign = "-" if c < 0 else "+"
        a = abs(c)
        number = "" if a == 1 and i > 0 else (str(a.numerator) if a.denominator == 1 else "\\frac{%d}{%d}" % (a.numerator, a.denominator))
        power = "" if i == 0 else "x" if i == 1 else "x^{%d}" % i
        out.append((sign, number + power))
    if not out:
        return "0"
    text = ("-" if out[0][0] == "-" else "") + out[0][1]
    for sign, term in out[1:]:
        text += " %s %s" % (sign, term)
    return text


def submultisets(factors):
    """Tutti i sottomultinsiemi di factors (come tuple ordinate), senza
    ripetizioni: i divisori monici."""
    counts = {}
    for f in factors:
        counts[f] = counts.get(f, 0) + 1
    keys = sorted(counts)
    for exps in itertools.product(*[range(counts[k] + 1) for k in keys]):
        yield tuple(k for k, e in zip(keys, exps) for _ in range(e))


def random_factors(low, high):
    n = rnd.randint(low, high)
    fs = []
    while len(fs) < n:
        f = rnd.randrange(len(IRREDUCIBLE))
        if degree(fs + [f]) <= 10:
            fs.append(f)
        else:
            break
    return fs or [rnd.randrange(len(IRREDUCIBLE))]


def scale():
    return rnd.choice([Fraction(1), Fraction(1), Fraction(2), Fraction(1, 3), Fraction(-5, 2)])


def one_case():
    kind = rnd.choice(["irreducible", "split", "nodegree", "gcd"])
    fs = random_factors(1, 3)
    head = "f = %s \\in \\mathbb{Q}[x]" % tex(product(fs), scale())
    if kind == "irreducible":
        text = head + " \\implies (\\deg f \\ge 1 \\land \\forall g, h \\in \\mathbb{Q}[x]\\ (f = g h \\implies \\deg g = 0 \\lor \\deg h = 0))"
        truth = len(fs) == 1
    elif kind == "split":
        a = rnd.randint(1, max(1, degree(fs) - 1))
        b = degree(fs) - a if rnd.random() < 0.8 else rnd.randint(1, 4)
        text = head + " \\implies \\exists g, h \\in \\mathbb{Q}[x]\\ (f = g h \\land \\deg g = %d \\land \\deg h = %d)" % (a, b)
        truth = a + b == degree(fs) and any(degree(list(s)) == a for s in submultisets(fs))
    elif kind == "nodegree":
        k = rnd.randint(1, max(1, degree(fs) - 1))
        text = head + " \\implies \\forall d \\in \\mathbb{Q}[x]\\ (d \\mid f \\implies \\deg d \\neq %d)" % k
        truth = not any(degree(list(s)) == k for s in submultisets(fs))
    else:
        gs = random_factors(1, 3)
        common = list(fs)
        meet = []
        for g in gs:
            if g in common:
                common.remove(g)
                meet.append(g)
        if rnd.random() < 0.5:
            meet = meet + [rnd.randrange(len(IRREDUCIBLE))] if rnd.random() < 0.5 or not meet else meet[1:]
        q = product(meet) if meet else [1]
        text = "(%s \\land g = %s \\in \\mathbb{Q}[x]) \\implies \\forall d \\in \\mathbb{Q}[x]\\ (d \\mid f \\implies (d \\mid g \\iff d \\mid %s))" % (
            head, tex(product(gs), scale()), tex(q))
        divisors_f = list(submultisets(fs))
        def divides(small, big):
            rest = list(big)
            for x in small:
                if x not in rest:
                    return False
                rest.remove(x)
            return True
        truth = all(divides(d, gs) == divides(d, meet) for d in divisors_f)
    return text, truth


def main():
    cases = [one_case() for _ in range(COUNT)]
    path = os.path.join(WORK, "fuzz_rational_polynomials_%d.tex" % SEED)
    with open(path, "w", encoding="utf-8") as out:
        out.write("\\begin{enumerate}\n")
        for text, _ in cases:
            out.write("\\item $\\displaystyle %s$\n" % text)
        out.write("\\end{enumerate}\n")
    certificates = os.path.join(WORK, "fuzz_rational_polynomials_%d.cert" % SEED)
    run = subprocess.run([MR, "--certificates", certificates, path], capture_output=True, text=True, timeout=3600)
    lines = [l for l in run.stdout.splitlines() if re.match(r"\s*\d+\. ", l)]
    if len(lines) != len(cases) or run.returncode not in (0, 1):
        print("BUG: the program answered %d of %d statements (exit %d)\n%s" % (len(lines), len(cases), run.returncode, run.stderr[-2000:]))
        return
    tally = {}
    for number, ((text, truth), line) in enumerate(zip(cases, lines), 1):
        answer = line.split(". ", 1)[1]
        verdict = "P" if answer.startswith("PROVED") else "R" if answer.startswith("FALSE") else "N" if answer.startswith("NOT PROVED") else "U"
        tally[(truth, verdict)] = tally.get((truth, verdict), 0) + 1
        if (verdict == "P" and not truth) or (verdict == "R" and truth):
            print("BUG %d: %s, but the oracle says %s\n      %s" % (number, answer[:100], truth, text))
        elif verdict in ("P", "R") and "certificate checked" not in answer:
            print("SUSPECT %d: a verdict without a checked certificate: %s\n      %s" % (number, answer[:100], text))
        elif verdict in ("N", "U"):
            print("NOTE %d: %s\n      %s" % (number, answer[:160], text))
    print("seed %d:" % SEED, ", ".join("%s %s=%d" % (k[0], k[1], v) for k, v in sorted(tally.items())))
    if CHECKER and os.path.exists(certificates):
        run = subprocess.run([CHECKER, certificates], capture_output=True, text=True, timeout=3600)
        answers = [l for l in run.stdout.splitlines() if re.match(r"\s*\d+\. ", l)]
        rejected = [l for l in answers if "ACCEPTED" not in l]
        for line in rejected:
            print("SUSPECT: the checker, reading the file again, does not accept: %s" % line[:160])
        print("seed %d: %d certificates read again by the checker, %d not accepted" % (SEED, len(answers), len(rejected)))


main()
