"""Fuzzing differenziale degli enunciati sulle potenze di un elemento in un gruppo.

Uso: python3 -I fuzz_powers.py <eseguibile> <seme> <quanti> <cartella di lavoro> [<checker>]

Genera enunciati a caso nella notazione della sezione 5.24 di INSTRUCTION.md
(un gruppo dato dagli assiomi, a volte abeliano, a volte con un sottogruppo
H, potenze x^{e} con esponenti interi scritti con le lettere m e n) e li
confronta con un oracolo scritto qui, che non chiama mai il programma.

L'oracolo non sa dimostrare: cerca un controesempio. Calcola l'enunciato in
una famiglia di gruppi finiti costruiti qui, con le loro tavole: Z_d per d
da 1 a 12, Z_2 x Z_2, Z_2 x Z_4 e, se l'enunciato non chiede un gruppo
abeliano, S_3, il gruppo diedrale D_4 delle simmetrie di un quadrato (come
permutazioni dei vertici) e il gruppo dei quaternioni Q_8 (come coppie
segno e unità, con la tavola di Hamilton). Il sottogruppo H percorre tutti
i sottogruppi generati da un elemento e da due; le lettere intere tutti i
valori di una finestra (da -4 a 4 su Z, da 1 a 6 su N); gli elementi tutti
gli elementi. Le potenze si calcolano moltiplicando, con l'esponente
ridotto modulo il periodo dell'elemento, che l'oracolo trova moltiplicando
finché torna e.

Un controesempio trovato dice che l'enunciato è falso, sempre. Se non ne
trova, l'enunciato è vero in tutti i gruppi provati, non per forza in tutti.

BUG: dimostrato un enunciato per cui l'oracolo ha un controesempio, o una
risposta mancante.
SUSPECT: dichiarato falso un enunciato senza controesempio nella famiglia
dell'oracolo (il controesempio del motore va guardato a mano), un verdetto
senza il certificato controllato, o un certificato che il verificatore,
rileggendo il file, non accetta.
NOTE: un enunciato non deciso (NOT PROVED o UNSUPPORTED), da guardare se
sono molti.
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

PREMISE = (r"\ast \colon G \times G \to G \land \forall x, y, z \in G\ ((x \ast y) \ast z = x \ast (y \ast z)) \land e \in G"
           r" \land \forall x \in G\ (e \ast x = x \land x \ast e = x) \land \forall x \in G\ \exists y \in G\ (x \ast y = e \land y \ast x = e)")
ABELIAN = r" \land \forall x, y \in G\ (x \ast y = y \ast x)"
SUBGROUP = r" \land H \subseteq G \land e \in H \land \forall x, y \in H\ (x \ast y \in H) \land \forall x \in H\ \exists y \in H\ (x \ast y = e)"


# I gruppi dell'oracolo: elementi, prodotto, neutro, abeliano.

def table_group(name, elements, mul, e):
    return {"name": name, "elements": elements, "mul": mul, "e": e,
            "abelian": all(mul(a, b) == mul(b, a) for a in elements for b in elements)}


def cyclic(d):
    return table_group("Z%d" % d, list(range(d)), lambda a, b: (a + b) % d, 0)


def product(p, q):
    elements = [(a, b) for a in range(p) for b in range(q)]
    return table_group("Z%dxZ%d" % (p, q), elements, lambda u, v: ((u[0] + v[0]) % p, (u[1] + v[1]) % q), (0, 0))


def permutation_group(name, generators, points):
    """Il gruppo generato dalle permutazioni date, chiuso per prodotti; il
    prodotto f g applica prima f, come nel programma."""
    mul = lambda f, g: tuple(g[f[i]] for i in range(points))
    e = tuple(range(points))
    elements, frontier = {e}, [e]
    while frontier:
        new = []
        for a in frontier:
            for g in generators:
                c = mul(a, g)
                if c not in elements:
                    elements.add(c)
                    new.append(c)
        frontier = new
    return table_group(name, sorted(elements), mul, e)


def quaternions():
    """Q_8: un elemento è (segno, unità) con unità 1, i, j, k; la tavola di
    Hamilton: i^2 = j^2 = k^2 = ijk = -1."""
    units = "1ijk"
    table = {("1", u): (1, u) for u in units}
    table.update({(u, "1"): (1, u) for u in units})
    table.update({("i", "i"): (-1, "1"), ("j", "j"): (-1, "1"), ("k", "k"): (-1, "1"),
                  ("i", "j"): (1, "k"), ("j", "k"): (1, "i"), ("k", "i"): (1, "j"),
                  ("j", "i"): (-1, "k"), ("k", "j"): (-1, "i"), ("i", "k"): (-1, "j")})

    def mul(a, b):
        sign, unit = table[(a[1], b[1])]
        return (a[0] * b[0] * sign, unit)
    return table_group("Q8", [(s, u) for s in (1, -1) for u in units], mul, (1, "1"))


ABELIAN_GROUPS = [cyclic(d) for d in range(1, 13)] + [product(2, 2), product(2, 4)]
OTHER_GROUPS = [permutation_group("S3", [(1, 0, 2), (1, 2, 0)], 3),
                permutation_group("D4", [(1, 2, 3, 0), (0, 3, 2, 1)], 4), quaternions()]


def period(G, x):
    k, y = 1, x
    while y != G["e"]:
        y = G["mul"](y, x)
        k += 1
    return k


def power(G, x, k):
    k %= period(G, x)
    r = G["e"]
    for _ in range(k):
        r = G["mul"](r, x)
    return r


def subgroups(G):
    """I sottogruppi generati da uno o due elementi."""
    found = []
    for a in G["elements"]:
        for b in G["elements"]:
            H, frontier = {G["e"]}, [G["e"]]
            while frontier:
                new = []
                for h in frontier:
                    for g in (a, b):
                        c = G["mul"](h, g)
                        if c not in H:
                            H.add(c)
                            new.append(c)
                frontier = new
            if H not in found:
                found.append(H)
    return found


# Gli enunciati: alberi in tuple, scritti in LaTeX e calcolati.
# Interi: ("num", k) ("var", name) ("add", a, b) ("mul", a, b) ("neg", a)
# Parole: ("e",) ("elem", name) ("prod", a, b) ("pow", a, intero)
# Formule: ("eq", w, w) ("in", w) ("div", a, b) ("gcd1", a, b)
#          ("and", f, g) ("not", f) ("exists_elem", name, f)

def int_value(t, env):
    kind = t[0]
    if kind == "num":
        return t[1]
    if kind == "var":
        return env[t[1]]
    if kind == "neg":
        return -int_value(t[1], env)
    a, b = int_value(t[1], env), int_value(t[2], env)
    return a + b if kind == "add" else a * b


def int_tex(t, inside=False):
    kind = t[0]
    if kind == "num":
        return "(%d)" % t[1] if t[1] < 0 and inside else str(t[1])
    if kind == "var":
        return t[1]
    if kind == "neg":
        return "(-%s)" % int_tex(t[1], True) if inside else "-%s" % int_tex(t[1], True)
    if kind == "add":
        text = "%s + %s" % (int_tex(t[1]), int_tex(t[2], True))
        return "(%s)" % text if inside else text
    return "%s %s" % (int_tex(t[1], True), int_tex(t[2], True))


def word_value(G, w, env):
    kind = w[0]
    if kind == "e":
        return G["e"]
    if kind == "elem":
        return env[w[1]]
    if kind == "prod":
        return G["mul"](word_value(G, w[1], env), word_value(G, w[2], env))
    return power(G, word_value(G, w[1], env), int_value(w[2], env))


def word_tex(w, inside=False):
    kind = w[0]
    if kind == "e":
        return "e"
    if kind == "elem":
        return w[1]
    if kind == "prod":
        text = "%s \\ast %s" % (word_tex(w[1], True), word_tex(w[2], True))
        return "(%s)" % text if inside else text
    base = word_tex(w[1], True)
    if w[1][0] == "pow":
        base = "(%s)" % base
    return "%s^{%s}" % (base, int_tex(w[2]))


def holds(G, f, env, H):
    kind = f[0]
    if kind == "eq":
        return word_value(G, f[1], env) == word_value(G, f[2], env)
    if kind == "in":
        return word_value(G, f[1], env) in H
    if kind == "div":
        a, b = int_value(f[1], env), int_value(f[2], env)
        return b == 0 if a == 0 else b % a == 0
    if kind == "gcd1":
        return gcd(int_value(f[1], env), int_value(f[2], env)) == 1
    if kind == "and":
        return holds(G, f[1], env, H) and holds(G, f[2], env, H)
    if kind == "not":
        return not holds(G, f[1], env, H)
    if kind == "exists_elem":
        return any(holds(G, f[2], dict(env, **{f[1]: z}), H) for z in G["elements"])
    raise ValueError(kind)


def formula_tex(f, inside=False):
    kind = f[0]
    if kind == "eq":
        return "%s = %s" % (word_tex(f[1]), word_tex(f[2]))
    if kind == "in":
        return "%s \\in H" % word_tex(f[1])
    if kind == "div":
        return "%s \\mid %s" % (int_tex(f[1], True), int_tex(f[2], True))
    if kind == "gcd1":
        return "\\gcd(%s, %s) = 1" % (int_tex(f[1]), int_tex(f[2]))
    if kind == "and":
        text = "%s \\land %s" % (formula_tex(f[1], True), formula_tex(f[2], True))
        return "(%s)" % text if inside else text
    if kind == "not":
        return "\\lnot (%s)" % formula_tex(f[1])
    return "\\exists %s \\in G\\ (%s)" % (f[1], formula_tex(f[2]))


# La generazione.

def exponent(letters):
    """Un esponente: a m + b n + c, a volte m n, con coefficienti piccoli."""
    terms = []
    for name in letters:
        a = rnd.choice([0, 0, 1, 1, 2, -1, 3])
        if a:
            terms.append(("var", name) if a == 1 else ("mul", ("num", a), ("var", name)))
    if len(letters) == 2 and rnd.random() < 0.15:
        terms.append(("mul", ("var", letters[0]), ("var", letters[1])))
    c = rnd.choice([0, 0, 0, 1, -1, 2])
    if c or not terms:
        terms.append(("num", c))
    t = terms[0]
    for other in terms[1:]:
        t = ("add", t, other)
    return t


def word(elements, letters, depth=0):
    r = rnd.random()
    if depth >= 2 or r < 0.35:
        return ("pow", ("elem", rnd.choice(elements)), exponent(letters)) if rnd.random() < 0.8 else ("elem", rnd.choice(elements))
    if r < 0.7:
        return ("prod", word(elements, letters, depth + 1), word(elements, letters, depth + 1))
    if r < 0.8:
        return ("e",)
    return ("pow", word(elements, letters, depth + 1), exponent(letters))


def rewrite(w, commute):
    """Una parola uguale a w per una legge delle potenze, scelta a caso: (w^a)^b
    = w^{ab}, w^a w^b = w^{a+b}, w^a w = w^{a+1}, e con commute anche a b = b a
    e (a b)^n = a^n b^n. Serve solo a generare enunciati veri più spesso: chi
    decide è l'oracolo, calcolando."""
    kind = w[0]
    options = []
    if kind == "pow" and w[1][0] == "pow":
        options.append(("pow", w[1][1], ("mul", w[1][2], w[2])))
    if kind == "prod" and w[1][0] == "pow" and w[2][0] == "pow" and w[1][1] == w[2][1]:
        options.append(("pow", w[1][1], ("add", w[1][2], w[2][2])))
    if kind == "prod" and w[1][0] == "pow" and w[1][1] == w[2]:
        options.append(("pow", w[2], ("add", w[1][2], ("num", 1))))
    if commute and kind == "prod":
        options.append(("prod", w[2], w[1]))
    if commute and kind == "pow" and w[1][0] == "prod":
        options.append(("prod", ("pow", w[1][1], w[2]), ("pow", w[1][2], w[2])))
    if kind == "prod" and rnd.random() < 0.5:
        side = rnd.choice([1, 2])
        inner = rewrite(w[side], commute)
        return ("prod", inner, w[2]) if side == 1 else ("prod", w[1], inner)
    if kind == "pow" and rnd.random() < 0.5:
        return ("pow", rewrite(w[1], commute), w[2])
    return rnd.choice(options) if options else w


def law(elements, letters, commute):
    """Una parola costruita perché una legge la riscriva, e la sua riscrittura."""
    x = ("elem", rnd.choice(elements))
    a, b = exponent(letters), exponent(letters)
    shapes = [("pow", ("pow", x, a), b), ("prod", ("pow", x, a), ("pow", x, b)), ("prod", ("pow", x, a), x)]
    if len(elements) == 2:
        y = ("elem", "y" if x[1] == "x" else "x")
        shapes += [("pow", ("prod", x, y), a), ("prod", ("pow", x, a), ("pow", y, b))]
    w = rnd.choice(shapes)
    for _ in range(rnd.choice([1, 1, 2])):
        w = rewrite(w, commute)
    return w


def atom(elements, letters, subgroup):
    if subgroup and rnd.random() < 0.3:
        return ("in", word(elements, letters))
    if rnd.random() < 0.5:
        return ("eq", word(elements, letters), ("e",))
    return ("eq", word(elements, letters), word(elements, letters))


def one_case():
    abelian = rnd.random() < 0.4
    subgroup = rnd.random() < 0.3
    elements = ["x"] if rnd.random() < 0.6 else ["x", "y"]
    letters = rnd.choice([["m"], ["m", "n"], ["n"]])
    domains = {name: rnd.choice(["Z", "Z", "N"]) for name in letters}
    hypotheses = []
    for _ in range(rnd.choice([0, 1, 1, 2])):
        r = rnd.random()
        if r < 0.15 and len(letters) == 2:
            hypotheses.append(("div", ("var", letters[0]), ("var", letters[1])))
        elif r < 0.3 and len(letters) == 2:
            hypotheses.append(("gcd1", ("var", letters[0]), ("var", letters[1])))
        elif r < 0.4 and len(elements) == 2:
            hypotheses.append(("eq", ("prod", ("elem", "x"), ("elem", "y")), ("prod", ("elem", "y"), ("elem", "x"))))
        else:
            hypotheses.append(atom(elements, letters, subgroup))
    r = rnd.random()
    commute = abelian or ("eq", ("prod", ("elem", "x"), ("elem", "y")), ("prod", ("elem", "y"), ("elem", "x"))) in hypotheses
    if r < 0.4:
        left = law(elements, letters, commute if rnd.random() < 0.8 else True)
        claim = ("eq", left, rewrite(left, commute if rnd.random() < 0.8 else True))
    elif r < 0.5:
        claim = ("exists_elem", "z", ("eq", ("pow", ("elem", "z"), exponent(letters)), word(elements, letters)))
    elif r < 0.6 and hypotheses:
        claim = ("not", atom(elements, letters, subgroup))
    else:
        claim = atom(elements, letters, subgroup)
    body = claim
    if hypotheses:
        h = hypotheses[0]
        for other in hypotheses[1:]:
            h = ("and", h, other)
        body = ("implies", h, claim)
    # Il testo.
    quantifiers = "".join("\\forall %s \\in \\mathbb{%s}\\ " % (name, domains[name]) for name in letters)
    quantifiers += "\\forall %s \\in G\\ " % ", ".join(elements)
    if body[0] == "implies":
        inner = "(%s \\implies %s)" % (formula_tex(body[1], True), formula_tex(body[2], True))
    else:
        inner = "(%s)" % formula_tex(body)
    premise = PREMISE + (ABELIAN if abelian else "") + (SUBGROUP if subgroup else "")
    text = "(%s) \\implies %s%s" % (premise, quantifiers, inner)
    # L'oracolo.
    groups = ABELIAN_GROUPS + ([] if abelian else OTHER_GROUPS)
    windows = [list(range(-4, 5)) if domains[name] == "Z" else list(range(1, 7)) for name in letters]
    counterexample = None
    for G in groups:
        for H in (subgroups(G) if subgroup else [None]):
            for values in itertools.product(*windows):
                for elems in itertools.product(G["elements"], repeat=len(elements)):
                    env = dict(zip(letters, values))
                    env.update(zip(elements, elems))
                    if body[0] == "implies":
                        ok = not holds(G, body[1], env, H) or holds(G, body[2], env, H)
                    else:
                        ok = holds(G, body, env, H)
                    if not ok:
                        counterexample = "%s %s %s" % (G["name"], env, sorted(H, key=str) if H else "")
                        break
                if counterexample:
                    break
            if counterexample:
                break
        if counterexample:
            break
    return text, counterexample


def main():
    cases = [one_case() for _ in range(COUNT)]
    path = os.path.join(WORK, "fuzz_powers_%d.tex" % SEED)
    with open(path, "w", encoding="utf-8") as out:
        out.write("\\begin{enumerate}\n")
        for text, _ in cases:
            out.write("\\item $\\displaystyle %s$\n" % text)
        out.write("\\end{enumerate}\n")
    certificates = os.path.join(WORK, "fuzz_powers_%d.cert" % SEED)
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
