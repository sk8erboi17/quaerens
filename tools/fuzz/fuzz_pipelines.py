"""Processori a stadi contro un modello che sposta le righe di stadio in stadio.
Uso: python3 -I fuzz_pipelines.py MOTORE CHECKER SEME NUMERO CARTELLA

L'oracolo non usa le distanze come formula: tiene una coda di righe fra lo
stadio di lettura e l'ultimo, e una riga resta ferma finché un operando sta
in uno stadio che non può ancora darlo. Le bolle dopo un salto sono posti
vuoti della coda. Per il processore senza controllo ogni registro porta la
lista di tutti i suoi valori con il ciclo in cui diventano leggibili.
"""

import argparse
from pathlib import Path
import random
import re
import subprocess

LIMIT = 300
BITS = 16


class Skip(Exception):
    """Programma che non termina entro il limite o ha un esito non definito."""


def program(rng):
    """Righe (condizione, destinazione, operandi, addendo) in quantità casuale."""
    size = rng.randrange(2, 8)
    lines = []
    for k in range(size - 1):
        line = []
        for _ in range(rng.choice([1, 1, 1, 2])):
            kind = rng.random()
            sources = [rng.randrange(4) for _ in range(rng.randrange(3))]
            test = (rng.randrange(4), rng.choice(["=", r"\ne", "<", r"\ge"]), rng.randrange(4)) if rng.random() < (0.8 if kind < 0.25 else 0.15) else None
            if kind < 0.25:
                line.append((test, "p", [], rng.randrange(size)))
            elif kind < 0.5:
                line.append((test, ("load", rng.randrange(4)), sources[:1], 100 + rng.randrange(3)))
            elif kind < 0.6:
                line.append((test, ("store", 100 + rng.randrange(3)), sources, rng.randrange(5)))
            else:
                line.append((test, ("reg", rng.randrange(4)), sources, rng.randrange(-3, 5)))
        places = [t[1] if t[1] == "p" else ("r" if t[1][0] != "store" else "m", t[1][1]) for t in line]
        if len(set(places)) < len(places):
            line = line[:1]
        lines.append(line)
    return lines + [[]]


def text(lines):
    rows = []
    for k, line in enumerate(lines):
        parts = [str(k)]
        for test, place, sources, extra in line:
            body = "".join("r_%d+" % s for s in sources) + str(extra) if extra >= 0 else "".join("r_%d+" % s for s in sources) + "0-%d" % -extra
            if place == "p":
                write = r"p\leftarrow %d" % extra
            elif place[0] == "load":
                write = r"r_%d\leftarrow m_{%s}" % (place[1], body)
            elif place[0] == "store":
                write = r"m_{%d}\leftarrow %s" % (place[1], body)
            else:
                write = r"r_%d\leftarrow %s" % (place[1], body)
            parts.append((r"r_%d%s %d\implies " % test if test else "") + write)
        rows.append("(" + ",".join(parts) + ")")
    return "(" + ",".join(rows) + ")"


def signed(value):
    return value - 2 ** BITS if value >= 2 ** (BITS - 1) else value


def effects(line, regs, memory):
    """Gli effetti della riga nello stato dato: destinazione, valore."""
    out = []
    for test, place, sources, extra in line:
        if test:
            a, b = signed(regs[test[0]]), test[2]
            if not {"=": a == b, r"\ne": a != b, "<": a < b, r"\ge": a >= b}[test[1]]:
                continue
        value = (sum(regs[s] for s in sources) + extra) % 2 ** BITS
        if place != "p" and place[0] == "load":
            value = memory.setdefault(value, 0)
        out.append((place, value))
    return out


def names(line):
    return sorted({s for t in line for s in t[2]} | {t[0][0] for t in line if t[0]})


def interlocked(lines, regs, result, load, branch, first, stop, times):
    """Righe, provenienze e conti, un ciclo per volta."""
    regs, memory, pc, cycle = list(regs), {}, 0, first
    behind = []        # righe già lette, la più recente in testa; None è un posto vuoto
    rows, sources, stalled, annulled, executed = [], [], 0, 0, 0
    while True:
        line, enter = lines[pc], cycle
        while True:
            # Un operando è pronto se la sua scrittura è abbastanza lontana.
            waits = False
            for r in names(line):
                for depth, old in enumerate(behind, 1):
                    kinds = [k for k, i in old if i == r] if old else []
                    if kinds:
                        waits |= depth < (load if kinds[0] == "load" else result)
                        break
            if not waits:
                break
            behind.insert(0, None)
            stalled += 1
            cycle += 1
        if times and pc == stop:
            times -= 1
            if not times:
                return rows, sources, (executed, stalled, annulled)
        if not line:
            if times:
                raise Skip
            return rows, sources, (executed, stalled, annulled)
        rows.append((pc, enter, cycle))
        for r in names(line):
            far = [depth for depth, old in enumerate(behind, 1) if old and any(i == r for _, i in old)]
            sources.append((cycle, r, far[0] if far else 0))
        done = effects(line, regs, memory)
        executed += 1
        if executed > LIMIT:
            raise Skip
        pc += 1
        for place, value in done:
            if place == "p":
                pc = value
            elif place[0] == "store":
                memory[place[1]] = value
            else:
                regs[place[1]] = value
        behind.insert(0, [place for place, _ in done if place != "p" and place[0] != "store"])
        cycle += 1
        if any(place == "p" for place, _ in done):
            behind[:0] = [None] * (branch - 1)
            cycle += branch - 1
            annulled += branch - 1


def exposed(lines, regs, result, load, branch, extra):
    """Valori finali senza controllo delle distanze."""
    story = [[(-1000, v)] for v in regs]
    memory, pc, cycle, target, left, steps = {}, 0, 0, None, 0, 0
    while lines[pc]:
        now = [[v for ready, v in s if ready <= cycle][-1] for s in story]
        done = effects(lines[pc], now, memory)
        steps += 1
        if steps > LIMIT:
            raise Skip
        jump = None
        for place, value in done:
            if place == "p":
                jump = value
            elif place[0] == "store":
                memory[place[1]] = value
            else:
                story[place[1]].append((cycle + (load if place[0] == "load" else result), value))
        pc += 1
        cycle += 1
        if left:
            if jump is not None:
                raise Skip
            left -= 1
        elif jump is not None:
            target, left = jump, extra
        if target is not None and not left:
            pc, target = target, None
            cycle += branch - 1 - extra
        elif left and not lines[pc]:
            raise Skip
    return [s[-1][1] for s in story]


def show(value):
    return "(" + ",".join(show(x) if isinstance(x, (tuple, list)) else str(x) for x in value) + ")"


def certificate(source, answer):
    return "certificate pipeline-run\nversion 1\nsource %d %s\nanswer %d %s\nend\n" % (
        len(source), source.encode().hex(), len(answer), answer.encode().hex())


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
    questions, wanted, forged = [], [], []
    while len(questions) < args.count:
        lines = program(rng)
        regs = [rng.randrange(6) for _ in range(4)]
        result, load, branch = rng.randrange(1, 6), rng.randrange(1, 7), rng.randrange(1, 5)
        first = rng.randrange(1, 200)
        state = "(p=0,m=0,%s)" % ",".join("r_%d=%d" % x for x in enumerate(regs))
        body = state + "," + text(lines)
        limit = (rng.randrange(len(lines)), rng.randrange(1, 4)) if rng.random() < 0.3 else (0, 0)
        kind = rng.randrange(4)
        try:
            if kind == 3:
                extra = rng.randrange(branch)
                answer = exposed(lines, regs, result, load, branch, extra)
                source = r"\operatorname{ExposedRun}_{(%d,1,%d,%d,%d,%d)}(%s,(r_0,r_1,r_2,r_3))" % (BITS, result, load, branch, extra, body)
            else:
                answer = interlocked(lines, regs, result, load, branch, first, *limit)[kind]
                source = r"\operatorname{%s}_{(%d,1,%d,%d,%d%s)}(%s%s)" % (
                    ("PipelineRows", "PipelineSources", "PipelineCounts")[kind], BITS, result, load, branch,
                    ",%d,%d" % limit if limit[1] else "", "" if kind == 2 else "%d," % first, body)
        except Skip:
            continue
        if len(answer) > 60:
            continue
        questions.append(source)
        wanted.append(show(answer))
        # Un numero spostato di uno, una riga in meno, una in più.
        flat = show(answer)
        digits = [m for m in re.finditer(r"\d+", flat)]
        near = flat
        if digits:
            m = rng.choice(digits)
            near = flat[:m.start()] + str(int(m.group()) + rng.choice([1, 2])) + flat[m.end():]
            forged.append(certificate(source, near))
        if kind < 2 and answer:
            forged += [certificate(source, show(answer[:-1])), certificate(source, show(list(answer) + [answer[-1]]))]
        claim = flat if rng.random() < 0.5 else near
        questions.append(source + "=" + claim)
        wanted.append(claim == flat)

    tex, cert, bad = work / "pipes.tex", work / "pipes.cert", work / "forged.cert"
    tex.write_text(r"\begin{enumerate}" + "\n" + "".join(r"\item $\displaystyle " + q + "$\n" for q in questions) + r"\end{enumerate}" + "\n")
    result = subprocess.run([args.engine.resolve(), "--certificates", cert, tex], cwd=work, text=True, capture_output=True)
    (work / "engine.log").write_text(result.stdout + result.stderr)
    results = re.findall(r"^\s*(\d+)\. (NOT PROVED|UNSUPPORTED|PROVED|FALSE|SOLVED)([^\n]*)", result.stdout, re.M)
    if len(results) != len(questions):
        raise SystemExit(f"Incomplete output: {len(results)} of {len(questions)}")
    errors = 0
    for i, (question, want, (index, verdict, tail)) in enumerate(zip(questions, wanted, results), 1):
        good = verdict == ("PROVED" if want else "FALSE") if isinstance(want, bool) else verdict == "SOLVED" and tail.split("checked: ")[-1].strip() == want
        if int(index) != i or not good:
            print(f"BUG {i} {question}: got {verdict} {tail}, wanted {want}")
            errors += 1
    replayed = subprocess.run([args.checker.resolve(), cert], cwd=work, text=True, capture_output=True)
    accepted = len(re.findall(r"^\s*\d+\. ACCEPTED$", replayed.stdout, re.M))
    if replayed.returncode or accepted != len(questions):
        raise SystemExit(f"Standalone checked {accepted} certificates, expected {len(questions)}")
    bad.write_text("".join(forged))
    replayed = subprocess.run([args.checker.resolve(), bad], cwd=work, text=True, capture_output=True)
    (work / "forged.log").write_text(replayed.stdout + replayed.stderr)
    rejected = len(re.findall(r"^\s*\d+\. REJECTED", replayed.stdout, re.M))
    if rejected != len(forged):
        print(f"BUG the checker rejected {rejected} of {len(forged)} forged certificates")
        errors += 1
    print(f"Seed {args.seed}: {len(questions)} requests, {accepted} certificates, {rejected} forgeries rejected, {errors} discrepancies")
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(main())
