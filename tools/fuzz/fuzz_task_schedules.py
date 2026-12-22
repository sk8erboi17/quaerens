"""Tempi di risposta e diagrammi con priorità contro esecuzioni simulate.
Uso: python3 -I fuzz_task_schedules.py MOTORE CHECKER SEME NUMERO CARTELLA

L'oracolo esegue lo scheduler su liste di richieste con frazioni esatte. Un
limite dichiarato deve resistere ad arrivi ammessi presi a caso, e deve
essere avvicinato entro un millesimo dal caso in cui il compito minore più
lungo parte un millesimo prima di tutti gli altri. Il massimo servizio si
prova sul valore e poco oltre. Ogni risposta viene anche alterata nel
certificato, che va rifiutato.
"""

import argparse
from fractions import Fraction
import itertools
from math import lcm
from pathlib import Path
import random
import re
import subprocess

TINY = Fraction(1, 1000)


def execute(jobs, rank, strong):
    """Blocchi e fine di ogni lavoro (gestore, arrivo, durata)."""
    left = [Fraction(j[2]) for j in jobs]
    ends, blocks, now = [None] * len(jobs), [], Fraction(0)
    last = None
    while any(left):
        ready = [k for k in range(len(jobs)) if left[k] and jobs[k][1] <= now]
        if not ready:
            now, last = min(jobs[k][1] for k in range(len(jobs)) if left[k]), None
            continue
        k = min(ready, key=lambda k: (rank[jobs[k][0]], jobs[k][1], k))
        end = now + left[k]
        if strong:
            end = min([end] + [jobs[j][1] for j in range(len(jobs)) if left[j] and jobs[j][1] > now])
        if last == k:
            blocks[-1][2] = end
        else:
            blocks.append([jobs[k][0], now, end])
        left[k] -= end - now
        now, last = end, k if left[k] else None
        if not left[k]:
            ends[k] = end
    return blocks, ends


def slowest(tasks, i, strong, starts):
    """Risposta peggiore di i con le prime richieste in starts, poi ogni T."""
    span = 2 * lcm(*[t[0] for t in tasks[:i + 1]]) + max(starts)
    jobs = []
    for j, (period, service, _) in enumerate(tasks):
        at = Fraction(starts[j])
        if j > i:
            jobs.append((j, at, service))
            continue
        while at < span:
            jobs.append((j, at, service))
            at += period
    _, ends = execute(jobs, list(range(len(tasks))), strong)
    return max(e - job[1] for e, job in zip(ends, jobs) if job[0] == i)


def bound(tasks, i, strong):
    """Limite superiore, approssimato da sotto entro TINY; None se infinito."""
    if sum(Fraction(t[1]) / t[0] for t in tasks[:i + 1]) > 1:
        return None
    starts = [TINY] * len(tasks)
    if not strong and i + 1 < len(tasks):
        longest = max(range(i + 1, len(tasks)), key=lambda j: tasks[j][1])
        starts[longest] = 0
        # Gli altri compiti minori non devono intralciare.
        tasks = [t for j, t in enumerate(tasks) if j <= i or j == longest]
        starts = [TINY] * (i + 1) + [Fraction(0)]
    return slowest(tasks, i, strong, starts)


def within(tasks, strong):
    for i, t in enumerate(tasks):
        b = bound(tasks, i, strong)
        if b is None or b > t[2]:
            return False
        if not strong and i + 1 < len(tasks) and b + TINY > t[2]:
            return False
    return True


def certificate(family, source, evidence, answer):
    return "certificate %s\nversion 1\nsource %d %s\n%sanswer %d %s\nend\n" % (
        family, len(source), source.encode().hex(), evidence, len(answer), answer.encode().hex())


def tuples(items):
    return "(" + ",".join("(%s)" % ",".join(map(str, t)) for t in items) + ")"


def order_set(orders):
    return r"\{" + ",".join("(%s)" % ",".join(str(k + 1) for k in o) for o in orders) + r"\}" if orders else r"\varnothing"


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
    questions, judges, forged = [], [], []

    def ask(source, judge):
        questions.append(source)
        judges.append(judge)

    for _ in range(args.count):
        strong = rng.randrange(2)
        kind = "Strong" if strong else "Weak"
        tasks = []
        for _ in range(rng.randrange(1, 4)):
            period = rng.choice((3, 4, 5, 6, 8, 10, 12))
            tasks.append((period, rng.randrange(1, max(2, period // 2 + 1)), rng.randrange(2, 2 * period + 2)))
        wanted = [bound(tasks, i, strong) for i in range(len(tasks))]

        # I tempi di risposta, e arrivi ammessi a caso che non li superano.
        source = r"\operatorname{%sResponse}(%s)" % (kind, tuples(tasks))
        samples = []
        for i in range(len(tasks)):
            if wanted[i] is not None:
                samples += [(i, slowest(tasks, i, strong, [Fraction(rng.randrange(0, 60), 4) for _ in tasks])) for _ in range(3)]

        def respond(verdict, answer, wanted=wanted, samples=samples):
            parts = answer.strip("()").split(",")
            if verdict != "SOLVED" or len(parts) != len(wanted):
                return False
            for part, want in zip(parts, wanted):
                if (part == r"\infty") != (want is None):
                    return False
                if want is not None and not want <= int(part) <= want + TINY:
                    return False
            return all(seen <= int(parts[i]) for i, seen in samples)

        ask(source, respond)
        exact = [r"\infty" if w is None else -(-w.numerator // w.denominator) for w in wanted]
        for i in range(len(tasks)):
            for wrong in ([1] if exact[i] == r"\infty" else [exact[i] + 1, max(0, exact[i] - 1), r"\infty"]):
                forged.append(certificate("task-schedule", source, "", "(%s)" % ",".join(map(str, exact[:i] + [wrong] + exact[i + 1:]))))
        near = list(exact)
        if rng.random() < 0.5 and near[0] != r"\infty":
            near[0] += 1
        ask(source + "=(%s)" % ",".join(map(str, near)), lambda v, a, true=near == exact: v == ("PROVED" if true else "FALSE"))

        # Tutti gli ordini.
        source = r"\operatorname{%sOrders}(%s)" % (kind, tuples(tasks))
        every = list(itertools.permutations(range(len(tasks))))
        good = [o for o in every if within([tasks[k] for k in o], strong)]
        ask(source, lambda v, a, want=order_set(good): v == "SOLVED" and a == want)
        forged.append(certificate("task-schedule", source, "", order_set(good[1:] if good else [every[0]])))
        guess = rng.choice(every)
        ask(source + r"\ni(%s)" % ",".join(str(k + 1) for k in guess), lambda v, a, true=guess in good: v == ("PROVED" if true else "FALSE"))

        # Il massimo servizio.
        k = rng.randrange(len(tasks))
        change = lambda x, tasks=tasks, k=k: [(t[0], x, t[2]) if j == k else t for j, t in enumerate(tasks)]
        source = r"\operatorname{Max%sService}(%s)" % (kind, tuples(change("x")))

        def greatest(verdict, answer, change=change, strong=strong, source=source):
            if verdict != "SOLVED":
                return False
            if answer == r"\varnothing":
                # Nessun massimo: o niente va bene, o si controllano i
                # valori a griglia, il più grande ammesso non è massimo.
                fine = [Fraction(n, 20) for n in range(1, 260) if within(change(Fraction(n, 20)), strong)]
                return not fine or within(change(max(fine) + Fraction(1, 200)), strong)
            parts = [int(x) for x in re.findall(r"\d+", answer)]
            top, bottom = parts[0], parts[1] if len(parts) > 1 else 1
            value = Fraction(top, bottom)
            for p, q in ((top * 2 + 1, bottom * 2), (max(1, top * 2 - 1), bottom * 2)):
                x = Fraction(p, q)
                if x != value:
                    text = str(x) if x.denominator == 1 else r"\frac{%d}{%d}" % (x.numerator, x.denominator)
                    forged.append(certificate("task-schedule", source, "bound %d %d\n" % (x.numerator, x.denominator), text))
            forged.append(certificate("task-schedule", source, "bound %d %d\n" % (top, bottom), r"\varnothing"))
            # Il blocco debole parte prima di un millesimo: si concede quel margine.
            return within(change(value), strong) and not within(change(value + Fraction(1, 97)), strong)

        ask(source, greatest)

        # Un diagramma con arrivi dati e gli ordini che lo spiegano.
        handlers = rng.randrange(1, 4)
        jobs = [(h + 1, rng.randrange(0, 12), rng.randrange(1, 6)) for h in list(range(handlers)) + [rng.randrange(handlers) for _ in range(rng.randrange(3))]]
        order = rng.sample(range(handlers), handlers)
        rank = lambda o: {h + 1: o.index(h) for h in range(handlers)}
        text = lambda blocks: tuples([tuple(map(int, b)) for b in blocks])
        blocks = text(execute(jobs, rank(order), strong)[0])
        source = r"\operatorname{%sTimeline}_{(%s)}(%s)" % (kind, ",".join(str(h + 1) for h in order), tuples(jobs))
        ask(source, lambda v, a, want=blocks: v == "SOLVED" and a == want)
        every = list(itertools.permutations(range(handlers)))
        others = {text(execute(jobs, rank(o), s)[0]) for o in every for s in (0, 1)} - {blocks}
        forged += [certificate("priority-timeline", source, "", o) for o in sorted(others)]
        good = [o for o in every if text(execute(jobs, rank(o), 1 - strong)[0]) == blocks]
        source = r"\operatorname{%sTimelineOrders}(%s,%s)" % ("Weak" if strong else "Strong", tuples(jobs), blocks)
        ask(source, lambda v, a, want=order_set(good): v == "SOLVED" and a == want)
        forged.append(certificate("priority-timeline", source, "", order_set(good[1:] if good else [every[0]])))

    tex, cert, bad = work / "schedules.tex", work / "schedules.cert", work / "forged.cert"
    tex.write_text(r"\begin{enumerate}" + "\n" + "".join(r"\item $\displaystyle " + q + "$\n" for q in questions) + r"\end{enumerate}" + "\n")
    result = subprocess.run([args.engine.resolve(), "--certificates", cert, tex], cwd=work, text=True, capture_output=True)
    (work / "engine.log").write_text(result.stdout + result.stderr)
    results = re.findall(r"^\s*(\d+)\. (NOT PROVED|UNSUPPORTED|PROVED|FALSE|SOLVED)([^\n]*)", result.stdout, re.M)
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
