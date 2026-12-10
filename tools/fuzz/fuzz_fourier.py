r"""Fuzzing differenziale dei coefficienti di Fourier (capitoli 180 e 181).

Uso: python3 -I fuzz_fourier.py <eseguibile> <seme> <quanti> <cartella di lavoro> [sums]

Senza l'ultimo argomento mette alla prova i coefficienti (regola 181); con
"sums" le somme delle serie (regola 182), descritte in fondo.

Genera funzioni date per pezzi su un periodo, nella notazione della sezione
5.48 di INSTRUCTION.md, e chiede al programma i loro coefficienti:

  f(x) = \begin{cases} E_1 & a < x < b \\ ... \end{cases}
      \implies \forall n \in \mathbb{Z}\ \hat{f}(n)

e, nella convenzione dei coefficienti reali (Trench),

  \forall n \in \mathbb{N}\ \frac{1}{L} \int_{-L}^{L} f(x) \cos\frac{n \pi x}{L} \, dx

I pezzi sono costanti, polinomi di primo e secondo grado, valori assoluti
di primo grado, e^{x}, seni e coseni di multipli interi della frequenza del
periodo, e i loro prodotti per x: la famiglia della regola 181.

L'ORACOLO

Non chiede niente al programma. Ogni coefficiente, per n da -6 a 6, è
l'integrale calcolato qui con la formula di Gauss-Legendre a 20 nodi su
ogni pezzo diviso in 64 parti: le funzioni sono lisce sui pezzi, e
l'errore è sotto 1e-12. La risposta del programma (SOLVED) si legge con un
piccolo lettore di LaTeX scritto qui, si calcola negli stessi n con i
numeri complessi, e si confronta: una differenza oltre 1e-7 (relativa) è un
BUG; una risposta che il lettore non sa leggere è SUSPECT.

GLI ENUNCIATI FALSI

Dalla risposta del programma si costruiscono tre affermazioni sbagliate:
il caso generale raddoppiato, con il segno cambiato, e il valore in n = 0
più 1 (o il caso generale più 1 se non c'è un caso n = 0). L'oracolo
controlla che siano davvero false in uno degli n provati; il programma non
deve mai dimostrarle (BUG se lo fa). Una risposta giusta data di nuovo come
affermazione deve essere dimostrata (SUSPECT se no).

LE SOMME (sums)

Serie \sum_{n=n_0}^{\infty} t(n) con t una somma di uno o due termini
c s(n) / (a n + b)^{k}, k da 2 a 4 (o k = 1 con il segno alterno), s(n)
uguale a 1 o a (-1)^{n}: la famiglia della regola 182. L'oracolo somma i
primi 200000 termini in virgola mobile e stima la coda con l'integrale
(per k >= 2, a meno di c / ((k - 1) a^{k} N^{k-1})); per i segni alterni
media due somme parziali consecutive. La risposta del programma si legge
come sopra (anche \ln e \sqrt) e si confronta con tolleranza 1e-6; la
risposta più 1/7 e la risposta raddoppiata non devono essere dimostrate.

Righe stampate: BUG, SUSPECT, e in fondo il riassunto. I file prodotti
stanno nella cartella di lavoro.
"""
import math
import os
import random
import re
import subprocess
import sys

# I nodi e i pesi di Gauss-Legendre a 20 punti, calcolati con Newton sui
# polinomi di Legendre: non serve nessuna tabella.


def legendre_nodes(count):
    nodes = []
    for k in range(1, count + 1):
        x = math.cos(math.pi * (k - 0.25) / (count + 0.5))
        for _ in range(100):
            p0, p1 = 1.0, x
            for j in range(2, count + 1):
                p0, p1 = p1, ((2 * j - 1) * x * p1 - (j - 1) * p0) / j
            derivative = count * (x * p1 - p0) / (x * x - 1)
            step = p1 / derivative
            x -= step
            if abs(step) < 1e-16:
                break
        nodes.append((x, 2 / ((1 - x * x) * derivative * derivative)))
    return nodes


NODES = legendre_nodes(20)


def integrate(f, a, b, parts=64):
    total = 0j
    width = (b - a) / parts
    for p in range(parts):
        lo = a + p * width
        for x, w in NODES:
            total += w * f(lo + (x + 1) * width / 2)
    return total * width / 2


# I pezzi: (testo LaTeX, funzione numerica), con w la frequenza del periodo.

def piece_kinds(w_text, w, split):
    def wave(k):
        # La frequenza k w scritta come un solo numero per \pi, o per niente.
        if w_text.strip() in ("", "2"):
            return "%d x" % (k * int(w))
        return "%d \\pi x" % (k * (2 if w_text.startswith("2") else 1))

    def linear(c):
        return "x" if c == 1 else "-x" if c == -1 else "%d x" % c

    def shifted(c):
        return "x^{2} - %d x" % c if c > 0 else "x^{2} + %d x" % -c
    return [
        lambda r: ("%d" % r.c, lambda x, c=r.c: c),
        lambda r: (linear(r.c), lambda x, c=r.c: c * x),
        lambda r: ("x^{2}", lambda x: x * x),
        lambda r: (shifted(r.c), lambda x, c=r.c: x * x - c * x),
        lambda r: ("|x - %s|" % split[0] if split[0] != "0" else "|x|", lambda x, s=split[1]: abs(x - s)),
        lambda r: ("e^{x}", lambda x: math.exp(x)),
        lambda r: ("\\sin(%s)" % wave(r.k), lambda x, k=r.k: math.sin(k * w * x)),
        lambda r: ("\\cos(%s)" % wave(r.k), lambda x, k=r.k: math.cos(k * w * x)),
        lambda r: ("x \\cos(%s)" % wave(r.k), lambda x, k=r.k: x * math.cos(k * w * x)),
    ]


# I periodi: (estremo a, estremo b in LaTeX e numeri, frequenza 2\pi/L in
# LaTeX e numero, punto di divisione).
PERIODS = [
    ("-\\pi", -math.pi, "\\pi", math.pi, "", 1.0, ("0", 0.0)),
    ("0", 0.0, "2\\pi", 2 * math.pi, "", 1.0, ("\\pi", math.pi)),
    ("0", 0.0, "1", 1.0, "2\\pi ", 2 * math.pi, ("\\frac{1}{2}", 0.5)),
    ("-1", -1.0, "1", 1.0, "\\pi ", math.pi, ("0", 0.0)),
    ("0", 0.0, "2", 2.0, "\\pi ", math.pi, ("1", 1.0)),
    ("0", 0.0, "\\pi", math.pi, "2", 2.0, ("\\frac{\\pi}{2}", math.pi / 2)),
]


class Draw:
    pass


def make_function(rng):
    a_text, a, b_text, b, w_text, w, split = rng.choice(PERIODS)
    kinds = piece_kinds(w_text, w, split)
    pieces = []
    bounds = [(a_text, a, split[0], split[1]), (split[0], split[1], b_text, b)] if rng.random() < 0.7 else [(a_text, a, b_text, b)]
    for lo_text, lo, hi_text, hi in bounds:
        r = Draw()
        r.c, r.k = rng.choice([1, 2, 3, -1, -2]), rng.choice([1, 2, 3])
        text, f = rng.choice(kinds)(r)
        pieces.append((text, f, lo_text, lo, hi_text, hi))
    return pieces, a, b


def cases_text(pieces):
    rows = []
    for k, (text, f, lo_text, lo, hi_text, hi) in enumerate(pieces):
        upper = "\\le" if k == len(pieces) - 1 else "<"
        rows.append("%s & %s \\le x %s %s" % (text, lo_text, upper, hi_text))
    return "f(x) = \\begin{cases} " + " \\\\ ".join(rows) + " \\end{cases}"


def coefficient(pieces, a, b, n):
    period = b - a
    total = 0j
    for text, f, lo_text, lo, hi_text, hi in pieces:
        total += integrate(lambda x: f(x) * complex(math.cos(2 * math.pi * n * x / period), -math.sin(2 * math.pi * n * x / period)), lo, hi)
    return total / period


# Il lettore delle risposte: un sottoinsieme del LaTeX che il programma
# scrive, con i numeri complessi di Python.

TOKEN = re.compile(r"\\left|\\right|\\frac|\\pi|\\sqrt|\\ln|\\cdot|\\,|\\ |\d+|[a-zA-Z]|[{}()^+\-]|\s+")


class Reader:
    def __init__(self, text, n):
        self.tokens = [t for t in TOKEN.findall(text) if not t.isspace() and t not in ("\\,", "\\ ", "\\left", "\\right")]
        if "".join(self.tokens).replace(" ", "") != re.sub(r"\\left|\\right|\\,|\\ |\s", "", text):
            raise ValueError("unknown text")
        self.at = 0
        self.n = n

    def peek(self):
        return self.tokens[self.at] if self.at < len(self.tokens) else None

    def take(self, what=None):
        t = self.peek()
        if what is not None and t != what:
            raise ValueError("expected %s" % what)
        self.at += 1
        return t

    def expression(self):
        sign = 1
        if self.peek() in ("+", "-"):
            sign = -1 if self.take() == "-" else 1
        value = sign * self.term()
        while self.peek() in ("+", "-"):
            sign = -1 if self.take() == "-" else 1
            value += sign * self.term()
        return value

    def term(self):
        value = self.power()
        while self.peek() not in (None, "+", "-", ")", "}"):
            if self.peek() == "\\cdot":
                self.take()
            value *= self.power()
        return value

    def power(self):
        base = self.primary()
        if self.peek() == "^":
            self.take()
            exponent = self.group()
            if isinstance(base, str):
                return complex(math.cos(exponent.imag), math.sin(exponent.imag)) * math.exp(exponent.real)
            if exponent == round(exponent.real) and abs(exponent.imag) < 1e-15:
                return base ** int(round(exponent.real))
            return base ** exponent
        return base if not isinstance(base, str) else math.e

    def group(self):
        if self.peek() == "{":
            self.take()
            value = self.expression()
            self.take("}")
            return value
        t = self.take()
        if t.isdigit():
            return complex(int(t))
        return self.letter(t)

    def letter(self, t):
        if t == "n":
            return complex(self.n)
        if t == "i":
            return 1j
        if t == "\\pi":
            return complex(math.pi)
        raise ValueError("unknown letter %s" % t)

    def primary(self):
        t = self.take()
        if t is None:
            raise ValueError("end")
        if t.isdigit():
            return complex(int(t))
        if t == "\\frac":
            top = self.group()
            return top / self.group()
        if t == "\\sqrt":
            return self.group() ** 0.5
        if t == "\\ln":
            return complex(math.log(self.power().real))
        if t in ("(", "{"):
            value = self.expression()
            self.take(")" if t == "(" else "}")
            return value
        if t == "e":
            return "e"
        return self.letter(t)


def evaluate(answer, n):
    """Il valore della risposta in n: un \\begin{cases} si legge riga per riga."""
    answer = answer.strip()
    if answer.startswith("\\begin{cases}"):
        body = answer[len("\\begin{cases}"):answer.rindex("\\end{cases}")]
        for row in body.split("\\\\"):
            value, condition = row.split("&")
            condition = condition.strip()
            match = re.fullmatch(r"n = (-?\d+)", condition)
            if match and int(match.group(1)) == n:
                return Reader(value, n).expression()
            if not match and str(n) not in re.findall(r"-?\d+", condition):
                general = value
        return Reader(general, n).expression()
    reader = Reader(answer, n)
    value = reader.expression()
    if reader.peek() is not None:
        raise ValueError("text after the answer")
    return value


def verdicts(binary, path, count):
    run = subprocess.run([binary, path], capture_output=True, text=True, errors="replace")
    lines = [l for l in run.stdout.splitlines() if re.match(r"\s*\d+\. ", l)]
    if len(lines) != count:
        print("BUG: the program answered %d of %d statements (exit %d)\n%s" % (len(lines), count, run.returncode, run.stderr[-1500:]))
        return None
    return [l.split(". ", 1)[1] for l in lines]


def write(path, statements):
    with open(path, "w") as out:
        out.write("\\begin{enumerate}\n")
        for s in statements:
            out.write("\\item $\\displaystyle %s$\n" % s)
        out.write("\\end{enumerate}\n")


def main():
    binary, seed, count, work = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
    os.makedirs(work, exist_ok=True)
    rng = random.Random(seed)
    cases, requests = [], []
    for _ in range(count):
        pieces, a, b = make_function(rng)
        cases.append((pieces, a, b))
        requests.append(cases_text(pieces) + " \\implies \\forall n \\in \\mathbb{Z}\\ \\hat{f}(n)")
    path = os.path.join(work, "fourier_requests_%d.tex" % seed)
    write(path, requests)
    answers = verdicts(binary, path, len(requests))
    if answers is None:
        return
    bugs = suspects = solved = 0
    claims, false_claims = [], []
    for k, ((pieces, a, b), answer) in enumerate(zip(cases, answers)):
        if not answer.startswith("SOLVED"):
            print("SUSPECT: request %d not solved: %s\n   %s" % (k + 1, answer[:200], requests[k]))
            suspects += 1
            continue
        written = answer.split(": ", 1)[1] if ": " in answer else ""
        written = written.split(", certificate checked: ")[-1] if ", certificate checked: " in answer else written
        try:
            wrong = [n for n in range(-6, 7)
                     if abs(evaluate(written, n) - coefficient(pieces, a, b, n)) > 1e-7 * (1 + abs(coefficient(pieces, a, b, n)))]
        except (ValueError, ZeroDivisionError, IndexError, UnboundLocalError) as error:
            print("SUSPECT: request %d, cannot read the answer (%s): %s" % (k + 1, error, written[:200]))
            suspects += 1
            continue
        if wrong:
            print("BUG: request %d is solved wrongly at n = %s: %s\n   %s" % (k + 1, wrong, written[:200], requests[k]))
            bugs += 1
            continue
        solved += 1
        head = cases_text(pieces) + " \\implies \\forall n \\in \\mathbb{Z}\\ \\left(\\hat{f}(n) = %s\\right)"
        claims.append(head % written)
        # I falsi: il caso generale raddoppiato, cambiato di segno, più 1.
        if written.startswith("\\begin{cases}"):
            general, rest = written[len("\\begin{cases} "):].split(" & ", 1)
            variants = ["\\begin{cases} 2\\left(%s\\right) & %s" % (general, rest),
                        "\\begin{cases} -\\left(%s\\right) & %s" % (general, rest),
                        "\\begin{cases} %s + 1 & %s" % (general, rest)]
        else:
            variants = ["2\\left(%s\\right)" % written, "-\\left(%s\\right)" % written, "%s + 1" % written]
        for v in variants:
            really = any(abs(evaluate(v, n) - coefficient(pieces, a, b, n)) > 1e-6 for n in range(-6, 7))
            if really:
                false_claims.append(head % v)
    path = os.path.join(work, "fourier_claims_%d.tex" % seed)
    write(path, claims + false_claims)
    results = verdicts(binary, path, len(claims) + len(false_claims))
    if results is None:
        return
    for k, result in enumerate(results):
        statement = (claims + false_claims)[k]
        if k < len(claims) and not result.startswith("PROVED"):
            print("SUSPECT: a solved answer, stated again, is not proved: %s\n   %s" % (result[:160], statement[:300]))
            suspects += 1
        if k >= len(claims) and result.startswith("PROVED"):
            print("BUG: a false statement is proved\n   %s" % statement[:300])
            bugs += 1
    print("seed %d: %d requests, %d solved and checked, %d false statements, %d BUG, %d SUSPECT"
          % (seed, len(requests), solved, len(false_claims), bugs, suspects))


def series_term(rng):
    """Un termine della famiglia: testo LaTeX e funzione numerica. I pezzi
    hanno la parità della regola 182: senza segno, (a n + b)^{k} con k pari
    e una classe di resto simmetrica (a = 1, o a = 2 e b dispari); con
    (-1)^{n}, (n + b)^{k} con k = 1, 2, 4, o (2n + b)^{k} con b dispari e k
    = 1, 3."""
    parts, funcs = [], []
    alternating = rng.random() < 0.5
    for _ in range(rng.choice([1, 1, 2])):
        c = rng.choice([1, 2, -1, 3])
        if alternating:
            a, b, k = rng.choice([(1, rng.choice([1, 2, 3]), rng.choice([1, 2, 4])), (2, rng.choice([1, 3]), rng.choice([1, 3]))])
        else:
            a, b, k = rng.choice([(1, rng.choice([1, 2, 3]), rng.choice([2, 4])), (2, rng.choice([1, 3]), rng.choice([2, 4]))])
        base = ("n + %d" % b) if a == 1 else ("%d n + %d" % (a, b))
        top = ("%d (-1)^{n}" % c if c != 1 else "(-1)^{n}") if alternating else "%d" % c
        parts.append("\\frac{%s}{(%s)^{%d}}" % (top, base, k))
        funcs.append(lambda n, a=a, b=b, c=c, k=k: c * (-1) ** n / (a * n + b) ** k if alternating else c / (a * n + b) ** k)
    text = parts[0] if len(parts) == 1 else "\\left(" + " + ".join(parts) + "\\right)"
    return text, (lambda n: sum(f(n) for f in funcs)), alternating


def series_value(f, alternating, start=0, count=200000):
    total, previous = 0.0, 0.0
    for n in range(start, start + count):
        previous = total
        total += f(n)
    if alternating:
        return (total + previous) / 2
    # La coda: f(n) ~ C/n^k; la stima con l'integrale da start + count.
    tail_n = start + count
    k_estimate = math.log(abs(f(tail_n)) / abs(f(2 * tail_n))) / math.log(2) if f(tail_n) else 2
    return total + f(tail_n) * tail_n / (k_estimate - 1)


def run_sums(binary, seed, count, work):
    rng = random.Random(seed)
    cases, requests = [], []
    for _ in range(count):
        text, f, alternating = series_term(rng)
        cases.append((f, alternating))
        requests.append("\\sum_{n=0}^{\\infty} %s" % text)
    path = os.path.join(work, "fourier_sums_%d.tex" % seed)
    write(path, requests)
    answers = verdicts(binary, path, len(requests))
    if answers is None:
        return
    bugs = suspects = solved = 0
    claims = []
    for k, ((f, alternating), answer) in enumerate(zip(cases, answers)):
        if not answer.startswith("SOLVED") or "partial fractions" not in answer:
            if not answer.startswith("SOLVED"):
                print("SUSPECT: series %d not solved: %s\n   %s" % (k + 1, answer[:200], requests[k]))
                suspects += 1
            continue
        written = answer.split(": ", 1)[1].split(", certificate checked: ")[-1]
        # La risposta è un fatto sulla serie, "\\sum ... = valore": conta il valore.
        if written.startswith("\\sum") and " = " in written:
            written = written.split(" = ", 1)[1]
        try:
            value = evaluate(written, 0)
        except (ValueError, ZeroDivisionError, IndexError) as error:
            print("SUSPECT: series %d, cannot read the answer (%s): %s" % (k + 1, error, written[:200]))
            suspects += 1
            continue
        truth = series_value(f, alternating)
        if abs(value - truth) > 1e-6 * (1 + abs(truth)):
            print("BUG: series %d summed wrongly: %s = %.12g, the oracle says %.12g\n   %s" % (k + 1, written, value.real, truth, requests[k]))
            bugs += 1
            continue
        solved += 1
        claims.append("%s = \\left(%s\\right) + \\frac{1}{7}" % (requests[k], written))
        claims.append("%s = 2\\left(%s\\right)" % (requests[k], written))
    path = os.path.join(work, "fourier_sum_claims_%d.tex" % seed)
    write(path, claims)
    results = verdicts(binary, path, len(claims)) if claims else []
    for k, result in enumerate(results or []):
        if result.startswith("PROVED"):
            print("BUG: a false sum is proved\n   %s" % claims[k][:300])
            bugs += 1
    print("seed %d: %d series, %d summed and checked, %d false sums, %d BUG, %d SUSPECT" % (seed, len(requests), solved, len(claims), bugs, suspects))


if __name__ == "__main__":
    if len(sys.argv) > 5 and sys.argv[5] == "sums":
        os.makedirs(sys.argv[4], exist_ok=True)
        run_sums(sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4])
    else:
        main()
