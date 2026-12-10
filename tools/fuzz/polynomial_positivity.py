#!/usr/bin/env python3
"""Controlla prodotti, segni e quozienti con un oracolo razionale indipendente.

Uso: python3 -I polynomial_positivity.py <motore> <checker> <cartella> [--seed S] [--count N]
"""
import argparse
import random
import re
import subprocess
from fractions import Fraction
from pathlib import Path


def main():
    p = argparse.ArgumentParser()
    p.add_argument('engine', type=Path)
    p.add_argument('checker', type=Path)
    p.add_argument('work', type=Path)
    p.add_argument('--seed', type=int, default=71909)
    p.add_argument('--count', type=int, default=80)
    args = p.parse_args()
    args.work.mkdir(parents=True, exist_ok=True)
    rng = random.Random(args.seed)
    cases = []
    # Il segno del prodotto di due razionali e il punto in cui un
    # denominatore si annulla danno un oracolo senza invocare il motore.
    for i in range(args.count):
        k, l, m = (rng.randint(-1, 1) for _ in range(3))
        a, b, c = f'(a-({k}))', f'(b-({l}))', f'(c-({m}))'
        mode = i % 4
        if mode in (0, 1):
            bound = '>' if mode == 0 else r'\ge '
            text = rf'\forall a,b,c\in\mathbb{{R}}\ ({a}{bound}0\land {a}{b}={c}\land {c}\le0\implies {b}\le0)'
            def truth(v, k=k, l=l, m=m, mode=mode):
                x, y, z = v['a']-k, v['b']-l, v['c']-m
                premise = (x > 0 if mode == 0 else x >= 0) and x*y == z and z <= 0
                return not premise or y <= 0
            # Nel caso non stretto: x=0, y=1, z=0.
            point = {'a': Fraction(k), 'b': Fraction(l+1), 'c': Fraction(m)}
        else:
            bound = '>' if mode == 2 else r'\ge '
            text = rf'\forall a,c\in\mathbb{{R}}\ ({a}{bound}0\land {c}\le0\implies \frac{{{c}}}{{{a}}}\le0)'
            def truth(v, k=k, m=m, mode=mode):
                x, z = v['a']-k, v['c']-m
                premise = (x > 0 if mode == 2 else x >= 0) and z <= 0
                return not premise or (x != 0 and z/x <= 0)
            point = {'a': Fraction(k), 'c': Fraction(m)}
        good = mode in (0, 2)
        if not good:
            assert not truth(point)
        cases.append((text, good, truth))
    source = args.work / 'positivity.tex'
    source.write_text('\\begin{enumerate}\n' + ''.join('\\item $\\displaystyle ' + t + '$\n' for t, _, _ in cases) + '\\end{enumerate}\n')
    cert = args.work / 'positivity.cert'
    r = subprocess.run([str(args.engine.resolve()), '--certificates', str(cert), str(source)], capture_output=True, text=True, timeout=120)
    (args.work / 'engine.log').write_text(r.stdout+r.stderr)
    rows = re.findall(r'^\s*\d+\. (.*)$', r.stdout, re.M)
    errors = int(len(rows) != len(cases))
    for i, (row, (_, good, truth)) in enumerate(zip(rows, cases), 1):
        if not row.startswith('PROVED' if good else 'FALSE'):
            print(f'BUG {i}: expected {"PROVED" if good else "FALSE"}, got {row}')
            errors += 1
        elif not good:
            values = {a: Fraction(b) for a,b in re.findall(r'\b([abc]) = (-?\d+(?:/\d+)?)', row)}
            try:
                valid = not truth(values)
            except (KeyError, ValueError, ZeroDivisionError):
                valid = False
            if not valid:
                print(f'BUG {i}: invalid counterexample: {row}')
                errors += 1
    r = subprocess.run([str(args.checker.resolve()), str(cert)], capture_output=True, text=True, timeout=120)
    (args.work / 'checker.log').write_text(r.stdout+r.stderr)
    accepted = r.stdout.count('. ACCEPTED')
    if r.returncode or accepted != len(cases):
        print(f'BUG: checker accepted {accepted} of {len(cases)}')
        errors += 1
    print(f'{"FAIL" if errors else "PASS"}: {len(cases)} cases, {sum(c[1] for c in cases)} true, {sum(not c[1] for c in cases)} false, {accepted} certificates, seed {args.seed}')
    return int(bool(errors))


if __name__ == '__main__':
    raise SystemExit(main())
