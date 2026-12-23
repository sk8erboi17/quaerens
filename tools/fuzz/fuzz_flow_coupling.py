r"""Controlla sei domande sulla stessa famiglia di sistemi non lineari.

Uso: python3 -I tools/fuzz/fuzz_flow_coupling.py PROGRAM CHECKER COUNT SEED FOLDER

In coordinate SI si ha (x/y)' = 0 e (1/y)' = -k t. La soluzione è positiva
finché esiste e l'intervallo scelto precede il polo per tutti i dati.
I due valori finali crescono rispetto a y iniziale. Basta dunque calcolare
gli estremi esatti per controllare l'inclusione su tutta la scatola.
"""
import random
import re
import subprocess
import sys
from collections import Counter
from fractions import Fraction
from pathlib import Path


def generate(rng):
    """Cambia nomi, dimensioni, ordine, orologio, massa, accoppiamento e dati."""
    x, y = rng.sample("abcdhkmnopruvxyz", 2)
    a, b, k, s, m = [rng.randint(1, j) for j in (40, 5, 3, 4, 9)]
    unit = rng.choice(("K", "mol", "V", "A", "W", "Pa", "m", "N", "J"))
    xn = rf"\mathrm{{{unit}}}"
    u, v = rf"{x}\colon {xn}", rf"{y}\colon 1"
    order = rng.randrange(2)
    names = (u + ',' + v, v + ',' + u)[order]
    left = rf"\displaystyle \mathbf{{system}}\ \mathbf{{variables}}\ {names};\ \mathbf{{laws}}\ "
    dx, dy = rf"\dot{{{x}}}", rf"\dot{{{y}}}"
    q = rf"{k} t\,\mathrm{{Hz}}^2"
    field = rf"{q} {x} {y}"
    mass = rf"({m}+t\,\mathrm{{Hz}}+{y}^2)"
    rhs = rf"{q} {y}^2"
    # La prima riga deriva dalla combinazione M F_1 + x F_2 con M positivo.
    mixed = rf"{mass}{dx}+{x}{dy}=({mass}+{y}){field},{dy}={rhs}"
    full = rf"{dx}={field},{dy}={rhs}"
    branched = rf"{dx}={field},{dy}^2=({rhs})^2"
    init = rf";\ \mathbf{{initially}}\ {x}={a}\,{xn},{y}={b};\ "
    box = rf";\ \mathbf{{initially}}\ {x}={a}\,{xn};\ \mathbf{{box}}\ {y}\in [{b},{b+1}];\ "
    start = rf"{s}\,\mathrm{{s}}"
    span = rf"{start}\le t\le \frac{{{1000*s+1}}}{{1000}}\,\mathrm{{s}}"
    rx, ry = k*s*a*b, k*s*b*b
    branch = rf"\mathbf{{branch}}\ t={start};\ \mathbf{{rates}}\ {dx}={rx}\,\mathrm{{{unit}/s}},{dy}="
    queries = {
        "point": mixed + init + rf"\mathbf{{simulate}}\ {span}\ \mathbf{{accuracy}}\ 10^{{-9}}",
        "local": mixed + init + rf"\mathbf{{tangent}}\ t={start}",
        "jet": branched + init + branch + rf"{ry}\,\mathrm{{Hz}}",
        "bad": branched + init + branch + rf"{ry+1}\,\mathrm{{Hz}}",
        "interval": full + box + rf"\mathbf{{enclose}}\ {span}\ \mathbf{{steps}}\ 2",
        "loop": full + init + rf"\mathbf{{invariant}}\ {x}>0,{y}>0"
    }

    def endpoint(c):
        """Valore alla fine del millisecondo che inizia al tempo s."""
        f = 1 - k*c*Fraction(2000*s + 1, 2000000)
        return {x: a/f, y: c/f}

    lo, hi = endpoint(b), endpoint(b + 1)
    rates = (rx, ry) if not order else (ry, rx)
    return [(left + formula, tag, lo, hi, rates) for tag, formula in queries.items()]


def check(line, tag, lo, hi, rates):
    """Distingue una stima da un'approssimazione inclusa e da una prova."""
    if tag == "point":
        est = {z: Fraction(t) for z, t in re.findall(r", (\w) = ([-+.eE0-9]+)(?=[ ,])", line)}
        if set(est) != set(lo) or "certificate checked" in line:
            return False, 0
        err = max(abs(est[z] - lo[z]) for z in lo)
        return err < Fraction(1, 10**7) and line.startswith('NOT PROVED: uncertified'), err
    if "certificate checked" not in line:
        return False, 0
    if tag == "local":
        return line.startswith('SOLVED') and line.endswith("initial rates in SI = " + str(rates)), 0
    if tag == "jet":
        return line.startswith('SOLVED') and 'unique nearby branch' in line, 0
    if tag == "bad":
        return line.startswith('SOLVED') and line.endswith('inconsistent prescribed rates'), 0
    if tag == "interval":
        bounds = re.findall(r"(\w) \\in \[([-.0-9]+),([-.0-9]+)\]", line)
        iv = {z: (Fraction(l), Fraction(h)) for z, l, h in bounds}
        ok = line.startswith('SOLVED') and set(iv) == set(lo) and len(bounds) == len(lo)
        return ok and all(iv[z][0] <= lo[z] <= hi[z] <= iv[z][1] for z in lo), 0
    return tag == "loop" and line.startswith("PROVED"), 0


def run(program, checker, count, seed, folder):
    """Richiede cinque certificati per sistema e controlla ogni verdetto."""
    rng = random.Random(seed)
    data = [item for _ in range(count) for item in generate(rng)]
    folder.mkdir(parents=True, exist_ok=True)
    tex, cert = folder/"set.tex", folder/"set.cert"
    tex.write_text(''.join(r'\item $' + row[0] + '$\n' for row in data))
    proc = subprocess.run([program, '--physics', '--certificates', cert, tex], text=True, capture_output=True)
    (folder/'output.log').write_text(proc.stdout + proc.stderr)
    lines = re.findall(r"^\s*\d+\. (.+)$", proc.stdout, re.M)
    if len(lines) != len(data) or proc.returncode != 1:
        raise RuntimeError("Missing or incomplete physical results")
    largest, errors, stat = 0, 0, Counter()
    for j, (line, (formula, tag, lo, hi, rates)) in enumerate(zip(lines, data)):
        ok, err = check(line, tag, lo, hi, rates)
        largest = max(largest, err)
        stat[tag, line.split()[0]] += 1
        if not ok:
            if errors < 8:
                kind = 'UNDECIDED' if line.startswith(('NOT PROVED', 'UNSUPPORTED')) else 'BUG'
                print(kind, j+1, tag, line, formula)
            errors += 1
    print(f"Seed {seed}. {count} systems. {len(data)} questions, {errors} differences. {dict(stat)}")
    print(f"Largest sampled absolute error in SI {float(largest):.6g}")
    replay = subprocess.run([checker, cert], text=True, capture_output=True)
    (folder/'replay.log').write_text(replay.stdout + replay.stderr)
    accepted = len(re.findall(r"^\s*\d+\. ACCEPTED", replay.stdout, re.M))
    print(f"Verified {accepted} certificates.")
    return int(bool(errors) or replay.returncode != 0 or accepted != 5*count)


if __name__ == "__main__":
    if len(sys.argv) != 6 or int(sys.argv[3]) < 1:
        sys.exit(__doc__)
    sys.exit(run(sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), Path(sys.argv[5])))
