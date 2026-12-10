r"""Fuzzing differenziale delle tabelle in t = tan(u/2) (18p-11 e 18p-15b di main.c, capitolo 214 di checker.c).

Uso: python3 -I fuzz_half_angle.py <eseguibile> <checker> <seme> <quanti> <cartella di lavoro>

Costruisce condizioni periodiche in x: somme, prodotti e quozienti di sin,
cos e tan di argomenti m x + j pi / 2 (m intero da 1 a 3), con coefficienti
interi, a volte dentro un segno di derivata \frac{d}{dx}, confrontate con
un numero razionale. Ne fa richieste \{x \in \mathbb{R} \mid C\} ed
enunciati \forall x \in \mathbb{R}\ (C) e \exists x \in \mathbb{R}\ (C), e
li chiede al programma uno per uno, con --certificates.

L'oracolo è indipendente dal programma e dal verificatore: calcola le
espressioni con i decimali a 70 cifre (pi con la formula di Machin, seno e
coseno con la serie), deriva le espressioni con regole sue, e legge da sé le
soluzioni e i fattori scritti nel certificato (un piccolo lettore di
espressioni tra parentesi; le radici algebriche per bisezione). Calcola la
condizione e le soluzioni in punti razionali a caso e nei multipli di
pi/24, dove cadono gli estremi noti, i poli e gli zeri.

  - Un certificato half-angle che il programma dice controllato deve essere
    accettato anche dal programma checker.
  - Ciò che afferma deve essere vero: un "per ogni" vero non ha punti in cui
    la condizione fallisce, un "esiste" falso non ha punti in cui vale, le
    soluzioni scritte valgono esattamente dove vale la condizione.
  - Ogni certificato accettato si altera (la verità di una riga, quella in
    u = pi, ciò che si afferma, un estremo delle soluzioni spostato di
    pi/12, il passo di k cambiato): se il verificatore accetta un
    certificato alterato la cui affermazione l'oracolo smentisce, o uno con
    una riga o il punto u = pi rovesciati, è un BUG.

Le finestre (214x di checker.c): a volte la condizione è ristretta a un
intervallo con gli estremi multipli di pi/2, da -2 pi a 5 pi, aperti o
chiusi (l < x \land x < h \land C, o (l < x \land x < h) \implies C per un
"per ogni"); l'oracolo calcola la finestra con i suoi decimali e prova
anche i multipli di pi/24 di tutti i giri della finestra.

BUG: un certificato accettato che afferma il falso.
SUSPECT: l'oracolo non decide (un punto troppo vicino a un polo o a un
estremo), o un falso che l'oracolo non trova nei suoi punti.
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
getcontext().prec = 60
TINY = Decimal(10) ** -45     # sotto: zero esatto (un polo, un'uguaglianza)
SMALL = Decimal(10) ** -25    # sopra: un segno certo; in mezzo l'oracolo non decide


def machin():
    """pi con la formula di Machin."""
    def arctan_inv(n):
        x, total, k, sign = Decimal(1) / n, Decimal(0), 1, 1
        power = x
        while power > Decimal(10) ** -62:
            total += sign * power / k
            power *= x * x
            k += 2
            sign = -sign
        return total
    return 16 * arctan_inv(5) - 4 * arctan_inv(239)


PI = machin()


def sin_cos(x):
    """sin x e cos x con la serie, dopo la riduzione modulo 2 pi."""
    two = 2 * PI
    x = x - two * (x / two).to_integral_value(rounding='ROUND_FLOOR')
    s, c, term, k = Decimal(0), Decimal(0), Decimal(1), 0
    while k < 400:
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
        if abs(term) < Decimal(10) ** -62 and k > 10:
            break
    return s, c


def arctan(v):
    """arctan v: la riduzione con l'angolo metà finché |v| è piccolo, poi la serie."""
    if v < 0:
        return -arctan(-v)
    if v > 1:
        return PI / 2 - arctan(1 / v)
    halvings = 0
    while v > Decimal('0.1'):
        v = v / (1 + (1 + v * v).sqrt())
        halvings += 1
    total, power, k, sign = Decimal(0), v, 1, 1
    while abs(power) > Decimal(10) ** -62:
        total += sign * power / k
        power *= v * v
        k += 2
        sign = -sign
    return total * (2 ** halvings)


class Undecided(Exception):
    """L'oracolo non decide in questo punto."""


class Undefined(Exception):
    """L'espressione non è definita nel punto (un divisore esattamente nullo)."""


# Espressioni: ('num', Fr) | (fn, m, j) con fn in sin, cos, tan e argomento
# m x + j pi/2 | (op, a, b) con op in + - * / | ('^', a, n) | ('d', a).

def divide(a, b):
    if abs(b) < TINY:
        raise Undefined()
    if abs(b) < SMALL:
        raise Undecided()
    return a / b


def value(e, x):
    """Il valore di e in x."""
    kind = e[0]
    if kind == 'num':
        return Decimal(e[1].numerator) / e[1].denominator
    if kind in ('sin', 'cos', 'tan'):
        s, c = sin_cos(e[1] * x + e[2] * PI / 2)
        return s if kind == 'sin' else c if kind == 'cos' else divide(s, c)
    if kind == 'd':
        return value(derivative(e[1]), x)
    a = value(e[1], x)
    if kind == '^':
        return a ** e[2]
    b = value(e[2], x)
    if kind == '+':
        return a + b
    if kind == '-':
        return a - b
    if kind == '*':
        return a * b
    return divide(a, b)


def derivative(e):
    """La derivata di e rispetto a x, con le regole di scuola. Dove e è
    definita è definita anche lei: (tan u)' = m / cos^2 u."""
    kind = e[0]
    if kind == 'num':
        return ('num', Fr(0))
    if kind == 'sin':
        return ('*', ('num', Fr(e[1])), ('cos', e[1], e[2]))
    if kind == 'cos':
        return ('*', ('num', Fr(-e[1])), ('sin', e[1], e[2]))
    if kind == 'tan':
        return ('/', ('num', Fr(e[1])), ('^', ('cos', e[1], e[2]), 2))
    if kind == 'd':
        return derivative(derivative(e[1]))
    if kind == '^':
        return ('*', ('*', ('num', Fr(e[2])), ('^', e[1], e[2] - 1)), derivative(e[1]))
    a, b = e[1], e[2]
    if kind in ('+', '-'):
        return (kind, derivative(a), derivative(b))
    if kind == '*':
        return ('+', ('*', derivative(a), b), ('*', a, derivative(b)))
    # (a/b)' = (a' b - a b') / b^2, con il dominio di a/b: lo stesso divisore.
    return ('/', ('-', ('*', derivative(a), b), ('*', a, derivative(b))), ('^', b, 2))


def defined(e, x):
    """Solleva Undefined se e (e le sue sottoespressioni) non è definita in x."""
    kind = e[0]
    if kind == 'd':
        defined(e[1], x)
        return
    if kind == 'tan':
        value(e, x)
        return
    if kind in ('+', '-', '*', '/'):
        defined(e[1], x)
        defined(e[2], x)
        if kind == '/':
            divide(Decimal(1), value(e[2], x))
    elif kind == '^':
        defined(e[1], x)


def holds(relation, left, right):
    gap = left - right
    if abs(gap) < TINY:
        sign = 0
    elif abs(gap) < SMALL:
        raise Undecided()
    else:
        sign = 1 if gap > 0 else -1
    return {'<': sign < 0, '<=': sign <= 0, '=': sign == 0, '!=': sign != 0, '>': sign > 0, '>=': sign >= 0}[relation]


def inner(case, x):
    """La verità del confronto del caso in x: falsa dove un membro non è
    definito."""
    e, relation, c = case['e'], case['relation'], case['c']
    try:
        defined(e, x)
        return holds(relation, value(e, x), Decimal(c.numerator) / c.denominator)
    except Undefined:
        return False


def condition(case, x):
    """La verità della condizione del caso in x, con la finestra se c'è: in
    un "per ogni" la finestra implica il confronto, altrimenti lo
    accompagna."""
    window = case.get('window')
    if not window:
        return inner(case, x)
    low, high, strict_low, strict_high = window
    a, b = Decimal(low) * PI / 2, Decimal(high) * PI / 2
    inside = holds('<' if strict_low else '<=', a, x) and holds('<' if strict_high else '<=', x, b)
    if case['kind'] == 'forall':
        return not inside or inner(case, x)
    return inside and inner(case, x)


def half_pi(n):
    """n pi / 2 in LaTeX."""
    if n == 0:
        return '0'
    sign, n = ('-' if n < 0 else ''), abs(n)
    if n % 2 == 0:
        return '%s%s\\pi' % (sign, '' if n == 2 else str(n // 2))
    return '%s\\frac{%s\\pi}{2}' % (sign, '' if n == 1 else str(n))


def latex(e):
    kind = e[0]
    if kind == 'num':
        v = e[1]
        if v.denominator == 1:
            return str(v.numerator)
        return '%s\\frac{%d}{%d}' % ('-' if v < 0 else '', abs(v.numerator), v.denominator)
    if kind in ('sin', 'cos', 'tan'):
        argument = ('' if e[1] == 1 else str(e[1])) + 'x'
        if e[2]:
            argument += ' + \\pi' if e[2] == 2 else ' - \\frac{\\pi}{2}' if e[2] == -1 else ' + \\frac{\\pi}{2}'
        return '\\%s\\left(%s\\right)' % (kind, argument)
    if kind == 'd':
        return '\\frac{d}{dx}\\left(%s\\right)' % latex(e[1])
    if kind == '^':
        return '\\left(%s\\right)^{%d}' % (latex(e[1]), e[2])
    a, b = latex(e[1]), latex(e[2])
    if kind == '/':
        return '\\frac{%s}{%s}' % (a, b)
    if kind == '*':
        return '\\left(%s\\right)\\left(%s\\right)' % (a, b)
    return '\\left(%s %s %s\\right)' % (a, kind, b)


def random_trig():
    return (rnd.choice(['sin', 'cos', 'sin', 'cos', 'tan']), rnd.choice([1, 1, 2, 3]), rnd.choice([0, 0, 0, 1, 2, -1]))


def random_expression(depth=2):
    r = rnd.random()
    if depth == 0 or r < 0.25:
        return random_trig() if rnd.random() < 0.85 else ('num', Fr(rnd.choice([1, 2, 3, -1, -2])))
    if r < 0.33:
        return ('^', random_trig(), 2)
    op = rnd.choice(['+', '-', '*', '+', '/'])
    left = random_expression(depth - 1)
    right = random_expression(depth - 1)
    if op == '/':
        # Un divisore che a volte non si annulla mai (2 + cos), a volte sì.
        right = rnd.choice([('+', ('num', Fr(2)), random_trig()), right])
    return (op, left, right)


def random_case():
    e = random_expression()
    if rnd.random() < 0.3:
        e = ('d', e)
    relation = rnd.choice(['<', '<=', '=', '!=', '>', '>='])
    c = rnd.choice([Fr(0), Fr(0), Fr(1), Fr(-1), Fr(1, 2), Fr(-1, 2), Fr(2)])
    kind = rnd.choice(['solve', 'solve', 'solve', 'forall', 'exists'])
    words = {'<': '<', '<=': '\\le', '=': '=', '!=': '\\ne', '>': '>', '>=': '\\ge'}
    body = '%s %s %s' % (latex(e), words[relation], latex(('num', c)))
    window = None
    if rnd.random() < 0.35:
        low = rnd.randint(-4, 6)
        window = (low, low + rnd.randint(1, 4), rnd.random() < 0.5, rnd.random() < 0.5)
        fence = '%s %s x \\land x %s %s' % (half_pi(window[0]), '<' if window[2] else '\\le', '<' if window[3] else '\\le', half_pi(window[1]))
        body = '\\left(%s\\right) \\implies %s' % (fence, body) if kind == 'forall' else '%s \\land %s' % (fence, body)
    text = {'solve': '\\{x \\in \\mathbb{R} \\mid %s\\}' % body, 'forall': '\\forall x \\in \\mathbb{R}\\ \\left(%s\\right)' % body,
            'exists': '\\exists x \\in \\mathbb{R}\\ \\left(%s\\right)' % body}[kind]
    return {'e': e, 'relation': relation, 'c': c, 'kind': kind, 'text': text, 'window': window}


# Il lettore delle espressioni del certificato.

def parse(text):
    tokens = re.findall(r"\(|\)|[^\s()]+", text)
    position = [0]

    def item():
        token = tokens[position[0]]
        position[0] += 1
        if token != '(':
            return token
        items = []
        while tokens[position[0]] != ')':
            items.append(item())
        position[0] += 1
        return items
    return item()


def polynomial_value(p, t):
    """Il valore in t di un fattore del certificato, nella lettera della tabella."""
    if isinstance(p, str):
        return Decimal(int(p)) if re.fullmatch(r"-?\d+", p) else t
    a = [polynomial_value(q, t) for q in p[1:]]
    return {'+': lambda: a[0] + a[1], '-': lambda: a[0] - a[1], '*': lambda: a[0] * a[1], '^': lambda: a[0] ** int(p[2]),
            'neg': lambda: -a[0], '/': lambda: a[0] / a[1]}[p[0]]()


def root(factor, low, high):
    """L'unica radice del fattore tra low e high, per bisezione."""
    f_low = polynomial_value(factor, low)
    for _ in range(220):
        middle = (low + high) / 2
        f_middle = polynomial_value(factor, middle)
        if (f_middle > 0) == (f_low > 0):
            low, f_low = middle, f_middle
        else:
            high = middle
    return (low + high) / 2


ROOTS = {}


def number(n, k, factors):
    """Il valore di un numero delle soluzioni scritte, con l'intero k."""
    if isinstance(n, str):
        if n == 'k':
            return Decimal(k)
        return Decimal(int(n))
    head = n[0]
    if head == 'pi':
        return PI
    if head == 'algebraic':
        key = repr(n)
        if key not in ROOTS:
            ROOTS[key] = root(factors[int(n[1]) - 1], number(n[2], k, factors), number(n[3], k, factors))
        return ROOTS[key]
    a = [number(q, k, factors) for q in n[1:]]
    return {'+': lambda: a[0] + a[1], '-': lambda: a[0] - a[1], '*': lambda: a[0] * a[1], '/': lambda: a[0] / a[1],
            'neg': lambda: -a[0], 'atan': lambda: arctan(a[0]), 'sqrt': lambda: a[0].sqrt()}[head]()


def affine(w, factors):
    """Le soluzioni scritte con ogni estremo E(k) sostituito dalla coppia
    (E(0), E(1) - E(0)): gli estremi sono di primo grado in k."""
    head = w[0]
    if head in ('and', 'or'):
        return [head, affine(w[1], factors), affine(w[2], factors)]
    if head == 'not':
        return [head, affine(w[1], factors)]
    if head == 'exists':
        return [head, w[1], affine(w[2], factors)]
    sides = []
    for side in (w[1], w[2]):
        if side == 'x':
            sides.append('x')
        else:
            zero = number(side, 0, factors)
            sides.append((zero, number(side, 1, factors) - zero))
    return [head, sides[0], sides[1]]


def written(w, x, k):
    """La verità delle soluzioni scritte w (passate per affine()) in x, con k
    fissato dentro una famiglia."""
    head = w[0]
    if head == 'and':
        return written(w[1], x, k) and written(w[2], x, k)
    if head == 'or':
        return written(w[1], x, k) or written(w[2], x, k)
    if head == 'not':
        return not written(w[1], x, k)
    if head == 'exists':
        reach = 3 * int(abs(x)) + 12
        return any(written(w[2], x, j) for j in range(-reach, reach + 1))
    value = [x if side == 'x' else side[0] + side[1] * k for side in (w[1], w[2])]
    return holds({'<': '<', '<=': '<=', '=': '='}[head], value[0], value[1])


def points(case=None):
    """I punti di prova: razionali a caso e i multipli di pi/24, anche in
    tutti i giri della finestra, se c'è."""
    found = [Decimal(rnd.randint(-3000, 3000)) / Decimal(rnd.choice([101, 103, 107])) for _ in range(40)]
    found += [Decimal(j) * PI / 24 for j in range(-48, 49)]
    window = case.get('window') if case else None
    if window:
        found += [Decimal(j) * PI / 24 for j in range(12 * window[0] - 24, 12 * window[1] + 25)]
        found += [Decimal(rnd.randint(-1000, 1000)) / 1000 * PI + Decimal(window[0] + window[1]) * PI / 4 for _ in range(40)]
    return found


def claim_true(case, certificate):
    """La verità, per l'oracolo, di ciò che il certificato afferma: True, False o None."""
    fields = dict(re.findall(r"^(claim|solution|pi) (.*)$", certificate, re.M))
    factors = [parse(f) for f in re.findall(r"^factor (.*)$", certificate, re.M)]
    claim = fields.get('claim', '').split()
    undecided = False
    found_true = found_false = False
    solution = fields.get('solution', '').strip()
    w = None if solution in ('all', 'none', '') else affine(parse(solution), factors)
    for x in points(case):
        try:
            truth = condition(case, x)
            if claim[0] == 'solve':
                expected = solution == 'all' if w is None else written(w, x, 0)
                if truth != expected:
                    return False
        except Undecided:
            undecided = True
            continue
        found_true = found_true or truth
        found_false = found_false or not truth
    if claim[0] == 'forall':
        if claim[1] == 'true' and found_false:
            return False
        if claim[1] == 'false' and not found_false:
            return None
    if claim[0] == 'exists':
        if claim[1] == 'false' and found_true:
            return False
        if claim[1] == 'true' and not found_true and not (case['relation'] == '=' and equality_point(case)):
            return None
    return None if undecided and claim[0] != 'solve' else True


def equality_point(case):
    """1 se l'oracolo trova un punto in cui vale l'uguaglianza del caso: un
    cambio di segno di e - c tra due punti vicini di [0, 2pi] in cui e è
    definita, stretto per bisezione finché e - c è quasi zero (e lì e deve
    essere definita). Un polo in mezzo non dà mai un valore quasi zero."""
    c = Decimal(case['c'].numerator) / case['c'].denominator

    def gap(x):
        try:
            defined(case['e'], x)
            return value(case['e'], x) - c
        except (Undefined, Undecided):
            return None
    steps = 720
    last_x, last = None, None
    for i in range(steps + 1):
        x = 2 * PI * i / steps + Decimal(1) / 997
        g = gap(x)
        if g is not None and last is not None and (g > 0) != (last > 0):
            low, high, g_low = last_x, x, last
            for _ in range(160):
                middle = (low + high) / 2
                g_middle = gap(middle)
                if g_middle is None:
                    break
                if (g_middle > 0) == (g_low > 0):
                    low, g_low = middle, g_middle
                else:
                    high = middle
            g_end = gap((low + high) / 2)
            if g_end is not None and abs(g_end) < Decimal(10) ** -30:
                return True
        last_x, last = x, g
    return False


def mutations(block):
    """Alterazioni di un certificato accettato, con il loro tipo: 'row' e 'pi'
    non devono mai passare; le altre passano solo se dicono il vero."""
    out = []
    rows = [m for m in re.finditer(r"^(interval|point|root) .* (true|false)$", block, re.M)]
    if rows:
        m = rnd.choice(rows)
        flipped = m.group(0)[:-len(m.group(2))] + ('false' if m.group(2) == 'true' else 'true')
        out.append(('row', block[:m.start()] + flipped + block[m.end():]))
    out.append(('pi', re.sub(r"^pi (true|false)$", lambda m: 'pi ' + ('false' if m.group(1) == 'true' else 'true'), block, flags=re.M)))
    claim = re.search(r"^claim (forall|exists) (true|false)$", block, re.M)
    if claim:
        out.append(('claim', block[:claim.start()] + 'claim %s %s' % (claim.group(1), 'false' if claim.group(2) == 'true' else 'true') + block[claim.end():]))
    solution = re.search(r"^solution \(.*$", block, re.M)
    if solution:
        # Lo spostamento solo nelle soluzioni: con le finestre anche la
        # condizione ha dei pi fuori dagli argomenti.
        moved = re.sub(r"\(pi\)", "(+ (pi) (/ (pi) 12))", solution.group(0), count=1)
        out.append(('shift', block[:solution.start()] + moved + block[solution.end():]))
        out.append(('step', re.sub(r"\(\* \(\* 2 k\) \(pi\)\)", "(* k (pi))", block, count=1)))
        out.append(('all', re.sub(r"^solution .*$", "solution all", block, count=1, flags=re.M)))
    return out


def main():
    os.makedirs(WORK, exist_ok=True)
    bugs = suspects = decided = certified = altered = 0
    for number_of_case in range(1, COUNT + 1):
        case = random_case()
        source = os.path.join(WORK, 'half_angle_%d_%d.tex' % (SEED, number_of_case))
        certificates = os.path.join(WORK, 'half_angle_%d_%d.cert' % (SEED, number_of_case))
        with open(source, 'w') as f:
            f.write('\\begin{enumerate}\n\\item $\\displaystyle %s$\n\\end{enumerate}\n' % case['text'])
        if os.path.exists(certificates):
            os.remove(certificates)
        run = subprocess.run([MR, '--certificates', certificates, source], capture_output=True, text=True, timeout=600)
        line = next((l for l in run.stdout.splitlines() if re.match(r"\s*1\. ", l)), '')
        if not re.match(r"\s*1\. (PROVED|FALSE|SOLVED)", line):
            continue
        decided += 1
        text = open(certificates).read() if os.path.exists(certificates) else ''
        block = re.search(r"certificate half-angle\n.*?\nend\n", text, re.S)
        if 'certificate checked' not in line or not block:
            continue
        block = block.group(0)
        certified += 1
        check = subprocess.run([CHECKER, certificates], capture_output=True, text=True, timeout=600)
        if 'REJECTED' in check.stdout or 'not checkable' in check.stdout.lower():
            bugs += 1
            print('BUG %d: the checker program does not accept a certificate the engine calls checked: %s' % (number_of_case, case['text']))
        truth = claim_true(case, block)
        if truth is False:
            bugs += 1
            print('BUG %d: an accepted certificate claims something false: %s -> %s\n%s' % (number_of_case, case['text'], line[:200], block))
        elif truth is None:
            suspects += 1
            print('SUSPECT %d: the oracle cannot confirm %s -> %s' % (number_of_case, case['text'], line[:160]))
        for kind, mutated in mutations(block):
            altered += 1
            path = os.path.join(WORK, 'half_angle_%d_%d_%s.cert' % (SEED, number_of_case, kind))
            with open(path, 'w') as f:
                f.write(mutated)
            answer = subprocess.run([CHECKER, path], capture_output=True, text=True, timeout=600).stdout
            if 'ACCEPTED' not in answer:
                continue
            if kind in ('row', 'pi'):
                bugs += 1
                print('BUG %d: the checker accepts a certificate with a %s truth reversed:\n%s' % (number_of_case, kind, mutated))
                continue
            if claim_true(case, mutated) is False:
                bugs += 1
                print('BUG %d: the checker accepts an altered certificate (%s) that claims something false:\n%s' % (number_of_case, kind, mutated))
    print('%d cases: %d decided, %d with a half-angle certificate; %d altered certificates; %d BUG, %d SUSPECT'
          % (COUNT, decided, certified, altered, bugs, suspects))


main()
