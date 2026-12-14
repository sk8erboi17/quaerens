"""Uso: python3 -I tools/fuzz/fuzz_independent_probability.py motore checker seme numero cartella [section]

Oracolo per leggi atomiche. Si provano tutte le assegnazioni di valori
alle variabili, mantenendo condivise le occorrenze della stessa lettera.
La risposta viene valutata separatamente come prodotto delle misure
scritte nei fattori. Gli eventi alla soglia distinguono i tipi di CDF.
"""
import itertools
import math
import operator
import random
import re
import subprocess
import sys
from fractions import Fraction
from pathlib import Path


OPERATIONS = {"<": operator.lt, r"\le": operator.le, "=": operator.eq, r"\ne": operator.ne,
              r"\ge": operator.ge, ">": operator.gt}


def scalar(text):
    """I coefficienti dell'uscita sono interi o frazioni con segno."""
    text = re.sub(r"\\frac\{(\d+)\}\{(\d+)\}", r"\1/\2", text)
    return Fraction(text + "1" if text in ("", "-", "+") else text)


def decode(answer):
    """Interpreta solo la notazione di risposta indicata nel manuale."""
    syntax = r"(1-)?\\operatorname\{(CDF|LeftCDF|Mass)\}_\{(.+)\}\((.+)\)"
    match = re.fullmatch(syntax, answer)
    if not match:
        raise ValueError(answer)
    complement, kind, product, bound = match.groups()
    factors = []
    if product != r"\delta_0":
        for law in product.split(r"\ast "):
            if law in ("F", "G", "H"):
                factors.append((Fraction(1), law))
            else:
                scale, name = law[1:-1].split(",")
                factors.append((scalar(scale), name))
    terms = re.findall(r"[+-]?[^+-]+", bound.replace(" ", ""))
    def threshold(x):
        return sum(scalar(t[:-1]) * x if t.endswith("x") else scalar(t) for t in terms)
    op = {"CDF": operator.le, "LeftCDF": operator.lt, "Mass": operator.eq}[kind]
    return factors, threshold, op, bool(complement)


def generate(rng, section=False):
    """Pesi diversi e ripetuti su entrambi i lati del confronto."""
    names = rng.sample("UVWXYZ", rng.randint(1, 4))
    laws = {x: rng.choice("FGH") for x in names}
    relation = rng.choice(list(OPERATIONS))
    lexical = ",".join(x + r"\sim " + f for x, f in laws.items())
    pieces = list(names) + rng.choices(names, k=rng.randint(0, 4))
    rng.shuffle(pieces)
    entries = [(v, rng.randint(-3, 3), rng.randint(1, 4)) for v in pieces]
    split = rng.randint(1, len(entries))
    def formula(terms):
        return "+".join(f"({a}){v}/{b}" for v, a, b in terms) or "0"
    left = formula(entries[:split])
    right = formula(entries[split:]) + "+x"
    prefix = r"\operatorname{IndependentPr}_{" + lexical + "}("
    if section:
        active = [v for v in names if sum(Fraction(a if i < split else -a, b)
                                         for i, (w, a, b) in enumerate(entries) if v == w)]
        if not active:
            return generate(rng, True)
        prefix = r"\operatorname{SectionPr}_{" + lexical + "}^{" + rng.choice(active) + "}("
    source = prefix + left + relation + " " + right + ")"
    altered = prefix + left + (">" if relation != ">" else "=") + " " + right + ")"
    def calculate(terms, assignment):
        return sum(Fraction(a * assignment[v], b) for v, a, b in terms)
    def event(values, x):
        assignment = dict(zip(names, values))
        return OPERATIONS[relation](calculate(entries[:split], assignment),
                                    calculate(entries[split:], assignment) + x)
    return source, altered, list(laws.values()), event


def section_value(answer, data, x):
    """Valuta il valore scritto come media di probabilità condizionate."""
    integrand, *outer = answer.split(r"\,d")
    measures = [re.fullmatch(r"([FGH])\(([UVWXYZ])\)", item) for item in outer]
    if not all(measures):
        raise ValueError(answer)
    syntax = r"\\left\((1-)?\\operatorname\{(CDF|LeftCDF|Mass)\}_\{([FGH])\}\((.+)\)\\right\)"
    head = r"\int_{\mathbb{R}}" * len(measures)
    match = re.fullmatch(syntax, integrand[len(head):])
    if not match or not integrand.startswith(head):
        raise ValueError(answer)
    complement, kind, law, bound = match.groups()
    op = {"CDF": operator.le, "LeftCDF": operator.lt, "Mass": operator.eq}[kind]
    terms = re.findall(r"[+-]?[^+-]+", bound.replace(" ", ""))
    count = total = 0
    for row in itertools.product(*(data[item[1]] for item in measures)):
        params = dict(zip([item[2] for item in measures], row))
        params["x"] = x
        threshold = sum(scalar(t[:-1]) * params[t[-1]] if t[-1].isalpha() else scalar(t) for t in terms)
        count += len(data[law])
        total += sum(op(value, threshold) for value in data[law])
    return Fraction(count-total if complement else total, count)


def evaluate(answer, laws, event, rng, section):
    """Tre verifiche esatte, con una legge concentrata sulla frontiera."""
    if not section:
        factors, threshold, op, complement = decode(answer)
    for i in range(3):
        data = {f: ([0] if not i else [rng.randint(-3, 3) for _ in range(rng.randint(2, 4))])
                for f in "FGH"}
        x = Fraction(0) if not i else Fraction(rng.randint(-6, 6), rng.randint(1, 3))
        arrays = [data[f] for f in laws]
        target = Fraction(sum(event(values, x) for values in itertools.product(*arrays)),
                          math.prod(map(len, arrays)))
        if section:
            obtained = section_value(answer, data, x)
            if target != obtained:
                raise ValueError((data, x, target, obtained, answer))
            continue
        cut = threshold(x)
        weighted = [[a * u for u in data[f]] for a, f in factors]
        obtained = Fraction(sum(op(sum(values), cut) for values in itertools.product(*weighted)),
                            math.prod(map(len, weighted)))
        if target != (1 - obtained if complement else obtained):
            raise ValueError((data, x, target, obtained, answer))


def mutate(proof, field, content):
    """Conserva la lunghezza esatta nella codifica del campo modificato."""
    row = f"\n{field} {len(content)} {content.encode().hex()}\n"
    return re.sub(r"\n" + field + r" .*?\n", row, proof)


def main():
    """Confronto tra formula stampata, certificato e oracolo esterno."""
    engine, checker, seed, count, folder = sys.argv[1:6]
    section = sys.argv[6:] == ["section"]
    if sys.argv[6:] and not section:
        raise SystemExit("Unknown test mode")
    work, rng = Path(folder), random.Random(int(seed))
    work.mkdir(parents=True, exist_ok=True)
    data = [generate(rng, section) for _ in range(int(count))]
    source = work / "laws.tex"
    proof_file = work / "laws.ck"
    source.write_text("\\begin{enumerate}\n" + "".join(f"\\item $\\displaystyle {s}$\n" for s, *_ in data)
                      + "\\end{enumerate}\n")
    run = subprocess.run([engine, "--certificates", str(proof_file), str(source)], text=True, capture_output=True)
    (work / "laws.log").write_text(run.stdout + run.stderr)
    proofs = re.findall(r"certificate independent-probability\n.*?\nend\n", proof_file.read_text(), re.S)
    answers = re.findall(r"^ *\d+\. SOLVED .*?certificate checked: (.+)$", run.stdout, re.M)
    if run.returncode or len(proofs) != len(data) or len(answers) != len(data):
        raise SystemExit(f"Incomplete run for seed {seed}: {len(proofs)}/{len(data)}")
    for i, ((statement, altered, laws, event), proof, answer) in enumerate(zip(data, proofs, answers)):
        if (r"\displaystyle " + statement).encode().hex() not in proof or answer.encode().hex() not in proof:
            raise SystemExit(f"BUG {seed} item {i+1}: statement or result mismatch")
        try:
            evaluate(answer, laws, event, rng, section)
        except (ValueError, KeyError) as error:
            raise SystemExit(f"BUG {seed} item {i+1}: {statement} {error}") from error
        changed = mutate(proof, "source", r"\displaystyle " + altered)
        wrong = answer.replace(r")\right)", r"+1)\right)") if section else answer[:-1] + "+1)"
        shifted = mutate(proof, "answer", wrong)
        for label, blob in (("original", proof), ("operation", changed), ("threshold", shifted)):
            path = work / f"{i}-{label}.ck"
            path.write_text(blob)
            out = subprocess.run([checker, str(path)], text=True, capture_output=True)
            accepted = "Summary: 1 certificates accepted, 0 not." in out.stdout
            if out.returncode < 0 or "Summary:" not in out.stdout or accepted != (label == "original"):
                raise SystemExit(f"BUG {path}: {out.stdout} {out.stderr}")
    print(f"seed {seed}: {len(data)} identities, {len(data)*3} atomic checks, {len(data)*2} alterations refused")


if __name__ == "__main__":
    main()
