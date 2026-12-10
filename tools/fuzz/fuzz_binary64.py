"""Fuzzing differenziale della valutazione binary64 con i valori non finiti
(capitolo C54 di main.c, \\mathbf{machine}\\ \\operatorname{binary64}\\
\\mathbf{evaluate}; capitolo 218 di checker.c).

Uso:
    python3 -I fuzz_binary64.py <mathresearcher> <checker> <seme> <quante> <cartella di lavoro>

Genera espressioni chiuse con numeri decimali, potenze di 2 vicine al
trabocco e ai subnormali, -0.0, \\infty, \\operatorname{NaN}, +, -, \\cdot, /
e confronti, e le fa valutare a mathresearcher --cs con --certificates.

L'oracolo sono i float di Python, che sono binary64 con l'arrotondamento al
più vicino (pari nei pareggi) su ogni macchina che Python supporta: i numeri
scritti si convertono dal loro valore esatto (Fraction), che Python
arrotonda correttamente; la divisione per zero, che Python segnala con
un'eccezione, si calcola qui con le regole dello standard. Non usa nulla del
motore né del verificatore.

  - BUG: un valore SOLVED diverso da quello dell'oracolo (due NaN sono
    uguali); un certificato alterato (un bit cambiato in un nodo) che
    checker accetta.
  - SUSPECT: un'espressione non decisa, o un certificato del motore che
    checker da solo non accetta.
I file vanno nella cartella di lavoro.
"""

import math
import os
import random
import re
import struct
import subprocess
import sys
from fractions import Fraction


def bits(x):
    return struct.pack(">d", x).hex()


def div(a, b):
    if b == 0.0:
        if a == 0.0 or math.isnan(a):
            return float("nan")
        return math.copysign(float("inf"), math.copysign(1.0, a) * math.copysign(1.0, b))
    return a / b


def gen(rng, depth=0):
    """(testo, valore) di un'espressione a caso."""
    if depth > 2 or rng.random() < 0.35:
        kind = rng.choice(["dec", "dec", "int", "pow", "inf", "nan", "zero"])
        if kind == "dec":
            whole, frac = rng.randint(0, 9), rng.randint(0, 999)
            text = "%d.%03d" % (whole, frac)
            return text, float(Fraction(whole) + Fraction(frac, 1000))
        if kind == "int":
            v = rng.randint(0, 12)
            return str(v), float(v)
        if kind == "pow":
            e = rng.choice([1023, 1022, -1022, -1074, -1073, 52, 53, 1000])
            v = Fraction(2) ** e
            return "2^{%d}" % e, float(v) if e <= 1023 else float("inf")
        if kind == "inf":
            return "\\infty", float("inf")
        if kind == "nan":
            return "\\operatorname{NaN}", float("nan")
        return "0.0", 0.0
    op = rng.choice(["+", "-", "*", "/", "neg"])
    a_text, a = gen(rng, depth + 1)
    if op == "neg":
        return "(-%s)" % a_text, -a
    b_text, b = gen(rng, depth + 1)
    if op == "+":
        return "(%s + %s)" % (a_text, b_text), a + b
    if op == "-":
        return "(%s - %s)" % (a_text, b_text), a - b
    if op == "*":
        return "(%s \\cdot %s)" % (a_text, b_text), a * b
    return "\\frac{%s}{%s}" % (a_text, b_text), div(a, b)


def compare(rel, a, b):
    return {"=": a == b, "\\ne": a != b, "<": a < b, "\\le": a <= b, ">": a > b, "\\ge": a >= b}[rel]


def main():
    if len(sys.argv) != 6:
        print(__doc__)
        return 2
    engine, checker, seed, count, work = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5]
    os.makedirs(work, exist_ok=True)
    rng = random.Random(seed)
    lines, cases = ["\\begin{enumerate}"], []
    for _ in range(count):
        text, value = gen(rng)
        if rng.random() < 0.3:
            other, w = gen(rng)
            rel = rng.choice(["=", "\\ne", "<", "\\le", ">", "\\ge"])
            lines.append("\\item $\\displaystyle \\mathbf{machine}\\ \\operatorname{binary64}\\ \\mathbf{evaluate}\\ %s %s %s$" % (text, rel, other))
            cases.append(("compare", compare(rel, value, w)))
        else:
            lines.append("\\item $\\displaystyle \\mathbf{machine}\\ \\operatorname{binary64}\\ \\mathbf{evaluate}\\ %s$" % text)
            cases.append(("value", value))
    lines.append("\\end{enumerate}")
    source = os.path.join(work, "binary64.tex")
    with open(source, "w") as f:
        f.write("\n".join(lines) + "\n")
    cert = os.path.join(work, "binary64.cert")
    result = subprocess.run([engine, "--cs", "--certificates", cert, source], capture_output=True, text=True, timeout=3600)
    verdicts = re.findall(r"^\s*\d+\. (SOLVED|NOT PROVED|UNSUPPORTED): (.*)$", result.stdout, re.M)
    bugs = suspects = 0
    for number, ((verdict, rest), (kind, expected)) in enumerate(zip(verdicts, cases), 1):
        if verdict != "SOLVED":
            suspects += 1
            print("SUSPECT %d: %s %s" % (number, verdict, rest[:120]))
            continue
        if kind == "compare":
            got = rest.startswith("$\\mathbf{true}$")
            if got != expected:
                bugs += 1
                print("BUG %d: the comparison is %s, the oracle says %s" % (number, got, expected))
            continue
        m = re.search(r"bits ([0-9a-f]{16})", rest)
        if not m:
            suspects += 1
            print("SUSPECT %d: no bits in the answer" % number)
            continue
        got = struct.unpack(">d", bytes.fromhex(m.group(1)))[0]
        if not (math.isnan(got) and math.isnan(expected)) and bits(got) != bits(expected):
            bugs += 1
            print("BUG %d: bits %s, the oracle gives %s" % (number, m.group(1), bits(expected)))
    if len(verdicts) != len(cases):
        suspects += 1
        print("SUSPECT: %d verdicts for %d requests" % (len(verdicts), len(cases)))
    forged = 0
    if os.path.exists(cert) and os.path.getsize(cert):
        text = open(cert).read()
        check = subprocess.run([checker, cert], capture_output=True, text=True).stdout
        if " 0 not." not in check:
            suspects += 1
            print("SUSPECT: the checker alone does not accept every certificate of the engine")
        # Certificati alterati: un bit cambiato in un nodo a caso.
        for block in text.split("certificate binary64-evaluation")[1:]:
            nodes = list(re.finditer(r"^(node \d+ .* )([0-9a-f]{16})$", block, re.M))
            if not nodes:
                continue
            m = rng.choice(nodes)
            value = int(m.group(2), 16) ^ (1 << rng.choice([0, 1, 51, 52, 62, 63]))
            altered = block[:m.start(2)] + "%016x" % value + block[m.end(2):]
            path = os.path.join(work, "forged.cert")
            with open(path, "w") as f:
                f.write("certificate binary64-evaluation" + altered)
            answer = subprocess.run([checker, path], capture_output=True, text=True).stdout
            forged += 1
            # Due NaN diversi sono lo stesso valore per lo standard, ma il
            # certificato scrive sempre il NaN silenzioso: anche un altro NaN
            # va respinto.
            if "ACCEPTED" in answer:
                bugs += 1
                print("BUG: an altered binary64 certificate is accepted: node %s" % m.group(1).strip())
    print("Summary: %d expressions, %d forged certificates tried, %d BUG, %d SUSPECT" % (len(cases), forged, bugs, suspects))
    return 1 if bugs else 0


if __name__ == "__main__":
    sys.exit(main())
