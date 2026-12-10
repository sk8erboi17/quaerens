"""Ricontrolla gli enunciati su eventi e variabili a valori finiti (126 di main.c).

Uso: python3 -I fuzz_probability_regions.py <eseguibile> <seme> <quanti> <cartella>

Genera enunciati "per ogni spazio di probabilita'" (\\forall) su uno, due o
tre eventi e al piu' una variabile aleatoria con pochi valori: ipotesi e tesi
sono confronti tra combinazioni di \\Pr, \\mathbb{E}, prodotti di
probabilita', probabilita' condizionate e indipendenze. Ogni enunciato e'
tenuto anche come struttura Python, e l'oracolo lo valuta da se' sulle
masse delle celle, senza leggere la traduzione del programma:

  - per gli enunciati lineari (senza prodotti, quozienti e indipendenze)
    decide la verita' con un'eliminazione di Fourier e Motzkin esatta, con
    le frazioni, sulle masse: l'enunciato e' vero se e solo se ipotesi,
    vincoli del simplesso e negazione della tesi non hanno soluzioni;
  - per gli altri prova la tesi in molti punti razionali del simplesso (una
    griglia e punti a caso): non decide, controlla.

BUG: il programma dimostra un enunciato che l'oracolo smentisce (o in cui
trova un punto che lo viola), oppure dice falso un enunciato che l'oracolo
dimostra, oppure il suo controesempio non viola l'enunciato. SUSPECT: un
enunciato lineare che il programma non decide, o un controesempio che
l'oracolo non sa leggere. I file prodotti vanno nella cartella data.
"""
from fractions import Fraction
from pathlib import Path
import itertools
import random
import re
import subprocess
import sys

LETTERS = "ABC"
MASS = "abcdfghjklmopqrstuvwxyz"


class Model:
    """Le lettere dell'enunciato: eventi e al piu' una variabile X con i suoi
    valori; le celle nell'ordine del programma (la prima lettera piu' lenta,
    per un evento prima dentro, i valori nell'ordine scritto)."""

    def __init__(self, events, values):
        self.events = events
        self.values = values
        sizes = [2] * len(events) + ([len(values)] if values else [])
        self.cells = list(itertools.product(*[range(n) for n in sizes]))

    def inside(self, event, cell):
        """1 se la cella sta nell'evento, scritto come albero di tuple."""
        kind = event[0]
        if kind == "letter":
            return cell[self.events.index(event[1])] == 0
        if kind == "omega":
            return True
        if kind == "empty":
            return False
        if kind == "comp":
            return not self.inside(event[1], cell)
        if kind == "cap":
            return self.inside(event[1], cell) and self.inside(event[2], cell)
        if kind == "cup":
            return self.inside(event[1], cell) or self.inside(event[2], cell)
        if kind == "minus":
            return self.inside(event[1], cell) and not self.inside(event[2], cell)
        if kind == "x":
            value = self.values[cell[-1]]
            return {"=": value == event[2], "<=": value <= event[2]}[event[1]]
        raise ValueError(kind)

    def x_value(self, cell):
        return self.values[cell[-1]]


def event_latex(event):
    kind = event[0]
    if kind == "letter":
        return event[1]
    if kind == "omega":
        return "\\Omega"
    if kind == "empty":
        return "\\emptyset"
    if kind == "comp":
        inner = event_latex(event[1])
        return f"{inner}^{{c}}" if event[1][0] == "letter" else f"({inner})^{{c}}"
    if kind == "x":
        relation = "=" if event[1] == "=" else "\\le "
        return f"\\{{X{relation}{latex_number(event[2])}\\}}"
    symbol = {"cap": "\\cap ", "cup": "\\cup ", "minus": "\\setminus "}[kind]
    return f"({event_latex(event[1])}{symbol}{event_latex(event[2])})"


def latex_number(v):
    v = Fraction(v)
    if v.denominator == 1:
        return str(v.numerator)
    sign = "-" if v < 0 else ""
    return f"{sign}\\frac{{{abs(v.numerator)}}}{{{v.denominator}}}"


def random_event(rng, model, depth):
    """Un evento a caso: lettere, complementari, unioni, intersezioni,
    differenze, e condizioni su X."""
    atoms = [("letter", e) for e in model.events]
    if model.values:
        atoms.append(("x", "=", rng.choice(model.values)))
        atoms.append(("x", "<=", rng.choice(model.values)))
    if depth == 0 or rng.random() < 0.4:
        atom = rng.choice(atoms)
        return ("comp", atom) if rng.random() < 0.25 else atom
    kind = rng.choice(["cap", "cup", "minus"])
    return (kind, random_event(rng, model, depth - 1), random_event(rng, model, depth - 1))


# Un termine e' ("pr", E), ("prc", E, F), ("mean",), ("meanx", E) cioe'
# E[X 1_E], ("prod", t, u), oppure ("num", v); una combinazione e' un elenco di
# coppie (coefficiente, termine).
def term_latex(term):
    kind = term[0]
    if kind == "pr":
        return f"\\Pr({event_latex(term[1])})"
    if kind == "prc":
        return f"\\Pr({event_latex(term[1])}\\mid {event_latex(term[2])})"
    if kind == "mean":
        return "\\mathbb{E}[X]"
    if kind == "meanx":
        return f"\\mathbb{{E}}[X\\mathbf{{1}}_{{{event_latex(term[1])}}}]"
    if kind == "prod":
        return f"{term_latex(term[1])}{term_latex(term[2])}"
    raise ValueError(kind)


def combination_latex(combination):
    pieces = []
    for coefficient, term in combination:
        if term == ("num",):
            text = latex_number(abs(coefficient))
        else:
            text = term_latex(term) if abs(coefficient) == 1 else f"{latex_number(abs(coefficient))}{term_latex(term)}"
        sign = "-" if coefficient < 0 else "+"
        pieces.append((sign, text))
    if not pieces:
        return "0"
    out = ("-" if pieces[0][0] == "-" else "") + pieces[0][1]
    for sign, text in pieces[1:]:
        out += sign + text
    return out


def term_value(model, term, masses):
    """Il valore del termine nelle masse, o None se un divisore e' zero."""
    kind = term[0]
    cells = model.cells
    if kind == "num":
        return Fraction(1)
    if kind == "pr":
        return sum(m for c, m in zip(cells, masses) if model.inside(term[1], c))
    if kind == "prc":
        given = sum(m for c, m in zip(cells, masses) if model.inside(term[2], c))
        if given == 0:
            return None
        both = sum(m for c, m in zip(cells, masses) if model.inside(term[1], c) and model.inside(term[2], c))
        return both / given
    if kind == "mean":
        return sum(model.x_value(c) * m for c, m in zip(cells, masses))
    if kind == "meanx":
        return sum(model.x_value(c) * m for c, m in zip(cells, masses) if model.inside(term[1], c))
    if kind == "prod":
        a, b = term_value(model, term[1], masses), term_value(model, term[2], masses)
        return None if a is None or b is None else a * b
    raise ValueError(kind)


def combination_value(model, combination, masses):
    total = Fraction(0)
    for coefficient, term in combination:
        v = term_value(model, term, masses)
        if v is None:
            return None
        total += coefficient * v
    return total


def holds(model, statement, masses):
    """La verita' dell'enunciato nelle masse: None se un divisore e' zero."""
    hypotheses, conclusion = statement
    for h in hypotheses + [conclusion]:
        if h[0] == "indep":
            pass
        elif combination_value(model, h[1], masses) is None or combination_value(model, h[2], masses) is None:
            return None
    def atom(h):
        if h[0] == "indep":
            pe = term_value(model, ("pr", h[1]), masses)
            pf = term_value(model, ("pr", h[2]), masses)
            both = term_value(model, ("pr", ("cap", h[1], h[2])), masses)
            return both == pe * pf
        a, b = combination_value(model, h[1], masses), combination_value(model, h[2], masses)
        return {"=": a == b, "<=": a <= b, "<": a < b, "!=": a != b}[h[0]]
    return (not all(atom(h) for h in hypotheses)) or atom(conclusion)


def statement_latex(model, statement):
    hypotheses, conclusion = statement
    def atom(h):
        if h[0] == "indep":
            return f"{event_latex(h[1])}\\perp {event_latex(h[2])}"
        relation = {"=": "=", "<=": "\\le ", "<": "<", "!=": "\\ne "}[h[0]]
        return f"{combination_latex(h[1])}{relation}{combination_latex(h[2])}"
    prefix = "\\forall " + ",".join(model.events) + "\\in\\mathcal{F}" if model.events else ""
    if model.values:
        values = ",".join(latex_number(v) for v in model.values)
        prefix += ("\\ " if prefix else "") + f"\\forall X\\colon\\Omega\\to\\{{{values}\\}}"
    body = atom(conclusion)
    if hypotheses:
        body = "(" + "\\land ".join(atom(h) for h in hypotheses) + ")\\implies " + body
    return f"{prefix}\\ ({body})"


def linear(statement):
    hypotheses, conclusion = statement
    for h in hypotheses + [conclusion]:
        if h[0] == "indep":
            return False
        for side in (h[1], h[2]):
            if any(t[0] in ("prc", "prod") for _, t in side):
                return False
    return True


def linear_form(model, combination):
    """La combinazione lineare come vettore di coefficienti sulle masse e
    costante."""
    vector = [Fraction(0)] * len(model.cells)
    constant = Fraction(0)
    for coefficient, term in combination:
        if term == ("num",):
            constant += coefficient
            continue
        for i, cell in enumerate(model.cells):
            unit = [Fraction(0)] * len(model.cells)
            unit[i] = Fraction(1)
            vector[i] += coefficient * term_value(model, term, unit)
    return vector, constant


def fourier_motzkin(rows, variables):
    """Decide se il sistema di righe (a, b, kind), che dice a.x + b kind 0
    con kind in "<=", "<", ha una soluzione reale. Ritorna True, False o
    None se cresce troppo."""
    for v in range(variables):
        upper, lower, rest = [], [], []
        for a, b, kind in rows:
            (upper if a[v] > 0 else lower if a[v] < 0 else rest).append((a, b, kind))
        new = list(rest)
        for a1, b1, k1 in upper:
            for a2, b2, k2 in lower:
                p, q = -a2[v], a1[v]
                a = [p * x + q * y for x, y in zip(a1, a2)]
                b = p * b1 + q * b2
                new.append((a, b, "<" if "<" in (k1, k2) else "<="))
        if len(new) > 4000:
            return None
        rows = new
    for a, b, kind in rows:
        if (kind == "<=" and b > 0) or (kind == "<" and b >= 0):
            return False
    return True


def decide_linear(model, statement):
    """True se l'enunciato lineare vale per ogni legge, False se no, None se
    il conto cresce troppo."""
    hypotheses, conclusion = statement
    n = len(model.cells)
    base = []
    for i in range(n):
        a = [Fraction(0)] * n
        a[i] = Fraction(-1)
        base.append((a, Fraction(0), "<="))
    ones = [Fraction(1)] * n
    base.append((ones, Fraction(-1), "<="))
    base.append(([-x for x in ones], Fraction(1), "<="))

    def rows_of(h, negate):
        """Le alternative di righe del confronto h (negato se negate)."""
        left, cl = linear_form(model, h[1])
        right, cr = linear_form(model, h[2])
        d = [x - y for x, y in zip(left, right)]
        c = cl - cr
        neg = [-x for x in d]
        relation = h[0]
        if negate:
            relation = {"=": "!=", "!=": "=", "<=": ">", "<": ">="}[relation]
        if relation == "=":
            return [[(d, c, "<="), (neg, -c, "<=")]]
        if relation == "!=":
            return [[(d, c, "<")], [(neg, -c, "<")]]
        if relation == "<=":
            return [[(d, c, "<=")]]
        if relation == "<":
            return [[(d, c, "<")]]
        if relation == ">":
            return [[(neg, -c, "<")]]
        return [[(neg, -c, "<=")]]

    alternatives = [base]
    for h in hypotheses:
        alternatives = [a + extra for a in alternatives for extra in rows_of(h, False)]
    alternatives = [a + extra for a in alternatives for extra in rows_of(conclusion, True)]
    for rows in alternatives:
        feasible = fourier_motzkin(rows, n)
        if feasible is None:
            return None
        if feasible:
            return False
    return True


def random_statement(rng, model):
    def term():
        roll = rng.random()
        if model.values and roll < 0.15:
            return ("mean",)
        if model.values and roll < 0.25:
            return ("meanx", random_event(rng, model, 1))
        if roll < 0.35:
            return ("prod", ("pr", random_event(rng, model, 1)), ("pr", random_event(rng, model, 1)))
        if roll < 0.45:
            return ("prc", random_event(rng, model, 1), random_event(rng, model, 1))
        return ("pr", random_event(rng, model, 2))

    def combination(size):
        out = []
        for _ in range(size):
            out.append((Fraction(rng.choice([1, 1, 1, -1, 2, -2, 3])), term()))
        if rng.random() < 0.5:
            out.append((Fraction(rng.randint(-2, 3), rng.choice([1, 2, 3, 4])), ("num",)))
        return out

    def comparison():
        if rng.random() < 0.1:
            return ("indep", random_event(rng, model, 1), random_event(rng, model, 1))
        relation = rng.choice(["=", "<=", "<", "!=", "<="])
        return (relation, combination(rng.randint(1, 2)), combination(rng.randint(0, 2)))

    hypotheses = [comparison() for _ in range(rng.randint(0, 2))]
    # Ogni condizionata delle ipotesi o della tesi vuole il suo divisore
    # positivo, come ipotesi esplicita.
    statement = (hypotheses, comparison())
    divisors = []
    for h in statement[0] + [statement[1]]:
        if h[0] == "indep":
            continue
        for side in (h[1], h[2]):
            for _, t in side:
                if t[0] == "prc":
                    divisors.append(t[2])
    for d in divisors:
        hypotheses.insert(0, ("<", [(Fraction(0), ("num",))], [(Fraction(1), ("pr", d))]))
    return statement


def points(rng, n, count):
    """Punti del simplesso: una griglia di passo 1/N, poi punti a caso."""
    for N in range(1, 7):
        for k in itertools.combinations_with_replacement(range(n), N):
            yield [Fraction(k.count(i), N) for i in range(n)]
    for _ in range(count):
        raw = [rng.randint(0, 9) for _ in range(n)]
        total = sum(raw) or 1
        yield [Fraction(r, total) for r in raw] if sum(raw) else [Fraction(1)] + [Fraction(0)] * (n - 1)


def parse_masses(detail, n):
    """Le masse del controesempio scritto dal programma: i valori dopo
    l'ultimo = di ogni $...$, nell'ordine delle celle."""
    values = []
    for item in re.findall(r"\$([^$]*)\$", detail):
        value = item.rsplit("=", 1)[-1]
        match = re.fullmatch(r"(-?)\\frac\{(\d+)\}\{(\d+)\}", value)
        if match:
            values.append(Fraction(int(match.group(2)), int(match.group(3))) * (-1 if match.group(1) else 1))
        elif re.fullmatch(r"-?\d+", value):
            values.append(Fraction(int(value)))
        else:
            return None
    return values if len(values) == n else None


def main():
    """Genera gli enunciati, li fa decidere e ricontrolla i verdetti."""
    engine, seed, count, folder = sys.argv[1:]
    work = Path(folder)
    work.mkdir(parents=True, exist_ok=True)
    rng = random.Random(int(seed))
    records = []
    for _ in range(int(count)):
        events = list(LETTERS[: rng.randint(1, 3)])
        values = None
        if rng.random() < 0.3:
            values = [Fraction(v) for v in rng.choice([[0, 1], [-1, 1], [0, 1, 2], [-1, 0, 2]])]
            if len(events) == 3:
                events = events[:2]
        model = Model(events, values)
        records.append((model, random_statement(rng, model)))
    items = [f"\\item $\\displaystyle {statement_latex(m, s)}$" for m, s in records]
    path = work / "probability_regions.tex"
    path.write_text("\\begin{enumerate}\n" + "\n".join(items) + "\n\\end{enumerate}\n")
    proc = subprocess.run([engine, str(path)], capture_output=True, text=True)
    (work / "results.log").write_text(proc.stdout + proc.stderr)
    lines = re.findall(r"^\s*(\d+)\. (SOLVED|UNSUPPORTED|NOT PROVED|PROVED|FALSE)(.*)$", proc.stdout, re.M)
    if len(lines) != len(records):
        raise SystemExit(f"BUG: {len(records)} statements, {len(lines)} verdicts")
    counts = {"proved": 0, "false": 0, "open": 0, "linear decided by the oracle": 0, "SUSPECT": 0}
    for (number, outcome, rest), (model, statement) in zip(lines, records):
        n = len(model.cells)
        truth = decide_linear(model, statement) if linear(statement) else None
        if truth is not None:
            counts["linear decided by the oracle"] += 1
        if outcome == "PROVED":
            counts["proved"] += 1
            if truth is False:
                print(f"BUG item {number}: proved, but the exact elimination refutes it")
                continue
            for masses in points(rng, n, 300):
                if holds(model, statement, masses) is False:
                    print(f"BUG item {number}: proved, but it fails at masses {[str(m) for m in masses]}")
                    break
        elif outcome == "FALSE":
            counts["false"] += 1
            if truth is True:
                print(f"BUG item {number}: refuted, but the exact elimination proves it")
                continue
            masses = parse_masses(rest, n)
            if masses is None:
                print(f"SUSPECT item {number}: the counterexample cannot be read: {rest[:120]}")
                counts["SUSPECT"] += 1
            elif min(masses) < 0 or sum(masses) != 1 or holds(model, statement, masses) is not False:
                print(f"BUG item {number}: the counterexample {[str(m) for m in masses]} does not refute it")
        else:
            counts["open"] += 1
            if truth is not None:
                print(f"SUSPECT item {number}: a linear statement left {outcome}: {rest[:160]}")
                counts["SUSPECT"] += 1
    print(", ".join(f"{v} {k}" for k, v in counts.items()) + f". Seed {seed}")


if __name__ == "__main__":
    main()
