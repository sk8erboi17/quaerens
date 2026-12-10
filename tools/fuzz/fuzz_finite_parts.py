"""Fuzzing differenziale degli enunciati sulle parti di un insieme a meno di finitezza.

Uso: python3 -I fuzz_finite_parts.py <eseguibile> <seme> <quanti> <cartella di lavoro> [<checker>]

Genera enunciati a caso nella notazione della sezione 5.25 di INSTRUCTION.md
(capitolo 72 di main.c): uno o due insiemi liberi, S e T, uno o due
quantificatori su parti X, Y di S, e una combinazione di atomi |E| < \\infty,
|E| = \\infty, E \\subseteq F, E = F, E \\neq \\emptyset, con E fatte di
lettere, \\emptyset, \\cup, \\cap, \\setminus; a volte un'ipotesi |S| =
\\infty o |S| < \\infty. Li confronta con un oracolo scritto qui, che non
chiama mai il programma e non conta le regioni.

L'oracolo calcola davvero, in un modello concreto: gli oggetti sono i numeri
naturali, un insieme è un sottoinsieme di {0, ..., 4} unito a una coda
periodica di periodo 2 da 5 in poi (nessuna coda, i pari, i dispari o
tutti): un insieme è finito se non ha coda. Le unioni, le intersezioni e le
differenze di tali insiemi sono ancora tali, e si calcolano con le maschere.
Le lettere libere prendono alcuni insiemi del modello, di ogni specie (vuoto,
finito di varie grandezze, infinito, infinito e coinfinito); ogni
quantificatore percorre tutti i sottoinsiemi del modello contenuti nel suo
limite.

Gli insiemi del modello sono insiemi veri: un controesempio a un enunciato
che ha solo "per ogni" (anche dentro una negazione di "esiste") è certo.
Non è certo il contrario: un "esiste" che nel modello non trova un
testimone potrebbe trovarlo fuori, e un enunciato vero nel modello potrebbe
non esserlo per insiemi che il modello non ha.

BUG: dimostrato un enunciato con soli "per ogni" per cui l'oracolo ha un
controesempio, o una risposta mancante.
SUSPECT: un verdetto che l'oracolo contraddice in un caso non certo, un
verdetto senza il certificato controllato, o un certificato che il
verificatore, rileggendo il file, non accetta.
NOTE: un enunciato non deciso.
"""
import itertools
import os
import random
import re
import subprocess
import sys

MR, SEED, COUNT, WORK = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
CHECKER = sys.argv[5] if len(sys.argv) > 5 else None
rnd = random.Random(SEED)
PREFIX = 5          # gli oggetti 0..4, uno per bit della maschera finita
FULL = ((1 << PREFIX) - 1, 3)

# Un insieme del modello: (maschera dei primi PREFIX oggetti, coda), con coda
# un bit per i pari e uno per i dispari da PREFIX in poi.


def union(a, b):
    return (a[0] | b[0], a[1] | b[1])


def inter(a, b):
    return (a[0] & b[0], a[1] & b[1])


def minus(a, b):
    return (a[0] & ~b[0], a[1] & ~b[1])


def subsets_of(b):
    """Tutti gli insiemi del modello contenuti in b."""
    ps = [p for p in range(1 << PREFIX) if p & ~b[0] == 0]
    ts = [t for t in range(4) if t & ~b[1] == 0]
    return [(p, t) for p in ps for t in ts]


# Le lettere libere: insiemi di ogni specie.
SAMPLES = [(0, 0), (1, 0), (3, 0), (7, 0), (31, 0), (0, 1), (1, 1), (31, 3), (0, 3), (5, 2)]


# Le espressioni: ("L", nome), ("0",), ("cup"|"cap"|"minus", e, f).

def expr(letters, depth=0):
    if depth >= 2 or rnd.random() < 0.4:
        return ("0",) if rnd.random() < 0.06 else ("L", rnd.choice(letters))
    return (rnd.choice(["cup", "cap", "minus"]), expr(letters, depth + 1), expr(letters, depth + 1))


def ev(e, env):
    if e[0] == "L":
        return env[e[1]]
    if e[0] == "0":
        return (0, 0)
    a, b = ev(e[1], env), ev(e[2], env)
    return union(a, b) if e[0] == "cup" else inter(a, b) if e[0] == "cap" else minus(a, b)


def etex(e):
    if e[0] == "L":
        return e[1]
    if e[0] == "0":
        return "\\emptyset"
    op = {"cup": "\\cup", "cap": "\\cap", "minus": "\\setminus"}[e[0]]
    return "(%s %s %s)" % (etex(e[1]), op, etex(e[2]))


# Le formule: ("fin", e), ("inf", e), ("sub", e, f), ("eq", e, f), ("ne0", e),
# ("not", f), ("and"|"or"|"imp", f, g), ("all"|"ex", X, limite, f).

def atom(letters):
    k = rnd.choice(["fin", "fin", "inf", "sub", "eq", "ne0"])
    if k in ("fin", "inf", "ne0"):
        return (k, expr(letters))
    return (k, expr(letters), expr(letters))


def holds(f, env):
    k = f[0]
    if k == "fin":
        return ev(f[1], env)[1] == 0
    if k == "inf":
        return ev(f[1], env)[1] != 0
    if k == "ne0":
        return ev(f[1], env) != (0, 0)
    if k == "sub":
        return minus(ev(f[1], env), ev(f[2], env)) == (0, 0)
    if k == "eq":
        return ev(f[1], env) == ev(f[2], env)
    if k == "not":
        return not holds(f[1], env)
    if k == "and":
        return holds(f[1], env) and holds(f[2], env)
    if k == "or":
        return holds(f[1], env) or holds(f[2], env)
    if k == "imp":
        return not holds(f[1], env) or holds(f[2], env)
    if k in ("all", "ex"):
        found = k == "all"
        for x in subsets_of(ev(f[2], env)):
            env2 = dict(env)
            env2[f[1]] = x
            r = holds(f[3], env2)
            if k == "all" and not r:
                return False
            if k == "ex" and r:
                return True
        return found
    raise ValueError(k)


def ftex(f):
    k = f[0]
    if k == "fin":
        return "|%s| < \\infty" % etex(f[1])
    if k == "inf":
        return "|%s| = \\infty" % etex(f[1])
    if k == "ne0":
        return "%s \\neq \\emptyset" % etex(f[1])
    if k == "sub":
        return "%s \\subseteq %s" % (etex(f[1]), etex(f[2]))
    if k == "eq":
        return "%s = %s" % (etex(f[1]), etex(f[2]))
    if k == "not":
        return "\\lnot %s" % ftex(f[1])
    if k in ("and", "or", "imp"):
        op = {"and": "\\land", "or": "\\lor", "imp": "\\implies"}[k]
        return "(%s %s %s)" % (ftex(f[1]), op, ftex(f[2]))
    q = "\\forall" if k == "all" else "\\exists"
    return "%s %s \\subseteq %s\\ %s" % (q, f[1], etex(f[2]), ftex(f[3]))


def universal_only(f, positive=True):
    """1 se ogni quantificatore di f è un "per ogni" (o un "esiste" negato)."""
    k = f[0]
    if k == "not":
        return universal_only(f[1], not positive)
    if k in ("and", "or"):
        return universal_only(f[1], positive) and universal_only(f[2], positive)
    if k == "imp":
        return universal_only(f[1], not positive) and universal_only(f[2], positive)
    if k in ("all", "ex"):
        return ((k == "all") == positive) and universal_only(f[3], positive)
    return True


def one_case():
    free = ["S"] if rnd.random() < 0.7 else ["S", "T"]
    bound = ["X"] if rnd.random() < 0.5 else ["X", "Y"]
    letters = free + bound
    # Almeno un atomo di finitezza: senza, l'enunciato è del capitolo 15.
    body = (rnd.choice(["fin", "inf"]), expr(letters))
    if rnd.random() < 0.5:
        body = (rnd.choice(["or", "and"]), atom(letters), (rnd.choice(["fin", "inf"]), expr(letters)))
    if rnd.random() < 0.7:
        body = ("imp", atom(letters) if rnd.random() < 0.6 else ("or", atom(letters), atom(letters)), body)
    if rnd.random() < 0.3:
        body = ("and", body, atom(letters))
    f = body
    for x in reversed(bound):
        f = ("all" if rnd.random() < 0.75 else "ex", x, ("L", "S"), f)
    if rnd.random() < 0.5:
        f = ("imp", ("inf", ("L", "S")) if rnd.random() < 0.6 else ("fin", ("L", "S")), f)
    if rnd.random() < 0.1:
        f = ("not", f)
    counterexample = None
    for values in itertools.product(SAMPLES, repeat=len(free)):
        env = dict(zip(free, values))
        if not holds(f, env):
            counterexample = ", ".join("%s = %s" % (n, v) for n, v in env.items())
            break
    return ftex(f), counterexample, universal_only(f)


def main():
    cases = [one_case() for _ in range(COUNT)]
    path = os.path.join(WORK, "fuzz_finite_parts_%d.tex" % SEED)
    with open(path, "w", encoding="utf-8") as out:
        out.write("\\begin{enumerate}\n")
        for text, _, _ in cases:
            out.write("\\item $\\displaystyle %s$\n" % text)
        out.write("\\end{enumerate}\n")
    certificates = os.path.join(WORK, "fuzz_finite_parts_%d.cert" % SEED)
    run = subprocess.run([MR, "--certificates", certificates, path], capture_output=True, text=True, timeout=3600)
    lines = [l for l in run.stdout.splitlines() if re.match(r"\s*\d+\. ", l)]
    if len(lines) != len(cases) or run.returncode not in (0, 1):
        print("BUG: the program answered %d of %d statements (exit %d)\n%s" % (len(lines), len(cases), run.returncode, run.stderr[-2000:]))
        return
    tally = {}
    for number, ((text, counterexample, certain), line) in enumerate(zip(cases, lines), 1):
        answer = line.split(". ", 1)[1]
        verdict = "P" if answer.startswith("PROVED") else "R" if answer.startswith("FALSE") else "N" if answer.startswith("NOT PROVED") else "U"
        truth = "false" if counterexample else "true?"
        tally[(truth, verdict)] = tally.get((truth, verdict), 0) + 1
        if verdict == "P" and counterexample:
            print("%s %d: proved, but the oracle has a counterexample (%s)\n      %s" % ("BUG" if certain else "SUSPECT", number, counterexample, text))
        elif verdict == "R" and not counterexample:
            print("SUSPECT %d: refuted, and the oracle has no counterexample: %s\n      %s" % (number, answer[:200], text))
        elif verdict in ("P", "R") and "certificate checked" not in answer:
            print("SUSPECT %d: a verdict without a checked certificate: %s\n      %s" % (number, answer[:100], text))
        elif verdict in ("N", "U"):
            print("NOTE %d: %s\n      %s" % (number, answer[:120], text))
    print("seed %d:" % SEED, ", ".join("%s %s=%d" % (k[0], k[1], v) for k, v in sorted(tally.items())))
    if CHECKER and os.path.exists(certificates):
        run = subprocess.run([CHECKER, certificates], capture_output=True, text=True, timeout=3600)
        answers = [l for l in run.stdout.splitlines() if re.match(r"\s*\d+\. ", l)]
        rejected = [l for l in answers if "ACCEPTED" not in l]
        for line in rejected:
            print("SUSPECT: the checker, reading the file again, does not accept: %s" % line[:160])
        print("seed %d: %d certificates read again by the checker, %d not accepted" % (SEED, len(answers), len(rejected)))


main()
