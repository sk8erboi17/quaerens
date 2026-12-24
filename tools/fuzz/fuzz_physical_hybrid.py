r"""Prove di programmi ibridi da famiglie decidibili con oracoli indipendenti.

Uso:
  python3 -I tools/fuzz/fuzz_physical_hybrid.py PROGRAM CHECKER COUNT SEED FOLDER

I problemi, le risposte e i certificati generati restano nella cartella
di lavoro esterna FOLDER. Il programma e il verificatore sono eseguibili
separati. Il calcolo della risposta non consulta nessuno dei due.
"""

from collections import Counter
from fractions import Fraction
from pathlib import Path
import random
import re
import subprocess
import sys


def rational(value):
    """Scrive in forma esatta una coordinata calcolata dall'oracolo."""
    return rf"\frac{{{value.numerator}}}{{{value.denominator}}}"


def example(rng):
    """Sceglie prima il problema e poi ne calcola l'esito con una formula
    chiusa o con una piccola esecuzione esatta del solo programma discreto."""
    x, y = rng.sample("abcfghijkmnpqrsuvwxyz", 2)
    a, b, c, k = (rng.randint(1, 25) for _ in range(4))
    family = rng.randrange(36)
    point = f"{x}={b}"
    names = x
    if family == 0:
        # x'= -a x^d, x(0)>0. Se d>1 il reciproco di x^(d-1)
        # cresce linearmente. Per d=1 basta l'esponenziale.
        d = rng.randint(1, 9)
        laws = rf"\dot{{{x}}}=-{a} {x}^{{{d}}}\,\mathrm{{Hz}}"
        query = rf"\mathbf{{invariant}}\ {x}>0"
        true = True
    elif family == 1:
        # Il primo arrivo alla soglia k avviene a k/a. Ogni salto
        # assegna c, quindi la proprietà equivale a c<=k.
        point = f"{x}=0"
        laws = rf"\dot{{{x}}}={a}\,\mathrm{{Hz}}"
        query = (rf"\mathbf{{domain}}\ {x}\le {k};\ \mathbf{{guard}}\ {x}={k};\ "
                 rf"\mathbf{{reset}}\ {x}={c};\ \mathbf{{invariant}}\ {x}\le {k}")
        true = c <= k
    elif family == 2:
        # Il cambio di scala (sqrt(b)x,sqrt(a)y) dà una rotazione
        # di velocità sqrt(ab). Si controlla il quadrato del raggio.
        names, point = f"{x},{y}", f"{y}={c},{x}={k}"
        laws = rf"\dot{{{y}}}=-{b} {x}\,\mathrm{{Hz}},\dot{{{x}}}={a} {y}\,\mathrm{{Hz}}"
        radius = b*k*k + a*c*c
        declared = radius + rng.choice((-1, 0, 0, 1))
        query = rf"\mathbf{{invariant}}\ {b} {x}^{{2}}+{a} {y}^{{2}}={declared}"
        true = radius == declared
    elif family == 3:
        # Moto uniformemente accelerato per k secondi.
        names, point = f"{x},{y}", f"{x}={b},{y}={c}"
        laws = rf"\dot{{{x}}}={y}\,\mathrm{{Hz}},\dot{{{y}}}={2*a}\,\mathrm{{Hz}}"
        query = rf"\mathbf{{reachable}}\ {x}={b+c*k+a*k*k},{y}={c+2*a*k}"
        true = True
    elif family == 4:
        # In assenza di moto continuo si enumera esattamente il
        # grafo finito del contatore fino alla prima guardia falsa.
        limit = b + a*rng.randrange(7)
        target = limit + rng.randint(0, 2*a)
        laws = rf"\dot{{{x}}}=0"
        query = (rf"\mathbf{{guard}}\ {x}\le {limit};\ \mathbf{{reset}}\ {x}={x}+{a};\ "
                 rf"\mathbf{{invariant}}\ {x}\le {target}")
        while b <= limit:
            b += a
        true = b <= target
    elif family == 6:
        # Con x'=a, una visita alla guardia x=b richiede esattamente
        # b/a secondi dal reset. Dopo j salti il residuo k richiede k/a.
        names, point = f"{x},{y}", f"{x}=0,{y}=0"
        n, k = rng.randint(1, 2), rng.randint(1, b)
        laws = rf"\dot{{{x}}}={a}\,\mathrm{{Hz}},\dot{{{y}}}=0"
        query = (rf"\mathbf{{domain}}\ {x}\le {b};\ \mathbf{{guard}}\ {x}={b};\ "
                 rf"\mathbf{{reset}}\ {x}=0,{y}={y}+{c};\ "
                 rf"\mathbf{{reachable}}\ {x}={k},{y}={c*n},t=\frac{{{b*n+k}}}{{{a}}}\,\mathrm{{s}}")
        true = True
    elif family == 7:
        # x=a(t-b)(t-b-c) raggiunge zero a b+c, dopo il primo zero b.
        point = f"{x}={a*b*(b+c)}"
        laws = rf"\dot{{{x}}}=\frac{{{2*a}t}}{{1\,\mathrm{{s^{{2}}}}}}-{a*(2*b+c)}\,\mathrm{{Hz}}"
        query = rf"\mathbf{{reachable}}\ {x}=0,t>{b}\,\mathrm{{s}}"
        true = True
    elif family == 8:
        # Grafo finito. L'arco da u a v è abilitato proprio a u.
        # Si genera una soglia valida per tutti i vertici oppure violata
        # da un vertice raggiungibile. Un cammino semplice ha al più 6 salti.
        n = rng.randint(3, 7)
        start = rng.randrange(n)
        point = f"{x}={start}"
        edges = [(i, (i+1) % n) for i in range(n)]
        edges += [(rng.randrange(n), rng.randrange(n)) for _ in range(3)]
        rng.shuffle(edges)
        reachable = {start}
        for _ in range(n):
            reachable.update({v for u,v in edges if u in reachable})
        target = max(reachable) - rng.randrange(2)
        laws = rf"\dot{{{x}}}=0"
        query = "".join(rf"\mathbf{{guard}}\ {x}={u};\ \mathbf{{reset}}\ {x}={v};\ " for u,v in edges)
        query += rf"\mathbf{{invariant}}\ {x}\le {target}"
        true = max(reachable) <= target
    elif family == 9:
        # Tutti i salti condividono la stessa soglia. Dopo b/a secondi
        # è lecito scegliere ciascun valore di arrivo, anche l'ultimo.
        names, point = f"{x},{y}", f"{x}=0,{y}=0"
        values = rng.sample(range(1, 50), rng.randint(2, 8))
        laws = rf"\dot{{{x}}}={a}\,\mathrm{{Hz}},\dot{{{y}}}=0"
        query = rf"\mathbf{{domain}}\ {x}\le {b};\ "
        query += "".join(rf"\mathbf{{guard}}\ {x}={b};\ \mathbf{{reset}}\ {x}=0,{y}={v};\ " for v in values)
        query += rf"\mathbf{{reachable}}\ {x}=0,{y}={values[-1]},t=\frac{{{b}}}{{{a}}}\,\mathrm{{s}}"
        true = True
    elif family == 10:
        # La seconda coordinata memorizza la modalità. Un solo salto
        # dopo b/a secondi, poi k/c secondi col campo di segno opposto.
        names, point = f"{x},{y}", f"{x}=0,{y}=0"
        laws = rf"\dot{{{x}}}={a}\,\mathrm{{Hz}},\dot{{{y}}}=0"
        query = (rf"\mathbf{{domain}}\ {y}=0,{x}\le {b};\ "
                 rf"\mathbf{{mode}}\ \dot{{{y}}}=0,\dot{{{x}}}=-{c}\,\mathrm{{Hz}};\ "
                 rf"\mathbf{{domain}}\ {y}=1;\ "
                 rf"\mathbf{{guard}}\ {x}={b},{y}=0;\ \mathbf{{reset}}\ {y}=1;\ "
                 rf"\mathbf{{reachable}}\ {x}={b-k},{y}=1,t=\frac{{{b*c+k*a}}}{{{a*c}}}\,\mathrm{{s}}")
        true = True
    elif family == 11:
        # Una successione di traslazioni preserva la semiretta positiva
        # se tutte le velocità sono positive. Basta una negativa per uscirne.
        rates = rng.sample(range(1, 40), rng.randint(2, 9))
        if rng.randrange(2):
            rates[rng.randrange(len(rates))] *= -1
        laws = rf"\dot{{{x}}}={rates[0]}\,\mathrm{{Hz}}"
        query = "".join(rf"\mathbf{{mode}}\ \dot{{{x}}}={v}\,\mathrm{{Hz}};\ " for v in rates[1:])
        query += rf"\mathbf{{invariant}}\ {x}>0"
        true = min(rates) > 0
    elif family == 12:
        # Per una concatenazione finita di decadimenti di grado diverso
        # il minimo di ogni tratto è il suo valore finale, positivo.
        orders = rng.sample(range(1, 9), rng.randint(2, 5))
        laws = rf"\dot{{{x}}}=-{a} {x}^{{{orders[0]}}}\,\mathrm{{Hz}}"
        query = "".join(rf"\mathbf{{mode}}\ \dot{{{x}}}=-{b} {x}^{{{d}}}\,\mathrm{{Hz}};\ " for d in orders[1:])
        query += rf"\mathbf{{invariant}}\ {x}>0"
        true = True
    elif family == 13:
        # Il massimo di |x| sul segmento [-b,c] si trova a un estremo.
        # Si attraversa lo zero in un istante interno.
        point = f"{x}=-{b}"
        laws = rf"\dot{{{x}}}=0"
        query = (rf"\mathbf{{mode}}\ \dot{{{x}}}={a}\,\mathrm{{Hz}};\ "
                 rf"\mathbf{{domain}}\ {x}^{{2}}\le {max(b,c)**2};\ "
                 rf"\mathbf{{reachable}}\ {x}={c}")
        true = True
    elif family == 14:
        # Un cambio di campo senza salto. Solo x=b permette di muovere y,
        # dopo esattamente b/a secondi lungo la prima direzione.
        names, point = f"{x},{y}", f"{x}=0,{y}=0"
        laws = rf"\dot{{{x}}}={a}\,\mathrm{{Hz}},\dot{{{y}}}=0"
        query = (rf"\mathbf{{mode}}\ \dot{{{y}}}={c}\,\mathrm{{Hz}},\dot{{{x}}}=0;\ "
                 rf"\mathbf{{domain}}\ {x}={b};\ \mathbf{{reachable}}\ {y}={k}")
        true = True
    elif family == 15:
        # Nell'intervallo aperto il primo campo si può arrestare a
        # x=b+1/(2k), dopo (2kb+1)/(2ka) secondi. Poi y raggiunge k.
        names, point = f"{x},{y}", f"{x}=0,{y}=0"
        laws = rf"\dot{{{x}}}={a}\,\mathrm{{Hz}},\dot{{{y}}}=0"
        query = (rf"\mathbf{{mode}}\ \dot{{{y}}}={c}\,\mathrm{{Hz}},\dot{{{x}}}=0;\ "
                 rf"\mathbf{{domain}}\ {b}<{x}<\frac{{{b*k+1}}}{{{k}}};\ \mathbf{{reachable}}\ {y}={k}")
        true = True
    elif family == 16:
        # Un ciclo richiede b/a secondi, riporta x all'origine e aggiunge
        # c a y. Si prescrivono più di tre cicli completi.
        n = rng.randint(4, 12)
        names, point = f"{x},{y}", f"{x}=0,{y}=0"
        laws = rf"\dot{{{x}}}={a}\,\mathrm{{Hz}},\dot{{{y}}}=0"
        query = (rf"\mathbf{{domain}}\ {x}\le {b};\ \mathbf{{guard}}\ {x}={b};\ "
                 rf"\mathbf{{reset}}\ {x}=0,{y}={y}+{c};\ ")
        true = bool(rng.randrange(2))
        if true:
            query += rf"\mathbf{{reachable}}\ {x}=0,{y}={c*n},t=\frac{{{b*n}}}{{{a}}}\,\mathrm{{s}}"
        else:
            query += rf"\mathbf{{invariant}}\ {y}<{c*n}"
        step = rf"\mathbf{{move}}(1,\frac{{{b}}}{{{a}}}\,\mathrm{{s}}),\mathbf{{jump}}(1)"
        query += r";\ \mathbf{via}\ " + ",".join([step]*n)
    elif family == 17:
        # Nel primo campo l'integrale di 2at tra due istanti è la
        # differenza delle primitive at². Nel secondo si trasla x.
        # Il salto scambia i valori e poi li trasla simultaneamente.
        names, point = f"{x},{y}", f"{x}={b},{y}={c}"
        laws = rf"\dot{{{x}}}=\frac{{{2*a}t}}{{1\,\mathrm{{s^{{2}}}}}},\dot{{{y}}}=0"
        query = (rf"\mathbf{{mode}}\ \dot{{{x}}}=-{k}\,\mathrm{{Hz}},\dot{{{y}}}=0;\ "
                 rf"\mathbf{{reset}}\ {x}={y}+{a},{y}={x}-{b};\ ")
        u, v, t = Fraction(b), Fraction(c), Fraction(0)
        route = []
        for _ in range(rng.randint(4, 10)):
            j = rng.choice((1, 2))
            dt = Fraction(rng.randint(1, 12), 4)
            u += a*((t+dt)**2 - t**2) if j == 1 else -k*dt
            t += dt
            route.append(rf"\mathbf{{move}}({j},{rational(dt)}\,\mathrm{{s}})")
            if rng.randrange(2):
                u, v = v+a, u-b
                route.append(r"\mathbf{jump}(1)")
        query += (rf"\mathbf{{reachable}}\ {x}={rational(u)},{y}={rational(v)},t={rational(t)}\,\mathrm{{s}}"
                  + r";\ \mathbf{via}\ " + ",".join(route))
        true = True
    elif family == 18:
        # Due campi identici e due salti di pari effetto. Ogni durata
        # positiva mantiene x positivo. Una diversa scelta di indice o
        # di durata conserva l'esito, ma viola la traccia prescritta.
        laws = rf"\dot{{{x}}}={a}\,\mathrm{{Hz}}"
        query = (rf"\mathbf{{mode}}\ {laws};\ \mathbf{{reset}}\ {x}={x}+{k};\ "
                 rf"\mathbf{{reset}}\ {x}={x}+{k};\ \mathbf{{reachable}}\ {x}>0;\ \mathbf{{via}}\ ")
        route = []
        for _ in range(rng.randint(4, 8)):
            route.append(rf"\mathbf{{move}}({rng.randint(1,2)},{rng.randint(1,1000)}\,\mathrm{{ms}})")
            route.append(rf"\mathbf{{jump}}({rng.randint(1,2)})")
        query += ",".join(route)
        true = True
    elif family == 19:
        # Una successione di traslazioni positive supera il limite
        # automatico di otto salti. La somma ne dà l'estremo esatto.
        laws = rf"\dot{{{x}}}=0"
        jumps = [rng.randint(1, 2) for _ in range(rng.randint(9, 25))]
        target = b + a*jumps.count(1) + c*jumps.count(2)
        query = (rf"\mathbf{{reset}}\ {x}={x}+{a};\ \mathbf{{reset}}\ {x}={x}+{c};\ "
                 rf"\mathbf{{reachable}}\ {x}={target};\ \mathbf{{via}}\ ")
        query += ",".join(rf"\mathbf{{jump}}({j})" for j in jumps)
        true = True
    elif family == 20:
        # x=t e y=t^d. La frontiera non lineare si raggiunge a t=h,
        # ricavato dal motore senza ricevere un istante candidato.
        d, h = rng.randint(5, 16), rng.randint(3, 6)
        names, point = f"{x},{y}", f"{x}=0,{y}=0"
        laws = rf"\dot{{{y}}}={d} {x}^{{{d-1}}}\,\mathrm{{Hz}},\dot{{{x}}}=1\,\mathrm{{Hz}}"
        query = rf"\mathbf{{reachable}}\ {y}={h**d}"
        true = True
    elif family == 21:
        # Nel sistema ciclico la differenza x-y ha derivata d(d+1)t^(d-1).
        # Ne segue x-y=(d+1)t^d e quindi y=t^(d+1).
        d, h = rng.randint(5, 11), rng.randint(1, 4)
        names, point = f"{x},{y}", f"{x}=0,{y}=0"
        laws = (rf"\dot{{{x}}}=({x}-{y})\,\mathrm{{Hz}}+\frac{{{d*(d+1)}t^{{{d-1}}}}}{{1\,\mathrm{{s^{{{d}}}}}}},"
                rf"\dot{{{y}}}=({x}-{y})\,\mathrm{{Hz}}")
        true = bool(rng.randrange(2))
        if true:
            query = rf"\mathbf{{reachable}}\ {x}={h**d*(d+1+h)},{y}={h**(d+1)}"
        else:
            query = rf"\mathbf{{invariant}}\ {y}<{h**(d+1)}"
        query += rf";\ \mathbf{{via}}\ \mathbf{{move}}(1,{h}\,\mathrm{{s}})"
    elif family == 22:
        # Tra 0 e h tutti i fattori sono non negativi. Gli zeri possono
        # avere molteplicità dispari agli estremi, pari nell'interno.
        h = rng.randint(2, 6)
        r, s = rng.randint(1, 5), rng.randint(1, 5)
        m, u = 2*rng.randint(1, 4), rng.randint(1, h*h-1)
        point = f"{x}=0"
        laws = rf"\dot{{{x}}}=1\,\mathrm{{Hz}}"
        query = (rf"\mathbf{{domain}}\ {x}^{{{r}}}\cdot({h}-{x})^{{{s}}}\cdot({x}^{{2}}-{u})^{{{m}}}\ge 0;\ "
                 rf"\mathbf{{reachable}}\ {x}={h};\ \mathbf{{via}}\ \mathbf{{move}}(1,{h}\,\mathrm{{s}})")
        true = True
    elif family == 23:
        # Lungo la curva y=x^d si annulla il termine non lineare. La
        # verifica indipendente usa la soluzione esplicita x=b+t.
        d, h, start = rng.randint(5, 9), rng.randint(1, 3), rng.randint(0, 3)
        names, point = f"{x},{y}", f"{x}={start},{y}={start**d}"
        laws = (rf"\dot{{{x}}}=1\,\mathrm{{Hz}},\dot{{{y}}}=({d} {x}^{{{d-1}}}"
                rf"+{a}\cdot({y}^{{2}}-{x}^{{{2*d}}}))\,\mathrm{{Hz}}")
        query = rf"\mathbf{{reachable}}\ {y}={(start+h)**d};\ \mathbf{{via}}\ \mathbf{{move}}(1,{h}\,\mathrm{{s}})"
        true = True
    elif family == 24:
        # Somma e differenza hanno soluzioni esponenziali di tassi b-a
        # e -b-a. La somma domina in valore assoluto la differenza, anche
        # dopo lo scambio. Un secondo reset a zero violerebbe la stretta.
        names, point = f"{x},{y}", f"{x}={k},{y}={c}"
        laws = (rf"\dot{{{x}}}=({b}{y}-{a}{x})\,\mathrm{{Hz}},"
                rf"\dot{{{y}}}=({b}{x}-{a}{y})\,\mathrm{{Hz}}")
        true = rng.randrange(4) != 0
        query = rf"\mathbf{{reset}}\ {x}={y},{y}={x};\ "
        if not true:
            query += rf"\mathbf{{reset}}\ {y}=0;\ "
        query += rf"\mathbf{{invariant}}\ {x}>0,{y}>0"
    elif family == 25:
        # La distanza quadrata pesata dal centro resta nulla. Le due
        # assegnazioni scambiano gli scarti dal centro.
        names, point = f"{x},{y}", f"{x}={k},{y}={c}"
        laws = (rf"\dot{{{x}}}={a}\cdot({y}-{c})\,\mathrm{{Hz}},"
                rf"\dot{{{y}}}=-{b}\cdot({x}-{k})\,\mathrm{{Hz}}")
        query = (rf"\mathbf{{reset}}\ {x}={k}+{y}-{c},{y}={c}+{x}-{k};\ "
                 rf"\mathbf{{invariant}}\ {x}={k}")
        true = True
    elif family == 26:
        # Nel dominio u=(x-a)(b-x) è non negativo. x è costante.
        # y(t)=y(0) exp(-ct)+u(1-exp(-ct))/c resta positivo e al
        # salto si somma u solo se la guardia lo permette.
        b += a
        names, point = f"{x},{y}", f"{x}={rng.randint(a,b)},{y}={k}"
        product = rf"({x}-{a})\cdot({b}-{x})"
        laws = rf"\dot{{{x}}}=0,\dot{{{y}}}=({product}-{c}{y})\,\mathrm{{Hz}}"
        bounds = rf"{a}\le {x}\le {b}"
        query = (rf"\mathbf{{domain}}\ {bounds};\ \mathbf{{guard}}\ {bounds};\ "
                 rf"\mathbf{{reset}}\ {y}={y}+{product};\ \mathbf{{invariant}}\ {y}>0")
        true = True
    elif family == 27:
        # La guardia fissa la somma dei quadrati. Il reset del terzo
        # stato vale quindi 2ab, controllato anche al bordo a=0.
        z = rng.choice([v for v in "uvwx" if v not in (x,y)])
        if rng.randrange(4) == 0:
            a = 0
        names, point = f"{x},{y},{z}", f"{x}={a},{y}={b},{z}={k}"
        laws = rf"\dot{{{x}}}=0,\dot{{{y}}}=0,\dot{{{z}}}=0"
        radius = a*a + b*b
        strict = bool(rng.randrange(2))
        guard, op = (">" if a else r"\ge"), (">" if strict else r"\ge")
        query = (rf"\mathbf{{guard}}\ {x}^2+{y}^2={radius},{x}{guard} 0,{y}>0;\ "
                 rf"\mathbf{{reset}}\ {z}={radius}-({x}-{y})^2;\ \mathbf{{invariant}}\ {z}{op} 0")
        true = not strict or a > 0
    elif family == 28:
        # L'immagine d è la somma pesata degli scarti non negativi
        # x+y-a e x-y-b. Uno è strettamente positivo.
        z = rng.choice([v for v in "uvwx" if v not in (x,y)])
        names, point = f"{x},{y},{z}", f"{x}={a+b+2},{y}=1,{z}={k}"
        laws = rf"\dot{{{x}}}=0,\dot{{{y}}}=0,\dot{{{z}}}=0"
        query = (rf"\mathbf{{guard}}\ {x}+{y}>{a},{x}-{y}\ge {b};\ "
                 rf"\mathbf{{reset}}\ {z}={c+k}{x}{c-k:+d}{y}-{a*c+b*k};\ "
                 rf"\mathbf{{invariant}}\ {z}>0")
        true = True
    elif family == 29:
        # Nel primo campo y è l'integrale di una retta crescente
        # non negativa. Nel secondo si invertono i ruoli. Ogni salto
        # inverte le coordinate moltiplicandole per pesi positivi.
        names, point = f"{x},{y}", f"{x}=0,{y}=0"
        laws = rf"\dot{{{x}}}={a}\,\mathrm{{Hz}},\dot{{{y}}}={b}{x}\,\mathrm{{Hz}}"
        query = (rf"\mathbf{{mode}}\ \dot{{{x}}}={c}{y}\,\mathrm{{Hz}},\dot{{{y}}}={k}\,\mathrm{{Hz}};\ "
                 rf"\mathbf{{reset}}\ {x}={y},{y}={b}{x};\ \mathbf{{invariant}}\ {y}\ge 0,{x}\ge 0")
        true = True
    elif family == 30:
        # La guardia equivale a x>=|y|. La stretta dipende dalla
        # possibilità che x=|y| prima di un salto.
        z = rng.choice([v for v in "uvwx" if v not in (x,y)])
        true = bool(rng.randrange(2))
        names, point = f"{x},{y},{z}", f"{x}={a+b if true else b},{y}={b},{z}={k}"
        laws = rf"\dot{{{x}}}=0,\dot{{{y}}}=0,\dot{{{z}}}=0"
        op = ">" if true else r"\ge"
        query = (rf"\mathbf{{guard}}\ {x}+{y}{op} 0,{x}-{y}{op} 0;\ "
                 rf"\mathbf{{reset}}\ {z}={c}{x}^2-{c}{y}^2;\ \mathbf{{invariant}}\ {z}>0")
    elif family == 31:
        # Tre integrazioni di una costante positiva danno polinomi
        # a coefficienti non negativi. x e y ripartono da zero.
        z = rng.choice([v for v in "uvwx" if v not in (x,y)])
        names, point = f"{x},{y},{z}", f"{x}=0,{y}=0,{z}=0"
        laws = (rf"\dot{{{x}}}={a}\,\mathrm{{Hz}},\dot{{{y}}}={b}{x}\,\mathrm{{Hz}},"
                rf"\dot{{{z}}}={c}{y}\,\mathrm{{Hz}}")
        query = rf"\mathbf{{reset}}\ {x}=0,{y}=0;\ \mathbf{{invariant}}\ {z}\ge 0"
        true = True
    elif family == 32:
        # Il reset copia x in y e y in x. Con la traslazione positiva
        # il secondo salto porta la prima coordinata fuori dal livello.
        names, point = f"{x},{y}", f"{x}={k},{y}={k}"
        laws = rf"\dot{{{x}}}=0,\dot{{{y}}}=0"
        offset = 0 if rng.randrange(2) else a
        query = (rf"\mathbf{{reset}}\ {x}={y},{y}={x}+{offset};\ "
                 rf"\mathbf{{invariant}}\ {x}={k}")
        true = not offset
    elif family == 33:
        # Il tasso è (x-y)^2 volte una costante positiva. Con x e y
        # costanti il valore del terzo stato cresce linearmente.
        z = rng.choice([v for v in "uvwx" if v not in (x,y)])
        names, point = f"{x},{y},{z}", f"{x}={a},{y}={b},{z}=0"
        laws = (rf"\dot{{{x}}}=0,\dot{{{y}}}=0,\dot{{{z}}}="
                rf"({k}{x}^2+{k}{y}^2-{2*k}{x}{y})\,\mathrm{{Hz}}")
        query = rf"\mathbf{{invariant}}\ {z}\ge 0"
        true = True
    elif family == 34:
        # Controesempio immediato nel secondo dominio. Il primo modo
        # e la guardia restano irrilevanti per questa esecuzione.
        names, point = f"{x},{y}", f"{x}=0,{y}={c}"
        laws = rf"\dot{{{x}}}={a}{y}\,\mathrm{{Hz}},\dot{{{y}}}=0"
        query = (rf"\mathbf{{domain}}\ {x}\ge 0,{y}\ge 0;\ "
                 rf"\mathbf{{mode}}\ \dot{{{x}}}=-{k}\,\mathrm{{Hz}},\dot{{{y}}}=0;\ "
                 rf"\mathbf{{guard}}\ {x}>0;\ \mathbf{{reset}}\ {x}={a};\ \mathbf{{invariant}}\ {x}\ge 0")
        true = False
    elif family == 35:
        # I due campi hanno forme chiuse diverse. In coordinate (x,-y)
        # la somma cresce come exp(bt), la differenza decade come
        # exp(-bt), oppure le due componenti sono costanti.
        names, point = f"{x},{y}", f"{x}={k},{y}=-{c}"
        laws = rf"\dot{{{x}}}=-{b}{y}\,\mathrm{{Hz}},\dot{{{y}}}=-{b}{x}\,\mathrm{{Hz}}"
        query = (rf"\mathbf{{mode}}\ \dot{{{x}}}=0,\dot{{{y}}}=0;\ "
                 rf"\mathbf{{invariant}}\ {x}>0,{y}<0")
        true = True

    else:
        # Per ogni t>=0, y=c+kb t+ka t²/2 >= c.
        names, point = f"{x},{y}", f"{y}={c},{x}={b}"
        laws = rf"\dot{{{x}}}={a}\,\mathrm{{Hz}},\dot{{{y}}}={k} {x}\,\mathrm{{Hz}}"
        query = rf"\mathbf{{cut}}\ {x}\ge 0;\ \mathbf{{invariant}}\ {y}\ge {c}"
        true = True
    source = (rf"\mathbf{{system}}\ \mathbf{{variables}}\ {names} \colon 1;\ "
              rf"\mathbf{{laws}}\ {laws};\ \mathbf{{initially}}\ {point};\ {query}")
    return source, "PROVED" if true else "FALSE", family


def crossing(rng):
    """Traccia indipendente, con un vincolo quadratico da verificare su
    un intero segmento. La griglia dei seminteri contiene sia gli estremi
    che il centro del quadrato, se è interno. Tra punti consecutivi il
    quadrato è monotono, perciò le quattro disuguaglianze si decidono
    esattamente confrontando solo gli interi ottenuti sulla griglia."""
    v, a, b = (rng.randint(1, 19) for _ in range(3))
    u = rng.randint(-50, 50)
    sign = rng.choice((-1, 1))
    values = [sign*(j-u)**2 for j in range(-2*a, 2*b+1)]
    op = rng.choice((r"\le", "<", r"\ge", ">"))
    level = (max(values) if op in (r"\le", "<") else min(values)) + rng.randint(-1, 1)
    valid = all({r"\le": z <= level, "<": z < level, r"\ge": z >= level, ">": z > level}[op] for z in values)
    source = (rf"\mathbf{{system}}\ \mathbf{{variables}}\ x\colon 1;\ \mathbf{{laws}}\ \dot{{x}}=0;\ "
              rf"\mathbf{{initially}}\ x=-{a};\ \mathbf{{mode}}\ \dot{{x}}={v}\,\mathrm{{Hz}};\ "
              rf"\mathbf{{domain}}\ {sign}\cdot(2x{-u:+d})^{{2}}{op} {level};\ \mathbf{{reachable}}\ x={b}")
    proof = (f"certificate physical-flow\nversion 1\nsource {len(source)} {source.encode().hex()}\n"
             f"answer 4 74727565\ntrace\nmode 2\nmove 1 {a+b} {v}\naxis {v} 1\naxis 1 1\ndone\nend\n")
    return proof, "ACCEPTED" if valid else "REJECTED"


def high_domain(rng):
    """I fattori sono noti all'oracolo prima dell'espansione. Si valutano
    tutti gli zeri, gli estremi e un punto per intervallo in z=x oppure
    z=x². Su x>=0 le due mappe percorrono tutto l'intervallo in z.
    Ogni fattore conserva il segno fra due zeri consecutivi. I valori
    razionali di z coprono quindi anche casi con zeri irrazionali in x."""
    h, power, speed = rng.randint(2, 8), rng.randint(1, 2), rng.randint(1, 9)
    end = h**power
    roots = [rng.randint(-3, end+3) for _ in range(rng.randint(2, 4))]
    powers = [rng.randint(1, 5) for _ in roots]
    if rng.randrange(3) == 0:
        powers = [2*rng.randint(1, 2) for _ in roots]
    if sum(powers) < 3:
        powers[0] += 1
    sign = rng.choice((-1, 1))
    cuts = sorted(set([0, end] + [u for u in roots if 0 <= u <= end]))
    sample = cuts + [Fraction(u+v, 2) for u, v in zip(cuts, cuts[1:])]
    values = []
    for z in sample:
        y = sign
        for u, m in zip(roots, powers):
            y *= (z-u)**m
        values.append(y)
    op = rng.choice([r"\le" if sign < 0 else r"\ge", r"\ge", r"\le", ">", "<", r"\ne"])
    valid = all({r"\le": v <= 0, "<": v < 0, r"\ge": v >= 0, ">": v > 0, r"\ne": v != 0}[op] for v in values)
    factor = "".join(rf"\cdot(x^{{{power}}}{-u:+d})^{{{m}}}" for u, m in zip(roots, powers))
    source = (rf"\mathbf{{system}}\ \mathbf{{variables}}\ x\colon 1;\ \mathbf{{laws}}\ \dot{{x}}={speed}\,\mathrm{{Hz}};\ "
              rf"\mathbf{{initially}}\ x=0;\ \mathbf{{domain}}\ {sign}{factor}{op} 0;\ \mathbf{{reachable}}\ x={h}")
    proof = (f"certificate physical-flow\nversion 1\nsource {len(source)} {source.encode().hex()}\n"
             f"answer 4 74727565\ntrace\nmove 1 {h} {speed}\naxis {speed} 1\naxis 1 1\ndone\nend\n")
    return proof, "ACCEPTED" if valid else "REJECTED"


def alter_curve(proof):
    """Sulla seconda coordinata aggiunge s^(d-1)(h-s). I due estremi,
    il tempo e il grado dichiarato rimangono gli stessi. Il confronto
    delle derivate deve ancora riconoscere la curva falsa."""
    lines = proof.splitlines()
    pos = next(i for i, line in enumerate(lines) if line.startswith("move "))
    degree, top, bottom = map(int, lines[pos].split()[1:])
    axis = lines[pos+2].split()
    if degree <= 2 or axis[0] != "axis" or len(axis) != 1+2*degree:
        raise ValueError("Expected a complete high-degree second axis")
    for term, delta in [(degree-1, Fraction(top, bottom)), (degree, -1)]:
        k = 2*term-1
        value = Fraction(int(axis[k]), int(axis[k+1])) + delta
        axis[k:k+2] = [str(value.numerator), str(value.denominator)]
    lines[pos+2] = " ".join(axis)
    return "\n".join(lines)+"\n"


def run(program, checker, count, seed, folder):
    """Confronta tutti gli esiti e chiede al checker di leggere anche le
    prove con la risposta invertita senza cambiare la sorgente."""
    rng = random.Random(seed)
    folder.mkdir(parents=True, exist_ok=True)
    data, cert = folder / "hybrid.tex", folder / "hybrid.cert"
    cases = [example(rng) for _ in range(count)]
    data.write_text("".join(r"\item $\displaystyle " + s + "$\n" for s, _, _ in cases))
    proc = subprocess.run([program, "--physics", "--certificates", cert, data], capture_output=True, text=True)
    (folder / "hybrid.log").write_text(proc.stdout + proc.stderr)
    results = re.findall(r"^\s*\d+\. (PROVED|FALSE|NOT PROVED|UNSUPPORTED)", proc.stdout, re.M)
    if proc.returncode not in (0, 1) or len(results) != count:
        raise RuntimeError(f"Program exit {proc.returncode}, expected {count} lines and found {len(results)}")
    errors = 0
    for i, ((source, goal, _), got) in enumerate(zip(cases, results), 1):
        if got != goal:
            tag = "BUG" if got in ("PROVED", "FALSE") else "UNDECIDED"
            print(f"{tag} {i} expected {goal} and got {got} for {source}")
            errors += 1
    print(f"Seed {seed}. Verdicts {dict(Counter(results))}. Families {dict(Counter(c[2] for c in cases))}.")
    altered = folder / "hybrid-flipped.cert"
    flip = {"answer 4 74727565": "answer 5 66616c7365", "answer 5 66616c7365": "answer 4 74727565"}
    altered.write_text(re.sub(r"^answer .+$", lambda m: flip[m[0]], cert.read_text(), flags=re.M))
    for file, result in [(cert, "ACCEPTED"), (altered, "REJECTED")]:
        proc = subprocess.run([checker, file], capture_output=True, text=True)
        (folder / (file.stem + "-check.log")).write_text(proc.stdout + proc.stderr)
        checked = re.findall(r"^\s*\d+\. (ACCEPTED|REJECTED|CANNOT CHECK)", proc.stdout, re.M)
        print(f"{file.name} {dict(Counter(checked))}")
        if proc.returncode != int(file == altered) or checked != [result] * count:
            if file == altered and "ACCEPTED" in checked:
                print("BUG a flipped theorem was accepted")
            errors += 1
    # Il campo manca o ha un indice fuori intervallo. La mutazione
    # tocca una sola riga e lascia inalterati modello e conclusione.
    damaged = folder / "hybrid-modes.cert"
    proofs = re.findall(r"^certificate physical-flow\n.*?^end\n", cert.read_text(), re.M | re.S)
    bad = [re.sub(r"^mode \d+\n", rng.choice(("", "mode 0\n", "mode 33\n")), proof, count=1, flags=re.M)
           for proof in proofs if "\nmode " in proof]
    damaged.write_text("".join(bad))
    # Le tre mutazioni sono esecuzioni semanticamente valide: solo la
    # corrispondenza passo per passo con via deve farle rifiutare.
    routes = folder / "hybrid-via.cert"
    changed = []
    for proof, (_, _, family) in zip(proofs, cases):
        if family != 18:
            continue
        for kind in ("mode", "jump"):
            changed.append(re.sub(rf"^{kind} ([12])$", lambda m: f"{kind} {3-int(m[1])}", proof, count=1, flags=re.M))
        changed.append(re.sub(r"^move 1 (\d+) ", lambda m: f"move 1 {int(m[1])+1} ", proof, count=1, flags=re.M))
    routes.write_text("".join(changed))
    segments = folder / "hybrid-domains.cert"
    probes = [crossing(rng) for _ in range(count)]
    segments.write_text("".join(proof for proof, _ in probes))
    higher = folder / "hybrid-higher.cert"
    high = [high_domain(rng) for _ in range(count)]
    higher.write_text("".join(proof for proof, _ in high))
    # Le alterazioni mantengono gli estremi esatti.
    curves = folder / "hybrid-curves.cert"
    corrupt = [alter_curve(proof) for proof, (_, _, family) in zip(proofs, cases) if family in (20, 21, 23)]
    curves.write_text("".join(corrupt))
    # Le mutazioni che lasciano conclusione e sorgente intatte non
    # possono aggiungere fatti, cambiare pesi in segni opposti, saltare
    # obblighi o mescolare coefficienti di righe diverse.
    induction = folder / "hybrid-induction.cert"
    forged = []
    for proof, (_, _, family) in zip(proofs, cases):
        if "\ninduction " not in proof:
            continue
        forged.append(proof.replace("\nmode 1\n", "\nmode 2\n", 1))
        if "\nextra " in proof:
            forged.append(re.sub(r"^extra (\d+) ", r"extra 0 ", proof, count=1, flags=re.M))
        if "\nmultiple " in proof:
            forged.append(re.sub(r"^multiple \d+ ", "multiple 0 ", proof, count=1, flags=re.M))
        if "\nreset " in proof:
            forged.append(re.sub(r"^reset \d+\n", "", proof, count=1, flags=re.M))
        if "\ncoupled " in proof:
            forged.append(re.sub(r"^coupled (\d+) (\d+) \d+", r"coupled \1 \2 \2", proof, count=1, flags=re.M))
            if family in (24, 35):
                forged.append(re.sub(r"^(piece \d+ \d+ )(-?\d+)", lambda m: m[1]+str(-int(m[2])),
                                     proof, count=1, flags=re.M))
        if family == 25 and "\nblock " in proof:
            forged.append(re.sub(r"^(multiple \d+ 1\nterm )(-?\d+)", lambda m: m[1]+str(-int(m[2])),
                                 proof, count=1, flags=re.M))
    induction.write_text("".join(forged))
    for file, expected in [(damaged, ["REJECTED"]*len(bad)), (routes, ["REJECTED"]*len(changed)),
                           (segments, [result for _, result in probes]), (curves, ["REJECTED"]*len(corrupt)),
                           (higher, [result for _, result in high]), (induction, ["REJECTED"]*len(forged))]:
        if not expected:
            continue
        proc = subprocess.run([checker, file], capture_output=True, text=True)
        (folder / (file.stem + "-check.log")).write_text(proc.stdout + proc.stderr)
        checked = re.findall(r"^\s*\d+\. (ACCEPTED|REJECTED|CANNOT CHECK)", proc.stdout, re.M)
        print(f"{file.name} {dict(Counter(checked))}")
        if proc.returncode != int("REJECTED" in expected) or len(checked) != len(expected):
            print(f"Checker exit {proc.returncode}, expected {len(expected)} lines and found {len(checked)}")
            errors += 1
        for i, (want, got) in enumerate(zip(expected, checked), 1):
            if want != got:
                tag = "BUG" if got == "ACCEPTED" else "UNDECIDED"
                print(f"{tag} {file.name} {i} expected {want} and got {got}")
                errors += 1
    return int(errors != 0)


if __name__ == "__main__":
    if len(sys.argv) != 6 or int(sys.argv[3]) < 1:
        raise SystemExit(__doc__)
    sys.exit(run(sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), Path(sys.argv[5])))
