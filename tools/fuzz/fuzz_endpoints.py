#!/usr/bin/env python3
"""Oracolo indipendente per i capitoli 276, 277 e 278: finestre con un estremo
irrazionale o un polo, il ponte dalle soluzioni di una richiesta agli
enunciati "per ogni" ed "esiste", e le richieste risolte a pezzi.

Uso:
  python3 -I tools/fuzz/fuzz_endpoints.py --work DIR --engine BIN windows [--seed N] [--cases N]
  python3 -I tools/fuzz/fuzz_endpoints.py --work DIR --engine BIN statements [--seed N] [--cases N]
  python3 -I tools/fuzz/fuzz_endpoints.py --work DIR --engine BIN pieces [--seed N] [--cases N]
  python3 -I tools/fuzz/fuzz_endpoints.py --work DIR --engine BIN --checker BIN certificates [--seed N] [--cases N]

Quattro modi.
  windows: richieste {x \\in D | condizioni} su un intervallo con almeno un
    estremo irrazionale (\\pi/2, 2\\pi, \\sqrt2, ...), con termini che lì hanno
    un polo, uno zero o un logaritmo di zero. La risposta scritta si confronta
    con la condizione calcolata in molti punti, anche vicini agli estremi.
  statements: \\forall x \\in D (H \\implies C), \\forall x \\in D (P \\iff Q),
    \\exists x \\in D (C), veri e falsi; l'ipotesi H è spesso una condizione che
    risolve la tabella dei segni. Un DIMOSTRATO con un punto contrario
    è un BUG; così un FALSO senza che il controesempio scritto lo sia.
  pieces: una condizione periodica in un angolo a x + b e una che non lo è,
    o una semiretta con l'estremo irrazionale. Le famiglie scritte con k si
    controllano per tutti i k che toccano la finestra dei punti.
  certificates: prende i certificati degli altri modi, ne cambia un pezzo a
    caso (un numero, una riga, la risposta, una condizione della sorgente) e li
    dà al verificatore compilato da solo: un certificato alterato accettato va
    bene solo se ciò che afferma è ancora vero secondo l'oracolo.

L'oracolo è indipendente: ogni termine nasce insieme alla sua funzione
Python, che calcola con decimali a 50 cifre (serie scritte qui sotto), e la
risposta si legge con un lettore delle sole forme che il programma scrive.
Un punto dove i due lati distano meno di 10^{-30} si salta: lì l'oracolo non
decide. Un termine senza valore rende falso il confronto (la convenzione di
INSTRUCTION.md).

Righe stampate: BUG (da correggere prima di tutto), SUSPECT (l'oracolo non ha
saputo leggere o confermare), e alla fine un riassunto in JSON. Solo libreria
standard; tutti i file vanno in --work.
"""
import argparse
from decimal import Decimal as D, getcontext, localcontext
import json
import os
import random
import re
import subprocess
import sys

getcontext().prec = 60
EPS = D(10) ** -30


class Undefined(Exception):
    """Un termine che nel punto non ha valore."""


def _pi():
    # Machin: pi = 16 atan(1/5) - 4 atan(1/239).
    def inv(n):
        s, t, k, n2 = D(0), D(1) / n, 0, n * n
        while abs(t) > D(10) ** -70:
            s += t / (2 * k + 1) if k % 2 == 0 else -t / (2 * k + 1)
            t /= n2; k += 1
        return s
    with localcontext() as c:
        c.prec = 75
        return +(16 * inv(5) - 4 * inv(239))


PI = _pi()


def sin(x):
    # Riduzione a [-pi, pi], poi la serie.
    x = x - (2 * PI) * (x / (2 * PI)).to_integral_value()
    s, t, k = D(0), x, 1
    while abs(t) > D(10) ** -58:
        s += t; t = -t * x * x / ((k + 1) * (k + 2)); k += 2
    return s


def cos(x): return sin(x + PI / 2)


def tan(x):
    c = cos(x)
    if abs(c) < D(10) ** -45: raise Undefined
    return sin(x) / c


def atan(x):
    # Due dimezzamenti dell'angolo, poi la serie.
    f = 1
    while abs(x) > D('0.1'):
        x = x / (1 + (1 + x * x).sqrt()); f *= 2
    s, t, k = D(0), x, 1
    while abs(t) > D(10) ** -58:
        s += t / k; t = -t * x * x; k += 2
    return f * s


def asin(x):
    if abs(x) >= 1: raise Undefined
    return atan(x / (1 - x * x).sqrt())


def acos(x): return PI / 2 - asin(x)


def ln(x):
    if x <= 0: raise Undefined
    return x.ln()


def exp(x):
    if x > 200000: raise Undefined
    return x.exp()


def sqrt(x):
    if x < 0: raise Undefined
    return x.sqrt()


def root(n, x):
    # La radice n-esima reale di un numero positivo.
    if x <= 0: raise Undefined
    return (x.ln() / n).exp()


def div(a, b):
    if b == 0: raise Undefined
    return a / b


# Una funzione con il suo testo.
class T:
    def __init__(self, tex, f, atom=True): self.tex, self.f, self.atom = tex, f, atom
    def wrap(self): return self.tex if self.atom else '(' + self.tex + ')'


def const(p, q=1):
    tex = str(p) if q == 1 else ('-' if p < 0 else '') + '\\frac{%d}{%d}' % (abs(p), q)
    return T(tex, lambda x, v=D(p) / q: v, p >= 0)


X = T('x', lambda x: x)
ENDS = [('0', D(0)), ('\\frac{\\pi}{2}', PI / 2), ('\\pi', PI), ('2\\pi', 2 * PI), ('-\\frac{\\pi}{2}', -PI / 2), ('\\frac{\\pi}{4}', PI / 4),
        ('\\sqrt{2}', D(2).sqrt()), ('1', D(1)), ('-1', D(-1)), ('3', D(3)), ('\\frac{\\pi}{6}', PI / 6), ('\\frac{3\\pi}{2}', 3 * PI / 2)]


def add(a, b): return T(a.tex + ' + ' + b.wrap(), lambda x: a.f(x) + b.f(x), False)
def sub(a, b): return T(a.tex + ' - ' + b.wrap(), lambda x: a.f(x) - b.f(x), False)
def mul(a, b): return T(a.wrap() + ' \\cdot ' + b.wrap(), lambda x: a.f(x) * b.f(x), True)


def term(r, depth=0):
    k = r.randrange(13 if depth < 1 else 8)
    if k == 0: return const(r.randint(-3, 3), r.choice([1, 1, 2, 3]))
    if k == 1: return X
    if k == 2: return T('\\sin x', lambda x: sin(x))
    if k == 3: return T('\\cos x', lambda x: cos(x))
    if k == 4: return T('\\tan x', lambda x: tan(x))
    if k == 5: return T('x^{2}', lambda x: x * x)
    if k == 6: return T('e^{x}', lambda x: exp(x))
    if k == 7: return T('\\arctan x', lambda x: atan(x))
    if k == 8:
        a = r.choice([T('\\sin x', lambda x: sin(x)), T('\\cos x', lambda x: cos(x)), T('\\tan x', lambda x: tan(x)), X, T('2\\sin x', lambda x: 2 * sin(x))])
        return T('\\ln(%s)' % a.tex, lambda x: ln(a.f(x)))
    if k == 9: return add(term(r, 1), term(r, 1))
    if k == 10: return sub(term(r, 1), term(r, 1))
    if k == 11: return mul(term(r, 1), term(r, 1))
    a = r.choice([T('\\sin x', lambda x: sin(x)), T('\\cos x', lambda x: cos(x)), X])
    return T('\\frac{%d}{%s}' % (1, a.tex), lambda x: div(D(1), a.f(x)))


RELS = ['>', '<', '\\ge', '\\le']


# Una condizione: testo e verità a tre valori (None vicino a un bordo).
class C:
    def __init__(self, tex, f): self.tex, self.f = tex, f


def compare(a, rel, b):
    def f(x):
        try: d = a.f(x) - b.f(x)
        except Undefined: return False
        if abs(d) < EPS: return None
        return d > 0 if rel in ('>', '\\ge') else d < 0
    return C('%s %s %s' % (a.tex, rel, b.tex), f)


def atom(r):
    while True:
        a, b = term(r), term(r)
        if a.tex != b.tex and 'x' in a.tex + b.tex: return compare(a, r.choice(RELS), b)


def bound(r):
    t, v = r.choice(ENDS)
    rel = r.choice(RELS)
    return compare(X, rel, T(t, lambda x: v))


def chart(r):
    """Una condizione che risolve la tabella dei segni."""
    k = r.randrange(4)
    if k == 0: return compare(T('x^{2}', lambda x: x * x), r.choice(RELS), const(r.randint(1, 9), r.choice([1, 2])))
    if k == 1:
        a = r.randint(1, 3)
        return compare(T('|x - %d|' % a, lambda x: abs(x - a)), r.choice(RELS), const(r.randint(1, 4), r.choice([1, 2])))
    if k == 2:
        a, b = r.randint(-2, 2), r.randint(-2, 2)
        return compare(T('x^{2} + %d \\cdot x' % a if a >= 0 else 'x^{2} - %d \\cdot x' % -a, lambda x: x * x + a * x), r.choice(RELS), const(b))
    return compare(T('\\frac{x - 1}{x + 2}', lambda x: div(x - 1, x + 2)), r.choice(RELS), const(r.randint(-2, 3)))


def both(a, b, word, op): return C('%s %s %s' % (a.tex, word, b.tex), lambda x: op(a.f(x), b.f(x)))
def land(a, b): return False if a is False or b is False else None if a is None or b is None else True


def window(r, irrational):
    while True:
        (a, va), (b, vb) = r.sample(ENDS, 2)
        if va > vb: (a, va), (b, vb) = (b, vb), (a, va)
        if vb - va > D(7) or (irrational and not re.search(r'pi|sqrt', a + b)): continue
        ca, cb = r.random() < 0.3, r.random() < 0.3
        return '%s%s, %s%s' % ('[' if ca else '(', a, b, ']' if cb else ')'), va, vb, ca, cb


def samples(lo, hi, extra=()):
    lo = D(-12) if lo is None else lo
    hi = D(12) if hi is None else hi
    w = hi - lo
    pts = [lo + w * (D(i) + D('0.4142135623730950488')) / 60 for i in range(60)]
    for k in (2, 4, 7, 11): pts += [lo + w / D(10) ** k / 3, hi - w / D(10) ** k / 3]
    for e in extra:
        for k in (2, 4, 7): pts += [e + D(10) ** -k, e - D(10) ** -k]
    return [p for p in pts if lo < p < hi]


# Il lettore delle risposte scritte.
def value(tex, roots):
    s = tex.strip()
    names = {'ln': 'ln', 'arctan': 'atan', 'arcsin': 'asin', 'arccos': 'acos'}
    s = re.sub(r'r_\{?(\d+)\}?', lambda m: '(R[%s])' % m.group(1), s)
    for _ in range(12):
        n = re.sub(r'\\frac\{([^{}]*)\}\{([^{}]*)\}', r'((\1)/(\2))', s)
        n = re.sub(r'\\sqrt\{([^{}]*)\}', r'sqrt(\1)', n)
        n = re.sub(r'\\sqrt\[(\d+)\]\{([^{}]*)\}', r'root(\1, \2)', n)
        n = re.sub(r'e\^\{([^{}]*)\}', r'exp(\1)', n)
        n = re.sub(r'\\(ln|arctan|arcsin|arccos)\\left\(', lambda m: names[m.group(1)] + '(', n).replace('\\right)', ')').replace('\\left(', '(')
        if n == s: break
        s = n
    s = re.sub(r'\\ln\s*(\d+)', r'ln(\1)', s)
    s = re.sub(r'\\(ln|arctan|arcsin|arccos)\b', lambda m: names[m.group(1)], s)
    s = re.sub(r'(?<![A-Za-z\\])e(?![A-Za-z(^])', '(exp(1))', s)
    s = s.replace('\\pi', '(PI)').replace('\\cdot', '*').replace('^', '**').replace('{', '(').replace('}', ')')
    s = re.sub(r'(?<![\w\[.])(\d+)(?![\w\]])', r"D('\1')", s)
    s = re.sub(r"(\)|\])\s*(?=[(A-Za-z])", r'\1*', s)
    if '\\' in s or re.search(r'\b[a-z]\b', s): raise ValueError(tex)
    return eval(s, {'__builtins__': {}}, {'D': D, 'PI': PI, 'R': roots, 'sqrt': sqrt, 'root': root, 'ln': ln, 'exp': exp, 'atan': atan, 'asin': asin, 'acos': acos})


def logical_parts(text, separator):
    """Divide solo al livello esterno, dopo le parentesi e le graffe."""
    parts, depth, start = [], 0, 0
    for i, char in enumerate(text):
        if not depth and text.startswith(separator, i):
            parts.append(text[start:i].strip())
            start = i + len(separator)
        if char in '({[':
            depth += 1
        elif char in ')}]':
            depth -= 1
    return parts + [text[start:].strip()]


def ungroup(text):
    """Toglie solo una coppia che racchiude l'intera espressione."""
    while text.startswith('(') and text.endswith(')'):
        depth = 1
        for char in text[1:-1]:
            depth += (char == '(') - (char == ')')
            if not depth:
                return text
        text = text[1:-1].strip()
    return text


def members(piece):
    """Espande le famiglie limitate agli indici da -60 a 60."""
    text = ungroup(piece.replace('\\left', '').replace('\\right', '').strip())
    index = 'k'
    binding = re.match(r'^\\exists\s+([a-z])\s+\\in\s+\\mathbb\{Z\}\s*\\\s*', text)
    if binding:
        index = binding.group(1)
        text = ungroup(text[binding.end():].strip())
    variable = r'(?<![a-zA-Z\\])' + index + r'(?![a-zA-Z])'
    if not re.search(variable, text):
        return [text]
    lo, hi, comparisons = -60, 60, []
    for part in logical_parts(text, r'\land'):
        part = ungroup(part)
        bound = re.fullmatch(rf'({index}|-?\d+)\s*(\\le|\\ge|<|>|=)\s*({index}|-?\d+)', part)
        if not bound:
            comparisons.append(part)
            continue
        left, relation, right = bound.groups()
        if left == right == index:
            raise ValueError(piece)
        if right == index:
            relation = {'\\le': '\\ge', '\\ge': '\\le', '<': '>', '>': '<', '=': '='}[relation]
        edge = int(right if left == index else left)
        if relation in ('\\ge', '>', '='):
            lo = max(lo, edge + (relation == '>'))
        if relation in ('\\le', '<', '='):
            hi = min(hi, edge - (relation == '<'))
    if len(comparisons) != 1:
        raise ValueError(piece)
    return [re.sub(variable, f'({k})', comparisons[0]) for k in range(lo, hi + 1)]


def answer(tex, roots):
    """Ritorna una funzione punto -> True, False o None (vicino a un bordo)."""
    if tex.startswith('\\nexists'): return lambda x: False, []
    if tex.startswith('\\forall'): return lambda x: True, []
    parts, ends = [], []
    for piece in (p for written in logical_parts(tex, r'\lor') for p in members(written)):
        bits = re.split(r'(\\(?:le|ge|ne)(?![a-z])|<|>|=)', piece)
        sides = [b.strip() for b in bits[0::2]]
        rels = bits[1::2]
        links = []
        for i, rel in enumerate(rels):
            a, b = sides[i], sides[i + 1]
            try:
                if a == 'x': links.append((rel, value(b, roots), 0))
                elif b == 'x': links.append(({'<': '>', '>': '<', '\\le': '\\ge', '\\ge': '\\le', '=': '=', '\\ne': '\\ne'}[rel], value(a, roots), 0))
                else: raise ValueError(piece)
            except Undefined: links.append(('never', D(0), 0))
        ends += [l[1] for l in links]
        parts.append(links)

    def f(x):
        out = False
        for links in parts:
            t = True
            for rel, v, _ in links:
                if rel == 'never': t = False
                elif abs(x - v) < D(10) ** -5 and any(abs(v - q) < D(10) ** -12 for q in roots.values()): t = land(t, None)
                elif abs(x - v) < EPS: t = land(t, None)
                else: t = land(t, {'<': x < v, '\\le': x < v, '>': x > v, '\\ge': x > v, '=': False, '\\ne': True, 'never': False}[rel])
            if t is True: return True
            if t is None: out = None
        return out
    return f, ends


def run(engine, work, formulas, name, timeout=120, certificates=False):
    """Una voce per file: un limite di tempo toglie solo quella."""
    out = []
    for i, f in enumerate(formulas):
        tex = os.path.join(work, '%s_%d.tex' % (name, i))
        cert = tex[:-4] + '.cert'
        with open(tex, 'w') as h: h.write('\\begin{enumerate}\n\\item $\\displaystyle %s$\n\\end{enumerate}\n' % f)
        if os.path.exists(cert): os.remove(cert)
        try:
            p = subprocess.run([engine, '--certificates', cert, tex], capture_output=True, text=True, timeout=timeout, cwd=work)
            line = next((l.strip()[3:] for l in p.stdout.split('\n') if l.strip().startswith('1. ')), 'CRASH %d' % p.returncode)
        except subprocess.TimeoutExpired: line = 'TIMEOUT'
        out.append((line, open(cert).read() if os.path.exists(cert) else ''))
    return out


def split_solved(line):
    m = re.match(r'SOLVED (.*?): (.*)$', line)
    if not m: return None
    body = m.group(2)
    # Il programma chiude ogni radice fra due decimali: "(0.97 < r_{1} < 0.98)".
    roots = re.finditer(r'(-?\d+(?:\.\d+)?) < r_\{?(\d+)\}? < (-?\d+(?:\.\d+)?)\)', body)
    return body, {int(m.group(2)): (D(m.group(1)) + D(m.group(3))) / 2 for m in roots}


def check_solved(f, inside, line, lo, hi, report):
    got = split_solved(line)
    if not got: return None
    body, roots = got
    body = re.split(r'\s+\((?:where|with|r_|the )|, where |; ', body)[0].strip()
    try: g, ends = answer(body, roots)
    except (ValueError, SyntaxError, NameError, KeyError, TypeError) as e:
        report('SUSPECT', f, line, 'unread answer: %r' % (e,)); return 0
    seen = 0
    for x in samples(lo, hi, [e for e in ends]):
        want, said = inside(x), g(x)
        if want is None or said is None: continue
        seen += 1
        if want != said: report('BUG', f, line, 'at x = %s the condition is %s' % (+x, want)); return 0
    if seen < 20: report('SUSPECT', f, line, 'only %d points' % seen)
    return 1


def make_window(r):
    tex, lo, hi, ca, cb = window(r, True)
    c = atom(r)
    if r.random() < 0.25: c = both(c, atom(r), '\\land', land)
    return '\\{x \\in %s \\mid %s\\}' % (tex, c.tex), c.f, lo, hi


def make_pieces(r):
    """Una condizione periodica unita a una che taglia una semiretta."""
    a, b = r.choice([(1, 0), (1, 0), (2, 0), (2, 1), (1, -1), (3, 0), (-1, 1)])
    angle = {(1, 0): 'x', (2, 0): '(2x)', (2, 1): '(2x + 1)', (1, -1): '(x - 1)', (3, 0): '(3x)', (-1, 1): '(1 - x)'}[a, b]
    name, g = r.choice([('\\sin', sin), ('\\cos', cos), ('\\tan', tan)])
    wave = compare(T('%s %s' % (name, angle), lambda x: g(a * x + b)), r.choice(RELS),
                   const(r.choice([-1, 0, 1, 1, 2, 3]), r.choice([1, 2, 3, 4])))
    k = r.randrange(6)
    if k == 0: other = bound(r)
    elif k == 1: other = compare(T('e^{x}', exp), r.choice(RELS), const(r.randint(1, 9), r.choice([1, 2])))
    elif k == 2: other = compare(T('\\ln x', ln), r.choice(RELS), const(r.randint(-2, 2)))
    elif k == 3: other = compare(T('x^{2}', lambda x: x * x), r.choice(RELS), const(r.randint(1, 12)))
    elif k == 4: other = compare(T('e^{x}', exp), r.choice(RELS), add(const(1), X))
    else: other = compare(T('x^{3}', lambda x: x ** 3), r.choice(RELS), const(r.randint(-9, 9)))
    c = both(*((wave, other) if r.random() < 0.5 else (other, wave)), '\\land', land)
    return '\\{x \\in \\mathbb{R} \\mid %s\\}' % c.tex, c.f, None, None


def make_statement(r):
    kind = r.choice(['all', 'all', 'imp', 'iff', 'ex', 'some'])
    if r.random() < 0.25: dom, lo, hi, ca, cb = '\\mathbb{R}', None, None, 0, 0
    else: dom, lo, hi, ca, cb = window(r, r.random() < 0.6)
    c = atom(r)
    if kind == 'all': return 'A', '\\forall x \\in %s\\ (%s)' % (dom, c.tex), c.f, lo, hi
    if kind in ('ex', 'some'):
        if kind == 'some': c = both(c, bound(r), '\\land', land)
        return 'E', '\\exists x \\in %s\\ (%s)' % (dom, c.tex), c.f, lo, hi
    h = r.choice([atom, chart, chart, bound])(r) if kind == 'imp' else r.choice([bound, bound, chart])(r)
    if kind == 'imp': return 'A', '\\forall x \\in %s\\ (%s \\implies %s)' % (dom, h.tex, c.tex), \
        lambda x: True if h.f(x) is False or c.f(x) is True else None if None in (h.f(x), c.f(x)) else False, lo, hi
    return 'A', '\\forall x \\in %s\\ (%s \\iff %s)' % (dom, c.tex, h.tex), \
        lambda x: None if None in (h.f(x), c.f(x)) else h.f(x) == c.f(x), lo, hi


def check_statement(kind, f, inside, line, lo, hi, report):
    values = [(x, inside(x)) for x in samples(lo, hi)]
    if line.startswith('PROVED'):
        if kind == 'A':
            bad = next((x for x, v in values if v is False), None)
            if bad is not None: report('BUG', f, line, 'fails at x = %s' % +bad)
        elif not any(v for _, v in values): report('SUSPECT', f, line, 'no sample point satisfies it')
        return 1
    if line.startswith('FALSE'):
        if kind == 'E':
            good = next((x for x, v in values if v), None)
            if good is not None: report('BUG', f, line, 'holds at x = %s' % +good)
            return 1
        m = re.match(r'FALSE: counterexample x = (.*?)(;|$)', line)
        try: at = value(m.group(1), {}) if m else None
        except (ValueError, SyntaxError): at = None
        if at is not None:
            v = inside(at)
            if v is True or (lo is not None and not lo <= at <= hi): report('BUG', f, line, 'the counterexample does not refute it')
            elif v is None and not any(w is False for _, w in values): report('SUSPECT', f, line, 'the counterexample is on a boundary')
        elif not any(v is False for _, v in values): report('SUSPECT', f, line, 'no sample point refutes it')
        return 1
    return None


def unhex(text, key):
    m = re.search(r'^%s \d+ ([0-9a-f]+)$' % key, text, re.M)
    return bytes.fromhex(m.group(1)).decode() if m else None


def rehex(text, key, new):
    raw = new.encode()
    return re.sub(r'^%s \d+ [0-9a-f]+$' % key, lambda m: '%s %d %s' % (key, len(raw), raw.hex()), text, count=1, flags=re.M)


def mutate(r, text):
    """Un pezzo cambiato: un intero, una riga tolta, la risposta o la sorgente."""
    k = r.randrange(4)
    if k == 0:
        spots = [m for m in re.finditer(r'(?<![\w.])-?\d+(?![\w.])', text)]
        m = r.choice(spots)
        return text[:m.start()] + str(int(m.group()) + r.choice([-1, 1, 2])) + text[m.end():]
    if k == 1:
        lines = text.split('\n')
        i = r.randrange(1, max(2, len(lines) - 2))
        return '\n'.join(lines[:i] + lines[i + 1:])
    key = 'answer' if k == 2 else 'source'
    old = unhex(text, key)
    if not old: return None
    swaps = [('<', '\\le'), ('\\le', '<'), ('1', '2'), ('2', '3'), ('0', '1'), ('true', 'false'), ('false', 'true'), ('\\sin', '\\cos'), ('>', '<'), ('\\land', '\\lor')]
    swaps = [s for s in swaps if s[0] in old]
    if not swaps: return None
    a, b = r.choice(swaps)
    spots = [m.start() for m in re.finditer(re.escape(a), old)]
    i = r.choice(spots)
    return rehex(text, key, old[:i] + b + old[i + len(a):])


def main():
    a = argparse.ArgumentParser()
    a.add_argument('--work', required=True); a.add_argument('--engine', required=True); a.add_argument('--checker')
    a.add_argument('mode', choices=['windows', 'statements', 'pieces', 'certificates'])
    a.add_argument('--seed', type=int, default=1); a.add_argument('--cases', type=int, default=100)
    o = a.parse_args()
    o.work, o.engine = os.path.abspath(o.work), os.path.abspath(o.engine)
    os.makedirs(o.work, exist_ok=True)
    r = random.Random(o.seed)
    count = {'cases': 0, 'decided': 0, 'without certificate': 0, 'BUG': 0, 'SUSPECT': 0, 'timeouts': 0}

    def report(kind, f, line, why):
        count[kind] += 1
        print('%s %s\n    => %s\n    %s' % (kind, f, line[:400], why)); sys.stdout.flush()

    for i in range(o.cases):
        statement = o.mode == 'statements' or (o.mode == 'certificates' and i % 3 == 1)
        if o.mode == 'pieces' or (o.mode == 'certificates' and i % 3 == 2): f, inside, lo, hi = make_pieces(r)
        elif statement: kind, f, inside, lo, hi = make_statement(r)
        else: f, inside, lo, hi = make_window(r)
        line, cert = run(o.engine, o.work, [f], '%s%d' % (o.mode, o.seed))[0]
        count['cases'] += 1
        if line == 'TIMEOUT': count['timeouts'] += 1
        if line.startswith('CRASH'): report('BUG', f, line, 'the program crashed')
        done = check_statement(kind, f, inside, line, lo, hi, report) if statement else check_solved(f, inside, line, lo, hi, report)
        if done is None:
            # Non è un errore: si scrive per confrontarne il costo con quello di prima.
            print('UNDECIDED %s\n    => %s' % (f, line[:120])); sys.stdout.flush()
            continue
        count['decided'] += 1
        if 'certificate checked' not in line: count['without certificate'] += 1
        if o.mode != 'certificates' or not re.match(r'\s*certificate (window-chart|set-bridge|request-pieces)', cert): continue
        for _ in range(12):
            bad = mutate(r, cert)
            if not bad or bad == cert: continue
            path = os.path.join(o.work, 'mutated%d.cert' % o.seed)
            with open(path, 'w') as h: h.write(bad)
            count['mutations'] = count.get('mutations', 0) + 1
            p = subprocess.run([os.path.abspath(o.checker), path], capture_output=True, text=True, timeout=300)
            if p.returncode != 0: continue
            # Accettato: ciò che si afferma deve essere ciò che era vero.
            same = unhex(bad, 'source') == unhex(cert, 'source') and unhex(bad, 'answer') == unhex(cert, 'answer')
            count['accepted'] = count.get('accepted', 0) + 1
            if not same:
                kept = os.path.join(o.work, 'accepted_%d_%d.cert' % (o.seed, count['accepted']))
                with open(kept, 'w') as h: h.write(bad)
                report('SUSPECT', f, line, 'an altered claim was accepted: %s => %s (%s)' % (unhex(bad, 'source'), unhex(bad, 'answer'), kept))
    print(json.dumps(count))
    return 1 if count['BUG'] else 0


if __name__ == '__main__':
    sys.exit(main())
