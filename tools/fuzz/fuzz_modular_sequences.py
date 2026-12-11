"""Confronta la divisibilità universale con l'intera orbita finita dei residui.

Uso: python3 -I fuzz_modular_sequences.py MOTORE CHECKER SEME NUMERO CARTELLA
"""

import argparse
from pathlib import Path
import random
import re
import subprocess


def geometric(base, slope, offset, var):
    """Scrive una potenza con esponente affine intero."""
    return rf"({base})^{{{slope}{var}{offset:+d}}}"


def cases(rng, count):
    """L'oracolo descrive lo stato mediante n e le due potenze, modulo m.

    La transizione è deterministica. La ricomparsa dello stato iniziale
    o di uno stato successivo completa la verifica anche per basi non
    invertibili. Non usa dimensioni né polinomi caratteristici.
    """
    for j in range(count):
        modulus = rng.randint(1, 21)
        start = rng.randrange(2)
        var = rng.choice("knjv")
        a, b = rng.randint(-7, 7), rng.randint(-9, 9)
        slope = rng.randint(0, 5)
        offset = rng.randint(-slope * start, 4)
        scale = rng.randint(1, 5)
        extra = rng.randint(0, 3)
        power = rng.randint(1, 4)
        shift = rng.randint(0, 6)
        family = j % 4
        if family == 0:
            b = a + modulus * rng.randint(-2, 2)
        first = geometric(a, slope, offset, var)
        second = geometric(b, slope, offset, var)
        poly = rf"({var}-{shift})^{{{power}}}"
        if family == 0:
            term = f"{poly}({first}-{second})"
        elif family == 1:
            term = f"{scale}{poly}({first}+{second})+{extra}"
        elif family == 2:
            term = f"{first}({poly}+{second})-{poly}{first}-{first}{second}"
        else:
            term = f"({first}+{var})^{{{power}}}-{second}"
        domain = r"\mathbb{N}" if start else r"\mathbb{N}_{0}"
        source = rf"\forall {var}\in{domain}\ ({modulus}\mid ({term}))"
        seen = set()
        n = start
        while True:
            x = pow(a, slope*n + offset, modulus)
            y = pow(b, slope*n + offset, modulus)
            state = (n % modulus, x, y)
            if state in seen:
                truth = True
                break
            seen.add(state)
            p = (n - shift)**power
            value = (p*(x-y), scale*p*(x+y)+extra, x*(p+y)-p*x-x*y, (x+n)**power-y)[family]
            if value % modulus:
                truth = False
                break
            n += 1
        yield source, "PROVED" if truth else "FALSE"


def main():
    """Confronta i verdetti e ricontrolla ogni prova con il checker autonomo."""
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
    engine = subprocess.run([args.engine.resolve(), "--certificates", certificate, source],
                            capture_output=True, cwd=work, text=True)
    (work / "engine.log").write_text(engine.stdout + engine.stderr)
    rows = re.findall(r"^\s*(\d+)\. (NOT PROVED|UNSUPPORTED|PROVED|FALSE|SOLVED)([^\n]*)", engine.stdout, re.M)
    if len(rows) != len(data):
        raise SystemExit(f"Incomplete output: {len(rows)} of {len(data)} cases")
    errors = 0
    for i, ((source, want), (index, got, detail)) in enumerate(zip(data, rows), 1):
        if int(index) != i or want != got or "certificate checked" not in detail:
            tag = "GAP" if got in ("NOT PROVED", "UNSUPPORTED") or got == want else "BUG"
            print(f"{tag} {i} {source}: expected {want}, got {got}{detail}")
            errors += 1
    replay = subprocess.run([args.checker.resolve(), certificate], cwd=work, text=True, capture_output=True)
    (work / "checker.log").write_text(replay.stdout + replay.stderr)
    accepted = len(re.findall(r"^\s*\d+\. ACCEPTED$", replay.stdout, re.M))
    if replay.returncode or accepted != len(data):
        raise SystemExit(f"Standalone checked {accepted} certificates, expected {len(data)}")
    print(f"Seed {args.seed}: {len(data)} modular sequences, {accepted} accepted certificates, {errors} discrepancies")
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(main())
