"""Fuzzing differenziale delle identità tra prodotti di numeri di Fibonacci
(Cassini, Catalan, Vajda, d'Ocagne): il passo induttivo di 13b di main.c
che ricava dall'ipotesi un atomo che non è una somma, come (-1)^n.

Uso:
    python3 -I fuzz_fibonacci_products.py <mathresearcher> <seme> <quanti> <cartella di lavoro>

Genera enunciati come

    \\forall n \\in \\mathbb{N}\\ (F_{n+2} F_{n+3} - F_{n} F_{n+5} = 2 (-1)^{n})

dalle famiglie note (Vajda F_{n+i} F_{n+j} - F_{n} F_{n+i+j} = (-1)^n F_i F_j,
Catalan F_n^2 - F_{n-r} F_{n+r} = (-1)^{n-r} F_r^2, d'Ocagne con m = n + k,
Cassini con n spostato), a volte con i due membri moltiplicati per un numero
o scambiati, su \\mathbb{N} o \\mathbb{N}_0. Metà vengono alterate di poco:
la costante più o meno uno, il segno di (-1)^n, n - n0 aggiunto, il secondo
membro moltiplicato per n, un indice spostato.

L'oracolo non usa nulla del motore: calcola F_n con gli interi di Python,
F_0 = 0 e F_1 = 1, e i due membri per n dal caso base a 60.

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

MR, SEED, COUNT, WORK = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
rnd = random.Random(SEED)

FIB = [0, 1]
for _ in range(200):
    FIB.append(FIB[-1] + FIB[-2])


def index(shift):
    """L'indice n + shift in LaTeX."""
    return "n" if shift == 0 else "n+%d" % shift if shift > 0 else "n-%d" % -shift


def term(shift, power=1):
    """F_{n + shift}, eventualmente al quadrato."""
    return "F_{%s}%s" % (index(shift), "^{2}" if power == 2 else "")


def sign_text(parity):
    """(-1)^{n + parity} in LaTeX, con parity 0 o 1."""
    return "(-1)^{n}" if parity == 0 else "(-1)^{n+1}"


def make():
    """Un enunciato vero: il testo dei due membri, il valore dei due membri
    come funzioni di n, il minimo n in cui hanno senso."""
    kind = rnd.random()
    if kind < 0.35:
        i, j = rnd.randint(1, 5), rnd.randint(1, 5)
        left = "%s %s - %s %s" % (term(i), term(j), term(0), term(i + j))
        value = lambda n: FIB[n + i] * FIB[n + j] - FIB[n] * FIB[n + i + j]
        constant, parity, low = FIB[i] * FIB[j], 0, 0
    elif kind < 0.6:
        r = rnd.randint(1, 4)
        left = "%s - %s %s" % (term(0, 2), term(-r), term(r))
        value = lambda n: FIB[n] ** 2 - FIB[n - r] * FIB[n + r]
        constant, parity, low = FIB[r] ** 2, r % 2, r
    elif kind < 0.8:
        k = rnd.randint(2, 6)
        left = "%s %s - %s %s" % (term(k), term(1), term(k + 1), term(0))
        value = lambda n: FIB[n + k] * FIB[n + 1] - FIB[n + k + 1] * FIB[n]
        constant, parity, low = FIB[k], 0, 0
    else:
        s = rnd.randint(0, 3)
        left = "%s %s - %s" % (term(s), term(s + 2), term(s + 1, 2))
        value = lambda n: FIB[n + s] * FIB[n + s + 2] - FIB[n + s + 1] ** 2
        constant, parity, low = 1, (s + 1) % 2, 0
    right = lambda n: constant * (-1) ** (n + parity)
    right_text = (("%d " % constant) if constant != 1 else "") + sign_text(parity)
    return left, value, right_text, right, low


def alter(right_text, right, base):
    """Una variante sbagliata di poco del secondo membro."""
    choice = rnd.random()
    if choice < 0.25:
        delta = rnd.choice([1, -1])
        return "%s %s 1" % (right_text, "+" if delta > 0 else "-"), lambda n: right(n) + delta
    if choice < 0.45:
        flipped = right_text.replace("(-1)^{n+1}", "#").replace("(-1)^{n}", "(-1)^{n+1}").replace("#", "(-1)^{n}")
        return flipped, lambda n: -right(n)
    if choice < 0.7:
        return "%s + n - %d" % (right_text, base), lambda n: right(n) + n - base
    if choice < 0.85:
        return "n (%s)" % right_text, lambda n: n * right(n)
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
        left, right_text = "%d (%s)" % (scale, left), "%d (%s)" % (scale, right_text)
        value, right = (lambda v: lambda n: scale * v(n))(value), (lambda r: lambda n: scale * r(n))(right)
    if rnd.random() < 0.2:
        left, right_text, value, right = right_text, left, right, value
    sets = r"\mathbb{N}" if natural else r"\mathbb{N}_{0}"
    claim = "%s = %s" % (left, right_text)
    guard = "n \\ge %d \\implies " % base if base > (1 if natural else 0) else ""
    text = r"\forall n \in %s\ (%s%s)" % (sets, guard, claim)
    gap = lambda n: value(n) - right(n)
    return text, all(gap(n) == 0 for n in range(base, 61)), base, gap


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
    path = os.path.join(WORK, "fibonacci_products_%d.tex" % SEED)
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
    print("fibonacci products seed %d:" % SEED, ", ".join("%s/%s=%d" % ("true" if t else "false", v, k) for (t, v), k in sorted(tally.items())))


main()
