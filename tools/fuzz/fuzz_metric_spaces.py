"""Fuzzing differenziale degli enunciati su ogni spazio metrico (\\mathbf{Met}).

Uso: python3 -I fuzz_metric_spaces.py <eseguibile> <seme> <quanti> <cartella di lavoro>

La famiglia è quella dei capitoli 165-168 di main.c (sezione 5.46 di
INSTRUCTION.md): "per ogni spazio metrico (X, d), ogni seconda distanza e
su X, ogni \\varphi : X \\to X con un'ipotesi, la funzione (x, y) \\mapsto E
è una distanza", con E costruita da d, e e d(\\varphi(x), \\varphi(y)) con
somme, multipli, massimi, minimi con una costante, differenze, quadrati.
Gli enunciati sono generati a caso, insieme alla loro verità.

L'oracolo è scritto qui e non chiama mai il programma. Ha due metodi, nessuno
dei quali è quello del programma:

  - la costruzione: E è fatta solo con le regole che conservano gli assiomi
    di una distanza (teoremi classici: d e e sono distanze; a M con a > 0,
    M_1 + M_2, \\max(M_1, M_2), \\min(M, c) con c > 0 lo sono se M, M_1, M_2
    lo sono; d(\\varphi(x), \\varphi(y)) lo è se \\varphi è iniettiva, o
    un'isometria, ed è sempre una pseudodistanza, che può valere 0 fuori
    dalla diagonale; la somma e il massimo di una distanza e di una
    pseudodistanza sono distanze, e \\min(M, M) = M); allora l'enunciato è vero per ogni spazio;
  - il catalogo: gli spazi finiti con 1, 2, 3 o 4 punti, tutte le distanze
    con valori in {1/2, 1, 3/2, 2, 3} che rispettano gli assiomi (frazioni
    esatte), tutte le mappe \\varphi con l'ipotesi richiesta; un
    controesempio dice che l'enunciato è falso.

Se la costruzione non garantisce la verità e il catalogo non trova un
controesempio, l'oracolo non sa.

BUG: un verdetto contrario all'oracolo, o PROVED / FALSE senza "certificate
checked".
SUSPECT: un verdetto che l'oracolo non sa confermare.
NOTE: un enunciato falso per l'oracolo che il programma non decide (il suo
catalogo è più piccolo: tre punti, valori da 1/2 a 3).
"""
import fractions
import itertools
import os
import random
from functools import lru_cache
import subprocess
import sys

MR, SEED, COUNT, WORK = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
rnd = random.Random(SEED)
F = fractions.Fraction


# LE ESPRESSIONI: alberi (op, figli...) con la verità della costruzione.
# Le foglie: "d", "e" (le due distanze), "phi" (d dopo \varphi).

def latex(t):
    """La scrittura LaTeX di E(x, y)."""
    op = t[0]
    if op == "d":
        return "d(x, y)"
    if op == "e":
        return "e(x, y)"
    if op == "phi":
        return "d(\\varphi(x), \\varphi(y))"
    if op == "scale":
        return "%s (%s)" % (num(t[1]), latex(t[2]))
    if op == "add":
        return "(%s) + (%s)" % (latex(t[1]), latex(t[2]))
    if op == "sub":
        return "(%s) - (%s)" % (latex(t[1]), latex(t[2]))
    if op == "max":
        return "\\max(%s, %s)" % (latex(t[1]), latex(t[2]))
    if op == "min":
        return "\\min(%s, %s)" % (latex(t[1]), latex(t[2]))
    if op == "minc":
        return "\\min(%s, %s)" % (latex(t[1]), num(t[2]))
    if op == "shift":
        return "(%s) + %s" % (latex(t[1]), num(t[2]))
    if op == "square":
        return "(%s)^{2}" % latex(t[1])
    raise ValueError(op)


def num(q):
    """Il numero razionale q in LaTeX (\\frac per le frazioni)."""
    q = F(q)
    if q.denominator == 1:
        return str(q.numerator)
    sign = "-" if q < 0 else ""
    return "%s\\frac{%d}{%d}" % (sign, abs(q.numerator), q.denominator)


def edge_value(t, d, e, pullback):
    """Il valore esatto di E(x, y) su uno spazio del catalogo."""
    op = t[0]
    if op == "d":
        return d
    if op == "e":
        return e
    if op == "phi":
        return pullback
    if op == "scale":
        return F(t[1]) * edge_value(t[2], d, e, pullback)
    if op in ("add", "sub", "max", "min"):
        a, b = edge_value(t[1], d, e, pullback), edge_value(t[2], d, e, pullback)
        return {"add": a + b, "sub": a - b, "max": max(a, b), "min": min(a, b)}[op]
    if op == "minc":
        return min(edge_value(t[1], d, e, pullback), F(t[2]))
    if op == "shift":
        return edge_value(t[1], d, e, pullback) + F(t[2])
    if op == "square":
        return edge_value(t[1], d, e, pullback) ** 2
    raise ValueError(op)


def value(t, d, e, phi, x, y):
    """Le tre distanze di ingresso sul lato ordinato (x, y)."""
    return edge_value(t, d[x][y], e[x][y], d[phi[x]][phi[y]])


def generate(depth):
    """Un'espressione a caso (le foglie, poi le regole)."""
    if depth == 0 or rnd.random() < 0.3:
        return (rnd.choice(["d", "e", "phi"]),)
    rule = rnd.choice(["scale", "add", "max", "minc", "sub", "min", "shift", "square", "badscale"])
    a = generate(depth - 1)
    if rule == "scale":
        return ("scale", rnd.choice([F(1, 2), 2, 3]), a)
    if rule == "badscale":
        return ("scale", rnd.choice([0, -1]), a)
    if rule == "minc":
        return ("minc", a, rnd.choice([F(1, 2), 1, 2]))
    if rule == "shift":
        return ("shift", a, rnd.choice([1, -1]))
    if rule == "square":
        return ("square", a)
    return (rule, a, generate(depth - 1))


def kind(t, phi_metric):
    """Che cosa E è per costruzione, su ogni spazio: "metric" (una
    distanza), "pseudo" (una pseudodistanza: gli assiomi tranne
    E(x, y) = 0 \\implies x = y), o None (la costruzione non lo garantisce).
    phi_metric dice se d(\\varphi(x), \\varphi(y)) è una distanza
    (\\varphi iniettiva o un'isometria)."""
    op = t[0]
    if op in ("d", "e"):
        return "metric"
    if op == "phi":
        return "metric" if phi_metric else "pseudo"
    if op == "scale":
        return kind(t[2], phi_metric) if t[1] > 0 else None
    if op == "minc":
        return kind(t[1], phi_metric) if t[2] > 0 else None
    if op in ("add", "max"):
        ka, kb = kind(t[1], phi_metric), kind(t[2], phi_metric)
        if ka is None or kb is None:
            return None
        return "metric" if "metric" in (ka, kb) else "pseudo"
    if op == "min" and t[1] == t[2]:
        return kind(t[1], phi_metric)
    return None


def uses(t, leaf):
    """L'espressione t contiene la foglia leaf?"""
    return t[0] == leaf or any(isinstance(k, tuple) and uses(k, leaf) for k in t[1:])


# IL CATALOGO DELL'ORACOLO.

VALUES = [F(1, 2), F(1), F(3, 2), F(2), F(3)]


def metrics(n):
    """Tutte le distanze su n punti con valori in VALUES."""
    pairs = [(i, j) for i in range(n) for j in range(i + 1, n)]
    for choice in itertools.product(VALUES, repeat=len(pairs)):
        d = [[F(0)] * n for _ in range(n)]
        for (i, j), v in zip(pairs, choice):
            d[i][j] = d[j][i] = v
        if all(d[i][k] <= d[i][j] + d[j][k] for i in range(n) for j in range(n) for k in range(n)):
            yield d


def is_distance(t, d, e, phi, n):
    """E soddisfa i quattro assiomi sullo spazio finito di n punti?"""
    v = [[value(t, d, e, phi, x, y) for y in range(n)] for x in range(n)]
    for x in range(n):
        for y in range(n):
            if v[x][y] < 0 or (v[x][y] == 0) != (x == y) or v[x][y] != v[y][x]:
                return False
            for z in range(n):
                if v[x][z] > v[x][y] + v[y][z]:
                    return False
    return True


def counterexample(t, hypothesis):
    """Il primo numero di punti che ammette una violazione nel catalogo."""
    # E dipende dai tre dati sul singolo lato. Tutte le operazioni
    # conservano la simmetria. Per la diagonale basta un punto, poi
    # servono la positività su ogni coppia e i tre versi della disuguaglianza
    # su ogni terna distinta. Si conserva un testimone per configurazione.
    @lru_cache(maxsize=None)
    def edge(a, b, c):
        return edge_value(t, a, b, c)

    direct, second, mapped = (uses(t, name) for name in ("d", "e", "phi"))
    for n in range(1, 5):
        ms = list(metrics(n)) if n < 4 else list(itertools.islice(metrics(n), 200))
        if n == 1:
            if not is_distance(t, ms[0], ms[0], (0,), n):
                return n
            continue
        maps = list(itertools.product(range(n), repeat=n)) if mapped else [tuple(range(n))]
        if hypothesis == "injective":
            maps = [phi for phi in maps if len(set(phi)) == n]
        faces = list(itertools.combinations(range(n), min(3, n)))
        edges = [list(itertools.combinations(face, 2)) for face in faces]
        joint = [{} for face in faces]
        # Le scelte di d e della mappa possono essere correlate. La seconda
        # metrica è libera e si combina solo con la stessa terna di indici,
        # anche nel catalogo troncato a quattro punti.
        for d in ms:
            for phi in maps:
                if hypothesis == "isometry" and any(d[phi[x]][phi[y]] != d[x][y] for x in range(n) for y in range(n)):
                    continue
                for pairs, seen in zip(edges, joint):
                    key = tuple((d[x][y] if direct else 0, d[phi[x]][phi[y]] if mapped else 0) for x, y in pairs)
                    seen.setdefault(key, (d, phi))
        for pairs, seen in zip(edges, joint):
            others = {tuple(e[x][y] for x, y in pairs): e for e in (ms if second else ms[:1])}
            for data, (d, phi) in seen.items():
                for sides, e in others.items():
                    v = [edge(a, b, c) for (a, c), b in zip(data, sides)]
                    if min(v) <= 0 or (len(v) == 3 and 2 * max(v) > sum(v)):
                        # Prima di riferire il difetto, controllo tutti gli
                        # assiomi sulle tabelle originali con i punti nominati.
                        if not is_distance(t, d, e, phi, n):
                            return n
                        raise AssertionError("projected violation missing on original tables")
    return None


def statement(t, hypothesis):
    """L'enunciato nella notazione della sezione 5.46, con l'ipotesi su
    \\varphi (iniettiva, isometria o nessuna)."""
    head = "\\forall (X, d) \\in \\mathbf{Met}\\ "
    if uses(t, "e"):
        head += "\\forall e \\in \\mathrm{Dist}(X)\\ "
    body = "((x, y) \\mapsto %s) \\in \\mathrm{Dist}(X)" % latex(t)
    if not uses(t, "phi"):
        return head + body
    head += "\\forall \\varphi \\colon X \\to X\\ "
    if hypothesis == "injective":
        return head + "(\\forall x, y \\in X\\ (\\varphi(x) = \\varphi(y) \\implies x = y) \\implies %s)" % body
    if hypothesis == "isometry":
        return head + "(\\forall x, y \\in X\\ (d(\\varphi(x), \\varphi(y)) = d(x, y)) \\implies %s)" % body
    return head + body


def main():
    """Genera, fa rispondere il programma, confronta con l'oracolo."""
    cases = []
    while len(cases) < COUNT:
        t = generate(2)
        hypothesis = rnd.choice(["injective", "isometry", None]) if uses(t, "phi") else None
        truth = True if kind(t, hypothesis is not None) == "metric" else None
        if truth is None:
            truth = False if counterexample(t, hypothesis) is not None else None
        cases.append((statement(t, hypothesis), truth))
    path = os.path.join(WORK, "fuzz_metric_spaces_%d.tex" % SEED)
    certificates = os.path.join(WORK, "fuzz_metric_spaces_%d.cert" % SEED)
    with open(path, "w", encoding="utf-8") as out:
        out.write("\\begin{enumerate}\n")
        for text, _ in cases:
            out.write("\\item $\\displaystyle %s$\n" % text)
        out.write("\\end{enumerate}\n")
    run = subprocess.run([MR, "--certificates", certificates, path], capture_output=True, text=True, timeout=36000, cwd=WORK)
    lines = [l for l in run.stdout.splitlines() if l.strip()[:1].isdigit() and ". " in l]
    if len(lines) != len(cases) or run.returncode not in (0, 1):
        print("BUG: the program answered %d of %d statements (exit %d)\n%s" % (len(lines), len(cases), run.returncode, run.stderr[-2000:]))
        return
    tally = {}
    for number, ((text, truth), line) in enumerate(zip(cases, lines), 1):
        answer = line.split(". ", 1)[1]
        verdict = "P" if answer.startswith("PROVED") else "R" if answer.startswith("FALSE") else "N" if answer.startswith("NOT PROVED") else "U"
        tally[(truth, verdict)] = tally.get((truth, verdict), 0) + 1
        if verdict in ("P", "R"):
            if truth is None:
                print("SUSPECT %d: the oracle does not know, and the verdict is %s\n      %s" % (number, answer[:80], text))
            elif (verdict == "P") != truth:
                print("BUG %d: the statement is %s but the verdict is %s\n      %s" % (number, truth, answer[:80], text))
            elif "certificate checked" not in answer:
                print("BUG %d: a verdict without a checked certificate: %s\n      %s" % (number, answer[:100], text))
        elif truth is False:
            print("NOTE %d: the oracle knows the statement is false, the program says %s\n      %s" % (number, answer[:100], text))
    print("seed %d: %d statements;" % (SEED, len(cases)),
          ", ".join("%s %s=%d" % ({True: "true", False: "false", None: "unknown"}[k[0]], k[1], v) for k, v in sorted(tally.items(), key=str)))


main()
