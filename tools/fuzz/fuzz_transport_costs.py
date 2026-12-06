"""Confronta due formule di trasporto con il minimo su tutte le permutazioni.

Uso: python3 -I fuzz_transport_costs.py <eseguibile> <seme> <quanti> <cartella>
Per campioni equiprobabili una matrice di accoppiamento, moltiplicata per
il numero di atomi, è doppiamente stocastica. Il minimo di un costo lineare
si raggiunge su una matrice di permutazione. Ogni permutazione è provata
senza usare l'accoppiamento dei quantili per scegliere la migliore.
"""
from fractions import Fraction
from itertools import permutations
from pathlib import Path
import random
import re
import runpy
import subprocess
import sys


def main():
    """Integra esattamente sia i quantili stampati sia le aree fra le CDF."""
    engine,seed,count,folder=sys.argv[1:]
    work=Path(folder)
    work.mkdir(parents=True,exist_ok=True)
    rng=random.Random(int(seed))
    oracle=runpy.run_path(str(Path(__file__).with_name("latex_oracle.py")))
    models,items=[],[]
    for _ in range(int(count)):
        c,b=rng.randint(-3,3),rng.randint(-2,2)
        knots=[(rng.randint(-4,4),rng.randint(1,4)) for _ in range(rng.randint(0,4))]
        cost=f"{c}+({b})u"+"".join(rf"+{w}\left|u-({k})\right|" for k,w in knots)
        models.append((c,b,knots))
        items.append(rf"\item $\displaystyle \operatorname{{TransportCost}}_{{F,G}}({cost})$")
    path=work/"transport.tex"
    path.write_text("\\begin{enumerate}\n"+"\n".join(items)+"\n\\end{enumerate}\n")
    proc=subprocess.run([engine,str(path)],capture_output=True,text=True)
    (work/"results.log").write_text(proc.stdout+proc.stderr)
    answers=re.findall(r"^\s*\d+\. SOLVED .*?certificate checked: (.+)$",proc.stdout,re.M)
    if len(answers)!=len(models):
        raise SystemExit(f"Unanswered: {len(models)-len(answers)}")

    def tree(text):
        parser=oracle["Parser"](text)
        result=parser.expr()
        assert parser.peek()[0]=="END",text
        return result

    term=re.compile(r"\\int_\{-\\infty\}\^\{\\infty\}\\left\|F\(([^()]*)\)-G\(t\)\\right\|\\,dt")
    tested=0
    for answer,(c,b,knots) in zip(answers,models):
        first,second=answer.split(" = ")
        left=tree(first.removeprefix(r"\int_0^1 ").removesuffix(r"\,dv").replace("F^{-1}(v)","x").replace("G^{-1}(v)","y"))
        m=rng.randint(2,6)
        xs,ys=([Fraction(rng.randint(-8,8),2) for _ in range(m)] for _ in range(2))
        cost=lambda u: c+b*u+sum(w*abs(u-k) for k,w in knots)
        expected=min(sum(cost(x-y) for x,y in zip(xs,perm))/m for perm in permutations(ys))
        tested+=1
        quantile=sum(oracle["val"](left,{"x":x,"y":y}) for x,y in zip(sorted(xs),sorted(ys)))/m
        def rectangle(match):
            shift=oracle["val"](tree(match[1]),{"t":Fraction(0)})
            cuts=sorted(set([x-shift for x in xs]+ys))
            area=Fraction(0)
            for a,d in zip(cuts,cuts[1:]):
                t=(a+d)/2
                area+=(d-a)*abs(sum(x<=t+shift for x in xs)-sum(y<=t for y in ys))/m
            return rf"\left(\frac{{{area.numerator}}}{{{area.denominator}}}\right)"
        right=term.sub(rectangle,second).replace(r"\mu_{F}","x").replace(r"\mu_{G}","y")
        via_cdf=oracle["val"](tree(right),{"x":sum(xs)/m,"y":sum(ys)/m})
        if expected!=quantile or expected!=via_cdf:
            raise SystemExit(f"BUG {answer}, expected {expected}, quantiles {quantile}, CDFs {via_cdf}")
    print(f"{tested} exact transport minima matched both printed integrals. Seed {seed}")


if __name__=="__main__":
    main()
