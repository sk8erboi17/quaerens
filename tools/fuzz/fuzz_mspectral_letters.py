#!/usr/bin/env python3
"""Fuzzing differenziale di charpoly e Spec con più lettere (capitolo 298 di
main.c e di checker.c).

Uso: python3 -I fuzz_mspectral_letters.py <mathresearcher> <seme> <quanti> <cartella di lavoro>

Genera matrici di lato da 1 a 5 con elementi polinomi in a, b, c, d, oppure
in \\cos t e \\sin t: 2 x 2 qualsiasi, simmetriche e antisimmetriche,
triangolari, a blocchi, e matrici P D P^{-1} con P intera unimodulare e D
diagonale o a blocchi, i cui autovalori sono polinomi nascosti; con \\cos t e
\\sin t anche N q + r I, con N di numeri e q, r polinomi, i cui autovalori
sono multipli, anche irrazionali, di q.

L'oracolo non usa il programma. Sceglie dei punti razionali, con molti zeri
e molte coordinate uguali, dove i casi della risposta cambiano; per \\cos t e
\\sin t un punto razionale della circonferenza. In ogni punto valuta gli
elementi scritti nella sorgente e il polinomio caratteristico in modo
esatto, e controlla che:
  - della risposta valga una riga sola;
  - per Spec, ogni valore scritto sia una radice, e i valori distinti siano
    tanti quante le radici distinte nel campo, contate con Sturm;
  - per charpoly, il polinomio scritto valga det(x I - A) in n + 1 interi.

BUG: una di queste cose è falsa. SUSPECT: la risposta non si legge.

Una richiesta lasciata fuori è giustificata se in un punto il polinomio
caratteristico non ha radici razionali: un fattore lineare ne darebbe una in
ogni punto. Altrimenti è contata tra le undecided e stampata.
"""
import importlib.util
import random
import re
import sys
from fractions import Fraction as Q
from math import gcd, isqrt
from pathlib import Path

sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location('vectors', Path(__file__).resolve().with_name('fuzz_mspectral_vectors.py'))
vectors = importlib.util.module_from_spec(spec)
spec.loader.exec_module(vectors)
cells, split = vectors.cells, vectors.split

# Un polinomio è un dizionario {monomio: coefficiente}; un monomio è la tupla
# ordinata delle sue lettere, con 'C' ed 'S' per \cos t e \sin t.


def add(p, q, k=1):
    out = dict(p)
    for m, c in q.items():
        out[m] = out.get(m, 0) + k * c
        if not out[m]:
            del out[m]
    return out


def mul(p, q):
    out = {}
    for m, c in p.items():
        for n, d in q.items():
            out = add(out, {tuple(sorted(m + n)): c * d})
    return out


def tex(p):
    if not p:
        return '0'
    out = ''
    for m, c in p.items():
        body = ''.join({'C': '\\cos(t)', 'S': '\\sin(t)'}.get(x, x) for x in m)
        c = Q(c)
        size = abs(c)
        number = '' if size == 1 and body else str(size) if size.denominator == 1 else f'\\frac{{{size.numerator}}}{{{size.denominator}}}'
        out += (' - ' if c < 0 else ' + ') + number + body
    return out[3:] if out.startswith(' + ') else '-' + out[3:]


def matrix_tex(m):
    return '\\begin{pmatrix} ' + ' \\\\ '.join(' & '.join(tex(x) for x in r) for r in m) + ' \\end{pmatrix}'


def entry(rng, names, degree=1):
    p = {}
    for _ in range(rng.choice([0, 1, 1, 1, 2])):
        m = tuple(sorted(rng.choice(names) for _ in range(rng.choice([0] + [1] * 4 + [degree]))))
        p = add(p, {m: rng.choice([1, 1, 1, -1, 2, -2, 3])})
    return p


def conjugate(rng, m):
    """E m E^{-1} per qualche matrice elementare intera E."""
    n = len(m)
    for _ in range(rng.choice([1, 2, 3]) if n > 1 else 0):
        i, j = rng.sample(range(n), 2)
        k = {(): rng.choice([1, 1, -1, 2])}
        for c in range(n):
            m[i][c] = add(m[i][c], mul(k, m[j][c]))
        for r in range(n):
            m[r][j] = add(m[r][j], mul(k, m[r][i]), -1)
    return m


def random_request(rng):
    """(lettere, operazione, campo, matrice)."""
    op, field = rng.choice(['Spec'] * 4 + ['charpoly']), rng.choice('RRC')
    names = rng.choice([['a', 'b'], ['a', 'b'], ['a', 'b', 'c'], ['a', 'b', 'c', 'd'], ['C', 'S'], ['C', 'S', 'a']])
    kind = rng.choice(['full', 'full', 'symmetric', 'skew', 'triangular', 'hidden', 'hidden', 'blocks', 'large'])
    if 'C' in names and rng.random() < 0.4:
        kind = rng.choice(['hidden', 'multiple'])
    n = {'full': 2, 'symmetric': 2, 'skew': 2, 'large': 3}.get(kind) or rng.choice([2, 3, 3, 4])
    m = [[entry(rng, names, 2) for _ in range(n)] for _ in range(n)]
    if kind == 'symmetric':
        m[1][0] = m[0][1]
    if kind == 'skew':
        m[1][0], m[1][1] = add({}, m[0][1], -1), m[0][0]
    if kind == 'triangular':
        n = rng.choice([2, 3, 4, 5])
        m = [[entry(rng, names) if j >= i else {} for j in range(n)] for i in range(n)]
    if kind in ('hidden', 'blocks'):
        m = [[entry(rng, names) if i == j or (kind == 'blocks' and i // 2 == j // 2) else {} for j in range(n)] for i in range(n)]
        if rng.random() < 0.5 and n > 2:
            m[2][2] = dict(m[0][0])
        if kind == 'hidden' or rng.random() < 0.5:
            m = conjugate(rng, m)
    if kind == 'multiple':
        q, r = [{('C',): rng.randint(-2, 2), ('S',): rng.choice([1, 1, 2, -1])} for _ in range(2)]
        numbers = [[rng.randint(-2, 2) for _ in range(n)] for _ in range(n)]
        if rng.random() < 0.6:
            numbers = [[numbers[min(i, j)][max(i, j)] for j in range(n)] for i in range(n)]
        m = [[add(mul(q, {(): numbers[i][j]}) if numbers[i][j] else {}, r if i == j and n < 4 else {}) for j in range(n)] for i in range(n)]
        m = [[{k: v for k, v in x.items() if v} for x in row] for row in m]
    letters = sorted({'t' if x in 'CS' else x for x in names} | ({'t'} if 'C' in names else set()))
    return letters, op, field, m


def request_tex(letters, op, field, matrix):
    return f'\\forall {", ".join(letters)} \\in \\mathbb{{R}}\\ (\\operatorname{{{op}}}_{{\\mathbb{{{field}}}}}({matrix}))'


def power(x, k):
    out = x if k else 1
    for _ in range(k - 1):
        out = out * x
    return out


def evaluate(text, env, exact=True):
    """Il valore di un'espressione scritta: esatto con exact, altrimenti in
    virgola mobile complessa, con i radicali e l'unità immaginaria."""
    s = text.replace('\\cos(t)', 'C').replace('\\sin(t)', 'S').replace('\\cos t', 'C').replace('\\sin t', 'S').replace('\\lambda', 'z').replace('\\displaystyle', '')
    while '\\frac' in s or '\\sqrt' in s or '^{' in s:
        before = s
        s = re.sub(r'\^\{(\d+)\}', r'^\1', s)
        s = re.sub(r'\\sqrt\{([^{}\\]*)\}', r'R(\1)', s)
        s = re.sub(r'\\frac\{([^{}\\]*)\}\{([^{}\\]*)\}', r'((\1)/(\2))', s)
        if s == before:
            raise ValueError(text)
    s = s.replace(' ', '')
    if not re.fullmatch(r'[0-9a-dtziCSR()^+\-*/]+', s) or '**' in s or '//' in s:
        raise ValueError(text)
    s = re.sub(r'(?<![\^\d])(\d+)', r'N(\1)', s)
    s = re.sub(r'(\)|[a-dtziCS]|\^\d+)(?=[a-dtziCSNR(])', r'\1*', s)
    s = re.sub(r'([a-dtzCS])\^(\d+)', r'E(\1,\2)', s)
    if '^' in s:
        raise ValueError(text)
    kind = Q if exact else (lambda v: complex(float(v)))
    known = {'N': kind, 'E': power, 'i': 1j, 'R': lambda v: complex(v) ** 0.5}
    known.update({k: kind(v) if not isinstance(v, complex) else v for k, v in env.items()})
    if exact and ('R' in s or 'i' in s):
        raise ValueError(text)
    return eval(s, {'__builtins__': {}}, known)


def points(letters, rng):
    """Punti dove provare: valori piccoli, spesso nulli o uguali fra loro."""
    for k in range(36):
        pool = [Q(0), Q(1), Q(-1)] if k < 9 else [Q(x, 2) for x in range(-7, 8)] if k < 27 else [Q(rng.randint(-40, 40), rng.randint(1, 9)) for _ in range(8)]
        env = {x: rng.choice(pool) for x in letters}
        if k % 4 == 3 and len(letters) > 1:
            x, y = rng.sample(letters, 2)
            env[x] = rng.choice([1, -1]) * env[y]
        u = rng.choice(pool)
        env['C'], env['S'] = (1 - u * u) / (1 + u * u), 2 * u / (1 + u * u)
        if rng.random() < 0.15:
            env['C'] = -env['C']
        yield env


def justified(letters, table, rng):
    """True se in un punto il polinomio caratteristico non ha radici
    razionali, e quindi nessun fattore lineare."""
    n = len(table)
    for env in points(letters, rng):
        a = [[evaluate(tex(x), env) for x in r] for r in table]
        det = cells.poly_det([[cells.trim([-a[i][j]] + ([Q(1)] if i == j else [])) for j in range(n)] for i in range(n)])
        k = 1
        for c in det:
            k = k * c.denominator // gcd(k, c.denominator)
        z = [int(c * k) for c in det]
        if not z[0] or abs(z[0]) > 10 ** 8 or abs(z[-1]) > 10 ** 8:
            continue
        sides = [[d for e in range(1, isqrt(abs(x)) + 1) if x % e == 0 for d in (e, abs(x) // e)] for x in (z[0], z[-1])]
        if not any(sum(c * Q(g * u, v) ** i for i, c in enumerate(z)) == 0 for u in sides[0] for v in sides[1] for g in (1, -1)):
            return True
    return False


def holds(condition, env):
    for part in condition.split(' \\land '):
        m = re.fullmatch(r'(.*) (=|\\ne|\\ge|<) 0', part)
        v = evaluate(m.group(1), env)
        if not {'=': v == 0, '\\ne': v != 0, '\\ge': v >= 0, '<': v < 0}[m.group(2)]:
            return False
    return True


def problem(answer, letters, op, field, matrix, rng):
    """None se la risposta è giusta in ogni punto provato, altrimenti il
    motivo. matrix è il testo della matrice nella sorgente."""
    head = f'({", ".join(letters)})' if len(letters) > 1 else letters[0]
    shown = re.fullmatch(r'\\left\((.*?) \\mapsto (.*)\\right\)', answer, re.S)
    if shown and shown.group(1) != head:
        raise ValueError(answer)
    shown = shown.group(2) if shown else answer
    rows = [(shown, None)]
    if shown.startswith('\\begin{cases}'):
        rows = [split(r, ' & ') for r in split(shown[len('\\begin{cases}'):-len('\\end{cases}')], ' \\\\ ')]
    inner = re.fullmatch(r'\s*\\begin\{pmatrix\}(.*)\\end\{pmatrix\}\s*', matrix, re.S).group(1)
    table = [r.split('&') for r in inner.split('\\\\')]
    n = len(table)
    if any(len(r) != n for r in table):
        raise ValueError(matrix)
    for env in points(letters, rng):
        a = [[evaluate(x, env) for x in r] for r in table]
        where = ', '.join(f'{k} = {env[k]}' for k in sorted(env))
        here = [v for v, c in rows if c is None or holds(c, env)]
        if len(here) != 1:
            return f'{len(here)} rows hold at {where}'
        constant = [[cells.trim([x]) for x in r] for r in a]
        if op == 'charpoly':
            for z in range(n + 1):
                d = cells.poly_det([[cells.trim([(z if i == j else 0) - a[i][j]]) for j in range(n)] for i in range(n)])
                if evaluate(here[0], {**env, 'z': Q(z)}) != (d[0] if d else 0):
                    return f'the written polynomial is not det(xI - A) at {where}'
            continue
        want, real = [], 0
        for z in cells.classes(constant, Q(0)).values():
            z = z[0] if isinstance(z, tuple) else z
            want += cells.numeric_roots(z)
            real += cells.real_roots(z)
        got = []
        if here[0] != '\\varnothing':
            for x in split(re.fullmatch(r'\\\{(.*)\\\}', here[0], re.S).group(1), ', '):
                v = evaluate(x, env, False)
                if not any(abs(v - w) < 1e-9 * (1 + abs(v)) for w in got):
                    got.append(v)
        for v in got:
            if min(abs(v - w) for w in want) > 1e-4 * (1 + abs(v)):
                return f'{v} is not an eigenvalue at {where}'
            if field == 'R' and abs(v.imag) > 1e-9:
                return f'{v} is not real at {where}'
        if len(got) != (real if field == 'R' else len(want)):
            return f'{len(got)} eigenvalues are written, {real if field == "R" else len(want)} exist at {where}'
    return None


def false_letters(source, answer, rng):
    """Legge la sorgente di una richiesta e ne giudica la risposta."""
    m = re.fullmatch(r'\\forall ([a-dt](?:, ?[a-dt])*) \\in \\mathbb\{R\}\\ \(\\operatorname\{(Spec|charpoly)\}_\{\\mathbb\{([RC])\}\}\((.*)\)\)', source.replace('\\displaystyle ', ''), re.S)
    return problem(answer, re.split(', ?', m.group(1)), m.group(2), m.group(3), m.group(4), rng)


def main():
    engine, seed, count, work = Path(sys.argv[1]).resolve(), int(sys.argv[2]), int(sys.argv[3]), Path(sys.argv[4]).resolve()
    work.mkdir(parents=True, exist_ok=True)
    rng, tally = random.Random(seed), {}
    for index in range(count):
        letters, op, field, m = random_request(rng)
        request = request_tex(letters, op, field, matrix_tex(m))
        if op == 'Spec' and len(letters) == 1 and 'cos' not in request and 'sin' not in request:
            continue
        answer = cells.run(engine, work, request)
        if not answer.startswith('SOLVED'):
            kind = 'outside, no linear factor' if 'no linear factor' in answer and justified(letters, m, rng) else 'undecided'
            if kind == 'undecided':
                print(f'[{index}] undecided {request} => {answer[:300]}')
        else:
            try:
                reason = false_letters(request, answer.split(': ', 1)[1], rng)
                kind = 'BUG' if reason else 'solved'
                if reason:
                    print(f'[{index}] BUG {request} => {answer}: {reason}')
            except (ValueError, AttributeError, SyntaxError, IndexError, TypeError, KeyError) as e:
                kind = 'SUSPECT'
                print(f'[{index}] SUSPECT unreadable {request} => {answer}: {e!r}')
        tally.setdefault(op, {}).setdefault(kind, 0)
        tally[op][kind] += 1
    for op in sorted(tally):
        print(op, ', '.join(f'{k}: {v}' for k, v in sorted(tally[op].items())))


if __name__ == '__main__':
    main()
