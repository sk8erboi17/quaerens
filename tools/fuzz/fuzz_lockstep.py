"""Fuzzing differenziale dell'equivalenza in passo (paragrafo C19.2 di main.c,
la richiesta \\mathbf{equivalent}).

Uso:
    python3 -I fuzz_lockstep.py <mathresearcher> <checker> <seme> <quante> <cartella di lavoro>

Genera coppie di programmi con un ciclo ciascuno: un programma S a caso
(un contatore i da 0 a n, lettere r, s, y aggiornate con somme, prodotti
per numeri e resti per numeri) e una sua variante T, costruita in uno di
questi modi:
  - equivalenti: la riduzione di forza di y := a i + b (y portato da un giro
    all'altro), due assegnamenti indipendenti scambiati, gli operandi di
    una somma o di un prodotto scambiati, un'espressione messa in una
    lettera temporanea;
  - non equivalenti: un numero cambiato, la guardia i \\le n al posto di
    i < n, due assegnamenti dipendenti scambiati.
Scrive le richieste

    \\forall n, i, r, s, y, t \\in \\mathbb{Z}\\ \\mathbf{equivalent}\\ T\\ \\mathbf{observing}\\ r, s\\ \\{\\mathbf{true}\\}\\ S\\ \\{\\mathbf{true}\\}

le fa decidere a mathresearcher --cs con --certificates, e controlla i
certificati con checker da solo.

L'oracolo è un interprete scritto qui, con gli interi di Python e la
semantica del nucleo (quoziente e resto euclidei): esegue S e T, gli
alberi generati e non il testo letto dal motore, da molti ingressi, e
confronta le lettere osservate. Non usa nulla del motore né del
verificatore.

  - BUG: una coppia PROVED dove l'oracolo trova un ingresso con uscite
    diverse; oppure una coppia FALSE il cui ingresso, rieseguito
    dall'oracolo, dà le stesse uscite (un FALSE deve venire da
    un'esecuzione vera).
  - SUSPECT: un certificato del motore che checker da solo non accetta, o
    un verdetto che l'oracolo non riesce a ricontrollare (esecuzioni troppo
    lunghe).
Una coppia equivalente NOT PROVED non è un errore: il prodotto in passo è
incompleto (i cicli possono non andare in passo, o l'invariante trovato non
bastare). Il riassunto conta le une e le altre. I file vanno nella cartella
di lavoro, mai nel repository.
"""

import os
import random
import re
import subprocess
import sys

LETTERS = "nirsyt"


class Fail(Exception):
    pass


class OutOfSteps(Exception):
    pass


# --- L'interprete ------------------------------------------------------------
# Espressioni: ("num", v), ("var", x), (op, a, b) con op in + - * mod.
# Condizioni: (rel, a, b). Comandi: ("assign", x, e), ("while", c, [cmd]).

def value(e, s):
    k = e[0]
    if k == "num":
        return e[1]
    if k == "var":
        return s[e[1]]
    a, b = value(e[1], s), value(e[2], s)
    if k == "+":
        return a + b
    if k == "-":
        return a - b
    if k == "*":
        return a * b
    if k == "mod":
        if b == 0:
            raise Fail()
        return a % abs(b)
    raise ValueError(k)


def holds(c, s):
    a, b = value(c[1], s), value(c[2], s)
    return {"<": a < b, "<=": a <= b}[c[0]]


def execute(block, s, steps):
    for c in block:
        steps[0] -= 1
        if steps[0] < 0:
            raise OutOfSteps()
        if c[0] == "assign":
            s[c[1]] = value(c[2], s)
        else:
            while holds(c[1], s):
                execute(c[2], s, steps)


def outcome(block, state, observed):
    s = dict(state)
    try:
        execute(block, s, [20000])
    except Fail:
        return ("fail",)
    except OutOfSteps:
        return None
    return ("end",) + tuple(s[x] for x in observed)


# --- Il generatore -------------------------------------------------------------

def num(v):
    return ("num", v)


def var(x):
    return ("var", x)


def gen_pair(rng):
    """S e T, se T è equivalente per costruzione, e il tipo di variante."""
    a, b, m = rng.randint(1, 4), rng.randint(0, 3), rng.randint(2, 7)
    affine = ("+", ("*", num(a), var("i")), num(b))
    kind = rng.choice(["strength", "swap", "commute", "temporary", "constant", "guard", "dependent"])
    # Il corpo di S: y := a i + b; r := r + y; s := (s + i) mod m; i := i + 1.
    body = [("assign", "y", affine), ("assign", "r", ("+", var("r"), var("y"))), ("assign", "s", ("mod", ("+", var("s"), var("i")), num(m))),
            ("assign", "i", ("+", var("i"), num(1)))]
    start = [("assign", "i", num(0)), ("assign", "r", num(rng.randint(0, 2))), ("assign", "s", num(0))]
    S = start + [("while", ("<", var("i"), var("n")), body)]
    if kind == "strength":
        # y portato da un giro all'altro: y := b prima, y := y + a dopo i.
        tbody = [("assign", "r", ("+", var("r"), var("y"))), ("assign", "s", ("mod", ("+", var("s"), var("i")), num(m))),
                 ("assign", "i", ("+", var("i"), num(1))), ("assign", "y", ("+", var("y"), num(a)))]
        return S, start + [("assign", "y", num(b)), ("while", ("<", var("i"), var("n")), tbody)], True, kind
    if kind == "swap":
        # r e s non dipendono l'uno dall'altro: si scambiano.
        tbody = [body[0], body[2], body[1], body[3]]
        return S, start + [("while", ("<", var("i"), var("n")), tbody)], True, kind
    if kind == "commute":
        tbody = [("assign", "y", ("+", num(b), ("*", var("i"), num(a)))), ("assign", "r", ("+", var("y"), var("r"))),
                 ("assign", "s", ("mod", ("+", var("i"), var("s")), num(m))), body[3]]
        return S, start + [("while", ("<", var("i"), var("n")), tbody)], True, kind
    if kind == "temporary":
        tbody = [body[0], ("assign", "t", ("+", var("s"), var("i"))), ("assign", "r", ("+", var("r"), var("y"))), ("assign", "s", ("mod", var("t"), num(m))),
                 body[3]]
        return S, start + [("while", ("<", var("i"), var("n")), tbody)], True, kind
    if kind == "constant":
        tbody = [("assign", "y", ("+", ("*", num(a), var("i")), num(b + 1)))] + body[1:]
        return S, start + [("while", ("<", var("i"), var("n")), tbody)], False, kind
    if kind == "guard":
        return S, start + [("while", ("<=", var("i"), var("n")), body)], False, kind
    # Dipendenti: r si somma prima che y sia calcolato.
    tbody = [body[1], body[0], body[2], body[3]]
    return S, start + [("while", ("<", var("i"), var("n")), tbody)], False, kind


# --- La scrittura in LaTeX -------------------------------------------------------

def tex_expr(e):
    if e[0] == "num":
        return str(e[1])
    if e[0] == "var":
        return e[1]
    ops = {"+": " + ", "-": " - ", "*": " \\cdot ", "mod": " \\bmod "}
    return "(" + tex_expr(e[1]) + ops[e[0]] + tex_expr(e[2]) + ")"


def tex_block(b):
    out = []
    for c in b:
        if c[0] == "assign":
            out.append("%s := %s" % (c[1], tex_expr(c[2])))
        else:
            rel = {"<": "<", "<=": "\\le"}[c[1][0]]
            out.append("\\mathbf{while}\\ %s %s %s\\ \\mathbf{do}\\ %s\\ \\mathbf{od}" % (tex_expr(c[1][1]), rel, tex_expr(c[1][2]), tex_block(c[2])))
    return ";\\ ".join(out)


# --- Il confronto ---------------------------------------------------------------

def differs(S, T, observed, rng, count=400):
    unknown = 0
    for _ in range(count):
        state = {x: rng.randint(-3, 9) for x in LETTERS}
        a, b = outcome(S, state, observed), outcome(T, state, observed)
        if a is None or b is None:
            unknown += 1
            continue
        if a != b:
            return state
    return None


def read_input(text):
    """L'ingresso di un FALSE: "n = 2, i = 0, r = 0"."""
    state = {x: 0 for x in LETTERS}
    for name, v in re.findall(r"([a-z]) = (-?\d+)", text):
        state[name] = int(v)
    return state


def main():
    if len(sys.argv) != 6:
        print(__doc__)
        return 2
    engine, checker, seed, count, work = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5]
    os.makedirs(work, exist_ok=True)
    rng = random.Random(seed)
    cases, lines = [], ["\\begin{enumerate}"]
    for _ in range(count):
        S, T, equivalent, kind = gen_pair(rng)
        observed = sorted(rng.sample("rs", rng.randint(1, 2)))
        item = "\\forall n, i, r, s, y, t \\in \\mathbb{Z}\\ \\mathbf{equivalent}\\ %s\\ \\mathbf{observing}\\ %s\\ \\{\\mathbf{true}\\}\\ %s\\ \\{\\mathbf{true}\\}" % (
            tex_block(T), ", ".join(observed), tex_block(S))
        lines.append("\\item $\\displaystyle " + item + "$")
        cases.append((S, T, equivalent, kind, observed))
    lines.append("\\end{enumerate}")
    source = os.path.join(work, "lockstep.tex")
    with open(source, "w") as f:
        f.write("\n".join(lines) + "\n")
    cert_path = os.path.join(work, "lockstep.cert")
    result = subprocess.run([engine, "--cs", "--certificates", cert_path, source], capture_output=True, text=True, timeout=7200)
    verdicts = re.findall(r"^\s*\d+\. (PROVED|FALSE|NOT PROVED|UNSUPPORTED)(.*)$", result.stdout, re.M)
    bugs = suspects = proved = refuted = missed = 0
    for number, ((verdict, rest), (S, T, equivalent, kind, observed)) in enumerate(zip(verdicts, cases), 1):
        if verdict == "PROVED":
            proved += 1
            found = differs(S, T, observed, rng)
            if found:
                bugs += 1
                print("BUG %d: PROVED (%s), but from %s the outputs differ" % (number, kind, found))
        elif verdict == "FALSE":
            refuted += 1
            state = read_input(rest)
            a, b = outcome(S, state, observed), outcome(T, state, observed)
            if a is None or b is None:
                suspects += 1
                print("SUSPECT %d: FALSE (%s) at an input the oracle cannot run to the end" % (number, kind))
            elif a == b:
                bugs += 1
                print("BUG %d: FALSE (%s), but at %s the two programs agree" % (number, kind, state))
        elif equivalent:
            missed += 1
    if len(verdicts) != len(cases):
        suspects += 1
        print("SUSPECT: %d verdicts for %d requests" % (len(verdicts), len(cases)))
    if os.path.exists(cert_path) and os.path.getsize(cert_path):
        check = subprocess.run([checker, cert_path], capture_output=True, text=True).stdout
        if " 0 not." not in check:
            suspects += 1
            print("SUSPECT: the checker alone does not accept every certificate of the engine")
    print("Summary: %d pairs, %d proved, %d false, %d equivalent pairs not proved, %d BUG, %d SUSPECT" % (len(cases), proved, refuted, missed, bugs, suspects))
    return 1 if bugs else 0


if __name__ == "__main__":
    sys.exit(main())
