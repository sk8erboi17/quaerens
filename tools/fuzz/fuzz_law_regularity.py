"""Verifica immagini affini di leggi indipendenti e mutazioni dei testimoni.
Uso: python3 -I tools/fuzz/fuzz_law_regularity.py motore checker seme numero cartella
"""
from fractions import Fraction
from pathlib import Path
import random
import re
import subprocess
import sys


def generate(rng):
    """Si scelgono i termini prima di valutare la dipendenza da ciascun ingresso."""
    laws = rng.sample("ABCDEFGHKLM", rng.randint(1, 5))
    variables = rng.sample("PQRSTUVXYZ", rng.randint(1, 8))
    bindings = {x: rng.choice(laws) for x in variables}
    classes = {f: rng.randrange(3) for f in laws}
    target = rng.choice((1, 2))
    names = ("", "Atomless", "AbsolutelyContinuous")
    given = [rf"{f}\in\operatorname{{{names[k]}}}" for f, k in classes.items() if k]
    conditions = ("(" + r"\land ".join(given) + r")\implies ") if given else ""
    terms = []
    for x in variables:
        a, b = rng.randint(1, 19), rng.randint(1, 13)
        terms.append((a, x, b))
        if rng.randrange(3):
            terms.append((-a, x, b))
        if rng.randrange(2):
            terms.append((-rng.randint(1, 19), x, rng.randint(1, 13)))
    rng.shuffle(terms)
    constant = rng.randint(1, 11)
    expr = str(constant) + "".join(f"{n:+d}{x}/{d}" for n, x, d in terms)
    bound = ",".join(rf"{x}\sim {f}" for x, f in bindings.items())
    statement = (rf"\forall {','.join(laws)}\in\operatorname{{CDF}}\ ({conditions}"
                 rf"\operatorname{{IndependentLaw}}_{{{bound}}}({expr})\in\operatorname{{{names[target]}}})")

    def evaluate(point):
        return constant + sum(Fraction(n, d) * point[x] for n, x, d in terms)

    point = {x: Fraction(rng.randint(-8, 8), rng.randint(1, 8)) for x in variables}
    active = {x for x in variables if evaluate(point) != evaluate({**point, x: point[x] + 1})}
    return statement, classes, bindings, active, target


def witness(seed, index, proof, status, case):
    """Controlla il testimone rispetto alle coordinate che cambiano l'immagine."""
    statement, classes, bindings, active, target = case
    pivots = {x for x in active if classes[bindings[x]] >= target}
    truth = "true" if pivots else "false"
    if bool(pivots) != (status == "PROVED") or f"\nresult {truth}\n" not in proof:
        raise SystemExit(f"BUG {seed} item {index}: {status} for {statement}")
    if (r"\displaystyle " + statement).encode().hex() not in proof:
        raise SystemExit(f"BUG {seed} item {index}: different source")
    if pivots:
        row = re.search(r"\ncoordinate ([A-Z])\n", proof)
        if not row or row[1] not in pivots:
            raise SystemExit(f"BUG {seed} item {index}: invalid active coordinate")
        return proof.replace("coordinate " + row[1], "coordinate W")
    model = dict(re.findall(r"^law ([A-Z]) (point|series|uniform)$", proof, re.M))
    rank = {"point": 0, "series": 1, "uniform": 2}
    if model.keys() != classes.keys() or any(rank[model[f]] < k for f, k in classes.items()):
        raise SystemExit(f"BUG {seed} item {index}: counterexample violates the premises")
    row = re.search(r"\nradix (\d+)\n", proof)
    digits = sum(model[bindings[x]] == "series" for x in active)
    if (not row or int(row[1]) <= max(2, 2**digits)
            or any(rank[model[bindings[x]]] >= target for x in active)):
        raise SystemExit(f"BUG {seed} item {index}: wrong support or radix")
    return proof.replace("radix " + row[1], "radix 1")


def main():
    """Si ripetono i controlli con il solo verificatore in un processo distinto."""
    engine, checker, seed, count, folder = sys.argv[1:]
    work, rng = Path(folder), random.Random(int(seed))
    work.mkdir(parents=True, exist_ok=True)
    cases = [generate(rng) for _ in range(int(count))]
    source, proofs = work / "laws.tex", work / "laws.ck"
    source.write_text("\\begin{enumerate}\n" + "".join(f"\\item $\\displaystyle {s}$\n" for s, *_ in cases)
                      + "\\end{enumerate}\n")
    run = subprocess.run([engine, "--certificates", str(proofs), str(source)], capture_output=True, text=True)
    (work / "laws.log").write_text(run.stdout + run.stderr)
    results = re.findall(r"^ *\d+\. (PROVED|FALSE)", run.stdout, re.M)
    records = re.findall(r"certificate independent-law\n.*?\nend\n", proofs.read_text(), re.S)
    if run.returncode < 0 or len(cases) != len(results) or len(cases) != len(records):
        raise SystemExit(f"Incomplete run for {source}")
    changed = [witness(seed, i, p, s, c) for i, (p, s, c) in enumerate(zip(records, results, cases), 1)]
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
          f"{2*len(cases)} alterations refused")


if __name__ == "__main__":
    main()
