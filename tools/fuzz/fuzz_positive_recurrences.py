"""Verifica limiti ricorrenti positivi con un cambio di variabile indipendente.

Uso: python3 -I fuzz_positive_recurrences.py MOTORE CHECKER SEME NUMERO CARTELLA
"""

import argparse
from pathlib import Path
import random
import re
import subprocess


def cases(rng, count):
    """Genera medie pesate di x e L^2/x. In z=(x-L)/(x+L) il passo
    diventa z*(z+c)/(1+c*z), con c=2t-1 e |c|<1. Per |z|<1 vale
    (1+cz)^2-(z+c)^2=(1-z^2)(1-c^2)>0. Il massimo del fattore su
    [-|z0|,|z0|] è minore di uno: l'unico limite è L.
    """
    for j in range(count):
        name, index = rng.choice("aub"), rng.choice("jkn")
        first = rng.randrange(2)
        domain = r"\mathbb{N}" if first else r"\mathbb{N}_{0}"
        p, q = rng.randint(1, 7), rng.randint(1, 8)
        radicand = rng.choice((2, 3, 5, 6, 7, 10, 11, 13))
        initial = rng.randint(1, 15)
        state = f"{name}_{{{index}}}"
        numerator = rf"{p}{state}+\frac{{{q*radicand}}}{{{state}}}"
        function = rf"\frac{{{numerator}}}{{{p+q}}}"
        candidate = radicand if j % 3 != 1 else radicand + rng.randint(1, 7)
        target = ("-" if j % 3 == 2 else "") + rf"\sqrt{{{candidate}}}"
        source = (rf"{name}_{{{first}}}={initial}\land\forall {index}\in{domain}\ "
                  rf"({name}_{{{index}+1}}={function})\implies\lim_{{{index}\to+\infty}}{state}={target}")
        yield source, "PROVED" if j % 3 == 0 else "FALSE"


def main():
    """Confronta tutti gli esiti e verifica anche i certificati con verdetto invertito."""
    parser = argparse.ArgumentParser()
    parser.add_argument("engine", type=Path)
    parser.add_argument("checker", type=Path)
    parser.add_argument("seed", type=int)
    parser.add_argument("count", type=int)
    parser.add_argument("work", type=Path)
    args = parser.parse_args()
    work = args.work.resolve()
    repo = Path(__file__).resolve().parents[2]
    if args.count < 1 or work == repo or repo in work.parents:
        parser.error("use a positive count and a work directory outside the repository")
    work.mkdir(parents=True, exist_ok=True)
    data = list(cases(random.Random(args.seed), args.count))
    source, cert = work/"source.tex", work/"proofs.cert"
    source.write_text("\\begin{enumerate}\n" + "".join(
        "\\item $\\displaystyle " + formula + "$\n" for formula, _ in data
    ) + "\\end{enumerate}\n")
    engine = subprocess.run([args.engine.resolve(), "--certificates", cert, source], cwd=work, text=True, capture_output=True)
    (work/"engine.log").write_text(engine.stdout + engine.stderr)
    rows = re.findall(r"^\s*(\d+)\. (PROVED|SOLVED|FALSE|NOT PROVED|UNSUPPORTED)([^\n]*)", engine.stdout, re.M)
    if len(rows) != len(data):
        raise SystemExit(f"Incomplete output: {len(rows)} of {len(data)} cases")
    for j, ((query, want), (index, got, detail)) in enumerate(zip(data, rows), 1):
        if int(index) != j or got != want or "certificate checked" not in detail:
            tag = "GAP" if got in ("NOT PROVED", "UNSUPPORTED") or got == want else "BUG"
            raise SystemExit(f"{tag} {j} {query}: expected {want}, got {got}{detail}")
    checker = args.checker.resolve()
    replay = subprocess.run([checker, cert], cwd=work, text=True, capture_output=True)
    (work/"checker.log").write_text(replay.stdout + replay.stderr)
    if replay.returncode or len(re.findall(r"^\s*\d+\. ACCEPTED$", replay.stdout, re.M)) != len(data):
        raise SystemExit("Standalone replay failed")
    mutants = work/"wrong.cert"
    frames = []
    for query, answer in data:
        raw = r"\displaystyle " + query
        opposite = "false" if answer == "PROVED" else "true"
        frames.append(f"certificate positive-recurrence\nversion 1\nsource {len(raw)} {raw.encode().hex()}\n"
                      f"result {opposite}\nend\n")
    mutants.write_text("\n".join(frames))
    replay = subprocess.run([checker, mutants], cwd=work, text=True, capture_output=True)
    (work/"mutants.log").write_text(replay.stdout + replay.stderr)
    if len(re.findall(r"^\s*\d+\. REJECTED", replay.stdout, re.M)) != len(data):
        raise SystemExit("BUG: at least one reversed recurrence verdict was not rejected")
    print(f"Seed {args.seed}: {len(data)} certified recurrence results and {len(data)} rejected mutations")


if __name__ == "__main__":
    main()
