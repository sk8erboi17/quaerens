r"""Confronta le traiettorie P15b con soluzioni analitiche indipendenti.

Uso: python3 -I tools/fuzz/fuzz_flow_observations.py ENGINE CHECKER COUNT SEED OUT

COUNT conta le reti, ciascuna con simulazione, arresto su evento e
inclusione con certificato. Le formule chiuse delle singole famiglie
provengono dalle leggi dei componenti del catalogo. Non si integrano
equazioni e non si usa il risultato del programma per scegliere i dati.
I decimali a 90 cifre servono al confronto sperimentale, mai alla prova.
"""

import argparse
from collections import Counter
from decimal import Decimal as D, getcontext
from pathlib import Path
import random
import re
import subprocess


getcontext().prec = 90
NUMBER = r"[-+]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:e[+-]?[0-9]+)?"
TOLERANCE = D("0.0000001")
FAMILIES = ("RC", "coupled-heat", "tank", "spring", "RL", "rotation", "force", "Joule")

# Il moltiplicatore porta una misura SI nella scrittura d'ingresso.
UNITS = {
    "V": ("mV", 1000), "A": ("mA", 1000), "F": ("mF", 1000), "H": ("mH", 1000),
    r"\Omega": (r"m\Omega", 1000), "Pa": ("kPa", D(".001")), "W": ("mW", 1000),
    "W/K": ("mW/K", 1000), "J/K": ("mJ/K", 1000), "kg": ("g", 1000),
    "m": ("cm", 100), "m/s": ("cm/s", 100), "N": ("mN", 1000), "s": ("ms", 1000),
    "N/m": ("N/mm", D(".001")), "N/s": ("mN/s", 1000), "m^2": ("cm^2", 10000),
}


def measure(rng, value, unit):
    """Nessun arrotondamento per i dati razionali decimali delle reti."""
    if unit in UNITS and rng.randrange(2):
        unit, factor = UNITS[unit]
        value *= factor
    return rf"{value:f}\,\mathrm{{{unit}}}"


def circle(x):
    """Seno e coseno per serie alternate su [0,2]."""
    c = a = D(1)
    s = b = x
    for j in range(2, 160, 2):
        a *= -x*x / ((j-1)*j)
        b *= -x*x / (j*(j+1))
        c += a
        s += b
    return c, s


def quarter():
    """Primo zero del coseno, iterando la tangente vicino alla radice."""
    x = D("1.5")
    for _ in range(6):
        c, s = circle(x)
        x += c/s
    return x


QUARTER = quarter()


class Network:
    """Varia l'ordine dei componenti, dei collegamenti e dei dati iniziali."""

    def __init__(self, rng):
        self.rng = rng
        self.components, self.connections, self.initials = [], [], []

    def part(self, kind, name, *parameters):
        args = ", ".join(f"{key}={value}" for key, value in parameters)
        self.components.append(rf"\operatorname{{{kind}}}\ {name}" + (f"({args})" if args else ""))

    def connect(self, *pins):
        self.connections.append(r"\mathbf{connect}\ " + ", ".join(self.rng.sample(pins, len(pins))))

    def start(self, path, value, unit):
        self.initials.append((path, value, unit))

    def source(self):
        for group in (self.components, self.connections, self.initials):
            self.rng.shuffle(group)
        clauses = self.components + self.connections
        prefix = r"\displaystyle \mathbf{system}\ " + r";\ ".join(clauses) + r";\ \mathbf{initially}\ "
        start = [f"{p}={measure(self.rng, v, u)}" for p, v, u in self.initials]
        original = prefix + ", ".join(start)
        path, value, unit = self.initials[0]
        start[0] = f"{path}={measure(self.rng, value+1, unit)}"
        return original, prefix + ", ".join(start)


def electric(net, family, names):
    """Circuito in serie con riferimento a terra e possibile accumulo termico.

    La caduta sul componente dissipativo è esponenziale nel circuito RC.
    Nel circuito RL è esponenziale la caduta sull'induttore. L'integrale
    della potenza dissipata dal resistore dà il calore totale.
    """
    s, r, c, g, b = names
    rng = net.rng
    R, tau = (D(2)**rng.randint(-1, 2) for _ in range(2))
    E = D(rng.randint(2, 16))
    gap = D(rng.choice((-1, 1))*rng.randint(2, 8))
    net.part("Ground", g)
    net.part("VoltageSource", s, ("V", measure(rng, E, "V")))
    net.part("Resistor", r, ("R", measure(rng, R, r"\Omega")))
    net.connect(s+".p", r+".p")
    net.connect(r+".n", c+".p")
    net.connect(c+".n", s+".n", g+".p")
    if family == "RL":
        net.part("Inductor", c, ("L", measure(rng, R*tau, "H")))
        net.start(c+".i", (E-gap)/R, "A")
        state, unit = c+".i", "A/s"
        guard = c+".v="+measure(rng, gap/2, "V")
    else:
        net.part("Capacitor", c, ("C", measure(rng, tau/R, "F")))
        net.start(c+".v", E-gap, "V")
        state, unit = c+".v", "V/s"
        guard = r+".i="+measure(rng, gap/(2*R), "A")
    if family == "Joule":
        C, T = D(rng.randint(1, 10)), D(rng.randint(270, 350))
        net.part("ThermalBody", b, ("C", measure(rng, C, "J/K")))
        net.connect(r+".h", b+".p")
        net.start(b+".T", T, "K")
        guard = r+".h.Q="+measure(rng, -gap*gap/(4*R), "W")

    def solution(t):
        scale = (-t/tau).exp()
        voltage = gap*scale if family == "RL" else E-gap*scale
        current = (E-voltage)/R
        rate = gap*scale/tau
        if family == "RL":
            rate /= R
        obs = {f"{r}.v {r}.i": (R*current*current, "W"), c+".v": (voltage, "V"), r+".i": (current, "A"), s+".i": (-current, "A"),
               r+".n.i": (-current, "A"), r+".v": (R*current, "V"), c+".i": (current, "A"),
               rf"\dot{{{state}}}": (rate, unit)}
        if family == "Joule":
            power = R*current*current
            heat = tau*gap*gap*(1-scale*scale)/(2*R)
            obs.update({r+".h.Q": (-power, "W"), b+".T": (T+heat/C, "K"),
                        rf"\dot{{{b}.T}}": (power/C, "K/s")})
        return obs
    return tau, guard, D(2).ln()*tau, solution


def heat(net, names):
    """La differenza di temperatura decade, l'energia totale è costante."""
    a, b, x = names[:3]
    rng = net.rng
    G = D(rng.randint(1, 6))
    A, B = G*rng.randint(1, 2), G*rng.randint(1, 3)
    T, gap = D(rng.randint(270, 330)), D(rng.choice((-1, 1))*rng.randint(2, 70))
    for label, capacity, start in ((a, A, T+gap), (b, B, T)):
        net.part("ThermalBody", label, ("C", measure(rng, capacity, "J/K")))
        net.start(label+".T", start, "K")
    net.part("ThermalConductor", x, ("G", measure(rng, G, "W/K")))
    net.connect(a+".p", x+".a")
    net.connect(b+".p", x+".b")
    guard = b+".p.Q="+measure(rng, G*gap/2, "W")
    tau = A*B/(G*(A+B))

    def solution(t):
        delta = gap*(-t/tau).exp()
        Tb = T+A*(gap-delta)/(A+B)
        return {f"{a}.T-{b}.T": (delta, "K"), a+".T": (Tb+delta, "K"), b+".T": (Tb, "K"),
                a+".p.Q": (-G*delta, "W"), x+".P": (G*delta, "W"), x+".b.Q": (-G*delta, "W"),
                rf"\dot{{{b}.T}}": (G*delta/B, "K/s"), rf"\dot{{{a}.T}}": (-G*delta/A, "K/s")}
    return D(1), guard, D(2).ln()*tau, solution


def tank(net, names):
    """Scarico o riempimento fino alla pressione imposta sul serbatoio."""
    a, r, b = names[:3]
    rng = net.rng
    area, tau = (D(2)**rng.randint(-1, 2) for _ in range(2))
    density, gravity = D(rng.choice((800, 1000, 1200))), D(rng.randint(8, 12))
    head = density*gravity
    base = D(rng.randint(40, 100))/100
    gap = D(rng.choice((-1, 1))*rng.randint(5, 35))/100
    net.part("Tank", a, ("A", measure(rng, area, "m^2")), (r"\rho", measure(rng, density, "kg/m^3")),
             ("g", measure(rng, gravity, "m/s^2")))
    net.part("Pipe", r, ("R", measure(rng, tau*head/area, r"Pa \cdot s/m^3")))
    net.part("Reservoir", b, ("p_0", measure(rng, head*base, "Pa")))
    net.connect(a+".a", r+".a")
    net.connect(b+".a", r+".b")
    net.start(a+".h", base+gap, "m")
    guard = a+".a.p="+measure(rng, head*(base+gap/2), "Pa")

    def solution(t):
        h = gap*(-t/tau).exp()
        q = h*area/tau
        return {f"{a}.a.p {r}.q": (head*(base+h)*q, "W"), a+".a.p": (head*(base+h), "Pa"), a+".h": (base+h, "m"), a+".a.q": (-q, "m^{3}/s"),
                b+".a.q": (q, "m^{3}/s"), r+".q": (q, "m^{3}/s"),
                rf"\dot{{{a}.h}}": (-h/tau, "m/s")}
    return tau, guard, D(2).ln()*tau, solution


def spring(net, names):
    """Moto armonico attorno alla lunghezza di riposo traslata."""
    b, k, w = names[:3]
    rng = net.rng
    mass, omega = D(rng.randint(1, 8)), D(2)**rng.randint(0, 2)
    K = mass*omega*omega
    anchor, rest = (D(rng.randint(1, 60))/100 for _ in range(2))
    amp = D(rng.choice((-1, 1))*rng.randint(2, 40))/100
    net.part("Spring", k, ("k", measure(rng, K, "N/m")), ("l_0", measure(rng, rest, "m")))
    net.part("Mass", b, ("m", measure(rng, mass, "kg")))
    net.part("Fixed", w, ("s_0", measure(rng, anchor, "m")))
    net.connect(b+".p", k+".b")
    net.connect(w+".p", k+".a")
    net.start(b+".s", anchor+rest+amp, "m")
    net.start(b+".v", D(0), "m/s")

    def solution(t):
        c, s = circle(omega*t)
        d = amp*c
        return {f"{b}.p.f {b}.v": (K*d*amp*omega*s, "W"),
                b+".s": (anchor+rest+d, "m"), k+".x": (rest+d, "m"), b+".v": (-amp*omega*s, "m/s"),
                k+".f": (K*d, "N"), b+".p.f": (-K*d, "N"), k+".a.f": (-K*d, "N"),
                rf"\dot{{{b}.v}}": (-omega*omega*d, "m/s^{2}")}
    return 2/omega, rng.choice((k+".f", b+".p.f", rf"\dot{{{b}.v}}"))+"=0", QUARTER/omega, solution


def accelerated(net, names, rotation):
    """Accelerazione angolare costante o forza affine nel tempo."""
    b, a = names[:2]
    rng = net.rng
    mass = D(rng.randint(1, 6))
    x0, v0 = (D(rng.randint(-6, 6)) for _ in range(2))
    slope = D(6*rng.choice((-1, 1))*rng.randint(1, 3))
    end = D(rng.randint(1, 4))/2
    if rotation:
        net.part("Inertia", b, ("I", measure(rng, mass, r"kg \cdot m^2")))
        net.part("Torque", a, ("M", measure(rng, mass*slope, r"N \cdot m")))
        net.start(b+r".\theta", x0, "rad")
        net.start(b+r".\omega", v0, "rad/s")
        guard = b+r".\omega="+measure(rng, v0+slope*end/2, "rad/s")
    else:
        net.part("Mass", b, ("m", measure(rng, mass, "kg")))
        net.part("Force", a, ("F", measure(rng, mass*slope, "N/s")+" t"))
        net.start(b+".s", x0, "m")
        net.start(b+".v", v0, "m/s")
        guard = a+".p.f="+measure(rng, -mass*slope*end/2, "N")
    net.connect(b+".p", a+".p")

    def solution(t):
        if rotation:
            return {rf"{b}.p.\tau {b}.\omega": (mass*slope*(v0+slope*t), "W"),
                    b+r".\theta": (x0+v0*t+slope*t*t/2, ""), b+r".\omega": (v0+slope*t, "s^{-1}"),
                    b+r".p.\tau": (mass*slope, "J"), a+r".p.\tau": (-mass*slope, "J"),
                    rf"\dot{{{b}.\omega}}": (slope, "s^{-2}")}
        return {f"{b}.p.f {b}.v": (mass*slope*t*(v0+slope*t*t/2), "W"),
                b+".s": (x0+v0*t+slope*t**3/6, "m"), b+".v": (v0+slope*t*t/2, "m/s"),
                b+".p.f": (mass*slope*t, "N"), a+".p.f": (-mass*slope*t, "N"),
                rf"\dot{{{b}.v}}": (slope*t, "m/s^{2}")}
    return end, guard, end/2, solution


def generate(rng, index):
    """Una stessa rete produce tutte le richieste e i falsi trasferimenti."""
    family = FAMILIES[index % len(FAMILIES)]
    names = rng.sample("abcdfgijkmnoprsuwxyz", 5)
    net = Network(rng)
    if family in ("RC", "RL", "Joule"):
        end, guard, hit, solve = electric(net, family, names)
    elif family == "coupled-heat":
        end, guard, hit, solve = heat(net, names)
    elif family == "tank":
        end, guard, hit, solve = tank(net, names)
    elif family == "spring":
        end, guard, hit, solve = spring(net, names)
    else:
        end, guard, hit, solve = accelerated(net, names, family == "rotation")
    assert 0 < hit < end*D("0.98") < end
    initial, changed = net.source()
    values, stopped = solve(end), solve(hit)
    # Richiediamo un'espressione composta, una derivata e osservabili
    # scelte fra quantità interne e percorsi nelle porte, in ordine libero.
    labels = list(values)
    derivative = rng.choice([name for name in labels if name.startswith(r"\dot")])
    labels.remove(derivative)
    expression = labels.pop(0)
    selection = [expression, derivative] + rng.sample(labels, rng.randint(2, len(labels)))
    if family == "Joule" and names[4]+".T" not in selection:
        selection.append(names[4]+".T")
    # Coefficienti del campo delle quantità esatte. Il fattore pi viene
    # calcolato dall'oracolo con la radice del coseno già impiegata sopra.
    quantity = rng.choice([n for n in selection if n != expression and not n.startswith(r"\dot")])
    scaled, factor = rng.choice(((rf"\pi {quantity}", 2*QUARTER),
                                 (rf"\frac{{{quantity}}}{{\sqrt{{2}}}}", 1/D(2).sqrt()),
                                 (rf"\sqrt{{3}} {quantity}", D(3).sqrt())))
    for projections in (values, stopped):
        value, unit = projections[quantity]
        projections[scaled] = value*factor, unit
    selection.append(scaled)
    rng.shuffle(selection)
    obs = r";\ \mathbf{observe}\ " + ", ".join(selection)
    span = r"\ 0\le t\le " + measure(rng, end, "s")
    sim = r";\ \mathbf{simulate}" + span + r"\ \mathbf{accuracy}\ 10^{-10}"
    enc = r";\ \mathbf{enclose}" + span + r"\ \mathbf{steps}\ 16"
    # La seconda superficie viene data talvolta prima di quella raggiunta.
    gates = [guard, "t="+measure(rng, end*D("0.98"), "s")]
    rng.shuffle(gates)
    event = r"\ \mathbf{until}\ " + ", ".join(gates)
    timed = initial+r";\ \mathbf{observe}\ " + ", ".join(q+"(0)" if q == quantity else q for q in selection)
    extended = rf";\ \mathbf{{enclose}}\ 0\le t\le {2*end:f}\,\mathrm{{s}}\ \mathbf{{steps}}\ 16"
    return (family, (initial+obs+sim, initial+obs+sim+event, initial+obs+enc),
            (changed+obs+enc, initial+r";\ \mathbf{observe}\ " + ", ".join(reversed(selection))+enc, timed+enc,
             initial+obs+extended),
            end, hit, gates.index(guard)+1, selection, values, stopped)


def compare_estimate(line, labels, expected, time, hit):
    """Controlla anche le unità, l'ordine e il primo evento rilevato."""
    result = line.split(", ")
    match = re.fullmatch(r"NOT PROVED: uncertified Dormand-Prince 5\(4\) estimate at t = ("+NUMBER+r") s"
                         + (r" \(event detected\)" if hit else ""), result.pop(0))
    if not match or (hit and (not result or result.pop(0) != f"event index = {hit}")):
        return "unexpected simulation status or event", D(0)
    if (len(result) != len(labels)+4 or not result[-4].endswith(" accepted steps")
            or not result[-3].endswith(" rejected") or not result[-2].startswith("maximum scaled local estimate ")
            or result[-1] != "no global bound" or "certificate" in line):
        return "unexpected observation count or status", D(0)
    worst = abs(D(match[1])-time)/max(1, abs(time))
    for label, item in zip(labels, result):
        value, unit = expected[label]
        pattern = re.escape(label) + r" = (" + NUMBER + ")" + re.escape(" "+unit if unit else "")
        match = re.fullmatch(pattern, item)
        if not match:
            return f"expected {label} in {unit!r}, received {item}", worst
        worst = max(worst, abs(D(match[1])-value)/max(1, abs(value)))
    return ("sampled error exceeds tolerance" if worst > TOLERANCE else ""), worst


def compare_bounds(line, labels, expected):
    """Nessun margine numerico per il test di appartenenza."""
    head = "SOLVED certified component endpoint enclosure in SI, certificate checked: "
    if not line.startswith(head):
        return "expected a checked endpoint enclosure"
    bounds = line[len(head):].split(", ")
    if len(bounds) != len(labels):
        return "wrong observation count"
    for label, item in zip(labels, bounds):
        match = re.fullmatch(re.escape(label)+r" \\in \[("+NUMBER+"),("+NUMBER+r")\]", item)
        if not match:
            return f"expected interval for {label}, received {item}"
        if not D(match[1]) <= expected[label][0] <= D(match[2]):
            return f"{expected[label][0]} outside {item}"
    return ""


def field(tag, source):
    data = source.encode()
    return f"{tag} {len(data)} {data.hex()}"


def mutate(block, sources, altered, answer):
    """Modifiche semantiche con codifica esadecimale e lunghezze corrette."""
    original = field("source", sources[2])
    encoded = field("answer", answer)
    if not block.startswith("certificate physical-system\nversion 4\n"+original+"\n"+encoded+"\n"):
        raise ValueError("unbound source, answer or certificate version")
    for tag, text in zip(("simulation", "event", "initial", "order", "timed", "horizon"), (*sources[:2], *altered)):
        yield tag, block.replace(original, field("source", text), 1)
    outside = re.sub(r"\[[^]]+\]", "[99999999,99999999]", answer, count=1)
    yield "answer", block.replace(encoded, field("answer", outside), 1)
    # Sostituiamo il primo tubo con il solo punto zero, alteriamo un
    # valore iniziale e togliamo un addendo della prova di eliminazione.
    yield "tube", re.sub(r"^tube .+$", lambda m: "tube"+" 0"*(len(m[0].split())-1), block, count=1, flags=re.M)
    yield "start", re.sub(r"^(start \S+) .+$", r"\g<1> 99999999", block, count=1, flags=re.M)
    yield "elimination", re.sub(r"^use .+\n", "", block, count=1, flags=re.M)


def run_checker(checker, cert):
    """Conserva i rifiuti distinti dai controlli non conclusivi."""
    result = subprocess.run([checker, cert], capture_output=True, text=True)
    cert.with_suffix(".log").write_text(result.stdout + result.stderr)
    states = re.findall(r"^ *\d+\. (ACCEPTED|REJECTED|CANNOT CHECK)", result.stdout, re.M)
    if result.returncode not in (0, 1) or not states:
        raise RuntimeError(f"checker failure on {cert}")
    if result.returncode != int(any(row != "ACCEPTED" for row in states)):
        raise RuntimeError(f"inconsistent checker status on {cert}")
    return states


def main(args):
    """Gli indici in tutte le diagnostiche partono da uno."""
    out = args.out
    out.mkdir(parents=True, exist_ok=True)
    rng = random.Random(args.seed)
    data = [generate(rng, index) for index in range(args.count)]
    tex, cert = out/"systems.tex", out/"original.cert"
    tex.write_text("".join(r"\item $" + source + "$\n" for _, sources, *_ in data for source in sources))
    proc = subprocess.run([args.engine, "--physics", "--certificates", cert, tex], capture_output=True, text=True)
    (out/"results.log").write_text(proc.stdout + proc.stderr)
    lines = re.findall(r"^ *\d+\. (.+)$", proc.stdout, re.M)
    if proc.returncode != 1 or len(lines) != 3*len(data):
        raise RuntimeError("incorrect engine exit status or incomplete output")

    errors, worst = [], D(0)
    counts = Counter()
    for i, (family, _, _, end, hit, index, labels, values, stopped) in enumerate(data):
        counts[family] += 1
        for offset, expected, t, event in ((0, values, end, 0), (1, stopped, hit, index)):
            j = 3*i+offset
            issue, error = compare_estimate(lines[j], labels, expected, t, event)
            worst = max(worst, error)
            if issue:
                level = "BUG" if lines[j].startswith(("PROVED", "SOLVED")) else "DIFFERENCE"
                errors.append(f"{level} line {j+1} {family} {issue} {lines[j]}")
        issue = compare_bounds(lines[3*i+2], labels, values)
        if issue:
            level = "BUG" if lines[3*i+2].startswith(("PROVED", "SOLVED")) else "UNDECIDED"
            errors.append(f"{level} line {3*i+3} {family} {issue} {lines[3*i+2]}")
    print(f"Seed {args.seed}. {len(data)} networks. {3*len(data)} questions. {len(errors)} differences.")
    print(dict(counts))
    print(f"Largest sampled error scaled by max(1,abs(reference)) {worst:.6g}")
    (out/"errors.log").write_text("".join(e+"\n" for e in errors))
    for issue in errors[:10]:
        print(issue)
    if errors:
        return 1

    blocks = re.split(r"(?=^certificate )", cert.read_text(), flags=re.M)[1:]
    if len(blocks) != len(data):
        raise ValueError("expected exactly one certificate per network")
    accepted = run_checker(args.checker, cert)
    if accepted != ["ACCEPTED"]*len(data):
        print(f"Unexpected original certificate results {dict(Counter(accepted))}")
        return 1
    print(f"Verified {len(accepted)} original physical-system v4 certificates.")
    changes, changed = [], out/"mutations.cert"
    with changed.open("w") as stream:
        for i, ((_, sources, altered, *_), block) in enumerate(zip(data, blocks)):
            answer = lines[3*i+2].split("certificate checked: ", 1)[1]
            for tag, mutation in mutate(block, sources, altered, answer):
                if mutation == block:
                    raise ValueError(f"missing mutation for {tag} in certificate {i+1}")
                changes.append((i+1, tag))
                stream.write(mutation)
    status = run_checker(args.checker, changed)
    if len(status) != len(changes):
        raise ValueError("unexpected number of checker verdicts for mutations")
    print(f"{len(status)} mutations. {dict(Counter(status))}")
    failed = [f"BUG accepted mutation {n} of network {i} ({tag})" for n, ((i, tag), verdict)
              in enumerate(zip(changes, status), 1) if verdict == "ACCEPTED"]
    if failed:
        (out/"errors.log").write_text("\n".join(failed)+"\n")
        print("\n".join(failed[:10]))
    return int(bool(failed))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(usage="%(prog)s ENGINE CHECKER COUNT SEED OUT")
    parser.add_argument("engine")
    parser.add_argument("checker")
    parser.add_argument("count", type=int)
    parser.add_argument("seed", type=int)
    parser.add_argument("out", type=Path)
    options = parser.parse_args()
    if options.count < 1:
        parser.error("COUNT must be positive")
    raise SystemExit(main(options))
