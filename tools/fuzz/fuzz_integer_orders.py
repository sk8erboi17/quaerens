"""Fuzzing differenziale delle relazioni d'ordine sugli interi (18p-18) e
dell'induzione scritta con il quantificatore (18n-2).

Uso:
    python3 -I fuzz_integer_orders.py orders <eseguibile> <seme> <quanti> <cartella di lavoro>
    python3 -I fuzz_integer_orders.py inductions <eseguibile> <seme> <quanti> <cartella di lavoro>

orders genera enunciati con una sola variabile intera n,

    [\\lnot] [\\lnot] (\\forall | \\exists) n \\in S\\ (C)

con S tra Z, N e N0, a volte senza un numero, e C fatta di uno, due o tre
confronti (=, \\neq, <, \\le, >, \\ge) tra polinomi a coefficienti interi,
legati da \\land, \\lor e \\implies. L'oracolo è esatto e non usa il ragionamento
del motore: con il limite di Lagrange, ogni radice reale di un polinomio
a_d x^d + ... + a_0 sta in |x| <= max(1, (|a_0| + ... + |a_{d-1}|) / |a_d|);
oltre il più grande di questi limiti (e dell'estremo e dei punti tolti di S)
nessuna differenza cambia segno, quindi C ha lo stesso valore in ogni intero,
e basta provare gli interi fino a lì, più uno per parte.

inductions genera "per ogni n" con un confronto tra potenze, fattoriali,
somme e polinomi, scritto in due modi: con un insieme qualsiasi tra Z, N e
N0, a volte con l'ipotesi n \\ge b o n > b, e nella forma più semplice,
\\forall n \\in \\mathbb{N}_{0}\\ (C), \\forall n \\in \\mathbb{N}\\ (C) o
\\forall n \\in \\mathbb{N}\\ (n \\ge b \\implies C). Le due forme devono avere
lo stesso esito quando lo hanno tutte e due (PROVED o FALSE). L'oracolo calcola C con i numeri esatti per gli n dal
caso base in su, fino a WINDOW valori: un DIMOSTRATO con un n che lo smentisce
lì è un BUG, e così un controesempio che non lo è o non sta nell'insieme.

BUG: dimostrato un enunciato falso, dichiarato falso un enunciato vero, un
controesempio sbagliato o fuori dall'insieme, un passo scartato dal controllo
indipendente. MISMATCH: le due forme di inductions hanno esiti opposti, o lo
stesso esito con controesempi diversi. NOTE: in orders un esito senza
certificato verificato quando C ha una relazione d'ordine (con soli = e
\neq l'enunciato va alle regole sui quantificatori, senza certificato), o
un enunciato non deciso.
"""
import math
import os
import random
import re
import subprocess
import sys
from fractions import Fraction

MODE, MR, SEED, COUNT, WORK = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5]
rnd = random.Random(SEED)
WINDOW = 60
RELATIONS = {"=": lambda a, b: a == b, r"\neq": lambda a, b: a != b, "<": lambda a, b: a < b,
             r"\le": lambda a, b: a <= b, ">": lambda a, b: a > b, r"\ge": lambda a, b: a >= b}


def poly_tex(c):
    """Il polinomio con coefficienti c (c[i] davanti a n^i), in LaTeX."""
    parts = []
    for degree in range(len(c) - 1, -1, -1):
        a = c[degree]
        if a == 0:
            continue
        body = "" if degree == 0 else ("n" if degree == 1 else "n^{%d}" % degree)
        size = abs(a)
        text = (str(size) if size != 1 or degree == 0 else "") + body
        parts.append(("- " if a < 0 else "+ ") + text)
    if not parts:
        return "0"
    first = parts[0]
    return (("-" + first[2:]) if first.startswith("- ") else first[2:]) + "".join(" " + p for p in parts[1:])


def poly_value(c, x):
    return sum(a * x ** i for i, a in enumerate(c))


def lagrange_bound(c):
    """Un intero oltre il quale il polinomio c non ha radici reali."""
    while c and c[-1] == 0:
        c = c[:-1]
    if len(c) <= 1:
        return 0
    return max(1, math.ceil(Fraction(sum(abs(a) for a in c[:-1]), abs(c[-1]))))


def run(path, count):
    """Le righe dei verdetti del programma su path, una per enunciato."""
    result = subprocess.run([MR, path], capture_output=True, text=True, timeout=3600)
    lines = [l.split(". ", 1)[1] for l in result.stdout.splitlines() if re.match(r"\s*\d+\. ", l)]
    if len(lines) != count or result.returncode not in (0, 1):
        print("BUG: the program answered %d of %d statements (exit %d)\n%s" % (len(lines), count, result.returncode, result.stderr[-2000:]))
        sys.exit(1)
    if "WARNING" in result.stdout:
        print("BUG: a step failed its independent check: %s" % [l for l in result.stdout.splitlines() if "WARNING" in l][0])
    return lines


def outcome(text):
    return "P" if text.startswith("PROVED") else "R" if text.startswith("FALSE") else "N" if text.startswith("NOT PROVED") else "U"


def counterexample(text):
    found = re.search(r"counterexample n = (-?\d+)", text)
    return int(found.group(1)) if found else None


def write(path, items):
    with open(path, "w", encoding="utf-8") as out:
        out.write("\\begin{enumerate}\n")
        for item in items:
            out.write("\\item %s\n" % item)
        out.write("\\end{enumerate}\n")


# --- orders -------------------------------------------------------------------

def make_order():
    """Un enunciato di orders: (negazioni, per ogni?, insieme, condizione)."""
    low = rnd.choice([None, 1, 0])
    holes = sorted(rnd.sample(range(-4, 6), rnd.choice([0, 0, 0, 1, 2])))
    if low is not None:
        holes = [h for h in holes if h >= low]
    atoms = []
    for _ in range(rnd.choice([1, 1, 2, 2, 3])):
        left = [rnd.randint(-5, 5) for _ in range(rnd.choice([2, 3, 3, 4]))]
        right = [rnd.randint(-5, 5) for _ in range(rnd.choice([1, 2, 3]))]
        atoms.append((left, rnd.choice(list(RELATIONS)), right))
    joins = [rnd.choice([r"\land", r"\lor", r"\implies"]) for _ in atoms[1:]]
    return rnd.choice([0, 0, 1, 1, 2]), rnd.random() < 0.5, (low, holes), atoms, joins


def order_set_tex(where):
    low, holes = where
    base = r"\mathbb{Z}" if low is None else r"\mathbb{N}" if low == 1 else r"\mathbb{N}_{0}"
    return base + ((r" \setminus \{%s\}" % ", ".join(str(h) for h in holes)) if holes else "")


def order_tex(case):
    negations, every, where, atoms, joins = case
    text = "%s %s %s" % (poly_tex(atoms[0][0]), atoms[0][1], poly_tex(atoms[0][2]))
    for (left, relation, right), join in zip(atoms[1:], joins):
        text = "(%s) %s (%s %s %s)" % (text, join, poly_tex(left), relation, poly_tex(right))
    quantified = r"%s n \in %s\ (%s)" % (r"\forall" if every else r"\exists", order_set_tex(where), text)
    return r"\lnot " * negations + quantified


def order_condition(case, x):
    _, _, _, atoms, joins = case
    value = RELATIONS[atoms[0][1]](poly_value(atoms[0][0], x), poly_value(atoms[0][2], x))
    for (left, relation, right), join in zip(atoms[1:], joins):
        other = RELATIONS[relation](poly_value(left, x), poly_value(right, x))
        value = value and other if join == r"\land" else value or other if join == r"\lor" else (not value) or other
    return value


def order_members(case):
    """Gli interi dell'insieme da provare: oltre di loro nulla cambia."""
    _, _, (low, holes), atoms, _ = case
    bound = max([lagrange_bound([a - (right[i] if i < len(right) else 0) for i, a in enumerate(left + [0] * len(right))])
                 for left, _, right in atoms] + [abs(h) for h in holes] + [1]) + 1
    start = -bound if low is None else low
    return [x for x in range(start, bound + 1) if x not in holes]


def orders():
    cases = [make_order() for _ in range(COUNT)]
    path = os.path.join(WORK, "fuzz_integer_orders_%d.tex" % SEED)
    write(path, ["$\\displaystyle %s$" % order_tex(case) for case in cases])
    tally = {}
    for number, (case, text) in enumerate(zip(cases, run(path, len(cases))), 1):
        negations, every, _, _, _ = case
        members = order_members(case)
        quantified = all(order_condition(case, x) for x in members) if every else any(order_condition(case, x) for x in members)
        truth = quantified != (negations % 2 == 1)
        verdict = outcome(text)
        tally[(truth, verdict)] = tally.get((truth, verdict), 0) + 1
        problem = None
        if verdict == "P" and not truth:
            problem = "BUG: proved, but it is false"
        elif verdict == "R" and truth:
            problem = "BUG: declared false, but it is true"
        elif verdict == "R" and counterexample(text) is not None:
            x, (low, holes) = counterexample(text), case[2]
            # Il controesempio di "per ogni" non soddisfa C, quello di "non esiste" sì.
            if (low is not None and x < low) or x in holes or order_condition(case, x) == every:
                problem = "BUG: n = %d is not a counterexample" % x
        elif verdict in ("P", "R") and "certificate checked" not in text and any(a[1] not in ("=", r"\neq") for a in case[3]):
            problem = "NOTE: decided without an accepted certificate (%s)" % text[:80]
        elif verdict in ("N", "U"):
            problem = "NOTE: not decided (%s)" % text[:100]
        if problem:
            print("%s\n   %d: %s" % (problem, number, order_tex(case)))
    print("orders seed %d:" % SEED, ", ".join("%s/%s=%d" % ("true" if k[0] else "false", k[1], v) for k, v in sorted(tally.items())))


# --- inductions -----------------------------------------------------------------

def make_induction():
    """Un enunciato di inductions: (sinistra, relazione, destra, forma, b)."""
    sides = [
        ("2^{n}", lambda n: Fraction(2) ** n), ("3^{n}", lambda n: Fraction(3) ** n), ("n!", lambda n: Fraction(math.factorial(n))),
        ("2^{n} + n", lambda n: Fraction(2) ** n + n), (r"\sum_{k=1}^{n} k^{2}", lambda n: Fraction(sum(k * k for k in range(1, n + 1)))),
        (r"\sum_{k=1}^{n} 2^{k}", lambda n: Fraction(2 ** (n + 1) - 2)), (r"\sum_{k=1}^{n} k", lambda n: Fraction(n * (n + 1), 2)),
        (r"\prod_{k=1}^{n} 2", lambda n: Fraction(2) ** n)]
    closed = [
        (r"\frac{n(n+1)}{2}", lambda n: Fraction(n * (n + 1), 2)), (r"2^{n+1} - 2", lambda n: Fraction(2 ** (n + 1) - 2)),
        (r"\frac{n(n+1)(2n+1)}{6}", lambda n: Fraction(n * (n + 1) * (2 * n + 1), 6))]
    left = rnd.choice(sides)
    if rnd.random() < 0.3:
        right = rnd.choice(closed)
        shift = rnd.choice([0, 0, 1, -1])
        if shift:
            right = ("%s %s %d" % (right[0], "+" if shift > 0 else "-", abs(shift)), (lambda f, s: lambda n: f(n) + s)(right[1], shift))
    else:
        c = [rnd.randint(-3, 6) for _ in range(rnd.choice([2, 3, 4]))]
        right = (poly_tex(c), (lambda c: lambda n: Fraction(poly_value(c, n)))(c))
    return left, rnd.choice(["=", "<", r"\le", ">", r"\ge"]), right, rnd.randrange(6), rnd.randint(0, 6)


def induction_forms(case):
    """Le due scritture e il caso base: (una forma qualsiasi, la forma più semplice, caso base)."""
    left, relation, right, form, b = case
    claim = "%s %s %s" % (left[0], relation, right[0])
    sets = [(r"\mathbb{N}", 1), (r"\mathbb{N}_{0}", 0), (r"\mathbb{Z}", None)]
    name, low = sets[form % 3]
    if form < 3 and low is not None:
        formal, base = r"\forall n \in %s\ (%s)" % (name, claim), low
    elif form % 2:
        formal, base = r"\forall n \in %s\ (n > %d \implies %s)" % (name, b - 1, claim), max(b, low if low is not None else b)
    else:
        formal, base = r"\forall n \in %s\ (n \ge %d \implies %s)" % (name, b, claim), max(b, low if low is not None else b)
    if base in (0, 1):
        plain = r"\forall n \in %s\ (%s)" % (r"\mathbb{N}_{0}" if base == 0 else r"\mathbb{N}", claim)
    else:
        plain = r"\forall n \in \mathbb{N}\ (n \ge %d \implies %s)" % (base, claim)
    return formal, plain, base


def induction_holds(case, n):
    left, relation, right, _, _ = case
    return RELATIONS[relation](left[1](n), right[1](n))


def inductions():
    cases = [make_induction() for _ in range(COUNT)]
    forms = [induction_forms(case) for case in cases]
    formal_path = os.path.join(WORK, "fuzz_formal_inductions_%d.tex" % SEED)
    plain_path = os.path.join(WORK, "fuzz_plain_inductions_%d.tex" % SEED)
    write(formal_path, ["$\\displaystyle %s$" % f[0] for f in forms])
    write(plain_path, ["$\\displaystyle %s$" % f[1] for f in forms])
    tally = {}
    for number, (case, (formal, _, base), text, plain) in enumerate(zip(cases, forms, run(formal_path, len(cases)), run(plain_path, len(cases))), 1):
        failing = next((n for n in range(base, base + WINDOW) if not induction_holds(case, n)), None)
        verdict, other = outcome(text), outcome(plain)
        tally[(failing is None, verdict)] = tally.get((failing is None, verdict), 0) + 1
        problem = None
        if verdict == "P" and failing is not None:
            problem = "BUG: proved, but n = %d is a counterexample" % failing
        elif verdict == "R" and counterexample(text) is not None:
            x = counterexample(text)
            if x < base or induction_holds(case, x):
                problem = "BUG: n = %d is not a counterexample" % x
        if not problem and verdict in ("P", "R") and other in ("P", "R") and (verdict != other or counterexample(text) != counterexample(plain)):
            problem = "MISMATCH: %s, in the plain form %s" % (text[:70], plain[:70])
        if problem:
            print("%s\n   %d: %s" % (problem, number, formal))
    print("inductions seed %d:" % SEED, ", ".join("%s/%s=%d" % ("holds" if k[0] else "fails", k[1], v) for k, v in sorted(tally.items())))


orders() if MODE == "orders" else inductions()
