"""Miscele caratteristiche, leggi finite e fasi in Z/4Z.
Uso: python3 -I tools/fuzz/fuzz_characteristic_mixture.py motore checker seme numero cartella
"""
from fractions import Fraction
from itertools import product
from pathlib import Path
import math
import random
import re
import subprocess
import sys


def generate(rng):
    """Genera prodotti indipendenti e pendenze polinomiali intere."""
    f, g, t, u = rng.sample("abcfghjklmnprstuvxyz", 4)
    law = rng.choice("ABCDEFGH")
    count = rng.randint(1, 4)
    weights = [rng.randint(1, 8) for _ in range(count)]
    valid = rng.choice((True, False))
    total = sum(weights) + (0 if valid else 1)
    terms, rendered = [], []
    for weight in weights:
        factors = [(rng.choice((f, g)), rng.randint(-3, 4), rng.randint(-4, 2), rng.randint(1, 4))
                   for _ in range(rng.randint(1, 4))]
        terms.append((Fraction(weight, total), factors))
        rendered.append(rf"\frac{{{weight}}}{{{total}}}" + "".join(
            rf"{k}(({a}{u}^{n}{b:+d}){t})" for k, a, b, n in factors))
    claim = (rf"\forall {law}\in\operatorname{{CDF}}\ \forall {f},{g}\in\operatorname{{Characteristic}}\ "
             rf"(\operatorname{{Map}}_{{{t}}}(\int_{{\mathbb{{R}}}}({'+'.join(rendered)})\,d{law}({u}))"
             rf"\in\operatorname{{Characteristic}})")
    laws = {}
    for symbol in (f, g, law):
        p = Fraction(rng.randint(1, 9), 10)
        laws[symbol] = [(rng.randint(-5, -1), p), (rng.randint(1, 5), 1-p)]
    return claim, terms, laws, law, valid


def exact(case):
    """Confronta prodotti complessi e legge diretta della somma aleatoria.
    Gli angoli sono multipli di pi/2. Le parti reali e immaginarie sono
    razionali e si calcolano senza approssimare alcun angolo.
    """
    _, terms, laws, name, valid = case
    phases = [(1, 0), (0, 1), (-1, 0), (0, -1)]

    def transform(distribution, t):
        x = y = 0
        for z, p in distribution:
            c, s = phases[t*z % 4]
            x += p*c
            y += p*s
        return x, y

    atoms = []
    for u, p in laws[name]:
        for w, factors in terms:
            for outcome in product(*(laws[k] for k, *_ in factors)):
                mass = w*p*math.prod(q for _, q in outcome)
                value = sum((a*u**n+b)*z for (z, _), (_, a, b, n) in zip(outcome, factors))
                atoms.append((value, mass))
    if (sum(p for _, p in atoms) == 1) != valid:
        raise SystemExit("Internal error in the normalization of the finite model")
    for t in range(4):
        real = imaginary = 0
        for u, p in laws[name]:
            for w, factors in terms:
                x, y = 1, 0
                for k, a, b, n in factors:
                    c, s = transform(laws[k], t*(a*u**n+b))
                    x, y = x*c-y*s, x*s+y*c
                real += p*w*x
                imaginary += p*w*y
        if (real, imaginary) != transform(atoms, t):
            raise SystemExit("Independent computations of the finite mixture disagree")


def check(seed, i, proof, status, case):
    """Controlla il verdetto e la normalizzazione, poi altera il certificato."""
    statement, terms, _, _, truth = case
    exact(case)
    result = "true" if truth else "false"
    if (r"\displaystyle " + statement).encode().hex() not in proof or f"\nresult {result}\n" not in proof:
        raise SystemExit(f"BUG {seed} item {i}: inconsistent source or verdict")
    raw = re.sub(r"\(/ (-?\d+) (\d+)\)", r"\1/\2", proof)
    row = re.search(r"\nterms (\d+)\nfactors (\d+)\nmass (\S+)\n", raw)
    if (not row or int(row[1]) != len(terms) or int(row[2]) != sum(len(f) for _, f in terms)
            or Fraction(row[3]) != sum(w for w, _ in terms) or (status == "PROVED") != truth):
        raise SystemExit(f"BUG {seed} item {i}: incorrect characteristic mixture")
    return re.sub(r"\nmass [^\n]+", "\nmass -1", proof)


def main():
    """Si ripetono i controlli con il solo verificatore in un processo distinto."""
    engine, checker, seed, count, folder = sys.argv[1:]
    work, rng = Path(folder), random.Random(int(seed))
    work.mkdir(parents=True, exist_ok=True)
    cases = [generate(rng) for _ in range(int(count))]
    source, proofs = work / "characteristic.tex", work / "characteristic.ck"
    source.write_text("\\begin{enumerate}\n" + "".join(f"\\item $\\displaystyle {s}$\n" for s, *_ in cases)
                      + "\\end{enumerate}\n")
    run = subprocess.run([engine, "--certificates", str(proofs), str(source)], capture_output=True, text=True)
    (work / "characteristic.log").write_text(run.stdout + run.stderr)
    results = re.findall(r"^ *\d+\. (PROVED|FALSE)", run.stdout, re.M)
    records = re.findall(r"certificate characteristic-mixture\n.*?\nend\n", proofs.read_text(), re.S)
    if run.returncode < 0 or len(cases) != len(results) or len(cases) != len(records):
        raise SystemExit(f"Incomplete run for {source}")
    changed = [check(seed, i, p, s, c) for i, (p, s, c) in enumerate(zip(records, results, cases), 1)]
    toggled = [p.replace("result true", "result false") if s == "PROVED"
               else p.replace("result false", "result true") for p, s in zip(records, results)]
    for name, stream in (("original", records), ("changed", changed), ("toggled", toggled)):
        path = work / f"{name}.ck"
        path.write_text("\n".join(stream))
        out = subprocess.run([checker, str(path)], capture_output=True, text=True)
        (work / f"{name}.log").write_text(out.stdout + out.stderr)
        verdicts = re.findall(r"^ *(\d+)\. (\w+)", out.stdout, re.M)
        if out.returncode < 0 or len(verdicts) != len(cases):
            raise SystemExit(f"Incomplete checker run for {path}")
        for i, (number, verdict) in enumerate(verdicts):
            if int(number) != i+1 or (verdict == "ACCEPTED") != (name == "original"):
                raise SystemExit(f"BUG {path} item {i+1}: {verdict}")
    positive = results.count("PROVED")
    print(f"seed {seed}: {positive} proved, {len(cases)-positive} refuted, "
          f"{4*len(cases)} exact phases, {2*len(cases)} alterations refused")


if __name__ == "__main__":
    main()
