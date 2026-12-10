r"""Fuzzing differenziale della convenzione dell'intervallo vuoto (11a e 11a-1
di main.c, 8a di checker.c) e dei domini delle funzioni con un nome.

Uso: python3 -I fuzz_empty_ranges.py <mathresearcher> <seme> <quanti> <cartella di lavoro>

Genera enunciati di quattro famiglie:

  - chiuso: \sum_{k=a}^{b} T(k) = v, o \prod, con a e b interi a caso, spesso
    b < a - 1, T un polinomio o un quoziente semplice in k, e v il valore
    giusto (con la convenzione: 0 o 1 se b < a) o sbagliato (il valore di
    Karr, -\sum_{k=b+1}^{a-1} T(k), o il giusto più uno);
  - induzione: \forall n \in \mathbb{N} (o \mathbb{N}_{0}) (\sum_{k=a}^{n} T(k)
    \ge 0) con T >= 0, oppure = F(n) con F la forma chiusa che vale dal
    primo n con un termine (falsa dove la somma è vuota e F no);
  - nome: H_{m} = v, m! = v, H_{m} \ge 0 con m fuori dal dominio (H e il
    fattoriale con m < 0; H_{0} = 0, la somma vuota esatta): nessuno deve
    essere dimostrato;
  - nome nel dominio: H_{m} e m! con il loro valore giusto o sbagliato.

L'oracolo non usa il programma: calcola le somme e i prodotti con le
frazioni esatte e la convenzione, e decide gli enunciati per n su una
finestra (0..60) e, per le somme di polinomi, con la forma chiusa esatta
(una somma di potenze di k è un polinomio in n: lo si interpola e lo si
confronta). Una sorpresa dell'oracolo che non sa decidere è SUSPECT.

BUG: un enunciato falso dimostrato, uno vero dichiarato falso, una funzione
fuori dal dominio dimostrata, un passo scartato dal controllo indipendente
(WARNING). In fondo i conteggi: veri dimostrati, falsi dichiarati falsi, non
decisi.
"""
import os
import random
import re
import subprocess
import sys
from fractions import Fraction

MR, SEED, COUNT, WORK = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
rnd = random.Random(SEED)
os.makedirs(WORK, exist_ok=True)


def frac_tex(q):
    q = Fraction(q)
    if q.denominator == 1:
        return str(q.numerator)
    sign = "-" if q < 0 else ""
    return "%s\\frac{%d}{%d}" % (sign, abs(q.numerator), q.denominator)


def term():
    """Un termine T(k): (testo, funzione, nonnegativo per k >= 1, polinomio)."""
    kind = rnd.choice(["one", "k", "square", "linear", "inverse"])
    if kind == "one":
        return "1", lambda k: Fraction(1), True, True
    if kind == "k":
        return "k", lambda k: Fraction(k), False, True
    if kind == "square":
        return "k^{2}", lambda k: Fraction(k * k), True, True
    if kind == "linear":
        c = rnd.randint(1, 5)
        return "%dk + 1" % c, lambda k: Fraction(c * k + 1), False, True
    return "\\frac{1}{k}", lambda k: Fraction(1, k) if k else None, False, False


def range_value(f, a, b, product):
    """La somma o il prodotto da a a b, con la convenzione; None se un termine non ha valore."""
    out = Fraction(1 if product else 0)
    for k in range(a, b + 1):
        v = f(k)
        if v is None:
            return None
        out = out * v if product else out + v
    return out


def karr(f, a, b, product):
    """La convenzione di Karr per b < a - 1: -\\sum_{k=b+1}^{a-1}, o il reciproco del prodotto."""
    inner = range_value(f, b + 1, a - 1, product)
    if inner is None or (product and inner == 0):
        return None
    return 1 / inner if product else -inner


def closed():
    text, f, _, _ = term()
    product = rnd.random() < 0.4 and text != "\\frac{1}{k}"
    a = rnd.randint(-3, 8)
    b = a - rnd.randint(2, 6) if rnd.random() < 0.6 else a + rnd.randint(-1, 4)
    value = range_value(f, a, b, product)
    if value is None:
        return None
    choice = rnd.random()
    claim, truth = value, True
    if choice < 0.3 and b < a - 1:
        k = karr(f, a, b, product)
        if k is not None and k != value:
            claim, truth = k, False
    elif choice < 0.55:
        claim, truth = value + 1, False
    op = "\\prod" if product else "\\sum"
    body = text if text in ("1", "k", "k^{2}", "\\frac{1}{k}") else "(%s)" % text
    return "%s_{k=%d}^{%d} %s = %s" % (op, a, b, body, frac_tex(claim)), truth, "closed"


def induction():
    text, f, nonnegative, polynomial = term()
    if not polynomial:
        text, f, nonnegative, polynomial = "k^{2}", lambda k: Fraction(k * k), True, True
    a = rnd.randint(2, 7)
    start = rnd.choice([0, 1])
    domain = "\\mathbb{N}_{0}" if start == 0 else "\\mathbb{N}"
    body = text if text in ("1", "k", "k^{2}") else "(%s)" % text
    if nonnegative and rnd.random() < 0.5:
        return "\\forall n \\in %s\\ (\\sum_{k=%d}^{n} %s \\ge 0)" % (domain, a, body), True, "induction"
    # La forma chiusa F(n) = \sum_{k=a}^{n} T(k) per n >= a - 1 (polinomio in n):
    # la si interpola nei punti a - 1, ..., a + 3.
    points = [(m, range_value(f, a, m, False)) for m in range(a - 1, a + 4)]
    coefficients = interpolate(points)
    closed_tex = poly_tex(coefficients)
    truth = all(range_value(f, a, n, False) == evaluate(coefficients, n) for n in range(start, 60))
    return "\\forall n \\in %s\\ (\\sum_{k=%d}^{n} %s = %s)" % (domain, a, body, closed_tex), truth, "induction"


def interpolate(points):
    """I coefficienti (dal grado 0) del polinomio per i punti dati, con Lagrange."""
    n = len(points)
    out = [Fraction(0)] * n
    for i, (xi, yi) in enumerate(points):
        basis = [Fraction(1)]
        denominator = Fraction(1)
        for j, (xj, _) in enumerate(points):
            if j == i:
                continue
            basis = [Fraction(0)] + basis
            for t in range(len(basis) - 1):
                basis[t] -= xj * basis[t + 1]
            denominator *= xi - xj
        for t in range(len(basis)):
            out[t] += yi * basis[t] / denominator
    while len(out) > 1 and out[-1] == 0:
        out.pop()
    return out


def evaluate(c, x):
    out = Fraction(0)
    for v in reversed(c):
        out = out * x + v
    return out


def poly_tex(c):
    parts = []
    for k in range(len(c) - 1, -1, -1):
        v = c[k]
        if v == 0:
            continue
        size = abs(v)
        number = frac_tex(size) if size != 1 or k == 0 else ""
        letter = "" if k == 0 else "n" if k == 1 else "n^{%d}" % k
        parts.append(("-" if v < 0 else "+", number + letter))
    if not parts:
        return "0"
    text = ("-" if parts[0][0] == "-" else "") + parts[0][1]
    return text + "".join(" %s %s" % (s, b) for s, b in parts[1:])


def named_outside():
    if rnd.random() < 0.5:
        m = rnd.randint(-6, -1)
        shape = rnd.choice(["= 0", "\\ge 0", "= 1"])
        return "H_{%d} %s" % (m, shape), None, "outside"
    m = rnd.randint(-6, -1)
    return "(%d)! = 1" % m, None, "outside"


def named_inside():
    if rnd.random() < 0.5:
        m = rnd.randint(0, 8)
        value = sum(Fraction(1, k) for k in range(1, m + 1))
        good = rnd.random() < 0.5
        return "H_{%d} = %s" % (m, frac_tex(value if good else value + Fraction(1, m + 1))), good, "inside"
    m = rnd.randint(0, 9)
    value = 1
    for k in range(1, m + 1):
        value *= k
    good = rnd.random() < 0.5
    return "%d! = %d" % (m, value if good else value + 1), good, "inside"


FAMILIES = [closed, closed, induction, named_outside, named_inside]


def main():
    statements = []
    while len(statements) < COUNT:
        made = rnd.choice(FAMILIES)()
        if made:
            statements.append(made)
    path = os.path.join(WORK, "empty_ranges.tex")
    with open(path, "w") as f:
        f.write("\\begin{enumerate}\n")
        for text, _, _ in statements:
            f.write("\\item $\\displaystyle %s$\n" % text)
        f.write("\\end{enumerate}\n")
    out = subprocess.run([MR, path], capture_output=True, text=True, timeout=3600).stdout
    verdicts = {}
    for line in out.splitlines():
        m = re.match(r"\s+(\d+)\. (\S+)", line)
        if m:
            verdicts[int(m.group(1))] = line
    counts = {"true proved": 0, "false refuted": 0, "outside not proved": 0, "undecided": 0, "bug": 0}
    for i, (text, truth, family) in enumerate(statements, 1):
        line = verdicts.get(i, "")
        proved, refuted = " PROVED" in line, " FALSE" in line
        if truth is None:
            if proved:
                counts["bug"] += 1
                print("BUG a named function outside its domain proved: %s\n    %s" % (text, line))
            else:
                counts["outside not proved"] += 1
            continue
        if truth and refuted:
            counts["bug"] += 1
            print("BUG true statement declared false (%s): %s\n    %s" % (family, text, line))
        elif not truth and proved:
            counts["bug"] += 1
            print("BUG false statement proved (%s): %s\n    %s" % (family, text, line))
        elif truth and proved:
            counts["true proved"] += 1
        elif not truth and refuted:
            counts["false refuted"] += 1
        else:
            counts["undecided"] += 1
            print("NOTE undecided (%s, %s): %s\n    %s" % (family, "true" if truth else "false", text, line[:240]))
    if "WARNING" in out:
        counts["bug"] += 1
        print("BUG " + [l for l in out.splitlines() if "WARNING" in l][0])
    print("SUMMARY seed %d: " % SEED + ", ".join("%s %d" % kv for kv in counts.items()))


main()
