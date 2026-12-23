"""Oracolo per le identità fra ideali del capitolo 474.

Uso: python3 -I fuzz_al_ideals.py ENGINE CHECKER SEED COUNT WORK

Per le identità vere costruisce una coppia di espressioni equivalenti
mediante le leggi dei generatori. Per le false richiede un testimone
concreto. Non usa valutazioni prime né la suddivisione in settori.
"""
from pathlib import Path
import math
import random
import re
import subprocess
import sys


def example(rng, index):
    """Genera alberi di ideali con il generatore e i valori su piccoli interi."""
    x, y = rng.sample("abmnuv", 2)
    prefix = rf"\forall {x},{y}\in\mathbb{{N}}\ ("
    pairs = [(m, n) for m in range(1, 7) for n in range(1, 7)]

    def tree(depth):
        """Le operazioni ideali si traducono con Bézout e divisibilità."""
        if not depth or rng.randrange(4) == 0:
            i = rng.randrange(2)
            v = (x, y)[i]
            return v+r"\mathbb{Z}", v, [p[i] for p in pairs]
        a, u, left = tree(depth-1)
        b, v, right = tree(depth-1)
        op = rng.choice(["+", r"\cap ", r"\cdot ", ":"])
        expr = f"({a}{op}{b})"
        if op == "+":
            return expr, rf"\gcd({v},{u})", [math.gcd(m, n) for m, n in zip(left, right)]
        if op == r"\cap ":
            return expr, rf"\operatorname{{lcm}}({u},{v})", [math.lcm(m, n) for m, n in zip(left, right)]
        if op == r"\cdot ":
            return expr, rf"({v}\cdot {u})", [m*n for m, n in zip(left, right)]
        return expr, rf"\frac{{{u}}}{{\gcd({u},{v})}}", [
            next(k for k in range(1, m+1) if k*n % m == 0) for m, n in zip(left, right)]

    a, u, left = tree(rng.randint(1, 3))
    b, v, right = tree(rng.randint(1, 2))
    truth = index % 2 == 0
    if index % 6 < 2:
        body = a + "="
        if not truth:
            # Una coppia basta per confutare la sostituzione del generatore.
            while left == right:
                b, v, right = tree(2)
            u = v
        body += u + r"\mathbb{Z}"
    else:
        source, target = rf"\mathbb{{Z}}_{{{u}}}", rf"\mathbb{{Z}}_{{{v}}}"
        if index % 6 < 4:
            # Il primo multiplo positivo che annulla entrambe le unità.
            body = rf"\operatorname{{char}}({source}\times{target})="
            value = rf"\operatorname{{lcm}}({v},{u})"
        else:
            # L'immagine del generatore varia nel sottogruppo u-torsione.
            body = rf"\mathrm{{Hom}}({source},{target})\cong"
            value = rf"\gcd({v},{u})"
        if not truth:
            # Sul punto (2,2) il fattore aggiunto raddoppia un ordine positivo.
            value = rf"({value}\cdot {x})"
        body += value if index % 6 < 4 else rf"\mathbb{{Z}}_{{{value}}}"
    return prefix + body + ")", truth


def main():
    """Controlla i verdetti e la corrispondenza uno a uno dei certificati."""
    engine, checker, seed, count, folder = sys.argv[1:]
    work = Path(folder)
    work.mkdir(parents=True, exist_ok=True)
    rng = random.Random(int(seed))
    cases = [example(rng, i) for i in range(int(count))]
    source = work / "inputs.tex"
    proof = work / "ideals.cert"
    source.write_text("\\begin{enumerate}\n" + "".join(
        "\\item $\\displaystyle " + s + "$\n" for s, _ in cases) + "\\end{enumerate}\n")
    run = subprocess.run([engine, "--certificates", proof, source], text=True, capture_output=True)
    (work / "verdicts.log").write_text(run.stdout + run.stderr)
    results = re.findall(r"^\s*(\d+)\. (.*)$", run.stdout, re.M)
    if run.returncode < 0 or len(results) != len(cases):
        raise SystemExit("incomplete engine run")
    bugs = 0
    decided = []
    for (number, verdict), (s, truth) in zip(results, cases):
        if not verdict.startswith(("PROVED", "FALSE")):
            print("OPEN", number, s)
            continue
        if verdict.startswith("PROVED") != truth or "certificate checked" not in verdict:
            print("BUG", number, s, verdict)
            bugs += 1
        decided.append((s, truth))
    records = re.findall(r"^certificate principal-identity\n.*?^end\n", proof.read_text(), re.M | re.S)
    if not records or len(records) != len(decided):
        raise SystemExit("incomplete principal-identity certificate stream")
    subprocess.run([checker, proof], check=True, stdout=subprocess.DEVNULL)
    mutations = []
    for record, (s, truth) in zip(records, decided):
        raw = bytes.fromhex(re.search(r"\nsource \d+ ([0-9a-f]+)", record)[1]).decode()
        if raw != r"\displaystyle " + s or f"result {str(truth).lower()}\n" not in record:
            print("BUG: source or conclusion mismatch", raw)
            bugs += 1
        mutations.append(record.replace(f"result {str(truth).lower()}", f"result {str(not truth).lower()}"))
        # Alterare il limite cambia la copertura dichiarata.
        mutations.append(re.sub(r"(bound) (\d+)", lambda m: f"{m[1]} {int(m[2])+1}", record))
    forged = work / "forged.cert"
    forged.write_text("".join(mutations))
    replay = subprocess.run([checker, forged], text=True, capture_output=True)
    (work / "rejections.log").write_text(replay.stdout)
    accepted = replay.stdout.count(". ACCEPTED")
    if replay.returncode != 1 or accepted or replay.stdout.count(". REJECTED") != len(mutations):
        print("BUG: inconsistent forgery replay")
        bugs += 1
    print(f"seed {seed}, decided {len(records)}/{count}, BUG {bugs}, accepted forgeries {accepted}/{len(mutations)}")
    if bugs:
        sys.exit(1)


if __name__ == "__main__":
    main()
