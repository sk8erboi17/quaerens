"""Algebre di Lie concrete e rappresentazioni, contro sette oracoli.

Uso: python3 -I fuzz_lie.py <eseguibile> <verificatore> <seme> <quanti> <cartella> [tipo]

Si generano <quanti> enunciati per ogni tipo, o solo per il [tipo] dato. Gli
oracoli non chiamano il programma: la verità è decisa da come l'enunciato è
costruito.

  - sums: somme dirette di algebre classiche, scritte con i loro nomi o come
    insiemi \\{X | X^T S + S X = 0\\} con S = P^T D P e P una matrice intera
    invertibile a caso. Ogni addendo ha una forma normale (tipo di radici,
    forma reale, dimensione del centro), scritta qui: due somme sono isomorfe
    se e solo se le forme normali coincidono, e semplicità, dimensione e centro
    si leggono da lì.
  - patterns: spazi di matrici con zeri fissati dal complemento di un preordine
    sulle posizioni, o di un ordine stretto. Risolubilità, nilpotenza, centro e
    derivata si leggono dal preordine: classi, componenti, catene.
  - orders: confronti tra dimensioni per ogni n, con ordini a n + b. La verità
    si decide con le formule chiuse delle dimensioni, qui, su n = 1, ..., 60 e
    come identità di polinomi.
  - spaces: la dimensione di un insieme definito da equazioni lineari a caso tra
    X, X^T, \\overline{X}, X^* e la traccia, contata qui per eliminazione con
    frazioni esatte, anche quando non è un'algebra di Lie.
  - characters: rappresentazioni scritte a caso con somme, prodotti, duali e
    potenze. Il carattere viene dalla formula di Weyl, dividendo il numeratore
    alternante per i fattori del denominatore; le componenti si leggono nel
    numeratore del prodotto. Né il programma né il verificatore fanno così.
  - letters: decomposizioni di V_{(a,b)} \\otimes V_{\\nu} e disuguaglianze tra
    dimensioni, con a e b lettere. La verità si legge su una finestra di valori
    più ampia dei pesi di \\nu, oltre la quale la regola non cambia.
  - algebras: formule su un'algebra semisemplice qualunque e due pesi dominanti,
    provate su A_1, A_2, B_2, A_3, G_2 e tutti i pesi piccoli.

Righe stampate: BUG se il verdetto è sbagliato, o se il verificatore da solo
accetta un certificato con la risposta o la sorgente cambiate in modo da dire il
falso. In fondo, quanti enunciati di ogni tipo sono stati decisi.
"""
from fractions import Fraction
from itertools import combinations, combinations_with_replacement, product as cartesian
from pathlib import Path
import random
import re
import subprocess
import sys

R, C = r"\mathbb{R}", r"\mathbb{C}"


def matrix(rows):
    return r"\begin{pmatrix} " + r" \\ ".join(" & ".join(str(x) for x in r) for r in rows) + r" \end{pmatrix}"


# --- sums: ogni voce ha il LaTeX, gli addendi semplici (forma, tipo, rango) e la
# dimensione del centro. Le forme: c compatta, s spezzata, x complessa vista come
# reale, oppure un nome proprio per le altre. ---

def forms(p, q):
    """La forma normale di so(p,q), con p + q da 3 a 6."""
    p, q = max(p, q), min(p, q)
    return {(3, 0): [("c", "A", 1)], (2, 1): [("s", "A", 1)], (4, 0): [("c", "A", 1)] * 2, (3, 1): [("x", "A", 1)],
            (2, 2): [("s", "A", 1)] * 2, (5, 0): [("c", "B", 2)], (4, 1): [("so41", "B", 2)], (3, 2): [("s", "B", 2)],
            (6, 0): [("c", "A", 3)], (5, 1): [("so51", "A", 3)], (4, 2): [("su22", "A", 3)], (3, 3): [("s", "A", 3)]}[p, q]


def congruent(rng, p, q):
    """\\{X | X^T S + S X = 0\\} con S congruente a diag(I_p, -I_q)."""
    n = p + q
    a = [[int(i == j) for j in range(n)] for i in range(n)]
    for _ in range(rng.randint(1, 3)):
        i, j = rng.sample(range(n), 2)
        k = rng.choice([-1, 1, 2])
        a[i] = [x + k * y for x, y in zip(a[i], a[j])]
    d = [1] * p + [-1] * q
    s = matrix([[sum(a[k][i] * d[k] * a[k][j] for k in range(n)) for j in range(n)] for i in range(n)])
    return rf"\{{X \in {R}^{{{n} \times {n}}} \mid X^{{T}}{s}+{s}X = 0\}}"


def summand(rng, small):
    """Un'algebra reale a caso: (LaTeX, addendi, centro, è un insieme)."""
    kind = rng.randrange(11)
    n = rng.choice([2, 2, 3] if small else [2, 3, 4])
    if kind == 0:
        return rf"\mathfrak{{su}}({n})", [("c", "A", n - 1)], 0
    if kind == 1:
        return rf"\mathfrak{{sl}}({n},{R})", [("s", "A", n - 1)], 0
    if kind == 2:
        p, q = rng.choice([(3, 0), (2, 1), (1, 2), (3, 1), (2, 2), (4, 0)] if small else [(5, 0), (4, 1), (3, 2), (5, 1), (4, 2), (3, 3), (2, 3), (6, 0)])
        return (rf"\mathfrak{{so}}({p},{q})" if q else rf"\mathfrak{{so}}({p})"), forms(p, q), 0
    if kind == 3:
        p, q = rng.choice([(3, 0), (2, 1), (1, 2), (3, 1), (2, 2)])
        return congruent(rng, p, q), forms(p, q), 0
    if kind == 4:
        k = rng.choice([1, 1, 2] if small else [1, 2, 3])
        return rf"\mathfrak{{sp}}({k},{R})", [("s", "ABC"[k - 1], k)], 0
    if kind == 5:
        k = rng.choice([1, 1, 2] if small else [1, 2, 3])
        return rf"\mathfrak{{sp}}({k})", [("c", "ABC"[k - 1], k)], 0
    if kind == 6:
        k = rng.choice([2, 2, 3])
        return rf"\mathfrak{{sl}}({k},{C})_{{{R}}}", [("x", "A", k - 1)], 0
    if kind == 7:
        k = rng.choice([1, 2, 3])
        return rf"\mathfrak{{u}}({k})", [("c", "A", k - 1)] if k > 1 else [], 1
    if kind == 8:
        k = rng.choice([1, 2, 3])
        return rf"\mathfrak{{gl}}({k},{R})", [("s", "A", k - 1)] if k > 1 else [], 1
    if kind == 9:
        k = rng.randint(1, 3)
        return rf"{R}^{{{k}}}", [], k
    return r"\mathfrak{su}(2,1)", [("su21", "A", 2)], 0


def size(kind, letter, rank):
    d = {"A": rank * (rank + 2), "B": rank * (2 * rank + 1), "C": rank * (2 * rank + 1)}[letter]
    return 2 * d if kind == "x" else d


def direct_sum(rng, small):
    parts = [summand(rng, small) for _ in range(rng.choice([1, 1, 2, 3] if small else [1, 1, 2]))]
    simple = sorted(f for p in parts for f in p[1])
    return r" \oplus ".join(p[0] for p in parts), simple, sum(p[2] for p in parts)


def complexified(simple):
    return sorted((letter, rank) for kind, letter, rank in simple for _ in range(2 if kind == "x" else 1))


def sums(rng):
    small = rng.random() < 0.7
    a, sa, ca = direct_sum(rng, small)
    what = rng.randrange(6)
    if what < 3:
        for _ in range(rng.choice([1, 40])):          # spesso un secondo membro della stessa dimensione
            b, sb, cb = direct_sum(rng, small)
            if sum(size(*f) for f in sa) + ca == sum(size(*f) for f in sb) + cb:
                break
        if rng.random() < 0.3:
            b, sb, cb = a, sa, ca
        if what == 2:
            return rf"({a})_{{{C}}} \cong_{{{C}}} ({b})_{{{C}}}", complexified(sa) == complexified(sb) and ca == cb
        return rf"{a} \cong_{{{R}}} {b}", sa == sb and ca == cb
    if what == 3:
        name = rng.choice(["Simple", "Semisimple", "Reductive", "Solvable", "Abelian", "Nilpotent"])
        over = rng.random() < 0.4
        count = len(complexified(sa)) if over else len(sa)
        truth = {"Simple": count == 1 and not ca, "Semisimple": not ca, "Reductive": True}.get(name, not sa)
        return rf"\operatorname{{{name}}}({'(' + a + ')_{' + C + '}' if over else a})", truth
    if what == 4:
        d = sum(size(*f) for f in sa) + ca
        guess = d + rng.choice([0, 0, 1, -1])
        return rf"\operatorname{{dim}}({a}) = {guess}", guess == d
    guess = ca + rng.choice([0, 0, 1])
    return rf"\operatorname{{dim}}(Z({a})) = {guess}", guess == ca


# --- patterns ---

def closure(n, pairs):
    p = set(pairs) | {(i, i) for i in range(n)}
    while True:
        new = {(i, l) for i, j in p for k, l in p if j == k} - p
        if not new:
            return p
        p |= new


def patterns(rng):
    n = rng.randint(2, 5)
    p = closure(n, {(rng.randrange(n), rng.randrange(n)) for _ in range(rng.randint(0, 2 * n))})
    classes = {frozenset(j for j in range(n) if (i, j) in p and (j, i) in p) for i in range(n)}
    strict = rng.random() < 0.35
    used = {(i, j) for i, j in p if not strict or (j, i) not in p}
    group, over = {i: i for i in range(n)}, rng.choice([R, C])
    for i, j in p:                                     # componenti connesse
        a, b = group[i], group[j]
        group = {k: a if v == b else v for k, v in group.items()}
    holes = [(i + 1, j + 1) for i in range(n) for j in range(n) if (i, j) not in used]
    rng.shuffle(holes)
    where = r" \land ".join(rf"X_{{{i},{j}}} = 0" for i, j in holes)
    g = rf"\{{X \in {over}^{{{n} \times {n}}}" + (r" \mid " + where if holes else "") + r"\}"
    chain = any((i, j) in used and (j, k) in used for i in range(n) for j in range(n) for k in range(n)) if strict else None
    name = rng.choice(["Solvable", "Nilpotent", "Abelian", "Reductive", "Semisimple", "dim", "center", "derived"])
    if name in ("dim", "center", "derived"):
        if strict and name != "dim":
            name = "dim"
        d = {"dim": len(used), "center": len(set(group.values())), "derived": len(p) - len(classes)}[name]
        guess = d + rng.choice([0, 0, 1, -1])
        inner = {"dim": g, "center": f"Z({g})", "derived": f"[{g},{g}]"}[name]
        return rf"\operatorname{{dim}}_{{{over}}}({inner}) = {guess}", guess == d
    flat = all(len(c) == 1 for c in classes)
    if strict:
        truth = {"Solvable": True, "Nilpotent": True, "Abelian": not chain, "Reductive": not chain, "Semisimple": not used}[name]
    else:
        truth = {"Solvable": flat, "Nilpotent": len(p) == n, "Abelian": len(p) == n, "Reductive": all((j, i) in p for i, j in p), "Semisimple": False}[name]
    return rf"\operatorname{{{name}}}({g})", truth


# --- orders ---

ORDERS = [  # LaTeX con M l'ordine, dimensione reale come polinomio in m: (m^2, m, 1)
    (rf"\mathfrak{{su}}(M)", (1, 0, -1)), (rf"\mathfrak{{u}}(M)", (1, 0, 0)), (rf"\mathfrak{{so}}(M)", (Fraction(1, 2), Fraction(-1, 2), 0)),
    (rf"\mathfrak{{sl}}(M,{R})", (1, 0, -1)), (rf"\mathfrak{{gl}}(M,{C})", (2, 0, 0)), (rf"\mathfrak{{sl}}(M,{C})", (2, 0, -2)),
    (rf"\mathfrak{{so}}(M,{C})", (1, -1, 0)), (rf"\mathfrak{{sp}}(M,{R})", (2, 1, 0)), (rf"\mathfrak{{sp}}(M)", (2, 1, 0)), (rf"\mathfrak{{sp}}(M,{C})", (4, 2, 0)),
    (rf"\{{A \in {R}^{{M \times M}} \mid A^{{T}} = A\}}", (Fraction(1, 2), Fraction(1, 2), 0)),
    (rf"\{{A \in {C}^{{M \times M}} \mid A^{{*}} = A \land \operatorname{{tr}}(A) = 0\}}", (1, 0, -1)),
    (rf"\{{A \in {C}^{{M \times M}} \mid A^{{T}} = -A \land \overline{{A}} = A\}}", (Fraction(1, 2), Fraction(-1, 2), 0)),
    (rf"\{{A \in {C}^{{M \times M}} \mid 2A^{{T}} = A\}}", (0, 0, 0)),
]


def orders(rng):
    left, value, low = [], [Fraction(0)] * 3, rng.choice([1, 1, 1, 2, 3])
    for _ in range(rng.choice([1, 1, 2])):
        name, (u, v, w) = rng.choice(ORDERS)
        a, b = rng.choice([(1, 0), (1, 0), (2, 0), (1, 1), (2, 1), (1, -1), (2, -1)])
        if a + b < 1 and low == 1:
            a, b = 1, 0
        order = ("" if a == 1 else str(a)) + "n" + (f"{b:+d}" if b else "")
        k = rng.choice([1, 1, 2])
        left.append(("" if k == 1 else rf"{k} \cdot ") + rf"\operatorname{{dim}}_{{{R}}}({name.replace('M', order)})")
        for i, c in enumerate((u * a * a, 2 * u * a * b + v * a, u * b * b + v * b + w)):
            value[i] += k * c
    if rng.random() < 0.5:
        value[rng.randrange(3)] += rng.choice([-1, 1, Fraction(1, 2)])
        spoiled = True
    else:
        spoiled = False
    relation, latex = rng.choice([("=", "="), ("=", "="), ("=", "="), (">", ">"), (">=", r"\ge"), ("<=", r"\le")])
    # value è il secondo membro; la differenza dal primo è quella aggiunta sopra.
    exact = lambda n: sum(eval_order(t, n) for t in left)
    right = lambda n: value[0] * n * n + value[1] * n + value[2]
    compare = {"=": lambda x, y: x == y, ">": lambda x, y: x > y, ">=": lambda x, y: x >= y, "<=": lambda x, y: x <= y}[relation]
    truth = all(compare(exact(n), right(n)) for n in range(low, 61)) and (not spoiled or relation != "=")
    text = "".join((("+" if q > 0 else "-") + (rf"\frac{{{abs(q).numerator}}}{{{abs(q).denominator}}}" if q.denominator > 1 else str(abs(q))) + t)
                   for q, t in zip(value, (r"n^{2}", "n", "")) if q) or "0"
    text = text.lstrip("+")
    body = "+".join(left) + f" {latex} {text}"
    return rf"\forall n \in \mathbb{{N}}\ (" + (rf"n \ge {low} \implies " if low > 1 else "") + body + ")", truth


def eval_order(term, n):
    """La dimensione reale di un addendo di orders per un n dato."""
    k = int(m.group(1)) if (m := re.match(r"(\d) \\cdot ", term)) else 1
    body = term[term.index("_") :]
    body = body[len(rf"_{{{R}}}(") : -1]
    for name, (u, v, w) in ORDERS:
        pattern = re.escape(name).replace("M", "ORDER", 1).replace("M", r"\1").replace("ORDER", r"(\d*n(?:[+-]\d)?)")
        if (m := re.fullmatch(pattern, body)):
            a = re.match(r"(\d*)n([+-]\d)?", m.group(1))
            order = int(a.group(1) or 1) * n + int(a.group(2) or 0)
            return k * (u * order * order + v * order + w)
    raise ValueError(term)


# --- spaces ---

def rank(rows):
    rows, r = [list(x) for x in rows], 0
    for c in range(len(rows[0]) if rows else 0):
        p = next((i for i in range(r, len(rows)) if rows[i][c]), None)
        if p is None:
            continue
        rows[r], rows[p] = rows[p], rows[r]
        rows[r] = [x / rows[r][c] for x in rows[r]]
        for i in range(len(rows)):
            if i != r and rows[i][c]:
                f = rows[i][c]
                rows[i] = [x - f * y for x, y in zip(rows[i], rows[r])]
        r += 1
    return r


def spaces(rng):
    n, over = rng.randint(1, 3), rng.choice([R, C, C])
    parts = 2 if over == C else 1
    unknown = parts * n * n

    def variable(i, j, form):
        """La parte reale e immaginaria di X, X^T, conj X o X^* in posizione i, j."""
        if form in ("t", "s"):
            i, j = j, i
        re_, im = [Fraction(0)] * unknown, [Fraction(0)] * unknown
        re_[i * n + j] = Fraction(1)
        if parts == 2:
            im[n * n + i * n + j] = Fraction(-1 if form in ("c", "s") else 1)
        return re_, im

    latex = {"x": "A", "t": "A^{T}", "c": r"\overline{A}", "s": "A^{*}"}
    rows, conditions = [], []
    for _ in range(rng.choice([1, 1, 2])):
        kind = rng.randrange(4)
        if kind == 0:
            conditions.append(r"\operatorname{tr}(A) = 0")
            for part in range(parts):
                rows.append([Fraction(0)] * unknown)
                for i in range(n):
                    rows[-1][part * n * n + i * n + i] = Fraction(1)
            continue
        d = [[rng.choice([0, 0, 1, 1, -1, 2]) for _ in range(n)] for _ in range(n)]
        f, g = rng.choice("xtcs"), rng.choice("xtcs")
        plain = kind == 1
        k = rng.choice([1, -1, 2, "i"])
        if k == "i" and parts == 1:
            k = 1
        term = {1: "", -1: "-"}.get(k, str(k))
        # condizione: f(A) D = k g(A), oppure f(A) = k g(A)
        conditions.append(latex[f] + ("" if plain else matrix(d)) + " = " + term + latex[g])
        for i in range(n):
            for j in range(n):
                a, b = [Fraction(0)] * unknown, [Fraction(0)] * unknown
                for l in range(n):
                    c = int(l == j) if plain else d[l][j]
                    if c:
                        u, v = variable(i, l, f)
                        a = [x + c * y for x, y in zip(a, u)]
                        b = [x + c * y for x, y in zip(b, v)]
                u, v = variable(i, j, g)
                if k == "i":
                    u, v = [-x for x in v], u
                else:
                    u, v = [k * x for x in u], [k * x for x in v]
                rows += [[x - y for x, y in zip(a, u)], [x - y for x, y in zip(b, v)]]
    d = unknown - rank(rows)
    guess = d + rng.choice([0, 0, 0, 1, -1])
    return rf"\operatorname{{dim}}_{{{R}}}(\{{A \in {over}^{{{n} \times {n}}} \mid {rf' {chr(92)}land '.join(conditions)}\}}) = {guess}", guess == d


# --- characters, letters, algebras: rappresentazioni. Un peso è l'elenco dei suoi valori
# sulle coradici semplici; la riga i della matrice di Cartan è la radice semplice i. ---

CARTAN = {
    "A1": [[2]], "A2": [[2, -1], [-1, 2]], "B2": [[2, -2], [-1, 2]], "C2": [[2, -1], [-2, 2]], "G2": [[2, -1], [-3, 2]],
    "A3": [[2, -1, 0], [-1, 2, -1], [0, -1, 2]], "B3": [[2, -1, 0], [-1, 2, -2], [0, -1, 2]], "C3": [[2, -1, 0], [-1, 2, -1], [0, -2, 2]],
}
ROOTS, KNOWN = {}, {}


def reflect(kind, i, w):
    return tuple(x - w[i] * y for x, y in zip(w, CARTAN[kind][i]))


def orbit(kind, w):
    """I punti dell'orbita di w sotto il gruppo di Weyl, con il segno di un cammino fino a loro."""
    seen, todo = {w: 1}, [w]
    for v in todo:
        for i in range(len(w)):
            u = reflect(kind, i, v)
            if u not in seen:
                seen[u] = -seen[v]
                todo.append(u)
    return seen


def roots(kind):
    """Le radici positive come pesi: quelle dell'orbita delle semplici che sono somme di semplici."""
    if kind not in ROOTS:
        r = len(CARTAN[kind])
        found = {tuple(int(i == j) for j in range(r)) for i in range(r)}
        while True:
            new = set()
            for c in found:
                w = [sum(c[i] * CARTAN[kind][i][j] for i in range(r)) for j in range(r)]
                for i in range(r):
                    d = tuple(x - (w[i] if j == i else 0) for j, x in enumerate(c))
                    if min(d) >= 0:
                        new.add(d)
            if new <= found:
                break
            found |= new
        ROOTS[kind] = [tuple(sum(c[i] * CARTAN[kind][i][j] for i in range(r)) for j in range(r)) for c in sorted(found)]
    return ROOTS[kind]


def character(kind, weight):
    """Il carattere di V_weight dalla formula di Weyl: il numeratore alternante diviso per ogni 1 - e^{-radice}."""
    if (kind, weight) not in KNOWN:
        top = orbit(kind, tuple(x + 1 for x in weight))
        value = {tuple(x - 1 for x in w): s for w, s in top.items()}
        for a in roots(kind):
            quotient, todo = {}, set(value)
            while todo:
                # l'inizio di una stringa: nessun peso rimasto sopra di lui
                w = todo.pop()
                up = tuple(x + y for x, y in zip(w, a))
                line = [w]
                while True:
                    higher = [k for k in range(1, 60) if tuple(x + k * y for x, y in zip(w, a)) in todo]
                    if not higher:
                        break
                    w = tuple(x + higher[-1] * y for x, y in zip(w, a))
                carry = 0
                while True:
                    carry += value.get(w, 0)
                    todo.discard(w)
                    if carry:
                        quotient[w] = carry
                    w = tuple(x - y for x, y in zip(w, a))
                    if not carry and not any(tuple(x - k * y for x, y in zip(w, a)) in todo for k in range(60)):
                        break
            value = quotient
        KNOWN[kind, weight] = value
    return KNOWN[kind, weight]


def product(p, q):
    out = {}
    for a, m in p.items():
        for b, n in q.items():
            c = tuple(x + y for x, y in zip(a, b))
            out[c] = out.get(c, 0) + m * n
    return out


def total(parts):
    out = {}
    for p in parts:
        for w, m in p.items():
            out[w] = out.get(w, 0) + m
    return {w: m for w, m in out.items() if m}


def components(kind, value):
    """I pesi massimi delle componenti: il numeratore di Weyl di value, letto nella camera dominante."""
    r = len(CARTAN[kind])
    numerator = product(value, {tuple(x - 1 for x in w): s for w, s in orbit(kind, (1,) * r).items()})
    return {w: m for w, m in numerator.items() if m and min(w) >= 0}


def irreducible(kind, weight):
    text = ",".join(map(str, weight))
    text = f"V_{{({text})}}" if len(CARTAN[kind]) > 1 else f"V_{{{text}}}"
    return text if kind in ("A1", "A2") else text + f"^{{{kind[0]}_{{{kind[1]}}}}}"


def small(rng, kind, high=2):
    return tuple(rng.choice([0, 0, 1, 1, high]) for _ in CARTAN[kind])


def expression(rng, kind, depth):
    """Una rappresentazione a caso, con il suo carattere."""
    choice = rng.randint(0, 5) if depth else 0
    if choice in (0, 1):
        w = small(rng, kind)
        return irreducible(kind, w), character(kind, w)
    a, p = expression(rng, kind, depth - 1)
    if choice == 2:
        return f"({a})^{{*}}", {tuple(-x for x in w): m for w, m in p.items()}
    if choice == 5 and sum(p.values()) < 12:
        k, sign = rng.choice([2, 3]), rng.choice([1, -1])
        rows = [w for w, m in p.items() for _ in range(m)]
        value = {}
        for pick in (combinations_with_replacement if sign == 1 else combinations)(rows, k):
            w = tuple(map(sum, zip(*pick)))
            value[w] = value.get(w, 0) + 1
        return (r"\operatorname{Sym}" if sign == 1 else r"\Lambda") + f"^{{{k}}}({a})", value
    b, q = expression(rng, kind, depth - 1)
    if choice == 3 or sum(p.values()) * sum(q.values()) > 3000:
        return rf"({a} \oplus {b})", total([p, q])
    return rf"({a} \otimes {b})", product(p, q)


def written(kind, parts):
    return r" \oplus ".join(rf"{'(' if m > 1 and kind not in ('A1', 'A2') else ''}{irreducible(kind, w)}{')' if m > 1 and kind not in ('A1', 'A2') else ''}" + (rf"^{{\oplus {m}}}" if m > 1 else "") for w, m in parts)


def characters(rng):
    kind = rng.choice(["A1", "A1", "A2", "A2", "B2", "C2", "G2", "A3", "B3", "C3"])
    text, value = expression(rng, kind, 2 if len(CARTAN[kind]) < 3 else 1)
    form = rng.randint(0, 5)
    if form <= 1:
        parts = components(kind, value)
        if len(parts) > 14:
            return characters(rng)
        if form and parts:
            w = rng.choice(list(parts))
            other = tuple(max(0, x + rng.choice([-1, 0, 1])) for x in w)
            parts[w] -= 1
            parts[other] = parts.get(other, 0) + 1
        parts = {w: m for w, m in parts.items() if m}
        truth = total([{v: m * n for v, n in character(kind, w).items()} for w, m in parts.items()]) == value
        parts = list(parts.items())
        rng.shuffle(parts)
        return (rf"{text} \cong {written(kind, parts)}", truth) if parts else characters(rng)
    if form == 2:
        d = sum(value.values()) + rng.choice([0, 0, 1, -1])
        return rf"\operatorname{{dim}}({text}) = {d}", d == sum(value.values())
    if form == 3 and value:
        w = rng.choice(list(value))
        if rng.random() < 0.3:
            w = tuple(x + rng.choice([-1, 0, 1]) for x in w)
        m = value.get(w, 0)
        n = max(0, m + rng.choice([0, 0, 1, -1]))
        point = "(" + ",".join(map(str, w)) + ")" if len(w) > 1 else str(w[0])
        return rf"\operatorname{{mult}}_{{{text}}}({point}) = {n}", n == m
    if form == 4:
        parts = components(kind, value)
        return rf"\operatorname{{Irreducible}}({text})", sum(parts.values()) == 1
    other, second = expression(rng, kind, 1)
    if rng.random() < 0.5:
        return rf"\operatorname{{wt}}({text}) = \{{-\mu \mid \mu \in \operatorname{{wt}}({text})\}}", set(value) == {tuple(-x for x in w) for w in value}
    return rf"\forall \mu \in \operatorname{{wt}}({text})\ (\mu \in \operatorname{{wt}}({other}))" if len(CARTAN[kind]) > 1 else rf"\operatorname{{wt}}({text}) = \operatorname{{wt}}({other})", set(value) <= set(second) if len(CARTAN[kind]) > 1 else set(value) == set(second)


def affine(name, c):
    return name if not c else f"{name}{c:+d}"


def letters(rng):
    """Una regola di decomposizione con le lettere, o una disuguaglianza tra dimensioni: la verità si legge su una finestra."""
    kind = rng.choice(["A1", "A1", "A2", "A2", "B2", "G2"])
    r = len(CARTAN[kind])
    names = ["a", "b"][:r]
    start = [rng.randint(0, 3) for _ in names]
    low = [rng.choice([0, 0, 1, 2]) for _ in names]          # ipotesi: nome >= low
    window = list(cartesian(range(13 if r == 1 else 6), repeat=r))
    guard = r" \land ".join(rf"{x} \ge {k}" for x, k in zip(names, low) if k)
    weight = lambda shift: irreducible(kind, [affine(x, c) for x, c in zip(names, shift)])
    head = rf"\forall {','.join(names)} \in \mathbb{{N}}_{{0}}\ ("
    inside = lambda t: all(x >= k for x, k in zip(t, low))
    form = rng.randint(0, 4)
    if form <= 2:
        fixed = small(rng, kind, 2 if r == 1 else 1)
        shifts = {tuple(s + x for s, x in zip(start, w)): m for w, m in character(kind, fixed).items()}
        if form:
            w = rng.choice(list(shifts))
            shifts[w] -= 1
            if form == 2:
                w = tuple(x + rng.choice([-1, 0, 1]) for x in w)
                shifts[w] = shifts.get(w, 0) + 1
        shifts = {w: m for w, m in shifts.items() if m}
        if not shifts or any(x + k < 0 for w in shifts for x, k in zip(w, low)) or len(shifts) > 14:
            return letters(rng)
        truth = True
        for t in window:
            if inside(t) and truth:
                left = components(kind, product(character(kind, tuple(x + s for x, s in zip(t, start))), character(kind, fixed)))
                right = {tuple(x + s for x, s in zip(t, w)): m for w, m in shifts.items()}
                truth = left == right
        body = rf"{weight(start)} \otimes {irreducible(kind, fixed)} \cong {written(kind, [(tuple(affine(x, c) for x, c in zip(names, w)), m) for w, m in shifts.items()])}"
    else:
        shift = [rng.randint(-1, 2) for _ in names]
        if any(x + k < 0 for x, k in zip(shift, low)):
            return letters(rng)
        size = lambda t, c: sum(character(kind, tuple(x + y for x, y in zip(t, c))).values())
        factor, word, test = rng.choice([1, 2, 3]), *rng.choice([(r"\le", lambda x, y: x <= y), ("<", lambda x, y: x < y), (r"\ne", lambda x, y: x != y)])
        truth = all(test(size(t, start), factor * size(t, shift)) for t in window if inside(t))
        body = rf"\operatorname{{dim}}({weight(start)}) {word} {factor} \cdot \operatorname{{dim}}({weight(shift)})"
    return head + (rf"{guard} \implies {body}" if guard else body) + ")", truth


def algebras(rng):
    """Una formula su un'algebra semisemplice qualunque: vera se lo è per cinque tipi e tutti i pesi piccoli."""
    first, second = r"\mu", r"\nu"
    theta = lambda kind, w: tuple(-x for x in min(orbit(kind, w), key=lambda v: sum(x * y for x, y in zip(v, height(kind)))))
    plus = lambda a, b: tuple(x + y for x, y in zip(a, b))
    terms = [(rf"V_{{{first}}}", lambda k, m, n: m), (rf"V_{{{second}}}", lambda k, m, n: n), (rf"V_{{{first}}}^{{*}}", lambda k, m, n: theta(k, m)),
             (rf"V_{{-w_{{0}}{second}}}", lambda k, m, n: theta(k, n)), (rf"V_{{{first}+{second}}}", lambda k, m, n: plus(m, n)),
             (rf"V_{{{first}-w_{{0}}{second}}}^{{*}}", lambda k, m, n: plus(theta(k, m), n)), (rf"V_{{2{first}}}", lambda k, m, n: plus(m, m)), (rf"V_{{{second}+{first}}}^{{**}}", lambda k, m, n: plus(m, n))]

    def atom():
        choice = rng.randint(0, 6)
        (a, f), (b, g) = rng.choice(terms), rng.choice(terms)
        if choice == 0:
            return r"-I \in W(\mathfrak{g})", lambda k, m, n: k in ("A1", "B2", "G2")
        if choice == 1:
            return rf"\operatorname{{wt}}({a}) = \operatorname{{wt}}({b})", lambda k, m, n: f(k, m, n) == g(k, m, n)
        if choice == 2:
            return rf"\operatorname{{wt}}({a}) = \{{-\lambda \mid \lambda \in \operatorname{{wt}}({b})\}}", lambda k, m, n: f(k, m, n) == theta(k, g(k, m, n))
        if choice == 3:
            (c, h), (d, e) = rng.choice(terms), rng.choice(terms)
            # Il prodotto di due irriducibili determina la coppia: Rajan, unicità della decomposizione, per algebre semplici.
            return rf"{a} \otimes {b} \cong {c} \otimes {d}", lambda k, m, n: sorted(x for x in (f(k, m, n), g(k, m, n)) if any(x)) == sorted(x for x in (h(k, m, n), e(k, m, n)) if any(x))
        return rf"{a} \cong {b}", lambda k, m, n: f(k, m, n) == g(k, m, n)

    def formula(depth):
        choice = rng.randint(0, 4) if depth else 0
        if choice == 0:
            return atom()
        (a, f), (b, g) = formula(depth - 1), formula(depth - 1)
        if choice == 1:
            return rf"\lnot ({a})", lambda k, m, n: not f(k, m, n)
        if choice == 2:
            return rf"({a}) \land ({b})", lambda k, m, n: f(k, m, n) and g(k, m, n)
        if choice == 3:
            return rf"({a} \implies {b})", lambda k, m, n: not f(k, m, n) or g(k, m, n)
        return rf"({a} \iff {b})", lambda k, m, n: f(k, m, n) == g(k, m, n)

    text, value = formula(2)
    window = {1: 6, 2: 3, 3: 2}
    truth = all(value(k, m, n) for k in ("A1", "A2", "B2", "A3", "G2") for m in cartesian(range(window[len(CARTAN[k])]), repeat=len(CARTAN[k])) for n in cartesian(range(window[len(CARTAN[k])]), repeat=len(CARTAN[k])))
    if not truth and rng.random() < 0.7:
        return algebras(rng)          # le formule false sono molte di più: se ne tiene una parte
    return rf"\forall \mathfrak{{g}} \in \mathbf{{LieAlg}}_{{{C}}}\ \forall {first},{second} \in \operatorname{{Dom}}(\mathfrak{{g}})\ (\operatorname{{Semisimple}}(\mathfrak{{g}}) \implies {text})", truth


def height(kind):
    """Un funzionale positivo su tutte le radici positive: la somma dei valori sulle coradici, pesata."""
    if kind not in KNOWN:
        r = len(CARTAN[kind])
        KNOWN[kind] = next(c for c in cartesian(range(1, 12), repeat=r) if all(sum(x * y for x, y in zip(c, CARTAN[kind][i])) > 0 for i in range(r)))
    return KNOWN[kind]


KINDS = {"sums": sums, "patterns": patterns, "orders": orders, "spaces": spaces, "characters": characters, "letters": letters, "algebras": algebras}


def verdicts(text):
    out = []
    for line in re.findall(r"^\s*\d+\. (.*)$", text, re.M):
        out.append(True if line.startswith("PROVED") else False if line.startswith("FALSE") else None)
    return out


def main():
    program, checker, seed, count, folder = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), Path(sys.argv[5])
    folder.mkdir(parents=True, exist_ok=True)
    bugs, forged, tried = 0, 0, 0
    for kind in [sys.argv[6]] if len(sys.argv) > 6 else KINDS:
        rng = random.Random(f"{kind} {seed}")
        decided = [0, 0, 0]
        kept = []
        for start in range(0, count, 25):
            batch = [KINDS[kind](rng) for _ in range(min(25, count - start))]
            source, certificates = folder / f"{kind}.tex", folder / f"{kind}.cert"
            source.write_text("\\begin{enumerate}\n" + "".join(rf"\item $\displaystyle {f}$" + "\n" for f, _ in batch) + "\\end{enumerate}\n")
            certificates.unlink(missing_ok=True)
            run = subprocess.run([program, "--certificates", str(certificates), str(source)], capture_output=True, text=True)
            answers = verdicts(run.stdout)
            if len(answers) != len(batch):
                print("BUG", kind, "the program answered", len(answers), "of", len(batch), "statements; exit", run.returncode)
                bugs += 1
                continue
            for (formula, truth), answer in zip(batch, answers):
                decided[0 if answer is None else 1 if answer else 2] += 1
                if answer is not None and answer != truth:
                    print("BUG", kind, "truth", truth, "answer", answer, formula)
                    bugs += 1
            text = certificates.read_text() if certificates.exists() else ""
            kept += [c for c in re.findall(r"certificate lie-(?:algebra|representations)\n.*?^end\n", text, re.S | re.M)]
        # Falsi: la risposta rovesciata, con il corpo intatto o con un numero cambiato, e la
        # sorgente di un enunciato con l'altra risposta.
        rng.shuffle(kept)
        for i, c in enumerate(kept[: 2 * count // 5]):
            answer = re.search(r"^answer (true|false)$", c, re.M).group(1)
            turned = re.sub(r"^answer .*$", "answer " + ("false" if answer == "true" else "true"), c, flags=re.M)
            forgeries = [turned]
            numbers = [m for m in re.finditer(r"(?<=[ /])-?\d+", c) if m.start() > c.index("\n", c.index("source")) and c.rfind("\n", 0, m.start()) != c.find("\nanswer")]
            for m in rng.sample(numbers, min(3, len(numbers))):
                changed = c[: m.start()] + str(int(m.group()) + rng.choice([-1, 1, 2])) + c[m.end():]
                forgeries.append(re.sub(r"^answer .*$", "answer " + ("false" if answer == "true" else "true"), changed, flags=re.M))
            other = next((d for d in kept[i + 1:] if f"\nanswer {answer}\n" not in d), None)
            if other:
                line = lambda t: re.search(r"^source .*$", t, re.M).group()
                forgeries.append(c.replace(line(c), line(other)))
            for f in forgeries:
                path = folder / "forged.cert"
                path.write_text(f)
                tried += 1
                run = subprocess.run([checker, str(path)], capture_output=True, text=True)
                if run.returncode == 0:
                    print("BUG the checker accepted a forged certificate:", f[:3000])
                    forged += 1
        print(f"{kind}: {decided[1]} proved, {decided[2]} refuted, {decided[0]} without an answer; {len(kept)} certificates")
    print(f"seed {seed}: {bugs} BUG, {forged} forged certificates accepted of {tried}")
    return 1 if bugs or forged else 0


if __name__ == "__main__":
    sys.exit(main())
