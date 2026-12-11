"""Oracolo per reticoli affini interi mediante determinanti di tutti i minori.

Uso: python3 -I fuzz_integer_lattices.py MOTORE CHECKER SEME NUMERO CARTELLA
"""

import argparse
from itertools import combinations
from math import gcd
from pathlib import Path
import random
import re
import subprocess


def determinant(matrix):
    """Sviluppo di Laplace, indipendente dall'eliminazione di Smith."""
    if not matrix:
        return 1
    return sum((-1) ** i * a * determinant([r[:i] + r[i + 1:] for r in matrix[1:]])
               for i, a in enumerate(matrix[0]))


def index(matrix):
    """Rango e indice del reticolo delle colonne nella sua saturazione."""
    rows, cols = len(matrix), len(matrix[0])
    for rank in range(min(rows, cols), 0, -1):
        content = 0
        for ri in combinations(range(rows), rank):
            for ci in combinations(range(cols), rank):
                content = gcd(content, determinant([[matrix[i][j] for j in ci] for i in ri]))
                if content == 1:
                    return rank, 1
        if content:
            return rank, content
    return 0, 1


def decode(detail, n):
    """Estrae costante e coefficienti di ogni coordinata dalla famiglia scritta."""
    if detail == r"\varnothing":
        return None
    match = re.fullmatch(r"\\\{\(([^()]*)\)(?:\\mid (.*?)\\in\\mathbb\{Z\})?\\\}", detail)
    if not match:
        raise ValueError(f"unreadable affine family {detail!r}")
    parameters = match.group(2).split(",") if match.group(2) else []
    if parameters != [rf"\lambda_{{{i + 1}}}" for i in range(len(parameters))]:
        raise ValueError("unbound or repeated integer parameter")
    coordinates = match.group(1).split(",")
    if len(coordinates) != n:
        raise ValueError("wrong number of coordinates")
    point, basis = [], []
    for expression in coordinates:
        terms = re.findall(r"[+-]?(?:\d*\\lambda_\{\d+\}|\d+)", expression)
        if not terms or "".join(terms) != expression:
            raise ValueError(f"invalid affine coordinate {expression}")
        row = [0] * len(parameters)
        constant = 0
        for term in terms:
            if "\\" in term:
                coefficient, parameter = term.split("\\", 1)
                row[parameters.index("\\" + parameter)] += int(coefficient + "1" if coefficient in ("", "-", "+") else coefficient)
            else:
                constant += int(term)
        basis.append(row)
        point.append(constant)
    return point, basis


def correct(matrix, rhs, family):
    """Aggiungere b conserva il reticolo se e solo se rango e indice restano uguali.
    Il nucleo è saturo: dimensione esatta, annullamento e indice uno ne provano la copertura."""
    rank, content = index(matrix)
    compatible = (rank, content) == index([row + [b] for row, b in zip(matrix, rhs)])
    if family is None:
        return not compatible
    point, basis = family
    if not compatible or len(basis[0]) != len(point) - rank or index(basis) != (len(point) - rank, 1):
        return False
    return all(sum(x * a for x, a in zip(row, point)) == b and
               all(sum(a * basis[j][k] for j, a in enumerate(row)) == 0 for k in range(len(basis[0])))
               for row, b in zip(matrix, rhs))


def queries(rng, count):
    """Varia dimensioni, segni, dipendenze, termini noti e fattori comuni."""
    for i in range(count):
        n = rng.randint(2, 4)
        matrix = [[rng.randint(-8, 8) for _ in range(n)] for _ in range(rng.randint(1, 4))]
        if i % 4 == 0 and len(matrix) >= 2:
            matrix[-1] = [3 * a for a in matrix[0]]
        if i % 5 == 0:
            matrix[0] = [0] * n
        if i % 7 == 0:
            matrix = [[2 * a for a in row] for row in matrix]
        point = [rng.randint(-12, 12) for _ in range(n)]
        rhs = [sum(a * x for a, x in zip(row, point)) for row in matrix]
        if i % 2:
            rhs[rng.randrange(len(rhs))] += rng.choice((-3, -1, 1, 5))
        names = rng.sample(list("abcduvxyz"), n)
        equations = []
        for row, value in zip(matrix, rhs):
            lhs = "+".join(f"{a}{x}" for a, x in zip(row, names) if a).replace("+-", "-") or "0"
            equations.append(f"{lhs}={value}")
        body = r"\land ".join(equations)
        yield rf"\{{({','.join(names)})\in\mathbb{{Z}}^{{{n}}}\mid {body}\}}", matrix, rhs


def main():
    """Confronta tutti i risultati e ricontrolla autonomamente il flusso di certificati."""
    parser = argparse.ArgumentParser()
    parser.add_argument("engine", type=Path)
    parser.add_argument("checker", type=Path)
    parser.add_argument("seed", type=int)
    parser.add_argument("count", type=int)
    parser.add_argument("work", type=Path)
    args = parser.parse_args()
    work = args.work.resolve()
    repo = Path(__file__).resolve().parents[2]
    if args.count < 1 or work == repo or repo in work.parents:
        parser.error("use a positive count and a work directory outside the repository")
    work.mkdir(parents=True, exist_ok=True)
    data = list(queries(random.Random(args.seed), args.count))
    source = work / "systems.tex"
    source.write_text("\\begin{enumerate}\n" + "".join(
        "\\item $\\displaystyle " + formula + "$\n" for formula, _, _ in data
    ) + "\\end{enumerate}\n")
    proof = work / "systems.cert"
    run = subprocess.run([args.engine.resolve(), "--certificates", proof, source], cwd=work, text=True, capture_output=True)
    (work / "engine.log").write_text(run.stdout + run.stderr)
    rows = re.findall(r"^\s*(\d+)\. (NOT PROVED|UNSUPPORTED|PROVED|FALSE|SOLVED)([^\n]*)", run.stdout, re.M)
    if len(rows) != len(data):
        raise SystemExit(f"Incomplete output: {len(rows)} of {len(data)}")
    errors = 0
    for i, ((formula, matrix, rhs), (idx, verdict, detail)) in enumerate(zip(data, rows), 1):
        if int(idx) != i or verdict != "SOLVED" or "certificate checked: " not in detail:
            print(f"GAP {i} {formula}: {verdict}{detail}")
            errors += 1
            continue
        try:
            ok = correct(matrix, rhs, decode(detail.split("certificate checked: ")[-1], len(matrix[0])))
        except (ValueError, IndexError):
            ok = False
        if not ok:
            print(f"BUG {i} {formula}: {detail}")
            errors += 1
    replay = subprocess.run([args.checker.resolve(), proof], cwd=work, text=True, capture_output=True)
    (work / "checker.log").write_text(replay.stdout + replay.stderr)
    accepted = len(re.findall(r"^\s*\d+\. ACCEPTED$", replay.stdout, re.M))
    if replay.returncode or accepted != len(data):
        raise SystemExit(f"Standalone checked {accepted} certificates, expected {len(data)}")
    print(f"Seed {args.seed}: {len(data)} systems, {accepted} certificates, {errors} discrepancies")
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(main())
