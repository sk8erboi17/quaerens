"""Verifica indipendente di valori e tassi alle estremità dei rami.

Uso: python3 -I tools/fuzz/fuzz_physical_branch.py PROGRAM CHECKER COUNT SEED FOLDER

Le soluzioni sono date in forma chiusa, con un limite razionale per la
coda della serie esponenziale. Si variano il segno del ramo, il verso,
l'origine del tempo, gli ordini di dichiarazione e le unità dei tassi.
"""
from fractions import Fraction as Q
from math import factorial
from pathlib import Path
import random
import re
import subprocess
import sys


def scalar(q):
    return str(q) if q.denominator == 1 else rf"\frac{{{q.numerator}}}{{{q.denominator}}}"


def rate(k):
    return rf"\dot{{{k}}}"


def exponential(a, t):
    # Per |t| <= 1/8 il rapporto dei moduli dopo il primo termine omesso
    # non supera 1/2. Due volte quel termine controlla la coda intera.
    assert abs(t) <= Q(1, 8)
    total = sum(a*t**j/factorial(j) for j in range(19))
    error = 2*abs(a*t**19)/factorial(19)
    return total-error, total+error


def draw(rng, index):
    family = index % 8
    a, b, c = (rng.randint(1, 4) for _ in range(3))
    sign = rng.choice([-1, 1])
    origin = rng.randint(-3, 3)
    h = Q(rng.choice([-1, 1]), rng.choice([32, 64]))
    steps = rng.choice([1, 2])
    s = rf"(t\,\mathrm{{Hz}}-({origin}))"
    u, v = (rate(k)+r"\,\mathrm{s}" for k in "xy")
    if family == 0:
        k = rng.randint(2, 4)
        laws = [f"({u})^{k}={(sign*b)**k}"]
        def state(t):
            return dict(x=a+sign*b*t), dict(x=sign*b)
    elif family == 1:
        # Una delle due radici di (dx/dt)^2 = (a+bt)^2.
        laws = [f"({u})^2=({a}+{b}{s})^2"]
        def state(t):
            return dict(x=c+sign*(a*t+b*t*t/2)), dict(x=sign*(a+b*t))
    elif family == 2:
        # Il vincolo quadratico determina la coordinata e il suo tasso.
        laws = [f"({u})^2={b*b}", f"y=x^2+{c}{s}"]
        def state(t):
            x = a+sign*b*t
            return dict(x=x, y=x*x+c*t), dict(x=sign*b, y=2*sign*b*x+c)
    elif family == 3:
        # Una posizione prescritta vincola il quadrato della velocità.
        # Il tasso di y è nascosto e richiede ulteriori differenziazioni.
        laws = [f"({u})^2=y", f"x=({a}+{b}{s})^2"]
        def state(t):
            dx = 2*b*(a+b*t)
            return dict(x=(a+b*t)**2, y=dx**2), dict(x=dx, y=4*b*b*dx)
    elif family == 4:
        # Due combinazioni indipendenti di velocità, una con due radici.
        dx, dy = sign*c, sign*(c+1)
        laws = [f"({u}+{a}{v})^2={(dx+a*dy)**2}", f"({u}-{b}{v})^3={(dx-b*dy)**3}"]
        def state(t):
            return dict(x=a+dx*t, y=b+dy*t), dict(x=dx, y=dy)
    elif family == 5:
        # La velocità dipende dalla posizione anche nel denominatore.
        laws = [rf"\dot{{x}}=\frac{{x^2\,\mathrm{{Hz^2}}}}{{\dot{{x}}}}"]
        def state(t):
            if t:
                return dict(x=exponential(a, sign*t)), dict(x=exponential(sign*a, sign*t))
            return dict(x=a), dict(x=sign*a)
    elif family == 6:
        # Ramo parabolico di (dx/dt)^2 = x-c.
        laws = [f"({u})^2=x-{c}"]
        def state(t):
            dx = sign*a+t/2
            return dict(x=c+dx**2), dict(x=dx)
    else:
        # Il fattore m varia nel tempo. Il denominatore y è positivo.
        laws = [rf"(y{u})^2={b*b}", f"{v}={c}"]
        def state(t):
            y = a+c*t
            if t:
                # log(1+z) con z=ct/a, coda geometrica in modulo.
                z = c*t/a
                assert abs(z) <= Q(1, 8)
                delta = Q(sign*b, c)*sum((-1)**(j-1)*z**j/j for j in range(1, 20))
                err = Q(2*b, c)*abs(z**20)/20
                x = (a+delta-err, a+delta+err)
            else:
                x = a
            return dict(x=x, y=y), dict(x=Q(sign*b, y), y=c)

    initial, slopes = state(Q(0))
    endpoint, speeds = state(h)
    order = list(initial)
    rng.shuffle(order)
    rng.shuffle(laws)
    laws = [law if rng.randrange(2) else "=".join(reversed(law.split("="))) for law in laws]
    prefix = (r"\displaystyle \mathbf{system}\ \mathbf{variables}\ "+",".join(order) +
              r" \colon 1;\ \mathbf{laws}\ ")
    rel = r"\le" if h > 0 else r"\ge"
    start = rf"{origin}\,\mathrm{{s}}"
    suffix = rf";\ \mathbf{{enclose}}\ {start}{rel} t{rel} {scalar(origin+h)}\,\mathrm{{s}}\ \mathbf{{steps}}\ {steps}"
    data = ",".join(f"{k}={initial[k]}" for k in rng.sample(order, len(order)))
    rates = rng.sample(order, len(order))
    unit = rng.choice([r"\,\mathrm{Hz}", r"\,\mathrm{s^{-1}}"])
    def source(bad):
        eq = list(laws)
        if bad == "pole":
            left, right = eq[0].split("=")
            eq[0] = rf"({u}-({scalar(slopes['x'])}))^0({left})={right}"
        values = ",".join(f"{rate(k)}={scalar(slopes[k]+100*(bad == 'rate' and k == 'x'))}{unit}" for k in rates)
        return (prefix+", ".join(eq)+r";\ \mathbf{initially}\ "+data+
                rf";\ \mathbf{{branch}}\ t={start};\ \mathbf{{rates}}\ "+values+suffix)

    names = order+[rate(k) for k in order]
    values = {**endpoint, **{rate(k): speeds[k] for k in order}}
    return source("ok"), source("rate"), source("pole"), names, values


def checked_width(answer, order, values):
    parts = answer.split(", ")
    if len(parts) != len(order):
        return None
    width = Q(0)
    for part, key in zip(parts, order):
        match = re.fullmatch(re.escape(key)+r" \\in \[([-0-9.]+),([-0-9.]+)\]", part)
        if not match:
            return None
        lo, hi = Q(match[1]), Q(match[2])
        value = values[key]
        lower, upper = value if isinstance(value, tuple) else (value, value)
        if not lo <= lower <= upper <= hi:
            return None
        width = max(width, hi-lo)
    return width


def encode(field, text):
    data = text.encode("ascii")
    return f"{field} {len(data)} {data.hex()}\n"


def obstructions(program, count, rng, folder):
    # Il tempo normalizzato percorre [0,2]. Nel punto interno 1 compare
    # una collisione di radici, una radice che scompare o un polo. La
    # collisione blocca la prova regolare pur ammettendo soluzioni lisce.
    items = []
    for i in range(count):
        a, b = rng.randint(1, 5), rng.randint(1, 5)
        start = rng.randint(-5, 5)
        direction = rng.choice([-1, 1])
        end = start+Q(2*direction, b)
        rel = r"\le" if direction > 0 else r"\ge"
        clock = rf"({direction*b})(t\,\mathrm{{Hz}}-({start}))"
        v = r"(\dot{x}\,\mathrm{s})"
        law = [f"{v}^2=({a}(1-{clock}))^2", f"{v}^2={a*a}(1-{clock})",
               f"(1-{clock})^0{v}^2={a*a}", f"({v}-{a+1})^0{v}={a}+{clock}"][i % 4]
        items.append(r"\item $\displaystyle \mathbf{system}\ \mathbf{variables}\ x \colon 1;\ \mathbf{laws}\ "+
                     law+rf";\ \mathbf{{initially}}\ x={b};\ \mathbf{{branch}}\ t={start}\,\mathrm{{s}};"+
                     rf"\ \mathbf{{rates}}\ \dot{{x}}={a}\,\mathrm{{Hz}};\ \mathbf{{enclose}}\ "+
                     rf"{start}\,\mathrm{{s}}{rel} t{rel} {scalar(end)}\,\mathrm{{s}}\ \mathbf{{steps}}\ 1$")
    doc, proof = folder/"singular.tex", folder/"singular.cert"
    doc.write_text("\\begin{enumerate}\n"+"\n".join(items)+"\n\\end{enumerate}\n")
    run = subprocess.run([program, "--physics", "--certificates", proof, doc], capture_output=True, text=True)
    (folder/"singular.log").write_text(run.stdout+run.stderr)
    results = re.findall(r"^\s*\d+\. (.*)$", run.stdout, re.M)
    if len(results) != count or run.returncode not in (0, 1) or proof.read_text().strip():
        raise SystemExit(f"BUG expected {count} unproved spans, received {len(results)} verdicts")
    for idx, result in enumerate(results):
        if not result.startswith("NOT PROVED"):
            raise SystemExit(f"BUG incorrect verdict on {items[idx]}\nObserved {result}")


def main(program, checker, n, seed, folder):
    if n < 1:
        raise SystemExit("positive count required")
    folder.mkdir(exist_ok=True, parents=True)
    rng = random.Random(seed)
    cases = [draw(rng, i) for i in range(n)]
    doc, proof = folder/"items.tex", folder/"good.cert"
    doc.write_text("\\begin{enumerate}\n"+"".join("\\item $"+c[0]+"$\n" for c in cases)+"\\end{enumerate}\n")
    run = subprocess.run([program, "--physics", "--certificates", proof, doc], capture_output=True, text=True)
    (folder/"engine.log").write_text(run.stdout+run.stderr)
    results = re.findall(r"^\s*\d+\. (.*)$", run.stdout, re.M)
    bad = []
    answers, coarse = [], []
    for i, (result, c) in enumerate(zip(results, cases), 1):
        answer = result.partition("certificate checked: ")[2]
        width = checked_width(answer, c[3], c[4])
        if not result.startswith("SOLVED ") or width is None:
            bad.append(f"{i}. {c[0]}\nExpected {c[4]}\nObserved {result}")
        elif width > Q(1, 10):
            coarse.append(i)
        answers.append(answer)
    (folder/"findings.txt").write_text("\n".join(bad))
    if bad or run.returncode or len(results) != n:
        raise SystemExit(f"BUG {len(bad)} differing enclosures, received {len(results)} of {n}\n" +
                         (bad[0] if bad else run.stderr))
    # L'inclusione è obbligatoria sul primo tubo. Se è corretta ma larga,
    # ripetiamo la stessa domanda con una partizione più fine e controlliamo
    # separatamente la qualità della stima e la correttezza dell'inclusione.
    if coarse:
        refined = folder/"refined.tex"
        extra = folder/"refined.cert"
        rows = [cases[i-1][0].rsplit(" ", 1)[0]+" 4" for i in coarse]
        refined.write_text("\\begin{enumerate}\n"+"".join("\\item $"+row+"$\n" for row in rows)+"\\end{enumerate}\n")
        retry = subprocess.run([program, "--physics", "--certificates", extra, refined], capture_output=True, text=True)
        results = re.findall(r"^\s*\d+\. (.*)$", retry.stdout, re.M)
        (folder/"refined.log").write_text(retry.stdout+retry.stderr)
        if retry.returncode or len(results) != len(coarse):
            raise SystemExit("BUG failed refinement")
        for idx, result in zip(coarse, results):
            case = cases[idx-1]
            width = checked_width(result.partition("certificate checked: ")[2], case[3], case[4])
            if not result.startswith("SOLVED ") or width is None:
                raise SystemExit(f"BUG incorrect refinement at item {idx}")
            if width > Q(1, 10):
                raise SystemExit(f"SUSPECT wide refinement at item {idx}")
        replay = subprocess.run([checker, extra], capture_output=True, text=True)
        if f"Summary: {len(coarse)} certificates accepted, 0 not." not in replay.stdout:
            raise SystemExit("BUG failed refinement replay")
    certs = proof.read_text().split("end\n")
    if len(certs) != n+1 or certs[-1]:
        raise SystemExit("BUG unexpected certificate count")
    for kind in ("good", "rate", "pole", "answer", "label", "derive", "pivot", "lift"):
        path = proof if kind == "good" else folder/"altered.cert"
        if kind != "good":
            with path.open("w") as out:
                for i, (cert, data, answer) in enumerate(zip(certs, cases, answers), 1):
                    if cert.count("\nlift\n") != 1 or "\nderive " not in cert or "\ntangent\ntaylor " not in cert:
                        raise SystemExit(f"BUG missing continuation proof at item {i}")
                    if kind in ("rate", "pole"):
                        before = encode("source", data[0])
                        after = encode("source", data[1 if kind == "rate" else 2])
                        changed = cert.replace(before, after)
                    elif kind in ("answer", "label"):
                        if kind == "answer":
                            wrong = re.sub(r"\[[^]]+\]$", "[999999,999999]", answer)
                        else:
                            # Scambia le etichette del primo valore e del suo tasso.
                            parts = answer.split(", ")
                            j = len(parts)//2
                            parts[0] = data[3][j]+parts[0][len(data[3][0]):]
                            parts[j] = data[3][0]+parts[j][len(data[3][j]):]
                            wrong = ", ".join(parts)
                        changed = cert.replace(encode("answer", answer), encode("answer", wrong))
                    elif kind == "derive":
                        changed = re.sub(r"\nderive \d+\n", "\n", cert, count=1)
                    elif kind == "pivot":
                        changed = re.sub(r"\npivot \d+ \d+\n", "\n", cert, count=1)
                    else:
                        changed = cert.replace("\nlift\n", "\nreduce\n")
                    if changed == cert:
                        raise SystemExit(f"BUG unchanged {kind} at item {i}")
                    out.write(changed+"end\n")
        replay = subprocess.run([checker, path], capture_output=True, text=True)
        (folder/(kind+".log")).write_text(replay.stdout+replay.stderr)
        expected = n if kind == "good" else 0
        summary = f"Summary: {expected} certificates accepted, {n-expected} not."
        if summary not in replay.stdout or replay.stdout.count("REJECTED") != n-expected:
            raise SystemExit(f"BUG replay {kind} expected {summary}")
    blocked = max(4, n//4)
    obstructions(program, blocked, rng, folder)
    print(f"PASS seed {seed}, {n} enclosures and replays, {len(coarse)} refinements, "
          f"{7*n} rejected mutations, {blocked} obstructed spans")


if __name__ == "__main__":
    if len(sys.argv) != 6:
        raise SystemExit("Usage: python3 -I tools/fuzz/fuzz_physical_branch.py PROGRAM CHECKER COUNT SEED FOLDER")
    main(*sys.argv[1:3], int(sys.argv[3]), int(sys.argv[4]), Path(sys.argv[5]))
