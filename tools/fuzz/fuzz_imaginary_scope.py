r"""Controlli del ramo principale in presenza di una i libera.

Uso: python3 -I fuzz_imaginary_scope.py MOTORE VERIFICATORE SEME NUMERO CARTELLA

Per a positivo e n dispari > 1, la radice reale di -a^n è -a.
Quella complessa principale ha argomento pi/n. Il contratto rifiuta
l'ambiguità anche se un altro termine moltiplica i per zero. I falsi
certificati usano una potenza corretta con il ramo sbagliato.
"""

from collections import Counter
from pathlib import Path
import random
import re
import subprocess
import sys


def field(key, value):
    """Lunghezza ed esadecimale dell'argomento scritto."""
    data = value.encode("ascii")
    return f"{key} {len(data)} {data.hex()}\n"


def forged(source, family, a):
    """Il controllo autonomo non riceve dati dal motore."""
    if family == "real-matrix":
        body = f"atoms 1\nimaginary\nwitnesses 1\n terms 1 -{a} 1 0\n"
        answer = "true"
    else:
        body = f"basis 0\nroots 1\nroot 0\nreal -{a} 1\nimag 0 1\nresult true\n"
        answer = r"\mathrm{true}"
    return (f"certificate {family}\nversion 1\n" + field("source", source) +
            body + field("answer", answer) + "end\n\n")


def generate(rng, index):
    """Le prime quattro classi sono confronti esatti, le altre ambigue."""
    a, n = rng.randint(1, 8), rng.choice((3, 5, 7, 9, 11))
    digit = rng.randrange(9)
    unit = rng.choice(("i", r"\mathrm{i}"))
    term = str(digit) + unit
    mode = index % 10
    x = a ** n
    negative = mode == 0 or mode >= 4
    rad = rf"\sqrt[{n}]{{{-x if negative else x}}}"
    family = "exact-algebraic"
    if mode == 0:
        source = f"{rad}=-{a}"
    elif mode in (1, 2, 4):
        source = f"{rad}+{term}={a if mode == 1 else -a}+{term}"
    elif mode in (3, 5):
        family = "real-matrix"
        source = (rf"\begin{{pmatrix}}{rad}&{unit}\end{{pmatrix}}=" +
                  rf"\begin{{pmatrix}}{-a if negative else a}&{unit}\end{{pmatrix}}")
    elif mode == 6:
        family = "algebraic-matrix"
        source = rf"\det\begin{{pmatrix}}{unit}&0\\0&{rad}\end{{pmatrix}}=-{a}{unit}"
    elif mode == 7:
        source = f"{term}+{rad}={term}-{a}"
    elif mode == 8:
        op = rng.choice((r"\Re", r"\operatorname{ Re }", r"\operatorname{conj}", r"\overline"))
        source = rf"{op}{{{rad}}}=-{a}" if op == r"\overline" else rf"{op}({rad})=-{a}"
    else:
        source = rf"\operatorname{{value}}_{{\mathbb{{C}}}}({rad})=-{a}"
    expected = "OPEN" if mode >= 4 else "FALSE" if mode == 2 else "PROVED"
    return source, expected, forged(source, family, a) if mode >= 4 else ""


def main():
    """Verifica i verdetti e la distinzione tra testimoni validi e falsi."""
    engine, checker, seed, count, folder = sys.argv[1:]
    rng = random.Random(int(seed))
    work = Path(folder)
    work.mkdir(parents=True, exist_ok=True)
    totals = Counter()
    for start in range(0, int(count), 100):
        cases = [generate(rng, j) for j in range(start, min(start + 100, int(count)))]
        stem = work / str(start)
        document, cert = stem.with_suffix(".tex"), stem.with_suffix(".cert")
        document.write_text("".join(r"\item $\displaystyle " + text + "$\n" for text, _, _ in cases))
        run = subprocess.run([engine, "--certificates", cert, document], capture_output=True, text=True)
        stem.with_suffix(".log").write_text(run.stdout + run.stderr)
        results = re.findall(r"^\s*\d+\. (PROVED|FALSE|SOLVED|NOT PROVED|UNSUPPORTED)", run.stdout, re.M)
        if len(results) != len(cases) or "WARNING:" in run.stdout + run.stderr:
            raise RuntimeError(f"incomplete or inconsistent run in {stem}")
        for result, (text, expected, _) in zip(results, cases):
            actual = "OPEN" if result in ("NOT PROVED", "UNSUPPORTED") else result
            totals[actual] += 1
            if actual != expected:
                print("SUSPECT" if actual == "OPEN" else "BUG", text, expected, actual)
                totals["mismatches"] += 1
        valid = sum(result in ("PROVED", "FALSE") for result in results)
        if valid:
            run = subprocess.run([checker, cert], capture_output=True, text=True, check=True)
            if run.stdout.count(". ACCEPTED") != valid:
                raise RuntimeError(f"missing checked certificate in {stem}")
            totals["accepted"] += valid
        mutants = [bad for _, _, bad in cases if bad]
        if mutants:
            bad = stem.with_suffix(".mutant")
            bad.write_text("".join(mutants))
            run = subprocess.run([checker, bad], capture_output=True, text=True)
            stem.with_suffix(".checks").write_text(run.stdout + run.stderr)
            if run.stdout.count(". REJECTED") != len(mutants) or run.stdout.count("principal") != len(mutants):
                raise RuntimeError(f"BUG or invalid mutant in {stem}")
            totals["rejected"] += len(mutants)
    print("seed", seed, dict(totals))
    return int(totals["mismatches"] != 0)


if __name__ == "__main__":
    raise SystemExit(main())
