"""Fuzzing differenziale delle trasformazioni di programmi (capitoli C50-C53
di main.c, capitolo 204 di checker.c).

Uso:
    python3 -I fuzz_transformations.py <mathresearcher> <checker> <seme> <quante> <cartella di lavoro>

Genera programmi a caso nel frammento delle trasformazioni (assegnamenti,
anche con quozienti e resti per una lettera che può valere zero, cicli
contati su array con il corpo a punto, nidi di due cicli sulla cella
i C + j, rami, cicli con un ramo dentro) e una richiesta

    \\forall ...\\ \\mathbf{transform}\\ \\operatorname{regola}\\ \\mathbf{observing}\\ ...\\ \\{\\mathbf{true}\\}\\ C\\ \\{\\mathbf{true}\\}

con una delle regole (le tredici, difference, e casesplit seguito da
parteval e fold), o una richiesta \\mathbf{optimize} (la ricerca sulle
regole, paragrafo C52.1), il cui risultato si controlla allo stesso modo. Una richiesta su quattro (dall'opt3) dichiara una
funzione ricorsiva F(n) = if B then A else P, con P una combinazione a caso
della chiamata e di una parte N (associativa con un'identità, o no, o con
due chiamate), anche con la chiamata nel ramo then, e chiede tailrec, da
solo o con copies prima e dce o fold dopo. Fa decidere il file a mathresearcher --cs
con --certificates, e per ogni voce risolta prende dal certificato
program-transform il programma finale (la notazione a parentesi del
certificato, molto più semplice da leggere del LaTeX).

L'oracolo è un interprete scritto qui (con le chiamate: il corpo della
funzione generata, calcolato con il parametro uguale all'argomento), con gli interi di Python e la
semantica del nucleo (quoziente e resto euclidei, un quoziente per zero o
una cella fuori dall'array fanno fallire l'esecuzione, i connettivi da
sinistra): esegue il programma generato (il suo albero, non il testo che il
motore ha letto) e il programma finale del certificato da molti ingressi a
caso, e confronta l'esito (finito, fallito) e le lettere osservate. Non usa
nulla del motore né del verificatore.

  - BUG: una voce risolta, con il certificato accettato, dove le due
    esecuzioni differiscono: il motore e il verificatore hanno accettato
    una trasformazione falsa; oppure un certificato alterato (un numero
    cambiato, due comandi scambiati, un comando tolto nel programma finale)
    accettato da checker dove l'oracolo vede una differenza.
  - SUSPECT: una voce non risolta (la riga del verdetto lo dice), o un
    certificato del motore che checker da solo non accetta.

Nessuna differenza nella finestra non dimostra nulla: gli ingressi sono
finiti. I file vanno nella cartella di lavoro, mai nel repository.
"""

import os
import random
import re
import subprocess
import sys

sys.setrecursionlimit(20000)

SCALARS = "nxyrsuvw"
RULES = ["fold", "copies", "cse", "dce", "licm", "unroll", "peel", "unswitch", "fusion", "fission", "interchange", "tile", "strength",
         "difference", "casesplit", "parteval"]


# --- Gli alberi, comuni al generatore e al lettore dei certificati ---------
# Espressioni: ("num", v), ("var", x), ("neg", e), (op, a, b) con op in
# + - * div mod xor, ("^", e, k), ("read", a, e), ("ite", c, a, b).
# Condizioni: ("true",), ("false",), (rel, a, b), ("and"|"or"|"implies", c, d).
# Comandi: ("assign", [x...], [e...]), ("store", a, i, e), ("if", c, B, B),
# ("while", c, B); un blocco è una lista di comandi.

class Fail(Exception):
    pass


class OutOfSteps(Exception):
    pass


# Le funzioni dichiarate della voce che si esegue: nome -> (parametro, corpo).
FUNCTIONS = {}
DEPTH = [0]


def euclid(a, b):
    if b == 0:
        raise Fail()
    r = a % abs(b)
    return (a - r) // b, r


def value(e, s):
    k = e[0]
    if k == "num":
        return e[1]
    if k == "var":
        return s[e[1]]
    if k == "len":
        return len(s[e[1]])
    if k == "neg":
        return -value(e[1], s)
    if k == "read":
        i = value(e[2], s)
        arr = s[e[1]]
        if not 0 <= i < len(arr):
            raise Fail()
        return arr[i]
    if k == "ite":
        return value(e[2], s) if holds(e[1], s) else value(e[3], s)
    if k == "call":
        # Una ricorsione troppo profonda è un'esecuzione che non arriva in
        # fondo, come un ciclo troppo lungo.
        param, body = FUNCTIONS[e[1]]
        argument = value(e[2][0], s)
        DEPTH[0] += 1
        if DEPTH[0] > 300:
            raise OutOfSteps()
        try:
            return value(body, {param: argument})
        finally:
            DEPTH[0] -= 1
    if k == "^":
        return value(e[1], s) ** e[2]
    a = value(e[1], s)
    b = value(e[2], s)
    if k == "+":
        return a + b
    if k == "-":
        return a - b
    if k == "*":
        return a * b
    if k == "div":
        return euclid(a, b)[0]
    if k == "mod":
        return euclid(a, b)[1]
    if k == "xor":
        return a ^ b
    raise ValueError(k)


def holds(c, s):
    k = c[0]
    if k == "true":
        return True
    if k == "false":
        return False
    if k == "and":
        return holds(c[1], s) and holds(c[2], s)
    if k == "or":
        return holds(c[1], s) or holds(c[2], s)
    if k == "implies":
        return (not holds(c[1], s)) or holds(c[2], s)
    a, b = value(c[1], s), value(c[2], s)
    return {"=": a == b, "!=": a != b, "<": a < b, "<=": a <= b, ">": a > b, ">=": a >= b}[k]


def execute(block, s, steps):
    for c in block:
        steps[0] -= 1
        if steps[0] < 0:
            raise OutOfSteps()
        if c[0] == "assign":
            vals = [value(e, s) for e in c[2]]
            for x, v in zip(c[1], vals):
                s[x] = v
        elif c[0] == "store":
            i = value(c[2], s)
            if not 0 <= i < len(s[c[1]]):
                raise Fail()
            v = value(c[3], s)
            s[c[1]][i] = v
        elif c[0] == "if":
            execute(c[2] if holds(c[1], s) else c[3], s, steps)
        elif c[0] == "while":
            while holds(c[1], s):
                execute(c[2], s, steps)
                steps[0] -= 1
                if steps[0] < 0:
                    raise OutOfSteps()


def outcome(block, state, observed):
    s = {k: (list(v) if isinstance(v, list) else v) for k, v in state.items()}
    DEPTH[0] = 0
    try:
        execute(block, s, [20000])
    except Fail:
        return ("fail",)
    except OutOfSteps:
        return None
    return ("end",) + tuple((x, tuple(s[x]) if isinstance(s[x], list) else s.get(x, 0)) for x in observed)


# --- Il generatore -----------------------------------------------------------

def scalar_expr(rng, letters, depth=0):
    r = rng.random()
    if depth > 1 or r < 0.3:
        return ("num", rng.randint(0, 5)) if rng.random() < 0.4 else ("var", rng.choice(letters))
    op = rng.choice(["+", "-", "*", "div", "mod", "xor", "+", "-"])
    a = scalar_expr(rng, letters, depth + 1)
    if op in ("div", "mod"):
        b = ("num", rng.randint(1, 4)) if rng.random() < 0.6 else ("var", rng.choice(letters))
    else:
        b = scalar_expr(rng, letters, depth + 1)
    return (op, a, b)


def point_value(rng, index, arrays, scalars):
    choices = [("read", rng.choice(arrays), ("var", index)), ("var", rng.choice(scalars)), ("num", rng.randint(0, 3)), ("var", index)]
    a = rng.choice(choices)
    if rng.random() < 0.6:
        return (rng.choice(["+", "*", "-"]), a, rng.choice(choices))
    return a


def gen_statement(rng, used):
    kind = rng.choice(["assign", "assign", "loop", "arrays", "nest", "if", "switch", "strength"])
    sc = list(SCALARS)
    if kind == "assign":
        x = rng.choice(sc)
        used.update([x])
        return [("assign", [x], [scalar_expr(rng, sc)])]
    if kind == "if":
        return [("if", (rng.choice(["<", ">", "="]), ("var", rng.choice(sc)), ("num", rng.randint(0, 3))),
                 [("assign", [rng.choice(sc)], [scalar_expr(rng, sc)])], [("assign", [rng.choice(sc)], [scalar_expr(rng, sc)])])]
    i = rng.choice("ij")
    bound = ("var", "n")
    if kind == "loop":
        body = [("assign", ["r"], [("+", ("var", "r"), scalar_expr(rng, sc + [i]))])]
        if rng.random() < 0.5:
            body.insert(0, ("assign", ["u"], [scalar_expr(rng, [x for x in sc if x not in "ru"])]))
        return [("assign", [i], [("num", 0)]), ("while", ("<", ("var", i), bound), body + [("assign", [i], [("+", ("var", i), ("num", rng.randint(1, 2)))])])]
    if kind == "switch":
        g = ("var", rng.choice("xy"))
        body = [("if", (">", g, ("num", 0)), [("assign", ["r"], [("+", ("var", "r"), ("var", i))])], [("assign", ["r"], [("-", ("var", "r"), ("var", i))])]),
                ("assign", [i], [("+", ("var", i), ("num", 1))])]
        return [("assign", [i], [("num", 0)]), ("while", ("<", ("var", i), bound), body)]
    if kind == "strength" and rng.random() < 0.5:
        # Un polinomio nel contatore, per le differenze finite.
        power = ("^", ("var", i), rng.randint(2, 3))
        value = ("+", ("*", ("num", rng.randint(1, 3)), power), ("*", ("var", "x"), ("var", i)))
        body = [("assign", ["u"], [value]), ("assign", ["r"], [("+", ("var", "r"), ("var", "u"))]),
                ("assign", [i], [("+", ("var", i), ("num", rng.randint(1, 2)))])]
        return [("assign", [i], [("num", 0)]), ("while", ("<", ("var", i), bound), body)]
    if kind == "strength":
        k = rng.randint(-3, 7)
        body = [("assign", ["u"], [("+", ("*", ("num", k) if k >= 0 else ("neg", ("num", -k)), ("var", i)), ("var", "x"))]),
                ("assign", ["r"], [("+", ("var", "r"), ("var", "u"))]), ("assign", [i], [("+", ("var", i), ("num", rng.randint(1, 3)))])]
        return [("assign", [i], [("num", rng.randint(0, 2))]), ("while", ("<", ("var", i), bound), body)]
    if kind == "arrays":
        loops = []
        for _ in range(rng.randint(1, 2)):
            j = rng.choice("ij")
            stores = [("store", rng.choice("ab"), ("var", j), point_value(rng, j, ["a", "b"], ["x", "y"])) for _ in range(rng.randint(1, 2))]
            loops += [("assign", [j], [("num", 0)]), ("while", ("<", ("var", j), bound), stores + [("assign", [j], [("+", ("var", j), ("num", 1))])])]
        return loops
    cell = ("+", ("*", ("var", "i"), ("var", "y")), ("var", "j"))
    src = rng.choice(["a", "b"])
    store = ("store", "b" if src == "a" else "a", cell, ("+", ("read", src, cell), ("num", rng.randint(0, 2))))
    inner = [("assign", ["j"], [("num", 0)]), ("while", ("<", ("var", "j"), ("var", "y")), [store, ("assign", ["j"], [("+", ("var", "j"), ("num", 1))])])]
    return [("assign", ["i"], [("num", 0)]), ("while", ("<", ("var", "i"), ("var", "x")), inner + [("assign", ["i"], [("+", ("var", "i"), ("num", 1))])])]


def gen_tailrec(rng):
    """Una funzione ricorsiva F(n) e un programma che la chiama: le parti
    del corpo e la combinazione della chiamata con la parte N a caso, tra
    forme associative con un'identità, forme non associative e due
    chiamate. Ritorna (il corpo, il programma, le osservate)."""
    n = ("var", "n")
    k = rng.randint(0, 3)
    step = ("-", n, ("num", rng.randint(1, 2)))
    call = ("call", "F", [step])
    part = rng.choice([n, ("*", ("num", 2), n), ("+", n, ("num", 1)), ("^", n, 2), ("num", rng.randint(2, 3)), ("div", n, ("num", 2))])
    combos = [("+", part, call), ("+", call, part), ("*", part, call), ("*", call, part), ("+", ("+", call, part), ("num", k)),
              ("-", ("+", call, part), ("num", k)), ("*", ("num", rng.randint(2, 3)), call), call,
              ("+", ("*", part, call), part), ("+", ("*", ("num", 2), call), part), ("+", call, ("call", "F", [("-", n, ("num", 2))])),
              ("-", part, call), ("-", call, part), ("^", call, 2)]
    rec = rng.choice(combos)
    base = rng.choice([("num", rng.randint(0, 3)), n, ("+", n, ("num", 1))])
    if rng.random() < 0.3:
        body = ("ite", (">", n, ("num", k)), rec, base)
    else:
        body = ("ite", rng.choice([("<=", n, ("num", k)), ("<", n, ("num", k)), ("=", n, ("num", 0))]), base, rec)
    argument = rng.choice([("var", "x"), ("var", "z"), ("+", ("var", "x"), ("num", 1))])
    program = [("assign", ["z"], [("+", ("var", "x"), ("num", 1))])]
    use = ("assign", ["y"], [("call", "F", [argument])])
    program.append(("if", (">", ("var", "x"), ("num", 0)), [use], []) if rng.random() < 0.3 else use)
    if rng.random() < 0.5:
        program.append(("assign", ["r"], [("+", ("var", "y"), ("var", "r"))]))
        return body, program, ["r", "y"]
    return body, program, ["y"]


# --- La scrittura in LaTeX ---------------------------------------------------

def tex_expr(e):
    k = e[0]
    if k == "num":
        return str(e[1])
    if k == "var":
        return e[1]
    if k == "neg":
        return "(-" + tex_expr(e[1]) + ")"
    if k == "read":
        return "%s[%s]" % (e[1], tex_expr(e[2]))
    if k == "^":
        return "%s^{%d}" % (tex_expr(e[1]), e[2])
    if k == "call":
        return "\\operatorname{%s}(%s)" % (e[1], ", ".join(tex_expr(x) for x in e[2]))
    if k == "ite":
        return "\\mathbf{if}\\ %s\\ \\mathbf{then}\\ %s\\ \\mathbf{else}\\ %s\\ \\mathbf{fi}" % (tex_cond(e[1]), tex_expr(e[2]), tex_expr(e[3]))
    ops = {"+": " + ", "-": " - ", "*": " \\cdot ", "div": " \\operatorname{div} ", "mod": " \\bmod ", "xor": " \\operatorname{xor} "}
    return "(" + tex_expr(e[1]) + ops[k] + tex_expr(e[2]) + ")"


def tex_cond(c):
    rel = {"<": "<", ">": ">", "=": "=", "<=": "\\le", ">=": "\\ge", "!=": "\\ne"}
    return tex_expr(c[1]) + " " + rel[c[0]] + " " + tex_expr(c[2])


def tex_block(b):
    out = []
    for c in b:
        if c[0] == "assign":
            out.append("%s := %s" % (c[1][0], tex_expr(c[2][0])))
        elif c[0] == "store":
            out.append("%s[%s] := %s" % (c[1], tex_expr(c[2]), tex_expr(c[3])))
        elif c[0] == "if":
            out.append("\\mathbf{if}\\ %s\\ \\mathbf{then}\\ %s\\ \\mathbf{else}\\ %s\\ \\mathbf{fi}" % (tex_cond(c[1]), tex_block(c[2]), tex_block(c[3])))
        else:
            out.append("\\mathbf{while}\\ %s\\ \\mathbf{do}\\ %s\\ \\mathbf{od}" % (tex_cond(c[1]), tex_block(c[2])))
    return ";\\ ".join(out) if out else "\\mathbf{skip}"


# --- La lettura dei programmi dei certificati --------------------------------

def tokens(text):
    return re.findall(r"\(|\)|[^\s()]+", text)


def parse_list(text):
    """Una lista a parentesi letta come tuple annidate di parole."""
    toks = tokens(text)

    def rec():
        t = toks.pop(0)
        if t != "(":
            return ("num", int(t)) if re.fullmatch(r"\d+", t) else (t,) if t in ("true", "false") else ("var", t)
        items = []
        while toks[0] != ")":
            items.append(rec())
        toks.pop(0)
        if items and items[0][0] == "var" and items[0][1] in ("block", "assign", "store", "if", "while", "neg", "+", "-", "*", "div", "mod", "xor",
                                                               "read", "ite", "^", "=", "!=", "<", "<=", ">", ">=", "and", "or", "implies", "call"):
            return (items[0][1],) + tuple(items[1:])
        return ("list",) + tuple(items)
    return rec()


def convert(n, lengths):
    k = n[0]
    if k == "block":
        return [convert(c, lengths) for c in n[1:]]
    if k == "assign":
        letters = [x[1] for x in n[1][1:]] if n[1][0] == "list" else [n[1][1]]
        values = [convert(e, lengths) for e in n[2][1:]] if n[2][0] == "list" else [convert(n[2], lengths)]
        return ("assign", letters, values)
    if k == "store":
        return ("store", n[1][1], convert(n[2], lengths), convert(n[3], lengths))
    if k == "if":
        return ("if", convert(n[1], lengths), convert(n[2], lengths), convert(n[3], lengths))
    if k == "while":
        return ("while", convert(n[1], lengths), convert(n[2], lengths))
    if k == "var":
        return ("len", lengths[n[1]]) if n[1] in lengths else n
    if k in ("num", "true", "false"):
        return n
    if k == "read":
        return ("read", n[1][1], convert(n[2], lengths))
    if k == "^":
        return ("^", convert(n[1], lengths), n[2][1])
    if k == "ite":
        return ("ite", convert(n[1], lengths), convert(n[2], lengths), convert(n[3], lengths))
    if k == "call":
        return ("call", n[1][1], [convert(x, lengths) for x in n[2:]])
    return (k,) + tuple(convert(x, lengths) for x in n[1:])


def certificates(text):
    """I certificati program-transform del file: (lunghezze, sorgente, finale)."""
    out = []
    for block in text.split("certificate ")[1:]:
        if not block.startswith("program-transform"):
            continue
        lengths = dict(re.findall(r"^letter (\w) length (\w)$", block, re.M))
        source = re.search(r"^source (.*)$", block, re.M).group(1)
        afters = re.findall(r"^after (.*)$", block, re.M)
        out.append(("certificate " + block, lengths, source, afters[-1] if afters else source))
    return out


# --- Il confronto ------------------------------------------------------------

def inputs(rng, count):
    for _ in range(count):
        s = {x: rng.randint(-3, 5) for x in SCALARS}
        s["i"] = rng.randint(-2, 3)
        s["j"] = rng.randint(-2, 3)
        for a in "ab":
            s[a] = [rng.randint(-4, 6) for _ in range(rng.randint(0, 6))]
        yield s


def differs(first, second, observed, rng, count=300):
    for s in inputs(rng, count):
        a, b = outcome(first, s, observed), outcome(second, s, observed)
        if a is None or b is None:
            continue
        if a != b:
            return s, a, b
    return None


def to_text(n):
    """La lista letta, scritta di nuovo nella notazione del certificato."""
    k = n[0]
    if k == "num":
        return str(n[1])
    if k == "var":
        return n[1]
    if k in ("true", "false"):
        return k
    if k == "list":
        return "(" + " ".join(to_text(x) for x in n[1:]) + ")"
    return "(" + " ".join([k] + [to_text(x) for x in n[1:]]) + ")"


def mutate(text, rng):
    """Un'alterazione del programma finale: un numero cambiato, due comandi
    vicini scambiati, un comando tolto."""
    nums = list(re.finditer(r"(?<=[ (])\d+(?=[ )])", text))
    if rng.random() < 0.4 and nums:
        m = rng.choice(nums)
        return text[:m.start()] + str(int(m.group()) + rng.randint(1, 3)) + text[m.end():]
    blocks = []

    def walk(n, path):
        if isinstance(n, tuple) and n and n[0] == "block" and len(n) > 2:
            blocks.append(path)
        if isinstance(n, tuple) and n and n[0] not in ("num", "var"):
            for k, x in enumerate(n[1:], 1):
                walk(x, path + [k])
    tree = parse_list(text)
    walk(tree, [])
    if not blocks:
        return None
    path = rng.choice(blocks)

    def change(n, path):
        if not path:
            items = list(n[1:])
            k = rng.randrange(len(items) - 1)
            if rng.random() < 0.5:
                items[k], items[k + 1] = items[k + 1], items[k]
            else:
                del items[k]
            return (n[0],) + tuple(items)
        k = path[0]
        return n[:k] + (change(n[k], path[1:]),) + n[k + 1:]
    return to_text(change(tree, path))


def main():
    if len(sys.argv) != 6:
        print(__doc__)
        return 2
    engine, checker, seed, count, work = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5]
    os.makedirs(work, exist_ok=True)
    rng = random.Random(seed)
    cases = []
    lines = ["\\begin{enumerate}"]
    for _ in range(count):
        used = set()
        program = []
        if rng.random() < 0.25:
            body, program, observed = gen_tailrec(rng)
            rule = rng.choice(["tailrec", "tailrec", "copies}, \\operatorname{tailrec", "tailrec}, \\operatorname{dce", "tailrec}, \\operatorname{fold"])
            item = ("\\forall n, x, y, z, r \\in \\mathbb{Z}\\ \\mathbf{function}\\ \\operatorname{F}(n) = %s\\ \\mathbf{decreases}\\ n;\\ "
                    "\\mathbf{transform}\\ \\operatorname{%s}\\ \\mathbf{observing}\\ %s\\ \\{\\mathbf{true}\\}\\ %s\\ \\{\\mathbf{true}\\}") % (
                tex_expr(body), rule, ", ".join(observed), tex_block(program))
            lines.append("\\item $\\displaystyle " + item + "$")
            cases.append((program, observed, rule, {"F": ("n", body)}))
            continue
        for _ in range(rng.randint(1, 3)):
            program += gen_statement(rng, used)
        rule = "optimize" if rng.random() < 0.15 else rng.choice(RULES)
        param = "(%d)" % rng.randint(2, 4) if rule in ("unroll", "tile") else ""
        if rule == "casesplit":
            # Il caso diviso, poi la valutazione parziale del ramo e il
            # ripiegamento: tre passi in una richiesta.
            param = "(x = %d), \\operatorname{parteval}, \\operatorname{fold}" % rng.randint(0, 3)
        observed = sorted(set(rng.sample("rsuvwab", rng.randint(1, 3))))
        prefix = "\\forall n, x, y, r, s, u, v, w, i, j \\in \\mathbb{Z}\\ \\forall a, b \\in \\mathbb{Z}^{*}\\ "
        # La ricerca sulle regole (paragrafo C52.1): le regole le sceglie lei.
        request = "\\mathbf{optimize}" if rule == "optimize" else "\\mathbf{transform}\\ \\operatorname{%s}%s" % (rule, param)
        item = "%s%s\\ \\mathbf{observing}\\ %s\\ \\{\\mathbf{true}\\}\\ %s\\ \\{\\mathbf{true}\\}" % (
            prefix, request, ", ".join(observed), tex_block(program))
        lines.append("\\item $\\displaystyle " + item + "$")
        cases.append((program, observed, rule, {}))
    lines.append("\\end{enumerate}")
    source = os.path.join(work, "transformations.tex")
    with open(source, "w") as f:
        f.write("\n".join(lines) + "\n")
    cert_path = os.path.join(work, "transformations.cert")
    result = subprocess.run([engine, "--cs", "--certificates", cert_path, source], capture_output=True, text=True, timeout=3600)
    found = re.findall(r"^\s*\d+\. (SOLVED|PROVED|FALSE|NOT PROVED|UNSUPPORTED|EQUIVALENT CANDIDATE)(.*)$", result.stdout, re.M)
    verdicts = [v for v, _ in found]
    reasons = [r for _, r in found]
    certs = certificates(open(cert_path).read()) if os.path.exists(cert_path) else []
    bugs = suspects = solved = forged = 0
    k = 0
    for number, (verdict, (program, observed, rule, functions)) in enumerate(zip(verdicts, cases), 1):
        FUNCTIONS.clear()
        FUNCTIONS.update(functions)
        if verdict != "SOLVED":
            # Una ricerca senza un programma più economico non è un errore.
            if rule == "optimize" and verdict == "NOT PROVED" and "no sequence of rules" in reasons[number - 1]:
                continue
            suspects += 1
            print("SUSPECT %d: %s (%s)" % (number, verdict, rule))
            continue
        solved += 1
        text, lengths, src, final = certs[k]
        k += 1
        after = convert(parse_list(final), lengths)
        found = differs(program, after, observed, rng)
        if found:
            bugs += 1
            print("BUG %d: rule %s gives another program: from %s, %s against %s" % (number, rule, found[0], found[1], found[2]))
        # Un certificato alterato: se checker lo accetta, l'oracolo non deve
        # vedere differenze.
        altered = mutate(final, rng)
        if altered and altered != final:
            forged_text = text.replace("after " + final + "\n", "after " + altered + "\n")
            path = os.path.join(work, "forged.cert")
            with open(path, "w") as f:
                f.write(forged_text)
            answer = subprocess.run([checker, path], capture_output=True, text=True).stdout
            if "ACCEPTED" in answer:
                other = convert(parse_list(altered), lengths)
                found = differs(program, other, observed, rng)
                if found:
                    bugs += 1
                    print("BUG %d: an altered certificate (%s) is accepted, and it changes the results" % (number, rule))
            forged += 1
    check = subprocess.run([checker, cert_path], capture_output=True, text=True).stdout if certs else ""
    if certs and "certificates accepted, 0 not." not in check:
        suspects += 1
        print("SUSPECT: the checker alone does not accept every certificate of the engine")
    print("Summary: %d requests, %d solved, %d altered certificates tried, %d BUG, %d SUSPECT" % (len(cases), solved, forged, bugs, suspects))
    return 1 if bugs else 0


if __name__ == "__main__":
    sys.exit(main())
