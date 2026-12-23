r"""Confronta sullo stesso sistema le diverse domande e le loro prove.

Uso: python3 -I tools/fuzz/fuzz_flow_questions.py PROGRAM CHECKER COUNT SEED FOLDER

Ogni sistema nasce da una curva polinomiale di grado due e dal suo
tasso. L'oracolo ne calcola l'immagine in aritmetica razionale.
"""
import random
import re
import subprocess
import sys
from collections import Counter
from fractions import Fraction
from pathlib import Path


def generate(rng):
    """Cambia unità, ordine, simboli e origine mantenendo l'ipotesi di monotonia."""
    unit = rng.choice(("m", "K", "A", "V", "N", "J", "Pa", "mol", "W"))
    x, y = rng.sample("abcdhkmnopruvxyz", 2)
    a, b = rng.randint(-80, 80), rng.randint(1, 25)
    k, t = rng.randint(1, 10), rng.randint(1, 8)
    ordered = rng.randrange(2)
    arms = [rf"{x}\colon \mathrm{{{unit}}}", rf"{y}\colon \mathrm{{{unit}/s}}"]
    rates = [rf"\dot{{{x}}}={y}", rf"\dot{{{y}}}={k}\,\mathrm{{{unit}/s^2}}"]
    rng.shuffle(rates)
    if ordered:
        arms.reverse()
    body = (r"\mathbf{system}\ \mathbf{variables}\ " + ",".join(arms) +
            r";\ \mathbf{laws}\ " + ",".join(rates) +
            rf";\ \mathbf{{initially}}\ {y}={b}\,\mathrm{{{unit}/s}},{x}={a}\,\mathrm{{{unit}}};\ ")
    span = rf"0\le t\le {t}\,\mathrm{{s}}"
    # x(t) = a + b t + k t²/2, y(t) = b + k t, con b e k positivi.
    target = a + b*t + Fraction(k*t*t, 2)
    rhs = rf"\frac{{{target.numerator}}}{{{target.denominator}}}\,\mathrm{{{unit}}}"
    questions = [
        rf"\mathbf{{simulate}}\ {span}\ \mathbf{{accuracy}}\ 10^{{-7}}",
        r"\mathbf{tangent}\ t=0",
        rf"\mathbf{{enclose}}\ {span}",
        rf"\mathbf{{cut}}\ {y}>0;\ \mathbf{{invariant}}\ {x}\ge {a}\,\mathrm{{{unit}}}",
        rf"\mathbf{{reachable}}\ {x}={rhs},t={t}\,\mathrm{{s}}",
        rf"\mathbf{{invariant}}\ {x}<{rhs}",
        rf"\mathbf{{prove}}\ {x}({t}\,\mathrm{{s}})={rhs}",
    ]
    return [body+q for q in questions], {x: target, y: b+k*t}, (k,b) if ordered else (b,k), unit


def run(program, checker, count, seed, folder):
    """Un'unica lettura del documento confronta stima, inclusione e risposte esatte."""
    folder.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)
    data = [generate(rng) for _ in range(count)]
    cases = [source for batch, _, _, _ in data for source in batch]
    tex, cert = folder/"flow.tex", folder/"flow.cert"
    tex.write_text("".join(r"\item $\displaystyle " + s + "$\n" for s in cases))
    proc = subprocess.run([program, "--physics", "--certificates", cert, tex], text=True, capture_output=True)
    (folder/"flow.log").write_text(proc.stdout+proc.stderr)
    lines = re.findall(r"^\s*\d+\. (.+)$", proc.stdout, re.M)
    expect = ("NOT PROVED", "SOLVED", "SOLVED", "PROVED", "PROVED", "FALSE", "PROVED")
    if len(lines) != len(cases) or proc.returncode != 1:
        raise RuntimeError("Missing or incomplete physical results")
    errors = 0
    largest = Fraction(0)
    for i, line in enumerate(lines):
        j, q = divmod(i, len(expect))
        _, values, rates, _ = data[j]
        ok = line.startswith(expect[q])
        if ok and q == 0:
            samples = re.findall(r", (\w) = ([-+.eE0-9]+) ", line)
            ok = len(samples) == 2 and "uncertified" in line and "certificate checked" not in line
            # Una stima arrotondata può differire dallo zero esatto.
            # Questa soglia è un controllo di regressione sul campione.
            ok = ok and {x for x, _ in samples} == set(values)
            if ok:
                error = max(abs(Fraction(v)-values[x]) for x, v in samples)
                largest = max(largest, error)
                ok = error <= Fraction(1, 10**7)
        if ok and q == 1:
            ok = line.endswith("initial rates in SI = " + str(rates))
        if ok and q == 2:
            boxes = re.findall(r"(\w) \\in \[([-.0-9]+),([-.0-9]+)\]", line)
            ok = {x for x, _, _ in boxes} == set(values)
            ok = ok and all(Fraction(l) <= values[x] <= Fraction(u) for x,l,u in boxes)
        if not ok:
            tag = "UNDECIDED" if line.startswith(("NOT PROVED", "UNSUPPORTED")) else "BUG"
            if errors < 8:
                print(tag, i+1, line, cases[i])
            errors += 1
    print(f"Seed {seed}. {count} systems. Units {dict(Counter(d[-1] for d in data))}. {len(lines)} questions, {errors} differences.")
    print(f"Largest sampled absolute error in SI {float(largest):.6g}")
    replay = subprocess.run([checker, cert], text=True, capture_output=True)
    (folder/"flow-replay.log").write_text(replay.stdout+replay.stderr)
    accepted = len(re.findall(r"^\s*\d+\. ACCEPTED", replay.stdout, re.M))
    print(f"Verified {accepted} certificates.")
    return int(bool(errors) or replay.returncode != 0 or accepted != count*(len(expect)-1))


if __name__ == "__main__":
    if len(sys.argv) != 6 or int(sys.argv[3]) < 1:
        raise SystemExit(__doc__)
    sys.exit(run(sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), Path(sys.argv[5])))
