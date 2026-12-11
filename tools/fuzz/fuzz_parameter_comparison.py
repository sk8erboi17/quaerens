"""Verifica le semirette parametriche mediante condensazione in blocchi diadici.

Uso: python3 -I fuzz_parameter_comparison.py MOTORE CHECKER SEME NUMERO CARTELLA
"""

import argparse
from fractions import Fraction
from pathlib import Path
import random
import re
import subprocess


def cases(rng, count):
    """Genera blocchi [2^k,2^(k+1)) con fattori confrontabili per ogni k.

    Le costanti di confronto nei blocchi sono indipendenti da k, per
    ciascun parametro fissato. Il logaritmo in base due del rapporto
    geometrico fra le masse dei blocchi fornisce la semiretta. Nel caso
    limite le masse restano limitate inferiormente da una costante positiva.
    """
    for j in range(count):
        param = rng.choice("abpq")
        index = rng.choice("nkj")
        lower = rng.randrange(0, 7)
        slope = rng.choice([-5, -4, -3, -2, -1, 1, 2, 3, 4, 5])
        shift = rng.randrange(-8, 9)
        weight = rng.randrange(1, 8)
        offset = rng.randrange(1 - weight*lower, 12)
        exponent = f"({slope}){param}{shift:+d}"
        base = f"({weight}{index}{offset:+d})"
        term = f"{base}^{{{exponent}}}"
        complement = rng.choice((True, False))
        extra = rng.randrange(0, 5)
        if j % 3 == 0:
            term = rf"\frac{{(\pi/2-\arctan(2{index}-5))^{{{extra}}}}}{{{term}}}"
            mass0, mass1 = 1-extra-shift, 1-extra-shift-slope
        elif j % 3 == 1:
            term = rf"\frac{{{term}}}{{({index}+1)^{{{extra}}}}}"
            mass0, mass1 = 1+shift-extra, 1+shift+slope-extra
        else:
            term = f"({index}+1)^{{{extra}}}({term})"
            mass0, mass1 = 1+shift+extra, 1+shift+slope+extra
        member = r"\notin" if complement else r"\in"
        query = rf"\{{{param}\in\mathbb{{R}}\mid\sum_{{{index}={lower}}}^{{\infty}}{term}{member}\mathbb{{R}}\}}"
        boundary = Fraction(-mass0, mass1-mass0)
        relation = (r"\ge" if mass1 > mass0 else r"\le") if complement else ("<" if mass1 > mass0 else ">")
        absolute = abs(boundary)
        number = str(absolute.numerator) if absolute.denominator == 1 else rf"\frac{{{absolute.numerator}}}{{{absolute.denominator}}}"
        yield query, f"{param} {relation} {'-' if boundary < 0 else ''}{number}"


def main():
    """Confronta risposte, ricontrolla i certificati e tenta di alterare il bordo."""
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
    source, cert = work/"source.tex", work/"proofs.cert"
    source.write_text("\\begin{enumerate}\n" + "".join(
        "\\item $\\displaystyle " + formula + "$\n" for formula, _ in data
    ) + "\\end{enumerate}\n")
    engine = subprocess.run([args.engine.resolve(), "--certificates", cert, source], cwd=work, text=True, capture_output=True)
    (work/"engine.log").write_text(engine.stdout + engine.stderr)
    rows = re.findall(r"^\s*(\d+)\. (PROVED|SOLVED|FALSE|NOT PROVED|UNSUPPORTED)([^\n]*)", engine.stdout, re.M)
    if len(rows) != len(data):
        raise SystemExit(f"Incomplete output: {len(rows)} of {len(data)} cases")
    for j, ((query, want), (index, got, detail)) in enumerate(zip(data, rows), 1):
        if int(index) != j or got != "SOLVED" or "certificate checked: " + want != detail.split(", ")[-1]:
            raise SystemExit(f"{'GAP' if got in ('NOT PROVED', 'UNSUPPORTED') else 'BUG'} {j} {query}: expected {want}, got {got}{detail}")
    checker = args.checker.resolve()
    replay = subprocess.run([checker, cert], cwd=work, text=True, capture_output=True)
    (work/"checker.log").write_text(replay.stdout + replay.stderr)
    if replay.returncode or len(re.findall(r"^\s*\d+\. ACCEPTED$", replay.stdout, re.M)) != len(data):
        raise SystemExit("Standalone replay failed")
    mutants = work/"wrong.cert"
    frames = []
    for query, answer in data:
        letter, relation, threshold = answer.split(" ")
        toggle = {"<": r"\le", ">": r"\ge", r"\le": "<", r"\ge": ">"}
        wrong = f"{letter} {toggle[relation]} {threshold}"
        original = r"\displaystyle " + query
        frames.append(f"certificate power-series-domain\nversion 1\nsource {len(original)} {original.encode().hex()}\n"
                      f"answer {len(wrong)} {wrong.encode().hex()}\nend\n")
    mutants.write_text("\n".join(frames))
    replay = subprocess.run([checker, mutants], cwd=work, text=True, capture_output=True)
    (work/"mutants.log").write_text(replay.stdout + replay.stderr)
    if len(re.findall(r"^\s*\d+\. REJECTED", replay.stdout, re.M)) != len(data):
        raise SystemExit("BUG: at least one mutated harmonic boundary was not rejected")
    print(f"Seed {args.seed}: {len(data)} certified parameter half-lines and {len(data)} rejected mutations")


if __name__ == "__main__":
    main()
