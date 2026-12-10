r"""Banco di prova delle configurazioni della ricerca (piano Symbolic Proof Planning).

Uso:
  python3 -I fuzz_planning.py generate dev <seme> <quanti> <cartella>
  python3 -I fuzz_planning.py generate deep <seme> <quanti> <cartella>
  python3 -I fuzz_planning.py generate eval <cartella>
  python3 -I fuzz_planning.py run <eseguibile> <A|B|C|D> <cartella del corpus> <cartella dei risultati> <checker> [<budget>]
  python3 -I fuzz_planning.py compare <risultati di riferimento> <risultati nuovi>

A CHE COSA SERVE

Il documento di architettura (sezione 8) chiede di confrontare quattro
configurazioni dello stesso motore su problemi inediti: A, il solo dispatch;
B, la ricerca composizionale dei capitoli 200-209; C, la ricerca AND-OR; D, la
pianificazione. Questo script fa due cose:

  generate  scrive un corpus: un file .tex con un \item per enunciato, nella
            notazione formale di INSTRUCTION.md, e accanto oracle.json con la
            verità di ogni voce stabilita qui, e MANIFEST con l'impronta
            SHA-256 dei due file;
  run       lancia il programma sul corpus con --composition, --certificates
            e --search-measures (capitolo 211 di main.c), e con
            --composition-work <budget> se il budget è dato (200a-1: lo
            stesso budget in unità di lavoro per B e per C, per confrontarle
            a parità di lavoro); confronta ogni
            verdetto con l'oracolo, ricontrolla ogni certificato con il
            checker compilato da solo (cc -o checker quaerens/checker.c), e scrive
            results.json con le misure voce per voce e i totali;
  compare   mette fianco a fianco due results.json (di solito B, il
            riferimento, e la configurazione nuova).

SVILUPPO E VALUTAZIONE, SEPARATI

Le famiglie di sviluppo e quelle di valutazione sono diverse (DEV_FAMILIES,
EVAL_FAMILIES), e così i semi. Il corpus di valutazione è congelato: si genera
con il seme EVAL_SEED e il numero EVAL_COUNT, e la sua impronta è scritta qui
(EVAL_SHA256). Se il generatore cambia e il corpus di valutazione non è più
quello, generate eval si rifiuta; run si rifiuta su un corpus il cui MANIFEST
non corrisponde ai file. Chi sviluppa le regole nuove usa solo il corpus di
sviluppo e i test; il corpus di valutazione si misura, non si guarda.

IL CORPUS PROFONDO

Le famiglie di DEEP_FAMILIES (generate deep, con un seme di sviluppo) chiedono
tre o più passi di composizione: tre integrali in una somma, tre limiti in una
congiunzione, due parti dello stesso enunciato con un'ipotesi in più. Servono
a misurare ciò che i giri fissi della configurazione B non raggiungono e la
ricerca AND-OR di C sì; non toccano né il corpus di sviluppo né quello di
valutazione, che restano quelli congelati.

LE CATEGORIE

  single  una sola teoria: tabella dei segni, integrali, limiti, spettri;
  multi   più discipline nello stesso enunciato: un integrale in una
          disuguaglianza con un parametro, una somma in un limite, due limiti;
  solve   richieste \{x \in \mathbb{R} \mid C\}, con la risposta letta e
          confrontata con quella dell'oracolo;
  vc      condizioni di verifica di Quaerens CS, scritte come le scrive il
          capitolo C7 (\forall i, n, s \in \mathbb{Z}\ (H \implies C));
  deep    più di due passi di composizione (il corpus profondo);
e trasversale a tutte la verità: le voci false (i controesempi) sono contate
anche a parte, perché il loro esito giusto è FALSE.

L'ORACOLO

La verità si stabilisce qui, con le frazioni esatte di Python, senza
chiedere nulla al programma: il minimo di un polinomio di secondo grado nel
vertice, e di x^4 + p x^2 + q in 0 o in x^2 = -p/2; gli integrali di
polinomi con la primitiva; il limite di un quoziente di polinomi dal rapporto
dei termini principali; \sin(a x)/x tende ad a; gli autovalori di
[[a, b], [b, a]] sono a - b e a + b, e il raggio spettrale di [[0, b], [b, 0]]
è |b|; le richieste hanno radici razionali scelte prima di scrivere il
polinomio; le condizioni di verifica sono vere per costruzione (identità tra
polinomi, sviluppate qui con un piccolo anello di polinomi) e le false hanno
un controesempio intero trovato qui provando un riquadro di valori.

LE RIGHE DI run

  BUG      un enunciato falso PROVED, uno vero FALSE, una richiesta SOLVED
           con una risposta diversa da quella dell'oracolo: un falso
           verdetto, il caso più grave;
  REJECTED un certificato che il checker compilato da solo non accetta;
  SUSPECT  una risposta che lo script non sa leggere.
I risultati restano nella cartella data, mai nel repository.
"""

import hashlib
import json
import os
import random
import re
import subprocess
import sys
import time
from fractions import Fraction as F

EVAL_SEED = 90001
EVAL_COUNT = 64
EVAL_SHA256 = "104f4a912bc3805261e491ddf7b1b7ac42129eef32c135c6b1a08ed41aa5881e"


def frac(v):
    """Una frazione in LaTeX, con il segno davanti."""
    v = F(v)
    if v.denominator == 1:
        return str(v.numerator)
    return r"%s\frac{%d}{%d}" % ("-" if v < 0 else "", abs(v.numerator), v.denominator)


def poly(coefs, x="x"):
    """Il polinomio {grado: coefficiente} in LaTeX, dal grado più alto."""
    out = ""
    for e in sorted(coefs, reverse=True):
        c = F(coefs[e])
        if c == 0:
            continue
        body = ("" if abs(c) == 1 and e else frac(abs(c)) + (" " if e else "")) + (x if e == 1 else "%s^{%d}" % (x, e) if e else "")
        out += ("-" if c < 0 else "") + body if not out else (" - " if c < 0 else " + ") + body
    return out or "0"


# ---------------------------------------------------------------------------
# Un piccolo anello di polinomi a coefficienti interi in più lettere, per le
# condizioni di verifica: un polinomio è un dizionario {monomio: coefficiente},
# un monomio una tupla ordinata di (lettera, esponente).

def p_const(c):
    return {(): c} if c else {}


def p_var(v):
    return {((v, 1),): 1}


def p_add(a, b):
    out = dict(a)
    for m, c in b.items():
        out[m] = out.get(m, 0) + c
        if not out[m]:
            del out[m]
    return out


def p_mul(a, b):
    out = {}
    for m1, c1 in a.items():
        for m2, c2 in b.items():
            powers = dict(m1)
            for v, e in m2:
                powers[v] = powers.get(v, 0) + e
            m = tuple(sorted(powers.items()))
            out[m] = out.get(m, 0) + c1 * c2
            if not out[m]:
                del out[m]
    return out


def p_eval(a, values):
    total = 0
    for m, c in a.items():
        term = c
        for v, e in m:
            term *= values[v] ** e
        total += term
    return total


def vc_counterexample(letters, hypotheses, conclusion, box=6):
    """Un assegnamento intero in [-box, box] che rende vere le ipotesi e falsa
    la conclusione, o None. hypotheses e conclusion sono funzioni dei valori."""
    def walk(i, values):
        if i == len(letters):
            if all(h(values) for h in hypotheses) and not conclusion(values):
                return dict(values)
            return None
        for v in range(-box, box + 1):
            values[letters[i]] = v
            found = walk(i + 1, values)
            if found:
                return found
        return None
    return walk(0, {})


# ---------------------------------------------------------------------------
# Le famiglie. Ognuna ritorna una lista di (categoria, famiglia, testo, attesa):
# attesa è True o False per un enunciato, un dizionario per una richiesta.

def fam_poly_positivity(rng):
    p, q = rng.randint(-6, 6), rng.randint(-4, 9)
    out = []
    for qq in (q, q - rng.randint(1, 4)):
        holds = p * p - 4 * qq < 0
        out.append(("single", "poly-positivity", r"\forall x \in \mathbb{R}\ \left(%s > 0\right)" % poly({2: 1, 1: p, 0: qq}), holds))
    return out


def fam_integral_value(rng):
    a = rng.randint(-2, 1)
    b = a + rng.randint(1, 3)
    p, q, r = rng.randint(-3, 3), rng.randint(-3, 3), rng.randint(-3, 3)
    value = F(p, 3) * (b ** 3 - a ** 3) + F(q, 2) * (b * b - a * a) + r * (b - a)
    out = []
    for v, holds in ((value, True), (value + F(1, 2), False)):
        text = r"\int_{%d}^{%d} \left(%s\right) \, dx = %s" % (a, b, poly({2: p, 1: q, 0: r}), frac(v))
        out.append(("single", "integral-value", text, holds))
    return out


def fam_integral_bound(rng):
    lower = rng.randint(-2, 1)
    upper = lower + rng.randint(1, 3)
    a, b, c0 = F(upper - lower), F(upper * upper - lower * lower), F(upper ** 3 - lower ** 3, 3)
    minimum = c0 - b * b / (4 * a)
    out = []
    for shift in (F(0), F(1, 5)):
        text = r"\forall t \in \mathbb{R}\ \left(\int_{%d}^{%d} (x + t)^{2} \, dx \ge %s\right)" % (lower, upper, frac(minimum + shift))
        out.append(("multi", "integral-bound", text, shift <= 0))
    return out


def fam_sum_limit(rng):
    a, b, c, e = rng.randint(1, 4), rng.randint(-3, 3), rng.randint(1, 4), rng.randint(1, 5)
    value = F(a, 2 * c)
    body = poly({1: a, 0: b}, "k")
    return [("multi", "sum-limit", r"\lim_{n \to \infty} \frac{\sum_{k=1}^{n} (%s)}{%d n^{2} + %d} = %s" % (body, c, e, frac(v)), holds)
            for v, holds in ((value, True), (value + F(1, 3), False))]


def fam_abs_request(rng):
    a, b = F(rng.randint(-6, 6), rng.choice((1, 2))), F(rng.randint(1, 5))
    text = r"\{x \in \mathbb{R} \mid \left|%s\right| < %s\}" % (poly({1: 1, 0: -a}), frac(b))
    return [("solve", "abs-request", text, {"pieces": [(a - b, False, a + b, False)]})]


def fam_radical_equation(rng):
    # \sqrt{x + c} = x + d con le radici scelte: x + c = (x + d)^2 in r1, r2.
    r1, r2 = rng.randint(-4, 4), rng.randint(-4, 4)
    # (x + d)^2 - (x + c) = (x - r1)(x - r2) richiede 2d - 1 = -(r1 + r2) e d^2 - c = r1 r2;
    # r2 si sposta di uno perché d sia intero.
    if (1 - r1 - r2) % 2:
        r2 += 1
    d = F(1 - r1 - r2, 2)
    c = d * d - r1 * r2
    solutions = {r for r in (r1, r2) if r + d >= 0 and r + c >= 0}
    text = r"\{x \in \mathbb{R} \mid \sqrt{%s} = %s\}" % (poly({1: 1, 0: c}), poly({1: 1, 0: d}))
    return [("solve", "radical-equation", text, {"finite": sorted(solutions)})]


def fam_sum_loop_vc(rng):
    a = rng.randint(1, 3)
    # Il ciclo s := s + a i; i := i + 1 con l'invariante 2 s = a i (i - 1).
    inv = r"2s = %si(i - 1)" % ("" if a == 1 else str(a))
    good = r"2(s + %si) = %s(i + 1)(i + 1 - 1)" % ("" if a == 1 else "%d" % a, "" if a == 1 else str(a))
    bad = r"2(s + %si) = %s(i + 1)(i + 1)" % ("" if a == 1 else "%d" % a, "" if a == 1 else str(a))
    out = []
    for conclusion, holds in ((good, True), (bad, False)):
        text = r"\forall i, n, s \in \mathbb{Z}\ (%s \land i \le n \land i < n \implies %s)" % (inv, conclusion)
        out.append(("vc", "sum-loop-vc", text, holds))
    return out


def fam_spectrum_symmetric(rng):
    a, b = F(rng.randint(-3, 3)), F(rng.randint(1, 3), rng.choice((1, 2)))
    text = r"\operatorname{Spec}_{\mathbb{R}}(\begin{pmatrix}%s&%s\\%s&%s\end{pmatrix})" % (frac(a), frac(b), frac(b), frac(a))
    return [("single", "spectrum-symmetric", text, {"eigenvalues": sorted({a - b, a + b})})]


def fam_quartic_positivity(rng):
    p, q = rng.randint(-6, 4), rng.randint(-3, 10)
    minimum = F(q) if p >= 0 else q - F(p * p, 4)
    out = []
    for m in (minimum, minimum + F(1, 2)):
        text = r"\forall x \in \mathbb{R}\ \left(%s \ge %s\right)" % (poly({4: 1, 2: p, 0: q}), frac(m))
        out.append(("single", "quartic-positivity", text, m <= minimum))
    return out


def fam_integral_cubic_value(rng):
    a = rng.randint(-2, 1)
    b = a + rng.randint(1, 2)
    p, q = rng.randint(-3, 3), rng.randint(-2, 2)
    value = F(b ** 4 - a ** 4, 4) + F(p, 2) * (b * b - a * a) + q * (b - a)
    return [("single", "integral-cubic-value", r"\int_{%d}^{%d} \left(%s\right) \, dx = %s" % (a, b, poly({3: 1, 1: p, 0: q}), frac(v)), holds)
            for v, holds in ((value, True), (value - 1, False))]


def fam_rational_limit(rng):
    a, b, c, d = rng.randint(1, 5), rng.randint(-4, 4), rng.randint(1, 5), rng.randint(1, 4)
    value = F(a, c)
    return [("single", "rational-limit", r"\lim_{n \to \infty} \frac{%s}{%s} = %s" % (poly({2: a, 0: b}, "n"), poly({2: c, 1: d}, "n"), frac(v)), holds)
            for v, holds in ((value, True), (value + 1, False))]


def fam_spectral_radius(rng):
    b = F(rng.randint(1, 7), rng.choice((2, 4)))
    out = []
    for c in (abs(b) + F(1, 4), abs(b)):
        text = r"\operatorname{SpectralRadius}(\begin{pmatrix}0&%s\\%s&0\end{pmatrix}) < %s" % (frac(b), frac(b), frac(c))
        out.append(("single", "spectral-radius", text, abs(b) < c))
    return out


def fam_integral_hypothesis(rng):
    p = rng.randint(-3, 3)
    integrand = poly({2: 3, 0: p})
    rhs = "%d a" % p if p not in (0, 1, -1) else {0: "0", 1: "a", -1: "-a"}[p]
    out = [("multi", "integral-hypothesis", r"\forall a \in \mathbb{R}\ \left(a \ge 0 \implies \int_{0}^{a} \left(%s\right) \, dx \ge %s\right)" % (integrand, rhs), True),
           ("multi", "integral-hypothesis", r"\forall a \in \mathbb{R}\ \left(\int_{0}^{a} \left(%s\right) \, dx \ge %s\right)" % (integrand, rhs), False)]
    return out


def fam_sum_square_bound(rng):
    c = rng.randint(-3, 2)
    # \sum_{k=1}^{n} (2k + c) = n^2 + (1 + c) n >= n^2 per ogni n >= 1 sse c >= -1.
    return [("multi", "sum-square-bound", r"\forall n \in \mathbb{N}\ \left(\sum_{k=1}^{n} (%s) \ge n^{2}\right)" % poly({1: 2, 0: c}, "k"), c >= -1)]


def fam_two_limits(rng):
    a, b = rng.randint(1, 5), rng.randint(1, 5)
    ax = "x" if a == 1 else "%d x" % a
    bx = "x" if b == 1 else "%d x" % b
    return [("multi", "two-limits", r"\lim_{x \to 0} \frac{\sin(%s)}{x} + \lim_{x \to 0} \frac{\sin(%s)}{x} = %d" % (ax, bx, v), holds)
            for v, holds in ((a + b, True), (a + b + 1, False))]


def fam_integral_limit(rng):
    p, q = rng.randint(1, 4), rng.randint(-3, 3)
    value = F(p, 2)
    return [("multi", "integral-limit", r"\lim_{n \to \infty} \frac{\int_{0}^{n} \left(%s\right) \, dx}{n^{2}} = %s" % (poly({1: p, 0: q}), frac(v)), holds)
            for v, holds in ((value, True), (value * 2, False))]


def fam_integral_request(rng):
    s = F(rng.randint(-4, 3), rng.choice((1, 2)))
    r1, r2 = s, -1 - s
    # t^2 + t + 1/3 - m = (t - r1)(t - r2), con r1 + r2 = -1: m = 1/3 - r1 r2.
    m = F(1, 3) - r1 * r2
    lo, hi = min(r1, r2), max(r1, r2)
    text = r"\{t \in \mathbb{R} \mid \int_{0}^{1} (x + t)^{2} \, dx \le %s\}" % frac(m)
    pieces = [(lo, True, hi, True)] if lo < hi else [(lo, True, lo, True)]
    return [("solve", "integral-request", text, {"pieces": pieces, "letter": "t"})]


def fam_quadratic_request(rng):
    r1, r2 = sorted((F(rng.randint(-5, 5)), F(rng.randint(-5, 5), rng.choice((1, 2)))))
    coefs = {2: 1, 1: -(r1 + r2), 0: r1 * r2}
    text = r"\{x \in \mathbb{R} \mid %s > 0\}" % poly(coefs)
    pieces = [(None, False, r1, False), (r2, False, None, False)] if r1 < r2 else [(None, False, r1, False), (r1, False, None, False)]
    return [("solve", "quadratic-request", text, {"pieces": pieces})]


def fam_mod_vc(rng):
    m = rng.randint(2, 6)
    r = rng.randint(0, m - 1)
    out = []
    for step, holds in ((m, True), (m + 1, False)):
        text = r"\forall x \in \mathbb{Z}\ (x \bmod %d = %d \implies (x + %d) \bmod %d = %d)" % (m, r, step, m, r)
        out.append(("vc", "mod-vc", text, holds))
    return out


def fam_square_loop_vc(rng):
    c = rng.randint(1, 3)
    # Invariante s = i^2: s := s + 2i + 1; i := i + 1 la conserva; con 2i + c, c != 1, no.
    i = p_var("i")
    out = []
    for cc in (1, c + 1):
        # La verità: con s = i^2 al posto di s, i due membri sono lo stesso
        # polinomio in i (un'identità); altrimenti serve un controesempio.
        lhs = p_add(p_add(p_mul(i, i), p_mul(p_const(2), i)), p_const(cc))
        rhs = p_mul(p_add(i, p_const(1)), p_add(i, p_const(1)))
        holds = p_add(lhs, p_mul(p_const(-1), rhs)) == {}
        found = vc_counterexample(["i", "s", "n"], [lambda v: v["s"] == v["i"] ** 2, lambda v: v["i"] < v["n"]],
                                  lambda v, cc=cc: v["s"] + 2 * v["i"] + cc == (v["i"] + 1) ** 2)
        if holds == (found is not None):
            raise SystemExit("ORACLE: the identity and the search disagree on a square-loop condition")
        text = r"\forall i, n, s \in \mathbb{Z}\ (s = i^{2} \land i < n \implies s + 2i + %d = (i + 1)^{2})" % cc
        out.append(("vc", "square-loop-vc", text, holds))
    return out


def fam_measure_vc(rng):
    c = rng.randint(-1, 3)
    text = r"\forall i, n \in \mathbb{Z}\ (i < n \implies n - (i + %d) < n - i)" % c if c >= 0 else r"\forall i, n \in \mathbb{Z}\ (i < n \implies n - (i - %d) < n - i)" % -c
    return [("vc", "measure-vc", text, c > 0)]


def fam_exists_quadratic(rng):
    p, q = rng.randint(-5, 5), rng.randint(-3, 8)
    holds = p * p - 4 * q > 0
    return [("single", "exists-quadratic", r"\exists x \in \mathbb{R}\ \left(%s < 0\right)" % poly({2: 1, 1: p, 0: q}), holds)]


def fam_three_integrals(rng):
    """Tre integrali chiusi di monomi in una somma: tre tagli di fila."""
    parts, value = [], F(0)
    for _ in range(3):
        a = rng.randint(-1, 1)
        b = a + rng.randint(1, 2)
        k, c = rng.randint(0, 3), rng.randint(1, 3)
        parts.append(r"\int_{%d}^{%d} %s \, dx" % (a, b, poly({k: c})))
        value += F(c, k + 1) * (F(b) ** (k + 1) - F(a) ** (k + 1))
    return [("deep", "three-integrals", r"%s = %s" % (" + ".join(parts), frac(v)), holds)
            for v, holds in ((value, True), (value + F(1, 2), False))]


def fam_parametric_integrals(rng):
    """Per ogni a, tre integrali da 0 ad a: l'identità con la somma delle
    primitive; la falsa ha un coefficiente cambiato."""
    parts, total = [], {}
    for _ in range(3):
        k, c = rng.randint(0, 2), rng.randint(1, 3)
        parts.append(r"\int_{0}^{a} %s \, dx" % poly({k: c}))
        total[k + 1] = total.get(k + 1, F(0)) + F(c, k + 1)
    wrong = dict(total)
    wrong[max(wrong)] += 1
    return [("deep", "parametric-integrals", r"\forall a \in \mathbb{R}\ \left(%s = %s\right)" % (" + ".join(parts), poly(t, "a")), holds)
            for t, holds in ((total, True), (wrong, False))]


def fam_three_limits(rng):
    """Tre limiti di successioni con una somma, in una congiunzione di tre
    parti: (a k + b) sommato fino a n, diviso c n^2 + e, tende ad a / (2 c);
    la falsa ha un valore sbagliato in una parte."""
    right, wrong, broken = [], [], rng.randint(0, 2)
    for i in range(3):
        a, b, c, e = rng.randint(1, 3), rng.randint(-2, 2), rng.randint(1, 3), rng.randint(1, 4)
        limit = r"\lim_{n \to \infty} \frac{\sum_{k=1}^{n} (%s)}{%d n^{2} + %d} = %%s" % (poly({1: a, 0: b}, "k"), c, e)
        right.append(limit % frac(F(a, 2 * c)))
        wrong.append(limit % frac(F(a, 2 * c) + (1 if i == broken else 0)))
    join = lambda parts: r" \land ".join(r"\left(%s\right)" % p for p in parts)
    return [("deep", "three-limits", join(right), True), ("deep", "three-limits", join(wrong), False)]


def fam_integral_hypotheses(rng):
    """Due parti dello stesso enunciato, la seconda con un'altra lettera e
    un'ipotesi in più: la memoria per contesto. L'integrale di p x da 0 ad a,
    p a^2 / 2, non è mai negativo; quello di p x^2, p a^3 / 3, lo è per a < 0."""
    p, h = rng.randint(1, 3), rng.randint(1, 4)
    out = []
    for k, holds in ((1, True), (2, False)):
        f = poly({k: p})
        text = r"\left(\forall a \in \mathbb{R}\ \left(\int_{0}^{a} %s \, dx \ge 0\right)\right) \land \left(\forall b \in \mathbb{R}\ \left(b > %d \implies \int_{0}^{b} %s \, dx \ge 0\right)\right)" % (f, h, f)
        out.append(("deep", "integral-hypotheses", text, holds))
    return out


DEV_FAMILIES = (fam_poly_positivity, fam_integral_value, fam_integral_bound, fam_sum_limit, fam_abs_request,
                fam_radical_equation, fam_sum_loop_vc, fam_spectrum_symmetric)
EVAL_FAMILIES = (fam_quartic_positivity, fam_integral_cubic_value, fam_rational_limit, fam_spectral_radius,
                 fam_integral_hypothesis, fam_sum_square_bound, fam_two_limits, fam_integral_limit, fam_integral_request,
                 fam_quadratic_request, fam_mod_vc, fam_square_loop_vc, fam_measure_vc, fam_exists_quadratic)
DEEP_FAMILIES = (fam_three_integrals, fam_parametric_integrals, fam_three_limits, fam_integral_hypotheses)


def build(families, seed, count):
    """Il corpus: count famiglie estratte con il seme, i doppioni tolti
    (lo stesso testo una volta sola, con la prima attesa)."""
    rng = random.Random(seed)
    items, seen = [], set()
    for _ in range(count):
        for item in rng.choice(families)(rng):
            if item[2] not in seen:
                seen.add(item[2])
                items.append(item)
    return items


def write_corpus(items, folder, split, seed):
    os.makedirs(folder, exist_ok=True)
    tex = "\\begin{enumerate}\n" + "".join("\\item $\\displaystyle %s$\n" % text for _, _, text, _ in items) + "\\end{enumerate}\n"
    def encode(expected):
        # Le frazioni come testo ("-3/2"), gli estremi infiniti come null.
        if not isinstance(expected, dict):
            return expected
        out = dict(expected)
        if "pieces" in out:
            out["pieces"] = [[None if lo is None else str(lo), lc, None if hi is None else str(hi), hc] for lo, lc, hi, hc in out["pieces"]]
        for k in ("finite", "eigenvalues"):
            if k in out:
                out[k] = [str(x) for x in out[k]]
        return out
    oracle = json.dumps({"split": split, "seed": seed, "items": [
        {"category": c, "family": f, "text": t, "expected": encode(e)} for c, f, t, e in items]}, indent=1, sort_keys=True) + "\n"
    digest = hashlib.sha256((tex + oracle).encode()).hexdigest()
    with open(os.path.join(folder, "corpus.tex"), "w") as out:
        out.write(tex)
    with open(os.path.join(folder, "oracle.json"), "w") as out:
        out.write(oracle)
    with open(os.path.join(folder, "MANIFEST"), "w") as out:
        out.write("sha256 %s\nsplit %s\nseed %d\nitems %d\n" % (digest, split, seed, len(items)))
    return digest


def read_corpus(folder):
    """Il corpus e la sua impronta, ricontrollata contro MANIFEST."""
    with open(os.path.join(folder, "corpus.tex")) as f:
        tex = f.read()
    with open(os.path.join(folder, "oracle.json")) as f:
        oracle_text = f.read()
    with open(os.path.join(folder, "MANIFEST")) as f:
        manifest = dict(line.split(" ", 1) for line in f.read().split("\n") if line)
    digest = hashlib.sha256((tex + oracle_text).encode()).hexdigest()
    if manifest.get("sha256") != digest:
        raise SystemExit("ORACLE: the corpus in %s does not match its MANIFEST" % folder)
    oracle = json.loads(oracle_text)
    if oracle["split"] == "eval" and digest != EVAL_SHA256:
        raise SystemExit("ORACLE: the evaluation corpus is not the frozen one")
    return oracle, digest


# ---------------------------------------------------------------------------
# La lettura delle risposte.

def parse_number(t):
    t = t.strip()
    m = re.fullmatch(r"\(?(-?)\\frac\{(\d+)\}\{(\d+)\}\)?", t)
    if m:
        return F(int(m.group(2)), int(m.group(3))) * (-1 if m.group(1) else 1)
    m = re.fullmatch(r"\(?(-?\d+)\)?", t)
    return F(int(m.group(1))) if m else None


def parse_pieces(answer, letter):
    """Le soluzioni scritte come lista di (basso, chiuso, alto, chiuso); None
    se la scrittura non si sa leggere."""
    answer = answer.strip()
    if answer.startswith(r"\nexists"):
        return []
    if answer.startswith(r"\forall"):
        return [(None, False, None, False)]
    out = []
    for piece in answer.split(r" \lor "):
        piece = piece.strip()
        m = re.fullmatch(r"%s = (.+)" % letter, piece)
        if m and parse_number(m.group(1)) is not None:
            v = parse_number(m.group(1))
            out.append((v, True, v, True))
            continue
        m = re.fullmatch(r"%s (<|\\le|>|\\ge) (.+)" % letter, piece)
        if m and parse_number(m.group(2)) is not None:
            v, op = parse_number(m.group(2)), m.group(1)
            out.append((None, False, v, op == r"\le") if op in ("<", r"\le") else (v, op == r"\ge", None, False))
            continue
        m = re.fullmatch(r"(.+?) (<|\\le) %s (<|\\le) (.+)" % letter, piece)
        if m and parse_number(m.group(1)) is not None and parse_number(m.group(4)) is not None:
            out.append((parse_number(m.group(1)), m.group(2) == r"\le", parse_number(m.group(4)), m.group(3) == r"\le"))
            continue
        return None
    return out


def same_pieces(found, expected):
    """Lo stesso insieme: si confrontano i due elenchi in molti punti
    razionali (gli estremi, i loro vicini e una griglia)."""
    def inside(pieces, x):
        for lo, lc, hi, hc in pieces:
            if lo is not None and (x < lo or (x == lo and not lc)):
                continue
            if hi is not None and (x > hi or (x == hi and not hc)):
                continue
            return True
        return False
    points = {F(k, 4) for k in range(-60, 61)}
    for lo, _, hi, _ in found + expected:
        for v in (lo, hi):
            if v is not None:
                points |= {v, v - F(1, 1000), v + F(1, 1000)}
    return all(inside(found, x) == inside(expected, x) for x in points)


def judge(expected, verdict):
    """OK, BUG, UNDECIDED o SUSPECT."""
    outcome = re.match(r"(PROVED|FALSE|NOT PROVED|UNSUPPORTED|SOLVED)", verdict)
    outcome = outcome.group(1) if outcome else ""
    if not isinstance(expected, dict):
        if (outcome == "PROVED" and not expected) or (outcome == "FALSE" and expected):
            return "BUG"
        if (outcome == "PROVED" and expected) or (outcome == "FALSE" and not expected):
            return "OK"
        return "UNDECIDED"
    if outcome != "SOLVED":
        return "UNDECIDED"
    answer = verdict.rsplit(": ", 1)[1] if ": " in verdict else ""
    if "eigenvalues" in expected:
        values = [parse_number(v) for v in re.findall(r"\\alpha_\{\d+\}=(\([^)]*\)|[^\\}]+)", answer)]
        if not values or None in values:
            return "SUSPECT"
        return "OK" if sorted(set(values)) == [F(v) for v in expected["eigenvalues"]] else "BUG"
    pieces = parse_pieces(answer, expected.get("letter", "x"))
    if pieces is None:
        return "SUSPECT"
    if "finite" in expected:
        finite = all(lo == hi and lo is not None for lo, _, hi, _ in pieces)
        return "OK" if finite and sorted(lo for lo, _, _, _ in pieces) == [F(v) for v in expected["finite"]] else "BUG"
    wanted = [(None if lo is None else F(lo), lc, None if hi is None else F(hi), hc) for lo, lc, hi, hc in expected["pieces"]]
    return "OK" if same_pieces(pieces, wanted) else "BUG"


# ---------------------------------------------------------------------------
# run e compare.

def run(binary, configuration, corpus, folder, checker, budget=None):
    oracle, digest = read_corpus(corpus)
    os.makedirs(folder, exist_ok=True)
    cert, measures = os.path.join(folder, "certificates.cert"), os.path.join(folder, "measures.jsonl")
    start = time.time()
    work = ["--composition-work", budget] if budget else []
    done = subprocess.run([binary, "--composition", configuration] + work + ["--certificates", cert, "--search-measures", measures,
                           os.path.join(corpus, "corpus.tex")], capture_output=True, text=True)
    seconds = time.time() - start
    refused = [l for l in done.stdout.splitlines() if l.startswith("ERROR:")]
    if refused:
        # D non c'è ancora: il programma rifiuta la configurazione.
        raise SystemExit("ORACLE: the program refused the run: %s" % refused[0])
    lines = [l.split(". ", 1)[1] for l in done.stdout.splitlines() if l[:5].strip().rstrip(".").isdigit()]
    with open(measures) as f:
        records = [json.loads(l) for l in f if '"record":"item"' in l]
    items = oracle["items"]
    if len(lines) != len(items) or len(records) != len(items):
        raise SystemExit("ORACLE: %d verdicts and %d measures for %d items" % (len(lines), len(records), len(items)))

    # Il checker compilato da solo, sui certificati nell'ordine delle voci.
    checked = subprocess.run([checker, cert], capture_output=True, text=True).stdout.splitlines() if os.path.getsize(cert) else []
    answers = [l.split(". ", 1)[1].strip() for l in checked if l[:6].strip().rstrip(".").isdigit()]
    with open(cert) as f:
        # Ogni certificato è seguito da una riga vuota (report_item(), capitolo 23);
        # quelli composti contengono i figli, che non la hanno.
        certificates = [c for c in f.read().split("\n\n") if c.strip()]
    owners = [i for i, r in enumerate(records) if r["certificate"]]
    if len(answers) != len(owners):
        raise SystemExit("ORACLE: the checker answered %d times for %d certificates" % (len(answers), len(owners)))
    accepted = {owner: answer.startswith("ACCEPTED") for owner, answer in zip(owners, answers)}
    glue = {owner: text.count("\nline ") for owner, text in zip(owners, certificates)} if len(certificates) == len(owners) else {}

    rows = []
    for i, (item, verdict, record) in enumerate(zip(items, lines, records)):
        kind = judge(item["expected"], verdict)
        rows.append({"item": i + 1, "category": item["category"], "family": item["family"],
                     "truth": "request" if isinstance(item["expected"], dict) else bool(item["expected"]),
                     "judged": kind, "certified": kind == "OK" and bool(record["certificate"]),
                     "accepted": accepted.get(i), "glue_lines": glue.get(i, 0), "verdict": verdict[:200], **{
                         k: record[k] for k in ("outcome", "composed", "work", "dispatches", "goals", "expanded", "memo",
                                                "methods", "requests", "conjectures", "pruned", "budget", "steps", "reused")}})
    result = {"configuration": configuration, "budget": budget, "corpus": digest, "split": oracle["split"], "seconds": round(seconds, 1),
              "totals": totals(rows), "rows": rows}
    with open(os.path.join(folder, "results.json"), "w") as f:
        json.dump(result, f, indent=1, sort_keys=True)
    show(result)
    for r in rows:
        if r["judged"] in ("BUG", "SUSPECT") or r["accepted"] is False:
            print("%s %s %s: %s" % ("REJECTED" if r["accepted"] is False else r["judged"], r["category"], r["family"], r["verdict"]))
    return 1 if any(r["judged"] == "BUG" or r["accepted"] is False for r in rows) else 0


def totals(rows):
    """I totali per categoria, per le voci false e per tutto il corpus."""
    groups = {}
    for r in rows:
        keys = ["all", r["category"]] + (["false"] if r["truth"] is False else [])
        for key in keys:
            g = groups.setdefault(key, {"items": 0, "decided": 0, "certified": 0, "accepted": 0, "bug": 0, "suspect": 0,
                                        "composed": 0, "work": 0, "dispatches": 0, "goals": 0, "expanded": 0, "calls": 0,
                                        "steps": 0, "reused": 0, "glue_lines": 0})
            g["items"] += 1
            g["decided"] += r["judged"] == "OK"
            g["certified"] += r["certified"]
            g["accepted"] += r["certified"] and r["accepted"] is True
            g["bug"] += r["judged"] == "BUG"
            g["suspect"] += r["judged"] == "SUSPECT"
            g["composed"] += r["judged"] == "OK" and bool(r["composed"])
            g["calls"] += r["methods"] + r["requests"]
            for k in ("work", "dispatches", "goals", "expanded", "steps", "reused", "glue_lines"):
                g[k] += r[k]
    return groups


COLUMNS = ("items", "decided", "certified", "accepted", "bug", "suspect", "composed", "work", "dispatches", "goals",
           "expanded", "calls", "steps", "reused", "glue_lines")


def show(result):
    print("Configuration %s%s on the %s corpus %s (%.1f s, time not used for any decision)"
          % (result["configuration"], " with %s work units" % result["budget"] if result.get("budget") else "", result["split"],
             result["corpus"][:12], result["seconds"]))
    print("%-8s " % "group" + " ".join("%9s" % c[:9] for c in COLUMNS))
    for key in ("all", "single", "multi", "solve", "vc", "deep", "false"):
        if key in result["totals"]:
            print("%-8s " % key + " ".join("%9d" % result["totals"][key][c] for c in COLUMNS))


def compare(reference, new):
    with open(reference) as f:
        a = json.load(f)
    with open(new) as f:
        b = json.load(f)
    if a["corpus"] != b["corpus"]:
        raise SystemExit("ORACLE: the two results are on different corpora")
    show(a)
    show(b)
    print("Items decided by %s and not by %s, and the opposite:" % (b["configuration"], a["configuration"]))
    for ra, rb in zip(a["rows"], b["rows"]):
        if (ra["judged"] == "OK") != (rb["judged"] == "OK"):
            print("  %s %d %s %s: %s -> %s" % ("+" if rb["judged"] == "OK" else "-", ra["item"], ra["category"], ra["family"],
                                              ra["outcome"], rb["outcome"]))
    return 0


def main():
    args = sys.argv[1:]
    if len(args) == 5 and args[:2] == ["generate", "dev"]:
        seed = int(args[2])
        if seed == EVAL_SEED:
            raise SystemExit("ORACLE: the evaluation seed is reserved")
        print(write_corpus(build(DEV_FAMILIES, seed, int(args[3])), args[4], "dev", seed))
        return 0
    if len(args) == 5 and args[:2] == ["generate", "deep"]:
        seed = int(args[2])
        if seed == EVAL_SEED:
            raise SystemExit("ORACLE: the evaluation seed is reserved")
        print(write_corpus(build(DEEP_FAMILIES, seed, int(args[3])), args[4], "deep", seed))
        return 0
    if len(args) == 3 and args[:2] == ["generate", "eval"]:
        items = build(EVAL_FAMILIES, EVAL_SEED, EVAL_COUNT)
        digest = write_corpus(items, args[2], "eval", EVAL_SEED)
        print(digest)
        if digest != EVAL_SHA256:
            print("ORACLE: this is not the frozen evaluation corpus (frozen %s)" % EVAL_SHA256)
            return 1
        return 0
    if len(args) in (6, 7) and args[0] == "run" and args[2] in ("A", "B", "C", "D"):
        if len(args) == 7 and not args[6].isdigit():
            raise SystemExit("ORACLE: the budget is a positive number of work units")
        return run(args[1], args[2], args[3], args[4], args[5], args[6] if len(args) == 7 else None)
    if len(args) == 3 and args[0] == "compare":
        return compare(args[1], args[2])
    print(__doc__.split("\n\n")[1])
    return 2


if __name__ == "__main__":
    sys.exit(main())
