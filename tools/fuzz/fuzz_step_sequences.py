"""Enunciati casuali su successioni definite passo per passo (capitolo 451).

Uso: python3 -I fuzz_step_sequences.py <motore> <checker> <seme> <numero> <cartella>

Ogni enunciato dichiara qualche costante, qualche funzione e una, due o tre
successioni con regole a uno o due passi, con stadi intermedi come in Runge e
Kutta, su un insieme finito di indici o su tutto \\mathbb{N}. La tesi confronta
i termini con cifre giuste o guaste, o ne chiede il valore. Una parte delle
premesse è rotta apposta: un termine usato prima di essere definito, o definito
due volte, o una divisione per zero a metà strada.

L'oracolo non conosce il motore: calcola con le frazioni di Python finché sono
corte, poi con decimali di 150 cifre, e non si pronuncia quando un confronto o
un arrotondamento si decide oltre la cinquantesima cifra.

Stampa BUG se un verdetto contraddice l'oracolo, se una premessa rotta riceve
un verdetto, o se il verificatore accetta un certificato rovinato.
"""
import random
import re
import subprocess
import sys
from decimal import Decimal, Overflow, getcontext
from fractions import Fraction
from pathlib import Path

getcontext().prec = 150
getcontext().Emax = 10**6
TINY = Decimal(10)**-50
PI = Decimal("3.14159265358979323846264338327950288419716939937510582097494459230781640628620899"
             "8628034825342117067982148086513282306647093844609550582231725359408128481")


class Undefined(Exception):
    """Un'operazione senza significato, o un termine non ancora definito."""


class Unsure(Exception):
    """Le cifre non bastano, o i numeri sono troppo grandi."""


# --- Numeri: una Fraction corta oppure un Decimal.

def dec(x):
    return x if isinstance(x, Decimal) else Decimal(x.numerator)/Decimal(x.denominator)


def short(x):
    if isinstance(x, Fraction) and max(x.numerator.bit_length(), x.denominator.bit_length()) > 3000:
        x = dec(x)
    if isinstance(x, Decimal) and x and abs(x.adjusted()) > 400:
        raise Unsure
    return x


def pair(a, b):
    return (a, b) if isinstance(a, Fraction) and isinstance(b, Fraction) else (dec(a), dec(b))


def sign(x):
    """Il segno di x; un decimale minuscolo può essere uno zero."""
    if isinstance(x, Decimal) and abs(x) < TINY:
        raise Unsure
    return (x > 0)-(x < 0)


def sine(x, shift):
    x = dec(x)+shift*PI/2
    x -= 2*PI*(x/(2*PI)).to_integral_value()
    total = term = x
    k = 1
    while abs(term) > Decimal(10)**-140:
        term = -term*x*x/((k+1)*(k+2))
        k += 2
        total += term
    return total


def arctan(x):
    x = dec(x)
    for _ in range(8):
        x = x/(1+(1+x*x).sqrt())
    total, term, k = x, x, 1
    while abs(term) > Decimal(10)**-140:
        term = -term*x*x
        k += 2
        total += term/k
    return total*256


def function(name, x):
    if name == "\\sin":
        return sine(x, 0)
    if name == "\\cos":
        return sine(x, 1)
    if name == "\\arctan":
        return arctan(x)
    if name == "\\exp":
        if abs(x) > 500:
            raise Unsure
        return dec(x).exp()
    if name == "|":
        return abs(x)
    if name == "\\sqrt":
        if sign(x) < 0:
            raise Undefined
        return dec(x).sqrt()
    if sign(x) <= 0:
        raise Undefined
    return dec(x).ln()


def significant(x, digits):
    """x con digits cifre significative, i pareggi alla cifra pari, come Fraction."""
    if not sign(x):
        return Fraction(0)
    q = dec(abs(x)).adjusted()-digits+1
    y = abs(x)*(Fraction(10)**-q if isinstance(x, Fraction) else Decimal(10)**-q)
    n = int(y)
    rest = y-n-(Fraction(1, 2) if isinstance(y, Fraction) else Decimal("0.5"))
    if isinstance(y, Decimal) and (abs(rest) < TINY or abs(y-y.to_integral_value()) < TINY):
        raise Unsure
    n += rest > 0 or rest == 0 and n % 2
    return Fraction(n)*Fraction(10)**q*(-1 if x < 0 else 1)


def nearest(x, places):
    """x arrotondato, i pareggi lontano da zero, come Fraction."""
    y = abs(x)*(Fraction(10)**places if isinstance(x, Fraction) else Decimal(10)**places)+(Fraction(1, 2) if isinstance(x, Fraction) else Decimal("0.5"))
    if isinstance(y, Decimal) and (y.adjusted() > 60 or abs(y-y.to_integral_value()) < TINY):
        raise Unsure
    return Fraction(int(y))/Fraction(10)**places*(-1 if x < 0 else 1)


# --- Espressioni: ("num", testo), ("name", x), ("term", x, relativo, k), ("index",),
# ("+", a, b), ..., ("^", a, k), ("fun", nome, a), ("call", f, argomenti), ("round", a, k),
# ("sig", a, k).

class Run:
    """Le definizioni eseguite: i termini calcolati e la posizione corrente."""

    def __init__(self, functions):
        self.functions, self.terms, self.n = functions, {}, 0

    def value(self, t, bound=None):
        op = t[0]
        if op == "num":
            return Fraction(t[1])
        if op == "pi":
            return PI
        if op == "name":
            if bound and t[1] in bound:
                return bound[t[1]]
            return self.at(t[1], 0)
        if op == "index":
            return Fraction(self.n)
        if op == "term":
            return self.at(t[1], t[3]+(self.n if t[2] else 0))
        if op == "fun":
            return short(function(t[1], self.value(t[2], bound)))
        if op == "round":
            return nearest(self.value(t[1], bound), t[2])
        if op == "sig":
            return significant(self.value(t[1], bound), t[2])
        if op == "call":
            names, body = self.functions[t[1]]
            return self.value(body, dict(zip(names, [self.value(a, bound) for a in t[2]])))
        if op == "neg":
            return -self.value(t[1], bound)
        a = self.value(t[1], bound)
        if op == "^":
            return short(a**t[2])
        a, b = pair(a, self.value(t[2], bound))
        if op == "/":
            if not sign(b):
                raise Undefined
            return short(a/b)
        return short(a+b if op == "+" else a-b if op == "-" else a*b)

    def at(self, name, k):
        if (name, k) not in self.terms:
            raise Undefined
        return self.terms[name, k]


LEVEL = {"+": 1, "-": 1, "neg": 1, "*": 2, "/": 4, "^": 3}


def tex(t, level=0):
    op = t[0]
    if op == "num":
        s = t[1]
    elif op == "pi":
        s = "\\pi"
    elif op == "name":
        s = t[1]
    elif op == "index":
        s = "n"
    elif op == "term":
        s = f"{t[1]}_{{{'n' if t[2] else ''}{('+' if t[2] and t[3] > 0 else '')+str(t[3]) if t[3] or not t[2] else ''}}}"
    elif op == "fun":
        s = f"|{tex(t[2])}|" if t[1] == "|" else f"\\sqrt{{{tex(t[2])}}}" if t[1] == "\\sqrt" else \
            f"e^{{{tex(t[2])}}}" if t[1] == "\\exp" and len(tex(t[2])) % 2 else f"{t[1]}({tex(t[2])})"
    elif op == "round":
        s = f"\\operatorname{{round}}({tex(t[1])},{t[2]})"
    elif op == "sig":
        s = f"\\operatorname{{Sig}}_{{{t[2]}}}({tex(t[1])})"
    elif op == "call":
        s = f"{t[1]}({','.join(map(tex, t[2]))})"
    elif op == "/":
        s = f"\\frac{{{tex(t[1])}}}{{{tex(t[2])}}}"
    elif op == "neg":
        s = "-"+tex(t[1], 2)
    elif op == "^":
        s = f"{tex(t[1], 5)}^{{{t[2]}}}"
    elif op == "*":
        a, b = tex(t[1], 2), tex(t[2], 3)
        # Un numero dopo un altro fattore, o prima di una frazione, vuole il punto;
        # dopo un comando, una lettera ne cambierebbe il nome.
        dot = b[0].isdigit() or (a[-1].isdigit() and b.startswith("\\frac")) or a.endswith("|") or b[0] == "|"
        s = a+(" \\cdot " if dot else " " if re.search(r"\\[a-z]+$", a) and b[0].isalpha() else "")+b
    else:
        s = tex(t[1], 1)+(" + " if op == "+" else " - ")+tex(t[2], 2)
    tight = LEVEL.get(op, 9)
    if op == "/" and level == 5 or tight < level or op == "fun" and level == 5 and s.startswith("e^"):
        s = f"({s})"
    return s


def fixed(t, names):
    """Vero se t non dipende da termini, indici o parametri."""
    if t[0] in ("term", "index", "call") or t[0] == "name" and t[1] in names:
        return False
    return all(fixed(x, names) for x in t[1:] if isinstance(x, tuple))


def partial(t, names=()):
    """Vero se la forma dell'espressione può non avere senso a un altro passo."""
    if t[0] == "/" and not fixed(t[2], names) or \
            t[0] == "fun" and t[1] in ("\\sqrt", "\\ln") and not fixed(t[2], names):
        return True
    return any(partial(x, names) for x in (t[2] if t[0] == "call" else t[1:]) if isinstance(x, tuple))


# --- La scelta dei problemi.

def number(rng):
    return ("num", rng.choice(["1", "2", "3", "5", "0.1", "0.05", "0.25", "0.3", "1.5", "7"]))


def expression(rng, atoms, functions, depth):
    if depth == 0 or rng.random() < .15:
        return rng.choice(atoms) if rng.random() < .75 else number(rng)
    again = lambda d=depth-1: expression(rng, atoms, functions, d)
    r = rng.random()
    if r < .25:
        return ("+", again(), again())
    if r < .42:
        return ("-", again(), again())
    if r < .62:
        return ("*", again(), again())
    if r < .72:
        return ("/", again(), number(rng) if rng.random() < .5 else ("+", ("num", "1"), ("^", again(0), 2)) if rng.random() < .7 else again(0))
    if r < .80:
        return ("^", again(0), rng.choice([2, 2, 3]))
    if r < .84:
        return (rng.choice(["round", "sig"]), again(), rng.choice([1, 2, 4, 6]))
    if r < .94 or not functions:
        name = rng.choice(["\\sin", "\\cos", "\\exp", "\\arctan", "\\sqrt", "\\ln", "|"])
        a = again()
        if name == "\\exp":
            a = ("neg", ("^", a, 2)) if rng.random() < .5 else ("*", ("num", "0.1"), a)
        if name in ("\\sqrt", "\\ln") and rng.random() < .8:
            a = ("+", ("num", "1"), ("^", a, 2))
        return ("fun", name, a)
    f, (names, _) = rng.choice(sorted(functions.items()))
    return ("call", f, [again(0) for _ in names])


def decimal(x, places):
    """La scrittura di una Fraction con un numero dato di cifre dopo la virgola."""
    n = abs(x)*10**places
    assert n.denominator == 1
    s = str(n.numerator).rjust(places+1, "0")
    return ("-" if x < 0 else "")+(s[:-places]+"."+s[-places:] if places else s)


def problem(rng):
    """Ritorna (testo della premessa, tesi, verità, risposta attesa, parziale). La
    verità è True, False, None (premessa rotta) o "?" se l'oracolo non decide."""
    letters = list("abcdfghkpqruvwxyzF")+["\\alpha", "\\lambda", "\\mu"]
    rng.shuffle(letters)
    functions, parts, order, atoms = {}, [], [], []
    for _ in range(rng.choice([0, 1, 1, 2])):
        c = next(x for x in letters if x not in "fgF")
        letters.remove(c)
        t = expression(rng, atoms or [number(rng)], functions, 1)
        order.append((c, 0, 0, 0, t))
        parts.append(f"{c} = {tex(t)}")
        atoms.append(("name", c))
    if rng.random() < .1:
        atoms.append(("pi",))
    for name in rng.sample([x for x in "fgF" if x in letters], rng.choice([0, 1, 1, 2])):
        names = rng.sample("xyts", rng.choice([1, 2]))
        body = expression(rng, atoms+[("name", x) for x in names]*2, functions, 2)
        functions[name] = (names, body)
        head = f"({','.join(names)})" if len(names) > 1 else names[0]
        parts.append(f"{name} = ({head} \\mapsto {tex(body)})")
    letters = [x for x in letters if x not in "fgF"]
    states = [letters.pop() for _ in range(rng.choice([1, 1, 2, 3]))]
    back = rng.random() < .25
    first = 1 if back else rng.choice([0, 0, 1])
    infinite = rng.random() < .3 and first < 2
    last = 10**9 if infinite else first+rng.choice([0, 1, 2, 3, 5, 8, 15])
    initial, rules, known, settled = [], [], list(atoms), []
    for s in states:
        for k in range(first-back, first+1):
            t = number(rng) if rng.random() < .8 else expression(rng, atoms+settled or [number(rng)], functions, 1)
            initial.append((s, k, 0, 0, t))
            settled.append(("term", s, False, k))
        known.append(("term", s, True, 0))
        if back:
            known.append(("term", s, True, -1))
    if rng.random() < .3:
        known.append(("index",))
    fresh = []
    for _ in range(rng.choice([0, 0, 1, 2])):
        k = letters.pop()
        rules.append((k, 0, first, last, expression(rng, known+fresh, functions, 2)))
        fresh.append(("term", k, True, 0))
    for i, s in enumerate(states):
        t = expression(rng, known+fresh*2, functions, rng.choice([1, 2, 2, 3]))
        if rng.random() < .4:
            t = ("+", ("term", s, True, 0), ("*", ("num", "0.1"), t))
        rules.append((s, 1, first, last, t))
        if rng.random() < .3:
            known.append(("term", s, True, 1))
    # Le premesse rotte.
    broken = rng.random()
    if broken < .05 and fresh:
        rules.append(rules.pop(0))
    elif broken < .10:
        initial.append((states[0], first+1 if rng.random() < .5 or infinite else last+1, 0, 0, number(rng)))
    order += initial
    start = [f"{s}_{{{k}}} = {tex(t)}" for s, k, _, _, t in initial]
    where = "\\mathbb{N}"+("_{0}" if first == 0 else "") if infinite else \
        "\\{"+(f"{first}, \\ldots, {last}" if last > first+1 or (last > first and rng.random() < .5) else ", ".join(map(str, range(first, last+1))))+"\\}"
    body = " \\land ".join(f"{s}_{{n{'+1' if d else ''}}} = {tex(t)}" for s, d, _, _, t in rules)
    loop = f"\\forall n \\in {where}\\ ({body})"
    late = rng.random() < .1
    parts += [loop]+start if late else start+[loop]
    premise = " \\land ".join(parts)

    # L'esecuzione: due definizioni dello stesso termine, o un termine che manca.
    reach = first+rng.choice([1, 2, 4, 7]) if infinite else last+1
    run, truth = Run(functions), True
    try:
        seen = {}
        for s, k, _, _, _ in initial:
            if (s, k) in seen or any(r[0] == s and r[2]+r[1] <= k <= r[3]+r[1] for r in rules):
                raise Undefined
            seen[s, k] = 1
        for s, k, _, _, t in order:
            run.terms[s, k] = run.value(t)
        for n in range(first, min(last, reach)+1):
            run.n = n
            for s, d, _, _, t in rules:
                run.terms[s, n+d] = run.value(t)
    except Undefined:
        truth = None
    except (Unsure, Overflow, OverflowError):
        truth = "?"
    names = [s for s in states]+[k[1] for k in fresh]
    goals, answer = [], None
    ask = rng.random() < .3
    count = rng.choice([1, 1, 2, 3])
    values = []
    for _ in range(count):
        s = rng.choice(names)
        k = rng.randint(first, reach-(s not in states))
        x = ("term", s, False, k)
        if rng.random() < .2:
            x = expression(rng, [x]+atoms, functions, 1)
        places = rng.choice([0, 1, 3, 6, 9, 12])
        wrong = False
        try:
            v = run.value(x) if truth is True else Fraction(1)
            near = nearest(v, places)
        except Undefined:
            truth, near = None, Fraction(1)
        except (Unsure, Overflow, OverflowError):
            truth, near, v = "?", Fraction(1), Fraction(1)
        if ask:
            goals.append(("round", x, places))
            values.append(decimal(near, places))
            continue
        r = rng.random()
        unit = Fraction(1, 10**places)
        if r < .55:
            wrong = rng.random() < .4
            text = decimal(near+(rng.choice([-1, 1])*unit if wrong else 0), places)
            goals.append(f"{tex(('round', x, places))} = {text}")
        else:
            c = near+rng.choice([-2, -1, 1, 2])*unit
            rel = rng.choice(["<", ">", "\\le", "\\ge", "\\ne"])
            holds = {"<": v < c if isinstance(v, Fraction) else v < dec(c)}.get("<") if truth is True else True
            holds = holds if rel in ("<", "\\le") else True if rel == "\\ne" else not holds
            wrong = not holds
            goals.append(f"{tex(x)} {rel} {decimal(c, places)}")
        if wrong and truth is True:
            truth = False
    if ask:
        goal = tex(goals[0]) if count == 1 else "("+", ".join(map(tex, goals))+")"
        answer = values[0] if count == 1 else "("+", ".join(values)+")"
    else:
        goal = " \\land ".join(goals)
    unsafe = infinite and (any(partial(r[4]) for r in rules) or any(partial(b, names) for names, b in functions.values()))
    return premise, goal, truth, answer, unsafe


def certificate(source, answer, bits, last):
    field = lambda k, s: f"{k} {len(s.encode())} {s.encode().hex()}\n"
    return f"certificate step-sequences\nversion 1\n{field('source', source)}{field('answer', answer)}bits {bits}\nlast {last}\nend\n"


def accepted(checker, path, text):
    path.write_text(text)
    return "ACCEPTED" in subprocess.run([checker, str(path)], text=True, capture_output=True).stdout


def main():
    engine, checker, seed, count, folder = sys.argv[1:]
    work, rng = Path(folder), random.Random(int(seed))
    work.mkdir(parents=True, exist_ok=True)
    data = [problem(rng) for _ in range(int(count))]
    tex_file, proof_file, forged = work/"steps.tex", work/"steps.cert", work/"forged.cert"
    source = [f"{p} \\implies {g}" for p, g, *_ in data]
    tex_file.write_text("\\begin{enumerate}\n"+"".join(f"\\item $\\displaystyle {s}$\n" for s in source)+"\\end{enumerate}\n")
    run = subprocess.run([engine, "--certificates", str(proof_file), str(tex_file)], text=True, capture_output=True)
    (work/"steps.log").write_text(run.stdout+run.stderr)
    verdict = {int(k): (v, rest) for k, v, rest in re.findall(r"^ *(\d+)\. (PROVED|FALSE|SOLVED|NOT PROVED|UNSUPPORTED)(.*)$", run.stdout, re.M)}
    if run.returncode < 0 or len(verdict) != len(data):
        raise SystemExit(f"BUG: incomplete run for seed {seed}: {len(verdict)}/{len(data)}, exit {run.returncode}")
    bugs = open_ = blank = 0
    if "did not pass the independent check" in run.stdout+run.stderr:
        print(f"BUG: the checker rejected a certificate of the engine for seed {seed}")
        bugs += 1
    decided = [k for k in sorted(verdict) if verdict[k][0] in ("PROVED", "FALSE", "SOLVED")]
    texts = re.findall(r"^certificate .*?\nend\n", proof_file.read_text(), re.S | re.M)
    if len(texts) != len(decided):
        raise SystemExit(f"BUG: {len(decided)} verdicts and {len(texts)} certificates for seed {seed}")
    tally, tried, passed = {}, 0, 0
    for k, text in zip(decided, texts):
        premise, goal, truth, answer, unsafe = data[k-1]
        v, rest = verdict[k]
        if truth is None and not (unsafe and v == "PROVED"):
            print(f"BUG: a verdict {v} on a broken premise {k}: {source[k-1]}")
            bugs += 1
        elif unsafe and v != "PROVED":
            print(f"BUG: {v} although a rule on every index may be undefined {k}: {source[k-1]}")
            bugs += 1
        elif truth in (True, False) and (v == "SOLVED") != (answer is not None) or v == "PROVED" and truth is False or v == "FALSE" and truth is True:
            print(f"BUG: {v} against the oracle {k}: {source[k-1]}")
            bugs += 1
        elif answer is not None and truth is True and not rest.rstrip().endswith(" "+answer):
            print(f"BUG: {rest} instead of {answer} {k}: {source[k-1]}")
            bugs += 1
        blank += truth == "?"
        # I certificati rovinati: la risposta opposta, una cifra cambiata, un'altra tesi.
        bits, last = re.search(r"\nbits (\d+)\nlast (\d+)\n", text).groups()
        wrong = []
        if v == "SOLVED":
            shown = bytes.fromhex(re.search(r"\nanswer \d+ ([0-9a-f]+)", text)[1]).decode()
            at = rng.choice([i for i, c in enumerate(shown) if c.isdigit()])
            wrong = [(source[k-1], shown[:at]+str((int(shown[at])+rng.randint(1, 9)) % 10)+shown[at+1:]), (source[k-1], "true")]
        else:
            wrong = [(source[k-1], "false" if v == "PROVED" else "true")]
            if v == "PROVED" and " = " in goal:
                head, tail = goal.rsplit(" = ", 1)
                spots = [i for i, c in enumerate(tail) if c.isdigit()]
                at = rng.choice(spots[:max(1, len(spots)-tail.count("\\land"))])
                if "\\land" not in tail:
                    wrong.append((f"{premise} \\implies {head} = {tail[:at]}{(int(tail[at])+rng.randint(1, 9)) % 10}{tail[at+1:]}", "true"))
        for s, a in wrong:
            tried += 1
            if accepted(checker, forged, certificate(s, a, rng.choice([bits, "64", "384"]), last)):
                print(f"BUG: a forged certificate passed with answer {a}: {s}")
                passed += 1
    for k, (v, _) in verdict.items():
        tally[v] = tally.get(v, 0)+1
        truth = data[k-1][2]
        if v in ("NOT PROVED", "UNSUPPORTED") and truth in (True, False) and not data[k-1][4]:
            open_ += 1
            print(f"open {k} {v} ({truth}): {source[k-1]}")
    bugs += passed
    print(f"seed {seed}: {len(data)} statements, "+", ".join(f"{v} {tally[v]}" for v in sorted(tally))+
          f"; {open_} open, {sum(d[2] is None for d in data)} broken, {blank} beyond the oracle; {tried} forged certificates, {passed} accepted; {bugs} BUG")
    return bugs > 0


if __name__ == "__main__":
    sys.exit(main())
