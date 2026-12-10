r"""Fuzzing differenziale dei confronti con quozienti in più lettere reali
(18p-29a di main.c, i denominatori tolti caso per caso sui loro segni, e
20i-g-1 di checker.c).

Uso:
    python3 -I fuzz_cleared_denominators.py <eseguibile> <seme> <quanti> <cartella di lavoro> [<checker>]

Genera enunciati

    \forall a, b, ... \in \mathbb{R}\ (H \implies C)

con tre, quattro, cinque o sei lettere, in cui i confronti hanno quozienti
con denominatori polinomiali. Quelli veri nascono da disuguaglianze vere tra
polinomi moltiplicate o divise per quantità di segno noto: il segno lo
dicono le ipotesi (b > 0, d < 0), o un denominatore come b^2 + 1 che non è
mai zero. Le famiglie:

    div       P R Q diviso per D, con il verso rovesciato se D < 0;
    cross     a d R b c e a/b R c/d, con il verso del segno di b d;
    owner     t - (s/d) c > 0 e t/c > s/d, come nell'esempio del
              proprietario, con c e d di segni scelti a caso;
    identity  la somma, la differenza, il prodotto e il quoziente di due
              frazioni, dove i denominatori non sono zero;
    mediant   (a + c)/(b + d) tra a/b e c/d;
    equiv     P/D R Q se e solo se P R Q D (verso di D);
    nested    1/(1/x + 1/y) e a/(b/c);
    transitive  a/b R c/d e c/d R f/g danno a/b R f/g: vero sui valori, ma a
              denominatori tolti chiede prodotti di tre fattori, e misura
              dove il metodo si ferma;
    positive_sum  a/b + c/d > 0 con a, b e c, d di segni concordi;
    reciprocal  a/b + b/a >= 2 con a b > 0, o con a e b dello stesso segno
              (18p-28b: il quadrato (a - b)^2 per un'ipotesi positiva);
    product   0 < x < y e 0 < u < v danno x u < y v, e tre positivi danno un
              prodotto positivo (18p-28b: prodotti di due e di tre ipotesi).

A volte una lettera di un numeratore è sostituita con una forma di primo
grado nelle altre (a diventa a + 2h): l'enunciato resta vero, con più
monomi.

Poi, per circa metà degli enunciati, una perturbazione che li rende quasi
sempre falsi: il verso della tesi rovesciato, un'ipotesi di segno tolta,
rovesciata o allargata (> diventa \ge, il denominatore può valere zero),
una tesi stretta da un'ipotesi larga, un coefficiente cambiato.

L'oracolo è indipendente dal programma: calcola l'enunciato con le frazioni
esatte, con la convenzione dei libri e del programma (un termine che divide
per zero non ha valore, e un confronto con un membro senza valore è falso).
Prova tutti i punti con le lettere tra 0, 1, -1, 2, -2 (fino a cinque
lettere; con sei, un campione) e un campione di punti con frazioni. Un
punto in cui le ipotesi valgono e la tesi no smentisce l'enunciato, sempre;
nessun punto non lo dimostra.

BUG: dimostrato un enunciato che un punto dell'oracolo smentisce; un
controesempio del programma in cui l'enunciato vale, o non è ben scritto;
un passo scartato dal controllo indipendente (WARNING).
NOTE: un enunciato vero per costruzione dichiarato falso con un
controesempio giusto (allora sbaglia il generatore, non il programma).
In fondo i conti: decisi, dimostrati, falsi, e i non decisi con i motivi.

Con il quinto argomento, l'eseguibile del verificatore (checker.c compilato
da solo), si prova anche il verificatore: dai certificati con la voce
cleared scritti dal programma nascono dei mutanti, l'enunciato con un
confronto stretto o largo, i membri scambiati, = al posto di \ne, un
estremo di un insieme cambiato, un numero più grande di uno, un quoziente
capovolto, oppure un moltiplicatore di una voce combine cambiato. Per ogni
mutante che il verificatore ACCETTA l'oracolo calcola l'enunciato mutato
(letto dalla notazione dei certificati, con le stesse frazioni esatte): un
punto che lo smentisce vuol dire che il verificatore ha accettato il falso,
BUG.
"""
import itertools
import os
import random
import re
import subprocess
import sys
from fractions import Fraction as Fr

MR, SEED, COUNT, WORK = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
CHECKER = sys.argv[5] if len(sys.argv) > 5 else None
rnd = random.Random(SEED)

# Le lettere: niente e (il numero di Nepero), i (l'unità immaginaria), o, l.
POOL = "abcdfghkmnpqrstuvwxyz"


# ---------------------------------------------------------------- espressioni
# Un'espressione è una tupla: ("num", Fr), ("var", nome), ("neg", x),
# ("add", x, y), ("sub", x, y), ("mul", x, y), ("div", x, y), ("pow", x, k).
# Una condizione: ("lt", l, r), ("le", l, r), ("eq", l, r), ("ne", l, r),
# ("and", f, g), ("or", f, g), ("implies", f, g), ("iff", f, g), ("not", f).

def num(n):
    return ("num", Fr(n))


def var(x):
    return ("var", x)


def add(x, y):
    return ("add", x, y)


def sub(x, y):
    return ("sub", x, y)


def mul(x, y):
    return ("mul", x, y)


def div(x, y):
    return ("div", x, y)


def value(e, at):
    """Il valore esatto di e nel punto at, o None se un divisore è zero."""
    kind = e[0]
    if kind == "num":
        return e[1]
    if kind == "var":
        return at[e[1]]
    if kind == "neg":
        a = value(e[1], at)
        return None if a is None else -a
    if kind == "pow":
        a = value(e[1], at)
        return None if a is None else a ** e[2]
    a, b = value(e[1], at), value(e[2], at)
    if a is None or b is None:
        return None
    if kind == "add":
        return a + b
    if kind == "sub":
        return a - b
    if kind == "mul":
        return a * b
    if b == 0:
        return None
    return a / b


def holds(f, at):
    """La verità della condizione f nel punto at (confronto senza valore: falso)."""
    kind = f[0]
    if kind in ("lt", "le", "eq", "ne"):
        a, b = value(f[1], at), value(f[2], at)
        if a is None or b is None:
            return False
        return {"lt": a < b, "le": a <= b, "eq": a == b, "ne": a != b}[kind]
    if kind == "not":
        return not holds(f[1], at)
    a, b = holds(f[1], at), holds(f[2], at)
    return {"and": a and b, "or": a or b, "implies": (not a) or b, "iff": a == b}[kind]


PREC = {"add": 1, "sub": 1, "neg": 2, "mul": 3, "div": 4, "pow": 5, "num": 6, "var": 6}


def tex(e, need=0):
    """e in LaTeX, con le parentesi dove la precedenza le chiede."""
    kind = e[0]
    if kind == "num":
        n = e[1]
        body = str(n.numerator) if n.denominator == 1 else r"\frac{%d}{%d}" % (abs(n.numerator), n.denominator)
        if n < 0 and n.denominator != 1:
            body = "-" + body
        return r"\left(%s\right)" % body if n < 0 and need > 1 else body
    if kind == "var":
        return e[1]
    if kind == "div":
        return r"\frac{%s}{%s}" % (tex(e[1]), tex(e[2]))
    if kind == "pow":
        body = "%s^{%d}" % (tex(e[1], 6), e[2])
    elif kind == "neg":
        body = "-" + tex(e[1], 3)
    elif kind == "mul":
        body = r"%s \cdot %s" % (tex(e[1], 3), tex(e[2], 4))
    else:
        body = "%s %s %s" % (tex(e[1], 1), "+" if kind == "add" else "-", tex(e[2], 2))
    # Un "-" dopo un operatore va tra parentesi: il lettore non legge "a + -b".
    if kind == "neg" and need >= 2:
        return r"\left(%s\right)" % body
    return r"\left(%s\right)" % body if PREC[kind] < need else body


def tex_condition(f, need=0):
    kind = f[0]
    if kind in ("lt", "le", "eq", "ne"):
        # A volte < si scrive >, e \le \ge, con i membri scambiati.
        if kind in ("lt", "le") and f[3:] and f[3]:
            return "%s %s %s" % (tex(f[2]), ">" if kind == "lt" else r"\ge", tex(f[1]))
        return "%s %s %s" % (tex(f[1]), {"lt": "<", "le": r"\le", "eq": "=", "ne": r"\ne"}[kind], tex(f[2]))
    if kind == "not":
        return r"\lnot \left(%s\right)" % tex_condition(f[1])
    word = {"and": r"\land", "or": r"\lor", "implies": r"\implies", "iff": r"\iff"}[kind]
    level = {"and": 3, "or": 2, "implies": 1, "iff": 1}[kind]
    body = "%s %s %s" % (tex_condition(f[1], level + 1), word, tex_condition(f[2], level + 1))
    return r"\left(%s\right)" % body if level < need else body


def compare(kind, l, r, flipped=None):
    """Il confronto l kind r; flipped dice se scriverlo con > o \\ge."""
    return (kind, l, r, rnd.random() < 0.4 if flipped is None else flipped)


def conj(parts):
    out = parts[0]
    for p in parts[1:]:
        out = ("and", out, p)
    return out


# ---------------------------------------------------------------- generatore
def linear(letters, constant=True):
    """Una forma di primo grado a coefficienti piccoli in una o due lettere."""
    chosen = rnd.sample(letters, min(len(letters), rnd.choice([1, 1, 2])))
    out = None
    for x in chosen:
        c = rnd.choice([1, 1, 2, -1, 3])
        term = var(x) if c == 1 else ("neg", var(x)) if c == -1 else mul(num(c), var(x))
        out = term if out is None else add(out, term)
    if constant and rnd.random() < 0.4:
        out = add(out, num(rnd.choice([1, 2, 3])))
    return out


def signed(x, sign):
    """L'ipotesi x > 0 (sign 1) o x < 0 (sign -1)."""
    return compare("lt", num(0), var(x)) if sign > 0 else compare("lt", var(x), num(0))


def ordered(kind, l, r, sign):
    """l kind r se sign è 1, r kind l se è -1: il verso dopo un fattore di quel segno."""
    return compare(kind, l, r) if sign > 0 else compare(kind, r, l)


def make_div(L):
    # D di segno noto: una lettera, una somma o un prodotto di lettere con le
    # loro ipotesi, oppure x^2 + 1, mai zero.
    hyps, shape = [], rnd.choice(["letter", "letter", "sum", "product", "square"])
    x, y = L[0], L[1]
    rest = L[2:]
    if shape == "letter":
        sign = rnd.choice([1, -1])
        D, hyps = var(x), [signed(x, sign)]
    elif shape == "sum":
        sign = rnd.choice([1, -1])
        D, hyps = add(var(x), var(y)), [signed(x, sign), signed(y, sign)]
    elif shape == "product":
        sx, sy = rnd.choice([1, -1]), rnd.choice([1, -1])
        D, hyps, sign = mul(var(x), var(y)), [signed(x, sx), signed(y, sy)], sx * sy
    else:
        D, sign = add(("pow", var(x), 2), num(1)), 1
        rest = L[1:]
    P, Q = linear(rest), linear(rest)
    kind = rnd.choice(["lt", "le"])
    hyps.append(compare(kind, P, Q))
    return hyps, ordered(kind, div(P, D), div(Q, D), sign)


def make_cross(L):
    a, b, c, d = L[:4]
    sb, sd = rnd.choice([1, -1]), rnd.choice([1, -1])
    kind = rnd.choice(["lt", "le", "lt"])
    hyps = [signed(b, sb), signed(d, sd)]
    product = compare(kind, mul(var(a), var(d)), mul(var(b), var(c)))
    fraction = ordered(kind, div(var(a), var(b)), div(var(c), var(d)), sb * sd)
    if rnd.random() < 0.5:
        return hyps + [product], fraction
    return hyps + [fraction], ordered(kind, mul(var(a), var(d)), mul(var(b), var(c)), 1)


def make_owner(L):
    t, s, c, d = L[:4]
    sc, sd = rnd.choice([1, -1]), rnd.choice([1, -1])
    kind = rnd.choice(["lt", "le"])
    # t - (s/d) c > 0 vuol dire sd (t d - s c) > 0; t/c > s/d vuol dire
    # sc sd (t d - s c) > 0: con sc = -1 il verso della tesi si rovescia.
    hyp = compare(kind, num(0), sub(var(t), mul(div(var(s), var(d)), var(c))))
    return [signed(c, sc), signed(d, sd), hyp], ordered(kind, div(var(s), var(d)), div(var(t), var(c)), sc)


def make_identity(L):
    a, b, c, d = L[:4]
    nonzero = [compare("ne", var(b), num(0), False), compare("ne", var(d), num(0), False)]
    which = rnd.choice(["sum", "difference", "product", "quotient"])
    if which == "sum":
        left, right = add(div(var(a), var(b)), div(var(c), var(d))), div(add(mul(var(a), var(d)), mul(var(b), var(c))), mul(var(b), var(d)))
    elif which == "difference":
        left, right = sub(div(var(a), var(b)), div(var(c), var(d))), div(sub(mul(var(a), var(d)), mul(var(b), var(c))), mul(var(b), var(d)))
    elif which == "product":
        left, right = mul(div(var(a), var(b)), div(var(c), var(d))), div(mul(var(a), var(c)), mul(var(b), var(d)))
    else:
        nonzero.append(compare("ne", var(c), num(0), False))
        left, right = div(div(var(a), var(b)), div(var(c), var(d))), div(mul(var(a), var(d)), mul(var(b), var(c)))
    return nonzero, compare("eq", left, right, False)


def make_mediant(L):
    a, b, c, d = L[:4]
    sign = rnd.choice([1, -1])
    kind = rnd.choice(["lt", "le"])
    hyps = [signed(b, sign), signed(d, sign), compare(kind, div(var(a), var(b)), div(var(c), var(d)))]
    middle = div(add(var(a), var(c)), add(var(b), var(d)))
    if rnd.random() < 0.5:
        return hyps, compare(kind, div(var(a), var(b)), middle)
    return hyps, compare(kind, middle, div(var(c), var(d)))


def make_equiv(L):
    x = L[0]
    sign = rnd.choice([1, -1])
    P, Q = linear(L[1:]), linear(L[1:], constant=False)
    kind = rnd.choice(["lt", "le"])
    left = compare(kind, div(P, var(x)), Q)
    right = ordered(kind, P, mul(Q, var(x)), sign)
    return [signed(x, sign)], ("iff", left, right)


def make_nested(L):
    x, y, z = L[:3]
    if rnd.random() < 0.5:
        hyps = [signed(x, 1), signed(y, 1)]
        left = div(num(1), add(div(num(1), var(x)), div(num(1), var(y))))
        return hyps, compare("eq", left, div(mul(var(x), var(y)), add(var(x), var(y))), False)
    hyps = [compare("ne", var(y), num(0), False), compare("ne", var(z), num(0), False)]
    return hyps, compare("eq", div(var(x), div(var(y), var(z))), div(mul(var(x), var(z)), var(y)), False)


def make_transitive(L):
    # a/b R c/d e c/d R f/g danno a/b R f/g dove i tre quozienti hanno un
    # valore: è una proprietà dei valori, che a denominatori tolti chiede
    # prodotti di tre fattori. Misura dove il metodo si ferma.
    a, b, c, d = L[:4]
    f, g = (L[4], L[5]) if len(L) >= 6 else (rnd.choice([x for x in POOL if x not in L]), rnd.choice([x for x in POOL if x not in L]))
    if f == g:
        g = next(x for x in POOL if x not in L and x != f)
    signs = [signed(x, rnd.choice([1, -1])) for x in (b, d, g)]
    kind = rnd.choice(["lt", "le"])
    hyps = signs + [compare(kind, div(var(a), var(b)), div(var(c), var(d))), compare(kind, div(var(c), var(d)), div(var(f), var(g)))]
    return hyps, compare(kind, div(var(a), var(b)), div(var(f), var(g)))


def make_positive_sum(L):
    # Due frazioni dello stesso segno: a/b + c/d > 0 se a e b, c e d hanno
    # segni concordi.
    a, b, c, d = L[:4]
    sa, sc = rnd.choice([1, -1]), rnd.choice([1, -1])
    hyps = [signed(a, sa), signed(b, sa), signed(c, sc), signed(d, sc)]
    return hyps, compare("lt", num(0), add(div(var(a), var(b)), div(var(c), var(d))))


def make_reciprocal(L):
    # a/b + b/a >= 2 dove a b > 0: (a - b)^2 >= 0 diviso per a b.
    a, b = L[:2]
    if rnd.random() < 0.5:
        hyps = [compare("lt", num(0), mul(var(a), var(b)))]
    else:
        s = rnd.choice([1, -1])
        hyps = [signed(a, s), signed(b, s)]
    return hyps, compare("le", num(2), add(div(var(a), var(b)), div(var(b), var(a))))


def make_product(L):
    # Prodotti di ipotesi: 0 < x < y e 0 < u < v danno x u < y v; tre
    # lettere positive danno un prodotto positivo.
    x, y, u, v = L[:4]
    if rnd.random() < 0.5:
        hyps = [compare("lt", num(0), var(x)), compare("lt", var(x), var(y)), compare("lt", num(0), var(u)), compare("lt", var(u), var(v))]
        return hyps, compare("lt", mul(var(x), var(u)), mul(var(y), var(v)))
    hyps = [signed(x, 1), signed(y, 1), signed(u, 1)]
    return hyps, compare("lt", num(0), mul(mul(var(x), var(y)), var(u)))


def substituted(hyps, thesis, letters):
    """Una lettera di numeratore (mai di denominatore) sostituita con una
    forma di primo grado nelle altre: l'enunciato resta vero, ha più monomi."""
    denominators = set()

    def collect(e):
        if e[0] == "div":
            denominators.update(x for x in letters if occurs(e[2], x))
        for part in e[1:]:
            if isinstance(part, tuple):
                collect(part)

    def occurs(e, x):
        return e == ("var", x) or any(isinstance(p, tuple) and occurs(p, x) for p in e[1:])

    def replace(e, x, by):
        if e == ("var", x):
            return by
        return tuple(replace(p, x, by) if isinstance(p, tuple) else p for p in e)

    for h in hyps + [thesis]:
        collect(h)
    free = [x for x in letters if x not in denominators and any(occurs(h, x) for h in hyps + [thesis])]
    others = [x for x in letters if x not in denominators]
    if not free or len(others) < 2:
        return hyps, thesis
    x = rnd.choice(free)
    by = add(var(x), mul(num(rnd.choice([2, -1, 3])), var(rnd.choice([y for y in others if y != x]))))
    return [replace(h, x, by) for h in hyps], replace(thesis, x, by)


FAMILIES = [make_div, make_cross, make_owner, make_identity, make_mediant, make_equiv, make_nested, make_transitive, make_positive_sum,
            make_reciprocal, make_product]


def perturb(hyps, thesis):
    """Una perturbazione che rende l'enunciato quasi sempre falso, e il suo nome."""
    signs = [i for i, h in enumerate(hyps) if h[0] == "lt" and (h[1] == num(0) or h[2] == num(0))]
    choices = ["reverse"] + (["drop", "flip", "widen"] if signs else []) + (["strict"] if thesis[0] == "le" else [])
    which = rnd.choice(choices)
    if which == "reverse" and thesis[0] in ("lt", "le"):
        return hyps, (thesis[0], thesis[2], thesis[1]) + thesis[3:], which
    if which == "reverse":
        return hyps, ("not", thesis), which
    if which == "strict":
        return hyps, ("lt",) + thesis[1:], which
    i = rnd.choice(signs)
    h = hyps[i]
    if which == "drop":
        return hyps[:i] + hyps[i + 1:], thesis, which
    if which == "flip":
        return hyps[:i] + [(h[0], h[2], h[1]) + h[3:]] + hyps[i + 1:], thesis, which
    return hyps[:i] + [("le",) + h[1:]] + hyps[i + 1:], thesis, which


def occurs_letter(e, x):
    return e == ("var", x) or any(isinstance(p, tuple) and occurs_letter(p, x) for p in e[1:])


def make():
    k = rnd.choice([3, 4, 4, 5, 6])
    letters = rnd.sample(POOL, k)
    family = rnd.choice(FAMILIES)
    if family in (make_cross, make_owner, make_identity, make_mediant, make_transitive, make_positive_sum, make_product) and k < 4:
        letters = rnd.sample(POOL, 4)
    hyps, thesis = family(letters)
    if family is make_transitive and len(letters) < 6:
        letters = sorted(set(letters) | {x for h in hyps for x in POOL if occurs_letter(h, x)}, key=POOL.index)
    if rnd.random() < 0.3:
        hyps, thesis = substituted(hyps, thesis, letters)
    change = None
    if rnd.random() < 0.5:
        hyps, thesis, change = perturb(hyps, thesis)
    condition = ("implies", conj(hyps), thesis) if hyps else thesis
    # Le lettere che la condizione non usa restano: allungano la catena.
    statement = r"$\displaystyle \forall %s \in \mathbb{R}\ \left(%s\right)$" % (", ".join(letters), tex_condition(condition))
    return statement, condition, letters, family.__name__[5:], change


# ---------------------------------------------------------------- oracolo
SMALL = [Fr(v) for v in (0, 1, -1, 2, -2)]
WIDE = [Fr(v) for v in (0, 1, -1, 2, -2, 3, -3, 5, -5)] + [Fr(1, 2), Fr(-1, 2), Fr(3, 2), Fr(-3, 2), Fr(1, 3), Fr(-2, 3)]


def points(letters):
    """I punti dell'oracolo: la griglia piccola (o un suo campione) e un campione largo."""
    if len(SMALL) ** len(letters) <= 4000:
        for p in itertools.product(SMALL, repeat=len(letters)):
            yield dict(zip(letters, p))
    else:
        for _ in range(4000):
            yield {x: rnd.choice(SMALL) for x in letters}
    for _ in range(3000):
        yield {x: rnd.choice(WIDE) for x in letters}


def oracle(condition, letters):
    """(un punto che smentisce, o None; quanti punti soddisfano le ipotesi)."""
    hyp = condition[1] if condition[0] == "implies" else None
    useful = 0
    for at in points(letters):
        if hyp is not None and not holds(hyp, at):
            continue
        useful += 1
        if not holds(condition, at):
            return at, useful
    return None, useful


# ---------------------------------------------------------------- programma
def run(path, count, certificates=None):
    options = ["--certificates", certificates] if certificates else []
    result = subprocess.run([MR] + options + [path], capture_output=True, text=True, timeout=3600)
    lines = [l.split(". ", 1)[1] for l in result.stdout.splitlines() if re.match(r"\s*\d+\. ", l)]
    if len(lines) != count or result.returncode not in (0, 1):
        print("BUG: the program answered %d of %d statements (exit %d)\n%s" % (len(lines), count, result.returncode, result.stderr[-2000:]))
        sys.exit(1)
    for line in result.stdout.splitlines():
        if "WARNING" in line:
            print("BUG: a step failed its independent check: %s" % line)
    return lines


def main():
    cases = [make() for _ in range(COUNT)]
    path = os.path.join(WORK, "cleared_denominators_%d.tex" % SEED)
    with open(path, "w", encoding="utf-8") as out:
        out.write("\\begin{enumerate}\n")
        for case in cases:
            out.write("\\item %s\n" % case[0])
        out.write("\\end{enumerate}\n")
    tally, reasons, methods = {}, {}, {}
    certificates = os.path.join(WORK, "cleared_denominators_%d.cert" % SEED) if CHECKER else None
    for number, (text, (statement, condition, letters, family, change)) in enumerate(zip(run(path, COUNT, certificates), cases), 1):
        refuting, useful = oracle(condition, letters)
        verdict = next((v for v in ("PROVED", "FALSE", "NOT PROVED", "UNSUPPORTED") if text.startswith(v)), "OTHER")
        problem = None
        if verdict == "PROVED":
            methods[text.split(";")[0]] = methods.get(text.split(";")[0], 0) + 1
            if refuting is not None:
                problem = "BUG: proved, but the oracle refutes it at %s" % refuting
            elif "certificate checked" not in text:
                problem = "NOTE: proved without a checked certificate (%s)" % text[:100]
        elif verdict == "FALSE":
            found = re.search(r"counterexample (.*?)(;|$)", text)
            point = dict(re.findall(r"([a-z]) = (-?\d+(?:/\d+)?)", found.group(1))) if found else {}
            if not found or set(point) != set(letters):
                problem = "BUG: the counterexample does not give every letter (%s)" % text[:100]
            else:
                at = {x: Fr(point[x]) for x in letters}
                if holds(condition, at):
                    problem = "BUG: the statement holds at the counterexample %s" % found.group(1)
                elif change is None:
                    problem = "NOTE: true by construction, but refuted at %s: the generator is wrong" % found.group(1)
        else:
            reason = re.sub(r"\d+", "N", text[len(verdict):].lstrip(": ")[:90])
            key = "%s (%s)" % (verdict, "oracle refutes" if refuting else "oracle finds no counterexample")
            reasons.setdefault(key, {})
            reasons[key][reason] = reasons[key].get(reason, 0) + 1
        key = (family, "perturbed" if change else "true", verdict)
        tally[key] = tally.get(key, 0) + 1
        if problem:
            print("%s\n   %d: %s" % (problem, number, statement))
    decided = sum(n for (f, c, v), n in tally.items() if v in ("PROVED", "FALSE"))
    proved = sum(n for (f, c, v), n in tally.items() if v == "PROVED")
    print("cleared denominators seed %d: %d statements, %d decided (%d proved, %d false), %d not decided" %
          (SEED, COUNT, decided, proved, decided - proved, COUNT - decided))
    for (family, origin, verdict), n in sorted(tally.items()):
        print("   %-9s %-9s %-11s %d" % (family, origin, verdict, n))
    for method, n in sorted(methods.items()):
        print("   proved %s: %d" % (method, n))
    for key, table in sorted(reasons.items()):
        for reason, n in sorted(table.items(), key=lambda item: -item[1]):
            print("   %s: %d x %s" % (key, n, reason))
    if CHECKER:
        mutate_certificates(certificates)


# ---------------------------------------------------------------- mutanti dei certificati
def numbers_certificates(path):
    """I certificati numbers con la voce cleared nel file, anche dentro un normal-form."""
    found, current = [], None
    with open(path, encoding="utf-8") as text:
        for line in text:
            line = line.rstrip("\n")
            if line == "certificate numbers":
                current = [line]
            elif current is not None:
                current.append(line)
                if line == "end":
                    if "cleared" in current:
                        found.append(current)
                    current = None
    return found


def parse(text):
    """L'albero di un'espressione tra parentesi: liste di parole e numeri."""
    tokens = re.findall(r"\(|\)|[^\s()]+", text)
    stack = [[]]
    for token in tokens:
        if token == "(":
            stack.append([])
        elif token == ")":
            last = stack.pop()
            stack[-1].append(last)
        else:
            stack[-1].append(token)
    return stack[0][0]


def unparse(tree):
    return "(" + " ".join(unparse(t) if isinstance(t, list) else t for t in tree) + ")" if isinstance(tree, list) else tree


def term_value(t, at):
    if not isinstance(t, list):
        return Fr(t)
    word = t[0]
    if word == "var":
        return at[t[1]]
    parts = [term_value(x, at) for x in t[1:] if isinstance(x, list) or word not in ("pow", "div") or x is t[1]]
    if any(v is None for v in parts):
        return None
    if word == "neg":
        return -parts[0]
    if word == "add":
        return parts[0] + parts[1]
    if word == "sub":
        return parts[0] - parts[1]
    if word == "mul":
        return parts[0] * parts[1]
    if word == "pow":
        return parts[0] ** int(t[2])
    if word == "div":
        return parts[0] / int(t[2])
    if word == "quot":
        return None if parts[1] == 0 else parts[0] / parts[1]
    raise ValueError(word)


def truth(f, at):
    word = f[0]
    if word in ("less", "lesseq", "=", "neq"):
        a, b = term_value(f[1], at), term_value(f[2], at)
        if a is None or b is None:
            return False
        return {"less": a < b, "lesseq": a <= b, "=": a == b, "neq": a != b}[word]
    if word == "not":
        return not truth(f[1], at)
    a, b = truth(f[1], at), truth(f[2], at)
    return {"and": a and b, "or": a or b, "implies": (not a) or b, "iff": a == b}[word]


def refuted(statement):
    """Un punto, nei loro insiemi, in cui l'enunciato numbers non vale; o None."""
    chain, body = [], statement
    while body[0] == "forall":
        chain.append((body[1][1], body[2][1:]))
        body = body[3]

    def inside(v, bound):
        if not bound:
            return True
        low = Fr(bound[1])
        return v > low if bound[0] == "gt" else v >= low

    names = [n for n, _ in chain]
    for at in points(names):
        if all(inside(at[n], b) for n, b in chain) and not truth(body, at):
            return at
    return None


def mutants(lines):
    """I mutanti di un certificato: (testo, se l'enunciato è cambiato)."""
    head = next(i for i, l in enumerate(lines) if l.startswith("statement "))
    statement = parse(lines[head][len("statement "):])
    out = []

    def nodes(tree, path=()):
        yield path, tree
        if isinstance(tree, list):
            for i, child in enumerate(tree):
                yield from nodes(child, path + (i,))

    def replaced(tree, path, new):
        if not path:
            return new
        copy = list(tree)
        copy[path[0]] = replaced(tree[path[0]], path[1:], new)
        return copy

    for path, node in nodes(statement):
        changes = []
        if isinstance(node, list) and node and node[0] in ("less", "lesseq"):
            changes += [["lesseq" if node[0] == "less" else "less"] + node[1:], [node[0], node[2], node[1]]]
        if isinstance(node, list) and node and node[0] in ("=", "neq"):
            changes.append(["neq" if node[0] == "=" else "="] + node[1:])
        if isinstance(node, list) and node and node[0] == "quot":
            changes.append(["quot", node[2], node[1]])
        if isinstance(node, list) and node and node[0] == "set":
            changes += [["set"], ["set", "ge", "0"], ["set", "gt", "-1"]]
        # Un numero più grande di uno, ma non il nome di una lettera (var N).
        parent = statement
        for i in path[:-1]:
            parent = parent[i]
        if isinstance(node, str) and node.isdigit() and path and path[-1] > 0 and parent[0] != "var":
            changes.append(str(int(node) + 1))
        for change in changes:
            if change != node:
                text = lines[:head] + ["statement " + unparse(replaced(statement, path, change))] + lines[head + 1:]
                out.append(("\n".join(text) + "\n", True))
    for i, line in enumerate(lines):
        if line.startswith("combine "):
            parts = line.split()
            if len(parts) >= 3:
                parts[2] = str(Fr(parts[2]) + 1)
                out.append(("\n".join(lines[:i] + [" ".join(parts)] + lines[i + 1:]) + "\n", False))
    return out


def mutate_certificates(path):
    found = numbers_certificates(path)
    pool = []
    for lines in found:
        pool += [(text, changed, lines) for text, changed in mutants(lines)]
    rnd.shuffle(pool)
    pool = pool[:600]
    file = os.path.join(WORK, "cleared_mutants_%d.cert" % SEED)
    with open(file, "w", encoding="utf-8") as out:
        for text, _, _ in pool:
            out.write(text + "\n")
    result = subprocess.run([CHECKER, file], capture_output=True, text=True, timeout=3600)
    answers = [l.split(". ", 1)[1] for l in result.stdout.splitlines() if re.match(r"\s*\d+\. ", l)]
    if len(answers) != len(pool):
        print("BUG: the checker answered %d of %d mutants" % (len(answers), len(pool)))
        return
    # Il conto: accettati con l'enunciato cambiato o no, e, per i respinti
    # con l'enunciato cambiato, quanti l'oracolo smentisce (che l'oracolo
    # sappia smentire, sugli stessi enunciati).
    accepted, changed_accepted, refused_false, refused_changed = 0, 0, 0, 0
    for answer, (text, changed, lines) in zip(answers, pool):
        statement = parse(next(l for l in text.splitlines() if l.startswith("statement "))[len("statement "):])
        if not answer.startswith("ACCEPTED"):
            if changed:
                refused_changed += 1
                refused_false += refuted(statement) is not None
            continue
        accepted += 1
        changed_accepted += changed
        point = refuted(statement) if changed else None
        if point is not None:
            print("BUG: the checker accepted a certificate of a false statement, refuted at %s\n%s" % (point, text))
    print("cleared certificates seed %d: %d certificates, %d mutants; %d accepted (%d with the statement changed, none refuted "
          "by the oracle unless a BUG line says so); %d rejected or not checkable, of which %d with the statement changed, "
          "%d of these refuted by the oracle" %
          (SEED, len(found), len(pool), accepted, changed_accepted, len(pool) - accepted, refused_changed, refused_false))


main()
