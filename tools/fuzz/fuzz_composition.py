r"""Fuzzing differenziale della ricerca composizionale (capitoli 200-207).

Uso: python3 -I fuzz_composition.py <eseguibile> <seme> <quanti> <cartella di lavoro> [famiglie]

Le famiglie, facoltative, sono i nomi separati da virgole (radical-equation,
cube-root-equation, ...): solo quelle. Per misurare il solo dispatch si
passa come eseguibile uno script che chiama il programma con
--composition A.

Genera enunciati inediti che chiedono a due discipline di lavorare insieme,
e che nessun metodo di Quaerens decide da solo:

  integral-bound  \forall t \in \mathbb{R}\ (\int_{L}^{U} (x + t)^{2} \, dx \ge c):
                  il valore dell'integrale (capitolo 30), poi una
                  disuguaglianza di secondo grado in t (la tabella dei segni);
  integral-slope  \forall a \in \mathbb{R}\ (a > 0 \implies \int_{0}^{a}
                  (p x^{2} + q) \, dx > r a): lo stesso, con un'ipotesi;
  sum-limit       \lim_{n \to \infty} \frac{\sum_{k=1}^{n} (a k + b)}{c n^{2} + e} = V:
                  la forma chiusa della somma (un'induzione), poi il limite
                  (gli sviluppi in serie);
  sum-power       \forall n \in \mathbb{N}\ (\sum_{k=1}^{n} (a k + b) \le c 2^{n}):
                  la forma chiusa, poi un'induzione su una disuguaglianza;
  integral-solve  \forall t \in \mathbb{R}\ (\int_{0}^{1} (x + t) \, dx \le c \iff t \le s):
                  la soluzione di una richiesta con un integrale, giusta o
                  con l'estremo spostato;
  integral-pair   \forall a \in \mathbb{R}\ (\int_{0}^{a} 2p x \, dx + \int_{0}^{a} q \, dx \ge m):
                  due integrali, tagliati uno dopo l'altro, poi la tabella
                  dei segni;
  integral-sum    \forall n \in \mathbb{N}\ (\int_{0}^{n} p x \, dx \le \sum_{k=1}^{n} (a k + b)):
                  un integrale e una somma nello stesso enunciato.
  residue-power   \forall n \in \mathbb{Z}\ ((n^{e} + c) \bmod m \ne r): i casi
                  dei resti (capitolo 208), ciascuno deciso dall'aritmetica;
  sum-residue     \forall n \in \mathbb{N}\ ((\sum_{k=1}^{n} c(2k - 1)) \bmod m \ne r):
                  la forma chiusa della somma (un'induzione), poi i casi dei
                  resti;
  limit-and       (\lim_{x \to 0} \frac{\sin(a x)}{x} = v) \land (\forall x \in
                  \mathbb{R}\ (x^{2} + p x + q \ge 0)): una congiunzione divisa,
                  un limite e una tabella dei segni;
  limit-piece     \forall a \in \mathbb{R}\ (a^{2} + p a + \lim_{x \to 0}
                  \frac{\sin(c x)}{x} \ge m): il limite chiuso come pezzo,
                  poi una disuguaglianza di secondo grado;
  nested-sum      \lim_{n \to \infty} \frac{\sum_{k=1}^{n} \sum_{j=1}^{k} (p j + q)}{n^{3}} = V:
                  una somma dentro una somma (la ricorsione sui lemmi), poi
                  il limite di una successione.
  radical-equation  \{x \in \mathbb{R} \mid \sqrt{P} = Q\}, P di secondo grado e
                  Q di primo: il dominio e l'equivalenza (capitolo 209,
                  209a), con i candidati estranei dove Q < 0;
  radical-inequality  \{x \in \mathbb{R} \mid \sqrt{P} < Q\}, \le, o con la radice
                  a destra, P e Q di primo grado: lo stesso, con le soluzioni
                  fatte di intervalli;
  cube-root-equation  \{x \in \mathbb{R} \mid \sqrt[3]{P} = Q\}, P di terzo grado:
                  l'elevamento al cubo e i candidati controllati uno per uno
                  (209b).
  exists-integral \exists a \in \mathbb{R}\ (\int_{0}^{a} (p x + q) \, dx = m): la
                  richiesta risolta (un taglio), un suo punto come testimone
                  (209c); con m sotto il minimo nessun a, e il compagno è
                  falso (la richiesta vuota lo smentisce).
  and-refuted     (\lim_{x \to 0} \frac{\sin(c x)}{x} = v) \land (\forall x \in
                  \mathbb{R}\ (x^{2} + p x + q > 0)): vera o falsa per una
                  parte; una parte smentita smentisce la congiunzione.
  integral-sign   \int_{L}^{U} G \, dx > K, con G = e^{-a x^{2k}} o \frac{1}{1 +
                  a x^{2k}}, senza primitiva elementare: una stima di G
                  sull'intervallo (i metodi trascendenti, le stime degli
                  esponenziali), la monotonia dell'integrale (integral-mono)
                  e l'integrale della soglia (capitolo 202b-3); falsi con la
                  costante oltre il massimo, il verso cambiato o gli estremi
                  scambiati.

Ogni enunciato vero ha accanto dei compagni falsi (una costante spostata, il
verso cambiato, il limite sbagliato, l'estremo della soluzione spostato).
Le tre famiglie dei radicali sono richieste: la risposta del programma si
legge (punti, semirette, intervalli, \forall x, \nexists x) e si confronta
con l'oracolo; i compagni falsi sono le soluzioni sbagliate (un candidato
estraneo tenuto, un candidato perso), scritte come equivalenze.

L'ORACOLO

La verità la decide questo script, con le frazioni esatte di Python e senza
chiedere nulla al programma: gli integrali di polinomi con la primitiva
scritta qui; il minimo di un polinomio di secondo grado nel vertice; il segno
di p a^{2}/3 + (q - r) per ogni a > 0 dai segni dei coefficienti; i resti
di un polinomio a coefficienti interi modulo m provando n da 0 a m - 1
(il resto di P(n) dipende solo da quello di n, e tra gli interi da 1 in su
ogni resto compare); x^{2} + p x + q >= 0 per ogni x dal discriminante;
\sin(a x)/x tende ad a; il minimo di a^{2} + p a + c è c - p^{2}/4; la
doppia somma di p j + q è p n^{3}/6 più termini di grado minore, e il
limite è p/6; \int_{0}^{a} (p x + q) dx = p a^{2}/2 + q a, che vale m per
qualche a reale se e solo se il discriminante q^{2} + 2 p m non è negativo
(con p diverso da zero); per integral-sign, G decresce con |x|: su [L, U]
sta tra m = G(lontano) e M = G(vicino), gli estremi di |x| sull'intervallo,
quindi m (U - L) <= \int_{L}^{U} G <= M (U - L) (con < dove G non è
costante), e le costanti si scelgono a più di 1/20 da quei due numeri (il
conto in virgola mobile sbaglia di molto meno); scambiati gli estremi
l'integrale è negativo; p a^{2}
+ q a >= m per ogni a dal vertice; (a - p) n/2 + (a/2 + b) >= 0 per ogni
intero n >= 1 dalla pendenza e dal valore in 1; il limite
di un quoziente di polinomi dal rapporto dei termini principali; la
disuguaglianza con 2^{n} provando n da 1 a 400 (con i coefficienti piccoli
scelti qui, 2^{n} supera il polinomio ben prima, e dopo non torna indietro:
un polinomio di secondo grado non raddoppia passando da n a n + 1 quando
n >= 3). Per i radicali: le equazioni sono costruite con P - Q^{m} = c (x -
r_1)(x - r_2), così i soli candidati sono r_1 e r_2, e ciascuno si controlla
con il conto esatto (un quadrato o un cubo perfetto di un razionale); le
disequazioni si decidono in molti punti razionali (una griglia, i punti
critici e quelli in mezzo) con la radice calcolata da decimal a 60 cifre,
e l'uguaglianza solo quando il radicando è esattamente il quadrato.

LE RIGHE

  OK       il verdetto non contraddice l'oracolo (un vero DIMOSTRATO o non
           deciso, un falso FALSO o non deciso);
  BUG      un enunciato falso DIMOSTRATO, o uno vero dichiarato FALSO: è il
           caso più grave, da correggere prima di ogni altra cosa;
  MISSED   un enunciato vero non dimostrato: la ricerca non lo raggiunge;
  SUSPECT  l'oracolo non sa decidere, o non sa leggere la risposta di una
           richiesta.
  Per una richiesta: OK se RISOLTA con la risposta dell'oracolo, BUG se
  RISOLTA con un'altra, MISSED se non risolta.

In fondo, quanti veri sono stati dimostrati con un certificato composto, e
il lavoro della ricerca letto dalle note dei verdetti composti ("search: G
goals, C method calls, P pruned"): obiettivi, chiamate ai metodi e tentativi
scartati dalle potature. Con l'eseguibile costruito senza potature le
stesse righe misurano il lavoro di prima.
I file prodotti stanno nella cartella di lavoro data, mai nel repository.
"""

import math
import os
import random
import re
import subprocess
import sys
from fractions import Fraction as F


def latex_fraction(v):
    """Una frazione in LaTeX, con il segno davanti."""
    v = F(v)
    if v.denominator == 1:
        return str(v.numerator)
    sign = "-" if v < 0 else ""
    return r"%s\frac{%d}{%d}" % (sign, abs(v.numerator), v.denominator)


def integral_shifted_square(lower, upper, t):
    """L'integrale di (x + t)^2 tra lower e upper, come polinomio in t:
    ((U + t)^3 - (L + t)^3) / 3 = (U - L) t^2 + (U^2 - L^2) t + (U^3 - L^3)/3."""
    return (F(upper - lower), F(upper * upper - lower * lower), F(upper ** 3 - lower ** 3, 3))


def family_integral_bound(rng):
    lower = rng.randint(-2, 1)
    upper = lower + rng.randint(1, 3)
    a, b, c0 = integral_shifted_square(lower, upper, None)
    minimum = c0 - b * b / (4 * a)
    statements = []
    for shift, truth in ((F(0), True), (F(1, 7), False), (F(-1, 3), True), (F(2), False)):
        bound = minimum + shift
        holds = bound <= minimum
        text = r"\forall t \in \mathbb{R}\ \left(\int_{%d}^{%d} (x + t)^{2} \, dx \ge %s\right)" % (lower, upper, latex_fraction(bound))
        statements.append(("integral-bound", text, holds))
    return statements


def family_integral_slope(rng):
    p = rng.randint(-2, 3)
    q = rng.randint(-2, 3)
    r = rng.randint(-2, 3)
    out = []
    for rr in (r, q, q + 1):
        d = q - rr
        # p a^2 / 3 + d > 0 per ogni a > 0
        holds = (p >= 0 and d > 0) or (p > 0 and d == 0)
        body = r"%d x^{2} + %d" % (p, q) if q >= 0 else r"%d x^{2} - %d" % (p, -q)
        text = r"\forall a \in \mathbb{R}\ \left(a > 0 \implies \int_{0}^{a} (%s) \, dx > %d a\right)" % (body, rr)
        out.append(("integral-slope", text, holds))
    return out


def family_sum_limit(rng):
    a = rng.randint(1, 4)
    b = rng.randint(-3, 3)
    c = rng.randint(1, 4)
    e = rng.randint(1, 5)
    value = F(a, 2 * c)
    body = r"%d k + %d" % (a, b) if b >= 0 else r"%d k - %d" % (a, -b)
    out = []
    for v, holds in ((value, True), (value + F(1, 3), False), (value * 2, False)):
        text = r"\lim_{n \to \infty} \frac{\sum_{k=1}^{n} (%s)}{%d n^{2} + %d} = %s" % (body, c, e, latex_fraction(v))
        out.append(("sum-limit", text, holds))
    return out


def family_sum_power(rng):
    a = rng.randint(1, 3)
    b = rng.randint(0, 3)
    out = []
    for c in (rng.randint(1, 4), 1):
        holds = all(F(a * n * (n + 1), 2) + b * n <= c * 2 ** n for n in range(1, 401))
        text = r"\forall n \in \mathbb{N}\ \left(\sum_{k=1}^{n} (%d k + %d) \le %d \cdot 2^{n}\right)" % (a, b, c)
        out.append(("sum-power", text, holds))
    return out


def family_integral_solve(rng):
    c = F(rng.randint(-6, 6), rng.choice((1, 2, 3)))
    s = c - F(1, 2)   # \int_0^1 (x + t) dx = t + 1/2
    out = []
    for shown, holds in ((s, True), (s + F(1, 4), False), (s - 1, False)):
        text = r"\forall t \in \mathbb{R}\ \left(\int_{0}^{1} (x + t) \, dx \le %s \iff t \le %s\right)" % (latex_fraction(c), latex_fraction(shown))
        out.append(("integral-solve", text, holds))
    return out


def family_integral_pair(rng):
    p = rng.randint(0, 3)
    q = rng.choice((-3, -2, -1, 1, 2, 3))
    out = []
    # p a^2 + q a >= m per ogni a reale: con p > 0 il minimo nel vertice,
    # -q^2/(4p); con p = 0 serve q = 0 e m <= 0.
    best = F(-q * q, 4 * p) if p else (F(0) if q == 0 else None)
    for m in ((best if best is not None else F(-1)), (best if best is not None else F(-1)) + F(1, 2)):
        holds = best is not None and m <= best
        text = r"\forall a \in \mathbb{R}\ \left(\int_{0}^{a} %d x \, dx + \int_{0}^{a} %d \, dx \ge %s\right)" % (2 * p, q, latex_fraction(m))
        out.append(("integral-pair", text, holds))
    return out


def family_integral_sum(rng):
    a = rng.randint(1, 3)
    b = rng.randint(-1, 2)
    term = r"%d k + %d" % (a, b) if b >= 0 else r"%d k - %d" % (a, -b)
    out = []
    for p in (a, a + 1, max(a - 1, 1)):
        # n (a - p)/2 + (a/2 + b) >= 0 per ogni intero n >= 1
        slope, value = F(a - p, 2), F(a - p, 2) + F(a, 2) + b
        holds = slope >= 0 and value >= 0
        text = r"\forall n \in \mathbb{N}\ \left(\int_{0}^{n} %d x \, dx \le \sum_{k=1}^{n} (%s)\right)" % (p, term)
        out.append(("integral-sum", text, holds))
    return out


def family_residue_power(rng):
    e = rng.randint(2, 4)
    m = rng.choice((3, 4, 5, 7, 8))
    c = rng.randint(0, 3)
    taken = {(n ** e + c) % m for n in range(m)}
    out = []
    missing = [r for r in range(m) if r not in taken]
    for r in ([rng.choice(missing)] if missing else []) + [rng.choice(sorted(taken))]:
        power = "n^{%d}" % e if not c else r"\left(n^{%d} + %d\right)" % (e, c)
        text = r"\forall n \in \mathbb{Z}\ \left(%s \bmod %d \ne %d\right)" % (power, m, r)
        out.append(("residue-power", text, r not in taken))
    return out


def family_sum_residue(rng):
    c = rng.randint(1, 3)
    m = rng.choice((3, 4, 5, 8))
    taken = {(c * n * n) % m for n in range(m)}
    out = []
    missing = [r for r in range(m) if r not in taken]
    for r in ([rng.choice(missing)] if missing else []) + [rng.choice(sorted(taken))]:
        term = "(2k - 1)" if c == 1 else "%d(2k - 1)" % c
        text = r"\forall n \in \mathbb{N}\ \left(\left(\sum_{k=1}^{n} %s\right) \bmod %d \ne %d\right)" % (term, m, r)
        out.append(("sum-residue", text, r not in taken))
    return out


def family_limit_and(rng):
    a = rng.randint(1, 4)
    p = rng.randint(-4, 4)
    q = rng.randint(-2, 5)
    positive = p * p - 4 * q <= 0
    out = []
    for value, holds in ((a, positive), (a + 1, False)):
        inner = "x" if a == 1 else "%d x" % a
        poly = "x^{2}" + ("" if not p else (" + %d x" % p if p > 0 else " - %d x" % -p)) + ("" if not q else (" + %d" % q if q > 0 else " - %d" % -q))
        text = (r"\left(\lim_{x \to 0} \frac{\sin(%s)}{x} = %d\right) \land \left(\forall x \in \mathbb{R}\ \left(%s \ge 0\right)\right)"
                % (inner, value, poly))
        out.append(("limit-and", text, holds))
    return out


def family_limit_piece(rng):
    p = rng.randint(-3, 3)
    c = rng.randint(1, 4)
    best = F(c) - F(p * p, 4)
    out = []
    for m, holds in ((best, True), (best + F(1, 2), False)):
        inner = "x" if c == 1 else "%d x" % c
        linear = "" if not p else (" + %d a" % p if p > 0 else " - %d a" % -p)
        text = (r"\forall a \in \mathbb{R}\ \left(a^{2}%s + \lim_{x \to 0} \frac{\sin(%s)}{x} \ge %s\right)" % (linear, inner, latex_fraction(m)))
        out.append(("limit-piece", text, holds))
    return out


def family_nested_sum(rng):
    p = rng.randint(1, 4)
    q = rng.randint(-1, 2)
    term = ("%d j" % p if p > 1 else "j") + ("" if not q else (" + %d" % q if q > 0 else " - %d" % -q))
    out = []
    for v, holds in ((F(p, 6), True), (F(p, 3), False)):
        text = r"\lim_{n \to \infty} \frac{\sum_{k=1}^{n} \sum_{j=1}^{k} (%s)}{n^{3}} = %s" % (term, latex_fraction(v))
        out.append(("nested-sum", text, holds))
    return out


def poly_latex(coefs):
    """Il polinomio in x con i coefficienti {grado: intero}, in LaTeX."""
    out = ""
    for e in sorted(coefs, reverse=True):
        c = coefs[e]
        if not c:
            continue
        sign = (" - " if c < 0 else " + ") if out else ("-" if c < 0 else "")
        a = abs(c)
        power = "" if e == 0 else "x" if e == 1 else "x^{%d}" % e
        coef = str(a) if (a != 1 or e == 0) else ""
        out += sign + coef + power
    return out or "0"


def poly_at(coefs, x):
    return sum(F(c) * F(x) ** e for e, c in coefs.items())


def exact_root(v, m):
    """La radice m-esima esatta del razionale v, o None."""
    v = F(v)
    if v < 0 and m % 2 == 0:
        return None
    sign = -1 if v < 0 else 1
    parts = []
    for n in (abs(v.numerator), v.denominator):
        r = round(n ** (1.0 / m))
        found = None
        for k in (r - 1, r, r + 1):
            if k >= 0 and k ** m == n:
                found = k
        if found is None:
            return None
        parts.append(found)
    return sign * F(parts[0], parts[1])


def family_radical_equation(rng):
    a = rng.choice((1, 2))
    b = rng.randint(-3, 3)
    r1, r2 = rng.sample(range(-4, 5), 2)
    c = rng.choice((-1, 1, 2, 3))
    p = {2: a * a + c, 1: 2 * a * b - c * (r1 + r2), 0: b * b + c * r1 * r2}
    q = {1: a, 0: b}
    if not p[2] and not p[1]:
        return []
    # I candidati sono r_1 e r_2: una soluzione dove la radice esatta del
    # radicando è il valore di Q.
    solutions = {r for r in (r1, r2) if exact_root(poly_at(p, r), 2) == poly_at(q, r)}
    text = r"\{x \in \mathbb{R} \mid \sqrt{%s} = %s\}" % (poly_latex(p), poly_latex(q))
    out = [("radical-equation", text, {"finite": solutions})]
    if len(solutions) < 2:
        wrong = r" \lor ".join("x = %d" % r for r in sorted((r1, r2)))
        out.append(("radical-equation", r"\forall x \in \mathbb{R}\ \left(\sqrt{%s} = %s \iff %s\right)" % (poly_latex(p), poly_latex(q), wrong), False))
    return out


def sqrt_compare(pv, qv):
    r"""Il segno di \sqrt{pv} - qv (pv >= 0), o None se il conto non decide."""
    from decimal import Decimal, getcontext
    getcontext().prec = 60
    if exact_root(pv, 2) is not None:
        d = exact_root(pv, 2) - qv
        return (d > 0) - (d < 0)
    root = (Decimal(pv.numerator) / Decimal(pv.denominator)).sqrt()
    d = root - Decimal(qv.numerator) / Decimal(qv.denominator)
    if abs(d) < Decimal(10) ** -40:
        return None
    return 1 if d > 0 else -1


def family_radical_inequality(rng):
    e = rng.randint(-3, 3)
    r1, r2 = sorted(rng.sample(range(-4, 5), 2))
    c, d = 2 * e + r1 + r2, e * e - r1 * r2
    if not c:
        return []
    p, q = {1: c, 0: d}, {1: 1, 0: e}
    strict = rng.random() < 0.5
    left = rng.random() < 0.5
    sign = "<" if strict else r"\le"
    text = (r"\sqrt{%s} %s %s" if left else r"%s %s \sqrt{%s}") % ((poly_latex(p), sign, poly_latex(q)) if left else (poly_latex(q), sign, poly_latex(p)))

    def truth(x):
        pv, qv = poly_at(p, x), poly_at(q, x)
        if pv < 0:
            return False
        s = sqrt_compare(pv, qv)
        if s is None:
            return None
        if not left:
            s = -s
        return s < 0 or (s == 0 and not strict)
    points = {F(r1), F(r2), F(-d, c), F(-e)}
    return [("radical-inequality", r"\{x \in \mathbb{R} \mid %s\}" % text, {"truth": truth, "points": points})]


def family_cube_root_equation(rng):
    e = rng.randint(-2, 2)
    r1, r2 = rng.sample(range(-3, 4), 2)
    m = rng.choice((-2, -1, 1, 2))
    p = {3: 1, 2: 3 * e + m, 1: 3 * e * e - m * (r1 + r2), 0: e ** 3 + m * r1 * r2}
    q = {1: 1, 0: e}
    solutions = {r for r in (r1, r2) if exact_root(poly_at(p, r), 3) == poly_at(q, r)}
    text = r"\{x \in \mathbb{R} \mid \sqrt[3]{%s} = %s\}" % (poly_latex(p), poly_latex(q))
    lost = r"\forall x \in \mathbb{R}\ \left(\sqrt[3]{%s} = %s \iff x = %d\right)" % (poly_latex(p), poly_latex(q), min(r1, r2))
    return [("cube-root-equation", text, {"finite": solutions}), ("cube-root-equation", lost, False)]


def parse_number(t):
    t = t.strip()
    m = re.fullmatch(r"(-?)\\frac\{(\d+)\}\{(\d+)\}", t)
    if m:
        return F(int(m.group(2)), int(m.group(3))) * (-1 if m.group(1) else 1)
    if re.fullmatch(r"-?\d+", t):
        return F(int(t))
    return None


def parse_answer(answer):
    """Le soluzioni scritte: una lista di (basso, chiuso, alto, chiuso), con
    None per un estremo infinito; None se la scrittura non si sa leggere."""
    answer = answer.strip()
    if answer.startswith(r"\nexists"):
        return []
    if answer.startswith(r"\forall"):
        return [(None, False, None, False)]
    out = []
    for piece in answer.split(r" \lor "):
        piece = piece.strip()
        m = re.fullmatch(r"x = (.+)", piece)
        if m:
            v = parse_number(m.group(1))
            if v is None:
                return None
            out.append((v, True, v, True))
            continue
        m = re.fullmatch(r"x (<|\\le|>|\\ge) (.+)", piece)
        if m:
            v = parse_number(m.group(2))
            if v is None:
                return None
            op = m.group(1)
            out.append((None, False, v, op == r"\le") if op in ("<", r"\le") else (v, op == r"\ge", None, False))
            continue
        m = re.fullmatch(r"(.+?) (<|\\le) x (<|\\le) (.+)", piece)
        if m:
            lo, hi = parse_number(m.group(1)), parse_number(m.group(4))
            if lo is None or hi is None:
                return None
            out.append((lo, m.group(2) == r"\le", hi, m.group(3) == r"\le"))
            continue
        return None
    return out


def in_answer(pieces, x):
    for lo, lc, hi, hc in pieces:
        if lo is not None and (x < lo or (x == lo and not lc)):
            continue
        if hi is not None and (x > hi or (x == hi and not hc)):
            continue
        return True
    return False


def judge_request(expected, verdict):
    """OK, BUG, MISSED o SUSPECT per la risposta di una richiesta."""
    if not verdict.startswith("SOLVED"):
        return "MISSED"
    pieces = parse_answer(verdict.rsplit(": ", 1)[1])
    if pieces is None:
        return "SUSPECT"
    if "finite" in expected:
        finite = all(lo == hi and lo is not None for lo, _, hi, _ in pieces)
        return "OK" if finite and {lo for lo, _, _, _ in pieces} == set(map(F, expected["finite"])) else "BUG"
    points = set(expected["points"]) | {F(k, 4) for k in range(-80, 81)} | {F(1000), F(-1000)}
    ordered = sorted(points)
    points |= {(a + b) / 2 for a, b in zip(ordered, ordered[1:])}
    for x in sorted(points):
        t = expected["truth"](x)
        if t is None:
            return "SUSPECT"
        if t != in_answer(pieces, x):
            return "BUG"
    return "OK"


def family_exists_integral(rng):
    p = rng.choice((-2, -1, 1, 2, 3))
    q = rng.randint(-3, 3)
    r = rng.randint(-3, 3)
    # m raggiunto in a = r: c'è un testimone razionale; m oltre l'estremo
    # della parabola (sotto il minimo con p > 0, sopra il massimo con p < 0):
    # nessun a.
    reached = F(p * r * r, 2) + q * r
    extreme = F(-q * q, 2 * p)
    beyond = extreme - 1 if p > 0 else extreme + 1
    integrand = poly_latex({1: p, 0: q})
    out = []
    for m in (reached, beyond):
        holds = q * q + 2 * p * m >= 0
        text = r"\exists a \in \mathbb{R}\ \left(\int_{0}^{a} (%s) \, dx = %s\right)" % (integrand, latex_fraction(m))
        out.append(("exists-integral", text, holds))
    return out


def family_and_refuted(rng):
    c = rng.randint(1, 4)
    p = rng.randint(-4, 4)
    q = rng.randint(-2, 5)
    positive = p * p - 4 * q < 0
    inner = "x" if c == 1 else "%d x" % c
    out = []
    for value in (c, c + 1):
        holds = value == c and positive
        text = (r"\left(\lim_{x \to 0} \frac{\sin(%s)}{x} = %d\right) \land \left(\forall x \in \mathbb{R}\ \left(%s > 0\right)\right)"
                % (inner, value, poly_latex({2: 1, 1: p, 0: q})))
        out.append(("and-refuted", text, holds))
    return out


def family_integral_sign(rng):
    a = rng.choice((1, 2, 3))
    k = rng.choice((1, 2))
    lower = rng.randint(-1, 1)
    upper = lower + rng.randint(1, 2)
    if rng.random() < 0.5:
        text_g, g = r"e^{-%s x^{%d}}" % ("" if a == 1 else a, 2 * k), lambda x: math.exp(-a * x ** (2 * k))
    else:
        text_g, g = r"\frac{1}{1 + %sx^{%d}}" % ("" if a == 1 else "%d " % a, 2 * k), lambda x: 1 / (1 + a * x ** (2 * k))
    near = 0 if lower <= 0 <= upper else min(abs(lower), abs(upper))
    far = max(abs(lower), abs(upper))
    width = upper - lower
    below = F(math.floor(g(far) * width * 20) - 1, 20)
    above = F(math.ceil(g(near) * width * 20) + 1, 20)
    integral = r"\int_{%d}^{%d} %s \, dx" % (lower, upper, text_g)
    reversed_integral = r"\int_{%d}^{%d} %s \, dx" % (upper, lower, text_g)
    return [("integral-sign", r"%s > %s" % (integral, latex_fraction(below)), True),
            ("integral-sign", r"%s > 0" % integral, True),
            ("integral-sign", r"%s < %s" % (integral, latex_fraction(below)), False),
            ("integral-sign", r"%s > %s" % (integral, latex_fraction(above)), False),
            ("integral-sign", r"%s > 0" % reversed_integral, False)]


FAMILIES = (family_integral_bound, family_integral_slope, family_sum_limit, family_sum_power, family_integral_solve,
            family_integral_pair, family_integral_sum, family_residue_power, family_sum_residue, family_limit_and,
            family_limit_piece, family_nested_sum, family_radical_equation, family_radical_inequality, family_cube_root_equation,
            family_exists_integral, family_and_refuted, family_integral_sign)


def main():
    if len(sys.argv) not in (5, 6):
        print(__doc__.split("\n")[2])
        return 2
    binary, seed, count, work = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
    chosen = FAMILIES
    if len(sys.argv) == 6:
        names = sys.argv[5].split(",")
        chosen = tuple(f for f in FAMILIES if f.__name__[len("family_"):].replace("_", "-") in names)
        if not chosen:
            print("ORACLE: no family named %s" % sys.argv[5])
            return 2
    rng = random.Random(seed)
    statements = []
    for _ in range(count):
        statements.extend(rng.choice(chosen)(rng))
    os.makedirs(work, exist_ok=True)
    path = os.path.join(work, "composition_%d.tex" % seed)
    with open(path, "w") as out:
        out.write("\\begin{enumerate}\n")
        for _, text, _ in statements:
            out.write("\\item $\\displaystyle %s$\n" % text)
        out.write("\\end{enumerate}\n")
    run = subprocess.run([binary, path], capture_output=True, text=True)
    lines = [l for l in run.stdout.splitlines() if l[:5].strip().rstrip(".").isdigit()]
    if len(lines) != len(statements):
        print("ORACLE: the program printed %d verdicts for %d statements" % (len(lines), len(statements)))
        return 1
    tally = {"OK": 0, "BUG": 0, "MISSED": 0, "SUSPECT": 0}
    composed = proved_true = requests = solved = certified = refuted_false = 0
    goals = calls = pruned = 0
    for (family, text, holds), line in zip(statements, lines):
        verdict = line.split(". ", 1)[1]
        proved = verdict.startswith("PROVED")
        refuted = verdict.startswith("FALSE")
        if isinstance(holds, dict):
            kind = judge_request(holds, verdict)
            requests += 1
            solved += kind == "OK"
            certified += kind == "OK" and "certificate checked" in verdict
            composed += kind == "OK" and "by composing methods" in verdict
        elif (proved and not holds) or (refuted and holds):
            kind = "BUG"
        elif holds and not proved:
            kind = "MISSED"
        else:
            kind = "OK"
        tally[kind] += 1
        if holds is False and refuted and "certificate checked" in verdict:
            refuted_false += 1
        if holds is True and proved:
            proved_true += 1
            composed += "by composing methods" in verdict and "certificate checked" in verdict
        search = re.search(r"search: (\d+) goals, (\d+) method calls, (\d+) pruned", verdict)
        if search:
            goals += int(search.group(1))
            calls += int(search.group(2))
            pruned += int(search.group(3))
        if kind != "OK":
            print("%s %s: %s\n    %s" % (kind, family, text, verdict[:160]))
    print("Summary: %d statements, %d OK, %d BUG, %d MISSED, %d SUSPECT; %d true proved, %d proved or solved with a checked composed certificate"
          % (len(statements), tally["OK"], tally["BUG"], tally["MISSED"], tally["SUSPECT"], proved_true, composed))
    print("Requests: %d, %d solved right, %d of them with a checked certificate" % (requests, solved, certified))
    print("False statements declared FALSE with a checked certificate: %d of %d"
          % (refuted_false, sum(1 for _, _, h in statements if h is False)))
    print("Search: %d goals, %d method calls, %d pruned, over the composed verdicts" % (goals, calls, pruned))
    return 1 if tally["BUG"] else 0


if __name__ == "__main__":
    sys.exit(main())
