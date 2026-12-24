"""Verifica degli ordini misti in enclose con dati puntuali e intervallari.

Uso: python3 -I tools/fuzz/fuzz_physical_jet.py PROGRAM CHECKER COUNT SEED FOLDER

Per i polinomi l'oracolo applica direttamente la formula di Taylor
finita a ogni derivata e a ogni estremo. Per le leggi non polinomiali
controlla seni, coseni o logaritmi con limiti razionali espliciti.
Non costruisce il sistema del primo ordine usato dal programma.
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


def name(x, j, numeric=False):
    if not j:
        return x
    if numeric or j > 2:
        return rf"{x}^{{({j})}}"
    return rf"\dot{{{x}}}" if j == 1 else rf"\ddot{{{x}}}"


def quantity(x, j):
    return str(x)+(rf"\,\mathrm{{Hz}}^{{{j}}}" if j else "")


def trig(t, parity, a):
    # Per |t|<1 il valore è fra due somme parziali consecutive.
    assert abs(t) < 1
    total = Q(0)
    for k in range(13):
        before = total
        j = 2*k+parity
        total += a*(-1)**k*t**j/factorial(j)
    return tuple(sorted((before, total)))


def draw(rng, index):
    family = index % 8
    a, b, c = (rng.randint(1, 4) for _ in range(3))
    h = Q(rng.choice([-1, 1]), rng.choice([8, 16, 32]))
    t0 = rng.randint(-4, 4)
    steps = rng.choice([1, 2])
    cells = 0
    data, target = {}, {}
    def poly(var, values, highest):
        # Ciascun termine dipende da un diverso dato iniziale.
        d = len(values)
        for j in range(d):
            data[var, j] = values[j]
            lower = upper = Q(0)
            for k, item in enumerate(values[j:]+[highest]):
                lo, hi = item if isinstance(item, tuple) else (item, item)
                scale = h**k/factorial(k)
                lower += min(scale*lo, scale*hi)
                upper += max(scale*lo, scale*hi)
            target[var, j] = (lower, upper)
    def given(var, j):
        return name(var, j, rng.randrange(2))

    x = "x"
    if family <= 1:
        x = rng.choice(["x", "q_{2}", r"\theta"])
        d = rng.randint(2, 6)
        top = given(x, d)
        values = [rng.randint(-3, 3) for _ in range(d)]
        if family:
            j = rng.randrange(1, d)
            values[j] = (values[j], values[j]+a)
            cells = rng.choice([0, 2, 3, 4])
        laws = [top+"="+quantity(b, d)]
        poly(x, values, b)
    elif family == 2:
        # Due equazioni simultanee nelle derivate di ordini diversi.
        d = 3
        top = given(x, d)
        y = given("y", 2)+r"\,\mathrm{Hz}"
        laws = [top+"+"+y+"="+quantity(a+b, d), top+"-"+str(c)+y+"="+quantity(a-c*b, d)]
        poly(x, [a, b, c], a)
        poly("y", [b, -c], b)
    elif family == 3:
        # La posizione prescritta forza sia il tasso sia il moltiplicatore.
        d = 2
        top = given(x, d)
        t = rf"(t\,\mathrm{{Hz}}-({t0}))"
        laws = [top+r"=z\,\mathrm{Hz^2}", f"x={a}{t}^2+{b}{t}+{c}"]
        poly(x, [c, b], 2*a)
        poly("z", [2*a], 0)
    elif family == 4:
        # Il vincolo y=(x')² impone y'=2x'x''.
        d = 2
        top = given(x, d)
        laws = [top+"="+quantity(a, d), "y=("+given(x, 1)+r"\,\mathrm{s})^2"]
        poly(x, [(b, b+c), -c], a)
        data["y", 0] = c*c
        target["y", 0] = (a*h-c)**2
    elif family == 5:
        # Moto circolare con velocità angolare imposta dai dati iniziali.
        d = 2
        top = given(x, d)
        h /= 4
        steps = 2
        speed = rng.choice([-2, -1, 1, 2])
        angle = speed*h
        laws = [top+r"=l x\,\mathrm{Hz^2}", given("y", d)+r"=l y\,\mathrm{Hz^2}", f"x^2+y^2={a*a}"]
        data = {(x, 0): a, (x, 1): 0, ("y", 0): 0, ("y", 1): a*speed, ("l", 0): -speed**2}
        target = {(x, 0): trig(angle, 0, a), (x, 1): trig(angle, 1, -a*speed),
                  ("y", 0): trig(angle, 1, a), ("y", 1): trig(angle, 0, a*speed), ("l", 0): -speed**2}
    elif family == 6:
        # x=a+log(1+bt). Per |bt|<=1/8 la coda assoluta della serie
        # è minore del doppio del primo termine omesso in modulo.
        d = 2
        top = given(x, d)
        h /= 4
        z = b*h
        center = a+sum((-1)**(j-1)*z**j/j for j in range(1, 24))
        error = 2*abs(z**24)/24
        laws = [top+"=-("+given(x, 1)+")^2"]
        data = {(x, 0): a, (x, 1): b}
        target = {(x, 0): (center-error, center+error), (x, 1): b/(1+z)}
    else:
        d = rng.choice([7, 9, 15, 16, 17, 25, 32])
        top = given(x, d)
        laws = [top+"=0"]
        poly(x, [a, b, c]+[0]*(d-3), 0)

    order = sorted({k for k, j in data})
    rng.shuffle(order)
    rng.shuffle(laws)
    laws = [e if rng.randrange(2) else "=".join(reversed(e.split("="))) for e in laws]
    initial, intervals = [], []
    for (k, j), value in data.items():
        lhs = given(k, j)
        if isinstance(value, tuple):
            upper = quantity(value[1], j)
            line = lhs+r"\in["+quantity(value[0], j)+","+upper+"]"
            intervals.append(line)
            if (k, j) == (x, 1):
                bad = lhs+r"\in["+quantity(value[0], j)+r",1\,\mathrm{K}]"
        else:
            line = lhs+"="+quantity(value, j)
            initial.append(line)
            if (k, j) == (x, 1):
                bad = lhs+r"=1\,\mathrm{K}"
        if (k, j) == (x, 1):
            good = line
    rng.shuffle(initial)
    rng.shuffle(intervals)
    source = (r"\displaystyle \mathbf{system}\ \mathbf{variables}\ "+",".join(order) +
              r" \colon 1;\ \mathbf{laws}\ "+",".join(laws)+r";\ \mathbf{initially}\ "+",".join(initial))
    if intervals:
        source += r";\ \mathbf{box}\ "+",".join(intervals)
    rel = r"\le" if h > 0 else r"\ge"
    source += rf";\ \mathbf{{enclose}}\ {t0}\,\mathrm{{s}}{rel} t{rel} {scalar(t0+h)}\,\mathrm{{s}}\ \mathbf{{steps}}\ {steps}"
    if cells:
        source += rf"\ \mathbf{{cells}}\ {cells}"

    names = [name(k, j) for k in order for j in sorted(i for var, i in data if var == k)]
    values = {name(k, j): value for (k, j), value in target.items()}
    return source, source.replace(good, bad, 1), source.replace(top, name(x, d+1, True), 1), names, values


def encode(field, text):
    raw = text.encode("ascii")
    return f"{field} {len(raw)} {raw.hex()}\n"


def valid(answer, names, expected):
    parts = answer.split(", ")
    if len(parts) != len(names):
        return False
    for part, key in zip(parts, names):
        match = re.fullmatch(re.escape(key)+r" \\in \[([-0-9.]+),([-0-9.]+)\]", part)
        if not match:
            return False
        lo, hi = Q(match[1]), Q(match[2])
        v = expected[key]
        lower, upper = v if isinstance(v, tuple) else (v, v)
        if not lo <= lower <= upper <= hi:
            return False
    return True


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
    bad, answers = [], []
    for i, (result, c) in enumerate(zip(results, cases), 1):
        answer = result.partition("certificate checked: ")[2]
        if not result.startswith("SOLVED ") or not valid(answer, c[3], c[4]):
            bad.append(f"{i}. {c[0]}\nExpected {c[4]}\nObserved {result}")
        answers.append(answer)
    (folder/"findings.txt").write_text("\n".join(bad))
    if bad or run.returncode or len(results) != n:
        raise SystemExit(f"BUG {len(bad)} differing enclosures, received {len(results)} of {n}\n" +
                         (bad[0] if bad else run.stderr))
    certs = proof.read_text().split("end\n")
    if len(certs) != n+1 or certs[-1]:
        raise SystemExit("BUG unexpected certificate count")
    for kind in ("good", "unit", "order", "answer", "label", "step"):
        path = proof if kind == "good" else folder/"altered.cert"
        if kind != "good":
            with path.open("w") as out:
                for i, (cert, data, answer) in enumerate(zip(certs, cases, answers), 1):
                    if kind in ("unit", "order"):
                        before = encode("source", data[0])
                        after = encode("source", data[1 if kind == "unit" else 2])
                        changed = cert.replace(before, after)
                    elif kind in ("answer", "label"):
                        j = next(index for index, k in enumerate(data[3]) if k.startswith(r"\dot{"))
                        parts = answer.split(", ")
                        if kind == "label":
                            parts[j] = parts[j].replace(r"\dot{", r"\ddot{", 1)
                        else:
                            parts[j] = re.sub(r"\[[^]]+\]$", "[999999,999999]", parts[j])
                        changed = cert.replace(encode("answer", answer), encode("answer", ", ".join(parts)))
                    else:
                        changed = re.sub(r"\n(taylor|transport) \d+\n", r"\n\1 0\n", cert, count=1)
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
        raise SystemExit("Usage: python3 -I tools/fuzz/fuzz_physical_jet.py PROGRAM CHECKER COUNT SEED FOLDER")
    main(*sys.argv[1:3], int(sys.argv[3]), int(sys.argv[4]), Path(sys.argv[5]))
