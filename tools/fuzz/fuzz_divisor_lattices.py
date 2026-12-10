"""Fuzzing differenziale degli enunciati sul reticolo dei divisori positivi.

Uso: python3 -I fuzz_divisor_lattices.py <eseguibile> <seme> <quanti> <cartella di lavoro> [<checker>]

Genera enunciati a caso nella notazione della sezione 5.25 di INSTRUCTION.md
(lettere su N, termini fatti di lettere, del numero 1, di \\gcd e di
\\operatorname{lcm}; atomi a \\mid b e a = b; implicazioni con ipotesi
fatte di atomi, equivalenze tra congiunzioni di atomi, e "esiste m" seguito
dalla caratterizzazione di un estremo inferiore o superiore) e li confronta
con un oracolo scritto qui, che non chiama mai il programma.

L'oracolo calcola con gli interi esatti, senza le valutazioni p-adiche della
regola 18p-70: le lettere esterne percorrono una finestra di interi
positivi; ogni "esiste m" e ogni "per ogni w" interno comincia con un atomo
m | T, o con un'ipotesi w | T, e percorre tutti i divisori del valore di T,
che sono finiti: dentro la finestra il conto è esatto. Un controesempio
trovato dice che l'enunciato è falso, sempre; se non ne trova, l'enunciato
vale nella finestra, non per forza ovunque.

BUG: dimostrato un enunciato per cui l'oracolo ha un controesempio, o una
risposta mancante.
SUSPECT: dichiarato falso un enunciato senza controesempio nella finestra
dell'oracolo, un verdetto senza il certificato controllato, o un
certificato che il verificatore, rileggendo il file, non accetta.
NOTE: un enunciato non deciso (NOT PROVED o UNSUPPORTED).
"""
import itertools
import os
import random
import re
import subprocess
import sys
from math import gcd

MR, SEED, COUNT, WORK = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
CHECKER = sys.argv[5] if len(sys.argv) > 5 else None
rnd = random.Random(SEED)
WINDOW = [1, 2, 3, 4, 6, 8, 9, 12, 18]


# I termini: ("var", x), ("one",), ("gcd", s, t), ("lcm", s, t).

def term(letters, depth=0):
    r = rnd.random()
    if depth >= 2 or r < 0.35:
        return ("one",) if rnd.random() < 0.08 else ("var", rnd.choice(letters))
    return (rnd.choice(["gcd", "lcm"]), term(letters, depth + 1), term(letters, depth + 1))


def value(t, env):
    if t[0] == "one":
        return 1
    if t[0] == "var":
        return env[t[1]]
    a, b = value(t[1], env), value(t[2], env)
    g = gcd(a, b)
    return g if t[0] == "gcd" else a // g * b


def term_tex(t):
    if t[0] == "one":
        return "1"
    if t[0] == "var":
        return t[1]
    name = "\\gcd" if t[0] == "gcd" else "\\operatorname{lcm}"
    return "%s(%s, %s)" % (name, term_tex(t[1]), term_tex(t[2]))


def divisors(n):
    return [d for d in range(1, n + 1) if n % d == 0]


# Le formule: ("div", s, t), ("eq", s, t), ("and", f, g), ("imp", [atomi], f),
# ("iff", [atomi], [atomi]), ("ex", m, T, f): esiste m che divide T con f,
# ("all", w, T, [atomi], f): per ogni w che divide T, con le ipotesi, f.

def atom(letters):
    kind = "div" if rnd.random() < 0.6 else "eq"
    return (kind, term(letters), term(letters))


def holds(f, env):
    k = f[0]
    if k == "div":
        return value(f[2], env) % value(f[1], env) == 0
    if k == "eq":
        return value(f[1], env) == value(f[2], env)
    if k == "and":
        return holds(f[1], env) and holds(f[2], env)
    if k == "imp":
        return not all(holds(a, env) for a in f[1]) or holds(f[2], env)
    if k == "iff":
        return all(holds(a, env) for a in f[1]) == all(holds(a, env) for a in f[2])
    if k == "ex":
        for m in divisors(value(f[2], env)):
            env[f[1]] = m
            if holds(f[3], env):
                del env[f[1]]
                return True
        del env[f[1]]
        return False
    if k == "all":
        for w in divisors(value(f[2], env)):
            env[f[1]] = w
            if all(holds(a, env) for a in f[3]) and not holds(f[4], env):
                del env[f[1]]
                return False
        del env[f[1]]
        return True
    raise ValueError(k)


def conj_tex(atoms):
    return " \\land ".join(formula_tex(a) for a in atoms)


def formula_tex(f):
    k = f[0]
    if k == "div":
        return "%s \\mid %s" % (term_tex(f[1]), term_tex(f[2]))
    if k == "eq":
        return "%s = %s" % (term_tex(f[1]), term_tex(f[2]))
    if k == "and":
        return "(%s \\land %s)" % (formula_tex(f[1]), formula_tex(f[2]))
    if k == "imp":
        return "((%s) \\implies %s)" % (conj_tex(f[1]), formula_tex(f[2]))
    if k == "iff":
        return "((%s) \\iff (%s))" % (conj_tex(f[1]), conj_tex(f[2]))
    if k == "ex":
        return "\\exists %s \\in \\mathbb{N}\\ (%s \\mid %s \\land %s)" % (f[1], f[1], term_tex(f[2]), formula_tex(f[3]))
    if k == "all":
        hyps = [("div", ("var", f[1]), f[2])] + f[3]
        return "\\forall %s \\in \\mathbb{N}\\ ((%s) \\implies %s)" % (f[1], conj_tex(hyps), formula_tex(f[4]))
    raise ValueError(k)


def extremum(letters):
    """Un "esiste m" che caratterizza il gcd di due termini (o, sbagliando
    apposta a volte, qualcos'altro): m divide il primo e il secondo, e ogni
    w che divide i due divide m."""
    s, t = term(letters), term(letters)
    inner = ("div", ("var", "w"), ("var", "m"))
    if rnd.random() < 0.3:
        inner = ("div", ("var", "m"), ("var", "w"))
    hyps = [("div", ("var", "w"), t)] if rnd.random() < 0.85 else []
    return ("ex", "m", s, ("and", ("div", ("var", "m"), t), ("all", "w", s, hyps, inner)))


def one_case():
    letters = ["a", "b", "c"][:rnd.choice([2, 3, 3])]
    shape = rnd.random()
    if shape < 0.35:
        body = atom(letters)
        if rnd.random() < 0.5:
            body = ("and", body, atom(letters))
    elif shape < 0.65:
        body = ("imp", [atom(letters) for _ in range(rnd.choice([1, 2]))], atom(letters))
    elif shape < 0.8:
        body = ("iff", [atom(letters) for _ in range(rnd.choice([1, 2]))], [atom(letters)])
    else:
        body = extremum(letters)
        if rnd.random() < 0.4:
            body = ("imp", [atom(letters)], body)
    text = "\\forall %s \\in \\mathbb{N}\\ %s" % (", ".join(letters), formula_tex(body))
    counterexample = None
    for values in itertools.product(WINDOW, repeat=len(letters)):
        env = dict(zip(letters, values))
        if not holds(body, env):
            counterexample = ", ".join("%s = %d" % kv for kv in zip(letters, values))
            break
    return text, counterexample


def main():
    cases = [one_case() for _ in range(COUNT)]
    path = os.path.join(WORK, "fuzz_divisor_lattices_%d.tex" % SEED)
    with open(path, "w", encoding="utf-8") as out:
        out.write("\\begin{enumerate}\n")
        for text, _ in cases:
            out.write("\\item $\\displaystyle %s$\n" % text)
        out.write("\\end{enumerate}\n")
    certificates = os.path.join(WORK, "fuzz_divisor_lattices_%d.cert" % SEED)
    run = subprocess.run([MR, "--certificates", certificates, path], capture_output=True, text=True, timeout=3600)
    lines = [l for l in run.stdout.splitlines() if re.match(r"\s*\d+\. ", l)]
    if len(lines) != len(cases) or run.returncode not in (0, 1):
        print("BUG: the program answered %d of %d statements (exit %d)\n%s" % (len(lines), len(cases), run.returncode, run.stderr[-2000:]))
        return
    tally = {}
    for number, ((text, counterexample), line) in enumerate(zip(cases, lines), 1):
        answer = line.split(". ", 1)[1]
        verdict = "P" if answer.startswith("PROVED") else "R" if answer.startswith("FALSE") else "N" if answer.startswith("NOT PROVED") else "U"
        truth = "false" if counterexample else "true?"
        tally[(truth, verdict)] = tally.get((truth, verdict), 0) + 1
        if verdict == "P" and counterexample:
            print("BUG %d: proved, but the oracle has a counterexample (%s)\n      %s" % (number, counterexample, text))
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
