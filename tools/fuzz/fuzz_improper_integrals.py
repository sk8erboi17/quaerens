"""Ricontrolla gli integrali impropri con parametri (capitolo 127 di main.c).

Uso: python3 -I fuzz_improper_integrals.py <eseguibile> <seme> <quanti> <cartella>

Genera richieste
    \\forall s,a,c\\in\\mathbb{R}\\ (s>0\\implies\\int_{L}^{+\\infty} f(x)\\,dx)
con f un polinomio in x per un esponenziale che si smorza, e^{-k(x-a)/s}, o
x e^{-x^2/(2s)}, anche con l'estremo -\\infty e un esponenziale che cresce
verso destra; e richieste che divergono (un esponenziale che cresce verso
l'estremo infinito) o con l'ipotesi s \\neq 0 al posto di s > 0, che il
programma non deve risolvere. Ogni valore risolto si valuta in punti con
s > 0 e si confronta con un oracolo indipendente: la regola di Simpson
composta sull'intervallo troncato dove la coda è trascurabile (meno di
e^{-40} per il polinomio più alto), in virgola mobile.

Un valore risolto per una richiesta divergente, o con s \\neq 0, o diverso
dalla quadratura oltre la tolleranza, è un BUG; SUSPECT segnala uno scarto
vicino alla tolleranza. Un rifiuto di una richiesta convergente si conta.
"""
from fractions import Fraction
from pathlib import Path
import math
import random
import re
import runpy
import subprocess
import sys


def simpson(f, low, high, panels=20000):
    """L'integrale di f su [low, high] con la regola di Simpson composta."""
    h = (high - low) / panels
    total = f(low) + f(high)
    for i in range(1, panels):
        total += (4 if i % 2 else 2) * f(low + i * h)
    return total * h / 3


def make(rng):
    """Una richiesta: il testo LaTeX dell'integrale, la funzione Python
    f(x, env), gli estremi come funzioni di env (None per infinito), la
    larghezza della finestra in funzione di env, e se deve convergere."""
    kind = rng.choice(["right", "right", "left", "gauss", "grow", "nonzero"])
    j = rng.randint(0, 3)
    k = rng.randint(1, 3)
    coefficient = rng.choice([1, 2, -3])
    power = "" if j == 0 else ("x" if j == 1 else f"x^{{{j}}}")
    if kind in ("right", "grow", "nonzero"):
        shift = rng.choice(["x", "x-a"])
        sign = "" if kind == "grow" else "-"
        exponent = f"{sign}\\frac{{{k}({shift})}}{{s}}" if shift != "x" else f"{sign}\\frac{{{k}x}}{{s}}"
        text = f"\\frac{{{coefficient}{power}}}{{s}}e^{{{exponent}}}"
        lower = rng.choice(["0", "a", "1", "c"])
        rate = (1 if kind == "grow" else -1) * k

        def f(x, env, j=j, rate=rate, shift=shift, coefficient=coefficient):
            moved = x - env["a"] if shift == "x-a" else x
            return coefficient * x ** j * math.exp(rate * moved / env["s"]) / env["s"]
        bounds = (lower, None)
        width = lambda env, k=k, j=j: 40 * env["s"] * (1 + j) / k
        return kind, text, f, bounds, width
    if kind == "left":
        text = f"\\frac{{{coefficient}{power}}}{{s}}e^{{\\frac{{{k}(x-a)}}{{s}}}}"
        upper = rng.choice(["0", "a", "c"])

        def f(x, env, j=j, k=k, coefficient=coefficient):
            return coefficient * x ** j * math.exp(k * (x - env["a"]) / env["s"]) / env["s"]
        return kind, text, f, (None, upper), lambda env, k=k, j=j: 40 * env["s"] * (1 + j) / k
    text = f"{coefficient}xe^{{-\\frac{{x^{{2}}}}{{2s}}}}"
    lower = rng.choice(["0", "a", "-\\infty"])

    def f(x, env, coefficient=coefficient):
        return coefficient * x * math.exp(-x * x / (2 * env["s"]))
    return kind, text, f, (None if lower == "-\\infty" else lower, None), lambda env: 12 * math.sqrt(env["s"])


def endpoint(text, env):
    """Il valore numerico di un estremo finito scritto."""
    return {"0": 0.0, "1": 1.0, "a": env["a"], "c": env["c"]}[text]


def main():
    """Genera le richieste, le fa risolvere e ricontrolla le risposte."""
    engine, seed, count, folder = sys.argv[1:]
    work = Path(folder)
    work.mkdir(parents=True, exist_ok=True)
    rng = random.Random(int(seed))
    oracle = runpy.run_path(str(Path(__file__).with_name("latex_oracle.py")))
    items, records = [], []
    for _ in range(int(count)):
        kind, text, f, bounds, width = make(rng)
        low = "-\\infty" if bounds[0] is None else bounds[0]
        high = "+\\infty" if bounds[1] is None else bounds[1]
        hypothesis = "s\\ne0" if kind == "nonzero" else "s>0"
        items.append(f"\\item $\\displaystyle \\forall s,a,c\\in\\mathbb{{R}}\\ ({hypothesis}\\implies\\int_{{{low}}}^{{{high}}}{text}\\,dx)$")
        records.append((kind, f, bounds, width))
    path = work / "improper.tex"
    path.write_text("\\begin{enumerate}\n" + "\n".join(items) + "\n\\end{enumerate}\n")
    proc = subprocess.run([engine, str(path)], capture_output=True, text=True)
    (work / "results.log").write_text(proc.stdout + proc.stderr)
    lines = re.findall(r"^\s*(\d+)\. (SOLVED|UNSUPPORTED|NOT PROVED|PROVED|FALSE)(.*)$", proc.stdout, re.M)
    if len(lines) != len(records):
        raise SystemExit(f"BUG: {len(records)} requests, {len(lines)} verdicts")
    checked = refused = suspect = 0
    for (number, outcome, rest), (kind, f, bounds, width) in zip(lines, records):
        if outcome != "SOLVED":
            if outcome in ("PROVED", "FALSE"):
                raise SystemExit(f"BUG item {number}: verdict {outcome} for a request")
            refused += 1
            continue
        if kind in ("grow", "nonzero"):
            raise SystemExit(f"BUG item {number}: a divergent or undecided integral was solved: {rest}")
        answer = rest.split("certificate checked: ", 1)[1]
        parser = oracle["Parser"](answer)
        tree = parser.expr()
        for _ in range(4):
            # I parametri razionali per l'oracolo LaTeX, in virgola mobile
            # per la quadratura.
            exact = {"s": Fraction(rng.randint(1, 9), rng.randint(1, 4)), "a": Fraction(rng.randint(-6, 6), rng.randint(1, 3)),
                     "c": Fraction(rng.randint(-6, 6), rng.randint(1, 3))}
            env = {key: float(value) for key, value in exact.items()}
            got = float(oracle["val"](tree, dict(exact, e=math.e)))
            span = width(env)
            low = endpoint(bounds[0], env) if bounds[0] is not None else None
            high = endpoint(bounds[1], env) if bounds[1] is not None else None
            if low is None and high is None:
                low, high = -span, span
            elif low is None:
                low = high - span - abs(high)
            elif high is None:
                high = low + span + abs(low)
            expected = simpson(lambda x: f(x, env), low, high)
            gap = abs(got - expected)
            scale = max(1.0, abs(expected))
            if gap > 1e-6 * scale:
                raise SystemExit(f"BUG item {number}: {answer} gives {got}, quadrature {expected}, {env}")
            if gap > 1e-8 * scale:
                suspect += 1
            checked += 1
    print(f"{count} requests, {checked} values matched, {refused} refused, {suspect} SUSPECT. Seed {seed}")


if __name__ == "__main__":
    main()
