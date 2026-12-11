"""Confronta i profili con l'enumerazione completa delle tavole compatibili.
Uso: python3 -I fuzz_cmos_profiles.py MOTORE CHECKER SEME NUMERO CARTELLA
"""

import argparse
from functools import lru_cache
import itertools
from pathlib import Path
import random
import re
import subprocess


@lru_cache(maxsize=None)
def realizable_tables(arity):
    rows = tuple(itertools.product((0, 1), repeat=arity))
    comparable = tuple(
        (i, j) for i in range(len(rows)) for j in range(i + 1, len(rows))
        if all(a <= b for a, b in zip(rows[i], rows[j]))
    )
    result = []
    for inside in itertools.product((0, 1), repeat=len(rows) - 2):
        table = (1, *inside, 0)
        if all(table[i] >= table[j] for i, j in comparable):
            result.append(table)
    return result


def oracle(tables, observed, relations):
    # L'oracolo enumera tavole intere e accumula i bit possibili, senza
    # usare implicazioni, componenti forti o il verificatore.
    compatible = [
        table for table in tables
        if all(a == "X" or int(a) == b for a, b in zip(observed, table))
        and all((table[i] != table[j]) == bool(parity) for i, j, parity in relations)
    ]
    if not compatible:
        return r"\varnothing"
    columns = [set(values) for values in zip(*compatible)]
    return r"\mathtt{" + "".join("X" if len(bits) == 2 else str(next(iter(bits))) for bits in columns) + "}"


def trials(seed, count):
    rng = random.Random(seed)
    for case in range(count):
        arity = case % 4 + 1
        rows = 2 ** arity
        tables = realizable_tables(arity)
        anchor = rng.choice(tables)
        feasible = case % 7 != 0
        observed = "".join(
            "X" if rng.random() < 0.65 else str(anchor[i] if feasible else rng.randrange(2))
            for i in range(rows)
        )
        relations = []
        for _ in range(rng.randrange(7)):
            i, j = rng.randrange(rows), rng.randrange(rows)
            parity = anchor[i] ^ anchor[j] if feasible else rng.randrange(2)
            relations.append((i, j, parity))
        relation_text = ",".join(f"({a},{b},{c})" for a, b, c in relations)
        suffix = ",(" + relation_text + ")" if relations or case % 2 else ""
        source = rf"\operatorname{{CMOSProfile}}_{{{arity}}}(\mathtt{{{observed}}}{suffix})"
        answer = oracle(tables, observed, relations)
        if answer == r"\varnothing":
            wrong = r"\mathtt{1" + "X" * (rows - 2) + "0}"
        else:
            row = rng.randrange(rows)
            offset = len(r"\mathtt{") + row
            other = rng.choice([bit for bit in "01X" if bit != answer[offset]])
            wrong = answer[:offset] + other + answer[offset + 1:]
        yield source, "SOLVED", answer, wrong
        yield source + "=" + answer, "PROVED", answer, wrong
        yield source + "=" + wrong, "FALSE", answer, wrong


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("engine", type=Path)
    parser.add_argument("checker", type=Path)
    parser.add_argument("seed", type=int)
    parser.add_argument("count", type=int)
    parser.add_argument("work", type=Path)
    args = parser.parse_args()
    work = args.work.resolve()
    root = Path(__file__).resolve().parents[2]
    if args.count < 1 or work == root or root in work.parents:
        parser.error("use a positive count and an output directory outside the repository")
    work.mkdir(parents=True, exist_ok=True)
    data = list(trials(args.seed, args.count))
    tex, cert = work / "profiles.tex", work / "profiles.cert"
    tex.write_text(r"\begin{enumerate}" + "\n" + "".join(
        r"\item $\displaystyle " + source + "$\n" for source, _, _, _ in data
    ) + r"\end{enumerate}" + "\n")
    run = subprocess.run(
        [args.engine.resolve(), "--certificates", cert, tex], cwd=work, text=True, capture_output=True,
    )
    (work / "engine.log").write_text(run.stdout + run.stderr)
    results = re.findall(r"^\s*(\d+)\. (NOT PROVED|UNSUPPORTED|PROVED|FALSE|SOLVED)([^\n]*)", run.stdout, re.M)
    if run.returncode not in (0, 1) or len(results) != len(data):
        raise SystemExit(f"Incomplete output: {len(results)} of {len(data)}")
    errors = 0
    for i, ((source, verdict, answer, _), (index, actual, tail)) in enumerate(zip(data, results), 1):
        if int(index) != i or verdict != actual or (verdict == "SOLVED" and tail.split("checked: ")[-1] != answer):
            print(f"BUG {i} {source}: expected {verdict} {answer}, got {actual}{tail}")
            errors += 1
    if errors:
        return 1

    replay = subprocess.run([args.checker.resolve(), cert], cwd=work, text=True, capture_output=True)
    (work / "checker.log").write_text(replay.stdout + replay.stderr)
    accepted = len(re.findall(r"^\s*\d+\. ACCEPTED$", replay.stdout, re.M))
    if replay.returncode or accepted != len(data):
        raise SystemExit(f"Standalone checked {accepted} certificates, expected {len(data)}")
    mutations = work / "altered.cert"
    answers = iter(row[3].encode("ascii") for row in data)

    def replace_answer(match):
        wrong = next(answers)
        return f"answer {len(wrong)} {wrong.hex()}"

    altered, count_altered = re.subn(r"^answer \d+ [a-f0-9]+$", replace_answer, cert.read_text(), flags=re.M)
    if count_altered != len(data):
        raise SystemExit(f"Altered {count_altered} certificates, expected {len(data)}")
    mutations.write_text(altered)
    replay = subprocess.run([args.checker.resolve(), mutations], cwd=work, text=True, capture_output=True)
    (work / "mutations.log").write_text(replay.stdout + replay.stderr)
    rejected = len(re.findall(r"^\s*\d+\. REJECTED(?:\b|$)", replay.stdout, re.M))
    if rejected != len(data):
        print(f"BUG Standalone rejected {rejected} of {len(data)} modified profiles")
        return 1
    print(f"Seed {args.seed}: {accepted} checked profiles, {rejected} false answers rejected")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
