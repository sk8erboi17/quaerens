"""Medie, punti di massimo, minimi quadrati, limiti e leggi discrete: risposte del programma contro sedici oracoli.

Uso: python3 -I fuzz_statistics.py <eseguibile> <verificatore> <seme> <quanti> <cartella> [tipo]

Si generano <quanti> medie (means), altrettanti massimi (maxima), massimi di più
variabili o senza una formula (joint), minimi quadrati (squares), minimi
quadrati con più soluzioni (sets), minimi globali di una variabile (extrema),
limiti (limits), richieste sotto leggi discrete (counts), medie di potenze con
esponenti simbolici (powers), limiti in legge e in probabilità (convergences),
eventi periodici (periodic), enunciati su misure qualsiasi (measures) e
disuguaglianze tra medie di variabili qualsiasi (inequalities), anche con i
momenti dati da numeri (moments), e probabilità di intervalli con estremi e
parametri scritti in lettere (tails), e richieste ed enunciati in cui una di
quelle lettere è quantificata (regions); con un [tipo]
solo quelle, e più tipi si possono eseguire insieme. Le leggi, i
parametri e le funzioni si estraggono a caso da una grammatica (potenze,
esponenziali, logaritmi, seni, valori assoluti, massimi, frazioni), e quasi
nessuna media è un momento scritto in una tabella. Gli oracoli non chiamano il
programma.

  - Medie: si integra g(x) k(x) con la formula di quadratura a doppia
    esponenziale, su tratti di mezza decade verso i punti in cui g o k non è
    liscia e verso l'infinito, separando la parte positiva e la negativa. Una
    parte che continua a crescere quando si allarga l'intervallo si dice
    infinita.
  - Massimi: la verosimiglianza di un campione di numeri, con un parametro
    scritto in modi diversi (t, t^2, 1/t, e^t, ...), oppure una funzione. Il
    valore in t0 deve superare quello in migliaia di altri punti
    dell'intervallo, vicini a t0 e vicini agli estremi.
  - Massimi di più variabili: la verosimiglianza di un campione di n osservazioni
    o di numeri, con uno o due parametri, anche dentro una funzione Gamma,
    oppure una funzione di due variabili. Una formula del campione si valuta su
    campioni a caso; dell'insieme delle soluzioni di un'equazione si cerca
    l'elemento per bisezione. La funzione nel punto trovato, calcolata con il
    logaritmo di Gamma, deve superare quella in centinaia di altri punti.
  - Minimi quadrati: una somma di quadrati su un campione X_{i}, Y_{i}, Z_{i},
    W_{i} con fattori, pesi e penalità, non sempre convessa. La funzione si
    valuta con frazioni esatte su campioni a caso; le differenze finite ne danno
    la matrice e il gradiente, e il punto è quello di minimo se la matrice è
    definita positiva. La formula del programma, valutata sugli stessi numeri,
    deve dare quel punto ogni volta che valgono le sue condizioni.
  - Minimi quadrati con più soluzioni: quadrati di combinazioni lineari intere,
    meno delle variabili o dipendenti tra loro, in cui una variabile può stare in
    un esponenziale o in un cubo. L'eliminazione con frazioni esatte dà il rango.
    L'insieme scritto deve avere tante lettere libere quante ne lascia il rango,
    e per valori a caso di quelle il gradiente deve essere zero.
  - Minimi globali: polinomi con più minimi, somme di valori assoluti, massimi di
    rette, le leggi di Laplace e di Cauchy per pochi numeri. Su una griglia fitta
    la funzione non deve mai scendere sotto il valore nei punti scritti, e deve
    superarlo in tutti gli altri.
  - Limiti: la media o la varianza di un polinomio, con i parametri della legge
    e i coefficienti che dipendono da una lettera che va all'infinito o a un
    numero. I momenti si calcolano con frazioni esatte, da formule scritte qui,
    in due punti a distanza 10^-6 e 10^-12 dal limite. Sono funzioni razionali:
    se vanno all'infinito il secondo valore è molto più grande del primo,
    altrimenti è il limite a meno di un errore piccolo. Di una risposta per casi
    si prende il caso che vale per le lettere estratte: deve essere uno solo.
  - Leggi discrete: la probabilità di un evento, o la media di una funzione con
    valori assoluti, massimi e minimi. Si somma la legge, con le lettere
    sostituite da numeri, finché ciò che resta è trascurabile.
  - Potenze: medie e varianze di somme di C y^r (ln y)^m, con y la distanza da un
    estremo di una Uniform, di una Beta con un parametro uguale a 1 o di una
    Pareto, e r una lettera. Si integra come per le medie, con numeri al posto
    delle lettere: dove valgono le condizioni della risposta il valore deve
    essere quello, dove non valgono l'integrale deve divergere.
  - Convergenze: funzioni di una o due medie campionarie, di un massimo o di un
    minimo, e somme indipendenti con una legge nota. Il valore limite è la
    funzione nei momenti esatti; la varianza limite è la forma quadratica della
    matrice delle covarianze, esatta, nel gradiente per differenze finite; la
    legge di un estremo ha per tasso la densità in quel punto, diviso la derivata.
  - Eventi periodici: la probabilità che un seno, un coseno, una tangente o una
    loro combinazione stia da una parte di una soglia, o la media di un valore
    assoluto o di un massimo. I punti in cui la condizione cambia si cercano su
    una griglia fitta e poi per bisezione, e si sommano le differenze della
    funzione di ripartizione; le medie si sommano sulla griglia.
  - Intervalli: X, \\alpha X + \\beta, |X - u| o X^2 confrontati con estremi scritti
    in lettere, sotto leggi con parametri in lettere. Le lettere si sostituiscono
    con numeri a caso e si integra la densità sull'intervallo: almeno un caso
    della risposta deve valere, e ognuno di quelli che valgono deve dare quel
    numero.
  - Misure: formule con confronti tra misure di insiemi, anche infinite,
    inclusioni, \\ll e \\perp. Si valutano, con il terzo valore "indefinito" di
    +\\infty - \\infty, in migliaia di spazi finiti: uno spazio per ogni scelta
    di quali celle hanno un punto e con quale massa. Un enunciato PROVED non deve
    avere spazi in cui non è vero; lo spazio scritto accanto a FALSE deve
    renderlo falso; una risposta mancante vuole uno spazio in cui è indefinito e
    nessuno in cui è falso.
  - Disuguaglianze tra medie: Markov, Chebyshev, Cantelli, Cauchy-Schwarz,
    Jensen e altre, applicate a funzioni a caso, spesso con un coefficiente
    cambiato, e confronti a caso tra momenti. Si calcolano le medie in
    migliaia di leggi finite, con frazioni esatte: un enunciato PROVED non deve
    avere leggi che lo smentiscono, e la legge del certificato di un FALSE deve
    smentirlo. SUSPECT è un enunciato senza risposta che una legge smentisce.
  - Momenti: le ipotesi danno i primi momenti di una legge a caso, e a volte un
    intervallo; la tesi limita una probabilità o un altro momento. Un simplesso
    scritto qui, con frazioni esatte, cerca tra le leggi su una griglia quella che
    va più lontano, e la soglia della tesi sta sotto, sopra o in quel valore. I
    controlli sono quelli delle disuguaglianze, con quella legge tra le altre.
  - Regioni: la probabilità di un evento con la lettera m in un estremo o in un
    parametro, confrontata con una soglia. La ripartizione, scritta qui in forma
    chiusa e con frazioni esatte dove si può, si valuta su una griglia e negli
    estremi della risposta: ogni punto deve stare nell'insieme se e solo se il
    confronto vale, e un enunciato PROVED non deve avere punti che lo smentiscono.

Righe stampate: BUG se la risposta è sbagliata o se il verificatore da solo
accetta un certificato con la risposta o l'enunciato alterati; SUSPECT se
l'oracolo non sa decidere; LIMIT se il programma non sa confrontare la propria
risposta con un numero (non è un errore). In fondo, quante richieste sono state
risolte.
"""
from fractions import Fraction
from math import atan, comb, cos, erfc, exp, gamma, inf, lgamma, isfinite, log, pi, sin, sqrt, sinh, cosh, e
from pathlib import Path
from statistics import NormalDist
import itertools
import random
import re
import subprocess
import sys

STEP = 1 / 32
NODES = [k * STEP for k in range(-4 * 32, 4 * 32 + 1)]
DEPTH = 8  # Decadi verso ogni punto delicato e verso l'infinito.


def tex(q):
    """Il razionale q in LaTeX."""
    q = Fraction(q)
    if q.denominator == 1:
        return str(q.numerator)
    return ("-" if q < 0 else "") + rf"\frac{{{abs(q.numerator)}}}{{{q.denominator}}}"


# --- Le leggi: LaTeX, densità k(x), sostegno, punti in cui k non è liscia. ---

def law(rng):
    """Una legge a caso: (nome, densità, sinistra, destra, punti)."""
    kind = rng.choice(["Uniform", "Uniform", "Gamma", "Beta", "N", "Pareto", "Laplace", "Cauchy", "Density"])
    half = lambda top: Fraction(rng.randint(1, 2 * top), 2)
    small = lambda: Fraction(rng.randint(1, 4), rng.randint(1, 3))
    if kind == "Uniform":
        a = Fraction(rng.randint(-3, 3), rng.randint(1, 2))
        b = a + small()
        return rf"\operatorname{{Uniform}}({tex(a)},{tex(b)})", (lambda x: 1 / float(b - a)), float(a), float(b), []
    if kind == "Gamma":
        a, s = rng.choice([Fraction(1), Fraction(2), Fraction(3), half(3)]), small()
        c = gamma(float(a)) * float(s) ** float(a)
        return rf"\operatorname{{Gamma}}({tex(a)},{tex(s)})", (lambda x: x ** float(a - 1) * exp(-x / float(s)) / c), 0.0, inf, []
    if kind == "Beta":
        a, b = (rng.choice([Fraction(1), Fraction(2), Fraction(3), Fraction(1, 2)]) for _ in range(2))
        c = gamma(float(a)) * gamma(float(b)) / gamma(float(a + b))
        return rf"\operatorname{{Beta}}({tex(a)},{tex(b)})", (lambda x: x ** float(a - 1) * (1 - x) ** float(b - 1) / c), 0.0, 1.0, []
    if kind == "N":
        m, v = Fraction(rng.randint(-2, 2)), rng.choice([Fraction(1), Fraction(4), Fraction(1, 2), Fraction(2)])
        return rf"\operatorname{{N}}({tex(m)},{tex(v)})", (lambda x: exp(-(x - float(m)) ** 2 / (2 * float(v))) / sqrt(2 * pi * float(v))), -inf, inf, [float(m)]
    if kind == "Pareto":
        c, k = small(), Fraction(rng.randint(1, 4))
        return rf"\operatorname{{Pareto}}({tex(c)},{tex(k)})", (lambda x: float(k) * float(c) ** float(k) * x ** (-float(k) - 1)), float(c), inf, []
    if kind == "Laplace":
        m, s = Fraction(rng.randint(-2, 2)), small()
        return rf"\operatorname{{Laplace}}({tex(m)},{tex(s)})", (lambda x: exp(-abs(x - float(m)) / float(s)) / (2 * float(s))), -inf, inf, [float(m)]
    if kind == "Cauchy":
        m, s = Fraction(rng.randint(-1, 1)), Fraction(rng.randint(1, 2))
        return rf"\operatorname{{Cauchy}}({tex(m)},{tex(s)})", (lambda x: float(s) / pi / (float(s) ** 2 + (x - float(m)) ** 2)), -inf, inf, [float(m)]
    p, b = rng.randint(1, 3), Fraction(rng.randint(1, 3))
    c = Fraction(p + 1) / b ** (p + 1)
    return rf"\operatorname{{Density}}({tex(c)}X^{{{p}}},0,{tex(b)})", (lambda x: float(c) * x ** p), 0.0, float(b), []


# --- Le funzioni: LaTeX in X, valore, punti in cui non è liscia. ---

def function(rng, low, high):
    """Una funzione a caso, definita quasi ovunque tra low e high."""
    c = Fraction(rng.randint(-2, 3), rng.randint(1, 2))
    t = rng.choice([Fraction(1), Fraction(2), Fraction(1, 2), Fraction(-1), Fraction(1, 3)])
    k = rng.randint(1, 3)
    shift = rf"X-{tex(c)}" if c > 0 else rf"X+{tex(-c)}" if c < 0 else "X"
    choices = [
        (rf"X^{{{k}}}", lambda x: x ** k, []),
        (rf"e^{{{tex(t)}X}}", lambda x: exp(float(t) * x), []),
        (rf"\sin({k}X)", lambda x: sin(k * x), []),
        (rf"\cos(X)", lambda x: cos(x), []),
        (rf"\left|{shift}\right|", lambda x: abs(x - float(c)), [float(c)]),
        (rf"\max({shift},0)", lambda x: max(x - float(c), 0.0), [float(c)]),
        (rf"\min(X,{tex(c)})", lambda x: min(x, float(c)), [float(c)]),
        (rf"\frac{{1}}{{1+X^{{2}}}}", lambda x: 1 / (1 + x * x), []),
        (rf"X e^{{{tex(t)}X}}", lambda x: x * exp(float(t) * x), []),
        (rf"\left|X\right| X^{{{k}}}", lambda x: abs(x) * x ** k, [0.0]),
    ]
    if low >= 0:
        choices += [
            (r"\ln(X)", lambda x: log(x), []),
            (r"\sqrt{X}", lambda x: sqrt(x), []),
            (r"\frac{1}{X}", lambda x: 1 / x, []),
            (r"\frac{1}{\sqrt{X}}", lambda x: 1 / sqrt(x), []),
            (r"X\ln(X)", lambda x: x * log(x), []),
            (rf"\frac{{1}}{{X+{k}}}", lambda x: 1 / (x + k), []),
            (r"\left|\ln(X)\right|", lambda x: abs(log(x)), [1.0]),
        ]
    first = rng.choice(choices)
    if rng.random() < 0.3:
        second, s = rng.choice(choices), rng.randint(1, 3)
        return rf"{first[0]}+{s}\left({second[0]}\right)", (lambda x: first[1](x) + s * second[1](x)), first[2] + second[2]
    return first


# --- L'oracolo. ---

def product(g, k):
    """La funzione g k; dove la densità è zero in macchina il prodotto è zero.

    Se g trabocca dove la densità non è ancora zero, il prodotto è infinito: con
    le leggi e gli esponenti della grammatica succede solo se l'integrale diverge.
    Il segno è quello di g nel primo punto più vicino a zero in cui si calcola.
    """
    def value(x):
        weight = k(x)
        if weight == 0:
            return 0.0
        size = weight
        while True:
            try:
                return g(x) * size
            except OverflowError:
                x, size = x / 2, inf
    return value


def piece(f, a, b):
    """Gli integrali della parte positiva e di quella negativa di f su [a, b]."""
    plus = minus = 0.0
    for u in NODES:
        s = pi / 2 * sinh(u)
        if abs(s) > 340:
            continue
        near = (b - a) / (1 + exp(2 * abs(s)))
        try:
            v = f(a + near if s < 0 else b - near)
        except (ValueError, ZeroDivisionError):
            continue
        w = (b - a) / 2 * (pi / 2 * cosh(u)) / cosh(s) ** 2 * STEP
        if v > 0:
            plus += v * w if w else 0.0
        elif v < 0:
            minus -= v * w if w else 0.0
    return plus, minus


def tracts(a, b, points):
    """I tratti (u, v, profondità) in cui si divide (a, b).

    Verso ogni punto delicato e verso l'infinito i tratti sono mezze decadi:
    profondità n vuol dire distanza 10^-n dal punto, o 10^n verso l'infinito.
    """
    cuts = sorted({p for p in points if a < p < b} | {p for p in (a, b) if isfinite(p)}) or [0.0]
    sides = []
    for i, p in enumerate(cuts):
        left = a if i == 0 else (cuts[i - 1] + p) / 2
        right = b if i == len(cuts) - 1 else (p + cuts[i + 1]) / 2
        sides += [(p, -1, p - left), (p, 1, right - p)]
    for p, way, reach in sides:
        for j in range(-2 * DEPTH, 2 * DEPTH):
            near, far = 10 ** (j / 2), min(10 ** ((j + 1) / 2), reach)
            if near < far:
                yield min(p + way * near, p + way * far), max(p + way * near, p + way * far), max(-j / 2, (j + 1) / 2 if far < reach else 0)


def oracle(f, a, b, points):
    """Le due parti dell'integrale di f: numeri, inf, o None se non si sa."""
    levels = (DEPTH - 4, DEPTH - 2, DEPTH)
    grown = [[0.0] * 3, [0.0] * 3]
    for u, v, depth in tracts(a, b, points):
        for part, value in zip(grown, piece(f, u, v)):
            for i, level in enumerate(levels):
                if depth <= level:
                    part[i] += value
    parts = []
    for low, middle, high in grown:
        if not isfinite(high) or (high - middle > 0.5 * (middle - low) and high - middle > 1e-3 * (1 + high)):
            parts.append(inf)
        else:
            parts.append(high if high - middle < 5e-3 * (1 + high) else None)
    return parts


# --- Il valore di una risposta scritta in LaTeX. ---

SUM = re.compile(r"\\sum_\{i=1\}\^\{n\}")
TOKEN = re.compile(r"\\left|\\right|\\,|\\cdot|\\[a-zA-Z]+|\d+|\s+|.")
EXTREMES = {r"\min_{1\le i\le n}": r"\least ", r"\max_{1\le i\le n}": r"\most "}
OVER = {"@": sum, r"\least": min, r"\most": max}


def digamma(x):
    """La derivata di ln Gamma in x > 0: si sale fino a 10 con psi(x) = psi(x+1) - 1/x, poi la serie asintotica."""
    below = 0.0
    while x < 10:
        below, x = below - 1 / x, x + 1
    y = 1 / (x * x)
    return below + log(x) - 1 / (2 * x) - y * (1 / 12 - y * (1 / 120 - y * (1 / 252 - y * (1 / 240 - y / 132))))


CALLS = {r"\digamma": digamma, r"\ln": log, r"\sin": sin, r"\cos": cos, r"\arctan": atan, r"\Gamma": gamma,
         r"\Phi": lambda x: erfc(-x / sqrt(2)) / 2, r"\probit": NormalDist().inv_cdf}


class Reader:
    """Lettore ricorsivo di espressioni numeriche in LaTeX.

    values dà il valore delle lettere, e la lista dei valori di ogni X_{i}. Una
    somma sul campione, \\sum_{i=1}^{n}, si legge come un'operazione sul
    prodotto che la segue, con la lettera "@" al posto della sua intestazione;
    il minimo e il massimo del campione, sul fattore che li segue.
    """

    def __init__(self, text, values=None):
        self.values, self.row = values or {}, None
        for long, short in EXTREMES.items():
            text = text.replace(long, short)
        text = SUM.sub("@", text).replace("_{i}", "_").replace(r"\operatorname{digamma}", r"\digamma").replace(r"\operatorname{Probit}", r"\probit")
        self.t = [m for m in TOKEN.findall(text) if m.strip() and m not in (r"\left", r"\right", r"\,")]
        self.i = 0

    def peek(self):
        return self.t[self.i] if self.i < len(self.t) else ""

    def take(self, wanted=None):
        token = self.peek()
        if wanted is not None and token != wanted:
            raise ValueError(f"expected {wanted}, got {token}")
        self.i += 1
        return token

    def total(self):
        sign = -1 if self.peek() == "-" else 1
        if self.peek() in "+-" and self.peek():
            self.take()
        value = sign * self.product()
        while self.peek() in ("+", "-"):
            value += self.product() if self.take() == "+" else -self.product()
        return value

    def product(self):
        value = self.power()
        while self.peek() and self.peek() not in ("+", "-", ")", "}", "]", "|"):
            if self.peek() == r"\cdot":
                self.take()
            value *= self.power()
        return value

    def power(self):
        value = self.atom()
        if self.peek() == "^":
            self.take()
            value **= self.group()
        return value

    def group(self):
        if self.peek() != "{":
            return self.atom()
        self.take("{")
        value = self.total()
        self.take("}")
        return value

    def atom(self):
        token = self.take()
        if token.isdigit():
            return float(token)
        if token in ("(", "{"):
            value = self.total()
            self.take(")" if token == "(" else "}")
            return value
        if token == "|":
            value = abs(self.total())
            self.take("|")
            return value
        if token == r"\frac":
            top = self.group()
            return top / self.group()
        if token == r"\sqrt" and self.peek() == "[":
            self.take("[")
            index = self.total()
            self.take("]")
            inside = self.group()
            return abs(inside) ** (1 / index) * (-1 if inside < 0 else 1)
        if token == r"\sqrt":
            return sqrt(self.group())
        if token in CALLS:
            exponent = 1
            if self.peek() == "^":
                self.take()
                exponent = self.group()
            # \ln(x)^{2} è il quadrato del logaritmo, come lo scrive il programma.
            return CALLS[token](self.atom() if self.peek() == "(" else self.power()) ** exponent
        if token in (r"\pi", "e"):
            return pi if token == r"\pi" else e
        if token in OVER:
            start, values = self.i, []
            for self.row in range(len(self.values["X"])):
                self.i = start
                values.append(self.product() if token == "@" else self.power())
            self.row = None
            return OVER[token](values)
        if self.peek() == "_" and self.row is not None:
            self.take()
            return self.values[token][self.row]
        if token in self.values and not isinstance(self.values[token], list):
            return self.values[token]
        raise ValueError(f"unknown token {token}")


def answer_value(text, values=None):
    """Il numero scritto in text, che deve essere letto per intero."""
    reader = Reader(text, values)
    value = reader.total()
    if reader.peek():
        raise ValueError(f"left over: {reader.peek()}")
    return value


# --- Il confronto. ---

def altered(certificate, word, change):
    """Il certificato con la voce esadecimale word cambiata da change."""
    def replace(match):
        text = change(bytes.fromhex(match.group(2)).decode()).encode()
        return f"\n{word} {len(text)} {text.hex()}\n"
    return re.sub(rf"\n{word} (\d+) ([0-9a-f]+)\n", replace, certificate, count=1)


# --- I massimi: richiesta, funzione da rendere massima, intervallo. ---

def curve(rng, positive):
    """Un parametro scritto con t: (LaTeX, valore, intervallo LaTeX, sinistra, destra).

    Con positive il parametro deve essere positivo; altrimenti è un numero reale.
    """
    c = Fraction(rng.randint(1, 3), rng.randint(1, 2))
    k = float(c)
    forms = [("t", lambda t: t, "t>0", 0.0, inf), (f"{tex(c)}t", lambda t: k * t, "t>0", 0.0, inf),
             ("t^{2}", lambda t: t * t, "t>0", 0.0, inf), (r"\frac{1}{t}", lambda t: 1 / t, "t>0", 0.0, inf),
             ("e^{t}", exp, r"t\in\mathbb{R}", -inf, inf), (r"\sqrt{t}", sqrt, "t>0", 0.0, inf),
             (f"t+{tex(c)}", lambda t: t + k, "t>0", 0.0, inf), ("t", lambda t: t, f"0<t<{tex(c)}", 0.0, k)]
    if not positive:
        forms = [("t", lambda t: t, r"t\in\mathbb{R}", -inf, inf), (f"t-{tex(c)}", lambda t: t - k, r"t\in\mathbb{R}", -inf, inf),
                 (f"{tex(c)}t", lambda t: k * t, r"t\in\mathbb{R}", -inf, inf), ("t", lambda t: t, f"t<{tex(c)}", -inf, k)]
    return rng.choice(forms)


def likelihood(rng):
    """Una stima di massima verosimiglianza da pochi numeri."""
    kind = rng.choice(["Gamma", "Mean", "Variance", "Laplace", "Shape", "Scale", "Uniform", "Left", "Beta", "Bin", "NegBin", "Poisson"])
    size = rng.randint(1, 4)
    parameter, value, interval, low, high = curve(rng, kind not in ("Mean", "Left"))
    a, b = Fraction(rng.randint(1, 3)), Fraction(rng.randint(1, 4), rng.randint(1, 2))
    p, q = float(a), float(b)
    if kind in ("Bin", "NegBin"):
        parameter, value, interval, low, high = rng.choice([
            ("t", lambda t: t, "0<t<1", 0.0, 1.0), ("1-t", lambda t: 1 - t, "0<t<1", 0.0, 1.0),
            (r"\frac{t}{2}", lambda t: t / 2, "0<t<1", 0.0, 1.0), (r"\frac{e^{t}}{1+e^{t}}", lambda t: 1 / (1 + exp(-t)), r"t\in\mathbb{R}", -inf, inf)])
    data = [Fraction(rng.randint(1, 12), rng.randint(1, 3)) for _ in range(size)]
    if kind in ("Bin", "NegBin", "Poisson"):
        data = [Fraction(rng.randint(0, 5)) for _ in range(size)]
    if kind == "Beta":
        data = [Fraction(rng.randint(1, 6), 7) for _ in range(size)]
    if kind in ("Mean", "Variance", "Laplace"):
        data = [x - 3 for x in data]
    if kind == "Shape":
        data = [x + b for x in data]
    if kind == "Left":
        data = [b - x for x in data]
    minus = lambda x: -inf if x <= 0 else log(x)
    laws = {
        "Gamma": (rf"\operatorname{{Gamma}}({tex(a)},{parameter})", lambda x, v: -p * log(v) - x / v),
        "Mean": (rf"\operatorname{{N}}({parameter},{tex(b)})", lambda x, v: -(x - v) ** 2 / (2 * q)),
        "Variance": (rf"\operatorname{{N}}({tex(a)},{parameter})", lambda x, v: -log(v) / 2 - (x - p) ** 2 / (2 * v)),
        "Laplace": (rf"\operatorname{{Laplace}}({tex(a)},{parameter})", lambda x, v: -log(v) - abs(x - p) / v),
        "Shape": (rf"\operatorname{{Pareto}}({tex(b)},{parameter})", lambda x, v: log(v) + v * log(q) - (v + 1) * log(x)),
        "Scale": (rf"\operatorname{{Pareto}}({parameter},{tex(a)})", lambda x, v: p * log(v) - (p + 1) * log(x) if x >= v * (1 - 1e-12) else -inf),
        "Uniform": (rf"\operatorname{{Uniform}}(0,{parameter})", lambda x, v: -log(v) if x <= v * (1 + 1e-12) else -inf),
        "Left": (rf"\operatorname{{Uniform}}({parameter},{tex(b)})", lambda x, v: -log(q - v) if v < q and x >= v - 1e-12 * (1 + abs(v)) else -inf),
        "Beta": (rf"\operatorname{{Beta}}({parameter},1)", lambda x, v: log(v) + (v - 1) * log(x)),
        "Bin": (rf"\operatorname{{Bin}}(5,{parameter})", lambda x, v: x * minus(v) + (5 - x) * minus(1 - v)),
        "NegBin": (rf"\operatorname{{NegBin}}({tex(a)},{parameter})", lambda x, v: p * minus(v) + x * minus(1 - v)),
        "Poisson": (rf"\operatorname{{Poisson}}({parameter})", lambda x, v: x * log(v) - v),
    }
    name, term = laws[kind]
    numbers = [float(x) for x in data]
    request = rf"\operatorname{{MLE}}_{{{interval}}}({','.join(map(tex, data))}\sim {name})"
    return request, (lambda t: sum(term(x, value(t)) for x in numbers)), low, high


def extremum(rng):
    """Il massimo o il minimo di una funzione di t con pochi termini."""
    bricks = [("t", lambda t: t), ("t^{2}", lambda t: t * t), (r"\ln(t)", log), (r"\frac{1}{t}", lambda t: 1 / t), ("e^{t}", exp), ("e^{-t}", lambda t: exp(-t)),
              (r"\sqrt{t}", sqrt), (r"t\ln(t)", lambda t: t * log(t)), ("t^{3}", lambda t: t ** 3)]
    (u, f), (v, g) = rng.sample(bricks, 2)
    a, b = (Fraction(rng.choice([-3, -2, -1, 1, 2, 3]), rng.randint(1, 2)) for _ in range(2))
    x, y, side = float(a), float(b), rng.choice([1, -1])
    if rng.random() < 0.3:
        text, value = rf"\left({u}\right)\left({v}\right)", lambda t: f(t) * g(t)
    else:
        text, value = rf"{tex(a)}{u}{'' if b < 0 else '+'}{tex(b)}{v}", lambda t: x * f(t) + y * g(t)
    return rf"\operatorname{{arg{'max' if side > 0 else 'min'}}}_{{t>0}}({text})", (lambda t: side * value(t)), 0.0, inf


def beaten(f, low, high, point):
    """Un punto dell'intervallo in cui f non è minore che in point, None se non c'è."""
    if not low < point < high:
        return point
    best = f(point)
    if not isfinite(best):
        return point
    scale = max(abs(point), 1e-3)
    others = [point + side * scale * 10 ** (k / 50 - 2) for k in range(301) for side in (1, -1)]
    others += [end + side * 10 ** (k / 40 - 6) for end, side in ((low, 1), (high, -1)) if isfinite(end) for k in range(300)]
    for t in others:
        if not low < t < high or abs(t - point) < 0.005 * scale:
            continue
        try:
            other = f(t)
        except (OverflowError, ValueError, ZeroDivisionError):
            continue
        if other >= best:
            return t
    return None


# --- I massimi di più variabili, o senza una formula. ---

def joint(rng):
    """Un massimo di una o due variabili: (richiesta, variabili, funzione di (punto, campione), estremi, campione).

    Il campione è una lista di numeri scritti nella richiesta, oppure None: allora
    la richiesta parla di n osservazioni, e "sign" dice da che parte stanno.
    """
    if rng.random() < 0.3:
        return (*surface(rng), [0.0])
    line, half = (-inf, inf), (0.0, inf)
    a, b = Fraction(rng.randint(1, 3)), Fraction(rng.randint(1, 5), rng.randint(1, 2))
    p, q = float(a), float(b)
    normal = lambda x, m, v: -log(v) / 2 - (x - m) ** 2 / (2 * v)
    shape = lambda x, k, s: -lgamma(k) - k * log(s) + (k - 1) * log(x) - x / s
    beta = lambda x, k, h: lgamma(k + h) - lgamma(k) - lgamma(h) + (k - 1) * log(x) + (h - 1) * log(1 - x)
    laws = [
        ("N(m,s)", r"m\in\mathbb{R},s>0", r"\operatorname{N}(m,s)", lambda x, v: normal(x, v[0], v[1]), (line, half), "any"),
        ("N(m,s^2)", r"s>0,m\in\mathbb{R}", r"\operatorname{N}(m,s^{2})", lambda x, v: normal(x, v[1], v[0] ** 2), (half, line), "any"),
        ("N(m,1/s)", r"m\in\mathbb{R},s>0", rf"\operatorname{{N}}({tex(a)}m,\frac{{1}}{{s}})", lambda x, v: normal(x, p * v[0], 1 / v[1]), (line, half), "any"),
        ("N(ct,t)", "t>0", rf"\operatorname{{N}}({tex(a)}t,{tex(b)}t)", lambda x, v: normal(x, p * v[0], q * v[0]), (half,), "any"),
        ("N(ct,t^2)", "t>0", rf"\operatorname{{N}}({tex(a)}t,{tex(b)}t^{{2}})", lambda x, v: normal(x, p * v[0], q * v[0] ** 2), (half,), "any"),
        ("Gamma(k,s)", "k>0,s>0", r"\operatorname{Gamma}(k,s)", lambda x, v: shape(x, v[0], v[1]), (half, half), "positive"),
        ("Gamma(k,1/s)", "s>0,k>0", r"\operatorname{Gamma}(k,\frac{1}{s})", lambda x, v: shape(x, v[1], 1 / v[0]), (half, half), "positive"),
        ("Gamma(k,s/k)", "k>0,s>0", r"\operatorname{Gamma}(k,\frac{s}{k})", lambda x, v: shape(x, v[0], v[1] / v[0]), (half, half), "positive"),
        ("Gamma(k,b)", "k>0", rf"\operatorname{{Gamma}}(k,{tex(b)})", lambda x, v: shape(x, v[0], q), (half,), "positive"),
        ("Gamma(ak,b/k)", "k>0", rf"\operatorname{{Gamma}}({tex(a)}k,\frac{{{tex(b)}}}{{k}})", lambda x, v: shape(x, p * v[0], q / v[0]), (half,), "positive"),
        ("Beta(k,b)", "k>0", rf"\operatorname{{Beta}}(k,{tex(b)})", lambda x, v: beta(x, v[0], q), (half,), "share"),
        ("Beta(b,k)", "k>0", rf"\operatorname{{Beta}}({tex(b)},k)", lambda x, v: beta(x, q, v[0]), (half,), "share"),
        ("Uniform(a,b)", r"a\in\mathbb{R},b>a", r"\operatorname{Uniform}(a,b)", lambda x, v: -log(v[1] - v[0]) if v[0] < v[1] and v[0] - 1e-12 <= x <= v[1] + 1e-12 else -inf, (line, line), "any"),
        ("Pareto(a,b)", "a>0,b>0", r"\operatorname{Pareto}(a,b)", lambda x, v: log(v[1]) + v[1] * log(v[0]) - (v[1] + 1) * log(x) if x >= v[0] * (1 - 1e-12) else -inf, (half, half), "positive"),
    ]
    _, interval, name, term, ends, side = rng.choice(laws)
    sample = None if rng.random() < 0.6 else observations(rng, side, rng.randint(2, 4))
    data = "X_{1},\\ldots,X_{n}" if sample is None else ",".join(map(tex, sample))
    return (rf"\operatorname{{MLE}}_{{{interval}}}({data}\sim {name})", [c for c in re.findall(r"[a-z](?=>|\\in)", interval)],
            lambda v, xs: sum(term(x, v) for x in xs), ends, side if sample is None else [float(x) for x in sample])


def observations(rng, side, size):
    """size osservazioni: numeri qualunque, positivi, o tra 0 e 1."""
    if side == "share":
        return [Fraction(rng.randint(1, 8), 9) for _ in range(size)]
    return [Fraction(rng.randint(1, 15), rng.randint(1, 3)) - (4 if side == "any" else 0) for _ in range(size)]


def surface(rng):
    """Una funzione di x e y: (richiesta, variabili, funzione, estremi)."""
    a, b, c, d = (Fraction(rng.randint(1, 4), rng.randint(1, 2)) for _ in range(4))
    e_, f_, g_, h_ = map(float, (a, b, c, d))
    line, half = (-inf, inf), (0.0, inf)
    k = rng.choice([-3, -2, -1, 1, 2, 3])
    name, interval, text, value, ends = rng.choice([
        ("argmin", r"x\in\mathbb{R},y\in\mathbb{R}", rf"{tex(a)}x^{{2}}+{tex(b)}y^{{2}}+({k})xy-{tex(c)}x+{tex(d)}y", lambda x, y: e_ * x * x + f_ * y * y + k * x * y - g_ * x + h_ * y, (line, line)),
        ("argmin", "x>0,y>0", rf"{tex(a)}x+{tex(b)}y+\frac{{{tex(c)}}}{{xy}}", lambda x, y: e_ * x + f_ * y + g_ / (x * y), (half, half)),
        ("argmin", "x>0,y>0", rf"{tex(a)}x+\frac{{{tex(b)}y}}{{x}}+\frac{{{tex(c)}}}{{y}}", lambda x, y: e_ * x + f_ * y / x + g_ / y, (half, half)),
        ("argmax", "x>0,y>0", rf"{tex(a)}\ln(x)+{tex(b)}\ln(y)-{tex(c)}x-{tex(d)}xy", lambda x, y: e_ * log(x) + f_ * log(y) - g_ * x - h_ * x * y, (half, half)),
        ("argmin", r"x\in\mathbb{R},y\in\mathbb{R}", rf"{tex(a)}e^{{x}}+{tex(b)}e^{{y-x}}-{tex(c)}y", lambda x, y: e_ * exp(x) + f_ * exp(y - x) - g_ * y, (line, line)),
        ("argmax", "x>0", rf"{tex(a)}\ln(x)-{tex(b)}x^{{2}}+({k})x", lambda x: e_ * log(x) - f_ * x * x + k * x, (half,)),
        ("argmin", "x>0", rf"{tex(a)}x^{{3}}+{tex(b)}x-{tex(c)}\ln(x)", lambda x: e_ * x ** 3 + f_ * x - g_ * log(x), (half,)),
        ("argmin", "x>0", rf"{tex(a)}x+x\ln(x)+\frac{{{tex(c)}}}{{x}}", lambda x: e_ * x + x * log(x) + g_ / x, (half,)),
    ])
    side = 1 if name == "argmax" else -1
    return rf"\operatorname{{{name}}}_{{{interval}}}({text})", re.findall(r"[a-z](?=>|\\in)", interval), lambda v, _: side * value(*v), ends


def root(left, right, name, values):
    """La lettera name in cui left = right, per bisezione tra 10^-9 e 10^9; None se i due estremi hanno lo stesso segno."""
    gap = lambda t: answer_value(left, {**values, name: t}) - answer_value(right, {**values, name: t})
    low, high = -9.0, 9.0
    down = gap(10 ** low) < 0
    if down == (gap(10 ** high) < 0):
        return None
    for _ in range(80):
        middle = (low + high) / 2
        low, high = (middle, high) if (gap(10 ** middle) < 0) == down else (low, middle)
    return 10 ** low


def located(answer, values):
    """Le coordinate scritte in answer con i valori delle lettere: un numero, una lista o l'unico elemento di un insieme."""
    unique = re.fullmatch(r"\\\{(.+)\\mid (?:([a-z])>0,)?(.+?)=(.+)\\\}", answer)
    if unique:
        shown, name, left, right = unique.groups()
        name = name or shown[0]
        at = root(left, right, name, values)
        if at is None:
            return None
        values, answer = {**values, name: at}, shown if shown[0] == "(" else name
    return [answer_value(a, values) for a in (pieces(answer[1:-1]) if answer[0] == "(" and len(pieces(answer)) == 1 and len(pieces(answer[1:-1])) > 1 else [answer])]


def surpassed(rng, f, ends, point):
    """Un punto in cui f non è minore che in point, None se non c'è tra quelli provati."""
    if not all(low < t < high for (low, high), t in zip(ends, point)):
        return point
    best = f(point)
    if not isfinite(best):
        return point
    for k in range(600):
        reach = 10 ** rng.uniform(-1.7, 1.5)
        other = [t * exp(rng.gauss(0, 1) * min(reach, 5)) if low == 0 else t + rng.gauss(0, 1) * reach * (0.1 + abs(t)) for (low, _), t in zip(ends, point)]
        if k % 3 == 0:
            only = rng.randrange(len(point))
            other = [u if i == only else t for i, (u, t) in enumerate(zip(other, point))]
        if max(abs(u - t) / (0.1 + abs(t)) for u, t in zip(other, point)) < 0.005:
            continue
        try:
            if f(other) >= best:
                return other
        except (OverflowError, ValueError, ZeroDivisionError):
            continue
    return None


def joints(engine, checker, seed, count, work):
    """Genera i massimi di più variabili, li confronta con l'oracolo e falsifica i certificati."""
    rng = random.Random(1000003 * seed + 7)
    cases = [joint(rng) for _ in range(count)]
    lines, text = run_engine(engine, work, f"joint_{seed}", [c[0] for c in cases])
    bugs = solved = limits = points = 0
    for i, (request, names, f, ends, sample) in enumerate(cases, 1):
        found = re.match(r"SOLVED (.*?): (.+)$", lines.get(i, ""))
        if not found:
            bugs += i not in lines
            limits += 1
            print(f"{'BUG no answer' if i not in lines else 'LIMIT ' + lines[i][:12]} for {request}")
            continue
        solved += 1
        answer, _, condition = found.group(2).partition(r"\quad\text{for }")
        for size in (2, 3, 5, 8) if isinstance(sample, str) else (0,):
            data = [float(x) for x in observations(rng, sample, size)] if size else sample
            values = {"n": len(data), "X": data}
            if condition and not all(answer_value(part.removesuffix(">0"), values) > 1e-9 for part in pieces(condition)):
                continue
            points += 1
            at = located(answer, values)
            better = at and surpassed(rng, lambda v: f(v, data), ends, at)
            if not at or len(at) != len(names) or better:
                bugs += 1
                print(f"BUG {request} at {answer}: {at} on {data}; not smaller at {better}")
                break
        if "certificate checked" not in found.group(1):
            bugs += 1
            print(f"BUG no certificate for {request}")

    # I certificati falsificati: una coordinata o l'equazione spostata, il minimo
    # al posto del massimo, la prima variabile eliminata per ultima.
    blocks = [b + "\nend\n" for b in re.split(r"\nend\n", text) if b.strip().startswith("certificate maximum")]
    shift = lambda a: re.sub(r"(\\\}|\))?(\\quad.*)?$", lambda m: rf"+\frac{{1}}{{1000}}{m.group(0)}", a, count=1)
    forged = [altered(altered(b, "value", shift), "answer", shift) for b in blocks]
    forged += [altered(b, "source", lambda s: s.replace("argmax", "@").replace("argmin", "argmax").replace("@", "argmin")) for b in blocks if "\nstatistic" not in b and b"arg" in bytes.fromhex(re.search(r"source \d+ ([0-9a-f]+)", b).group(1))]
    forged += [re.sub(r"\nat (.+)\n", r"\nat (+ \1 1)\n", b, count=1) for b in blocks if "\nat " in b]
    wrong = accepted_by(checker, work / f"forged_joint_{seed}.cert", forged)
    replayed = accepted_by(checker, work / f"replay_joint_{seed}.cert", blocks)
    bugs += len(wrong)
    for k in wrong:
        print(f"BUG forged certificate accepted: {bytes.fromhex(re.search(r'source [0-9]+ ([0-9a-f]+)', forged[k - 1]).group(1)).decode()}")
    print(f"seed {seed}: {count} joint maxima, {solved} solved, {points} samples compared, {bugs} BUG, {limits} LIMIT; "
          f"replayed {len(replayed)} of {len(blocks)}, forged {len(forged)}, accepted forgeries {len(wrong)}")


# --- I minimi quadrati. ---

def quadratic(rng):
    """Una richiesta: (LaTeX, variabili, funzione dei valori delle lettere e del punto)."""
    names = rng.choice(["m", "ab", "ab", "abc"])
    side, blocks = rng.choice([1, 1, 1, -1]), []
    bricks = [("", lambda s, i: 1), ("X_{i}", lambda s, i: s["X"][i]), ("X_{i}^{2}", lambda s, i: s["X"][i] ** 2),
              ("Z_{i}", lambda s, i: s["Z"][i]), (r"X_{i}Z_{i}", lambda s, i: s["X"][i] * s["Z"][i])]
    factors = [("", lambda s: 1), (r"\frac{1}{n}", lambda s: Fraction(1, len(s["X"]))), ("2", lambda s: 2), (r"\frac{1}{2n}\cdot", lambda s: Fraction(1, 2 * len(s["X"])))]
    for _ in range(rng.choice([1, 1, 1, 2])):
        chosen, (front, by) = rng.sample(bricks, len(names)), rng.choice(factors)
        weight = rng.random() < 0.25
        target, aim = rng.choice([("Y_{i}", lambda s, i: s["Y"][i]), ("X_{i}^{2}", lambda s, i: s["X"][i] ** 2), ("1", lambda s, i: 1)])
        text = rf"{front}\sum_{{i=1}}^{{n}}{'W_{i}' if weight else ''}({target}{''.join(f'-{v}{b[0]}' for v, b in zip(names, chosen))})^{{2}}"
        blocks.append((text, lambda s, v, chosen=chosen, by=by, weight=weight, aim=aim: by(s) * sum(
            (s["W"][i] if weight else 1) * (aim(s, i) - sum(x * b[1](s, i) for x, b in zip(v, chosen))) ** 2 for i in range(len(s["X"])))))
    if rng.random() < 0.3:
        low, high, power = rng.randint(0, 2), rng.randint(3, 5), rng.randint(1, 3)
        text = rf"\sum_{{j={low}}}^{{{high}}}(j^{{{power}}}{''.join(f'-{v}' + ('' if not k else 'j' if k == 1 else 'j^{2}') for k, v in enumerate(names))})^{{2}}"
        blocks = blocks[:rng.randint(0, 1)] + [(text, lambda s, v: sum((j ** power - sum(x * j ** k for k, x in enumerate(v))) ** 2 for j in range(low, high + 1)))]
    for k, v in enumerate(names):
        if rng.random() < 0.25:
            blocks.append((f"k{v}^{{2}}", lambda s, x, k=k: s["k"] * x[k] ** 2))
        if rng.random() < 0.2:
            blocks.append((f"h{v}", lambda s, x, k=k: s["h"] * x[k]))
    subscript = rf"{names}\in\mathbb{{R}}" if len(names) == 1 else rf"({','.join(names)})\in\mathbb{{R}}^{{{len(names)}}}"
    body = "+".join(b[0] for b in blocks) if side > 0 else "-" + "-".join(b[0] for b in blocks)
    return rf"\operatorname{{arg{'min' if side > 0 else 'max'}}}_{{{subscript}}}({body})", names, lambda s, v: sum(b[1](s, v) for b in blocks)


def least(f, size):
    """Il punto di minimo di f, di secondo grado in size variabili; None se la matrice non è definita positiva."""
    unit = lambda *on: [on.count(k) for k in range(size)]
    zero = f(unit())
    matrix = [[f(unit(i, j)) - f(unit(i)) - f(unit(j)) + zero for j in range(size)] for i in range(size)]
    row = [matrix[i] + [matrix[i][i] / Fraction(2) - f(unit(i)) + zero] for i in range(size)]
    for k in range(size):
        if row[k][k] <= 0:
            return None
        row[k] = [Fraction(x) / row[k][k] for x in row[k]]
        for i in range(k + 1, size):
            row[i] = [x - row[i][k] * y for x, y in zip(row[i], row[k])]
    for k in range(size - 1, -1, -1):
        for i in range(k):
            row[i] = [x - row[i][k] * y for x, y in zip(row[i], row[k])]
    return [r[size] for r in row]


def pieces(text):
    """text diviso alle virgole fuori dalle parentesi."""
    parts, depth = [""], 0
    for x in text:
        depth += (x in "({") - (x in ")}")
        parts = parts + [""] if x == "," and not depth else parts[:-1] + [parts[-1] + x]
    return parts


def squares(engine, checker, seed, count, work):
    """Genera i minimi quadrati, li confronta con l'oracolo e falsifica i certificati."""
    rng = random.Random(1000003 * seed + 2)
    cases = [quadratic(rng) for _ in range(count)]
    lines, text = run_engine(engine, work, f"squares_{seed}", [c[0] for c in cases])
    bugs = solved = limits = points = 0
    for i, (request, names, f) in enumerate(cases, 1):
        samples = [{"n": size, **{x: [Fraction(rng.randint(-6, 6), rng.randint(1, 2)) for _ in range(size)] for x in "XYZW"},
                    "k": Fraction(rng.randint(-3, 9), 2), "h": Fraction(rng.randint(-4, 4))} for size in (3, 4, 5, 6, 7, 8)]
        true = [least(lambda v, s=s: f(s, v), len(names)) for s in samples]
        found = re.match(r"SOLVED (.*?): (.+)$", lines.get(i, ""))
        if not found:
            bad = i not in lines
            bugs += bad
            limits += any(true)
            if bad or any(true):
                print(f"{'BUG no answer' if bad else 'LIMIT ' + lines[i][:12]} for {request}")
            continue
        solved += 1
        answer, _, condition = found.group(2).partition(r"\quad\text{for }")
        coordinates = pieces(answer[1:-1]) if len(names) > 1 else [answer]
        for s, right in zip(samples, true):
            values = {k: v if isinstance(v, int) else [float(x) for x in v] if isinstance(v, list) else float(v) for k, v in s.items()}
            holds = all(answer_value(part.removesuffix(">0"), values) > 1e-9 for part in pieces(condition)) if condition else True
            if not holds:
                limits += right is not None
                if right is not None:
                    print(f"LIMIT {request}: a minimum where the condition {condition} fails")
                continue
            points += 1
            if right is None or any(abs(answer_value(a, values) - r) > 1e-6 * (1 + abs(r)) for a, r in zip(coordinates, right)):
                bugs += 1
                print(f"BUG {request} at {answer}; the oracle says {right}")
                break
        if "certificate checked" not in found.group(1):
            bugs += 1
            print(f"BUG no certificate for {request}")

    # I certificati falsificati: il punto spostato, il massimo al posto del minimo,
    # un peso cambiato di segno.
    blocks = [b + "\nend\n" for b in re.split(r"\nend\n", text) if b.strip().startswith("certificate completed-squares")]
    shift = lambda a: re.sub(r"\)?(\\quad.*)?$", lambda m: rf"+\frac{{1}}{{1000}}{m.group(0)}", a, count=1)
    forged = [altered(altered(b, "value", shift), "answer", shift) for b in blocks]
    forged += [altered(b, "source", lambda s: s.replace("argmax", "@").replace("argmin", "argmax").replace("@", "argmin")) for b in blocks]
    forged += [re.sub(r"\nweight (.+)\n", r"\nweight (neg \1)\n", b, count=1) for b in blocks]
    wrong = accepted_by(checker, work / f"forged_squares_{seed}.cert", forged)
    replayed = accepted_by(checker, work / f"replay_squares_{seed}.cert", blocks)
    bugs += len(wrong)
    for k in wrong:
        print(f"BUG forged certificate accepted: {bytes.fromhex(re.search(r'source [0-9]+ ([0-9a-f]+)', forged[k - 1]).group(1)).decode()}")
    print(f"seed {seed}: {count} least squares, {solved} solved, {points} samples compared, {bugs} BUG, {limits} LIMIT; "
          f"replayed {len(replayed)}, forged {len(forged)}, accepted forgeries {len(wrong)}")


# --- I minimi quadrati con più soluzioni. ---

def deficient(rng):
    """Una richiesta: (LaTeX, variabili, funzioni delle variabili, righe intere, termini noti, pesi)."""
    names = "abcdfgh"[:rng.randint(2, 6)]
    bricks = [("{}", lambda x: x), ("{}", lambda x: x), ("{}", lambda x: x), ("e^{{{}}}", exp), ("{}^{{3}}", lambda x: x ** 3)]
    chosen = [rng.choice(bricks) for _ in names]
    rows = [[rng.choice([-2, -1, 0, 0, 1, 1, 2]) for _ in names] for _ in range(rng.randint(1, len(names) + 1))]
    if len(rows) > 1 and rng.random() < 0.5:
        rows.append([x + y for x, y in zip(rows[0], rows[1])])
    rows = [r if any(r) else [1] + r[1:] for r in rows]
    aims, weights = [rng.randint(-4, 6) for _ in rows], [rng.choice([1, 1, 2, 3]) for _ in rows]
    side = rng.choice([1, 1, -1])
    text = ""
    for r, aim, weight in zip(rows, aims, weights):
        inside = "".join(f"{x:+d}{form.format(v)}" for x, v, (form, _) in zip(r, names, chosen) if x)
        text += f"{'+' if side > 0 else '-'}{weight}({aim}{inside})^{{2}}"
    request = rf"\operatorname{{arg{'min' if side > 0 else 'max'}}}_{{({','.join(names)})\in\mathbb{{R}}^{{{len(names)}}}}}({text.lstrip('+')})"
    return request, names, [f for _, f in chosen], rows, aims, weights


def rank(rows):
    """Il rango di righe intere, con l'eliminazione esatta."""
    rows, found = [[Fraction(x) for x in r] for r in rows], 0
    for k in range(len(rows[0])):
        pivot = next((i for i in range(found, len(rows)) if rows[i][k]), None)
        if pivot is None:
            continue
        rows[found], rows[pivot] = rows[pivot], rows[found]
        for i in range(found + 1, len(rows)):
            by = rows[i][k] / rows[found][k]
            rows[i] = [x - by * y for x, y in zip(rows[i], rows[found])]
        found += 1
    return found


def sets(engine, checker, seed, count, work):
    """Genera minimi quadrati con più soluzioni, controlla rango e gradiente e falsifica i certificati."""
    rng = random.Random(1000003 * seed + 6)
    cases = [deficient(rng) for _ in range(count)]
    lines, text = run_engine(engine, work, f"sets_{seed}", [c[0] for c in cases])
    bugs = solved = wide = 0
    for i, (request, names, forms, rows, aims, weights) in enumerate(cases, 1):
        found = re.match(r"SOLVED (.*?): (.+)$", lines.get(i, ""))
        if not found:
            bugs += i not in lines
            if i not in lines:
                print(f"BUG no answer for {request}")
            continue
        solved += 1
        answer, free = found.group(2), []
        if answer.startswith(r"\{"):
            answer, _, letters = answer[2:-2].partition(r" \mid ")
            free = [x.strip()[0] for x in pieces(letters)]
        wide += bool(free)
        good = "certificate checked" in found.group(1) and len(free) == len(names) - rank(rows) and len(set(free)) == len(free)
        for _ in range(8):
            values = {x: rng.uniform(-3, 3) for x in free}
            try:
                point = [f(answer_value(x.strip(), values)) for x, f in zip(pieces(answer[1:-1]), forms)]
            except (ValueError, OverflowError, KeyError):
                good = False
                break
            rest = [w * (a + sum(x * y for x, y in zip(r, point))) for r, a, w in zip(rows, aims, weights)]
            size = 1 + max(map(abs, point))
            good &= all(abs(sum(r[k] * y for r, y in zip(rows, rest))) < 1e-7 * size * len(rows) for k in range(len(names)))
            good &= all(abs(answer_value(x.strip(), values) - values[v]) < 1e-9 for x, v in zip(pieces(answer[1:-1]), names) if v in free)
        if not good:
            bugs += 1
            print(f"BUG {request} at {found.group(2)}, rank {rank(rows)}")

    # Una coordinata spostata, il massimo al posto del minimo, un peso negativo.
    blocks = [b + "\nend\n" for b in re.split(r"\nend\n", text) if b.strip().startswith("certificate completed-squares")]
    shift = lambda a: re.sub(r"\(", r"(1+", a, count=1)
    forged = [altered(altered(b, "value", shift), "answer", shift) for b in blocks]
    forged += [altered(b, "source", lambda s: s.replace("argmax", "@").replace("argmin", "argmax").replace("@", "argmin")) for b in blocks]
    forged += [re.sub(r"\nweight (.+)\n", r"\nweight (neg \1)\n", b, count=1) for b in blocks]
    wrong = accepted_by(checker, work / f"forged_sets_{seed}.cert", forged)
    replayed = accepted_by(checker, work / f"replay_sets_{seed}.cert", blocks)
    bugs += len(wrong)
    for k in wrong:
        print(f"BUG forged certificate accepted: {bytes.fromhex(re.search(r'source [0-9]+ ([0-9a-f]+)', forged[k - 1]).group(1)).decode()}")
    print(f"seed {seed}: {count} least squares with integer rows, {solved} solved, {wide} with free variables, {bugs} BUG; "
          f"replayed {len(replayed)}, forged {len(forged)}, accepted forgeries {len(wrong)}")


# --- I minimi globali di una funzione di una variabile. ---

def landscape(rng):
    """Una richiesta: (LaTeX, funzione da rendere minima, intervallo)."""
    kind = rng.choice(["quartic", "product", "absolute", "absolute", "lines", "Laplace", "Laplace", "Cauchy", "sum"])
    signed = lambda x: f"{'-' if x < 0 else '+'}{tex(abs(x))}"
    distance = lambda a: rf"\left|t{signed(-a)}\right|" if a else r"\left|t\right|"
    if kind in ("Laplace", "Cauchy"):
        data = [rng.randint(-5, 6) for _ in range(rng.randint(1, 5) if kind == "Laplace" else 2)]
        scale = rng.randint(1, 3)
        request = rf"\operatorname{{MLE}}_{{t\in\mathbb{{R}}}}({','.join(map(str, data))}\sim\operatorname{{{kind}}}(t,{scale}))"
        term = (lambda d: abs(d)) if kind == "Laplace" else (lambda d: log(1 + (d / scale) ** 2))
        return request, (lambda t: sum(term(x - t) for x in data)), -inf, inf
    if kind == "quartic":
        # La primitiva di un multiplo di (t-a)(t-b)(t-c).
        a, b, c = (rng.randint(-3, 3) for _ in range(3))
        text = rf"3t^{{4}}{signed(-4 * (a + b + c))}t^{{3}}{signed(6 * (a * b + b * c + a * c))}t^{{2}}{signed(-12 * a * b * c)}t"
        value = lambda t: 3 * t ** 4 - 4 * (a + b + c) * t ** 3 + 6 * (a * b + b * c + a * c) * t ** 2 - 12 * a * b * c * t
    elif kind == "product":
        roots = [rng.randint(-3, 4) for _ in range(rng.randint(1, 3))]
        text = "".join(rf"(t{signed(-a)})^{{2}}" for a in roots)
        def value(t):
            product = 1.0
            for a in roots:
                product *= (t - a) ** 2
            return product
    elif kind == "absolute":
        parts = [(rng.randint(1, 3), rng.randint(-5, 6)) for _ in range(rng.randint(1, 4))]
        text = "+".join(f"{w}{distance(a)}" for w, a in parts)
        value = lambda t: sum(w * abs(t - a) for w, a in parts)
    elif kind == "lines":
        parts = [(rng.choice([-3, -2, -1, 1, 2, 3]), rng.randint(-5, 5)) for _ in range(2)]
        text = rf"\max({','.join(f'{m}t{signed(q)}' for m, q in parts)})"
        value = lambda t: max(m * t + q for m, q in parts)
    else:
        last, power = rng.randint(2, 5), rng.choice([2, 4])
        text = rf"\sum_{{j=1}}^{{{last}}}(t-j)^{{{power}}}" if rng.random() < 0.5 else rf"\sum_{{j=1}}^{{{last}}}\left|t-j\right|"
        value = (lambda t: sum((t - j) ** power for j in range(1, last + 1))) if "|" not in text else (lambda t: sum(abs(t - j) for j in range(1, last + 1)))
    low, high = -inf, inf
    interval = r"t\in\mathbb{R}"
    if rng.random() < 0.3:
        low = rng.randint(-4, 2)
        high = low + rng.randint(1, 6)
        interval = f"{low}<t<{high}"
    return rf"\operatorname{{argmin}}_{{{interval}}}({text})", value, low, high


def tracts_of(answer):
    """Gli intervalli chiusi, anche di un punto solo, di cui è fatta la risposta."""
    if answer.startswith("["):
        a, b = pieces(answer[1:-1])
        return [(answer_value(a), answer_value(b))]
    if not answer.startswith(r"\{"):
        return [(answer_value(answer),) * 2]
    found = []
    for part in answer[2:-2].partition(r"\mid ")[2].split(r" \lor "):
        sides = re.split(r"\s*(?:=|<|\\le)\s*", part)
        if len(sides) == 2:
            found.append((answer_value(sides[1]),) * 2)
        else:
            found.append((answer_value(sides[0]), answer_value(sides[2])))
    return found


def extrema(engine, checker, seed, count, work):
    """Genera i minimi globali, li confronta con una griglia e falsifica i certificati."""
    rng = random.Random(1000003 * seed + 7)
    cases = [landscape(rng) for _ in range(count)]
    lines, text = run_engine(engine, work, f"extrema_{seed}", [c[0] for c in cases])
    bugs = solved = several = 0
    for i, (request, f, low, high) in enumerate(cases, 1):
        found = re.match(r"SOLVED (.*?): (.+)$", lines.get(i, ""))
        if not found:
            bugs += i not in lines
            if i not in lines:
                print(f"BUG no answer for {request}")
            continue
        solved += 1
        parts = tracts_of(found.group(2))
        several += len(parts) > 1 or parts[0][0] < parts[0][1]
        inside = [a + (b - a) * k / 10 for a, b in parts for k in (range(1, 10) if a < b else [0])]
        value = f(inside[0])
        slack = 1e-9 * (1 + abs(value))
        good = "certificate checked" in found.group(1) and all(low < t < high and abs(f(t) - value) < slack for t in inside)
        grid = [k / 64 for k in range(-64 * 16, 64 * 16 + 1)] + [t + side * 10 ** -k for a, b in parts for t in (a, b) for side in (1, -1) for k in (1, 2, 3)]
        # Vicino a un minimo piatto la differenza si perde nell'arrotondamento.
        for t in grid:
            if not low < t < high:
                continue
            far = all(t < a - 0.02 or t > b + 0.02 for a, b in parts)
            if f(t) < value - slack or (far and f(t) <= value + 1e-13 * (1 + abs(value))):
                good = False
                print(f"  {t} has the value {f(t)} against {value}")
                break
        if not good:
            bugs += 1
            print(f"BUG {request} at {found.group(2)}")

    # Il punto spostato, il massimo al posto del minimo, un altro testimone.
    starts = [m.start() for m in re.finditer(r"^certificate global-extremum$", text, re.M)] + [len(text)]
    blocks = [re.split(r"(?<=\nend\n)\s*(?=certificate (?:maximum|completed-squares))", text[a:b])[0] for a, b in zip(starts, starts[1:])]
    shift = lambda a: re.sub(r"^(\[?)", r"\g<1>1+", a, count=1) if not a.startswith(r"\{") else a.replace(" = ", " = 1+", 1).replace(r" \le t", r"+1 \le t", 1)
    forged = [altered(altered(b, "value", shift), "answer", shift) for b in blocks]
    forged += [altered(b, "source", lambda s: s.replace("argmin", "argmax")) for b in blocks if b"argmin" in bytes.fromhex(re.search(r"source \d+ ([0-9a-f]+)", b).group(1))]
    forged += [re.sub(r"\nwitness (.+)\n", r"\nwitness (+ 40 \1)\n", b) for b in blocks]
    wrong = accepted_by(checker, work / f"forged_extrema_{seed}.cert", forged)
    replayed = accepted_by(checker, work / f"replay_extrema_{seed}.cert", blocks)
    bugs += len(wrong)
    for k in wrong:
        print(f"BUG forged certificate accepted: {bytes.fromhex(re.search(r'source [0-9]+ ([0-9a-f]+)', forged[k - 1]).group(1)).decode()}")
    print(f"seed {seed}: {count} global extrema, {solved} solved, {several} at more than one point, {bugs} BUG; "
          f"global-extremum certificates {len(blocks)}, replayed {len(replayed)}, forged {len(forged)}, accepted forgeries {len(wrong)}")


# --- I limiti: ogni pezzo è una coppia (LaTeX, funzione delle lettere). ---

def approach(rng):
    """Il punto: (lettera, testo del limite, i due valori vicini al punto)."""
    small = (Fraction(1, 10 ** 6), Fraction(1, 10 ** 12))
    kind = rng.random()
    if kind < 0.6:
        return "n", r"\infty", [1 / h for h in small]
    if kind < 0.8:
        return "t", "0^{+}", list(small)
    side = rng.choice([1, -1])
    return "t", rng.choice(["1", "1^{+}" if side > 0 else "1^{-}"]), [1 + side * h for h in small]


def parameter(rng, v, role):
    """Un parametro nella lettera v: positivo, una probabilità, un numero intero di prove o un reale."""
    pick = lambda *options: rng.choice(options)
    if role == "size":
        return pick(("n", lambda s: s["n"]), ("2n+1", lambda s: 2 * s["n"] + 1), ("m", lambda s: s["m"])) if v == "n" else pick(("m", lambda s: s["m"]), ("5", lambda s: 5))
    if role == "share":
        common = [("p", lambda s: s["p"]), (r"\frac{1}{3}", lambda s: Fraction(1, 3))]
        if v == "n":
            return pick(*common, (r"\frac{k}{n}", lambda s: s["k"] / s["n"]), (r"\frac{n}{n+1}", lambda s: s["n"] / (s["n"] + 1)))
        return pick(*common, (r"\frac{t}{2}", lambda s: s["t"] / 2), (r"\frac{t}{t+1}", lambda s: s["t"] / (s["t"] + 1)))
    if role == "positive":
        return pick((v, lambda s: s[v]), ("a", lambda s: s["a"]), ("2", lambda s: 2), (rf"{v}+b", lambda s: s[v] + s["b"]), (rf"\frac{{a}}{{{v}}}", lambda s: s["a"] / s[v]),
                    (rf"\frac{{{v}}}{{2}}", lambda s: s[v] / 2), (rf"1+\frac{{1}}{{{v}}}", lambda s: 1 + 1 / s[v]))
    return pick(("c", lambda s: s["c"]), ("0", lambda s: 0), ("1", lambda s: 1), (rf"\frac{{1}}{{{v}}}", lambda s: 1 / s[v]), (v, lambda s: s[v]))


def raw_moments(kind, a, b):
    """I momenti E[X^0..X^6] della legge kind(a, b), in frazioni esatte."""
    top = range(7)
    if kind in ("Bin", "Poisson"):
        # E[X(X-1)...(X-k+1)] è n(n-1)...(n-k+1) p^k, o lambda^k; i numeri di
        # Stirling di seconda specie danno le potenze.
        falling, stirling = [Fraction(1)], [[1]]
        for k in range(6):
            falling.append(falling[-1] * ((a - k) * b if kind == "Bin" else a))
            row = stirling[-1] + [0]
            stirling.append([0] + [row[j] * j + row[j - 1] for j in range(1, len(row))])
        return [sum(s * falling[j] for j, s in enumerate(stirling[k])) for k in top]
    out = [Fraction(1)]
    if kind == "Uniform":
        return [sum(a ** j * b ** (k - j) for j in range(k + 1)) / Fraction(k + 1) for k in top]
    for k in range(6):
        if kind == "Gamma":
            out.append(out[-1] * (a + k) * b)
        elif kind == "Beta":
            out.append(out[-1] * (a + k) / (a + b + k))
        else:
            out.append(a * out[-1] + (k * b * out[-2] if k else 0))
    return out


def tail(rng):
    """Un limite a caso: (richiesta, funzione delle lettere, lettera, i due valori vicini)."""
    v, where, near = approach(rng)
    kind = rng.choice(["Bin", "Bin", "Poisson", "Gamma", "Beta", "Uniform", "N"])
    first = parameter(rng, v, {"Bin": "size", "Uniform": "real", "N": "real"}.get(kind, "positive"))
    second = parameter(rng, v, "share" if kind == "Bin" else "positive")
    if kind == "Uniform":
        low, width = first, second
        second = (rf"{low[0]}+{width[0]}", lambda s: low[1](s) + width[1](s))
    text = first[0] if kind == "Poisson" else f"{first[0]},{second[0]}"

    # g = c_0 + c_1 X + c_2 X^2, oppure (X - c_0)^2, con coefficienti che
    # possono dipendere da v.
    scale = parameter(rng, v, "real")
    if rng.random() < 0.3:
        body, poly = rf"(X-{scale[0]})^{{2}}" if scale[0][0] != "0" else "X^{2}", lambda s: [scale[1](s) ** 2, -2 * scale[1](s), 1]
    else:
        slope = rng.choice([("X", lambda s: 1), (rf"\frac{{X}}{{{v}}}", lambda s: 1 / s[v]), (rf"{v}X", lambda s: s[v])])
        square = rng.choice([("", 0), ("", 0), ("+X^{2}", 1)])
        body, poly = f"{slope[0]}{square[0]}+{scale[0]}", lambda s: [scale[1](s), slope[1](s), square[1]]
    # Un quarto delle volte il primo termine è c per la lettera che cresce: il
    # segno del limite dipende da c.
    if v == "n" and rng.random() < 0.3:
        kind, first, second = "N", ("c", lambda s: s["c"]), parameter(rng, v, "share")
        text, body = f"{first[0]},{second[0]}", f"{v}X+{scale[0]}"
        poly = lambda s: [scale[1](s), s[v], 0]
    variance = rng.random() < 0.4
    front = rng.choice([("", lambda s: 1), ("", lambda s: 1), (rf"{v}\cdot ", lambda s: s[v]), (rf"\frac{{1}}{{{v}}}", lambda s: 1 / s[v])])

    def value(s):
        moments, g = raw_moments(kind, Fraction(first[1](s)), Fraction(second[1](s))), poly(s)
        mean = sum(x * m for x, m in zip(g, moments))
        if variance:
            mean = sum(x * y * moments[i + j] for i, x in enumerate(g) for j, y in enumerate(g)) - mean ** 2
        return front[1](s) * mean

    return rf"\lim_{{{v}\to {where}}}{front[0]}\operatorname{{{'Var' if variance else 'Mean'}}}_{{X\sim\operatorname{{{kind}}}({text})}}({body})", value, v, near


def chosen(answer, values):
    """Il limite scritto in answer per le lettere values: di più casi, il solo che vale."""
    right = []
    for case in answer.split(r";\quad"):
        limit, _, gates = case.partition(r"\quad\text{for }")
        holds = True
        for gate in filter(None, gates.split(",")):
            text, relation = re.fullmatch(r"\s*(.*?)(>|<|=|\\ne )\s*0", gate).groups()
            x = answer_value(text, values)
            sign = 0 if abs(x) < 1e-9 else 1 if x > 0 else -1
            holds &= {">": sign > 0, "<": sign < 0, "=": sign == 0, r"\ne ": sign != 0}[relation]
        if holds:
            right.append(limit.strip())
    if len(right) != 1:
        raise ValueError(f"{len(right)} cases hold for {values}")
    return right[0]


def limits(engine, checker, seed, count, work):
    """Genera i limiti, li confronta con l'oracolo e falsifica i certificati."""
    rng = random.Random(1000003 * seed + 3)
    cases = [tail(rng) for _ in range(count)]
    lines, text = run_engine(engine, work, f"limits_{seed}", [c[0] for c in cases])
    bugs = solved = missed = points = divided = 0
    claims = []
    for i, (request, f, v, near) in enumerate(cases, 1):
        found = re.match(r"SOLVED (.*?): (.+)$", lines.get(i, ""))
        if not found:
            bugs += i not in lines
            missed += 1
            print(f"{'LIMIT ' + lines[i][:12] if i in lines else 'BUG no answer'} for {request}")
            continue
        solved += 1
        answer, seen = found.group(2), set()
        for _ in range(3):
            s = {"a": Fraction(rng.randint(1, 9), 2), "b": Fraction(rng.randint(1, 9), 3), "c": Fraction(rng.randint(-5, 5), 2) or Fraction(1, 7),
                 "k": Fraction(rng.randint(1, 6), 2), "m": Fraction(rng.randint(1, 9)), "p": Fraction(rng.randint(1, 9), 10)}
            if ";" in answer and rng.random() < 0.3:
                s["c"] = Fraction(0)
            first, last = (f({**s, v: x}) for x in near)
            points += 1
            numbers = {k: float(x) for k, x in s.items()}
            here = chosen(answer, numbers)
            seen.add(here)
            if here == r"\nexists":
                right = abs(last) > 1000 * abs(first)
            elif "infty" in here:
                right = abs(last) > 1000 * abs(first) and (last < 0) == here.startswith("-")
            else:
                right = abs(answer_value(here, numbers) - float(last)) <= 1e-6 * (1 + abs(float(last)))
            if not right:
                bugs += 1
                print(f"BUG {request} = {answer} at {s}; the oracle says {float(first)}, {float(last)}")
                break
        if "certificate checked" not in found.group(1):
            bugs += 1
            print(f"BUG no certificate for {request}")
        if ";" in answer:
            # Falsa se qui un caso diverso è stato visto; altrimenti può darsi che
            # gli altri casi non si presentino mai.
            divided += 1
            claims += [(rf"{request}={side}\infty", "FALSE") for side in "+-" if seen - {rf"{side}\infty"}]
            continue
        claims += [(f"{request}={answer}", "PROVED"), (f"{request}=1" if "infty" in answer else rf"{request}={answer}+\frac{{1}}{{7}}", "FALSE")]

    # Le uguaglianze con il limite giusto e con uno sbagliato.
    lines, _ = run_engine(engine, work, f"limit_claims_{seed}", [c[0] for c in claims])
    for i, (claim, wanted) in enumerate(claims, 1):
        if not lines.get(i, "").startswith(wanted):
            bugs += 1
            print(f"BUG {claim} should be {wanted}: {lines.get(i, '')[:60]}")

    # I certificati falsificati: il limite spostato, un infinito al posto di un
    # numero o dell'altro, e la funzione moltiplicata per la lettera del limite.
    blocks = [b + "\nend\n" for b in re.split(r"\nend\n(?=\s*certificate expectation-limit|\s*$)", text) if b.strip().startswith("certificate expectation-limit")]
    # Di una risposta per casi si scambiano due condizioni, o si toglie l'ultimo.
    several = [b for b in blocks if "\nsplit " in b]
    blocks = [b for b in blocks if "\nsplit " not in b]
    shift = lambda a: ("-" if a[0] == "+" else "+") + a[1:] if "infty" in a else rf"{a}+\frac{{1}}{{1000}}"
    forged = [altered(altered(b, "value", shift), "answer", shift) for b in blocks]
    for change in (lambda a: a.translate(str.maketrans("<>", "><")), lambda a: a.rpartition(r";\quad")[0] or "0"):
        forged += [f for f in (altered(altered(b, "value", change), "answer", change) for b in several) if "\nanswer 5 66616c7365\n" not in f]
    forged += [altered(altered(b, "value", lambda a: r"+\infty"), "answer", lambda a: r"+\infty") for b in blocks if "infty" not in bytes.fromhex(re.search(r"\nanswer \d+ ([0-9a-f]+)", b).group(1)).decode()]
    forged += [altered(b, "source", lambda s: re.sub(r"(\\lim_\{(.).*?\})(?=\\operatorname|\\frac|n|t)", r"\1(2+\2^{2})", s, count=1))
               for b in blocks if bytes.fromhex(re.search(r"\nanswer \d+ ([0-9a-f]+)", b).group(1)).decode() not in ("0", r"+\infty", r"-\infty")]
    blocks += several
    forged = [f for f in forged if f not in blocks]
    wrong = accepted_by(checker, work / f"forged_limits_{seed}.cert", forged)
    replayed = accepted_by(checker, work / f"replay_limits_{seed}.cert", blocks)
    bugs += len(wrong) + len(blocks) - len(replayed)
    if len(replayed) < len(blocks):
        print(f"BUG {len(blocks) - len(replayed)} certificates are not accepted by the checker alone")
    for k in wrong:
        print(f"BUG forged certificate accepted: {bytes.fromhex(re.search(r'source [0-9]+ ([0-9a-f]+)', forged[k - 1]).group(1)).decode()}")
    print(f"seed {seed}: {count} limits, {solved} solved ({divided} by cases), {points} values compared, {len(claims)} equalities, {bugs} BUG, {missed} LIMIT; "
          f"replayed {len(replayed)}, forged {len(forged)}, accepted forgeries {len(wrong)}")


# --- Le leggi discrete. ---

def counted(rng):
    """Una legge discreta a caso: (testo, funzione delle lettere che dà le coppie valore, probabilità)."""
    kind = rng.choice(["Bin", "Bin", "Poisson", "NegBin"])
    if kind == "Poisson":
        first = rng.choice([("t", None), ("2", 2.0), (r"\frac{a}{2}", None)])
        rate = {"t": lambda s: s["t"], "2": lambda s: 2.0}.get(first[0], lambda s: s["a"] / 2)

        def values(s):
            weight, k = exp(-rate(s)), 0
            while k < 400:
                yield k, weight
                k += 1
                weight *= rate(s) / k
        return rf"\operatorname{{Poisson}}({first[0]})", values
    share = rng.choice([("p", lambda s: s["p"]), (r"\frac{1}{3}", lambda s: 1 / 3), (r"\frac{3}{5}", lambda s: 0.6)])
    size = rng.choice([("n", lambda s: s["n"]), ("4", lambda s: 4), ("7", lambda s: 7)] if kind == "Bin" else [("r", lambda s: s["r"]), ("1", lambda s: 1), ("3", lambda s: 3)])

    def values(s):
        n, p = size[1](s), share[1](s)
        weight = (1 - p) ** n if kind == "Bin" else p ** n
        for k in range(n + 1 if kind == "Bin" else 4000):
            yield k, weight
            weight *= (n - k) / (k + 1) * p / (1 - p) if kind == "Bin" else (n + k) / (k + 1) * (1 - p)
    return rf"\operatorname{{{kind}}}({size[0]},{share[0]})", values


def comparison(rng):
    """Un confronto a caso su X: (testo, funzione)."""
    signs = {"<": lambda u, v: u < v, r"\le": lambda u, v: u <= v, ">": lambda u, v: u > v, r"\ge": lambda u, v: u >= v, "=": lambda u, v: u == v, r"\ne": lambda u, v: u != v}
    sign = rng.choice(list(signs))
    a, b = rng.randint(0, 5), rng.randint(1, 4)
    left = rng.choice([("X", lambda x: x), ("X", lambda x: x), (f"X^{{2}}-{b}X", lambda x: x * x - b * x), (rf"\left|X-{b}\right|", lambda x: abs(x - b)), ("2X", lambda x: 2 * x), (f"{b}-X", lambda x: b - x)])
    if rng.random() < 0.2:
        return rf"{a}\le X<{a + b}", lambda x: a <= x < a + b
    return f"{left[0]}{sign} {a}", lambda x: signs[sign](left[1](x), a)


def counting(rng):
    """Una richiesta a caso sotto una legge discreta: (testo, funzione delle lettere)."""
    name, values = counted(rng)
    if rng.random() < 0.55:
        one, other = comparison(rng), comparison(rng)
        kind = rng.choice(["", "", "and", "or"])
        text = one[0] + {"": "", "and": r"\land " + other[0], "or": r"\lor " + other[0]}[kind]
        g = {"": one[1], "and": lambda x: one[1](x) and other[1](x), "or": lambda x: one[1](x) or other[1](x)}[kind]
        head = "Prob"
    else:
        a, b, head = rng.randint(1, 5), rng.randint(1, 3), "Mean"
        text, g = rng.choice([(rf"\left|X-{a}\right|", lambda x: abs(x - a)), (rf"\max(X,{a})", lambda x: max(x, a)), (rf"\min(X,{a})", lambda x: min(x, a)),
                              (rf"\left|X-{a}\right|+{b}X", lambda x: abs(x - a) + b * x), (rf"X\left|X-{a}\right|", lambda x: x * abs(x - a)), (rf"\max(X^{{2}},{a}X)-{b}", lambda x: max(x * x, a * x) - b),
                              (rf"\left|{2 * a + 1}-2X\right|", lambda x: abs(2 * a + 1 - 2 * x))])
    return rf"\operatorname{{{head}}}_{{X\sim{name}}}({text})", lambda s: sum(w * g(k) for k, w in values(s))


def counts(engine, checker, seed, count, work):
    """Genera le richieste sotto leggi discrete, le confronta con la somma e falsifica i certificati."""
    rng = random.Random(1000003 * seed + 4)
    cases = [counting(rng) for _ in range(count)]
    lines, text = run_engine(engine, work, f"counts_{seed}", [c[0] for c in cases])
    bugs = solved = missed = points = 0
    claims = []
    for i, (request, f) in enumerate(cases, 1):
        found = re.match(r"SOLVED (.*?): (.+)$", lines.get(i, ""))
        if not found:
            bugs += i not in lines
            missed += 1
            print(f"{'LIMIT ' + lines[i][:12] if i in lines else 'BUG no answer'} for {request}")
            continue
        solved += 1
        answer = found.group(2)
        for _ in range(4):
            s = {"t": rng.uniform(0.2, 4), "a": rng.uniform(0.2, 6), "p": rng.uniform(0.1, 0.9), "n": rng.randint(1, 12), "r": rng.randint(1, 5)}
            points += 1
            wanted, given = f(s), answer_value(answer, s)
            if abs(wanted - given) > 1e-7 * (1 + abs(wanted)):
                bugs += 1
                print(f"BUG {request} = {answer} at {s}: {given}, but the sum is {wanted}")
                break
        if "certificate checked" not in found.group(1):
            bugs += 1
            print(f"BUG no certificate for {request}")
        claims += [(f"{request}={answer}", "PROVED"), (rf"{request}={answer}+\frac{{1}}{{7}}", "FALSE")]
    lines, _ = run_engine(engine, work, f"count_claims_{seed}", [c[0] for c in claims])
    for i, (claim, wanted) in enumerate(claims, 1):
        verdict = lines.get(i, "")
        if not verdict.startswith(wanted):
            limit = verdict.startswith("NOT PROVED")
            bugs += not limit
            print(f"{'LIMIT' if limit else 'BUG'} {claim} should be {wanted}: {verdict[:60]}")

    # I certificati falsificati: la risposta spostata, la coda che comincia
    # prima, un confronto stretto al posto di uno debole, o il contrario.
    blocks = ["certificate count-mean" + b for b in re.split(r"(?m)^certificate count-mean", text)[1:]]
    blocks = [b[:b.index("\nend\n") + 5] if "\nmean " not in b or "certificate" not in b[10:] else b for b in blocks]
    forged = [altered(b, "answer", lambda a: rf"{a}+\frac{{1}}{{1000}}") for b in blocks]
    forged += [re.sub(r"\nfrom (\d+)", lambda m: f"\nfrom {max(int(m.group(1)) - 2, 0)}", b) for b in blocks]
    swap = {"<": r"\le ", r"\le ": "<", ">": r"\ge ", r"\ge ": ">"}
    turned = [altered(b, "source", lambda s: re.sub(r"\\le |\\ge |<|>", lambda m: swap[m.group(0)], s, count=1)) for b in blocks]
    wrong = accepted_by(checker, work / f"forged_counts_{seed}.cert", forged)
    replayed = accepted_by(checker, work / f"replay_counts_{seed}.cert", blocks)
    source = lambda b: bytes.fromhex(re.search(r"source [0-9]+ ([0-9a-f]+)", b).group(1)).decode()
    for k in wrong:
        # Cominciare prima è lecito se la forma era già quella: la risposta non cambia.
        if k > len(blocks) and answer_of(forged[k - 1]) == answer_of(blocks[k - 1 - len(blocks)]):
            continue
        bugs += 1
        print(f"BUG forged certificate accepted: {source(forged[k - 1])}")
    for k in accepted_by(checker, work / f"turned_counts_{seed}.cert", turned):
        # Con il confronto cambiato l'evento può essere lo stesso: si guarda negli interi.
        old, new = source(blocks[k - 1]), source(turned[k - 1])
        if old != new and event_values(old) != event_values(new):
            bugs += 1
            print(f"BUG forged certificate accepted: {new}, from {old}")
    print(f"seed {seed}: {count} discrete requests, {solved} solved, {points} values compared, {len(claims)} equalities, {bugs} BUG, {missed} LIMIT; "
          f"replayed {len(replayed)} of {len(blocks)}, forged {len(forged) + len(turned)}")


def event_values(request):
    """Gli interi in cui vale l'evento di request, tra i valori possibili della legge fino a 60."""
    law_name, event = re.search(r"\\sim(.*?\))\}\((.*)\)$", request).groups()
    size = re.search(r"Bin\}\((\d+),", law_name)
    signs = {"<": lambda d: d < 0, r"\le": lambda d: d <= 0, ">": lambda d: d > 0, r"\ge": lambda d: d >= 0, "=": lambda d: d == 0, r"\ne": lambda d: d != 0}

    def holds(chain, x):
        parts = re.split(r"(\\le(?!ft)|\\ge|\\ne|<|>|=)", chain)
        sides = [answer_value(p.strip(), {"X": x}) for p in parts[::2]]
        return all(signs[r](u - v) for u, r, v in zip(sides, parts[1::2], sides[1:]))
    top = int(size.group(1)) if size and "NegBin" not in law_name else 60
    return {x for x in range(top + 1) if any(all(holds(c, x) for c in part.split(r"\land")) for part in event.split(r"\lor"))}


# --- Le potenze con esponenti simbolici. ---

EXPONENTS = [("r", lambda s: s["r"]), ("n", lambda s: s["n"]), ("-r", lambda s: -s["r"]), (r"\frac{r}{2}", lambda s: s["r"] / 2), ("n+1", lambda s: s["n"] + 1),
             ("2n", lambda s: 2 * s["n"]), ("2", lambda s: 2), (r"\frac{1}{2}", lambda s: 0.5), ("-1", lambda s: -1), (r"r-\frac{1}{3}", lambda s: s["r"] - 1 / 3)]


def powered(rng):
    """Una media o una varianza a caso: (richiesta, funzione dalle lettere a (g, densità, estremi))."""
    name, distance, inside, density, ends = rng.choice([
        (r"Uniform}(0,t)", "X", lambda x, s: x, lambda x, s: 1 / s["t"], lambda s: (0.0, s["t"])),
        (r"Uniform}(0,1)", "X", lambda x, s: x, lambda x, s: 1.0, lambda s: (0.0, 1.0)),
        (r"Uniform}(0,1)", r"\left(1-X\right)", lambda x, s: 1 - x, lambda x, s: 1.0, lambda s: (0.0, 1.0)),
        (r"Uniform}(a,b)", r"\left(X-a\right)", lambda x, s: x - s["a"], lambda x, s: 1 / (s["b"] - s["a"]), lambda s: (s["a"], s["b"])),
        (r"Uniform}(a,b)", r"\left(b-X\right)", lambda x, s: s["b"] - x, lambda x, s: 1 / (s["b"] - s["a"]), lambda s: (s["a"], s["b"])),
        (r"Beta}(p,1)", "X", lambda x, s: x, lambda x, s: s["p"] * x ** (s["p"] - 1), lambda s: (0.0, 1.0)),
        (r"Beta}(1,p)", r"\left(1-X\right)", lambda x, s: 1 - x, lambda x, s: s["p"] * (1 - x) ** (s["p"] - 1), lambda s: (0.0, 1.0)),
        (r"Pareto}(c,k)", "X", lambda x, s: x, lambda x, s: s["k"] * s["c"] ** s["k"] * x ** (-s["k"] - 1), lambda s: (s["c"], inf)),
        (r"Pareto}(c,k)", r"\left(\frac{X}{c}\right)", lambda x, s: x / s["c"], lambda x, s: s["k"] * s["c"] ** s["k"] * x ** (-s["k"] - 1), lambda s: (s["c"], inf)),
        (r"Pareto}(1,k)", "X", lambda x, s: x, lambda x, s: s["k"] * x ** (-s["k"] - 1), lambda s: (1.0, inf))])
    terms, text = [], ""
    for i in range(rng.choice([1, 1, 2, 3])):
        by = rng.choice([("", lambda s: 1), ("n\\cdot ", lambda s: s["n"]), ("3\\cdot ", lambda s: 3), (r"\frac{1}{2}\cdot ", lambda s: 0.5)])
        up, logs = rng.choice(EXPONENTS), rng.choice([0, 0, 0, 1, 2])
        log_text = {0: "", 1: rf"\cdot\ln{distance if distance != 'X' else '(X)'}", 2: rf"\cdot\left(\ln{distance if distance != 'X' else '(X)'}\right)^{{2}}"}[logs]
        text += ("+" if i else "") + rf"{by[0]}{distance}^{{{up[0]}}}{log_text}"
        terms.append((by[1], up[1], logs))
    variance = rng.random() < 0.25

    def problem(s):
        fixed = [(by(s), up(s), logs) for by, up, logs in terms]

        def g(x):
            y = inside(x, s)
            if y <= 0:
                raise ValueError
            return sum(b * y ** u * (log(y) ** m if m else 1) for b, u, m in fixed)
        return g, (lambda x: density(x, s)), ends(s)
    return rf"\operatorname{{{'Var' if variance else 'Mean'}}}_{{X\sim\operatorname{{{name}}}({text})", problem, variance


def conditions(text, values, margin=0.0):
    """1 se le condizioni A>q, A\\ne q scritte in text valgono per values, 0 se una non vale, None se una è troppo vicina al bordo."""
    holds = 1
    for part in filter(None, re.split(r",\\ |,", text)):
        left, relation, right = re.fullmatch(r"\s*(.*?)(>|\\ne)(.*)", part).groups()
        gap = answer_value(left, values) - answer_value(right, values)
        if abs(gap) < margin:
            return None
        holds &= gap > 0 if relation == ">" else gap != 0
    return holds


def powers(engine, checker, seed, count, work):
    """Genera le medie di potenze, le confronta con la quadratura e falsifica i certificati."""
    rng = random.Random(1000003 * seed + 5)
    cases = [powered(rng) for _ in range(count)]
    lines, text = run_engine(engine, work, f"powers_{seed}", [c[0] for c in cases])
    bugs = solved = missed = points = outside = suspects = 0
    claims = []
    for i, (request, problem, variance) in enumerate(cases, 1):
        found = re.match(r"SOLVED (.*?): (.+)$", lines.get(i, ""))
        if not found:
            bugs += i not in lines
            missed += 1
            print(f"{'LIMIT ' + lines[i][:12] if i in lines else 'BUG no answer'} for {request}")
            continue
        solved += 1
        answer, _, needs = found.group(2).partition(r"\quad\text{for }")
        for _ in range(4):
            s = {"r": rng.uniform(-3, 3), "n": rng.uniform(-1.5, 4), "t": rng.uniform(0.4, 3), "a": rng.uniform(-2, 1), "p": rng.uniform(0.6, 3), "c": rng.uniform(0.5, 2), "k": rng.uniform(1, 9)}
            s["b"] = s["a"] + rng.uniform(0.5, 3)
            inside = conditions(needs, s, 0.35)
            if inside is None or (variance and not inside):
                continue
            g, k, (low, high) = problem(s)
            plus, minus = oracle(product(g, k), low, high, [])
            if None in (plus, minus):
                suspects += 1
                continue
            if not inside:
                outside += 1
                if inf not in (plus, minus):
                    bugs += 1
                    print(f"BUG {request}: the conditions {needs} fail at {s}, but the parts are {plus}, {minus}")
                    break
                continue
            if "infty" in answer or "nexists" in answer:
                # Senza lettere risponde l'integrale, che dice anche l'infinito.
                side = {r"+\infty": (inf, True), r"-\infty": (True, inf)}.get(answer, (inf, inf))
                points += 1
                if any((part == inf) != (want == inf) for part, want in zip((plus, minus), side)):
                    bugs += 1
                    print(f"BUG {request} = {answer}; parts {plus}, {minus}")
                break
            wanted = plus - minus
            if variance:
                square = oracle(product(lambda x: g(x) ** 2, k), low, high, [])
                if None in square or inf in square:
                    suspects += 1
                    continue
                wanted = square[0] - wanted ** 2
            points += 1
            given = answer_value(answer, s)
            if inf in (plus, minus) or abs(wanted - given) > 1e-2 * (1 + plus + minus + (square[0] if variance else 0)):
                bugs += 1
                print(f"BUG {request} = {answer} at {s}: {given}, but the integral is {wanted}")
                break
        if "certificate checked" not in found.group(1):
            bugs += 1
            print(f"BUG no certificate for {request}")
        if "infty" not in answer and "nexists" not in answer:
            claims += [(rf"{request}={answer}+\frac{{1}}{{7}}", "FALSE")] + ([] if needs else [(f"{request}={answer}", "PROVED")])
    lines, _ = run_engine(engine, work, f"power_claims_{seed}", [c[0] for c in claims])
    for i, (claim, wanted) in enumerate(claims, 1):
        verdict = lines.get(i, "")
        if not verdict.startswith(wanted):
            limit = verdict.startswith("NOT PROVED")
            bugs += not limit
            print(f"{'LIMIT' if limit else 'BUG'} {claim} should be {wanted}: {verdict[:60]}")

    # I certificati falsificati: la risposta spostata, una condizione tolta o
    # allentata, un esponente cambiato nell'enunciato, l'altro estremo.
    blocks = ["certificate power-mean" + b for b in re.split(r"(?m)^certificate power-mean", text)[1:]]
    blocks = [b[:b.index("\nend\n") + 5] for b in blocks]
    def shift(a):
        value, joint, needs = a.partition(r"\quad\text{for }")
        return rf"{value}+\frac{{1}}{{1000}}{joint}{needs}"
    looser = lambda a: re.sub(r">(-?)(\\frac\{\d+\}\{\d+\}|\d+)$", lambda m: f">{m.group(1)}{m.group(2)}-1", a)
    forged = [altered(b, "answer", shift) for b in blocks]
    forged += [altered(b, "answer", lambda a: a.partition(r"\quad\text{for }")[0]) for b in blocks if r"\quad" in answer_of(b)]
    forged += [altered(b, "answer", looser) for b in blocks if r"\quad" in answer_of(b)]
    forged += [altered(b, "source", lambda s: re.sub(r"\^\{(.*?)\}", r"^{\1+1}", s, count=1)) for b in blocks]
    forged += [b.replace("\nside low\n", "\nside high\n") if "\nside low\n" in b else b.replace("\nside high\n", "\nside low\n") for b in blocks]
    forged = [f for f in forged if f not in blocks]
    wrong = accepted_by(checker, work / f"forged_powers_{seed}.cert", forged)
    replayed = accepted_by(checker, work / f"replay_powers_{seed}.cert", blocks)
    bugs += len(wrong) + len(blocks) - len(replayed)
    if len(replayed) < len(blocks):
        print(f"BUG {len(blocks) - len(replayed)} certificates are not accepted by the checker alone")
    for k in wrong:
        print(f"BUG forged certificate accepted: {bytes.fromhex(re.search(r'source [0-9]+ ([0-9a-f]+)', forged[k - 1]).group(1)).decode()} = {answer_of(forged[k - 1])}")
    print(f"seed {seed}: {count} means of powers, {solved} solved, {points} values compared and {outside} divergent, {len(claims)} equalities, {bugs} BUG, {suspects} SUSPECT, {missed} LIMIT; "
          f"replayed {len(replayed)}, forged {len(forged)}, accepted forgeries {len(wrong)}")


# --- La convergenza in legge e in probabilità. ---

# Una legge: nome, lettere, momenti di ordine 1 e 2 in LaTeX, e i parametri con
# cui raw_moments() li calcola fino all'ordine 4.
SAMPLED = [
    (r"\operatorname{Poisson}(t)", ("t", "t^{2}+t"), lambda s: ("Poisson", s["t"], 0)),
    (r"\operatorname{Gamma}(a,s)", (r"a\cdot s", r"a\cdot\left(a+1\right)\cdot s^{2}"), lambda s: ("Gamma", s["a"], s["s"])),
    (r"\operatorname{Gamma}(1,s)", ("s", r"2\cdot s^{2}"), lambda s: ("Gamma", Fraction(1), s["s"])),
    (r"\operatorname{N}(m,s)", ("m", "m^{2}+s"), lambda s: ("N", s["m"], s["s"])),
    (r"\operatorname{Bin}(1,p)", ("p", "p"), lambda s: ("Bin", 1, s["p"])),
    (r"\operatorname{Uniform}(0,t)", (r"\frac{t}{2}", r"\frac{t^{2}}{3}"), lambda s: ("Uniform", Fraction(0), s["t"])),
    (r"\operatorname{Beta}(a,1)", (r"\frac{a}{a+1}", r"\frac{a}{a+2}"), lambda s: ("Beta", s["a"], Fraction(1))),
]
FIRST, SECOND = r"\frac{1}{n}\sum_{i=1}^{n}X_{i}", r"\frac{1}{n}\sum_{i=1}^{n}X_{i}^{2}"

# Una funzione delle due medie: il testo con A e B al loro posto, e il valore.
SMOOTH = [
    ("A", lambda a, b: a), (r"\left(A\right)^{2}", lambda a, b: a * a), (r"\frac{1}{A}", lambda a, b: 1 / a), (r"\ln\left(A\right)", lambda a, b: log(a)),
    (r"\sqrt{A}", lambda a, b: sqrt(a)), (r"e^{-\left(A\right)}", lambda a, b: exp(-a)), (r"\frac{A}{1+A}", lambda a, b: a / (1 + a)),
    (r"\left(A\right)\cdot\left(1-\left(A\right)\right)", lambda a, b: a * (1 - a)), ("B", lambda a, b: b), (r"B-\left(A\right)^{2}", lambda a, b: b - a * a),
    (r"\sqrt{B-\left(A\right)^{2}}", lambda a, b: sqrt(b - a * a)), (r"\frac{B}{A}", lambda a, b: b / a), (r"\frac{A}{\sqrt{B}}", lambda a, b: a / sqrt(b)),
    (r"\left(A\right)\cdot\left(B\right)", lambda a, b: a * b),
]


def filled(text, first, second):
    """text con first e second, tra parentesi se serve, al posto di A e B."""
    return re.sub(r"(?<![a-zA-Z\\])[AB](?![a-zA-Z])", lambda m: first if m.group(0) == "A" else second, text)


def converging(rng):
    """Un limite a caso: (richiesta, funzione dalle lettere a (nome della legge o None, parametri), o a None se non è definito)."""
    kind = rng.choice(["mean", "delta", "delta", "delta", "square", "student", "edge", "array"])
    if kind == "edge":
        law_text, extreme, end, rate, spot = rng.choice([
            (r"\operatorname{Uniform}(0,t)", "max", "t", lambda s: 1 / s["t"], lambda s: s["t"]), (r"\operatorname{Gamma}(1,s)", "min", "0", lambda s: 1 / s["s"], lambda s: 0.0),
            (r"\operatorname{Pareto}(c,k)", "min", "c", lambda s: s["k"] / s["c"], lambda s: s["c"]), (r"\operatorname{Beta}(1,b)", "min", "0", lambda s: s["b"], lambda s: 0.0),
            (r"\operatorname{Beta}(a,1)", "max", "1", lambda s: s["a"], lambda s: 1.0), (r"\operatorname{Uniform}(m,m+1)", "min", "m", lambda s: 1.0, lambda s: s["m"])])
        shape, h = rng.choice([("A", lambda x: x), (r"3\cdot\left(A\right)", lambda x: 3 * x), (r"e^{A}", exp), (r"\left(A+1\right)^{2}", lambda x: (x + 1) ** 2)])
        stat = rf"\{extreme}_{{1\le i\le n}}X_{{i}}"
        inner = (filled(shape, stat, ""), filled(shape, end, ""))
        body = rf"n\cdot\left({inner[1]}-\left({inner[0]}\right)\right)" if extreme == "max" else rf"n\cdot\left({inner[0]}-\left({inner[1]}\right)\right)"
        def value(s):
            x = spot(s)
            slope = (h(x + 1e-6) - h(x - 1e-6)) / 2e-6
            return ("Gamma", 1.0, slope / rate(s)) if slope > 1e-9 else None
        return rf"\operatorname{{dlim}}_{{X_{{1}},\ldots,X_{{n}}\sim{law_text}}}({body})", value
    if kind == "array":
        law_text, body, value = rng.choice([
            (r"\operatorname{Bin}(n,\frac{t}{n})", "X", lambda s: ("Poisson", s["t"])), (r"\operatorname{Poisson}(n)", r"\frac{X-n}{\sqrt{n}}", lambda s: ("N", 0.0, 1.0)),
            (r"\operatorname{Poisson}(n\cdot t)", r"\frac{X-n\cdot t}{\sqrt{n}}", lambda s: ("N", 0.0, s["t"])), (r"\operatorname{Bin}(n,p)", r"\frac{X-n\cdot p}{\sqrt{n}}", lambda s: ("N", 0.0, s["p"] * (1 - s["p"]))),
            (r"\operatorname{Gamma}(n,s)", r"\frac{X-n\cdot s}{\sqrt{n}}", lambda s: ("N", 0.0, s["s"] ** 2)), (r"\operatorname{Gamma}(a,\frac{1}{n})", r"n\cdot X", lambda s: ("Gamma", s["a"], 1.0)),
            (r"\operatorname{NegBin}(n,p)", r"\frac{p\cdot X-n\cdot\left(1-p\right)}{\sqrt{n}}", lambda s: ("N", 0.0, 1 - s["p"])),
            (r"\operatorname{N}(\frac{m}{n},s)", "X", lambda s: ("N", 0.0, s["s"]))])
        return rf"\operatorname{{dlim}}_{{X\sim{law_text},n\to\infty}}({body})", lambda s: value({k: float(x) for k, x in s.items()})
    law_text, moments, parameters = rng.choice(SAMPLED)
    shape, h = rng.choice(SMOOTH)
    body, limit = filled(shape, FIRST, SECOND), filled(shape, f"({moments[0]})", f"({moments[1]})")

    def delta(s):
        """Il valore di h nei momenti e la varianza limite di sqrt(n)(T - h), con le covarianze esatte."""
        name, a, b = parameters(s)
        m = raw_moments(name, a if name == "Bin" else Fraction(a), Fraction(b))
        try:
            here, step = h(float(m[1]), float(m[2])), 1e-5
            slope = [(h(float(m[1]) + step * (i == 0), float(m[2]) + step * (i == 1)) - h(float(m[1]) - step * (i == 0), float(m[2]) - step * (i == 1))) / (2 * step) for i in range(2)]
        except (ValueError, ZeroDivisionError):
            return None
        cov = [[float(m[i + j] - m[i] * m[j]) for j in (1, 2)] for i in (1, 2)]
        return here, sum(slope[i] * slope[j] * cov[i][j] for i in range(2) for j in range(2)), float(m[2] - m[1] ** 2)

    def value(s):
        found = delta(s)
        if not found:
            return None
        here, variance, spread = found
        if kind == "mean":
            return None, here
        if variance < 1e-7:
            return None
        return ("N", 0.0, variance) if kind == "delta" else ("Gamma", 0.5, 2 * variance) if kind == "square" else ("N", 0.0, variance / spread)
    head = rf"\operatorname{{{'plim' if kind == 'mean' else 'dlim'}}}_{{X_{{1}},\ldots,X_{{n}}\sim{law_text}}}"
    gap = rf"\left({body}-\left({limit}\right)\right)"
    inside = {"mean": body, "delta": rf"\sqrt{{n}}\cdot{gap}", "square": rf"n\cdot{gap}^{{2}}", "student": rf"\frac{{\sqrt{{n}}\cdot{gap}}}{{\sqrt{{{SECOND}-\left({FIRST}\right)^{{2}}}}}}"}[kind]
    return f"{head}({inside})", value


def limit_law(answer):
    """La risposta come (nome o None, testi dei parametri, condizioni)."""
    text, _, needs = answer.partition(r"\quad\text{for }")
    named = re.fullmatch(r"\\operatorname\{(N|Gamma|Poisson)\}\((.*)\)", text)
    if not named:
        return None, [text], needs
    depth, parts = 0, [""]
    for sign in named.group(2):
        depth += (sign in "({") - (sign in ")}")
        if sign == "," and not depth:
            parts.append("")
        else:
            parts[-1] += sign
    return named.group(1), parts, needs


def convergences(engine, checker, seed, count, work):
    """Genera i limiti in legge, li confronta con il metodo delta numerico e falsifica i certificati."""
    rng = random.Random(1000003 * seed + 6)
    cases = [converging(rng) for _ in range(count)]
    lines, text = run_engine(engine, work, f"convergences_{seed}", [c[0] for c in cases])
    bugs = solved = missed = points = conditional = 0
    claims = []
    for i, (request, value) in enumerate(cases, 1):
        found = re.match(r"SOLVED (.*?): (.+)$", lines.get(i, ""))
        if not found:
            bugs += i not in lines
            missed += 1
            print(f"{'LIMIT ' + lines[i][:12] if i in lines else 'BUG no answer'} for {request}")
            continue
        solved += 1
        answer = found.group(2)
        name, parts, needs = limit_law(answer)
        conditional += bool(needs)
        for _ in range(5):
            s = {"t": Fraction(rng.randint(2, 30), 10), "a": Fraction(rng.randint(2, 30), 10), "s": Fraction(rng.randint(2, 30), 10), "m": Fraction(rng.randint(-20, 20), 10), "p": Fraction(rng.randint(1, 9), 10),
                 "b": Fraction(rng.randint(2, 30), 10), "c": Fraction(rng.randint(2, 30), 10), "k": Fraction(rng.randint(2, 40), 10)}
            numbers = {k: float(x) for k, x in s.items()}
            if not conditions(needs, numbers, 1e-6):
                continue
            wanted = value(s)
            if wanted is None:
                # Il programma dice che c'è un limite dove l'oracolo non ha una
                # funzione definita: le condizioni dovevano escluderlo.
                if name is None or name == "N":
                    continue
                bugs += 1
                print(f"BUG {request} = {answer} at {numbers}, where the oracle finds no limit of this kind")
                break
            points += 1
            given = [answer_value(p, numbers) for p in parts]
            if name != wanted[0] or any(abs(g - w) > 2e-4 * (1 + abs(w)) for g, w in zip(given, wanted[1:])):
                bugs += 1
                print(f"BUG {request} = {answer} at {numbers}: {name} {given}, but the oracle says {wanted}")
                break
        if "certificate checked" not in found.group(1):
            bugs += 1
            print(f"BUG no certificate for {request}")
        double = lambda p: rf"2\cdot\left({p}\right)"
        wrong = rf"\operatorname{{{name}}}({','.join(parts[:-1] + [double(parts[-1])])})" if name else rf"{parts[0]}+\frac{{1}}{{7}}"
        claims += [(f"{request}={wrong}", "FALSE")] + ([] if needs else [(f"{request}={answer}", "PROVED")])
        if name == "N":
            claims.append((rf"{request}=\operatorname{{Gamma}}(1,1)", "FALSE"))
    lines, _ = run_engine(engine, work, f"convergence_claims_{seed}", [c[0] for c in claims])
    for i, (claim, wanted) in enumerate(claims, 1):
        verdict = lines.get(i, "")
        if not verdict.startswith(wanted):
            limit = verdict.startswith("NOT PROVED")
            bugs += not limit
            print(f"{'LIMIT' if limit else 'BUG'} {claim} should be {wanted}: {verdict[:60]}")

    # I certificati falsificati: il parametro raddoppiato nella risposta e nella
    # riga che lo mostra, una condizione tolta, la specie di un limite scambiata.
    blocks = [b.rstrip("\n") + "\n" for b in re.split(r"\n\n+(?=certificate )", text) if b.lstrip().startswith("certificate convergence")]
    blocks = [b.lstrip() for b in blocks]
    def doubled(a):
        name, parts, needs = limit_law(a)
        joint = r"\quad\text{for }" if needs else ""
        last = rf"2\cdot\left({parts[-1]}\right)" if name else rf"{parts[-1]}+\frac{{1}}{{1000}}"
        return (rf"\operatorname{{{name}}}({','.join(parts[:-1] + [last])})" if name else last) + joint + needs
    forged = []
    for b in blocks:
        both = lambda change: altered(altered(b, "value", change), "answer", change)
        forged.append(re.sub(r"\nshown (.*)\n", r"\nshown (* 2 \1)\n", both(doubled)))
        if r"\quad" in answer_of(b):
            forged.append(both(lambda a: a.partition(r"\quad\text{for }")[0]))
        forged += [b.replace("\nlimit normal ", "\nlimit mean "), b.replace("\nlimit exponential ", "\nlimit edge ")]
        forged.append(altered(b, "source", lambda s: s.replace("dlim", "plim")))
    forged = [f for f in forged if f not in blocks]
    wrong = accepted_by(checker, work / f"forged_convergences_{seed}.cert", forged)
    replayed = accepted_by(checker, work / f"replay_convergences_{seed}.cert", blocks)
    bugs += len(wrong) + len(blocks) - len(replayed)
    if len(replayed) < len(blocks):
        print(f"BUG {len(blocks) - len(replayed)} certificates are not accepted by the checker alone")
    for k in wrong:
        print(f"BUG forged certificate accepted: {bytes.fromhex(re.search(r'source [0-9]+ ([0-9a-f]+)', forged[k - 1]).group(1)).decode()} = {answer_of(forged[k - 1])}")
    print(f"seed {seed}: {count} convergences, {solved} solved ({conditional} with conditions), {points} values compared, {len(claims)} equalities, {bugs} BUG, {missed} LIMIT; "
          f"replayed {len(replayed)}, forged {len(forged)}, accepted forgeries {len(wrong)}")


# --- Gli eventi periodici. ---

GRID = 20000
THRESHOLDS = [("0", 0.0), (r"\frac{1}{2}", 0.5), (r"-\frac{1}{2}", -0.5), (r"\frac{1}{3}", 1 / 3), (r"-\frac{2}{5}", -0.4), (r"\frac{\sqrt{2}}{2}", sqrt(2) / 2),
              (r"-\frac{\sqrt{3}}{2}", -sqrt(3) / 2), ("1", 1.0), ("-1", -1.0), ("2", 2.0), (r"\frac{3}{4}", 0.75)]
UNIFORM_ENDS = [("0", 0.0, "1", 1.0), ("0", 0.0, r"2\pi", 2 * pi), ("0", 0.0, r"\pi", pi), (r"-\pi", -pi, r"\pi", pi), ("-1", -1.0, "2", 2.0), ("0", 0.0, "10", 10.0),
                ("1", 1.0, "5", 5.0), (r"\frac{\pi}{4}", pi / 4, "3", 3.0), ("2", 2.0, "7", 7.0), ("-4", -4.0, "-1", -1.0)]
RELATIONS = {"<": lambda u, v: u < v, ">": lambda u, v: u > v, r"\le ": lambda u, v: u <= v, r"\ge ": lambda u, v: u >= v}


def bounded_law(rng):
    """Una legge su un intervallo limitato: testo, estremi, ripartizione, densità."""
    if rng.random() < 0.75:
        p, low, q, high = rng.choice(UNIFORM_ENDS)
        return rf"\operatorname{{Uniform}}({p},{q})", low, high, lambda x: (x - low) / (high - low), lambda x: 1 / (high - low)
    k = rng.randint(2, 3)
    if rng.random() < 0.5:
        return rf"\operatorname{{Beta}}({k},1)", 0.0, 1.0, lambda x: x ** k, lambda x: k * x ** (k - 1)
    return rf"\operatorname{{Beta}}(1,{k})", 0.0, 1.0, lambda x: 1 - (1 - x) ** k, lambda x: k * (1 - x) ** (k - 1)


def wave(rng, low):
    """Una funzione periodica di X: testo, funzione, e se è limitata."""
    angles = [("X", lambda x: x)] * 4 + [("2X", lambda x: 2 * x), (r"\frac{X}{2}", lambda x: x / 2), (r"\pi X", lambda x: pi * x), (r"2\pi X", lambda x: 2 * pi * x),
              ("X+1", lambda x: x + 1), ("1-X", lambda x: 1 - x), ("X^{2}", lambda x: x * x)]
    if low >= 0:
        angles.append((r"\sqrt{X}", sqrt))
    if low > 0:
        angles += [(r"\ln(X)", log), (r"\frac{\pi}{X}", lambda x: pi / x)]
    v, f = rng.choice(angles)
    a, b = rng.choice([-3, -2, -1, 1, 2, 3, 4]), rng.choice([-4, -2, -1, 1, 2, 3])
    signed = lambda c: "" if c == 1 else "-" if c == -1 else str(c)
    sine, cosine = lambda x: sin(f(x)), lambda x: cos(f(x))
    return rng.choice([
        (rf"\sin({v})", sine, True), (rf"\sin({v})", sine, True), (rf"\cos({v})", cosine, True), (rf"\cos({v})", cosine, True), (rf"{a}\sin({v})", lambda x: a * sine(x), True),
        (rf"\tan({v})", lambda x: sine(x) / cosine(x), False), (rf"\cot({v})", lambda x: cosine(x) / sine(x), False), (rf"(\sin({v}))^{{2}}", lambda x: sine(x) ** 2, True),
        (rf"(\cos({v}))^{{3}}", lambda x: cosine(x) ** 3, True), (rf"\left|\cos({v})\right|", lambda x: abs(cosine(x)), True),
        (rf"\sin({v})\cos({v})", lambda x: sine(x) * cosine(x), True), (rf"\frac{{1}}{{\sin({v})}}", lambda x: 1 / sine(x), False),
        (rf"{signed(a)}\sin({v}){'+' if b > 0 else '-'}{signed(abs(b))}\cos({v})", lambda x: a * sine(x) + b * cosine(x), True)])


def periodic_value(problem):
    """La probabilità, o la media, di un problema (legge, onda, soglia, forma)."""
    (_, low, high, mass, density), (_, g, _), (_, k), form = problem
    middles = [low + (high - low) * (i + 0.5) / GRID for i in range(GRID)]
    def value(x):
        try:
            return g(x)
        except ZeroDivisionError:
            return inf
    if form not in RELATIONS:
        h = (lambda u: abs(u - k)) if form == "abs" else (lambda u: max(u, k))
        return sum(h(value(x)) * density(x) for x in middles) * (high - low) / GRID
    holds = lambda x: RELATIONS[form](value(x), k)
    total, start, state = 0.0, low, holds(middles[0])
    for x, y in zip(middles, middles[1:]):
        if holds(y) == state:
            continue
        for _ in range(60):
            z = (x + y) / 2
            x, y = (z, y) if holds(z) == state else (x, z)
        total += (mass(x) - mass(start)) * state
        start, state = x, not state
    return total + (1 - mass(start)) * state


def periodic_request(problem):
    """La richiesta di un problema, in LaTeX."""
    (law_text, *_), (g, _, _), (k, _), form = problem
    if form in RELATIONS:
        return rf"\operatorname{{Prob}}_{{X\sim{law_text}}}({g}{form}{k})"
    inside = rf"\left|{g}-({k})\right|" if form == "abs" else rf"\max({g},{k})"
    return rf"\operatorname{{Mean}}_{{X\sim{law_text}}}({inside})"


def periodic(engine, checker, seed, count, work):
    """Genera gli eventi periodici, li confronta con la ripartizione e falsifica i certificati."""
    rng = random.Random(1000003 * seed + 11)
    problems = []
    while len(problems) < count:
        l = bounded_law(rng)
        w = wave(rng, l[1])
        form = rng.choice(list(RELATIONS) * 2 + ["abs", "max"])
        if form in RELATIONS or w[2]:
            problems.append((l, w, rng.choice(THRESHOLDS), form))
    requests = [periodic_request(p) for p in problems]
    lines, text = run_engine(engine, work, f"periodic_{seed}", requests)
    bugs = solved = missed = 0
    answers = {}
    for i, (request, problem) in enumerate(zip(requests, problems), 1):
        found = re.match(r"SOLVED (.*?): (.+)$", lines.get(i, ""))
        if not found:
            bugs += i not in lines
            missed += 1
            print(f"{'LIMIT ' + lines[i][:12] if i in lines else 'BUG no answer'} for {request}")
            continue
        solved += 1
        given, wanted = answer_value(found.group(2)), periodic_value(problem)
        answers[request] = given
        if abs(given - wanted) > 1e-6 * (1 + abs(wanted)):
            bugs += 1
            print(f"BUG {request} = {found.group(2)}: {given}, but the oracle gives {wanted}")
        if "certificate checked" not in found.group(1):
            bugs += 1
            print(f"BUG no certificate for {request}")

    # I certificati falsificati: la risposta spostata, e un'altra soglia, un altro
    # verso o un'altra legge nell'enunciato, quando l'oracolo dice che il numero cambia.
    blocks = ["certificate expectation" + b for b in re.split(r"(?m)^certificate expectation", text)[1:]]
    forged = [altered(b, "answer", lambda a: rf"{a}+\frac{{1}}{{1000}}") for b in blocks]
    source_of = lambda b: bytes.fromhex(re.search(r"\nsource \d+ ([0-9a-f]+)", b).group(1)).decode()
    by_request = dict(zip(requests, problems))
    for b in blocks:
        source = source_of(b).replace(r"\displaystyle ", "")
        if source not in answers:
            continue
        l, w, k, form = by_request[source]
        others = [(l, w, rng.choice(THRESHOLDS), form), (bounded_law(rng), w, k, form)]
        if form in RELATIONS:
            others.append((l, w, k, {"<": ">", ">": "<", r"\le ": r"\ge ", r"\ge ": r"\le "}[form]))
        for other in others:
            try:
                changed = abs(periodic_value(other) - answers[source]) > 1e-4
            except ValueError:   # la funzione non è definita su tutto il nuovo supporto
                changed = True
            if changed:
                forged.append(altered(b, "source", lambda s: periodic_request(other)))
    wrong = accepted_by(checker, work / f"forged_periodic_{seed}.cert", forged)
    replayed = accepted_by(checker, work / f"replay_periodic_{seed}.cert", blocks)
    bugs += len(wrong) + len(blocks) - len(replayed)
    if len(replayed) < len(blocks):
        print(f"BUG {len(blocks) - len(replayed)} certificates are not accepted by the checker alone")
    for k in wrong:
        print(f"BUG forged certificate accepted: {source_of(forged[k - 1])} = {answer_of(forged[k - 1])}")
    print(f"seed {seed}: {count} periodic requests, {solved} solved, {bugs} BUG, {missed} LIMIT; "
          f"replayed {len(replayed)}, forged {len(forged)}, accepted forgeries {len(wrong)}")


def set_text(e):
    """L'insieme e, una tupla annidata, in LaTeX."""
    if len(e) == 1:
        return {"O": r"\Omega", "0": r"\emptyset"}.get(e[0], e[0])
    if e[0] == "c":
        return set_text(e[1]) + "^{c}" if len(e[1]) == 1 else f"({set_text(e[1])})^{{c}}"
    sign = {"cup": r"\cup", "cap": r"\cap", "minus": r"\setminus", "tri": r"\triangle"}[e[0]]
    return " ".join([*(set_text(x) if len(x) == 1 else f"({set_text(x)})" for x in e[1:2]), sign, *(set_text(x) if len(x) == 1 else f"({set_text(x)})" for x in e[2:])])


def inside(e, point):
    """True se il punto, l'insieme dei nomi degli insiemi in cui sta, sta in e."""
    if len(e) == 1:
        return e[0] == "O" or e[0] in point
    a = inside(e[1], point)
    if e[0] == "c":
        return not a
    b = inside(e[2], point)
    return {"cup": a or b, "cap": a and b, "minus": a and not b, "tri": a != b}[e[0]]


def measurable(rng, letters, depth):
    """Un insieme a caso."""
    if depth == 0 or not letters or rng.random() < 0.45:
        return (rng.choice([*letters, *letters, "O"]),) if letters else ("O",)
    kind = rng.choice(["cup", "cap", "minus", "tri", "c"])
    return (kind, measurable(rng, letters, depth - 1), *([] if kind == "c" else [measurable(rng, letters, depth - 1)]))


def mass_term(rng, measures, letters):
    """Una somma di misure e numeri: una lista di (coefficiente, misura, insieme)."""
    size = rng.choice([1, 1, 1, 2, 2, 3])
    return [(rng.choice([1, 1, 1, 1, -1, 2, Fraction(1, 2)]) if i else rng.choice([1, 1, 1, 2]), rng.choice(measures), measurable(rng, letters, 2)) for i in range(size)]


def term_text(term):
    """Il termine in LaTeX: una somma, |s|, max(s, t), min(s, t), un numero o \\infty."""
    if isinstance(term, tuple):
        return f"|{term_text(term[1])}|" if term[0] == "abs" else rf"\{term[0]}({term_text(term[1])},{term_text(term[2])})"
    if not isinstance(term, list):
        return r"\infty" if term == inf else tex(term)
    text = ""
    for by, m, e in term:
        sign = "-" if by < 0 else "+" if text else ""
        text += f"{sign}{'' if abs(by) == 1 else tex(abs(Fraction(by)))}\\{m}({set_text(e)})"
    return text


def term_value(term, space):
    """Il valore del termine nello spazio, None se è indefinito."""
    if isinstance(term, tuple):
        parts = [term_value(t, space) for t in term[1:]]
        if None in parts:
            return None
        return abs(parts[0]) if term[0] == "abs" else max(parts) if term[0] == "max" else min(parts)
    if not isinstance(term, list):
        return term
    parts = []
    for by, m, e in term:
        masses = [mass[m] for point, mass in space if inside(e, point)]
        parts.append((inf if by > 0 else -inf) if inf in masses else by * sum(masses, Fraction(0)))
    if inf in parts and -inf in parts:
        return None
    return inf if inf in parts else -inf if -inf in parts else sum(parts, Fraction(0))


def claim(rng, measures, letters):
    """Un atomo a caso."""
    kind = rng.random()
    if kind < 0.12 and letters:
        return (rng.choice(["subset", "same"]), measurable(rng, letters, 1), measurable(rng, letters, 1))
    if kind < 0.3 and len(measures) > 1:
        return (rng.choice(["ll", "ll", "perp"]), *rng.sample(measures, 2))
    left = mass_term(rng, measures, letters)
    if rng.random() < 0.15:
        left = ("abs", left) if rng.random() < 0.5 else (rng.choice(["max", "min"]), left, mass_term(rng, measures, letters))
    right = rng.choice([0, 1, inf]) if rng.random() < 0.4 else mass_term(rng, measures, letters)
    return ("compare", left, rng.choice(["=", r"\le", r"\le", r"\ge", "<", ">", r"\ne"]), right)


def identity(rng, measures, letters):
    """Un confronto che vale per l'additività, a meno di infiniti: due modi di
    scrivere un insieme, o un insieme contenuto in un altro."""
    m, a, b = rng.choice(measures), measurable(rng, letters, 1), measurable(rng, letters, 1)
    return rng.choice([
        ("compare", [(1, m, ("cup", a, b)), (1, m, ("cap", a, b))], "=", [(1, m, a), (1, m, b)]),
        ("compare", [(1, m, ("minus", a, b))], "=", [(1, m, a), (-1, m, ("cap", a, b))]),
        ("compare", [(1, m, ("cap", a, b))], r"\le", [(Fraction(1, 2), m, a), (Fraction(1, 2), m, b)]),
        ("compare", ("abs", [(1, m, a), (-1, m, b)]), r"\le", [(1, m, ("tri", a, b))]),
        ("compare", ("max", [(1, m, a)], [(1, m, b)]), r"\le", [(1, m, ("cup", a, b))]),
        ("compare", [(1, m, a)], r"\le", [(1, m, b)])])


def formula_of(rng, measures, letters):
    """Una formula a caso: ipotesi e una tesi, oppure connettivi qualsiasi."""
    atom = lambda: claim(rng, measures, letters)
    final = identity(rng, measures, letters) if letters and rng.random() < 0.5 else atom()
    guards = [("compare", [(1, m, measurable(rng, letters, 0))], "<", inf) for m in measures if rng.random() < 0.5]
    guards += [atom() for _ in range(rng.choice([0, 0, 1, 1, 2]))]
    if rng.random() < 0.2:
        return (rng.choice(["and", "or", "iff"]), final, ("not", atom()) if rng.random() < 0.5 else atom())
    while len(guards) > 1:
        guards = [("and", guards[0], guards[1]), *guards[2:]]
    return ("implies", guards[0], final) if guards else final


def formula_text(f):
    """La formula in LaTeX."""
    if f[0] == "compare":
        return f"{term_text(f[1])}{f[2]} {term_text(f[3])}"
    if f[0] in ("subset", "same"):
        return f"{set_text(f[1])}{'=' if f[0] == 'same' else chr(92) + 'subseteq '}{set_text(f[2])}"
    if f[0] in ("ll", "perp"):
        return rf"\{f[1]}\{f[0]}\{f[2]}"
    if f[0] == "not":
        return rf"\lnot({formula_text(f[1])})"
    return rf"({formula_text(f[1])})\{dict(implies='implies', iff='iff', **{'and': 'land', 'or': 'lor'})[f[0]]}({formula_text(f[2])})"


def formula_value(f, space):
    """Il valore della formula nello spazio: True, False, o None se indefinita."""
    if f[0] == "compare":
        a, b = term_value(f[1], space), term_value(f[3], space)
        if a is None or b is None:
            return None
        return {"=": a == b, r"\ne": a != b, "<": a < b, ">": a > b, r"\le": a <= b, r"\ge": a >= b}[f[2]]
    if f[0] in ("subset", "same"):
        sides = [(inside(f[1], point), inside(f[2], point)) for point, _ in space]
        return all(a <= b if f[0] == "subset" else a == b for a, b in sides)
    if f[0] == "ll":
        return all(mass[f[1]] == 0 for _, mass in space if mass[f[2]] == 0)
    if f[0] == "perp":
        return all(mass[f[1]] == 0 or mass[f[2]] == 0 for _, mass in space)
    a = formula_value(f[1], space)
    if f[0] == "not":
        return None if a is None else not a
    b = formula_value(f[2], space)
    if f[0] == "iff":
        return None if None in (a, b) else a == b
    if f[0] == "implies":
        a = None if a is None else not a
    winner = f[0] != "and"
    return winner if winner in (a, b) else None if None in (a, b) else not winner


def spaces(rng, measures, letters, count):
    """Spazi finiti: uno per ogni scelta delle celle e delle masse se sono pochi,
    altrimenti count a caso, qualcuno con massa totale 1."""
    cells = [frozenset(l for i, l in enumerate(letters) if c >> i & 1) for c in range(2 ** len(letters))]
    levels = [Fraction(0), Fraction(1), Fraction(2), inf]
    choices = [None, *itertools.product(levels, repeat=len(measures))]
    if len(choices) ** len(cells) <= count:
        for pick in itertools.product(choices, repeat=len(cells)):
            if any(pick):
                yield [(cell, dict(zip(measures, masses))) for cell, masses in zip(cells, pick) if masses]
        return
    levels = [Fraction(0), Fraction(0), Fraction(1), Fraction(2), Fraction(1, 2), Fraction(3), inf]
    for _ in range(count):
        heavy = rng.random() < 0.5
        space = [(cell, {m: rng.choice(levels[:-1] if heavy else levels) for m in measures}) for cell in cells if rng.random() < 0.6]
        for m in measures:
            total = sum((mass[m] for _, mass in space if mass[m] != inf), Fraction(0))
            if heavy and total and rng.random() < 0.6:
                for _, mass in space:
                    mass[m] /= total
        if space:
            yield space


def measures(engine, checker, seed, count, work):
    """Genera gli enunciati su misure, li confronta con l'oracolo e scambia i
    certificati tra enunciati veri e falsi."""
    rng = random.Random(1000003 * seed + 12)
    cases = []
    for _ in range(count):
        names, letters = rng.choice([["mu"], ["mu"], ["mu", "nu"], ["mu", "nu", "lambda"]]), list("ABC"[:rng.choice([1, 2, 2, 3])])
        body = formula_of(rng, names, letters)
        exists = rng.random() < 0.2
        quantifier = r"\exists" if exists else r"\forall"
        text = rf"{quantifier}{','.join(chr(92) + m for m in names)}\in\operatorname{{Meas}}(\Omega)\ {quantifier} {','.join(letters)}\in\mathcal{{F}}\ ({formula_text(body)})"
        cases.append((text, body, names, letters, exists))
    lines, text = run_engine(engine, work, f"measures_{seed}", [c[0] for c in cases])
    blocks = [b + "\nend\n" for b in re.split(r"\nend\n", text) if b.strip().startswith("certificate measure-space")]
    of = {bytes.fromhex(re.search(r"source \d+ ([0-9a-f]+)", b).group(1)).decode().replace(r"\displaystyle", "").strip(): b for b in blocks}
    bugs = proved = refuted = undefined = 0
    true_ones, false_ones = [], []
    for i, (request, body, names, letters, exists) in enumerate(cases, 1):
        verdict = lines.get(i, "")
        values = [formula_value(body, space) for space in spaces(rng, names, letters, 4000)]
        certificate = of.get(request, "")
        stated = [(frozenset(l for k, l in enumerate(letters) if int(bits) >> k & 1), {m: inf if v == "inf" else Fraction(v) for m, v in zip(names, masses.split())})
                  for bits, masses in re.findall(r"\npoint (\d+) (.*)", certificate)]
        wrong = ""
        if verdict.startswith("PROVED"):
            proved += 1
            wrong = "the space does not satisfy it" if exists and formula_value(body, stated) is not True else "a space refutes it" if not exists and values.count(True) < len(values) else ""
            true_ones.append(certificate)
        elif verdict.startswith("FALSE"):
            refuted += 1
            wrong = "the space does not refute it" if not exists and formula_value(body, stated) is not False else "a space satisfies it" if exists and True in values else ""
            false_ones.append(certificate)
        elif "has no value" in verdict:
            undefined += 1
            wrong = "a space refutes it" if False in values else ""
        else:
            wrong = "no verdict"
        if not wrong and "certificate checked" not in verdict and "has no value" not in verdict:
            wrong = "no certificate"
        if wrong:
            bugs += 1
            print(f"BUG {request}: {wrong}; {verdict[:120]}")

    # La prova di un enunciato vero non deve valere per uno falso, né viceversa,
    # e la risposta non si può rovesciare. Un peso o una riga tolti lasciano una
    # prova incompleta.
    head = lambda b: re.match(r"(?s)(.*?source [^\n]*\n)(answer [a-z]+\n)(.*)", b).groups()
    turned = {"answer true\n": "answer false\n", "answer false\n": "answer true\n"}
    forged = []
    for ours, others in ((true_ones, false_ones), (false_ones, true_ones)):
        for b in filter(None, ours):
            first, answer, rest = head(b)
            forged.append(first + turned[answer] + rest)
            forged += [first + turned[answer] + head(o)[2] for o in rng.sample(others, min(6, len(others))) if o]
            forged += [head(o)[0] + answer + rest for o in rng.sample(others, min(6, len(others))) if o]
            records = rest.splitlines(keepends=True)
            if records[0] == "closed\n" and len(records) > 2:
                gone = rng.randrange(1, len(records) - 1)
                forged.append(first + answer + "".join(records[:gone] + records[gone + 1:]))
                forged.append(re.sub(r"\nfarkas [^\n]*", lambda m: re.sub(r"[1-9]\d*", "0", m.group(0)), b, count=1) if "\nfarkas" in b else "")
    forged = [f for f in forged if f]
    wrong = accepted_by(checker, work / f"forged_measures_{seed}.cert", forged)
    replayed = accepted_by(checker, work / f"replay_measures_{seed}.cert", blocks)
    bugs += len(wrong)
    for k in wrong:
        print(f"BUG forged certificate accepted: {bytes.fromhex(re.search(r'source [0-9]+ ([0-9a-f]+)', forged[k - 1]).group(1)).decode()}")
    print(f"seed {seed}: {count} statements on measures, {proved} proved, {refuted} false, {undefined} undefined, {bugs} BUG; "
          f"replayed {len(replayed)} of {len(blocks)}, forged {len(forged)}, accepted forgeries {len(wrong)}")


def answer_of(block):
    """La risposta scritta in un certificato."""
    return bytes.fromhex(re.search(r"\nanswer \d+ ([0-9a-f]+)", block).group(1)).decode()


def run_engine(engine, work, name, formulas):
    """Le righe del programma per le formule, e i certificati scritti."""
    source, certificates = work / f"{name}.tex", work / f"{name}.cert"
    source.write_text("\\begin{enumerate}\n" + "\n".join(rf"\item $\displaystyle {f}$" for f in formulas) + "\n\\end{enumerate}\n")
    certificates.unlink(missing_ok=True)
    run = subprocess.run([engine, "--certificates", str(certificates), str(source)], capture_output=True, text=True)
    (work / f"{name}.log").write_text(run.stdout + run.stderr)
    lines = {int(m.group(1)): m.group(2) for m in re.finditer(r"^\s*(\d+)\. (.+)$", run.stdout, re.M)}
    return lines, certificates.read_text() if certificates.exists() else ""


def accepted_by(checker, path, blocks):
    """I numeri dei certificati blocks che il verificatore da solo accetta.

    Uno per file: se il verificatore ne rifiuta uno a metà, il testo che resta,
    con i certificati annidati, sembrerebbe l'inizio di altri.
    """
    accepted = []
    for number, block in enumerate(blocks, 1):
        path.write_text(block)
        out = subprocess.run([checker, str(path)], capture_output=True, text=True).stdout
        if re.search(r"^\s*1\. ACCEPTED", out, re.M):
            accepted.append(number)
    return accepted


def maxima(engine, checker, seed, count, work):
    """Genera i massimi, li confronta con l'oracolo e falsifica i certificati."""
    rng = random.Random(1000003 * seed + 1)
    cases = [likelihood(rng) if rng.random() < 0.7 else extremum(rng) for _ in range(count)]
    lines, text = run_engine(engine, work, f"maxima_{seed}", [c[0] for c in cases])
    bugs, solved, claims = 0, 0, []
    for i, (request, f, low, high) in enumerate(cases, 1):
        found = re.match(r"SOLVED (.*?): (.+)$", lines.get(i, ""))
        if i not in lines:
            bugs += 1
            print(f"BUG no answer for {request}")
        if not found:
            continue
        solved += 1
        answer, _, condition = found.group(2).partition(r"\quad")
        if condition:
            print(f"LIMIT {request}: a condition without letters, {condition}")
        single = "only root" in found.group(1)
        if answer.startswith(("[", r"\{")) and not single:
            # Più di un punto: lo ha trovato il metodo dei minimi globali.
            bugs += any(beaten(lambda t, m=f(a): f(t) - m - 1e-9 * (1 + abs(m)) * (t != a), low, high, a) is not None for a, _ in tracts_of(answer))
            continue
        at = located(answer, {})
        better = beaten(f, low, high, at[0]) if at else answer
        if better is not None or "certificate checked" not in found.group(1):
            bugs += 1
            print(f"BUG {request} at {answer}; not smaller at {better}")
        claims += [] if single else [(f"{request}={answer}", "PROVED"), (rf"{request}={answer}+\frac{{1}}{{7}}", "FALSE")]

    # Le uguaglianze con il punto giusto e con uno spostato.
    lines, _ = run_engine(engine, work, f"claims_{seed}", [c[0] for c in claims])
    for i, (claim, wanted) in enumerate(claims, 1):
        verdict = lines.get(i, "")
        if not verdict.startswith(wanted):
            limit = verdict.startswith("NOT PROVED")
            bugs += not limit
            print(f"{'LIMIT' if limit else 'BUG'} {claim} should be {wanted}: {verdict[:60]}")

    # I certificati falsificati: il punto spostato, il campione o la funzione
    # cambiati con lo stesso punto.
    blocks = [b + "\nend\n" for b in re.split(r"\nend\n", text) if b.strip().startswith("certificate maximum")]
    shift = lambda a: rf"{a}+\frac{{1}}{{1000}}"
    forged = [altered(altered(b, "value", shift), "answer", shift) for b in blocks]
    forged += [altered(b, "source", lambda s: s.replace("argmax", "@").replace("argmin", "argmax").replace("@", "argmin")) for b in blocks if "\nstatistic" not in b and b"arg" in bytes.fromhex(re.search(r"source \d+ ([0-9a-f]+)", b).group(1))]
    wrong = accepted_by(checker, work / f"forged_maxima_{seed}.cert", forged)
    replayed = accepted_by(checker, work / f"replay_maxima_{seed}.cert", blocks)
    bugs += len(wrong)
    for k in wrong:
        print(f"BUG forged certificate accepted: {bytes.fromhex(re.search(r'source [0-9]+ ([0-9a-f]+)', forged[k - 1]).group(1)).decode()}")
    print(f"seed {seed}: {count} maxima, {solved} solved, {len(claims)} equalities, {bugs} BUG; "
          f"replayed {len(replayed)}, forged {len(forged)}, accepted forgeries {len(wrong)}")


def expectations(engine, checker, seed, count, work):
    """Genera le medie, le confronta con l'oracolo e falsifica i certificati."""
    rng = random.Random(seed)
    cases = []
    for _ in range(count):
        name, density, low, high, kinks = law(rng)
        text, g, points = function(rng, low, high)
        cases.append((rf"\operatorname{{Mean}}_{{X\sim{name}}}({text})", product(g, density), low, high, kinks + points))
    lines, text = run_engine(engine, work, f"expectations_{seed}", [c[0] for c in cases])
    bugs = suspects = solved = uncertified = 0
    for i, (formula, f, low, high, points) in enumerate(cases, 1):
        line = lines.get(i, "")
        found = re.match(r"SOLVED (.*?): (.+)$", line)
        if not found:
            if not line:
                bugs += 1
                print(f"BUG no answer for {formula}")
            continue
        solved += 1
        uncertified += "certificate checked" not in found.group(1)
        answer = found.group(2)
        plus, minus = oracle(f, low, high, points)
        if answer.startswith(r"\nexists"):
            right = None if None in (plus, minus) else plus == inf and minus == inf
        elif answer.endswith(r"\infty"):
            side, other = (minus, plus) if answer.startswith("-") else (plus, minus)
            right = None if None in (side, other) else side == inf and other != inf
        elif None in (plus, minus):
            right = None
        else:
            value = answer_value(answer.split(r"\quad")[0])
            right = inf not in (plus, minus) and abs(value - (plus - minus)) <= 2e-2 * (1 + plus + minus)
        if right is None:
            suspects += 1
            print(f"SUSPECT {formula} = {answer}; parts {plus}, {minus}")
        elif not right:
            bugs += 1
            print(f"BUG {formula} = {answer}; parts {plus}, {minus}")

    # I certificati falsificati: la risposta spostata o cambiata di natura, e
    # l'enunciato con un'altra funzione.
    blocks = [b + "\nend\n" for b in re.split(r"\nend\n", text) if b.strip().startswith("certificate expectation")]
    forged = []
    for b in blocks:
        finite = lambda a: "\\infty" if a.startswith(r"\nexists") or a == r"-\infty" else "0" if "infty" in a else rf"{a}+\frac{{1}}{{1000}}"
        forged.append(altered(b, "answer", finite))
        forged.append(altered(b, "answer", lambda a: r"-\infty" if a != r"-\infty" else "1"))

        # Una media infinita, o che non esiste, resta tale se si aggiunge 1/7.
        if not re.search("infty|nexists", bytes.fromhex(re.search(r"\nanswer \d+ ([0-9a-f]+)", b).group(1)).decode()):
            forged.append(altered(b, "source", lambda s: re.sub(r"\}\((.*)\)$", r"}(\1+\\frac{1}{7})", s)))
    forged = [f for f in forged if f]
    accepted = accepted_by(checker, work / f"forged_{seed}.cert", forged)
    replayed = len(accepted_by(checker, work / f"replay_{seed}.cert", blocks))
    for k in accepted:
        bugs += 1
        print(f"BUG forged certificate accepted: {bytes.fromhex(re.search(r'source [0-9]+ ([0-9a-f]+)', forged[k - 1]).group(1)).decode()}")
    print(f"seed {seed}: {count} expectations, {solved} solved ({uncertified} without certificate), {bugs} BUG, {suspects} SUSPECT; "
          f"replayed {replayed}, forged {len(forged)}, accepted forgeries {len(accepted)}")


# --- Enunciati sulle medie di variabili qualsiasi. ---
#
# Un'espressione è una tupla: ("num", q), ("par", a), ("var", X), ("+", f, g),
# ("-", f, g), ("*", f, g), ("^", f, k), ("abs", f), ("sqrt", f), ("exp", f),
# ("E", f), ("Var", f), ("Cov", f, g), ("Pr", eventi). Un confronto è (f, segno, g); un
# evento è un confronto, ("and", A, B), ("or", A, B) o ("not", A). Più eventi in una
# lista valgono insieme.

RELATION = {"<=": r"\le", ">=": r"\ge", "<": "<", ">": ">", "=": "=", "!=": r"\ne"}


def expectation_text(f):
    """La scrittura LaTeX dell'espressione f."""
    kind = f[0]
    if kind == "num":
        return f"({tex(f[1])})" if f[1] < 0 else tex(f[1])
    if kind in ("par", "var"):
        return f[1]
    if kind in "+-":
        return f"({expectation_text(f[1])}{kind}{expectation_text(f[2])})"
    if kind == "*":
        return f"{expectation_text(f[1])}\\cdot {expectation_text(f[2])}"
    if kind == "^":
        inside = expectation_text(f[1])
        return f"{inside}^{{{f[2]}}}" if f[1][0] in ("par", "var", "+", "-", "E", "Var", "Cov", "Pr") else f"({inside})^{{{f[2]}}}"
    if kind == "abs":
        return f"|{expectation_text(f[1])}|"
    if kind == "sqrt":
        return rf"\sqrt{{{expectation_text(f[1])}}}"
    if kind == "exp":
        return f"e^{{{expectation_text(f[1])}}}"
    if kind == "E":
        return rf"\mathbb{{E}}[{expectation_text(f[1])}]"
    if kind == "Pr":
        return rf"\Pr({comparisons_text(f[1])})"
    return rf"\operatorname{{{kind}}}({','.join(expectation_text(g) for g in f[1:])})"


def comparisons_text(parts):
    """La congiunzione degli eventi. Un \\lor tra altri fattori va tra parentesi:
    \\land lega più stretto."""
    return r"\land ".join(f"({event_text(e)})" if e[0] == "or" and len(parts) > 1 else event_text(e) for e in parts)


def event_text(event):
    if event[0] == "not":
        return rf"\lnot({event_text(event[1])})"
    if event[0] in ("and", "or"):
        return {"and": r"\land ", "or": r"\lor "}[event[0]].join(f"({event_text(e)})" for e in event[1:])
    f, s, g = event
    return f"{expectation_text(f)}{RELATION[s]} {expectation_text(g)}"


class NotDefined(Exception):
    """Un'espressione che nella legge scelta non è definita."""


def expectation_value(f, law, given, at=None):
    """Il valore di f nella legge, una lista di (massa, valori): esatto finché non
    compaiono radici ed esponenziali."""
    kind, inner = f[0], lambda g, where=at: expectation_value(g, law, given, where)
    if kind == "num":
        return Fraction(f[1])
    if kind == "par":
        return given[f[1]]
    if kind == "var":
        return at[f[1]]
    if kind in "+-*":
        a, b = inner(f[1]), inner(f[2])
        return a + b if kind == "+" else a - b if kind == "-" else a * b
    if kind == "^":
        return inner(f[1]) ** f[2]
    if kind == "abs":
        return abs(inner(f[1]))
    if kind == "sqrt":
        value = inner(f[1])
        if value < 0:
            raise NotDefined
        return sqrt(value)
    if kind == "exp":
        value = inner(f[1])
        if value > 300:
            raise NotDefined
        return exp(value)
    mean = lambda g: sum(mass * g(where) for mass, where in law)
    if kind == "E":
        return mean(lambda where: inner(f[1], where))
    if kind == "Pr":
        return mean(lambda where: all(occurs(event, law, given, where) for event in f[1]))
    g, h = f[1], f[-1]
    return mean(lambda where: inner(g, where) * inner(h, where)) - mean(lambda where: inner(g, where)) * mean(lambda where: inner(h, where))


def compared(f, sign, g, law, given, at=None):
    """True, False, o None se con i numeri in virgola mobile non si può dire."""
    a, b = expectation_value(f, law, given, at), expectation_value(g, law, given, at)
    if isinstance(a, float) or isinstance(b, float):
        a, b = float(a), float(b)
        if abs(a - b) <= 1e-9 * (1 + abs(a) + abs(b)):
            return None
    return {"<=": a <= b, ">=": a >= b, "<": a < b, ">": a > b, "=": a == b, "!=": a != b}[sign]


def occurs(event, law, given, at):
    """1 se l'evento accade nel punto at."""
    if event[0] == "not":
        return not occurs(event[1], law, given, at)
    if event[0] in ("and", "or"):
        return (all if event[0] == "and" else any)(occurs(e, law, given, at) for e in event[1:])
    return compared(*event, law, given, at) is not False


def random_law(rng, names, independent):
    """Una legge finita: prodotto di leggi con pochi valori se independent."""
    masses = lambda size: (lambda w: [Fraction(x, sum(w)) for x in w])([rng.choice([1, 1, 1, 2, 3, 9, 99]) for _ in range(size)])
    levels = [Fraction(v) for v in ("-3", "-2", "-1", "-1/2", "-1/10", "0", "0", "1/10", "1/2", "1", "1", "2", "3", "10")]
    if not independent:
        weights = masses(rng.choice([1, 2, 2, 3, 4]))
        law = [(w, {n: rng.choice(levels) for n in names}) for w in weights]
    else:
        law = [(Fraction(1), {})]
        for n in names:
            weights = masses(rng.choice([1, 2, 2, 3]))
            values = [rng.choice(levels) for _ in weights]
            law = [(m * w, {**where, n: v}) for m, where in law for w, v in zip(weights, values)]
    for n in names:
        mode, mean = rng.random(), sum(m * where[n] for m, where in law)
        if mode < 0.3:
            law = [(m, {**where, n: where[n] - mean}) for m, where in law]
        elif mode < 0.5 and mean > 0:
            law = [(m, {**where, n: where[n] / mean}) for m, where in law]
    return law


def random_claim(rng):
    """Un enunciato: nomi, parametri, grado, coppie indipendenti, ipotesi e tesi. La
    tesi è una disuguaglianza nota applicata a una funzione a caso, spesso con un
    coefficiente cambiato, o un confronto a caso tra medie."""
    names = rng.choice([["X"], ["X"], ["X", "Y"]])
    X, Y, a = ("var", "X"), ("var", names[-1]), ("par", "a")
    num, E = lambda q: ("num", Fraction(q)), lambda f: ("E", f)
    times, square, both = lambda q, f: ("*", num(q), f), lambda f: ("^", f, 2), lambda f, g: ("*", f, g)
    simple = [X, ("+", X, num(rng.choice([1, 2]))), ("-", X, a), times(2, X), Y, ("-", X, Y), ("+", X, Y)]
    f, g = rng.choice(simple), rng.choice(simple)
    k = rng.choice([1, 1, 1, 1, Fraction(1, 2), 2, Fraction(9, 10)])
    independent = len(names) > 1 and rng.random() < 0.6
    hypotheses, zero, one = [], num(0), num(1)
    pick = rng.randrange(24)
    positive = [(a, ">", zero)]
    if pick == 0:
        hypotheses, claim = positive + [(f, ">=", zero)], (both(a, ("Pr", [(f, rng.choice([">=", ">"]), a)])), "<=", times(k, E(f)))
    elif pick == 1:
        hypotheses, claim = positive, (both(square(a), ("Pr", [(("abs", ("-", f, E(f))), ">=", a)])), "<=", times(k, ("Var", f)))
    elif pick == 2:
        claim = (square(E(both(f, g))), "<=", times(k, both(E(square(f)), E(square(g)))))
    elif pick == 3:
        claim = (E(("abs", ("+", f, g))), "<=", ("+", E(("abs", f)), times(k, E(("abs", g)))))
    elif pick == 4:
        claim = (E(("abs", f)), "<=", times(k, ("sqrt", E(square(f)))))
    elif pick == 5:
        claim = (("Var", ("+", f, g)), rng.choice(["=", "<="]), ("+", ("Var", f), ("Var", g)))
    elif pick == 6:
        claim = (("Var", ("+", f, g)), "=", ("+", ("+", ("Var", f), ("Var", g)), times(rng.choice([2, 2, 1]), ("Cov", f, g))))
    elif pick == 7:
        low, high = rng.choice([(0, 1), (-1, 1), (0, 2), (-1, 3)])
        hypotheses = [(num(low), "<=", X), (X, "<=", num(high))]
        claim = (("Var", X), "<=", times(k, num(Fraction((high - low) ** 2, 4))))
    elif pick == 8:
        low, high = num(rng.choice([0, -1])), num(rng.choice([1, 2]))
        hypotheses, claim = [(low, "<=", X), (X, "<=", high)], (("Var", X), "<=", both(("-", high, E(X)), ("-", E(X), low)))
    elif pick == 9:
        claim = (("exp", times(k, E(X))), rng.choice(["<=", "<=", ">="]), E(("exp", times(k, X))))
    elif pick == 10:
        hypotheses, claim = [(X, ">=", zero)], (square(E(X)), "<=", times(k, both(("Pr", [(X, ">", zero)]), E(square(X)))))
    elif pick == 11:
        s = rng.choice([">=", ">"])
        hypotheses = positive
        claim = (both(("+", ("Var", X), square(a)), ("Pr", [(("-", X, E(X)), s, a)])), "<=", times(k, ("Var", X)))
    elif pick == 12:
        n = rng.choice([1, 2])
        claim = (("^", E(("^", X, n)), 2), "<=", times(k, E(("^", X, 2 * n))))
    elif pick == 13:
        hypotheses = [(X, ">=", zero)]
        claim = (square(E(square(X))), "<=", times(k, both(E(X), E(("^", X, 3)))))
    elif pick == 14:
        hypotheses, claim = [(E(X), "=", zero), (E(square(X)), "=", one)], (("+", square(E(("^", X, 3))), num(k)), "<=", E(("^", X, 4)))
    elif pick == 15:
        hypotheses, claim = [(X, rng.choice(["<=", "<", ">="]), Y)], (E(X), rng.choice(["<=", "<"]), E(Y))
    elif pick == 16:
        s, t = rng.choice([(">=", "<"), (">", "<="), (">=", "<=")])
        claim = (("+", ("Pr", [(f, s, a)]), ("Pr", [(f, t, a)])), "=", one)
    elif pick == 17 and len(names) > 1:
        s, t = rng.choice([(">=", ">="), ("<", ">=")])
        claim = (("Pr", [(X, s, a), (Y, t, one)]), "=", both(("Pr", [(X, s, a)]), ("Pr", [(Y, t, one)])))
    elif pick in (18, 19, 20):
        some = lambda: (rng.choice([X, X, Y, ("-", X, Y)]), rng.choice(["<", "<=", ">", ">=", "=", "!="]), rng.choice([zero, one, a]))
        A, B, P = some(), some(), lambda *events: ("Pr", list(events))
        if rng.random() < 0.3:
            A = (rng.choice(["and", "or"]), A, some())
        claim = rng.choice([
            (P(("or", A, B)), "<=", times(k, ("+", P(A), P(B)))),
            (P(("or", A, B)), "=", ("-", ("+", P(A), P(B)), P(A, B))),
            (P(("not", A)), "=", ("-", one, P(A))),
            (P(("not", ("and", A, B))), rng.choice(["=", "=", "<="]), P((rng.choice(["or", "or", "and"]), ("not", A), ("not", B)))),
            (P(A, B), ">=", ("-", ("+", P(A), P(B)), times(k, one))),
            (P(A, B), rng.choice(["<=", "<=", "<"]), P(A)),
            (P(("and", A, ("not", B))), "=", ("-", P(A), rng.choice([P(A, B), P(B)]))),
        ])
    elif pick in (21, 22):
        s, zero_mean = rng.choice([">", ">", ">="]), (E(f), "=", zero)
        hypotheses, claim = rng.choice([
            ([(E(f), ">", zero)], (("Pr", [(f, s, rng.choice([zero, zero, one]))]), ">", zero)),
            ([], (("Pr", [(f, s, E(f))]), ">", zero)),
            ([(f, ">=", zero), zero_mean], (("Pr", [(f, rng.choice(["!=", ">", "="]), zero)]), "=", zero)),
            ([zero_mean], (("Pr", [(f, ">", zero)]), "=", zero)),
            ([(("Var", X), "=", zero)], (("Pr", [(X, rng.choice(["=", "=", "<"]), E(X))]), "=", one)),
            ([(E(("abs", f)), "=", zero)], (E(both(f, g)), "=", zero)),
        ])
    else:
        atoms = [E(f), E(square(X)), square(E(X)), ("Var", X), ("Pr", [(X, ">", zero)]), one, E(("abs", X)), ("Cov", f, g), E(both(f, g)), ("abs", E(X))]
        side = lambda: ("+", rng.choice(atoms), times(rng.choice([1, -1, 2]), rng.choice(atoms)))
        hypotheses = rng.sample([(X, ">=", zero), (E(X), "=", zero), (X, "<=", one), (E(square(X)), "=", one)], rng.choice([0, 1, 2]))
        claim = (side(), rng.choice(["<=", ">=", "=", "<"]), side())
    return names, rng.choice([4, 4, 2, 1]), independent, hypotheses, claim


def farthest(points, rows, right, cost):
    """Le masse sui punti che rendono massima la somma di cost con le equazioni
    rows, right: simplesso esatto in due fasi, regola di Bland; None se nessuna
    legge le rispetta."""
    size, count = len(rows), len(points)
    table = [[Fraction(v) * (-1 if b < 0 else 1) for v in row] + [Fraction(i == k) for k in range(size)] + [abs(Fraction(b))]
             for i, (row, b) in enumerate(zip(rows, right))]
    basis = [count + i for i in range(size)]
    for phase in (0, 1):
        price = [Fraction(0)] * count + [Fraction(-1)] * size if not phase else [Fraction(c) for c in cost] + [Fraction(0)] * size
        while True:
            reduced = lambda j: price[j] - sum(price[basis[i]] * table[i][j] for i in range(size))
            enter = next((j for j in range(count) if reduced(j) > 0), None)
            if enter is None:
                break
            ratios = [(table[i][-1] / table[i][enter], basis[i], i) for i in range(size) if table[i][enter] > 0]
            if phase:
                ratios += [(Fraction(0), basis[i], i) for i in range(size) if basis[i] >= count and table[i][enter] < 0]
            if not ratios:
                return None
            leave = min(ratios)[2]
            table[leave] = [v / table[leave][enter] for v in table[leave]]
            for i in range(size):
                if i != leave and table[i][enter]:
                    table[i] = [v - table[i][enter] * w for v, w in zip(table[i], table[leave])]
            basis[leave] = enter
        if not phase and any(b >= count and table[i][-1] for i, b in enumerate(basis)):
            return None
    return [(table[i][-1], {"X": points[b]}) for i, b in enumerate(basis) if b < count and table[i][-1]]


def moment_claim(rng):
    """Un enunciato con i momenti dati: come random_claim(), più le leggi da provare."""
    X, num, E = ("var", "X"), lambda q: ("num", Fraction(q)), lambda f: ("E", f)
    law = []
    while len(law) < 2:
        law = random_law(rng, ["X"], False)
        law = [(m, w) for m, w in law if w["X"].denominator <= 6]
        total = sum(m for m, _ in law)
        law = [(m / total, w) for m, w in law]
    mean = lambda f, of=law: expectation_value(E(f), of, {})
    values = [w["X"] for _, w in law]
    low, high = min(values) - rng.choice([0, 0, 1]), max(values) + rng.choice([0, 0, 2])
    hypotheses, functions, least = [], [], None
    if rng.random() < 0.5:
        hypotheses.append((X, ">=", num(low)))
        least = low
    most = high if rng.random() < 0.4 else None
    if most is not None:
        hypotheses.append((X, "<=", num(most)))
    hypotheses.append((E(X), "=", num(mean(X))))
    functions.append((lambda x: x, mean(X)))
    second = ("^", X, 2)
    if rng.random() < 0.7 or most is None or least is None:
        hypotheses.append(rng.choice([(E(second), "=", num(mean(second))), (("Var", X), "=", num(mean(second) - mean(X) ** 2))]))
        functions.append((lambda x: x ** 2, mean(second)))
    if rng.random() < 0.2:
        fourth = ("^", X, 4)
        hypotheses.append((E(fourth), "=", num(mean(fourth))))
        functions.append((lambda x: x ** 4, mean(fourth)))
    c, d = Fraction(rng.choice([-2, -1, 0, 1, 2, 3, 5])), Fraction(rng.choice([1, 2, 3, "1/2"]))
    away = ("abs", ("-", X, num(c))) if c else ("abs", X)
    target, value = rng.choice([
        (("Pr", [(X, ">=", num(c))]), lambda x: x >= c),
        (("Pr", [(away, ">=", num(d))]), lambda x: abs(x - c) >= d),
        (("Pr", [(X, "<=", num(c))]), lambda x: x <= c),
        (("Pr", [(X, ">", num(c - d)), (X, "<", num(c + d))]), lambda x: abs(x - c) < d),
        (E(away), lambda x: abs(x - c)),
        (("Pr", [(X, "=", num(c))]), lambda x: x == c),
    ])
    grid = sorted({Fraction(n, 2) for n in range(-24, 25)} | {c - d, c + d, *values} | {Fraction(s * 40) for s in (-1, 1)})
    grid = [x for x in grid if (least is None or x >= least) and (most is None or x <= most)]
    side = rng.choice([1, 1, -1])
    rows = [[1] * len(grid)] + [[f(x) for x in grid] for f, _ in functions]
    best = farthest(grid, rows, [1] + [v for _, v in functions], [side * Fraction(value(x)) for x in grid])
    reached = expectation_value(target, best, {})
    bound = reached + side * rng.choice([0, 0, Fraction(1, 10), Fraction(1, 3), Fraction(-1, 10), Fraction(-1, 30)])
    bound = bound if rng.random() < 0.7 else bound.limit_denominator(12)
    return ["X"], 4, False, hypotheses, (target, "<=" if side > 0 else ">=", num(bound)), [best, law]


def inequalities(engine, checker, seed, count, work, claims=random_claim, name="inequalities"):
    """Genera con claims gli enunciati sulle medie di variabili qualsiasi, li confronta
    con l'oracolo e scambia i certificati tra enunciati veri e falsi."""
    rng = random.Random(1000003 * seed + 13)
    cases, seen = [], set()
    while len(cases) < count:
        names, degree, independent, hypotheses, claim, *special = claims(rng)
        premises = ([r"X\perp Y"] if independent else []) + [comparisons_text([h]) for h in hypotheses]
        body = r"\land ".join(premises) + r"\implies " * bool(premises) + comparisons_text([claim])
        parameters = r"\forall a\in\mathbb{R}\ " if "a" in re.sub(r"\\[a-z]+", "", body) else ""
        text = rf"{parameters}\forall {','.join(names)}\in L^{{{degree}}}\ ({body})"
        if text not in seen:
            seen.add(text)
            cases.append((text, names, independent, hypotheses, claim, special[0] if special else []))
    lines, text = run_engine(engine, work, f"{name}_{seed}", [c[0] for c in cases])
    blocks = [b + "\nend\n" for b in re.split(r"\nend\n(?=\s*certificate mean-inequality|\s*$)", text) if b.strip().startswith("certificate mean-inequality")]
    of = {bytes.fromhex(re.search(r"source \d+ ([0-9a-f]+)", b).group(1)).decode().replace(r"\displaystyle", "").strip(): b for b in blocks}
    bugs = proved = refuted = suspect = 0
    true_ones, false_ones = [], []

    def violated(case, law, given):
        """True se le ipotesi valgono e la tesi no, None se non si può dire."""
        _, names, independent, hypotheses, claim, _ = case
        random_ones = [h for h in hypotheses if not any(k in str(h) for k in ("'E'", "'Var'", "'Pr'"))]
        try:
            held = [compared(*h, law, given, where) for h in random_ones for _, where in law] + [compared(*h, law, given) for h in hypotheses if h not in random_ones]
            if False in held:
                return False
            answer = compared(*claim, law, given)
        except (NotDefined, OverflowError):
            return False
        return None if None in held or answer is None else not answer

    for i, case in enumerate(cases, 1):
        request, names, independent = case[:3]
        verdict = lines.get(i, "")
        certificate, wrong = of.get(request, ""), ""
        laws = ((random_law(rng, names, independent), {"a": Fraction(rng.choice([1, 1, 2, 3, "1/2", "1/10", -1, 0]))}) for _ in range(1500))
        found = any(violated(case, *pair) for pair in itertools.chain(((law, {}) for law in case[5]), laws)) if not verdict.startswith("FALSE") else None
        if verdict.startswith("PROVED"):
            proved += 1
            wrong = "a finite law refutes it" if found else ""
            true_ones.append(certificate)
        elif verdict.startswith("FALSE"):
            refuted += 1
            numbers = r"(\(/ -?\d+ \d+\)|-?\d+)"
            read = lambda q: Fraction(*map(int, re.findall(r"-?\d+", q)))
            given = {n: read(q) for n, q in re.findall(rf" ([a-z]) {numbers}", (re.search(r"\ngiven([^\n]*)", certificate) or [""] * 2)[1])}
            atoms = [[read(q) for q in re.findall(numbers, line)] for line in re.findall(r"\natom ([^\n]*)", certificate)]
            law = [(row[0], dict(zip(names, row[1:]))) for row in atoms]
            product = all(sum(m for m, w in law if w == {"X": x, "Y": y}) == sum(m for m, w in law if w["X"] == x) * sum(m for m, w in law if w["Y"] == y)
                          for x in {w["X"] for _, w in law} for y in {w["Y"] for _, w in law}) if independent else True
            answer = violated(case, law, given) if law and product and sum(m for m, _ in law) == 1 else False
            suspect += answer is None
            wrong = "the law of the certificate does not refute it" if answer is False else ""
            false_ones.append(certificate)
        elif found:
            suspect += 1
            print(f"SUSPECT {request}")
        if not wrong and verdict.startswith(("PROVED", "FALSE")) and "certificate checked" not in verdict:
            wrong = "no certificate"
        if wrong:
            bugs += 1
            print(f"BUG {request}: {wrong}; {verdict[:120]}")

    # La prova di un enunciato vero, messa sotto uno falso, va respinta, e così una
    # legge messa sotto un enunciato vero e la risposta rovesciata.
    head = lambda b: re.match(r"(?s)(.*?)(source [^\n]*\n)(answer [^\n]*\n)(.*)", b).groups()
    forged = []
    for ours, others in ((true_ones, false_ones), (false_ones, true_ones)):
        for b in filter(None, ours):
            first, source, answer, rest = head(b)
            near = [o for o in others if o]
            forged += [first + head(o)[1] + answer + rest for o in rng.sample(near, min(8, len(near)))]
            forged += [first + source + head(o)[2] + rest for o in near[:1]]
    accepted = accepted_by(checker, work / f"forged_{name}_{seed}.cert", forged)
    replayed = accepted_by(checker, work / f"replay_{name}_{seed}.cert", blocks)
    bugs += len(accepted)
    for k in accepted:
        print(f"BUG forged certificate accepted: {bytes.fromhex(re.search(r'source [0-9]+ ([0-9a-f]+)', forged[k - 1]).group(1)).decode()}")
    print(f"seed {seed}: {count} {name} between expectations, {proved} proved, {refuted} false, {suspect} SUSPECT, {bugs} BUG; "
          f"replayed {len(replayed)} of {len(blocks)}, forged {len(forged)}, accepted forgeries {len(accepted)}")


def moments(engine, checker, seed, count, work):
    """Le disuguaglianze con i momenti dati da numeri."""
    inequalities(engine, checker, seed, count, work, moment_claim, "moments")


# --- La probabilità di un intervallo con estremi in lettere. ---

# Le densità di posizione m e scala v (v è la varianza per N); ognuna si scambia con la seguente nei falsi.
PLACED = {"N": lambda x, m, v: exp(-(x - m) ** 2 / (2 * v)) / sqrt(2 * pi * v),
          "Laplace": lambda x, m, v: exp(-abs(x - m) / v) / (2 * v),
          "Cauchy": lambda x, m, v: v / pi / (v * v + (x - m) ** 2)}


def tailed(rng):
    """Un evento a caso: (richieste, estrazione delle lettere).

    La prima richiesta è quella da risolvere; le altre hanno i confronti
    rovesciati, l'ultimo estremo spostato di 1 o un'altra legge, e servono a
    falsificare il certificato. Ognuna sta con la funzione che ne dà il valore.
    """
    k, i, j = rng.randint(1, 4), rng.randint(1, 4), rng.randint(1, 4)
    beta = gamma(i + j) / gamma(i) / gamma(j)
    letter = lambda name: (name, lambda s: s[name])
    root = (r"\sqrt{v}", lambda s: sqrt(s["v"]))
    everywhere = lambda s: (-inf, inf)
    name, centre, scale, density, support = rng.choice([
        ("N}(m,v)", letter("m"), root, None, everywhere), ("N}(1,v)", ("1", lambda s: 1), root, None, everywhere),
        ("N}(m,4)", letter("m"), ("2", lambda s: 2), None, everywhere),
        ("Laplace}(m,v)", letter("m"), letter("v"), None, everywhere), ("Cauchy}(m,v)", letter("m"), letter("v"), None, everywhere),
        ("Uniform}(a,b)", (r"\frac{a+b}{2}", lambda s: (s["a"] + s["b"]) / 2), (r"\frac{b-a}{4}", lambda s: (s["b"] - s["a"]) / 4), lambda x, s: 1 / (s["b"] - s["a"]), lambda s: (s["a"], s["b"])),
        ("Uniform}(0,b)", (r"\frac{b}{2}", lambda s: s["b"] / 2), (r"\frac{b}{4}", lambda s: s["b"] / 4), lambda x, s: 1 / s["b"], lambda s: (0.0, s["b"])),
        ("Uniform}(-b,b)", ("0", lambda s: 0), (r"\frac{b}{3}", lambda s: s["b"] / 3), lambda x, s: 1 / (2 * s["b"]), lambda s: (-s["b"], s["b"])),
        ("Uniform}(m-v,m+v)", letter("m"), (r"\frac{v}{3}", lambda s: s["v"] / 3), lambda x, s: 1 / (2 * s["v"]), lambda s: (s["m"] - s["v"], s["m"] + s["v"])),
        (f"Gamma}}({k},v)", letter("v"), (r"\frac{v}{2}", lambda s: s["v"] / 2), lambda x, s: x ** (k - 1) * exp(-x / s["v"]) / gamma(k) / s["v"] ** k, lambda s: (0.0, inf)),
        (f"Beta}}({i},{j})", (r"\frac{1}{2}", lambda s: 0.5), (r"\frac{1}{5}", lambda s: 0.2), lambda x, s: beta * x ** (i - 1) * (1 - x) ** (j - 1), lambda s: (0.0, 1.0)),
        ("Pareto}(v,n)", ("2v", lambda s: 2 * s["v"]), (r"\frac{v}{2}", lambda s: s["v"] / 2), lambda x, s: s["n"] * s["v"] ** s["n"] * x ** (-s["n"] - 1), lambda s: (s["v"], inf))])
    kind, _, rest = name.partition("}")
    if kind in PLACED:
        first, second = rest[1:-1].split(",")
        number = lambda text, s: s[text] if text in s else float(text)
        placed = lambda which: lambda x, s: PLACED[which](x, number(first, s), number(second, s))
        density = placed(kind)
    times = lambda q, u: u if q == 1 else "0" if q == 0 else rf"{tex(q)}\cdot {u}"

    def end():
        """Un estremo: una lettera, un numero, o il centro più un multiplo della scala."""
        which = rng.randrange(4)
        if which == 0:
            return letter(rng.choice("cd"))
        if which == 1:
            q = Fraction(rng.randint(-4, 6), rng.randint(1, 3))
            return tex(q), lambda s: float(q)
        q = Fraction(rng.randint(-3, 3), rng.randint(1, 2))
        return (rf"{centre[0]}+\left({times(q, scale[0])}\right)" if q else centre[0]), lambda s: centre[1](s) + float(q) * scale[1](s)

    def width():
        """Una larghezza: una lettera, un numero positivo, un multiplo della scala."""
        which = rng.randrange(3)
        if which == 0:
            return letter("c")
        q = Fraction(rng.randint(1, 5), rng.randint(1, 3))
        return (tex(q), lambda s: float(q)) if which == 1 else (times(q, scale[0]), lambda s: float(q) * scale[1](s))
    low, high, wide, shape = end(), end(), width(), rng.randrange(8)
    a, z = Fraction(rng.choice([-3, -2, -1, 2, 3])), Fraction(rng.randint(-2, 2))
    line = rf"{tex(a)}X{'+' if z >= 0 else ''}{tex(z)}"
    text = [f"X>{low[0]}", rf"X\le {high[0]}", f"{low[0]}<X<{high[0]}", rf"X<{low[0]}\lor X>{high[0]}", rf"|X-\left({low[0]}\right)|<{wide[0]}",
            rf"|X-\left({low[0]}\right)|>{wide[0]}", f"{line}<{high[0]}", f"X^{{2}}<{wide[0]}"][shape]
    turned = text.replace("<", "@").replace(">", "<").replace("@", ">").replace(r"\le ", r"\ge ")

    def tract(s, turn, shift):
        """L'intervallo dell'evento, e 1 se l'evento ne è il complementare."""
        u, v, w = low[1](s), high[1](s) + shift, wide[1](s) + shift
        if shape == 0:
            return (u + shift, inf, turn)
        if shape == 1:
            return (-inf, v, turn)
        if shape <= 3:
            return (v, u, shape - 2) if turn else (u, v, shape - 2)
        if shape <= 5:
            return (u - w, u + w, (shape - 4) ^ turn)
        if shape == 6:
            cut = (v - float(z)) / float(a)
            return (cut, inf, turn) if a < 0 else (-inf, cut, turn)
        return (-sqrt(w), sqrt(w), turn) if w > 0 else (0.0, 0.0, turn)

    def draw():
        s = {"m": rng.uniform(-2, 2), "v": rng.uniform(0.3, 3), "a": rng.uniform(-2, 2), "c": rng.uniform(-3, 8), "d": rng.uniform(-3, 8), "n": rng.uniform(0.5, 4)}
        s["b"] = (s["a"] if "(a,b)" in name else 0) + rng.choice([4, 16]) * rng.uniform(0.1, 1)
        return s

    def case(event, turn=0, shift=0, law=name, k=density):
        """La richiesta, e la funzione che ne dà il valore con le lettere sostituite, o None."""
        def value(s):
            (left, right, outside), (first, last) = tract(s, turn, shift), support(s)
            left, right, part = max(left, first), min(right, last), 0.0
            if left < right:
                part, _ = oracle(lambda x: k(x, s), left, right, [centre[1](s)])
            return None if part is None else 1 - part if outside else part
        return rf"\operatorname{{Prob}}_{{X\sim\operatorname{{{law}}}({event})", value
    cases = [case(text), case(turned, turn=1), case(text + "+1", shift=1)]
    if kind in PLACED:
        other = {"N": "Laplace", "Laplace": "Cauchy", "Cauchy": "N"}[kind]
        cases.append(case(text, law=other + "}" + rest, k=placed(other)))
    return cases, draw


def ordered(text, values):
    """1 se le condizioni A \\le B scritte in text valgono per values."""
    pairs = [part.split(r"\le ") for part in filter(None, re.split(r",\\ ", text))]
    return all(answer_value(u, values) <= answer_value(v, values) for u, v in pairs)


def tails(engine, checker, seed, count, work):
    """Genera gli intervalli, li confronta con la quadratura e falsifica i certificati."""
    rng = random.Random(1000003 * seed + 13)
    cases = [tailed(rng) for _ in range(count)]
    lines, text = run_engine(engine, work, f"tails_{seed}", [c[0][0][0] for c in cases])
    bugs = solved = missed = points = suspects = 0
    claims, blocks = [], {}
    for block in re.split(r"(?m)^certificate distribution", text)[1:]:
        block = "certificate distribution" + block[:block.index("\nend\n") + 5]
        source = bytes.fromhex(re.search(r"\nsource \d+ ([0-9a-f]+)", block).group(1)).decode()
        blocks[source.replace(r"\displaystyle ", "")] = block

    def compared_at(answer, value, draw):
        """Quante volte la risposta e l'integrale coincidono, e un punto in cui non coincidono, o None."""
        same = 0
        for _ in range(30):
            s = draw()
            wanted = value(s)
            if same == 6:
                break
            if wanted is None:
                continue
            given = [answer_value(v, s) for v, _, needs in (c.partition(r"\quad\text{for }") for c in answer.split(r";\quad")) if ordered(needs, s)]
            if not given or any(abs(wanted - v) > 5e-3 for v in given):
                return same, (s, wanted, given)
            same += 1
        return same, None
    for i, (((request, value), *_), draw) in enumerate(cases, 1):
        found = re.match(r"SOLVED (.*?): (.+)$", lines.get(i, ""))
        if not found:
            bugs += i not in lines
            missed += 1
            print(f"{'LIMIT ' + lines[i][:12] if i in lines else 'BUG no answer'} for {request}")
            continue
        solved += 1
        answer = found.group(2)
        same, wrong = compared_at(answer, value, draw)
        points += same
        if wrong:
            bugs += 1
            print(f"BUG {request} = {answer} at {wrong[0]}: {wrong[2]}, but the integral is {wrong[1]}")
        elif not same:
            suspects += 1
            print(f"SUSPECT {request} = {answer}: the integral is not known")
        if "certificate checked" not in found.group(1):
            bugs += 1
            print(f"BUG no certificate for {request}")
        if r"\quad" not in answer and i % 4 == 0:
            claims += [(rf"{request}={answer}+\frac{{1}}{{7}}", "FALSE"), (f"{request}={answer}", "PROVED")]
    lines, _ = run_engine(engine, work, f"tail_claims_{seed}", [c[0] for c in claims])
    for i, (claim, wanted) in enumerate(claims, 1):
        verdict = lines.get(i, "")
        if not verdict.startswith(wanted):
            limit = verdict.startswith("NOT PROVED")
            bugs += not limit
            print(f"{'LIMIT' if limit else 'BUG'} {claim} should be {wanted}: {verdict[:60]}")

    # I certificati falsificati: in un caso il valore spostato, una condizione
    # tolta o allentata; un caso di meno; l'evento o la legge cambiati. Se il verificatore ne accetta uno,
    # l'oracolo dice se l'enunciato è vero: una condizione può essere superflua, e
    # due eventi diversi possono avere la stessa probabilità.
    forged = []
    for ((request, value), *others), draw in cases:
        block = blocks.get(request)
        if not block:
            continue
        answers, whole = [], answer_of(block).split(r";\quad")
        for at, case in enumerate(whole):
            head, joint, needs = case.partition(r"\quad\text{for }")
            parts = needs.split(r",\ ") if needs else []
            changed = [rf"{head}+\frac{{1}}{{1000}}{joint}{needs}"]
            changed += [head + (joint if len(parts) > 1 else "") + r",\ ".join(parts[:k] + parts[k + 1:]) for k in range(len(parts))]
            changed += [head + joint + r",\ ".join(parts[:k] + [parts[k] + "+1"] + parts[k + 1:]) for k in range(len(parts))]
            answers += [r";\quad".join(whole[:at] + [c] + whole[at + 1:]) for c in changed]
            if len(whole) > 1:
                answers.append(r";\quad".join(whole[:at] + whole[at + 1:]))
        forged += [(altered(block, "answer", lambda _, a=a: a), a, value, draw) for a in answers]
        forged += [(altered(block, "source", lambda _, q=q: q), answer_of(block), v, draw) for q, v in others]
    wrong = accepted_by(checker, work / f"forged_tails_{seed}.cert", [f[0] for f in forged])
    true = 0
    for k in wrong:
        block, answer, value, draw = forged[k - 1]
        same, against = compared_at(answer, value, draw)
        if same and not against:
            true += 1
            continue
        bugs += 1
        print(f"BUG forged certificate accepted: {bytes.fromhex(re.search(r'source [0-9]+ ([0-9a-f]+)', block).group(1)).decode()} = {answer_of(block)}")
    replayed = accepted_by(checker, work / f"replay_tails_{seed}.cert", list(blocks.values()))
    bugs += len(blocks) - len(replayed)
    if len(replayed) < len(blocks):
        print(f"BUG {len(blocks) - len(replayed)} certificates are not accepted by the checker alone")
    print(f"seed {seed}: {count} intervals, {solved} solved ({len(blocks)} by the distribution function), {points} values compared, {len(claims)} equalities, {bugs} BUG, {suspects} SUSPECT, {missed} LIMIT; "
          f"replayed {len(replayed)}, forged {len(forged)}, accepted forgeries {len(wrong) - true}, altered but true {true}")


# --- Una lettera quantificata negli estremi o nei parametri di una probabilità. ---

def distribution(kind, a, b, x):
    """La ripartizione in x: 0 o 1 interi fuori dal sostegno, una frazione dove il conto è esatto."""
    if kind == "Uniform":
        return 0 if x <= a else 1 if x >= b else (x - a) / (b - a)
    if kind == "Gamma":
        return 0 if x <= 0 else 1 - exp(-x / b) * sum(float(x / b) ** j / gamma(j + 1) for j in range(int(a)))
    if kind == "Beta":
        n = int(a + b) - 1
        return 0 if x <= 0 else 1 if x >= 1 else sum(comb(n, j) * x ** j * (1 - x) ** (n - j) for j in range(int(a), n + 1))
    if kind == "Pareto":
        return 0 if x <= a else 1 - (a / x) ** int(b)
    if kind == "Laplace":
        return exp((x - a) / b) / 2 if x <= a else 1 - exp((a - x) / b) / 2
    if kind == "N":
        return erfc(float(a - x) / sqrt(2 * b)) / 2
    return 0.5 + atan((x - a) / b) / pi


SIGNS = {"=": lambda u, v: u == v, "<": lambda u, v: u < v, r"\le": lambda u, v: u <= v, ">": lambda u, v: u > v, r"\ge": lambda u, v: u >= v}


def lettered(rng):
    """Una richiesta o un enunciato in m: il testo, la probabilità in m (None fuori dal dominio), e chi confronta.

    Con un'ipotesi m op p la soglia è spesso il valore esatto in p, dove l'enunciato
    cambia da vero a falso.
    """
    F = Fraction
    scale, place = rng.choice([F(1), F(3, 2), F(2), F(3)]), F(rng.randint(-2, 2))
    fixed = [("Uniform", place, place + scale + 1), ("Uniform", F(0), scale), ("Gamma", F(rng.randint(1, 2)), scale), ("Beta", F(rng.randint(1, 2)), F(rng.randint(1, 2))),
             ("Pareto", scale, F(rng.randint(1, 3))), ("Laplace", place, scale), ("Cauchy", place, scale), ("N", place, scale), ("N", place, 4 * scale)]
    moving = [("Uniform}(0,m)", "Uniform", lambda m: (F(0), m), 1), ("Uniform}(-m,m)", "Uniform", lambda m: (-m, m), 1), ("Uniform}(m,m+2)", "Uniform", lambda m: (m, m + 2), 0),
              ("Gamma}(1,m)", "Gamma", lambda m: (F(1), m), 1), ("Pareto}(m,2)", "Pareto", lambda m: (m, F(2)), 1),
              (f"Laplace}}(m,{tex(scale)})", "Laplace", lambda m: (m, scale), 0), ("Cauchy}(m,1)", "Cauchy", lambda m: (m, F(1)), 0), ("Cauchy}(0,m)", "Cauchy", lambda m: (F(0), m), 1),
              (f"N}}(m,{tex(scale)})", "N", lambda m: (m, scale), 0), ("N}(1,m)", "N", lambda m: (F(1), m), 1)]
    bound, shift = F(rng.randint(-3, 4), rng.randint(1, 2)), F(rng.randint(-1, 2))
    if rng.random() < 0.6:
        kind, a, b = rng.choice(fixed)
        name, positive, given = rf"{kind}}}({tex(a)},{tex(b)})", 0, lambda m: (a, b)
        end, at = rng.choice([("m", lambda m: m), ("2m", lambda m: 2 * m), ("m+1", lambda m: m + 1), ("-m", lambda m: -m)])
    else:
        name, kind, given, positive = rng.choice(moving)
        end, at = tex(bound), lambda m: bound
    start = tex(shift)
    event, tract, outside = rng.choice([
        (rf"X\le {end}", lambda m: (None, at(m)), 0), (f"X>{end}", lambda m: (None, at(m)), 1), (f"{start}<X<{end}", lambda m: (shift, at(m)), 0),
        (rf"|X-\left({start}\right)|<{end}", lambda m: (shift - at(m), shift + at(m)), 0), (rf"|X-\left({start}\right)|\ge {end}", lambda m: (shift - at(m), shift + at(m)), 1)])

    def value(m):
        if positive and m <= 0:
            return None
        (left, right), (a, b) = tract(m), given(m)
        part = distribution(kind, a, b, right) - (0 if left is None else distribution(kind, a, b, left)) if left is None or left < right else 0
        return 1 - part if outside else part
    level, op, edge, side = rng.choice([F(0), F(1), F(1, 2), F(1, 4), F(3, 4), F(1, 3), F(9, 10)]), rng.choice(list(SIGNS)), F(rng.randint(-2, 5), rng.randint(1, 2)), rng.choice(["<", r"\le", ">", r"\ge"])
    asked = rng.randrange(3)
    if asked and rng.random() < 0.7:
        reached = value(edge)
        level = reached if isinstance(reached, Fraction) else level
        op = rng.choice(["<", r"\le", ">", r"\ge"])
    chance = rf"\operatorname{{Prob}}_{{X\sim\operatorname{{{name}}}({event})"

    def text(op, level):
        claim = f"{chance}{op}{tex(level)}" if op[0] != "\\" else f"{chance}{op} {tex(level)}"
        if not asked:
            return rf"\{{m \in \mathbb{{R}} \mid {claim}\}}"
        return rf"\forall m \in \mathbb{{R}}\ (m{op_text(side)}{tex(edge)}\implies {claim})" if asked == 2 else rf"\forall m \in \mathbb{{R}}\ ({claim})"
    op_text = lambda s: s + " " if s[0] == "\\" else s
    counts = lambda m: asked < 2 or SIGNS[side](m, edge)
    return {"asked": asked, "text": text, "op": op, "level": level, "value": value, "counts": counts, "edge": edge}


def belongs(answer, m):
    """1 se il numero m sta nell'insieme scritto, con tolleranza zero."""
    if answer.startswith(r"\nexists"):
        return False
    if answer.startswith(r"\forall"):
        return True
    for part in answer.split(r" \lor "):
        holds = True
        for chain in part.split(r" \land "):
            sides = re.split(r"\s*(\\le|\\ge|\\ne|<|>|=)(?![a-z])\s*", chain)
            numbers = [m if s == "m" else answer_value(s) for s in sides[::2]]
            holds = holds and all(u != v if s == r"\ne" else SIGNS[s](u, v) for u, s, v in zip(numbers, sides[1::2], numbers[1:]))
        if holds:
            return True
    return False


def unnamed(answer, note):
    """La risposta con un numero al posto di ogni radice r_{i}, che note chiude tra due decimali."""
    def middle(match):
        name = re.escape(match.group(0))
        near = re.search(rf"\(([-0-9.e]+) < {name} < ([-0-9.e]+)\)", note) or re.search(rf"{name} is the root of [^;]*?, between ([-0-9.e]+) and ([-0-9.e]+)", note)
        return tex((Fraction(near.group(1)) + Fraction(near.group(2))) / 2)
    return re.sub(r"r_\{\d+\}", middle, answer)


def borders(answer):
    """I numeri scritti in un insieme."""
    if "mathbb" in answer:
        return []
    sides = [s for s in re.split(r"\s*(?:\\lor|\\land|\\le|\\ge|\\ne|<|>|=)(?![a-z])\s*", answer) if s != "m"]
    return [answer_value(s) for s in sides]


def holds_at(case, m, op, level):
    """Il valore di verità in m, o None se m non conta o se il conto non basta a deciderlo.

    Dove la legge non esiste la probabilità non ha valore, e il confronto è falso.
    """
    value = case["value"](m)
    if not case["counts"](m):
        return None
    if value is None:
        return False
    if isinstance(value, float) and abs(value - level) < 1e-11:
        return None
    return SIGNS[op](value, level)


POINTS = sorted({Fraction(k, 7) for k in range(-49, 57)} | {Fraction(k, 2) for k in range(-14, 17)} | {Fraction(k, 1000) for k in (-1, 1)})


def refuted(case, answer, op, level):
    """Un punto in cui answer non è la risposta della richiesta con op e level, o None."""
    if case["asked"]:
        broken = next((m for m in [case["edge"], case["edge"] - Fraction(1, 10**6), case["edge"] + Fraction(1, 10**6), *POINTS] if holds_at(case, m, op, level) is False), None)
        return broken if answer == "true" else None if broken is not None else "nowhere"
    ends, last = borders(answer), None
    for m in ends:
        # Un estremo è un numero con la virgola, e di una radice con un nome si conoscono otto cifre: lì
        # la probabilità si confronta con la soglia a meno di un errore.
        value = case["value"](m)
        close = value is not None and abs(value - level) < 1e-7
        if belongs(answer, m) != (value is not None and SIGNS[op](level if close else value, level)):
            # Il conto in virgola mobile può mettere un estremo del sostegno dalla parte sbagliata.
            if value is None or not any(abs(m - q) < 1e-12 for q in POINTS):
                return m
    for m in POINTS:
        if any(abs(m - v) < 1e-7 for v in ends):
            last = None
            continue
        value, wanted = case["value"](m), holds_at(case, m, op, level)
        if wanted is not None and belongs(answer, m) != wanted:
            return m
        # Una soluzione di = tra due punti si vede dal cambio di segno.
        if op == "=" and value is not None and last is not None and (value - level) * (last[1] - level) < 0 and not any(last[0] < v < m for v in ends):
            return m
        last = None if value is None else (m, value)
    return None


def whole_certificates(text, kind):
    """I certificati di tipo kind che stanno al primo livello di text."""
    found, start, at = [], 0, 0
    while (end := text.find("\n", at)) >= 0:
        line, at = text[at:end], end + 1
        if line.startswith("certificate "):
            start = end - len(line)
        elif line.startswith(("child-bytes ", "inner-bytes ")):
            at += int(line.split()[1])
        elif line == "end" and text.startswith(f"certificate {kind}\n", start):
            found.append(text[start:at])
    return found


def regions(engine, checker, seed, count, work):
    """Genera richieste ed enunciati in una lettera, li confronta con la ripartizione e falsifica i certificati."""
    rng = random.Random(1000003 * seed + 14)
    cases, seen = [], set()
    while len(cases) < count:
        case = lettered(rng)
        if case["text"](case["op"], case["level"]) not in seen:
            seen.add(case["text"](case["op"], case["level"]))
            cases.append(case)
    lines, text = run_engine(engine, work, f"regions_{seed}", [c["text"](c["op"], c["level"]) for c in cases])
    blocks = {bytes.fromhex(re.search(r"\nsource \d+ ([0-9a-f]+)", b).group(1)).decode().replace(r"\displaystyle ", ""): b for b in whole_certificates(text, "letter-regions")}
    bugs = missed = 0
    tally = {"SOLVED": 0, "PROVED": 0, "FALSE": 0}
    forged = []
    for i, case in enumerate(cases, 1):
        line, request = lines.get(i, ""), case["text"](case["op"], case["level"])
        word = line.split(" ")[0].rstrip(":")
        if word not in tally:
            bugs += not line
            missed += 1
            print(f"{'LIMIT ' + line[:12] if line else 'BUG no answer'} for {request}")
            continue
        tally[word] += 1
        answer, _, note = ({"PROVED": "true", "FALSE": "false"}.get(word) or re.match(r"SOLVED .*?: (.+)$", line).group(1)).partition(" (r_{")
        note = "(r_{" + note
        wrong = refuted(case, unnamed(answer, note), case["op"], case["level"])
        if word == "FALSE" and wrong is not None:
            # La griglia può non avere punti che lo smentiscono: vale allora quello scritto.
            named = re.search(r"counterexample m = (.+?)[;,]", line + ";")
            wrong = None if named and holds_at(case, Fraction(answer_value(named.group(1))), case["op"], case["level"]) is False else wrong
        if wrong is not None:
            bugs += 1
            print(f"BUG {request}: {line[:160]} at {wrong}")
        if "certificate checked" not in line:
            bugs += 1
            print(f"BUG no certificate for {request}")
        block = blocks.get(request)
        if not block:
            continue
        # La risposta falsificata: un numero spostato, un estremo compreso o tolto, un pezzo in meno, o
        # l'altro valore di verità; e l'enunciato con un'altra soglia o un altro segno.
        parts = answer.split(r" \lor ")
        others = [("true" if answer == "false" else "false")] if case["asked"] else [r"\nexists m \in \mathbb{R}", r"\forall m \in \mathbb{R}"]
        if not case["asked"] and "mathbb" not in answer:
            others += [answer.replace(r"\le", "<"), answer.replace("<", r"\le"), answer + r" \lor m = 7", re.sub(r"(m (?:=|<|>|\\le|\\ge) )", r"\1\\frac{1}{1000} + ", answer)]
            others += [r" \lor ".join(parts[:k] + parts[k + 1:]) for k in range(len(parts)) if len(parts) > 1]
            others += [answer.replace("r_{2}", "r_{1}")]
        forged += [(altered(block, "answer", lambda _, a=a: a), unnamed(a, note), case, case["op"], case["level"]) for a in others if a != answer]
        for op, level in [(case["op"], case["level"] + Fraction(1, 1000)), *((s, case["level"]) for s in SIGNS if s != case["op"])]:
            forged.append((altered(block, "source", lambda _, q=case["text"](op, level): r"\displaystyle " + q), unnamed(answer, note), case, op, level))
    wrong, true = accepted_by(checker, work / f"forged_regions_{seed}.cert", [f[0] for f in forged]), 0
    for k in wrong:
        block, answer, case, op, level = forged[k - 1]
        if refuted(case, answer, op, level) is None:
            true += 1
            continue
        bugs += 1
        print(f"BUG forged certificate accepted: {case['text'](op, level)} with {answer}")
    replayed = accepted_by(checker, work / f"replay_regions_{seed}.cert", list(blocks.values()))
    bugs += len(blocks) - len(replayed)
    if len(replayed) < len(blocks):
        print(f"BUG {len(blocks) - len(replayed)} certificates are not accepted by the checker alone")
    print(f"seed {seed}: {count} statements in a letter, {tally['SOLVED']} solved, {tally['PROVED']} proved, {tally['FALSE']} false ({len(blocks)} by regions), {bugs} BUG, {missed} LIMIT; "
          f"replayed {len(replayed)}, forged {len(forged)}, accepted forgeries {len(wrong) - true}, altered but true {true}")


def main():
    """Legge gli argomenti ed esegue i controlli chiesti."""
    engine, checker, seed, count, folder, *only = sys.argv[1:]
    work = Path(folder)
    work.mkdir(parents=True, exist_ok=True)
    kinds = {"means": expectations, "maxima": maxima, "joint": joints, "squares": squares, "sets": sets, "extrema": extrema, "limits": limits, "counts": counts,
             "powers": powers, "convergences": convergences, "periodic": periodic, "measures": measures,
             "inequalities": inequalities, "moments": moments, "tails": tails, "regions": regions}
    for name in only or kinds:
        kinds[name](engine, checker, int(seed), int(count), work)


if __name__ == "__main__":
    main()
