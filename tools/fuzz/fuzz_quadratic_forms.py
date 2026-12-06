"""Fuzzing differenziale dei confronti di secondo grado in più lettere
(18p-19, completare i quadrati, e 20h del verificatore).

Uso:
    python3 -I fuzz_quadratic_forms.py <eseguibile> <seme> <quanti> <cartella di lavoro>

Genera enunciati

    \\forall x, y, ... \\in S\\ (L rel R)

con due, tre o quattro lettere, S tra R e Q, rel tra \\ge, >, \\le, <, e L, R
polinomi di grado al più due a coefficienti interi piccoli. Metà degli
enunciati sono costruiti come una somma di quadrati più una costante, a volte
con un termine cambiato, così i veri e i falsi sono tutti e due frequenti.

L'oracolo è esatto e non usa il metodo del motore (Lagrange). Sia f la
differenza dei membri che il confronto vuole non negativa (o positiva), e M la
sua matrice simmetrica con una riga in più per il termine noto, così che
f(x) = (x, 1)^T M (x, 1).

  - f >= 0 per ogni x reale se e solo se M è semidefinita positiva: se
    f >= 0, allora (x, t)^T M (x, t) = t^2 f(x / t) >= 0 per t != 0, e per
    t = 0 vale per continuità; il viceversa è il caso t = 1. E una matrice
    simmetrica è semidefinita positiva se e solo se tutti i suoi minori
    principali (non solo quelli di testa) sono >= 0.
  - f > 0 per ogni x se e solo se in più M (x, 1) = 0 non ha soluzione: per M
    semidefinita, v^T M v = 0 se e solo se M v = 0. Il sistema si risolve con
    l'eliminazione di Gauss, con le frazioni.

Tra i razionali vale lo stesso: un polinomio di secondo grado a coefficienti
razionali che si annulla, o è negativo, in un punto reale lo fa anche in uno
razionale (i punti in cui vale il minimo risolvono un sistema lineare a
coefficienti razionali, e un valore negativo resta tale vicino al punto).

BUG: dimostrato un enunciato falso, dichiarato falso un enunciato vero, un
controesempio in cui il confronto vale, un passo scartato dal controllo
indipendente. NOTE: un esito senza certificato verificato, o un enunciato
non deciso: con questa forma 18p-19 decide sempre, tranne un confronto vero
tra due costanti, dove nessuna lettera conta e non c'è un quadrato da
scrivere: quello resta alle altre regole, e non dà una NOTE.
"""
import os
import random
import re
import subprocess
import sys
from fractions import Fraction
from itertools import combinations

MR, SEED, COUNT, WORK = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
rnd = random.Random(SEED)
LETTERS = "xyzwuvabc"


def monomials(k):
    """I monomi di grado al più due in k lettere, come coppie di indici (k = nessuna)."""
    return [(i, j) for i in range(k + 1) for j in range(i, k + 1)]


def random_poly(k):
    """Un polinomio come dizionario monomio -> coefficiente intero."""
    poly = {}
    if rnd.random() < 0.5:
        # Una somma di quadrati di forme di primo grado, più una costante.
        for _ in range(rnd.randint(1, k + 1)):
            form = [rnd.randint(-2, 2) for _ in range(k + 1)]
            weight = rnd.randint(1, 3)
            for i in range(k + 1):
                for j in range(i, k + 1):
                    c = weight * form[i] * form[j] * (1 if i == j else 2)
                    poly[(i, j)] = poly.get((i, j), 0) + c
        poly[(k, k)] = poly.get((k, k), 0) + rnd.choice([0, 0, 1, 2, -1])
        if rnd.random() < 0.3:
            m = rnd.choice(monomials(k))
            poly[m] = poly.get(m, 0) + rnd.choice([-2, -1, 1, 2])
    else:
        for m in monomials(k):
            if rnd.random() < 0.6:
                poly[m] = rnd.randint(-4, 4)
    return {m: c for m, c in poly.items() if c}


def monomial_tex(m, k):
    i, j = m
    if i == k:
        return ""
    if j == k:
        return LETTERS[i]
    return LETTERS[i] + "^{2}" if i == j else LETTERS[i] + LETTERS[j]


def poly_tex(poly, k):
    if not poly:
        return "0"
    out = []
    for m in sorted(poly, key=lambda m: (-(m[0] < k) - (m[1] < k), m)):
        c, body = poly[m], monomial_tex(m, k)
        size = str(abs(c)) if abs(c) != 1 or not body else ""
        out.append(("-" if c < 0 else "+") + " " + size + body)
    text = " ".join(out)
    return text[2:] if text.startswith("+ ") else "-" + text[2:]


def matrix(f, k):
    """La matrice simmetrica di f, con l'indice k per il termine noto."""
    M = [[Fraction(0)] * (k + 1) for _ in range(k + 1)]
    for (i, j), c in f.items():
        if i == j:
            M[i][i] += c
        else:
            M[i][j] += Fraction(c, 2)
            M[j][i] += Fraction(c, 2)
    return M


def determinant(A):
    A = [row[:] for row in A]
    n, det = len(A), Fraction(1)
    for c in range(n):
        pivot = next((r for r in range(c, n) if A[r][c] != 0), None)
        if pivot is None:
            return Fraction(0)
        if pivot != c:
            A[c], A[pivot] = A[pivot], A[c]
            det = -det
        det *= A[c][c]
        for r in range(c + 1, n):
            factor = A[r][c] / A[c][c]
            for j in range(c, n):
                A[r][j] -= factor * A[c][j]
    return det


def semidefinite(M):
    n = len(M)
    for size in range(1, n + 1):
        for rows in combinations(range(n), size):
            if determinant([[M[i][j] for j in rows] for i in rows]) < 0:
                return False
    return True


def solvable(M, k):
    """Se M (x, 1) = 0 ha una soluzione x: k incognite, k + 1 equazioni."""
    rows = [[M[r][c] for c in range(k)] + [-M[r][k]] for r in range(k + 1)]
    rank = 0
    for c in range(k):
        pivot = next((r for r in range(rank, len(rows)) if rows[r][c] != 0), None)
        if pivot is None:
            continue
        rows[rank], rows[pivot] = rows[pivot], rows[rank]
        for r in range(len(rows)):
            if r != rank and rows[r][c] != 0:
                factor = rows[r][c] / rows[rank][c]
                rows[r] = [a - factor * b for a, b in zip(rows[r], rows[rank])]
        rank += 1
    return all(rows[r][k] == 0 for r in range(rank, len(rows)))


def value(f, k, point):
    x = list(point) + [Fraction(1)]
    return sum(c * x[i] * x[j] for (i, j), c in f.items())


def make():
    k = rnd.choice([2, 2, 3, 3, 4])
    f = random_poly(k)
    strict = rnd.random() < 0.4
    # Una parte dei termini passa a sinistra, con il segno cambiato.
    right, left = {}, {}
    for m, c in f.items():
        if rnd.random() < 0.4:
            left[m] = -c
        else:
            right[m] = c
    if rnd.random() < 0.5:
        relation = ">" if strict else r"\ge"
        body = "%s %s %s" % (poly_tex(right, k), relation, poly_tex(left, k))
    else:
        relation = "<" if strict else r"\le"
        body = "%s %s %s" % (poly_tex(left, k), relation, poly_tex(right, k))
    numbers = rnd.choice([r"\mathbb{R}", r"\mathbb{R}", r"\mathbb{Q}"])
    statement = r"$\displaystyle \forall %s \in %s\ (%s)$" % (", ".join(LETTERS[:k]), numbers, body)
    return statement, f, k, strict


def run(path, count):
    result = subprocess.run([MR, path], capture_output=True, text=True, timeout=3600)
    lines = [l.split(". ", 1)[1] for l in result.stdout.splitlines() if re.match(r"\s*\d+\. ", l)]
    if len(lines) != count or result.returncode not in (0, 1):
        print("BUG: the program answered %d of %d statements (exit %d)\n%s" % (len(lines), count, result.returncode, result.stderr[-2000:]))
        sys.exit(1)
    if "WARNING" in result.stdout:
        print("BUG: a step failed its independent check: %s" % [l for l in result.stdout.splitlines() if "WARNING" in l][0])
    return lines


def main():
    cases = [make() for _ in range(COUNT)]
    path = os.path.join(WORK, "quadratic_forms_%d.tex" % SEED)
    with open(path, "w", encoding="utf-8") as out:
        out.write("\\begin{enumerate}\n")
        for case in cases:
            out.write("\\item %s\n" % case[0])
        out.write("\\end{enumerate}\n")
    tally = {}
    for number, (text, (statement, f, k, strict)) in enumerate(zip(run(path, COUNT), cases), 1):
        M = matrix(f, k)
        truth = semidefinite(M) and (not strict or not solvable(M, k))
        verdict = "P" if text.startswith("PROVED") else "R" if text.startswith("FALSE") else "N"
        tally[(truth, verdict)] = tally.get((truth, verdict), 0) + 1
        problem = None
        if verdict == "P" and not truth:
            problem = "BUG: proved, but it is false"
        elif verdict == "R":
            found = re.search(r"counterexample (.*?)(;|$)", text)
            point = dict(re.findall(r"([a-z]) = (-?\d+(?:/\d+)?)", found.group(1))) if found else {}
            if truth:
                problem = "BUG: declared false, but it is true"
            elif any(LETTERS[i] not in point and any(i in m for m in f) for i in range(k)):
                problem = "BUG: a counterexample without a value for a letter that counts"
            else:
                v = value(f, k, [Fraction(point.get(LETTERS[i], 0)) for i in range(k)])
                if v > 0 or (v == 0 and not strict):
                    problem = "BUG: the counterexample does not refute the statement (f = %s)" % v
        constant = all(m == (k, k) for m in f)
        if not problem and not (truth and constant) and (verdict == "N" or "certificate checked" not in text):
            problem = "NOTE: not decided with an accepted certificate (%s)" % text[:100]
        if problem:
            print("%s\n   %d: %s" % (problem, number, statement))
    print("quadratic forms seed %d:" % SEED, ", ".join("%s/%s=%d" % ("true" if t else "false", v, n) for (t, v), n in sorted(tally.items())))


main()
