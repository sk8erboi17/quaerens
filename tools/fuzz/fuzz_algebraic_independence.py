"""Oracolo per le relazioni su Q, capitolo 470.

Uso: python3 -I fuzz_algebraic_independence.py ENGINE CHECKER SEED COUNT WORK

Per p primo il polinomio X^d-p è irriducibile per Eisenstein. L'oracolo
costruisce d colonne di interi in questa base e usa la formula di Leibniz
per il determinante. Nessun isolamento né eliminazione di Gauss.
"""
import itertools
import math
import random
import re
import subprocess
import sys
from pathlib import Path


def determinant(columns):
    """Somma con segno dei prodotti indicizzati dalle permutazioni."""
    result = 0
    for p in itertools.permutations(range(len(columns))):
        inv = sum(y > x for i, x in enumerate(p) for y in p[:i])
        result += (-1)**inv * math.prod(col[j] for col, j in zip(columns, p))
    return result


def generate(rng):
    """Genera colonne arbitrarie e introduce anche dipendenze non banali."""
    n = rng.randrange(2, 5)
    prime = rng.choice([2, 3, 5, 7, 11, 13, 17, 19])
    root = rf"\sqrt[{n}]{{{prime}}}"
    columns = [[rng.randrange(-5, 6) for _ in range(n)] for _ in range(n)]
    if rng.randrange(2):
        columns[-1] = [2*x - y for x, y in zip(columns[0], columns[1])]
    names = rng.sample("abcdfghklmnpqrstuvwxy", n)
    terms = []
    for letter, col in zip(names, columns):
        body = str(col[0]) + "".join(f"{c:+d}{root}^{{{j}}}" for j, c in enumerate(col[1:], 1))
        terms.append(f"{letter}({body})")
    rng.shuffle(terms)
    conclusion = r" \land ".join(x+"=0" for x in reversed(names))
    formula = r"\forall " + ",".join(names) + r" \in \mathbb{Q}\ ("
    return formula + "+".join(terms) + r"=0 \implies " + conclusion + ")", determinant(columns) != 0


def main():
    """Confronta l'interfaccia pubblica, poi rilegge e altera i certificati."""
    engine, checker, seed, count, folder = sys.argv[1:]
    rng = random.Random(int(seed))
    work = Path(folder)
    work.mkdir(parents=True, exist_ok=True)
    cases = [generate(rng) for _ in range(int(count))]
    source = work / "inputs.tex"
    proof = work / "answers.cert"
    source.write_text("\\begin{enumerate}\n" + "".join(
        "\\item $\\displaystyle " + s + "$\n" for s, _ in cases) + "\\end{enumerate}\n")
    run = subprocess.run([engine, "--certificates", proof, source], text=True, capture_output=True)
    (work / "verdicts.log").write_text(run.stdout + run.stderr)
    results = re.findall(r"^\s*(\d+)\. (.*)$", run.stdout, re.M)
    if len(results) != len(cases) or run.returncode < 0:
        raise SystemExit("incomplete engine run")
    certified = 0
    bugs = 0
    for (number, verdict), (s, truth) in zip(results, cases):
        if not verdict.startswith(("PROVED", "FALSE")):
            print("OPEN", number, s)
            continue
        if verdict.startswith("PROVED") != truth or "certificate checked" not in verdict:
            print("BUG", number, verdict, s)
            bugs += 1
        certified += 1
    text = proof.read_text()
    records = re.findall(r"^certificate algebraic-independence\n.*?^end\n", text, re.M | re.S)
    if len(records) != certified:
        raise SystemExit("missing source-bound records or a different method won")
    if records:
        subprocess.run([checker, proof], check=True, stdout=subprocess.DEVNULL)
    # Il cambio di verdetto conserva la sintassi. Una seconda falsificazione
    # rimuove il dominio su Q lasciando intatte tutte le coordinate.
    mutations = []
    for item in records:
        mutations.append(re.sub(r"result (true|false)", lambda m:
            "result false" if m[1] == "true" else "result true", item))
        altered = item.replace(b"mathbb{Q}".hex(), b"mathbb{R}".hex(), 1)
        assert altered != item
        mutations.append(altered)
    forged = work / "forged.cert"
    forged.write_text("".join(mutations))
    replay = subprocess.run([checker, forged], text=True, capture_output=True)
    (work / "rejections.log").write_text(replay.stdout)
    accepted = replay.stdout.count(". ACCEPTED")
    if accepted or replay.stdout.count(". REJECTED") != len(mutations) or replay.returncode != 1:
        print("BUG: inconsistent forgery replay")
        bugs += 1
    print(f"seed {seed}, decided {certified}/{count}, BUG {bugs}, accepted forgeries {accepted}/{len(mutations)}")
    if bugs or not certified:
        sys.exit(1)


if __name__ == "__main__":
    main()
