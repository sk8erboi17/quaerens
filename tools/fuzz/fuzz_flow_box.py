r"""Controlli indipendenti di propagazione intervallare, equilibri e testimoni falsi.

Uso: python3 -I tools/fuzz/fuzz_flow_box.py PROGRAM CHECKER COUNT SEED FOLDER [vector|mass|wide|backward]

Ogni traiettoria positiva segue da una primitiva o da una formula razionale
verificabile per derivazione. Gli estremi esatti delle immagini sono calcolati
con Fraction. Gli zeri positivi delle quadratiche si controllano elevando al
quadrato gli estremi stampati. I file si scrivono nella cartella di lavoro.
"""
import random
import re
import subprocess
import sys
from fractions import Fraction
from pathlib import Path


def generate(rng):
    """Genera una famiglia e la sua immagine esatta, oppure un rifiuto necessario."""
    x, y = rng.sample("abcdhkmnopruvxyz", 2)
    a = rng.randint(-10, 10)
    b = a + rng.randint(0, 7)
    k = rng.choice((-5, -3, -1, 1, 2, 4))
    t = rng.randrange(5)
    h = rng.randint(1, 4)
    name = x
    box = rf"{x}\in[{a},{b}]"
    begin = rf"{t}\,\mathrm{{s}}" if t else "0"
    end = rf"{t+h}\,\mathrm{{s}}"
    shape = rng.randrange(7)
    square = None
    if shape == 0:
        law = rf"\dot{{{x}}}={k}\,\mathrm{{Hz}}"
        bounds = [(a+k*h, b+k*h)]
    elif shape == 1:
        name += "," + y
        law = rf"\dot{{{y}}}={k}\,\mathrm{{Hz}}, {y}\,\mathrm{{Hz}}=\dot{{{x}}}"
        box += rf",{y}\in[-1,2]"
        area = Fraction(k*h*h, 2)
        bounds = [(a - h + area, b + 2*h + area), (-1+k*h, 2+k*h)]
    elif shape == 2:
        law = rf"\dot{{{x}}}={k} t^2\,\mathrm{{Hz}}^3"
        area = Fraction(k*((t+h)**3-t**3), 3)
        bounds = [(a+area, b+area)]
    elif shape == 3:
        # x'=kx², per un tempo ben prima di ogni polo.
        law = rf"\dot{{{x}}}={k}{x}^2\,\mathrm{{Hz}}"
        begin, end = "0", r"\frac{1}{256}\,\mathrm{s}"
        bounds = [(Fraction(256*a, 256-k*a), Fraction(256*b, 256-k*b))]
    elif shape == 4:
        start = rng.randint(1, 60)
        square = rng.randint(start**2, (start+1)**2)
        law = rf"{x}^2={square}"
        box = rf"{x}\in[{start},{start+1}]"
        bounds = []
    elif shape == 5:
        # Un polo nella scatola iniziale rende impossibile il certificato.
        law = rf"\dot{{{x}}}=\frac{{1}}{{{x}-({a})}}\,\mathrm{{Hz}}"
        bounds = None
    else:
        # Il campo ha due equilibri distinti nell'intervallo.
        law = rf"\dot{{{x}}}=({x}^2-{k*k})\,\mathrm{{Hz}}"
        box = rf"{x}\in[{-abs(k)-1},{abs(k)+1}]"
        bounds = None
    query = r"\mathbf{equilibrium}" if shape in (4, 6) else (
        rf"\mathbf{{enclose}}\ {begin}\le t\le {end}\ \mathbf{{steps}}\ {rng.choice((1, 2, 3, 4))}")
    source = (rf"\displaystyle \mathbf{{system}}\ \mathbf{{variables}}\ {name}\colon 1;"
              rf"\ \mathbf{{laws}}\ {law};\ \mathbf{{box}}\ {box};\ {query}")
    return source, name.split(","), bounds, square


def generate_vector(rng):
    """Sistemi con zero noto, Jacobiano singolare o polo nel dominio dichiarato."""
    n = rng.randint(2, 4)
    names = rng.sample("abcdhkmnopruvxyz", n)
    roots = [rng.randint(-7, 7) for _ in names]
    shape = rng.randrange(6)
    boxes, laws = [], []
    for i, x in enumerate(names):
        r = roots[i]
        j = (i+1) % n
        y = names[j]
        difference = rf"({y}-({roots[j]}))"
        # Il massimo scarto D di uno zero dal centro verifica D ≤ D²/16
        # con D ≤ 1 oppure D ≤ D/4. Quindi D = 0, anche nel caso ciclico.
        correction = (rf"\frac{{{difference}^2}}{{16}}" if shape < 2 else rf"\frac{{{difference}}}{{4}}")
        if shape == 4:
            correction = rf"({roots[j]}-{y})"
        if shape == 5 and not i:
            correction = rf"\frac{{1}}{{{difference}}}"
        row = rf"{x}-({r})+{correction}"
        if shape in (0, 2):
            laws.append(rf"\dot{{{x}}}=({row})\,\mathrm{{Hz}}")
        else:
            laws.append(rf"{row}=0")
        boxes.append(rf"{x}\in[{r-1},{r+1}]")
    # Con scarti uguali il caso 4 ha infiniti zeri. Il caso 5 ha un polo.
    rng.shuffle(laws)
    rng.shuffle(boxes)
    source = (rf"\displaystyle \mathbf{{system}}\ \mathbf{{variables}}\ {','.join(names)}\colon 1;"
              rf"\ \mathbf{{laws}}\ {','.join(laws)};\ \mathbf{{box}}\ {','.join(boxes)};\ \mathbf{{equilibrium}}")
    return source, names, [(r, r) for r in roots] if shape < 4 else None, None


def generate_mass(rng):
    """Sistemi impliciti regolari e casi con vincoli o domini impossibili."""
    x, y = rng.sample("abcdhkmnopruvxyz", 2)
    dx, dy = rf"\dot{{{x}}}", rf"\dot{{{y}}}"
    hz, time = r"\,\mathrm{Hz}", r"(t\,\mathrm{Hz})"
    a, b = rng.randint(-4, 4), rng.randint(-4, 4)
    k, m = rng.choice((-3, -1, 1, 2)), rng.choice((-2, -1, 1, 4))
    n = rng.choice((8, 16, 32, 64))
    h = Fraction(1, n)
    shape = rng.randrange(13)
    names = [x]
    box = [rf"{x}\in[{a},{a+1}]"]
    bounds = None
    if shape == 0:
        # Derivando x=x0+k*t/(1+t) si trova k/(1+t)^2.
        laws = [rf"(1+{time})^2{dx}={k}{hz}"]
        bounds = [(a+k*h/(1+h), a+1+k*h/(1+h))]
    elif shape == 1:
        # Lo stesso fattore strettamente positivo appare sui due lati.
        mass = f"(10+{x}^2)"
        laws = [rf"{mass}{dx}={k}{mass}{hz}"]
        bounds = [(a+k*h, a+1+k*h)]
    elif shape == 2:
        # Famiglia accoppiata con determinante intero non nullo.
        names.append(y)
        box.append(rf"{y}\in[{b},{b+1}]")
        u, v = rng.randint(-3, 3), rng.randint(-3, 3)
        if u*v == 1:
            v = 0
        laws = [rf"{dx}+({u}){dy}={k+u*m}{hz}", rf"({v}){dx}+{dy}={v*k+m}{hz}"]
        bounds = [(a+k*h, a+1+k*h), (b+m*h, b+1+m*h)]
    elif shape == 3:
        names.append(y)
        box.append(rf"{y}\in[{b},{b+1}]")
        laws = [rf"(1+{time}){dx}+{dy}=({k+m}+({k}){time}){hz}", rf"{dy}={m}{hz}"]
        bounds = [(a+k*h, a+1+k*h), (b+m*h, b+1+m*h)]
    elif shape in (4, 5, 6):
        names.append(y)
        box = [rf"{x}\in[{a},{a}]", rf"{y}\in[{a*a},{a*a}]"]
        if shape == 4:
            # La soluzione soddisfa y=x² e x'=y lungo tutto l'arco.
            laws = [rf"{dx}={y}{hz}", rf"{y}={x}^2"]
            q = a/(1-a*h)
            bounds = [(q, q), (q*q, q*q)]
        else:
            laws = [rf"{dx}={k}{hz}", rf"{y}={x}^2+({m}){time}^3"]
            q = a+k*h
            bounds = [(q, q), (q*q+m*h**3, q*q+m*h**3)]
            if shape == 6:
                # Compatibilità solo per alcuni valori della scatola.
                box[0] = rf"{x}\in[{a},{a+1}]"
                bounds = None
    elif shape == 7:
        # Rango nullo in un istante interno, anche a velocità zero.
        laws = [rf"({2*n}{time}-1)^2{dx}=0"]
    elif shape == 8:
        laws = [rf"({x}-({a})){dx}={k}{hz}"]
    elif shape == 9:
        # L'annullamento del numeratore non elimina il polo.
        laws = [rf"\frac{{{dx}}}{{{2*n}{time}-1}}=0"]
    elif shape == 10:
        names.append(y)
        box.append(rf"{y}\in[{b},{b}]")
        laws = [rf"{dx}={dy}", rf"{k}{dx}={k}{dy}"]
    elif shape == 11:
        laws = [rf"{dx}^2={k*k}{hz}^2"]
    else:
        # Ramo strettamente positivo dell'equazione x²=(a+t)².
        a = rng.randint(1, 4)
        box = [rf"{x}\in[{a},{a}]"]
        laws = [rf"{x}^2=({a}+{time})^2"]
        bounds = [(a+h, a+h)]
    rng.shuffle(laws)
    rng.shuffle(box)
    source = (rf"\displaystyle \mathbf{{system}}\ \mathbf{{variables}}\ {','.join(names)}\colon 1;"
              rf"\ \mathbf{{laws}}\ {','.join(laws)};\ \mathbf{{box}}\ {','.join(box)};"
              rf"\ \mathbf{{enclose}}\ 0\le t\le \frac{{1}}{{{n}}}\,\mathrm{{s}}"
              rf"\ \mathbf{{steps}}\ {rng.choice((1, 2, 3))}")
    return source, names, bounds, None


def generate_wide(rng):
    """Vincoli puntuali razionali su righe di un sistema a più di 15 stati."""
    n = rng.randint(16, 32)
    names = [f"x_{{{i}}}" for i in range(1, n+1)]
    first, last, other = rng.sample(range(n), 3)
    a = rng.choice((-8, -5, -2, 1, 4, 7))
    shape = rng.randrange(4)
    t0 = Fraction(1, 3)
    x0 = Fraction(a, 3)
    laws, boxes, bounds = [], [], []
    for i, x in enumerate(names):
        if i == last:
            # La soluzione soddisfa z=(x0+t)^2. Uno scarto più piccolo
            # dell'errore di conversione richiede il controllo razionale.
            extra = r"+\frac{1}{10^{30}\cdot 10^{30}}" if shape == 3 else ""
            laws.append(rf"{x}=({names[first]}+t\,\mathrm{{Hz}})^2{extra}")
            z = (x0+t0+1)**2
            bounds.append((z, z))
            boxes.append(rf"{x}\in[\frac{{{(a+1)**2}}}{{9}},\frac{{{(a+1)**2}}}{{9}}]")
        else:
            laws.append(rf"\dot{{{x}}}=0")
            if i == first:
                # Quando la scatola non è puntuale l'uguaglianza vale
                # all'estremo sinistro, ma non su tutta la scatola.
                boxes.append(rf"{x}\in[\frac{{{a}}}{{3}},\frac{{{a+int(shape==2)}}}{{3}}]")
                bounds.append((x0, x0))
            else:
                lo = rng.randint(-2, 2)
                hi = lo + int(i == other and shape == 1)
                boxes.append(rf"{x}\in[{lo},{hi}]")
                bounds.append((lo, hi))
    rng.shuffle(laws)
    rng.shuffle(boxes)
    source = (rf"\displaystyle \mathbf{{system}}\ \mathbf{{variables}}\ {','.join(names)}\colon 1;"
              rf"\ \mathbf{{laws}}\ {','.join(laws)};\ \mathbf{{box}}\ {','.join(boxes)};"
              r"\ \mathbf{enclose}\ \frac{1}{3}\,\mathrm{s}\le t\le \frac{4}{3}\,\mathrm{s}\ \mathbf{steps}\ 1")
    return source, names, bounds if shape < 2 else None, None


def generate_backward(rng):
    """Primitiva nota o vincolo esatto con il dato al tempo maggiore."""
    x, y = rng.sample("abcdhkmnopruvxyz", 2)
    dx, dy = rf"\dot{{{x}}}", rf"\dot{{{y}}}"
    hz, time = r"\,\mathrm{Hz}", r"(t\,\mathrm{Hz})"
    n = rng.choice((3, 4, 8, 16))
    j = rng.randrange(-1, n+1)
    t0, t1 = Fraction(j, n), Fraction(j-1, n)
    h = t1-t0
    a = rng.randint(-4, 4)
    b = a + rng.randint(0, 3)
    k = rng.choice((-3, -1, 1, 2))
    p = rng.randint(2, 7)
    tau = rf"({time}-\frac{{{j}}}{{{n}}})"
    shape = rng.randrange(11)
    names = [x]
    box = [rf"{x}\in[{a},{b}]"]
    bounds = None
    if shape == 0:
        laws = [rf"{dx}={k}{hz}"]
        bounds = [(a+k*h, b+k*h)]
    elif shape == 1:
        # x(t)-x(t0)=k*(t^p-t0^p), con p anche oltre il grado del resto.
        laws = [rf"{dx}={k*p}{time}^{p-1}{hz}"]
        area = k*(t1**p-t0**p)
        bounds = [(a+area, b+area)]
    elif shape == 2:
        names.append(y)
        box.append(rf"{y}\in[-1,2]")
        laws = [rf"{dy}={k}{hz}", rf"{dx}={y}{hz}"]
        # Il tempo negativo inverte gli estremi del termine h*y0.
        area = k*h*h/2
        bounds = [(a+2*h+area, b-h+area), (-1+k*h, 2+k*h)]
    elif shape == 3:
        laws = [rf"(2+{time})^2{dx}={k}{hz}"]
        area = k*(1/(2+t0)-1/(2+t1))
        bounds = [(a+area, b+area)]
    elif shape == 4:
        mass = f"(32+{x}^2)"
        laws = [rf"{mass}{dx}={k}{mass}{hz}"]
        bounds = [(a+k*h, b+k*h)]
    elif shape in (5, 6):
        names.append(y)
        laws = [rf"{dx}={y}{hz}", rf"{y}={k}{tau}^{p}"]
        # Il dato di y dipende dal primo estremo. Nell'altro caso
        # imponiamo per errore il dato che varrebbe al tempo finale.
        if shape == 5:
            box.append(rf"{y}\in[0,0]")
            area = k*h**(p+1)/(p+1)
            bounds = [(a+area, b+area), (k*h**p, k*h**p)]
        else:
            wrong = rf"\frac{{{k*(-1)**p}}}{{{n**p}}}"
            box.append(rf"{y}\in[{wrong},{wrong}]")
    elif shape == 7:
        names.append(y)
        box.append(rf"{y}\in[-1,2]")
        laws = [rf"{dx}+{dy}=({k}+1){hz}", rf"2{dx}-{dy}=({2*k}-1){hz}"]
        bounds = [(a+k*h, b+k*h), (-1+h, 2+h)]
    elif shape == 8:
        # All'istante intermedio il coefficiente di x' si annulla.
        laws = [rf"({2*n}{tau}+1)^2{dx}=0"]
    elif shape == 9:
        laws = [rf"{dx}=\frac{{1}}{{{2*n}{tau}+1}}{hz}"]
    else:
        # Il polo della soluzione cade strettamente tra i due tempi.
        box = [rf"{x}\in[1,1]"]
        laws = [rf"{dx}={-2*n}{x}^2{hz}"]
    rng.shuffle(laws)
    rng.shuffle(box)
    source = (rf"\displaystyle \mathbf{{system}}\ \mathbf{{variables}}\ {','.join(names)}\colon 1;"
              rf"\ \mathbf{{laws}}\ {','.join(laws)};\ \mathbf{{box}}\ {','.join(box)};"
              rf"\ \mathbf{{enclose}}\ \frac{{{j}}}{{{n}}}\,\mathrm{{s}}\ge t\ge \frac{{{j-1}}}{{{n}}}\,\mathrm{{s}}"
              rf"\ \mathbf{{steps}}\ {rng.choice((1, 2, 3))}")
    return source, names, bounds, None


def parse_answer(answer, names):
    """Rilegge gli intervalli finali, compreso l'ordine delle coordinate."""
    values = []
    for field in answer.split(", "):
        match = re.fullmatch(r"([a-z](?:_\{[0-9]+\})?) \\in \[(-?[0-9.]+),(-?[0-9.]+)\]", field)
        if not match or match[1] != names[len(values)]:
            raise ValueError(f"unreadable interval answer {answer}")
        values.append((Fraction(match[2]), Fraction(match[3])))
    if len(values) != len(names):
        raise ValueError(f"missing coordinate in {answer}")
    return values


def alter(cert):
    """Un intervallo lontano da ogni soluzione e un passo impossibile."""
    rows = cert.splitlines()
    answer = bytes.fromhex(rows[3].split()[2]).decode()
    replacement = re.sub(r"\[[^]]+]", "[1000000,1000000]", answer, count=1).encode()
    forged = rows.copy()
    forged[3] = f"answer {len(replacement)} {replacement.hex()}"
    if rows[4].startswith("newton "):
        rows[4] = "newton " + str(-int(rows[4].split()[1])) + " " + rows[4].split()[2]
    elif rows[4].startswith("krawczyk "):
        # Una riga nulla del precondizionatore rende impossibile la contrazione.
        rows[5] = "matrix " + " ".join(["0"]*(len(rows[5].split())-1))
    elif rows[6].startswith("solve "):
        # Indice fuori dai limiti o ripetizione della stessa equazione.
        n = len(rows[6].split()) - 1
        rows[6] = "solve " + ("0" if n == 1 else " ".join(["1"]*n))
    else:
        # Una scatola con il bordo superiore minore di quello inferiore.
        rows[5] = "tube 1 0 0 0 " + " ".join(rows[5].split()[5:])
    result = ["\n".join(forged) + "\n", "\n".join(rows) + "\n"]
    source = bytes.fromhex(rows[2].split()[2]).decode()
    if r"\ge t\ge " in source:
        # Conserviamo prova, risposta e tempi, ma cambiamo le due relazioni.
        # Una catena con gli estremi nell'ordine sbagliato non è un quesito.
        reversed_order = source.replace(r"\ge t\ge ", r"\le t\le ").encode()
        changed = cert.splitlines()
        changed[2] = f"source {len(reversed_order)} {reversed_order.hex()}"
        result.append("\n".join(changed) + "\n")
    return result


def main(program, checker, count, seed, folder, factory):
    """Controlla ogni risposta pubblica e ripete i certificati nel processo indipendente."""
    rng = random.Random(seed)
    folder.mkdir(parents=True, exist_ok=True)
    data = [factory(rng) for _ in range(count)]
    document, certificates = folder / "box.tex", folder / "box.cert"
    document.write_text("\\begin{enumerate}\n" + "".join(
        "\\item $" + source + "$\n" for source, *_ in data) + "\\end{enumerate}\n")
    run = subprocess.run([program, "--physics", "--certificates", certificates, document],
                         stdout=subprocess.PIPE, text=True)
    (folder / "engine.log").write_text(run.stdout)
    rows = run.stdout.splitlines()
    if run.returncode not in (0, 1) or len(rows) != count:
        raise RuntimeError(f"engine status {run.returncode}, expected {count} verdicts, got {len(rows)}")
    errors = refused = solved = 0
    originals = certificates.read_text().split("end\n")
    altered = []
    for index, ((source, names, bounds, square), row) in enumerate(zip(data, rows), 1):
        if "SOLVED " not in row:
            if "NOT PROVED" not in row or bounds is not None:
                print("UNDECIDED", index, row)
                refused += 1
            continue
        cert = originals[solved] + "end\n"
        solved += 1
        altered.extend(alter(cert))
        fields = cert.splitlines()
        answer = row.split(": ", 1)[1]
        if bytes.fromhex(fields[2].split()[2]).decode() != source or bytes.fromhex(fields[3].split()[2]).decode() != answer:
            raise RuntimeError(f"unbound certificate for item {index}")
        values = parse_answer(answer, names)
        if square is not None:
            lo, hi = values[0]
            valid = 0 <= lo and lo**2 <= square <= hi**2 and lo <= hi
        else:
            valid = bounds is not None and all(l <= a <= b <= u for (l, u), (a, b) in zip(values, bounds))
        if not valid:
            print("BUG", index, source, answer, bounds, square)
            errors += 1
    if len(originals) != solved+1 or originals[-1] or not solved:
        raise RuntimeError("incorrect number of certificates")
    forged = folder / "altered.cert"
    forged.write_text("".join(altered))
    for path, target in [(certificates, solved), (forged, 0)]:
        result = subprocess.run([checker, path], text=True, stdout=subprocess.PIPE)
        path.with_suffix(".log").write_text(result.stdout)
        expected = solved if target else len(altered)
        if len(result.stdout.splitlines()) != expected+1 or result.returncode not in (0, 1):
            raise RuntimeError(f"checker failed for {path.name}")
        if result.stdout.count(". ACCEPTED") != target or result.stdout.count(". REJECTED") != expected-target:
            print("BUG unexpected checker verdicts for", path.name)
            errors += 1
    print(f"seed={seed} cases={count} certified={solved} refused_as_expected={count-solved-refused} "
          f"unexpected_refusals={refused} mutations={len(altered)} errors={errors}")
    return int(bool(errors or refused))


if __name__ == "__main__":
    _, program, checker, count, seed, folder, *mode = sys.argv
    families = {(): generate, ("vector",): generate_vector, ("mass",): generate_mass, ("wide",): generate_wide,
                ("backward",): generate_backward}
    if tuple(mode) not in families:
        raise ValueError("expected vector, mass, wide or backward")
    sys.exit(main(program, checker, int(count), int(seed), Path(folder), families[tuple(mode)]))
