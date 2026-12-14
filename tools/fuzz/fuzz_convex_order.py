"""Confronti di ordine convesso su famiglie indipendenti e alterazioni.
Uso: python3 -I tools/fuzz/fuzz_convex_order.py motore checker seme numero cartella
"""
from fractions import Fraction
from itertools import product
from pathlib import Path
import math
import random
import re
import subprocess
import sys


def generate(rng):
    """Le contrazioni si costruiscono per miscela fra variabile e media.
    I casi falsi includono spostamenti di centro e riflessioni non simmetriche.
    """
    names = rng.sample("ABCDEFGHIJKLMNPQRSTUVXYZ", rng.randint(1, 4))
    pivot = rng.randrange(len(names))
    mode = rng.choice(("preserve", "preserve", "identity", "reflection", "shift", "expand", "strict"))
    a = [rng.randint(-7, 7) for _ in names]
    a[pivot] = rng.choice((-5, -2, 1, 4, 9))
    b = [rng.randint(-7, 7) for _ in names]
    c = [x * Fraction(rng.randint(0, 5), 5) for x in a]
    if mode == "identity":
        c = list(a)
    if mode == "reflection":
        c[pivot] = -a[pivot]
    if mode == "expand":
        c[pivot] = 2*a[pivot]
    d = [x + y - z for x, y, z in zip(a, b, c)]
    shift = rng.choice((-3, -1, 1, 4)) if mode == "shift" else 0
    base = rng.randint(-7, 10)
    lhs, rhs = (base, a, b), (base+shift, c, d)
    op = "=" if mode == "identity" else ">" if mode == "strict" else r"\ge"
    if rng.randrange(2):
        lhs, rhs = rhs, lhs
        op = {"=": "=", ">": "<", r"\ge": r"\le"}[op]

    def render(side):
        z, draw, mean = side
        terms = []
        for x, u, v in zip(names, draw, mean):
            for coeff, letter in ((u, x), (v, rf"\mathbb{{E}}[{x}]")):
                terms.append(f"{coeff.numerator:+d}{letter}/{coeff.denominator}")
        rng.shuffle(terms)
        return str(z) + "".join(terms)

    f = rng.choice("fgkmp")
    claim = (rf"\forall {','.join(names)}\in\operatorname{{IndependentIntegrable}}\ "
             rf"\forall {f}\in\operatorname{{NonnegativeConvex}}\ "
             rf"(\mathbb{{E}}[{f}({render(lhs)})]{op}\mathbb{{E}}[{f}({render(rhs)})])")
    return claim, names, lhs, rhs, op, mode in ("preserve", "identity")


def compare(case, laws, function):
    """Somma esatta sull'intero spazio prodotto senza estrazione di coefficienti."""
    _, _, lhs, rhs, op, _ = case
    means = [sum(t*p for t, p in distribution) for distribution in laws]
    results = []
    for z, draw, mean in (lhs, rhs):
        value = 0
        for outcome in product(*laws):
            mass = math.prod(p for t, p in outcome)
            arg = z + sum(u*t + v*m for u, v, (t, _), m in zip(draw, mean, outcome, means))
            value += mass*function(arg)
        results.append(value)
    a, b = results
    return {"=": a == b, r"\ge": a >= b, r"\le": a <= b, ">": a > b, "<": a < b}[op]


def check(seed, i, proof, status, case, rng):
    """Il certificato negativo fornisce una legge e una funzione da ricalcolare."""
    statement, names, _, _, _, truth = case
    result = "true" if truth else "false"
    if (r"\displaystyle " + statement).encode().hex() not in proof:
        raise SystemExit(f"BUG {seed} item {i}: different source")
    if truth != (status == "PROVED") or f"\nresult {result}\n" not in proof:
        raise SystemExit(f"BUG {seed} item {i}: {status} for {statement}")
    if truth:
        laws = []
        for _ in names:
            w = [rng.randint(1, 17) for _ in range(3)]
            laws.append([(rng.randint(-6, 9), Fraction(p, sum(w))) for p in w])
        for fn in (abs, lambda t: t*t, lambda t: max(0, 2*t-5), lambda t: max(0, -t-1)):
            if not compare(case, laws, fn):
                raise SystemExit(f"BUG {seed} item {i}: finite product refutes the comparison")
        return re.sub(r"\nfactor ([A-Z]) [^\n]+", r"\nfactor \1 2", proof, count=1)
    raw = re.sub(r"\(/ (-?\d+) (\d+)\)", r"\1/\2", proof)
    draw = re.search(r"\ndraw (\w) (\S+) (\S+) (\S+)\n", raw)
    hinge = re.search(r"\nhinge (-?\d+) (\S+)\n", raw)
    if not draw or not hinge or draw[1] not in names:
        raise SystemExit(f"BUG {seed} item {i}: invalid distribution")
    u, v, p = map(Fraction, draw.groups()[1:])
    slope, level = map(Fraction, hinge.groups())
    laws = [[(u, p), (v, 1-p)] if x == draw[1] else [(0, 1)] for x in names]
    if not 0 <= p <= 1 or compare(case, laws, lambda t: max(0, slope*(t-level))):
        raise SystemExit(f"BUG {seed} item {i}: the alleged witness does not work")
    return re.sub(r"\ndraw ([A-Z]) [^\n]+", r"\ndraw \1 0 1 2", proof, count=1)


def main():
    """Si ripetono i controlli con il solo verificatore in un processo distinto."""
    engine, checker, seed, count, folder = sys.argv[1:]
    work, rng = Path(folder), random.Random(int(seed))
    work.mkdir(parents=True, exist_ok=True)
    cases = [generate(rng) for _ in range(int(count))]
    source, proofs = work / "convex.tex", work / "convex.ck"
    source.write_text("\\begin{enumerate}\n" + "".join(f"\\item $\\displaystyle {s}$\n" for s, *_ in cases)
                      + "\\end{enumerate}\n")
    run = subprocess.run([engine, "--certificates", str(proofs), str(source)], capture_output=True, text=True)
    (work / "convex.log").write_text(run.stdout + run.stderr)
    results = re.findall(r"^ *\d+\. (PROVED|FALSE)", run.stdout, re.M)
    records = re.findall(r"certificate convex-order\n.*?\nend\n", proofs.read_text(), re.S)
    if run.returncode < 0 or len(cases) != len(results) or len(cases) != len(records):
        raise SystemExit(f"Incomplete run for {source}")
    changed = [check(seed, i, p, s, c, rng) for i, (p, s, c) in enumerate(zip(records, results, cases), 1)]
    toggled = [p.replace("result true", "result false") if s == "PROVED"
               else p.replace("result false", "result true") for p, s in zip(records, results)]
    for name, stream in (("original", records), ("changed", changed), ("toggled", toggled)):
        path = work / f"{name}.ck"
        path.write_text("\n".join(stream))
        out = subprocess.run([checker, str(path)], capture_output=True, text=True)
        (work / f"{name}.log").write_text(out.stdout + out.stderr)
        verdicts = re.findall(r"^ *(\d+)\. (\w+)", out.stdout, re.M)
        if out.returncode < 0 or len(verdicts) != len(cases):
            raise SystemExit(f"Incomplete checker run for {path}")
        for i, (number, verdict) in enumerate(verdicts):
            if int(number) != i+1 or (verdict == "ACCEPTED") != (name == "original"):
                raise SystemExit(f"BUG {path} item {i+1}: {verdict}")
    positive = results.count("PROVED")
    print(f"seed {seed}: {positive} proved, {len(cases)-positive} refuted, "
          f"{4*positive} finite checks, {2*len(cases)} alterations refused")


if __name__ == "__main__":
    main()
