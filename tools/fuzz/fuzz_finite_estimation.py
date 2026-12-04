"""Verifica gli stimatori su modelli con masse polinomiali positive.

Uso: python3 -I fuzz_finite_estimation.py <eseguibile> <seme> <quanti> <cartella>

L'oracolo interpola le attese valutando la legge in punti razionali. A ogni
punto trova il minimo della somma di quadrati pesata con i moltiplicatori
di Lagrange. Minimi diversi provano l'impossibilità di un minimo uniforme.
Se coincidono in d+1 punti, per ogni direzione di media nulla l'ortogonalità
è un polinomio di grado al più d con d+1 zeri, quindi vale ovunque.
"""
from fractions import Fraction
from math import comb
from pathlib import Path
import random
import re
import subprocess
import sys


def reduce_system(rows, columns):
    """Riduce le equazioni aumentate e individua un vincolo incompatibile."""
    rows = [list(row) for row in rows]
    lead = 0
    for j in range(columns):
        pivot = next((k for k in range(lead, len(rows)) if rows[k][j]), None)
        if pivot is None:
            continue
        rows[pivot], rows[lead] = rows[lead], rows[pivot]
        divisor = rows[lead][j]
        rows[lead] = [v / divisor for v in rows[lead]]
        for k, row in enumerate(rows):
            if k != lead and row[j]:
                rows[k] = [v - row[j] * w for v, w in zip(row, rows[lead])]
        lead += 1
    if any(row[-1] for row in rows[lead:]):
        return None
    return rows[:lead]


def minimum_at(weights, equations):
    """Risolve il duale: t_i è la colonna i dei vincoli per lambda, divisa per w_i."""
    g = [[sum(a * b / w for a, b, w in zip(left[:-1], right[:-1], weights))
          for right in equations] + [left[-1]] for left in equations]
    multipliers = [row[-1] for row in reduce_system(g, len(g))]
    return tuple(sum(mu * row[i] for mu, row in zip(multipliers, equations)) / w
                 for i, w in enumerate(weights))


def tex(q):
    """Scrive una frazione razionale esatta nella notazione del programma."""
    if q.denominator == 1:
        return str(q.numerator)
    return ('-' if q < 0 else '') + rf'\frac{{{abs(q.numerator)}}}{{{q.denominator}}}'


def generate(rng):
    """Distribuisce la massa di ciascuna cella binomiale fra esiti osservabili."""
    degree = rng.randrange(1, 4)
    count = rng.randrange(2, 6)
    columns = []
    for _ in range(degree + 1):
        frequencies = [rng.randrange(4) for _ in range(count)]
        frequencies[rng.randrange(count)] += 1
        columns.append([Fraction(v, sum(frequencies)) for v in frequencies])
    masses = [tuple(row) for row in zip(*columns) if any(row)]
    target = rng.choice([tuple(Fraction(rng.randrange(-2, 4)) for _ in columns),
                         rng.choice(masses), (Fraction(1),) * len(columns)])
    points = [Fraction(i + 1, degree + 2) for i in range(degree + 1)]

    def evaluate(c, p):
        return sum(a * comb(degree, j) * p**j * (1-p)**(degree-j) for j, a in enumerate(c))

    def expression(c):
        return '+'.join(f'({tex(a * comb(degree, j))})p^{{{j}}}(1-p)^{{{degree-j}}}'
                        for j, a in enumerate(c) if a) or '0'

    weights = [[evaluate(c, p) for c in masses] for p in points]
    rows = reduce_system([row + [evaluate(target, p)] for row, p in zip(weights, points)], len(masses))
    answers = [minimum_at(row, rows) for row in weights] if rows is not None else []
    uniform = answers[0] if answers and all(t == answers[0] for t in answers) else None
    item = r'\item $\displaystyle \operatorname{UMVUE}_{p\in(0,1)}(('
    item += ','.join(map(expression, masses)) + '),' + expression(target) + ')$'
    result = r'\varnothing' if uniform is None else r'\left(' + ','.join(map(tex, uniform)) + r'\right)'
    return item, result


def main():
    """Confronta ogni risposta stampata dalla CLI con il minimo pesato."""
    executable, seed, total, folder = sys.argv[1:]
    rng = random.Random(int(seed))
    cases = [generate(rng) for _ in range(int(total))]
    path = Path(folder).resolve()
    path.mkdir(parents=True, exist_ok=True)
    data = path / f'finite_estimation_{seed}.tex'
    data.write_text('\n'.join([r'\documentclass{article}', r'\usepackage{amsmath,amssymb}',
                               r'\begin{document}\begin{enumerate}', *(item for item, _ in cases),
                               r'\end{enumerate}\end{document}']))
    run = subprocess.run([str(Path(executable).resolve()), str(data)], cwd=path, text=True, capture_output=True)
    answers = re.findall(r'^\s*([0-9]+)\. RISOLTO .*?: (.*)$', run.stdout, re.M)
    ok = len(answers) == len(cases) and run.returncode == 0
    for idx, value in answers:
        expected = cases[int(idx) - 1][1]
        if value.strip() != expected:
            print(f'BUG item {idx}: expected {expected}, got {value}')
            ok = False
    if not ok:
        print(run.stdout, run.stderr)
    print(f'{len(answers)}/{len(cases)} answered; seed {seed}; ' + ('PASS' if ok else 'FAIL'))
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
