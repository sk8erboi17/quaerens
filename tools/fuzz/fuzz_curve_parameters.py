#!/usr/bin/env python3
"""Fuzzing differenziale degli integrali lungo una curva con parametri e
radici di quadrati (capitolo 112 di main.c).

Uso: python3 -I fuzz_curve_parameters.py <mathresearcher> <seme> <quanti> <cartella di lavoro> [<verificatore>]

Genera a caso problemi della famiglia del capitolo 112, mai visti dal
programma, in quattro forme:
  circle:   un arco di circonferenza o di ellisse (c + a cos t, d + b sin t),
            con a, b numeri o parametri sotto \\forall, e una funzione
            polinomiale f(x, y) integrata in ds (la velocità è una radice di
            un quadrato quando a = b);
  helix:    un'elica (a cos t, a sin t, b t) e il lavoro di un campo
            polinomiale, con a, b parametri positivi o reali;
  hodograph: una curva polinomiale con odografo pitagorico, x' = u^2 - v^2,
            y' = 2 u v con u, v di primo grado, la cui velocità u^2 + v^2 è la
            radice di un quadrato, eventualmente scalata da un parametro a > 0;
  segment:  il segmento (t, m t) con t \\in [0, a], a parametro positivo, e
            una funzione polinomiale in ds.
Per ognuno scrive la richiesta (senza valore). Se il programma risponde, la
risposta si legge con un piccolo lettore di LaTeX e si confronta con
l'oracolo in tre scelte di valori dei parametri; poi si scrive l'enunciato
falso "= risposta + 1/7" (o con il segno cambiato), che l'oracolo conferma
falso, e il programma non deve dimostrarlo.

L'oracolo integra numericamente la definizione, \\int f(e(t)) |e'(t)| dt o
\\int F(e(t)) \\cdot e'(t) dt, con Gauss-Legendre composto e le derivate
calcolate dai coefficienti generati: non usa il programma.

BUG: il programma risolve con un valore lontano dall'oracolo (oltre 1e-6
relativo in una scelta dei parametri), o dimostra un enunciato falso.
SUSPECT: la risposta non si legge, o l'oracolo e la risposta differiscono
poco (tra 1e-9 e 1e-6).
Stampa, per forma, quanti problemi il programma decide.

Con il <verificatore> si rileggono i certificati set-integral, e se ne falsificano le
copie come in fuzz_change_of_variables.py: un certificato del programma rifiutato e uno
falsificato accettato sono BUG.
"""
import math
import random
import re
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fuzz_change_of_variables import replay

# ---------------------------------------------------------------------------
# Lettore del LaTeX delle risposte, con le lettere dei parametri.


class Reader:
    def __init__(self, text, env):
        text = text.replace('\\left', '').replace('\\right', '').replace('\\,', ' ').replace('\\cdot', '*')
        text = text.replace('\\displaystyle', '')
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
            index = 2.0
            if self.peek() == '[':
                self.take('[')
                index = self.expr()
                self.take(']')
            value = self.group()
            return math.copysign(abs(value) ** (1 / index), value)
        functions = {'\\ln': math.log, '\\log': math.log10, '\\arctan': math.atan, '\\sin': math.sin, '\\cos': math.cos,
                     '\\tan': math.tan, '\\arcsin': math.asin, '\\arccos': math.acos}
        if tok in functions:
            power = None
            if self.peek() == '^':
                self.take()
                power = self.group() if self.peek() == '{' else float(self.take())
            argument = self.factor()
            value = functions[tok](argument)
            return value ** power if power is not None else value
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


# ---------------------------------------------------------------------------
# L'oracolo: Gauss-Legendre composto sulla definizione.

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


NODES, WEIGHTS = gauss_nodes(16)


def quadrature(g, low, high, pieces):
    total, h = 0.0, (high - low) / pieces
    for k in range(pieces):
        a = low + k * h
        for x, w in zip(NODES, WEIGHTS):
            total += w * h / 2 * g(a + h / 2 * (x + 1))
    return total


def oracle(problem, env):
    """Il valore della definizione con i parametri in env (due griglie)."""
    low, high = problem['low'](env), problem['high'](env)

    def integrand(t):
        point, speed = problem['curve'](t, env), problem['speed'](t, env)
        if problem['work']:
            return sum(f * s for f, s in zip(problem['field'](point, env), speed))
        return problem['f'](point, env) * math.sqrt(sum(s * s for s in speed))
    coarse, fine = quadrature(integrand, low, high, 32), quadrature(integrand, low, high, 64)
    return fine, abs(fine - coarse)


# ---------------------------------------------------------------------------
# I generatori: testo LaTeX e funzioni numeriche dello stesso problema.

def poly_text(coef, letters):
    """Un polinomio dato come {esponenti: coefficiente intero} nelle lettere."""
    out = []
    for powers, c in sorted(coef.items(), reverse=True):
        if c == 0:
            continue
        mono = ''.join(l if p == 1 else '%s^{%d}' % (l, p) for l, p in zip(letters, powers) if p)
        word = ('' if abs(c) == 1 and mono else str(abs(c))) + mono
        out.append(('- ' if c < 0 else '+ ') + word)
    if not out:
        return '0'
    text = ' '.join(out)
    return text[2:] if text.startswith('+ ') else '-' + text[2:]


def poly_value(coef, point):
    return sum(c * math.prod(v ** p for v, p in zip(point, powers)) for powers, c in coef.items())


def random_poly(rnd, letters, degree):
    coef = {}
    for _ in range(rnd.randint(1, 3)):
        powers = [0] * letters
        for _ in range(rnd.randint(0, degree)):
            powers[rnd.randrange(letters)] += 1
        coef[tuple(powers)] = coef.get(tuple(powers), 0) + rnd.choice([-3, -2, -1, 1, 2, 3])
    return coef


ANGLES = [('\\frac{\\pi}{2}', math.pi / 2), ('\\pi', math.pi), ('2\\pi', 2 * math.pi), ('\\frac{\\pi}{3}', math.pi / 3)]


def gen_circle(rnd):
    radius_param = rnd.random() < 0.6
    c, d = rnd.randint(-2, 2), rnd.randint(-2, 2)
    ellipse = not radius_param and rnd.random() < 0.3
    a_text, b_text = ('a', 'a') if radius_param else (str(rnd.randint(1, 3)),) * 2
    if ellipse:
        b_text = str(rnd.randint(1, 3))
    angle_text, angle = rnd.choice(ANGLES)
    f = random_poly(rnd, 2, 2)
    shift = lambda k, text: text if k == 0 else ('%d + %s' % (k, text))
    comp_x = shift(c, '%s\\cos t' % ('' if a_text == '1' else a_text))
    comp_y = shift(d, '%s\\sin t' % ('' if b_text == '1' else b_text))
    head = '\\forall a \\in \\mathbb{R}^{+}\\ (' if radius_param else ''
    text = '%s\\int_{\\{(x, y) = (%s, %s) \\mid t \\in [0, %s]\\}} %s \\, ds%s' % (head, comp_x, comp_y, angle_text, poly_text(f, 'xy'),
                                                                                       ')' if radius_param else '')
    ra = lambda env: env['a'] if radius_param else float(a_text)
    rb = lambda env: env['a'] if radius_param else float(b_text)
    return {'kind': 'circle', 'text': text, 'params': ['a'] if radius_param else [], 'positive': True, 'work': False,
            'low': lambda env: 0.0, 'high': lambda env: angle,
            'curve': lambda t, env: (c + ra(env) * math.cos(t), d + rb(env) * math.sin(t)),
            'speed': lambda t, env: (-ra(env) * math.sin(t), rb(env) * math.cos(t)),
            'f': lambda p, env: poly_value(f, p)}


def gen_helix(rnd):
    positive = rnd.random() < 0.6
    field = [random_poly(rnd, 3, 2) for _ in range(3)]
    domain = '\\mathbb{R}^{+}' if positive else '\\mathbb{R}'
    text = ('\\forall a, b \\in %s\\ (\\int_{\\{(x, y, z) = (a\\cos t, a\\sin t, b t) \\mid t \\in [0, 2\\pi]\\}} (%s, %s, %s) \\cdot dP)'
            % (domain, poly_text(field[0], 'xyz'), poly_text(field[1], 'xyz'), poly_text(field[2], 'xyz')))
    return {'kind': 'helix', 'text': text, 'params': ['a', 'b'], 'positive': positive, 'work': True,
            'low': lambda env: 0.0, 'high': lambda env: 2 * math.pi,
            'curve': lambda t, env: (env['a'] * math.cos(t), env['a'] * math.sin(t), env['b'] * t),
            'speed': lambda t, env: (-env['a'] * math.sin(t), env['a'] * math.cos(t), env['b']),
            'field': lambda p, env: [poly_value(q, p) for q in field]}


def frac_text(q):
    q = Fraction(q)
    if q.denominator == 1:
        return str(q.numerator)
    sign = '-' if q < 0 else ''
    return '%s\\frac{%d}{%d}' % (sign, abs(q.numerator), q.denominator)


def upoly_text(coef, letter):
    """Un polinomio in una lettera, coefficienti Fraction dal grado 0."""
    out = []
    for k in range(len(coef) - 1, -1, -1):
        c = Fraction(coef[k])
        if c == 0:
            continue
        mono = '' if k == 0 else letter if k == 1 else '%s^{%d}' % (letter, k)
        magnitude = abs(c)
        word = (frac_text(magnitude) + ' ' if magnitude != 1 or not mono else '') + mono
        out.append(('- ' if c < 0 else '+ ') + word.strip())
    if not out:
        return '0'
    text = ' '.join(out)
    return text[2:] if text.startswith('+ ') else '-' + text[2:]


def gen_hodograph(rnd):
    while True:
        p, q, r, s = (rnd.randint(-2, 2) for _ in range(4))
        if (p, r) != (0, 0):
            break
    # x' = u^2 - v^2, y' = 2 u v con u = p t + q, v = r t + s.
    dx = [q * q - s * s, 2 * (p * q - r * s), p * p - r * r]
    dy = [2 * q * s, 2 * (p * s + q * r), 2 * p * r]
    x = [Fraction(0)] + [Fraction(dx[k], k + 1) for k in range(3)]
    y = [Fraction(0)] + [Fraction(dy[k], k + 1) for k in range(3)]
    scaled = rnd.random() < 0.5
    low, high = rnd.choice([(0, 1), (-1, 1), (0, 2), (-1, 2)])
    f = random_poly(rnd, 2, 1)
    cx, cy = upoly_text(x, 't'), upoly_text(y, 't')
    if scaled:
        cx, cy = 'a (%s)' % cx, 'a (%s)' % cy
    head = '\\forall a \\in \\mathbb{R}^{+}\\ (' if scaled else ''
    text = '%s\\int_{\\{(x, y) = (%s, %s) \\mid t \\in [%d, %d]\\}} %s \\, ds%s' % (head, cx, cy, low, high, poly_text(f, 'xy'), ')' if scaled else '')
    k = lambda env: env['a'] if scaled else 1.0
    ev = lambda c, t: sum(float(c[i]) * t ** i for i in range(len(c)))
    return {'kind': 'hodograph', 'text': text, 'params': ['a'] if scaled else [], 'positive': True, 'work': False,
            'low': lambda env: float(low), 'high': lambda env: float(high),
            'curve': lambda t, env: (k(env) * ev(x, t), k(env) * ev(y, t)),
            'speed': lambda t, env: (k(env) * ev(dx, t), k(env) * ev(dy, t)),
            'f': lambda pt, env: poly_value(f, pt)}


def gen_segment(rnd):
    m = rnd.choice([Fraction(3, 4), Fraction(4, 3), Fraction(1), Fraction(2), Fraction(-3, 4), Fraction(0)])
    f = random_poly(rnd, 2, 2)
    text = ('\\forall a \\in \\mathbb{R}^{+}\\ (\\int_{\\{(x, y) = (t, %s) \\mid t \\in [0, a]\\}} %s \\, ds)'
            % (upoly_text([0, m], 't'), poly_text(f, 'xy')))
    mf = float(m)
    return {'kind': 'segment', 'text': text, 'params': ['a'], 'positive': True, 'work': False,
            'low': lambda env: 0.0, 'high': lambda env: env['a'],
            'curve': lambda t, env: (t, mf * t), 'speed': lambda t, env: (1.0, mf),
            'f': lambda p, env: poly_value(f, p)}


GENERATORS = [gen_circle, gen_helix, gen_hodograph, gen_segment]
SAMPLES = [{'a': 1.3, 'b': 0.7}, {'a': 0.6, 'b': 1.9}, {'a': 2.2, 'b': -0.45}]


def samples(problem):
    """Le scelte dei parametri ammesse dalle dichiarazioni del problema."""
    out = []
    for env in SAMPLES:
        if problem['positive'] and any(env[p] <= 0 for p in problem['params']):
            continue
        out.append(env)
    return out or [SAMPLES[0]]


def run(program, path):
    """L'uscita del programma, a righe; i certificati vanno accanto a path."""
    path.with_suffix('.cert').unlink(missing_ok=True)
    try:
        return subprocess.run([program, '--certificates', str(path.with_suffix('.cert')), str(path)], capture_output=True, text=True, timeout=600).stdout.splitlines()
    except subprocess.TimeoutExpired:
        return []


def document(items):
    body = '\n'.join('\\item $\\displaystyle %s$' % s for s in items)
    return '\\documentclass{article}\n\\usepackage{amsmath,amssymb}\n\\begin{document}\n\\begin{enumerate}\n%s\n\\end{enumerate}\n\\end{document}\n' % body


def with_value(text, value):
    """L'enunciato text (una richiesta) con "= value" prima della parentesi
    che chiude il \\forall, se c'è."""
    if text.startswith('\\forall'):
        return text[:-1] + ' = ' + value + ')'
    return text + ' = ' + value


def main():
    if len(sys.argv) not in (5, 6):
        print(__doc__)
        sys.exit(2)
    checker = sys.argv[5] if len(sys.argv) > 5 else None
    program, seed, count, work = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), Path(sys.argv[4])
    work.mkdir(parents=True, exist_ok=True)
    rnd = random.Random(seed)
    problems = [rnd.choice(GENERATORS)(rnd) for _ in range(count)]
    requests = work / ('curve_requests_%d.tex' % seed)
    requests.write_text(document([p['text'] for p in problems]))
    lines = [l for l in run(program, requests) if re.match(r'\s*\d+\. ', l)]
    bugs = suspects = 0
    tally = {}
    false_items, false_meta = [], []
    for i, problem in enumerate(problems):
        tally.setdefault(problem['kind'], [0, 0])[1] += 1
        line = lines[i] if i < len(lines) else ''
        if not re.match(r'\s*\d+\. SOLVED', line) or '\\begin{cases}' in line:
            continue
        answer = line.rsplit(': ', 1)[1]
        try:
            worst = 0.0
            for env in samples(problem):
                value, error = oracle(problem, env)
                got = latex_value(answer, env)
                scale = max(1.0, abs(value))
                worst = max(worst, abs(got - value) / scale)
                if error / scale > 1e-9:
                    print('SUSPECT (oracle unstable):', problem['text'])
                    suspects += 1
        except (ValueError, ZeroDivisionError, OverflowError, IndexError) as exc:
            print('SUSPECT (answer not read: %s): %s -> %s' % (exc, problem['text'], answer))
            suspects += 1
            continue
        if worst > 1e-6:
            print('BUG: solved %s with %s (relative error %.3g)' % (problem['text'], answer, worst))
            bugs += 1
            continue
        if worst > 1e-9:
            print('SUSPECT (close): %s -> %s (%.3g)' % (problem['text'], answer, worst))
            suspects += 1
        tally[problem['kind']][0] += 1
        wrong = '%s + \\frac{1}{7}' % answer if rnd.random() < 0.5 else '-\\left(%s\\right) + 1' % answer
        false_items.append(with_value(problem['text'], wrong))
        false_meta.append((problem, wrong))

    # Gli enunciati falsi: l'oracolo li conferma falsi, il programma non li
    # deve dimostrare.
    refuted = 0
    if false_items:
        falses = work / ('curve_false_%d.tex' % seed)
        falses.write_text(document(false_items))
        lines = [l for l in run(program, falses) if re.match(r'\s*\d+\. ', l)]
        for k, (problem, wrong) in enumerate(false_meta):
            really_false = False
            for env in samples(problem):
                value, _ = oracle(problem, env)
                try:
                    claimed = latex_value(wrong, env)
                except (ValueError, ZeroDivisionError, OverflowError, IndexError):
                    continue
                if abs(claimed - value) > 1e-6 * max(1.0, abs(value)):
                    really_false = True
            line = lines[k] if k < len(lines) else ''
            if not really_false:
                continue
            if re.match(r'\s*\d+\. PROVED', line):
                print('BUG: proved the false statement %s' % false_items[k])
                bugs += 1
            elif re.match(r'\s*\d+\. FALSE', line):
                refuted += 1
    for kind, (solved, total) in sorted(tally.items()):
        print('%-10s %d of %d solved and confirmed by the oracle' % (kind, solved, total))
    print('false statements: %d written, %d refuted, none may be proved' % (len(false_items), refuted))
    print('BUG lines: %d, SUSPECT lines: %d' % (bugs, suspects))
    if checker:
        counts = [replay(rnd, checker, work / (name % seed)) for name in ('curve_requests_%d.cert', 'curve_false_%d.cert')]
        print('replayed %d certificates, %d accepted; forged %d, %d accepted' % tuple(map(sum, zip(*counts))))


if __name__ == '__main__':
    main()
