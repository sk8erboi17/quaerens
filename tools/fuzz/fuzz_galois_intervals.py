"""Fuzzing differenziale delle connessioni di Galois con gli intervalli
(sezioni 116a, 116b, 117f e 117h di main.c, capitoli 58a e 185 di
checker.c: Esempi 4.19, 4.25, 4.26 ed Esercizio 4.13 di Principles of
Program Analysis).

Uso:
    python3 -I fuzz_galois_intervals.py <mathresearcher> <seme> <quanti> <cartella di lavoro>

I casi di allargamento dell'esercizio 4.23 sono confrontati con una
enumerazione completa degli intervalli ammissibili. Per eseguire solo
questa famiglia impostare FUZZ_GALOIS_WIDENING_ONLY=1.

Seguono due famiglie, meta' e meta'.

(A) alpha_ZI(S), l'intervallo piu' piccolo che contiene un insieme di
interi S = {a x + b y + c | x, y in Z, C} (una o due lettere), con C fatta
di confronti di primo grado e congruenze, congiunti e disgiunti. L'oracolo
percorre due scatole, |x|, |y| <= R e <= 2R, e calcola il minimo e il
massimo dei valori. BUG: un valore dell'insieme oltre un estremo finito
della risposta, o un insieme vuoto per il motore con un elemento trovato.
SUSPECT: un estremo infinito per il motore ma uguale nelle due scatole, o
un estremo finito che l'oracolo non raggiunge (il testimone del motore puo'
stare fuori dalla scatola).

(B) Le tabelle gamma : M -> Interval con M finito: un reticolo di parti di
2 o 3 atomi, o una famiglia di Moore di parti di {1, ..., 4} (chiusa per
intersezione, con l'insieme intero: un reticolo con il meet
dell'intersezione), scritta con le coppie del suo diagramma di Hasse. La
tabella e' a volte costruita completamente moltiplicativa (gamma(m) e' il
meet degli intervalli J_a degli atomi fuori da m) e a volte perturbata.
L'oracolo non usa il Lemma A.4: controlla gamma(meet S) = meet gamma(S) su
tutti i sottoinsiemi S di M, e cerca alpha(l) tra gli elementi di M con
l'aggiunzione alpha(l) <= m <=> l <= gamma(m) per ogni m. Per ogni reticolo
anche una famiglia di Moore (Appendice A), affermata per un sottoinsieme a
caso dei suoi elementi: l'oracolo calcola il meet di ogni sottoinsieme
della famiglia (l'intersezione, l'insieme intero per il vuoto). BUG: una
risposta diversa.

I file prodotti stanno nella cartella di lavoro data, mai nel repository.
"""

import itertools
import os
import random
import subprocess
import sys

INF = float("inf")


# (A) ------------------------------------------------------------------------

def linear(rng, letters):
    # Una forma di primo grado: (testo, funzione).
    coeff = [rng.choice([-3, -2, -1, 1, 2, 3]) for _ in letters]
    c = rng.randint(-6, 6)
    text = ""
    for k, l in zip(coeff, letters):
        sign = "-" if k < 0 else ("+" if text else "")
        mag = "" if abs(k) == 1 else str(abs(k))
        text += (" %s " % sign if text else sign) + mag + l
    if c:
        text += " %s %d" % ("+" if c > 0 else "-", abs(c))
    return text.strip(), (lambda *v, coeff=coeff, c=c: sum(a * b for a, b in zip(coeff, v)) + c)


def atom(rng, letters):
    if rng.random() < 0.25:
        m = rng.choice([2, 3, 4])
        t, f = linear(rng, letters)
        r = rng.randrange(m)
        return "%s \\equiv %d \\pmod{%d}" % (t, r, m), (lambda *v, f=f, m=m, r=r: f(*v) % m == r)
    t, f = linear(rng, letters)
    op = rng.choice(["<", "\\le", ">", "\\ge"])
    b = rng.randint(-8, 8)
    py = {"<": lambda x, b=b: x < b, "\\le": lambda x, b=b: x <= b, ">": lambda x, b=b: x > b, "\\ge": lambda x, b=b: x >= b}[op]
    return "%s %s %d" % (t, op, b), (lambda *v, f=f, py=py: py(f(*v)))


def condition(rng, letters, depth=0):
    if depth >= 2 or rng.random() < 0.4:
        return atom(rng, letters)
    a, fa = condition(rng, letters, depth + 1)
    b, fb = condition(rng, letters, depth + 1)
    if rng.random() < 0.6:
        return "(%s \\land %s)" % (a, b), (lambda *v: fa(*v) and fb(*v))
    return "(%s \\lor %s)" % (a, b), (lambda *v: fa(*v) or fb(*v))


def hull_case(rng):
    letters = ["x"] if rng.random() < 0.5 else ["x", "y"]
    cond, fc = condition(rng, letters)
    head, fh = linear(rng, letters) if len(letters) == 2 or rng.random() < 0.3 else ("x", lambda x: x)
    if len(letters) == 1 and head == "x":
        text = "\\{x \\in \\mathbb{Z} \\mid %s\\}" % cond
    else:
        text = "\\{%s \\mid %s \\in \\mathbb{Z} \\land %s\\}" % (head, ", ".join(letters), cond)
    statement = "\\operatorname{galois} \\models \\alpha_{\\mathit{ZI}}(%s)" % text
    return statement, letters, fc, fh


def box_range(k, radius, fc, fh):
    lo = hi = None
    for v in itertools.product(range(-radius, radius + 1), repeat=k):
        if fc(*v):
            x = fh(*v)
            lo = x if lo is None or x < lo else lo
            hi = x if hi is None or x > hi else hi
    return lo, hi


def parse_interval(text):
    text = text.strip()
    if text.startswith("\\bot"):
        return None
    inner = text[text.index("[") + 1:text.index("]")]
    a, b = [p.strip() for p in inner.split(",")]
    lo = -INF if "infty" in a else int(a)
    hi = INF if "infty" in b else int(b)
    return lo, hi


# (B) ------------------------------------------------------------------------

def random_lattice(rng):
    # Un reticolo come famiglia di insiemi chiusa per intersezione: (nomi,
    # insiemi, coppie del diagramma, definizione LaTeX, nome).
    if rng.random() < 0.4:
        n = rng.choice([2, 3])
        atoms = ["a", "b", "c"][:n]
        sets = [frozenset(s) for r in range(n + 1) for s in itertools.combinations(range(n), r)]
        return {"power": True, "atoms": atoms, "sets": sets, "def": "\\mathit{L} = \\{%s\\}" % ", ".join(atoms), "ref": "\\mathcal{P}(\\mathit{L})"}
    universe = frozenset(range(4))
    family = {universe}
    for _ in range(rng.randint(2, 5)):
        family.add(frozenset(x for x in range(4) if rng.random() < 0.5))
    changed = True
    while changed:
        changed = False
        for p in list(family):
            for q in list(family):
                if p & q not in family:
                    family.add(p & q)
                    changed = True
    sets = sorted(family, key=lambda s: (len(s), sorted(s)))
    names = ["e_{%d}" % i for i in range(len(sets))]
    pairs = []
    for i, p in enumerate(sets):
        for j, q in enumerate(sets):
            if p < q and not any(p < r < q for r in sets):
                pairs.append("%s \\sqsubseteq %s" % (names[i], names[j]))
    d = "\\mathit{L} = (\\{%s\\}, \\{%s\\})" % (", ".join(names), ", ".join(pairs))
    return {"power": False, "names": names, "sets": sets, "def": d, "ref": "\\mathit{L}"}


def element_text(lat, s):
    if lat["power"]:
        return "\\emptyset" if not s else "\\{%s\\}" % ", ".join(lat["atoms"][i] for i in sorted(s))
    return lat["names"][lat["sets"].index(s)]


def imeet(a, b):
    if a is None or b is None:
        return None
    lo, hi = max(a[0], b[0]), min(a[1], b[1])
    return (lo, hi) if lo <= hi else None


def ileq(a, b):
    return a is None or (b is not None and b[0] <= a[0] and a[1] <= b[1])


def itext(a):
    if a is None:
        return "\\bot"
    end = lambda v, left: ("-\\infty" if left else "+\\infty") if v in (INF, -INF) else str(v)
    return "[%s, %s]" % (end(a[0], True), end(a[1], False))


def random_interval(rng):
    if rng.random() < 0.1:
        return None
    lo = -INF if rng.random() < 0.3 else rng.randint(-5, 5)
    hi = INF if rng.random() < 0.3 else rng.randint(-5, 5)
    if lo != -INF and hi != INF and lo > hi:
        lo, hi = hi, lo
    return (lo, hi)


def table_case(rng):
    lat = random_lattice(rng)
    sets = lat["sets"]
    top = max(sets, key=len)
    atoms = sorted(top)
    J = {a: random_interval(rng) for a in atoms}
    gamma = {}
    for s in sets:
        g = (-INF, INF)
        for a in atoms:
            if a not in s:
                g = imeet(g, J[a])
        gamma[s] = g
    if rng.random() < 0.5:
        gamma[rng.choice(sets)] = random_interval(rng)
    rows = ",\\ ".join("\\gamma_{\\mathit{X}}(%s) = %s" % (element_text(lat, s), itext(gamma[s])) for s in sets)
    args = [random_interval(rng) for _ in range(3)]
    return lat, gamma, rows, args


def oracle_table(lat, gamma, args):
    sets = lat["sets"]
    top = max(sets, key=len)

    def meet_sets(group):
        r = top
        for s in group:
            r = r & s
        return r
    multiplicative = True
    for r in range(len(sets) + 1):
        for group in itertools.combinations(sets, r):
            g = (-INF, INF)
            for s in group:
                g = imeet(g, gamma[s])
            if not (ileq(gamma[meet_sets(group)], g) and ileq(g, gamma[meet_sets(group)])):
                multiplicative = False
    alphas = []
    for l in args:
        found = [a for a in sets if all((a <= m) == ileq(l, gamma[m]) for m in sets)]
        alphas.append(found[0] if len(found) == 1 else None)
    return multiplicative, alphas


# ----------------------------------------------------------------------------

def run(program, path, statements):
    with open(path, "w") as f:
        f.write("\\begin{enumerate}\n")
        for s in statements:
            f.write("\\item $\\displaystyle %s$\n" % s)
        f.write("\\end{enumerate}\n")
    out = subprocess.run([program, path], capture_output=True, text=True, timeout=3600).stdout
    lines = [l for l in out.splitlines() if l[:6].strip().rstrip(".").isdigit()]
    return lines


def widening_cases(program, rng, count, work, seed):
    # Fra tutti gli intervalli ammessi da K e dai limiti iniziali scegliamo
    # per inclusione quello minimo che contiene ogni intero dei due operandi.
    # La ricerca finita e' un oracolo separato dal calcolo diretto del motore.
    def finite(values):
        return r"\{%s\}" % ",".join(map(str, values))

    def endpoint(z):
        return r"-\infty" if z == -INF else r"+\infty" if z == INF else str(z)

    statements, expected = [], []
    for case in range(count):
        old = rng.choices(range(-8, 9), k=rng.randrange(7))
        new = rng.choices(range(-12, 13), k=rng.randrange(7))
        cuts = rng.choices(range(-14, 15), k=rng.randrange(8))
        points = old + new
        bounds = None
        if points:
            lower = set(cuts) | {-INF} | ({min(old)} if old else set())
            upper = set(cuts) | {INF} | ({max(old)} if old else set())
            candidates = [(a, b) for a in lower for b in upper if all(a <= z <= b for z in points)]
            bounds = next((a, b) for a, b in candidates if all(c <= a and b <= d for c, d in candidates))
        value = r"\bot" if bounds is None else "[%s, %s]" % tuple(map(endpoint, bounds))
        shown = r"\gamma_{\mathit{ZI}}(%s)" % value
        def operand(values):
            mid = rng.randrange(len(values) + 1)
            return finite(values[:mid]) + r" \cup " + finite(values[mid:])
        question = r"\operatorname{galois} \models %s \nabla_{%s} %s" % (operand(old), finite(cuts), operand(new))
        if case % 3 == 0:
            statements.append(question)
            expected.append(("SOLVED", shown))
        else:
            right = shown if case % 3 == 1 else r"\gamma_{\mathit{ZI}}([97,98])"
            statements.append(question + " = " + right)
            expected.append(("PROVED" if right == shown else "FALSE", None))
    lines = run(program, os.path.join(work, "widening_%d.tex" % seed), statements)
    bugs = 0
    for i, (status, answer) in enumerate(expected):
        line = lines[i] if i < len(lines) else ""
        words = line.split()
        if len(words) < 2 or words[1].rstrip(":") != status or (answer and not line.endswith(answer)):
            bugs += 1
            print("BUG: expected %s %s, obtained %s for %s" % (status, answer or "", line, statements[i]))
    if len(lines) > len(expected):
        bugs += 1
        print("BUG: extra widening verdicts")
    print("seed %d: %d induced widenings, %d BUG" % (seed, count, bugs))
    return bugs


def main():
    if len(sys.argv) != 5:
        print(__doc__)
        sys.exit(2)
    program, seed, count, work = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
    os.makedirs(work, exist_ok=True)
    rng = random.Random(seed)
    widening_bugs = widening_cases(program, rng, count, work, seed)
    if os.environ.get("FUZZ_GALOIS_WIDENING_ONLY"):
        sys.exit(int(bool(widening_bugs)))
    rng = random.Random(seed)
    hulls, tables = [], []
    for i in range(count):
        (hulls if i % 2 == 0 else tables).append(hull_case(rng) if i % 2 == 0 else table_case(rng))
    bugs = widening_bugs
    suspects = undecided = 0

    lines = run(program, os.path.join(work, "hulls_%d.tex" % seed), [h[0] for h in hulls])
    for (statement, letters, fc, fh), line in zip(hulls, lines):
        if "SOLVED" not in line:
            undecided += 1
            continue
        answer = parse_interval(line.split(") = ")[-1])
        k = len(letters)
        r1 = 30 if k == 2 else 300
        lo1, hi1 = box_range(k, r1, fc, fh)
        lo2, hi2 = box_range(k, 2 * r1, fc, fh)
        if answer is None:
            if lo2 is not None:
                bugs += 1
                print("BUG: empty for the engine, but %d is in the set: %s" % (lo2, statement))
            continue
        lo, hi = answer
        if lo2 is not None and (lo2 < lo or hi2 > hi):
            bugs += 1
            print("BUG: [%s, %s] but the box has [%s, %s]: %s" % (lo, hi, lo2, hi2, statement))
            continue
        for end, one, two, name in ((lo, lo1, lo2, "left"), (hi, hi1, hi2, "right")):
            if end in (INF, -INF):
                if one is not None and one == two:
                    suspects += 1
                    print("SUSPECT: %s end infinite, but the same in both boxes: %s" % (name, statement))
            elif two is None or two != end:
                suspects += 1
                print("SUSPECT: %s end %s not reached in the box: %s" % (name, end, statement))

    statements = []
    families = []
    for lat, gamma, rows, args in tables:
        sets = lat["sets"]
        family = sorted(rng.sample(sets, min(len(sets), rng.randint(1, 6))), key=lambda x: (len(x), sorted(x)))
        families.append(family)
        adj = "\\exists \\alpha\\ \\forall l \\in \\mathit{Interval}\\ \\forall m \\in %s\\ (\\alpha(l) \\sqsubseteq m \\iff l \\sqsubseteq \\gamma_{\\mathit{X}}(m))" % lat["ref"]
        statements.append("\\operatorname{galois}\\left(%s,\\ %s\\right) \\models %s" % (lat["def"], rows, adj))
        statements.append("\\operatorname{galois}\\left(%s,\\ %s\\right) \\models %s" % (lat["def"], rows, " \\land ".join("\\alpha_{\\mathit{X}}(%s)" % itext(a) for a in args)))
        text = "\\{%s\\}" % ", ".join(element_text(lat, x) for x in family)
        statements.append("\\operatorname{galois}\\left(%s\\right) \\models \\forall Y' \\subseteq %s\\ (\\bigsqcap Y' \\in %s)" % (lat["def"], text, text))
    lines = run(program, os.path.join(work, "tables_%d.tex" % seed), statements)
    for t, (lat, gamma, rows, args) in enumerate(tables):
        multiplicative, alphas = oracle_table(lat, gamma, args)
        claim, request, moore = lines[3 * t], lines[3 * t + 1], lines[3 * t + 2]
        top = max(lat["sets"], key=len)
        closed = all(frozenset.intersection(top, *group) in families[t] for r in range(len(families[t]) + 1) for group in itertools.combinations(families[t], r))
        if ("PROVED" in moore) != closed or ("PROVED" not in moore and "FALSE" not in moore):
            bugs += 1
            print("BUG: Moore family %s for the engine, %s for the oracle: %s" % (moore[:60], closed, statements[3 * t + 2]))
        said = "PROVED" in claim and "FALSE" not in claim
        if ("PROVED" not in claim and "FALSE" not in claim) or said != multiplicative:
            bugs += 1
            print("BUG: adjunction %s for the engine, %s for the oracle: %s" % (claim[:80], multiplicative, statements[3 * t]))
        if not multiplicative:
            if "FALSE" not in request:
                bugs += 1
                print("BUG: a lower adjoint was given where none exists: %s" % statements[3 * t + 1])
            continue
        if "SOLVED" not in request:
            bugs += 1
            print("BUG: request not solved: %s" % request[:200])
            continue
        values = [v.strip() for v in request.split(": ", 1)[1].split(" \\land ")]
        for a, v in zip(alphas, values):
            if a is None or v.split(") = ")[-1].strip() != element_text(lat, a):
                bugs += 1
                print("BUG: %s, oracle %s: %s" % (v, None if a is None else element_text(lat, a), statements[3 * t + 1]))
    print("seed %d: %d hulls (%d not decided), %d tables, %d BUG, %d SUSPECT" % (seed, len(hulls), undecided, len(tables), bugs, suspects))


if __name__ == "__main__":
    main()
