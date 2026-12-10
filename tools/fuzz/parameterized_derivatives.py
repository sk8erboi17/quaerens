#!/usr/bin/env python3
"""Controlla derivate polinomiali parametriche con coefficienti razionali esatti.

Uso: python3 -I parameterized_derivatives.py <motore> <checker> <cartella> [--seed S] [--count N]
"""
import argparse
import math
import random
import re
import subprocess
from fractions import Fraction
from pathlib import Path


def polynomial(terms):
    # Ogni monomio contiene un coefficiente intero e tre esponenti (a,b,x).
    return '+'.join(f'({c})' + ''.join(v if n == 1 else f'{v}^{{{n}}}'
                                      for v, n in zip('abx', powers) if n)
                    for c, powers in terms) or '0'


def evaluate(terms, point):
    return sum((c * math.prod(point[v] ** n for v, n in zip('abx', powers))
                for c, powers in terms), Fraction(0))


def main():
    p = argparse.ArgumentParser()
    p.add_argument('engine', type=Path)
    p.add_argument('checker', type=Path)
    p.add_argument('work', type=Path)
    p.add_argument('--seed', type=int, default=27106)
    p.add_argument('--count', type=int, default=100)
    args = p.parse_args()
    args.work.mkdir(parents=True, exist_ok=True)
    rng = random.Random(args.seed)
    cases = []
    for i in range(args.count):
        order = rng.randint(1, 3)
        terms = [(rng.choice([-3,-2,-1,1,2,3]), (rng.randrange(3),rng.randrange(2),rng.randint(order,4)))
                 for _ in range(3)]
        # Oracolo indipendente: d^k(x^n)/dx^k = n!/(n-k)! x^(n-k).
        derivative = [(c*math.prod(range(n-order+1,n+1)), (a,b,n-order))
                      for c,(a,b,n) in terms if n >= order]
        wrong = i % 2 == 1
        shift = rng.choice([-3,-2,-1,1,2,3]) if wrong else 0
        claim = derivative + ([(shift,(0,0,0))] if wrong else [])
        # Tutti i coefficienti sono polinomiali: il dominio e' tutto R^3.
        sign = r'\frac{d}{dx}' if order == 1 else rf'\frac{{d^{{{order}}}}}{{dx^{{{order}}}}}'
        text = rf'\forall a,b,x\in\mathbb{{R}}\ ({sign}({polynomial(terms)})={polynomial(claim)})'
        cases.append((text, not wrong, derivative, claim))
    source = args.work / 'derivatives.tex'
    source.write_text('\\begin{enumerate}\n' + ''.join('\\item $\\displaystyle ' + t + '$\n' for t, *_ in cases) + '\\end{enumerate}\n')
    cert = args.work / 'derivatives.cert'
    result = subprocess.run([str(args.engine.resolve()), '--certificates', str(cert), str(source)], capture_output=True, text=True, timeout=120)
    (args.work / 'engine.log').write_text(result.stdout + result.stderr)
    rows = re.findall(r'^\s*\d+\. (.*)$', result.stdout, re.M)
    errors = int(len(rows) != len(cases))
    if errors:
        print(f'BUG: {len(rows)} verdicts for {len(cases)} cases')
    for i,(row,(_,good,derivative,claim)) in enumerate(zip(rows,cases),1):
        if not row.startswith('PROVED' if good else 'FALSE'):
            print(f'BUG {i}: expected {"PROVED" if good else "FALSE"}, got {row}')
            errors += 1
        elif good and 'certificate checked' not in row:
            print(f'BUG {i}: missing checked certificate: {row}')
            errors += 1
        elif not good:
            point = {a:Fraction(b) for a,b in re.findall(r'\b([abx]) = (-?\d+(?:/\d+)?)',row)}
            if set(point) != set('abx') or evaluate(derivative,point) == evaluate(claim,point):
                print(f'BUG {i}: invalid counterexample: {row}')
                errors += 1
    result = subprocess.run([str(args.checker.resolve()),str(cert)],capture_output=True,text=True,timeout=120)
    (args.work / 'checker.log').write_text(result.stdout+result.stderr)
    accepted = result.stdout.count('. ACCEPTED')
    proved = sum(c[1] for c in cases)
    if result.returncode or accepted != proved:
        print(f'BUG: checker accepted {accepted} of {proved}')
        errors += 1
    print(f'{"FAIL" if errors else "PASS"}: {len(cases)} cases, {proved} true, {len(cases)-proved} false, {accepted} certificates, seed {args.seed}')
    return int(bool(errors))


if __name__ == '__main__':
    raise SystemExit(main())
