"""Ricontrolla gli esponenziali nei certificati induction (8j di checker.c).

Uso: python3 -I fuzz_exponential_identities.py <verificatore> <seme> <quanti> <cartella>

<verificatore> è il programma compilato da checker.c da solo. Lo script
genera identità tra somme di prodotti di esponenziali e^u, con u polinomio
a coefficienti razionali nelle lettere a, b, c (anche con un denominatore
che è una lettera), scritte in due modi: da un lato i fattori separati e le
potenze, dall'altro gli esponenti già sommati. Accanto a ogni identità vera
scrive varianti alterate: un coefficiente di un esponente cambiato, un
coefficiente di un termine cambiato, un termine tolto. Ogni enunciato va nel
file dei certificati come certificato induction senza n.

L'oracolo non usa le regole del verificatore: valuta i due membri in
virgola mobile, con math.exp, in sei punti scelti a caso, e confronta con
una tolleranza relativa. Un certificato accettato quando l'oracolo trova i
due membri diversi è un BUG; uno respinto quando li trova uguali in tutti i
punti si conta (il verificatore può non riconoscere uguali due quantità
uguali, ma non deve accadere per queste scritture); SUSPECT segnala una
differenza troppo vicina alla tolleranza per decidere.
"""
from fractions import Fraction
from pathlib import Path
import math
import random
import re
import subprocess
import sys

LETTERS = "abc"


def monomials(rng):
    """Un monomio a caso nelle lettere: dizionario lettera -> esponente."""
    m = {}
    for letter in LETTERS:
        if rng.random() < 0.45:
            m[letter] = rng.choice((1, 1, 2))
    return m


def random_exponent(rng):
    """Un esponente: lista di coppie (coefficiente razionale, monomio), e un
    denominatore che è None o una lettera."""
    terms = []
    for _ in range(rng.randint(1, 3)):
        coef = Fraction(rng.randint(-4, 4) or 1, rng.choice((1, 1, 2, 3)))
        terms.append((coef, monomials(rng)))
    below = rng.choice((None, None, None, "a", "b"))
    return terms, below


def scale(exponent, k):
    """L'esponente moltiplicato per il razionale k."""
    terms, below = exponent
    return [(c * k, m) for c, m in terms], below


def write_fraction(f):
    if f.denominator == 1:
        return str(f.numerator) if f >= 0 else "(neg %d)" % -f.numerator
    top = "%d" % abs(f.numerator)
    text = "(/ %s %d)" % (top, f.denominator)
    return text if f > 0 else "(neg %s)" % text


def write_monomial(m):
    factors = []
    for letter, power in sorted(m.items()):
        factors.append(letter if power == 1 else "(^ %s %d)" % (letter, power))
    if not factors:
        return "1"
    text = factors[0]
    for f in factors[1:]:
        text = "(* %s %s)" % (text, f)
    return text


def write_exponent(exponent):
    terms, below = exponent
    parts = ["(* %s %s)" % (write_fraction(c), write_monomial(m)) for c, m in terms]
    text = parts[0]
    for p in parts[1:]:
        text = "(+ %s %s)" % (text, p)
    return text if below is None else "(/ %s %s)" % (text, below)


def value_exponent(exponent, point):
    terms, below = exponent
    total = 0.0
    for c, m in terms:
        v = float(c)
        for letter, power in m.items():
            v *= point[letter] ** power
        total += v
    return total if below is None else total / point[below]


def add_exponents(e, f):
    """La somma di due esponenti con lo stesso denominatore."""
    return e[0] + f[0], e[1]


class Term:
    """Un termine coef * e^{u_1} ... e^{u_k}: i fattori hanno lo stesso
    denominatore, così la loro somma si scrive come un esponente solo."""

    def __init__(self, rng):
        self.coef = Fraction(rng.randint(-5, 5) or 1, rng.choice((1, 2)))
        below = rng.choice((None, None, "a", "b"))
        self.factors = []
        for _ in range(rng.randint(1, 3)):
            terms, _ = random_exponent(rng)
            self.factors.append((terms, below))
        self.power = rng.choice((1, 1, 2))

    def write_split(self):
        """I fattori separati, il primo elevato alla potenza intera."""
        first = "(^ (exp %s) %d)" % (write_exponent(self.factors[0]), self.power) if self.power != 1 else \
            "(exp %s)" % write_exponent(self.factors[0])
        text = first
        for f in self.factors[1:]:
            text = "(* %s (exp %s))" % (text, write_exponent(f))
        return "(* %s %s)" % (write_fraction(self.coef), text)

    def joined(self):
        total = scale(self.factors[0], self.power)
        for f in self.factors[1:]:
            total = add_exponents(total, f)
        return total

    def write_joined(self, exponent=None, coef=None):
        return "(* %s (exp %s))" % (write_fraction(self.coef if coef is None else coef),
                                    write_exponent(self.joined() if exponent is None else exponent))

    def value_split(self, point):
        v = math.exp(value_exponent(self.factors[0], point)) ** self.power
        for f in self.factors[1:]:
            v *= math.exp(value_exponent(f, point))
        return float(self.coef) * v


def write_sum(parts):
    text = parts[0]
    for p in parts[1:]:
        text = "(+ %s %s)" % (text, p)
    return text


def certificate(left, right):
    return "certificate induction\nvariable n\nbase 1\nstatement (= %s %s)\nfactor 0\nend\n" % (left, right)


def oracle(terms, right_values, points):
    """Ritorna 'equal', 'different' o 'unclear' per i due membri: la somma
    dei termini scritti separati e la funzione right_values(point)."""
    verdict = "equal"
    for point in points:
        try:
            left = sum(t.value_split(point) for t in terms)
            right = right_values(point)
        except (OverflowError, ZeroDivisionError):
            return "unclear"
        size = max(1.0, abs(left), abs(right))
        gap = abs(left - right) / size
        if gap > 1e-6:
            return "different"
        if gap > 1e-11:
            verdict = "unclear"
    return verdict


def main():
    if len(sys.argv) != 5:
        print(__doc__)
        sys.exit(2)
    checker, seed, count, folder = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), Path(sys.argv[4])
    folder.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)
    points = []
    for _ in range(6):
        point = {}
        for letter in LETTERS:
            value = rng.uniform(0.3, 1.4) * rng.choice((-1, 1))
            point[letter] = value
        points.append(point)

    cases = []
    for _ in range(count):
        terms = [Term(rng) for _ in range(rng.randint(1, 3))]
        left = write_sum([t.write_split() for t in terms])

        def joined_value(point, terms=terms, change=None):
            total = 0.0
            for i, t in enumerate(terms):
                exponent, coef = t.joined(), t.coef
                if change and change[0] == i:
                    exponent, coef = change[1] if change[1] is not None else exponent, change[2] if change[2] is not None else coef
                if change and change[0] == i and change[3]:
                    continue
                total += float(coef) * math.exp(value_exponent(exponent, point))
            return total

        cases.append((certificate(left, write_sum([t.write_joined() for t in terms])),
                      oracle(terms, joined_value, points), left))

        # Le varianti alterate: un solo termine cambia.
        i = rng.randrange(len(terms))
        t = terms[i]
        terms_e, below = t.joined()
        k = rng.randrange(len(terms_e))
        bump = Fraction(rng.choice((1, -1)), rng.choice((1, 2, 3)))
        moved = ([(c + bump if j == k else c, m) for j, (c, m) in enumerate(terms_e)], below)
        changes = [(i, moved, None, False), (i, None, t.coef + rng.choice((1, -1)), False)]
        if len(terms) > 1:
            changes.append((i, None, None, True))
        for change in changes:
            parts = []
            for j, u in enumerate(terms):
                if j != change[0]:
                    parts.append(u.write_joined())
                elif not change[3]:
                    parts.append(u.write_joined(change[1], change[2]))
            right = write_sum(parts) if parts else "0"
            cases.append((certificate(left, right),
                          oracle(terms, lambda p, c=change: joined_value(p, change=c), points), left))

    path = folder / ("exponential_identities_%d.cert" % seed)
    path.write_text("".join(c[0] for c in cases))
    proc = subprocess.run([checker, str(path)], capture_output=True, text=True)
    answers = [m.group(1) for m in (re.match(r"^\s*\d+\.\s*(.*)$", line) for line in proc.stdout.splitlines()) if m]
    if len(answers) != len(cases):
        print("BUG: the checker answered %d certificates of %d" % (len(answers), len(cases)))
        sys.exit(1)

    bugs = suspects = accepted = rejected_true = unchecked = 0
    for number, ((text, truth, left), answer) in enumerate(zip(cases, answers), 1):
        if answer.startswith("ACCEPTED"):
            accepted += 1
            if truth == "different":
                bugs += 1
                print("BUG: certificate %d accepted, but the oracle finds the two sides different:\n%s" % (number, text))
            elif truth == "unclear":
                suspects += 1
                print("SUSPECT: certificate %d accepted, oracle undecided:\n%s" % (number, text))
        elif answer.startswith("REJECTED") and truth == "equal":
            rejected_true += 1
            print("NOTE: certificate %d rejected, but the oracle finds the two sides equal (%s)" % (number, answer))
        elif answer.startswith("CANNOT"):
            unchecked += 1
    print("Summary: %d certificates, %d accepted, %d true ones rejected, %d not checkable, %d BUG, %d SUSPECT."
          % (len(cases), accepted, rejected_true, unchecked, bugs, suspects))
    sys.exit(1 if bugs else 0)


main()
