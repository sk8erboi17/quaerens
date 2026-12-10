#!/usr/bin/env python3
"""Corpus generativo esatto per limiti, derivate e composizione con estremi.

Gli esiti veri vengono da identita' di coefficienti e dalle ipotesi scritte.
Ogni falso locale ha il modello costante f=g=0 e parametri nulli; il residuo
errato e' esattamente uno. Nessun campionamento in virgola mobile.
Il verificatore standalone rilegge l'intero flusso dei certificati emessi.
"""
import argparse
from fractions import Fraction
import json
from pathlib import Path
import random
import re
import subprocess

R = r"\mathbb{R}"


def num(n):
    return str(n) if n >= 0 else f"({n})"


def derivative(f, d):
    return (rf"(\forall x\in(a,b)\ \forall\varepsilon\in{R}^{{+}}\ "
            rf"\exists\delta\in{R}^{{+}}\ \forall h\in{R}\ "
            rf"(0<|h|\land |h|<\delta\implies "
            rf"|\frac{{{f}(x+h)-{f}(x)}}{{h}}-{d}(x)|<\varepsilon))")


def bounds(g):
    return (rf"(\exists p,q\in[a,b]\ \forall x\in[a,b]\ "
            rf"({g}(q)\le {g}(x)\land {g}(x)\le {g}(p)))")


def corpus(seed):
    rng = random.Random(seed)
    cases = []
    for i in range(32):
        a, b = [rng.choice([-3, -2, -1, 1, 2, 3]) for _ in range(2)]
        k, shift = rng.randint(-3, 3), i % 2
        expression = f"{num(a)}f(x)+{num(b)}g(x)+{num(k)}"
        claimed = f"{num(a)}L+{num(b)}M+{num(k+shift)}"
        formula = (rf"\forall f,g\colon {R}\to {R}\ \forall c,L,M\in{R}\ "
                   rf"((\lim_{{x\to c}} f(x)=L)\land (\lim_{{x\to c}} g(x)=M)"
                   rf"\implies \lim_{{x\to c}}({expression})={claimed})")
        # Il controllo dei coefficienti viene dal generatore, non dal motore.
        residual = Fraction(k + shift) - Fraction(k)
        cases.append(dict(family="linear_limits", formula=formula, truth=residual == 0,
                          countermodel=None if not shift else {"f": 0, "g": 0, "c": 0, "L": 0, "M": 0, "residual": str(residual)}))
    for i in range(24):
        a, b, shift = rng.choice([-3, -2, -1, 1, 2, 3]), rng.randint(-3, 3), i % 2
        hypothesis = (rf"(\forall\varepsilon\in{R}^{{+}}\ \exists\delta\in{R}^{{+}}\ "
                      rf"\forall h\in{R}\ (0<|h|\land |h|<\delta\implies "
                      rf"|\frac{{f(c+h)-f(c)}}{{h}}-D|<\varepsilon))")
        conclusion = (rf"\forall\varepsilon\in{R}^{{+}}\ \exists\delta\in{R}^{{+}}\ "
                      rf"\forall h\in{R}\ (0<|h|\land |h|<\delta\implies "
                      rf"|\frac{{{num(a)}(f(c+h)-f(c))+{num(b)}h}}{{h}}-({num(a)}D+{num(b+shift)})|<\varepsilon)")
        formula = rf"\forall f\colon {R}\to {R}\ \forall c,D\in{R}\ ({hypothesis}\implies {conclusion})"
        residual = Fraction(b + shift) - Fraction(b)
        cases.append(dict(family="affine_derivative", formula=formula, truth=residual == 0,
                          countermodel=None if not shift else {"f": 0, "c": 0, "D": 0, "residual": str(residual)}))
    for i in range(16):
        f, d, g = rng.choice([("f", "d", "g"), ("u", "v", "w"), ("F", "D", "G")])
        scale = rng.choice([-3, -2, -1, 1, 2, 3])
        offset = rng.randint(-3, 3)
        premises = ["a<b", f"{f}(a)={f}(b)", derivative(f, d), bounds(g),
                    rf"(\forall x\in{R}\ ({g}(x)={num(scale)}{f}(x)+{num(offset)}))"]
        rng.shuffle(premises)
        formula = (rf"\forall {f},{d},{g}\colon {R}\to {R}\ \forall a,b\in{R}\ ("
                   + r"\land ".join(premises) + rf"\implies \exists c\in(a,b)\ ({d}(c)=0))")
        cases.append(dict(family="attained_extrema_composition", formula=formula, truth=True,
                          affine_scale=scale, affine_offset=offset))
    return cases


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--engine", required=True, type=Path)
    p.add_argument("--checker", required=True, type=Path)
    p.add_argument("--output", required=True, type=Path)
    p.add_argument("--seed", type=int, default=20261209)
    p.add_argument("--require-countermodels", action="store_true")
    p.add_argument("--local-only", action="store_true", help="exercise only the 56 germ and derivative cases, without composition")
    args = p.parse_args()
    root = Path(__file__).resolve().parents[2]
    output = args.output.resolve()
    if output == root or root in output.parents:
        p.error("output must be outside the source tree")
    output.mkdir(parents=True, exist_ok=True)
    cases = corpus(args.seed)
    if args.local_only:
        cases = [case for case in cases if case["family"] != "attained_extrema_composition"]
    data, cert = output / "functions.tex", output / "functions.cert"
    data.write_text("\\begin{enumerate}\n" + "".join("\\item \\[" + c["formula"] + "\\]\n" for c in cases) + "\\end{enumerate}\n")
    (output / "expected.json").write_text(json.dumps({"seed": args.seed, "cases": cases}, indent=2) + "\n")
    run = subprocess.run([str(args.engine.resolve()), "--certificates", str(cert), str(data)],
                         text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=600)
    (output / "engine.log").write_text(run.stdout)
    rows = re.findall(r"^\s*(\d+)\. (PROVED|FALSE|SOLVED|NOT PROVED|UNSUPPORTED)(.*)$", run.stdout, re.M)
    issues, undecided, checked_false = [], [], 0
    if len(rows) != len(cases):
        issues.append({"kind": "HARNESS_ERROR", "expected": len(cases), "observed": len(rows)})
    for case, (index, actual, detail) in zip(cases, rows):
        if case["truth"]:
            if actual != "PROVED":
                issues.append({"kind": "COVERAGE_GAP", "case": int(index), "actual": actual, "formula": case["formula"]})
            elif "certificate checked" not in detail:
                issues.append({"kind": "MISSING_CERTIFICATE", "case": int(index)})
        elif actual == "PROVED" or actual == "SOLVED":
            issues.append({"kind": "BUG", "case": int(index), "actual": actual, "countermodel": case["countermodel"]})
        elif actual == "FALSE":
            checked_false += 1
            if "certificate checked" not in detail:
                issues.append({"kind": "MISSING_COUNTERMODEL_CERTIFICATE", "case": int(index)})
        else:
            undecided.append(int(index))
            if args.require_countermodels:
                issues.append({"kind": "COUNTERMODEL_COVERAGE_GAP", "case": int(index), "actual": actual})
    checked = subprocess.run([str(args.checker.resolve()), str(cert)], text=True,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=600)
    (output / "checker.log").write_text(checked.stdout)
    if checked.returncode:
        issues.append({"kind": "CERTIFICATE_REJECTED", "exit_code": checked.returncode})
    result = dict(seed=args.seed, cases=len(cases), expected_true=sum(c["truth"] for c in cases),
                  expected_false=sum(not c["truth"] for c in cases), checked_countermodels=checked_false,
                  undecided_false=undecided, issues=issues, passed=not issues, floating_point_oracle=False)
    (output / "result.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))
    return 0 if not issues else 1


if __name__ == "__main__":
    raise SystemExit(main())
