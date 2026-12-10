"""Fuzzing differenziale dell'aritmetica degli ordini su ogni gruppo.

Uso: python3 -I fuzz_group_orders.py <eseguibile> <seme> <quanti> <cartella di lavoro> [--divisibility] [--normal]

La famiglia è quella del capitolo 106 di main.c (sezione 5.36 di
INSTRUCTION.md): enunciati "per ogni gruppo G, per ogni H, K \\le G" (o "per
ogni G_1, G_2, f \\in \\mathrm{Hom}(G_1, G_2), H \\le G_1") con un'ipotesi e una
tesi fatte di confronti tra prodotti e potenze di ordini e di indici, e di
uguaglianze e inclusioni tra H, K, H \\cap K, HK, f(H), \\ker f, \\{1\\}. Metà
delle tesi sono scelte tra relazioni vere (Lagrange, la formula del
prodotto, il teorema di omomorfismo, le loro conseguenze), con un
cambiamento a caso o no; l'altra metà sono confronti a caso.

Con l'opzione --divisibility (dopo la cartella di lavoro) gli atomi
comprendono anche la famiglia di 106b-2: le divisibilità a \\mid b tra
prodotti di ordini e indici, "N è primo" scritto N \\neq 1 \\land
\\forall d \\in \\mathbb{N}\\ (d \\mid N \\implies (d = 1 \\lor d = N)),
"N e M sono primi tra loro" scritto \\forall d \\in \\mathbb{N}\\ ((d
\\mid N \\land d \\mid M) \\implies d = 1), e la massimalità di H
(H \\le K \\implies (K = H \\lor K = G)). L'oracolo calcola i primi e i
massimi comuni divisori per conto suo.

Con l'opzione --normal metà degli enunciati sono della famiglia di 106b-3:
"per ogni gruppo finito G, per ogni N \\trianglelefteq G e H \\le G", con
gli ordini e gli indici di HN (scritto \\{h n \\mid h \\in H, n \\in N\\}),
di H \\cap N e del quoziente G / N, e le relazioni vere del secondo
teorema di isomorfismo, cambiate o no. L'oracolo trova da sé i sottogruppi
normali (quelli chiusi per coniugio) e calcola HN come insieme di prodotti.

L'oracolo è scritto qui e non chiama mai il programma. Ha il suo catalogo:
TUTTI i gruppi di ordine al più 15 a meno di isomorfismo, costruiti a modo
suo (interi modulo n, coppie per i prodotti diretti e per i diedrali,
matrici complesse per Q_8, tuple per A_4); per gli omomorfismi, quelli
tra i gruppi di ordine al più 8, trovati provando le immagini dei
generatori. Calcola l'enunciato su ogni scelta. Un controesempio nel
catalogo rende l'enunciato falso; senza controesempi l'oracolo dice "vero
sul catalogo", che non è una dimostrazione: un DIMOSTRATO lì è coerente,
non confermato.

BUG: un enunciato dimostrato con un controesempio nel catalogo, o dichiarato
falso senza che il catalogo ne abbia uno tra i gruppi che contiene (allora
il programma ha trovato un controesempio di ordine più grande: SUSPECT, da
guardare a mano), o un verdetto senza certificato controllato. OPEN: un
enunciato vero sul catalogo che il programma non dimostra; non è un errore,
ma dice dove il metodo non arriva.
"""
import itertools
import math
import os
import random
import re
import subprocess
import sys

MR, SEED, COUNT, WORK = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
DIVISIBILITY = "--divisibility" in sys.argv[5:]
NORMAL = "--normal" in sys.argv[5:]
rnd = random.Random(SEED)


# IL CATALOGO DELL'ORACOLO: (elementi, prodotto, neutro).

def cyclic(n):
    return (list(range(n)), lambda a, b: (a + b) % n, 0)


def direct(a, b):
    return ([(x, y) for x in a[0] for y in b[0]], lambda p, q: (a[1](p[0], q[0]), b[1](p[1], q[1])), (a[2], b[2]))


def dihedral(w):
    return ([(k, s) for k in range(w) for s in range(2)],
            lambda x, y: ((x[0] + (-y[0] if x[1] else y[0])) % w, (x[1] + y[1]) % 2), (0, 0))


def dicyclic12():
    return ([(a, b) for a in range(3) for b in range(4)], lambda x, y: ((x[0] + (-y[0] if x[1] % 2 else y[0])) % 3, (x[1] + y[1]) % 4), (0, 0))


def quaternions():
    def mm(a, b):
        return tuple(tuple(sum(a[r][t] * b[t][c] for t in range(2)) for c in range(2)) for r in range(2))
    one, i, j = ((1, 0), (0, 1)), ((1j, 0), (0, -1j)), ((0, 1), (-1, 0))
    els, frontier = [one], [one]
    while frontier:
        x = frontier.pop()
        for g in (i, j):
            y = mm(x, g)
            if y not in els:
                els.append(y)
                frontier.append(y)
    return (els, mm, one)


def alternating4():
    def odd(p):
        return sum(1 for a in range(4) for b in range(a + 1, 4) if p[a] > p[b]) % 2
    return ([p for p in itertools.permutations(range(4)) if not odd(p)], lambda f, g: tuple(g[f[i]] for i in range(4)), (0, 1, 2, 3))


def catalog():
    """Tutti i gruppi di ordine al più 15, a meno di isomorfismo."""
    z = cyclic
    groups = [z(n) for n in range(1, 16)]
    groups += [direct(z(2), z(2)), direct(z(4), z(2)), direct(z(2), direct(z(2), z(2))), direct(z(3), z(3)), direct(z(6), z(2)),
               dihedral(3), dihedral(4), quaternions(), dihedral(5), alternating4(), dihedral(6), dicyclic12(), dihedral(7)]
    return groups


def closure(g, gens):
    s, frontier = {g[2]}, [g[2]]
    while frontier:
        x = frontier.pop()
        for h in gens:
            y = g[1](x, h)
            if y not in s:
                s.add(y)
                frontier.append(y)
    return frozenset(s)


def subgroups(g):
    found = {frozenset([g[2]])}
    frontier = list(found)
    while frontier:
        h = frontier.pop()
        for x in g[0]:
            k = closure(g, list(h) + [x])
            if k not in found:
                found.add(k)
                frontier.append(k)
    return sorted(found, key=lambda s: (len(s), sorted(map(repr, s))))


def generators(g):
    gens, span = [], frozenset([g[2]])
    for x in g[0]:
        if x not in span:
            gens.append(x)
            span = closure(g, gens)
    return gens


def homomorphisms(a, b):
    """Gli omomorfismi di a in b, come dizionari: dalle immagini dei generatori."""
    gens, found = generators(a), []
    for images in itertools.product(b[0], repeat=len(gens)):
        f, frontier, ok = {a[2]: b[2]}, [a[2]], True
        while frontier and ok:
            x = frontier.pop()
            for g, y in zip(gens, images):
                u, v = a[1](x, g), b[1](f[x], y)
                if u in f:
                    ok = f[u] == v
                    if not ok:
                        break
                else:
                    f[u] = v
                    frontier.append(u)
        if ok:
            found.append(f)
    return found


def inverse(g, x):
    return next(y for y in g[0] if g[1](x, y) == g[2])


def normal_subgroups(g, subs):
    """I sottogruppi chiusi per coniugio: x m x^{-1} sta in N per ogni x."""
    return [n for n in subs if all(g[1](g[1](x, m), inverse(g, x)) in n for x in g[0] for m in n)]


GROUPS = [(g, subgroups(g)) for g in catalog()]
SMALL = [(g, s) for g, s in GROUPS if len(g[0]) <= 8]
HOMS = {(i, j): homomorphisms(SMALL[i][0], SMALL[j][0]) for i in range(len(SMALL)) for j in range(len(SMALL))}


# I NUMERI E GLI ATOMI, con il loro testo e il loro valore in un contesto c.

def product_set(g, h, k):
    return frozenset(g[1](x, y) for x in h for y in k)


SUBGROUP_NUMBERS = [
    ("|G|", lambda c: len(c["G"])), ("|H|", lambda c: len(c["H"])), ("|K|", lambda c: len(c["K"])),
    ("|H \\cap K|", lambda c: len(c["H"] & c["K"])), ("|\\{h k \\mid h \\in H, k \\in K\\}|", lambda c: len(c["HK"])),
    ("|G : H|", lambda c: len(c["G"]) // len(c["H"])), ("|G : K|", lambda c: len(c["G"]) // len(c["K"])),
    ("|G : H \\cap K|", lambda c: len(c["G"]) // len(c["H"] & c["K"])),
    ("|H : H \\cap K|", lambda c: len(c["H"]) // len(c["H"] & c["K"])),
    ("|K : H \\cap K|", lambda c: len(c["K"]) // len(c["H"] & c["K"])),
]
SUBGROUP_SETS = [
    ("H \\le K", lambda c: c["H"] <= c["K"]), ("H \\subseteq K", lambda c: c["H"] <= c["K"]), ("H = K", lambda c: c["H"] == c["K"]),
    ("H \\cap K = \\{\\mathrm{id}\\}", lambda c: len(c["H"] & c["K"]) == 1), ("H = G", lambda c: c["H"] == c["G"]),
    ("H = \\{\\mathrm{id}\\}", lambda c: len(c["H"]) == 1), ("G = \\{h k \\mid h \\in H, k \\in K\\}", lambda c: c["HK"] == c["G"]),
]
SUBGROUP_TRUE = [
    ("|G|", "=", ["|G : H|", "|H|"]), ("|G : H \\cap K|", "=", ["|G : H|", "|H : H \\cap K|"]),
    ("|G : H \\cap K|", "=", ["|G : K|", "|K : H \\cap K|"]), ("|\\{h k \\mid h \\in H, k \\in K\\}| \\cdot |H \\cap K|", "=", ["|H|", "|K|"]),
    ("|\\{h k \\mid h \\in H, k \\in K\\}|", "\\le", ["|G|"]), ("|H \\cap K|", "\\le", ["|K|"]), ("|K : H \\cap K|", "\\le", ["|G : H|"]),
    ("|G : H \\cap K|", "\\le", ["|G : H|", "|G : K|"]), ("|H|", "\\le", ["|G|"]), ("|G : H|", "\\le", ["|G|"]),
]

HOM_NUMBERS = [
    ("|G_{1}|", lambda c: len(c["A"][0])), ("|G_{2}|", lambda c: len(c["B"][0])), ("|H|", lambda c: len(c["H"])),
    ("|f(G_{1})|", lambda c: len(c["FA"])), ("|f(H)|", lambda c: len(c["FH"])), ("|\\ker f|", lambda c: len(c["KER"])),
    ("|G_{1} : H|", lambda c: len(c["A"][0]) // len(c["H"])), ("|f(G_{1}) : f(H)|", lambda c: len(c["FA"]) // len(c["FH"])),
    ("|G_{1} : \\ker f|", lambda c: len(c["A"][0]) // len(c["KER"])), ("|\\ker f \\cap H|", lambda c: len(c["KER"] & c["H"])),
]
HOM_SETS = [
    ("\\ker f \\subseteq H", lambda c: c["KER"] <= c["H"]), ("\\ker f = \\{\\mathrm{id}\\}", lambda c: len(c["KER"]) == 1),
    ("f(H) = f(G_{1})", lambda c: c["FH"] == c["FA"]), ("H = G_{1}", lambda c: c["H"] == frozenset(c["A"][0])),
    ("f(G_{1}) = G_{2}", lambda c: c["FA"] == frozenset(c["B"][0])),
]
HOM_TRUE = [
    ("|G_{1}|", "=", ["|f(G_{1})|", "|\\ker f|"]), ("|H|", "=", ["|f(H)|", "|\\ker f \\cap H|"]), ("|f(G_{1})|", "\\le", ["|G_{2}|"]),
    ("|f(H)|", "\\le", ["|H|"]), ("|f(G_{1})|", "=", ["|G_{1} : \\ker f|"]), ("|f(G_{1}) : f(H)|", "\\le", ["|G_{1} : H|"]),
]

# 106b-3: un sottogruppo normale N e un sottogruppo H; HN è un sottogruppo.
HN_TEXT = "\\{h n \\mid h \\in H, n \\in N\\}"
NORMAL_NUMBERS = [
    ("|G|", lambda c: len(c["G"])), ("|H|", lambda c: len(c["H"])), ("|N|", lambda c: len(c["N"])),
    ("|H \\cap N|", lambda c: len(c["H"] & c["N"])), ("|%s|" % HN_TEXT, lambda c: len(c["HN"])),
    ("|G : H|", lambda c: len(c["G"]) // len(c["H"])), ("|G : N|", lambda c: len(c["G"]) // len(c["N"])),
    ("|G / N|", lambda c: len(c["G"]) // len(c["N"])), ("|%s : N|" % HN_TEXT, lambda c: len(c["HN"]) // len(c["N"])),
    ("|%s : H|" % HN_TEXT, lambda c: len(c["HN"]) // len(c["H"])), ("|H : H \\cap N|", lambda c: len(c["H"]) // len(c["H"] & c["N"])),
    ("|N : H \\cap N|", lambda c: len(c["N"]) // len(c["H"] & c["N"])), ("|G : %s|" % HN_TEXT, lambda c: len(c["G"]) // len(c["HN"])),
]
NORMAL_SETS = [
    ("H \\subseteq N", lambda c: c["H"] <= c["N"]), ("N \\subseteq H", lambda c: c["N"] <= c["H"]), ("H = N", lambda c: c["H"] == c["N"]),
    ("H \\cap N = \\{\\mathrm{id}\\}", lambda c: len(c["H"] & c["N"]) == 1), ("G = %s" % HN_TEXT, lambda c: c["HN"] == c["G"]),
    ("H = G", lambda c: c["H"] == c["G"]), ("N = \\{\\mathrm{id}\\}", lambda c: len(c["N"]) == 1), ("%s = H" % HN_TEXT, lambda c: c["HN"] == c["H"]),
]
NORMAL_TRUE = [
    ("|%s : N|" % HN_TEXT, "=", ["|H : H \\cap N|"]), ("|%s : H|" % HN_TEXT, "=", ["|N : H \\cap N|"]), ("|G|", "=", ["|G : N|", "|N|"]),
    ("|G / N|", "=", ["|G : N|"]), ("|%s| \\cdot |H \\cap N|" % HN_TEXT, "=", ["|H|", "|N|"]),
    ("|G : N|", "=", ["|G : %s|" % HN_TEXT, "|%s : N|" % HN_TEXT]), ("|%s : N|" % HN_TEXT, "\\le", ["|H|"]),
    ("|H : H \\cap N|", "\\le", ["|G : N|"]),
]

if DIVISIBILITY:
    # 106b-2: l'omomorfismo nullo, la tesi dell'esercizio 3.4.5.
    HOM_SETS.append(("f(G_{1}) = \\{\\mathrm{id}\\}", lambda c: len(c["FA"]) == 1))

RELATIONS = {"=": lambda a, b: a == b, "\\neq": lambda a, b: a != b, "<": lambda a, b: a < b, "\\le": lambda a, b: a <= b,
             ">": lambda a, b: a > b, "\\ge": lambda a, b: a >= b}


def monomial(numbers):
    """Un prodotto di uno o due numeri, con esponenti 1 o 2: testo e valore."""
    factors = rnd.sample(numbers, rnd.choice([1, 1, 2]))
    parts, fns = [], []
    for text, fn in factors:
        e = rnd.choice([1, 1, 1, 2])
        parts.append(text if e == 1 else "%s^{2}" % text)
        fns.append((fn, e))
    return " \\cdot ".join(parts), (lambda c, fns=fns: eval_product(c, fns))


def eval_product(c, fns):
    value = 1
    for fn, e in fns:
        value *= fn(c) ** e
    return value


def lookup(numbers, text):
    """Il valore del prodotto scritto in text, con i numeri di numbers."""
    pieces = text.split(" \\cdot ")
    table = dict(numbers)
    return lambda c: eval_product(c, [(table[p], 1) for p in pieces])


def comparison(numbers, true_relations):
    """Un confronto: una relazione vera, cambiata o no, oppure uno a caso."""
    if rnd.random() < 0.5:
        left, rel, right = rnd.choice(true_relations)
        right_text = " \\cdot ".join(right)
        if rnd.random() < 0.4:
            rel = rnd.choice(list(RELATIONS))
        if rnd.random() < 0.2:
            right_text = rnd.choice(numbers)[0]
        lf, rf = lookup(numbers, left), lookup(numbers, right_text)
        return "%s %s %s" % (left, rel, right_text), (lambda c, lf=lf, rf=rf, r=RELATIONS[rel]: r(lf(c), rf(c)))
    lt, lf = monomial(numbers)
    rt, rf = monomial(numbers)
    rel = rnd.choice(list(RELATIONS))
    return "%s %s %s" % (lt, rel, rt), (lambda c, lf=lf, rf=rf, r=RELATIONS[rel]: r(lf(c), rf(c)))


def is_prime(n):
    return n > 1 and all(n % k for k in range(2, int(math.isqrt(n)) + 1))


def number_atom(numbers, true_relations, maximal):
    """106b-2: una divisibilità, "N è primo", "N e M primi tra loro", o la
    massimalità del sottogruppo (maximal: testo e valore, o None)."""
    roll = rnd.random()
    if roll < 0.4:
        if rnd.random() < 0.5:
            left, _, right = rnd.choice(true_relations)
            pieces = right if rnd.random() < 0.5 else [left]
            lt, rt = rnd.choice(pieces), left if pieces is right else rnd.choice(right)
            lf, rf = lookup(numbers, lt), lookup(numbers, rt)
            if rnd.random() < 0.5:
                lt, rt, lf, rf = rt, lt, rf, lf
        else:
            lt, lf = monomial(numbers)
            rt, rf = monomial(numbers)
        return "%s \\mid %s" % (lt, rt), (lambda c, lf=lf, rf=rf: rf(c) % lf(c) == 0)
    if roll < 0.65:
        nt, nf = rnd.choice(numbers)
        return ("(%s \\neq 1 \\land \\forall d \\in \\mathbb{N}\\ (d \\mid %s \\implies (d = 1 \\lor d = %s)))" % (nt, nt, nt),
                lambda c, nf=nf: is_prime(nf(c)))
    if roll < 0.9 or not maximal:
        (at, af), (bt, bf) = rnd.sample(numbers, 2)
        return ("\\forall d \\in \\mathbb{N}\\ ((d \\mid %s \\land d \\mid %s) \\implies d = 1)" % (at, bt),
                lambda c, af=af, bf=bf: math.gcd(af(c), bf(c)) == 1)
    return maximal


MAXIMAL = ("(H \\le K \\implies (K = H \\lor K = G))", lambda c: not c["H"] <= c["K"] or c["K"] == c["H"] or c["K"] == c["G"])


def atom(numbers, sets, true_relations, maximal=None):
    if DIVISIBILITY and rnd.random() < 0.4:
        return number_atom(numbers, true_relations, maximal)
    if rnd.random() < 0.3:
        return rnd.choice(sets)
    return comparison(numbers, true_relations)


def formula(numbers, sets, true_relations, maximal=None):
    """Ipotesi e tesi: (testo, valore) con l'implicazione o il se e solo se."""
    hyps = [atom(numbers, sets, true_relations) for _ in range(rnd.choice([0, 1, 1, 2]))]
    conclusion = atom(numbers, sets, true_relations, maximal)
    if hyps and rnd.random() < 0.2:
        h = hyps[0]
        return "(%s \\iff %s)" % (h[0], conclusion[0]), (lambda c: h[1](c) == conclusion[1](c))
    if not hyps:
        return "(%s)" % conclusion[0], conclusion[1]
    text = " \\land ".join(h[0] for h in hyps)
    return "((%s) \\implies %s)" % (text, conclusion[0]), (lambda c: not all(h[1](c) for h in hyps) or conclusion[1](c))


def statement():
    """Un enunciato e il verdetto dell'oracolo: False con un controesempio, True se non ce ne sono nel catalogo."""
    if NORMAL and rnd.random() < 0.5:
        body, fn = formula(NORMAL_NUMBERS, NORMAL_SETS, NORMAL_TRUE)
        text = "\\forall G \\in \\mathbf{Grp}\\ (|G| < \\infty \\implies \\forall N \\trianglelefteq G\\ \\forall H \\le G\\ %s)" % body
        for g, subs in GROUPS:
            for n in normal_subgroups(g, subs):
                for h in subs:
                    if not fn({"G": frozenset(g[0]), "H": h, "N": n, "HN": product_set(g, h, n)}):
                        return text, False
        return text, True
    if rnd.random() < 0.65:
        body, fn = formula(SUBGROUP_NUMBERS, SUBGROUP_SETS, SUBGROUP_TRUE, MAXIMAL)
        text = "\\forall G \\in \\mathbf{Grp}\\ (|G| < \\infty \\implies \\forall H, K \\le G\\ %s)" % body
        for g, subs in GROUPS:
            for h in subs:
                for k in subs:
                    if not fn({"G": frozenset(g[0]), "H": h, "K": k, "HK": product_set(g, h, k)}):
                        return text, False
        return text, True
    body, fn = formula(HOM_NUMBERS, HOM_SETS, HOM_TRUE)
    text = ("\\forall G_{1}, G_{2} \\in \\mathbf{Grp}\\ ((|G_{1}| < \\infty \\land |G_{2}| < \\infty) \\implies "
            "\\forall f \\in \\mathrm{Hom}(G_{1}, G_{2})\\ \\forall H \\le G_{1}\\ %s)" % body)
    for i, (a, subs) in enumerate(SMALL):
        for j, (b, _) in enumerate(SMALL):
            for f in HOMS[(i, j)]:
                kernel = frozenset(x for x in a[0] if f[x] == b[2])
                image = frozenset(f.values())
                for h in subs:
                    c = {"A": a, "B": b, "H": h, "FA": image, "FH": frozenset(f[x] for x in h), "KER": kernel}
                    if not fn(c):
                        return text, False
    return text, True


def main():
    cases = [statement() for _ in range(COUNT)]
    path = os.path.join(WORK, "fuzz_group_orders_%d.tex" % SEED)
    with open(path, "w", encoding="utf-8") as out:
        out.write("\\begin{enumerate}\n")
        for text, truth in cases:
            out.write("\\item $\\displaystyle %s$\n" % text)
        out.write("\\end{enumerate}\n")
    run = subprocess.run([MR, path], capture_output=True, text=True, timeout=14400)
    lines = [l for l in run.stdout.splitlines() if re.match(r"\s*\d+\. ", l)]
    if len(lines) != len(cases) or run.returncode not in (0, 1):
        print("BUG: the program answered %d of %d statements (exit %d)\n%s" % (len(lines), len(cases), run.returncode, run.stderr[-2000:]))
        return
    tally = {}
    for number, ((text, truth), line) in enumerate(zip(cases, lines), 1):
        answer = line.split(". ", 1)[1]
        verdict = "P" if answer.startswith("PROVED") else "R" if answer.startswith("FALSE") else "N" if answer.startswith("NOT PROVED") else "U"
        tally[(truth, verdict)] = tally.get((truth, verdict), 0) + 1
        if verdict == "P" and not truth:
            print("BUG %d: proved, but the oracle has a counterexample\n      %s" % (number, text))
        elif verdict == "R" and truth:
            print("SUSPECT %d: declared false, but the oracle catalog has no counterexample: %s\n      %s" % (number, answer[:120], text))
        elif verdict in ("P", "R") and "certificate checked" not in answer:
            print("SUSPECT %d: a verdict without a checked certificate: %s\n      %s" % (number, answer[:100], text))
        elif verdict == "U":
            print("NOTE %d: unsupported: %s\n      %s" % (number, answer[:160], text))
        elif verdict == "N" and truth:
            print("OPEN %d: true on the catalog, not proved: %s\n      %s" % (number, answer[:120], text))
    proved = sum(v for (t, verdict), v in tally.items() if verdict == "P")
    refuted = sum(v for (t, verdict), v in tally.items() if verdict == "R")
    true_on_catalog = sum(v for (t, verdict), v in tally.items() if t)
    print("seed %d: %d statements, %d decided (%d proved, %d refuted); %d true on the oracle catalog, %d of them proved;" %
          (SEED, len(cases), proved + refuted, proved, refuted, true_on_catalog, tally.get((True, "P"), 0)),
          ", ".join("%s %s=%d" % ({True: "true-on-catalog", False: "false"}[k[0]], k[1], v) for k, v in sorted(tally.items(), key=str)))


main()
