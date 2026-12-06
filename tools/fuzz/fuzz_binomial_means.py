"""Ricontrolla i momenti stampati assegnando pesi razionali a tutti i conteggi.

Uso: python3 -I fuzz_binomial_means.py <eseguibile> <seme> <quanti> <cartella>
"""
from fractions import Fraction
from itertools import product
from math import comb
from pathlib import Path
import random
import re
import runpy
import subprocess
import sys


def main():
    """Confronta le espressioni simboliche con medie finite sotto più leggi."""
    engine,seed,count,folder=sys.argv[1:]
    work=Path(folder)
    work.mkdir(parents=True,exist_ok=True)
    rng=random.Random(int(seed))
    oracle=runpy.run_path(str(Path(__file__).with_name("latex_oracle.py")))
    items,records=[],[]
    for _ in range(int(count)):
        a,b,c=(rng.randint(-3,3) for _ in range(3))
        degree=rng.randrange(5)
        divisor=rng.choice(("n","n+1","1-p","p","2"))
        body=rf"\frac{{({a}X+({b})p)^{{{degree}}}+({c})X}}{{{divisor}}}"
        items.append(rf"\item $\displaystyle \operatorname{{Mean}}_{{X\sim\operatorname{{Bin}}(n,p)}}({body})$")
        records.append((a,b,c,degree,divisor))
    path=work/"binomial_means.tex"
    path.write_text("\\begin{enumerate}\n"+"\n".join(items)+"\n\\end{enumerate}\n")
    proc=subprocess.run([engine,str(path)],capture_output=True,text=True)
    (work/"results.log").write_text(proc.stdout+proc.stderr)
    answers=re.findall(r"^\s*\d+\. SOLVED .*?certificate checked: (.+)$",proc.stdout,re.M)
    if len(answers)!=len(records):
        raise SystemExit(f"Unanswered: {len(records)-len(answers)}")
    checked=0
    for answer,(a,b,c,degree,divisor) in zip(answers,records):
        parser=oracle["Parser"](answer)
        tree=parser.expr()
        assert parser.peek()[0]=="END",answer
        for n in (1,2,rng.randint(3,10)):
            for p in (Fraction(1,2),Fraction(rng.randint(1,8),9)):
                den={"n":n,"n+1":n+1,"1-p":1-p,"p":p,"2":2}[divisor]
                expected=sum(comb(n,k)*p**k*(1-p)**(n-k)*((a*k+b*p)**degree+c*k)/den for k in range(n+1))
                if oracle["val"](tree,{"n":Fraction(n),"p":p})!=expected:
                    raise SystemExit(f"BUG {answer}, n={n}, p={p}, expected {expected}")
                checked+=1
    # Per le soglie si enumerano le singole sequenze di successi. Il
    # conteggio con i coefficienti binomiali è usato solo per interpretare
    # la massa scritta nel risultato, mai per calcolare il riferimento.
    cases,items=[],[]
    for _ in records:
        width=rng.randint(1,5)
        a,b,c=(rng.randint(1,4) for _ in range(3))
        cases.append((width,a,b,c))
        cut=rf"\frac{{n}}{{{width}}}"
        branches=rf"{a}X & X<{cut} \\ {a}X+{b}p & X={cut} \\ {c}X^2 & X>{cut}"
        items.append(rf"\item $\displaystyle \operatorname{{Mean}}_{{X\sim\operatorname{{Bin}}(n,p)}}"
                     rf"(\begin{{cases}}{branches}\end{{cases}})$")
    path=work/"threshold_means.tex"
    path.write_text("\\begin{enumerate}\n"+"\n".join(items)+"\n\\end{enumerate}\n")
    proc=subprocess.run([engine,str(path)],capture_output=True,text=True)
    (work/"threshold.log").write_text(proc.stdout+proc.stderr)
    answers=re.findall(r"^\s*\d+\. SOLVED .*?certificate checked: (.+)$",proc.stdout,re.M)
    if len(answers)!=len(cases):
        raise SystemExit(f"Unanswered threshold cases: {len(cases)-len(answers)}")

    def tree(text):
        parser=oracle["Parser"](text)
        result=parser.expr()
        assert parser.peek()[0]=="END",text
        return result

    def display_value(answer,n,p):
        expression,weight=answer.split(r"\quad w_{X}=")
        mass=tree(weight)
        baseline,terms=expression.split(r" + \left(",1)
        value=oracle["val"](tree(baseline),{"n":Fraction(n),"p":p})
        tie,tail=terms.split(r"\,w_{X} + ",1)
        cut_start=r"\sum_{\substack{0\le X\le n\\ X"
        tie_factor,tie_cut=tie.split(r"\right)"+cut_start+"=")
        tail_cut,tail_factor=tail.removeprefix(cut_start+">").split(r"}}\left(")
        tie_cut=tree(tie_cut.removesuffix("}}"))
        tail_cut=tree(tail_cut)
        tie_factor=tree(tie_factor)
        tail_factor=tree(tail_factor.removesuffix(r"\right)\,w_{X}"))
        for k in range(n+1):
            env={"X":Fraction(k),"n":Fraction(n),"p":p}
            weight=oracle["val"](mass,env)
            if k==oracle["val"](tie_cut,env):
                value+=weight*oracle["val"](tie_factor,env)
            if k>oracle["val"](tail_cut,env):
                value+=weight*oracle["val"](tail_factor,env)
        return value

    for answer,(width,a,b,c) in zip(answers,cases):
        for n in (1,rng.randint(2,7)):
            p=Fraction(rng.randint(1,6),7)
            expected=Fraction(0)
            for tosses in product((0,1),repeat=n):
                k=sum(tosses)
                g=a*k if k*width<n else a*k+b*p if k*width==n else c*k*k
                expected+=p**k*(1-p)**(n-k)*g
            if display_value(answer,n,p)!=expected:
                raise SystemExit(f"BUG {answer}, n={n}, p={p}, expected {expected}")
            checked+=1
    print(f"{count} polynomial means and {count} threshold means, {checked} exact averages matched. Seed {seed}")


if __name__=="__main__":
    main()
