"""Confronta gli intervalli stampati con la disequazione originaria.

Uso: python3 -I fuzz_quadratic_sets.py <eseguibile> <seme> <quanti> <cartella>
I confronti con le radici usano il segno e il quadrato di razionali. Si
provano anche estremi razionali, radici doppie e varianze osservate nulle.
"""
from fractions import Fraction as Q
from pathlib import Path
import operator
import random
import re
import runpy
import subprocess
import sys


def sign(value):
    """Segno esatto di un razionale."""
    return (value > 0) - (value < 0)


def compare_root(offset, delta):
    """Segno di offset-sqrt(delta) per delta non negativo."""
    return -1 if offset < 0 else sign(offset**2 - delta)


def member(region, values, x):
    """Interpreta solo l'intervallo scritto nella riga scelta."""
    a, b, c, d = (values[v] for v in "ABCD")
    if region == r"\mathbb R":
        return True
    if region == r"\varnothing":
        return False
    if region == r"(-\infty,-C/B]":
        return x <= -c/b
    if region == r"[-C/B,\infty)":
        return x >= -c/b
    if d < 0 or a == 0:
        raise ValueError("Undefined root in the active branch")
    signed = 2*a*x+b
    left = -compare_root(-signed,d)*sign(a)
    right = compare_root(signed,d)*sign(a)
    if region == "[r_-,r_+]":
        return left >= 0 and right <= 0
    if region == r"(-\infty,r_+]\cup[r_-,\infty)":
        return right <= 0 or left >= 0
    raise ValueError("Unknown interval "+region)


def prepare(answer, oracle):
    """Legge i quattro coefficienti, il dominio e tutte le righe del risultato."""
    def tree(s):
        parser = oracle["Parser"](s)
        node = parser.expr()
        if parser.peek()[0] != "END":
            raise ValueError("Unread output "+s)
        return node

    match = re.search(r"A=(.*?),\\quad B=(.*?),\\quad C=(.*?)\\\\ ",answer)
    expressions = dict(zip("ABC",(tree(e) for e in match.groups())))
    delta = re.search(r"\\\\ D=(.*?),\\quad r_",answer)
    if delta:
        expressions["D"] = tree(delta[1])
        if r"r_{\pm}=\frac{-B\pm\sqrt D}{2A}" not in answer:
            raise ValueError("Unexpected root definition")
    domain = re.search(r"\\mathcal D=\\\{x\\in\\mathbb R\\mid (.*?)>0\\\}",answer)
    bounded = re.search(r"\\mathcal D=\[([^,]+),([^]]+)\]",answer)
    if bool(domain or bounded) != (r"\mathcal D\cap " in answer):
        raise ValueError("Inconsistent domain restriction")
    rows = []
    for row in answer.split(r"\begin{cases}")[1].split(r"\end{cases}")[0].split(r"\\"):
        if not row.strip():
            continue
        interval, guard = row.strip().split(" & ")
        tests = []
        for clause in guard.split(r",\ "):
            var, relation = re.fullmatch(r"([ABCD])(\\ge|\\le|>|=|<)0",clause).groups()
            tests.append((var,{"=":operator.eq,">":operator.gt,"<":operator.lt,
                               r"\ge":operator.ge,r"\le":operator.le}[relation]))
        rows.append((interval.removeprefix("{}"),tests))
    bounds = tuple(map(tree,bounded.groups())) if bounded else ()
    return expressions, tree(domain[1]) if domain else None, bounds, rows


def main():
    """La verità di riferimento si calcola sui dati, senza risolvere la disequazione."""
    engine, seed, count, folder = sys.argv[1:]
    work = Path(folder)
    work.mkdir(parents=True,exist_ok=True)
    rng = random.Random(int(seed))
    oracle = runpy.run_path(str(Path(__file__).with_name("latex_oracle.py")))
    requests = [r"\operatorname{QuadraticSublevel}_{x}(ax^2+bx+c)",
                r"\operatorname{QuadraticSublevel}_{x}(bx+c)",
                r"\operatorname{QuadraticSublevel}_{x}(-(x-a)^2+b)",
                r"\operatorname{NormalMeanCI}_{n,x}(x,x)",
                r"\operatorname{StudentContrastCI}_{n,x}(b-ax,d-2hx+cx^2)",
                r"\operatorname{QuadraticSublevel}_{x\in[0,1]}((q-d-x(b-d))(1-q-c-x(a-c)))"]
    path = work/"quadratics.tex"
    path.write_text("\\begin{enumerate}\n"+"\n".join(r"\item $\displaystyle "+r+"$" for r in requests)+"\n\\end{enumerate}\n")
    out = subprocess.run([engine,str(path)],capture_output=True,text=True,check=True).stdout
    (work/"results.log").write_text(out)
    answers = re.findall(r"verificato: (.+)",out)
    if len(answers) != len(requests) or r"k=z_{1-\alpha/2}^{2}/(n)" not in answers[3] or r"k=t_{n-1,1-\alpha/2}^{2}/(n)" not in answers[4]:
        raise ValueError("Missing or incorrect pivot")
    total = 0
    for kind, answer in enumerate(answers):
        expressions, domain, bounds, rows = prepare(answer,oracle)
        for iteration in range(int(count)):
            env = {v:Q(rng.randrange(-5,6),rng.randrange(1,4)) for v in "abcdht"}
            env["k"] = Q(rng.randrange(1,10),rng.randrange(1,5))
            root = Q(rng.randrange(-6,7),2)
            if kind == 0 and iteration % 2 == 0:
                # La parabola ha una radice nota. Ogni quarta prova la rende doppia.
                other = root if iteration % 4 == 0 else -root+1
                env["b"] = -env["a"]*(root+other)
                env["c"] = env["a"]*root*other
            elif kind == 4 and iteration % 2 == 0:
                # Una matrice di covarianza singolare annulla la varianza in root.
                env.update(c=Q(1),d=root**2,h=root,b=env["a"]*root)
            elif kind == 3 and iteration % 2 == 0:
                env["k"],env["t"] = Q(1),root**2-root
            elif kind == 5:
                # Estremi sinistri e destri delle due ripartizioni nel punto osservato.
                for left,right in (("a","b"),("c","d")):
                    env[left],env[right] = sorted(Q(rng.randrange(11),10) for _ in range(2))
                env["q"] = Q(rng.randrange(1,6),12)
            values = {}
            for label,node in expressions.items():
                values[label] = oracle["val"](node,{**env,**values})
            values.setdefault("D",Q(0))
            active = [r for r,g in rows if all(op(values[v],0) for v,op in g)]
            if len(active) != 1:
                raise ValueError(f"Case partition failed at {env}: {active}")
            a,b,c,d,h,t,k = (env[v] for v in "abcdhtk")
            for x in {root,root**2,root-Q(1,30),root+Q(1,30),*(Q(i,3) for i in range(-16,17))}:
                if kind == 0: valid = a*x*x+b*x+c <= 0
                elif kind == 1: valid = b*x+c <= 0
                elif kind == 2: valid = -(x-a)**2+b <= 0
                elif kind == 3: valid = x>0 and (t-x)**2 <= k*x
                elif kind == 4:
                    variance = d-2*h*x+c*x*x
                    valid = variance>0 and (b-a*x)**2 <= k*variance
                else:
                    valid = 0<=x<=1 and x*b+(1-x)*d >= env["q"] and x*a+(1-x)*c <= 1-env["q"]
                admissible = domain is None or oracle["val"](domain,dict(env,x=x)) > 0
                if bounds:
                    admissible = admissible and oracle["val"](bounds[0],env) <= x <= oracle["val"](bounds[1],env)
                if (admissible and member(active[0],values,x)) != valid:
                    raise ValueError(f"BUG {requests[kind]}, {env}, x={x}, interval {active[0]}")
                total += 1
    print(f"{total} exact membership checks passed. Seed {seed}")


if __name__ == "__main__":
    main()
