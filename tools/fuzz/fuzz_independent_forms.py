"""Forme affini indipendenti e alterazioni dei certificati di degenerazione.
Uso: python3 -I tools/fuzz/fuzz_independent_forms.py motore checker seme numero cartella
"""
from fractions import Fraction
from itertools import product
from pathlib import Path
import random
import re
import subprocess
import sys


def generate(rng):
    """I coefficienti piccoli consentono una griglia di modelli gaussiani."""
    names = rng.sample("ABCDEFGHIJKLMNPQRSTUVXYZ", rng.randint(1, 4))
    coeff = [[rng.randint(-2, 2) for _ in names] for _ in range(3)]
    if not rng.randrange(5):
        coeff[2] = [0 for _ in names]

    def render(row):
        terms = []
        for x, u in zip(names, row):
            v = rng.randint(-7, 7)
            terms.append(f"{v:+d}{x}")
            terms.append(f"{2*(u-v):+d}{x}/2")
        rng.shuffle(terms)
        return str(rng.randint(-6, 6)) + "".join(terms)

    f, g, h = map(render, coeff)
    claim = (rf"\forall {','.join(names)}\in\operatorname{{IndependentReal}}\ "
             rf"(\operatorname{{Independent}}({f},{g})\implies \operatorname{{Degenerate}}({h}))")
    return claim, names, coeff


def violates(coeff, variances):
    """Polarizzazione con le varianze della somma e della differenza."""
    f, g, h = coeff

    def variance(row):
        return sum(t*t*v for t, v in zip(row, variances))

    return (variance(h) > 0 and
            variance([a+b for a, b in zip(f, g)]) == variance([a-b for a, b in zip(f, g)]))


def check(seed, i, proof, status, case):
    """La griglia è un controllo indipendente, non una prova sulle leggi arbitrarie.
    Per ogni confutazione si ricontrollano inoltre le varianze indicate.
    """
    statement, names, coeff = case
    if (r"\displaystyle " + statement).encode().hex() not in proof:
        raise SystemExit(f"BUG {seed} item {i}: different source")
    truth = status == "PROVED"
    result = "true" if truth else "false"
    if f"\nresult {result}\n" not in proof:
        raise SystemExit(f"BUG {seed} item {i}: inconsistent verdict")
    failures = sum(violates(coeff, v) for v in product(range(5), repeat=len(names)))
    if truth and failures:
        raise SystemExit(f"BUG {seed} item {i}: Gaussian counterexample to {statement}")
    if truth:
        return re.sub(r"\n(?:alignment -?1|constant)\n", "\nalignment 0\n", proof)
    raw = re.sub(r"\(/ (-?\d+) (\d+)\)", r"\1/\2", proof)
    rows = {x: Fraction(v) for x, v in re.findall(r"^variance (\w) (\S+)$", raw, re.M)}
    if set(rows) != set(names) or any(t < 0 for t in rows.values()) or not violates(coeff, [rows[x] for x in names]):
        raise SystemExit(f"BUG {seed} item {i}: wrong Gaussian witness")
    return re.sub(r"\nvariance ([A-Z]) [^\n]+", r"\nvariance \1 0", proof)


def main():
    """Si ripetono i controlli con il solo verificatore in un processo distinto."""
    engine, checker, seed, count, folder = sys.argv[1:]
    work, rng = Path(folder), random.Random(int(seed))
    work.mkdir(parents=True, exist_ok=True)
    cases = [generate(rng) for _ in range(int(count))]
    source, proofs = work / "forms.tex", work / "forms.ck"
    source.write_text("\\begin{enumerate}\n" + "".join(f"\\item $\\displaystyle {s}$\n" for s, *_ in cases)
                      + "\\end{enumerate}\n")
    run = subprocess.run([engine, "--certificates", str(proofs), str(source)], capture_output=True, text=True)
    (work / "forms.log").write_text(run.stdout + run.stderr)
    results = re.findall(r"^ *\d+\. (PROVED|FALSE)", run.stdout, re.M)
    records = re.findall(r"certificate independent-forms\n.*?\nend\n", proofs.read_text(), re.S)
    if run.returncode < 0 or len(cases) != len(results) or len(cases) != len(records):
        raise SystemExit(f"Incomplete run for {source}")
    changed = [check(seed, i, p, s, c) for i, (p, s, c) in enumerate(zip(records, results, cases), 1)]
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
          f"{sum(5**len(c[1]) for c in cases)} Gaussian checks, {2*len(cases)} alterations refused")


if __name__ == "__main__":
    main()
