"""Uso: python3 -I tools/fuzz/fuzz_shifted_integrals.py motore checker seme numero cartella.

Su punti interi ammessi l'oracolo riduce l'integrale improprio per
parti e sviluppa il polinomio della Beta. Le risposte bersaglio si
calcolano separatamente con i fattoriali. Due mutazioni per prova
cambiano la soglia e il coefficiente del nucleo dichiarato.
"""
import math
import random
import re
import subprocess
import sys
from fractions import Fraction
from pathlib import Path


def check_integers(kind, p, q, scale):
    """Specializzazioni indipendenti delle due identità simboliche."""
    if kind == "gamma":
        actual = Fraction(1, scale)
        for k in range(1, p):
            actual *= Fraction(k, scale)
        target = Fraction(math.factorial(p - 1), scale**p)
    else:
        actual = sum(Fraction((-1)**j * math.comb(q-1, j), p+j) for j in range(q))
        target = Fraction(math.factorial(p-1)*math.factorial(q-1), math.factorial(p+q-1))
    if actual != target:
        raise ValueError((kind, p, q, scale, actual, target))


def generate(rng, index):
    """Varia fattori, somme, quozienti e ordine delle ipotesi."""
    k, j = rng.randint(2, 9), rng.randint(1, 6)
    b = rng.choice("bruvt")
    h = rng.choice([b, f"{k}{b}", f"{b}+{j}", f"{k}{b}+{j}",
                    f"{b}/{k}", f"({b}+{j})/{k}", f"{k}/{b}"])
    guards = [f"{b}>0", f"a>{h}"]
    kind = "gamma" if index % 2 else "beta"
    p = f"(a-({h}))"
    scale = rng.randint(1, 5)
    gamma = rf"\Gamma({p})"
    if kind == "gamma":
        rate = f"{scale}" if scale > 1 else ""
        left = rf"\int_0^{{+\infty}}x^{{{p}-1}}e^{{-{rate}x}}\,dx"
        right = gamma + (f"/{scale}^{{{p}}}" if rate else "")
    else:
        guards.append("s>0")
        left = rf"\int_0^1 x^{{{p}-1}}(1-x)^{{s-1}}\,dx"
        right = rf"\frac{{{gamma}\Gamma(s)}}{{\Gamma({p}+s)}}"
    for _ in range(3):
        check_integers(kind, rng.randint(1, 18), rng.randint(1, 11), scale)
    rng.shuffle(guards)
    names = f"a,{b}" + (",s" if kind == "beta" else "")
    hypotheses = r"\land ".join(guards)
    source = rf"\forall {names}\in\mathbb{{R}}\ (({hypotheses})\implies{left}={right})"
    return kind, source


def main():
    """Controlla formula, controllo errato e modifiche del certificato."""
    engine, checker, seed, count, folder = sys.argv[1:]
    work, rng = Path(folder), random.Random(int(seed))
    work.mkdir(parents=True, exist_ok=True)
    data = [generate(rng, i) for i in range(int(count))]
    source = work / "integrals.tex"
    proof = work / "integrals.ck"
    statements = [s for _, s in data]
    statements += [s[:-1] + "+1)" for _, s in data]
    source.write_text("\\begin{enumerate}\n" +
                      "".join("\\item $\\displaystyle " + s + "$\n" for s in statements) +
                      "\\end{enumerate}\n")
    result = subprocess.run([engine, "--certificates", str(proof), str(source)],
                            text=True, capture_output=True)
    (work / "integrals.log").write_text(result.stdout + result.stderr)
    proofs = re.findall(r"certificate (?:gamma|beta)-integral\n.*?\nend\n", proof.read_text(), re.S)
    verdicts = re.findall(r"^ *\d+\. (PROVED|FALSE|SOLVED|NOT PROVED|UNSUPPORTED)", result.stdout, re.M)
    if result.returncode < 0 or len(verdicts) != 2 * len(data):
        raise SystemExit(f"Incomplete run for seed {seed}")
    for i, (kind, statement) in enumerate(data):
        if verdicts[i] != "PROVED" or verdicts[i+len(data)] != "NOT PROVED":
            raise SystemExit(f"Unexpected verdict pair at {i+1}: {statement}")
        blob = proofs[i]
        if f"certificate {kind}-integral\n" not in blob or "\nlower a " not in blob:
            raise SystemExit(f"BUG {seed} item {i+1}: wrong family or missing parameter")
        bound = re.sub(r"\nlower a (.+)\n", r"\nlower a (* 2 \1)\n", blob)
        coefficient = blob.replace("\nterm 1 ", "\nterm 2 ")
        for label, content in (("original", blob), ("bound", bound), ("term", coefficient)):
            path = work / f"{i}-{label}.ck"
            path.write_text(content)
            out = subprocess.run([checker, str(path)], text=True, capture_output=True)
            accepted = "Summary: 1 certificates accepted, 0 not." in out.stdout
            if out.returncode < 0 or "Summary:" not in out.stdout or accepted != (label == "original"):
                raise SystemExit(f"BUG {path}: {out.stdout} {out.stderr}")
    print(f"seed {seed}: {len(data)} proofs, {len(data)} wrong values unproved, "
          f"{3*len(data)} integer checks, {2*len(data)} alterations refused")


if __name__ == "__main__":
    main()
