r"""Controlli di sostituzione in somme e prodotti di funzioni dichiarate.

Uso: python3 -I fuzz_indexed_applications.py MOTORE VERIFICATORE SEME NUMERO CARTELLA

L'oracolo applica direttamente una funzione numerica di Python a ciascun
intero. Le lettere stampate possono coincidere o differire, senza effetto
sui valori calcolati. Cambiando il secondo membro si ottiene un falso.
"""

from collections import Counter
from math import prod
from pathlib import Path
import random
import re
import subprocess
import sys


def generate(rng, index):
    """Compone operazioni finite e applicazioni con uno o due argomenti."""
    i = rng.choice("ijklm")
    j = i if index % 4 < 2 else rng.choice("abrt")
    n, m = rng.randint(1, 4), rng.randint(1, 4)
    a, b = rng.randint(1, 3), rng.randint(1, 6)
    inner, outer = rng.choice(((sum, sum), (sum, prod), (prod, sum)))
    first = "sum" if inner is sum else "prod"
    second = "sum" if outer is sum else "prod"
    mode = index // 2 % 4

    def value(x, y):
        return inner((k * x + y) for k in range(1, n + 1))

    if mode == 0:
        definition, body = "f(x)", f"{i}x+{b}"
        call = f"f({a}{j}+{b})"
        result = outer(value(a * t + b, b) for t in range(1, m + 1))
    elif mode == 1:
        definition, body = "f(x,y)", f"{i}x+y"
        call = f"f({a}{j},{j}+{b})"
        result = outer(value(a * t, t + b) for t in range(1, m + 1))
    elif mode == 2:
        definition, body = "f(x)", f"{i}x+{b}"
        call = f"f(f({j}))"
        # Limita le grandezze dell'esercizio senza variare le regole.
        n = min(n, 2)
        m = min(m, 3)
        result = outer(value(value(t, b), b) for t in range(1, m + 1))
    else:
        # L'argomento y scambia il parametro formale x con l'indice y.
        definition, body = "f(x,y)", f"{i}x+y"
        j, call = "y", f"f(y,{a}y+{b})"
        result = outer(value(t, a * t + b) for t in range(1, m + 1))

    expected = "FALSE" if index % 2 else "PROVED"
    right = result + (rng.randint(1, 10) if index % 2 else 0)
    text = (rf"{definition}=\{first}_{{{i}=1}}^{{{n}}}({body}) \implies "
            rf"\{second}_{{{j}=1}}^{{{m}}} {call}={right}")
    return text, expected


def main():
    """Confronta tutti gli esiti e modifica ogni certificato valido."""
    engine, checker, seed, count, folder = sys.argv[1:]
    rng = random.Random(int(seed))
    work = Path(folder)
    work.mkdir(parents=True, exist_ok=True)
    totals = Counter()
    for start in range(0, int(count), 100):
        cases = [generate(rng, j) for j in range(start, min(start + 100, int(count)))]
        stem = work / str(start)
        document, cert = stem.with_suffix(".tex"), stem.with_suffix(".cert")
        document.write_text("".join(r"\item $\displaystyle " + text + "$\n" for text, _ in cases))
        run = subprocess.run([engine, "--certificates", cert, document], capture_output=True, text=True)
        stem.with_suffix(".log").write_text(run.stdout + run.stderr)
        results = re.findall(r"^\s*\d+\. (PROVED|FALSE|SOLVED|NOT PROVED|UNSUPPORTED)", run.stdout, re.M)
        if len(results) != len(cases) or "WARNING:" in run.stdout + run.stderr:
            raise RuntimeError(f"incomplete or inconsistent run in {stem}")
        for result, (text, expected) in zip(results, cases):
            totals[result] += 1
            if result != expected:
                print("SUSPECT" if result in ("NOT PROVED", "UNSUPPORTED") else "BUG", text, expected, result)
                totals["mismatches"] += 1
        valid = results.count("PROVED")
        if not valid:
            continue
        text = cert.read_text()
        run = subprocess.run([checker, cert], capture_output=True, text=True, check=True)
        if text.count("certificate partial\nscoped\n") != valid or run.stdout.count(". ACCEPTED") != valid:
            raise RuntimeError(f"missing checked certificate in {stem}")
        totals["accepted"] += valid
        mutated, edits = re.subn(r"^(statement .* )(\d+)\)$",
                                 lambda match: match[1] + str(int(match[2]) + 1) + ")", text, flags=re.M)
        bad = stem.with_suffix(".mutant")
        bad.write_text(mutated)
        run = subprocess.run([checker, bad], capture_output=True, text=True)
        stem.with_suffix(".checks").write_text(run.stdout + run.stderr)
        if edits != valid or run.stdout.count(". REJECTED") != valid or run.stdout.count("indexed conclusion") != valid:
            raise RuntimeError(f"BUG or invalid mutant in {stem}")
        totals["rejected"] += valid
    print("seed", seed, dict(totals))
    return int(totals["mismatches"] != 0)


if __name__ == "__main__":
    raise SystemExit(main())
