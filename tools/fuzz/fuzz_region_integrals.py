#!/usr/bin/env python3
"""Fuzzing differenziale degli integrali su un insieme e lungo una curva
(capitoli 75 e 76 di main.c).

Uso: python3 -I fuzz_region_integrals.py <mathresearcher> <seme> <quanti> <cartella di lavoro>

Costruisce a caso un polinomio f(x, y) a coefficienti interi piccoli e:
  - un dominio normale a <= x <= b, p(x) <= y <= q(x) con p, q polinomi di
    grado al più 1 (anche scambiati, perché la premessa di Fubini possa
    fallire), e l'enunciato \\int_{D} f \\, dx \\, dy = v;
  - una curva x = e_1(t), y = e_2(t), t \\in [0, 1], con e_i polinomi di
    grado al più 2, e l'enunciato del lavoro \\int (P, Q) \\cdot dP = v con
    P, Q polinomi.
Il valore v è quello dell'integrale iterato o quello più 1. L'oracolo
integra con le frazioni esatte di Python, sui coefficienti dei polinomi:
non usa il programma. Se la premessa di Fubini non vale (p(x) > q(x) per
qualche x di [a, b]) l'insieme è quello delle condizioni, con le sezioni
vuote dove p(x) > q(x) (il capitolo 110 lo integra così): l'oracolo
integra sulla parte di [a, b] dove p(x) <= q(x), un intervallo con
estremi razionali perché p e q sono di primo grado, e v è giusto solo se è
quel valore.

BUG: il programma dimostra un valore sbagliato o smentisce quello giusto.
SUSPECT: il programma decide dove l'oracolo non decide.
"""
import random
import subprocess
import sys
from fractions import Fraction
from pathlib import Path


def pmul(a, b):
    out = {}
    for (i, j), c in a.items():
        for (k, l), d in b.items():
            out[(i + k, j + l)] = out.get((i + k, j + l), 0) + c * d
    return {k: v for k, v in out.items() if v}


def padd(a, b, s=1):
    out = dict(a)
    for k, v in b.items():
        out[k] = out.get(k, 0) + s * v
    return {k: v for k, v in out.items() if v}


def ppow(a, n):
    out = {(0, 0): Fraction(1)}
    for _ in range(n):
        out = pmul(out, a)
    return out


def compose(f, ex, ey):
    """f(ex, ey) con ex, ey polinomi nelle stesse due lettere."""
    out = {}
    for (i, j), c in f.items():
        out = padd(out, {k: c * v for k, v in pmul(ppow(ex, i), ppow(ey, j)).items()})
    return out


def text(p, x='x', y='y'):
    parts = []
    for (i, j), c in sorted(p.items(), key=lambda t: (-t[0][0] - t[0][1], t[0])):
        mono = (f'{x}^{{{i}}}' if i > 1 else x if i else '') + (f'{y}^{{{j}}}' if j > 1 else y if j else '')
        a = abs(c)
        num = (f'{a.numerator}' if a.denominator == 1 else rf'\frac{{{a.numerator}}}{{{a.denominator}}}')
        body = mono if a == 1 and mono else num + mono
        parts.append(('- ' if c < 0 else '+ ') + body)
    s = ' '.join(parts) if parts else '0'
    return s[2:] if s.startswith('+ ') else '-' + s[2:] if s.startswith('- ') else s


def integrate_y(f, lo, hi):
    """\\int_{lo(x)}^{hi(x)} f dy, con lo, hi polinomi in x (come dizionari)."""
    out = {}
    for (i, j), c in f.items():
        anti = {(i, 0): c / (j + 1)}
        out = padd(out, pmul(anti, ppow(hi, j + 1)))
        out = padd(out, pmul(anti, ppow(lo, j + 1)), -1)
    return out


def integrate_t(g, a, b):
    return sum(c * (Fraction(b) ** (i + 1) - Fraction(a) ** (i + 1)) / (i + 1) for (i, j), c in g.items())


def derive_t(p):
    return {(i - 1, j): c * i for (i, j), c in p.items() if i}


def rand_poly(rng, deg, letters=2):
    p = {}
    for _ in range(rng.randint(1, 3)):
        i = rng.randint(0, deg)
        j = rng.randint(0, deg - i) if letters == 2 else 0
        p[(i, j)] = p.get((i, j), 0) + Fraction(rng.randint(-3, 3))
    return {k: v for k, v in p.items() if v} or {(0, 0): Fraction(1)}


def main():
    if len(sys.argv) != 5:
        print(__doc__)
        return 2
    engine, seed, count, work = Path(sys.argv[1]).resolve(), int(sys.argv[2]), int(sys.argv[3]), Path(sys.argv[4])
    work.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)
    cases = []
    for k in range(count):
        if k % 2 == 0:
            f = rand_poly(rng, 2)
            a, b = sorted(rng.sample(range(-2, 3), 2))
            lo = {(0, 0): Fraction(rng.randint(-2, 1)), (1, 0): Fraction(rng.randint(-1, 1))}
            hi = {(0, 0): Fraction(rng.randint(-1, 2)), (1, 0): Fraction(rng.randint(-1, 1))}
            lo, hi = {k2: v for k2, v in lo.items() if v}, {k2: v for k2, v in hi.items() if v}
            value = integrate_t(integrate_y(f, lo, hi), a, b)
            v = value + (k // 2 % 2)
            # L'insieme com'è scritto: dove lo(x) > hi(x) la sezione è vuota.
            # hi - lo è di primo grado, e la parte di [a, b] dove non è
            # negativo è un intervallo con estremi razionali.
            d0 = hi.get((0, 0), 0) - lo.get((0, 0), 0)
            d1 = hi.get((1, 0), 0) - lo.get((1, 0), 0)
            if d1 == 0:
                part = (a, b) if d0 >= 0 else None
            else:
                root = Fraction(-d0) / d1
                part = (max(Fraction(a), root), Fraction(b)) if d1 > 0 else (Fraction(a), min(Fraction(b), root))
                part = part if part[0] < part[1] else None
            on_set = integrate_t(integrate_y(f, lo, hi), *part) if part else 0
            st = (rf'\int_{{\{{(x, y) \in \mathbb{{R}}^{{2}} \mid {a} \le x \le {b} \land {text(lo)} \le y \le {text(hi)}\}}}} '
                  rf'({text(f)}) \, dx \, dy = {v}' if v.denominator == 1 else
                  rf'\int_{{\{{(x, y) \in \mathbb{{R}}^{{2}} \mid {a} \le x \le {b} \land {text(lo)} \le y \le {text(hi)}\}}}} '
                  rf'({text(f)}) \, dx \, dy = \frac{{{v.numerator}}}{{{v.denominator}}}')
            truth = v == on_set
        else:
            e1, e2 = rand_poly(rng, 2, 1), rand_poly(rng, 2, 1)
            P, Q = rand_poly(rng, 1), rand_poly(rng, 1)
            ex, ey = {(i, 0): c for (i, j), c in e1.items()}, {(i, 0): c for (i, j), c in e2.items()}
            g = padd(pmul(compose(P, ex, ey), derive_t(ex)), pmul(compose(Q, ex, ey), derive_t(ey)))
            value = integrate_t(g, 0, 1)
            v = value + (k // 2 % 2)
            vt = f'{v}' if v.denominator == 1 else rf'\frac{{{v.numerator}}}{{{v.denominator}}}'
            st = (rf'\int_{{\{{(x, y) = ({text(ex, "t")}, {text(ey, "t")}) \mid t \in [0, 1]\}}}} ({text(P)}, {text(Q)}) \cdot dP = {vt}')
            truth = v == value
        cases.append((st, truth))
    source = work / f'region_{seed}.tex'
    source.write_text('\\begin{enumerate}\n' + ''.join(f'\\item $\\displaystyle {s}$\n' for s, _ in cases) + '\\end{enumerate}\n')
    r = subprocess.run([str(engine), str(source)], capture_output=True, text=True, timeout=1200)
    got = [l.split('. ', 1)[1] for l in r.stdout.splitlines() if l.strip()[:1].isdigit() and '. ' in l]
    bug = suspect = agree = undecided = 0
    for (st, truth), verdict in zip(cases, got):
        proved, refuted = verdict.startswith('PROVED'), verdict.startswith('FALSE')
        if not proved and not refuted:
            undecided += 1
        elif truth is None:
            suspect += 1
            print(f'SUSPECT {verdict[:70]} | {st}')
        elif truth != proved:
            bug += 1
            print(f'BUG {verdict[:70]} | {st} | oracle {truth}')
        else:
            agree += 1
    print(f'seed {seed}: {len(cases)} statements, {agree} agree with the oracle, {undecided} undecided, {bug} BUG, {suspect} SUSPECT')
    return 1 if bug else 0


if __name__ == '__main__':
    sys.exit(main())
