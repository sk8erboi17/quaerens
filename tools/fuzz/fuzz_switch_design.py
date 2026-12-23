"""Minimi di interruttori e collegamenti di pin contro due enumerazioni.
Uso: python3 -I fuzz_switch_design.py MOTORE CHECKER SEME NUMERO CARTELLA

L'oracolo dei minimi costruisce in avanti tutte le reti con al più cinque
interruttori, un arco alla volta, e annota il primo livello in cui compare
ogni funzione. Quello dei pin prova tutte le assegnazioni. Ogni risposta
viene anche alterata nel certificato, che il verificatore deve rifiutare.
"""

import argparse
import itertools
from pathlib import Path
import random
import re
import subprocess

DEPTH = {(2, "n"): 4, (2, "p"): 4, (2, "np"): 4, (3, "n"): 5, (3, "p"): 5, (3, "np"): 4, (4, "n"): 4}


def closed(kind, level):
    return level == (kind == "n")


def functions(k, kinds, depth):
    """Costo minimo di ogni funzione realizzabile con al più depth archi."""
    rows = list(itertools.product((0, 1), repeat=k))
    size = depth + 1
    start = tuple(tuple(range(size)) for _ in rows)
    best = {tuple(int(r[0] == r[1]) for r in start): 0}
    layer = {(start, 2)}
    for cost in range(1, depth + 1):
        following = set()
        for state, used in layer:
            for u in range(used):
                for v in range(u + 1, min(used + 1, size)):
                    for j in range(k):
                        for kind in kinds:
                            grown = []
                            for row, labels in zip(rows, state):
                                a, b = labels[u], labels[v]
                                if a != b and closed(kind, row[j]):
                                    low, high = min(a, b), max(a, b)
                                    labels = tuple(low if x == high else x for x in labels)
                                grown.append(labels)
                            grown = tuple(grown)
                            following.add((grown, max(used, v + 1)))
                            best.setdefault(tuple(int(r[0] == r[1]) for r in grown), cost)
        layer = following
    return best


def reach(edges, start, row, k, forbidden=()):
    """Nodi collegati a start con gli archi (u, v, tipo, pin) chiusi."""
    seen, pending = {start}, [start]
    while pending:
        at = pending.pop()
        for u, v, kind, pin in edges:
            level = 0 if pin == 0 else 1 if pin == k + 1 else row[pin - 1]
            if at in (u, v) and closed(kind, level):
                other = v if at == u else u
                if other not in seen and other not in forbidden:
                    seen.add(other)
                    pending.append(other)
    return seen


def drive(edges, row, k):
    low, high = reach(edges, 0, row, k), reach(edges, 1, row, k)
    return "X" if 1 in low else "0" if 2 in low else "1" if 2 in high else "Z"


def show(edges):
    return "(" + ",".join("(%d,%d,%s,%d)" % e for e in edges) + ")"


def certificate(family, source, evidence, answer):
    return "certificate %s\nversion 1\nsource %d %s\n%sanswer %d %s\nend\n" % (
        family, len(source), source.encode().hex(), evidence, len(answer), answer.encode().hex())


def minimum_trial(rng, tables):
    """Domanda, tavola, tipi, porta e costo minimo atteso (None se ignoto)."""
    gate = rng.random() < 0.3
    k, kinds = rng.choice([(2, "n"), (3, "n")] if gate else list(tables))
    rows = 1 << k
    known = tables[k, kinds]
    if rng.random() < 0.6:
        table = [str(b) for b in rng.choice(list(known))]
        if gate:
            table = ["1" if b == "0" else "0" for b in table]
    else:
        table = [rng.choice("01") for _ in range(rows)]
    if not gate and rng.random() < 0.4:
        for r in rng.sample(range(rows), rng.randrange(1, rows)):
            table[r] = "X"
    table = "".join(table)

    def least(wanted, kind):
        fits = [c for f, c in tables[k, kind].items() if all(w == "X" or int(w) == b for w, b in zip(wanted, f))]
        if fits:
            return min(fits)
        # Senza una funzione nota decide la condizione di esistenza.
        points = list(itertools.product((0, 1), repeat=k))
        for r, w in zip(points, wanted):
            if w == "1":
                literals = [(j, t) for j in range(k) for t in kind if closed(t, r[j])]
                for q, z in zip(points, wanted):
                    if z == "0" and all(closed(t, q[j]) for j, t in literals) or not literals:
                        return -1
        return None

    if gate:
        down = least("".join("1" if b == "0" else "0" for b in table), "n")
        up = least(table, "p")
        cost = -1 if -1 in (down, up) else None if None in (down, up) else down + up
        head = r"\operatorname{%s}_{%d}(\mathtt{" + table + "})"
        return (head % ("MinCMOS", k), head % ("CMOSCost", k)), table, kinds, k, True, cost
    head = r"\operatorname{%s}_{(%d," + kinds + r")}(\mathtt{" + table + "})"
    return (head % ("MinSwitchPath", k), head % ("SwitchPathCost", k)), table, kinds, k, False, least(table, kinds)


def realizes(edges, table, k, gate, kinds):
    for row, want in zip(itertools.product((0, 1), repeat=k), table):
        value = drive(edges, row, k) if gate else str(int(1 in reach(edges, 0, row, k)))
        if want != "X" and value != want:
            return False
    return all(gate or e[2] in kinds for e in edges)


def wiring_trial(rng):
    k, pins, inner = rng.randrange(3), rng.randrange(1, 6), rng.randrange(3)
    nodes = 3 + inner
    edges = []
    for _ in range(rng.randrange(1, 8)):
        u, v = rng.sample(range(nodes), 2)
        kind = "n" if 0 in (u, v) else "p" if 1 in (u, v) else rng.choice("np")
        edges.append((u, v, rng.choice("np") if rng.random() < 0.1 else kind, rng.randrange(1, pins + 1)))
    rows = list(itertools.product((0, 1), repeat=k))
    choice = [rng.randrange(k + 2) for _ in range(pins)]
    table = "".join(drive([(u, v, t, choice[p - 1]) for u, v, t, p in edges], r, k) for r in rows)
    table = "".join(rng.choice("01X") if c in "XZ" or rng.random() < 0.15 else c for c in table)
    good = [w for w in itertools.product(range(k + 2), repeat=pins)
            if all(c == "X" or drive([(u, v, t, w[p - 1]) for u, v, t, p in edges], r, k) == c for r, c in zip(rows, table))]
    source = r"\operatorname{PinWiring}_{(%d,%d,%d)}((0,1,2),%s,\mathtt{%s})" % (k, nodes, pins, show(edges), table)
    return source, set(good), k, pins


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
    tables = {key: functions(*key, depth) for key, depth in DEPTH.items()}

    questions, judges, forged = [], [], []
    for _ in range(args.count):
        (source, cost_source), table, kinds, k, gate, cost = minimum_trial(rng, tables)
        family = "switch-minimum"

        def judge(verdict, answer, source=source, table=table, kinds=kinds, k=k, gate=gate, cost=cost, family=family):
            if answer == r"\varnothing":
                return verdict == "SOLVED" and cost == -1
            numbers = re.fullmatch(r"\((\d+),(\d+),\((.*)\)\)", answer)
            if verdict != "SOLVED" or not numbers or cost == -1:
                return False
            edges = [(int(u), int(v), t, int(p)) for u, v, t, p in re.findall(r"\((\d+),(\d+),([np]),(\d+)\)", numbers[3])]
            count = int(numbers[1])
            floor = DEPTH[k, kinds]
            forged.append(certificate(family, source, "", r"\varnothing"))
            if edges:
                forged.append(certificate(family, source, "", "(%d,%s,%s)" % (count + 1, numbers[2], show(edges + edges[:1]))))
                forged.append(certificate(family, source, "", "(%d,%s,%s)" % (count - 1, numbers[2], show(edges[1:]))))
            return (count == len(edges) and realizes(edges, table, k, gate, kinds) and
                    (count == cost if cost is not None else count > floor))

        questions.append(source)
        judges.append(judge)
        if cost is not None and cost >= 0:
            bound = max(0, cost + rng.randrange(-1, 2))
            sign, true = rng.choice([("=", cost == bound), (r"\le", cost <= bound), (r"\ge", cost >= bound), ("<", cost < bound), (">", cost > bound), (r"\ne", cost != bound)])
            questions.append(cost_source + sign + str(bound))
            judges.append(lambda verdict, answer, true=true: verdict == ("PROVED" if true else "FALSE"))

        source, good, k, pins = wiring_trial(rng)

        def wired(verdict, answer, source=source, good=good, k=k, pins=pins):
            if good:
                for part in range(4):
                    forged.append(certificate("pin-wiring", source, "part %d\n" % part, r"\varnothing"))
            wrong = tuple(rng.randrange(k + 2) for _ in range(pins))
            if wrong not in good:
                forged.append(certificate("pin-wiring", source, "part 0\n", "(" + ",".join(map(str, wrong)) + ")"))
            if verdict != "SOLVED":
                return False
            return not good if answer == r"\varnothing" else tuple(map(int, answer[1:-1].split(","))) in good

        questions.append(source)
        judges.append(wired)
        guess = tuple(rng.randrange(k + 2) for _ in range(pins)) if not good or rng.random() < 0.5 else rng.choice(sorted(good))
        questions.append(source + r"\ni(" + ",".join(map(str, guess)) + ")")
        judges.append(lambda verdict, answer, true=guess in good: verdict == ("PROVED" if true else "FALSE"))

    tex, cert, bad = work / "design.tex", work / "design.cert", work / "forged.cert"
    tex.write_text(r"\begin{enumerate}" + "\n" + "".join(
        r"\item $\displaystyle " + q + "$\n" for q in questions) + r"\end{enumerate}" + "\n")
    run = subprocess.run([args.engine.resolve(), "--certificates", cert, tex], cwd=work, text=True, capture_output=True)
    (work / "engine.log").write_text(run.stdout + run.stderr)
    results = re.findall(r"^\s*(\d+)\. (NOT PROVED|UNSUPPORTED|PROVED|FALSE|SOLVED)([^\n]*)", run.stdout, re.M)
    if len(results) != len(questions):
        raise SystemExit(f"Incomplete output: {len(results)} of {len(questions)}")
    errors = 0
    for i, (question, judge, (index, verdict, tail)) in enumerate(zip(questions, judges, results), 1):
        if int(index) != i or not judge(verdict, tail.split("checked: ")[-1].strip()):
            print(f"BUG {i} {question}: got {verdict} {tail}")
            errors += 1
    replay = subprocess.run([args.checker.resolve(), cert], cwd=work, text=True, capture_output=True)
    accepted = len(re.findall(r"^\s*\d+\. ACCEPTED$", replay.stdout, re.M))
    if replay.returncode or accepted != len(questions):
        raise SystemExit(f"Standalone checked {accepted} certificates, expected {len(questions)}")
    bad.write_text("".join(forged))
    replay = subprocess.run([args.checker.resolve(), bad], cwd=work, text=True, capture_output=True)
    (work / "forged.log").write_text(replay.stdout + replay.stderr)
    rejected = len(re.findall(r"^\s*\d+\. REJECTED", replay.stdout, re.M))
    if rejected != len(forged):
        print(f"BUG the checker rejected {rejected} of {len(forged)} forged certificates")
        errors += 1
    print(f"Seed {args.seed}: {len(questions)} requests, {accepted} certificates, {rejected} forgeries rejected, {errors} discrepancies")
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(main())
