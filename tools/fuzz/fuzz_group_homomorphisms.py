"""Fuzzing differenziale degli omomorfismi e degli automorfismi di gruppi finiti dati.

Uso: python3 -I fuzz_group_homomorphisms.py <eseguibile> <seme> <quanti> <cartella di lavoro> [<checker>]

La famiglia è quella della regola 45c di main.c (sezione 5.13 di
INSTRUCTION.md): enunciati sui gruppi finiti con un nome (residui, unità,
quaternioni, diedrali, simmetrici, alterni e prodotti diretti) con
quantificatori sugli omomorfismi tra due di essi, \\mathrm{Aut}(A) come
gruppo e come dominio di lettere applicate agli elementi e ai sottogruppi,
nuclei e immagini, il sottogruppo generato dai commutatori (un'immagine con
due lettere) e i numeri con le operazioni. Gli enunciati sono generati a
caso, mai presi dal libro.

L'oracolo è scritto qui e non chiama mai il programma, e non usa il metodo
del programma (le immagini dei generatori). Un gruppo è (elementi,
prodotto, neutro) con elementi di tipo suo: interi modulo n, coppie per i
prodotti diretti e per i diedrali (k, s) con la regola (k, s)(l, t) = (k +
(-1)^s l, s + t), matrici complesse 2 x 2 per i quaternioni, tuple per i
simmetrici. Gli omomorfismi sono TUTTE le mappe di A in B che rispettano il
prodotto su ogni coppia (forza bruta su |B|^{|A|} mappe), gli automorfismi
tutte le biiezioni di A che lo rispettano; l'isomorfismo si cerca provando
ogni biiezione che conserva i periodi, con le immagini scelte elemento per
elemento. Per questo i gruppi sono piccoli: il dominio di Hom ha al più 8
elementi, e così il gruppo di Aut.

BUG: dimostrato un enunciato falso, dichiarato falso un enunciato vero, o
un certificato con la verità sbagliata accettato dal verificatore.
SUSPECT: un verdetto senza il certificato controllato, o un certificato con
la verità giusta che il verificatore non accetta.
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


# I GRUPPI DELL'ORACOLO: (testo LaTeX, elementi, prodotto, neutro).

def residues(n):
    return ("(\\mathbb{Z}_{%d}, +)" % n, list(range(n)), lambda a, b: (a + b) % n, 0)


def units(n):
    from math import gcd
    return ("(\\mathcal{U}(\\mathbb{Z}_{%d}), \\cdot)" % n, [a for a in range(1, n) if gcd(a, n) == 1], lambda a, b: a * b % n, 1)


def dihedral(order):
    w = order // 2
    els = [(k, s) for k in range(w) for s in range(2)]
    return ("\\mathrm{D}_{%d}" % order, els, lambda x, y: ((x[0] + (-y[0] if x[1] else y[0])) % w, (x[1] + y[1]) % 2), (0, 0))


def quaternions():
    # Le matrici di 1, i, j, k con i = [[i, 0], [0, -i]], j = [[0, 1], [-1, 0]].
    def mm(a, b):
        return tuple(tuple(sum(a[r][t] * b[t][c] for t in range(2)) for c in range(2)) for r in range(2))
    one = ((1, 0), (0, 1))
    i = ((1j, 0), (0, -1j))
    j = ((0, 1), (-1, 0))
    els = [one]
    frontier = [one]
    while frontier:
        x = frontier.pop()
        for g in (i, j):
            y = mm(x, g)
            if y not in els:
                els.append(y)
                frontier.append(y)
    return ("\\mathrm{Q}_{8}", els, mm, one)


def symmetric(m, alternating):
    def odd(p):
        return sum(1 for a in range(m) for b in range(a + 1, m) if p[a] > p[b]) % 2
    els = [p for p in itertools.permutations(range(m)) if not (alternating and odd(p))]
    return ("\\mathrm{%s}(%d)" % ("Alt" if alternating else "Sym", m), els, lambda f, g: tuple(g[f[i]] for i in range(m)), tuple(range(m)))


def direct(a, b):
    return ("%s \\times %s" % (a[0], b[0]), [(x, y) for x in a[1] for y in b[1]],
            lambda p, q: (a[2](p[0], q[0]), b[2](p[1], q[1])), (a[3], b[3]))


def small_groups():
    z = residues
    return [z(1), z(2), z(3), z(4), z(5), z(6), z(8), units(5), units(8), units(9), units(7),
            direct(z(2), z(2)), direct(z(2), z(4)), dihedral(6), dihedral(8), quaternions(), symmetric(3, False)]


def larger_groups():
    z = residues
    return [z(12), symmetric(4, False), symmetric(4, True), dihedral(12), direct(symmetric(3, False), z(2)), direct(z(2), direct(z(2), z(2)))]


def period(g, x):
    k, y = 1, x
    while y != g[3]:
        y = g[2](y, x)
        k += 1
    return k


def is_hom(a, b, f):
    return all(f[a[2](x, y)] == b[2](f[x], f[y]) for x in a[1] for y in a[1])


def homs(a, b):
    """Tutte le mappe di A in B che rispettano il prodotto (forza bruta)."""
    out = []
    for images in itertools.product(b[1], repeat=len(a[1])):
        f = dict(zip(a[1], images))
        if is_hom(a, b, f):
            out.append(f)
    return out


def automorphisms(a):
    return [f for f in (dict(zip(a[1], p)) for p in itertools.permutations(a[1])) if is_hom(a, a, f)]


def isomorphic(a, b):
    """Un isomorfismo cercato elemento per elemento, con i periodi e il prodotto controllati a ogni scelta."""
    if len(a[1]) != len(b[1]):
        return False
    pa = {x: period(a, x) for x in a[1]}
    pb = {y: period(b, y) for y in b[1]}
    if sorted(pa.values()) != sorted(pb.values()):
        return False
    order = list(a[1])

    def extend(f, used, k):
        if k == len(order):
            return True
        x = order[k]
        for y in b[1]:
            if y in used or pb[y] != pa[x]:
                continue
            f[x] = y
            if all(a[2](u, v) not in f or f[a[2](u, v)] == b[2](f[u], f[v]) for u in f for v in f):
                used.add(y)
                if extend(f, used, k + 1):
                    return True
                used.discard(y)
            del f[x]
        return False
    return extend({}, set(), 0)


def closure(g, gens):
    s = {g[3]}
    frontier = [g[3]]
    while frontier:
        x = frontier.pop()
        for h in gens:
            y = g[2](x, h)
            if y not in s:
                s.add(y)
                frontier.append(y)
    return frozenset(s)


def subgroups(g):
    found = {frozenset([g[3]])}
    frontier = list(found)
    while frontier:
        h = frontier.pop()
        for x in g[1]:
            k = closure(g, list(h) + [x])
            if k not in found:
                found.add(k)
                frontier.append(k)
    return found


def inverse(g, x):
    return next(y for y in g[1] if g[2](x, y) == g[3])


def commutator_subgroup(g):
    return closure(g, [g[2](g[2](inverse(g, x), inverse(g, y)), g[2](x, y)) for x in g[1] for y in g[1]])


# IL GENERATORE: (testo, verità). Ogni forma ha una costante k presa a volte
# dal valore vero, a volte vicino, perché ne escano vere e false.

def near(value):
    return value if rnd.random() < 0.5 else max(0, value + rnd.choice([-2, -1, 1, 2]))


def statement():
    small = small_groups()
    kind = rnd.randrange(9)
    a = rnd.choice(small)
    if kind <= 2:
        while True:
            a, b = rnd.choice(small), rnd.choice(small + larger_groups()[:1])
            if len(b[1]) ** len(a[1]) <= 70000:
                break
        hs = homs(a, b)
        if kind == 0:
            truth = any(f[x] != b[3] for f in hs for x in a[1])
            return ("\\exists \\varphi \\in \\mathrm{Hom}(%s, %s)\\ \\exists x \\in %s\\ (\\varphi(x) \\neq \\mathrm{id})" % (a[0], b[0], a[0]), truth)
        if kind == 1:
            k = near(min(len([x for x in a[1] if f[x] == b[3]]) for f in hs))
            truth = all(len([x for x in a[1] if f[x] == b[3]]) >= k for f in hs)
            return ("\\forall \\varphi \\in \\mathrm{Hom}(%s, %s)\\ (|\\ker \\varphi| \\ge %d)" % (a[0], b[0], k), truth)
        k = near(max(len(set(f.values())) for f in hs))
        truth = any(len(set(f.values())) == k for f in hs)
        return ("\\exists \\varphi \\in \\mathrm{Hom}(%s, %s)\\ (|\\varphi(%s)| = %d)" % (a[0], b[0], a[0], k), truth)
    if kind == 3:
        k = near(len(automorphisms(a)))
        return ("|\\mathrm{Aut}(%s)| = %d" % (a[0], k), len(automorphisms(a)) == k)
    if kind == 4:
        autos = automorphisms(a)
        truth = all(any(all(f[x] == a[2](a[2](inverse(a, g), x), g) for x in a[1]) for g in a[1]) for f in autos)
        return ("\\forall \\alpha \\in \\mathrm{Aut}(%s)\\ \\exists g \\in %s\\ \\forall x \\in %s\\ (\\alpha(x) = g^{-1} x g)" % (a[0], a[0], a[0]), truth)
    if kind == 5:
        autos = automorphisms(a)
        sizes = sorted({len(h) for h in subgroups(a)})
        k = rnd.choice(sizes)
        truth = any(len(h) == k and all(frozenset(f[x] for x in h) == h for f in autos) for h in subgroups(a))
        return ("\\exists H \\le %s\\ (|H| = %d \\land \\forall \\alpha \\in \\mathrm{Aut}(%s)\\ (\\alpha(H) = H))" % (a[0], k, a[0]), truth)
    if kind == 6:
        # Aut(A) come gruppo: ogni automorfismo è la tupla degli indici delle
        # immagini, e il prodotto, prima f e poi h, è h dopo f.
        index = {x: i for i, x in enumerate(a[1])}
        autos = [tuple(index[f[x]] for x in a[1]) for f in automorphisms(a)]
        b = rnd.choice(small + larger_groups())
        aut = ("", autos, lambda f, h: tuple(h[f[i]] for i in range(len(f))), tuple(range(len(a[1]))))
        return ("\\mathrm{Aut}(%s) \\cong %s" % (a[0], b[0]), isomorphic(aut, b))
    if kind == 7:
        a = rnd.choice(small + larger_groups())
        k = near(len(commutator_subgroup(a)))
        return ("|\\langle \\{x^{-1} y^{-1} x y \\mid x, y \\in %s\\} \\rangle| = %d" % (a[0], k), len(commutator_subgroup(a)) == k)
    b = rnd.choice(small)
    c, d = rnd.randrange(1, 4), rnd.randrange(0, 3)
    value = len(a[1]) * c + len(b[1]) ** d
    k = near(value)
    return ("|%s| \\cdot %d + |%s|^{%d} = %d" % (a[0], c, b[0], d, k), value == k)


def main():
    cases = [statement() for _ in range(COUNT)]
    path = os.path.join(WORK, "fuzz_group_homomorphisms_%d.tex" % SEED)
    with open(path, "w", encoding="utf-8") as out:
        out.write("\\begin{enumerate}\n")
        for text, truth in cases:
            out.write("\\item $\\displaystyle %s$\n" % text)
        out.write("\\end{enumerate}\n")
    certificates = os.path.join(WORK, "fuzz_group_homomorphisms_%d.cert" % SEED)
    run = subprocess.run([MR, "--certificates", certificates, path], capture_output=True, text=True, timeout=3600)
    lines = [l for l in run.stdout.splitlines() if re.match(r"\s*\d+\. ", l)]
    if len(lines) != len(cases) or run.returncode not in (0, 1):
        print("BUG: the program answered %d of %d statements (exit %d)\n%s" % (len(lines), len(cases), run.returncode, run.stderr[-2000:]))
        return
    tally, decided = {}, []
    for number, ((text, truth), line) in enumerate(zip(cases, lines), 1):
        answer = line.split(". ", 1)[1]
        verdict = "P" if answer.startswith("PROVED") else "R" if answer.startswith("FALSE") else "N" if answer.startswith("NOT PROVED") else "U"
        tally[(truth, verdict)] = tally.get((truth, verdict), 0) + 1
        if verdict in ("P", "R"):
            decided.append(number)
        if (verdict == "P" and not truth) or (verdict == "R" and truth):
            print("BUG %d: the statement is %s but the verdict is %s\n      %s" % (number, truth, answer[:80], text))
        elif verdict in ("P", "R") and "certificate checked" not in answer:
            print("SUSPECT %d: a verdict without a checked certificate: %s\n      %s" % (number, answer[:100], text))
        elif verdict in ("N", "U"):
            print("NOTE %d: %s\n      %s" % (number, answer[:160], text))
    print("seed %d: %d statements, %d decided;" % (SEED, len(cases), len(decided)),
          ", ".join("%s %s=%d" % ("true" if k[0] else "false", k[1], v) for k, v in sorted(tally.items())))
    if CHECKER:
        check_certificates(cases, decided, certificates)


def check_certificates(cases, decided, certificates):
    """Dà al verificatore ogni certificato con le due verità e confronta con l'oracolo."""
    with open(certificates, encoding="utf-8") as source:
        statements = re.findall(r"^statement (.*)$", source.read(), re.M)
    if len(statements) != len(decided):
        print("SUSPECT: %d certificates for %d decided statements" % (len(statements), len(decided)))
        return
    path = os.path.join(WORK, "fuzz_group_homomorphisms_%d_both.cert" % SEED)
    with open(path, "w", encoding="utf-8") as out:
        for statement_text in statements:
            for claim in ("true", "false"):
                out.write("certificate permutations\nstatement %s\nclaim %s\nend\n\n" % (statement_text, claim))
    run = subprocess.run([CHECKER, path], capture_output=True, text=True, timeout=3600)
    answers = [l.split(". ", 1)[1] for l in run.stdout.splitlines() if re.match(r"\s*\d+\. ", l)]
    if len(answers) != 2 * len(statements):
        print("BUG: the checker answered %d of %d certificates" % (len(answers), 2 * len(statements)))
        return
    accepted = 0
    for k, number in enumerate(decided):
        text, truth = cases[number - 1]
        for claim, answer in ((True, answers[2 * k]), (False, answers[2 * k + 1])):
            if answer.startswith("ACCEPTED"):
                accepted += 1
                if claim != truth:
                    print("BUG %d: the checker accepted the claim %s for a statement that is %s\n      %s" % (number, claim, truth, text))
            elif claim == truth:
                print("SUSPECT %d: the checker does not accept the true claim: %s\n      %s" % (number, answer[:80], text))
    print("seed %d: %d certificates given to the checker with both claims, %d accepted" % (SEED, len(statements), accepted))


main()
