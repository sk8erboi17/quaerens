"""Fuzzing delle condizioni goniometriche con parametri (capitoli 285 e 286 di main.c e di checker.c).

Uso: python3 -I fuzz_param_waves.py <mathresearcher> <checker> <seme> <quanti> <cartella di lavoro> [alterazioni per risposta, 12] [waves | powers]

Genera <quanti> richieste nuove della famiglia

    \\forall a, b \\in \\mathbb{R}\\ \\{x \\in \\mathbb{R} \\mid A sin t + B cos t REL C\\},

con t = W x + P e A, B, C, W, P scelti a caso fra numeri e polinomi nei
parametri, scritte anche come prodotti, quadrati, tangenti, cotangenti e soglie
goniometriche. Con powers genera invece le condizioni di secondo grado in
sin t, cos t o tan t e i prodotti di un'onda per l'altra più una costante.
Per ognuna:

  - chiede la risposta al programma e la confronta con l'oracolo;
  - altera la risposta (un segno, un verso, un estremo compreso o no, un
    numero, una lettera al posto di un'altra, un caso tolto, una funzione
    inversa cambiata, un parametro moltiplicato per un'altra lettera, anche
    nel solo caso in cui il parametro ha un valore dato) e la richiesta, scrive
    il certificato parameter-waves del testo alterato e lo dà al verificatore;
  - chiede l'equivalenza fra la condizione e la risposta, che dev'essere
    dimostrata, e quella con una risposta alterata: se è detta falsa, il
    punto scritto nel verdetto si ricontrolla con l'oracolo.

L'oracolo non usa né la forma canonica né le fasi. Legge con un lettore
proprio, scritto qui, la formula della richiesta e quella della risposta, e ne
calcola il valore con i numeri in virgola mobile in punti (parametri, x) a
caso e in punti critici: gli estremi scritti nella risposta, gli zeri della
differenza fra i due membri, i poli, e i valori dei parametri in cui la
risposta o l'ampiezza cambia forma. I parametri e l'incognita prendono a volte
i nomi che la risposta dà di solito ai suoi interi. Un confronto con un membro non definito è
falso. Dove una differenza è piccola ma non nulla il punto si salta.

BUG: il programma ha dato una risposta diversa dall'insieme, o il verificatore
ha accettato un certificato falso, o un'equivalenza ha il verdetto sbagliato.
NOT DECIDED: il programma non risponde; si conta, non è un errore.
I file prodotti vanno nella cartella di lavoro, mai nel repository.
"""
import math
import os
import random
import re
import subprocess
import sys

ENGINE, CHECKER, SEED, COUNT, WORK = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5]
CHANGES = int(sys.argv[6]) if len(sys.argv) > 6 else 12
POWERS = len(sys.argv) > 7 and sys.argv[7] == 'powers'
rnd = random.Random(SEED)
os.makedirs(WORK, exist_ok=True)


class Undefined(Exception):
    """Un'espressione senza valore nel punto."""


class Unclear(Exception):
    """Un confronto troppo vicino all'uguaglianza per decidere."""


TOKEN = re.compile(r'\\(?:left|right|displaystyle)(?![a-zA-Z])|\\[a-zA-Z]+|\\[{}]|\\[ ,;!]|\d+|[a-zA-Z]|\S')
FUNCTIONS = {'\\sin': math.sin, '\\cos': math.cos, '\\tan': None, '\\cot': None,
             '\\arcsin': None, '\\arccos': None, '\\arctan': math.atan}
RELATIONS = {'<': '<', '>': '>', '=': '=', '\\le': '<=', '\\ge': '>=', '\\ne': '!='}


class Reader:
    """Lettore ricorsivo delle formule: produce alberi di tuple."""

    def __init__(self, text):
        self.tokens = [t for t in TOKEN.findall(text) if t not in ('\\left', '\\right', '\\displaystyle', '\\ ', '\\,', '\\;', '\\!')]
        self.at = 0

    def peek(self):
        return self.tokens[self.at] if self.at < len(self.tokens) else ''

    def take(self, token):
        if self.peek() == token:
            self.at += 1
            return True
        return False

    def need(self, token):
        if not self.take(token):
            raise SyntaxError(f'{token} expected, {self.peek()} found')

    def group(self):
        if self.take('{'):
            value = self.sum()
            self.need('}')
            return value
        token = self.peek()
        self.at += 1
        if token.isdigit():
            return ('n', int(token[0])) if len(token) == 1 else ('n', int(token))
        return ('v', token)

    def atom(self):
        token = self.peek()
        self.at += 1
        if token.isdigit():
            return ('n', int(token))
        if token == '\\pi':
            return ('n', math.pi)
        if token == '(':
            value = self.sum()
            self.need(')')
            return value
        if token == '|':
            value = self.sum()
            self.need('|')
            return ('abs', value)
        if token == '\\frac':
            top = self.group()
            return ('/', top, self.group())
        if token == '\\sqrt':
            return ('sqrt', self.group())
        if token in FUNCTIONS:
            power = self.group() if self.take('^') else None
            if self.take('('):
                value = self.sum()
                self.need(')')
            else:
                value = self.power()
                while self.peek().isalpha():
                    value = ('*', value, self.power())
            call = ('f', token, value)
            return ('^', call, power) if power else call
        if len(token) == 1 and token.isalpha():
            return ('v', token)
        raise SyntaxError(f'unexpected {token!r}')

    def power(self):
        value = self.atom()
        return ('^', value, self.group()) if self.take('^') else value

    def product(self):
        value = self.power()
        while True:
            if self.take('\\cdot'):
                value = ('*', value, self.power())
            elif self.peek() and (self.peek()[0].isalnum() or self.peek() in ('(', '\\pi', '\\frac', '\\sqrt') or self.peek() in FUNCTIONS):
                value = ('*', value, self.power())
            else:
                return value

    def sum(self):
        value = ('neg', self.product()) if self.take('-') else self.product()
        while self.peek() in ('+', '-'):
            sign = self.peek()
            self.at += 1
            value = (sign, value, self.product())
        return value

    def unit(self):
        if self.take('\\exists') or self.take('\\forall'):
            kind = self.tokens[self.at - 1]
            letter = self.peek()
            self.at += 1
            for token in ('\\in', '\\mathbb', '{'):
                self.need(token)
            field = self.peek()
            self.at += 1
            self.need('}')
            if kind == '\\forall' and field == 'R':
                return ('true',)
            return ('exists', letter, self.unit())
        start = self.at
        if self.take('('):
            depth, at = 1, self.at
            while depth and at < len(self.tokens):
                if depth == 1 and self.tokens[at] in RELATIONS or depth == 1 and self.tokens[at] in ('\\land', '\\lor', '\\exists'):
                    value = self.condition()
                    self.need(')')
                    return value
                depth += (self.tokens[at] == '(') - (self.tokens[at] == ')')
                at += 1
            self.at = start
        terms, relations = [self.sum()], []
        while self.peek() in RELATIONS:
            relations.append(RELATIONS[self.peek()])
            self.at += 1
            terms.append(self.sum())
        if not relations:
            raise SyntaxError('no comparison')
        return ('chain', terms, relations)

    def condition(self):
        if self.take('\\nexists'):
            self.at = len(self.tokens)
            return ('false',)
        parts = []
        while True:
            both = [self.unit()]
            while self.take('\\land'):
                both.append(self.unit())
            parts.append(both[0] if len(both) == 1 else ('and', both))
            if not self.take('\\lor'):
                return parts[0] if len(parts) == 1 else ('or', parts)

    def request(self):
        names = []
        while self.take('\\forall'):
            while True:
                names.append(self.peek())
                self.at += 1
                if not self.take(','):
                    break
            for token in ('\\in', '\\mathbb', '{', 'R', '}'):
                self.need(token)
        self.need('\\{')
        unknown = self.peek()
        self.at += 1
        for token in ('\\in', '\\mathbb', '{', 'R', '}', '\\mid'):
            self.need(token)
        condition = self.condition()
        self.need('\\}')
        return names, unknown, condition

    def whole(self):
        condition = self.condition()
        if self.at != len(self.tokens):
            raise SyntaxError('text left over')
        return condition


def value(node, at):
    """Il valore di un'espressione nel punto, o Undefined."""
    kind = node[0]
    if kind == 'n':
        return float(node[1])
    if kind == 'v':
        return at[node[1]]
    if kind == 'neg':
        return -value(node[1], at)
    if kind == 'abs':
        return abs(value(node[1], at))
    if kind == 'sqrt':
        inside = value(node[1], at)
        if inside < -1e-9:
            raise Undefined
        return math.sqrt(max(inside, 0.0))
    if kind == 'f':
        u = value(node[2], at)
        if node[1] in ('\\tan', '\\cot'):
            top, below = (math.sin(u), math.cos(u)) if node[1] == '\\tan' else (math.cos(u), math.sin(u))
            if abs(below) < 1e-11:
                raise Undefined
            if abs(below) < 1e-5:
                raise Unclear
            return top / below
        if node[1] in ('\\arcsin', '\\arccos'):
            if abs(u) > 1 + 1e-9:
                raise Undefined
            u = max(-1.0, min(1.0, u))
            return math.asin(u) if node[1] == '\\arcsin' else math.acos(u)
        return FUNCTIONS[node[1]](u)
    a, b = value(node[1], at), value(node[2], at)
    if kind == '+':
        return a + b
    if kind == '-':
        return a - b
    if kind == '*':
        return a * b
    if kind == '/':
        if abs(b) < 1e-12:
            raise Undefined
        return a / b
    if kind == '^':
        return a ** b
    raise SyntaxError(kind)


def sign(gap, exact, unclear):
    """Segno di una differenza: zero sotto exact, incerto fino a unclear."""
    if abs(gap) < exact:
        return 0
    if abs(gap) < unclear:
        raise Unclear
    return 1 if gap > 0 else -1


HOLDS = {'<': (-1,), '>': (1,), '=': (0,), '<=': (-1, 0), '>=': (0, 1), '!=': (-1, 1)}


def turns(node, letter, at):
    """Gli interi da provare per la lettera: gli estremi ne dipendono in modo
    affine, quindi il valore che porta un estremo sul termine con cui si
    confronta si calcola da due valori, e bastano quelli vicini."""
    found = {-1, 0, 1}
    for chain in chains(node):
        for u, v in list(zip(chain[1], chain[1][1:])) + list(zip(chain[1][1:], chain[1])):
            if not uses(u, letter):
                continue
            try:
                gap = [value(u, {**at, letter: float(k)}) - value(v, {**at, letter: float(k)}) for k in (0, 1)]
            except (Undefined, Unclear, KeyError):
                continue
            if abs(gap[1] - gap[0]) > 1e-9:
                near = math.floor(gap[0] / (gap[0] - gap[1]))
                found |= set(range(near - 2, near + 4))
    return sorted(found)


def truth(node, at, exact, unclear):
    """La verità di una condizione nel punto; Unclear solo se conta."""
    kind = node[0]
    if kind == 'true':
        return True
    if kind == 'false':
        return False
    if kind == 'chain':
        result = True
        doubt = False
        for i, relation in enumerate(node[2]):
            try:
                if sign(value(node[1][i], at) - value(node[1][i + 1], at), exact, unclear) not in HOLDS[relation]:
                    result = False
            except Undefined:
                result = False
            except Unclear:
                doubt = True
        if result and doubt:
            raise Unclear
        return result
    parts = ([(p, at) for p in node[1]] if kind in ('and', 'or') else
             [(node[2], {**at, node[1]: float(k)}) for k in turns(node[2], node[1], at)])
    stop = kind != 'and'
    doubt = False
    for part, where in parts:
        try:
            if truth(part, where, exact, unclear) == stop:
                return stop
        except Unclear:
            doubt = True
    if doubt:
        raise Unclear
    return not stop


def chains(node):
    if node[0] == 'chain':
        yield node
    elif node[0] in ('and', 'or'):
        for part in node[1]:
            yield from chains(part)
    elif node[0] == 'exists':
        yield from chains(node[2])


def uses(node, letter):
    return isinstance(node, (tuple, list)) and (tuple(node[:2]) == ('v', letter) or any(uses(p, letter) for p in node))


def integers(node):
    if node[0] == 'exists':
        yield node[1]
        yield from integers(node[2])
    elif node[0] in ('and', 'or'):
        for part in node[1]:
            yield from integers(part)


def roots(gap, low, high, steps=90):
    """Gli zeri di gap fra low e high visti da un cambio di segno netto. Dove
    gap quasi non cresce (un contatto) il punto trovato può distare dallo zero
    vero più di quanto gap lasci vedere: si scarta."""
    found = []
    xs = [low + (high - low) * i / steps for i in range(steps + 1)]
    values = []
    for x in xs:
        try:
            values.append(gap(x))
        except (Undefined, Unclear):
            values.append(None)
    for i in range(steps):
        u, v = values[i], values[i + 1]
        if u is None or v is None or u * v > 0:
            continue
        a, b = xs[i], xs[i + 1]
        try:
            for _ in range(80):
                m = (a + b) / 2
                w = gap(m)
                if w * u <= 0:
                    b = m
                else:
                    a, u = m, w
            m = (a + b) / 2
            if min(abs(gap(m - 1e-3)), abs(gap(m + 1e-3))) > 1e-5:
                found.append(m)
        except (Undefined, Unclear):
            pass
    return found


def compare(source, answer, rounds):
    """Ritorna un punto in cui richiesta e risposta differiscono, o None. Il
    secondo valore è il numero dei punti confrontati."""
    names, unknown, condition = Reader(source).request()
    written = Reader(answer).whole()
    left, right = condition[1]
    letters = sorted(set(integers(written)))
    tested = 0
    specials = [0.0, 1.0, -1.0, 2.0, -2.0, 0.5, -0.5, math.sqrt(2), -math.sqrt(2), math.sqrt(3), 3.0, -3.0, math.pi / 2, -math.pi / 2, math.pi, 1 / 3]
    for turn in range(rounds):
        at = {n: rnd.choice(specials) if rnd.random() < 0.55 else rnd.uniform(-3.5, 3.5) for n in names}
        # I valori del primo parametro dove una condizione della risposta, o l'ampiezza, cambia.
        if turn % 3 == 0:
            name = rnd.choice(names)
            edges = []
            for chain in chains(written):
                for i in range(len(chain[1]) - 1):
                    u, v = chain[1][i], chain[1][i + 1]
                    if uses(u, unknown) or uses(v, unknown):
                        continue
                    here = dict(at, **{k: 0.0 for k in letters})
                    edges += roots(lambda t: value(u, {**here, name: t}) - value(v, {**here, name: t}), -4.03, 4.07, 40)
            if edges:
                at[name] = rnd.choice(edges)
        # I punti esatti, dove una differenza minuscola è uno zero, e gli altri, dove è solo piccola.
        points = [0.0, math.pi, math.pi / 2, -math.pi / 2]
        near = [rnd.uniform(-7, 7) for _ in range(6)] + [1.0]
        points += roots(lambda t: value(left, {**at, unknown: t}) - value(right, {**at, unknown: t}), -5.01, 5.03, 60)
        for chain in chains(written):
            for term in chain[1]:
                if uses(term, unknown):
                    continue
                where = dict(at, **{k: float(rnd.randint(-1, 1)) for k in letters})
                try:
                    end = value(term, where)
                    if abs(end) < 9:
                        points.append(end)
                        near += [end + 1e-2, end - 1e-2]
                except (Undefined, Unclear):
                    pass
        for i, x in enumerate(points + near):
            here = {**at, unknown: x}
            try:
                should = truth(condition, here, 1e-11 if i < len(points) else 0.0, 1e-6)
                does = truth(written, here, 1e-7, 1e-5)
            except Unclear:
                continue
            except OverflowError:
                continue
            tested += 1
            if should != does:
                return (here, should, does), tested
    return None, tested


def coefficient(names, zero=True):
    """Un coefficiente: un numero, un parametro o un polinomio semplice."""
    a = rnd.choice(names)
    b = rnd.choice(names)
    return rnd.choice([a, a, f'{a}', f'-{a}', f'2{a}', f'({a} + 1)', f'({a} - 2)', f'{a}^{{2}}', f'({a}^{{2}} - 1)', f'({a} + {b})', f'{a}{b}',
                       '1', '1', '2', '3', '-1', '\\sqrt{3}', '\\frac{1}{2}', '\\sqrt{2}'])


def constant(names):
    a = rnd.choice(names)
    return rnd.choice([a, a, f'-{a}', f'2{a}', f'{a} + 1', f'{a}^{{2}}', f'1 - {a}', f'\\frac{{{a}}}{{2}}', '0', '0', '1', '-1', '2', '\\frac{1}{2}', '\\frac{\\sqrt{3}}{2}',
                       '\\frac{\\sqrt{2}}{2}', '\\frac{1}{3}', '-\\frac{1}{2}'])


def signed(coef, wave):
    return wave if coef == '1' else f'-{wave}' if coef == '-1' else f'{coef} {wave}'


def join(*terms):
    text = terms[0]
    for term in terms[1:]:
        text += f' - {term[1:]}' if term.startswith('-') else f' + {term}'
    return text


def angle(names):
    a = rnd.choice(names)
    return rnd.choice(['x'] * 8 + ['2x', '3x', '\\frac{x}{2}', f'x + {a}', f'x - {a}', 'x + \\frac{\\pi}{3}', '2x - \\frac{\\pi}{4}', f'2x + {a}', '\\pi - x',
                       f'{a}x', f'{a}x', f'2{a}x', f'{a}x + \\frac{{\\pi}}{{6}}', f'{a}^{{2}}x', f'-{a}x'])


def wave(name, inside):
    return f'\\{name} {inside}' if inside == 'x' else f'\\{name}({inside})'


def request():
    names = ['a'] if rnd.random() < 0.55 else ['a', 'b'] if rnd.random() < 0.8 else ['a', 'b', 'c']
    relation = rnd.choice(['<', '>', '\\le', '\\ge', '<', '>', '\\le', '\\ge', '=', '\\ne'])
    kind, t = rnd.random(), angle(names)
    if kind < 0.40:
        left, right = join(signed(coefficient(names), wave('sin', t)), signed(coefficient(names), wave('cos', t))), constant(names)
    elif kind < 0.55:
        left, right = signed(coefficient(names), wave(rnd.choice(['sin', 'cos']), t)), constant(names)
    elif kind < 0.63:
        left, right = signed(coefficient(names), wave('sin', t)), signed(coefficient(names), wave('cos', t))
    elif kind < 0.70:
        left = rnd.choice([f'{wave("sin", t)} {wave("cos", t)}', f'\\sin^{{2}}({t})', f'\\cos^{{2}}({t}) - \\sin^{{2}}({t})', f'({wave("sin", t)} + {wave("cos", t)})^{{2}}',
                           f'\\sin({t}) + \\sin({t} + \\frac{{\\pi}}{{3}})'])
        right = constant(names)
    elif kind < 0.86:
        left, right = signed(coefficient(names), wave(rnd.choice(['tan', 'tan', 'cot']), t)), constant(names)
    else:
        a = rnd.choice(names)
        eta = rnd.choice([a, a, a, f'2{a}', f'{a} + \\frac{{\\pi}}{{4}}', f'-{a}'])
        t = rnd.choice(['x', 'x', '2x', 'x + \\frac{\\pi}{6}'])
        f, g = rnd.choice([('sin', 'sin'), ('cos', 'cos'), ('sin', 'cos'), ('cos', 'sin'), ('tan', 'tan'), ('tan', 'tan')])
        left, right = wave(f, t), f'\\{g}({eta})'
    used = [n for n in names if re.search(rf'(?<![\\a-zA-Z]){n}(?![a-zA-Z])|{n}x|[0-9]{n}|{n}b|a{n}', re.sub(r'\\[a-zA-Z]+', ' ', left + ' ' + right))]
    if not used:
        return None
    return f'\\forall {", ".join(names)} \\in \\mathbb{{R}}\\ \\{{x \\in \\mathbb{{R}} \\mid {left} {relation} {right}\\}}'


def power_request():
    """Una condizione di secondo grado in un'onda, scritta in uno dei modi dei libri."""
    f = rnd.choice(['sin', 'sin', 'cos', 'cos', 'tan'])
    names = ['a', 'b'] if f == 'tan' and rnd.random() < 0.3 else ['a']
    t = rnd.choice(['x'] * 7 + ['2x', '\\frac{x}{2}', 'x + \\frac{\\pi}{6}', '\\pi - x'])
    relation = rnd.choice(['<', '>', '\\le', '\\ge', '<', '>', '\\le', '\\ge', '=', '\\ne'])
    w, square = wave(f, t), f'\\{f}^{{2}} {t}' if t == 'x' else f'\\{f}^{{2}}({t})'
    number = lambda: rnd.choice(['1', '1', '2', '-1', '-2', '3', '\\frac{1}{2}'])
    middle = coefficient(names) if rnd.random() < 0.75 else number()
    kind = rnd.random()
    if kind < 0.45:
        first = coefficient(names) if rnd.random() < 0.3 else number()
        left, right = join(signed(first, square), signed(middle, w)), constant(names)
    elif kind < 0.60 and f != 'tan':
        double = {'x': '2x', '2x': '4x', '\\frac{x}{2}': 'x'}.get(t)
        if not double:
            return None
        left, right = join(wave('cos', double), signed(middle, w)), constant(names)
    elif kind < 0.75 and f != 'tan':
        double = {'x': '2x', '2x': '4x', '\\frac{x}{2}': 'x'}.get(t)
        if not double:
            return None
        left, right = join(signed(number(), wave('sin', double)), signed(middle, w)), '0'
        if rnd.random() < 0.4:
            left, right = wave('sin', double), signed(middle, w)
    elif kind < 0.88:
        a = rnd.choice(names)
        left, right = f'({w} - {rnd.choice(["1", "2", "0", a])})({rnd.choice(["", "2"])}{w} {rnd.choice(["+", "-"])} {a})', '0'
    else:
        left, right = square, signed(middle, w)
    if not re.search(r'(?<![\\a-zA-Z])[ab]|[0-9][ab]', re.sub(r'\\[a-zA-Z]+', ' ', left + ' ' + right)):
        return None
    return f'\\forall {", ".join(names)} \\in \\mathbb{{R}}\\ \\{{x \\in \\mathbb{{R}} \\mid {left} {relation} {right}\\}}'


def renamed(source):
    """La richiesta con altri nomi per alcune lettere, anche quelli che la risposta dà di solito ai suoi interi."""
    if rnd.random() < 0.7:
        return source
    new = {old: name for old, name in zip('abcx', rnd.sample('kkjrtnhm', 4)) if rnd.random() < 0.6}
    if len(set(new.values())) < len(new):
        return source
    return TOKEN.sub(lambda token: new.get(token.group(), token.group()), source)


def certificate(source, answer):
    return (f'certificate parameter-waves\nversion 1\nsource {len(source)} {source.encode().hex()}\n'
            f'answer {len(answer)} {answer.encode().hex()}\nend\n')


SWAPS = [('<', '\\le'), ('\\le', '<'), ('\\le', '\\ge'), ('<', '>'), (' + ', ' - '), (' - ', ' + '), ('\\arcsin', '\\arccos'), ('\\arccos', '\\arcsin'),
         ('\\arctan', '\\arcsin'), ('2k\\pi', 'k\\pi'), ('k\\pi', '2k\\pi'), ('\\frac{\\pi}{2}', '\\frac{\\pi}{3}'), ('\\pi', '2\\pi'), ('\\land', '\\lor'),
         ('\\lor', '\\land'), ('a', 'b'), ('b', 'a'), ('2', '3'), ('1', '2'), ('-', ''), ('\\ge', '>'), ('>', '\\ge'), ('a', '2a'), ('=', '<'),
         ('\\frac{\\pi}{4}', '\\frac{\\pi}{6}'), ('\\frac{\\pi}{6}', '\\frac{\\pi}{3}'), ('a^{2}', 'a'), ('0', '1'), ('k\\pi', 'k'), ('\\sqrt{2}', '\\sqrt{3}')]


def scaled(answer, letters):
    """La risposta con una delle lettere moltiplicata per un'altra, per k o per
    pi greco, in un posto a caso, più spesso dentro una funzione inversa."""
    places = [m for m in TOKEN.finditer(answer) if m.group() in letters]
    if not places:
        return answer
    inside = [m for m in places if re.search(r'\\arc[a-z]+(?:\\left)?\((?:(?!\\right\)).)*$', answer[:m.start()])]
    place = rnd.choice(inside if inside and rnd.random() < 0.8 else places)
    factor = rnd.choice(['k', 'j', '\\pi', 'b', 'x', 'r'] + letters + re.findall(r'\\exists ([a-z])', answer) * 2)
    return answer[:place.start()] + f'{factor} {place.group()}' + answer[place.end():]


def split(answer, letters, name):
    """La risposta con il caso name = v staccato dagli altri. Lì una lettera si
    scrive in un altro modo, giusto (a^2/v) oppure no (k a^2/v, pi a, ...)."""
    v = rnd.choice(['1', '1', '1', '2', '-1', '\\frac{1}{2}'])
    piece = answer
    if rnd.random() < 0.6:
        square = f'{name}^{{2}}' if v == '1' else f'\\frac{{{name}^{{2}}}}{{{v}}}'
        piece = TOKEN.sub(lambda token: square if token.group() == name else token.group(), piece)
    if rnd.random() < 0.75:
        piece = scaled(piece, letters)
    return f'\\left({name} \\ne {v} \\land \\left({answer}\\right)\\right) \\lor \\left({name} = {v} \\land \\left({piece}\\right)\\right)'


def altered(answer):
    """La risposta con un cambiamento a caso in un posto a caso."""
    if rnd.random() < 0.15 and ' \\lor \\left(' in answer:
        parts = answer.split(' \\lor \\left(')
        drop = rnd.randrange(len(parts))
        kept = [(p if i == 0 else '\\left(' + p) for i, p in enumerate(parts) if i != drop]
        return ' \\lor '.join(kept)
    for _ in range(40):
        old, new = rnd.choice(SWAPS)
        places = [m.start() for m in re.finditer(re.escape(old), answer)]
        if places:
            at = rnd.choice(places)
            return answer[:at] + new + answer[at + len(old):]
    return answer + ' \\lor a = 0'


def equivalence(source, answer):
    """L'enunciato "per ogni parametro e ogni x, la condizione vale se e solo se vale answer"."""
    unknown = Reader(source).request()[1]
    head, rest = source.split(f' \\{{{unknown} \\in \\mathbb{{R}} \\mid ', 1)
    return head + f' \\forall {unknown} \\in \\mathbb{{R}}\\ \\left(' + rest.removesuffix('\\}') + ' \\iff ' + answer + '\\right)'


def claimed(source, answer, right, counts):
    """Chiede l'equivalenza; right dice se l'oracolo sa che è vera (True), falsa (False) o non lo sa (None)."""
    reply = ask(equivalence(source, answer))
    if reply.startswith('PROVED'):
        counts['proved'] += 1
        if right is False:
            counts['bugs'] += 1
            print('BUG a wrong equivalence is proved', source, '=>', answer)
    elif reply.startswith('FALSE'):
        counts['refuted'] += 1
        names, unknown, condition = Reader(source).request()
        if right or 'certificate checked' not in reply:
            counts['bugs'] += 1
            print('BUG a right equivalence is refuted, or without a certificate', source, '=>', answer, reply)
            return
        point = {}
        for piece in reply.split('counterexample ', 1)[1].split(';')[0].split(', '):
            name, text = piece.split(' = ')
            point[name] = value(Reader(text).sum(), {})
        try:
            same = truth(condition, point, 1e-11, 1e-8) == truth(Reader(answer).whole(), point, 1e-9, 1e-7)
        except (Unclear, OverflowError):
            counts['blind'] += 1
            return
        if same:
            counts['bugs'] += 1
            print('BUG the counterexample does not separate the two sides', source, '=>', answer, reply)
    else:
        counts['open'] += 1
        print('OPEN', 'right' if right else 'wrong' if right is False else 'unknown', equivalence(source, answer), '|', reply[:60])


def check(source, answer):
    path = os.path.join(WORK, f'forged_{SEED}.cert')
    with open(path, 'w') as out:
        out.write(certificate(source, answer))
    run = subprocess.run([CHECKER, path], capture_output=True, text=True, timeout=300)
    return 'ACCEPTED' in run.stdout.split('\n')[0]


def ask(source):
    path = os.path.join(WORK, f'request_{SEED}.tex')
    with open(path, 'w') as out:
        out.write('\\begin{enumerate}\n\\item $\\displaystyle ' + source + '$\n\\end{enumerate}\n')
    try:
        run = subprocess.run([ENGINE, '--certificates', path[:-4] + '.cert', path], capture_output=True, text=True, timeout=120, cwd=WORK)
    except subprocess.TimeoutExpired:
        return 'TIMEOUT'
    lines = [line.strip() for line in run.stdout.split('\n') if line.strip().startswith('1. ')]
    return lines[0][3:] if lines else 'NO OUTPUT'


def main():
    counts = dict(decided=0, other=0, undecided=0, points=0, forged=0, rejected=0, true_changes=0, proved=0, refuted=0, open=0, blind=0, bugs=0)
    done = 0
    while done < COUNT:
        source = power_request() if POWERS else request()
        if not source:
            continue
        done += 1
        source = renamed(source)
        names, unknown, _ = Reader(source).request()
        reply = ask(source)
        if not reply.startswith('SOLVED'):
            counts['undecided'] += 1
            print('NOT DECIDED', source, '|', reply[:60])
            continue
        answer = reply.split('certificate checked: ', 1)[-1]
        if 'with cases on the parameters' not in reply:
            counts['other'] += 1
            continue
        counts['decided'] += 1
        wrong, tested = compare(source, answer, 30)
        counts['points'] += tested
        if wrong:
            counts['bugs'] += 1
            print('BUG the answer differs', source, '=>', answer, wrong)
            continue
        if '\\exists' in answer:
            claimed(source, answer, True, counts)
            for _ in range(6):
                other = altered(answer)
                try:
                    differs = other != answer and compare(source, other, 60)[0]
                except (SyntaxError, KeyError, IndexError, ValueError, OverflowError):
                    continue
                if differs and '\\exists' in other:
                    claimed(source, other, False, counts)
                    break
        for _ in range(CHANGES):
            other, forged, kind = source, answer, rnd.random()
            if kind < 0.2:
                other = altered(source)
            elif kind < 0.35:
                forged = scaled(answer, names + [unknown])
            elif kind < 0.5 and '\\forall' not in answer and '\\nexists' not in answer:
                forged = split(answer, names, rnd.choice(names))
            else:
                forged = altered(answer)
            if forged == answer and other == source:
                continue
            counts['forged'] += 1
            if not check(other, forged):
                counts['rejected'] += 1
                continue
            try:
                wrong, tested = compare(other, forged, 60)
            except KeyError as letter:
                counts['bugs'] += 1
                print('BUG the checker accepted a letter without a value', other, '=>', forged, letter)
                continue
            except (SyntaxError, IndexError) as error:
                counts['blind'] += 1
                print('SUSPECT accepted, unreadable by the oracle:', other, '=>', forged, error)
                continue
            if wrong:
                counts['bugs'] += 1
                print('BUG the checker accepted', other, '=>', forged, wrong)
            else:
                counts['true_changes'] += 1
    print(f'seed {SEED}:', ', '.join(f'{k} {v}' for k, v in counts.items()))
    return 1 if counts['bugs'] else 0


if __name__ == '__main__':
    sys.exit(main())
