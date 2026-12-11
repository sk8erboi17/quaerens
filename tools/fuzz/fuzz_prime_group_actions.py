"""Oracolo per applicazioni di Cauchy a parole e isomorfismi ciclici.

Uso: python3 -I tools/fuzz/fuzz_prime_group_actions.py MOTORE CHECKER SEME NUMERO CARTELLA

L'oracolo applica il teorema di Sylow al divisore primo e verifica la
parola per composizione esplicita di permutazioni di un ciclo, senza
usare esponenti simbolici. Le mutazioni includono conclusioni false
per un gruppo ciclico concreto o l'assenza del vincolo di divisibilità.
"""

from pathlib import Path
import random
import re
import subprocess
import sys


def new_source(block,q):
    data = q.encode()
    return re.sub(r"^source \d+ [a-f0-9]+$",lambda _:f"source {len(data)} {data.hex()}",block,count=1,flags=re.M)


def count_prime(p):
    return p>=2 and all(p%d for d in range(2,p))


def sample(rng):
    p = rng.choice([n for n in range(2,30) if count_prime(n)])
    g = rng.choice("GHKL")
    x = rng.choice("vwxy")
    if rng.randrange(4) == 0:
        q = rf"\forall {g}\in\mathbf{{Grp}}\ (|{g}|={p}\implies {g}\cong (\mathbb{{Z}}_{{{p}}},+))"
        bad = q.replace("_{"+str(p)+"}","_{"+str(p+1)+"}")
        return q,bad
    divisor = p*rng.randrange(1,11)
    guard = rf"(|{g}|<\infty\land {divisor}\mid |{g}|)"
    a,b = rng.randrange(2*p+1),rng.randrange(2*p+1)
    def power(e):
        v = tuple(range(p))
        for _ in range(e):
            v = tuple((j+1)%p for j in v)
        return v
    same = power(a) == power(b)
    relation = "=" if same else r"\neq"
    word = x+"^{"+str(a)+"}"+relation+" "+x+"^{"+str(b)+"}"
    q = rf"\forall {g}\in\mathbf{{Grp}}\ ({guard}\implies \exists {x}\in {g}\ (|{x}|={p}\land {word}))"
    bad = q.replace(guard,rf"|{g}|=1")
    return q,bad


def main():
    if len(sys.argv) != 6:
        raise SystemExit("usage: fuzz_prime_group_actions.py ENGINE CHECKER SEED COUNT WORK_DIRECTORY")
    engine,checker = (str(Path(x).resolve()) for x in sys.argv[1:3])
    seed,count = map(int,sys.argv[3:5])
    if count<=0:
        raise SystemExit("count must be positive")
    folder = Path(sys.argv[5]).resolve()
    folder.mkdir(parents=True,exist_ok=True)
    rng = random.Random(seed)
    queries = [sample(rng) for _ in range(count)]
    tex,cert = folder/"actions.tex",folder/"actions.cert"
    tex.write_text(r"\begin{enumerate}"+"\n"+"\n".join(r"\item $\displaystyle "+q+"$" for q,_ in queries)+"\n"+r"\end{enumerate}"+"\n")
    proc = subprocess.run([engine,"--certificates",str(cert),str(tex)],cwd=folder,capture_output=True,text=True)
    (folder/"engine.log").write_text(proc.stdout+proc.stderr)
    results = re.findall(r"^\s*(\d+)\. PROVED by the cyclic rotation action[^\n]*certificate checked$",proc.stdout,re.M)
    if results != [str(i+1) for i in range(count)]:
        raise SystemExit("BUG or coverage loss in the cyclic action theorem")
    good = subprocess.run([checker,str(cert)],cwd=folder,capture_output=True,text=True)
    (folder/"checker.log").write_text(good.stdout+good.stderr)
    if good.returncode or len(re.findall(r"^\s*\d+\. ACCEPTED$",good.stdout,re.M)) != count:
        raise SystemExit("incomplete standalone replay")
    forged = folder/"altered.cert"
    for i,block in enumerate(cert.read_text().strip().split("\n\n")):
        if i%3 == 0:
            block = new_source(block,r"\displaystyle "+queries[i][1])
        elif i%3 == 1:
            block = re.sub(r"rotation-prime \d+","rotation-prime 4",block,count=1)
        else:
            block = block.replace("claim true","claim false")
        forged.write_text(block+"\n")
        denied = subprocess.run([checker,str(forged)],cwd=folder,capture_output=True,text=True)
        if not denied.returncode or "REJECTED" not in denied.stdout:
            raise SystemExit(f"BUG or unverified mutation at item {i+1}")
    print(f"PASS: {count} prime-order action theorems, {count} standalone replays and {count} rejected mutations, seed {seed}")


if __name__ == "__main__":
    main()
