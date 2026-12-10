#!/usr/bin/env python3
"""Controlla domini e proiezioni affini con un oracolo razionale indipendente.

Uso: python3 -I real_projection.py <motore> <checker> <cartella> [--seed S] [--count N]
"""
import argparse
import random
import re
import subprocess
from fractions import Fraction
from pathlib import Path


def affine(m, b):
    return f"({m}a+({b}))"


def value(row, x):
    return Fraction(row[0]) * x + row[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("engine", type=Path)
    parser.add_argument("checker", type=Path)
    parser.add_argument("work", type=Path)
    parser.add_argument("--seed", type=int, default=20261207)
    parser.add_argument("--count", type=int, default=160)
    args = parser.parse_args()
    args.work.mkdir(parents=True, exist_ok=True)
    rng = random.Random(args.seed)
    cases = []
    # Su un intervallo chiuso ogni differenza affine raggiunge i suoi
    # estremi nei vertici. Una coppia di limiti incompatibili in un
    # vertice basta a smentire l'esistenza; tutte le coppie compatibili
    # ai due vertici la provano in tutto l'intervallo. Nessun motore usato.
    for i in range(args.count):
        p = rng.randint(-4, 1)
        q = p + rng.randint(1, 5)
        lower = [(rng.randint(-2, 2), rng.randint(-5, 5), bool(rng.getrandbits(1))) for _ in range(1 + i % 2)]
        upper = [(rng.randint(-2, 2), rng.randint(-5, 5), bool(rng.getrandbits(1))) for _ in range(1 + (i // 2) % 2)]
        if i % 4 == 0:
            shift = max(value(l, x) - value(u, x) for l in lower for u in upper for x in (Fraction(p), Fraction(q))) + 1
            upper = [(m, b + int(shift), strict) for m, b, strict in upper]
        def holds(x, ls=lower, us=upper):
            return all(value(l, x) < value(u, x) if l[2] or u[2] else value(l, x) <= value(u, x) for l in ls for u in us)
        good = holds(Fraction(p)) and holds(Fraction(q))
        bounds = [affine(m, b) + ("<" if strict else r"\le ") + "c" for m, b, strict in lower]
        bounds += ["c" + ("<" if strict else r"\le ") + affine(m, b) for m, b, strict in upper]
        text = rf"\forall a\in[{p},{q}]\ \exists c\in\mathbb{{R}}\ (" + r"\land ".join(bounds) + ")"
        cases.append((text, good, (p, q, holds)))
    # Le uguaglianze a estremi interi danno anche intervalli vuoti e punti.
    for i in range(40):
        p, q, k = (rng.randint(-3, 3) for _ in range(3))
        left, right = bool(rng.getrandbits(1)), bool(rng.getrandbits(1))
        lo, hi = ("[" if left else "("), ("]" if right else ")")
        good = (p <= k if left else p < k) and (k <= q if right else k < q)
        cases.append((rf"\exists x\in{lo}{p},{q}{hi}\ (x={k})", good, None))
    source = args.work / "projection.tex"
    source.write_text("\\begin{enumerate}\n" + "".join("\\item $\\displaystyle " + case[0] + "$\n" for case in cases) + "\\end{enumerate}\n")
    cert = args.work / "projection.cert"
    result = subprocess.run([str(args.engine.resolve()), "--certificates", str(cert), str(source)], capture_output=True, text=True, timeout=120)
    (args.work / "engine.log").write_text(result.stdout + result.stderr)
    rows = re.findall(r"^\s*\d+\. (.*)$", result.stdout, re.M)
    errors = 0
    if len(rows) != len(cases):
        print(f"BUG: expected {len(cases)} verdicts, got {len(rows)}")
        errors += 1
    for i, (row, (_, good, domain)) in enumerate(zip(rows, cases), 1):
        if not row.startswith("PROVED" if good else "FALSE"):
            print(f"BUG {i}: expected {'PROVED' if good else 'FALSE'}, got {row}")
            errors += 1
        elif domain is not None and not good:
            match = re.search(r"counterexample a = (-?\d+(?:/\d+)?)", row)
            if not match or not domain[0] <= Fraction(match[1]) <= domain[1] or domain[2](Fraction(match[1])):
                print(f"BUG {i}: invalid counterexample: {row}")
                errors += 1
    checked = subprocess.run([str(args.checker.resolve()), str(cert)], capture_output=True, text=True, timeout=120)
    (args.work / "checker.log").write_text(checked.stdout + checked.stderr)
    accepted = checked.stdout.count(". ACCEPTED")
    if checked.returncode or accepted != len(cases):
        print(f"BUG: checker accepted {accepted} of {len(cases)}")
        errors += 1
    print(f"{'FAIL' if errors else 'PASS'}: {len(cases)} cases, {sum(c[1] for c in cases)} true, {sum(not c[1] for c in cases)} false, {accepted} certificates, seed {args.seed}")
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(main())
