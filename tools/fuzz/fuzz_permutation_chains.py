"""Oracolo enumerativo per catene di stabilizzatori e trasversali.

Uso: python3 -I tools/fuzz/fuzz_permutation_chains.py MOTORE CHECKER SEME NUMERO CARTELLA [--bench]

Per i gradi piccoli enumera il gruppo intero, senza catene di stabilizzatori.
Per i confronti di costo usa le trasposizioni adiacenti, il cui ordine
si ricava dal fattoriale. Il CSV separa il tempo del motore con checker
integrato e quello del replay standalone, entrambi misurati dall'esterno.
"""

from collections import deque
from pathlib import Path
from statistics import median
import csv
import math
import random
import re
import subprocess
import sys
import time


def matrix(rows, n):
    if not rows or not n:
        return rf"0_{{{len(rows)}\times {n}}}"
    return r"\begin{pmatrix}" + r"\\".join("&".join(str(x+1) for x in row) for row in rows) + r"\end{pmatrix}"


def closure(rows,n):
    identity = tuple(range(n))
    seen = {identity}
    todo = deque([identity])
    while todo:
        a = todo.popleft()
        for b in rows:
            c = tuple(b[i] for i in a)
            if c not in seen:
                seen.add(c)
                todo.append(c)
    return seen


def sample(rng):
    n = rng.randrange(1,7)
    rows = [tuple(rng.sample(range(n),n)) for _ in range(rng.randrange(5))]
    group = closure(rows,n)
    g = matrix(rows,n)
    mode = rng.randrange(5)
    if mode == 0:
        return rf"\operatorname{{PermutationGroupOrder}}({g})",str(len(group)),None
    if mode == 1:
        p = rng.choice(sorted(group)) if rng.randrange(2) else tuple(rng.sample(range(n),n))
        return rf"\operatorname{{PermutationMembership}}({g},{matrix([p],n)})",str(int(p in group)),None
    b = rng.randrange(n)
    stabilizer = {p for p in group if p[b] == b}
    if mode == 2:
        orbit = sorted({p[b] for p in group})
        return rf"\operatorname{{PermutationOrbit}}({b+1},{g})",matrix([orbit],len(orbit)),None
    if mode == 3:
        return rf"\operatorname{{PermutationStabilizerOrder}}({b+1},{g})",str(len(stabilizer)),None
    return rf"\operatorname{{PermutationStabilizer}}({b+1},{g})",stabilizer,n


def valid_output(answer,wanted,n):
    if n is None:
        return answer == wanted
    if answer == rf"0_{{0\times {n}}}":
        return len(wanted) == 1
    prefix,suffix = r"\begin{pmatrix}",r"\end{pmatrix}"
    if not answer or not answer.startswith(prefix) or not answer.endswith(suffix):
        return False
    rows = [tuple(int(t)-1 for t in s.split("&")) for s in answer[len(prefix):-len(suffix)].split(r"\\")]
    if any(sorted(p) != list(range(n)) for p in rows):
        return False
    return closure(rows,n) == wanted


def write_input(path,queries):
    path.write_text(r"\begin{enumerate}" + "\n" + "\n".join(r"\item $\displaystyle " + q + "$" for q in queries)
                    + "\n" + r"\end{enumerate}" + "\n")


def measured(args,folder):
    start = time.monotonic_ns()
    run = subprocess.run(args,cwd=folder,capture_output=True,text=True)
    return run,(time.monotonic_ns()-start)/1e9


def benchmark(folder,engine,checker):
    tex,cert = folder/"timing.tex",folder/"timing.cert"
    with (folder/"timing.csv").open("w",newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(("degree","order","orbit_points","certificate_bytes","engine_with_checker_median_s","checker_median_s"))
        for n in (6,10,14,18,22):
            adjacent = []
            for j in range(n-1):
                p = list(range(n))
                p[j],p[j+1] = p[j+1],p[j]
                adjacent.append(p)
            write_input(tex,[rf"\operatorname{{PermutationGroupOrder}}({matrix(adjacent,n)})"])
            primary,secondary = [],[]
            for _ in range(3):
                run,a = measured([engine,"--certificates",str(cert),str(tex)],folder)
                replay,b = measured([checker,str(cert)],folder)
                if run.returncode or replay.returncode or f"certificate checked: {math.factorial(n)}\n" not in run.stdout:
                    raise SystemExit(f"benchmark failed for degree {n}")
                primary.append(a)
                secondary.append(b)
            text = cert.read_text()
            writer.writerow((n,math.factorial(n),text.count("\npoint "),len(text),median(primary),median(secondary)))


def main():
    if len(sys.argv) not in (6,7) or len(sys.argv) == 7 and sys.argv[6] != "--bench":
        raise SystemExit("usage: fuzz_permutation_chains.py ENGINE CHECKER SEED COUNT WORK_DIRECTORY [--bench]")
    engine,checker = (str(Path(x).resolve()) for x in sys.argv[1:3])
    seed,count = map(int,sys.argv[3:5])
    if count <= 0:
        raise SystemExit("count must be positive")
    folder = Path(sys.argv[5]).resolve()
    folder.mkdir(parents=True,exist_ok=True)
    rng = random.Random(seed)
    queries = [sample(rng) for _ in range(count)]
    tex,cert = folder/"groups.tex",folder/"groups.cert"
    write_input(tex,[q for q,_,_ in queries])
    run,_ = measured([engine,"--certificates",str(cert),str(tex)],folder)
    (folder/"engine.log").write_text(run.stdout+run.stderr)
    results = dict(re.findall(r"^\s*(\d+)\. SOLVED [^\n]*?certificate checked: (.*)$",run.stdout,re.M))
    for i,(_,wanted,n) in enumerate(queries):
        if not valid_output(results.get(str(i+1)),wanted,n):
            raise SystemExit(f"BUG or coverage loss at item {i+1}")
    replay,_ = measured([checker,str(cert)],folder)
    (folder/"checker.log").write_text(replay.stdout+replay.stderr)
    if replay.returncode or len(re.findall(r"^\s*\d+\. ACCEPTED$",replay.stdout,re.M)) != count:
        raise SystemExit("incomplete standalone replay")
    forged = folder/"altered.cert"
    for i,block in enumerate(cert.read_text().strip().split("\n\n")):
        if i%4 == 0 and "\nresidue " in block:
            block = re.sub(r"\nresidue \d+ \d+","\nresidue -1 0",block,count=1)
        elif i%4 == 1 and "\norbit " in block:
            block = re.sub(r"\norbit \d+ \d+","\norbit 0 0",block,count=1)
        elif i%4 == 2 and "\npoint " in block:
            block = re.sub(r"\npoint \d+ -1 -1","\npoint 0 0 0",block,count=1)
        else:
            block = block.replace("\nanswer ","\nanswer wrong",1)
        forged.write_text(block+"\n")
        denied,_ = measured([checker,str(forged)],folder)
        if not denied.returncode or "REJECTED" not in denied.stdout:
            raise SystemExit(f"BUG or unverified mutation at item {i+1}")
    if len(sys.argv) == 7:
        benchmark(folder,engine,checker)
    print(f"PASS: {count} permutation group results, {count} standalone replays and {count} rejected mutations, seed {seed}")


if __name__ == "__main__":
    main()
