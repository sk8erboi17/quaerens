r"""Confronta le stime globali sulle griglie annidate con valori analitici.

Uso: python3 -I tools/fuzz/fuzz_flow_refine.py ENGINE COUNT SEED OUT

Nessun passo di Runge–Kutta nell'oracolo. Le famiglie comprendono
equazioni separabili, masse variabili, sistemi diagonalizzabili e
catene di derivate. Gli errori effettivi usano 80 cifre decimali.
Una differenza fra errore effettivo e stima è una segnalazione da
analizzare. Solo una risposta certificata costituisce un errore logico.
"""
import argparse
from collections import Counter
from decimal import Decimal as D, getcontext
from pathlib import Path
import random
import re
import subprocess

getcontext().prec = 80


def generated(rng, index):
    """Genera valori esatti e ipotesi prima di leggere qualsiasi risultato."""
    family = ("growth", "mass", "separable", "logistic", "coupled", "scales",
              "derivatives", "forced", "offset", "equal", "cusp", "invalid")[index % 12]
    direction = rng.choice((1, -1))
    u = D(rng.randint(12, 24))/20
    t0 = D(rng.randint(-2000, 2000))/100
    t1 = t0+direction*u
    token = r"\le" if direction > 0 else r"\ge"
    rate = D(rng.choice((1, -1)))
    a = rng.randint(-24, 24)
    b = rng.randint(8, 24)
    factor = D(10)**a
    exponent = rate*(t1-t0)
    exact = exponent.exp()
    eps = 6
    law = rf"\dot{{x}}={rate}x\,\mathrm{{Hz}}"
    var, initial = r"x\colon 1", "x=1"
    values = {"x": (exact, "", "required")}
    option = ""
    if family == "mass":
        m = rf"({rng.randint(1,7)}+x^2+(t\,\mathrm{{Hz}})^2)"
        law = rf"{m}\dot{{x}}={rate}{m}x\,\mathrm{{Hz}}"
    elif family == "separable":
        # L'inverso della soluzione è affine nel tempo.
        k = D(rng.randint(3, 12))/10
        law = rf"\dot{{x}}={-direction*k:f}x^2\,\mathrm{{Hz}}"
        values = {"x": (1/(1+k*u), "", "optional")}
    elif family == "logistic":
        x = D(rng.randint(10, 90))/100
        initial = f"x={x:f}"
        law = rf"\dot{{x}}={rate}x(1-x)\,\mathrm{{Hz}}"
        values = {"x": (x*exact/(1-x+x*exact), "", "optional")}
    elif family == "coupled":
        # x+y e x-y si separano con autovalori opposti.
        var = r"x,y\colon 1"
        p, q = D(rng.randint(2, 8)), D(rng.randint(1, 5))
        initial = f"x={p+q},y={p-q}"
        law = rf"\dot{{x}}={rate}y\,\mathrm{{Hz}},\dot{{y}}={rate}x\,\mathrm{{Hz}}"
        values = {"x": (p*exact+q/exact, "", "optional"), "y": (p*exact-q/exact, "", "optional")}
    elif family == "scales":
        var = r"x\colon\mathrm{m},y\colon\mathrm{K}"
        x, y = D(10)**(-b), D(10)**b
        initial = rf"x={x*100:f}\,\mathrm{{cm}},y={y:f}\,\mathrm{{K}}"
        law += rf",\dot{{y}}={-rate}y\,\mathrm{{Hz}}"
        option = rf"\ \mathbf{{scales}}\ ({x*1000:f}\,\mathrm{{mm}},{y:f}\,\mathrm{{K}})"
        values = {"x": (x*exact, "m", "required"), "y": (y/exact, "K", "required")}
    elif family == "derivatives":
        var = r"x\colon\mathrm{m}"
        n = rng.randint(2, 3)
        law = rf"x^{{({n})}}={rate**n}x\,\mathrm{{Hz}}^{n}"
        initial, scales, values = [], [], {}
        for j in range(n):
            name = ("x", r"\dot{x}", r"\ddot{x}")[j]
            unit = ("m", "m/s", "m/s^2")[j]
            initial.append(rf"{name}={factor*rate**j:f}\,\mathrm{{{unit}}}")
            scales.append(rf"{factor:f}\,\mathrm{{{unit}}}")
            values[name] = (factor*rate**j*exact, unit.replace("^2", "^{2}"), "required")
        rng.shuffle(initial)
        initial = ",".join(initial)
        option = r"\ \mathbf{scales}\ ("+",".join(scales)+")"
    elif family == "forced":
        # Si integra un monomio, senza quadratura.
        n = rng.randint(5, 9)
        law = rf"\dot{{x}}=(t\,\mathrm{{Hz}}-({t0:f}))^{n}\,\mathrm{{Hz}}"
        initial = "x=0"
        values = {"x": ((t1-t0)**(n+1)/(n+1), "", "optional")}
    elif family == "offset":
        # Gli estremi distinti si confondono dopo la conversione in binary64.
        t0 = D(10)**rng.randint(20, 32)
        t1 = t0+direction*u
        law = rf"\dot{{x}}=(t\,\mathrm{{Hz}}-{t0:f})\,\mathrm{{Hz}}"
        initial = "x=0"
        values = {"x": (u*u/2, "", "forbidden")}
    elif family == "equal":
        law = r"\dot{x}=0"
        initial = f"x={factor:f}"
        values = {"x": (factor, "", "forbidden")}
    elif family == "cusp":
        t0, t1, token = D(0), u, r"\le"
        law = r"\dot{x}=\sqrt{t\,\mathrm{Hz}}\,\mathrm{Hz}"
        initial = "x=0"
        values = {"x": (2*u*u.sqrt()/3, "", "forbidden")}
    elif family == "invalid":
        option = rng.choice((r"\ \mathbf{until}\ x=2", r"\ \mathbf{scales}\ (t)",
                             r"\ \mathbf{scales}\ (1\,\mathrm{m})", r"\ \mathbf{scales}\ (0)",
                             r"\ \mathbf{scales}\ (x)", r"\ \mathbf{scales}\ (1,1)"))
    span = rf"{t0:f}\,\mathrm{{s}}{token} t{token} {t1*1000:f}\,\mathrm{{ms}}"
    source = (rf"\item $\displaystyle \mathbf{{system}}\ \mathbf{{variables}}\ {var};\ "
              rf"\mathbf{{laws}}\ {law};\ \mathbf{{initially}}\ {initial};\ "
              rf"\mathbf{{simulate}}\ {span}\ \mathbf{{accuracy}}\ 10^{{-{eps}}}\ \mathbf{{refine}}{option}$")
    return source, family, values


def compare(line, family, values, counts):
    if family == "invalid":
        return "" if line.startswith("UNSUPPORTED: ") else "invalid request accepted"
    if not line.startswith("NOT PROVED: uncertified ") or "finest grid" not in line or "no global bound" not in line:
        return "missing numerical estimate"
    mesh = re.search(r"(\d+) accepted base steps, \d+ rejected, maximum scaled local estimate (\S+), "
                     r"nested grids of (\d+), (\d+), (\d+) and (\d+) steps", line)
    if not mesh or int(mesh[1]) < 1 or D(mesh[2]) > D("1e-6") or any(
            int(mesh[j+3]) != int(mesh[1]) * 2**j for j in range(4)):
        return "inconsistent refinement grid"
    if family == "offset" and "time increment " not in line:
        return "missing time increment"
    for name, (value, unit, policy) in values.items():
        field = ", "+name+" = "
        if field not in line:
            return f"missing {name}"
        raw, _, shown = line.split(field, 1)[1].split(",", 1)[0].partition(" ")
        if shown != unit:
            return f"expected {name} in {unit}"
        actual = abs(D(raw)-value)
        # Vicino all'annullamento si usa la scala iniziale dei due modi.
        scale = max(abs(value), D(10)) if family == "coupled" else abs(value)
        tolerance = D("1e-5") if family == "cusp" else D("2e-7")
        if actual > scale*tolerance:
            return f"expected {name} near {value}"
        if ", "+name+" global error unavailable (" in line:
            counts["withheld"] += 1
            if policy == "required":
                return f"missing global estimate for smooth {name}"
            continue
        if policy == "forbidden":
            return f"unreliable estimate for {name}"
        report = re.search(re.escape(", "+name)+r" observed orders (\S+) and ([^,]+), "
                           r"estimated absolute global error ([^ ,]+)([^,]*),", line)
        if not report or report[4].strip() != unit:
            return f"missing global estimate or unit for {name}"
        p, q, estimate = map(D, report.groups()[:3])
        if not (4 <= p <= 6 and D("4.5") <= q <= D("5.5") and abs(p-q) <= D(".51") and estimate > 0):
            return f"invalid orders or estimate for {name}"
        # La tolleranza comprende l'arrotondamento del valore mostrato
        # a quindici cifre. Il fattore tre è un controllo sperimentale.
        rounding = abs(value)*D("5e-15")
        if estimate > 3*(actual+rounding) or actual > 3*estimate+rounding:
            return f"{name} actual error {actual} inconsistent with {estimate}"
        counts["estimated"] += 1
    return ""


def run(args):
    rng = random.Random(args.seed)
    cases = [generated(rng, i) for i in range(args.count)]
    root = args.out
    root.mkdir(exist_ok=True, parents=True)
    source, cert = root/"refine.tex", root/"refine.cert"
    source.write_text("".join(item[0]+"\n" for item in cases))
    proc = subprocess.run([args.engine, "--physics", "--certificates", cert, source],
                          capture_output=True, text=True)
    (root/"engine.log").write_text(proc.stdout+proc.stderr)
    lines = re.findall(r"^ *\d+\. (.+)$", proc.stdout, re.M)
    if proc.returncode != 1 or len(lines) != len(cases):
        raise RuntimeError("incomplete engine output or inconsistent exit status")
    counts, errors = Counter(), []
    for i, (line, (_, family, values)) in enumerate(zip(lines, cases), 1):
        issue = compare(line, family, values, counts)
        if issue:
            level = "BUG" if line.startswith(("PROVED", "SOLVED")) else "DIFFERENCE"
            errors.append(f"{level} line {i} {family} {issue} {line}")
    if cert.stat().st_size:
        errors.append("BUG unexpected simulation certificate")
    (root/"differences.log").write_text("".join(row+"\n" for row in errors))
    for row in errors[:10]:
        print(row)
    print(f"Seed {args.seed}. {len(cases)} cases, {len(errors)} differences, {cert.stat().st_size} certificate bytes.")
    print(dict(Counter(item[1] for item in cases)), dict(counts))
    return int(bool(errors))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(usage="%(prog)s ENGINE COUNT SEED OUT")
    parser.add_argument("engine")
    parser.add_argument("count", type=int)
    parser.add_argument("seed", type=int)
    parser.add_argument("out", type=Path)
    options = parser.parse_args()
    if options.count < 1:
        parser.error("COUNT must be positive")
    raise SystemExit(run(options))
