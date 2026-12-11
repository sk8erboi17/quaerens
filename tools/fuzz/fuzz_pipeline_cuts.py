"""Confronta il progetto di pipeline con tutte le assegnazioni di stadio.
Uso: python3 -I fuzz_pipeline_cuts.py MOTORE CHECKER SEME NUMERO CARTELLA
"""

import argparse
from fractions import Fraction
import itertools
from pathlib import Path
import random
import re
import subprocess


def resources(stages, inputs, gates, outputs, placement, durations=()):
    """Enumera i cammini non interrotti e i registri fisici su ciascuna frontiera."""
    levels = (1,) * inputs + placement
    delays = (0,) * inputs + tuple(d for d, _ in gates)
    parents = ((),) * inputs + tuple(p for _, p in gates)
    durations = (0,) * inputs + (tuple(durations) if durations else (0,) * len(gates))
    if any(start < 1 or start + max(0, duration - 1) > stages for start, duration in zip(levels, durations)):
        return None
    clock = 0
    registers = set()
    for victim, predecessors in enumerate(parents):
        for pred in predecessors:
            available = levels[pred] + durations[pred]
            if available > levels[victim]:
                return None
            if durations[victim] and pred >= inputs and not durations[pred] and available == levels[victim]:
                return None
            registers.update((pred, boundary) for boundary in range(available, levels[victim]))
        if durations[victim]:
            clock = max(clock, delays[victim])
            continue
        paths = [(victim, delays[victim])]
        while paths:
            node, delay = paths.pop()
            clock = max(clock, delay)
            paths.extend((pred, delay + delays[pred]) for pred in parents[node]
                         if not durations[pred] and levels[pred] == levels[node])
    for out in outputs:
        registers.update((out, boundary) for boundary in range(levels[out] + durations[out], stages + 1))
    return clock, len(registers)


def render(values):
    return "(" + ",".join(map(str, values)) + ")"


def cases(rng, count):
    for _ in range(count):
        stages, inputs, size = rng.randint(1, 4), rng.randrange(3), rng.randint(0, 6)
        if inputs + size == 0:
            inputs = 1
        gates, expanded, owner = [], [], []
        for j in range(size):
            delay = rng.randrange(8)
            pins = 1 if rng.random() < 0.65 else rng.randint(2, 3)
            preds = tuple(i for i in range(inputs + len(expanded)) if rng.random() < 0.3)
            gates.append((delay, pins, preds))
            for _pin in range(pins):
                expanded.append((delay, preds))
                owner.append(j)
        signals = inputs + len(expanded)
        outputs = rng.sample(range(signals), rng.randint(1, min(3, signals)))
        rows = (f"({delay}," + (f"{pins}," if pins != 1 or rng.random() < 0.5 else "") +
                render(i + 1 for i in parents) + ")" for delay, pins, parents in gates)
        source = (rf"\operatorname{{PipelineCuts}}_{{{stages}}}(" + str(inputs) + ",(" +
                  ",".join(rows) + ")," + render(i + 1 for i in outputs) + ")")
        scores = {}
        for plan in itertools.product(range(1, stages + 1), repeat=size):
            pins = tuple(plan[j] for j in owner)
            score = resources(stages, inputs, expanded, outputs, pins)
            if score is not None:
                scores[plan] = score
        best = min(scores.values())
        winners = {plan for plan, score in scores.items() if score == best}
        yield source, stages, best, winners, None
        for plan in (min(winners), rng.choice(list(scores)), tuple(rng.randint(0, stages + 1) for _ in gates)):
            yield source + r"\ni" + render(plan), stages, best, winners, plan

        if size > 4:
            continue
        # Eliminare uno stadio senza porte né ingressi non aumenta mai
        # il periodo né il numero di registri. Basta quindi questa finestra.
        unconstrained = source.replace(rf"PipelineCuts}}_{{{stages}}}", "FreePipelineCuts}")
        scores = {}
        for depth in range(1, size + 2):
            for plan in itertools.product(range(1, depth + 1), repeat=size):
                score = resources(depth, inputs, expanded, outputs, tuple(plan[j] for j in owner))
                if score is not None:
                    scores[depth, plan] = score
        best = min(scores.values())
        winners = {pair for pair, score in scores.items() if score == best}
        yield unconstrained, (inputs, expanded, outputs, owner), best, winners, None
        for depth, plan in (min(winners), rng.choice(list(scores))):
            query = unconstrained + r"\ni(" + str(depth) + "," + render(plan) + ")"
            yield query, None, best, winners, (depth, plan)

        requested = rng.randint(0, max((gate[0] for gate in gates), default=0) + 4)
        timed = source.replace(rf"PipelineCuts}}_{{{stages}}}", rf"ClockPipeline}}_{{{requested}}}")
        feasible = {pair: score for pair, score in scores.items() if score[0] <= requested}
        depth = min((pair[0] for pair in feasible), default=None)
        on_time = {pair for pair in feasible if pair[0] == depth}
        registers = min((feasible[pair][1] for pair in on_time), default=None)
        record = inputs, expanded, outputs, owner, requested, depth
        yield timed, record, (requested, registers), on_time, None
        for d, plan in (min(on_time) if on_time else min(scores), rng.choice(list(scores))):
            query = timed + r"\ni(" + str(d) + "," + render(plan) + ")"
            yield query, None, (requested, registers), on_time, (d, plan)

def registered_cases(rng, count):
    """Esaurisce gli stadi dei blocchi usando il calendario dei pin e dei registri."""
    for _ in range(count):
        size, inputs = rng.randint(1, 4), rng.randrange(3)
        registered = rng.randrange(size)
        gates, expanded, owner, durations = [], [], [], []
        for j in range(size):
            span = rng.randint(1, 3) if j == registered or rng.random() < 0.2 else 0
            pins, delay = rng.randint(1, 2), rng.randrange(5)
            parents = tuple(i for i in range(inputs + len(expanded)) if rng.random() < 0.35)
            gates.append((delay, pins, span, parents))
            for _pin in range(pins):
                expanded.append((delay, parents))
                owner.append(j)
                durations.append(span)
        n = inputs + len(expanded)
        outputs = rng.sample(range(n), rng.randint(1, min(n, 3)))
        nodes = [f"({delay},{pins}," + (f"{span}," if span else "") + render(i + 1 for i in pred) + ")"
                 for delay, pins, span, pred in gates]
        body = "(" + str(inputs) + "," + render(nodes) + "," + render(i + 1 for i in outputs) + ")"
        # Uno stadio vuoto non serve a un ottimo. Si contano anche tutti
        # gli stadi interni occupati dai blocchi, più gli ingressi primari.
        maximum = 1 + sum(max(span, 1) for _, _, span, _ in gates)
        all_scores = {}
        for depth in range(1, maximum + 1):
            options = [range(1, depth - max(span - 1, 0) + 1) for _, _, span, _ in gates]
            for plan in itertools.product(*options):
                score = resources(depth, inputs, expanded, outputs, tuple(plan[i] for i in owner), durations)
                if score is not None:
                    all_scores[depth, plan] = score
        fixed = rng.randint(1, maximum)
        chosen = {plan: score for (d, plan), score in all_scores.items() if d == fixed}
        best = min(chosen.values(), default=(0, None))
        winners = {plan for plan, score in chosen.items() if score == best}
        query = rf"\operatorname{{PipelineCuts}}_{{{fixed}}}" + body
        yield query, fixed, best, winners, None
        plan = min(winners) if winners else (1,) * size
        yield query + r"\ni" + render(plan), fixed, best, winners, plan
        best = min(all_scores.values())
        winners = {pair for pair, score in all_scores.items() if score == best}
        query = r"\operatorname{FreePipelineCuts}" + body
        model = inputs, expanded, outputs, owner, None, None, durations
        yield query, model, best, winners, None
        for depth, plan in (min(winners), rng.choice(list(all_scores))):
            yield query + r"\ni(" + str(depth) + "," + render(plan) + ")", None, best, winners, (depth, plan)
        clock = rng.randrange(7)
        feasible = {pair: score for pair, score in all_scores.items() if score[0] <= clock}
        minimum = min((pair[0] for pair in feasible), default=None)
        on_time = {pair for pair in feasible if pair[0] == minimum}
        best = clock, min((feasible[pair][1] for pair in on_time), default=None)
        query = rf"\operatorname{{ClockPipeline}}_{{{clock}}}" + body
        yield query, (inputs, expanded, outputs, owner, clock, minimum, durations), best, on_time, None
        depth, plan = min(on_time) if on_time else min(all_scores)
        yield query + r"\ni(" + str(depth) + "," + render(plan) + ")", None, best, on_time, (depth, plan)


def matches(detail, stages, best, winners):
    result = detail.split("certificate checked: ")[-1]
    free = isinstance(stages, tuple)
    if best[1] is None:
        return result == r"\varnothing"
    clocked = free and len(stages) >= 6 and stages[4] is not None
    durations = stages[6] if free and len(stages) == 7 else ()
    if free:
        inputs, gates, outputs, owner = stages[:4]
        if clocked:
            period, minimum_depth = stages[4:6]
            if minimum_depth is None:
                return result == r"\varnothing"
        depth = re.match(r"^\((\d+),", result)
        if not depth:
            return False
        stages = int(depth[1])
        result = "(" + result[depth.end():]
    match = re.fullmatch(r"\((\d+),(\d+),(1|\\bot|\\frac\{1\}\{\d+\}),(\d+),\(([\d,]*)\)\)", result)
    if not match:
        return False
    clock, regs = best
    rate = match[3]
    if clock == 0:
        right_rate = rate == r"\bot"
    else:
        expected = Fraction(1, clock)
        rendered = "1" if expected == 1 else rf"\frac{{1}}{{{expected.denominator}}}"
        right_rate = rate == rendered
    plan = tuple(map(int, match[5].split(","))) if match[5] else ()
    if free:
        # Il limite sulla ricerca garantisce un ottimo compatto. Un altro
        # testimone può contenere stadi vuoti: se ne ricalcola il costo.
        size = max(owner) + 1 if owner else 0
        score = None
        if len(plan) == size and stages > 0:
            score = resources(stages, inputs, gates, outputs, tuple(plan[j] for j in owner), durations)
        correct_plan = (score is not None and stages == minimum_depth and score[0] <= period and score[1] == regs) if clocked else score == best
    else:
        correct_plan = plan in winners
    return right_rate and int(match[1]) == clock and int(match[2]) == clock * stages and int(match[4]) == regs and correct_plan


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
    data = list(cases(rng, args.count))
    data.extend(registered_cases(rng, max(1, args.count // 4)))
    tex, cert = work / "pipelines.tex", work / "pipelines.cert"
    tex.write_text(r"\begin{enumerate}" + "\n" + "".join(
        r"\item $\displaystyle " + row[0] + "$\n" for row in data) + r"\end{enumerate}" + "\n")
    run = subprocess.run([args.engine.resolve(), "--certificates", cert, tex], cwd=work, text=True, capture_output=True)
    (work / "engine.log").write_text(run.stdout + run.stderr)
    results = re.findall(r"^\s*(\d+)\. (NOT PROVED|UNSUPPORTED|PROVED|FALSE|SOLVED)([^\n]*)", run.stdout, re.M)
    if len(results) != len(data):
        raise SystemExit(f"Incomplete output: {len(results)} of {len(data)}")
    errors = 0
    for i, ((source, k, best, winners, submitted), (idx, verdict, detail)) in enumerate(zip(data, results), 1):
        wanted = "SOLVED" if submitted is None else ("PROVED" if submitted in winners else "FALSE")
        if int(idx) != i or verdict != wanted or (submitted is None and not matches(detail, k, best, winners)):
            print(f"BUG {i} {source}: expected {wanted} at {best}, got {verdict}{detail}")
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
