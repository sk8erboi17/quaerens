"""Integra i pesi di coda stampati contro leggi atomiche, anche condizionate.

Uso: python3 -I fuzz_tail_expectations.py <eseguibile> <seme> <quanti> <cartella>
Gli atomi partizionano i semiassi in intervalli a probabilità di coda
costante. Per i polinomi di grado al più quattro qui generati la regola di
Simpson integra esattamente il peso stampato (grado al più tre).
"""
from fractions import Fraction
from pathlib import Path
import random
import re
import runpy
import subprocess
import sys


def main():
    """Confronta l'integrale delle code con la media diretta in ogni strato."""
    engine,seed,count,folder=sys.argv[1:]
    work=Path(folder)
    work.mkdir(parents=True,exist_ok=True)
    rng=random.Random(int(seed))
    oracle=runpy.run_path(str(Path(__file__).with_name("latex_oracle.py")))
    models,items=[],[]
    for _ in range(int(count)):
        coeff=[rng.randint(-4,4) for _ in range(rng.randint(1,5))]
        nonnegative,conditional=(rng.choice((False,True)) for _ in range(2))
        sub="X"+(r"\ge0" if nonnegative else "")+(r"\mid\mathcal{A}" if conditional else "")
        function="+".join(rf"({a})X^{{{j}}}" for j,a in enumerate(coeff))
        models.append((coeff,nonnegative,conditional))
        items.append(rf"\item $\displaystyle \operatorname{{TailExpectation}}_{{{sub}}}({function})$")
    path=work/"tail_expectations.tex"
    path.write_text("\\begin{enumerate}\n"+"\n".join(items)+"\n\\end{enumerate}\n")
    proc=subprocess.run([engine,str(path)],capture_output=True,text=True)
    (work/"results.log").write_text(proc.stdout+proc.stderr)
    answers=re.findall(r"^\s*\d+\. SOLVED .*?certificate checked: (.+)$",proc.stdout,re.M)
    if len(answers)!=len(models):
        raise SystemExit(f"Unanswered: {len(models)-len(answers)}")

    def tree(text):
        parser=oracle["Parser"](text)
        expr=parser.expr()
        assert parser.peek()[0]=="END",text
        return expr

    checked=0
    for answer,(coeff,nonnegative,conditional) in zip(answers,models):
        strata=[[(Fraction(rng.randint(0 if nonnegative else -8,8),2),rng.randint(1,5))
                 for _ in range(rng.randint(2,7))] for _ in range(3)]
        for atoms in strata if conditional else [sum(strata,[])]:
            total=sum(w for _,w in atoms)
            expected=sum(w*sum(a*x**j for j,a in enumerate(coeff)) for x,w in atoms)/total
            cuts=sorted({Fraction(0)}|{x for x,_ in atoms})
            expression=answer
            upper=r"\Pr(X>t\mid\mathcal{A})" if conditional else r"\left(1-F_{X}(t)\right)"
            lower=r"\Pr(X\le t\mid\mathcal{A})" if conditional else r"F_{X}(t)"
            for positive,opening,tail in [(True,r"\int_{0}^{\infty}",upper),(False,r"\int_{-\infty}^{0}",lower)]:
                if opening not in expression:
                    continue
                before,rest=expression.split(opening,1)
                weight,after=rest.split(tail+r"\,dt",1)
                function=tree(weight if weight else "1")
                area=Fraction(0)
                for a,b in zip(cuts,cuts[1:]):
                    if positive and a<0 or not positive and b>0:
                        continue
                    middle=(a+b)/2
                    mass=sum(w for x,w in atoms if (x>middle)==positive)
                    values=[oracle["val"](function,{"t":v}) for v in (a,middle,b)]
                    area+=(b-a)*(values[0]+4*values[1]+values[2])*mass/(6*total)
                expression=before+rf"\left(\frac{{{area.numerator}}}{{{area.denominator}}}\right)"+after
            if oracle["val"](tree(expression),{})!=expected:
                raise SystemExit(f"BUG {answer}, expected {expected}")
            checked+=1
    print(f"{count} symbolic expectations, {checked} direct atomic and conditional means matched. Seed {seed}")


if __name__=="__main__":
    main()
