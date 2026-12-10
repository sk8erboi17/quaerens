"""Fuzzing differenziale degli integrali (capitolo 30 e regola 9h di main.c).

Uso:

  python3 -I fuzz_integrals.py fuzz <eseguibile> <seme> <quanti> <cartella di lavoro>
      Costruisce a caso delle primitive F da famiglie note (polinomi,
      ln|a x + b| e ln(a x + b), arctan, e^{a x + b}, x^k e^{a x}, seni e
      coseni, e^{a x} sin(b x), x^k sin(q pi x) e x^k cos(q pi x),
      1/(a x + b)^k, radici di a x + b,
      ln(x^2 + p x + q), x ln x, x arctan x, tan, potenze di seni e coseni, e
      funzioni composte come e^{x^2}, sqrt(ln x), arctan(e^x)), con
      coefficienti razionali; ne calcola la derivata f con le regole di
      derivazione di questo file, e scrive in un file .tex della cartella di
      lavoro:
        - enunciati veri \\int f \\, dx = F + c, e varianti false (un
          coefficiente cambiato, un segno, un termine in più, un argomento
          spostato);
        - integrali definiti \\int_a^b f \\, dx = F(b) - F(a) su intervalli
          in cui f è continua, e varianti false del valore;
        - richieste \\int f \\, dx e \\int_a^b f \\, dx, di cui controlla la
          risposta del programma.
      Poi fa decidere il file al programma e confronta i verdetti con
      l'oracolo. Con la variabile d'ambiente FUZZ_NOTES stampa anche le righe
      NOTE.

  python3 -I fuzz_integrals.py improper <eseguibile> <seme> <quanti> <cartella di lavoro>
      Integrali impropri (30k, 30l): potenze (x + s)^{-p} all'infinito e
      (b - x)^{-p} vicino a un estremo, x^m e^{-k x}, 1/(x (ln x)^beta),
      1/(x^2 + 1) su una semiretta o su tutta la retta, ln x da 0, e
      funzioni non definite in un punto interno (1/(x - m)^2, 1/(x - m),
      la radice cubica reale di x - m), e funzioni che oscillano a un
      estremo infinito, P/Q per un seno o un coseno di w x + phi (30o). Per
      ognuno: il valore giusto, valori sbagliati, "= +\\infty", \\in e
      \\notin \\mathbb{R}, e la richiesta.
      L'oracolo: il valore in forma chiusa e la convergenza dai teoremi sugli
      esponenti (vedi improper_case()), con il valore ricontrollato da una
      quadratura a doppio esponenziale (tanh-sinh, exp-sinh), divisa nel
      punto interno, a due passi che devono concordare entro 10^-9 tra loro
      ed entro 10^-7 con la forma chiusa: se no la riga ORACLE, e il caso si
      scarta.

  python3 -I fuzz_integrals.py parameters <eseguibile> <seme> <quanti> <cartella di lavoro>
      Integrali con un parametro reale a (30j-1): richieste \\forall a \\in
      \\mathbb{R}\\ \\int f \\, dx e \\int_p^r f \\, dx (o \\mathbb{R}^{+}),
      con a nella frequenza o nell'esponente (x^k sin(q a x), x^k e^{q a x})
      o come coefficiente. L'oracolo legge la risposta per casi, controlla
      che copra a = 0 e a \\neq 0, e ogni caso a valori razionali di a con la
      quadratura o con il rapporto incrementale; poi fa decidere un secondo
      file con le risposte confermate riscritte come enunciati (da
      dimostrare) e con varianti sbagliate (da non dimostrare). Vedi il
      capitolo "Integrali con un parametro reale" più sotto.

  python3 -I fuzz_integrals.py audit2 <eseguibile> <seme> <quanti> <cartella di lavoro>
      Le famiglie della seconda sessione dell'audit: funzioni razionali con
      \\sqrt{p} nei coefficienti (30z-80), derivate di y \\ln^j(u) e^{g} e
      funzioni e^{l x} \\ln x senza primitiva elementare (30z-90), 1/\\ln(a x
      + b) e x^{s} e^{-c x} rifiutate attraverso una sostituzione (30z-100),
      funzioni per casi e con la parte intera (capitolo 190), e integrali
      definiti di Frullani, di Dirichlet, gaussiani, di Bose e Einstein e di
      Fermi e Dirac, di x^m \\ln^j x \\ln(1 \\pm x), di Mellin e del
      logaritmo del seno (capitolo 191), e valori principali di funzioni
      razionali con poli semplici (capitolo 192). Vedi il capitolo "Le
      famiglie della seconda sessione" più sotto.

  python3 -I fuzz_integrals.py families <eseguibile> <seme> <quanti> <cartella di lavoro>
      Le famiglie della regola 30z: funzioni razionali con un denominatore
      di grado 3-6 senza radici ripetute (richieste, e primitive scritte come
      somma sulle radici, giuste o con un numero cambiato), derivate di
      y e^{g}, y sin g, y cos g con g di grado 2 o 3, funzioni senza
      primitiva elementare per un teorema (c e^{g}, e^{a x}/(x - r),
      sin(a x)/(x - r), binomi di Čebyšëv), binomi elementari, polinomi per
      potenze di un logaritmo. L'oracolo calcola da sé le somme sulle radici
      (Durand-Kerner e il logaritmo complesso) e Phi (math.erf). Vedi il
      capitolo "Le famiglie della regola 30z" più sotto.

L'oracolo non usa il programma per decidere. Ha le sue regole di derivazione
(simboliche, sugli alberi di questo file), il suo calcolo con i numeri in
virgola mobile, la sua quadratura (Gauss-Legendre composta a 20 nodi, con due
suddivisioni che devono concordare) e il suo lettore del LaTeX che il
programma scrive nelle risposte. Vero e falso:
  - una primitiva è giusta per costruzione: f è la derivata di F. L'oracolo
    lo ricontrolla con il rapporto incrementale centrato, e scarta i casi in
    cui non torna;
  - una variante è falsa se in un punto in cui F e f sono definite e lisce
    la derivata della variante (simbolica) e f differiscono oltre 10^-4 della
    loro grandezza; altrimenti viene scartata;
  - un valore è giusto se coincide con la quadratura entro 10^-8, falso se
    ne dista oltre 10^-4; in mezzo il caso si scarta;
  - una risposta del programma è giusta se, in almeno tre punti, il suo
    rapporto incrementale centrato (con due passi diversi, che devono
    concordare) coincide con f entro 10^-5; sbagliata se in un punto ne
    dista oltre 10^-3 con tutti e due i passi.
Una differenza conta solo se supera anche il rumore di arrotondamento del
conto in virgola mobile, stimato da magnitude(): 3 e^{x^2} - 3 e^{x^2} in
x = 6 vale zero, ma i suoi termini sono grandi 10^17, e il valore calcolato
non dice nulla (è successo: l'oracolo ha segnalato come sbagliata una
primitiva giusta).
Le radici e le potenze a esponente frazionario hanno senso solo per basi
positive, come nel programma.

Righe stampate:

  BUG: il programma ha dimostrato un enunciato falso, ha detto FALSO di uno
       vero (o ha dato un controesempio x = p/q in cui F' = f), ha dato una
       risposta sbagliata; oppure ha stampato la riga WARNING, cioè un suo
       controllo indipendente ha smentito un suo passo.
  SUSPECT: l'oracolo non riesce a controllare una risposta del programma.
  NOTE: un enunciato vero non dimostrato, o una richiesta senza risposta
        (non è un errore).
"""
import math
import os
import random
import re
import subprocess
import sys
from fractions import Fraction as Fr

NOTES = bool(os.environ.get("FUZZ_NOTES"))


class Undefined(Exception):
    pass


class Unsupported(Exception):
    pass


# ---------------------------------------------------------------------------
# Alberi: tuple (tipo, figli...). Tipi: num (Fraction), x, add, sub, mul, div,
# neg, pow (base, esponente Fraction), exp (e^a), ln, lnabs, sin, cos, tan,
# atan, sqrt, root (radicando, indice), abs, pi, e; e a, il parametro reale
# della modalità parameters, che value() non sa calcolare: prima di un conto
# subst_a() gli sostituisce un razionale.
# ---------------------------------------------------------------------------

def N(v):
    return ("num", Fr(v))


X = ("x",)


def is_num(t, v=None):
    return t[0] == "num" and (v is None or t[1] == v)


def add(a, b):
    if is_num(a, 0):
        return b
    if is_num(b, 0):
        return a
    if is_num(a) and is_num(b):
        return N(a[1] + b[1])
    return ("add", a, b)


def sub(a, b):
    if is_num(b, 0):
        return a
    if is_num(a) and is_num(b):
        return N(a[1] - b[1])
    return ("sub", a, b)


def mul(a, b):
    if is_num(a, 0) or is_num(b, 0):
        return N(0)
    if is_num(a, 1):
        return b
    if is_num(b, 1):
        return a
    if is_num(a) and is_num(b):
        return N(a[1] * b[1])
    return ("mul", a, b)


def div(a, b):
    if is_num(b, 1):
        return a
    if is_num(a, 0):
        return N(0)
    if is_num(a) and is_num(b):
        return N(a[1] / b[1])
    return ("div", a, b)


def neg(a):
    if is_num(a):
        return N(-a[1])
    return ("neg", a)


def power(a, e):
    e = Fr(e)
    if e == 0:
        return N(1)
    if e == 1:
        return a
    return ("pow", a, e)


def has_x(t):
    if t[0] == "x":
        return True
    return any(has_x(c) for c in t[1:] if isinstance(c, tuple))


def d(t):
    """La derivata di t rispetto a x, con le regole di questo file."""
    k = t[0]
    if not has_x(t):
        return N(0)
    if k == "x":
        return N(1)
    if k == "add":
        return add(d(t[1]), d(t[2]))
    if k == "sub":
        return sub(d(t[1]), d(t[2]))
    if k == "neg":
        return neg(d(t[1]))
    if k == "mul":
        return add(mul(d(t[1]), t[2]), mul(t[1], d(t[2])))
    if k == "div":
        return div(sub(mul(d(t[1]), t[2]), mul(t[1], d(t[2]))), power(t[2], 2))
    if k == "pow":
        return mul(mul(N(t[2]), power(t[1], t[2] - 1)), d(t[1]))
    if k == "exp":
        return mul(t, d(t[1]))
    if k in ("ln", "lnabs"):
        return div(d(t[1]), t[1])
    if k == "sin":
        return mul(("cos", t[1]), d(t[1]))
    if k == "cos":
        return neg(mul(("sin", t[1]), d(t[1])))
    if k == "tan":
        return div(d(t[1]), power(("cos", t[1]), 2))
    if k == "atan":
        return div(d(t[1]), add(N(1), power(t[1], 2)))
    if k == "sqrt":
        return div(d(t[1]), mul(N(2), t))
    if k == "root":
        return div(mul(t, d(t[1])), mul(N(t[2]), t[1]))
    raise Unsupported(k)


def value(t, x):
    """Il valore di t in x, in virgola mobile; Undefined fuori dal dominio."""
    k = t[0]
    try:
        if k == "oracle":
            return t[1](x)
        if k == "num":
            return float(t[1])
        if k == "x":
            return x
        if k == "pi":
            return math.pi
        if k == "e":
            return math.e
        if k == "add":
            return value(t[1], x) + value(t[2], x)
        if k == "sub":
            return value(t[1], x) - value(t[2], x)
        if k == "neg":
            return -value(t[1], x)
        if k == "mul":
            return value(t[1], x) * value(t[2], x)
        if k == "div":
            b = value(t[2], x)
            if b == 0:
                raise Undefined()
            return value(t[1], x) / b
        if k == "pow":
            a, e = value(t[1], x), t[2]
            if isinstance(e, tuple):
                ev = value(e, x)
                if a <= 0:
                    raise Undefined()
                return math.exp(ev * math.log(a))
            if e.denominator == 1:
                if a == 0 and e < 0:
                    raise Undefined()
                return a ** int(e)
            if a <= 0:
                raise Undefined()
            return a ** float(e)
        if k == "exp":
            return math.exp(value(t[1], x))
        if k == "ln":
            a = value(t[1], x)
            if a <= 0:
                raise Undefined()
            return math.log(a)
        if k == "lnabs":
            a = value(t[1], x)
            if a == 0:
                raise Undefined()
            return math.log(abs(a))
        if k == "log":
            a, b = value(t[1], x), value(t[2], x)
            if a <= 0 or b <= 0 or b == 1:
                raise Undefined()
            return math.log(a) / math.log(b)
        if k == "abs":
            return abs(value(t[1], x))
        if k == "sin":
            return math.sin(value(t[1], x))
        if k == "cos":
            return math.cos(value(t[1], x))
        if k == "tan":
            c = math.cos(value(t[1], x))
            if c == 0:
                raise Undefined()
            return math.sin(value(t[1], x)) / c
        if k == "cot":
            s = math.sin(value(t[1], x))
            if s == 0:
                raise Undefined()
            return math.cos(value(t[1], x)) / s
        if k == "atan":
            return math.atan(value(t[1], x))
        if k == "sqrt":
            a = value(t[1], x)
            if a < 0:
                raise Undefined()
            return math.sqrt(a)
        if k == "cbrt":
            a = value(t[1], x)
            return math.copysign(abs(a) ** (1.0 / 3), a)
        if k == "root":
            a = value(t[1], x)
            if a < 0 or (a == 0 and False):
                raise Undefined()
            if a == 0:
                return 0.0
            return a ** (1.0 / t[2])
    except (OverflowError, ValueError, ZeroDivisionError):
        raise Undefined()
    raise Unsupported(k)


def finite_value(t, x):
    v = value(t, x)
    if v != v or abs(v) > 1e12:
        raise Undefined()
    return v


def magnitude(t, x):
    """La grandezza dei numeri che il calcolo di t in x attraversa: lo stesso
    conto con le somme fatte sui valori assoluti. L'errore di arrotondamento
    del valore è al più qualche 10^-16 volte questo numero: due termini
    grandi che si cancellano (3 e^{x^2} - 3 e^{x^2}) danno un valore piccolo
    e una grandezza grande, e lì un confronto tra valori non dice nulla."""
    k = t[0]
    if k in ("add", "sub"):
        return magnitude(t[1], x) + magnitude(t[2], x)
    if k == "neg":
        return magnitude(t[1], x)
    if k == "mul":
        return magnitude(t[1], x) * magnitude(t[2], x)
    if k == "div":
        return magnitude(t[1], x) / abs(value(t[2], x))
    return abs(value(t, x))


def noise(t, x):
    """Un margine oltre il quale una differenza dal valore di t in x non è
    rumore di arrotondamento."""
    try:
        return 1e-9 * magnitude(t, x)
    except (Undefined, ZeroDivisionError, OverflowError):
        return float("inf")


# ---------------------------------------------------------------------------
# LaTeX nel lettore del programma (capitolo 9 di main.c), con le parentesi
# \left( \right) dove servono.
# ---------------------------------------------------------------------------

def frac_tex(q):
    q = Fr(q)
    if q.denominator == 1:
        return str(q.numerator)
    s = "-" if q < 0 else ""
    return "%s\\frac{%d}{%d}" % (s, abs(q.numerator), q.denominator)


PREC = {"add": 1, "sub": 1, "neg": 1, "mul": 3, "div": 5, "pow": 4}


def prec(t):
    if t[0] == "num":
        return 1 if t[1] < 0 or t[1].denominator != 1 else 7
    if t[0] in ("x", "pi", "e", "a"):
        return 7
    return PREC.get(t[0], 5)


def wrap(t, need, bare):
    s = tex(t, bare)
    return "\\left(%s\\right)" % s if prec(t) < need else s


def tex(t, bare=False):
    k = t[0]
    if k == "num":
        return frac_tex(t[1])
    if k == "x":
        return "x"
    if k == "pi":
        return "\\pi"
    if k == "e":
        return "e"
    if k == "a":
        return "a"
    if k == "add":
        return "%s + %s" % (wrap(t[1], 1, bare), wrap(t[2], 2, bare))
    if k == "sub":
        return "%s - %s" % (wrap(t[1], 1, bare), wrap(t[2], 2, bare))
    if k == "neg":
        return "-%s" % wrap(t[1], 3, bare)
    if k == "mul":
        return "%s \\cdot %s" % (wrap(t[1], 3, bare), wrap(t[2], 4, bare))
    if k == "div":
        return "\\frac{%s}{%s}" % (tex(t[1], bare), tex(t[2], bare))
    if k == "pow":
        e = t[2]
        return "%s^{%s}" % (wrap(t[1], 6, bare), frac_tex(e))
    if k == "exp":
        return "e^{%s}" % tex(t[1], bare)
    if k == "ln":
        return "\\ln\\left(%s\\right)" % tex(t[1], bare)
    if k == "lnabs":
        return ("\\ln|%s|" if bare else "\\ln\\left|%s\\right|") % tex(t[1], bare)
    if k in ("sin", "cos", "tan"):
        a = t[1]
        if bare and a[0] == "mul" and is_num(a[1]) and a[1][1] > 0 and a[1][1].denominator == 1 and a[2] == X:
            return "\\%s %dx" % (k, a[1][1].numerator)
        if bare and a == X:
            return "\\%s x" % k
        return "\\%s\\left(%s\\right)" % (k, tex(a, bare))
    if k == "atan":
        return "\\arctan\\left(%s\\right)" % tex(t[1], bare)
    if k == "sqrt":
        return "\\sqrt{%s}" % tex(t[1], bare)
    if k == "root":
        return "\\sqrt[%d]{%s}" % (t[2], tex(t[1], bare))
    if k == "cbrt":
        return "\\sqrt[3]{%s}" % tex(t[1], bare)
    if k == "abs":
        return "\\left|%s\\right|" % tex(t[1], bare)
    raise Unsupported(k)


# ---------------------------------------------------------------------------
# Il lettore delle risposte del programma: le scrittura di put_node() e di
# put_rat() del capitolo 13, e quelle dei metodi del capitolo 30.
# ---------------------------------------------------------------------------

def tokenize(text):
    out, i = [], 0
    while i < len(text):
        c = text[i]
        if c.isspace():
            i += 1
        elif c.isdigit():
            j = i
            while j < len(text) and text[j].isdigit():
                j += 1
            out.append(("num", text[i:j]))
            i = j
        elif c.isalpha():
            out.append(("let", c))
            i += 1
        elif c == "\\":
            j = i + 1
            if j < len(text) and not text[j].isalpha():
                if text[j] in ",;!: ":
                    i = j + 1
                    continue
                raise Unsupported("command")
            while j < len(text) and text[j].isalpha():
                j += 1
            name = text[i + 1:j]
            i = j
            if name in ("left", "right"):
                while text[i].isspace():
                    i += 1
                delim = text[i]
                i += 1
                if delim == "|":
                    out.append(("abso" if name == "left" else "absc", "|"))
                elif delim in "([":
                    out.append(("open", "("))
                elif delim in ")]":
                    out.append(("close", ")"))
                else:
                    raise Unsupported("delimiter")
            elif name in ("displaystyle", "textstyle"):
                continue
            else:
                out.append(("cmd", name))
        else:
            if c == "(":
                out.append(("open", c))
            elif c == ")":
                out.append(("close", c))
            elif c == "|":
                out.append(("bar", c))
            else:
                out.append(("ch", c))
            i += 1
    out.append(("end", ""))
    return out


class Reader:
    def __init__(self, text):
        self.t = tokenize(text)
        self.i = 0

    def peek(self):
        return self.t[self.i]

    def take(self):
        tok = self.t[self.i]
        self.i += 1
        return tok

    def expect(self, kind, val=None):
        tok = self.take()
        if tok[0] != kind or (val is not None and tok[1] != val):
            raise Unsupported("expected %s %s, got %s" % (kind, val, tok))
        return tok

    def expr(self):
        k, v = self.peek()
        if (k, v) == ("ch", "-"):
            self.take()
            node = neg(self.term())
        else:
            if (k, v) == ("ch", "+"):
                self.take()
            node = self.term()
        while True:
            k, v = self.peek()
            if (k, v) == ("ch", "+"):
                self.take()
                node = ("add", node, self.term())
            elif (k, v) == ("ch", "-"):
                self.take()
                node = ("sub", node, self.term())
            else:
                return node

    def starts_factor(self):
        k, v = self.peek()
        return k in ("num", "let", "open", "abso") or (k == "cmd" and v in ("frac", "sqrt", "pi", "sin", "cos", "tan", "cot", "arctan", "ln", "log"))

    def term(self):
        node = self.factor()
        while True:
            k, v = self.peek()
            if (k, v) == ("cmd", "cdot"):
                self.take()
                node = ("mul", node, self.factor())
            elif self.starts_factor():
                node = ("mul", node, self.factor())
            else:
                return node

    def group(self):
        if self.peek() == ("ch", "{"):
            self.take()
            e = self.expr()
            self.expect("ch", "}")
            return e
        k, v = self.take()
        if k == "num":
            if len(v) > 1:
                raise Unsupported("digits")
            return N(int(v))
        if k == "let":
            return X if v == "x" else ("e",) if v == "e" else self._letter(v)
        raise Unsupported("group")

    def _letter(self, v):
        raise Unsupported("letter %s" % v)

    def factor(self):
        node = self.primary()
        while self.peek() == ("ch", "^"):
            self.take()
            e = self.group()
            node = power(node, e[1]) if is_num(e) else ("pow", node, e)
        return node

    def primary(self):
        k, v = self.take()
        if k == "num":
            return N(int(v))
        if k == "let":
            if v == "x":
                return X
            if v == "e":
                return ("e",)
            return self._letter(v)
        if k == "open":
            e = self.expr()
            self.expect("close")
            return e
        if k == "abso":
            e = self.expr()
            self.expect("absc")
            return ("abs", e)
        if k == "cmd":
            if v == "frac":
                a = self.group()
                b = self.group()
                return ("div", a, b)
            if v == "pi":
                return ("pi",)
            if v == "sqrt":
                if self.peek() == ("ch", "["):
                    self.take()
                    n = int(self.expect("num")[1])
                    self.expect("ch", "]")
                    return ("root", self.group(), n)
                return ("sqrt", self.group())
            if v in ("sin", "cos", "tan", "cot", "arctan", "ln", "log"):
                exponent = None
                base = None
                while self.peek() in (("ch", "^"), ("ch", "_")):
                    which = self.take()[1]
                    g = self.group()
                    if which == "^":
                        exponent = g
                    else:
                        base = g
                if self.peek()[0] == "open":
                    self.take()
                    arg = self.expr()
                    self.expect("close")
                else:
                    arg = self.factor()
                fn = {"arctan": "atan"}.get(v, v)
                if fn == "ln" and arg[0] == "abs":
                    node = ("lnabs", arg[1])
                elif fn == "log":
                    node = ("log", arg, base if base is not None else N(10))
                else:
                    node = (fn, arg)
                if exponent is not None:
                    node = power(node, exponent[1]) if is_num(exponent) else ("pow", node, exponent)
                return node
        raise Unsupported("primary %s %s" % (k, v))


def read_answer(text):
    r = Reader(text)
    e = r.expr()
    if r.peek()[0] != "end":
        raise Unsupported("trailing %s" % (r.peek(),))
    return e


# ---------------------------------------------------------------------------
# Le famiglie delle primitive.
# ---------------------------------------------------------------------------

def rq(rnd, small=False):
    """Un razionale a caso, non nullo."""
    while True:
        q = Fr(rnd.randint(-6, 6), rnd.choice([1, 1, 1, 2, 3, 4]) if not small else 1)
        if q != 0:
            return q


def lin(a, b):
    return add(mul(N(a), X), N(b))


def block(rnd):
    """Un pezzo di primitiva, con il suo coefficiente."""
    a, b = rq(rnd, True), rq(rnd)
    c = rq(rnd)
    kind = rnd.randrange(23)
    if kind == 0:
        body = power(X, rnd.randint(1, 5))
    elif kind == 1:
        body = ("lnabs", lin(a, b))
    elif kind == 2:
        body = ("ln", lin(abs(a), abs(b) + 1))
    elif kind == 3:
        body = ("atan", lin(a, b))
    elif kind == 4:
        body = ("exp", lin(a, b))
    elif kind == 5:
        body = mul(power(X, rnd.randint(1, 3)), ("exp", mul(N(a), X)))
    elif kind == 6:
        body = (rnd.choice(["sin", "cos"]), lin(a, b) if rnd.random() < 0.5 else mul(N(abs(a)), X))
    elif kind == 7:
        body = mul(("exp", mul(N(a), X)), (rnd.choice(["sin", "cos"]), mul(N(rq(rnd, True)), X)))
    elif kind == 8:
        body = power(lin(a, b), -rnd.randint(1, 3))
    elif kind == 9:
        body = ("sqrt", lin(abs(a), abs(b)))
    elif kind == 10:
        body = power(lin(abs(a), abs(b)), Fr(rnd.choice([1, 2, 4, 5]), 3))
    elif kind == 11:
        p = rnd.randint(-3, 3)
        q = Fr(p * p, 4) + rnd.randint(1, 4)
        body = ("ln", add(add(power(X, 2), mul(N(p), X)), N(q)))
    elif kind == 12:
        body = mul(power(X, rnd.randint(1, 2)), ("ln", X))
    elif kind == 13:
        body = mul(X, ("atan", X))
    elif kind == 14:
        body = ("tan", mul(N(abs(a)), X))
    elif kind == 15:
        body = power((rnd.choice(["sin", "cos"]), X), rnd.randint(2, 4))
    elif kind == 16:
        body = ("exp", power(X, 2))
    elif kind == 17:
        body = ("sqrt", ("ln", X))
    elif kind == 18:
        body = ("atan", ("exp", X))
    elif kind == 19:
        body = ("lnabs", ("lnabs", X))
    elif kind == 20:
        body = ("root", X, rnd.choice([3, 4, 6]))
    elif kind == 21:
        # Una frequenza con pi (30e): x^k sin(q pi x) o x^k cos(q pi x).
        wave = (rnd.choice(["sin", "cos"]), mul(mul(N(rq(rnd)), ("pi",)), X))
        k = rnd.randint(0, 3)
        body = mul(power(X, k), wave) if k else wave
    else:
        body = div(N(1), lin(a, b))
    return mul(N(c), body)


def primitive(rnd):
    F = block(rnd)
    for _ in range(rnd.choice([0, 0, 1, 1, 2])):
        F = add(F, block(rnd))
    return F


POINTS = [0.3, 1.4, -0.9, 2.5, -2.6, 4.5, 0.15, -0.35, 3.7, 6.0, -6.0, 1.7, 0.7, 5.2, -1.6]


def slope(F, x):
    """Il rapporto incrementale centrato di F in x, con due passi."""
    out = []
    for h in (1e-5, 3e-6):
        step = h * (1 + abs(x))
        out.append((finite_value(F, x + step) - finite_value(F, x - step)) / (2 * step))
    return out


def close(a, b, tol):
    return abs(a - b) <= tol * (1 + max(abs(a), abs(b)))


def check_primitive(F, f, points=POINTS):
    """'true' se F' = f (rapporto incrementale) in almeno tre punti e mai
    lontano, 'false' se in un punto è di sicuro diverso, 'unsure' altrimenti;
    con il punto in cui è falso."""
    agree = 0
    for x in points:
        try:
            fx = finite_value(f, x)
            s1, s2 = slope(F, x)
        except Undefined:
            continue
        if not close(s1, s2, 1e-6):
            continue
        if close(s1, fx, 1e-5):
            agree += 1
        elif not close(s1, fx, 1e-3) and not close(s2, fx, 1e-3) and abs(s1 - fx) > noise(f, x) + noise(F, x) / 1e-5:
            return "false", x
    return ("true" if agree >= 3 else "unsure"), None


def symbolic_false(G, f):
    """La variante G è falsa se la sua derivata simbolica è lontana da f in
    un punto in cui tutto è definito."""
    g = d(G)
    seen = 0
    for x in POINTS:
        try:
            a, b = finite_value(g, x), finite_value(f, x)
            finite_value(G, x)
        except Undefined:
            continue
        seen += 1
        if not close(a, b, 1e-4) and abs(a - b) > noise(g, x) + noise(f, x):
            return True
    return False


def variant(F, rnd):
    """Una variante di F: un numero cambiato, un segno, un termine in più."""
    nums = []

    def walk(t, path):
        if t[0] == "num":
            nums.append(path)
        for i, c in enumerate(t[1:], 1):
            if isinstance(c, tuple):
                walk(c, path + (i,))

    def replace(t, path, new):
        if not path:
            return new
        i = path[0]
        return t[:i] + (replace(t[i], path[1:], new),) + t[i + 1:]

    def get(t, path):
        for i in path:
            t = t[i]
        return t

    choice = rnd.randrange(4)
    if choice == 0 and nums:
        p = rnd.choice(nums)
        return replace(F, p, N(get(F, p)[1] + rnd.choice([1, -1])))
    if choice == 1:
        return add(F, rnd.choice([X, mul(N(rq(rnd)), power(X, 2)), ("sin", X), ("lnabs", X)]))
    if choice == 2 and F[0] in ("add", "sub"):
        return (F[0], F[1], neg(F[2]))
    return mul(N(2), F) if rnd.random() < 0.5 else neg(F)


def interval(f, rnd):
    """Un intervallo [a, b], a razionali, in cui f è definita e limitata."""
    for _ in range(20):
        a = Fr(rnd.randint(-40, 40), 10)
        b = a + Fr(rnd.randint(2, 25), 10)
        ok = True
        for k in range(401):
            x = float(a) + (float(b) - float(a)) * k / 400
            try:
                if abs(finite_value(f, x)) > 1e6:
                    ok = False
                    break
            except Undefined:
                ok = False
                break
        if ok:
            return a, b
    return None


GL_X = [-0.9931285991850949, -0.9639719272779138, -0.9122344282513259, -0.8391169718222188, -0.7463319064601508, -0.636053680726515,
        -0.5108670019508271, -0.37370608871541955, -0.2277858511416451, -0.07652652113349734, 0.07652652113349734, 0.2277858511416451,
        0.37370608871541955, 0.5108670019508271, 0.636053680726515, 0.7463319064601508, 0.8391169718222188, 0.9122344282513259,
        0.9639719272779138, 0.9931285991850949]
GL_W = [0.017614007139152118, 0.04060142980038694, 0.06267204833410907, 0.08327674157670475, 0.10193011981724044, 0.11819453196151841,
        0.13168863844917664, 0.14209610931838204, 0.14917298647260374, 0.15275338713072584, 0.15275338713072584, 0.14917298647260374,
        0.14209610931838204, 0.13168863844917664, 0.11819453196151841, 0.10193011981724044, 0.08327674157670475, 0.06267204833410907,
        0.04060142980038694, 0.017614007139152118]


def quadrature(f, a, b, pieces):
    total = 0.0
    width = (b - a) / pieces
    for k in range(pieces):
        lo = a + k * width
        for xi, wi in zip(GL_X, GL_W):
            total += wi * finite_value(f, lo + (xi + 1) * width / 2) * width / 2
    return total


def integral(f, a, b):
    """La quadratura, se due suddivisioni concordano; altrimenti None."""
    try:
        q1, q2 = quadrature(f, float(a), float(b), 16), quadrature(f, float(a), float(b), 40)
    except Undefined:
        return None
    return q2 if close(q1, q2, 1e-11) else None


def subst(t, x_value):
    if t == X:
        return x_value
    return tuple(subst(c, x_value) if isinstance(c, tuple) else c for c in t)


def number(t):
    return finite_value(t, 0.0)


# ---------------------------------------------------------------------------
# I casi, il programma, il confronto.
# ---------------------------------------------------------------------------

def make_case(rnd):
    """Un caso: il testo dell'\\item e ciò che l'oracolo ne sa."""
    F = primitive(rnd)
    f = d(F)
    bare = rnd.random() < 0.3
    truth, _ = check_primitive(F, f)
    if truth != "true":
        return None
    kind = rnd.randrange(6)
    if kind <= 1:
        G, label = F, "true"
        if kind == 1:
            G = variant(F, rnd)
            if not symbolic_false(G, f):
                return None
            label = "false"
        return {"text": "\\int %s \\, dx = %s + c" % (tex(f, bare), tex(G, bare)), "kind": "primitive", "truth": label, "F": G, "f": f}
    if kind == 2:
        return {"text": "\\int %s \\, dx" % tex(f, bare), "kind": "request", "f": f}
    span = interval(f, rnd)
    if span is None:
        return None
    a, b = span
    q = integral(f, a, b)
    if q is None:
        return None
    try:
        exact = sub(subst(F, N(b)), subst(F, N(a)))
        v = number(exact)
    except Undefined:
        return None
    if not close(v, q, 1e-8):
        return None
    bounds = "\\int_{%s}^{%s}" % (frac_tex(a), frac_tex(b))
    if kind == 3:
        return {"text": "%s %s \\, dx = %s" % (bounds, tex(f, bare), tex(exact, bare)), "kind": "definite", "truth": "true", "value": q, "f": f}
    if kind == 4:
        wrong = rnd.choice([add(exact, N(Fr(1, 7))), mul(exact, N(Fr(101, 100))), neg(exact), add(exact, N(1))])
        try:
            wv = number(wrong)
        except Undefined:
            return None
        if close(wv, q, 1e-4):
            return None
        return {"text": "%s %s \\, dx = %s" % (bounds, tex(f, bare), tex(wrong, bare)), "kind": "definite", "truth": "false", "value": q, "f": f}
    return {"text": "%s %s \\, dx" % (bounds, tex(f, bare)), "kind": "drequest", "value": q, "f": f}


def run_engine(exe, path):
    run = subprocess.run([exe, path], capture_output=True, text=True, timeout=7200)
    lines = [l for l in run.stdout.splitlines() if re.match(r"\s*\d+\. ", l)]
    warning = [l for l in run.stdout.splitlines() if l.startswith("WARNING")]
    return run, lines, warning


def classify(case, line):
    """Una riga BUG, SUSPECT o NOTE, oppure None."""
    text = line.split(". ", 1)[1]
    proved = text.startswith("PROVED")
    refuted = text.startswith("FALSE")
    solved = text.startswith("SOLVED")
    kind = case["kind"]
    if kind in ("primitive", "definite"):
        if proved and case["truth"] == "false":
            return "BUG: proved, but it is false"
        if refuted and case["truth"] == "true":
            return "BUG: refuted, but it is true"
        if refuted and kind == "primitive":
            point = re.search(r"x = (-?\d+)/(\d+)", text)
            if point and case["truth"] == "false":
                x = int(point.group(1)) / int(point.group(2))
                try:
                    if close(finite_value(d(case["F"]), x), finite_value(case["f"], x), 1e-7):
                        return "BUG: refuted at x = %s, where the derivative is the integrand" % point.group(0)[4:]
                except Undefined:
                    return "BUG: refuted at %s, where a side is not defined" % point.group(0)
        if solved:
            return "BUG: a statement answered as a request"
        if not proved and not refuted and case["truth"] == "true":
            return "NOTE: true, not proved"
        return None
    if refuted or proved:
        return "BUG: a request answered with %s" % text[:20]
    if not solved:
        return "NOTE: request not answered"
    answer = text.split(": ", 1)[1]
    if kind == "request":
        answer = answer.split(" + c")[0] if " + c (" in answer else answer[:-4] if answer.endswith(" + c") else answer
        try:
            G = read_answer(answer)
        except Unsupported as why:
            return "SUSPECT: the oracle cannot read the answer (%s): %s" % (why, answer[:200])
        truth, where = check_primitive(G, case["f"])
        if truth == "false":
            return "BUG: wrong antiderivative (at x = %s): %s" % (where, answer[:300])
        if truth == "unsure":
            return "SUSPECT: the oracle cannot confirm the antiderivative: %s" % answer[:300]
        return None
    try:
        v = number(read_answer(answer))
    except (Unsupported, Undefined) as why:
        return "SUSPECT: the oracle cannot read or compute the value (%s): %s" % (why, answer[:200])
    if close(v, case["value"], 1e-8):
        return None
    if not close(v, case["value"], 1e-4):
        return "BUG: wrong value %s, the quadrature gives %.15g" % (answer[:200], case["value"])
    return "SUSPECT: the value %s and the quadrature %.15g are close but not equal" % (answer[:200], case["value"])


def fuzz(exe, seed, count, work):
    rnd = random.Random(seed)
    cases = []
    while len(cases) < count:
        try:
            case = make_case(rnd)
        except (Undefined, Unsupported, ZeroDivisionError, OverflowError):
            case = None
        if case and len(case["text"]) < 3000:
            cases.append(case)
    os.makedirs(work, exist_ok=True)
    path = os.path.join(work, "fuzz_integrals_%d.tex" % seed)
    with open(path, "w", encoding="utf-8") as out:
        out.write("\\begin{enumerate}\n")
        for case in cases:
            out.write("\\item $\\displaystyle %s$\n" % case["text"])
        out.write("\\end{enumerate}\n")
    run, lines, warning = run_engine(exe, path)
    if len(lines) != len(cases) or run.returncode not in (0, 1):
        print("BUG: the program answered %d of %d items (exit %d)\n%s" % (len(lines), len(cases), run.returncode, run.stderr[-2000:]))
        return
    for w in warning:
        print("BUG: " + w)
    tally = {}
    for index, (case, line) in enumerate(zip(cases, lines), 1):
        problem = classify(case, line)
        key = (case["kind"], case.get("truth", "-"), line.split(". ", 1)[1].split(" ")[0])
        tally[key] = tally.get(key, 0) + 1
        if problem and (NOTES or not problem.startswith("NOTE")):
            print("%s\n   %d [%s]: %s" % (problem, index, line.split(". ", 1)[1][:120], case["text"][:400]))
    print("seed %d: %s" % (seed, ", ".join("%s/%s/%s=%d" % (k + (v,)) for k, v in sorted(tally.items()))))


# ---------------------------------------------------------------------------
# Gli integrali impropri (30k e 30l del programma).
#
# Famiglie con un valore noto in forma chiusa, scritto qui da conti a mano
# (le formule sono in improper_case()), e la convergenza decisa dai teoremi
# dei libri sugli esponenti, non dal programma: \int^{+\infty} (x + s)^{-p}
# converge se e solo se p > 1, \int_{b} (b - x)^{-p} se e solo se p < 1,
# \int^{+\infty} \frac{dx}{x (\ln x)^{\beta}} se e solo se \beta > 1. Ogni
# valore finito è ricontrollato con una quadratura tanh-sinh o exp-sinh
# (doppio esponenziale, che regge le singolarità negli estremi), a due passi
# che devono concordare con il valore chiuso entro 10^-7: se no il caso si
# scarta con una riga ORACLE.
# ---------------------------------------------------------------------------

def de_quadrature(g, a, b, h):
    """\\int_a^b g, con a e b finiti, per la sostituzione tanh-sinh:
    x = (a + b)/2 + (b - a)/2 tanh(pi/2 sinh s). I nodi vicini agli estremi
    si calcolano con la distanza dall'estremo, per non perdere cifre."""
    total, half = 0.0, (b - a) / 2
    k = 0
    while True:
        s = k * h
        done = True
        for sign in ((1,) if k == 0 else (1, -1)):
            u = math.pi / 2 * math.sinh(sign * s)
            if abs(u) > 350:
                continue
            w = half * math.pi / 2 * math.cosh(s) / math.cosh(u) ** 2
            gap = 2 * half / (math.exp(2 * abs(u)) + 1)  # distanza dall'estremo
            x = (b - gap) if u > 0 else (a + gap)
            if gap <= 0 or x <= a or x >= b:
                continue
            try:
                term = w * g(x)
            except (Undefined, ValueError, OverflowError, ZeroDivisionError):
                # Un nodo così vicino all'estremo che f vi esce dai numeri
                # (f ~ (b - x)^{-p}, con p < 1): il suo peso w f, che tende a
                # zero, si trascura; altrove è un errore.
                if gap < 1e-9 * (b - a):
                    continue
                return None
            total += term
            if abs(term) > 1e-18:
                done = False
        if k > 0 and done:
            break
        k += 1
        if k > 4000:
            return None
    return total * h


def de_infinite(g, a, h):
    """\\int_a^{+\\infty} g per exp-sinh: x = a + e^{pi/2 sinh s}."""
    total, k = 0.0, 0
    while True:
        done = True
        for sign in ((1,) if k == 0 else (1, -1)):
            s = sign * k * h
            u = math.pi / 2 * math.sinh(s)
            if u > 700 or u < -700:
                continue
            x = a + math.exp(u)
            if x <= a:
                continue
            w = math.pi / 2 * math.cosh(s) * math.exp(u)
            try:
                term = w * g(x)
            except (Undefined, ValueError, OverflowError, ZeroDivisionError):
                return None
            total += term
            if abs(term) > 1e-18:
                done = False
        if k > 0 and done:
            break
        k += 1
        if k > 4000:
            return None
    return total * h


def numeric_improper(f, a, b, middle=None):
    """La quadratura di f da a a b (a = None per -\\infty, b = None per
    +\\infty), divisa in middle se f lì non è definita, a due passi; None se
    non concordano."""
    if middle is not None:
        left, right = numeric_improper(f, a, middle), numeric_improper(f, middle, b)
        return None if left is None or right is None else left + right

    def g(x):
        # value() senza il tetto di finite_value(): vicino a un estremo
        # singolare (b - x)^{-p} supera 10^{12} con un peso che non è
        # trascurabile.
        v = value(f, x)
        if v != v or v in (float("inf"), float("-inf")):
            raise Undefined()
        return v
    out = []
    for h in (1 / 16, 1 / 32):
        if a is not None and b is not None:
            v = de_quadrature(g, float(a), float(b), h)
        elif a is not None:
            v = de_infinite(g, float(a), h)
        elif b is not None:
            v = de_infinite(lambda y: g(-y), -float(b), h)
        else:
            left, right = de_infinite(lambda y: g(-y), 0.0, h), de_infinite(g, 0.0, h)
            v = None if left is None or right is None else left + right
        if v is None:
            return None
        out.append(v)
    return out[1] if close(out[0], out[1], 1e-9) else None


def improper_case(rnd):
    """Un integrale improprio: (f, a, b, middle, verità, valore[, quadratura]),
    con a o b None per gli infiniti, middle il punto interno in cui f non è
    definita (o None), verità "finite", "plus", "minus" o "neither", il
    valore (un albero) se è finito, e, se serve, la funzione e gli estremi
    su cui fare la quadratura dopo una sostituzione: \\frac{1}{x (\\ln x)^2}
    va all'infinito troppo piano per l'exp-sinh, e con x = e^u diventa
    u^{-2}; (b - x)^{-p} si calcola meglio in u = b - x."""
    c = rq(rnd)
    kind = rnd.randrange(8)
    if kind == 0:
        # \int_a^{+\infty} c (x + s)^{-p}: per p > 1 vale c (a + s)^{1-p} / (p - 1).
        s = rnd.randint(-2, 3)
        a = Fr(rnd.randint(-s + 1, 4))
        p = Fr(rnd.choice([1, 2, 3, 4, 5, 6, 7, 8]), rnd.choice([1, 2, 3]))
        f = mul(N(c), power(add(X, N(s)), -p))
        if p > 1:
            return f, a, None, None, "finite", mul(N(c / (p - 1)), power(N(a + s), 1 - p))
        return f, a, None, None, "plus" if c > 0 else "minus", None
    if kind == 1:
        # \int_a^b c (b - x)^{-p}: per p < 1 vale c (b - a)^{1-p} / (1 - p).
        a = Fr(rnd.randint(-3, 2))
        b = a + rnd.randint(1, 3)
        p = Fr(rnd.choice([1, 1, 2, 3, 4, 5]), rnd.choice([1, 2, 3, 4]))
        f = mul(N(c), power(sub(N(b), X), -p))
        if p < 1:
            # La quadratura in u = b - x, perché b - x calcolato vicino a b
            # perde le cifre che servono.
            return f, a, b, None, "finite", mul(N(c / (1 - p)), power(N(b - a), 1 - p)), (mul(N(c), power(X, -p)), Fr(0), b - a)
        return f, a, b, None, "plus" if c > 0 else "minus", None
    if kind == 2:
        # \int_a^{+\infty} c x^m e^{-k x}, k > 0: c e^{-k a} / k per m = 0,
        # c e^{-k a} (k a + 1) / k^2 per m = 1.
        k = Fr(rnd.choice([1, 2, 3, 1, 1]), rnd.choice([1, 1, 2]))
        a = Fr(rnd.randint(-2, 3))
        m = rnd.choice([0, 1])
        e = ("exp", N(-k * a))
        f = mul(N(c), ("exp", mul(N(-k), X)))
        if m:
            return mul(X, f), a, None, None, "finite", mul(N(c * (k * a + 1) / (k * k)), e)
        return f, a, None, None, "finite", mul(N(c / k), e)
    if kind == 3:
        # \int_a^{+\infty} \frac{c}{x (\ln x)^{\beta}}, a > 1: per \beta > 1
        # vale c (\ln a)^{1 - \beta} / (\beta - 1).
        a = Fr(rnd.choice([2, 3, 5]))
        beta = Fr(rnd.choice([1, 2, 3, 1, 3]), rnd.choice([1, 1, 2]))
        f = div(N(c), mul(X, power(("ln", X), beta)))
        if beta > 1:
            return f, a, None, None, "finite", mul(N(c / (beta - 1)), power(("ln", N(a)), 1 - beta)), (div(N(c), power(X, beta)), math.log(a), None)
        return f, a, None, None, "plus" if c > 0 else "minus", None
    if kind == 4:
        # \int_a^{+\infty} \frac{c}{x^2 + 1} = c (\pi/2 - \arctan a); su tutta
        # la retta c \pi.
        f = div(N(c), add(power(X, 2), N(1)))
        if rnd.random() < 0.4:
            return f, None, None, None, "finite", mul(N(c), ("pi",))
        a = Fr(rnd.randint(-2, 2))
        return f, a, None, None, "finite", mul(N(c), sub(div(("pi",), N(2)), ("atan", N(a))))
    if kind == 5:
        # Un punto m interno in cui f non è definita: c/(x - m)^2 vale
        # \infty con il segno di c; c/(x - m) non converge e non è un
        # infinito; c / \sqrt[3]{x - m} converge, a
        # (3c/2) ((b - m)^{2/3} - (m - a)^{2/3}).
        m = Fr(rnd.randint(-2, 2))
        a, b = m - rnd.randint(1, 3), m + rnd.randint(1, 3)
        which = rnd.randrange(3)
        if which == 0:
            return div(N(c), power(sub(X, N(m)), 2)), a, b, m, "plus" if c > 0 else "minus", None
        if which == 1:
            return div(N(c), sub(X, N(m))), a, b, m, "neither", None
        f = div(N(c), ("cbrt", sub(X, N(m))))
        return f, a, b, m, "finite", mul(N(c * Fr(3, 2)), sub(power(N(b - m), Fr(2, 3)), power(N(m - a), Fr(2, 3))))
    if kind == 6:
        return oscillating_case(rnd)
    # \int_0^b c \ln x = c (b \ln b - b), b > 0.
    b = Fr(rnd.choice([1, 2, 3, 1]))
    return mul(N(c), ("ln", X)), Fr(0), b, None, "finite", mul(N(c), sub(mul(N(b), ("ln", N(b))), N(b)))


def oscillating_case(rnd):
    """h s(w x + phi) a un estremo infinito, con s un seno o un coseno e
    h = P/Q razionale, Q senza zeri sulla semiretta. La verità dai teoremi
    dei libri, non dal programma: se deg P < deg Q, h -> 0 e h' = O(x^{-2}),
    e per il criterio di Dirichlet l'integrale converge; se deg P = deg Q,
    h -> L != 0 e h - L = O(1/x): l'integrale di (h - L) s converge, quello
    di L s oscilla tra due valori, e l'integrale non converge e non è un
    infinito. Il valore non ha forma chiusa (il seno integrale): solo la
    convergenza."""
    shape = rnd.randrange(3)
    s = rnd.randint(-2, 2)
    if shape == 0:
        q, degree = add(power(X, 2), N(rnd.randint(1, 3))), 2
    elif shape == 1:
        q, degree = add(X, N(s)), 1
    else:
        q, degree = power(add(X, N(s)), 2), 2
    top = degree - 1 if rnd.random() < 0.7 else degree
    p = N(0)
    for i in range(top + 1):
        if i == top or rnd.random() < 0.5:
            p = add(p, mul(N(rq(rnd, True)), power(X, i)))
    w = rnd.choice([Fr(1), Fr(2), Fr(3), Fr(-1), Fr(1, 2)])
    arg = add(mul(N(w), X), N(rnd.choice([0, 0, 1, -2])))
    f = div(mul(p, (rnd.choice(["sin", "cos"]), arg)), q)
    truth = "finite" if top < degree else "neither"
    # Verso -\infty solo con Q = x^2 + r, che non si annulla mai.
    if shape == 0 and rnd.random() < 0.3:
        return f, None, Fr(rnd.randint(-3, 1)), None, truth, None
    return f, Fr(rnd.randint(-s + 1, 3) if shape else rnd.randint(-2, 3)), None, None, truth, None


def improper(exe, seed, count, work):
    rnd = random.Random(seed)
    cases = []
    while len(cases) < count:
        try:
            case = improper_case(rnd)
        except (Undefined, Unsupported, ZeroDivisionError):
            continue
        f, a, b, middle, truth, exact = case[:6]
        check = case[6] if len(case) > 6 else (f, a, b)
        lower = "-\\infty" if a is None else frac_tex(a)
        upper = "+\\infty" if b is None else frac_tex(b)
        head = "\\int_{%s}^{%s} %s \\, dx" % (lower, upper, tex(f))
        if truth == "finite" and exact is None:
            # Converge, senza un valore noto (oscillating_case()).
            cases.append((head + " \\in \\mathbb{R}", "true"))
            for wrong in (" \\notin \\mathbb{R}", " = +\\infty", " = -\\infty"):
                cases.append((head + wrong, "false"))
            cases.append((head, ("request", "finite", None)))
        elif truth == "finite":
            try:
                v = finite_value(exact, 0.0)
            except Undefined:
                continue
            q = numeric_improper(check[0], check[1], check[2], middle)
            if q is None or not close(q, v, 1e-7):
                print("ORACLE: the closed form %.15g and the quadrature %s disagree: %s" % (v, q, head))
                continue
            cases.append((head + " = " + tex(exact), "true"))
            cases.append((head + " \\in \\mathbb{R}", "true"))
            for wrong in (add(exact, N(1)), mul(exact, N(2)) if abs(v) > 1e-9 else add(exact, N(Fr(1, 3))), neg(exact) if abs(v) > 1e-9 else N(1)):
                try:
                    if close(finite_value(wrong, 0.0), v, 1e-6):
                        continue
                except Undefined:
                    continue
                cases.append((head + " = " + tex(wrong), "false"))
            cases.append((head + " = +\\infty", "false"))
            cases.append((head + " \\notin \\mathbb{R}", "false"))
            cases.append((head, ("request", "finite", v)))
        else:
            cases.append((head + " \\notin \\mathbb{R}", "true"))
            cases.append((head + " \\in \\mathbb{R}", "false"))
            cases.append((head + " = 0", "false"))
            if truth in ("plus", "minus"):
                cases.append((head + " = %s\\infty" % ("+" if truth == "plus" else "-"), "true"))
                cases.append((head + " = %s\\infty" % ("-" if truth == "plus" else "+"), "false"))
            else:
                cases.append((head + " = +\\infty", "false"))
                cases.append((head + " = -\\infty", "false"))
            cases.append((head, ("request", truth, None)))
    os.makedirs(work, exist_ok=True)
    path = os.path.join(work, "fuzz_improper_%d.tex" % seed)
    with open(path, "w", encoding="utf-8") as out:
        out.write("\\begin{enumerate}\n")
        for text, _ in cases:
            out.write("\\item $\\displaystyle %s$\n" % text)
        out.write("\\end{enumerate}\n")
    run, lines, warning = run_engine(exe, path)
    if len(lines) != len(cases) or run.returncode not in (0, 1):
        print("BUG: the program answered %d of %d items (exit %d)\n%s" % (len(lines), len(cases), run.returncode, run.stderr[-2000:]))
        return
    for w in warning:
        print("BUG: " + w)
    tally = {}
    for index, ((text, expected), line) in enumerate(zip(cases, lines), 1):
        answer = line.split(". ", 1)[1]
        verdict = answer.split(":")[0].split(" ")[0]
        problem = None
        if isinstance(expected, tuple):
            _, truth, v = expected
            key = "request"
            if verdict in ("PROVED", "FALSE"):
                problem = "BUG: a request answered with %s" % verdict
            elif verdict == "SOLVED":
                written = answer.split(": ", 1)[1].split(" (")[0]
                if written == "does not exist":
                    if truth != "neither":
                        problem = "BUG: answered that it does not exist, the integral is %s" % truth
                elif v is None and truth == "finite" and written not in ("+\\infty", "-\\infty"):
                    problem = "SUSPECT: a value the oracle does not know: %s" % written[:200]
                elif written in ("+\\infty", "-\\infty"):
                    if truth != ("plus" if written[0] == "+" else "minus"):
                        problem = "BUG: answered %s, the integral is %s" % (written, truth)
                else:
                    try:
                        w = finite_value(read_answer(written), 0.0)
                    except (Unsupported, Undefined) as why:
                        problem = "SUSPECT: the oracle cannot read the answer (%s): %s" % (why, written[:200])
                    else:
                        if truth != "finite" or not close(w, v, 1e-7):
                            problem = "BUG: answered %s, the integral is %s %s" % (written[:200], truth, v)
        else:
            key = expected
            if expected == "true" and verdict == "FALSE":
                problem = "BUG: true, but the program says FALSE"
            if expected == "false" and verdict == "PROVED":
                problem = "BUG: false, but the program says PROVED"
        tally[(key, verdict)] = tally.get((key, verdict), 0) + 1
        if problem:
            print("%s\n   %d [%s]: %s" % (problem, index, answer[:120], text[:400]))
    print("seed %d: %s" % (seed, ", ".join("%s/%s=%d" % (k + (v,)) for k, v in sorted(tally.items()))))


# ---------------------------------------------------------------------------
# Integrali con un parametro reale a (30j-1, 18n-3 e 9j di main.c).
#
# L'integrando ha a nella frequenza o nell'esponente, c x^k sin(q a x),
# c x^k cos(q a x), c x^k e^{q a x}, oppure come coefficiente, c a^m x^k, con
# a volte un termine senza a. La richiesta è \forall a \in D\ \int f \, dx o
# \forall a \in D\ \int_p^r f \, dx, con D = \mathbb{R} o \mathbb{R}^{+}; la
# risposta del programma è per casi, \begin{cases} A & a \neq 0 \\ B & a = 0
# \end{cases}, o una sola espressione se nessun denominatore contiene a.
#
# L'oracolo legge la risposta con il suo lettore, controlla che ogni valore
# di prova di a stia in un caso, e lì sostituisce ad a quel razionale: per un
# integrale definito confronta il valore con la quadratura di f, per uno
# indefinito controlla F' = f con il rapporto incrementale. Poi un secondo
# file riscrive le risposte confermate come enunciati, che il programma deve
# dimostrare (altrimenti NOTE), e le varianti sbagliate, che non deve
# dimostrare (BUG): il caso a = 0 spostato di 1 (o di x per una primitiva),
# il caso a \neq 0 spostato di 1/7 (o di x), il caso a \neq 0 da solo senza
# l'ipotesi a \neq 0 quando in a = 0 non è definito.
# ---------------------------------------------------------------------------

A = ("a",)

# I valori di prova del parametro: pochi e piccoli, perché e^{q a x} resti
# un numero in virgola mobile sensato negli intervalli e nei punti usati.
NONZERO_A = [Fr(9, 4), Fr(-3, 2), Fr(1, 3), Fr(-1), Fr(7, 5), Fr(-2, 7)]


def subst_a(t, a_value):
    """t con il razionale a_value al posto del parametro."""
    if t == A:
        return N(a_value)
    return tuple(subst_a(c, a_value) if isinstance(c, tuple) else c for c in t)


class ParamReader(Reader):
    """Il lettore delle risposte, che legge la lettera a come il parametro."""

    def _letter(self, v):
        if v == "a":
            return A
        raise Unsupported("letter %s" % v)


def read_param(text):
    r = ParamReader(text)
    e = r.expr()
    if r.peek()[0] != "end":
        raise Unsupported("trailing %s" % (r.peek(),))
    return e


def param_wave(rnd):
    """Un termine con a: la frequenza o l'esponente q a x, o il coefficiente a^m."""
    c, k = rq(rnd), rnd.randint(0, 2)
    q = rnd.choice([Fr(1), Fr(-1), Fr(2), Fr(1, 2), Fr(-2), Fr(3, 2)])
    arg = mul(mul(N(abs(q)), A), X)
    if q < 0:
        arg = neg(arg)
    kind = rnd.randrange(4)
    if kind == 3:
        inner = power(A, rnd.randint(1, 2))
    else:
        inner = ("exp", arg) if kind == 2 else (("sin", "cos")[kind], arg)
    return mul(N(c), mul(power(X, k), inner))


def param_free(rnd):
    """Un termine senza a."""
    c, kind = rq(rnd), rnd.randrange(3)
    if kind == 0:
        return mul(N(c), power(X, rnd.randint(0, 3)))
    q = rq(rnd, True)
    return mul(N(c), ("exp", mul(N(q), X)) if kind == 1 else (rnd.choice(["sin", "cos"]), mul(N(q), X)))


def param_request(rnd):
    """Una richiesta con il parametro, e ciò che l'oracolo ne sa."""
    f = param_wave(rnd)
    if rnd.random() < 0.3:
        f = add(f, param_wave(rnd))
    if rnd.random() < 0.4:
        f = add(f, param_free(rnd))
    positive = rnd.random() < 0.2
    domain = "\\mathbb{R}^{+}" if positive else "\\mathbb{R}"
    if rnd.random() < 0.5:
        return {"integral": "\\int %s \\, dx" % tex(f), "domain": domain, "positive": positive, "f": f, "bounds": None}
    p = Fr(rnd.randint(-4, 2), 2)
    r = p + Fr(rnd.randint(1, 6), 2)
    return {"integral": "\\int_{%s}^{%s} %s \\, dx" % (frac_tex(p), frac_tex(r), tex(f)), "domain": domain,
            "positive": positive, "f": f, "bounds": (p, r)}


def answer_of(line):
    """Il testo della risposta in una riga SOLVED, senza la nota sulla costante."""
    answer = line.split(". ", 1)[1].split(": ", 1)[1]
    return re.sub(r" \(c constant on every interval[^)]*\)$", "", answer)


def param_piece(text, definite):
    """L'albero di un caso della risposta; per una primitiva senza + c."""
    text = text.strip()
    if not definite:
        if text == "c":
            return N(0)
        if not text.endswith(" + c"):
            raise Unsupported("the constant")
        text = text[:-4]
    return read_param(text)


def param_cases(answer, definite):
    """La risposta come lista di (testo, albero, regione), con la regione
    "nonzero", "zero" o "all"; Unsupported se l'oracolo non la sa leggere."""
    answer = answer.strip()
    if not answer.startswith("\\begin{cases}"):
        return [(answer, param_piece(answer, definite), "all")]
    if not answer.endswith("\\end{cases}"):
        raise Unsupported("cases")
    rows = []
    for row in answer[len("\\begin{cases}"):-len("\\end{cases}")].split("\\\\"):
        if "&" not in row:
            raise Unsupported("a row without &")
        text, condition = row.rsplit("&", 1)
        region = {"a \\neq 0": "nonzero", "a = 0": "zero"}.get(condition.strip())
        if region is None:
            raise Unsupported("the condition %s" % condition.strip())
        rows.append((text.strip(), param_piece(text, definite), region))
    return rows


def in_region(region, a_value):
    return region == "all" or (region == "zero") == (a_value == 0)


def param_samples(case):
    return [a for a in NONZERO_A if a > 0] if case["positive"] else NONZERO_A + [Fr(0)]


def param_check(case, G, a_value):
    """None se l'albero G (un caso della risposta) è giusto per a = a_value,
    altrimenti una riga BUG o SUSPECT."""
    f = subst_a(case["f"], a_value)
    try:
        g = subst_a(G, a_value)
        if case["bounds"]:
            v = finite_value(g, 0.0)
        else:
            finite_value(g, POINTS[0])
    except Undefined:
        return ("BUG" if a_value == 0 else "SUSPECT") + ": the answer is not defined at a = %s" % a_value
    if not case["bounds"]:
        truth, where = check_primitive(g, f)
        if truth == "false":
            return "BUG: wrong antiderivative at a = %s, x = %s" % (a_value, where)
        return None if truth == "true" else "SUSPECT: the oracle cannot confirm the antiderivative at a = %s" % a_value
    q = integral(f, *case["bounds"])
    if q is None or close(v, q, 1e-8):
        return None
    if not close(v, q, 1e-4):
        return "BUG: wrong value at a = %s: %.15g, the quadrature gives %.15g" % (a_value, v, q)
    return "SUSPECT: at a = %s the value %.15g and the quadrature %.15g are close but not equal" % (a_value, v, q)


def param_answer(case, line):
    """Controlla una risposta SOLVED: ritorna (problema, casi letti)."""
    try:
        rows = param_cases(answer_of(line), case["bounds"] is not None)
    except Unsupported as why:
        return "SUSPECT: the oracle cannot read the answer (%s)" % why, None
    for a_value in param_samples(case):
        found = [row for row in rows if in_region(row[2], a_value)]
        if not found:
            return "BUG: no case of the answer covers a = %s" % a_value, None
        for _, G, _ in found:
            problem = param_check(case, G, a_value)
            if problem:
                return problem, None
    return None, rows


def shifted(text, definite, amount):
    """Il testo di un caso spostato: + amount per un valore, + x per una primitiva."""
    if definite:
        return "%s + %s" % (text, amount)
    return "x + c" if text == "c" else text[:-4] + " + x + c"


def param_claims(case, rows):
    """Gli enunciati tratti da una risposta confermata: (testo, atteso), con
    atteso "true" (da dimostrare) o "false" (da non dimostrare)."""
    definite = case["bounds"] is not None
    head = "\\forall a \\in %s\\ \\left(%%s%s = %%s\\right)" % (case["domain"], case["integral"])
    guarded = "\\forall a \\in \\mathbb{R}\\ \\left(a \\neq 0 \\implies %s = %%s\\right)" % case["integral"]
    claims = []
    if len(rows) == 1:
        text = rows[0][0]
        claims.append((head % ("", text), "true", case))
        claims.append((head % ("", shifted(text, definite, "\\frac{1}{7}")), "false", case))
        return claims
    region = {row[2]: row for row in rows}
    if set(region) != {"nonzero", "zero"}:
        return claims
    whole = "\\begin{cases} %s & a \\neq 0 \\\\ %s & a = 0 \\end{cases}"
    A_text, B_text = region["nonzero"][0], region["zero"][0]
    claims.append((head % ("", whole % (A_text, B_text)), "true", case))
    claims.append((head % ("", whole % (A_text, shifted(B_text, definite, "1"))), "false", case))
    claims.append((head % ("", whole % (shifted(A_text, definite, "\\frac{1}{7}"), B_text)), "false", case))
    claims.append((guarded % A_text, "true", case))
    claims.append((guarded % shifted(A_text, definite, "\\frac{1}{7}"), "false", case))
    try:
        finite_value(subst_a(region["nonzero"][1], Fr(0)), POINTS[0])
    except Undefined:
        claims.append((head % ("", A_text), "false", case))
    return claims


def counterexample_holds(case, claim, line):
    """Per un enunciato falso refutato: True se nel controesempio stampato
    (a = ..., e x = ... per una primitiva) l'enunciato in realtà vale."""
    text = line.split(". ", 1)[1]
    found = re.search(r"counterexample a = ([^;,]+)", text)
    if not found:
        return False
    try:
        a_value = Fr(read_number(found.group(1)))
    except (Unsupported, Undefined, ValueError):
        return False
    stated = claim.split(" = ", 1)[1] if "\\implies" in claim else None
    if stated is None or stated.startswith("\\begin"):
        return False
    stated = stated[:-len("\\right)")]
    try:
        G = subst_a(param_piece(stated, case["bounds"] is not None), a_value)
        f = subst_a(case["f"], a_value)
        if case["bounds"]:
            q = integral(f, *case["bounds"])
            return q is not None and close(finite_value(G, 0.0), q, 1e-7)
        point = re.search(r"x = ([^;,]+)", text)
        if not point:
            return False
        x = float(read_number(point.group(1)))
        s1, _ = slope(G, x)
        return close(s1, finite_value(f, x), 1e-7)
    except (Unsupported, Undefined):
        return False


def read_number(text):
    text = text.strip()
    if re.fullmatch(r"-?\d+(/\d+)?", text):
        return Fr(text)
    return Fr(number(read_answer(text))).limit_denominator(10 ** 9)


def write_items(path, texts):
    with open(path, "w", encoding="utf-8") as out:
        out.write("\\begin{enumerate}\n")
        for text in texts:
            out.write("\\item $\\displaystyle %s$\n" % text)
        out.write("\\end{enumerate}\n")


def parameters(exe, seed, count, work):
    rnd = random.Random(seed)
    cases = [param_request(rnd) for _ in range(count)]
    os.makedirs(work, exist_ok=True)
    tally = {}

    # Prima le richieste.
    path = os.path.join(work, "fuzz_integrals_parameters_%d_requests.tex" % seed)
    write_items(path, ["\\forall a \\in %s\\ %s" % (case["domain"], case["integral"]) for case in cases])
    run, lines, warning = run_engine(exe, path)
    if len(lines) != len(cases) or run.returncode not in (0, 1):
        print("BUG: the program answered %d of %d requests (exit %d)\n%s" % (len(lines), len(cases), run.returncode, run.stderr[-2000:]))
        return
    for w in warning:
        print("BUG: " + w)
    claims = []
    for index, (case, line) in enumerate(zip(cases, lines), 1):
        verdict = line.split(". ", 1)[1].split(" ")[0].rstrip(":")
        tally[("request", verdict)] = tally.get(("request", verdict), 0) + 1
        problem, rows = None, None
        if verdict in ("PROVED", "FALSE"):
            problem = "BUG: a request answered with %s" % verdict
        elif verdict != "SOLVED":
            problem = "NOTE: request not answered"
        else:
            problem, rows = param_answer(case, line)
        if rows:
            claims += param_claims(case, rows)
        if problem and (NOTES or not problem.startswith("NOTE")):
            print("%s\n   request %d [%s]: \\forall a \\in %s\\ %s" % (problem, index, line.split(". ", 1)[1][:300], case["domain"], case["integral"][:300]))

    # Poi gli enunciati tratti dalle risposte confermate.
    if not claims:
        print("seed %d: %s" % (seed, ", ".join("%s/%s=%d" % (k + (v,)) for k, v in sorted(tally.items()))))
        return
    path = os.path.join(work, "fuzz_integrals_parameters_%d_claims.tex" % seed)
    write_items(path, [text for text, _, _ in claims])
    run, lines, warning = run_engine(exe, path)
    if len(lines) != len(claims) or run.returncode not in (0, 1):
        print("BUG: the program answered %d of %d claims (exit %d)\n%s" % (len(lines), len(claims), run.returncode, run.stderr[-2000:]))
        return
    for w in warning:
        print("BUG: " + w)
    for index, ((text, expected, case), line) in enumerate(zip(claims, lines), 1):
        verdict = line.split(". ", 1)[1].split(" ")[0].rstrip(":")
        tally[(expected, verdict)] = tally.get((expected, verdict), 0) + 1
        problem = None
        if expected == "false" and verdict == "PROVED":
            problem = "BUG: false, but the program says PROVED"
        elif expected == "false" and verdict == "FALSE" and counterexample_holds(case, text, line):
            problem = "BUG: refuted at a point where the statement holds"
        elif expected == "true" and verdict == "FALSE":
            problem = "BUG: true (checked by the oracle), but the program says FALSE"
        elif expected == "true" and verdict != "PROVED":
            problem = "NOTE: true, not proved"
        if problem and (NOTES or not problem.startswith("NOTE")):
            print("%s\n   claim %d [%s]: %s" % (problem, index, line.split(". ", 1)[1][:200], text[:500]))
    print("seed %d: %s" % (seed, ", ".join("%s/%s=%d" % (k + (v,)) for k, v in sorted(tally.items()))))


# ---------------------------------------------------------------------------
# Le famiglie della regola 30z del programma: le somme sulle radici di un
# polinomio, l'equazione di Risch degli esponenziali di polinomi, le potenze
# di un logaritmo, i binomi di Čebyšëv.
#
# L'oracolo è indipendente dal programma:
#   - una somma sulle radici \sum_{P(\alpha)=0} c(\alpha) \ln(u - \alpha) la
#     calcola da sé: le radici complesse di P con l'iterazione di Durand e
#     Kerner (Weierstrass), poi la parte reale di \sum c(\alpha) Log(u -
#     \alpha) con il logaritmo principale di cmath; la derivata è il rapporto
#     incrementale, come per ogni altra primitiva;
#   - \Phi(t) = (1 + erf(t / \sqrt{2}))/2, con math.erf;
#   - la verità di "non elementare" viene da come si costruisce il caso, con
#     un teorema scritto qui: c e^{g} con g polinomio di grado almeno 2 e c
#     un numero (l'equazione di Risch y' + g' y = c non ha soluzioni
#     razionali per il grado); e^{a x}/(x - r), \sin(a x)/(x - r) (un polo
#     semplice); x^m (a + b x^n)^p con p, (m+1)/n e (m+1)/n + p non interi
#     (Čebyšëv). Le primitive elementari sono derivate da questo file (d()).
# Righe in più, oltre a quelle del modo fuzz:
#   BUG: il programma dice "no elementary antiderivative" di una funzione
#        che ne ha una (costruita come derivata).
# ---------------------------------------------------------------------------

import cmath


def poly_trim(p):
    while len(p) > 1 and p[-1] == 0:
        p = p[:-1]
    return p


def poly_add(a, b, k=1):
    n = max(len(a), len(b))
    return poly_trim([(a[i] if i < len(a) else 0) + k * (b[i] if i < len(b) else 0) for i in range(n)])


def poly_mul(a, b):
    out = [Fr(0)] * (len(a) + len(b) - 1)
    for i, u in enumerate(a):
        for j, v in enumerate(b):
            out[i + j] += u * v
    return poly_trim(out)


def poly_deriv(p):
    return poly_trim([i * p[i] for i in range(1, len(p))] or [Fr(0)])


def poly_divmod(a, b):
    a = list(a)
    q = [Fr(0)] * max(1, len(a) - len(b) + 1)
    while len(a) >= len(b) and any(a):
        k = a[-1] / b[-1]
        s = len(a) - len(b)
        q[s] = k
        for i, v in enumerate(b):
            a[s + i] -= k * v
        a = poly_trim(a[:-1]) if len(a) > 1 else [Fr(0)]
    return poly_trim(q), poly_trim(a)


def poly_gcd(a, b):
    while any(b):
        a, b = b, poly_divmod(a, b)[1]
    return a


def poly_tree(p, var):
    t = N(0)
    for k in range(len(p) - 1, -1, -1):
        if p[k] != 0:
            t = add(t, N(p[k]) if k == 0 else mul(N(p[k]), var if k == 1 else ("pow", var, Fr(k))))
    return t


def poly_tex(p, name):
    out = ""
    for k in range(len(p) - 1, -1, -1):
        c = p[k]
        if c == 0:
            continue
        body = "" if k == 0 else name if k == 1 else "%s^{%d}" % (name, k)
        mag = abs(c)
        coef = "" if (mag == 1 and body) else frac_tex(mag)
        out += (" - " if c < 0 else " + ") if out else ("-" if c < 0 else "")
        out += coef + body
    return out or "0"


ALPHA = ("alpha",)


def alpha_poly(t):
    """I coefficienti (Fraction) del polinomio in \\alpha scritto in t."""
    k = t[0]
    if k == "num":
        return [t[1]]
    if k == "alpha":
        return [Fr(0), Fr(1)]
    if k in ("add", "sub"):
        return poly_add(alpha_poly(t[1]), alpha_poly(t[2]), 1 if k == "add" else -1)
    if k == "neg":
        return poly_add([Fr(0)], alpha_poly(t[1]), -1)
    if k == "mul":
        return poly_mul(alpha_poly(t[1]), alpha_poly(t[2]))
    if k == "div" and t[2][0] == "num":
        return [c / t[2][1] for c in alpha_poly(t[1])]
    if k == "pow" and not isinstance(t[2], tuple) and t[2].denominator == 1 and t[2] >= 0:
        out = [Fr(1)]
        for _ in range(int(t[2])):
            out = poly_mul(out, alpha_poly(t[1]))
        return out
    raise Unsupported("not a polynomial in alpha")


def complex_roots(p):
    """Le radici di p (Fraction) con Durand-Kerner: Undefined se non converge."""
    n = len(p) - 1
    lead = complex(p[-1])
    c = [complex(v) / lead for v in p]
    roots = [(0.4 + 0.9j) ** k for k in range(n)]
    for _ in range(2000):
        moved = 0.0
        for i in range(n):
            num = 0j
            for v in reversed(c):
                num = num * roots[i] + v
            den = 1 + 0j
            for j in range(n):
                if j != i:
                    den *= roots[i] - roots[j]
            if den == 0:
                raise Undefined()
            step = num / den
            roots[i] -= step
            moved = max(moved, abs(step))
        if moved < 1e-15:
            return roots
    raise Undefined()


def cvalue(t, x, a):
    """Il valore complesso di t con x reale e \\alpha = a complessa."""
    k = t[0]
    if k == "alpha":
        return a
    if not tree_has(t, "alpha"):
        return complex(value(t, x))
    if k == "add":
        return cvalue(t[1], x, a) + cvalue(t[2], x, a)
    if k == "sub":
        return cvalue(t[1], x, a) - cvalue(t[2], x, a)
    if k == "neg":
        return -cvalue(t[1], x, a)
    if k == "mul":
        return cvalue(t[1], x, a) * cvalue(t[2], x, a)
    if k == "div":
        b = cvalue(t[2], x, a)
        if b == 0:
            raise Undefined()
        return cvalue(t[1], x, a) / b
    if k == "pow" and not isinstance(t[2], tuple) and t[2].denominator == 1:
        b = cvalue(t[1], x, a)
        if b == 0 and t[2] < 0:
            raise Undefined()
        return b ** int(t[2])
    if k in ("ln", "lnabs"):
        b = cvalue(t[1], x, a)
        if b == 0:
            raise Undefined()
        return cmath.log(b)
    raise Unsupported("complex %s" % k)


def tree_has(t, kind):
    if t[0] == kind:
        return True
    return any(tree_has(c, kind) for c in t[1:] if isinstance(c, tuple))


def rootsum_value(t, x):
    """Re \\sum_{P(\\alpha)=0} B(\\alpha), per t = ("rootsum", P, B)."""
    p = alpha_poly(t[1])
    if len(p) < 2:
        raise Undefined()
    total = 0j
    for r in complex_roots(p):
        total += cvalue(t[2], x, r)
    return total.real


def ncdf(v):
    return 0.5 * (1 + math.erf(v / math.sqrt(2)))


class FamilyReader(Reader):
    """Il lettore delle risposte, con le somme sulle radici e \\Phi."""

    def starts_factor(self):
        k, v = self.peek()
        return Reader.starts_factor(self) or (k == "cmd" and v in ("alpha", "Phi", "sum"))

    def primary(self):
        k, v = self.peek()
        if k == "cmd" and v == "alpha":
            self.take()
            return ALPHA
        if k == "cmd" and v == "Phi":
            self.take()
            self.expect("open")
            arg = self.expr()
            self.expect("close")
            return ("ncdf", arg)
        if k == "cmd" and v == "sum":
            self.take()
            self.expect("ch", "_")
            self.expect("ch", "{")
            left = self.expr()
            self.expect("ch", "=")
            right = self.expr()
            self.expect("ch", "}")
            return ("rootsum", sub(left, right), self.term())
        return Reader.primary(self)


def family_value(t, x):
    """value() con le somme sulle radici e \\Phi."""
    k = t[0]
    if k == "rootsum":
        return rootsum_value(t, x)
    if k == "ncdf":
        return ncdf(family_value(t[1], x))
    if k in ("add", "sub", "mul", "div", "neg") or (k == "pow" and tree_has(t, "rootsum")):
        parts = [family_value(c, x) if isinstance(c, tuple) else c for c in t[1:]]
        if k == "add":
            return parts[0] + parts[1]
        if k == "sub":
            return parts[0] - parts[1]
        if k == "mul":
            return parts[0] * parts[1]
        if k == "neg":
            return -parts[0]
        if k == "div":
            if parts[1] == 0:
                raise Undefined()
            return parts[0] / parts[1]
    if tree_has(t, "ncdf") or tree_has(t, "rootsum"):
        if k == "pow" and isinstance(t[2], tuple):
            return math.exp(family_value(t[2], x) * math.log(family_value(t[1], x)))
        raise Unsupported("family %s" % k)
    return value(t, x)


FAMILY_POINTS = POINTS + [-1.85, -2.2, -3.1, -4.4, -5.3, -7.7, 2.05, 3.3, 7.4, 8.1]


def family_check(G, f):
    """check_primitive() con family_value() per G, su più punti."""
    agree = 0
    for x in FAMILY_POINTS:
        try:
            fx = finite_value(f, x)
            out = []
            for h in (1e-5, 3e-6):
                step = h * (1 + abs(x))
                out.append((family_value(G, x + step) - family_value(G, x - step)) / (2 * step))
        except (Undefined, OverflowError, ValueError, ZeroDivisionError):
            continue
        s1, s2 = out
        if not close(s1, s2, 1e-6):
            continue
        if close(s1, fx, 1e-5):
            agree += 1
        elif not close(s1, fx, 1e-3) and not close(s2, fx, 1e-3):
            return "false", x
    return ("true" if agree >= 3 else "unsure"), None


def squarefree_poly(rnd, low, high):
    """Un polinomio a coefficienti interi di grado tra low e high, senza
    radici ripetute e senza la radice 0."""
    while True:
        n = rnd.randint(low, high)
        p = [Fr(rnd.randint(-3, 3)) for _ in range(n)] + [Fr(1)]
        if p[0] == 0:
            continue
        if len(poly_gcd(p, poly_deriv(p))) == 1:
            return p


def family_case(rnd):
    """Un caso: una richiesta, una primitiva affermata o una falsa."""
    kind = rnd.choice(["roots", "roots", "roots_claim", "roots_claim", "risch", "risch", "nonelementary", "binomial", "logpower", "abs", "euler",
                       "nested"])
    if kind == "abs":
        # |Q| con Q = c (x - r_1)...(x - r_k), a volte per x^2 + 1, e un
        # polinomio davanti.
        q = [Fr(rq(rnd, True))]
        for _ in range(rnd.randint(1, 3)):
            q = poly_mul(q, [-Fr(rnd.randint(-3, 3), rnd.choice([1, 1, 2])), Fr(1)])
        if rnd.random() < 0.3:
            q = poly_mul(q, [Fr(1), Fr(0), Fr(1)])
        front = poly_tree([Fr(rnd.randint(-2, 2)) for _ in range(rnd.randint(1, 2))] or [Fr(1)], X)
        if is_num(front, 0):
            front = N(1)
        f = mul(front, ("abs", poly_tree(q, X)))
        return {"kind": "request", "f": f, "text": "\\int %s \\, dx" % tex(f), "family": "abs"}
    if kind == "euler":
        # Una funzione razionale di x e di \sqrt{Q}, Q = x^2 + b x + c o
        # Q = (x - r_1)(x - r_2) o c (1 + k x^2) con c un quadrato.
        b, c0 = Fr(rnd.randint(-3, 3)), Fr(rnd.choice([1, 4, 9, 2, 3]))
        q = rnd.choice([[c0, b, Fr(1)], poly_mul([-Fr(rnd.randint(-3, 3)), Fr(1)], [-Fr(rnd.randint(-3, 3)), Fr(1)]), [Fr(1), Fr(0), Fr(rnd.randint(1, 3))]])
        root = ("sqrt", poly_tree(q, X))
        k = rq(rnd, True)
        f = rnd.choice([div(N(1), add(lin(1, k), root)), div(N(1), mul(lin(1, k), root)), div(X, add(N(1), root)), div(N(1), add(poly_tree(q, X), root))])
        return {"kind": "request", "f": f, "text": "\\int %s \\, dx" % tex(f), "family": "euler"}
    if kind == "nested":
        a, b, c = rnd.randint(1, 3), rnd.randint(1, 3), rnd.randint(0, 2)
        inner = ("sqrt", add(N(b), ("sqrt", lin(1, c))))
        f = rnd.choice([div(N(1), add(N(a), inner)), inner, div(X, inner)])
        return {"kind": "request", "f": f, "text": "\\int %s \\, dx" % tex(f), "family": "nested"}
    if kind in ("roots", "roots_claim"):
        q = squarefree_poly(rnd, 3, 6)
        top = poly_trim([Fr(rnd.randint(-3, 3)) for _ in range(rnd.randint(1, len(q) - 1))] or [Fr(1)])
        if not any(top):
            top = [Fr(1)]
        f = div(poly_tree(top, X), poly_tree(q, X))
        text = "\\int \\frac{%s}{%s} \\, dx" % (poly_tex(top, "x"), poly_tex(q, "x"))
        if kind == "roots":
            return {"kind": "request", "f": f, "text": text, "family": "roots"}
        # La primitiva del teorema: c = top/q', vera; falsa con un numero cambiato.
        wrong = rnd.random() < 0.5
        c_top = list(top)
        if wrong:
            c_top[0] += rnd.choice([1, -1, 2])
        claim = "\\sum_{%s = 0} \\frac{%s}{%s}\\ln\\left(x - \\alpha\\right)" % (poly_tex(q, "\\alpha"), poly_tex(c_top, "\\alpha"),
                                                                             poly_tex(poly_deriv(q), "\\alpha"))
        F = FamilyReader(claim).expr()
        truth, _ = family_check(F, f)
        if truth == "unsure":
            raise Undefined()
        return {"kind": "primitive", "f": f, "F": F, "truth": truth, "text": text + " = " + claim + " + c", "family": "roots"}
    if kind == "risch":
        # F = y e^{g}, y sin g o y cos g, con g di grado 2 o 3 e y un
        # polinomio o un polinomio su (x - r)^k.
        g = poly_trim([Fr(0)] + [Fr(rnd.randint(-2, 2)) for _ in range(rnd.randint(2, 3))])
        if len(g) < 3:
            raise Undefined()
        y = poly_tree([Fr(rnd.randint(-2, 2)) for _ in range(rnd.randint(1, 3))], X)
        if rnd.random() < 0.3:
            y = div(y, power(lin(1, -rq(rnd, True)), rnd.randint(1, 2)))
        G = poly_tree(g, X)
        F = mul(y, rnd.choice([("exp", G), ("sin", G), ("cos", G)]))
        f = d(F)
        if is_num(f, 0):
            raise Undefined()
        return {"kind": "request", "f": f, "text": "\\int %s \\, dx" % tex(f), "family": "risch"}
    if kind == "nonelementary":
        c = rq(rnd, True)
        g = poly_trim([Fr(0)] + [Fr(rnd.randint(-2, 2)) for _ in range(rnd.randint(2, 3))])
        if len(g) < 3:
            raise Undefined()
        r = rq(rnd, True)
        choice = rnd.choice(["gauss", "pole", "wave"])
        wave = rnd.choice(["exp", "sin", "cos"])
        if choice == "gauss":
            f = mul(N(c), (wave, poly_tree(g, X)))
        elif choice == "pole":
            f = div(("exp", mul(N(c), X)), lin(1, -r))
        else:
            f = div(rnd.choice([("sin", mul(N(c), X)), ("cos", mul(N(c), X))]), lin(1, -r))
        # La gaussiana e^{-a x^2 + b x} ha la sua primitiva con \Phi: non è
        # un caso di questo gruppo.
        if choice == "gauss" and wave == "exp" and len(g) == 3 and g[2] < 0:
            raise Undefined()
        return {"kind": "request", "f": f, "text": "\\int %s \\, dx" % tex(f), "family": "nonelementary"}
    if kind == "binomial":
        n = rnd.randint(1, 4)
        p = Fr(rnd.choice([-3, -2, -1, 1, 2, 3, 4, 5]), rnd.choice([2, 3, 4]))
        m = Fr(rnd.randint(-4, 4), rnd.choice([1, 1, 2, 3]))
        if p.denominator == 1:
            raise Undefined()
        a, b = rq(rnd, True), rq(rnd, True)
        f = mul(power(X, m) if m != 0 else N(1), ("pow", add(N(a), mul(N(b), power(X, Fr(n)))), p))
        ratio = (m + 1) / n
        elementary = ratio.denominator == 1 or (ratio + p).denominator == 1
        return {"kind": "request", "f": f, "text": "\\int %s \\, dx" % tex(f), "family": "binomial" if elementary else "nonelementary"}
    # Le potenze di un logaritmo: P(x) \ln^m(a x + b).
    a, b = rq(rnd, True), rq(rnd, True)
    P = poly_tree([Fr(rnd.randint(-2, 2)) for _ in range(rnd.randint(1, 4))], X)
    f = mul(P, power(("ln", lin(a, b)), rnd.randint(2, 5)))
    if is_num(P, 0):
        raise Undefined()
    return {"kind": "request", "f": f, "text": "\\int %s \\, dx" % tex(f), "family": "logpower"}


def family_classify(case, line):
    text = line.split(". ", 1)[1]
    family = case["family"]
    refused = "no elementary antiderivative" in text
    if case["kind"] == "primitive":
        if text.startswith("PROVED") and case["truth"] == "false":
            return "BUG: proved, but it is false"
        if text.startswith("FALSE") and case["truth"] == "true":
            return "BUG: refuted, but it is true"
        if not text.startswith("PROVED") and case["truth"] == "true":
            return "NOTE: true, not proved"
        return None
    if refused and family != "nonelementary":
        return "BUG: called not elementary, but it has an elementary antiderivative"
    if text.startswith("PROVED") or text.startswith("FALSE"):
        return "BUG: a request answered with %s" % text[:20]
    if not text.startswith("SOLVED"):
        if family == "nonelementary" and not refused:
            return "NOTE: not elementary, refused without the reason"
        return None if family == "nonelementary" else "NOTE: request not answered"
    answer = text.split(": ", 1)[1]
    answer = answer.split(" + c (")[0] if " + c (" in answer else answer[:-4] if answer.endswith(" + c") else answer
    try:
        G = FamilyReader(answer).expr()
    except Unsupported as why:
        return "SUSPECT: the oracle cannot read the answer (%s): %s" % (why, answer[:200])
    truth, where = family_check(G, case["f"])
    if truth == "false":
        return "BUG: wrong antiderivative (at x = %s): %s" % (where, answer[:300])
    if family == "nonelementary":
        return "BUG: an antiderivative of a function that has no elementary one: %s" % answer[:300]
    if truth == "unsure":
        return "SUSPECT: the oracle cannot confirm the antiderivative: %s" % answer[:300]
    return None


def families(exe, seed, count, work):
    rnd = random.Random(seed)
    cases = []
    while len(cases) < count:
        try:
            case = family_case(rnd)
        except (Undefined, Unsupported, ZeroDivisionError, OverflowError):
            case = None
        if case and len(case["text"]) < 3000:
            cases.append(case)
    os.makedirs(work, exist_ok=True)
    path = os.path.join(work, "fuzz_integral_families_%d.tex" % seed)
    with open(path, "w", encoding="utf-8") as out:
        out.write("\\begin{enumerate}\n")
        for case in cases:
            out.write("\\item $\\displaystyle %s$\n" % case["text"])
        out.write("\\end{enumerate}\n")
    run, lines, warning = run_engine(exe, path)
    if len(lines) != len(cases) or run.returncode not in (0, 1):
        print("BUG: the program answered %d of %d items (exit %d)\n%s" % (len(lines), len(cases), run.returncode, run.stderr[-2000:]))
        return
    for w in warning:
        print("BUG: " + w)
    tally = {}
    for index, (case, line) in enumerate(zip(cases, lines), 1):
        problem = family_classify(case, line)
        key = (case["family"], case["kind"], line.split(". ", 1)[1].split(" ")[0])
        tally[key] = tally.get(key, 0) + 1
        if problem and (NOTES or not problem.startswith("NOTE")):
            print("%s\n   %d [%s]: %s" % (problem, index, line.split(". ", 1)[1][:160], case["text"][:400]))
    print("seed %d: %s" % (seed, ", ".join("%s/%s/%s=%d" % (k + (v,)) for k, v in sorted(tally.items()))))


# ---------------------------------------------------------------------------
# Le famiglie della seconda sessione: 30z-80 (i coefficienti con una radice
# quadrata), 30z-90 (un logaritmo nei coefficienti dell'equazione di Risch),
# 30z-100 (il rifiuto attraverso una sostituzione), il capitolo 190 (le
# funzioni per casi e la parte intera) e il capitolo 191 (gli integrali
# definiti con un valore noto).
#
# L'oracolo, che non chiede nulla al programma:
#   - le primitive con il rapporto incrementale (family_check()), con la
#     parte intera calcolata da sé (floor_value()) e i casi letti da sé
#     (read_cases());
#   - i valori degli integrali per pezzi con le frazioni esatte: le
#     primitive dei polinomi, pezzo per pezzo (piece_integral());
#   - i valori di 191 con la quadratura a doppio esponenziale
#     (numeric_improper()) e, per \sin(w x)/x senza smorzamento, con la
#     quadratura su [0, R] più la coda di Si per parti (sine_tail()): conti
#     diversi dai teoremi del programma;
#   - i rifiuti: una funzione di una famiglia senza primitiva elementare per
#     un teorema (e^{l x} \ln x, 1/\ln(a x + b), x^{s} e^{-c x} con s non
#     intero) non deve avere una risposta.
# ---------------------------------------------------------------------------

def floor_tex(arg):
    return "\\lfloor %s \\rfloor" % tex(arg)


def poly_value_exact(p, x):
    """Il valore esatto del polinomio p (Fraction, dal grado 0) in x."""
    out = Fr(0)
    for c in reversed(p):
        out = out * x + c
    return out


def poly_primitive_exact(p):
    return [Fr(0)] + [c / (k + 1) for k, c in enumerate(p)]


def piece_integral(pieces, a, b):
    """\\int_a^b di una funzione con i pezzi [(lo, hi, p)] (lo, hi Fraction o
    None, p un polinomio), esatto."""
    total = Fr(0)
    for lo, hi, p in pieces:
        left = a if lo is None or lo < a else lo
        right = b if hi is None or hi > b else hi
        if left >= right:
            continue
        P = poly_primitive_exact(p)
        total += poly_value_exact(P, right) - poly_value_exact(P, left)
    return total


def floor_value(t, x):
    """value() con la parte intera."""
    k = t[0]
    if k == "floor":
        return float(math.floor(floor_value(t[1], x)))
    if k in ("add", "sub", "mul", "div", "neg") or (k == "pow" and tree_has(t, "floor")):
        parts = [floor_value(c, x) if isinstance(c, tuple) else c for c in t[1:]]
        if k == "add":
            return parts[0] + parts[1]
        if k == "sub":
            return parts[0] - parts[1]
        if k == "mul":
            return parts[0] * parts[1]
        if k == "neg":
            return -parts[0]
        if k == "div":
            if parts[1] == 0:
                raise Undefined()
            return parts[0] / parts[1]
        if k == "pow":
            return parts[0] ** int(parts[1])
    return value(t, x)


class PieceReader(FamilyReader):
    """Il lettore delle risposte, con la parte intera \\left\\lfloor u \\right\\rfloor."""

    def starts_factor(self):
        k, v = self.peek()
        return FamilyReader.starts_factor(self) or (k == "cmd" and v == "lfloor")

    def primary(self):
        k, v = self.peek()
        if k == "cmd" and v == "lfloor":
            self.take()
            arg = self.expr()
            self.expect("cmd", "rfloor")
            return ("floor", arg)
        return FamilyReader.primary(self)


def piece_tokens(text):
    """tokenize() con \\left\\lfloor e \\right\\rfloor come \\lfloor e \\rfloor."""
    return tokenize(text.replace("\\left\\lfloor", "\\lfloor").replace("\\right\\rfloor", "\\rfloor"))


def read_piece(text):
    r = PieceReader("0")
    r.t = piece_tokens(text)
    r.i = 0
    e = r.expr()
    if r.peek()[0] != "end":
        raise Unsupported("trailing %s" % (r.peek(),))
    return e


def read_cases(text):
    """I casi di una risposta \\begin{cases} v & c \\\\ ... \\end{cases}: una
    lista di (basso, basso compreso, alto, alto compreso, albero), con gli
    estremi Fraction o None."""
    body = text.strip()
    if not body.startswith("\\begin{cases}") or not body.endswith("\\end{cases}"):
        raise Unsupported("cases")
    body = body[len("\\begin{cases}"):-len("\\end{cases}")]
    out = []
    for row in body.split("\\\\"):
        if not row.strip():
            continue
        value_text, condition = row.split("&")
        parts = re.split(r"(\\le|<)", condition.replace(" ", ""))
        low = high = None
        low_in = high_in = False
        if parts[0] == "x":
            high, high_in = read_number(parts[2]), parts[1] == "\\le"
        elif len(parts) == 3:
            low, low_in = read_number(parts[0]), parts[1] == "\\le"
        else:
            low, low_in = read_number(parts[0]), parts[1] == "\\le"
            high, high_in = read_number(parts[4]), parts[3] == "\\le"
        out.append((low, low_in, high, high_in, read_piece(value_text)))
    return out


def cases_value(cases, x):
    for low, low_in, high, high_in, t in cases:
        if low is not None and (x < low or (x == low and not low_in)):
            continue
        if high is not None and (x > high or (x == high and not high_in)):
            continue
        return floor_value(t, x)
    raise Undefined()


def sine_tail(w, R):
    """\\int_R^\\infty \\sin(w x)/x dx, w > 0, per parti: con T = w R, la coda
    di Si, \\frac{\\cos T}{T} (1 - \\frac{2}{T^2} + \\frac{24}{T^4}) +
    \\frac{\\sin T}{T^2} (1 - \\frac{6}{T^2} + \\frac{120}{T^4}), con un errore
    sotto 10^{-12} per T \\ge 200."""
    T = w * R
    return math.cos(T) / T * (1 - 2 / T ** 2 + 24 / T ** 4) + math.sin(T) / T ** 2 * (1 - 6 / T ** 2 + 120 / T ** 4)


def audit2_case(rnd):
    """Un caso: una richiesta, un enunciato vero o falso."""
    kind = rnd.choice(["norm", "norm", "explog", "explog", "explog_none", "substitution", "substitution_ok", "cases", "cases", "cases_def",
                       "floor_def", "floor", "frullani", "dirichlet", "gauss", "bose", "logs", "mellin", "logsine", "pv"])
    if kind == "norm":
        # Una funzione razionale con \sqrt{p} in un coefficiente del
        # denominatore (o del numeratore).
        p = rnd.choice([2, 3, 5])
        r = ("sqrt", N(p))
        b, c = Fr(rnd.randint(-2, 2)), Fr(rnd.randint(1, 4))
        den = add(add(power(X, 2), mul(add(N(b), r), X)), N(c)) if rnd.random() < 0.7 else add(X, add(N(b), r))
        top = rnd.choice([N(1), X, add(X, r), mul(N(rnd.randint(1, 3)), r)])
        f = div(top, den)
        return {"kind": "request", "f": f, "text": "\\int %s \\, dx" % tex(f), "family": "norm"}
    if kind == "explog":
        # F = y \ln^j(u) e^{g}: la richiesta della sua derivata, o F stessa
        # affermata, giusta o con un termine in più.
        g = poly_trim([Fr(0)] + [Fr(rnd.choice([-2, -1, 1, 2, 3]))] + ([Fr(rnd.choice([-1, 1]))] if rnd.random() < 0.3 else []))
        y = poly_tree([Fr(rnd.randint(-2, 2)) for _ in range(rnd.randint(1, 2))] or [Fr(1)], X)
        if is_num(y, 0):
            y = N(1)
        u = rnd.choice([X, lin(rnd.choice([1, 2]), rnd.choice([1, 2]))])
        F = mul(mul(y, power(("ln", u), rnd.randint(1, 2))), ("exp", poly_tree(g, X)))
        f = d(F)
        choice = rnd.random()
        if choice < 0.5:
            return {"kind": "request", "f": f, "text": "\\int %s \\, dx" % tex(f), "family": "explog"}
        wrong = choice < 0.75
        G = add(F, X) if wrong else F
        return {"kind": "primitive", "f": f, "F": G, "truth": "false" if wrong else "true", "text": "\\int %s \\, dx = %s + c" % (tex(f), tex(G)),
                "family": "explog"}
    if kind == "explog_none":
        l = Fr(rnd.choice([-3, -2, -1, 1, 2, 3]))
        f = mul(N(rq(rnd, True)), mul(("exp", mul(N(l), X)), ("ln", X)))
        return {"kind": "request", "f": f, "text": "\\int %s \\, dx" % tex(f), "family": "nonelementary"}
    if kind == "substitution":
        if rnd.random() < 0.5:
            a, b = rnd.choice([1, 2, 3]), rnd.choice([0, 1, 2])
            f = div(N(1), ("ln", lin(a, b)))
        else:
            # Con s mezzo intero la primitiva si scrive con \\Phi (30z-15):
            # non è un caso di questo gruppo.
            s = Fr(rnd.choice([1, 2, 4, 7]), rnd.choice([3, 5]))
            f = mul(power(X, s), ("exp", mul(N(-rnd.choice([1, 2, 3])), X)))
        return {"kind": "request", "f": f, "text": "\\int %s \\, dx" % tex(f), "family": "nonelementary"}
    if kind == "substitution_ok":
        f = rnd.choice([div(N(1), mul(X, ("ln", X))), ("exp", ("sqrt", X)), div(("ln", lin(2, 1)), lin(2, 1))])
        return {"kind": "request", "f": f, "text": "\\int %s \\, dx" % tex(f), "family": "substitution"}
    if kind in ("cases", "cases_def"):
        breaks = sorted(rnd.sample([Fr(-2), Fr(-1), Fr(-1, 2), Fr(0), Fr(1, 2), Fr(1), Fr(2)], rnd.randint(1, 2)))
        polys = [[Fr(rnd.randint(-2, 2)) for _ in range(rnd.randint(1, 3))] for _ in range(len(breaks) + 1)]
        pieces, rows = [], []
        for i, p in enumerate(polys):
            lo = breaks[i - 1] if i else None
            hi = breaks[i] if i < len(breaks) else None
            pieces.append((lo, hi, p))
            cond = ("x < %s" % frac_tex(hi)) if lo is None else ("%s \\le x" % frac_tex(lo)) if hi is None else \
                   ("%s \\le x < %s" % (frac_tex(lo), frac_tex(hi)))
            rows.append("%s & %s" % (poly_tex(p, "x") if any(p) else "0", cond))
        body = "\\begin{cases} %s \\end{cases}" % " \\\\ ".join(rows)
        if kind == "cases":
            return {"kind": "cases_request", "pieces": pieces, "text": "\\int %s \\, dx" % body, "family": "cases"}
        a, b = sorted(rnd.sample([Fr(-3), Fr(-2), Fr(-1), Fr(-1, 2), Fr(0), Fr(1, 2), Fr(1), Fr(3, 2), Fr(5, 2)], 2))
        value = piece_integral(pieces, a, b)
        bounds = "\\int_{%s}^{%s}" % (frac_tex(a), frac_tex(b))
        choice = rnd.random()
        if choice < 0.4:
            return {"kind": "value_request", "value": float(value), "text": "%s %s \\, dx" % (bounds, body), "family": "cases"}
        wrong = choice < 0.7
        claim = value + (Fr(1, 3) if wrong else 0)
        return {"kind": "value_claim", "truth": "false" if wrong else "true", "text": "%s %s \\, dx = %s" % (bounds, body, frac_tex(claim)), "family": "cases"}
    if kind == "floor_def":
        alpha, beta = rnd.choice([Fr(1), Fr(2), Fr(1, 2)]), rnd.choice([Fr(0), Fr(1), Fr(1, 2)])
        c, q = Fr(rnd.randint(1, 3)), Fr(rnd.randint(-1, 1))
        a = Fr(rnd.randint(-4, 2), 2)
        b = a + Fr(rnd.randint(1, 6), 2)
        # I pezzi: dove alpha x + beta passa per un intero.
        cuts = sorted(set([a, b] + [(k - beta) / alpha for k in range(-20, 21) if a < (k - beta) / alpha < b]))
        value = Fr(0)
        for left, right in zip(cuts, cuts[1:]):
            k = math.floor((alpha * (left + right) / 2 + beta))
            value += c * k * (right - left) + q * (right * right - left * left) / 2
        u = add(mul(N(alpha), X), N(beta)) if alpha != 1 else add(X, N(beta))
        body = "%s%s %s" % (frac_tex(c) if c != 1 else "", floor_tex(u), ("+ %s x" % frac_tex(q)) if q > 0 else ("- %s x" % frac_tex(-q)) if q < 0 else "")
        bounds = "\\int_{%s}^{%s}" % (frac_tex(a), frac_tex(b))
        if rnd.random() < 0.5:
            return {"kind": "value_request", "value": float(value), "text": "%s %s \\, dx" % (bounds, body), "family": "floor"}
        wrong = rnd.random() < 0.5
        claim = value + (Fr(1, 2) if wrong else 0)
        return {"kind": "value_claim", "truth": "false" if wrong else "true", "text": "%s %s \\, dx = %s" % (bounds, body, frac_tex(claim)), "family": "floor"}
    if kind == "floor":
        alpha, beta = rnd.choice([Fr(1), Fr(2), Fr(1, 2), Fr(3)]), rnd.choice([Fr(0), Fr(1), Fr(1, 2)])
        u = add(mul(N(alpha), X), N(beta)) if alpha != 1 else add(X, N(beta))
        fl = ("floor", u)
        f = rnd.choice([fl, mul(N(rnd.randint(2, 3)), fl), add(fl, X), mul(X, fl), power(fl, 2), add(mul(N(2), fl), N(1))])
        text = tex(f).replace("\\left(\\lfloor", "\\left(\\lfloor") if False else None
        return {"kind": "floor_request", "f": f, "u": (alpha, beta), "text": "\\int %s \\, dx" % floor_text(f), "family": "floor"}
    if kind == "frullani":
        z = rnd.sample([Fr(-1), Fr(-2), Fr(-3), Fr(-1, 2), Fr(-5)], rnd.randint(2, 3))
        c = [Fr(rnd.randint(1, 3)) for _ in z[:-1]]
        c.append(-sum(c))
        g = None
        for ci, zi in zip(c, z):
            term = mul(N(ci), ("exp", mul(N(zi), X)))
            g = term if g is None else add(g, term)
        f = div(g, X)
        return {"kind": "known", "f": f, "a": 0, "b": None, "text": "\\int_{0}^{+\\infty} %s \\, dx" % tex(f), "family": "frullani"}
    if kind == "dirichlet":
        w, lam = rnd.choice([1, 2, 3, -1]), rnd.choice([0, 0, 1, 2])
        wave = ("sin", mul(N(w), X)) if w != 1 else ("sin", X)
        top = wave if lam == 0 else mul(("exp", mul(N(-lam), X)), wave)
        f = div(top, X)
        return {"kind": "known", "f": f, "a": 0, "b": None, "dirichlet": (w, lam), "text": "\\int_{0}^{+\\infty} %s \\, dx" % tex(f),
                "family": "dirichlet"}
    if kind == "gauss":
        alpha, rho, w = rnd.choice([1, 2, Fr(1, 2)]), rnd.choice([0, 0, 1, -1]), rnd.choice([0, 1, 2, 3])
        P = poly_tree([Fr(rnd.randint(-1, 2)) for _ in range(rnd.randint(1, 3))] or [Fr(1)], X)
        if is_num(P, 0):
            P = N(1)
        expo = ("exp", add(mul(N(-alpha), power(X, 2)), mul(N(rho), X)) if rho else mul(N(-alpha), power(X, 2)))
        f = mul(mul(P, expo), ("cos", mul(N(w), X))) if w else mul(P, expo)
        return {"kind": "known", "f": f, "a": None, "b": None, "text": "\\int_{-\\infty}^{+\\infty} %s \\, dx" % tex(f), "family": "gauss"}
    if kind == "bose":
        m, a, sigma = rnd.choice([1, 3, 5]), rnd.choice([1, 2]), rnd.choice([-1, 1])
        f = div(power(X, m), add(("exp", mul(N(a), X)) if a != 1 else ("exp", X), N(sigma)))
        return {"kind": "known", "f": f, "a": 0, "b": None, "text": "\\int_{0}^{+\\infty} %s \\, dx" % tex(f), "family": "bose"}
    if kind == "pv":
        # P(x)/((x - c_1) ... (x - c_k)), poli semplici razionali dentro
        # (a, b): il valore principale. L'oracolo toglie a f i fratti
        # r_i/(x - c_i), con i residui esatti, integra il resto, continuo, con
        # la quadratura, e aggiunge r_i \ln|(b - c_i)/(a - c_i)|.
        poles = sorted(rnd.sample([Fr(-1), Fr(0), Fr(1, 2), Fr(1), Fr(2)], rnd.randint(1, 2)))
        a, b = poles[0] - Fr(rnd.randint(1, 3), 2), poles[-1] + Fr(rnd.randint(1, 3), 2)
        P = [Fr(rnd.randint(-2, 2)) for _ in range(rnd.randint(1, len(poles)))] or [Fr(1)]
        if not any(P):
            P = [Fr(1)]
        den = [Fr(1)]
        for c in poles:
            den = poly_mul(den, [-c, Fr(1)])
        residue = []
        for c in poles:
            rest = Fr(1)
            for e in poles:
                if e != c:
                    rest *= c - e
            residue.append(poly_value_exact(P, c) / rest)
        f = div(poly_tree(P, X), poly_tree(den, X))

        def regular(x):
            return finite_value(f, x) - sum(float(r) / (x - float(c)) for r, c in zip(residue, poles))
        part = integral(("oracle", regular), a, b)
        if part is None:
            raise Undefined()
        value = part + sum(float(r) * math.log(abs(float(b - c) / float(a - c))) for r, c in zip(residue, poles))
        return {"kind": "known", "f": f, "a": a, "b": b, "pv": value,
                "text": "\\operatorname{PV}\\int_{%s}^{%s} \\frac{%s}{%s} \\, dx" % (frac_tex(a), frac_tex(b), poly_tex(P, "x"), poly_tex(den, "x")),
                "family": "pv"}
    if kind == "mellin":
        # c x^a/(b + d x^q), con 0 < (a + 1)/q < 1.
        q = rnd.randint(2, 7)
        a = rnd.randint(0, q - 2)
        b, lead = Fr(rnd.choice([1, 1, 2, 3])), Fr(rnd.choice([1, 1, 2]))
        f = div(mul(N(rnd.randint(1, 3)), power(X, a)) if a else N(rnd.randint(1, 3)), add(N(b), mul(N(lead), power(X, q))))
        return {"kind": "known", "f": f, "a": 0, "b": None, "text": "\\int_{0}^{+\\infty} %s \\, dx" % tex(f), "family": "mellin"}
    if kind == "logsine":
        # p_0 + p_1 L + p_2 L^2, L = \ln(\sin x), su [0, \pi] o [0, \pi/2].
        L = ("ln", ("sin", X))
        f = add(add(N(rnd.randint(-2, 2)), mul(N(rnd.randint(-2, 2)), L)), mul(N(rnd.randint(-1, 1)), power(L, 2)))
        if not tree_has(f, "ln"):
            f = L
        half = rnd.random() < 0.4
        return {"kind": "known", "f": f, "a": 0, "b": math.pi / 2 if half else math.pi,
                "text": "\\int_{0}^{%s} %s \\, dx" % ("\\frac{\\pi}{2}" if half else "\\pi", tex(f)), "family": "logsine"}
    # logs: x^m \ln^j x \ln(1 \pm x) su [0, 1].
    m, j, s = rnd.choice([-1, 0, 1, 2]), rnd.choice([0, 1]), rnd.choice([-1, 1])
    if m == -1:
        j = 0
    f = mul(power(X, m) if m else N(1), ("ln", add(N(1), X) if s > 0 else sub(N(1), X)))
    if j:
        f = mul(("ln", X), f)
    return {"kind": "known", "f": f, "a": 0, "b": 1, "text": "\\int_{0}^{1} %s \\, dx" % tex(f), "family": "logs"}


def floor_text(t):
    """tex() con la parte intera."""
    if t[0] == "floor":
        return floor_tex(t[1])
    if t[0] == "pow" and t[1][0] == "floor":
        return "%s^{%s}" % (floor_tex(t[1][1]), frac_tex(t[2]))
    if t[0] in ("add", "sub", "mul"):
        sign = {"add": " + ", "sub": " - ", "mul": " "}[t[0]]
        return "%s%s%s" % (floor_text(t[1]), sign, floor_text(t[2]))
    return tex(t)


def known_value(case):
    """Il valore dell'integrale di 191 per l'oracolo, o None."""
    f = case["f"]
    if "pv" in case:
        return case["pv"]
    if case.get("dirichlet") and case["dirichlet"][1] == 0:
        w = case["dirichlet"][0]
        R = 200.0 / abs(w)
        head = de_quadrature(lambda x: finite_value(f, x), 0.0, R, 1 / 32)
        if head is None:
            return None
        return head + math.copysign(1, w) * sine_tail(abs(w), R)
    # Con uno smorzamento e^{-l x} o una gaussiana la coda oltre R è sotto
    # 10^{-15}: la quadratura su [0, R] o [-R, R], che non soffre le
    # oscillazioni come quella sulla semiretta.
    if case.get("dirichlet") or case["family"] == "gauss":
        R = 40.0 / case["dirichlet"][1] if case.get("dirichlet") else 14.0
        out = [de_quadrature(lambda x: finite_value(f, x), -R if case["a"] is None else 0.0, R, h) for h in (1 / 64, 1 / 128)]
        return out[1] if None not in out and close(out[0], out[1], 1e-9) else None
    # Vicino a 0 una funzione come x/(e^{x} - 1) non si calcola in virgola
    # mobile, ma il suo peso nella quadratura è trascurabile.
    def g(x):
        try:
            return finite_value(f, x)
        except Undefined:
            # E lontano, dove e^{x} esce dai numeri della macchina, il suo
            # peso è e^{-x} per un polinomio: anche lì trascurabile.
            if (case["a"] == 0 and 0 < x < 1e-12) or (case["b"] is None and x > 100):
                return 0.0
            raise
    return numeric_improper(("oracle", g), case["a"], case["b"])


def audit2_classify(case, line):
    text = line.split(". ", 1)[1]
    family, kind = case["family"], case["kind"]
    refused = "no elementary antiderivative" in text
    if kind in ("primitive", "value_claim"):
        if text.startswith("PROVED") and case["truth"] == "false":
            return "BUG: proved, but it is false"
        if text.startswith("FALSE") and case["truth"] == "true":
            return "BUG: refuted, but it is true"
        if not text.startswith("PROVED") and case["truth"] == "true":
            return "NOTE: true, not proved"
        if not text.startswith("FALSE") and case["truth"] == "false":
            return "NOTE: false, not refuted"
        return None
    if refused and family != "nonelementary":
        return "BUG: called not elementary, but it has an elementary antiderivative"
    if text.startswith("PROVED") or text.startswith("FALSE"):
        return "BUG: a request answered with %s" % text[:20]
    if not text.startswith("SOLVED"):
        if family == "nonelementary" and not refused:
            return "NOTE: not elementary, refused without the reason"
        return None if family == "nonelementary" else "NOTE: request not answered"
    if family == "nonelementary":
        return "BUG: an answer for a function that has no elementary antiderivative: %s" % text[:300]
    # La risposta viene dopo il motivo tra parentesi, che può avere i due punti.
    answer = text.split("): ", 1)[1] if text.split(":", 1)[0].count("(") > text.split(":", 1)[0].count(")") else text.split(": ", 1)[1]
    answer = answer.split(" + c (")[0] if " + c (" in answer else answer[:-4] if answer.endswith(" + c") else answer
    if kind in ("value_request", "known"):
        try:
            v = finite_value(read_piece(answer), 0.0)
        except (Unsupported, Undefined) as why:
            return "SUSPECT: the oracle cannot read the value (%s): %s" % (why, answer[:200])
        truth = case.get("value")
        if truth is None:
            truth = known_value(case)
        if truth is None:
            return "SUSPECT: the oracle cannot compute the integral: %s" % answer[:200]
        if close(v, truth, 1e-7):
            return None
        if not close(v, truth, 1e-4):
            return "BUG: wrong value %s, the oracle gives %.15g" % (answer[:200], truth)
        return "SUSPECT: the value %s and the oracle %.15g are close but not equal" % (answer[:200], truth)
    if kind == "cases_request":
        try:
            cases = read_cases(answer)
        except (Unsupported, ValueError) as why:
            return "SUSPECT: the oracle cannot read the cases (%s): %s" % (why, answer[:200])
        # F' = f dentro ogni pezzo di f, e F continua nei punti di rottura.
        for lo, hi, p in case["pieces"]:
            left = float(lo) if lo is not None else float(hi) - 3
            right = float(hi) if hi is not None else float(lo) + 3
            for x in (left + (right - left) * t for t in (0.23, 0.5, 0.81)):
                step = 1e-6
                s1 = (cases_value(cases, x + step) - cases_value(cases, x - step)) / (2 * step)
                if not close(s1, float(poly_value_exact(p, Fr(x))), 1e-5):
                    return "BUG: wrong antiderivative by cases at x = %g: %s" % (x, answer[:300])
            if hi is not None:
                gap = cases_value(cases, float(hi) + 1e-9) - cases_value(cases, float(hi) - 1e-9)
                if abs(gap) > 1e-6:
                    return "BUG: the antiderivative by cases jumps at x = %s: %s" % (hi, answer[:300])
        return None
    if kind == "floor_request":
        try:
            G = read_piece(answer)
        except Unsupported as why:
            return "SUSPECT: the oracle cannot read the answer (%s): %s" % (why, answer[:200])
        alpha, beta = case["u"]
        for k in range(-3, 4):
            # dentro il pezzo in cui alpha x + beta sta tra k e k + 1, e il salto in x_k
            x = float((k + Fr(37, 100) - beta) / alpha)
            step = 1e-6
            s1 = (floor_value(G, x + step) - floor_value(G, x - step)) / (2 * step)
            if not close(s1, floor_value(case["f"], x), 1e-5):
                return "BUG: wrong antiderivative with the integer part at x = %g: %s" % (x, answer[:300])
            xk = float((k - beta) / alpha)
            if abs(floor_value(G, xk + 1e-9) - floor_value(G, xk - 1e-9)) > 1e-6:
                return "BUG: the antiderivative jumps at x = %g: %s" % (xk, answer[:300])
        return None
    try:
        G = PieceReader("0")
        G.t = piece_tokens(answer)
        G.i = 0
        G = G.expr()
    except Unsupported as why:
        return "SUSPECT: the oracle cannot read the answer (%s): %s" % (why, answer[:200])
    truth, where = family_check(G, case["f"])
    if truth == "false":
        return "BUG: wrong antiderivative (at x = %s): %s" % (where, answer[:300])
    if truth == "unsure":
        return "SUSPECT: the oracle cannot confirm the antiderivative: %s" % answer[:300]
    return None


def audit2(exe, seed, count, work):
    rnd = random.Random(seed)
    cases = []
    while len(cases) < count:
        try:
            case = audit2_case(rnd)
        except (Undefined, Unsupported, ZeroDivisionError, OverflowError):
            case = None
        if case and len(case["text"]) < 3000:
            cases.append(case)
    os.makedirs(work, exist_ok=True)
    path = os.path.join(work, "fuzz_integral_audit2_%d.tex" % seed)
    with open(path, "w", encoding="utf-8") as out:
        out.write("\\begin{enumerate}\n")
        for case in cases:
            out.write("\\item $\\displaystyle %s$\n" % case["text"])
        out.write("\\end{enumerate}\n")
    run, lines, warning = run_engine(exe, path)
    if len(lines) != len(cases) or run.returncode not in (0, 1):
        print("BUG: the program answered %d of %d items (exit %d)\n%s" % (len(lines), len(cases), run.returncode, run.stderr[-2000:]))
        return
    for w in warning:
        print("BUG: " + w)
    tally = {}
    for index, (case, line) in enumerate(zip(cases, lines), 1):
        problem = audit2_classify(case, line)
        key = (case["family"], case["kind"], line.split(". ", 1)[1].split(" ")[0])
        tally[key] = tally.get(key, 0) + 1
        if problem and (NOTES or not problem.startswith("NOTE")):
            print("%s\n   %d [%s]: %s" % (problem, index, line.split(". ", 1)[1][:160], case["text"][:400]))
    print("seed %d: %s" % (seed, ", ".join("%s/%s/%s=%d" % (k + (v,)) for k, v in sorted(tally.items()))))


def main():
    if len(sys.argv) >= 6 and sys.argv[1] == "fuzz":
        fuzz(sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5])
    elif len(sys.argv) >= 6 and sys.argv[1] == "improper":
        improper(sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5])
    elif len(sys.argv) >= 6 and sys.argv[1] == "parameters":
        parameters(sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5])
    elif len(sys.argv) >= 6 and sys.argv[1] == "families":
        families(sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5])
    elif len(sys.argv) >= 6 and sys.argv[1] == "audit2":
        audit2(sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5])
    else:
        print(__doc__)
        sys.exit(2)


main()
