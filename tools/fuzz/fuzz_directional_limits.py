#!/usr/bin/env python3
"""Confronta limiti di quozienti quadratici con l'identità delle forme.

Uso: python3 -I fuzz_directional_limits.py MOTORE CHECKER SEME NUMERO CARTELLA
"""

import argparse
from fractions import Fraction
from pathlib import Path
import random
import re
import subprocess


def sample(rng, index):
    """Il limite di due forme quadratiche omogenee, con denominatore
    definito positivo, esiste esattamente quando sono proporzionali.
    Infatti il quoziente è costante su ogni semiretta: un limite comune
    impone l'identità dei coefficienti, anche di quelli misti.
    """
    dimension = rng.randrange(3, 10)
    names = rng.sample("abcdfghijklmnpqrstuvwxyz", dimension)
    origin = [rng.randrange(-3, 4) for _ in names]
    shifted = [f"({letter}{-a:+d})" for letter, a in zip(names, origin)]
    weights = [rng.randrange(1, 6) for _ in names]
    scale = rng.randrange(1, 6)
    diagonal = [scale * v for v in weights]
    family = index % 4
    i, j = rng.sample(range(dimension), 2)
    cross = 0
    if family in (1, 3):
        diagonal[i] += rng.choice((-2, -1, 1, 2))
    if family in (2, 3):
        cross = rng.choice((-3, -2, -1, 1, 2, 3))

    def form(coefficients):
        return "+".join(f"({a}){x}^2" for a, x in zip(coefficients, shifted))

    numerator = form(diagonal)
    if cross:
        numerator += f"+({cross}){shifted[i]}{shifted[j]}"
    ratio = rf"\frac{{{numerator}}}{{{form(weights)}}}"
    point = ",".join(str(a) for a in origin)
    source = rf"\nexists\lim_{{({','.join(names)})\to({point})}}{ratio}"
    ratios = {Fraction(a, b) for a, b in zip(diagonal, weights)}
    return source, bool(cross or len(ratios) != 1)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("engine", type=Path)
    parser.add_argument("checker", type=Path)
    parser.add_argument("seed", type=int)
    parser.add_argument("count", type=int)
    parser.add_argument("work", type=Path)
    args = parser.parse_args()
    repository = Path(__file__).resolve().parents[2]
    work = args.work.resolve()
    if args.count < 1 or repository == work or repository in work.parents:
        parser.error("use a positive count and a work directory outside the repository")
    work.mkdir(parents=True, exist_ok=True)
    rng = random.Random(args.seed)
    batch = [sample(rng, j) for j in range(args.count)]
    tex = work / "cases.tex"
    proofs = work / "cases.cert"
    tex.write_text("\\begin{enumerate}\n" + "".join(
        "\\item $\\displaystyle " + formula + "$\n" for formula, _ in batch
    ) + "\\end{enumerate}\n")
    job = subprocess.run([args.engine.resolve(), "--certificates", proofs, tex], cwd=work, text=True, capture_output=True)
    (work / "engine.log").write_text(job.stdout + job.stderr)
    rows = re.findall(r"^\s*(\d+)\. (NOT PROVED|UNSUPPORTED|PROVED|FALSE|SOLVED)([^\n]*)", job.stdout, re.M)
    if len(rows) != len(batch):
        raise SystemExit(f"Incomplete run: {len(rows)} of {len(batch)} statements")
    gaps = 0
    squeezed = 0
    for i, ((_, truth), (number, outcome, detail)) in enumerate(zip(batch, rows), 1):
        if int(number) != i or (outcome == "PROVED" and not truth) or (outcome == "FALSE" and truth):
            raise SystemExit(f"BUG {i}: expected nonexistence {truth}, got {outcome}")
        if truth and (outcome != "PROVED" or "certificate checked" not in detail):
            print(f"GAP {i}: no checked nonexistence proof")
            gaps += 1
        if not truth and outcome == "FALSE" and "certificate checked" in detail:
            squeezed += 1
    entries = proofs.read_text()
    frames = re.findall(r"^certificate limit-rays\n.*?^end\n", entries, re.M | re.S)
    estimates = re.findall(r"^certificate limit-squeeze\nversion 2\n.*?^end\n", entries, re.M | re.S)
    if len(estimates) != squeezed:
        raise SystemExit(f"Expected {squeezed} source-bound estimates, got {len(estimates)}")
    expected = sum(truth for _, truth in batch)
    if len(frames) != expected:
        raise SystemExit(f"Expected {expected} directional certificates, got {len(frames)}")
    forged = []
    for frame in frames:
        rays = re.findall(r"^ray [^\n]+", frame, re.M)
        if len(rays) != 2:
            raise SystemExit("Missing directional witness")
        forged.append(frame.replace(rays[1] + "\nend", rays[0] + "\nend"))
    bad = work / "same-rays.cert"
    bad.write_text("\n".join(forged))
    for file, verdict, total in ((proofs, "ACCEPTED", expected + squeezed), (bad, "REJECTED", expected)):
        result = subprocess.run([args.checker.resolve(), file], cwd=work, text=True, capture_output=True)
        (work / (file.stem + "-replay.log")).write_text(result.stdout + result.stderr)
        checked = len(re.findall(rf"^\s*\d+\. {verdict}\b", result.stdout, re.M))
        if checked != total:
            raise SystemExit(f"BUG: expected {total} {verdict}, got {checked}")
    print(f"Seed {args.seed}: {len(batch)} limit requests, {expected} checked witnesses, "
          f"{squeezed} checked estimates, {len(forged)} rejected mutations, {gaps} gaps")
    return int(bool(gaps))


if __name__ == "__main__":
    raise SystemExit(main())
