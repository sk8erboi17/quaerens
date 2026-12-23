r"""Controlli indipendenti delle matrici con costanti irrazionali, trascendenti
e funzioni di una lettera reale (capitoli 300 e 301).

Uso: python3 -I tools/fuzz/fuzz_mirr.py MOTORE CHECKER SEME CASI CARTELLA [FAMIGLIA]

FAMIGLIA: algebraic, transcendental, function, locus, oppure all (il valore
iniziale).

L'oracolo non usa il motore: rilegge la richiesta e la risposta con un proprio
lettore e le valuta con 60 cifre decimali (radici, coseni e logaritmi sono
calcolati qui). Un'uguaglianza che fallisce oltre 10^-35 è un errore certo. Il
rango, gli autovalori e la segnatura sono ricalcolati con i numeri; la soglia
10^-25 separa gli zeri dalle quantità piccole delle entrate generate. Per la
famiglia locus l'oracolo rilegge l'insieme scritto e lo confronta con la
condizione negli estremi, ai loro lati, a metà fra due estremi e in punti a
caso; un quantificatore si controlla su una griglia, con i cambi di segno.

La lettera reale cambia nome da una richiesta all'altra, anche e, i, I, T:
legata, perde il significato fisso, e la costante si scrive \mathrm{e}. I conti
dell'oracolo restano nella lettera t.

Ogni certificato viene poi alterato, nella risposta o nella sorgente, lasciando
coerenti atomi e testimoni. Se l'oracolo dice che l'enunciato alterato è falso,
il checker non deve accettarlo.

BUG: una risposta falsa, un verdetto sbagliato o un certificato falso accettato.
SUSPECT: l'oracolo non sa leggere la risposta.
"""

import random
import re
import subprocess
import sys
from decimal import Decimal as D, getcontext
from pathlib import Path

getcontext().prec = 70
SMALL, SPLIT = D(10) ** -35, D(10) ** -25


def arctan_inverse(n):
    total, power, k = D(0), D(1) / n, 0
    while abs(power) > D(10) ** -75:
        total += power / (2 * k + 1) * (-1) ** k
        power /= n * n
        k += 1
    return total


PI = 4 * (4 * arctan_inverse(5) - arctan_inverse(239))


def cosine(x):
    """Serie di Taylor dopo la riduzione modulo 2 pi."""
    x -= (x / (2 * PI)).to_integral_value() * 2 * PI
    total, term, k = D(0), D(1), 0
    while abs(term) > D(10) ** -75:
        total += term
        k += 2
        term *= -x * x / (k * (k - 1))
    return total


def arctangent(x):
    """Tre dimezzamenti dell'angolo, poi la serie."""
    for _ in range(3):
        x /= 1 + (1 + x * x).sqrt()
    total, power, k = D(0), x, 0
    while abs(power) > D(10) ** -75:
        total += power / (2 * k + 1) * (-1) ** k
        power *= x * x
        k += 1
    return 8 * total


def arcsine(x): return (PI / 2).copy_sign(x) if abs(x) == 1 else arctangent(x / (1 - x * x).sqrt())


class Z:
    """Un numero complesso con due Decimal."""

    def __init__(self, re_, im=0):
        self.re, self.im = D(re_), D(im)

    def __add__(self, o): return Z(self.re + o.re, self.im + o.im)
    def __sub__(self, o): return Z(self.re - o.re, self.im - o.im)
    def __mul__(self, o): return Z(self.re * o.re - self.im * o.im, self.re * o.im + self.im * o.re)

    def __truediv__(self, o):
        size = o.re * o.re + o.im * o.im
        return Z((self.re * o.re + self.im * o.im) / size, (self.im * o.re - self.re * o.im) / size)

    def bar(self): return Z(self.re, -self.im)
    def size(self): return max(abs(self.re), abs(self.im))


ZERO, ONE = Z(0), Z(1)


class Unreadable(Exception):
    """La scrittura non appartiene al lettore dell'oracolo."""


class Unsure(Exception):
    """La finestra di punti non basta per dire chi ha ragione."""


class Reader:
    """Valuta un'espressione LaTeX: uno Z oppure una matrice, lista di righe."""

    def __init__(self, text, letters=None):
        for word in (r"\left", r"\right", r"\displaystyle", r"\ "):
            text = text.replace(word, " ")
        self.s, self.i, self.letters = text, 0, letters or {}

    def space(self):
        while self.i < len(self.s) and self.s[self.i].isspace():
            self.i += 1

    def at(self, word):
        self.space()
        end = self.i + len(word)
        if not self.s.startswith(word, self.i):
            return False
        return not (word[0] == "\\" and word[-1].isalpha() and self.s[end:end + 1].isalpha())

    def take(self, word):
        if not self.at(word):
            return False
        self.i += len(word)
        return True

    def need(self, word):
        if not self.take(word):
            raise Unreadable(f"{word} expected at {self.s[self.i:self.i + 30]!r}")

    def over(self):
        self.space()
        return self.i >= len(self.s)

    def total(self):
        sign = self.take("-")
        if not sign:
            self.take("+")
        value = self.product()
        if sign:
            value = times(Z(-1), value)
        while self.at("+") or self.at("-"):
            minus = self.take("-") or not self.take("+")
            value = plus(value, self.product(), -1 if minus else 1)
        return value

    def product(self):
        value = self.power()
        while True:
            if self.take("/"):
                value = times(ONE / self.power(), value)
            elif self.take(r"\cdot") or self.starts():
                value = times(value, self.power())
            else:
                return value

    def starts(self):
        self.space()
        head = self.s[self.i:self.i + 1]
        words = (r"\frac", r"\sqrt", r"\pi", r"\begin", r"\cos", r"\sin", r"\ln", r"\mathrm", r"\det", r"\arc")
        return head.isalpha() or head == "(" or any(self.s.startswith(w, self.i) for w in words)

    def power(self):
        value = self.atom()
        while self.take("^"):
            if self.take("{T}"):
                value = [list(row) for row in zip(*value)]
                continue
            self.space()
            exponent = self.atom()
            if isinstance(value, list):
                n = int(exponent.re)
                base = inverse(value) if n < 0 else value
                value = identity(len(value))
                for _ in range(abs(n)):
                    value = times(value, base)
            elif exponent.im == 0 and exponent.re == int(exponent.re):
                n, base = int(exponent.re), value
                value = ONE
                for _ in range(abs(n)):
                    value = value * base
                if n < 0:
                    value = ONE / value
            else:
                value = Z((value.re.ln() * exponent.re).exp())
        return value

    def atom(self):
        self.space()
        match = re.compile(r"\d+").match(self.s, self.i)
        if match:
            # Dopo ^ senza graffe vale una sola cifra.
            single = self.s[:self.i].rstrip().endswith("^")
            self.i = self.i + 1 if single else match.end()
            return Z(match[0][0] if single else match[0])
        for left, right in (("{", "}"), ("(", ")")):
            if self.take(left):
                value = self.total()
                self.need(right)
                return value
        if self.take(r"\frac"):
            self.need("{"); above = self.total(); self.need("}")
            self.need("{"); below = self.total(); self.need("}")
            return times(ONE / below, above)
        if self.take(r"\sqrt"):
            index = 2
            if self.take("["):
                index = int(self.atom().re)
                self.need("]")
            value = self.atom()
            if value.im or (value.re < 0 and index % 2 == 0):
                raise Unreadable("a root outside the reals")
            size = abs(value.re)
            size = size.sqrt() if index == 2 else (size.ln() / index).exp() if size else size
            return Z(size if value.re >= 0 else -size)
        for name, shift in ((r"\cos", 0), (r"\sin", 1)):
            if self.take(name):
                exponent = int(self.atom().re) if self.take("^") else 1
                value = self.atom()
                if not self.s[:self.i].endswith((")", "}")):
                    while self.starts() and not self.at("\\begin"):
                        value = times(value, self.atom())
                return Z(cosine(value.re - shift * PI / 2) ** exponent)
        if self.take(r"\ln"):
            return Z(self.atom().re.ln())
        for name, function in ((r"\arccos", lambda x: PI / 2 - arcsine(x)), (r"\arcsin", arcsine), (r"\arctan", arctangent)):
            if self.take(name):
                return Z(function(self.atom().re))
        if self.take(r"\pi"):
            return Z(PI)
        if self.take(r"\begin"):
            self.need("{pmatrix}")
            rows = [[]]
            while True:
                rows[-1].append(self.total())
                if self.take("&"):
                    continue
                if self.take(r"\\"):
                    rows.append([])
                    continue
                self.need(r"\end")
                self.need("{pmatrix}")
                return rows
        if self.take(r"\mathrm"):
            self.need("{i}")
            return Z(0, 1)
        letter = self.s[self.i:self.i + 1]
        if letter in self.letters or letter in ("e", "i"):
            self.i += 1
            return Z(self.letters[letter]) if letter in self.letters else Z(D(1).exp()) if letter == "e" else Z(0, 1)
        raise Unreadable(self.s[self.i:self.i + 30])


def evaluate(text, letters=None):
    reader = Reader(text, letters)
    value = reader.total()
    if not reader.over():
        raise Unreadable(text[reader.i:reader.i + 30])
    return value


# Le matrici.
def identity(n): return [[ONE if i == j else ZERO for j in range(n)] for i in range(n)]


def plus(a, b, sign=1):
    if isinstance(a, Z) and isinstance(b, Z):
        return a + Z(sign) * b
    if isinstance(a, Z) or isinstance(b, Z) or len(a) != len(b) or len(a[0]) != len(b[0]):
        raise Unreadable("shapes")
    return [[x + Z(sign) * y for x, y in zip(r, s)] for r, s in zip(a, b)]


def times(a, b):
    if isinstance(a, Z) and isinstance(b, Z):
        return a * b
    if isinstance(a, Z):
        return [[a * x for x in row] for row in b]
    if isinstance(b, Z):
        return times(b, a)
    if len(a[0]) != len(b):
        raise Unreadable("shapes")
    out = []
    for row in a:
        out.append([])
        for column in zip(*b):
            total = ZERO
            for x, y in zip(row, column):
                total = total + x * y
            out[-1].append(total)
    return out


def adjoint(a): return [[x.bar() for x in column] for column in zip(*a)]


def reduce(a):
    """Eliminazione con il perno piu' grande: rango e determinante."""
    a = [list(row) for row in a]
    rank, det, rows, cols = 0, ONE, list(range(len(a))), list(range(len(a[0])))
    while rows and cols:
        i, j = max(((i, j) for i in rows for j in cols), key=lambda p: a[p[0]][p[1]].size())
        if a[i][j].size() < SPLIT:
            break
        if (rows.index(i) + cols.index(j)) % 2:
            det = Z(-1) * det
        det = det * a[i][j]
        rows.remove(i)
        cols.remove(j)
        rank += 1
        for k in rows:
            factor = a[k][j] / a[i][j]
            for m in cols:
                a[k][m] = a[k][m] - factor * a[i][m]
    return rank, det if not rows else ZERO


def inverse(a):
    n = len(a)
    if reduce(a)[0] < n:
        raise Unreadable("a singular matrix has no inverse")
    work = [list(row) + one for row, one in zip(a, identity(n))]
    for j in range(n):
        p = max(range(j, n), key=lambda i: work[i][j].size())
        work[j], work[p] = work[p], work[j]
        work[j] = [x / work[j][j] for x in work[j]]
        for i in range(n):
            if i != j:
                factor = work[i][j]
                work[i] = [x - factor * y for x, y in zip(work[i], work[j])]
    return [row[n:] for row in work]


def near(a, b):
    gap = plus(a, b, -1)
    return all(x.size() < SMALL for row in ([[gap]] if isinstance(gap, Z) else gap) for x in row)


def eigenvalues(a):
    """Polinomio caratteristico per tracce e radici di Durand-Kerner, unite
    quando distano meno di 10^-12 (una radice tripla perde due terzi delle
    cifre). Ritorna le coppie (valore, molteplicita')."""
    n, b, c = len(a), identity(len(a)), [ONE]
    for k in range(1, n + 1):
        b = times(a, b)
        trace = ZERO
        for i in range(n):
            trace = trace + b[i][i]
        c.append(Z(D(-1) / k) * trace)
        b = plus(b, times(c[-1], identity(n)))
    root, start = [], ONE
    for _ in range(n):
        start = start * Z("0.4", "0.9")
        root.append(start * Z(1 + max(x.size() for x in c)))
    for _ in range(600):
        moved = D(0)
        for i in range(n):
            value, below = ONE, ONE
            for x in c[1:]:
                value = value * root[i] + x
            for j in range(n):
                if j != i:
                    below = below * (root[i] - root[j])
            if not below.size():
                below = Z(D(10) ** -60)
            step = value / below
            root[i] = root[i] - step
            moved = max(moved, step.size())
        if moved < D(10) ** -62:
            break
    groups = []
    for x in root:
        for g in groups:
            if (g[0] - x).size() < D(10) ** -12:
                g[1] += 1
                break
        else:
            groups.append([x, 1])
    return groups


# Le proprietà da controllare: True, False, oppure Unreadable.
def unitary(u): return near(times(adjoint(u), u), identity(len(u[0])))
def flat(a, keep): return all(x.size() < SMALL or keep(i, j) for i, r in enumerate(a) for j, x in enumerate(r))


def several(text, count, letters):
    reader = Reader(text, letters)
    reader.need("(")
    out = [reader.total()]
    while reader.take(","):
        out.append(reader.total())
    reader.need(")")
    if len(out) != count or not reader.over():
        raise Unreadable(text)
    return out


def holds(kind, a, answer, letters, extra=None):
    """La risposta e' vera per la matrice numerica a?"""
    real = extra != "C"
    if kind in ("value", "det", "inverse"):
        want = {"value": lambda: a, "det": lambda: reduce(a)[1], "inverse": lambda: inverse(a)}[kind]()
        got = evaluate(answer, letters)
        return isinstance(want, Z) == isinstance(got, Z) and near(want, got)
    if kind == "rank":
        return near(evaluate(answer, letters), Z(reduce(a)[0]))
    if kind in ("kernel", "image"):
        match = re.fullmatch(r"\\operatorname\{span\}_\{\\mathbb\{[RC]\}\}\((.*)\)", answer)
        if not match:
            raise Unreadable(answer)
        rank, dimension = reduce(a)[0], len(a[0]) if kind == "kernel" else len(a)
        empty = re.fullmatch(r"0_\{(\d+)\\times 0\}", match[1])
        count = rank if kind == "image" else dimension - rank
        if empty:
            return int(empty[1]) == dimension and count == 0
        v = evaluate(match[1], letters)
        if len(v) != dimension or len(v[0]) != count or reduce(v)[0] != count:
            return False
        if kind == "kernel":
            return all(x.size() < SMALL for row in times(a, v) for x in row)
        return reduce([r + s for r, s in zip(a, v)])[0] == rank
    if kind == "system":
        b = [row[-1:] for row in a]
        left = [row[:-1] for row in a]
        if answer in (r"\emptyset", r"\{\}"):
            return reduce(a)[0] > reduce(left)[0]
        match = re.fullmatch(r"\\\{(.*?)(?: \\mid ([a-z,]+) \\in \\mathbb\{R\})?\\\}", answer)
        parts = re.split(r" \+ [a-z] ", match[1])
        vector = [[[x] for x in several(p, len(left[0]), letters)] for p in parts]
        names = match[2].split(",") if match[2] else []
        if len(names) != len(parts) - 1 or not near(times(left, vector[0]), b):
            return False
        if len(names) != len(left[0]) - reduce(left)[0]:
            return False
        if names and reduce([[v[i][0] for v in vector[1:]] for i in range(len(left[0]))])[0] != len(names):
            return False
        return all(x.size() < SMALL for v in vector[1:] for row in times(left, v) for x in row)
    if kind == "Spec":
        groups = [g[0] for g in eigenvalues(a)]
        if real:
            groups = [g for g in groups if abs(g.im) < D(10) ** -12]
        seen = set()
        reader = Reader(answer, letters)
        reader.need(r"\{")
        while not reader.take(r"\}"):
            if seen:
                reader.need(",")
            if reader.take(r"\operatorname{Root}_{("):
                low = reader.total(); reader.need(","); high = reader.total(); reader.need(")}")
                start = reader.i
                inside = [k for k, g in enumerate(groups) if low.re < g.re < high.re]
                if len(inside) != 1:
                    return False
                reader.letters = {**letters, "x": groups[inside[0]].re}
                if reader.atom().size() > D(10) ** -12 or reader.i == start:
                    return False
                reader.letters = letters
                hit = inside
            else:
                value = reader.total()
                if real and value.im:
                    return False
                hit = [k for k, g in enumerate(groups) if (g - value).size() < D(10) ** -12]
            if not hit:
                return False
            seen.add(hit[0])
        return len(seen) == len(groups)
    if kind == "Definiteness":
        signs = [(g[0].re, g[1]) for g in eigenvalues(a)]
        count = (sum(m for x, m in signs if x > D(10) ** -12), sum(m for x, m in signs if x < -D(10) ** -12))
        return answer == r"\operatorname{classification}(%d,%d,%d)" % (*count, len(a) - sum(count))
    if kind == "QR":
        q, r = several(answer, 2, letters)
        return unitary(q) and flat(r, lambda i, j: i <= j) and near(times(q, r), a)
    if kind == "Orthonormalize":
        q = evaluate(answer, letters)
        return len(q) == len(a) and unitary(q) and len(q[0]) == reduce(a)[0] and near(times(q, times(adjoint(q), a)), a)
    if kind in ("Schur", "OrthogonalDiagonalization"):
        q, t = several(answer, 2, letters)
        keep = (lambda i, j: i <= j) if kind == "Schur" else (lambda i, j: i == j)
        return len(q[0]) == len(a) and unitary(q) and flat(t, keep) and near(times(a, q), times(q, t))
    if kind == "Cholesky":
        low = evaluate(answer, letters)
        return flat(low, lambda i, j: i >= j) and all(low[i][i].re > 0 for i in range(len(low))) and near(times(low, adjoint(low)), a)
    if kind == "SVD":
        u, s, v = several(answer, 3, letters)
        size = [s[i][i].re for i in range(min(len(a), len(a[0])))]
        return len(u[0]) == len(a) and len(v) == len(v[0]) == len(a[0]) and unitary(u) and unitary(v) and \
            flat(s, lambda i, j: i == j) and near(times(u, times(s, adjoint(v))), a) and \
            all(x >= -SMALL for x in size) and all(x >= y - SMALL for x, y in zip(size, size[1:]))
    if kind == "relation":
        gap = (reduce(a)[1] - evaluate(extra[1], letters)).re
        zero = abs(gap) < SMALL
        truth = {"=": zero, "<": gap < 0 and not zero, ">": gap > 0 and not zero,
                 r"\le": gap < 0 or zero, r"\ge": gap > 0 or zero, r"\ne": not zero}[extra[0]]
        return truth if answer == "true" else not truth if answer == "false" else False
    raise Unreadable(kind)


# Gli insiemi di una lettera reale.
class Region:
    """L'insieme scritto in una risposta: intervalli e punti, con un periodo."""

    def __init__(self, text, letter="t"):
        self.pieces, self.letter = [], letter
        index = re.search(r" \(([jk]) integer\)$", text)
        self.period = index is not None
        if text in (rf"\forall {letter} \in \mathbb{{R}}", rf"\nexists {letter} \in \mathbb{{R}}"):
            if text[1] == "f":
                self.pieces = [(None, False, None, False)]
            return
        if index:
            text = text[:index.start()]
        for piece in text.split(r" \lor "):
            part = re.split(r" (=|<|>|\\le|\\ge) ", piece)
            value = [None if x == letter else self.line(x, index and index[1]) for x in part[::2]]
            if len(part) == 3 and part[0] == letter:
                sign, x = part[1], value[1]
                closed = sign in ("=", r"\le", r"\ge")
                self.pieces.append((x if sign in ("=", ">", r"\ge") else None, closed, x if sign in ("=", "<", r"\le") else None, closed))
            elif len(part) == 5 and part[2] == letter and part[1] in ("<", r"\le") and part[3] in ("<", r"\le"):
                self.pieces.append((value[0], part[1] != "<", value[2], part[3] != "<"))
            else:
                raise Unreadable(piece)

    def line(self, text, index):
        """Il valore con indice zero e il suo passo."""
        start = evaluate(text, {index: D(0)} if index else {}).re
        return start, evaluate(text, {index: D(1)}).re - start if index else D(0)

    def ends(self):
        return sorted({x[0] + k * x[1] for low, _, high, _ in self.pieces for x in (low, high) if x for k in ((-1, 0, 1) if self.period else (0,))})

    def holds(self, t):
        for low, closed, high, shut in self.pieces:
            step = (low or high)[1] if low or high else D(0)
            middle = int((t - (low or high)[0]) / step) if step else 0
            for k in range(middle - 2, middle + 3) if step else (0,):
                below = low is None or t - low[0] - k * step > SMALL or (closed and abs(t - low[0] - k * step) <= SMALL)
                above = high is None or high[0] + k * step - t > SMALL or (shut and abs(high[0] + k * step - t) <= SMALL)
                if below and above:
                    return True
        return False


def compared(gap, sign):
    zero = abs(gap) < SMALL
    return {"=": zero, "<": gap < 0 and not zero, ">": gap > 0 and not zero,
            r"\le": gap < 0 or zero, r"\ge": gap > 0 or zero, r"\ne": not zero}[sign]


def quantity(a, extra, t):
    """Il determinante o il rango in t, meno il numero con cui si confronta."""
    rank, det = reduce(evaluate(a, {"t": t}))
    return (D(rank) if extra[1] == "rank" else det.re) - evaluate(extra[3]).re


def locus(a, answer, extra, points):
    """extra = (specie, quantita', confronto, numero)."""
    if extra[0] in ("all", "some"):
        # La griglia trova le radici come cambi di segno.
        grid = [quantity(a, extra, D(k) / 16) for k in range(-210, 211)]
        truth = [compared(g, extra[2]) for g in grid]
        cross = extra[1] == "det" and any(x * y < 0 for x, y in zip(grid, grid[1:]))
        some = any(truth) or (extra[2] in ("=", r"\le", r"\ge") and cross)
        every = all(truth) and not (extra[2] in (r"\ne", "<", ">") and cross)
        if (answer == "true") == (some if extra[0] == "some" else every):
            return True
        # Una tangenza sfugge alla griglia: si contesta solo ciò che è certo.
        if answer == "true":
            return extra[0] == "some" and min(abs(g) for g in grid) < D("0.02")
        return extra[0] == "all" and min(abs(g) for g in grid) < D("0.02")
    rows = re.fullmatch(r"\\left\(t\\mapsto\\begin\{cases\}(.*)\\end\{cases\}\\right\)", answer)
    if extra[0] == "set":
        rows = [("", Region(answer))]
    elif extra[0] == "inverse":
        value, _, region = rows[1].rpartition("&") if rows else (answer, "", r"\forall t \in \mathbb{R}")
        rows = [(value, Region(region))]
    else:
        rows = [(row.split("&")[0], Region(row.split("&")[1])) for row in rows[1].split(r"\\")] if rows else [(answer, Region(r"\forall t \in \mathbb{R}"))]
    ends = sorted({x for _, region in rows for x in region.ends()})
    points = points + ends + [x + d for x in ends for d in (D("-0.001"), D("0.001"))] + [(x + y) / 2 for x, y in zip(ends, ends[1:])]
    for t in points:
        inside = [value for value, region in rows if region.holds(t)]
        if extra[0] == "set":
            if bool(inside) != compared(quantity(a, extra, t), extra[2]):
                return False
            continue
        m = evaluate(a, {"t": t})
        rank = reduce(m)[0]
        if extra[0] == "cases" and inside != [str(rank)]:
            return False
        if extra[0] == "inverse" and (len(inside) != (rank == len(m)) or (inside and not near(inverse(m), evaluate(inside[0], {"t": t})))):
            return False
    return True


# La generazione.
ALGEBRAIC = [r"\sqrt{2}", r"\sqrt{3}", r"\sqrt{5}", r"\sqrt{6}", r"\sqrt[3]{2}", r"\sqrt[3]{4}", r"\frac{1+\sqrt{5}}{2}",
             r"\cos\frac{\pi}{5}", r"\sin\frac{\pi}{5}", r"\cos\frac{2\pi}{7}", r"\sqrt{2+\sqrt{2}}", r"\frac{\sqrt{3}}{2}", r"\sqrt{8}",
             r"\sin\frac{\pi}{8}", r"\sqrt{\frac{2}{3}}"]
TRANSCENDENTAL = [r"\pi", "e", r"\ln 2", r"\ln 3", r"\ln 6", r"\pi^{2}", r"\frac{1}{\pi}", "e^{2}", "e^{-1}", r"\sqrt{e}", r"\sqrt{2}", r"\frac{\pi}{2}"]
FUNCTION = [r"\cos t", r"\sin t", "e^{t}", "e^{-t}", r"\cos(2t)", "t", "e^{2t}", r"\sin^{2}t", "t^{2}"]


CIRCLE = [[r"\cos t", r"\sin t", r"\cos t", r"\sin t", r"\cos(2t)"], [r"\sin(2t)", r"\cos(2t)"], [r"\cos\frac{t}{2}", r"\sin\frac{t}{2}", r"\cos t"],
          ["e^{t}", "e^{t}", "e^{-t}", "e^{2t}"], ["e^{-t}", "e^{t}"], ["t", "t", "t^{2}"], [r"\cos t", r"\sin t"]]
LEVEL = ["1", "2", "0", r"\frac{1}{2}", r"\sqrt{2}", r"\sqrt{3}", r"\frac{\sqrt{3}}{2}", r"\frac{\sqrt{2}}{2}", "3", r"\frac{1}{3}", r"\ln 2", r"\pi", "e"]


def build_locus(rng):
    """Una matrice con poche entrate in t e una domanda su di essa."""
    pool, n = rng.choice(CIRCLE), rng.choice([2, 2, 2, 2, 3])
    shape = rng.random()
    if shape < 0.25 and n == 2:
        x, y = rng.choice(pool), rng.choice(pool)
        m = [[x, y], [rng.choice(["", "-"]) + y, x]]
    else:
        moving = {(rng.randrange(n), rng.randrange(n)) for _ in range(rng.choice([1, 1, 2, 2, 3]))}
        m = [[rng.choice(["", "", "-", "2"]) + rng.choice(pool) if (i, j) in moving else
              rng.choice(LEVEL if rng.random() < 0.4 else ["0", "1", "1", "2", "-1", "0"]) for j in range(n)] for i in range(n)]
    a = table(m)
    kind = rng.choice(["set", "set", "set", "set", "set", "cases", "inverse", "all", "some"])
    what = rng.choice(["det", "det", "det", "rank"])
    sign = rng.choice(["=", "<", ">", r"\le", r"\ge", r"\ne"])
    level = str(rng.randint(1, n)) if what == "rank" else rng.choice(["0", "0", "0", "0", "1", "-1", r"\frac{1}{2}"])
    head = {"det": r"\det " + a, "rank": rf"\operatorname{{rank}}_{{\mathbb{{R}}}}({a})"}
    request = {"set": rf"\{{t\in\mathbb{{R}}\mid {head[what]} {sign} {level}\}}", "cases": rf"\forall t\in\mathbb{{R}}\ ({head['rank']})",
               "inverse": rf"\forall t\in\mathbb{{R}}\ ({a}^{{-1}})", "all": rf"\forall t\in\mathbb{{R}}\ ({head[what]} {sign} {level})",
               "some": rf"\exists t\in\mathbb{{R}}\ ({head[what]} {sign} {level})"}[kind]
    return request, "locus", a, (kind, what, sign, level)


class Maker:
    def __init__(self, rng, family):
        self.rng, self.family = rng, family
        self.pool = rng.sample({"algebraic": ALGEBRAIC, "transcendental": TRANSCENDENTAL, "function": FUNCTION}[family], rng.choice([1, 1, 2]))

    def entry(self):
        rng, c = self.rng, self.rng.choice([1, 1, 1, 2, -1, -1, -2, 3])
        if rng.random() < 0.45:
            return str(rng.randint(-3, 4))
        atom = rng.choice(self.pool)
        body = ("-" if c < 0 else "") + (f"{abs(c)}\\cdot " if abs(c) > 1 else "") + atom
        return body + rng.choice(["", "", "", "+1", "-2"])

    def matrix(self, rows, cols):
        return [[self.entry() for _ in range(cols)] for _ in range(rows)]

    def singular(self, n):
        """Una riga o una colonna e' combinazione di un'altra."""
        m, c = self.matrix(n, n), self.rng.choice(self.pool + ["2", "-1"])
        m[-1] = [f"({x})\\cdot({c})" for x in m[0]]
        return m if self.rng.random() < 0.5 else [list(r) for r in zip(*m)]

    def symmetric(self, n):
        m = self.matrix(n, n)
        return [[m[min(i, j)][max(i, j)] for j in range(n)] for i in range(n)]


def table(m): return r"\begin{pmatrix}" + r"\\".join("&".join(row) for row in m) + r"\end{pmatrix}"


def build(rng, family):
    """Ritorna (richiesta, specie, testo della matrice, dato in piu')."""
    if family == "locus":
        return build_locus(rng)
    maker, n = Maker(rng, family), rng.choice([2, 2, 2, 3])
    kinds = ["det", "det", "inverse", "value", "rank", "rank", "kernel", "image", "system", "system", "Spec", "Spec", "SpecC",
             "Definiteness", "QR", "Orthonormalize", "Schur", "Cholesky", "OrthogonalDiagonalization", "SVD", "relation", "relation"]
    if family == "function":
        kinds = ["det", "det", "inverse", "value", "rank", "relation", "relation", "SpecC", "kernel", "QR"]
    kind = rng.choice(kinds)
    field, extra = "R", None
    if kind in ("Definiteness", "OrthogonalDiagonalization", "Cholesky"):
        m = maker.symmetric(n)
        if kind == "Cholesky":
            for i in range(n):
                m[i][i] = str(rng.randint(9, 14))
    elif kind in ("rank", "kernel", "image", "Orthonormalize") and rng.random() < 0.6:
        m = maker.singular(n)
    elif kind in ("rank", "kernel", "image", "QR", "SVD", "Orthonormalize"):
        m = maker.matrix(n, rng.choice([2, 2, 3]))
    elif kind == "system":
        m = maker.singular(n) if rng.random() < 0.4 else maker.matrix(n, n)
        m = [row + [maker.entry()] for row in m]
        if rng.random() < 0.3:
            m[-1][-1] = m[0][-1]
    else:
        m = maker.matrix(n, n)
        if kind == "Spec" and rng.random() < 0.4:
            m = maker.symmetric(n)
    a = table(m)
    if kind == "det":
        request = r"\det " + a
    elif kind == "inverse":
        request = a + "^{-1}"
    elif kind == "value":
        b = table(maker.matrix(n, 2))
        request = a = a + r"\cdot " + b
    elif kind == "system":
        names = "xyz"[:n]
        rows = ["+".join(f"({c}){x}" for c, x in zip(row, names)) + "=" + row[-1] for row in m]
        request = r"\{(" + ",".join(names) + r")\in\mathbb{R}^{" + str(n) + r"}\mid " + r"\land ".join(rows) + r"\}"
        return request, kind, a, None
    elif kind == "relation":
        extra = (rng.choice(["=", "<", ">", r"\le", r"\ge", r"\ne"]), str(rng.randint(-4, 6)))
        if rng.random() < 0.3 and n == 2:
            extra = (extra[0], f"({m[0][0]})\\cdot({m[1][1]})-({m[0][1]})\\cdot({m[1][0]})")
        request = r"\det " + a + f" {extra[0]} {extra[1]}"
    else:
        if kind == "SpecC":
            kind, field, extra = "Spec", "C", "C"
        request = rf"\operatorname{{{kind}}}_{{\mathbb{{{field}}}}}({a})"
    if family == "function":
        request = r"\forall t\in\mathbb{R}\ (" + request + ")"
    return request, kind, a, extra


# Le alterazioni.
def open_digits(text):
    """Le posizioni delle cifre fuori da radici, funzioni e indici: cambiarle
    lascia invariato l'elenco dei testimoni."""
    out, i = [], 0
    while i < len(text):
        hit = re.compile(r"\\sqrt(\[\d+\])?|\\(cos|sin|ln)(\^\{\d+\})?|\^|_|\\operatorname\{[A-Za-z]+\}(_\{\\mathbb\{.\}\})?|\\times").match(text, i)
        if hit:
            i = hit.end()
            while i < len(text) and text[i] == " ":
                i += 1
            if hit[0].startswith(r"\oper") or hit[0] == r"\times":
                continue
            if text.startswith(r"\frac", i):
                i += 5
                i = skip(text, i)
            i = skip(text, i) if i < len(text) and text[i] in "{(" else i + 1
            continue
        if text[i].isdigit():
            out.append(i)
        i += 1
    return out


def skip(text, i):
    depth = 0
    while i < len(text):
        depth += (text[i] in "{(") - (text[i] in "})")
        i += 1
        if not depth:
            return i
    return i


def altered(rng, text):
    choices = open_digits(text)
    if text in ("true", "false"):
        return "false" if text == "true" else "true"
    if " (k integer)" in text or r" t " in text:
        swap = [(x, y) for x, y in ((" < ", r" \le "), (r" \le ", " < "), (r" \lor ", r" \land ")) if x in text]
        if swap and rng.random() < 0.4:
            x, y = rng.choice(swap)
            if y == r" \land ":
                # Si perde un pezzo della soluzione.
                end = " (k integer)" if text.endswith(" (k integer)") else ""
                return text[:text.rindex(x)] + end
            i = rng.choice([m.start() for m in re.finditer(re.escape(x), text)])
            return text[:i] + y + text[i + len(x):]
    minus = [i for i, c in enumerate(text) if c in "+-" and 0 < i and "^" not in text[max(0, i - 3):i]]
    if choices and (not minus or rng.random() < 0.6):
        i = rng.choice(choices)
        return text[:i] + rng.choice([d for d in "123456789" if d != text[i]]) + text[i + 1:]
    if not minus:
        return None
    i = rng.choice(minus)
    return text[:i] + ("-" if text[i] == "+" else "+") + text[i + 1:]


NAME = re.compile(r"\\mathrm\{[ei]\}|\\operatorname\{[A-Za-z]+\}|\\(?:begin|end)\{[a-z]+\}|\\[A-Za-z]+|integer|true|false|[A-Za-z]")


def named(text, change):
    """Cambia i nomi isolati; dopo un comando come \\pi serve uno spazio."""
    out, at = "", 0
    for hit in NAME.finditer(text):
        out += text[at:hit.start()]
        new, at = change.get(hit[0], hit[0]), hit.end()
        out += (" " if new[0].isalpha() and re.search(r"\\[A-Za-z]+$", out) else "") + new
    return out + text[at:]


def renamed(text, letter):
    """La richiesta scritta in t, con letter al suo posto."""
    return named(text, {"t": letter, **({letter: rf"\mathrm{{{letter}}}"} if letter in "ei" else {})})


def restored(text, letter): return named(text, {letter: "t", r"\mathrm{e}": "e"})


def field(name, text): return f"{name} {len(text)} {text.encode().hex()}\n"


def judge(kind, a, answer, extra, points):
    """Tutti i punti devono confermare; per un confronto universale falso basta
    un punto che lo smentisca, come dice il verdetto. Se il punto non si trova
    nemmeno nella finestra larga il dubbio resta: il valore potrebbe stare
    oltre, come t - 3 < 4 che cade solo da t = 7 in poi."""
    if kind == "locus":
        return locus(a, answer, extra, [p["t"] for p in points])
    if kind in ("rank", "inverse") and answer.startswith(r"\left(t\mapsto"):
        return locus(a, answer, ("cases",) if kind == "rank" else ("inverse",), [p["t"] for p in points])
    if kind == "relation" and answer == "false" and len(points) > 1:
        wide = points + [{"t": D(k) / 8} for k in range(-96, 97)] + [{"t": D(k)} for k in (-50, -25, -15, 15, 25, 50)]
        if any(holds(kind, evaluate(a, p), answer, p, extra) for p in wide):
            return True
        raise Unsure("no counterexample in the window")
    return all(holds(kind, evaluate(a, p), answer, p, extra) for p in points)


def main(engine, checker, seed, count, directory, family="all"):
    rng = random.Random(int(seed))
    folder = Path(directory)
    folder.mkdir(parents=True, exist_ok=True)
    families = ["algebraic", "transcendental", "function", "locus"] if family == "all" else [family]
    cases = [build(rng, rng.choice(families)) for _ in range(int(count))]
    letters = [rng.choice("tttxeeiIT") if r"t\in" in c[0] else "t" for c in cases]
    document, certificates = folder / "mirr.tex", folder / "mirr.cert"
    document.write_text("\\begin{enumerate}\n" + "".join(f"\\item $\\displaystyle {renamed(c[0], x)}$\n" for c, x in zip(cases, letters)) + "\\end{enumerate}\n")
    certificates.write_text("")
    run = subprocess.run([engine, "--certificates", str(certificates), str(document)], capture_output=True, text=True)
    (folder / "mirr.log").write_text(run.stdout + run.stderr)
    verdicts = re.findall(r"^ *\d+\. (SOLVED|PROVED|FALSE|NOT PROVED|UNSUPPORTED)([^\n]*)", run.stdout, re.M)
    if len(verdicts) != len(cases):
        raise SystemExit(f"BUG {len(verdicts)} verdicts for {len(cases)} statements, exit code {run.returncode}")
    blocks = {}
    for block in re.findall(r"^certificate (?:real-matrix|matrix-locus)\n.*?^end\n", certificates.read_text(), re.M | re.S):
        source = bytes.fromhex(re.search(r"^source \d+ (\w+)$", block, re.M)[1]).decode()
        blocks[source.replace(r"\displaystyle", "").strip()] = block
    bugs = suspects = decided = own = 0
    open_, forged = {}, []
    for number, (case, letter, (word, rest)) in enumerate(zip(cases, letters, verdicts), 1):
        request, kind, a, extra = case
        points = [{"t": D(rng.randint(-300, 300)) / 100} for _ in range(4)] + [{"t": D(0)}] if request.startswith(r"\forall") or kind == "locus" else [{}]
        if word in ("NOT PROVED", "UNSUPPORTED"):
            open_[kind] = open_.get(kind, 0) + 1
            continue
        decided += 1
        answer = {"PROVED": "true", "FALSE": "false"}.get(word) or rest.partition("certificate checked: ")[2]
        block = blocks.get(renamed(request, letter))
        if block:
            own += 1
            answer = bytes.fromhex(re.search(r"^answer \d+ (\w+)$", block, re.M)[1]).decode()
        answer = restored(answer, letter)
        try:
            good = judge(kind, a, answer, extra, points)
        except Unsure as problem:
            suspects += 1
            print(f"SUSPECT item {number}: {problem}: {request} => {answer}")
            continue
        except (Unreadable, ArithmeticError, AttributeError, TypeError, IndexError) as problem:
            # Le risposte degli altri capitoli hanno altre scritture.
            if block:
                suspects += 1
                print(f"SUSPECT item {number}: {problem!r}: {request} => {answer}")
            continue
        if not good:
            bugs += 1
            print(f"BUG item {number}: {request} => {word} {answer}")
        if not block:
            continue
        for _ in range(3):
            side = rng.random() < 0.6
            new = altered(rng, answer if side else a)
            if new is None or new == (answer if side else a) or (not side and request.count(a) != 1):
                continue
            try:
                if judge(kind, a if side else new, new if side else answer, extra, points):
                    continue
            except Unsure:
                continue
            except (Unreadable, ArithmeticError, AttributeError, TypeError, IndexError):
                pass
            text = block
            if side:
                text = re.sub(r"^answer .*\n", lambda _: field("answer", renamed(new, letter)), text, flags=re.M)
            else:
                source = bytes.fromhex(re.search(r"^source \d+ (\w+)$", block, re.M)[1]).decode()
                text = re.sub(r"^source .*\n", lambda _: field("source", source.replace(renamed(a, letter), renamed(new, letter))), text, flags=re.M)
            forged.append((text, request if side else request.replace(a, new), new if side else answer))
    path = folder / "altered.cert"
    path.write_text("".join(f[0] for f in forged))
    output = subprocess.run([checker, str(path)], capture_output=True, text=True).stdout if forged else ""
    (folder / "altered.log").write_text(output)
    results = re.findall(r"^ *\d+\. ([A-Z]+)", output, re.M)
    if len(results) != len(forged):
        bugs += 1
        print(f"BUG the checker answered {len(results)} times for {len(forged)} altered certificates")
    for result, (_, request, answer) in zip(results, forged):
        if result == "ACCEPTED":
            bugs += 1
            print(f"BUG accepted a false certificate: {request} => {answer}")
    print(f"seed {seed} {family}: {decided} of {len(cases)} decided ({own} by chapters 300 and 301), {bugs} BUG, {suspects} SUSPECT, "
          f"{len(forged)} altered certificates, {results.count('REJECTED')} rejected; open: "
          + (", ".join(f"{k} {v}" for k, v in sorted(open_.items())) or "none"))
    return bugs != 0


if __name__ == "__main__":
    if len(sys.argv) < 6:
        raise SystemExit(__doc__)
    sys.exit(main(*sys.argv[1:]))
