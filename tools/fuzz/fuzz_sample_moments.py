#!/usr/bin/env python3
"""Uso: python3 -I tools/fuzz/fuzz_sample_moments.py motore checker seme numero cartella.

Oracolo per campioni uniformi senza reinserimento. Si enumerano tutti i
sottoinsiemi etichettati e si calcolano i momenti direttamente sui valori.
Nessuna partizione di esponenti viene impiegata dall'oracolo.
"""
import itertools
import math
import random
import re
import subprocess
import sys
from fractions import Fraction
from pathlib import Path


def generate(rng):
    """Le etichette sono distinte anche quando i valori coincidono."""
    mode = rng.choice(("SampleMoment", "UnbiasedMoment"))
    a, b = rng.sample("mnPqRsT", 2)
    powers = tuple(rng.randint(1, 5) for _ in range(rng.randint(1, 4)))
    suffix = "_{" + a + "," + b + "}(" + ",".join(map(str, powers)) + ")"
    source = r"\operatorname{" + mode + "}" + suffix
    return source, mode, a, b, powers


def moment(values, powers):
    """Prodotto di somme di potenze nella definizione della domanda."""
    return math.prod(sum(x**k for x in values) for k in powers)


def interpret(answer, sizes, arrays):
    """Il dominio delle somme ordinate è l'insieme degli indici, senza ripetizioni."""
    value = Fraction(0)
    for term in answer.split(" + "):
        hit = re.fullmatch(r"(?:(\d+)\\,)?\\frac\{\(([a-zA-Z])\)_\{\\underline\{(\d+)\}\}\}"
                           r"\{\(([a-zA-Z])\)_\{\\underline\{(\d+)\}\}\}"
                           r"\\operatorname\{Distinct\}_\{([a-zA-Z])\}\(([\d,]+)\)", term)
        if not hit:
            raise ValueError(term)
        c, a, r, b, s, label, pattern = hit.groups()
        powers = tuple(map(int, pattern.split(",")))
        factor = Fraction(int(c or 1) * math.perm(sizes[a], int(r)), math.perm(sizes[b], int(s)))
        data = arrays[label]
        subtotal = sum(math.prod(data[i]**k for i, k in zip(idx, powers))
                       for idx in itertools.permutations(range(len(data)), len(powers)))
        value += subtotal * factor
    return value


def compare(rng, answer, mode, a, b, powers):
    """Tre controlli per ogni quesito, compresi il censimento e le unità a pari valore."""
    size = rng.randint(max(2, len(powers) + 1), 7)
    values = tuple(rng.randint(-3, 5) for _ in range(size - 1))
    population = (*values, rng.choice(values))
    for n in (size, len(powers), rng.randint(len(powers), size - 1)):
        sizes = {a: n, b: size}
        samples = list(itertools.combinations(population, n))
        if mode == "SampleMoment":
            target = Fraction(sum(moment(s, powers) for s in samples), len(samples))
            result = interpret(answer, sizes, {b: population})
        else:
            target = moment(population, powers)
            result = sum(interpret(answer, sizes, {a: s}) for s in samples) / len(samples)
        if result != target:
            raise ValueError((n, population, result, target))


def replace(proof, field, content):
    """Aggiorna anche il numero di byte del campo alterato."""
    row = f"\n{field} {len(content)} {content.encode().hex()}\n"
    return re.sub(r"\n" + field + r" .*?\n", row, proof)


def main():
    """Confronta anche il testo consegnato con quello letto dal verificatore."""
    engine, checker, seed, count, folder = sys.argv[1:]
    work, rng = Path(folder), random.Random(int(seed))
    work.mkdir(parents=True, exist_ok=True)
    data = [generate(rng) for _ in range(int(count))]
    source = work / "sampling.tex"
    proof_file = work / "sampling.ck"
    source.write_text("\\begin{enumerate}\n" + "".join(f"\\item $\\displaystyle {s}$\n" for s, *_ in data)
                      + "\\end{enumerate}\n")
    run = subprocess.run([engine, "--certificates", str(proof_file), str(source)], text=True, capture_output=True)
    (work / "sampling.log").write_text(run.stdout + run.stderr)
    proofs = re.findall(r"certificate sample-moment\n.*?\nend\n", proof_file.read_text(), re.S)
    answers = re.findall(r"^ *\d+\. SOLVED .*?certificate checked: (.+)$", run.stdout, re.M)
    if run.returncode or len(proofs) != len(data) or len(answers) != len(data):
        raise SystemExit(f"Incomplete run for seed {seed}: {len(proofs)}/{len(data)}")
    for i, ((statement, mode, a, b, powers), proof, answer) in enumerate(zip(data, proofs, answers)):
        expected = r"\displaystyle " + statement
        if expected.encode().hex() not in proof or answer.encode().hex() not in proof:
            raise SystemExit(f"BUG {seed} item {i+1}: statement or result mismatch")
        try:
            compare(rng, answer, mode, a, b, powers)
        except (ValueError, KeyError) as error:
            raise SystemExit(f"BUG {seed} item {i+1}: {statement} {error}") from error
        opposite = "UnbiasedMoment" if mode == "SampleMoment" else "SampleMoment"
        changed = replace(proof, "source", expected.replace(mode, opposite))
        scaled = replace(proof, "answer", "9\\," + answer)
        for label, blob in (("original", proof), ("data", changed), ("result", scaled)):
            path = work / f"{i}-{label}.ck"
            path.write_text(blob)
            out = subprocess.run([checker, str(path)], text=True, capture_output=True)
            accepted = "Summary: 1 certificates accepted, 0 not." in out.stdout
            if out.returncode < 0 or "Summary:" not in out.stdout or accepted != (label == "original"):
                raise SystemExit(f"BUG {path}: {out.stdout} {out.stderr}")
    total = sum(mode == "SampleMoment" for _, mode, *_ in data)
    print(f"seed {seed}: {total} moments, {len(data)-total} estimators, "
          f"{len(data)*3} exhaustive checks, {len(data)*2} alterations refused")


if __name__ == "__main__":
    main()
