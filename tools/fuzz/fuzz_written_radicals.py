r"""Fuzzing differenziale delle equivalenze con le soluzioni scritte con i
radicali (18p-2d di main.c; 12g-2, 12g-3 e capitolo 210 di checker.c).

Uso: python3 -I fuzz_written_radicals.py <mathresearcher> <checker> <seme> <quanti> <cartella di lavoro>

Genera enunciati \forall x \in \mathbb{R}\ (P(x) \mathrel{R} 0 \iff W), o in
\mathbb{Q}, con P a coefficienti interi di cinque famiglie le cui radici
reali si scrivono con i radicali, e W le soluzioni scritte da questo script,
non dal programma:

  - binomio: c x^n - d, con n da 2 a 7, estremi \pm\sqrt[n]{\frac{d}{c}};
  - cubica con una sola radice reale, scritta con la formula di Cardano
    dalla cubica ridotta: \sqrt[3]{-\frac{q}{2} + \sqrt{\Delta}} +
    \sqrt[3]{-\frac{q}{2} - \sqrt{\Delta}} - \frac{b}{3a} (lo stile non è
    quello del programma: lo scrive chi enuncia);
  - polinomio di secondo grado in x^k, k = 2 o 3: \sqrt[k]{\frac{B \pm
    \sqrt{D}}{A}};
  - prodotto di un binomio quadratico e di uno cubico: \pm\sqrt{a} e
    \sqrt[3]{b};
  - secondo grado: \frac{B \pm \sqrt{D}}{A}.

W è giusta, oppure sbagliata con una mutazione: un intero di un radicando
spostato di uno, un estremo incluso al posto di escluso o il contrario, un
pezzo tolto. L'oracolo non usa il programma: le radici vere di P con Sturm e
le frazioni, gli estremi scritti con il modulo decimal a 90 cifre, e i due
insiemi confrontati in ogni radice, in ogni estremo e tra due consecutivi
(nei razionali i punti irrazionali non contano).

Poi i certificati: ogni certificato accettato si ridà al verificatore da
solo (deve accettarlo), e alterato: claim solve e claim differs scambiati,
un intero dei radicandi della voce solution spostato di uno, un < scambiato
con <=. L'oracolo legge la voce solution alterata (s-espressioni) e dice se
ciò che il certificato alterato afferma è vero.

BUG: un enunciato falso dimostrato, uno vero dichiarato falso, un
controesempio razionale in cui le due parti hanno la stessa verità, un
certificato del programma respinto dal verificatore da solo, un certificato
alterato accettato quando ciò che afferma è falso. SUSPECT: ciò che l'oracolo
non sa leggere o decidere. Alla fine i conteggi: vere dimostrate con il
certificato, false con il certificato, non decise, alterazioni respinte.
"""
import decimal
import os
import random
import re
import subprocess
import sys
from fractions import Fraction

MR, CK, SEED, COUNT, WORK = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5]
rnd = random.Random(SEED)
decimal.getcontext().prec = 90
D = decimal.Decimal
CLOSE = D(10) ** -40
os.makedirs(WORK, exist_ok=True)


# ---------------------------------------------------------------- polinomi con le frazioni
def trim(p):
    p = list(p)
    while len(p) > 1 and p[-1] == 0:
        p.pop()
    return p


def value(p, x):
    out = Fraction(0)
    for c in reversed(p):
        out = out * x + c
    return out


def derivative(p):
    return trim([i * p[i] for i in range(1, len(p))] or [Fraction(0)])


def remainder(a, b):
    a = [Fraction(c) for c in a]
    while len(a) >= len(b) and any(a):
        factor = a[-1] / b[-1]
        shift = len(a) - len(b)
        for i in range(len(b)):
            a[shift + i] -= factor * b[i]
        a = trim(a[:-1]) if len(a) > 1 else [Fraction(0)]
    return trim(a)


def quotient(a, b):
    a, q = [Fraction(c) for c in a], [Fraction(0)] * max(1, len(a) - len(b) + 1)
    while len(a) >= len(b) and any(a):
        factor = a[-1] / b[-1]
        shift = len(a) - len(b)
        q[shift] = factor
        for i in range(len(b)):
            a[shift + i] -= factor * b[i]
        a = a[:-1]
    return trim(q)


def gcd(a, b):
    while any(b):
        a, b = b, remainder(a, b)
    return [c / a[-1] for c in a]


def squarefree(p):
    g = gcd(p, derivative(p))
    return quotient(p, g) if len(g) > 1 else p


def sturm(p):
    chain = [p, derivative(p)]
    while True:
        r = remainder(chain[-2], chain[-1])
        if not any(r):
            break
        chain.append([-c for c in r])
        if len(r) == 1:
            break
    return chain


def changes(chain, x):
    signs = [s for s in ((value(q, x) > 0) - (value(q, x) < 0) for q in chain) if s]
    return sum(1 for a, b in zip(signs, signs[1:]) if a != b)


def refine(p, low, high):
    if value(p, high) == 0:
        return (high, high)
    side = value(p, high) > 0
    while high - low > Fraction(1, 10 ** 50):
        middle = (low + high) / 2
        v = value(p, middle)
        if v == 0:
            return (middle, middle)
        if (v > 0) == side:
            high = middle
        else:
            low = middle
    return (low, high)


def real_roots(p):
    """Le radici reali distinte di p: intervalli (basso, alto) più stretti di 10^-50, in ordine."""
    p = squarefree(trim([Fraction(c) for c in p]))
    if len(p) == 1:
        return []
    bound = 1 + max(abs(c / p[-1]) for c in p[:-1])
    chain = sturm(p)
    out, todo = [], [(-bound, bound)]
    while todo:
        low, high = todo.pop()
        count = changes(chain, low) - changes(chain, high)
        if count == 0:
            continue
        if count == 1:
            out.append(refine(p, low, high))
            continue
        middle = (low + high) / 2
        if value(p, middle) == 0:
            out.append((middle, middle))
            todo.append((low, middle - Fraction(1, 10 ** 60)))
            todo.append((middle + Fraction(1, 10 ** 60), high))
        else:
            todo.append((low, middle))
            todo.append((middle, high))
    return sorted(out)


def as_decimal(q):
    return D(q.numerator) / D(q.denominator)


def poly_tex(p):
    parts = []
    for k in range(len(p) - 1, -1, -1):
        c = p[k]
        if c == 0:
            continue
        size = abs(c)
        body = ("" if size == 1 and k else str(size)) + ("" if k == 0 else "x" if k == 1 else "x^{%d}" % k)
        parts.append(("-" if c < 0 else "+", body))
    text = ("-" if parts[0][0] == "-" else "") + parts[0][1]
    return text + "".join(" %s %s" % (s, b) for s, b in parts[1:])


def multiply(a, b):
    out = [0] * (len(a) + len(b) - 1)
    for i, x in enumerate(a):
        for j, y in enumerate(b):
            out[i + j] += x * y
    return out


# ---------------------------------------------------------------- i numeri scritti
def frac_tex(q):
    """Il razionale q in LaTeX, con il meno davanti."""
    q = Fraction(q)
    sign = "-" if q < 0 else ""
    q = abs(q)
    return sign + (str(q.numerator) if q.denominator == 1 else "\\frac{%d}{%d}" % (q.numerator, q.denominator))


def nth_root(x, n):
    """La radice n-esima reale di x (decimale); ValueError se non c'è."""
    if x < 0:
        if n % 2 == 0:
            raise ValueError("an even root of a negative number")
        return -nth_root(-x, n)
    if x == 0:
        return D(0)
    y = D(float(x)) ** (D(1) / n) if x < D(10) ** 300 else D(10) ** (x.adjusted() // n)
    for _ in range(500):
        nxt = ((n - 1) * y + x / y ** (n - 1)) / n
        if abs(nxt - y) <= abs(y) * D(10) ** -85:
            return nxt
        y = nxt
    return y


class Unreadable(Exception):
    pass


class Reader:
    """Il LaTeX degli estremi: somme, \\frac, \\sqrt, \\sqrt[n], interi, prodotti accostati."""

    def __init__(self, text):
        self.tokens = re.findall(r"\\frac|\\sqrt|\d+|[-+{}\[\]]", text)
        if "".join(self.tokens) != re.sub(r"\s+", "", text):
            raise Unreadable(text)
        self.at = 0

    def peek(self):
        return self.tokens[self.at] if self.at < len(self.tokens) else None

    def take(self, expected=None):
        token = self.peek()
        if token is None or (expected is not None and token != expected):
            raise Unreadable("expected %s" % expected)
        self.at += 1
        return token

    def sum(self):
        sign = -1 if self.peek() == "-" else 1
        if self.peek() in ("-", "+"):
            self.take()
        out = sign * self.product()
        while self.peek() in ("+", "-"):
            sign = 1 if self.take() == "+" else -1
            out += sign * self.product()
        return out

    def product(self):
        out = self.factor()
        while self.peek() in ("\\frac", "\\sqrt") or (self.peek() or "").isdigit():
            out *= self.factor()
        return out

    def factor(self):
        token = self.take()
        if token.isdigit():
            return D(token)
        if token == "\\frac":
            self.take("{")
            top = self.sum()
            self.take("}")
            self.take("{")
            bottom = self.sum()
            self.take("}")
            return top / bottom
        if token == "\\sqrt":
            n = 2
            if self.peek() == "[":
                self.take()
                n = int(self.take())
                self.take("]")
            self.take("{")
            inside = self.sum()
            self.take("}")
            return nth_root(inside, n)
        raise Unreadable(token)


def latex_value(text):
    r = Reader(text)
    out = r.sum()
    if r.peek() is not None:
        raise Unreadable(text)
    return out


# ---------------------------------------------------------------- le famiglie: P e le scritture delle sue radici
def binomial():
    n = rnd.randint(2, 7)
    c = rnd.randint(1, 60) * rnd.choice([1, -1])
    d = rnd.randint(1, 300) * rnd.choice([1, -1])
    p = [-d] + [0] * (n - 1) + [c]
    w = Fraction(d, c)
    texts = []
    if w > 0:
        texts = ["\\sqrt[%d]{%s}" % (n, frac_tex(w))] if n > 2 else ["\\sqrt{%s}" % frac_tex(w)]
        if n % 2 == 0:
            texts = ["-" + texts[0], texts[0]]
    elif n % 2:
        texts = ["-\\sqrt[%d]{%s}" % (n, frac_tex(-w))]
    return p, texts


def cubic():
    while True:
        a = rnd.randint(1, 6) * rnd.choice([1, -1])
        b, c, d = (rnd.randint(-15, 15) for _ in range(3))
        disc = 18 * a * b * c * d - 4 * b ** 3 * d + b * b * c * c - 4 * a * c ** 3 - 27 * a * a * d * d
        if disc < 0:
            break
    # x = t - b/(3a): t^3 + p t + q, con p = (3ac - b^2)/(3a^2), q = (2b^3 - 9abc + 27a^2 d)/(27a^3).
    pp = Fraction(3 * a * c - b * b, 3 * a * a)
    qq = Fraction(2 * b ** 3 - 9 * a * b * c + 27 * a * a * d, 27 * a ** 3)
    delta = qq * qq / 4 + pp ** 3 / 27
    half = -qq / 2
    inner = "\\sqrt{%s}" % frac_tex(delta)
    head = frac_tex(half) if half else ""
    first = "\\sqrt[3]{%s}" % ((head + " + " if head else "") + inner)
    second = "\\sqrt[3]{%s}" % ((head + " - " if head else "-") + inner)
    shift = Fraction(-b, 3 * a)
    text = first + " + " + second + ((" + " + frac_tex(shift)) if shift > 0 else (" - " + frac_tex(-shift)) if shift < 0 else "")
    return [d, c, b, a], [text]


def quadratic_in_power():
    k = rnd.choice([2, 3])
    while True:
        a = rnd.randint(1, 9) * rnd.choice([1, -1])
        b, c = rnd.randint(-30, 30), rnd.randint(-30, 30)
        disc = b * b - 4 * a * c
        root = int(disc ** 0.5) if disc > 0 else 0
        if disc > 0 and c != 0 and root * root != disc:
            break
    p = [0] * (2 * k + 1)
    p[0], p[k], p[2 * k] = c, b, a
    texts = []
    for sign in (1, -1):
        top = "%s %s \\sqrt{%d}" % (str(-b) if b else "", "+" if sign > 0 else "-", disc) if b else ("\\sqrt{%d}" % disc if sign > 0 else "-\\sqrt{%d}" % disc)
        w_text = "\\frac{%s}{%d}" % (top.strip(), 2 * a)
        try:
            w = latex_value(w_text)
        except (Unreadable, ValueError):
            continue
        if k == 3:
            texts.append("\\sqrt[3]{%s}" % w_text)
        elif w > 0:
            texts += ["-\\sqrt{%s}" % w_text, "\\sqrt{%s}" % w_text]
    return p, texts


def product():
    a, b = rnd.randint(2, 30), rnd.randint(-40, 40) or 3
    p = multiply([-a, 0, 1], [-b, 0, 0, 1])
    texts = ["-\\sqrt{%d}" % a, "\\sqrt{%d}" % a, ("-\\sqrt[3]{%d}" % -b) if b < 0 else "\\sqrt[3]{%d}" % b]
    return p, texts


def quadratic():
    while True:
        a = rnd.randint(1, 9) * rnd.choice([1, -1])
        b, c = rnd.randint(-30, 30), rnd.randint(-30, 30)
        disc = b * b - 4 * a * c
        root = int(disc ** 0.5) if disc > 0 else 0
        if disc > 0 and root * root != disc:
            break
    texts = ["\\frac{%s%s\\sqrt{%d}}{%d}" % (str(-b) if b else "", (" + " if b else "") if s > 0 else (" - " if b else "-"), disc, 2 * a) for s in (1, -1)]
    return [c, b, a], texts


FAMILIES = [("binomial", binomial), ("cubic", cubic), ("power", quadratic_in_power), ("product", product), ("quadratic", quadratic)]
RELATIONS = ["<", "\\le", ">", "\\ge", "=", "\\ne"]


def holds(v, relation):
    return {"<": v < 0, "\\le": v <= 0, ">": v > 0, "\\ge": v >= 0, "=": v == 0, "\\ne": v != 0}[relation]


# ---------------------------------------------------------------- gli insiemi
def endpoints_for(roots, texts):
    """Ogni radice vera con la sua scrittura, se il valore scritto è quella radice."""
    named = []
    values = []
    for t in texts:
        try:
            values.append((latex_value(t), t))
        except (Unreadable, ValueError, decimal.InvalidOperation, ZeroDivisionError):
            return None
    for low, high in roots:
        mid = (as_decimal(low) + as_decimal(high)) / 2
        found = [t for v, t in values if abs(v - mid) < CLOSE]
        if low == high and not found:
            found = [frac_tex(low)]
        if len(found) != 1:
            return None
        named.append((low, high, found[0]))
    return named


def true_pieces(p, relation, named):
    """L'insieme di P rel 0: pezzi (basso, chiuso, alto, chiuso), estremi come testo; None per -inf/+inf."""
    points = [(low, high, t) for low, high, t in named]
    cells = []
    # Intervalli e punti in ordine: (kind, indice)
    marks = []
    for i in range(len(points) + 1):
        marks.append(("i", i))
        if i < len(points):
            marks.append(("p", i))

    def sample(i):
        if not points:
            return Fraction(0)
        if i == 0:
            return points[0][0] - 1
        if i == len(points):
            return points[-1][1] + 1
        return (points[i - 1][1] + points[i][0]) / 2

    truth = []
    for kind, i in marks:
        if kind == "i":
            truth.append(holds(value(p, sample(i)), relation))
        else:
            truth.append(holds(0, relation))
    # Pezzi: tratti di verità consecutiva.
    pieces = []
    j = 0
    while j < len(marks):
        if not truth[j]:
            j += 1
            continue
        start = j
        while j + 1 < len(marks) and truth[j + 1]:
            j += 1
        def edge(m, left):
            kind, i = marks[m]
            if kind == "p":
                return points[i][2], True
            if left:
                return (None, False) if i == 0 else (points[i - 1][2], False)
            return (None, False) if i == len(points) else (points[i][2], False)
        low, low_closed = edge(start, True)
        high, high_closed = edge(j, False)
        pieces.append([low, low_closed, high, high_closed])
        j += 1
    return pieces


def pieces_tex(pieces):
    if not pieces:
        return None
    parts = []
    for low, lc, high, hc in pieces:
        if low is None and high is None:
            return None
        if low is not None and high is not None and low == high:
            parts.append("x = %s" % low)
        elif low is None:
            parts.append("x %s %s" % ("\\le" if hc else "<", high))
        elif high is None:
            parts.append("x %s %s" % ("\\ge" if lc else ">", low))
        else:
            parts.append("(%s %s x \\land x %s %s)" % (low, "\\le" if lc else "<", "\\le" if hc else "<", high))
    return " \\lor ".join(parts)


def mutate(pieces):
    """Una copia di pieces con una mutazione, e il suo nome; None se non c'è."""
    out = [list(x) for x in pieces]
    kind = rnd.choice(["radicand", "closed", "drop"])
    if kind == "drop" and len(out) > 1:
        del out[rnd.randrange(len(out))]
        return out, kind
    ends = [(i, s) for i, x in enumerate(out) for s in (0, 2) if x[s] is not None]
    if not ends:
        return None, None
    i, s = rnd.choice(ends)
    if kind == "closed" or kind == "drop":
        if out[i][0] is not None and out[i][0] == out[i][2]:
            return None, None
        out[i][s + 1] = not out[i][s + 1]
        return out, "closed"
    numbers = [m for m in re.finditer(r"\d+", out[i][s])]
    inside = [m for m in numbers if "\\sqrt" in out[i][s][:m.start()]]
    if not inside:
        return None, None
    m = rnd.choice(inside)
    out[i][s] = out[i][s][:m.start()] + str(int(m.group()) + rnd.choice([1, -1]) or 2) + out[i][s][m.end():]
    if out[i][0] is not None and out[i][2] is not None and out[i][0] != out[i][2]:
        pass
    return out, kind


def set_truth(pieces, x, value_of):
    """La verità di x (decimale) nelle soluzioni pieces."""
    for low, lc, high, hc in pieces:
        a = 1 if low is None else cmp(x, value_of(low))
        b = -1 if high is None else cmp(x, value_of(high))
        if low is not None and high is not None and low == high:
            if a == 0:
                return True
            continue
        if (a > 0 or (a == 0 and lc)) and (b < 0 or (b == 0 and hc)):
            return True
    return False


def cmp(a, b):
    if abs(a - b) < CLOSE:
        return 0
    return -1 if a < b else 1


def rational_near(x):
    """Un razionale con denominatore <= 1000 a meno di CLOSE da x, o None."""
    for den in range(1, 1001):
        num = (x * den).to_integral_value()
        if abs(x - num / den) < CLOSE:
            return Fraction(int(num), den)
    return None


def same_set(p, relation, reals, pieces, value_of, roots):
    """True se pieces descrive le soluzioni di P rel 0 nel dominio; None se non si sa."""
    try:
        critical = sorted({as_decimal((low + high) / 2) for low, high in roots} |
                          {value_of(e) for x in pieces for e in (x[0], x[2]) if e is not None})
    except (Unreadable, ValueError, decimal.InvalidOperation, ZeroDivisionError):
        return None
    tests = []
    if not critical:
        tests.append((D(0), True))
    else:
        tests.append((critical[0] - 1, True))
        tests.append((critical[-1] + 1, True))
        for a, b in zip(critical, critical[1:]):
            if b - a > CLOSE:
                tests.append(((a + b) / 2, True))
        for c in critical:
            tests.append((c, False))
    for x, interior in tests:
        # Nei razionali un punto conta solo se è razionale.
        exact = None
        for low, high in roots:
            if abs(as_decimal((low + high) / 2) - x) < CLOSE:
                exact = low if low == high else "irrational"
        if exact is None and not interior:
            r = rational_near(x)
            exact = r if r is not None else "irrational"
        if not reals and exact == "irrational":
            continue
        if exact is not None and exact != "irrational":
            c_truth = holds(value(p, exact), relation)
        elif exact == "irrational":
            c_truth = holds(0, relation) if any(abs(as_decimal((l + h) / 2) - x) < CLOSE for l, h in roots) else None
            if c_truth is None:
                # Un estremo scritto che non è una radice di P: il segno di P lì.
                q = Fraction(str(x))
                c_truth = holds(value(p, q), relation)
        else:
            c_truth = holds(value(p, Fraction(str(x))), relation)
        if set_truth(pieces, x, value_of) != c_truth:
            return False
    return True


# ---------------------------------------------------------------- le s-espressioni dei certificati
def sx_parse(text):
    tokens = re.findall(r"\(|\)|[^\s()]+", text)
    pos = 0

    def node():
        nonlocal pos
        t = tokens[pos]
        pos += 1
        if t != "(":
            return t
        out = []
        while tokens[pos] != ")":
            out.append(node())
        pos += 1
        return out
    return node()


def sx_value(e):
    if isinstance(e, str):
        return D(int(e))
    op = e[0]
    if op == "neg":
        return -sx_value(e[1])
    if op in "+-*/":
        a, b = sx_value(e[1]), sx_value(e[2])
        return a + b if op == "+" else a - b if op == "-" else a * b if op == "*" else a / b
    if op == "^":
        return sx_value(e[1]) ** int(e[2] if isinstance(e[2], str) else -int(e[2][1]))
    if op == "sqrt":
        return nth_root(sx_value(e[1]), 2)
    if op == "root":
        return nth_root(sx_value(e[2]), int(e[1]))
    raise Unreadable(op)


def sx_truth(e, x):
    op = e[0]
    if op == "and":
        return sx_truth(e[1], x) and sx_truth(e[2], x)
    if op == "or":
        return sx_truth(e[1], x) or sx_truth(e[2], x)
    if op == "not":
        return not sx_truth(e[1], x)
    if op == "implies":
        return (not sx_truth(e[1], x)) or sx_truth(e[2], x)
    if op == "iff":
        return sx_truth(e[1], x) == sx_truth(e[2], x)
    left = x if isinstance(e[1], str) and e[1].isalpha() else sx_value(e[1])
    right = x if isinstance(e[2], str) and e[2].isalpha() else sx_value(e[2])
    s = cmp(left, right)
    return {"=": s == 0, "neq": s != 0, "<": s < 0, "<=": s <= 0}[op]


def sx_endpoints(e, out):
    if isinstance(e, str):
        return
    if e[0] in ("=", "neq", "<", "<="):
        for side in (e[1], e[2]):
            if not (isinstance(side, str) and side.isalpha()):
                out.append(sx_value(side))
        return
    for sub in e[1:]:
        sx_endpoints(sub, out)


def certificate_claim_true(cert, p, relation, reals, roots):
    """Vero se ciò che il certificato afferma (solve o differs) è vero per P rel 0; None se non si sa."""
    claim = re.search(r"^claim (\w+)", cert, re.M)
    sol = re.search(r"^solution (.+)$", cert, re.M)
    if not claim or not sol:
        return None
    try:
        tree = sx_parse(sol.group(1))
        ends = []
        sx_endpoints(tree, ends)
    except (Unreadable, ValueError, IndexError, decimal.InvalidOperation, ZeroDivisionError):
        return None
    root_values = [as_decimal((l + h) / 2) for l, h in roots]
    critical = sorted(set(root_values) | set(ends))
    tests = [(critical[0] - 1, True), (critical[-1] + 1, True)] if critical else [(D(0), True)]
    for a, b in zip(critical, critical[1:]):
        if b - a > CLOSE:
            tests.append(((a + b) / 2, True))
    tests += [(c, False) for c in critical]
    equal = True
    for x, interior in tests:
        at_root = [(l, h) for l, h in roots if abs(as_decimal((l + h) / 2) - x) < CLOSE]
        if at_root:
            l, h = at_root[0]
            if not reals and l != h:
                continue
            c_truth = holds(0, relation)
        else:
            r = None if interior else rational_near(x)
            if not reals and not interior and r is None:
                continue
            c_truth = holds(value(p, r if r is not None else Fraction(str(x))), relation)
        try:
            w = sx_truth(tree, x)
        except (Unreadable, ValueError, decimal.InvalidOperation, ZeroDivisionError):
            return None
        if w != c_truth:
            equal = False
    return equal if claim.group(1) == "solve" else not equal if claim.group(1) == "differs" else None


# ---------------------------------------------------------------- il programma
def run(path, *options):
    out = subprocess.run([MR, *options, path], capture_output=True, text=True, timeout=600)
    return out.stdout


def check(cert):
    path = os.path.join(WORK, "forged.cert")
    with open(path, "w") as f:
        f.write(cert)
    out = subprocess.run([CK, path], capture_output=True, text=True, timeout=600).stdout
    return "ACCEPTED" if "1. ACCEPTED" in out else "REJECTED" if "1. REJECTED" in out else "UNSUPPORTED"


def forgeries(cert):
    """Le alterazioni del certificato: claim scambiato, un intero dei radicandi spostato, < e <= scambiati."""
    out = []
    if "\nclaim solve" in cert:
        out.append(cert.replace("\nclaim solve", "\nclaim differs"))
    elif "\nclaim differs" in cert:
        out.append(cert.replace("\nclaim differs", "\nclaim solve"))
    m = re.search(r"^solution (.+)$", cert, re.M)
    if m:
        line = m.group(1)
        spots = [k for k in re.finditer(r"(?<=[\s(])\d+(?=[\s)])", line) if "(root" in line[:k.start()] or "(sqrt" in line[:k.start()]]
        if spots:
            k = rnd.choice(spots)
            new = line[:k.start()] + str(int(k.group()) + 1) + line[k.end():]
            out.append(cert[:m.start(1)] + new + cert[m.end(1):])
        less = [k for k in re.finditer(r"\(<=? ", line)]
        if less:
            k = rnd.choice(less)
            swapped = "(< " if k.group() == "(<= " else "(<= "
            new = line[:k.start()] + swapped + line[k.end():]
            out.append(cert[:m.start(1)] + new + cert[m.end(1):])
    return out


def main():
    counts = {"right": 0, "right proved": 0, "wrong": 0, "wrong refuted": 0, "undecided": 0, "forged": 0, "forged accepted true": 0,
              "forged not accepted": 0, "bug": 0, "suspect": 0}
    for case in range(COUNT):
        family, maker = rnd.choice(FAMILIES)
        p, texts = maker()
        relation = rnd.choice(RELATIONS)
        reals = rnd.random() < 0.8
        roots = real_roots(p)
        named = endpoints_for(roots, texts)
        if named is None or not roots:
            continue
        pieces = true_pieces([Fraction(c) for c in p], relation, named)
        wrong = rnd.random() < 0.5
        if wrong:
            pieces, how = mutate(pieces)
            if pieces is None:
                continue
        written = pieces_tex(pieces)
        if not written:
            continue
        cache = {}

        def value_of(t):
            if t not in cache:
                cache[t] = latex_value(t)
            return cache[t]
        truth = same_set([Fraction(c) for c in p], relation, reals, pieces, value_of, roots)
        if truth is None:
            counts["suspect"] += 1
            print("SUSPECT oracle cannot read: %s" % written)
            continue
        statement = "\\forall x \\in \\mathbb{%s}\\ (%s %s 0 \\iff %s)" % ("R" if reals else "Q", poly_tex(p), relation, written)
        path = os.path.join(WORK, "case.tex")
        cert_path = os.path.join(WORK, "case.cert")
        if os.path.exists(cert_path):
            os.remove(cert_path)
        with open(path, "w") as f:
            f.write("\\begin{enumerate}\n\\item $\\displaystyle %s$\n\\end{enumerate}\n" % statement)
        line = [l for l in run(path, "--certificates", cert_path).splitlines() if re.match(r"\s+1\. ", l)]
        verdict = line[0] if line else ""
        certified = "certificate checked" in verdict
        counts["right" if truth else "wrong"] += 1
        tag = "%s %s seed %d case %d" % (family, "R" if reals else "Q", SEED, case)
        if truth and " FALSE" in verdict:
            counts["bug"] += 1
            print("BUG true statement declared false (%s): %s\n    %s" % (tag, statement, verdict))
        elif not truth and " PROVED" in verdict:
            counts["bug"] += 1
            print("BUG false statement proved (%s): %s\n    %s" % (tag, statement, verdict))
        elif truth and " PROVED" in verdict and certified:
            counts["right proved"] += 1
        elif not truth and " FALSE" in verdict and certified:
            counts["wrong refuted"] += 1
        else:
            counts["undecided"] += 1
            print("NOTE undecided (%s): %s\n    %s" % (tag, statement, verdict[:300]))

        # Un controesempio razionale: le due parti devono differire lì.
        m = re.search(r"counterexample x = (-?\d+)(?:/(\d+))?;", verdict)
        if m:
            s = Fraction(int(m.group(1)), int(m.group(2) or 1))
            if holds(value([Fraction(c) for c in p], s), relation) == set_truth(pieces, as_decimal(s), value_of):
                counts["bug"] += 1
                print("BUG counterexample where both sides agree (%s): %s at x = %s" % (tag, statement, s))

        # I certificati: quello del programma, poi le alterazioni.
        if not certified or not os.path.exists(cert_path):
            continue
        cert = open(cert_path).read()
        cert = cert[cert.find("certificate signs"):] if "certificate signs" in cert else ""
        if not cert:
            continue
        if check(cert) != "ACCEPTED":
            counts["bug"] += 1
            print("BUG the checker alone does not accept the certificate of the program (%s)" % tag)
        for forged in forgeries(cert):
            counts["forged"] += 1
            answer = check(forged)
            claim = certificate_claim_true(forged, [Fraction(c) for c in p], relation, reals, roots)
            if answer == "ACCEPTED" and claim is False:
                counts["bug"] += 1
                print("BUG a forged certificate with a false claim was accepted (%s):\n%s" % (tag, forged))
            elif answer == "ACCEPTED" and claim is None:
                counts["suspect"] += 1
                print("SUSPECT a forged certificate was accepted and the oracle cannot judge it (%s)" % tag)
            elif answer == "ACCEPTED":
                counts["forged accepted true"] += 1
            else:
                counts["forged not accepted"] += 1
    print("SUMMARY " + ", ".join("%s %d" % kv for kv in counts.items()))


main()
