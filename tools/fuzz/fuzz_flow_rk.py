r"""Controlli indipendenti sulle simulazioni adattive di Quaerens Physics.

Uso: python3 -I tools/fuzz/fuzz_flow_rk.py PROGRAM COUNT SEED FOLDER [--domains | --directed | --events]

Ogni traiettoria ha una soluzione elementare o una condizione esplicita
di rifiuto. Si confrontano i valori stampati, le decisioni sulle guardie
e la mancanza di ogni certificato. Gli scarti misurano il comportamento
sul campione, non sono una garanzia sull'errore globale.
"""

import argparse
import collections
import math
import random
import re
import subprocess
from pathlib import Path


def generate(rng, index):
    """Genera domanda e oracolo senza usare il programma o il suo metodo."""
    t0 = rng.randint(-4, 4)
    t1 = t0 + 1
    x, y = rng.randint(-5, 5), rng.randint(-5, 5)
    a, b = rng.randint(1, 4), rng.randint(1, 5)
    kind = index % 8
    variables = r"x\colon 1"
    initial = f"x={x}"
    until = ""
    if kind == 0:
        # Crescita o decadimento affine a tasso costante.
        rate = rng.choice((-1, 1)) * a
        laws = rf"\dot{{x}}=({rate}x+{b})\,\mathrm{{Hz}}"
        expected = {"x": (x+b/rate)*math.exp(rate)-b/rate}
    elif kind == 1:
        # Moltiplicando per 1+x si ottiene la derivata di x+x^2/2.
        start = abs(x)
        initial = f"x={start}"
        laws = rf"(1+x)\dot{{x}}=({b}+{a}(t\,\mathrm{{Hz}}-({t0})))\,\mathrm{{Hz}}"
        expected = {"x": math.sqrt((start+1)**2+2*b+a)-1}
    elif kind == 2:
        # Frequenza e dati arbitrari. Si ruota il vettore iniziale.
        variables, initial = r"x,y\colon 1", f"y={y},x={x}"
        laws = rf"\dot{{x}}={a}y\,\mathrm{{Hz}},\dot{{y}}=-{a}x\,\mathrm{{Hz}}"
        expected = {"x": x*math.cos(a)+y*math.sin(a), "y": y*math.cos(a)-x*math.sin(a)}
    elif kind == 3:
        # Massa dipendente dal tempo, soluzione per separazione.
        c = 5+b
        laws = rf"({c}+t\,\mathrm{{Hz}})\dot{{x}}={a}x\,\mathrm{{Hz}}"
        expected = {"x": x*((c+t1)/(c+t0))**a}
    elif kind == 4:
        # Due equazioni accoppiate sulle derivate, risolte per somma e differenza.
        variables, initial = r"x,y\colon 1", f"x={x},y={y}"
        laws = rf"\dot{{x}}+\dot{{y}}={a}t\,\mathrm{{Hz}}^2,\dot{{x}}-\dot{{y}}={b}\,\mathrm{{Hz}}"
        area = a*(t0+0.5)
        expected = {"x": x+(area+b)/2, "y": y+(area-b)/2}
    elif kind == 5:
        # Intersezione di due rette che si muovono in versi opposti.
        rate = a+b
        laws = rf"\dot{{x}}={a}\,\mathrm{{Hz}}"
        until = rf"\ \mathbf{{until}}\ x={x+1}-{b}(t\,\mathrm{{Hz}}-({t0}))"
        expected = {"x": x+a/rate, "t": t0+1/rate}
    elif kind == 6:
        # Soglia irraggiungibile nel periodo richiesto.
        laws = rf"\dot{{x}}=-{b}\,\mathrm{{Hz}}"
        until = rf"\ \mathbf{{until}}\ x={x+a}"
        expected = {"x": x-b}
    else:
        # Mancanza di unicità, singolarità o dipendenza non lineare dalle derivate.
        laws = rng.choice((rf"0\dot{{x}}={a}\,\mathrm{{Hz}}", rf"\dot{{x}}^2={a}\,\mathrm{{Hz}}^2",
                           rf"\dot{{x}}=\frac{{{b}\,\mathrm{{Hz}}}}{{x-({x})}}",
                           rf"\dot{{x}}=\dot{{x}}+{b}\,\mathrm{{Hz}}"))
        expected = None
    formula = (rf"\mathbf{{system}}\ \mathbf{{variables}}\ {variables};\ \mathbf{{laws}}\ {laws};\ "
               rf"\mathbf{{initially}}\ {initial};\ \mathbf{{simulate}}\ {t0}\,\mathrm{{s}}\le t\le "
               rf"{t1}\,\mathrm{{s}}\ \mathbf{{accuracy}}\ 10^{{-9}}{until}")
    if expected is not None:
        expected.setdefault("t", t1)
    return formula, expected, kind


def generate_domain(rng, index):
    """Controlla poli e cancellazioni anche con masse e guardie composte."""
    kind = 8 + index % 8
    a = rng.choice((2, 3, 5, 6, 7, 8, 10, 11, 12, 13))
    b, k = rng.randint(1, 8), rng.randint(1, 9)
    scale = rng.randint(800, 1400)
    x, y = rng.randint(-4, 4), rng.randint(-4, 4)
    t0 = rng.randint(-4, 4)
    t1 = t0 + 1
    variables = r"x\colon 1"
    initial = f"x={x}"
    until = ""
    law = rf"\dot{{x}}={b}\,\mathrm{{Hz}}"
    expected = None
    if kind == 8:
        # Argomento multiplo dispari di pi/2. Anche la guardia è indefinita.
        pole = rf"\tan(\frac{{{2*k+1}\pi}}{{2}})"
        if rng.randrange(2):
            law = rf"\dot{{x}}={pole}\,\mathrm{{Hz}}"
        else:
            until = rf"\ \mathbf{{until}}\ {pole}=x"
    elif kind == 9:
        # Denominatori nulli ottenuti per identità diverse.
        divisor = rng.choice((rf"\sin({k}\pi)", rf"(\sqrt{{{a}}})^2-{a}",
                              rf"\sqrt{{{a}}}\cdot\sqrt{{{a}}}-{a}", rf"\cos(\frac{{{2*k+1}\pi}}{{2}})"))
        law = rf"\dot{{x}}=\frac{{{b}\,\mathrm{{Hz}}}}{{{divisor}}}"
    elif kind in (10, 11):
        # La prima colonna di massa è proporzionale alla seconda soltanto nel primo caso.
        variables, initial = r"x,y\colon 1", f"x={x},y={y}"
        c = a if kind == 10 else a + k
        law = (rf"\sqrt{{{a}}}\dot{{x}}+\dot{{y}}={b}\,\mathrm{{Hz}},"
               rf"{c}\dot{{x}}+\sqrt{{{a}}}\dot{{y}}=0")
        if kind == 11:
            expected = {"x": x - b*math.sqrt(a)/k, "y": y + b*c/k, "t": t1}
    elif kind == 12:
        # La composizione logaritmo-esponenziale conserva un ingresso molto piccolo.
        law = rf"\dot{{x}}=\ln(\exp(-{scale}))\,\mathrm{{Hz}}"
        expected = {"x": x-scale, "t": t1}
    elif kind == 13:
        # L'esponenziale resta positivo. Non deve causare un arresto immediato.
        until = rf"\ \mathbf{{until}}\ \exp(-{scale})=0"
        expected = {"x": x+b, "t": t1}
    elif kind == 14:
        # Scalando il residuo per un numero molto piccolo lo zero non si sposta.
        until = (rf"\ \mathbf{{until}}\ \exp(-{scale})(x-({x}))="
                 rf"\frac{{{b}\exp(-{scale})}}{{{2*k+1}}}")
        expected = {"x": x + b/(2*k+1), "t": t0 + 1/(2*k+1)}
    else:
        # Il seno di un multiplo intero di pi resta zero nella radice.
        law = rf"\dot{{x}}=\sqrt{{\sin({k}\pi)}}\,\mathrm{{Hz}}"
        expected = {"x": x, "t": t1}
    formula = (rf"\mathbf{{system}}\ \mathbf{{variables}}\ {variables};\ \mathbf{{laws}}\ {law};\ "
               rf"\mathbf{{initially}}\ {initial};\ \mathbf{{simulate}}\ {t0}\,\mathrm{{s}}\le t\le "
               rf"{t1}\,\mathrm{{s}}\ \mathbf{{accuracy}}\ 10^{{-9}}{until}")
    return formula, expected, kind


def generate_directed(rng, index):
    """Genera condizioni su tempi, masse, domini e competizione fra eventi."""
    kind = 16 + index % 12
    direction = rng.choice((-1, 1))
    t0 = rng.randint(-7, 7)
    duration = direction * rng.randint(1, 3)
    t1 = t0 + duration
    relation = r"\le" if direction > 0 else r"\ge"
    x, y = rng.randint(-8, 8), rng.randint(-8, 8)
    a, b = rng.randint(1, 3), rng.randint(1, 4)
    variables = r"x\colon 1"
    initial = f"x={x}"
    until = ""
    law = rf"\dot{{x}}={a}\,\mathrm{{Hz}}"
    expected = {"x": x + a*duration, "t": t1}
    accuracy = 10
    if kind == 16:
        # Una matrice antisimmetrica genera la rotazione di angolo firmato.
        variables, initial = r"x,y\colon 1", f"x={x},y={y}"
        law = rf"\dot{{x}}={a}y\,\mathrm{{Hz}},\dot{{y}}=-{a}x\,\mathrm{{Hz}}"
        u = a*duration
        expected.update(x=x*math.cos(u)+y*math.sin(u), y=y*math.cos(u)-x*math.sin(u))
    elif kind == 17:
        # La derivata della seconda coordinata rimane zero e parametrizza la massa.
        variables, initial = r"x,y\colon 1", f"x={x},y={y}"
        c = 20 + b
        law = rf"\dot{{y}}=0,({c}+y+t\,\mathrm{{Hz}})\dot{{x}}={a}x\,\mathrm{{Hz}}"
        expected.update(x=x*((c+y+t1)/(c+y+t0))**a, y=y)
    elif kind == 18:
        # La massa 1+x lascia l'integrale del termine noto uguale alla variazione di x+x²/2.
        initial = f"x={abs(x)}"
        law = rf"(1+x)\dot{{x}}=({direction*b}+{a}(t\,\mathrm{{Hz}}-({t0})))\,\mathrm{{Hz}}"
        expected["x"] = math.sqrt((abs(x)+1)**2 + 2*b*abs(duration) + a*duration**2) - 1
    elif kind == 19:
        # Le due combinazioni hanno primitive elementari per entrambi i versi.
        variables, initial = r"x,y\colon 1", f"x={x},y={y}"
        law = rf"\dot{{x}}+\dot{{y}}={a}t\,\mathrm{{Hz}}^2,\dot{{x}}-\dot{{y}}={b}\,\mathrm{{Hz}}"
        area = a*(t1*t1 - t0*t0)/2
        expected.update(x=x+(area+b*duration)/2, y=y+(area-b*duration)/2)
    elif kind == 20:
        # I tre eventi cadono tutti nel primo sedicesimo del percorso.
        times = rng.sample(range(1, 62), 3)
        guards = [f"1000(x-({x}))={times[0]*a*duration}",
                  rf"1000(t\,\mathrm{{Hz}}-({t0}))={times[1]*duration}",
                  f"1000(x-({x}))={times[2]*a*duration}"]
        until = r"\ \mathbf{until}\ " + ",".join(guards)
        u = min(times)*duration/1000
        expected.update(x=x+a*u, t=t0+u)
        expected["event index"] = times.index(min(times)) + 1
    elif kind == 21:
        # Due zeri interni con estremi di segno concorde, o un contatto doppio.
        m = rng.randint(3, 57)
        n = m + rng.randint(0, 3)
        u = rf"1000(t\,\mathrm{{Hz}}-({t0}))"
        until = rf"\ \mathbf{{until}}\ ({u}-({m*duration}))\cdot({u}-({n*duration}))=0"
        expected.update(x=x+a*m*duration/1000, t=t0+m*duration/1000)
    elif kind == 22:
        # Il primo tentativo supera il bordo della radice, la soluzione rimane regolare.
        k = rng.randint(6, 14)
        law = rf"\dot{{x}}=\frac{{{-direction*k}}}{{100}}(1+1000x)\sqrt{{1+1000x}}\,\mathrm{{Hz}}"
        initial, accuracy = "x=0", 11
        expected["x"] = ((1+5*k*abs(duration))**-2-1)/1000
    elif kind == 23:
        # Un evento è già vero al punto iniziale, con un secondo indice a pari merito.
        until = rf"\ \mathbf{{until}}\ x={x+a},x={x},t={t0}\,\mathrm{{s}}"
        expected = {"x": x, "t": t0, "event index": 2}
    elif kind == 24:
        # Nessuna delle superfici può essere raggiunta nel tempo richiesto.
        until = rf"\ \mathbf{{until}}\ x={x-direction*b},x={x+a*duration+direction*b}"
    elif kind == 25:
        # Il dominio della seconda guardia finisce oltre il primo evento.
        until = (rf"\ \mathbf{{until}}\ 100(x-({x}))={direction*a},"
                 rf"\sqrt{{3-({100*direction})(t\,\mathrm{{Hz}}-({t0}))}}=4")
        expected = {"x": x + a*direction/100, "t": t0+direction/100, "event index": 1}
    elif kind == 26:
        # Lo zero iniziale di una guardia non rende definita una seconda guardia.
        until = rf"\ \mathbf{{until}}\ x={x},\frac{{{b}}}{{x-({x})}}=0"
        expected = None
    else:
        # Ogni passo non nullo esce dal dominio della radice.
        law = rf"\dot{{x}}=\sqrt{{{-direction*a}(t\,\mathrm{{Hz}}-({t0}))}}\,\mathrm{{Hz}}"
        expected = None
    formula = (rf"\mathbf{{system}}\ \mathbf{{variables}}\ {variables};\ \mathbf{{laws}}\ {law};\ "
               rf"\mathbf{{initially}}\ {initial};\ \mathbf{{simulate}}\ {t0}\,\mathrm{{s}}{relation} t{relation} "
               rf"{t1}\,\mathrm{{s}}\ \mathbf{{accuracy}}\ 10^{{-{accuracy}}}{until}")
    return formula, expected, kind


def generate_close_events(rng, index):
    """Confronta due distanze dall'origine molto più piccole del passo iniziale."""
    direction = rng.choice((-1, 1))
    velocity = rng.choice((-1, 1)) * rng.randint(1, 9)
    duration = direction * rng.randint(1, 5)
    relation = r"\le" if direction > 0 else r"\ge"
    power = rng.randint(19, 32)
    near = rng.randint(1, 50)
    far = rng.randint(near+1, 80)
    roots = [near, far] if index % 2 else [far, near]
    sign = direction * (1 if velocity > 0 else -1)
    guards = ",".join(rf"x={sign*k}\cdot 10^{{-{power}}}" for k in roots)
    formula = (rf"\mathbf{{system}}\ \mathbf{{variables}}\ x\colon 1;\ "
               rf"\mathbf{{laws}}\ \dot{{x}}={velocity}\,\mathrm{{Hz}};\ "
               rf"\mathbf{{initially}}\ x=0;\ \mathbf{{simulate}}\ 0{relation} t{relation} "
               rf"{duration}\,\mathrm{{s}}\ \mathbf{{accuracy}}\ 10^{{-9}}\ \mathbf{{until}}\ {guards}")
    x = sign * near * 10**(-power)
    return formula, {"x": x, "t": x/velocity, "event index": roots.index(near)+1}, 28


def examine(line, expected, kind):
    """Un rifiuto e una stima sono entrambi esiti senza prova."""
    if not line.startswith("NOT PROVED: "):
        return "unexpected verdict"
    if expected is None:
        if "estimate at t" in line or not any(x in line for x in ("sampled law", "singular", "event")):
            return "invalid field was simulated or refused for an unexpected reason"
        return None
    if "uncertified" not in line or "no global bound" not in line:
        return "missing estimate or status"
    if kind in (5, 14, 20, 21, 23, 25, 28) and "(event detected)" not in line:
        return "missed event"
    if kind in (6, 13, 24) and "(no event detected)" not in line:
        return "unexpected event"
    # La tolleranza assoluta nasconderebbe qualunque errore sugli istanti piccoli.
    allowance = 0 if kind == 28 else 2e-7
    for variable, reference in expected.items():
        field = re.search(rf"\b{variable} = ([0-9.e+-]+)", line)
        if not field or not math.isclose(float(field[1]), reference, rel_tol=2e-7, abs_tol=allowance):
            return f"observed deviation in {variable}, expected {reference}"
    return None


def main():
    """Ripete le voci in un documento, conservando dati e discrepanze."""
    parser = argparse.ArgumentParser()
    parser.add_argument("program", type=Path)
    parser.add_argument("count", type=int)
    parser.add_argument("seed", type=int)
    parser.add_argument("folder", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--domains", action="store_true")
    mode.add_argument("--directed", action="store_true")
    mode.add_argument("--events", action="store_true")
    args = parser.parse_args()
    if args.count < 1:
        parser.error("count must be positive")
    args.folder.mkdir(parents=True, exist_ok=True)
    data = args.folder / "flow.tex"
    certificates = args.folder / "flow.cert"
    rng = random.Random(args.seed)
    generator = generate_domain if args.domains else generate
    if args.directed:
        generator = generate_directed
    if args.events:
        generator = generate_close_events
    cases = [generator(rng, i) for i in range(args.count)]
    data.write_text("\\begin{enumerate}\n" + "".join(
        "\\item $\\displaystyle " + formula + "$\n" for formula, _, _ in cases) + "\\end{enumerate}\n")
    result = subprocess.run([args.program.resolve(), "--physics", "--certificates", certificates, data],
                            capture_output=True, text=True, check=False)
    (args.folder / "verdicts.txt").write_text(result.stdout)
    lines = result.stdout.splitlines()
    if result.returncode != 1 or len(lines) != len(cases) or certificates.stat().st_size:
        raise SystemExit(f"BUG: exit {result.returncode}, {len(lines)} lines, check certificates and {result.stderr[:512]}")
    reasons = collections.Counter()
    with (args.folder / "findings.txt").open("w") as bad:
        for i, ((formula, expected, kind), line) in enumerate(zip(cases, lines), 1):
            reason = examine(re.sub(r"^\s*\d+\. ", "", line), expected, kind)
            if reason:
                reasons[reason.split(",")[0]] += 1
                print(f"{i}. {reason}\n{formula}\n{line}", file=bad)
    print(f"seed {args.seed}: {args.count} cases, {sum(reasons.values())} discrepancies, "
          f"{certificates.stat().st_size} certificate bytes")
    if reasons:
        raise SystemExit(dict(reasons))


if __name__ == "__main__":
    main()
