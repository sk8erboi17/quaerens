r"""Controlli indipendenti sulle simulazioni adattive di Quaerens Physics.

Uso: python3 -I tools/fuzz/fuzz_flow_rk.py PROGRAM COUNT SEED FOLDER [--domains | --directed | --events | --mixed | --orders]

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


def generate_mixed(rng, index):
    """Genera sistemi misti controllati mediante primitive, rotazioni e dati esclusi."""
    kind = 29 + index % 12
    d = rng.choice((-1, 1))
    t0 = rng.randint(-7, 7)
    t1 = t0+d
    relation = r"\le" if d > 0 else r"\ge"
    x, y = rng.randint(-4, 4), rng.randint(-4, 4)
    v, w = rng.randint(-3, 3), rng.randint(-3, 3)
    a, b = rng.randint(1, 4), rng.randint(1, 5)
    dx, dy = r"\dot{x}", r"\dot{y}"
    variables = r"x\colon 1"
    initial = rf"{dx}={v}\,\mathrm{{Hz}},x={x}"
    law = rf"\ddot{{x}}={a}\,\mathrm{{Hz}}^2"
    until = ""
    if kind == 29:
        # La coppia (x,v/a) ruota di un angolo firmato.
        law = rf"\ddot{{x}}=-{a*a}x\,\mathrm{{Hz}}^2"
        c, s = math.cos(a*d), math.sin(a*d)
        expected = {"x": x*c + v*s/a, dx: v*c-a*x*s}
    elif kind == 30:
        # Due primitive del campo affine nel tempo assoluto.
        law = rf"({a}t\,\mathrm{{Hz}}+{b})\,\mathrm{{Hz}}^2=\ddot{{x}}"
        u = a*t0+b
        expected = {"x": x+v*d+u/2+a*d/6, dx: v+u*d+a/2}
    elif kind == 31:
        # Il reciproco della velocità è affine, la sua primitiva logaritmica.
        v = abs(v)+1
        initial = rf"x={x},{dx}={v}\,\mathrm{{Hz}}"
        law = rf"\ddot{{x}}={-d*a}({dx})^2"
        expected = {"x": x+d*math.log(1+a*v)/a, dx: v/(1+a*v)}
    elif kind == 32:
        # Un'accelerazione accoppiata a una derivata di ordine uno.
        variables = rng.choice((r"x,y\colon 1", r"y,x\colon 1"))
        initial += f",y={y}"
        law = (rf"\ddot{{x}}+{dy}\,\mathrm{{Hz}}={a+b}\,\mathrm{{Hz}}^2,"
               rf"\ddot{{x}}-{dy}\,\mathrm{{Hz}}={a-b}\,\mathrm{{Hz}}^2")
        expected = {"x": x+v*d+a/2, dx: v+a*d, "y": y+b*d}
    elif kind == 33:
        # Due accelerazioni si ricavano per somma e differenza.
        variables = rng.choice((r"x,y\colon 1", r"y,x\colon 1"))
        initial += rf",y={y},{dy}={w}\,\mathrm{{Hz}}"
        law = (rf"\ddot{{x}}-\ddot{{y}}={a-b}\,\mathrm{{Hz}}^2,"
               rf"\ddot{{x}}+\ddot{{y}}={a+b}\,\mathrm{{Hz}}^2")
        expected = {"x": x+v*d+a/2, dx: v+a*d, "y": y+w*d+b/2, dy: w+b*d}
    elif kind == 34:
        # Due superfici di velocità, nell'ordine opposto a quello del moto.
        n = rng.randint(3, 11)
        u = d/n
        until = (rf"\ \mathbf{{until}}\ {n}{dx}={n*v+2*a*d}\,\mathrm{{Hz}},"
                 rf"{n*v+a*d}\,\mathrm{{Hz}}={n}{dx}")
        expected = {"x": x+v*u+a*u*u/2, dx: v+a*u, "t": t0+u, "event index": 2}
    elif kind == 35:
        # Integrando la massa affine nella velocità si ottiene un quadrato.
        v = abs(v)
        initial = rf"x={x},{dx}={v}\,\mathrm{{Hz}}"
        law = rf"({b}+{dx}\,\mathrm{{s}})\ddot{{x}}={a*d}\,\mathrm{{Hz}}^2"
        c = b+v
        u = math.sqrt(c*c+2*a)
        expected = {"x": x+d*((u**3-c**3)/(3*a)-b), dx: u-b}
    elif kind == 36:
        # La massa dell'ordine massimo è nulla al punto iniziale.
        law = rf"({dx}\,\mathrm{{s}}-({v}))\ddot{{x}}={a}\,\mathrm{{Hz}}^2"
        expected = None
    elif kind == 37:
        # La velocità deve avere un solo dato iniziale.
        if rng.randrange(2):
            initial = f"x={x}"
        else:
            initial += rf",{dx}={v+w}\,\mathrm{{Hz}}"
        expected = None
    elif kind == 38:
        # Il valore di una derivata di ordine massimo non entra tra gli osservabili.
        until = rf"\ \mathbf{{until}}\ \ddot{{x}}={a}\,\mathrm{{Hz}}^2"
        expected = None
    elif kind == 39:
        # Un evento è già vero prima di integrare.
        until = rf"\ \mathbf{{until}}\ {dx}={v}\,\mathrm{{Hz}}"
        expected = {"x": x, dx: v, "t": t0}
    else:
        # La velocità decade esponenzialmente. I dati iniziali sono in centimetri.
        variables = r"x\colon \mathrm{m}"
        initial = rf"x={100*x}\,\mathrm{{cm}},{dx}={100*v}\,\mathrm{{cm/s}}"
        law = rf"\ddot{{x}}=-{a}{dx}\,\mathrm{{Hz}}"
        c = math.exp(-a*d)
        expected = {"x": x+v*(1-c)/a, dx: v*c}
    if expected is not None:
        expected.setdefault("t", t1)
    formula = (rf"\mathbf{{system}}\ \mathbf{{variables}}\ {variables};\ \mathbf{{laws}}\ {law};\ "
               rf"\mathbf{{initially}}\ {initial};\ \mathbf{{simulate}}\ {t0}\,\mathrm{{s}}{relation} t{relation} "
               rf"{t1}\,\mathrm{{s}}\ \mathbf{{accuracy}}\ 10^{{-10}}{until}")
    return formula, expected, kind


def generate_orders(rng, index):
    """Costruisce polinomi e soluzioni esponenziali di ordine variabile."""
    def symbol(name, j, accent=False):
        if not j:
            return name
        if accent and j in (1, 2):
            return "\\" + "d"*j + "ot{" + name + "}"
        return rf"{name}^{{({j})}}"

    def quantity(v, j):
        if not j:
            return str(v)
        return rf"{v}\,\mathrm{{Hz}}^{{{j}}}"

    def series(name, derivatives, n, u):
        # Per ogni derivata si valuta direttamente il polinomio di Taylor
        # finito. Non si integrano né si campionano le leggi del programma.
        return {symbol(name, j, True): sum(v*u**k/math.factorial(k) for k, v in enumerate(derivatives[j:]))
                for j in range(n)}

    kind = 41 + index % 12
    sign = rng.choice((-1, 1))
    relation = r"\le" if sign > 0 else r"\ge"
    t0 = rng.randint(-7, 7)
    t1 = t0 + sign
    n = rng.randint(3, 7)
    if kind in (43, 48):
        n = 3 + (index // 12) % 30
    elif kind in (44, 45, 47):
        n = 3
    x = [rng.randint(-4, 4) for _ in range(n)]
    a = rng.choice((-3, -2, -1, 1, 2, 3))
    b = rng.randint(1, 5)
    top = symbol("x", n)
    last = symbol("x", n-1)
    variables = r"x\colon 1"
    law = f"{top}={quantity(a, n)}"
    until = ""
    extras = []
    expected = series("x", x+[a], n, sign)
    if kind == 42:
        # La forza affine può comparire a sinistra o a destra.
        law = rf"({a}+{b}(t\,\mathrm{{Hz}}-({t0})))\,\mathrm{{Hz}}^{{{n}}}={top}"
        expected = series("x", x+[a,b], n, sign)
    elif kind == 43:
        # Un esponenziale e tutte le sue derivate soddisfano la legge.
        rate = rng.choice((-1, 1))
        x = [a * rate**j for j in range(n)]
        law = f"{top}={rate**n}x" + rf"\,\mathrm{{Hz}}^{{{n}}}"
        expected = {symbol("x", j, True): v*math.exp(rate*sign) for j, v in enumerate(x)}
    elif kind == 44:
        # Due equazioni accoppiate in derivate di ordine diverso.
        variables = rng.choice((r"x,y\colon 1", r"y,x\colon 1"))
        y = [rng.randint(-4, 4), rng.randint(-3, 3)]
        law = (rf"{top}+y^{{(2)}}\,\mathrm{{Hz}}={quantity(a+b,3)},"
               rf"{top}-\ddot{{y}}\,\mathrm{{Hz}}={quantity(a-b,3)}")
        extras = [f"y={y[0]}", rf"y^{{(1)}}={quantity(y[1],1)}"]
        expected.update(series("y", y+[b], 2, sign))
    elif kind == 45:
        # La massa è variabile ma strettamente positiva lungo tutto il moto.
        mass = rf"({b}+x^2+(x^{{(2)}}\,\mathrm{{s}}^2)^2+(t\,\mathrm{{Hz}})^2)"
        law = rf"{mass}{top}={mass}\cdot({quantity(a,n)})"
    elif kind == 46:
        # L'ultima derivata osservabile è affine e attraversa due soglie.
        q = rng.randint(3, 11)
        u = sign/q
        until = (rf"\ \mathbf{{until}}\ {q}{last}={quantity(q*x[-1]+2*a*sign,n-1)},"
                 rf"{quantity(q*x[-1]+a*sign,n-1)}={q}{last}")
        expected = series("x", x+[a], n, u)
        expected.update(t=t0+u)
        expected["event index"] = 2
    elif kind == 47:
        # Conversione simultanea di posizione e due derivate iniziali.
        variables = r"x\colon \mathrm{m}"
        law = rf"{top}={100*a}\,\mathrm{{cm/s^3}}"
    elif kind == 48:
        # Copertura fino a 32 componenti con arresto sull'istante iniziale.
        until = rf"\ \mathbf{{until}}\ {last}={quantity(x[-1],n-1)}"
        expected = series("x", x, n, 0)
        expected.update(t=t0)
    elif kind == 49:
        extras = [rf"\dot{{x}}={quantity(x[1],1)}"]
        expected = None
    elif kind == 50:
        extras = [f"{top}={quantity(a,n)}"]
        expected = None
    elif kind == 51:
        variables = r"x,y\colon 1"
        law += r",\dot{y}=0"
        extras = ["y=0"]
        until = rf"\ \mathbf{{until}}\ {top}=0"
        expected = None
    elif kind == 52:
        law = f"0{top}={quantity(a,n)}"
        expected = None
    if kind == 47:
        values = [rf"{100*x[0]}\,\mathrm{{cm}}", rf"{100*x[1]}\,\mathrm{{cm/s}}", rf"{100*x[2]}\,\mathrm{{cm/s^2}}"]
    else:
        values = [quantity(v, j) for j, v in enumerate(x)]
    initial = [f"{symbol('x', j, kind != 49 and bool(rng.randrange(2)))}={v}" for j, v in enumerate(values)] + extras
    rng.shuffle(initial)
    if expected is not None:
        expected.setdefault("t", t1)
    formula = (rf"\mathbf{{system}}\ \mathbf{{variables}}\ {variables};\ \mathbf{{laws}}\ {law};\ "
               rf"\mathbf{{initially}}\ {','.join(initial)};\ \mathbf{{simulate}}\ {t0}\,\mathrm{{s}}{relation} t{relation} "
               rf"{t1}\,\mathrm{{s}}\ \mathbf{{accuracy}}\ 10^{{-10}}{until}")
    return formula, expected, kind


def examine(line, expected, kind):
    """Un rifiuto e una stima sono entrambi esiti senza prova."""
    if kind in (37, 38, 49, 50, 51):
        if line.startswith("UNSUPPORTED: ") and ("initial" if kind in (37, 49, 50) else "derivative order") in line:
            return None
        return "unexpected acceptance or refusal of invalid mixed data"
    if not line.startswith("NOT PROVED: "):
        return "unexpected verdict"
    if expected is None:
        if "estimate at t" in line or not any(x in line for x in ("sampled law", "singular", "event")):
            return "invalid field was simulated or refused for an unexpected reason"
        return None
    if "uncertified" not in line or "no global bound" not in line:
        return "missing estimate or status"
    if kind in (5, 14, 20, 21, 23, 25, 28, 34, 39, 46, 48) and "(event detected)" not in line:
        return "missed event"
    if kind in (6, 13, 24) and "(no event detected)" not in line:
        return "unexpected event"
    # La tolleranza assoluta nasconderebbe qualunque errore sugli istanti piccoli.
    allowance = 0 if kind == 28 else 2e-7
    for variable, reference in expected.items():
        field = re.search(rf"(?<!\w){re.escape(variable)} = ([0-9.e+-]+)", line)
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
    mode.add_argument("--mixed", action="store_true")
    mode.add_argument("--orders", action="store_true")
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
    if args.mixed:
        generator = generate_mixed
    if args.orders:
        generator = generate_orders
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
