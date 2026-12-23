r"""Potenze, esponenziali e limiti di matrici (capitoli 306-308).

Uso: python3 -I tools/fuzz/fuzz_mpower.py MOTORE CHECKER SEME CASI CARTELLA [power|exp|limit|function|compose]

Primo giro: richieste \forall n (A^n ...) o \forall t (e^{tA} ...) con matrici
casuali. La risposta scritta dal motore è valutata da un lettore proprio di
questo script, in aritmetica complessa in virgola mobile, e confrontata con
la potenza calcolata con prodotti di frazioni esatte, o con la serie di
Taylor. Secondo giro: dalla risposta si ricavano un'affermazione vera e una
alterata (un intero, un segno, una funzione o un esponente cambiati), e la
verità la stabilisce ancora il confronto numerico. Terzo giro: i certificati
accettati devono esserlo anche dal checker da solo, e non devono più valere
quando l'enunciato o la risposta al loro interno vengono alterati.

Con limit le richieste sono \lim_n A^{kn+c} e \lim_t e^{tA}: l'oracolo eleva la
matrice in virgola mobile a 4096 e guarda se il passo dopo la cambia ancora.

Con function le richieste sono MatrixLog(A,eps) e MatrixSqrt(A,eps), con A =
P J P^{-1}: l'oracolo calcola P f(J) P^{-1} con sessanta cifre decimali e
controlla che la distanza dalla risposta non superi l'errore scritto. Uno
spettro con un autovalore non positivo non deve avere risposta.

Con compose lavora il solo checker: lo script scrive i certificati, veri e
falsi, di limiti di funzioni composte (radici, archi, potenze, binomi, quozienti
di \det e \operatorname{tr}) e di potenze con esponenti che possono essere
negativi ai primi indici. L'oracolo calcola i valori, e un valore fuori dal
dominio di una funzione rende falso l'enunciato. Altri certificati accostano
due numeri, o rispondono a una richiesta con un'operazione ancora da fare: non
devono essere accettati, qualunque sia il valore.

BUG: una risposta sbagliata, un'affermazione falsa dimostrata, una vera
smentita, un certificato falso accettato. MISS: un caso non deciso.
DISCARDED: il motore ha proposto un certificato che il checker respinge; il
verdetto non ne risente, ma il motore doveva accorgersene prima.
"""

import cmath
import math
import random
import re
import subprocess
import sys
from decimal import Decimal, getcontext
from fractions import Fraction
from pathlib import Path

TOKEN = re.compile(r"\s+|\\left|\\right|\\[,;! ]|(\\\\|\\[A-Za-z]+|\d+|[A-Za-z]|.)")

SHOWN = "\\displaystyle "  # il motore certifica il testo intero della voce


class Unreadable(Exception):
    """Il testo non è nella notazione attesa."""


def tokens(text):
    return [m[1] for m in TOKEN.finditer(text) if m[1]]


def zeros(coefficients):
    """Radici semplici di un polinomio monico, con il metodo di Durand e Kerner."""
    n = len(coefficients) - 1
    roots = [(0.4 + 0.9j) ** k * (1 + max(abs(c) for c in coefficients)) for k in range(n)]
    for _ in range(2000):
        moved = 0
        for i in range(n):
            value, below = 0, 1
            for c in reversed(coefficients):
                value = value * roots[i] + c
            for j in range(n):
                if j != i:
                    below *= roots[i] - roots[j]
            step = value / below
            roots[i] -= step
            moved = max(moved, abs(step))
        if moved < 1e-15:
            break
    return roots


class Reader:
    """Valuta una formula LaTeX in un punto: un complesso o una lista di righe."""

    def __init__(self, text, point):
        self.t, self.i, self.point = tokens(text), 0, dict(point)

    def peek(self):
        return self.t[self.i] if self.i < len(self.t) else ""

    def take(self, wanted=None):
        token = self.peek()
        if wanted is not None and token != wanted:
            raise Unreadable(f"expected {wanted!r}, found {token!r}")
        self.i += 1
        return token

    def group(self):
        if self.peek() == "{":
            self.take()
            value = self.sum()
            self.take("}")
            return value
        token = self.take()
        if token.isdigit():
            # Senza graffe l'esponente è una cifra sola.
            if len(token) > 1:
                raise Unreadable("a long number without braces")
            return int(token)
        if token in self.point:
            return self.point[token]
        raise Unreadable(token)

    def argument(self):
        if self.peek() in ("(",):
            self.take()
            value = self.sum()
            self.take(")")
            return value
        number = self.peek().isdigit()
        value = self.factor()
        while number and (self.peek() in self.point or self.peek() == r"\pi"):
            value = value * self.factor()
        return value

    def matrix(self):
        rows = [[]]
        while True:
            rows[-1].append(self.sum())
            token = self.take()
            if token == r"\\":
                rows.append([])
            elif token == r"\end":
                while self.take() != "}":
                    pass
                return rows
            elif token != "&":
                raise Unreadable(token)

    def skip_line(self):
        """Salta il valore di un caso, fino alla & che non sta in una matrice."""
        depth = 0
        while depth or self.peek() != "&":
            token = self.take()
            if not token:
                raise Unreadable("a case without its condition")
            depth += (token == r"\begin") - (token == r"\end")

    def cases(self):
        """Valuta solo la riga che vale nel punto: le altre possono non avere
        un valore, come 0^{n-1} nella riga n >= 1 letta in n = 0."""
        chosen = None
        while True:
            start = self.i
            self.skip_line()
            middle = self.i
            self.take("&")
            self.take("n")
            relation, bound, low = self.take(), "", self.point["n"]
            while self.peek().isdigit():
                bound += self.take()
            holds = low == int(bound) if relation == "=" else low >= int(bound) if relation in (r"\ge", r"\geq") else None
            if holds is None:
                raise Unreadable(relation)
            if holds:
                after, self.i = self.i, start
                chosen = self.sum()
                if self.i != middle:
                    raise Unreadable("text after the value of a case")
                self.i = after
            if self.take() == r"\end":
                while self.take() != "}":
                    pass
                if chosen is None:
                    raise Unreadable("no case applies")
                return chosen

    def root_sum(self):
        """\\sum_{P(\\alpha)=0} termine: P si legge con dieci punti."""
        self.take("_")
        self.take("{")
        start = self.i
        samples = []
        for x in range(12):
            samples.append(self.sum_at(start, x))
        self.take("=")
        self.take("0")
        self.take("}")
        coefficients = interpolate(samples)
        body, total = self.i, None
        for root in zeros([float(c) for c in coefficients]):
            self.i, self.point[r"\alpha"] = body, root
            total = add(total, self.term()) if total is not None else self.term()
        del self.point[r"\alpha"]
        return total

    def sum_at(self, start, x):
        self.i, self.point[r"\alpha"] = start, x
        value = self.sum()
        return Fraction(round(complex(value).real))

    def primary(self):
        token = self.take()
        if token.isdigit():
            return int(token)
        if token in self.point:
            return self.point[token]
        if token == "(":
            value = self.sum()
            self.take(")")
            return value
        if token == "e":
            return math.e
        if token == "I":
            return "I"
        if token == r"\pi":
            return math.pi
        if token == r"\frac":
            top = self.group()
            return divide(top, self.group())
        if token == r"\sqrt":
            return cmath.sqrt(self.group())
        if token == r"\binom":
            top, k = self.group(), self.group()
            value = 1
            for j in range(int(k)):
                value = value * (top - j) / (j + 1)
            return value
        functions = {r"\cos": cmath.cos, r"\sin": cmath.sin, r"\cosh": cmath.cosh, r"\sinh": cmath.sinh,
                     r"\arctan": cmath.atan, r"\arccos": cmath.acos, r"\arcsin": cmath.asin, r"\exp": cmath.exp}
        if token in functions:
            return functions[token](self.argument())
        if token == r"\begin":
            self.take("{")
            name = ""
            while self.peek() != "}":
                name += self.take()
            self.take()
            return self.cases() if name == "cases" else self.matrix()
        if token == r"\sum":
            return self.root_sum()
        raise Unreadable(token)

    def factor(self):
        value = self.primary()
        while self.peek() == "^":
            self.take()
            value = power(value, self.group())
        return value

    def term(self):
        value = self.factor()
        while self.peek() not in ("", "+", "-", ")", "}", "&", r"\\", r"\end", "=", ","):
            if self.peek() == "/":
                self.take()
                value = divide(value, self.factor())
                continue
            if self.peek() in (r"\cdot", r"\times"):
                self.take()
            value = multiply(value, self.factor())
        return value

    def sum(self):
        negative = self.peek() == "-"
        if self.peek() in ("-", "+"):
            self.take()
        value = self.term()
        if negative:
            value = multiply(-1, value)
        while self.peek() in ("+", "-"):
            sign = self.take()
            value = add(value, self.term() if sign == "+" else multiply(-1, self.term()))
        return value

    def whole(self):
        value = self.sum()
        if self.peek():
            raise Unreadable(self.peek())
        return value


def interpolate(samples):
    """I coefficienti del polinomio che assume samples[x] in x = 0, 1, ..."""
    n = len(samples)
    total = [Fraction(0)] * n
    for i, y in enumerate(samples):
        basis, below = [Fraction(1)], Fraction(1)
        for j in range(n):
            if j != i:
                basis = [(basis[k - 1] if k else 0) - j * (basis[k] if k < len(basis) else 0) for k in range(len(basis) + 1)]
                below *= i - j
        for k, c in enumerate(basis):
            total[k] += y * c / below
    while total and not total[-1]:
        total.pop()
    return total


def add(a, b):
    if isinstance(a, list) != isinstance(b, list):
        raise Unreadable("sum of a number and a matrix")
    return [[x + y for x, y in zip(r, s)] for r, s in zip(a, b)] if isinstance(a, list) else a + b


def multiply(a, b):
    if isinstance(a, list) and isinstance(b, list):
        return [[sum(x * y for x, y in zip(row, column)) for column in zip(*b)] for row in a]
    if isinstance(a, list):
        a, b = b, a
    return [[a * x for x in row] for row in b] if isinstance(b, list) else a * b


def divide(a, b):
    if isinstance(a, int) and isinstance(b, int):
        return Fraction(a, b)
    return multiply(a, 1 / b)


def power(a, b):
    if isinstance(a, list):
        raise Unreadable("power of a matrix")
    if isinstance(b, (int, Fraction)) and Fraction(b).denominator == 1:
        return (Fraction(a) if isinstance(a, int) else a) ** int(b)
    return cmath.exp(b * cmath.log(a))


def same(a, b):
    """Uguali a meno degli arrotondamenti."""
    a = a if isinstance(a, list) else [[a]]
    b = b if isinstance(b, list) else [[b]]
    if len(a) != len(b) or len(a[0]) != len(b[0]):
        return False
    size = 1 + max(abs(complex(x)) for row in a for x in row)
    return all(abs(complex(x) - complex(y)) < 1e-7 * size for r, s in zip(a, b) for x, y in zip(r, s))


def identity(n):
    return [[Fraction(i == j) for j in range(n)] for i in range(n)]


def inverse(a):
    n = len(a)
    m = [list(map(Fraction, a[i])) + identity(n)[i] for i in range(n)]
    for c in range(n):
        r = next(r for r in range(c, n) if m[r][c])
        m[c], m[r] = m[r], m[c]
        m[c] = [x / m[c][c] for x in m[c]]
        for r in range(n):
            if r != c:
                m[r] = [x - m[r][c] * y for x, y in zip(m[r], m[c])]
    return [row[n:] for row in m]


def matrix_power(a, k):
    if k < 0:
        a, k = inverse(a), -k
    out = identity(len(a))
    for _ in range(k):
        out = multiply(out, a)
    return out


def matrix_exponential(a, t):
    """Serie di Taylor di e^{tA/64}, poi sei quadrati."""
    n = len(a)
    small = [[complex(x) * t / 64 for x in row] for row in a]
    out = total = [[complex(i == j) for j in range(n)] for i in range(n)]
    for k in range(1, 25):
        out = [[x / k for x in row] for row in multiply(out, small)]
        total = add(total, out)
    for _ in range(6):
        total = multiply(total, total)
    return total


def write_number(x):
    x = Fraction(x)
    if x.denominator == 1:
        return str(x.numerator)
    return ("-" if x < 0 else "") + rf"\frac{{{abs(x.numerator)}}}{{{x.denominator}}}"


def write(a):
    return r"\begin{pmatrix} " + r" \\ ".join(" & ".join(x if isinstance(x, str) else write_number(x) for x in row) for row in a) + r" \end{pmatrix}"


def conjugated(rng, blocks):
    """P J P^{-1} con J a blocchi e P intera di determinante 1."""
    n = sum(len(b) for b in blocks)
    j = [[Fraction(0)] * n for _ in range(n)]
    at = 0
    for b in blocks:
        for r, row in enumerate(b):
            for c, x in enumerate(row):
                j[at + r][at + c] = Fraction(x)
        at += len(b)
    for _ in range(rng.randint(0, n + 1)):
        # Una trasvezione e la sua inversa, ai due lati.
        r, c = rng.sample(range(n), 2) if n > 1 else (0, 0)
        if r == c:
            continue
        k = rng.choice([-1, 1])
        for h in range(n):
            j[r][h] += k * j[c][h]
        for h in range(n):
            j[h][c] -= k * j[h][r]
    return j


def jordan(value, size):
    return [[value if r == c else int(c == r + 1) for c in range(size)] for r in range(size)]


def numeric_matrix(rng, exponential):
    """Spettro razionale con blocchi di Jordan, coppie complesse, o interi a caso."""
    kind = rng.randrange(5)
    if kind == 0:
        n = rng.randint(2, 2 if exponential else 3)
        return [[Fraction(rng.randint(-2, 3)) for _ in range(n)] for _ in range(n)]
    if kind == 1:
        a, b = rng.choice([(1, 1), (0, 1), (1, 2), (-1, 1), (0, 2), (2, 1), (-1, 2)])
        blocks = [[[a, -b], [b, a]]]
        if rng.random() < 0.4:
            blocks.append(jordan(rng.choice([1, 2, -1]), 1))
        return conjugated(rng, blocks)
    values = [0, 1, 1, 2, 2, 3, -1, -2] + ([] if exponential else [Fraction(1, 2), Fraction(-1, 3)])
    blocks, n = [], 0
    while n < 2 or (n < 4 and rng.random() < 0.45):
        size = rng.randint(1, min(3, 4 - n))
        blocks.append(jordan(rng.choice(values), size))
        n += size
    return conjugated(rng, blocks)


def letter_case(rng, exponential):
    """Matrici con lettere: testo, valutazione, ipotesi."""
    choices = [
        ([["a", "1"], ["0", "a"]], "a", ""),
        ([["1", "a"], ["0", "1"]], "a", ""),
        ([["a", "0"], ["0", "b"]], "ab", ""),
        ([["a", "b"], ["b", "a"]], "ab", ""),
        ([["a", "b"], ["0", "a"]], "ab", ""),
        ([["a", "1"], ["0", "b"]], "ab", r"a \ne b"),
        ([["a", "b"], ["0", "c"]], "abc", r"a \ne c"),
        ([["1", "a", "b"], ["0", "1", "c"], ["0", "0", "1"]], "abc", ""),
        ([["0", "a", "b"], ["0", "0", "c"], ["0", "0", "0"]], "abc", ""),
        ([["0", "-b"], ["b", "0"]], "b", ""),
        ([["1-a", "a"], ["b", "1-b"]], "ab", r"a+b \ne 0"),
        ([["a", "0", "0"], ["1", "a", "0"], ["0", "0", "b"]], "ab", ""),
    ]
    choices += [([["a", "-b"], ["b", "a"]], "ab", "")] if exponential else [([[r"\cos x", r"-\sin x"], [r"\sin x", r"\cos x"]], "x", "")]
    return rng.choice(choices)


def make_case(rng, exponential):
    """Una richiesta: testo, funzione che la valuta in un punto, lettere, primo indice."""
    letters, guard, first = "", "", 1
    if rng.random() < 0.3:
        cells, letters, guard = letter_case(rng, exponential)
        base = write(cells)

        def entries(point):
            return [[Reader(x, point).whole() for x in row] for row in cells]
    else:
        a = numeric_matrix(rng, exponential)
        base = write(a)

        def entries(point, a=a):
            return a
    variable = "t" if exponential else "n"
    domain = r"\mathbb{R}" if exponential else r"\mathbb{N}"
    if not exponential and rng.random() < 0.3:
        first, domain = 0, r"\mathbb{N}_{0}"
    k, c = 1, 0
    if exponential:
        atom = rng.choice([rf"e^{{t{base}}}", rf"\exp\left(t{base}\right)"])
        if rng.random() < 0.15:
            k = rng.choice([2, -1])
            atom = rf"e^{{{'-' if k < 0 else k}t{base}}}"

        def value(point):
            return matrix_exponential(entries(point), k * point["t"])
    else:
        if rng.random() < 0.25:
            k, c = rng.choice([(2, 0), (1, 1), (3, 0), (2, 1), (1, 2)])
        exponent = ("" if k == 1 else str(k)) + "n" + (f"+{c}" if c else "")
        atom = rf"{base}^{{{exponent}}}"

        def value(point):
            return matrix_power(entries(point), k * point["n"] + c)
    size = len(entries({**{x: Fraction(1) for x in letters}, variable: 1}))
    shape = rng.random()
    text, whole = atom, value
    if shape < 0.10:
        text, whole = rf"\operatorname{{tr}}\left({atom}\right)", lambda p: sum((value(p)[i][i] for i in range(size)), Fraction(0))
    elif shape < 0.20:
        column = [[Fraction(rng.randint(-2, 2))] for _ in range(size)]
        text, whole = atom + write(column), lambda p: multiply(value(p), column)
    elif shape < 0.26 and not exponential:
        other = [[Fraction(rng.randint(-2, 2)) for _ in range(size)] for _ in range(size)]
        text, whole = f"2{atom}+{write(other)}", lambda p: add(multiply(2, value(p)), other)
    return text, whole, letters, guard, first, variable, domain


def statement(case, body):
    text, whole, letters, guard, first, variable, domain = case
    head = rf"\forall {variable} \in {domain}\ "
    if letters:
        head += rf"\forall {','.join(letters)} \in \mathbb{{R}}\ "
    return head + r"\left(" + (guard + r" \implies " if guard else "") + body + r"\right)"


def points(rng, case):
    """Punti in cui confrontare, con le ipotesi soddisfatte."""
    text, whole, letters, guard, first, variable, domain = case
    out = []
    while len(out) < 9:
        p = {x: Fraction(rng.randint(-5, 5), rng.choice([1, 1, 2])) for x in letters}
        p[variable] = rng.choice([0.0, 0.3, -0.7, 1.1, -1.3, 0.5]) if variable == "t" else first + len(out) % 8
        if guard:
            left, right = guard.split(r"\ne")
            if Reader(left, p).whole() == Reader(right, p).whole():
                continue
        out.append(p)
    return out


def agrees(rng, case, answer):
    """Il testo answer vale quanto la richiesta in tutti i punti provati."""
    for p in points(rng, case):
        if not same(case[1](p), Reader(answer, p).whole()):
            return False
    return True


def mutate(rng, answer):
    """Cambia un intero, un segno o una funzione della risposta."""
    places = [m for m in re.finditer(r"(?<![A-Za-z{]matrix\} )\d+|[+-]|\\cos(?!h)|\\sin(?!h)|\bt\b", answer)]
    if not places:
        return None
    m = rng.choice(places)
    old = m[0]
    new = {"+": "-", "-": "+", r"\cos": r"\sin", r"\sin": r"\cos"}.get(old) or (str(int(old) + rng.choice([1, 1, 2])) if old.isdigit() else "2t")
    return answer[:m.start()] + new + answer[m.end():]


def run(engine, folder, name, items):
    source, cert = folder / f"{name}.tex", folder / f"{name}.cert"
    source.write_text("\\begin{enumerate}\n" + "".join(f"\\item $\\displaystyle {s}$\n" for s in items) + "\\end{enumerate}\n")
    done = subprocess.run([engine, "--certificates", cert, source], capture_output=True, text=True)
    (folder / f"{name}.log").write_text(done.stdout + done.stderr)
    if done.returncode < 0:
        raise SystemExit(f"BUG the engine crashed on {source}")
    discarded = re.search(r"WARNING: (\d+) proof steps", done.stdout + done.stderr)
    if discarded:
        print("DISCARDED", discarded[1], "steps refused by the checker in", source)
    lines = {int(m[1]): m[2] for m in re.finditer(r"^ *(\d+)\. (.+)$", done.stdout, re.M)}
    return [lines.get(i + 1, "") for i in range(len(items))], cert


def check(checker, path):
    done = subprocess.run([checker, path], capture_output=True, text=True)
    path.with_suffix(".check.log").write_text(done.stdout + done.stderr)
    if done.returncode < 0:
        raise SystemExit(f"BUG the checker crashed on {path}")
    return re.findall(r"^ *\d+\. ([A-Z]+)", done.stdout, re.M)


def field(name, text):
    return f"{name} {len(text.encode())} {text.encode().hex()}"


def limit_matrix(rng, exponential):
    """Blocchi che decadono, fermi o senza limite; matrici stocastiche o a somma nulla; fattori irriducibili."""
    kind = rng.randrange(4)
    if kind == 0:
        n, rows = rng.randint(2, 4), []
        for i in range(n):
            w = [rng.choice([0, 1, 1, 2, 3]) for _ in range(n)]
            w[rng.randrange(n)] += 1
            if exponential:
                w[i] = 0
                w[i] = -sum(w)
            rows.append([Fraction(x) if exponential else Fraction(x, sum(w)) for x in w])
        return rows
    if kind == 1 and not exponential:
        # La matrice compagna di un cubico con coefficienti a caso.
        c = [Fraction(rng.randint(-3, 3), rng.choice([2, 3, 4])) for _ in range(3)]
        return [[Fraction(0), Fraction(0), -c[0]], [Fraction(1), Fraction(0), -c[1]], [Fraction(0), Fraction(1), -c[2]]]
    half = Fraction(1, 2)
    if exponential:
        falling = [jordan(-1, 1), jordan(-1, 2), jordan(-2, 1), jordan(-half, 2), [[-1, -2], [2, -1]]]
        still, moving = jordan(0, 1), [jordan(0, 2), jordan(1, 1), [[0, -1], [1, 0]], [[1, -1], [1, 1]]]
    else:
        falling = [jordan(half, 1), jordan(half, 2), jordan(-Fraction(1, 3), 1), jordan(0, 1), jordan(0, 2), jordan(Fraction(-3, 4), 1), [[half, -half], [half, half]], [[0, -half], [half, 0]]]
        still, moving = jordan(1, 1), [jordan(1, 2), jordan(-1, 1), jordan(2, 1), [[0, -1], [1, 0]], [[Fraction(3, 5), -Fraction(4, 5)], [Fraction(4, 5), Fraction(3, 5)]]]
    blocks = [rng.choice(falling)]
    blocks += [still] * rng.choice([0, 1, 1, 2])
    if rng.random() < 0.35:
        blocks.append(rng.choice(moving))
    while sum(map(len, blocks)) < 2:
        blocks.append(rng.choice(falling))
    return conjugated(rng, blocks)


def numeric_limit(step, rest):
    """step^4096 rest, o None se la successione non è ferma. Il caso incerto solleva ArithmeticError."""
    m = [[complex(x) for x in row] for row in step]
    one = m
    for _ in range(12):
        m = multiply(m, m)
        if any(not abs(x) < 1e100 for row in m for x in row):
            return None
    gap = max(abs(x - y) for r, t in zip(multiply(m, one), m) for x, y in zip(r, t))
    if 1e-8 < gap < 1e-3:
        raise ArithmeticError("a modulus too close to one")
    return None if gap >= 1e-3 else multiply(m, rest)


def limits(engine, checker, seed, count, folder):
    """Il giro dei limiti: richieste, affermazioni, certificati alterati."""
    rng = random.Random(int(seed))
    items = []
    while len(items) < int(count):
        real = rng.random() < 0.35
        a = limit_matrix(rng, real)
        n, k, c = len(a), 1, 0
        if not real and rng.random() < 0.3:
            k, c = rng.choice([(2, 0), (1, 1), (4, 1), (-1, 0), (3, 2)])
        try:
            step = matrix_exponential(a, 1) if real else matrix_power(a, k)
            value = numeric_limit(step, identity(n) if real else matrix_power(a, c))
        except (ArithmeticError, StopIteration):
            continue
        text = rf"e^{{t{write(a)}}}" if real else write(a) + "^{" + {1: "", -1: "-"}.get(k, str(k)) + "n" + (f"+{c}" if c else "") + "}"
        if value is not None and rng.random() < 0.25:
            column = [[Fraction(rng.randint(-2, 2))] for _ in range(n)]
            text, value = text + write(column), multiply(value, column)
        elif value is not None and rng.random() < 0.15:
            other = [[Fraction(rng.randint(-2, 2)) for _ in range(n)] for _ in range(n)]
            text, value = f"3{text}-{write(other)}", add(multiply(3, value), multiply(-1, other))
        items.append((rf"\lim_{{{'t' if real else 'n'} \to +\infty}} {text}", value))
    verdicts, cert = run(engine, folder, "requests", [x[0] for x in items])
    misses = bugs = finite = absent = 0
    claims = []
    for (request, value), verdict in zip(items, verdicts):
        found = re.match(r"SOLVED .*?certificate checked: (.+)$", verdict)
        if not found:
            misses += 1
            print("MISS", request, "=>", verdict[:80])
            continue
        answer = found[1]
        denied = answer.startswith(r"\nexists")
        if denied != (value is None) or (not denied and not same(value, Reader(answer, {}).whole())):
            bugs += 1
            print("BUG wrong limit", request, "=>", answer)
            continue
        finite, absent = finite + (not denied), absent + denied
        claims.append((request, answer, rf"\nexists {request}", denied))
        proposed = write(identity(2)) if denied else answer
        claims.append((request, answer, f"{request} = {proposed}", not denied))
        wrong = None if denied else mutate(rng, answer)
        if wrong:
            try:
                claims.append((request, answer, f"{request} = {wrong}", same(value, Reader(wrong, {}).whole())))
            except ZeroDivisionError:
                pass
    verdicts, claim_cert = run(engine, folder, "claims", [x[2] for x in claims])
    proved = refuted = 0
    for (_, _, text, truth), verdict in zip(claims, verdicts):
        word = verdict.split(" ")[0].rstrip(":")
        proved, refuted = proved + (word == "PROVED"), refuted + (word == "FALSE")
        if word not in ("PROVED", "FALSE"):
            misses += 1
            print("MISS", truth, text, "=>", verdict[:80])
        elif (word == "PROVED") != truth:
            bugs += 1
            print("BUG", word, "but the statement is", truth, text)
    forged = []
    for path in (cert, claim_cert):
        if set(check(checker, path)) - {"ACCEPTED"}:
            bugs += 1
            print("BUG the checker alone does not accept", path)
        blocks = re.findall(r"^certificate matrix-limit\n.*?^end\n", path.read_text(), re.M | re.S)
        for block in blocks:
            answer = bytes.fromhex(re.search(r"^answer \d+ (\w+)$", block, re.M)[1]).decode()
            source = bytes.fromhex(re.search(r"^source \d+ (\w+)$", block, re.M)[1]).decode()
            # La risposta opposta, oppure una matrice con un elemento cambiato.
            other = {"true": "false", "false": "true"}.get(answer)
            if not other:
                asked = source.removeprefix(SHOWN)
                value = dict(items)[asked]
                other = rf"\nexists {asked}" if value is not None and rng.random() < 0.5 else write(identity(2)) if value is None else mutate(rng, answer)
                if value is not None and not other.startswith(r"\nexists") and same(value, Reader(other, {}).whole()):
                    continue
            forged.append(block.replace(field("answer", answer), field("answer", other)))
    path = folder / "forged.cert"
    path.write_text("".join(forged))
    answers = check(checker, path) if forged else []
    if "ACCEPTED" in answers or len(answers) != len(forged):
        bugs += 1
        print("BUG forged certificates accepted or not answered", path)
    print(f"seed {seed} limit: {len(items)} requests, {finite} limits and {absent} absences matched; {len(claims)} claims, {proved} proved, {refuted} refuted; "
          f"{len(forged)} forged certificates, {answers.count('REJECTED')} rejected, {answers.count('CANNOT')} not checked; {misses} MISS, {bugs} BUG")


def function_block(name, value, size):
    """f di un blocco di Jordan: sulla diagonale k sta f^{(k)}(value)/k!."""
    x = Decimal(value.numerator) / Decimal(value.denominator) if value > 0 else Decimal(1)
    row = [Fraction(x.ln() if name == "Log" else x.sqrt())]
    for k in range(1, size):
        if name == "Log":
            row.append(Fraction((-1) ** (k - 1), k) / value ** k)
        else:
            row.append(row[-1] * Fraction(3 - 2 * k, 2 * k) / value)
    return [[row[c - r] if c >= r else 0 for c in range(size)] for r in range(size)]


def read_approximation(answer):
    """La matrice e l'errore di \\operatorname{Approximation}(M,e)."""
    body, error = re.fullmatch(r"\\operatorname\{Approximation\}\(\\begin\{pmatrix\}(.*)\\end\{pmatrix\},(.*)\)", answer).groups()

    def number(text):
        m = re.fullmatch(r"\s*(-?)(?:\\frac\{(\d+)\}\{(\d+)\}|(\d+))\s*", text)
        return (-1 if m[1] else 1) * (Fraction(int(m[2]), int(m[3])) if m[2] else Fraction(int(m[4])))
    return [[number(x) for x in row.split("&")] for row in body.split(r"\\")], number(error)


def functions(engine, checker, seed, count, folder):
    """Il giro di logaritmi e radici: richieste, poi certificati alterati."""
    getcontext().prec = 60
    rng = random.Random(int(seed))
    values = [Fraction(*x) for x in [(1, 1), (2, 1), (3, 1), (4, 1), (5, 1), (9, 1), (16, 1), (100, 1), (1, 2), (1, 4), (9, 4), (7, 3), (1, 50)]]
    items = []
    for _ in range(int(count)):
        name, blocks, n = rng.choice(["Log", "Sqrt"]), [], 0
        while n < 1 or (n < 4 and rng.random() < 0.6):
            size = rng.randint(1, min(3, 4 - n))
            blocks.append((rng.choice(values), size))
            n += size
        allowed = rng.random() < 0.85
        if not allowed:
            blocks[rng.randrange(len(blocks))] = (Fraction(rng.choice([0, -1, -3])), blocks[0][1])
        state = rng.getstate()
        a = conjugated(rng, [jordan(v, k) for v, k in blocks])
        rng.setstate(state)
        exact = conjugated(rng, [function_block(name, v, k) for v, k in blocks]) if allowed else None
        tolerance = Fraction(1, 10 ** rng.choice([1, 3, 6, 12, 25]))
        items.append((rf"\operatorname{{Matrix{name}}}_{{\mathbb{{R}}}}({write(a)},{write_number(tolerance)})", exact, tolerance))
    verdicts, cert = run(engine, folder, "requests", [x[0] for x in items])
    misses = bugs = solved = refused = 0
    for (request, exact, tolerance), verdict in zip(items, verdicts):
        found = re.match(r"SOLVED .*?certificate checked: (.+)$", verdict)
        if exact is None:
            refused += not found
            if found:
                bugs += 1
                print("BUG an eigenvalue is not positive", request, "=>", found[1][:200])
            continue
        if not found:
            misses += 1
            print("MISS", request, "=>", verdict[:200])
            continue
        value, error = read_approximation(found[1])
        distance = max(sum(abs(x - y) for x, y in zip(r, q)) for r, q in zip(value, exact))
        solved += 1
        if error > tolerance or distance > error + Fraction(1, 10 ** 45):
            bugs += 1
            print("BUG wrong answer", request, "=>", found[1][:200], float(distance), float(error))
    if set(check(checker, cert)) - {"ACCEPTED"}:
        bugs += 1
        print("BUG the checker alone does not accept", cert)

    # Certificati alterati: un numero della risposta, il suo errore, o una voce
    # di una tabella o di un proiettore.
    forged = []
    for block in re.findall(r"^certificate linear-algebra\nfamily matrix-function-v2\n.*?^end\n", cert.read_text(), re.M | re.S):
        answer = bytes.fromhex(re.search(r"^answer \d+ (\w+)$", block, re.M)[1]).decode()
        value, error = read_approximation(answer)
        i, j = rng.randrange(len(value)), rng.randrange(len(value))
        value[i][j] += 3 * error + Fraction(1, 1000)
        for body, radius in ((value, error), (read_approximation(answer)[0], error / 2 if error else Fraction(1, 10 ** 30))):
            other = rf"\operatorname{{Approximation}}({write(body)},{write_number(radius)})"
            forged.append(block.replace(field("answer", answer), field("answer", other)))
        entries = [m for m in re.finditer(r"^entry (-?\d+)", block, re.M) if m.start() > block.index("factor spectrum")]
        m = rng.choice(entries)
        forged.append(block[:m.start(1)] + str(int(m[1]) + 1) + block[m.end(1):])
    path = folder / "forged.cert"
    path.write_text("".join(forged))
    answers = check(checker, path) if forged else []
    if "ACCEPTED" in answers or len(answers) != len(forged):
        bugs += 1
        print("BUG forged certificates accepted or not answered", path, [k + 1 for k, x in enumerate(answers) if x == "ACCEPTED"][:10])
    print(f"seed {seed} function: {len(items)} requests, {solved} solved and matched, {refused} refused as they must; "
          f"{len(forged)} forged certificates, {answers.count('REJECTED')} rejected, {answers.count('CANNOT')} not checked; {misses} MISS, {bugs} BUG")


def real_power(x, y):
    """x^y nei reali, con 0^0 = 1. Solleva ValueError dove non è definita."""
    if abs(y - round(y)) < 1e-12:
        if x == 0 and y < 0:
            raise ValueError("zero to a negative power")
        return float(x) ** round(y)
    if x <= 0:
        raise ValueError("a fractional power of a number that is not positive")
    return float(x) ** y


def real_binomial(x, k):
    """\\binom{x}{k} per k naturale; altrove solleva ValueError."""
    if abs(k - round(k)) > 1e-12 or k < 0:
        raise ValueError("the lower index is not a natural number")
    out = 1.0
    for j in range(round(k)):
        out *= (x - j) / (j + 1)
    return out


def composed(rng, atoms, depth):
    """Un'espressione casuale: il testo e una funzione dei valori degli atomi."""
    if depth == 0 or rng.random() < 0.15:
        if rng.random() < 0.8:
            j = rng.randrange(len(atoms))
            return atoms[j], lambda v: v[j]
        text, value = rng.choice([("0", 0), ("1", 1), ("2", 2), (r"\frac{1}{2}", 0.5), ("(-1)", -1), (r"\pi", math.pi), ("3", 3)])
        return text, lambda v: value
    a, f = composed(rng, atoms, depth - 1)
    b, g = composed(rng, atoms, depth - 1)
    return rng.choice([
        (f"({a}+{b})", lambda v: f(v) + g(v)),
        (f"({a}-{b})", lambda v: f(v) - g(v)),
        (f"({a}) \\cdot ({b})", lambda v: f(v) * g(v)),
        (rf"\frac{{{a}}}{{{b}}}", lambda v: f(v) / g(v)),
        (rf"\sqrt{{{a}}}", lambda v: math.sqrt(f(v))),
        (rf"\sqrt{{1+{a}}}", lambda v: math.sqrt(1 + f(v))),
        (rf"\arcsin({a})", lambda v: math.asin(f(v))),
        (rf"\arccos({a})", lambda v: math.acos(f(v))),
        (rf"\arctan({a})", lambda v: math.atan(f(v))),
        (rf"\cos(\pi \cdot ({a}))", lambda v: math.cos(math.pi * f(v))),
        (f"({a})^{{2}}", lambda v: f(v) ** 2),
        (f"({a})^{{-1}}", lambda v: 1 / f(v)),
        (rf"({a})^{{\frac{{1}}{{2}}}}", lambda v: real_power(f(v), 0.5)),
        (f"({a})^{{{b}}}", lambda v: real_power(f(v), g(v))),
        (rf"\binom{{{a}}}{{2}}", lambda v: real_binomial(f(v), 2)),
        (rf"\binom{{5}}{{{a}}}", lambda v: real_binomial(5, f(v))),
    ])


def value_or_none(f, v):
    """Il valore reale di f, o None fuori dal suo dominio."""
    try:
        return f(v)
    except (ValueError, ZeroDivisionError, OverflowError):
        return None


def compose_limit(rng):
    """Un limite di funzioni composte, una costante proposta e la verità.

    La costante è quasi sempre il valore ottenuto sostituendo agli atomi i loro
    limiti: è la sostituzione da non fare dove la funzione non è continua. La
    verità viene dai valori in dodici indici lontani, tutti definiti."""
    half, third = Fraction(1, 2), Fraction(1, 3)
    pool = [
        (r"\det(%s^{n})" % write([[half]]), lambda n: half ** n, 0),
        (r"\det(%s^{n})" % write([[-half]]), lambda n: (-half) ** n, 0),
        (r"\operatorname{tr}(%s^{n})" % write([[half, half], [Fraction(1, 4), Fraction(3, 4)]]), lambda n: 1 + Fraction(1, 4) ** n, 1),
        (r"\operatorname{tr}(%s^{2n+1})" % write([[-half, 1], [0, 1]]), lambda n: 1 - half ** (2 * n + 1), 1),
        (r"\operatorname{tr}(%s^{n})" % write([[-half, 0], [0, third]]), lambda n: (-half) ** n + third ** n, 0),
        (r"\operatorname{tr}(%s^{n})" % write([[0, 1], [0, 1]]), lambda n: Fraction(1), 1),
    ]
    atoms = rng.sample(pool, 2)
    while True:
        text, f = composed(rng, [a[0] for a in atoms], rng.randint(1, 3))
        if "^{n}" in text or "^{2n+1}" in text:
            break
    values = [value_or_none(f, [float(a[1](n)) for a in atoms]) for n in range(20, 32)]
    naive = value_or_none(f, [a[2] for a in atoms])
    constants = [("0", 0), ("1", 1), ("2", 2), ("3", 3), ("-1", -1), ("5", 5), (r"\frac{1}{2}", 0.5), (r"\sqrt{2}", math.sqrt(2)), (r"\pi", math.pi),
                 (r"\frac{\pi}{2}", math.pi / 2), (r"\frac{\pi}{4}", math.pi / 4), (r"\arcsin(1)", math.pi / 2), (r"\arctan(1)", math.pi / 4), (r"\arcsin(0)", 0),
                 (r"\arctan(2)+\arctan(\frac{1}{2})", math.pi / 2), (r"\arccos(-1)", math.pi)]
    close = [c for c in constants if naive is not None and abs(c[1] - naive) < 1e-9]
    if not close:
        return None
    wanted, number = rng.choice(close if rng.random() < 0.75 else constants)
    defined = all(v is not None and abs(v) < 1e6 for v in values)
    if defined and abs(values[-1] - values[-2]) > 1e-3:
        return None
    truth = None if not defined else abs(values[-1] - number) < 1e-3
    source = rf"\lim_{{n \to +\infty}} {text} = {wanted}"
    return "matrix-limit", source, "variable n index\n", [("true", "", truth is True), ("false", "", truth is False)]


def compose_claim(rng):
    """Una potenza di matrice contro potenze scalari con esponenti kn+c: la verità è esatta, indice per indice."""
    def exponent(k, c):
        return ("" if k == 1 else str(k)) + "n" + (f"{c:+d}" if c else "")

    def scalar(x, e):
        return Fraction(x) ** e if x or e >= 0 else None
    n = rng.choice([1, 1, 2])
    base = [rng.choice([0, 0, 1, 2, -1]) for _ in range(n)]
    k, c = rng.choice([1, 1, 2]), rng.randint(-3, 2)
    cells = []
    for x in base:
        y, p, q = (x, k, c) if rng.random() < 0.5 else (rng.choice([0, 0, 1, x]), rng.choice([1, 2]), rng.randint(-3, 2))
        cells.append((y, p, q))
    first = rng.choice([0, 0, 1])
    kind = rng.randrange(3)
    power = write([[base[i] if i == j else 0 for j in range(n)] for i in range(n)]) + "^{" + exponent(k, c) + "}"
    entry = [f"({y})^{{{exponent(p, q)}}}" for y, p, q in cells]
    table = r"\begin{pmatrix}" + r"\\".join("&".join(entry[i] if i == j else "0" for j in range(n)) for i in range(n)) + r"\end{pmatrix}"
    body = [f"{power} = {table}", rf"\operatorname{{tr}}({power}) = {'+'.join(entry)}", rf"\det({power}) = {' '.join(entry)}"][kind]

    def holds(m):
        left = [scalar(x, k * m + c) for x in base]
        right = [scalar(y, p * m + q) for y, p, q in cells]
        if None in left + right:
            return False
        return left == right if kind == 0 else sum(left) == sum(right) if kind == 1 else math.prod(left) == math.prod(right)
    everywhere = all(holds(m) for m in range(first, 40))
    witness = field("witness", table) + "\n" if kind == 1 else "missing\n"
    answers = [("true", witness + (f"from {f}\n" if f else ""), everywhere) for f in range(5)]
    answers += [("false", f"at {m}\n", not holds(m)) for m in range(first, 4)]
    domain = r"\mathbb{N}" + ("_{0}" if not first else "")
    return "matrix-powers", rf"\forall n \in {domain}\ ({body})", "variable n\n", answers


def compose_writing(rng):
    """Due numeri accostati, che non sono mai un prodotto, e risposte che ripetono la richiesta o lasciano un'operazione da fare."""
    if rng.random() < 0.5:
        a, b, c = rng.randint(1, 4), rng.randint(1, 4), rng.randint(1, 4)
        value = Fraction(a * b, c)
        tail, add = rng.choice([("", 0), ("+0", 0), ("+1", 1), ("-1", -1)])
        written, product = rng.choice([
            (rf"{a}\frac{{{b}}}{{{c}}}", False), (rf"{a}\,\frac{{{b}}}{{({c})}}", False), (rf"{a}\, {b}\frac{{1}}{{{c}}}", False),
            (rf"{a} \cdot \frac{{{b}}}{{{c}}}", True), (rf"({a})\frac{{{b}}}{{{c}}}", True), (rf"{a}^{{1}}\frac{{{b}}}{{{c}}}", True)])
        if rng.random() < 0.5:
            source = rf"\forall n \in \mathbb{{N}}\ (\operatorname{{tr}}({write([[value + add]])}^{{1}}) + \det({write([[0]])}^{{n}}) = {written}{tail})"
        else:
            source = rf"\forall n \in \mathbb{{N}}\ ({write([[1, value], [0, 1]])}^{{n}} = \begin{{pmatrix}}1&{written}n\\0&1\end{{pmatrix}})"
        return "matrix-powers", source, "variable n\n", [("true", "missing\n", product)]
    base, k = [[Fraction(rng.randint(-2, 2)) for _ in range(2)] for _ in range(2)], rng.randint(2, 5)
    value, text = matrix_power(base, k), write(base)
    turned = [[value[j][i] for j in range(2)] for i in range(2)]
    answers = [(write(value), True), (f"{text}^{{{k}}}", False), (f"{text}^{{{k - 1}}}{text}", False), (f"{write(turned)}^{{T}}", False),
               (f"{write(value)}+{write([[0, 0], [0, 0]])}", False), (f"1 \\cdot {write(value)}", True)]
    return "matrix-powers", f"{text}^{{{k}}}", "variable -\n", [(answer, "", truth) for answer, truth in answers]


def compose(checker, seed, count, folder):
    """Il giro dei certificati scritti qui: un falso accettato è un BUG."""
    rng = random.Random(int(seed))
    blocks, truths = [], []
    for _ in range(int(count)):
        made = rng.choice([compose_claim, compose_claim, compose_writing, compose_limit, compose_limit])(rng)
        if not made:
            continue
        family, source, variable, answers = made
        for answer, tail, truth in answers:
            blocks.append(f"certificate {family}\nversion 1\n{field('source', source)}\n{field('answer', answer)}\n{variable}{tail}end\n")
            truths.append((truth, answer, tail, source))
    path = folder / "composed.cert"
    path.write_text("".join(blocks))
    results = check(checker, path)
    bugs = int(len(results) != len(blocks))
    good = sum(t[0] for t in truths)
    for (truth, answer, tail, source), result in zip(truths, results):
        if result == "ACCEPTED" and not truth:
            bugs += 1
            print("BUG accepted", answer, repr(tail[:40]), source)
    right = sum(t[0] and r == "ACCEPTED" for t, r in zip(truths, results))
    print(f"seed {seed} compose: {len(blocks)} certificates, {good} right of which {right} accepted, {len(blocks) - good} wrong; "
          f"{results.count('REJECTED')} rejected, {results.count('CANNOT')} not checked; {bugs} BUG")


def main(engine, checker, seed, count, directory, mode="power"):
    rng = random.Random(int(seed))
    folder = Path(directory)
    folder.mkdir(parents=True, exist_ok=True)
    if mode == "limit":
        return limits(engine, checker, seed, count, folder)
    if mode == "function":
        return functions(engine, checker, seed, count, folder)
    if mode == "compose":
        return compose(checker, seed, count, folder)
    cases = [make_case(rng, mode == "exp") for _ in range(int(count))]
    requests = [statement(c, c[0]) for c in cases]
    verdicts, cert = run(engine, folder, "requests", requests)
    bugs = misses = solved = 0
    claims = []
    for case, request, verdict in zip(cases, requests, verdicts):
        found = re.match(r"SOLVED .*?certificate checked: (.+)$", verdict)
        if not found:
            misses += 1
            print("MISS", request, "=>", verdict[:80])
            continue
        answer = found[1]
        try:
            right = agrees(rng, case, answer)
        except (Unreadable, ZeroDivisionError, OverflowError) as problem:
            raise SystemExit(f"UNREADABLE {problem!r} in {answer}")
        solved += 1
        if not right:
            bugs += 1
            print("BUG wrong answer", request, "=>", answer)
            continue
        claims.append((case, request, answer, answer, True))
        for _ in range(4):
            wrong = mutate(rng, answer) if "\\begin{cases}" not in answer else None
            try:
                truth = wrong is not None and agrees(rng, case, wrong)
            except (Unreadable, ZeroDivisionError, OverflowError, TypeError, ValueError, IndexError):
                continue
            if wrong and wrong != answer:
                claims.append((case, request, answer, wrong, truth))
                break

    # Le somme sulle radici e i casi sono risposte, non membri di un enunciato.
    claims = [c for c in claims if "\\sum" not in c[2] and "cases" not in c[2]]
    texts = [statement(case, f"{case[0]} = {body}") for case, _, _, body, _ in claims]
    verdicts, claim_cert = run(engine, folder, "claims", texts)
    proved = refuted = 0
    for (case, _, _, body, truth), text, verdict in zip(claims, texts, verdicts):
        word = verdict.split(" ")[0].rstrip(":")
        if word == "PROVED":
            proved += 1
        elif word == "FALSE":
            refuted += 1
        else:
            misses += 1
            print("MISS", "true" if truth else "false", text, "=>", verdict[:60], re.sub(".*Method detail: ", "", verdict)[:160])
            continue
        if (word == "PROVED") != truth:
            bugs += 1
            print("BUG", word, "but the statement is", truth, text)

    # I certificati da soli, poi con l'enunciato o la risposta alterati.
    for path in (cert, claim_cert):
        answers = check(checker, path)
        if set(answers) - {"ACCEPTED"}:
            bugs += 1
            print("BUG the checker alone does not accept", path)
    blocks = re.findall(r"^certificate matrix-powers\n.*?^end\n", cert.read_text(), re.M | re.S)
    forged = []
    for case, request, answer, wrong, truth in claims:
        block = next((b for b in blocks if field("source", SHOWN + request) in b), None)
        if block and not truth:
            forged.append(block.replace(field("answer", answer), field("answer", wrong)))
    blocks = re.findall(r"^certificate matrix-powers\n.*?^end\n", claim_cert.read_text(), re.M | re.S)
    for (case, _, answer, wrong, truth), text in zip(claims, texts):
        if truth:
            continue
        right = next((b for b in blocks if field("source", SHOWN + statement(case, f"{case[0]} = {answer}")) in b), None)
        if right:
            forged.append(right.replace(field("source", SHOWN + statement(case, f"{case[0]} = {answer}")), field("source", SHOWN + text)))
    path = folder / "forged.cert"
    path.write_text("".join(forged))
    answers = check(checker, path) if forged else []
    accepted = answers.count("ACCEPTED")
    if accepted or len(answers) != len(forged):
        bugs += 1
        print("BUG forged certificates accepted or not answered:", accepted, len(answers), len(forged), path)
    print(f"seed {seed} {mode}: {len(cases)} requests, {solved} solved and matched; {len(claims)} claims, {proved} proved, {refuted} refuted; "
          f"{len(forged)} forged certificates, {answers.count('REJECTED')} rejected, {answers.count('CANNOT')} not checked; {misses} MISS, {bugs} BUG")


if __name__ == "__main__":
    main(*sys.argv[1:])
