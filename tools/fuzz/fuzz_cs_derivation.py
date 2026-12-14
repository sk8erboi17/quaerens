"""Confronta le espressioni prodotte da derive con l'esecuzione esatta diretta.
Uso: python3 -I tools/fuzz/fuzz_cs_derivation.py MOTORE CHECKER SEME NUMERO CARTELLA
La cartella di lavoro deve essere esterna alla radice dei sorgenti.
"""

import argparse
from collections import Counter
import json
from pathlib import Path
import random
import re
import statistics
import subprocess
import time


def parse(text):
    """L'oracolo interpreta gli alberi, senza alcuna regola di riscrittura."""
    stack = [[]]
    for token in re.findall(r"\(|\)|[^\s()]+", text):
        if token == "(":
            stack.append([])
        elif token == ")":
            tree = stack.pop()
            stack[-1].append(tree)
        else:
            stack[-1].append(token)
    assert len(stack) == len(stack[0]) == 1
    return stack[0][0]


def mutate(text):
    """Un operatore scalare diverso lascia invariati i conteggi.
    Si controlla l'alterazione solo se un ingresso distingue i risultati.
    """
    swap = {"add": "sub", "sub": "add", "mul": "add"}
    for i, match in enumerate(re.finditer(r"\((add|sub|mul) ", text)):
        if i >= 4:
            break
        yield text[:match.start(1)] + swap[match.group(1)] + text[match.end(1):]


def run(tree, dims, inputs):
    """Conta ogni operazione e ogni lettura durante l'esecuzione concreta."""
    work = reads = 0

    def evaluate(expr, env):
        nonlocal work, reads
        if isinstance(expr, str):
            if expr.isdigit():
                return int(expr)
            reads += 1
            return inputs[expr]
        op, *args = expr
        if op == "at":
            reads += 1
            return inputs[args[0]][tuple(env[i] for i in args[1:])]
        if op in ("prev", "index"):
            return env[(op, args[0])] if op == "prev" else env[args[0]]
        if op == "extent":
            return dims[args[0]]
        if op in ("add", "sub", "mul"):
            a, b = [evaluate(x, env) for x in args]
            work += 1
            return {"add": a + b, "sub": a - b, "mul": a * b}[op]
        if op == "square":
            work += 1
            return evaluate(args[0], env) ** 2
        if op in ("sum", "prod", "tab"):
            i, axis, e = args
            values = [evaluate(e, {**env, i: k}) for k in range(dims[axis])]
            if op == "tab":
                return values
            x = values[0]
            for y in values[1:]:
                work += 1
                x = x + y if op == "sum" else x * y
            return x
        if op in ("prefix", "scan"):
            _, j, axis, base, step = args
            values = []
            for end in range(dims[axis]):
                if op == "prefix" or not end:
                    value = evaluate(base, env)
                for k in range(0 if op == "prefix" else end, end + 1):
                    value = evaluate(step, {**env, j: k, ("prev", j): value})
                values.append(value)
            return values
        if op in ("horner", "telescope"):
            _, axis, denominator, *coeff = args
            if op == "telescope":
                coeff = coeff[0][1:]
            n = dims[axis]
            result = int(coeff.pop())
            for c in reversed(coeff):
                result = result * n + int(c)
                work += 2
            work += 1 + (int(denominator) != 1)
            q, r = divmod(n * result, int(denominator))
            assert r == 0
            return q
        raise AssertionError(op)

    value = evaluate(tree, {})
    return value, work, reads


def generate(rng, family):
    """Si creano dati nuovi, con i vincoli effettivamente richiesti."""
    n, m = rng.randrange(9, 21), rng.randrange(8, 21)
    r = rng.randrange(1, 4)
    dims = {"n": n, "m": m, "r": r}
    objective = rng.choice(("work", "span", "memory", "balanced"))

    def number():
        return rng.randrange(-7, 8)

    def array(a, b=None):
        if b is None:
            return {(i,): number() for i in range(a)}
        return {(i, j): number() for i in range(a) for j in range(b)}

    data = {"x": array(n), "y": array(m), "a": number(), "b": number(), "c": number()}
    if family == 0:
        body = "(sum i n (sum j m (mul (at x i) (at y j))))"
        declaration = "(x n) (y m)"
    elif family == 1:
        data["D"] = {(i, j): number() if i == j else 0 for i in range(n) for j in range(n)}
        body = "(tab i n (sum j n (mul (at x j) (at D j i))))"
        declaration = "(x n) (diagonal D n)"
    elif family == 2:
        data["L"], data["R"] = array(n, r), array(r, m)
        data["A"] = {(i, j): sum(data["L"][i, k] * data["R"][k, j] for k in range(r))
                     for i in range(n) for j in range(m)}
        body = "(sum i n (sum j m (at A i j)))"
        declaration = "(L n r) (R r m) (factor A L R k)"
    elif family == 3:
        step = rng.choice(("(add (at x j) (prev j))", "(mul (prev j) (at x j))",
                           "(sub (mul a (prev j)) (at x j))"))
        body = f"(prefix i j n b {step})"
        declaration = "(a) (b) (x n)"
    elif family == 4:
        k, t = rng.randrange(2, 60), rng.randrange(2, 60)
        op = rng.choice(("add", "sub"))
        body = f"(sum i n ({op} (square (index i)) (mul {k} (sub (index i) {t}))))"
        declaration = ""
    elif family == 5:
        term = rng.choice(("a", "b", "c"))
        body = f"(prod j m (add (mul (at y j) {term}) (mul {term} a)))"
        declaration = "(a) (b) (c) (y m)"
    elif family == 6:
        shape = rng.choice(("add", "sub", "mul"))
        body = f"(tab i n ({shape} (sub (add (at x i) b) b) c))"
        declaration = "(x n) (b) (c)"
    elif family == 7:
        k = rng.randrange(1, 21)
        op = rng.choice(("add", "sub"))
        cell = rng.choice(("(index i)", "(square (index i))"))
        body = f"(sum i n (mul {cell} ({op} (mul {k} (extent n)) (index i))))"
        declaration = ""
    else:
        def scalar(level):
            if level == 0 or rng.random() < 0.15:
                return rng.choice(("a", "b", "c", "0", "1"))
            op = rng.choice(("add", "sub", "mul"))
            return f"({op} {scalar(level - 1)} {scalar(level - 1)})"
        body, declaration = scalar(3), "(a) (b) (c)"
    source = (f"(derive (dims (n {n}) (m {m}) (r {r})) (inputs {declaration}) "
              f"(objective {objective}) {body})")
    return source, dims, data


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("engine", type=Path)
    parser.add_argument("checker", type=Path)
    parser.add_argument("seed", type=int)
    parser.add_argument("count", type=int)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    args.directory.mkdir(exist_ok=True, parents=True)
    rng = random.Random(args.seed)
    durations = []
    statuses = Counter()
    checked = rejected = 0
    proof = args.directory / "candidate.cert"
    report = args.directory / "benchmark.jsonl"
    with report.open("w", encoding="utf-8") as log:
        for i in range(args.count):
            query, dims, inputs = generate(rng, i % 9)
            start = time.perf_counter()
            result = subprocess.run([args.engine.resolve(), "--cs", "--derive"], input=query,
                                    capture_output=True, text=True, timeout=30, check=True)
            durations.append(time.perf_counter() - start)
            obj = json.loads(result.stdout)
            statuses[obj["status"]] += 1
            log.write(json.dumps({"query": query, "status": obj["status"], "search": obj["search"],
                                  "seconds": durations[-1], "seed": args.seed, "case": i}) + "\n")
            try:
                assert obj["source"] == query
                assert (obj["status"] == "PROVED") == bool(obj["alternatives"])
                if obj["status"] != "PROVED":
                    continue
                source = parse(query)[-1]
                before, w, r = run(source, dims, inputs)
                assert (w, r) == (obj["source_cost"]["work"], obj["source_cost"]["reads"])
                for alt in obj["alternatives"]:
                    after, w, r = run(parse(alt["expression"]), dims, inputs)
                    assert before == after
                    assert (w, r) == (alt["cost"]["work"], alt["cost"]["reads"])
                    proof.write_text(alt["certificate"], encoding="ascii")
                    verify = subprocess.run([args.checker.resolve(), "--expect", query, alt["answer"], proof],
                                            capture_output=True, text=True, timeout=30)
                    assert verify.returncode == 0 and "ACCEPTED" in verify.stdout
                    checked += 1
                    for changed in mutate(query):
                        if run(parse(changed)[-1], dims, inputs)[0] == before:
                            continue
                        forged = alt["certificate"].replace(query.encode().hex(), changed.encode().hex())
                        assert forged != alt["certificate"]
                        proof.write_text(forged, encoding="ascii")
                        verdict = subprocess.run([args.checker.resolve(), "--expect", changed, alt["answer"], proof],
                                                 capture_output=True, text=True, timeout=30)
                        assert verdict.returncode and "REJECTED" in verdict.stdout
                        rejected += 1
                        break
            except (AssertionError, KeyError) as error:
                print(f"BUG seed={args.seed} case={i} input={query}")
                raise error
    print(f"seed={args.seed} cases={args.count} status={dict(statuses)} checked={checked} rejected={rejected}")
    if durations:
        print(f"engine process latency median={statistics.median(durations)*1000:.3f} ms")


if __name__ == "__main__":
    main()
