"""Fuzzing differenziale delle identità tra coefficienti binomiali in cui n
sta sia nell'estremo superiore della somma sia nel termine: la regola 11r di
main.c, il telescopaggio creativo, e la voce telescope del certificato (15d
di checker.c).

Uso:
    python3 -I fuzz_binomial_sums.py <mathresearcher> <seme> <quanti> <cartella di lavoro>

Genera enunciati come

    \\forall n \\in \\mathbb{N}\\ (\\sum_{k=0}^{n} k \\binom{n}{k} 3^{k} = 3 n 4^{n-1})

da famiglie note: i momenti k^p \\binom{n}{k}, \\binom{n}{k} y^k e k \\binom{n}{k}
y^k, Vandermonde \\binom{n}{k} \\binom{n+a}{k+a}, \\binom{n}{k}^2 e k
\\binom{n}{k}^2, \\binom{n+k}{k} / 2^k, \\binom{n}{k} / (k+1), \\binom{2n}{k} fino
a 2n, \\binom{2n}{2k}, (-1)^k k \\binom{n}{k}. A volte i due membri sono
moltiplicati per un numero o scambiati, su \\mathbb{N} o \\mathbb{N}_0. Metà
vengono alterate di poco: il secondo membro più o meno uno, raddoppiato, più
n - b o più (n - b)(n - b - 1), con b il caso base, che valgono nei primi
valori e falliscono dopo.

L'oracolo non usa nulla del motore: calcola le somme termine per termine con
gli interi e le frazioni di Python, e il secondo membro con la sua formula,
per n dal caso base a 40.

BUG: un enunciato falso dimostrato; un FALSO il cui n non è un
controesempio; un vero dichiarato falso; la riga WARNING.
NOTE: un enunciato vero non dimostrato, o dimostrato senza il certificato
accettato.
"""
import os
import random
import re
import subprocess
import sys
from fractions import Fraction
from math import comb

MR, SEED, COUNT, WORK = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
rnd = random.Random(SEED)
TOP = 40


def power(base, exponent):
    """base^exponent esatto, anche con l'esponente negativo."""
    return Fraction(base) ** exponent


def scaled(c, text):
    """c per il testo text, con c intero: senza il fattore se vale 1."""
    return text if c == 1 else "%d %s" % (c, text) if c > 0 else "-%s" % text if c == -1 else "(%d) %s" % (c, text)


def make():
    """Un'identità vera: il testo dei due membri, il loro valore come
    funzioni di n, e il minimo n da cui vale."""
    kind = rnd.randrange(11)
    if kind == 0:
        # I momenti: sum k^p binom(n, k) = 2^{n-p} per un polinomio in n.
        p = rnd.randint(0, 3)
        closed = [lambda n: power(2, n), lambda n: n * power(2, n - 1), lambda n: n * (n + 1) * power(2, n - 2),
                  lambda n: n * n * (n + 3) * power(2, n - 3)][p]
        texts = ["2^{n}", "n 2^{n-1}", "n (n+1) 2^{n-2}", "n^{2} (n+3) 2^{n-3}"]
        weight = ["", "k ", "k^{2} ", "k^{3} "][p]
        body = rnd.choice(["%s\\binom{n}{k}" % weight, "\\binom{n}{k} %s" % weight.strip()]) if p else "\\binom{n}{k}"
        return "\\sum_{k=0}^{n} %s" % body.strip(), lambda n: sum(k ** p * comb(n, k) for k in range(n + 1)), texts[p], closed, 0
    if kind == 1:
        # Il teorema del binomio: sum binom(n, k) y^k = (1 + y)^n.
        y = rnd.choice([2, 3, 5, -2, -3])
        return ("\\sum_{k=0}^{n} \\binom{n}{k} %s^{k}" % ("(%d)" % y if y < 0 else y),
                lambda n: sum(comb(n, k) * Fraction(y) ** k for k in range(n + 1)),
                "%s^{n}" % ("(%d)" % (1 + y) if 1 + y < 0 else 1 + y), lambda n: power(1 + y, n), 0)
    if kind == 2:
        # La sua derivata: sum k binom(n, k) y^k = n y (1 + y)^{n-1}.
        y = rnd.choice([2, 3, 4])
        return ("\\sum_{k=0}^{n} k \\binom{n}{k} %d^{k}" % y, lambda n: sum(k * comb(n, k) * y ** k for k in range(n + 1)),
                "%d n %d^{n-1}" % (y, 1 + y), lambda n: y * n * power(1 + y, n - 1), 0)
    if kind == 3:
        # Vandermonde: sum binom(n, k) binom(n + a, k + a) = binom(2n + a, n).
        a = rnd.randint(0, 3)
        upper = "n+%d" % a if a else "n"
        lower = "k+%d" % a if a else "k"
        return ("\\sum_{k=0}^{n} \\binom{n}{k} \\binom{%s}{%s}" % (upper, lower),
                lambda n: sum(comb(n, k) * comb(n + a, k + a) for k in range(n + 1)),
                "\\binom{2n%s}{n}" % ("+%d" % a if a else ""), lambda n: comb(2 * n + a, n), 0)
    if kind == 4:
        return ("\\sum_{k=0}^{n} \\binom{n}{k}^{2}", lambda n: sum(comb(n, k) ** 2 for k in range(n + 1)),
                "\\binom{2n}{n}", lambda n: comb(2 * n, n), 0)
    if kind == 5:
        return ("\\sum_{k=0}^{n} k \\binom{n}{k}^{2}", lambda n: sum(k * comb(n, k) ** 2 for k in range(n + 1)),
                "n \\binom{2n-1}{n-1}", lambda n: n * comb(2 * n - 1, n - 1), 1)
    if kind == 6:
        return ("\\sum_{k=0}^{n} \\frac{1}{2^{k}} \\binom{n+k}{k}",
                lambda n: sum(Fraction(comb(n + k, k), 2 ** k) for k in range(n + 1)), "2^{n}", lambda n: power(2, n), 0)
    if kind == 7:
        return ("\\sum_{k=0}^{n} \\frac{1}{k+1} \\binom{n}{k}", lambda n: sum(Fraction(comb(n, k), k + 1) for k in range(n + 1)),
                "\\frac{2^{n+1} - 1}{n+1}", lambda n: Fraction(2 ** (n + 1) - 1, n + 1), 0)
    if kind == 8:
        return ("\\sum_{k=0}^{2n} \\binom{2n}{k}", lambda n: sum(comb(2 * n, k) for k in range(2 * n + 1)), "4^{n}",
                lambda n: power(4, n), 0)
    if kind == 9:
        return ("\\sum_{k=0}^{n} \\binom{2n}{2k}", lambda n: sum(comb(2 * n, 2 * k) for k in range(n + 1)), "2^{2n-1}",
                lambda n: power(2, 2 * n - 1), 1)
    return ("\\sum_{k=0}^{n} (-1)^{k} k \\binom{n}{k}", lambda n: sum((-1) ** k * k * comb(n, k) for k in range(n + 1)), "0",
            lambda n: 0, 2)


def alter(right_text, right, base):
    """Una variante sbagliata di poco del secondo membro."""
    choice = rnd.random()
    if choice < 0.25:
        delta = rnd.choice([1, -1])
        return "%s %s 1" % (right_text, "+" if delta > 0 else "-"), lambda n: right(n) + delta
    if choice < 0.45:
        return "2 \\left(%s\\right)" % right_text, lambda n: 2 * right(n)
    if choice < 0.7:
        return "%s + n - %d" % (right_text, base), lambda n: right(n) + n - base
    return "%s + (n - %d) (n - %d)" % (right_text, base, base + 1), lambda n: right(n) + (n - base) * (n - base - 1)


def statement():
    """Il testo, la verità secondo l'oracolo, il caso base e la differenza."""
    left, value, right_text, right, low = make()
    natural = rnd.random() < 0.8
    base = max(low, 1 if natural else 0)
    if rnd.random() < 0.5:
        right_text, right = alter(right_text, right, base)
    scale = rnd.choice([1, 1, 1, 2, -3])
    if scale != 1:
        left, right_text = scaled(scale, left), scaled(scale, "\\left(%s\\right)" % right_text)
        value, right = (lambda v: lambda n: scale * v(n))(value), (lambda r: lambda n: scale * r(n))(right)
    if rnd.random() < 0.2:
        left, right_text, value, right = right_text, left, right, value
    sets = r"\mathbb{N}" if natural else r"\mathbb{N}_{0}"
    guard = "n \\ge %d \\implies " % base if base > (1 if natural else 0) else ""
    text = r"\forall n \in %s\ (%s%s = %s)" % (sets, guard, left, right_text)
    gap = lambda n: value(n) - right(n)
    return text, all(gap(n) == 0 for n in range(base, TOP + 1)), base, gap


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
    cases = [statement() for _ in range(COUNT)]
    path = os.path.join(WORK, "binomial_sums_%d.tex" % SEED)
    with open(path, "w", encoding="utf-8") as out:
        out.write("\\begin{enumerate}\n")
        for case in cases:
            out.write("\\item $\\displaystyle %s$\n" % case[0])
        out.write("\\end{enumerate}\n")
    tally = {}
    for number, (answer, (text, truth, base, gap)) in enumerate(zip(run(path, COUNT), cases), 1):
        verdict = "P" if answer.startswith("PROVED") else "R" if answer.startswith("FALSE") else "N"
        tally[(truth, verdict)] = tally.get((truth, verdict), 0) + 1
        problem = None
        if verdict == "P" and not truth:
            problem = "BUG: proved, but it is false"
        elif verdict == "R":
            match = re.search(r"n = (-?\d+)", answer)
            n = int(match.group(1)) if match else None
            if truth:
                problem = "BUG: declared false, but it is true (%s)" % answer[:100]
            elif n is None or n < base or gap(n) == 0:
                problem = "BUG: declared false at a value that is not a counterexample (%s)" % answer[:100]
        elif truth and (verdict == "N" or "certificate checked" not in answer):
            problem = "NOTE: true, but not proved with an accepted certificate (%s)" % answer[:100]
        if problem:
            print("%s\n   %d: %s" % (problem, number, text))
    print("binomial sums seed %d:" % SEED, ", ".join("%s/%s=%d" % ("true" if t else "false", v, k) for (t, v), k in sorted(tally.items())))


main()
