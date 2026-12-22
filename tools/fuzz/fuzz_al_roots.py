"""Oracolo per le identità razionali alle radici reali del capitolo 472.

Uso: python3 -I fuzz_al_roots.py ENGINE CHECKER SEED COUNT WORK

Per le due radici di X^2-d, la somma e il prodotto di a+b X si
calcolano con coppie intere. La coniugazione dà la stessa uguaglianza
in entrambi i punti. Si aggiungono fattori privi di radici reali,
molteplicità e radici intere escluse senza fattorizzare alcun polinomio.
"""
from pathlib import Path
import random
import re
import subprocess
import sys


def example(rng):
    """Confronta 1/(x+h) con una funzione affine a denominatore intero."""
    d = rng.choice([2, 3, 5, 6, 7, 10, 11, 13])
    h = rng.randint(1, 6)
    r = rng.randint(1, 7)
    p = rf"(x^2-{d})"
    if rng.randrange(3) == 0:
        p += "^2"
    p += rng.choice([rf"(x-{r})", rf"(x^2+{r})", ""])
    a, b, c = -h, 1, d-h*h
    if rng.randrange(2):
        a += rng.randint(-2, 2)
        b = rng.randint(1, 3)
        c = rng.choice([n for n in range(-10, 11) if n])
    truth = h*a+d*b == c and a+h*b == 0
    return (rf"\forall x\in\mathbb{{R}}\ (({p}=0\land x\notin\mathbb{{Q}})"
            rf"\implies \frac{{1}}{{x+{h}}}=\frac{{{a}+{b}x}}{{{c}}})", truth, d)


def main():
    """Controlla i verdetti e la corrispondenza uno a uno dei certificati."""
    engine, checker, seed, count, folder = sys.argv[1:]
    work = Path(folder)
    work.mkdir(parents=True, exist_ok=True)
    rng = random.Random(int(seed))
    cases = [example(rng) for _ in range(int(count))]
    source = work / "inputs.tex"
    proof = work / "roots.cert"
    source.write_text("\\begin{enumerate}\n" + "".join(
        "\\item $\\displaystyle " + s + "$\n" for s, _, _ in cases) + "\\end{enumerate}\n")
    run = subprocess.run([engine, "--certificates", proof, source], text=True, capture_output=True)
    (work / "verdicts.log").write_text(run.stdout + run.stderr)
    results = re.findall(r"^\s*(\d+)\. (.*)$", run.stdout, re.M)
    if run.returncode < 0 or len(results) != len(cases):
        raise SystemExit("incomplete engine run")
    bugs = 0
    decided = []
    for (number, verdict), (s, truth, d) in zip(results, cases):
        if not verdict.startswith(("PROVED", "FALSE")):
            print("OPEN", number, s)
            continue
        if verdict.startswith("PROVED") != truth or "certificate checked" not in verdict:
            print("BUG", number, s, verdict)
            bugs += 1
        # Fra le radici ammesse restano soltanto le due di x^2-d.
        # La minore si può indicare senza un'approssimazione decimale.
        witness = rf"x = \min\{{x \in \mathbb{{R}} \mid x^{{2}} - {d} = 0\}}"
        if not truth and f"counterexample {witness}" not in verdict:
            print("BUG: missing or incorrect counterexample", number, s, verdict)
            bugs += 1
        decided.append((s, truth))
    records = re.findall(r"^certificate root-identity\n.*?^end\n", proof.read_text(), re.M | re.S)
    if not records or len(records) != len(decided):
        raise SystemExit("incomplete root-identity certificate stream")
    subprocess.run([checker, proof], check=True, stdout=subprocess.DEVNULL)
    mutations = []
    for record, (s, truth) in zip(records, decided):
        raw = bytes.fromhex(re.search(r"\nsource \d+ ([0-9a-f]+)", record)[1]).decode()
        if raw != r"\displaystyle " + s or f"result {str(truth).lower()}\n" not in record:
            print("BUG: source or conclusion mismatch", raw)
            bugs += 1
        mutations.append(record.replace(f"result {str(truth).lower()}", f"result {str(not truth).lower()}"))
        # La lista vuota non può coprire un polinomio non costante.
        mutations.append(record[:record.index("factors ")] + "factors 0\nentry 1 1 0 1\n" +
                         record[record.index("result "):])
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
