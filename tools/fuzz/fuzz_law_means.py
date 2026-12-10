"""Ricontrolla le attese sotto le leggi con nome (44o di main.c).

Uso: python3 -I fuzz_law_means.py <eseguibile> <seme> <quanti> <cartella>

Genera richieste Mean_{X~L}(g), con L fra Poisson, Gamma, Beta, N, Pareto,
NegBin, Uniform e Laplace (parametri scritti con lettere) e g somma di
potenze intere di X, anche negative, con coefficienti che possono contenere
una lettera libera u. Poi valuta ogni risposta del programma in punti
razionali e la confronta con un oracolo che non usa le formule del
programma:

  - Poisson: E[K^d] = e^{-m} (x D)^d e^x in x = m, con l'operatore x D
    applicato al polinomio di Touchard, T_{d+1} = x (T_d + T_d');
  - normale: E[X^d] = d! [t^d] exp(mt + vt^2/2), con la serie
    dell'esponenziale calcolata da f' = q' f;
  - gamma e beta: E[X^j] = s^j Gamma(a+j)/Gamma(a) e B(a+j,b)/B(a,b) con
    math.lgamma, in virgola mobile e con una tolleranza;
  - Pareto: l'integrale della densità k c^k x^{-k-1} su (c, inf), esatto;
  - binomiale negativa (i fallimenti prima del successo numero r): la serie
    sum k^j w_k, con w_0 = p^r e w_{k+1} = w_k (k + r)(1 - p)/(k + 1), il
    rapporto tra due probabilità consecutive, sommata in virgola mobile
    finché i termini non contano più;
  - uniforme su (A,B): l'integrale di x^j/(B-A) dalla primitiva
    x^{j+1}/(j+1), esatto; j = -1 (un logaritmo) e, con A <= 0, le potenze
    negative non hanno un'attesa razionale;
  - Laplace(m,s): d! [t^d] della generatrice e^{mt}/(1-s^2t^2), prodotto
    delle due serie, esatto.

Una risposta che vale in un punto dove le sue condizioni sono vere ma il
momento non esiste, o che ha un valore diverso, è un BUG. Un rifiuto dove il
momento esiste non è un errore: si conta. SUSPECT segnala un confronto in
virgola mobile troppo vicino alla tolleranza.
"""
from fractions import Fraction
from pathlib import Path
import math
import random
import re
import runpy
import subprocess
import sys

# Le leggi: nome, parametri scritti, e come dare ai parametri valori
# razionali a partire dalle lettere.
LAWS = {
    "Poisson": [("m",), ("2m",), ("m+1",)],
    "Gamma": [("a", "s"), ("a+1", "\\frac{1}{s}"), ("n", "2s"), ("n-1", "s")],
    "Beta": [("a", "b"), ("n", "1"), ("a+1", "b")],
    "N": [("m", "v"), ("0", "v"), ("m", "1")],
    "Pareto": [("c", "k"), ("c", "k+1"), ("1", "2k")],
    "NegBin": [("n", "\\frac{1}{2}"), ("a", "\\frac{1}{a+1}"), ("n+1", "\\frac{a}{a+1}")],
    "Uniform": [("a", "a+b"), ("0", "s"), ("c-1", "c+1"), ("-a", "b")],
    "Laplace": [("m", "s"), ("0", "s"), ("m", "1"), ("-m", "2s")],
}


def negbin_moment(r, p, j):
    """E[K^j] per K binomiale negativa: la serie dei termini k^j w_k, con le
    probabilità w_k date dal loro rapporto. Si ferma quando un termine, dopo
    il massimo, è sotto 1e-18 della somma."""
    q, w, total = float(1 - p), float(p) ** float(r), 0.0
    for k in range(200000):
        term = k ** j * w
        total += term
        if k > j + float(r) / max(float(p), 1e-9) and term < 1e-18 * max(total, 1e-300):
            return total
        w *= (k + float(r)) * q / (k + 1)
    return total


def touchard(d):
    """Coefficienti di T_d, con (x D)^d e^x = T_d(x) e^x."""
    t = [Fraction(1)]
    for _ in range(d):
        derivative = [i * t[i] for i in range(1, len(t))] + [Fraction(0)]
        t = [Fraction(0)] + [t[i] + derivative[i] for i in range(len(t))]
    return t


def poisson_moment(m, d):
    """E[K^d] per K di Poisson con media m razionale."""
    return sum(c * m ** i for i, c in enumerate(touchard(d)))


def normal_moment(m, v, d):
    """E[X^d] per X normale: d! per il coefficiente di t^d in exp(q),
    q = mt + vt^2/2, con f' = q' f e f(0) = 1."""
    f = [Fraction(1)]
    dq = [m, v]  # q'(t) = m + v t
    for n in range(d):
        # (n+1) f_{n+1} = sum_i dq_i f_{n-i}
        total = sum(dq[i] * f[n - i] for i in range(2) if n - i >= 0)
        f.append(total / (n + 1))
    return f[d] * math.factorial(d)


def laplace_moment(m, s, d):
    """E[X^d] per X di Laplace: d! per il coefficiente di t^d nel prodotto
    delle serie di e^{mt} e di 1/(1-s^2t^2) = sum s^{2i} t^{2i}."""
    coefficient = sum(m ** (d - 2 * i) / math.factorial(d - 2 * i) * s ** (2 * i) for i in range(d // 2 + 1))
    return coefficient * math.factorial(d)


def uniform_moment(a, b, j):
    """E[X^j] per X uniforme su (a,b), a < b: l'integrale di x^j/(b-a) con
    la primitiva x^{j+1}/(j+1); None per j = -1 o per j < 0 con a <= 0."""
    if j == -1 or (j < 0 and a <= 0):
        return None
    return (b ** (j + 1) - a ** (j + 1)) / ((j + 1) * (b - a))


def moment(law, p, q, j):
    """E[X^j] per la legge law con parametri numerici p, q; None se non
    esiste. Gamma e beta in virgola mobile."""
    if law == "Uniform":
        return uniform_moment(p, q, j)
    if law == "Laplace":
        return laplace_moment(p, q, j) if j >= 0 else None
    if law == "Poisson":
        return poisson_moment(p, j) if j >= 0 else None
    if law == "N":
        return normal_moment(p, q, j) if j >= 0 else None
    if law == "NegBin":
        # K = 0 ha probabilità p^r > 0: le potenze negative non hanno attesa.
        return negbin_moment(p, q, j) if j >= 0 else None
    if law == "Gamma":
        if p + j <= 0:
            return None
        return float(q) ** j * math.exp(math.lgamma(p + j) - math.lgamma(p))
    if law == "Beta":
        if p + j <= 0:
            return None
        return math.exp(math.lgamma(p + j) + math.lgamma(p + q) - math.lgamma(p) - math.lgamma(p + q + j))
    # Pareto(c,k): int_c^inf x^j k c^k x^{-k-1} dx = k c^j / (k - j) se j < k.
    if j >= q:
        return None
    return q * p ** j / (q - j)


def main():
    """Genera le richieste, le fa risolvere e ricontrolla le risposte."""
    engine, seed, count, folder = sys.argv[1:]
    work = Path(folder)
    work.mkdir(parents=True, exist_ok=True)
    rng = random.Random(int(seed))
    oracle = runpy.run_path(str(Path(__file__).with_name("latex_oracle.py")))

    # Le richieste: per ogni potenza un coefficiente intero, la lettera u o
    # (u-1).
    items, records = [], []
    for _ in range(int(count)):
        law = rng.choice(sorted(LAWS))
        params = rng.choice(LAWS[law])
        # Potenze negative anche sotto Poisson e N, dove vanno rifiutate.
        low = rng.randint(-3, 0) if rng.random() < (0.7 if law in ("Gamma", "Beta", "Pareto", "Uniform") else 0.2) else 0
        high = rng.randint(max(low, 0), 3)
        terms, powers = [], {}
        for j in range(low, high + 1):
            coefficient = rng.choice(["1", "2", "(-3)", "u", "(u-1)"])
            if rng.random() < 0.3 and j != high:
                continue
            powers[j] = coefficient
            if j == 0:
                terms.append(coefficient)
            elif j > 0:
                terms.append(f"{coefficient}X^{{{j}}}")
            else:
                terms.append(f"\\frac{{{coefficient}}}{{X^{{{-j}}}}}")
        body = "+".join(terms)
        written = ",".join(params)
        items.append(f"\\item $\\displaystyle \\operatorname{{Mean}}_{{X\\sim\\operatorname{{{law}}}({written})}}({body})$")
        records.append((law, params, powers))
    path = work / "law_means.tex"
    path.write_text("\\begin{enumerate}\n" + "\n".join(items) + "\n\\end{enumerate}\n")
    proc = subprocess.run([engine, str(path)], capture_output=True, text=True)
    (work / "results.log").write_text(proc.stdout + proc.stderr)
    lines = re.findall(r"^\s*(\d+)\. (SOLVED|UNSUPPORTED|NOT PROVED|PROVED|FALSE)(.*)$", proc.stdout, re.M)
    if len(lines) != len(records):
        raise SystemExit(f"BUG: {len(records)} requests, {len(lines)} verdicts")

    def tree(text):
        parser = oracle["Parser"](text)
        result = parser.expr()
        assert parser.peek()[0] == "END", text
        return result

    checked = refused = suspect = 0
    for (number, outcome, rest), (law, params, powers) in zip(lines, records):
        exists_somewhere = (law not in ("Poisson", "N", "NegBin", "Laplace") or min(powers) >= 0) and \
            not (law == "Uniform" and -1 in powers)
        if outcome != "SOLVED":
            if outcome in ("PROVED", "FALSE"):
                raise SystemExit(f"BUG item {number}: verdict {outcome} for a request")
            refused += 1
            continue
        if not exists_somewhere:
            raise SystemExit(f"BUG item {number}: an expectation that never exists was solved")
        answer = rest.split("certificate checked: ", 1)[1]
        value, _, conditions = answer.partition("\\quad\\text{for }")
        value_tree = tree(value)
        condition_trees = [tree(c.split(">")[0]) for c in conditions.split(",\\ ")] if conditions else []
        limits = [Fraction(c.split(">")[1]) for c in conditions.split(",\\ ")] if conditions else []
        for _ in range(8):
            # Un punto con le lettere positive: n intero, le altre razionali.
            env = {"n": Fraction(rng.randint(1, 6)), "u": Fraction(rng.randint(-5, 5), rng.randint(1, 4))}
            for letter in "abcksmv":
                env[letter] = Fraction(rng.randint(1, 12), rng.randint(1, 4))
            numbers = [oracle["val"](tree(p), env) for p in params]
            p = numbers[0]
            q = numbers[1] if len(numbers) > 1 else None
            if law == "Poisson" and p <= 0 or law in ("Gamma", "Beta", "Pareto") and (p <= 0 or q <= 0) \
                    or law in ("N", "Laplace") and q <= 0 or law == "NegBin" and (p <= 0 or not 0 < q <= 1) \
                    or law == "Uniform" and q <= p:
                continue
            claimed = all(oracle["val"](t, env) > limit for t, limit in zip(condition_trees, limits))
            if not claimed:
                continue
            expected = 0
            for j, coefficient in powers.items():
                m = moment(law, p, q, j)
                if m is None:
                    raise SystemExit(f"BUG item {number}: {answer} claimed where E[X^{j}] does not exist, {env}")
                expected += oracle["val"](tree(coefficient), env) * m
            got = oracle["val"](value_tree, env)
            if isinstance(expected, float):
                gap = abs(float(got) - expected)
                scale = max(1.0, abs(expected))
                if gap > 1e-9 * scale:
                    raise SystemExit(f"BUG item {number}: {answer} gives {float(got)}, expected {expected}, {env}")
                if gap > 1e-12 * scale:
                    suspect += 1
            elif got != expected:
                raise SystemExit(f"BUG item {number}: {answer} gives {got}, expected {expected}, {env}")
            checked += 1
    print(f"{count} requests, {checked} values matched, {refused} refused, {suspect} SUSPECT. Seed {seed}")


if __name__ == "__main__":
    main()
