"""Verifica somme di parti intere con un limite globale dato dagli errori di arrotondamento.

Uso: python3 -I fuzz_periodic_floors.py MOTORE CHECKER SEME NUMERO CARTELLA [--sparse]
"""

import argparse
from fractions import Fraction
from math import ceil, floor
from pathlib import Path
import random
import re
import subprocess


def tex(q):
    return str(q.numerator) if q.denominator == 1 else rf"\frac{{{q.numerator}}}{{{q.denominator}}}"


def preimage(terms, slope, target, integers):
    """Ogni parte intera differisce dall'argomento per meno di uno.
    La pendenza totale non nulla limita tutti gli zeri a un intervallo
    finito. Si cercano direttamente in tale intervallo, senza periodicità.
    """
    trend = slope + sum(w*a for w, a, _ in terms)
    intercept = sum(w*b for w, _, b in terms)
    error = sum(abs(w) for w, _, _ in terms)
    near = (target - intercept) / trend
    radius = error / abs(trend)
    lo, hi = floor(near-radius)-1, ceil(near+radius)+1

    def value(x):
        return slope*x + sum(w*floor(a*x+b) for w, a, b in terms)

    if integers:
        return any(value(x) == target for x in range(lo, hi+1))
    cuts = {Fraction(lo), Fraction(hi)}
    for _, a, b in terms:
        low, high = sorted((a*lo+b, a*hi+b))
        cuts.update((k-b)/a for k in range(ceil(low), floor(high)+1))
    cuts = sorted(cuts)
    if any(value(x) == target for x in cuts):
        return True
    for low, high in zip(cuts, cuts[1:]):
        x = (low+high)/2
        y = value(x)
        if y == target or (slope and low < x+(target-y)/slope < high):
            return True
    return False


def generate(rng, index, sparse):
    denominators = (1000000007, 1000000009, 1000000033, 1000000087) if sparse else (1, 2, 3, 4)
    terms = [(rng.choice([-3, -2, -1, 1, 2, 3]),
              Fraction(rng.choice([-3, -2, -1, 1, 2, 3]), rng.randrange(1, 5)),
              Fraction(rng.randrange(-4, 5), rng.choice(denominators)))
             for _ in range(rng.randrange(2, 5))]
    slope = Fraction(rng.choice([0, 0, 0, 1, -2]), rng.choice([1, 2, 3]))
    if slope + sum(w*a for w, a, _ in terms) == 0:
        slope += 1
    target = Fraction(rng.randrange(-20, 21), rng.choice([1, 1, 2, 3]))
    integers = bool(index % 2) and not sparse
    has_root = preimage(terms, slope, target, integers)
    letter = rng.choice("xnty")
    domain = r"\mathbb{Z}" if integers else r"\mathbb{R}"
    expression = "+".join(
        rf"({w})\lfloor ({tex(a)}){letter}+({tex(b)})\rfloor" for w, a, b in terms)
    expression += f"+({tex(slope)}){letter}"
    binder = rf"{letter}\in{domain}"
    if index % 4 < 2 and not has_root:
        result = domain if index % 2 else r"\varnothing"
        relation = r"\ne" if index % 2 else "="
        return rf"\displaystyle \{{{binder}\mid {expression}{relation}{tex(target)}\}}", result
    exists = bool(index % 3)
    quantifier = r"\exists" if exists else r"\forall"
    relation = "=" if exists else r"\ne"
    truth = has_root if exists else not has_root
    return rf"\displaystyle {quantifier} {binder}\ ({expression}{relation}{tex(target)})", "true" if truth else "false"


def call(args, work, name):
    process = subprocess.run(args, cwd=work, text=True, capture_output=True)
    (work/name).write_text(process.stdout+process.stderr)
    if process.returncode < 0 or "runtime error:" in process.stderr or "AddressSanitizer:" in process.stderr:
        raise SystemExit(f"BUG: process failure in {name}")
    return process.stdout


def exercise(engine, checker, seed, count, work, sparse):
    work.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)
    cases = [generate(rng, j, sparse) for j in range(count)]
    document, certificate = work/"floors.tex", work/"floors.cert"
    document.write_text("\\begin{enumerate}\n"+"".join("\\item $"+q+"$\n" for q, _ in cases)+"\\end{enumerate}\n")
    output = call([engine, "--certificates", certificate, document], work, "engine.log")
    rows = re.findall(r"^\s*\d+\. (PROVED|FALSE|SOLVED|NOT PROVED|UNSUPPORTED)([^\n]*)", output, re.M)
    if len(rows) != count:
        raise SystemExit("GAP: incomplete list of floor results")
    for j, ((query, answer), (got, detail)) in enumerate(zip(cases, rows), 1):
        want = {"true": "PROVED", "false": "FALSE"}.get(answer, "SOLVED")
        if got in ("NOT PROVED", "UNSUPPORTED") or "certificate checked" not in detail:
            raise SystemExit(f"GAP {j}: {got} for {query}")
        if got != want or (got == "SOLVED" and not detail.endswith(": "+answer)):
            raise SystemExit(f"BUG {j}: expected {answer}, got {got} {detail} for {query}")
    frames = re.findall(r"(?ms)^certificate .*?^end$", certificate.read_text())
    if len(frames) != count:
        raise SystemExit("GAP: missing certificates")
    mutants = []
    dropped_cuts = []
    for (query, answer), frame in zip(cases, frames):
        if not frame.startswith("certificate floor-cells\n"):
            continue
        if f"source {len(query)} {query.encode().hex()}\n" not in frame or f"result {answer}\n" not in frame:
            raise SystemExit(f"BUG: lost query or outcome in {query}")
        # Per una conclusione opposta che richiede un testimone si propone
        # lo zero: l'oracolo ha escluso ogni testimone di quel segno.
        opposite = {"true": "false", "false": "true", r"\varnothing":
                    (r"\mathbb{Z}" if r"\mathbb{Z}" in query else r"\mathbb{R}")}.get(answer, r"\varnothing")
        needs = (opposite == "true" and r"\exists" in query) or (opposite == "false" and r"\forall" in query)
        mutant = re.sub(r"(?m)^witness .+\n", "", frame).replace(f"result {answer}\n",
                    f"result {opposite}\n"+("witness 0\n" if needs else ""))
        mutants.append(mutant)
        if sparse:
            cuts = re.search(r"(?m)^cuts (\d+)\ncut .+\n", frame)
            if cuts and frame.startswith("certificate floor-cells\nversion 2\n"):
                dropped_cuts.append(frame[:cuts.start()]+f"cuts {int(cuts[1])-1}\n"+frame[cuts.end():])
    if not mutants:
        raise SystemExit("GAP: no periodic floor certificates exercised")
    bad = work/"wrong.cert"
    bad.write_text("\n\n".join(mutants)+"\n")
    runs = [(certificate, "ACCEPTED", count), (bad, "REJECTED", len(mutants))]
    if sparse:
        if not dropped_cuts:
            raise SystemExit("GAP: no sparse periodic floor partitions exercised")
        hole = work/"missing-cut.cert"
        hole.write_text("\n\n".join(dropped_cuts)+"\n")
        runs.append((hole, "REJECTED", len(dropped_cuts)))
    for path, want, number in runs:
        output = call([checker, path], work, path.stem+"-checker.log")
        if len(re.findall(r"^\s*\d+\. "+want+r"\b", output, re.M)) != number:
            raise SystemExit(f"BUG: expected {number} {want} responses in {path.name}")
    print(f"Seed {seed}: {count} verified floor queries, {len(mutants)} rejected verdict inversions, "
          f"{len(dropped_cuts)} rejected partitions with a missing cut")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("engine", type=Path)
    parser.add_argument("checker", type=Path)
    parser.add_argument("seed", type=int)
    parser.add_argument("count", type=int)
    parser.add_argument("work", type=Path)
    parser.add_argument("--sparse", action="store_true")
    args = parser.parse_args()
    exercise(args.engine.resolve(), args.checker.resolve(), args.seed, args.count, args.work.resolve(), args.sparse)
