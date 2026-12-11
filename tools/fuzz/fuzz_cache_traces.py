"""Verifica tracce LRU e FIFO mediante distanze di riuso nella storia completa.
Uso: python3 -I fuzz_cache_traces.py MOTORE CHECKER SEME NUMERO CARTELLA
"""

import argparse
from fractions import Fraction
from pathlib import Path
import random
import re
import subprocess


def observe(events, geometry, periodic, fifo=False):
    """I blocchi distinti successivi all'ultimo uso determinano ogni miss."""
    sets, ways, line = geometry
    history = []
    rows = []
    counts = [0] * 7
    for _ in range(5 if periodic else 1):
        counts = [0] * 7
        rows = []
        for kind, address in events:
            block = address // line
            recent = []
            for old, _, filled, _ in reversed(history):
                if fifo and not filled:
                    continue
                if old % sets == block % sets and old not in recent:
                    recent.append(old)
                if len(recent) == ways:
                    break
            miss = block not in recent
            k = 2 * "irw".index(kind)
            counts[k] += 1
            counts[k + 1] += miss
            if miss and len(recent) < ways:
                way = len(recent)
            else:
                target = recent[-1] if miss else block
                way = next(way for old, _, _, way in reversed(history) if old == target)
            if miss and len(recent) == ways:
                victim = recent[-1]
                for old, mode, fetched, _ in reversed(history):
                    if old != victim:
                        continue
                    if mode == "w":
                        counts[6] += 1
                        break
                    if fetched:
                        break
            history.append((block, kind, miss, way))
            rows.append((int(not miss), block % sets, way, block))
    hits = len(events) - sum(counts[1:6:2])
    return counts, (Fraction(hits, len(events)) if events else None), rows


def render(counts, fraction):
    if fraction is None:
        ratio = r"\bot"
    elif fraction.denominator == 1:
        ratio = str(fraction.numerator)
    else:
        ratio = r"\frac{" + str(fraction.numerator) + "}{" + str(fraction.denominator) + "}"
    return "(" + ",".join(map(str, counts)) + "," + ratio + ")"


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
    data = []
    for _ in range(args.count):
        sets, ways, line = rng.randrange(1, 7), rng.randrange(1, 5), rng.randrange(1, 9)
        events = [(rng.choice("irw"), rng.randrange(0, 27) * line + rng.randrange(line)) for _ in range(rng.randrange(29))]
        encoded = [f"({kind},{a})" for kind, a in events]
        if rng.randrange(2):
            cut = rng.randrange(len(events) + 1)
            iterations = rng.randrange(7)
            templates = [(rng.choice("irw"), rng.randrange(24, 45), rng.randrange(-4, 5))
                         for _ in range(rng.randrange(5))]
            expanded = [(k, start + t * step) for t in range(iterations) for k, start, step in templates]
            events[cut:cut] = expanded
            terms = ",".join(f"({k},{a},{d})" for k, a, d in templates)
            encoded.insert(cut, r"\operatorname{Stride}_{" + str(iterations) + "}(" + terms + ")")
        periodic = rng.randrange(2)
        op = "SteadyLRU" if periodic else "LRU"
        source = (r"\operatorname{" + op + "}_{(" + f"{sets},{ways},{line}" + ")}("
                  + ",".join(encoded) + ")")
        counts, ratio, _ = observe(events, (sets, ways, line), periodic)
        actual = render(counts, ratio)
        data += [(source, "SOLVED", actual), (source + "=" + actual, "PROVED", "")]
        if rng.randrange(8) == 7:
            wrong = render(counts, Fraction(0) if ratio is None else ratio + 1)
        else:
            counts[rng.randrange(7)] += 1
            wrong = render(counts, ratio)
        data.append((source + "=" + wrong, "FALSE", ""))
        if not periodic:
            for fifo in (False, True):
                counts, ratio, rows = observe(events, (sets, ways, line), False, fifo)
                name = "FIFO" if fifo else "LRU"
                if fifo:
                    data.append((source.replace("LRU", name), "SOLVED", render(counts, ratio)))
                query = source.replace("LRU", name + "Rows")
                def as_table(items):
                    return "(" + ",".join("(" + ",".join(map(str, row)) + ")" for row in items) + ")"
                answer = as_table(rows)
                data.append((query, "SOLVED", answer))
                data.append((query + "=" + answer, "PROVED", ""))
                wrong_rows = rows.copy()
                if not rows or rng.randrange(3) == 0:
                    wrong_rows.append((0, 0, 0, 0))
                else:
                    where, column = rng.randrange(len(rows)), rng.randrange(4)
                    row = list(rows[where])
                    row[column] += 1
                    wrong_rows[where] = tuple(row)
                data.append((query + "=" + as_table(wrong_rows), "FALSE", ""))
                selected = rng.randrange(sets)
                locations = [(0, i, 0, 0) for i in range(ways)]
                for (kind, address), (hit, set_index, way, block) in zip(events, rows):
                    if selected == set_index:
                        dirty = kind == "w" or (hit and locations[way][3])
                        locations[way] = (1, way, block * line, int(dirty))
                table = as_table(locations)
                source_set = source.replace("LRU", name + "Set").replace(")}(", "," + str(selected) + ")}(", 1)
                data.append((source_set, "SOLVED", table))
                wrong_set = locations.copy()
                valid, way, address, dirty = wrong_set[-1]
                wrong_set[-1] = (valid, way, address, 1 - dirty)
                data.append((source_set + "=" + as_table(wrong_set), "FALSE", ""))
                start = rng.randrange(len(events) + 3)
                prefix, _, _ = observe(events[:start], (sets, ways, line), False, fifo)
                window = [total - warm for total, warm in zip(counts, prefix)]
                accesses = sum(window[:6:2])
                fraction = Fraction(accesses - sum(window[1:6:2]), accesses) if accesses else None
                source_window = source.replace("LRU", name + "After").replace(")}(", "," + str(start) + ")}(", 1)
                data.append((source_window, "SOLVED", render(window, fraction)))
    tex = work / "traces.tex"
    proof = work / "traces.cert"
    tex.write_text(r"\begin{enumerate}" + "\n" + "".join(
        r"\item $\displaystyle " + row[0] + "$\n" for row in data) + r"\end{enumerate}" + "\n")
    run = subprocess.run([args.engine.resolve(), "--certificates", proof, tex], cwd=work, text=True, capture_output=True)
    (work / "engine.log").write_text(run.stdout + run.stderr)
    results = re.findall(r"^\s*(\d+)\. (NOT PROVED|UNSUPPORTED|PROVED|FALSE|SOLVED)([^\n]*)", run.stdout, re.M)
    if len(results) != len(data):
        raise SystemExit(f"Incomplete output: {len(results)} of {len(data)}")
    errors = 0
    for i, ((formula, expected, answer), (idx, verdict, detail)) in enumerate(zip(data, results), 1):
        if int(idx) != i or verdict != expected or (answer and detail.split("certificate checked: ")[-1] != answer):
            print(f"{'GAP' if verdict in ('UNSUPPORTED', 'NOT PROVED') else 'BUG'} {i} {formula}: {verdict}{detail}")
            errors += 1
    replay = subprocess.run([args.checker.resolve(), proof], cwd=work, text=True, capture_output=True)
    (work / "checker.log").write_text(replay.stdout + replay.stderr)
    accepted = len(re.findall(r"^\s*\d+\. ACCEPTED$", replay.stdout, re.M))
    if replay.returncode or accepted != len(data):
        raise SystemExit(f"Standalone checked {accepted} certificates, expected {len(data)}")
    print(f"Seed {args.seed}: {len(data)} requests, {accepted} certificates, {errors} discrepancies")
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(main())
