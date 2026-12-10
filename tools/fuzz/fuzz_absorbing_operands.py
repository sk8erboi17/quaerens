r"""Fuzzing delle operazioni che assorbono un operando forse non definito.

Uso: python3 -I fuzz_absorbing_operands.py <eseguibile> <seme> <quanti> <cartella di lavoro>

Il problema. Un'espressione come (\tan x)^{0}, 0 \cdot \ln(x - 2), B - B,
\frac{B}{B}, \min(-1, \sqrt{x}), \lfloor 0 \cdot B \rfloor, 0^{B^{2} + 1} o
1^{B} ha lo stesso valore in ogni punto in cui la base B ha un valore; dove B
non ne ha, non ne ha nemmeno lei (la convenzione del programma: ogni operando
si calcola prima di cancellarsi o di andare alla potenza zero). Un valutatore
che semplifica prima di calcolare la base le dà un valore anche lì: un punto
senza valore diventa un punto in cui l'uguaglianza vale.

Che cosa genera. Una base parziale B in una lettera reale x (un logaritmo,
una radice, l'inverso di uno o due fattori, un arcoseno, la tangente),
un'operazione che la assorbe con il valore v che darebbe dove B esiste, e
uno di questi enunciati:

    \forall x \in \mathbb{R}\ (E = v)                falso: in un punto B non esiste
    \forall x \in \mathbb{R}\ (D \implies E = v)     vero: D è il dominio di E
    \forall x \in \mathbb{R}\ (E = v \iff D)         vero
    \forall x \in \mathbb{R}\ (E = v \iff D')        falso: D' guasta D (un estremo
                                                     compreso, un punto tolto dimenticato)
    \exists x \in \mathbb{R}\ (\lnot D \land E = v)  falso: fuori dal dominio E non vale
    \exists x \in \mathbb{R}\ (E \neq v)             falso
    \{x \in \mathbb{R} \mid E = v\}                  richiesta: le soluzioni sono D

Una potenza con l'esponente variabile chiede una base positiva (la
convenzione di INSTRUCTION.md, "positive-base real-power definition"):
0^{B^{2} + 1} non ha un valore in nessun punto, e lì l'enunciato
corrispondente è falso anche dove B esiste.

L'oracolo è indipendente dal programma: conosce il dominio di E perché ha
scelto la base, e decide se E ha un valore in un razionale con le frazioni
esatte (la tangente ha un valore in ogni razionale, perché cos q = 0 solo
in pi/2 + k pi). Rilegge il controesempio scritto dal programma e controlla
che sia davvero un punto senza valore; rilegge le soluzioni di una richiesta
e le confronta con D in ogni punto critico e in un punto di ogni intervallo.

BUG: dimostrato un enunciato falso, dichiarato falso uno vero, un
controesempio che è un punto con valore, soluzioni diverse da D.
SUSPECT: un controesempio o delle soluzioni che l'oracolo non sa leggere.
Alla fine stampa i conti per tipo di enunciato e per esito.
"""
import os
import random
import re
import subprocess
import sys
from fractions import Fraction


# ---------------------------------------------------------------- le basi parziali
# Una base è un dizionario: il testo, il predicato "ha un valore in q", gli
# zeri razionali (per \frac{B}{B}), i punti critici del dominio, il dominio
# scritto come condizione, una versione guasta del dominio, i limiti di B
# (per \min e \max) e se la base è periodica (la tangente).
def frac_tex(q):
    if q.denominator == 1:
        return str(q.numerator)
    return "%s\\frac{%d}{%d}" % ("-" if q < 0 else "", abs(q.numerator), q.denominator)


def shift(c):
    """x - c scritto senza doppi segni."""
    return "x" if c == 0 else "x - %d" % c if c > 0 else "x + %d" % -c


def make_base(rnd):
    kind = rnd.choice(["ln", "ln", "sqrt", "sqrt", "inv", "inv2", "asin", "tan"])
    c = rnd.randint(-6, 6)
    if kind == "ln":
        up = rnd.random() < 0.6
        text = "\\ln(%s)" % shift(c) if up else "\\ln(%d - x)" % c
        return {"kind": kind, "text": text, "defined": (lambda q: q > c) if up else (lambda q: q < c),
                "zeros": [Fraction(c + 1)] if up else [Fraction(c - 1)], "points": [Fraction(c)],
                "domain": ("x > %d" if up else "x < %d") % c, "spoiled": ("x \\ge %d" if up else "x \\le %d") % c,
                "spoils": (lambda q: q >= c) if up else (lambda q: q <= c), "low": None, "high": None}
    if kind == "sqrt":
        up = rnd.random() < 0.6
        text = "\\sqrt{%s}" % shift(c) if up else "\\sqrt{%d - x}" % c
        return {"kind": kind, "text": text, "defined": (lambda q: q >= c) if up else (lambda q: q <= c),
                "zeros": [Fraction(c)], "points": [Fraction(c)],
                "domain": ("x \\ge %d" if up else "x \\le %d") % c, "spoiled": ("x > %d" if up else "x < %d") % c,
                "spoils": (lambda q: q > c) if up else (lambda q: q < c), "low": 0, "high": None}
    if kind == "inv":
        return {"kind": kind, "text": "\\frac{1}{%s}" % shift(c), "defined": lambda q: q != c, "zeros": [], "points": [Fraction(c)],
                "domain": "x \\neq %d" % c, "spoiled": "x \\neq %d" % (c + 1), "spoils": lambda q: q != c + 1, "low": None, "high": None}
    if kind == "inv2":
        d = c + rnd.randint(1, 5)
        return {"kind": kind, "text": "\\frac{1}{(%s)(%s)}" % (shift(c), shift(d)), "defined": lambda q: q != c and q != d, "zeros": [],
                "points": [Fraction(c), Fraction(d)], "domain": "x \\neq %d \\land x \\neq %d" % (c, d), "spoiled": "x \\neq %d" % c,
                "spoils": lambda q: q != c, "low": None, "high": None}
    if kind == "asin":
        return {"kind": kind, "text": "\\arcsin(%s)" % shift(c), "defined": lambda q: c - 1 <= q <= c + 1, "zeros": [Fraction(c)],
                "points": [Fraction(c - 1), Fraction(c + 1)], "domain": "x \\ge %d \\land x \\le %d" % (c - 1, c + 1),
                "spoiled": "x > %d \\land x \\le %d" % (c - 1, c + 1), "spoils": lambda q: c - 1 < q <= c + 1, "low": -2, "high": 2}
    return {"kind": kind, "text": "\\tan x", "defined": lambda q: True, "zeros": [Fraction(0)], "points": [],
            "domain": "\\cos x \\neq 0", "spoiled": "\\sin x \\neq 1", "spoils": None, "low": None, "high": None}


# ---------------------------------------------------------------- le operazioni che assorbono
def make_operation(rnd, base):
    """Ritorna (testo di E, valore v, 1 se gli zeri di B sono fuori dal dominio di E, 2 se E non ha valore in
    nessun punto)."""
    b = base["text"]
    choices = ["pow0", "pow0", "zero_mul", "self_sub", "self_div", "floor", "zero_pow", "one_pow"]
    if base["low"] is not None:
        choices.append("min")
    if base["high"] is not None:
        choices.append("max")
    op = rnd.choice(choices)
    if op == "pow0":
        return "\\left(%s\\right)^{0}" % b, 1, 0
    if op == "zero_mul":
        return ("0 \\cdot %s" % b if rnd.random() < 0.5 else "%s \\cdot 0" % b), 0, 0
    if op == "self_sub":
        return "%s - %s" % (b, b), 0, 0
    if op == "self_div":
        return "\\frac{%s}{%s}" % (b, b), 1, 1
    if op == "floor":
        return ("\\lfloor 0 \\cdot %s \\rfloor" % b if rnd.random() < 0.5 else "\\lfloor %s - %s \\rfloor" % (b, b)), 0, 0
    if op == "zero_pow":
        return "0^{\\left(%s\\right)^{2} + 1}" % b, 0, 2
    if op == "one_pow":
        return "1^{%s}" % b, 1, 0
    if op == "min":
        m = base["low"] - rnd.randint(1, 3)
        return "\\min(%d, %s)" % (m, b), m, 0
    m = base["high"] + rnd.randint(0, 3)
    return "\\max(%d, %s)" % (m, b), m, 0


def defined(base, excludes_zeros, q):
    """L'oracolo: 1 se E ha un valore nel razionale q."""
    if excludes_zeros == 2 or not base["defined"](q):
        return False
    return not (excludes_zeros and q in base["zeros"])


def domain_text(base, excludes_zeros):
    zeros = [z for z in base["zeros"] if base["defined"](z)] if excludes_zeros == 1 else []
    if base["kind"] == "tan":
        return base["domain"] + (" \\land \\sin x \\neq 0" if excludes_zeros == 1 else "")
    return base["domain"] + "".join(" \\land x \\neq %s" % frac_tex(z) for z in zeros)


def make_case(rnd):
    base = make_base(rnd)
    e, v, excludes = make_operation(rnd, base)
    d = domain_text(base, excludes)
    shape = rnd.choice(["forall", "guarded", "iff", "iff_wrong", "exists_out", "exists_ne", "request", "request"])
    if shape == "forall":
        text, truth = "\\forall x \\in \\mathbb{R}\\ \\left(%s = %d\\right)" % (e, v), False
    elif shape == "guarded":
        text, truth = "\\forall x \\in \\mathbb{R}\\ \\left(%s \\implies %s = %d\\right)" % (d, e, v), excludes != 2
    elif shape == "iff":
        text, truth = "\\forall x \\in \\mathbb{R}\\ \\left(%s = %d \\iff %s\\right)" % (e, v, d), excludes != 2
    elif shape == "iff_wrong":
        # Il dominio guasto è falso, tranne quando il guasto cade su un punto già tolto: lo
        # decide l'oracolo, nei punti critici e tra l'uno e l'altro.
        spoils = base["spoils"]
        truth = spoils is not None and excludes != 2 and all(defined(base, excludes, q) == spoils(q)
                                           for q in samples(base["points"] + base["zeros"] + [p + 1 for p in base["points"]]))
        text = "\\forall x \\in \\mathbb{R}\\ \\left(%s = %d \\iff %s\\right)" % (e, v, base["spoiled"])
    elif shape == "exists_out":
        text, truth = "\\exists x \\in \\mathbb{R}\\ \\left(\\lnot \\left(%s\\right) \\land %s = %d\\right)" % (d, e, v), False
    elif shape == "exists_ne":
        text, truth = "\\exists x \\in \\mathbb{R}\\ \\left(%s \\neq %d\\right)" % (e, v), False
    else:
        text, truth = "\\{x \\in \\mathbb{R} \\mid %s = %d\\}" % (e, v), None
    return {"text": text, "truth": truth, "shape": shape, "base": base, "excludes": excludes}


# ---------------------------------------------------------------- lettura delle risposte
def read_number(text):
    text = text.strip()
    m = re.fullmatch(r"(-?)\\frac\{(\d+)\}\{(\d+)\}", text)
    if m:
        return Fraction(int(m.group(2)), int(m.group(3))) * (-1 if m.group(1) else 1)
    m = re.fullmatch(r"-?\d+(?:/\d+)?", text)
    return Fraction(text) if m else None


def read_solution(text):
    """Le soluzioni scritte dal programma come pezzi (basso, compreso, alto, compreso); None se illeggibili."""
    if text == "\\nexists x \\in \\mathbb{R}":
        return []
    pieces = []
    for part in text.split(" \\lor "):
        if part == "\\forall x \\in \\mathbb{R}":
            pieces.append((None, False, None, False))
            continue
        m = re.fullmatch(r"(?:(.+?) (<|\\le) )?x (<|\\le|>|\\ge|=) (.+)", part)
        if not m:
            return None
        right = read_number(m.group(4))
        left = read_number(m.group(1)) if m.group(1) else None
        if right is None or (m.group(1) and (left is None or m.group(3) not in ("<", "\\le"))):
            return None
        if m.group(1):
            pieces.append((left, m.group(2) == "\\le", right, m.group(3) == "\\le"))
        elif m.group(3) == "=":
            pieces.append((right, True, right, True))
        elif m.group(3) in ("<", "\\le"):
            pieces.append((None, False, right, m.group(3) == "\\le"))
        else:
            pieces.append((right, m.group(3) == "\\ge", None, False))
    return pieces


def in_pieces(pieces, q):
    for low, low_closed, high, high_closed in pieces:
        if (low is None or q > low or (low_closed and q == low)) and (high is None or q < high or (high_closed and q == high)):
            return True
    return False


def samples(points):
    """Ogni punto e un razionale in ogni intervallo tra due punti consecutivi."""
    points = sorted(set(points))
    if not points:
        return [Fraction(0)]
    out = [points[0] - 2]
    for i, p in enumerate(points):
        out.append(p)
        out.append(p + Fraction(1, 3) if i + 1 == len(points) else (p + points[i + 1]) / 2)
    out.append(points[-1] + 2)
    return out


def check_request(case, answer):
    base = case["base"]
    if base["kind"] == "tan" and case["excludes"] != 2:
        # Le soluzioni periodiche si confrontano con la scrittura attesa: \cos x \neq 0, e anche
        # \sin x \neq 0 se gli zeri di B sono tolti.
        wanted = (("k\\pi < x < \\frac{\\pi}{2} + k\\pi \\lor \\frac{\\pi}{2} + k\\pi < x < \\pi + k\\pi",
                   "\\frac{k\\pi}{2} < x < \\frac{\\pi}{2} + \\frac{k\\pi}{2}") if case["excludes"]
                  else ("-\\frac{\\pi}{2} + k\\pi < x < \\frac{\\pi}{2} + k\\pi",))
        written = answer.split(": ", 1)[1]
        return "ok" if written.startswith(wanted) else "suspect"
    pieces = read_solution(re.sub(r" \([^()]*\)$", "", answer.split(": ", 1)[1]))
    if pieces is None:
        return "suspect"
    ends = [e for low, _, high, _ in pieces for e in (low, high) if e is not None]
    for q in samples(base["points"] + base["zeros"] + ends):
        if in_pieces(pieces, q) != defined(base, case["excludes"], q):
            return "bug"
    return "ok"


def check_counterexample(case, answer):
    """Il controesempio di un \\forall x (E = v): deve essere un punto in cui E non ha un valore."""
    base = case["base"]
    m = re.search(r"counterexample (.+?)(;|$| \()", answer)
    if not m:
        return "suspect"
    point = m.group(1)
    if case["excludes"] == 2:
        return "ok"   # E non ha valore in nessun punto: ogni punto smentisce
    if base["kind"] == "tan":
        if re.fullmatch(r"\\sin x = -?1, \\cos x = 0", point):
            return "ok"
        # Un multiplo dispari di pi/2, scritto x = -\frac{\pi}{2} o x = -\frac{5}{2}\pi: lì il coseno si annulla.
        m = re.fullmatch(r"x = -?(?:\\frac\{(\d*)\\pi\}\{2\}|\\frac\{(\d+)\}\{2\}\\pi)", point)
        if m and int(m.group(1) or m.group(2) or 1) % 2 == 1:
            return "ok"
        if case["excludes"] and re.fullmatch(r"\\sin x = 0, \\cos x = -?1|x = 0", point):
            return "ok"
        return "suspect"
    m = re.fullmatch(r"x = (-?\d+(?:/\d+)?)", point)
    if not m:
        return "suspect"
    return "ok" if not defined(base, case["excludes"], Fraction(m.group(1))) else "bug"


def main():
    if len(sys.argv) != 5:
        print(__doc__)
        return 2
    program, seed, count, work = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
    rnd = random.Random(seed)
    os.makedirs(work, exist_ok=True)
    cases = [make_case(rnd) for _ in range(count)]
    path = os.path.join(work, "absorbing_%d.tex" % seed)
    with open(path, "w", encoding="utf-8") as out:
        out.write("\\begin{enumerate}\n")
        for case in cases:
            out.write("\\item $\\displaystyle %s$\n" % case["text"])
        out.write("\\end{enumerate}\n")
    run = subprocess.run([program, path], capture_output=True, text=True, errors="replace", timeout=3600)
    with open(os.path.join(work, "absorbing_%d.log" % seed), "w", encoding="utf-8") as out:
        out.write(run.stdout + run.stderr)
    lines = [line for line in run.stdout.splitlines() if re.match(r"\s*\d+\. ", line)]
    if len(lines) != len(cases) or run.returncode not in (0, 1):
        print("BUG: the program answered %d of %d statements (exit %d)" % (len(lines), len(cases), run.returncode))
        return 1
    tally, bugs = {}, 0
    for number, (case, line) in enumerate(zip(cases, lines), 1):
        answer = line.split(". ", 1)[1]
        verdict = ("P" if answer.startswith("PROVED") else "F" if answer.startswith("FALSE") else "S" if answer.startswith("SOLVED")
                   else "N" if answer.startswith("NOT PROVED") else "U")
        key = (case["shape"], verdict)
        tally[key] = tally.get(key, 0) + 1
        problem = None
        if case["truth"] is None:
            if verdict in ("P", "F"):
                problem = "bug"
            elif verdict == "S":
                problem = check_request(case, answer)
        elif verdict == "P" and not case["truth"]:
            problem = "bug"
        elif verdict == "F" and case["truth"]:
            problem = "bug"
        elif verdict == "F" and case["shape"] == "forall":
            problem = check_counterexample(case, answer)
        if problem == "bug":
            bugs += 1
            print("BUG: statement %d: %s\n   %s" % (number, answer[:200], case["text"]))
        elif problem == "suspect":
            print("SUSPECT: statement %d: %s\n   %s" % (number, answer[:200], case["text"]))
        elif verdict in ("N", "U"):
            print("NOTE: statement %d not decided: %s\n   %s" % (number, answer[:160], case["text"]))
    if "WARNING" in run.stdout:
        print("NOTE: the program discarded steps of its own proofs: %s" % [l for l in run.stdout.splitlines() if "WARNING" in l])
    print("seed %d: %d statements, %d BUG;" % (seed, len(cases), bugs),
          ", ".join("%s/%s=%d" % (k[0], k[1], v) for k, v in sorted(tally.items())))
    return 1 if bugs else 0


if __name__ == "__main__":
    sys.exit(main())
