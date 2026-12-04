"""Confronta le numerosità binomiali con un'interpolazione indipendente.

Uso: python3 -I fuzz_estimability.py <eseguibile> <seme> <quanti> <cartella>

L'oracolo usa solo i valori razionali della funzione. Per un polinomio di
grado d la differenza finita di ordine d+1 è nulla. Viceversa una tabella
equidistante con tale differenza nulla coincide con un polinomio di grado al
più d su tutti i suoi punti. Dopo il prodotto per il denominatore il grado
della differenza è noto: più zeri del grado implicano un'identità.
"""
from fractions import Fraction
from pathlib import Path
import random
import re
import subprocess
import sys


def polynomial(coefficients, point):
    """Valuta un polinomio nei coefficienti dati, con lo schema di Horner."""
    value = Fraction(0)
    for coefficient in reversed(coefficients):
        value = value * point + coefficient
    return value


def formula(coefficients):
    """Scrive coefficienti interi in modo che anche gli zeri siano espliciti."""
    return '+'.join(f'({a})p^{{{j}}}' for j, a in enumerate(coefficients))


def oracle(value, top_degree, bottom_degree):
    """Trova il minimo grado tramite differenze, anche per il bersaglio nullo."""
    count = top_degree + bottom_degree + 3
    table = [value(Fraction(i, count + 1)) for i in range(1, count + 1)]
    for degree in range(top_degree + 1):
        table = [b - a for a, b in zip(table, table[1:])]
        if all(x == 0 for x in table):
            return max(1, degree)
    return -1


def main():
    """Confronta tutte le risposte dalla CLI con la tabella delle differenze."""
    executable, seed, total, folder = sys.argv[1:]
    rng = random.Random(int(seed))
    expected = []
    items = []
    for _ in range(int(total)):
        a = [rng.randint(-3, 3) for _ in range(rng.randint(1, 7))]
        # I denominatori sono positivi nell'intervallo. A volte introduciamo
        # lo stesso fattore al numeratore, senza semplificarlo per l'oracolo.
        b = [rng.randint(1, 4)] + [rng.randint(0, 3) for _ in range(rng.randint(0, 3))]
        cancel = rng.choice((True, False))
        top = formula(a)
        if cancel:
            top = '(' + top + ')(' + formula(b) + ')'
        target = r'\frac{' + top + '}{' + formula(b) + '}'

        def value(p):
            denominator = polynomial(b, p)
            numerator = polynomial(a, p) * (denominator if cancel else 1)
            return numerator / denominator

        degree = len(a) - 1 + (len(b) - 1 if cancel else 0)
        expected.append(oracle(value, degree, len(b) - 1))
        items.append(r'\item $\displaystyle \operatorname{Estimable}_{X\sim\operatorname{Bin}(n,p)}(' + target + ')$')

    path = Path(folder).resolve()
    path.mkdir(parents=True, exist_ok=True)
    data = path / f'estimability_{seed}.tex'
    data.write_text('\n'.join([r'\documentclass{article}', r'\usepackage{amsmath,amssymb}',
                               r'\begin{document}\begin{enumerate}', *items,
                               r'\end{enumerate}\end{document}']))
    run = subprocess.run([str(Path(executable).resolve()), str(data)], cwd=path,
                         capture_output=True, text=True)
    results = re.findall(r'^\s*([0-9]+)\. RISOLTO .*?: (.*)$', run.stdout, re.M)
    ok = run.returncode == 0 and len(results) == len(expected)
    for idx, verdict in results:
        i = int(idx) - 1
        wanted = r'\varnothing' if expected[i] == -1 else rf'n \ge {expected[i]}'
        if verdict.strip() != wanted:
            print(f'BUG item {idx}: expected {wanted}, got {verdict}')
            ok = False
    if not ok:
        print(run.stdout, run.stderr)
    print(f'{len(results)}/{len(expected)} answered; seed {seed}; ' + ('PASS' if ok else 'FAIL'))
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
