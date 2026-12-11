"""Confronta le basi di porte con la chiusura esatta delle composizioni binarie.
Uso: python3 -I fuzz_boolean_bases.py MOTORE CHECKER SEME NUMERO CARTELLA
"""

import argparse
import itertools
from pathlib import Path
import random
import re
import subprocess


def complete(gates):
    """Costruisce tutte le tavole su x,y ottenibili o si ferma appena ottiene NAND."""
    available = {0, 15, 12, 10}
    tried = set()
    while True:
        previous = sorted(available)
        for width, table in gates:
            for inputs in itertools.product(previous, repeat=width):
                key = (width, table, inputs)
                if key in tried:
                    continue
                tried.add(key)
                truth = 0
                for row in range(4):
                    index = 0
                    for pin in inputs:
                        index = 2 * index + ((pin >> row) & 1)
                    truth |= ((table >> index) & 1) << row
                if truth == 7:
                    return True
                available.add(truth)
        if len(available) == len(previous):
            return False


def catalog_cases(rng, count):
    """Traspone le colonne dei segnali sui pin e crea l'insieme dei minori di ogni porta."""
    for _ in range(count):
        width, constants = rng.randrange(4), rng.randrange(2)
        rows = list(itertools.product((0, 1), repeat=width))
        signals = [tuple(row[i] for row in rows) for i in range(width)]
        if constants:
            signals += [(0,) * len(rows), (1,) * len(rows)]
        candidates = []
        descriptions = []
        for _ in range(rng.randrange(6)):
            arity, cost = rng.randrange(5), rng.randrange(5)
            words = list(itertools.product((0, 1), repeat=arity))
            outputs = [rng.randrange(2) for _ in words]
            gate = dict(zip(words, outputs))
            minors = set()
            for ports in itertools.product(signals, repeat=arity):
                columns = zip(*ports) if ports else [()] * len(rows)
                minors.add(tuple(gate[pin_state] for pin_state in columns))
            candidates.append((cost, minors))
            descriptions.append(f"({cost},{arity},(" + ",".join(map(str, outputs)) + "))")
        available = sorted({entry for _, signatures in candidates for entry in signatures})
        target = rng.choice(available) if available and rng.randrange(2) else tuple(rng.randrange(2) for _ in rows)
        options = [(cost, i + 1) for i, (cost, signatures) in enumerate(candidates) if target in signatures]
        winners = [idx for cost, idx in options if cost == min(options)[0]]
        answer = ("(" + str(min(options)[0]) + ",(" + ",".join(map(str, winners)) + "))") if winners else r"\varnothing"
        source = (rf"\operatorname{{GateCatalog}}_{{({width},{constants})}}((" + ",".join(map(str, target)) +
                  "),(" + ",".join(descriptions) + "))")
        yield source, answer
        for index in range(len(candidates) + 2):
            yield source + r"\ni" + str(index), index in winners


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
    rng = random.Random(args.seed)
    families = [[(n, table)] for n in range(4) for table in range(1 << (1 << n))]
    for _ in range(args.count):
        gates = []
        for _ in range(rng.randrange(5)):
            n = rng.randrange(5)
            gates.append((n, rng.randrange(1 << (1 << n))))
        families.append(gates)
    data = []
    for gates in families:
        words = ["(" + str(n) + ",(" + ",".join(str((t >> j) & 1) for j in range(1 << n)) + "))" for n, t in gates]
        data.append((r"\operatorname{UniversalBasis}(" + ",".join(words) + ")", complete(gates)))
    data.extend(catalog_cases(rng, args.count))
    tex = work / "bases.tex"
    proof = work / "bases.cert"
    tex.write_text(r"\begin{enumerate}" + "\n" + "".join(
        r"\item $\displaystyle " + row[0] + "$\n" for row in data) + r"\end{enumerate}" + "\n")
    run = subprocess.run([args.engine.resolve(), "--certificates", proof, tex], cwd=work, text=True, capture_output=True)
    (work / "engine.log").write_text(run.stdout + run.stderr)
    results = re.findall(r"^\s*(\d+)\. (NOT PROVED|UNSUPPORTED|PROVED|FALSE|SOLVED)([^\n]*)", run.stdout, re.M)
    if len(results) != len(data):
        raise SystemExit(f"Incomplete output: {len(results)} of {len(data)}")
    errors = 0
    for i, ((formula, expected), (idx, verdict, detail)) in enumerate(zip(data, results), 1):
        desired = "SOLVED" if isinstance(expected, str) else ("PROVED" if expected else "FALSE")
        wrong_value = desired == "SOLVED" and detail.split("certificate checked: ")[-1] != expected
        if int(idx) != i or verdict != desired or wrong_value or "certificate checked" not in detail:
            print(f"{'GAP' if verdict in ('UNSUPPORTED', 'NOT PROVED') else 'BUG'} {i} {formula}: {verdict}{detail}")
            errors += 1
    replay = subprocess.run([args.checker.resolve(), proof], cwd=work, text=True, capture_output=True)
    (work / "checker.log").write_text(replay.stdout + replay.stderr)
    accepted = len(re.findall(r"^\s*\d+\. ACCEPTED$", replay.stdout, re.M))
    if replay.returncode or accepted != len(data):
        raise SystemExit(f"Standalone checked {accepted} certificates, expected {len(data)}")
    print(f"Seed {args.seed}: {len(data)} gate families, {accepted} certificates, {errors} discrepancies")
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(main())
