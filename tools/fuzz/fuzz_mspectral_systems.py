#!/usr/bin/env python3
"""Fuzzing differenziale dei sistemi lineari con un parametro reale (capitoli
33 e 297 di main.c, 297 di checker.c).

Uso: python3 -I fuzz_mspectral_systems.py <mathresearcher> <seme> <quanti> <cartella di lavoro>

Genera a caso sistemi A(a) x = b(a) di 1-4 equazioni in 2-4 incognite, con
coefficienti polinomi in a, in quattro modi: elementi liberi, la lettera sulla
diagonale, una riga combinazione delle altre, una combinazione con un termine
noto perturbato. Per ognuno chiede una di queste cose:
  family: le soluzioni per ogni a;
  set:    \\{a | S(a) = \\emptyset\\} o \\ne \\emptyset, da sola o con un
          confronto o una matrice diagonalizzabile;
  claim:  dopo un insieme risolto, \\forall a (S(a) = \\emptyset \\iff
          risposta), che deve essere dimostrato, e una risposta alterata, che
          l'oracolo conferma diversa e che deve essere FALSE.

L'oracolo non usa il programma. In un valore di a, razionale o algebrico reale
esatto, confronta i ranghi di A e di (A | b) calcolati per eliminazione, e
di un insieme scritto controlla che il punto risolva le equazioni, che le
direzioni risolvano il sistema omogeneo, che siano indipendenti e tante quante
le incognite meno il rango. I valori sono gli estremi scritti nella risposta,
punti vicini, una griglia di razionali e tutti quelli in cui scende il rango
di A o di (A | b), che l'oracolo si calcola dai minori.

BUG: un insieme scritto sbagliato in un valore di a, un enunciato falso
dimostrato o uno vero dichiarato falso. SUSPECT: la risposta non si legge.
"""
import importlib.util
import random
import re
import sys
from fractions import Fraction as Q
from pathlib import Path

sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location('cells', Path(__file__).resolve().with_name('fuzz_mspectral_cells.py'))
cells = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cells)

NAMES = {2: [['x', 'y'], ['x_1', 'x_2'], ['u', 'v']], 3: [['x', 'y', 'z'], ['x_1', 'x_2', 'x_3']], 4: [['x', 'y', 'z', 't'], ['x_1', 'x_2', 'x_3', 'x_4']]}


def random_system(rng):
    """La tabella (A | b): righe di polinomi in a."""
    m = rng.choice([2, 2, 2, 3, 3, 4])
    n = max(1, m + rng.choice([-1, 0, 0, 0, 1]))
    kind = rng.choice(['free', 'diagonal', 'dependent', 'perturbed'])
    density = 0.5 if m == 2 else 0.3
    rows = [[cells.entry(rng, density, rng.choice([1, 1, 2]) if m < 4 else 1) for _ in range(m + 1)] for _ in range(n)]
    if kind == 'diagonal':
        for i in range(n):
            for j in range(m + 1):
                rows[i][j] = [Q(0), Q(1)] if i == j else cells.trim([cells.small(rng)])
    if kind in ('dependent', 'perturbed') and n > 1:
        c = [cells.trim([cells.small(rng, 2)] + ([Q(rng.randint(-1, 1))] if rng.random() < 0.3 else [])) for _ in range(n - 1)]
        rows[-1] = [[] for _ in range(m + 1)]
        for k in range(n - 1):
            for j in range(m + 1):
                rows[-1][j] = cells.padd(rows[-1][j], cells.pmul(c[k], rows[k][j]))
        if kind == 'perturbed':
            rows[-1][rng.randrange(m + 1)] = cells.trim([cells.small(rng), cells.small(rng), Q(1)])
    return rows


def system_tex(rows, names, rng):
    lines = []
    for row in rows:
        left = ''
        for p, x in zip(row, names):
            if not p:
                continue
            c = cells.poly_tex(p)
            if sum(1 for v in p if v) > 1:
                piece = f'({c}){x}'
            else:
                piece = {'1': '', '-1': '-'}.get(c, c) + x
            left += ('' if not left or piece.startswith('-') else '+') + piece
        lines.append((left or '0') + ' = ' + cells.poly_tex(row[-1]))
    body = ' \\land '.join(lines)
    if rng.random() < 0.3:
        body = '\\begin{cases} ' + ' \\\\ '.join(lines) + ' \\end{cases}'
    return f'\\{{({", ".join(names)}) \\in \\mathbb{{R}}^{{{len(names)}}} \\mid {body}\\}}'


def substitute(rows, t):
    return [[cells.value(p, t) for p in row] for row in rows]


def special(rows):
    """I valori di a in cui scende il rango di A o di (A | b)."""
    return [x for a in ([r[:-1] for r in rows], rows) if any(p for r in a for p in r) for x in cells.roots(cells.drop(a))]


def rank(a):
    a, r = [list(x) for x in a], 0
    for c in range(len(a[0]) if a else 0):
        p = next((i for i in range(r, len(a)) if a[i][c] != 0), None)
        if p is None:
            continue
        a[r], a[p] = a[p], a[r]
        for i in range(r + 1, len(a)):
            k = a[i][c] / a[r][c]
            a[i] = [x - k * y for x, y in zip(a[i], a[r])]
        r += 1
    return r


def empty(rows, t):
    a = substitute(rows, t)
    return rank(a) > rank([r[:-1] for r in a])


def component(text, t):
    """Il valore esatto di una componente scritta, polinomio o frazione in a."""
    s = text.strip()
    for _ in range(6):
        s = re.sub(r'\\frac\{((?:[^{}]|\{[^{}]*\})*)\}\{((?:[^{}]|\{[^{}]*\})*)\}', r'((\1)/(\2))', s)
    s = re.sub(r'\^\{(\d+)\}', r'^\1', s).replace(' ', '')
    s = re.sub(r'(?<![\^\d])(\d+)', r'N(\1)', s)
    s = re.sub(r'(\)|a|\^\d+)(?=[aN(])', r'\1*', s)
    s = re.sub(r'\^(\d+)', r'**\1', s)
    if not re.fullmatch(r'[N0-9a()+\-*/]+', s):
        raise ValueError(text)
    return eval(re.sub(r'a\*\*(\d+)', r'P(a,\1)', s), {'__builtins__': {}}, {'a': cells.exact(t), 'N': Q, 'P': power})


def power(x, k):
    r = x
    for _ in range(k - 1):
        r = r * x
    return r


def check_set(text, rows, t):
    """None se l'insieme scritto è quello delle soluzioni in t."""
    a, m = substitute(rows, t), len(rows[0]) - 1
    if text == '\\emptyset':
        return None if rank(a) > rank([r[:-1] for r in a]) else 'the system has solutions'
    inner = re.fullmatch(r'\\\{(.*)\\\}', text, re.S).group(1)
    body, letters = inner, []
    if '\\mid' in inner:
        body, tail = inner.split('\\mid')
        letters = [x.strip() for x in tail.split('\\in')[0].split(',')]
    # Il capitolo 33 scrive il punto con un denominatore comune davanti.
    point, directions, factor = [Q(0)] * m, [], Q(1)
    common = re.match(r'\s*\\frac\{1\}\{((?:[^{}]|\{[^{}]*\})*)\}\s*(?=\()', body)
    if common:
        factor, body = 1 / component(common.group(1), t), body[common.end():]
    tuples = list(re.finditer(r'(?:^|\+|-)\s*([a-z]?)\s*\(', body))
    at = 0
    for hit in tuples:
        if hit.start() < at:
            continue
        depth, k = 1, hit.end()
        while depth:
            depth += (body[k] == '(') - (body[k] == ')')
            k += 1
        at = k
        v = [component(x, t) for x in cells.split_top(body[hit.end():k - 1], ',')]
        if len(v) != m:
            return 'a vector has the wrong length'
        if hit.group(1):
            if hit.group(1) != letters[len(directions)]:
                return 'the free parameters are not the declared ones'
            directions.append(v)
        else:
            point = [factor * x for x in v]
    if len(letters) != len(directions) or len(set(letters)) != len(letters):
        return 'the free parameters are not the declared ones'
    for row in a:
        if sum((c * x for c, x in zip(row, point)), Q(0)) != row[-1]:
            return 'the point does not solve the system'
        for d in directions:
            if sum((c * x for c, x in zip(row, d)), Q(0)) != 0:
                return 'a direction does not solve the homogeneous system'
    want = m - rank([r[:-1] for r in a])
    if len(directions) != want or (directions and rank(directions) != want):
        return f'{len(directions)} directions are written, {want} are needed'
    return None


def condition(text):
    """La condizione scritta da uno dei due capitoli, con i nomi \\alpha_j."""
    names, plain = cells.read_names(text)
    return cells.read_condition(plain.replace('\\neq', '\\ne'), names)


def main():
    engine, seed, count, work = Path(sys.argv[1]).resolve(), int(sys.argv[2]), int(sys.argv[3]), Path(sys.argv[4]).resolve()
    work.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)
    tally = {}

    def note(kind, what):
        tally.setdefault(kind, {}).setdefault(what, 0)
        tally[kind][what] += 1

    for index in range(count):
        rows = random_system(rng)
        system = system_tex(rows, rng.choice(NAMES[len(rows[0]) - 1]), rng)
        if rng.random() < 0.55:
            request = f'\\forall a \\in \\mathbb{{R}}\\ {system}'
            answer = cells.run(engine, work, request)
            if not answer.startswith('SOLVED'):
                note('family', answer.split(':')[0][:40])
                print(f'[{index}] undecided {request} => {answer[:200]}')
                continue
            text = answer.split(': ', 1)[1]
            try:
                names, shown = cells.read_names(text)
                lines = [(shown, '\\mathbb{R}')]
                if shown.startswith('\\begin{cases}'):
                    lines = [r.rsplit(' & ', 1) for r in shown[len('\\begin{cases}'):-len('\\end{cases}')].strip().split(' \\\\ ')]
                read = [(v.strip(), *cells.read_condition(c.strip().replace('\\neq', '\\ne'), names)) for v, c in lines]
                problem, ends = None, [e for r in read for e in r[2]]
                for t in cells.points(ends + special(rows), rng):
                    here = [v for v, holds, _ in read if holds(t)]
                    if len(here) != 1:
                        problem = f'{len(here)} rows hold at {float(t)}'
                    else:
                        reason = check_set(here[0], rows, t)
                        problem = reason and f'{reason} at {float(t)}'
                    if problem:
                        break
            except (ValueError, AttributeError, SyntaxError, IndexError, ZeroDivisionError) as e:
                note('family', 'SUSPECT')
                print(f'[{index}] SUSPECT unreadable {request} => {text}: {e!r}')
                continue
            irrational = any(not isinstance(e, Q) for e in ends)
            note('family', 'BUG' if problem else 'solved, irrational values' if irrational else 'solved')
            if problem:
                print(f'[{index}] BUG {request} => {text}: {problem}')
            continue
        negated = rng.random() < 0.4
        atom = f'{system} {"!ne" if negated else "="} \\emptyset'.replace('!ne', '\\ne')
        truth, change = (lambda t: empty(rows, t) != negated), special(rows)
        body, extra = atom, rng.random()
        if extra < 0.2:
            g = cells.trim([cells.small(rng), cells.small(rng), Q(rng.randint(0, 1))]) or [Q(1), Q(1)]
            body, inner = f'{atom} \\land {cells.poly_tex(g)} > 0', truth
            truth = lambda t, inner=inner, g=g: cells.sign(cells.value(g, t)) > 0 and inner(t)
            change = change + cells.roots(g)
        elif extra < 0.35:
            m, inner = cells.random_matrix(rng), truth
            body = f'{atom} \\lor \\operatorname{{Diagonalizable}}_{{\\mathbb{{C}}}}({cells.matrix_tex(m)})'
            truth = lambda t, inner=inner, m=m: inner(t) or cells.diagonalizable(m, t, 'C')
            change = change + cells.special(m)
        answer = cells.run(engine, work, f'\\{{a \\in \\mathbb{{R}} \\mid {body}\\}}')
        if not answer.startswith('SOLVED'):
            note('set', answer.split(':')[0][:40])
            print(f'[{index}] undecided {body} => {answer[:200]}')
            continue
        # La tabella dei segni (capitolo 20) scrive così tutti e nessun valore.
        text = answer.split(': ', 1)[1]
        text = {'\\forall a \\in \\mathbb{R}': '\\mathbb{R}', '\\nexists a \\in \\mathbb{R}': '\\varnothing'}.get(text, text)
        try:
            holds, ends = condition(text)
        except (ValueError, AttributeError):
            note('set', 'SUSPECT')
            print(f'[{index}] SUSPECT unreadable {body} => {text}')
            continue
        wrong = [t for t in cells.points(ends + change, rng) if holds(t) != truth(t)]
        note('set', 'BUG' if wrong else 'solved')
        if wrong:
            print(f'[{index}] BUG {body} => {text} at {float(wrong[0])}')
            continue
        if text in ('\\mathbb{R}', '\\varnothing') or 'alpha' in text or 'setminus' in text or text.startswith('\\{'):
            continue
        back = cells.run(engine, work, f'\\forall a \\in \\mathbb{{R}}\\ (({body}) \\iff ({text}))')
        note('claim true', back.split(' ')[0].split(':')[0])
        if not back.startswith('PROVED'):
            print(f'[{index}] {"BUG" if back.startswith("FALSE") else "undecided"} true claim {body} iff {text} => {back[:200]}')
        bad = cells.mutate(text, rng)
        if not bad:
            continue
        try:
            other, more = condition(bad)
        except (ValueError, AttributeError):
            continue
        if all(other(t) == holds(t) for t in cells.points(ends + more, rng)):
            continue
        back = cells.run(engine, work, f'\\forall a \\in \\mathbb{{R}}\\ (({body}) \\iff ({bad}))')
        note('claim false', back.split(' ')[0].split(':')[0])
        if not back.startswith('FALSE'):
            print(f'[{index}] {"BUG" if back.startswith("PROVED") else "undecided"} false claim {body} iff {bad} => {back[:200]}')
    for kind in sorted(tally):
        print(kind, ', '.join(f'{k}: {v}' for k, v in sorted(tally[kind].items())))


if __name__ == '__main__':
    main()
