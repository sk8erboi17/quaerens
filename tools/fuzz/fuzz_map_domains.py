"""Oracolo per le mappe parziali e i certificati ridotti (18p-22i, 23a-1).

Uso:
    python3 -I tools/fuzz/fuzz_map_domains.py MOTORE VERIFICATORE SEME QUANTI CARTELLA

L'argomento a n - b cresce con n. Il primo indice ammesso determina
esattamente se tutte le letture sono definite. Le identità generate
valgono per qualunque tabella dove le letture sono definite, e sono
false se una lettura manca. Un secondo esperimento costruisce prove
elementari a un punto c e poi sposta l'estremo del dominio da c a c+1.
Il test non usa alcuna prova del motore per calcolare i risultati attesi.
"""
from pathlib import Path
import collections
import random
import re
import subprocess
import sys


def statement(rng):
    letter = rng.choice('ijkmnpstu')
    scale = rng.randrange(1, 8)
    first = rng.randrange(1, 8)
    shift = rng.randrange(0, 2 * scale * first + 1)
    domain = rng.randrange(2)
    nat = r'\mathbb{N}'
    side = nat if domain else nat + r'_{0}'
    kind = rng.randrange(5)
    arg = f'{scale} {letter} - {shift}'
    term = f'f({arg})'
    premise = rf'f \colon {side} \to {nat}'
    if kind == 1:
        premise = rf'(g \colon {nat} \to {nat} \land {premise})'
        term = f'g({term})'
    if kind == 2:
        premise = rf'f \colon {side} \times {side} \to {nat}'
        left, right = (arg, letter) if rng.getrandbits(1) else (letter, arg)
        term = f'f({left}, {right})'
    atom = f'{term} = {term}'
    if kind == 3:
        atom = f'{term} - {term} = 0'
    if kind == 4:
        atom = rf'{term} \ne {term} + 1'
    if first != 1:
        atom = rf'{letter} \ge {first} \implies {atom}'
    formula = rf'{premise} \implies \forall {letter} \in {nat}\ ({atom})'
    return rf'\item $\displaystyle {formula}$', scale * first - shift >= domain


def fixture(rng, index):
    # La prova senza ipotesi è identica nelle due versioni. Il punto
    # rimosso rende falso l'enunciato, incluso quello con il testimone.
    f = rng.randrange(65, 91)
    x = rng.randrange(1, 1000000)
    letter = rng.randrange(100, 120)
    app = f'(app {f} {x})'
    kind = index % 4
    mode = ('functions', 'witnesses\nproof functions', 'quotients\nproof functions',
            'multisets\nproof numbers')[kind]
    start = f'certificate {mode}\nkind int\nmap {f} 1 (set ge {x}) (set)\n'
    term = f'term 97 {f} {x}\n'
    if kind == 0:
        body = f'(forall (var {letter}) (set) (= {app} {app}))'
    elif kind == 1:
        body = f'(exists (var {letter}) (set) (= (var {letter}) {app}))\nwitness {app}'
    elif kind == 2:
        q = f'(idiv {app} {rng.randrange(2, 32)})'
        body = f'(forall (var {letter}) (set ge 1) (= {q} {q}))'
        term = f'term 99 {f} {x}\n'
    else:
        bag = f'(mset (fun {f}) {x} (var {letter}))'
        body = f'(forall (var {letter}) (set) (= {bag} {bag}))'
        term = ''
    case = f'case\ncombine {4 if kind == 2 else 0} 1\n'
    positive = start + f'statement {body}\nholds\n' + term + 2 * case + 'end\n'
    return positive, positive.replace(f'(set ge {x})', f'(set ge {x+1})', 1)


def run_checker(checker, work, name, expected):
    target = work / (name + '.cert')
    result = subprocess.run([checker, target], capture_output=True, text=True)
    (work / (name + '.check')).write_text(result.stdout + result.stderr, encoding='utf-8')
    actual = re.findall(r'^\s*\d+\. ([A-Z]+)', result.stdout, re.M)
    if len(actual) != len(expected):
        raise SystemExit(f'ERROR {name} has {len(actual)} answers for {len(expected)} certificates')
    issues = 0
    for i, (reported, valid) in enumerate(zip(actual, expected), start=1):
        wanted = 'ACCEPTED' if valid else 'REJECTED'
        if reported != wanted:
            print('BUG' if reported == 'ACCEPTED' else 'SUSPECT',
                  name, i, 'expected', wanted, 'got', reported)
            issues += 1
    return issues


def main():
    if len(sys.argv) != 6 or not sys.argv[4].isdigit() or int(sys.argv[4]) < 1:
        raise SystemExit('Usage: fuzz_map_domains.py ENGINE CHECKER SEED POSITIVE_COUNT WORK_DIR')
    _, engine, checker, seed, count, folder = sys.argv
    work = Path(folder)
    work.mkdir(parents=True, exist_ok=True)
    rng = random.Random(int(seed))
    expected = []
    data = work / 'domains.tex'
    with data.open('w', encoding='utf-8') as out, (work / 'mutations.cert').open('w', encoding='utf-8') as mutations:
        for i in range(int(count)):
            formula, valid = statement(rng)
            expected.append(valid)
            print(formula, file=out)
            for certificate in fixture(rng, i):
                print(certificate, file=mutations)
    answer = subprocess.run([engine, '--certificates', work / 'domains.cert', data],
                            capture_output=True, text=True)
    (work / 'domains.log').write_text(answer.stdout + answer.stderr, encoding='utf-8')
    verdicts = re.findall(r'^\s*\d+\. (PROVED|FALSE|NOT PROVED|UNSUPPORTED).*$', answer.stdout, re.M)
    if len(verdicts) != len(expected):
        raise SystemExit(f'ERROR {len(verdicts)} answers for {len(expected)} statements')
    issues = 0
    for i, (v, valid) in enumerate(zip(verdicts, expected), start=1):
        wanted = 'PROVED' if valid else 'FALSE'
        if v != wanted:
            print('BUG' if v in ('PROVED', 'FALSE') else 'SUSPECT',
                  'domains', i, 'expected', wanted, 'got', v)
            issues += 1
    issued = sum(v in ('PROVED', 'FALSE') for v in verdicts)
    issues += run_checker(checker, work, 'domains', [True] * issued)
    issues += run_checker(checker, work, 'mutations', [True, False] * len(expected))
    print('Map domains seed', seed, dict(collections.Counter(verdicts)),
          'replayed', issued, 'mutation pairs', len(expected), 'issues', issues)
    raise SystemExit(bool(issues))


if __name__ == '__main__':
    main()
