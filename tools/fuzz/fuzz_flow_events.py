r"""Confronta le guardie RK con il primo contatto delle soluzioni note.

Uso: python3 -I tools/fuzz/fuzz_flow_events.py ENGINE COUNT SEED OUT

Le radici delle famiglie di prodotti sono scelte prima di comporre
l'espressione. Per i moti esponenziali si usa il logaritmo a 60 cifre,
per le oscillazioni si usa la fase nota del primo contatto. Non si
integra nulla. Le stime non possono produrre certificati.
"""
import argparse
from collections import Counter
from decimal import Decimal as D, getcontext
from pathlib import Path
import random
import re
import subprocess

getcontext().prec = 60


def stamp(t):
    return rf"{t*1000:f}\,\mathrm{{ms}}"


def roots(rng, observable, values, powers):
    """Nodi ravvicinati, gradi e ordine dei fattori indipendenti."""
    order = list(values)
    rng.shuffle(order)
    terms = [f"({observable}-{r:f})" + ("^2" if powers and rng.randrange(2) else "") for r in order]
    return r"\cdot ".join(terms)+"=0"


def generate(rng, index):
    tag = index % 20
    x, y = rng.sample("abcdfghijkmnoprsvwxyz", 2)
    sign = rng.choice((-1, 1))
    start = D(rng.randint(-3, 3))
    end = start+sign
    symbol = r"\le" if sign == 1 else r"\ge"
    span = f"{stamp(start)}{symbol} t{symbol} "+stamp(end)
    variables = x+r"\colon 1"
    initial = x+"=0"
    laws = rf"\dot{{{x}}}={sign}\,\mathrm{{Hz}}"
    delta = [D(q)/1000 for q in rng.sample(range(1, 46), 2+tag%5)]
    first = min(delta)
    target = first
    other = None
    if tag <= 4:
        family = "ordered factors"
        guard = roots(rng, x, delta, tag % 2)
    elif tag <= 7:
        family = "close pair"
        gap = D(10)**(-rng.randint(6, 12))
        guard = roots(rng, x, (first, first+gap, D(".046")), tag == 6)
    elif tag <= 10:
        family = "variable mass"
        variables = f"{x},{y}"+r"\colon 1"
        initial += f",{y}=1"
        m = rf"({rng.randint(2, 8)}+{x}^2+(t\,\mathrm{{Hz}})^2)"
        laws = (rf"{m}\dot{{{x}}}+\dot{{{y}}}=({m}+2)({sign})\,\mathrm{{Hz}},"
                rf"\dot{{{y}}}={2*sign}\,\mathrm{{Hz}}")
        guard = roots(rng, y, [1+2*u for u in delta], True)
        other = (y, 1+2*first)
    elif tag <= 12:
        family = "exponential state"
        initial = x+"=1"
        laws = rf"\dot{{{x}}}={sign}{x}\,\mathrm{{Hz}}"
        guard = roots(rng, x, [1+u for u in delta], True)
        first = (1+first).ln()
        target = 1+min(delta)
    elif tag <= 14:
        family = "tangent"
        guard = rf"({x}^2-{first*first*2:f})^{{{rng.choice((2,4,6))}}}=0"
        first *= D(2).sqrt()
        target = first
    elif tag == 15:
        family = "sum of terms"
        a = rng.randint(25, 300)
        guard = f"{a*a}{x}^2-{2*a}{x}+1=0"
        first = target = D(1)/a
    elif tag == 16:
        family = "no contact"
        guard = rf"({x}-{first:f})^2+10^{{-{rng.randint(8,28)}}}=0"
        first, target = None, D(1)
    elif tag == 17:
        family = "fast oscillation"
        n = rng.randint(80, 600)
        guard = rf"\cos({n}\pi {x})=0"
        first = target = D(1)/(2*n)
    elif tag == 18:
        family = "coupled rates"
        variables = f"{x},{y}"+r"\colon 1"
        initial += f",{y}=0"
        laws = (rf"\dot{{{x}}}={2*sign} {y}\,\mathrm{{Hz}},"
                rf"\dot{{{y}}}={sign}\,\mathrm{{Hz}}")
        guard = roots(rng, x, [q*q for q in delta], True)
        other = (y, first)
        target = first*first
    else:
        family = "high derivative"
        laws = rf"{x}^{{(3)}}={6*sign}\,\mathrm{{Hz}}^3"
        initial += rf",\dot{{{x}}}=0,\ddot{{{x}}}=0"
        guard = roots(rng, rf"(\ddot{{{x}}}\,\mathrm{{s}}^2)", [6*q for q in delta], True)
        target = first**3

    guards = [guard]
    when = end
    winner = None
    if first is not None:
        when = start+sign*first
        if tag % 3 != 1:
            guards.append("t="+stamp(start+sign*D(".047")))
            rng.shuffle(guards)
            winner = guards.index(guard)+1
    formula = (rf"\item $\displaystyle \mathbf{{system}}\ \mathbf{{variables}}\ {variables};\ "
               rf"\mathbf{{laws}}\ {laws};\ \mathbf{{initially}}\ {initial};\ "
               rf"\mathbf{{simulate}}\ {span}\ \mathbf{{accuracy}}\ 10^{{-10}}\ \mathbf{{until}}\ "
               + ", ".join(guards) + "$\n")
    expected = {"t": when, x: target}
    if other:
        expected[other[0]] = other[1]
    return formula, family, expected, winner, first is not None


def check(line, ref, winner, event):
    """Rilegge valori, identità dell'evento, istante e stato della prova."""
    flag = "(event detected)" if event else "(no event detected)"
    if not line.startswith("NOT PROVED: uncertified ") or flag not in line or "no global bound" not in line:
        return "unexpected status"
    index = re.search(r"event index = (\d+)", line)
    if winner != (int(index[1]) if index else None):
        return "incorrect event order"
    for name, value in ref.items():
        field = "at t = " if name == "t" else ", "+name+" = "
        if field not in line:
            return f"missing {name}"
        actual = D(line.split(field, 1)[1].split(",")[0].split()[0])
        if abs(actual-value) > D("2e-8")*max(abs(value), D(".0001")):
            return f"expected {name} near {value}"
    return ""


def run(args):
    rng = random.Random(args.seed)
    cases = [generate(rng, i) for i in range(args.count)]
    root = args.out
    root.mkdir(exist_ok=True, parents=True)
    source, cert = root/"events.tex", root/"events.cert"
    source.write_text("".join(item[0] for item in cases))
    proc = subprocess.run([args.engine, "--physics", "--certificates", cert, source],
                          capture_output=True, text=True)
    (root/"engine.log").write_text(proc.stdout+proc.stderr)
    lines = re.findall(r"^ *\d+\. (.+)$", proc.stdout, re.M)
    if proc.returncode != 1 or len(lines) != len(cases):
        raise RuntimeError("incomplete engine output or inconsistent exit status")
    errors = []
    for i, (line, (_, family, ref, winner, event)) in enumerate(zip(lines, cases), 1):
        issue = check(line, ref, winner, event)
        if issue:
            level = "BUG" if line.startswith(("PROVED", "SOLVED")) else "DIFFERENCE"
            errors.append(f"{level} line {i} {family} {issue} {line}")
    if cert.stat().st_size:
        errors.append("BUG unexpected simulation certificate")
    (root/"differences.log").write_text("".join(row+"\n" for row in errors))
    for row in errors[:10]:
        print(row)
    print(f"Seed {args.seed}. {len(cases)} cases, {len(errors)} differences, {cert.stat().st_size} certificate bytes.")
    print(dict(Counter(item[1] for item in cases)))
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
