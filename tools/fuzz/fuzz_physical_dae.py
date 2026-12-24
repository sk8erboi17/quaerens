r"""Confronta dati iniziali, derivate e valori finali con soluzioni note.

Uso: python3 -I tools/fuzz/fuzz_physical_dae.py PROGRAM CHECKER COUNT SEED FOLDER [--cycles|--branches|--initialize|--compose]

Ogni prova confronta un dato compatibile e uno incompatibile.
L'oracolo usa frazioni e identità esplicite delle famiglie generate, senza
costruire l'anello polinomiale o il triangolo dei due programmi in C. Dopo
il confronto conserva il certificato e scambia prima la risposta e poi la
sorgente, pretendendo il rifiuto in entrambi i casi. Nei completamenti
altera anche la delimitazione dei testimoni e delle identità. Per le
domande composte altera separatamente il tempo iniziale, le due parti
della risposta, il testimone locale e il numero di passi di Taylor.
"""
from fractions import Fraction as Q
from pathlib import Path
import random
import re
import subprocess
import sys


def coupled(rng):
    # y è il grafico di un polinomio di x e t. Il primo residuo determina
    # la velocità sul grafico perché il coefficiente risultante è positivo.
    # Due combinazioni indipendenti nascondono il vincolo algebrico.
    t, x, a, b, c, d, h = (rng.randint(1, 7) for _ in range(7))
    k = rng.randint(1, 4)
    y = a*x**k + b*t + c
    slope = a*k*x**(k-1)
    dx = Q(h-d*b, 1+x*x+t*t+d*slope)
    u = rf"(1+x^{{2}}+(t\,\mathrm{{Hz}})^{{2}})\dot{{x}}\,\mathrm{{s}}+{d}\dot{{y}}\,\mathrm{{s}}-{h}"
    v = rf"y-{a} x^{{{k}}}-{b} t\,\mathrm{{Hz}}-{c}"
    laws = [f"{u}+{p}({v})=0" for p in rng.sample(range(1, 9), 2)]
    return t, laws, dict(x=x, y=y), "y", dict(x=dx, y=slope*dx+b)


def chain(rng):
    # La curva assegnata è un monomio traslato. I coefficienti dello
    # sviluppo in t forniscono x, v, z e l'ultimo tasso cercato.
    t, a, c, k = rng.randint(0, 3), rng.randint(1, 5), rng.randint(1, 6), rng.randint(3, 6)
    x, v = a*t**k+c, a*k*t**(k-1)
    z, dz = a*k*(k-1)*t**(k-2), a*k*(k-1)*(k-2)*t**(k-3)
    laws = [r"\dot{x}=v\,\mathrm{Hz}", r"\dot{v}=z\,\mathrm{Hz}",
            rf"x={a}(t\,\mathrm{{Hz}})^{{{k}}}+{c}"]
    return t, laws, dict(x=x, v=v, z=z), rng.choice("xvz"), dict(x=v, v=z, z=dz)


def constrained(rng):
    # Moto su una circonferenza. La componente normale dell'accelerazione
    # vale -|v|²/r e identifica il moltiplicatore. La derivata della sua
    # formula esplicita vale 3 v·a/r² per la tangenza della velocità.
    x, y = rng.randint(1, 5), rng.randint(1, 5)
    a, b = rng.randint(-7, 7), rng.randint(-7, 7)
    k = rng.randint(-5, 5)
    u, v, rr = -k*y, k*x, x*x+y*y
    lam = Q(u*u+v*v+x*a+y*b, rr)
    dl = Q(3*(u*a+v*b), rr)
    laws = [r"\dot{x}=u\,\mathrm{Hz}", r"\dot{y}=v\,\mathrm{Hz}",
            rf"\dot{{u}}=({a}-l x)\,\mathrm{{Hz}}", rf"\dot{{v}}=({b}-l y)\,\mathrm{{Hz}}",
            rf"x^{{2}}+y^{{2}}={rr}"]
    return 0, laws, dict(x=x, y=y, u=u, v=v, l=lam), rng.choice("xyuvl"), dict(x=u, y=v, u=a-lam*x, v=b-lam*y, l=dl)


def cycles(rng):
    # La prima coordinata coincide con t. Le leggi successive impongono
    # allora lo zero a tutte le altre. L'ultima derivata è una combinazione
    # polinomiale di questi vincoli e si annulla lungo la curva assegnata.
    t = rng.randint(0, 7)
    names = "xyzuvw"[:rng.randint(2, 6)]
    laws = [r"x=t\,\mathrm{Hz}", r"\dot{x}=(y+1)\,\mathrm{Hz}"]
    for a, b in zip(names[1:], names[2:]):
        laws.append(rf"\dot{{{a}}}={b}\,\mathrm{{Hz}}")
    total = rf"{rng.randint(1, 7)} (x-t\,\mathrm{{Hz}})"
    for a in names[1:]:
        total += rf"+{rng.randint(1, 7)} {a}^{{{rng.randint(1, 3)}}}"
    laws.append(rf"\dot{{{names[-1]}}}=({total})\,\mathrm{{Hz}}")
    initial = dict.fromkeys(names, 0)
    initial["x"] = t
    rates = dict.fromkeys(names, 0)
    rates["x"] = 1
    return t, laws, initial, rng.choice(names), rates


def scalar(q):
    return str(q) if q.denominator == 1 else rf"\frac{{{q.numerator}}}{{{q.denominator}}}"


def case(rng, index, suite):
    time, laws, initial, changed, rates = suite[index % len(suite)](rng)
    names = list(initial)
    rng.shuffle(names)
    rng.shuffle(laws)
    laws = [law if rng.randrange(2) else "=".join(reversed(law.split("="))) for law in laws]
    prefix = (r"\displaystyle \mathbf{system}\ \mathbf{variables}\ " + ",".join(names) +
              r" \colon 1;\ \mathbf{laws}\ " + ", ".join(laws) + r";\ \mathbf{initially}\ ")
    suffix = rf";\ \mathbf{{tangent}}\ t={time}\,\mathrm{{s}}"
    delta = rng.choice([-1, 1])

    def source(bad):
        return prefix + ",".join(f"{key}={scalar(v+delta if bad and key == changed else v)}"
                                 for key, v in initial.items()) + suffix

    def rates_text(offset):
        return "locally consistent, initial rates in SI = (" + ", ".join(
            str(rates[k]+(offset if k == names[0] else 0)) for k in names) + ")"

    if rng.randrange(2):
        return source(False), rates_text(0), source(True), rates_text(1)
    return source(True), "inconsistent initial data", source(False), rates_text(0)


def branch_case(rng, index):
    time, x, y = (rng.randint(1, 5) for _ in range(3))
    if index % 4 == 0:
        # Due combinazioni indipendenti di quadrato e cubo. Scelto il
        # segno positivo del primo, le velocità seguono da due rette
        # con pendenze diverse e radicandi localmente non nulli.
        a, b = rng.randint(1, 5), rng.randint(2, 6)
        dx, dy = x, x+y
        h, k = dx+a*dy, dx-b*dy
        u = rf"((\dot{{x}}+{a}\dot{{y}})\,\mathrm{{s}})^{{2}}-{h*h}+(x-{x})"
        v = rf"((\dot{{x}}-{b}\dot{{y}})\,\mathrm{{s}})^{{3}}+{-k**3}+(y-{y})"
        laws = [f"{u}+{p}({v})=0" for p in rng.sample(range(1, 9), 2)]
        initial, rates, changed = dict(x=x, y=y), dict(x=dx, y=dy), "x"
    elif index % 4 == 1:
        # Una traiettoria esatta è x(t)=x0 exp(±(t-t0)). Il grafico
        # determina y. Cambiare solo il suo tasso viola la tangenza.
        a, k, dx = rng.randint(1, 8), rng.randint(1, 4), rng.choice([-x, x])
        laws = [rf"y=x^{{{k}}}+{a} t\,\mathrm{{Hz}}",
                r"\dot{x}=\frac{x^{2}\,\mathrm{Hz^2}}{\dot{x}}"]
        initial = dict(x=x, y=x**k+a*time)
        rates, changed = dict(x=dx, y=k*x**(k-1)*dx+a), "y"
    elif index % 4 == 2:
        # Qualunque velocità non nulla della seconda lettera determina
        # la prima per divisione. Le altre sono del tutto libere.
        names = "xyzuvw"[:rng.randint(2, 6)]
        initial = dict.fromkeys(names, 0)
        rates = {k: rng.randint(1, 8) for k in names}
        initial["x"] = rates["x"]*rates["y"]
        laws, changed = [r"\dot{x}\dot{y}=x\,\mathrm{Hz^2}"], "x"
    else:
        # In ordine inverso ciascuna potenza ha radice positiva e fissa
        # un'altra velocità. Tutti i tassi sono costanti sulla curva.
        names = "xyzuvw"[:rng.randint(2, 6)]
        initial = dict.fromkeys(names, 0)
        rates = {k: rng.randint(1, 6) for k in names}
        laws, changed = [], rng.choice(names)
        for i, key in enumerate(names):
            power, total = rng.randint(2, 4), rates[key]
            lhs = rf"\dot{{{key}}}"
            if i+1 < len(names):
                total += rates[names[i+1]]
                lhs += rf"+\dot{{{names[i+1]}}}"
            laws.append(rf"(({lhs})\,\mathrm{{s}})^{{{power}}}={total**power}")
    order = list(initial)
    rng.shuffle(order)
    rng.shuffle(laws)
    prefix = (r"\displaystyle \mathbf{system}\ \mathbf{variables}\ " + ",".join(order) +
              r" \colon 1;\ \mathbf{laws}\ " + ", ".join(laws) + r";\ \mathbf{initially}\ " +
              ",".join(f"{key}={v}" for key, v in initial.items()) +
              rf";\ \mathbf{{branch}}\ t={time}\,\mathrm{{s}};\ \mathbf{{rates}}\ ")
    rng.shuffle(order)

    def source(bad):
        return prefix + ",".join(rf"\dot{{{k}}}={rates[k]+int(bad and k == changed)}\,\mathrm{{Hz}}" for k in order)

    free = len(initial)-len(laws)
    good = "locally consistent prescribed rates, " + (f"free rates nearby = {free}" if free else "unique nearby branch")
    bad = "inconsistent prescribed rates"
    return (source(True), bad, source(False), good) if rng.randrange(2) else (source(False), good, source(True), bad)


def initialize_case(rng, index):
    # Le stesse curve chiuse danno ora le coordinate omesse. Per il
    # cerchio, x e y positivi e v fissata determinano u e il moltiplicatore.
    bad = "incompatible initial conditions"
    suffix = r";\ \mathbf{initialize}\ t="
    if index % 5 == 4:
        # Contrassegno le due radici di (x-c)^2 = r^2 mediante il segno.
        # Nel caso impossibile il quadrato dovrebbe valere -1.
        c = rng.randint(2, 20)
        r = rng.randint(1, c-1)
        prefix = (r"\displaystyle \mathbf{system}\ \mathbf{variables}\ x \colon 1;\ \mathbf{laws}\ " +
                  rf"x^{{2}}-{2*c} x+")
        end = "=0"+suffix+"0"
        source = prefix+str(c*c-r*r)+end
        wrong = prefix+str(c*c+1)+end
        good = f"multiple initial states in SI, examples = ({c+r}), ({c-r})"
        return (source, good, wrong, bad) if rng.randrange(2) else (wrong, bad, source, good)

    group = index % 5
    time, laws, initial, changed, _ = (coupled, chain, constrained, cycles)[group](rng)
    names = list(initial)
    rng.shuffle(names)
    rng.shuffle(laws)
    laws = [law if rng.randrange(2) else "=".join(reversed(law.split("="))) for law in laws]
    prefix = (r"\displaystyle \mathbf{system}\ \mathbf{variables}\ " + ",".join(names) +
              r" \colon 1;\ \mathbf{laws}\ " + ", ".join(laws))
    if group == 0:
        known = ["x"]
    elif group == 2:
        known = ["x", "y", "v"]
        changed = rng.choice("ul")
    else:
        known = [k for k in names if k != changed and rng.randrange(3) == 1]

    def source(broken):
        body = dict((k, initial[k]) for k in known)
        if broken:
            body[changed] = initial[changed]+rng.choice([-1, 1])
        values = r";\ \mathbf{initially}\ "+",".join(f"{k}={scalar(v)}" for k, v in body.items()) if body else ""
        return prefix+values+suffix+rf"{time}\,\mathrm{{s}}"

    def unique(delta):
        return "unique initial state in SI = (" + ", ".join(
            str(initial[k]+(delta if k == changed else 0)) for k in names) + ")"

    if rng.randrange(2):
        return source(False), unique(0), source(True), unique(1)
    return source(True), bad, source(False), unique(0)


def compose_case(rng, index):
    # La curva di ogni famiglia è nota in forma chiusa. Le ordinate dei
    # due estremi si calcolano direttamente, senza iterare passi di Taylor.
    # Durate e partizioni diadiche consentono risposte puntuali esatte.
    t = rng.randint(-4, 4)
    # Le cinque famiglie ricorrono alternativamente nei due versi.
    h = rng.choice([1, 2, 4]) * (-1 if index % 2 else 1)
    relation = r"\le" if h > 0 else r"\ge"
    a, b, c, r, x = (rng.randint(1, 6) for _ in range(5))
    steps = rng.choice([1, 2, 4])
    order = ["x", "y"]
    rng.shuffle(order)
    variables = ",".join(order)+r" \colon 1"
    if index % 5 == 0:
        # Grafico quadratico dipendente dal tempo su moto uniforme.
        laws = [rf"\dot{{x}}={r}\,\mathrm{{Hz}}",
                rf"y={a}x^{{2}}+{b} t\,\mathrm{{Hz}}+{c}"]
        known = f"x={x}"
        def state(d):
            xx = x+r*d
            return dict(x=xx, y=a*xx*xx+b*(t+d)+c)
    elif index % 5 == 1:
        # Due equazioni puramente algebriche, nessun dato iniziale.
        laws = [rf"x={a} t\,\mathrm{{Hz}}+{b}", rf"y={c}x+{r}"]
        known = ""
        def state(d):
            xx = a*(t+d)+b
            return dict(x=xx, y=c*xx+r)
    elif index % 5 == 2:
        # La somma dei tassi e la differenza delle coordinate sono fissate.
        laws = [rf"\dot{{x}}+\dot{{y}}={2*r}\,\mathrm{{Hz}}", f"y=x+{a}"]
        known = f"y={x+a}"
        def state(d):
            return dict(x=x+r*d, y=x+a+r*d)
    elif index % 5 == 3:
        # La conversione dalle unità iniziali fa parte del problema.
        order = ["x", "v"]
        variables = r"x\colon\mathrm{m},v\colon\mathrm{m/s}"
        laws = [r"\dot{x}=v", rf"v={b}\,\mathrm{{m/s}}+{2*a} t\,\mathrm{{m/s^2}}"]
        known = rf"x={100*x}\,\mathrm{{cm}}"
        def state(d):
            return dict(x=x+(b+2*a*t)*d+a*d*d, v=b+2*a*(t+d))
    else:
        # Il vincolo e la coordinata y assegnata fissano x.
        laws = [rf"\dot{{x}}={r}\,\mathrm{{Hz}}", rf"2x+y={b} t\,\mathrm{{Hz}}+{c}"]
        known = f"y={b*t+c-2*x}"
        def state(d):
            xx = x+r*d
            return dict(x=xx, y=b*(t+d)+c-2*xx)
    rng.shuffle(laws)
    laws = [law if rng.randrange(2) else "=".join(reversed(law.split("="))) for law in laws]
    prefix = (r"\displaystyle \mathbf{system}\ \mathbf{variables}\ "+variables +
              r";\ \mathbf{laws}\ "+", ".join(laws))
    if known:
        prefix += r";\ \mathbf{initially}\ "+known
    def source(delta):
        return (prefix + rf";\ \mathbf{{initialize}}\ t={1000*(t+delta)}\,\mathrm{{ms}}" +
                rf";\ \mathbf{{enclose}}\ {t}\,\mathrm{{s}}{relation} t{relation} {t+h}\,\mathrm{{s}}\ \mathbf{{steps}}\ {steps}")

    start, end = state(0), state(h)
    def answer(first, last):
        initial = ", ".join(str(start[k]+(first if k == order[0] else 0)) for k in order)
        final = dict(end)
        final[order[-1]] += last
        box = ", ".join(rf"{k} \in [{final[k]},{final[k]}]" for k in order)
        return f"unique initial state in SI = ({initial}), endpoint in SI = {box}"

    return source(0), answer(0, 0), source(1), answer(1, 0), answer(0, 1)


def field(name, value):
    data = value.encode("ascii")
    return f"{name} {len(data)} {data.hex()}"


def main(program, checker, count, seed, folder, suite):
    if count < 1:
        raise SystemExit("positive count required")
    folder.mkdir(exist_ok=True, parents=True)
    rng = random.Random(seed)
    if suite == "compose":
        cases = [compose_case(rng, i) for i in range(count)]
        method = "DAE initialization and certified interval Taylor integration"
    elif suite is None:
        cases = [initialize_case(rng, i) for i in range(count)]
        method = "DAE initialization"
    else:
        cases = [case(rng, i, suite) if suite else branch_case(rng, i) for i in range(count)]
        method = "local DAE reduction" if suite else "local DAE branch analysis"
    doc, proof = folder / "items.tex", folder / "good.cert"
    doc.write_text("\\begin{enumerate}\n" + "".join("\\item $" + c[0] + "$\n" for c in cases) + "\\end{enumerate}\n")
    run = subprocess.run([program, "--physics", "--certificates", proof, doc], capture_output=True, text=True)
    (folder / "engine.log").write_text(run.stdout + run.stderr)
    results = re.findall(r"^\s*\d+\. (.*)$", run.stdout, re.M)
    bad = []
    for i, (result, c) in enumerate(zip(results, cases), 1):
        if result != f"SOLVED by exact {method}, certificate checked: " + c[1]:
            bad.append(f"{i}. {c[0]}\nExpected {c[1]}\nObserved {result}")
    (folder / "findings.txt").write_text("\n".join(bad))
    if bad or run.returncode or len(results) != count:
        raise SystemExit(f"BUG {len(bad)} differing answers, received {len(results)} of {count}\n" +
                         (bad[0] if bad else run.stderr))
    certs = proof.read_text().split("end\n")
    if len(certs) != count+1 or certs[-1]:
        raise SystemExit("BUG unexpected certificate count")
    checks = [("good", count), ("source", 0), ("answer", 0)]
    if suite is None:
        checks.append(("steps", 0))
    if suite == "compose":
        checks.extend([("endpoint", 0), ("local", 0), ("tube", 0)])
    for kind, expected in checks:
        dest = folder / (kind+".cert")
        if kind == "steps":
            # Ogni risposta usa almeno una chiusura o un testimone.
            data = proof.read_text().replace("\nwitness\n", "\ntangent\n").replace("\nclosed\n", "\nwitness\n")
            dest.write_text(data)
        elif kind in ("local", "tube"):
            # Il solo primo tratto non certifica il secondo e viceversa.
            if kind == "local":
                malformed = proof.read_text().replace("\nwitness\n", "\ntangent\n")
            else:
                malformed = re.sub(r"\ntaylor \d+\n", "\ntaylor 0\n", proof.read_text())
            dest.write_text(malformed)
        elif kind != "good":
            key = "answer" if kind == "endpoint" else kind
            offset = int(key == "answer")
            with dest.open("w") as out:
                for i, (cert, data) in enumerate(zip(certs, cases), 1):
                    before = field(key, data[offset])
                    after = field(key, data[4 if kind == "endpoint" else offset+2])
                    if cert.count(before+"\n") != 1:
                        raise SystemExit(f"BUG {kind} differs at item {i}")
                    out.write(cert.replace(before+"\n", after+"\n") + "end\n")
        replay = subprocess.run([checker, dest], capture_output=True, text=True)
        (folder / (kind+".log")).write_text(replay.stdout + replay.stderr)
        summary = f"Summary: {expected} certificates accepted, {count-expected} not."
        if summary not in replay.stdout or replay.stdout.count("REJECTED") != count-expected:
            raise SystemExit(f"BUG replay {kind} expected {summary}")
    print(f"PASS seed {seed}, {count} exact comparisons and replays, {(len(checks)-1)*count} rejected mutations")


if __name__ == "__main__":
    if len(sys.argv) != 6 and sys.argv[6:] not in (["--cycles"], ["--branches"], ["--initialize"], ["--compose"]):
        raise SystemExit("Usage: python3 -I tools/fuzz/fuzz_physical_dae.py PROGRAM CHECKER COUNT SEED FOLDER [--cycles|--branches|--initialize|--compose]")
    selected = (cycles,) if sys.argv[6:] == ["--cycles"] else (coupled, chain, constrained)
    if sys.argv[6:] == ["--branches"]:
        selected = ()
    elif sys.argv[6:] == ["--initialize"]:
        selected = None
    elif sys.argv[6:] == ["--compose"]:
        selected = "compose"
    main(*sys.argv[1:3], int(sys.argv[3]), int(sys.argv[4]), Path(sys.argv[5]), selected)
