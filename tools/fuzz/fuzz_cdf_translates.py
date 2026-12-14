"""Integrali di traslate di ripartizioni e alterazioni dei certificati.
Uso: python3 -I tools/fuzz/fuzz_cdf_translates.py motore checker seme numero cartella
"""
from fractions import Fraction
from pathlib import Path
import random
import re
import subprocess
import sys


def generate(rng):
    """Genera una combinazione bilanciata e una tesi, anche perturbata."""
    f, g = rng.sample("ABCDEFGHK", 2)
    a, b, x = rng.sample("abcfghjkmnpqrstuvxyz", 3)
    terms = []
    target = [Fraction(0)]*3
    for _ in range(rng.randint(1, 3)):
        law = rng.choice((f, g))
        slope = rng.choice((-5, -3, -1, 1, 2, 4))
        coeff = [rng.randint(-4, 4) for _ in range(rng.randint(1, 3))]
        coeff.append(-sum(coeff))
        for weight in coeff:
            shift = [rng.randint(-6, 6) for _ in range(3)]
            terms.append((law, slope, weight, shift))
            for j, k in enumerate(shift):
                target[j] += Fraction(weight*k, abs(slope))
    truth = bool(rng.randrange(2))
    if not truth:
        target[rng.randrange(3)] += 1
    rng.shuffle(terms)
    body = "".join(f"{w:+d}{h}({s}{x}{t:+d}{a}{u:+d}{b}{v:+d})" for h, s, w, (t, u, v) in terms)
    rhs = "+".join(f"({k}){letter}" for k, letter in zip(target, (a, b, "")))
    claim = (rf"\forall {f},{g}\in\operatorname{{CDF}}\ \forall {a},{b}\in\mathbb{{R}}\ "
             rf"(\int_{{\mathbb{{R}}}}({body})\,d{x}={rhs})")
    return claim, terms, target, truth


def integral_gap(case, a, b):
    """Integra esattamente sui tratti dove l'integranda è costante.
    La legge per ciascuna lettera ha due atomi, con posizioni e pesi
    che dipendono dalla lettera e non dalla pendenza della traslata.
    """
    _, terms, (c, d, e), _ = case
    jumps = {}
    for law, s, w, (m, n, k) in terms:
        p = Fraction(ord(law) % 7+1, 9)
        for atom, mass in ((-ord(law) % 5-6, p), (ord(law) % 11, 1-p)):
            point = (Fraction(atom-k) - m*a - n*b)/s
            jumps[point] = jumps.get(point, 0) + (w if s > 0 else -w)*mass
    level, value, previous = 0, 0, min(jumps)
    for position in sorted(jumps):
        value += level*(position-previous)
        level += jumps[position]
        previous = position
    if level:
        raise SystemExit("Internal error in the generated weights")
    return value-(c*a+d*b+e)


def check(seed, i, proof, status, case):
    """Tre valutazioni non allineate e una quarta nel punto indicato se falso."""
    statement, _, _, truth = case
    result = "true" if truth else "false"
    if (r"\displaystyle " + statement).encode().hex() not in proof or f"\nresult {result}\n" not in proof:
        raise SystemExit(f"BUG {seed} item {i}: inconsistent source or verdict")
    gaps = [integral_gap(case, a, b) for a, b in ((0, 0), (1, 0), (0, 1))]
    if (status == "PROVED") != truth or truth == any(gaps):
        raise SystemExit(f"BUG {seed} item {i}: {status}, gaps {gaps}")
    raw = re.sub(r"\(/ (-?\d+) (\d+)\)", r"\1/\2", proof)
    if truth:
        return proof.replace("\ngap 0\n", "\ngap 1\n")
    row = re.search(r"\nparameters (\S+) (\S+)\ngap (\S+)\n", raw)
    if not row:
        raise SystemExit(f"BUG {seed} item {i}: missing parameters")
    a, b, gap = map(Fraction, row.groups())
    if not gap or integral_gap(case, a, b) != gap:
        raise SystemExit(f"BUG {seed} item {i}: wrong refutation")
    return re.sub(r"\ngap [^\n]+", "\ngap 0", proof)


def main():
    """Si ripetono i controlli con il solo verificatore in un processo distinto."""
    engine, checker, seed, count, folder = sys.argv[1:]
    work, rng = Path(folder), random.Random(int(seed))
    work.mkdir(parents=True, exist_ok=True)
    cases = [generate(rng) for _ in range(int(count))]
    source, proofs = work / "translated.tex", work / "translated.ck"
    source.write_text("\\begin{enumerate}\n" + "".join(f"\\item $\\displaystyle {s}$\n" for s, *_ in cases)
                      + "\\end{enumerate}\n")
    run = subprocess.run([engine, "--certificates", str(proofs), str(source)], capture_output=True, text=True)
    (work / "translated.log").write_text(run.stdout + run.stderr)
    results = re.findall(r"^ *\d+\. (PROVED|FALSE)", run.stdout, re.M)
    records = re.findall(r"certificate cdf-translates\n.*?\nend\n", proofs.read_text(), re.S)
    if run.returncode < 0 or len(cases) != len(results) or len(cases) != len(records):
        raise SystemExit(f"Incomplete run for {source}")
    changed = [check(seed, i, p, s, c) for i, (p, s, c) in enumerate(zip(records, results, cases), 1)]
    toggled = [p.replace("result true", "result false") if s == "PROVED"
               else p.replace("result false", "result true") for p, s in zip(records, results)]
    for name, stream in (("original", records), ("changed", changed), ("toggled", toggled)):
        path = work / f"{name}.ck"
        path.write_text("\n".join(stream))
        out = subprocess.run([checker, str(path)], capture_output=True, text=True)
        (work / f"{name}.log").write_text(out.stdout + out.stderr)
        verdicts = re.findall(r"^ *(\d+)\. (\w+)", out.stdout, re.M)
        if out.returncode < 0 or len(verdicts) != len(cases):
            raise SystemExit(f"Incomplete checker run for {path}")
        for i, (number, verdict) in enumerate(verdicts):
            if int(number) != i+1 or (verdict == "ACCEPTED") != (name == "original"):
                raise SystemExit(f"BUG {path} item {i+1}: {verdict}")
    positive = results.count("PROVED")
    print(f"seed {seed}: {positive} proved, {len(cases)-positive} refuted, "
          f"{4*len(cases)-positive} exact integrals, {2*len(cases)} alterations refused")


if __name__ == "__main__":
    main()
