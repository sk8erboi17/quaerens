"""Fuzzing differenziale delle connessioni di Galois date da funzioni di
estrazione (capitoli 116 e 117 di main.c, capitolo 58 di checker.c:
sezioni 4.3-4.5 di Principles of Program Analysis).

Uso:
    python3 -I fuzz_galois.py <mathresearcher> <seme> <quanti> <cartella di lavoro>

Le funzioni sono generate a caso: per casi sul segno, sulla parita' o sul
resto modulo 3, o su soglie di una forma di primo grado con |.|; tuple di
due o tre di queste applicate a forme di primo grado di una, due o tre
lettere. Gli insiemi: tutto Z^n, condizioni con confronti e congruenze,
immagini di forme di primo grado, concretizzazioni gamma(D) e liste di
punti. Le richieste: alpha_eta(S), eta[Z^n], varsigma, e le tabelle delle
operazioni indotte alpha_G o h o gamma_F.

L'oracolo, scritto qui senza guardare il motore, con gli interi di Python:
percorre i punti di una scatola (|z_i| <= 30 con una o due lettere, <= 16
con tre) e calcola le descrizioni direttamente dalle definizioni
generate. Cio' che trova sta di sicuro nella risposta giusta.

BUG: una descrizione che l'oracolo trova e che la risposta del motore
esclude (il motore avrebbe confutato un fatto vero).
SUSPECT: una descrizione della risposta che l'oracolo non trova nella sua
scatola (il testimone del motore potrebbe stare fuori: va guardato).

I file prodotti stanno nella cartella di lavoro data, mai nel repository.
"""

import os
import random
import subprocess
import sys


# Le funzioni di una lettera: (testo LaTeX dei casi, funzione Python).
def unary(rng, name):
    kind = rng.choice(["sign", "parity", "mod3", "range"])
    if kind == "sign":
        return ("%s(z) = \\begin{cases} n & z < 0 \\\\ o & z = 0 \\\\ p & z > 0 \\end{cases}" % name,
                lambda z: "n" if z < 0 else "o" if z == 0 else "p", ["n", "o", "p"])
    if kind == "parity":
        return ("%s(z) = \\begin{cases} e & z \\equiv 0 \\pmod{2} \\\\ d & 2 \\nmid z \\end{cases}" % name,
                lambda z: "e" if z % 2 == 0 else "d", ["e", "d"])
    if kind == "mod3":
        return ("%s(z) = \\begin{cases} r_0 & 3 \\mid z \\\\ r_1 & z \\equiv 1 \\pmod{3} \\\\ r_2 & z \\equiv 2 \\pmod{3} \\end{cases}" % name,
                lambda z: "r_{0}" if z % 3 == 0 else "r_{1}" if z % 3 == 1 else "r_{2}", ["r_{0}", "r_{1}", "r_{2}"])
    a, b = sorted(rng.sample(range(-4, 5), 2))
    return ("%s(z) = \\begin{cases} l & z < %d \\\\ m & %d \\le z \\land z \\le %d \\\\ h & z > %d \\end{cases}" % (name, a, a, b, b),
            lambda z, a=a, b=b: "l" if z < a else "m" if z <= b else "h", ["l", "m", "h"])


LETTERS = ["x", "y", "w"]


# Una forma di primo grado delle lettere, a volte con |.|: (testo, funzione).
def form(rng, k, absolute=True):
    terms, parts = [], []
    for i in rng.sample(range(k), rng.randint(1, k)):
        c = rng.choice([-2, -1, 1, 1, 2, 3])
        a = absolute and rng.random() < 0.3
        terms.append((c, i, a))
    const = rng.randint(-3, 3) if rng.random() < 0.5 else 0
    text = ""
    for c, i, a in terms:
        v = "|%s|" % LETTERS[i] if a else LETTERS[i]
        coef = "" if abs(c) == 1 else "%d " % abs(c) if not a else "%d \\cdot " % abs(c)
        sign = "-" if c < 0 else "+"
        text += ("%s %s%s" % (sign, coef, v)) if text else ("%s%s%s" % ("-" if c < 0 else "", coef, v))
    if const:
        text += " %s %d" % ("+" if const > 0 else "-", abs(const))

    def value(z, terms=terms, const=const):
        return const + sum(c * (abs(z[i]) if a else z[i]) for c, i, a in terms)
    return text, value


# Una condizione su k lettere: (testo, funzione).
def condition(rng, k, depth=0):
    r = rng.random()
    if depth < 2 and r < 0.25:
        a, fa = condition(rng, k, depth + 1)
        b, fb = condition(rng, k, depth + 1)
        if rng.random() < 0.6:
            return "(%s \\land %s)" % (a, b), lambda z: fa(z) and fb(z)
        return "(%s \\lor %s)" % (a, b), lambda z: fa(z) or fb(z)
    if r < 0.35:
        t, ft = form(rng, k)
        m = rng.choice([2, 3])
        c = rng.randrange(m)
        return "%s \\equiv %d \\pmod{%d}" % (t, c, m), lambda z: ft(z) % m == c
    t, ft = form(rng, k)
    c = rng.randint(-4, 4)
    op = rng.choice(["<", "\\le", ">", "\\ge", "=", "\\ne"])
    f = {"<": lambda a: a < c, "\\le": lambda a: a <= c, ">": lambda a: a > c, "\\ge": lambda a: a >= c,
         "=": lambda a: a == c, "\\ne": lambda a: a != c}[op]
    return "%s %s %d" % (t, op, c), lambda z: f(ft(z))


def box(k):
    radius = 30 if k <= 2 else 16
    points = [()]
    for _ in range(k):
        points = [p + (v,) for p in points for v in range(-radius, radius + 1)]
    return points


def generate(rng):
    n = rng.randint(1, 3)
    width = rng.randint(1, 3)
    names = ["\\operatorname{f%d}" % i for i in range(width)]
    defs, funcs = [], []
    for nm in names:
        text, f, codomain = unary(rng, nm)
        defs.append(text)
        funcs.append(f)
    # eta(x, y, w) = (f_i(forma), ...)
    comps = []
    for i in range(width):
        t, ft = form(rng, n)
        comps.append((i, t, ft))
    head = "\\eta(%s)" % ", ".join(LETTERS[:n])
    if width == 1:
        defs.append("%s = %s(%s)" % (head, names[comps[0][0]], comps[0][1]))
        eta = lambda v, comps=comps: funcs[comps[0][0]](comps[0][2](v))
    else:
        defs.append("%s = (%s)" % (head, ", ".join("%s(%s)" % (names[i], t) for i, t, _ in comps)))
        eta = lambda v, comps=comps: "(%s)" % ", ".join(funcs[i](ft(v)) for i, _, ft in comps)
    statement = "\\operatorname{galois}\\left(" + ",\\ ".join(defs) + "\\right) \\models "
    kind = rng.choice(["image", "filter", "builder", "builder", "induced"])
    if kind == "image":
        zn = "\\mathbb{Z}" if n == 1 else "\\mathbb{Z}^{%d}" % n
        return statement + "\\eta[%s]" % zn, [lambda: {eta(v) for v in box(n)}]
    if kind == "filter":
        c, fc = condition(rng, n)
        vars_ = LETTERS[0] if n == 1 else "(%s)" % ", ".join(LETTERS[:n])
        zn = "\\mathbb{Z}" if n == 1 else "\\mathbb{Z}^{%d}" % n
        return statement + "\\alpha_{\\eta}(\\{%s \\in %s \\mid %s\\})" % (vars_, zn, c), [lambda: {eta(v) for v in box(n) if fc(v)}]
    if kind == "builder":
        k = rng.randint(1, 2)
        binders = ["s", "t"][:k]
        heads = []
        for _ in range(n):
            t, ft = form(rng, k, absolute=False)
            for i in range(k):
                t = t.replace(LETTERS[i], "@%d" % i)
            for i in range(k):
                t = t.replace("@%d" % i, binders[i])
            heads.append((t, ft))
        c, fc = condition(rng, k)
        for i in range(k):
            c = c.replace(LETTERS[i], "@%d" % i)
        for i in range(k):
            c = c.replace("@%d" % i, binders[i])
        ht = heads[0][0] if n == 1 else "(%s)" % ", ".join(t for t, _ in heads)
        text = "\\alpha_{\\eta}(\\{%s \\mid %s \\in \\mathbb{Z} \\land %s\\})" % (ht, ", ".join(binders), c)
        return statement + text, [lambda: {eta(tuple(ft(z) for _, ft in heads)) for z in box(k) if fc(z)}]
    # La tabella di alpha_G o h o gamma_eta, con G = f0 e h una forma.
    t, ft = form(rng, n)
    statement = statement.replace("\\right) \\models ", ",\\ \\operatorname{h}(%s) = %s\\right) \\models " % (", ".join(LETTERS[:n]), t))
    rows = {}
    for v in box(n):
        rows.setdefault(eta(v).replace(" ", "").replace("{", "").replace("}", ""), set()).add(funcs[0](ft(v)))
    return statement + "\\alpha_{%s} \\circ \\operatorname{h} \\circ \\gamma_{\\eta}" % names[0], [("table", rows)]


def decide(program, path, items):
    with open(path, "w") as f:
        f.write("\\begin{enumerate}\n")
        for it in items:
            f.write("\\item $\\displaystyle %s$\n" % it)
        f.write("\\end{enumerate}\n")
    out = subprocess.run([program, path], capture_output=True, text=True, timeout=3600).stdout
    lines = [l.strip() for l in out.splitlines() if l[:5].strip().rstrip(".").isdigit()]
    return [l.split(". ", 1)[1] if ". " in l else l for l in lines]


# Le descrizioni di un insieme scritto \{a, (b, c)\}: separate dalle virgole
# fuori dalle parentesi, senza spazi.
def parse_set(text):
    text = text.strip()
    if text == "\\emptyset":
        return set()
    assert text.startswith("\\{") and text.endswith("\\}"), text
    inner, out, depth, cur = text[2:-2], set(), 0, ""
    for ch in inner:
        if ch == "(":
            depth += 1
        if ch == ")":
            depth -= 1
        if ch == "," and depth == 0:
            out.add(cur.replace(" ", ""))
            cur = ""
        else:
            cur += ch
    if cur.strip():
        out.add(cur.replace(" ", ""))
    return out


def main():
    if len(sys.argv) != 5:
        print(__doc__)
        sys.exit(2)
    program, seed, count, work = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
    os.makedirs(work, exist_ok=True)
    rng = random.Random(seed)
    cases = [generate(rng) for _ in range(count)]
    lines = decide(program, os.path.join(work, "galois.tex"), [c[0] for c in cases])
    bugs = suspects = solved = 0
    for i, ((item, oracle), line) in enumerate(zip(cases, lines)):
        if not line.startswith("SOLVED"):
            if line.startswith(("PROVED", "FALSE")):
                print("BUG %d: a request is answered as a claim: %s\n  %s" % (i + 1, line[:200], item[:400]))
                bugs += 1
            continue
        solved += 1
        answer = line.split("certificate checked: ", 1)[1]
        if isinstance(oracle[0], tuple):
            # Le righe della tabella: (\alpha ...)(\{d\}) = insieme, unite da \land.
            rows, got, expected = oracle[0][1], [], []
            for part in answer.split(" \\land (\\alpha"):
                d = part.split(")(\\{", 1)[1].split("\\})", 1)[0].replace(" ", "").replace("{", "").replace("}", "")
                got.append(part.rsplit(" = ", 1)[1])
                expected.append(rows.get(d, set()))
        else:
            got = [answer.rsplit(" = ", 1)[1]]
            expected = [{e.replace(" ", "") for e in oracle[0]()}]
        for g, e in zip(got, expected):
            g = parse_set(g)
            e = {x.replace(" ", "").replace("{", "").replace("}", "") for x in e}
            g = {x.replace("{", "").replace("}", "") for x in g}
            if e - g:
                print("BUG %d: the answer misses %s, which the oracle finds\n  %s\n  %s" % (i + 1, sorted(e - g), line[:300], item[:400]))
                bugs += 1
            elif g - e:
                print("SUSPECT %d: the answer has %s, which the oracle does not find in its box\n  %s" % (i + 1, sorted(g - e), item[:400]))
                suspects += 1
    print("%d requests (%d solved), %d BUG, %d SUSPECT" % (len(cases), solved, bugs, suspects))


if __name__ == "__main__":
    main()
