"""Oracolo per riduzioni di Morse filtrate e confronto dei costi di verifica.

Uso: python3 -I tools/fuzz/fuzz_morse.py MOTORE CHECKER SEME NUMERO CARTELLA

L'oracolo enumera cicli e bordi del complesso originale su F2. La ricerca
delle coppie avviene invece nel motore. I tempi comprendono separatamente
l'esecuzione col checker integrato e il successivo controllo autonomo.
"""

import csv
import importlib.util
from itertools import combinations
from pathlib import Path
import random
import re
import subprocess
import sys
from time import perf_counter


sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location("persistence_oracle", Path(__file__).with_name("fuzz_persistence.py"))
oracle = importlib.util.module_from_spec(spec)
spec.loader.exec_module(oracle)


def sample(rng):
    """Genera livelli monotoni, anche con incidenze che entrano a scale diverse."""
    n = rng.randrange(1, 5)
    available = [face for size in range(1, n+1) for face in combinations(range(n), size)]
    generators = rng.sample(available, rng.randrange(min(len(available), 5)+1))
    faces = sorted(oracle.closure(generators), key=lambda f: (len(f), f))
    values = {}
    for f in faces:
        lower = max((values[g] for g in combinations(f, len(f)-1) if g), default=-2)
        values[f] = lower + rng.randrange(3)
    times = sorted(set(values.values()))
    stages = [{f for f in faces if values[f] <= t} for t in times]
    k = rng.randrange(3)
    bars = oracle.barcode(stages, k) if times else []
    intervals = ["[" + str(times[a]) + "," + (str(times[b]) if b is not None else r"+\infty") + ")" for a,b in bars]
    operand = r"\{" + ",".join(r"\{" + ",".join(map(str,f)) + r"\}" for f in generators) + r"\}"
    choice = rng.choice(("FindMatching", "FindCollapses", "Matching"))
    match = rf"\operatorname{{{choice}}}" + ("()" if choice == "Matching" else "")
    levels = r"\operatorname{CellValues}(" + ",".join(str(values[f]) for f in faces) + ")"
    query = (r"\operatorname{MorseBarcode}_{\mathbb{F}_{2}}(" + str(k) + "," + operand
             + r",\operatorname{FilteredMatching}(" + levels + "," + match + "))")
    return query, "(" + ",".join(intervals) + ")", len(faces)


def run(args, folder):
    start = perf_counter()
    result = subprocess.run(args, cwd=folder, capture_output=True, text=True)
    return result, perf_counter()-start


def main():
    if len(sys.argv) != 6:
        raise SystemExit("usage: fuzz_morse.py ENGINE CHECKER SEED COUNT WORK_DIRECTORY")
    engine, checker = (str(Path(x).resolve()) for x in sys.argv[1:3])
    seed, count = map(int, sys.argv[3:5])
    if count <= 0:
        raise SystemExit("count must be positive")
    folder = Path(sys.argv[5]).resolve()
    folder.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)
    queries = [sample(rng) for _ in range(count)]
    tex, cert = folder / "morse.tex", folder / "morse.cert"
    tex.write_text(r"\begin{enumerate}" + "\n" + "\n".join(r"\item $\displaystyle " + q + "$" for q, _, _ in queries)
                   + "\n" + r"\end{enumerate}" + "\n")
    result, total = run([engine, "--certificates", str(cert), str(tex)], folder)
    (folder / "engine.log").write_text(result.stdout + result.stderr)
    answers = re.findall(r"^\s*(\d+)\. SOLVED [^\n]*?certificate checked: (.*)$", result.stdout, re.M)
    for i, (_, wanted, _) in enumerate(queries):
        if i >= len(answers) or answers[i] != (str(i+1), wanted):
            raise SystemExit(f"BUG or coverage loss at item {i+1}: expected {wanted}")
    replay, standalone = run([checker, str(cert)], folder)
    (folder / "checker.log").write_text(replay.stdout + replay.stderr)
    if replay.returncode or len(re.findall(r"^\s*\d+\. ACCEPTED$", replay.stdout, re.M)) != count:
        raise SystemExit("incomplete standalone replay")
    altered = folder / "altered.cert"
    blocks = cert.read_text().strip().split("\n\n")
    with (folder / "morse-sizes.csv").open("w", newline="") as stream:
        sizes = csv.writer(stream)
        sizes.writerow(("item","original_cells","critical_cells","certificate_bytes"))
        for i, block in enumerate(blocks):
            pair_count = int(re.search(r"^matching (\d+)$",block,re.M)[1])
            n = queries[i][2]
            sizes.writerow((i+1,n,n-2*pair_count,len(block)+1))
            entry = re.search(r"(?:\nwitness (?:inclusion|homotopy|projection) [1-9]\d* [1-9]\d*\nentry )([01]) 1", block) if i%2 else None
            if entry:
                at = entry.start(1)
                forged = block[:at] + str(1-int(block[at])) + block[at+1:]
            elif pair_count:
                forged = re.sub(r"\npair \d+ \d+", "\npair -1 -1", block, count=1)
            else:
                forged = block.replace("\nanswer ", "\nanswer wrong", 1)
            altered.write_text(forged+"\n")
            denied, _ = run([checker, str(altered)], folder)
            if not denied.returncode or "REJECTED" not in denied.stdout:
                raise SystemExit(f"BUG or unverified mutation at item {i+1}")
    print(f"PASS: {count} filtered Morse barcodes, {count} standalone replays and {count} rejected mutations, seed {seed}")
    print(f"Measured batch seconds: engine including checker {total:.6f}, standalone replay {standalone:.6f}")


if __name__ == "__main__":
    main()
