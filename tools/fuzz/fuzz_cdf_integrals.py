"""Integra due CDF a gradini sulle celle dei loro salti, con razionali esatti.

Uso: python3 -I fuzz_cdf_integrals.py <eseguibile> <seme> <quanti> <cartella>
"""
from fractions import Fraction
from pathlib import Path
import random
import re
import runpy
import subprocess
import sys


def main():
    """Confronta il risultato stampato con l'area dei rettangoli di ogni legge."""
    engine,seed,count,folder=sys.argv[1:]
    work=Path(folder)
    work.mkdir(parents=True,exist_ok=True)
    rng=random.Random(int(seed))
    reader=runpy.run_path(str(Path(__file__).with_name("latex_oracle.py")))
    expected,items=[],[]
    for _ in range(int(count)):
        s=Fraction(rng.choice([i for i in range(-10,11) if i]),rng.randint(1,7))
        h,k=(rng.randint(-12,12) for _ in range(2))
        atoms=[(rng.randint(-8,8),rng.randint(1,7)) for _ in range(rng.randint(1,8))]
        mass=sum(w for _,w in atoms)
        cuts=sorted({(y-z)/s for y,_ in atoms for z in (h,k)})
        area=Fraction(0)
        for left,right in zip(cuts,cuts[1:]):
            mid=(left+right)/2
            cdfs=[Fraction(sum(w for y,w in atoms if y<=s*mid+z),mass) for z in (h,k)]
            area+=(cdfs[0]-cdfs[1])*(right-left)
        expected.append(area)
        slope=rf"\frac{{{s.numerator}}}{{{s.denominator}}}"
        items.append(rf"\item $\displaystyle \operatorname{{CDF}}_{{F}}\int_{{-\infty}}^{{\infty}}"
                     rf"\left(F({slope}x+({h}))-F({slope}x+({k}))\right)\,dx$")
    path=work/"cdf_integrals.tex"
    path.write_text("\\begin{enumerate}\n"+"\n".join(items)+"\n\\end{enumerate}\n")
    proc=subprocess.run([engine,str(path)],capture_output=True,text=True)
    (work/"results.log").write_text(proc.stdout+proc.stderr)
    lines=re.findall(r"^\s*\d+\. SOLVED .*?certificate checked: (.+)$",proc.stdout,re.M)
    if len(lines)!=len(expected):
        raise SystemExit(f"Unanswered: {len(expected)-len(lines)}")
    for line,target in zip(lines,expected):
        parser=reader["Parser"](line)
        value=reader["val"](parser.expr(),{})
        if parser.peek()[0]!="END" or value!=target:
            raise SystemExit(f"BUG expected {target}, got {line}")
    print(f"{count}/{count} matched exact integration of step CDFs. Seed {seed}")


if __name__=="__main__":
    main()
