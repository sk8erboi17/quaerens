r"""Controlli del dominio comune per il capitolo 419.

Uso: python3 -I fuzz_expectation_admission.py MOTORE VERIFICATORE SEME NUMERO CARTELLA

L'oracolo interseca a mano le condizioni di due radici o logaritmi
con il dominio di una legge. Una differenza costante distingue le
identità dalle confutazioni. Il certificato alterato propone un punto
positivo ammesso dalla legge, ma fuori dall'intervallo imposto.
"""

from collections import Counter
import random
import re
import subprocess
import sys
from pathlib import Path


def generate(rng):
    """I bordi sono razionali, con uguaglianza consentita solo per le radici."""
    x = rng.choice("abcghjkmnpqrstuvw")
    k, scale, shift = rng.randint(1, 5), rng.randint(1, 5), rng.randint(0, 3)
    a, b, q = rng.randint(0, 21), rng.randint(1, 21), rng.randint(1, 17)
    strict_a, strict_b = rng.randrange(2), rng.randrange(2)
    left = rf"{scale * q}{x}-{a * scale}"
    right = rf"{k * b}-{k * q}{x}"
    left = rf"\ln({left})" if strict_a else rf"\sqrt{{{left}}}"
    right = rf"\ln({right})" if strict_b else rf"\sqrt{{{right}}}"
    law, value = rng.choice(((rf"Poisson}}({x})", x), (rf"N}}(0,{x})", "0")))
    mean = rf"\operatorname{{Mean}}_{{X\sim\operatorname{{{law}}}(X)"
    delta = shift if rng.randrange(2) else 0
    body = rf"{value}+{delta}+0\cdot {left}+0\cdot {right}"
    item = mean + "=" + body if rng.randrange(2) else body + "=" + mean
    exists = b > a or (a == b and not strict_a and not strict_b)
    return r"\item $\displaystyle " + item + "$", ("FALSE" if delta else "PROVED") if exists else "NOT PROVED"


def main():
    """Confronta anche i certificati positivi e i mutanti autonomamente."""
    engine, checker, seed, count, folder = sys.argv[1:]
    rng = random.Random(int(seed))
    work = Path(folder)
    work.mkdir(parents=True, exist_ok=True)
    totals = Counter()
    for start in range(0, int(count), 100):
        batch = [generate(rng) for _ in range(min(100, int(count) - start))]
        stem = work / str(start)
        source, cert = stem.with_suffix(".tex"), stem.with_suffix(".cert")
        source.write_text("".join(item + "\n" for item, _ in batch))
        answer = subprocess.run([engine, "--certificates", cert, source], capture_output=True, text=True)
        stem.with_suffix(".log").write_text(answer.stdout + answer.stderr)
        results = re.findall(r"^\s*\d+\. (PROVED|FALSE|NOT PROVED|UNSUPPORTED)", answer.stdout, re.M)
        if len(results) != len(batch) or "WARNING:" in answer.stdout + answer.stderr:
            raise RuntimeError("incomplete or inconsistent run")
        for actual, (item, expected) in zip(results, batch):
            if actual != expected:
                print("BUG" if actual in ("PROVED", "FALSE") else "SUSPECT", item, expected, actual)
                totals["mismatches"] += 1
            totals[actual] += 1
        passed = sum(actual in ("PROVED", "FALSE") for actual in results)
        if not passed:
            continue
        verified = subprocess.run([checker, cert], capture_output=True, text=True, check=True)
        if verified.stdout.count(". ACCEPTED") != passed:
            raise RuntimeError("missing independent check")
        forged, mutations = re.subn(r"^((?:admit|point) 1 [a-z]) .*", r"\1 22", cert.read_text(), flags=re.M)
        bad = work / f"{start}-forged.cert"
        bad.write_text(forged)
        refused = subprocess.run([checker, bad], capture_output=True, text=True)
        if mutations != passed or refused.stdout.count(". REJECTED") != passed:
            raise RuntimeError("BUG or malformed mutant: point above the upper bound")
        totals["mutants"] += mutations
    print("seed", seed, dict(totals))
    return int(totals["mismatches"] != 0)


if __name__ == "__main__":
    raise SystemExit(main())
