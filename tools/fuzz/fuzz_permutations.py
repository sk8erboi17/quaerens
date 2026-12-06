"""Fuzzing differenziale degli enunciati sui gruppi di permutazioni.

Uso: python3 -I fuzz_permutations.py <eseguibile> <seme> <quanti> <cartella di lavoro> [<checker>]

Genera enunciati a caso nella notazione della sezione 5.13 di INSTRUCTION.md:
permutazioni di {1, ..., 5} scritte in cicli o su due righe, prodotti e
potenze (anche con una lettera intera), \\mathrm{Sym}(m), \\mathrm{Alt}(m),
sottogruppi generati, elenchi, insiemi dati da una condizione o come
immagine, intersezioni; periodi, numeri di elementi, immagini di punti;
uguaglianze, appartenenze, inclusioni, confronti e divisibilità tra numeri;
connettivi e quantificatori su insiemi di permutazioni, su intervalli di
punti e su Z, N, N0. E i gruppi finiti (45a, 45b): \\le e \\trianglelefteq,
quantificatori sui sottogruppi e sui normali, \\cong e \\not\\cong, quozienti,
indici, insiemi tra i generatori, e i gruppi con un nome (\\mathrm{Q}_{8},
(\\mathbb{Z}_{n}, +), (\\mathcal{U}(\\mathbb{Z}_{n}), \\cdot), \\times), con
lettere sui loro elementi e sui loro sottogruppi.

L'oracolo è scritto qui e non chiama mai il programma. Rappresenta ogni
permutazione come la tupla delle immagini di 1, ..., 6, con il prodotto fg
in cui f agisce per prima, e calcola ogni insieme elencandone gli elementi:
\\mathrm{Sym}(m) con itertools, il sottogruppo generato chiudendo
l'insieme rispetto ai prodotti finché non cresce più. Una lettera intera,
che compare solo negli esponenti, prova tutti gli interi di una finestra
più lunga di 60 = mcm(1, ..., 6): ogni permutazione di sei punti ha periodo
che divide 60, quindi f^k dipende solo dal resto di k modulo 60 e la
finestra contiene ogni resto, per Z e N0 a partire da -60 o da 0, per N da 1.

I gruppi con un nome l'oracolo li costruisce a modo suo, non come
permutazioni: i resti come interi con la somma o il prodotto modulo n, i
quaternioni come matrici complesse 2 x 2 generate da i e j, il prodotto
diretto come coppie. I sottogruppi li trova come join di sottogruppi
ciclici (ogni sottogruppo H è il join dei <h> con h in H), i quozienti
come insiemi di laterali, e l'isomorfismo provando le immagini di un
insieme minimo di generatori.

Con il quinto argomento, il verificatore compilato da solo, ogni
certificato scritto dal motore gli viene dato due volte, con le due verità:
la verità che accetta deve essere quella dell'oracolo, e quella giusta deve
essere accettata.

BUG: dimostrato un enunciato falso, dichiarato falso un enunciato vero, o
un certificato con la verità sbagliata accettato dal verificatore.
SUSPECT: un verdetto senza il certificato controllato, o un certificato con
la verità giusta che il verificatore non accetta.
NOTE: un enunciato non deciso (UNSUPPORTED o NOT PROVED), da guardare se
sono molti.
"""
import itertools
import os
from math import gcd
import random
import re
import subprocess
import sys

MR, SEED, COUNT, WORK = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
CHECKER = sys.argv[5] if len(sys.argv) > 5 else None
rnd = random.Random(SEED)
SIZE = 6
ID = tuple(range(1, SIZE + 1))
WINDOW = 60


# L'ARITMETICA DELL'ORACOLO, su tuple di SIZE immagini.

def mul(f, g):
    return tuple(g[f[i] - 1] for i in range(SIZE))


def inverse(f):
    out = [0] * SIZE
    for i, x in enumerate(f):
        out[x - 1] = i + 1
    return tuple(out)


def power(f, e):
    if e < 0:
        f, e = inverse(f), -e
    out = ID
    for _ in range(e):
        out = mul(out, f)
    return out


def order(f):
    k, p = 1, f
    while p != ID:
        p, k = mul(p, f), k + 1
    return k


def even(f):
    seen, moves = set(), 0
    for i in range(1, SIZE + 1):
        j, length = i, 0
        while j not in seen:
            seen.add(j)
            j, length = f[j - 1], length + 1
        moves += max(length - 1, 0)
    return moves % 2 == 0


def symmetric(m, alternating):
    out = set()
    for p in itertools.permutations(range(1, m + 1)):
        f = tuple(p) + tuple(range(m + 1, SIZE + 1))
        if not alternating or even(f):
            out.add(f)
    return frozenset(out)


def generated(gens):
    group, frontier = {ID}, [ID]
    while frontier:
        x = frontier.pop()
        for g in gens:
            y = mul(x, g)
            if y not in group:
                group.add(y)
                frontier.append(y)
    return frozenset(group)


# I GRUPPI DELL'ORACOLO: un gruppo è (elementi, prodotto, neutro), con
# elementi di qualunque tipo: tuple di immagini, interi, matrici, coppie.

def close(gens, product, e):
    """Il sottogruppo generato da gens: i prodotti a destra dal neutro."""
    group, frontier = {e}, [e]
    while frontier:
        x = frontier.pop()
        for g in gens:
            tick()
            y = product(x, g)
            if y not in group:
                group.add(y)
                frontier.append(y)
    return frozenset(group)


def matrix(a, b):
    return (a[0] * b[0] + a[1] * b[2], a[0] * b[1] + a[1] * b[3], a[2] * b[0] + a[3] * b[2], a[2] * b[1] + a[3] * b[3])


NAMED = {}


def named_group(n):
    """Il gruppo con un nome del nodo n, come (elementi, prodotto, neutro)."""
    key = tex(n)
    if key in NAMED:
        return NAMED[key]
    k = n[0]
    if k == "zadd":
        m = n[1]
        out = (frozenset(range(m)), lambda a, b, m=m: (a + b) % m, 0)
    elif k == "units":
        m = n[1]
        out = (frozenset(a for a in range(m) if gcd(a, m) == 1), lambda a, b, m=m: a * b % m, 1 % m)
    elif k == "quat":
        e = (1, 0, 0, 1)
        out = (close([(1j, 0, 0, -1j), (0, 1, -1, 0)], matrix, e), matrix, e)
    elif k in ("sym", "alt"):
        m = n[1]
        el = frozenset(p for p in itertools.permutations(range(m)) if k == "sym" or even(tuple(x + 1 for x in p) + tuple(range(m + 1, SIZE + 1))))
        out = (el, lambda f, g: tuple(g[f[i]] for i in range(len(f))), tuple(range(m)))
    else:
        a, b = named_group(n[1]), named_group(n[2])
        out = (frozenset((x, y) for x in a[0] for y in b[0]), lambda p, q, a=a, b=b: (a[1](p[0], q[0]), b[1](p[1], q[1])), (a[2], b[2]))
    NAMED[key] = out
    return out


def is_sub(h, g, product):
    return len(h) > 0 and h <= g and all(product(x, y) in h for x in h for y in h if tick() is None)


def inverse_in(x, product, e):
    y = x
    while product(y, x) != e:
        tick()
        y = product(y, x)
    return y


def is_normal(h, g, product, e):
    return is_sub(h, g, product) and all(product(product(inverse_in(x, product, e), y), x) in h for x in g for y in h if tick() is None)


SUBGROUPS = {}


def subgroups(g, product, e):
    """I sottogruppi del gruppo g: i ciclici, poi i join a coppie."""
    if g in SUBGROUPS:
        return SUBGROUPS[g]
    found = {close([x], product, e) for x in g}
    while True:
        new = set()
        for a, b in itertools.combinations(list(found), 2):
            j = close(list(a | b), product, e)
            if j not in found:
                new.add(j)
        if not new:
            break
        found |= new
    SUBGROUPS[g] = sorted(found, key=len)
    return SUBGROUPS[g]


def period(x, product, e):
    k, y = 1, x
    while y != e:
        tick()
        y, k = product(y, x), k + 1
    return k


def quotient(g, n, product, e):
    """Le classi n x, con il prodotto dei rappresentanti."""
    classes = {}
    for x in g:
        classes.setdefault(frozenset(product(y, x) for y in n), x)
    cls = lambda x: frozenset(product(y, x) for y in n)
    return (frozenset(classes), lambda a, b: cls(product(classes[a], classes[b])), cls(e))


def isomorphic(a, b):
    """Un isomorfismo da un insieme minimo di generatori di a, provando le
    immagini dello stesso periodo ed estendendo sui prodotti."""
    (ga, pa, ea), (gb, pb, eb) = a, b
    if len(ga) != len(gb):
        return False
    if sorted(period(x, pa, ea) for x in ga) != sorted(period(x, pb, eb) for x in gb):
        return False
    elements = sorted(ga, key=repr)
    gens = None
    for r in range(len(elements) + 1):
        for c in itertools.combinations(elements, r):
            if len(close(list(c), pa, ea)) == len(ga):
                gens = c
                break
        if gens is not None:
            break
    choices = [[y for y in gb if period(y, pb, eb) == period(g, pa, ea)] for g in gens]
    for images in itertools.product(*choices):
        f, frontier, good = {ea: eb}, [ea], True
        while frontier and good:
            x = frontier.pop()
            for g, y in zip(gens, images):
                tick()
                xg, fy = pa(x, g), pb(f[x], y)
                if xg in f:
                    if f[xg] != fy:
                        good = False
                        break
                else:
                    f[xg] = fy
                    frontier.append(xg)
        if good and len(set(f.values())) == len(ga):
            return True
    return False


# IL GENERATORE: ogni nodo è una tupla (tipo, ...), che sa scriversi in LaTeX
# e calcolarsi. scope tiene le lettere legate: nome -> 'perm', 'point', 'int',
# 'set' (un sottogruppo di un gruppo di permutazioni), o ('nset', g) e
# ('nel', g) per un sottogruppo e un elemento del gruppo con un nome g.

class Gen:
    def __init__(self):
        self.n = rnd.choice([3, 3, 4, 4, 5])
        self.used = 0
        self.domain = {}

    def fresh(self, pool):
        self.used += 1
        return pool[self.used % len(pool)] + ("_{%d}" % (self.used // len(pool)) if self.used >= len(pool) else "")

    def letters(self, scope, kind):
        return [v for v, k in scope.items() if k == kind]

    def cycle(self):
        points = rnd.sample(range(1, self.n + 1), rnd.randint(2, self.n))
        return ("cycle", tuple(points))

    def perm_primary(self, scope, depth):
        r = rnd.random()
        perms = self.letters(scope, "perm")
        if perms and r < 0.35:
            return ("var", rnd.choice(perms))
        if r < 0.42:
            return ("id",)
        if r < 0.5:
            images = list(range(1, self.n + 1))
            rnd.shuffle(images)
            return ("two", tuple(images))
        if r < 0.85 or depth > 2:
            return self.cycle() if rnd.random() < 0.7 else ("prod", self.cycle(), self.cycle())
        return self.perm(scope, depth + 1)

    def exponent(self, scope):
        ints = self.letters(scope, "int") + self.letters(scope, "point")
        if ints and rnd.random() < 0.5:
            return ("evar", rnd.choice(ints), rnd.choice([1, 1, -1]))
        return ("enum", rnd.choice([-2, -1, 2, 3, 0, 5]))

    def perm(self, scope, depth=0):
        factors = []
        for _ in range(rnd.choice([1, 1, 2, 2, 3])):
            f = self.perm_primary(scope, depth)
            if rnd.random() < 0.3:
                f = ("pow", f, self.exponent(scope))
            factors.append(f)
        node = factors[0]
        for f in factors[1:]:
            node = ("prod", node, f)
        return node

    def perm_set(self, scope, depth=0):
        r = rnd.random()
        sets = self.letters(scope, "set")
        if sets and r < 0.25:
            return ("svar", rnd.choice(sets))
        if sets and r < 0.32:
            return ("gen", (("svar", rnd.choice(sets)), self.perm(scope, 2)))
        if r < 0.3 or depth > 1:
            return ("sym" if rnd.random() < 0.6 else "alt", rnd.randint(2, self.n))
        if r < 0.45:
            return ("gen", tuple(self.perm(scope, 2) for _ in range(rnd.randint(1, 2))))
        if r < 0.6:
            return ("list", tuple(self.perm(scope, 2) for _ in range(rnd.randint(1, 3))))
        if r < 0.75:
            v = self.fresh("xyzuvw")
            domain = self.perm_set(scope, depth + 1)
            inner = dict(scope, **{v: "perm"})
            return ("filter", v, domain, self.formula(inner, 3))
        if r < 0.88:
            v = self.fresh("xyzuvw")
            domain = self.perm_set(scope, depth + 1)
            inner = dict(scope, **{v: "perm"})
            return ("image", v, domain, self.perm(inner, 2))
        return ("cap", self.perm_set(scope, depth + 1), self.perm_set(scope, depth + 1))

    def group(self, scope):
        """Un gruppo di permutazioni: Sym, Alt, un generato o una lettera."""
        r = rnd.random()
        sets = self.letters(scope, "set")
        if sets and r < 0.3:
            return ("svar", rnd.choice(sets))
        if r < 0.65:
            return ("sym" if rnd.random() < 0.5 else "alt", rnd.randint(2, min(self.n, 4)))
        return ("gen", tuple(self.perm(scope, 2) for _ in range(rnd.randint(1, 2))))

    def named(self, factor=False):
        r = rnd.random()
        if r < 0.3:
            return ("zadd", rnd.randint(1, 6 if factor else 12))
        if r < 0.55:
            return ("units", rnd.randint(2, 10 if factor else 21))
        if r < 0.65:
            return ("quat",)
        if factor:
            return ("sym", rnd.randint(2, 3)) if r < 0.85 else ("alt", rnd.randint(3, 4))
        return ("direct", self.named(True), self.named(True))

    def side(self, scope):
        """Un membro di \\cong: un gruppo di permutazioni, uno con un nome o un
        quoziente per una lettera sui normali."""
        r = rnd.random()
        normals = [v for v in self.letters(scope, "set") if self.domain[v][1]]
        if normals and r < 0.25:
            v = rnd.choice(normals)
            return ("quot", self.domain[v][0], ("svar", v))
        if r < 0.35:
            m = rnd.randint(2, 4)
            return ("quot", ("sym", m), ("alt", m))
        if r < 0.65:
            return self.named()
        return self.group(scope)

    def group_atom(self, scope):
        r = rnd.random()
        subs = self.letters(scope, "set")
        if r < 0.3:
            return (rnd.choice(["sub", "normal"]), self.perm_set(scope, 1), self.perm_set(scope, 1))
        if r < 0.65:
            return (rnd.choice(["iso", "noniso"]), self.side(scope), self.side(scope))
        rel = rnd.choice(["num=", "num-neq", "<", "<=", "divides"])
        if subs and r < 0.85:
            v = rnd.choice(subs)
            g, normal = self.domain[v]
            number = ("qcard", g, ("svar", v)) if normal and rnd.random() < 0.5 else ("index", g, ("svar", v))
            return (rel, number, ("num", rnd.randint(1, 12)))
        return (rel, ("card", self.named()), ("num", rnd.randint(1, 24)))

    def named_formula(self, scope, g, depth=0):
        """Una formula sul gruppo con un nome g, con lettere sui suoi
        elementi e sui suoi sottogruppi."""
        sets = [v for v, k in scope.items() if k == ("nset", g)]
        elements = [v for v, k in scope.items() if k == ("nel", g)]
        r = rnd.random()
        if depth < 2 and r < 0.3:
            quant = rnd.choice(["forall", "exists"])
            if rnd.random() < 0.5:
                v = self.fresh("HKL")
                normal = rnd.random() < 0.4
                over = ("nvar", rnd.choice(sets), g) if sets and rnd.random() < 0.3 else g
                return (quant + "_nsub", v, normal, over, self.named_formula(dict(scope, **{v: ("nset", g)}), g, depth + 1), g)
            v = self.fresh("xyz")
            over = ("nvar", rnd.choice(sets), g) if sets and rnd.random() < 0.4 else g
            return (quant + "_nel", v, over, self.named_formula(dict(scope, **{v: ("nel", g)}), g, depth + 1), g)
        if depth < 2 and r < 0.45:
            return (rnd.choice(["and", "or", "implies"]), self.named_formula(scope, g, depth + 1), self.named_formula(scope, g, depth + 1))
        set_of = lambda: ("nvar", rnd.choice(sets), g) if sets and rnd.random() < 0.8 else g
        if elements and r < 0.65:
            x = ("nevar", rnd.choice(elements), g)
            s = rnd.random()
            if s < 0.3:
                return ("npow", x, rnd.choice([1, 2, 3, 4, 6]), g)
            if s < 0.5:
                return (rnd.choice(["num=", "<=", "divides"]), ("norder", x, g), ("num", rnd.randint(1, 6)))
            if s < 0.75 and len(elements) > 1:
                return ("ncommute", x, ("nevar", rnd.choice(elements), g), g)
            return ("nin", x, set_of(), g)
        s = rnd.random()
        if s < 0.25:
            return (rnd.choice(["iso", "noniso"]), set_of(), self.named() if rnd.random() < 0.5 else ("sym", rnd.randint(2, 3)))
        if s < 0.45:
            return (rnd.choice(["nsub", "nnormal"]), set_of(), set_of(), g)
        if s < 0.6:
            return (rnd.choice(["set=", "set-neq"]), set_of(), set_of())
        if s < 0.8 and sets:
            v = rnd.choice(sets)
            return (rnd.choice(["num=", "<=", "divides"]), ("ncard", ("ncap", ("nvar", v, g), set_of(), g)), ("num", rnd.randint(1, 8)))
        return (rnd.choice(["num=", "num-neq", "<=", "divides"]), ("ncard", set_of()), ("num", rnd.randint(1, 12)))

    def point(self, scope):
        points = self.letters(scope, "point")
        if points and rnd.random() < 0.5:
            return ("pvar", rnd.choice(points))
        return ("pnum", rnd.randint(1, self.n))

    def number(self, scope):
        r = rnd.random()
        if r < 0.3:
            return ("order", self.perm(scope, 2))
        if r < 0.5:
            return ("card", self.perm_set(scope, 1))
        if r < 0.75:
            return ("apply", self.perm_primary(scope, 3), self.point(scope))
        if r < 0.85:
            return self.point(scope)
        return ("num", rnd.randint(0, 12))

    def atom(self, scope):
        r = rnd.random()
        if rnd.random() < 0.25:
            return self.group_atom(scope)
        if r < 0.25:
            return (rnd.choice(["=", "neq"]), self.perm(scope), self.perm(scope))
        if r < 0.45:
            return (rnd.choice(["in", "notin"]), self.perm(scope), self.perm_set(scope))
        if r < 0.6:
            return (rnd.choice(["set=", "set-neq", "subset", "proper", "supset", "supsetneq"]), self.perm_set(scope), self.perm_set(scope))
        return (rnd.choice(["num=", "num-neq", "<", "<=", ">", ">=", "divides", "ndivides"]), self.number(scope), self.number(scope))

    def formula(self, scope, depth=0):
        r = rnd.random()
        if depth >= 3 or r < 0.35:
            return self.atom(scope)
        if r < 0.55:
            return (rnd.choice(["and", "or", "implies", "iff"]), self.formula(scope, depth + 1), self.formula(scope, depth + 1))
        if r < 0.6:
            return ("not", self.formula(scope, depth + 1))
        quant = rnd.choice(["forall", "exists"])
        kind = rnd.choice(["perm", "perm", "point", "int", "sub", "sub", "named"])
        if kind == "sub":
            v = self.fresh("HKL")
            g = self.group(scope)
            normal = rnd.random() < 0.4
            self.domain[v] = (g, normal)
            return (quant + "_sub", v, normal, g, self.formula(dict(scope, **{v: "set"}), depth + 1))
        if kind == "named":
            return self.named_formula({}, self.named(), 1)
        if kind == "perm":
            v = self.fresh("fgh")
            return (quant, v, self.perm_set(scope, 1), self.formula(dict(scope, **{v: "perm"}), depth + 1))
        if kind == "point":
            v = self.fresh("ij")
            return (quant, v, ("range", self.n), self.formula(dict(scope, **{v: "point"}), depth + 1))
        v = self.fresh("km")
        return (quant, v, ("ints", rnd.choice(["Z", "N", "N0"])), self.formula(dict(scope, **{v: "int"}), depth + 1))


# LA SCRITTURA IN LATEX

def tex(n):
    k = n[0]
    if k == "cycle":
        return "(" + "\\,".join(map(str, n[1])) + ")"
    if k == "id":
        return "\\mathrm{id}"
    if k == "two":
        m = len(n[1])
        return ("\\begin{pmatrix} " + " & ".join(map(str, range(1, m + 1))) + " \\\\ "
                + " & ".join(map(str, n[1])) + " \\end{pmatrix}")
    if k in ("var", "pvar", "svar", "nvar", "nevar"):
        return n[1]
    if k == "zadd":
        return "(\\mathbb{Z}_{%d}, +)" % n[1]
    if k == "units":
        return "(\\mathcal{U}(\\mathbb{Z}_{%d}), \\cdot)" % n[1]
    if k == "quat":
        return "\\mathrm{Q}_{8}"
    if k == "direct":
        return tex(n[1]) + " \\times " + tex(n[2])
    if k == "quot":
        return tex(n[1]) + " / " + tex(n[2])
    if k == "index":
        return "|%s : %s|" % (tex(n[1]), tex(n[2]))
    if k == "qcard":
        return "|%s / %s|" % (tex(n[1]), tex(n[2]))
    if k in ("ncard",):
        return "|" + tex(n[1]) + "|"
    if k == "ncap":
        return tex(n[1]) + " \\cap " + tex(n[2])
    if k == "norder":
        return "|" + tex(n[1]) + "|"
    if k == "npow":
        return "%s^{%d} = \\mathrm{id}" % (tex(n[1]), n[2])
    if k == "ncommute":
        return "%s %s = %s %s" % (tex(n[1]), tex(n[2]), tex(n[2]), tex(n[1]))
    if k == "nin":
        return tex(n[1]) + " \\in " + tex(n[2])
    if k in ("forall_sub", "exists_sub", "forall_nsub", "exists_nsub"):
        return "\\%s %s %s %s\\ (%s)" % (k.split("_")[0], n[1], "\\trianglelefteq" if n[2] else "\\le", tex(n[3]), tex(n[4]))
    if k in ("forall_nel", "exists_nel"):
        return "\\%s %s \\in %s\\ (%s)" % (k.split("_")[0], n[1], tex(n[2]), tex(n[3]))
    if k == "prod":
        return tex(n[1]) + " " + tex(n[2])
    if k == "pow":
        base = tex(n[1]) if n[1][0] in ("cycle", "id", "two", "var") else "(" + tex(n[1]) + ")"
        e = n[2]
        exponent = str(e[1]) if e[0] == "enum" else ("-" if e[2] < 0 else "") + e[1]
        return base + "^{" + exponent + "}"
    if k in ("sym", "alt"):
        return "\\mathrm{%s}(%d)" % ("Sym" if k == "sym" else "Alt", n[1])
    if k == "gen":
        return "\\langle " + ", ".join(tex(p) for p in n[1]) + " \\rangle"
    if k == "list":
        return "\\{" + ", ".join(tex(p) for p in n[1]) + "\\}"
    if k == "filter":
        return "\\{%s \\in %s \\mid %s\\}" % (n[1], tex(n[2]), tex(n[3]))
    if k == "image":
        return "\\{%s \\mid %s \\in %s\\}" % (tex(n[3]), n[1], tex(n[2]))
    if k == "cap":
        return tex(n[1]) + " \\cap " + tex(n[2])
    if k == "range":
        return "\\{1, \\ldots, %d\\}" % n[1]
    if k == "ints":
        return {"Z": "\\mathbb{Z}", "N": "\\mathbb{N}", "N0": "\\mathbb{N}_{0}"}[n[1]]
    if k == "pnum" or k == "num":
        return str(n[1])
    if k == "order":
        return "|" + tex(n[1]) + "|"
    if k == "card":
        return "|" + tex(n[1]) + "|"
    if k == "apply":
        base = tex(n[1]) if n[1][0] in ("cycle", "id", "two", "var") else "(" + tex(n[1]) + ")"
        return base + "(" + tex(n[2]) + ")"
    rel = {"=": "=", "neq": "\\neq", "in": "\\in", "notin": "\\notin", "set=": "=", "set-neq": "\\neq",
           "subset": "\\subseteq", "proper": "\\subsetneq", "supset": "\\supseteq", "supsetneq": "\\supsetneq",
           "num=": "=", "num-neq": "\\neq", "<": "<", "<=": "\\le", ">": ">", ">=": "\\ge",
           "divides": "\\mid", "ndivides": "\\nmid", "sub": "\\le", "normal": "\\trianglelefteq",
           "nsub": "\\le", "nnormal": "\\trianglelefteq", "iso": "\\cong", "noniso": "\\not\\cong"}
    if k in rel:
        return tex(n[1]) + " " + rel[k] + " " + tex(n[2])
    if k in ("and", "or", "implies", "iff"):
        op = {"and": "\\land", "or": "\\lor", "implies": "\\implies", "iff": "\\iff"}[k]
        return "(" + tex(n[1]) + ") " + op + " (" + tex(n[2]) + ")"
    if k == "not":
        return "\\lnot (" + tex(n[1]) + ")"
    if k in ("forall", "exists"):
        return "\\%s %s \\in %s\\ (%s)" % (k, n[1], tex(n[2]), tex(n[3]))
    raise ValueError(k)


# IL CALCOLO DELL'ORACOLO

class TooLong(Exception):
    """Il conto dell'oracolo supera BUDGET passi: l'enunciato si scarta."""


BUDGET = 2000000
steps = 0


def tick():
    global steps
    steps += 1
    if steps > BUDGET:
        raise TooLong()


def cycle_perm(points):
    out = list(ID)
    for a, b in zip(points, points[1:] + points[:1]):
        out[a - 1] = b
    return tuple(out)


def value(n, env):
    tick()
    k = n[0]
    if k == "cycle":
        return cycle_perm(n[1])
    if k == "id":
        return ID
    if k == "two":
        return tuple(n[1]) + tuple(range(len(n[1]) + 1, SIZE + 1))
    if k in ("var", "pvar", "svar", "nvar", "nevar"):
        return env[n[1]]
    if k in ("zadd", "units", "quat", "direct"):
        return named_group(n)[0]
    if k == "index":
        return len(value(n[1], env)) // len(value(n[2], env))
    if k == "qcard":
        return len(value(n[1], env)) // len(value(n[2], env))
    if k == "ncard":
        return len(value(n[1], env))
    if k == "ncap":
        return value(n[1], env) & value(n[2], env)
    if k == "norder":
        _, product, e = named_group(n[2])
        return period(value(n[1], env), product, e)
    if k == "prod":
        return mul(value(n[1], env), value(n[2], env))
    if k == "pow":
        e = n[2]
        exponent = e[1] if e[0] == "enum" else env[e[1]] * e[2]
        return power(value(n[1], env), exponent)
    if k in ("sym", "alt"):
        return symmetric(n[1], k == "alt")
    if k == "gen":
        gens = []
        for p in n[1]:
            v = value(p, env)
            gens += list(v) if isinstance(v, frozenset) else [v]
        return generated(gens)
    if k == "list":
        return frozenset(value(p, env) for p in n[1])
    if k == "filter":
        return frozenset(x for x in value(n[2], env) if holds(n[3], dict(env, **{n[1]: x})))
    if k == "image":
        return frozenset(value(n[3], dict(env, **{n[1]: x})) for x in value(n[2], env))
    if k == "cap":
        return value(n[1], env) & value(n[2], env)
    if k == "range":
        return range(1, n[1] + 1)
    if k == "ints":
        return {"Z": range(-WINDOW, 2 * WINDOW), "N": range(1, 2 * WINDOW + 1), "N0": range(0, 2 * WINDOW)}[n[1]]
    if k in ("pnum", "num"):
        return n[1]
    if k == "order":
        return order(value(n[1], env))
    if k == "card":
        return len(value(n[1], env))
    if k == "apply":
        return value(n[1], env)[value(n[2], env) - 1]
    raise ValueError(k)


def divides(a, b):
    return b == 0 if a == 0 else b % a == 0


def group_of(n, env):
    """Il gruppo di un membro di \\cong, come (elementi, prodotto, neutro)."""
    k = n[0]
    if k in ("zadd", "units", "quat", "direct"):
        return named_group(n)
    if k == "nvar":
        _, product, e = named_group(n[2])
        return (env[n[1]], product, e)
    if k == "quot":
        g = group_of(n[1], env)
        return quotient(g[0], value(n[2], env), g[1], g[2])
    return (value(n, env), mul, ID)


def holds(n, env):
    k = n[0]
    if k in ("and", "or", "implies", "iff"):
        a, b = holds(n[1], env), holds(n[2], env)
        return a and b if k == "and" else a or b if k == "or" else (not a) or b if k == "implies" else a == b
    if k == "not":
        return not holds(n[1], env)
    tick()
    if k in ("forall", "exists"):
        test = (holds(n[3], dict(env, **{n[1]: x})) for x in value(n[2], env))
        return all(test) if k == "forall" else any(test)
    if k in ("forall_sub", "exists_sub", "forall_nsub", "exists_nsub"):
        over = value(n[3], env)
        product, e = (mul, ID) if k.endswith("_sub") else named_group(n[5])[1:]
        domain = [h for h in subgroups(over, product, e) if not n[2] or is_normal(h, over, product, e)]
        test = (holds(n[4], dict(env, **{n[1]: h})) for h in domain)
        return all(test) if k.startswith("forall") else any(test)
    if k in ("forall_nel", "exists_nel"):
        test = (holds(n[3], dict(env, **{n[1]: x})) for x in value(n[2], env))
        return all(test) if k == "forall_nel" else any(test)
    if k in ("iso", "noniso"):
        return isomorphic(group_of(n[1], env), group_of(n[2], env)) == (k == "iso")
    if k in ("sub", "normal"):
        a, b = value(n[1], env), value(n[2], env)
        return is_sub(a, b, mul) if k == "sub" else is_normal(a, b, mul, ID)
    if k in ("nsub", "nnormal"):
        _, product, e = named_group(n[3])
        a, b = value(n[1], env), value(n[2], env)
        return is_sub(a, b, product) if k == "nsub" else is_normal(a, b, product, e)
    if k in ("npow", "ncommute"):
        _, product, e = named_group(n[-1])
        x = value(n[1], env)
        if k == "ncommute":
            y = value(n[2], env)
            return product(x, y) == product(y, x)
        y = e
        for _ in range(n[2]):
            y = product(y, x)
        return y == e
    if k == "nin":
        return value(n[1], env) in value(n[2], env)
    a, b = value(n[1], env), value(n[2], env)
    # Le relazioni si calcolano solo quella chiesta: <= tra una permutazione e
    # un insieme non avrebbe senso.
    relation = {"=": lambda: a == b, "neq": lambda: a != b, "in": lambda: a in b, "notin": lambda: a not in b,
                "set=": lambda: a == b, "set-neq": lambda: a != b, "subset": lambda: a <= b, "proper": lambda: a < b,
                "supset": lambda: a >= b, "supsetneq": lambda: a > b, "num=": lambda: a == b, "num-neq": lambda: a != b,
                "<": lambda: a < b, "<=": lambda: a <= b, ">": lambda: a > b, ">=": lambda: a >= b,
                "divides": lambda: divides(a, b), "ndivides": lambda: not divides(a, b)}
    return relation[k]()


def main():
    global steps
    cases = []
    while len(cases) < COUNT:
        g = Gen()
        f = g.formula({})
        text = tex(f)
        # Il programma riconosce la notazione da un ciclo, da Sym, Alt, id o da
        # un gruppo con un nome: una formula che non ne ha nessuno andrebbe a un
        # altro capitolo.
        if not re.search(r"\(\d+\\,\d|\\mathrm\{(Sym|Alt|id)\}|\\mathrm\{Q\}_|\(\\mathbb\{Z\}_|\(\\mathcal\{U\}", text):
            continue
        # Un enunciato troppo lungo da calcolare per l'oracolo si scarta.
        steps = 0
        try:
            cases.append((text, holds(f, {})))
        except TooLong:
            pass
    path = os.path.join(WORK, "fuzz_permutations_%d.tex" % SEED)
    with open(path, "w", encoding="utf-8") as out:
        out.write("\\begin{enumerate}\n")
        for text, truth in cases:
            out.write("\\item $\\displaystyle %s$\n" % text)
        out.write("\\end{enumerate}\n")
    certificates = os.path.join(WORK, "fuzz_permutations_%d.cert" % SEED)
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
            print("NOTE %d: %s\n      %s" % (number, answer[:100], text))
    print("seed %d:" % SEED, ", ".join("%s %s=%d" % ("true" if k[0] else "false", k[1], v) for k, v in sorted(tally.items())))
    if CHECKER:
        check_certificates(cases, decided, certificates)


def check_certificates(cases, decided, certificates):
    """Dà al verificatore ogni certificato con le due verità e confronta con l'oracolo."""
    with open(certificates, encoding="utf-8") as source:
        statements = re.findall(r"^statement (.*)$", source.read(), re.M)
    if len(statements) != len(decided):
        print("SUSPECT: %d certificates for %d decided statements" % (len(statements), len(decided)))
        return
    path = os.path.join(WORK, "fuzz_permutations_%d_both.cert" % SEED)
    with open(path, "w", encoding="utf-8") as out:
        for statement in statements:
            for claim in ("true", "false"):
                out.write("certificate permutations\nstatement %s\nclaim %s\nend\n\n" % (statement, claim))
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
