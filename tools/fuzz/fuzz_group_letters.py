"""Fuzzing differenziale delle lettere su tutti i gruppi (\\mathbf{Grp}).

Uso: python3 -I fuzz_group_letters.py <eseguibile> <seme> <quanti> <cartella di lavoro> [<checker>]

La famiglia è quella della regola 45d e del capitolo 105 di main.c (sezione
5.36 di INSTRUCTION.md): enunciati con in testa \\exists G \\in \\mathbf{Grp} o
\\forall G \\in \\mathbf{Grp} (anche sotto \\lnot, anche con due lettere), e
sotto una proprietà di G: abeliano, ciclico, l'ordine, il numero degli
elementi di un periodo, un sottogruppo di un ordine, tutti i sottogruppi
normali, il centro, il derivato. Gli enunciati sono generati a caso.

L'oracolo è scritto qui e non chiama mai il programma. Ha il suo catalogo:
TUTTI i gruppi di ordine al più 15 a meno di isomorfismo, costruiti a modo
suo (interi modulo n, coppie per i prodotti diretti, coppie (k, s) per i
diedrali e per Z_3 \\rtimes Z_4, matrici complesse per Q_8, tuple per A_4),
e calcola la proprietà su ciascuno. Un "esiste" con un esempio nel catalogo
è vero, un "per ogni" con un controesempio è falso; altrimenti l'oracolo
non sa (il catalogo è finito), e un verdetto del programma lì è SUSPECT, da
guardare a mano. Il programma cerca tra gruppi suoi, scritti come
permutazioni: i due cataloghi coprono gli stessi gruppi fino all'ordine 15.

BUG: un verdetto contrario all'oracolo, o un certificato con la verità
sbagliata accettato dal verificatore.
SUSPECT: un verdetto che l'oracolo non sa confermare, o senza certificato.
Un "per ogni" dimostrato dal capitolo 106 (una tautologia come "abeliano
implica abeliano", con la proprietà come atomo opaco) è SUSPECT per
costruzione: l'oracolo, con un catalogo finito, non conferma un "per ogni".
NOTE: un esempio o un controesempio che l'oracolo conosce e il programma
non trova.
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


# IL CATALOGO DELL'ORACOLO: (elementi, prodotto, neutro).

def cyclic(n):
    return (list(range(n)), lambda a, b: (a + b) % n, 0)


def direct(a, b):
    return ([(x, y) for x in a[0] for y in b[0]], lambda p, q: (a[1](p[0], q[0]), b[1](p[1], q[1])), (a[2], b[2]))


def dihedral(w):
    return ([(k, s) for k in range(w) for s in range(2)],
            lambda x, y: ((x[0] + (-y[0] if x[1] else y[0])) % w, (x[1] + y[1]) % 2), (0, 0))


def dicyclic12():
    # Z_3 \rtimes Z_4: (a, b)(c, d) = (a + (-1)^b c, b + d), a mod 3, b mod 4.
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


GROUPS = catalog()


def period(g, x):
    k, y = 1, x
    while y != g[2]:
        y = g[1](y, x)
        k += 1
    return k


def inverse(g, x):
    return next(y for y in g[0] if g[1](x, y) == g[2])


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
    return found


def normal(g, h):
    return all(g[1](g[1](inverse(g, x), y), x) in h for x in g[0] for y in h)


# LE PROPRIETÀ: (testo con la lettera G, calcolo). k è una costante scelta a caso.

def properties():
    k = rnd.choice([1, 2, 3, 4, 5, 6, 8, 12])
    return [
        ("\\forall x, y \\in G\\ (x y = y x)", lambda g: all(g[1](x, y) == g[1](y, x) for x in g[0] for y in g[0])),
        ("\\exists x \\in G\\ \\forall y \\in G\\ (y \\in \\langle x \\rangle)", lambda g: any(len(closure(g, [x])) == len(g[0]) for x in g[0])),
        ("|G| = %d" % k, lambda g: len(g[0]) == k),
        ("|\\{x \\in G \\mid |x| = 2\\}| = %d" % (k % 8), lambda g: sum(1 for x in g[0] if period(g, x) == 2) == k % 8),
        ("\\exists x \\in G\\ (|x| = %d)" % k, lambda g: any(period(g, x) == k for x in g[0])),
        ("\\exists H \\le G\\ (|H| = %d)" % k, lambda g: any(len(h) == k for h in subgroups(g))),
        ("\\forall H \\le G\\ (H \\trianglelefteq G)", lambda g: all(normal(g, h) for h in subgroups(g))),
        ("|\\{x \\in G \\mid \\forall y \\in G\\ (x y = y x)\\}| = %d" % (k % 5), lambda g: sum(1 for x in g[0] if all(g[1](x, y) == g[1](y, x) for y in g[0])) == k % 5),
        ("|\\langle \\{x^{-1} y^{-1} x y \\mid x, y \\in G\\} \\rangle| = %d" % (k % 4),
         lambda g: len(closure(g, [g[1](g[1](inverse(g, x), inverse(g, y)), g[1](x, y)) for x in g[0] for y in g[0]])) == k % 4),
    ]


def statement():
    """Un enunciato e il verdetto che l'oracolo sa dare: True, False o None."""
    props = properties()
    a, fa = rnd.choice(props)
    b, fb = rnd.choice(properties())
    shape = rnd.randrange(4)
    if shape == 0:      # esiste G con a e b
        text = "\\exists G \\in \\mathbf{Grp}\\ (%s \\land %s)" % (a, b)
        return text, (True if any(fa(g) and fb(g) for g in GROUPS) else None)
    if shape == 1:      # per ogni G, a implica b
        text = "\\forall G \\in \\mathbf{Grp}\\ (%s \\implies %s)" % (a, b)
        return text, (False if any(fa(g) and not fb(g) for g in GROUPS) else None)
    if shape == 2:      # non per ogni G, a
        text = "\\lnot \\forall G \\in \\mathbf{Grp}\\ (%s)" % a
        return text, (True if any(not fa(g) for g in GROUPS) else None)
    # due lettere: esistono G_1, G_2 dello stesso ordine, uno con a e l'altro senza
    text = ("\\exists G_{1}, G_{2} \\in \\mathbf{Grp}\\ (|G_{1}| = |G_{2}| \\land %s \\land \\lnot %s)"
            % (a.replace("G", "G_{1}"), a.replace("G", "G_{2}")))
    found = any(len(g[0]) == len(h[0]) and fa(g) and not fa(h) for g in GROUPS for h in GROUPS)
    return text, (True if found else None)


def main():
    cases = [statement() for _ in range(COUNT)]
    path = os.path.join(WORK, "fuzz_group_letters_%d.tex" % SEED)
    with open(path, "w", encoding="utf-8") as out:
        out.write("\\begin{enumerate}\n")
        for text, truth in cases:
            out.write("\\item $\\displaystyle %s$\n" % text)
        out.write("\\end{enumerate}\n")
    certificates = os.path.join(WORK, "fuzz_group_letters_%d.cert" % SEED)
    run = subprocess.run([MR, "--certificates", certificates, path], capture_output=True, text=True, timeout=7200)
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
            if truth is None:
                print("SUSPECT %d: the oracle does not know, and the verdict is %s\n      %s" % (number, answer[:80], text))
            elif (verdict == "P") != truth:
                print("BUG %d: the statement is %s but the verdict is %s\n      %s" % (number, truth, answer[:80], text))
            elif "certificate checked" not in answer:
                print("SUSPECT %d: a verdict without a checked certificate: %s\n      %s" % (number, answer[:100], text))
        elif truth is not None:
            print("NOTE %d: the oracle knows the statement is %s, the program says %s\n      %s" % (number, truth, answer[:120], text))
    print("seed %d: %d statements, %d decided;" % (SEED, len(cases), len(decided)),
          ", ".join("%s %s=%d" % ({True: "true", False: "false", None: "unknown"}[k[0]], k[1], v) for k, v in sorted(tally.items(), key=str)))
    if CHECKER:
        check_certificates(cases, decided, certificates)


def check_certificates(cases, decided, certificates):
    """Dà al verificatore ogni certificato con le due verità e confronta con l'oracolo."""
    with open(certificates, encoding="utf-8") as source:
        kinds = re.findall(r"^certificate (\S+)\nstatement (.*)$", source.read(), re.M)
    if len(kinds) != len(decided):
        print("SUSPECT: %d certificates for %d decided statements" % (len(kinds), len(decided)))
        return
    # Le dimostrazioni del capitolo 106 (certificate group-orders) non hanno
    # una verità da scambiare: le controlla il programma stesso, e qui si
    # danno al verificatore solo i certificati permutations.
    decided = [number for number, (kind, _) in zip(decided, kinds) if kind == "permutations"]
    statements = [text for kind, text in kinds if kind == "permutations"]
    path = os.path.join(WORK, "fuzz_group_letters_%d_both.cert" % SEED)
    with open(path, "w", encoding="utf-8") as out:
        for statement_text in statements:
            for claim in ("true", "false"):
                out.write("certificate permutations\nstatement %s\nclaim %s\nend\n\n" % (statement_text, claim))
    run = subprocess.run([CHECKER, path], capture_output=True, text=True, timeout=7200)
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
                if truth is not None and claim != truth:
                    print("BUG %d: the checker accepted the claim %s for a statement that is %s\n      %s" % (number, claim, truth, text))
            elif claim == truth:
                print("SUSPECT %d: the checker does not accept the true claim: %s\n      %s" % (number, answer[:80], text))
    print("seed %d: %d certificates given to the checker with both claims, %d accepted (each exactly once expected)" % (SEED, len(statements), accepted))


main()
