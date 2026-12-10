"""Fuzzing differenziale delle famiglie chiuse dopo le sonde di consolidamento.

Tre famiglie, ognuna con il suo oracolo, che non chiama mai il programma
per decidere:

  - means: disuguaglianze tra polinomi in due, tre o quattro lettere reali,
    a volte con le ipotesi x >= 0 (regola 18p-260 di main.c, 20h-1 e 158 di
    checker.c);
  - limits: limiti in due o tre variabili di un monomio diviso per una somma
    di potenze pari (capitolo 195 e regola 29q-1 di main.c, 159 e 14k di
    checker.c);
  - holes: enunciati universali sugli interi con un divisore che si annulla
    in un intero (regola 18p-261 di main.c, 20m-1 di checker.c);
  - witnesses: "esiste" tra i reali sotto due "per ogni" (regola 18p-262 di
    main.c, 20h-2 di checker.c);
  - mixed: lettere intere e reali insieme (regola 18p-263 di main.c, 20h-3
    di checker.c);
  - sequences: successioni arbitrarie con indici composti, la condizione di
    Cauchy, la limitatezza e l'esistenza del limite (capitolo 56c di
    main.c, 33b di checker.c).

Uso:

  python3 -I fuzz_consolidation.py <famiglia> <eseguibile> <seme> <quanti> <cartella di lavoro>

Scrive gli enunciati in un file .tex nella cartella di lavoro, li fa decidere
al programma, e confronta i verdetti con l'oracolo.

Gli oracoli.

  means. Un enunciato vero si costruisce come somma di pezzi che sono veri
  per un teorema: c (l_1 x^{a_1} + ... + l_r x^{a_r}) - c x^{b} con b =
  sum l_i a_i, pesi positivi di somma 1 e gli a_i pari (o le lettere non
  negative), che non è mai negativo per la disuguaglianza tra le medie
  pesate; più dei termini pari con coefficiente positivo. Un enunciato
  falso nasce da uno vero togliendo una costante più grande del suo valore
  in un punto della griglia, o allargando il coefficiente di un termine:
  l'oracolo cerca allora un punto dove il confronto fallisce, con le
  frazioni esatte di Python, su una griglia di razionali che rispetta le
  ipotesi. Vero per costruzione, falso con un punto trovato, o non deciso.

  limits. f = c x^i y^j [z^l] / (a x^{2p} + b y^{2q} [+ d z^{2r}]), con
  a, b, d > 0, nel punto 0 o spostato. Sia s = i/(2p) + j/(2q) [+ l/(2r)].
  Se s > 1 il limite è 0: con u = x^{2p}, v = y^{2q} (e w), |x|^i |y|^j =
  u^{i/2p} v^{j/2q} <= (u + v)^s, quindi |f| <= C (u + v)^{s - 1} -> 0. Se
  s <= 1 lungo x = t^{1/(2p)}, y = t^{1/(2q)} (z = t^{1/(2r)}) f vale
  c t^{s-1}/(a + b [+ d]), che non tende a 0: il limite 0 non c'è. Con
  s > 1 un valore diverso da 0 è falso; "non esiste" è falso per s > 1.

  holes. La condizione è un'identità razionale fuori dagli zeri dei
  divisori (la si costruisce così), quindi decide solo il valore negli
  zeri interi che stanno nel dominio: l'oracolo li calcola con le frazioni,
  con la convenzione degli enunciati (un confronto con un membro senza
  valore è falso). Controlla anche in alcuni interi qualsiasi che la
  condizione valga davvero, e il controesempio del programma.

  witnesses. "per ogni x, y esiste z con z^2 = P(x, y)" è vero esattamente
  quando P non è mai negativo: P si costruisce come somma di quadrati con
  coefficienti positivi (vero), o con un termine negativo che rende P < 0
  in un punto della griglia che l'oracolo trova (falso). "per ogni x, y
  esiste z per ogni w, (w - x)^2 + c z >= d": con c diverso da 0 basta z =
  d/c, quindi è vero; con c = 0 è vero esattamente quando d <= 0.

  mixed. "per ogni x reale esiste n intero con t - 1 < a n <= t", t = x + b,
  a intero positivo: per a = 1 vale n = floor(t); per a > 1 un intervallo
  di lunghezza 1 può non contenere multipli di a, e l'oracolo cerca un x
  razionale dove nessun n della finestra va bene. "per ogni n intero
  esiste x reale con n < x < n + c": vero per c > 0. "per ogni n intero e
  x reale, n < x < n + 1 implica x non intero": vero; con n <= x falso in
  x = n.

  sequences. Quattro forme, ognuna decisa da un teorema e, quando è
  falsa, da un modello che l'oracolo calcola con le frazioni.
  (a) Con lim a_n = A e lim b_n = B, lim (c_1 a_{p_1 n + q_1} + c_2
  b_{p_2 n + q_2} + c_0) = V con p_i >= 1, q_i >= 0: una sottosuccessione
  ha lo stesso limite (p n + q >= n), quindi il limite è c_1 A + c_2 B +
  c_0, e l'enunciato è vero esattamente quando V ha questi coefficienti in
  A e B; altrimenti successioni costanti con A, B scelti dove le due forme
  differiscono lo smentiscono. (b) Con lim a_n = A, la condizione di Cauchy
  per c_1 a_{p_1 m + q_1} + c_2 a_{p_2 n + q_2} + c_3 A: lungo m, n verso l'infinito
  tende a (c_1 + c_2 + c_3) A, quindi è vera esattamente quando c_1 + c_2 +
  c_3 = 0 (altrimenti a = A = 1); senza ipotesi e con c_1 = -c_2 diverso da 0 è
  falsa (a_n = (-1)^n lungo m = 2t, n = 2t + 1). (c) Con lim a_n = A,
  "esiste M con |E| <= M per ogni n", E un polinomio in a_{p n + q} e
  forse in b_n, senza ipotesi: vero se E non contiene b (una successione
  convergente e definita ovunque è limitata), falso se lo contiene (b_n =
  n, a = A = 0, e il coefficiente di b non si annulla). (d) Con |a_n| <= M
  per ogni n, "esiste L con lim (c a_n + d) = L": vero per c = 0, falso
  per c diverso da 0 (a_n = (-1)^n, M = 1).
  Il controesempio del programma (un modello periodico) si ricalcola
  anche qui: le ipotesi devono valere nei primi 60 indici.

Righe stampate:

  BUG: il programma ha dimostrato un enunciato che l'oracolo trova falso,
       o ha dichiarato falso un enunciato vero, o ha stampato WARNING.
  SUSPECT: il programma ha deciso un enunciato che l'oracolo non decide.
  e in fondo i conteggi per esito.

I file prodotti vanno nella cartella di lavoro, mai nel repository.
"""
import os
import random
import re
import subprocess
import sys
from fractions import Fraction as Fr

PREAMBLE = "\\documentclass{article}\n\\usepackage{amsmath,amssymb}\n\\begin{document}\n\\begin{enumerate}\n"


def run_program(program, statements, path):
    """Scrive gli enunciati in path, li fa decidere e ritorna i verdetti per numero."""
    with open(path, "w") as out:
        out.write(PREAMBLE + "".join("\\item $\\displaystyle %s$\n" % s for s in statements) + "\\end{enumerate}\n\\end{document}\n")
    result = subprocess.run([program, path], capture_output=True, text=True)
    verdicts = {}
    for line in result.stdout.splitlines():
        m = re.match(r"\s*(\d+)\. (.*)", line)
        if m:
            verdicts[int(m.group(1))] = m.group(2)
    return verdicts, "WARNING" in result.stdout


def kind(verdict):
    for word in ("PROVED", "SOLVED", "FALSE", "NOT PROVED", "UNSUPPORTED"):
        if verdict.startswith(word):
            return word
    return "?"


# ----------------------------------------------------------------------------
# 1. means
# ----------------------------------------------------------------------------

LETTERS = "xyzw"


def monomial_tex(exponents):
    parts = []
    for letter, e in zip(LETTERS, exponents):
        if e == 1:
            parts.append(letter)
        elif e > 1:
            parts.append("%s^{%d}" % (letter, e))
    return "".join(parts)


def polynomial_tex(terms):
    """terms: dizionario esponenti -> coefficiente positivo."""
    out = []
    for exponents, c in sorted(terms.items()):
        body = monomial_tex(exponents)
        if c.denominator != 1:
            coefficient = "\\frac{%d}{%d}" % (c.numerator, c.denominator)
        else:
            coefficient = "" if (c == 1 and body) else str(c.numerator)
        out.append(coefficient + (" " if coefficient and body else "") + body)
    return " + ".join(out) if out else "0"


def means_piece(rnd, k, nonneg):
    """Un pezzo vero per le medie pesate: dizionario esponenti -> coefficiente."""
    r = rnd.choice([2, 2, 3])
    while True:
        alphas = []
        for _ in range(r):
            if nonneg:
                alphas.append(tuple(rnd.randint(0, 4) for _ in range(k)))
            else:
                alphas.append(tuple(2 * rnd.randint(0, 2) for _ in range(k)))
        if len(set(alphas)) < r:
            continue
        weights = [Fr(1, r)] * r if rnd.random() < 0.6 else None
        if weights is None:
            cut = sorted(rnd.sample(range(1, 6), r - 1))
            weights = [Fr(b - a, 6) for a, b in zip([0] + cut, cut + [6])]
        beta = [sum(w * a[v] for w, a in zip(weights, alphas)) for v in range(k)]
        if all(b.denominator == 1 for b in beta) and tuple(int(b) for b in beta) not in alphas:
            break
    beta = tuple(int(b) for b in beta)
    c = Fr(rnd.randint(1, 4))
    piece = {}
    for w, a in zip(weights, alphas):
        piece[a] = piece.get(a, 0) + c * w
    sign = -1 if (nonneg or rnd.random() < 0.5) else 1
    # Con un esponente dispari e una lettera libera il segno non conta: il pezzo resta vero.
    piece[beta] = piece.get(beta, 0) + sign * c
    return piece


def add_terms(target, piece):
    for e, c in piece.items():
        target[e] = target.get(e, 0) + c
        if target[e] == 0:
            del target[e]


def evaluate(terms, point):
    total = Fr(0)
    for e, c in terms.items():
        value = c
        for x, k in zip(point, e):
            value *= x ** k
        total += value
    return total


GRID = [Fr(0), Fr(1), Fr(-1), Fr(2), Fr(-2), Fr(1, 2), Fr(-1, 2), Fr(3), Fr(1, 3)]


def counterexample(terms, k, nonneg, strict):
    """Un punto della griglia dove il confronto fallisce, o None."""
    values = [v for v in GRID if not nonneg or v >= 0]
    def walk(prefix):
        if len(prefix) == k:
            v = evaluate(terms, prefix)
            return prefix if (v < 0 or (strict and v == 0)) else None
        for v in values:
            found = walk(prefix + [v])
            if found:
                return found
        return None
    return walk([])


def means_statement(terms, k, nonneg, strict):
    positive = {e: c for e, c in terms.items() if c > 0}
    negative = {e: -c for e, c in terms.items() if c < 0}
    letters = ",".join(LETTERS[:k])
    hypothesis = "\\land ".join("%s\\ge0" % LETTERS[v] for v in range(k)) + "\\implies " if nonneg else ""
    return "\\forall %s\\in\\mathbb{R}\\ (%s%s %s %s)" % (letters, hypothesis, polynomial_tex(positive), ">" if strict else "\\ge",
                                                        polynomial_tex(negative))


def means_cases(rnd, count):
    cases = []
    for _ in range(count):
        k = rnd.choice([2, 2, 3, 3, 4])
        nonneg = rnd.random() < 0.5
        terms = {}
        for _ in range(rnd.randint(1, 3)):
            add_terms(terms, means_piece(rnd, k, nonneg))
        for _ in range(rnd.randint(0, 2)):
            add_terms(terms, {tuple(2 * rnd.randint(0, 2) for _ in range(k)): Fr(rnd.randint(1, 3))})
        if not any(c < 0 for c in terms.values()):
            continue
        strict = rnd.random() < 0.2
        if strict:
            add_terms(terms, {tuple([0] * k): Fr(1)})
        truth = True
        if rnd.random() < 0.5:
            # Falso: una costante tolta, più grande del valore in un punto, o un coefficiente allargato.
            truth = None
            if rnd.random() < 0.5:
                point = [rnd.choice([v for v in GRID if not nonneg or v >= 0]) for _ in range(k)]
                add_terms(terms, {tuple([0] * k): -(evaluate(terms, point) + Fr(1, rnd.randint(1, 4)))})
            else:
                odd = [e for e, c in terms.items() if c < 0]
                e = rnd.choice(odd)
                terms[e] = terms[e] - Fr(rnd.randint(1, 3))
            if counterexample(terms, k, nonneg, strict):
                truth = False
        cases.append((means_statement(terms, k, nonneg, strict), truth, (dict(terms), k, nonneg, strict)))
    return cases


# ----------------------------------------------------------------------------
# 2. limits
# ----------------------------------------------------------------------------

def limit_cases(rnd, count):
    cases = []
    for _ in range(count):
        k = rnd.choice([2, 2, 2, 3])
        letters = LETTERS[:k]
        powers = [rnd.randint(1, 4) for _ in range(k)]
        coefficients = [rnd.randint(1, 3) for _ in range(k)]
        numerator = [rnd.randint(0, 9) for _ in range(k)]
        if not any(numerator):
            numerator[0] = 1
        c = rnd.choice([1, 1, 2, -1, 3])
        shift = [rnd.choice([0, 0, 0, 1, -2]) for _ in range(k)]
        names = ["(%s%s%d)" % (x, "-" if a > 0 else "+", abs(a)) if a else x for x, a in zip(letters, shift)]
        top = ("" if c == 1 else "-" if c == -1 else str(c)) + "".join(
            ("%s^{%d}" % (n, e) if e > 1 else n) for n, e in zip(names, numerator) if e)
        bottom = "+".join("%s%s^{%d}" % ("" if a == 1 else str(a), n, 2 * p) for n, a, p in zip(names, coefficients, powers))
        s = sum(Fr(e, 2 * p) for e, p in zip(numerator, powers))
        exists = s > 1
        claim = rnd.random()
        head = "\\lim_{(%s)\\to(%s)}\\frac{%s}{%s}" % (",".join(letters), ",".join(str(a) for a in shift), top, bottom)
        if claim < 0.7:
            cases.append((head + "=0", exists))
        elif claim < 0.85:
            cases.append((head + "=1", False))
        elif k == 2:
            cases.append(("\\nexists " + head, not exists))
    return cases


# ----------------------------------------------------------------------------
# 3. holes
# ----------------------------------------------------------------------------

DOMAINS = [("\\mathbb{N}", 1), ("\\mathbb{N}_{0}", 0), ("\\mathbb{Z}", None)]


def hole_cases(rnd, count):
    """Ritorna (enunciato, verità, funzione che dà la condizione in n)."""
    cases = []
    for _ in range(count):
        domain, low = rnd.choice(DOMAINS)
        h = rnd.choice([rnd.randint(-30, 30), rnd.randint(-1200, 1200)])
        g = rnd.randint(-9, 9)
        shape = rnd.randint(0, 3)
        hs = "n-%d" % h if h > 0 else "n+%d" % -h if h < 0 else "n"
        gs = "n-%d" % g if g > 0 else "n+%d" % -g if g < 0 else "n"
        # Le condizioni, con il valore esatto in n (None dove un divisore è zero).
        if shape == 0:
            text = "\\frac{(%s)(%s)}{%s}=%s" % (hs, gs, hs, gs)
            def cond(n, h=h, g=g):
                return False if n == h else True
        elif shape == 1:
            text = "%s\\ne%d\\implies\\frac{(%s)(%s)}{%s}=%s" % ("n", h, hs, gs, hs, gs)
            def cond(n, h=h, g=g):
                return True
        elif shape == 2:
            text = "\\lnot(\\frac{1}{%s}=0)" % hs
            def cond(n, h=h):
                return True
        else:
            text = "n=%d\\lor\\frac{%s}{%s}=1" % (g, hs, hs)
            def cond(n, h=h, g=g):
                return n == g or n != h
        in_domain = low is None or h >= low
        truth = not (in_domain and not cond(h))
        cases.append(("\\forall n\\in%s\\ (%s)" % (domain, text), truth, cond, low))
    return cases


# ----------------------------------------------------------------------------
# 4. witnesses e mixed
# ----------------------------------------------------------------------------

def witness_cases(rnd, count):
    cases = []
    for _ in range(count):
        if rnd.random() < 0.6:
            terms = {}
            for _ in range(rnd.randint(1, 3)):
                add_terms(terms, {tuple(2 * rnd.randint(0, 2) for _ in range(2)): Fr(rnd.randint(1, 3))})
            truth = True
            if rnd.random() < 0.5:
                add_terms(terms, {(rnd.randint(0, 2), rnd.randint(0, 2)): Fr(-rnd.randint(2, 6))})
                truth = False if counterexample(terms, 2, False, False) else None
                if truth is None and not any(c < 0 for c in terms.values()):
                    truth = True
            body = polynomial_tex({e: c for e, c in terms.items() if c > 0})
            negative = {e: -c for e, c in terms.items() if c < 0}
            if negative:
                body += " - (" + polynomial_tex(negative) + ")"
            cases.append(("\\forall x,y\\in\\mathbb{R}\\ \\exists z\\in\\mathbb{R}\\ (z^{2}=%s)" % body, truth))
        else:
            c, d = rnd.choice([0, 0, 1, 2, -1]), rnd.choice([-2, -1, 0, 1, 3])
            lhs = "(w-x)^{2}" + ("" if c == 0 else ("+%dz" % c if c > 0 else "-%dz" % -c))
            truth = c != 0 or d <= 0
            cases.append(("\\forall x,y\\in\\mathbb{R}\\ \\exists z\\in\\mathbb{R}\\ \\forall w\\in\\mathbb{R}\\ (%s+y^{2}\\ge %d)" % (lhs, d),
                          c != 0 or d <= 0))
    return cases


def mixed_cases(rnd, count):
    cases = []
    for _ in range(count):
        kind = rnd.randint(0, 2)
        if kind == 0:
            a, b = rnd.choice([1, 1, 2, 3]), rnd.randint(-3, 3)
            t = "x" if b == 0 else "x+%d" % b if b > 0 else "x-%d" % -b
            an = "n" if a == 1 else "%dn" % a
            truth = a == 1
            cases.append(("\\forall x\\in\\mathbb{R}\\ \\exists n\\in\\mathbb{Z}\\ (%s-1<%s\\land %s\\le %s)" % (t, an, an, t), truth))
        elif kind == 1:
            c = rnd.choice([Fr(1), Fr(2), Fr(1, 2), Fr(0)])
            cs = str(c.numerator) if c.denominator == 1 else "\\frac{%d}{%d}" % (c.numerator, c.denominator)
            truth = c > 0
            cases.append(("\\forall n\\in\\mathbb{Z}\\ \\exists x\\in\\mathbb{R}\\ (n<x\\land x<n+%s)" % cs, truth))
        else:
            strict = rnd.random() < 0.6
            truth = strict
            cases.append(("\\forall n\\in\\mathbb{Z}\\ \\forall x\\in\\mathbb{R}\\ (n%sx\\land x<n+1\\implies x\\notin\\mathbb{Z})" % ("<" if strict else "\\le "),
                          truth))
    return cases


# ----------------------------------------------------------------------------
# 4b. sequences
# ----------------------------------------------------------------------------

def index_tex(p, q, letter="n"):
    """L'indice p n + q in LaTeX."""
    head = letter if p == 1 else "%d%s" % (p, letter)
    return head if q == 0 else "%s+%d" % (head, q)


def coefficient_tex(c, term, first):
    """c term con il segno; c intero non nullo."""
    sign = "-" if c < 0 else ("" if first else "+")
    size = "" if abs(c) == 1 else str(abs(c))
    return sign + size + term


def sequence_cases(rnd, count):
    """Ritorna (enunciato, verità, ipotesi) con ipotesi una funzione che
    controlla un modello {nome: funzione di k} e {lettera: valore}."""
    cases = []
    for _ in range(count):
        kind = rnd.randint(0, 3)
        if kind == 0:
            c1, c2, c0 = rnd.choice([1, 2, -1, 3]), rnd.choice([1, -2, -1, 0]), rnd.randint(-2, 2)
            p1, q1, p2, q2 = rnd.randint(1, 3), rnd.randint(0, 2), rnd.randint(1, 3), rnd.randint(0, 2)
            # Il valore giusto c_1 A + c_2 B + c_0, a volte cambiato in un coefficiente.
            v = [c1, c2, c0]
            truth = True
            if rnd.random() < 0.5:
                v[rnd.randint(0, 2)] += rnd.choice([1, -1, 2])
                truth = False
            expr = coefficient_tex(c1, "a_{%s}" % index_tex(p1, q1), True)
            if c2:
                expr += coefficient_tex(c2, "b_{%s}" % index_tex(p2, q2), False)
            if c0:
                expr += "%+d" % c0
            value = ""
            for coef, name in ((v[0], "A"), (v[1], "B")):
                if coef:
                    value += coefficient_tex(coef, name, not value)
            if v[2] or not value:
                value += ("%+d" % v[2]) if value else str(v[2])
            statement = ("\\forall a,b\\in\\mathbb{R}^{\\mathbb{N}}\\ \\forall A,B\\in\\mathbb{R}\\ (\\lim_{n\\to\\infty}a_n=A\\land"
                         "\\lim_{n\\to\\infty}b_n=B\\implies\\lim_{n\\to\\infty}(%s)=%s)" % (expr, value))
            if not truth:
                # Successioni costanti: la differenza è lineare in A, B e non nulla.
                found = any((c1 - v[0]) * A + (c2 - v[1]) * B + (c0 - v[2]) != 0 for A in range(-2, 3) for B in range(-2, 3))
                truth = False if found else None
            hyp = lambda seq, val: all(seq["a"](k) == val["A"] and seq["b"](k) == val["B"] for k in range(1, 61))
            cases.append((statement, truth, hyp))
        elif kind == 1:
            p1, q1, p2, q2 = rnd.randint(1, 3), rnd.randint(0, 2), rnd.randint(1, 3), rnd.randint(0, 2)
            if rnd.random() < 0.3:
                c = rnd.choice([1, 2, -1])
                expr = coefficient_tex(c, "a_{%s}" % index_tex(p1, q1, "m"), True) + coefficient_tex(-c, "a_{%s}" % index_tex(p2, q2), False)
                statement = ("\\forall a\\in\\mathbb{R}^{\\mathbb{N}}\\ (\\forall e\\in\\mathbb{R}^{+}\\ \\exists N\\in\\mathbb{N}\\ \\forall m,n\\in\\mathbb{N}\\ "
                             "((m\\ge N\\land n\\ge N)\\implies |%s|<e))" % expr)
                cases.append((statement, False, lambda seq, val: True))
                continue
            c1, c2 = rnd.choice([1, 2, -1]), rnd.choice([-1, 1, -2])
            c3 = -(c1 + c2) if rnd.random() < 0.6 else rnd.choice([0, 1, -1, 2])
            truth = c1 + c2 + c3 == 0
            expr = coefficient_tex(c1, "a_{%s}" % index_tex(p1, q1, "m"), True) + coefficient_tex(c2, "a_{%s}" % index_tex(p2, q2), False)
            if c3:
                expr += coefficient_tex(c3, "L", False)
            statement = ("\\forall a\\in\\mathbb{R}^{\\mathbb{N}}\\ \\forall L\\in\\mathbb{R}\\ (\\lim_{n\\to\\infty}a_n=L\\implies(\\forall e\\in\\mathbb{R}^{+}\\ "
                         "\\exists N\\in\\mathbb{N}\\ \\forall m,n\\in\\mathbb{N}\\ ((m\\ge N\\land n\\ge N)\\implies |%s|<e)))" % expr)
            cases.append((statement, truth, lambda seq, val: all(seq["a"](k) == val["L"] for k in range(1, 61))))
        elif kind == 2:
            # E: somma di monomi distinti in a_{pn+q} (fino al grado 2), forse con b_n.
            monomials = set()
            while len(monomials) < rnd.randint(1, 3):
                p, q = rnd.randint(1, 2), rnd.randint(0, 1)
                monomials.add(("a_{%s}" % index_tex(p, q)) + ("^2" if rnd.random() < 0.3 else ""))
            with_b = rnd.random() < 0.4
            if with_b:
                monomials.add(rnd.choice(["b_n", "a_nb_n", "b_n^2"]))
            terms = sorted(monomials)
            coefs = [rnd.choice([1, 2, -1, -3]) for _ in terms]
            expr = "".join(coefficient_tex(c, t, i == 0) for i, (c, t) in enumerate(zip(coefs, terms)))
            form = rnd.choice(["|%s|\\le M", "%s\\le M", "M\\ge|%s|", "-M<%s<M"])
            body = form % ((expr,) * form.count("%s"))
            statement = ("\\forall a,b\\in\\mathbb{R}^{\\mathbb{N}}\\ \\forall A\\in\\mathbb{R}\\ (\\lim_{n\\to\\infty}a_n=A\\implies "
                         "\\exists M\\in\\mathbb{R}\\ \\forall n\\in\\mathbb{N}\\ (%s))" % body)
            # Con b il modello b_n = n o -n, a = A = 0 o 1, rende E illimitato
            # (anche solo verso l'alto) tranne -c b_n^2, che sta sotto 0: con
            # la sola maggiorazione E \le M quell'enunciato è vero.
            truth = not with_b
            if with_b and form == "%s\\le M":
                b_coef = coefs[terms.index("b_n^2")] if "b_n^2" in terms else 0
                truth = True if b_coef < 0 else False
            cases.append((statement, truth, lambda seq, val: all(seq["a"](k) == val["A"] for k in range(1, 61))))
        else:
            c, d = rnd.choice([0, 0, 1, -2, 3]), rnd.randint(-2, 2)
            expr = ("%d" % d) if c == 0 else coefficient_tex(c, "a_n", True) + ("%+d" % d if d else "")
            statement = ("\\forall a\\in\\mathbb{R}^{\\mathbb{N}}\\ \\forall M\\in\\mathbb{R}\\ ((\\forall n\\in\\mathbb{N}\\ (|a_n|\\le M))\\implies "
                         "\\exists L\\in\\mathbb{R}\\ (\\lim_{n\\to\\infty}(%s)=L))" % expr)
            cases.append((statement, c == 0, lambda seq, val: all(abs(seq["a"](k)) <= val["M"] for k in range(1, 61))))
    return cases


def sequence_witness(case, verdict):
    """Ricalcola il modello del programma: "a(k) = P for every k" o "a(k) =
    P0 for even k and P1 for odd k" (i modelli periodici di 56c-4), "a(k)
    for every k = q" (le successioni costanti di 56a-4), e "X = q". True se
    le ipotesi valgono nei primi 60 indici, False se no, None se il modello
    manca."""
    m = re.search(r"counterexample (.*?); certificate", verdict)
    if not m:
        return None
    seq, val = {}, {}

    def polynomial(text):
        text = text.replace(" ", "")
        def f(k, text=text):
            total = Fr(0)
            for sign, coef, var, power in re.findall(r"([+-]?)(\d+(?:/\d+)?)?(k)?(?:\^(\d+))?", text):
                if not coef and not var:
                    continue
                c = Fr(coef) if coef else Fr(1)
                if var:
                    c *= Fr(k) ** (int(power) if power else 1)
                total += -c if sign == "-" else c
            return total
        return f

    for part in re.split(r", (?=[A-Za-z\\])", m.group(1)):
        g = re.match(r"(\w+)\(k\) = (.*) for even k and (.*) for odd k$", part)
        if g:
            even, odd = polynomial(g.group(2)), polynomial(g.group(3))
            seq[g.group(1)] = lambda k, even=even, odd=odd: even(k) if k % 2 == 0 else odd(k)
            continue
        g = re.match(r"(\w+)\(k\) = (.*) for every k$", part) or re.match(r"(\w+)\(k\) for every k = (.*)$", part)
        if g:
            seq[g.group(1)] = polynomial(g.group(2))
            continue
        g = re.match(r"(\w+) = (-?\d+(?:/\d+)?)$", part)
        if g:
            val[g.group(1)] = Fr(g.group(2))
    for name in "ab":
        seq.setdefault(name, lambda k: Fr(0))
    for name in ("A", "B", "L", "M"):
        val.setdefault(name, Fr(0))
    return case[2](seq, val)


# ----------------------------------------------------------------------------
# 5. Il confronto
# ----------------------------------------------------------------------------

def judge(cases, verdicts, warned, label, witness_check=None):
    counts = {"proved": 0, "refuted": 0, "undecided": 0, "BUG": 0, "SUSPECT": 0}
    if warned:
        counts["BUG"] += 1
        print("BUG %s: the program printed WARNING (steps discarded by the checks)" % label)
    for index, case in enumerate(cases, 1):
        statement, truth = case[0], case[1]
        verdict = verdicts.get(index, "")
        k = kind(verdict)
        if k == "PROVED":
            counts["proved"] += 1
        elif k == "FALSE":
            counts["refuted"] += 1
        else:
            counts["undecided"] += 1
        if (k == "PROVED" and truth is False) or (k == "FALSE" and truth is True):
            counts["BUG"] += 1
            print("BUG %s %d: oracle %s, program: %s | %s" % (label, index, truth, verdict, statement))
        elif k == "FALSE" and truth is None and witness_check and witness_check(case, verdict) is True:
            pass   # il controesempio del programma, ricalcolato qui, smentisce l'enunciato
        elif k in ("PROVED", "FALSE") and truth is None:
            counts["SUSPECT"] += 1
            print("SUSPECT %s %d: the oracle does not decide; program: %s | %s" % (label, index, verdict, statement))
        elif k == "FALSE" and witness_check and witness_check(case, verdict) is False:
            counts["BUG"] += 1
            print("BUG %s %d: the counterexample does not refute the statement: %s | %s" % (label, index, verdict, statement))
        if (k == "PROVED" or k == "FALSE") and "certificate checked" not in verdict:
            print("NOTE %s %d: decided without a checked certificate: %s" % (label, index, verdict))
        if k not in ("PROVED", "FALSE") and truth is not None and os.environ.get("FUZZ_NOTES"):
            print("NOTE %s %d: oracle %s, undecided: %s | %s" % (label, index, truth, verdict[:90], statement))
    return counts


def means_witness(case, verdict):
    """Ricalcola il controesempio x = a, y = b, ... del programma: True se lo
    è davvero (ipotesi vere, confronto falso), False se no, None se manca."""
    m = re.search(r"counterexample (.*?);", verdict)
    if not m:
        return None
    values = {}
    for part in m.group(1).split(","):
        name, _, value = part.strip().partition(" = ")
        values[name] = Fr(value)
    terms, k, nonneg, strict = case[2]
    point = [values.get(LETTERS[v], Fr(0)) for v in range(k)]
    if nonneg and any(x < 0 for x in point):
        return False
    v = evaluate(terms, point)
    return v < 0 or (strict and v == 0)


def hole_witness(case, verdict):
    m = re.search(r"n = (-?\d+)", verdict)
    if not m:
        return None
    n = int(m.group(1))
    cond, low = case[2], case[3]
    return (low is None or n >= low) and not cond(n)


def main():
    if len(sys.argv) != 6 or sys.argv[1] not in ("means", "limits", "holes", "witnesses", "mixed", "sequences"):
        print(__doc__)
        sys.exit(2)
    family, program, seed, count, folder = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5]
    rnd = random.Random(seed)
    os.makedirs(folder, exist_ok=True)
    if family == "means":
        cases = means_cases(rnd, count)
    elif family == "limits":
        cases = limit_cases(rnd, count)
    elif family == "witnesses":
        cases = witness_cases(rnd, count)
    elif family == "mixed":
        cases = mixed_cases(rnd, count)
    elif family == "sequences":
        cases = sequence_cases(rnd, count)
    else:
        cases = hole_cases(rnd, count)
    path = os.path.join(folder, "consolidation_%s_%d.tex" % (family, seed))
    verdicts, warned = run_program(program, [c[0] for c in cases], path)
    witness = {"holes": hole_witness, "means": means_witness, "sequences": sequence_witness}.get(family)
    counts = judge(cases, verdicts, warned, "%s seed %d" % (family, seed), witness)
    truths = {"true": sum(1 for c in cases if c[1] is True), "false": sum(1 for c in cases if c[1] is False),
              "unknown": sum(1 for c in cases if c[1] is None)}
    print("%s seed %d: %d statements (%s); %s" % (family, seed, len(cases), ", ".join("%d %s" % (v, k) for k, v in truths.items()),
                                                  ", ".join("%d %s" % (v, k) for k, v in counts.items())))
    sys.exit(1 if counts["BUG"] else 0)


if __name__ == "__main__":
    main()
