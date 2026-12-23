"""Uso: python3 -I tools/fuzz/fuzz_conditional_probability.py motore checker seme numero cartella

Oracolo per le formule con probabilità condizionate del capitolo 126.
Si costruisce una legge su tre punti con pesi razionali, si calcola il
valore di ogni atomo direttamente dagli insiemi e si compongono i valori
di verità. Una formula vera in quella legge dà una richiesta esistenziale
vera, una falsa dà una richiesta universale falsa. La legge non entra
nella richiesta e il certificato può scegliere un altro testimone.
"""
import operator
import random
import re
import subprocess
import sys
from collections import Counter
from fractions import Fraction
from pathlib import Path


RELATIONS = {"=": operator.eq, r"\ne": operator.ne, ">": operator.gt,
             "<": operator.lt, r"\ge": operator.ge, r"\le": operator.le}
LOGIC = {r"\land": operator.and_, r"\lor": operator.or_,
         r"\implies": lambda x, y: not x or y, r"\iff": operator.eq}


def generate(rng):
    """I pesi nulli, le cancellazioni e le due polarità sono intenzionali."""
    weights = [rng.randrange(3) for _ in range(3)]
    weights[rng.randrange(3)] += 1
    universe = set(range(3))
    events = {name: {p for p in universe if rng.randrange(2)} for name in "AB"}
    events.update({name + "^{c}": universe - events[name] for name in "AB"})
    events.update({r"\Omega": universe, r"\emptyset": set()})

    def atom():
        a, b = rng.choices(list(events), k=2)
        scale, offset, target = rng.randint(0, 3), rng.randint(0, 2), rng.randint(0, 3)
        denominator = sum(weights[p] for p in events[b])
        numerator = sum(weights[p] for p in events[a] & events[b])
        relation = rng.choice(list(RELATIONS))
        term = rf"{scale}\cdot\Pr({a}\mid {b})+{offset}"
        holds = denominator != 0 and RELATIONS[relation](scale * Fraction(numerator, denominator) + offset, target)
        formula = rf"({term}{relation} {target})"
        if rng.randrange(2):
            return r"\lnot" + formula, not holds
        return formula, holds

    left, x = atom()
    right, y = atom()
    op = rng.choice(list(LOGIC))
    true = LOGIC[op](x, y)
    quantifier = r"\exists" if true else r"\forall"
    return rf"\item $\displaystyle {quantifier} A,B\in\mathcal{{F}}\ ({left}{op} {right})$", true


def main():
    """Controlla ogni verdetto e manda al verificatore autonomo i certificati e i loro mutanti."""
    engine, checker, seed, count, directory = sys.argv[1:]
    work = Path(directory)
    work.mkdir(parents=True, exist_ok=True)
    rng = random.Random(int(seed))
    totals = Counter()
    for start in range(0, int(count), 100):
        batch = [generate(rng) for _ in range(min(100, int(count) - start))]
        source, cert = work / "conditional.tex", work / "conditional.cert"
        source.write_text("".join(item + "\n" for item, _ in batch))
        answer = subprocess.run([engine, "--certificates", cert, source], capture_output=True, text=True)
        results = re.findall(r"^\s*\d+\. (PROVED|FALSE|NOT PROVED|UNSUPPORTED)", answer.stdout, re.M)
        if answer.returncode not in (0, 1) or len(results) != len(batch):
            raise RuntimeError(answer.stdout + answer.stderr)
        for verdict, (item, true) in zip(results, batch):
            if verdict != ("PROVED" if true else "FALSE"):
                raise RuntimeError(f"BUG or missing witness: {verdict} for {item}")
            totals[verdict] += 1
        verified = subprocess.run([checker, cert], capture_output=True, text=True, check=True)
        if verified.stdout.count(". ACCEPTED") != len(batch):
            raise RuntimeError("missing independent check")
        # La prima massa negativa rende impossibile qualunque legge.
        forged = re.sub(r"^witness 0 .*", "witness 0 -1", cert.read_text(), flags=re.M)
        bad = work / "forged.cert"
        bad.write_text(forged)
        refused = subprocess.run([checker, bad], capture_output=True, text=True)
        if refused.stdout.count(". REJECTED") != len(batch):
            raise RuntimeError("BUG or malformed mutant: negative mass")
        totals["mutants"] += len(batch)
    print(f"seed {seed}: {totals['PROVED']} proved, {totals['FALSE']} refuted, {totals['mutants']} forged certificates rejected")


if __name__ == "__main__":
    main()
