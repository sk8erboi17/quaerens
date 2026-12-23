"""Oracolo per le mappe cicliche del capitolo 473.

Uso: python3 -I fuzz_al_maps.py ENGINE CHECKER SEED COUNT WORK

Per le piccole tavole finite controlla esplicitamente le coppie, gli
zeri, le immagini e le fibre. Per Z basta percorrere un periodo comune
dato dal prodotto dei moduli. Non usa né mcd né fattorizzazioni.
"""
from pathlib import Path
import random
import re
import subprocess
import sys


def example(rng, index):
    """Genera mappe e liste confrontandole con le tavole complete."""
    m = rng.choice([0, 3, 4, 6, 8, 9, 10, 12, 15, 18, 30])
    moduli = [rng.randint(2, 12)]
    if index % 4 == 1:
        moduli.append(rng.randint(2, 8))
    size = 1
    for n in moduli:
        size *= n
    domain = range(m or size)
    zero = (0,) * len(moduli)
    one = (1,) * len(moduli)
    source = r"\mathbb{Z}" + (rf"_{{{m}}}" if m else "")
    target = r"\times".join(rf"\mathbb{{Z}}_{{{n}}}" for n in moduli)

    def verify(c, kind, kernel=None):
        """Confronta le operazioni voce per voce senza usare il periodo minimo."""
        def image(x):
            """Immagine calcolata sui rappresentanti del dominio."""
            return tuple((x % m if m else x)*a % n for a, n in zip(c, moduli))

        table = [image(x) for x in domain]
        for x in domain:
            for y in domain:
                u, v = table[x], table[y]
                if image(x+y) != tuple((a+b) % n for a, b, n in zip(u, v, moduli)):
                    return False
                if kind != "AddHom" and image(x*y) != tuple(a*b % n for a, b, n in zip(u, v, moduli)):
                    return False
        if kind == "UnitalHom" and image(1) != one:
            return False
        if kind in ["RingEpi", "RingIso"] and len(set(table)) != size:
            return False
        if kind == "RingIso" and m != len(set(table)):
            return False
        if kernel is not None:
            actual = {x for x in domain if table[x] == zero}
            if actual != {kernel*x % m for x in domain}:
                return False
        return True

    if index % 4 == 0:
        n = moduli[0]
        values = {a for a in range(n) if verify((a,), "RingHom")}
        shown = set(values)
        if rng.randrange(2):
            shown ^= {rng.randrange(1, n)}
        entries = ",".join(rf"\mu_{{{a}}}" for a in sorted(shown))
        return (rf"\operatorname{{RingHom}}({source},{target})=\{{" + entries + r"\}", shown == values)
    c = tuple(rng.choice([1, rng.randrange(n)]) for n in moduli)
    kind = rng.choice(["RingHom", "UnitalHom", "RingEpi", "RingIso", "AddHom"])
    coefficient = str(c[0]) if len(c) == 1 else f"({c[0]},{c[1]})"
    name = rf"\mu_{{{coefficient}}}"
    claim = name + rf"\in\operatorname{{{kind}}}({source},{target})"
    kernel = None
    if m and rng.randrange(2):
        kernel = rng.choice([1, m, rng.randint(1, 15)])
        claim += rf"\land\ker{name}={kernel}{source}"
    return claim, verify(c, kind, kernel)


def main():
    """Controlla i verdetti e la corrispondenza uno a uno dei certificati."""
    engine, checker, seed, count, folder = sys.argv[1:]
    work = Path(folder)
    work.mkdir(parents=True, exist_ok=True)
    rng = random.Random(int(seed))
    cases = [example(rng, i) for i in range(int(count))]
    source = work / "inputs.tex"
    proof = work / "maps.cert"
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
    records = re.findall(r"^certificate cyclic-map\n.*?^end\n", proof.read_text(), re.M | re.S)
    if not records or len(records) != len(decided):
        raise SystemExit("incomplete cyclic-map certificate stream")
    subprocess.run([checker, proof], check=True, stdout=subprocess.DEVNULL)
    mutations = []
    for record, (s, truth) in zip(records, decided):
        raw = bytes.fromhex(re.search(r"\nsource \d+ ([0-9a-f]+)", record)[1]).decode()
        if raw != r"\displaystyle " + s or f"result {str(truth).lower()}\n" not in record:
            print("BUG: source or conclusion mismatch", raw)
            bugs += 1
        mutations.append(record.replace(f"result {str(truth).lower()}", f"result {str(not truth).lower()}"))
        # Alterare l'ordine o la cardinalità cambia il dato aritmetico.
        mutations.append(re.sub(r"(period|count) (\d+)", lambda m: f"{m[1]} {int(m[2])+1}", record))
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
