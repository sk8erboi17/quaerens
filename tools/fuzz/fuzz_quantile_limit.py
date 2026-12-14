"""Selezioni quantiliche, successioni costanti e soglie alterate.
Uso: python3 -I tools/fuzz/fuzz_quantile_limit.py motore checker seme numero cartella
"""
from fractions import Fraction
from pathlib import Path
import random
import re
import subprocess
import sys


def generate(rng):
    """Tutte le soglie appartengono alla medesima griglia finita di livelli."""
    f, g = rng.sample("ABCDEFGHIJK", 2)
    m, t = rng.sample("abdfghjklmnpqrstuvxyz", 2)
    d = rng.randint(2, 15)
    levels = []
    for _ in range(rng.randint(2, 5)):
        u = rng.randrange(d+1)
        v = u if rng.randrange(3) == 0 else rng.randrange(d+1)
        levels.append((Fraction(min(u,v),d), Fraction(max(u,v),d)))

    def band(bounds):
        a, b = bounds
        return str(a) if a == b else f"[{a},{b}]"

    guards = "".join(rf"\land\operatorname{{QuantileSelection}}_{{{band(pair)}}}({m},{f})"
                     for pair in levels[:-1])
    claim = (rf"\forall {f}\in\operatorname{{CDFSequence}}\ \forall {g}\in\operatorname{{CDF}}\ "
             rf"\forall {m}\in\operatorname{{RealSequence}}\ \forall {t}\in\mathbb{{R}}\ "
             rf"((\operatorname{{ConvergesWeakly}}({f},{g})\land {t}\in\operatorname{{Cluster}}({m})"
             rf"{guards})\implies {t}\in\operatorname{{Quantile}}_{{{band(levels[-1])}}}({g}))")
    return claim, d, levels


def counterexample(levels, masses):
    """Intersezione diretta degli intervalli di livelli alla selezione zero."""
    a, b, c = masses
    if not min(masses) >= 0 or a+b+c != 1:
        return False
    matches = [max(a, u) <= min(a+b, v) for u, v in levels]
    return all(matches[:-1]) and not matches[-1]


def check(seed, i, proof, status, case):
    """Si enumerano tutte le ripartizioni delle d unità su -1,0,1.
    Basta la griglia delle soglie per individuare una violazione:
    ciascuna condizione dipende solo dall'ordine di due somme
    parziali rispetto ai punti di griglia. Per violare la soglia
    superiore si arrotondano entrambe per eccesso. Per violare
    quella inferiore si arrotondano entrambe per difetto.
    """
    statement, d, levels = case
    if (r"\displaystyle " + statement).encode().hex() not in proof:
        raise SystemExit(f"BUG {seed} item {i}: different source")
    truth = status == "PROVED"
    result = "true" if truth else "false"
    if f"\nresult {result}\n" not in proof:
        raise SystemExit(f"BUG {seed} item {i}: inconsistent verdict")
    failures = sum(counterexample(levels, tuple(Fraction(t, d) for t in (a, b, d-a-b)))
                   for a in range(d+1) for b in range(d+1-a))
    if truth == bool(failures):
        raise SystemExit(f"BUG {seed} item {i}: {status} with {failures} atomic counterexamples")
    if truth:
        return re.sub(r"\ntails [^\n]+", "\ntails -1 0", proof)
    raw = re.sub(r"\(/ (-?\d+) (\d+)\)", r"\1/\2", proof)
    row = re.search(r"\nmasses (\S+) (\S+) (\S+)\n", raw)
    if not row or not counterexample(levels, tuple(map(Fraction, row.groups()))):
        raise SystemExit(f"BUG {seed} item {i}: wrong masses")
    return re.sub(r"\nmasses [^\n]+", "\nmasses 0 1 0", proof)


def main():
    """Si ripetono i controlli con il solo verificatore in un processo distinto."""
    engine, checker, seed, count, folder = sys.argv[1:]
    work, rng = Path(folder), random.Random(int(seed))
    work.mkdir(parents=True, exist_ok=True)
    cases = [generate(rng) for _ in range(int(count))]
    source, proofs = work / "limits.tex", work / "limits.ck"
    source.write_text("\\begin{enumerate}\n" + "".join(f"\\item $\\displaystyle {s}$\n" for s, *_ in cases)
                      + "\\end{enumerate}\n")
    run = subprocess.run([engine, "--certificates", str(proofs), str(source)], capture_output=True, text=True)
    (work / "limits.log").write_text(run.stdout + run.stderr)
    results = re.findall(r"^ *\d+\. (PROVED|FALSE)", run.stdout, re.M)
    records = re.findall(r"certificate quantile-limit\n.*?\nend\n", proofs.read_text(), re.S)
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
          f"{sum((d+1)*(d+2)//2 for _, d, _ in cases)} atomic checks, {2*len(cases)} alterations refused")


if __name__ == "__main__":
    main()
