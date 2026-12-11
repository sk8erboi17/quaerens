#!/usr/bin/env python3
"""Verifica confronti razionali vicino ai passaggi di rappresentazione.

Uso: python3 -I fuzz_integer_literals.py MOTORE CHECKER SEME NUMERO CARTELLA
"""

import argparse
from fractions import Fraction
from pathlib import Path
import random
import re
import subprocess


def cases(rng, count):
    """Le potenze di due individuano scale, senza assumere la capacità del motore."""
    for j in range(count):
        exponent = rng.choice((15, 31, 32, 52, 62, 63, 64, 95, 127, 128, 191))
        a = rng.choice((-1, 1)) * (2**exponent + rng.randrange(-18, 19))
        d = rng.randrange(1, 15)
        k = rng.randrange(1, 8)
        b = a*k + rng.randrange(-2, 3)
        e = d*k
        left, right = Fraction(a, d), Fraction(b, e)
        symbol, result = [("<", left < right), (">", left > right),
                          (r"\le", left <= right), (r"\ge", left >= right)][j % 4]
        yield rf"\frac{{{a}}}{{{d}}}{symbol}\frac{{{b}}}{{{e}}}", result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("engine", type=Path)
    parser.add_argument("checker", type=Path)
    parser.add_argument("seed", type=int)
    parser.add_argument("count", type=int)
    parser.add_argument("work", type=Path)
    args = parser.parse_args()
    work = args.work.resolve()
    repo = Path(__file__).resolve().parents[2]
    if args.count < 1 or work == repo or repo in work.parents:
        parser.error("use a positive count and a work directory outside the repository")
    work.mkdir(parents=True, exist_ok=True)
    data = list(cases(random.Random(args.seed), args.count))
    source, certificate = work / "cases.tex", work / "cases.cert"
    source.write_text("\\begin{enumerate}\n" + "".join(
        "\\item $\\displaystyle " + formula + "$\n" for formula, _ in data
    ) + "\\end{enumerate}\n")
    run = subprocess.run([args.engine.resolve(), "--certificates", certificate, source],
                         cwd=work, capture_output=True, text=True)
    (work / "engine.log").write_text(run.stdout + run.stderr)
    rows = re.findall(r"^\s*(\d+)\. (NOT PROVED|UNSUPPORTED|PROVED|FALSE|SOLVED)([^\n]*)", run.stdout, re.M)
    if len(rows) != len(data):
        raise SystemExit(f"Incomplete output: {len(rows)} of {len(data)} cases")
    for j, ((_, truth), (index, verdict, detail)) in enumerate(zip(data, rows), 1):
        want = "PROVED" if truth else "FALSE"
        if str(j) != index or verdict != want or "certificate checked" not in detail:
            tag = "BUG" if verdict in ("PROVED", "FALSE") and verdict != want else "GAP"
            raise SystemExit(f"{tag} {j}: expected {want} with a certificate, got {verdict}{detail}")
    replay = subprocess.run([args.checker.resolve(), certificate], cwd=work, text=True, capture_output=True)
    accepted = len(re.findall(r"^\s*\d+\. ACCEPTED$", replay.stdout, re.M))
    (work / "checker.log").write_text(replay.stdout + replay.stderr)
    if accepted != len(data) or replay.returncode:
        raise SystemExit(f"Standalone checked {accepted} certificates, expected {len(data)}")
    print(f"Seed {args.seed}: {accepted} exact comparisons and accepted certificates")


if __name__ == "__main__":
    main()
