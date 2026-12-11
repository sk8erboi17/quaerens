"""Verifica integrali bilineari con polinomi di Chebyshev e momenti esatti.

Uso: python3 -I fuzz_fourier_bilinear.py MOTORE CHECKER SEME NUMERO CARTELLA
"""

import argparse
from fractions import Fraction
from functools import lru_cache
from math import comb
from pathlib import Path
import random
import re
from subprocess import run


@lru_cache(maxsize=None)
def chebyshev(n, sine):
    """I coefficienti di T_n o U_n, in potenze crescenti del coseno."""
    if n == 0:
        return (1,)
    if n == 1:
        return (0, 2 if sine else 1)
    previous = chebyshev(n-1, sine)
    before = chebyshev(n-2, sine)
    return tuple((2*previous[k-1] if k else 0) - (before[k] if k < len(before) else 0)
                 for k in range(n+1))


@lru_cache(maxsize=None)
def moment(degree):
    """Momento normalizzato di cos^j su una semionda intera."""
    return Fraction(comb(degree, degree//2), 2**degree) if degree % 2 == 0 else Fraction(0)


def integral(first, second, n, m, sine, length):
    """Integra i polinomi nel coseno. Due seni aggiungono 1-cos^2."""
    a, b = first[0]*n+first[1], second[0]*m+second[1]
    if sine[0] != sine[1]:
        return Fraction(0)
    if sine[0] and (a == 0 or b == 0):
        return Fraction(0)
    sign = -1 if sine[0] and (a < 0) != (b < 0) else 1
    left = chebyshev(abs(a)-sine[0], sine[0])
    right = chebyshev(abs(b)-sine[1], sine[1])
    return length*sign*sum(p*q*(moment(i+j)-(moment(i+j+2) if sine[0] else 0))
                           for i, p in enumerate(left) for j, q in enumerate(right))


def latex(value):
    """Scrive un razionale esatto secondo la notazione del programma."""
    return str(value) if value.denominator == 1 else rf"\frac{{{value.numerator}}}{{{value.denominator}}}"


def generate(rng, index):
    """Crea famiglie invarianti e un controllo con una risonanza opposta."""
    n, m, x = rng.sample("abdkmnpqrsuvxyz", 3)
    k, offset = rng.randrange(1, 4), rng.randrange(1, 4)
    family = index % 5
    sine = rng.choice([(0, 0), (1, 1)]) if family != 3 else rng.choice([(0, 1), (1, 0)])
    first, second = (k, offset), ((-k, -offset) if family == 2 else (k, offset))
    low = rng.choice([0, 1])
    domain = r"\mathbb{N}" if low else r"\mathbb{N}_{0}"
    guard = r"\ne" if family in (0, 4) else "" if family == 3 else "="
    lower, upper = sorted(rng.sample(range(-3, 4), 2))
    if family in (3, 4):
        lower, upper = -upper, upper
        if not upper:
            lower, upper = -1, 1
    if rng.getrandbits(1):
        lower, upper = upper, lower
    if family == 4:
        first = second = (k, 0)
        low, domain = -3, r"\mathbb{Z}"

    normalized = rng.getrandbits(1)
    scale = Fraction(rng.choice([-3, -2, -1, 1, 2, 3]), rng.randrange(1, 4))
    factor = rf"\frac{{{scale.numerator}}}{{{scale.denominator}\pi}}" if normalized else latex(scale)
    angles = [f"({a}{letter}{b:+d}){x}" for (a, b), letter in zip([first, second], [n, m])]
    integrand = "".join(f"\\{'sin' if s else 'cos'}({a})" for s, a in zip(sine, angles))
    bounds = [str(point)+r"\pi" if point else "0" for point in (lower, upper)]
    values = {(a, b):scale*integral(first, second, a, b, sine, upper-lower)
              for a in range(low, 4) for b in range(low, 4)
              if not guard or (a == b) == (guard == "=")}
    reference = next(iter(values.values()))
    if family != 4 and len(set(values.values())) != 1:
        raise SystemExit("BUG: oracle found a varying value in a constant generated family")
    true = index % 3 != 0 and family != 4
    claimed = reference if true else Fraction(0) if family == 4 else reference+Fraction(1, 7)
    if not true and all(claimed == v for v in values.values()):
        raise SystemExit("BUG: generated refutation has no oracle witness")
    value = latex(claimed) + (r"\pi" if claimed and not normalized else "")
    hypothesis = f"{n}{guard} {m}\\implies " if guard else ""
    source = (rf"\displaystyle \forall {n},{m}\in{domain}\ ({hypothesis}{factor}"
              rf"\int_{{{bounds[0]}}}^{{{bounds[1]}}}{integrand}\,d{x}={value})")
    return source, true, values, claimed


def checked_run(args, work, name):
    """Conserva i log e distingue un errore di processo da un verdetto."""
    result = run(args, cwd=work, text=True, capture_output=True)
    (work/name).write_text(result.stdout+result.stderr)
    if result.returncode not in (0, 1) or re.search(r"AddressSanitizer|runtime error:", result.stderr):
        raise SystemExit(f"BUG: process failure in {name}")
    return result.stdout


def exercise(engine, checker, seed, count, work):
    """Confronta i verdetti, verifica i testimoni e inverte le polarità."""
    work.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)
    cases = [generate(rng, i) for i in range(count)]
    document, certificate = work/"input.tex", work/"proofs.cert"
    document.write_text("\\begin{enumerate}\n"+"".join("\\item $"+case[0]+"$\n" for case in cases)+"\\end{enumerate}\n")
    output = checked_run([engine, "--certificates", certificate, document], work, "engine.log")
    verdicts = re.findall(r"^\s*\d+\. (PROVED|FALSE|NOT PROVED|UNSUPPORTED)([^\n]*)", output, re.M)
    frames = re.findall(r"(?ms)^certificate fourier-bilinear\nversion 1\n.*?^end$", certificate.read_text())
    if len(verdicts) != count or len(frames) != count:
        raise SystemExit(f"GAP: received {len(verdicts)} answers and {len(frames)} bilinear certificates for {count} queries")
    mutants = []
    for (source, truth, values, claimed), (verdict, detail), frame in zip(cases, verdicts, frames):
        if verdict != ("PROVED" if truth else "FALSE") or "certificate checked" not in detail:
            raise SystemExit(f"BUG: {verdict} for {source}")
        bound = re.search(r"(?m)^source (\d+) (\w+)$", frame)
        if int(bound[1]) != len(source) or bytes.fromhex(bound[2]).decode() != source:
            raise SystemExit(f"BUG: wrong source for {source}")
        header = frame[:bound.end()]+"\n"
        if truth:
            a, b = next(iter(values))
            fields = f"result false\nwitness {a} {b}\n"
        else:
            witness = re.search(r"(?m)^witness (-?\d+) (-?\d+)$", frame)
            point = tuple(map(int, witness.groups()))
            if point not in values or values[point] == claimed:
                raise SystemExit(f"BUG: invalid counterexample {point} for {source}")
            fields = "result true\n"
        mutants.append(header+fields+"end\n")
    altered = work/"inverted.cert"
    altered.write_text("\n".join(mutants))
    for path, want in ((certificate, "ACCEPTED"), (altered, "REJECTED")):
        output = checked_run([checker, path], work, path.stem+".log")
        if len(re.findall(r"^\s*\d+\. "+want+r"\b", output, re.M)) != count:
            raise SystemExit(f"BUG: expected {count} {want} responses in {path.name}")
    print(f"Seed {seed}: {count} Chebyshev oracle results and {count} rejected inversions")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("engine", type=Path)
    parser.add_argument("checker", type=Path)
    parser.add_argument("seed", type=int)
    parser.add_argument("count", type=int)
    parser.add_argument("work", type=Path)
    args = parser.parse_args()
    exercise(args.engine.resolve(), args.checker.resolve(), args.seed, args.count, args.work.resolve())
