"""Fuzzing differenziale della Shape Analysis di Quaerens CS (capitolo C39,
capitoli 87-88 di Quaerens Math, capitolo 56 di checker.c: sezione 2.6 di
Principles of Program Analysis).

Uso:
    python3 -I fuzz_shape_analysis.py <mathresearcher> <seme> <quanti> <cartella di lavoro>

I programmi sono generati a caso nel linguaggio con i puntatori della
sezione 2.6: lettere t, w, x, y, z, uno o due selettori, assegnamenti di
ogni forma ([p := nil], [p := q], [p := q.sel], [p.sel := q],
[p.sel := q.sel'], [p.sel := nil]), malloc di una lettera o di un campo,
test is-nil, has-sel e uguaglianze di puntatori, if e while annidati, un
contatore intero n che fa finire i cicli. Il valore estremale iota è
l'astrazione di uno o due heap concreti piccoli scelti a caso (così ha
sempre dei concreti).

Due oracoli, scritti qui senza guardare il motore.

1. Le equazioni del libro (sezione 2.6.3), risolte con l'iterazione di
   Kleene a giro tondo su tutti i punti. I grafi sono terne di frozenset
   (lettere, posti come frozenset di lettere); le funzioni di
   trasferimento seguono le definizioni del libro, e il caso 3 di
   [x := y.sel] enumera tutti i sottoinsiemi delle versioni degli archi
   (non una scelta per arco, come il motore), tenendo quelli che kill_x
   riporta al grafo di partenza e che sono compatibili, con i posti
   condivisi che kill_x riporta dentro is' (la correzione del caso 3 del
   capitolo 88: il libro vuole l'uguaglianza, e perde degli stati veri).
   La tabella del motore deve essere uguale.

   Un grafo descrive uno stato (la relazione delle esecuzioni) se ha lo
   stesso S, gli archi dello stato (e quelli che non partono dal posto
   riassuntivo sono proprio quelli dello stato), e almeno i suoi posti
   condivisi (sezione 2.6.2 del libro).

2. La semantica: esecuzioni con uno heap concreto, dagli heap da cui si è
   preso iota e da altri a caso con la stessa astrazione, e con n da 0 a
   3. In ogni punto l'astrazione dello stato deve stare nella tabella del
   motore (e in quella dell'oracolo).

BUG: una tabella diversa dall'oracolo, o un'esecuzione il cui grafo la
tabella non contiene. SUSPECT: un programma non risolto (un limite del
motore), o un caso 3 troppo grande per l'oracolo (saltato).

I file prodotti stanno nella cartella di lavoro data, mai nel repository.
"""

import itertools
import os
import random
import subprocess
import sys

LETTERS = ["t", "w", "x", "y", "z"]
EMPTY = frozenset()


# --- I grafi di forma ------------------------------------------------------------

def graph(S, H, is_):
    return (frozenset(S), frozenset(H), frozenset(is_))


def places(g):
    S, H, is_ = g
    out = {p for (_, p) in S} | set(is_)
    for (v, _, w) in H:
        out |= {v, w}
    return out


def compatible(g):
    S, H, is_ = g
    ps = list(places(g))
    for a in ps:
        for b in ps:
            if a != b and a & b:
                return False
    for (x, p) in S:
        if x not in p:
            return False
    for (v, s, w) in H:
        for (v2, s2, w2) in H:
            if v == v2 and s == s2 and v and w != w2:
                return False
    for p in is_:
        into = [e for e in H if e[2] == p]
        if not any(not e[0] for e in into) and len(into) < 2:
            return False
    for p in ps:
        if p and len([e for e in H if e[2] == p]) >= 2 and p not in is_:
            return False
    return True


def k(p, x):
    return p - {x}


def kill(g, x):
    S, H, is_ = g
    return graph({(z, k(p, x)) for (z, p) in S if z != x}, {(k(v, x), s, k(w, x)) for (v, s, w) in H}, {k(p, x) for p in is_})


def rename(g, test, x):
    S, H, is_ = g
    f = lambda p: p | {x} if test(p) else p
    return graph({(z, f(p)) for (z, p) in S}, {(f(v), s, f(w)) for (v, s, w) in H}, {f(p) for p in is_})


def bound(g, y):
    for (z, p) in g[0]:
        if z == y:
            return p
    return None


def assign_var(g, x, y):
    if x == y:
        return g
    g1 = kill(g, x)
    g2 = rename(g1, lambda p: y in p, x)
    Y = bound(g1, y)
    if Y is not None:
        g2 = graph(set(g2[0]) | {(x, Y | {x})}, g2[1], g2[2])
    return g2


class TooLarge(Exception):
    pass


def assign_field(g, x, y, sel):
    g1 = kill(g, x)
    Y = bound(g1, y)
    if Y is None:
        return {g1}
    targets = [w for (v, s, w) in g1[1] if v == Y and s == sel]
    if not targets:
        return {g1}
    U = targets[0]
    X = frozenset({x})
    if U:
        g2 = rename(g1, lambda p: p == U, x)
        return {graph(set(g2[0]) | {(x, U | X)}, g2[1], g2[2])}
    # caso 3: ogni sottoinsieme delle versioni
    versions = set()
    for (v, s, w) in g1[1]:
        for v2 in ([v] if v else [EMPTY, X]):
            for w2 in ([w] if w else [EMPTY, X]):
                versions.add((v2, s, w2))
    versions = sorted(versions, key=repr)
    if len(versions) > 16:
        raise TooLarge()
    S2 = set(g1[0]) | {(x, X)}
    # is'': ogni sottoinsieme dei posti che k_x riporta in is' (la correzione
    # del caso 3: il libro vuole k_x(is'') = is', e perde degli stati veri)
    pre = sorted({p for p in g1[2] if p} | ({EMPTY, X} if EMPTY in g1[2] else set()), key=repr)
    is_choices = [set(c) for n in range(len(pre) + 1) for c in itertools.combinations(pre, n)]
    out = set()
    for n in range(len(versions) + 1):
        for H2 in itertools.combinations(versions, n):
            H2 = set(H2)
            if (Y, sel, X) not in H2:
                continue
            if {(k(v, x), s, k(w, x)) for (v, s, w) in H2} != set(g1[1]):
                continue
            for chosen in is_choices:
                c = graph(S2, H2, chosen)
                if compatible(c):
                    out.add(c)
    return out


def kill_field(g, x, sel):
    S, H, is_ = g
    X = bound(g, x)
    if X is None:
        return g
    gone = [w for (v, s, w) in H if v == X and s == sel]
    if not gone:
        return g
    H2 = {e for e in H if not (e[0] == X and e[1] == sel)}
    is2 = set(is_)
    for U in gone:
        into = [e for e in H2 if e[2] == U]
        if U in is2 and len(into) <= 1 and not any(not e[0] for e in into):
            is2.discard(U)
    return graph(S, H2, is2)


def store_var(g, x, sel, y):
    X = bound(g, x)
    if X is None:
        return g
    g1 = kill_field(g, x, sel)
    Y = bound(g1, y)
    if Y is None:
        return g1
    into = [e for e in g1[1] if e[2] == Y]
    is2 = set(g1[2]) | ({Y} if into else set())
    return graph(g1[0], set(g1[1]) | {(X, sel, Y)}, is2)


def malloc(g, x):
    g1 = kill(g, x)
    return graph(set(g1[0]) | {(x, frozenset({x}))}, g1[1], g1[2])


T = "#t"  # la lettera fresca: non è una lettera di nessun programma


def phi(st, g):
    """st: ('malloc', x, sel|None) o ('assign', x, sel|None, rhs), rhs
    ('var', y) | ('field', y, s) | ('other',)."""
    if st[0] == "malloc":
        x, sel = st[1], st[2]
        if sel is None:
            return {malloc(g, x)}
        return {kill(store_var(malloc(g, T), x, sel, T), T)}
    x, sel, rhs = st[1], st[2], st[3]
    if rhs[0] == "other":
        return {kill(g, x) if sel is None else kill_field(g, x, sel)}
    if rhs[0] == "var":
        y = rhs[1]
        if sel is None:
            return {assign_var(g, x, y)}
        if x != y:
            return {store_var(g, x, sel, y)}
        return {kill(store_var(assign_var(g, T, y), x, sel, T), T)}
    y, s = rhs[1], rhs[2]
    if sel is None and x != y:
        return assign_field(g, x, y, s)
    out = set()
    for h in assign_field(g, T, y, s):
        h2 = assign_var(h, x, T) if sel is None else store_var(h, x, sel, T)
        out.add(kill(h2, T))
    return out


# --- Il generatore e la scrittura ----------------------------------------------------

class Gen:
    def __init__(self, rng, selectors):
        self.rng, self.label, self.sel = rng, 0, selectors

    def next(self):
        self.label += 1
        return self.label

    def pointer(self, field_ok=True):
        r = self.rng
        x = r.choice(LETTERS)
        return (x, r.choice(self.sel)) if field_ok and r.random() < 0.4 else (x, None)

    def stmt(self, depth):
        r = self.rng
        kinds = ["assign"] * 5 + ["malloc", "malloc", "skip"] + (["if", "while", "seq", "seq"] if depth < 2 else [])
        kind = r.choice(kinds)
        if kind == "seq":
            return ("seq", self.stmt(depth + 1), self.stmt(depth + 1))
        if kind == "skip":
            return ("skip", self.next())
        if kind == "malloc":
            x, s = self.pointer()
            return ("malloc", self.next(), x, s)
        if kind == "assign":
            x, s = self.pointer()
            c = r.random()
            if c < 0.2:
                rhs = ("other", "\\mathbf{nil}")
            elif c < 0.25:
                rhs = ("other", "%d" % r.randint(0, 3))
            elif c < 0.6:
                rhs = ("var", r.choice(LETTERS))
            else:
                rhs = ("field", r.choice(LETTERS), r.choice(self.sel))
            return ("assign", self.next(), x, s, rhs)
        if kind == "if":
            return ("if", self.next(), self.test(), self.stmt(depth + 1), self.stmt(depth + 1))
        body = ("seq", self.stmt(depth + 1), ("assign", None, "n", None, ("other", "n - 1")))
        return ("while", self.next(), ("and", ("cmp", "n > 0"), self.test()), body)

    def test(self):
        r = self.rng
        c = r.random()
        x, s = self.pointer()
        if c < 0.35:
            return ("isnil", x, s)
        if c < 0.55:
            return ("not", ("isnil", x, s))
        if c < 0.7:
            return ("has", r.choice(self.sel), x, s)
        return ("eq", x, s, self.pointer())

    def program(self):
        s = self.stmt(0)
        for _ in range(self.rng.randint(1, 5)):
            s = ("seq", s, self.stmt(0))
        return self.number(s)

    def number(self, s):
        # le etichette dei decrementi del contatore, nell'ordine di scrittura
        if s[0] == "seq":
            return ("seq", self.number(s[1]), self.number(s[2]))
        if s[0] == "assign" and s[1] is None:
            return ("assign", self.next(), s[2], s[3], s[4])
        if s[0] == "if":
            return ("if", s[1], s[2], self.number(s[3]), self.number(s[4]))
        if s[0] == "while":
            return ("while", s[1], s[2], self.number(s[3]))
        return s


def ptex(x, s):
    return x if s is None else "%s.\\mathtt{%s}" % (x, s)


def ttex(t):
    if t[0] == "isnil":
        return "\\operatorname{is-nil}(%s)" % ptex(t[1], t[2])
    if t[0] == "not":
        return "\\neg %s" % ttex(t[1])
    if t[0] == "has":
        return "\\operatorname{has-%s}(%s)" % (t[1], ptex(t[2], t[3]))
    if t[0] == "eq":
        return "%s = %s" % (ptex(t[1], t[2]), ptex(*t[3]))
    if t[0] == "cmp":
        return t[1]
    return "%s \\land %s" % (ttex(t[1]), ttex(t[2]))


def tex(s):
    k = s[0]
    if k == "seq":
        return "%s;\\ %s" % (tex(s[1]), tex(s[2]))
    if k == "skip":
        return "[\\mathbf{skip}]^{%d}" % s[1]
    if k == "malloc":
        return "[\\mathbf{malloc}\\ %s]^{%d}" % (ptex(s[2], s[3]), s[1])
    if k == "assign":
        rhs = s[4]
        r = rhs[1] if rhs[0] == "other" else rhs[1] if rhs[0] == "var" else ptex(rhs[1], rhs[2])
        return "[%s := %s]^{%d}" % (ptex(s[2], s[3]), r, s[1])
    if k == "if":
        return "\\mathbf{if}\\ [%s]^{%d}\\ \\mathbf{then}\\ (%s)\\ \\mathbf{else}\\ (%s)\\ \\mathbf{fi}" % (ttex(s[2]), s[1], tex(s[3]), tex(s[4]))
    return "\\mathbf{while}\\ [%s]^{%d}\\ \\mathbf{do}\\ (%s)\\ \\mathbf{od}" % (ttex(s[2]), s[1], tex(s[3]))


def place_tex(p):
    return "n_{\\emptyset}" if not p else "n_{\\{%s\\}}" % ", ".join(sorted(p))


def place_key(p):
    # l'ordine dei posti della notazione: le liste delle lettere in ordine
    # alfabetico, una lista prima di quelle che la continuano
    return tuple(sorted(p))


def graph_tex(g):
    S, H, is_ = g
    s = "\\{%s\\}" % ", ".join("(%s, %s)" % (x, place_tex(p)) for (x, p) in sorted(S)) if S else "\\emptyset"
    edges = sorted(H, key=lambda e: (place_key(e[0]), e[1], place_key(e[2])))
    h = "\\{%s\\}" % ", ".join("(%s, \\mathtt{%s}, %s)" % (place_tex(v), sel, place_tex(w)) for (v, sel, w) in edges) if H else "\\emptyset"
    i = "\\{%s\\}" % ", ".join(place_tex(p) for p in sorted(is_, key=place_key)) if is_ else "\\emptyset"
    return "(%s, %s, %s)" % (s, h, i)


# --- Il flusso e le equazioni -----------------------------------------------------------

def blocks(s, out):
    k = s[0]
    if k == "seq":
        blocks(s[1], out), blocks(s[2], out)
    elif k in ("if", "while"):
        out.append(s)
        blocks(s[3], out)
        if k == "if":
            blocks(s[4], out)
    else:
        out.append(s)
    return out


def init(s):
    return init(s[1]) if s[0] == "seq" else s[1]


def final(s):
    if s[0] == "seq":
        return final(s[2])
    if s[0] == "if":
        return final(s[3]) | final(s[4])
    return {s[1]}


def flow(s):
    k = s[0]
    if k == "seq":
        return flow(s[1]) | flow(s[2]) | {(l, init(s[2])) for l in final(s[1])}
    if k == "if":
        return flow(s[3]) | flow(s[4]) | {(s[1], init(s[3])), (s[1], init(s[4]))}
    if k == "while":
        return flow(s[3]) | {(s[1], init(s[3]))} | {(l, s[1]) for l in final(s[3])}
    return set()


def statement_of(b):
    if b[0] == "malloc":
        return ("malloc", b[2], b[3])
    if b[0] == "assign":
        rhs = b[4]
        if rhs[0] == "other":
            return ("assign", b[2], b[3], ("other",))
        return ("assign", b[2], b[3], rhs)
    return None


def solve(prog, iota):
    bs = blocks(prog, [])
    fl = flow(prog)
    start = init(prog)
    entry = {b[1]: set() for b in bs}
    exit_ = {b[1]: set() for b in bs}
    changed = True
    while changed:
        changed = False
        for b in bs:
            l = b[1]
            new = set(iota) if l == start else set()
            for (a, c) in fl:
                if c == l:
                    new |= exit_[a]
            if new != entry[l]:
                entry[l], changed = new, True
            st = statement_of(b)
            out = set()
            for g in entry[l]:
                out |= phi(st, g) if st else {g}
            if out != exit_[l]:
                exit_[l], changed = out, True
    return entry, exit_


# --- Le esecuzioni ---------------------------------------------------------------

class Stuck(Exception):
    pass


def abstract(env, heap):
    # env: lettera -> valore; valore ("loc", i) | ("nil",) | ("int", n)
    occurs = set()
    for v in env.values():
        if v[0] == "loc":
            occurs.add(v[1])
    into = {}
    for (c, s), v in heap.items():
        occurs.add(c)
        if v[0] == "loc":
            occurs.add(v[1])
            into[v[1]] = into.get(v[1], 0) + 1
    name = {c: frozenset(x for x, v in env.items() if v == ("loc", c)) for c in occurs}
    S = {(x, name[v[1]]) for x, v in env.items() if v[0] == "loc"}
    H = {(name[c], s, name[v[1]]) for (c, s), v in heap.items() if v[0] == "loc"}
    is_ = {name[c] for c, n in into.items() if n >= 2}
    return graph(S, H, is_)


def value(env, heap, p):
    x, s = p
    v = env.get(x, ("nil",))
    if s is None:
        return v
    if v[0] != "loc" or (v[1], s) not in heap:
        raise Stuck()
    return heap[(v[1], s)]


def test(env, heap, t):
    k = t[0]
    if k == "isnil":
        return value(env, heap, (t[1], t[2]))[0] == "nil"
    if k == "not":
        return not test(env, heap, t[1])
    if k == "has":
        v = value(env, heap, (t[2], t[3]))
        return v[0] == "loc" and (v[1], t[1]) in heap
    if k == "eq":
        a, b = value(env, heap, (t[1], t[2])), value(env, heap, t[3])
        if a[0] == "int" or b[0] == "int":
            raise Stuck()
        return a == b
    if k == "cmp":
        v = env.get("n")
        if not v or v[0] != "int":
            raise Stuck()
        return v[1] > 0
    return test(env, heap, t[1]) and test(env, heap, t[2])


def run(s, env, heap, see, budget):
    k = s[0]
    if k == "seq":
        run(s[1], env, heap, see, budget)
        run(s[2], env, heap, see, budget)
        return
    while True:
        budget[0] -= 1
        if budget[0] < 0:
            raise Stuck()
        see(s[1], 0, env, heap)
        if k in ("if", "while"):
            b = test(env, heap, s[2])
            see(s[1], 1, env, heap)
            if k == "if":
                run(s[3] if b else s[4], env, heap, see, budget)
                return
            if not b:
                return
            run(s[3], env, heap, see, budget)
            continue
        if k == "malloc":
            cell = budget[1]
            budget[1] += 1
            if s[3] is None:
                env[s[2]] = ("loc", cell)
            else:
                v = env.get(s[2], ("nil",))
                if v[0] != "loc":
                    raise Stuck()
                heap[(v[1], s[3])] = ("loc", cell)
        elif k == "assign":
            rhs = s[4]
            if rhs[0] == "other":
                if rhs[1] == "n - 1":
                    v = env.get("n")
                    if not v or v[0] != "int":
                        raise Stuck()
                    val = ("int", v[1] - 1)
                elif rhs[1] == "\\mathbf{nil}":
                    val = ("nil",)
                else:
                    val = ("int", int(rhs[1]))
            elif rhs[0] == "var":
                val = env.get(rhs[1], ("nil",))
            else:
                val = value(env, heap, (rhs[1], rhs[2]))
            if s[3] is None:
                env[s[2]] = val
            else:
                v = env.get(s[2], ("nil",))
                if v[0] != "loc":
                    raise Stuck()
                heap[(v[1], s[3])] = val
        see(s[1], 1, env, heap)
        return


def random_heap(rng, selectors):
    cells = rng.randint(0, 4)
    env = {x: ("nil",) for x in LETTERS}
    for x in LETTERS:
        if cells and rng.random() < 0.6:
            env[x] = ("loc", rng.randrange(cells))
    heap = {}
    for c in range(cells):
        for s in selectors:
            r = rng.random()
            if r < 0.45:
                heap[(c, s)] = ("loc", rng.randrange(cells))
            elif r < 0.8:
                heap[(c, s)] = ("nil",)
    return env, heap


# --- La lettura delle risposte ---------------------------------------------------------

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


def described(a, graphs):
    """Un grafo descrive lo stato di astrazione a se ha lo stesso S, se i
    suoi archi contengono quelli di a (pagina 111 del libro: se un campo va
    da n_V a n_W allora l'arco c'è) e quelli che non partono dal posto
    riassuntivo sono proprio quelli di a (da una cella sola l'arco è il suo
    campo), e se i suoi posti condivisi contengono quelli di a (is dice i
    posti che possono essere condivisi, pagina 112)."""
    return any(g[0] == a[0] and a[1] <= g[1] and {e for e in g[1] if e[0]} <= a[1] and a[2] <= g[2] for g in graphs)


def parse_place(t):
    t = t.strip()
    if t == "n_{\\emptyset}":
        return EMPTY
    return frozenset(c.strip() for c in t[len("n_{\\{"):-len("\\}}")].split(","))


def parse_graph(t):
    parts = split_top(t.strip()[1:-1], ", ")
    def items(x):
        x = x.strip()
        return [] if x == "\\emptyset" else split_top(x[2:-2], ", ")
    S = set()
    for pair in items(parts[0]):
        x, p = split_top(pair.strip()[1:-1], ", ")
        S.add((x.strip(), parse_place(p)))
    H = set()
    for e in items(parts[1]):
        v, s, w = split_top(e.strip()[1:-1], ", ")
        H.add((parse_place(v), s.strip()[len("\\mathtt{"):-1], parse_place(w)))
    I = {parse_place(p) for p in items(parts[2])}
    return graph(S, H, I)


def read_answer(text):
    table = {}
    for part in split_top(text, " \\land "):
        name, _, val = part.partition(" = ")
        name, val = name.strip(), val.strip()
        side = 1 if "bullet" in name else 0
        label = int(name[name.rindex("(") + 1:-1])
        graphs = set() if val == "\\emptyset" else {g.strip() for g in split_top(val[2:-2], ", ")}
        table[(label, side)] = graphs
    return table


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
    if len(sys.argv) != 5:
        print(__doc__)
        sys.exit(2)
    program, seed, count, work = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
    os.makedirs(work, exist_ok=True)
    rng = random.Random(seed)
    bugs = suspects = decided = 0
    items, cases = [], []
    for _ in range(count):
        selectors = ["cdr"] if rng.random() < 0.6 else ["car", "cdr"]
        g = Gen(rng, selectors)
        prog = g.program()
        starts = [random_heap(rng, selectors) for _ in range(rng.randint(1, 2))]
        iota = {abstract(env, heap) for env, heap in starts}
        try:
            entry, exit_ = solve(prog, iota)
        except TooLarge:
            suspects += 1
            print("SUSPECT oracle: a case 3 too large to enumerate, program skipped")
            continue
        text = "\\forall n \\in \\mathbb{N}_{0}\\ \\operatorname{Shape}\\left(\\{%s\\},\\ %s\\right)" % (", ".join(sorted(graph_tex(x) for x in iota)), tex(prog))
        items.append(text)
        cases.append((prog, starts, entry, exit_, selectors))
    lines = decide(program, os.path.join(work, "shapes.tex"), items)
    for i, (line, (prog, starts, entry, exit_, selectors)) in enumerate(zip(lines, cases)):
        if not line.startswith("SOLVED"):
            print("SUSPECT %d: %s\n  %s" % (i + 1, line[:300], items[i][:600]))
            suspects += 1
            continue
        decided += 1
        answer = line[len("SOLVED: $"):line.index("$ (")]
        table = read_answer(answer)
        want = {}
        for l in entry:
            want[(l, 0)] = {graph_tex(x) for x in entry[l]}
            want[(l, 1)] = {graph_tex(x) for x in exit_[l]}
        bad = [key for key in want if table.get(key) != want[key]]
        if bad or set(table) != set(want):
            key = bad[0] if bad else None
            print("BUG %d: table differs at %s\n  engine %s\n  oracle %s\n  %s" % (
                i + 1, key, sorted(table.get(key, set()) - want.get(key, set()))[:3], sorted(want.get(key, set()) - table.get(key, set()))[:3], items[i][:600]))
            bugs += 1
            continue
        # Le esecuzioni: dagli heap di iota e da altri che iota descrive.
        iota_graphs = {abstract(env, heap) for env, heap in starts}
        heaps = list(starts)
        for _ in range(200):
            env, heap = random_heap(rng, selectors)
            if described(abstract(env, heap), iota_graphs):
                heaps.append((env, heap))
        solved = {}
        for l in entry:
            solved[(l, 0)], solved[(l, 1)] = entry[l], exit_[l]
        table_graphs = {key: {parse_graph(t) for t in texts} for key, texts in table.items()}
        unsound = None
        for env0, heap0 in heaps:
            for n in range(4):
                env, heap = dict(env0), dict(heap0)
                env["n"] = ("int", n)

                def see(label, side, env, heap):
                    nonlocal unsound
                    a = abstract(env, heap)
                    if unsound is None and not (described(a, table_graphs[(label, side)]) and described(a, solved[(label, side)])):
                        unsound = (label, side, graph_tex(a), env0, heap0, n)
                try:
                    run(prog, env, heap, see, [500, 100])
                except Stuck:
                    pass
        if unsound:
            print("BUG %d: a run reaches %s of label %d with %s, outside the table\n  from %s %s n = %d\n  %s" % (
                i + 1, "the exit" if unsound[1] else "the entry", unsound[0], unsound[2], unsound[3], unsound[4], unsound[5], items[i][:600]))
            bugs += 1
    print("%d programs, %d decided by the engine and compared, %d BUG, %d SUSPECT" % (len(cases), decided, bugs, suspects))


if __name__ == "__main__":
    main()
