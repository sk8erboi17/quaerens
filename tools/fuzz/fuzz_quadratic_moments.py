"""Prove casuali sugli obblighi quadratici e sulle leggi a due celle.

Uso: python3 -I fuzz_quadratic_moments.py <motore> <checker> <seme> <numero> <cartella>

Le identità discendono dall'annullamento di un quadrato o dal prodotto
notevole, indipendentemente dal metodo impiegato per provarle. Per le
false implicazioni si conosce un esempio su tre esiti e si ricontrolla
con frazioni la distribuzione effettivamente restituita.
"""
import random
import re
import subprocess
import sys
from fractions import Fraction
from pathlib import Path


def generate(rng, mode):
    """Il secondo e terzo tipo esercitano rispettivamente eliminazione e miscele."""
    a, b, c, d = (rng.randint(1, 21) for _ in range(4))
    x, y, z = rng.sample("XYZUVW", 3)
    sign = rng.choice("+-")
    if mode == 0:
        u = f"({a}{x}{sign}{b}{y})"
        # Il segno cambia soltanto la premessa. Una variabile il cui
        # quadrato è nullo in media ha prodotto nullo con ogni Z.
        premise = rng.choice(("", "-")) + f"{c}{u}^2"
        goal = f"{d}{u}{z}"
        s = fr"\forall {x},{y},{z}\in L^2\ (\mathbb{{E}}[{premise}]=0\implies\mathbb{{E}}[{goal}]=0)"
    elif mode == 1:
        u = f"({a}{y}{sign}{b}{z})"
        lhs = f"({c}{x}+{d}{u})^2"
        rhs = f"{c*c}{x}^2+{d*d}{u}^2"
        s = (fr"\forall {x},{y},{z}\in L^2\ (\mathbb{{E}}[{x}{u}]=0"
             fr"\implies\mathbb{{E}}[{lhs}]=\mathbb{{E}}[{rhs}])")
    else:
        # X vale uno nella prima cella di massa b/(a+b), zero altrove.
        # Y vale zero nella prima, uno e meno uno con pari probabilità
        # nella seconda. I momenti ponderati sono uguali e strettamente positivi.
        s = (fr"\forall {x},{y}\in L^2\ ((\mathbb{{E}}[{a}{x}^2]=\mathbb{{E}}[{b}{y}^2]"
             fr"\land\mathbb{{E}}[{x}\mid\mathcal{{G}}]={x}\land\mathbb{{E}}[{y}\mid\mathcal{{G}}]=0)"
             fr"\implies\mathbb{{E}}[{c}{y}^2]=0)")
    return mode, s, a, b


def check_mixture(proof, a, b):
    """Controllo delle medie condizionate e dei due secondi momenti."""
    row = re.search(r"^mixture (-?\d+) (\d+)$", proof, re.M)
    cells = re.findall(r"^witness (constant|residual) (.*)$", proof, re.M)
    if not row or not int(row[2]) or len(cells) != 2:
        return False
    mass = Fraction(int(row[1]), int(row[2]))
    if not 0 < mass < 1:
        return False
    mx = my = 0
    for (kind, data), weight in zip(cells, (mass, 1-mass)):
        xn, xd, yn, yd = map(int, data.split())
        if xd <= 0 or yd <= 0:
            return False
        x, y = Fraction(xn, xd), Fraction(yn, yd)
        if (kind == "constant" and y != 0) or (kind == "residual" and x != 0):
            return False
        mx += weight * x*x
        my += weight * y*y
    return a*mx == b*my and my > 0


def mutate(mode, proof):
    """Una modifica di un solo dato rende il certificato inammissibile."""
    if mode == 0:
        return re.sub(r"^kernel (\d+) (-?1) ", lambda m: f"kernel {m[1]} {-int(m[2])} ", proof, flags=re.M)
    if mode == 1:
        return re.sub(r"^weights (-?\d+) ", lambda m: f"weights {-int(m[1])} ", proof, flags=re.M)
    return re.sub(r"^mixture (\d+) (\d+)$", lambda m: f"mixture {m[1]} {2*int(m[2])}", proof, flags=re.M)


def main():
    """Tre letture autonome in blocco, senza avviare un processo per esercizio."""
    engine, checker, seed, count, folder = sys.argv[1:]
    work, rng = Path(folder), random.Random(int(seed))
    work.mkdir(parents=True, exist_ok=True)
    data = [generate(rng, i % 3) for i in range(int(count))]
    source = work / "moments.tex"
    proof_file = work / "moments.ck"
    source.write_text("\\begin{enumerate}\n" + "".join(f"\\item $\\displaystyle {s}$\n" for _, s, *_ in data)
                      + "\\end{enumerate}\n")
    run = subprocess.run([engine, "--certificates", str(proof_file), str(source)], text=True, capture_output=True)
    (work / "moments.log").write_text(run.stdout + run.stderr)
    proofs = re.findall(r"certificate l2-projection\n.*?\nend\n", proof_file.read_text(), re.S)
    verdicts = re.findall(r"^ *\d+\. (PROVED|FALSE)", run.stdout, re.M)
    if run.returncode < 0 or len(proofs) != len(data) or len(verdicts) != len(data):
        raise SystemExit(f"Incomplete run for seed {seed}: {len(proofs)}/{len(data)}")
    changed, toggled = [], []
    for i, ((mode, statement, a, b), proof, verdict) in enumerate(zip(data, proofs, verdicts)):
        target = "false" if mode == 2 else "true"
        expected = r"\displaystyle " + statement
        if ((mode == 2) != (verdict == "FALSE") or f"\nresult {target}\n" not in proof
                or expected.encode().hex() not in proof):
            raise SystemExit(f"BUG {seed} item {i+1}: {verdict} for {statement}")
        if mode == 2 and not check_mixture(proof, a, b):
            raise SystemExit(f"BUG {seed} item {i+1}: invalid mixture for {statement}")
        changed.append(mutate(mode, proof))
        if changed[-1] == proof:
            raise SystemExit(f"Mutation missed seed {seed} item {i+1}")
        toggled.append(proof.replace("result " + target, "result " + ("false" if mode != 2 else "true")))
    for name, records in (("original", proofs), ("changed", changed), ("toggled", toggled)):
        path = work / f"{name}.ck"
        path.write_text("".join(records))
        out = subprocess.run([checker, str(path)], text=True, capture_output=True)
        (work / f"{name}.log").write_text(out.stdout + out.stderr)
        verdicts = re.findall(r"^ *(\d+)\. (\w+)", out.stdout, re.M)
        if out.returncode < 0 or len(verdicts) != len(data):
            raise SystemExit(f"Incomplete checker run for {path}")
        for i, (number, result) in enumerate(verdicts):
            if int(number) != i+1 or (result == "ACCEPTED") != (name == "original"):
                raise SystemExit(f"BUG {path} item {i+1}: {result}")
    false = len(data) // 3
    print(f"seed {seed}: {len(data)-false} proved, {false} mixtures, {len(data)*2} alterations refused")


if __name__ == "__main__":
    main()
