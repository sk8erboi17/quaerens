"""Confronta le richieste G(T(x)) rel c, con T trigonometrica, con un conto a parte.

Uso: python3 -I tools/fuzz/fuzz_outer.py <motore> <checker> <seme> <quante> <cartella>

Ogni richiesta è un confronto, o due uniti da \\land e \\lor, in cui x sta solo
dentro seni, coseni e tangenti di a x + b \\pi; fuori c'è una composizione di
logaritmi, esponenziali, radici, potenze, valori assoluti e funzioni
trigonometriche. Le famiglie: "one", una sola funzione trigonometrica;
"touch", la stessa con uno zero costruito in un punto noto di T (0, 1 o -1),
semplice o doppio, sul bordo o dentro; "two", un seno e un coseno;
"joined", due confronti.

L'oracolo. La condizione si calcola qui, con i numeri in virgola mobile di
Python, in 400 punti di due periodi e a destra e a sinistra di ogni estremo
della risposta. L'insieme scritto si legge con un lettore scritto qui. Un punto
conta solo se i due membri distano più di 10^-7 e sono numeri finiti: il calcolo
non sa decidere le uguaglianze, né i numeri troppo grandi. BUG: un punto sicuro in cui la risposta e la condizione non
concordano, o un certificato alterato che il checker accetta con la risposta
cambiata. SUSPECT: la risposta non si legge, o manca un punto sicuro accanto a un
estremo. La prova delle uguaglianze (estremi inclusi o esclusi) è in all_tests.c.

Per ogni certificato si prova anche una risposta cambiata (un estremo spostato
o incluso, un pezzo tolto): il checker deve respingerla.
"""
import math
import random
import re
import subprocess
import sys
from fractions import Fraction
from pathlib import Path


class Undefined(Exception):
    """Un termine che non esiste in quel punto."""


def safe(function):
    """Un errore di dominio è un termine che non esiste. Un numero troppo grande
    per la virgola mobile invece esiste: resta un OverflowError, che truth()
    legge come "non lo so"."""
    def wrapped(*args):
        try:
            value = function(*args)
        except (ValueError, ZeroDivisionError) as error:
            raise Undefined from error
        if isinstance(value, complex):
            raise Undefined
        if not math.isfinite(value):
            raise OverflowError
        return value
    return wrapped


def odd_root(k, v):
    return math.copysign(abs(v) ** (1 / k), v) if k % 2 else v ** (1 / k)


def wrap(text):
    return r"\left(" + text + r"\right)"


# Una funzione esterna: il testo da quello dell'argomento, e il calcolo.
OUTER = [
    (lambda u: r"\ln" + wrap(u), safe(math.log)),
    (lambda u: r"\log_{2}" + wrap(u), safe(math.log2)),
    (lambda u: r"\log_{\frac{1}{2}}" + wrap(u), safe(lambda v: -math.log2(v))),
    (lambda u: "e^{" + u + "}", safe(math.exp)),
    (lambda u: "2^{" + u + "}", safe(lambda v: 2.0 ** v)),
    (lambda u: "3^{-" + wrap(u) + "}", safe(lambda v: 3.0 ** -v)),
    (lambda u: r"\sqrt{" + u + "}", safe(math.sqrt)),
    (lambda u: r"\sqrt[3]{" + u + "}", safe(lambda v: odd_root(3, v))),
    (lambda u: r"\sqrt[4]{" + u + "}", safe(lambda v: math.sqrt(math.sqrt(v)))),
    (lambda u: r"\left|" + u + r"\right|", abs),
    (lambda u: wrap(u) + "^{2}", lambda v: v * v),
    (lambda u: wrap(u) + "^{3}", lambda v: v ** 3),
    (lambda u: r"\frac{1}{" + u + "}", safe(lambda v: 1 / v)),
    (lambda u: r"\sin" + wrap(u), math.sin),
    (lambda u: r"\cos" + wrap(u), math.cos),
    (lambda u: r"\arctan" + wrap(u), math.atan),
]
# Le costanti dei confronti.
CONSTANTS = [("0", 0.0), ("1", 1.0), ("-1", -1.0), ("2", 2.0), (r"\frac{1}{2}", 0.5), (r"-\frac{1}{2}", -0.5), (r"\frac{1}{3}", 1 / 3),
             (r"\frac{3}{2}", 1.5), (r"\sqrt{2}", math.sqrt(2)), (r"\sqrt[3]{2}", 2 ** (1 / 3)), ("e", math.e), (r"\ln 2", math.log(2)),
             (r"\frac{\pi}{4}", math.pi / 4), ("3", 3.0)]
RELATIONS = {"<": lambda a, b: a < b, r"\le": lambda a, b: a <= b, ">": lambda a, b: a > b, r"\ge": lambda a, b: a >= b}


def angle(rng):
    """Un argomento a x + b \\pi: testo e calcolo."""
    n, d = rng.choice([(1, 1)] * 5 + [(2, 1), (3, 1), (1, 2), (-1, 1), (3, 2)])
    text = {1: "x", -1: "-x"}.get(n, f"{n}x")
    if d != 1:
        text = rf"\frac{{{text}}}{{{d}}}"
    p, q = rng.choice([(0, 1)] * 6 + [(1, 4), (1, 6), (-1, 3), (1, 2)])
    if p:
        text += (" + " if p > 0 else " - ") + (rf"\frac{{\pi}}{{{q}}}" if q > 1 else r"\pi")
    return text, (lambda x: n * x / d + p * math.pi / q), d


def trig(rng, kinds, at):
    kind = rng.choice(kinds)
    text, inner = at[0], at[1]
    call = {"sin": math.sin, "cos": math.cos, "tan": safe(lambda v: math.tan(v) if abs(math.cos(v)) > 1e-12 else 1 / 0)}[kind]
    plain = text == "x"
    return (rf"\{kind} x" if plain else rf"\{kind}" + wrap(text)), (lambda x: call(inner(x)))


def chain(rng, text, value, depth):
    """Applica depth funzioni esterne a text."""
    for _ in range(depth):
        if rng.random() < 0.35:
            name, c = rng.choice([("1", 1.0), ("2", 2.0), (r"\frac{1}{2}", 0.5), (r"-\frac{1}{3}", -1 / 3), (r"-\frac{\sqrt{2}}{3}", -math.sqrt(2) / 3)])
            old = value
            text, value = name + " + " + text, (lambda x, old=old, c=c: c + old(x))
        write, compute = rng.choice(OUTER)
        old = value
        text, value = write(text), (lambda x, old=old, compute=compute: compute(old(x)))
    return text, value


def touching(rng, inner, f):
    """Un confronto con uno zero in un punto noto t = p: e^{t} con la sua
    tangente in 0, o (b^{t} - b^{p})(b^{t} - b^{q}) sviluppato."""
    if rng.random() < 0.3:
        text, line = rng.choice([("e^{" + inner + "}", "1 + " + inner), ("1 + " + inner, "e^{" + inner + "}")])
        e, one = (lambda x: math.exp(f(x))), (lambda x: 1 + f(x))
        return f"{text} {{relation}} {line}", (lambda x: (e(x), one(x)) if text[0] == "e" else (one(x), e(x)))
    b = rng.choice([2, 3])
    p, q = rng.choice([-1, 0, 1]), rng.choice([-1, 0, 1])
    total, product = Fraction(b) ** p + Fraction(b) ** q, Fraction(b) ** (p + q)
    write = lambda v: str(v.numerator) if v.denominator == 1 else rf"\frac{{{v.numerator}}}{{{v.denominator}}}"
    left = rf"{b * b}^{{{inner}}} - {write(total)} \cdot {b}^{{{inner}}} + {write(product)}"
    return f"{left} {{relation}} 0", (lambda x: (float((b ** f(x)) ** 2 - float(total) * b ** f(x) + float(product)), 0.0))


def comparison(rng, family):
    """Un confronto: testo, calcolo e il denominatore della frequenza."""
    at = angle(rng)
    relation = rng.choice(list(RELATIONS))
    if family == "two":
        first, second = rng.sample(["sin", "cos"], 2)
        a, fa = chain(rng, *trig(rng, [first], at), rng.choice([0, 1, 1]))
        b, fb = chain(rng, *trig(rng, [second], at), rng.choice([0, 1, 1]))
        if rng.random() < 0.5:
            left, value = a + " + " + b, (lambda x: fa(x) + fb(x))
            right, c = rng.choice(CONSTANTS)
            return f"{left} {relation} {right}", (lambda x: (value(x), c)), relation, at[2]
        return f"{a} {relation} {b}", (lambda x: (fa(x), fb(x))), relation, at[2]
    inner, f = trig(rng, ["sin", "cos", "tan"], at)
    if family == "touch":
        text, sides = touching(rng, inner, f)
        return text.replace("{relation}", relation), sides, relation, at[2]
    left, value = chain(rng, inner, f, rng.choice([1, 1, 2]))
    if rng.random() < 0.25:
        more, extra = chain(rng, inner, f, 1)
        old = value
        left, value = left + " + " + more, (lambda x: old(x) + extra(x))
    right, c = rng.choice(CONSTANTS)
    return f"{left} {relation} {right}", (lambda x: (value(x), c)), relation, at[2]


# --- il lettore della risposta ---
TOKEN = re.compile(r"\\[a-zA-Z]+|\d+|[a-zA-Z]|[^\s]")


class Reader:
    """Legge un'espressione della risposta e la calcola con i valori dati."""

    def __init__(self, text, values):
        self.token, self.at, self.values = TOKEN.findall(text.replace(r"\left", " ").replace(r"\right", " ")), 0, values

    def peek(self):
        return self.token[self.at] if self.at < len(self.token) else ""

    def next(self):
        self.at += 1
        return self.token[self.at - 1]

    def take(self, text):
        if self.peek() != text:
            return False
        self.at += 1
        return True

    def need(self, text):
        if not self.take(text):
            raise SyntaxError(f"expected {text} at {self.token[self.at:self.at + 5]}")

    def group(self):
        self.need("{")
        value = self.sum()
        self.need("}")
        return value

    def sum(self):
        sign = -1 if self.take("-") else 1
        value = sign * self.product()
        while self.peek() in ("+", "-"):
            value += (1 if self.next() == "+" else -1) * self.product()
        return value

    def product(self):
        value = self.power()
        while self.take(r"\cdot") or self.peek() in ("(", "{") or re.match(r"\d|[a-z]$|\\(frac|sqrt|pi|ln|arc|log)", self.peek()):
            value *= self.power()
        return value

    def power(self):
        value = self.atom()
        if self.take("^"):
            value = value ** (self.group() if self.peek() == "{" else int(self.next()))
        return value

    def argument(self):
        return self.atom()

    def atom(self):
        token = self.next()
        if token.isdigit():
            return float(token)
        if token == "(":
            value = self.sum()
            self.need(")")
            return value
        if token == "r":
            self.need("_")
            self.need("{")
            index = int(self.next())
            self.need("}")
            return self.values[f"r{index}"]
        if token in self.values:
            return self.values[token]
        if token == r"\pi":
            return math.pi
        if token == "e":
            return math.e
        if token == r"\frac":
            top = self.group()
            return top / self.group()
        if token == r"\sqrt":
            index = 2
            if self.take("["):
                index = int(self.next())
                self.need("]")
            return odd_root(index, self.group())
        if token == r"\log":
            self.need("_")
            base = self.group() if self.peek() == "{" else float(self.next())
            return math.log(self.argument()) / math.log(base)
        call = {r"\ln": math.log, r"\sin": math.sin, r"\cos": math.cos, r"\tan": math.tan, r"\arcsin": math.asin, r"\arccos": math.acos, r"\arctan": math.atan}
        if token in call:
            return call[token](self.argument())
        raise SyntaxError("unknown token " + token)


def evaluate(text, values):
    reader = Reader(text, values)
    value = reader.sum()
    if reader.peek():
        raise SyntaxError("unread text " + " ".join(reader.token[reader.at:]))
    return value


def pieces(answer, roots):
    """La risposta come lista di (basso, chiuso, alto, chiuso) con k = 0 e il periodo."""
    if answer.startswith((r"\forall", r"\nexists")):
        return answer.startswith(r"\forall"), None, None
    out, period = [], None
    for piece in answer.split(r" \lor "):
        ends = re.split(r" (<|\\le) x (<|\\le) ", piece)
        if len(ends) == 4:
            low, a, b, high = ends
        elif piece.startswith("x = "):
            low = high = piece[4:]
            a = b = r"\le"
        else:
            raise SyntaxError("unknown piece " + piece)
        bounds = [evaluate(end, {"k": 0.0, **roots}) for end in (low, high)]
        step = evaluate(low, {"k": 1.0, **roots}) - bounds[0]
        if period is not None and abs(step - period) > 1e-9:
            raise SyntaxError("different periods")
        period = step
        out.append((bounds[0], a == r"\le", bounds[1], b == r"\le"))
    return None, out, period


def member(parts, period, x):
    """L'appartenenza di x; None accanto a un estremo."""
    inside = False
    for low, _, high, _ in parts:
        y = low + (x - low) % period
        if min(abs(y - low), abs(y - low - period), abs(y - high)) < 1e-9:
            return None
        inside = inside or y < high
    return inside


def truth(condition, x):
    """La verità della condizione in x; None se un confronto è troppo stretto, o
    se un suo membro è troppo grande per i numeri in virgola mobile (accanto ai
    poli della tangente)."""
    results = []
    for sides, relation in condition["leaves"]:
        try:
            a, b = sides(x)
        except Undefined:
            results.append(False)
            continue
        except OverflowError:
            results.append(None)
            continue
        if not (math.isfinite(a) and math.isfinite(b)) or abs(a - b) < 1e-7 * (1 + abs(a)):
            results.append(None)
        else:
            results.append(RELATIONS[relation](a, b))
    if len(results) == 1:
        return results[0]
    stop = condition["joiner"] == "or"
    if stop in results:
        return stop
    return None if None in results else not stop


def change(rng, answer):
    """Una risposta diversa dalla prima."""
    parts = answer.split(r" \lor ")
    choices = []
    if len(parts) > 1:
        choices.append(r" \lor ".join(parts[:-1]))
    if " < x" in answer:
        choices.append(answer.replace(" < x", r" \le x", 1))
    if r"\le x" in answer:
        choices.append(answer.replace(r"\le x", "< x", 1))
    if r"\pi" in answer:
        choices.append(answer.replace(r"\pi", r"2\pi", 1))
    if answer.startswith(r"\forall"):
        choices.append(answer.replace(r"\forall", r"\nexists"))
    if answer.startswith(r"\nexists"):
        choices.append(answer.replace(r"\nexists", r"\forall"))
    return rng.choice(choices)


def altered(certificate, old, new):
    """Il certificato con la risposta cambiata, con la sua lunghezza."""
    before = f"answer {len(old)} {old.encode().hex()}"
    if before not in certificate:
        return None
    return certificate.replace(before, f"answer {len(new)} {new.encode().hex()}")


def main():
    engine, checker, seed, count, folder = sys.argv[1:]
    rng, work = random.Random(int(seed)), Path(folder)
    work.mkdir(parents=True, exist_ok=True)
    requests = []
    for _ in range(int(count)):
        family = rng.choice(["one", "one", "touch", "two", "joined"])
        first = comparison(rng, "one" if family == "joined" else family)
        leaves, text, joiner, width = [first[1:3]], first[0], None, first[3]
        if family == "joined":
            second = comparison(rng, "one")
            joiner = rng.choice(["and", "or"])
            text += rf" \l{joiner} " + second[0]
            leaves.append(second[1:3])
            width *= second[3]
        requests.append({"text": r"\{x \in \mathbb{R} \mid " + text + r"\}", "leaves": leaves, "joiner": joiner, "family": family, "width": width})
    tally, refused, forged = {}, 0, 0
    for number, request in enumerate(requests):
        path, certificate = work / f"{number}.tex", work / f"{number}.cert"
        path.write_text("\\begin{enumerate}\n\\item $\\displaystyle " + request["text"] + "$\n\\end{enumerate}\n")
        certificate.unlink(missing_ok=True)
        try:
            run = subprocess.run([engine, "--certificates", str(certificate), str(path)], capture_output=True, text=True, timeout=60, cwd=work)
        except subprocess.TimeoutExpired:
            tally[request["family"], "timeout"] = tally.get((request["family"], "timeout"), 0) + 1
            continue
        line = next((l.strip() for l in run.stdout.splitlines() if l.strip().startswith("1. ")), "")
        solved = re.match(r"1\. SOLVED (.*?)certificate checked: (.*)", line)
        if not solved:
            key = (request["family"], "solved without certificate" if line.startswith("1. SOLVED") else "undecided")
            tally[key] = tally.get(key, 0) + 1
            continue
        answer = re.split(r" \((?=r_\{1\}|the )|; note|\s+\[", solved.group(2))[0].strip()
        if "taking its preimage" not in solved.group(1):
            tally[request["family"], "another method"] = tally.get((request["family"], "another method"), 0) + 1
            continue
        tally[request["family"], "solved"] = tally.get((request["family"], "solved"), 0) + 1
        roots = {f"r{i}": (float(a) + float(b)) / 2 for a, i, b in re.findall(r"\((-?[\d.e+-]+) < r_\{(\d+)\} < (-?[\d.e+-]+)\)", run.stdout)}
        try:
            constant, parts, period = pieces(answer, roots)
        except (SyntaxError, KeyError, ValueError, IndexError) as error:
            print(f"SUSPECT {number}: {request['text']} -> {answer}: {error}")
            continue
        window = 4 * math.pi * 2 * request["width"]
        points = [window * (i + rng.random()) / 400 - window / 2 for i in range(400)]
        for low, _, high, _ in parts or []:
            points += [end + shift for end in (low, high) for shift in (-1e-3, -1e-5, 1e-5, 1e-3)]
        sure = 0
        for x in points:
            expected, got = truth(request, x), constant if parts is None else member(parts, period, x)
            if expected is None or got is None:
                continue
            sure += 1
            if expected != got:
                print(f"BUG {number}: {request['text']} at x = {x!r}: condition {expected}, answer {answer}")
                break
        if sure < 100:
            print(f"SUSPECT {number}: {request['text']}: only {sure} sure points")
        text = certificate.read_text() if certificate.exists() else ""
        wrong = altered(text, answer, change(rng, answer))
        if wrong is None:
            print(f"SUSPECT {number}: the certificate does not carry the printed answer {answer}")
            continue
        forged += 1
        (work / "wrong.cert").write_text(wrong)
        verdict = subprocess.run([checker, str(work / "wrong.cert")], capture_output=True, text=True)
        if verdict.returncode == 0:
            print(f"BUG {number}: a changed answer is accepted for {request['text']}")
        else:
            refused += 1
    for key in sorted(tally):
        print(f"{key[0]}, {key[1]}: {tally[key]}")
    print(f"seed {seed}: {len(requests)} requests, {refused} of {forged} changed answers refused")


if __name__ == "__main__":
    main()
