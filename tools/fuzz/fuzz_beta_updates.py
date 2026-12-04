"""Confronta le medie a posteriori di BetaUpdate con i momenti esatti della beta.

Uso: python3 -I fuzz_beta_updates.py <eseguibile> <seme> <quanti> <cartella di lavoro>

Genera richieste \\operatorname{BetaUpdate}_{x}(a,b,s,f,g) con forme e
conteggi numerici (anche negativi, frazionari o tali da dare una forma non
positiva) e obiettivi polinomiali, alcuni con una seconda lettera z; poi
richieste simboliche con forme a, b oppure 0, 0 e conteggi t, n-t.
L'oracolo non usa il ragionamento del motore: per X ~ Beta(A,B) il momento
E[X^k] è il prodotto dei (A+j)/(A+B+j) per j<k (rapporto di funzioni beta),
e la media di un polinomio è la combinazione dei momenti, in frazioni esatte.
Il LaTeX della risposta è letto con latex_oracle.py e valutato in punti scelti
a caso dove le forme sono positive.

BUG: una risposta con forme o media diverse da quelle dell'oracolo, oppure una
risposta a una richiesta con conteggi non naturali o una forma numerica non
positiva, oppure una risposta simbolica che non dice dove vale.
"""
from fractions import Fraction as Fr
from math import comb
from pathlib import Path
import random
import re
import runpy
import subprocess
import sys


def moment(shape_a, shape_b, k):
    """E[X^k] per X ~ Beta(A,B), come rapporto B(A+k,B)/B(A,B)."""
    value = Fr(1)
    for j in range(k):
        value *= (shape_a + j) / (shape_a + shape_b + j)
    return value


def latex_number(q):
    """Un razionale in LaTeX, con il segno davanti alla frazione."""
    if q.denominator == 1:
        return str(q.numerator)
    sign = "-" if q < 0 else ""
    return f"{sign}\\frac{{{abs(q.numerator)}}}{{{q.denominator}}}"


def random_target(rng, letter, with_z):
    """Un polinomio come dizionario {(k, j): c} per c x^k z^j, e il suo LaTeX."""
    terms, parts = {}, []
    if with_z and rng.random() < 0.5:
        k = rng.randint(1, 4)
        for i in range(k + 1):
            terms[(i, k - i)] = terms.get((i, k - i), 0) + comb(k, i) * (-1) ** (k - i)
        return terms, f"({letter}-z)^{{{k}}}"
    for k in range(rng.randint(0, 4) + 1):
        c = rng.randint(-3, 3)
        j = rng.randint(0, 1) if with_z else 0
        if not c:
            continue
        terms[(k, j)] = terms.get((k, j), 0) + c
        factor = (f"{letter}^{{{k}}}" if k else "") + ("z" if j else "")
        parts.append(("+" if c > 0 and parts else "") + (str(c) if not factor or abs(c) != 1 else ("-" if c < 0 else "")) + factor)
    return terms, "".join(parts) or "0"


def expected_mean(terms, shape_a, shape_b, z):
    """La media esatta del polinomio sotto Beta(A,B), con z fissato."""
    return sum(Fr(c) * moment(shape_a, shape_b, k) * z ** j for (k, j), c in terms.items())


def main():
    if len(sys.argv) != 5:
        print(__doc__)
        return 2
    engine, seed, count, folder = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
    work = Path(folder)
    work.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)
    oracle = runpy.run_path(str(Path(__file__).with_name("latex_oracle.py")))

    # Le richieste: (testo, descrizione per l'oracolo).
    shapes = [Fr(-1), Fr(0), Fr(1, 2), Fr(1), Fr(3, 2), Fr(2), Fr(3), Fr(5, 2)]
    requests = []
    for _ in range(count):
        a, b = rng.choice(shapes), rng.choice(shapes)
        s, f = Fr(rng.randint(0, 5)), Fr(rng.randint(0, 5))
        roll = rng.random()
        if roll < 0.08:
            s = Fr(-1)
        elif roll < 0.16:
            f = Fr(1, 2)
        terms, target = random_target(rng, "x", rng.random() < 0.4)
        text = f"\\operatorname{{BetaUpdate}}_{{x}}({latex_number(a)},{latex_number(b)},{latex_number(s)},{latex_number(f)},{target})"
        requests.append((text, ("numeric", a + s, b + f, s, f, terms)))
    for _ in range(max(1, count // 4)):
        improper = rng.random() < 0.3
        terms, target = random_target(rng, "p", False)
        prior = "0,0" if improper else "a,b"
        requests.append((f"\\operatorname{{BetaUpdate}}_{{p}}({prior},t,n-t,{target})", ("symbolic", improper, terms)))

    path = work / "beta_updates.tex"
    path.write_text("\\begin{enumerate}\n" + "\n".join(f"\\item $\\displaystyle {t}$" for t, _ in requests) + "\n\\end{enumerate}\n")
    proc = subprocess.run([engine, str(path)], capture_output=True, text=True, timeout=900)
    (work / "results.log").write_text(proc.stdout + proc.stderr)
    lines = {int(m.group(1)): m.group(2) for m in re.finditer(r"^\s*(\d+)\. (.*)$", proc.stdout, re.M)}

    def value(latex, env):
        parser = oracle["Parser"](latex)
        tree = parser.expr()
        if parser.peek()[0] != "END":
            raise SystemExit("Unread output: " + latex)
        return oracle["val"](tree, env)

    bugs = checked = refused = 0
    answer = re.compile(r"verificato: \\operatorname\{Beta\}\\left\((.*?),\\ (.*?)\\right\),\\quad \\widehat g=(.*?)"
                        r"(\\quad\\text\{for \}.*)?$")
    for number, (text, data) in enumerate(requests, 1):
        line = lines.get(number, "")
        found = answer.search(line) if line.startswith("RISOLTO") else None
        if data[0] == "numeric":
            _, shape_a, shape_b, s, f, terms = data
            admissible = s.denominator == 1 and s >= 0 and f.denominator == 1 and f >= 0 and shape_a > 0 and shape_b > 0
            if not admissible:
                if line.startswith("RISOLTO"):
                    print(f"BUG answered an inadmissible request: {text}\n    {line}")
                    bugs += 1
                refused += 1
                continue
            if not found:
                print(f"SUSPECT no answer: {text}\n    {line[:200]}")
                continue
            for z in (Fr(0), Fr(1, 3), Fr(-2)):
                env = {"z": z}
                got = (value(found.group(1), env), value(found.group(2), env), value(found.group(3), env))
                want = (shape_a, shape_b, expected_mean(terms, shape_a, shape_b, z))
                if got != want:
                    print(f"BUG {text} at z={z}: {got} vs {want}")
                    bugs += 1
                    break
                checked += 1
        else:
            _, improper, terms = data
            if not found:
                print(f"SUSPECT no answer: {text}\n    {line[:200]}")
                continue
            if not found.group(4):
                print(f"BUG symbolic answer without its condition: {text}\n    {line}")
                bugs += 1
            for _ in range(5):
                n = rng.randint(2, 9)
                t = rng.randint(1, n - 1) if improper else rng.randint(0, n)
                a, b = (Fr(0), Fr(0)) if improper else (Fr(rng.randint(1, 9), rng.randint(1, 4)), Fr(rng.randint(1, 9), rng.randint(1, 4)))
                env = {"a": a, "b": b, "n": Fr(n), "t": Fr(t)}
                shape_a, shape_b = a + t, b + n - t
                got = (value(found.group(1), env), value(found.group(2), env), value(found.group(3), env))
                want = (shape_a, shape_b, expected_mean(terms, shape_a, shape_b, Fr(0)))
                if got != want:
                    print(f"BUG {text} at a={a}, b={b}, n={n}, t={t}: {got} vs {want}")
                    bugs += 1
                    break
                checked += 1
    print(f"seed {seed}: {len(requests)} requests, {checked} evaluations matched, {refused} inadmissible, {bugs} BUG")
    return 1 if bugs else 0


if __name__ == "__main__":
    sys.exit(main())
