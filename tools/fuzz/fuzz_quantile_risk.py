"""Confronti di rischi con oracolo su distribuzioni a tre punti.
Uso: python3 -I tools/fuzz/fuzz_quantile_risk.py motore checker seme numero cartella
"""
from fractions import Fraction
from itertools import product
from pathlib import Path
import random
import re
import subprocess
import sys


def generate(rng):
    """I livelli e i pesi delle perdite hanno denominatore comune."""
    names = rng.sample("abdfghjklmnprstuvxyz", 3)
    m, a, b = names
    f = rng.choice("ABCDEFGH")
    d = rng.randint(2, 7)
    lo = hi = rng.randrange(d+1)
    if rng.randrange(3) == 0:
        lo, hi = sorted((lo, rng.randrange(d+1)))
    band = str(Fraction(lo, d)) if hi == lo else f"[{Fraction(lo,d)},{Fraction(hi,d)}]"
    orientation = rng.choice((r"\le", r"\ge"))
    relation = rng.choice((r"\le", r"\le", r"\le", r"\ge", "="))
    lhs = [(1, rng.choice((None, lo, hi, rng.randrange(d+1))))]
    rhs = [(2, lhs[0][1])]
    if rng.randrange(3) == 0:
        (lhs if rng.randrange(2) else rhs).append((rng.randrange(3), rng.randrange(d+1)))

    def render(side):
        return "+".join((rf"\operatorname{{AbsoluteRisk}}_{{{f}}}({names[j]})" if k is None else
                         rf"\operatorname{{QuantileRisk}}_{{{f},{Fraction(k,d)}}}({names[j]})")
                        for j, k in side)

    claim = (rf"\forall {f}\in\operatorname{{CDF}}\ \forall {','.join(names)}\in\mathbb{{R}}\ "
             rf"(({m}\in\operatorname{{Quantile}}_{{{band}}}({f})\land {m}{orientation} {a}\land "
             rf"{a}{orientation} {b})\implies {render(lhs)}{relation}{render(rhs)})")
    return claim, d, lo, hi, orientation, relation, lhs, rhs


def violates(case, decisions, support, counts):
    """Valuta la deviazione assoluta o asimmetrica sui valori originali."""
    _, d, lo, hi, orientation, relation, lhs, rhs = case
    m, a, b = decisions
    if not (m <= a <= b if orientation == r"\le" else m >= a >= b):
        return False
    if sum(c for t, c in zip(support, counts) if t <= m) < lo:
        return False
    if sum(c for t, c in zip(support, counts) if t < m) > hi:
        return False

    def loss(side):
        total = 0
        for j, k in side:
            for t, c in zip(support, counts):
                diff = t-decisions[j]
                total += abs(diff)*c*(d if k is None else k if diff > 0 else d-k)
        return total

    left, right = loss(lhs), loss(rhs)
    return {r"\le": left > right, r"\ge": left < right, "=": left != right}[relation]


def check(seed, i, proof, status, case):
    """I controesempi vengono valutati senza usare il metodo dei tagli."""
    statement, d = case[:2]
    truth = status == "PROVED"
    result = "true" if truth else "false"
    if (r"\displaystyle " + statement).encode().hex() not in proof or f"\nresult {result}\n" not in proof:
        raise SystemExit(f"BUG {seed} item {i}: inconsistent source or verdict")
    support = (-2, 0, 3)
    failures = sum(violates(case, decisions, support, (a, b, d-a-b))
                   for decisions in product(support, repeat=3) for a in range(d+1) for b in range(d+1-a))
    if truth == bool(failures):
        raise SystemExit(f"BUG {seed} item {i}: {status} with {failures} atomic counterexamples")
    if truth:
        return re.sub(r"\ncells (\d+)\n", lambda m: f"\ncells {int(m[1])+1}\n", proof)
    raw = re.sub(r"\(/ (-?\d+) (\d+)\)", r"\1/\2", proof)
    row = re.search(r"\nmask (\d+)\nmass (\S+)\n", raw)
    if not row:
        raise SystemExit(f"BUG {seed} item {i}: missing risk model")
    mask, p = int(row[1]), Fraction(row[2])
    decisions = [(mask >> j) & 1 for j in range(3)]
    if not 0 <= p <= 1 or mask >= 8 or not violates(case, decisions, (0, 1), (d*p, d*(1-p))):
        raise SystemExit(f"BUG {seed} item {i}: invalid risk model")
    return re.sub(r"\nmass [^\n]+", "\nmass -1", proof)


def main():
    """Si ripetono i controlli con il solo verificatore in un processo distinto."""
    engine, checker, seed, count, folder = sys.argv[1:]
    work, rng = Path(folder), random.Random(int(seed))
    work.mkdir(parents=True, exist_ok=True)
    cases = [generate(rng) for _ in range(int(count))]
    source, proofs = work / "risks.tex", work / "risks.ck"
    source.write_text("\\begin{enumerate}\n" + "".join(f"\\item $\\displaystyle {s}$\n" for s, *_ in cases)
                      + "\\end{enumerate}\n")
    run = subprocess.run([engine, "--certificates", str(proofs), str(source)], capture_output=True, text=True)
    (work / "risks.log").write_text(run.stdout + run.stderr)
    results = re.findall(r"^ *\d+\. (PROVED|FALSE)", run.stdout, re.M)
    records = re.findall(r"certificate risk-cuts\n.*?\nend\n", proofs.read_text(), re.S)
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
          f"{sum(27*(d+1)*(d+2)//2 for _, d, *_ in cases)} atomic checks, {2*len(cases)} alterations refused")


if __name__ == "__main__":
    main()
