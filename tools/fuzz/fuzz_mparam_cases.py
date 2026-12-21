#!/usr/bin/env python3
"""Fuzzing dei casi su più lettere: ranghi, determinanti, inverse e sistemi
lineari con coefficienti polinomiali (capitolo 294 di main.c e checker.c).

Uso: python3 -I fuzz_mparam_cases.py <mathresearcher> <checker> <seme> <quanti> <cartella di lavoro>

Genera a caso problemi mai visti dal programma, con due, tre o quattro
lettere (a volte una sola, in Q o in Z) e matrici fino a 3 x 4:
  rank, det, inverse, system:  una richiesta, la cui risposta è una lista di
                               casi (o un polinomio) sulle lettere;
  region:                      {(a, b) in R^2 | rank M = r};
  claim:                       un enunciato vero per costruzione, o la sua
                               copia con un coefficiente cambiato.

L'oracolo non usa il programma: sceglie molti punti razionali, e tra questi
quelli in cui si annulla un minore (le radici razionali del minore come
polinomio in una lettera sola, trovate per interpolazione); in ogni punto
la matrice è di numeri, e rango, inversa e soluzioni si calcolano con
l'eliminazione di Gauss sulle frazioni. La risposta del programma si legge
con il lettore qui sotto e si valuta negli stessi punti.

Poi si alterano i certificati: la risposta (un numero, una lettera, un segno
o un confronto cambiati) e la sorgente (quella di un altro problema della
stessa forma). Un'alterazione accettata deve essere ancora vera in ogni punto.

BUG: un caso che manca o è sbagliato in un punto, un enunciato falso
dimostrato, uno vero smentito, un certificato alterato accettato e falso.
SUSPECT: una risposta che non si legge, o un verdetto senza certificato.
Stampa quanti problemi di ogni forma il programma decide.
"""
import random
import re
import subprocess
import sys
from fractions import Fraction
from itertools import combinations
from pathlib import Path

LETTERS = 'abcd'
UNKNOWNS = 'xyzw'


# --- Polinomi: dizionari da esponenti (uno per lettera) a interi -------------

def constant(value):
    return {(0,) * len(LETTERS): value} if value else {}


def letter(name):
    return {tuple(int(name == other) for other in LETTERS): 1}


def add(p, q, scale=1):
    r = dict(p)
    for m, c in q.items():
        r[m] = r.get(m, 0) + scale * c
        if not r[m]:
            del r[m]
    return r


def mul(p, q):
    r = {}
    for m, c in p.items():
        for n, d in q.items():
            e = tuple(i + j for i, j in zip(m, n))
            r[e] = r.get(e, 0) + c * d
            if not r[e]:
                del r[e]
    return r


def value(p, at):
    total = Fraction(0)
    for m, c in p.items():
        t = Fraction(c)
        for name, e in zip(LETTERS, m):
            if e:
                t *= at[name] ** e
        total += t
    return total


def latex(p):
    """Il polinomio in LaTeX, i monomi in un ordine fisso."""
    if not p:
        return '0'
    text = ''
    for m, c in sorted(p.items(), key=lambda t: (-sum(t[0]), tuple(-e for e in t[0]))):
        body = ''.join(name if e == 1 else '%s^{%d}' % (name, e) for name, e in zip(LETTERS, m) if e)
        size = '' if abs(c) == 1 and body else str(abs(c))
        text += (' - ' if c < 0 else ' + ') + size + body if text else ('-' if c < 0 else '') + size + body
    return text


def determinant(rows):
    """Il determinante di una matrice di polinomi, con lo sviluppo di Laplace."""
    if not rows:
        return constant(1)
    total = {}
    for j, entry in enumerate(rows[0]):
        if entry:
            total = add(total, mul(entry, determinant([r[:j] + r[j + 1:] for r in rows[1:]])), -1 if j % 2 else 1)
    return total


# --- L'oracolo: eliminazione di Gauss su numeri ------------------------------

def reduce_rows(rows):
    """La forma ridotta per righe e le colonne dei perni."""
    rows, pivots = [list(r) for r in rows], []
    for j in range(len(rows[0]) if rows else 0):
        i = next((k for k in range(len(pivots), len(rows)) if rows[k][j]), None)
        if i is None:
            continue
        p = len(pivots)
        rows[p], rows[i] = rows[i], rows[p]
        rows[p] = [v / rows[p][j] for v in rows[p]]
        for k in range(len(rows)):
            if k != p and rows[k][j]:
                rows[k] = [v - rows[k][j] * w for v, w in zip(rows[k], rows[p])]
        pivots.append(j)
    return rows, pivots


def rank(rows):
    return len(reduce_rows(rows)[1])


def rational_roots(samples):
    """Le radici razionali del polinomio che vale samples[i] in i = 0, 1, ..."""
    n = len(samples)
    poly = [Fraction(0)] * n
    for i, s in enumerate(samples):
        base, scale = [Fraction(1)], Fraction(1)
        for j in range(n):
            if j != i:
                base = [(base[k - 1] if k else 0) - j * (base[k] if k < len(base) else 0) for k in range(len(base) + 1)]
                scale *= i - j
        for k, c in enumerate(base):
            poly[k] += s * c / scale
    while poly and not poly[-1]:
        poly.pop()
    if len(poly) < 2:
        return []
    denominator = 1
    for c in poly:
        denominator = max(denominator, c.denominator) if denominator % c.denominator == 0 else denominator * c.denominator
    ints = [int(c * denominator) for c in poly]
    roots = []
    while ints and ints[0] == 0:
        ints.pop(0)
        roots = [Fraction(0)]
    if len(ints) < 2 or abs(ints[0]) > 4000 or abs(ints[-1]) > 4000:
        return roots
    for p in range(1, abs(ints[0]) + 1):
        if ints[0] % p == 0:
            for q in range(1, abs(ints[-1]) + 1):
                if ints[-1] % q == 0:
                    for r in (Fraction(p, q), Fraction(-p, q)):
                        if r not in roots and sum(c * r ** k for k, c in enumerate(ints)) == 0:
                            roots.append(r)
    return roots


def points(rng, names, domain, matrices):
    """Punti del dominio: a caso, e sugli zeri dei minori delle matrici."""
    pool = [Fraction(v) for v in range(-3, 4)]
    if domain != 'Z':
        pool += [Fraction(1, 2), Fraction(-1, 2), Fraction(2, 3)]
    result = [{n: rng.choice(pool) for n in names} for _ in range(40)]
    minors = []
    for rows in matrices:
        for size in range(1, min(len(rows), len(rows[0])) + 1):
            for chosen in combinations(range(len(rows)), size):
                for columns in combinations(range(len(rows[0])), size):
                    minors.append(determinant([[rows[i][j] for j in columns] for i in chosen]))
    minors = [m for m in minors if m]
    for _ in range(60 if minors else 0):
        minor, free = rng.choice(minors), rng.choice(names)
        at = {n: rng.choice(pool) for n in names}
        degree = max(m[LETTERS.index(free)] for m in minor)
        for root in rational_roots([value(minor, {**at, free: Fraction(i)}) for i in range(degree + 1)]):
            if domain != 'Z' or root.denominator == 1:
                result.append({**at, free: root})
    return result


# --- Il lettore delle risposte: un punto, e ogni testo diventa un valore -----

class Unreadable(Exception):
    pass


class Reader:
    """Valuta un testo LaTeX in un punto at. Una divisione per zero dà None
    solo dove il testo la contiene: il chiamante non deve arrivarci."""

    def __init__(self, text, at):
        self.tokens = re.findall(r'\\[a-zA-Z]+|\\\\|\\[{}]|[a-zA-Z]|\d+|[^\s\\]', text)
        self.at, self.i = at, 0

    def peek(self):
        return self.tokens[self.i] if self.i < len(self.tokens) else ''

    def take(self, *wanted):
        for k, w in enumerate(wanted):
            if self.i + k >= len(self.tokens) or self.tokens[self.i + k] != w:
                return False
        self.i += len(wanted)
        return True

    def need(self, *wanted):
        if not self.take(*wanted):
            raise Unreadable('expected %s at %s' % (' '.join(wanted), ' '.join(self.tokens[self.i:self.i + 6])))

    def group(self):
        self.need('{')
        v = self.sum()
        self.need('}')
        return v

    def factor(self):
        t = self.peek()
        self.i += 1
        if t.isdigit():
            base = Fraction(int(t))
        elif t in self.at:
            base = self.at[t]
        elif t == '(':
            base = self.sum()
            self.need(')')
        elif t == '\\frac':
            top, bottom = self.group(), self.group()
            base = top / bottom
        else:
            raise Unreadable('factor %s' % t)
        if self.take('^'):
            if self.take('{'):
                base **= int(self.peek())
                self.i += 1
                self.need('}')
            else:
                base **= int(self.peek())
                self.i += 1
        return base

    def term(self):
        v = self.factor()
        while self.peek().isdigit() or self.peek() in self.at or self.peek() in ('(', '\\frac', '\\cdot'):
            self.take('\\cdot')
            v *= self.factor()
        return v

    def sum(self):
        v = -self.term() if self.take('-') else self.term()
        while self.peek() in ('+', '-'):
            sign = 1 if self.peek() == '+' else -1
            self.i += 1
            v += sign * self.term()
        return v

    def atom(self):
        if self.peek() == '(':
            start = self.i
            try:
                self.i += 1
                v = self.condition()
                self.need(')')
                if self.peek() in ('', '\\land', '\\lor', ')', '\\\\', '\\end'):
                    return v
            except (Unreadable, ZeroDivisionError):
                pass
            self.i = start
        left = self.sum()
        relation = self.peek()
        self.i += 1
        right = self.sum()
        if relation == '=':
            return left == right
        if relation in ('\\ne', '\\neq'):
            return left != right
        raise Unreadable('relation %s' % relation)

    def condition(self):
        v = self.conjunction()
        while self.take('\\lor'):
            v = self.conjunction() or v
        return v

    def conjunction(self):
        v = self.atom()
        while self.take('\\land'):
            v = self.atom() and v
        return v

    def vector(self, size):
        self.need('(')
        v = [self.sum()]
        while self.take(','):
            v.append(self.sum())
        self.need(')')
        if len(v) != size:
            raise Unreadable('a vector of %d components' % len(v))
        return v

    def skip_value(self):
        """Salta un valore fino alla sua condizione."""
        depth = 0
        while self.i < len(self.tokens):
            t = self.tokens[self.i]
            if t == '\\begin':
                depth += 1
            if t == '\\end':
                depth -= 1
            if t == '&' and not depth:
                return
            self.i += 1
        raise Unreadable('a case without a condition')

    def solution_set(self, size):
        """(punto, direzioni), oppure None per l'insieme vuoto."""
        if self.take('\\emptyset'):
            return None
        if self.take('\\mathbb'):
            self.i += 3
            if self.take('^', '{'):
                self.i += 1
                self.need('}')
            return [Fraction(0)] * size, [[Fraction(int(i == j)) for j in range(size)] for i in range(size)]
        self.need('\\{')
        point, directions, free = [Fraction(0)] * size, [], 0
        if self.peek() == '(':
            point = self.vector(size)
            self.take('+') or self.take('-')
        while self.peek().isalpha():
            self.i, free = self.i + 1, free + 1
            directions.append(self.vector(size))
            self.take('+') or self.take('-')  # il verso di una direzione libera non conta
        if free:
            self.need('\\mid')
            for k in range(free):
                self.i += 1
                if k < free - 1:
                    self.need(',')
            self.need('\\in', '\\mathbb', '{')
            self.i += 1
            self.need('}')
        self.need('\\}')
        return point, directions

    def matrix(self, size):
        scale = Fraction(1) if self.peek() == '\\begin' else self.sum()
        self.need('\\begin', '{', *'pmatrix', '}')
        rows = []
        for i in range(size):
            row = []
            for j in range(size):
                row.append(scale * self.sum())
                if j < size - 1:
                    self.need('&')
            if i < size - 1:
                self.need('\\\\')
            rows.append(row)
        self.need('\\end', '{', *'pmatrix', '}')
        return rows


def read_answer(text, at, read):
    """I valori dei casi di text che valgono in at; read legge un valore."""
    cases = '\\begin{cases}'
    reader = Reader(text, at)
    if not text.startswith(cases):
        v = read(reader)
        return [v]
    reader.need('\\begin', '{', *'cases', '}')
    found = []
    while True:
        start = reader.i
        reader.skip_value()
        reader.need('&')
        holds = reader.condition()
        after = reader.i
        if holds:
            reader.i = start
            found.append(read(reader))
            reader.need('&')
            reader.i = after
        if reader.take('\\\\'):
            continue
        reader.need('\\end', '{', *'cases', '}')
        return found


# --- I problemi --------------------------------------------------------------

class Problem:
    """Un problema: il testo, i punti dove provarlo, e judge(risposta, punto),
    che dice se la risposta è giusta lì. truth è noto per gli enunciati."""

    def __init__(self, kind, text, points, judge, truth=None):
        self.kind, self.text, self.points, self.judge, self.truth = kind, text, points, judge, truth

    def wrong(self, answer):
        """Il primo punto in cui la risposta è sbagliata, o None."""
        for at in self.points:
            try:
                if not self.judge(answer, at):
                    return at
            except ZeroDivisionError:
                return at
        return None


def entry(rng, names):
    kind = rng.random()
    if kind < 0.3:
        return constant(rng.choice([0, 0, 1, 1, 1, 2, -1]))
    p = letter(rng.choice(names))
    if kind < 0.7:
        return p
    if kind < 0.8:
        return add(p, constant(rng.choice([-2, -1, 1, 2])))
    if kind < 0.88:
        return mul(p, constant(rng.choice([-1, 2, 3])))
    if kind < 0.95:
        return mul(p, letter(rng.choice(names)))
    return add(p, letter(rng.choice(names)), rng.choice([-1, 1]))


def matrix_text(rows):
    return '\\begin{pmatrix} ' + ' \\\\ '.join(' & '.join(latex(v) for v in r) for r in rows) + ' \\end{pmatrix}'


def equations(rows, right, size):
    """Le equazioni di rows · (x, y, ...) = right, scritte una per una."""
    lines = []
    for row, b in zip(rows, right):
        text = ''
        for name, p in zip(UNKNOWNS[:size], row):
            if not p:
                continue
            one = len(p) == 1
            body = latex(p) if one else '(' + latex(p) + ')'
            body = {'1': '', '-1': '-'}.get(body, body) + name
            text += body if not text else (' - ' + body[1:] if body[0] == '-' else ' + ' + body)
        lines.append((text or '0') + ' = ' + latex(b))
    return ' \\land '.join(lines)


def numbers(rows, at):
    return [[value(p, at) for p in r] for r in rows]


def same_set(found, rows, right):
    """La coppia (punto, direzioni) è l'insieme delle soluzioni?"""
    full = [r + [b] for r, b in zip(rows, right)]
    r = rank(rows)
    if rank(full) != r:
        return found is None
    if found is None:
        return False
    point, directions = found
    times = [sum(u * v for u, v in zip(row, point)) for row in rows]
    flat = all(sum(u * v for u, v in zip(row, d)) == 0 for d in directions for row in rows)
    return times == right and flat and (rank(directions) if directions else 0) == len(point) - r


def make(rng, kind, names, domain):
    """Un problema a caso della forma kind con queste lettere."""
    prefix = '\\forall %s \\in \\mathbb{%s}\\ ' % (', '.join(names), domain)
    if kind in ('rank', 'region'):
        m, n = rng.choice([(2, 2), (2, 3), (3, 2), (3, 3), (3, 4)] if kind == 'rank' else [(2, 2), (2, 3), (3, 3)])
    else:
        m = n = rng.choice([2, 2, 3])
    rows = [[entry(rng, names) for _ in range(n)] for _ in range(m)]
    text = matrix_text(rows)
    if kind == 'rank':
        judge = lambda answer, at: (lambda v: v and all(u == rank(numbers(rows, at)) for u in v))(read_answer(answer, at, Reader.sum))
        return Problem(kind, prefix + '(\\operatorname{rank} ' + text + ')', points(rng, names, domain, [rows]), judge)
    if kind == 'region':
        r = rng.randint(0, min(m, n))
        relation = rng.choice(['=', '\\le', '\\ge', '\\ne'])
        compare = {'=': lambda u: u == r, '\\le': lambda u: u <= r, '\\ge': lambda u: u >= r, '\\ne': lambda u: u != r}[relation]

        def judge(answer, at):
            holds = compare(rank(numbers(rows, at)))
            if answer == '\\emptyset':
                return not holds
            if answer.startswith('\\forall'):
                return holds
            return Reader(answer, at).condition() == holds
        where = '(%s) \\in \\mathbb{%s}^{%d}' % (', '.join(names), domain, len(names)) if len(names) > 1 else '%s \\in \\mathbb{%s}' % (names, domain)
        return Problem(kind, '\\{%s \\mid \\operatorname{rank} %s %s %d\\}' % (where, text, relation, r), points(rng, names, domain, [rows]), judge)
    if kind == 'det':
        judge = lambda answer, at: read_answer(answer, at, Reader.sum) == [value(determinant(rows), at)]
        return Problem(kind, prefix + '(\\det ' + text + ')', points(rng, names, domain, [rows]), judge)
    if kind == 'inverse':
        def judge(answer, at):
            m = numbers(rows, at)
            def read(reader):
                return None if reader.take('\\nexists') else reader.matrix(n)
            found = read_answer(answer, at, read)
            if rank(m) < n:
                return bool(found) and all(f is None for f in found)
            one = [[Fraction(int(i == j)) for j in range(n)] for i in range(n)]
            return bool(found) and all(f is not None and [[sum(m[i][k] * f[k][j] for k in range(n)) for j in range(n)] for i in range(n)] == one for f in found)
        return Problem(kind, prefix + '(' + text + '^{-1})', points(rng, names, domain, [rows]), judge)
    right = [entry(rng, names) for _ in range(m)]
    unknowns = '(%s) \\in \\mathbb{%s}^{%d}' % (', '.join(UNKNOWNS[:n]), domain, n)
    full = [r + [b] for r, b in zip(rows, right)]
    places = points(rng, names, domain, [rows, full])
    if kind == 'system':
        def judge(answer, at):
            found = read_answer(answer, at, lambda reader: reader.solution_set(n))
            return bool(found) and all(same_set(f, numbers(rows, at), [value(b, at) for b in right]) for f in found)
        return Problem(kind, prefix + '\\{%s \\mid %s\\}' % (unknowns, equations(rows, right, n)), places, judge)

    # Gli enunciati: P è il determinante, o P con un coefficiente cambiato.
    exact = determinant(rows)
    wrong = add(exact, rng.choice([constant(rng.choice([-1, 1])), letter(rng.choice(names))])) if rng.random() < 0.5 else exact
    shape = rng.choice(['det', 'rank', 'unique', 'solvable', 'kernel', 'set'])
    zero = ' \\land '.join(p.replace(' = ' + latex(b), ' = 0') for p, b in zip(equations(rows, right, n).split(' \\land '), right))
    if shape == 'det':
        body, holds = '\\det %s = %s' % (text, latex(wrong)), lambda at: value(exact, at) == value(wrong, at)
    elif shape == 'rank':
        body = '\\operatorname{rank} %s = %d \\iff %s \\ne 0' % (text, n, latex(wrong))
        holds = lambda at: (rank(numbers(rows, at)) == n) == (value(wrong, at) != 0)
    elif shape in ('unique', 'solvable'):
        body = '%s \\ne 0 \\implies \\exists%s %s\\ (%s)' % (latex(wrong), '!' if shape == 'unique' else '', unknowns, equations(rows, right, n))

        def holds(at):
            if value(wrong, at) == 0:
                return True
            r = rank(numbers(rows, at))
            return rank(numbers(full, at)) == r and (r == n or shape == 'solvable')
    elif shape == 'kernel':
        body = '\\exists %s\\ (%s \\land (%s)) \\iff %s = 0' % (unknowns, zero, ' \\lor '.join(u + ' \\ne 0' for u in UNKNOWNS[:n]), latex(wrong))
        holds = lambda at: (rank(numbers(rows, at)) < n) == (value(wrong, at) == 0)
    else:
        body = '\\{%s \\mid %s\\} = \\emptyset \\iff \\operatorname{rank} %s < \\operatorname{rank} %s' % (unknowns, equations(rows, right, n), text, matrix_text(full))
        holds = lambda at: True
    known = True if wrong == exact or shape == 'set' else None
    return Problem('claim', prefix + '(' + body + ')', points(rng, names, domain, [rows, full, [[wrong]], [[add(exact, wrong, -1)]]]), lambda answer, at: holds(at), known)


# --- Il programma, il verificatore e le alterazioni --------------------------

def run_engine(program, problems, folder, seed):
    """Le righe di risposta del programma e i certificati che ha scritto."""
    source, certificates = folder / ('mparam_%d.tex' % seed), folder / ('mparam_%d.cert' % seed)
    source.write_text('\\begin{enumerate}\n' + ''.join('\\item $\\displaystyle %s$\n' % p.text for p in problems) + '\\end{enumerate}\n', encoding='utf-8')
    run = subprocess.run([program, '--certificates', str(certificates), str(source)], capture_output=True, text=True, timeout=7200, cwd=folder)
    lines = [re.sub(r'^\s*\d+\. ', '', l) for l in run.stdout.splitlines() if re.match(r'\s*\d+\. ', l)]
    if len(lines) != len(problems) or run.returncode not in (0, 1):
        print('BUG: the program answered %d of %d problems (exit %d) %s' % (len(lines), len(problems), run.returncode, run.stderr[-500:]))
        sys.exit(1)
    text = certificates.read_text(encoding='utf-8') if certificates.exists() else ''
    return lines, re.findall(r'^certificate parameter-cases\n.*?\nend$', text, re.M | re.S)


def hex_field(certificate, name):
    return bytes.fromhex(re.search(r'^%s \d+ ([0-9a-f]*)$' % name, certificate, re.M).group(1)).decode()


def with_field(certificate, name, text):
    raw = text.encode()
    return re.sub(r'^%s \d+ [0-9a-f]*$' % name, lambda _: '%s %d %s' % (name, len(raw), raw.hex()), certificate, count=1, flags=re.M)


def altered_text(rng, text, names):
    """text con una sola cosa cambiata, o None se non c'è nulla da cambiare."""
    places = [m for m in re.finditer(r'\\neq|\\land|\\lor|\\nexists|\\emptyset|(?<!\\)\b\d+\b|(?<![\\a-zA-Z{])[%s](?![a-zA-Z])| [=+-] ' % names, text)]
    if not places:
        return None
    m = rng.choice(places)
    t = m.group()
    swaps = {'\\neq': '=', ' = ': ' \\neq ', '\\land': '\\lor', '\\lor': '\\land', ' + ': ' - ', ' - ': ' + ', '\\nexists': '1', '\\emptyset': '\\{(%s)\\}' % ', '.join(['0'] * 2)}
    new = swaps.get(t) or (str(int(t) + rng.choice([-1, 1])) if t.isdigit() else rng.choice([n for n in names if n != t] or ['0']))
    return text[:m.start()] + new + text[m.end():]


def check_mutations(checker, rng, entries, folder, seed):
    """entries: (problema, certificato, risposta, lettere, altro problema)."""
    trials = []
    for problem, certificate, answer, names, other in entries:
        for _ in range(4):
            changed = {'true': 'false', 'false': 'true'}.get(answer) or altered_text(rng, answer, names)
            if changed and changed != answer:
                trials.append(('answer', problem, changed, with_field(certificate, 'answer', changed)))
        trials.append(('source', other, answer, with_field(certificate, 'source', other.text)))
        tree = certificate.split('\n')
        at = rng.randrange(5, len(tree) - 1)
        tree[at] = re.sub(r'\d+', lambda m: str(int(m.group()) + 1), tree[at], count=1) if rng.random() < 0.5 else ''
        trials.append(('tree', problem, answer, '\n'.join(tree)))
    path = folder / ('mparam_%d_altered.cert' % seed)
    path.write_text('\n'.join(t[3] for t in trials) + '\n', encoding='utf-8')
    run = subprocess.run([checker, str(path)], capture_output=True, text=True, timeout=7200)
    answers = [l.split('. ', 1)[1] for l in run.stdout.splitlines() if re.match(r'\s*\d+\. ', l)]
    if len(answers) != len(trials):
        print('BUG: the checker answered %d of %d altered certificates (exit %d)' % (len(answers), len(trials), run.returncode))
        return
    tally = {}
    for (what, problem, answer, _), said in zip(trials, answers):
        accepted = said.startswith('ACCEPTED')
        key = (what, 'accepted' if accepted else 'refused')
        tally[key] = tally.get(key, 0) + 1
        if not accepted:
            continue
        try:
            wrong = None if answer == 'false' else problem.wrong(answer)
            if answer == 'false' and (problem.truth or problem.kind != 'claim'):
                wrong = 'a true statement'
        except Unreadable as error:
            print('SUSPECT: an accepted altered certificate that cannot be read (%s): %s' % (error, answer))
            continue
        if wrong:
            print('BUG: the checker accepted a wrong %s at %s\n      %s\n      %s' % (what, wrong, problem.text, answer))
    print('seed %d, altered certificates:' % seed, ', '.join('%s %s=%d' % (*k, v) for k, v in sorted(tally.items())))


def main():
    program, checker, seed, count, folder = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), Path(sys.argv[5])
    folder.mkdir(parents=True, exist_ok=True)
    program, checker, folder = str(Path(program).resolve()), str(Path(checker).resolve()), folder.resolve()
    rng = random.Random(seed)
    problems, others, shapes = [], [], []
    for _ in range(count):
        kind = rng.choice(['rank', 'region', 'det', 'inverse', 'system', 'system', 'claim', 'claim'])
        names = LETTERS[:rng.choice([2, 2, 3, 4])]
        domain = rng.choice('RRRQCZ' if kind not in ('inverse', 'system', 'claim') else 'RRRQC')
        if rng.random() < 0.1:
            names, domain = 'a', rng.choice('QZ' if kind in ('rank', 'region', 'det') else 'Q')
        state = rng.getstate()
        problems.append(make(rng, kind, names, domain))
        rng.setstate(state)
        # La stessa forma con le stesse misure ma altri elementi.
        rng.random()
        others.append(make(rng, kind, names, domain))
        shapes.append(names)
    lines, certificates = run_engine(program, problems, folder, seed)
    by_source = {hex_field(c, 'source'): c for c in certificates}
    tally, entries = {}, []
    for number, (problem, line) in enumerate(zip(problems, lines), 1):
        decided = line.startswith(('PROVED', 'FALSE', 'SOLVED'))
        certificate = next((c for s, c in by_source.items() if s.replace('\\displaystyle', '').strip() == problem.text), None)
        done, total = tally.get(problem.kind, (0, 0))
        tally[problem.kind] = (done + decided, total + 1)
        if not decided:
            print('NOTE %d: %s\n      %s' % (number, line[:60] + ' ... ' + (re.search(r'Method detail: (.*?)\. Canonical', line) or [None, line[-160:]])[1], problem.text))
            continue
        if 'certificate checked' not in line:
            print('SUSPECT %d: a verdict without a checked certificate: %s\n      %s' % (number, line[:120], problem.text))
        if problem.kind == 'claim':
            answer = 'true' if line.startswith('PROVED') else 'false'
            wrong = problem.wrong(answer) if answer == 'true' else 'a true statement' if problem.truth else None
            found = re.search(r'counterexample ([^;]*)', line)
            if answer == 'false' and not wrong and found:
                try:
                    at = {}
                    for part in found.group(1).split(','):
                        key, value = part.split('=', 1)
                        reader = Reader(value, {})
                        at[key.strip()] = reader.sum()
                        if reader.peek():
                            raise Unreadable('remaining text in a counterexample')
                except (ValueError, Unreadable, ZeroDivisionError) as error:
                    print('SUSPECT %d: unreadable counterexample %s (%s)' % (number, found.group(1), error))
                else:
                    if problem.judge(answer, at):
                        wrong = 'the counterexample %s, where the statement holds' % found.group(1)
        else:
            answer = line.split('certificate checked: ', 1)[-1] if 'certificate checked: ' in line else hex_field(certificate, 'answer') if certificate else line.split(': ', 1)[-1]
            try:
                wrong = problem.wrong(answer)
            except Unreadable as error:
                print('SUSPECT %d: %s: %s\n      %s' % (number, error, answer, problem.text))
                continue
        if wrong:
            print('BUG %d: wrong at %s\n      %s\n      %s' % (number, wrong, problem.text, line[:400]))
        if certificate:
            entries.append((problem, certificate, hex_field(certificate, 'answer'), shapes[number - 1], others[number - 1]))
    print('seed %d: %d problems,' % (seed, count), ', '.join('%s %d/%d' % (k, *v) for k, v in sorted(tally.items())), '(%d by cases on the letters)' % len(entries))
    check_mutations(checker, rng, entries, folder, seed)


main()
