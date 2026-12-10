"""Fuzzing differenziale degli enunciati sugli anelli finiti e sui polinomi di Z_p[x].

Uso: python3 -I fuzz_finite_rings.py <eseguibile> <seme> <quanti> <cartella di lavoro> [<checker>]

Genera enunciati a caso nella notazione della sezione 5.16 di INSTRUCTION.md
e li confronta con un oracolo scritto qui, che non chiama mai il programma.

Gli anelli finiti sono \\mathbb{Z}_{n}, i quozienti \\mathbb{Z}_{n}[x]/(f) e i
prodotti di due \\mathbb{Z}_{n}, a volte con un nome dato in testa
(A = ... \\implies ...). Le formule hanno classi [a]_{n}, coppie, numeri e
x presi dal contesto, somme, prodotti, potenze (anche con una lettera
intera), multipli k a; insiemi scritti per elenco o dati da una
condizione, l'anello, aA, \\cap, \\cup e somme di insiemi; =, \\neq, \\in,
\\notin, \\mid tra elementi, \\subseteq, \\subsetneq, \\trianglelefteq, |S|
confrontato con un numero; quantificatori sugli elementi, sugli ideali e
su N e N0.

L'oracolo tiene un anello finito come l'elenco dei suoi elementi con le
sue operazioni: in Z_n gli interi da 0 a n - 1; in Z_n[x]/(f) le tuple dei
coefficienti dei resti, con il prodotto ridotto dividendo per f reso
monico; in un prodotto le coppie. Gli insiemi sono frozenset. Gli ideali
si trovano senza teoria: ogni ideale è la somma degli ideali principali
dei suoi elementi, quindi si parte dagli aR e si chiude per somme finché
non nasce niente di nuovo. Una lettera intera prova tutti gli interi di
una finestra che contiene un periodo intero dopo l'ultimo valore
irregolare: le potenze di ogni elemento si elencano finché un valore si
ripete, la caratteristica si trova sommando 1, e le costanti confrontate
con la lettera allungano la finestra.

Un terzo degli enunciati è su Z_p[x], con le tre guardie della notazione:
i divisori di P, le fattorizzazioni P = g h, gli ideali che contengono
(P). Un polinomio è la tupla dei suoi coefficienti modulo p; i divisori
di P si trovano provando ogni monico di grado al più deg P e
moltiplicandolo per ogni costante non nulla; le fattorizzazioni sono le
coppie (g, P / g); gli ideali che contengono (P) sono i (d) con d monico
divisore di P, e l'oracolo tiene un ideale come quel d.

Con il quinto argomento, il verificatore compilato da solo, ogni
certificato scritto dal motore gli viene dato due volte, con le due verità:
quella che accetta deve essere quella dell'oracolo, e quella giusta deve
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
import random
import re
import subprocess
import sys
from math import gcd

MR, SEED, COUNT, WORK = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
CHECKER = sys.argv[5] if len(sys.argv) > 5 else None
rnd = random.Random(SEED)
# Oltre questi conti l'oracolo rinuncia all'enunciato, che viene scartato.
MAX_WINDOW = 3000
MAX_STEPS = 400000


class TooLong(Exception):
    """Un enunciato troppo lungo da calcolare per l'oracolo, o che il generatore non sa scrivere."""


steps = 0


def tick():
    global steps
    steps += 1
    if steps > MAX_STEPS:
        raise TooLong()


# I POLINOMI SU Z_n: tuple di coefficienti dal grado 0, senza zeri in cima.

def trim(c, n):
    c = [v % n for v in c]
    while c and c[-1] == 0:
        c.pop()
    return tuple(c)


def padd(f, g, n, sign=1):
    size = max(len(f), len(g))
    return trim([(f[i] if i < len(f) else 0) + sign * (g[i] if i < len(g) else 0) for i in range(size)], n)


def pmul(f, g, n):
    if not f or not g:
        return ()
    out = [0] * (len(f) + len(g) - 1)
    for i, a in enumerate(f):
        for j, b in enumerate(g):
            out[i + j] += a * b
    return trim(out, n)


def pdivmod(f, g, n):
    """Quoziente e resto di f diviso g, con il direttivo di g invertibile modulo n."""
    inv = pow(g[-1], -1, n)
    rest, quotient = list(f), [0] * max(len(f) - len(g) + 1, 1)
    while len(rest) >= len(g) and rest:
        c = rest[-1] * inv % n
        shift = len(rest) - len(g)
        quotient[shift] = c
        for i, b in enumerate(g):
            rest[shift + i] = (rest[shift + i] - c * b) % n
        rest = list(trim(rest, n))
    return trim(quotient, n), tuple(rest)


def pmonic(f, n):
    return trim([c * pow(f[-1], -1, n) for c in f], n) if f else ()


def ptex(c):
    """Il polinomio di coefficienti interi c (dal grado 0) in LaTeX."""
    terms = []
    for d in range(len(c) - 1, -1, -1):
        a = c[d]
        if a == 0:
            continue
        body = "" if d == 0 else "x" if d == 1 else "x^{%d}" % d
        size = abs(a)
        text = str(size) if d == 0 else ("" if size == 1 else str(size)) + body
        terms.append(("-" if a < 0 else "+", text))
    if not terms:
        return "0"
    out = ("-" if terms[0][0] == "-" else "") + terms[0][1]
    for sign, text in terms[1:]:
        out += " %s %s" % (sign, text)
    return out


def ptex_factor(c):
    """Il polinomio c davanti a un insieme o a \\mid: senza parentesi solo
    un numero non negativo o un monomio x^k con coefficiente 1."""
    nonzero = [d for d, a in enumerate(c) if a]
    plain = len(nonzero) == 1 and (c[-1] == 1 or len(c) == 1 and c[0] > 0)
    return ptex(c) if plain else "(%s)" % ptex(c)


# GLI ANELLI FINITI DELL'ORACOLO.

class Ring:
    """Un anello finito: i suoi elementi, le sue operazioni e il suo testo LaTeX."""

    def __init__(self, kind, n=0, modulus=None, factors=None):
        self.kind, self.n, self.factors = kind, n, factors
        if kind == "zmod":
            self.elements = list(range(n))
            self.tex = "\\mathbb{Z}_{%d}" % n
        elif kind == "quot":
            self.monic = pmonic(trim(modulus, n), n)
            self.elements = [trim(c, n) for c in itertools.product(range(n), repeat=len(self.monic) - 1)]
            self.tex = "\\mathbb{Z}_{%d}[x]/(%s)" % (n, ptex(modulus))
        else:
            self.elements = list(itertools.product(*[f.elements for f in factors]))
            self.tex = " \\times ".join(f.tex for f in factors)
        self.zero = self.from_int(0)
        self.one = self.from_int(1)

    def from_int(self, k):
        if self.kind == "zmod":
            return k % self.n
        if self.kind == "quot":
            return trim([k], self.n)
        return tuple(f.from_int(k) for f in self.factors)

    def add(self, a, b, sign=1):
        if self.kind == "zmod":
            return (a + sign * b) % self.n
        if self.kind == "quot":
            return padd(a, b, self.n, sign)
        return tuple(f.add(u, v, sign) for f, u, v in zip(self.factors, a, b))

    def mul(self, a, b):
        tick()
        if self.kind == "zmod":
            return a * b % self.n
        if self.kind == "quot":
            return pdivmod(pmul(a, b, self.n), self.monic, self.n)[1]
        return tuple(f.mul(u, v) for f, u, v in zip(self.factors, a, b))

    def power(self, a, k):
        out = self.one
        for _ in range(k):
            out = self.mul(out, a)
        return out


def ring_pool():
    """Gli anelli che il generatore sceglie: piccoli, perché l'oracolo li percorre.
    I moduli dei quozienti hanno il direttivo invertibile, come vuole la notazione."""
    pool = [Ring("zmod", n) for n in (2, 3, 4, 5, 6, 8, 9, 10, 12)]
    for n, f in ((2, (1, 1, 1)), (3, (1, 0, 1)), (3, (2, 0, 1)), (2, (1, 0, 0, 1)), (2, (1, 1, 0, 1)),
                 (5, (2, 0, 1)), (4, (1, 0, 1)), (3, (0, 0, 2)), (5, (1, 3)), (2, (0, 1, 0, 1))):
        pool.append(Ring("quot", n, f))
    for a, b in ((2, 3), (2, 4), (3, 4), (2, 2), (3, 5)):
        pool.append(Ring("prod", factors=[Ring("zmod", a), Ring("zmod", b)]))
    return pool


POOL = ring_pool()
IDEALS = {}


def ideals_of(R):
    """Tutti gli ideali di R: le somme finite di ideali principali aR."""
    if id(R) not in IDEALS:
        found = {frozenset(R.mul(a, r) for r in R.elements) for a in R.elements}
        grown = True
        while grown:
            grown = False
            for a, b in itertools.combinations(list(found), 2):
                tick()
                c = frozenset(R.add(u, v) for u in a for v in b)
                if c not in found:
                    found.add(c)
                    grown = True
        IDEALS[id(R)] = sorted(found, key=len)
    return IDEALS[id(R)]


def is_ideal(R, s):
    if R.zero not in s:
        return False
    return all(R.add(a, b, -1) in s and R.mul(r, a) in s for a in s for b in s for r in R.elements)


def window(R, constants):
    """Fine della finestra delle lettere intere: si provano i valori da 0 (o 1)
    a E + L - 1, con E oltre l'ultimo indice irregolare delle potenze e delle
    costanti, L il mcm dei periodi delle potenze, della caratteristica e delle
    costanti (k \\mid c e k \\le c hanno periodo c dopo c)."""
    start, period = max(constants, default=0) + 2, 1
    for a in R.elements:
        seen, p, k = {}, R.one, 0
        while p not in seen:
            seen[p] = k
            p, k = R.mul(p, a), k + 1
        start = max(start, seen[p] + 1)
        period = period * (k - seen[p]) // gcd(period, k - seen[p])
    char, s = 1, R.one
    while s != R.zero:
        s, char = R.add(s, R.one), char + 1
    for c in constants + [char]:
        if c:
            period = period * c // gcd(period, c)
    if start + period > MAX_WINDOW:
        raise TooLong()
    return start + period


# IL GENERATORE DEGLI ENUNCIATI SUGLI ANELLI FINITI: alberi a tuple.

class Gen:
    def __init__(self, R):
        self.R = R
        self.used = set()
        self.constants = []

    def fresh(self, names):
        for name in names:
            if name not in self.used:
                self.used.add(name)
                return name
        raise TooLong()

    def letters(self, env, kind):
        return [v for v, t in env.items() if t == kind]

    def anchor(self):
        """Un termine che dice da sé il suo anello: una classe o una coppia di
        classi. Un quoziente non ne ha: lì l'anello lo danno le lettere."""
        R = self.R
        if R.kind == "zmod":
            return ("cls", rnd.randint(0, 2 * R.n), R.n)
        if R.kind == "prod":
            return ("pair", [("cls", rnd.randint(0, f.n - 1), f.n) for f in R.factors])
        raise TooLong()

    def literal(self):
        """Un numero, o x in un quoziente: l'anello viene dal contesto."""
        if self.R.kind == "quot" and rnd.random() < 0.5:
            return ("x",) if rnd.random() < 0.5 else ("mul", ("num", rnd.randint(1, 3)), ("x",))
        return ("num", rnd.randint(0, 6))

    def element(self, env, depth):
        """Un termine elemento di R con almeno una lettera o una classe."""
        letters, ints = self.letters(env, "el"), self.letters(env, "int")
        r = rnd.random()
        if depth <= 0 or r < 0.35:
            base = ("var", rnd.choice(letters)) if letters and rnd.random() < 0.8 else self.anchor()
            if ints and rnd.random() < 0.3:
                k = rnd.choice(ints)
                return ("pow", base, ("ivar", k)) if rnd.random() < 0.6 else ("mult", k, base)
            return base
        if r < 0.5:
            return ("add" if rnd.random() < 0.6 else "sub", self.element(env, depth - 1), self.literal())
        if r < 0.65:
            return ("mul", self.element(env, depth - 1), self.element(env, depth - 1))
        if r < 0.75:
            return ("neg", self.element(env, depth - 1))
        if r < 0.9:
            exponent = ("ivar", rnd.choice(ints)) if ints and rnd.random() < 0.6 else ("num", rnd.randint(0, 5))
            return ("pow", self.element(env, 0), exponent)
        if ints:
            return ("mult", rnd.choice(ints), self.element(env, 0))
        return ("add", self.literal(), self.element(env, depth - 1))

    def anchored(self, env):
        """Si può scrivere un elemento: c'è una lettera, o l'anello ha classi."""
        return bool(self.letters(env, "el")) or self.R.kind != "quot"

    def set_(self, env, depth):
        """Un insieme di elementi di R il cui anello si sa."""
        sets = self.letters(env, "set")
        r = rnd.random()
        if sets and r < 0.25:
            return ("svar", rnd.choice(sets))
        if r < 0.45 and self.anchored(env):
            return ("gen", self.element(env, 0))
        if depth <= 0 or r < 0.55:
            return ("ring",)
        if r < 0.8:
            # La condizione ha insiemi di profondità minore: niente catene di filtri.
            v = self.fresh("abcdeuvw")
            body = self.atom(dict(env, **{v: "el"}), depth - 1)
            self.used.discard(v)
            return ("filter", v, body)
        return (rnd.choice(["cap", "cup", "sum"]), self.set_(env, depth - 1), self.set_(env, depth - 1))

    def written(self):
        """Un insieme scritto per elenco di numeri e x: l'anello dal contesto."""
        return ("list", [self.literal() for _ in range(rnd.randint(1, 3))])

    def atom(self, env, depth=1):
        """Una formula atomica; depth è la profondità dei suoi insiemi."""
        R, ints = self.R, self.letters(env, "int")
        r = rnd.random()
        if ints and r < 0.12:
            op = rnd.choice(["le", "lt", "ge", "eq", "dividedby"])
            c = rnd.randint(1 if op == "dividedby" else 0, 6)
            self.constants.append(c)
            return ("icmp", op, rnd.choice(ints), c)
        if self.anchored(env) and r < 0.45:
            right = self.element(env, 1) if rnd.random() < 0.5 else self.literal()
            return (rnd.choice(["eq", "eq", "neq", "divides"]), self.element(env, 2), right)
        if self.anchored(env) and r < 0.6:
            if rnd.random() < 0.3:
                return (rnd.choice(["in", "notin"]), self.element(env, 1), self.written())
            left = self.element(env, 1) if rnd.random() < 0.6 else self.literal()
            return (rnd.choice(["in", "notin"]), left, self.set_(env, depth))
        if r < 0.75:
            right = self.set_(env, depth) if rnd.random() < 0.6 else self.written()
            return (rnd.choice(["seteq", "setneq", "subset", "proper"]), self.set_(env, depth), right)
        if r < 0.85:
            return ("ideal", self.set_(env, depth) if rnd.random() < 0.5 else self.written())
        op = rnd.choice(["eq", "le", "lt", "divides"])
        return ("ncmp", op, self.set_(env, depth), rnd.randint(1 if op == "divides" else 0, len(R.elements)))

    def formula(self, env, depth):
        r = rnd.random()
        if depth <= 0 or r < 0.3:
            return self.atom(env)
        if r < 0.45:
            op = rnd.choice(["and", "or", "implies", "iff"])
            return (op, self.formula(env, depth - 1), self.formula(env, depth - 1))
        if r < 0.5:
            return ("not", self.formula(env, depth - 1))
        if r < 0.75:
            v = self.fresh("abcdeuvw")
            return (rnd.choice(["forall", "exists"]), v, self.formula(dict(env, **{v: "el"}), depth - 1))
        if r < 0.82:
            v = self.fresh("IJK")
            return (rnd.choice(["forall_ideal", "exists_ideal"]), v, self.formula(dict(env, **{v: "set"}), depth - 1))
        v = self.fresh("kmn")
        return (rnd.choice(["forall_int", "exists_int"]), v, rnd.choice(["N", "N0"]), self.formula(dict(env, **{v: "int"}), depth - 1))


# LA SCRITTURA IN LATEX: rt è il testo dell'anello, il suo nome o la sua costruzione.

RELATION = {"eq": "=", "neq": "\\neq", "divides": "\\mid", "in": "\\in", "notin": "\\notin", "seteq": "=", "setneq": "\\neq",
            "subset": "\\subseteq", "proper": "\\subsetneq", "le": "\\le", "lt": "<", "ge": "\\ge"}
CONNECTIVE = {"and": "\\land", "or": "\\lor", "implies": "\\implies", "iff": "\\iff"}
SIMPLE = ("var", "num", "x", "cls", "pair")


def tex_element(t):
    k = t[0]
    if k in ("var", "x"):
        return t[-1]
    if k == "num":
        return str(t[1])
    if k == "cls":
        return "[%d]_{%d}" % (t[1], t[2])
    if k == "pair":
        return "(" + ", ".join(tex_element(u) for u in t[1]) + ")"
    if k in ("add", "sub"):
        right = "(%s)" % tex_element(t[2]) if t[2][0] in ("add", "sub", "neg") else tex_element(t[2])
        return "%s %s %s" % (tex_element(t[1]), "+" if k == "add" else "-", right)
    if k == "mul":
        return "%s \\cdot %s" % (wrap_product(t[1]), wrap_product(t[2]))
    if k == "neg":
        return "-%s" % wrap_product(t[1])
    if k == "pow":
        base = tex_element(t[1]) if t[1][0] in SIMPLE else "(%s)" % tex_element(t[1])
        return "%s^{%s}" % (base, t[2][1])
    if k == "mult":
        return "%s \\cdot %s" % (t[1], wrap_product(t[2]))
    raise ValueError(k)


def wrap_product(t):
    return "(%s)" % tex_element(t) if t[0] in ("add", "sub", "neg", "mul", "mult") else tex_element(t)


def tex_set(s, rt):
    k = s[0]
    if k == "ring":
        return rt
    if k == "svar":
        return s[1]
    if k == "gen":
        return wrap_product(s[1]) + (" \\cdot " if s[1][0] == "pair" else "") + rt
    if k == "filter":
        return "\\{%s \\in %s \\mid %s\\}" % (s[1], rt, tex_formula(s[2], rt))
    if k == "list":
        return "\\{" + ", ".join(tex_element(u) for u in s[1]) + "\\}"
    op = {"cap": "\\cap", "cup": "\\cup", "sum": "+"}[k]
    return "(%s) %s (%s)" % (tex_set(s[1], rt), op, tex_set(s[2], rt))


def tex_formula(f, rt):
    k = f[0]
    if k in ("eq", "neq", "divides"):
        return "%s %s %s" % (tex_element(f[1]), RELATION[k], tex_element(f[2]))
    if k in ("in", "notin"):
        return "%s %s %s" % (tex_element(f[1]), RELATION[k], tex_set(f[2], rt))
    if k in ("seteq", "setneq", "subset", "proper"):
        return "%s %s %s" % (tex_set(f[1], rt), RELATION[k], tex_set(f[2], rt))
    if k == "ideal":
        return "%s \\trianglelefteq %s" % (tex_set(f[1], rt), rt)
    if k == "icmp":
        if f[1] == "dividedby":
            return "%d \\mid %s" % (f[3], f[2])
        return "%s %s %d" % (f[2], RELATION[f[1]], f[3])
    if k == "ncmp":
        return "|%s| %s %d" % (tex_set(f[2], rt), RELATION[f[1]], f[3])
    if k == "not":
        return "\\lnot (%s)" % tex_formula(f[1], rt)
    if k in CONNECTIVE:
        return "(%s) %s (%s)" % (tex_formula(f[1], rt), CONNECTIVE[k], tex_formula(f[2], rt))
    if k in ("forall", "exists"):
        return "\\%s %s \\in %s\\ (%s)" % (k, f[1], rt, tex_formula(f[2], rt))
    if k in ("forall_ideal", "exists_ideal"):
        return "\\%s %s \\trianglelefteq %s\\ (%s)" % (k.split("_")[0], f[1], rt, tex_formula(f[2], rt))
    if k in ("forall_int", "exists_int"):
        domain = "\\mathbb{N}" if f[2] == "N" else "\\mathbb{N}_{0}"
        return "\\%s %s \\in %s\\ (%s)" % (k.split("_")[0], f[1], domain, tex_formula(f[3], rt))
    raise ValueError(k)


# L'ORACOLO DEGLI ANELLI FINITI.

def ev(t, R, env):
    k = t[0]
    if k == "var":
        return env[t[1]]
    if k == "num":
        return R.from_int(t[1])
    if k == "x":
        return trim([0, 1], R.n)
    if k == "cls":
        return t[1] % t[2]
    if k == "pair":
        return tuple(ev(u, f, env) for u, f in zip(t[1], R.factors))
    if k in ("add", "sub"):
        return R.add(ev(t[1], R, env), ev(t[2], R, env), 1 if k == "add" else -1)
    if k == "mul":
        return R.mul(ev(t[1], R, env), ev(t[2], R, env))
    if k == "neg":
        return R.add(R.zero, ev(t[1], R, env), -1)
    if k == "pow":
        return R.power(ev(t[1], R, env), env[t[2][1]] if t[2][0] == "ivar" else t[2][1])
    if k == "mult":
        return R.mul(R.from_int(env[t[1]]), ev(t[2], R, env))
    raise ValueError(k)


def ev_set(s, R, env):
    k = s[0]
    if k == "ring":
        return frozenset(R.elements)
    if k == "svar":
        return env[s[1]]
    if k == "gen":
        a = ev(s[1], R, env)
        return frozenset(R.mul(a, r) for r in R.elements)
    if k == "filter":
        return frozenset(e for e in R.elements if holds(s[2], R, dict(env, **{s[1]: e})))
    if k == "list":
        return frozenset(ev(u, R, env) for u in s[1])
    a, b = ev_set(s[1], R, env), ev_set(s[2], R, env)
    if k == "cap":
        return a & b
    if k == "cup":
        return a | b
    return frozenset(R.add(u, v) for u in a for v in b)


def holds(f, R, env):
    tick()
    k = f[0]
    if k in ("eq", "neq"):
        return (ev(f[1], R, env) == ev(f[2], R, env)) == (k == "eq")
    if k == "divides":
        a, b = ev(f[1], R, env), ev(f[2], R, env)
        return any(R.mul(a, c) == b for c in R.elements)
    if k in ("in", "notin"):
        return (ev(f[1], R, env) in ev_set(f[2], R, env)) == (k == "in")
    if k in ("seteq", "setneq", "subset", "proper"):
        a, b = ev_set(f[1], R, env), ev_set(f[2], R, env)
        return {"seteq": a == b, "setneq": a != b, "subset": a <= b, "proper": a < b}[k]
    if k == "ideal":
        return is_ideal(R, ev_set(f[1], R, env))
    if k == "icmp":
        v, c = env[f[2]], f[3]
        if f[1] == "dividedby":
            return v % c == 0
        return {"le": v <= c, "lt": v < c, "ge": v >= c, "eq": v == c}[f[1]]
    if k == "ncmp":
        v, c = len(ev_set(f[2], R, env)), f[3]
        return {"eq": v == c, "le": v <= c, "lt": v < c, "divides": v != 0 and c % v == 0}[f[1]]
    if k == "not":
        return not holds(f[1], R, env)
    if k == "and":
        return holds(f[1], R, env) and holds(f[2], R, env)
    if k == "or":
        return holds(f[1], R, env) or holds(f[2], R, env)
    if k == "implies":
        return not holds(f[1], R, env) or holds(f[2], R, env)
    if k == "iff":
        return holds(f[1], R, env) == holds(f[2], R, env)
    if k in ("forall", "exists"):
        test = (holds(f[2], R, dict(env, **{f[1]: e})) for e in R.elements)
    elif k in ("forall_ideal", "exists_ideal"):
        test = (holds(f[2], R, dict(env, **{f[1]: s})) for s in ideals_of(R))
    elif k in ("forall_int", "exists_int"):
        first = 1 if f[2] == "N" else 0
        test = (holds(f[3], R, dict(env, **{f[1]: v})) for v in range(first, env["@window"]))
    else:
        raise ValueError(k)
    return all(test) if k.startswith("forall") else any(test)


# I POLINOMI DI Z_p[x]: un secondo generatore, con le guardie, e il suo oracolo.

def monic_divisors(P, p):
    """I divisori monici di P non nullo: si provano tutti i monici di grado al più deg P."""
    out = []
    for d in range(len(P)):
        for c in itertools.product(range(p), repeat=d):
            tick()
            g = tuple(c) + (1,)
            if not pdivmod(P, g, p)[1]:
                out.append(g)
    return out


def divisors(P, p):
    return [trim([u * c for c in d], p) for d in monic_divisors(P, p) for u in range(1, p)]


def pgcd(f, g, p):
    while g:
        f, g = g, pdivmod(f, g, p)[1]
    return pmonic(f, p)


def pdivides(a, b, p):
    """a divide b in Z_p[x], con a non nullo."""
    return not pdivmod(b, a, p)[1]


class PolyGen:
    """Enunciati su Z_p[x]: polinomi scritti, lettere guardate g, h, ideali J."""

    def __init__(self, p):
        self.p = p
        self.tex = "\\mathbb{Z}_{%d}[x]" % p

    def poly(self):
        """Un polinomio scritto, non nullo modulo p (i coefficienti possono non essere ridotti)."""
        while True:
            c = [rnd.randint(-2, self.p + 1) for _ in range(rnd.randint(1, 4))]
            while c and c[-1] == 0:
                c.pop()
            if trim(c, self.p):
                return tuple(c)

    def scaled(self, c):
        """c moltiplicato per una costante non nulla: lo stesso ideale scritto in un altro modo."""
        return trim([rnd.randint(1, self.p - 1) * v for v in c], self.p)

    def body(self, letters, ideals, depth):
        r = rnd.random()
        if depth > 0 and r < 0.2:
            return self.quantified(letters, ideals, depth - 1)
        if depth > 0 and r < 0.4:
            op = rnd.choice(list(CONNECTIVE))
            return (op, self.body(letters, ideals, depth - 1), self.body(letters, ideals, depth - 1))
        if letters and (not ideals or rnd.random() < 0.5):
            g = rnd.choice(letters)
            op = rnd.choice(["deg", "deg", "divides", "dividedby", "eq", "neq"])
            if op == "deg":
                return ("pdeg", g, rnd.choice(["eq", "le", "lt", "ge"]), rnd.randint(0, 3))
            return ("p" + op, g, self.poly())
        return (rnd.choice(["Jeq", "Jin", "Jsub", "Jall"]), rnd.choice(ideals), self.poly())

    def quantified(self, letters=(), ideals=(), depth=2):
        """Un quantificatore con la sua guardia, sulle lettere libere date."""
        kind, quant = rnd.choice(["div", "fac", "over"]), rnd.choice(["forall", "exists"])
        if kind == "div":
            g = next(v for v in "ghklmquvw" if v not in letters)
            guard = rnd.choice(letters) if letters and rnd.random() < 0.3 else self.poly()
            return (quant + "_div", g, guard, self.body(list(letters) + [g], list(ideals), depth))
        if kind == "fac":
            g, h = [v for v in "ghklmquvw" if v not in letters][:2]
            return (quant + "_fac", g, h, self.poly(), self.body(list(letters) + [g, h], list(ideals), depth))
        J = next(v for v in "JKLM" if v not in ideals)
        guard = rnd.choice(ideals) if ideals and rnd.random() < 0.4 else self.poly()
        return (quant + "_over", J, guard, self.body(list(letters), list(ideals) + [J], depth))

    def statement(self):
        """Un enunciato chiuso: un quantificatore guardato, o un conto sugli
        ideali e sui prodotti, vero circa la metà delle volte."""
        if rnd.random() < 0.7:
            return self.quantified()
        p, a, b = self.p, self.poly(), self.poly()
        ra, rb = trim(a, p), trim(b, p)
        op = rnd.choice(["pidealsum", "pidealcap", "pprod", "pdivides_closed"])
        right = self.poly()
        if rnd.random() < 0.5:
            right = {"pidealsum": lambda: self.scaled(pgcd(ra, rb, p)),
                     "pidealcap": lambda: self.scaled(pdivmod(pmul(ra, rb, p), pgcd(ra, rb, p), p)[0]),
                     "pprod": lambda: pmul(ra, rb, p),
                     "pdivides_closed": lambda: pmul(ra, self.poly(), p)}[op]()
            if not right:
                raise TooLong()
        return (op, a, b, right)


def tex_poly(f, rt):
    k = f[0]
    if k == "pdeg":
        return "\\deg %s %s %d" % (f[1], RELATION[f[2]], f[3])
    if k == "pdivides":
        return "%s \\mid %s" % (f[1], ptex(f[2]))
    if k == "pdividedby":
        return "%s \\mid %s" % (ptex_factor(f[2]), f[1])
    if k in ("peq", "pneq"):
        return "%s %s %s" % (f[1], "=" if k == "peq" else "\\neq", ptex(f[2]))
    if k == "Jeq":
        return "%s = %s%s" % (f[1], ptex_factor(f[2]), rt)
    if k == "Jin":
        return "%s \\in %s" % (ptex(f[2]), f[1])
    if k == "Jsub":
        return "%s \\subseteq %s%s" % (f[1], ptex_factor(f[2]), rt)
    if k == "Jall":
        return "%s = %s" % (f[1], rt)
    if k in CONNECTIVE:
        return "(%s) %s (%s)" % (tex_poly(f[1], rt), CONNECTIVE[k], tex_poly(f[2], rt))
    if k == "pidealsum":
        return "%s%s + %s%s = %s%s" % (ptex_factor(f[1]), rt, ptex_factor(f[2]), rt, ptex_factor(f[3]), rt)
    if k == "pidealcap":
        return "%s%s \\cap %s%s = %s%s" % (ptex_factor(f[1]), rt, ptex_factor(f[2]), rt, ptex_factor(f[3]), rt)
    if k == "pprod":
        return "f = %s \\in %s \\implies f \\cdot %s = %s" % (ptex(f[1]), rt, ptex_factor(f[2]), ptex(f[3]))
    if k == "pdivides_closed":
        return "f = %s \\in %s \\land q = %s \\in %s \\implies f \\mid q" % (ptex(f[1]), rt, ptex(f[3]), rt)
    quant = k.split("_")[0]
    join = "\\implies" if quant == "forall" else "\\land"
    if k.endswith("_div"):
        guard = "%s \\mid %s" % (f[1], f[2] if isinstance(f[2], str) else ptex(f[2]))
        return "\\%s %s \\in %s\\ (%s %s (%s))" % (quant, f[1], rt, guard, join, tex_poly(f[3], rt))
    if k.endswith("_fac"):
        return "\\%s %s, %s \\in %s\\ (%s = %s %s %s (%s))" % (quant, f[1], f[2], rt, ptex(f[3]), f[1], f[2], join, tex_poly(f[4], rt))
    if k.endswith("_over"):
        X = f[2] if isinstance(f[2], str) else ptex_factor(f[2]) + rt
        return "\\%s %s \\trianglelefteq %s\\ (%s \\subseteq %s %s (%s))" % (quant, f[1], rt, X, f[1], join, tex_poly(f[3], rt))
    raise ValueError(k)


def poly_holds(f, p, env):
    tick()
    k = f[0]
    red = lambda c: trim(c, p)
    if k == "pdeg":
        d = len(env[f[1]]) - 1
        return {"eq": d == f[3], "le": d <= f[3], "lt": d < f[3], "ge": d >= f[3]}[f[2]]
    if k == "pdivides":
        return pdivides(env[f[1]], red(f[2]), p)
    if k == "pdividedby":
        return pdivides(red(f[2]), env[f[1]], p)
    if k in ("peq", "pneq"):
        return (env[f[1]] == red(f[2])) == (k == "peq")
    if k == "Jeq":
        return env[f[1]] == pmonic(red(f[2]), p)
    if k == "Jin":
        return pdivides(env[f[1]], red(f[2]), p)
    if k == "Jsub":
        return pdivides(red(f[2]), env[f[1]], p)
    if k == "Jall":
        return env[f[1]] == (1,)
    if k == "and":
        return poly_holds(f[1], p, env) and poly_holds(f[2], p, env)
    if k == "or":
        return poly_holds(f[1], p, env) or poly_holds(f[2], p, env)
    if k == "implies":
        return not poly_holds(f[1], p, env) or poly_holds(f[2], p, env)
    if k == "iff":
        return poly_holds(f[1], p, env) == poly_holds(f[2], p, env)
    if k == "pidealsum":
        return pgcd(red(f[1]), red(f[2]), p) == pmonic(red(f[3]), p)
    if k == "pidealcap":
        a, b = red(f[1]), red(f[2])
        return pmonic(pdivmod(pmul(a, b, p), pgcd(a, b, p), p)[0], p) == pmonic(red(f[3]), p)
    if k == "pprod":
        return pmul(red(f[1]), red(f[2]), p) == red(f[3])
    if k == "pdivides_closed":
        return pdivides(red(f[1]), red(f[3]), p)
    if k.endswith("_div"):
        P = env[f[2]] if isinstance(f[2], str) else red(f[2])
        test = (poly_holds(f[3], p, dict(env, **{f[1]: g})) for g in divisors(P, p))
    elif k.endswith("_fac"):
        P = red(f[3])
        test = (poly_holds(f[4], p, dict(env, **{f[1]: g, f[2]: pdivmod(P, g, p)[0]})) for g in divisors(P, p))
    elif k.endswith("_over"):
        X = env[f[2]] if isinstance(f[2], str) else pmonic(red(f[2]), p)
        test = (poly_holds(f[3], p, dict(env, **{f[1]: d})) for d in monic_divisors(X, p))
    else:
        raise ValueError(k)
    return all(test) if k.startswith("forall") else any(test)


# IL CONFRONTO CON IL PROGRAMMA.

def one_case():
    """Un enunciato a caso con la sua verità, o None se l'oracolo non lo finisce."""
    global steps
    steps = 0
    try:
        if rnd.random() < 0.3:
            G = PolyGen(rnd.choice([2, 3, 5, 7]))
            f = G.statement()
            return tex_poly(f, G.tex), poly_holds(f, G.p, {})
        R = rnd.choice(POOL)
        g = Gen(R)
        f = g.formula({}, rnd.randint(1, 3))
        env = {"@window": window(R, g.constants) if "_int" in repr(f) else 0}
        truth = holds(f, R, env)
        # Una formula che non nomina l'anello (\exists k \in \mathbb{N}_{0}\ (k < 3))
        # è dei numeri, con un altro certificato: si scarta.
        if "\\mathbb{Z}_" not in tex_formula(f, R.tex):
            return None
        # Un prodotto ha sempre un nome in testa, un quoziente a volte: aA
        # con A = Z_2 \times Z_3 scritto per esteso si leggerebbe (a Z_2) \times Z_3.
        if R.kind == "prod" or R.kind == "quot" and rnd.random() < 0.5:
            return "A = %s \\implies %s" % (R.tex, tex_formula(f, "A")), truth
        return tex_formula(f, R.tex), truth
    except TooLong:
        return None


def main():
    cases = []
    while len(cases) < COUNT:
        case = one_case()
        if case:
            cases.append(case)
    path = os.path.join(WORK, "fuzz_finite_rings_%d.tex" % SEED)
    with open(path, "w", encoding="utf-8") as out:
        out.write("\\begin{enumerate}\n")
        for text, truth in cases:
            out.write("\\item $\\displaystyle %s$\n" % text)
        out.write("\\end{enumerate}\n")
    certificates = os.path.join(WORK, "fuzz_finite_rings_%d.cert" % SEED)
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
    """Dà al verificatore ogni certificato con le due verità e confronta con
    l'oracolo. Un certificato degli anelli ha le righe ring prima della riga
    statement: si copia tutto il blocco e si cambia solo la riga claim."""
    with open(certificates, encoding="utf-8") as source:
        blocks = re.findall(r"^certificate rings\n(.*?)^claim \w+\nend$", source.read(), re.M | re.S)
    if len(blocks) != len(decided):
        print("SUSPECT: %d certificates for %d decided statements" % (len(blocks), len(decided)))
        return
    path = os.path.join(WORK, "fuzz_finite_rings_%d_both.cert" % SEED)
    with open(path, "w", encoding="utf-8") as out:
        for block in blocks:
            for claim in ("true", "false"):
                out.write("certificate rings\n%sclaim %s\nend\n\n" % (block, claim))
    run = subprocess.run([CHECKER, path], capture_output=True, text=True, timeout=3600)
    answers = [l.split(". ", 1)[1] for l in run.stdout.splitlines() if re.match(r"\s*\d+\. ", l)]
    if len(answers) != 2 * len(blocks):
        print("BUG: the checker answered %d of %d certificates" % (len(answers), 2 * len(blocks)))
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
    print("seed %d: %d certificates given to the checker with both claims, %d accepted" % (SEED, len(blocks), accepted))


main()
