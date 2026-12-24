"""Predittori di salto e letture anticipate contro gli stati interi della tabella.
Uso: python3 -I fuzz_branches.py MOTORE CHECKER SEME NUMERO CARTELLA

Per i conti e le previsioni l'oracolo tiene la distribuzione degli stati di
tutta la tabella insieme alla storia, senza dividere gli errori per posto.
Per la frequenza a lungo andare trova le classi ricorrenti della catena di
quegli stati, le loro distribuzioni stazionarie e le probabilità di finirci.
Per le letture segue la strada giusta un salto alla volta: ogni previsione
rilegge da capo il registro delle scritture avvenute nei cicli precedenti.
A volte la sorgente tace alcune righe del programma: se il processore ne legge
una entro il prefisso chiesto, la risposta non è determinata e deve restare
aperta, anche nel verificatore.
"""

import argparse
from fractions import Fraction
from pathlib import Path
import random
import re
import subprocess


class Skip(Exception):
    """Troppi stati per l'oracolo, o un programma che esce dal suo testo."""


def outcomes(chance):
    return [(o, w) for o, w in ((0, 1 - chance), (1, Fraction(chance))) if w]


def push(history, bits, outcome):
    return history // 2 + (2 ** (bits - 1) if outcome else 0) if bits else 0


def step(dist, branch, rule, rows, bits):
    """La distribuzione dopo un salto, gli errori attesi, la probabilità di prevederlo preso."""
    new, errors, guess = {}, Fraction(0), Fraction(0)
    for (table, history), weight in dist.items():
        place = branch[0] % rows * 2 ** bits + history
        said, untaken, taken = rule[table[place]]
        guess += weight * said
        for o, p in outcomes(branch[1]):
            errors += weight * p * (said != o)
            key = table[:place] + (taken if o else untaken,) + table[place + 1:], push(history, bits, o)
            new[key] = new.get(key, 0) + weight * p
    return new, errors, guess


def solve(rows):
    """L'unica soluzione di un sistema quadrato, per eliminazione."""
    size = len(rows)
    for c in range(size):
        k = next(i for i in range(c, size) if rows[i][c])
        rows[c], rows[k] = rows[k], rows[c]
        rows[c] = [x / rows[c][c] for x in rows[c]]
        for i in range(size):
            if i != c and rows[i][c]:
                factor = rows[i][c]
                rows[i] = [x - factor * y for x, y in zip(rows[i], rows[c])]
    return [row[-1] for row in rows]


def long_run(start, trace, rule, rows, bits):
    """Frequenza di errore quando la traccia si ripete senza fine."""
    states, arcs, cost = [start], [], []
    index = {start: 0}
    for state in states:
        dist, total = {state: Fraction(1)}, Fraction(0)
        for branch in trace:
            dist, errors, _ = step(dist, branch, rule, rows, bits)
            total += errors
        for other in dist:
            if other not in index:
                index[other] = len(states)
                states.append(other)
        if len(states) > 60:
            raise Skip
        arcs.append({index[s]: w for s, w in dist.items()})
        cost.append(total)
    reach = []
    for i in range(len(states)):
        seen, stack = {i}, [i]
        while stack:
            for j in arcs[stack.pop()]:
                if j not in seen:
                    seen.add(j)
                    stack.append(j)
        reach.append(seen)
    value = {}
    for i in range(len(states)):
        if i in value or any(i not in reach[j] for j in reach[i]):
            continue
        members = sorted(reach[i])
        balance = [[Fraction(arcs[a].get(b, 0)) - (a == b) for a in members] + [Fraction(0)] for b in members[1:]]
        weights = solve(balance + [[Fraction(1)] * (len(members) + 1)])
        mean = sum(w * cost[a] for w, a in zip(weights, members))
        value.update({a: mean for a in members})
    rest = [i for i in range(len(states)) if i not in value]
    if rest:
        system = [[Fraction(a == b) - arcs[a].get(b, 0) for b in rest] + [sum((w * value[b] for b, w in arcs[a].items() if b in value), Fraction(0))] for a in rest]
        value.update(zip(rest, solve(system)))
    return value[0] / len(trace)


def front_end(program, predict, resolve, rule, rows, bits, early, history, table, wanted):
    """Righe lette, scritture del predittore e conti fino alla riga viva numero wanted."""
    log = []        # (ciclo, posto o None, stato, storia o None)

    def before(cycle):
        now, past = list(table), history
        for when, place, state, value in sorted(log, key=lambda e: e[0]):
            if when < cycle:
                if place is not None:
                    now[place] = state
                if value is not None:
                    past = value
        return now, past

    def foretell(address, cycle):
        now, past = before(cycle + predict)
        place = address % rows * 2 ** bits + past
        return rule[now[place]][0], place, past

    lines, used, kept = [], dict.fromkeys(program, 0), 0
    cycle, address = 1, next(iter(program))
    last = 0
    while kept < wanted:
        if address not in program:
            raise Skip
        lines.append((cycle, address, 1))
        kept, last = kept + 1, cycle
        if program[address] is None:
            cycle, address = cycle + 1, address + 1
            continue
        target, results = program[address]
        outcome = results[used[address] % len(results)]
        used[address] += 1
        guess, place, past = foretell(address, cycle)
        if early:
            log.append((cycle + predict, None, None, push(past, bits, guess)))
        if guess == outcome:
            end = cycle + predict if guess else cycle
            for k in range(1, end - cycle + 1):
                if address + k not in program:
                    raise Skip
                lines.append((cycle + k, address + k, 0))
        else:
            # Strada sbagliata: anche i salti letti qui vengono previsti.
            end, blind = cycle + resolve, cycle + predict if guess else cycle
            jumps = {cycle + predict + 1: target} if guess else {}
            pc = address + 1
            for now in range(cycle + 1, end + 1):
                pc = jumps.pop(now, pc)
                if pc not in program:
                    raise Skip
                lines.append((now, pc, 0))
                if program[pc] is not None and now > blind and now + predict < end:
                    again, _, seen = foretell(pc, now)
                    if early:
                        log.append((now + predict, None, None, push(seen, bits, again)))
                    if again:
                        jumps, blind = {now + predict + 1: program[pc][0]}, now + predict
                pc += 1
        old = [e[2] for e in log if e[1] == place]
        state = rule[old[-1] if old else table[place]][1 + outcome]
        value = push(before(cycle + resolve)[1], bits, outcome) if not early else push(past, bits, outcome) if guess != outcome else None
        log.append((cycle + resolve, place, state, value))
        cycle, address = end + 1, target if outcome else address + 1
    lines = [x for x in lines if x[0] <= last]
    writes = [(c, before(c + 1)[1], *before(c + 1)[0]) for c in sorted({e[0] for e in log if e[0] <= last})]
    return lines, writes, (last, sum(not x[2] for x in lines))


def number(value):
    value = Fraction(value)
    return str(value) if value.denominator == 1 else r"\frac{%d}{%d}" % (value.numerator, value.denominator)


def show(value):
    return "(" + ",".join(show(x) if isinstance(x, (tuple, list)) else number(x) for x in value) + ")"


def question(rng):
    """Una sorgente, la sua risposta e se la sorgente la determina."""
    size = rng.randrange(1, 5)
    rule = tuple((rng.randrange(2), rng.randrange(size), rng.randrange(size)) for _ in range(size))
    if rng.random() < 0.4:
        rule, size = ((1, 1, 0), (1, 2, 0), (0, 2, 3), (0, 2, 0)), 4
    rows, bits = rng.choice([1, 1, 2, 3]), rng.choice([0, 0, 1, 1, 2])
    history, table = rng.randrange(2 ** bits), tuple(rng.randrange(size) for _ in range(rows * 2 ** bits))
    written = show(table)
    if rng.random() < 0.5:
        table = (table[0],) * len(table)
        written = str(table[0])
    kind = rng.randrange(6)
    start = "%s,(%d,%s)," % (show(rule), history, written)
    if kind < 3:
        chances = [0, 1] if rng.random() < 0.5 else [0, 1, Fraction(1, 2), Fraction(1, 3), Fraction(3, 4)]
        trace = [(rng.randrange(5), rng.choice(chances)) for _ in range(rng.randrange(1, 5))]
        if sum(p not in (0, 1) for _, p in trace) > 2:
            raise Skip
        listed = show(trace)
        if kind == 2:
            answer = long_run((table, history), trace, rule, rows, bits)
            return r"\operatorname{MispredictionRate}_{(%d,%d)}(%s%s)" % (rows, bits, start, listed), answer, True
        times = rng.randrange(1, 5) if kind == 0 else 1
        dist, errors, guesses = {(table, history): Fraction(1)}, Fraction(0), []
        for branch in trace * times:
            dist, more, guess = step(dist, branch, rule, rows, bits)
            errors += more
            guesses.append(guess)
        if kind == 0:
            return r"\operatorname{Mispredictions}_{(%d,%d)}(%s%d,%s)" % (rows, bits, start, times, listed), errors, True
        return r"\operatorname{Predictions}_{(%d,%d)}(%s%s)" % (rows, bits, start, listed), guesses, True
    length = rng.randrange(4, 9)
    program = {a: (rng.randrange(1, length), [rng.randrange(2) for _ in range(rng.choice([1, 1, 2, 3]))]) if rng.random() < 0.4 else None for a in range(1, length)}
    resolve = rng.randrange(1, 6)
    predict, early, wanted = rng.randrange(resolve), rng.randrange(2), rng.randrange(1, 12)
    program[length] = (1, [1])
    program.update({a: None for a in range(length + 1, length + resolve + 2)})
    silent = set()
    if rng.random() < 0.4:
        silent = {a for a in program if a > length + rng.randrange(resolve + 1)} if rng.random() < 0.5 else {rng.randrange(2, length + resolve + 2)}
    listed = "(" + ",".join("(%d)" % a if x is None else "(%d,%d,%s)" % (a, x[0], show(x[1]) if len(x[1]) > 1 or rng.random() < 0.3 else x[1][0]) for a, x in program.items() if a not in silent) + ")"
    replies = front_end(program, predict, resolve, rule, rows, bits, early, history, table, wanted)
    answer, given = replies[kind - 3], not any(address in silent for _, address, _ in replies[0])
    return r"\operatorname{%s}_{(%d,%d,%d,%d,%d)}(%s%d,%s)" % (("FetchRows", "PredictorRows", "FetchCounts")[kind - 3], predict, resolve, rows, bits, early, start, wanted, listed), answer, given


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
            source, answer, given = question(rng)
        except Skip:
            skipped += 1
            continue
        shown = number(answer) if isinstance(answer, Fraction) else show(answer)
        if len(shown) > 1500:
            continue
        questions.append(source)
        wanted.append(shown if given else None)
        if not given:
            forged.append("certificate speculative-fetch\nversion 1\nsource %d %s\nanswer %d %s\nend\n" % (len(source), source.encode().hex(), len(shown), shown.encode().hex()))
            continue
        if isinstance(answer, Fraction):
            bound = answer + rng.choice([0, 0, Fraction(1, 7), Fraction(-1, 7)])
            sign, truth = rng.choice([("=", answer == bound), (r"\ne", answer != bound), ("<", answer < bound), (">", answer > bound), (r"\le", answer <= bound), (r"\ge", answer >= bound)])
            if bound >= 0:
                questions.append(source + sign + number(bound))
                wanted.append(truth)
        else:
            digits = list(re.finditer(r"\d+", shown))
            claim = shown
            if digits and rng.random() < 0.6:
                m = rng.choice(digits)
                claim = shown[:m.start()] + str(int(m.group()) + 1) + shown[m.end():]
            questions.append(source + "=" + claim)
            wanted.append(claim == shown)

    tex, cert, bad = work / "branches.tex", work / "branches.cert", work / "forged.cert"
    tex.write_text(r"\begin{enumerate}" + "\n" + "".join(r"\item $\displaystyle " + q + "$\n" for q in questions) + r"\end{enumerate}" + "\n")
    result = subprocess.run([args.engine.resolve(), "--certificates", cert, tex], cwd=work, text=True, capture_output=True)
    (work / "engine.log").write_text(result.stdout + result.stderr)
    results = re.findall(r"^\s*(\d+)\. (NOT PROVED|UNSUPPORTED|PROVED|FALSE|SOLVED)([^\n]*)", result.stdout, re.M)
    if len(results) != len(questions):
        raise SystemExit(f"Incomplete output: {len(results)} of {len(questions)}")
    errors = 0
    for i, (source, want, (index, verdict, tail)) in enumerate(zip(questions, wanted, results), 1):
        good = verdict == "NOT PROVED" if want is None else verdict == ("PROVED" if want else "FALSE") if isinstance(want, bool) else verdict == "SOLVED" and tail.split("checked: ")[-1].strip() == want
        if int(index) != i or not good:
            print(f"BUG {i} {source}: got {verdict} {tail}, wanted {want}")
            errors += 1
    replayed = subprocess.run([args.checker.resolve(), cert], cwd=work, text=True, capture_output=True)
    accepted = len(re.findall(r"^\s*\d+\. ACCEPTED$", replayed.stdout, re.M))
    decided = sum(want is not None for want in wanted)
    if replayed.returncode or accepted != decided:
        raise SystemExit(f"Standalone checked {accepted} certificates, expected {decided}")

    # Falsi: un numero cambiato nella risposta, e uno in una riga dei vettori di lungo periodo.
    for text in re.findall(r"^certificate (?:branch-predictor|speculative-fetch)\n.*?^end\n", cert.read_text(), re.M | re.S):
        head, length, body, tail = re.fullmatch(r"(.*^answer )(\d+) ([0-9a-f]*)(\n.*)", text, re.M | re.S).groups()
        answer = bytes.fromhex(body).decode()
        digits = list(re.finditer(r"\d+", answer))
        if digits:
            m = rng.choice(digits)
            near = answer[:m.start()] + str(int(m.group()) + rng.choice([1, 2])) + answer[m.end():]
            forged.append(head + "%d %s" % (len(near), near.encode().hex()) + tail)
        rows = [m for m in re.finditer(r"^(-?\d+) (\d+) (-?\d+) (\d+)$", text, re.M)]
        if rows:
            m = rng.choice(rows)
            forged.append(text[:m.start()] + "%d %s %s %s" % (int(m.group(1)) + 1, *m.groups()[1:]) + text[m.end():])
    bad.write_text("".join(forged))
    replayed = subprocess.run([args.checker.resolve(), bad], cwd=work, text=True, capture_output=True)
    (work / "forged.log").write_text(replayed.stdout + replayed.stderr)
    rejected = len(re.findall(r"^\s*\d+\. REJECTED", replayed.stdout, re.M))
    if rejected != len(forged):
        print(f"BUG the checker rejected {rejected} of {len(forged)} forged certificates")
        errors += 1
    print(f"Seed {args.seed}: {len(questions)} requests, {skipped} skipped, {len(questions) - decided} left open, {accepted} certificates, {rejected} forgeries rejected, {errors} discrepancies")
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(main())
