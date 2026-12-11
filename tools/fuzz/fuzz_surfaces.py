"""Oracolo costruttivo per superfici, presentazioni e abelianizzazioni.

Uso: python3 -I tools/fuzz/fuzz_surfaces.py MOTORE CHECKER SEME NUMERO CARTELLA [--polygon-cw|--van-kampen]

I generatori partono da dischi, sfere, strisce e poligoni con incollamenti
noti. Suddivisioni stellari e permutazioni preservano il tipo. L'oracolo
usa queste costruzioni, senza calcolare link, parole di bordo o Smith.
"""

from pathlib import Path
import random
import re
import subprocess
import sys


def strip(width, twist):
    cells = []
    for i in range(width):
        a,b = 2*i,2*i+1
        c,d = 2*((i+1) % width),2*((i+1) % width)+1
        if twist and i+1 == width:
            c,d = d,c
        cells.extend(((a,b,c),(b,d,c)))
    return cells


def torus(width, twist):
    """Il secondo incollamento può invertire la coordinata del primo."""
    def vertex(x,y):
        if y == 3 and twist:
            x = -x
        return (y % 3)*width + x % width
    cells = []
    for x in range(width):
        for y in range(3):
            a,b,c,d = vertex(x,y),vertex(x+1,y),vertex(x,y+1),vertex(x+1,y+1)
            cells.extend(((a,b,d),(a,c,d)))
    return cells


def sample(rng):
    kind = rng.randrange(7)
    if kind == 0:
        faces, signature = [(0,1,2)], (1,0,1,1)
    elif kind == 1:
        faces, signature = [(0,1,2),(0,1,3),(0,2,3),(1,2,3)], (1,0,0,2)
    elif kind in (2,3):
        faces = strip(rng.randrange(3,6), kind == 3)
        signature = (0,1,1,0) if kind == 3 else (1,0,2,0)
    elif kind in (4,5):
        faces = torus(rng.randrange(3,5), kind == 5)
        signature = (0,2,0,0) if kind == 5 else (1,1,0,0)
    else:
        faces = [(0,1,2),(0,1,3),(0,2,4),(0,3,5),(0,4,5),(1,2,5),(1,3,4),(1,4,5),(2,3,4),(2,3,5)]
        signature = (0,1,0,1)
    size = 1+max(max(f) for f in faces)
    for _ in range(rng.randrange(3)):
        a,b,c = faces.pop(rng.randrange(len(faces)))
        faces.extend(((a,b,size),(b,c,size),(a,c,size)))
        size += 1
    labels = rng.sample(range(1,200),size)
    rng.shuffle(faces)
    rendered = []
    for f in faces:
        numbers = [labels[i] for i in f]
        rng.shuffle(numbers)
        rendered.append(r"\{" + ",".join(map(str,numbers)) + r"\}")
    complex_text = r"\{" + ",".join(rendered) + r"\}"
    mode = rng.randrange(3) if kind != 5 else rng.randrange(2)
    if mode == 0:
        return r"\operatorname{SurfaceSignature}(" + complex_text + ")", "(" + ",".join(map(str,signature)) + ")"
    name = "FundamentalAbelianization" if mode == 1 else "FundamentalGroup"
    z = r"\mathbb{Z}"
    expected = [r"\{0\}",r"\{0\}",z,z,z+"^{2}",z+r"\oplus"+z+"/2"+z,z+"/2"+z][kind]
    return rf"\operatorname{{{name}}}(" + complex_text + ")", expected


def polygon_case(rng):
    """Si parte da un albero, si aggiunge una sola circonferenza e si
    attaccano dischi con avvolgimenti noti. Il massimo comune divisore
    determina H1, mentre il numero dei dischi determina H2. Cambiare
    i versi e aggiungere percorsi avanti-indietro conserva la risposta.
    """
    import math
    n = rng.randrange(1,6)
    edges = []
    paths = [[]]
    for v in range(1,n):
        parent = rng.randrange(v)
        edge = len(edges)+1
        forward = rng.getrandbits(1)
        edges.append((parent+1,v+1) if forward else (v+1,parent+1))
        paths.append(paths[parent]+[edge if forward else -edge])
    attach = rng.randrange(n)
    loop = len(edges)+1
    edges.append((attach+1,attach+1))
    orders = [rng.randrange(-5,6) for _ in range(rng.randrange(5))]
    rows = []
    for order in orders:
        start = rng.randrange(n)
        approach = [-x for x in reversed(paths[start])] + paths[attach]
        word = approach + [loop if order>=0 else -loop]*abs(order) + [-x for x in reversed(approach)]
        if rng.getrandbits(1):
            word = ([-x for x in reversed(paths[start])] + paths[start]) + word
        rows.append([start+1]+word)
    max_length = max((len(row) for row in rows),default=1)
    def matrix(data):
        return r"\begin{pmatrix}"+r"\\".join("&".join(map(str,row)) for row in data)+r"\end{pmatrix}"
    loops = matrix([row+[0]*(max_length-len(row)) for row in rows]) if rows else r"0_{0\times 1}"
    domain = rf"\operatorname{{PolygonCW}}({n}," + matrix(edges) + "," + loops + ")"
    g = math.gcd(*orders)
    z = r"\mathbb{Z}"
    cyclic = z if not g else r"\{0\}" if g == 1 else z+"/"+str(g)+z
    mode = rng.randrange(5)
    if mode < 2:
        name = ["FundamentalGroup","FundamentalAbelianization"][mode]
        return rf"\operatorname{{{name}}}({domain})",cyclic
    if mode == 2:
        p = rng.choice((2,3,5))
        rank = int(bool(g%p))
        return rf"\operatorname{{Betti}}_{{\mathbb{{F}}_{{{p}}}}}({domain})",f"(1,{1-rank},{len(rows)-rank})"
    grade = rng.randrange(4)
    d = [1,0,len(rows)-int(bool(g)),0][grade]
    answer = cyclic if grade == 1 else z if d == 1 else z+"^{"+str(d)+"}" if d>1 else r"\{0\}"
    return rf"\operatorname{{Homology}}_{{{z}}}({grade},{domain})",answer


def cover_case(rng):
    """I due dischi impongono gli avvolgimenti a e b sulla circonferenza
    comune. Il gruppo risultante ha ordine MCD(a,b), anche quando le
    inclusioni della circonferenza nelle due parti hanno un nucleo.
    """
    import math
    n = rng.randrange(2,6)
    edges = []
    signs = []
    for i in range(n):
        positive = rng.getrandbits(1)
        a,b = i+1,1+(i+1)%n
        edges.append((a,b) if positive else (b,a))
        signs.append(i+1 if positive else -1-i)
    picks = [rng.randrange(n),rng.randrange(n)]
    for j,p in enumerate(picks):
        edges.append((n+j+1,p+1))
    orders = [rng.randrange(-5,6),rng.randrange(-5,6)]
    words = []
    for j,p in enumerate(picks):
        cycle = signs[p:]+signs[:p]
        if orders[j]<0:
            cycle = [-x for x in reversed(cycle)]
        words.append([n+j+1,n+j+1]+cycle*abs(orders[j])+[-(n+j+1)])
    padding = max(map(len,words))
    words = [row+[0]*(padding-len(row)) for row in words]
    def matrix(data):
        return r"\begin{pmatrix}"+r"\\".join("&".join(map(str,row)) for row in data)+r"\end{pmatrix}"
    membership = [3]*n+[1,2]+[3]*n+[1,2]+[1,2]
    domain = rf"\operatorname{{PolygonCW}}({n+2},"+matrix(edges)+","+matrix(words)+")"
    cover = r"\operatorname{VanKampenCover}("+domain+","+matrix((v,) for v in membership)+")"
    name = rng.choice(("FundamentalGroup","FundamentalAbelianization"))
    g = math.gcd(*orders)
    z = r"\mathbb{Z}"
    return rf"\operatorname{{{name}}}({cover})",z if not g else r"\{0\}" if g == 1 else z+"/"+str(g)+z


def main():
    polygon = sys.argv[6:] == ["--polygon-cw"]
    covers = sys.argv[6:] == ["--van-kampen"]
    if len(sys.argv) != 6 and not (polygon or covers):
        raise SystemExit("usage: fuzz_surfaces.py ENGINE CHECKER SEED COUNT WORK_DIRECTORY [--polygon-cw|--van-kampen]")
    engine,checker = (str(Path(x).resolve()) for x in sys.argv[1:3])
    seed,count = map(int,sys.argv[3:5])
    if count <= 0:
        raise SystemExit("count must be positive")
    folder = Path(sys.argv[5]).resolve()
    folder.mkdir(parents=True,exist_ok=True)
    rng = random.Random(seed)
    sample_case = cover_case if covers else polygon_case if polygon else sample
    queries = [sample_case(rng) for _ in range(count)]
    tex,cert = folder/"surfaces.tex",folder/"surfaces.cert"
    tex.write_text(r"\begin{enumerate}" + "\n" + "\n".join(r"\item $\displaystyle " + q + "$" for q,_ in queries)
                   + "\n" + r"\end{enumerate}" + "\n")
    proc = subprocess.run([engine,"--certificates",str(cert),str(tex)],cwd=folder,capture_output=True,text=True)
    (folder/"engine.log").write_text(proc.stdout+proc.stderr)
    results = re.findall(r"^\s*(\d+)\. SOLVED [^\n]*?certificate checked: (.*)$",proc.stdout,re.M)
    for i,(_,wanted) in enumerate(queries):
        if i >= len(results) or results[i] != (str(i+1),wanted):
            raise SystemExit(f"BUG or coverage loss at item {i+1}: expected {wanted}")
    replay = subprocess.run([checker,str(cert)],cwd=folder,capture_output=True,text=True)
    (folder/"checker.log").write_text(replay.stdout+replay.stderr)
    if replay.returncode or len(re.findall(r"^\s*\d+\. ACCEPTED$",replay.stdout,re.M)) != count:
        raise SystemExit("incomplete standalone replay")
    forged = folder/"altered.cert"
    for i,block in enumerate(cert.read_text().strip().split("\n\n")):
        if covers and i%3 == 0:
            block = re.sub(r"(pushout-part 3 )\d+",r"\g<1>0",block,count=1)
        elif covers and i%3 == 1:
            block = re.sub(r"(cover-membership \d+ 1\nentry )3",r"\g<1>1",block,count=1)
        elif polygon and i%3 == 0:
            block = re.sub(r"(witness edge-endpoints \d+ 2\nentry )[^ ]+",r"\g<1>0",block,count=1)
        elif polygon and i%3 == 1 and not "witness attaching-paths 0 " in block:
            block = re.sub(r"(witness attaching-paths \d+ \d+\nentry )[^ ]+",r"\g<1>0",block,count=1)
        elif i%2 == 0 and "\nneighbor " in block:
            block = re.sub(r"\nneighbor \d+","\nneighbor -1",block,count=1)
        elif i%3 == 0 and "\neliminate " in block:
            block = re.sub(r"\neliminate \d+ \d+","\neliminate 0 0",block,count=1)
        elif "\nedge " in block:
            block = re.sub(r"\nedge \d+","\nedge -1",block,count=1)
        else:
            block = block.replace("\nanswer ","\nanswer wrong",1)
        forged.write_text(block+"\n")
        denied = subprocess.run([checker,str(forged)],cwd=folder,capture_output=True,text=True)
        if not denied.returncode or "REJECTED" not in denied.stdout:
            raise SystemExit(f"BUG or unverified mutation at item {i+1}")
    family = "van Kampen cover" if covers else "polygonal CW" if polygon else "surface and group"
    print(f"PASS: {count} {family} results, {count} standalone replays and {count} rejected mutations, seed {seed}")


if __name__ == "__main__":
    main()
