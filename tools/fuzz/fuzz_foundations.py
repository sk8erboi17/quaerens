#!/usr/bin/env python3
"""Controlli indipendenti esatti per proiezione reale, quadrati e domini."""

import argparse
from fractions import Fraction
import itertools
import json
from pathlib import Path
import random
import re
import subprocess
import sys


def linear_text(coefficients, names):
    parts = []
    for value, name in zip(coefficients, names):
        if not value:
            continue
        body = str(abs(value)) + (" " + name if name else "")
        if not parts:
            parts.append(("-" if value < 0 else "") + body)
        else:
            parts.append((" - " if value < 0 else " + ") + body)
    return "".join(parts) or "0"


def affine(coefficients):
    return r"\left(" + linear_text(coefficients, ("a", "b", "")) + r"\right)"


def at(coefficients, point):
    return sum(Fraction(c) * x for c, x in zip(coefficients, (*point, 1)))


def linear_oracle(lower, upper):
    # Il dominio esterno e' un quadrato compatto, con quattro vertici.
    # L'esistenza di x equivale a L_i <= U_j per ogni coppia, strettamente
    # se almeno uno dei due vincoli e' aperto. Ogni differenza e' affine:
    # i vertici controllano davvero tutto il quadrato, anche i suoi bordi.
    for point in itertools.product((Fraction(-2), Fraction(2)), repeat=2):
        for left, left_open in lower:
            for right, right_open in upper:
                gap = at(right, point) - at(left, point)
                if gap < 0 or (gap == 0 and (left_open or right_open)):
                    return False, [str(value) for value in point]
    return True, None


def corpus(seed):
    rng = random.Random(seed)
    cases = []
    for number in range(64):
        lower = [(tuple(rng.randint(-2, 2) for _ in range(3)), bool(rng.randrange(2))) for _ in range(2)]
        upper = [(tuple(rng.randint(-2, 2) for _ in range(3)), bool(rng.randrange(2))) for _ in range(2)]
        if number % 2 == 0:
            # Traslazione calcolata dall'oracolo sui coefficienti, prima
            # di invocare Quaerens. Il margine positivo include i casi aperti.
            minimum = min(at(right, p) - at(left, p)
                          for p in itertools.product((Fraction(-2), Fraction(2)), repeat=2)
                          for left, _ in lower for right, _ in upper)
            shift = max(0, 1 - int(minimum))
            upper = [((a, b, c + shift), opened) for (a, b, c), opened in upper]
        truth, witness = linear_oracle(lower, upper)
        terms = [rf"{affine(c)} {'<' if opened else r'\le'} x" for c, opened in lower]
        terms += [rf"x {'<' if opened else r'\le'} {affine(c)}" for c, opened in upper]
        formula = (r"\forall a,b \in [-2,2]\ \exists x \in \mathbb{R}\ "
                   + r"\left(" + r" \land ".join(terms) + r"\right)")
        cases.append(dict(family="linear_projection", formula=formula, expected="PROVED" if truth else "FALSE",
                          lower=lower, upper=upper, counterexample_parameters=witness))
    for number in range(32):
        p, q = rng.randint(-3, 3), rng.randint(-3, 3)
        m, n = rng.randint(1, 4), rng.randint(1, 4)
        degree = 2 if number % 4 < 2 else 4
        first = linear_text((1, p), ("a", "x"))
        second = linear_text((1, q), ("x", "a"))
        square = rf"{m} \left({first}\right)^{{{degree}}} + {n} \left({second}\right)^{{2}}"
        positive = number % 2 == 0
        formula = (r"\forall a,x \in \mathbb{R}\ \left(" + square
                   + (r" \ge 0\right)" if positive else r" > 1\right)"))
        # Per i casi veri sono somme di potenze pari con coefficienti
        # positivi. Nei falsi il punto a=x=0 rende il lato sinistro zero.
        cases.append(dict(family="polynomial_positivity", formula=formula,
                          expected="PROVED" if positive else "FALSE",
                          counterexample_parameters=None if positive else ["0", "0"]))
    domain_cases = [
        (r"\forall x\in\mathbb{R}\ (x = 0 \lor \frac{x}{x}=1)", True),
        (r"\forall x\in\mathbb{R}\ (\frac{x}{x}=1)", False),
        (r"\forall x\in\mathbb{R}\ (x=0 \implies \neg(\frac{x}{x}=1))", True),
        (r"\forall x\in\mathbb{R}\ (x=0 \implies \frac{x}{x}=1)", False),
        (r"\forall x\in\mathbb{R}\ (x\ne0 \implies \frac{x}{x}=1)", True),
        (r"\forall h,q,y\in\mathbb{R}\ (h>0 \land qh=y \land y\le0 \implies q\le0)", True),
        (r"\forall h,q,y\in\mathbb{R}\ (h\ge0 \land qh=y \land y\le0 \implies q\le0)", False),
        (r"\forall h,q,y\in\mathbb{R}\ (h<0 \land qh=y \land y\le0 \implies q\ge0)", True),
    ]
    for formula, truth in domain_cases:
        cases.append(dict(family="quotient_domain", formula=formula, expected="PROVED" if truth else "FALSE"))
    return cases


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", type=Path, required=True)
    parser.add_argument("--checker", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=20261207)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    output = args.output.resolve()
    if output == root or root in output.parents:
        parser.error("output must be outside the source directory")
    output.mkdir(parents=True, exist_ok=True)
    cases = corpus(args.seed)
    data = output / "foundations.tex"
    certificates = output / "foundations.cert"
    data.write_text("\\begin{enumerate}\n" + "".join("\\item \\[" + c["formula"] + "\\]\n" for c in cases) + "\\end{enumerate}\n")
    (output / "expected.json").write_text(json.dumps(dict(seed=args.seed, cases=cases), indent=2) + "\n")
    run = subprocess.run([str(args.engine.resolve()), "--certificates", str(certificates), str(data)],
                         text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=600)
    (output / "engine.log").write_text(run.stdout)
    rows = re.findall(r"^\s*(\d+)\. (PROVED|FALSE|SOLVED|NOT PROVED|UNSUPPORTED)(.*)$", run.stdout, re.M)
    issues = []
    if len(rows) != len(cases):
        issues.append(dict(kind="HARNESS_ERROR", expected_rows=len(cases), actual_rows=len(rows)))
    for case, (index, actual, detail) in zip(cases, rows):
        if actual != case["expected"]:
            kind = "COVERAGE_GAP" if actual in ("UNSUPPORTED", "NOT PROVED") else "BUG"
            issues.append(dict(kind=kind, case=int(index), expected=case["expected"], actual=actual, formula=case["formula"]))
        elif "certificate checked" not in detail:
            issues.append(dict(kind="CERTIFICATE_MISSING", case=int(index), formula=case["formula"]))
    checked = subprocess.run([str(args.checker.resolve()), str(certificates)], text=True,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=600)
    (output / "checker.log").write_text(checked.stdout)
    if checked.returncode:
        issues.append(dict(kind="CERTIFICATE_REJECTED", exit_code=checked.returncode))
    result = dict(seed=args.seed, cases=len(cases), expected_true=sum(c["expected"] == "PROVED" for c in cases),
                  expected_false=sum(c["expected"] == "FALSE" for c in cases), issues=issues, passed=not issues)
    (output / "result.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))
    return 0 if not issues else 1


if __name__ == "__main__":
    sys.exit(main())
