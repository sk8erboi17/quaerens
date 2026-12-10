"""Fuzzing differenziale della logica del primo ordine: gli insiemi
qualsiasi del capitolo 28 di main.c, e le ipotesi con "per ogni" sugli
interi della regola 18p-140 (il frammento delle proprietà degli array, con
le mappe a gradini del capitolo 65 del verificatore).

Uso:
    python3 -I fuzz_first_order.py <eseguibile> <seme> <quanti> <cartella di lavoro>

Genera enunciati di due famiglie, metà ciascuna:

  - sets: un insieme S con alcuni simboli scelti a caso tra una parte P di
    S, una relazione R su S, un'applicazione f da S in S e un elemento a di
    S; ipotesi e tesi sono formule a caso con "per ogni" ed "esiste" su S,
    i connettivi e gli atomi x \\in P, (x, y) \\in R, t = u, con i termini
    lettere, a, f(t). Metà nasce da uno schema noto (l'ordine dei
    quantificatori, l'occurs check, l'uguaglianza, il dominio vuoto, la
    divisione in casi), spesso spostato di poco; l'altra metà è presa a
    caso.
  - arrays: f e a volte g da Z a Z, una spina "per ogni i (ipotesi
    implicano per ogni k (guardia implica condizione))", con ipotesi "per
    ogni k (guardia implica condizione)" che nominano i, guardie fatte di
    confronti di k con 0, i, i - 1, i + 1, m, condizioni f(k) \\ge c,
    f(k) \\le m, f(k) = g(k), f(j) \\le f(k), fatti f(i) \\ge 0, a volte
    fuori dal frammento (f(k + 1), k \\ne i, 2k < i).

L'oracolo non chiama mai il programma e non usa il suo ragionamento:

  - sets: prova tutti i modelli con S di 0, 1 e 2 elementi (0 solo senza
    a), e qualche migliaio a caso con 3 e 4 elementi, calcolando la formula
    per esteso. Un modello in cui l'enunciato è falso è un controesempio
    vero. Non trovarne non prova nulla (i modelli più grandi, o infiniti,
    restano fuori).
  - arrays: cerca controesempi tra le lettere della spina in [-3, 3] e le
    mappe definite da una tabella sulla finestra [-W, W], con W = 5, e
    costanti fuori (il valore del bordo). Il controllo di un "per ogni k"
    su tutti gli interi è esatto con un conto finito, e qui si spiega
    perché senza ricorrere all'insieme degli indici: ogni confronto di una
    guardia paragona k (o j) con un numero di modulo al più B, e una
    lettura f(k) o f(k + 1) è costante per k oltre W + 1; quindi oltre
    L = W + B + 3 il valore di ogni atomo dipende solo dall'ordine tra j e
    k, e due punti per parte, L e L + 1 (e i loro opposti), rappresentano
    tutti gli ordini. Basta provare j, k in [-(L + 1), L + 1]. Lo stesso
    conto controlla il controesempio che il programma scrive: la sua tabella
    letta a gradini (il valore nel più grande punto della tabella che non
    supera x, nel più piccolo se x sta sotto tutti), con la finestra
    allargata ai punti della tabella.

Nel conto finale L sta per i falsi del frammento non smentiti perché un
limite dichiarato dal programma ha fermato la ricerca (i giri delle
istanze, o i casi dell'eliminazione): il motivo del verdetto lo dice, e non
sono errori.

Stampa BUG quando un verdetto contraddice l'oracolo: un DIMOSTRATO con un
controesempio; un FALSO della famiglia arrays il cui controesempio, rifatto
dall'oracolo, non smentisce l'enunciato (il verificatore lo avrebbe
accettato a torto); un passo rifiutato dal controllo indipendente (la riga
WARNING). Stampa SUSPECT quando non si può confermare: un FALSO della
famiglia sets per cui l'oracolo non trova un controesempio nella sua
finestra (potrebbe averne solo di più grandi), o un enunciato arrays con
tutte le ipotesi nel frammento, falso per l'oracolo e non smentito (la
regola 18p-140 promette la completezza nel frammento, salvo i limiti e
l'eliminazione tra gli interi). Alla fine il conto dei verdetti.

I file (enunciati e risposte) vanno nella cartella di lavoro data, mai nel
repository.
"""
import itertools
import os
import random
import re
import subprocess
import sys

MR, SEED, COUNT, WORK = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
rnd = random.Random(SEED)


# =============================================================================
# La famiglia sets: formule come alberi di tuple, e la loro scrittura.
# =============================================================================
#
# Un termine: ("v", nome), ("a",), ("f", termine). Una formula: ("in", t),
# ("R", t, u), ("eq", t, u), ("not", A), ("and", A, B), ("or", A, B),
# ("imp", A, B), ("all", nome, A), ("ex", nome, A).

def tex_term(t):
    if t[0] == "v":
        return t[1]
    if t[0] == "a":
        return "a"
    return "f(%s)" % tex_term(t[1])


def tex(f):
    k = f[0]
    if k == "in":
        return "%s \\in P" % tex_term(f[1])
    if k == "R":
        return "(%s, %s) \\in R" % (tex_term(f[1]), tex_term(f[2]))
    if k == "eq":
        return "%s = %s" % (tex_term(f[1]), tex_term(f[2]))
    if k == "not":
        return "\\lnot (%s)" % tex(f[1])
    if k in ("and", "or", "imp"):
        op = {"and": "\\land", "or": "\\lor", "imp": "\\implies"}[k]
        return "(%s %s %s)" % (tex(f[1]), op, tex(f[2]))
    q = "\\forall" if k == "all" else "\\exists"
    return "%s %s \\in S\\ (%s)" % (q, f[1], tex(f[2]))


def symbols_of(f, found):
    """Mette in found i simboli P, R, f, a che la formula usa."""
    if isinstance(f, tuple):
        if f and f[0] in ("in",):
            found.add("P")
        if f and f[0] == "R":
            found.add("R")
        if f and f[0] == "f":
            found.add("f")
        if f and f[0] == "a":
            found.add("a")
        for part in f[1:]:
            symbols_of(part, found)


def value(t, model, env):
    if t[0] == "v":
        return env[t[1]]
    if t[0] == "a":
        return model["a"]
    return model["f"][value(t[1], model, env)]


def holds(f, model, env):
    k = f[0]
    if k == "in":
        return value(f[1], model, env) in model["P"]
    if k == "R":
        return (value(f[1], model, env), value(f[2], model, env)) in model["R"]
    if k == "eq":
        return value(f[1], model, env) == value(f[2], model, env)
    if k == "not":
        return not holds(f[1], model, env)
    if k == "and":
        return holds(f[1], model, env) and holds(f[2], model, env)
    if k == "or":
        return holds(f[1], model, env) or holds(f[2], model, env)
    if k == "imp":
        return (not holds(f[1], model, env)) or holds(f[2], model, env)
    body = f[2]
    results = (holds(body, model, dict(env, **{f[1]: e})) for e in range(model["n"]))
    return all(results) if k == "all" else any(results)


LETTERS = ["x", "y", "z"]


def random_term(bound, symbols, depth):
    choices = [("v", v) for v in bound]
    if "a" in symbols:
        choices.append(("a",))
    if not choices:
        return None
    t = rnd.choice(choices)
    if "f" in symbols and depth > 0 and rnd.random() < 0.35:
        t = ("f", t)
        if depth > 1 and rnd.random() < 0.3:
            t = ("f", t)
    return t


def random_atom(bound, symbols):
    kinds = ["eq"] + (["in", "in"] if "P" in symbols else []) + (["R", "R"] if "R" in symbols else [])
    for _ in range(10):
        k = rnd.choice(kinds)
        t, u = random_term(bound, symbols, 2), random_term(bound, symbols, 2)
        if t is None or u is None:
            continue
        if k == "in":
            return ("in", t)
        if k == "R":
            return ("R", t, u)
        if t != u:
            return ("eq", t, u)
    return None


def random_formula(bound, symbols, depth):
    """Una formula a caso, chiusa rispetto a bound (le lettere già legate)."""
    free = [v for v in LETTERS if v not in bound]
    r = rnd.random()
    if depth <= 0 or (bound and r < 0.3):
        atom = random_atom(bound, symbols)
        if atom is not None:
            return atom if rnd.random() < 0.8 else ("not", atom)
    if free and (not bound or r < 0.65):
        v = free[0]
        return (rnd.choice(["all", "all", "ex"]), v, random_formula(bound + [v], symbols, depth - 1))
    op = rnd.choice(["and", "or", "imp"])
    return (op, random_formula(bound, symbols, depth - 1), random_formula(bound, symbols, depth - 1))


# Gli schemi: (ipotesi, tesi) dove un dimostratore sbaglia. Ognuno con una
# versione vera e, spesso, una spostata di poco.
def schema_case():
    x, y = ("v", "x"), ("v", "y")
    schemas = [
        # l'ordine dei quantificatori
        ([("ex", "x", ("all", "y", ("R", x, y)))], ("all", "y", ("ex", "x", ("R", x, y)))),
        ([("all", "y", ("ex", "x", ("R", x, y)))], ("ex", "x", ("all", "y", ("R", x, y)))),
        # l'occurs check: x contro f(x)
        ([("all", "x", ("R", x, ("f", x)))], ("ex", "y", ("R", y, y))),
        ([("all", "x", ("R", x, ("f", x))), ("all", "x", ("eq", ("f", x), x))], ("ex", "y", ("R", y, y))),
        # l'uguaglianza e i suoi versi
        ([("all", "x", ("eq", ("f", x), ("a",)))], ("all", "x", ("all", "y", ("eq", ("f", x), ("f", y))))),
        ([("all", "x", ("eq", ("f", x), ("a",)))], ("all", "x", ("eq", x, ("a",)))),
        ([("all", "x", ("eq", ("f", ("f", x)), x))], ("all", "x", ("all", "y", ("imp", ("eq", ("f", x), ("f", y)), ("eq", x, y))))),
        ([("all", "x", ("eq", ("f", ("f", x)), ("f", x)))], ("all", "x", ("eq", ("f", x), x))),
        # il dominio vuoto
        ([("all", "x", ("in", x))], ("ex", "x", ("in", x))),
        ([], ("ex", "x", ("eq", x, x))),
        # i casi: una disgiunzione con o senza lettere in comune
        ([("all", "x", ("all", "y", ("or", ("in", x), ("R", y, y))))], ("or", ("all", "x", ("in", x)), ("all", "y", ("R", y, y)))),
        ([("all", "x", ("or", ("in", x), ("R", x, x)))], ("or", ("all", "x", ("in", x)), ("all", "y", ("R", y, y)))),
        # i fattori
        ([("all", "x", ("all", "y", ("or", ("in", x), ("in", y))))], ("ex", "x", ("in", x))),
    ]
    hyps, thesis = rnd.choice(schemas)
    hyps = list(hyps)
    if rnd.random() < 0.3 and hyps:
        hyps.pop(rnd.randrange(len(hyps)))
    if rnd.random() < 0.25:
        thesis = ("not", thesis)
    return hyps, thesis


def make_sets():
    if rnd.random() < 0.5:
        hyps, thesis = schema_case()
    else:
        symbols = set(rnd.sample(["P", "R", "f", "a"], rnd.randint(1, 3)))
        hyps = [random_formula([], symbols, 3) for _ in range(rnd.randint(0, 2))]
        thesis = random_formula([], symbols, 3)
    named = rnd.random() < 0.4
    used = set()
    for h in hyps + [thesis]:
        symbols_of(h, used)
    if named:
        used.add("a")
    decl = []
    if "P" in used:
        decl.append("P \\subseteq S")
    if "R" in used:
        decl.append("R \\subseteq S \\times S")
    if "f" in used:
        decl.append("f \\colon S \\to S")
    if "a" in used:
        decl.append("a \\in S")
    premise = decl + [tex(h) for h in hyps]
    statement = "(%s) \\implies %s" % (" \\land ".join(premise), tex(thesis)) if premise else tex(thesis)
    return "$\\displaystyle %s$" % statement, ("sets", used, hyps, thesis)


def models(used, n):
    """Tutti i modelli con n elementi dei simboli used."""
    elements = list(range(n))
    parts = [frozenset(c) for r in range(n + 1) for c in itertools.combinations(elements, r)] if "P" in used else [frozenset()]
    pairs = [(u, v) for u in elements for v in elements]
    relations = [frozenset(p for p, bit in zip(pairs, bits) if bit) for bits in itertools.product([0, 1], repeat=len(pairs))] \
        if "R" in used else [frozenset()]
    maps = list(itertools.product(elements, repeat=n)) if "f" in used else [()]
    constants = elements if "a" in used else [None]
    for P in parts:
        for R in relations:
            for f in maps:
                for a in constants:
                    yield {"n": n, "P": P, "R": R, "f": f, "a": a}


def random_model(used, n):
    elements = list(range(n))
    return {"n": n,
            "P": frozenset(e for e in elements if rnd.random() < 0.5),
            "R": frozenset((u, v) for u in elements for v in elements if rnd.random() < 0.5),
            "f": tuple(rnd.randrange(n) for _ in elements),
            "a": rnd.randrange(n)}


def sets_counterexample(case):
    """Un modello in cui le ipotesi valgono e la tesi no, o None."""
    _, used, hyps, thesis = case

    def refutes(model):
        return all(holds(h, model, {}) for h in hyps) and not holds(thesis, model, {})

    for n in range(0 if "a" not in used else 1, 3):
        for model in models(used, n):
            if refutes(model):
                return model
    for n in (3, 4):
        for _ in range(1500):
            model = random_model(used, n)
            if refutes(model):
                return model
    return None


# =============================================================================
# La famiglia arrays: gli enunciati come funzioni Python, e la loro scrittura.
# =============================================================================
#
# Un enunciato arrays è un dizionario: le lettere della spina (i, a volte
# m), le ipotesi con "per ogni" (ognuna: le sue lettere, la guardia e la
# condizione, come testi e come funzioni), i fatti senza quantificatori e
# la conclusione. Le funzioni ricevono un ambiente con i valori delle
# lettere e le mappe f, g come funzioni Python.

W = 5          # la finestra delle tabelle dell'oracolo
SPINE = range(-3, 4)
VALUES = range(-2, 3)


def guard_atom(letter, spine):
    """Un confronto della guardia tra letter e un'espressione della spina."""
    bounds = [("0", lambda e: 0), ("i", lambda e: e["i"]), ("i - 1", lambda e: e["i"] - 1), ("i + 1", lambda e: e["i"] + 1)]
    if "m" in spine:
        bounds.append(("m", lambda e: e["m"]))
    text, b = rnd.choice(bounds)
    shape = rnd.choice(["le", "lt", "ge", "gt"])
    if shape == "le":
        return "%s \\le %s" % (letter, text), (lambda e, b=b: e[letter] <= b(e)), True
    if shape == "lt":
        return "%s < %s" % (letter, text), (lambda e, b=b: e[letter] < b(e)), True
    if shape == "ge":
        return "%s \\le %s" % (text, letter), (lambda e, b=b: b(e) <= e[letter]), True
    return "%s < %s" % (text, letter), (lambda e, b=b: b(e) < e[letter]), True


def outside_guard(letter):
    """Una guardia fuori dal frammento, il cui valore è comunque costante
    lontano dall'origine: k \\ne i, 2k < i."""
    if rnd.random() < 0.5:
        return "%s \\ne i" % letter, (lambda e: e[letter] != e["i"]), False
    return "2%s < i" % letter, (lambda e: 2 * e[letter] < e["i"]), False


def condition(letter, spine, maps, other=None):
    """Una condizione su f(letter): (testo, funzione, nel frammento)."""
    c = rnd.choice([-1, 0, 1])
    options = [
        ("f(%s) \\ge %d" % (letter, c), lambda e: e["f"](e[letter]) >= c, True),
        ("f(%s) \\ne %d" % (letter, c), lambda e: e["f"](e[letter]) != c, True),
        ("f(%s) \\ge f(i)" % letter, lambda e: e["f"](e[letter]) >= e["f"](e["i"]), True),
    ]
    if "m" in spine:
        options.append(("f(%s) \\le m" % letter, lambda e: e["f"](e[letter]) <= e["m"], True))
    if "g" in maps:
        options.append(("f(%s) = g(%s)" % (letter, letter), lambda e: e["f"](e[letter]) == e["g"](e[letter]), True))
    if other:
        options.append(("f(%s) \\le f(%s)" % (other, letter), lambda e: e["f"](e[other]) <= e["f"](e[letter]), True))
    if rnd.random() < 0.15:
        options.append(("f(%s + 1) \\ge %d" % (letter, c), lambda e: e["f"](e[letter] + 1) >= c, False))
    return rnd.choice(options)


def quantified(letters, spine, maps):
    """Un'ipotesi o una conclusione "per ogni k (guardia implica condizione)":
    (testo, funzione di e che dice se vale per ogni valore, nel frammento)."""
    atoms = []
    for letter in letters:
        for _ in range(rnd.randint(1, 2)):
            atoms.append(outside_guard(letter) if rnd.random() < 0.12 else guard_atom(letter, spine))
    if len(letters) == 2:
        atoms.append(("%s \\le %s" % (letters[0], letters[1]), lambda e: e[letters[0]] <= e[letters[1]], True))
    cond = condition(letters[-1], spine, maps, letters[0] if len(letters) == 2 else None)
    guard_text = " \\land ".join(a[0] for a in atoms)
    text = "\\forall %s \\in \\mathbb{Z}\\ (%s \\implies %s)" % (", ".join(letters), guard_text, cond[0])
    fragment = all(a[2] for a in atoms) and cond[2]

    def body(e, atoms=atoms, cond=cond):
        return (not all(a[1](e) for a in atoms)) or cond[1](e)
    return text, letters, body, fragment


def ground_fact(spine, maps):
    c = rnd.choice([-1, 0, 1])
    options = [("f(i) \\ge %d" % c, lambda e: e["f"](e["i"]) >= c),
               ("f(0) \\le %d" % c, lambda e: e["f"](0) <= c),
               ("i \\ge 0", lambda e: e["i"] >= 0),
               ("f(i - 1) \\ne %d" % c, lambda e: e["f"](e["i"] - 1) != c)]
    if "g" in maps:
        options.append(("g(i) = f(i)", lambda e: e["g"](e["i"]) == e["f"](e["i"])))
    return rnd.choice(options)


def make_arrays():
    spine = ["i"] + (["m"] if rnd.random() < 0.3 else [])
    maps = ["f"] + (["g"] if rnd.random() < 0.3 else [])
    hyps = [quantified(["k"] if rnd.random() < 0.8 else ["j", "k"], spine, maps) for _ in range(rnd.randint(1, 2))]
    facts = [ground_fact(spine, maps) for _ in range(rnd.randint(0, 2))]
    if rnd.random() < 0.6:
        conclusion = quantified(["k"], spine, maps)
        conclusion_text = conclusion[0]
    else:
        fact = ground_fact(spine, maps)
        conclusion = (fact[0], [], lambda e, fact=fact: fact[1](e), True)
        conclusion_text = fact[0]
    declaration = " \\land ".join("%s \\colon \\mathbb{Z} \\to \\mathbb{Z}" % m for m in maps)
    if len(maps) > 1:
        declaration = "(%s)" % declaration
    antecedent = " \\land ".join([h[0] for h in hyps] + [f[0] for f in facts])
    text = "%s \\implies \\forall %s \\in \\mathbb{Z}\\ ((%s) \\implies %s)" % (
        declaration, ", ".join(spine), antecedent, conclusion_text)
    case = {"spine": spine, "maps": maps, "hyps": hyps, "facts": facts, "conclusion": conclusion,
            "fragment": all(h[3] for h in hyps)}
    return "$\\displaystyle %s$" % text, ("arrays", case)


def every(letters, body, env, span):
    """Il "per ogni" sulle lettere letters, provato su tutti gli interi di
    span: esatto quando span copre la finestra descritta in testa."""
    for values in itertools.product(span, repeat=len(letters)):
        e = dict(env)
        e.update(zip(letters, values))
        if not body(e):
            return False
    return True


def arrays_false_at(case, env, span):
    """1 se nell'ambiente env (lettere della spina e mappe) le ipotesi
    valgono e la conclusione no."""
    if not all(f[1](env) for f in case["facts"]):
        return False
    if not all(every(h[1], h[2], env, span) for h in case["hyps"]):
        return False
    _, letters, body, _ = case["conclusion"]
    return not every(letters, body, env, span) if letters else not body(env)


def table_map(table):
    """La mappa a gradini di una tabella {punto: valore}."""
    points = sorted(table)

    def f(x):
        below = [p for p in points if p <= x]
        return table[below[-1] if below else points[0]]
    return f


def arrays_counterexample(case):
    """Cerca un controesempio tra le mappe costanti fuori dalla finestra."""
    bound = 4 + max(abs(v) for v in SPINE)
    span = range(-(W + bound + 4), W + bound + 5)
    for _ in range(400):
        env = {letter: rnd.choice(SPINE) for letter in case["spine"]}
        for m in case["maps"]:
            table = {x: rnd.choice(VALUES) for x in range(-W, W + 1)}
            if rnd.random() < 0.5:
                constant = rnd.choice(VALUES)
                table = {x: constant if rnd.random() < 0.7 else v for x, v in table.items()}
            env[m] = table_map(table)
        if arrays_false_at(case, env, span):
            return env
    return None


def parse_arrays_counterexample(case, text):
    """Il controesempio scritto dal programma, "i = 0, k = 1, f(0) = 0", come
    ambiente con le mappe a gradini; None se non si legge."""
    found = re.search(r"counterexample (.*?);", text)
    if not found:
        return None
    env, tables = {}, {m: {} for m in case["maps"]}
    for part in found.group(1).split(", "):
        m = re.fullmatch(r"([a-z])\((-?\d+)\) = (-?\d+)", part.strip())
        if m and m.group(1) in tables:
            tables[m.group(1)][int(m.group(2))] = int(m.group(3))
            continue
        m = re.fullmatch(r"([a-z]) = (-?\d+)", part.strip())
        if not m:
            return None
        env[m.group(1)] = int(m.group(2))
    for name, table in tables.items():
        # Una mappa senza valori nel controesempio non serve: qualsiasi.
        env[name] = table_map(table) if table else (lambda x: 0)
    span_points = [abs(p) for t in tables.values() for p in t] + [abs(v) for k, v in env.items() if isinstance(v, int)]
    return env, max(span_points + [0])


# =============================================================================
# L'esecuzione e il confronto.
# =============================================================================

def run(path, count):
    result = subprocess.run([MR, path], capture_output=True, text=True, timeout=7200)
    lines = [l.split(". ", 1)[1] for l in result.stdout.splitlines() if re.match(r"\s*\d+\. ", l)]
    if len(lines) != count or result.returncode not in (0, 1):
        print("BUG: the program answered %d of %d statements (exit %d)\n%s" % (len(lines), count, result.returncode, result.stderr[-2000:]))
        sys.exit(1)
    for line in result.stdout.splitlines():
        if "WARNING" in line:
            print("BUG: a step failed its independent check: %s" % line)
    return lines


def main():
    cases = [make_sets() if k % 2 == 0 else make_arrays() for k in range(COUNT)]
    path = os.path.join(WORK, "first_order_%d.tex" % SEED)
    with open(path, "w", encoding="utf-8") as out:
        out.write("\\begin{enumerate}\n")
        for statement, _ in cases:
            out.write("\\item %s\n" % statement)
        out.write("\\end{enumerate}\n")
    tally = {}
    for number, (text, (statement, case)) in enumerate(zip(run(path, COUNT), cases), 1):
        verdict = "P" if text.startswith("PROVED") else "R" if text.startswith("FALSE") else "N"
        family = case[0]
        problem = None
        if family == "sets":
            model = sets_counterexample(case)
            truth = "false" if model else "true?"
            if verdict == "P" and model:
                problem = "BUG: proved, but a model with %d elements refutes it" % model["n"]
            elif verdict == "R" and not model:
                problem = "SUSPECT: refuted, but no model with at most 4 elements was found"
        else:
            c = case[1]
            model = arrays_counterexample(c)
            truth = "false" if model else "true?"
            if verdict == "P" and model:
                problem = "BUG: proved, but maps constant outside [-%d, %d] refute it" % (W, W)
            elif verdict == "R":
                parsed = parse_arrays_counterexample(c, text)
                if not parsed:
                    problem = "SUSPECT: refuted, but the counterexample cannot be read"
                else:
                    env, reach = parsed
                    span = range(-(reach + 12), reach + 13)
                    if not arrays_false_at(c, env, span):
                        problem = "BUG: refuted, but the maps constant between the points of its table do not refute it"
            elif verdict == "N" and model and c["fragment"] and "array property fragment, but" in text:
                verdict = "L"
            elif verdict == "N" and model and c["fragment"] and not text.startswith("UNSUPPORTED"):
                problem = "SUSPECT: false, every hypothesis in the array property fragment, and not refuted"
        key = (family, truth, verdict)
        tally[key] = tally.get(key, 0) + 1
        if problem:
            print("%s %d [%s]\n      %s" % (problem, number, text[:100], statement))
    summary = ", ".join("%s %s %s: %d" % (f, t, v, n) for (f, t, v), n in sorted(tally.items()))
    print("seed %d: %s" % (SEED, summary))


if __name__ == "__main__":
    main()
