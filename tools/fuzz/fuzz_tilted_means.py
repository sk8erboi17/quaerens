"""Ricontrolla le attese di esponenziali dell'osservazione (44p di main.c).

Uso: python3 -I fuzz_tilted_means.py <eseguibile> <seme> <quanti> <cartella>

Genera richieste Mean_{X~L}(g), con L fra Poisson, Gamma di forma intera
scritta e N (parametri scritti con lettere), e g somma di termini
c X^j e^{uX}, con j da 0 a 2 e u fra t, -t, 2t, -1, t/2. Ogni tanto una
richiesta che va rifiutata: una legge beta o Pareto, una forma della gamma
scritta con una lettera, un esponente quadratico. Poi valuta ogni risposta
del programma in punti razionali e la confronta con un oracolo che non
inclina nessuna legge:

  - Poisson: la serie sum_k k^j e^{uk} e^{-m} m^k/k!, sommata finché i
    termini sono trascurabili;
  - gamma e normale: l'integrale di x^j e^{ux} per la densità, con la
    regola di Simpson su un intervallo che contiene quasi tutta la massa.

Il confronto è in virgola mobile, con una tolleranza relativa di 1e-7: una
differenza più grande è un BUG, una fra 1e-9 e 1e-7 è SUSPECT. Una
risposta data dove le sue condizioni valgono ma l'attesa è infinita (per la
gamma, u s >= 1) è un BUG; un rifiuto non è un errore, si conta. I file
prodotti vanno nella cartella data, mai nel repository.
"""
from fractions import Fraction
from pathlib import Path
import math
import random
import re
import runpy
import subprocess
import sys

# Le leggi ammesse: nome, parametri scritti.
LAWS = {
    "Poisson": [("m",), ("2m",)],
    "Gamma": [("1", "s"), ("2", "s"), ("3", "\\frac{s}{2}"), ("1", "2s")],
    "N": [("m", "v"), ("0", "v"), ("m", "\\frac{v}{n}")],
}
# Le richieste che vanno rifiutate.
REFUSED = [("Beta", ("a", "b")), ("Pareto", ("c", "k")), ("Gamma", ("a", "s"))]
SLOPES = ["t", "(-t)", "2t", "(-1)", "\\frac{t}{2}"]
COEFFICIENTS = ["1", "2", "(-3)", "t", "(t-1)"]


def poisson_mean(m, j, u):
    """E[K^j e^{uK}] per K di Poisson(m), con la serie dei termini. Ogni
    termine si calcola con i logaritmi, perché e^{uk} e m^k/k! presi da
    soli escono dai double; la serie si ferma quando, passato il picco dei
    termini (k > m e^u), uno è trascurabile."""
    total, k = (math.exp(-m) if j == 0 else 0.0), 1
    while True:
        term = math.exp(j * math.log(k) + u * k - m + k * math.log(m) - math.lgamma(k + 1))
        total += term
        if k > m * math.exp(u) + 20 and term < 1e-18 * total:
            return total
        k += 1
        if k > 100000:
            raise OverflowError


def simpson(f, low, high, steps=6000):
    """L'integrale di f su [low, high] con la regola di Simpson."""
    h = (high - low) / steps
    total = f(low) + f(high)
    for i in range(1, steps):
        total += (4 if i % 2 else 2) * f(low + i * h)
    return total * h / 3


def gamma_mean(a, s, j, u):
    """E[X^j e^{uX}] per X di Gamma(a, s), a intero; None se è infinita."""
    rate = 1 / s - u
    if rate <= 0:
        return None
    norm = math.factorial(a - 1) * s ** a
    # La massa di x^{a+j-1} e^{-rate x} oltre (a+j+40)/rate è meno di e^{-30}
    # del totale; con 12000 passi l'errore di Simpson resta sotto 1e-11.
    return simpson(lambda x: x ** (j + a - 1) * math.exp(-rate * x) / norm, 0.0, (a + j + 40) / rate, 12000)


def normal_mean(m, v, j, u):
    """E[X^j e^{uX}] per X di N(m, v)."""
    sd = math.sqrt(v)
    centre = m + v * u
    density = lambda x: x ** j * math.exp(u * x - (x - m) ** 2 / (2 * v)) / math.sqrt(2 * math.pi * v)
    return simpson(density, centre - 14 * sd, centre + 14 * sd)


def main():
    """Genera le richieste, le fa risolvere e ricontrolla le risposte."""
    engine, seed, count, folder = sys.argv[1:]
    work = Path(folder)
    work.mkdir(parents=True, exist_ok=True)
    rng = random.Random(int(seed))
    oracle = runpy.run_path(str(Path(__file__).with_name("latex_oracle.py")))

    # Le richieste: per ogni potenza un coefficiente e una pendenza.
    items, records = [], []
    for _ in range(int(count)):
        refused = rng.random() < 0.15
        if refused:
            law, params = rng.choice(REFUSED)
        else:
            law = rng.choice(sorted(LAWS))
            params = rng.choice(LAWS[law])
        terms, pieces = [], []
        for _ in range(rng.randint(1, 3)):
            j, slope, coefficient = rng.randint(0, 2), rng.choice(SLOPES), rng.choice(COEFFICIENTS)
            power = "" if j == 0 else "X" if j == 1 else "X^{2}"
            exponent = f"{slope}X" if not (refused and rng.random() < 0.5) else f"{slope}X^{{2}}"
            terms.append(f"{coefficient}{power}e^{{{exponent}}}")
            pieces.append((coefficient, j, slope))
        written = ",".join(params)
        body = "+".join(terms)
        items.append(f"\\item $\\displaystyle \\operatorname{{Mean}}_{{X\\sim\\operatorname{{{law}}}({written})}}({body})$")
        records.append((law, params, pieces, refused))
    path = work / "tilted_means.tex"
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

    def number(text, env):
        return float(oracle["val"](tree(text), env))

    checked = refusals = suspect = 0
    for (index, outcome, rest), (law, params, pieces, refused) in zip(lines, records):
        if outcome != "SOLVED":
            if outcome in ("PROVED", "FALSE"):
                raise SystemExit(f"BUG item {index}: verdict {outcome} for a request")
            refusals += 1
            continue
        if refused:
            raise SystemExit(f"BUG item {index}: a request that must be refused was solved: {rest}")
        answer = rest.split("certificate checked: ", 1)[1]
        value, _, conditions = answer.partition("\\quad\\text{for }")
        value_tree = tree(value)
        # Le condizioni sono del tipo "espressione<1" o "espressione>0".
        bounds = []
        for condition in conditions.split(",\\ ") if conditions else []:
            side = "<" if "<" in condition else ">"
            left, right = condition.split(side)
            bounds.append((tree(left), side, Fraction(right)))
        for _ in range(6):
            # Valori piccoli, perché e^{m e^{u}} resti dentro i double; t
            # mai 0 o 1, dove i coefficienti t e t - 1 si annullano e la
            # risposta sottrae due termini enormi uguali, che in virgola
            # mobile non si cancellano esattamente.
            t = Fraction(rng.choice([-5, -4, -3, -2, -1, 1, 2, 3]), rng.choice([4, 5, 6]))
            env = {"n": Fraction(rng.randint(1, 6)), "t": t, "e": math.e}
            for letter in "msv":
                env[letter] = Fraction(rng.randint(1, 8), rng.randint(2, 6))
            claimed = all((oracle["val"](t, env) < limit) if side == "<" else (oracle["val"](t, env) > limit)
                          for t, side, limit in bounds)
            if not claimed:
                continue
            p = number(params[0], env)
            q = number(params[1], env) if len(params) > 1 else None
            expected, infinite = 0.0, False
            for coefficient, j, slope in pieces:
                u = number(slope, env)
                if law == "Poisson":
                    piece = poisson_mean(p, j, u)
                elif law == "Gamma":
                    piece = gamma_mean(int(params[0]), q, j, u)
                else:
                    piece = normal_mean(p, q, j, u)
                if piece is None:
                    infinite = True
                    break
                expected += number(coefficient, env) * piece
            if infinite:
                raise SystemExit(f"BUG item {index}: {answer} claimed where the expectation is infinite, {env}")
            got = float(oracle["val"](value_tree, env))
            gap = abs(got - expected)
            scale = max(1.0, abs(expected))
            if gap > 1e-7 * scale:
                raise SystemExit(f"BUG item {index}: {answer} gives {got}, expected {expected}, {env}")
            if gap > 1e-9 * scale:
                suspect += 1
                print(f"SUSPECT item {index}: {answer} gives {got}, expected {expected}, {env}")
            checked += 1
    print(f"{count} requests, {checked} values matched, {refusals} refused, {suspect} SUSPECT. Seed {seed}")


if __name__ == "__main__":
    main()
