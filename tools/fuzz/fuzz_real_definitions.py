"""Successioni, funzioni e insiemi qualsiasi: verdetti e certificati contro un oracolo che non chiama il programma.

Uso: python3 -I fuzz_real_definitions.py <eseguibile> <verificatore> <seme> <quanti> <cartella>

Si generano <quanti> enunciati di tre famiglie, ciascuna col proprio oracolo.

  - Limiti (algebra): da a_n -> L e b_n -> M si afferma il limite di
    un'espressione a caso con somme, prodotti, quozienti e valori assoluti.
    L'oracolo valuta con frazioni esatte il limite affermato e l'espressione
    con a = L e b = M in molti punti: se differiscono in uno, l'enunciato è
    falso (bastano due successioni costanti); se coincidono in tutti e i
    denominatori non possono annullarsi, è vero.
  - Proprietà di successioni e di funzioni: da una o due proprietà (limitata,
    crescente, di Cauchy, continua, lipschitziana, ...) se ne afferma un'altra.
    L'oracolo ha una tabella di oggetti concreti, di cui sono note tutte le
    proprietà: un oggetto con le ipotesi e senza la tesi dice che
    l'enunciato è falso. Una lista di teoremi elementari, chiusa per
    composizione, dice che è vero. Se nessuna delle due decide, non si giudica.
  - Certificati: quelli accettati si presentano al verificatore con un
    enunciato falso della stessa famiglia, e con un passo o un numero cambiati
    e l'enunciato falso. Non devono passare mai.

BUG: dimostrato un falso, smentito un vero, accettato un certificato per un
enunciato falso o col verdetto opposto. Un verdetto NOT PROVED è ammesso e si
conta come aperto.
"""
import random
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction as Q
from pathlib import Path

# --- Limiti ------------------------------------------------------------------

def expression(r, depth):
    """Un'espressione in a e b: (LaTeX con i nomi {a} e {b}, valore, denominatori da supporre non nulli)."""
    kind = r.random()
    if depth == 0 or kind < 0.25:
        if r.random() < 0.75:
            k = r.randrange(2)
            return ('{a}', '{b}')[k], (lambda a, b, k=k: (a, b)[k]), []
        c = r.choice([-3, -2, -1, 1, 2, 3])
        return ('(%d)' % c if c < 0 else str(c)), (lambda a, b, c=c: Q(c)), []
    x, f, p = expression(r, depth - 1)
    y, g, q = expression(r, depth - 1)
    if kind < 0.50:
        return '(%s+%s)' % (x, y), (lambda a, b: f(a, b) + g(a, b)), p + q
    if kind < 0.62:
        return '(%s-%s)' % (x, y), (lambda a, b: f(a, b) - g(a, b)), p + q
    if kind < 0.84:
        return '(%s%s)' % (x, y) if not y[0].isdigit() else '(%s(%s))' % (x, y), (lambda a, b: f(a, b) * g(a, b)), p + q
    if kind < 0.92:
        return '|%s|' % x, (lambda a, b: abs(f(a, b))), p
    k = r.randrange(2)
    return r'\frac{%s}{%s}' % (x, ('{a}', '{b}')[k]), (lambda a, b, k=k: f(a, b) / (a, b)[k]), p + [k]

def limit_statement(r):
    e, f, down = expression(r, 2)
    claimed, g = e, f
    if r.random() < 0.5:   # un limite sbagliato, o a volte ancora giusto
        other, h, extra = expression(r, 2)
        if not extra:
            claimed, g = other, h
    points = [(Q(r.randint(-9, 9), r.randint(1, 4)), Q(r.randint(-9, 9), r.randint(1, 4))) for _ in range(60)] + [(Q(1), Q(2)), (Q(-1), Q(1)), (Q(-2), Q(-3))]
    points = [p for p in points if p[0] and p[1]]
    truth = all(f(*p) == g(*p) for p in points)
    guards = ''.join(r'\land %s\ne0' % 'LM'[k] for k in sorted(set(down)))
    fill = lambda t, a, b: t.replace('{a}', a).replace('{b}', b)
    if r.random() < 0.6:
        text = (r'\forall a,b\in\mathbb{R}^{\mathbb{N}}\ \forall L,M\in\mathbb{R}\ (\lim_{n\to\infty}a_n=L\land\lim_{n\to\infty}b_n=M%s\implies\lim_{n\to\infty}%s=%s)'
                % (guards, fill(e, 'a_n', 'b_n'), fill(claimed, 'L', 'M')))
    else:
        text = (r'\forall f,g\colon\mathbb{R}\to\mathbb{R}\ \forall c,L,M\in\mathbb{R}\ (\lim_{x\to c}f(x)=L\land\lim_{x\to c}g(x)=M%s\implies\lim_{x\to c}%s=%s)'
                % (guards, fill(e, 'f(x)', 'g(x)'), fill(claimed, 'L', 'M')))
    return text, truth

# --- Proprietà ----------------------------------------------------------------

E = r'\forall \varepsilon\in\mathbb{R}^{+}\ \exists N\in\mathbb{N}\ '
SEQUENCE = {
    'bounded': r'\exists K\in\mathbb{R}\ \forall n\in\mathbb{N}\ (|a_n|\le K)',
    'above': r'\exists K\in\mathbb{R}\ \forall n\in\mathbb{N}\ (a_n\le K)',
    'up': r'\forall n\in\mathbb{N}\ (a_n\le a_{n+1})',
    'down': r'\forall n\in\mathbb{N}\ (a_{n+1}\le a_n)',
    'positive': r'\forall n\in\mathbb{N}\ (a_n>0)',
    'null': r'\lim_{n\to\infty}a_n=0',
    'converges': r'\exists L\in\mathbb{R}\ (\lim_{n\to\infty}a_n=L)',
    'infinite': r'\lim_{n\to\infty}a_n=+\infty',
    'cauchy': E + r'\forall m,n\in\mathbb{N}\ (m\ge N\land n\ge N\implies|a_m-a_n|<\varepsilon)',
    'steps': r'\lim_{n\to\infty}(a_{n+1}-a_n)=0',
    'evens': r'\exists L\in\mathbb{R}\ (\lim_{n\to\infty}a_{2n}=L)',
    'absolute': r'\lim_{n\to\infty}|a_n|=0',
    'square': r'\lim_{n\to\infty}a_n^2=0',
    'eventually': r'\exists N\in\mathbb{N}\ \forall n\in\mathbb{N}\ (n\ge N\implies a_n>0)',
    'often': r'\forall N\in\mathbb{N}\ \exists n\in\mathbb{N}\ (n\ge N\land a_n>0)',
    'inverse': r'\lim_{n\to\infty}\frac{1}{a_n}=0',
}
# Gli oggetti concreti, con tutte e sole le proprietà che hanno.
SEQUENCES = {
    '0': 'bounded above up down null converges cauchy steps evens absolute square',
    '1': 'bounded above up down positive converges cauchy steps evens eventually often',
    '-1': 'bounded above up down converges cauchy steps evens',
    '1/n': 'bounded above down positive null converges cauchy steps evens absolute square eventually often',
    '-1/n': 'bounded above up null converges cauchy steps evens absolute square',
    '(-1)^n/n': 'bounded above null converges cauchy steps evens absolute square often',
    '1-1/n': 'bounded above up converges cauchy steps evens eventually often',
    '(-1)^n': 'bounded above evens often',
    '2+(-1)^n': 'bounded above positive evens eventually often',
    'n': 'up positive infinite eventually often inverse',
    '-n': 'above down inverse',
    '(-1)^n n': 'often inverse',
    'n on evens, 1 on odds': 'positive eventually often',
    '0 on evens, n on odds': 'evens often',
    'harmonic sum': 'up positive infinite steps eventually often inverse',
    '1-n': 'above down inverse',
    'n on evens, 1/n on odds': 'positive eventually often',
}
SEQUENCE_RULES = [
    ('converges', 'bounded'), ('converges', 'cauchy'), ('cauchy', 'converges'), ('null', 'converges'), ('null', 'absolute'), ('absolute', 'null'),
    ('null', 'square'), ('square', 'null'), ('bounded', 'above'), ('converges', 'steps'), ('converges', 'evens'), ('positive', 'eventually'),
    ('eventually', 'often'), ('infinite', 'eventually'), ('infinite', 'inverse'), ('above up', 'converges'), ('down positive', 'converges'), ('down', 'above'),
]
C = r'\forall \varepsilon\in\mathbb{R}^{+}\ \exists\delta\in\mathbb{R}^{+}\ '
FUNCTION = {
    'at zero': C + r'\forall x\in\mathbb{R}\ (|x|<\delta\implies|f(x)-f(0)|<\varepsilon)',
    'continuous': r'\forall u\in\mathbb{R}\ ' + C + r'\forall x\in\mathbb{R}\ (|x-u|<\delta\implies|f(x)-f(u)|<\varepsilon)',
    'uniform': C + r'\forall x,y\in\mathbb{R}\ (|x-y|<\delta\implies|f(x)-f(y)|<\varepsilon)',
    'lipschitz': r'\exists K\in\mathbb{R}\ \forall x,y\in\mathbb{R}\ (|f(x)-f(y)|\le K|x-y|)',
    'bounded': r'\exists K\in\mathbb{R}\ \forall x\in\mathbb{R}\ (|f(x)|\le K)',
    'limit': r'\exists L\in\mathbb{R}\ (\lim_{x\to 0}f(x)=L)',
    'derivative': r'\exists D\in\mathbb{R}\ (\lim_{h\to 0}\frac{f(h)-f(0)}{h}=D)',
    'monotone': r'\forall x,y\in\mathbb{R}\ (x\le y\implies f(x)\le f(y))',
    'odd': r'\forall x\in\mathbb{R}\ (f(-x)=-f(x))',
    'even': r'\forall x\in\mathbb{R}\ (f(-x)=f(x))',
    'zero': r'f(0)=0',
    'nonnegative': r'\forall x\in\mathbb{R}\ (f(x)\ge0)',
}
FUNCTIONS = {
    '0': ' '.join(k.replace(' ', '_') for k in FUNCTION),
    '1': 'at_zero continuous uniform lipschitz bounded limit derivative monotone even nonnegative',
    'x': 'at_zero continuous uniform lipschitz limit derivative monotone odd zero',
    'x+1': 'at_zero continuous uniform lipschitz limit derivative monotone',
    'x^2': 'at_zero continuous limit derivative even zero nonnegative',
    '|x|': 'at_zero continuous uniform lipschitz limit even zero nonnegative',
    'sign': 'bounded monotone odd zero',
    'step 1 for x>=0': 'bounded monotone nonnegative',
    '1 at 0 only': 'bounded limit even nonnegative',
    '-1 at 0 only': 'bounded limit even',
    '1/x': 'odd zero',
    'x for x<1, x+1 after': 'at_zero limit derivative monotone zero',
    'x^2 for x>0, 0 before': 'at_zero continuous limit derivative monotone zero nonnegative',
}
FUNCTION_RULES = [
    ('lipschitz', 'uniform'), ('uniform', 'continuous'), ('continuous', 'at zero'), ('at zero', 'limit'), ('derivative', 'at zero'), ('odd', 'zero'),
    ('zero monotone even', 'nonnegative'),
]

def closure(start, rules):
    known = set(start)
    while True:
        new = {b for a, b in rules if all(x in known for x in split(a))} - known
        if not new:
            return known
        known |= new

def split(names):
    """Le proprietà nominate da una regola: 'at zero' è una sola."""
    return [w.replace('_', ' ') for w in names.replace('at zero', 'at_zero').split()]

def property_statement(r):
    table, objects, rules, head = ((SEQUENCE, SEQUENCES, SEQUENCE_RULES, r'\forall a\in\mathbb{R}^{\mathbb{N}}\ ') if r.random() < 0.6 else
                                   (FUNCTION, FUNCTIONS, FUNCTION_RULES, r'\forall f\colon\mathbb{R}\to\mathbb{R}\ '))
    hypotheses = r.sample(sorted(table), r.choice([1, 1, 2]))
    goal = r.choice([k for k in sorted(table) if k not in hypotheses])
    truth = None
    for has in objects.values():
        has = set(split(has))
        if all(h in has for h in hypotheses) and goal not in has:
            truth = False
    if goal in closure(hypotheses, rules):
        assert truth is None, (hypotheses, goal)
        truth = True
    text = head + '(' + r'\land '.join('(%s)' % table[h] for h in hypotheses) + r'\implies (%s))' % table[goal]
    return text, truth

# --- Il programma ---------------------------------------------------------------

def run(program, folder, statements):
    source = folder / 'statements.tex'
    source.write_text('\\begin{enumerate}\n' + ''.join('\\item $\\displaystyle %s$\n' % s for s, _ in statements) + '\\end{enumerate}\n')
    certificates = folder / 'statements.cert'
    out = subprocess.run([program, '--certificates', certificates, source], capture_output=True, text=True, stdin=subprocess.DEVNULL, cwd=folder).stdout
    verdicts = dict((int(n), v) for n, v in re.findall(r'^\s*(\d+)\. (PROVED|FALSE|NOT PROVED|UNSUPPORTED)', out, re.M))
    text = certificates.read_text() if certificates.exists() else ''
    owned = {}
    for m in re.finditer(r'^certificate epsilon\nversion 1\nsource-bytes \d+\n(?:\\displaystyle )?(.*)\nclaim (\w+)\n(proof\n(?:.*\n)*?end\n)', text, re.M):
        owned[m[1]] = (m[2], m[3])
    return verdicts, owned

def accepted(checker, folder, name, source, claim, proof):
    file = folder / ('%s.cert' % name)
    file.write_text('certificate epsilon\nversion 1\nsource-bytes %d\n%s\nclaim %s\n%s' % (len(source), source, claim, proof))
    out = subprocess.run([checker, file], capture_output=True, text=True, stdin=subprocess.DEVNULL)
    file.unlink()
    return out.returncode == 0

def disturbed(r, proof):
    """La stessa dimostrazione con un numero o una riga cambiati."""
    lines = proof.split('\n')
    k = r.randrange(1, max(2, len(lines) - 2))
    if r.random() < 0.25:
        del lines[k]
    else:
        numbers = list(re.finditer(r'\d+', lines[k]))
        if numbers:
            m = r.choice(numbers)
            lines[k] = lines[k][:m.start()] + str(max(0, int(m[0]) + r.choice([-2, -1, 1, 2]))) + lines[k][m.end():]
    return '\n'.join(lines)

def main():
    program, checker, seed, count, folder = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), Path(sys.argv[5])
    program, checker = str(Path(program).resolve()), str(Path(checker).resolve())
    folder.mkdir(parents=True, exist_ok=True)
    folder = folder.resolve()
    r = random.Random(seed)
    statements, seen = [], set()
    while len(statements) < count:
        s = limit_statement(r) if r.random() < 0.5 else property_statement(r)
        if s[1] is not None and s[0] not in seen:
            seen.add(s[0])
            statements.append(s)
    tally, bugs = {}, 0
    chunks = [statements[i:i + 25] for i in range(0, count, 25)]
    def work(k):
        inside = folder / ('part%d' % k)
        inside.mkdir(exist_ok=True)
        return run(program, inside, chunks[k])
    with ThreadPoolExecutor(2) as pool:
        answers = list(pool.map(work, range(len(chunks))))
    owned = {}
    for chunk, (verdicts, certificates) in zip(chunks, answers):
        owned.update(certificates)
        for i, (text, truth) in enumerate(chunk, 1):
            v = verdicts.get(i, 'none')
            tally[(truth, v)] = tally.get((truth, v), 0) + 1
            if (v == 'PROVED' and not truth) or (v == 'FALSE' and truth) or v == 'none':
                bugs += 1
                print('BUG', v, 'oracle', truth, text)
    # I certificati, presentati per enunciati di cui l'oracolo sa il contrario.
    truths = dict(statements)
    tried = passed = 0
    for source, (claim, proof) in sorted(owned.items()):
        holds = claim == 'true'
        if source not in truths:
            continue
        if accepted(checker, folder, 'c', source, claim, proof):
            passed += 1
        else:
            bugs += 1
            print('BUG the checker alone refuses the certificate of', source)
        opposite = [s for s, t in statements if t != holds]
        for _ in range(3):
            other = r.choice(opposite + [source]) if opposite else source
            wrong = claim if other != source else ('false' if holds else 'true')
            for p in (proof, disturbed(r, proof)):
                tried += 1
                if accepted(checker, folder, 'c', other, wrong, p):
                    bugs += 1
                    print('BUG a certificate is accepted for', other, wrong)
    for key in sorted(tally, key=str):
        print('oracle %-5s %-12s %d' % (key[0], key[1], tally[key]))
    print('%d statements, %d certificates accepted, %d forgeries tried, %d BUG' % (count, passed, tried, bugs))
    return 1 if bugs else 0

if __name__ == '__main__':
    sys.exit(main())
