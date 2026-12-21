#!/usr/bin/env python3
"""Fuzzing differenziale dei vettori e delle fattorizzazioni con un parametro
reale (297e-2 e 297e-3 di main.c, 297b-2 e 297b-3 di checker.c).

Uso: python3 -I fuzz_mspectral_vectors.py <mathresearcher> <seme> <quanti> <cartella di lavoro>

Prende le matrici a caso di fuzz_mspectral_cells.py, o simmetriche, o con un
autovalore doppio, e per ognuna chiede per ogni a uno di: eigenspaces,
JordanChains, Jordan, OrthogonalDiagonalization, LU (anche rettangolari).

L'oracolo non usa il programma. In ogni valore t del parametro legge le
matrici scritte, calcola i loro elementi e controlla la definizione:
  LU:    P permutazione, L triangolare con 1 sulla diagonale, U con zeri
         sotto, P A = L U. I conti sono esatti, anche in un t algebrico.
  altri: con 60 cifre (Wide) quando t è razionale, con la precisione dei
         double dove t o l'autovalore è una radice approssimata; l'errore
         ammesso segue la precisione. (A - x I) v = 0 per i primi vettori
         di una catena e = v precedente per gli altri; le colonne
         indipendenti (rango numerico); le dimensioni e le lunghezze uguali a
         quelle calcolate in modo esatto con i ranghi delle potenze; ogni
         autovalore del campo presente una volta. Per (J, P): A P = P J, P
         invertibile, J una forma di Jordan; per (Q, D): Q^T Q = I, A Q = Q D.
I valori t sono gli estremi scritti, punti vicini, una griglia di razionali
e i valori speciali che l'oracolo si calcola da sé.

BUG: un valore scritto sbagliato in un t, o le righe dei casi non
ricoprono la retta una volta sola. SUSPECT: la risposta non si legge.
"""
import importlib.util
import random
import re
import sys
from decimal import Decimal, getcontext
from fractions import Fraction as Q
from pathlib import Path

sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location('systems', Path(__file__).resolve().with_name('fuzz_mspectral_systems.py'))
systems = importlib.util.module_from_spec(spec)
spec.loader.exec_module(systems)
cells = systems.cells
getcontext().prec = 60


def random_request(rng):
    """(operazione, campo, matrice)."""
    op = rng.choice(['eigenspaces', 'eigenspaces', 'JordanChains', 'Jordan', 'Jordan', 'OrthogonalDiagonalization', 'LU'])
    field = rng.choice('RC') if op != 'OrthogonalDiagonalization' else 'R'
    if op == 'LU':
        n, m = rng.choice([(2, 2), (2, 3), (3, 2), (3, 3)])
        return op, field, [[cells.entry(rng, 0.5) for _ in range(m)] for _ in range(n)]
    if op == 'OrthogonalDiagonalization':
        n = rng.choice([2, 2, 3])
        m = [[[] for _ in range(n)] for _ in range(n)]
        for i in range(n):
            for j in range(i, n):
                m[i][j] = m[j][i] = cells.entry(rng, 0.4)
        if n == 3:
            k = rng.choice([0, 2])
            for j in range(3):
                if j != k:
                    m[k][j] = m[j][k] = []
            if rng.random() < 0.4:
                p, d = cells.entry(rng, 0.6), cells.entry(rng, 0.6)
                m = [[d if i == j else p for j in range(3)] for i in range(3)]
        return op, field, m
    if rng.random() < 0.6:
        # P T P^{-1} con T triangolare a due o tre blocchi e P unimodulare.
        n = rng.choice([2, 3, 3, 4])
        values = [cells.entry(rng, 0.5) for _ in range(2)]
        m = [[values[min(i // 2, 1)] if i == j else cells.entry(rng, 0.4) if j > i else [] for j in range(n)] for i in range(n)]
        for _ in range(rng.choice([0, 1, 2])):
            i, j = rng.sample(range(n), 2)
            k = [Q(rng.choice([-1, 1, 2]))]
            for c in range(n):
                m[i][c] = cells.padd(m[i][c], cells.pmul(k, m[j][c]))
            for r in range(n):
                m[r][j] = cells.padd(m[r][j], cells.pmul(k, m[r][i]), -1)
        return op, field, m
    while True:
        m = cells.random_matrix(rng)
        if len(m) < 4:
            return op, field, m


class Wide:
    """Un numero complesso con 60 cifre decimali. Per t razionale i radicali
    scritti si calcolano con un errore di circa 1e-58: un determinante di
    1e-10, normale vicino a un valore eccezionale, resta ben distinto da
    zero, cosa che con i double non è vera."""

    def __init__(self, re, im=0):
        self.re, self.im = decimal(re), decimal(im)

    @staticmethod
    def lift(x):
        return x if isinstance(x, Wide) else Wide(x.real, x.imag) if isinstance(x, complex) else Wide(x)

    def __add__(self, o):
        o = Wide.lift(o)
        return Wide(self.re + o.re, self.im + o.im)

    def __neg__(self):
        return Wide(-self.re, -self.im)

    def __sub__(self, o):
        return self + -Wide.lift(o)

    def __mul__(self, o):
        o = Wide.lift(o)
        return Wide(self.re * o.re - self.im * o.im, self.re * o.im + self.im * o.re)

    def __truediv__(self, o):
        o = Wide.lift(o)
        n = o.re * o.re + o.im * o.im
        if n == 0:
            raise ZeroDivisionError
        return Wide((self.re * o.re + self.im * o.im) / n, (self.im * o.re - self.re * o.im) / n)

    __radd__, __rmul__ = __add__, __mul__

    def __rsub__(self, o):
        return Wide.lift(o) - self

    def __rtruediv__(self, o):
        return Wide.lift(o) / self

    def __eq__(self, o):
        o = Wide.lift(o)
        return self.re == o.re and self.im == o.im

    def __abs__(self):
        return float((self.re * self.re + self.im * self.im).sqrt())

    def __complex__(self):
        return complex(float(self.re), float(self.im))

    def root(self):
        """La radice quadrata principale di un reale."""
        if self.im != 0:
            raise ValueError('the root of a number that is not real')
        return Wide(self.re.sqrt()) if self.re >= 0 else Wide(0, (-self.re).sqrt())


def decimal(x):
    return Decimal(x.numerator) / Decimal(x.denominator) if isinstance(x, Q) else Decimal(x)


def tolerance(t, root=None):
    """L'errore ammesso: i conti partono da double quando t è irrazionale o
    l'autovalore viene dalle radici numeriche di un polinomio."""
    return 1e-30 if root is None and isinstance(cells.exact(t), Q) else 1e-6


def evaluate(text, t, root=None):
    """Il valore di un'espressione scritta, con a = t e \\lambda = root:
    esatto se t è esatto e non ci sono radicali, altrimenti Wide."""
    s = text.strip()
    while '\\frac' in s or '\\sqrt' in s or '^{' in s:
        before = s
        s = re.sub(r'\^\{(\d+)\}', r'**\1', s)
        s = re.sub(r'\\sqrt\{([^{}\\]*)\}', r'S(\1)', s)
        s = re.sub(r'\\frac\{([^{}\\]*)\}\{([^{}\\]*)\}', r'((\1)/(\2))', s)
        if s == before:
            s = s.replace('\\lambda', 'z', 1)
            if s == before:
                raise ValueError(text)
    s = s.replace('\\lambda', 'z').replace(' ', '')
    if not re.fullmatch(r'[0-9aizS()+\-*/]+', s):
        raise ValueError(text)
    s = re.sub(r'\*\*(\d+)', r'^\1', s)
    s = re.sub(r'(?<![\^\d])(\d+)', r'N(\1)', s)
    s = re.sub(r'(\)|[aiz]|\^\d+)(?=[aizNS(])', r'\1*', s)
    s = re.sub(r'([az])\^(\d+)', r'E(\1,\2)', s)
    exact = root is None and 'S' not in s and 'i' not in s
    known = {'a': cells.exact(t) if exact else number(cells.exact(t)), 'N': Q if exact else Wide, 'E': systems.power, 'z': root if root is None else Wide.lift(root), 'i': Wide(0, 1), 'S': lambda v: v.root()}
    return eval(s, {'__builtins__': {}}, known)


def split(text, separator):
    """Divide text dove separator sta fuori da parentesi e ambienti."""
    out, depth, last, k = [], 0, 0, 0
    while k < len(text):
        if text.startswith('\\begin{', k) or text.startswith('\\end{', k):
            depth += 1 if text.startswith('\\begin{', k) else -1
            k = text.index('}', k) + 1
            continue
        if text.startswith('\\{', k) or text.startswith('\\}', k):
            depth += 1 if text[k + 1] == '{' else -1
            k += 2
            continue
        if depth == 0 and text.startswith(separator, k):
            out.append(text[last:k])
            k += len(separator)
            last = k
            continue
        depth += text[k] in '({'
        depth -= text[k] in ')}'
        k += 1
    return out + [text[last:]]


def read_pmatrix(text, t, root=None):
    inner = re.fullmatch(r'\\begin\{pmatrix\}(.*)\\end\{pmatrix\}', text.strip(), re.S).group(1)
    return [[evaluate(x, t, root) for x in row.split(' & ')] for row in inner.split(' \\\\ ')]


def number(x):
    return x if isinstance(x, Wide) else Wide(x) if isinstance(x, (Q, int)) else Wide(float(x))


def small(x, size, eps):
    return abs(x) < 10 * eps * (1 + size)


def wide_rank(a, eps):
    """Il rango numerico, con i pivot più grandi."""
    a = [[number(x) for x in r] for r in a]
    for c in range(len(a[0])):
        s = max(abs(r[c]) for r in a) or 1
        for r in a:
            r[c] /= s
    r = 0
    for _ in range(len(a[0])):
        best = max(((abs(a[i][j]), i, j) for i in range(r, len(a)) for j in range(r, len(a[0]))), default=(0, 0, 0))
        if best[0] < eps:
            break
        _, i, j = best
        a[r], a[i] = a[i], a[r]
        for row in a:
            row[r], row[j] = row[j], row[r]
        for i in range(r + 1, len(a)):
            k = a[i][r] / a[r][r]
            a[i] = [x - k * y for x, y in zip(a[i], a[r])]
        r += 1
        if r == min(len(a), len(a[0])):
            break
    return r


def structure(m, t):
    """Le classi di autovalori: [(radici, lunghezze)], una riga per ogni
    fattore per cui tutte le radici hanno le stesse lunghezze garantite, o
    None se lo stesso fattore mescola strutture diverse."""
    a, out = cells.substitute(m, t), []
    n = len(a)
    for k, (z, geo) in cells.classes(m, t).items():
        d, ranks, at = len(z) - 1, [n], cells.at_matrix(z, a)
        power = at
        for _ in range(k):
            ranks.append(cells.rank(power))
            power = cells.mmul(power, at)
        drops = [(ranks[i] - ranks[i + 1]) for i in range(k)] + [0]
        if any(x % d for x in drops):
            return None
        drops = [x // d for x in drops]
        lengths = [i + 1 for i in range(k) for _ in range(drops[i] - drops[i + 1])]
        out.append((cells.numeric_roots(z), sorted(lengths, reverse=True), cells.real_roots(z)))
    return out


def chain_problem(a, root, columns, lengths, eps):
    """None se le colonne sono catene con quelle lunghezze per root."""
    n, at = len(a), 0
    size = 1 + max(abs(x) for r in a for x in r) + abs(root)
    for length in lengths:
        for k in range(length):
            v = [columns[i][at] for i in range(n)]
            scale = size * (1 + max(abs(x) for x in v))
            for i in range(n):
                got = sum((a[i][j] * v[j] for j in range(n)), Wide(0)) - root * v[i] - (columns[i][at - 1] if k else 0)
                if not small(got, scale, eps):
                    return 'a written vector is not in a chain of its eigenvalue'
            at += 1
    if at != len(columns[0]):
        return 'the lengths do not add up to the number of vectors'
    return None if wide_rank(columns, eps) == at else 'the written vectors are dependent'


def check_pairs(text, op, m, t, field):
    """Autospazi o catene: un insieme di coppie, anche descritte."""
    want = structure(m, t)
    if want is None:
        return None
    every = [z for roots, _, _ in want for z in roots]
    close = any(abs(x - y) < 3e-2 * (1 + abs(x)) for i, x in enumerate(every) for y in every[:i])
    a = [[number(x) for x in r] for r in cells.substitute(m, t)]
    found, used = [], []
    for piece in split(text, ' \\cup '):
        if piece == '\\varnothing':
            continue
        inner = re.fullmatch(r'\\\{(.*)\\\}', piece.strip(), re.S).group(1)
        parts = split(inner, ' \\mid ')
        if len(parts) > 1:
            equation = parts[1].split(' \\land ')[1].replace(' = 0', '')
            for roots, _, real in want:
                for z in roots:
                    value = evaluate(equation, t, z)
                    if abs(value) < 1e-5 * (1 + abs(z)) ** 4 and (field == 'C' or abs(z.imag) < 1e-9):
                        found.append((z, parts[0].strip()[1:-1]))
        else:
            for item in split(inner, ', '):
                found.append((None, item.strip()[1:-1]))
    seen = 0
    for root, item in found:
        fields = split(item, ', ')
        eps = tolerance(t, root)
        if close and eps > 1e-9:
            return None
        z = Wide.lift(root) if root is not None else number(evaluate(fields[0], t))
        distance, lengths, w = min(((abs(z - w), lengths, w) for roots, lengths, _ in want for w in roots), key=lambda x: x[0])
        if distance > 1e-6 * (1 + abs(w)):
            return f'{complex(z)} is not an eigenvalue'
        if w in used:
            return f'the eigenvalue {w} is written twice'
        used.append(w)
        if op == 'eigenspaces':
            body, want_lengths = re.fullmatch(r'\\operatorname\{span\}\((.*)\)', fields[1], re.S).group(1), [1] * len(lengths)
        else:
            body, want_lengths = fields[1], lengths
            if [int(x) for x in fields[2].strip('()').split(', ')] != lengths:
                return f'the chains of {z} have lengths {lengths}'
        columns = [[number(x) for x in r] for r in read_pmatrix(body, t, root)]
        if len(columns[0]) != sum(want_lengths):
            return f'{len(columns[0])} vectors are written for {z}, {sum(want_lengths)} are needed'
        reason = chain_problem(a, z, columns, want_lengths, eps)
        if reason:
            return reason
        seen += 1
    count = sum(real if field == 'R' else len(roots) for roots, _, real in want)
    return None if seen == count else f'{seen} eigenvalues are written, {count} exist'


def product(a, b):
    return [[sum((a[i][k] * b[k][j] for k in range(len(b))), 0) for j in range(len(b[0]))] for i in range(len(a))]


def check_matrices(text, op, m, t):
    """(P, L, U), (J, P) o (Q, D)."""
    parts = [read_pmatrix(x, t) for x in split(text.strip()[1:-1], ', ')]
    a = cells.substitute(m, t)
    if op == 'LU':
        p, l, u = parts
        n = len(a)
        if sorted(tuple(r) for r in p) != sorted(tuple(Q(int(i == j)) for j in range(n)) for i in range(n)):
            return 'P is not a permutation'
        if any(l[i][j] != int(i == j) for i in range(n) for j in range(i, n)) or any(u[i][j] != 0 for i in range(n) for j in range(min(i, len(a[0])))):
            return 'L or U is not triangular'
        left, right = product(p, a), product(l, u)
        return None if all(x == y for r, s in zip(left, right) for x, y in zip(r, s)) else 'P A is not L U'
    a = [[number(x) for x in r] for r in a]
    first, second = ([[number(x) for x in r] for r in p] for p in parts)
    n, eps = len(a), tolerance(t)
    basis, middle = (second, first) if op == 'Jordan' else (first, second)
    if len(basis) != n or len(basis[0]) != n:
        return 'the basis is not square'
    size = 1 + max(abs(x) for r in a for x in r)
    size *= 1 + max(abs(x) for r in basis for x in r)
    if any(not small(x - y, size, eps) for r, s in zip(product(a, basis), product(basis, middle)) for x, y in zip(r, s)):
        return 'the basis does not transform the matrix'
    for i in range(n):
        for j in range(n):
            x = middle[i][j]
            if j not in (i, i + 1) and x != 0 or (j == i + 1 and (op != 'Jordan' and x != 0 or x not in (0, 1) or (x == 1 and not small(middle[i][i] - middle[j][j], size, eps)))):
                return 'the middle matrix is not in canonical form'
    if op == 'Jordan':
        return None if wide_rank(basis, eps) == n else 'P is not invertible'
    gram = product([list(r) for r in zip(*basis)], basis)
    return None if all(small(gram[i][j] - int(i == j), size, eps) for i in range(n) for j in range(n)) else 'Q is not orthogonal'


def special(m, op):
    """I valori speciali: per LU dove un minore d'angolo cambia, e tutti i
    minori di ordine 1 e 2 delle prime colonne, che contengono i pivot."""
    if op != 'LU':
        return cells.special(m)
    out = []
    for k in range(1, min(len(m), len(m[0])) + 1):
        for rows in cells.combinations(range(len(m)), k):
            d = cells.poly_det([[m[i][j] for j in range(k)] for i in rows])
            out += cells.roots(d) if d else []
    return out


def problem(answer, op, m, field, rng):
    """None se la risposta è giusta per ogni t provato, altrimenti il motivo."""
    names, answer = cells.read_names(answer)
    shown = re.fullmatch(r'\\left\(a \\mapsto (.*)\\right\)', answer, re.S).group(1)
    rows = [(shown, '\\mathbb{R}')]
    if shown.startswith('\\begin{cases}'):
        rows = [split(r, ' & ') for r in split(shown[len('\\begin{cases}'):-len('\\end{cases}')], ' \\\\ ')]
    read = [(v, *cells.read_condition(c, names)) for v, c in rows]
    for t in cells.points([e for r in read for e in r[2]] + special(m, op), rng):
        here = [v for v, holds, _ in read if holds(t)]
        if len(here) != 1:
            return f'{len(here)} rows hold at {float(t)}'
        try:
            reason = check_pairs(here[0], op, m, t, field) if op in ('eigenspaces', 'JordanChains') else check_matrices(here[0], op, m, t)
        except ZeroDivisionError:
            reason = 'a written denominator is zero'
        if reason:
            return f'{reason} at {float(t)}'
    return None


def main():
    engine, seed, count, work = Path(sys.argv[1]).resolve(), int(sys.argv[2]), int(sys.argv[3]), Path(sys.argv[4]).resolve()
    work.mkdir(parents=True, exist_ok=True)
    rng, tally = random.Random(seed), {}
    for index in range(count):
        op, field, m = random_request(rng)
        request = f'\\forall a \\in \\mathbb{{R}}\\ (\\operatorname{{{op}}}_{{\\mathbb{{{field}}}}}({cells.matrix_tex(m)}))'
        answer = cells.run(engine, work, request)
        if not answer.startswith('SOLVED'):
            # Due motivi dichiarati: autovalori non reali, o di grado alto senza radicali.
            declared = 'some eigenvalues are not real' in answer or 'is not written with radicals' in answer
            kind = 'declared outside' if declared else answer.split(':')[0][:40]
            if not declared:
                print(f'[{index}] undecided {request} => {answer[:300]}')
            elif op == 'Jordan' and field == 'R' and 'not real' in answer and all(cells.real_roots(c[0]) == len(c[0]) - 1 for t in cells.points(cells.special(m), rng) for c in cells.classes(m, t).values()):
                kind = 'SUSPECT'
                print(f'[{index}] SUSPECT every sampled eigenvalue is real {request}')
        else:
            try:
                reason = problem(answer.split(': ', 1)[1], op, m, field, rng)
                kind = 'BUG' if reason else 'solved'
                if reason:
                    print(f'[{index}] BUG {request} => {answer}: {reason}')
            except (ValueError, AttributeError, SyntaxError, IndexError, TypeError) as e:
                kind = 'SUSPECT'
                print(f'[{index}] SUSPECT unreadable {request} => {answer}: {e!r}')
        tally.setdefault(op, {}).setdefault(kind, 0)
        tally[op][kind] += 1
    for op in sorted(tally):
        print(op, ', '.join(f'{k}: {v}' for k, v in sorted(tally[op].items())))


if __name__ == '__main__':
    main()
