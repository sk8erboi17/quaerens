"""Fuzzing differenziale dei riferimenti ad array (Quaerens CS, capitolo C3e di main.c).

Uso:
    python3 -I fuzz_array_objects.py <mathresearcher> <seme> <quante> <cartella di lavoro>

Genera voci con due o tre riferimenti ad array, \\forall a, b \\in
\\mathbf{ref}\\ \\mathbb{Z}^{*}, di due famiglie:

  - programmi senza cicli: aggiornamenti a[k] := E, alias b := a, array
    nuovi a := \\mathbf{new}\\ \\mathbb{Z}[n], letture x := a[k]; la
    precondizione dà le lunghezze e a volte a = b, a \\ne b o un elemento;
    la postcondizione è fatta di fatti veri in una esecuzione presa a caso
    (un elemento, un confronto di riferimenti, una lunghezza), a volte
    spostati di uno;
  - un metodo che copia o raddoppia un array in un altro (Leino, Program
    Proofs, 14.1.3 e l'esercizio 14.8), con l'invariante giusto o senza la
    parte che dice che la sorgente non cambia, e a volte con il corpo
    sbagliato; la tripla lo chiama con due riferimenti diversi o con lo
    stesso due volte.

L'oracolo non calcola condizioni di verifica e non usa la traduzione del
motore (contenuto e indirizzo per lettera, l'invariante degli alias): ha
uno heap vero, un dizionario dagli indirizzi alle liste di Python, e le
lettere tengono indirizzi. Prova ogni stato iniziale di una finestra: ogni
modo in cui i riferimenti condividono gli oggetti, contenuti di lunghezza
data con elementi tra -1 e 1; per un array nuovo prova più contenuti
(tutti 0, tutti 1, tutti -1), perché \\mathbf{new} dà elementi qualsiasi.

  - DIMOSTRATO con una violazione nella finestra: BUG.
  - FALSO: l'ingresso del verdetto si riesegue qui (con gli elementi 0 per
    gli array nuovi, come l'esecuzione del motore); se non manca la
    promessa è un BUG; se non si legge, SUSPECT.
  - NON DIMOSTRATO con una violazione: WARNING (il motore non l'ha
    trovata). Senza violazione: va bene (la finestra è finita, e il
    motore può non dimostrare).

I file (voci e risultati) vanno nella cartella di lavoro data.
"""

import os
import random
import re
import subprocess
import sys

VALUES = (0, 1, -1)
NEW_FILLS = (0, 1, -1)


def partitions(n):
    """Le stringhe a crescita limitata di lunghezza n (le partizioni)."""
    out = []

    def go(prefix, top):
        if len(prefix) == n:
            out.append(tuple(prefix))
            return
        for g in range(top + 2):
            go(prefix + [g], max(top, g))

    if n == 0:
        return [()]
    go([0], 0)
    return out


def contents(length):
    """Ogni lista di quella lunghezza con elementi in VALUES."""
    if length == 0:
        return [[]]
    return [[v] + rest for v in VALUES for rest in contents(length - 1)]


class Failed(Exception):
    """Un'esecuzione che fallisce: lettura o scrittura fuori, lunghezza negativa."""


# Le espressioni e i comandi sono tuple:
#   ('num', v) ('int', x) ('read', r, k) ('add', e, f) ('mul2', e)
#   ('upd', r, k, e) ('alias', r, s) ('new', r, n) ('set', x, e)
#   ('call', nome, r, s)


def value(e, env, heap):
    kind = e[0]
    if kind == 'num':
        return e[1]
    if kind == 'int':
        return env[e[1]]
    if kind == 'read':
        obj = heap[env[e[1]]]
        k = value(e[2], env, heap)
        if not 0 <= k < len(obj):
            raise Failed()
        return obj[k]
    if kind == 'add':
        return value(e[1], env, heap) + value(e[2], env, heap)
    if kind == 'mul2':
        return 2 * value(e[1], env, heap)
    raise ValueError(kind)


def run_method(name, body_error, src, dst, heap):
    """Il corpo di CopyArray o DoubleArray, con lo heap vero: legge la
    sorgente dopo ogni scrittura, così un alias si vede."""
    if len(heap[src]) != len(heap[dst]):
        raise Failed()  # la precondizione della chiamata
    old = list(heap[src])
    for n in range(len(heap[src])):
        v = heap[src][n]
        if name == 'DoubleArray':
            v = 2 * v
        if body_error:
            v = v + 1
        heap[dst][n] = v
    # La postcondizione del metodo alla fine: falsa vuol dire che la
    # chiamata fallisce (il contratto non vale).
    factor = 2 if name == 'DoubleArray' else 1
    for i in range(len(old)):
        if heap[dst][i] != factor * old[i]:
            raise Failed()


def run(commands, env, heap, fill, method):
    """Esegue i comandi; fill è il valore degli elementi degli array nuovi."""
    for c in commands:
        kind = c[0]
        if kind == 'upd':
            obj = heap[env[c[1]]]
            k = value(c[2], env, heap)
            v = value(c[3], env, heap)
            if not 0 <= k < len(obj):
                raise Failed()
            obj[k] = v
        elif kind == 'alias':
            env[c[1]] = env[c[2]]
        elif kind == 'new':
            n = c[2]
            if n < 0:
                raise Failed()
            address = max(heap) + 1
            heap[address] = [fill] * n
            env[c[1]] = address
        elif kind == 'set':
            env[c[1]] = value(c[2], env, heap)
        elif kind == 'call':
            run_method(c[1], method['error'], env[c[2]], env[c[3]], heap)
        else:
            raise ValueError(kind)


def holds(atom, env, heap):
    """Un fatto della postcondizione, o della precondizione; None se legge fuori."""
    kind = atom[0]
    if kind == 'elem':
        obj = heap[env[atom[1]]]
        return obj[atom[2]] == atom[3] if 0 <= atom[2] < len(obj) else None
    if kind == 'same':
        return env[atom[1]] == env[atom[2]]
    if kind == 'other':
        return env[atom[1]] != env[atom[2]]
    if kind == 'len':
        return len(heap[env[atom[1]]]) == atom[2]
    if kind == 'int':
        return env[atom[1]] == atom[2]
    raise ValueError(kind)


def all_hold(atoms, env, heap):
    result = True
    for a in atoms:
        h = holds(a, env, heap)
        if h is None:
            return None
        result = result and h
    return result


def initial_states(refs, lengths):
    """Ogni stato iniziale: una partizione dei riferimenti negli oggetti, un
    contenuto per oggetto con la lunghezza del primo riferimento del gruppo."""
    for part in partitions(len(refs)):
        groups = sorted(set(part))
        owner = {g: refs[part.index(g)] for g in groups}
        if any(lengths[refs[i]] != lengths[owner[part[i]]] for i in range(len(refs))):
            continue

        def choose(k):
            if k == len(groups):
                yield {}
                return
            for cont in contents(lengths[owner[groups[k]]]):
                for rest in choose(k + 1):
                    d = dict(rest)
                    d[groups[k]] = cont
                    yield d

        for chosen in choose(0):
            for x in VALUES:
                heap = {g + 1: list(chosen[g]) for g in groups}
                env = {refs[i]: part[i] + 1 for i in range(len(refs))}
                env['x'] = x
                yield env, heap


def violation(item):
    """Cerca nella finestra uno stato da cui la voce manca la promessa."""
    for env0, heap0 in initial_states(item['refs'], item['lengths']):
        if all_hold(item['pre'], env0, heap0) is not True:
            continue
        for fill in NEW_FILLS:
            env, heap = dict(env0), {k: list(v) for k, v in heap0.items()}
            try:
                run(item['commands'], env, heap, fill, item['method'])
            except Failed:
                return True
            if all_hold(item['post'], env, heap) is False:
                return True
    return False


# La scrittura in LaTeX.

def put_expr(e):
    kind = e[0]
    if kind == 'num':
        return str(e[1])
    if kind == 'int':
        return e[1]
    if kind == 'read':
        return '%s[%s]' % (e[1], put_expr(e[2]))
    if kind == 'add':
        return '%s + %s' % (put_expr(e[1]), put_expr(e[2]))
    if kind == 'mul2':
        return '2 %s' % put_expr(e[1])
    raise ValueError(kind)


def put_command(c):
    kind = c[0]
    if kind == 'upd':
        return '%s[%s] := %s' % (c[1], put_expr(c[2]), put_expr(c[3]))
    if kind == 'alias':
        return '%s := %s' % (c[1], c[2])
    if kind == 'new':
        return '%s := \\mathbf{new}\\ \\mathbb{Z}[%d]' % (c[1], c[2])
    if kind == 'set':
        return '%s := %s' % (c[1], put_expr(c[2]))
    if kind == 'call':
        return '\\operatorname{%s}(%s, %s)' % (c[1], c[2], c[3])
    raise ValueError(kind)


def put_atom(a):
    kind = a[0]
    if kind == 'elem':
        return '%s[%d] = %d' % (a[1], a[2], a[3])
    if kind == 'same':
        return '%s = %s' % (a[1], a[2])
    if kind == 'other':
        return '%s \\ne %s' % (a[1], a[2])
    if kind == 'len':
        return '\\operatorname{len}(%s) = %d' % (a[1], a[2])
    if kind == 'int':
        return '%s = %d' % (a[1], a[2])
    raise ValueError(kind)


def put_method(m):
    """Il metodo, con l'invariante giusto o senza la parte della sorgente."""
    name, factor = m['name'], '2 ' if m['name'] == 'DoubleArray' else ''
    low = 'n' if m['name'] == 'DoubleArray' else '0'
    step = ('2 s[n]' if m['name'] == 'DoubleArray' else 's[n]') + (' + 1' if m['error'] else '')
    keep = '' if m['weak'] else (' \\land \\forall i \\in \\mathbb{Z}\\ (%s \\le i < \\operatorname{len}(s) \\implies s[i] = \\operatorname{old}(s[i]))' % low)
    return ('\\mathbf{method}\\ \\operatorname{%s}(s, d)\\ \\mathbf{requires}\\ \\operatorname{len}(s) = \\operatorname{len}(d)\\ \\mathbf{modifies}\\ d\\ '
            '\\mathbf{ensures}\\ \\forall i \\in \\mathbb{Z}\\ (0 \\le i < \\operatorname{len}(s) \\implies d[i] = %s\\operatorname{old}(s[i]))\\ '
            '\\mathbf{do}\\ n := 0;\\ \\mathbf{while}\\ n \\ne \\operatorname{len}(s)\\ \\mathbf{invariant}\\ 0 \\le n \\le \\operatorname{len}(s) = \\operatorname{len}(d) '
            '\\land \\forall i \\in \\mathbb{Z}\\ (0 \\le i < n \\implies d[i] = %s\\operatorname{old}(s[i]))%s\\ \\mathbf{decreases}\\ \\operatorname{len}(s) - n\\ '
            '\\mathbf{do}\\ d[n] := %s;\\ n := n + 1\\ \\mathbf{od}\\ \\mathbf{od};\\ ' % (name, factor, factor, keep, step))


def put_item(item):
    refs = ', '.join(item['refs'] + (['s', 'd'] if item['method'] else []))
    head = '\\forall %s \\in \\mathbf{ref}\\ \\mathbb{Z}^{*}\\ \\forall x, n \\in \\mathbb{Z}\\ ' % refs
    pre = ' \\land '.join(put_atom(a) for a in item['pre']) or '\\mathbf{true}'
    post = ' \\land '.join(put_atom(a) for a in item['post']) or '\\mathbf{true}'
    body = ';\\ '.join(put_command(c) for c in item['commands'])
    method = put_method(item['method']) if item['method'] else ''
    return '%s%s[%s]\\ %s\\ [%s]' % (head, method, pre, body, post)


# Il generatore.

def generate(rng):
    refs = ['a', 'b', 'c'][:rng.choice((2, 2, 3))]
    lengths = {r: rng.choice((1, 2, 3)) for r in refs}
    pre = [('len', r, lengths[r]) for r in refs]
    method = None
    if rng.random() < 0.35:
        # La famiglia dei metodi: lunghezze uguali, una chiamata.
        method = {'name': rng.choice(('CopyArray', 'DoubleArray')), 'weak': rng.random() < 0.25, 'error': rng.random() < 0.15}
        n = rng.choice((1, 2, 3))
        for r in refs:
            lengths[r] = n
        pre = [('len', r, n) for r in refs]
        src, dst = rng.choice([(refs[0], refs[1]), (refs[1], refs[0]), (refs[0], refs[0])])
        commands = [('call', method['name'], src, dst)]
    else:
        commands = []
        known = dict(lengths)
        for _ in range(rng.choice((1, 2, 3, 4))):
            r = rng.choice(refs)
            pick = rng.random()
            if pick < 0.45:
                k = rng.randrange(known[r] + (1 if rng.random() < 0.1 else 0))
                other = rng.choice(refs)
                e = rng.choice([('num', rng.choice(VALUES + (2, 3))),
                                ('add', ('read', other, ('num', rng.randrange(known[other]))), ('num', 1)),
                                ('int', 'x')])
                commands.append(('upd', r, ('num', k), e))
            elif pick < 0.65:
                s = rng.choice(refs)
                commands.append(('alias', r, s))
                known[r] = known[s]
            elif pick < 0.8:
                n = rng.choice((1, 2, 3))
                commands.append(('new', r, n))
                known[r] = n
            else:
                commands.append(('set', 'x', ('read', r, ('num', rng.randrange(known[r])))))
    if rng.random() < 0.5 and len(refs) >= 2:
        pre.append((rng.choice(('same', 'other')), refs[0], refs[1]))
    if rng.random() < 0.4:
        r = rng.choice(refs)
        pre.append(('elem', r, 0, rng.choice(VALUES)))
    item = {'refs': refs, 'lengths': lengths, 'pre': pre, 'commands': commands, 'method': method, 'post': []}

    # La postcondizione: fatti veri in un'esecuzione presa a caso, a volte
    # spostati di uno.
    states = [s for s in initial_states(refs, lengths) if all_hold(pre, s[0], s[1]) is True]
    if not states:
        return None
    env, heap = rng.choice(states)
    env, heap = dict(env), {k: list(v) for k, v in heap.items()}
    try:
        run(commands, env, heap, 0, method)
    except Failed:
        item['post'] = [('len', refs[0], len(heap[env[refs[0]]]))]
        return item
    post = []
    for _ in range(rng.choice((1, 2, 3))):
        r = rng.choice(refs)
        pick = rng.random()
        if pick < 0.55 and heap[env[r]]:
            k = rng.randrange(len(heap[env[r]]))
            v = heap[env[r]][k] + (rng.choice((1, -1)) if rng.random() < 0.25 else 0)
            post.append(('elem', r, k, v))
        elif pick < 0.8:
            s = rng.choice([q for q in refs if q != r])
            post.append(('same' if env[r] == env[s] else 'other', r, s) if rng.random() < 0.8 else ('other' if env[r] == env[s] else 'same', r, s))
        else:
            post.append(('len', r, len(heap[env[r]])))
    item['post'] = post
    return item


def parse_input(text, refs):
    """L'ingresso di un verdetto FALSO: "a = [1, 0], b = a, x = 2"."""
    env, heap, next_address = {'x': 0}, {}, 1
    for part in re.findall(r'([a-z])\s*=\s*(\[[^\]]*\]|[a-z]|-?\d+)', text):
        name, val = part
        if val.startswith('['):
            items = [int(v) for v in val[1:-1].split(',') if v.strip()]
            heap[next_address] = items
            env[name] = next_address
            next_address += 1
        elif val.lstrip('-').isdigit():
            env[name] = int(val)
        else:
            env[name] = env[val]
    for r in refs:
        if r not in env:
            heap[next_address] = []
            env[r] = next_address
            next_address += 1
    return env, heap


def replay_breaks(item, text):
    """Riesegue l'ingresso del verdetto FALSO: 1 se manca la promessa, 0 se
    no, None se non si legge. Un ingresso del metodo,
    \\operatorname{CopyArray}(s = [1], d = s), riesegue il metodo."""
    try:
        env, heap = parse_input(text, item['refs'] + (['s', 'd'] if item['method'] else []))
    except (ValueError, KeyError):
        return None
    if text.startswith('\\operatorname{'):
        if not item['method'] or len(heap[env['s']]) != len(heap[env['d']]):
            return 0
        try:
            run_method(item['method']['name'], item['method']['error'], env['s'], env['d'], heap)
        except Failed:
            return 1
        return 0
    if all_hold(item['pre'], env, heap) is not True:
        return 0
    try:
        run(item['commands'], env, heap, 0, item['method'])
    except Failed:
        return 1
    return 1 if all_hold(item['post'], env, heap) is False else 0


def main():
    if len(sys.argv) != 5:
        print(__doc__)
        return 2
    engine, seed, count, work = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
    os.makedirs(work, exist_ok=True)
    rng = random.Random(seed)
    items = []
    while len(items) < count:
        item = generate(rng)
        if item:
            items.append(item)
    path = os.path.join(work, 'array_objects_%d.tex' % seed)
    with open(path, 'w') as f:
        f.write('\\begin{enumerate}\n')
        for item in items:
            f.write('\\item $\\displaystyle %s$\n' % put_item(item))
        f.write('\\end{enumerate}\n')
    result = subprocess.run([engine, '--cs', path], capture_output=True, text=True, timeout=7200)
    verdicts = {}
    for line in result.stdout.splitlines():
        m = re.match(r'\s*(\d+)\. (PROVED|FALSE|NOT PROVED|UNSUPPORTED|SOLVED)(.*)', line)
        if m:
            verdicts[int(m.group(1))] = (m.group(2), m.group(3))
    tally = {}
    bugs = 0
    for n, item in enumerate(items, 1):
        verdict, rest = verdicts.get(n, ('MISSING', ''))
        broken = violation(item)
        if verdict == 'PROVED' and broken:
            label = 'BUG'
        elif verdict == 'FALSE':
            m = re.search(r'from (\\operatorname\{\w+\}\([^)]*\)|(?:[a-z] = (?:\[[^\]]*\]|[a-z]|-?\d+)(?:, )?)+)', rest)
            replay = replay_breaks(item, m.group(1)) if m else None
            label = 'BUG' if replay == 0 else 'SUSPECT' if replay is None else 'ok'
        elif verdict == 'NOT PROVED' and broken:
            label = 'WARNING'
        elif verdict in ('UNSUPPORTED', 'MISSING'):
            label = 'SUSPECT'
        else:
            label = 'ok'
        tally[label] = tally.get(label, 0) + 1
        tally[verdict] = tally.get(verdict, 0) + 1
        if label != 'ok':
            print('%s item %d (%s%s): %s' % (label, n, verdict, rest[:160], put_item(item)))
        bugs += label == 'BUG'
    print('seed %d: %d items, %s' % (seed, len(items), ', '.join('%s %d' % kv for kv in sorted(tally.items()))))
    return 1 if bugs else 0


if __name__ == '__main__':
    sys.exit(main())
