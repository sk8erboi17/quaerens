"""Confronta le classi di Moore con la raggiungibilità sul prodotto di due stati.
Uso: python3 -I fuzz_moore_partitions.py MOTORE CHECKER SEME NUMERO CARTELLA
"""

import argparse
from collections import deque
from pathlib import Path
import random
import re
import subprocess


def equivalent(rows, first, second):
    """Segue le due esecuzioni finché trova uscite diverse o esaurisce le coppie raggiungibili."""
    seen = {(first, second)}
    queue = deque(seen)
    while queue:
        left, right = queue.popleft()
        if rows[left][0] != rows[right][0]:
            return False
        for successor in zip(rows[left][1], rows[right][1]):
            if successor not in seen:
                seen.add(successor)
                queue.append(successor)
    return True


def cases(rng, count):
    for _ in range(count):
        size, arity = rng.randrange(9), rng.randrange(4)
        outputs = rng.randint(1, 4)
        rows = [(rng.randrange(outputs), tuple(rng.randrange(size) for _ in range(arity))) for _ in range(size)]
        if size > 1 and rng.randrange(3) == 0:
            rows[-1] = rows[rng.randrange(size - 1)]
        source = (rf"\operatorname{{MoorePartition}}_{{{arity}}}(" + ",".join(
            f"({out},(" + ",".join(str(s + 1) for s in edges) + "))" for out, edges in rows) + ")")
        groups = []
        for i in range(size):
            group = next((g for g in groups if equivalent(rows, i, g[0])), None)
            if group is None:
                groups.append([i])
            else:
                group.append(i)
        result = "(" + ",".join("(" + ",".join(str(j + 1) for j in g) + ")" for g in groups) + ")"
        yield source, "SOLVED", result
        for _ in range(min(size * size, 6)):
            i, j = rng.randrange(size), rng.randrange(size)
            yield source + rf"\ni({i+1},{j+1})", "PROVED" if equivalent(rows, i, j) else "FALSE", ""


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
    tex, cert = work / "machines.tex", work / "machines.cert"
    tex.write_text(r"\begin{enumerate}" + "\n" + "".join(
        r"\item $\displaystyle " + formula + "$\n" for formula, _, _ in data) + r"\end{enumerate}" + "\n")
    run = subprocess.run([args.engine.resolve(), "--certificates", cert, tex], cwd=work, text=True, capture_output=True)
    (work / "engine.log").write_text(run.stdout + run.stderr)
    results = re.findall(r"^\s*(\d+)\. (NOT PROVED|UNSUPPORTED|PROVED|FALSE|SOLVED)([^\n]*)", run.stdout, re.M)
    if len(results) != len(data):
        raise SystemExit(f"Incomplete output: {len(results)} of {len(data)}")
    errors = 0
    for i, ((source, expected, answer), (index, verdict, detail)) in enumerate(zip(data, results), 1):
        if int(index) != i or verdict != expected or (answer and detail.split("certificate checked: ")[-1] != answer):
            print(f"BUG {i} {source}: expected {expected} {answer}, got {verdict}{detail}")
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
