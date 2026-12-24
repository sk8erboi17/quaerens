"""Fuzzing differenziale dei tipi induttivi (capitolo 54 di main.c).

Uso:
    python3 -I fuzz_datatypes.py <mathresearcher> <seme> <quante> <cartella di lavoro> [<checker>]

Genera voci della sezione 5.17 di INSTRUCTION.md: uno o due tipi induttivi
dichiarati con \\mathbf{datatype}, funzioni definite per casi con
\\mathbf{match}, a volte lemmi, e un enunciato. Le famiglie:

  - pieghe: F somma su ogni nodo una costante del suo costruttore, i valori
    dei figli (a volte uno con peso 2) e a volte il campo intero; G
    ricostruisce ogni nodo permutando i figli (uno scambio, una rotazione,
    nessuna permutazione). Enunciati: F(G(t)) = F(t), G(G(t)) = t,
    F(t) \\le H(t) con un'altra piega H, 0 \\le F(t), a volte spostati di
    una costante;
  - liste: Append, Length, Sum e Reverse su una lista di interi con nomi a
    caso, con le identità dei libri, a volte con i lemmi che servono, a
    volte con una costante o un argomento sbagliati, o con un lemma falso;
  - appartenenza: Mem, Count e Max su un albero con un campo intero, con
    Max scritto con \\mathbf{if}; Mem(t, y) \\implies y \\le Max(t),
    Mem(t, y) \\iff 0 < Count(t, y), e le loro alterazioni;
  - numeri unari: Add e Val, con Add che ricorre sul secondo argomento;
  - coppie: funzioni ricorsive su una lista che restituiscono due cose
    insieme (la somma e la lunghezza, le due parti di una partizione, il
    minimo e il resto, i posti pari e dispari), aperte con \\mathbf{match}
    nella definizione e nell'enunciato, a volte con un valore opzionale: le
    dimostrazioni chiedono i casi sul valore di una chiamata;
  - accumulatori: la versione con un argomento che accumula di Len, Sum e
    Rev, uguale a quella semplice con un accumulatore qualsiasi o vuoto;
  - ordinamento: l'inserimento in una lista e l'ordinamento per inserimento,
    con lunghezza, somma, conteggio e ordine; a volte l'inserimento sbaglia
    una condizione o butta via un elemento;
  - a caso: confronti fra espressioni con le funzioni di una piega, quasi
    sempre falsi;
  - rifiutate: una voce delle famiglie sopra con una definizione guastata
    (una chiamata sulla lettera stessa o su un termine costruito, un caso
    tolto o ripetuto, un \\mathbf{decreases} sbagliato, un tipo senza
    valori finiti, una chiamata a una funzione dichiarata dopo).

L'oracolo non legge il LaTeX: valuta da sé gli alberi da cui la voce è
stata scritta, con gli interi di Python, su tutti i valori piccoli delle
lettere (i termini fino a una dimensione, con gli interi di una finestra
diversa da quella del motore) e su un campione quando sono troppi. Un
valore in cui un lemma o l'enunciato è falso smentisce la voce; nessun
valore falso non dimostra nulla, perché la finestra è finita.

BUG: DIMOSTRATO, ma la finestra trova un controesempio; FALSO con valori
che, rivalutati qui, non rendono falso ciò che il verdetto dice; un verdetto
diverso da NON SUPPORTATO per una voce con una definizione guastata; un
numero di risposte diverso da quello delle voci.
SUSPECT: il verificatore ha respinto un certificato del motore (un errore
del motore, non una falsità dimostrata); un controesempio che il lettore di
qui non sa leggere; una valutazione che supera il tetto dei passi qui.
NOTE: NON DIMOSTRATO mentre la finestra trova un controesempio (la ricerca
del motore lo avrebbe dovuto trovare, se è nella sua finestra); una voce
ben formata che il motore non legge (un errore di questo generatore).

Con il quinto argomento, il verificatore, c'è una seconda parte: i
certificati datatypes che il motore ha scritto per le voci vengono alterati
(un numero cambiato, un operatore scambiato con un suo vicino, una lettera
cambiata, una riga tolta, ripetuta o scambiata con la successiva) e dati al
verificatore, uno per volta. Per ogni certificato alterato che il
verificatore accetta, l'oracolo legge da sé il certificato (tipi,
costruttori, funzioni, enunciati: un lettore delle espressioni con
l'operatore davanti, scritto qui) e lo rivaluta: un enunciato "holds" falso
in un valore piccolo, o un controesempio "fails" dove l'enunciato vale o con
un valore fuori dal suo insieme, è un BUG del verificatore; una funzione che
non finisce entro il tetto dei passi, o un certificato accettato che il
lettore di qui non legge, è SUSPECT.
"""
import itertools
import os
import random
import re
import subprocess
import sys

PROGRAM, SEED, COUNT, WORK = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
CHECKER = sys.argv[5] if len(sys.argv) > 5 else None
rnd = random.Random(SEED)

SIZE = 7            # dimensione dei valori piccoli: costruttori e campi interi
PER_TYPE = 1500     # quanti valori piccoli di un tipo al più
TRIALS = 6000       # quante scelte di valori per enunciato al più
FIELD = {"Z": (-2, -1, 0, 1, 2), "N0": (0, 1, 2, 3)}
LETTER = {"Z": (-3, -2, -1, 0, 1, 2, 3), "N0": (0, 1, 2, 3), "N": (1, 2, 3)}
FUEL = 200000       # tetto dei passi di una valutazione
MUTANTS = 3         # alterazioni di ogni certificato
CASES_MUTANTS = 40  # alterazioni di uno con i casi sul valore di una chiamata


# ---------------------------------------------------------------------------
# Gli alberi delle espressioni: tuple con il tipo in testa.
# ---------------------------------------------------------------------------

def num(n):
    return ("num", n)


def var(x):
    return ("var", x)


def call(f, *args):
    return ("call", f, list(args))


def ctor(c, *args):
    return ("ctor", c, list(args))


def plus(*terms):
    out = terms[0]
    for t in terms[1:]:
        out = ("add", out, t)
    return out


def match(e, cases):
    return ("match", e, cases)


# ---------------------------------------------------------------------------
# La scrittura in LaTeX, nella notazione della sezione 5.17.
# ---------------------------------------------------------------------------

def op(name):
    return r"\operatorname{%s}" % name


def tex(e):
    k = e[0]
    if k == "num":
        return str(e[1]) if e[1] >= 0 else "(-%d)" % -e[1]
    if k == "var":
        return e[1]
    if k == "true":
        return r"\mathbf{true}"
    if k == "false":
        return r"\mathbf{false}"
    if k in ("call", "ctor"):
        return op(e[1]) + ("(" + ", ".join(tex(a) for a in e[2]) + ")" if e[2] else "")
    if k == "if":
        return r"(\mathbf{if}\ %s\ \mathbf{then}\ %s\ \mathbf{else}\ %s\ \mathbf{fi})" % (tex(e[1]), tex(e[2]), tex(e[3]))
    if k == "match":
        out = r"\mathbf{match}\ " + tex(e[1])
        for c, letters, body in e[2]:
            out += r"\ \mathbf{case}\ " + op(c) + ("(" + ", ".join(letters) + ")" if letters else "") + r" \mapsto " + tex(body)
        return out + r"\ \mathbf{end}"
    if k == "not":
        return r"\lnot (%s)" % tex(e[1])
    symbol = {"add": "+", "sub": "-", "mul": r"\cdot", "eq": "=", "ne": r"\ne", "lt": "<", "le": r"\le",
              "and": r"\land", "or": r"\lor", "implies": r"\implies", "iff": r"\iff"}[k]
    return "(%s %s %s)" % (tex(e[1]), symbol, tex(e[2]))


def top(e):
    # L'enunciato senza le parentesi esterne, come lo scrivono i libri.
    text = tex(e)
    return text[1:-1] if e[0] not in ("call", "ctor", "match", "num", "var", "not", "true", "false", "if") else text


def tex_set(s):
    return {"Z": r"\mathbb{Z}", "N0": r"\mathbb{N}_{0}"}.get(s) or op(s)


def tex_item(item):
    out = ""
    for name, ctors in item["types"]:
        out += r"\mathbf{datatype}\ %s = " % op(name)
        out += r" \mid ".join(op(c) + ("(" + ", ".join(tex_set(f) for f in fields) + ")" if fields else "") for c, fields in ctors)
        out += r";\ "
    groups = {}
    for letter, s in item["letters"]:
        groups.setdefault(s, []).append(letter)
    for s, letters in groups.items():
        out += r"\forall %s \in %s\ " % (", ".join(letters), tex_set(s))
    parts = []
    for f in item["functions"]:
        text = r"\mathbf{function}\ %s(%s) = %s" % (op(f["name"]), ", ".join(f["params"]), tex(f["body"]))
        if f.get("decreases"):
            text += r"\ \mathbf{decreases}\ " + f["decreases"]
        parts.append(text)
    for lemma in item["lemmas"]:
        text = r"\mathbf{lemma}\ %s(%s)" % (op(lemma["name"]), ", ".join(lemma["params"]))
        if lemma.get("requires"):
            text += r"\ \mathbf{requires}\ " + top(lemma["requires"])
        parts.append(text + r"\ \mathbf{ensures}\ " + top(lemma["ensures"]))
    if item["statement"] is not None:
        parts.append(top(item["statement"]))
    return out + r";\ ".join(parts)


# ---------------------------------------------------------------------------
# L'oracolo: la valutazione degli alberi, con i suoi valori.
# Un valore di un tipo è una tupla (costruttore, campi...).
# ---------------------------------------------------------------------------

class OutOfFuel(Exception):
    pass


def evaluate(e, env, functions, fuel):
    fuel[0] -= 1
    if fuel[0] < 0:
        raise OutOfFuel()
    k = e[0]
    if k == "num":
        return e[1]
    if k == "var":
        return env[e[1]]
    if k == "true":
        return True
    if k == "false":
        return False
    if k == "ctor":
        return (e[1],) + tuple(evaluate(a, env, functions, fuel) for a in e[2])
    if k == "call":
        f = functions[e[1]]
        args = [evaluate(a, env, functions, fuel) for a in e[2]]
        return evaluate(f["body"], dict(zip(f["params"], args)), functions, fuel)
    if k == "if":
        return evaluate(e[2] if evaluate(e[1], env, functions, fuel) else e[3], env, functions, fuel)
    if k == "match":
        value = evaluate(e[1], env, functions, fuel)
        for c, letters, body in e[2]:
            if c == value[0]:
                inner = dict(env)
                inner.update(zip(letters, value[1:]))
                return evaluate(body, inner, functions, fuel)
        raise AssertionError("a match without the case of its value")
    if k == "not":
        return not evaluate(e[1], env, functions, fuel)
    a = evaluate(e[1], env, functions, fuel)
    if k == "and":
        return a and evaluate(e[2], env, functions, fuel)
    if k == "or":
        return a or evaluate(e[2], env, functions, fuel)
    if k == "implies":
        return (not a) or evaluate(e[2], env, functions, fuel)
    b = evaluate(e[2], env, functions, fuel)
    return {"add": lambda: a + b, "sub": lambda: a - b, "mul": lambda: a * b, "eq": lambda: a == b,
            "ne": lambda: a != b, "lt": lambda: a < b, "le": lambda: a <= b, "iff": lambda: a == b}[k]()


def small_values(types):
    # I valori piccoli di ogni tipo, per dimensione: un costruttore conta 1,
    # un campo intero 1, un campo di un tipo la dimensione del suo valore.
    values = {name: [] for name, _ in types}
    by_size = {name: {} for name, _ in types}
    for size in range(1, SIZE + 1):
        for name, ctors in types:
            found = []
            for c, fields in ctors:
                for choice in fills(fields, size - 1, by_size):
                    found.append((c,) + tuple(choice))
            by_size[name][size] = found[:PER_TYPE]
            room = PER_TYPE - len(values[name])
            values[name].extend((v, size) for v in found[:max(room, 0)])
    return values


def fills(fields, left, by_size):
    if not fields:
        if left == 0:
            yield []
        return
    first, rest = fields[0], fields[1:]
    if first in FIELD:
        if left >= 1:
            for n in FIELD[first]:
                for tail in fills(rest, left - 1, by_size):
                    yield [n] + tail
        return
    for s in range(1, left + 1):
        for v in by_size[first].get(s, []):
            for tail in fills(rest, left - s, by_size):
                yield [v] + tail


def choices(letters, sets, values):
    # Le scelte di valori per le lettere, le più piccole prima; oltre TRIALS
    # un campione fisso.
    pools = []
    for x in letters:
        s = sets[x]
        pools.append([v for v in LETTER[s]] if s in LETTER else [v for v, _ in values[s]])
    total = 1
    for p in pools:
        total *= len(p)
    if total <= TRIALS:
        return list(itertools.product(*pools))
    pick = random.Random(SEED * 7919 + len(letters))
    out = list(itertools.islice(itertools.product(*[p[:6] for p in pools]), TRIALS // 2))
    out += [tuple(pick.choice(p) for p in pools) for _ in range(TRIALS - len(out))]
    return out


def claims(item):
    # I lemmi e l'enunciato, ognuno con le sue lettere e la sua condizione.
    out = []
    for lemma in item["lemmas"]:
        body = lemma["ensures"] if not lemma.get("requires") else ("implies", lemma["requires"], lemma["ensures"])
        out.append((lemma["name"], lemma["params"], body))
    if item["statement"] is not None:
        out.append((None, sorted(free_letters(item["statement"])), item["statement"]))
    return out


def free_letters(e, bound=frozenset()):
    k = e[0]
    if k == "var":
        return set() if e[1] in bound else {e[1]}
    if k in ("num", "true", "false"):
        return set()
    if k in ("call", "ctor"):
        return set().union(*[free_letters(a, bound) for a in e[2]]) if e[2] else set()
    if k == "match":
        out = free_letters(e[1], bound)
        for _, letters, body in e[2]:
            out |= free_letters(body, bound | set(letters))
        return out
    return set().union(*[free_letters(a, bound) for a in e[1:]])


def oracle(item, values):
    # Ritorna (controesempio, troppo lungo): il primo valore in cui un lemma
    # o l'enunciato è falso, come (nome, assegnamento), o None.
    sets = dict(item["letters"])
    functions = {f["name"]: f for f in item["functions"]}
    endless = False
    for name, letters, body in claims(item):
        for choice in choices(letters, sets, values):
            env = dict(zip(letters, choice))
            try:
                if not evaluate(body, env, functions, [FUEL]):
                    return (name, env), endless
            except OutOfFuel:
                endless = True
    return None, endless


# ---------------------------------------------------------------------------
# La lettura del controesempio scritto dal motore.
# ---------------------------------------------------------------------------

def read_value(text, at):
    # termine := intero | \operatorname{C} [ '(' termine { ', ' termine } ')' ]
    m = re.compile(r"\s*(-?\d+)").match(text, at)
    if m:
        return int(m.group(1)), m.end()
    m = re.compile(r"\s*\\operatorname\{([A-Za-z0-9']+)\}").match(text, at)
    if not m:
        raise ValueError(text[at:at + 40])
    name, at = m.group(1), m.end()
    fields = []
    if text.startswith("(", at):
        at += 1
        while True:
            v, at = read_value(text, at)
            fields.append(v)
            if text.startswith(", ", at):
                at += 2
            elif text.startswith(")", at):
                at += 1
                break
            else:
                raise ValueError(text[at:at + 40])
    return (name,) + tuple(fields), at


def read_counterexample(text):
    # "FALSE: counterexample $t = ...$, $y = 0$ (the lemma $\operatorname{L}$
    # is false there)": l'assegnamento e il nome del lemma (None per
    # l'enunciato).
    env = {}
    for m in re.finditer(r"\$([a-zA-Z]) = ", text):
        value, at = read_value(text, m.end())
        if not text.startswith("$", at):
            raise ValueError(text[at:at + 40])
        env[m.group(1)] = value
    lemma = re.search(r"\(the lemma \$\\operatorname\{([A-Za-z0-9']+)\}\$ is false there\)", text)
    return env, lemma.group(1) if lemma else None


# ---------------------------------------------------------------------------
# I generatori delle famiglie.
# ---------------------------------------------------------------------------

NAMES = ["Alpha", "Beta", "Gamma", "Delta", "Omega", "Kappa", "Sigma", "Theta", "Lambda", "Rho",
         "Tip", "Bin", "Fork", "Twig", "Root", "Stem", "Knot", "Bud", "Leaf", "Node"]
CASE_LETTERS = ["l", "r", "x", "w", "p", "q", "s", "d"]


def fresh_names(count):
    return rnd.sample(NAMES, count)


def tree_type(name, ctor_names):
    # Un costruttore di base, con un campo intero o no, e uno o due
    # costruttori ricorsivi con da uno a tre figli e al più un campo intero.
    base = (ctor_names[0], rnd.choice([[], [], ["Z"], ["N0"]]))
    ctors = [base]
    for c in ctor_names[1:]:
        fields = [name] * rnd.choice([1, 2, 2, 3])
        if rnd.random() < 0.5:
            fields.insert(rnd.randrange(len(fields) + 1), rnd.choice(["Z", "N0"]))
        ctors.append((c, fields))
    return (name, ctors)


def case_letters(fields):
    return CASE_LETTERS[:len(fields)]


def fold(fname, letter, tname, ctors, weights=None):
    # F(t) = c_C + somma dei figli (con un peso) + a volte k volte il campo intero.
    cases = []
    for c, fields in ctors:
        letters = case_letters(fields)
        constant = rnd.choice([0, 1, 1, 2, -1])
        weight = (weights or {}).get(c) or [rnd.choice([1, 1, 1, 2]) for _ in fields]
        k = rnd.choice([0, 1, 1, -1])
        terms = [num(constant)]
        for j, (f, x) in enumerate(zip(fields, letters)):
            if f == tname:
                child = call(fname, var(x))
                terms.append(child if weight[j] == 1 else ("mul", num(weight[j]), child))
            elif k:
                terms.append(var(x) if k == 1 else ("mul", num(k), var(x)))
        cases.append((c, letters, plus(*terms)))
    return {"name": fname, "params": [letter], "body": match(var(letter), cases)}


def permute(gname, letter, tname, ctors, how):
    # G ricostruisce ogni nodo con i figli permutati: "swap" li rovescia
    # (un'involuzione), "rotate" li ruota di uno, "same" li lascia.
    cases = []
    for c, fields in ctors:
        letters = case_letters(fields)
        children = [j for j, f in enumerate(fields) if f == tname]
        order = children[::-1] if how == "swap" else children[1:] + children[:1] if how == "rotate" else children
        args = []
        for j, (f, x) in enumerate(zip(fields, letters)):
            args.append(call(gname, var(letters[order[children.index(j)]])) if f == tname else var(x))
        cases.append((c, letters, ctor(c, *args)))
    return {"name": gname, "params": [letter], "body": match(var(letter), cases)}


def family_fold():
    names = fresh_names(4)
    t = tree_type(names[0], names[1:1 + rnd.choice([2, 3])])
    tname, ctors = t
    f = fold("F", "t", tname, ctors)
    symmetric = {c: [1] * len(fields) for c, fields in ctors}
    kind = rnd.choice(["mirror", "involution", "order", "positive", "mirror"])
    item = {"types": [t], "letters": [("t", tname)], "lemmas": [], "family": "fold." + kind}
    if kind == "mirror":
        how = rnd.choice(["swap", "rotate", "same"])
        if rnd.random() < 0.6:
            f = fold("F", "t", tname, ctors, symmetric)
        g = permute("G", "t", tname, ctors, how)
        shift = rnd.choice([0, 0, 0, 1])
        item["functions"] = [f, g]
        item["statement"] = ("eq", call("F", call("G", var("t"))), plus(call("F", var("t")), num(shift)) if shift else call("F", var("t")))
    elif kind == "involution":
        g = permute("G", "t", tname, ctors, rnd.choice(["swap", "swap", "rotate", "same"]))
        item["functions"] = [g]
        item["statement"] = ("eq", call("G", call("G", var("t"))), var("t"))
    elif kind == "order":
        h = fold("H", "t", tname, ctors)
        item["functions"] = [f, h]
        item["statement"] = ("le", call("F", var("t")), call("H", var("t")))
    else:
        item["functions"] = [f]
        item["statement"] = ("le", num(rnd.choice([0, 0, 1])), call("F", var("t")))
    return item


def list_functions(lname, nil, cons):
    app = {"name": "App", "params": ["a", "b"], "body": match(var("a"), [
        (nil, [], var("b")), (cons, ["x", "r"], ctor(cons, var("x"), call("App", var("r"), var("b"))))])}
    length = {"name": "Len", "params": ["a"], "body": match(var("a"), [
        (nil, [], num(0)), (cons, ["x", "r"], plus(num(1), call("Len", var("r"))))])}
    total = {"name": "Sum", "params": ["a"], "body": match(var("a"), [
        (nil, [], num(0)), (cons, ["x", "r"], plus(var("x"), call("Sum", var("r"))))])}
    rev = {"name": "Rev", "params": ["a"], "body": match(var("a"), [
        (nil, [], ctor(nil)), (cons, ["x", "r"], call("App", call("Rev", var("r")), ctor(cons, var("x"), ctor(nil))))])}
    return app, length, total, rev


def family_list():
    lname, nil, cons = fresh_names(3)
    t = (lname, [(nil, []), (cons, ["Z", lname])])
    app, length, total, rev = list_functions(lname, nil, cons)
    a, b, c = var("a"), var("b"), var("c")
    k = rnd.choice([0, 0, 0, 1, -1])
    shift = (lambda e: plus(e, num(k))) if k else (lambda e: e)
    swap = rnd.random() < 0.2
    kind = rnd.choice(["length", "sum", "assoc", "nil", "reverse", "revlength"])
    item = {"types": [t], "letters": [("a", lname), ("b", lname), ("c", lname)], "lemmas": [], "family": "list." + kind}
    if kind == "length":
        item["functions"] = [app, length]
        item["statement"] = ("eq", call("Len", call("App", a, b)), shift(plus(call("Len", b if swap else a), call("Len", b))))
    elif kind == "sum":
        item["functions"] = [app, total]
        item["statement"] = ("eq", call("Sum", call("App", a, b)), shift(plus(call("Sum", a), call("Sum", b))))
    elif kind == "assoc":
        item["functions"] = [app]
        item["statement"] = ("eq", call("App", call("App", a, b), c), call("App", a, call("App", c, b) if swap else call("App", b, c)))
    elif kind == "nil":
        item["functions"] = [app]
        item["statement"] = ("eq", call("App", a, ctor(nil)), b if swap else a)
    elif kind == "revlength":
        item["functions"] = [app, length, rev]
        if rnd.random() < 0.6:
            item["lemmas"].append({"name": "LenApp", "params": ["a", "b"],
                                   "ensures": ("eq", call("Len", call("App", a, b)), plus(call("Len", a), call("Len", b), num(rnd.choice([0, 0, 1]))))})
        item["statement"] = ("eq", call("Len", call("Rev", a)), shift(call("Len", a)))
    else:
        item["functions"] = [app, rev]
        if rnd.random() < 0.7:
            item["lemmas"] += [
                {"name": "AppNil", "params": ["a"], "ensures": ("eq", call("App", a, ctor(nil)), a)},
                {"name": "AppAssoc", "params": ["a", "b", "c"], "ensures": ("eq", call("App", call("App", a, b), c), call("App", a, call("App", b, c)))},
                {"name": "RevApp", "params": ["a", "b"], "ensures": ("eq", call("Rev", call("App", a, b)),
                                                                      call("App", call("Rev", a) if swap else call("Rev", b), call("Rev", a)))}]
        item["statement"] = ("eq", call("Rev", call("Rev", a)), a)
    return item


def family_member():
    tname, leaf, node = fresh_names(3)
    t = (tname, [(leaf, []), (node, ["Z", tname, tname])])
    y, tv = var("y"), var("t")
    mem = {"name": "Mem", "params": ["t", "y"], "body": match(tv, [
        (leaf, [], ("false",)), (node, ["x", "l", "r"], ("or", ("or", ("eq", var("x"), y), call("Mem", var("l"), y)), call("Mem", var("r"), y)))])}
    count = {"name": "Count", "params": ["t", "y"], "body": match(tv, [
        (leaf, [], num(0)), (node, ["x", "l", "r"], plus(("if", ("eq", var("x"), y), num(1), num(0)), call("Count", var("l"), y), call("Count", var("r"), y)))])}
    wrong = rnd.random() < 0.25
    bigger = (lambda a, b: ("if", ("le", a, b), a, b)) if wrong else (lambda a, b: ("if", ("le", a, b), b, a))
    maxf = {"name": "Max", "params": ["t"], "body": match(tv, [
        (leaf, [], num(0)), (node, ["x", "l", "r"], bigger(var("x"), bigger(call("Max", var("l")), call("Max", var("r")))))])}
    kind = rnd.choice(["max", "count"])
    item = {"types": [t], "letters": [("t", tname), ("y", "Z")], "lemmas": [], "family": "member." + kind}
    if kind == "max":
        item["functions"] = [mem, maxf]
        item["statement"] = ("implies", call("Mem", tv, y), (rnd.choice(["le", "le", "lt"]), y, call("Max", tv)))
    else:
        item["functions"] = [mem, count]
        item["statement"] = ("iff", call("Mem", tv, y), ("lt", num(rnd.choice([0, 0, 1])), call("Count", tv, y)))
    return item


def family_unary():
    uname, zero, suc = fresh_names(3)
    t = (uname, [(zero, []), (suc, [uname])])
    x, y = var("x"), var("y")
    add = {"name": "Add", "params": ["x", "y"], "body": match(y, [(zero, [], x), (suc, ["b"], ctor(suc, call("Add", x, var("b"))))])}
    val = {"name": "Val", "params": ["x"], "body": match(x, [(zero, [], num(0)), (suc, ["b"], plus(num(1), call("Val", var("b"))))])}
    k = rnd.choice([0, 0, 1])
    kind = rnd.choice(["value", "zero", "left"])
    item = {"types": [t], "letters": [("x", uname), ("y", uname)], "lemmas": [], "family": "unary." + kind}
    if kind == "value":
        item["functions"] = [add, val]
        item["statement"] = ("eq", call("Val", call("Add", x, y)), plus(call("Val", x), call("Val", y), num(k)) if k else plus(call("Val", x), call("Val", y)))
    elif kind == "zero":
        item["functions"] = [add]
        item["statement"] = ("eq", call("Add", x, ctor(zero)), ctor(suc, x) if k else x)
    else:
        item["functions"] = [add]
        item["statement"] = ("eq", call("Add", ctor(zero), x), ctor(suc, x) if k else x)
    return item


def random_int(depth, letters):
    # Un'espressione intera a caso con le funzioni F, H e le lettere.
    if depth == 0 or rnd.random() < 0.3:
        return rnd.choice([num(rnd.randint(-2, 3)), call(rnd.choice(["F", "H"]), var(rnd.choice(letters)))])
    return (rnd.choice(["add", "sub", "add"]), random_int(depth - 1, letters), random_int(depth - 1, letters))


def family_random():
    names = fresh_names(4)
    t = tree_type(names[0], names[1:3])
    tname, ctors = t
    f = fold("F", "t", tname, ctors)
    h = fold("H", "t", tname, ctors)
    rel = rnd.choice(["eq", "le", "lt", "ne"])
    statement = (rel, random_int(2, ["t", "u"]), random_int(2, ["t", "u"]))
    if rnd.random() < 0.3:
        statement = ("implies", ("le", random_int(1, ["t", "u"]), random_int(1, ["t", "u"])), statement)
    return {"types": [t], "letters": [("t", tname), ("u", tname)], "lemmas": [], "functions": [f, h],
            "statement": statement, "family": "random." + rel}


def subterms(e):
    # Tutti i sottoalberi di e, e compreso.
    yield e
    if e[0] in ("call", "ctor"):
        for a in e[2]:
            yield from subterms(a)
    elif e[0] == "match":
        yield from subterms(e[1])
        for _, _, body in e[2]:
            yield from subterms(body)
    else:
        for part in e[1:]:
            if isinstance(part, tuple):
                yield from subterms(part)


def calls(body, name):
    return any(t[0] == "call" and t[1] == name for t in subterms(body))


def family_no_base():
    # Un tipo in cui ogni costruttore chiede un valore del tipo stesso: non
    # ha valori finiti, e una piega su di esso non va mai usata.
    names = fresh_names(3)
    name, ctors = tree_type(names[0], names[1:3])
    ctors = [(c, fields if name in fields else fields + [name]) for c, fields in ctors]
    f = fold("F", "t", name, ctors)
    return {"types": [(name, ctors)], "letters": [("t", name)], "lemmas": [], "functions": [f],
            "statement": ("eq", call("F", var("t")), plus(call("F", var("t")), num(1))), "family": "no-base"}


def corrupt(item):
    # Guasta una definizione: la voce deve essere rifiutata. Ritorna la voce
    # guastata e il nome del guasto.
    recursive = [f for f in item["functions"] if f["body"][0] == "match" and calls(f["body"], f["name"])]
    options = ["no-finite-value"]
    if recursive:
        options += ["self-call", "missing-case", "repeated-case", "built-argument", "wrong-decreases"]
    how = rnd.choice(options)
    # Solo le liste hanno una funzione che chiama la prima: lì il guasto
    # della chiamata in avanti si sceglie una volta su due, perché non resti
    # raro.
    if any(calls(g["body"], item["functions"][0]["name"]) for g in item["functions"][1:]) and rnd.random() < 0.5:
        how = "forward-call"
    if how == "no-finite-value":
        return family_no_base(), how
    if how == "forward-call":
        item["functions"].append(item["functions"].pop(0))
        return item, how
    f = rnd.choice(recursive)
    scrutinee, cases = f["body"][1][1], f["body"][2]
    others = [p for p in f["params"] if p != scrutinee]
    if how == "wrong-decreases" and not others:
        how = "self-call"
    if how == "missing-case":
        cases.pop(rnd.randrange(len(cases)))
    elif how == "repeated-case":
        cases.insert(0, cases[rnd.randrange(len(cases))])
    elif how == "wrong-decreases":
        f["decreases"] = rnd.choice(others)
    else:
        # L'argomento di una chiamata ricorsiva, al posto della lettera del
        # \mathbf{match}, diventa quella lettera stessa (self-call) o il
        # costruttore del caso ricostruito con le sue lettere
        # (built-argument): in nessuno dei due è una parte propria.
        position = f["params"].index(scrutinee)
        for index, (c, letters, body) in enumerate(cases):
            if calls(body, f["name"]):
                argument = var(scrutinee) if how == "self-call" else ctor(c, *[var(x) for x in letters])
                cases[index] = (c, letters, replace_call(body, f["name"], position, argument))
                break
    return item, how


def replace_call(e, name, position, argument):
    # La prima chiamata a name riceve argument al posto position.
    done = [False]

    def walk(e):
        if not isinstance(e, tuple):
            return e
        if e[0] == "call" and e[1] == name and not done[0]:
            done[0] = True
            args = list(e[2])
            args[position] = argument
            return ("call", name, args)
        if e[0] in ("call", "ctor"):
            return (e[0], e[1], [walk(a) for a in e[2]])
        if e[0] == "match":
            return ("match", walk(e[1]), [(c, ls, walk(b)) for c, ls, b in e[2]])
        return tuple(walk(p) if isinstance(p, tuple) else p for p in e)
    return walk(e)


def conditional(c, a, b):
    return ("if", c, a, b)


def family_pair():
    # Una funzione che restituisce una coppia (o un valore opzionale), e un
    # enunciato sulle sue parti, a volte con una costante o un elemento
    # sbagliati.
    lname, nil, cons, pname, of = fresh_names(5)
    a, r, x, y, j, m = var("a"), var("r"), var("x"), var("y"), var("j"), var("m")
    app, length, total, rev = list_functions(lname, nil, cons)
    count = {"name": "Count", "params": ["a", "z"], "body": match(a, [
        (nil, [], num(0)), (cons, ["x", "r"], plus(conditional(("eq", x, var("z")), num(1), num(0)), call("Count", r, var("z"))))])}
    k = rnd.choice([0, 0, 0, 1])
    shift = (lambda e: plus(e, num(k))) if k else (lambda e: e)
    kind = rnd.choice(["totals", "partition", "least", "halves", "found"])
    fields = {"totals": ["Z", "Z"], "partition": [lname, lname], "least": ["Z", lname], "halves": [lname, lname], "found": None}[kind]
    types = [(lname, [(nil, []), (cons, ["Z", lname])])]
    types.append((pname, [(of, fields)]) if fields else (pname, [(of, []), (of + "s", ["Z"])]))
    item = {"types": types, "letters": [("a", lname), ("y", "Z"), ("z", "Z")], "lemmas": [], "family": "pair." + kind}
    opened = lambda e, body: match(e, [(of, ["j", "m"], body)])
    if kind == "totals":
        both = {"name": "Both", "params": ["a"], "body": match(a, [
            (nil, [], ctor(of, num(0), num(0))),
            (cons, ["x", "r"], opened(call("Both", r), ctor(of, plus(x, j), plus(num(1), m))))])}
        item["functions"] = [total, length, both]
        item["statement"] = rnd.choice([
            ("eq", call("Both", a), ctor(of, call("Sum", a), shift(call("Len", a)))),
            opened(call("Both", a), ("eq", j, shift(call("Sum", a)))),
            opened(call("Both", a), ("le", num(k), m))])
        return item
    if kind == "found":
        # Il primo elemento sopra y, se c'è.
        some = of + "s"
        above = ("le", y, x) if rnd.random() < 0.3 else ("lt", y, x)
        find = {"name": "Find", "params": ["a", "y"], "body": match(a, [
            (nil, [], ctor(of)), (cons, ["x", "r"], conditional(above, ctor(some, x), call("Find", r, y)))])}
        item["functions"] = [count, find]
        item["statement"] = match(call("Find", a, y), [
            (of, [], rnd.choice([("true",), ("implies", ("lt", y, var("z")), ("eq", call("Count", a, var("z")), num(k)))])),
            (some, ["j"], rnd.choice([("lt", y, j), ("lt", num(k), call("Count", a, j))]))])
        return item
    if kind == "partition":
        halves = {"name": "Part", "params": ["a", "y"], "body": match(a, [
            (nil, [], ctor(of, ctor(nil), ctor(nil))),
            (cons, ["x", "r"], opened(call("Part", r, y), conditional((rnd.choice(["le", "lt"]), x, y), ctor(of, ctor(cons, x, j), m), ctor(of, j, ctor(cons, x, m)))))])}
        whole = call("Part", a, y)
    elif kind == "halves":
        halves = {"name": "Halves", "params": ["a"], "body": match(a, [
            (nil, [], ctor(of, ctor(nil), ctor(nil))), (cons, ["x", "r"], opened(call("Halves", r), ctor(of, ctor(cons, x, m), j)))])}
        whole = call("Halves", a)
    else:
        kept = x if rnd.random() < 0.8 else y
        halves = {"name": "Least", "params": ["y", "a"], "body": match(a, [
            (nil, [], ctor(of, y, ctor(nil))),
            (cons, ["x", "r"], conditional(("le", y, x), opened(call("Least", y, r), ctor(of, j, ctor(cons, kept, m))),
                                           opened(call("Least", x, r), ctor(of, j, ctor(cons, y, m)))))])}
        whole = call("Least", y, a)
    f, extra = rnd.choice([(length, []), (total, []), (count, [var("z")])])
    if kind == "least":
        item["functions"] = [f, halves]
        first = {"Len": num(1), "Sum": j}.get(f["name"], conditional(("eq", j, var("z")), num(1), num(0)))
        given = call(f["name"], ctor(cons, y, a), *extra)
        item["statement"] = opened(whole, rnd.choice([("eq", shift(plus(first, call(f["name"], m, *extra))), given), (rnd.choice(["le", "le", "lt"]), j, y)]))
    else:
        item["functions"] = [f, halves]
        item["statement"] = opened(whole, ("eq", shift(plus(call(f["name"], j, *extra), call(f["name"], m, *extra))), call(f["name"], a, *extra)))
    return item


def family_accumulator():
    lname, nil, cons = fresh_names(3)
    a, b, r, x, n = var("a"), var("b"), var("r"), var("x"), var("n")
    app, length, total, rev = list_functions(lname, nil, cons)
    k = rnd.choice([0, 0, 0, 1])
    kind = rnd.choice(["length", "sum", "reverse"])
    item = {"types": [(lname, [(nil, []), (cons, ["Z", lname])])], "letters": [("a", lname), ("b", lname), ("n", "Z")], "lemmas": [], "family": "accumulator." + kind}
    if kind == "reverse":
        fast = {"name": "Fast", "params": ["a", "b"], "body": match(a, [(nil, [], b), (cons, ["x", "r"], call("Fast", r, ctor(cons, x, b)))])}
        item["functions"] = [app, rev, fast]
        whole = rnd.random() < 0.6
        end = b if whole else ctor(nil)
        right = call("App", call("Rev", a), b) if whole else call("Rev", a)
        if k:
            right = call("App", a, end)
        item["statement"] = ("eq", call("Fast", a, end), right)
        return item
    plain = length if kind == "length" else total
    fast = {"name": "Fast", "params": ["a", "n"], "body": match(a, [
        (nil, [], n), (cons, ["x", "r"], call("Fast", r, plus(n, num(1) if kind == "length" else x)))])}
    item["functions"] = [plain, fast]
    start = rnd.choice([n, num(0), num(2)])
    right = plus(call(plain["name"], a), start, num(k)) if k or start != num(0) else call(plain["name"], a)
    item["statement"] = ("eq", call("Fast", a, start), right)
    return item


def family_sorting():
    lname, nil, cons = fresh_names(3)
    a, r, x, y, q, z = var("a"), var("r"), var("x"), var("y"), var("q"), var("z")
    app, length, total, rev = list_functions(lname, nil, cons)
    broken = rnd.choice(["", "", "", "order", "lost"])
    first = ("le", y, x) if broken != "order" else ("le", x, y)
    insert = {"name": "Insert", "params": ["y", "a"], "body": match(a, [
        (nil, [], ctor(cons, y, ctor(nil))),
        (cons, ["x", "r"], conditional(first, ctor(cons, y, r if broken == "lost" else ctor(cons, x, r)), ctor(cons, x, call("Insert", y, r))))])}
    sort = {"name": "Sort", "params": ["a"], "body": match(a, [(nil, [], ctor(nil)), (cons, ["x", "r"], call("Insert", x, call("Sort", r)))])}
    ordered = {"name": "Sorted", "params": ["a"], "body": match(a, [
        (nil, [], ("true",)), (cons, ["x", "r"], match(r, [(nil, [], ("true",)), (cons, ["q", "s"], ("and", ("le", x, q), call("Sorted", r)))]))])}
    count = {"name": "Count", "params": ["a", "z"], "body": match(a, [
        (nil, [], num(0)), (cons, ["x", "r"], plus(conditional(("eq", x, z), num(1), num(0)), call("Count", r, z)))])}
    kind = rnd.choice(["length", "sum", "count", "sorted", "insert"])
    item = {"types": [(lname, [(nil, []), (cons, ["Z", lname])])], "letters": [("a", lname), ("y", "Z"), ("z", "Z")], "lemmas": [], "family": "sorting." + kind}
    if kind in ("length", "sum", "count"):
        f, extra = {"length": (length, []), "sum": (total, []), "count": (count, [z])}[kind]
        item["functions"] = [f, insert, sort]
        item["statement"] = ("eq", call(f["name"], call("Sort", a), *extra), call(f["name"], a, *extra))
    elif kind == "sorted":
        item["functions"] = [insert, sort, ordered]
        item["statement"] = call("Sorted", call("Sort", a))
    else:
        item["functions"] = [insert, ordered]
        item["statement"] = ("implies", call("Sorted", a), call("Sorted", call("Insert", y, a)))
    return item


FAMILIES = [family_fold, family_fold, family_list, family_member, family_unary, family_random,
            family_pair, family_pair, family_accumulator, family_sorting]


def generate():
    item = rnd.choice(FAMILIES)()
    item["broken"] = None
    if rnd.random() < 0.15:
        item, how = corrupt(item)
        item["broken"] = how
        item["family"] = "refused." + how
    used = set()
    for f in item["functions"]:
        used |= set(f["params"])
    for lemma in item["lemmas"]:
        used |= set(lemma["params"])
    if item["statement"] is not None:
        used |= free_letters(item["statement"])
    item["letters"] = [(x, s) for x, s in item["letters"] if x in used]
    return item


# ---------------------------------------------------------------------------
# La seconda parte: i certificati alterati e il loro oracolo.
# Un termine del certificato è un intero, una parola o una lista
# [operatore, argomenti...].
# ---------------------------------------------------------------------------

def read_term(tokens, at):
    if tokens[at] == "(":
        out, at = [], at + 1
        while tokens[at] != ")":
            term, at = read_term(tokens, at)
            out.append(term)
        return out, at + 1
    word = tokens[at]
    return (int(word) if re.fullmatch(r"-?\d+", word) else word), at + 1


def term(text):
    tokens = re.findall(r"\(|\)|[^\s()]+", text)
    value, at = read_term(tokens, 0)
    if at != len(tokens):
        raise ValueError(text)
    return value


def read_sort(text):
    value = term(text)
    if isinstance(value, list):
        if value[0] != "data" or len(value) != 2:
            raise ValueError(text)
        return value[1]
    return {"int": "Z", "nat": "N0", "pos": "N", "bool": "B"}[value]


def read_certificate(text):
    # I tipi, i costruttori (numerati insieme), le funzioni e gli enunciati
    # di un certificato datatypes; le righe dell'albero e dei blocchi
    # numbers si saltano.
    cert = {"types": [], "ctors": [], "functions": [], "claims": []}
    current, inside = None, False
    for line in text.splitlines()[1:]:
        head, _, rest = line.partition(" ")
        if inside:
            inside = head != "end"
            continue
        if head == "numbers":
            inside = True
        elif head == "datatype":
            cert["types"].append([])
        elif head == "constructor":
            name, _, fields = rest.partition(" ")
            sorts = [read_sort(f) for f in re.findall(r"\(data \d+\)|\w+", fields)]
            cert["types"][-1].append(len(cert["ctors"]))
            cert["ctors"].append(sorts)
        elif head == "function":
            current = {"params": [], "sorts": [], "body": None}
            cert["functions"].append(current)
        elif head == "param":
            letter, _, sort = rest.partition(" ")
            current["params"].append(int(letter))
            current["sorts"].append(read_sort(sort))
        elif head == "claim":
            current = {"vars": [], "body": None, "mode": None, "values": {}}
            cert["claims"].append(current)
        elif head == "var":
            letter, _, sort = rest.partition(" ")
            current["vars"].append((int(letter), read_sort(sort)))
        elif head == "body":
            current["body"] = term(rest)
        elif head in ("holds", "fails"):
            current["mode"] = head
        elif head == "value":
            letter, _, value = rest.partition(" ")
            current["values"][int(letter)] = term(value)
    return cert


def cert_value(v):
    # Un valore scritto nel certificato: un intero, o (ctor C campi...).
    if isinstance(v, int):
        return v
    if isinstance(v, list) and v and v[0] == "ctor":
        return (v[1],) + tuple(cert_value(f) for f in v[2:])
    raise ValueError(v)


def cert_evaluate(t, env, cert, fuel):
    fuel[0] -= 1
    if fuel[0] < 0:
        raise OutOfFuel()
    if isinstance(t, int):
        return t
    if t == "true":
        return True
    if t == "false":
        return False
    k, args = t[0], t[1:]
    if k == "var":
        return env[args[0]]
    if k == "ctor":
        return (args[0],) + tuple(cert_evaluate(a, env, cert, fuel) for a in args[1:])
    if k == "call":
        f = cert["functions"][args[0]]
        values = [cert_evaluate(a, env, cert, fuel) for a in args[1:]]
        return cert_evaluate(f["body"], dict(zip(f["params"], values)), cert, fuel)
    if k == "if":
        return cert_evaluate(args[1] if cert_evaluate(args[0], env, cert, fuel) else args[2], env, cert, fuel)
    if k == "match":
        value = cert_evaluate(args[0], env, cert, fuel)
        for case in args[1:]:
            if case[1] == value[0]:
                inner = dict(env)
                inner.update(zip(case[2:-1], value[1:]))
                return cert_evaluate(case[-1], inner, cert, fuel)
        raise ValueError("a match without the case of its value")
    if k == "neg":
        return -cert_evaluate(args[0], env, cert, fuel)
    if k == "not":
        return not cert_evaluate(args[0], env, cert, fuel)
    a = cert_evaluate(args[0], env, cert, fuel)
    if k == "and":
        return a and cert_evaluate(args[1], env, cert, fuel)
    if k == "or":
        return a or cert_evaluate(args[1], env, cert, fuel)
    if k == "implies":
        return (not a) or cert_evaluate(args[1], env, cert, fuel)
    b = cert_evaluate(args[1], env, cert, fuel)
    return {"add": lambda: a + b, "sub": lambda: a - b, "mul": lambda: a * b, "=": lambda: a == b,
            "neq": lambda: a != b, "less": lambda: a < b, "lesseq": lambda: a <= b, "iff": lambda: a == b}[k]()


def in_sort(v, sort, cert):
    if sort in ("Z", "N0", "N"):
        return isinstance(v, int) and not isinstance(v, bool) and v >= {"Z": v, "N0": 0, "N": 1}[sort]
    if sort == "B" or not isinstance(v, tuple) or not 0 <= v[0] < len(cert["ctors"]) or v[0] not in cert["types"][sort]:
        return False
    fields = cert["ctors"][v[0]]
    return len(fields) == len(v) - 1 and all(in_sort(f, s, cert) for f, s in zip(v[1:], fields))


def cert_oracle(cert):
    # Il primo problema del certificato accettato, o None.
    types = [(k, [(c, [s for s in cert["ctors"][c]]) for c in ctors]) for k, ctors in enumerate(cert["types"])]
    values = small_values(types)
    for number, claim in enumerate(cert["claims"]):
        if claim["mode"] == "fails":
            env = {x: cert_value(claim["values"].get(x)) for x, _ in claim["vars"]}
            if not all(in_sort(env[x], sort, cert) for x, sort in claim["vars"]):
                return "BUG: a value of the counterexample of claim %d is outside its set" % number
            if cert_evaluate(claim["body"], env, cert, [FUEL]):
                return "BUG: claim %d holds at the counterexample %s" % (number, env)
            continue
        letters = [x for x, _ in claim["vars"]]
        sets = dict(claim["vars"])
        for choice in choices(letters, sets, values):
            env = dict(zip(letters, choice))
            if not cert_evaluate(claim["body"], env, cert, [FUEL]):
                return "BUG: claim %d is false at %s" % (number, env)
    return None


NEIGHBOURS = [("less", "lesseq"), ("add", "sub"), ("and", "or"), ("=", "neq"), ("implies", "iff"),
              ("int", "nat"), ("true", "false"), ("holds", "fails")]


def mutate(text):
    # Una alterazione a caso di una riga dopo l'intestazione.
    lines = text.splitlines()
    at = rnd.randrange(1, len(lines))
    # I casi sul valore di una chiamata sono poche righe tra molte: metà delle
    # alterazioni va lì, o sulle righe case che li seguono.
    tree = [j for j, line in enumerate(lines) if line.startswith(("cases ", "case "))]
    if any(lines[j].startswith("cases ") for j in tree) and rnd.random() < 0.5:
        at = rnd.choice(tree)
    tokens = re.findall(r"\(|\)|[^\s()]+", lines[at])
    how = rnd.choice(["number", "number", "operator", "letter", "delete", "repeat", "swap"])
    numbers = [j for j, w in enumerate(tokens) if re.fullmatch(r"-?\d+", w)]
    words = [j for j, w in enumerate(tokens) if any(w in pair for pair in NEIGHBOURS)]
    if how in ("number", "letter") and numbers:
        j = rnd.choice(numbers)
        tokens[j] = str(int(tokens[j]) + rnd.choice([-2, -1, 1, 2]) if how == "number" else rnd.randrange(0, 12))
    elif how == "operator" and words:
        j = rnd.choice(words)
        pair = [p for p in NEIGHBOURS if tokens[j] in p][0]
        tokens[j] = pair[1 - pair.index(tokens[j])]
    elif how == "delete":
        del lines[at]
        return "\n".join(lines) + "\n"
    elif how == "repeat":
        lines.insert(at, lines[at])
        return "\n".join(lines) + "\n"
    elif at + 1 < len(lines):
        lines[at], lines[at + 1] = lines[at + 1], lines[at]
        return "\n".join(lines) + "\n"
    else:
        return text
    lines[at] = re.sub(r"\( ", "(", re.sub(r" \)", ")", " ".join(tokens)))
    return "\n".join(lines) + "\n"


def mutate_certificates(text):
    parts = [p for p in re.split(r"(?m)^(?=certificate )", text) if p.startswith("certificate datatypes")]
    path = os.path.join(WORK, "mutant_%d.cert" % SEED)
    tally = {}
    for original in parts:
        for _ in range(CASES_MUTANTS if "\ncases " in original else MUTANTS):
            altered = mutate(original)
            if altered == original:
                continue
            with open(path, "w", encoding="utf-8") as out:
                out.write(altered)
            result = subprocess.run([CHECKER, path], capture_output=True, text=True, timeout=600)
            answer = re.search(r"\d+\. (ACCEPTED|REJECTED|[A-Z ]+)", result.stdout)
            answer = answer.group(1) if answer else "no answer"
            tally[answer] = tally.get(answer, 0) + 1
            if answer != "ACCEPTED":
                continue
            try:
                problem = cert_oracle(read_certificate(altered))
            except OutOfFuel:
                problem = "SUSPECT: accepted, but an evaluation exceeds %d steps here" % FUEL
            except (ValueError, KeyError, IndexError, TypeError):
                problem = "SUSPECT: accepted, but the certificate is not readable here"
            if problem:
                print("%s\n%s" % (problem, altered))
    print("certificates seed %d: %d altered from %d," % (SEED, sum(tally.values()), len(parts)),
          ", ".join("%s=%d" % kv for kv in sorted(tally.items())))


# ---------------------------------------------------------------------------
# Il confronto.
# ---------------------------------------------------------------------------

def answers(path, count, certificates):
    result = subprocess.run([PROGRAM, "--certificates", certificates, path], capture_output=True, text=True, timeout=7200)
    lines = [line.split(". ", 1)[1] for line in result.stdout.splitlines() if re.match(r"\s+\d+\. ", line)]
    if len(lines) != count:
        print("BUG: the program answered %d of %d items (exit %d)\n%s" % (len(lines), count, result.returncode,
                                                                            result.stdout[-2000:] + result.stderr[-2000:]))
        sys.exit(1)
    return lines


def main():
    os.makedirs(WORK, exist_ok=True)
    items = [generate() for _ in range(COUNT)]
    path = os.path.join(WORK, "datatypes_%d.tex" % SEED)
    with open(path, "w", encoding="utf-8") as out:
        out.write("\\begin{enumerate}\n")
        for item in items:
            out.write("\\item $\\displaystyle %s$\n" % tex_item(item))
        out.write("\\end{enumerate}\n")

    certificates = os.path.join(WORK, "datatypes_%d.cert" % SEED)
    tally = {}
    for number, (text, item) in enumerate(zip(answers(path, COUNT, certificates), items), 1):
        verdict = re.match(r"(PROVED|FALSE|NOT PROVED|UNSUPPORTED)", text)
        verdict = verdict.group(1) if verdict else text.split(":", 1)[0]
        problem, found = None, None
        if item["broken"]:
            if verdict != "UNSUPPORTED":
                problem = "BUG: a definition that is not well founded or not exhaustive was used (%s)" % item["broken"]
        else:
            values = small_values(item["types"])
            (found, endless) = oracle(item, values)
            if verdict == "PROVED" and found:
                problem = "BUG: proved, but %s is false at %s" % (found[0] or "the statement", found[1])
            elif verdict == "PROVED" and endless:
                problem = "SUSPECT: proved, but an evaluation exceeds %d steps here" % FUEL
            elif verdict == "FALSE":
                try:
                    env, lemma = read_counterexample(text)
                    target = [c for c in claims(item) if c[0] == lemma]
                    name, letters, body = target[0]
                    functions = {f["name"]: f for f in item["functions"]}
                    if not set(letters) <= set(env) or not set(env) <= set(dict(item["letters"])):
                        problem = "BUG: the counterexample does not give a value to each letter of %s" % (lemma or "the statement")
                    elif evaluate(body, env, functions, [FUEL]):
                        problem = "BUG: refuted, but %s holds at %s" % (lemma or "the statement", env)
                except (ValueError, IndexError):
                    problem = "SUSPECT: the counterexample is not readable here"
                except OutOfFuel:
                    problem = "SUSPECT: the counterexample exceeds %d steps here" % FUEL
            elif verdict == "NOT PROVED" and found:
                problem = "NOTE: not proved, but the window finds %s false at %s" % (found[0] or "the statement", found[1])
            elif verdict == "UNSUPPORTED":
                problem = "NOTE: the generator wrote an item that the program does not read"
            if "checker rejected" in text:
                problem = "SUSPECT: the checker rejected a certificate of the engine"
        key = (item["family"], "broken" if item["broken"] else "false" if found else "fine", verdict)
        tally[key] = tally.get(key, 0) + 1
        if problem:
            print("%s\n   %d (%s): %s\n   %s" % (problem, number, item["family"], tex_item(item), text[:400]))
    print("datatypes seed %d:" % SEED, ", ".join("%s/%s/%s=%d" % (f, o, v, n) for (f, o, v), n in sorted(tally.items())))
    if CHECKER:
        with open(certificates, encoding="utf-8") as source:
            mutate_certificates(source.read())


main()
