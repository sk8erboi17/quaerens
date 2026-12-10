"""Fuzzing differenziale dei punti fissi finiti (capitoli 82-83 di main.c) e
delle analisi dei programmi etichettati (capitoli C30-C33, Quaerens CS).

Uso:
    python3 -I fuzz_program_analyses.py <mathresearcher> <seme> <quante> <cartella di lavoro>

Sei famiglie: metà dei casi le prime due, un quarto ciascuna le altre.

1. Sistemi di insiemi finiti, \\operatorname{lfp}(...) o \\operatorname{gfp}(...):
   vincoli scelti a caso tra equazioni, inclusioni, inclusioni condizionate
   (solo lfp), su un universo piccolo di elementi scritti, con \\cup, \\cap e
   \\setminus con un insieme scritto. L'oracolo calcola la soluzione con
   l'iterazione di Kleene sull'operatore intero, F^{n}(\\bot) fino a che non
   cambia (F^{n}(\\top) per gfp): non una lista di lavoro, e senza i fatti
   in ordine. Ogni caso è una richiesta (la risposta deve essere quella
   dell'oracolo), un'affermazione vera (deve essere PROVED) o una
   sbagliata di un elemento (deve essere FALSE).

2. Programmi etichettati del linguaggio While del libro di Nielson,
   Nielson e Hankin, con l'analisi RD, RL, AE, VB o LV. L'oracolo non scrive
   equazioni: esplora gli stati (etichetta, lato, ultima definizione di
   ogni lettera) raggiungibili nel grafo del flusso, calcolato qui da
   init, final e flow della sezione 2.1, e raccoglie per ogni etichetta ciò
   che arriva lungo un cammino qualsiasi (la soluzione "meet over all
   paths"). Per un'analisi distributiva come RD questa è la soluzione
   minima delle equazioni (teorema di Kam e Ullman, sezione 2.4 del
   libro). Per AE, VB e LV lo stesso, con gli stati (etichetta, lato,
   insieme) esplorati in avanti da init o all'indietro dalle etichette
   finali, uniti (LV) o intersecati (AE, VB) su tutti i cammini: anche
   queste analisi sono distributive. Per RD e RL poi esegue il programma con gli interi di Python dagli ingressi
   piccoli, e controlla che ciò che arriva davvero stia nella risposta.
   A volte la voce porta un'affermazione, vera o sbagliata di un elemento.

3. Il sistema di tipi annotati della Tabella 1.3, \\operatorname{RDT}:
   l'oracolo calcola il giudizio di tutto il programma con le regole
   della tabella, per ricorsione sull'albero (non con le equazioni, né
   con il complemento che il motore usa per restare monotono).

4. Il ripiegamento delle costanti della Tabella 1.6, \\operatorname{CF}:
   l'oracolo legge il programma risposto (un lettore piccolo, scritto
   qui), controlla che abbia le stesse etichette e nessun assegnamento
   con un'espressione chiusa che non sia un numero (la regola [ass_2]
   non si applica più), e lo esegue accanto all'originale da tutti gli
   ingressi di una finestra più larga di quella del motore: devono
   finire negli stessi stati.

5. Constant Propagation, \\operatorname{CP} (sezione 2.3.3): l'oracolo
   calcola la soluzione minima con l'iterazione di Kleene a giro tondo su
   tutti i blocchi (non con una lista di lavoro, e senza il sistema di
   stati del motore), con l'aritmetica astratta scritta qui, e la confronta
   con la risposta; poi esegue il programma e controlla che dove la
   risposta dice un numero ogni esecuzione abbia quel numero.

6. La soluzione MOP di Constant Propagation, \\operatorname{MOP} (sezione
   2.4.2): i programmi hanno espressioni che tengono i valori in un insieme
   finito più spesso (1 - x, x \\cdot y, costanti). L'oracolo non scrive
   equazioni: esplora le terne (etichetta, lato, stato astratto)
   raggiungibili da (init, entrata, \\lambda x.\\top) seguendo il flusso
   e i trasferimenti, e unisce gli stati di ogni punto; se le terne sono
   più di 4096 la MOP non si deve calcolare (il motore deve dire NOT
   PROVED). Poi controlla il Lemma 2.32 (la risposta sta sotto la soluzione
   minima, calcolata a giro tondo con la stessa aritmetica) ed esegue il
   programma: dove la risposta dice un numero, ogni esecuzione ha quel
   numero.

7. L'analisi degli intervalli, \\operatorname{IA} (capitolo 4, sezione
   4.5.2): l'oracolo esegue il programma dagli ingressi piccoli e controlla
   che ogni valore concreto stia nell'intervallo della risposta; poi
   calcola qui la soluzione minima delle stesse equazioni (i test filtrano
   sugli archi) con l'iterazione di Kleene a giro tondo, senza allargamento:
   se converge, la risposta deve starle sopra, e un'affermazione con il suo
   valore esatto deve essere PROVED, una con un estremo spostato FALSE.

BUG: una risposta SOLVED diversa da quella dell'oracolo; PROVED per
un'affermazione falsa; FALSE per una vera; un'esecuzione che vede ciò che
una risposta SOLVED esclude. SUSPECT: un caso ben scritto non deciso.

I file prodotti stanno nella cartella di lavoro data, mai nel repository.
"""

import os
import random
import subprocess
import sys


# --- I sistemi di insiemi ----------------------------------------------------

def rand_set(rng, universe, used=None):
    """Un insieme scritto a caso; i suoi elementi vanno in used."""
    out = sorted(rng.sample(universe, rng.randint(0, min(3, len(universe)))))
    if used is not None:
        used.update(out)
    return out


def tex_set(elements):
    return "\\emptyset" if not elements else "\\{" + ", ".join(elements) + "\\}"


def rand_expr(rng, names, universe, used, depth=0):
    """Un'espressione a caso: (testo, funzione che la valuta in uno stato);
    gli elementi scritti vanno in used."""
    kind = rng.choice(["name", "name", "set", "cup", "cap", "minus"] if depth < 2 else ["name", "set"])
    if kind == "name":
        n = rng.choice(names)
        return n, lambda s, n=n: set(s[n])
    if kind == "set":
        a = rand_set(rng, universe, used)
        return tex_set(a), lambda s, a=a: set(a)
    if kind == "minus":
        t, f = rand_expr(rng, names, universe, used, depth + 1)
        k = rand_set(rng, universe, used)
        return "(" + t + " \\setminus " + tex_set(k) + ")", lambda s, f=f, k=k: f(s) - set(k)
    (t1, f1), (t2, f2) = rand_expr(rng, names, universe, used, depth + 1), rand_expr(rng, names, universe, used, depth + 1)
    op = " \\cup " if kind == "cup" else " \\cap "
    if kind == "cup":
        return "(" + t1 + op + t2 + ")", lambda s, f1=f1, f2=f2: f1(s) | f2(s)
    return "(" + t1 + op + t2 + ")", lambda s, f1=f1, f2=f2: f1(s) & f2(s)


def rand_system(rng):
    """Un sistema a caso: il testo, il segno, i nomi, l'universo, la soluzione."""
    greatest = rng.random() < 0.3
    names = ["X_{%d}" % i for i in range(rng.randint(1, 4))]
    universe = sorted(rng.sample(["a", "b", "c", "(x, 1)", "(y, ?)", "u + v"], rng.randint(2, 5)))
    constraints, equations, used = [], set(), set()
    for n in names:
        if rng.random() < 0.5:
            t, f = rand_expr(rng, names, universe, used)
            constraints.append((n, "eq", None, t, f))
            equations.add(n)
    for _ in range(rng.randint(1, 4)):
        free = [n for n in names if n not in equations]
        if not free:
            break
        n = rng.choice(free)
        t, f = rand_expr(rng, names, universe, used)
        guard = None
        if not greatest and rng.random() < 0.3:
            guard = (rand_set(rng, universe)[:1] or [universe[0]], rng.choice(names))
            used.update(guard[0])
        constraints.append((n, "le" if greatest else "ge", guard, t, f))
    # L'universo dei gfp: gli elementi scritti nel sistema (sezione 5.30).
    texts = []
    for (n, kind, guard, t, f) in constraints:
        g = ""
        if guard:
            g = tex_set(guard[0]) + " \\subseteq " + guard[1] + " \\implies "
        if kind == "eq":
            texts.append(g + n + " = " + t)
        elif kind == "ge":
            texts.append(g + t + " \\subseteq " + n)
        else:
            texts.append(n + " \\subseteq " + t)
    text = "\\operatorname{%s}\\left(%s\\right)" % ("gfp" if greatest else "lfp", ",\\ ".join(texts))
    written = sorted(used)
    return text, greatest, names, written, constraints


def kleene(greatest, names, written, constraints):
    """F^{n}(\\bot), o F^{n}(\\top), fino a che non cambia."""
    s = {n: (set(written) if greatest else set()) for n in names}
    while True:
        new = {}
        for n in names:
            mine = [c for c in constraints if c[0] == n]
            if greatest:
                v = set(written)
                for (_, kind, guard, t, f) in mine:
                    v &= f(s)
            else:
                v = set()
                for (_, kind, guard, t, f) in mine:
                    if guard is None or set(guard[0]) <= s[guard[1]]:
                        v |= f(s)
            new[n] = v
        if new == s:
            return s
        s = new


# --- I programmi etichettati -------------------------------------------------

LETTERS = ["x", "y", "z"]


class Gen:
    def __init__(self, rng):
        self.rng, self.label = rng, 0

    def next(self):
        self.label += 1
        return self.label

    def expr(self):
        r = self.rng
        a, b = r.choice(LETTERS), r.choice(LETTERS)
        return r.choice([("%s + 1" % a, lambda s, a=a: s[a] + 1), ("%s - %s" % (a, b), lambda s, a=a, b=b: s[a] - s[b]),
                         (str(r.randint(0, 3)), lambda s, k=None: 0), ("2 %s" % a, lambda s, a=a: 2 * s[a])])

    def test(self):
        r = self.rng
        a = r.choice(LETTERS)
        k = r.randint(-1, 2)
        return "%s > %d" % (a, k), lambda s, a=a, k=k: s[a] > k

    def stmt(self, depth):
        r = self.rng
        kinds = ["assign", "assign", "assign", "skip"] + (["if", "while", "seq"] if depth < 3 else [])
        kind = r.choice(kinds)
        if kind == "seq":
            first = self.stmt(depth + 1)
            return ("seq", first, self.stmt(depth + 1))
        if kind == "assign":
            x = r.choice(LETTERS)
            text, f = self.expr()
            if text.isdigit():
                f = lambda s, k=int(text): k
            return ("assign", self.next(), x, text, f)
        if kind == "skip":
            return ("skip", self.next())
        label = self.next()
        text, f = self.test()
        if kind == "if":
            return ("if", label, text, f, self.stmt(depth + 1), self.stmt(depth + 1))
        return ("while", label, text, f, self.stmt(depth + 1))


def tex(s):
    k = s[0]
    if k == "seq":
        return tex(s[1]) + ";\\ " + tex(s[2])
    if k == "assign":
        return "[%s := %s]^{%d}" % (s[2], s[3], s[1])
    if k == "skip":
        return "[\\mathbf{skip}]^{%d}" % s[1]
    if k == "if":
        return "\\mathbf{if}\\ [%s]^{%d}\\ \\mathbf{then}\\ %s\\ \\mathbf{else}\\ %s\\ \\mathbf{fi}" % (s[2], s[1], tex(s[4]), tex(s[5]))
    return "\\mathbf{while}\\ [%s]^{%d}\\ \\mathbf{do}\\ %s\\ \\mathbf{od}" % (s[2], s[1], tex(s[4]))


def init(s):
    return init(s[1]) if s[0] == "seq" else s[1]


def final(s):
    if s[0] == "seq":
        return final(s[2])
    if s[0] == "if":
        return final(s[4]) | final(s[5])
    return {s[1]}


def flow(s):
    k = s[0]
    if k == "seq":
        return flow(s[1]) | flow(s[2]) | {(l, init(s[2])) for l in final(s[1])}
    if k == "if":
        return flow(s[4]) | flow(s[5]) | {(s[1], init(s[4])), (s[1], init(s[5]))}
    if k == "while":
        return flow(s[4]) | {(s[1], init(s[4]))} | {(l, s[1]) for l in final(s[4])}
    return set()


def blocks(s, out):
    if s[0] == "seq":
        blocks(s[1], out)
        blocks(s[2], out)
        return out
    out[s[1]] = s
    for child in s[4:] if s[0] in ("if", "while") else []:
        blocks(child, out)
    return out


def used_letters(s):
    out = set()
    for b in blocks(s, {}).values():
        if b[0] == "assign":
            out.add(b[2])
            out |= {c for c in b[3] if c in LETTERS}
        elif b[0] in ("if", "while"):
            out |= {c for c in b[2] if c in LETTERS}
    return [c for c in LETTERS if c in out]


def element(analysis, x, label):
    if analysis == "RD":
        return "(%s, %s)" % (x, label if label else "?")
    return str(label) if label else "?_{%s}" % x


def mop(s, analysis):
    """Ciò che arriva all'entrata e all'uscita di ogni blocco lungo un
    cammino qualsiasi del grafo del flusso (vedi in testa)."""
    bl, fl, variables = blocks(s, {}), flow(s), used_letters(s)
    start = (init(s), 0, tuple(0 for _ in variables))
    seen, todo, table = {start}, [start], {}
    while todo:
        label, side, defs = todo.pop()
        table.setdefault((label, side), set()).update(element(analysis, x, d) for x, d in zip(variables, defs))
        if side == 0:
            b = bl[label]
            nd = defs
            if b[0] == "assign":
                nd = tuple(label if x == b[2] else d for x, d in zip(variables, defs))
            nxt = [(label, 1, nd)]
        else:
            nxt = [(m, 0, defs) for (l, m) in fl if l == label]
        for st in nxt:
            if st not in seen:
                seen.add(st)
                todo.append(st)
    return table


def expr_aexp(text):
    """AExp di un'espressione del generatore, scritta come la scrive il
    motore: i prodotti con \\cdot; un numero o una lettera sono banali."""
    if text.isdigit() or text in LETTERS:
        return set()
    if text.startswith("2 "):
        return {"2 \\cdot " + text[2:]}
    return {text}


def letters_of(text):
    return {c for c in text if c in LETTERS}


def mop2(s, analysis):
    """AE, VB, LV per cammini: in avanti da init, all'indietro dalle
    etichette finali, con l'insieme che si trasforma lungo il cammino."""
    bl, fl = blocks(s, {}), flow(s)
    backward, must = analysis in ("VB", "LV"), analysis in ("AE", "VB")

    def effect(b, S):
        if b[0] == "assign":
            x, gen, fv = b[2], expr_aexp(b[3]), letters_of(b[3])
            if analysis == "LV":
                return (S - {x}) | fv
            S = {e for e in S if x not in letters_of(e)}
            return S | ({e for e in gen if x not in letters_of(e)} if analysis == "AE" else gen)
        if b[0] == "skip":
            return S
        return S | letters_of(b[2]) if analysis == "LV" else S
    starts = [(f, 1, frozenset()) for f in final(s)] if backward else [(init(s), 0, frozenset())]
    seen, todo, table = set(starts), list(starts), {}
    while todo:
        label, side, S = todo.pop()
        key = (label, side)
        table[key] = (table[key] & S if must else table[key] | S) if key in table else set(S)
        if side == (1 if backward else 0):
            nxt = [(label, 1 - side, frozenset(effect(bl[label], set(S))))]
        elif backward:
            nxt = [(l, 1, S) for (l, m) in fl if m == label]
        else:
            nxt = [(m, 0, S) for (l, m) in fl if l == label]
        for st in nxt:
            if st not in seen:
                seen.add(st)
                todo.append(st)
    return table


def run(s, state, analysis, variables, budget, visit):
    """Esegue s; visit(etichetta, lato, elementi) per ogni blocco."""
    defs = {x: 0 for x in variables}

    def ex(t):
        nonlocal budget
        k = t[0]
        if k == "seq":
            ex(t[1])
            ex(t[2])
            return
        budget -= 1
        if budget < 0:
            raise StopIteration
        seen = lambda: {element(analysis, x, defs[x]) for x in variables}
        if k in ("assign", "skip"):
            visit(t[1], 0, seen())
            if k == "assign":
                state[t[2]] = t[4](state)
                defs[t[2]] = t[1]
            visit(t[1], 1, seen())
            return
        while True:
            visit(t[1], 0, seen())
            h = t[3](state)
            visit(t[1], 1, seen())
            if k == "if":
                ex(t[4] if h else t[5])
                return
            if not h:
                return
            ex(t[4])
            budget -= 1
            if budget < 0:
                raise StopIteration
    try:
        ex(s)
    except StopIteration:
        return False
    return True


def types(s):
    """Il giudizio migliore della Tabella 1.3: (X, RD) per ricorsione."""
    k = s[0]
    if k == "assign":
        return {s[2]}, {"(%s, %d)" % (s[2], s[1])}
    if k == "skip":
        return set(), set()
    if k == "seq":
        x1, r1 = types(s[1])
        x2, r2 = types(s[2])
        return x1 | x2, {e for e in r1 if e[1] not in x2} | r2
    if k == "if":
        x1, r1 = types(s[4])
        x2, r2 = types(s[5])
        return x1 & x2, r1 | r2
    return set(), types(s[4])[1]


def read_program(text):
    """Il programma risposto dal ripiegamento: le etichette e, per ogni
    assegnamento, la lettera e il valore come funzione dello stato."""
    toks, i = [], 0
    while i < len(text):
        c = text[i]
        if text.startswith("\\cdot", i):
            toks.append("*")
            i += 5
        elif text.startswith("\\mathbf{", i):
            j = text.index("}", i)
            toks.append(text[i:j + 1])
            i = j + 1
        elif text.startswith("\\ ", i) or c == " ":
            i += 2 if c == "\\" else 1
        elif c.isdigit():
            j = i
            while j < len(text) and text[j].isdigit():
                j += 1
            toks.append(int(text[i:j]))
            i = j
        else:
            toks.append(":=" if text.startswith(":=", i) else c)
            i += 2 if text.startswith(":=", i) else 1
    pos = [0]

    def peek():
        return toks[pos[0]] if pos[0] < len(toks) else None

    def take(want=None):
        t = toks[pos[0]]
        if want is not None and t != want:
            raise ValueError("expected %s, found %s" % (want, t))
        pos[0] += 1
        return t

    def atom():
        t = peek()
        if t == "(":
            take()
            v = expr()
            take(")")
            return v
        if t == "-":
            take()
            v = atom()
            return lambda s, v=v: -v(s)
        if isinstance(t, int):
            take()
            return lambda s, t=t: t
        take()
        return lambda s, t=t: s[t]

    def product():
        v = atom()
        while peek() == "*" or (peek() not in (None, "+", "-", ")", "]", ";", ">", "<") and not str(peek()).startswith("\\")):
            if peek() == "*":
                take()
            w = atom()
            v = lambda s, v=v, w=w: v(s) * w(s)
        return v

    def expr():
        v = product()
        while peek() in ("+", "-"):
            op = take()
            w = product()
            v = (lambda s, v=v, w=w: v(s) + w(s)) if op == "+" else (lambda s, v=v, w=w: v(s) - w(s))
        return v

    def label():
        take("^")
        take("{")
        n = take()
        take("}")
        return n

    closed_text = []

    def simple():
        t = peek()
        if t == "[":
            take()
            if peek() == "\\mathbf{skip}":
                take()
                take("]")
                return ("skip", label())
            x = take()
            take(":=")
            start = pos[0]
            v = expr()
            closed_text.append([str(u) for u in toks[start:pos[0]]])
            take("]")
            return ("assign", label(), x, "", v)
        if t == "(":
            take()
            st = stmt()
            take(")")
            return st
        word = take()
        take("[")
        c1 = expr()
        rel = take()
        c2 = expr()
        take("]")
        l = label()
        test = (lambda s, a=c1, b=c2: a(s) > b(s)) if rel == ">" else (lambda s, a=c1, b=c2: a(s) < b(s))
        if word == "\\mathbf{if}":
            take("\\mathbf{then}")
            a = stmt()
            take("\\mathbf{else}")
            b = stmt()
            take("\\mathbf{fi}")
            return ("if", l, "", test, a, b)
        take("\\mathbf{do}")
        body = stmt()
        take("\\mathbf{od}")
        return ("while", l, "", test, body)

    def stmt():
        st = simple()
        while peek() == ";":
            take()
            st = ("seq", st, simple())
        return st
    prog = stmt()
    if peek() is not None:
        raise ValueError("text after the program")
    closed = [t for t in closed_text if not any(isinstance(u, str) and u.isalpha() for u in t) and len(t) > 1 and t != ["-", t[-1]]]
    return prog, closed


def run_final(s, state, budget):
    """Esegue s e ritorna lo stato finale, o None se i passi finiscono."""
    return state if run(s, state, "RD", [], budget, lambda *a: None) else None


TOP = "T"


def cp_value(text, state):
    """A_CP di un'espressione del generatore in uno stato astratto."""
    if text.isdigit():
        return int(text)
    if text in LETTERS:
        return state[text]
    if text.startswith("2 "):
        v = state[text[2:]]
        return TOP if v == TOP else 2 * v
    a, op, b = text.split(" ")
    u, w = cp_value(a, state), cp_value(b, state)
    if TOP in (u, w):
        return TOP
    return u + w if op == "+" else u - w


def cp_join(a, b):
    if a is None:
        return b
    if b is None:
        return a
    return {x: (a[x] if a[x] == b[x] else TOP) for x in a}


def cp_mfp(s):
    """La soluzione minima di Constant Propagation, a giro tondo."""
    bl, fl, variables = blocks(s, {}), flow(s), used_letters(s)
    entry = {l: None for l in bl}
    exit_ = {l: None for l in bl}
    changed = True
    while changed:
        changed = False
        for l in sorted(bl):
            new = {x: TOP for x in variables} if l == init(s) else None
            for (a, b) in fl:
                if b == l:
                    new = cp_join(new, exit_[a])
            out = new
            if new is not None and bl[l][0] == "assign":
                out = dict(new)
                out[bl[l][2]] = cp_value(bl[l][3], new)
            if new != entry[l] or out != exit_[l]:
                entry[l], exit_[l], changed = new, out, True
    return entry, exit_


def read_states(text):
    """Una risposta CP: per ogni nome, None (\\bot) o le lettere con i valori."""
    table = {}
    for part in split_top(text, " \\land "):
        name, _, value = part.partition(" = ")
        value = value.strip()
        if value == "\\bot":
            table[name.strip()] = None
            continue
        st = {}
        for pair in split_top(value[2:-2], ", "):
            x, _, v = pair.partition(" \\mapsto ")
            st[x.strip()] = TOP if v.strip() == "\\top" else int(v)
        table[name.strip()] = st
    return table


# --- La soluzione MOP ------------------------------------------------------------

class GenMop(Gen):
    """Programmi per la MOP: espressioni che spesso restano in un insieme
    finito di valori."""

    def expr(self):
        r = self.rng
        a, b = r.choice(LETTERS), r.choice(LETTERS)
        return r.choice([("1 - %s" % a, lambda s, a=a: 1 - s[a]), ("%s \\cdot %s" % (a, b), lambda s, a=a, b=b: s[a] * s[b]),
                         ("%s - %s" % (a, b), lambda s, a=a, b=b: s[a] - s[b]), (str(r.randint(0, 3)), None),
                         (str(r.randint(0, 3)), None), ("%s + 1" % a, lambda s, a=a: s[a] + 1)])


def mop_value(text, st):
    """L'aritmetica astratta di un'espressione di GenMop: un operando T dà T."""
    if text.isdigit():
        return int(text)
    a, op, b = text.split(" ")
    u = int(a) if a.isdigit() else st[a]
    w = int(b) if b.isdigit() else st[b]
    if TOP in (u, w):
        return TOP
    return u + w if op == "+" else u - w if op == "-" else u * w


def mop_paths(s, cap):
    """Le terne (etichetta, lato, stato) raggiungibili, e l'unione degli
    stati di ogni punto; None se le terne sono più di cap."""
    bl, fl, variables = blocks(s, {}), flow(s), used_letters(s)
    start = (init(s), 0, tuple(TOP for _ in variables))
    seen, todo = {start}, [start]
    while todo:
        label, side, st = todo.pop()
        if side == 0:
            b = bl[label]
            nst = st
            if b[0] == "assign":
                d = dict(zip(variables, st))
                d[b[2]] = mop_value(b[3], d)
                nst = tuple(d[x] for x in variables)
            nxt = [(label, 1, nst)]
        else:
            nxt = [(m, 0, st) for (l, m) in fl if l == label]
        for t in nxt:
            if t not in seen:
                seen.add(t)
                if len(seen) > cap:
                    return None, len(seen)
                todo.append(t)
    table = {}
    for (label, side, st) in seen:
        d = dict(zip(variables, st))
        table[(label, side)] = cp_join(table.get((label, side)), d)
    return table, len(seen)


def mfp_states(s):
    """La soluzione minima con la stessa aritmetica, a giro tondo."""
    bl, fl, variables = blocks(s, {}), flow(s), used_letters(s)
    entry = {l: None for l in bl}
    exit_ = {l: None for l in bl}
    changed = True
    while changed:
        changed = False
        for l in sorted(bl):
            new = {x: TOP for x in variables} if l == init(s) else None
            for (a, b) in fl:
                if b == l:
                    new = cp_join(new, exit_[a])
            out = new
            if new is not None and bl[l][0] == "assign":
                out = dict(new)
                out[bl[l][2]] = mop_value(bl[l][3], new)
            if new != entry[l] or out != exit_[l]:
                entry[l], exit_[l], changed = new, out, True
    return entry, exit_


def below(a, b):
    """a sta sotto b nell'ordine degli stati (None è \\bot)."""
    if a is None:
        return True
    if b is None:
        return False
    return all(b[x] == TOP or a[x] == b[x] for x in a)


def run_states(s, state, budget, visit):
    """Esegue s con gli interi; visit(etichetta, lato, stato) a ogni blocco."""
    def ex(t):
        nonlocal budget
        k = t[0]
        if k == "seq":
            ex(t[1])
            ex(t[2])
            return
        budget -= 1
        if budget < 0:
            raise StopIteration
        visit(t[1], 0, dict(state))
        if k in ("assign", "skip"):
            if k == "assign":
                state[t[2]] = int(t[3]) if t[4] is None else t[4](state)
                # Un prodotto ripetuto in un ciclo fa interi di migliaia di
                # cifre, e il conto non finisce: ci si ferma, come senza passi.
                if abs(state[t[2]]) > 10 ** 40:
                    raise StopIteration
            visit(t[1], 1, dict(state))
            return
        h = t[3](state)
        visit(t[1], 1, dict(state))
        if k == "if":
            ex(t[4] if h else t[5])
            return
        while h:
            ex(t[4])
            budget -= 1
            if budget < 0:
                raise StopIteration
            visit(t[1], 0, dict(state))
            h = t[3](state)
            visit(t[1], 1, dict(state))
    try:
        ex(s)
    except StopIteration:
        return False
    return True


# --- L'analisi degli intervalli (famiglia 7) ----------------------------------

INF = float("inf")


def iv_join(a, b):
    if a is None:
        return b
    if b is None:
        return a
    return (min(a[0], b[0]), max(a[1], b[1]))


def iv_meet(a, b):
    if a is None or b is None:
        return None
    lo, hi = max(a[0], b[0]), min(a[1], b[1])
    return (lo, hi) if lo <= hi else None


def iv_expr(text, state):
    """L'aritmetica degli intervalli sulle espressioni di Gen."""
    parts = text.split()
    if text.isdigit():
        return (int(text), int(text))
    if len(parts) == 3 and parts[1] == "+":
        a = state[parts[0]]
        return None if a is None else (a[0] + 1, a[1] + 1)
    if len(parts) == 3 and parts[1] == "-":
        a, b = state[parts[0]], state[parts[2]]
        return None if a is None or b is None else (a[0] - b[1], a[1] - b[0])
    a = state[parts[1]]
    return None if a is None else (2 * a[0], 2 * a[1])


def iv_filter(test, truth, state):
    """Il filtro del test "a > k" sull'arco vero (truth) o falso."""
    a, k = test.split(" > ")[0], int(test.split(" > ")[1])
    out = dict(state)
    out[a] = iv_meet(state[a], (k + 1, INF) if truth else (-INF, k))
    return out


def iv_kleene(s, rounds=300):
    """La soluzione minima delle equazioni a giro tondo, o None se non si
    ferma entro rounds giri."""
    nodes = {}
    blocks(s, nodes)
    stmt = {}

    def collect(t):
        if t[0] == "seq":
            collect(t[1])
            collect(t[2])
            return
        stmt[t[1]] = t
        if t[0] == "if":
            collect(t[4])
            collect(t[5])
        if t[0] == "while":
            collect(t[4])
    collect(s)
    edges = flow(s)
    start = init(s)
    entry = {l: {x: None for x in LETTERS} for l in stmt}
    exit_ = {l: {x: None for x in LETTERS} for l in stmt}
    for _ in range(rounds):
        changed = False
        for l in sorted(stmt):
            new = {x: ((-INF, INF) if l == start else None) for x in LETTERS}
            for (a, b) in edges:
                if b != l:
                    continue
                t = stmt[a]
                came = exit_[a]
                if t[0] in ("if", "while"):
                    came = iv_filter(t[2], init(t[4]) == l, came)
                new = {x: iv_join(new[x], came[x]) for x in LETTERS}
            out = dict(new)
            t = stmt[l]
            if t[0] == "assign":
                out[t[2]] = iv_expr(t[3], new)
            if new != entry[l] or out != exit_[l]:
                changed = True
            entry[l], exit_[l] = new, out
        if not changed:
            return entry, exit_
    return None


def iv_text(a):
    if a is None:
        return "\\bot"
    end = lambda v, plus: ("+\\infty" if plus else "-\\infty") if v in (INF, -INF) else str(int(v))
    return "[%s, %s]" % (end(a[0], False), end(a[1], True))


def iv_read(text):
    """La risposta: \\operatorname{IA}_{side}(l)(x) \\sqsubseteq I, unite da \\land."""
    table = {}
    for part in split_top(text, " \\land "):
        name, value = part.split(" \\sqsubseteq ")
        value = value.strip()
        if value == "\\bot":
            table[name.strip()] = None
            continue
        lo, hi = [v.strip() for v in value[1:-1].split(",")]
        table[name.strip()] = (-INF if "infty" in lo else int(lo), INF if "infty" in hi else int(hi))
    return table


def interval_family(program, rng, count, work):
    bugs = suspects = 0
    items, programs = [], []
    for _ in range(count):
        g = Gen(rng)
        st = g.stmt(0)
        if g.label < 2:
            st = ("seq", st, g.stmt(2))
        programs.append(st)
        items.append("\\forall x, y, z \\in \\mathbb{Z}\\ \\operatorname{IA}\\left(%s\\right)" % tex(st))
    claims, claimed = [], []
    lines = decide(program, os.path.join(work, "intervals.tex"), items, True)
    for i, (line, st) in enumerate(zip(lines, programs)):
        if not used_letters(st) and line.startswith("UNSUPPORTED"):
            continue
        if not line.startswith("SOLVED"):
            print("SUSPECT IA %d: %s\n  %s" % (i + 1, line[:200], items[i]))
            suspects += 1
            continue
        got = iv_read(line[len("SOLVED: $"):line.index("$ (")])
        wrong = []
        # Il motore analizza le lettere di FV(S*): le altre non hanno nomi.
        used = sorted(used_letters(st))

        def visit(label, side, conc):
            for x in used:
                bound = got.get("\\operatorname{IA}_{%s}(%d)(%s)" % ("exit" if side else "entry", label, x), "missing")
                if bound == "missing" or bound is None or not bound[0] <= conc[x] <= bound[1]:
                    wrong.append((label, side, x, conc[x], bound))
        for vals in [(a, b, c) for a in range(-2, 3) for b in range(-2, 3) for c in range(-2, 3)]:
            run_states(st, dict(zip(LETTERS, vals)), 2000, visit)
            if wrong:
                break
        if wrong:
            print("BUG IA %d: a run reaches %s, outside the answer\n  %s" % (i + 1, wrong[0], items[i]))
            bugs += 1
            continue
        least = iv_kleene(st)
        if least is None:
            continue
        for side, table in ((0, least[0]), (1, least[1])):
            for l in table:
                for x in used:
                    name = "\\operatorname{IA}_{%s}(%d)(%s)" % ("exit" if side else "entry", l, x)
                    if iv_meet(table[l][x], (-INF, INF)) is not None and (got.get(name) is None or iv_join(got[name], table[l][x]) != got[name]):
                        print("BUG IA %d: %s is %s in the least solution, the answer says %s\n  %s" % (i + 1, name, table[l][x], got.get(name), items[i]))
                        bugs += 1
        side = rng.randrange(2)
        l = rng.choice(sorted(least[side]))
        x = rng.choice(used)
        exact = least[side][l][x]
        name = "\\operatorname{IA}_{%s}(%d)(%s)" % ("exit" if side else "entry", l, x)
        claims.append(items[i] + " \\models " + name + " = " + iv_text(exact))
        claimed.append(True)
        if exact is not None and exact[1] != INF:
            claims.append(items[i] + " \\models " + name + " = " + iv_text((exact[0], exact[1] + 1)))
            claimed.append(False)
    lines = decide(program, os.path.join(work, "interval_claims.tex"), claims, True)
    for line, item, truth in zip(lines, claims, claimed):
        if truth and not line.startswith("PROVED"):
            print(("BUG" if line.startswith("FALSE") else "SUSPECT") + " IA claim: %s\n  %s" % (line[:200], item))
            bugs += line.startswith("FALSE")
            suspects += not line.startswith("FALSE")
        if not truth and not line.startswith("FALSE"):
            print(("BUG" if line.startswith("PROVED") else "SUSPECT") + " IA claim: %s\n  %s" % (line[:200], item))
            bugs += line.startswith("PROVED")
            suspects += not line.startswith("PROVED")
    return bugs, suspects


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


def read_table(text):
    table = {}
    for part in split_top(text, " \\land "):
        name, _, value = part.partition(" = ")
        value = value.strip()
        if value == "\\emptyset":
            table[name.strip()] = set()
        else:
            inner = value[2:-2]
            table[name.strip()] = {e.strip() for e in split_top(inner, ", ")} if inner.strip() else set()
    return table


# --- Il programma sotto prova --------------------------------------------------

def decide(program, path, items, cs):
    with open(path, "w") as f:
        f.write("\\begin{enumerate}\n")
        for it in items:
            f.write("\\item $\\displaystyle %s$\n" % it)
        f.write("\\end{enumerate}\n")
    args = [program] + (["--cs"] if cs else []) + [path]
    out = subprocess.run(args, capture_output=True, text=True, timeout=600).stdout
    lines = [l.strip() for l in out.splitlines() if l[:4].strip().rstrip(".").isdigit()]
    return [l.split(". ", 1)[1] if ". " in l else l for l in lines]


def main():
    if len(sys.argv) != 5:
        print(__doc__)
        sys.exit(2)
    program, seed, count, work = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
    os.makedirs(work, exist_ok=True)
    rng = random.Random(seed)
    bugs = suspects = 0

    # 1. I sistemi.
    items, expected = [], []
    for _ in range(count // 2):
        text, greatest, names, written, constraints = rand_system(rng)
        sol = kleene(greatest, names, written, constraints)
        # Un nome che il sistema non scrive non è un suo insieme.
        names = [n for n in names if n in text]
        mode = rng.choice(["ask", "true", "false"])
        name = rng.choice(names)
        claim = name + " = " + tex_set(sorted(sol[name]))
        if mode == "false":
            others = [e for e in written if e not in sol[name]] + sorted(sol[name])
            if not others:
                mode = "true"
            else:
                e = others[0]
                claim = name + " = " + tex_set(sorted(sol[name] ^ {e}))
        items.append(text if mode == "ask" else text + " \\models " + claim)
        expected.append((mode, sol, names))
    lines = decide(program, os.path.join(work, "systems.tex"), items, False)
    for i, (line, (mode, sol, names)) in enumerate(zip(lines, expected)):
        if mode == "ask":
            if not line.startswith("SOLVED"):
                print("SUSPECT system %d: %s\n  %s" % (i + 1, line[:200], items[i]))
                suspects += 1
                continue
            got = read_table(line.split("certificate checked: ", 1)[1])
            want = {n: sol[n] for n in names}
            if got != want:
                print("BUG system %d: solved %s, oracle %s\n  %s" % (i + 1, got, want, items[i]))
                bugs += 1
        else:
            want = "PROVED" if mode == "true" else "FALSE"
            other = "FALSE" if mode == "true" else "PROVED"
            if line.startswith(other):
                print("BUG system %d: %s where the oracle says %s\n  %s" % (i + 1, line[:120], want, items[i]))
                bugs += 1
            elif not line.startswith(want):
                print("SUSPECT system %d: %s\n  %s" % (i + 1, line[:200], items[i]))
                suspects += 1

    # 2. I programmi.
    items, expected = [], []
    for _ in range(count - count // 2):
        g = Gen(rng)
        s = g.stmt(0)
        if g.label < 2:
            s = ("seq", s, g.stmt(2))
        analysis = rng.choice(["RD", "RL", "AE", "VB", "LV"])
        table = mop(s, analysis) if analysis in ("RD", "RL") else mop2(s, analysis)
        variables = used_letters(s)
        item = "\\forall x, y, z \\in \\mathbb{Z}\\ \\operatorname{%s}\\left(%s\\right)" % (analysis, tex(s))
        mode = rng.choice(["ask", "ask", "true", "false"])
        pool = sorted(set().union(*table.values())) if table else []
        labels = sorted(blocks(s, {}))
        l = rng.choice(labels)
        name = "\\operatorname{%s}_{entry}(%d)" % (analysis, l)
        have = table.get((l, 0), set())
        claim = name + " = " + tex_set(sorted(have))
        if mode == "false":
            if analysis in ("RD", "RL"):
                extra = element(analysis, rng.choice(variables or ["x"]), rng.choice(labels + [0]))
            elif pool:
                extra = rng.choice(pool)
            else:
                mode, extra = "true", None
            if extra is not None:
                claim = name + " = " + tex_set(sorted(have ^ {extra}))
        items.append(item if mode == "ask" else item + " \\models " + claim)
        expected.append((mode, s, analysis, table, variables, labels))
    lines = decide(program, os.path.join(work, "programs.tex"), items, True)
    for i, (line, (mode, s, analysis, table, variables, labels)) in enumerate(zip(lines, expected)):
        if mode == "ask":
            if not line.startswith("SOLVED"):
                print("SUSPECT program %d: %s\n  %s" % (i + 1, line[:200], items[i]))
                suspects += 1
                continue
            got = read_table(line[len("SOLVED: $"):line.index("$ (")])
            want = {}
            for l in labels:
                for side, word in ((0, "entry"), (1, "exit")):
                    want["\\operatorname{%s}_{%s}(%d)" % (analysis, word, l)] = table.get((l, side), set())
            if got != want:
                print("BUG program %d: solved table differs from the paths\n  %s" % (i + 1, items[i]))
                bugs += 1
                continue
            if analysis not in ("RD", "RL"):
                continue
            # Le esecuzioni vere.
            wrong = []

            def visit(label, side, seen):
                word = "exit" if side else "entry"
                if not seen <= got["\\operatorname{%s}_{%s}(%d)" % (analysis, word, label)]:
                    wrong.append((label, side))
            for vals in [(a, b, c) for a in range(-2, 3) for b in range(-2, 3) for c in range(-2, 3)]:
                run(s, dict(zip(LETTERS, vals)), analysis, variables, 2000, visit)
            if wrong:
                print("BUG program %d: a run reaches what the solved table excludes at %s\n  %s" % (i + 1, wrong[0], items[i]))
                bugs += 1
        else:
            want = "PROVED" if mode == "true" else "FALSE"
            other = "FALSE" if mode == "true" else "PROVED"
            if line.startswith(other):
                print("BUG program %d: %s where the oracle says %s\n  %s" % (i + 1, line[:120], want, items[i]))
                bugs += 1
            elif not line.startswith(want):
                print("SUSPECT program %d: %s\n  %s" % (i + 1, line[:200], items[i]))
                suspects += 1
    # 5. Constant Propagation.
    items, expected = [], []
    for _ in range(max(1, count // 4)):
        g = Gen(rng)
        st = g.stmt(0)
        if g.label < 2:
            st = ("seq", st, g.stmt(2))
        items.append("\\forall x, y, z \\in \\mathbb{Z}\\ \\operatorname{CP}\\left(%s\\right)" % tex(st))
        expected.append(st)
    lines = decide(program, os.path.join(work, "constants.tex"), items, True)
    for i, (line, st) in enumerate(zip(lines, expected)):
        if not used_letters(st) and line.startswith("UNSUPPORTED"):
            continue
        if not line.startswith("SOLVED"):
            print("SUSPECT CP %d: %s\n  %s" % (i + 1, line[:200], items[i]))
            suspects += 1
            continue
        got = read_states(line[len("SOLVED: $"):line.index("$ (")])
        entry, exit_ = cp_mfp(st)
        want = {}
        for l in entry:
            want["\\operatorname{CP}_{entry}(%d)" % l] = entry[l]
            want["\\operatorname{CP}_{exit}(%d)" % l] = exit_[l]
        if got != want:
            print("BUG CP %d: solved %s, round robin %s\n  %s" % (i + 1, got, want, items[i]))
            bugs += 1

    # 6. La soluzione MOP di Constant Propagation.
    items, expected = [], []
    for _ in range(max(1, count // 4)):
        g = GenMop(rng)
        st = g.stmt(0)
        if g.label < 2:
            st = ("seq", st, g.stmt(2))
        items.append("\\forall x, y, z \\in \\mathbb{Z}\\ \\operatorname{MOP}\\left(%s\\right)" % tex(st))
        expected.append(st)
    lines = decide(program, os.path.join(work, "paths.tex"), items, True)
    for i, (line, st) in enumerate(zip(lines, expected)):
        if not used_letters(st):
            continue
        table, size = mop_paths(st, 20000)
        if table is None or size > 4096:
            if line.startswith("SOLVED"):
                print("BUG MOP %d: solved, but the states along the paths are %s\n  %s" % (i + 1, "more than 20000" if table is None else size, items[i]))
                bugs += 1
            elif not line.startswith("NOT PROVED"):
                print("SUSPECT MOP %d: %s\n  %s" % (i + 1, line[:200], items[i]))
                suspects += 1
            continue
        if not line.startswith("SOLVED"):
            print("SUSPECT MOP %d: %d states along the paths, but %s\n  %s" % (i + 1, size, line[:200], items[i]))
            suspects += 1
            continue
        got = read_states(line[len("SOLVED: $"):line.index("$ (")])
        want = {}
        for l in blocks(st, {}):
            for side, word in ((0, "entry"), (1, "exit")):
                want["\\operatorname{MOP}_{%s}(%d)" % (word, l)] = table.get((l, side))
        if got != want:
            print("BUG MOP %d: solved %s, paths %s\n  %s" % (i + 1, got, want, items[i]))
            bugs += 1
            continue
        entry, exit_ = mfp_states(st)
        if not all(below(table.get((l, 0)), entry[l]) and below(table.get((l, 1)), exit_[l]) for l in entry):
            print("BUG MOP %d: the answer is not below the least solution (Lemma 2.32)\n  %s" % (i + 1, items[i]))
            bugs += 1
            continue
        wrong = []

        def visit(label, side, conc):
            want_here = table.get((label, side))
            if want_here is None or any(want_here[x] != TOP and want_here[x] != conc[x] for x in want_here):
                wrong.append((label, side, conc))
        for vals in [(a, b, c) for a in range(-2, 3) for b in range(-2, 3) for c in range(-2, 3)]:
            run_states(st, dict(zip(LETTERS, vals)), 2000, visit)
            if wrong:
                break
        if wrong:
            print("BUG MOP %d: a run reaches %s, which the answer contradicts\n  %s" % (i + 1, wrong[0], items[i]))
            bugs += 1

    # 3. e 4. I tipi della Tabella 1.3 e il ripiegamento delle costanti.
    items, expected = [], []
    for _ in range(max(1, count // 4)):
        g = Gen(rng)
        s = g.stmt(0)
        if g.label < 2:
            s = ("seq", s, g.stmt(2))
        kind = rng.choice(["RDT", "CF"])
        items.append("\\forall x, y, z \\in \\mathbb{Z}\\ \\operatorname{%s}\\left(%s\\right)" % (kind, tex(s)))
        expected.append((kind, s, g.label))
    lines = decide(program, os.path.join(work, "transforms.tex"), items, True)
    for i, (line, (kind, s, labels)) in enumerate(zip(lines, expected)):
        if not line.startswith("SOLVED"):
            print("SUSPECT %s %d: %s\n  %s" % (kind, i + 1, line[:200], items[i]))
            suspects += 1
            continue
        answer = line[len("SOLVED: $"):line.index("$ (")]
        if kind == "RDT":
            x, rd = types(s)
            root = "(1)" if labels == 1 else "(1, %d)" % labels
            want = {"\\operatorname{X}" + root: x, "\\operatorname{RD}" + root: rd}
            if read_table(answer) != want:
                print("BUG RDT %d: solved %s, rules %s\n  %s" % (i + 1, read_table(answer), want, items[i]))
                bugs += 1
            continue
        try:
            folded, closed = read_program(answer)
        except (ValueError, IndexError, KeyError) as error:
            print("SUSPECT CF %d: the folded program is not read here (%s)\n  %s" % (i + 1, error, answer))
            suspects += 1
            continue
        if sorted(blocks(folded, {})) != sorted(blocks(s, {})) or closed:
            print("BUG CF %d: labels changed, or a closed expression left to fold: %s\n  %s" % (i + 1, closed, items[i]))
            bugs += 1
            continue
        for vals in [(a, b, c) for a in range(-3, 4) for b in range(-3, 4) for c in range(-3, 4)]:
            one = run_final(s, dict(zip(LETTERS, vals)), 3000)
            two = run_final(folded, dict(zip(LETTERS, vals)), 3000)
            if one is not None and two is not None and one != two:
                print("BUG CF %d: from %s the folded program ends in %s, the original in %s\n  %s" % (i + 1, vals, two, one, items[i]))
                bugs += 1
                break
    # 7. L'analisi degli intervalli.
    b, s7 = interval_family(program, rng, max(1, count // 4), work)
    bugs += b
    suspects += s7
    print("Summary: %d cases, %d BUG, %d SUSPECT" % (count + 4 * max(1, count // 4), bugs, suspects))
    sys.exit(1 if bugs else 0)


if __name__ == "__main__":
    main()
