"""Verifica gli arrotondamenti e la divisione euclidea con radici quadrate intere.

Uso: python3 -I fuzz_floor_operations.py MOTORE CHECKER SEME NUMERO CARTELLA
"""

import argparse
from math import isqrt
from pathlib import Path
import random
import re
import subprocess


def lower_root(n, coefficient):
    """Parte intera di b sqrt(n), incluso il lato negativo di una radice inesatta."""
    square = coefficient**2 * n
    lower = isqrt(square)
    if coefficient >= 0:
        return lower
    return -lower - int(lower**2 != square)


def rounding(arg, ceiling, named):
    if named:
        name = "ceil" if ceiling else "floor"
        return rf"\operatorname{{{name}}}({arg})"
    return rf"\lceil {arg}\rceil" if ceiling else rf"\lfloor {arg}\rfloor"


def statement(rng, index):
    m = rng.choice([1, 2, 19, 127, 4095, 46341, 524287, 1073741823])
    neighbor = rng.choice([-1, 0, 1, 3])
    n = m*m + neighbor
    b = rng.choice([-11, -2, -1, 1, 2, 7])
    a = rng.choice([-1, 0, 1]) - b*m
    d = rng.choice([1, 2, 7, 256, 2**32])
    radical = rf"\frac{{({a})+({b})\sqrt{{{n}}}}}{{{d}}}"
    # I confronti interi isolano il numeratore; la divisione positiva
    # commuta con il passaggio alla parte intera inferiore.
    lower = (a + lower_root(n, b)) // d
    upper = -((-a + lower_root(n, -b)) // d)
    exponent = rng.choice([0, 3, 10, 32, 63, 120, 335, 4097, 8193])
    sign = rng.choice([-1, 1])
    shift = sign * 2**exponent
    offset = ("-" if sign < 0 else "") + rf"2^{{{exponent}}}"
    arg = f"({offset})+{radical}"
    mode = index % 8
    named = index//8 % 2
    correct = rng.choice([True, False])
    difference = 0 if correct else rng.choice([-2, -1, 1, 2])
    if mode < 2:
        left = rounding(arg, mode == 1, named)
        value = (lower if mode == 0 else upper) + difference
        right = f"({offset})+({value})"
    elif mode == 2:
        left = rf"\operatorname{{frac}}({arg})"
        right = f"({radical})-({lower+difference})"
    elif mode == 3:
        left = rf"\operatorname{{sgn}}({radical})"
        right = str((1 if upper > 0 else -1 if lower < 0 else 0) + difference)
    else:
        divisor = rng.choice([-37, -5, -2, -1, 0, 1, 2, 19])
        rounded = rounding(arg, False, named)
        dividend = shift + lower
        outer = 1
        if mode == 4:
            rounded, dividend = f"(-{rounded})", -dividend
        if mode == 5:
            rounded, outer = "-" + rounded, -1
        rem = dividend % abs(divisor) if divisor else dividend
        if mode <= 5:
            left = rf"{rounded}\bmod({divisor})"
            value = outer * rem
        else:
            left = rf"{rounded}\operatorname{{div}}({divisor})"
            value = (dividend - rem) // divisor if divisor else 0
            if mode == 7:
                mod = rng.randrange(2, 99)
                left = rf"({left})\bmod {mod}"
                value %= mod
        # Un quoziente enorme si confronta tramite l'identità euclidea,
        # evitando di far dipendere l'oracolo dalla lettura di migliaia di cifre.
        if abs(value).bit_length() > 160 and divisor and mode == 6:
            left = f"({left})\\cdot({divisor})"
            right = f"({offset})+({lower-rem+difference})"
        elif abs(value).bit_length() > 160:
            # Qui il divisore è zero, quindi il resto riproduce il dividendo.
            multiplier = -1 if mode in (4, 5) else 1
            right = f"({multiplier})({offset})+({multiplier*lower+difference})"
        else:
            right = str(value+difference)
    return rf"\displaystyle {left}={right}", correct


def field(name, value):
    return f"{name} {len(value)} {value.encode().hex()}"


def run(args, work, name):
    process = subprocess.run(args, cwd=work, text=True, capture_output=True)
    (work/name).write_text(process.stdout + process.stderr)
    if process.returncode < 0 or "runtime error:" in process.stderr or "AddressSanitizer:" in process.stderr:
        raise SystemExit(f"BUG: process failure in {name}")
    return process.stdout


def exercise(engine, checker, seed, count, work):
    work.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)
    cases = [statement(rng, j) for j in range(count)]
    document, certificate = work/"rounding.tex", work/"rounding.cert"
    document.write_text("\\begin{enumerate}\n" + "".join(
        "\\item $" + source + "$\n" for source, _ in cases) + "\\end{enumerate}\n")
    output = run([engine, "--certificates", certificate, document], work, "engine.log")
    results = re.findall(r"^\s*\d+\. (PROVED|FALSE|NOT PROVED|UNSUPPORTED)([^\n]*)", output, re.M)
    if len(results) != count:
        raise SystemExit("GAP: missing engine results")
    for j, ((source, truth), (result, detail)) in enumerate(zip(cases, results), 1):
        if result in ("NOT PROVED", "UNSUPPORTED") or "certificate checked" not in detail:
            raise SystemExit(f"GAP {j}: {result} on {source}")
        if (result == "PROVED") != truth:
            raise SystemExit(f"BUG {j}: unexpected {result} on {source}")
    frames = re.findall(r"(?ms)^certificate .*?^end$", certificate.read_text())
    if len(frames) != count:
        raise SystemExit("GAP: missing certificates")
    mutants = []
    for (source, truth), frame in zip(cases, frames):
        before, after = ("true", "false") if truth else ("false", "true")
        answer = field("answer", r"\mathrm{" + before + "}")
        if (not frame.startswith("certificate exact-algebraic\n") or field("source", source) not in frame or
                f"result {before}\n" not in frame or answer not in frame):
            raise SystemExit(f"BUG: source or result mismatch for {source}")
        mutants.append(frame.replace(f"result {before}\n", f"result {after}\n").replace(
            answer, field("answer", r"\mathrm{" + after + "}")))
    bad = work/"inversions.cert"
    bad.write_text("\n\n".join(mutants)+"\n")
    for path, want in ((certificate, "ACCEPTED"), (bad, "REJECTED")):
        log = run([checker, path], work, path.stem + "-checker.log")
        if len(re.findall(r"^\s*\d+\. " + want + r"\b", log, re.M)) != count:
            raise SystemExit(f"BUG: expected {count} {want} responses for {path.name}")
    for i, ((source, truth), frame) in enumerate(zip(cases[:8], frames[:8])):
        sample = work/f"sample-{i}.cert"
        sample.write_text(frame+"\n")
        expected = "true" if truth else "false"
        for j, (query, verdict, status) in enumerate(((source, expected, "ACCEPTED"),
                (source, "false" if truth else "true", "REJECTED"), (source+"+1", expected, "REJECTED"))):
            output = run([checker, "--expect", query, verdict, sample], work, f"bound-{i}-{j}.log")
            if not re.match(status + r"\b", output.strip()):
                raise SystemExit(f"BUG: expected-request mismatch on {source}")
    print(f"Seed {seed}: {count} verified algebraic roundings, {count} rejected inversions")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("engine", type=Path)
    parser.add_argument("checker", type=Path)
    parser.add_argument("seed", type=int)
    parser.add_argument("count", type=int)
    parser.add_argument("work", type=Path)
    args = parser.parse_args()
    exercise(args.engine.resolve(), args.checker.resolve(), args.seed, args.count, args.work.resolve())
