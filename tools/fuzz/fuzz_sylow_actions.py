"""Oracolo per le famiglie di Cauchy e Sylow con primo simbolico.

Uso: python3 -I tools/fuzz/fuzz_sylow_actions.py MOTORE CHECKER SEME NUMERO CARTELLA

L'oracolo enumera i sottogruppi tramite chiusura del prodotto in gruppi
ciclici, diedrali e di permutazioni di piccolo ordine. Per ciascun primo
ricava gli elementi, le classi di coniugio dei sottogruppi e gli ordini
per enumerazione. I campioni verificano indipendentemente le conseguenze
delle formule; il certificato controlla la prova universalmente quantificata.
"""

from itertools import permutations
from pathlib import Path
import random
import re
import subprocess
import sys


def finite_tables():
    def table(points, product):
        position = {x:i for i,x in enumerate(points)}
        return [[position[product(x,y)] for y in points] for x in points]

    for n in range(1,14):
        yield table(list(range(n)),lambda x,y:(x+y)%n)
    for n in (3,4,5,6):
        group = [(x,s) for s in (0,1) for x in range(n)]
        yield table(group,lambda x,y:((x[0]+(-1)**x[1]*y[0])%n,x[1]^y[1]))
    for n in (3,4):
        group = list(permutations(range(n)))
        if n == 4:
            group = [v for v in group if sum(x>y for i,x in enumerate(v) for y in v[i+1:])%2 == 0]
        yield table(group,lambda x,y:tuple(x[j] for j in y))


def oracle():
    cases = []
    for mult in finite_tables():
        n = len(mult)
        subgroups = []
        for mask in range(1,1<<n,2):
            subset = frozenset(i for i in range(n) if (mask>>i)&1)
            if all(mult[x][y] in subset for x in subset for y in subset):
                subgroups.append(subset)
        inverse = [row.index(0) for row in mult]
        orders = []
        for i in range(n):
            x = i
            order = 1
            while x:
                x = mult[x][i]
                order += 1
            orders.append(order)
        for p in (2,3,5,7,11,13):
            m = n
            while m%p == 0:
                m //= p
            sylows = [s for s in subgroups if len(s)==n//m]
            conjugates = {frozenset(mult[mult[g][x]][inverse[g]] for x in sylows[0]) for g in range(n)} if sylows else set()
            facts = {"exist":bool(sylows), "conjugate":conjugates==set(sylows),
                     "index":bool(sylows) and m%len(sylows)==0,"count":len(sylows)%p==1,
                     "element":p in orders,"cyclic":max(orders)==n}
            cases.append((n,p,m,facts))
    return cases


def sample(rng,models):
    g,h,k = rng.sample("GHKLU",3)
    p,a,m,x,y = rng.sample("ampqrvwxyz",5)
    bindings = [rf"\forall {p}\in\mathbb{{P}}",rf"\forall {g}\in\mathbf{{Grp}}"]
    add = r"\land " if rng.randrange(2) else r"\wedge "
    sy = rf"\operatorname{{SylowSubgroups}}({g},{p})"
    goals = {"exist":rf"\exists {h}\le {g}\ (|{h}|={p}^{{{a}}})",
             "conjugate":rf"\forall {h},{k}\in {sy}\ (\exists {y}\in {g}\ ({y}{h}{y}^{{-1}}={k}))",
             "index":rf"|{sy}|\mid {m}","count":rf"|{sy}|\equiv 1\pmod{{{p}}}",
             "element":rf"\exists {x}\in {g}\ (|{x}|={p})","cyclic":rf"{g}\cong (\mathbb{{Z}}_{{{p}}},+)"}
    family = rng.randrange(3)
    if family == 0:
        conditions = [rf"|{g}|<\infty",rf"{p}\mid |{g}|"]
        selected = ["element"]
        models = [z for z in models if z[0]%z[1]==0]
    elif family == 1:
        conditions = [rf"|{g}|={p}"]
        selected = rng.sample(["element","cyclic"],rng.randrange(1,3))
        models = [z for z in models if z[0]==z[1]]
    else:
        bindings.extend((rf"\forall {a}\in\mathbb{{N}}_{{0}}",rf"\forall {m}\in\mathbb{{N}}"))
        conditions = [rf"|{g}|={p}^{{{a}}}\cdot {m}",rf"{p}\nmid {m}"]
        selected = rng.sample(["exist","conjugate","index","count"],rng.randrange(1,5))
    assert models and all(all(facts[k] for k in selected) for _,_,_,facts in models)
    rng.shuffle(bindings)
    rng.shuffle(conditions)
    head = "".join(bindings)+r"\ ("+"("+add.join(conditions)+r")\implies "
    conclusion = add.join(goals[k] for k in selected)
    bad = goals["count"].replace(r"\equiv 1",r"\equiv 0")
    assert all(facts["count"] for _,_,_,facts in models)
    return head+conclusion+")",head+bad+")"


def main():
    if len(sys.argv)!=6:
        raise SystemExit("usage: fuzz_sylow_actions.py ENGINE CHECKER SEED COUNT WORK_DIRECTORY")
    engine,checker = (str(Path(x).resolve()) for x in sys.argv[1:3])
    seed,count = map(int,sys.argv[3:5])
    if count<=0:
        raise SystemExit("count must be positive")
    folder = Path(sys.argv[5]).resolve()
    folder.mkdir(parents=True,exist_ok=True)
    rng = random.Random(seed)
    models = oracle()
    queries = [sample(rng,models) for _ in range(count)]
    tex,cert,bad = (folder/("symbolic-sylow."+ext) for ext in ("tex","cert","altered.cert"))
    tex.write_text(r"\begin{enumerate}"+"\n"+"\n".join(r"\item $\displaystyle "+q+"$" for q,_ in queries)+"\n"+r"\end{enumerate}"+"\n")
    proc = subprocess.run([engine,"--certificates",str(cert),str(tex)],cwd=folder,capture_output=True,text=True)
    (folder/"engine.log").write_text(proc.stdout+proc.stderr)
    results = re.findall(r"^\s*(\d+)\. PROVED by finite group actions at a symbolic prime[^\n]*certificate checked$",proc.stdout,re.M)
    if proc.returncode or results != [str(i+1) for i in range(count)]:
        raise SystemExit("BUG or coverage loss in the symbolic prime family")
    good = subprocess.run([checker,str(cert)],cwd=folder,capture_output=True,text=True)
    (folder/"checker.log").write_text(good.stdout+good.stderr)
    if good.returncode or len(re.findall(r"^\s*\d+\. ACCEPTED$",good.stdout,re.M))!=count:
        raise SystemExit("incomplete standalone replay")
    for i,block in enumerate(cert.read_text().strip().split("\n\n")):
        if i%2==0:
            source = (r"\displaystyle "+queries[i][1]).encode()
            block = re.sub(r"^source \d+ [a-f0-9]+$",lambda _:f"source {len(source)} {source.hex()}",block,count=1,flags=re.M)
        else:
            block = re.sub(r"^lemma [^\n]+$",lambda match:"lemma "+("normalizer-index" if match.group()!="lemma normalizer-index" else "rotation"),block,count=1,flags=re.M)
        bad.write_text(block+"\n")
        denied = subprocess.run([checker,str(bad)],cwd=folder,capture_output=True,text=True)
        if not denied.returncode or "REJECTED" not in denied.stdout:
            raise SystemExit(f"BUG or unverified mutation at item {i+1}")
    print(f"PASS: {len(models)} finite group/prime models, {count} symbolic theorems, {count} standalone replays and {count} rejected mutations, seed {seed}")


if __name__=="__main__":
    main()
