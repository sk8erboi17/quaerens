"""Confronta le formule stampate con l'enumerazione dei campioni Bernoulli.

Uso: python3 -I fuzz_bernoulli_blocks.py <eseguibile> <seme> <quanti> <cartella>
L'oracolo fissa il totale dei successi e conta le stringhe binarie che
soddisfano l'evento. Per le potenze conta le stringhe che iniziano con r
successi. Il lettore LaTeX serve soltanto a valutare la formula consegnata.
"""
from fractions import Fraction
from itertools import product
from math import comb
from pathlib import Path
import operator
import random
import re
import runpy
import subprocess
import sys

Parser = runpy.run_path(str(Path(__file__).with_name("latex_oracle.py")))["Parser"]
relations = {"=": operator.eq, r"\ne": operator.ne, ">": operator.gt,
             "<": operator.lt, r"\ge": operator.ge, r"\le": operator.le}
arithmetic = {"add": operator.add, "sub": operator.sub, "mul": operator.mul,
              "div": operator.truediv, "powe": operator.pow}


def read(text):
    """Legge tutto un operando e segnala eventuali caratteri residui."""
    parser = Parser(text)
    result = parser.expr()
    assert parser.peek()[0] == "END", text
    return result


def value(tree, env):
    """Applica la convenzione combinatoria per gli indici fuori supporto."""
    op = tree[0]
    if op == "num":
        return Fraction(tree[1])
    if op == "var":
        return env[tree[1]]
    a = value(tree[1], env)
    if op == "neg":
        return -a
    b = value(tree[2], env)
    if op == "binom":
        assert int(a) == a and int(b) == b and a >= 0
        return Fraction(comb(int(a), int(b)) if 0 <= b <= a else 0)
    return arithmetic[op](a, b)


def answers(formula, n):
    """Valuta la statistica restituita dal motore su tutti i totali possibili."""
    env = {}
    if formula.startswith(r"\begin{cases}"):
        weight, clause = formula.removeprefix(r"\begin{cases}").split(" & ", 1)
        low, high = re.match(r"0\\le (.*?)\\le (.*?),", clause).groups()
        if not 0 <= value(read(low), env) <= value(read(high), env):
            return None
        formula = weight
    if not formula.startswith(r"\sum"):
        weight = read(formula)
        return [value(weight, {"t": t}) for t in range(n + 1)]
    match = re.fullmatch(r"\\sum_\{j=(.*?)\}\^\{(.*?)\}\\mathbf\{1\}_\{\\\{(.*?)\\\}\}(.*)", formula)
    lower, upper, event, weight = match.groups()
    left, relation, right = re.split(r"(\\(?:ne|le|ge)(?![a-z])|=|<|>)", event)
    left, right, weight = map(read, (left, right, weight))
    result = []
    for t in range(n + 1):
        estimate = 0
        for j in range(int(value(read(lower), {})), int(value(read(upper), {})) + 1):
            env = {"t": t, "j": j}
            if relations[relation](value(left, env), value(right, env)):
                estimate += value(weight, env)
        result.append(estimate)
    return result


def experiment(rng):
    """Genera bersaglio e valori attesi senza conoscere il metodo del motore."""
    n = rng.randint(1, 9)
    m = rng.randint(0, n)
    k = rng.randint(-2, n + 2)
    if rng.randrange(4) == 0:
        form = rf"\operatorname{{BernoulliUMVUE}}_{{{n}}}(p^{{{k}}})"
        if not 0 <= k <= n:
            return form, n, None
        predicate = lambda bits: all(bits[:k])
    else:
        rel = rng.choice(list(relations))
        threshold = lambda a, b: k
        terms = [("A", lambda a, b: a), ("B", lambda a, b: b),
                 ("A-B", lambda a, b: a-b), ("A^2+B", lambda a, b: a*a+b), (str(k), threshold)]
        lhs, left = rng.choice(terms)
        rhs, right = rng.choice(terms)
        form = rf"\operatorname{{BernoulliUMVUE}}_{{{n},{m}}}(\Pr({lhs}{rel} {rhs}))"

        def predicate(bits):
            a, b = sum(bits[:m]), sum(bits[m:])
            return relations[rel](left(a, b), right(a, b))

    hits, counts = [0] * (n + 1), [0] * (n + 1)
    for bits in product(range(2), repeat=n):
        t = sum(bits)
        hits[t] += predicate(bits)
        counts[t] += 1
    return form, n, [Fraction(good, total) for good, total in zip(hits, counts)]


def main():
    """Confronta ogni risposta con l'oracolo; conserva i dati nella cartella richiesta."""
    program, seed, count, folder = sys.argv[1:]
    work = Path(folder)
    work.mkdir(parents=True, exist_ok=True)
    rng = random.Random(int(seed))
    cases = [experiment(rng) for _ in range(int(count))]
    path = work / "bernoulli_blocks.tex"
    path.write_text("\\begin{enumerate}\n" + "".join("\\item $\\displaystyle " + f + "$\n" for f, _, _ in cases) + "\\end{enumerate}\n")
    proc = subprocess.run([program, str(path)], capture_output=True, text=True)
    (work / "results.log").write_text(proc.stdout + proc.stderr)
    lines = re.findall(r"^\s*\d+\. (.+)$", proc.stdout, re.M)
    if len(lines) != len(cases):
        raise SystemExit("missing outcomes")
    for (form, n, expected), line in zip(cases, lines):
        if not line.startswith("SOLVED") or answers(line.split("certificate checked: ", 1)[1], n) != expected:
            raise SystemExit(f"BUG {form}\n{line}\nexpected {expected}")
    print(f"{count}/{count} matched exhaustive enumeration; seed {seed}")


if __name__ == "__main__":
    main()
