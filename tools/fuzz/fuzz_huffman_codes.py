"""Verifica ottimi e appartenenza ai codici prefisso binari.
Uso: python3 -I fuzz_huffman_codes.py MOTORE CHECKER SEME NUMERO CARTELLA
"""

import argparse
from fractions import Fraction
from functools import lru_cache
import itertools
from pathlib import Path
import random
import re
import subprocess


def optimum(weights):
    """Prova tutte le bipartizioni dei simboli ai figli, senza scegliere i pesi minimi."""
    @lru_cache(maxsize=None)
    def cost(symbols):
        if len(symbols) < 2:
            return 0
        total = sum(weights[i] for i in symbols)
        rest = symbols[1:]
        values = []
        for mask in range((1 << len(rest)) - 1):
            left = (symbols[0],) + tuple(i for j, i in enumerate(rest) if mask & (1 << j))
            right = tuple(i for j, i in enumerate(rest) if not mask & (1 << j))
            values.append(total + cost(left) + cost(right))
        return min(values)
    return cost(tuple(range(len(weights))))


def pair(a, b):
    return "(" + ",".join(sorted((a, b))) + ")"


def admissible(weights):
    """Mantiene tutti gli alberi distinti che nascono da ogni scelta a pari peso."""
    @lru_cache(maxsize=None)
    def build(forest):
        if len(forest) < 2:
            return frozenset([forest[0][1] if forest else ""])
        first, second = sorted(w for w, _ in forest)[:2]
        result = set()
        for i, j in itertools.combinations(range(len(forest)), 2):
            a, x = forest[i]
            b, y = forest[j]
            if sorted((a, b)) != [first, second]:
                continue
            remaining = [node for k, node in enumerate(forest) if k not in (i, j)]
            remaining.append((a + b, pair(x, y)))
            result.update(build(tuple(sorted(remaining))))
        return frozenset(result)
    return build(tuple(sorted((w, str(j)) for j, w in enumerate(weights))))


def shape(words):
    """Riconosce un albero pieno riducendo prefissi adiacenti, indipendentemente dai pesi."""
    if not words:
        return ""
    if len(set(words)) < len(words):
        return None
    frontier = {word: str(j) for j, word in enumerate(words)}
    while len(frontier) > 1:
        key = max(frontier, key=lambda a: (len(a), a))
        if not key:
            return None
        parent = key[:-1]
        left, right = parent + "0", parent + "1"
        if parent in frontier or left not in frontier or right not in frontier:
            return None
        frontier[parent] = pair(frontier.pop(left), frontier.pop(right))
    return frontier.get("")


def words_for(tree, rng):
    """Assegna i versi degli archi dopo avere scelto i fratelli."""
    if not tree:
        return ()
    tokens = iter(re.findall(r"\d+|[(),]", tree))
    def read():
        value = next(tokens)
        if value != "(":
            return int(value)
        left = read()
        assert next(tokens) == ","
        right = read()
        assert next(tokens) == ")"
        return (left, right) if rng.getrandbits(1) else (right, left)
    paths = {}
    def walk(node, prefix):
        if isinstance(node, int):
            paths[node] = prefix
        else:
            walk(node[0], prefix + "0")
            walk(node[1], prefix + "1")
    walk(read(), "")
    return tuple(paths[j] for j in range(len(paths)))


def tuples(values):
    return "(" + ",".join(map(str, values)) + ")"


def random_cases(rng, count):
    for _ in range(count):
        n = rng.randrange(7)
        scale = rng.choice((1, 1, 2, 10**20))
        weights = tuple(scale * rng.randrange(6) for _ in range(n))
        best, trees = optimum(weights), admissible(weights)
        source = r"\operatorname{Huffman}" + tuples(weights)
        yield source, weights, best, trees, None
        word = words_for(rng.choice(sorted(trees)), rng)
        arbitrary = [str(i) for i in range(n)]
        while len(arbitrary) >= 2:
            rng.shuffle(arbitrary)
            arbitrary.append(pair(arbitrary.pop(), arbitrary.pop()))
        arbitrary = words_for(arbitrary[0] if n else "", rng)
        altered = list(word)
        if n:
            altered[rng.randrange(n)] += rng.choice(("0", "1"))
        for candidate in (word, arbitrary, tuple(altered)):
            yield source + r"\ni" + tuples(tuples(v) for v in candidate), weights, best, trees, candidate


def check_output(detail, weights, best, trees):
    text = detail.split("certificate checked: ")[-1]
    result = re.fullmatch(r"\((\d+),(\\bot|\d+|\\frac\{\d+\}\{\d+\}),\((.*)\)\)", text)
    if not result or int(result[1]) != best:
        return False
    if sum(weights):
        ratio = Fraction(best, sum(weights))
        want = str(ratio.numerator) if ratio.denominator == 1 else rf"\frac{{{ratio.numerator}}}{{{ratio.denominator}}}"
    else:
        want = r"\bot"
    words = tuple(word.replace(",", "") for word in re.findall(r"\(([01,]*)\)", result[3]))
    return (len(words) == len(weights) and tuples(tuples(v) for v in words)[1:-1] == result[3] and
            shape(words) in trees and sum(w * len(v) for w, v in zip(weights, words)) == best and result[2] == want)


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
    data = list(random_cases(random.Random(args.seed), args.count))
    tex, cert = work / "codes.tex", work / "codes.cert"
    tex.write_text(r"\begin{enumerate}" + "\n" + "".join(
        r"\item $\displaystyle " + row[0] + "$\n" for row in data) + r"\end{enumerate}" + "\n")
    run = subprocess.run([args.engine.resolve(), "--certificates", cert, tex], cwd=work, text=True, capture_output=True)
    (work / "engine.log").write_text(run.stdout + run.stderr)
    results = re.findall(r"^\s*(\d+)\. (NOT PROVED|UNSUPPORTED|PROVED|FALSE|SOLVED)([^\n]*)", run.stdout, re.M)
    if len(results) != len(data):
        raise SystemExit(f"Incomplete output: {len(results)} of {len(data)}")
    errors = 0
    for j, ((source, weights, best, trees, offered), (index, verdict, detail)) in enumerate(zip(data, results), 1):
        wanted = "SOLVED" if offered is None else ("PROVED" if shape(offered) in trees else "FALSE")
        if int(index) != j or verdict != wanted or (offered is None and not check_output(detail, weights, best, trees)):
            print(f"BUG {j} {source}: expected {wanted} at {best}, got {verdict}{detail}")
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
