"""Confronta i codici e le sindromi con tutto l'ipercubo dei messaggi.
Uso: python3 -I fuzz_binary_channels.py MOTORE CHECKER SEME NUMERO CARTELLA
"""

import argparse
from pathlib import Path
import random
import re
import subprocess


def bits(n, v):
    return format(v, f"0{n}b") if n else ""


def word(n, v):
    return r"\mathtt{" + bits(n, v) + "}"


def book(n, values):
    return "(" + ",".join(word(n, v) for v in values) + ")"


def profile(n, words):
    """Esegue visite a strati nel cubo fino a incontrare un altro messaggio."""
    if len(words) < 2:
        return r"(\bot,\bot,\bot)"
    dmin = n + 1
    for v in words:
        frontier, seen = {v}, {v}
        for d in range(1, dmin):
            frontier = {x ^ (1 << j) for j in range(n) for x in frontier} - seen
            if frontier.intersection(words):
                dmin = d
                break
            seen.update(frontier)
    return f"({dmin},{dmin - 1},{(dmin - 1) // 2})"


def verdict(holds):
    return "PROVED" if holds else "FALSE"


def cases(seed, count):
    rng = random.Random(seed)
    for _ in range(count):
        n = rng.randrange(8)
        space = list(range(1 << n))
        code = rng.sample(space, rng.randrange(min(10, len(space)) + 1))
        r = rng.choice(space)
        code_text = book(n, code)
        pr = profile(n, set(code))
        yield r"\operatorname{CodeDistance}(" + code_text + ")", "SOLVED", {pr}
        distances = [(r ^ v).bit_count() for v in code]
        minimum = min(distances, default=None)
        nearest = [i + 1 for i, d in enumerate(distances) if d == minimum]
        near = r"\operatorname{NearestCode}(" + code_text + "," + word(n, r) + ")"
        detail = r"(\bot,())" if minimum is None else f"({minimum},(" + ",".join(map(str, nearest)) + "))"
        yield near, "SOLVED", {detail}
        i = rng.randrange(len(code) + 2)
        yield near + r"\ni" + str(i), verdict(i in nearest), set()
        radius = rng.randrange(n + 3)
        ambiguous = {x for x in space if sum((x ^ v).bit_count() <= radius for v in code) >= 2}
        query = r"\operatorname{AmbiguousWord}_{" + str(radius) + "}(" + code_text + ")"
        witnesses = {word(n, x) for x in ambiguous} or {r"\varnothing"}
        yield query, "SOLVED", witnesses
        yield query + r"\ni" + word(n, r), verdict(r in ambiguous), set()
        m = rng.randrange(9)
        rows = [rng.choice(space) for _ in range(m)]
        target = rng.randrange(1 << m)
        required = bits(m, target)
        valid = [v for v in space if all(((v & h).bit_count() & 1) == int(x) for h, x in zip(rows, required))]
        args = "_{" + str(n) + "}(" + book(n, rows) + "," + word(m, target)
        parity = r"\operatorname{ParityDistance}" + args + ")"
        result = profile(n, set(valid))
        yield parity, "SOLVED", {result}
        yield parity + "=" + result, "PROVED", set()
        errors = [v ^ r for v in valid]
        d = min((v.bit_count() for v in errors), default=None)
        best = [v for v in errors if v.bit_count() == d]
        answer = r"(\bot,0,\bot)" if not best else f"({d},{len(best)},{word(n, min(best))})"
        query = r"\operatorname{SyndromeErrors}" + args + "," + word(n, r) + ")"
        yield query, "SOLVED", {answer}
        wrong = rng.choice(space)
        yield query + r"\ni" + word(n, wrong), verdict(wrong in best), set()
        if best:
            yield query + r"\ni" + word(n, rng.choice(best)), "PROVED", set()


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
    data = list(cases(args.seed, args.count))
    tex, cert = work / "channel.tex", work / "channel.cert"
    tex.write_text(r"\begin{enumerate}" + "\n" + "".join(
        r"\item $\displaystyle " + formula + "$\n" for formula, _, _ in data) + r"\end{enumerate}" + "\n")
    run = subprocess.run([args.engine.resolve(), "--certificates", cert, tex], cwd=work, text=True, capture_output=True)
    (work / "engine.log").write_text(run.stdout + run.stderr)
    results = re.findall(r"^\s*(\d+)\. (NOT PROVED|UNSUPPORTED|PROVED|FALSE|SOLVED)([^\n]*)", run.stdout, re.M)
    if len(results) != len(data):
        raise SystemExit(f"Incomplete output: {len(results)} of {len(data)}")
    errors = 0
    for i, ((formula, wanted, answers), (index, verdict_name, tail)) in enumerate(zip(data, results), 1):
        if int(index) != i or verdict_name != wanted or (answers and tail.split("checked: ")[-1] not in answers):
            print(f"BUG {i} {formula}: expected {wanted} {sorted(answers)}, got {verdict_name} {tail}")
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
