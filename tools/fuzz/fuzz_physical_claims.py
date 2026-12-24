r"""Controlli indipendenti delle tesi su un modello di riferimento.

Uso: python3 -I tools/fuzz/fuzz_physical_claims.py PROGRAM CHECKER COUNT SEED FOLDER [--observations]

Per ogni famiglia si conosce il segno da una soluzione elementare o
dalla legge ai morsetti. Ogni tesi falsa ha un testimone all'istante
iniziale oppure alla lettura indicata esplicitamente nella formula.
Con --observations le somme alternate limitano le funzioni elementari
in due razionali e scelgono una soglia vicina al valore esatto.
"""
import random
import re
import subprocess
import sys
from collections import Counter
from fractions import Fraction
from pathlib import Path


def generate(rng):
    """Costruisce due tesi contrarie che condividono leggi e condizioni."""
    x = rng.choice("abcghkmpruvxyz")
    a, k, h = rng.randint(1, 200), rng.randint(1, 121), rng.randint(1, 60)
    shape = rng.randrange(4)
    if shape == 0:
        model = (rf"\operatorname{{Battery}}\ s(E={k*a}\,\mathrm{{V}}); "
                 rf"\operatorname{{Resistor}}\ r(R={k}\,\mathrm{{\Omega}}); "
                 r"\mathbf{connect}\ s.p,r.p;\ \mathbf{connect}\ r.n,s.n;")
        # La caduta è k*a sul resistore k, con il riferimento di corrente entrante.
        pair = [rf"r.i={v}\,\mathrm{{A}}" for v in (a, a+1)]
    else:
        if shape == 1:
            law = rf"-{k}{x}"
            # Il valore a exp(-kt) è positivo e ha massimo a nel punto iniziale.
            pair = [rf"0<{x}(t){op}{a}" for op in (r"\le ", "<")]
        elif shape == 2:
            law = str(rng.choice((k, -k)))
            value = a + int(law)*h
            pair = [rf"{x}({h}\,\mathrm{{s}})={v}" for v in (value, value-1)]
        else:
            law = str(k)
            pair = [rf"{x}\ge {a},{x}(t)={v}+{k}t\,\mathrm{{Hz}}" for v in (a, a+1)]
        model = (rf"\mathbf{{variables}}\ {x}\colon 1;\ \mathbf{{laws}}\ \dot{{{x}}}={law}\,\mathrm{{Hz}};"
                 rf"\ \mathbf{{initially}}\ {x}={a};")
    head = r"\mathbf{system}\ " + model + r"\ \mathbf{prove}\ "
    choice = rng.randrange(2)
    return head+pair[choice], head+pair[1-choice], "FALSE" if choice else "PROVED"


def bounds(family, t):
    """Termini consecutivi di una serie alternata a coda decrescente."""
    # Per 0 < t <= 4, dopo 80 termini il rapporto dei moduli
    # consecutivi è inferiore ad uno e continua a diminuire.
    exponent = int(family == "sin")
    term = t**exponent
    total = term
    step = 1 if family == "exp" else 2
    for _ in range(80):
        term = -term
        for _ in range(step):
            exponent += 1
            term *= t / exponent
        old, total = total, total + term
    return min(old, total), max(old, total)


def observe(rng):
    """Genera una tesi e la sua negazione oppure due soglie incompatibili."""
    x = rng.choice("abcghkmpruvxyz")
    a = rng.choice((-1, 1))*rng.randint(1, 23)
    k = rng.randint(1, 8)
    ticks = rng.randint(1, 16)
    t = Fraction(ticks, 4)
    moment = rf"{x}(\frac{{{ticks}}}{{{4*k}}}\,\mathrm{{s}})"
    family = rng.choice(("exp", "sin", "cos"))
    head = rf"\mathbf{{system}}\ \mathbf{{variables}}\ {x}\colon 1;\ \mathbf{{laws}}\ "
    if family == "exp":
        head += rf"\dot{{{x}}}=-{k}{x}\,\mathrm{{Hz}};\ \mathbf{{initially}}\ {x}={a};"
    else:
        head += rf"{x}={a}\{family}({k}t\,\mathrm{{Hz}});"
    head += r"\ \mathbf{prove}\ "
    shape = rng.randrange(4)
    if shape == 0:
        # Lo stesso istante espresso cambiando la scala dell'unità.
        other = rf"{x}(\frac{{{250*ticks}}}{{{k}}}\,\mathrm{{ms}})"
        body = rf"{x}(t){moment}"
        pair = [rf"{body}{op}{x}(t){other}" for op in ("=", r"\ne ")]
    elif shape == 1 and family == "exp":
        # Identità per ogni tempo e smentita già nell'origine.
        body = rf"{x}(t){moment}"
        pair = [rf"{body}={c}e^{{-{k}t\,\mathrm{{Hz}}-\frac{{{ticks}}}{{4}}}}" for c in (a*a, a*a+1)]
    else:
        lo, hi = sorted(a*z for z in bounds(family, t))
        scale = 10**rng.choice((6, 14, 24, 35, 44))
        below, above = (lo*scale)//1, (hi*scale)//1+1
        pair = [rf"{moment}>\frac{{{n}}}{{{scale}}}" for n in (below, above)]
    choice = rng.randrange(2)
    return head+pair[choice], head+pair[1-choice], "FALSE" if choice else "PROVED"


def run(engine, checker, count, seed, folder, factory):
    """Confronta anche i certificati con tesi e risposte scambiate separatamente."""
    rng = random.Random(seed)
    folder.mkdir(parents=True, exist_ok=True)
    data = [factory(rng) for _ in range(count)]
    tex = folder / "claims.tex"
    proof = folder / "claims.cert"
    tex.write_text("".join(r"\item $\displaystyle " + source + "$\n" for source, _, _ in data))
    result = subprocess.run([engine, "--physics", "--certificates", proof, tex], capture_output=True, text=True)
    (folder / "claims.log").write_text(result.stdout + result.stderr)
    results = re.findall(r"^\s*\d+\. (PROVED|FALSE|NOT PROVED|UNSUPPORTED)", result.stdout, re.M)
    print(f"Seed {seed}. Verdicts {dict(Counter(results))}")
    if len(results) != count or result.returncode not in (0, 1):
        raise RuntimeError("Missing or unreadable engine results")
    errors = 0
    for i, ((source, _, expected), got) in enumerate(zip(data, results), 1):
        if got != expected:
            tag = "BUG" if got in ("FALSE", "PROVED") else "UNDECIDED"
            print(f"{tag} {i} expected {expected} and got {got} for {source}")
            errors += 1
    if errors:
        return 1
    flip = {"answer 4 74727565": "answer 5 66616c7365", "answer 5 66616c7365": "answer 4 74727565"}
    wrong = folder / "claims-wrong.cert"
    wrong.write_text(re.sub(r"^answer .+$", lambda m: flip[m[0]], proof.read_text(), flags=re.M))
    other = folder / "claims-other.cert"
    changed = iter(s.encode() for _, s, _ in data)

    def replace_source(_):
        """Mantiene il formato della riga, alterando solo la tesi."""
        b = next(changed)
        return f"source {len(b)} {b.hex()}"

    other.write_text(re.sub(r"^source .+$", replace_source, proof.read_text(), flags=re.M))
    for file, goal in [(proof, "ACCEPTED"), (wrong, "REJECTED"), (other, "REJECTED")]:
        result = subprocess.run([checker, file], capture_output=True, text=True)
        (folder / (file.stem + "-replay.log")).write_text(result.stdout + result.stderr)
        verdicts = re.findall(r"^\s*\d+\. (ACCEPTED|REJECTED|CANNOT CHECK)", result.stdout, re.M)
        print(f"{file.name} {dict(Counter(verdicts))}")
        if result.returncode not in (0, 1) or verdicts != [goal]*count:
            print("BUG" if file != proof and "ACCEPTED" in verdicts else "FAILED", file)
            errors += 1
    return int(errors != 0)


if __name__ == "__main__":
    if (len(sys.argv) != 6 and sys.argv[6:] != ["--observations"]) or int(sys.argv[3]) < 1:
        raise SystemExit(__doc__)
    sys.exit(run(sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), Path(sys.argv[5]),
                 observe if len(sys.argv) == 7 else generate))
