r"""Fuzzing differenziale delle serie numeriche (capitolo 47, notazione 9m).

Uso: python3 -I fuzz_series.py <eseguibile> <seme> <quanti> <cartella di lavoro>

Genera serie \sum_{n=n_0}^{\infty} a_{n} di sei famiglie, di cui l'oracolo
conosce il carattere, e spesso la somma, con un conto suo:

  geometriche    c p^{n} / q^{n+s}: il rapporto r = p/q è esatto, e la
                 somma è a_{n_0} / (1 - r) se |r| < 1; per r >= 1 diverge
                 con il segno di c, per r <= -1 è indeterminata;
  telescopiche   \sum_j c_j / (n + s_j)^{k}, scritte come una frazione sola
                 (il denominatore fattorizzato o sviluppato): se \sum c_j = 0
                 la somma è -\sum_j c_j H^{(k)}_{n_0 + s_j - 1}, con H^{(k)}_m
                 = 1 + 1/2^{k} + ... + 1/m^{k} (il termine generale della
                 somma parziale è c_j (H^{(k)}_{N + s_j} - H^{(k)}_{n_0 + s_j - 1}),
                 e \sum_j c_j H^{(k)}_{N + s_j} tende a 0 perché H_{N + s} -
                 H_{N} -> 0); se \sum c_j != 0 e k = 1 diverge con il segno
                 di \sum c_j, se k = 2 converge;
  logaritmiche   \ln \frac{\prod (n + a_i)}{\prod (n + b_i)}: con tanti a
                 quanti b, \ln(n + a) = \ln n + a/n + O(1/n^{2}), quindi il
                 termine è (\sum a - \sum b)/n + O(1/n^{2}): converge se le
                 due somme sono uguali, e allora la somma è -\sum \ln((n_0 +
                 a_i - 1)!) + \sum \ln((n_0 + b_i - 1)!), il logaritmo di un
                 razionale; altrimenti diverge con il segno di \sum a - \sum b;
  di Bertrand    c n^{-p} (\ln n)^{q} da n = 2, e quozienti di polinomi
                 (a n^{k} + e) / (b n^{m} + f) con b, f > 0: convergono se e
                 solo se p > 1, o p = 1 e q < -1 (m - k >= 2 per i quozienti),
                 altrimenti divergono con il segno di c;
  alterne        (-1)^{n} / n^{p}: convergono se e solo se p > 0, e
                 assolutamente se e solo se p > 1; per p <= 0 le somme
                 parziali di indice pari e dispari stanno da parti opposte,
                 e non hanno limite; e i fattoriali c^{n}/n!, n^{k}/c^{n}
                 (convergono), n!/c^{n} (diverge a +\infty);
  con un parametro  \sum g(x)^{n}, con g(x) = (x - a)/b, k/(x - a) o x^{2}/4:
                 converge dove g è definita e |g(x)| < 1, alla somma
                 g^{n_0}/(1 - g); l'insieme di convergenza è un intervallo o
                 il complemento di uno, con gli estremi razionali.

L'ORACOLO

Non chiede niente al programma. I caratteri vengono dai teoremi qui sopra,
le somme dalle frazioni esatte; ogni somma è ricontrollata con le somme
parziali in virgola mobile (fino a 20000 termini, con la stima della coda),
e se non torna la riga è ORACLE e il caso si scarta. Per gli enunciati con
un parametro l'oracolo decide un insieme di x confrontandolo con quello
vero in ogni estremo dei due insiemi, nel punto medio di ogni intervallo
tra due estremi consecutivi e fuori dagli estremi: per unioni di intervalli
il controllo è completo. Una somma con un parametro è una funzione
razionale di x di grado basso: l'uguaglianza si controlla, esatta, in otto
punti dell'insieme.

GLI ENUNCIATI

Per ogni serie: i fatti veri (non devono mai essere FALSE), alcuni falsi
(una somma più 1 o raddoppiata, il carattere cambiato, un estremo incluso o
spostato, un pezzo dimenticato, la somma da n_0 + 1: mai PROVED), e la
richiesta (la serie da sola, o l'insieme {x | ... \in \mathbb{R}}), la cui
risposta SOLVED viene letta qui e confrontata con quella dell'oracolo.

Righe stampate: BUG quando il programma dimostra un falso, dichiara falso un
vero o risolve con una risposta sbagliata; SUSPECT quando la risposta non si
legge, o il programma scarta un passo della sua dimostrazione; ORACLE quando
l'oracolo non supera il proprio ricontrollo. In fondo il riepilogo dei
verdetti.

I file (gli enunciati, l'uscita del programma) vanno nella cartella di
lavoro, fuori dal repository.
"""
import math
import os
import random
import re
import subprocess
import sys
from fractions import Fraction as F

# I caratteri di una serie, come li scrive la notazione.
CONVERGES, PLUS, MINUS, NONE = "converges", "+infinity", "-infinity", "no limit"


# --- Scrittura in LaTeX ------------------------------------------------------

def frac_tex(q):
    """Il razionale q in LaTeX, come lo scrivono i libri."""
    q = F(q)
    if q.denominator == 1:
        return str(q.numerator)
    sign = "-" if q < 0 else ""
    return "%s\\frac{%d}{%d}" % (sign, abs(q.numerator), q.denominator)


def shift_tex(letter, s):
    """letter + s, con il segno giusto: "n + 2", "n - 1", "n"."""
    if s == 0:
        return letter
    return "%s %s %d" % (letter, "+" if s > 0 else "-", abs(s))


def poly_tex(p, letter="n"):
    """Il polinomio a coefficienti interi p (dal grado 0 in su) in LaTeX."""
    out = ""
    for k in range(len(p) - 1, -1, -1):
        c = p[k]
        if c == 0:
            continue
        mag = abs(c)
        body = ("" if mag == 1 and k else str(mag)) + (letter if k >= 1 else "") + ("^{%d}" % k if k >= 2 else "")
        if not out:
            out = ("-" if c < 0 else "") + body
        else:
            out += (" - " if c < 0 else " + ") + body
    return out or "0"


def poly_mul(a, b):
    out = [0] * (len(a) + len(b) - 1)
    for i, x in enumerate(a):
        for j, y in enumerate(b):
            out[i + j] += x * y
    return out


def poly_add(a, b):
    out = [0] * max(len(a), len(b))
    for i, x in enumerate(a):
        out[i] += x
    for i, x in enumerate(b):
        out[i] += x
    while len(out) > 1 and out[-1] == 0:
        out.pop()
    return out


def series_tex(n0, term):
    return "\\sum_{n=%d}^{\\infty} %s" % (n0, term)


# --- Le famiglie, con la loro verità -----------------------------------------
#
# Ogni generatore ritorna (n0, termine in LaTeX, carattere, somma o None,
# carattere della serie dei valori assoluti o None, valore della somma in
# virgola mobile per il ricontrollo o None, funzione del termine o None).

def geometric(rnd):
    """c p^{n} / q^{n+s}: rapporto p/q, primo termine c p^{n0} / q^{n0+s}."""
    p = rnd.choice([-3, -2, -1, 1, 2, 3, 4])
    q = rnd.choice([2, 3, 5]) if rnd.random() < 0.8 else rnd.choice([1, 2])
    s, c, n0 = rnd.choice([0, 1]), rnd.choice([-2, -1, 1, 3]), rnd.choice([0, 1, 2])
    r = F(p, q)
    first = c * F(p) ** n0 / F(q) ** (n0 + s)
    top = ("%d^{n}" % p) if p > 0 else ("(%d)^{n}" % p)
    bottom = ("%d^{n + %d}" % (q, s)) if s else ("%d^{n}" % q)
    term = "\\frac{%s%s}{%s}" % ("" if c == 1 else "%d \\cdot " % c if c > 0 else "", top, bottom)
    if c < 0:
        term = "\\left(-\\frac{%s%s}{%s}\\right)" % ("" if c == -1 else "%d \\cdot " % -c, top, bottom)
    if abs(r) < 1:
        total = first / (1 - r)
        return n0, term, CONVERGES, total, CONVERGES, float(total), lambda n: c * (p / q) ** n / q ** s
    if r >= 1:
        return n0, term, PLUS if c > 0 else MINUS, None, PLUS, None, None
    return n0, term, NONE, None, PLUS, None, None


def harmonic(m, k):
    """H^{(k)}_m = 1 + 1/2^{k} + ... + 1/m^{k}, esatto."""
    return sum((F(1, i ** k) for i in range(1, m + 1)), F(0))


def telescoping(rnd):
    r"""\sum_j c_j/(n + s_j)^k scritta come una frazione sola."""
    k = rnd.choice([1, 1, 2])
    shifts = sorted(rnd.sample(range(0, 5), rnd.choice([2, 3])))
    coefficients = [rnd.choice([-3, -2, -1, 1, 2, 3]) for _ in shifts]
    if rnd.random() < 0.75:
        coefficients[-1] -= sum(coefficients)
        if coefficients[-1] == 0:
            coefficients[-1], coefficients[0] = 1, coefficients[0] - 1
            if coefficients[0] == 0:
                return None
    n0 = rnd.choice([1, 2]) if shifts[0] == 0 else rnd.choice([0, 1, 2])
    factors = [[s, 1] for s in shifts]
    powered = [f if k == 1 else poly_mul(f, f) for f in factors]
    top = [0]
    for j, c in enumerate(coefficients):
        piece = [c]
        for i, g in enumerate(powered):
            if i != j:
                piece = poly_mul(piece, g)
        top = poly_add(top, piece)
    if rnd.random() < 0.5:
        bottom = "".join("\\left(%s\\right)%s" % (shift_tex("n", s), "^{2}" if k == 2 else "") if s else ("n^{2}" if k == 2 else "n")
                         for s in shifts)
        if shifts[0] == 0 and len(shifts) > 1:
            bottom = ("n^{2} " if k == 2 else "n ") + "".join("\\left(%s\\right)%s" % (shift_tex("n", s), "^{2}" if k == 2 else "") for s in shifts[1:])
    else:
        product = [1]
        for g in powered:
            product = poly_mul(product, g)
        bottom = poly_tex(product)
    term = "\\frac{%s}{%s}" % (poly_tex(top), bottom)
    total_c = sum(coefficients)

    def value(n):
        return sum(c / (n + s) ** k for c, s in zip(coefficients, shifts))
    if total_c == 0:
        # Il termine è -(\sum c_j s_j)/n^{2} + O(1/n^{3}): converge anche
        # assolutamente.
        total = -sum((c * harmonic(n0 + s - 1, k) for c, s in zip(coefficients, shifts)), F(0))
        return n0, term, CONVERGES, total, CONVERGES, float(total), value
    if k == 1:
        return n0, term, PLUS if total_c > 0 else MINUS, None, PLUS, None, None
    return n0, term, CONVERGES, None, CONVERGES, None, None


def logarithmic(rnd):
    r"""\ln \frac{\prod (n + a_i)}{\prod (n + b_i)}, con tanti a quanti b."""
    size = rnd.choice([1, 2])
    tops = [rnd.randint(0, 4) for _ in range(size)]
    bottoms = [rnd.randint(0, 4) for _ in range(size)]
    if sorted(tops) == sorted(bottoms):
        return None
    if size == 2 and rnd.random() < 0.6:
        bottoms[1] = sum(tops) - bottoms[0]
        if bottoms[1] < 0 or sorted(tops) == sorted(bottoms):
            return None
    n0 = rnd.choice([1, 2])

    def product(shifts):
        return "".join("\\left(%s\\right)" % shift_tex("n", s) if len(shifts) > 1 else shift_tex("n", s) for s in shifts)
    term = "\\ln \\frac{%s}{%s}" % (product(tops), product(bottoms))
    gap = sum(tops) - sum(bottoms)
    if gap:
        return n0, term, PLUS if gap > 0 else MINUS, None, PLUS, None, None
    ratio = F(1)
    for b in bottoms:
        ratio *= math.factorial(n0 + b - 1)
    for a in tops:
        ratio /= math.factorial(n0 + a - 1)

    def value(n):
        return sum(math.log(n + a) for a in tops) - sum(math.log(n + b) for b in bottoms)
    # Il termine è O(1/n^{2}): converge anche assolutamente.
    return n0, term, CONVERGES, ("ln", ratio), CONVERGES, math.log(ratio), value


def bertrand(rnd):
    r"""c n^{-p} (\ln n)^{q}, o un quoziente di polinomi."""
    if rnd.random() < 0.5:
        p = rnd.choice([F(1, 2), F(1), F(1), F(3, 2), F(2)])
        q = rnd.choice([-1, 0, 1, 2])
        c = rnd.choice([1, 1, 2, -1])
        power = "n" if p == 1 else "n^{%s}" % frac_tex(p)
        logs = "" if q == 0 else ("\\ln n" if abs(q) == 1 else "(\\ln n)^{%d}" % abs(q))
        top, bottom = str(abs(c)), power
        if q < 0:
            top = (logs if abs(c) == 1 else "%d \\ln n" % abs(c))
        elif q > 0:
            bottom = "%s %s" % (power, logs)
        term = "\\frac{%s}{%s}" % (top, bottom)
        if c < 0:
            term = "\\left(-%s\\right)" % term
        converges = p > 1 or (p == 1 and q > 1)
        kind = CONVERGES if converges else PLUS if c > 0 else MINUS
        return 2, term, kind, None, CONVERGES if converges else PLUS, None, None
    k, m = rnd.randint(0, 3), rnd.randint(1, 4)
    a, e, b, f = rnd.choice([-3, -1, 1, 2]), rnd.randint(-3, 3), rnd.randint(1, 3), rnd.randint(1, 4)
    top = [0] * (k + 1)
    top[k] += a
    top[0] += e
    if all(x == 0 for x in top):
        return None
    bottom = [f] + [0] * (m - 1) + [b]
    term = "\\frac{%s}{%s}" % (poly_tex(top), poly_tex(bottom))
    converges = m - k >= 2
    kind = CONVERGES if converges else PLUS if top[k] > 0 else MINUS
    return 1, term, kind, None, CONVERGES if converges else PLUS, None, None


def alternating(rnd):
    """(-1)^{n}/n^{p}, e le serie dei fattoriali per il criterio del rapporto."""
    if rnd.random() < 0.6:
        p = rnd.choice([F(1, 3), F(1, 2), F(1), F(3, 2), F(2), F(0), F(-1)])
        if p == 0:
            term = "(-1)^{n} \\frac{n}{n + 1}"
        elif p == -1:
            term = "(-1)^{n} n"
        else:
            term = "\\frac{(-1)^{n}}{%s}" % ("n" if p == 1 else "n^{%s}" % frac_tex(p))
        kind = CONVERGES if p > 0 else NONE
        return 1, term, kind, None, CONVERGES if p > 1 else PLUS, None, None
    c = rnd.randint(2, 5)
    shape = rnd.choice(["power over factorial", "factorial over power", "polynomial over power"])
    if shape == "power over factorial":
        return 0, "\\frac{%d^{n}}{n!}" % c, CONVERGES, None, CONVERGES, None, None
    if shape == "factorial over power":
        return 1, "\\frac{n!}{%d^{n}}" % c, PLUS, None, PLUS, None, None
    return 1, "\\frac{n^{%d}}{%d^{n}}" % (rnd.randint(1, 5), c), CONVERGES, None, CONVERGES, None, None


FAMILIES = [geometric, telescoping, telescoping, logarithmic, bertrand, alternating]


# --- I fatti, veri e falsi ---------------------------------------------------

def value_tex(total):
    if isinstance(total, tuple):
        return "\\ln %s" % frac_tex(total[1]) if total[1] > 0 and total[1].denominator == 1 else "\\ln \\frac{%d}{%d}" % (
            total[1].numerator, total[1].denominator)
    return frac_tex(total)


def facts(series, kind, total, absolute, absolute_series):
    """I fatti veri e quelli falsi sulla serie, dal suo carattere."""
    right, wrong = [], []
    words = {CONVERGES: " \\in \\mathbb{R}", PLUS: " = +\\infty", MINUS: " = -\\infty"}
    for other, text in words.items():
        (right if other == kind else wrong).append(series + text)
    if kind == NONE:
        right.append("\\nexists " + series)
    else:
        wrong.append("\\nexists " + series)
    (right if kind != CONVERGES else wrong).append(series + " \\notin \\mathbb{R}")
    if total is not None:
        right.append(series + " = " + value_tex(total))
        if isinstance(total, tuple):
            wrong.append(series + " = \\ln %s" % frac_tex(total[1] * 2))
        else:
            wrong.append(series + " = " + frac_tex(total + 1))
            if total:
                wrong.append(series + " = " + frac_tex(2 * total))
    if absolute is not None:
        (right if absolute == CONVERGES else wrong).append(absolute_series + " \\in \\mathbb{R}")
        (right if absolute == PLUS else wrong).append(absolute_series + " = +\\infty")
    return right, wrong


def tail_check(n0, value, total_float):
    """Ricontrollo della somma: somme parziali fino a N, con la coda stimata
    da quella della serie armonica dei quadrati (i termini telescopici sono
    O(1/n^{2})). Ritorna True se torna."""
    N = 20000
    partial = sum(float(value(n)) for n in range(n0, N))
    return abs(partial - total_float) < 50.0 / N + 1e-9


# --- I parametri -------------------------------------------------------------

def parametric(rnd):
    r"""\sum g(x)^{n}: ritorna (n0, termine, g come funzione di x o None dove
    non è definita, insieme vero come lista di intervalli, somma come funzione
    e come LaTeX)."""
    n0 = rnd.choice([0, 1])
    shape = rnd.choice(["linear", "inverse", "square"])
    if shape == "linear":
        a, b = rnd.randint(-3, 3), rnd.choice([-3, -2, 2, 3, 4])
        term = "\\frac{(%s)^{n}}{%s}" % (shift_tex("x", -a), "%d^{n}" % b if b > 0 else "(%d)^{n}" % b)

        def g(x):
            return (x - a) / F(b)
        intervals = [(F(a - abs(b)), False, F(a + abs(b)), False)]
        # g^{n0}/(1 - g) = b^{1-n0} (x - a)^{n0} / (b + a - x)
        written = "\\frac{%s}{%s}" % (str(b) if n0 == 0 else shift_tex("x", -a), "%d - x" % (a + b) if a + b else "-x")
    elif shape == "inverse":
        a, k = rnd.randint(-2, 2), rnd.choice([1, 2, 3])

        def g(x):
            return None if x == a else F(k) / (x - a)
        term = "\\frac{%d^{n}}{(%s)^{n}}" % (k, shift_tex("x", -a))
        intervals = [(None, False, F(a - k), False), (F(a + k), False, None, False)]
        # g^{n0}/(1 - g) = (x - a)^{1 - n0} k^{n0} / (x - a - k)
        written = "\\frac{%s}{%s}" % (shift_tex("x", -a) if n0 == 0 else str(k), shift_tex("x", -a - k))
    else:
        def g(x):
            return x * x / 4
        term = "\\frac{x^{2n}}{4^{n}}"
        intervals = [(F(-2), False, F(2), False)]
        written = "\\frac{%s}{4 - x^{2}}" % ("4" if n0 == 0 else "x^{2}")

    def total(x):
        r = g(x)
        return None if r is None or abs(r) >= 1 else r ** n0 / (1 - r)
    return n0, term, g, intervals, total, written


def member(intervals, x):
    for lo, lo_closed, hi, hi_closed in intervals:
        if (lo is None or x > lo or (lo_closed and x == lo)) and (hi is None or x < hi or (hi_closed and x == hi)):
            return True
    return False


def intervals_tex(intervals):
    pieces = []
    for lo, lo_closed, hi, hi_closed in intervals:
        if lo is None:
            pieces.append("x %s %s" % ("\\le" if hi_closed else "<", frac_tex(hi)))
        elif hi is None:
            pieces.append("x %s %s" % ("\\ge" if lo_closed else ">", frac_tex(lo)))
        else:
            pieces.append("%s %s x %s %s" % (frac_tex(lo), "\\le" if lo_closed else "<", "\\le" if hi_closed else "<", frac_tex(hi)))
    return " \\lor ".join(pieces)


def endpoints(*sets):
    points = set()
    for intervals in sets:
        for lo, _, hi, _ in intervals:
            points.update(p for p in (lo, hi) if p is not None)
    return sorted(points)


def probe_points(*sets):
    """Gli estremi, i punti medi tra due estremi consecutivi, e due punti
    fuori: dove due unioni di intervalli con questi estremi possono
    differire."""
    e = endpoints(*sets)
    if not e:
        return [F(0)]
    return e + [(x + y) / 2 for x, y in zip(e, e[1:])] + [e[0] - 1, e[-1] + 1]


def converges_at(g, x):
    r = g(x)
    return r is not None and abs(r) < 1


def wrong_sets(intervals):
    """Varianti sbagliate dell'insieme: un estremo incluso, uno spostato, un
    pezzo dimenticato."""
    out = []
    lo, _, hi, _ = intervals[0]
    if lo is not None and hi is not None:
        out.append([(lo, True, hi, False)])
        out.append([(lo, False, hi + 1, False)])
        out.append([(lo - F(1, 2), False, hi, False)])
    else:
        out.append([intervals[0], (intervals[1][0], True, None, False)])
        out.append([intervals[1]])
        out.append([(None, False, intervals[0][2] + 1, False), intervals[1]])
    return out


# --- Le risposte -------------------------------------------------------------

def read_number(text):
    r"""Un numero scritto dal programma: una somma di termini, ognuno un
    intero, una frazione, k\,\ln \left(m\right) o \frac{\ln \left(m\right)}{k},
    con il segno davanti. Ritorna un float, o None se non si legge."""
    total = 0.0
    for sign, term in re.findall(r"(^-|\s[+-]\s|^)([^+-]+?)(?=\s[+-]\s|$)", text.strip()):
        value = read_term(term.strip())
        if value is None:
            return None
        total += -value if "-" in sign else value
    return total if text.strip() else None


def read_term(text):
    """Un termine senza segno di read_number(), o None."""
    m = re.fullmatch(r"(\d+)", text)
    if m:
        return float(text)
    m = re.fullmatch(r"\\frac\{(\d+)\}\{(\d+)\}", text)
    if m:
        return int(m.group(1)) / int(m.group(2))
    m = re.fullmatch(r"(?:(\d+)\\,)?\\ln \\left\((\d+)\\right\)", text) or re.fullmatch(r"(?:(\d+)\\,)?\\ln (\d+)", text)
    if m:
        return (int(m.group(1)) if m.group(1) else 1) * math.log(int(m.group(2)))
    m = re.fullmatch(r"\\frac\{\\ln \\left\((\d+)\\right\)\}\{(\d+)\}", text)
    if m:
        return math.log(int(m.group(1))) / int(m.group(2))
    return None


def read_set(text):
    """Le soluzioni scritte dal programma, come intervalli; None se non si
    leggono."""
    pieces = []
    for piece in text.split(" \\lor "):
        piece = piece.strip()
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


def read_fraction(text):
    r"""Un estremo scritto dal programma, intero o \frac{p}{q} con il segno
    davanti, come Fraction; None se non si legge."""
    text = text.strip()
    m = re.fullmatch(r"(-?)(\d+)", text)
    if m:
        return F(int(text))
    m = re.fullmatch(r"(-?)\\frac\{(\d+)\}\{(\d+)\}", text)
    if m:
        return F((-1 if m.group(1) else 1) * int(m.group(2)), int(m.group(3)))
    return None


def main():
    if len(sys.argv) != 5:
        print(__doc__)
        sys.exit(2)
    binary, seed, count, work = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
    os.makedirs(work, exist_ok=True)
    rnd = random.Random(seed)
    cases = []  # (testo, atteso): "true", "false", ("request", ...), ("set", ...)
    while len(cases) < count:
        if rnd.random() < 0.25:
            n0, term, g, intervals, total, written = parametric(rnd)
            series = series_tex(n0, term)
            cases.append(("\\forall x \\in \\mathbb{R}\\ (%s \\in \\mathbb{R} \\iff %s)" % (series, intervals_tex(intervals)), "true"))
            for wrong in wrong_sets(intervals):
                # La falsità si controlla qui, nei punti di prova.
                if all(converges_at(g, x) == member(wrong, x) for x in probe_points(wrong, intervals)):
                    print("ORACLE: a wrong set is right after all: %s" % intervals_tex(wrong))
                    continue
                cases.append(("\\forall x \\in \\mathbb{R}\\ (%s \\in \\mathbb{R} \\iff %s)" % (series, intervals_tex(wrong)), "false"))
            inside = [x for x in probe_points(intervals) + [F(p, 7) for p in range(-30, 31)] if member(intervals, x)]
            if len(inside) < 8 or any(total(x) is None for x in inside):
                print("ORACLE: the sum is missing inside the set: %s" % series)
                continue
            # La somma scritta si controlla con le frazioni in otto punti.
            claim = "\\forall x \\in \\mathbb{R}\\ (%s \\implies %s = %s)" % (intervals_tex(intervals), series, written)
            cases.append((claim, ("sum", n0, g, inside[:8], written)))
            other = "\\forall x \\in \\mathbb{R}\\ (%s \\implies %s = %s)" % (intervals_tex(intervals), series_tex(1 - n0, term), written)
            cases.append((other, ("sum", 1 - n0, g, inside[:8], written)))
            cases.append(("\\{x \\in \\mathbb{R} \\mid %s \\in \\mathbb{R}\\}" % series, ("set", g, intervals)))
            continue
        made = rnd.choice(FAMILIES)(rnd)
        if made is None:
            continue
        n0, term, kind, total, absolute, total_float, value = made
        if total_float is not None and not tail_check(n0, value, total_float):
            print("ORACLE: the partial sums do not approach %s: %s" % (total, series_tex(n0, term)))
            continue
        series = series_tex(n0, term)
        right, wrong = facts(series, kind, total, absolute, series_tex(n0, "\\left|%s\\right|" % term))
        cases += [(text, "true") for text in right] + [(text, "false") for text in wrong]
        cases.append((series, ("request", kind, total)))

    path = os.path.join(work, "series_%d.tex" % seed)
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
        if kind == "sum":
            # Vera se la somma scritta è quella della serie in ogni punto.
            _, n0, g, points, written = expected
            truth = all(g(x) ** n0 / (1 - g(x)) == written_value(written, x) for x in points)
            kind = "true" if truth else "false"
        if kind == "true" and verdict == "FALSE":
            print("BUG: statement %d is true but the program says %s\n   %s" % (number, answer[:160], text))
        elif kind == "false" and verdict == "PROVED":
            print("BUG: statement %d is false but the program says %s\n   %s" % (number, answer[:160], text))
        elif kind == "request" and verdict == "SOLVED":
            check_request(number, answer, text, expected)
        elif kind == "set" and verdict == "SOLVED":
            pieces = read_set(written_answer(answer))
            if pieces is None:
                print("SUSPECT: statement %d, cannot read the written set: %s\n   %s" % (number, answer[-120:], text))
            elif not all(converges_at(expected[1], x) == member(pieces, x) for x in probe_points(pieces, expected[2])):
                print("BUG: statement %d, the written set is wrong: %s\n   %s" % (number, answer[-160:], text))
        tally[(kind, verdict)] = tally.get((kind, verdict), 0) + 1
    if "WARNING" in run.stdout:
        print("SUSPECT: the program discarded a step of its own proof: %s" % [l for l in run.stdout.splitlines() if "WARNING" in l])
    print("seed %d:" % seed, ", ".join("%s/%s=%d" % (k[0], k[1], v) for k, v in sorted(tally.items())))


def written_value(written, x):
    r"""Il valore in x della somma scritta come \frac{A}{B}, con A e B
    polinomi di primo o secondo grado in x scritti da parametric()."""
    m = re.fullmatch(r"\\frac\{(.+)\}\{(.+)\}", written)
    return linear_at(m.group(1), x) / linear_at(m.group(2), x)


def linear_at(text, x):
    """Il valore in x di "x + 3", "x - 2", "5 - x", "-x", "x^{2}", "4 - x^{2}", "7"."""
    text = text.replace("x^{2}", "X")
    value, sign = F(0), 1
    for token in re.findall(r"[+-]|[^\s+-]+", text):
        if token in "+-":
            sign = 1 if token == "+" else -1
            continue
        value += sign * (x if token == "x" else x * x if token == "X" else F(int(token)))
        sign = 1
    return value


def written_answer(answer):
    """La risposta scritta dopo il verdetto: dopo il perché tra parentesi
    del certificato mancante, se c'è, altrimenti dopo i due punti."""
    if "): " in answer:
        return answer.rsplit("): ", 1)[1]
    return answer.split(": ", 1)[1] if ": " in answer else ""


def check_request(number, answer, text, expected):
    """La risposta a una richiesta su una serie senza parametro."""
    _, kind, total = expected
    detail = written_answer(answer)
    if detail.startswith("\\nexists"):
        good = kind == NONE
    elif detail.endswith(" \\notin \\mathbb{R}"):
        good = kind != CONVERGES
    elif detail.endswith(" \\in \\mathbb{R}"):
        good = kind == CONVERGES
    elif detail.endswith(" = +\\infty"):
        good = kind == PLUS
    elif detail.endswith(" = -\\infty"):
        good = kind == MINUS
    else:
        written = read_number(detail.rsplit(" = ", 1)[-1])
        if written is None or total is None:
            if written is None:
                print("SUSPECT: statement %d, cannot read the answer: %s\n   %s" % (number, detail[-80:], text))
            good = kind == CONVERGES
        else:
            exact = math.log(total[1]) if isinstance(total, tuple) else float(total)
            good = kind == CONVERGES and abs(written - exact) < 1e-9 * max(1.0, abs(exact))
    if not good:
        print("BUG: statement %d is solved wrongly: %s (the series %s%s)\n   %s" % (number, answer[-160:], kind,
                                                                                ", sum %s" % value_tex(total) if total is not None else "", text))


if __name__ == "__main__":
    main()
