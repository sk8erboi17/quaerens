"""Sistemi di processi con semafori contro un oracolo a insiemi di stati.
Uso: python3 -I fuzz_processes.py MOTORE CHECKER SEME NUMERO CARTELLA

L'oracolo costruisce il grafo degli stati con dizionari. Le uscite massimali
le ricava parola per parola, dall'insieme di tutti gli stati raggiungibili
stampandola: è un automa deterministico, diverso dall'albero del motore.
Un'uscita è infinita quando un arco che stampa torna al suo inizio. Ogni
risposta viene anche alterata nel certificato, che va rifiutato.
"""

import argparse
from pathlib import Path
import random
import re
import subprocess

LIMIT = 1500


def random_system(rng):
    """Valori iniziali e processi. I semafori sono s e t, le altre a e b."""
    start = {"s": rng.randrange(3), "t": rng.randrange(2), "a": rng.randrange(-2, 3), "b": rng.randrange(3)}
    processes = []
    for _ in range(rng.randrange(1, 4)):
        steps = []
        for _ in range(rng.randrange(1, 5)):
            kind = rng.choice("PPVVoo=")
            if kind in "PV":
                steps.append((kind, rng.choice("st")))
            elif kind == "o":
                steps.append(("o", rng.choice("xyz")))
            else:
                target = rng.choice("ab")
                steps.append(("=", target, {rng.choice("abst"): rng.choice((-1, 1, 2))}, rng.randrange(-2, 3)))
        processes.append((steps, rng.random() < 0.35))
    return start, processes


def linear(factors, constant):
    text = "".join(("+" if c > 0 else "-") + ("" if abs(c) == 1 else str(abs(c))) + v for v, c in factors.items() if c)
    if constant or not text:
        text += "%+d" % constant
    return text[1:] if text[0] == "+" else text


def show(start, processes):
    def step(s):
        if s[0] in "PV":
            return "%s(%s)" % s
        return r"\mathtt{%s}" % s[1] if s[0] == "o" else s[1] + r"\leftarrow " + linear(s[2], s[3])
    body = ",".join("(" + ",".join(map(step, steps)) + ")" + (r"^{\omega}" if cyclic else "") for steps, cyclic in processes)
    return "((" + ",".join("%s=%d" % x for x in start.items()) + "),(" + body + "))"


def fire(state, i, processes):
    """Stato e carattere dopo il passo di i, oppure None."""
    places, values = state
    steps, cyclic = processes[i]
    if places[i] == len(steps):
        return None
    step, value, printed = steps[places[i]], dict(values), ""
    if step[0] == "P":
        if value[step[1]] <= 0:
            return None
        value[step[1]] -= 1
    elif step[0] == "V":
        value[step[1]] += 1
    elif step[0] == "o":
        printed = step[1]
    else:
        value[step[1]] = step[3] + sum(c * dict(values)[v] for v, c in step[2].items())
    at = places[i] + 1
    if cyclic and at == len(steps):
        at = 0
    return (places[:i] + (at,) + places[i + 1:], tuple(sorted(value.items()))), printed


def graph(start, processes):
    first = (tuple(0 for _ in processes), tuple(sorted(start.items())))
    edges, pending = {}, [first]
    while pending:
        state = pending.pop()
        if state in edges:
            continue
        if len(edges) > LIMIT or any(abs(v) > 10 ** 6 for _, v in state[1]):
            return first, None
        edges[state] = [m for m in (fire(state, i, processes) for i in range(len(processes))) if m]
        pending += [m[0] for m in edges[state]]
    return first, edges


def reach(edges, sources, silent):
    seen, pending = set(sources), list(sources)
    while pending:
        for state, printed in edges[pending.pop()]:
            if state not in seen and not (silent and printed):
                seen.add(state)
                pending.append(state)
    return seen


def maximal(first, edges):
    """Insieme delle uscite massimali, "endless" o None se sono troppe."""
    for state in edges:
        for after, printed in edges[state]:
            if printed and state in reach(edges, [after], False):
                return "endless"
    silent_loop = {s for s in edges if any(not p and s in reach(edges, [n], True) for n, p in edges[s])}
    words, pending = set(), [("", reach(edges, [first], True))]
    while pending:
        word, states = pending.pop()
        if any(not edges[s] or s in silent_loop for s in states):
            words.add(word)
        for c in "xyz":
            after = {n for s in states for n, p in edges[s] if p == c}
            if after:
                pending.append((word + c, reach(edges, after, True)))
        if len(words) > 60:
            return None
    return words


def run(first, processes, schedule):
    state, printed = first, ""
    for i in schedule:
        moved = fire(state, i - 1, processes) if 1 <= i <= len(processes) else None
        if not moved:
            return None, None
        state, printed = moved[0], printed + moved[1]
    return state, printed


def certificate(source, answer):
    return "certificate process-system\nversion 1\nsource %d %s\nanswer %d %s\nend\n" % (
        len(source), source.encode().hex(), len(answer), answer.encode().hex())


def numbers(text):
    return [int(x) for x in re.findall(r"-?\d+", text)]


def words_text(words):
    return r"\{" + ",".join(r"\mathtt{%s}" % w if w else r"\varepsilon" for w in sorted(words)) + r"\}"


def values_text(values):
    return r"\{" + ",".join(map(str, sorted(values))) + r"\}" if values else r"\varnothing"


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
    questions, judges, forged, unbounded, endless = [], [], [], 0, 0

    def ask(source, judge):
        questions.append(source)
        judges.append(judge)

    def forge(source, answers):
        forged.extend(certificate(source, a) for a in answers)

    while len(questions) < 7 * args.count:
        start, processes = random_system(rng)
        first, edges = graph(start, processes)
        if edges is None:
            unbounded += 1
            continue
        system = show(start, processes)

        # Estremi e valori finali di un'espressione lineare.
        factors, constant = {rng.choice("ab"): rng.choice((1, -2)), rng.choice("st"): rng.choice((1, 3))}, rng.randrange(-1, 2)
        value = lambda state: constant + sum(c * dict(state[1])[v] for v, c in factors.items())
        every, final = [value(s) for s in edges], {value(s) for s in edges if not edges[s]}
        bounds = "(%d,%d)" % (min(every), max(every))
        source = r"\operatorname{ReachRange}_{%s}%s" % (linear(factors, constant), system)
        ask(source, lambda v, a, want=bounds: v == "SOLVED" and a == want)
        forge(source, ["(%d,%d)" % (min(every) - 1, max(every)), "(%d,%d)" % (min(every), max(every) + 1), "(%d,%d)" % (min(every) + 1, max(every))])
        shift = rng.randrange(2)
        ask(source + "=(%d,%d)" % (min(every), max(every) + shift), lambda v, a, true=not shift: v == ("PROVED" if true else "FALSE"))
        source = r"\operatorname{FinalValues}_{%s}%s" % (linear(factors, constant), system)
        ask(source, lambda v, a, want=final: v == "SOLVED" and set(numbers(a)) == want and (a == r"\varnothing") == (not want))
        forge(source, [values_text(final | {99}), values_text(set(list(final)[1:])) if final else r"\{0\}"])

        # Blocchi: la successione scritta viene eseguita dall'oracolo.
        stuck = {s for s in edges if not edges[s] and any(p < len(q[0]) for p, q in zip(s[0], processes))}
        source = r"\operatorname{Deadlock}" + system
        ask(source, lambda v, a, stuck=stuck, first=first, processes=processes:
            v == "SOLVED" and (not stuck if a == r"\varnothing" else run(first, processes, numbers(a))[0] in stuck))
        guess = [rng.randrange(1, len(processes) + 1) for _ in range(rng.randrange(5))]
        ask(source + r"\ni(" + ",".join(map(str, guess)) + ")",
            lambda v, a, true=run(first, processes, guess)[0] in stuck: v == ("PROVED" if true else "FALSE"))
        forge(source, ["(" + ",".join(map(str, guess)) + ")"] if run(first, processes, guess)[0] not in stuck else [])
        forge(source, [r"\varnothing"] if stuck else [])

        # Un prefisso, vero o falso.
        word = "".join(rng.choice("xyz") for _ in range(rng.randrange(1, 4)))
        states = reach(edges, [first], True)
        for c in word:
            states = reach(edges, {n for s in states for n, p in edges[s] if p == c}, True)
        source = r"\operatorname{Outputs}%s\ni\mathtt{%s}" % (system, word)
        ask(source, lambda v, a, true=bool(states): v == ("PROVED" if true else "FALSE"))
        forge(source, [r"\varnothing"] if states else ["(" + ",".join(map(str, guess)) + ")"])

        # Le uscite massimali.
        words = maximal(first, edges)
        source = r"\operatorname{MaximalOutputs}" + system
        if words == "endless":
            endless += 1
            ask(source + r"=\{\varepsilon,\mathtt{x}\}", lambda v, a: v == "FALSE")
            forge(source, [r"\{\varepsilon\}", r"\{\mathtt{x}\}", r"((),(1)^{\omega})"])
        elif words is None:
            continue
        else:
            other = set(words)
            if rng.random() < 0.5:
                other ^= {"".join(rng.choice("xyz") for _ in range(rng.randrange(3)))}
            ask(source, lambda v, a, want=words_text(words): v == "SOLVED" and
                set(re.findall(r"\\mathtt\{\w+\}|\\varepsilon", a)) == set(re.findall(r"\\mathtt\{\w+\}|\\varepsilon", want)))
            if other:
                ask(source + "=" + words_text(other), lambda v, a, true=other == words: v == ("PROVED" if true else "FALSE"))
            forge(source, [words_text(words | {"xyzxyzxyz"})] + ([words_text(set(sorted(words)[1:]))] if len(words) > 1 else []))

    tex, cert, bad = work / "processes.tex", work / "processes.cert", work / "forged.cert"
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
    print(f"Seed {args.seed}: {len(questions)} requests, {accepted} certificates, {rejected} forgeries rejected, "
          f"{endless} endless systems, {unbounded} skipped as unbounded, {errors} discrepancies")
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(main())
