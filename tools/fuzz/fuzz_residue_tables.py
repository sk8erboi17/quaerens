"""Fuzzing differenziale dei resti di polinomi interi per dei numeri (18r-c, 18r-d).

Uso: python3 -I fuzz_residue_tables.py <eseguibile> <checker> <seme> <quanti> <cartella di lavoro>

Genera enunciati con una, due o tre variabili intere, quantificate con "per
ogni" o "esiste" su Z, N, N0 o su uno di questi meno un punto, la cui
condizione è una combinazione con i connettivi di

    P \\bmod m  confrontato con un numero o con Q \\bmod m'
    P = m \\cdot (P \\operatorname{div} m) + c        P - m \\cdot (P \\operatorname{div} m)  confrontato con un numero
    (P \\bmod m) \\bmod m'        (P \\operatorname{div} m) \\bmod m'        P \\bmod (-m)
    m \\mid P        m \\nmid P        P \\equiv Q \\pmod{m}

con P e Q polinomi a coefficienti interi e m un numero; anche la negazione
di una congruenza, e, con una sola lettera su N o N0, il resto di una somma
finita \\sum_{k=1}^{x} B(k) il cui valore è un polinomio a coefficienti
interi (B(k) = F(k) - F(k - 1), con F a coefficienti interi e F(0) = 0),
da sola o per un fattore x + c: la ricerca composizionale la taglia con il
suo valore, e il resto lo decide la regola. Una parte sono
richieste di soluzioni, \\{x \\in \\mathbb{Z} \\mid condizione\\}, e una
parte ha una sola lettera e un resto confrontato con la lettera stessa,
P \\bmod m \\le x + c, la cui verità non è periodica: la regola dei resti
non deve deciderli, e se un'altra regola li decide il verdetto si
ricontrolla lo stesso.

L'oracolo è scritto qui e non chiama mai il programma. Ha il suo quoziente
e il suo resto euclidei (resto tra 0 e |m| - 1, quoziente (a - resto)/m) e
calcola ogni condizione con gli interi di Python; una somma la calcola
sommando i suoi termini, non con il suo valore chiuso. Una somma con il
valore F(x) ha il periodo di F tra gli x >= 0, dove vale F(x) = somma: per
questo con le somme le lettere stanno in N o N0. Per gli enunciati
periodici prova, per ogni variabile, tutti i resti modulo L, dove L è il
prodotto di tutti i moduli scritti: un multiplo del periodo anche per un
quoziente dentro un resto, perché se P cambia di un multiplo di m m', P
\\operatorname{div} m cambia di un multiplo di m'. Concretamente prova due
periodi interi consecutivi di ogni insieme, che contengono ogni resto, e
come controllo di sé rifà il conto su una finestra spostata (ORACLE se le
due non sono d'accordo). Per gli enunciati non periodici prova tutti gli
interi in una finestra larga: oltre |m| il confronto con la lettera non
cambia più, quindi anche lì il conto è completo.

Poi i certificati con la tabella dei resti (period e class, 202 di
checker.c) che il programma ha scritto si alterano e si danno al
verificatore indipendente, <checker>: con l'esito scambiato (holds e
fails), che per l'oracolo è falso; con un resto di una riga cambiato; con
l'ultima riga tolta. Nessuno dei tre deve essere accettato.

BUG: dimostrato un enunciato falso, dichiarato falso un enunciato vero, un
controesempio che non lo è, soluzioni diverse da quelle vere, un
enunciato non periodico deciso provando i resti, oppure una tabella
alterata accettata dal verificatore. In fondo il riepilogo:
quanti decisi, quanti dimostrati con un certificato, quanti FALSO con un
controesempio, quanti non decisi e con quali motivi.
"""
import math
import os
import random
import re
import subprocess
import sys

MR, CHECKER, SEED, COUNT, WORK = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5]

rnd = random.Random(SEED)

SETS = [("Z", None), ("Z", None), ("N", None), ("N0", None), ("Z", 0), ("N", 1), ("Z", 2)]
SET_TEX = {"Z": r"\mathbb{Z}", "N": r"\mathbb{N}", "N0": r"\mathbb{N}_{0}"}
MONOS = [(), ("x",), ("y",), ("z",), ("x", "x"), ("x", "y"), ("y", "y"), ("x", "z"), ("x", "x", "x"), ("x", "y", "y"), ("x", "x", "x", "x")]
RELATIONS = {"=": lambda a, b: a == b, r"\ne": lambda a, b: a != b, "<": lambda a, b: a < b,
             r"\le": lambda a, b: a <= b, ">": lambda a, b: a > b, r"\ge": lambda a, b: a >= b}


def rem(a, m):
    """Il resto euclideo di a per m != 0: tra 0 e |m| - 1."""
    return a % abs(m)


def quo(a, m):
    """Il quoziente euclideo: a = m q + rem(a, m)."""
    return (a - rem(a, m)) // m


def set_has(s, v):
    kind, hole = s
    return (kind == "Z" or v >= (1 if kind == "N" else 0)) and v != hole


def set_tex(s):
    return SET_TEX[s[0]] + ("" if s[1] is None else r" \setminus \{%d\}" % s[1])


def set_window(s, start, size):
    """size elementi consecutivi dell'insieme, a partire dal primo non minore di start."""
    out, v = [], start
    while len(out) < size:
        if set_has(s, v):
            out.append(v)
        v += 1
    return out


class Case:
    def __init__(self):
        self.solve = rnd.random() < 0.15
        self.aperiodic = not self.solve and rnd.random() < 0.1
        self.sums = not self.solve and not self.aperiodic and rnd.random() < 0.25
        count = 1 if self.solve or self.aperiodic or self.sums else rnd.choice([1, 1, 2, 2, 3])
        self.vars = list("xyz")[:count]
        self.sets = [rnd.choice(SETS) for _ in self.vars]
        if self.sums:
            self.sets = [rnd.choice([("N", None), ("N0", None)])]
        self.quant = [rnd.choice("AAE") for _ in self.vars]
        # Moduli piccoli con più variabili: l'oracolo prova (2 L)^k casi.
        self.choices = {1: [2, 3, 4, 5, 6, 7, 8, 9, 10, 12], 2: [2, 3, 4, 5, 6], 3: [2, 3, 4]}[count]
        self.moduli = []
        if self.aperiodic:
            m = rnd.choice(self.choices)
            self.moduli.append(m)
            self.matrix = ("cmp", ("rem", self.random_poly(), m), rnd.choice([r"\le", "<", r"\ge"]), ("letter", rnd.randint(-2, 3)))
        else:
            self.matrix = self.random_matrix(rnd.choice([0, 0, 1, 1, 2]))
        self.period = 1
        for m in self.moduli:
            self.period *= m

    def modulus(self):
        m = rnd.choice(self.choices)
        self.moduli.append(m)
        return m

    def random_poly(self):
        monos = [m for m in MONOS if all(v in self.vars for v in m)]
        poly = {}
        for _ in range(rnd.choice([1, 2, 2, 3])):
            poly[rnd.choice(monos)] = rnd.choice([-5, -3, -2, -1, 1, 1, 1, 2, 3, 4, 7])
        return poly

    def random_sum(self):
        """Il valore chiuso F di una somma: coefficienti interi, F(0) = 0, grado da 1 a 3."""
        while True:
            closed = [0] + [rnd.choice([-3, -2, -1, 0, 1, 1, 2, 3, 4]) for _ in range(rnd.choice([1, 2, 3]))]
            if any(closed[1:]):
                return closed

    def random_term(self):
        """Un'espressione il cui valore dipende solo dai resti: un resto, o un resto di un resto o di un quoziente."""
        if self.sums and rnd.random() < 0.8:
            return ("sumrem", self.random_sum(), self.modulus(), rnd.choice([None, None, rnd.randint(-2, 3)]))
        kind = rnd.choice(["rem", "rem", "rem", "negrem", "nested", "divrem"])
        if kind == "rem":
            return ("rem", self.random_poly(), self.modulus())
        if kind == "negrem":
            return ("negrem", self.random_poly(), self.modulus())
        inner = ("rem" if kind == "nested" else "quo", self.random_poly(), self.modulus())
        return ("remof", inner, self.modulus())

    def random_matrix(self, depth):
        if depth == 0:
            kind = rnd.choice(["cmp", "cmp", "cmp2", "divid", "divcmp", "mid", "nmid", "equiv", "nequiv"])
            if self.sums:
                kind = rnd.choice(["cmp", "cmp", "cmp", "cmp2"])
            if kind == "cmp":
                term = self.random_term()
                return ("cmp", term, rnd.choice(list(RELATIONS)), ("num", rnd.randint(-1, 4)))
            if kind == "cmp2":
                return ("cmp", self.random_term(), rnd.choice(list(RELATIONS)), self.random_term())
            if kind == "divid":
                return ("divid", self.random_poly(), self.modulus(), rnd.choice([0, 0, 1]))
            if kind == "divcmp":
                return ("divcmp", self.random_poly(), self.modulus(), rnd.choice(list(RELATIONS)), rnd.randint(-1, 3))
            if kind in ("equiv", "nequiv"):
                return (kind, self.random_poly(), self.random_poly(), self.modulus())
            return (kind, self.modulus(), self.random_poly())
        op = rnd.choice(["and", "or", "imp", "iff", "not"])
        if op == "not":
            return ("not", self.random_matrix(depth - 1))
        return (op, self.random_matrix(depth - 1), self.random_matrix(depth - 1))

    # --- Oracolo -------------------------------------------------------------
    @staticmethod
    def value(poly, env):
        total = 0
        for mono, c in poly.items():
            term = c
            for v in mono:
                term *= env[v]
            total += term
        return total

    @staticmethod
    def closed(closed, k):
        return sum(c * k ** i for i, c in enumerate(closed))

    def sum_value(self, closed, x):
        """La somma dei termini B(k) = F(k) - F(k - 1) per k da 1 a x: vuota se x < 1."""
        return sum(self.closed(closed, k) - self.closed(closed, k - 1) for k in range(1, x + 1))

    def term(self, t, env):
        kind = t[0]
        if kind == "sumrem":
            value = self.sum_value(t[1], env["x"])
            if t[3] is not None:
                value *= env["x"] + t[3]
            return rem(value, t[2])
        if kind == "num":
            return t[1]
        if kind == "letter":
            return env["x"] + t[1]
        if kind == "rem":
            return rem(self.value(t[1], env), t[2])
        if kind == "negrem":
            return rem(self.value(t[1], env), -t[2])
        if kind == "quo":
            return quo(self.value(t[1], env), t[2])
        return rem(self.term(t[1], env), t[2])  # remof

    def holds(self, m, env):
        kind = m[0]
        if kind == "cmp":
            return RELATIONS[m[2]](self.term(m[1], env), self.term(m[3], env))
        if kind == "divid":
            p = self.value(m[1], env)
            return p == m[2] * quo(p, m[2]) + m[3]
        if kind == "divcmp":
            p = self.value(m[1], env)
            return RELATIONS[m[3]](p - m[2] * quo(p, m[2]), m[4])
        if kind in ("mid", "nmid"):
            return (self.value(m[2], env) % m[1] == 0) == (kind == "mid")
        if kind in ("equiv", "nequiv"):
            return ((self.value(m[1], env) - self.value(m[2], env)) % m[3] == 0) == (kind == "equiv")
        if kind == "not":
            return not self.holds(m[1], env)
        a = self.holds(m[1], env)
        if kind == "and":
            return a and self.holds(m[2], env)
        if kind == "or":
            return a or self.holds(m[2], env)
        if kind == "imp":
            return (not a) or self.holds(m[2], env)
        return a == self.holds(m[2], env)

    def window(self, level, shift):
        if self.aperiodic:
            return [v for v in range(-3 * self.period - 50, 3 * self.period + 51) if set_has(self.sets[level], v)]
        return set_window(self.sets[level], shift, 2 * self.period)

    def truth(self, shift, level=0, env=None):
        """Verità dell'enunciato: per ogni variabile due periodi a partire da shift, o la finestra larga."""
        env = env or {}
        if level == len(self.vars):
            return self.holds(self.matrix, env)
        universal = self.quant[level] == "A"
        for v in self.window(level, shift):
            env[self.vars[level]] = v
            if self.truth(shift, level + 1, env) != universal:
                return not universal
        return universal

    # --- Scrittura -----------------------------------------------------------
    @staticmethod
    def poly_tex(poly):
        terms = []
        for mono, c in sorted(poly.items(), key=lambda t: (-len(t[0]), t[0])):
            letters = "".join(v if mono.count(v) == 1 else "%s^{%d}" % (v, mono.count(v)) for v in sorted(set(mono)))
            size = abs(c)
            body = (str(size) if (size != 1 or not letters) else "") + letters
            terms.append(("-" if c < 0 else "+", body))
        text = ("-" if terms[0][0] == "-" else "") + terms[0][1]
        for sign, body in terms[1:]:
            text += " %s %s" % (sign, body)
        return "(" + text + ")"

    def body_tex(self, closed):
        """Il termine B(k) = F(k) - F(k - 1), sviluppato, nella lettera k."""
        body = {}
        for i, c in enumerate(closed):
            for j in range(i):          # (k - 1)^i = somma di binom(i, j) k^j (-1)^(i - j)
                body[j] = body.get(j, 0) - c * math.comb(i, j) * (-1) ** (i - j)
        poly = {("k",) * j: c for j, c in body.items() if c}
        return self.poly_tex(poly) if poly else "(0)"

    def term_tex(self, t):
        kind = t[0]
        if kind == "sumrem":
            text = r"(\sum_{k=1}^{x} %s)" % self.body_tex(t[1])
            if t[3] is not None:
                text = r"(%s) \cdot (x %s %d)" % (text, "+" if t[3] >= 0 else "-", abs(t[3]))
            return r"(%s \bmod %d)" % (text, t[2])
        if kind == "num":
            return str(t[1])
        if kind == "letter":
            return "x" if t[1] == 0 else "x %s %d" % ("+" if t[1] > 0 else "-", abs(t[1]))
        if kind == "rem":
            return r"(%s \bmod %d)" % (self.poly_tex(t[1]), t[2])
        if kind == "negrem":
            return r"(%s \bmod (-%d))" % (self.poly_tex(t[1]), t[2])
        if kind == "quo":
            return r"(%s \operatorname{div} %d)" % (self.poly_tex(t[1]), t[2])
        return r"(%s \bmod %d)" % (self.term_tex(t[1]), t[2])

    def matrix_tex(self, m):
        kind = m[0]
        if kind == "cmp":
            return r"%s %s %s" % (self.term_tex(m[1]), m[2], self.term_tex(m[3]))
        if kind == "divid":
            tail = "" if m[3] == 0 else " + %d" % m[3]
            return r"%s = %d \cdot (%s \operatorname{div} %d)%s" % (self.poly_tex(m[1]), m[2], self.poly_tex(m[1]), m[2], tail)
        if kind == "divcmp":
            return r"%s - %d \cdot (%s \operatorname{div} %d) %s %d" % (self.poly_tex(m[1]), m[2], self.poly_tex(m[1]), m[2], m[3], m[4])
        if kind in ("mid", "nmid"):
            return r"%d \%s %s" % (m[1], kind, self.poly_tex(m[2]))
        if kind == "equiv":
            return r"%s \equiv %s \pmod{%d}" % (self.poly_tex(m[1]), self.poly_tex(m[2]), m[3])
        if kind == "nequiv":
            return r"\lnot (%s \equiv %s \pmod{%d})" % (self.poly_tex(m[1]), self.poly_tex(m[2]), m[3])
        if kind == "not":
            return r"\lnot (%s)" % self.matrix_tex(m[1])
        op = {"and": r"\land", "or": r"\lor", "imp": r"\implies", "iff": r"\iff"}[kind]
        return "(%s) %s (%s)" % (self.matrix_tex(m[1]), op, self.matrix_tex(m[2]))

    def tex(self):
        if self.solve:
            return r"\{x \in %s \mid %s\}" % (set_tex(self.sets[0]), self.matrix_tex(self.matrix))
        prefix = "".join(r"%s %s \in %s\ " % (r"\forall" if q == "A" else r"\exists", v, set_tex(s))
                         for v, q, s in zip(self.vars, self.quant, self.sets))
        return prefix + "(" + self.matrix_tex(self.matrix) + ")"

    # --- Controllo -----------------------------------------------------------
    @staticmethod
    def answer_predicate(answer):
        """Le soluzioni scritte come un predicato su x: classi di resto, il
        complemento di una disgiunzione di classi (\\neg(...)) e confronti di
        x con numeri, uniti da \\land e \\lor. None se il testo esce da
        questa forma."""
        t = re.sub(r"x \\equiv (-?\d+) \\pmod\{(\d+)\}", r"((x - (\1)) % \2 == 0)", answer)
        t = re.sub(r"(-?\d+) \\le x \\le (-?\d+)", r"(\1 <= x <= \2)", t)
        t = t.replace(r"\neg(", " not (").replace(r"\land", " and ").replace(r"\lor", " or ")
        t = t.replace(r"\ge", ">=").replace(r"\le", "<=").replace(r"\ne", "!=")
        t = re.sub(r"(?<![<>!=])=(?!=)", "==", t)
        if not re.fullmatch(r"[\sx0-9()%=<>!+\-a-z]*", t) or re.search(r"[a-wyz]{2,}", t.replace("and", "").replace("or", "").replace("not", "")):
            return None
        try:
            code = compile(t.strip(), "<answer>", "eval")
        except SyntaxError:
            return None
        return lambda v: bool(eval(code, {"__builtins__": {}}, {"x": v}))

    def check_solutions(self, answer):
        """Confronta le soluzioni scritte con la condizione, intero per intero, su due periodi."""
        classes = [(int(r), int(d)) for r, d in re.findall(r"x \\equiv (-?\d+) \\pmod\{(\d+)\}", answer)]
        everything, nothing = answer.startswith(r"\forall"), answer.startswith(r"\nexists")
        written = None if everything or nothing else self.answer_predicate(answer)
        if written is None and not everything and not nothing:
            return [("BUG", "the solutions cannot be read: %s" % answer)]
        span = 2 * self.period
        for _, d in classes:
            span = span * d // math.gcd(span, d)
        for v in set_window(self.sets[0], -span, 2 * span):
            said = everything or (not nothing and written(v))
            if said != self.holds(self.matrix, {"x": v}):
                return [("BUG", "x = %d is %sa solution, but the answer is %s" % (v, "not " if said else "", answer))]
        return []

    def check(self, verdict, text):
        out = []
        if self.aperiodic and "by trying every remainder" in text:
            out.append(("BUG", "a statement that is not periodic was decided by trying every remainder"))
        if self.solve:
            if verdict == "S":
                return out + self.check_solutions(text.split(": ", 1)[1])
            return out + ([("BUG", "a solution set was answered with a truth value")] if verdict in ("P", "R") else [])
        if verdict not in ("P", "R"):
            return out
        truth = self.truth(-3)
        if not self.aperiodic and truth != self.truth(7 * self.period + 5):
            out.append(("ORACLE", "the two windows of the oracle disagree"))
        if truth != (verdict == "P"):
            out.append(("BUG", "the statement is %s but the verdict is %s" % (truth, verdict)))
        # Un controesempio di un enunciato di soli "per ogni" si ricalcola.
        if verdict == "R" and "counterexample " in text and set(self.quant) == {"A"}:
            values = dict((name, int(v)) for name, v in re.findall(r"(\w) = (-?\d+)", text.split("counterexample ", 1)[1]))
            if set(values) == set(self.vars):
                inside = all(set_has(s, values[v]) for v, s in zip(self.vars, self.sets))
                if not inside or self.holds(self.matrix, values):
                    out.append(("BUG", "the counterexample does not falsify the statement"))
        return out


def main():
    cases = []
    while len(cases) < COUNT:
        case = Case()
        # L^k casi per finestra, al più qualche decina di migliaia.
        if (2 * case.period) ** len(case.vars) <= 40000:
            cases.append(case)
    path = os.path.join(WORK, "fuzz_residue_tables_%d.tex" % SEED)
    with open(path, "w", encoding="utf-8") as out:
        out.write("\\begin{enumerate}\n")
        for case in cases:
            out.write("\\item $\\displaystyle %s$\n" % case.tex())
        out.write("\\end{enumerate}\n")
    certificates = os.path.join(WORK, "fuzz_residue_tables_%d.cert" % SEED)
    run = subprocess.run([MR, "--certificates", certificates, path], capture_output=True, text=True, timeout=3600)
    lines = [l for l in run.stdout.splitlines() if re.match(r"\s*\d+\. ", l)]
    if len(lines) != len(cases) or run.returncode not in (0, 1):
        print("BUG: the program answered %d of %d statements (exit %d)\n%s" % (len(lines), len(cases), run.returncode, run.stderr[-2000:]))
        return
    tally, reasons = {}, {}
    counts = {"decided": 0, "proved with a certificate": 0, "proved without a certificate": 0, "false with a counterexample": 0,
              "false without a counterexample": 0, "solved with a certificate": 0, "not decided": 0}
    for number, (case, line) in enumerate(zip(cases, lines), 1):
        text = line.split(". ", 1)[1]
        verdict = ("P" if text.startswith("PROVED") else "R" if text.startswith("FALSE") else "S" if text.startswith("SOLVED")
                   else "N" if text.startswith("NOT PROVED") else "U")
        checked = "certificate checked" in text
        key = ("solve" if case.solve else "aperiodic" if case.aperiodic else "sum" if case.sums else "%d var" % len(case.vars), verdict)
        tally[key] = tally.get(key, 0) + 1
        if verdict in ("P", "R", "S"):
            counts["decided"] += 1
        if verdict == "P":
            counts["proved with a certificate" if checked else "proved without a certificate"] += 1
        elif verdict == "R":
            counts["false with a counterexample" if "counterexample " in text else "false without a counterexample"] += 1
        elif verdict == "S":
            counts["solved with a certificate"] += checked
        else:
            counts["not decided"] += 1
            reason = re.sub(r"at characters \d+-\d+ ", "", re.sub(r"fragment: .*", "", text))
            reason = re.sub(r" The typed statement.*| Method detail.*", "", reason)[:150]
            reasons[reason] = reasons.get(reason, 0) + 1
            if not case.aperiodic:
                print("NOTE %d: %s\n      %s" % (number, text[:100], case.tex()))
        for severity, message in case.check(verdict, text):
            print("%s %d [%s]: %s\n      %s" % (severity, number, text[:60], message, case.tex()))
    print("seed %d: %s" % (SEED, ", ".join("%s %s=%d" % (k[0], k[1], v) for k, v in sorted(tally.items()))))
    print("counts: " + ", ".join("%s %d" % (k, v) for k, v in counts.items()))
    for reason, n in sorted(reasons.items(), key=lambda r: -r[1]):
        print("  not decided %d: %s" % (n, reason))
    altered_tables(certificates)


def altered_tables(path):
    """Le tabelle dei resti scritte dal programma, alterate in tre modi, al verificatore: nessuna accettata."""
    with open(path, encoding="utf-8") as f:
        text = f.read()
    tables = [c + "end\n" for c in re.split(r"(?m)^end\n", text) if "\nperiod " in c and c.lstrip().startswith("certificate numbers")]
    variants = []
    for table in tables:
        table = table.lstrip()
        variants.append(table.replace("\nholds\n", "\nfails\n") if "\nholds\n" in table else table.replace("\nfails\n", "\nholds\n"))
        rows = [m for m in re.finditer(r"(?m)^class [^\n]*:( \d+)+$", table)]
        if rows and rows[0].group(0).split(":")[1].strip():
            row = rnd.choice(rows)
            values = row.group(0).split(":")
            numbers = values[1].split()
            k = rnd.randrange(len(numbers))
            numbers[k] = str(int(numbers[k]) + 1)
            variants.append(table[:row.start()] + values[0] + ": " + " ".join(numbers) + table[row.end():])
        if rows:
            last = rows[-1]
            variants.append(table[:last.start()] + table[last.end() + 1:])
    if not variants:
        print("tables: none written")
        return
    altered = os.path.join(WORK, "fuzz_residue_tables_%d_altered.cert" % SEED)
    with open(altered, "w", encoding="utf-8") as f:
        f.write("\n".join(variants))
    run = subprocess.run([CHECKER, altered], capture_output=True, text=True, timeout=3600)
    answers = [l for l in run.stdout.splitlines() if re.match(r"\s*\d+\. ", l)]
    accepted = [i for i, l in enumerate(answers, 1) if "ACCEPTED" in l.split(". ", 1)[1][:9]]
    if len(answers) != len(variants):
        print("BUG: the checker answered %d of %d altered tables" % (len(answers), len(variants)))
    for i in accepted:
        print("BUG: altered table %d accepted:\n%s" % (i, variants[i - 1]))
    print("tables: %d written, %d altered, %d accepted" % (len(tables), len(variants), len(accepted)))


main()
