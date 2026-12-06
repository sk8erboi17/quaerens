"""Confronta le probabilità stampate con una somma condizionata sul conteggio iniziale.

Uso: python3 -I fuzz_thinning.py <eseguibile> <seme> <quanti> <cartella>
Per le due leggi a supporto infinito, oltre l'ultimo conteggio il rapporto
tra masse consecutive decresce. La coda geometrica maggiora l'intera massa
omessa e quindi anche l'errore per ogni possibile conteggio trattenuto.
"""
from decimal import Decimal, localcontext
from fractions import Fraction
from math import comb
from pathlib import Path
import random
import re
import runpy
import subprocess
import sys


def decimal(value):
    """Traduce il razionale nel contesto decimale ad alta precisione."""
    return Decimal(value.numerator) / Decimal(value.denominator)


def weight(base, power):
    """Un evento su zero prove ha probabilità uno anche al bordo."""
    return base ** power if power else Decimal(1)


def masses(family, shape, param):
    """Genera le masse originali fino a una coda minore di 10^-32."""
    if family == "Bin":
        for k in range(shape + 1):
            yield Decimal(comb(shape, k)) * weight(param, k) * weight(1 - param, shape - k)
        return
    mass = (-param).exp() if family == "Poisson" else param ** shape
    k = 0
    while True:
        yield mass
        ratio = param / (k + 1) if family == "Poisson" else (1 - param) * (shape + k) / (k + 1)
        if ratio < 1 and mass * ratio / (1 - ratio) < Decimal("1e-32"):
            return
        mass *= ratio
        k += 1


def main():
    """Legge famiglia, forma e parametro dal LaTeX prodotto dal motore."""
    engine, seed, count, folder = sys.argv[1:]
    work = Path(folder)
    work.mkdir(parents=True, exist_ok=True)
    rng = random.Random(int(seed))
    oracle = runpy.run_path(str(Path(__file__).with_name("latex_oracle.py")))
    families = ("Poisson", "Bin", "NegBin")
    requests = [r"\operatorname{Thin}_{p}(\operatorname{"+name+"}("+
                ("q" if name == "Poisson" else "n,q")+"))" for name in families]
    path = work / "counts.tex"
    path.write_text("\\begin{enumerate}\n"+"\n".join(r"\item $\displaystyle "+s+"$" for s in requests)+"\n\\end{enumerate}\n")
    proc = subprocess.run([engine,str(path)],capture_output=True,text=True,check=True)
    (work / "results.log").write_text(proc.stdout)
    answers = re.findall(r"certificate checked: \\operatorname\{(\w+)\}\\left\((.*?)\\right\)",proc.stdout)
    if [a[0] for a in answers] != list(families):
        raise SystemExit("Incorrect or missing named distribution")

    checked = 0
    with localcontext() as context:
        context.prec = 55
        for _ in range(int(count)):
            for family, args in answers:
                n = rng.randint(1,6)
                q = Fraction(rng.randint(0,20),4) if family == "Poisson" else Fraction(rng.randint(3,10),10)
                p = Fraction(rng.randint(0,12),12)
                env = {"n":Fraction(n), "q":q, "p":p}
                values = []
                for item in args.split(","):
                    parser = oracle["Parser"](item)
                    tree = parser.expr()
                    if parser.peek()[0] != "END":
                        raise SystemExit("Unread output: "+item)
                    values.append(oracle["val"](tree,env))
                if len(values) != (1 if family=="Poisson" else 2) or (len(values)==2 and values[0]!=n):
                    raise SystemExit("BUG: wrong shape "+args)
                candidate = list(masses(family,n,decimal(values[-1])))
                by_count = [Decimal(0)]*6
                h = decimal(p)
                for k, mass in enumerate(masses(family,n,decimal(q))):
                    for j in range(min(5,k)+1):
                        by_count[j] += mass * comb(k,j) * weight(h,j) * weight(1-h,k-j)
                for j, reference in enumerate(by_count):
                    value = candidate[j] if j < len(candidate) else Decimal(0)
                    if abs(reference-value)>Decimal("1e-28"):
                        raise SystemExit(f"BUG {family}, n={n}, q={q}, p={p}, X={j}: {reference} vs {value}")
                    checked += 1
    print(f"{checked} count probabilities matched conditional summation. Seed {seed}")


if __name__ == "__main__":
    main()
