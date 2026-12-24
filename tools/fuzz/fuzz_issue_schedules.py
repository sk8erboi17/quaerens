"""Cicli di emissione delle istruzioni contro una macchina con etichette.
Uso: python3 -I fuzz_issue_schedules.py MOTORE CHECKER SEME NUMERO CARTELLA

L'oracolo tiene la riserva, le operazioni in volo e il buffer come liste, e
collega chi legge a chi scrive con etichette date all'entrata. Non cerca
stati che tornano: per il ritmo guarda le differenze fra le righe di molte
iterazioni e salta il programma se non diventano costanti. I certificati
falsi di un ritmo citano anche due iterazioni dell'avvio, con il ritmo che
darebbero se lo stato fosse tornato.
"""

import argparse
from fractions import Fraction
from pathlib import Path
import random
import re
import subprocess

INF = float("inf")


class Skip(Exception):
    """Un ritmo che non si stabilizza nella finestra dell'oracolo."""


def run(mode, wide, units, program, times):
    """Le righe [entrata, emissione, scrittura, ritiro] di tutte le iterazioni."""
    packs = program * times
    total = sum(map(len, packs))
    rows, ops, links, ready, last = [], [], [], {}, {}
    waiting, flying, buffer = [], [], []
    now = at = 0

    def usable(tag):
        return tag is None or ready.get(tag, INF) <= now

    def enter(op, seen):
        rows.append([now, None, None, None])
        ops.append(op)
        links.append([seen.get(s) for s in op[2]])
        if op[1]:
            last[op[1]] = len(rows) - 1

    def start(i):
        rows[i][1] = now
        flying.append(i)
        if not units[ops[i][0] - 1][1]:
            ready[i] = now + units[ops[i][0] - 1][0]

    while len(rows) < total or flying or waiting or (mode == 2 and buffer):
        count = 0
        while mode and at < len(packs) and count < wide[0]:
            op = packs[at][0]
            if mode == 1 and op[1] and (not usable(last.get(op[1])) or any(op[1] in ops[k][2] for k in waiting)):
                break
            if mode == 2 and len(buffer) >= wide[3]:
                break
            enter(op, dict(last))
            waiting.append(len(rows) - 1)
            buffer.append(len(rows) - 1)
            at, count = at + 1, count + 1
        used, count = {}, 0
        for i in range(len(rows) if not mode else 0):
            if rows[i][1] + units[ops[i][0] - 1][4] > now:
                used[ops[i][0]] = used.get(ops[i][0], 0) + 1
        while not mode and at < len(packs) and count < wide[1]:
            pack, need = packs[at], dict(used)
            for unit, _, _ in pack:
                need[unit] = need.get(unit, 0) + 1
            wanted = [r for _, d, s in pack for r in (*s, *([d] if d else []))]
            if any(need[u] > units[u - 1][3] for u in need) or not all(usable(last.get(r)) for r in wanted):
                break
            seen, first = dict(last), len(rows)
            for op in pack:
                enter(op, seen)
            for i in range(first, len(rows)):
                start(i)
            used, at, count = need, at + 1, count + 1
        for i in sorted(waiting):
            unit = ops[i][0]
            if count < wide[1] and rows[i][0] < now and used.get(unit, 0) < units[unit - 1][3] and all(map(usable, links[i])):
                start(i)
                waiting.remove(i)
                used[unit] = used.get(unit, 0) + 1
                count += 1
        busy = set()
        for i in sorted(flying):
            delay, hold, port, *_ = units[ops[i][0] - 1]
            port = port if ops[i][1] else 0
            if rows[i][1] + delay <= now and port not in busy:
                if port:
                    busy.add(port)
                rows[i][2] = now
                if hold:
                    ready[i] = now + 1
        flying = [i for i in flying if rows[i][2] is None]
        count = 0
        while mode == 2 and buffer and count < wide[2] and rows[buffer[0]][2] is not None and rows[buffer[0]][2] < now:
            rows[buffer.pop(0)][3] = now
            count += 1
        now += 1
    return rows


def pace(mode, wide, units, program):
    """Cicli per iterazione, dalle differenze fra iterazioni lontane."""
    times, size = 90, sum(map(len, program))
    rows = run(mode, wide, units, program, times)
    for turns in range(1, 25):
        gap = {b - a for j in range(30 * size, (times - turns) * size) for a, b in zip(rows[j][:3], rows[j + turns * size][:3])}
        if len(gap) == 1:
            return Fraction(gap.pop(), turns)
    raise Skip


def number(value):
    if value == INF:
        return r"\infty"
    value = Fraction(value)
    return str(value) if value.denominator == 1 else r"\frac{%d}{%d}" % (value.numerator, value.denominator)


def show(value):
    return "(" + ",".join(show(x) if isinstance(x, (tuple, list)) else number(x) for x in value) + ")"


def hasty(mode, wide, units, program, rate, rng):
    """Due iterazioni e il ritmo sbagliato che si legge fra le loro entrate, o None."""
    size = sum(map(len, program))
    rows = run(mode, wide, units, program, 8)
    first = rng.randrange(1, 7)
    second = rng.randrange(first + 1, 9)
    seen = Fraction(rows[second * size - 1][0] - rows[first * size - 1][0], second - first)
    return None if seen == rate else (first, second, number(seen))


def question(rng):
    """Una sorgente, la sua risposta e un'eventuale fretta di hasty()."""
    mode = rng.randrange(3)
    units = [(rng.choice([1, 1, 2, 3, 4, 7]), rng.randrange(2), rng.choice([0, 0, 1, 1, 2]), rng.choice([1, 1, 2, INF]), 1 if mode else rng.choice([1, 1, 2, 5])) for _ in range(rng.randrange(1, 4))]
    registers = rng.randrange(1, 7)
    program = []
    for _ in range(rng.randrange(1, 7)):
        pack = []
        for _ in range(rng.choice([1, 1, 2, 3]) if not mode else 1):
            op = rng.randrange(1, len(units) + 1), rng.choice([0, *range(1, registers + 1)]), tuple(rng.randrange(1, registers + 1) for _ in range(rng.randrange(3)))
            if not any(op[1] and op[1] == p[1] for p in pack) and sum(p[0] == op[0] for p in pack) < units[op[0] - 1][3]:
                pack.append(op)
        program.append(tuple(pack))
    width = lambda: rng.choice([1, 1, 2, 3, INF])
    ask = rng.random() < 0.45
    wide = (rng.choice([1, 2, 3]), width(), width(), rng.choice([1, 2, 3, 5, 8] if ask else [1, 2, 3, 5, 8, INF]))
    if not mode and ask and wide[1] == INF:
        wide = (1, 2, 1, 1)
    sub = [number(wide[1]), show(wide[:2]), show(wide)][mode]
    listed = "(" + ",".join(show(p[0]) if len(p) == 1 and rng.random() < 0.8 or mode else show(p) for p in program) + ")"
    name = ("InOrder", "Buffered", "Renamed")[mode]
    kinds = show([u if not mode and (u[4] > 1 or rng.random() < 0.2) else u[:4] for u in units])
    if ask:
        rate = pace(mode, wide, units, program)
        return r"\operatorname{%sPeriod}_{%s}(%s,%s)" % (name, sub, kinds, listed), rate, hasty(mode, wide, units, program, rate, rng)
    origin, turn, size = rng.randrange(-3, 9), rng.choice([1, 1, 2, 3, 7]), sum(map(len, program))
    rows = run(mode, wide, units, program, turn)[-size:]
    shift = origin - rows[0][0]
    return (r"\operatorname{%sRows}_{%s}(%s,(%d,%d),%s)" % (name, sub, kinds, origin, turn, listed),
            [[x + shift for x in (r[1:3] if mode == 0 else r[:3] if mode == 1 else r)] for r in rows], None)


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
    rng = random.Random(args.seed)
    questions, wanted, forged, skipped = [], [], [], 0
    while len(questions) < args.count:
        try:
            source, answer, rushed = question(rng)
        except Skip:
            skipped += 1
            continue
        shown = number(answer) if isinstance(answer, Fraction) else show(answer)
        if len(shown) > 1500:
            continue
        questions.append(source)
        wanted.append(shown)
        if rushed:
            forged.append("certificate issue-schedule\nversion 1\nsource %d %s\nrepeat %d %d\nanswer %d %s\nend\n" % (len(source), source.encode().hex(), *rushed[:2], len(rushed[2]), rushed[2].encode().hex()))
        if isinstance(answer, Fraction):
            bound = answer + rng.choice([0, 0, Fraction(1, 7), Fraction(-1, 7)])
            sign, truth = rng.choice([("=", answer == bound), (r"\ne", answer != bound), ("<", answer < bound), (">", answer > bound), (r"\le", answer <= bound), (r"\ge", answer >= bound)])
            if bound >= 0:
                questions.append(source + sign + number(bound))
                wanted.append(truth)
        else:
            digits = list(re.finditer(r"\d+", shown))
            claim = shown
            if rng.random() < 0.6:
                m = rng.choice(digits)
                claim = shown[:m.start()] + str(int(m.group()) + 1) + shown[m.end():]
            questions.append(source + "=" + claim)
            wanted.append(claim == shown)

    tex, cert, bad = work / "schedules.tex", work / "schedules.cert", work / "forged.cert"
    tex.write_text(r"\begin{enumerate}" + "\n" + "".join(r"\item $\displaystyle " + q + "$\n" for q in questions) + r"\end{enumerate}" + "\n")
    result = subprocess.run([args.engine.resolve(), "--certificates", cert, tex], cwd=work, text=True, capture_output=True)
    (work / "engine.log").write_text(result.stdout + result.stderr)
    results = re.findall(r"^\s*(\d+)\. (NOT PROVED|UNSUPPORTED|PROVED|FALSE|SOLVED)([^\n]*)", result.stdout, re.M)
    if len(results) != len(questions):
        raise SystemExit(f"Incomplete output: {len(results)} of {len(questions)}")
    errors = 0
    for i, (source, want, (index, verdict, tail)) in enumerate(zip(questions, wanted, results), 1):
        good = verdict == ("PROVED" if want else "FALSE") if isinstance(want, bool) else verdict == "SOLVED" and tail.split("checked: ")[-1].strip() == want
        if int(index) != i or not good:
            print(f"BUG {i} {source}: got {verdict} {tail}, wanted {want}")
            errors += 1
    replayed = subprocess.run([args.checker.resolve(), cert], cwd=work, text=True, capture_output=True)
    accepted = len(re.findall(r"^\s*\d+\. ACCEPTED$", replayed.stdout, re.M))
    if replayed.returncode or accepted != len(questions):
        raise SystemExit(f"Standalone checked {accepted} certificates, expected {len(questions)}")

    # Falsi: un numero cambiato nella risposta. Le iterazioni di un ritmo si
    # cambiano solo in hasty(), perché altre due possono essere giuste.
    for text in re.findall(r"^certificate issue-schedule\n.*?^end\n", cert.read_text(), re.M | re.S):
        head, length, body, tail = re.fullmatch(r"(.*^answer )(\d+) ([0-9a-f]*)(\n.*)", text, re.M | re.S).groups()
        answer = bytes.fromhex(body).decode()
        digits = list(re.finditer(r"\d+", answer))
        m = rng.choice(digits)
        near = answer[:m.start()] + str(int(m.group()) + rng.choice([1, 2])) + answer[m.end():]
        forged.append(head + "%d %s" % (len(near), near.encode().hex()) + tail)
    bad.write_text("".join(forged))
    replayed = subprocess.run([args.checker.resolve(), bad], cwd=work, text=True, capture_output=True)
    (work / "forged.log").write_text(replayed.stdout + replayed.stderr)
    rejected = len(re.findall(r"^\s*\d+\. REJECTED", replayed.stdout, re.M))
    if rejected != len(forged):
        print(f"BUG the checker rejected {rejected} of {len(forged)} forged certificates")
        errors += 1
    print(f"Seed {args.seed}: {len(questions)} requests, {skipped} skipped, {accepted} certificates, {rejected} forgeries rejected, {errors} discrepancies")
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(main())
