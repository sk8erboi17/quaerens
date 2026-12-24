r"""Controlla i tubi dopo riduzione dell'indice con traiettorie note.

Uso: python3 -I tools/fuzz/fuzz_physical_reduction.py PROGRAM CHECKER COUNT SEED FOLDER

Per le famiglie algebriche, il valore finale deriva dalla curva in forma
chiusa. Per il moto circolare, due somme razionali alternate delimitano
ciascuna coordinata. Si confrontano tutte le coordinate, si ripetono i
controlli autonomi e si alterano la sorgente, la prova e la risposta.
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


def trigonometric(angle, parity, multiplier):
    # Per |angolo| < 1 i moduli dei termini decrescono strettamente.
    total = Q(0)
    for k in range(12):
        before = total
        power = 2*k+parity
        total += multiplier*(-1)**k*angle**power/factorial(power)
    return tuple(sorted((before, total)))


def draw(rng, index):
    family = index % 5
    a, b, c = (rng.randint(1, 4) for _ in range(3))
    h = Q(rng.choice([-1, 1]), rng.choice([8, 16, 32]))
    steps = rng.choice([1, 2])
    if family == 0:
        # Derivate consecutive di un monomio traslato nel valore.
        names = "xvzwp"[:rng.randint(2, 5)]
        d = rng.randint(2, 5)
        laws = [rf"\dot{{{i}}}={j}\,\mathrm{{Hz}}" for i, j in zip(names, names[1:])]
        laws.append(rf"x={a}(t\,\mathrm{{Hz}})^{{{d}}}+{b}")
        def state(t):
            out = {k: a*t**(d-j)*(factorial(d)//factorial(d-j)) if j <= d else 0
                   for j, k in enumerate(names)}
            out["x"] += b
            return out
        hidden = rng.choice(names[1:])
    elif family == 1:
        # Una coordinata segue una retta. Il grafico parabolico determina
        # la posizione, la velocità e l'accelerazione dell'altra.
        names = "xyvz"
        laws = [r"\dot{x}=v\,\mathrm{Hz}", r"\dot{v}=z\,\mathrm{Hz}",
                rf"\dot{{y}}={a}\,\mathrm{{Hz}}", f"x=y^2+{b}"]
        def state(t):
            y = c+a*t
            return dict(x=y*y+b, y=y, v=2*a*y, z=2*a*a)
        hidden = rng.choice("vz")
    elif family == 2:
        # Le due combinazioni indipendenti nascondono x=a t²+b.
        names = "xvz"
        u = r"(\dot{x}\,\mathrm{s}-v)"
        g = rf"(x-{a}(t\,\mathrm{{Hz}})^2-{b})"
        laws = [f"{u}+{p}{g}=0" for p in rng.sample([1, 2, 3, 5], 2)]
        laws.append(r"\dot{v}=z\,\mathrm{Hz}")
        def state(t):
            return dict(x=a*t*t+b, v=2*a*t, z=2*a)
        hidden = rng.choice("vz")
    elif family == 3:
        # La massa lineare è positiva, v è il prodotto massa per velocità.
        names = "xvm"
        laws = [r"m\dot{x}=v\,\mathrm{Hz}", rf"\dot{{m}}={a}\,\mathrm{{Hz}}",
                rf"x={b}(t\,\mathrm{{Hz}})^2+{c}"]
        def state(t):
            m = 8+c+a*t
            return dict(x=b*t*t+c, v=2*b*m*t, m=m)
        hidden = "v"
    else:
        # x=r cos(wt), y=r sin(wt) implicano un moltiplicatore w².
        names = "xyuvl"
        speed = rng.choice([-2, -1, 1, 2])
        h /= 4
        steps = 2
        laws = [r"\dot{x}=u\,\mathrm{Hz}", r"\dot{y}=v\,\mathrm{Hz}",
                r"\dot{u}=-l x\,\mathrm{Hz}", r"\dot{v}=-l y\,\mathrm{Hz}", f"x^2+y^2={a*a}"]
        def state(t):
            if t == 0:
                return dict(x=a, y=0, u=0, v=a*speed, l=speed**2)
            angle = speed*t
            return dict(x=trigonometric(angle, 0, a), y=trigonometric(angle, 1, a),
                        u=trigonometric(angle, 1, -a*speed), v=trigonometric(angle, 0, a*speed), l=speed**2)
        hidden = rng.choice("ul")

    initial = state(Q(0))
    endpoint = state(h)
    order = list(names)
    rng.shuffle(order)
    rng.shuffle(laws)
    laws = [law if rng.randrange(2) else "=".join(reversed(law.split("="))) for law in laws]
    prefix = (r"\displaystyle \mathbf{system}\ \mathbf{variables}\ "+",".join(order) +
              r" \colon 1;\ \mathbf{laws}\ ")
    rel = r"\le" if h > 0 else r"\ge"
    suffix = rf";\ \mathbf{{enclose}}\ 0{rel} t{rel} {scalar(h)}\,\mathrm{{s}}\ \mathbf{{steps}}\ {steps}"
    def source(bad):
        data = ",".join(f"{k}={initial[k]+int(bad == 'hidden' and k == hidden)}" for k in initial)
        eq = list(laws)
        if bad == "pole":
            left, right = eq[0].split("=")
            eq[0] = rf"(1-\frac{{t}}{{{scalar(h)}\,\mathrm{{s}}}})^0({left})={right}"
        return prefix+", ".join(eq)+r";\ \mathbf{initially}\ "+data+suffix

    return source("ok"), source("hidden"), source("pole"), order, endpoint


def check_bounds(answer, order, values):
    parts = answer.split(", ")
    if len(parts) != len(order):
        return False
    for part, key in zip(parts, order):
        match = re.fullmatch(r"([a-z]) \\in \[([-0-9.]+),([-0-9.]+)\]", part)
        if not match or match[1] != key:
            return False
        lo, hi = Q(match[2]), Q(match[3])
        value = values[key]
        lower, upper = value if isinstance(value, tuple) else (value, value)
        if not lo <= lower <= upper <= hi or hi-lo > Q(1, 10):
            return False
    return True


def encode(field, text):
    data = text.encode("ascii")
    return f"{field} {len(data)} {data.hex()}\n"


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
    answers = []
    for i, (result, c) in enumerate(zip(results, cases), 1):
        answer = result.partition("certificate checked: ")[2]
        if not result.startswith("SOLVED ") or not check_bounds(answer, c[3], c[4]):
            bad.append(f"{i}. {c[0]}\nExpected {c[4]}\nObserved {result}")
        answers.append(answer)
    (folder/"findings.txt").write_text("\n".join(bad))
    if bad or run.returncode or len(results) != n:
        raise SystemExit(f"BUG {len(bad)} differing enclosures, received {len(results)} of {n}\n" +
                         (bad[0] if bad else run.stderr))
    certs = proof.read_text().split("end\n")
    if len(certs) != n+1 or certs[-1]:
        raise SystemExit("BUG unexpected certificate count")
    for kind in ("good", "hidden", "pole", "answer", "derive", "pivot"):
        path = folder/(kind+".cert")
        if kind != "good":
            with path.open("w") as out:
                for i, (cert, data, answer) in enumerate(zip(certs, cases, answers), 1):
                    if cert.count("\nreduce\n") != 1 or cert.count("\nderive ") < 2:
                        raise SystemExit(f"BUG no repeated reduction at item {i}")
                    if kind in ("hidden", "pole"):
                        before = encode("source", data[0])
                        after = encode("source", data[1 if kind == "hidden" else 2])
                        changed = cert.replace(before, after)
                    elif kind == "answer":
                        wrong = re.sub(r"\[[^]]+\]", "[999999,999999]", answer, count=1)
                        changed = cert.replace(encode("answer", answer), encode("answer", wrong))
                    elif kind == "derive":
                        changed = re.sub(r"\nderive \d+\n", "\n", cert, count=1)
                    else:
                        changed = re.sub(r"\npivot \d+ \d+\n", "\n", cert, count=1)
                    if changed == cert:
                        raise SystemExit(f"BUG unchanged {kind} at item {i}")
                    out.write(changed+"end\n")
        replay = subprocess.run([checker, path], capture_output=True, text=True)
        (folder/(kind+".log")).write_text(replay.stdout+replay.stderr)
        expected = n if kind == "good" else 0
        summary = f"Summary: {expected} certificates accepted, {n-expected} not."
        if summary not in replay.stdout or replay.stdout.count("REJECTED") != n-expected:
            raise SystemExit(f"BUG replay {kind} expected {summary}")
    print(f"PASS seed {seed}, {n} enclosures and replays, {5*n} rejected mutations")


if __name__ == "__main__":
    if len(sys.argv) != 6:
        raise SystemExit("Usage: python3 -I tools/fuzz/fuzz_physical_reduction.py PROGRAM CHECKER COUNT SEED FOLDER")
    main(*sys.argv[1:3], int(sys.argv[3]), int(sys.argv[4]), Path(sys.argv[5]))
