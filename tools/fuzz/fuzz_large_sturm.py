r"""Fuzzing differenziale delle tabelle dei segni con numeri grandi (18p-3a, 18p-7a, 18p-15a).

Uso: python3 -I fuzz_large_sturm.py <eseguibile> <checker> <seme> <quanti> <cartella di lavoro>

Costruisce richieste \{t \in \mathbb{R} \mid C\} con C un confronto tra una
frazione di polinomi in t e lo zero, scelte perché i conti della tabella
escano dai 128 bit: polinomi densi di grado 7-12 con coefficienti fino a
qualche centinaio (come P_10 = 3t^10 - 20t^9 + ... - 5), radici multiple,
radici vicine (a 1/10^4 l'una dall'altra), fattori comuni a numeratore e
denominatore, poli. Il programma risponde con le soluzioni scritte; con
--certificates le tabelle certificate vanno anche al verificatore da solo,
che deve accettarle tutte.

L'oracolo è indipendente dal programma: catene di Sturm con le frazioni
esatte di Python (fractions), radici isolate per bisezione fino a 10^-40,
segni calcolati in punti razionali tra una radice e l'altra; nelle radici
la condizione vale o no secondo che il numeratore si annulli e il
denominatore no (dove il denominatore si annulla la condizione è falsa).
Gli estremi scritti dal programma (interi, frazioni, radicali, oppure i
nomi r_{k} con l'intervallo decimale della nota) si riconducono ai punti
dell'oracolo: i radicali calcolati con 60 cifre, i nomi con l'intervallo
della nota, che deve contenere uno e un solo punto.

BUG: una soluzione scritta che non coincide con l'insieme vero in qualche
intervallo o punto; un certificato che il verificatore respinge.
SUSPECT: una risposta che lo script non sa leggere, o un nome r_{k} il cui
intervallo non individua un punto solo.
Le richieste lasciate aperte sono contate, con il motivo (risorsa o altro).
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
getcontext().prec = 80


# Polinomi: liste di coefficienti dal grado 0, interi o frazioni.

def trim(p):
    """Toglie gli zeri in cima."""
    p = list(p)
    while p and p[-1] == 0:
        p.pop()
    return p


def mul(a, b):
    """Prodotto di due polinomi."""
    if not a or not b:
        return []
    r = [0] * (len(a) + len(b) - 1)
    for i, x in enumerate(a):
        for j, y in enumerate(b):
            r[i + j] += x * y
    return trim(r)


def power(a, e):
    """a elevato all'intero e >= 0."""
    r = [1]
    for _ in range(e):
        r = mul(r, a)
    return r


def derivative(a):
    """La derivata."""
    return trim([i * a[i] for i in range(1, len(a))])


def remainder(a, b):
    """Il resto della divisione di a per b, con le frazioni."""
    a = [Fr(x) for x in a]
    while len(a) >= len(b) and a:
        c = a[-1] / b[-1]
        k = len(a) - len(b)
        for i in range(len(b)):
            a[i + k] -= c * b[i]
        a = trim(a)
    return a


def quotient(a, b):
    """Il quoziente esatto di a per b."""
    a = [Fr(x) for x in a]
    q = [Fr(0)] * max(1, len(a) - len(b) + 1)
    while len(a) >= len(b) and a:
        c = a[-1] / b[-1]
        k = len(a) - len(b)
        q[k] = c
        for i in range(len(b)):
            a[i + k] -= c * b[i]
        a = trim(a)
    assert not a, "divisione non esatta"
    return trim(q)


def gcd(a, b):
    """Il massimo comun divisore monico."""
    a, b = trim(a), trim(b)
    while b:
        a, b = b, remainder(a, b)
    return [Fr(x) / Fr(a[-1]) for x in a]


def value(p, x):
    """p(x), esatto."""
    v = Fr(0)
    for c in reversed(p):
        v = v * x + c
    return v


def sturm(p):
    """La catena di Sturm di p."""
    chain = [trim([Fr(c) for c in p]), derivative([Fr(c) for c in p])]
    while chain[-1]:
        r = remainder(chain[-2], chain[-1])
        if not r:
            break
        chain.append([-c for c in r])
    return chain


def changes(chain, x):
    """I cambi di segno della catena in x."""
    signs = [s for s in ((value(q, x) > 0) - (value(q, x) < 0) for q in chain) if s]
    return sum(1 for i in range(len(signs) - 1) if signs[i] != signs[i + 1])


def isolate(p):
    """Le radici reali distinte di p, ognuna con un intervallo razionale
    (a, b) di larghezza al più 10^-40 che la contiene da sola; per una radice
    razionale l'intervallo è degenere (a = b)."""
    if len(trim(p)) <= 1:
        return []
    s = quotient(p, gcd(p, derivative(p)))
    chain = sturm(s)
    bound = 1 + max(abs(Fr(c) / Fr(s[-1])) for c in s[:-1]) if len(s) > 1 else Fr(1)
    found, todo = [], [(-bound, bound)]
    while todo:
        a, b = todo.pop()
        n = changes(chain, a) - changes(chain, b)
        if n == 0:
            continue
        if n == 1:
            found.append((a, b))
            continue
        # Il punto di taglio non deve essere una radice: tra i candidati il
        # primo che non lo è (s ha al più deg s radici, quindi c'è). Una
        # radice razionale si trova poi da sola, come intervallo degenere.
        for k in range(2, 2 + len(s) + 1):
            m = a + (b - a) / k
            if value(s, m) != 0:
                break
        else:
            raise Unreadable("no cut point")
        todo += [(a, m), (m, b)]
    roots = []
    for a, b in found:
        while b - a > Fr(1, 10 ** 40):
            m = (a + b) / 2
            v = value(s, m)
            if v == 0:
                a = b = m
                break
            if (v > 0) == (value(s, a) > 0):
                a = m
            else:
                b = m
        roots.append((a, b))
    return sorted(roots)


def holds(rel, num, den):
    """La verità di num/den rel 0, con den non nullo."""
    v = num / den
    return {'<': v < 0, '\\le': v <= 0, '>': v > 0, '\\ge': v >= 0, '=': v == 0, '\\ne': v != 0}[rel]


def oracle(P, Q, rel):
    """Le celle della tabella vera: punti (le radici distinte di P Q, in
    ordine) e intervalli tra loro, con la verità della condizione in ognuno."""
    PQ = mul(P, Q)
    s = quotient(PQ, gcd(PQ, derivative(PQ)))
    points = isolate(s)
    gP, gQ = gcd(P, s), gcd(Q, s)
    chP, chQ = (sturm(gP) if len(gP) > 1 else None), (sturm(gQ) if len(gQ) > 1 else None)

    def zero(chain, g, a, b):
        if a == b:
            return value(g, a) == 0
        return chain is not None and changes(chain, a) - changes(chain, b) == 1

    truth = []
    for i in range(len(points) + 1):
        lo = points[i - 1][1] if i > 0 else None
        hi = points[i][0] if i < len(points) else None
        if lo is None and hi is None:
            x = Fr(0)
        elif lo is None:
            x = hi - 1
        elif hi is None:
            x = lo + 1
        else:
            x = (lo + hi) / 2
        truth.append(holds(rel, value(P, x), value(Q, x)))
        if i < len(points):
            a, b = points[i]
            if zero(chQ, gQ, a, b):
                truth.append(False)
            else:
                truth.append(holds(rel, Fr(0), Fr(1)) if zero(chP, gP, a, b) else None)
    return points, truth


# Lettura dei numeri scritti dal programma: interi, \frac, \sqrt, \sqrt[n].

class Unreadable(Exception):
    """Un estremo che lo script non sa leggere."""


def number(text):
    """Il valore decimale (60 cifre) di un numero scritto in LaTeX."""
    tokens = re.findall(r"\\frac|\\sqrt|\\left|\\right|\d+|[-+(){}\[\]]|\S", text)
    tokens = [t for t in tokens if t not in ("\\left", "\\right")]
    pos = [0]

    def peek():
        return tokens[pos[0]] if pos[0] < len(tokens) else None

    def take(t=None):
        tok = peek()
        if t is not None and tok != t:
            raise Unreadable(text)
        pos[0] += 1
        return tok

    def group():
        take('{')
        v = expr()
        take('}')
        return v

    def atom():
        tok = peek()
        if tok is None:
            raise Unreadable(text)
        if tok.isdigit():
            take()
            return Decimal(tok)
        if tok == '\\frac':
            take()
            a = group()
            return a / group()
        if tok == '\\sqrt':
            take()
            n = 2
            if peek() == '[':
                take('[')
                n = int(take())
                take(']')
            v = group()
            if v < 0 and n % 2:
                return -((-v) ** (Decimal(1) / n))
            return v.sqrt() if n == 2 else v ** (Decimal(1) / n)
        if tok == '(':
            take()
            v = expr()
            take(')')
            return v
        raise Unreadable(text)

    def term():
        v = atom()
        while peek() is not None and peek() not in ('+', '-', ')', '}'):
            v *= atom()
        return v

    def expr():
        sign = 1
        if peek() == '-':
            take()
            sign = -1
        v = sign * term()
        while peek() in ('+', '-'):
            op = take()
            w = term()
            v = v + w if op == '+' else v - w
        return v

    v = expr()
    if pos[0] != len(tokens):
        raise Unreadable(text)
    return v


def locate(text, points, names):
    """Il posto, tra i punti dell'oracolo, dell'estremo scritto text."""
    text = text.strip()
    if text in names:
        low, high = names[text]
        inside = [i for i, (a, b) in enumerate(points) if a >= low and b <= high]
        if len(inside) != 1:
            raise Unreadable("the interval of " + text + " does not single out one point")
        return inside[0]
    v = number(text)
    best = [i for i, (a, b) in enumerate(points) if Decimal(a.numerator) / a.denominator - Decimal(10) ** -30 <= v <= Decimal(b.numerator) / b.denominator + Decimal(10) ** -30]
    if len(best) != 1:
        raise Unreadable("the endpoint " + text + " is not a root of the condition")
    return best[0]


def written_cells(answer, note, points):
    """Le celle in cui vale la soluzione scritta answer."""
    names = {}
    for m in re.finditer(r"(r_\{\d+\}) is the root of [^;)]*?, between (-?[\d.]+) and (-?[\d.]+)", note or ""):
        names[m.group(1)] = (Fr(m.group(2)), Fr(m.group(3)))
    n = len(points)
    cells = [False] * (2 * n + 1)
    if answer.startswith("\\nexists"):
        return cells
    if answer.startswith("\\forall"):
        return [True] * (2 * n + 1)
    for piece in answer.split(" \\lor "):
        piece = piece.strip()
        m = re.fullmatch(r"t = (.+)", piece)
        if m:
            cells[2 * locate(m.group(1), points, names) + 1] = True
            continue
        m = re.fullmatch(r"t (<|\\le|>|\\ge) (.+)", piece)
        if m:
            k = locate(m.group(2), points, names)
            if m.group(1) in ('<', '\\le'):
                for c in range(0, 2 * k + 1):
                    cells[c] = True
                cells[2 * k + 1] = cells[2 * k + 1] or m.group(1) == '\\le'
            else:
                for c in range(2 * k + 2, 2 * n + 1):
                    cells[c] = True
                cells[2 * k + 1] = cells[2 * k + 1] or m.group(1) == '\\ge'
            continue
        m = re.fullmatch(r"(.+?) (<|\\le) t (<|\\le) (.+)", piece)
        if m:
            a, b = locate(m.group(1), points, names), locate(m.group(4), points, names)
            for c in range(2 * a + 2, 2 * b + 1):
                cells[c] = True
            cells[2 * a + 1] = cells[2 * a + 1] or m.group(2) == '\\le'
            cells[2 * b + 1] = cells[2 * b + 1] or m.group(3) == '\\le'
            continue
        raise Unreadable(piece)
    return cells


# Le richieste.

def latex_poly(p):
    """p in LaTeX, dal grado più alto."""
    out = []
    for i in range(len(p) - 1, -1, -1):
        c = p[i]
        if c == 0:
            continue
        sign = '-' if c < 0 else '+'
        a = abs(c)
        body = ('' if a == 1 and i > 0 else str(a)) + ('t' if i >= 1 else '') + ('^{%d}' % i if i > 1 else '')
        out.append((sign, body))
    if not out:
        return '0'
    text = ('-' if out[0][0] == '-' else '') + out[0][1]
    for sign, body in out[1:]:
        text += ' %s %s' % (sign, body)
    return text


def random_poly(degree, bound):
    """Un polinomio denso del grado dato."""
    p = [rnd.randint(-bound, bound) for _ in range(degree)] + [rnd.choice([-1, 1]) * rnd.randint(1, bound)]
    return p


def linear(p, q):
    """q t - p."""
    return [-p, q]


def family():
    """Una coppia (P, Q) di una delle famiglie, e il nome della famiglia."""
    kind = rnd.choice(['dense', 'multiple', 'close', 'common', 'poles'])
    if kind == 'dense':
        return random_poly(rnd.randint(7, 12), rnd.choice([50, 222, 300])), [1], kind
    if kind == 'multiple':
        P = [rnd.randint(-9, 9) or 1]
        for _ in range(rnd.randint(2, 3)):
            P = mul(P, power(linear(rnd.randint(-20, 20), rnd.randint(1, 9)), rnd.randint(1, 3)))
        P = mul(P, random_poly(rnd.randint(2, 4), 200))
        return P, [1], kind
    if kind == 'close':
        p, q = rnd.randint(-30, 30), rnd.randint(1, 7)
        P = mul(mul(linear(p, q), linear(p * 10000 + q, q * 10000)), random_poly(rnd.randint(3, 6), 150))
        return P, [1], kind
    if kind == 'common':
        F = random_poly(rnd.randint(1, 3), 40)
        return mul(F, random_poly(rnd.randint(4, 7), 200)), mul(F, random_poly(rnd.randint(1, 3), 60)), kind
    Q = mul(linear(rnd.randint(-15, 15), rnd.randint(1, 5)), [rnd.randint(-30, 30), 0, rnd.randint(1, 9)])
    return random_poly(rnd.randint(6, 10), 250), Q, kind


def main():
    os.makedirs(WORK, exist_ok=True)
    cases = []
    for _ in range(COUNT):
        P, Q, kind = family()
        rel = rnd.choice(['<', '\\le', '>', '\\ge', '=', '\\ne'])
        body = latex_poly(P) if Q == [1] else '\\frac{%s}{%s}' % (latex_poly(P), latex_poly(Q))
        cases.append((P, Q, rel, kind, '\\{t \\in \\mathbb{R} \\mid %s %s 0\\}' % (body, rel)))
    source = os.path.join(WORK, 'large_sturm_%d.tex' % SEED)
    certificates = os.path.join(WORK, 'large_sturm_%d.cert' % SEED)
    with open(source, 'w') as f:
        f.write('\\begin{enumerate}\n')
        for case in cases:
            f.write('\\item $\\displaystyle %s$\n' % case[4])
        f.write('\\end{enumerate}\n')
    run = subprocess.run([MR, '--certificates', certificates, source], capture_output=True, text=True, timeout=3600)
    lines = {}
    for line in run.stdout.splitlines():
        m = re.match(r"\s*(\d+)\. (.*)", line)
        if m:
            lines[int(m.group(1))] = m.group(2)
    bugs = suspects = solved = certified = 0
    open_resource, open_other = 0, 0
    for number_, (P, Q, rel, kind, text) in enumerate(cases, 1):
        line = lines.get(number_, '')
        if not line.startswith('SOLVED'):
            if 'resource limit' in line or 'too large' in line or 'budget' in line or 'degree' in line:
                open_resource += 1
            else:
                open_other += 1
            continue
        solved += 1
        certified += ', certificate checked' in line
        head, _, rest = line.partition(': ')
        note = None
        m = re.match(r"(.*?) \((roots without.*|k integer.*)\)$", rest)
        answer = m.group(1) if m else rest
        if m:
            note = m.group(2)
        try:
            points, truth = oracle(P, Q, rel)
            cells = written_cells(answer, note, points)
        except Unreadable as problem:
            suspects += 1
            print('SUSPECT %d (%s): %s -> %s [%s]' % (number_, kind, text, answer, problem))
            continue
        wrong = [c for c in range(len(truth)) if truth[c] is not None and truth[c] != cells[c]]
        if wrong:
            bugs += 1
            print('BUG %d (%s): %s -> %s (wrong cells %s)' % (number_, kind, text, answer, wrong[:6]))
    check = subprocess.run([CHECKER, certificates], capture_output=True, text=True, timeout=3600) if os.path.exists(certificates) else None
    rejected = 0
    if check is not None:
        for line in check.stdout.splitlines():
            if 'REJECTED' in line:
                rejected += 1
                print('BUG: the standalone checker rejects a certificate: ' + line)
    bugs += rejected
    print('%d requests: %d solved (%d with a checked certificate), %d open at a resource limit, %d open otherwise; %d BUG, %d SUSPECT'
          % (COUNT, solved, certified, open_resource, open_other, bugs, suspects))


main()
