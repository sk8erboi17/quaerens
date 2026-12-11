"""Confronta i fattori primi e le liste dei divisori con la divisione di prova.

Uso: python3 -I fuzz_integer_factors.py MOTORE CHECKER SEME NUMERO CARTELLA
"""

import argparse
from math import isqrt
from pathlib import Path
import random
import re
import subprocess


def trial_factors(value):
    """Scompone provando tutti i possibili divisori, senza test di primalità."""
    rem = abs(value)
    factors = []
    d = 2
    while d * d <= rem:
        power = 0
        while rem % d == 0:
            power += 1
            rem //= d
        if power:
            factors.append((d, power))
        d += 1
    if rem > 1:
        factors.append((rem, 1))
    terms = [str(d) if e == 1 else f"{d}^{{{e}}}" for d, e in factors]
    return ("-" if value < 0 else "") + (r"\cdot ".join(terms) or "1")


def queries(rng, count):
    """Genera richieste chiuse e quantificatori; l'oracolo enumera i divisori a coppie."""
    for i in range(count):
        n = rng.randint(1, 200_000)
        if i % 9 == 0:
            n = rng.randint(2, 200) ** rng.randint(2, 4)
        if i % 4 == 0:
            n *= rng.choice((-1, 1))
            yield rf"\operatorname{{Factor}}_{{\mathbb{{Z}}}}({n})", "SOLVED", trial_factors(n)
            continue
        divisors = {k for d in range(1, isqrt(n) + 1) if n % d == 0 for k in (d, n // d)}
        if i % 4 == 1:
            values = [1, n]
        else:
            values = sorted(divisors)
            if i % 4 == 2:
                values.pop(rng.randrange(len(values)))
            values.extend((rng.randint(n + 1, n + 4), rng.choice(values or [0])))
        rng.shuffle(values)
        var = rng.choice("cdqv")
        options = r"\lor ".join(rng.choice((f"{var}={v}", f"{v}={var}")) for v in values)
        source = rf"\forall {var}\in\mathbb{{N}}\ ({var}\mid {n}\implies ({options}))"
        truth = divisors <= set(values)
        if i % 5 == 0:
            other = rng.choice((n, 1))
            source = rf"{n}\ne {other}\land " + source
            truth = truth and n != other
        yield source, "PROVED" if truth else "FALSE", None


def main():
    """Verifica verdetti, testo della fattorizzazione e replay autonomo di tutte le prove."""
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
    data = list(queries(random.Random(args.seed), args.count))
    source = work / "cases.tex"
    source.write_text("\\begin{enumerate}\n" + "".join(
        "\\item $\\displaystyle " + formula + "$\n" for formula, _, _ in data
    ) + "\\end{enumerate}\n")
    proof = work / "cases.cert"
    run = subprocess.run([args.engine.resolve(), "--certificates", proof, source], cwd=work, text=True, capture_output=True)
    (work / "engine.log").write_text(run.stdout + run.stderr)
    rows = re.findall(r"^\s*(\d+)\. (NOT PROVED|UNSUPPORTED|PROVED|FALSE|SOLVED)([^\n]*)", run.stdout, re.M)
    if len(rows) != len(data):
        raise SystemExit(f"Incomplete output: {len(rows)} of {len(data)}")
    errors = 0
    for i, ((formula, want, value), (index, verdict, detail)) in enumerate(zip(data, rows), 1):
        if int(index) != i or verdict != want or "certificate checked" not in detail or (value and detail.split(": ")[-1] != value):
            prefix = "GAP" if verdict in ("NOT PROVED", "UNSUPPORTED") else "BUG"
            print(f"{prefix} {i} {formula}: expected {want} {value or ''}, got {verdict}{detail}")
            errors += 1
    replay = subprocess.run([args.checker.resolve(), proof], cwd=work, text=True, capture_output=True)
    (work / "checker.log").write_text(replay.stdout + replay.stderr)
    accepted = len(re.findall(r"^\s*\d+\. ACCEPTED$", replay.stdout, re.M))
    if replay.returncode or accepted != len(data):
        raise SystemExit(f"Standalone checked {accepted} certificates, expected {len(data)}")
    print(f"Seed {args.seed}: {len(data)} cases, {accepted} accepted certificates, {errors} discrepancies")
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(main())
