"""Controlla la proiezione di interi enumerando gli intervalli del parametro.

Uso: python3 -I fuzz_affine_integer_projection.py MOTORE CHECKER SEME NUMERO CARTELLA
"""

import argparse
from fractions import Fraction
from math import ceil, floor
from pathlib import Path
import random
import re

from subprocess import run


def tex(value):
    return str(value) if value.denominator == 1 else rf"\frac{{{value.numerator}}}{{{value.denominator}}}"


def certificate_value(value):
    return str(value) if value.denominator == 1 else f"(/ {value.numerator} {value.denominator})"


def integer_window(rows, low, high):
    """I vincoli dei due sensi limitano n per tutto l'intervallo in esame."""
    limits = [-(slope*x+offset)/coefficient
              for slope, coefficient, offset, _ in rows if coefficient for x in (low, high)]
    return range(floor(min(limits)), ceil(max(limits))+1)


def feasible(rows, value, candidates):
    """Valuta i vincoli originali per ogni candidato, senza arrotondarli."""
    return any(all((v := a*value+b*n+c) < 0 or (v == 0 and not strict)
                   for a, b, c, strict in rows) for n in candidates)


def oracle(rows, period, integers):
    """Per n fissato ogni vincolo cambia verità solo alla sua radice.
    Un periodo trasla tutti gli n dello stesso intero. I punti di confine
    e un punto per tratto aperto esauriscono quindi il dominio reale.
    """
    candidates = integer_window(rows, 0, period)
    interior = sorted({x for a, b, c, _ in rows if a for n in candidates
                       if 0 < (x := -(b*n+c)/a) < period})
    if integers:
        samples = range(period)
    else:
        boundaries = [Fraction(0), *interior, Fraction(period)]
        samples = boundaries[:-1]+[(a+b)/2 for a, b in zip(boundaries, boundaries[1:])]
    return all(feasible(rows, value, candidates) for value in samples), interior


def statement(rng, index):
    slope = Fraction(rng.choice([-5, -3, -2, -1, 1, 2, 3, 5]), rng.randrange(1, 7))
    start = Fraction(rng.randrange(-17, 18), rng.choice([1, 2, 3, 11, 1000000007]))
    width = rng.choice([Fraction(0), Fraction(2, 3), Fraction(1), Fraction(1), Fraction(4, 3), Fraction(2)])
    rows = []
    for sign, intercept in ((-1, start), (1, start+width)):
        for padding in [0]+[Fraction(j, 5) for j in range(1, rng.randrange(1, 4))]:
            factor = sign*Fraction(rng.randrange(2, 9), rng.randrange(1, 5))
            rows.append((-factor*slope, factor, -factor*(intercept+sign*padding), bool(rng.getrandbits(1))))
    rng.shuffle(rows)
    variable, integer = rng.sample("xymnrst", 2)
    comparisons = []
    for a, b, c, strict in rows:
        expression = f"({tex(a)}){variable}+({tex(b)}){integer}"
        if rng.getrandbits(1):
            comparisons.append(expression+("<" if strict else r"\le ")+tex(-c))
        else:
            comparisons.append(tex(-c)+(">" if strict else r"\ge ")+expression)
    integers = bool(index % 2)
    binder = rf"\forall {variable}\in\mathbb{{{'Z' if integers else 'R'}}}"
    body = r"\land ".join(comparisons)
    source = rf"\displaystyle {binder}\ \exists {integer}\in\mathbb{{Z}}\ ({body})"
    truth, cuts = oracle(rows, slope.denominator, integers)
    return source, rows, truth, cuts, slope.denominator, integers


def checked_run(args, work, name):
    result = run(args, cwd=work, text=True, capture_output=True)
    (work/name).write_text(result.stdout+result.stderr)
    if result.returncode not in (0, 1) or re.search(r"AddressSanitizer|runtime error:", result.stderr):
        raise SystemExit(f"BUG: process failure in {name}")
    return result.stdout


def exercise(engine, checker, seed, count, work):
    work.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)
    cases = [statement(rng, index) for index in range(count)]
    document, certificate = work/"input.tex", work/"proofs.cert"
    document.write_text("\\begin{enumerate}\n"+"".join(f"\\item ${case[0]}$\n" for case in cases)+"\\end{enumerate}\n")
    output = checked_run([engine, "--certificates", certificate, document], work, "engine.log")
    verdicts = re.findall(r"^\s*\d+\. (PROVED|FALSE|NOT PROVED|UNSUPPORTED)([^\n]*)", output, re.M)
    if len(verdicts) != count:
        raise SystemExit("GAP: incomplete result list")
    for case, (verdict, detail) in zip(cases, verdicts):
        if verdict != ("PROVED" if case[2] else "FALSE") or "certificate checked" not in detail:
            raise SystemExit(f"GAP or BUG: {verdict} for {case[0]}; expected {case[2]}")
    frames = re.findall(r"(?ms)^certificate floor-cells\nversion [34]\n.*?^end$", certificate.read_text())
    queries = {case[0]: case for case in cases}
    mutants = []
    for frame in frames:
        encoded = re.search(r"(?m)^source (\d+) (\w+)$", frame)
        data = bytes.fromhex(encoded[2])
        source = data.decode()
        if int(encoded[1]) != len(data) or source not in queries:
            raise SystemExit(f"BUG: certificate source is not an original query: {source}")
        _, rows, truth, cuts, period, integers = queries[source]
        header = frame[:encoded.end()]+"\n"
        congruence = frame.startswith("certificate floor-cells\nversion 4\n")
        if congruence and not integers:
            raise SystemExit(f"BUG: integer congruence used on a real domain: {source}")
        partition = "" if congruence else f"period {period}\n"
        if integers and not congruence:
            partition += f"grid {period}\n"
        if truth:
            if "\nresult true\n" not in frame:
                raise SystemExit(f"BUG: positive result missing for {source}")
            fields = f"result false\nwitness 0\n"
        else:
            witness = re.search(r"(?m)^witness (.+)$", frame)[1]
            value = Fraction(witness) if not witness.startswith("(/") else Fraction(*map(int, witness[3:-1].split()))
            if (integers and value.denominator != 1) or feasible(rows, value, integer_window(rows, value, value)):
                raise SystemExit(f"BUG: invalid counterexample {value} for {source}")
            fields = "result true\n"
            if not integers:
                fields += f"cuts {len(cuts)}\n"+"".join(f"cut {certificate_value(x)}\n" for x in cuts)
        mutants.append(header+partition+fields+"end")
    if len(mutants) < count*3/4:
        raise SystemExit(f"GAP: only {len(mutants)} of {count} queries used affine projection")
    bad = work/"inverted.cert"
    bad.write_text("\n\n".join(mutants)+"\n")
    for path, want, number in ((certificate, "ACCEPTED", count), (bad, "REJECTED", len(mutants))):
        output = checked_run([checker, path], work, path.stem+".log")
        if len(re.findall(r"^\s*\d+\. "+want+r"\b", output, re.M)) != number:
            raise SystemExit(f"BUG: expected {number} {want} responses in {path.name}")
    print(f"Seed {seed}: {count} verified queries and {len(mutants)} rejected verdict inversions")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("engine", type=Path)
    parser.add_argument("checker", type=Path)
    parser.add_argument("seed", type=int)
    parser.add_argument("count", type=int)
    parser.add_argument("work", type=Path)
    args = parser.parse_args()
    exercise(args.engine.resolve(), args.checker.resolve(), args.seed, args.count, args.work.resolve())
