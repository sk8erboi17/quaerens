"""Prove casuali sulle proiezioni condizionate e sui confronti quadratici.

Uso: python3 -I fuzz_l2_projection.py <motore> <checker> <seme> <numero> <cartella> [vectors] [kernel]

L'oracolo esamina tutti i minori principali col determinante di Leibniz,
non il completamento dei quadrati o il polinomio caratteristico. I vincoli
sulle costanti e sugli scarti si applicano separatamente. Si controllano
anche i vettori che confutano una richiesta e due mutazioni di ogni prova.
"""
import itertools
import math
import random
import re
import subprocess
import sys
from fractions import Fraction
from pathlib import Path


def determinant(matrix, labels):
    """Determinante del minore principale indicato da labels."""
    result = 0
    for order in itertools.permutations(labels):
        parity = sum(a > b for a, b in itertools.combinations(order, 2)) % 2
        result += (-1)**parity * math.prod(matrix[i][j] for i, j in zip(labels, order))
    return result


def decide(matrix, edges, equality):
    """I bersagli della proiezione non hanno parte residua."""
    n = len(matrix)
    # Una coordinata fittizia rappresenta lo zero. La sua classe
    # viene rimossa soltanto nello spazio delle componenti proiettate.
    groups = [{i} for i in range(-1, n)]
    for i, j in edges:
        left, right = next(g for g in groups if i in g), next(g for g in groups if j in g)
        if left is not right:
            groups.remove(right)
            left.update(right)
    groups = [g for g in groups if -1 not in g]
    residual = [{i} for i in range(n) if all(i != y for _, y in edges)]
    for axes in (groups, residual):
        block = [[sum(matrix[i][j] for i in a for j in b) for b in axes] for a in axes]
        if equality:
            if any(any(row) for row in block):
                return False
        else:
            for d in range(1, len(axes) + 1):
                for sub in itertools.combinations(range(len(axes)), d):
                    if determinant(block, sub) < 0:
                        return False
    return True


def generate(rng, vectors, kernel):
    """Forme di Gram, singolari, differenze di quadrati e forme indefinite."""
    n = rng.randint(2, 5)
    letters = rng.sample("ABCDEFGHIJKLMNOPQRSTUVWXYZ", n)
    edges = [(rng.randrange(n), rng.randrange(n)) for _ in range(rng.randint(0, n + 2))]
    kind = rng.randrange(4)
    if kind == 0:
        rows = [[rng.randint(-3, 3) for _ in letters] for _ in range(rng.randint(1, n))]
        matrix = [[sum(r[i]*r[j] for r in rows) for j in range(n)] for i in range(n)]
    elif kind == 1:
        i, j = rng.sample(range(n), 2)
        edges.append((i, j))
        matrix = [[0]*n for _ in letters]
        matrix[i][i] = 2
        matrix[i][j] = matrix[j][i] = -1
    else:
        vals = [[rng.randint(-5, 6) for _ in letters] for _ in letters]
        matrix = [[vals[min(i,j)][max(i,j)] for j in range(n)] for i in range(n)]
    if kernel:
        edges.extend((rng.randrange(n), -1) for _ in range(rng.randint(1, n)))
        rng.shuffle(edges)
    relation = rng.choice(["=", r"\ge", r"\le"])
    truth = decide(matrix, edges, relation == "=")
    sign = -1 if relation == r"\le" else 1
    if vectors:
        # L'ordine delle ipotesi e il nome della proiezione sono arbitrari.
        p = rng.choice([c for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ" if c not in letters])
        prefix = (r"\forall m\in\mathbb{N}\ \forall " + p + r"\in\mathbb{R}^{m\times m}\ \forall " +
                  ",".join(letters) + r"\in\mathbb{R}^{m}\ ((")
        guards = [f"{p}^{a}={p}" for a in ("T", "2")]
        simple = prefix + r"\land ".join(guards) + r")\implies "
        guards.extend(f"{p}{letters[i]}=" + ("0" if j < 0 else letters[j]) for i, j in edges)
        rng.shuffle(guards)
        prefix += r"\land ".join(guards) + r")\implies "
        terms = [r"\langle " + f"({sign*(1+(i!=j))*matrix[i][j]}){a},{b}" + r"\rangle"
                 for i, a in enumerate(letters) for j, b in enumerate(letters[:i+1]) if matrix[i][j]]
        rng.shuffle(terms)
        source = prefix + ("+".join(terms) or "0") + relation + "0)"
        bad = (simple if kernel else prefix) + r"\langle " + f"({-sign}){letters[0]},{letters[0]}" + r"\rangle" + relation + "0)"
        return source, truth, matrix, edges, bad
    prefix = r"\forall " + ",".join(letters) + r"\in L^{2}\ ("
    simple = prefix
    if edges:
        guards = r"\land ".join(r"\mathbb{E}[" + letters[i] + r"\mid\mathcal{G}]=" +
                                 ("0" if j < 0 else letters[j]) for i, j in edges)
        prefix += ("(" + guards + ")" if kernel and rng.randrange(2) else guards) + r"\implies "
    terms = [f"({sign*(1+(i!=j))*matrix[i][j]}){a}{b}" for i, a in enumerate(letters)
             for j, b in enumerate(letters[:i+1]) if matrix[i][j]]
    expr = "+".join(terms) or "0" + letters[0] + "^2"
    source = prefix + r"\mathbb{E}[" + expr + "]" + relation + "0)"
    # Con tutte le variabili costanti uguali a uno la nuova tesi è falsa.
    bad = (simple if kernel else prefix) + r"\mathbb{E}[" + f"({-sign}){letters[0]}^2]" + relation + "0)"
    return source, truth, matrix, edges, bad


def verify_witness(proof, matrix, edges, vectors):
    """Controllo diretto con frazioni, anche per direzioni non intere."""
    kinds = "identity|null" if vectors else "constant|residual"
    found = re.search(r"\nwitness (" + kinds + r") ([\d \-]+)\n", proof)
    if not found:
        return False
    entries = [int(x) for x in found[2].split()]
    if len(entries) != 2 * len(matrix) or any(t <= 0 for t in entries[1::2]):
        return False
    v = [Fraction(a, b) for a, b in zip(entries[::2], entries[1::2])]
    projected = v if found[1] in ("constant", "identity") else [0]*len(v)
    value = sum(a*b*c for a, row in zip(v, matrix) for b, c in zip(v, row))
    return all(projected[i] == (0 if j < 0 else v[j]) for i, j in edges) and value != 0 and value


def main():
    """Un file per seme e un certificato alla volta nel lettore indipendente."""
    engine, checker, seed, count, folder = sys.argv[1:6]
    vectors = "vectors" in sys.argv[6:]
    kernel = "kernel" in sys.argv[6:]
    if set(sys.argv[6:]) - {"vectors", "kernel"}:
        raise SystemExit("Unknown test mode")
    work, rng = Path(folder), random.Random(int(seed))
    work.mkdir(parents=True, exist_ok=True)
    data = [generate(rng, vectors, kernel) for _ in range(int(count))]
    source = work / "quadratic.tex"
    proof_file = work / "quadratic.ck"
    source.write_text("\\begin{enumerate}\n" + "".join(f"\\item $\\displaystyle {s}$\n" for s, *_ in data)
                      + "\\end{enumerate}\n")
    run = subprocess.run([engine, "--certificates", str(proof_file), str(source)], text=True, capture_output=True)
    (work / "quadratic.log").write_text(run.stdout + run.stderr)
    family = "vector-projection" if vectors else "l2-projection"
    proofs = re.findall("certificate " + family + r"\n.*?\nend\n", proof_file.read_text(), re.S)
    verdicts = re.findall(r"^ *\d+\. (PROVED|FALSE)", run.stdout, re.M)
    if run.returncode < 0 or len(proofs) != len(data) or len(verdicts) != len(data):
        raise SystemExit(f"Incomplete run for seed {seed}: {len(proofs)}/{len(data)}")
    for i, ((statement, truth, matrix, edges, bad), proof, verdict) in enumerate(zip(data, proofs, verdicts)):
        target = "true" if truth else "false"
        expected = r"\displaystyle " + statement
        if truth != (verdict == "PROVED") or f"\nresult {target}\n" not in proof or expected.encode().hex() not in proof:
            raise SystemExit(f"BUG {seed} item {i+1}: {verdict} for {statement}")
        if truth:
            changed = re.sub(r"\nsource .*?\n", f"\nsource {len(bad)} {bad.encode().hex()}\n", proof)
        else:
            value = verify_witness(proof, matrix, edges, vectors)
            if not value or (not statement.endswith("=0)") and value >= 0):
                raise SystemExit(f"BUG {seed} item {i+1}: invalid witness for {statement}")
            first = "identity" if vectors else "constant"
            changed = re.sub(r"\nwitness .*?\n", "\nwitness " + first + " 0 1"*len(matrix) + "\n", proof)
        toggled = proof.replace("result " + target, "result " + ("false" if truth else "true"))
        for label, blob in (("original", proof), ("data", changed), ("result", toggled)):
            path = work / f"{i}-{label}.ck"
            path.write_text(blob)
            out = subprocess.run([checker, str(path)], text=True, capture_output=True)
            accepted = "Summary: 1 certificates accepted, 0 not." in out.stdout
            if out.returncode < 0 or "Summary:" not in out.stdout or accepted != (label == "original"):
                raise SystemExit(f"BUG {path}: {out.stdout} {out.stderr}")
    total = sum(ok for _, ok, *_ in data)
    print(f"seed {seed}: {total} proved, {len(data)-total} refuted, {len(data)*2} alterations refused")


if __name__ == "__main__":
    main()
