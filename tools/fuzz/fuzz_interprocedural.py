"""Fuzzing differenziale delle analisi tra procedure di Quaerens CS
(capitoli C30, C37 e C38: sezione 2.5 di Principles of Program Analysis).

Uso:
    python3 -I fuzz_interprocedural.py <mathresearcher> <seme> <quanti> <cartella di lavoro>

I programmi sono generati a caso nel linguaggio con le procedure del
libro: una o due procedure, con parametri per valore e per risultato,
lettere globali x e y, e ogni procedura chiama solo quelle dichiarate dopo
di lei (niente ricorsione, così l'oracolo finisce). Per ogni programma si
chiede Detection of Signs con quattro contesti (\\operatorname{DS},
\\operatorname{DS}_{1}, \\operatorname{DS}_{\\infty}, \\operatorname{DS}_{A})
e IAV.

Due oracoli, scritti qui senza guardare il motore.

1. Le equazioni del libro (sezione 2.5.3), calcolate da capo: init, final,
   flow e inter-flow dalle definizioni, poi la soluzione minima del
   framework con i contesti (stringhe di chiamata lunghe al più k, senza
   limite, o insiemi di ipotesi piccoli) con l'iterazione di Kleene a giro
   tondo su tutti i punti, su insiemi di coppie (contesto, stato). I segni
   di ogni lettera in ogni punto devono essere esattamente quelli della
   risposta, e i contesti \\Delta_{\\star} gli stessi.

2. La semantica: un'esecuzione astratta per ricorsione sull'albero, su
   insiemi di stati di segni, che a ogni chiamata analizza il corpo una
   volta per ogni stato di chi chiama (la soluzione lungo i cammini
   validi). Ogni analisi, con qualsiasi contesto, deve contenerla: un
   segno che l'esecuzione astratta vede e la risposta no è un'analisi
   non sicura.

3. IAV è la chiusura delle assegnazioni dirette, calcolata qui.

BUG: un SOLVED diverso dall'oracolo dove deve essere uguale, o che non
contiene ciò che l'oracolo vede. SUSPECT: un programma ben scritto non
risolto.

I file prodotti stanno nella cartella di lavoro data, mai nel repository.
"""

import os
import random
import subprocess
import sys

GLOBALS = ["x", "y"]
FORMALS = ["a", "b", "c", "d", "f", "g"]
SIGNS = (-1, 0, 1)
WORD = {-1: "-", 0: "0", 1: "+"}


# --- Il generatore ------------------------------------------------------------

class Gen:
    def __init__(self, rng):
        self.rng, self.label = rng, 0
        self.procs = []

    def next(self):
        self.label += 1
        return self.label

    def expr(self, scope):
        r = self.rng
        a, b = r.choice(scope), r.choice(scope)
        return r.choice([str(r.randint(0, 2)), a, "%s + %s" % (a, b), "%s - %s" % (a, b), "%s \\cdot %s" % (a, b), "-%s" % a, "%s - 1" % a])

    def stmt(self, depth, scope, callable_):
        r = self.rng
        kinds = ["assign", "assign", "skip"] + (["call", "call"] if callable_ else []) + (["if", "while", "seq"] if depth < 1 else [])
        kind = r.choice(kinds)
        if kind == "seq":
            return ("seq", self.stmt(depth + 1, scope, callable_), self.stmt(depth + 1, scope, callable_))
        if kind == "assign":
            return ("assign", self.next(), r.choice(scope), self.expr(scope))
        if kind == "skip":
            return ("skip", self.next())
        if kind == "call":
            k = r.choice(callable_)
            vals, ress = self.procs[k][1], self.procs[k][2]
            args = [self.expr(scope) for _ in vals] + [r.choice(scope) for _ in ress]
            return ("call", self.next(), self.next(), k, args)
        label = self.next()
        test = "%s > %d" % (r.choice(scope), r.randint(-1, 1))
        if kind == "if":
            return ("if", label, test, self.stmt(depth + 1, scope, callable_), self.stmt(depth + 1, scope, callable_))
        return ("while", label, test, self.stmt(depth + 1, scope, callable_))

    def program(self):
        r = self.rng
        n = r.randint(1, 2)
        letters = list(FORMALS)
        for k in range(n):
            vals = [letters.pop(0) for _ in range(min(r.randint(1, 2), len(letters)))]
            ress = [letters.pop(0)] if letters and r.random() < 0.6 else []
            self.procs.append([("p%d" % k), vals, ress, None, None, None])
        # I corpi dall'ultima procedura: la k chiama solo quelle dopo di lei.
        for k in range(n - 1, -1, -1):
            pr = self.procs[k]
            pr[3] = self.next()
            pr[4] = self.stmt(0, GLOBALS + pr[1] + pr[2], list(range(k + 1, n)))
            pr[5] = self.next()
        main = self.stmt(0, GLOBALS, list(range(n)))
        if main[0] != "seq":
            main = ("seq", main, ("call", self.next(), self.next(), 0, [self.expr(GLOBALS) for _ in self.procs[0][1]] + [r.choice(GLOBALS) for _ in self.procs[0][2]]))
        return main


def tex_stmt(s, procs):
    k = s[0]
    if k == "seq":
        return tex_stmt(s[1], procs) + ";\\ " + tex_stmt(s[2], procs)
    if k == "assign":
        return "[%s := %s]^{%d}" % (s[2], s[3], s[1])
    if k == "skip":
        return "[\\mathbf{skip}]^{%d}" % s[1]
    if k == "call":
        return "[\\mathbf{call}\\ \\operatorname{%s}(%s)]^{%d}_{%d}" % (procs[s[3]][0], ", ".join(s[4]), s[1], s[2])
    if k == "if":
        return "\\mathbf{if}\\ [%s]^{%d}\\ \\mathbf{then}\\ %s\\ \\mathbf{else}\\ %s\\ \\mathbf{fi}" % (s[2], s[1], tex_stmt(s[3], procs), tex_stmt(s[4], procs))
    return "\\mathbf{while}\\ [%s]^{%d}\\ \\mathbf{do}\\ %s\\ \\mathbf{od}" % (s[2], s[1], tex_stmt(s[3], procs))


def tex_program(main, procs):
    out = "\\mathbf{begin}\\ "
    for (name, vals, ress, entry, body, leave) in procs:
        params = []
        if vals:
            params.append("\\mathbf{val}\\ " + ", ".join(vals))
        if ress:
            params.append("\\mathbf{res}\\ " + ", ".join(ress))
        out += "\\mathbf{proc}\\ \\operatorname{%s}(%s)\\ \\mathbf{is}^{%d}\\ %s\\ \\mathbf{end}^{%d};\\ " % (name, ", ".join(params), entry, tex_stmt(body, procs), leave)
    return out + tex_stmt(main, procs) + "\\ \\mathbf{end}"


# --- L'oracolo ----------------------------------------------------------------

def signs(text, st):
    """I segni di un'espressione del generatore nello stato st."""
    t = text.replace("\\cdot", "*").split()
    if len(t) == 1:
        a = t[0]
        if a.lstrip("-").isdigit():
            v = int(a)
            return {(v > 0) - (v < 0)}
        if a.startswith("-"):
            return {-st[a[1:]]}
        return {st[a]}
    a, op, b = t
    u = {(int(a) > 0) - (int(a) < 0)} if a.isdigit() else {st[a]}
    w = {(int(b) > 0) - (int(b) < 0)} if b.isdigit() else {st[b]}
    out = set()
    for i in u:
        for j in w:
            if op == "*":
                out.add(i * j)
            else:
                j2 = j if op == "+" else -j
                if i == j2 or j2 == 0:
                    out.add(i)
                elif i == 0:
                    out.add(j2)
                else:
                    out |= set(SIGNS)
    return out


class Oracle:
    """L'esecuzione astratta per ricorsione (vedi in testa)."""

    def __init__(self, procs, letters):
        self.procs, self.letters = procs, letters
        self.seen = {}       # (etichetta, lato) -> insieme di stati (tuple ordinate)
        self.stacks = set()  # stringhe di chiamata viste
        self.assigned = {}   # procedura -> lettere assegnate in una sua chiamata

    def note(self, label, side, states, stack):
        self.seen.setdefault((label, side), set()).update(tuple(sorted(s.items())) for s in states)
        if states:
            self.stacks.add(tuple(stack))

    def run(self, s, states, scope, stack):
        k = s[0]
        if k == "seq":
            return self.run(s[2], self.run(s[1], states, scope, stack), scope, stack)
        if k == "skip":
            self.note(s[1], 0, states, stack)
            self.note(s[1], 1, states, stack)
            return states
        if k == "assign":
            self.note(s[1], 0, states, stack)
            out = []
            for st in states:
                for v in signs(s[3], st):
                    t = dict(st)
                    t[s[2]] = v
                    if t not in out:
                        out.append(t)
            self.note(s[1], 1, out, stack)
            return out
        if k == "if":
            self.note(s[1], 0, states, stack)
            self.note(s[1], 1, states, stack)
            one, two = self.run(s[3], states, scope, stack), self.run(s[4], states, scope, stack)
            return one + [t for t in two if t not in one]
        if k == "while":
            here = list(states)
            while True:
                self.note(s[1], 0, here, stack)
                self.note(s[1], 1, here, stack)
                more = [t for t in self.run(s[3], here, scope, stack) if t not in here]
                if not more:
                    return here
                here = here + more
        # La chiamata: il corpo una volta per ogni stato di chi chiama.
        name, vals, ress, entry, body, leave = self.procs[s[3]]
        self.note(s[1], 0, states, stack)
        callee_scope = GLOBALS + vals + ress
        result = []
        for st in states:
            inside = [{}]
            for j, f in enumerate(vals):
                inside = [dict(t, **{f: v}) for t in inside for v in signs(s[4][j], st)]
            for f in ress:
                inside = [dict(t, **{f: v}) for t in inside for v in SIGNS]
            inside = [dict(t, **{g: st[g] for g in GLOBALS}) for t in inside]
            down = stack + [s[1]]
            self.note(s[1], 1, inside, down)
            self.note(entry, 0, inside, down)
            self.note(entry, 1, inside, down)
            out = self.run(body, inside, callee_scope, down)
            self.note(leave, 0, out, down)
            self.note(leave, 1, out, down)
            self.note(s[2], 0, out, down)
            for t in out:
                r = {v: st[v] for v in scope}
                for g in GLOBALS:
                    r[g] = t[g]
                for j, f in enumerate(ress):
                    r[s[4][len(vals) + j]] = t[f]
                if r not in result:
                    result.append(r)
        self.note(s[2], 1, result, stack)
        return result


class Equations:
    """Il primo oracolo (vedi in testa): le equazioni con i contesti,
    risolte a giro tondo. variant è k >= 0, -1 senza limite, -2 per gli
    insiemi di ipotesi."""

    def __init__(self, main, procs, variant):
        self.procs, self.variant = procs, variant
        self.block, self.scope = {}, {}
        self.flow, self.inter = set(), []
        for k, pr in enumerate(procs):
            self.block[pr[3]] = ("is",)
            self.block[pr[5]] = ("end",)
            self.scope[pr[3]] = self.scope[pr[5]] = k
            self.collect(pr[4], k)
            self.flow.add((pr[3], self.init(pr[4])))
            self.flow |= self.flows(pr[4])
            self.flow |= {(l, pr[5]) for l in self.final(pr[4])}
        self.collect(main, -1)
        self.flow |= self.flows(main)
        self.start = self.init(main)

    def collect(self, s, k):
        if s[0] == "seq":
            self.collect(s[1], k)
            self.collect(s[2], k)
            return
        if s[0] == "call":
            self.block[s[1]] = ("call", s)
            self.block[s[2]] = ("return", s)
            self.scope[s[1]] = self.scope[s[2]] = k
            self.inter.append((s[1], self.procs[s[3]][3], self.procs[s[3]][5], s[2]))
            return
        self.block[s[1]] = s
        self.scope[s[1]] = k
        for c in s[3:]:
            if isinstance(c, tuple):
                self.collect(c, k)

    def init(self, s):
        return self.init(s[1]) if s[0] == "seq" else s[1]

    def final(self, s):
        if s[0] == "seq":
            return self.final(s[2])
        if s[0] == "if":
            return self.final(s[3]) | self.final(s[4])
        if s[0] == "call":
            return {s[2]}
        return {s[1]}

    def flows(self, s):
        k = s[0]
        if k == "seq":
            return self.flows(s[1]) | self.flows(s[2]) | {(l, self.init(s[2])) for l in self.final(s[1])}
        if k == "if":
            return self.flows(s[3]) | self.flows(s[4]) | {(s[1], self.init(s[3])), (s[1], self.init(s[4]))}
        if k == "while":
            return self.flows(s[3]) | {(s[1], self.init(s[3]))} | {(l, s[1]) for l in self.final(s[3])}
        if k == "call":
            pr = self.procs[s[3]]
            return {(s[1], pr[3]), (pr[5], s[2])}
        return set()

    def letters(self, k):
        return GLOBALS + (self.procs[k][1] + self.procs[k][2] if k >= 0 else [])

    def point_scope(self, label, side):
        b = self.block[label]
        if b[0] == "call":
            return b[1][3] if side else self.scope[label]
        if b[0] == "return":
            return self.scope[label] if side else b[1][3]
        return self.scope[label]

    def context(self, delta, call, sigma):
        if self.variant == -2:
            return ("A", sigma)
        d = delta + (call,)
        if self.variant >= 0:
            d = d[len(d) - self.variant:] if self.variant else ()
        return d

    def solve(self):
        freeze = lambda d: tuple(sorted(d.items()))
        start = set()
        for a in SIGNS:
            for b in SIGNS:
                sig = freeze({"x": a, "y": b})
                start.add((("A", sig) if self.variant == -2 else (), sig))
        A = {(l, side): set() for l in self.block for side in (0, 1)}
        changed = True
        while changed:
            changed = False
            for l in sorted(self.block):
                new_in = set(start) if l == self.start else set()
                for (a, b) in self.flow:
                    if b == l:
                        new_in |= A[(a, 1)]
                b = self.block[l]
                out = set()
                if b[0] == "assign":
                    for (d, sig) in new_in:
                        st = dict(sig)
                        for v in signs(b[3], st):
                            out.add((d, freeze(dict(st, **{b[2]: v}))))
                elif b[0] == "call":
                    call = b[1]
                    pr = self.procs[call[3]]
                    for (d, sig) in new_in:
                        st = dict(sig)
                        inside = [{g: st[g] for g in GLOBALS}]
                        for j, f in enumerate(pr[1]):
                            inside = [dict(t, **{f: v}) for t in inside for v in signs(call[4][j], st)]
                        for f in pr[2]:
                            inside = [dict(t, **{f: v}) for t in inside for v in SIGNS]
                        for t in inside:
                            out.add((self.context(d, l, sig), freeze(t)))
                elif b[0] == "return":
                    call = b[1]
                    pr = self.procs[call[3]]
                    for (d, sig1) in A[(call[1], 0)]:
                        want = self.context(d, call[1], sig1)
                        for (d2, sig2) in new_in:
                            if d2 != want:
                                continue
                            one, two = dict(sig1), dict(sig2)
                            r = dict(one)
                            for g in GLOBALS:
                                r[g] = two[g]
                            for j, f in enumerate(pr[2]):
                                r[call[4][len(pr[1]) + j]] = two[f]
                            out.add((d, freeze(r)))
                else:
                    out = set(new_in)
                if new_in != A[(l, 0)] or out != A[(l, 1)]:
                    A[(l, 0)], A[(l, 1)], changed = new_in, out, True
        return A


def context_text(d, order):
    """Il testo di un contesto come lo scrive il motore: le lettere di uno
    stato nell'ordine order del prefisso."""
    if d and d[0] == "A":
        st = dict(d[1])
        return "[" + ", ".join("%s \\to %s" % (x, WORD[st[x]]) for x in order if x in st) + "]"
    return "\\Lambda" if not d else "[" + ", ".join(str(l) for l in d) + "]"


def assigned_closure(procs):
    """IAV: le assegnazioni dirette (risultati delle chiamate compresi) meno
    i parametri, più quelle delle procedure chiamate, fino a che cambiano."""
    direct, calls = [], []

    def scan(s, out, called):
        k = s[0]
        if k == "seq":
            scan(s[1], out, called)
            scan(s[2], out, called)
        elif k == "assign":
            out.add(s[2])
        elif k == "call":
            called.add(s[3])
            out.update(s[4][len(procs[s[3]][1]):])
        elif k == "if":
            scan(s[3], out, called)
            scan(s[4], out, called)
        elif k == "while":
            scan(s[3], out, called)
    for pr in procs:
        out, called = set(), set()
        scan(pr[4], out, called)
        direct.append(out - set(pr[1]) - set(pr[2]))
        calls.append(called)
    iav = [set(d) for d in direct]
    changed = True
    while changed:
        changed = False
        for k in range(len(procs)):
            new = set(direct[k])
            for j in calls[k]:
                new |= iav[j]
            if new != iav[k]:
                iav[k], changed = new, True
    return iav


# --- La lettura delle risposte ------------------------------------------------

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
    """Una risposta di DS: (punto, lettera) -> insieme di segni, e i contesti."""
    table, contexts = {}, None
    for part in split_top(text, " \\land "):
        name, _, value = part.partition(" = ")
        name, value = name.strip(), value.strip()
        if name == "\\Delta_{\\star}":
            contexts = set() if value == "\\emptyset" else {c.strip() for c in split_top(value[2:-2], ", ")}
            continue
        point, letter = name[:-3], name[-2]
        signs_ = set() if value == "\\emptyset" else {c.strip() for c in value[2:-2].split(",")}
        table[(point, letter)] = signs_
    return table, contexts


def decide(program, path, items):
    with open(path, "w") as f:
        f.write("\\begin{enumerate}\n")
        for it in items:
            f.write("\\item $\\displaystyle %s$\n" % it)
        f.write("\\end{enumerate}\n")
    out = subprocess.run([program, "--cs", path], capture_output=True, text=True, timeout=1200).stdout
    lines = [l.strip() for l in out.splitlines() if l[:4].strip().rstrip(".").isdigit()]
    return [l.split(". ", 1)[1] if ". " in l else l for l in lines]


def labels_of(s, out):
    k = s[0]
    if k == "seq":
        labels_of(s[1], out)
        labels_of(s[2], out)
    elif k == "call":
        out += [s[1], s[2]]
    else:
        out.append(s[1])
        for c in s[3:]:
            if isinstance(c, tuple):
                labels_of(c, out)
    return out


def main():
    if len(sys.argv) != 5:
        print(__doc__)
        sys.exit(2)
    program, seed, count, work = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
    os.makedirs(work, exist_ok=True)
    rng = random.Random(seed)
    bugs = suspects = 0
    items, cases = [], []
    for _ in range(count):
        g = Gen(rng)
        main_ = g.program()
        procs = g.procs
        letters = GLOBALS + [f for pr in procs for f in pr[1] + pr[2]]
        prefix = "\\forall %s \\in \\mathbb{Z}\\ " % ", ".join(letters)
        text = tex_program(main_, procs)
        oracle = Oracle(procs, letters)
        start = [{"x": a, "y": b} for a in SIGNS for b in SIGNS]
        oracle.run(main_, start, GLOBALS, [])
        for variant in ["", "_{1}", "_{\\infty}", "_{A}"]:
            items.append(prefix + "\\operatorname{DS}%s\\left(%s\\right)" % (variant, text))
            cases.append(("DS", variant, main_, procs, oracle))
        items.append(prefix + "\\operatorname{IAV}\\left(%s\\right)" % text)
        cases.append(("IAV", "", main_, procs, oracle))
    lines = decide(program, os.path.join(work, "interprocedural.tex"), items)
    for i, (line, (kind, variant, main_, procs, oracle)) in enumerate(zip(lines, cases)):
        if not line.startswith("SOLVED"):
            print("SUSPECT %s%s %d: %s\n  %s" % (kind, variant, i + 1, line[:200], items[i][:400]))
            suspects += 1
            continue
        answer = line[len("SOLVED: $"):line.index("$ (")]
        if kind == "IAV":
            want = assigned_closure(procs)
            got = {}
            for part in split_top(answer, " \\land "):
                name, _, value = part.partition(" = ")
                got[name.strip()] = set() if value.strip() == "\\emptyset" else {c.strip() for c in value.strip()[2:-2].split(",")}
            for k, pr in enumerate(procs):
                if got.get("\\operatorname{IAV}(\\operatorname{%s})" % pr[0]) != want[k]:
                    print("BUG IAV %d: %s, closure %s\n  %s" % (i + 1, got, want, items[i][:400]))
                    bugs += 1
                    break
            continue
        table, contexts = read_answer(answer)
        eq = Equations(main_, procs, {"": 0, "_{1}": 1, "_{\\infty}": -1, "_{A}": -2}[variant])
        A = eq.solve()
        bad = None
        for (point, letter), have in table.items():
            side = 0 if "{entry}" in point else 1
            label = int(point[point.rindex("(") + 1:-1])
            exact = {WORD[dict(sig)[letter]] for (d, sig) in A[(label, side)]}
            seen = {WORD[dict(st)[letter]] for st in oracle.seen.get((label, side), set()) if letter in dict(st)}
            if have != exact or not seen <= have:
                bad = (point, letter, have, exact, seen)
                break
        if bad:
            print("BUG DS%s %d: %s(%s) = %s, equations %s, abstract run %s\n  %s" % (variant, i + 1, bad[0], bad[1], bad[2], bad[3], bad[4], items[i][:400]))
            bugs += 1
            continue
        # Le lettere dell'analisi sono FV(S*): le globali che il programma
        # nomina e i parametri. Le altre globali qui restano fisse e non
        # cambiano nulla: nei contesti si proiettano via.
        named = items[i][items[i].index("\\left("):]
        order = [g for g in GLOBALS if any(c == g and not named[j - 1].isalpha() and not named[j + 1].isalpha()
                                           for j, c in enumerate(named[1:-1], 1))] + [f for pr in procs for f in pr[1] + pr[2]]
        want = {context_text(d, order) for key in A for (d, sig) in A[key]}
        if contexts != want:
            print("BUG DS%s %d: contexts %s, equations %s\n  %s" % (variant, i + 1, contexts, want, items[i][:400]))
            bugs += 1
    print("Summary: %d cases, %d BUG, %d SUSPECT" % (len(items), bugs, suspects))
    sys.exit(1 if bugs else 0)


if __name__ == "__main__":
    main()
