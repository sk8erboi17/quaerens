"""Oracolo finito per cocatene e prodotti su F2.

Uso: python3 -I tools/fuzz/fuzz_cohomology.py MOTORE CHECKER SEME NUMERO CARTELLA

L'oracolo enumera tutte le cocatene, le classi e i cobordi, senza Smith
e senza eliminazione su matrici. Per una classe verifica dimensione e
annullamento, che non dipendono dalla base scelta dal motore.
"""

from itertools import combinations
from pathlib import Path
import random
import re
import subprocess
import sys


def basis(faces, k):
    return [s for s in faces if len(s) == k + 1]


def derivative(faces, k, bits):
    """Conta modulo due le facce attive di ciascun simplesso superiore."""
    old, new = basis(faces, k), basis(faces, k+1)
    return sum((sum(bits >> old.index(f) & 1 for f in combinations(s, len(s)-1)) % 2) << j
               for j, s in enumerate(new))


def spaces(faces, k):
    """Nucleo e immagine completi, enumerati come insiemi finiti."""
    cochains = range(1 << len(basis(faces, k)))
    cycles = [a for a in cochains if not derivative(faces, k, a)]
    boundaries = ({derivative(faces, k-1, a) for a in range(1 << len(basis(faces, k-1)))}
                  if k else {0})
    return cycles, boundaries


def column(bits, n):
    if not n:
        return r"0_{0\times 1}"
    return r"\begin{pmatrix}" + r"\\".join(str(bits >> j & 1) for j in range(n)) + r"\end{pmatrix}"


def sample(rng):
    """Crea un complesso per generatori e due cocatene indipendenti."""
    n = rng.randrange(1, 5)
    all_faces = [v for i in range(1, n+1) for v in combinations(range(n), i)]
    top = rng.sample(all_faces, rng.randrange(min(len(all_faces), 5)+1))
    faces = [f for f in all_faces if any(set(f) <= set(s) for s in top)]
    p, q = rng.randrange(3), rng.randrange(3)
    raw = bool(rng.randrange(2))
    factors = []
    for k in (p, q):
        options = range(1 << len(basis(faces, k))) if raw else spaces(faces, k)[0]
        factors.append(rng.choice(options))
    a, b = factors
    left, right, cells = (basis(faces, k) for k in (p, q, p+q))
    ab = sum(((a >> left.index(f[:p+1])) & (b >> right.index(f[p:])) & 1) << j for j, f in enumerate(cells))
    field = r"\mathbb{F}_{2}"
    name = "CupCochain" if raw else "CupProduct"
    complex_text = r"\{" + ",".join(r"\{" + ",".join(map(str, f)) + r"\}" for f in top) + r"\}"
    args = ",".join(map(str, (p, q, complex_text, column(a, len(left)), column(b, len(right)))))
    source = rf"\operatorname{{{name}}}_{{{field}}}({args})"
    if raw:
        return source, column(ab, len(cells)), None
    cycles, bounds = spaces(faces, p+q)
    dim = len(cycles).bit_length() - len(bounds).bit_length()
    return source, column(0, dim), ab not in bounds


def main():
    """Ripete le verifiche di sorgente, risultato e mutazione isolata."""
    if len(sys.argv) != 6:
        raise SystemExit("usage: fuzz_cohomology.py ENGINE CHECKER SEED COUNT WORK_DIRECTORY")
    engine, checker = (str(Path(x).resolve()) for x in sys.argv[1:3])
    seed, count = map(int, sys.argv[3:5])
    if count <= 0:
        raise SystemExit("count must be positive")
    folder = Path(sys.argv[5]).resolve()
    folder.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)
    queries = [sample(rng) for _ in range(count)]
    tex, cert = folder / "cochains.tex", folder / "cochains.cert"
    tex.write_text(r"\begin{enumerate}" + "\n" + "\n".join(r"\item $\displaystyle " + text + "$" for text, _, _ in queries)
                   + "\n" + r"\end{enumerate}" + "\n")
    proc = subprocess.run([engine, "--certificates", str(cert), str(tex)], cwd=folder, capture_output=True, text=True)
    (folder / "engine.log").write_text(proc.stdout + proc.stderr)
    results = re.findall(r"^\s*(\d+)\. SOLVED [^\n]*?certificate checked: (.*)$", proc.stdout, re.M)
    for i, (_, wanted, nonzero) in enumerate(queries):
        if i >= len(results) or results[i][0] != str(i+1):
            raise SystemExit(f"coverage loss at item {i+1}")
        answer = results[i][1]
        if nonzero:
            entries = re.fullmatch(r"\\begin\{pmatrix\}([01](?:\\\\[01])*)\\end\{pmatrix\}", answer)
            good = entries and "1" in entries[1] and answer.count(r"\\") == wanted.count(r"\\")
        else:
            good = answer == wanted
        if not good:
            raise SystemExit(f"BUG at item {i+1}: {answer}")
    replay = subprocess.run([checker, str(cert)], cwd=folder, capture_output=True, text=True)
    (folder / "checker.log").write_text(replay.stdout + replay.stderr)
    if replay.returncode or len(re.findall(r"^\s*\d+\. ACCEPTED$", replay.stdout, re.M)) != count:
        raise SystemExit("incomplete standalone replay")
    altered = folder / "altered.cert"
    for i, block in enumerate(cert.read_text().strip().split("\n\n")):
        cut = re.search(r"(?:\nwitness (?:left|right|classes) [1-9]\d* [1-9]\d*\nentry )([01]) 1", block) if rng.randrange(2) else None
        if cut:
            j = cut.start(1)
            forged = block[:j] + str(1-int(block[j])) + block[j+1:]
        else:
            forged = block.replace("\nanswer ", "\nanswer wrong", 1)
        altered.write_text(forged + "\n")
        replay = subprocess.run([checker, str(altered)], cwd=folder, capture_output=True, text=True)
        if not replay.returncode or "REJECTED" not in replay.stdout:
            raise SystemExit(f"BUG or unverified mutation at item {i+1}")
    print(f"PASS: {count} cohomology results, {count} standalone replays and {count} rejected mutations, seed {seed}")


if __name__ == "__main__":
    main()
