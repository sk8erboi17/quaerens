"""Orari minimi contro una ricerca ciclo per ciclo.
Uso: python3 -I fuzz_shortest_schedules.py MOTORE CHECKER SEME NUMERO CARTELLA

Per la durata minima l'oracolo avanza di un ciclo alla volta e tiene tutti gli
stati raggiungibili, cioè da quanto è partita ogni operazione. Per i cicli di
programma prova ogni scelta dei resti e poi abbassa gli orari con gli archi.
"""

import argparse
from itertools import combinations, product
from pathlib import Path
import random
import re
import subprocess

INF = float("inf")


class Skip(Exception):
    """Nessun orario nella finestra dell'oracolo."""


def shortest(copies, jobs, arcs):
    """La durata minima, contando dalla prima partenza all'ultima."""
    size = len(jobs)
    old = 1 + max([abs(d) for _, _, d in arcs] + [g for job in jobs for g in job.values()] + [0])
    level = {(None,) * size}
    for cycle in range(1, 30):
        after = set()
        for state in level:
            can = [j for j in range(size) if state[j] is None and all(d <= 0 or (state[i] is not None and state[i] >= d) for i, k, d in arcs if k == j)]
            for go in (g for n in range(len(can) + 1) for g in combinations(can, n)):
                now = [0 if j in go else x for j, x in enumerate(state)]
                if any((i in go or k in go) and None not in (now[i], now[k]) and now[i] - now[k] < d for i, k, d in arcs):
                    continue
                if any(sum(now[j] is not None and now[j] < job.get(r, 0) for j, job in enumerate(jobs)) > limit for r, limit in enumerate(copies, 1)):
                    continue
                if None not in now:
                    return cycle
                after.add(tuple(None if x is None else min(x + 1, old) for x in now))
        level = after
    raise Skip


def repeats(copies, jobs, arcs, every, rests):
    """Vero se con questi resti gli archi hanno una soluzione."""
    for r, limit in enumerate(copies, 1):
        busy = [0] * every
        for job, rest in zip(jobs, rests):
            for t in range(job.get(r, 0)):
                busy[(rest + t) % every] += 1
        if max(busy) > limit:
            return False
    turn = [0] * len(jobs)
    for _ in range(len(jobs) + 1):
        still = True
        for i, j, d, m in arcs:
            least = -((rests[j] - rests[i] - every * turn[i] - d + m * every) // every)
            if turn[j] < least:
                turn[j], still = least, False
        if still:
            return True
    return False


def interval(copies, jobs, arcs):
    """Il minimo intervallo fra due iterazioni."""
    for every in range(1, 9):
        if any(repeats(copies, jobs, arcs, every, (0, *rests)) for rests in product(range(every), repeat=len(jobs) - 1)):
            return every
    raise Skip


def show(value):
    if isinstance(value, (tuple, list)):
        return "(" + ",".join(map(show, value)) + ")"
    return r"\infty" if value == INF else str(value)


def question(rng):
    """Una sorgente e la sua risposta."""
    loop = rng.random() < 0.5
    copies = tuple(rng.choice([1, 1, 1, 2, INF]) for _ in range(rng.randrange(1, 4)))
    size = rng.randrange(1, 5 if loop else 7)
    jobs = [{r: rng.choice([1, 1, 1, 2, 3]) for r in range(1, len(copies) + 1) if rng.random() < 0.6} for _ in range(size)]
    if size == 1 and not jobs[0]:
        # Il lettore comune prende (()) per una condizione vuota e risponde
        # UNSUPPORTED: è un limite dichiarato in INSTRUCTION.md.
        jobs[0][1] = 1
    arcs = []
    for _ in range(rng.randrange(0, 2 * size)):
        i, j = rng.randrange(size), rng.randrange(size)
        if loop:
            arcs.append((i, j, rng.randrange(-4, 6), rng.choice([0, 1, 1, 2]) if i >= j else rng.choice([0, 0, 0, 1, -1])))
        elif i != j:
            arcs.append((min(i, j), max(i, j), rng.randrange(0, 5)) if rng.random() < 0.8 else (max(i, j), min(i, j), -rng.randrange(1, 8)))
    answer = (interval if loop else shortest)(copies, jobs, arcs)
    listed = show([[r if g == 1 and rng.random() < 0.9 else (r, g) for r, g in job.items()] for job in jobs])
    return r"\operatorname{%s}(%s,%s,%s)" % ("InitiationInterval" if loop else "ShortestSchedule", show(copies), listed, show([(a[0] + 1, a[1] + 1, *a[2:]) for a in arcs])), answer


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
    questions, wanted, skipped = [], [], 0
    while len(questions) < args.count:
        try:
            source, answer = question(rng)
        except Skip:
            skipped += 1
            continue
        questions.append(source)
        wanted.append(str(answer))
        bound = max(0, answer + rng.choice([0, 0, 1, -1]))
        sign, truth = rng.choice([("=", answer == bound), (r"\ne", answer != bound), ("<", answer < bound), (">", answer > bound), (r"\le", answer <= bound), (r"\ge", answer >= bound)])
        questions.append(source + sign + str(bound))
        wanted.append(truth)

    tex, cert, bad = work / "shortest.tex", work / "shortest.cert", work / "forged.cert"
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

    # Falsi: una risposta vicina, un albero senza l'ultima foglia, uno con una
    # foglia in più. Infine un valore più grande di uno, con un albero che
    # finge di escludere quello giusto: nessun albero può farlo, neppure con
    # un nodo sull'ordine di due operazioni.
    forged = []
    for text in re.findall(r"^certificate shortest-schedule\n.*?^end\n", cert.read_text(), re.M | re.S):
        front, starts, count, nodes, _, body, end = re.fullmatch(r"(.*^starts)([ \d]*)\ntree (\d+)([ \d]*)\nanswer (\d+) ([0-9a-f]*)(\n.*)", text, re.M | re.S).groups()
        answer, nodes, count = bytes.fromhex(body).decode(), nodes.split(), int(count)

        def write(starts, nodes, answer):
            return "%s%s\ntree %d%s\nanswer %d %s%s" % (front, starts, len(nodes), "".join(" " + x for x in nodes), len(answer), answer.encode().hex(), end)

        forged.append(write(starts, nodes, str(int(answer) + rng.choice([-1, 1]))))
        forged.append(write(starts, nodes + ["0"], answer))
        if count:
            forged.append(write(starts, nodes[:-1], answer))
        times = list(map(int, starts.split()))
        size, larger = len(times), str(int(answer) + 1)
        loop = "InitiationInterval" in bytes.fromhex(re.search(r"^source \d+ (\w+)", front, re.M).group(1)).decode()
        if not loop:
            times[times.index(max(times))] += 1
        late = " " + " ".join(map(str, times))
        i, j = sorted(rng.sample(range(size), 2)) if size > 1 else (0, 0)
        for fake in (["0"], [str(size * (i + 1) + j + 1), "0", "0"], [str(size * (i + 1) + j + 1), "0"], [str(size * (i + 1) + j + 1)]):
            forged.append(write(late, (nodes if loop else []) + fake, larger))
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
