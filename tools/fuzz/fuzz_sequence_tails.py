"""Oracolo per le estrazioni successive e per i loro certificati.

Uso: python3 -I tools/fuzz/fuzz_sequence_tails.py MOTORE CHECKER SEME NUMERO CARTELLA

Per successioni periodiche a due valori si enumerano esattamente tutti
gli insiemi non vuoti dei valori ricorrenti. Una sottosuccessione può
realizzare ogni sottoinsieme non vuoto di quello corrente: basta prendere
in ordine ciclico la prossima occorrenza di ciascun valore voluto.
Il limite è un valore dato se e solo se è l'unico ricorrente. Un solo
controesempio periodico basta per scartare un enunciato universale.
L'assenza di un controesempio non è trattata come una dimostrazione.

Si varia il numero e l'ordine dei quantificatori, anche con una prima
scelta esistenziale. Di ogni equivalenza provata si altera un limite
nel certificato. La successione costante dà un controesempio esatto.
"""

import random
import re
import subprocess
import sys
from pathlib import Path


def selected(values, quantifiers, target):
    """I bit rappresentano i valori ricorrenti, il bersaglio è un solo bit."""
    if not quantifiers:
        return values == target
    combine = all if quantifiers[0] else any
    return combine(selected(s, quantifiers[1:], target)
                   for s in (1, 2, 3) if s & values == s)


def statement(rng, quantifiers, limit):
    """Cambia i nomi delle mappe e i due lati senza mutare i legami."""
    names = rng.sample("fghpqrst", len(quantifiers))
    index = "j"
    for name in reversed(names):
        index = f"{name}({index})"
    base = rf"\lim_{{n \to \infty}} u_{{n}} = {limit}"
    body = rf"\lim_{{j \to \infty}} u_{{{index}}} = {limit}"
    for name, universal in reversed(list(zip(names, quantifiers))):
        q, op = (r"\forall", r"\implies") if universal else (r"\exists", r"\land")
        # Si provano anche confronti trasposti e la discrezione degli indici.
        compare = rng.choice((rf"{name}(k+1) > {name}(k)",
                              rf"{name}(k) < {name}(1+k)",
                              rf"{name}(k+1) \ge {name}(k)+1"))
        growth = rf"\forall k \in \mathbb{{N}}\ ({compare})"
        body = rf"{q} {name} \in \mathbb{{N}}^{{\mathbb{{N}}}}\ ({growth} {op} {body})"
    if rng.randrange(2):
        body, base = base, body
    return rf"\item $\displaystyle \forall u \in \mathbb{{R}}^{{\mathbb{{N}}}}\ ({base} \iff {body})$"


def run(argv):
    """I casi non decisi e i certificati respinti hanno stato di uscita 1."""
    result = subprocess.run(argv, capture_output=True, text=True, timeout=120)
    if result.returncode not in (0, 1):
        raise RuntimeError(f"Unexpected exit {result.returncode} {result.stderr[:200]}")
    return result.stdout


def main():
    engine, checker, seed, count, folder = sys.argv[1:]
    work = Path(folder)
    work.mkdir(parents=True, exist_ok=True)
    rng = random.Random(int(seed))
    found = checked = bugs = unresolved = 0
    for i in range(int(count)):
        qs = [rng.randrange(2) for _ in range(rng.randint(1, 5))]
        limit = rng.randint(2, 999)
        witness = next((s for s in (1, 2, 3) if (s == 1) != selected(s, qs, 1)), None)
        found += witness is not None
        doc = work / f"case{i}.tex"
        cert = doc.with_suffix(".cert")
        doc.write_text(statement(rng, qs, limit) + "\n", encoding="utf-8")
        answer = run([engine, "--certificates", cert, doc])
        verdict = re.search(r"^\s*1\. (NOT PROVED|PROVED|FALSE|UNSUPPORTED)\b", answer, re.M)
        if not verdict:
            raise RuntimeError(f"Missing verdict for {doc}")
        if verdict[1] != "PROVED":
            if witness is None:
                unresolved += 1
                print(f"SUSPECT {doc} {verdict[1]} without a periodic counterexample")
            continue
        if witness is not None:
            print(f"BUG {doc} periodic counterexample with mask {witness}")
            bugs += 1
            continue
        if "1. ACCEPTED" not in run([checker, cert]):
            raise RuntimeError(f"Unverified certificate for {doc}")
        text = cert.read_text(encoding="utf-8")
        old = f"(* -1 {limit})"
        if text.count(old) != 2:
            raise RuntimeError(f"Unexpected limit encoding in {cert}")
        bad = work / f"bad{i}.cert"
        bad.write_text(text.replace(old, f"(* -1 {limit+1})", 1), encoding="utf-8")
        if "1. REJECTED" not in run([checker, bad]):
            print(f"BUG {bad} different target accepted or unchecked")
            bugs += 1
        checked += 1
    print(f"Seed {seed}, {count} cases, {found} periodic counterexamples, "
          f"{checked} certificate pairs, {unresolved} unresolved, {bugs} bugs")
    return int(bool(bugs or unresolved))


if __name__ == "__main__":
    sys.exit(main())
