"""Fuzzing differenziale dei quozienti e dei resti di lettere legate dentro
l'enunciato, accanto alle mappe senza regola (regola 18p-182a di main.c,
capitolo 223 di checker.c), e delle congruenze che le uguaglianze già
dicono (18p-22g).

Uso:
    python3 -I fuzz_quotient_maps.py <mathresearcher> <checker> <seme> <quanti> <cartella di lavoro>

Genera enunciati di cinque famiglie, a turno, metà veri per costruzione e
metà spostati di poco (un divisore, uno scostamento, un verso, un valore):

  - parent: g da Z a Z, "per ogni j con l <= j < a, g((j - s) div d) R g(j)"
    implica lo stesso in un indice b, o nel padre del padre;
  - ring: q, u da Z a Z, "per ogni j con 0 <= j < s, q(j) = u((h + j + e) mod
    c)" implica q(f + k) = u(((h + e1) mod c + f + e2) mod c), oppure che due
    indici diversi sotto c non si incontrano;
  - rule: f da Z a Z con le regole "n <= 0 implica B = f(n)" e "n > 0
    implica K + f(n div d) = f(n)", e la tesi f(N) = V;
  - small: a da Z a Z, "0 < c, m c <= x < (m + 1) c, a(x mod c) = 1"
    implica a(x - m' c) = 1;
  - gcd: un'operazione con la regola "x, y >= 0, y != 0 implicano
    (y * (x mod y)) = (x * y)" e un passo di Euclide come tesi.

L'oracolo non chiama mai il programma e non usa il suo ragionamento:

  - rule: le regole definiscono f su tutti gli interi (per n > 0, n div d
    < n), e l'oracolo la calcola per ricorrenza: la verità della tesi è
    esatta;
  - le altre: cerca un controesempio tra le lettere in una finestra di
    interi piccoli e le mappe date da una tabella a caso su una finestra
    (costanti fuori); per gcd l'operazione si costruisce dalla regola, con
    valori a caso in (x, 0) e fuori dal dominio della regola, così la
    regola vale sempre. Un "per ogni j" si controlla su tutti i j che la
    guardia lascia, un insieme finito per lettere fissate. Un controesempio
    trovato è vero; non trovarne non prova nulla.

Poi controlla i certificati: checker da solo deve accettare ognuno di quelli
che il programma scrive; e in ogni certificato con la riga division della
famiglia parent scambia i due membri dell'ultimo confronto della tesi: se
l'enunciato scambiato è falso per l'oracolo, checker non deve accettarlo.

  - BUG: un PROVED che l'oracolo smentisce; un FALSE della famiglia rule con
    la tesi vera; un certificato scambiato accettato con l'enunciato falso;
    un passo rifiutato dal controllo indipendente (WARNING).
  - SUSPECT: un certificato giusto che checker da solo non accetta; un FALSE
    di un'altra famiglia senza un controesempio dell'oracolo.

I file vanno nella cartella di lavoro data, mai nel repository.
"""

import os
import random
import re
import subprocess
import sys

MR, CK, SEED, COUNT, WORK = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5]
rnd = random.Random(SEED)
W = 12  # finestra delle tabelle delle mappe


def ediv(a, b):
    """Il quoziente euclideo, con la convenzione di INSTRUCTION.md per b = 0."""
    if b == 0:
        return 0
    r = a % abs(b)
    return (a - r) // b


def emod(a, b):
    """Il resto euclideo, tra 0 e |b| - 1; a se b = 0."""
    return a if b == 0 else a % abs(b)


def table():
    """Una mappa a caso: una tabella su [-W, W], costante fuori."""
    values = {k: rnd.randint(-3, 3) for k in range(-W, W + 1)}
    return lambda k: values[max(-W, min(W, k))]


# =============================================================================
# Le famiglie: il testo LaTeX e la funzione che dice se un punto smentisce.
# =============================================================================

REL = {"le": ("\\le", lambda x, y: x <= y), "ge": ("\\ge", lambda x, y: x >= y)}


def tex_shift(s):
    return "" if s == 0 else " - %d" % s if s > 0 else " + %d" % (-s)


def make_parent(truthful):
    lo, s, d, rel = rnd.choice([0, 1]), rnd.choice([0, 1, 2]), rnd.choice([2, 3]), rnd.choice(["le", "ge"])
    two = rnd.random() < 0.3
    s2, d2, rel2, lo2 = s, d, rel, max(lo, 1 if two else lo)
    if two:
        lo2 = s + d * (lo + s) + 1
    if not truthful:
        # Uno spostamento di poco; spostare l in giù lascia spesso vero
        # l'enunciato (in b = l - 1 il padre può essere b stesso).
        change = rnd.choice(["s", "d", "rel", "rel"])
        if change == "s":
            s2 = s + rnd.choice([-1, 1])
        elif change == "d":
            d2 = d + 1
        else:
            rel2 = "ge" if rel == "le" else "le"
    sym, test = REL[rel]
    sym2, test2 = REL[rel2]
    inner = "(b%s) \\operatorname{div} %d" % (tex_shift(s2), d2)
    point = "(%s%s) \\operatorname{div} %d" % (inner, tex_shift(s2), d2) if two else inner
    text = ("(g \\colon \\mathbb{Z} \\to \\mathbb{Z}) \\implies \\forall a, b \\in \\mathbb{Z}\\ (\\forall j \\in \\mathbb{Z}\\ (%d \\le j < a \\implies "
            "g((j%s) \\operatorname{div} %d) %s g(j)) \\implies (%d \\le b \\land b < a \\implies g(%s) %s g(b)))"
            % (lo, tex_shift(s), d, sym, lo2, point, sym2))
    flipped = text[: text.rfind("g(%s) %s g(b)" % (point, sym2))] + "g(b) %s g(%s)))" % (sym2, point)

    def fails(rel_last):
        for _ in range(300):
            g = table()
            a = rnd.randint(-2, 10)
            if any(not test(g(ediv(j - s, d)), g(j)) for j in range(lo, a)):
                continue
            for b in range(lo2, a):
                p = ediv(b - s2, d2)
                if two:
                    p = ediv(p - s2, d2)
                if not rel_last(g(p), g(b)):
                    return True
        return False
    return text, lambda: fails(test2), (lambda: fails(lambda x, y: test2(y, x))), flipped


def make_ring(truthful):
    e, k = rnd.choice([0, 1]), rnd.choice([0, 1])
    if rnd.random() < 0.3:
        # Due indici diversi sotto c non si incontrano (la legge U); sotto
        # 2c o 3c sì.
        times = 1 if truthful else rnd.choice([2, 3])
        text = ("(q \\colon \\mathbb{Z} \\to \\mathbb{Z}) \\implies \\forall h, c, d, t \\in \\mathbb{Z}\\ (0 < c \\land 0 \\le d \\land d < t "
                "\\land t < %s \\land (h + d) \\bmod c = (h + t) \\bmod c \\land q(d) = 0 \\implies q(t) = 0)" % ("c" if times == 1 else "%dc" % times))

        def fails():
            for _ in range(400):
                h, c, d, t = rnd.randint(-4, 6), rnd.randint(1, 6), rnd.randint(0, 8), rnd.randint(0, 18)
                # q vale 0 in d e 1 altrove: una mappa qualsiasi va bene.
                if 0 <= d < t < times * c and emod(h + d, c) == emod(h + t, c):
                    return True
            return False
        return text, fails, None, None
    e1, e2, k2 = 1, k + e - 1, k
    if not truthful:
        change = rnd.choice(["e2", "k2"])
        if change == "e2":
            e2 += rnd.choice([-1, 1])
        else:
            k2 += 1
    text = ("(q \\colon \\mathbb{Z} \\to \\mathbb{Z} \\land u \\colon \\mathbb{Z} \\to \\mathbb{Z}) \\implies \\forall s, h, c, f \\in \\mathbb{Z}\\ "
            "(\\forall j \\in \\mathbb{Z}\\ (0 \\le j < s \\implies q(j) = u((h + j%s) \\bmod c)) \\implies (0 < c \\land 0 \\le f \\land f < s - %d "
            "\\implies q(f%s) = u(((h + %d) \\bmod c + f%s) \\bmod c)))"
            % ("" if e == 0 else " + %d" % e, k + 1, "" if k2 == 0 else " + %d" % k2, e1, tex_shift(-e2) if e2 else ""))

    def fails():
        for _ in range(300):
            qq, uu = table(), table()
            s, h, c, f = rnd.randint(0, 7), rnd.randint(-4, 6), rnd.randint(1, 6), rnd.randint(0, 6)
            # q costruita in modo che l'ipotesi valga, il resto a caso.
            q = lambda j, qq=qq, uu=uu, s=s, h=h, c=c: uu(emod(h + j + e, c)) if 0 <= j < s else qq(j)
            if 0 <= f < s - (k + 1) and q(f + k2) != uu(emod(emod(h + e1, c) + f + e2, c)):
                return True
        return False
    return text, fails, None, None


def make_rule(truthful):
    base, step, d = rnd.choice([0, 1]), rnd.choice([1, 2]), rnd.choice([2, 3])
    n = rnd.randint(1, 9)

    def f(x):
        return base if x <= 0 else step + f(ediv(x, d))
    v = f(n) + (0 if truthful else rnd.choice([-1, 1]))
    text = ("(f \\colon \\mathbb{Z} \\to \\mathbb{Z} \\land \\forall n \\in \\mathbb{Z}\\ (n \\le 0 \\implies %d = f(n)) \\land \\forall n \\in \\mathbb{Z}\\ "
            "(n > 0 \\implies %d + f(n \\operatorname{div} %d) = f(n))) \\implies \\forall n \\in \\mathbb{Z}\\ (n = %d \\implies f(n) = %d)"
            % (base, step, d, n, v))
    return text, (lambda: f(n) != v), None, None


def make_small(truthful):
    m = rnd.choice([0, 1])
    m2 = m if truthful else 1 - m
    text = ("(a \\colon \\mathbb{Z} \\to \\mathbb{Z}) \\implies \\forall x, c \\in \\mathbb{Z}\\ (0 < c \\land %s \\le x \\land x < %s \\land a(x \\bmod c) = 1 "
            "\\implies a(%s) = 1)" % ("0" if m == 0 else "c", "c" if m == 0 else "2c", "x" if m2 == 0 else "x - c"))

    def fails():
        for _ in range(300):
            a = table()
            c = rnd.randint(1, 6)
            x = rnd.randint(m * c, (m + 1) * c - 1)
            if a(emod(x, c)) == 1 and a(x - m2 * c) != 1:
                return True
        return False
    return text, fails, None, None


def make_gcd(truthful):
    swap = not truthful and rnd.random() < 0.5
    shift = not truthful and not swap
    text = ("(\\ast \\colon \\mathbb{Z} \\times \\mathbb{Z} \\to \\mathbb{Z} \\land \\forall x, y \\in \\mathbb{Z}\\ (x \\ge 0 \\land y \\ge 0 \\land y \\ne 0 "
            "\\implies (y \\ast (x \\bmod y)) = (x \\ast y))) \\implies \\forall a, b, x, y \\in \\mathbb{Z}\\ (x \\ge 0 \\land y > 0 \\land (x \\ast y) = "
            "(a \\ast b) \\implies (y \\ast (x \\bmod %s)) = (%s))" % ("(y + 1)" if shift else "y", "b \\ast a" if swap else "a \\ast b"))

    def fails():
        for _ in range(200):
            base, other = {}, {}

            def g(x, y, depth=0):
                # L'operazione dalla regola: valori a caso in (x, 0) e fuori.
                if x < 0 or y < 0 or depth > 40:
                    return other.setdefault((x, y), rnd.randint(-2, 2))
                if y == 0:
                    return base.setdefault(x, rnd.randint(-2, 2))
                return g(y, x % y, depth + 1)
            for _ in range(20):
                a, b, x, y = rnd.randint(-2, 6), rnd.randint(-2, 6), rnd.randint(0, 6), rnd.randint(1, 6)
                if g(x, y) != g(a, b):
                    continue
                left = g(y, emod(x, y + 1 if shift else y))
                if left != (g(b, a) if swap else g(a, b)):
                    return True
        return False
    return text, fails, None, None


FAMILIES = [("parent", make_parent), ("ring", make_ring), ("rule", make_rule), ("small", make_small), ("gcd", make_gcd)]


def certificates(path):
    """I certificati del file, uno per blocco."""
    if not os.path.exists(path):
        return []
    text = open(path, encoding="utf-8").read()
    parts = re.split(r"(?m)^(?=certificate )", text)
    return [p for p in parts if p.strip()]


def main():
    cases = []
    for k in range(COUNT):
        name, make = FAMILIES[k % len(FAMILIES)]
        truthful = rnd.random() < 0.5
        text, fails, flipped_fails, flipped = make(truthful)
        cases.append((name, truthful, text, fails, flipped_fails, flipped))
    source = os.path.join(WORK, "quotient_maps_%d.tex" % SEED)
    cert = os.path.join(WORK, "quotient_maps_%d.cert" % SEED)
    with open(source, "w", encoding="utf-8") as out:
        out.write("\\begin{enumerate}\n")
        for case in cases:
            out.write("\\item $\\displaystyle %s$\n" % case[2])
        out.write("\\end{enumerate}\n")
    result = subprocess.run([MR, "--certificates", cert, source], capture_output=True, text=True, timeout=7200)
    lines = [l.split(". ", 1)[1] for l in result.stdout.splitlines() if re.match(r"\s*\d+\. ", l)]
    if len(lines) != COUNT:
        print("BUG: the program answered %d of %d statements (exit %d)\n%s" % (len(lines), COUNT, result.returncode, result.stderr[-2000:]))
        sys.exit(1)
    for line in result.stdout.splitlines():
        if "WARNING" in line:
            print("BUG: a step failed its independent check: %s" % line)
    tally = {}
    for number, (line, (name, truthful, text, fails, _, _)) in enumerate(zip(lines, cases), 1):
        verdict = "P" if line.startswith("PROVED") else "R" if line.startswith("FALSE") else "N"
        refuted = fails()
        key = (name, verdict, "false" if refuted else "true?")
        tally[key] = tally.get(key, 0) + 1
        if verdict == "P" and refuted:
            print("BUG: statement %d (%s) proved, but the oracle refutes it: %s" % (number, name, text))
        elif verdict == "R" and name == "rule" and not refuted:
            print("BUG: statement %d (rule) refuted, but the oracle computes it true: %s" % (number, text))
        elif verdict == "R" and not refuted:
            print("SUSPECT: statement %d (%s) refuted, without a counterexample of the oracle: %s" % (number, name, text))

    # I certificati: checker da solo li accetta tutti.
    written = certificates(cert)
    check = subprocess.run([CK, cert], capture_output=True, text=True).stdout if written else ""
    if written and not re.search(r"Summary: %d certificates accepted, 0 not" % len(written), check):
        print("SUSPECT: the checker alone does not accept every certificate of the engine:\n%s" % check[-800:])

    # Lo scambio dell'ultimo confronto nei certificati division della
    # famiglia parent: un enunciato falso non si accetta.
    flips = accepted_flips = 0
    proved_parent = [c for c, line in zip(cases, lines) if c[0] == "parent" and line.startswith("PROVED")]
    parent = [w for w in written if "\nmap 103 1 " in w]
    for c, w in zip(proved_parent, parent if len(parent) == len(proved_parent) else []):
        m = re.search(r"\(lesseq (\(app \d+ \(idiv .*\)\)) (\(app \d+ \(var \d+\)\))\)\)\)\)\)\n", w)
        if not m or not c[4] or not c[4]():
            continue
        forged = w[: m.start()] + "(lesseq %s %s)))))\n" % (m.group(2), m.group(1)) + w[m.end():]
        path = os.path.join(WORK, "quotient_maps_%d_flip.cert" % SEED)
        open(path, "w", encoding="utf-8").write(forged)
        out = subprocess.run([CK, path], capture_output=True, text=True).stdout
        flips += 1
        if "ACCEPTED" in out:
            accepted_flips += 1
            print("BUG: a certificate with the last comparison swapped, false for the oracle, was accepted")
    for key in sorted(tally):
        print("%-7s %s %-6s %d" % (key[0], key[1], key[2], tally[key]))
    print("certificates: %d written, swapped and false: %d, accepted: %d" % (len(written), flips, accepted_flips))


main()
