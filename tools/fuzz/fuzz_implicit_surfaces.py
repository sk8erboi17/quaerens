#!/usr/bin/env python3
"""Fuzzing differenziale degli integrali su superfici date da un'equazione
(capitolo 113 di main.c).

Uso: python3 -I fuzz_implicit_surfaces.py <mathresearcher> <seme> <quanti> <cartella di lavoro> [<verificatore>]

Genera a caso problemi della famiglia del capitolo 113, mai visti dal
programma: sfere (anche tagliate da un piano z >= ...), cilindri, coni,
paraboloidi e iperboloidi a una falda, con centro e misure intere scelte a
caso, l'equazione scritta sviluppata (x^2 - 2x + y^2 + ... = 0), e una
funzione polinomiale f(x, y, z) di grado al più 2. Per ognuno scrive la
richiesta \\int_{S} f \\, dS; se il programma risponde, legge la risposta e
la confronta con l'oracolo; poi scrive l'enunciato falso "= risposta +
1/7", che il programma non deve dimostrare.

L'oracolo conosce la superficie che ha generato e la parametrizza da sé,
con le coordinate di quella superficie (sferiche, cilindriche, la falda
del cono, ...) e l'elemento d'area scritto a mano per ognuna; integra con
Gauss-Legendre in due variabili. Non usa il programma, né i rami
dell'equazione che il programma calcola.

BUG: il programma risolve con un valore lontano dall'oracolo (oltre 1e-6
relativo), o dimostra un enunciato falso.
SUSPECT: la risposta non si legge, o differisce poco (tra 1e-9 e 1e-6).

Con il <verificatore> si rileggono i certificati set-integral, e se ne falsificano le
copie come in fuzz_change_of_variables.py: un certificato del programma rifiutato e uno
falsificato accettato sono BUG.
"""
import math
import random
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fuzz_change_of_variables import replay


class Reader:
    """Il lettore del LaTeX delle risposte (numeri, radici, \\pi, logaritmi)."""

    def __init__(self, text):
        text = text.replace('\\left', '').replace('\\right', '').replace('\\,', ' ').replace('\\cdot', '*')
        self.t = re.findall(r'\\[a-zA-Z]+|\d+\.\d+|\d+|[a-zA-Z]|[{}()\[\]^+\-*/|]', text)
        self.i = 0

    def peek(self):
        return self.t[self.i] if self.i < len(self.t) else None

    def take(self, want=None):
        tok = self.peek()
        if want is not None and tok != want:
            raise ValueError('expected %s, found %s' % (want, tok))
        self.i += 1
        return tok

    def expr(self):
        value = self.term()
        while self.peek() in ('+', '-'):
            sign = self.take()
            right = self.term()
            value = value + right if sign == '+' else value - right
        return value

    def term(self):
        if self.peek() == '-':
            self.take()
            return -self.term()
        value = self.factor()
        while True:
            tok = self.peek()
            if tok == '*':
                self.take()
                value *= self.factor()
            elif tok == '/':
                self.take()
                value /= self.factor()
            elif tok is not None and tok not in ('+', '-', ')', '}', ']', '|', '^'):
                value *= self.factor()
            else:
                return value

    def group(self):
        self.take('{')
        value = self.expr()
        self.take('}')
        return value

    def atom(self):
        tok = self.take()
        if tok in ('(', '{'):
            value = self.expr()
            self.take(')' if tok == '(' else '}')
            return value
        if tok == '|':
            value = abs(self.expr())
            self.take('|')
            return value
        if re.fullmatch(r'\d+(\.\d+)?', tok):
            return float(tok)
        if tok == '\\pi':
            return math.pi
        if tok == 'e':
            return math.e
        if tok == '\\frac':
            a = self.group()
            return a / self.group()
        if tok == '\\sqrt':
            return math.sqrt(self.group())
        functions = {'\\ln': math.log, '\\log': math.log10, '\\arctan': math.atan, '\\arcsin': math.asin, '\\sin': math.sin, '\\cos': math.cos}
        if tok in functions:
            return functions[tok](self.factor())
        raise ValueError('unknown token %s' % tok)

    def factor(self):
        value = self.atom()
        while self.peek() == '^':
            self.take()
            exponent = self.group() if self.peek() == '{' else float(self.take())
            value = value ** exponent
        return value


def latex_value(text):
    reader = Reader(text)
    value = reader.expr()
    if reader.peek() is not None:
        raise ValueError('text left: %s' % reader.t[reader.i:])
    return value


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


NODES, WEIGHTS = gauss_nodes(24)


def double(g, a, b, c, d, pieces):
    """\\int_a^b \\int_c^d g(u, v) dv du, Gauss-Legendre composto."""
    total, hu, hv = 0.0, (b - a) / pieces, (d - c) / pieces
    for i in range(pieces):
        for j in range(pieces):
            for x, wx in zip(NODES, WEIGHTS):
                u = a + hu * (i + (x + 1) / 2)
                for y, wy in zip(NODES, WEIGHTS):
                    v = c + hv * (j + (y + 1) / 2)
                    total += wx * wy * hu * hv / 4 * g(u, v)
    return total


def poly_text(coef):
    out = []
    for powers, c in sorted(coef.items(), reverse=True):
        if c == 0:
            continue
        mono = ''.join(l if p == 1 else '%s^{%d}' % (l, p) for l, p in zip('xyz', powers) if p)
        word = ('' if abs(c) == 1 and mono else str(abs(c))) + mono
        out.append(('- ' if c < 0 else '+ ') + word)
    if not out:
        return '0'
    text = ' '.join(out)
    return text[2:] if text.startswith('+ ') else '-' + text[2:]


def poly_value(coef, p):
    return sum(c * p[0] ** e[0] * p[1] ** e[1] * p[2] ** e[2] for e, c in coef.items())


def random_f(rnd):
    coef = {}
    for _ in range(rnd.randint(1, 3)):
        e = [0, 0, 0]
        for _ in range(rnd.randint(0, 2)):
            e[rnd.randrange(3)] += 1
        coef[tuple(e)] = coef.get(tuple(e), 0) + rnd.choice([-2, -1, 1, 2, 3])
    return coef


def quadric(alpha, centre, constant):
    """L'equazione \\sum alpha_i (x_i - c_i)^2 + constant = 0, sviluppata:
    i coefficienti di x_i^2, di x_i e il termine noto, come testo."""
    words, known = [], constant
    for letter, a, c in zip('xyz', alpha, centre):
        if a:
            words.append((a, '%s^{2}' % letter))
        if a and c:
            words.append((-2 * a * c, letter))
        known += a * c * c
    if known:
        words.append((known, ''))
    text = ''
    for k, (c, mono) in enumerate(words):
        sign = '-' if c < 0 else '+'
        body = (str(abs(c)) if abs(c) != 1 or not mono else '') + mono
        text += (('-' if c < 0 else '') + body) if k == 0 else ' %s %s' % (sign, body)
    return text + ' = 0'


def gen_sphere(rnd):
    a, b, c, R = rnd.randint(-2, 2), rnd.randint(-2, 2), rnd.randint(-2, 2), rnd.randint(1, 3)
    cut = rnd.random() < 0.5
    h = rnd.randint(-R + 1, R - 1) if cut and R > 1 else 0
    conditions = quadric((1, 1, 1), (a, b, c), -R * R) + (' \\land z \\ge %d' % (c + h) if cut else '')
    top = math.acos(h / R) if cut else math.pi
    point = lambda u, v: (a + R * math.sin(u) * math.cos(v), b + R * math.sin(u) * math.sin(v), c + R * math.cos(u))
    return conditions, lambda f: double(lambda u, v: poly_value(f, point(u, v)) * R * R * math.sin(u), 0, top, 0, 2 * math.pi, 6)


def gen_cylinder(rnd):
    a, b, R = rnd.randint(-2, 2), rnd.randint(-2, 2), rnd.randint(1, 3)
    z0 = rnd.randint(-2, 1)
    z1 = z0 + rnd.randint(1, 3)
    conditions = quadric((1, 1, 0), (a, b, 0), -R * R) + ' \\land %d \\le z \\le %d' % (z0, z1)
    return conditions, lambda f: double(lambda u, v: poly_value(f, (a + R * math.cos(v), b + R * math.sin(v), u)) * R, z0, z1, 0, 2 * math.pi, 6)


def gen_cone(rnd):
    a, b, c, H = rnd.randint(-2, 2), rnd.randint(-2, 2), rnd.randint(-2, 2), rnd.randint(1, 3)
    conditions = quadric((1, 1, -1), (a, b, c), 0) + ' \\land %d \\le z \\le %d' % (c, c + H)
    return conditions, lambda f: double(lambda u, v: poly_value(f, (a + u * math.cos(v), b + u * math.sin(v), c + u)) * math.sqrt(2) * u, 0, H, 0, 2 * math.pi, 6)


def gen_paraboloid(rnd):
    k, Z = rnd.randint(1, 3), rnd.randint(1, 3)
    conditions = 'x^{2} + y^{2} - %sz = 0 \\land z \\le %d' % ('' if k == 1 else str(k), Z)
    top = math.sqrt(k * Z)
    return conditions, lambda f: double(lambda u, v: poly_value(f, (u * math.cos(v), u * math.sin(v), u * u / k)) * u * math.sqrt(1 + 4 * u * u / (k * k)),
                                        0, top, 0, 2 * math.pi, 6)


def gen_hyperboloid(rnd):
    R, H = rnd.randint(1, 2), rnd.randint(1, 2)
    conditions = quadric((1, 1, -1), (0, 0, 0), -R * R) + ' \\land -%d \\le z \\le %d' % (H, H)

    def g(u, v, f):
        rho = math.sqrt(R * R + u * u)
        return poly_value(f, (rho * math.cos(v), rho * math.sin(v), u)) * math.sqrt(R * R + 2 * u * u)
    return conditions, lambda f: double(lambda u, v: g(u, v, f), -H, H, 0, 2 * math.pi, 6)


GENERATORS = [('sphere', gen_sphere), ('cylinder', gen_cylinder), ('cone', gen_cone), ('paraboloid', gen_paraboloid), ('hyperboloid', gen_hyperboloid)]


def document(items):
    body = '\n'.join('\\item $\\displaystyle %s$' % s for s in items)
    return '\\documentclass{article}\n\\usepackage{amsmath,amssymb}\n\\begin{document}\n\\begin{enumerate}\n%s\n\\end{enumerate}\n\\end{document}\n' % body


def run(program, path):
    """Le righe dei verdetti; i certificati vanno accanto a path."""
    path.with_suffix('.cert').unlink(missing_ok=True)
    try:
        return [l for l in subprocess.run([program, '--certificates', str(path.with_suffix('.cert')), str(path)], capture_output=True, text=True, timeout=1800).stdout.splitlines()
                if re.match(r'\s*\d+\. ', l)]
    except subprocess.TimeoutExpired:
        return []


def main():
    if len(sys.argv) not in (5, 6):
        print(__doc__)
        sys.exit(2)
    checker = sys.argv[5] if len(sys.argv) > 5 else None
    program, seed, count, work = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), Path(sys.argv[4])
    work.mkdir(parents=True, exist_ok=True)
    rnd = random.Random(seed)
    problems = []
    for _ in range(count):
        name, gen = rnd.choice(GENERATORS)
        conditions, oracle = gen(rnd)
        f = random_f(rnd)
        text = '\\int_{\\{(x, y, z) \\in \\mathbb{R}^{3} \\mid %s\\}} %s \\, dS' % (conditions, poly_text(f))
        problems.append((name, text, oracle, f))
    path = work / ('implicit_requests_%d.tex' % seed)
    path.write_text(document([p[1] for p in problems]))
    lines = run(program, path)
    bugs = suspects = 0
    tally, falses, false_values = {}, [], []
    for i, (name, text, oracle, f) in enumerate(problems):
        tally.setdefault(name, [0, 0])[1] += 1
        line = lines[i] if i < len(lines) else ''
        if not re.match(r'\s*\d+\. SOLVED', line):
            continue
        answer = line.rsplit(': ', 1)[1]
        true = oracle(f)
        try:
            got = latex_value(answer)
        except (ValueError, ZeroDivisionError, OverflowError, IndexError) as exc:
            print('SUSPECT (answer not read: %s): %s -> %s' % (exc, text, answer))
            suspects += 1
            continue
        gap = abs(got - true) / max(1.0, abs(true))
        if gap > 1e-6:
            print('BUG: solved %s with %s = %.12g, oracle %.12g' % (text, answer, got, true))
            bugs += 1
            continue
        if gap > 1e-9:
            print('SUSPECT (close): %s -> %s (%.3g)' % (text, answer, gap))
            suspects += 1
        tally[name][0] += 1
        falses.append('%s = %s + \\frac{1}{7}' % (text, answer))
        false_values.append(true)
    refuted = 0
    if falses:
        path = work / ('implicit_false_%d.tex' % seed)
        path.write_text(document(falses))
        lines = run(program, path)
        for k, line in enumerate(lines):
            if re.match(r'\s*\d+\. PROVED', line):
                print('BUG: proved the false statement %s' % falses[k])
                bugs += 1
            elif re.match(r'\s*\d+\. FALSE', line):
                refuted += 1
    for name, (solved, total) in sorted(tally.items()):
        print('%-12s %d of %d solved and confirmed by the oracle' % (name, solved, total))
    print('false statements: %d written, %d refuted, none may be proved' % (len(falses), refuted))
    print('BUG lines: %d, SUSPECT lines: %d' % (bugs, suspects))
    if checker:
        counts = [replay(rnd, checker, work / (name % seed)) for name in ('implicit_requests_%d.cert', 'implicit_false_%d.cert')]
        print('replayed %d certificates, %d accepted; forged %d, %d accepted' % tuple(map(sum, zip(*counts))))


if __name__ == '__main__':
    main()
