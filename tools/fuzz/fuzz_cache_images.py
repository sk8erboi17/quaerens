"""Verifica istantanee di cache con una memoria sparsa indicizzata per byte.
Uso: python3 -I fuzz_cache_images.py MOTORE CHECKER SEME NUMERO CARTELLA
"""

import argparse
from pathlib import Path
import random
import re
import subprocess


def requests(rng):
    """Assegna ogni parola valida al suo indirizzo assoluto, poi interroga il dizionario."""
    sets, ways, byte_count, words = rng.randint(1, 4), rng.randint(1, 3), rng.choice((1, 2, 4)), rng.randint(1, 4)
    memory = {}
    rows = []
    for index in range(sets):
        tags = rng.sample(range(11), ways)
        for tag in tags:
            valid = rng.randrange(5) != 0
            dirty = valid and rng.randrange(2)
            cells = []
            for slot in range(words):
                value = None if rng.randrange(7) == 0 else rng.randrange(1 << (8 * byte_count))
                cells.append("X" if value is None else str(value))
                if valid:
                    absolute = ((tag * sets + index) * words + slot) * byte_count
                    memory[absolute] = value
            rows.append(f"({int(valid)},{int(dirty)},{tag},({','.join(cells)}))")
    # Campiona hit, miss e parole sconosciute anche nelle stesse istantanee.
    queries = [rng.randrange(13 * sets * words) * byte_count]
    for known in (True, False):
        group = [address for address, value in memory.items() if (value is not None) == known]
        if group:
            queries.append(rng.choice(group))
    queries.append(12 * sets * words * byte_count)
    for address in dict.fromkeys(queries):
        formula = (rf"\operatorname{{CacheRead}}_{{({sets},{ways},{byte_count},{words})}}"
                   f"({address},({','.join(rows)}))")
        if address in memory and memory[address] is None:
            yield formula, "NOT PROVED", ""
            yield formula + "=0", "NOT PROVED", ""
        else:
            answer = str(memory[address]) if address in memory else r"\bot"
            wrong = r"\bot" if address in memory else "0"
            yield formula, "SOLVED", answer
            yield formula + "=" + answer, "PROVED", ""
            yield formula + "=" + wrong, "FALSE", ""


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("engine", type=Path)
    parser.add_argument("checker", type=Path)
    parser.add_argument("seed", type=int)
    parser.add_argument("count", type=int)
    parser.add_argument("work", type=Path)
    args = parser.parse_args()
    rng = random.Random(args.seed)
    work = args.work.resolve()
    work.mkdir(parents=True, exist_ok=True)
    data = [row for _ in range(args.count) for row in requests(rng)]
    tex, cert = work / "images.tex", work / "images.cert"
    tex.write_text(r"\begin{enumerate}" + "\n" + "".join(
        r"\item $\displaystyle " + formula + "$\n" for formula, _, _ in data) + r"\end{enumerate}" + "\n")
    engine = subprocess.run([args.engine.resolve(), "--certificates", cert, tex], cwd=work, text=True, capture_output=True)
    (work / "engine.log").write_text(engine.stdout + engine.stderr)
    results = re.findall(r"^\s*(\d+)\. (NOT PROVED|UNSUPPORTED|PROVED|FALSE|SOLVED)([^\n]*)", engine.stdout, re.M)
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
    expected = sum(status != "NOT PROVED" for _, status, _ in data)
    if replay.returncode or accepted != expected:
        raise SystemExit(f"Standalone checked {accepted} certificates, expected {expected}")
    print(f"Seed {args.seed}: {len(data)} requests, {accepted} certificates, {errors} discrepancies")
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(main())
