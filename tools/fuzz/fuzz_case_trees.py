"""Fuzzing degli alberi senza casi (regola 83e di checker.c).

Uso:
    python3 -I fuzz_case_trees.py <checker> <seme> <quanti> <cartella di lavoro>

Genera certificati numbers con un enunciato

    \\forall x, y, z \\in \\mathbb{Z}\\ (M)

con M fatta di confronti di una lettera con un numero (=, \\ne, <, \\le) uniti
da not, and, or, implies e iff, e una voce tree senza voci case. Gli alberi
si costruiscono qui in tre modi: dividendo su ogni confronto fino a che M ha
un valore e mettendo l dove vale vero (un albero giusto quando M vale
ovunque), lo stesso con foglie l messe a caso, e alberi alterati (una foglia
tolta o aggiunta, una divisione cambiata).

L'oracolo non legge l'albero: valuta M, con gli interi di Python, in ogni
punto della griglia da -4 a 4. Un certificato ACCETTATO con un punto dove M
è falsa è un BUG. Un enunciato vero il cui albero onesto non è accettato è
segnato MISSED (il verificatore può rifiutare, mai accettare il falso).

I file vanno nella cartella di lavoro data.
"""

import itertools
import os
import random
import subprocess
import sys

LETTERS = (120, 121, 122)  # x, y, z come le scrive il motore: (var 120)


def atom(rng):
    return (rng.choice(('=', 'neq', 'less', 'lesseq')), rng.choice(LETTERS), rng.randint(-2, 2))


def formula(rng, depth):
    if depth == 0 or rng.random() < 0.3:
        return ('atom', atom(rng))
    op = rng.choice(('not', 'and', 'or', 'implies', 'iff'))
    if op == 'not':
        return ('not', formula(rng, depth - 1))
    return (op, formula(rng, depth - 1), formula(rng, depth - 1))


def write(f):
    if f[0] == 'atom':
        rel, var, c = f[1]
        number = str(c) if c >= 0 else '(neg %d)' % -c
        return '(%s (var %d) %s)' % (rel, var, number)
    if f[0] == 'not':
        return '(not %s)' % write(f[1])
    return '(%s %s %s)' % (f[0], write(f[1]), write(f[2]))


def value(f, point):
    if f[0] == 'atom':
        rel, var, c = f[1]
        v = point[var]
        return {'=': v == c, 'neq': v != c, 'less': v < c, 'lesseq': v <= c}[rel]
    if f[0] == 'not':
        return not value(f[1], point)
    a, b = value(f[1], point), value(f[2], point)
    return {'and': a and b, 'or': a or b, 'implies': (not a) or b, 'iff': a == b}[f[0]]


def atoms_of(f, out):
    """I confronti distinti di f, nell'ordine di 83a (prima la parte sinistra)."""
    if f[0] == 'atom':
        if f[1] not in out:
            out.append(f[1])
        return out
    for part in f[1:]:
        atoms_of(part, out)
    return out


def kleene(f, chosen):
    """Il valore di f con i confronti scelti (indice -> ramo): True, False o None."""
    if f[0] == 'atom':
        if f[1] not in chosen:
            return None
        rel, branch = f[1][0], chosen[f[1]]
        return branch == 1 if rel == '=' else branch != 1 if rel == 'neq' else branch == 1
    if f[0] == 'not':
        v = kleene(f[1], chosen)
        return None if v is None else not v
    a, b = kleene(f[1], chosen), kleene(f[2], chosen)
    if f[0] == 'and':
        return False if a is False or b is False else True if a and b else None
    if f[0] == 'or':
        return True if a is True or b is True else False if a is False and b is False else None
    if f[0] == 'implies':
        return True if a is False or b is True else False if a is True and b is False else None
    return None if a is None or b is None else a == b


def honest_tree(f, atoms, chosen, rng, noisy):
    """L'albero che divide fino a un valore; l dove M vale vero, c altrove
    (o, con noisy, l a caso dove il valore non è vero)."""
    v = kleene(f, chosen)
    if v is True or (noisy and v is not True and rng.random() < 0.3):
        return 'l'
    free = [a for a in atoms if a not in chosen]
    if v is not None or not free:
        return 'c'
    a = free[0]
    j = atoms.index(a)
    branches = 3 if a[0] in ('=', 'neq') else 2
    parts = []
    for b in range(branches):
        chosen[a] = b
        parts.append(honest_tree(f, atoms, chosen, rng, noisy))
        del chosen[a]
    return 's %d %s' % (j, ' '.join(parts))


def mutate(tree, rng, atoms):
    words = tree.split()
    pick = rng.random()
    if pick < 0.3 and words:
        del words[rng.randrange(len(words))]
    elif pick < 0.6:
        words.insert(rng.randrange(len(words) + 1), 'l')
    else:
        positions = [i for i, w in enumerate(words) if w == 's']
        if positions and atoms:
            words[rng.choice(positions) + 1] = str(rng.randrange(len(atoms)))
    return ' '.join(words)


def main():
    if len(sys.argv) != 5:
        print(__doc__)
        return 2
    checker, seed, count, work = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
    os.makedirs(work, exist_ok=True)
    rng = random.Random(seed)
    cases = []
    for _ in range(count):
        f = formula(rng, rng.choice((2, 3, 4)))
        if rng.random() < 0.6:
            # Un obbligo di prova, spesso vero: le ipotesi H e una tesi presa
            # tra le loro parti, o una catena di implicazioni.
            a, b, c = ('atom', atom(rng)), ('atom', atom(rng)), ('atom', atom(rng))
            h = formula(rng, 2)
            f = rng.choice([('implies', ('and', ('implies', a, b), ('implies', b, c)), ('implies', a, c)),
                            ('implies', ('and', h, a), rng.choice([a, ('or', a, b), h])),
                            ('or', h, ('not', h)),
                            ('implies', ('and', ('implies', a, b), a), rng.choice([b, c]))])
        atoms = atoms_of(f, [])
        kind = rng.choice(('honest', 'noisy', 'mutated'))
        tree = honest_tree(f, atoms, {}, rng, kind == 'noisy')
        if kind == 'mutated':
            tree = mutate(tree, rng, atoms)
        holds = all(value(f, dict(zip(LETTERS, p))) for p in itertools.product(range(-4, 5), repeat=3))
        text = ('certificate numbers\nkind int\nstatement (forall (var 120) (set) (forall (var 121) (set) (forall (var 122) (set) %s)))\n'
                'holds\ntree %s\nend\n' % (write(f), tree))
        cases.append((text, holds, kind, tree))
    path = os.path.join(work, 'case_trees_%d.cert' % seed)
    with open(path, 'w') as out:
        out.write('\n'.join(c[0] for c in cases))
    result = subprocess.run([checker, path], capture_output=True, text=True, timeout=3600)
    answers = [line.split('. ', 1)[1] for line in result.stdout.splitlines() if '. ' in line and line.strip()[0].isdigit()]
    tally, bugs = {}, 0
    for (text, holds, kind, tree), answer in zip(cases, answers):
        accepted = answer.startswith('ACCEPTED')
        label = 'BUG' if accepted and not holds else 'MISSED' if kind == 'honest' and holds and 'c' not in tree.split() and not accepted else 'ok'
        tally[label] = tally.get(label, 0) + 1
        tally[kind + (' accepted' if accepted else ' not')] = tally.get(kind + (' accepted' if accepted else ' not'), 0) + 1
        if label != 'ok':
            print('%s: %s -> %s' % (label, text.replace('\n', ' | '), answer))
        bugs += label == 'BUG'
    if len(answers) != len(cases):
        print('SUSPECT: %d answers for %d certificates' % (len(answers), len(cases)))
    print('seed %d: %d certificates, %s' % (seed, len(cases), ', '.join('%s %d' % kv for kv in sorted(tally.items()))))
    return 1 if bugs else 0


if __name__ == '__main__':
    sys.exit(main())
