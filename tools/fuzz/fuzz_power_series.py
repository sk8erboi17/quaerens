r"""Fuzzing differenziale delle serie di potenze (capitoli 65 e 66, INSTRUCTION 5.22).

Uso: python3 -I fuzz_power_series.py <eseguibile> <seme> <quanti> <cartella di lavoro>

Genera serie di potenze \sum_{n=n_0}^{\infty} c(n) t^{p n + q}, con
t = x - x_0 oppure x_0 - x, di cui l'oracolo conosce tutto con un conto suo:

  i coefficienti  c(n) = s^{n} n^{a} (\ln n)^{b} / r^{n}, con s = 1 o -1
                  (il segno alterno), a intero tra -3 e 2, b tra -2 e 1
                  (b != 0 solo da n_0 = 2), r razionale positivo; oppure
                  1/n! (raggio infinito) o n! (raggio zero);
  il raggio       in y = t^{p}: \rho = \lim |c(n+1)/c(n)| = 1/r, quindi
                  R_y = r, e in t R = r^{1/p} (r si sceglie un quadrato
                  perfetto quando p = 2, perché gli estremi siano razionali);
  gli estremi     in t = R e t = -R la serie è \sum c(n) (\pm R)^{p n + q},
                  cioè, a meno di una costante, \sum \sigma^{n} n^{a} (\ln n)^{b}
                  con \sigma = s (oppure s (-1)^{p}): con \sigma = 1 converge
                  se e solo se a < -1, oppure a = -1 e b < -1 (Bertrand); con
                  \sigma = -1 se e solo se a < 0, oppure a = 0 e b < 0
                  (Leibniz: il termine tende a 0 decrescendo; altrimenti non
                  tende a 0); assolutamente come con \sigma = 1.

L'ORACOLO

Non chiede niente al programma: l'insieme di convergenza è l'intervallo
aperto (x_0 - R, x_0 + R) più gli estremi in cui la serie converge; quello
della convergenza assoluta, lo stesso con le regole dei valori assoluti. La
convergenza uniforme su [u, v] (con t crescente in x o decrescente): vale
se e solo se l'immagine di [u, v] attraverso t sta in (-R, R), o tocca R
(-R) dove la serie converge (teorema di Abel e condizione di Cauchy
uniforme); la totale se e solo se m = max |t| sugli estremi è < R, o = R
con la convergenza assoluta in R. I conti degli estremi sono ricontrollati
con le somme parziali in virgola mobile, quando la serie converge o
diverge abbastanza in fretta da vederlo: se non tornano, la riga è ORACLE.

GLI ENUNCIATI

Per ogni serie: l'insieme giusto, \forall x (\sum ... \in \mathbb{R} \iff C)
(non deve mai essere FALSE), insiemi sbagliati (un estremo incluso o
escluso, il raggio raddoppiato: mai PROVED), la richiesta \{x \in
\mathbb{R} \mid \sum ... \in \mathbb{R}\}, la cui risposta SOLVED si legge
qui e si confronta con l'oracolo in ogni estremo, nei punti medi e fuori, e
alcuni fatti di convergenza uniforme e totale su intervalli con estremi
razionali, veri o falsi.

LE SOMME

Una parte dei casi sono somme note, in t = \frac{x - x_0}{s}: \sum t^{n} =
\frac{1}{1 - t}, \sum (n + 1) t^{n} = \frac{1}{(1 - t)^{2}}, \sum
\frac{t^{n}}{n} = -\ln(1 - t), \sum \frac{t^{n}}{n!} = e^{t}, \sum
\frac{(-1)^{n} t^{2n+1}}{2n+1} = \arctan t, \sum \frac{(-1)^{n+1} t^{n}}{n} =
\ln(1 + t), sull'insieme di convergenza (vero), con un estremo in più dove la
serie diverge (falso), con la somma cambiata di segno o più 1 (falso). La
falsità di una somma cambiata si ricontrolla con le somme parziali in un
punto dentro l'insieme.

Righe stampate: BUG quando il programma dimostra un falso, dichiara falso un
vero o risolve con un insieme sbagliato; SUSPECT quando la risposta non si
legge; ORACLE quando l'oracolo non supera il proprio ricontrollo. In fondo il
riepilogo dei verdetti. I file vanno nella cartella di lavoro, fuori dal
repository.
"""
import math
import os
import random
import re
import subprocess
import sys
from fractions import Fraction as F


def frac_tex(v):
    """Un razionale scritto in LaTeX."""
    v = F(v)
    if v.denominator == 1:
        return str(v.numerator)
    return "%s\\frac{%d}{%d}" % ("-" if v < 0 else "", abs(v.numerator), v.denominator)


def converges_at_edge(sigma, a, b, absolute):
    """Se \\sum sigma^{n} n^{a} (ln n)^{b} converge (assolutamente, con absolute)."""
    if sigma == 1 or absolute:
        return a < -1 or (a == -1 and b < -1)
    return a < 0 or (a == 0 and b < 0)


def edge_check(sigma, a, b, n0, converges):
    """Le somme parziali in virgola mobile: con la convergenza, due somme
    lontane devono stare vicine; con la divergenza, il termine non deve
    tendere a 0 o le somme devono crescere. Ritorna False se il conto non
    torna; None se non dice niente."""
    term = lambda n: sigma ** n * n ** a * (math.log(n) ** b if b else 1.0)
    if converges:
        s1 = math.fsum(term(n) for n in range(n0, 20000))
        s2 = math.fsum(term(n) for n in range(n0, 40000))
        return abs(s1 - s2) < 0.05 * max(1.0, abs(s1))
    if a >= 0 and b >= 0:
        return abs(term(10**6)) >= 0.5
    if sigma == 1:
        s1 = math.fsum(term(n) for n in range(n0, 2000))
        s2 = math.fsum(term(n) for n in range(n0, 200000))
        return s2 > s1 or None
    return None


def make(rnd):
    """Una serie a caso: il testo, il centro, il segno di t, il raggio in t
    (None se infinito, 0 se zero) e le regole degli estremi."""
    p = rnd.choice([1, 1, 1, 2])
    q = rnd.choice([0, 0, 1]) if p == 1 else rnd.choice([0, 1])
    x0 = F(rnd.randint(-3, 3), rnd.choice([1, 1, 2]))
    flip = rnd.random() < 0.2
    t = ("x - %s" % frac_tex(x0) if x0 > 0 else "x + %s" % frac_tex(-x0) if x0 < 0 else "x") if not flip else (
        "%s - x" % frac_tex(x0) if x0 != 0 else "-x")
    kind = rnd.random()
    if kind < 0.1:
        n0 = 1
        coef = "\\frac{1}{n!}"
        return dict(text=coef, base=t, p=p, q=q, n0=n0, x0=x0, flip=flip, R=None, rule=None)
    if kind < 0.18:
        n0 = 1
        return dict(text="n!", base=t, p=p, q=q, n0=n0, x0=x0, flip=flip, R=F(0), rule=None)
    a = rnd.randint(-3, 2)
    b = rnd.choice([0, 0, 0, -2, -1, 1])
    n0 = 2 if b else rnd.choice([1, 1, 2])
    s = rnd.choice([1, -1])
    if p == 2:
        r = rnd.choice([F(1, 4), F(1), F(4), F(9, 4)])
        R = F(int(math.isqrt(r.numerator)), int(math.isqrt(r.denominator)))
    else:
        r = rnd.choice([F(1, 3), F(1, 2), F(1), F(2), F(3), F(5, 2)])
        R = r
    parts = []
    if s < 0:
        parts.append("(-1)^{n}")
    top, bottom = [], []
    if a > 0:
        top.append("n" if a == 1 else "n^{%d}" % a)
    if a < 0:
        bottom.append("n" if a == -1 else "n^{%d}" % -a)
    if b > 0:
        top.append("\\ln n")
    if b < 0:
        bottom.append("\\ln n" if b == -1 else "(\\ln n)^{%d}" % -b)
    if r != 1:
        if r.denominator != 1:
            top.append("%d^{n}" % r.denominator)
        if r.numerator != 1:
            bottom.append("%d^{n}" % r.numerator)
    coef = "\\frac{%s}{%s}" % (" ".join(top) if top else "1", " ".join(bottom)) if bottom else (" ".join(top) if top else "1")
    text = " ".join(parts + [coef])
    return dict(text=text, base=t, p=p, q=q, n0=n0, x0=x0, flip=flip, R=R, rule=(s, a, b))


def series_tex(c, absolute=False):
    """Il testo della serie."""
    exponent = ("%d n" % c["p"] if c["p"] > 1 else "n") + (" + %d" % c["q"] if c["q"] else "")
    term = "%s \\left(%s\\right)^{%s}" % (c["text"], c["base"], exponent)
    if absolute:
        term = "\\left|%s\\right|" % term
    return "\\sum_{n=%d}^{\\infty} %s" % (c["n0"], term)


def edge_sigma(c, sign):
    """Il segno alterno della serie in t = sign R."""
    s, _, _ = c["rule"]
    return s * (sign ** c["p"])


def oracle_set(c, absolute=False):
    """L'insieme di convergenza, come lista di pezzi (lo, lo_incluso, hi,
    hi_incluso), None per un estremo infinito."""
    if c["R"] is None:
        return [(None, False, None, False)]
    if c["R"] == 0:
        return [(c["x0"], True, c["x0"], True)]
    s, a, b = c["rule"]
    edge = {}
    for sign in (1, -1):
        edge[sign] = converges_at_edge(edge_sigma(c, sign), a, b, absolute)
    # t = x - x0 (o x0 - x): t = R è x = x0 + R (o x0 - R).
    right, left = (1, -1) if not c["flip"] else (-1, 1)
    return [(c["x0"] - c["R"], edge[left], c["x0"] + c["R"], edge[right])]


def member(pieces, x):
    for lo, li, hi, hi_in in pieces:
        if (lo is None or x > lo or (x == lo and li)) and (hi is None or x < hi or (x == hi and hi_in)):
            return True
    return False


def set_tex(pieces):
    out = []
    for lo, li, hi, hi_in in pieces:
        if lo is None and hi is None:
            return "x = x"
        if lo is not None and hi is not None and lo == hi:
            out.append("x = %s" % frac_tex(lo))
        elif lo is None:
            out.append("x %s %s" % ("\\le" if hi_in else "<", frac_tex(hi)))
        elif hi is None:
            out.append("x %s %s" % ("\\ge" if li else ">", frac_tex(lo)))
        else:
            out.append("%s %s x %s %s" % (frac_tex(lo), "\\le" if li else "<", "\\le" if hi_in else "<", frac_tex(hi)))
    return " \\lor ".join(out)


def read_fraction(text):
    text = text.strip()
    if re.fullmatch(r"-?\d+", text):
        return F(int(text))
    m = re.fullmatch(r"(-?)\\frac\{(\d+)\}\{(\d+)\}", text)
    if m:
        return F((-1 if m.group(1) else 1) * int(m.group(2)), int(m.group(3)))
    return None


def read_set(text):
    """L'insieme scritto dalla tabella dei segni, o None se non si legge."""
    text = text.strip()
    if text.startswith("\\forall"):
        return [(None, False, None, False)]
    if text.startswith("\\nexists"):
        return []
    pieces = []
    for piece in text.split("\\lor"):
        piece = piece.strip()
        m = re.fullmatch(r"x = (.+)", piece)
        if m:
            v = read_fraction(m.group(1))
            if v is None:
                return None
            pieces.append((v, True, v, True))
            continue
        m = re.fullmatch(r"x (<|\\le|>|\\ge) (.+)", piece)
        if m:
            v = read_fraction(m.group(2))
            if v is None:
                return None
            pieces.append((None, False, v, m.group(1) == "\\le") if m.group(1) in ("<", "\\le") else (v, m.group(1) == "\\ge", None, False))
            continue
        m = re.fullmatch(r"(.+?) (<|\\le) x (<|\\le) (.+)", piece)
        if m:
            lo, hi = read_fraction(m.group(1)), read_fraction(m.group(4))
            if lo is None or hi is None:
                return None
            pieces.append((lo, m.group(2) == "\\le", hi, m.group(3) == "\\le"))
            continue
        return None
    return pieces


def probe_points(*sets):
    """Gli estremi, i punti medi e qualche punto fuori."""
    ends = sorted({e for pieces in sets for lo, _, hi, _ in pieces for e in (lo, hi) if e is not None})
    points = list(ends)
    for a, b in zip(ends, ends[1:]):
        points.append((a + b) / 2)
    if ends:
        points += [ends[0] - 1, ends[-1] + 1]
    else:
        points += [F(0), F(1), F(-1)]
    return points


def uniform_truth(c, u, v):
    """La convergenza uniforme su [u, v] (u < v), secondo Abel e Cauchy."""
    if c["R"] is None:
        return True
    tu, tv = (u - c["x0"], v - c["x0"]) if not c["flip"] else (c["x0"] - v, c["x0"] - u)
    R = c["R"]
    if R == 0:
        return False
    s, a, b = c["rule"]
    low = tu > -R or (tu == -R and converges_at_edge(edge_sigma(c, -1), a, b, False))
    high = tv < R or (tv == R and converges_at_edge(edge_sigma(c, 1), a, b, False))
    return low and high


def total_truth(c, u, v):
    """La convergenza totale su [u, v]."""
    if c["R"] is None:
        return True
    if c["R"] == 0:
        return False
    m = max(abs(u - c["x0"]), abs(v - c["x0"]))
    s, a, b = c["rule"]
    return m < c["R"] or (m == c["R"] and converges_at_edge(1, a, b, True))


# Le somme note: (termine con t, primo indice, somma con t, estremi di t
# inclusi (sinistro, destro), raggio in t infinito?, la somma in virgola mobile).
SUMS = [
    ("T^{n}", 0, "\\frac{1}{1 - T}", (False, False), False, lambda t: 1 / (1 - t), lambda n, t: t ** n),
    ("(n + 1) T^{n}", 0, "\\frac{1}{\\left(1 - T\\right)^{2}}", (False, False), False, lambda t: 1 / (1 - t) ** 2, lambda n, t: (n + 1) * t ** n),
    ("\\frac{T^{n}}{n}", 1, "-\\ln\\left(1 - T\\right)", (True, False), False, lambda t: -math.log(1 - t), lambda n, t: t ** n / n),
    ("\\frac{T^{n}}{n!}", 0, "e^{T}", (None, None), True, lambda t: math.exp(t), lambda n, t: t ** n / math.factorial(n)),
    ("\\frac{(-1)^{n} T^{2n+1}}{2n+1}", 0, "\\arctan\\left(T\\right)", (True, True), False, lambda t: math.atan(t),
     lambda n, t: (-1) ** n * t ** (2 * n + 1) / (2 * n + 1)),
    ("\\frac{(-1)^{n+1} T^{n}}{n}", 1, "\\ln\\left(1 + T\\right)", (False, True), False, lambda t: math.log(1 + t),
     lambda n, t: (-1) ** (n + 1) * t ** n / n),
]


def sum_cases(rnd):
    """Una somma nota, con i suoi compagni falsi: lista di (testo, atteso)."""
    term, n0, total, ends, whole, value, piece = rnd.choice(SUMS)
    x0 = F(rnd.randint(-2, 2), rnd.choice([1, 2]))
    s = rnd.choice([F(1), F(2), F(1, 2), F(3)])
    t = "\\frac{x %s %s}{%s}" % ("-" if x0 >= 0 else "+", frac_tex(abs(x0)), frac_tex(s)) if s != 1 else (
        "x %s %s" % ("-" if x0 >= 0 else "+", frac_tex(abs(x0))) if x0 != 0 else "x")
    T = "\\left(%s\\right)" % t
    series = "\\sum_{n=%d}^{\\infty} %s" % (n0, term.replace("T", T))
    F_tex = total.replace("T", T)
    out = []
    if whole:
        out.append(("\\forall x \\in \\mathbb{R}\\ %s = %s" % (series, F_tex), "true"))
        out.append(("\\forall x \\in \\mathbb{R}\\ %s = %s + 1" % (series, F_tex), "false"))
        return out
    lo, hi = x0 - s, x0 + s
    cond = "%s %s x %s %s" % (frac_tex(lo), "\\le" if ends[0] else "<", "\\le" if ends[1] else "<", frac_tex(hi))
    out.append(("\\forall x \\in \\mathbb{R}\\ \\left(%s \\implies %s = %s\\right)" % (cond, series, F_tex), "true"))
    # Un estremo in più, dove la serie diverge.
    for side in (0, 1):
        if not ends[side]:
            wide = "%s %s x %s %s" % (frac_tex(lo), "\\le" if ends[0] or side == 0 else "<", "\\le" if ends[1] or side == 1 else "<", frac_tex(hi))
            out.append(("\\forall x \\in \\mathbb{R}\\ \\left(%s \\implies %s = %s\\right)" % (wide, series, F_tex), "false"))
    # La somma cambiata: falsa in un punto dentro, ricontrollato qui.
    tm = 0.5
    exact = math.fsum(piece(n, tm) for n in range(n0, 400))
    if abs(exact - value(tm)) > 1e-9:
        print("ORACLE: the known sum does not match its partial sums: %s" % series)
        return []
    for wrong, wrong_value in (("-\\left(%s\\right)" % F_tex, -value(tm)), ("%s + 1" % F_tex, value(tm) + 1)):
        if abs(wrong_value - exact) < 1e-6:
            continue
        out.append(("\\forall x \\in \\mathbb{R}\\ \\left(%s \\implies %s = %s\\right)" % (cond, series, wrong), "false"))
    return out


def main():
    if len(sys.argv) != 5:
        print(__doc__)
        sys.exit(2)
    binary, seed, count, work = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
    os.makedirs(work, exist_ok=True)
    rnd = random.Random(seed)
    cases = []
    while len(cases) < count:
        if rnd.random() < 0.3:
            cases += sum_cases(rnd)
            continue
        c = make(rnd)
        if c["rule"] is not None:
            s, a, b = c["rule"]
            bad = False
            for sign in (1, -1):
                sigma = edge_sigma(c, sign)
                ok = edge_check(sigma, a, b, c["n0"], converges_at_edge(sigma, a, b, False))
                if ok is False:
                    print("ORACLE: the partial sums disagree at t = %dR: %s" % (sign, series_tex(c)))
                    bad = True
            if bad:
                continue
        for absolute in (False, True):
            series = series_tex(c, absolute)
            right = oracle_set(c, absolute)
            cases.append(("\\forall x \\in \\mathbb{R}\\ \\left(%s \\in \\mathbb{R} \\iff %s\\right)" % (series, set_tex(right)), "true"))
            cases.append(("\\{x \\in \\mathbb{R} \\mid %s \\in \\mathbb{R}\\}" % series, ("set", right)))
            # Gli insiemi sbagliati: un estremo cambiato, il raggio doppio.
            if c["R"] not in (None, F(0)):
                lo, li, hi, hi_in = right[0]
                for wrong in ([(lo, not li, hi, hi_in)], [(lo, li, hi, not hi_in)], [(c["x0"] - 2 * c["R"], li, c["x0"] + 2 * c["R"], hi_in)]):
                    cases.append(("\\forall x \\in \\mathbb{R}\\ \\left(%s \\in \\mathbb{R} \\iff %s\\right)" % (series, set_tex(wrong)), "false"))
        # Uniforme e totale su intervalli a caso.
        for _ in range(2):
            u = c["x0"] + F(rnd.randint(-8, 4), 4)
            v = u + F(rnd.randint(1, 8), 4)
            term = series_tex(c)[len("\\sum_{n=%d}^{\\infty} " % c["n0"]):]
            uni = "\\lim_{N \\to +\\infty} \\sup_{x \\in [%s, %s]} \\left|\\sum_{n=N}^{\\infty} %s\\right| = 0" % (frac_tex(u), frac_tex(v), term)
            cases.append((uni, "true" if uniform_truth(c, u, v) else "false"))
            tot = "\\sum_{n=%d}^{\\infty} \\sup_{x \\in [%s, %s]} \\left|%s\\right| \\in \\mathbb{R}" % (c["n0"], frac_tex(u), frac_tex(v), term)
            cases.append((tot, "true" if total_truth(c, u, v) else "false"))

    path = os.path.join(work, "power_series_%d.tex" % seed)
    with open(path, "w") as f:
        f.write("\\begin{enumerate}\n")
        for text, _ in cases:
            f.write("\\item $\\displaystyle %s$\n" % text)
        f.write("\\end{enumerate}\n")
    run = subprocess.run([binary, path], capture_output=True, text=True)
    lines = [l for l in run.stdout.splitlines() if re.match(r"\s*\d+\. ", l)]
    if len(lines) != len(cases):
        print("BUG: the program answered %d of %d statements (exit %d)\n%s" % (len(lines), len(cases), run.returncode, run.stderr[-2000:]))
        return
    tally = {}
    for number, ((text, expected), line) in enumerate(zip(cases, lines), 1):
        answer = line.split(". ", 1)[1]
        verdict = answer.split(":")[0].split(" ")[0]
        if verdict == "NOT":
            verdict = "NOT PROVED"
        kind = expected if isinstance(expected, str) else expected[0]
        if kind == "true" and verdict == "FALSE":
            print("BUG: statement %d is true but the program says %s\n   %s" % (number, answer[:200], text))
        elif kind == "false" and verdict == "PROVED":
            print("BUG: statement %d is false but the program says %s\n   %s" % (number, answer[:200], text))
        elif kind == "set" and verdict == "SOLVED":
            written = answer.rsplit("): ", 1)[1] if "): " in answer else answer.split(": ", 1)[-1]
            pieces = read_set(written)
            if pieces is None:
                print("SUSPECT: statement %d, cannot read the written set: %s\n   %s" % (number, answer[-120:], text))
            elif not all(member(expected[1], x) == member(pieces, x) for x in probe_points(pieces, expected[1])):
                print("BUG: statement %d, the written set is wrong: %s\n   %s" % (number, written, text))
        tally[(kind, verdict)] = tally.get((kind, verdict), 0) + 1
    print("seed %d:" % seed, ", ".join("%s/%s=%d" % (k[0], k[1], v) for k, v in sorted(tally.items())))


if __name__ == "__main__":
    main()
