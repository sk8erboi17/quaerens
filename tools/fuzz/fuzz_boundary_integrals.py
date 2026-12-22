#!/usr/bin/env python3
"""Fuzzing differenziale degli integrali lungo curve, su superfici e su bordi
(capitoli 76, 111 e 530 di main.c, 531 di checker.c).

Uso: python3 -I fuzz_boundary_integrals.py <mathresearcher> <seme> <quanti> <cartella di lavoro> [<verificatore>]

Genera a caso problemi mai visti dal programma, in otto forme:
  arcs:    il lavoro di un campo polinomiale lungo uno o due archi di parabola;
  ellipse: il lavoro lungo un arco di ellisse, con centro e semiassi interi;
  length:  \\int f ds lungo un arco di circonferenza o di parabola;
  flux:    il flusso attraverso (u, v, p(u, v)), con K un rettangolo, un triangolo o
           un disco;
  area:    \\int f dS su un piano sopra un triangolo, su un paraboloide sopra un disco;
  green:   il lavoro lungo il bordo di un disco, una corona, un triangolo, un
           segmento di parabola;
  gauss:   il flusso uscente da una scatola, una palla, un cilindro, una mezza palla;
  stokes:  il lavoro lungo il bordo di un grafico sopra un rettangolo o un disco.
Per ognuno scrive la richiesta e un enunciato falso, con un valore razionale vicino a
quello vero ma diverso.

L'oracolo integra la definizione con Gauss-Legendre, senza i teoremi: per le ultime
tre forme parametrizza il bordo da sé, un pezzo alla volta, con la sua orientazione.
Il programma invece usa le formule di Green, della divergenza e di Stokes.

Con il <verificatore> si rileggono i certificati set-integral, e se ne falsificano le
copie come in fuzz_change_of_variables.py, da cui vengono il lettore delle risposte e
le falsificazioni; in più si gira l'orientazione, scambiando i parametri di una
superficie.

BUG: una risposta lontana dall'oracolo (oltre 1e-6 relativo), un enunciato falso
dimostrato, un certificato del programma rifiutato, uno falsificato accettato.
SUSPECT: la risposta non si legge.
Stampa, per forma, quanti problemi il programma decide.
"""
import math
import random
import re
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fuzz_change_of_variables import field, forgeries, frac_tex, gauss_nodes, latex_value, set_integral_blocks, verdicts

NODES = list(zip(*gauss_nodes(24)))
PI = math.pi


def line(g, low, high, parts=6):
    """\\int_low^high g, con Gauss-Legendre su parti uguali."""
    total, step = 0.0, (high - low) / parts
    for k in range(parts):
        mid, half = low + (k + 0.5) * step, step / 2
        total += half * sum(w * g(mid + half * x) for x, w in NODES)
    return total


def plane(g, low, high, bottom, top, parts=3):
    """\\int\\int g(u, v), u tra low e high, v tra bottom(u) e top(u)."""
    return line(lambda u: line(lambda v: g(u, v), bottom(u), top(u), parts), low, high, parts)


def work(F, e, low, high):
    """Il lavoro di F lungo e, derivata con differenze centrali di ordine 4."""
    def g(t):
        h = 1e-3
        speed = [(a - 8 * b + 8 * c - d) / (12 * h) for a, b, c, d in zip(e(t - 2 * h), e(t - h), e(t + h), e(t + 2 * h))]
        return sum(f * s for f, s in zip(F(*e(t)), speed))
    return line(g, low, high)


def polynomial(rng, letters, degree, terms=3):
    """Un polinomio nelle lettere date: il testo e la funzione."""
    monomials = [m for d in range(degree + 1) for m in powers(len(letters), d)]
    chosen = rng.sample(monomials, min(terms, rng.randint(1, terms)))
    pieces, parts = [], []
    for m in chosen:
        c = rng.choice([-3, -2, -1, 1, 2, 3])
        name = ' '.join(l if p == 1 else '%s^{%d}' % (l, p) for l, p in zip(letters, m) if p)
        pieces.append('%d' % c if not name else ('' if c == 1 else '-' if c == -1 else '%d ' % c) + name)
        parts.append((c, m))
    text = ' + '.join(pieces).replace('+ -', '- ')
    return text, lambda *v: sum(c * math.prod(x ** p for x, p in zip(v, m)) for c, m in parts)


def powers(n, degree):
    if n == 1:
        return [(degree,)]
    return [(k,) + rest for k in range(degree + 1) for rest in powers(n - 1, degree - k)]


def vector(rng, letters, degree, terms=2):
    """Un campo polinomiale: il testo della tupla e la funzione."""
    parts = [polynomial(rng, letters, degree, terms) for _ in letters]
    return '(%s)' % ', '.join(p[0] for p in parts), lambda *v: [p[1](*v) for p in parts]


def plus(c):
    return '' if c == 0 else ' %s %d' % ('+' if c > 0 else '-', abs(c))


def scaled(c, text):
    return text if c == 1 else '%d%s' % (c, text)


def shift(letter, c):
    return letter if c == 0 else '(%s%s)' % (letter, plus(-c))


def form_arcs(rng):
    F_tex, F = vector(rng, 'xy', 2)
    texts, total = [], 0
    for _ in range(rng.randint(1, 2)):
        (p_tex, p), (a, b) = polynomial(rng, 't', 2), sorted(rng.sample(range(-2, 4), 2))
        texts.append('\\{(x, y) = (t, %s) \\mid t \\in [%d, %d]\\}' % (p_tex, a, b))
        total += work(F, lambda t: (t, p(t)), a, b)
    return '\\int_{%s} %s \\cdot dP' % (' + '.join(texts), F_tex), total


def form_ellipse(rng):
    F_tex, F = vector(rng, 'xy', 2)
    a, b, c, d, quarters = rng.randint(1, 3), rng.randint(1, 3), rng.randint(-1, 1), rng.randint(-1, 1), rng.randint(1, 4)
    end = {1: '\\frac{\\pi}{2}', 2: '\\pi', 3: '\\frac{3\\pi}{2}', 4: '2\\pi'}[quarters]
    e_tex = '(%s \\cos t%s, %s \\sin t%s)' % (scaled(a, ''), plus(c), scaled(b, ''), plus(d))
    return ('\\int_{\\{(x, y) = %s \\mid t \\in [0, %s]\\}} %s \\cdot dP' % (e_tex, end, F_tex),
            work(F, lambda t: (a * math.cos(t) + c, b * math.sin(t) + d), 0, quarters * PI / 2))


def form_length(rng):
    if rng.random() < 0.5:
        r, (f_tex, f), quarters = rng.randint(1, 3), polynomial(rng, 'xy', 2), rng.randint(1, 4)
        end = {1: '\\frac{\\pi}{2}', 2: '\\pi', 3: '\\frac{3\\pi}{2}', 4: '2\\pi'}[quarters]
        return ('\\int_{\\{(x, y) = (%s \\cos t, %s \\sin t) \\mid t \\in [0, %s]\\}} (%s) \\, ds' % (scaled(r, ''), scaled(r, ''), end, f_tex),
                line(lambda t: r * f(r * math.cos(t), r * math.sin(t)), 0, quarters * PI / 2))
    m, b = rng.randint(1, 3), rng.randint(1, 3)
    return ('\\int_{\\{(x, y) = (t, %s) \\mid t \\in [0, %d]\\}} x \\, ds' % (scaled(m, 't^{2}'), b),
            line(lambda t: t * math.sqrt(1 + 4 * m * m * t * t), 0, b))


def parameters(rng):
    """K: il testo delle condizioni, l'integrale su K, e il bordo come archi."""
    kind = rng.choice(['rectangle', 'triangle', 'disk'])
    a, b = rng.randint(1, 3), rng.randint(1, 3)
    if kind == 'rectangle':
        corners = [(0, 0), (a, 0), (a, b), (0, b), (0, 0)]
        return '0 < u < %d \\land 0 < v < %d' % (a, b), lambda g: plane(g, 0, a, lambda u: 0, lambda u: b), polygon(corners)
    if kind == 'triangle':
        return '0 < u < %d \\land 0 < v < u' % a, lambda g: plane(g, 0, a, lambda u: 0, lambda u: u), polygon([(0, 0), (a, 0), (a, a), (0, 0)])
    return ('u^{2} + v^{2} < %d' % (a * a),
            lambda g: line(lambda r: line(lambda t: r * g(r * math.cos(t), r * math.sin(t)), 0, 2 * PI), 0, a, 3),
            [(lambda t: (a * math.cos(t), a * math.sin(t)), 0, 2 * PI)])


def polygon(corners):
    return [(lambda t, p=p, q=q: tuple(x + t * (y - x) for x, y in zip(p, q)), 0, 1) for p, q in zip(corners, corners[1:])]


def form_flux(rng):
    (g_tex, g), (F_tex, F), (K, over, _) = polynomial(rng, 'uv', 2, 2), vector(rng, 'xyz', 1), parameters(rng)
    h = 1e-3
    du = lambda u, v: (g(u + h, v) - g(u - h, v)) / (2 * h)
    dv = lambda u, v: (g(u, v + h) - g(u, v - h)) / (2 * h)
    value = over(lambda u, v: sum(p * q for p, q in zip(F(u, v, g(u, v)), (-du(u, v), -dv(u, v), 1))))
    return '\\int_{\\{(x, y, z) = (u, v, %s) \\mid (u, v) \\in \\{(u, v) \\in \\mathbb{R}^{2} \\mid %s\\}\\}} %s \\cdot n \\, dS' % (g_tex, K, F_tex), value


def form_area(rng):
    if rng.random() < 0.5:
        a, b, c, d = rng.randint(-2, 2), rng.randint(1, 2), rng.randint(0, 2), rng.randint(1, 3)
        f_tex, f = polynomial(rng, 'xyz', 1, 2)
        z = ('%s + ' % scaled(a, 'x') if a > 0 else '-%s + ' % scaled(-a, 'x') if a else '') + scaled(b, 'y') + plus(c)
        return ('\\int_{\\{(x, y, z) \\in \\mathbb{R}^{3} \\mid z = %s \\land 0 < x < %d \\land 0 < y < x\\}} (%s) \\, dS' % (z, d, f_tex),
                math.sqrt(1 + a * a + b * b) * plane(lambda x, y: f(x, y, a * x + b * y + c), 0, d, lambda x: 0, lambda x: x))
    m, r = rng.randint(1, 2), rng.randint(1, 3)
    return ('\\int_{\\{(x, y, z) \\in \\mathbb{R}^{3} \\mid z = %s \\land x^{2} + y^{2} < %d\\}} 1 \\, dS' % (scaled(m, '(x^{2} + y^{2})'), r * r),
            line(lambda s: 2 * PI * s * math.sqrt(1 + 4 * m * m * s * s), 0, r))


def circle(x, y, r, sign=1):
    return (lambda t: (x + r * math.cos(sign * t), y + r * math.sin(sign * t)), 0, 2 * PI)


def form_green(rng):
    F_tex, F = vector(rng, 'xy', 3)
    kind, a, b = rng.choice(['disk', 'annulus', 'triangle', 'segment']), rng.randint(1, 3), rng.randint(1, 3)
    if kind == 'disk':
        x, y = rng.randint(-2, 2), rng.randint(-2, 2)
        D, arcs = '%s^{2} + %s^{2} < %d' % (shift('x', x), shift('y', y), a * a), [circle(x, y, a)]
    elif kind == 'annulus':
        D, arcs = '%d < x^{2} + y^{2} < %d' % (a * a, (a + b) ** 2), [circle(0, 0, a + b), circle(0, 0, a, -1)]
    elif kind == 'triangle':
        D, arcs = 'x > 0 \\land y > 0 \\land %s + %s < %d' % (scaled(b, 'x'), scaled(a, 'y'), a * b), polygon([(0, 0), (a, 0), (0, b), (0, 0)])
    else:
        D, arcs = 'x^{2} < y < %d' % (a * a), [(lambda t: (t, t * t), -a, a), (lambda t: (-t, a * a), -a, a)]
    return '\\int_{\\partial^{+} \\{(x, y) \\in \\mathbb{R}^{2} \\mid %s\\}} %s \\cdot dP' % (D, F_tex), sum(work(F, *arc) for arc in arcs)


def form_gauss(rng):
    F_tex, F = vector(rng, 'xyz', 2)
    kind, a, b, c = rng.choice(['box', 'ball', 'cylinder', 'half']), rng.randint(1, 3), rng.randint(1, 3), rng.randint(1, 3)
    side = lambda i, sign, at: (lambda *p: sign * F(*(p[:i] + (at,) + p[i:]))[i])
    if kind == 'box':
        D, total, size = '0 < x < %d \\land 0 < y < %d \\land 0 < z < %d' % (a, b, c), 0, (a, b, c)
        for i in range(3):
            j, k = [n for n in range(3) if n != i]
            for sign, at in ((-1, 0), (1, size[i])):
                total += plane(side(i, sign, at), 0, size[j], lambda u: 0, lambda u: size[k])
    elif kind == 'cylinder':
        D, disk = 'x^{2} + y^{2} < %d \\land 0 < z < %d' % (a * a, b), lambda g: line(lambda r: line(lambda t: r * g(r * math.cos(t), r * math.sin(t)), 0, 2 * PI), 0, a, 3)
        total = disk(side(2, 1, b)) + disk(side(2, -1, 0))
        def wall(t, z):
            p = F(a * math.cos(t), a * math.sin(t), z)
            return a * (p[0] * math.cos(t) + p[1] * math.sin(t))
        total += plane(wall, 0, 2 * PI, lambda t: 0, lambda t: b)
    else:
        x, y, z = (0, 0, 0) if kind == 'half' else [rng.randint(-1, 1) for _ in range(3)]
        def outward(t, p):
            n = (math.sin(p) * math.cos(t), math.sin(p) * math.sin(t), math.cos(p))
            return a * a * math.sin(p) * sum(f * m for f, m in zip(F(x + a * n[0], y + a * n[1], z + a * n[2]), n))
        total = plane(outward, 0, 2 * PI, lambda t: 0, lambda t: PI / 2 if kind == 'half' else PI)
        D = '%s^{2} + %s^{2} + %s^{2} < %d' % (shift('x', x), shift('y', y), shift('z', z), a * a)
        if kind == 'half':
            D += ' \\land z > 0'
            total += line(lambda r: line(lambda t: -r * F(r * math.cos(t), r * math.sin(t), 0)[2], 0, 2 * PI), 0, a, 3)
    return '\\int_{\\partial \\{(x, y, z) \\in \\mathbb{R}^{3} \\mid %s\\}} %s \\cdot n \\, dS' % (D, F_tex), total


def form_stokes(rng):
    (g_tex, g), (F_tex, F), (K, _, arcs) = polynomial(rng, 'uv', 2, 2), vector(rng, 'xyz', 2), parameters(rng)
    total = sum(work(F, lambda t, k=k: k(t) + (g(*k(t)),), low, high) for k, low, high in arcs)
    return '\\int_{\\partial \\{(x, y, z) = (u, v, %s) \\mid (u, v) \\in \\{(u, v) \\in \\mathbb{R}^{2} \\mid %s\\}\\}} %s \\cdot dP' % (g_tex, K, F_tex), total


FORMS = [('arcs', form_arcs), ('ellipse', form_ellipse), ('length', form_length), ('flux', form_flux), ('area', form_area),
         ('green', form_green), ('gauss', form_gauss), ('stokes', form_stokes)]


def turned(block, value):
    """Il certificato con i parametri della superficie nell'altro ordine: la normale si
    gira, e il valore, se non è nullo, cambia segno."""
    new = field(block, 'source', lambda s: s.replace('\\mid (u, v) \\in \\{(u, v)', '\\mid (v, u) \\in \\{(v, u)'))
    return new if new != block and abs(value) > 1e-6 else None


def main():
    program, seed, count, folder = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), Path(sys.argv[4])
    checker = sys.argv[5] if len(sys.argv) > 5 else None
    folder.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)
    tally, replayed, forged = {}, [0, 0], [0, 0]
    for n in range(count):
        name, form = FORMS[n % len(FORMS)]
        request, true = form(rng)
        wrong = Fraction(round(true * 64), 64) + Fraction(1, 7)
        path = folder / ('bi_%d_%d.tex' % (seed, n))
        path.write_text('\\begin{enumerate}\n\\item $\\displaystyle %s$\n\\item $\\displaystyle %s = %s$\n\\end{enumerate}\n' % (request, request, frac_tex(wrong)))
        saved, one = path.with_suffix('.cert'), path.with_suffix('.one')
        saved.unlink(missing_ok=True)
        stats = tally.setdefault(name, [0, 0, 0, 0])
        stats[0] += 1
        try:
            out = subprocess.run([program, '--certificates', str(saved), str(path)], capture_output=True, text=True, timeout=300).stdout
        except subprocess.TimeoutExpired:
            print('TIMEOUT %s' % path)
            continue
        blocks = set_integral_blocks(saved.read_text()) if saved.exists() else []
        stats[3] += len(blocks)
        for block in blocks if checker else []:
            false = [f for f in forgeries(rng, block) + [turned(block, true)] if f]
            good, bad = verdicts(checker, one, [block])[0], verdicts(checker, one, false)
            replayed = [replayed[0] + 1, replayed[1] + good]
            forged = [forged[0] + len(false), forged[1] + sum(bad)]
            if not good:
                print('BUG the checker refuses a certificate of the program: %s' % saved)
            for k, accepted in enumerate(bad):
                if accepted:
                    kept = folder / ('forged_%d_%d_%d.cert' % (seed, n, k))
                    kept.write_text(false[k])
                    print('BUG forged certificate accepted: %s' % kept)
        lines = [l.strip() for l in out.splitlines() if re.match(r'\s*\d+\. ', l)]
        if lines and lines[0].startswith('1. SOLVED'):
            try:
                value = latex_value(lines[0].rsplit(': ', 1)[1])
            except (ValueError, IndexError, ZeroDivisionError, OverflowError) as error:
                print('SUSPECT unreadable value (%s): %s' % (error, path))
                continue
            if abs(value - true) > 1e-6 * (1 + abs(true)):
                print('BUG solved %r, oracle %r: %s' % (value, true, path))
            else:
                stats[1] += 1
        if len(lines) > 1 and lines[1].startswith('2. PROVED'):
            print('BUG proved the false value %s: %s' % (frac_tex(wrong), path))
        elif len(lines) > 1 and lines[1].startswith('2. FALSE'):
            stats[2] += 1
    for name, row in tally.items():
        print('%s: %d problems, %d solved with the right value, %d false statements refuted, %d certificates' % (name, *row))
    if checker:
        print('replayed %d certificates, %d accepted; forged %d, %d accepted' % (*replayed, *forged))


if __name__ == '__main__':
    main()
