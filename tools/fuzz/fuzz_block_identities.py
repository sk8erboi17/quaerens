"""Verifica generativa delle prove tra blocchi rettangolari.

Uso: python3 -I fuzz_block_identities.py <motore> <checker> <seme> <numero> <cartella>

Le identità vere sono costruite per sostituzione in una premessa,
per trasposizione oppure per associatività. Si esaminano anche
esempi concreti su matrici intere. Una confutazione deve fornire un
modello che venga confermato dall'oracolo sui dati effettivi della
sorgente. Non si usano le parole simboliche o le mosse del motore.
"""
import random
import re
import subprocess
import sys
from pathlib import Path


def eye(rows, cols):
    return [[int(i == j) for j in range(cols)] for i in range(rows)]


def transpose(a):
    return [list(row) for row in zip(*a)]


def product(a, b, *others):
    """Moltiplica righe per colonne controllando le dimensioni effettive."""
    assert len(a[0]) == len(b)
    result = [[sum(x*y for x, y in zip(row, col)) for col in zip(*b)] for row in a]
    return product(result, *others) if others else result


def add(a, b, sign=1):
    assert (len(a), len(a[0])) == (len(b), len(b[0]))
    return [[x + sign*y for x, y in zip(row, other)] for row, other in zip(a, b)]


def problem(rng):
    """Restituisce anche le funzioni che valutano premesse e tesi."""
    m, n, p, q = rng.sample("mnprstuvw", 4)
    a, b, c, left, right = rng.sample("ABCDEFGHJKLMNOPQRSTUVWXYZ", 5)
    kind = rng.randrange(5)
    truth = bool(rng.getrandbits(1))
    positive = 1 if truth else -1
    if kind == 0:
        sign = rng.choice((1, -1))
        tr = bool(rng.getrandbits(1))
        l, r = (n, m) if tr else (m, n)
        dims = [m, n, p, q]
        shapes = [(a, m, n), (b, m, n), (c, m, n), (left, p, l), (right, r, q)]
        def letters(k):
            return left + k + ("^T" if tr else "") + right
        def term(x, lmat, rmat):
            return product(lmat, transpose(x) if tr else x, rmat)
        guards = [c + "=" + a + ("+" if sign == 1 else "-") + b]
        goal = letters(c) + "=" + letters(a) + ("+" if sign*positive == 1 else "-") + letters(b)
        def compare(x, y, z, lmat, rmat):
            return z == add(x, y, sign), term(z, lmat, rmat) == add(term(x, lmat, rmat), term(y, lmat, rmat), sign*positive)
    elif kind == 1:
        dims = [m, n]
        shapes = [(a, m, n), (b, m, n)]
        guards = []
        goal = f"{a}^T{b}=" + (f"({b}^T{a})^T" if truth else f"{b}^T{a}")
        def compare(x, y):
            lhs, rhs = product(transpose(x), y), product(transpose(y), x)
            return True, lhs == (transpose(rhs) if truth else rhs)
    elif kind == 2:
        dims = [m, n]
        shapes = [(a, m, n), (b, n, m)]
        guards = [a + b + "=I_" + m]
        goal = a + b + a + "=" + a if truth else b + a + "=I_" + n
        def compare(x, y):
            return product(x, y) == eye(len(x), len(x)), (product(x, y, x) == x if truth else product(y, x) == eye(len(y), len(y)))
    elif kind == 3:
        dims = [m]
        shapes = [(a, m, m), (b, m, m), (c, m, m)]
        guards = [b + a + "=I_" + m, a + c + "=I_" + m]
        goal = b + ("=" if truth else "=-") + c
        def compare(x, y, z):
            unit = eye(len(x), len(x))
            return product(y, x) == unit == product(x, z), y == [[positive*w for w in row] for row in z]
    else:
        dims = [m]
        shapes = [(a, m, m), (b, m, m)]
        guards = [a + "^T=" + a, b + "^T=" + b]
        goal = f"{a}{b}=" + (f"({b}{a})^T" if truth else b + a)
        def compare(x, y):
            v = product(y, x)
            return x == transpose(x) and y == transpose(y), product(x, y) == (transpose(v) if truth else v)

    # La sonda numerica è aggiuntiva e non sostituisce la costruzione.
    for _ in range(3):
        size = {letter: rng.randint(1, 5) for letter in dims}
        if kind == 2:
            size[n] = size[m] + 1
        matrices = [[[rng.randint(-5, 5) for _ in range(size[v])] for _ in range(size[u])] for _, u, v in shapes]
        if kind == 0:
            matrices[2] = add(matrices[0], matrices[1], sign)
        elif kind == 2:
            matrices = [eye(size[u], size[v]) for _, u, v in shapes]
        elif kind == 3:
            unit = eye(size[m], size[m])
            rng.shuffle(unit)
            matrices = [unit, transpose(unit), transpose(unit)]
        elif kind == 4:
            matrices = [add(x, transpose(x)) for x in matrices]
        premise, equality = compare(*matrices)
        assert premise and (not truth or equality)
    rng.shuffle(guards)
    rng.shuffle(dims)
    expr = r"\forall " + ",".join(dims) + r"\in\mathbb{N}\ "
    for symbol, row, col in shapes:
        expr += r"\forall " + symbol + r"\in\mathbb{R}^{" + row + r"\times " + col + r"}\ "
    expr += "(" + ("(" + r"\land ".join(guards) + r")\implies " if guards else "") + goal + ")"
    return expr, truth, dims, shapes, compare


def verify_model(proof, dims, shapes, compare):
    """Decodifica le matrici restituite senza postulare ordini uguali."""
    line = re.search(r"\nmodel ([\d \-]+)\n", proof)
    if not line:
        return False
    values = iter(map(int, line[1].split()))
    try:
        sizes = {k: next(values) for k in dims}
        if not all(x in (1, 2) for x in sizes.values()):
            return False
        matrices = [[[next(values) for _ in range(sizes[v])] for _ in range(sizes[u])] for _, u, v in shapes]
    except StopIteration:
        return False
    premise, equality = compare(*matrices)
    return next(values, None) is None and premise and not equality


def main():
    """Confronta anche i verdetti originali e due mutazioni di ciascuno."""
    engine, checker, seed, count, folder = sys.argv[1:]
    work, rng = Path(folder), random.Random(int(seed))
    work.mkdir(parents=True, exist_ok=True)
    data = [problem(rng) for _ in range(int(count))]
    source = work / "ordered.tex"
    proof_file = work / "ordered.ck"
    source.write_text("\\begin{enumerate}\n" + "".join(f"\\item $\\displaystyle {s}$\n" for s, *_ in data)
                      + "\\end{enumerate}\n")
    run = subprocess.run([engine, "--certificates", str(proof_file), str(source)], text=True, capture_output=True)
    (work / "ordered.log").write_text(run.stdout + run.stderr)
    proofs = re.findall(r"certificate block-identity\n.*?\nend\n", proof_file.read_text(), re.S)
    verdicts = re.findall(r"^ *\d+\. (PROVED|FALSE)", run.stdout, re.M)
    if run.returncode < 0 or len(proofs) != len(data) or len(verdicts) != len(data):
        raise SystemExit(f"Incomplete run for seed {seed}: {len(proofs)}/{len(data)}")
    for i, ((statement, truth, dims, shapes, compare), proof, verdict) in enumerate(zip(data, proofs, verdicts)):
        target = "true" if truth else "false"
        expected = r"\displaystyle " + statement
        if truth != (verdict == "PROVED") or f"\nresult {target}\n" not in proof or expected.encode().hex() not in proof:
            raise SystemExit(f"BUG {seed} item {i+1}: {verdict} for {statement}")
        if truth:
            bad = statement.rsplit("=", 1)[0] + "=0)"
            changed = re.sub(r"\nsource .*?\n", f"\nsource {len(bad)} {bad.encode().hex()}\n", proof)
        else:
            if not verify_model(proof, dims, shapes, compare):
                raise SystemExit(f"BUG {seed} item {i+1}: invalid model for {statement}")
            zero = " 1"*len(dims) + " 0"*len(shapes)
            changed = re.sub(r"\nmodel .*?\n", "\nmodel" + zero + "\n", proof)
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
