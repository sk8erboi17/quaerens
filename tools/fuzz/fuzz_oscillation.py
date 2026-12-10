r"""Fuzzing differenziale dei limiti all'infinito di funzioni periodiche (29o di main.c, 205 di checker.c).

Uso: python3 -I fuzz_oscillation.py <eseguibile> <checker> <seme> <quanti> <cartella di lavoro>

Costruisce espressioni periodiche in x: somme, prodotti e quozienti di
sin, cos, tan e cot di argomenti m x + j pi / 4 (m intero da 1 a 3, a
volte 1/2), con coefficienti interi; e controlli che convergono pur
contenendo la goniometria: identità come sin^2 x + cos^2 x, tan x cot x,
e oscillazioni smorzate come sin(x)/x. Chiede al programma il limite a
+infinito o a -infinito, con --certificates.

L'oracolo è indipendente dal programma e dal verificatore: calcola le
espressioni con i decimali a 60 cifre (math non basta, si usa Decimal con
pi e le serie di seno e coseno), e per una funzione periodica sa se è
costante guardando molti punti razionali di un periodo.

  - Se il programma dice che il limite non esiste, il certificato
    oscillation deve dire il vero: l'oracolo calcola f nei due testimoni
    (devono essere definiti, cioè lontani dai poli, e diversi) e in
    testimone + n T per n = 1, 2, 3, -1 (stessi valori: la periodicità).
  - Se il programma dice che non esiste per un controllo che converge,
    o per una funzione costante dove è definita, è un BUG.
  - Ogni certificato oscillation accettato si altera (periodo dimezzato,
    testimone spostato di pi/12, verso del periodo, testimoni uguali): se il
    verificatore accetta un certificato la cui affermazione l'oracolo
    smentisce, è un BUG.

  - Se il programma dà un valore c al limite di una funzione periodica (la
    regola 29t, con il certificato constant-limit), la funzione deve essere
    definita in ogni punto provato e valere c in tutti: altrimenti è un BUG.
    Ogni certificato constant-limit accettato si altera (claim different c,
    la costante del figlio spostata di 1/2): accettato, è un BUG.

BUG: un "non esiste" falso, un valore dato a una funzione che oscilla o che
non è definita ovunque, o un certificato falso accettato.
SUSPECT: l'oracolo non decide (un valore troppo vicino a un polo).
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
getcontext().prec = 70


def pi():
    """pi con la formula di Machin, a 70 cifre."""
    def arctan_inv(n):
        x, total, k, sign = Decimal(1) / n, Decimal(0), 1, 1
        power = x
        while True:
            term = power / k
            if term < Decimal(10) ** -75:
                break
            total += sign * term
            power *= x * x
            k += 2
            sign = -sign
        return total
    return 16 * arctan_inv(5) - 4 * arctan_inv(239)


PI = pi()


def sin_cos(x):
    """sin x e cos x con la serie, dopo la riduzione modulo 2 pi."""
    two = 2 * PI
    x = x - two * (x / two).to_integral_value(rounding='ROUND_FLOOR')
    s, c, term, k = Decimal(0), Decimal(0), Decimal(1), 0
    while True:
        if k % 4 == 0:
            c += term
        elif k % 4 == 1:
            s += term
        elif k % 4 == 2:
            c -= term
        else:
            s -= term
        k += 1
        term = term * x / k
        if abs(term) < Decimal(10) ** -68 and k > 10:
            break
    return s, c


class Pole(Exception):
    """L'espressione non è definita (o è troppo vicina a non esserlo)."""


# Espressioni: tuple ('num', v) | ('x',) | (op, a, b) | (fn, (m, j)) con
# argomento m x + j pi / 4.

def value(e, x):
    """Il valore decimale di e in x; Pole vicino a un polo."""
    kind = e[0]
    if kind == 'num':
        return Decimal(e[1])
    if kind in ('sin', 'cos', 'tan', 'cot'):
        m, j = e[1]
        s, c = sin_cos(Decimal(m.numerator) / m.denominator * x + Decimal(j) * PI / 4)
        if kind == 'sin':
            return s
        if kind == 'cos':
            return c
        top, bottom = (s, c) if kind == 'tan' else (c, s)
        if abs(bottom) < Decimal(10) ** -30:
            raise Pole()
        return top / bottom
    a = value(e[1], x)
    if kind == '/x':
        return a / x
    b = value(e[2], x)
    if kind == '+':
        return a + b
    if kind == '-':
        return a - b
    if kind == '*':
        return a * b
    if abs(b) < Decimal(10) ** -30:
        raise Pole()
    return a / b


def latex(e):
    """e in LaTeX."""
    kind = e[0]
    if kind == 'num':
        return str(e[1])
    if kind in ('sin', 'cos', 'tan', 'cot'):
        m, j = e[1]
        coefficient = '' if m == 1 else ('\\frac{1}{2}' if m == Fr(1, 2) else str(m))
        argument = coefficient + 'x'
        if j:
            argument += (' + ' if j > 0 else ' - ') + ('\\pi' if abs(j) == 4 else '\\frac{%s\\pi}{4}' % ('' if abs(j) == 1 else abs(j)))
        return '\\%s(%s)' % (kind, argument)
    if kind == '/x':
        return '\\frac{%s}{x}' % latex(e[1])
    a, b = latex(e[1]), latex(e[2])
    if kind == '/':
        return '\\frac{%s}{%s}' % (a, b)
    if kind == '*':
        return '(%s)(%s)' % (a, b)
    return '(%s %s %s)' % (a, kind, b)


def random_trig():
    """Una funzione goniometrica di un argomento affine."""
    return (rnd.choice(['sin', 'cos', 'sin', 'cos', 'tan', 'cot']), (rnd.choice([Fr(1), Fr(1), Fr(2), Fr(3), Fr(1, 2)]), rnd.choice([0, 0, 0, 1, 2, -2, 4])))


def random_expression(depth=2):
    """Un'espressione periodica."""
    if depth == 0 or rnd.random() < 0.3:
        return random_trig() if rnd.random() < 0.8 else ('num', rnd.randint(-3, 3) or 1)
    return (rnd.choice(['+', '-', '*', '/']), random_expression(depth - 1), random_expression(depth - 1))


def control():
    """Un controllo che converge: una costante scritta con la goniometria, o
    un'oscillazione smorzata (limite 0)."""
    m = rnd.choice([Fr(1), Fr(2), Fr(3)])
    c = rnd.randint(1, 4)
    forms = [
        ('+', ('*', ('sin', (m, 0)), ('sin', (m, 0))), ('*', ('cos', (m, 0)), ('cos', (m, 0)))),
        ('*', ('tan', (m, 0)), ('cot', (m, 0))),
        ('/x', ('sin', (m, 0))),
        ('/x', ('num', c)),
        ('-', ('*', ('num', c), ('+', ('*', ('sin', (m, 0)), ('sin', (m, 0))), ('*', ('cos', (m, 0)), ('cos', (m, 0))))), ('num', c)),
    ]
    return rnd.choice(forms)


def constant_on_domain(e):
    """1 se e è costante dove è definita (molti punti di un periodo comune
    12 pi), 0 se no, None se non si sa."""
    values = []
    for i in range(1, 400):
        x = Decimal(i) * 12 * PI / 400 + Decimal(1) / 7
        try:
            values.append(value(e, x))
        except Pole:
            continue
    if len(values) < 10:
        return None
    return int(max(values) - min(values) < Decimal(10) ** -40)


def constant_everywhere(e, c):
    """1 se e è definita in tutti i punti provati e vale c in tutti, 0 se
    no, None se un punto è troppo vicino a un polo per dirlo."""
    for i in range(1, 400):
        x = Decimal(i) * 12 * PI / 400 + Decimal(1) / 7
        try:
            if abs(value(e, x) - c) > Decimal(10) ** -40:
                return 0
        except Pole:
            return 0
    for j in range(-24, 25):
        try:
            if abs(value(e, Decimal(j) * PI / 12) - c) > Decimal(10) ** -40:
                return 0
        except Pole:
            return 0
    return 1


def answer_value(line):
    """Il valore c di una risposta "... = c" (un intero o una frazione), o None."""
    m = re.search(r" = (-?)\\frac\{(\d+)\}\{(\d+)\}$", line) or re.search(r" = (-?)(\d+)()$", line)
    if not m:
        return None
    v = Decimal(int(m.group(2))) / (Decimal(int(m.group(3))) if m.group(3) else 1)
    return -v if m.group(1) else v


def certificate_claim_true(function, point, period, first, second):
    """La verità, secondo l'oracolo, di ciò che un certificato oscillation
    afferma per la funzione e (ricostruita dal testo del programma): i due
    testimoni definiti, valori diversi, invariati dopo n periodi, e il
    periodo verso il punto. Ritorna True, False o None."""
    if (period > 0) != (point > 0):
        return False
    try:
        values = []
        for w in (first, second):
            base = value(function, Decimal(w.numerator) / w.denominator * PI)
            for n in (1, 2, 3, -1, 7):
                shifted = value(function, (Decimal(w.numerator) / w.denominator + n * Decimal(period.numerator) / period.denominator) * PI)
                if abs(shifted - base) > Decimal(10) ** -30:
                    return False
            values.append(base)
    except Pole:
        return False
    if abs(values[0] - values[1]) < Decimal(10) ** -40:
        return False
    return True


def read_fraction(text):
    """Un razionale scritto nel certificato: n oppure (/ n d)."""
    m = re.fullmatch(r"\(/ (-?\d+) (-?\d+)\)", text.strip())
    return Fr(int(m.group(1)), int(m.group(2))) if m else Fr(int(text.strip()))


def main():
    os.makedirs(WORK, exist_ok=True)
    cases = []
    for _ in range(COUNT):
        kind = 'control' if rnd.random() < 0.25 else 'periodic'
        e = control() if kind == 'control' else random_expression()
        point = rnd.choice([1, -1])
        cases.append((kind, e, point, '\\lim_{x \\to %s\\infty} %s' % ('+' if point > 0 else '-', latex(e))))
    source = os.path.join(WORK, 'oscillation_%d.tex' % SEED)
    certificates = os.path.join(WORK, 'oscillation_%d.cert' % SEED)
    with open(source, 'w') as f:
        f.write('\\begin{enumerate}\n')
        for case in cases:
            f.write('\\item $\\displaystyle %s$\n' % case[3])
        f.write('\\end{enumerate}\n')
    run = subprocess.run([MR, '--certificates', certificates, source], capture_output=True, text=True, timeout=3600)
    lines = {}
    for line in run.stdout.splitlines():
        m = re.match(r"\s*(\d+)\. (.*)", line)
        if m:
            lines[int(m.group(1))] = m.group(2)
    bugs = suspects = nonexistent = certified = constants = 0
    for number, (kind, e, point, text) in enumerate(cases, 1):
        line = lines.get(number, '')
        if 'by an identity on the whole line' in line:
            constants += 1
            c = answer_value(line.split(': ', 1)[-1])
            if c is None or constant_everywhere(e, c) != 1:
                bugs += 1
                print('BUG %d: a value is given to a function that is not that constant everywhere: %s -> %s' % (number, text, line[:200]))
            continue
        if '\\nexists' not in line:
            continue
        nonexistent += 1
        certified += 'certificate checked' in line
        constant = constant_on_domain(e)
        if kind == 'control' or constant == 1:
            bugs += 1
            print('BUG %d: a limit that exists is declared nonexistent: %s -> %s' % (number, text, line[:160]))
        elif constant is None:
            suspects += 1
            print('SUSPECT %d: the oracle cannot sample %s' % (number, text))

    # I certificati: quelli del programma, nell'ordine dei casi che li
    # hanno, e le loro alterazioni.
    blocks = re.findall(r"certificate oscillation\n.*?\nend\n", open(certificates).read() if os.path.exists(certificates) else '', re.S)
    owners = [case for number, case in enumerate(cases, 1) if 'by two sequences, certificate checked' in lines.get(number, '')]
    altered = []
    for block, case in zip(blocks, owners):
        fields = dict(re.findall(r"^(point|period|first|second) (.*)$", block, re.M))
        period, first = read_fraction(fields['period']), read_fraction(fields['first'])
        mutations = [('period', period / 2), ('first', first + Fr(1, 12)), ('period', -period), ('second', first)]
        for key, new in mutations:
            text = '(/ %d %d)' % (new.numerator, new.denominator)
            altered.append((re.sub(r"^%s .*$" % key, '%s %s' % (key, text), block, count=1, flags=re.M), case))
    mutated = os.path.join(WORK, 'oscillation_%d_altered.cert' % SEED)
    with open(mutated, 'w') as f:
        f.write('\n'.join(block for block, _ in altered))
    accepted_false = 0
    if altered:
        check = subprocess.run([CHECKER, mutated], capture_output=True, text=True, timeout=3600)
        answers = [line for line in check.stdout.splitlines() if re.match(r"\s*\d+\. ", line)]
        for (block, case), answer in zip(altered, answers):
            if 'ACCEPTED' not in answer:
                continue
            # Accettato: ciò che afferma deve essere vero per la funzione
            # del caso.
            fields = dict(re.findall(r"^(point|period|first|second) (.*)$", block, re.M))
            point = 1 if fields['point'].strip() == '+infinity' else -1
            truth = certificate_claim_true(case[1], point, read_fraction(fields['period']), read_fraction(fields['first']), read_fraction(fields['second']))
            if truth is False:
                accepted_false += 1
                print('BUG: the checker accepts a false oscillation certificate:\n' + block)
    bugs += accepted_false

    # I certificati constant-limit: alterati, non devono passare.
    constant_blocks = re.findall(r"certificate constant-limit\n.*?\nend\nend\n", open(certificates).read() if os.path.exists(certificates) else '', re.S)
    forged = []
    for block in constant_blocks:
        child_constant = re.search(r"^condition \(= (.*) (\S+)\)$", block, re.M)
        if child_constant:
            forged.append(re.sub(r"^claim equal$", "claim different %s" % child_constant.group(2), block, count=1, flags=re.M))
            forged.append(block.replace(child_constant.group(0), "condition (= %s (+ %s (/ 1 2)))" % (child_constant.group(1), child_constant.group(2)), 1))
    if forged:
        mutated = os.path.join(WORK, 'oscillation_%d_constants.cert' % SEED)
        with open(mutated, 'w') as f:
            f.write('\n'.join(forged))
        check = subprocess.run([CHECKER, mutated], capture_output=True, text=True, timeout=3600)
        for answer, block in zip([l for l in check.stdout.splitlines() if re.match(r"\s*\d+\. ", l)], forged):
            if 'ACCEPTED' in answer:
                bugs += 1
                print('BUG: the checker accepts an altered constant-limit certificate:\n' + block)
    print('%d requests: %d declared without a limit (%d with a checked certificate), %d given a constant value; %d altered certificates; %d BUG, %d SUSPECT'
          % (COUNT, nonexistent, certified, constants, len(altered) + len(forged), bugs, suspects))


main()
