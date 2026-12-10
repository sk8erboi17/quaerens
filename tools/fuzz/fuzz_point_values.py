r"""Fuzzing differenziale dei punti con logaritmi e radici in più lettere (68b-1 e 68b-2 di main.c, capitolo 215 di checker.c).

Uso: python3 -I fuzz_point_values.py <eseguibile> <checker> <seme> <quanti> <cartella di lavoro>

Costruisce condizioni in due lettere reali x e y con logaritmi, radici
quadrate ed esponenziali di forme come x^2 + y^2, x y, x + y, confrontate con
un numero o con un'altra espressione, e ne fa enunciati
\forall x, y \in \mathbb{R}\ (C) e \exists x, y \in \mathbb{R}\ (C), chiesti
al programma uno per uno con --certificates.

L'oracolo è indipendente dal programma e dal verificatore: calcola la
condizione nel punto con i decimali a 50 cifre (Decimal.ln, Decimal.sqrt,
Decimal.exp), con la convenzione degli enunciati: un confronto con un membro
senza valore (il logaritmo di un numero non positivo, la radice di un
negativo, un divisore nullo) è falso.

  - Un "per ogni" detto falso con un controesempio "x = p, y = q" e il
    certificato controllato: nel punto la condizione deve essere falsa.
  - Un "esiste" dimostrato con il certificato point-values: nel suo punto la
    condizione deve essere vera.
  - Ogni certificato point-values accettato si altera, con altri punti
    della griglia: se il verificatore ne accetta uno in cui l'oracolo dice il
    contrario di ciò che si afferma, è un BUG.

BUG: un punto che non dice ciò che il verdetto o il certificato afferma.
SUSPECT: un confronto troppo vicino all'uguaglianza perché l'oracolo decida.
"""
import os
import random
import re
import subprocess
import sys
from decimal import Decimal, getcontext
from fractions import Fraction as Fr

MR, CHECKER, SEED, COUNT, WORK = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5]
rnd = random.Random(SEED)
getcontext().prec = 50
TINY = Decimal(10) ** -40
SMALL = Decimal(10) ** -20


class Undefined(Exception):
    """Un membro senza valore nel punto."""


class Undecided(Exception):
    """L'oracolo non decide."""


# Espressioni: ('num', Fr) | ('x',) | ('y',) | (op, a, b) | ('ln' | 'sqrt' | 'exp' | 'abs', a) | ('^', a, n).

def value(e, point):
    kind = e[0]
    if kind == 'num':
        return Decimal(e[1].numerator) / e[1].denominator
    if kind in ('x', 'y'):
        v = point[kind]
        return Decimal(v.numerator) / v.denominator
    if kind in ('ln', 'sqrt', 'exp', 'abs'):
        a = value(e[1], point)
        if kind == 'ln':
            if a <= 0:
                raise Undefined()
            return a.ln()
        if kind == 'sqrt':
            if a < 0:
                raise Undefined()
            return a.sqrt()
        return a.exp() if kind == 'exp' else abs(a)
    if kind == '^':
        return value(e[1], point) ** e[2]
    a, b = value(e[1], point), value(e[2], point)
    if kind == '+':
        return a + b
    if kind == '-':
        return a - b
    if kind == '*':
        return a * b
    if b == 0:
        raise Undefined()
    return a / b


def truth(case, point):
    """La verità della condizione nel punto, con i confronti falsi dove un
    membro non ha valore; Undecided se è troppo vicina all'uguaglianza."""
    relation, left, right = case['relation'], case['left'], case['right']
    try:
        gap = value(left, point) - value(right, point)
    except Undefined:
        return False
    if abs(gap) < TINY:
        sign = 0
    elif abs(gap) < SMALL:
        raise Undecided()
    else:
        sign = 1 if gap > 0 else -1
    return {'<': sign < 0, '<=': sign <= 0, '=': sign == 0, '!=': sign != 0, '>': sign > 0, '>=': sign >= 0}[relation]


def latex(e):
    kind = e[0]
    if kind == 'num':
        v = e[1]
        return str(v.numerator) if v.denominator == 1 else '%s\\frac{%d}{%d}' % ('-' if v < 0 else '', abs(v.numerator), v.denominator)
    if kind in ('x', 'y'):
        return kind
    if kind == 'ln':
        return '\\ln\\left(%s\\right)' % latex(e[1])
    if kind == 'sqrt':
        return '\\sqrt{%s}' % latex(e[1])
    if kind == 'exp':
        return 'e^{%s}' % latex(e[1])
    if kind == 'abs':
        return '\\left|%s\\right|' % latex(e[1])
    if kind == '^':
        return '\\left(%s\\right)^{%d}' % (latex(e[1]), e[2])
    a, b = latex(e[1]), latex(e[2])
    if kind == '/':
        return '\\frac{%s}{%s}' % (a, b)
    if kind == '*':
        return '\\left(%s\\right)\\left(%s\\right)' % (a, b)
    return '\\left(%s %s %s\\right)' % (a, kind, b)


def random_form():
    """Una forma in x e y."""
    x, y = ('x',), ('y',)
    forms = [('+', ('^', x, 2), ('^', y, 2)), ('*', x, y), ('+', x, y), ('-', x, y), ('+', ('+', ('^', x, 2), ('^', y, 2)), ('num', Fr(1))),
             ('-', ('*', x, y), ('num', Fr(1))), ('+', ('*', ('num', Fr(2)), x), y), x, y]
    return rnd.choice(forms)


def random_side():
    r = rnd.random()
    if r < 0.35:
        return (rnd.choice(['ln', 'sqrt']), random_form())
    if r < 0.5:
        return ('*', (rnd.choice(['sqrt', 'sqrt', 'ln']), ('x',)), (rnd.choice(['sqrt', 'ln']), ('y',)))
    if r < 0.6:
        return ('+', (rnd.choice(['ln', 'sqrt']), ('x',)), (rnd.choice(['ln', 'sqrt']), ('y',)))
    if r < 0.7:
        return ('exp', random_form())
    if r < 0.85:
        return ('num', Fr(rnd.choice([0, 1, 2, -1, 1, 3])), )
    return random_form()


def random_case():
    left = random_side()
    right = random_side()
    if left[0] == 'num' and right[0] == 'num':
        left = (rnd.choice(['ln', 'sqrt']), random_form())
    relation = rnd.choice(['<', '<=', '=', '!=', '>', '>='])
    kind = 'forall' if rnd.random() < 0.75 else 'exists'
    words = {'<': '<', '<=': '\\le', '=': '=', '!=': '\\ne', '>': '>', '>=': '\\ge'}
    body = '%s %s %s' % (latex(left), words[relation], latex(right))
    text = '\\%s x, y \\in \\mathbb{R}\\ \\left(%s\\right)' % (kind, body)
    return {'left': left, 'right': right, 'relation': relation, 'kind': kind, 'text': text}


def read_fraction(text):
    m = re.fullmatch(r"\(/ (-?\d+) (-?\d+)\)", text.strip()) or re.fullmatch(r"(-?\d+)/(\d+)", text.strip())
    return Fr(int(m.group(1)), int(m.group(2))) if m else Fr(int(text.strip()))


def grid():
    values = [Fr(0), Fr(1), Fr(-1), Fr(2), Fr(-2), Fr(1, 2), Fr(-1, 2), Fr(3), Fr(-3), Fr(1, 3), Fr(2, 3), Fr(3, 2)]
    return [(a, b) for a in values for b in values]


def main():
    os.makedirs(WORK, exist_ok=True)
    bugs = suspects = decided = certified = altered = 0
    points = grid()
    for number in range(1, COUNT + 1):
        case = random_case()
        source = os.path.join(WORK, 'points_%d_%d.tex' % (SEED, number))
        certificates = os.path.join(WORK, 'points_%d_%d.cert' % (SEED, number))
        with open(source, 'w') as f:
            f.write('\\begin{enumerate}\n\\item $\\displaystyle %s$\n\\end{enumerate}\n' % case['text'])
        if os.path.exists(certificates):
            os.remove(certificates)
        run = subprocess.run([MR, '--certificates', certificates, source], capture_output=True, text=True, timeout=600)
        line = next((l for l in run.stdout.splitlines() if re.match(r"\s*1\. ", l)), '')
        if not re.match(r"\s*1\. (PROVED|FALSE)", line):
            continue
        decided += 1
        text = open(certificates).read() if os.path.exists(certificates) else ''
        block = re.search(r"certificate point-values\n.*?\nend\n", text, re.S)

        # Il controesempio del verdetto, se c'è.
        m = re.search(r"counterexample x = (-?\d+(?:/\d+)?), y = (-?\d+(?:/\d+)?)", line)
        if line.strip().startswith('1. FALSE') and m and 'certificate checked' in line:
            point = {'x': read_fraction(m.group(1)), 'y': read_fraction(m.group(2))}
            try:
                if case['kind'] == 'forall' and truth(case, point):
                    bugs += 1
                    print('BUG %d: the counterexample satisfies the condition: %s -> %s' % (number, case['text'], line[:160]))
            except Undecided:
                suspects += 1
                print('SUSPECT %d: the oracle cannot decide the counterexample of %s' % (number, case['text']))
        if not block or 'certificate checked' not in line:
            continue
        block = block.group(0)
        certified += 1
        claim_holds = 'claim holds' in block
        values = re.search(r"^point (.*)$", block, re.M).group(1)
        parts = re.findall(r"\(/ -?\d+ \d+\)|-?\d+", values)
        point = {'x': read_fraction(parts[0]), 'y': read_fraction(parts[1])}
        try:
            if truth(case, point) != claim_holds:
                bugs += 1
                print('BUG %d: the certified point does not give the claim: %s\n%s' % (number, case['text'], block))
        except Undecided:
            suspects += 1
        # Le alterazioni: altri punti.
        for a, b in rnd.sample(points, 6):
            altered += 1
            forged = re.sub(r"^point .*$", "point %s %s" % tuple('(/ %d %d)' % (v.numerator, v.denominator) for v in (a, b)), block, count=1, flags=re.M)
            path = os.path.join(WORK, 'points_%d_%d_forged.cert' % (SEED, number))
            with open(path, 'w') as f:
                f.write(forged)
            answer = subprocess.run([CHECKER, path], capture_output=True, text=True, timeout=600).stdout
            if 'ACCEPTED' not in answer:
                continue
            try:
                if truth(case, {'x': a, 'y': b}) != claim_holds:
                    bugs += 1
                    print('BUG %d: the checker accepts a forged point where the claim is false:\n%s' % (number, forged))
            except Undecided:
                suspects += 1
                print('SUSPECT %d: the oracle cannot decide a forged point the checker accepts:\n%s' % (number, forged))
    print('%d cases: %d decided, %d with a point-values certificate; %d altered certificates; %d BUG, %d SUSPECT'
          % (COUNT, decided, certified, altered, bugs, suspects))


main()
