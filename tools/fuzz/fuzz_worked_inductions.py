"""Ricontrolla le spiegazioni delle somme e dei prodotti telescopici.

Uso: python3 -I fuzz_worked_inductions.py MOTORE CHECKER SEME NUMERO CARTELLA

L'oracolo calcola somme e prodotti direttamente con Fraction, senza
usare la formula chiusa. Rilegge le righe aritmetiche del documento
con una grammatica separata e verifica l'invarianza dei certificati.
"""

import ast
from fractions import Fraction
from math import prod
import operator
from pathlib import Path
import random
import re
import subprocess
import sys


def fraction_group(text, start):
    """Estrae un argomento fra graffe e la posizione subito dopo."""
    if text[start] != "{":
        raise ValueError(f"Expected a fraction argument in {text}")
    depth = 1
    for end in range(start + 1, len(text)):
        depth += (text[end] == "{") - (text[end] == "}")
        if not depth:
            return text[start + 1:end], end + 1
    raise ValueError(f"Unclosed fraction argument in {text}")


def rational_tree(formula):
    """Traduce la sola aritmetica LaTeX del documento in un albero Python."""
    text = formula.replace(r"\left", "").replace(r"\right", "")
    text = text.replace(r"\cdot", "*").replace(r"\,", "*")
    while (at := text.rfind(r"\frac")) >= 0:
        numerator, end = fraction_group(text, at + len(r"\frac"))
        denominator, end = fraction_group(text, end)
        text = f"{text[:at]}(({numerator})/({denominator})){text[end:]}"
    return ast.parse(text.strip().replace("^", "**").replace("{", "(").replace("}", ")"), mode="eval").body


OPERATIONS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Pow: operator.pow,
}


def evaluate(tree, variable, value):
    """Valuta soltanto operazioni razionali, senza eseguire codice Python."""
    if isinstance(tree, ast.Constant) and type(tree.value) is int:
        return Fraction(tree.value)
    if isinstance(tree, ast.Name) and tree.id == variable:
        return Fraction(value)
    if isinstance(tree, ast.UnaryOp) and isinstance(tree.op, ast.USub):
        return -evaluate(tree.operand, variable, value)
    if isinstance(tree, ast.BinOp) and type(tree.op) in OPERATIONS:
        left = evaluate(tree.left, variable, value)
        right = evaluate(tree.right, variable, value)
        if isinstance(tree.op, ast.Pow) and right.denominator != 1:
            raise ValueError("The exponent is not an integer")
        return OPERATIONS[type(tree.op)](left, right)
    raise ValueError(f"Unexpected arithmetic expression: {ast.dump(tree)}")


def generate(rng, index):
    """Scrive una telescopia e la variante che sposta la risposta di uno."""
    variable = rng.choice("mnst")
    shift = rng.randrange(0, 7)
    offset = f"k+{shift}" if shift else "k"
    if index % 2:
        big = rf"\prod_{{k=1}}^{{{variable}}}\left(1+\frac{{1}}{{{offset}}}\right)"
        closed = rf"\frac{{{variable}+{shift + 1}}}{{{shift + 1}}}"
        values = lambda n: prod(Fraction(k + shift + 1, k + shift) for k in range(1, n + 1))
    else:
        scale = rng.randrange(1, 8)
        big = rf"\sum_{{k=1}}^{{{variable}}}\frac{{{scale}}}{{({offset})(k+{shift + 1})}}"
        closed = rf"\frac{{{scale}}}{{{shift + 1}}}-\frac{{{scale}}}{{{variable}+{shift + 1}}}"
        values = lambda n: sum(Fraction(scale, (k + shift) * (k + shift + 1)) for k in range(1, n + 1))
    prefix = rf"\forall {variable}\in\mathbb{{N}}\ ({variable}\ge1\implies "
    pair = []
    for perturbation in ("", "+1"):
        claim = closed + perturbation
        comparison = f"{big}={claim}" if rng.randrange(2) else f"{claim}={big}"
        tree = rational_tree(claim)
        true = all(evaluate(tree, variable, n) == values(n) for n in (1, 2, 6, 11))
        pair.append((prefix + comparison + ")", variable, values, true))
    return pair


def invoke(command, log):
    """Conserva i log e distingue un verdetto negativo da un errore."""
    result = subprocess.run(command, capture_output=True, text=True, timeout=300)
    log.write_text(result.stdout + result.stderr, encoding="utf-8")
    if result.returncode not in (0, 1) or "Sanitizer" in result.stderr or "runtime error:" in result.stderr:
        raise RuntimeError(f"Process failed. See {log}")
    return result.stdout


def run(engine, checker, seed, total, folder):
    """Controlla verdetti, righe della spiegazione e certificati autonomi."""
    folder.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)
    cases = [case for i in range(total) for case in generate(rng, i)]
    source = folder / "statements.tex"
    items = "".join(f"\\item $\\displaystyle {item}$\n" for item, *_ in cases)
    source.write_text("\\begin{enumerate}\n" + items + "\\end{enumerate}\n", encoding="utf-8")
    for mode in ("plain-proofs", "proofs", "full-proofs"):
        invoke([engine, f"--{mode}", folder / f"{mode}.tex", "--certificates", folder / f"{mode}.cert", source],
               folder / f"{mode}.log")
    reports = [
        re.findall(r"^\s*\d+\. (.+)$", (folder / f"{mode}.log").read_text(encoding="utf-8"), re.M)
        for mode in ("plain-proofs", "proofs", "full-proofs")
    ]
    assert reports[0] == reports[1] == reports[2], "BUG: changing the display changed a verdict"
    assert len(reports[0]) == len(cases), "BUG: missing verdicts"
    certificates = [(folder / f"{mode}.cert").read_bytes() for mode in ("plain-proofs", "proofs", "full-proofs")]
    assert certificates[0] == certificates[1] == certificates[2], "BUG: changing the display changed a certificate"
    replay = invoke([checker, folder / "proofs.cert"], folder / "replay.log")
    replayed = re.findall(r"^\s*\d+\. (ACCEPTED|REJECTED|CANNOT CHECK)", replay, re.M)
    assert len(replayed) >= total and set(replayed) == {"ACCEPTED"}, "BUG: an emitted certificate did not replay"

    plain = (folder / "plain-proofs.tex").read_text(encoding="utf-8")
    assert r"\textbf{Worked solution.}" not in plain, "BUG: plain mode emitted a worked solution"
    sample_checks = 0
    for mode in ("proofs", "full-proofs"):
        document = (folder / f"{mode}.tex").read_text(encoding="utf-8")
        entries = re.split(r"^\\item \$\\displaystyle ", document, flags=re.M)[1:]
        assert len(entries) == len(cases), "BUG: incomplete document"
        for i, ((_, variable, value, true), verdict, entry) in enumerate(zip(cases, reports[0], entries), 1):
            assert verdict.startswith("PROVED" if true else "FALSE"), f"BUG: unexpected verdict in item {i}: {verdict}"
            steps = re.findall(r"^ =\{\} & (.*?) && \\text\{\((.*?)\)\}", entry, re.M)
            if not true:
                assert not steps, f"BUG: a refuted item has an induction chain in item {i}"
                continue
            assert any(reason.startswith("rewrite the fraction") for _, reason in steps), f"GAP: missing rational rewrite in item {i}"
            for formula, reason in steps:
                if reason.startswith("split off"):
                    continue
                tree = rational_tree(formula)
                for n in (1, 3, 10, 23):
                    assert evaluate(tree, variable, n) == value(n + 1), f"BUG: bad line in {mode} item {i}: {formula}"
                    sample_checks += 1
    print(f"Seed {seed}: {len(cases)} unchanged verdicts, {sample_checks} exact display checks, {total} certified worked inductions")


if __name__ == "__main__":
    engine, checker, seed, total, output = sys.argv[1:]
    run(Path(engine).resolve(), Path(checker).resolve(), int(seed), int(total), Path(output).resolve())
