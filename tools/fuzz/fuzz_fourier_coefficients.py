#!/usr/bin/env python3
"""Fuzzing differenziale degli integrali con un parametro intero (la regola
30r di main.c: i coefficienti di Fourier).

Uso: python3 -I fuzz_fourier_coefficients.py <mathresearcher> <seme> <quanti> <cartella di lavoro>

Genera a caso enunciati della famiglia di 30r, mai visti dal programma:
"\\forall n \\in \\mathbb{N}\\ (n \\ge 1 \\implies c_1 \\int_{A_1}^{B_1} x^{k}
\\cos(m n x) \\, dx + c_2 \\int ... = V(n))", con estremi multipli interi di
\\pi, k da 0 a 3, m da 1 a 3, seni e coseni, uno o due integrali. Il valore
V(n) lo scrive lo script, con la primitiva di x^k e^{i w x} in forma chiusa
(\\sum_j (-1)^j k!/(k-j)! x^{k-j} / (i w)^{j+1}) e e^{i m n J \\pi} =
((-1)^{m J})^{n}: un polinomio in \\pi, 1/n e (-1)^{n} a coefficienti
razionali. L'oracolo indipendente controlla V(n) per n da 1 a 6 con
Gauss-Legendre, senza il programma; un enunciato che l'oracolo non conferma
non si usa. Poi l'enunciato vero va al programma, che non deve smentirlo,
e uno falso (un coefficiente cambiato), che non deve dimostrare.

BUG: il programma dimostra un enunciato falso, o smentisce uno vero.
SUSPECT: la formula dello script e la quadratura non concordano (un errore
dello script, non del programma).
"""
import math
import random
import re
import subprocess
import sys
from fractions import Fraction
from pathlib import Path


def gauss_nodes(n):
    """Nodi e pesi di Gauss-Legendre su [-1, 1], con il metodo di Newton."""
    nodes, weights = [], []
    for i in range(1, n + 1):
        x = math.cos(math.pi * (i - 0.25) / (n + 0.5))
        for _ in range(100):
            p0, p1 = 1.0, x
            for k in range(2, n + 1):
                p0, p1 = p1, ((2 * k - 1) * x * p1 - (k - 1) * p0) / k
            dp = n * (x * p1 - p0) / (x * x - 1)
            step = p1 / dp
            x -= step
            if abs(step) < 1e-15:
                break
        nodes.append(x)
        weights.append(2 / ((1 - x * x) * dp * dp))
    return nodes, weights


NODES = gauss_nodes(40)


def quadrature(g, a, b, pieces=24):
    total, h = 0.0, (b - a) / pieces
    for p in range(pieces):
        lo = a + p * h
        total += sum(w * h / 2 * g(lo + h / 2 * (x + 1)) for x, w in zip(*NODES))
    return total


def add(value, key, c):
    value[key] = value.get(key, Fraction(0)) + c
    if value[key] == 0:
        del value[key]


def integral_value(k, m, trig, lo, hi):
    """\\int_{lo \\pi}^{hi \\pi} x^k trig(m n x) dx come dizionario
    {(potenza di \\pi, potenza di 1/n, parità di (-1)^n): coefficiente}."""
    value = {}
    for J, sign in ((hi, 1), (lo, -1)):
        parity = (m * J) % 2
        for j in range(k + 1):
            if J == 0 and k - j > 0:
                continue
            c = Fraction((-1) ** j * math.factorial(k) // math.factorial(k - j)) * Fraction(J) ** (k - j) / Fraction(m) ** (j + 1)
            # (-i)^{j+1}: la parte reale va al coseno, l'immaginaria al seno.
            unit = [(0, -1), (-1, 0), (0, 1), (1, 0)][j % 4]
            part = unit[0] if trig == 'cos' else unit[1]
            if part:
                add(value, (k - j, j + 1, parity), sign * part * c)
    return value


def value_text(value):
    terms = []
    for (p, q, parity), c in sorted(value.items()):
        body = []
        if p:
            body.append('\\pi' if p == 1 else '\\pi^{%d}' % p)
        if parity:
            body.append('(-1)^{n}')
        num, den = abs(c.numerator), c.denominator
        top = ' '.join(body)
        bottom = ('%d ' % den if den != 1 else '') + ('n' if q == 1 else 'n^{%d}' % q)
        coef = '' if num == 1 else '%d ' % num
        terms.append(('-' if c < 0 else '+', '\\frac{%s%s}{%s}' % (coef, top or ('' if coef else '1'), bottom.strip())))
    if not terms:
        return '0'
    out = ''
    for sign, t in terms:
        out += ('-' if sign == '-' else '') + t if not out else (' - ' if sign == '-' else ' + ') + t
    return out.replace('\\frac{ ', '\\frac{').replace('{1 }', '{1}')


def value_number(value, n):
    return sum(float(c) * math.pi ** p / n ** q * ((-1) ** n if parity else 1) for (p, q, parity), c in value.items())


def make(rnd):
    parts = []
    total = {}
    for _ in range(rnd.choice([1, 1, 2])):
        k, m, trig = rnd.randint(0, 3), rnd.randint(1, 3), rnd.choice(['sin', 'cos'])
        lo = rnd.choice([-2, -1, 0])
        hi = rnd.choice([h for h in (0, 1, 2) if h > lo])
        coef = rnd.choice([1, 1, 2, -1, 3])
        piece = integral_value(k, m, trig, lo, hi)
        for key, c in piece.items():
            add(total, key, coef * c)
        parts.append((coef, k, m, trig, lo, hi))
    return parts, total


def bound_text(J):
    return {0: '0', 1: '\\pi', -1: '-\\pi', 2: '2\\pi', -2: '-2\\pi'}[J]


def left_text(parts):
    out = ''
    for coef, k, m, trig, lo, hi in parts:
        power = '' if k == 0 else 'x ' if k == 1 else 'x^{%d} ' % k
        freq = 'n' if m == 1 else '%d n' % m
        term = '\\int_{%s}^{%s} %s\\%s(%s x) \\, dx' % (bound_text(lo), bound_text(hi), power, trig, freq)
        c = '' if abs(coef) == 1 else '%d ' % abs(coef)
        out += ('-' if coef < 0 else '') + c + term if not out else (' - ' if coef < 0 else ' + ') + c + term
    return out


def oracle_agrees(parts, total):
    for n in range(1, 7):
        numeric = 0.0
        for coef, k, m, trig, lo, hi in parts:
            f = math.cos if trig == 'cos' else math.sin
            numeric += coef * quadrature(lambda x: x ** k * f(m * n * x), lo * math.pi, hi * math.pi)
        if abs(numeric - value_number(total, n)) > 1e-7 * max(1.0, abs(numeric)):
            return False
    return True


def document(items):
    body = '\n'.join('\\item $\\displaystyle %s$' % s for s in items)
    return '\\documentclass{article}\n\\usepackage{amsmath,amssymb}\n\\begin{document}\n\\begin{enumerate}\n%s\n\\end{enumerate}\n\\end{document}\n' % body


def run(program, path):
    try:
        return [l for l in subprocess.run([program, str(path)], capture_output=True, text=True, timeout=1800).stdout.splitlines()
                if re.match(r'\s*\d+\. ', l)]
    except subprocess.TimeoutExpired:
        return []


def main():
    if len(sys.argv) != 5:
        print(__doc__)
        sys.exit(2)
    program, seed, count, work = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), Path(sys.argv[4])
    work.mkdir(parents=True, exist_ok=True)
    rnd = random.Random(seed)
    trues, falses = [], []
    suspects = bugs = 0
    while len(trues) < count:
        parts, total = make(rnd)
        if not oracle_agrees(parts, total):
            print('SUSPECT (the script and the quadrature disagree): %s' % left_text(parts))
            suspects += 1
            continue
        frame = '\\forall n \\in \\mathbb{N}\\ \\left(n \\ge 1 \\implies %s = %s\\right)'
        trues.append(frame % (left_text(parts), value_text(total)))
        wrong = dict(total)
        key = rnd.choice(sorted(wrong)) if wrong else (0, 1, 0)
        add(wrong, key, Fraction(rnd.choice([1, -1, 2])))
        falses.append(frame % (left_text(parts), value_text(wrong)))
    path = work / ('fourier_true_%d.tex' % seed)
    path.write_text(document(trues))
    proved = 0
    for k, line in enumerate(run(program, path)):
        if re.match(r'\s*\d+\. FALSE', line):
            print('BUG: refuted the true statement %s' % trues[k])
            bugs += 1
        elif re.match(r'\s*\d+\. PROVED', line):
            proved += 1
    path = work / ('fourier_false_%d.tex' % seed)
    path.write_text(document(falses))
    refuted = 0
    for k, line in enumerate(run(program, path)):
        if re.match(r'\s*\d+\. PROVED', line):
            print('BUG: proved the false statement %s' % falses[k])
            bugs += 1
        elif re.match(r'\s*\d+\. FALSE', line):
            refuted += 1
    print('true statements: %d of %d proved' % (proved, len(trues)))
    print('false statements: %d written, %d refuted, none may be proved' % (len(falses), refuted))
    print('BUG lines: %d, SUSPECT lines: %d' % (bugs, suspects))


if __name__ == '__main__':
    main()
