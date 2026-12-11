"""Verifica le reti con tutti i tagli e tutte le commutazioni indipendenti.
Uso: python3 -I fuzz_switch_networks.py MOTORE CHECKER SEME NUMERO CARTELLA
"""

import argparse
from functools import lru_cache
import itertools
from pathlib import Path
import random
import re
import subprocess


def tuple_text(values):
    return "(" + ",".join(map(str, values)) + ")"


def trials(seed, count):
    rng = random.Random(seed)
    for _ in range(count):
        k, n = rng.randrange(4), rng.randrange(2, 6)
        ground, supply = rng.sample(range(n), 2)
        out = rng.randrange(n)
        edges = [(rng.randrange(n), rng.randrange(n), rng.choice("np"), rng.randrange(k + 2))
                 for _ in range(rng.randrange(9))]
        cuts = [sum(1 << j for j, (u, v, _, _) in enumerate(edges) if (mask >> u ^ mask >> v) & 1)
                for mask in range(1 << n)]

        @lru_cache(maxsize=None)
        def connected(a, b, closed):
            return all(crossing & closed for side, crossing in enumerate(cuts) if (side >> a ^ side >> b) & 1)

        @lru_cache(maxsize=None)
        def drive(closed):
            if connected(ground, supply, closed):
                return "X"
            if connected(out, ground, closed):
                return "0"
            return "1" if connected(out, supply, closed) else "Z"

        def intermediate(cube):
            domains = []
            for _, _, kind, gate in edges:
                bit = 0 if gate == 0 else (1 if gate > k else cube[gate - 1])
                domains.append((0, 1) if bit == 2 else ((bit == 1) == (kind == "n"),))
            return (sum(int(active) << j for j, active in enumerate(status)) for status in itertools.product(*domains))

        def format_query(op, rails):
            return (r"\operatorname{" + op + "}_{" + tuple_text([k, n]) + "}(" + tuple_text(rails)
                    + "," + tuple_text(tuple_text(e) for e in edges) + ")")

        assignments = list(itertools.product((0, 1), repeat=k))
        stable = [next(intermediate(cube)) for cube in assignments]
        table = "".join(map(drive, stable))
        source = format_query("SwitchTable", [ground, supply, out])
        yield source, "SOLVED", r"\mathtt{" + table + "}"
        yield source + r"=\mathtt{" + table + "}", "PROVED", ""
        changed = ("1" if table[0] == "0" else "0") + table[1:]
        yield source + r"=\mathtt{" + changed + "}", "FALSE", ""
        paths = "".join("1" if connected(ground, out, mask) else "0" for mask in stable)
        yield format_query("SwitchPath", [ground, out]), "SOLVED", r"\mathtt{" + paths + "}"
        lenient = not any(v in table for v in "XZ")
        for cube in itertools.product((0, 1, 2), repeat=k):
            if not lenient:
                break
            values = {v for full, v in zip(assignments, table) if all(b == 2 or b == a for a, b in zip(full, cube))}
            if len(values) == 1 and any(drive(mask) not in values for mask in intermediate(cube)):
                lenient = False
        yield format_query("LenientSwitch", [ground, supply, out]), ("PROVED" if lenient else "FALSE"), ""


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
    data = list(trials(args.seed, args.count))
    tex, cert = work / "switches.tex", work / "switches.cert"
    tex.write_text(r"\begin{enumerate}" + "\n" + "".join(
        r"\item $\displaystyle " + formula + "$\n" for formula, _, _ in data) + r"\end{enumerate}" + "\n")
    run = subprocess.run([args.engine.resolve(), "--certificates", cert, tex], cwd=work, text=True, capture_output=True)
    (work / "engine.log").write_text(run.stdout + run.stderr)
    results = re.findall(r"^\s*(\d+)\. (NOT PROVED|UNSUPPORTED|PROVED|FALSE|SOLVED)([^\n]*)", run.stdout, re.M)
    if len(results) != len(data):
        raise SystemExit(f"Incomplete output: {len(results)} of {len(data)}")
    errors = 0
    for i, ((formula, wanted, answer), (index, verdict, tail)) in enumerate(zip(data, results), 1):
        if int(index) != i or verdict != wanted or (answer and tail.split("checked: ")[-1] != answer):
            print(f"BUG {i} {formula}: expected {wanted} {answer}, got {verdict} {tail}")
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
