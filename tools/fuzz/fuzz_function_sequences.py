r"""Fuzzing differenziale delle successioni di funzioni (capitolo 48).

Uso: python3 -I fuzz_function_sequences.py <eseguibile> <seme> <quanti> <cartella di lavoro>

Genera successioni di funzioni f_n(x) di due famiglie, nella notazione della
sezione 5.15 di INSTRUCTION.md, e confronta le risposte del programma con
quelle di un oracolo scritto qui, che non chiede nulla al programma.

LA FAMIGLIA DEL LIMITE PUNTUALE

f_n(x) = F(y), con y = a x + b (a e b razionali, a != 0) e F una forma di cui
si conosce il limite per ogni y, per esempio

  y^n:                 nessun limite per y <= -1, 0 per |y| < 1, 1 per
                       y = 1, +\infty per y > 1;
  y^{2n}/(1 + y^{2n}): 0, 1/2, 1 per |y| < 1, = 1, > 1;
  n y^n:               nessun limite per y <= -1 (n (-1)^n oscilla senza
                       limite), 0 per |y| < 1, +\infty per y >= 1;
  \arctan(n y):        -\pi/2, 0, \pi/2 per y < 0, = 0, > 0;

e le altre di FORMS; talvolta la somma di due forme in due y diverse, con
il limite della somma dove le regole lo dicono (add()) e "non si sa"
altrove, dove l'oracolo non giudica. Il limite è costante su ogni pezzo
della retta tra i punti in cui una y vale -2, -1, 0, 1, 2 (i punti in cui
le forme cambiano comportamento): l'oracolo lo calcola in quei punti, in un
punto interno a
ogni intervallo tra due di essi e fuori dagli estremi, con le frazioni
esatte. Un enunciato "per ogni x di C il limite vale v" è vero se lo è in
tutti questi punti che stanno in C, aggiunti gli estremi di C: tra due punti
consecutivi né il limite né C cambiano, quindi il controllo è completo.

Gli enunciati: per ogni pezzo il limite giusto, o "non esiste" (mai FALSI);
il limite per casi su tutto il dominio, se c'è dappertutto; e quelli
sbagliati (il valore più 1, il valore di un pezzo vicino, "non esiste"
detto di un limite che esiste e il contrario, un estremo incluso che
appartiene a un pezzo con un altro valore: mai DIMOSTRATI). La verità di
ognuno la decide l'oracolo nei punti, non il modo in cui è stato costruito.
E la richiesta senza valore: la risposta RISOLTO si legge qui (condizioni
come le scrive la tabella dei segni, anche con estremi r + s \sqrt{c}
confrontati in modo esatto; valori p \pi + q e infiniti) e si confronta
con l'oracolo nei punti in cui cambia l'oracolo, il dominio o la risposta,
e in un razionale tra due consecutivi: tra due di essi niente cambia, e il
controllo è completo dove l'oracolo sa il limite. Con una somma la tabella
dei segni può dividere in punti irrazionali (dove |y_1| = y_2^2, per
esempio), che l'oracolo non vede ma la risposta scrive.

LA FAMIGLIA DELLA CONVERGENZA UNIFORME

Su un intervallo I:

  y^n, con -1 < y <= 1 su I: converge uniformemente al limite puntuale se e
       solo se |y| < 1 sulla chiusura di I (il massimo di |y| lineare sta
       in un estremo); se |y| tocca 1, sup_I |y^n - f| non tende a 0 (vale
       1 se l'estremo è escluso, e f ha un salto se è incluso). Con f = 0
       dove y = 1 sta in I, sup_I |y^n| = 1: non uniforme;
  P(x)/n^k: uniforme verso 0 se e solo se P è limitata su I (sempre su un
       intervallo limitato; \sin x e \cos(n x) anche su uno illimitato; x,
       x^2, x^3 - x, e^x no);
  n y/(1 + n^2 y^2): tende a 0 per ogni y, con sup 1/2 vicino a y = 0 (in
       y = 1/n): uniforme se e solo se y = 0 non sta nella chiusura di y(I).

Gli enunciati sono l'affermazione e la sua negazione.

Righe stampate: BUG quando il programma dimostra un falso, dichiara falso un
vero, o risolve con una risposta che in un punto dà un limite diverso da
quello dell'oracolo; SUSPECT quando la risposta non si legge, o il programma
scarta un passo della sua dimostrazione (WARNING); in fondo il riepilogo dei
verdetti, per verità dell'oracolo ed esito.

I file (gli enunciati, l'uscita del programma) vanno nella cartella di
lavoro, fuori dal repository.
"""
import os
import random
import re
import subprocess
import sys
from fractions import Fraction as Fr

# I valori di un limite: ("fin", q) per il numero q, ("pi", q) per q \pi,
# ("mix", p, q) per p \pi + q con p e q non nulli (finite() sceglie la
# forma), ("+inf",), ("-inf",), ("none",) se non c'è, ("unknown",) dove
# l'oracolo non lo sa (una somma, vedi add()).
NONE, PLUS, MINUS, UNKNOWN = ("none",), ("+inf",), ("-inf",), ("unknown",)


def fin(q):
    return ("fin", Fr(q))


def finite(p, q):
    """Il valore p \\pi + q nella sua forma: un numero, un multiplo di \\pi
    o la somma dei due."""
    p, q = Fr(p), Fr(q)
    return fin(q) if p == 0 else ("pi", p) if q == 0 else ("mix", p, q)


def coefficients(v):
    """I due numeri (p, q) di un valore finito p \\pi + q."""
    return (Fr(0), v[1]) if v[0] == "fin" else (v[1], Fr(0)) if v[0] == "pi" else (v[1], v[2])


def sign(y):
    return (y > 0) - (y < 0)


# Le forme del limite puntuale: il testo con Y al posto di y, e il limite in
# funzione di y (un Fraction).
FORMS = [
    ("Y^{n}", lambda y: NONE if y <= -1 else fin(0) if abs(y) < 1 else fin(1) if y == 1 else PLUS),
    ("\\frac{Y^{2 n}}{1 + Y^{2 n}}", lambda y: fin(0) if abs(y) < 1 else fin(Fr(1, 2)) if abs(y) == 1 else fin(1)),
    ("\\frac{1}{1 + Y^{2 n}}", lambda y: fin(1) if abs(y) < 1 else fin(Fr(1, 2)) if abs(y) == 1 else fin(0)),
    ("\\frac{Y^{n}}{n}", lambda y: fin(0) if abs(y) <= 1 else PLUS if y > 1 else NONE),
    ("n Y^{n}", lambda y: NONE if y <= -1 else fin(0) if abs(y) < 1 else PLUS),
    ("2 Y^{2 n}", lambda y: fin(0) if abs(y) < 1 else fin(2) if abs(y) == 1 else PLUS),
    ("\\left(-3 Y^{2 n}\\right)", lambda y: fin(0) if abs(y) < 1 else fin(-3) if abs(y) == 1 else MINUS),
    ("\\arctan\\left(n Y\\right)", lambda y: ("pi", Fr(sign(y), 2))),
    ("n Y e^{-n Y^{2}}", lambda y: fin(0)),
    ("\\frac{2 Y^{2 n} + 1}{Y^{2 n} + 3}", lambda y: fin(Fr(1, 3)) if abs(y) < 1 else fin(Fr(3, 4)) if abs(y) == 1 else fin(2)),
    ("\\frac{Y^{n}}{2^{n}}", lambda y: NONE if y <= -2 else fin(0) if abs(y) < 2 else fin(1) if y == 2 else PLUS),
]
BREAKS = [Fr(-2), Fr(-1), Fr(0), Fr(1), Fr(2)]


def number(q):
    """Il numero razionale q scritto in LaTeX."""
    q = Fr(q)
    if q.denominator == 1:
        return str(q.numerator)
    return "%s\\frac{%d}{%d}" % ("-" if q < 0 else "", abs(q.numerator), q.denominator)


def linear(a, b):
    """Il testo di y = a x + b, tra parentesi se non è x."""
    if a == 1 and b == 0:
        return "x"
    head = "x" if a == 1 else "-x" if a == -1 else "%s x" % number(a)
    tail = "" if b == 0 else " %s %s" % ("+" if b > 0 else "-", number(abs(b)))
    return "\\left(%s%s\\right)" % (head, tail)


def pi_text(p):
    """Il multiplo p \\pi, p non nullo, scritto in LaTeX."""
    if abs(p.numerator) == 1:
        return "%s\\frac{\\pi}{%d}" % ("-" if p < 0 else "", p.denominator) if p.denominator > 1 else "-\\pi" if p < 0 else "\\pi"
    return number(p) + " \\pi"


def value_text(v):
    if v == PLUS:
        return "+\\infty"
    if v == MINUS:
        return "-\\infty"
    p, q = coefficients(finite(*coefficients(v)))
    if p == 0:
        return number(q)
    if q == 0:
        return pi_text(p)
    return "%s %s %s" % (number(q), "-" if p < 0 else "+", pi_text(abs(p)))


def same(u, v):
    """Due valori uguali: lo 0 di un multiplo di \\pi è lo 0 dei numeri."""
    def norm(w):
        return finite(*coefficients(w)) if w[0] in ("fin", "pi", "mix") else w
    return norm(u) == norm(v)


# Le condizioni su x: una lista di confronti (relazione, numero) uniti da
# \land, con la relazione tra x e il numero: "<", "le", ">", "ge", "=".
def holds(condition, x):
    for relation, c in condition:
        if not {"<": x < c, "le": x <= c, ">": x > c, "ge": x >= c, "=": x == c}[relation]:
            return False
    return True


def condition_text(condition):
    """Il testo di una condizione: a < x < b come catena, se si può."""
    lows = [(r, c) for r, c in condition if r in (">", "ge")]
    highs = [(r, c) for r, c in condition if r in ("<", "le")]
    equal = [(r, c) for r, c in condition if r == "="]
    if equal:
        return "x = %s" % number(equal[0][1])
    parts = []
    if lows and highs:
        (r1, c1), (r2, c2) = lows[0], highs[0]
        return "%s %s x %s %s" % (number(c1), "<" if r1 == ">" else "\\le", "<" if r2 == "<" else "\\le", number(c2))
    for r, c in lows + highs:
        parts.append("x %s %s" % ({"<": "<", "le": "\\le", ">": ">", "ge": "\\ge"}[r], number(c)))
    return " \\land ".join(parts)


def pieces(breaks):
    """Gli intervalli elementari della retta tra i punti breaks (ordinati):
    ognuno è una condizione e un punto interno."""
    out = [([("<", breaks[0])], breaks[0] - 1)]
    for i, p in enumerate(breaks):
        out.append(([("=", p)], p))
        if i + 1 < len(breaks):
            q = breaks[i + 1]
            out.append(([(">", p), ("<", q)], (p + q) / 2))
    out.append(([(">", breaks[-1])], breaks[-1] + 1))
    return out


def test_points(breaks):
    pts = set(breaks)
    for _, inner in pieces(sorted(set(breaks))):
        pts.add(inner)
    return sorted(pts)


def merge(regions):
    """Unisce gli intervalli elementari consecutivi con lo stesso valore: ne
    escono intervalli, scritti come condizioni."""
    merged = []  # [valore, condizioni degli intervalli elementari]
    for cond, inner, value in regions:
        if merged and same(merged[-1][0], value):
            merged[-1][1].append(cond)
        else:
            merged.append([value, [cond]])
    out = []
    for value, conds in merged:
        first, last = conds[0], conds[-1]
        low = [c for c in first if c[0] in (">", "=")]
        high = [c for c in last if c[0] in ("<", "=")]
        condition = []
        if low:
            condition.append((">" if low[0][0] == ">" else "ge", low[0][1]))
        if high:
            condition.append(("<" if high[-1][0] == "<" else "le", high[-1][1]))
        if len(conds) == 1 and first[0][0] == "=":
            condition = list(first)
        out.append((condition, value))
    return out


def domain_choice(rnd, xs):
    """Un dominio: nessuno, o un intervallo con estremi tra i punti xs."""
    if rnd.random() < 0.35:
        return []
    p, q = sorted(rnd.sample(xs, 2)) if len(xs) >= 2 else (xs[0] - 1, xs[0] + 1)
    kind = rnd.choice(["ge-le", "gt-le", "ge-lt", "ge", "gt"])
    if kind == "ge":
        return [("ge", p)]
    if kind == "gt":
        return [(">", p)]
    lo, hi = kind.split("-")
    return [("ge" if lo == "ge" else ">", p), ("le" if hi == "le" else "<", q)]


def add(u, v):
    r"""Il limite di una somma dai limiti degli addendi, o UNKNOWN dove le
    regole non lo dicono: +\infty - \infty, una successione senza limite
    più una che diverge o un'altra senza limite (possono compensarsi)."""
    if UNKNOWN in (u, v):
        return UNKNOWN
    if NONE in (u, v):
        other = v if u == NONE else u
        return NONE if other[0] in ("fin", "pi", "mix") else UNKNOWN
    if u in (PLUS, MINUS) or v in (PLUS, MINUS):
        if u in (PLUS, MINUS) and v in (PLUS, MINUS):
            return u if u == v else UNKNOWN
        return u if u in (PLUS, MINUS) else v
    (p, q), (r, s) = coefficients(u), coefficients(v)
    return finite(p + r, q + s)


def pointwise_cases(rnd):
    """Una successione della prima famiglia e i suoi enunciati: (testo,
    verità o None per una richiesta, dati per controllare la risposta).
    Talvolta f_n è la somma di due forme in due y diverse: i punti in cui
    il limite cambia sono allora quelli delle due."""
    terms = []
    for _ in range(2 if rnd.random() < 0.3 else 1):
        a = rnd.choice([Fr(1), Fr(-1), Fr(2), Fr(1, 2), Fr(-2), Fr(3, 2)])
        b = rnd.choice([Fr(0), Fr(1, 2), Fr(-1), Fr(1), Fr(-1, 2)])
        form, limit = rnd.choice(FORMS)
        terms.append((a, b, form.replace("Y", linear(a, b)), limit))
    F = terms[0][2] if len(terms) == 1 else "\\left(%s + %s\\right)" % (terms[0][2], terms[1][2])

    def oracle(x):
        value = fin(0)
        for a, b, _, limit in terms:
            value = add(value, limit(a * x + b))
        return value
    xs = sorted(set((yb - b) / a for a, b, _, _ in terms for yb in BREAKS))
    domain = domain_choice(rnd, xs + [xs[0] - Fr(1, 3), xs[-1] + Fr(1, 4)])
    breaks = sorted(set(xs + [c for _, c in domain]))
    everywhere = [x for x in test_points(breaks) if holds(domain, x)]

    def truth(condition, value):
        inside = [x for x in test_points(breaks + [c for _, c in condition]) if holds(domain, x) and holds(condition, x)]
        if not inside or any(oracle(x) == UNKNOWN for x in inside):
            return None
        return all(same(oracle(x), value) for x in inside)

    def statement(condition, value):
        both = domain + condition
        body = ("\\nexists \\lim_{n \\to +\\infty} %s" % F) if value == NONE else \
               ("\\lim_{n \\to +\\infty} %s = %s" % (F, value if isinstance(value, str) else value_text(value)))
        if not both:
            return "\\forall x \\in \\mathbb{R}\\ %s" % body
        text = " \\land ".join(t for t in (condition_text(domain), condition_text(condition)) if t)
        return "\\forall x \\in \\mathbb{R}\\ \\left(%s \\implies %s\\right)" % (text, body)

    regions = [(cond, inner, oracle(inner)) for cond, inner in pieces(xs)]
    regions = [r for r in regions if any(holds(r[0], x) for x in everywhere)]
    cases = []
    merged = merge(regions)
    for condition, value in merged:
        t = truth(condition, value)
        if t is None or value == UNKNOWN:
            continue
        cases.append((statement(condition, value), t, None))
        wrong = [NONE] if value != NONE else [fin(0)]
        if value[0] in ("fin", "pi", "mix"):
            p, q = coefficients(value)
            wrong.append(finite(p, q + 1))
        others = [v for _, v in merged if not same(v, value) and v != UNKNOWN]
        if others:
            wrong.append(rnd.choice(others))
        for w in wrong:
            tw = truth(condition, w)
            if tw is not None:
                cases.append((statement(condition, w), tw, None))
        # Un estremo incluso che sta in un pezzo con un altro valore.
        for i, (r, c) in enumerate(condition):
            if r in ("<", ">") and not same(oracle(c), value):
                moved = list(condition)
                moved[i] = ("le" if r == "<" else "ge", c)
                tm = truth(moved, value)
                if tm is not None:
                    cases.append((statement(moved, value), tm, None))
                break

    # Il limite per casi su tutto il dominio, se c'è dappertutto.
    if merged and all(v not in (NONE, UNKNOWN) for _, v in merged):
        rows = " \\\\ ".join("%s & %s" % (value_text(v), condition_text(c) or "x = x") for c, v in merged)
        if all(condition_text(c) for c, _ in merged):
            text = statement([], "\\begin{cases} %s \\end{cases}" % rows if len(merged) > 1 else value_text(merged[0][1]))
            cases.append((text, True, None))

    # La richiesta.
    request = "\\forall x \\in \\mathbb{R}\\ \\lim_{n \\to +\\infty} %s" % F if not domain else \
              "\\forall x \\in \\mathbb{R}\\ \\left(%s \\implies \\lim_{n \\to +\\infty} %s\\right)" % (condition_text(domain), F)
    cases.append((request, None, (oracle, domain, breaks)))
    return cases


# La lettura di una risposta.
class Surd:
    r"""Il numero r + s \sqrt{c}, con r e s razionali, s non nullo e c intero
    che non è un quadrato: un estremo che la tabella dei segni scrive con una
    radice. I confronti sono esatti: con un razionale sempre, con un'altra
    radice solo se la radice è la stessa (altrimenti ValueError, e la riga
    diventa SUSPECT)."""

    def __init__(self, r, s, c):
        self.r, self.s, self.c = Fr(r), Fr(s), c

    def __repr__(self):
        return "%s + %s sqrt(%d)" % (self.r, self.s, self.c)

    def __float__(self):
        return float(self.r) + float(self.s) * self.c ** 0.5

    def __hash__(self):
        return hash((self.r, self.s, self.c))

    def sign(self):
        # r + s \sqrt{c} con s != 0 e \sqrt{c} irrazionale non è mai 0: se r
        # e s hanno lo stesso segno è il loro, altrimenti è quello del
        # termine con il quadrato più grande (r^2 contro s^2 c).
        if self.r == 0 or sign(self.r) == sign(self.s):
            return sign(self.s)
        return sign(self.r) if self.r * self.r > self.s * self.s * self.c else sign(self.s)

    def __add__(self, other):
        if isinstance(other, Surd):
            if other.c != self.c:
                raise ValueError("two different square roots")
            return real(self.r + other.r, self.s + other.s, self.c)
        return Surd(self.r + other, self.s, self.c)

    __radd__ = __add__

    def __neg__(self):
        return Surd(-self.r, -self.s, self.c)

    def __sub__(self, other):
        return self + (-other)

    def __rsub__(self, other):
        return (-self) + other

    def __mul__(self, k):
        if isinstance(k, Surd):
            raise ValueError("a product of two roots")
        return real(self.r * k, self.s * k, self.c)

    __rmul__ = __mul__

    def __abs__(self):
        return self if self.sign() > 0 else -self

    def _cmp(self, other):
        d = self - other
        return d.sign() if isinstance(d, Surd) else sign(d)

    def __eq__(self, other):
        return self._cmp(other) == 0

    def __lt__(self, other):
        return self._cmp(other) < 0

    def __le__(self, other):
        return self._cmp(other) <= 0

    def __gt__(self, other):
        return self._cmp(other) > 0

    def __ge__(self, other):
        return self._cmp(other) >= 0


def real(r, s, c):
    """Il numero r + s \\sqrt{c}: un Fraction se la radice se ne va."""
    root = int(c ** 0.5 + 0.5) if c > 0 else 0
    if root * root == c:
        return Fr(r) + Fr(s) * root
    return Fr(r) if s == 0 else Surd(r, s, c)


def read_real(text):
    r"""Un numero come lo scrive la tabella dei segni: un intero, \frac{a}{b},
    \sqrt{c}, k \sqrt{c}, le loro somme e differenze, con un segno davanti;
    il denominatore di \frac razionale. Ritorna un Fraction o un Surd."""
    at = [0]

    def eat(s):
        while at[0] < len(text) and text[at[0]] == " ":
            at[0] += 1
        if text.startswith(s, at[0]):
            at[0] += len(s)
            return True
        return False

    def integer():
        m = re.match(r"\s*(\d+)", text[at[0]:])
        if not m:
            raise ValueError("cannot read %r" % text[at[0]:at[0] + 20])
        at[0] += m.end()
        return int(m.group(1))

    def braced():
        if not eat("{"):
            raise ValueError("cannot read %r" % text[at[0]:at[0] + 20])
        v = expression()
        if not eat("}"):
            raise ValueError("cannot read %r" % text[at[0]:at[0] + 20])
        return v

    def term():
        if eat("\\frac"):
            top, bottom = braced(), braced()
            if isinstance(bottom, Surd) or bottom == 0:
                raise ValueError("a root in a denominator")
            return top * (1 / bottom)
        if eat("\\sqrt"):
            if not eat("{"):
                raise ValueError("cannot read %r" % text[at[0]:at[0] + 20])
            c = integer()
            if not eat("}"):
                raise ValueError("cannot read %r" % text[at[0]:at[0] + 20])
            return real(0, 1, c)
        k = Fr(integer())
        if eat("\\sqrt"):
            at[0] -= len("\\sqrt")
            return k * term()
        return k

    def expression():
        v = -term() if eat("-") else term()
        while True:
            if eat("+"):
                v = v + term()
            elif eat("-"):
                v = v - term()
            else:
                return v
    v = expression()
    if text[at[0]:].strip():
        raise ValueError("cannot read %r" % text[at[0]:at[0] + 20])
    return v


RELATION = re.compile(r"\s*(\\le|\\ge|\\ne|<|>|=)\s*")


def read_condition(text, ends):
    """Una condizione come la scrive la tabella dei segni: una funzione di x.
    I numeri che vi compaiono si aggiungono a ends."""
    alternatives = []
    for part in text.split("\\lor"):
        conj = []
        for piece in part.split("\\land"):
            items = RELATION.split(piece.strip())
            for k in range(0, len(items), 2):
                if items[k].strip() != "x":
                    items[k] = read_real(items[k])
                    ends.append(items[k])
            conj.append(items)
        alternatives.append(conj)

    def test(x):
        def val(t):
            return x if isinstance(t, str) else t
        for conj in alternatives:
            good = True
            for items in conj:
                for k in range(1, len(items), 2):
                    l, r, o = val(items[k - 1]), val(items[k + 1]), items[k]
                    if not {"<": l < r, ">": l > r, "=": l == r, "\\le": l <= r, "\\ge": l >= r, "\\ne": l != r}[o]:
                        good = False
            if good:
                return True
        return False
    return test


def read_value(text):
    r"""Un limite: +\infty, -\infty, o p \pi + q scritto come somma di
    termini razionali e di multipli di \pi (\frac{\pi}{2}, \frac{1}{2}\,\pi,
    2 \pi, \pi)."""
    text = text.strip()
    if text == "+\\infty":
        return PLUS
    if text == "-\\infty":
        return MINUS
    terms, depth, start = [], 0, 0
    for i, ch in enumerate(text):
        depth += ch == "{"
        depth -= ch == "}"
        if depth == 0 and ch in "+-" and text[start:i].strip():
            terms.append(text[start:i])
            start = i
    terms.append(text[start:])
    p, q = Fr(0), Fr(0)
    for t in terms:
        t = t.replace("\\,", " ").strip()
        negative = t.startswith("-")
        t = t.lstrip("+-").strip()
        m = re.fullmatch(r"\\frac\{(\d*)\s*\\pi\}\{(\d+)\}", t)
        if m:
            k = Fr(int(m.group(1) or 1), int(m.group(2)))
            p += -k if negative else k
        elif "\\pi" in t:
            coef = t.replace("\\pi", "").strip()
            k = Fr(1) if coef == "" else read_real(coef)
            if isinstance(k, Surd):
                raise ValueError("a root in a limit")
            p += -k if negative else k
        else:
            k = read_real(t)
            if isinstance(k, Surd):
                raise ValueError("a root in a limit")
            q += -k if negative else k
    return finite(p, q)


def read_answer(answer, ends):
    """Le parti della risposta: (condizione o None, valore o casi). Gli
    estremi scritti nelle condizioni si aggiungono a ends."""
    parts = []
    for statement in answer.split("; "):
        body = statement[len("\\forall x \\in \\mathbb{R}\\ "):]
        condition = None
        if body.startswith("\\left(") and " \\implies " in body:
            head, body = body[len("\\left("):].split(" \\implies ", 1)
            condition = read_condition(head, ends)
            if not body.endswith("\\right)"):
                raise ValueError("unclosed")
            body = body[:-len("\\right)")]
        if body.startswith("\\nexists"):
            parts.append((condition, [(None, NONE)]))
            continue
        m = re.search(r" = \\begin\{cases\} (.*) \\end\{cases\}$", body)
        if m:
            rows = []
            for row in m.group(1).split(" \\\\ "):
                v, c = row.split(" & ")
                rows.append((read_condition(c, ends), read_value(v)))
            parts.append((condition, rows))
        else:
            parts.append((condition, [(None, read_value(body.rsplit(" = ", 1)[1]))]))
    return parts


def rational_between(low, high):
    """Un razionale strettamente tra low e high (low < high, None per
    l'infinito), trovato bisecando con confronti esatti."""
    if low is None:
        return Fr(int(float(high)) - 2)
    if high is None:
        return Fr(int(float(low)) + 2)
    if not isinstance(low, Surd) and not isinstance(high, Surd):
        return (low + high) / 2
    a, b = Fr(int(float(low)) - 2), Fr(int(float(high)) + 2)
    while True:
        m = (a + b) / 2
        if m <= low:
            a = m
        elif m >= high:
            b = m
        else:
            return m


def request_points(domain, breaks, ends):
    """I punti in cui confrontare la risposta con l'oracolo: i punti in cui
    il limite dell'oracolo o il dominio cambiano, gli estremi scritti nella
    risposta (anche con una radice), un razionale tra ognuno e il successivo
    e uno fuori da ciascun estremo; quelli del dominio. Tra due punti
    consecutivi né l'oracolo né la risposta cambiano: il controllo è
    completo."""
    marks = sorted(set(breaks) | set(ends))
    out = marks + [rational_between(None, marks[0]), rational_between(marks[-1], None)]
    out += [rational_between(a, b) for a, b in zip(marks, marks[1:])]
    return [x for x in out if holds(domain, x)]


def answer_at(parts, x):
    found = []
    for condition, rows in parts:
        if condition is None or condition(x):
            for c, v in rows:
                if c is None or c(x):
                    found.append(v)
    return found


# La seconda famiglia.
def interval_text(lo, lo_closed, hi, hi_closed):
    if lo is None and hi is None:
        return "\\mathbb{R}"
    if hi is None:
        return "%s%s, +\\infty)" % ("[" if lo_closed else "(", number(lo))
    return "%s%s, %s%s" % ("[" if lo_closed else "(", number(lo), number(hi), "]" if hi_closed else ")")


def uniform_cases(rnd):
    kind = rnd.choice(["power", "power", "bounded", "bump"])
    a = rnd.choice([Fr(1), Fr(-1), Fr(2), Fr(1, 2), Fr(-2)])
    b = rnd.choice([Fr(0), Fr(1, 2), Fr(-1), Fr(1)])
    y = lambda x: a * x + b
    cases = []
    if kind == "power":
        # -1 < y <= 1 sulla chiusura, salvo un estremo escluso dove y = -1.
        ends = sorted([(yb - b) / a for yb in (Fr(-1), Fr(1))])
        lo = rnd.choice([ends[0], (3 * ends[0] + ends[1]) / 4, (ends[0] + ends[1]) / 2])
        hi = rnd.choice([ends[1], (ends[0] + 3 * ends[1]) / 4])
        if lo >= hi:
            return []
        lo_closed = rnd.random() < 0.5 and y(lo) != -1
        hi_closed = rnd.random() < 0.5 and y(hi) != -1
        top = max(abs(y(lo)), abs(y(hi)))
        I = interval_text(lo, lo_closed, hi, hi_closed)
        Y = linear(a, b)
        one = [x for x, c in ((lo, lo_closed), (hi, hi_closed)) if c and y(x) == 1]
        if not one:
            claim = "\\lim_{n \\to +\\infty} \\sup_{x \\in %s} \\left|%s^{n}\\right| = 0" % (I, Y)
            cases += [(claim, top < 1, None), ("\\lnot \\left(%s\\right)" % claim, top >= 1, None)]
        else:
            x1 = number(one[0])
            claim = ("f_{n}(x) = %s^{n} \\land f(x) = \\begin{cases} 0 & x \\ne %s \\\\ 1 & x = %s \\end{cases} \\implies "
                     "\\lim_{n \\to +\\infty} \\sup_{x \\in %s} \\left|f_{n}(x) - f(x)\\right| = 0") % (Y, x1, x1, I)
            wrong = "\\lim_{n \\to +\\infty} \\sup_{x \\in %s} \\left|%s^{n}\\right| = 0" % (I, Y)
            cases += [(claim, False, None), (wrong, False, None), ("\\lnot \\left(%s\\right)" % wrong, True, None)]
    elif kind == "bounded":
        P, bounded = rnd.choice([("x", False), ("x^{2}", False), ("\\left(x^{3} - x\\right)", False), ("e^{x}", False),
                                 ("\\sin\\left(x\\right)", True), ("\\cos\\left(n x\\right)", True)])
        k = rnd.choice(["n", "n^{2}", "\\sqrt{n}"])
        if rnd.random() < 0.5:
            lo, hi = sorted(rnd.sample([Fr(-2), Fr(-1), Fr(0), Fr(1, 2), Fr(1), Fr(3)], 2))
            I, bounded = interval_text(lo, True, hi, rnd.random() < 0.5), True
        else:
            I = rnd.choice(["\\mathbb{R}", "[0, +\\infty)", "(1, +\\infty)"])
        claim = "\\lim_{n \\to +\\infty} \\sup_{x \\in %s} \\left|\\frac{%s}{%s}\\right| = 0" % (I, P, k)
        cases += [(claim, bounded, None), ("\\lnot \\left(%s\\right)" % claim, not bounded, None)]
    else:
        lo, hi = sorted(rnd.sample([Fr(-2), Fr(-1), Fr(-1, 2), Fr(0), Fr(1, 2), Fr(1), Fr(2)], 2))
        lo_closed, hi_closed = rnd.random() < 0.5, rnd.random() < 0.5
        zero = (0 - b) / a
        touches = lo <= zero <= hi
        Y = linear(a, b)
        claim = "\\lim_{n \\to +\\infty} \\sup_{x \\in %s} \\left|\\frac{n %s}{1 + n^{2} %s^{2}}\\right| = 0" % (
            interval_text(lo, lo_closed, hi, hi_closed), Y, Y)
        cases += [(claim, not touches, None), ("\\lnot \\left(%s\\right)" % claim, touches, None)]
    return cases


def main():
    if len(sys.argv) != 5:
        print(__doc__)
        sys.exit(2)
    binary, seed, count, work = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
    os.makedirs(work, exist_ok=True)
    rnd = random.Random(seed)
    cases = []
    for _ in range(count):
        cases += pointwise_cases(rnd) if rnd.random() < 0.6 else uniform_cases(rnd)

    path = os.path.join(work, "function_sequences_%d.tex" % seed)
    with open(path, "w") as f:
        f.write("\\begin{enumerate}\n")
        for text, _, _ in cases:
            f.write("\\item $\\displaystyle %s$\n" % text)
        f.write("\\end{enumerate}\n")
    run = subprocess.run([binary, path], capture_output=True, text=True)
    lines = [l for l in run.stdout.splitlines() if re.match(r"\s*\d+\. ", l)]
    if len(lines) != len(cases):
        print("BUG: the program answered %d of %d statements (exit %d)\n%s" % (len(lines), len(cases), run.returncode, run.stderr[-2000:]))
        return
    tally = {}
    for number_, ((text, truth, data), line) in enumerate(zip(cases, lines), 1):
        answer = line.split(". ", 1)[1]
        outcome = "NOT PROVED" if answer.startswith("NOT PROVED") else answer.split(" ")[0].rstrip(":")
        key = "request" if truth is None else "true" if truth else "false"
        if truth is True and outcome == "FALSE":
            print("BUG: statement %d is true but the program says %s\n   %s" % (number_, answer[:200], text))
        if truth is False and outcome == "PROVED":
            print("BUG: statement %d is false but the program says %s\n   %s" % (number_, answer[:200], text))
        if truth is None and outcome == "SOLVED":
            oracle, domain, breaks = data
            try:
                ends = []
                parts = read_answer(answer[answer.index("\\forall"):], ends)
                for x in request_points(domain, breaks, ends):
                    if oracle(x) == UNKNOWN:
                        continue
                    found = answer_at(parts, x)
                    if len(found) != 1 or not same(found[0], oracle(x)):
                        print("BUG: statement %d at x = %s the oracle gives %s, the answer %s\n   %s\n   %s" %
                              (number_, x, oracle(x), found, text, answer[:300]))
                        break
            except (ValueError, IndexError, KeyError) as e:
                print("SUSPECT: statement %d, the answer cannot be read (%s)\n   %s" % (number_, e, answer[:300]))
        tally[(key, outcome)] = tally.get((key, outcome), 0) + 1
    if "WARNING" in run.stdout:
        print("SUSPECT: the program discarded a step of its own proof: %s" % [l for l in run.stdout.splitlines() if "WARNING" in l])
    print("seed %d:" % seed, ", ".join("%s/%s=%d" % (k[0], k[1], v) for k, v in sorted(tally.items())))


if __name__ == "__main__":
    main()
