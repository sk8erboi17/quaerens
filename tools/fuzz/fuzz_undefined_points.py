r"""Fuzzing dei controesempi nei punti in cui un membro non ha valore.

Uso: python3 -I fuzz_undefined_points.py <eseguibile> <seme> <quanti> <cartella di lavoro>

Il problema. \forall x, y \in \mathbb{R}\ (\frac{1}{x - y - 83} =
\frac{1}{x - y - 83}) è falso: dove il divisore si annulla i due membri non
hanno valore, e un confronto con un membro senza valore è falso (la
convenzione del programma, INSTRUCTION.md 4.5). Il controesempio è un punto
in cui una funzione parziale (1/g, \ln g, \sqrt{g}, \tan g) non è definita;
il verificatore lo ricalcola, e il verdetto FALSO deve portare il suo
certificato ogni volta che la notazione dei certificati sa scrivere
l'enunciato.

Che cosa genera. Una forma di primo grado g nelle lettere (una, due o tre,
con coefficienti interi non nulli e una costante), una funzione parziale
P(g) e un confronto vero in ogni punto in cui P(g) esiste: P = P, P - P = 0,
P + 1 > P, \frac{g}{g} = 1, \frac{1}{g} \cdot g = 1, (\sqrt{g})^{2} = g,
\ln g < \ln g + 1. L'enunciato è \forall sulle lettere: falso, perché g,
di primo grado, prende ogni valore reale.

L'oracolo è indipendente dal programma: rilegge il controesempio scritto
("x = 0, y = -83"), calcola g in quel punto con le frazioni esatte e
controlla che lì P(g) non abbia valore (g = 0 per 1/g e g/g, g <= 0 per
\ln g, g < 0 per \sqrt{g}); per la tangente in una lettera accetta \sin x =
\pm 1, \cos x = 0.

BUG: dimostrato l'enunciato, o un controesempio in un punto in cui P(g) ha
un valore. SUSPECT: un controesempio che l'oracolo non sa leggere.
Alla fine stampa, per funzione e numero di lettere, quanti FALSO hanno il
certificato, quanti no (con il motivo), e quanti non sono decisi.
"""
import os
import random
import re
import subprocess
import sys
from fractions import Fraction

LETTERS = "xyz"


def linear(rnd, count):
    """Una forma di primo grado: coefficienti interi non nulli e una costante."""
    coef = [rnd.choice([-3, -2, -1, 1, 1, 2, 3]) for _ in range(count)]
    constant = rnd.randint(-90, 90)
    terms = []
    for k, a in enumerate(coef):
        term = ("" if abs(a) == 1 else str(abs(a))) + LETTERS[k]
        terms.append(("-" if a < 0 else "") + term if not terms else ("- " if a < 0 else "+ ") + term)
    text = " ".join(terms)
    if constant:
        text += " %s %d" % ("-" if constant < 0 else "+", abs(constant))
    return coef, constant, text


def make_case(rnd):
    count = rnd.choice([1, 2, 2, 3])
    kind = rnd.choice(["inv", "inv", "quot", "ln", "sqrt"] + (["tan"] if count == 1 else []))
    coef, constant, g = linear(rnd, count)
    p = {"inv": "\\frac{1}{%s}" % g, "quot": "\\frac{%s}{%s}" % (g, g), "ln": "\\ln(%s)" % g, "sqrt": "\\sqrt{%s}" % g,
         "tan": "\\tan(%s)" % g}[kind]
    shapes = ["%s = %s" % (p, p), "%s - %s = 0" % (p, p), "%s + 1 > %s" % (p, p)]
    if kind in ("inv", "quot"):
        shapes += ["\\frac{%s}{%s} = 1" % (g, g), "\\frac{1}{%s} \\cdot \\left(%s\\right) = 1" % (g, g)]
    if kind == "sqrt":
        shapes.append("\\left(\\sqrt{%s}\\right)^{2} = %s" % (g, g))
    if kind == "ln":
        shapes.append("\\ln(%s) < \\ln(%s) + 1" % (g, g))
    body = rnd.choice(shapes)
    letters = ", ".join(LETTERS[:count])
    text = "\\forall %s \\in \\mathbb{R}\\ \\left(%s\\right)" % (letters, body)
    return {"text": text, "kind": "inv" if kind == "quot" else kind, "count": count, "coef": coef, "constant": constant}


def undefined_at(case, values):
    """L'oracolo: 1 se nel punto values la funzione parziale non ha valore."""
    g = sum(Fraction(a) * v for a, v in zip(case["coef"], values)) + case["constant"]
    kind = case["kind"]
    return g == 0 if kind == "inv" else g <= 0 if kind == "ln" else g < 0 if kind == "sqrt" else False


def check_counterexample(case, answer):
    m = re.search(r"counterexample (.+?)(;|$| \()", answer)
    if not m:
        return "suspect"
    point = m.group(1)
    if case["kind"] == "tan":
        return "ok" if re.fullmatch(r"\\sin [a-z] = -?1, \\cos [a-z] = 0", point) else "suspect"
    values = {}
    for part in point.split(", "):
        mm = re.fullmatch(r"([a-z]) = (-?\d+(?:/\d+)?)", part)
        if not mm:
            return "suspect"
        values[mm.group(1)] = Fraction(mm.group(2))
    if sorted(values) != sorted(LETTERS[:case["count"]]):
        return "suspect"
    return "ok" if undefined_at(case, [values[c] for c in LETTERS[:case["count"]]]) else "bug"


def main():
    if len(sys.argv) != 5:
        print(__doc__)
        return 2
    program, seed, count, work = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
    rnd = random.Random(seed)
    os.makedirs(work, exist_ok=True)
    cases = [make_case(rnd) for _ in range(count)]
    path = os.path.join(work, "undefined_points_%d.tex" % seed)
    with open(path, "w", encoding="utf-8") as out:
        out.write("\\begin{enumerate}\n")
        for case in cases:
            out.write("\\item $\\displaystyle %s$\n" % case["text"])
        out.write("\\end{enumerate}\n")
    certificates = os.path.join(work, "undefined_points_%d.cert" % seed)
    run = subprocess.run([program, "--certificates", certificates, path], capture_output=True, text=True, errors="replace", timeout=3600)
    with open(os.path.join(work, "undefined_points_%d.log" % seed), "w", encoding="utf-8") as out:
        out.write(run.stdout + run.stderr)
    lines = [line for line in run.stdout.splitlines() if re.match(r"\s*\d+\. ", line)]
    if len(lines) != len(cases) or run.returncode not in (0, 1):
        print("BUG: the program answered %d of %d statements (exit %d)" % (len(lines), len(cases), run.returncode))
        return 1
    tally, reasons, bugs = {}, {}, 0
    for number, (case, line) in enumerate(zip(cases, lines), 1):
        answer = line.split(". ", 1)[1]
        key = "%s/%d" % (case["kind"], case["count"])
        if answer.startswith("PROVED"):
            bugs += 1
            print("BUG: statement %d is false but was proved: %s\n   %s" % (number, answer[:160], case["text"]))
            continue
        if not answer.startswith("FALSE"):
            outcome = "open"
            print("NOTE: statement %d not decided: %s\n   %s" % (number, answer[:160], case["text"]))
        else:
            problem = check_counterexample(case, answer)
            if problem == "bug":
                bugs += 1
                print("BUG: statement %d: the counterexample is a point with a value: %s\n   %s" % (number, answer[:160], case["text"]))
            elif problem == "suspect":
                print("SUSPECT: statement %d: cannot read the counterexample: %s\n   %s" % (number, answer[:160], case["text"]))
            outcome = "certified" if "certificate checked" in answer else "uncertified"
            if outcome == "uncertified":
                m = re.search(r"without a certificate \((.*)\)$", answer)
                reason = m.group(1) if m else "no reason given"
                reasons[(key, reason)] = reasons.get((key, reason), 0) + 1
        tally.setdefault(key, {"certified": 0, "uncertified": 0, "open": 0})[outcome] += 1
    for key in sorted(tally):
        print("  %-8s FALSE with certificate %3d, FALSE without %3d, not decided %3d" %
              (key, tally[key]["certified"], tally[key]["uncertified"], tally[key]["open"]))
    for (key, reason), n in sorted(reasons.items()):
        print("  without a certificate, %s, %d: %s" % (key, n, reason[:150]))
    print("seed %d: %d statements, %d BUG" % (seed, len(cases), bugs))
    return 1 if bugs else 0


if __name__ == "__main__":
    sys.exit(main())
