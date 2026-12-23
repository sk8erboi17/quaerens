"""Programmi a memoria condivisa contro le permutazioni di ogni filo.
Uso: python3 -I fuzz_shared_memory.py MOTORE CHECKER SEME NUMERO CARTELLA

L'oracolo non visita gli stati della macchina rilassata. Elenca le
permutazioni ammesse delle istruzioni di ogni filo, con i registri
rinominati nel testo, e intreccia ogni scelta come un programma
sequenziale. Il minimo delle barriere prova tutte le disposizioni in ordine
di grandezza. I certificati falsi affermano sempre qualcosa di falso.
"""

import argparse
import itertools
from pathlib import Path
import random
import re
import subprocess

BITS = 8
PAIRS = ("rr", "rw", "wr", "ww")


class Step:
    """Trasferimenti contemporanei (test, destinazione, operandi, addendo)."""

    def __init__(self, moves):
        self.moves = moves
        self.uses = {x[1] for t in moves for x in t[2] if x[0] == "r"} | {t[0][0] for t in moves if t[0]}
        self.uses |= {t[1][1] for t in moves if t[0] and t[1][0] == "r"}
        self.loads = {x[1] for t in moves for x in t[2] if x[0] == "m"}
        self.sets = {t[1][1] for t in moves if t[1][0] == "r"}
        self.stores = {t[1][1] for t in moves if t[1][0] == "m"}
        self.kinds = ("r" if self.loads else "") + ("w" if self.stores else "")

    def run(self, regs, memory):
        """Registri scritti dal passo e memoria dopo di lui."""
        out, after = {r: regs[r] for r in self.sets}, dict(memory)
        for test, place, sources, extra in self.moves:
            if test and (regs[test[0]] == test[2]) != (test[1] == "="):
                continue
            value = (sum(regs[i] if k == "r" else memory[i] for k, i in sources) + extra) % 2 ** BITS
            (out if place[0] == "r" else after)[place[1]] = value
        return out, after

    def text(self):
        parts = []
        for test, place, sources, extra in self.moves:
            body = "+".join(["%s_%d" % x for x in sources] + ([str(extra)] if extra or not sources else []))
            parts.append((r"r_%d%s %d\implies " % test if test else "") + r"%s_%d\leftarrow %s" % (*place, body))
        return parts[0] if len(parts) == 1 else "(" + ",".join(parts) + ")"


def step(rng, cells):
    cell, reg, kind = rng.randrange(cells), rng.randrange(1, 3), rng.random()
    if kind < 0.36:
        return Step([(None, ("r", reg), [("m", cell)], 0)])
    if kind < 0.56:
        return Step([(None, ("m", cell), [], rng.randrange(1, 4))])
    if kind < 0.72:
        return Step([(None, ("m", cell), [("r", reg)], rng.randrange(2))])
    if kind < 0.8:
        return Step([(None, ("r", reg), [("r", rng.randrange(1, 3))], rng.randrange(1, 3))])
    if kind < 0.88:
        return Step([(None, ("r", reg), [("m", cell)], 0), (None, ("m", cell), [], rng.randrange(1, 4))])
    if kind < 0.94:
        return Step([((reg, rng.choice(["=", r"\ne"]), rng.randrange(2)), ("m", cell), [], rng.randrange(1, 4))])
    return Step([((reg, rng.choice(["=", r"\ne"]), rng.randrange(2)), ("r", 3 - reg), [("m", cell)], 1)])


def constraints(thread, relaxed):
    """Passi del filo e coppie (prima, dopo) che nessuna esecuzione scambia."""
    where = [k for k, x in enumerate(thread) if isinstance(x, Step)]
    steps, fixed = [thread[k] for k in where], set()
    for b, x in enumerate(steps):
        for r in x.uses:
            writers = [a for a in range(b) if r in steps[a].sets]
            fixed |= {(writers[-1], b)} if writers else set()
        for a in range(b):
            y, between = steps[a], [f for f in thread[where[a]:where[b]] if not isinstance(f, Step)]
            pairs = {p + q for p in y.kinds for q in x.kinds}
            if (y.loads | y.stores) & (x.loads | x.stores) or any(p not in relaxed or any(p in f for f in between) for p in pairs):
                fixed.add((a, b))
    return steps, fixed


def outcomes(threads, relaxed, cells, asked):
    ready = []
    for thread in threads:
        steps, fixed = constraints(thread, relaxed)
        source = [{r: max([a for a in range(b) if r in steps[a].sets], default=None) for r in x.uses} for b, x in enumerate(steps)]
        orders = {}
        for order in itertools.permutations(range(len(steps))):
            turn = {b: k for k, b in enumerate(order)}
            if all(turn[a] < turn[b] for a, b in fixed):
                orders.setdefault(tuple(b for b in order if steps[b].kinds), order)
        ready.append((steps, source, list(orders.values())))
    result = set()
    for choice in itertools.product(*[x[2] for x in ready]):
        seen, stack = set(), [((0,) * len(threads), (), (0,) * cells)]
        while stack:
            at, values, memory = stack.pop()
            if (at, values, memory) in seen:
                continue
            seen.add((at, values, memory))
            known, moved = dict(values), False
            for t, order in enumerate(choice):
                if at[t] == len(order):
                    continue
                moved, b = True, order[at[t]]
                steps, source, _ = ready[t]
                regs = {r: 0 if a is None else known[t, a, r] for r, a in source[b].items()}
                out, after = steps[b].run({**{1: 0, 2: 0}, **regs}, dict(enumerate(memory)))
                fresh = {**known, **{(t, b, r): v for r, v in out.items()}}
                stack.append((at[:t] + (at[t] + 1,) + at[t + 1:], tuple(sorted(fresh.items())), tuple(after[c] for c in range(cells))))
            if not moved:
                final = []
                for kind, i, r in asked:
                    writers = [a for a, x in enumerate(ready[i][0]) if r in x.sets] if kind == "r" else []
                    final.append(memory[i] if kind == "m" else known[i, writers[-1], r] if writers else 0)
                result.add(tuple(final))
    return result


def place(threads, fences, pick):
    """I fili con le barriere scelte, ognuna (filo, passi prima, tipo)."""
    out = []
    for t, thread in enumerate(threads):
        fresh, count = [], 0
        for x in thread:
            if isinstance(x, Step):
                fresh += [fences[f] for tt, k, f in pick if tt == t and k == count]
                count += 1
            fresh.append(x)
        out.append(fresh)
    return out


def least(threads, relaxed, fences, cells, asked):
    goal = outcomes(threads, set(), cells, asked)
    sites = [(t, k, f) for t, thread in enumerate(threads) for k in range(1, sum(isinstance(x, Step) for x in thread)) for f in range(len(fences))]
    everything = outcomes(place(threads, fences, sites), relaxed, cells, asked)
    if everything != goal:
        return None
    for size in range(len(sites) + 1):
        for pick in itertools.combinations(sites, size):
            if outcomes(place(threads, fences, pick), relaxed, cells, asked) == goal:
                return size


def show_pairs(pairs):
    return r"\{" + ",".join("(%s,%s)" % tuple(p) for p in PAIRS if p in pairs) + r"\}" if pairs else r"\varnothing"


def show(values):
    return r"\{" + ",".join("(" + ",".join(map(str, v)) + ")" for v in sorted(values)) + r"\}"


def certificate(family, source, answer):
    return "certificate %s\nversion 1\nsource %d %s\nanswer %d %s\nend\n" % (family, len(source), source.encode().hex(), len(answer), answer.encode().hex())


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
        cells = rng.randrange(1, 4)
        threads = [[step(rng, cells) for _ in range(rng.randrange(1, 5))] for _ in range(rng.choice([2, 2, 2, 3]))]
        relaxed = rng.choice([set(), {"wr"}, {"wr", "ww"}, set(PAIRS), {p for p in PAIRS if rng.random() < 0.5}])
        if rng.random() < 0.3:
            t = rng.choice(threads)
            t.insert(rng.randrange(len(t)), {p for p in PAIRS if rng.random() < 0.5} or {"wr"})
        asked = [rng.choice([("m", rng.randrange(cells), 0), ("r", rng.randrange(len(threads)), rng.randrange(1, 3))]) for _ in range(rng.randrange(1, 4))]
        shown = ",".join("m_%d" % i if k == "m" else "r_{%d,%d}" % (i + 1, r) for k, i, r in asked)
        body = "((m=0,r=0),(%s),(%s))" % (",".join("(" + ",".join(x.text() if isinstance(x, Step) else show_pairs(x) for x in t) + ")" for t in threads), shown)
        if rng.random() < 0.3 and sum(len(t) for t in threads) < 8:
            fences = rng.choice([[{p} for p in PAIRS], [set(PAIRS)], [{"wr"}, {"rr", "ww"}], [{rng.choice(PAIRS)}]])
            if len(fences) == 4 and sum(len(t) for t in threads) > 6:
                fences = fences[:2]
            count = least(threads, relaxed, fences, cells, asked)
            source = r"\operatorname{MinFences}_{(%d,1,%s,(%s))}%s" % (BITS, show_pairs(relaxed), ",".join(map(show_pairs, fences)), body)
            answer = r"\varnothing" if count is None else str(count)
            questions += [source, source + "=" + answer, source + "=" + str((count or 0) + 1)]
            wanted += [answer, True, False]
            continue
        found = outcomes(threads, relaxed, cells, asked)
        source = r"\operatorname{MemoryOutcomes}_{(%d,1,%s)}%s" % (BITS, show_pairs(relaxed), body)
        near = set(found)
        other = tuple(rng.randrange(5) for _ in asked)
        (near.discard if other in near else near.add)(other)
        one = rng.choice(sorted(found))
        questions += [source, source + "=" + show(found), source + r"\ni(" + ",".join(map(str, one)) + ")"]
        wanted += [show(found), True, True]
        if near:
            forged.append(certificate("memory-outcomes", source, show(near)))
            questions.append(source + "=" + show(near))
            wanted.append(False)
        if len(found) > 1:
            forged.append(certificate("memory-outcomes", source, show(found - {one})))

    tex, cert, bad = work / "shared.tex", work / "shared.cert", work / "forged.cert"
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

    # Una barriera tolta o aggiunta dà un numero falso; e il primo certificato
    # con un'esecuzione passa anche come se nessuna barriera bastasse.
    for one in re.findall(r"certificate fence-minimum\n.*?\nend\n", cert.read_text(), re.S):
        head, count, sites, runs = re.match(r"(.*?)fences (\d+)\n(.*?)(runs .*?)answer .*", one, re.S).groups()
        count, rows = int(count), sites.splitlines()
        if count:
            less = str(count - 1)
            forged.append(head + "fences %s\n" % less + "".join(r + "\n" for r in rows[1:]) + runs + "answer %d %s\nend\n" % (len(less), less.encode().hex()))
            more = str(count + 1)
            forged.append(head + "fences %s\n" % more + "".join(r + "\n" for r in rows + rows[:1]) + runs + "answer %d %s\nend\n" % (len(more), more.encode().hex()))
            none = r"\varnothing"
            order = runs.splitlines()[1]
            forged.append(head + "fences 0\nruns 1\n" + order + "\nanswer %d %s\nend\n" % (len(none), none.encode().hex()))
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
