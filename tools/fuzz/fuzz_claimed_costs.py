"""Fuzzing differenziale dei costi affermati (capitolo C19.1 di main.c,
\\mathbf{cost} = E e \\mathbf{cost} \\le E).

Uso:
    python3 -I fuzz_claimed_costs.py <mathresearcher> <checker> <seme> <quante> <cartella di lavoro>

Genera programmi con un ciclo contato (i da 0 a n, con passo 1 o 2), un
corpo di assegnamenti con somme e prodotti, a volte dentro un ramo
\\mathbf{if}\\ n > k (un costo a pezzi), e un modello di costo a caso. Il
costo vero lo calcola l'oracolo, un interprete scritto qui che paga le
operazioni come dice INSTRUCTION.md 5.12 (ogni operazione calcolata, := per
lettera assegnata, \\mathbf{if} per test, \\mathbf{while} per test, l'ultimo
compreso, i confronti); dai costi di alcuni n ricava la formula, che il
programma deve dimostrare, e ne scrive anche una sbagliata (un termine
costante o un coefficiente spostato di uno). Non usa nulla del motore.

  - BUG: un costo PROVED che l'oracolo smentisce su qualche n; un FALSE il
    cui ingresso, rieseguito dall'oracolo, dà proprio il costo affermato.
  - SUSPECT: un certificato che checker da solo non accetta; un costo giusto
    che il motore dichiara FALSE senza che l'oracolo lo confermi.
Un costo giusto NOT PROVED non è un errore (l'invariante del contatore si
indovina dalle esecuzioni). I file vanno nella cartella di lavoro.
"""

import os
import random
import re
import subprocess
import sys

OPS = {"+": "+", "*": "\\cdot", ":=": ":=", "<": "<", ">": ">", "while": "\\mathbf{while}", "if": "\\mathbf{if}"}


def cost_of(program, n, model):
    """Il costo dell'esecuzione dal valore n (le altre lettere a 0)."""
    s = {"n": n, "i": 0, "r": 0, "s": 0}
    paid = 0

    def expr(e):
        nonlocal paid
        if e[0] == "num":
            return e[1]
        if e[0] == "var":
            return s[e[1]]
        a, b = expr(e[1]), expr(e[2])
        paid += model[e[0]]
        return a + b if e[0] == "+" else a * b

    def run(block):
        nonlocal paid
        for c in block:
            if c[0] == "assign":
                v = expr(c[2])
                paid += model[":="]
                s[c[1]] = v
            elif c[0] == "if":
                paid += model["if"] + model[">"]
                if s["n"] > c[1]:
                    run(c[2])
            else:
                step = c[1]
                while True:
                    paid += model["while"] + model["<"]
                    if not s["i"] < s["n"]:
                        break
                    run(c[2])
                    v = s["i"] + step
                    paid += model["+"] + model[":="]
                    s["i"] = v
    run(program)
    return paid


def gen(rng):
    k = rng.randint(1, 4)
    step = rng.choice([1, 1, 2])
    body = []
    for _ in range(rng.randint(1, 3)):
        target = rng.choice("rs")
        a = ("var", rng.choice("rsi"))
        b = ("num", rng.randint(1, 3)) if rng.random() < 0.5 else ("var", rng.choice("rsi"))
        body.append(("assign", target, (rng.choice("+*"), a, b)))
    loop = [("assign", "i", ("num", 0)), ("loop", step, body)]
    piecewise = rng.random() < 0.3
    program = [("if", k, loop)] if piecewise else loop
    model = {op: rng.randint(0, 3) for op in OPS}
    model["while"] = max(model["while"], 1)
    return program, model, piecewise, k, step


def tex_expr(e):
    if e[0] == "num":
        return str(e[1])
    if e[0] == "var":
        return e[1]
    return "(" + tex_expr(e[1]) + (" + " if e[0] == "+" else " \\cdot ") + tex_expr(e[2]) + ")"


def tex(block, step):
    out = []
    for c in block:
        if c[0] == "assign":
            out.append("%s := %s" % (c[1], tex_expr(c[2])))
        elif c[0] == "if":
            out.append("\\mathbf{if}\\ n > %d\\ \\mathbf{then}\\ %s\\ \\mathbf{fi}" % (c[1], tex(c[2], step)))
        else:
            body = ";\\ ".join([tex([x], step) for x in c[2]] + ["i := i + %d" % c[1]])
            inv = "n > %d \\land " % PIECE[0] if PIECE[0] is not None else ""
            # Con passo 2 il contatore può superare n di uno.
            out.append("\\mathbf{while}\\ i < n\\ \\mathbf{invariant}\\ %s0 \\le i \\land i \\le n + %d\\ \\mathbf{decreases}\\ n - i\\ \\mathbf{do}\\ %s\\ \\mathbf{od}" % (inv, c[1] - 1, body))
    return ";\\ ".join(out)


PIECE = [None]


def formula(program, model, piecewise, k, step):
    """La formula del costo per n \\ge 0: lineare in \\lceil n / step \\rceil
    nel ramo del ciclo; per step 2 si scrive con n e la parità, quindi qui
    solo step 1 dà una formula lineare in n. Ritorna (testo, funzione)."""
    if step != 1:
        return None
    base = cost_of(program, 0 if not piecewise else k + 1, model)
    slope = cost_of(program, 1 if not piecewise else k + 2, model) - base
    start = 0 if not piecewise else k + 1
    const = base - slope * start
    low = cost_of(program, 0, model)

    def f(n):
        if piecewise and n <= k:
            return low
        return slope * n + const
    text = "%dn + %d" % (slope, const) if const >= 0 else "%dn - %d" % (slope, -const)
    if piecewise:
        text = "\\mathbf{if}\\ n > %d\\ \\mathbf{then}\\ %s\\ \\mathbf{else}\\ %d\\ \\mathbf{fi}" % (k, text, low)
    return text, f


def main():
    if len(sys.argv) != 6:
        print(__doc__)
        return 2
    engine, checker, seed, count, work = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5]
    os.makedirs(work, exist_ok=True)
    rng = random.Random(seed)
    lines, cases = ["\\begin{enumerate}"], []
    while len(cases) < count:
        program, model, piecewise, k, step = gen(rng)
        found = formula(program, model, piecewise, k, step)
        if not found:
            continue
        text, f = found
        if any(cost_of(program, n, model) != f(n) for n in range(0, 15)):
            continue
        wrong = rng.random() < 0.4
        claim = text + (" + 1" if wrong else "")
        PIECE[0] = k if piecewise else None
        entries = ",\\ ".join("\\mathbf{cost}(%s) = %d" % (OPS[op], v) for op, v in model.items())
        item = "\\forall n, i, r, s \\in \\mathbb{Z}\\ %s;\\ \\mathbf{cost} = %s\\ [n \\ge 0]\\ %s\\ [\\mathbf{true}]" % (entries, claim, tex(program, step))
        lines.append("\\item $\\displaystyle " + item + "$")
        cases.append((program, model, f, wrong))
    lines.append("\\end{enumerate}")
    source = os.path.join(work, "costs.tex")
    with open(source, "w") as out:
        out.write("\n".join(lines) + "\n")
    cert = os.path.join(work, "costs.cert")
    result = subprocess.run([engine, "--cs", "--certificates", cert, source], capture_output=True, text=True, timeout=7200)
    verdicts = re.findall(r"^\s*\d+\. (PROVED|FALSE|NOT PROVED|UNSUPPORTED)(.*)$", result.stdout, re.M)
    bugs = suspects = proved = refuted = 0
    for number, ((verdict, rest), (program, model, f, wrong)) in enumerate(zip(verdicts, cases), 1):
        claimed = (lambda n: f(n) + 1) if wrong else f
        if verdict == "PROVED":
            proved += 1
            bad = [n for n in range(0, 25) if cost_of(program, n, model) != claimed(n)]
            if bad:
                bugs += 1
                print("BUG %d: PROVED, but at n = %d the cost is %d, not %d" % (number, bad[0], cost_of(program, bad[0], model), claimed(bad[0])))
        elif verdict == "FALSE":
            refuted += 1
            m = re.search(r"\bn = (-?\d+)", rest)
            n = int(m.group(1)) if m else None
            if n is None or n < 0:
                suspects += 1
                print("SUSPECT %d: FALSE without an input the oracle can read" % number)
            elif cost_of(program, n, model) == claimed(n):
                bugs += 1
                print("BUG %d: FALSE at n = %d, but there the cost is the claimed one" % (number, n))
    if len(verdicts) != len(cases):
        suspects += 1
        print("SUSPECT: %d verdicts for %d requests" % (len(verdicts), len(cases)))
    if os.path.exists(cert) and os.path.getsize(cert):
        check = subprocess.run([checker, cert], capture_output=True, text=True).stdout
        if " 0 not." not in check:
            suspects += 1
            print("SUSPECT: the checker alone does not accept every certificate of the engine")
    print("Summary: %d claims, %d proved, %d false, %d BUG, %d SUSPECT" % (len(cases), proved, refuted, bugs, suspects))
    return 1 if bugs else 0


if __name__ == "__main__":
    sys.exit(main())
