#!/usr/bin/env python3
"""Condizioni periodiche con una misura qualsiasi delle fasi (capitoli 270-272).

Uso: python3 -I tools/fuzz/fuzz_period.py <motore> <checker> <seme> <quanti> <cartella> [famiglia] [secondi]

famiglia: scale (fasi r_i w x + b_i, w irrazionale), centre (fasi in |x - c|),
high (frequenze alte), mixed (frequenze senza misura comune), all.

Per ogni richiesta {x in R | C} si confrontano C e la risposta scritta, letti
da un lettore LaTeX di questo file e calcolati in virgola mobile, in punti a
caso, negli estremi scritti e ai loro lati. Gli estremi provano l'inclusione:
li' la differenza dei membri e' zero a meno dell'errore di calcolo, e decide
il verso del confronto. Poi si altera la risposta dentro il certificato: se
l'alterazione cambia l'insieme, il checker deve respingerla.

BUG: il motore ha scritto un insieme sbagliato, o il checker ha accettato una
risposta falsa. I file prodotti vanno nella cartella data, fuori dal deposito.
"""
import math
import os
import random
import re
import subprocess
import sys

TOL = 1e-9
SPAN = 40          # valori provati per un indice intero
FUNCTIONS = {"sin", "cos", "tan", "cot", "arcsin", "arccos", "arctan", "ln"}


class Undefined(Exception):
    """Un'espressione senza valore: il confronto che la contiene e' falso."""


class Reader:
    """Lettore LaTeX: produce tuple (operatore, argomenti...)."""

    def __init__(self, text):
        text = re.sub(r"\\left|\\right|\\displaystyle|\\[,;!: ]", " ", text)
        self.t = re.findall(r"\\[a-zA-Z]+|\d+|[a-zA-Z]|\\.|\S", text)
        self.i = 0

    def peek(self, k=0):
        return self.t[self.i + k] if self.i + k < len(self.t) else ""

    def next(self):
        self.i += 1
        return self.t[self.i - 1]

    def take(self, word):
        if self.peek() != word:
            return False
        self.i += 1
        return True

    def need(self, word):
        if not self.take(word):
            raise SyntaxError(f"expected {word}, found {self.peek()!r} at {self.i}: {' '.join(self.t)[:200]}")

    def group(self):
        if self.take("{"):
            value = self.sum()
            self.need("}")
            return value
        return self.factor()

    def factor(self):
        c = self.next()
        if c.isdigit():
            value = ("num", float(c))
        elif c == "\\pi":
            value = ("num", math.pi)
        elif c == "\\infty":
            value = ("num", math.inf)
        elif c == "(":
            value = self.sum()
            self.need(")")
        elif c == "|":
            value = ("abs", self.sum())
            self.need("|")
        elif c in ("\\frac", "\\dfrac", "\\tfrac"):
            a = self.group()
            value = ("/", a, self.group())
        elif c == "\\sqrt":
            degree = None
            if self.take("["):
                degree = self.sum()
                self.need("]")
            value = ("sqrt", self.group()) if degree is None else ("root", degree, self.group())
        elif c[0] == "\\" and c[1:] in FUNCTIONS:
            power = self.group() if self.take("^") else None
            if self.peek() == "(":
                self.next()
                a = self.sum()
                self.need(")")
            elif self.peek() == "|":
                a = self.factor()
            else:
                a = self.bare()
            value = (c[1:], a)
            return ("^", value, power) if power else value
        elif c == "r" and self.peek() == "_":
            self.next()
            self.need("{")
            value = ("var", "r" + self.next())
            self.need("}")
        elif len(c) == 1 and c.isalpha():
            value = ("num", math.e) if c == "e" else ("var", c)
        else:
            raise SyntaxError(f"unexpected {c!r}")
        return ("^", value, self.group()) if self.take("^") else value

    def starts(self):
        c = self.peek()
        return bool(c) and (c[0].isalnum() or c in "({|" or c[0] == "\\" and c[1:] in FUNCTIONS | {"pi", "frac", "sqrt", "cdot"})

    def bare(self):
        """Argomento senza parentesi: un prodotto che finisce alla prossima funzione."""
        value = self.factor()
        while self.starts() and self.peek()[1:] not in FUNCTIONS and self.peek() not in "(|":
            value = ("*", value, self.factor())
        return value

    def product(self):
        value = self.factor()
        while True:
            if self.take("/"):
                value = ("/", value, self.factor())
            elif self.take("\\cdot"):
                value = ("*", value, self.factor())
            elif self.starts() and not (self.peek() == "|" and self.bars):
                value = ("*", value, self.factor())
            else:
                return value

    bars = False

    def sum(self):
        outer, self.bars = self.bars, self.t[self.i - 1] == "|" if self.i else False
        negative = not self.take("+") and self.take("-")
        value = self.product()
        if negative:
            value = ("-", ("num", 0.0), value)
        while self.peek() in ("+", "-"):
            value = (self.next(), value, self.product())
        self.bars = outer
        return value

    RELATIONS = {"<": "<", ">": ">", "\\le": "<=", "\\leq": "<=", "\\ge": ">=", "\\geq": ">=", "=": "=", "\\neq": "!=", "\\ne": "!="}

    def unit(self):
        if self.take("\\exists"):
            letter = self.next()
            self.need("\\in")
            self.need("\\mathbb")
            self.need("{")
            domain = self.next()
            self.need("}")
            if self.take("_"):
                self.group()
                domain = "N0"
            return ("exists", letter, domain, self.unit())
        if self.peek() == "(":
            mark = self.i
            try:
                self.next()
                value = self.formula()
                self.need(")")
                if self.peek() in ("", ")", "\\land", "\\lor", "\\iff", "\\implies"):
                    return value
            except SyntaxError:
                pass
            self.i = mark
        left, chain = self.sum(), None
        while self.peek() in self.RELATIONS:
            relation = self.RELATIONS[self.next()]
            right = self.sum()
            one = (relation, left, right)
            chain = ("and", chain, one) if chain else one
            left = right
        if chain is None:
            raise SyntaxError("a comparison is missing")
        return chain

    def formula(self):
        value = self.conjunction()
        while self.take("\\lor"):
            value = ("or", value, self.conjunction())
        return value

    def conjunction(self):
        value = self.unit()
        while self.take("\\land"):
            value = ("and", value, self.unit())
        return value


def number(n, env):
    op = n[0]
    if op == "num":
        return n[1]
    if op == "var":
        return env[n[1]]
    a = number(n[1], env)
    if op in "+-*/^" or op == "root":
        b = number(n[2], env)
        if op == "+":
            return a + b
        if op == "-":
            return a - b
        if op == "*":
            return a * b
        if op == "/":
            if abs(b) < TOL:
                raise Undefined
            return a / b
        if op == "root":
            return math.copysign(abs(b) ** (1 / a), b)
        return a ** (int(b) if b == int(b) else b)
    if op in ("tan", "cot"):
        top, bottom = (math.sin(a), math.cos(a)) if op == "tan" else (math.cos(a), math.sin(a))
        if abs(bottom) < TOL:
            raise Undefined
        return top / bottom
    if op == "sqrt":
        if a < -TOL:
            raise Undefined
        return math.sqrt(max(a, 0.0))
    if op == "abs":
        return abs(a)
    if op in ("arcsin", "arccos"):
        return {"arcsin": math.asin, "arccos": math.acos}[op](min(1.0, max(-1.0, a)))
    return {"sin": math.sin, "cos": math.cos, "arctan": math.atan, "ln": math.log}[op](a)


def mentions(n, letter):
    return isinstance(n, tuple) and (n[:2] == ("var", letter) or any(mentions(c, letter) for c in n[1:]))


def conjuncts(f):
    if f[0] == "exists":
        return conjuncts(f[3])
    return conjuncts(f[1]) + conjuncts(f[2]) if f[0] == "and" else [f]


def solved_for(letter, body, env):
    """Il valore di letter dato da un'equazione affine di body che nomina solo lettere note."""
    for c in conjuncts(body):
        if c[0] == "=" and mentions(c, letter):
            try:
                gap = [number(c[1], {**env, letter: v}) - number(c[2], {**env, letter: v}) for v in (0.0, 1.0)]
            except KeyError:
                continue
            return gap[0] / (gap[0] - gap[1])
    raise SyntaxError("a real index without an equation")


def truth(f, env, tol=TOL):
    op = f[0]
    if op == "and":
        return truth(f[1], env, tol) and truth(f[2], env, tol)
    if op == "or":
        return truth(f[1], env, tol) or truth(f[2], env, tol)
    if op == "exists":
        _, letter, domain, body = f
        if domain == "R":
            return truth(body, {**env, letter: solved_for(letter, body, env)}, tol)
        first = {"Z": -SPAN, "N": 1, "N0": 0}[domain]
        return any(truth(body, {**env, letter: float(k)}, tol) for k in range(first, SPAN + 1))
    try:
        gap = number(f[1], env) - number(f[2], env)
    except Undefined:
        return False
    zero = abs(gap) < tol
    return {"<": gap < 0 and not zero, ">": gap > 0 and not zero, "<=": gap < 0 or zero, ">=": gap > 0 or zero, "=": zero, "!=": not zero}[op]


def endpoints(f, env, out):
    """I numeri con cui x si confronta, per pochi valori degli indici."""
    if f[0] in ("and", "or"):
        endpoints(f[1], env, out)
        endpoints(f[2], env, out)
    elif f[0] == "exists":
        if f[2] != "R":
            for k in (-2, -1, 0, 1, 2):
                if f[2] == "Z" or k >= (f[2] == "N"):
                    endpoints(f[3], {**env, f[1]: float(k)}, out)
    elif f[1] == ("var", "x") or f[2] == ("var", "x"):
        out.append(number(f[2] if f[1] == ("var", "x") else f[1], env))


def free(f, letter):
    """Vero se letter compare in f fuori da un quantificatore che la lega."""
    if f[0] == "exists":
        return f[1] != letter and free(f[3], letter)
    return any(free(c, letter) for c in f[1:]) if f[0] in ("and", "or") else mentions(f, letter)


def free_index(text, note):
    """L'indice libero k si scrive legato, con l'insieme detto dalla nota. In una
    risposta per semirette può essere libero da un lato e legato dall'altro."""
    f = Reader(text).formula()
    if free(f, "k"):
        return ("exists", "k", "N0" if "nonnegative" in note else "N" if "positive" in note else "Z", f)
    return f


def answer_of(line):
    """La risposta stampata e la nota, con i valori dei nomi r_{i}."""
    text = re.sub(r"^.*?(?:certificate checked|\))\s*: ", "", line, count=1)
    note = ""
    m = re.search(r" \((k [a-z ]*integer|r_\{\d+\} is)", text)
    if m:
        text, note = text[:m.start()], text[m.start():]
    names = {}
    for low, i, high in re.findall(r"\((-?[\d.e+-]+) < r_\{(\d+)\} < (-?[\d.e+-]+)\)", note):
        names["r" + i] = (float(low) + float(high)) / 2
    for i, value in re.findall(r"r_\{(\d+)\} is [^;]*?\(about (-?[\d.]+)\)", note):
        names.setdefault("r" + i, float(value))
    return text.strip(), note, names


def member(text, note, names):
    """La funzione x -> appartenenza all'insieme scritto, o None se i nomi non hanno un valore."""
    if text.startswith("\\forall"):
        return (lambda x, tol=TOL: True), None
    if text.startswith("\\nexists"):
        return (lambda x, tol=TOL: False), None
    f = free_index(text, note)
    if any("r_{%s}" % i in text and "r" + i not in names for i in re.findall(r"r_\{(\d+)\}", text)):
        return None, None
    return (lambda x, tol=TOL: truth(f, {"x": x, **names}, tol)), f


def generate(rnd, family):
    w_text = rnd.choice(["\\pi", "\\pi", "\\sqrt{2}", "\\sqrt{3}", "e", "\\frac{\\pi}{3}", "\\frac{2\\pi}{5}", "\\frac{\\sqrt{5}}{2}", "\\pi\\sqrt{2}", "\\frac{1}{\\pi}"])
    centre = rnd.choice(["", "", " - 1", " + 2", " - \\frac{1}{2}", " - \\pi"])
    shift = rnd.choice(["", "", " + \\frac{\\pi}{3}", " - \\frac{\\pi}{4}", " + 1", " - \\sqrt{2}", " + \\frac{1}{2}", " - \\frac{5\\pi}{6}"])
    second = shift if rnd.random() < 0.4 else ""
    plain = rnd.random() < 0.3      # in centre: una fase senza barre, e i due lati sono due domande

    def phase(r, which=0):
        s = [shift, second][which]
        if family == "centre" and which and plain:
            return f"{r if r > 1 else ''}x"
        if family == "centre":
            inner = f"|x{centre}|"
            return (f"{r}" if r > 1 else "") + inner + (s if "sqrt" not in s else "")
        if family == "high":
            return f"{r}x"
        return (f"{r}" if r > 1 else "") + f"{w_text} x" + s

    def atom():
        relation = rnd.choice(["<", ">", "\\le", "\\ge", "\\ge", "=", "\\neq"])
        c = rnd.choice(["0", "1", "-1", "\\frac{1}{2}", "-\\frac{1}{2}", "\\frac{1}{3}", "-\\frac{2}{3}", "2", "\\frac{\\sqrt{2}}{2}", "-\\frac{\\sqrt{3}}{2}"])
        f = rnd.choice(["\\sin", "\\sin", "\\cos", "\\cos", "\\tan", "\\cot"])
        g = rnd.choice(["\\sin", "\\cos"])
        p, q = rnd.choice([(1, 2), (2, 1), (1, 1), (1, 3), (3, 1), (2, 3)])
        if family == "high":
            p, q = rnd.choice([(10, 1), (11, 2), (12, 1), (13, 11), (9, 4), (14, 1), (16, 1)])
            f = g
        if family == "mixed":
            return f"\\sin x + {g}({w_text} x) {relation} {rnd.choice(['2', '3', '-2', '1', '-3'])}"
        kind = rnd.randrange(5 if family != "high" else 2)
        if kind == 0 and family != "high":
            return f"{f}({phase(p)}) {relation} {c}"
        if kind <= 1:
            return f"{g}({phase(p)}) + {rnd.choice(['\\sin', '\\cos'])}({phase(q, 1)}) {relation} {rnd.choice(['0', '1', '\\frac{1}{2}', '\\frac{1}{3}'])}"
        if kind == 2:
            return f"{rnd.choice(['2', '3', '4'])}{g}^2({phase(p)}) {rnd.choice(['+', '-'])} {g}({phase(p)}) {relation} {rnd.choice(['1', '2', '0', '3'])}"
        if kind == 3:
            return f"{g}({phase(p)}) {relation} {rnd.choice(['\\sin', '\\cos'])}({phase(q, 1)})"
        return f"|{g}({phase(p)})| {relation} {rnd.choice(['\\frac{1}{2}', '1', '\\frac{1}{3}'])}"

    condition = atom()
    if rnd.random() < 0.2 and family != "high":
        condition = f"{condition} {rnd.choice(['\\land', '\\lor'])} {atom()}"
    return condition


def field(certificate, name):
    return re.search(rf"^{name} (\d+) ([0-9a-f]+)$", certificate, re.M)


def forged_answers(rnd, text):
    """Risposte alterate: una relazione, un numero, un pezzo tolto."""
    out = []
    for old, new in (("<", "\\le"), ("\\le", "<"), ("2k", "3k"), ("\\frac{1}{", "\\frac{2}{"), (" + ", " - "), ("r_{1}", "r_{2}"), ("\\ge", "\\le"), ("2u", "3u")):
        spots = [m.start() for m in re.finditer(re.escape(old) + (r"(?![a-z])" if old == "\\le" else ""), text)]
        if spots:
            at = rnd.choice(spots)
            out.append(text[:at] + new + text[at + len(old):])
    if " \\lor " in text and "exists" not in text:
        out.append(text.split(" \\lor ", 1)[1])
    halves = re.split(r" \\lor (?=\\left\(x \\le)", text)
    if len(halves) == 2:
        out += halves
    return out


def main():
    engine, checker, seed, count, work = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5]
    families = {"all": ["scale", "centre", "high", "mixed"]}.get(sys.argv[6] if len(sys.argv) > 6 else "scale", [sys.argv[6] if len(sys.argv) > 6 else "scale"])
    limit = int(sys.argv[7]) if len(sys.argv) > 7 else 60
    os.makedirs(work, exist_ok=True)
    rnd = random.Random(seed)
    tally = {"solved": 0, "unresolved": 0, "timeout": 0, "bug": 0, "points": 0, "forged": 0, "harmless": 0}
    log = open(os.path.join(work, f"fuzz_{seed}.log"), "w")
    for i in range(count):
        condition = generate(rnd, rnd.choice(families))
        tex, cert = os.path.join(work, f"s{seed}_{i}.tex"), os.path.join(work, f"s{seed}_{i}.cert")
        with open(tex, "w") as f:
            f.write("\\begin{enumerate}\n\\item $\\displaystyle \\{x \\in \\mathbb{R} \\mid " + condition + "\\}$\n\\end{enumerate}\n")
        try:
            run = subprocess.run([engine, "--certificates", cert, tex], capture_output=True, text=True, timeout=limit, cwd=work)
        except subprocess.TimeoutExpired:
            tally["timeout"] += 1
            log.write(f"TIMEOUT {condition}\n")
            continue
        line = next((s for s in run.stdout.splitlines() if re.match(r"\s*1\. ", s)), f"exit {run.returncode}")
        if run.returncode < 0:
            tally["bug"] += 1
            print(f"BUG crash {run.returncode}: {condition}")
        if "SOLVED" not in line[:14]:
            tally["unresolved"] += 1
            log.write(f"UNRESOLVED {condition} | {line[:300]}\n")
            continue
        text, note, names = answer_of(line)
        try:
            inside, f = member(text, note, names)
            source = Reader(condition).formula()
            if inside:
                inside(0.1)
        except (SyntaxError, KeyError) as e:
            print(f"UNREADABLE {condition} | {text}: {e}")
            continue
        tally["solved"] += 1
        log.write(f"{line[:90].strip()} | {condition} | {text}\n")
        if inside is None:
            continue
        points = [rnd.uniform(-12, 12) for _ in range(400)]
        ends = []
        if f:
            endpoints(f, dict(names), ends)
        exact = not names
        points += [e + d for e in ends for d in ((0.0, 1e-3, -1e-3) if exact else (1e-3, -1e-3))]
        wrong = [x for x in points if abs(x) < 60 and truth(source, {"x": x}, 1e-10) != inside(x, TOL if exact else 1e-6)]
        tally["points"] += len(points)
        # Un punto a caso può cadere vicino a uno zero della differenza.
        wrong = [x for x in wrong if x in ends or truth(source, {"x": x - 1e-7}) == truth(source, {"x": x + 1e-7})]
        if wrong:
            tally["bug"] += 1
            print(f"BUG x = {wrong[0]}: {condition} | {text}")
        if not os.path.exists(cert):
            continue
        certificate = open(cert).read()
        m = list(re.finditer(r"^answer (\d+) ([0-9a-f]+)$", certificate, re.M))
        if not certificate.startswith("certificate ") or not m:
            continue
        m = m[-1]
        written = bytes.fromhex(m.group(2)).decode()
        for new in forged_answers(rnd, written):
            try:
                other, _ = member(new, note, names)
                differs = other is not None and any(other(x, TOL if exact else 1e-6) != inside(x, TOL if exact else 1e-6) for x in points if abs(x) < 60)
            except (SyntaxError, Undefined):
                continue
            if not differs:
                tally["harmless"] += 1
                continue
            path = os.path.join(work, f"forged{seed}.cert")
            with open(path, "w") as g:
                g.write(certificate[:m.start()] + f"answer {len(new)} {new.encode().hex()}" + certificate[m.end():])
            verdict = subprocess.run([checker, path], capture_output=True, text=True).stdout
            tally["forged"] += 1
            if "REJECTED" not in verdict and "Summary: 0 certificates accepted" not in verdict:
                tally["bug"] += 1
                print(f"BUG forged answer accepted: {condition} | {new} | {verdict.strip()[:200]}")
    print(f"seed {seed}: " + ", ".join(f"{k} {v}" for k, v in tally.items()))
    return tally["bug"] > 0


if __name__ == "__main__":
    sys.exit(main())
