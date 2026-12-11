"""Controlla i coefficienti universali con minori interi e cocatene finite.
Uso: python3 -I fuzz_cohomology_uct.py MOTORE CHECKER SEME NUMERO CARTELLA
"""

import argparse
from itertools import combinations, product
from math import gcd, prod
from pathlib import Path
import random
import re
import subprocess


def determinant(matrix):
    if not matrix:
        return 1
    return sum(
        (-1) ** j * value * determinant(tuple(row[:j] + row[j + 1:] for row in matrix[1:]))
        for j, value in enumerate(matrix[0]) if value
    )


def divisors(matrix, rows, columns):
    # I divisori determinanti sono i MCD di tutti i minori del grado.
    # Non si usano cambi di base o riduzioni di Smith per calcolarli.
    previous = 1
    result = []
    for size in range(1, min(rows, columns) + 1):
        bound = 0
        for i in combinations(range(rows), size):
            for j in combinations(range(columns), size):
                minor = tuple(tuple(matrix[r][c] for c in j) for r in i)
                bound = gcd(bound, determinant(minor))
        if not bound:
            break
        result.append(bound // previous)
        previous = bound
    return result


def finite_cohomology(modulus, left, right, incoming, middle, outgoing):
    # Terzo controllo: enumera direttamente le cocatene di grado k e
    # le immagini di quelle di grado k-1. Non considera i minori.
    cocycles = sum(
        all(sum(value[i] * right[i][j] for i in range(middle)) % modulus == 0 for j in range(outgoing))
        for value in product(range(modulus), repeat=middle)
    )
    coboundaries = {
        tuple(sum(value[i] * left[i][j] for i in range(incoming)) % modulus for j in range(middle))
        for value in product(range(modulus), repeat=incoming)
    }
    return cocycles // len(coboundaries)


def generate_chain(rng):
    m, n, p = (rng.randrange(5) for _ in range(3))
    left = [[0] * n for _ in range(m)]
    right = [[0] * p for _ in range(n)]
    r = rng.randrange(min(m, n) + 1)
    s = rng.randrange(min(n - r, p) + 1)
    entries = (-8, -6, -2, -1, 1, 2, 3, 4, 6, 9, 12, 15, 20)
    for i in range(r):
        left[i][i] = rng.choice(entries)
    for j in range(s):
        right[r + j][j] = rng.choice(entries)
    # Rompe le forme diagonali con A -> AP e B -> P^{-1}B,
    # conservando AB=0. L'oracolo riceve soltanto le matrici finite.
    if n > 1:
        for _ in range(7):
            i, j = rng.sample(range(n), 2)
            a = rng.choice((-3, -2, -1, 1, 2, 3))
            for row in left:
                row[j] += a * row[i]
            right[i] = [x - a * y for x, y in zip(right[i], right[j])]
    rng.shuffle(left)
    permutation = list(range(p))
    rng.shuffle(permutation)
    right = [[row[j] for j in permutation] for row in right]
    return (m, n, p), (left, right)


def matrix_text(matrix, rows, columns):
    if not rows or not columns:
        return rf"0_{{{rows}\times {columns}}}"
    return r"\begin{pmatrix}" + r"\\".join("&".join(map(str, row)) for row in matrix) + r"\end{pmatrix}"


def integral_group(rank, torsion):
    terms = [r"\mathbb{Z}" if rank == 1 else rf"\mathbb{{Z}}^{{{rank}}}"] if rank else []
    terms.extend(rf"\mathbb{{Z}}/{d}\mathbb{{Z}}" for d in torsion if d > 1)
    return r"\oplus".join(terms) or r"\{0\}"


def cases(seed, count):
    rng = random.Random(seed)
    for i in range(count):
        (m, n, p), (a, b) = generate_chain(rng)
        assert all(sum(a[row][t] * b[t][col] for t in range(n)) == 0 for row in range(m) for col in range(p))
        k = rng.choice((0, 1, 1, 1, 2, 3))
        ranks = (0, m, n, p, 0, 0)
        maps = ((), (), a, b, tuple(() for _ in range(p)), ())
        incoming, middle, outgoing = ranks[k:k + 3]
        left, right = maps[k + 1:k + 3]
        da = divisors(left, incoming, middle)
        db = divisors(right, middle, outgoing)
        betti = middle - len(da) - len(db)
        for modulus in (2, 3, 4, 6, 8):
            order = modulus ** betti * prod(gcd(x, modulus) for x in da + db)
            assert order == finite_cohomology(modulus, left, right, incoming, middle, outgoing)
        ext, cohom, hom = integral_group(0, da), integral_group(betti, da), integral_group(betti, ())
        chain = rf"\operatorname{{ChainComplex}}({m},{matrix_text(a, m, n)},{matrix_text(b, n, p)})"
        uct_source = rf"\operatorname{{CohomologyUCT}}_{{\mathbb{{Z}}}}({k},{chain})"
        answer = f"({ext},{cohom},{hom})"
        wrong_groups = [ext, cohom, hom]
        wrong_groups[i % 3] = r"\mathbb{Z}" if wrong_groups[i % 3] != r"\mathbb{Z}" else r"\{0\}"
        yield uct_source, answer, "(" + ",".join(wrong_groups) + ")"
        source = rf"\operatorname{{Cohomology}}_{{\mathbb{{Z}}}}({k},{chain})"
        yield source, cohom, None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("engine", type=Path)
    parser.add_argument("checker", type=Path)
    parser.add_argument("seed", type=int)
    parser.add_argument("count", type=int)
    parser.add_argument("work", type=Path)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    work = args.work.resolve()
    if args.count < 1 or work == root or root in work.parents:
        parser.error("use a positive count and an output directory outside the repository")
    work.mkdir(parents=True, exist_ok=True)
    data = list(cases(args.seed, args.count))
    tex, cert = work / "uct.tex", work / "uct.cert"
    tex.write_text(r"\begin{enumerate}" + "\n" + "".join(
        r"\item $\displaystyle " + source + "$\n" for source, _, _ in data
    ) + r"\end{enumerate}" + "\n")
    execution = subprocess.run(
        [args.engine.resolve(), "--certificates", cert, tex], cwd=work, text=True, capture_output=True,
    )
    (work / "engine.log").write_text(execution.stdout + execution.stderr)
    actual = re.findall(r"^\s*(\d+)\. SOLVED [^\n]*checked: ([^\n]+)$", execution.stdout, re.M)
    if execution.returncode or actual != [(str(i), row[1]) for i, row in enumerate(data, 1)]:
        for i, (wanted, got) in enumerate(zip(data, actual), 1):
            if got != (str(i), wanted[1]):
                print(f"BUG {i}: expected {wanted[1]}, got {got[1]} for {wanted[0]}")
        raise SystemExit(f"Expected {len(data)} solved requests from the engine")
    originals = cert.read_text().strip().split("\n\n")
    if len(originals) != len(data):
        raise SystemExit("BUG: missing cohomology certificates")
    altered = work / "altered.cert"
    mutations = [
        block.replace(f"\nanswer {answer}\n", f"\nanswer {wrong}\n", 1)
        for block, (_, answer, wrong) in zip(originals, data) if wrong is not None
    ]
    altered.write_text("\n\n".join(mutations) + "\n")
    for filename, wanted, total in ((cert, "ACCEPTED", len(data)), (altered, "REJECTED", len(mutations))):
        replay = subprocess.run([args.checker.resolve(), filename], cwd=work, text=True, capture_output=True)
        (work / f"checker-{wanted.lower()}.log").write_text(replay.stdout + replay.stderr)
        results = re.findall(r"^\s*\d+\. (ACCEPTED|REJECTED|CANNOT CHECK)\b", replay.stdout, re.M)
        if results != [wanted] * total:
            raise SystemExit(f"BUG: expected {wanted} for all {total} certificates")
    print(f"Seed {args.seed}: {len(data)} exact answers checked, {len(mutations)} false answers rejected")


if __name__ == "__main__":
    main()
