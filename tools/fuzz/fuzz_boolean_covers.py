"""Confronta le coperture booleane con un oracolo esaustivo indipendente.
Uso: python3 -I fuzz_boolean_covers.py MOTORE CHECKER SEME NUMERO CARTELLA
"""

import argparse
import itertools
from pathlib import Path
import random
import re
import subprocess


def all_products(names):
    """Genera tutte le congiunzioni, anche quelle non massimali."""
    inputs = list(itertools.product((0, 1), repeat=len(names)))
    for cube in itertools.product((None, 0, 1), repeat=len(names)):
        literals = [name if bit else r"\neg " + name for name, bit in zip(names, cube) if bit is not None]
        rows = frozenset(i for i, row in enumerate(inputs)
                         if all(x is None or x == y for x, y in zip(cube, row)))
        term = r"\land ".join(literals)
        yield rows, len(literals), ("(" + term + ")" if len(literals) > 1 else term or "1")


def minimum(table, products):
    """Passa una volta per ogni prodotto: si sceglie di prenderlo oppure no."""
    goals = frozenset(i for i, value in enumerate(table) if value == "1")
    forbidden = frozenset(i for i, value in enumerate(table) if value == "0")
    costs = {frozenset(): (0, 0)}
    for rows, literals, _ in products:
        if rows & forbidden or not rows & goals:
            continue
        for done, (nt, nl) in list(costs.items()):
            new = done | (rows & goals)
            cost = nt + 1, nl + literals
            if new not in costs or cost < costs[new]:
                costs[new] = cost
    return costs[goals]


def evaluate(expression, names):
    """Rilegge i prodotti stampati, inclusi i termini duplicati."""
    inputs = list(itertools.product((0, 1), repeat=len(names)))
    if expression == "0":
        return set(), (0, 0)
    if expression == "1":
        return set(range(len(inputs))), (1, 0)
    covered, terms, literals = set(), 0, 0
    for term in expression.split(r"\lor"):
        factors = term.strip().removeprefix("(").removesuffix(")").split(r"\land")
        restriction = {}
        for literal in factors:
            match = re.fullmatch(r"(\\neg\s+)?([a-z])", literal.strip())
            if not match or match[2] not in names or match[2] in restriction:
                raise ValueError(expression)
            restriction[match[2]] = int(not match[1])
            literals += 1
        for i, row in enumerate(inputs):
            if all(row[names.index(k)] == v for k, v in restriction.items()):
                covered.add(i)
        terms += 1
    return covered, (terms, literals)


def is_minimum(expression, names, table, optimum):
    rows, cost = evaluate(expression, names)
    return cost == optimum and all(value == "X" or (i in rows) == (value == "1")
                                   for i, value in enumerate(table))


def lenient(expression, names, table):
    """Simula le porte in logica a tre valori: negazione, minimo e massimo."""
    if expression in ("0", "1"):
        return all(bit == expression for bit in table)
    terms = []
    for product in expression.split(r"\lor"):
        gates = []
        for term in product.strip().strip("()").split(r"\land"):
            pieces = term.strip().split()
            if len(pieces) not in (1, 2) or (len(pieces) == 2 and pieces[0] != r"\neg"):
                raise ValueError(term)
            gates.append((names.index(pieces[-1]), len(pieces) == 2))
        terms.append(gates)
    inputs = list(itertools.product((0, 2), repeat=len(names)))
    for partial in itertools.product((0, 1, 2), repeat=len(names)):
        specified = {table[i] for i, bits in enumerate(inputs)
                     if all(p == 1 or p == bit for p, bit in zip(partial, bits))}
        if len(specified) != 1:
            continue
        required = 2 if specified == {"1"} else 0
        actual = max(min(2 - partial[i] if invert else partial[i] for i, invert in group) for group in terms)
        if actual != required:
            return False
    return True


def tables(rng, count):
    for table in itertools.product("01X", repeat=4):
        yield ("a", "b"), table
    for table in itertools.product("01", repeat=8):
        yield ("a", "b", "c"), table
    for _ in range(count):
        n = rng.randrange(1, 5)
        names = tuple(rng.sample("abcdefgh", n))
        yield names, tuple(rng.choice("0011X") for _ in range(1 << n))


def worst_cover_size(arity):
    """La distanza partendo dalla funzione zero conta i prodotti di una copertura ottima."""
    terms = [sum(1 << row for row in rows) for rows, _, _ in all_products("abcd"[:arity])]
    seen = {0}
    layer = {0}
    depth = 0
    while len(seen) < 1 << (1 << arity):
        layer = {state | term for state in layer for term in terms} - seen
        if not layer:
            raise RuntimeError("The minterms did not span all truth tables")
        seen.update(layer)
        depth += 1
    return depth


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
    data = []
    for i, (names, table) in enumerate(tables(rng, args.count)):
        products = list(all_products(names))
        optimum = minimum(table, products)
        source = r"\operatorname{MinSOP}_{(" + ",".join(names) + ")}(" + ",".join(table) + ")"
        data.append((source, names, table, optimum, None))
        if i % 2:
            terms = [term for _, n, term in products if n]
            expression = r"\lor ".join(rng.choices(terms, k=rng.randrange(1, 5)))
        else:
            terms = [term for rows, n, term in products if n == len(names) and table[next(iter(rows))] == "1"]
            expression = r"\lor ".join(terms) or "0"
        data.append((source + r"\ni " + expression, names, table, optimum, expression))
        if "X" not in table:
            circuit = source.replace("MinSOP", "LenientSOP")
            data.append((circuit, names, table, None, None))
            data.append((circuit + r"\ni " + expression, names, table, None, expression))
    for arity in range(5):
        bound = worst_cover_size(arity)
        formula = rf"\operatorname{{MaxSOPTerms}}({arity})"
        data.append((formula, None, str(bound), "SOLVED", None))
        for test in (bound - 1, bound, bound + 1, rng.randrange(12)):
            for relation, truth in (("=", bound == test), (r"\le", bound <= test)):
                data.append((formula + relation + str(test), None, "", "PROVED" if truth else "FALSE", None))
    source = work / "tables.tex"
    proof = work / "tables.cert"
    source.write_text(r"\begin{enumerate}" + "\n" + "".join(
        r"\item $\displaystyle " + row[0] + "$\n" for row in data) + r"\end{enumerate}" + "\n")
    run = subprocess.run([args.engine.resolve(), "--certificates", proof, source], cwd=work, text=True, capture_output=True)
    (work / "engine.log").write_text(run.stdout + run.stderr)
    results = re.findall(r"^\s*(\d+)\. (NOT PROVED|UNSUPPORTED|PROVED|FALSE|SOLVED)([^\n]*)", run.stdout, re.M)
    if len(results) != len(data):
        raise SystemExit(f"Incomplete output: {len(results)} of {len(data)}")
    errors = 0
    for i, ((formula, names, table, optimum, submitted), (idx, verdict, detail)) in enumerate(zip(data, results), 1):
        try:
            if names is None:
                correct = verdict == optimum and (verdict != "SOLVED" or detail.split("certificate checked: ")[-1] == table)
            elif submitted is None:
                expression = detail.split("certificate checked: ")[-1]
                holds = lenient(expression, names, table) if optimum is None else is_minimum(expression, names, table, optimum)
                correct = verdict == "SOLVED" and holds
            else:
                holds = lenient(submitted, names, table) if optimum is None else is_minimum(submitted, names, table, optimum)
                correct = verdict == ("PROVED" if holds else "FALSE")
        except ValueError:
            correct = False
        if int(idx) != i or not correct:
            print(f"{'GAP' if verdict in ('NOT PROVED', 'UNSUPPORTED') else 'BUG'} {i} {formula}: {verdict}{detail}")
            errors += 1
    replay = subprocess.run([args.checker.resolve(), proof], cwd=work, text=True, capture_output=True)
    (work / "checker.log").write_text(replay.stdout + replay.stderr)
    accepted = len(re.findall(r"^\s*\d+\. ACCEPTED$", replay.stdout, re.M))
    if replay.returncode or accepted != len(data):
        raise SystemExit(f"Standalone checked {accepted} certificates, expected {len(data)}")
    print(f"Seed {args.seed}: {len(data)} requests, {accepted} certificates, {errors} discrepancies")
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(main())
