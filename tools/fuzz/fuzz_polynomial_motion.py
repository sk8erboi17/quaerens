r"""Confronta cinque domande sulla stessa curva con l'oracolo intero.

Uso: python3 -I tools/fuzz/fuzz_polynomial_motion.py ENGINE CHECKER COUNT SEED OUT

Il polinomio prescritto è a + b u^r, con u tempo in secondi. I valori
delle sue derivate al tempo T dipendono solo da fattoriali e potenze
intere. Per a,b positivi il primo ingresso in a+b T^r avviene a T,
perciò il salto che ne inverte il segno è raggiungibile soltanto con
l'estremo incluso. L'oracolo non esegue né integrazione né riduzione.
"""
import math
import random
import re
import subprocess
import sys
from fractions import Fraction
from pathlib import Path


def build(rng):
    """Cambia nomi, permutazioni, unità di tempo, dati e ordine."""
    order = rng.randrange(3, 7)
    a, b = rng.randint(1, 6), rng.randint(1, 4)
    t = rng.choice([1, 2])
    names = rng.sample("abcdhkmnopruvxyz", order + 1)
    x, clock = names[0], names.pop()
    hz = r"\,\mathrm{Hz}"
    end = str(t) + r"\,\mathrm{s}" if rng.randrange(2) else str(1000*t) + r"\,\mathrm{ms}"
    span = r"0\le t\le " + end
    values = [b * math.factorial(order) // math.factorial(order-j) * t**(order-j) for j in range(order)]
    values[0] += a
    acceleration = b * math.factorial(order)

    def mix(terms):
        return ",".join(rng.sample(terms, len(terms)))

    def system(variables, laws):
        return (r"\mathbf{system}\ \mathbf{variables}\ " + mix(variables) +
                r"\colon 1;\ \mathbf{laws}\ " + mix(laws) + r";\ ")

    def rate(var):
        return r"\dot{" + var + "}"

    def derivative(j):
        if not j:
            return x
        if j in (1, 2):
            return "\\" + "d"*j + "ot{" + x + "}"
        return x + "^{(" + str(j) + ")}"

    def start(data):
        return r"\mathbf{initially}\ " + mix(data) + r";\ "

    def enclose():
        return r"\mathbf{enclose}\ " + span + r"\ \mathbf{steps}\ 16"

    ode = system([x], [derivative(order) + "=" + str(acceleration) + hz + "^" + str(order)])
    ode += start([x+"="+str(a)] + [derivative(j)+"=0" for j in range(1, order)])
    ode += r"\mathbf{simulate}\ " + span + r"\ \mathbf{accuracy}\ 10^{-9}"
    yield ode, "estimate", dict(zip(map(derivative, range(order)), values))

    # La legge algebrica e la catena hanno tante righe quante coordinate.
    constraints = [rate(y)+"="+z+hz for y, z in zip(names, names[1:])]
    constraints.append(f"{x}={a}+{b}(t{hz})^{order}")
    dae = system(names, constraints) + r"\mathbf{initialize}\ t=0;\ " + enclose()
    yield dae, "endpoint", dict(zip(names, values))

    forcing = f"{order*b}(t{hz})^{order-1}{hz}"
    network = system([x, clock], [rate(x)+"="+forcing, clock+"=2"+x])
    network += start([x+"="+str(a)]) + r"\mathbf{observe}\ " + mix([clock, rate(x)]) + r";\ " + enclose()
    yield network, "endpoint", {clock: 2*values[0], rate(x): values[1]}

    # Le due esecuzioni differiscono soltanto sul bordo del dominio.
    field = system([clock, x], [rate(clock)+"=1"+hz, rate(x)+f"={order*b}{clock}^{order-1}{hz}"])
    field += start([clock+"=0", x+"="+str(a)])
    for sign, kind in [(r"\le ", "reached"), ("<", "open")]:
        question = field + r"\mathbf{domain}\ " + x + sign + str(values[0])
        question += r";\ \mathbf{guard}\ " + x + "=" + str(values[0])
        question += r";\ \mathbf{reset}\ " + x + "=-" + x
        question += r";\ \mathbf{reachable}\ " + x + "=-" + str(values[0])
        question += r";\ \mathbf{via}\ \mathbf{move}(1," + end + r"),\mathbf{jump}(1)"
        yield question, kind, {}


def agrees(row, kind, values):
    """L'errore della stima si misura, le inclusioni si confrontano esattamente."""
    if kind == "open":
        return row.startswith("NOT PROVED")
    if kind == "reached":
        return row.startswith("PROVED") and "exact hybrid execution" in row
    if kind == "estimate":
        if not row.startswith("NOT PROVED: uncertified"):
            return False
        for key, target in values.items():
            found = re.search(", " + re.escape(key) + r" = ([-+.e0-9]+)", row)
            if not found or abs(Fraction(found[1]) - target) > Fraction(1+target, 10**7):
                return False
        return True
    if not row.startswith("SOLVED"):
        return False
    for key, target in values.items():
        found = re.search(r"(?:^|[ ,])" + re.escape(key) + r" \\in \[([-.0-9]+),([-.0-9]+)\]", row)
        if not found or not (Fraction(found[1]) <= target <= Fraction(found[2])):
            return False
    return True


def run(engine, checker, n, seed, folder):
    rng = random.Random(seed)
    folder.mkdir(parents=True, exist_ok=True)
    tests = [test for _ in range(n) for test in build(rng)]
    source, cert = folder/"motion.tex", folder/"motion.cert"
    source.write_text("".join(r"\item $\displaystyle " + text + "$\n" for text, _, _ in tests))
    proc = subprocess.run([engine, "--physics", "--certificates", cert, source], capture_output=True, text=True)
    (folder/"motion.log").write_text(proc.stdout + proc.stderr)
    rows = re.findall(r"^\s*\d+\. (.+)$", proc.stdout, re.M)
    if proc.returncode != 1 or len(rows) != len(tests):
        raise SystemExit(f"BUG incomplete run {proc.returncode}, {len(rows)} of {len(tests)}")
    errors = 0
    for i, (row, (_, kind, values)) in enumerate(zip(rows, tests), 1):
        if not agrees(row, kind, values):
            if errors < 8:
                print(f"BUG item {i} expected {kind} {values}, got {row}")
            errors += 1
    data = cert.read_text()
    actual = [bytes.fromhex(line).decode() for line in re.findall(r"^source \d+ (\w+)$", data, re.M)]
    wanted = [r"\displaystyle " + text for text, kind, _ in tests if kind in {"endpoint", "reached"}]
    if actual != wanted:
        print(f"BUG unexpected certificate sources {len(actual)} of {len(wanted)}")
        errors += 1
    replay = subprocess.run([checker, cert], capture_output=True, text=True)
    (folder/"checker.log").write_text(replay.stdout + replay.stderr)
    if replay.returncode or replay.stdout.count("ACCEPTED") != 3*n:
        print("BUG incomplete independent replay")
        errors += 1
    # Riusa esattamente il testimone della corsa ammessa dopo avere
    # aperto il bordo. Il salto richiede proprio il punto ora escluso.
    if not errors:
        traces = re.split(r"(?=^certificate )", data, flags=re.M)[1:]
        forged = folder/"open.cert"
        with forged.open("w") as out:
            for i, trace in enumerate(traces[2::3]):
                changed = (r"\displaystyle " + tests[5*i+4][0]).encode()
                field = f"source {len(changed)} {changed.hex()}"
                out.write(re.sub(r"^source .+$", field, trace, flags=re.M))
        invalid = subprocess.run([checker, forged], capture_output=True, text=True)
        (folder/"open.log").write_text(invalid.stdout + invalid.stderr)
        if invalid.returncode != 1 or invalid.stdout.count("REJECTED") != n:
            print("BUG a trajectory at an excluded boundary did not fail replay")
            errors += 1
    print(f"seed {seed}, {n} curves, {len(rows)} requests, {len(actual)} certificates, {n} altered domains, {errors} errors")
    return int(errors != 0)


if __name__ == "__main__":
    if len(sys.argv) != 6 or int(sys.argv[3]) < 1:
        raise SystemExit(__doc__)
    sys.exit(run(*sys.argv[1:3], int(sys.argv[3]), int(sys.argv[4]), Path(sys.argv[5])))
