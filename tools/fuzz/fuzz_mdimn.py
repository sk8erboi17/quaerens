"""Enunciati casuali su matrici di ordine qualsiasi (capitoli 303-305).

Uso: python3 -I fuzz_mdimn.py <motore> <checker> <seme> <numero> <cartella>

Tre famiglie: identità tra polinomi non commutativi, implicazioni la cui tesi
è una combinazione  somma U_i (L_i - R_i) V_i  delle ipotesi, affermazioni
su determinante, traccia e rango. Una parte è vera per costruzione, una parte
è guastata apposta, una parte è presa a caso e non si sa.

L'oracolo non conosce il motore: calcola l'enunciato con matrici esplicite di
ordine 1, 2 e 3 e numeri razionali esatti, dalla stessa struttura da cui
questo script scrive il LaTeX. Un controesempio trovato così smentisce un
PROVED; il controesempio stampato dal motore si ricalcola qui. Poi ogni
certificato viene rovinato: un'altra sorgente, di cui si conosce un
controesempio, o un passo cambiato, non devono passare.

Stampa BUG se il motore dimostra una falsità o il verificatore accetta un
certificato rovinato, SUSPECT se un FALSE non è confermato nella finestra.
"""
import random
import re
import subprocess
import sys
from fractions import Fraction
from itertools import product as tuples
from pathlib import Path

# --- Il calcolo esplicito. Una matrice è una lista di righe; None: non definita.

def eye(n):
    return [[Fraction(i == j) for j in range(n)] for i in range(n)]


def mul(a, b):
    return [[sum((x*y for x, y in zip(r, c)), Fraction(0)) for c in zip(*b)] for r in a]


def reduced(a):
    """Riduzione a scala: rango e determinante (questo se a è quadrata)."""
    a = [list(r) for r in a]
    rank, det = 0, Fraction(1)
    for c in range(len(a[0])):
        p = next((i for i in range(rank, len(a)) if a[i][c]), None)
        if p is None:
            det = Fraction(0)
            continue
        if p != rank:
            a[p], a[rank] = a[rank], a[p]
            det = -det
        det *= a[rank][c]
        for i in range(rank+1, len(a)):
            k = a[i][c]/a[rank][c]
            a[i] = [x-k*y for x, y in zip(a[i], a[rank])]
        rank += 1
        if rank == len(a):
            break
    return rank, det


def inverse(a):
    n = len(a)
    b = [list(r)+e for r, e in zip(a, eye(n))]
    for c in range(n):
        p = next((i for i in range(c, n) if b[i][c]), None)
        if p is None:
            return None
        b[c], b[p] = b[p], b[c]
        b[c] = [x/b[c][c] for x in b[c]]
        for i in range(n):
            if i != c and b[i][c]:
                b[i] = [x-b[i][c]*y for x, y in zip(b[i], b[c])]
    return [r[n:] for r in b]


def value(t, env):
    """Il valore di un termine: numero o matrice, None se non è definito."""
    op, *args = t
    if op == "num":
        return Fraction(args[0])
    if op == "var":
        return env[args[0]]
    if op == "I":
        return eye(int(env[args[0]]))
    if op == "zero":
        return "zero"
    v = [value(a, env) for a in args if isinstance(a, tuple)]
    if None in v:
        return None
    a = v[0]
    if op == "+" or op == "-":
        s = 1 if op == "+" else -1
        b = v[1]
        if isinstance(a, list):
            return [[x+s*y for x, y in zip(r, q)] for r, q in zip(a, b)]
        return a+s*b
    if op == "*":
        b = v[1]
        if isinstance(a, list) and isinstance(b, list):
            return mul(a, b)
        if isinstance(a, list):
            a, b = b, a
        return [[a*x for x in r] for r in b] if isinstance(b, list) else a*b
    if op == "neg":
        return [[-x for x in r] for r in a] if isinstance(a, list) else -a
    if op == "t":
        return [list(r) for r in zip(*a)]
    if op == "^":
        k = args[1]
        if isinstance(a, list):
            p = eye(len(a))
            for _ in range(k):
                p = mul(p, a)
            return p
        return a**k
    if op == "c^n":
        return a**int(v[1])
    if op == "inv":
        return inverse(a)
    if op == "det":
        return reduced(a)[1]
    if op == "rank":
        return Fraction(reduced(a)[0])
    if op == "tr":
        return sum((a[i][i] for i in range(len(a))), Fraction(0))
    raise ValueError(op)


def holds(f, env):
    op, *args = f
    if op == "and":
        return all(holds(a, env) for a in args)
    if op == "or":
        return any(holds(a, env) for a in args)
    if op == "=>":
        return not holds(args[0], env) or holds(args[1], env)
    a, b = value(args[0], env), value(args[1], env)
    if a is None or b is None:
        return False
    if b == "zero":
        b = [[Fraction(0)]*len(a[0]) for _ in a]
    return {"=": a == b, "!=": a != b}[op] if op in ("=", "!=") else (a <= b if op == "<=" else a < b)


# --- La scrittura in LaTeX. Il livello dice quando servono le parentesi.

def tex(t, level=0):
    op, *args = t
    if op == "num":
        q = Fraction(args[0])
        s = str(q) if q.denominator == 1 else rf"\frac{{{q.numerator}}}{{{q.denominator}}}"
        return f"({s})" if q < 0 and level else s
    if op == "var":
        return args[0]
    if op == "I":
        return f"I_{{{args[0]}}}"
    if op == "zero":
        return "0"
    if op in "+-":
        s = tex(args[0])+op+tex(args[1], 1 if op == "-" or args[1][0] in ("neg", "num") else 0)
        return f"({s})" if level else s
    if op == "neg":
        s = "-"+tex(args[0], 1)
        return f"({s})" if level else s
    if op == "*":
        s = tex(args[0], 1)+tex(args[1], 1)
        return f"({s})" if level > 1 else s
    if op == "t":
        return tex(args[0], 2)+"^{T}" if args[0][0] in ("var", "+", "-", "*", "neg") else f"({tex(args[0])})^{{T}}"
    if op == "^":
        return (tex(args[0], 2) if args[0][0] in ("var", "+", "-", "*", "neg") else f"({tex(args[0])})")+f"^{{{args[1]}}}"
    if op == "c^n":
        return f"({tex(args[0])})^{{{tex(args[1])}}}"
    if op == "inv":
        return (tex(args[0], 2) if args[0][0] in ("var", "+", "-", "*", "neg") else f"({tex(args[0])})")+"^{-1}"
    name = {"det": r"\det", "tr": r"\operatorname{tr}", "rank": r"\operatorname{rank}"}[op]
    return f"{name}({tex(args[0])})"


def formula(f, level=0):
    op, *args = f
    if op in ("and", "or"):
        s = {"and": r" \land ", "or": r" \lor "}[op].join(formula(a, 1) for a in args)
        return f"({s})" if level else s
    if op == "=>":
        s = formula(args[0], 1 if args[0][0] == "or" else 0)+r" \implies "+formula(args[1], 1 if args[1][0] == "=>" else 0)
        return f"({s})" if level else s
    return tex(args[0])+{"=": " = ", "!=": r" \ne ", "<=": r" \le ", "<": " < "}[op]+tex(args[1])


# --- Polinomi non commutativi, per costruire enunciati veri: {parola: numero}.
# Una parola è una tupla di (lettera, trasposta).

def expand(t):
    op, *args = t
    if op == "var":
        return {((args[0], False),): Fraction(1)}
    if op == "I":
        return {(): Fraction(1)}
    if op == "num":
        return {(): Fraction(args[0])}
    if op == "zero":
        return {}
    a = expand(args[0])
    if op == "neg":
        return {w: -c for w, c in a.items()}
    if op == "t":
        return {tuple((x, not s) for x, s in reversed(w)): c for w, c in a.items()}
    if op == "^":
        r = {(): Fraction(1)}
        for _ in range(args[1]):
            r = times(r, a)
        return r
    b = expand(args[1])
    if op == "*":
        return times(a, b)
    r = dict(a)
    for w, c in b.items():
        r[w] = r.get(w, 0)+(c if op == "+" else -c)
    return {w: c for w, c in r.items() if c}


def times(a, b):
    r = {}
    for u, c in a.items():
        for v, d in b.items():
            r[u+v] = r.get(u+v, 0)+c*d
    return {w: c for w, c in r.items() if c}


def word(w):
    t = None
    for x, s in w:
        one = ("t", ("var", x)) if s else ("var", x)
        t = one if t is None else ("*", t, one)
    return t if t else ("I", "n")


def written(p, rng):
    """Un polinomio come somma, in ordine casuale."""
    terms = list(p.items())
    rng.shuffle(terms)
    t = None
    for w, c in terms:
        one = word(w) if abs(c) == 1 else ("*", ("num", abs(c)), word(w))
        t = (one if c > 0 else ("neg", one)) if t is None else ("+" if c > 0 else "-", t, one)
    return t if t else ("zero",)


def some(rng, letters, depth):
    """Un'espressione quadrata casuale."""
    if not depth or rng.random() < .2:
        return ("var", rng.choice(letters)) if rng.random() < .85 else ("I", "n")
    k = rng.randrange(7)
    if k < 2:
        return ("+" if k else "-", some(rng, letters, depth-1), some(rng, letters, depth-1))
    if k < 5:
        return ("*", some(rng, letters, depth-1), some(rng, letters, depth-1))
    if k == 5:
        return ("t", some(rng, letters, depth-1))
    return ("^", ("var", rng.choice(letters)), 2)


def spoil(p, rng, letters):
    """Cambia un coefficiente o aggiunge una parola."""
    p = dict(p)
    w = rng.choice(list(p)) if p and rng.random() < .5 else tuple((rng.choice(letters), rng.random() < .3) for _ in range(rng.randint(1, 2)))
    p[w] = p.get(w, 0)+rng.choice((-2, -1, 1, 2))
    return {w: c for w, c in p.items() if c}


A, B, I, ZERO = ("var", "A"), ("var", "B"), ("I", "n"), ("zero",)
T = lambda x: ("t", x)
P = lambda x, y: ("*", x, y)
EQ = lambda x, y: ("=", x, y)
DET, TR, RANK = (lambda x: ("det", x)), (lambda x: ("tr", x)), (lambda x: ("rank", x))
ONE, N = ("num", 1), ("var", "n")
RELATIONS = [EQ(P(A, B), P(B, A)), EQ(("^", A, 2), A), EQ(("^", A, 2), ZERO), EQ(("^", A, 2), I), EQ(T(A), A), EQ(T(A), ("neg", A)),
             EQ(P(T(A), A), I), EQ(P(A, B), I), EQ(P(A, B), ZERO), EQ(("^", B, 2), B), EQ(T(B), B), EQ(P(A, B), A), EQ(P(B, A), B),
             EQ(("+", A, B), I), EQ(("^", A, 3), ZERO), EQ(("+", A, B), P(A, B)), EQ(("^", A, 2), ("+", A, I)), EQ(("-", P(A, B), P(B, A)), A)]
CLAIMS = RELATIONS+[EQ(P(B, A), I), EQ(P(B, A), ZERO), EQ(A, ZERO), EQ(B, ZERO), EQ(A, I), EQ(A, B), EQ(DET(A), ("num", 0)), EQ(DET(A), ONE), ("!=", DET(A), ("num", 0)),
                    EQ(("^", DET(A), 2), ONE), EQ(("^", DET(A), 2), DET(A)), EQ(TR(A), ("num", 0)), EQ(TR(A), RANK(A)), EQ(RANK(A), N), EQ(("+", RANK(A), RANK(B)), N),
                    ("<=", ("+", RANK(A), RANK(B)), N), ("<=", RANK(A), RANK(B)), EQ(("inv", A), A), EQ(("inv", A), B), EQ(("inv", A), T(A)), ("!=", DET(("+", I, A)), ("num", 0)),
                    EQ(DET(("+", I, A)), ONE), EQ(("^", P(A, B), 2), P(A, B)), EQ(("^", P(A, B), 2), P(("^", A, 2), ("^", B, 2))), EQ(TR(P(A, B)), ("num", 0)), ("<=", ("num", 0), TR(A)),
                    EQ(T(P(A, B)), P(A, B)), ("<=", ("num", 0), TR(("^", A, 2))), EQ(P(DET(A), DET(B)), ONE)]


def scalar_claim(rng, letters):
    """Un'affermazione su determinante, traccia o rango: (formula, vera?)."""
    w = [(rng.choice(letters), rng.random() < .3) for _ in range(rng.randint(2, 4))]
    x = word(w)
    k = rng.randrange(7)
    if k == 0:
        j = rng.randrange(len(w))
        v = w[j:]+w[:j]
        if rng.random() < .5:
            v = [(a, not s) for a, s in reversed(v)]
        if rng.random() < .3:
            rng.shuffle(v)
            return EQ(TR(x), TR(word(v))), None
        return EQ(TR(x), TR(word(v))), True
    if k == 1:
        v = [(a, rng.random() < .5) for a, _ in w]
        rng.shuffle(v)
        return EQ(DET(x), DET(word(v))), True
    if k == 2:
        c = rng.choice((2, 3, -1, -2))
        right = P(("c^n", ("num", c), N), DET(x))
        return (EQ(DET(P(("num", c), x)), right), True) if rng.random() < .7 else (EQ(DET(P(("num", c), x)), P(("num", c), DET(x))), None)
    j = rng.randrange(1, len(w))
    u, v = word(w[:j]), word(w[j:])
    if k == 3:
        left, right = RANK(x), RANK(rng.choice((u, v)))
        return (("<=", left, right), True) if rng.random() < .7 else (("<=", right, left), None)
    if k == 4:
        return (("<=", ("+", RANK(u), RANK(v)), ("+", N, RANK(x))), True) if rng.random() < .7 else (("<=", ("+", RANK(u), RANK(v)), RANK(x)), None)
    if k == 5:
        sign = rng.choice("+-")
        left, right = RANK((sign, u, v)), ("+", RANK(u), RANK(v))
        return (("<=", left, right), True) if rng.random() < .7 else (EQ(left, right), None)
    return (EQ(DET(("+", I, P(u, v))), DET(("+", I, P(v, u)))), True) if rng.random() < .7 else (EQ(DET(("+", I, P(u, v))), ("+", ONE, DET(x))), None)


def problem(rng):
    """(quantificatori, formula, vera per costruzione)."""
    letters = ["A", "B", "C"][:rng.choice((1, 2, 2, 3))]
    k = rng.random()
    if k < .3:
        e = some(rng, letters, 3)
        p = expand(e)
        true = rng.random() < .7
        return letters, EQ(e, written(p if true else spoil(p, rng, letters), rng)), true or None
    if k < .6:
        letters = ["A", "B"]
        hyps = rng.sample(RELATIONS, rng.choice((1, 1, 2)))
        total = {}
        for h in hyps:
            d = expand(("-", h[1], h[2]))
            for _ in range(rng.randint(1, 2)):
                side = lambda: {tuple((rng.choice(letters), rng.random() < .2) for _ in range(rng.choice((0, 0, 1, 1, 2)))): Fraction(1)}
                one = times(times(side(), d), side())
                if rng.random() < .3:
                    one = {tuple((x, not s) for x, s in reversed(w)): c for w, c in one.items()}
                c = rng.choice((-1, 1, 1, 2))
                for w, v in one.items():
                    total[w] = total.get(w, 0)+c*v
        total = {w: c for w, c in total.items() if c}
        true = rng.random() < .7
        if not true:
            total = spoil(total, rng, letters)
        part = {w: c for w, c in total.items() if rng.random() < .5}
        rest = {w: -c for w, c in total.items() if w not in part}
        claim = EQ(written(part, rng), written(rest, rng))
        if claim[1] == ZERO:
            claim = EQ(claim[2], ZERO)
        if claim[1] == ZERO:
            claim = EQ(A, A)
        return letters, ("=>", hyps[0] if len(hyps) == 1 else ("and", *hyps), claim), true or None
    if k < .8:
        f, true = scalar_claim(rng, letters)
        return letters, f, true
    letters = ["A", "B"]
    hyps = rng.sample(RELATIONS, rng.choice((1, 2)))
    return letters, ("=>", hyps[0] if len(hyps) == 1 else ("and", *hyps), rng.choice(CLAIMS)), None


def samples(rng):
    """Matrici tra cui cercare un controesempio: tutte quelle piccole, poi
    quelle che le ipotesi solite chiedono, e qualcuna a caso."""
    ones = [[[Fraction(a)]] for a in (-2, -1, 0, 1, 2, "1/2", "-1/2")]
    twos = [[[Fraction(a), Fraction(b)], [Fraction(c), Fraction(d)]] for a, b, c, d in tuples((-1, 0, 1), repeat=4)]
    threes = []
    for rows in ("100010001", "010001100", "010100001", "010001000", "011001000", "100000000", "100010000", "110000000", "000000000", "0-10100001", "0-1010000-1"):
        v = [Fraction(x) for x in re.findall(r"-?\d", rows)]
        threes.append([v[i:i+3] for i in (0, 3, 6)])
    for _ in range(12):
        threes.append([[Fraction(rng.randint(-2, 2)) for _ in range(3)] for _ in range(3)])
    return {1: ones, 2: twos, 3: threes}


def refuted(letters, f, pool, rng):
    """Un controesempio, o None."""
    for n, list_ in pool.items():
        total = len(list_)**len(letters)
        if total <= 7000:
            cases = tuples(list_, repeat=len(letters))
        else:
            cases = ([rng.choice(list_) for _ in letters] for _ in range(3000))
        for mats in cases:
            env = dict(zip(letters, mats), n=Fraction(n))
            if not holds(f, env):
                return env
    return None


def source_of(letters, f):
    return r"\forall n \in \mathbb{N}\ \forall "+",".join(letters)+r" \in \mathbb{R}^{n\times n}\ ("+formula(f)+")"


def accepted(checker, path, text):
    path.write_text(text)
    return "ACCEPTED" in subprocess.run([checker, str(path)], text=True, capture_output=True).stdout


def main():
    engine, checker, seed, count, folder = sys.argv[1:]
    work, rng = Path(folder), random.Random(int(seed))
    work.mkdir(parents=True, exist_ok=True)
    data = []
    while len(data) < int(count):
        p = problem(rng)
        if source_of(*p[:2]) not in [source_of(*d[:2]) for d in data]:
            data.append(p)
    tex_file, proof_file, forged = work/"mdimn.tex", work/"mdimn.cert", work/"forged.cert"
    tex_file.write_text("\\begin{enumerate}\n"+"".join(f"\\item $\\displaystyle {source_of(l, f)}$\n" for l, f, _ in data)+"\\end{enumerate}\n")
    run = subprocess.run([engine, "--certificates", str(proof_file), str(tex_file)], text=True, capture_output=True)
    (work/"mdimn.log").write_text(run.stdout+run.stderr)
    verdict = {int(k): v for k, v in re.findall(r"^ *(\d+)\. (PROVED|FALSE|NOT PROVED|UNSUPPORTED)", run.stdout, re.M)}
    if run.returncode < 0 or len(verdict) != len(data):
        raise SystemExit(f"BUG: incomplete run for seed {seed}: {len(verdict)}/{len(data)}, exit {run.returncode}")
    # I certificati stanno nell'ordine degli enunciati decisi.
    decided = [k for k in sorted(verdict) if verdict[k] in ("PROVED", "FALSE")]
    texts = re.findall(r"^certificate .*?\nend\n", proof_file.read_text(), re.S | re.M)
    if len(texts) != len(decided):
        raise SystemExit(f"BUG: {len(decided)} verdicts and {len(texts)} certificates for seed {seed}")
    certificate = dict(zip(decided, texts))
    pool, bugs, suspects, open_, missed = samples(rng), 0, 0, 0, 0
    tally, false_sources, proofs = {}, [], []
    for k, (letters, f, true) in enumerate(data, 1):
        s, v = source_of(letters, f), verdict[k]
        tally[v] = tally.get(v, 0)+1
        counter = refuted(letters, f, pool, rng)
        if true and counter:
            raise SystemExit(f"the oracle contradicts its own construction: {s}")
        if counter:
            false_sources.append((letters, s))
        if v in ("PROVED", "FALSE"):
            text = certificate[k]
            bound = re.search(r"^source \d+ ([0-9a-f]+)$", text, re.M)
            if (bound and bytes.fromhex(bound[1]).decode().replace("\\displaystyle ", "") != s) or not accepted(checker, forged, text):
                print(f"BUG: no accepted certificate for {k}: {s}")
                bugs += 1
                continue
        if v == "PROVED":
            if text.startswith("certificate matrix-calculus"):
                proofs.append((letters, text))
            if counter:
                print(f"BUG: proved a falsehood {k}: {s}\n  {counter}")
                bugs += 1
        elif v == "FALSE":
            model = re.search(r"\nmodel ([-\d/ ]+)\n", text)
            if true:
                print(f"BUG: refuted a truth {k}: {s}")
                bugs += 1
            elif model:
                values = iter(map(Fraction, model[1].split()))
                n = int(next(values))
                env = {"n": Fraction(n)}
                for x in letters:
                    env[x] = [[next(values) for _ in range(n)] for _ in range(n)]
                if next(values, None) is not None or holds(f, env):
                    print(f"BUG: the printed counterexample is none {k}: {s}")
                    bugs += 1
            elif not counter:
                print(f"SUSPECT: refuted without an example {k}: {s}")
                suspects += 1
        else:
            open_ += 1
            missed += bool(true)
            if true or counter:
                print(f"open {k} ({'true' if true else 'false'}): {s}")
    # Certificati rovinati: un'altra sorgente, che si sa falsa, o un numero cambiato.
    tried = passed = 0
    for letters, text in proofs:
        for other, s in rng.sample(false_sources, min(4, len(false_sources))):
            body = re.sub(r"^source .*$", f"source {len(s.encode())} {s.encode().hex()}", text, count=1, flags=re.M)
            lines = body.split("\n")
            if rng.random() < .5:
                at = rng.randrange(5, max(6, len(lines)-2))
                lines[at] = re.sub(r"\d+", lambda m: str(max(1, int(m[0])+rng.choice((-1, 0, 1)))), lines[at])
            tried += 1
            if accepted(checker, forged, "\n".join(lines)):
                print(f"BUG: a forged certificate passed for {s}")
                passed += 1
    bugs += passed
    print(f"seed {seed}: {len(data)} statements, "+", ".join(f"{v} {tally[v]}" for v in sorted(tally))+
          f"; {open_} open ({missed} true by construction); {tried} forged certificates, {passed} accepted; {suspects} suspect, {bugs} BUG")
    return bugs > 0


if __name__ == "__main__":
    sys.exit(main())
