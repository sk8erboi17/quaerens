"""Fuzzing dei valori del parametro per cui un confronto vale per ogni x, o per qualche x (capitolo 287 di main.c e di checker.c).

Uso: python3 -I fuzz_param_values.py <mathresearcher> <checker> <seme> <quanti> <cartella di lavoro> [alterazioni per risposta, 12]

Genera <quanti> richieste nuove

    \\{a \\in \\mathbb{R} \\mid \\forall x \\in \\mathbb{R}\\ (F REL G)\\},    \\{a \\in \\mathbb{R} \\mid \\exists x \\in \\mathbb{R}\\ (F REL G)\\},

con F e G polinomi in seno e coseno di multipli di un angolo e coefficienti in
a. Per ognuna:

  - chiede la risposta al programma e la confronta con l'oracolo;
  - altera la risposta, con le definizioni dei nomi r_{i} che contiene, e la
    richiesta, scrive il certificato parameter-values del testo alterato e lo
    dà al verificatore; un nome o una lettera senza valore nella richiesta non
    deve passare mai;
  - chiede l'equivalenza fra l'enunciato e la risposta, che dev'essere
    dimostrata, e quella con una risposta alterata, che dev'essere falsa.

L'oracolo non usa né la sostituzione t = tan(x/2) né il risultante. Legge le
formule con un lettore proprio e, per un valore di a, calcola con i numeri in
virgola mobile il minimo e il massimo della differenza dei membri su un
periodo, con una griglia fitta raffinata intorno ai valori più piccoli e più
grandi: da questi due numeri, poiché la differenza è continua, si legge il
quantificatore. I valori di a sono quelli a caso, gli estremi scritti nella
risposta con i loro vicini, e i punti in cui la verità dell'enunciato cambia,
cercati su una griglia. Dove il minimo o il massimo è piccolo ma non nullo il
valore si salta.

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
rnd = random.Random(SEED)
os.makedirs(WORK, exist_ok=True)
REAL = '\\in \\mathbb{R}'


class Unclear(Exception):
    """Un valore troppo vicino a un cambio di verità per decidere."""


TOKEN = re.compile(r'[rst]_\{\d+\}|\\(?:left|right)(?![a-zA-Z])|\\[a-zA-Z]+|\\[{}]|\\[ ,;!]|\d+|[a-zA-Z]|\S')
RELATIONS = {'<': '<', '>': '>', '=': '=', '\\le': '<=', '\\ge': '>=', '\\ne': '!='}


class Reader:
    """Lettore ricorsivo: traduce le formule in espressioni di Python."""

    def __init__(self, text):
        self.tokens = [t for t in TOKEN.findall(text) if t not in ('\\left', '\\right', '\\ ', '\\,', '\\;', '\\!')]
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
        return self.atom()

    def atom(self):
        token = self.peek()
        self.at += 1
        if token.isdigit():
            return f'{token}.0'
        if token == '\\pi':
            return 'pi'
        if token == '(':
            value = self.sum()
            self.need(')')
            return f'({value})'
        if token == '\\frac':
            top = self.group()
            return f'(({top})/({self.group()}))'
        if token == '\\sqrt':
            if not self.take('['):
                return f'sqrt({self.group()})'
            index = self.peek()
            self.at += 1
            self.need(']')
            return f'radical({index}, {self.group()})'
        if token in ('\\sin', '\\cos'):
            power = self.group() if self.take('^') else None
            if self.take('('):
                inside = self.sum()
                self.need(')')
            else:
                inside = self.atom()
                while self.peek().isalpha():
                    inside += '*' + self.atom()
            call = f'{token[1:]}({inside})'
            return f'({call})**{power}' if power else call
        if token.startswith('r_'):
            return f'root[{token[3:-1]}]'
        if len(token) == 1 and token.isalpha():
            return token
        raise SyntaxError(f'unexpected {token!r}')

    def product(self):
        value = self.power()
        while True:
            self.take('\\cdot')
            if self.peek() and (self.peek()[0].isalnum() or self.peek() in ('(', '\\pi', '\\frac', '\\sqrt', '\\sin', '\\cos')):
                value += '*' + self.power()
            else:
                return value

    def power(self):
        value = self.atom()
        return f'({value})**({self.group()})' if self.take('^') else value

    def sum(self):
        value = '-' + self.product() if self.take('-') else self.product()
        while self.peek() in ('+', '-'):
            self.at += 1
            value += self.tokens[self.at - 1] + self.product()
        return value

    def chain(self):
        terms, relations = [self.sum()], []
        while self.peek() in RELATIONS:
            relations.append(RELATIONS[self.peek()])
            self.at += 1
            terms.append(self.sum())
        if not relations:
            raise SyntaxError('no comparison')
        return terms, relations

    def answer(self):
        """La risposta come unione di intersezioni di confronti; True o False se è scritta con un quantificatore."""
        if self.take('\\forall'):
            return True
        if self.take('\\nexists'):
            return False
        parts = [[]]
        while True:
            start = self.at
            opened = self.take('(')
            try:
                parts[-1].append(self.chain())
            except SyntaxError:
                self.at = start
                opened = False
                parts[-1].append(self.chain())
            if opened:
                self.need(')')
            if self.take('\\land'):
                continue
            if not self.take('\\lor'):
                break
            parts.append([])
        if self.at != len(self.tokens):
            raise SyntaxError('text left over')
        return parts

    def request(self):
        for token in ('\\{', 'a', '\\in', '\\mathbb', '{', 'R', '}', '\\mid'):
            self.need(token)
        every = self.take('\\forall')
        if not every:
            self.need('\\exists')
        for token in ('x', '\\in', '\\mathbb', '{', 'R', '}', '('):
            self.need(token)
        terms, relations = self.chain()
        self.need(')')
        self.need('\\}')
        if len(relations) != 1:
            raise SyntaxError('one comparison expected')
        return every, f'({terms[0]})-({terms[1]})', relations[0]


def radical(index, value):
    """La radice reale di indice dato; con un numero negativo solo se è dispari."""
    if value < 0 and index % 2 == 0:
        raise ValueError('even root of a negative number')
    return math.copysign(abs(value) ** (1 / index), value)


NAMES = {'sin': math.sin, 'cos': math.cos, 'sqrt': math.sqrt, 'radical': radical, 'pi': math.pi, '__builtins__': {}}
GRID = [2 * math.pi * i / 360 for i in range(361)]


def extremes(f, a):
    """Minimo e massimo di f(x, a) per x in un periodo, raffinati."""
    values = [f(x, a) for x in GRID]
    ends = []
    for direction in (1, -1):
        best = min(direction * v for v in values)
        for i in sorted(range(360), key=lambda i: direction * values[i])[:6]:
            low, high = GRID[i] - GRID[1], GRID[i] + GRID[1]
            for _ in range(60):
                p, q = low + (high - low) * 0.382, low + (high - low) * 0.618
                if direction * f(p, a) < direction * f(q, a):
                    high = q
                else:
                    low = p
            best = min(best, direction * f((low + high) / 2, a))
        ends.append(direction * best)
    return ends


def side(value):
    if abs(value) < 1e-10:
        return 0
    if abs(value) < 1e-7:
        raise Unclear
    return 1 if value > 0 else -1


def quantified(every, f, relation, a):
    """La verità dell'enunciato in a, dal minimo e dal massimo della differenza, che è continua."""
    low, high = map(side, extremes(f, a))
    signs = {low, high} | ({0} if low < 0 < high else set())
    good = {'<': {-1}, '>': {1}, '=': {0}, '<=': {-1, 0}, '>=': {0, 1}, '!=': {-1, 1}}[relation]
    return signs <= good if every else bool(signs & good)


def holds(parts, a, root):
    """La verità della risposta in a."""
    if isinstance(parts, bool):
        return parts
    for part in parts:
        good = True
        for terms, relations in part:
            values = [eval(t, {**NAMES, 'a': a, 'root': root}) for t in terms]
            for u, v, relation in zip(values, values[1:], relations):
                gap = 0 if abs(u - v) < 1e-12 else u - v
                good = good and {'<': gap < 0, '>': gap > 0, '=': gap == 0, '<=': gap <= 0, '>=': gap >= 0, '!=': gap != 0}[relation]
        if good:
            return True
    return False


def named(definitions):
    """Le radici r_{i} definite dopo le soluzioni, ", p < r_{i} < q, P(r_{i}) = 0", per bisezione."""
    root, parts = {}, definitions.split(',\\ ')[1:]
    if len(parts) % 2:
        raise SyntaxError('a definition is incomplete')
    for between, equation in zip(parts[::2], parts[1::2]):
        low, name, high = between.split(' < ')
        index = int(name[3:-1])
        if index in root or not equation.endswith(' = 0') or set(re.findall(r'[a-z](?:_\{\d+\})?', equation)) != {name}:
            raise SyntaxError('a definition of another name')
        p = eval('lambda a: ' + Reader(equation[:-4].replace(name, 'a')).sum(), dict(NAMES))
        low, high = (eval(Reader(end).sum(), dict(NAMES)) for end in (low, high))
        steps = [p(low + (high - low) * i / 400) for i in range(401)]
        if sum(u * v <= 0 for u, v in zip(steps, steps[1:])) != 1:
            raise SyntaxError('the named root is not isolated by a change of sign')
        for _ in range(100):
            middle = (low + high) / 2
            if p(low) * p(middle) <= 0:
                high = middle
            else:
                low = middle
        root[int(index)] = (low + high) / 2
    return root


def changes(every, f, relation):
    """I valori di a in cui la verità dell'enunciato cambia, su una griglia e poi per bisezione."""
    found, last = [], None
    for i in range(-160, 161):
        a = i / 20 + 0.0037
        try:
            now = quantified(every, f, relation, a)
        except Unclear:
            continue
        if last is not None and now != last[1]:
            low, high, left = last[0], a, last[1]
            for _ in range(18):
                middle = (low + high) / 2
                try:
                    if quantified(every, f, relation, middle) == left:
                        low = middle
                    else:
                        high = middle
                except Unclear:
                    break
            found.append((low + high) / 2)
        last = (a, now)
    return found


CACHE = {}


def compare(source, answer):
    """Ritorna (a, vero, scritto) dove richiesta e risposta differiscono, o None; e quanti valori ha confrontato."""
    answer, definitions = split(answer)
    root = named(definitions)
    if source not in CACHE:
        every, gap, relation = Reader(source).request()
        f = eval('lambda x, a: ' + gap, dict(NAMES))
        CACHE.clear()
        CACHE[source] = every, f, relation, changes(every, f, relation)
    every, f, relation, edges = CACHE[source]
    parts = Reader(answer).answer()
    points = [0.0, 1.0, -1.0, 2.0, -2.0, 20.5, -20.5] + [rnd.uniform(-6, 6) for _ in range(12)]
    for e in edges:
        points += [e - 1e-4, e + 1e-4]
    for part in parts if not isinstance(parts, bool) else []:
        for terms, _ in part:
            for t in terms:
                if not re.search(r'(?<![a-z])a(?![a-z])', t):
                    e = eval(t, {**NAMES, 'root': root})
                    points += [e, e - 1e-3, e + 1e-3]
    tested = 0
    for a in points:
        try:
            should = quantified(every, f, relation, a)
        except Unclear:
            continue
        tested += 1
        if should != holds(parts, a, root):
            return (a, should, not should), tested
    return None, tested


def coefficient():
    return rnd.choice(['a', 'a', 'a', '-a', '2a', '(a + 1)', '(a - 2)', 'a^{2}', '(1 - a)', '1', '1', '2', '-1', '3', '\\frac{1}{2}', '(a^{2} - 1)'])


def signed(coef, wave):
    return wave if coef == '1' else f'-{wave}' if coef == '-1' else f'{coef} {wave}' if wave else coef


def join(*terms):
    text = terms[0]
    for term in terms[1:]:
        text += f' - {term[1:]}' if term.startswith('-') else f' + {term}'
    return text


def request():
    """Una richiesta a caso, scritta in uno dei modi dei libri."""
    relation = rnd.choice(['<', '>', '\\le', '\\ge', '<', '>', '\\le', '\\ge', '=', '\\ne'])
    quantifier = rnd.choice(['\\forall', '\\exists'])
    n = rnd.choice([1, 1, 1, 2, 2, 3])
    wave = lambda k: rnd.choice(['\\sin', '\\cos']) + (' x' if k == 1 else f'({k}x)')
    kind = rnd.random()
    if kind < 0.35:
        left = join(signed(coefficient(), '\\sin x'), signed(coefficient(), '\\cos x'))
    elif kind < 0.60:
        left = join(signed(rnd.choice(['1', '1', '2', '-1', 'a']), wave(n + 1)), signed(coefficient(), wave(1)))
    elif kind < 0.80:
        f = rnd.choice(['\\sin', '\\cos'])
        left = join(signed(rnd.choice(['1', '1', '2', '-1', 'a']), f'{f}^{{2}} x'), signed(coefficient(), f'{f} x'))
    elif kind < 0.90:
        left = signed(rnd.choice(['1', 'a', '2']), f'\\sin x \\cos x') if rnd.random() < 0.5 else f'(\\sin x + {rnd.choice(["a", "2", "1"])})(\\cos x - {rnd.choice(["a", "1", "3"])})'
    else:
        left = join(signed(coefficient(), wave(1)), signed(rnd.choice(['1', '-1']), wave(2)), signed(rnd.choice(['1', 'a']), wave(1)))
    right = rnd.choice(['0', '1', '2', '3', 'a', 'a', '-1', '-a', '2a', 'a + 1', 'a^{2}', '\\frac{1}{2}', '2 - a'])
    if 'a' not in re.sub(r'\\[a-z]+', '', left + right):
        return None
    return f'\\{{a {REAL} \\mid {quantifier} x {REAL}\\ ({left} {relation} {right})\\}}'


def certificate(source, answer):
    return (f'certificate parameter-values\nversion 1\nsource {len(source)} {source.encode().hex()}\n'
            f'answer {len(answer)} {answer.encode().hex()}\nend\n')


SWAPS = [('<', '\\le'), ('\\le', '<'), ('\\le', '\\ge'), ('<', '>'), (' + ', ' - '), (' - ', ' + '), ('\\ge', '>'), ('>', '\\ge'), ('>', '<'), ('\\ge', '\\le'),
         ('2', '3'), ('1', '2'), ('3', '2'), ('-', ''), ('=', '\\ne'), ('=', '\\le'), ('0', '1'), ('\\lor', '\\land'), ('\\forall x', '\\exists x'),
         ('\\exists x', '\\forall x'), ('\\sin', '\\cos'), ('\\cos', '\\sin'), ('a', '2a'), ('r_{1}', 'r_{2}'), ('r_{2}', 'r_{1}'), ('\\sqrt{2}', '\\sqrt{3}'),
         ('\\forall', '\\nexists'), ('\\nexists', '\\forall')]
# Nomi e lettere senza valore, per la richiesta.
FREE = ['r_{1}', 'r_{2}', 'k', 'j', 'r', 'x']


def free(text):
    """La richiesta con un numero sostituito da, o moltiplicato per, un nome senza valore."""
    place = rnd.choice(list(re.finditer(r'\d', text)) or [re.search('a', text)])
    name = rnd.choice(FREE)
    return text[:place.start()] + rnd.choice([name, f'{place.group()}{name}']) + text[place.end():]


def altered(text, answer=True):
    """Il testo con un cambiamento a caso in un posto a caso."""
    if answer and rnd.random() < 0.2 and ' \\lor ' in text:
        parts = text.split(' \\lor ')
        parts.pop(rnd.randrange(len(parts)))
        return ' \\lor '.join(parts)
    for _ in range(40):
        old, new = rnd.choice(SWAPS)
        places = [m.start() for m in re.finditer(re.escape(old), text)]
        if places:
            at = rnd.choice(places)
            return text[:at] + new + text[at + len(old):]
    return text + ' \\lor a = 0'


def check(source, answer):
    path = os.path.join(WORK, f'forged_{SEED}.cert')
    with open(path, 'w') as out:
        out.write(certificate(source, answer))
    run = subprocess.run([CHECKER, path], capture_output=True, text=True, timeout=300)
    return 'ACCEPTED' in run.stdout.split('\n')[0]


def ask(source):
    """Ritorna il verdetto del programma. La richiesta gli arriva a volte con
    altre lettere al posto di a e di x, e il verdetto torna con a, x e r_{i}."""
    letters = dict(zip('ax', rnd.sample('akjrstn', 2))) if rnd.random() < 0.3 else {}
    source = TOKEN.sub(lambda token: letters.get(token.group(), token.group()), source)
    back = {new: old for old, new in letters.items()}
    path = os.path.join(WORK, f'request_{SEED}.tex')
    with open(path, 'w') as out:
        out.write('\\begin{enumerate}\n\\item $\\displaystyle ' + source + '$\n\\end{enumerate}\n')
    cert = path[:-4] + '.cert'
    if os.path.exists(cert):
        os.remove(cert)
    try:
        run = subprocess.run([ENGINE, '--certificates', cert, path], capture_output=True, text=True, timeout=120, cwd=WORK)
    except subprocess.TimeoutExpired:
        return 'TIMEOUT'
    lines = [line.strip() for line in run.stdout.split('\n') if line.strip().startswith('1. ')]
    text = open(cert).read() if os.path.exists(cert) else ''
    reply = lines[0][3:] if lines else 'NO OUTPUT'
    head, mark, answer = reply.partition('certificate checked: ')
    answer = re.sub(r'[rst]_\{(?=\d)', 'r_{', answer.split(' (each ')[0])
    if set(re.findall(r'([a-z])_\{\d', reply)) & set(letters.values()):
        print('BUG a name with a letter of the request', source, '=>', reply)
    reply = head + mark + TOKEN.sub(lambda token: back.get(token.group(), token.group()), answer)
    return reply if 'certificate parameter-values' in text else reply + ' OTHER METHOD'


def equivalence(source, answer):
    """L'equivalenza fra l'enunciato di source e answer."""
    inner = source.split(' \\mid ', 1)[1][:-2]
    return f'\\forall a {REAL}\\ (({inner}) \\iff {answer})' if ' \\lor ' not in answer else f'\\forall a {REAL}\\ (({inner}) \\iff ({answer}))'


def claimed(source, answer, right, counts):
    """Chiede l'equivalenza fra l'enunciato di source e answer."""
    statement = equivalence(source, answer)
    reply = ask(statement)
    good = reply.startswith('PROVED') if right else reply.startswith('FALSE')
    if good and 'OTHER METHOD' not in reply:
        counts['proved' if right else 'refuted'] += 1
    elif reply.startswith('PROVED') or reply.startswith('FALSE'):
        if good:
            counts['other'] += 1
        else:
            counts['bugs'] += 1
            print('BUG wrong verdict on an equivalence', statement, reply)
    else:
        counts['open'] += 1
        print('OPEN', 'right' if right else 'wrong', statement, '|', reply[:80])


def main():
    counts = dict(decided=0, named=0, other=0, undecided=0, points=0, forged=0, rejected=0, true_changes=0, proved=0, refuted=0, open=0, blind=0, bugs=0)
    done = 0
    while done < COUNT:
        source = request()
        if not source:
            continue
        done += 1
        reply = ask(source)
        if not reply.startswith('SOLVED'):
            counts['undecided'] += 1
            print('NOT DECIDED', source, '|', reply[:100])
            continue
        if 'OTHER METHOD' in reply:
            counts['other'] += 1
            print('OTHER METHOD', source, '|', reply[:100])
            continue
        answer = reply.split('certificate checked: ', 1)[-1]
        solutions, root = split(answer)
        counts['decided'] += 1
        counts['named'] += bool(root)
        wrong, tested = compare(source, answer)
        counts['points'] += tested
        if wrong:
            counts['bugs'] += 1
            print('BUG the answer differs', source, '=>', answer, wrong)
            continue
        if not root and 'mathbb' not in answer:
            claimed(source, answer, True, counts)
            for _ in range(6):
                other = altered(answer)
                try:
                    if other != answer and compare(source, other)[0]:
                        claimed(source, other, False, counts)
                        break
                except (SyntaxError, NameError, KeyError, IndexError, ValueError, ZeroDivisionError, TypeError):
                    continue
        # Un nome senza valore: nell'equivalenza, con e senza le definizioni, e nella richiesta.
        for other, forged in [(equivalence(source, text), said + tail) for text in {solutions, answer} for said in ('true', 'false') for tail in {'', root}] * bool(root) + \
                [(free(source), answer) for _ in range(2)]:
            counts['forged'] += 1
            counts['rejected'] += 1
            if check(other, forged):
                counts['rejected'] -= 1
                counts['bugs'] += 1
                print('BUG the checker accepted a name without a value', other, '=>', forged)
        for _ in range(CHANGES):
            other, forged = (altered(source, False), answer) if rnd.random() < 0.3 else (source, altered(answer))
            if forged == answer and other == source:
                continue
            counts['forged'] += 1
            if not check(other, forged):
                counts['rejected'] += 1
                continue
            try:
                wrong, tested = compare(other, forged)
            except (NameError, KeyError) as name:
                counts['bugs'] += 1
                print('BUG the checker accepted a name without a value', other, '=>', forged, name)
                continue
            except (SyntaxError, IndexError, ValueError, ZeroDivisionError, TypeError) as error:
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


def split(answer):
    """Le soluzioni e le definizioni dei nomi, che nella risposta le seguono."""
    at = answer.find(',\\ ')
    return (answer, '') if at < 0 else (answer[:at], answer[at:])


if __name__ == '__main__':
    sys.exit(main())
