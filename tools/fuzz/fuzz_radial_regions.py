"""Oracolo per domini radiali e famiglie a livelli quadratici.

Uso: python3 -I tools/fuzz/fuzz_radial_regions.py MOTORE CHECKER SEME NUMERO CARTELLA [--ball-unions]

L'oracolo conosce i fattori con cui genera i polinomi: attraversa gli
zeri contandone le molteplicità, senza isolarli con Sturm. Per le famiglie
di secondo grado conta le radici positive con discriminante e formule di
Viète. Le mutazioni riguardano il cambio di coordinate, le celle, le quote
critiche oppure il risultato letto dal chiamante.
"""

from fractions import Fraction
from itertools import groupby
from pathlib import Path
import operator
import random
import re
import subprocess
import sys


def scalar(value):
    x = Fraction(value)
    if x.denominator == 1:
        return str(x.numerator)
    sign = "-" if x < 0 else ""
    return sign + rf"\frac{{{abs(x.numerator)}}}{{{x.denominator}}}"


def matrix(rows):
    return r"\begin{pmatrix}" + r"\\".join("&".join(scalar(v) for v in row) for row in rows) + r"\end{pmatrix}"


def region(rng, coeff, comparison):
    fiber = r"\operatorname{PolynomialFiber}(" + matrix((v,) for v in coeff) + ",y" + comparison + "0)"
    a,b = rng.randrange(-8,9),rng.randrange(-7,8)
    if rng.getrandbits(1):
        imaginary = f"{b:+d}i" if b else ""
        center = r"\begin{pmatrix}" + str(a) + imaginary + r"\end{pmatrix}"
        return r"\operatorname{ComplexRadialRegion}(" + center + "," + fiber + ")"
    u,v,w = rng.randrange(1,6),rng.randrange(-4,5),rng.randrange(1,6)
    metric = matrix(((u*u,u*v),(u*v,v*v+w*w)))
    return r"\operatorname{QuadraticRegion}(" + metric + "," + matrix(((a,),(b,))) + "," + fiber + ")"


def multiply(p, q):
    out = [0]*(len(p)+len(q)-1)
    for i,x in enumerate(p):
        for j,y in enumerate(q):
            out[i+j] += x*y
    return out


def domain_case(rng):
    tests = {"=":operator.eq,r"\ne":operator.ne,">":operator.gt,r"\ge":operator.ge,"<":operator.lt,r"\le":operator.le}
    comparison = rng.choice(list(tests))
    test = tests[comparison]
    roots = [Fraction(rng.randrange(-3,6),rng.randrange(1,4)) for _ in range(rng.randrange(5))]
    lead = rng.choice((-2,-1,0,1,2))
    polynomial = [lead]
    for root in roots:
        polynomial = multiply(polynomial,[-root,1])
    if rng.getrandbits(1):
        polynomial = multiply(polynomial,[rng.randrange(1,5),0,1])
    if not lead:
        roots = []
    positive = sorted({r for r in roots if r > 0},reverse=True)
    sign = (lead>0)-(lead<0)
    cells = [test(sign,0)]
    for root in positive:
        cells.append(test(0,0))
        sign *= (-1)**roots.count(root)
        cells.append(test(sign,0))
    cells.append(test(0 if 0 in roots else sign,0))
    cells.reverse()
    components = sum(int(state) for state,_ in groupby(cells))
    center = int(cells[0])
    circles = components-center
    compact = not cells[-1] and all(not cells[i] or (cells[i-1] and cells[i+1]) for i in range(1,len(cells)-1,2))
    domain = region(rng, polynomial, comparison)
    mode = rng.randrange(5)
    simple = (("Model",f"({center},{circles})"),("Compactness",str(int(compact))),("Connectedness",str(int(components <= 1))))
    if mode < 3:
        name,answer = simple[mode]
        return rf"\operatorname{{Region{name}}}({domain})",answer
    degree = rng.randrange(4)
    rank = [components,circles,0,0][degree]
    if mode == 3:
        field = rng.choice([r"\mathbb{Q}",r"\mathbb{F}_{2}",r"\mathbb{F}_{5}"])
        return rf"\operatorname{{RegionBetti}}_{{{field}}}({degree},{domain})",str(rank)
    z = r"\mathbb{Z}"
    answer = r"\{0\}" if not rank else z if rank == 1 else z+"^{"+str(rank)+"}"
    return rf"\operatorname{{RegionHomology}}_{{{z}}}({degree},{domain})",answer


def level_case(rng):
    a = rng.choice((-3,-2,-1,1,2,3))
    b,c = rng.randrange(-8,9),rng.randrange(-5,6)
    vertex = Fraction(-b,2*a)
    events = {Fraction(c)}
    if vertex > 0:
        events.add(c+b*vertex+a*vertex*vertex)
    events = sorted(events)
    levels = [events[0]-1]
    for i,event in enumerate(events):
        levels.extend((event,(event+events[i+1])/2 if i+1<len(events) else event+1))
    rows = []
    for i,level in enumerate(levels):
        discriminant = b*b-4*a*(c-level)
        if discriminant < 0:
            roots = 0
        elif discriminant == 0:
            roots = int(vertex > 0)
        elif c == level:
            roots = int(vertex > 0)
        elif (c-level)*a < 0:
            roots = 1
        else:
            roots = 2*int(vertex > 0)
        rows.append((i%2,level,int(c == level),roots))
    return r"\operatorname{RegionLevelDiagram}(" + region(rng,[c,b,a],"=") + ")",matrix(rows)


def ball_union_case(rng):
    """I fori di una griglia rettangolare si leggono nel piano stesso.
    Ogni rettangolo ha una sola regione scoperta fino alla soglia del
    circoraggio; un foro nasce quando entrambi i lati sono coperti.
    """
    cols,rows = rng.randrange(1,4),rng.randrange(1,3)
    dx,dy = rng.randrange(1,6),rng.randrange(1,6)
    ox,oy = rng.randrange(-8,9),rng.randrange(-8,9)
    points = [(ox+i*dx,oy+j*dy) for i in range(cols) for j in range(rows)]
    rng.shuffle(points)
    h,v = Fraction(dx*dx,4),Fraction(dy*dy,4)
    r2 = rng.choice([0,h,v,(max(h,v)+h+v)/2,h+v,h+v+1])
    radius = r"\sqrt{" + scalar(r2) + "}"
    components = (cols if r2<h else 1)*(rows if r2<v else 1)
    holes = (cols-1)*(rows-1) if r2>=max(h,v) and r2<h+v else 0
    k = rng.choice((0,1,1,2))
    field = rng.choice([r"\mathbb{Q}",r"\mathbb{F}_{2}",r"\mathbb{F}_{3}"])
    cover = rng.choice(["ClosedBalls","VoronoiBalls"])
    query = rf"\operatorname{{BallUnionBetti}}_{{{field}}}({k},{radius},\operatorname{{{cover}}}(" + matrix(points) + "))"
    return query,str([components,holes,0][k])


def main():
    balls = sys.argv[6:] == ["--ball-unions"]
    if len(sys.argv) != 6 and not balls:
        raise SystemExit("usage: fuzz_radial_regions.py ENGINE CHECKER SEED COUNT WORK_DIRECTORY [--ball-unions]")
    engine,checker = (str(Path(x).resolve()) for x in sys.argv[1:3])
    seed,count = map(int,sys.argv[3:5])
    if count <= 0:
        raise SystemExit("count must be positive")
    folder = Path(sys.argv[5]).resolve()
    folder.mkdir(parents=True,exist_ok=True)
    rng = random.Random(seed)
    queries = [ball_union_case(rng) if balls else level_case(rng) if i%4 == 0 else domain_case(rng) for i in range(count)]
    tex,cert = folder/"regions.tex",folder/"regions.cert"
    tex.write_text(r"\begin{enumerate}" + "\n" + "\n".join(r"\item $\displaystyle " + q + "$" for q,_ in queries)
                   + "\n" + r"\end{enumerate}" + "\n")
    proc = subprocess.run([engine,"--certificates",str(cert),str(tex)],cwd=folder,capture_output=True,text=True)
    (folder/"engine.log").write_text(proc.stdout+proc.stderr)
    results = dict(re.findall(r"^\s*(\d+)\. SOLVED [^\n]*?certificate checked: (.*)$",proc.stdout,re.M))
    for i,(_,wanted) in enumerate(queries):
        if results.get(str(i+1)) != wanted:
            raise SystemExit(f"BUG or coverage loss at item {i+1}: expected {wanted}, got {results.get(str(i+1))}")
    replay = subprocess.run([checker,str(cert)],cwd=folder,capture_output=True,text=True)
    (folder/"checker.log").write_text(replay.stdout+replay.stderr)
    if replay.returncode or len(re.findall(r"^\s*\d+\. ACCEPTED$",replay.stdout,re.M)) != count:
        raise SystemExit("incomplete standalone replay")
    forged = folder/"altered.cert"
    for i,block in enumerate(cert.read_text().strip().split("\n\n")):
        if balls:
            if i%3 == 0:
                block = re.sub(r"convex-nerve (?:balls|voronoi)", "convex-nerve rips", block, count=1)
            elif i%3 == 1:
                block = re.sub(r"(witness points \d+ \d+\nentry )(-?\d+)",lambda m:m[1]+str(int(m[2])+1),block,count=1)
            else:
                block = block.replace("\nanswer ","\nanswer wrong",1)
        elif i%4 == 0 and "witness critical-radii 1 1\n" in block:
            block = re.sub(r"(witness critical-radii 1 1\nentry )[^ ]+",r"\g<1>-1",block,count=1)
        elif i%4 == 1 and "\ncomponent " in block:
            block = re.sub(r"\ncomponent \d+ \d+ (?:square|center)","\ncomponent 0 -1 center",block,count=1)
        elif i%4 == 2:
            block = re.sub(r"(witness samples 1 \d+\nentry )[^ ]+",r"\g<1>-1",block,count=1)
        elif i%4 == 3:
            block = re.sub(r"(witness real-center 2 1\nentry )(-?\d+)",lambda m:m[1]+str(int(m[2])+1),block,count=1)
        else:
            block = block.replace("\nanswer ","\nanswer wrong",1)
        forged.write_text(block+"\n")
        denied = subprocess.run([checker,str(forged)],cwd=folder,capture_output=True,text=True)
        if not denied.returncode or "REJECTED" not in denied.stdout:
            raise SystemExit(f"BUG or unverified mutation at item {i+1}")
    family = "closed-ball union" if balls else "radial and level-family"
    print(f"PASS: {count} {family} results, {count} standalone replays and {count} rejected mutations, seed {seed}")


if __name__ == "__main__":
    main()
