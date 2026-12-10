"""Fuzzing differenziale dei confronti di primo grado in più lettere
(18p-20, l'eliminazione di Fourier e Motzkin, e 20i del verificatore).

Uso:
    python3 -I fuzz_linear_arithmetic.py <eseguibile> <seme> <quanti> <cartella di lavoro> [large]

Genera enunciati

    \\forall x, y, ... \\in S\\ (C)

con due o tre lettere, S tra Z, N, N_0, Q e R, e C una condizione fatta di
due, tre o quattro confronti (=, \\ne, <, \\le, >, \\ge) tra forme di primo
grado a coefficienti interi piccoli (tra i razionali e i reali anche divise
per 2 o per 3), uniti da \\land, \\lor, \\implies, \\iff e \\lnot. Una parte
delle condizioni ha la forma di un obbligo di prova, "ipotesi implica
tesi", con la tesi presa tra quelle che le ipotesi danno davvero e quelle
che ne differiscono di poco (una costante spostata di uno, un confronto
stretto al posto di uno largo), così i veri e i falsi sono frequenti tutti e
due.

L'oracolo non elimina nulla: prova la condizione, con le frazioni, in tutti
i punti di una griglia. Tra gli interi la griglia sono gli interi da -R a R
(nei loro insiemi); tra i razionali e i reali i numeri m / D nello stesso
intervallo, con D multiplo dei denominatori dei coefficienti, perché le
regioni sottili, come x - 1/2 < y < x, vi abbiano dei punti. Un punto in
cui la condizione non vale smentisce l'enunciato, sempre. Nessun punto non
lo dimostra: la griglia è finita, e una regione di controesempi lontana o
più sottile del passo le sfugge. Per questo il controesempio del programma
si controlla da sé, nell'enunciato, e quando la griglia non ne trova
nessuno quello del programma basta.

La famiglia dei numeri grandi (quinto argomento large). Il problema del 9
dicembre 2026: \\forall a \\in \\mathbb{Z}\\ (a \\ge 7 \\implies 108000 < 16100a)
non era dimostrato, perché il motore scriveva un certificato del conto che il
verificatore non poteva rifare. La famiglia genera ipotesi che danno a ogni
lettera un estremo inferiore, uno superiore, tutti e due o nessuno, stretti o
larghi, e una tesi sum c_i x_i R d, con R tra <, \\le, >, \\ge; i coefficienti
e gli estremi hanno una grandezza a caso, in cinque classi (fino a 10^3, fino
a 10^6, fino a 10^12, fino a 10^18, oltre i 64 bit), oppure sono un enunciato
piccolo moltiplicato per 10, 10^2, 10^3, 10^6, 10^9 o 10^12 (la classe
scaled). La costante d è l'estremo della forma sulla scatola delle ipotesi,
spostata di -1, 0 o 1: i veri e i falsi stanno sul confine. L'oracolo qui è
esatto, senza griglia: il minimo (o il massimo) di una forma di primo grado su
una scatola è la somma dei minimi dei suoi termini, ognuno in un estremo della
sua lettera, e tra i reali si sa anche se è raggiunto (tutti gli estremi usati
sono larghi). Una scatola vuota rende l'enunciato vero. Alla fine i conteggi
per classe: decisi, dimostrati, falsi, sul totale.

BUG: dimostrato un enunciato che la griglia smentisce; un controesempio in
cui la condizione vale; un passo scartato dal controllo indipendente.
NOTE: un enunciato tra i razionali o i reali non deciso, o deciso senza un
certificato verificato (l'eliminazione è completa tra i razionali, salvo i
tetti di righe e casi); tra gli interi un "non dimostrato" è lecito, perché
l'arrotondamento non rende il metodo completo, e si conta soltanto.
"""
import itertools
import math
import os
import random
import re
import subprocess
import sys
from fractions import Fraction

MR, SEED, COUNT, WORK = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
rnd = random.Random(SEED)
LETTERS = "xyz"

# Gli insiemi: il nome LaTeX, se sono interi, e l'estremo inferiore.
SETS = [
    (r"\mathbb{Z}", True, None),
    (r"\mathbb{Z}", True, None),
    (r"\mathbb{N}", True, 1),
    (r"\mathbb{N}_{0}", True, 0),
    (r"\mathbb{Q}", False, None),
    (r"\mathbb{R}", False, None),
]


def random_form(k, divided):
    """Una forma di primo grado: (coefficienti delle lettere, costante), con
    coefficienti razionali se divided."""
    coef = [rnd.choice([0, 0, 1, 1, -1, 2, -2, 3]) for _ in range(k)]
    if not any(coef) and rnd.random() < 0.8:
        coef[rnd.randrange(k)] = 1
    constant = rnd.randint(-4, 4)
    d = rnd.choice([2, 3]) if divided and rnd.random() < 0.3 else 1
    return [Fraction(c, d) for c in coef], Fraction(constant, d), d


def form_tex(form, d):
    """La forma in LaTeX: a x + b y + c, divisa per d con \\frac se d > 1."""
    coef, constant = form
    parts = []
    for i, c in enumerate(coef):
        c = c * d
        if c == 0:
            continue
        size = "" if abs(c) == 1 else str(abs(c))
        parts.append(("-" if c < 0 else "+") + " " + size + LETTERS[i])
    c = constant * d
    if c != 0 or not parts:
        parts.append(("-" if c < 0 else "+") + " " + str(abs(c)))
    text = " ".join(parts)
    text = text[2:] if text.startswith("+ ") else "-" + text[2:]
    return text if d == 1 else r"\frac{%s}{%d}" % (text, d)


RELATIONS = ["=", r"\ne", "<", r"\le", ">", r"\ge"]


def random_comparison(k, divided):
    left, right = random_form(k, divided), random_form(k, divided)
    return ("cmp", rnd.choice(RELATIONS), left, right)


def random_condition(k, divided, depth):
    """Un albero: ("cmp", rel, sinistra, destra) o (connettivo, figli...)."""
    if depth == 0 or rnd.random() < 0.3:
        return random_comparison(k, divided)
    kind = rnd.choice(["and", "or", "implies", "iff", "not"])
    if kind == "not":
        return ("not", random_condition(k, divided, depth - 1))
    return (kind, random_condition(k, divided, depth - 1), random_condition(k, divided, depth - 1))


def nudged(c):
    """La tesi di un obbligo, ritoccata di poco: un confronto largo reso
    stretto, o la costante di sinistra spostata di uno."""
    _, rel, (coef, constant, d), right = c
    if rel in (r"\le", r"\ge") and rnd.random() < 0.5:
        return ("cmp", "<" if rel == r"\le" else ">", (coef, constant, d), right)
    return ("cmp", rel, (coef, constant + rnd.choice([-1, 1]), d), right)


def obligation(k, divided):
    """Ipotesi implica tesi: le ipotesi sono confronti, la tesi una loro
    somma (vera), o la stessa ritoccata (spesso falsa)."""
    hypotheses = [random_comparison(k, divided) for _ in range(rnd.randint(1, 3))]
    for i, h in enumerate(hypotheses):
        if h[1] in ("=", r"\ne") and rnd.random() < 0.6:
            hypotheses[i] = ("cmp", r"\le", h[2], h[3])
    # La somma dei confronti \le o < delle ipotesi, scritta come confronto.
    usable = [h for h in hypotheses if h[1] in ("<", r"\le", ">", r"\ge")]
    if usable:
        coef, constant, strict = [Fraction(0)] * k, Fraction(0), False
        for _, rel, (lc, lk, ld), (rc, rk, rd) in usable:
            sign = 1 if rel in ("<", r"\le") else -1
            coef = [a + sign * (x - y) for a, x, y in zip(coef, lc, rc)]
            constant += sign * (lk - rk)
            strict = strict or rel in ("<", ">")
        d = 1
        for c in coef + [constant]:
            d = d * c.denominator // math.gcd(d, c.denominator)
        thesis = ("cmp", "<" if strict else r"\le", (coef, constant, d), ([Fraction(0)] * k, Fraction(0), 1))
        if rnd.random() < 0.5:
            thesis = nudged(thesis)
    else:
        thesis = random_comparison(k, divided)
    condition = hypotheses[0]
    for h in hypotheses[1:]:
        condition = ("and", condition, h)
    return ("implies", condition, thesis)


def tex(node):
    kind = node[0]
    if kind == "cmp":
        _, rel, (lc, lk, ld), (rc, rk, rd) = node
        return "%s %s %s" % (form_tex((lc, lk), ld), rel, form_tex((rc, rk), rd))
    if kind == "not":
        return r"\lnot (%s)" % tex(node[1])
    word = {"and": r"\land", "or": r"\lor", "implies": r"\implies", "iff": r"\iff"}[kind]
    return "(%s) %s (%s)" % (tex(node[1]), word, tex(node[2]))


def holds(node, point):
    """La condizione nel punto, con le frazioni: l'oracolo, che non conosce
    casi né righe."""
    kind = node[0]
    if kind == "cmp":
        _, rel, (lc, lk, _), (rc, rk, _) = node
        a = sum(c * v for c, v in zip(lc, point)) + lk
        b = sum(c * v for c, v in zip(rc, point)) + rk
        return {"=": a == b, r"\ne": a != b, "<": a < b, r"\le": a <= b, ">": a > b, r"\ge": a >= b}[rel]
    if kind == "not":
        return not holds(node[1], point)
    a, b = holds(node[1], point), holds(node[2], point)
    return {"and": a and b, "or": a or b, "implies": (not a) or b, "iff": a == b}[kind]


def denominators(node):
    if node[0] == "cmp":
        _, _, (lc, lk, _), (rc, rk, _) = node
        return [c.denominator for c in lc + rc + [lk, rk]]
    return [d for child in node[1:] for d in denominators(child)]


def lcm(values):
    out = 1
    for x in values:
        out = out * x // math.gcd(out, x)
    return out


SYMBOL = {"=": "==", r"\ne": "!=", "<": "<", r"\le": "<=", ">": ">", r"\ge": ">="}


def source(node, step):
    """La condizione come espressione Python negli interi m0, m1, m2, con
    x_i = m_i / step: ogni confronto moltiplicato per step e per il minimo
    comune multiplo dei suoi denominatori, così la griglia si prova con gli
    interi del Python, senza frazioni."""
    kind = node[0]
    if kind == "cmp":
        _, rel, (lc, lk, _), (rc, rk, _) = node
        scale = lcm(denominators(node))
        terms = ["%d*m%d" % ((a - b) * scale, i) for i, (a, b) in enumerate(zip(lc, rc)) if a != b]
        terms.append(str((lk - rk) * scale * step))
        return "(%s %s 0)" % (" + ".join(terms), SYMBOL[rel])
    if kind == "not":
        return "(not %s)" % source(node[1], step)
    a, b = source(node[1], step), source(node[2], step)
    return {"and": "(%s and %s)", "or": "(%s or %s)", "implies": "((not %s) or %s)", "iff": "(%s == %s)"}[kind] % (a, b)


def refuted_by_grid(node, k, integers, low):
    """Ritorna 1 se in un punto della griglia la condizione non vale. Tra gli
    interi la griglia sono gli interi da -R a R dei loro insiemi; tra i
    razionali i numeri m / step, con step multiplo dei denominatori."""
    if integers:
        step, reach = 1, (60 if k == 2 else 15)
    else:
        step = (4 if k == 2 else 2) * lcm(denominators(node))
        reach = max(1, (120 if k == 2 else 24) // step)
    condition = eval("lambda %s: %s" % (", ".join("m%d" % i for i in range(k)), source(node, step)))
    first = -reach * step if low is None else max(-reach * step, low)
    values = range(first, reach * step + 1)
    return any(not condition(*p) for p in itertools.product(values, repeat=k))


def make():
    k = rnd.choice([2, 2, 3])
    name, integers, low = rnd.choice(SETS)
    divided = not integers
    if rnd.random() < 0.5:
        node = obligation(k, divided)
    else:
        node = random_condition(k, divided, rnd.choice([1, 2, 2, 3]))
    statement = r"$\displaystyle \forall %s \in %s\ (%s)$" % (", ".join(LETTERS[:k]), name, tex(node))
    return statement, node, k, integers, low


def run(path, count):
    result = subprocess.run([MR, path], capture_output=True, text=True, timeout=3600)
    lines = [l.split(". ", 1)[1] for l in result.stdout.splitlines() if re.match(r"\s*\d+\. ", l)]
    if len(lines) != count or result.returncode not in (0, 1):
        print("BUG: the program answered %d of %d statements (exit %d)\n%s" % (len(lines), count, result.returncode, result.stderr[-2000:]))
        sys.exit(1)
    if "WARNING" in result.stdout:
        print("BUG: a step failed its independent check: %s" % [l for l in result.stdout.splitlines() if "WARNING" in l][0])
    return lines


# ---------------------------------------------------------------- la famiglia dei numeri grandi
CLASSES = [("1e3", 3), ("1e6", 6), ("1e12", 12), ("1e18", 18), ("beyond64", 25), ("scaled", 0)]
LARGE_SETS = [(r"\mathbb{Z}", True, None), (r"\mathbb{N}", True, 1), (r"\mathbb{N}_{0}", True, 0),
              (r"\mathbb{Q}", False, None), (r"\mathbb{R}", False, None)]


def magnitude(digits):
    """Un intero positivo con un numero di cifre a caso fino a digits."""
    return rnd.randint(1, 10 ** rnd.randint(1, digits))


def large_case():
    """Un enunciato della famiglia: (testo, classe, insieme intero, estremo dell'insieme, scatole, coefficienti,
    relazione, costante)."""
    name, digits = rnd.choice(CLASSES)
    k = rnd.choice([1, 1, 2, 3])
    set_name, integers, set_low = rnd.choice(LARGE_SETS)
    factor = rnd.choice([10, 100, 1000, 10 ** 6, 10 ** 9, 10 ** 12]) if name == "scaled" else 1
    size = (lambda: rnd.randint(1, 12)) if name == "scaled" else (lambda: magnitude(digits))
    boxes = []
    for _ in range(k):
        low = (rnd.randint(-1, 1) * size(), rnd.random() < 0.4) if rnd.random() < 0.8 else None
        high = (low[0] + size() if low else rnd.randint(-1, 1) * size(), rnd.random() < 0.4) if rnd.random() < 0.35 else None
        boxes.append([low, high])
    relation = rnd.choice(["<", r"\le", ">", r"\ge"])
    # Il segno di ogni coefficiente, quasi sempre quello che la scatola limita dalla parte che la tesi guarda:
    # altrimenti la forma non ha estremo, e l'enunciato è falso lontano dal confine.
    lower = relation in (">", r"\ge")
    coef = []
    for low, high in boxes:
        sign = rnd.choice([1, -1])
        if rnd.random() < 0.85 and (low or high or set_low is not None):
            sign = 1 if (low or (set_low is not None and integers)) else -1
            sign = sign if lower else -sign
        coef.append(sign * size())
    extreme = box_extreme(coef, boxes, integers, set_low, relation in (">", r"\ge"))
    base = extreme[0] if extreme and extreme[0] is not None else rnd.randint(-1, 1) * size()
    constant = base + rnd.choice([-1, 0, 0, 1]) * (1 if name != "scaled" else rnd.choice([1, 2]))
    if name == "scaled":
        coef = [c * factor for c in coef]
        constant *= factor
        boxes = [[(b[0][0], b[0][1]) if b[0] else None, (b[1][0], b[1][1]) if b[1] else None] for b in boxes]
    hypotheses = []
    for i, (low, high) in enumerate(boxes):
        if low:
            hypotheses.append("%s %s %d" % (LETTERS[i], ">" if low[1] else r"\ge", low[0]))
        if high:
            hypotheses.append("%s %s %d" % (LETTERS[i], "<" if high[1] else r"\le", high[0]))
    terms = []
    for i, c in enumerate(coef):
        terms.append(("-" if c < 0 else "+", ("" if abs(c) == 1 else str(abs(c))) + LETTERS[i]))
    form = ("-" if terms[0][0] == "-" else "") + terms[0][1] + "".join(" %s %s" % t for t in terms[1:])
    thesis = "%s %s %d" % (form, relation, constant)
    body = "%s \\implies %s" % (r" \land ".join(hypotheses), thesis) if hypotheses else thesis
    text = r"$\displaystyle \forall %s \in %s\ (%s)$" % (", ".join(LETTERS[:k]), set_name, body)
    return text, name, integers, set_low, boxes, coef, relation, constant


def integer_bounds(box, set_low):
    """La scatola di una lettera intera: estremi interi compresi (None se manca)."""
    low, high = box
    lo = None if not low else low[0] + (1 if low[1] else 0)
    if set_low is not None:
        lo = set_low if lo is None else max(lo, set_low)
    hi = None if not high else high[0] - (1 if high[1] else 0)
    return lo, hi


def box_extreme(coef, boxes, integers, set_low, lower):
    """L'estremo inferiore (lower) o superiore della forma sum c_i x_i sulla scatola: (valore, raggiunto), con
    valore None se infinito; None se la scatola è vuota."""
    total, reached = 0, True
    for c, box in zip(coef, boxes):
        if integers:
            lo, hi = integer_bounds(box, set_low)
            if lo is not None and hi is not None and lo > hi:
                return None
            lo, hi = ((lo, False), (hi, False))
        else:
            lo = (box[0][0], box[0][1]) if box[0] else (None, False)
            hi = (box[1][0], box[1][1]) if box[1] else (None, False)
            if lo[0] is not None and hi[0] is not None and (lo[0] > hi[0] or (lo[0] == hi[0] and (lo[1] or hi[1]))):
                return None
        bound = lo if (c > 0) == lower else hi
        if bound[0] is None:
            total = None
        elif total is not None:
            total += c * bound[0]
        reached = reached and not bound[1]
    return total, reached


def large_truth(case):
    """La verità esatta dell'enunciato della famiglia."""
    _, _, integers, set_low, boxes, coef, relation, constant = case
    lower = relation in (">", r"\ge")
    extreme = box_extreme(coef, boxes, integers, set_low, lower)
    if extreme is None:
        return True
    value, reached = extreme
    if value is None:
        return False
    strict = relation in ("<", ">")
    gap = value - constant if lower else constant - value
    return gap > 0 or (gap == 0 and (not strict or not reached))


def large_point_ok(case, text):
    """Ritorna None se il controesempio scritto in text sta negli insiemi, soddisfa le ipotesi e smentisce la
    tesi; altrimenti il problema."""
    _, _, integers, set_low, boxes, coef, relation, constant = case
    found = re.search(r"counterexample (.*?)(;|$)", text)
    if not found:
        return None
    point = dict(re.findall(r"([a-z]) = (-?\d+(?:/\d+)?)", found.group(1)))
    values = [Fraction(point.get(LETTERS[i], "0")) for i in range(len(coef))]
    for v, (low, high) in zip(values, boxes):
        if integers and (v.denominator != 1 or (set_low is not None and v < set_low)):
            return "the counterexample is outside the sets of the letters"
        if (low and (v < low[0] or (low[1] and v == low[0]))) or (high and (v > high[0] or (high[1] and v == high[0]))):
            return "the counterexample does not satisfy the hypotheses"
    form = sum(c * v for c, v in zip(coef, values))
    holds = {"<": form < constant, r"\le": form <= constant, ">": form > constant, r"\ge": form >= constant}[relation]
    return "the thesis holds at the counterexample" if holds else None


def large_main():
    cases = [large_case() for _ in range(COUNT)]
    path = os.path.join(WORK, "linear_large_%d.tex" % SEED)
    with open(path, "w", encoding="utf-8") as out:
        out.write("\\begin{enumerate}\n")
        for case in cases:
            out.write("\\item %s\n" % case[0])
        out.write("\\end{enumerate}\n")
    tally = {}
    for number, (text, case) in enumerate(zip(run(path, COUNT), cases), 1):
        truth = large_truth(case)
        verdict = "P" if text.startswith("PROVED") else "R" if text.startswith("FALSE") else "U" if text.startswith("UNSUPPORTED") else "N"
        row = tally.setdefault(case[1], {"total": 0, "true": 0, "proved": 0, "false": 0, "refuted": 0, "unsupported": 0})
        row["total"] += 1
        row["true" if truth else "false"] += 1
        row["proved"] += verdict == "P"
        row["refuted"] += verdict == "R"
        row["unsupported"] += verdict == "U"
        problem = None
        if verdict == "P" and not truth:
            problem = "BUG: proved, but the statement is false"
        elif verdict == "R" and truth:
            problem = "BUG: declared false, but the statement is true"
        elif verdict == "R":
            point = large_point_ok(case, text)
            problem = "BUG: %s" % point if point else None
        elif verdict == "P" and "certificate checked" not in text:
            problem = "NOTE: proved without a checked certificate (%s)" % text[:120]
        if problem:
            print("%s\n   %d: %s\n   %s" % (problem, number, case[0], text[:200]))
    for name, _ in CLASSES:
        row = tally.get(name)
        if row:
            print("linear large seed %d class %s: %d statements (%d true, %d false), %d proved, %d refuted, %d unsupported, %d not decided" % (
                SEED, name, row["total"], row["true"], row["false"], row["proved"], row["refuted"], row["unsupported"],
                row["total"] - row["proved"] - row["refuted"] - row["unsupported"]))


def main():
    cases = [make() for _ in range(COUNT)]
    path = os.path.join(WORK, "linear_arithmetic_%d.tex" % SEED)
    with open(path, "w", encoding="utf-8") as out:
        out.write("\\begin{enumerate}\n")
        for case in cases:
            out.write("\\item %s\n" % case[0])
        out.write("\\end{enumerate}\n")
    tally = {}
    for number, (text, (statement, node, k, integers, low)) in enumerate(zip(run(path, COUNT), cases), 1):
        refuted = refuted_by_grid(node, k, integers, low)
        verdict = "P" if text.startswith("PROVED") else "R" if text.startswith("FALSE") else "N"
        eliminated = "Fourier-Motzkin" in text
        key = (integers, not refuted, verdict, eliminated)
        tally[key] = tally.get(key, 0) + 1
        problem = None
        if verdict == "P" and refuted:
            problem = "BUG: proved, but a point of the grid refutes it"
        elif verdict == "R":
            found = re.search(r"counterexample (.*?)(;|$)", text)
            point = dict(re.findall(r"([a-z]) = (-?\d+(?:/\d+)?)", found.group(1))) if found else {}
            values = [Fraction(point.get(LETTERS[i], "0")) for i in range(k)]
            if found and (any(v.denominator != 1 for v in values) and integers or
                          any(low is not None and v < low for v in values)):
                problem = "BUG: the counterexample is outside the sets of the letters"
            elif found and holds(node, values):
                problem = "BUG: the condition holds at the counterexample %s" % found.group(1)
        if not problem and not integers and (verdict == "N" or "certificate checked" not in text):
            problem = "NOTE: not decided with an accepted certificate (%s)" % text[:120]
        if problem:
            print("%s\n   %d: %s" % (problem, number, statement))
    print("linear arithmetic seed %d:" % SEED, ", ".join(
        "%s/%s/%s%s=%d" % ("int" if i else "rat", "true?" if t else "false", v, "/FM" if e else "", n)
        for (i, t, v, e), n in sorted(tally.items())))


if len(sys.argv) > 5 and sys.argv[5] == "large":
    large_main()
else:
    main()
