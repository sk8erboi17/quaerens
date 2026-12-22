"""Enunciati casuali sulle norme di matrici di ordine qualsiasi (capitolo 450).

Uso: python3 -I fuzz_matrix_norms.py <motore> <checker> <seme> <numero> <cartella>

Quattro famiglie: stime ||P|| <= b(P), dove b si costruisce su un'espressione
P con la disuguaglianza triangolare e quella del prodotto; stime su Ax con x
vettore; conseguenze di ipotesi come Q^T Q = I, P^2 = P, ||A|| < 1; relazioni
tra la norma spettrale, quella di Frobenius e la traccia. Una parte è vera per
costruzione, una parte è guastata apposta, una parte è presa a caso.

L'oracolo non conosce il motore. Le matrici sono esplicite, di ordine 1, 2 e 3,
con elementi razionali; una norma è un intervallo [lo, hi] di razionali che la
contiene di sicuro: ||A|| <= s se e solo se s^2 I - A^T A è semidefinita
positiva, e questo si decide con i razionali. Un confronto vale soltanto se gli
intervalli lo decidono, altrimenti il caso si salta.

Stampa BUG se il motore dimostra una falsità o il verificatore accetta un
certificato rovinato, SUSPECT se un FALSE non è confermato nella finestra.
"""
import random
import re
import subprocess
import sys
from fractions import Fraction
from itertools import product as tuples
from math import isqrt
from pathlib import Path

F = Fraction


class Unsure(Exception):
    """Gli intervalli non bastano a decidere."""


# --- Matrici esplicite: una lista di righe. I numeri sono coppie (lo, hi).

def eye(n):
    return [[F(i == j) for j in range(n)] for i in range(n)]


def mul(a, b):
    return [[sum((x*y for x, y in zip(r, c)), F(0)) for c in zip(*b)] for r in a]


def flip(a):
    return [list(r) for r in zip(*a)]


def eliminate(a):
    """L'inversa e il determinante di una matrice quadrata; (None, 0) se è singolare."""
    n, det = len(a), F(1)
    b = [list(r)+e for r, e in zip(a, eye(n))]
    for c in range(n):
        p = next((i for i in range(c, n) if b[i][c]), None)
        if p is None:
            return None, F(0)
        if p != c:
            b[c], b[p], det = b[p], b[c], -det
        det *= b[c][c]
        b[c] = [x/b[c][c] for x in b[c]]
        for i in range(n):
            if i != c and b[i][c]:
                b[i] = [x-b[i][c]*y for x, y in zip(b[i], b[c])]
    return [r[n:] for r in b], det


def root(x):
    """[lo, hi] che contiene la radice di x >= 0; un punto se è razionale."""
    p, q = isqrt(x.numerator), isqrt(x.denominator)
    if p*p == x.numerator and q*q == x.denominator:
        return F(p, q), F(p, q)
    k = 10**15
    v = isqrt(x.numerator*k*k//x.denominator)
    return F(v, k), F(v+1, k)


def shape(g, s):
    """Il segno di s I - g per g simmetrica: -1, 0 (semidefinita) o 1."""
    n, sign = len(g), 1
    m = [[(s if i == j else 0)-g[i][j] for j in range(n)] for i in range(n)]
    for k in range(n):
        if m[k][k] < 0:
            return -1
        if m[k][k] == 0:
            if any(m[k][j] for j in range(k+1, n)):
                return -1
            sign = 0
            continue
        for i in range(k+1, n):
            for j in range(k+1, n):
                m[i][j] -= m[i][k]*m[k][j]/m[k][k]
    return sign


def alike(a, b):
    """Una matrice 1 x 1 accanto a un numero è un numero, come x^T y."""
    if isinstance(a, list) and isinstance(b, tuple) and len(a) == len(a[0]) == 1:
        a = a[0][0], a[0][0]
    if isinstance(b, list) and isinstance(a, tuple) and len(b) == len(b[0]) == 1:
        b = b[0][0], b[0][0]
    return a, b


known = {}


def spectral(a):
    """[lo, hi] che contiene la norma spettrale di a."""
    if len(a) == 1 or len(a[0]) == 1:
        return root(sum((x*x for r in a for x in r), F(0)))
    key = tuple(map(tuple, a))
    if key not in known:
        g = mul(flip(a), a)
        n = len(g)
        trace = sum((g[i][i] for i in range(n)), F(0))
        # Una stima con i numeri in virgola mobile, poi i segni esatti.
        v = [1.0+.1*i for i in range(n)]
        e = 0.0
        for _ in range(200):
            w = [sum(float(g[i][j])*v[j] for j in range(n)) for i in range(n)]
            e = max(map(abs, w)) or 0.0
            if not e:
                break
            v = [x/e for x in w]
        guess = F(e).limit_denominator(2000)
        if trace == 0:
            known[key] = (F(0), F(0))
        elif shape(g, guess) == 0:
            known[key] = root(guess)
        else:
            lo, hi = F(0), trace
            for k in (F(e)*(1-F(1, 10**9)), F(e)*(1+F(1, 10**9))):
                k = k.limit_denominator(10**12)
                if lo < k < hi:
                    if shape(g, k) > 0:
                        hi = k
                    else:
                        lo = k
            while hi-lo > trace/10**8:
                k = (lo+hi)/2
                if shape(g, k) > 0:
                    hi = k
                else:
                    lo = k
            known[key] = (root(lo)[0], root(hi)[1])
    return known[key]


def value(t, env):
    """Il valore di un termine: matrice o coppia (lo, hi); None se non è definito."""
    op, *args = t
    if op == "num":
        return F(args[0]), F(args[0])
    if op == "var":
        return env[args[0]]
    if op == "I":
        return eye(int(env["n"][0]))
    if op == "zero":
        return "zero"
    v = [value(a, env) for a in args if isinstance(a, tuple)]
    if None in v:
        return None
    a, b = alike(v[0], v[1]) if len(v) > 1 else (v[0], None)
    matrix = isinstance(a, list)
    if op in "+-":
        if matrix:
            s = 1 if op == "+" else -1
            return [[x+s*y for x, y in zip(r, q)] for r, q in zip(a, b)]
        return (a[0]+b[0], a[1]+b[1]) if op == "+" else (a[0]-b[1], a[1]-b[0])
    if op == "*":
        if matrix and isinstance(b, list):
            p = mul(a, b)
            return (p[0][0], p[0][0]) if len(p) == len(p[0]) == 1 and len(a[0]) > 1 else p
        if matrix or isinstance(b, list):
            c, m = (b, a) if matrix else (a, b)
            if c[0] != c[1]:
                raise Unsure
            return [[c[0]*x for x in r] for r in m]
        p = [x*y for x in a for y in b]
        return min(p), max(p)
    if op == "/":
        if b[0] == b[1] == 0:
            return None
        if b[0] <= 0 <= b[1]:
            raise Unsure
        p = [x/y for x in a for y in b]
        return min(p), max(p)
    if op == "t":
        return flip(a)
    if op == "^":
        r = eye(len(a)) if matrix else (F(1), F(1))
        for _ in range(args[1]):
            r = mul(r, a) if matrix else value(("*", ("var", "a"), ("var", "r")), {"a": a, "r": r})
        return r
    if op == "inv":
        return eliminate(a)[0]
    if op == "det":
        d = eliminate(a)[1]
        return d, d
    if op == "tr":
        d = sum((a[i][i] for i in range(len(a))), F(0))
        return d, d
    if op == "F":
        return root(sum((x*x for r in a for x in r), F(0)))
    if op == "N":
        if matrix:
            return spectral(a)
        return (F(0) if a[0] < 0 < a[1] else min(map(abs, a))), max(map(abs, a))
    raise ValueError(op)


def holds(f, env):
    """Vero o falso; solleva Unsure se gli intervalli non decidono."""
    op, *args = f
    if op == "and":
        return all([holds(a, env) for a in args])
    if op == "=>":
        return not holds(args[0], env) or holds(args[1], env)
    a, b = value(args[0], env), value(args[1], env)
    if a is None or b is None:
        return False
    a, b = alike(a, b)
    if isinstance(a, list):
        same = not any(x for r in a for x in r) if b == "zero" else a == b
        return same == (op == "=")
    if op == "<=" and a[1] <= b[0] or op == "<" and a[1] < b[0]:
        return True
    if op == "<=" and a[0] > b[1] or op == "<" and a[0] >= b[1]:
        return False
    if op in ("=", "!=") and (a[1] < b[0] or b[1] < a[0]):
        return op == "!="
    if a[0] == a[1] and b[0] == b[1]:
        return {"=": a == b, "!=": a != b}[op]
    raise Unsure


# --- La scrittura in LaTeX.

def tex(t, level=0):
    op, *args = t
    if op == "num":
        q = F(args[0])
        return str(q) if q.denominator == 1 else rf"\frac{{{q.numerator}}}{{{q.denominator}}}"
    if op == "var":
        return args[0]
    if op == "I":
        return "I_{n}"
    if op == "zero":
        return "0"
    if op in "+-":
        s = tex(args[0])+op+tex(args[1], 1 if op == "-" else 0)
        return f"({s})" if level else s
    if op == "*":
        s = tex(args[0], 1)+tex(args[1], 1)
        return f"({s})" if level > 1 else s
    if op == "/":
        return rf"\frac{{{tex(args[0])}}}{{{tex(args[1])}}}"
    if op in ("t", "inv", "^"):
        return tex(args[0], 2)+"^{"+{"t": "T", "inv": "-1"}.get(op, str(args[-1]))+"}"
    if op == "N":
        bar = "|" if args[0][0] in ("tr", "det") or args[0] == ("var", "c") else r"\|"
        return bar+tex(args[0])+bar
    if op == "F":
        return r"\|"+tex(args[0])+r"\|_{F}"
    return {"det": r"\det", "tr": r"\operatorname{tr}"}[op]+f"({tex(args[0])})"


def formula(f, level=0):
    op, *args = f
    if op == "and":
        return r" \land ".join(formula(a, 1) for a in args)
    if op == "=>":
        s = formula(args[0])+r" \implies "+formula(args[1])
        return f"({s})" if level else s
    return tex(args[0])+{"=": " = ", "!=": r" \ne ", "<=": r" \le ", "<": " < "}[op]+tex(args[1])


# --- Gli enunciati.

A, B, C, I, ZERO, X, Y = ("var", "A"), ("var", "B"), ("var", "C"), ("I",), ("zero",), ("var", "x"), ("var", "y")
ONE, N = ("num", 1), ("var", "n")
NORM, FROB, T, INV = (lambda x: ("N", x)), (lambda x: ("F", x)), (lambda x: ("t", x)), (lambda x: ("inv", x))
P, S, D, Q = (lambda x, y: ("*", x, y)), (lambda x, y: ("+", x, y)), (lambda x, y: ("-", x, y)), (lambda x, y: ("/", x, y))
EQ, LE, LT, NE = (lambda x, y: ("=", x, y)), (lambda x, y: ("<=", x, y)), (lambda x, y: ("<", x, y)), (lambda x, y: ("!=", x, y))
SQ = lambda x: ("^", x, 2)


def some(rng, letters, depth):
    """Un'espressione quadrata casuale."""
    if not depth or rng.random() < .25:
        return ("var", rng.choice(letters)) if rng.random() < .9 else I
    k = rng.randrange(6)
    if k < 3:
        return ("+" if k else "-", some(rng, letters, depth-1), some(rng, letters, depth-1))
    if k < 5:
        return P(some(rng, letters, depth-1), some(rng, letters, depth-1))
    return T(some(rng, letters, depth-1))


def bound(t, frobenius, rng):
    """Un maggiorante della norma di t, scritto con le norme delle sue parti."""
    op, *args = t
    kind = FROB if frobenius else NORM
    if op in "+-":
        return S(bound(args[0], frobenius, rng), bound(args[1], frobenius, rng))
    if op == "*":
        first = frobenius and rng.random() < .5
        return P(bound(args[0], first, rng), bound(args[1], frobenius and not first, rng))
    if op == "t" and rng.random() < .8:
        return bound(args[0], frobenius, rng)
    return ONE if op == "I" and not frobenius else kind(t)


def spoil(t, rng):
    """Toglie un addendo o un fattore, o cambia una norma."""
    op, *args = t
    if op in "+*" and rng.random() < .6:
        return rng.choice(args)
    if op in "+*":
        k = rng.randrange(2)
        return (op, spoil(args[0], rng), args[1]) if k else (op, args[0], spoil(args[1], rng))
    return NORM(args[0]) if op == "F" else P(("num", F(1, 2)), t)


HYPOTHESES = [EQ(P(T(A), A), I), EQ(SQ(A), A), EQ(T(A), A), EQ(S(T(A), A), ZERO), NE(("det", A), ("num", 0)), LT(NORM(A), ONE), LE(NORM(A), ONE),
              LE(NORM(A), ("num", F(1, 2))), NE(A, ZERO), EQ(P(A, B), I), EQ(NORM(A), NORM(B)), LE(FROB(A), ONE), EQ(P(A, B), P(B, A)), EQ(P(T(B), B), I), EQ(SQ(A), ZERO)]
CLAIMS = [EQ(NORM(A), ONE), LE(ONE, NORM(A)), LE(NORM(A), ONE), EQ(NORM(P(A, B)), NORM(B)), EQ(FROB(P(A, B)), FROB(B)), EQ(NORM(SQ(A)), SQ(NORM(A))), LE(ONE, P(NORM(A), NORM(INV(A)))),
          LE(NORM(P(A, B)), NORM(B)), LE(NORM(SQ(A)), ("num", F(1, 4))), LT(NORM(P(A, B)), ONE), NE(("det", S(I, A)), ("num", 0)), NE(("det", D(I, A)), ("num", 0)), LE(ONE, NORM(INV(A))),
          EQ(P(NORM(A), NORM(INV(A))), ONE), LE(NORM(B), P(NORM(INV(A)), NORM(P(A, B)))), LE(NORM(INV(D(I, A))), Q(ONE, D(ONE, NORM(A)))), LE(NORM(INV(S(I, A))), ("num", 2)), EQ(NORM(INV(A)), NORM(A)),
          LT(("num", 0), NORM(A)), EQ(NORM(D(I, A)), ONE), LE(NORM(D(I, A)), ("num", 2)), EQ(NORM(P(T(A), A)), ONE), LE(NORM(A), FROB(A)), EQ(NORM(P(T(A), P(B, A))), NORM(B)), EQ(T(A), A),
          LE(("N", ("tr", A)), N), EQ(NORM(P(A, X)), NORM(X)), LE(NORM(P(A, X)), NORM(X)), LE(NORM(X), P(NORM(INV(A)), NORM(P(A, X)))), LE(NORM(D(X, P(A, X))), NORM(X)),
          EQ(SQ(NORM(X)), S(SQ(NORM(P(A, X))), SQ(NORM(D(X, P(A, X)))))), EQ(A, ZERO)]
MIXED = [(LE(NORM(A), FROB(A)), True), (LE(FROB(A), P(N, NORM(A))), True), (LE(SQ(FROB(A)), P(N, SQ(NORM(A)))), True), (EQ(SQ(FROB(A)), ("tr", P(T(A), A))), True), (EQ(SQ(NORM(A)), NORM(P(A, T(A)))), True),
         (EQ(NORM(T(A)), NORM(A)), True), (LE(("N", ("tr", A)), P(N, NORM(A))), True), (LE(D(NORM(A), NORM(B)), NORM(S(A, B))), True), (EQ(NORM(P(X, T(Y))), P(NORM(X), NORM(Y))), True),
         (LE(("tr", A), NORM(A)), None), (LE(FROB(A), NORM(A)), None), (EQ(SQ(NORM(A)), ("tr", P(T(A), A))), None), (LE(NORM(A), ("N", ("tr", A))), None), (LE(NORM(S(A, B)), D(NORM(A), NORM(B))), None),
         (LE(P(NORM(A), NORM(B)), NORM(P(A, B))), None), (LE(P(NORM(X), NORM(Y)), P(T(X), Y)), None), (LE(P(T(X), Y), P(NORM(X), NORM(Y))), True), (LE(NORM(P(A, B)), NORM(P(B, A))), None),
         (EQ(S(SQ(NORM(S(X, Y))), SQ(NORM(D(X, Y)))), P(("num", 2), S(SQ(NORM(X)), SQ(NORM(Y))))), True), (LE(P(T(X), P(A, X)), P(NORM(A), SQ(NORM(X)))), True), (LE(SQ(NORM(S(X, Y))), S(SQ(NORM(X)), SQ(NORM(Y)))), None)]


def problem(rng):
    """(formula, vera per costruzione)."""
    k = rng.random()
    if k < .35:
        p = some(rng, ["A", "B", "C"][:rng.choice((1, 2, 2, 3))], 2)
        frobenius = rng.random() < .25
        left, right, true = (FROB if frobenius else NORM)(p), bound(p, frobenius, rng), True
        if rng.random() < .3:
            right, true = spoil(right, rng), None
        return LE(left, right), true
    if k < .5:
        p, x = some(rng, ["A", "B"], 2), rng.choice((X, S(X, Y), D(X, Y)))
        right, true = P(bound(p, False, rng), bound(x, False, rng)), True
        if rng.random() < .3:
            right, true = spoil(right, rng), None
        return LE(NORM(P(p, x)), right), true
    if k < .85:
        hyps = rng.sample(HYPOTHESES, rng.choice((1, 1, 2)))
        return ("=>", hyps[0] if len(hyps) == 1 else ("and", *hyps), rng.choice(CLAIMS)), None
    return rng.choice(MIXED)


def names(f):
    """Le lettere di una formula."""
    if f[0] == "var":
        return {f[1]}
    return set().union(*[names(a) for a in f[1:] if isinstance(a, tuple)], set())


def source_of(f):
    used = names(f)
    matrices, vectors = [x for x in "ABC" if x in used], [x for x in "xy" if x in used]
    s = r"\forall n \in \mathbb{N}\ "
    if matrices:
        s += r"\forall "+",".join(matrices)+r" \in \mathbb{R}^{n\times n}\ "
    if vectors:
        s += r"\forall "+",".join(vectors)+r" \in \mathbb{R}^{n}\ "
    return s+"("+formula(f)+")"


def samples(rng):
    """Matrici e vettori tra cui cercare un controesempio, per ordine."""
    h, s, c = F(1, 2), F(3, 5), F(4, 5)
    ones = [[[F(a)]] for a in (-2, -1, 0, 1, 2, h, -h)]
    twos = [[[F(a), F(b)], [F(c_), F(d)]] for a, b, c_, d in tuples((-1, 0, 1), repeat=4)]
    twos += [[[s, -c], [c, s]], [[s, c], [c, -s]], [[h, F(0)], [F(0), h]], [[F(0), h], [F(0), F(0)]], [[F(9, 25), F(12, 25)], [F(12, 25), F(16, 25)]], [[F(2), F(0)], [F(0), h]], [[s, F(0)], [F(0), c]],
             [[h, h], [F(0), F(0)]], [[F(0), F(2)], [h, F(0)]]]
    threes = [[[F(x) for x in r] for r in m] for m in (("100", "010", "001"), ("010", "001", "100"), ("010", "001", "000"), ("100", "000", "000"), ("110", "000", "000"), ("100", "010", "000"), ("000", "000", "000"))]
    for _ in range(12):
        threes.append([[F(rng.randint(-2, 2)) for _ in range(3)] for _ in range(3)])
    vectors = {n: [[[F(a)] for a in v] for v in tuples((-1, 0, 1, 2), repeat=n)] for n in (1, 2, 3)}
    return {1: ones, 2: twos, 3: threes}, vectors


def refuted(f, pool, rng):
    """Un controesempio, o None."""
    letters = sorted(names(f)-{"n"})
    for n in (1, 2, 3):
        lists = [pool[0][n] if x in "ABC" else pool[1][n] for x in letters]
        total = 1
        for l in lists:
            total *= len(l)
        cases = tuples(*lists) if total <= 1500 else ([rng.choice(l) for l in lists] for _ in range(1200))
        for chosen in cases:
            env = dict(zip(letters, chosen), n=(F(n), F(n)))
            try:
                if not holds(f, env):
                    return env
            except Unsure:
                pass
    return None


def accepted(checker, path, text):
    path.write_text(text)
    return "ACCEPTED" in subprocess.run([checker, str(path)], text=True, capture_output=True).stdout


def main():
    engine, checker, seed, count, folder = sys.argv[1:]
    work, rng = Path(folder), random.Random(int(seed))
    work.mkdir(parents=True, exist_ok=True)
    data = []
    for _ in range(100*int(count)):
        p = problem(rng)
        if len(data) < int(count) and source_of(p[0]) not in [source_of(d[0]) for d in data]:
            data.append(p)
    tex_file, proof_file, forged = work/"norms.tex", work/"norms.cert", work/"forged.cert"
    tex_file.write_text("\\begin{enumerate}\n"+"".join(f"\\item $\\displaystyle {source_of(f)}$\n" for f, _ in data)+"\\end{enumerate}\n")
    run = subprocess.run([engine, "--certificates", str(proof_file), str(tex_file)], text=True, capture_output=True)
    (work/"norms.log").write_text(run.stdout+run.stderr)
    verdict = {int(k): v for k, v in re.findall(r"^ *(\d+)\. (PROVED|FALSE|NOT PROVED|UNSUPPORTED)", run.stdout, re.M)}
    if run.returncode < 0 or len(verdict) != len(data):
        raise SystemExit(f"BUG: incomplete run for seed {seed}: {len(verdict)}/{len(data)}, exit {run.returncode}")
    bugs = suspects = open_ = missed = 0
    if "did not pass the independent check" in run.stdout+run.stderr:
        print(f"BUG: the checker rejected a certificate of the engine for seed {seed}")
        bugs += 1
    # I certificati stanno nell'ordine degli enunciati decisi.
    decided = [k for k in sorted(verdict) if verdict[k] in ("PROVED", "FALSE")]
    texts = re.findall(r"^certificate .*?\nend\n", proof_file.read_text(), re.S | re.M)
    if len(texts) != len(decided):
        raise SystemExit(f"BUG: {len(decided)} verdicts and {len(texts)} certificates for seed {seed}")
    certificate, pool = dict(zip(decided, texts)), samples(rng)
    tally, false_sources, proofs = {}, [], []
    for k, (f, true) in enumerate(data, 1):
        s, v = source_of(f), verdict[k]
        tally[v] = tally.get(v, 0)+1
        counter = refuted(f, pool, rng)
        if true and counter:
            raise SystemExit(f"the oracle contradicts its own construction: {s}\n  {counter}")
        if counter:
            false_sources.append(s)
        if v in ("PROVED", "FALSE"):
            text = certificate[k]
            bound_to = re.search(r"^source \d+ ([0-9a-f]+)$", text, re.M)
            if (bound_to and bytes.fromhex(bound_to[1]).decode().replace("\\displaystyle ", "") != s) or not accepted(checker, forged, text):
                print(f"BUG: no accepted certificate for {k}: {s}")
                bugs += 1
                continue
        if v == "PROVED":
            if text.startswith("certificate matrix-calculus"):
                proofs.append(text)
            if counter:
                print(f"BUG: proved a falsehood {k}: {s}\n  {counter}")
                bugs += 1
        elif v == "FALSE":
            model = re.search(r"\nmodel ([-\d/ ]+)\n", text)
            if true:
                print(f"BUG: refuted a truth {k}: {s}")
                bugs += 1
            elif model:
                values = iter(map(F, model[1].split()))
                n = int(next(values))
                env = {"n": (F(n), F(n))}
                for x in sorted(names(f)-{"n"}):
                    env[x] = [[next(values) for _ in range(n if x in "ABC" else 1)] for _ in range(n)]
                try:
                    wrong = next(values, None) is not None or holds(f, env)
                except Unsure:
                    wrong = False
                    if not counter:
                        print(f"SUSPECT: the intervals do not decide the counterexample {k}: {s}")
                        suspects += 1
                if wrong:
                    print(f"BUG: the printed counterexample is none {k}: {s}")
                    bugs += 1
            elif not counter:
                print(f"SUSPECT: refuted without an example {k}: {s}")
                suspects += 1
        else:
            open_ += 1
            missed += bool(true)
            if true or counter:
                print(f"open {k} {v} ({'true' if true else 'false'}): {s}")
    # Certificati rovinati: un'altra sorgente, che si sa falsa, o un numero cambiato.
    tried = passed = 0
    for text in proofs:
        for s in rng.sample(false_sources, min(4, len(false_sources))):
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
