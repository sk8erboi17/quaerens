"""Prove su prodotti di ripartizioni e salti ai bordi.

Uso: python3 -I fuzz_cdf_order.py <motore> <checker> <seme> <numero> <cartella>

L'oracolo applica l'identità telescopica del prodotto direttamente
alle masse di leggi discrete scelte a caso. Le varianti errate omettono
un bordo o un limite sinistro: con tutte le masse nel bordo superiore
lo scarto è noto. Il controllo dei controesempi legge dal certificato
i punti di massa realmente trovati, che possono anche essere diversi.
"""
import math
import random
import re
import subprocess
import sys
from fractions import Fraction
from pathlib import Path


def generate(rng):
    """Il fattore integrato per primo riceve l'intero contributo dei pareggi."""
    laws = rng.sample("ABCDEFGHKLMNPQRSTUVWXYZ", rng.randint(2, 4))
    a, b = rng.sample("abcdghjklmnprstuvw", 2)
    order = rng.sample(laws, len(laws))
    error = rng.choice(("none", "none", "omit", "extra"))
    components, rows = [], []
    for k, last in enumerate(order):
        rest = [label for label in order if label != last]
        rng.shuffle(rest)
        left = set(order[:k])
        if error == "extra" and k == 1:
            left.clear()
        open_end = error == "omit" and k == 0
        edge = ")" if open_end else "]"
        if len(left) == len(rest) and rng.randrange(2):
            op = "LeftStieltjes"
            args = rest.copy()
        else:
            op = "Stieltjes"
            args = [rf"\operatorname{{Left}}({f})" if f in left else f for f in rest]
        args.append(last)
        components.append(rf"\operatorname{{{op}}}_{{({a},{b}{edge}}}({','.join(args)})")
        rows.append((last, rest, left, open_end))
    rng.shuffle(components)
    lhs = "+".join(components)
    rhs = "".join(f"{f}({b})" for f in laws) + "-" + "".join(f"{f}({a})" for f in reversed(laws))
    claim = (rf"\forall {','.join(laws)}\in\operatorname{{CDF}}\ \forall {a},{b}\in\mathbb{{R}}\ "
             rf"({a}<{b}\implies {lhs}={rhs})")
    return claim, laws, rows, error


def discrepancy(laws, rows, weights, a, b):
    """Somma di Riemann-Stieltjes esatta eseguita direttamente sulle masse."""
    def value(f, t, left=False):
        return sum(mass for x, mass in weights[f].items() if x < t or (not left and x == t))

    rhs = math.prod(value(f, b) for f in laws) - math.prod(value(f, a) for f in laws)
    total = 0
    for last, rest, left, open_end in rows:
        for t, mass in weights[last].items():
            if a < t < b or (t == b and not open_end):
                total += mass * math.prod(value(f, t, f in left) for f in rest)
    return total - rhs


def reference(case, rng):
    """Per ogni formula tre insiemi di masse razionali e l'atomo di frontiera."""
    _, laws, rows, error = case
    atom = {f: {1: 1} for f in laws}
    assert discrepancy(laws, rows, atom, 0, 1) == {"none": 0, "omit": -1, "extra": 1}[error]
    for _ in range(3):
        weights = {}
        for f in laws:
            raw = {x: rng.randint(1, 25) for x in range(-4, 5)}
            weights[f] = {x: Fraction(w, sum(raw.values())) for x, w in raw.items()}
        a, b = sorted(rng.sample(range(-3, 4), 2))
        gap = discrepancy(laws, rows, weights, a, b)
        if (error == "none") != (gap == 0):
            raise SystemExit("Internal error in the discrete reference calculation")


def main():
    """Si cambia un dato del certificato senza cambiare la sorgente."""
    engine, checker, seed, count, folder = sys.argv[1:]
    work, rng = Path(folder), random.Random(int(seed))
    work.mkdir(parents=True, exist_ok=True)
    cases = [generate(rng) for _ in range(int(count))]
    for case in cases:
        reference(case, rng)
    source, proofs = work / "cdf.tex", work / "cdf.ck"
    source.write_text("\\begin{enumerate}\n" + "".join(f"\\item $\\displaystyle {s}$\n" for s, *_ in cases)
                      + "\\end{enumerate}\n")
    run = subprocess.run([engine, "--certificates", str(proofs), str(source)], capture_output=True, text=True)
    (work / "cdf.log").write_text(run.stdout + run.stderr)
    results = re.findall(r"^ *\d+\. (PROVED|FALSE)", run.stdout, re.M)
    records = re.findall(r"certificate cdf-order\n.*?\nend\n", proofs.read_text(), re.S)
    if run.returncode < 0 or len(cases) != len(results) or len(cases) != len(records):
        raise SystemExit(f"Incomplete run for seed {seed}: {len(records)}/{len(cases)} records")
    changed, toggled = [], []
    for i, ((statement, laws, rows, error), result, proof) in enumerate(zip(cases, results, records)):
        truth = error == "none"
        expected = "true" if truth else "false"
        if truth != (result == "PROVED") or f"\nresult {expected}\n" not in proof or (r"\displaystyle " + statement).encode().hex() not in proof:
            raise SystemExit(f"BUG {seed} item {i+1}: {result} for {statement}")
        if truth:
            changed.append(re.sub(r"\ncells (\d+)\n", lambda m: f"\ncells {int(m[1])+1}\n", proof))
        else:
            row = re.search(r"\nranks ([\d ]+)\n", proof)
            if not row:
                raise SystemExit(f"BUG {seed} item {i+1}: missing point masses")
            a, b, *masses = [int(x) for x in row[1].split()]
            weights = {f: {t: 1} for f, t in zip(laws, masses)}
            if a >= b or len(masses) != len(laws) or not discrepancy(laws, rows, weights, a, b):
                raise SystemExit(f"BUG {seed} item {i+1}: invalid point masses")
            changed.append(proof.replace(f"\nranks {a} {b} ", f"\nranks {b} {a} "))
        toggled.append(proof.replace("result " + expected, "result " + ("false" if truth else "true")))
    for name, stream in (("original", records), ("changed", changed), ("toggled", toggled)):
        path = work / f"{name}.ck"
        path.write_text("".join(stream))
        out = subprocess.run([checker, str(path)], text=True, capture_output=True)
        (work / f"{name}.log").write_text(out.stdout + out.stderr)
        verdicts = re.findall(r"^ *(\d+)\. (\w+)", out.stdout, re.M)
        if out.returncode < 0 or len(verdicts) != len(cases):
            raise SystemExit(f"Incomplete checker run for {path}")
        for i, (number, verdict) in enumerate(verdicts):
            if int(number) != i+1 or (verdict == "ACCEPTED") != (name == "original"):
                raise SystemExit(f"BUG {path} item {i+1}: {verdict}")
    positive = results.count("PROVED")
    print(f"seed {seed}: {positive} proved, {len(cases)-positive} refuted, "
          f"{4*len(cases)} discrete comparisons, {2*len(cases)} alterations refused")


if __name__ == "__main__":
    main()
