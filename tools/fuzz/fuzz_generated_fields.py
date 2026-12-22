"""Oracolo per grado, base, uguaglianza e appartenenza (capitolo 471).

Uso: python3 -I fuzz_generated_fields.py ENGINE CHECKER SEED COUNT WORK

Per p e q primi distinti, Q(sqrt(p),sqrt(q)) ha grado 4: elevando
(a+b sqrt(p)) al quadrato si esclude sqrt(q) dal primo campo. I quattro
cambi di segno sono automorfismi. Un elemento che ha entrambe le componenti
irrazionali non nulle ha quattro coniugati distinti, quindi genera tutto.
Se i generatori usano un solo radicale, generano quel campo quadratico.
Si confrontano così i sottocampi senza calcolare chiusure per prodotto.
"""
from pathlib import Path
import random
import re
import subprocess
import sys


def example(rng, index):
    """Il supporto distingue anche due sottocampi di pari dimensione."""
    p, q = rng.sample([2, 3, 5], 2)
    roots = [rf"\sqrt{{{p}}}", rf"\sqrt{{{q}}}"]

    def element(mask):
        """Un termine affine con tutte e sole le componenti richieste."""
        return str(rng.randint(-6, 6)) + "".join(
            f"{rng.choice([-3,-2,-1,1,2,3]):+d}{root}"
            for j, root in enumerate(roots) if mask & (1 << j))

    def field(mask):
        """Varia il numero dei generatori mantenendo lo stesso campo."""
        parts = [element(mask)]
        if mask == 3 and rng.randrange(2):
            parts = [element(1), element(2)]
        if rng.randrange(3) == 0:
            parts.append(element(mask & rng.randint(1, 3)))
        return r"\mathbb{Q}(" + ",".join(parts) + ")"

    mask = rng.randint(1, 3)
    other = rng.randint(1, 3)
    left = field(mask)
    if index % 4 == 0:
        n = rng.choice([2, 4])
        return rf"[{left}:\mathbb{{Q}}]={n}", n == (4 if mask == 3 else 2)
    if index % 4 == 1:
        return left + "=" + field(other), mask == other
    if index % 4 == 2:
        op = rng.choice([r"\in", r"\notin"])
        return element(other) + op + left, ((mask & other) == other) == (op == r"\in")
    # Le traslazioni razionali non cambiano la base che contiene 1.
    basis = ["1"] + [element(1 << j) for j in range(2) if mask & (1 << j)]
    if mask == 3:
        basis.append(roots[0] + roots[1])
    correct = rng.randrange(2)
    if not correct:
        basis[-1] = "1"
    rng.shuffle(basis)
    return r"\operatorname{Basis}_{\mathbb{Q}}(" + left + ",(" + ",".join(basis) + "))", bool(correct)


def main():
    """Controlla i verdetti e la corrispondenza uno a uno dei certificati."""
    engine, checker, seed, count, folder = sys.argv[1:]
    work = Path(folder)
    work.mkdir(parents=True, exist_ok=True)
    rng = random.Random(int(seed))
    cases = [example(rng, i) for i in range(int(count))]
    source = work / "inputs.tex"
    proof = work / "fields.cert"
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
    records = re.findall(r"^certificate generated-field\n.*?^end\n", proof.read_text(), re.M | re.S)
    if not records or len(records) != len(decided):
        raise SystemExit("incomplete generated-field certificate stream")
    subprocess.run([checker, proof], check=True, stdout=subprocess.DEVNULL)
    mutations = []
    for record, (s, truth) in zip(records, decided):
        raw = bytes.fromhex(re.search(r"\nsource \d+ ([0-9a-f]+)", record)[1]).decode()
        if raw != r"\displaystyle " + s or f"result {str(truth).lower()}\n" not in record:
            print("BUG: source or conclusion mismatch", raw)
            bugs += 1
        mutations.append(record.replace(f"result {str(truth).lower()}", f"result {str(not truth).lower()}"))
        # Elimina l'ultimo passo di rango, anche nei casi di grado uno.
        mutations.append(record[:record.rindex("\nrank ")] + record[record.index("\nresult "):])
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
