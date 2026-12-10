"""Fuzzing differenziale delle divisioni esatte per un numero (18p-23d; 20k-f di checker.c).

Uso: python3 -I fuzz_exact_division.py <eseguibile> <checker> <seme> <quanti> <cartella di lavoro>

Ogni caso parte da un dividendo P(i), un polinomio a coefficienti interi
(c (i + a_1) ... (i + a_d), a volte più m Q(i)), e da un divisore m, un
numero diverso da zero: esatto se m divide P in ogni intero, oppure no. Con
F(i) = \\sum_{k=0}^{i-1} P(k)/m, il polinomio a coefficienti razionali
calcolato qui per interpolazione, e L il minimo comune multiplo dei suoi
denominatori, G = L F ha coefficienti interi. Le domande sono di quattro
specie:

    vc       \\forall s, i \\in \\mathbb{Z}\\ (L s = G(i) \\implies L(s + P(i) \\operatorname{div} m) = G(i + 1))
             la condizione del corpo di un ciclo, per Quaerens Math;
    triple   [n \\ge 0]\\ s := 0;\\ i := 0;\\ \\mathbf{while}\\ i < n\\ \\mathbf{invariant}\\ L s = G(i) \\land 0 \\le i \\le n
             \\ldots\\ s := s + (P(i)) \\operatorname{div} m;\\ i := i + 1\\ \\mathbf{od}\\ [L s = G(n)],
             per Quaerens CS (--cs), a volte con la postcondizione spostata di
             un numero, a volte in correttezza parziale;
    weak     la stessa tripla con una divisione esatta ma con le annotazioni
             sbagliate (l'invariante senza i \\le n, la misura i): il
             programma fa ciò che promette, ma una condizione è falsa;
    improve  la richiesta \\mathbf{improve} della tripla vera, in un modello in
             cui ogni operazione costa 1.

L'oracolo è scritto qui e non chiama mai il programma. Ha il suo quoziente
euclideo. Per vc la verità si calcola sui valori di i: la conclusione, dove
vale l'ipotesi (L divide G(i), s = G(i)/L), dice L quo(P(i), m) = G(i + 1) -
G(i) = L P(i)/m, cioè che m divide P(i); poiché G ha coefficienti interi,
G(i) modulo L e P(i) modulo |m| hanno periodo L e |m|, e un periodo intero
lcm(L, |m|) di valori di i decide; come controllo di sé l'oracolo rifà il
conto sul periodo prima (ORACLE se non sono d'accordo). Per le triple
esegue il ciclo con gli interi di Python per n da 0 a 40: una tripla è vera
se la divisione è esatta e la postcondizione non è spostata (allora la
somma è F(n) per ogni n, per costruzione), e falsa altrimenti, con il primo
n in cui la postcondizione non vale. Per improve esegue il programma
consegnato, tradotto in Python, sugli stessi n.

Poi i certificati: in quelli delle vc dimostrate con una voce exact il
divisore si cambia con uno che non divide P, e l'enunciato cambiato si dà
al verificatore indipendente, <checker>, se per l'oracolo è falso: nessuno
deve essere accettato.

BUG: dimostrata una condizione falsa o una tripla falsa, dichiarata falsa
una cosa vera, un controesempio o un ingresso che non lo è, una tripla con
annotazioni sbagliate dimostrata, un programma migliorato che calcola
un'altra cosa, un certificato alterato accettato. In fondo il riepilogo:
quanti decisi, quanti dimostrati con ogni certificato, quanti FALSO con un
controesempio o un'esecuzione, quanti non decisi e con quali motivi.
"""
import math
import os
import random
import re
import subprocess
import sys
from fractions import Fraction

MR, CHECKER, SEED, COUNT, WORK = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5]
rnd = random.Random(SEED)
WINDOW = 40


def rem(a, m):
    """Il resto euclideo di a per m != 0: tra 0 e |m| - 1."""
    return a % abs(m)


def quo(a, m):
    """Il quoziente euclideo: a = m q + rem(a, m)."""
    return (a - rem(a, m)) // m


# I polinomi in una lettera sono liste di coefficienti, dal grado 0.
def pmul(p, q):
    out = [0] * (len(p) + len(q) - 1)
    for i, a in enumerate(p):
        for j, b in enumerate(q):
            out[i + j] += a * b
    return out


def padd(p, q):
    out = [0] * max(len(p), len(q))
    for i, a in enumerate(p):
        out[i] += a
    for i, b in enumerate(q):
        out[i] += b
    return out


def peval(p, x):
    return sum(c * x ** k for k, c in enumerate(p))


def pshift(p):
    """p(i + 1), sviluppato."""
    out, power = [0], [1]
    for c in p:
        out = padd(out, [c * a for a in power])
        power = pmul(power, [1, 1])
    return out


def ptex(p, var):
    """Il polinomio scritto come nei libri, dal grado più alto."""
    out = ""
    for k in range(len(p) - 1, -1, -1):
        c = p[k]
        if not c:
            continue
        sign = "-" if c < 0 else "+"
        a = abs(c)
        body = (str(a) if a != 1 or k == 0 else "") + ("" if k == 0 else var if k == 1 else "%s^{%d}" % (var, k))
        out += ("-" + body if sign == "-" else body) if not out else " %s %s" % (sign, body)
    return out or "0"


def interpolate(values):
    """Il polinomio a coefficienti razionali che vale values[k] in k = 0, 1, ...: Lagrange."""
    n = len(values)
    out = [Fraction(0)] * n
    for j, y in enumerate(values):
        basis, scale = [Fraction(1)], Fraction(1)
        for k in range(n):
            if k != j:
                basis = pmul(basis, [Fraction(-k), Fraction(1)])
                scale *= j - k
        for t, c in enumerate(basis):
            out[t] += y * c / scale
    while len(out) > 1 and out[-1] == 0:
        out.pop()
    return out


class Case:
    def __init__(self):
        self.kind = rnd.choice(["vc", "vc", "triple", "triple", "weak", "improve"])
        self.exact = self.kind in ("weak", "improve") or rnd.random() < 0.6
        while True:
            factors = rnd.sample([-2, -1, 0, 1, 2, 3], rnd.choice([1, 2, 2, 3, 3]))
            c = rnd.choice([1, 1, 1, -1, 2, 3])
            p = [c]
            for a in factors:
                p = pmul(p, [a, 1])
            fixed = 0
            for k in range(len(p)):
                fixed = math.gcd(fixed, peval(p, k))
            if self.exact:
                divisors = [d for d in range(2, fixed + 1) if fixed % d == 0]
                if not divisors:
                    continue
                m = rnd.choice(divisors)
            else:
                choices = [d for d in range(2, 13) if fixed % d]
                m = rnd.choice(choices)
            extra = rnd.random() < 0.3
            if extra:
                p = padd(p, [m * rnd.randint(-2, 2) * (k == 1) + m * rnd.randint(-1, 1) * (k == 0) for k in range(2)])
            if rnd.random() < 0.2:
                m = -m
            break
        self.p, self.m = p, m
        self.text_p = ptex(p, "i") if extra or rnd.random() < 0.4 else self.product_tex(c, factors)
        # F(i) = somma di P(k)/m per k < i: grado deg P + 1.
        values, total = [], Fraction(0)
        for k in range(len(p) + 1):
            values.append(total)
            total += Fraction(peval(p, k), m)
        f = interpolate(values)
        self.L = 1
        for c in f:
            self.L = self.L * c.denominator // math.gcd(self.L, c.denominator)
        self.g = [int(c * self.L) for c in f]
        self.shift = rnd.choice([1, -1, 6]) if self.kind == "triple" and rnd.random() < 0.15 else 0
        self.partial = self.kind == "triple" and rnd.random() < 0.2
        self.weak = rnd.choice(["no upper bound", "measure i"]) if self.kind == "weak" else None

    @staticmethod
    def product_tex(c, factors):
        out = "" if c == 1 else "-" if c == -1 else str(c)
        for a in sorted(factors):
            out += "i" if a == 0 else "(i + %d)" % a if a > 0 else "(i - %d)" % -a
        return out

    def divisor_tex(self):
        return str(self.m) if self.m > 0 else "(%d)" % self.m

    def ls(self):
        return "s" if self.L == 1 else "%ds" % self.L

    def tex(self):
        quotient = r"(%s) \operatorname{div} %s" % (self.text_p, self.divisor_tex())
        if self.kind == "vc":
            return (r"\forall s, i \in \mathbb{Z}\ (%s = %s \implies %s(s + %s) = %s)"
                    % (self.ls(), ptex(self.g, "i"), "" if self.L == 1 else str(self.L), quotient, ptex(pshift(self.g), "i")))
        post = ptex(padd(self.g, [self.shift]), "n")
        invariant = r"%s = %s \land 0 \le i \le n" % (self.ls(), ptex(self.g, "i"))
        measure = r"\ \mathbf{decreases}\ n - i"
        if self.weak == "no upper bound":
            invariant = r"%s = %s \land 0 \le i" % (self.ls(), ptex(self.g, "i"))
        elif self.weak == "measure i":
            measure = r"\ \mathbf{decreases}\ i"
        body = (r"s := 0;\ i := 0;\ \mathbf{while}\ i < n\ \mathbf{invariant}\ %s%s\ \mathbf{do}\ s := s + %s;\ i := i + 1\ \mathbf{od}"
                % (invariant, "" if self.partial else measure, quotient))
        if self.partial:
            return r"\forall s, i, n \in \mathbb{Z}\ \{n \ge 0\}\ %s\ \{%s = %s\}" % (body, self.ls(), post)
        triple = r"[n \ge 0]\ %s\ [%s = %s]" % (body, self.ls(), post)
        if self.kind == "improve":
            return (r"\forall s, i, n \in \mathbb{Z}\ \mathbf{cost}(:=) = 1,\ \mathbf{cost}(+) = 1,\ \mathbf{cost}(-) = 1,\ "
                    r"\mathbf{cost}(\cdot) = 1,\ \mathbf{cost}(\operatorname{div}) = 1,\ \mathbf{cost}(<) = 1;\ \mathbf{improve}\ " + triple)
        return r"\forall s, i, n \in \mathbb{Z}\ " + triple

    # L'oracolo.
    def vc_holds_at(self, i):
        """None dove l'ipotesi non vale; altrimenti se vale la conclusione."""
        g = peval(self.g, i)
        if g % self.L:
            return None
        s = g // self.L
        return self.L * (s + quo(peval(self.p, i), self.m)) == peval(self.g, i + 1)

    def vc_truth(self, start):
        period = self.L * abs(self.m) // math.gcd(self.L, abs(self.m))
        return all(self.vc_holds_at(i) is not False for i in range(start, start + period))

    def loop(self, n):
        s = 0
        for k in range(n):
            s += quo(peval(self.p, k), self.m)
        return s

    def post_holds(self, n, s):
        return self.L * s == peval(self.g, n) + self.shift

    def triple_truth(self):
        """(vera, primo n in cui la postcondizione fallisce)."""
        for n in range(WINDOW + 1):
            if not self.post_holds(n, self.loop(n)):
                return False, n
        return True, None

    def check(self, verdict, text):
        out = []
        if self.kind == "vc":
            truth = self.vc_truth(0)
            if truth != self.vc_truth(-3 * self.L * abs(self.m)):
                return [("ORACLE", "the two periods disagree")]
            if self.exact and not truth:
                out.append(("ORACLE", "an exact division gives a false condition"))
            if verdict == "P" and not truth:
                out.append(("BUG", "a false condition proved"))
            if verdict == "R":
                if truth:
                    out.append(("BUG", "a true condition declared false"))
                point = dict((k, int(v)) for k, v in re.findall(r"\b([si]) = (-?\d+)", text.split("counterexample", 1)[-1]))
                if "counterexample" in text and (set(point) != {"s", "i"} or self.L * point["s"] != peval(self.g, point["i"]) or
                                                 self.vc_holds_at(point["i"]) is not False):
                    out.append(("BUG", "the counterexample is not one: %s" % point))
            return out
        truth, first = self.triple_truth()
        if self.kind == "weak":
            if not truth:
                return [("ORACLE", "the program of a weak triple does not keep its promise")]
            if verdict == "P":
                out.append(("BUG", "a triple with a false verification condition proved"))
            if verdict == "R":
                out.append(("BUG", "a true triple declared false"))
            return out
        if self.kind == "improve":
            if verdict == "S":
                program = self.answer_program(text)
                if program is None:
                    out.append(("SUSPECT", "the improved program is not read by the oracle"))
                else:
                    for n in range(WINDOW + 1):
                        if program(n) != self.loop(n):
                            out.append(("BUG", "the improved program computes another result at n = %d" % n))
                            break
            if verdict == "R":
                out.append(("BUG", "an improvement request of a true triple declared false"))
            return out
        if verdict == "P" and not truth:
            out.append(("BUG", "a false triple proved (it fails at n = %d)" % first))
        if verdict == "R":
            if truth:
                out.append(("BUG", "a true triple declared false"))
            m = re.search(r"\bn = (-?\d+)", text)
            if not m or int(m.group(1)) < 0 or self.post_holds(int(m.group(1)), self.loop(int(m.group(1)))):
                out.append(("BUG", "the input of the run does not break the postcondition"))
        return out

    @staticmethod
    def answer_program(text):
        """Il programma s := E \\operatorname{div} D della risposta, come funzione di n; None se non è di questa forma."""
        m = re.search(r"SOLVED: \$s := (.*?)\$ \(", text)
        if not m:
            return None
        e = m.group(1).replace(r"\operatorname{div}", " DIV ").replace(r"\cdot", "*")
        e = re.sub(r"\^\{(\d+)\}", r"**\1", e)
        e = re.sub(r"(\d)\s*(n|\()", r"\1*\2", e)
        e = re.sub(r"(n|\))\s*(n|\()", r"\1*\2", e)
        e = re.sub(r"(n|\))\s*(n|\()", r"\1*\2", e)
        if not re.fullmatch(r"[0-9n+\-*() DIV]*", e):
            return None
        parts = e.split(" DIV ")
        if len(parts) > 2:
            return None
        try:
            numerator = eval("lambda n: " + parts[0], {"__builtins__": {}})
            divisor = int(parts[1].strip("() ")) if len(parts) == 2 else 1
            numerator(0)
        except Exception:
            return None
        return lambda n: quo(numerator(n), divisor)


def run_block(cases, name, extra):
    path = os.path.join(WORK, "fuzz_exact_division_%d_%s.tex" % (SEED, name))
    with open(path, "w", encoding="utf-8") as out:
        out.write("\\begin{enumerate}\n")
        for case in cases:
            out.write("\\item $\\displaystyle %s$\n" % case.tex())
        out.write("\\end{enumerate}\n")
    certificates = os.path.join(WORK, "fuzz_exact_division_%d_%s.cert" % (SEED, name))
    run = subprocess.run([MR] + extra + ["--certificates", certificates, path], capture_output=True, text=True, timeout=7200)
    lines = [l for l in run.stdout.splitlines() if re.match(r"\s*\d+\. ", l)]
    if len(lines) != len(cases) or run.returncode not in (0, 1):
        print("BUG: the program answered %d of %d items of %s (exit %d)\n%s" % (len(lines), len(cases), name, run.returncode, run.stderr[-2000:]))
        return None, certificates
    return [l.split(". ", 1)[1] for l in lines], certificates


def main():
    cases = [Case() for _ in range(COUNT)]
    vcs = [c for c in cases if c.kind == "vc"]
    programs = [c for c in cases if c.kind != "vc"]
    tally, reasons = {}, {}
    counts = {"decided": 0, "proved with every certificate": 0, "proved without a certificate": 0, "false with a counterexample or a run": 0,
              "false without a counterexample": 0, "solved": 0, "not decided": 0}
    vc_answers, vc_certificates = run_block(vcs, "vc", []) if vcs else ([], None)
    program_answers, _ = run_block(programs, "programs", ["--cs"]) if programs else ([], None)
    if vc_answers is None or program_answers is None:
        return
    for case, text in list(zip(vcs, vc_answers)) + list(zip(programs, program_answers)):
        verdict = ("P" if text.startswith("PROVED") else "R" if text.startswith("FALSE") else "S" if text.startswith("SOLVED")
                   else "N" if text.startswith("NOT PROVED") else "U")
        key = (case.kind + ("" if case.kind in ("weak", "improve") else " shifted" if case.shift else " exact" if case.exact else " not exact"), verdict)
        tally[key] = tally.get(key, 0) + 1
        if verdict in ("P", "R", "S"):
            counts["decided"] += 1
        if verdict == "P":
            certified = "certificate checked" in text
            numbers = re.match(r"PROVED: (\d+) verification conditions?, (\d+) with", text)
            certified = certified or (numbers and numbers.group(1) == numbers.group(2))
            counts["proved with every certificate" if certified else "proved without a certificate"] += 1
        elif verdict == "R":
            counts["false with a counterexample or a run" if "counterexample " in text or "the run" in text else "false without a counterexample"] += 1
        elif verdict == "S":
            counts["solved"] += 1
        else:
            counts["not decided"] += 1
            reason = re.sub(r"\$[^$]*\$", "$...$", text)
            reason = re.sub(r"at characters \d+-\d+ ", "", re.sub(r"fragment: .*", "", reason))[:140]
            reasons[reason] = reasons.get(reason, 0) + 1
        for severity, message in case.check(verdict, text):
            print("%s [%s]: %s\n      %s" % (severity, text[:70], message, case.tex()))
    print("seed %d: %s" % (SEED, ", ".join("%s %s=%d" % (k[0], k[1], v) for k, v in sorted(tally.items()))))
    print("counts: " + ", ".join("%s %d" % (k, v) for k, v in counts.items()))
    for reason, n in sorted(reasons.items(), key=lambda r: -r[1]):
        print("  not decided %d: %s" % (n, reason))
    if vc_certificates:
        altered_divisors(vcs, vc_answers, vc_certificates)


def sexp(text, at=0):
    """Legge un'espressione tra parentesi del certificato: (lista, posizione dopo)."""
    assert text[at] == "("
    out, at = [], at + 1
    while True:
        while text[at] == " ":
            at += 1
        if text[at] == ")":
            return out, at + 1
        if text[at] == "(":
            item, at = sexp(text, at)
        else:
            end = at
            while text[end] not in " ()":
                end += 1
            item, at = text[at:end], end
        out.append(item)


def unsexp(e):
    return e if isinstance(e, str) else "(" + " ".join(unsexp(x) for x in e) + ")"


def replace_divisor(e, new):
    """Cambia il divisore numero di ogni idiv; ritorna quante volte."""
    if isinstance(e, str):
        return 0
    count = 0
    if e and e[0] == "idiv" and re.fullmatch(r"-?\d+", unsexp(e[2])):
        e[2] = str(new) if new > 0 else "(neg %d)" % -new
        count += 1
    elif e and e[0] == "idiv" and isinstance(e[2], list) and e[2][0] == "neg":
        e[2] = str(new) if new > 0 else "(neg %d)" % -new
        count += 1
    return count + sum(replace_divisor(x, new) for x in e[1:])


def altered_divisors(vcs, answers, path):
    """Nei certificati delle vc dimostrate con una voce exact, un divisore che non divide P: nessuno accettato."""
    with open(path, encoding="utf-8") as f:
        text = f.read()
    # Un certificato per ogni verdetto con "certificate checked", separati da una riga vuota.
    certificates = [c + "\n" for c in re.split(r"\n\n(?=certificate )", text.strip())] if text.strip() else []
    checked = [(case, answer) for case, answer in zip(vcs, answers) if "certificate checked" in answer]
    if len(certificates) != len(checked):
        print("certificates: %d written for %d checked verdicts, not altered" % (len(certificates), len(checked)))
        return
    variants = []
    for (case, answer), certificate in zip(checked, certificates):
        if not answer.startswith("PROVED") or not certificate.startswith("certificate numbers\n") or "\nexact " not in certificate:
            continue
        line = re.search(r"(?m)^statement (.*)$", certificate)
        statement, _ = sexp(line.group(1))
        fixed = 0
        for k in range(len(case.p)):
            fixed = math.gcd(fixed, peval(case.p, k))
        others = [d for d in range(2, 13) if fixed % d]
        if not others:
            continue
        new = rnd.choice(others) * (1 if case.m > 0 else -1)
        if replace_divisor(statement, new) != 1:
            continue
        # L'oracolo sull'enunciato cambiato: falso se un i con L | G(i) ha m' che non divide P(i).
        altered = Case.__new__(Case)
        altered.__dict__.update(case.__dict__)
        altered.m = new
        if altered.vc_truth(0):
            continue
        variants.append(certificate[:line.start(1)] + unsexp(statement) + certificate[line.end(1):])
    if not variants:
        print("certificates: none altered")
        return
    altered_path = os.path.join(WORK, "fuzz_exact_division_%d_altered.cert" % SEED)
    with open(altered_path, "w", encoding="utf-8") as f:
        f.write("".join(variants))
    run = subprocess.run([CHECKER, altered_path], capture_output=True, text=True, timeout=3600)
    answers = [l for l in run.stdout.splitlines() if re.match(r"\s*\d+\. ", l)]
    accepted = [i for i, l in enumerate(answers, 1) if "ACCEPTED" in l.split(". ", 1)[1][:9]]
    if len(answers) != len(variants):
        print("BUG: the checker answered %d of %d altered certificates" % (len(answers), len(variants)))
    for i in accepted:
        print("BUG: a certificate with a divisor that does not divide was accepted:\n%s" % variants[i - 1])
    print("certificates: %d altered with a false statement, %d accepted" % (len(variants), len(accepted)))


main()
