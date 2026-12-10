r"""Fuzzing differenziale degli estremi scritti con i radicali (18p-2a, 18p-2b,
18p-2c di main.c).

Uso: python3 -I fuzz_radical_roots.py <eseguibile> <seme> <quanti> <cartella di lavoro>

Genera richieste \{x \in \mathbb{R} \mid P(x) \mathrel{R} 0\} con P un
polinomio a coefficienti interi a caso, di cinque famiglie:

  - binomio: c x^n - d, con n da 3 a 9 (le radici sono \pm\sqrt[n]{d/c});
  - cubica con una sola radice reale (la formula di Cardano la scrive con
    radici reali);
  - cubica con tre radici reali (casus irreducibilis: con radici reali non si
    scrive, e il programma non deve dire che una scrittura non esiste);
  - polinomio in x^k di secondo grado, k = 2 o 3;
  - quartica o quintica qualsiasi.

L'oracolo non usa il programma: isola le radici reali di P con le catene di
Sturm e le frazioni esatte, le stringe per bisezione sotto 10^{-45}, e ne
ricava l'insieme delle soluzioni. Le soluzioni scritte dal programma si
leggono qui: un estremo con i radicali (\frac, \sqrt, \sqrt[n]) si calcola con
il modulo decimal a 90 cifre, un nome r_{k} si prende dalla nota (l'intervallo
che il programma dichiara deve contenere una sola radice vera). Poi:

  - ogni estremo scritto deve essere una radice vera di P, entro 10^{-30};
  - l'insieme scritto e quello dell'oracolo devono coincidere in ogni radice e
    in un punto di ogni intervallo;
  - il verdetto non deve dire che una radice non ha una scrittura con i
    radicali: lo può dire solo di sé ("not written with radicals by this
    method").

Poi, per ogni risposta con un estremo scritto con i radicali, chiede al
programma \forall x \in \mathbb{R}\ (P(x) \mathrel{R} 0 \iff S) con la risposta
S, che non deve essere falso, e con due varianti sbagliate (un intero di un
radicando spostato di uno, un < al posto di un \le o il contrario), che non
devono essere dimostrate.

BUG: un estremo che non è una radice, un insieme sbagliato, una ragione che
afferma l'inesistenza, un'equivalenza giusta dichiarata falsa, una sbagliata
dimostrata. SUSPECT: una risposta che qui non si sa leggere. Alla fine i
conteggi per famiglia: estremi scritti con i radicali, estremi con un nome,
altri verdetti.
"""
import decimal
import os
import random
import re
import subprocess
import sys
from fractions import Fraction

MR, SEED, COUNT, WORK = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
rnd = random.Random(SEED)
decimal.getcontext().prec = 90
D = decimal.Decimal
CLOSE = D(10) ** -30


# ---------------------------------------------------------------- polinomi con le frazioni
def trim(p):
    while len(p) > 1 and p[-1] == 0:
        p = p[:-1]
    return p


def value(p, x):
    out = Fraction(0)
    for c in reversed(p):
        out = out * x + c
    return out


def derivative(p):
    return trim([i * p[i] for i in range(1, len(p))] or [Fraction(0)])


def remainder(a, b):
    a = list(a)
    while len(a) >= len(b) and any(a):
        factor = a[-1] / b[-1]
        shift = len(a) - len(b)
        for i in range(len(b)):
            a[shift + i] -= factor * b[i]
        a = trim(a[:-1]) if a[-1] == 0 else trim(a)
        if len(a) < len(b):
            break
    return trim(a)


def quotient(a, b):
    a, q = list(a), [Fraction(0)] * max(1, len(a) - len(b) + 1)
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
    while len(chain[-1]) > 1 or chain[-1][0] != 0:
        r = remainder(chain[-2], chain[-1])
        if not any(r):
            break
        chain.append([-c for c in r])
    return chain


def changes(chain, x):
    signs = [s for s in ((value(q, x) > 0) - (value(q, x) < 0) for q in chain) if s]
    return sum(1 for a, b in zip(signs, signs[1:]) if a != b)


def real_roots(p):
    """Le radici reali di p, come intervalli [basso, alto] larghi meno di 10^-45
    (o un punto, se razionali), in ordine."""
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
            todo.append((low, middle - Fraction(1, 10 ** 50)))
            todo.append((middle + Fraction(1, 10 ** 50), high))
        else:
            todo.append((low, middle))
            todo.append((middle, high))
    return sorted(out)


def refine(p, low, high):
    """La sola radice di p in (low, high]."""
    if value(p, high) == 0:
        return (high, high)
    side = value(p, high) > 0
    width = Fraction(1, 10 ** 45)
    while high - low > width:
        middle = (low + high) / 2
        v = value(p, middle)
        if v == 0:
            return (middle, middle)
        if (v > 0) == side:
            high = middle
        else:
            low = middle
    return (low, high)


def poly_tex(p):
    """p (dal grado 0) in LaTeX, nella lettera x."""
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


# ---------------------------------------------------------------- le famiglie
def binomial():
    n = rnd.randint(3, 9)
    c = rnd.choice([1, -1]) * rnd.randint(1, 300)
    d = rnd.choice([1, -1]) * rnd.randint(1, 300)
    return [-d] + [0] * (n - 1) + [c]


def cubic_discriminant(a, b, c, d):
    return 18 * a * b * c * d - 4 * b ** 3 * d + b * b * c * c - 4 * a * c ** 3 - 27 * a * a * d * d


def cubic(three):
    while True:
        a = rnd.choice([1, -1]) * rnd.randint(1, 9)
        b, c, d = (rnd.randint(-20, 20) for _ in range(3))
        disc = cubic_discriminant(a, b, c, d)
        if (disc > 0) == three and disc != 0 and d != 0:
            return [d, c, b, a]


def in_power():
    k = rnd.choice([2, 3])
    while True:
        a = rnd.choice([1, -1]) * rnd.randint(1, 9)
        b, c = rnd.randint(-30, 30), rnd.randint(-30, 30)
        if b * b - 4 * a * c > 0 and c != 0:
            p = [0] * (2 * k + 1)
            p[0], p[k], p[2 * k] = c, b, a
            return p


def other():
    n = rnd.choice([4, 5])
    p = [rnd.randint(-9, 9) for _ in range(n)] + [rnd.choice([1, -1]) * rnd.randint(1, 5)]
    if p[0] == 0:
        p[0] = 1
    return p


FAMILIES = [("binomial", binomial), ("cubic-one", lambda: cubic(False)), ("cubic-three", lambda: cubic(True)),
            ("power", in_power), ("other", other)]
RELATIONS = ["<", "\\le", ">", "\\ge", "=", "\\ne"]


def truth(v, relation):
    return {"<": v < 0, "\\le": v <= 0, ">": v > 0, "\\ge": v >= 0, "=": v == 0, "\\ne": v != 0}[relation]


# ---------------------------------------------------------------- lettura degli estremi
class Unreadable(Exception):
    pass


def nth_root(x, n):
    if x < 0:
        raise Unreadable("a root of a negative number")
    if x == 0:
        return D(0)
    y = D(float(x)) ** (D(1) / n) if x < D(10) ** 300 else D(10) ** (x.adjusted() // n)
    for _ in range(400):
        nxt = ((n - 1) * y + x / y ** (n - 1)) / n
        if abs(nxt - y) <= abs(y) * D(10) ** -85:
            return nxt
        y = nxt
    return y


class Reader:
    """Il LaTeX degli estremi: somme, \\frac, \\sqrt, \\sqrt[n], interi, prodotti scritti accostati."""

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

    def whole(self):
        out = self.sum()
        if self.peek() is not None:
            raise Unreadable("text after the number")
        return out


def endpoint(text, names):
    text = text.strip()
    if text in names:
        return names[text], False
    return Reader(text).whole(), "\\sqrt" in text


def read_solution(text, names):
    """Le soluzioni come pezzi (basso, compreso, alto, compreso), e se un estremo usa i radicali."""
    if re.fullmatch(r"\\nexists x \\in \\mathbb\{R\}", text):
        return [], False
    pieces, radical = [], False
    for part in text.split(" \\lor "):
        if part == "\\forall x \\in \\mathbb{R}":
            pieces.append((None, False, None, False))
            continue
        m = re.fullmatch(r"(?:(.+?) (<|\\le) )?x (<|\\le|>|\\ge|=) (.+)", part)
        if not m:
            raise Unreadable(part)
        right, r1 = endpoint(m.group(4), names)
        left, r2 = endpoint(m.group(1), names) if m.group(1) else (None, False)
        radical = radical or r1 or r2
        if m.group(1):
            pieces.append((left, m.group(2) == "\\le", right, m.group(3) == "\\le"))
        elif m.group(3) == "=":
            pieces.append((right, True, right, True))
        elif m.group(3) in ("<", "\\le"):
            pieces.append((None, False, right, m.group(3) == "\\le"))
        else:
            pieces.append((right, m.group(3) == "\\ge", None, False))
    return pieces, radical


def as_decimal(q):
    return D(q.numerator) / D(q.denominator)


def compare(x, e):
    """Il segno di x - e, con x un intervallo esatto (basso, alto) ed e un decimale; 0 se vicini."""
    low, high = as_decimal(x[0]), as_decimal(x[1])
    if high < e - CLOSE:
        return -1
    if low > e + CLOSE:
        return 1
    return 0


def inside(pieces, x):
    for low, low_closed, high, high_closed in pieces:
        a = 1 if low is None else compare(x, low)
        b = -1 if high is None else compare(x, high)
        if (a > 0 or (a == 0 and low_closed)) and (b < 0 or (b == 0 and high_closed)):
            return True
    return False


NONEXISTENCE = re.compile(r"no radical expression|without a radical expression|has no radical|no expression with radicals|"
                          r"cannot be written with radicals|not expressible|no writing with radicals|no radical writing")


def check(answer, poly, relation):
    """Ritorna (esito, radicali scritti, nomi) per una risposta RISOLTO."""
    if NONEXISTENCE.search(answer):
        return "bug: the reason claims that a radical expression does not exist", False, False
    roots = real_roots(poly)
    text = answer.split(": ", 1)[1]
    text = re.split(r" \((?:roots|irrational|the |k integer)", text)[0].strip()
    names = {}
    for m in re.finditer(r"(r_\{\d+\}) is the root of .*? between (-?[\d.]+) and (-?[\d.]+)", answer):
        low, high = Fraction(m.group(2)), Fraction(m.group(3))
        found = [r for r in roots if r[0] >= low and r[1] <= high]
        if len(found) != 1:
            return "bug: the interval of %s does not hold exactly one root" % m.group(1), False, False
        names[m.group(1)] = (as_decimal(found[0][0]) + as_decimal(found[0][1])) / 2
    try:
        pieces, radical = read_solution(text, names)
    except (Unreadable, decimal.InvalidOperation, ZeroDivisionError) as error:
        return "suspect: cannot read %r (%s)" % (text[:120], error), False, bool(names)
    # Ogni estremo deve essere una radice vera.
    for low, _, high, _ in pieces:
        for e in (low, high):
            if e is not None and not any(compare(r, e) == 0 for r in roots):
                return "bug: the endpoint %s is not a root of the polynomial" % e, radical, bool(names)
    # L'insieme, in ogni radice e in ogni intervallo.
    samples = [(r, value(poly, r[0]) if r[0] == r[1] else Fraction(0)) for r in roots]
    cuts = [r[0] for r in roots]
    points = [cuts[0] - 1] if cuts else [Fraction(0)]
    points += [(roots[i][1] + roots[i + 1][0]) / 2 for i in range(len(roots) - 1)]
    if cuts:
        points.append(roots[-1][1] + 1)
    for r, v in samples:
        if inside(pieces, r) != truth(v, relation):
            return "bug: the written set is wrong at a root", radical, bool(names)
    for x in points:
        if inside(pieces, (x, x)) != truth(value(poly, x), relation):
            return "bug: the written set is wrong at %s" % float(x), radical, bool(names)
    return "ok", radical, bool(names)


# ---------------------------------------------------------------- le varianti sbagliate
def mutations(answer):
    out = []
    m = re.search(r"\\sqrt(?:\[\d+\])?\{(?:\\frac\{)?(-?\d+)", answer)
    if m:
        start, end = m.span(1)
        number = int(answer[start:end])
        out.append(answer[:start] + str(number + 1) + answer[end:])
    swap = {" < ": " \\le ", " \\le ": " < ", " > ": " \\ge ", " \\ge ": " > "}
    for old, new in swap.items():
        if old in answer:
            out.append(answer.replace(old, new, 1))
            break
    return out


def run(path, count):
    result = subprocess.run([MR, path], capture_output=True, text=True, errors="replace", timeout=3600)
    lines = [l.split(". ", 1)[1] for l in result.stdout.splitlines() if re.match(r"\s*\d+\. ", l)]
    if len(lines) != count or result.returncode not in (0, 1):
        print("BUG: the program answered %d of %d statements (exit %d)\n%s" % (len(lines), count, result.returncode, result.stderr[-2000:]))
        sys.exit(1)
    if "WARNING" in result.stdout:
        print("BUG: a step failed its independent check: %s" % [l for l in result.stdout.splitlines() if "WARNING" in l][0])
    return lines


def write(path, items):
    with open(path, "w", encoding="utf-8") as out:
        out.write("\\begin{enumerate}\n")
        for item in items:
            out.write("\\item $\\displaystyle %s$\n" % item)
        out.write("\\end{enumerate}\n")


def main():
    cases = []
    for i in range(COUNT):
        name, make = FAMILIES[i % len(FAMILIES)]
        poly = make()
        relation = rnd.choice(RELATIONS)
        condition = "%s %s 0" % (poly_tex(poly), relation)
        cases.append((name, poly, relation, condition))
    path = os.path.join(WORK, "radical_roots_%d.tex" % SEED)
    write(path, ["\\{x \\in \\mathbb{R} \\mid %s\\}" % c[3] for c in cases])
    tally, bugs, equivalences = {}, 0, []
    for number, (line, (name, poly, relation, condition)) in enumerate(zip(run(path, COUNT), cases), 1):
        kind = "other"
        if line.startswith("SOLVED"):
            outcome, radical, named = check(line, poly, relation)
            kind = "radicals" if radical else "names" if named else "rational"
            if outcome != "ok":
                print("%s\n   %d: %s\n   %s" % (outcome.upper() if outcome.startswith("bug") else outcome.upper(), number, condition, line[:300]))
                bugs += outcome.startswith("bug")
            elif radical:
                answer = re.split(r" \((?:roots|irrational|the |k integer)", line.split(": ", 1)[1])[0].strip()
                answer = answer.split(", certificate")[0]
                equivalences.append((condition, answer, True))
                equivalences += [(condition, wrong, False) for wrong in mutations(answer)]
        elif NONEXISTENCE.search(line):
            print("BUG: the reason claims that a radical expression does not exist\n   %d: %s\n   %s" % (number, condition, line[:300]))
            bugs += 1
        tally[(name, kind)] = tally.get((name, kind), 0) + 1
    # Le equivalenze con la risposta e con le sue varianti sbagliate.
    counts = {"right proved": 0, "right not decided": 0, "wrong false": 0, "wrong not decided": 0}
    if equivalences:
        path = os.path.join(WORK, "radical_equivalences_%d.tex" % SEED)
        write(path, ["\\forall x \\in \\mathbb{R}\\ \\left(%s \\iff %s\\right)" % (c, a) for c, a, _ in equivalences])
        for line, (condition, answer, right) in zip(run(path, len(equivalences)), equivalences):
            if right and line.startswith("FALSE"):
                print("BUG: the right answer is declared false\n   %s <=> %s\n   %s" % (condition, answer, line[:200]))
                bugs += 1
            elif not right and line.startswith("PROVED"):
                print("BUG: a wrong answer is proved\n   %s <=> %s\n   %s" % (condition, answer, line[:200]))
                bugs += 1
            key = ("right " if right else "wrong ") + ("proved" if right and line.startswith("PROVED") else
                                                        "false" if not right and line.startswith("FALSE") else "not decided")
            counts[key] += 1
    print("radical roots seed %d: %s; equivalences: %s; %d BUG" % (
        SEED, ", ".join("%s/%s=%d" % (k[0], k[1], v) for k, v in sorted(tally.items())),
        ", ".join("%s=%d" % kv for kv in counts.items()), bugs))


main()
