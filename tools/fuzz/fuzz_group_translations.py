"""Oracolo indipendente di parole libere e permutazioni finite.
Uso: python3 -I tools/fuzz/fuzz_group_translations.py ENGINE CHECKER SEED COUNT WORK_DIRECTORY
"""
import random
import re
import subprocess
import sys
from pathlib import Path


def inverse(word):
    return tuple(-letter for letter in reversed(word))


def power(word, exponent):
    return (word if exponent >= 0 else inverse(word)) * abs(exponent)


def reduced(word):
    stack = []
    for letter in word:
        if stack and stack[-1] == -letter:
            stack.pop()
        else:
            stack.append(letter)
    return tuple(stack)


def finite_witness(word):
    """Completa a biiezioni gli archi del cammino etichettato dalla parola ridotta."""
    n = len(word) + 1
    forward = [{}, {}, {}]
    for i, letter in enumerate(reversed(word)):
        source, target = (i, i + 1) if letter > 0 else (i + 1, i)
        row = forward[abs(letter) - 1]
        assert source not in row and target not in row.values()
        row[source] = target
    table = {}
    for symbol, row in enumerate(forward, 1):
        inputs = sorted(set(range(n)) - row.keys())
        outputs = sorted(set(range(n)) - set(row.values()))
        row.update(zip(inputs, outputs))
        table[symbol] = row
        table[-symbol] = {image: point for point, image in row.items()}
    at = 0
    for letter in reversed(word):
        at = table[letter][at]
    assert at == n - 1 and at != 0


def oracle(a, b, embedding):
    left = power((1, 2), a) + (3,) + power((1, 2), b)
    right = power((1,), a) + power((2,), a) + (3,) + power((2,), b) + power((1,), b)
    defect = reduced(left + inverse(right))
    if defect:
        finite_witness(defect)
        return False
    if not embedding:
        return True
    at_unit = reduced(power((1,), a) + power((1,), b))
    if at_unit in ((1,), (-1,)):
        return True
    # Si confrontano le permutazioni indotte dai due elementi su C2.
    rows = {tuple((a * g + x + b * g) % 2 for x in range(2)) for g in range(2)}
    assert len(rows) == 1
    return False


def main():
    if len(sys.argv) != 6:
        raise SystemExit("usage: fuzz_group_translations.py ENGINE CHECKER SEED COUNT WORK_DIRECTORY")
    engine, checker = (str(Path(x).resolve()) for x in sys.argv[1:3])
    seed, count = map(int, sys.argv[3:5])
    if count <= 0:
        raise SystemExit("count must be positive")
    folder = Path(sys.argv[5]).resolve()
    folder.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)
    queries, expected = [], []
    for j in range(count):
        a, b = [rng.randint(-16, 16) for _ in range(2)] if j % 3 else [rng.choice((-1, 0, 1)) for _ in range(2)]
        embedding = bool(rng.getrandbits(1))
        g = rng.choice("GHKST")
        guard = rf"|{g}|<\infty\implies " if rng.getrandbits(1) else ""
        name = "Emb" if embedding else "Hom"
        signed = [("-" if x < 0 else "") + "0" * rng.randrange(3) + str(abs(x)) for x in (a, b)]
        queries.append(rf"\forall {g}\in\mathbf{{Grp}}\ ({guard}\operatorname{{Translation}}_{{{signed[0]},{signed[1]}}}({g})\in\operatorname{{{name}}}({g},\mathrm{{Sym}}({g})))")
        expected.append("PROVED" if oracle(a, b, embedding) else "FALSE")
    tex, cert, altered = (folder / ("translations." + ext) for ext in ("tex", "cert", "mutated.cert"))
    tex.write_text(r"\begin{enumerate}" + "\n" + "".join(r"\item $\displaystyle " + q + "$\n" for q in queries) + r"\end{enumerate}" + "\n")
    proc = subprocess.run([engine, "--certificates", str(cert), str(tex)], cwd=folder, capture_output=True, text=True)
    (folder / "engine.log").write_text(proc.stdout + proc.stderr)
    results = re.findall(r"^\s*\d+\. (PROVED|FALSE|NOT PROVED|UNSUPPORTED|SOLVED)\b", proc.stdout, re.M)
    if results != expected:
        raise SystemExit(f"BUG: verdict disagreement at seed {seed}, see {folder}")
    data = cert.read_text()
    if data.count("certificate group-translations\n") != count:
        raise SystemExit("BUG: missing certificates")
    altered.write_text(re.sub(r"^claim (true|false)$", lambda m: "claim " + ("false" if m[1] == "true" else "true"), data, flags=re.M))
    for filename, status in ((cert, "ACCEPTED"), (altered, "REJECTED")):
        proc = subprocess.run([checker, str(filename)], cwd=folder, capture_output=True, text=True)
        (folder / (filename.name + ".log")).write_text(proc.stdout + proc.stderr)
        checked = re.findall(r"^\s*\d+\. (ACCEPTED|REJECTED|UNSUPPORTED)\b", proc.stdout, re.M)
        if checked != [status] * count:
            raise SystemExit(f"BUG: independent checker {filename} expected {count} {status}")
    print(f"seed {seed}: {count} matching verdicts, {count} certificates accepted and {count} verdict mutations rejected")


if __name__ == "__main__":
    main()
