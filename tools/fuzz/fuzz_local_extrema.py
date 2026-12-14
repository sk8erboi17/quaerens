#!/usr/bin/env python3
"""Fuzzing differenziale degli estremi liberi: il segno vicino a un punto e
verso l'infinito (capitolo 67 di main.c, capitolo 43 di checker.c), e i
confronti tra funzioni crescenti e i punti della griglia (capitolo 68).

Uso: python3 -I fuzz_local_extrema.py <mathresearcher> <checker> <seme> <quanti> <cartella di lavoro>

Costruisce a caso un polinomio D in due o tre lettere con D(P) = 0 in un
punto razionale P (con o senza termini di primo grado, con una parte
quadratica definita, indefinita o nulla), e ne ricava enunciati delle tre
forme del capitolo 67:

  \\forall r > 0 \\exists x (|x - P|^2 < r^2 \\land D R 0)      (VICINO)
  \\exists r > 0 \\forall x (|x - P|^2 < r^2 \\implies D R 0)   (PALLA)
  \\forall M \\exists x (D > M), (D < M)                         (LONTANO)

e dei confronti \\forall x, y (e^{u} \\le e^{v}), (\\ln u \\le \\ln v), con u
e v polinomi. Li fa decidere al programma, con i certificati, che fa
ricontrollare al verificatore da solo, e confronta i verdetti con un
oracolo che non usa il programma:

  - VICINO e PALLA: D si calcola con le frazioni esatte di Python nei punti
    P + rho (cos, sin) di raggi rho = 1/10, ..., 1/10^5, lungo 64 direzioni
    e lungo le parabole x = a + s, y = b + c s^2 nei due ordini delle
    coordinate, con c razionale di entrambi i segni; se a ogni raggio un punto
    ha il segno chiesto, VICINO è vero per l'oracolo; se a tutti i raggi
    dal secondo in giù nessuno ce l'ha, è falso (e PALLA con il confronto
    opposto vero). Altrimenti l'oracolo non decide.
  - LONTANO: si esamina la parte di grado massimo lungo direzioni
    intere, con scale anche diverse fra gli assi. Un coefficiente
    dominante del segno voluto basta. Il segno contrario si conclude
    solo da una maggiorazione globale, mai da una soglia numerica.
  - le funzioni crescenti: il confronto dei due membri u e v, esatto, nei
    punti di una griglia di 2000 punti razionali: un punto dove fallisce lo
    rende falso; se non fallisce mai, l'oracolo lo dice vero solo se u - v
    è un quadrato a meno del segno costruito apposta.

BUG: il programma dimostra un enunciato che l'oracolo dice falso, o smentisce
uno che dice vero; o il verificatore accetta un certificato il cui esito è
contrario all'oracolo. SUSPECT: il programma decide dove l'oracolo non sa.
I file scritti (.tex, .cert) stanno nella cartella di lavoro.
"""
import itertools
import math
import random
import subprocess
import sys
from fractions import Fraction
from pathlib import Path


def poly_text(terms, letters):
    """Il polinomio {(esponenti): coefficiente} in LaTeX, nelle lettere date."""
    out = []
    for exps, c in sorted(terms.items(), key=lambda t: (-sum(t[0]), t[0])):
        if c == 0:
            continue
        mono = ''.join(f'{l}^{{{e}}}' if e > 1 else l for l, e in zip(letters, exps) if e)
        size = abs(c)
        body = mono if size == 1 and mono else (f'{size.numerator}' if size.denominator == 1 else rf'\frac{{{size.numerator}}}{{{size.denominator}}}') + mono
        out.append(('- ' if c < 0 else '+ ') + body)
    if not out:
        return '0'
    text = ' '.join(out)
    return text[2:] if text.startswith('+ ') else '-' + text[2:]


def evaluate(terms, point):
    total = Fraction(0)
    for exps, c in terms.items():
        v = Fraction(c)
        for x, e in zip(point, exps):
            v *= Fraction(x) ** e
        total += v
    return total


def shifted(terms, center):
    """Il polinomio nelle lettere spostate: D(x) con x = h + P, come termini in h."""
    out = {}
    for exps, c in terms.items():
        part = {tuple(0 for _ in exps): Fraction(c)}
        for i, e in enumerate(exps):
            for _ in range(e):
                new = {}
                for k, v in part.items():
                    up = list(k); up[i] += 1
                    new[tuple(up)] = new.get(tuple(up), 0) + v
                    new[k] = new.get(k, 0) + v * center[i]
                part = new
        for k, v in part.items():
            out[k] = out.get(k, 0) + v
    return {k: v for k, v in out.items() if v}


def random_poly(rng, n):
    """Un polinomio in n lettere, senza termine noto, con la parte di primo grado
    nulla o no, e una parte quadratica di tipo scelto a caso."""
    terms = {}
    zero = tuple(0 for _ in range(n))
    def add(exps, c):
        terms[exps] = terms.get(exps, 0) + Fraction(c)
    if rng.random() < 0.2:
        for i in range(n):
            e = list(zero); e[i] = 1; add(tuple(e), rng.randint(-2, 2))
    kind = rng.choice(['definite', 'definite', 'indefinite', 'none'])
    for i in range(n):
        e = list(zero); e[i] = 2
        add(tuple(e), {'definite': rng.randint(1, 3) * rng.choice([1, 1, -1]) if i == 0 else 0, 'indefinite': rng.choice([-2, -1, 1, 2]), 'none': 0}[kind])
    if kind == 'definite':
        # Tutti i quadrati con lo stesso segno del primo.
        sign = 1 if terms.get(tuple(2 if j == 0 else 0 for j in range(n)), 1) > 0 else -1
        for i in range(1, n):
            e = list(zero); e[i] = 2; terms[tuple(e)] = Fraction(sign * rng.randint(1, 3))
    for _ in range(rng.randint(1, 3)):
        e = [0] * n
        for _ in range(rng.randint(3, 5)):
            e[rng.randrange(n)] += 1
        add(tuple(e), rng.randint(-3, 3))
    return {k: v for k, v in terms.items() if v}


def near_truth(h, n, sign, strict, rng):
    """L'oracolo di VICINO per D(P + h) (termini in h): True, False o None."""
    wanted = (lambda v: v > 0) if sign > 0 else (lambda v: v < 0)
    if not strict:
        wanted = (lambda v: v >= 0) if sign > 0 else (lambda v: v <= 0)
    if wanted(evaluate(h, [0] * n)):
        return True
    found = []
    for k in range(1, 6):
        rho = Fraction(1, 10 ** k)
        hit = False
        for d in range(64):
            angle = 2 * math.pi * d / 64
            if n == 2:
                pts = [(rho * Fraction(math.cos(angle)).limit_denominator(1000), rho * Fraction(math.sin(angle)).limit_denominator(1000))]
                # Una sola volta per raggio. Moltiplicare il termine
                # quadratico per 10**k lo renderebbe lineare in rho.
                if d == 0:
                    for j in range(-2, 3):
                        c = Fraction(2) ** j
                        for x in (-rho, rho):
                            for y in (-c * rho**2, c * rho**2):
                                pts.extend(((x, y), (y, x)))
            else:
                v = [Fraction(rng.uniform(-1, 1)).limit_denominator(100) for _ in range(n)]
                pts = [tuple(rho * t for t in v)]
            if any(wanted(evaluate(h, p)) for p in pts):
                hit = True
                break
        found.append(hit)
    if all(found):
        return True
    if not any(found[1:]):
        return False
    return None


def far_truth(terms, n, sign):
    """L'oracolo di LONTANO per sign*D nelle coordinate traslate."""
    data = {e: sign*c for e, c in terms.items() if c and any(e)}
    if all(c < 0 and not any(k % 2 for k in e) for e, c in data.items()):
        return False
    # Se il massimo grado è formato solo da termini non positivi
    # e contiene una potenza pura per asse, quello dell'asse massimo
    # domina tutti i gradi inferiori fuori da un cubo.
    degree = max(map(sum, data))
    top = [e for e in data if sum(e) == degree]
    if (all(data[e] < 0 and not any(k % 2 for k in e) for e in top)
            and all(any(e[i] == degree for e in top) for i in range(n))):
        return False
    for powers in itertools.product((1, 0, 2), repeat=n):
        for direction in itertools.product((-1, 0, 1), repeat=n):
            coefficients = {}
            for e, c in data.items():
                d = sum(k*p for k, p in zip(e, powers))
                v = c*math.prod(x**k for x, k in zip(direction, e))
                coefficients[d] = coefficients.get(d, 0) + v
            k = max((i for i in coefficients if coefficients[i]), default=0)
            if k and coefficients[k] > 0:
                return True
    return None


def witness_checks(engine, work, statement, info):
    """Rifà da sé la curva che il programma ha scritto nel certificato
    dell'enunciato statement, VICINO o LONTANO: D lungo x = P + u t^k, con
    le frazioni esatte, deve avere il segno chiesto per t = 10^-1, ..., 10^-6
    (VICINO, con il punto che si avvicina a P) o, per t = 10^3, ..., 10^8,
    avere il segno chiesto, crescere in valore assoluto e passare 10^6
    (LONTANO). Non è
    il ragionamento del programma: è il controllo del suo testimone."""
    form, d, n, center, sign, strict = info
    if form not in ('near', 'far'):
        return False
    one = work / 'witness.tex'
    cert = work / 'witness.cert'
    one.write_text('\\begin{enumerate}\n\\item $\\displaystyle ' + statement + '$\n\\end{enumerate}\n')
    subprocess.run([str(engine), '--certificates', str(cert), str(one)], capture_output=True, text=True, timeout=600)
    voice = [l.split() for l in cert.read_text().splitlines() if l.startswith('curve point')] if cert.exists() else []
    if len(voice) != 1:
        return False
    words = voice[0]
    a = [Fraction(w) for w in words[2:2 + n]]
    u = [Fraction(w) for w in words[3 + n:3 + 2 * n]]
    k = [int(w) for w in words[4 + 2 * n:4 + 3 * n]]
    if form == 'near' and a != list(center):
        return False
    steps = [Fraction(1, 10 ** j) for j in range(1, 7)] if form == 'near' else [Fraction(10 ** j) for j in range(3, 9)]
    last = None
    for t in steps:
        v = evaluate(d, [a[i] + u[i] * t ** k[i] for i in range(n)])
        if form == 'near' and not ((v > 0 if sign > 0 else v < 0) or (not strict and v == 0)):
            return False
        # Lontano: il segno giusto a ogni t, e |D| che cresce, fino a passare 10^6.
        if form == 'far' and (not (v > 0 if sign > 0 else v < 0) or (last is not None and abs(v) <= abs(last))):
            return False
        last = v
    return form == 'near' or abs(last) > 10 ** 6


def verdicts(engine, source, cert):
    r = subprocess.run([str(engine), '--certificates', str(cert), str(source)], capture_output=True, text=True, timeout=600)
    lines = [l for l in r.stdout.splitlines() if l.strip()[:1].isdigit()]
    return [l.split('. ', 1)[1] if '. ' in l else l for l in lines]


def main():
    if len(sys.argv) != 6:
        print(__doc__)
        return 2
    engine, checker, seed, count, work = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), int(sys.argv[3]), int(sys.argv[4]), Path(sys.argv[5])
    work.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)
    cases, data = [], {}
    for _ in range(count):
        n = rng.choice([2, 2, 3])
        letters = 'xyz'[:n]
        center = [Fraction(rng.randint(-2, 2)) for _ in range(n)]
        h = random_poly(rng, n)
        # D(x) = h(x - P): i termini in x.
        d = shifted(h, [-c for c in center])
        text = poly_text(d, letters)
        ball = ' + '.join(f'{l}^{{2}}' if c == 0 else f'({l} - ({c}))^{{2}}' for l, c in zip(letters, center))
        quant = ', '.join(letters)
        form = rng.choice(['near', 'near', 'ball', 'far', 'mono'])
        if form == 'near':
            sign = rng.choice([1, -1]); strict = rng.random() < 0.7
            rel = ('>' if strict else r'\ge') if sign > 0 else ('<' if strict else r'\le')
            st = rf'\forall r \in \mathbb{{R}}^{{+}}\ \exists {quant} \in \mathbb{{R}}\ ({ball} < r^{{2}} \land {text} {rel} 0)'
            truth = near_truth(h, n, sign, strict, rng)
        elif form == 'ball':
            sign = rng.choice([1, -1]); strict = rng.random() < 0.3
            rel = ('>' if strict else r'\ge') if sign > 0 else ('<' if strict else r'\le')
            st = rf'\exists r \in \mathbb{{R}}^{{+}}\ \forall {quant} \in \mathbb{{R}}\ ({ball} < r^{{2}} \implies {text} {rel} 0)'
            # La negazione di PALLA è VICINO con il confronto opposto.
            neg = near_truth(h, n, -sign, not strict, rng)
            truth = None if neg is None else not neg
        elif form == 'far':
            sign = rng.choice([1, -1])
            st = rf'\forall M \in \mathbb{{R}}\ \exists {quant} \in \mathbb{{R}}\ ({text} {">" if sign > 0 else "<"} M)'
            truth = far_truth(h, n, sign)
        else:
            u = random_poly(rng, 2); v = random_poly(rng, 2)
            fn = rng.choice(['e', 'ln'])
            ut, vt = poly_text(u, 'xy'), poly_text(v, 'xy')
            if fn == 'e':
                st = rf'\forall x, y \in \mathbb{{R}}\ (e^{{{ut}}} \le e^{{{vt}}})'
            else:
                st = rf'\forall x, y \in \mathbb{{R}}\ (\ln({ut} + 100) \le \ln({vt} + 100))'
            shift = 0 if fn == 'e' else 100
            bad = False
            for i in range(-10, 11):
                for j in range(-10, 11):
                    p = (Fraction(i, 4), Fraction(j, 4))
                    a, b = evaluate(u, p) + shift, evaluate(v, p) + shift
                    if fn == 'ln' and (a <= 0 or b <= 0):
                        bad = True; break
                    if a > b:
                        bad = True; break
                if bad:
                    break
            truth = False if bad else None
        cases.append((st, truth))
        data[st] = (form, d if form != 'mono' else None, n, center, sign if form in ('near', 'far') else 0,
                    form == 'near' and strict)
    source = work / f'local_extrema_{seed}.tex'
    cert = work / f'local_extrema_{seed}.cert'
    source.write_text('\\begin{enumerate}\n' + ''.join(f'\\item $\\displaystyle {s}$\n' for s, _ in cases) + '\\end{enumerate}\n')
    got = verdicts(engine, source, cert)
    counts = {'BUG': 0, 'SUSPECT': 0, 'agree': 0, 'undecided': 0}
    for (st, truth), verdict in zip(cases, got):
        proved, refuted = verdict.startswith('PROVED'), verdict.startswith('FALSE')
        if not proved and not refuted:
            counts['undecided'] += 1
            continue
        if truth is not None and truth != proved and proved and witness_checks(engine, work, st, data[st]):
            # Il campionamento non ha visto il segno, ma la curva del
            # certificato, rifatta qui con le frazioni esatte, lo mostra.
            counts['agree'] += 1
        elif truth is None:
            counts['SUSPECT'] += 1
            print(f'SUSPECT {verdict[:80]} | {st}')
        elif truth != proved:
            counts['BUG'] += 1
            print(f'BUG {verdict[:80]} | {st} | oracle {truth}')
        else:
            counts['agree'] += 1
    # Il verificatore da solo, sui certificati scritti.
    if cert.exists() and cert.stat().st_size:
        r = subprocess.run([str(checker), str(cert)], capture_output=True, text=True, timeout=600)
        rejected = [l for l in r.stdout.splitlines() if 'REJECTED' in l.upper() or 'rejected' in l]
        for l in rejected:
            counts['BUG'] += 1
            print(f'BUG the checker alone rejects a certificate the engine wrote: {l}')
    print(f'seed {seed}: {len(cases)} statements, {counts["agree"]} agree with the oracle, {counts["undecided"]} undecided, '
          f'{counts["BUG"]} BUG, {counts["SUSPECT"]} SUSPECT')
    return 1 if counts['BUG'] else 0


if __name__ == '__main__':
    sys.exit(main())
