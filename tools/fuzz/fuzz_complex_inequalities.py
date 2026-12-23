r"""Fuzz delle disuguaglianze e delle equivalenze fra numeri complessi (capitolo 507 di main.c, 500p di
checker.c).

Uso:
    python3 -I tools/fuzz/fuzz_complex_inequalities.py MOTORE VERIFICATORE CARTELLA [--seed N] [--count M]

Genera enunciati veri e li altera: disuguaglianze triangolari fra forme lineari, stime di polinomi in un
disco, dischi uno dentro l'altro, combinazioni convesse, forme hermitiane, trasformazioni del disco
unitario, luoghi |z-a| < k|z-b| scritti in due modi con \iff, moduli di esponenziali e di seni.

L'oracolo cerca un punto che smentisca: valori delle lettere che rispettano le ipotesi, presi a
caso, sui bordi e fra piccoli interi, e poi spostati a piccoli passi per ridurre la differenza dei due
lati. Se non lo trova la dà per vera; quando la differenza minima è quasi nulla e l'enunciato è
stretto, non risponde. Per alcune famiglie la risposta esatta si conosce dai coefficienti, e il
punto trovato deve essere d'accordo con lei.

BUG vuol dire che il programma ha sbagliato, o che il verificatore ha accettato un certificato
alterato di un enunciato falso; SUSPECT che l'oracolo non sa dire. Solo libreria standard.
"""
import cmath
import math
import random
import re
import sys
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fuzz_complex as base
import fuzz_complex_identities as identities

Unknown = base.Unknown
KNOWN = {}   # enunciato: vero o falso, dai coefficienti


# ---- L'oracolo ----

class Claim:
    """Un enunciato letto: lettere con il loro dominio, ipotesi e tesi come relazioni."""

    def __init__(self, statement):
        body, self.letters = statement.replace("\\displaystyle", "").strip(), []
        while m := re.match(r"\\forall\s*([a-z,\s]+?)\s*\\in\s*(\\mathbb\{[RC]\}|\[0,1\]|\(0,1\))(\^\{\+\}|\\setminus\\\{0\\\})?\s*(?:\\ )?\s*(.*)$", body, re.S):
            self.letters += [(x.strip(), m.group(2) + (m.group(3) or "")) for x in m.group(1).split(",")]
            body = m.group(4)
        self.premises, self.both = [], None
        if body.startswith("(") and len(sides := identities.split(body[1:-1], "\\implies")) == 2:
            self.premises, body = [self.chain(p) for p in identities.split(sides[0], "\\land")], sides[1]
        elif body.startswith("(") and len(sides := identities.split(body[1:-1], "\\iff")) == 2:
            self.both = [[self.chain(p) for p in identities.split(s, "\\land")] for s in sides]
            body = ""
        self.claims = [self.chain(p) for p in identities.split(body, "\\land")] if body else []

    def chain(self, text):
        depth, signs = 0, []
        for m in re.finditer(identities.RELATION.pattern + r"|[{}()]", text):
            if m.group() in "{}()":
                depth += (m.group() in "{(") - (m.group() in "})")
            elif not depth:
                signs.append(m)
        ends = [0] + [m.end() for m in signs]
        parts = [text[a:b] for a, b in zip(ends, [m.start() for m in signs] + [len(text)])]
        if not signs or not all(p.strip() for p in parts):
            raise Unknown("relation")
        readers = []
        for p in parts:
            r = base.Reader(p, {})
            f = r.sum()
            if r.at != len(r.tokens):
                raise Unknown("text after the value")
            readers.append(f)
        return readers, [m.group() for m in signs]

    @staticmethod
    def gaps(chain, env):
        """(a - b)/dimensione e segno, in ogni anello: quanto manca alla violazione."""
        values = [f(env) for f in chain[0]]
        out = []
        for a, b, sign in zip(values, values[1:], chain[1]):
            size = 1 + abs(a) + abs(b)
            if size > 1e9:
                raise Unknown("the numbers do not decide")
            if sign == "=" or sign.startswith("\\ne"):
                out.append((abs(a - b) / size, sign))
                continue
            if abs((a - b).imag) > 1e-9 * size:
                raise Unknown("an order between complex numbers")
            d = (b - a).real / size
            out.append((-d if sign[0] == ">" or sign.startswith("\\ge") else d, sign))
        return out

    def slack(self, chains, env, exact):
        """La differenza più piccola: negativa se una relazione è falsa. Con exact un numero minuscolo
        vale 0."""
        worst = math.inf
        for c in chains:
            for d, sign in self.gaps(c, env):
                strict = sign in "<>"
                if exact and abs(d) < 1e-13:
                    d = 0.0
                if sign == "=":
                    d = -d if d > 1e-10 else 0.0
                elif sign.startswith("\\ne"):
                    d = -1.0 if d < 1e-13 else 1.0
                elif strict and exact and d == 0:
                    d = -1.0
                worst = min(worst, d)
        return worst

    def value(self, env, exact=False):
        """< 0 se il punto smentisce, None se non rispetta le ipotesi."""
        if self.both:
            a, b = (self.slack(side, env, True) for side in self.both)
            if min(abs(a), abs(b)) < 1e-9 and not exact:
                return None
            return -1.0 if (a >= 0) != (b >= 0) else 1.0
        if self.premises and self.slack(self.premises, env, True) < 0:
            return None
        return self.slack(self.claims, env, exact)


def start(rng, domain):
    small = domain != "\\mathbb{C}" and domain != "\\mathbb{R}"
    if "[0,1]" in domain or "(0,1)" in domain:
        return complex(rng.choice([rng.random(), 0.5, 0.0 if "[" in domain else 0.01, 1.0 if "[" in domain else 0.99]))
    kind, s = rng.random(), rng.choice([0.3, 0.7, 1, 2, 4])
    x, y = (rng.randint(-2, 2), rng.randint(-2, 2)) if kind < 0.35 else (rng.gauss(0, s), rng.gauss(0, s))
    if kind > 0.8:
        x, y = (v := cmath.rect(rng.choice([1, 1, 2, 0.5, 1.5, 3]), rng.choice([k * math.pi / 6 for k in range(12)]))).real, v.imag
    if "R" in domain:
        return complex(abs(x) + 1e-3 if "+" in domain else x)
    v = complex(x, y)
    return v if v or not small else 1 + 0j


def truth(statement):
    """1 vero, 0 falso, None non si sa."""
    text = statement.replace("\\displaystyle", "").strip()
    claim, rng = Claim(text), random.Random(text)
    least, seen = math.inf, 0
    for turn in range(1500):
        env = {x: start(rng, d) for x, d in claim.letters}
        if len(env) > 1 and rng.random() < 0.15:
            env = dict.fromkeys(env, env[claim.letters[-1][0]]) if len({d for _, d in claim.letters}) == 1 else {x: v if "C" not in d else env[claim.letters[-1][0]] for (x, d), v in zip(claim.letters, env.values())}
        exact = all(v.real * 2 == int(v.real * 2) and v.imag * 2 == int(v.imag * 2) for v in env.values())
        try:
            here = claim.value(env, exact)
        except (ZeroDivisionError, OverflowError):
            continue
        if here is None:
            continue
        seen += 1
        if exact and here < 0:
            least = -1.0
            break
        if claim.both or here > least + 0.3:
            least = min(least, here)
            continue
        # Si scende a piccoli passi, senza uscire dalle ipotesi.
        step = 0.5
        for _ in range(60 if turn < 200 else 15):
            near = {x: v + complex(rng.gauss(0, step), rng.gauss(0, step) if "C" in d else 0) for (x, d), v in zip(claim.letters, env.values())}
            if any(("[0" in d or "(0" in d) and not 0 <= near[x].real <= 1 or "+" in d and near[x].real <= 0 for x, d in claim.letters):
                continue
            try:
                there = claim.value(near)
            except (ZeroDivisionError, OverflowError, Unknown):
                continue
            if there is not None and there < here:
                here, env = there, near
            else:
                step *= 0.85
        least = min(least, here)
        if least < -1e-7:
            break
    answer = None
    if seen > 4 or least < -1e-7 or not claim.letters:
        strict = any(s in "<>" for c in claim.claims for s in c[1])
        answer = 0 if least < -1e-9 else 1 if claim.both or not strict or least > 1e-3 else None
    known = KNOWN.get(text)
    if known is not None and answer == 0 and known:
        raise AssertionError("the oracle refutes a true statement: " + text)
    return known if known is not None else answer


# ---- Gli enunciati ----

def linear(rng, letters):
    parts = []
    for x in rng.sample(letters, rng.randint(1, len(letters))):
        parts.append(rng.choice(["", "", "2", "i", "-", "3"]) + x)
    if rng.random() < 0.3:
        parts.append(rng.choice(["1", "i", "-2"]))
    return parts[0] + "".join(p if p[0] == "-" else "+" + p for p in parts[1:])


def triangle(rng):
    n = rng.choice([1, 2, 2, 3])
    letters = ["z", "w", "u"][:n]
    a, b = linear(rng, letters), linear(rng, letters)
    minus = f"-({b})"
    claim = rng.choice([f"|{a}+({b})|\\le |{a}|+|{b}|", f"||{a}|-|{b}||\\le |{a}{minus}|", f"|{a}|-|{b}|\\le |{a}+({b})|", f"|{a}{minus}|\\ge |{b}|-|{a}|",
                        f"|{a}|\\le |{a}{minus}|+|{b}|", f"|{a}+({b})|^{{2}}\\le 2|{a}|^{{2}}+2|{b}|^{{2}}", f"|({a})({b})|\\le\\frac{{|{a}|^{{2}}+|{b}|^{{2}}}}{{2}}",
                        f"-|{a}|\\le\\operatorname{{Re}}({a})\\le |{a}|", f"|{a}|\\le |\\operatorname{{Re}}({a})|+|\\operatorname{{Im}}({a})|"])
    return f"\\forall {','.join(letters)}\\in\\mathbb{{C}}\\ {claim}"


def bound(rng):
    n, r = rng.randint(1, 4), rng.randint(1, 3)
    c = [rng.randint(-3, 3) for _ in range(n)] + [rng.choice([1, 1, 2, -1])]
    text = ""
    for k in range(n, -1, -1):
        if c[k]:
            p = "" if not k else "z" if k == 1 else f"z^{{{k}}}"
            v = str(c[k]) if not p or abs(c[k]) != 1 else "-" if c[k] < 0 else ""
            text += (v if v[:1] == "-" or not text else "+" + v) + p
    top = sum(abs(x) * r ** k for k, x in enumerate(c))
    kind = rng.random()
    if kind < 0.6:
        shown = top + rng.choice([0, 0, 1, 2, -1, -2])
        s = f"\\forall z\\in\\mathbb{{C}}\\ (|z|\\le {r}\\implies |{text}|\\le {shown})"
        if shown >= top:
            KNOWN[s] = 1
        return s
    low = abs(c[n]) * r ** n - sum(abs(x) * r ** k for k, x in enumerate(c[:n]))
    shown = low + rng.choice([0, 0, -1, 1, 2])
    s = f"\\forall z\\in\\mathbb{{C}}\\ (|z|={r}\\implies |{text}|\\ge {shown})"
    if shown <= low:
        KNOWN[s] = 1
    return s


def nested(rng):
    a, b = base.gaussian(rng, 2), base.gaussian(rng, 2)
    r, s = rng.randint(1, 4), rng.randint(1, 8)
    one, two = rng.choice([("<", "<"), ("\\le ", "\\le "), ("<", "\\le "), ("\\le ", "<")])
    text = f"\\forall z\\in\\mathbb{{C}}\\ (|{base.shifted(a)}|{one}{r}\\implies |{base.shifted(b)}|{two}{s})"
    gap2 = int(abs(a - b) ** 2 + 0.5)
    inner = s - r
    fits = inner >= 0 and (gap2 <= inner * inner if not (one != "<" and two == "<") else gap2 < inner * inner)
    KNOWN[text] = int(fits)
    return text


def convex(rng):
    c = base.shifted(base.gaussian(rng, 1))
    r = rng.choice(["1", "2", "\\frac{3}{2}"])
    lt = rng.choice(["<", "\\le "])
    end = rng.choice([lt, lt, "<", "\\le "])
    c2 = c.replace("z", "w")
    c3 = "tz+(1-t)w" + c[1:]
    s = f"\\forall t\\in[0,1]\\ \\forall z,w\\in\\mathbb{{C}}\\ (|{c}|{lt}{r}\\land |{c2}|{lt}{r}\\implies |{c3}|{end}{r})"
    KNOWN[s] = int(lt == "<" or end != "<")
    return s


def form(rng):
    a, c, b = rng.randint(1, 4), rng.randint(1, 4), base.gaussian(rng, 3)
    text = f"{a}|z|^{{2}}+2\\operatorname{{Re}}(({base.show(b)})z\\overline{{w}})+{c}|w|^{{2}}"
    det = a * c - int(b.real) ** 2 - int(b.imag) ** 2
    if rng.random() < 0.6:
        s = f"\\forall z,w\\in\\mathbb{{C}}\\ {text}\\ge 0"
        KNOWN[s] = int(det >= 0)
        return s
    s = f"\\forall z,w\\in\\mathbb{{C}}\\ (w\\ne 0\\implies {text}>0)"
    KNOWN[s] = int(det > 0)
    return s


def disc_map(rng):
    lt = rng.choice(["<", "<", ">", "\\le "])
    top, bottom = rng.choice([("z-w", "1-\\overline{w}z"), ("z+w", "1+\\overline{w}z"), ("w-z", "1-\\overline{z}w"), ("z-w", "1-wz")])
    k = rng.choice([0, 0, 1, 2])
    premise = ("|z|<1\\land |w|<1", "|z|<1\\land |w|\\le 1\\land " + bottom + "\\ne 0", "|z|>1\\land |w|<1\\land " + bottom + "\\ne 0")[k]
    s = f"\\forall z,w\\in\\mathbb{{C}}\\ ({premise}\\implies\\left|\\frac{{{top}}}{{{bottom}}}\\right|{lt}1)"
    if bottom != "1-wz":
        KNOWN[s] = int(lt in (("<", "\\le "), ("\\le ",), (">",))[k])
    return s


def locus(rng):
    a, b = base.gaussian(rng, 2), base.gaussian(rng, 2)
    if a == b:
        b += 1
    k = rng.choice([1, 1, 1, 2])
    lt = rng.choice(["<", "\\le ", "=", ">"])
    # |z-a|^2 - k^2|z-b|^2 = (1-k^2)|z|^2 - 2Re((conj a - k^2 conj b)z) + |a|^2 - k^2|b|^2
    q = a.conjugate() - k * k * b.conjugate()
    free = int(abs(a) ** 2 - k * k * abs(b) ** 2 + (0.5 if abs(a) ** 2 >= k * k * abs(b) ** 2 else -0.5))
    shown = free if rng.random() < 0.7 else free + rng.choice([1, -1])
    head = "" if k == 1 else f"{1 - k * k}|z|^{{2}}"
    right = f"{head}-2\\operatorname{{Re}}(({base.show(q)})z){'+' if shown >= 0 else ''}{shown}{lt}0"
    left = f"|{base.shifted(a)}|{lt}{'' if k == 1 else k}|{base.shifted(b)}|"
    s = f"\\forall z\\in\\mathbb{{C}}\\ ({left}\\iff {right})" if rng.random() < 0.7 else f"\\forall z\\in\\mathbb{{C}}\\ ({right}\\iff {left})"
    if q or k != 1:
        KNOWN[s] = 1 if shown == free else None
        if KNOWN[s] is None:
            del KNOWN[s]
    return s


def growth(rng):
    u = rng.choice(["z", "2z", "iz", "z+1", "z^{2}", "-z", "z+w"])
    who = "z,w" if "w" in u else "z"
    y = f"\\operatorname{{Im}}({u})"
    claim = rng.choice([f"|e^{{{u}}}|\\le e^{{|{u}|}}", f"|e^{{{u}}}|\\ge e^{{-|{u}|}}", f"|\\sin({u})|\\le\\cosh({y})", f"|\\cos({u})|\\le\\cosh({y})", f"|\\sin({u})|\\le 1", f"|e^{{{u}}}|\\le 1",
                        f"|\\cos({u})|\\ge |\\sinh({y})|", f"|\\sin({u})|\\ge |\\sinh({y})|", f"|e^{{i({u})}}|\\le e^{{|{y}|}}", f"|\\sinh({u})|\\le\\cosh(\\operatorname{{Re}}({u}))"])
    premise = rng.choice(["", "", f"|{u}|\\le 1", f"\\operatorname{{Re}}({u})<0", f"{y}=0"])
    return f"\\forall {who}\\in\\mathbb{{C}}\\ " + (f"({premise}\\implies {claim})" if premise else claim)


def random_statement(rng):
    s = rng.choice([triangle, triangle, bound, bound, nested, convex, form, disc_map, locus, locus, growth])(rng)
    if rng.random() < 0.2:
        # Un'alterazione: un segno, un numero, un verso.
        old, new = rng.choice([p for p in (("\\le", "<"), ("\\ge", ">"), ("<", "\\le "), ("+", "-"), ("2", "1"), ("\\overline{w}", "w"), (">", "<")) if p[0] in s])
        k = rng.choice([m.start() for m in re.finditer(re.escape(old), s)])
        s = s[:k] + new + s[k + len(old):]
    return s


def forge(rng, certificate):
    lines = certificate.rstrip("\n").split("\n")
    if rng.random() < 0.6:
        return identities.forge(rng, certificate)
    k = next((k for k, l in enumerate(lines) if l.startswith(("both", "way"))), None)
    if k is None:
        lines.insert(4, rng.choice(["both", "way 1", "way 2", "void"]))
    elif lines[k] == "both":
        lines[k:k + 1] = rng.choice([[], ["way 1"], ["way 2"]])
    else:
        lines[k] = rng.choice(["way 1", "way 2", "both"])
    return "\n".join(lines) + "\n", base.field(certificate, "source"), base.field(certificate, "answer")


if __name__ == "__main__":
    base.random_value = base.random_parametric = random_statement
    base.truth, base.forge = truth, forge
    base.main()
