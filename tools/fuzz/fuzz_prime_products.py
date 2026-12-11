"""Ricostruisce i gruppi di ordine pq come permutazioni affini.
Uso: python3 -I fuzz_prime_products.py MOTORE CHECKER SEME NUMERO CARTELLA
"""

import argparse
from functools import lru_cache
from itertools import combinations
from pathlib import Path
import random
import re
import subprocess


def compose(left, right):
    return tuple(left[value] for value in right)


@lru_cache(maxsize=None)
def actions(p, q):
    # Il Sylow di ordine q è normale. Una scelta di Sylow di ordine p
    # complementare lascia solo da enumerare i suoi automorfismi
    # generatori: su Z/qZ un automorfismo additivo è determinato da 1.
    # Qui se ne calcola l'ordine componendo le permutazioni, senza il
    # test aritmetico del motore su q−1.
    identity = tuple(range(q))
    result = []
    for r in range(2, q):
        scale = tuple((r * x) % q for x in identity)
        accumulated = identity
        for _ in range(p):
            accumulated = compose(scale, accumulated)
        if accumulated == identity:
            result.append(r)
    return tuple(result)


@lru_cache(maxsize=None)
def nonabelian_witness(p, q, r):
    # Controlla il testimone costruendo la chiusura del prodotto dei
    # due generatori come permutazioni su q punti.
    identity = tuple(range(q))
    shift = tuple((x + 1) % q for x in identity)
    scale = tuple((r * x) % q for x in identity)
    if compose(shift, scale) == compose(scale, shift):
        return False
    seen = {identity}
    frontier = [identity]
    for value in frontier:
        for generator in (shift, scale):
            member = compose(generator, value)
            if member not in seen:
                frontier.append(member)
                seen.add(member)
    return len(seen) == p * q


def cases(seed, count):
    rng = random.Random(seed)
    primes = tuple(n for n in range(2, 44) if all(n % d for d in range(2, n)))
    pairs = list(combinations(primes, 2))
    rng.shuffle(pairs)
    for i in range(count):
        p, q = pairs[i % len(pairs)]
        g = rng.choice("GHKLU")
        n = p * q
        group = rf"(\mathbb{{Z}}_{{{n}}},+)"
        conclusion = g + r"\cong" + group if i % 2 else group + r"\cong " + g
        exact = f"|{g}|={n}" if rng.randrange(2) else f"{n}=|{g}|"
        guard = rf"({exact}\land {rng.choice((1, p, q, n))}\mid |{g}|)"
        source = rf"\forall {g}\in\mathbf{{Grp}}\ ({guard}\implies {conclusion})"
        yield source, "FALSE" if actions(p, q) else "PROVED", (p, q), None

        a, b = rng.sample("pqrstuvwyz", 2)
        bindings = [rf"\forall {g}\in\mathbf{{Grp}}", rf"\forall {a},{b}\in\mathbb{{P}}"]
        conditions = [f"|{g}|={a}{b}", rng.choice((f"{a}<{b}", f"{b}>{a}")), rf"{a}\nmid({b}-1)"]
        rng.shuffle(bindings)
        rng.shuffle(conditions)
        guard = r"\land ".join(conditions)
        source = "".join(bindings) + rf"\ (({guard})\implies {g}\cong(\mathbb{{Z}}_{{{b}\cdot {a}}},+))"
        yield source, "PROVED", None, (a, b)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("engine", type=Path)
    parser.add_argument("checker", type=Path)
    parser.add_argument("seed", type=int)
    parser.add_argument("count", type=int)
    parser.add_argument("work", type=Path)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    work = args.work.resolve()
    if args.count < 1 or work == root or root in work.parents:
        parser.error("use a positive count and an output directory outside the repository")
    work.mkdir(parents=True, exist_ok=True)
    data = list(cases(args.seed, args.count))
    tex, cert = work / "prime-products.tex", work / "prime-products.cert"
    tex.write_text(r"\begin{enumerate}" + "\n" + "".join(
        r"\item $\displaystyle " + source + "$\n" for source, _, _, _ in data
    ) + r"\end{enumerate}" + "\n")
    run = subprocess.run(
        [args.engine.resolve(), "--certificates", cert, tex], cwd=work, text=True, capture_output=True,
    )
    (work / "engine.log").write_text(run.stdout + run.stderr)
    actual = re.findall(r"^\s*\d+\. (PROVED|FALSE|NOT PROVED|UNSUPPORTED)\b", run.stdout, re.M)
    if run.returncode not in (0, 1) or actual != [verdict for _, verdict, _, _ in data]:
        raise SystemExit("BUG: prime-product verdicts disagree with the finite action oracle")
    originals = cert.read_text().strip().split("\n\n")
    if len(originals) != len(data):
        raise SystemExit("BUG: missing prime-product certificates")
    changed = []
    for block, (_, verdict, pair, variables) in zip(originals, data):
        if pair and verdict == "FALSE":
            action = re.search(r"^semidirect (\d+)$", block, re.M)
            if not action or not nonabelian_witness(*pair, int(action[1])):
                raise SystemExit("BUG: the stated action does not construct a nonabelian witness")
            invalid = next((r for r in range(2, pair[1]) if r not in actions(*pair)), 1)
            changed.append(block.replace(action[0], f"semidirect {invalid}"))
        elif pair:
            changed.append(block.replace("claim true", "claim false"))
        else:
            a, b = variables
            line = re.search(r"^source \d+ ([0-9a-f]+)$", block, re.M)
            original = bytes.fromhex(line[1]).decode("ascii")
            bad = original.replace(rf"{a}\nmid({b}-1)", rf"{b}\nmid({a}-1)").encode("ascii")
            changed.append(block.replace(line[0], f"source {len(bad)} {bad.hex()}"))
    altered = work / "altered.cert"
    altered.write_text("\n\n".join(changed) + "\n")
    for filename, wanted in ((cert, "ACCEPTED"), (altered, "REJECTED")):
        replay = subprocess.run([args.checker.resolve(), filename], cwd=work, text=True, capture_output=True)
        (work / f"checker-{wanted.lower()}.log").write_text(replay.stdout + replay.stderr)
        results = re.findall(r"^\s*\d+\. (ACCEPTED|REJECTED|CANNOT CHECK)\b", replay.stdout, re.M)
        if results != [wanted] * len(data):
            raise SystemExit(f"BUG: expected {wanted} for all {len(data)} certificates")
    print(f"Seed {args.seed}: {len(data)} oracle matches, {len(data)} certificate mutations rejected")


if __name__ == "__main__":
    main()
