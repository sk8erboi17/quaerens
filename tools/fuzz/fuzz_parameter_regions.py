#!/usr/bin/env python3
"""Fuzzing differenziale degli integrali con parametri su un insieme o su una
superficie (capitolo 114 di main.c).

Uso: python3 -I fuzz_parameter_regions.py <mathresearcher> <seme> <quanti> <cartella di lavoro> [<verificatore>]

Genera a caso problemi della famiglia del capitolo 114, mai visti dal
programma: integrali sotto \\forall dei parametri su un'ellisse di semiassi
a e b, un rettangolo [0, a] x [0, b], un disco di raggio r, un triangolo
0 <= y <= x <= a, una scatola, una palla di raggio R, un cilindro di raggio r
e altezza h, la sfera di raggio R (con dS), e il lavoro lungo il bordo di un
disco di raggio r (la formula di Green). La funzione è un polinomio di grado
al più 2 nelle coordinate, con coefficienti interi o un parametro c in R.
Per ognuno scrive la richiesta; se il programma risponde, legge la risposta
(una formula nei parametri) e la confronta con l'oracolo in tre punti scelti
a caso tra i valori positivi dei parametri; poi scrive l'enunciato falso
"= risposta + 1/7", che il programma non deve dimostrare.

L'oracolo conosce l'insieme che ha generato e lo integra da sé, con le sue
coordinate (polari, sferiche, cartesiane) e Gauss-Legendre, ai valori
numerici dei parametri. Non usa il programma, né la dilatazione che il
programma cerca.

BUG: il programma risolve con una formula lontana dall'oracolo (oltre 1e-6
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
    """Il lettore del LaTeX delle risposte, con i parametri ai valori di env."""

    def __init__(self, text, env):
        text = text.replace('\\left', '').replace('\\right', '').replace('\\,', ' ').replace('\\cdot', '*')
        self.t = re.findall(r'\\[a-zA-Z]+|\d+\.\d+|\d+|[a-zA-Z]|[{}()\[\]^+\-*/|]', text)
        self.i = 0
        self.env = env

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
        if tok in self.env:
            return self.env[tok]
        if tok == 'e':
            return math.e
        if tok == '\\frac':
            a = self.group()
            return a / self.group()
        if tok == '\\sqrt':
            return math.sqrt(self.group())
        raise ValueError('unknown token %s' % tok)

    def factor(self):
        value = self.atom()
        while self.peek() == '^':
            self.take()
            exponent = self.group() if self.peek() == '{' else float(self.take())
            value = value ** exponent
        return value


def latex_value(text, env):
    reader = Reader(text, env)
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


NODES = gauss_nodes(12)


def integrate(g, bounds):
    """\\int g su una scatola di intervalli, gli estremi interni funzioni dei
    punti esterni: bounds[k](punto finora) = (basso, alto)."""
    def rec(k, point):
        if k == len(bounds):
            return g(*point)
        low, high = bounds[k](*point)
        half, mid = (high - low) / 2, (high + low) / 2
        return sum(w * half * rec(k + 1, point + [mid + half * x]) for x, w in zip(*NODES))
    return rec(0, [])


def poly_text(f, letters):
    """f: dizionario {esponenti: coefficiente testo} -> LaTeX."""
    parts = []
    for exps, coef in f:
        body = ' '.join(l if e == 1 else '%s^{%d}' % (l, e) for l, e in zip(letters, exps) if e)
        parts.append((coef, body))
    out = ''
    for coef, body in parts:
        negative = coef.startswith('-')
        magnitude = coef[1:] if negative else coef
        if magnitude == '1' and body:
            magnitude = ''
        term = (magnitude + ' ' + body).strip() if body else magnitude
        out += (' - ' if negative else ' + ') + term if out else ('-' if negative else '') + term
    return out or '0'


def poly_value(f, point, env):
    total = 0.0
    for exps, coef in f:
        c = -env[coef[1:]] if coef in ('-c',) else env['c'] if coef == 'c' else float(coef)
        v = c
        for x, e in zip(point, exps):
            v *= x ** e
        total += v
    return total


def random_poly(rnd, letters, with_c):
    """Un polinomio di grado al più 2, con due o tre monomi."""
    monomials = [tuple(1 if j == i else 0 for j in range(len(letters))) for i in range(len(letters))]
    monomials += [tuple(2 if j == i else 0 for j in range(len(letters))) for i in range(len(letters))]
    monomials += [(0,) * len(letters)]
    if len(letters) >= 2:
        monomials.append((1, 1) + (0,) * (len(letters) - 2))
    chosen = rnd.sample(monomials, rnd.randint(1, 3))
    f = []
    for k, m in enumerate(chosen):
        coef = rnd.choice(['1', '2', '3', '-1', '-2'])
        if with_c and k == 0:
            coef = rnd.choice(['c', '-c'])
        f.append((m, coef))
    return f


def gen_ellipse(rnd):
    params = ['a', 'b']
    written = rnd.choice(['b^{2} x^{2} + a^{2} y^{2} \\le a^{2} b^{2}', '\\frac{x^{2}}{a^{2}} + \\frac{y^{2}}{b^{2}} \\le 1'])
    bounds = [lambda: (0, 1), lambda r: (0, 2 * math.pi)]
    return params, ('x', 'y'), written, lambda f, env: integrate(
        lambda r, t: poly_value(f, (env['a'] * r * math.cos(t), env['b'] * r * math.sin(t)), env) * env['a'] * env['b'] * r, bounds)


def gen_rectangle(rnd):
    params = ['a', 'b']
    written = '0 \\le x \\le a \\land 0 \\le y \\le b'
    return params, ('x', 'y'), written, lambda f, env: integrate(lambda x, y: poly_value(f, (x, y), env), [lambda: (0, env['a']), lambda x: (0, env['b'])])


def gen_disc(rnd):
    params = ['r']
    written = 'x^{2} + y^{2} \\le r^{2}'
    return params, ('x', 'y'), written, lambda f, env: integrate(
        lambda s, t: poly_value(f, (s * math.cos(t), s * math.sin(t)), env) * s, [lambda: (0, env['r']), lambda s: (0, 2 * math.pi)])


def gen_triangle(rnd):
    params = ['a']
    written = '0 \\le y \\land y \\le x \\land x \\le a'
    return params, ('x', 'y'), written, lambda f, env: integrate(lambda x, y: poly_value(f, (x, y), env), [lambda: (0, env['a']), lambda x: (0, x)])


def gen_box(rnd):
    params = ['a', 'b', 'h']
    written = '0 \\le x \\le a \\land 0 \\le y \\le b \\land 0 \\le z \\le h'
    return params, ('x', 'y', 'z'), written, lambda f, env: integrate(
        lambda x, y, z: poly_value(f, (x, y, z), env), [lambda: (0, env['a']), lambda x: (0, env['b']), lambda x, y: (0, env['h'])])


def gen_ball(rnd):
    params = ['R']
    written = 'x^{2} + y^{2} + z^{2} \\le R^{2}'

    def g(s, p, t, f, env):
        point = (s * math.sin(p) * math.cos(t), s * math.sin(p) * math.sin(t), s * math.cos(p))
        return poly_value(f, point, env) * s * s * math.sin(p)
    return params, ('x', 'y', 'z'), written, lambda f, env: integrate(
        lambda s, p, t: g(s, p, t, f, env), [lambda: (0, env['R']), lambda s: (0, math.pi), lambda s, p: (0, 2 * math.pi)])


def gen_cylinder(rnd):
    params = ['r', 'h']
    written = 'x^{2} + y^{2} \\le r^{2} \\land 0 \\le z \\le h'
    return params, ('x', 'y', 'z'), written, lambda f, env: integrate(
        lambda s, t, z: poly_value(f, (s * math.cos(t), s * math.sin(t), z), env) * s, [lambda: (0, env['r']), lambda s: (0, 2 * math.pi), lambda s, t: (0, env['h'])])


SETS = [('ellipse', gen_ellipse), ('rectangle', gen_rectangle), ('disc', gen_disc), ('triangle', gen_triangle), ('box', gen_box), ('ball', gen_ball),
        ('cylinder', gen_cylinder)]


def prefix(params, with_c):
    text = '\\forall c \\in \\mathbb{R}\\ ' if with_c else ''
    return text + '\\forall %s \\in \\mathbb{R}^{+}\\ ' % ', '.join(params)


def make_problem(rnd):
    """Ritorna (nome, testo della richiesta senza la parentesi finale,
    parametri, oracolo(env))."""
    with_c = rnd.random() < 0.4
    kind = rnd.randrange(len(SETS) + 2)
    if kind < len(SETS):
        name, gen = SETS[kind]
        params, letters, written, oracle = gen(rnd)
        f = random_poly(rnd, letters, with_c)
        space = '\\mathbb{R}^{%d}' % len(letters)
        tuple_text = '(%s)' % ', '.join(letters)
        differentials = ' \\, '.join('d' + l for l in letters)
        text = '\\int_{\\{%s \\in %s \\mid %s\\}} %s \\, %s' % (tuple_text, space, written, poly_text(f, letters), differentials)
        return name, prefix(params, with_c) + '(' + text, params + (['c'] if with_c else []), lambda env: oracle(f, env)
    if kind == len(SETS):
        # La sfera di raggio R, con dS.
        f = random_poly(rnd, ('x', 'y', 'z'), with_c)

        def oracle(env):
            R = env['R']
            return integrate(lambda p, t: poly_value(f, (R * math.sin(p) * math.cos(t), R * math.sin(p) * math.sin(t), R * math.cos(p)), env)
                             * R * R * math.sin(p), [lambda: (0, math.pi), lambda p: (0, 2 * math.pi)])
        text = '\\int_{\\{(x, y, z) \\in \\mathbb{R}^{3} \\mid x^{2} + y^{2} + z^{2} = R^{2}\\}} %s \\, dS' % poly_text(f, ('x', 'y', 'z'))
        return 'sphere', prefix(['R'], with_c) + '(' + text, ['R'] + (['c'] if with_c else []), oracle
    # Il lavoro lungo il bordo del disco di raggio r, in senso antiorario.
    P, Q = random_poly(rnd, ('x', 'y'), with_c), random_poly(rnd, ('x', 'y'), False)

    def work(env):
        # La regola dei trapezi su un periodo: esatta per i polinomi
        # trigonometrici di grado minore del numero dei punti (qui al più 3).
        r, points = env['r'], 64

        def g(t):
            return (poly_value(P, (r * math.cos(t), r * math.sin(t)), env) * (-r * math.sin(t))
                    + poly_value(Q, (r * math.cos(t), r * math.sin(t)), env) * r * math.cos(t))
        return sum(g(2 * math.pi * k / points) for k in range(points)) * 2 * math.pi / points
    text = '\\int_{\\partial^{+} \\{(x, y) \\in \\mathbb{R}^{2} \\mid x^{2} + y^{2} \\le r^{2}\\}} (%s, %s) \\cdot dP' % (poly_text(P, ('x', 'y')), poly_text(Q, ('x', 'y')))
    return 'green', prefix(['r'], with_c) + '(' + text, ['r'] + (['c'] if with_c else []), work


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
    problems = [make_problem(rnd) for _ in range(count)]
    path = work / ('parameter_requests_%d.tex' % seed)
    path.write_text(document([p[1] + ')' for p in problems]))
    lines = run(program, path)
    bugs = suspects = 0
    tally, falses = {}, []
    for i, (name, text, params, oracle) in enumerate(problems):
        tally.setdefault(name, [0, 0])[1] += 1
        line = lines[i] if i < len(lines) else ''
        if not re.match(r'\s*\d+\. SOLVED', line):
            continue
        answer = line.rsplit(': ', 1)[1]
        worst, unread = 0.0, None
        for _ in range(3):
            env = {p: rnd.uniform(0.5, 2.5) for p in params}
            if 'c' in env:
                env['c'] = rnd.uniform(-2, 2)
            true = oracle(env)
            try:
                got = latex_value(answer, env)
            except (ValueError, ZeroDivisionError, OverflowError, IndexError) as exc:
                unread = exc
                break
            worst = max(worst, abs(got - true) / max(1.0, abs(true)))
        if unread is not None:
            print('SUSPECT (answer not read: %s): %s) -> %s' % (unread, text, answer))
            suspects += 1
            continue
        if worst > 1e-6:
            print('BUG: solved %s) with %s, oracle off by %.3g' % (text, answer, worst))
            bugs += 1
            continue
        if worst > 1e-9:
            print('SUSPECT (close): %s) -> %s (%.3g)' % (text, answer, worst))
            suspects += 1
        tally[name][0] += 1
        falses.append('%s = %s + \\frac{1}{7})' % (text, answer))
    refuted = 0
    if falses:
        path = work / ('parameter_false_%d.tex' % seed)
        path.write_text(document(falses))
        lines = run(program, path)
        for k, line in enumerate(lines):
            if re.match(r'\s*\d+\. PROVED', line):
                print('BUG: proved the false statement %s' % falses[k])
                bugs += 1
            elif re.match(r'\s*\d+\. FALSE', line):
                refuted += 1
    for name, (solved, total) in sorted(tally.items()):
        print('%-10s %d of %d solved and confirmed by the oracle' % (name, solved, total))
    print('false statements: %d written, %d refuted, none may be proved' % (len(falses), refuted))
    print('BUG lines: %d, SUSPECT lines: %d' % (bugs, suspects))
    if checker:
        counts = [replay(rnd, checker, work / (name % seed)) for name in ('parameter_requests_%d.cert', 'parameter_false_%d.cert')]
        print('replayed %d certificates, %d accepted; forged %d, %d accepted' % tuple(map(sum, zip(*counts))))


if __name__ == '__main__':
    main()
