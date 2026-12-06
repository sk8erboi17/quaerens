"""Verifica la dominanza quadratica senza usare il metodo del motore.

Uso: python3 -I fuzz_affine_risk.py <eseguibile> <seme> <quanti> <cartella>
Per ogni concorrente, il discriminante decide se il divario dei rischi è
non negativo per tutte le medie e le varianze. Per l'inesistenza si cercano
le pendenze su una griglia completa: i due vincoli c²<=a² e (1-c)²<=(1-a)²
hanno estremi tra ±a e 1±(1-a), tutti multipli di 1/den(a). Aggiungendo
i punti medi si prova anche l'interno di ogni intervallo fra questi estremi.
"""
from fractions import Fraction
from pathlib import Path
import random
import re
import runpy
import subprocess
import sys


def dominates(a, b, c, d):
    """Il rischio rimanente è K*v+A*u²+B*u+C per v>=0 e u reale."""
    k = a*a-c*c
    quadratic = (a-1)**2-(c-1)**2
    linear = 2*((a-1)*b-(c-1)*d)
    constant = b*b-d*d
    return (min(k, quadratic, constant) >= 0 and linear**2 <= 4*quadratic*constant
            and k+quadratic+constant > 0)


def possible(a, b):
    """A varianza nulla si deve conservare ogni punto di rischio zero."""
    if a == 1:
        return dominates(a, b, 1, 0)
    extent = 2*abs(a.numerator)
    for i in range(-extent, extent+1):
        c = Fraction(i, 2*a.denominator)
        d = (1-c)*b/(1-a)
        if dominates(a, b, c, d):
            return True
    return False


def latex(q):
    """Scrive un razionale con segno e denominatore positivo."""
    return rf"\frac{{{q.numerator}}}{{{q.denominator}}}"


def main():
    """Controlla ogni regola consegnata sull'intera classe delle distribuzioni."""
    program, seed, count, folder = sys.argv[1:]
    work = Path(folder)
    work.mkdir(parents=True, exist_ok=True)
    rng = random.Random(int(seed))
    parameters = [(Fraction(rng.randint(-12, 12), rng.randint(1, 6)),
                   Fraction(rng.randint(-8, 8), rng.randint(1, 5))) for _ in range(int(count))]
    path = work / "affine_risk.tex"
    path.write_text("\\begin{enumerate}\n" + "".join(
        rf"\item $\displaystyle \operatorname{{AffineCompetitor}}_{{x}}({latex(a)}x+{latex(b)})$" + "\n"
        for a,b in parameters) + "\\end{enumerate}\n")
    proc = subprocess.run([program, str(path)], capture_output=True, text=True)
    (work / "results.log").write_text(proc.stdout + proc.stderr)
    answers = re.findall(r"^\s*\d+\. (.+)$", proc.stdout, re.M)
    if len(answers) != len(parameters):
        raise SystemExit("missing outcomes")
    oracle = runpy.run_path(str(Path(__file__).with_name("latex_oracle.py")))
    for (a,b), line in zip(parameters, answers):
        if not line.startswith("SOLVED"):
            raise SystemExit(f"Unanswered {a}, {b}: {line}")
        answer = line.split("certificate checked: ",1)[1]
        if answer == r"\varnothing":
            right = not possible(a,b)
        else:
            parser = oracle["Parser"](answer)
            expr = parser.expr()
            assert parser.peek()[0] == "END"
            d = oracle["val"](expr, {"x": Fraction(0)})
            c = oracle["val"](expr, {"x": Fraction(1)})-d
            right = dominates(a,b,c,d)
        if not right:
            raise SystemExit(f"BUG {a}, {b}: {answer}")
    print(f"{count}/{count} passed exact risk comparisons; seed {seed}")


if __name__ == "__main__":
    main()
