r"""Controlli indipendenti sulle simulazioni adattive di Quaerens Physics.

Uso: python3 -I tools/fuzz/fuzz_flow_rk.py PROGRAM COUNT SEED FOLDER

Ogni traiettoria ha una soluzione elementare o una condizione esplicita
di rifiuto. Si confrontano i valori stampati, le decisioni sulle guardie
e la mancanza di ogni certificato. Gli scarti misurano il comportamento
sul campione, non sono una garanzia sull'errore globale.
"""

import argparse
import collections
import math
import random
import re
import subprocess
from pathlib import Path


def generate(rng, index):
    """Genera domanda e oracolo senza usare il programma o il suo metodo."""
    t0 = rng.randint(-4, 4)
    t1 = t0 + 1
    x, y = rng.randint(-5, 5), rng.randint(-5, 5)
    a, b = rng.randint(1, 4), rng.randint(1, 5)
    kind = index % 8
    variables = r"x\colon 1"
    initial = f"x={x}"
    until = ""
    if kind == 0:
        # Crescita o decadimento affine a tasso costante.
        rate = rng.choice((-1, 1)) * a
        laws = rf"\dot{{x}}=({rate}x+{b})\,\mathrm{{Hz}}"
        expected = {"x": (x+b/rate)*math.exp(rate)-b/rate}
    elif kind == 1:
        # Moltiplicando per 1+x si ottiene la derivata di x+x^2/2.
        start = abs(x)
        initial = f"x={start}"
        laws = rf"(1+x)\dot{{x}}=({b}+{a}(t\,\mathrm{{Hz}}-({t0})))\,\mathrm{{Hz}}"
        expected = {"x": math.sqrt((start+1)**2+2*b+a)-1}
    elif kind == 2:
        # Frequenza e dati arbitrari. Si ruota il vettore iniziale.
        variables, initial = r"x,y\colon 1", f"y={y},x={x}"
        laws = rf"\dot{{x}}={a}y\,\mathrm{{Hz}},\dot{{y}}=-{a}x\,\mathrm{{Hz}}"
        expected = {"x": x*math.cos(a)+y*math.sin(a), "y": y*math.cos(a)-x*math.sin(a)}
    elif kind == 3:
        # Massa dipendente dal tempo, soluzione per separazione.
        c = 5+b
        laws = rf"({c}+t\,\mathrm{{Hz}})\dot{{x}}={a}x\,\mathrm{{Hz}}"
        expected = {"x": x*((c+t1)/(c+t0))**a}
    elif kind == 4:
        # Due equazioni accoppiate sulle derivate, risolte per somma e differenza.
        variables, initial = r"x,y\colon 1", f"x={x},y={y}"
        laws = rf"\dot{{x}}+\dot{{y}}={a}t\,\mathrm{{Hz}}^2,\dot{{x}}-\dot{{y}}={b}\,\mathrm{{Hz}}"
        area = a*(t0+0.5)
        expected = {"x": x+(area+b)/2, "y": y+(area-b)/2}
    elif kind == 5:
        # Intersezione di due rette che si muovono in versi opposti.
        rate = a+b
        laws = rf"\dot{{x}}={a}\,\mathrm{{Hz}}"
        until = rf"\ \mathbf{{until}}\ x={x+1}-{b}(t\,\mathrm{{Hz}}-({t0}))"
        expected = {"x": x+a/rate, "t": t0+1/rate}
    elif kind == 6:
        # Soglia irraggiungibile nel periodo richiesto.
        laws = rf"\dot{{x}}=-{b}\,\mathrm{{Hz}}"
        until = rf"\ \mathbf{{until}}\ x={x+a}"
        expected = {"x": x-b}
    else:
        # Mancanza di unicità, singolarità o dipendenza non lineare dalle derivate.
        laws = rng.choice((rf"0\dot{{x}}={a}\,\mathrm{{Hz}}", rf"\dot{{x}}^2={a}\,\mathrm{{Hz}}^2",
                           rf"\dot{{x}}=\frac{{{b}\,\mathrm{{Hz}}}}{{x-({x})}}",
                           rf"\dot{{x}}=\dot{{x}}+{b}\,\mathrm{{Hz}}"))
        expected = None
    formula = (rf"\mathbf{{system}}\ \mathbf{{variables}}\ {variables};\ \mathbf{{laws}}\ {laws};\ "
               rf"\mathbf{{initially}}\ {initial};\ \mathbf{{simulate}}\ {t0}\,\mathrm{{s}}\le t\le "
               rf"{t1}\,\mathrm{{s}}\ \mathbf{{accuracy}}\ 10^{{-9}}{until}")
    if expected is not None:
        expected.setdefault("t", t1)
    return formula, expected, kind


def examine(line, expected, kind):
    """Un rifiuto e una stima sono entrambi esiti senza prova."""
    if not line.startswith("NOT PROVED: "):
        return "unexpected verdict"
    if expected is None:
        if "estimate at t" in line or ("sampled law" not in line and "singular" not in line):
            return "invalid field was simulated or refused for an unexpected reason"
        return None
    if "uncertified" not in line or "no global bound" not in line:
        return "missing estimate or status"
    if kind == 5 and "(event detected)" not in line:
        return "missed event"
    if kind == 6 and "(no event detected)" not in line:
        return "unexpected event"
    for variable, reference in expected.items():
        field = re.search(rf"\b{variable} = ([0-9.e+-]+)", line)
        if not field or not math.isclose(float(field[1]), reference, rel_tol=2e-7, abs_tol=2e-7):
            return f"observed deviation in {variable}, expected {reference}"
    return None


def main():
    """Ripete le voci in un documento, conservando dati e discrepanze."""
    parser = argparse.ArgumentParser()
    parser.add_argument("program", type=Path)
    parser.add_argument("count", type=int)
    parser.add_argument("seed", type=int)
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    if args.count < 1:
        parser.error("count must be positive")
    args.folder.mkdir(parents=True, exist_ok=True)
    data = args.folder / "flow.tex"
    certificates = args.folder / "flow.cert"
    rng = random.Random(args.seed)
    cases = [generate(rng, i) for i in range(args.count)]
    data.write_text("\\begin{enumerate}\n" + "".join(
        "\\item $\\displaystyle " + formula + "$\n" for formula, _, _ in cases) + "\\end{enumerate}\n")
    result = subprocess.run([args.program.resolve(), "--physics", "--certificates", certificates, data],
                            capture_output=True, text=True, check=False)
    (args.folder / "verdicts.txt").write_text(result.stdout)
    lines = result.stdout.splitlines()
    if result.returncode != 1 or len(lines) != len(cases) or certificates.stat().st_size:
        raise SystemExit(f"BUG: exit {result.returncode}, {len(lines)} lines, check certificates and {result.stderr[:512]}")
    reasons = collections.Counter()
    with (args.folder / "findings.txt").open("w") as bad:
        for i, ((formula, expected, kind), line) in enumerate(zip(cases, lines), 1):
            reason = examine(re.sub(r"^\s*\d+\. ", "", line), expected, kind)
            if reason:
                reasons[reason.split(",")[0]] += 1
                print(f"{i}. {reason}\n{formula}\n{line}", file=bad)
    print(f"seed {args.seed}: {args.count} cases, {sum(reasons.values())} discrepancies, "
          f"{certificates.stat().st_size} certificate bytes")
    if reasons:
        raise SystemExit(dict(reasons))


if __name__ == "__main__":
    main()
