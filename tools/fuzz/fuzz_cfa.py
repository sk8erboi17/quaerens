"""Fuzzing differenziale della 0-CFA di Quaerens CS (capitoli C40-C42:
sezioni 3.1-3.5 di Principles of Program Analysis).

Uso:
    python3 -I fuzz_cfa.py <mathresearcher> <seme> <quanti> <cartella di lavoro> [variante]

La variante è il pedice di CFA: niente (la 0-CFA), d (Tabella 3.8), D
(Tabella 3.9) o "D'" (Tabella 3.9 a stadi), con i segni dell'Esempio 3.26;
oppure u0, u1, u2 (uniform k-CFA, Tabella 3.10) o CPA (Cartesian Product
Algorithm, sezione 3.6.2), le analisi con i contesti del capitolo C43.

Le espressioni sono generate a caso nel linguaggio FUN del capitolo 3:
costanti, variabili (con lo stesso nome legato più volte, a volte),
funzioni fn e fun (ricorsive), applicazioni, if, let e operatori, con
etichette tutte diverse o, a volte, ripetute. Sono chiuse: ogni variabile
letta è legata sopra di lei.

Due oracoli, scritti qui senza guardare il motore.

1. I vincoli della Tabella 3.6, generati da capo, e la loro soluzione
   minima con l'iterazione di Kleene a giro tondo: ogni insieme della
   risposta deve essere uguale.

   Con i dati (le varianti d, D, D') l'oracolo non scrive vincoli: applica
   le clausole della specifica, nodo per nodo, finché nulla cambia, e un
   ramo di un if si guarda solo se il segno della condizione lo permette
   (tranne D'). Le funzioni d_op le calcola provando gli operatori su
   rappresentanti di ogni segno (-3, -2, -1; 0; 1, 2, 3), non con gli
   intervalli del motore.

2. La semantica (Tabelle 3.2 e 3.3), a passi grandi con chiamata per
   valore e chiusure: ogni chiusura che l'esecuzione calcola per
   un'etichetta, o lega a una variabile, deve stare nella risposta (e
   nella soluzione dell'oracolo); con i dati anche il segno di ogni intero
   e il valore di verità di ogni booleano.

3. Con i contesti (u0, u1, u2, CPA) le espressioni hanno etichette tutte
   diverse e anche funzioni di due argomenti; per CPA le funzioni sono
   chiuse e non ricorsive. L'oracolo applica le clausole della Tabella 3.10
   (o del CPA, con il dato in piu' per gli interi) visitando, a ogni giro,
   le configurazioni (espressione, ambiente dei contesti, contesto)
   raggiungibili, finche' nulla cambia; l'esecuzione tiene il contesto di
   ogni valutazione e di ogni legame, e ogni valore astratto visto deve
   stare nell'insieme del suo contesto.

BUG: una risposta diversa dall'oracolo, o che non contiene ciò che
l'esecuzione vede. SUSPECT: un'espressione non risolta.

I file prodotti stanno nella cartella di lavoro data, mai nel repository.
"""

import os
import random
import subprocess
import sys

NAMES = ["f", "g", "h", "x", "y", "z"]
OPS = ["+", "-", "\\cdot", "<", "\\le", "=", "\\ne"]
DATA_OPS = OPS + [">", "\\ge", "\\land", "\\lor"]
TT, FF = "\\mathsf{tt}", "\\mathsf{ff}"
SAMPLES = {"-": [-3, -2, -1], "0": [0], "+": [1, 2, 3], TT: [True], FF: [False]}


def concrete(op, x, y):
    """Il valore di x op y, o None se gli operandi non sono del tipo giusto."""
    logic = op in ("\\land", "\\lor")
    if isinstance(x, bool) != logic or isinstance(y, bool) != logic:
        return None
    if logic:
        return (x and y) if op == "\\land" else (x or y)
    return {"+": lambda: x + y, "-": lambda: x - y, "\\cdot": lambda: x * y, "<": lambda: x < y, "\\le": lambda: x <= y,
            ">": lambda: x > y, "\\ge": lambda: x >= y, "=": lambda: x == y, "\\ne": lambda: x != y}[op]()


def datum(v):
    """La proprieta' di un valore concreto: tt, ff o il segno."""
    if isinstance(v, bool):
        return TT if v else FF
    return "-" if v < 0 else "0" if v == 0 else "+"


def d_op(op, d1, d2):
    out = set()
    for x in SAMPLES[d1]:
        for y in SAMPLES[d2]:
            v = concrete(op, x, y)
            if v is not None:
                out.add(datum(v))
    return out


class Gen:
    def __init__(self, rng, repeat, ops=OPS):
        self.rng, self.label, self.repeat, self.ops = rng, 0, repeat, ops

    def next(self):
        if self.repeat and self.label and self.rng.random() < 0.1:
            return self.rng.randint(1, self.label)
        self.label += 1
        return self.label

    def expr(self, scope, depth):
        r = self.rng
        kinds = ["const"] + (["var"] * 3 if scope else [])
        if depth < 4:
            kinds += ["fn", "fn", "fun", "app", "app", "app", "if", "let", "let", "op"]
        if self.ops is not OPS and depth < 4:
            # con i dati: piu' operatori, e condizioni che sono confronti
            kinds += ["op", "op", "op", "if"]
        k = r.choice(kinds)
        if k == "if" and self.ops is not OPS and r.random() < 0.7:
            cond = ("op", self.next(), r.choice(DATA_OPS[3:9]), self.expr(scope, depth + 2), self.expr(scope, depth + 2))
            return ("if", self.next(), cond, self.expr(scope, depth + 1), self.expr(scope, depth + 1))
        if k == "const":
            c = r.choice(["int", "int", "true", "false"])
            return ("num", self.next(), r.randint(0, 3)) if c == "int" else (c, self.next())
        if k == "var":
            return ("var", self.next(), r.choice(scope))
        if k == "fn":
            x = r.choice(NAMES)
            return ("fn", self.next(), x, self.expr(scope + [x], depth + 1))
        if k == "fun":
            f, x = r.sample(NAMES, 2)
            return ("fun", self.next(), f, x, self.expr(scope + [f, x], depth + 1))
        if k == "app":
            return ("app", self.next(), self.expr(scope, depth + 1), self.expr(scope, depth + 1))
        if k == "if":
            return ("if", self.next(), self.expr(scope, depth + 1), self.expr(scope, depth + 1), self.expr(scope, depth + 1))
        if k == "let":
            x = r.choice(NAMES)
            return ("let", self.next(), x, self.expr(scope, depth + 1), self.expr(scope + [x], depth + 1))
        return ("op", self.next(), r.choice(self.ops), self.expr(scope, depth + 1), self.expr(scope, depth + 1))


def tex(e):
    k, l = e[0], e[1]
    if k == "num":
        return "%d^{%d}" % (e[2], l)
    if k in ("true", "false"):
        return "\\mathbf{%s}^{%d}" % (k, l)
    if k == "var":
        return "%s^{%d}" % (e[2], l)
    return "(%s)^{%d}" % (term(e), l)


def term(e):
    k = e[0]
    if k == "fnm":
        return "\\mathbf{fn}\\ (%s) \\Rightarrow %s" % (", ".join(e[2]), tex(e[3]))
    if k == "appm":
        return "%s\\ (%s)" % (tex(e[2]), ", ".join(tex(a) for a in e[3]))
    if k == "fn":
        return "\\mathbf{fn}\\ %s \\Rightarrow %s" % (e[2], tex(e[3]))
    if k == "fun":
        return "\\mathbf{fun}\\ %s\\ %s \\Rightarrow %s" % (e[2], e[3], tex(e[4]))
    if k == "app":
        return "%s\\ %s" % (tex(e[2]), tex(e[3]))
    if k == "if":
        return "\\mathbf{if}\\ %s\\ \\mathbf{then}\\ %s\\ \\mathbf{else}\\ %s" % (tex(e[2]), tex(e[3]), tex(e[4]))
    if k == "let":
        return "\\mathbf{let}\\ %s = %s\\ \\mathbf{in}\\ %s" % (e[2], tex(e[3]), tex(e[4]))
    return "%s %s %s" % (tex(e[3]), e[2], tex(e[4]))


class GenCtx(Gen):
    """Espressioni per le analisi con i contesti: etichette diverse, funzioni
    di due argomenti; con cpa le funzioni sono chiuse e non ricorsive."""

    def __init__(self, rng, cpa):
        Gen.__init__(self, rng, False)
        self.cpa = cpa

    def expr(self, scope, depth):
        r = self.rng
        kinds = ["const"] + (["var"] * 3 if scope else [])
        if depth < 4:
            kinds += ["fn", "fn", "fnm", "app", "app", "app", "appm", "if", "let", "let", "op"] + ([] if self.cpa else ["fun"])
        k = r.choice(kinds)
        if k == "const":
            c = r.choice(["int", "int", "true", "false"])
            return ("num", self.next(), r.randint(0, 3)) if c == "int" else (c, self.next())
        if k == "var":
            return ("var", self.next(), r.choice(scope))
        if k == "fn":
            x = r.choice(NAMES)
            return ("fn", self.next(), x, self.expr(([] if self.cpa else scope) + [x], depth + 1))
        if k == "fnm":
            xs = tuple(r.sample(NAMES, 2))
            return ("fnm", self.next(), xs, self.expr(([] if self.cpa else scope) + list(xs), depth + 1))
        if k == "fun":
            f, x = r.sample(NAMES, 2)
            return ("fun", self.next(), f, x, self.expr(scope + [f, x], depth + 1))
        if k == "app":
            return ("app", self.next(), self.expr(scope, depth + 1), self.expr(scope, depth + 1))
        if k == "appm":
            return ("appm", self.next(), self.expr(scope, depth + 1), (self.expr(scope, depth + 1), self.expr(scope, depth + 1)))
        if k == "if":
            return ("if", self.next(), self.expr(scope, depth + 1), self.expr(scope, depth + 1), self.expr(scope, depth + 1))
        if k == "let":
            x = r.choice(NAMES)
            return ("let", self.next(), x, self.expr(scope, depth + 1), self.expr(scope + [x], depth + 1))
        return ("op", self.next(), r.choice(OPS), self.expr(scope, depth + 1), self.expr(scope, depth + 1))


def subterms(e, out):
    out.append(e)
    for c in e[2:]:
        if isinstance(c, tuple) and c and isinstance(c[0], tuple):
            for a in c:
                subterms(a, out)
        elif isinstance(c, tuple) and c and isinstance(c[1], int):
            subterms(c, out)
    return out


def params(f):
    """I parametri di una funzione, e il suo corpo."""
    if f[0] == "fnm":
        return list(f[2]), f[3]
    return [param(f)], body(f)


def args_of(e):
    return list(e[3]) if e[0] == "appm" else [e[3]]


def free_vars(e, bound=frozenset()):
    k = e[0]
    if k == "var":
        return set() if e[2] in bound else {e[2]}
    if k in ("fn", "fnm", "fun"):
        xs, b = params(e)
        return free_vars(b, bound | set(xs) | ({e[2]} if k == "fun" else set()))
    if k == "let":
        return free_vars(e[3], bound) | free_vars(e[4], bound | {e[2]})
    out = set()
    for c in e[2:]:
        if isinstance(c, tuple) and c and isinstance(c[0], tuple):
            for a in c:
                out |= free_vars(a, bound)
        elif isinstance(c, tuple) and c and isinstance(c[1], int):
            out |= free_vars(c, bound)
    return out


def ctx_text(d, cpa):
    if not d:
        return "\\Lambda"
    if cpa:
        return "(%s)" % ", ".join(d)
    return str(d[0]) if len(d) == 1 else "[%s]" % ", ".join(str(l) for l in d)


def abstract(f, ce, cpa):
    """Il testo del valore astratto della funzione f con l'ambiente dei contesti ce."""
    if cpa:
        return term(f)
    fv = free_vars(f)
    env = ", ".join("%s \\to %s" % (x, ctx_text(ce[x], False)) for x in sorted(fv))
    return "(%s, [%s])" % (term(f), env)


DATA = "\\mathsf{data}"


def solve_contexts(e, k, cpa):
    """Le clausole della Tabella 3.10 (o del CPA) sulle configurazioni
    raggiungibili, a giri, finche' nulla cambia. Le chiavi sono i nomi
    degli insiemi; i valori, i testi dei valori astratti."""
    funs = {term(n): n for n in subterms(e, []) if n[0] in ("fn", "fnm", "fun")}
    T = {}
    changed = [True]

    def get(name):
        return T.setdefault(name, set())

    def add(name, items):
        s = get(name)
        if not set(items) <= s:
            s |= set(items)
            changed[0] = True

    def C(l, d):
        return "\\widehat{C}(%d, %s)" % (l, ctx_text(d, cpa))

    def R(x, d):
        return "\\widehat{\\rho}(%s, %s)" % (x, ctx_text(d, cpa))

    def text_term(v):
        # il termine di un valore astratto: per uCFA il primo componente della coppia
        if cpa:
            return v
        return v[1:v.rindex(", [")]

    while changed[0]:
        changed[0] = False
        seen = set()

        def analyze(n, ce, d):
            key = (n[1], tuple(sorted(ce.items())), d)
            if key in seen:
                return
            seen.add(key)
            kind, l = n[0], n[1]
            here = C(l, d)
            get(here)
            if kind in ("num", "true", "false"):
                if cpa:
                    add(here, {DATA})
            elif kind == "var":
                add(here, set(get(R(n[2], d if cpa else ce[n[2]]))))
            elif kind in ("fn", "fnm", "fun"):
                add(here, {abstract(n, ce, cpa)})
            elif kind in ("app", "appm"):
                f, args = n[2], args_of(n)
                analyze(f, ce, d)
                for a in args:
                    analyze(a, ce, d)
                for v in sorted(get(C(f[1], d))):
                    if v == DATA:
                        continue
                    g = funs[text_term(v)]
                    xs, b = params(g)
                    if len(xs) != len(args):
                        continue
                    if cpa:
                        pools = [sorted(get(C(a[1], d))) for a in args]
                        tuples = [()]
                        for pool in pools:
                            tuples = [t + (x,) for t in tuples for x in pool]
                        for t in tuples:
                            for x, val in zip(xs, t):
                                add(R(x, t), {val})
                            analyze(b, {}, t)
                            add(here, set(get(C(b[1], t))))
                    else:
                        d0 = (d + (l,))[len(d) + 1 - k:] if k else ()
                        fv = free_vars(g)
                        ce0 = {}
                        inner = v[v.rindex(", [") + 3:-2]
                        for part in inner.split(", ") if inner else []:
                            x, _, c = part.partition(" \\to ")
                            ce0[x] = () if c == "\\Lambda" else tuple(int(t) for t in c.strip("[]").split(", "))
                        assert set(ce0) == fv
                        if g[0] == "fun":
                            ce0[g[2]] = d0
                            add(R(g[2], d0), {v})
                        for x, a in zip(xs, args):
                            ce0[x] = d0
                            add(R(x, d0), set(get(C(a[1], d))))
                        analyze(b, ce0, d0)
                        add(here, set(get(C(b[1], d0))))
            elif kind == "if":
                for c in n[2:5]:
                    analyze(c, ce, d)
                add(here, get(C(n[3][1], d)) | get(C(n[4][1], d)))
            elif kind == "let":
                analyze(n[3], ce, d)
                inner = dict(ce)
                if not cpa:
                    inner[n[2]] = d
                analyze(n[4], inner, d)
                add(R(n[2], d), set(get(C(n[3][1], d))))
                add(here, set(get(C(n[4][1], d))))
            else:
                analyze(n[3], ce, d)
                analyze(n[4], ce, d)
                if cpa and DATA in get(C(n[3][1], d)) and DATA in get(C(n[4][1], d)):
                    add(here, {DATA})

        analyze(e, {}, ())
    return {name: s for name, s in T.items() if s}


def evaluate_contexts(e, k, cpa, see, budget):
    """La semantica con i contesti accanto: ogni legame ricorda il suo
    contesto; see(nome dell'insieme, testo del valore astratto)."""
    def C(l, d):
        return "\\widehat{C}(%d, %s)" % (l, ctx_text(d, cpa))

    def R(x, d):
        return "\\widehat{\\rho}(%s, %s)" % (x, ctx_text(d, cpa))

    def absval(v):
        if v[0] != "close":
            return DATA if cpa else None
        if cpa:
            return term(v[1])
        ce = {x: v[2][x][1] for x in free_vars(v[1])}
        return abstract(v[1], ce, False)

    def observe(name, v):
        a = absval(v)
        if a is not None:
            see(name, a)

    def run(n, env, d):
        budget[0] -= 1
        if budget[0] < 0 or budget[1] > 300:
            raise Stuck()
        budget[1] += 1
        try:
            kind, l = n[0], n[1]
            if kind == "num":
                v = ("int", n[2])
            elif kind in ("true", "false"):
                v = ("bool", kind == "true")
            elif kind == "var":
                if n[2] not in env:
                    raise Stuck()
                v = env[n[2]][0]
            elif kind in ("fn", "fnm", "fun"):
                v = ("close", n, env)
            elif kind in ("app", "appm"):
                f = run(n[2], env, d)
                args = [run(a, env, d) for a in args_of(n)]
                if f[0] != "close":
                    raise Stuck()
                xs, b = params(f[1])
                if len(xs) != len(args):
                    raise Stuck()
                d0 = tuple(absval(a) for a in args) if cpa else ((d + (l,))[len(d) + 1 - k:] if k else ())
                inner = dict(f[2])
                if f[1][0] == "fun":
                    inner[f[1][2]] = (f, d0)
                    observe(R(f[1][2], d0), f)
                for x, a in zip(xs, args):
                    inner[x] = (a, d0)
                    observe(R(x, d0), a)
                v = run(b, inner, d0)
            elif kind == "if":
                c = run(n[2], env, d)
                if c[0] != "bool":
                    raise Stuck()
                v = run(n[3] if c[1] else n[4], env, d)
            elif kind == "let":
                a = run(n[3], env, d)
                inner = dict(env)
                inner[n[2]] = (a, d)
                observe(R(n[2], d), a)
                v = run(n[4], inner, d)
            else:
                a = run(n[3], env, d)
                b = run(n[4], env, d)
                if a[0] == "close" or b[0] == "close":
                    raise Stuck()
                r = concrete(n[2], a[1], b[1])
                if r is None:
                    raise Stuck()
                v = ("bool", r) if isinstance(r, bool) else ("int", r)
            observe(C(l, d), v)
            return v
        finally:
            budget[1] -= 1

    run(e, {}, ())


def body(f):
    return f[3] if f[0] == "fn" else f[4]


def param(f):
    return f[2] if f[0] == "fn" else f[3]


def solve(e):
    """La soluzione minima dei vincoli della Tabella 3.6, a giro tondo."""
    nodes = subterms(e, [])
    funs = [n for n in nodes if n[0] in ("fn", "fun")]
    C, R = {}, {}
    for n in nodes:
        C.setdefault(n[1], set())
        if n[0] in ("fn", "let", "var"):
            R.setdefault(n[2], set())
        if n[0] == "fun":
            R.setdefault(n[2], set()), R.setdefault(n[3], set())
    changed = True

    def add(table, key, items):
        nonlocal changed
        if not items <= table[key]:
            table[key] |= items
            changed = True

    while changed:
        changed = False
        for n in nodes:
            k, l = n[0], n[1]
            if k == "var":
                add(C, l, set(R[n[2]]))
            elif k in ("fn", "fun"):
                add(C, l, {term(n)})
                if k == "fun":
                    add(R, n[2], {term(n)})
            elif k == "app":
                l1, l2 = n[2][1], n[3][1]
                for f in funs:
                    if term(f) in C[l1]:
                        add(R, param(f), set(C[l2]))
                        add(C, l, set(C[body(f)[1]]))
            elif k == "if":
                add(C, l, C[n[3][1]] | C[n[4][1]])
            elif k == "let":
                add(R, n[2], set(C[n[3][1]]))
                add(C, l, set(C[n[4][1]]))
    return C, R


def solve_data(e, variant):
    """La specifica delle Tabelle 3.8 e 3.9 applicata clausola per clausola,
    finche' nulla cambia: C e R hanno le funzioni, D e S i dati (con d,
    gli stessi dizionari)."""
    nodes = subterms(e, [])
    funs = [n for n in nodes if n[0] in ("fn", "fun")]
    C, R = {}, {}
    for n in nodes:
        C.setdefault(n[1], set())
        if n[0] in ("fn", "let", "var"):
            R.setdefault(n[2], set())
        if n[0] == "fun":
            R.setdefault(n[2], set()), R.setdefault(n[3], set())
    split = variant != "d"
    D = {l: set() for l in C} if split else C
    S = {x: set() for x in R} if split else R
    changed = [True]

    def add(table, key, items):
        if not items <= table[key]:
            table[key] |= items
            changed[0] = True

    def data_of(table, key):
        return {d for d in table[key] if d in SAMPLES}

    def funs_of(table, key):
        return {t for t in table[key] if t not in SAMPLES}

    def visit(n):
        k, l = n[0], n[1]
        if k == "num":
            add(D, l, {datum(n[2])})
        elif k in ("true", "false"):
            add(D, l, {TT if k == "true" else FF})
        elif k == "var":
            add(C, l, set(R[n[2]]) if not split else funs_of(R, n[2]))
            if split:
                add(D, l, set(S[n[2]]))
        elif k in ("fn", "fun"):
            add(C, l, {term(n)})
            if k == "fun":
                add(R, n[2], {term(n)})
            visit(body(n))
        elif k == "app":
            visit(n[2])
            visit(n[3])
            l1, l2 = n[2][1], n[3][1]
            for f in funs:
                if term(f) in C[l1]:
                    add(R, param(f), set(C[l2]))
                    add(C, l, set(C[body(f)[1]]))
                    if split:
                        add(S, param(f), set(D[l2]))
                        add(D, l, set(D[body(f)[1]]))
        elif k == "if":
            visit(n[2])
            cond = data_of(D, n[2][1])
            for branch, truth in ((n[3], TT), (n[4], FF)):
                if variant == "D'" or truth in cond:
                    visit(branch)
                    add(C, l, set(C[branch[1]]))
                    if split:
                        add(D, l, set(D[branch[1]]))
        elif k == "let":
            visit(n[3])
            visit(n[4])
            add(R, n[2], set(C[n[3][1]]))
            add(C, l, set(C[n[4][1]]))
            if split:
                add(S, n[2], set(D[n[3][1]]))
                add(D, l, set(D[n[4][1]]))
        else:
            visit(n[3])
            visit(n[4])
            for d1 in data_of(D, n[3][1]):
                for d2 in data_of(D, n[4][1]):
                    add(D, l, d_op(n[2], d1, d2))

    while changed[0]:
        changed[0] = False
        visit(e)
    return C, R, D, S


class Stuck(Exception):
    pass


def evaluate(e, env, see, budget):
    budget[0] -= 1
    if budget[0] < 0 or budget[1] > 300:
        raise Stuck()
    budget[1] += 1
    try:
        k, l = e[0], e[1]
        if k == "num":
            v = ("int", e[2])
        elif k in ("true", "false"):
            v = ("bool", k == "true")
        elif k == "var":
            if e[2] not in env:
                raise Stuck()
            v = env[e[2]]
        elif k in ("fn", "fun"):
            v = ("close", e, env)
        elif k == "app":
            f = evaluate(e[2], env, see, budget)
            a = evaluate(e[3], env, see, budget)
            if f[0] != "close":
                raise Stuck()
            inner = dict(f[2])
            if f[1][0] == "fun":
                inner[f[1][2]] = f
                see("r", f[1][2], f)
            inner[param(f[1])] = a
            see("r", param(f[1]), a)
            v = evaluate(body(f[1]), inner, see, budget)
        elif k == "if":
            c = evaluate(e[2], env, see, budget)
            if c[0] != "bool":
                raise Stuck()
            v = evaluate(e[3] if c[1] else e[4], env, see, budget)
        elif k == "let":
            a = evaluate(e[3], env, see, budget)
            inner = dict(env)
            inner[e[2]] = a
            see("r", e[2], a)
            v = evaluate(e[4], inner, see, budget)
        else:
            a = evaluate(e[3], env, see, budget)
            b = evaluate(e[4], env, see, budget)
            if a[0] == "close" or b[0] == "close":
                raise Stuck()
            r = concrete(e[2], a[1], b[1])
            if r is None:
                raise Stuck()
            v = ("bool", r) if isinstance(r, bool) else ("int", r)
        see("C", l, v)
        return v
    finally:
        budget[1] -= 1


def split_top(text, sep):
    out, depth, cur, i = [], 0, "", 0
    while i < len(text):
        if depth == 0 and text.startswith(sep, i):
            out.append(cur)
            cur = ""
            i += len(sep)
            continue
        c = text[i]
        if c in "({[":
            depth += 1
        elif c in ")}]":
            depth -= 1
        cur += c
        i += 1
    out.append(cur)
    return out


def read_answer(text):
    C, R, D, S = {}, {}, {}, {}
    for part in split_top(text, " \\land "):
        name, _, val = part.partition(" = ")
        name, val = name.strip(), val.strip()
        items = set() if val == "\\emptyset" else {t.strip() for t in split_top(val[2:-2], ", ")}
        key = name[name.index("(") + 1:-1]
        if name.startswith("\\widehat{C}"):
            C[int(key)] = items
        elif name.startswith("\\widehat{D}"):
            D[int(key)] = items
        elif name.startswith("\\widehat{\\rho}"):
            R[key] = items
        else:
            S[key] = items
    return C, R, D, S


def decide(program, path, items):
    with open(path, "w") as f:
        f.write("\\begin{enumerate}\n")
        for it in items:
            f.write("\\item $\\displaystyle %s$\n" % it)
        f.write("\\end{enumerate}\n")
    out = subprocess.run([program, "--cs", path], capture_output=True, text=True, timeout=3600).stdout
    lines = [l.strip() for l in out.splitlines() if l[:5].strip().rstrip(".").isdigit()]
    return [l.split(". ", 1)[1] if ". " in l else l for l in lines]


def main():
    if len(sys.argv) not in (5, 6):
        print(__doc__)
        sys.exit(2)
    program, seed, count, work = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
    variant = sys.argv[5] if len(sys.argv) == 6 else ""
    if variant not in ("", "d", "D", "D'", "u0", "u1", "u2", "CPA"):
        print(__doc__)
        sys.exit(2)
    os.makedirs(work, exist_ok=True)
    rng = random.Random(seed)
    if variant in ("u0", "u1", "u2", "CPA"):
        contexts(program, rng, count, work, variant)
        return
    exprs = [Gen(rng, rng.random() < 0.2, DATA_OPS if variant else OPS).expr([], 0) for _ in range(count)]
    head = "\\operatorname{CFA}" + ("_{%s}" % variant if variant else "")
    items = ["%s\\left(%s\\right)" % (head, tex(e)) for e in exprs]
    lines = decide(program, os.path.join(work, "cfa.tex"), items)
    bugs = suspects = decided = 0
    for i, (e, line) in enumerate(zip(exprs, lines)):
        if not line.startswith("SOLVED"):
            print("SUSPECT %d: %s\n  %s" % (i + 1, line[:300], items[i][:500]))
            suspects += 1
            continue
        decided += 1
        C, R, D, S = read_answer(line[len("SOLVED: $"):line.index("$ (")])
        if variant:
            OC, OR, OD, OS = solve_data(e, variant)
        else:
            (OC, OR), OD, OS = solve(e), {}, {}
        if variant == "d":
            D, S, OD, OS = C, R, OC, OR
        if C != OC or R != OR or (variant and (D != OD or S != OS)):
            bad = [l for l in OC if C.get(l) != OC[l]] + [x for x in OR if R.get(x) != OR[x]]
            bad += [("D", l) for l in OD if D.get(l) != OD[l]] + [("S", x) for x in OS if S.get(x) != OS[x]]
            print("BUG %d: the table differs from the oracle at %s\n  %s" % (i + 1, bad[:3], items[i][:500]))
            bugs += 1
            continue
        unsound = []

        def see(kind, key, v):
            if v[0] == "close":
                t = term(v[1])
                if t not in (C if kind == "C" else R).get(key, set()) or t not in (OC if kind == "C" else OR).get(key, set()):
                    unsound.append((kind, key, t))
            elif variant:
                t = datum(v[1])
                if t not in (D if kind == "C" else S).get(key, set()) or t not in (OD if kind == "C" else OS).get(key, set()):
                    unsound.append((kind, key, t))
        try:
            evaluate(e, {}, see, [20000, 0])
        except Stuck:
            pass
        except RecursionError:
            pass
        if unsound:
            print("BUG %d: the evaluation gives %s(%s) the value %s, outside the table\n  %s" % (i + 1, unsound[0][0], unsound[0][1], unsound[0][2], items[i][:500]))
            bugs += 1
    print("%d expressions, %d decided by the engine and compared, %d BUG, %d SUSPECT" % (len(exprs), decided, bugs, suspects))


def read_table(text):
    """La risposta come dizionario: nome dell'insieme -> elementi, senza i vuoti."""
    out = {}
    for part in split_top(text, " \\land "):
        # il nome puo' contenere " = " (un let nel contesto del CPA), ma tra parentesi
        name, val = split_top(part, " = ")
        items = set() if val.strip() == "\\emptyset" else {t.strip() for t in split_top(val.strip()[2:-2], ", ")}
        if items:
            out[name.strip()] = items
    return out


def contexts(program, rng, count, work, variant):
    cpa = variant == "CPA"
    k = 0 if cpa else int(variant[1:])
    exprs = [GenCtx(rng, cpa).expr([], 0) for _ in range(count)]
    head = "\\operatorname{CPA}" if cpa else "\\operatorname{uCFA}_{%d}" % k
    items = ["%s\\left(%s\\right)" % (head, tex(e)) for e in exprs]
    lines = decide(program, os.path.join(work, "cfa_contexts.tex"), items)
    bugs = suspects = decided = 0
    for i, (e, line) in enumerate(zip(exprs, lines)):
        if not line.startswith("SOLVED"):
            print("SUSPECT %d: %s\n  %s" % (i + 1, line[:300], items[i][:500]))
            suspects += 1
            continue
        decided += 1
        T = read_table(line[len("SOLVED: $"):line.index("$ (")])
        O = solve_contexts(e, k, cpa)
        if T != O:
            bad = sorted(set(n for n in set(T) | set(O) if T.get(n) != O.get(n)))
            print("BUG %d: the table differs from the oracle at %s\n  %s" % (i + 1, bad[:3], items[i][:500]))
            bugs += 1
            continue
        unsound = []

        def see(name, value):
            if value not in T.get(name, set()) or value not in O.get(name, set()):
                unsound.append((name, value))
        try:
            evaluate_contexts(e, k, cpa, see, [20000, 0])
        except (Stuck, RecursionError):
            pass
        if unsound:
            print("BUG %d: the evaluation puts %s in %s, outside the table\n  %s" % (i + 1, unsound[0][1], unsound[0][0], items[i][:500]))
            bugs += 1
    print("%d expressions, %d decided by the engine and compared, %d BUG, %d SUSPECT" % (len(exprs), decided, bugs, suspects))


if __name__ == "__main__":
    main()
