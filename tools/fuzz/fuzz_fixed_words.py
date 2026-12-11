"""Confronta le parole con un oracolo sulle cifre di peso noto.
Uso: python3 -I fuzz_fixed_words.py MOTORE CHECKER SEME NUMERO CARTELLA
"""

import argparse
from pathlib import Path
import random
import re
import subprocess


DIGITS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def numeral(pattern, width, base):
    """Sceglie le cifre dal peso maggiore per sottrazioni sui pesi posizionali."""
    weights = [1]
    while weights[-1] * base < 1 << width:
        weights.append(weights[-1] * base)
    parts = []
    for weight in reversed(weights):
        digit = max(d for d in range(base) if d * weight <= pattern)
        pattern -= digit * weight
        parts.append(DIGITS[digit])
    return r"\mathtt{" + "".join(parts) + "}_{" + str(base) + "}"


def result(exact, width, base):
    """Il bit più alto pesa negativamente, gli altri mantengono il proprio peso."""
    mask = (1 << width) - 1
    bits = exact & mask
    wrapped = sum((bits >> i & 1) * (1 << i) for i in range(width - 1))
    wrapped -= (bits >> (width - 1)) * (1 << (width - 1))
    return f"({exact},{int(exact == wrapped)},{wrapped},{numeral(bits, width, base)})"


def requests(seed, count):
    rng = random.Random(seed)
    for _ in range(count):
        width = rng.choice((1, 2, 4, 7, 8, 24, 31, 32, 63, 64, 65, 128, 191, rng.randrange(1, 141)))
        base = rng.randrange(2, 37)
        half = 1 << (width - 1)
        low, high = -half, half - 1
        limit = r"\operatorname{WordRange}_{" + str(width) + "}"
        yield limit, "SOLVED", f"({low},{high})"
        yield limit + f"=({low},{high + 1})", "FALSE", ""
        total = 0
        terms = []
        for j in range(rng.randrange(1, 7)):
            given = rng.choice((low, high, 0, rng.randint(low, high)))
            if rng.randrange(2):
                rad = rng.randrange(2, 37)
                text = numeral(given & ((1 << width) - 1), width, rad)
            else:
                given = rng.choice((half, half + 1, abs(given), rng.getrandbits(width + 41)))
                text = str(given)
            sign = rng.choice((-1, 1))
            total += sign * given
            terms.append(("-" if sign == -1 else ("+" if j else "")) + text)
        source = r"\operatorname{Word}_{(" + f"{width},{base}" + ")}(" + "".join(terms) + ")"
        correct = result(total, width, base)
        yield source, "SOLVED", correct
        yield source + "=" + correct, "PROVED", ""
        yield source + "=" + result(total + (1 << width), width, base), "FALSE", ""
        pos = correct.rindex(r"\mathtt{") + len(r"\mathtt{")
        yield source + "=" + correct[:pos] + "0" + correct[pos:], "FALSE", ""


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
        parser.error("use a positive count and an output directory outside the repository")
    work.mkdir(parents=True, exist_ok=True)
    data = list(requests(args.seed, args.count))
    tex, cert = work / "words.tex", work / "words.cert"
    tex.write_text(r"\begin{enumerate}" + "\n" + "".join(
        r"\item $\displaystyle " + formula + "$\n" for formula, _, _ in data) + r"\end{enumerate}" + "\n")
    run = subprocess.run([args.engine.resolve(), "--certificates", cert, tex], cwd=work, text=True, capture_output=True)
    (work / "engine.log").write_text(run.stdout + run.stderr)
    results = re.findall(r"^\s*(\d+)\. (NOT PROVED|UNSUPPORTED|PROVED|FALSE|SOLVED)([^\n]*)", run.stdout, re.M)
    if len(results) != len(data):
        raise SystemExit(f"Incomplete output: {len(results)} of {len(data)}")
    errors = 0
    for i, ((formula, wanted, detail), (index, verdict, tail)) in enumerate(zip(data, results), 1):
        if int(index) != i or verdict != wanted or (detail and tail.split("checked: ")[-1] != detail):
            print(f"BUG {i} {formula}: expected {wanted} {detail}, got {verdict} {tail}")
            errors += 1
    replay = subprocess.run([args.checker.resolve(), cert], cwd=work, text=True, capture_output=True)
    (work / "checker.log").write_text(replay.stdout + replay.stderr)
    accepted = len(re.findall(r"^\s*\d+\. ACCEPTED$", replay.stdout, re.M))
    if replay.returncode or accepted != len(data):
        raise SystemExit(f"Standalone checked {accepted} certificates, expected {len(data)}")
    print(f"Seed {args.seed}: {len(data)} requests, {accepted} certificates, {errors} discrepancies")
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(main())
