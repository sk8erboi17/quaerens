"""Verifica gli intervalli stampati da minimo e massimo contro l'evento di rango.

Uso: python3 -I fuzz_order_intervals.py <eseguibile> <seme> <quanti> <cartella>
Per ogni modello genera T da un rango uniforme razionale u. La probabilità
cumulata del rango si calcola esattamente contando n confronti indipendenti.
La verifica legge gli estremi LaTeX restituiti e controlla che contengano il
parametro proprio ai ranghi centrali. Si escludono le uguaglianze di
frontiera dal confronto numerico; i certificati ricontrollano gli estremi esatti.
"""
from fractions import Fraction
from math import comb, log, log1p
from pathlib import Path
import random
import re
import runpy
import subprocess
import sys


def main():
    """Confronta l'intervallo restituito con eventi generati senza chiamare il motore."""
    engine, seed, count, folder = sys.argv[1:]
    work = Path(folder)
    work.mkdir(parents=True, exist_ok=True)
    reader = runpy.run_path(str(Path(__file__).with_name("latex_oracle.py")))
    rng = random.Random(int(seed))
    records = []
    items = []
    for _ in range(int(count)):
        n, a = rng.randint(1, 10), rng.randint(1, 6)
        family = rng.choice(("LocationCI", "ScaleCI"))
        extreme = rng.choice(("min", "max"))
        quantiles = [(rf"u^{{\frac{{1}}{{{a}}}}}", lambda u,a=a: float(u)**(1/a)),
                     (r"-\ln(1-u)", lambda u: -log1p(-float(u))),
                     (r"\frac{u}{1-u}", lambda u: u/(1-u)),
                     (rf"{a}u+1", lambda u,a=a: a*u+1)]
        if family == "LocationCI":
            quantiles.append((rf"u-{a}", lambda u,a=a: u-a))
        text, quantile = rng.choice(quantiles)
        records.append((n,family,extreme,quantile))
        items.append(rf"\item $\displaystyle \operatorname{{{family}}}_{{{n}}}(\{extreme},{text})$")
    path = work / "order_intervals.tex"
    path.write_text("\\begin{enumerate}\n" + "\n".join(items) + "\n\\end{enumerate}\n")
    proc = subprocess.run([engine,str(path)],capture_output=True,text=True)
    (work / "results.log").write_text(proc.stdout + proc.stderr)
    lines = re.findall(r"^\s*\d+\. (.+)$", proc.stdout, re.M)
    if len(lines) != len(records):
        raise SystemExit("missing outcomes")

    def expression(text):
        parser = reader["Parser"](text)
        tree = parser.expr()
        assert parser.peek()[0] == "END", text
        return tree

    checked = 0
    for (n,family,extreme,quantile),line in zip(records,lines):
        if not line.startswith("SOLVED"):
            raise SystemExit(f"Unanswered: {line}")
        answer = line.split("certificate checked: ",1)[1]
        lower, rest = answer.removeprefix(r"\left[").split(r",\ ",1)
        upper, ranks = rest.split(r"\right]\quad L=")
        low, high = ranks.split(r",\quad H=")
        lower, upper, low, high = map(expression,(lower,upper,low,high))
        p = Fraction(rng.randint(1, 9), 12)
        theta = Fraction(rng.randint(1, 20) if family == "ScaleCI" else rng.randint(-10,10), rng.randint(1,4))
        env = {"p": p}
        env.update(L=reader["val"](low,env),H=reader["val"](high,env))
        for k in range(1,56):
            u = Fraction(k,56)
            cumulative = u**n if extreme == "max" else 1-(1-u)**n
            if min(abs(cumulative-p/2),abs(cumulative-(1-p/2))) < Fraction(1,10**11):
                continue
            env["T"] = theta*quantile(u) if family == "ScaleCI" else theta+quantile(u)
            lo,hi = reader["val"](lower,env),reader["val"](upper,env)
            if (lo <= theta <= hi) != (p/2 < cumulative < 1-p/2):
                raise SystemExit(f"BUG {answer}: n={n}, p={p}, rank={u}, parameter={theta}")
            checked += 1
    # Per le coperture con scarti arbitrari la legge uniforme viene divisa
    # nei tre pezzi prima, dentro e dopo l'intervallo. Per avere l'estremo
    # nel pezzo centrale se ne sceglie almeno uno lì e tutti gli altri dal
    # lato compatibile. Le lunghezze e tutti i confronti sono razionali.
    designs = [(rng.randint(1,8),rng.randrange(2),rng.randint(1,5),rng.randint(-4,4)) for _ in records]
    items = [rf"\item $\displaystyle \operatorname{{LocationCoverage}}_{{{n}}}(\{('min','max')[maximum]},{a}u+({b}))$"
             for n,maximum,a,b in designs]
    path = work / "location_coverage.tex"
    path.write_text("\\begin{enumerate}\n" + "\n".join(items) + "\n\\end{enumerate}\n")
    proc = subprocess.run([engine,str(path)],capture_output=True,text=True)
    (work / "coverage.log").write_text(proc.stdout + proc.stderr)
    lines = re.findall(r"^\s*\d+\. (.+)$", proc.stdout, re.M)
    if len(lines) != len(designs):
        raise SystemExit("missing coverage outcomes")
    for (n,maximum,a,b),line in zip(designs,lines):
        if not line.startswith("SOLVED"):
            raise SystemExit(f"Unanswered: {line}")
        answer = line.split("certificate checked: ",1)[1]
        args, tail = answer.split(r"\quad F(Y)=\min\!\left(1,\max\!\left(0,",1)
        inverse, tail = tail.split(r"\right)\right),\quad ",1)
        inverse = expression(inverse)
        g = expression(tail.split("=",1)[1])
        for _ in range(24):
            c,d = sorted(Fraction(rng.randint(-15,15),2) for _ in range(2))
            left = max(0,min(a,-d-b))/Fraction(a)
            right = max(0,min(a,b+a+c))/Fraction(a)
            middle = 1-left-right
            expected = sum(comb(n,k)*middle**k*(left if maximum else right)**(n-k) for k in range(1,n+1))
            masses = []
            for y in (-c,-d):
                prob = min(Fraction(1),max(Fraction(0),reader["val"](inverse,{"Y":y})))
                masses.append(prob if n == 1 else reader["val"](g,{"V":prob}))
            assert args == ("F(-C)-F(-D)" if n == 1 else "G(F(-C))-G(F(-D))")
            if expected != masses[0]-masses[1]:
                raise SystemExit(f"BUG {answer}: c={c}, d={d}, expected {expected}")
            if n==1 and b<=-d<=-c<=b+a and reader["val"](g, {"C":c,"D":d}) != expected:
                raise SystemExit(f"BUG interior coverage {answer}")
            checked += 1
    # Per gli intervalli più corti si inverte numericamente la probabilità
    # cumulata del rango. Si provano tutte le ripartizioni delle due code
    # su una griglia, anche quelle lontane dalla soluzione proposta.
    shortest = []
    items = []
    for _ in records:
        maximum, n, k = rng.randrange(2), rng.randint(1,8), rng.randint(2,5)
        shapes = [(rf"{k}u-1",lambda u,k=k: k*u-1)]
        if maximum:
            shapes += [(r"\ln(u)",log),(rf"u^{{\frac{{1}}{{{k}}}}}",lambda u,k=k: u**(1/k))]
        else:
            shapes += [(r"-\ln(1-u)",lambda u: -log1p(-u)),(rf"u^{{{k}}}",lambda u,k=k: u**k)]
        text,quantile = rng.choice(shapes)
        items.append(rf"\item $\displaystyle \operatorname{{ShortestLocationCI}}_{{{n}}}(\{('min','max')[maximum]},{text})$")
        shortest.append((maximum,n,quantile))
    path = work / "shortest.tex"
    path.write_text("\\begin{enumerate}\n" + "\n".join(items) + "\n\\end{enumerate}\n")
    proc = subprocess.run([engine,str(path)],capture_output=True,text=True,check=True)
    (work / "shortest.log").write_text(proc.stdout + proc.stderr)
    lines = re.findall(r"^\s*\d+\. (.+)$",proc.stdout,re.M)
    if len(lines) != len(shortest):
        raise SystemExit("missing shortest intervals")
    comparisons = 0
    for (maximum,n,quantile),line in zip(shortest,lines):
        if not line.startswith("SOLVED"):
            raise SystemExit(f"Unanswered: {line}")
        answer = line.split("certificate checked: ",1)[1]
        lower, rest = answer.removeprefix(r"\left[").split(r",\ ",1)
        upper,ranks = rest.split(r"\right]\quad L=")
        low,high = ranks.split(r",\quad H=")
        p = rng.randint(1,10)/12
        env = {"p":p,"T":rng.randint(-8,8)}
        env.update(L=reader["val"](expression(low),env),H=reader["val"](expression(high),env))
        def cumulative(u):
            return u**n if maximum else 1-(1-u)**n
        if abs(cumulative(env["H"])-cumulative(env["L"])-(1-p)) > 1e-10:
            raise SystemExit(f"BUG incorrect mass: {answer}")
        lo,hi = (reader["val"](expression(t),env) for t in (lower,upper))
        if max(abs(lo-env["T"]+quantile(env["H"])),abs(hi-env["T"]+quantile(env["L"]))) > 1e-9:
            raise SystemExit(f"BUG incorrect endpoints: {answer}")
        def percentile(s):
            left,right=0.,1.
            if 0<s<1:
                for _ in range(52):
                    mid=(left+right)/2
                    if cumulative(mid)<s:
                        left=mid
                    else:
                        right=mid
                return quantile((left+right)/2)
            return quantile(s)
        for i in range(41):
            c=p*i/40
            try:
                width=percentile(1. if i==40 else 1-p+c)-percentile(c)
            except ValueError:
                # Il quantile logaritmico può divergere al bordo concorrente.
                width=float("inf")
            if hi-lo>width+1e-8:
                raise SystemExit(f"BUG shorter competitor: {answer}, tail={c}")
            comparisons+=1
    # Probabilità per conteggio binomiale: almeno un uniforme sotto r
    # per il minimo, tutti sotto r per il massimo. Il risultato deve
    # ricostruire il quantile di popolazione nel rango r scelto a priori.
    path = work / "percentiles.tex"
    actual = [text.replace(r"\operatorname{"+family+"}",r"\operatorname{OrderQuantile}")
              for text,(_,family,_,_) in zip((work/"order_intervals.tex").read_text().splitlines()[1:-1],records)]
    path.write_text("\\begin{enumerate}\n"+"\n".join(actual)+"\n\\end{enumerate}\n")
    run = subprocess.run([engine,str(path)],capture_output=True,text=True,check=True)
    (work/"percentiles.log").write_text(run.stdout)
    answers = re.findall(r"certificate checked: (.+)",run.stdout)
    if len(answers) != len(records):
        raise SystemExit("missing certified order quantiles")
    for (n,_,extreme,quantile),answer in zip(records,answers):
        result = expression(answer)
        for r in (Fraction(1,4),Fraction(1,2),Fraction(3,4)):
            hits = range(1,n+1) if extreme == "min" else (n,)
            p = sum(comb(n,j)*r**j*(1-r)**(n-j) for j in hits)
            actual_value = reader["val"](result,{"p":p})
            if abs(float(actual_value)-float(quantile(r))) > 1e-8:
                raise SystemExit(f"BUG quantile {answer} at {p} for {extreme} of {n}")
    print(f"{count}/{count} intervals, {count} coverage functions, {checked} events matched. "
          f"{count} shortest intervals, {comparisons} candidate widths and {3*len(records)} quantiles checked. Seed {seed}")


if __name__ == "__main__":
    main()
