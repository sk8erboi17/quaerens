"""Controlli sui momenti gaussiani e sui confronti di quantili normali.

Uso: python3 -I fuzz_normal_tails.py <motore> <checker> <seme> <numero> <cartella> [ray|segment|normal|nonlinear|rare|deep|refined|extreme|pi|inverse|criterion|mellin]

Per una semiretta si parte da una primitiva nota, la si deriva per
costruire l'integranda e si modifica talvolta il valore di bordo.
Non si usa alcuna ricorrenza per i momenti. Per le probabilità si usa
NormalDist della libreria standard scartando i casi di segno incerto.
Per pi greco si usa la media aritmetico-geometrica in aritmetica decimale.
Per i momenti inversi si confronta il valore proposto con una quadratura
della densità a due scelte indipendenti del parametro. La quadratura
può confutare il risultato, mai dimostrare l'identità simbolica.
Per la convergenza si verifica il segno alla frontiera e su entrambi
i lati con frazioni esatte e il criterio dell'integrale di una potenza.
Per Mean si integra la funzione originaria sulla densità non normalizzata
e si divide per l'integrale della densità. La funzione Gamma si usa solo
per valutare la formula restituita, mai per il valore di confronto.
Si riprova ogni certificato da solo e poi con due alterazioni diverse.
"""
import math
import random
import re
import statistics
import subprocess
import sys
from pathlib import Path
from decimal import Decimal, localcontext
from fractions import Fraction


def ray(rng, segment=False):
    """Deriva P exp(-a(x-h)^2+d) più una primitiva della massa."""
    side = rng.choice((-1, 1))
    center = rng.randint(-3, 3)
    endpoint = center + rng.choice((-3, -2, -1, 1, 2, 3))
    a = rng.randint(1, 4)
    d = rng.randint(-3, 3)
    p = [rng.randint(-4, 4) for _ in range(rng.randint(1, 7))]
    mass = rng.choice((-3, -2, -1, 1, 2, 3))
    factors = [mass] + [0] * len(p)
    for j, b in enumerate(p):
        if j:
            factors[j-1] += j * b
        factors[j] += 2 * a * center * b
        factors[j+1] -= 2 * a * b
    amp = "+".join(f"({b})" + (f"x^{{{j}}}" if j else "") for j, b in enumerate(factors) if b)
    phase = f"-{a}(x-({center}))^2+({d})"
    if segment:
        # Differenza di due primitive in limiti distinti, talvolta
        # invertiti. La modifica di un solo addendo non si può annullare.
        upper = rng.choice([center+i for i in range(-4, 5) if center+i != endpoint])
        exact = rng.randrange(2) == 1
        alter = rng.choice(("mass", "left", "right"))
        delta = 0 if exact else rng.choice((-1, 1))

        def cdf(t):
            """Riflessione scelta separatamente per ciascuna estremità."""
            z = t-center
            if not z and rng.randrange(2):
                return "(1/2)"
            if rng.randrange(2):
                return rf"\Phi({z}\sqrt{{{2*a}}})"
            return rf"(1-\Phi({-z}\sqrt{{{2*a}}}))"

        def edge_value(t, label):
            """La primitiva di bordo viene valutata direttamente."""
            coefficient = sum(b*t**j for j, b in enumerate(p)) + (delta if alter == label else 0)
            exponent = d - a*(t-center)**2
            return rf"({coefficient})e^{{{exponent}}}"

        m = mass + (delta if alter == "mass" else 0)
        answer = (rf"({m})\sqrt{{\pi/{a}}}e^{{{d}}}({cdf(upper)}-{cdf(endpoint)})"
                  f"+{edge_value(upper, 'right')}-{edge_value(endpoint, 'left')}")
        return rf"\int_{{{endpoint}}}^{{{upper}}}({amp})e^{{{phase}}}\,dx={answer}", exact
    interval = f"_{{{endpoint}}}^{{+\\infty}}" if side > 0 else f"_{{-\\infty}}^{{{endpoint}}}"
    z = -side * (endpoint-center)
    exact = rng.choice([True, False])
    edge = -side * sum(b * endpoint**j for j, b in enumerate(p)) + (0 if exact else rng.choice((-1, 1)))
    exponent = d - a * (endpoint-center)**2
    if rng.choice([True, False]):
        cdf = f"\\Phi({z}\\sqrt{{{2*a}}})"
    else:
        cdf = f"(1-\\Phi({-z}\\sqrt{{{2*a}}}))"
    answer = f"({mass})\\sqrt{{\\pi/{a}}}e^{{{d}}}{cdf}+({edge})e^{{{exponent}}}"
    return f"\\int{interval}({amp})e^{{{phase}}}\\,dx={answer}", exact


def normal(rng):
    """Confronti su una distribuzione normale di posizione e scala variabili."""
    dist = statistics.NormalDist()
    p = rng.randint(1, 999)
    x = rng.randint(-340, 340)
    scale = rng.choice((-4, -2, -1, 1, 2, 3))
    origin = rng.randint(-4, 4)
    if rng.choice([True, False]):
        arg = f"\\Phi({x}/100)"
        value = dist.cdf(x/100)
        threshold = p / 1000
    else:
        arg = f"\\operatorname{{Probit}}({p}/1000)"
        value = dist.inv_cdf(p/1000)
        threshold = x / 100
    gap = scale * (value - threshold)
    if abs(gap) < 1e-10:
        return normal(rng)
    left = f"({origin})+({scale}){arg}"
    right = f"{round(1000*(origin+scale*threshold))}/1000"
    if rng.choice([True, False]):
        left, right, gap = right, left, -gap
    op = rng.choice(("<", ">", "\\le", "\\ge"))
    return f"{left}{op} {right}", gap < 0 if op in ("<", "\\le") else gap > 0


def nonlinear(rng):
    """Formule composte con argomenti distinti e divari lontani dal rumore."""
    def leaf():
        """Per le code si usa erfc invece di sottrarre la CDF da uno."""
        if rng.randrange(2):
            p = rng.randint(1, 999)
            return rf"\operatorname{{Probit}}({p}/1000)", statistics.NormalDist().inv_cdf(p/1000)
        x = rng.randint(-600, 450)
        return rf"\Phi({x}/100)", math.erfc(-x/100/math.sqrt(2))/2

    (a, x), (b, y), (c, z) = (leaf() for _ in range(3))
    n = rng.randint(2, 5)
    expressions = (
        (f"({a}-{b})^{{{n}}}", (x-y)**n),
        (f"({a}{b})/(1+{c}^2)", (x*y)/(1+z*z)),
        (f"({a}+{b})({a}-{c})", (x+y)*(x-z)),
        (f"(1+{a}^2)^{{-{n}}}+{b}", (1+x*x)**(-n)+y),
        (f"{a}^2+{b}^2-{c}^2", x*x+y*y-z*z),
    )
    left, value = rng.choice(expressions)
    offset = rng.choice((-1, 1))*rng.randint(3, 70)
    digits = round(value*10000) + offset
    right, gap = f"({digits}/10000)", value - digits/10000
    if abs(gap) < 1e-8 * max(1, abs(value)):
        return nonlinear(rng)
    if rng.randrange(2):
        left, right, gap = right, left, -gap
    op = rng.choice(("<", ">", "\\le", "\\ge", "=", "\\ne"))
    truth = op == "\\ne" or (op in ("<", "\\le") and gap < 0) or (op in (">", "\\ge") and gap > 0)
    return f"{left}{op} {right}", truth


def rare(rng, deep=False):
    """Si conoscono segno e ordine dei quantili per sola monotonia e simmetria."""
    a, b = rng.sample(range(513, 1201) if deep else range(21, 421), 2)
    s, t = rng.choice((-1, 1)), rng.choice((-1, 1))

    def term(n, sign):
        """Le probabilità superiori arrotondate in doppia precisione valgono uno."""
        p = rf"1/10^{{{n}}}"
        return rf"\operatorname{{Probit}}({p if sign < 0 else '1-'+p})"

    x, y = term(a, s), term(b, t)
    # Il valore assoluto cresce con l'esponente. Nel caso della somma,
    # il segno coincide con quello della componente di modulo maggiore.
    specs = (
        (f"{x}^2", f"{y}^2", a > b),
        (f"{x}{y}", "0", s == t),
        (f"{x}+{y}", "0", (s if a > b else t) > 0),
        (f"({x}/{y})^2", "1", a > b),
    )
    left, right, greater = rng.choice(specs)
    op = rng.choice(("<", ">", "\\le", "\\ge"))
    return f"{left}{op} {right}", greater == (op in (">", "\\ge"))


def refined(rng):
    """Serie a termini positivi di Phi, bisezione per l'inverso.
    La normalizzazione usa Gauss-Legendre, senza le serie alternate
    e senza l'iterazione di Newton del risolutore. Si scartano
    soglie il cui ordine differisce alle due precisioni decimali.
    """
    k, j = rng.choice([n for n in range(4, 97) if n != 50]), rng.randint(-12, 12)
    mode = rng.randrange(3)
    digits = rng.randint(15, 32)
    sign = rng.choice((-1, 1))

    def evaluate(precision):
        with localcontext() as ctx:
            ctx.prec = precision
            x, y, t, p = Decimal(1), Decimal("0.5").sqrt(), Decimal("0.25"), Decimal(1)
            for _ in range(8):
                u, v = (x+y)/2, (x*y).sqrt()
                t -= p*(x-u)**2
                x, y, p = u, v, p*2
            norm = ((x+y)**2/(2*t)).sqrt()

            def cdf(x):
                square, term, total = x*x, Decimal(1), Decimal(1)
                for n in range(1, 4*precision):
                    term *= square/(2*n+1)
                    if total + term == total:
                        return Decimal("0.5") + x*(-square/2).exp()*total/norm
                    total += term
                raise ArithmeticError("Positive normal series did not settle")

            lo, hi, target = Decimal(-2), Decimal(2), Decimal(k)/100
            for _ in range(4*precision):
                mid = (lo+hi)/2
                if lo == mid or hi == mid:
                    break
                if cdf(mid) < target:
                    lo = mid
                else:
                    hi = mid
            q, z = (lo+hi)/2, cdf(Decimal(j)/8)
            val = (q**2, z*z, z*q)[mode]
            return round(val*10**digits) + sign

    target = evaluate(54)
    if evaluate(74) != target:
        return refined(rng)
    f = rf"\operatorname{{Probit}}({k}/100)"
    g = rf"\Phi({j}/8)"
    left = (f+"^2", g+"^2", f+g)[mode]
    right = f"{target}/10^{{{digits}}}"
    op = rng.choice(("<", ">", "\\le", "\\ge", "=", "\\ne"))
    truth = op == "\\ne" or (op in ("<", "\\le") and sign > 0) or (op in (">", "\\ge") and sign < 0)
    return f"{left}{op} {right}", truth


def extreme(rng):
    """erfc calcola direttamente la coda, anche quando il complemento
    arrotondato vale uno. Evitiamo soglie a meno di dieci parti su
    un miliardo, molto più dell'errore atteso dell'oracolo."""
    a = rng.randint(500, 3500)
    sign = rng.choice((-1, 1))
    u = a / 100
    tail = math.erfc(u / math.sqrt(2)) / 2
    exponent = -math.floor(math.log10(tail)) + rng.randint(2, 6)
    digits = round(tail * (10**exponent)) + rng.choice((-1, 1))
    target = float(Fraction(digits, 10**exponent))
    difference = tail - target
    assert target > 0 and abs(difference) > 1e-8 * tail
    x = f"({a*sign}/100)"
    q = f"{digits}/10^{{{exponent}}}"
    p = q if sign < 0 else f"(1-{q})"
    shift = rng.randint(-7, 7)
    factor = rng.choice((-9, -5, -2, 1, 2, 7))
    if rng.choice((True, False)):
        left = rf"({shift})+({factor})\Phi({x})"
        right = f"({shift})+({factor})({p})"
        gap = -sign * factor * difference
    else:
        left = rf"({shift})+({factor})\operatorname{{Probit}}({p})"
        right = f"({shift})+({factor}){x}"
        gap = sign * factor * difference
    if rng.choice((True, False)):
        left, right, gap = right, left, -gap
    op = rng.choice(["<", ">", "\\le", "\\ge"])
    return f"{left}{op} {right}", gap < 0 if op in ("<", "\\le") else gap > 0


def pi(rng):
    """Confronti stretti con soglie vicine. Per pi si usa Gauss-Legendre,
    senza le somme di arcotangenti impiegate dalle due implementazioni C."""
    with localcontext() as ctx:
        ctx.prec = 56
        x, y, t, p = Decimal(1), Decimal("0.5").sqrt(), Decimal("0.25"), Decimal(1)
        for _ in range(7):
            u, v = (x+y)/2, (x*y).sqrt()
            t -= p*(x-u)**2
            x, y, p = u, v, p*2
        z = (x+y)**2/(4*t)
        a, b = rng.randint(1, 7), rng.randint(-5, 5)
        c, d = rng.randint(1, 5), rng.randint(1, 6)
        left, value = rng.choice([
            (f"({a}\\pi+({b}))/({c}\\pi+{d})", (a*z+b)/(c*z+d)),
            (f"({a}+({b})\\sqrt{{\\pi/{d}}})/\\pi", (a+b*(z/d).sqrt())/z),
            (f"({a}\\sqrt{{\\pi}}+({b}))^2/{d}", (a*z.sqrt()+b)**2/d),
            (f"e^{{-\\pi/{a}}}\\sqrt{{\\pi}}", (-z/a).exp()*z.sqrt())
        ])
        scale = 10**rng.randint(6, 14)
        target = round(value*scale)+rng.choice([-1, 1])
        right = f"{target}/{scale}"
        gap = value*scale - target
        assert abs(gap) > Decimal("0.49")
        if rng.choice([True, False]):
            left, right, gap = right, left, -gap
        op = rng.choice(["<", ">", "\\le", "\\ge"])
        return f"{left}{op} {right}", gap < 0 if op in ("<", "\\le") else gap > 0


def inverse(rng):
    """Confronta l'integrale in x con il valore alla destra dell'uguale."""
    k, scale, d = rng.randint(1, 5), rng.choice([2, 3, 5, 7]), rng.randint(2, 6)
    error = rng.choice([0, 0, 1, -1])
    lhs = (rf"x^{{-{k}/{d}}}\frac{{x^{{n/{d}-1}}e^{{-x/{scale}}}}}"
           rf"{{{scale}^{{n/{d}}}\Gamma(n/{d})}}")
    rhs = rf"\frac{{\Gamma((n-{k})/{d})}}{{{scale}^{{{k}/{d}}}\Gamma(n/{d})}}"
    if error:
        rhs += f"{error:+d}"
    claim = rf"\forall n\in\mathbb{{R}}\ (n>{k}\implies\int_0^{{+\infty}}{lhs}\,dx={rhs})"
    comparisons = []
    for m in rng.sample(range(1, 7), 2):
        n = k + d*(m + 0.5)
        height = scale**(n/d)*math.gamma(n/d)
        target = math.gamma((n-k)/d)/(scale**(k/d)*math.gamma(n/d)) + error
        # x = scala t² elimina la singolarità. La coda residua è
        # dominata da un polinomio di grado al più 12 per exp(-t²).
        def integrand(t):
            x = scale*t*t
            return 2*scale*t*x**(-k/d)*(x**(n/d-1)*math.exp(-x/scale)/height)
        def integral(nodes):
            h = 9/nodes
            return h*math.fsum(integrand((j+0.5)*h) for j in range(nodes))
        value = integral(1024)
        assert abs(value - integral(2048)) < 1e-10
        gap = abs(target-value)
        assert gap < 1e-9 or gap > 0.9
        comparisons.append(gap < 1e-9)
    assert comparisons[0] == comparisons[1]
    return claim, comparisons[0]


def criterion(rng):
    """Genera esponenti affini crescenti o decrescenti, con tasso positivo."""
    r = rng.choice([-1, 1])*rng.randint(1, 6)
    k, d = rng.randint(1, 12), rng.randint(2, 6)
    degree, rate = rng.randint(1, 4), rng.randint(1, 7)
    c = rng.choice([-1, 1])*rng.randint(1, 9)
    right = k + rng.choice([0, 0, 1, -1])
    lhs = rf"{c}x^{{({r}n-{k})/{d}-1}}e^{{-{rate}x^{degree}}}"
    claim = rf"\forall n\in\mathbb{{R}}\ (\int_0^{{+\infty}}{lhs}\,dx\in\mathbb{{R}}\iff {r}n>{right})"
    # Poiché exp(-tasso x^grado) ha limite 1 all'origine,
    # l'ordine è quello della sola potenza. Entrambe le soglie sono
    # campionate anche all'estremo escluso, senza arrotondare.
    points = [Fraction(center + offset, r) for center in (k, right) for offset in (-1, 0, 1)]
    exact = all(((r*n-k)/d-1 > -1) == (r*n > right) for n in points)
    return claim, exact


def mellin_case(rng):
    """Un'unica osservazione casuale comune a tutti i fattori."""
    law = rng.choice(["Beta", "Gamma"])
    x = rng.choice("XYZU")
    formula, function = rng.choice([
        ("@^p", lambda t, p, k: t**p),
        ("@^p @^k", lambda t, p, k: t**p*t**k),
        ("@^p/@^k", lambda t, p, k: t**p/t**k),
        (r"\sqrt[3]{@^p}", lambda t, p, k: (t**p)**(1/3)),
        (r"\frac{1}{@^p}", lambda t, p, k: 1/t**p),
        ("3@^p-2@^{-k}", lambda t, p, k: 3*t**p-2*t**(-k)),
        ("(@^p)^k", lambda t, p, k: (t**p)**k),
    ])
    text = rf"\operatorname{{Mean}}_{{{x}\sim\operatorname{{{law}}}(a,b)}}({formula.replace('@', x)})"
    a = rng.uniform(5, 9)
    b = rng.uniform(5, 9)
    p = rng.uniform(-0.9, 1.2)
    k = rng.uniform(-0.9, 1.2)
    def quadrature(nodes):
        scale = (1 if law == "Beta" else 10)/nodes
        numerator, denominator = [], []
        for i in range(nodes):
            u = scale*(i+0.5)
            if law == "Beta":
                t, weight = u, u**(a-1)*(1-u)**(b-1)
            else:
                t, weight = b*u*u, u**(2*a-1)*math.exp(-u*u)
            numerator.append(function(t, p, k)*weight)
            denominator.append(weight)
        return math.fsum(numerator)/math.fsum(denominator)
    expected = quadrature(2048)
    assert math.isclose(expected, quadrature(1024), rel_tol=1e-9, abs_tol=1e-9)
    return text, dict(a=a, b=b, p=p, k=k), expected


def mellin_value(result, bindings):
    """Rilegge l'espressione certificata senza richiamare il motore."""
    words = iter(re.findall(r"\(|\)|[^\s()]+", result))
    def read():
        term = next(words)
        if term != "(":
            return bindings[term] if term in bindings else float(term)
        op = next(words)
        a = read()
        if op == "gamma":
            value = math.gamma(a)
        elif op == "neg":
            value = -a
        else:
            b = read()
            value = {"+": float.__add__, "-": float.__sub__, "*": float.__mul__,
                     "/": float.__truediv__, "^": float.__pow__}[op](a, b)
        assert next(words) == ")"
        return value
    value = read()
    assert next(words, None) is None
    return value


def check_mellin(engine, checker, work, seed, rng, count):
    """Esige la soluzione col certificato e valuta il risultato alla cieca."""
    cases = [mellin_case(rng) for _ in range(count)]
    tex, certs = work / "mellin.tex", work / "mellin.ck"
    tex.write_text("\\begin{enumerate}\n" + "".join(f"\\item $\\displaystyle {s}$\n" for s, _, _ in cases) + "\\end{enumerate}\n")
    run = subprocess.run([engine, "--certificates", str(certs), str(tex)], text=True, capture_output=True)
    (work / "mellin.log").write_text(run.stdout + run.stderr)
    proofs = re.findall(r"certificate mellin-mean\n.*?\nend\n", certs.read_text(), re.S)
    if run.returncode < 0 or len(proofs) != count or len(re.findall(r"^ *\d+\. SOLVED", run.stdout, re.M)) != count:
        raise SystemExit(f"Incomplete run for seed {seed}: {len(proofs)}/{count}")
    for i, (proof, (text, bindings, expected)) in enumerate(zip(proofs, cases), 1):
        result = re.search(r"\nresult (.*)\n", proof)[1]
        actual = mellin_value(result, bindings)
        if not math.isclose(actual, expected, rel_tol=1e-9, abs_tol=1e-9):
            raise SystemExit(f"BUG item {i}: {text} {bindings} expected {expected} got {actual}")
        verify(checker, work, proof, i)
    print(f"Seed {seed}: {count} solved and numerically matched, {count} originals accepted and {2*count} altered certificates not accepted.")


def verify(checker, work, proof, index):
    """Cambia l'esito e un dato della dimostrazione indipendentemente."""
    flip = "result false" if "result true\n" in proof else "result true"
    outcome = re.sub(r"result (true|false)", flip, proof)
    if proof.startswith("certificate mellin-mean\n"):
        outcome = re.sub(r"\nresult .*\n", "\nresult 0\n", proof)
        changed = re.sub(r"\npositive .*\n", "\npositive 0\n", proof, count=1)
    elif "\ncriterion " in proof:
        outcome = re.sub(r"\ncriterion .*\n", "\ncriterion 1 1 1\n", proof)
        changed = re.sub(r"\(\/ \d+ \d+\)\nend\n", "0\nend\n", proof)
    elif proof.startswith("certificate gamma-integral\n"):
        outcome = re.sub(r"\nvalue .*\n", "\nvalue 0\n", proof)
        changed = re.sub(r"\nlower n \d+\n", "\n", proof)
    elif proof.startswith("certificate normal-comparison\nversion 4\n"):
        upper = re.findall(r"^bound (-?\d+) (\d+)$", proof, re.M)[1]
        changed = re.sub(r"^bound (-?\d+) (\d+)$", f"bound {int(upper[0])+1} {upper[1]}", proof, count=1, flags=re.M)
    elif proof.startswith("certificate normal-comparison\nversion 3\n"):
        # L'estremo inferiore supera il superiore, che si lascia intatto.
        upper = re.findall(r"^bound (-?\d+) (\d+) ", proof, re.M)[1]
        changed = re.sub(r"^bound -?\d+ \d+ ", f"bound {int(upper[0])+1} {upper[1]} ", proof, count=1, flags=re.M)
    elif proof.startswith("certificate gaussian-interval\n"):
        changed = re.sub(r"^lower (-?\d+) ", lambda m: f"lower {int(m[1])+1} ", proof, flags=re.M)
    elif "endpoint " in proof:
        changed = re.sub(r"endpoint (-?\d+)\n", lambda m: f"endpoint {int(m[1])+1}\n", proof)
    else:
        changed = re.sub(r"order (-?\d+)\n", lambda m: f"order {-int(m[1]) or 1}\n", proof)
    for label, cert in (("original", proof), ("outcome", outcome), ("data", changed)):
        path = work / f"{index}-{label}.ck"
        path.write_text(cert)
        run = subprocess.run([checker, str(path)], capture_output=True, text=True)
        accepted = "Summary: 1 certificates accepted, 0 not." in run.stdout
        if run.returncode < 0 or "Summary:" not in run.stdout or accepted != (label == "original"):
            raise SystemExit(f"BUG {path}: {run.stdout} {run.stderr}")


def main():
    """Controlla i verdetti e distingue i confronti rimasti aperti."""
    engine, checker, seed, count, folder = sys.argv[1:6]
    work = Path(folder)
    work.mkdir(parents=True, exist_ok=True)
    rng = random.Random(int(seed))
    if len(sys.argv) >= 7 and sys.argv[6] == "mellin":
        return check_mellin(engine, checker, work, seed, rng, int(count))
    kinds = {"ray": ray, "normal": normal, "pi": pi, "inverse": inverse, "criterion": criterion}
    if len(sys.argv)>=7 and sys.argv[6]=="extreme":
        kinds["extreme"] = extreme
    if len(sys.argv)>=7 and sys.argv[6]=="nonlinear":
        kinds["nonlinear"] = nonlinear
    if len(sys.argv)>=7 and sys.argv[6]=="segment":
        kinds["segment"] = lambda rng: ray(rng, True)
    if len(sys.argv)>=7 and sys.argv[6]=="rare":
        kinds["rare"] = rare
    if len(sys.argv)>=7 and sys.argv[6]=="deep":
        kinds["deep"] = lambda rng: rare(rng, True)
    if len(sys.argv)>=7 and sys.argv[6]=="refined":
        kinds["refined"] = refined
    families = list(kinds.values()) if len(sys.argv) < 7 else [kinds[sys.argv[6]]]
    cases = [rng.choice(families)(rng) for _ in range(int(count))]
    tex = work / "normal.tex"
    tex.write_text("\\begin{enumerate}\n" + "".join(f"\\item $\\displaystyle {s}$\n" for s, _ in cases) + "\\end{enumerate}\n")
    certs = work / "normal.ck"
    run = subprocess.run([engine, "--certificates", str(certs), str(tex)], text=True, capture_output=True)
    (work / "normal.log").write_text(run.stdout + run.stderr)
    results = re.findall(r"^ *\d+\. (PROVED|FALSE|NOT PROVED|UNSUPPORTED)", run.stdout, re.M)
    if len(results) != len(cases) or run.returncode < 0:
        raise SystemExit(f"Incomplete run for seed {seed}")
    for i, (result, (text, truth)) in enumerate(zip(results, cases), 1):
        if result == ("FALSE" if truth else "PROVED"):
            raise SystemExit(f"BUG item {i}: {result} {text}")
    proofs = re.findall(r"certificate (?:gaussian-ray|gaussian-interval|normal-comparison|constant-order|gamma-integral)\n.*?\nend\n", certs.read_text(), re.S)
    for i, proof in enumerate(proofs, 1):
        verify(checker, work, proof, i)
    n, m = results.count("PROVED"), results.count("FALSE")
    if {"extreme", "nonlinear", "segment", "rare", "deep", "refined"}.intersection(kinds) and len(proofs)!=n+m:
        raise SystemExit(f"BUG {seed}: {n+m} conclusions but {len(proofs)} certificates")
    print(f"Seed {seed}: {n} proved, {m} refuted, {len(cases)-m-n} undecided, {len(proofs)} originals accepted and {2*len(proofs)} altered certificates not accepted.")


if __name__ == "__main__":
    main()
