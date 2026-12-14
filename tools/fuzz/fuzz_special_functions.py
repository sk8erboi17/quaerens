"""Ricontrolla le funzioni speciali (capitolo 128 di main.c): la Gamma, i
binomiali con le lettere, la ripartizione normale, gli integrali della Gamma
e della Beta.

Uso: python3 -I fuzz_special_functions.py <eseguibile> <seme> <quanti> <cartella> [checker]

Genera affermazioni di otto famiglie, metà vere e metà con un errore
(un fattore spostato, una costante raddoppiata, un esponente sbagliato):

  - gamma: \\Gamma(x+a) = (x+b)(x+b+1)...(x+a-1)\\Gamma(x+b), anche al rovescio;
  - gamma-rewrite: riflessione e duplicazione in un argomento affine,
    con valori campionati via math.gamma e math.sin;
  - binomial: \\binom{x}{r+u} = (prodotto dei rapporti) \\binom{x}{r}, e la
    regola di Pascal con uno spostamento;
  - ncdf: \\Phi(c x + d) + \\Phi(-c x - d) = 1 e varianti sbagliate;
  - probit: quantili complementari e trasformazioni di posizione e scala
    valutati con statistics.NormalDist;
  - gamma-integral: \\int_0^\\infty x^{a+j-1} e^{-x/(k s)} dx / (\\Gamma(a) s^a);
  - beta-integral: \\int_0^1 x^{a+i-1} (1-x)^{b+j-1} dx;
  - series: \\sum_{x=x_0}^\\infty P(x) q^x e \\sum P(x) m^x / x!, con la somma vera
    (calcolata qui con le differenze in avanti di P) o spostata.

L'oracolo è indipendente dal programma: per la Gamma il rapporto
\\Gamma(x+a)/\\Gamma(x+b) come prodotto esatto di frazioni in otto punti non
interi; per i binomiali math.comb negli interi; per \\Phi la funzione erf in
virgola mobile, con tolleranza 1e-12; per gli integrali la regola di Simpson
composta in virgola mobile, confrontata con math.gamma; per le serie le somme
parziali fino a un indice dove la coda è trascurabile. Un'affermazione
dimostrata che l'oracolo dice falsa, o dichiarata falsa che l'oracolo dice
vera, è un BUG; SUSPECT segnala uno scarto numerico vicino alla tolleranza.
Con il checker autonomo controlla anche i certificati di riflessione e
duplicazione e cambia separatamente il membro sinistro e il riferimento.
"""
from fractions import Fraction
from pathlib import Path
import math
import random
import re
import statistics
import subprocess
import sys


def simpson(f, low, high, panels=4000):
    """L'integrale di f su [low, high] con la regola di Simpson composta."""
    h = (high - low) / panels
    total = f(low) + f(high)
    for i in range(1, panels):
        total += (4 if i % 2 else 2) * f(low + i * h)
    return total * h / 3


def shift(j):
    """Il testo x + j, oppure x - j, oppure x."""
    return "x" if j == 0 else (f"x+{j}" if j > 0 else f"x-{-j}")


def gamma_claim(rng):
    """\\Gamma(x+a) = P \\Gamma(x+b), con P il prodotto vero o sbagliato.
    Ritorna il testo e la funzione che dice se vale in un razionale x."""
    b = rng.randint(-2, 3)
    a = b + rng.randint(1, 4)
    factors = list(range(b, a))
    if rng.random() < 0.5:
        k = rng.randrange(len(factors))
        factors[k] += rng.choice([-1, 1])
    product = "".join(f"({shift(j)})" for j in factors)
    if rng.random() < 0.5:
        text = f"\\Gamma({shift(a)})={product}\\Gamma({shift(b)})"
    else:
        text = f"\\frac{{\\Gamma({shift(a)})}}{{{product}}}=\\Gamma({shift(b)})"

    def holds(x):
        ratio = Fraction(1)
        for j in range(b, a):
            ratio *= x + j
        written = Fraction(1)
        for j in factors:
            written *= x + j
        return ratio == written
    return text, holds


def gamma_rewrite_claim(rng):
    """Confronta le due espressioni valutando separatamente ciascuna Gamma.
    La traslazione negativa nella riflessione richiede anche la ricorrenza.
    I punti razionali di denominatore primo evitano tutti i poli."""
    a = rng.randint(1, 5)
    b = rng.randint(-2, 2)
    bad = rng.randrange(2)
    z = f"({a}x{b:+d})"
    if rng.randrange(2):
        j = rng.randrange(3)
        factor = "".join(f"(1-{z}-{i})" for i in range(1, j + 1))
        left = f"\\Gamma({z})\\Gamma(1-{z}-{j}){factor}\\sin(\\pi {z})"
        right = f"{1+bad}\\pi"

        def gap(x):
            u = a * x + b
            v = math.gamma(u) * math.gamma(1-u-j) * math.sin(math.pi*u)
            for i in range(1, j + 1):
                v *= 1-u-i
            return abs(v-(1+bad)*math.pi)
    else:
        left = f"\\Gamma({z})\\Gamma({z}+1/2)"
        right = f"2^{{{1+bad}-2{z}}}\\sqrt{{\\pi}}\\Gamma(2{z})"

        def gap(x):
            u = a * x + b
            v = math.gamma(u) * math.gamma(u+0.5)
            w = 2 ** (1+bad-2*u) * math.sqrt(math.pi) * math.gamma(2*u)
            return abs(v-w) / abs(w)
    if rng.randrange(2):
        left, right = right, left
    return f"{left}={right}", gap


def probit_claim(rng):
    """Una prova indipendente con la normale traslata e riscalata.
    Tutti i punti di prova sono strettamente interni al dominio."""
    m, s = rng.randint(-7, 7), rng.randint(1, 8)
    target = statistics.NormalDist(m, s)
    standard = statistics.NormalDist()
    offset = rng.choice([0, 0, 1, -1])
    complement = rng.randrange(2)
    argument = "1-p" if complement else "p"
    text = (f"\\Phi(\\frac{{({m}+{s}\\operatorname{{Probit}}({argument}))-({m})}}{{{s}}})"
            f"={argument}{offset:+d}")

    def gap(p):
        u = 1-p if complement else p
        x = m + s * standard.inv_cdf(u)
        return abs(target.cdf(x) - (u + offset))
    return text, gap


def binomial_claim(rng):
    """\\binom{x}{r+u} = R \\binom{x}{r}, o la regola di Pascal spostata."""
    if rng.random() < 0.5:
        u = rng.randint(1, 2)
        top = "".join(f"(x-r-{j})" if j else "(x-r)" for j in range(u))
        bottom = "".join(f"(r+{j + 1})" for j in range(u))
        wrong = rng.random() < 0.5
        if wrong:
            bottom = "".join(f"(r+{j + 2})" for j in range(u))
        text = f"\\binom{{x}}{{r+{u}}}=\\frac{{{top}}}{{{bottom}}}\\binom{{x}}{{r}}"

        def holds(x, r, u=u, wrong=wrong):
            ratio = Fraction(1)
            for j in range(u):
                ratio *= Fraction(x - r - j, r + j + (2 if wrong else 1))
            return Fraction(math.comb(x, r + u)) == ratio * math.comb(x, r)
        return text, holds
    second = rng.choice(["k", "k+1", "k-1"])
    text = f"\\binom{{n+1}}{{k+1}}=\\binom{{n}}{{k}}+\\binom{{n}}{{{second}}}"

    def holds(x, r, second=second):
        n, k = x - 1, r
        if k < 1 or k + 1 > n:
            return True
        other = {"k": k, "k+1": k + 1, "k-1": k - 1}[second]
        return math.comb(n + 1, k + 1) == math.comb(n, k) + math.comb(n, other)
    return text, holds


def ncdf(z):
    """\\Phi(z) in virgola mobile, con erf."""
    return 0.5 * (1 + math.erf(z / math.sqrt(2)))


def ncdf_claim(rng):
    """\\Phi(c x + d) + \\Phi(e x + f) = 1, vero solo se e = -c e f = -d."""
    c, d = rng.choice([1, 2, 3]), rng.randint(-2, 2)
    e, f = -c, -d
    if rng.random() < 0.5:
        if rng.random() < 0.5:
            e = c
        else:
            f = d if d else 1
    def linear(p, q):
        text = f"{p}x" if p not in (1, -1) else ("x" if p == 1 else "-x")
        return text + (f"+{q}" if q > 0 else (f"-{-q}" if q < 0 else ""))
    text = f"\\Phi({linear(c, d)})+\\Phi({linear(e, f)})=1"
    return text, lambda x: abs(ncdf(c * x + d) + ncdf(e * x + f) - 1)


def gamma_integral_claim(rng):
    """\\int_0^\\infty x^{a+j-1} e^{-x/(k s)} / (\\Gamma(a) s^a) dx = V."""
    j, k = rng.randint(0, 2), rng.choice([1, 2, 3])
    power = j + rng.choice([0, 0, 1])
    scale = rng.choice([1, 1, 2])
    exponent = f"a+{j}-1" if j else "a-1"
    rate = "\\frac{x}{s}" if k == 1 else f"\\frac{{x}}{{{k}s}}"
    value = f"{scale}\\frac{{\\Gamma(a+{j})}}{{\\Gamma(a)}}{k}^{{a+{power}}}s^{{{power}}}" if j else \
        f"{scale}\\cdot{k}^{{a+{power}}}s^{{{power}}}"
    text = (f"\\forall a,s\\in\\mathbb{{R}}\\ ((a>0\\land s>0)\\implies\\int_{{0}}^{{+\\infty}}"
            f"\\frac{{x^{{{exponent}}}e^{{-{rate}}}}}{{\\Gamma(a)s^{{a}}}}\\,dx={value})")

    def gap(a, s):
        rate_value = 1 / (k * s)
        true = math.gamma(a + j) * (k * s) ** (a + j) / (math.gamma(a) * s ** a)
        claim = scale * math.gamma(a + j) / math.gamma(a) * k ** (a + power) * s ** power
        # Con x = u^2 l'integranda diventa liscia in 0: 2 u^{2(a+j)-1} e^{-u^2 / (k s)}.
        width = math.sqrt((a + j + 40) / rate_value)
        quadrature = simpson(lambda u: 2 * u ** (2 * (a + j) - 1) * math.exp(-u * u * rate_value) / (math.gamma(a) * s ** a), 0.0, width)
        return abs(claim - true) / max(1.0, abs(true)), abs(quadrature - true) / max(1.0, abs(true))
    return text, gap


def beta_integral_claim(rng):
    """\\int_0^1 x^{a+i-1} (1-x)^{b+j-1} dx = \\Gamma(a+i)\\Gamma(b+j)/\\Gamma(a+b+i+j)."""
    i, j = rng.randint(0, 2), rng.randint(0, 2)
    bottom = i + j + rng.choice([0, 0, 1])
    def term(letter, n):
        return f"{letter}+{n}" if n else letter
    text = (f"\\forall a,b\\in\\mathbb{{R}}\\ ((a>0\\land b>0)\\implies\\int_{{0}}^{{1}}x^{{{term('a', i)}-1}}(1-x)^{{{term('b', j)}-1}}\\,dx"
            f"=\\frac{{\\Gamma({term('a', i)})\\Gamma({term('b', j)})}}{{\\Gamma({term('a+b', bottom)})}})")

    def gap(a, b):
        true = math.gamma(a + i) * math.gamma(b + j) / math.gamma(a + b + i + j)
        claim = math.gamma(a + i) * math.gamma(b + j) / math.gamma(a + b + bottom)
        # Con x = sin^2 t l'integranda diventa liscia agli estremi: 2 sin^{2(a+i)-1} t cos^{2(b+j)-1} t.
        quadrature = simpson(lambda t: 2 * math.sin(t) ** (2 * (a + i) - 1) * math.cos(t) ** (2 * (b + j) - 1), 0.0, math.pi / 2)
        return abs(claim - true) / max(1.0, abs(true)), abs(quadrature - true) / max(1.0, abs(true))
    return text, gap


def series_claim(rng):
    """\\sum_{x=x_0}^{\\infty} P(x) q^x = V o \\sum P(x) m^x / x! = V, con V la
    somma vera (dalle formule chiuse calcolate qui con le frazioni) o
    spostata; l'oracolo somma i primi 400 termini in virgola mobile."""
    a, b = rng.randint(0, 2), rng.randint(0, 2)
    start = rng.randint(0, 2)
    poly_text = {(0, 0): "", (0, 1): "x", (0, 2): "x^{2}", (1, 0): "", (1, 1): "(x+1)", (1, 2): "(x^{2}+1)", (2, 0): "2",
                 (2, 1): "2x", (2, 2): "x(x-1)"}[(a, b)]
    poly = {(0, 0): lambda x: 1, (0, 1): lambda x: x, (0, 2): lambda x: x * x, (1, 0): lambda x: 1, (1, 1): lambda x: x + 1,
            (1, 2): lambda x: x * x + 1, (2, 0): lambda x: 2, (2, 1): lambda x: 2 * x, (2, 2): lambda x: x * (x - 1)}[(a, b)]
    exponential = rng.random() < 0.5
    wrong = rng.random() < 0.5
    if exponential:
        term = f"\\frac{{{poly_text}m^{{x}}}}{{x!}}" if poly_text else "\\frac{m^{x}}{x!}"
        # La somma: e^m \sum_i c_i m^i, con c_i le differenze in avanti di P divise per i!.
        values = [Fraction(poly(j)) for j in range(4)]
        diffs = []
        for i in range(4):
            diffs.append(values[0])
            values = [values[j + 1] - values[j] for j in range(len(values) - 1)]
        coefficients = [diffs[i] / math.factorial(i) for i in range(3)]
        head = [Fraction(poly(j)) / math.factorial(j) for j in range(start)]
        def text_value(c=coefficients, head=head):
            pieces = [f"\\frac{{{c[i].numerator}}}{{{c[i].denominator}}}m^{{{i}}}" for i in range(3) if c[i]]
            body = "e^{m}(" + "+".join(pieces) + ")" if pieces else "0"
            for j, h in enumerate(head):
                if h:
                    body += f"-\\frac{{{h.numerator}}}{{{h.denominator}}}m^{{{j}}}"
            return body
        value = text_value()
        if wrong:
            value += "+1" if rng.random() < 0.5 else "-m"
        statement = f"\\forall m\\in\\mathbb{{R}}\\ (m>0\\implies\\sum_{{x={start}}}^{{\\infty}}{term}={value})"

        def gap(m):
            total = sum(poly(x) * m ** x / math.factorial(x) for x in range(start, 120))
            claimed = math.exp(m) * sum(float(coefficients[i]) * m ** i for i in range(3)) - sum(float(h) * m ** j for j, h in enumerate(head))
            if wrong:
                claimed += 1 if value.endswith("+1") else -m
            return abs(total - claimed) / max(1.0, abs(total))
        return statement, gap, (0.5, 1.5, 3.0)
    term = f"{poly_text}q^{{x}}"
    values = [Fraction(poly(j)) for j in range(4)]
    diffs = []
    for i in range(4):
        diffs.append(values[0])
        values = [values[j + 1] - values[j] for j in range(len(values) - 1)]
    # \sum_x x(x-1)...(x-i+1) q^x = i! q^i / (1-q)^{i+1}, cioè c_i (1)_i q^i (1-q)^{-1-i} con c_i = \Delta^i P(0)/i!.
    pieces = [f"\\frac{{{diffs[i].numerator}q^{{{i}}}}}{{{diffs[i].denominator}(1-q)^{{{i + 1}}}}}" for i in range(3) if diffs[i]]
    head = [Fraction(poly(j)) for j in range(start)]
    value = "+".join(pieces) if pieces else "0"
    for j, h in enumerate(head):
        if h:
            value += f"-{h.numerator}q^{{{j}}}" if h.denominator == 1 else f"-\\frac{{{h.numerator}}}{{{h.denominator}}}q^{{{j}}}"
    if wrong:
        value += "+q"
    statement = f"\\forall q\\in\\mathbb{{R}}\\ ((0<q\\land q<1)\\implies\\sum_{{x={start}}}^{{\\infty}}{term}={value})"

    def gap(q):
        total = sum(poly(x) * q ** x for x in range(start, 2000))
        claimed = sum(float(diffs[i]) * q ** i / (1 - q) ** (i + 1) for i in range(3)) - sum(float(h) * q ** j for j, h in enumerate(head))
        if wrong:
            claimed += q
        return abs(total - claimed) / max(1.0, abs(total))
    return statement, gap, (0.2, 0.5, 0.7)


def gamma_certificates(checker, work, source):
    """Ricontrolla ogni originale e due modifiche indipendenti. La prima
    aggiunge uno al membro sinistro; la seconda cita un indice inesistente."""
    proofs = re.findall(r"certificate real-identity\nstatement \(= [^\n]+\)\ngamma [^\n]+\nend\n", source)
    for i, proof in enumerate(proofs):
        begin = proof.index("statement (= ") + len("statement (= ")
        depth = 0
        for end in range(begin, len(proof)):
            depth += int(proof[end] == "(") - int(proof[end] == ")")
            if not depth and proof[end] == " ":
                break
        changed = proof[:begin] + "(+ 1 " + proof[begin:end] + ")" + proof[end:]
        broken = re.sub(r"\b(?:split|reflect(?:-angle)? \d+)\b", "reflect -1", proof, count=1)
        for label, cert in (("original", proof), ("statement", changed), ("move", broken)):
            path = work / f"gamma-{i}-{label}.ck"
            path.write_text(cert)
            result = subprocess.run([checker, str(path)], capture_output=True, text=True)
            accepted = "Summary: 1 certificates accepted, 0 not." in result.stdout
            if result.returncode < 0 or accepted != (label == "original") or "Summary:" not in result.stdout:
                raise SystemExit(f"BUG: unexpected checker result for {path}: {result.stdout} {result.stderr}")
    print(f"{len(proofs)} Gamma rewrites accepted, {2 * len(proofs)} changes not accepted")


def main():
    """Genera le affermazioni, le fa decidere e ricontrolla i verdetti."""
    engine, seed, count, folder = sys.argv[1:5]
    checker = sys.argv[5] if len(sys.argv) > 5 else None
    work = Path(folder)
    work.mkdir(parents=True, exist_ok=True)
    rng = random.Random(int(seed))
    families = [gamma_claim, gamma_rewrite_claim, binomial_claim, ncdf_claim, probit_claim,
                gamma_integral_claim, beta_integral_claim, series_claim]
    items, records = [], []
    for _ in range(int(count)):
        family = rng.choice(families)
        made = family(rng)
        text, check = (made[0], (made[1], made[2])) if family is series_claim else made
        items.append(f"\\item $\\displaystyle {text}$")
        records.append((family.__name__, text, check))
    path = work / "special.tex"
    path.write_text("\\begin{enumerate}\n" + "\n".join(items) + "\n\\end{enumerate}\n")
    certificates = work / "special.ck"
    options = ["--certificates", str(certificates)] if checker else []
    proc = subprocess.run([engine, *options, str(path)], capture_output=True, text=True)
    (work / "results.log").write_text(proc.stdout + proc.stderr)
    lines = re.findall(r"^\s*(\d+)\. (SOLVED|UNSUPPORTED|NOT PROVED|PROVED|FALSE)(.*)$", proc.stdout, re.M)
    if len(lines) != len(records):
        raise SystemExit(f"BUG: {len(records)} statements, {len(lines)} verdicts")
    proved = refuted = refused = suspect = true_count = 0
    for (number, outcome, rest), (name, text, check) in zip(lines, records):
        # L'oracolo: vero o falso, in modo indipendente dal programma.
        if name == "gamma_claim":
            truth = all(check(Fraction(p, q)) for p, q in [(1, 3), (5, 7), (11, 4), (-7, 3), (13, 5), (2, 9), (29, 6), (-3, 8)])
        elif name == "binomial_claim":
            truth = all(check(x, r) for x in range(2, 12) for r in range(0, x - 2))
        elif name in ("ncdf_claim", "gamma_rewrite_claim", "probit_claim"):
            points = (-2.5, -0.7, 0.0, 0.3, 1.9) if name == "ncdf_claim" else (1/13, 4/13, 7/13, 9/13, 12/13)
            gaps = [check(x) for x in points]
            truth = max(gaps) < 1e-12
            if not truth and max(gaps) < 1e-9:
                suspect += 1
                print(f"SUSPECT item {number}: the gaps are near the tolerance: {text}")
        elif name == "series_claim":
            gap, points = check
            gaps = [gap(v) for v in points]
            truth = max(gaps) < 1e-9
            if not truth and min(gaps) < 1e-7:
                suspect += 1
                print(f"SUSPECT item {number}: the partial sums are near the claimed value: {text}")
        else:
            values = [(1.5, 2.0), (2.5, 0.5), (3.0, 1.5)] if name == "gamma_integral_claim" else [(1.5, 2.0), (2.5, 1.5), (3.0, 3.5)]
            truth = True
            for u, v in values:
                claim_gap, quadrature_gap = check(u, v)
                if quadrature_gap > 1e-7:
                    suspect += 1
                    print(f"SUSPECT item {number}: the quadrature differs by {quadrature_gap:.2e}: {text}")
                if claim_gap > 1e-9:
                    truth = False
        true_count += truth
        if outcome == "PROVED":
            if not truth:
                raise SystemExit(f"BUG item {number}: a false statement was proved: {text}")
            proved += 1
        elif outcome == "FALSE":
            if truth:
                raise SystemExit(f"BUG item {number}: a true statement was declared false: {text}")
            refuted += 1
        else:
            refused += 1
    print(f"{count} statements ({true_count} true), {proved} proved, {refuted} declared false, {refused} undecided, "
          f"{suspect} SUSPECT. Seed {seed}")
    if checker:
        gamma_certificates(checker, work, certificates.read_text())


if __name__ == "__main__":
    main()
