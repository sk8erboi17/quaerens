"""Fuzzing differenziale delle mappe senza regola (18p-22 di main.c, e il
capitolo 23 del verificatore).

Uso:
    python3 -I fuzz_uninterpreted.py <eseguibile> <seme> <quanti> <cartella di lavoro>

Genera enunciati su mappe dichiarate di cui le ipotesi dicono solo
qualcosa, di tre famiglie:

  - ground: una o due mappe, ipotesi senza quantificatori (f(c) = v,
    f(c) \\ge v), e una tesi "per ogni x, y" con le mappe applicate a forme
    di primo grado nelle lettere: g(x) > 0 con x = y + 1, f(x) = f(y), f(0)
    nel codominio. Interi (Z, N, N_0) o razionali;
  - recursion: f da N_0 a Z con f(0) = c e f(n) = A f(n - 1) + a n + b per
    n \\ge 1 (o la stessa scritta con f(n + 1)), e la tesi "s = f(i)
    implica s A + ... = f(i + 1)", giusta o spostata di poco;
  - contract: h da Z a Z con h(x) \\ge a x + b per gli x di una guardia, e
    una tesi su h(y + k) per gli y di un'altra guardia.

L'oracolo non sceglie istanze e non elimina nulla: calcola.

  - ground: prova tutti i valori delle lettere in una finestra piccola e,
    per ogni punto in cui una mappa è applicata, tutti i valori in una
    finestra (nel codominio se il punto sta nel dominio, qualsiasi
    altrimenti: è la lettura di 22a di checker.c, una funzione su tutti i
    numeri con i valori nel codominio sui punti del dominio). Un'assegnazione
    in cui le ipotesi valgono e la tesi no è un controesempio vero: le mappe
    prendono quei valori in quei punti e un valore qualsiasi del codominio
    altrove. Se nessuna assegnazione soddisfa le sole ipotesi, le ipotesi
    non descrivono nessuna mappa: i loro punti sono numeri scritti e i loro
    valori stanno nella finestra, quindi la ricerca è completa.
  - recursion: le ipotesi determinano f su N_0; l'oracolo calcola f(0),
    ..., f(301) con gli interi di Python e prova la tesi per i da 0 a 300.
    Una differenza di polinomi non nulla ha pochi zeri, e i coefficienti
    sono piccoli: la finestra trova ogni tesi falsa.
  - contract: la tesi chiede che h(y + k) sia grande; la mappa più piccola
    che soddisfa l'ipotesi, h(x) = a x + b dove vale la guardia e -10^9
    altrove, è un modello vero, e l'oracolo prova la tesi su di lei per y da
    -200 a 200. Se fallisce, quel modello è un controesempio.

BUG: dimostrato un enunciato che l'oracolo smentisce con un modello;
dimostrato un enunciato ground con ipotesi che nessuna mappa soddisfa;
FALSO con un'ipotesi universale, o con un controesempio che non regge
(lettera fuori dal suo insieme, punto fuori dal dominio, valore fuori dal
codominio, ipotesi falsa o tesi vera nel punto); un passo scartato dal
controllo indipendente.
NOTE: un enunciato ground falso nella finestra e non smentito, o uno
dimostrato senza un certificato verificato.
"""
import itertools
import os
import random
import re
import subprocess
import sys
from fractions import Fraction

MR, SEED, COUNT, WORK = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
rnd = random.Random(SEED)

# Gli insiemi: il nome LaTeX, il genere ("int" o "rat") e l'estremo
# inferiore, incluso (None se non c'è).
SETS = {
    "Z": (r"\mathbb{Z}", "int", None),
    "N": (r"\mathbb{N}", "int", 1),
    "N0": (r"\mathbb{N}_{0}", "int", 0),
    "Q": (r"\mathbb{Q}", "rat", None),
}
RELATIONS = {"=": "=", "ne": r"\neq", "<": "<", "le": r"\le", ">": ">", "ge": r"\ge"}


def contains(set_name, v):
    """Ritorna 1 se il numero v sta nell'insieme set_name."""
    _, kind, low = SETS[set_name]
    if kind == "int" and v.denominator != 1:
        return False
    return low is None or v >= low


def compare(rel, a, b):
    """Il confronto rel tra i numeri a e b."""
    return {"=": a == b, "ne": a != b, "<": a < b, "le": a <= b, ">": a > b, "ge": a >= b}[rel]


# Le espressioni. Un argomento è una forma di primo grado nelle lettere,
# (coefficienti, costante); un membro di un confronto è una lista di
# addendi (coefficiente, atomo) più una costante, con l'atomo una lettera
# ("var", x) o un'applicazione ("app", f, argomento).

def affine_tex(coef, const):
    """La forma c_1 x_1 + ... + d in LaTeX: x + 1, 2y - 3, 0."""
    parts = []
    for letter, c in coef:
        if c == 0:
            continue
        size = "" if abs(c) == 1 else str(abs(c))
        parts.append(("- " if c < 0 else "+ ") + size + letter)
    if const != 0 or not parts:
        parts.append(("- " if const < 0 else "+ ") + str(abs(const)))
    text = " ".join(parts)
    return text[2:] if text.startswith("+ ") else "-" + text[2:]


def affine_value(arg, point):
    """Il valore della forma arg nel punto delle lettere."""
    coef, const = arg
    return sum((Fraction(c) * point[l] for l, c in coef), Fraction(const))


def atom_tex(atom):
    return atom[1] if atom[0] == "var" else "%s(%s)" % (atom[1], affine_tex(*atom[2]))


def side_tex(side):
    """Un membro: addendi e costante, in LaTeX."""
    terms, const = side
    parts = []
    for c, atom in terms:
        if c == 0:
            continue
        size = "" if abs(c) == 1 else str(abs(c)) + " "
        parts.append(("- " if c < 0 else "+ ") + size + atom_tex(atom))
    if const != 0 or not parts:
        parts.append(("- " if const < 0 else "+ ") + str(abs(const)))
    text = " ".join(parts)
    return text[2:] if text.startswith("+ ") else "-" + text[2:]


def condition_tex(node):
    kind = node[0]
    if kind == "cmp":
        return "%s %s %s" % (side_tex(node[2]), RELATIONS[node[1]], side_tex(node[3]))
    if kind == "not":
        return r"\lnot (%s)" % condition_tex(node[1])
    word = {"and": r"\land", "or": r"\lor", "implies": r"\implies"}[kind]
    def wrapped(n):
        return condition_tex(n) if n[0] in ("cmp", "not") else "(%s)" % condition_tex(n)
    return "%s %s %s" % (wrapped(node[1]), word, wrapped(node[2]))


def applications(node, out):
    """Mette in out le applicazioni (mappa, argomento) della condizione."""
    if node[0] == "cmp":
        for side in node[2:]:
            for _, atom in side[0]:
                if atom[0] == "app":
                    out.append((atom[1], atom[2]))
    else:
        for child in node[1:]:
            applications(child, out)


def holds(node, point, table):
    """Il valore della condizione con le lettere point e le mappe table
    (dizionario (mappa, punto) -> valore)."""
    kind = node[0]
    if kind == "cmp":
        values = []
        for terms, const in node[2:]:
            total = Fraction(const)
            for c, atom in terms:
                total += c * (point[atom[1]] if atom[0] == "var" else table[(atom[1], affine_value(atom[2], point))])
            values.append(total)
        return compare(node[1], values[0], values[1])
    if kind == "not":
        return not holds(node[1], point, table)
    a, b = holds(node[1], point, table), holds(node[2], point, table)
    return {"and": a and b, "or": a or b, "implies": (not a) or b}[kind]


# FAMIGLIA ground.

def window(set_name, kind_values):
    """I valori di prova di un insieme: quelli della finestra che ci stanno."""
    return [v for v in kind_values if contains(set_name, v)]


def make_ground():
    kind = "rat" if rnd.random() < 0.2 else "int"
    names = ["Q"] if kind == "rat" else ["Z", "Z", "N", "N0"]
    maps = {m: (rnd.choice(names), rnd.choice(names)) for m in rnd.sample("fg", rnd.choice([1, 1, 2]))}
    letters = rnd.sample("xy", rnd.choice([1, 2, 2]))
    sets = {l: rnd.choice(names) for l in letters}

    def arg():
        coef = [(l, rnd.choice([1, 1, 1, 2, -1])) for l in letters if rnd.random() < 0.7]
        if not coef:
            coef = [(rnd.choice(letters), 1)]
        return (coef, rnd.choice([0, 0, 0, 1, -1, 2]))

    def app():
        return ("app", rnd.choice(sorted(maps)), arg())

    # Le ipotesi senza quantificatori: valori in punti scritti.
    hypotheses = []
    for _ in range(rnd.choice([0, 0, 1, 2])):
        m = rnd.choice(sorted(maps))
        point = ([], rnd.choice([0, 1, 2, -1, 3]))
        rel = rnd.choice(["=", "=", "ge", "le"])
        hypotheses.append(("cmp", rel, ([(1, ("app", m, point))], 0), ([], rnd.randint(-2, 2))))

    # La tesi: una premessa sulle lettere e sulle mappe, una conclusione.
    premise = []
    if len(letters) == 2 and rnd.random() < 0.7:
        x, y = letters
        premise.append(("cmp", "=", ([(1, ("var", x))], 0), ([(1, ("var", y))], rnd.choice([0, 1, 1, -1, 2]))))
    if rnd.random() < 0.4:
        premise.append(("cmp", rnd.choice(["ge", "<"]), ([(1, ("var", rnd.choice(letters)))], 0), ([], rnd.choice([0, 1, 3]))))
    if rnd.random() < 0.6:
        premise.append(("cmp", rnd.choice(["=", ">", "ge"]), ([(1, app())], 0), ([], rnd.choice([0, 1, 2]))))
    shape = rnd.random()
    if shape < 0.4:
        conclusion = ("cmp", rnd.choice(["=", "=", "le", "ge"]), ([(1, app())], 0), ([(1, app())], 0))
    elif shape < 0.8:
        conclusion = ("cmp", rnd.choice(["=", ">", "ge", "le"]), ([(1, app())], 0), ([], rnd.choice([0, 1, 2, -1])))
    else:
        conclusion = ("cmp", rnd.choice(["ge", ">", "<"]), ([(1, app())], rnd.choice([0, 1])), ([(1, ("var", rnd.choice(letters)))], 0))
    body = conclusion
    if premise:
        joined = premise[0]
        for p in premise[1:]:
            joined = ("and", joined, p)
        body = ("implies", joined, conclusion)

    # Il testo: le dichiarazioni e le ipotesi, poi la tesi.
    parts = [r"%s \colon %s \to %s" % (m, SETS[d][0], SETS[c][0]) for m, (d, c) in sorted(maps.items())]
    parts += [condition_tex(h) for h in hypotheses]
    premise_tex = parts[0] if len(parts) == 1 else "(%s)" % r" \land ".join(parts)
    chain = r"\ ".join(r"\forall %s \in %s" % (l, SETS[sets[l]][0]) for l in letters)
    statement = r"$\displaystyle %s \implies %s\ (%s)$" % (premise_tex, chain, condition_tex(body))
    return statement, ("ground", kind, maps, letters, sets, hypotheses, body)


def ground_values(kind):
    """Le finestre: quella delle lettere e quella dei valori delle mappe.
    Tra gli interi tutte e due da -3 a 3; tra i razionali le lettere sono i
    mezzi da -3/2 a 2, e i valori gli interi da -3 a 3 con i mezzi tra -3/2
    e 3/2. Le ipotesi confrontano un valore con un intero tra -2 e 2, e
    nella finestra dei valori c'è sempre un numero che le soddisfa se ce
    n'è uno: per questo la ricerca di un modello delle sole ipotesi è
    completa."""
    if kind == "int":
        values = [Fraction(v) for v in range(-3, 4)]
        return values, values
    halves = [Fraction(v, 2) for v in range(-3, 4)]
    return [Fraction(v, 2) for v in range(-3, 5)], sorted(set(halves) | {Fraction(v) for v in range(-3, 4)})


def ground_search(case, want_model_only=False, inside=False):
    """Cerca nella finestra un controesempio (o, con want_model_only, un
    modello delle sole ipotesi). Con inside, solo i controesempi con ogni
    punto applicato nel dominio della sua mappa: quelli che valgono anche
    per una mappa da A a B letta come nei libri, e che il certificato fails
    sa scrivere. Ritorna l'assegnazione trovata o None."""
    _, kind, maps, letters, sets, hypotheses, body = case
    letter_values, values = ground_values(kind)
    letter_ranges = [[None]] if want_model_only else [window(sets[l], letter_values) for l in letters]
    for choice in itertools.product(*letter_ranges):
        point = {} if want_model_only else dict(zip(letters, choice))
        apps = []
        for h in hypotheses:
            applications(h, apps)
        if not want_model_only:
            applications(body, apps)
        points = sorted({(m, affine_value(a, point)) for m, a in apps})
        if inside and not all(contains(maps[m][0], at) for m, at in points):
            continue
        ranges = []
        for m, at in points:
            domain, codomain = maps[m]
            ranges.append(window(codomain, values) if contains(domain, at) else values)
        for assignment in itertools.product(*ranges):
            table = dict(zip(points, assignment))
            if not all(holds(h, point, table) for h in hypotheses):
                continue
            if want_model_only or not holds(body, point, table):
                return point, table
    return None


def check_counterexample(case, text):
    """Rilegge il controesempio del programma, "x = 1, g(1) = -1", e lo
    controlla da sé. Ritorna il problema, o None se regge."""
    _, kind, maps, letters, sets, hypotheses, body = case
    found = re.search(r"counterexample (.*?)(;|$)", text)
    if not found:
        return "BUG: FALSE without a counterexample"
    point, table = {}, {}
    for name, at, value in re.findall(r"([a-z])(?:\((-?\d+(?:/\d+)?)\))? = (-?\d+(?:/\d+)?)", found.group(1)):
        if at:
            table[(name, Fraction(at))] = Fraction(value)
        else:
            point[name] = Fraction(value)
    for l in letters:
        if l not in point or not contains(sets[l], point[l]):
            return "BUG: the counterexample gives %s no value of its set" % l
    for (m, at), v in table.items():
        domain, codomain = maps[m]
        if not contains(domain, at) or not contains(codomain, v):
            return "BUG: the counterexample has %s(%s) = %s outside the domain or the codomain" % (m, at, v)
    try:
        if not all(holds(h, point, table) for h in hypotheses):
            return "BUG: a hypothesis fails at the counterexample"
        if holds(body, point, table):
            return "BUG: the statement holds at the counterexample"
    except KeyError as missing:
        return "BUG: the counterexample has no value for %s" % (missing,)
    return None


def contract_steps(case, text):
    """Un FALSE su un contratto. Dall'8 dicembre 2026 (18p-140 di main.c) è
    lecito quando l'ipotesi sta nel frammento delle proprietà degli array,
    cioè con a = 0: h(x) \\ge b per x \\ge g0, dove x compare solo nella
    guardia e come argomento di h. Il controesempio dà le mappe a gradini:
    h vale, in x, quanto nel più grande punto della tabella che non supera
    x (nel più piccolo se x sta sotto tutti). L'oracolo calcola l'ipotesi
    su ogni x di una finestra che contiene i punti della tabella e g0 con
    tre interi in più da ogni parte: oltre, h e la guardia sono costanti, e
    la finestra decide; poi la tesi nel punto. Ritorna il problema, o None."""
    _, a, b, guarded, g0, k, c, d, h0 = case
    if a != 0:
        return "BUG: FALSE with a hypothesis that has a for every outside the array property fragment"
    found = re.search(r"counterexample (.*?);", text)
    if not found:
        return "BUG: a FALSE without a readable counterexample"
    point, table = {}, {}
    for part in found.group(1).split(", "):
        m = re.fullmatch(r"h\((-?\d+)\) = (-?\d+)", part.strip())
        if m:
            table[int(m.group(1))] = int(m.group(2))
            continue
        m = re.fullmatch(r"([a-z]) = (-?\d+)", part.strip())
        if not m:
            return "BUG: a FALSE without a readable counterexample"
        point[m.group(1)] = int(m.group(2))
    if not table or "y" not in point:
        return "BUG: a FALSE without a readable counterexample"
    points = sorted(table)

    def h(x):
        below = [p for p in points if p <= x]
        return table[below[-1] if below else points[0]]
    reach = max([abs(p) for p in points] + [abs(g0)]) + 3
    if any((not guarded or x >= g0) and h(x) < b for x in range(-reach, reach + 1)):
        return "BUG: the hypothesis fails for the maps constant between the points of the counterexample"
    y = point["y"]
    value = h(y + k)
    if "r" in point and point["r"] != value:
        return "BUG: the counterexample gives r a value that is not h at its point"
    if y >= h0 and not value >= c * y + d:
        return None
    return "BUG: the statement holds at the counterexample"


# FAMIGLIA recursion.

def make_recursion():
    A = rnd.choice([1, 1, 1, 2, -1])
    a, b, c0 = rnd.randint(-2, 2), rnd.randint(-2, 2), rnd.randint(-3, 3)
    shifted = rnd.random() < 0.4
    if shifted:
        rule = r"\forall n \in \mathbb{N}_{0}\ (f(n + 1) = %s)" % side_tex(([(A, ("app", "f", ([("n", 1)], 0))), (a, ("var", "n"))], a + b))
    else:
        rule = r"\forall n \in \mathbb{N}\ (f(n) = %s)" % side_tex(([(A, ("app", "f", ([("n", 1)], -1))), (a, ("var", "n"))], b))
    # f(i + 1) = A f(i) + a (i + 1) + b: la tesi giusta, o spostata.
    ca, cc, rel = a, a + b, "="
    change = rnd.random()
    if change < 0.2:
        cc += rnd.choice([1, -1])
    elif change < 0.35:
        ca += rnd.choice([1, -1])
    elif change < 0.5:
        rel = rnd.choice(["le", "ge", "<", ">"])
    bound = rnd.choice([None, None, 10, 100])
    left = side_tex(([(A, ("var", "s")), (ca, ("var", "i"))], cc))
    guard = r"s = f(i)" + (r" \land i < %d" % bound if bound else "")
    statement = (r"$\displaystyle (f \colon \mathbb{N}_{0} \to \mathbb{Z} \land f(0) = %d \land %s) \implies \forall i \in \mathbb{N}_{0}\ "
                 r"\forall s \in \mathbb{Z}\ (%s \implies %s %s f(i + 1))$" % (c0, rule, guard, left, RELATIONS[rel]))
    return statement, ("recursion", A, a, b, c0, ca, cc, rel, bound)


def recursion_true(case):
    """La tesi, con f calcolata da f(0) e dalla regola, per i da 0 a 300."""
    _, A, a, b, c0, ca, cc, rel, bound = case
    f = [c0]
    for n in range(1, 302):
        f.append(A * f[n - 1] + a * n + b)
    for i in range(301):
        if bound is not None and i >= bound:
            break
        if not compare(rel, A * f[i] + ca * i + cc, f[i + 1]):
            return False
    return True


# FAMIGLIA contract.

def make_contract():
    a, b = rnd.choice([1, 1, 2, 0, -1]), rnd.randint(-2, 2)
    guarded = rnd.random() < 0.7
    g0 = rnd.randint(-2, 2)
    k = rnd.choice([0, 0, 1, -1])
    c, d = rnd.choice([a, a, a - 1, a + 1]), rnd.choice([b, b, b - 1, b + 1, b + a * k])
    h0 = rnd.choice([g0, g0, g0 - 1, g0 + 1, g0 - k])
    hypothesis_body = r"h(x) \ge %s" % side_tex(([(a, ("var", "x"))], b))
    if guarded:
        hypothesis_body = r"x \ge %d \implies %s" % (g0, hypothesis_body)
    argument = affine_tex([("y", 1)], k)
    right = side_tex(([(c, ("var", "y"))], d))
    if rnd.random() < 0.5:
        body = r"y \ge %d \implies h(%s) \ge %s" % (h0, argument, right)
    else:
        body = r"y \ge %d \land r = h(%s) \implies r \ge %s" % (h0, argument, right)
    chain = r"\forall y, r \in \mathbb{Z}" if "r =" in body else r"\forall y \in \mathbb{Z}"
    statement = (r"$\displaystyle (h \colon \mathbb{Z} \to \mathbb{Z} \land \forall x \in \mathbb{Z}\ (%s)) \implies %s\ (%s)$"
                 % (hypothesis_body, chain, body))
    return statement, ("contract", a, b, guarded, g0, k, c, d, h0)


def contract_true(case):
    """La tesi sulla mappa più piccola che soddisfa l'ipotesi."""
    _, a, b, guarded, g0, k, c, d, h0 = case
    def h(x):
        return a * x + b if not guarded or x >= g0 else -10 ** 9
    return all(h(y + k) >= c * y + d for y in range(max(h0, -200), 201))


# L'esecuzione e il confronto.

def run(path, count):
    result = subprocess.run([MR, path], capture_output=True, text=True, timeout=3600)
    lines = [l.split(". ", 1)[1] for l in result.stdout.splitlines() if re.match(r"\s*\d+\. ", l)]
    if len(lines) != count or result.returncode not in (0, 1):
        print("BUG: the program answered %d of %d statements (exit %d)\n%s" % (len(lines), count, result.returncode, result.stderr[-2000:]))
        sys.exit(1)
    if "WARNING" in result.stdout:
        print("BUG: a step failed its independent check: %s" % [l for l in result.stdout.splitlines() if "WARNING" in l][0])
    return lines


def main():
    makers = [make_ground, make_ground, make_recursion, make_contract]
    cases = [rnd.choice(makers)() for _ in range(COUNT)]
    path = os.path.join(WORK, "uninterpreted_%d.tex" % SEED)
    with open(path, "w", encoding="utf-8") as out:
        out.write("\\begin{enumerate}\n")
        for statement, _ in cases:
            out.write("\\item %s\n" % statement)
        out.write("\\end{enumerate}\n")
    tally = {}
    for number, (text, (statement, case)) in enumerate(zip(run(path, COUNT), cases), 1):
        family = case[0]
        verdict = "P" if text.startswith("PROVED") else "R" if text.startswith("FALSE") else "N"
        problem = None
        if family == "ground":
            refuted = ground_search(case) is not None
            vacuous = ground_search(case, want_model_only=True) is None
            truth = "vacuous" if vacuous else "false" if refuted else "true?"
            if verdict == "P" and refuted:
                problem = "BUG: proved, but maps in the window refute it"
            elif verdict == "P" and vacuous:
                problem = "BUG: proved from hypotheses that no map satisfies"
            elif verdict == "R":
                problem = check_counterexample(case, text)
            elif verdict == "N" and not vacuous and ground_search(case, inside=True) is not None:
                problem = "NOTE: false in the window at points of the domains, not refuted (%s)" % text[:120]
        else:
            true = recursion_true(case) if family == "recursion" else contract_true(case)
            truth = "true" if true else "false"
            if verdict == "P" and not true:
                problem = "BUG: proved, but a model of the hypotheses refutes it"
            elif verdict == "R":
                problem = contract_steps(case, text) if family == "contract" else \
                    "BUG: FALSE with a hypothesis that has a for every outside the array property fragment"
        if verdict == "P" and not problem and "certificate checked" not in text:
            problem = "NOTE: proved without a checked certificate (%s)" % text[:120]
        key = (family, truth, verdict)
        tally[key] = tally.get(key, 0) + 1
        if problem:
            print("%s\n   %d: %s\n   %s" % (problem, number, statement, text[:200]))
    print("uninterpreted seed %d:" % SEED, ", ".join("%s/%s/%s=%d" % (f, t, v, n) for (f, t, v), n in sorted(tally.items())))


main()
