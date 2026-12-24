r"""Prove avversarie della lettura delle potenze, regola 4.4.

Uso: python3 -I fuzz_power_reading.py MOTORE SEME NUMERO CARTELLA [--points | --log-bases]

L'oracolo genera un'identità polinomiale esatta per cancellazione
di coefficienti oppure per distributività. Le varianti con esponente
scritto intero restano nel dominio, anche su basi negative. Nelle altre
la notazione lascia due letture in ogni punto con base negativa, anche
quando l'esponente compare in un'aspettativa o nell'indice di una radice.
"""

import argparse
from pathlib import Path
import random
import re
import subprocess


def generate(rng, index):
    """Genera insieme testo e risposta, senza consultare il motore."""
    x = rng.choice("abcghjkpqrstwxyz")
    a, b = rng.randint(1, 21), rng.randint(1, 11)
    c = a + b
    n = rng.randint(1, 9)
    prefix = rf"\forall {x}\in\mathbb{{R}}\ "
    identity = rng.choice((
        rf"{a}{x}+{b}{x}-{c}{x}",
        rf"{a}({x}+{b})-{a}{x}-{a*b}",
        rf"({x}+{a})^{{2}}-{x}^{{2}}-{2*a}{x}-{a*a}",
        rf"{a}\sin^{{2}}{x}+{a}\cos^{{2}}{x}-{a}",
    ))
    if index % 12 == 0:
        return prefix + rf"({x}^{{{n}}}={x}^{{{n}}})", "PROVED"
    if index % 12 == 1:
        return prefix + rf"({x}^{{{n}}}={x}^{{{n}}}+1)", "FALSE"
    if index % 12 == 2:
        return prefix + rf"\forall X\in L^{{2}}\ (\mathbb{{E}}[X^{{\mathbb{{E}}[2+{identity}]}}]\ge0)", "UNSUPPORTED"
    if index % 12 == 3:
        return prefix + rf"(\sqrt[{n}+{identity}]{{{x}}}=\sqrt[{n}]{{{x}}})", "UNSUPPORTED"
    base = rng.choice((x, rf"(-{a})", rf"(\sin {x})"))
    return prefix + rf"({base}^{{{n}+{identity}}}={base}^{{{n}}})", "UNSUPPORTED"


def generate_point(rng, index):
    """Un esponente reale resta tale anche quando la coordinata è intera."""
    x, y = rng.sample("abcdhjkmnpqrstuvwxyz", 2)
    n = rng.randint(1, 5)
    base = rng.randint(1, 7)
    shift = rng.randint(1, 5)
    if index % 4 == 0:
        base = 0
    elif index % 4 == 1:
        base = -base
    value = base ** n + int(index % 4 == 3)
    text = rf"f({x},{y})=({x}-{shift})^{{{y}}}\implies f({base+shift},{n})={value}"
    return text, "NOT PROVED" if base <= 0 else "PROVED" if index % 4 == 2 else "FALSE"


def generate_log_base(rng, index):
    """ln(c+u) si annulla per c=1 e u=0, è positivo per c>1 e u>=0.
    In questo secondo caso l'esponente nullo dà uno, e x=0 smentisce il confronto.
    """
    x = rng.choice("abcghjkpqrstwxyz")
    k, m = rng.randint(1, 15), rng.randint(1, 17)
    c = 1 if index % 2 == 0 else rng.randint(2, 35)
    u = rf"{k}{x}^{{{2*rng.randint(1, 4)}}}"
    argument = rng.choice((rf"{c}+{u}", rf"{u}+{c}"))
    power = rf"(\ln({argument}))^{{{m}{x}-{m}{x}}}"
    formula = rf"\forall {x} \in \mathbb{{R}}\ ({power}={rng.randint(2, 8)})"
    return formula, "UNSUPPORTED" if c == 1 else "FALSE"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("engine", type=Path)
    parser.add_argument("seed", type=int)
    parser.add_argument("count", type=int)
    parser.add_argument("folder", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--points", action="store_true")
    mode.add_argument("--log-bases", action="store_true")
    args = parser.parse_args()
    args.folder.mkdir(parents=True, exist_ok=True)
    rng = random.Random(args.seed)
    factory = generate_point if args.points else generate_log_base if args.log_bases else generate
    probes = [factory(rng, i) for i in range(args.count)]
    source = args.folder / "power-domain.tex"
    source.write_text("".join(r"\item $\displaystyle " + text + "$\n" for text, _ in probes))
    proc = subprocess.run([args.engine.resolve(), source], text=True, capture_output=True)
    (args.folder / "power-domain.log").write_text(proc.stdout + proc.stderr)
    results = re.findall(r"^\s*\d+\. (PROVED|FALSE|SOLVED|UNSUPPORTED|NOT PROVED)", proc.stdout, re.M)
    if len(results) != len(probes) or "WARNING:" in proc.stdout + proc.stderr:
        raise SystemExit("incomplete or inconsistent run")
    failures = 0
    for (text, expected), actual in zip(probes, results):
        if actual != expected:
            failures += 1
            if failures <= 12:
                print("BUG" if actual in ("PROVED", "FALSE", "SOLVED") else "SUSPECT",
                      text, "expected", expected, "found", actual)
    print("seed", args.seed, "cases", len(probes), "mismatches", failures)
    return int(failures != 0)


if __name__ == "__main__":
    raise SystemExit(main())
