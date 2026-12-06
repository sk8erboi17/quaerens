"""Fuzzing differenziale delle triple di Hoare (cs.c, Quaerens CS).

Uso:
    python3 -I fuzz_programs.py <quaerens-cs> <seme> <quante> <cartella di lavoro>

Genera triple

    \\forall a, b \\in S\\ \\forall x, y, ... \\in T\\ \\{P\\}\\ C\\ \\{Q\\}

(o con le quadre, la correttezza totale) e richieste di queste famiglie:

  - programmi senza cicli, assegnamenti e asserzioni, con la
    postcondizione calcolata qui per sostituzione e a volte spostata di
    poco;
  - un \\mathbf{if} con i due rami, e la postcondizione che dice cosa fa
    ciascuno;
  - cicli dei libri, con l'invariante e la misura giusti: somme
    con passo costante e lineare, moltiplicazione per somme, divisione per
    sottrazioni, conto alla rovescia, due cicli annidati; con i coefficienti
    a caso, e a volte un errore (la postcondizione spostata di uno, un
    coefficiente dell'invariante cambiato, una misura che non scende, il
    passo del corpo o la guardia cambiati);
  - quoziente e resto della divisione euclidea, per un numero o per una
    lettera che può valere zero, con la loro definizione come
    postcondizione, a volte sbagliata come se la divisione fosse quella
    troncata del C;
  - lo scambio con lo xor, a volte con un passo in meno;
  - l'assegnamento simultaneo, con la postcondizione calcolata con i
    valori di prima;
  - la dichiarazione \\mathbf{var}, con una postcondizione che deve valere
    per ogni valore della lettera dichiarata;
  - un test che divide solo dove il divisore non è zero, a volte con i due
    membri del \\land scambiati (allora divide per zero);
  - le richieste: la precondizione più debole [?] C [Q] o liberale
    \\{?\\} C \\{Q\\}, la postcondizione più forte \\{P\\} C \\{?\\} e
    \\operatorname{Def}(E), di programmi senza cicli.

L'oracolo non calcola condizioni di verifica: esegue il programma, con gli
interi di Python, da tutti gli ingressi di una finestra in cui vale la
precondizione, e guarda due cose.

  - Una violazione vera: la postcondizione falsa alla fine, un'asserzione
    falsa, una lettera fuori dal suo insieme. La tripla è falsa.
  - Una violazione delle annotazioni in uno stato raggiunto: un invariante
    falso in testa al ciclo, una misura negativa o che non scende (con le
    quadre). La tripla può essere vera, ma il generatore delle condizioni di
    verifica è corretto: se tutte le condizioni valgono, ogni esecuzione da
    P rispetta le annotazioni (Nipkow e Klein, Concrete Semantics, 12.4).
    Quindi una condizione è falsa, e DIMOSTRATO sarebbe un errore.

Nessuna violazione nella finestra non dimostra nulla: la finestra è finita.

Per una richiesta l'oracolo legge la risposta (un lettore delle condizioni,
scritto qui) e la confronta con l'esecuzione. Per la precondizione: in
ogni stato della finestra la risposta deve valere esattamente dove
l'esecuzione finisce bene con Q (con una dichiarazione, per ogni valore
della lettera dichiarata nella finestra larga). Per la postcondizione: gli
stati finali raggiunti dagli stati iniziali di una finestra larga in cui
vale P devono rendere vera la risposta, e uno stato della finestra stretta
che la rende vera senza essere raggiunto è sospetto (può venire da fuori).
Per \\operatorname{Def}(E): la risposta vale esattamente dove E si calcola
senza dividere per zero, valutando da sinistra.

BUG: DIMOSTRATO con una violazione, vera o delle annotazioni; FALSO con un
ingresso che, rieseguito qui, non manca la promessa (o non sta negli
insiemi, o non soddisfa P); un passo scartato dal controllo indipendente;
un numero di risposte diverso da quello delle triple.
SUSPECT: DIMOSTRATO con le quadre, ma un'esecuzione supera il tetto dei
passi qui.
NOTE: NON DIMOSTRATO mentre la finestra trova un ingresso piccolo che
smentisce la tripla (la finestra di cs.c lo avrebbe dovuto trovare); una
tripla che cs.c non legge (un errore di questo generatore).

Per le richieste, BUG: una risposta RISOLTA che la finestra smentisce, o
che il lettore di qui non legge; SUSPECT: uno stato della finestra stretta
in cui vale la postcondizione più forte data senza che la finestra larga lo
raggiunga, o una precondizione con una dichiarazione falsa in uno stato
che la finestra larga non smentisce. Una richiesta NON DIMOSTRATA si conta
soltanto: la semplificazione non è completa.
"""
import itertools
import os
import random
import re
import subprocess
import sys

QCS, SEED, COUNT, WORK = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
rnd = random.Random(SEED)

# Gli insiemi: il nome LaTeX e il più piccolo elemento (None per Z).
SETS = {"Z": (r"\mathbb{Z}", None), "N0": (r"\mathbb{N}_{0}", 0), "N": (r"\mathbb{N}", 1)}
RADIUS = 4          # la finestra: gli interi da -RADIUS a RADIUS, nei loro insiemi
STEPS = 20000       # tetto dei passi di un'esecuzione dell'oracolo


# ---------------------------------------------------------------------------
# Gli alberi: espressioni, condizioni, comandi. Tuple, con il tipo in testa.
# ---------------------------------------------------------------------------

def num(n):
    return ("num", n)


def var(x):
    return ("var", x)


def add(a, b):
    return ("add", a, b)


def sub(a, b):
    return ("sub", a, b)


def mul(a, b):
    return ("mul", a, b)


def div(a, b):
    return ("div", a, b)


def mod(a, b):
    return ("mod", a, b)


def xor(a, b):
    return ("xor", a, b)


def cmp(rel, a, b):
    return ("cmp", rel, a, b)


def conj(*cs):
    out = cs[0]
    for c in cs[1:]:
        out = ("and", out, c)
    return out


TRUE = ("true",)


# ---------------------------------------------------------------------------
# La scrittura nella notazione di cs.c (INSTRUCTION.md, 5.12). Ogni
# sottoespressione composta va tra parentesi: la precedenza non è ciò che si
# vuole mettere alla prova qui, e una parentesi in più si legge sempre.
# ---------------------------------------------------------------------------

def tex_expr(e, top=True):
    kind = e[0]
    if kind == "num":
        return str(e[1]) if e[1] >= 0 else "(-%d)" % -e[1]
    if kind == "var":
        return e[1]
    if kind == "pow":
        return "%s^{%d}" % (tex_expr(e[1], False), e[2])
    op = {"add": " + ", "sub": " - ", "mul": " \\cdot ", "div": " \\operatorname{div} ", "mod": " \\bmod ",
          "xor": " \\operatorname{xor} "}[kind]
    text = tex_expr(e[1], False) + op + tex_expr(e[2], False)
    return text if top else "(" + text + ")"


RELATIONS = {"=": "=", "ne": "\\ne", "<": "<", "le": "\\le", ">": ">", "ge": "\\ge"}


def tex_cond(c):
    kind = c[0]
    if kind == "true":
        return "\\mathbf{true}"
    if kind == "cmp":
        return "%s %s %s" % (tex_expr(c[2]), RELATIONS[c[1]], tex_expr(c[3]))
    if kind == "not":
        return "\\lnot (%s)" % tex_cond(c[1])
    op = {"and": " \\land ", "or": " \\lor ", "implies": " \\implies "}[kind]
    return "(%s)%s(%s)" % (tex_cond(c[1]), op, tex_cond(c[2]))


def tex_command(c):
    kind = c[0]
    if kind == "assign":
        return "%s := %s" % (c[1], tex_expr(c[2]))
    if kind == "multi":
        return "%s := %s" % (", ".join(c[1]), ", ".join(tex_expr(e) for e in c[2]))
    if kind == "var":
        return "\\mathbf{var}\\ %s" % c[1] + (" := %s" % tex_expr(c[2]) if len(c) > 2 else "")
    if kind == "seq":
        return "%s;\\ %s" % (tex_command(c[1]), tex_command(c[2]))
    if kind == "if":
        return "\\mathbf{if}\\ %s\\ \\mathbf{then}\\ %s\\ \\mathbf{else}\\ %s\\ \\mathbf{fi}" % (
            tex_cond(c[1]), tex_command(c[2]), tex_command(c[3]))
    if kind == "while":
        text = "\\mathbf{while}\\ %s\\ \\mathbf{invariant}\\ %s" % (tex_cond(c[1]), tex_cond(c[2]))
        if c[3] is not None:
            text += "\\ \\mathbf{decreases}\\ %s" % tex_expr(c[3])
        return text + "\\ \\mathbf{do}\\ %s\\ \\mathbf{od}" % tex_command(c[4])
    if kind in ("assert", "assume"):
        return "\\mathbf{%s}\\ %s" % (kind, tex_cond(c[1]))
    return "\\mathbf{skip}"


def seq(*cs):
    out = cs[0]
    for c in cs[1:]:
        out = ("seq", out, c)
    return out


def tex_triple(t):
    groups = {}
    for letter, kind in t["letters"]:
        groups.setdefault(kind, []).append(letter)
    prefix = "\\ ".join("\\forall %s \\in %s" % (", ".join(ls), SETS[k][0]) for k, ls in groups.items())
    ask = t.get("ask")
    if ask == "def":
        return "%s\\ \\operatorname{Def}(%s)" % (prefix, tex_cond(t["expr"]) if t["expr"][0] in CONDITIONS else tex_expr(t["expr"]))
    open_, close = ("[", "]") if t["total"] else ("\\{", "\\}")
    pre = "?" if ask in ("wp", "wlp") else tex_cond(t["pre"])
    post = "?" if ask == "sp" else tex_cond(t["post"])
    return "%s\\ %s%s%s\\ %s\\ %s%s%s" % (prefix, open_, pre, close, tex_command(t["body"]), open_, post, close)


# ---------------------------------------------------------------------------
# L'esecuzione. Gli esiti: ("ok", stato), ("blocked",), ("fail", perché),
# ("steps",); un'annotazione violata si annota in flags, senza fermare.
# ---------------------------------------------------------------------------

class OutOfSteps(Exception):
    pass


class Failed(Exception):
    pass


class Blocked(Exception):
    pass


CONDITIONS = ("true", "false", "cmp", "not", "and", "or", "implies")


def euclid(a, b, strict):
    """Quoziente e resto della divisione euclidea, 0 \\le r < |b|. Per
    b = 0: con strict la divisione fallisce (in un comando), altrimenti vale
    la convenzione delle annotazioni, a div 0 = 0 e a mod 0 = a."""
    if b == 0:
        if strict:
            raise Failed("a division by zero")
        return 0, a
    r = a % abs(b)
    return (a - r) // b, r


def value(e, s, strict=False):
    kind = e[0]
    if kind == "num":
        return e[1]
    if kind == "var":
        return s[e[1]]
    if kind == "pow":
        return value(e[1], s, strict) ** e[2]
    if kind == "neg":
        return -value(e[1], s, strict)
    a, b = value(e[1], s, strict), value(e[2], s, strict)
    if kind in ("div", "mod"):
        return euclid(a, b, strict)[kind == "mod"]
    if kind == "xor":
        return a ^ b  # gli interi di Python sono in complemento a due infinito
    return a + b if kind == "add" else a - b if kind == "sub" else a * b


def holds(c, s, strict=False):
    """c nello stato s. I connettivi si valutano da sinistra e si fermano
    appena il valore è deciso, come in cs.c: con strict una divisione per
    zero nel membro non valutato non conta."""
    kind = c[0]
    if kind == "true":
        return True
    if kind == "false":
        return False
    if kind == "cmp":
        a, b = value(c[2], s, strict), value(c[3], s, strict)
        return {"=": a == b, "ne": a != b, "<": a < b, "le": a <= b, ">": a > b, "ge": a >= b}[c[1]]
    if kind == "not":
        return not holds(c[1], s, strict)
    if kind == "and":
        return holds(c[1], s, strict) and holds(c[2], s, strict)
    if kind == "or":
        return holds(c[1], s, strict) or holds(c[2], s, strict)
    return not holds(c[1], s, strict) or holds(c[2], s, strict)


def in_set(kind, v):
    low = SETS[kind][1]
    return low is None or v >= low


def execute(c, s, domains, total, flags, budget):
    budget[0] -= 1
    if budget[0] < 0:
        raise OutOfSteps()
    kind = c[0]
    if kind in ("assign", "multi"):
        letters, values = ([c[1]], [c[2]]) if kind == "assign" else (c[1], c[2])
        computed = [value(e, s, True) for e in values]
        for x, v in zip(letters, computed):
            if not in_set(domains[x], v):
                raise Failed("the letter %s leaves its set" % x)
        for x, v in zip(letters, computed):
            s[x] = v
    elif kind == "var":
        # La lettera dichiarata tiene il valore dell'ingresso, uno dei
        # valori qualsiasi che la dichiarazione permette; per le richieste
        # l'oracolo sceglie il valore (CHOICE).
        if CHOICE:
            s[c[1]] = CHOICE[0]
        if len(c) > 2:
            execute(("assign", c[1], c[2]), s, domains, total, flags, budget)
    elif kind == "seq":
        execute(c[1], s, domains, total, flags, budget)
        execute(c[2], s, domains, total, flags, budget)
    elif kind == "if":
        execute(c[2] if holds(c[1], s, True) else c[3], s, domains, total, flags, budget)
    elif kind == "while":
        while True:
            budget[0] -= 1
            if budget[0] < 0:
                raise OutOfSteps()
            if not holds(c[2], s):
                flags.add("invariant")
            if not holds(c[1], s, True):
                return
            measure = value(c[3], s) if total and c[3] is not None else None
            if measure is not None and measure < 0:
                flags.add("measure")
            execute(c[4], s, domains, total, flags, budget)
            if measure is not None and value(c[3], s) >= measure:
                flags.add("measure")
    elif kind == "assert":
        if not holds(c[1], s, True):
            raise Failed("an assertion fails")
    elif kind == "assume":
        if not holds(c[1], s, True):
            raise Blocked()


# Il valore scelto per la dichiarazione di una richiesta, o vuoto.
CHOICE = []


def run(t, state):
    """Esegue la tripla t da state. Ritorna (esito, flags): esito è None
    se la promessa tiene (o P è falsa, o un assume ferma), "steps" se il
    tetto è superato, altrimenti la violazione vera."""
    domains = dict(t["letters"])
    if not all(in_set(domains[x], v) for x, v in state.items()) or not holds(t["pre"], state):
        return "outside", set()
    s, flags = dict(state), set()
    try:
        execute(t["body"], s, domains, t["total"], flags, [STEPS])
    except OutOfSteps:
        return "steps", flags
    except Blocked:
        return None, flags
    except Failed as why:
        return str(why), flags
    return (None if holds(t["post"], s) else "the postcondition fails"), flags


def window(t):
    """Tutti gli ingressi della finestra: le lettere che il programma legge
    prima di scriverle variano, le altre stanno al loro valore più piccolo
    (o a 0 in Z), perché il programma le assegna prima di leggerle."""
    ranges = []
    for letter, kind in t["letters"]:
        low = SETS[kind][1]
        if letter in t["inputs"]:
            ranges.append(range(-RADIUS if low is None else low, RADIUS + 1))
        else:
            ranges.append([0 if low is None else low])
    names = [l for l, _ in t["letters"]]
    for values in itertools.product(*ranges):
        yield dict(zip(names, values))


# ---------------------------------------------------------------------------
# La lettura delle risposte di RISOLTO: un lettore delle condizioni della
# notazione (INSTRUCTION.md, 4.4 e 5.12), scritto qui e indipendente da
# quello di cs.c. Le stesse precedenze: \operatorname{div} e \bmod legano
# come \cdot, un segno davanti vale per tutto il termine, lo xor solo tra
# fattori; una catena di confronti è la congiunzione dei confronti vicini.
# ---------------------------------------------------------------------------

TOKEN = re.compile(r"\s*(\\operatorname\{div\}|\\operatorname\{xor\}|\\mathbf\{true\}|\\mathbf\{false\}|\\[a-z]+|\^\{\d+\}|\d+|[a-zA-Z]|[()<>=+\-])")
RELATION_TOKENS = {"=": "=", "\\ne": "ne", "<": "<", "\\le": "le", ">": ">", "\\ge": "ge"}


class Unreadable(Exception):
    pass


class AnswerReader:
    def __init__(self, text):
        self.tokens, at = [], 0
        while at < len(text.rstrip()):
            m = TOKEN.match(text, at)
            if not m:
                raise Unreadable(text[at:])
            if m.group(1) != "\\cdot":
                self.tokens.append(m.group(1))
            else:
                self.tokens.append("*")
            at = m.end()
        self.at = 0

    def peek(self):
        return self.tokens[self.at] if self.at < len(self.tokens) else None

    def take(self, token=None):
        t = self.peek()
        if t is None or (token is not None and t != token):
            raise Unreadable("expected %s at %s" % (token, t))
        self.at += 1
        return t

    def condition(self):
        c = self.disjunction()
        if self.peek() == "\\implies":
            self.take()
            c = ("implies", c, self.condition())
        return c

    def disjunction(self):
        c = self.conjunction()
        while self.peek() == "\\lor":
            self.take()
            c = ("or", c, self.conjunction())
        return c

    def conjunction(self):
        c = self.unary()
        while self.peek() == "\\land":
            self.take()
            c = ("and", c, self.unary())
        return c

    def unary(self):
        t = self.peek()
        if t == "\\lnot":
            self.take()
            return ("not", self.unary())
        if t == "\\mathbf{true}":
            self.take()
            return ("true",)
        if t == "\\mathbf{false}":
            self.take()
            return ("false",)
        if t == "(":
            # Una parentesi può aprire una condizione o un'espressione: si
            # prova la condizione, e si torna indietro se dopo la chiusa
            # viene un'operazione o una relazione.
            start = self.at
            try:
                self.take("(")
                c = self.condition()
                self.take(")")
                if self.peek() not in RELATION_TOKENS and self.peek() not in ("+", "-", "*", "\\operatorname{div}", "\\bmod",
                                                                             "\\operatorname{xor}") and not self.starts_factor():
                    return c
            except Unreadable:
                pass
            self.at = start
        return self.comparison()

    def comparison(self):
        left = self.expression()
        parts = []
        while self.peek() in RELATION_TOKENS:
            relation = RELATION_TOKENS[self.take()]
            right = self.expression()
            parts.append(("cmp", relation, left, right))
            left = right
        if not parts:
            raise Unreadable("a comparison has no relation")
        c = parts[0]
        for p in parts[1:]:
            c = ("and", c, p)
        return c

    def starts_factor(self):
        t = self.peek()
        return t is not None and (t == "(" or re.fullmatch(r"[a-zA-Z]", t) is not None)

    def expression(self):
        if self.peek() == "-":
            self.take()
            e = ("neg", self.term())
        else:
            e = self.term()
            if self.peek() == "\\operatorname{xor}":
                while self.peek() == "\\operatorname{xor}":
                    self.take()
                    e = xor(e, self.factor())
                return e
        while self.peek() in ("+", "-"):
            op = "add" if self.take() == "+" else "sub"
            e = (op, e, self.term())
        return e

    def term(self):
        e = self.factor()
        while True:
            t = self.peek()
            if t in ("*", "\\operatorname{div}", "\\bmod"):
                self.take()
                e = ({"*": "mul", "\\operatorname{div}": "div", "\\bmod": "mod"}[t], e, self.factor())
            elif self.starts_factor():
                e = mul(e, self.factor())
            else:
                return e

    def factor(self):
        t = self.take()
        if t == "(":
            e = self.expression()
            self.take(")")
        elif re.fullmatch(r"\d+", t):
            e = num(int(t))
        elif re.fullmatch(r"[a-zA-Z]", t):
            e = var(t)
        else:
            raise Unreadable("unexpected %s" % t)
        if self.peek() and self.peek().startswith("^{"):
            e = ("pow", e, int(self.take()[2:-1]))
        return e


def read_answer(text):
    """La condizione scritta in text, come albero; Unreadable se non si
    legge tutta."""
    r = AnswerReader(text)
    c = r.condition()
    if r.peek() is not None:
        raise Unreadable("text after the condition: %s" % r.peek())
    return c


# ---------------------------------------------------------------------------
# I polinomi, per calcolare la postcondizione dei programmi senza cicli:
# un dizionario dai monomi (tuple di esponenti, nell'ordine di NAMES) ai
# coefficienti.
# ---------------------------------------------------------------------------

NAMES = "abn"


def p_var(x):
    return {tuple(1 if y == x else 0 for y in NAMES): 1}


def p_num(n):
    return {(0,) * len(NAMES): n} if n else {}


def p_add(p, q, sign=1):
    out = dict(p)
    for m, c in q.items():
        out[m] = out.get(m, 0) + sign * c
        if not out[m]:
            del out[m]
    return out


def p_mul(p, q):
    out = {}
    for m1, c1 in p.items():
        for m2, c2 in q.items():
            m = tuple(a + b for a, b in zip(m1, m2))
            out[m] = out.get(m, 0) + c1 * c2
            if not out[m]:
                del out[m]
    return out


def p_expr(p):
    """Il polinomio p come espressione."""
    terms = []
    for m, c in sorted(p.items(), reverse=True):
        factors = [num(c)] if c != 1 or not any(m) else []
        for x, k in zip(NAMES, m):
            if k:
                factors.append(var(x) if k == 1 else ("pow", var(x), k))
        term = factors[0]
        for f in factors[1:]:
            term = mul(term, f)
        terms.append(term)
    if not terms:
        return num(0)
    out = terms[0]
    for term in terms[1:]:
        out = add(out, term)
    return out


def poly_of(e, env):
    kind = e[0]
    if kind == "num":
        return p_num(e[1])
    if kind == "var":
        return env[e[1]]
    if kind == "pow":
        out = p_num(1)
        for _ in range(e[2]):
            out = p_mul(out, poly_of(e[1], env))
        return out
    a, b = poly_of(e[1], env), poly_of(e[2], env)
    return p_add(a, b) if kind == "add" else p_add(a, b, -1) if kind == "sub" else p_mul(a, b)


# ---------------------------------------------------------------------------
# Le famiglie.
# ---------------------------------------------------------------------------

def small():
    return rnd.choice([-3, -2, -1, 1, 2, 3, 4])


def random_expr(letters, depth=2):
    if depth == 0 or rnd.random() < 0.3:
        return var(rnd.choice(letters)) if rnd.random() < 0.7 else num(small())
    kind = rnd.choice(["add", "add", "sub", "mul"])
    if kind == "mul" and rnd.random() < 0.5:
        return mul(num(small()), random_expr(letters, depth - 1))
    return (kind, random_expr(letters, depth - 1), random_expr(letters, depth - 1))


def random_comparison(letters):
    return cmp(rnd.choice(list(RELATIONS)), random_expr(letters, 1), random_expr(letters, 1))


def nudge(post):
    """Un errore piccolo nella postcondizione x = E: E + 1, o una relazione
    vicina."""
    rel, left, right = post[1], post[2], post[3]
    if rnd.random() < 0.5:
        return cmp(rel, left, add(right, num(rnd.choice([-1, 1]))))
    return cmp(rnd.choice(["<", ">", "ne"]), left, right)


def straight():
    """Assegnamenti a x e y da a e b, poi x = E con E calcolato qui."""
    kind_in, kind_work = rnd.choice(["Z", "Z", "N0"]), rnd.choice(["Z", "Z", "N0"])
    env = {x: p_var(x) for x in "ab"}
    commands, known = [], ["a", "b"]
    for x in rnd.sample(["x", "y", "x"], rnd.choice([1, 2, 3])):
        e = random_expr(known)
        commands.append(("assign", x, e))
        env[x] = poly_of(e, env)
        if x not in known:
            known.append(x)
    target = commands[-1][1]
    if rnd.random() < 0.3:
        commands.append(("assert", random_comparison(known)))
    post = cmp("=", var(target), p_expr(env[target]))
    if rnd.random() < 0.4:
        post = nudge(post)
    pre = TRUE if rnd.random() < 0.5 else random_comparison(["a", "b"])
    return dict(letters=[("a", kind_in), ("b", kind_in), ("x", kind_work), ("y", kind_work)], inputs="ab",
                total=rnd.random() < 0.3, pre=pre, body=seq(*commands), post=post)


def branch():
    """if B then x := E1 else x := E2 fi, con la postcondizione dei due
    rami."""
    test = random_comparison(["a", "b"])
    e1, e2 = random_expr(["a", "b"]), random_expr(["a", "b"])
    env = {x: p_var(x) for x in "ab"}
    post1, post2 = cmp("=", var("x"), p_expr(poly_of(e1, env))), cmp("=", var("x"), p_expr(poly_of(e2, env)))
    if rnd.random() < 0.4:
        if rnd.random() < 0.5:
            post1 = nudge(post1)
        else:
            post2 = nudge(post2)
    post = conj(("implies", test, post1), ("implies", ("not", test), post2))
    return dict(letters=[("a", "Z"), ("b", "Z"), ("x", "Z")], inputs="ab", total=rnd.random() < 0.3,
                pre=TRUE, body=("if", test, ("assign", "x", e1), ("assign", "x", e2)), post=post)


def counting():
    """i := 0; s := c; while i < n: s := s + k i + m; i := i + 1, con
    2s = k i (i - 1) + 2 m i + 2c."""
    k, m, c = rnd.choice([0, 0, 1, 2, -1, 3]), small(), rnd.choice([0, 1, -2, 5])
    i, n, s = var("i"), var("n"), var("s")
    def value_at(x):
        return add(add(mul(mul(num(k), x), sub(x, num(1))), mul(num(2 * m), x)), num(2 * c))
    invariant = conj(cmp("le", num(0), i), cmp("le", i, n), cmp("=", mul(num(2), s), value_at(i)))
    body = seq(("assign", "s", add(add(s, mul(num(k), i)), num(m))), ("assign", "i", add(i, num(1))))
    guard, measure, post = cmp("<", i, n), sub(n, i), cmp("=", mul(num(2), s), value_at(n))
    return mutate(dict(letters=[("n", "N0"), ("i", "Z"), ("s", "Z")], inputs="n", total=rnd.random() < 0.5, pre=TRUE,
                       post=post), [("assign", "i", num(0)), ("assign", "s", num(c))], guard, invariant, measure, body)


def multiplication():
    """r := 0; j := 0; while j < b: r := r + a; j := j + 1, con r = a j."""
    a, b, j, r = var("a"), var("b"), var("j"), var("r")
    invariant = conj(cmp("le", num(0), j), cmp("le", j, b), cmp("=", r, mul(a, j)))
    body = seq(("assign", "r", add(r, a)), ("assign", "j", add(j, num(1))))
    return mutate(dict(letters=[("a", "Z"), ("b", "N0"), ("j", "Z"), ("r", "Z")], inputs="ab", total=rnd.random() < 0.5,
                       pre=TRUE, post=cmp("=", r, mul(a, b))),
                  [("assign", "r", num(0)), ("assign", "j", num(0))], cmp("<", j, b), invariant, sub(b, j), body)


def division():
    """q := 0; r := a; while r \\ge d: r := r - d; q := q + 1, con d
    costante."""
    d = rnd.choice([1, 2, 3, 5])
    a, q, r = var("a"), var("q"), var("r")
    invariant = conj(cmp("=", a, add(mul(q, num(d)), r)), cmp("ge", r, num(0)))
    body = seq(("assign", "r", sub(r, num(d))), ("assign", "q", add(q, num(1))))
    post = conj(cmp("=", a, add(mul(q, num(d)), r)), cmp("le", num(0), r), cmp("<", r, num(d)))
    return mutate(dict(letters=[("a", "N0"), ("q", "Z"), ("r", "Z")], inputs="a", total=rnd.random() < 0.5, pre=TRUE,
                       post=post), [("assign", "q", num(0)), ("assign", "r", a)], cmp("ge", r, num(d)), invariant, r, body)


def countdown():
    """x := n; y := 0; while x > 0: x := x - 1; y := y + 1, con
    x + y = n."""
    n, x, y = var("n"), var("x"), var("y")
    invariant = conj(cmp("ge", x, num(0)), cmp("=", add(x, y), n))
    body = seq(("assign", "x", sub(x, num(1))), ("assign", "y", add(y, num(1))))
    return mutate(dict(letters=[("n", "N0"), ("x", rnd.choice(["Z", "N0"])), ("y", "Z")], inputs="n",
                       total=rnd.random() < 0.5, pre=TRUE, post=cmp("=", y, n)),
                  [("assign", "x", n), ("assign", "y", num(0))], cmp(">", x, num(0)), invariant, x, body)


def nested():
    """Due cicli annidati che contano n m, con l'invariante interno che
    porta ciò che serve al ciclo esterno."""
    n, m, i, j, r = var("n"), var("m"), var("i"), var("j"), var("r")
    inner_inv = conj(cmp("le", num(0), i), cmp("<", i, n), cmp("le", num(0), j), cmp("le", j, m),
                     cmp("=", r, add(mul(i, m), j)))
    inner = ("while", cmp("<", j, m), inner_inv, sub(m, j), seq(("assign", "r", add(r, num(1))), ("assign", "j", add(j, num(1)))))
    outer_inv = conj(cmp("le", num(0), i), cmp("le", i, n), cmp("=", r, mul(i, m)))
    body = seq(("assign", "j", num(0)), inner, ("assign", "i", add(i, num(1))))
    return mutate(dict(letters=[("n", "N0"), ("m", "N0"), ("i", "Z"), ("j", "Z"), ("r", "Z")], inputs="nm",
                       total=rnd.random() < 0.5, pre=TRUE, post=cmp("=", r, mul(n, m))),
                  [("assign", "r", num(0)), ("assign", "i", num(0))], cmp("<", i, n), outer_inv, sub(n, i), body)


def change_number(e):
    """e con un numero cambiato di uno, se ne ha; altrimenti e + 1."""
    spots = []
    def walk(x, path):
        if x[0] == "num":
            spots.append(path)
        elif x[0] in ("add", "sub", "mul"):
            walk(x[1], path + (1,))
            walk(x[2], path + (2,))
    walk(e, ())
    if not spots:
        return add(e, num(1))
    target = rnd.choice(spots)
    def rebuild(x, path):
        if path == target:
            return num(x[1] + rnd.choice([-1, 1]))
        if x[0] in ("add", "sub", "mul"):
            return (x[0], rebuild(x[1], path + (1,)), rebuild(x[2], path + (2,)))
        return x
    return rebuild(e, ())


def mutate(t, start, guard, invariant, measure, body):
    """Il ciclo dei libri, con al più un errore: la postcondizione, un
    numero dell'invariante, la misura, il corpo o la guardia."""
    what = rnd.choice(["none", "none", "post", "invariant", "measure", "body", "guard"])
    post = t["post"]
    if what == "post":
        post = ("cmp", post[1], post[2], add(post[3], num(1))) if post[0] == "cmp" else ("and", post[1], nudge(post[2]) if post[2][0] == "cmp" else post[2])
    elif what == "invariant":
        parts = []
        def split(c):
            if c[0] == "and":
                split(c[1])
                split(c[2])
            else:
                parts.append(c)
        split(invariant)
        k = rnd.randrange(len(parts))
        parts[k] = ("cmp", parts[k][1], parts[k][2], change_number(parts[k][3]))
        invariant = conj(*parts)
    elif what == "measure":
        measure = rnd.choice([num(5), ("sub", num(0), measure), add(measure, var(t["letters"][-1][0]))])
    elif what == "body":
        body = seq(body[1], ("assign", body[2][1], change_number(body[2][2])))
    elif what == "guard":
        guard = (guard[0], {"<": "le", "ge": ">", ">": "ge"}.get(guard[1], guard[1]), guard[2], guard[3])
    t["post"] = post
    t["body"] = seq(*start, ("while", guard, invariant, measure, body))
    t["mutation"] = what
    return t


def quotient():
    r"""q := a div d; r := a mod d, con d un numero o la lettera b, e la
    definizione della divisione euclidea come postcondizione. Gli errori:
    la precondizione che lascia b = 0 (la divisione per zero), il resto
    preso minore del divisore anche quando il divisore è negativo, il
    quoziente preso come quello troncato del C (2q \ge a per a negativo)."""
    a, b, q, r = var("a"), var("b"), var("q"), var("r")
    d = rnd.choice([num(2), num(3), num(-2), num(5), b, b])
    letters = [("a", "Z"), ("b", "Z"), ("q", "Z"), ("r", rnd.choice(["Z", "N0"]))]
    below = ("or", cmp("<", r, d), cmp("<", r, ("sub", num(0), d)))
    post = conj(cmp("=", a, add(mul(q, d), r)), cmp("le", num(0), r), below)
    pre = cmp("ne", b, num(0)) if d == b else TRUE
    what = rnd.choice(["none", "none", "zero", "sign", "truncated"])
    if what == "zero" and d == b:
        pre = rnd.choice([TRUE, cmp("ge", b, num(0))])
    elif what == "sign":
        post = conj(cmp("=", a, add(mul(q, d), r)), cmp("<", r, d))
    elif what == "truncated" and d == num(2):
        post = cmp("ge", mul(num(2), q), a)
    body = seq(("assign", "q", div(a, d)), ("assign", "r", mod(a, d)))
    return dict(letters=letters, inputs="ab", total=rnd.random() < 0.3, pre=pre, body=body, post=post, mutation=what)


def xor_swap():
    """Lo scambio con lo xor, a volte con un passo in meno o la
    postcondizione spostata."""
    x, y, a, b = var("x"), var("y"), var("a"), var("b")
    steps = [("assign", "x", xor(x, y)), ("assign", "y", xor(x, y)), ("assign", "x", xor(x, y))]
    post = conj(cmp("=", x, b), cmp("=", y, a))
    what = rnd.choice(["none", "none", "step", "post"])
    if what == "step":
        del steps[rnd.randrange(3)]
    elif what == "post":
        post = conj(cmp("=", x, b), cmp("=", y, add(a, num(1))))
    return dict(letters=[("x", "Z"), ("y", "Z"), ("a", "Z"), ("b", "Z")], inputs="xyab", total=rnd.random() < 0.3,
                pre=conj(cmp("=", x, a), cmp("=", y, b)), body=seq(*steps), post=post, mutation=what)


def simultaneous():
    """x, y := E_1, E_2 con E_1, E_2 in x e y, e la postcondizione
    calcolata con i valori di prima (la sostituzione simultanea), che la
    precondizione chiama c e d; a volte spostata di poco."""
    global NAMES
    e1, e2 = random_expr(["x", "y"]), random_expr(["x", "y"])
    # I polinomi di questo file sono nelle lettere di NAMES: per un momento
    # sono c e d, i valori di x e y prima dell'assegnamento.
    saved, NAMES = NAMES, "cd"
    env = {"x": p_var("c"), "y": p_var("d")}
    post = conj(cmp("=", var("x"), p_expr(poly_of(e1, env))), cmp("=", var("y"), p_expr(poly_of(e2, env))))
    NAMES = saved
    what = "none"
    if rnd.random() < 0.4:
        what = "post"
        post = (post[0], nudge(post[1]), post[2])
    return dict(letters=[(x, "Z") for x in "xycd"], inputs="xycd", total=rnd.random() < 0.3,
                pre=conj(cmp("=", var("x"), var("c")), cmp("=", var("y"), var("d"))), body=("multi", ["x", "y"], [e1, e2]),
                post=post, mutation=what)


def declaration():
    r"""\mathbf{var}\ y e poi x calcolata con y: la postcondizione deve
    valere per ogni valore di y. Gli errori: una postcondizione che vale
    solo per qualche y."""
    a, x, y = var("a"), var("x"), var("y")
    kind = rnd.choice(["square", "assume", "init"])
    what = rnd.choice(["none", "none", "post"])
    if kind == "square":
        body = seq(("var", "y"), ("assign", "x", add(a, mul(y, y))))
        post = cmp(">" if what == "post" else "ge", x, a)
    elif kind == "assume":
        body = seq(("var", "y"), ("assume", cmp(">", y, num(0))), ("assign", "x", add(a, y)))
        post = cmp(">", x, add(a, num(1))) if what == "post" else cmp(">", x, a)
    else:
        k = small()
        body = seq(("var", "y", add(a, num(k))), ("assign", "x", sub(y, a)))
        post = cmp("=", x, num(k + 1 if what == "post" else k))
    return dict(letters=[("a", "Z"), ("x", "Z"), ("y", rnd.choice(["Z", "Z", "N0"]))], inputs="ay", total=rnd.random() < 0.3,
                pre=TRUE, body=body, post=post, mutation=what)


def guarded():
    r"""Un test che divide solo dove il divisore non è zero; l'errore scambia
    i due membri del \land, e allora il test divide per zero."""
    a, b, x = var("a"), var("b"), var("x")
    safe, risky = cmp("ne", b, num(0)), cmp(rnd.choice([">", "ge", "="]), rnd.choice([div, mod])(a, b), num(small()))
    what = rnd.choice(["none", "none", "order"])
    test = ("and", risky, safe) if what == "order" else ("and", safe, risky)
    body = ("if", test, ("assign", "x", num(1)), ("assign", "x", num(0)))
    post = ("implies", cmp("=", x, num(1)), cmp("ne", b, num(0)))
    return dict(letters=[("a", "Z"), ("b", "Z"), ("x", "Z")], inputs="ab", total=rnd.random() < 0.3, pre=TRUE, body=body,
                post=post, mutation=what)


def small_linear(letters):
    """Una forma di primo grado piccola nelle lettere, a volte con un
    quoziente o un resto per una costante."""
    e = random_expr(letters, 1)
    r = rnd.random()
    if r < 0.15:
        return div(e, num(rnd.choice([2, 3])))
    if r < 0.3:
        return mod(e, num(rnd.choice([2, 3])))
    return e


def request():
    r"""Una richiesta su un programma senza cicli di una, due o tre parti:
    assegnamenti (anche simultanei o con un quoziente per una lettera),
    un \mathbf{if}, un'asserzione, un'ipotesi, una dichiarazione."""
    ask = rnd.choice(["wp", "wp", "wlp", "sp", "sp", "def"])
    names = ["x", "y"] + (["z"] if rnd.random() < 0.4 else [])
    letters = [(x, rnd.choice(["Z", "Z", "Z", "N0"]) if x == "z" else "Z") for x in names]
    if ask == "def":
        e1 = rnd.choice([div, mod])(var(rnd.choice(names)), rnd.choice([var(rnd.choice(names)), sub(var(names[0]), var(names[1]))]))
        if rnd.random() < 0.5:
            expr = cmp(rnd.choice(list(RELATIONS)), e1, num(small()))
            other = cmp("ne", var(rnd.choice(names)), num(0))
            expr = rnd.choice([("and", other, expr), ("or", expr, other), ("or", other, expr), ("implies", other, expr)])
        else:
            expr = add(e1, var(rnd.choice(names)))
        return dict(letters=letters, inputs="".join(names), total=True, ask="def", expr=expr, pre=TRUE, post=TRUE, body=None)
    parts, declared = [], False
    for _ in range(rnd.choice([1, 1, 2, 3])):
        kind = rnd.choice(["assign", "assign", "multi", "if", "assert", "assume", "var", "divide"])
        target = rnd.choice(names)
        if kind == "assign":
            parts.append(("assign", target, small_linear(names)))
        elif kind == "multi":
            parts.append(("multi", ["x", "y"], [small_linear(names), small_linear(names)]))
        elif kind == "if":
            parts.append(("if", random_comparison(names), ("assign", target, small_linear(names)), ("assign", target, small_linear(names))))
        elif kind in ("assert", "assume"):
            parts.append((kind, random_comparison(names)))
        elif kind == "var" and not declared:
            # Una dichiarazione al più: l'oracolo prova ogni suo valore.
            declared = True
            parts.append(("var", target))
        elif kind == "divide":
            parts.append(("assign", target, div(var(rnd.choice(names)), var(rnd.choice(names)))))
    if not parts:
        parts.append(("assign", names[0], small_linear(names)))
    pre, post = TRUE, TRUE
    if ask == "sp":
        x = rnd.choice(names)
        pre = rnd.choice([conj(cmp("le", num(small()), var(x)), cmp("<", var(x), num(small() + 5))), random_comparison(names),
                          cmp("=", mod(var(x), num(2)), num(rnd.choice([0, 1])))])
    else:
        post = random_comparison(names) if rnd.random() < 0.7 else conj(random_comparison(names), random_comparison(names))
    return dict(letters=letters, inputs="".join(names), total=ask == "wp", ask=ask, pre=pre, body=seq(*parts), post=post)


FAMILIES = [straight, branch, counting, multiplication, division, countdown, nested, quotient, xor_swap, simultaneous,
            declaration, guarded, request, request]


# ---------------------------------------------------------------------------
# Il confronto.
# ---------------------------------------------------------------------------

def answers(path, count):
    result = subprocess.run([QCS, path], capture_output=True, text=True, timeout=7200)
    lines = [l.split(". ", 1)[1] for l in result.stdout.splitlines() if re.match(r"\s*\d+\. ", l)]
    if len(lines) != count or result.returncode not in (0, 1):
        print("BUG: the program answered %d of %d triples (exit %d)\n%s" % (len(lines), count, result.returncode,
                                                                           (result.stdout + result.stderr)[-2000:]))
        sys.exit(1)
    if "WARNING" in result.stdout:
        print("BUG: a step failed its independent check: %s" % [l for l in result.stdout.splitlines() if "WARNING" in l][0])
    return lines


BIG = 8  # la finestra larga delle richieste


def states(t, radius):
    """Gli stati con ogni lettera tra -radius e radius, nel suo insieme."""
    names = [l for l, _ in t["letters"]]
    ranges = [range(-radius if SETS[k][1] is None else SETS[k][1], radius + 1) for _, k in t["letters"]]
    for values in itertools.product(*ranges):
        yield dict(zip(names, values))


def declared_letter(c):
    """La lettera della dichiarazione del programma c, o None."""
    if c is None:
        return None
    if c[0] == "var":
        return c[1]
    if c[0] == "seq":
        return declared_letter(c[1]) or declared_letter(c[2])
    return None


def finish(t, state, choice):
    """Esegue il programma della richiesta t da state, con choice valore
    della dichiarazione. Ritorna lo stato finale, "blocked" o "fail"."""
    domains = dict(t["letters"])
    s = dict(state)
    CHOICE[:] = [choice] if choice is not None else []
    try:
        execute(t["body"], s, domains, True, set(), [STEPS])
    except Blocked:
        return "blocked"
    except (Failed, OutOfSteps):
        return "fail"
    finally:
        CHOICE[:] = []
    return s


def check_request(t, text):
    """Il problema della risposta text alla richiesta t, o None."""
    m = re.match(r"SOLVED: \$(.*)\$ \(", text)
    if not m:
        return None
    try:
        answer = read_answer(m.group(1))
    except Unreadable as why:
        return "BUG: the answer does not read here (%s)" % why
    domains = dict(t["letters"])
    x = declared_letter(t["body"])
    choices = [v for v in range(-BIG, BIG + 1) if in_set(domains[x], v)] if x else [None]
    if t["ask"] == "def":
        for s in states(t, RADIUS):
            try:
                (holds if t["expr"][0] in CONDITIONS else value)(t["expr"], s, True)
                defined = True
            except Failed:
                defined = False
            if holds(answer, s) != defined:
                return "BUG: at %s the answer says %s, the expression is %sdefined" % (s, holds(answer, s), "" if defined else "not ")
        return None
    if t["ask"] in ("wp", "wlp"):
        for s in states(t, RADIUS):
            ends = [finish(t, s, v) for v in choices]
            good = all(e == "blocked" or (e != "fail" and holds(t["post"], e)) for e in ends)
            if holds(answer, s) and not good:
                return "BUG: at %s the answer holds, but a run fails" % s
            if not holds(answer, s) and good:
                return "%s: at %s the answer is false, but every run%s ends well" % ("SUSPECT" if x else "BUG", s, " tried" if x else "")
        return None
    reached = set()
    names = [l for l, _ in t["letters"]]
    for s in states(t, BIG):
        if holds(t["pre"], s):
            for v in choices:
                e = finish(t, s, v)
                if isinstance(e, dict):
                    reached.add(tuple(e[n] for n in names))
    for f in states(t, RADIUS):
        hit = tuple(f[n] for n in names) in reached
        if hit and not holds(answer, f):
            return "BUG: a run ends at %s, where the answer is false" % f
        if not hit and holds(answer, f):
            return "SUSPECT: the answer holds at %s, which no run from the wide window reaches" % f
    return None


def main():
    cases = []
    for _ in range(COUNT):
        family = rnd.choice(FAMILIES)
        t = family()
        t["family"] = family.__name__
        cases.append(t)
    path = os.path.join(WORK, "programs_%d.tex" % SEED)
    with open(path, "w", encoding="utf-8") as out:
        out.write("\\begin{enumerate}\n")
        for t in cases:
            out.write("\\item $\\displaystyle %s$\n" % tex_triple(t))
        out.write("\\end{enumerate}\n")

    tally = {}
    for number, (text, t) in enumerate(zip(answers(path, COUNT), cases), 1):
        if t.get("ask"):
            verdict = text.split(":", 1)[0]
            key = ("request." + t["ask"], "-", verdict)
            tally[key] = tally.get(key, 0) + 1
            problem = check_request(t, text) if verdict == "SOLVED" else None
            if verdict in ("PROVED", "FALSE"):
                problem = "BUG: a request answered %s" % verdict
            elif verdict == "UNSUPPORTED":
                problem = "NOTE: the generator wrote a request that cs.c does not read: %s" % text
            if problem:
                print("%s\n   %d (request %s): %s\n   %s" % (problem, number, t["ask"], tex_triple(t), text[:300]))
            continue
        broken, annotation, endless = None, False, False
        for state in window(t):
            outcome, flags = run(t, state)
            if outcome == "outside":
                continue
            annotation |= bool(flags)
            endless |= outcome == "steps"
            if outcome not in (None, "steps") and broken is None:
                broken = (state, outcome)
        verdict = text.split(":", 1)[0]
        key = (t["family"] + "." + t.get("mutation", "-"), "false" if broken else "annotations" if annotation else "fine", verdict)
        tally[key] = tally.get(key, 0) + 1

        problem = None
        if verdict == "PROVED" and (broken or annotation):
            problem = "BUG: proved, but %s" % ("from %s %s" % broken if broken else "a reachable state breaks an annotation")
        elif verdict == "PROVED" and t["total"] and endless:
            problem = "SUSPECT: proved totally correct, but a run exceeds %d steps here" % STEPS
        elif verdict == "FALSE":
            found = re.match(r"FALSE: from ((?:[A-Za-z] = -?\d+(?:, )?)+) ", text)
            state = {x: int(v) for x, v in re.findall(r"([A-Za-z]) = (-?\d+)", found.group(1))} if found else None
            names = [l for l, _ in t["letters"]]
            if not state or sorted(state) != sorted(names):
                problem = "BUG: the input of the refutation is not readable or not complete"
            else:
                outcome, _ = run(t, state)
                if outcome == "outside":
                    problem = "BUG: the input of the refutation is outside the sets or the precondition"
                elif outcome in (None, "steps"):
                    problem = "BUG: the run from the input of the refutation keeps the promise here"
        elif verdict == "NOT PROVED" and broken:
            problem = "NOTE: not proved, but the window breaks it from %s (%s)" % broken
        elif verdict == "UNSUPPORTED":
            problem = "NOTE: the generator wrote a triple that cs.c does not read: %s" % text
        if problem:
            print("%s\n   %d (%s, %s): %s\n   %s" % (problem, number, t["family"], t.get("mutation", "-"), tex_triple(t), text[:300]))
    print("programs seed %d:" % SEED, ", ".join("%s/%s/%s=%d" % (f, o, v, n) for (f, o, v), n in sorted(tally.items())))


main()
