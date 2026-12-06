"""Fuzzing differenziale del massimo comun divisore e del minimo comune
multiplo: il calcolo del motore (algoritmo di Euclide esteso, eval_call() di
main.c) e il controllo del verificatore (voce bezout, 8h di checker.c).

Uso:
    python3 -I fuzz_gcd.py <mathresearcher> <checker> <seme> <quanti> <cartella di lavoro>

Prima parte, il motore. Genera enunciati

    \\gcd(A, B) = C        \\operatorname{lcm}(A, B) = C
    \\gcd(\\gcd(A, B), D) = C     \\gcd(A, B) \\cdot \\operatorname{lcm}(A, B) = C
    \\gcd(A, B) < \\operatorname{lcm}(A, B)   (o \\le, >, \\ge)
    \\sum_{k=1}^{m} \\gcd(k, A) = C

con A, B, D interi scritti come numeri, potenze di 2 o fattoriali, anche
negativi o zero, m da 1 a 8, e C il valore giusto oppure uno sbagliato di
poco: un divisore comune che non è il massimo, un multiplo comune che non è
il minimo, il valore con il segno cambiato, il valore più uno.

L'oracolo è math.gcd di Python, con il minimo comune multiplo |a b| / gcd
(0 se a o b è zero): non usa nulla del motore.

Seconda parte, il verificatore da solo. Scrive certificati di induzione
senza n, con l'enunciato (= (gcd a b) c) o (= (lcm a b) c) e la voce
bezout a b u v, con u e v giusti (calcolati qui con un Euclide esteso
ricorsivo, scritto in modo diverso da quello del motore) oppure alterati, e c
giusto oppure no. L'oracolo dice che cosa il verificatore deve rispondere:
la voce è valida se g = |u a + v b| divide a e b (allora g è il massimo comun
divisore, e un'alterazione che lo lascia valido è ancora giusta); con una
voce non valida il certificato va respinto; con una voce valida va accettato
se e solo se c è il valore giusto.

BUG: un enunciato falso dimostrato, uno vero dichiarato falso, la riga
WARNING del programma, un certificato falso accettato, uno giusto respinto.
NOTE: un enunciato non deciso, o dimostrato senza un certificato
verificato, tranne le somme: il \\gcd con l'indice di una somma non ha un
numero solo da scrivere nella voce bezout, e il certificato manca.
"""
import math
import os
import random
import re
import subprocess
import sys

MR, CHECKER, SEED, COUNT, WORK = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5]
rnd = random.Random(SEED)


def lcm(a, b):
    return 0 if a == 0 or b == 0 else abs(a * b) // math.gcd(a, b)


def number():
    """Un intero e la sua scrittura: un numero, una potenza di 2 o un fattoriale."""
    kind = rnd.random()
    if kind < 0.15:
        k = rnd.randint(0, 12)
        return 2 ** k, "2^{%d}" % k
    if kind < 0.25:
        k = rnd.randint(0, 9)
        return math.factorial(k), "%d!" % k
    if kind < 0.35:
        return 0, "0"
    # Un prodotto di piccoli primi, così i divisori comuni sono frequenti.
    value = 1
    for _ in range(rnd.randint(0, 5)):
        value *= rnd.choice([2, 2, 3, 3, 5, 7, 11, 13])
    if rnd.random() < 0.3:
        value = -value
    return value, str(value)


def wrong(value, a, b, divisor):
    """Un valore sbagliato di poco per gcd (divisor vero) o lcm (divisor falso)."""
    g = math.gcd(a, b)
    choices = [value + 1, -value if value else 1]
    if divisor and g > 1:
        smaller = [d for d in range(1, g) if g % d == 0]
        choices.append(rnd.choice(smaller))
        choices.append(2 * g)
    if not divisor and value:
        choices.append(2 * value)
        choices.append(g)
    return rnd.choice([c for c in choices if c != value])


def make():
    """Un enunciato, il suo valore di verità secondo l'oracolo."""
    (a, ta), (b, tb) = number(), number()
    kind = rnd.random()
    if kind < 0.35:
        value = math.gcd(a, b)
        claim = value if rnd.random() < 0.5 else wrong(value, a, b, True)
        return r"\gcd(%s, %s) = %d" % (ta, tb, claim), claim == value
    if kind < 0.65:
        value = lcm(a, b)
        claim = value if rnd.random() < 0.5 else wrong(value, a, b, False)
        return r"\operatorname{lcm}(%s, %s) = %d" % (ta, tb, claim), claim == value
    if kind < 0.8:
        d, td = number()
        value = math.gcd(math.gcd(a, b), d)
        claim = value if rnd.random() < 0.5 else value + rnd.choice([-1, 1])
        return r"\gcd(\gcd(%s, %s), %s) = %d" % (ta, tb, td, claim), claim == value
    if kind < 0.88:
        value = math.gcd(a, b) * lcm(a, b)
        claim = abs(a * b) if rnd.random() < 0.6 else a * b + rnd.choice([-1, 1])
        return r"\gcd(%s, %s) \cdot \operatorname{lcm}(%s, %s) = %d" % (ta, tb, ta, tb, claim), claim == value
    if kind < 0.94:
        # L'indice della somma dentro il \gcd: un valore diverso a ogni termine.
        m = rnd.randint(1, 8)
        value = sum(math.gcd(k, a) for k in range(1, m + 1))
        claim = value if rnd.random() < 0.5 else value + rnd.choice([-1, 1])
        return r"\sum_{k=1}^{%d} \gcd(k, %s) = %d" % (m, ta, claim), claim == value
    relation, holds = rnd.choice([("<", lambda x, y: x < y), (r"\le", lambda x, y: x <= y),
                                  (">", lambda x, y: x > y), (r"\ge", lambda x, y: x >= y)])
    return r"\gcd(%s, %s) %s \operatorname{lcm}(%s, %s)" % (ta, tb, relation, ta, tb), holds(math.gcd(a, b), lcm(a, b))


def run(command, path, count):
    """Le righe numerate della risposta del programma su path."""
    done = subprocess.run(command + [path], capture_output=True, text=True, errors="replace", timeout=3600)
    lines = [l.split(". ", 1)[1] for l in done.stdout.splitlines() if re.match(r"\s*\d+\. ", l)]
    if len(lines) != count or done.returncode not in (0, 1):
        print("BUG: %d answers for %d items in %s (exit %d)\n%s" % (len(lines), count, path, done.returncode, done.stderr[-2000:]))
        sys.exit(1)
    for line in done.stdout.splitlines():
        if line.startswith("WARNING"):
            print("BUG: %s" % line)
    return lines


def engine():
    cases = [make() for _ in range(COUNT)]
    path = os.path.join(WORK, "gcd_%d.tex" % SEED)
    with open(path, "w", encoding="utf-8") as out:
        out.write("\\begin{enumerate}\n")
        for statement, _ in cases:
            out.write("\\item $\\displaystyle %s$\n" % statement)
        out.write("\\end{enumerate}\n")
    tally = {}
    for index, (text, (statement, truth)) in enumerate(zip(run([MR], path, COUNT), cases), 1):
        verdict = "P" if text.startswith("PROVED") else "R" if text.startswith("FALSE") else "N"
        tally[(truth, verdict)] = tally.get((truth, verdict), 0) + 1
        problem = None
        if verdict == "P" and not truth:
            problem = "BUG: proved, but it is false"
        elif verdict == "R" and truth:
            problem = "BUG: declared false, but it is true"
        elif verdict == "N" or (verdict == "P" and "certificate checked" not in text and not statement.startswith(r"\sum")):
            problem = "NOTE: not decided with an accepted certificate (%s)" % text[:100]
        if problem:
            print("%s\n   %d: %s" % (problem, index, statement))
    print("gcd engine seed %d:" % SEED, ", ".join("%s/%s=%d" % ("true" if t else "false", v, n) for (t, v), n in sorted(tally.items())))


def euclid(a, b):
    """L'algoritmo di Euclide esteso, ricorsivo: (g, u, v) con u a + v b = g >= 0."""
    if b == 0:
        return (abs(a), 1 if a >= 0 else -1, 0)
    g, u, v = euclid(b, a % b)
    return g, v, u - (a // b) * v


def checker():
    certificates, expected = [], []
    for _ in range(COUNT):
        a, b = number()[0], number()[0]
        g, u, v = euclid(a, b)
        word = rnd.choice(["gcd", "lcm"])
        value = g if word == "gcd" else lcm(a, b)
        claim = value if rnd.random() < 0.6 else value + rnd.choice([-1, 1, value or 1])
        if rnd.random() < 0.4:
            # Un'alterazione dei coefficienti: a volte li lascia validi (u + b/g, v - a/g).
            u, v = rnd.choice([(u + 1, v), (u, v - 1), (v, u), (-u, v), (u + (b // g if g else 1), v - (a // g if g else 1))])
        combination = abs(u * a + v * b)
        valid = (a == 0 and b == 0) if combination == 0 else a % combination == 0 and b % combination == 0
        certificates.append("certificate induction\nvariable n\nbase 1\nstatement (= (%s %d %d) %d)\nfactor 0\nbezout %d %d %d %d\nend\n"
                            % (word, a, b, claim, a, b, u, v))
        expected.append("ACCEPTED" if valid and claim == value else "REJECTED")
    path = os.path.join(WORK, "gcd_%d.cert" % SEED)
    with open(path, "w", encoding="utf-8") as out:
        out.write("\n".join(certificates))
    tally = {}
    for index, (answer, wanted, text) in enumerate(zip(run([CHECKER], path, COUNT), expected, certificates), 1):
        got = answer.split(":")[0]
        tally[(wanted, got)] = tally.get((wanted, got), 0) + 1
        if got == "ACCEPTED" and wanted != "ACCEPTED":
            print("BUG: the checker accepted a false certificate\n   %d:\n%s" % (index, text))
        elif got != wanted:
            print("BUG: the checker answered %s, expected %s\n   %d:\n%s" % (answer, wanted, index, text))
    print("gcd checker seed %d:" % SEED, ", ".join("%s->%s=%d" % (w, g, n) for (w, g), n in sorted(tally.items())))


engine()
checker()
