"""Oracoli esatti per periodi decimali e divisori di serie ordinarie.

Uso: python3 -I fuzz_periods_and_divisors.py MOTORE CHECKER SEME NUMERO CARTELLA
I dati prodotti e i risultati del controllo rimangono nella cartella di lavoro.
"""

import argparse
from fractions import Fraction
from pathlib import Path
import random
import re
import subprocess


def cases(rng, count):
    """Genera valori esatti dalla somma geometrica e serie con un polo noto."""
    for j in range(count):
        integer = rng.randrange(100)
        width = rng.randrange(7)
        prefix = "".join(str(rng.randrange(10)) for _ in range(width))
        length = rng.randrange(1, 13)
        cycle = "".join(str(rng.randrange(10)) for _ in range(length))
        if j % 8 == 0:
            cycle = "0" * length
        elif j % 8 == 1:
            cycle = "9" * length
        tail = Fraction(int(cycle), 10**length - 1)
        value = integer + (int(prefix or 0) + tail) / 10**width
        layout = ("", " ", r"\,", r"\:", r"\quad ", r"\textstyle ", r"\displaystyle ")[j % 7]
        literal = rf"{integer}.{prefix}{layout}\overline{{{cycle}}}"
        if j % 3 == 0:
            literal, value = "-" + literal, -value
        if j % 7 == 0:
            literal, value = rf"({literal})^{{2}}", value**2
        if j % 13 == 0:
            literal, value = rf"\lfloor {literal}\rfloor", Fraction(value.__floor__())
        truth = rng.choice((True, False))
        candidate = value if truth else value + Fraction(1, 10**length)
        op = rng.choice((r"\frac", r"\dfrac", r"\tfrac"))
        rhs = rf"{op}{{{candidate.numerator}}}{{{candidate.denominator}}}"
        yield f"{literal}={rhs}", "PROVED" if truth else "FALSE"

    # Per n=h la frazione interna non esiste, anche dopo più inversioni.
    # Per n>h ogni divisore è positivo; il numeratore esterno è sempre zero.
    for j in range(max(2, count // 32)):
        hole = rng.randrange(2, 20)
        lower = hole + 1 if j % 2 else rng.randrange(1, hole + 1)
        term = f"(n-{hole})"
        for _ in range(rng.randrange(1, 5)):
            term = rf"\frac{{1}}{{{term}}}"
        yield rf"\sum_{{n={lower}}}^{{\infty}}\frac{{0}}{{{term}}}=0", "PROVED" if lower > hole else "OPEN"


def check_binding(engine, checker, work, data, count):
    """Prova l'identità della richiesta esterna anche dopo lo scambio di prove vere."""
    fixtures = []
    step = max(1, count // 11)
    for i in range(0, count, step):
        formula, want = data[i]
        source = r"\displaystyle " + formula
        tex = work / f"binding-{i}.tex"
        cert = work / f"binding-{i}.cert"
        tex.write_text(r"\item $" + source + "$\n")
        result = subprocess.run([engine, "--certificates", cert, tex], cwd=work, capture_output=True, text=True)
        if not cert.exists() or not cert.stat().st_size:
            raise SystemExit(f"No certificate in expected-request probe {i}: {result.stdout}")
        truth = "true" if want == "PROVED" else "false"
        fixtures.append((source, truth, cert))
    for j, (source, truth, cert) in enumerate(fixtures):
        other = fixtures[(j + 1) % len(fixtures)][0] if len(fixtures) > 1 else source + " "
        if other == source:
            other = source + " "
        for expected, value, accept in ((source, truth, True), (other, truth, False),
                                        (source, "false" if truth == "true" else "true", False)):
            run = subprocess.run([checker, "--expect", expected, value, cert], cwd=work,
                                 capture_output=True, text=True)
            verdict = run.stdout.strip()
            if (accept and (run.returncode or verdict != "ACCEPTED") or
                    not accept and (run.returncode != 1 or not verdict.startswith("REJECTED:"))):
                raise SystemExit(f"BUG expected-request probe {j}: {verdict} {run.stderr}")
    return len(fixtures)


def main():
    """Confronta tutti i verdetti e ricontrolla ogni certificato emesso."""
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
    source = work / "cases.tex"
    source.write_text("\\begin{enumerate}\n" + "".join(
        "\\item $\\displaystyle " + formula + "$\n" for formula, _ in data
    ) + "\\end{enumerate}\n")
    cert = work / "cases.cert"
    engine = subprocess.run([args.engine.resolve(), "--certificates", cert, source],
                            capture_output=True, text=True, cwd=work)
    (work / "engine.log").write_text(engine.stdout + engine.stderr)
    rows = re.findall(r"^\s*(\d+)\. (NOT PROVED|UNSUPPORTED|PROVED|FALSE|SOLVED)([^\n]*)", engine.stdout, re.M)
    if len(rows) != len(data):
        raise SystemExit(f"Incomplete engine output: {len(rows)} of {len(data)}")
    errors = 0
    certified = 0
    for j, ((formula, want), (index, got, detail)) in enumerate(zip(data, rows), 1):
        checked = "certificate checked" in detail
        correct = got in ("NOT PROVED", "UNSUPPORTED") if want == "OPEN" else got == want and checked
        if int(index) != j or not correct:
            kind = "GAP" if got in ("NOT PROVED", "UNSUPPORTED") or (got == want and not checked) else "BUG"
            print(f"{kind} {j} {formula}: expected {want}, got {got}{detail}")
            errors += 1
        certified += checked
    run = subprocess.run([args.checker.resolve(), cert], capture_output=True, text=True, cwd=work)
    (work / "checker.log").write_text(run.stdout + run.stderr)
    accepted = len(re.findall(r"^\s*\d+\. ACCEPTED$", run.stdout, re.M))
    if run.returncode or accepted != certified:
        raise SystemExit(f"Standalone checked {accepted} certificates, expected {certified}")
    bound = check_binding(args.engine.resolve(), args.checker.resolve(), work, data, args.count)
    print(f"Seed {args.seed}: {len(rows)} formulas, {accepted} accepted certificates, "
          f"{bound} expected-request proofs and {2 * bound} mutations, {errors} discrepancies")
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(main())
