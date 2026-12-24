r"""Tempi algebrici nei programmi ibridi di P19.

Uso:
  python3 -I tools/fuzz/fuzz_physical_algebraic.py PROGRAM CHECKER COUNT SEED FOLDER

L'oracolo usa solo potenze intere monotone e sostituzioni nei salti.
I casi generati e i certificati restano nella cartella di lavoro FOLDER.
"""

from collections import Counter
from pathlib import Path
import random
import re
import subprocess
import sys


def model(names, laws, point, question):
    """Una voce completa in notazione formale."""
    return (rf"\mathbf{{system}}\ \mathbf{{variables}}\ {names}\colon 1;\ "
            rf"\mathbf{{laws}}\ {laws};\ \mathbf{{initially}}\ {point};\ {question}")


def example(rng):
    """x=kt. Se d>1 e p è primo, x^d=p ha esattamente una soluzione
    positiva irrazionale. Le potenze di un intero positivo sono monotone.
    Ogni ramo calcola direttamente i valori dopo gli eventuali salti."""
    x, y, z = rng.sample("abcfghijkmnpqrsuvwxyz", 3)
    p = rng.choice((2, 3, 5, 7, 11, 13, 17, 19, 23, 29))
    d, k, b = rng.randint(2, 6), rng.randint(1, 7), rng.randint(1, 9)
    family = rng.randrange(8)
    power = rf"{x}^{{{d}}}"
    names, point = x, f"{x}=0"
    laws = rf"\dot{{{x}}}={k}\,\mathrm{{Hz}}"
    if family == 0:
        # Un punto isolato, anche quando si ripete lo stesso fattore.
        r = rng.randint(1, 4)
        query = rf"\mathbf{{reachable}}\ ({power}-{p})^{{{r}}}=0,{x}>1,{x}<{p}"
    elif family == 1:
        # y=x^d lungo l'intero segmento, y(0)=0.
        names, point = f"{x},{y}", f"{x}=0,{y}=0"
        laws += rf",\dot{{{y}}}={d*k}{x}^{{{d-1}}}\,\mathrm{{Hz}}"
        query = (rf"\mathbf{{domain}}\ {y}\le {p};\ "
                 rf"\mathbf{{reachable}}\ {y}={p},{power}={p}")
    elif family == 2:
        # La clausola è vera in tutti gli istanti razionali. Un solo
        # tempo irrazionale ammesso dal dominio la rende falsa.
        r = 2*rng.randint(1, 3)
        query = (rf"\mathbf{{domain}}\ {power}\le {p};\ "
                 rf"\mathbf{{invariant}}\ ({power}-{p})^{{{r}}}>0")
    elif family == 3:
        # Il primo salto salva il valore in y. Il secondo lo copia
        # simultaneamente in x e z e azzera y.
        names, point = f"{x},{y},{z}", f"{x}=0,{y}=0,{z}=0"
        laws += rf",\dot{{{y}}}=0,\dot{{{z}}}=0"
        query = (rf"\mathbf{{guard}}\ {power}={p};\ \mathbf{{reset}}\ {x}=0,{y}={x};\ "
                 rf"\mathbf{{guard}}\ {y}^{{{d}}}={p};\ \mathbf{{reset}}\ {y}=0,{z}={y},{x}={y};\ "
                 rf"\mathbf{{reachable}}\ {z}^{{{d}}}={p},{x}={z},{y}=0")
    elif family == 4:
        # Il solo salto abilitato alla radice distrugge la proprietà.
        names, point = f"{x},{y}", f"{x}=0,{y}=0"
        laws += rf",\dot{{{y}}}=0"
        query = (rf"\mathbf{{guard}}\ ({power}-{p})^2=0;\ \mathbf{{reset}}\ {y}={b};\ "
                 rf"\mathbf{{invariant}}\ {y}<{b}")
    elif family == 5:
        # Prima y cresce per b secondi. Poi si ferma e x inizia in zero.
        names, point = f"{x},{y}", f"{x}=0,{y}=0"
        rates = laws + rf",\dot{{{y}}}=0"
        laws = rf"\dot{{{x}}}=0,\dot{{{y}}}=1\,\mathrm{{Hz}}"
        query = (rf"\mathbf{{domain}}\ {y}\le {b};\ \mathbf{{mode}}\ {rates};\ "
                 rf"\mathbf{{domain}}\ {y}={b};\ \mathbf{{reachable}}\ {power}={p},{y}={b}")
    elif family == 6:
        # La traslazione mantiene irrazionale il tempo. Più confronti
        # di molteplicità diversa condividono il medesimo zero positivo.
        point = f"{x}={b}"
        query = (rf"\mathbf{{reachable}}\ ({x}-{b})^{{{d}}}={p},"
                 rf"({x}-{b})^{{{2*d}}}={p*p},{x}>{b}")
    else:
        # I due estremi distinti sono esclusi. La densità dei razionali
        # dà un tempo ammissibile strettamente tra le due radici.
        query = (rf"\mathbf{{reachable}}\ {power}>{p},"
                 rf"{power}<\frac{{{10000*p+1}}}{{10000}}")
    goal = "FALSE" if family in (2, 4) else "PROVED"
    return model(names, laws, point, query), goal, family


def probe(rng):
    """Casi diretti per il verificatore. La soluzione è x=kt e la
    guardia osserva il valore prima della copia y=x. Nell'intervallo
    scelto la funzione x^d assume tutti i valori tra m^d e (m+1)^d
    una sola volta. p e q sono due di questi valori distinti. Le
    risposte seguono da confronti interi sugli estremi o da un punto
    escluso prima della radice, senza contare radici con Sturm."""
    m, d, k = rng.randint(2, 7), rng.randint(2, 5), rng.randint(1, 8)
    left, right = m**d, (m+1)**d
    p, q = rng.sample(range(left+1, right), 2)
    power = rf"x^{{{d}}}"
    endpoint = rng.randrange(10)
    domain = rf"{power}\le {p}"
    guard = rf"{power}={p}"
    target = rf"y^{{{d}}}={p},x=0"
    if endpoint == 1:
        domain = rf"{power}<{p}"
    elif endpoint == 2:
        domain = rf"({power}-1)^2>0"
    elif endpoint == 3:
        guard = rf"{power}>{p}"
    elif endpoint == 4:
        guard = rf"{power}={q}"
    elif endpoint == 5:
        guard += rf",x>{m}"
    elif endpoint == 6:
        domain += rf",x<{m+1}"
    elif endpoint == 7:
        guard = rf"({power}-{p})^2=0"
    elif endpoint == 8:
        domain = rf"({power}-1)^2\ge 0"
    elif endpoint == 9:
        guard = rf"({power}-{p})\cdot({power}-{q})=0"
    query = (rf"\mathbf{{domain}}\ {domain};\ \mathbf{{guard}}\ {guard};\ "
             rf"\mathbf{{reset}}\ x=0,y=x;\ \mathbf{{reachable}}\ {target}")
    source = model("x,y", rf"\dot{{x}}={k}\,\mathrm{{Hz}},\dot{{y}}=0", "x=0,y=0", query)
    proof = (f"certificate physical-flow\nversion 1\nsource {len(source)} {source.encode().hex()}\n"
             f"answer 4 74727565\ntrace\nrootmove 1 {m} {k} {m+1} {k}\n"
             f"axis {k} 1\naxis 0 1\naxis 1 1\njump\ndone\nend\n")
    return proof, "ACCEPTED" if endpoint in (0, 7, 8) else "REJECTED"


def check(checker, folder, name, cases):
    """Confronta l'esito di ogni prova, anche per la risposta negativa."""
    cert = folder / (name+".cert")
    cert.write_text("".join(proof for proof, _ in cases))
    proc = subprocess.run([checker, cert], capture_output=True, text=True)
    (folder / (name+".log")).write_text(proc.stdout+proc.stderr)
    results = re.findall(r"^\s*\d+\. (ACCEPTED|REJECTED|CANNOT CHECK)", proc.stdout, re.M)
    expect_failure = int(any(status == "REJECTED" for _, status in cases))
    errors = int(proc.returncode != expect_failure or len(results) != len(cases))
    for i, ((_, want), got) in enumerate(zip(cases, results), 1):
        if want != got:
            errors += 1
            tag = "BUG" if got == "ACCEPTED" else "UNDECIDED"
            print(f"{tag} {name} item {i} expected {want} and got {got}")
    print(f"{name} {dict(Counter(results))}")
    return errors


def run(program, checker, count, seed, folder):
    """Una campagna sul programma, due mutazioni di ciascun testimone
    algebrico e una terza campagna senza consultare il programma."""
    rng = random.Random(seed)
    folder.mkdir(parents=True, exist_ok=True)
    data, cert = folder / "times.tex", folder / "times.cert"
    cases = [example(rng) for _ in range(count)]
    data.write_text("".join(r"\item $\displaystyle "+source+"$\n" for source, _, _ in cases))
    proc = subprocess.run([program, "--physics", "--certificates", cert, data], capture_output=True, text=True)
    (folder / "times.log").write_text(proc.stdout+proc.stderr)
    results = re.findall(r"^\s*\d+\. (PROVED|FALSE|NOT PROVED|UNSUPPORTED)", proc.stdout, re.M)
    errors = int(proc.returncode not in (0, 1) or len(results) != count)
    for i, ((source, want, _), got) in enumerate(zip(cases, results), 1):
        if want != got:
            errors += 1
            tag = "BUG" if got in ("PROVED", "FALSE") else "UNDECIDED"
            print(f"{tag} item {i} expected {want} and got {got} for {source}")
    print(f"Seed {seed}. Verdicts {dict(Counter(results))}. Families {dict(Counter(k for _, _, k in cases))}.")
    proofs = re.findall(r"^certificate physical-flow\n.*?^end\n", cert.read_text(), re.M | re.S)
    errors += int(len(proofs) != count)
    errors += check(checker, folder, "replay", [(p, "ACCEPTED") for p in proofs])
    damaged = []
    for proof in proofs:
        match = re.search(r"^rootmove (\d+) (\d+) (\d+) (\d+) (\d+)$", proof, re.M)
        if not match:
            continue
        d, a, b, c, e = match.groups()
        for header in (f"rootmove {d} {c} {e} {a} {b}", f"rootmove {d} {a} {b} {a} {b}"):
            damaged.append((proof.replace(match[0], header), "REJECTED"))
    errors += int(len(damaged) != 2*sum(family != 7 for _, _, family in cases))
    if damaged:
        errors += check(checker, folder, "brackets", damaged)
    errors += check(checker, folder, "independent", [probe(rng) for _ in range(count)])
    return int(errors != 0)


if __name__ == "__main__":
    if len(sys.argv) != 6 or int(sys.argv[3]) < 1:
        raise SystemExit(__doc__)
    sys.exit(run(sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), Path(sys.argv[5])))
