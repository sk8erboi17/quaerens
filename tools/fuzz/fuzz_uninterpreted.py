"""Fuzzing differenziale delle mappe senza regola (18p-22, 18p-180, 18p-181
e 18p-182 di main.c, e i capitoli 23, 80, 81 e 82 del verificatore).

Uso:
    python3 -I fuzz_uninterpreted.py <eseguibile> <seme> <quanti> <cartella di lavoro>

Genera enunciati su mappe dichiarate di cui le ipotesi dicono solo
qualcosa, di sei famiglie:

  - ground: una o due mappe, ipotesi senza quantificatori (f(c) = v,
    f(c) \\ge v), e una tesi "per ogni x, y" con le mappe applicate a forme
    di primo grado nelle lettere o a un altro valore: g(x) > 0 con x = y + 1,
    f(x) = f(y), f(f(x) - 1), f(0) nel codominio, sotto \\lnot, \\lor e
    \\implies. Interi (Z, N, N_0), razionali o reali (tutti o positivi);
  - witness: come ground, ma la conclusione è "c'è uno z" di un insieme per
    cui z = f(x - 1), o z > f(x) \\land z \\le 2, o una di queste cose o un
    confronto tra lettere;
  - quotient: come ground tra gli interi, con quozienti e resti per 2 o 3 di
    un valore o dentro un argomento: 2 (f(x - 1) div 2) \\le f(x - 1),
    f((x - 2) div 2) = f(y);
  - multiset: i valori che una o due mappe da Z, N o N_0 a Z prendono sui
    tratti da l a h - 1, con le mappe aggiornate in uno o due punti (uno
    scambio, o un aggiornamento qualsiasi) e somme di multinsiemi:
    mset(f[i <- f(j)][j <- f(i)], 0, n) = mset(f, 0, n);
  - recursion: f da N_0 a Z con f(0) = c e f(n) = A f(n - 1) + a n + b per
    n \\ge 1 (o la stessa scritta con f(n + 1)), e la tesi "s = f(i)
    implica s A + ... = f(i + 1)", giusta o spostata di poco;
  - contract: h da Z a Z con h(x) \\ge a x + b per gli x di una guardia, e
    una tesi su h(y + k) per gli y di un'altra guardia.

L'oracolo non sceglie istanze e non elimina nulla: calcola.

  - ground: prova tutti i valori delle lettere in una finestra piccola e,
    per ogni punto del dominio in cui una mappa è applicata, tutti i valori
    del codominio in una finestra. Fuori dal dominio una mappa non ha
    valore, e un confronto con un membro senza valore non vale, \\neq
    compreso (sezione 5.8 di INSTRUCTION.md; fino al 23 dicembre 2026
    l'oracolo dava a quei punti un valore qualsiasi, come allora il motore).
    Un'assegnazione in cui le ipotesi valgono e la tesi no è un
    controesempio vero: le mappe prendono quei valori in quei punti e un
    valore qualsiasi del codominio altrove. Se nessuna assegnazione soddisfa
    le sole ipotesi, le ipotesi non descrivono nessuna mappa: i loro punti
    sono numeri scritti e i loro valori stanno nella finestra, quindi la
    ricerca è completa. Per witness e quotient è lo stesso: lo z si cerca
    tra -8 e 8, un quarto alla volta fuori dagli interi, e i confronti che
    lo nominano hanno soglie intere o mezze tra -6 e 6: se c'è, sta lì.
  - multiset: lo stesso, con le lettere tra -2 e 3 e i valori 0, 1 e 2. Un
    tratto con dei punti deve cominciare nel dominio; se no il
    multinsieme non ha valore (sezione 5.38 di INSTRUCTION.md).
  - recursion: le ipotesi determinano f su N_0; l'oracolo calcola f(0),
    ..., f(301) con gli interi di Python e prova la tesi per i da 0 a 300.
    Una differenza di polinomi non nulla ha pochi zeri, e i coefficienti
    sono piccoli: la finestra trova ogni tesi falsa.
  - contract: la tesi chiede che h(y + k) sia grande; la mappa più piccola
    che soddisfa l'ipotesi, h(x) = a x + b dove vale la guardia e -10^9
    altrove, è un modello vero, e l'oracolo prova la tesi su di lei per y da
    -200 a 200. Se fallisce, quel modello è un controesempio.

BUG: dimostrato un enunciato che l'oracolo smentisce con un modello;
dimostrato un enunciato con ipotesi che nessuna mappa soddisfa (nelle prime
tre famiglie); FALSO un enunciato multiset;
FALSO con un'ipotesi universale, o con un controesempio che non regge
(lettera fuori dal suo insieme, punto fuori dal dominio, valore fuori dal
codominio, ipotesi falsa o tesi vera nel punto); un passo scartato dal
controllo indipendente.
NOTE: un enunciato ground falso nella finestra e non smentito, o uno
dimostrato senza un certificato verificato.

Con un quinto argomento, il nome di un file, scrive lì una riga per
enunciato con il giudizio dell'oracolo e il verdetto del programma: serve a
confrontare due versioni del programma sugli stessi enunciati.
"""
import itertools
import os
import random
import re
import subprocess
import sys
from fractions import Fraction

MR, SEED, COUNT, WORK = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
LOG = sys.argv[5] if len(sys.argv) > 5 else None
rnd = random.Random(SEED)

# Gli insiemi: il nome LaTeX, il genere, l'estremo inferiore (None se non
# c'è) e se è escluso.
SETS = {
    "Z": (r"\mathbb{Z}", "int", None, False),
    "N": (r"\mathbb{N}", "int", 1, False),
    "N0": (r"\mathbb{N}_{0}", "int", 0, False),
    "Q": (r"\mathbb{Q}", "rat", None, False),
    "Q+": (r"\mathbb{Q}^{+}", "rat", 0, True),
    "R": (r"\mathbb{R}", "real", None, False),
    "R+": (r"\mathbb{R}^{+}", "real", 0, True),
}
RELATIONS = {"=": "=", "ne": r"\neq", "<": "<", "le": r"\le", ">": ">", "ge": r"\ge"}


def contains(set_name, v):
    """Ritorna 1 se il numero v sta nell'insieme set_name."""
    _, kind, low, strict = SETS[set_name]
    if kind == "int" and v.denominator != 1:
        return False
    return low is None or v > low or (v == low and not strict)


def compare(rel, a, b):
    """Il confronto rel tra i numeri a e b."""
    return {"=": a == b, "ne": a != b, "<": a < b, "le": a <= b, ">": a > b, "ge": a >= b}[rel]


# Le espressioni. Un argomento è una forma di primo grado nelle lettere,
# (coefficienti, costante), dove al posto di una lettera può stare
# un altro atomo; un membro di un confronto è una lista di addendi
# (coefficiente, atomo) più una costante, con l'atomo una lettera
# ("var", x), un'applicazione ("app", f, argomento), una forma tra parentesi
# ("aff", argomento), o il quoziente o il resto intero di un atomo per un
# numero positivo, ("div", atomo, m) e ("mod", atomo, m).

class Missing(Exception):
    """Manca il valore di una mappa in un punto del suo dominio: args è la
    coppia (mappa, punto)."""


class Outside(Exception):
    """Una mappa è applicata fuori dal suo dominio: non ha valore."""


def affine_tex(coef, const):
    """La forma c_1 x_1 + ... + d in LaTeX: x + 1, 2y - 3, f(x) - 1, 0."""
    parts = []
    for term, c in coef:
        if c == 0:
            continue
        size = "" if abs(c) == 1 else str(abs(c))
        parts.append(("- " if c < 0 else "+ ") + size + (term if isinstance(term, str) else atom_tex(term)))
    if const != 0 or not parts:
        parts.append(("- " if const < 0 else "+ ") + str(abs(const)))
    text = " ".join(parts)
    return text[2:] if text.startswith("+ ") else "-" + text[2:]


def affine_value(arg, point, table, maps):
    """Il valore della forma arg: point dà le lettere, table (dizionario
    (mappa, punto) -> valore) le mappe dichiarate in maps."""
    coef, const = arg
    return sum((Fraction(c) * (point[l] if isinstance(l, str) else atom_value(l, point, table, maps)) for l, c in coef), Fraction(const))


def atom_value(atom, point, table, maps):
    """Il valore di un atomo. Solleva Outside se la mappa è applicata fuori
    dal dominio, Missing se table non dice quanto vale lì."""
    if atom[0] == "var":
        return point[atom[1]]
    if atom[0] == "aff":
        return affine_value(atom[1], point, table, maps)
    if atom[0] in ("div", "mod"):
        value = atom_value(atom[1], point, table, maps)
        return Fraction(value // atom[2] if atom[0] == "div" else value % atom[2])
    at = affine_value(atom[2], point, table, maps)
    if not contains(maps[atom[1]][0], at):
        raise Outside(atom[1], at)
    if (atom[1], at) not in table:
        raise Missing(atom[1], at)
    return table[(atom[1], at)]


def atom_tex(atom):
    """L'atomo in LaTeX: x, f(x + 1), (x - 2), (f(x) \\bmod 2)."""
    if atom[0] == "var":
        return atom[1]
    if atom[0] == "aff":
        return "(%s)" % affine_tex(*atom[1])
    if atom[0] in ("div", "mod"):
        return "(%s %s %d)" % (atom_tex(atom[1]), r"\operatorname{div}" if atom[0] == "div" else r"\bmod", atom[2])
    return "%s(%s)" % (atom[1], affine_tex(*atom[2]))


def mset_tex(multiset):
    """Il multinsieme (mappa, aggiornamenti, l, h) in LaTeX."""
    name, updates, low, high = multiset
    changed = "".join(r"[%s \leftarrow %s]" % (affine_tex(*at), affine_tex(*value)) for at, value in updates)
    return r"\operatorname{mset}(%s%s, %s, %s)" % (name, changed, affine_tex(*low), affine_tex(*high))


def mset_values(multiset, point, table, maps):
    """I valori del multinsieme, in una lista. Solleva Outside se una sua
    parte non ha valore, o se il tratto ha dei punti e non comincia nel
    dominio."""
    name, updates, low, high = multiset
    changed = {affine_value(at, point, table, maps): affine_value(value, point, table, maps) for at, value in updates}
    first, last = affine_value(low, point, table, maps), affine_value(high, point, table, maps)
    if first < last and not contains(maps[name][0], first):
        raise Outside()
    points = [Fraction(k) for k in range(int(first), int(last))]
    return [changed[k] if k in changed else atom_value(("app", name, ([], k)), point, table, maps) for k in points]


def side_tex(side):
    """Un membro: addendi e costante, in LaTeX."""
    terms, const = side
    parts = []
    for c, atom in terms:
        if c == 0:
            continue
        size = "" if abs(c) == 1 else str(abs(c)) + " "
        parts.append(("- " if c < 0 else "+ ") + size + atom_tex(atom))
    if const != 0 or not parts:
        parts.append(("- " if const < 0 else "+ ") + str(abs(const)))
    text = " ".join(parts)
    return text[2:] if text.startswith("+ ") else "-" + text[2:]


def condition_tex(node):
    kind = node[0]
    if kind == "cmp":
        return "%s %s %s" % (side_tex(node[2]), RELATIONS[node[1]], side_tex(node[3]))
    if kind == "multisets":
        return "%s %s %s" % (" + ".join(map(mset_tex, node[2])), RELATIONS[node[1]], " + ".join(map(mset_tex, node[3])))
    if kind == "not":
        return r"\lnot (%s)" % condition_tex(node[1])
    if kind == "exists":
        return r"\exists %s \in %s\ (%s)" % (node[1], SETS[node[2]][0], condition_tex(node[3]))
    word = {"and": r"\land", "or": r"\lor", "implies": r"\implies"}[kind]
    def wrapped(n):
        return condition_tex(n) if n[0] in ("cmp", "multisets", "not", "exists") else "(%s)" % condition_tex(n)
    return "%s %s %s" % (wrapped(node[1]), word, wrapped(node[2]))


def holds(node, point, table, maps, inside=False):
    """Il valore della condizione con le lettere point e le mappe table. Un
    confronto con un membro senza valore non vale; con inside, invece,
    solleva Outside."""
    kind = node[0]
    if kind in ("cmp", "multisets"):
        try:
            if kind == "cmp":
                left, right = (sum((c * atom_value(atom, point, table, maps) for c, atom in terms), Fraction(const)) for terms, const in node[2:])
            else:
                left, right = (sorted(v for m in side for v in mset_values(m, point, table, maps)) for side in node[2:])
        except Outside:
            if inside:
                raise
            return False
        return compare(node[1], left, right)
    if kind == "not":
        return not holds(node[1], point, table, maps, inside)
    if kind == "exists":
        step = 1 if SETS[node[2]][1] == "int" else 4
        return any(holds(node[3], {**point, node[1]: z}, table, maps, inside)
                   for z in window(node[2], [Fraction(k, step) for k in range(-8 * step, 8 * step + 1)]))
    a, b = holds(node[1], point, table, maps, inside), holds(node[2], point, table, maps, inside)
    return {"and": a and b, "or": a or b, "implies": (not a) or b}[kind]


# FAMIGLIE ground, witness, quotient e multiset.

def window(set_name, kind_values):
    """I valori di prova di un insieme: quelli della finestra che ci stanno."""
    return [v for v in kind_values if contains(set_name, v)]


def make_ground(family="ground"):
    kind = "int" if family == "quotient" else rnd.choice(["int"] * 6 + ["rat", "real"])
    names = {"int": ["Z", "Z", "N", "N0"], "rat": ["Q", "Q", "Q+"], "real": ["R", "R", "R+"]}[kind]
    maps = {m: (rnd.choice(names), rnd.choice(names)) for m in rnd.sample("fg", rnd.choice([1, 1, 2]))}
    letters = rnd.sample("xy", rnd.choice([1, 2, 2]))
    sets = {l: rnd.choice(names) for l in letters}

    def arg(nested):
        coef = [(l, rnd.choice([1, 1, 1, 2, -1])) for l in letters if rnd.random() < 0.7]
        if nested:
            coef = [(app(False), 1)]
        elif not coef:
            coef = [(rnd.choice(letters), 1)]
        return (coef, rnd.choice([0, 0, 0, 1, -1, 2]))

    def app(nested=None):
        return ("app", rnd.choice(sorted(maps)), arg(rnd.random() < 0.12 if nested is None else nested))

    def shaped(condition):
        return ("not", condition) if rnd.random() < 0.15 else condition

    # Le ipotesi senza quantificatori: valori in punti scritti.
    hypotheses = []
    for _ in range(rnd.choice([0, 0, 1, 2])):
        m = rnd.choice(sorted(maps))
        point = ([], rnd.choice([0, 1, 2, -1, 3]))
        rel = rnd.choice(["=", "=", "ge", "le"])
        hypotheses.append(("cmp", rel, ([(1, ("app", m, point))], 0), ([], rnd.randint(-2, 2))))

    # La tesi: una premessa sulle lettere e sulle mappe, una conclusione.
    premise = []
    if len(letters) == 2 and rnd.random() < 0.7:
        x, y = letters
        premise.append(("cmp", "=", ([(1, ("var", x))], 0), ([(1, ("var", y))], rnd.choice([0, 1, 1, -1, 2]))))
    if rnd.random() < 0.4:
        premise.append(("cmp", rnd.choice(["ge", "<"]), ([(1, ("var", rnd.choice(letters)))], 0), ([], rnd.choice([0, 1, 3]))))
    if rnd.random() < 0.6:
        premise.append(shaped(("cmp", rnd.choice(["=", ">", "ge", "ne"]), ([(1, app())], 0), ([], rnd.choice([0, 1, 2])))))
    shape = rnd.random()
    if family == "witness":
        # Un confronto dice quanto vale z, o da che parte sta; un altro lo
        # stringe, o parla delle lettere.
        z = [(1, ("var", "z"))]
        conclusion = ("cmp", rnd.choice(["=", "=", ">", "ge", "le"]), (z, 0), ([(1, app())], rnd.choice([0, 0, 1, -1])))
        if shape < 0.3:
            conclusion = ("and", conclusion, ("cmp", rnd.choice(["ge", "le"]), (z, 0), ([], rnd.choice([0, 1, 2]))))
        elif shape < 0.5:
            conclusion = ("or", conclusion, ("cmp", rnd.choice(["=", "le"]), ([(1, ("var", rnd.choice(letters)))], 0), ([], rnd.choice([0, 1]))))
        conclusion = ("exists", "z", rnd.choice(names), conclusion)
    elif family == "quotient":
        # m (v div m) accanto a v, un resto accanto a un numero, o un
        # quoziente dentro un argomento.
        m, value = rnd.choice([2, 2, 3]), app(False)
        if shape < 0.35:
            conclusion = ("cmp", rnd.choice(["le", "ge", "="]), ([(m, ("div", value, m))], rnd.choice([0, 0, m - 1, m])), ([(1, value)], 0))
        elif shape < 0.6:
            conclusion = ("cmp", rnd.choice(["le", "<", "ge"]), ([(1, ("mod", value, m))], 0), ([], rnd.randint(0, m)))
        else:
            half = ("app", rnd.choice(sorted(maps)), ([(("div", ("aff", arg(False)), m), 1)], rnd.choice([0, 0, 1])))
            conclusion = ("cmp", rnd.choice(["=", "=", "le"]), ([(1, half)], 0), ([(1, rnd.choice([half, value]))], 0))
    elif shape < 0.4:
        conclusion = ("cmp", rnd.choice(["=", "=", "le", "ge"]), ([(1, app())], 0), ([(1, app())], 0))
    elif shape < 0.8:
        conclusion = ("cmp", rnd.choice(["=", ">", "ge", "le"]), ([(1, app())], 0), ([], rnd.choice([0, 1, 2, -1])))
    else:
        conclusion = ("cmp", rnd.choice(["ge", ">", "<"]), ([(1, app())], rnd.choice([0, 1])), ([(1, ("var", rnd.choice(letters)))], 0))
    if family == "ground":
        conclusion = shaped(conclusion)
    if family == "ground" and rnd.random() < 0.2:
        other = ("cmp", rnd.choice(["le", "<", "ge", "ne"]), ([(1, ("var", rnd.choice(letters)))], 0), ([], rnd.choice([0, 1, 2])))
        conclusion = rnd.choice([("or", conclusion, other), ("and", conclusion, other), ("or", other, conclusion)])
    body = conclusion
    if premise:
        joined = premise[0]
        for p in premise[1:]:
            joined = ("and", joined, p)
        body = ("implies", joined, conclusion)

    # Il testo: le dichiarazioni e le ipotesi, poi la tesi.
    parts = [r"%s \colon %s \to %s" % (m, SETS[d][0], SETS[c][0]) for m, (d, c) in sorted(maps.items())]
    parts += [condition_tex(h) for h in hypotheses]
    premise_tex = parts[0] if len(parts) == 1 else "(%s)" % r" \land ".join(parts)
    chain = r"\ ".join(r"\forall %s \in %s" % (l, SETS[sets[l]][0]) for l in letters)
    statement = r"$\displaystyle %s \implies %s\ (%s)$" % (premise_tex, chain, condition_tex(body))
    return statement, (family, kind, maps, letters, sets, hypotheses, body)


def make_multiset():
    maps = {m: (rnd.choice(["Z", "N", "N0", "N0"]), "Z") for m in rnd.choice(["f", "f", "fg"])}
    letters = list(rnd.choice(["n", "in", "ijn", "ijn"]))
    sets = {l: rnd.choice(["Z", "Z", "N0", "N"]) for l in letters}

    def form():
        return ([(rnd.choice(letters), 1)], rnd.choice([0, 0, 0, 1, -1]))

    def read(name, at):
        return ([(("app", name, at), 1)], 0)
    low, high = rnd.choice([([], 0), ([], 0), ([], 1), form()]), ([("n", 1)], rnd.choice([0, 0, 1]))
    i, j = (([(l, 1)], 0) for l in ("ij" if "j" in letters else letters[0] * 2))

    def multiset(name):
        shape = rnd.random()
        updates = [] if shape < 0.4 else [(i, read(name, j)), (j, read(name, i))] if shape < 0.8 else [(form(), rnd.choice([form(), read(name, form())]))]
        return (name, updates, low if rnd.random() < 0.9 else form(), high if rnd.random() < 0.9 else form())
    sides = [[multiset(rnd.choice(sorted(maps))) for _ in range(rnd.choice([1, 1, 1, 2]))]]
    sides.append([multiset(m[0]) for m in rnd.sample(sides[0], len(sides[0]))])
    body = ("multisets", rnd.choice(["=", "=", "=", "ne"]), sides[0], sides[1])
    if rnd.random() < 0.2:
        body = ("or", body, ("multisets", rnd.choice(["=", "ne"]), sides[1], sides[0]))

    # Le guardie: gli indici nel tratto, il tratto nel dominio.
    def at_most(a, b, rel="le"):
        return ("cmp", rel, ([(c, ("var", l)) for l, c in a[0]], a[1]), ([(c, ("var", l)) for l, c in b[0]], b[1]))
    guards = [at_most(low, i), at_most(i, high, "<"), at_most(low, j), at_most(j, high, "<")] if len(letters) > 1 else []
    guards = [g for g in guards if rnd.random() < 0.8]
    if rnd.random() < 0.5:
        guards.append(at_most(([], 1), low if low[0] else high))
    if guards:
        joined = guards[0]
        for g in guards[1:]:
            joined = ("and", joined, g)
        body = ("implies", joined, body)
    declared = r" \land ".join(r"%s \colon %s \to %s" % (m, SETS[d][0], SETS[c][0]) for m, (d, c) in sorted(maps.items()))
    chain = r"\ ".join(r"\forall %s \in %s" % (l, SETS[sets[l]][0]) for l in letters)
    statement = r"$\displaystyle (%s) \implies %s\ (%s)$" % (declared, chain, condition_tex(body))
    return statement, ("multiset", "mset", maps, letters, sets, [], body)


def ground_values(kind):
    """Le finestre: quella delle lettere e quella dei valori delle mappe.
    Tra gli interi tutte e due da -3 a 3; tra i razionali le lettere sono i
    mezzi da -3/2 a 2, e i valori gli interi da -3 a 3 con i mezzi tra -3/2
    e 3/2. Le ipotesi confrontano un valore con un intero tra -2 e 2, e
    nella finestra dei valori c'è sempre un numero che le soddisfa se ce
    n'è uno: per questo la ricerca di un modello delle sole ipotesi è
    completa. Per i multinsiemi (mset) bastano tre valori, e i tratti
    hanno al più sei punti."""
    if kind == "mset":
        return [Fraction(v) for v in range(-2, 4)], [Fraction(v) for v in range(3)]
    if kind == "int":
        values = [Fraction(v) for v in range(-3, 4)]
        return values, values
    halves = [Fraction(v, 2) for v in range(-3, 4)]
    return [Fraction(v, 2) for v in range(-3, 5)], sorted(set(halves) | {Fraction(v) for v in range(-3, 4)})


def ground_search(case, want_model_only=False, inside=False):
    """Cerca nella finestra un controesempio (o, con want_model_only, un
    modello delle sole ipotesi). Con inside, solo i controesempi con ogni
    punto applicato nel dominio della sua mappa: quelli che il certificato
    fails sa scrivere. Ritorna l'assegnazione trovata o None."""
    _, kind, maps, letters, sets, hypotheses, body = case
    letter_values, values = ground_values(kind)

    def extended(point, table):
        """Prova table, e dove le manca un valore tutti quelli della
        finestra: così i punti di f(f(x) - 1) si conoscono quando si
        conosce f(x)."""
        try:
            if not want_model_only and holds(body, point, table, maps, inside):
                return None
            return (point, table) if all(holds(h, point, table, maps, inside) for h in hypotheses) else None
        except Missing as missing:
            for value in window(maps[missing.args[0]][1], values):
                found = extended(point, {**table, missing.args: value})
                if found:
                    return found
        except Outside:
            pass
        return None

    letter_ranges = [] if want_model_only else [window(sets[l], letter_values) for l in letters]
    for choice in itertools.product(*letter_ranges):
        found = extended(dict(zip(letters, choice)), {})
        if found:
            return found
    return None


def check_counterexample(case, text):
    """Rilegge il controesempio del programma, "x = 1, g(1) = -1", e lo
    controlla da sé. Ritorna il problema, o None se regge."""
    _, kind, maps, letters, sets, hypotheses, body = case
    found = re.search(r"counterexample (.*?)(;|$)", text)
    if not found:
        return "BUG: FALSE without a counterexample"
    point, table = {}, {}
    for name, at, value in re.findall(r"([a-z])(?:\((-?\d+(?:/\d+)?)\))? = (-?\d+(?:/\d+)?)", found.group(1)):
        if at:
            table[(name, Fraction(at))] = Fraction(value)
        else:
            point[name] = Fraction(value)
    for l in letters:
        if l not in point or not contains(sets[l], point[l]):
            return "BUG: the counterexample gives %s no value of its set" % l
    for (m, at), v in table.items():
        domain, codomain = maps[m]
        if not contains(domain, at) or not contains(codomain, v):
            return "BUG: the counterexample has %s(%s) = %s outside the domain or the codomain" % (m, at, v)
    try:
        if not all(holds(h, point, table, maps) for h in hypotheses):
            return "BUG: a hypothesis fails at the counterexample"
        if holds(body, point, table, maps):
            return "BUG: the statement holds at the counterexample"
    except Missing as missing:
        return "BUG: the counterexample has no value for %s(%s)" % missing.args
    return None


def contract_steps(case, text):
    """Un FALSE su un contratto. Dall'8 dicembre 2026 (18p-140 di main.c) è
    lecito quando l'ipotesi sta nel frammento delle proprietà degli array,
    cioè con a = 0: h(x) \\ge b per x \\ge g0, dove x compare solo nella
    guardia e come argomento di h. Il controesempio dà le mappe a gradini:
    h vale, in x, quanto nel più grande punto della tabella che non supera
    x (nel più piccolo se x sta sotto tutti). L'oracolo calcola l'ipotesi
    su ogni x di una finestra che contiene i punti della tabella e g0 con
    tre interi in più da ogni parte: oltre, h e la guardia sono costanti, e
    la finestra decide; poi la tesi nel punto. Ritorna il problema, o None."""
    _, a, b, guarded, g0, k, c, d, h0 = case
    if a != 0:
        return "BUG: FALSE with a hypothesis that has a for every outside the array property fragment"
    found = re.search(r"counterexample (.*?);", text)
    if not found:
        return "BUG: a FALSE without a readable counterexample"
    point, table = {}, {}
    for part in found.group(1).split(", "):
        m = re.fullmatch(r"h\((-?\d+)\) = (-?\d+)", part.strip())
        if m:
            table[int(m.group(1))] = int(m.group(2))
            continue
        m = re.fullmatch(r"([a-z]) = (-?\d+)", part.strip())
        if not m:
            return "BUG: a FALSE without a readable counterexample"
        point[m.group(1)] = int(m.group(2))
    if not table or "y" not in point:
        return "BUG: a FALSE without a readable counterexample"
    points = sorted(table)

    def h(x):
        below = [p for p in points if p <= x]
        return table[below[-1] if below else points[0]]
    reach = max([abs(p) for p in points] + [abs(g0)]) + 3
    if any((not guarded or x >= g0) and h(x) < b for x in range(-reach, reach + 1)):
        return "BUG: the hypothesis fails for the maps constant between the points of the counterexample"
    y = point["y"]
    value = h(y + k)
    if "r" in point and point["r"] != value:
        return "BUG: the counterexample gives r a value that is not h at its point"
    if y >= h0 and not value >= c * y + d:
        return None
    return "BUG: the statement holds at the counterexample"


# FAMIGLIA recursion.

def make_recursion():
    A = rnd.choice([1, 1, 1, 2, -1])
    a, b, c0 = rnd.randint(-2, 2), rnd.randint(-2, 2), rnd.randint(-3, 3)
    shifted = rnd.random() < 0.4
    if shifted:
        rule = r"\forall n \in \mathbb{N}_{0}\ (f(n + 1) = %s)" % side_tex(([(A, ("app", "f", ([("n", 1)], 0))), (a, ("var", "n"))], a + b))
    else:
        rule = r"\forall n \in \mathbb{N}\ (f(n) = %s)" % side_tex(([(A, ("app", "f", ([("n", 1)], -1))), (a, ("var", "n"))], b))
    # f(i + 1) = A f(i) + a (i + 1) + b: la tesi giusta, o spostata.
    ca, cc, rel = a, a + b, "="
    change = rnd.random()
    if change < 0.2:
        cc += rnd.choice([1, -1])
    elif change < 0.35:
        ca += rnd.choice([1, -1])
    elif change < 0.5:
        rel = rnd.choice(["le", "ge", "<", ">"])
    bound = rnd.choice([None, None, 10, 100])
    left = side_tex(([(A, ("var", "s")), (ca, ("var", "i"))], cc))
    guard = r"s = f(i)" + (r" \land i < %d" % bound if bound else "")
    statement = (r"$\displaystyle (f \colon \mathbb{N}_{0} \to \mathbb{Z} \land f(0) = %d \land %s) \implies \forall i \in \mathbb{N}_{0}\ "
                 r"\forall s \in \mathbb{Z}\ (%s \implies %s %s f(i + 1))$" % (c0, rule, guard, left, RELATIONS[rel]))
    return statement, ("recursion", A, a, b, c0, ca, cc, rel, bound)


def recursion_true(case):
    """La tesi, con f calcolata da f(0) e dalla regola, per i da 0 a 300."""
    _, A, a, b, c0, ca, cc, rel, bound = case
    f = [c0]
    for n in range(1, 302):
        f.append(A * f[n - 1] + a * n + b)
    for i in range(301):
        if bound is not None and i >= bound:
            break
        if not compare(rel, A * f[i] + ca * i + cc, f[i + 1]):
            return False
    return True


# FAMIGLIA contract.

def make_contract():
    a, b = rnd.choice([1, 1, 2, 0, -1]), rnd.randint(-2, 2)
    guarded = rnd.random() < 0.7
    g0 = rnd.randint(-2, 2)
    k = rnd.choice([0, 0, 1, -1])
    c, d = rnd.choice([a, a, a - 1, a + 1]), rnd.choice([b, b, b - 1, b + 1, b + a * k])
    h0 = rnd.choice([g0, g0, g0 - 1, g0 + 1, g0 - k])
    hypothesis_body = r"h(x) \ge %s" % side_tex(([(a, ("var", "x"))], b))
    if guarded:
        hypothesis_body = r"x \ge %d \implies %s" % (g0, hypothesis_body)
    argument = affine_tex([("y", 1)], k)
    right = side_tex(([(c, ("var", "y"))], d))
    if rnd.random() < 0.5:
        body = r"y \ge %d \implies h(%s) \ge %s" % (h0, argument, right)
    else:
        body = r"y \ge %d \land r = h(%s) \implies r \ge %s" % (h0, argument, right)
    chain = r"\forall y, r \in \mathbb{Z}" if "r =" in body else r"\forall y \in \mathbb{Z}"
    statement = (r"$\displaystyle (h \colon \mathbb{Z} \to \mathbb{Z} \land \forall x \in \mathbb{Z}\ (%s)) \implies %s\ (%s)$"
                 % (hypothesis_body, chain, body))
    return statement, ("contract", a, b, guarded, g0, k, c, d, h0)


def contract_true(case):
    """La tesi sulla mappa più piccola che soddisfa l'ipotesi."""
    _, a, b, guarded, g0, k, c, d, h0 = case
    def h(x):
        return a * x + b if not guarded or x >= g0 else -10 ** 9
    return all(h(y + k) >= c * y + d for y in range(max(h0, -200), 201))


# L'esecuzione e il confronto.

def run(path, count):
    result = subprocess.run([MR, path], capture_output=True, text=True, timeout=3600)
    lines = [l.split(". ", 1)[1] for l in result.stdout.splitlines() if re.match(r"\s*\d+\. ", l)]
    if len(lines) != count or result.returncode not in (0, 1):
        print("BUG: the program answered %d of %d statements (exit %d)\n%s" % (len(lines), count, result.returncode, result.stderr[-2000:]))
        sys.exit(1)
    if "WARNING" in result.stdout:
        print("BUG: a step failed its independent check: %s" % [l for l in result.stdout.splitlines() if "WARNING" in l][0])
    return lines


def main():
    makers = [make_ground, make_ground, lambda: make_ground("witness"), lambda: make_ground("quotient"), make_multiset, make_recursion, make_contract]
    cases = [rnd.choice(makers)() for _ in range(COUNT)]
    path = os.path.join(WORK, "uninterpreted_%d.tex" % SEED)
    with open(path, "w", encoding="utf-8") as out:
        out.write("\\begin{enumerate}\n")
        for statement, _ in cases:
            out.write("\\item %s\n" % statement)
        out.write("\\end{enumerate}\n")
    tally = {}
    log = open(LOG, "w", encoding="utf-8") if LOG else None
    for number, (text, (statement, case)) in enumerate(zip(run(path, COUNT), cases), 1):
        family = case[0]
        verdict = "P" if text.startswith("PROVED") else "R" if text.startswith("FALSE") else "N"
        problem = None
        if family in ("ground", "witness", "quotient", "multiset"):
            refuted = ground_search(case) is not None
            vacuous = ground_search(case, want_model_only=True) is None
            truth = "vacuous" if vacuous else "false" if refuted else "true?"
            if verdict == "P" and refuted:
                problem = "BUG: proved, but maps in the window refute it"
            elif verdict == "P" and vacuous:
                problem = "BUG: proved from hypotheses that no map satisfies"
            elif verdict == "R":
                problem = check_counterexample(case, text) if family != "multiset" else "BUG: FALSE, but the rule of the multisets only proves"
            elif verdict == "N" and family == "ground" and not vacuous and ground_search(case, inside=True) is not None:
                problem = "NOTE: false in the window at points of the domains, not refuted (%s)" % text[:120]
        else:
            true = recursion_true(case) if family == "recursion" else contract_true(case)
            truth = "true" if true else "false"
            if verdict == "P" and not true:
                problem = "BUG: proved, but a model of the hypotheses refutes it"
            elif verdict == "R":
                problem = contract_steps(case, text) if family == "contract" else \
                    "BUG: FALSE with a hypothesis that has a for every outside the array property fragment"
        if verdict == "P" and not problem and "certificate checked" not in text:
            problem = "NOTE: proved without a checked certificate (%s)" % text[:120]
        key = (family, truth, verdict)
        tally[key] = tally.get(key, 0) + 1
        if log:
            log.write("%d\t%s\t%s\t%s\t%s\n" % (number, family, truth, verdict, statement))
        if problem:
            print("%s\n   %d: %s\n   %s" % (problem, number, statement, text[:200]))
    if log:
        log.close()
    print("uninterpreted seed %d:" % SEED, ", ".join("%s/%s/%s=%d" % (f, t, v, n) for (f, t, v), n in sorted(tally.items())))


main()
