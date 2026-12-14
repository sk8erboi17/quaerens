r"""Controlli indipendenti dei sistemi dei paragrafi 33h-2 e 33h-3.

Uso: python3 -I tools/fuzz/fuzz_exact_systems.py MOTORE CHECKER SEME COPPIE CARTELLA

Per i sistemi simmetrici si parte da tuple note e si confrontano tutte le
permutazioni. Per i sistemi lineari si valuta la risposta in quattro punti
razionali, sufficienti per identità di grado al più tre. Una seconda prova
toglie una soluzione o cambia il generatore positivo nel certificato.
"""

import itertools
import math
import random
import re
import subprocess
import sys
from pathlib import Path


def symmetric_case(rng):
    """Ricava le equazioni da radici intere, senza scomporre polinomi."""
    n = rng.randint(2, 5)
    names = rng.sample("xyzuv", n)
    roots = [rng.randint(-6, 6) for _ in names]
    rows = []
    for k in range(1, n + 1):
        scale = rng.choice([-3, -2, 1, 2, 3])
        terms = ["".join(group) for group in itertools.combinations(names, k)]
        rng.shuffle(terms)
        total = sum(math.prod(group) for group in itertools.combinations(roots, k))
        rows.append(f"{scale}({'+'.join(terms)})={scale * total}")
    rng.shuffle(rows)
    source = r"\{(" + ",".join(names) + rf")\in\mathbb{{R}}^{{{n}}}\mid " + r"\land ".join(rows) + r"\}"
    tuples = sorted(set(itertools.permutations(roots)))
    formatted = ["(" + ",".join(map(str, row)) + ")" for row in tuples]
    correct = r"\{" + ",".join(formatted) + r"\}"
    altered = r"\{" + ",".join(formatted[1:]) + r"\}" if len(tuples) > 1 else r"\emptyset"
    return source, lambda answer: answer.replace(" ", "") == correct, lambda _: altered


def polynomial(text, variable, point):
    """Valuta soltanto polinomi interi espliciti di grado al più due."""
    compact = text.replace(" ", "").replace(variable, "t")
    terms = re.findall(r"[+-]?(?:\d*t(?:\^\{2\})?|\d+)", compact)
    if not terms or "".join(terms) != compact:
        raise ValueError(f"unreadable polynomial {text!r}")
    total = 0
    for term in terms:
        coefficient, symbol, exponent = term.partition("t")
        if coefficient in ("", "-", "+"):
            coefficient += "1"
        total += int(coefficient) * point ** (2 if exponent else int(bool(symbol)))
    return total


def linear_case(rng):
    """Il determinante (at+b)(ct+d)+uv è positivo per ogni t positivo."""
    a, b, c, d, u, v, p, q = (rng.randint(1, 12) for _ in range(8))
    radical = rf"\sqrt{{{rng.randint(2, 30)}}}"
    atom, other = rng.sample([radical, r"\pi"], 2)
    source = (r"\{(x,y)\in\mathbb{R}^{2}\mid "
              + f"({a}{atom}+{b})x+{u}y={p}" + r"\land "
              + f"-{v}x+({c}{atom}+{d})y={q}" + r"\}")

    def valid(answer):
        match = re.fullmatch(r"\\\{\\frac\{1\}\{(.+?)\}\(([^,]+),([^)]+)\)\\\}\|_\{([a-z])=(.+)\}", answer)
        if not match or match[5] != atom:
            return False
        # Dopo il prodotto per il denominatore restano polinomi di grado
        # al più tre. Quattro zeri distinti li rendono identicamente nulli.
        for t in (0, 1, 2, 3):
            den, x, y = (polynomial(match[i], match[4], t) for i in (1, 2, 3))
            if den != (a*t+b)*(c*t+d) + u*v:
                return False
            if (a*t+b)*x + u*y != p*den or -v*x + (c*t+d)*y != q*den:
                return False
        return True

    # La differenza fra due matrici a parametri diversi è invertibile
    # e il termine noto è non nullo: la stessa tupla non può risolverle.
    return source, valid, lambda answer: answer.replace(atom, other)


def main(engine, checker, seed, pairs, directory):
    rng = random.Random(int(seed))
    folder = Path(directory)
    folder.mkdir(parents=True, exist_ok=True)
    cases = [make(rng) for _ in range(int(pairs)) for make in (symmetric_case, linear_case)]
    if not cases:
        raise ValueError("the number of pairs must be positive")
    source, cert = folder / "systems.tex", folder / "systems.cert"
    source.write_text("\\begin{enumerate}\n" + "".join(
        "\\item $\\displaystyle " + s + "$\n" for s, _, _ in cases) + "\\end{enumerate}\n")
    run = subprocess.run([engine, "--certificates", cert, source], capture_output=True, text=True)
    (folder / "systems.log").write_text(run.stdout + run.stderr)
    answers = re.findall(r"^ *\d+\. SOLVED .*certificate checked: (.+)$", run.stdout, re.M)
    blocks = re.findall(r"^certificate (?:fixed|symmetric)-system\n.*?^end\n", cert.read_text(), re.M | re.S)
    if run.returncode or len(answers) != len(cases) or len(blocks) != len(cases):
        raise SystemExit(f"MISS expected {len(cases)} certified systems, received {len(answers)} answers and {len(blocks)} certificates")
    mutants = []
    for i, ((_, valid, alter), answer, block) in enumerate(zip(cases, answers, blocks), 1):
        if not valid(answer):
            raise SystemExit(f"BUG incorrect solution at item {i}: {answer}")
        old = f"answer {len(answer)} {answer.encode().hex()}"
        new = alter(answer)
        if old not in block or new == answer:
            raise SystemExit(f"BUG certificate mismatch or unchanged mutation at item {i}")
        mutants.append(block.replace(old, f"answer {len(new)} {new.encode().hex()}"))
    altered = folder / "altered.cert"
    altered.write_text("".join(mutants))
    for data, expected in ((cert, "ACCEPTED"), (altered, "REJECTED")):
        check = subprocess.run([checker, data], capture_output=True, text=True)
        data.with_suffix(".check.log").write_text(check.stdout + check.stderr)
        if check.returncode < 0 or re.findall(r"^ *\d+\. ([A-Z]+)", check.stdout, re.M) != [expected] * len(cases):
            raise SystemExit(f"BUG expected {len(cases)} certificates {expected} in {data}")
    print(f"seed {seed}, {len(cases)} solutions matched, {len(mutants)} altered certificates rejected")


if __name__ == "__main__":
    main(*sys.argv[1:])
