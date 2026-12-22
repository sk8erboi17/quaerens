"""Enunciati casuali sull'errore di una formula, per ogni funzione (capitolo 452).

Uso: python3 -I fuzz_error_functionals.py <motore> <checker> <seme> <numero> <cartella>

Ogni enunciato riguarda una combinazione di valori, derivate e integrali di f:
quadrature semplici e composte, differenze finite, passi di metodi a più passi,
interpolazione. I pesi si trovano risolvendo le equazioni dei momenti, e una
parte si guasta apposta; la costante è quella giusta, più larga o più stretta.
I nodi sono numeri, o x + \\lambda h, o a + \\lambda (b-a), o lettere qualsiasi.

L'oracolo non conosce il motore. Calcola il nucleo di Peano punto per punto dalla
definizione, con le frazioni, e ne stima il segno e l'integrale del valore
assoluto su una griglia fitta; quando la differenza è troppo piccola non si
pronuncia. Inoltre ogni enunciato dichiarato vero è provato direttamente su
polinomi casuali, senza passare per il nucleo.

Stampa BUG se un verdetto contraddice l'oracolo o i polinomi, se il verificatore
rifiuta un certificato del motore, o se ne accetta uno rovinato.
"""
import random
import re
import subprocess
import sys
from fractions import Fraction as Q
from math import factorial
from pathlib import Path

GRID = 240


# --- Polinomi in una variabile, come liste di coefficienti.

def value(p, x):
    total = Q(0)
    for c in reversed(p):
        total = total*x+c
    return total


def times(a, b):
    r = [Q(0)]*(len(a)+len(b)-1)
    for i, x in enumerate(a):
        for j, y in enumerate(b):
            r[i+j] += x*y
    return r


def derivative(p, m):
    for _ in range(m):
        p = [i*c for i, c in enumerate(p)][1:] or [Q(0)]
    return p


def area(p, lo, hi):
    f = [Q(0)]+[c/(i+1) for i, c in enumerate(p)]
    return value(f, hi)-value(f, lo)


# --- Un errore ridotto: addendi (m, nodo, peso) e (m, da, a, peso) per gli integrali.

def apply(error, p):
    """L'errore sul polinomio p."""
    total = Q(0)
    for t in error:
        q = derivative(p, t[0])
        total += t[2]*value(q, t[1]) if len(t) == 3 else t[3]*area(q, t[1], t[2])
    return total


def moment(error, j):
    return apply(error, [Q(0)]*j+[Q(1)])


def kernel(error, k, t):
    """Il nucleo in t, dalla definizione: l'errore su (x-t)_+^{k-1}/(k-1)!."""
    total = Q(0)
    for a in error:
        e = k-1-a[0]
        if len(a) == 3:
            if a[1] > t:
                total += a[2]*(a[1]-t)**e/factorial(e)
        elif a[2] > t:
            low = max(a[1], t)
            total += a[3]*((a[2]-t)**(e+1)-(low-t)**(e+1))/factorial(e+1)
    return total


def balance(error, k):
    """(segni visti, integrale di |K|); None se un segno è troppo vicino a zero."""
    nodes = sorted({x for t in error for x in t[1:len(t)-1]})
    signs, total, rows = set(), 0.0, []
    for lo, hi in zip(nodes, nodes[1:]):
        rows.append((float(hi-lo), [float(kernel(error, k, lo+(hi-lo)*Q(2*i+1, 2*GRID))) for i in range(GRID)]))
    top = max((abs(v) for _, r in rows for v in r), default=0.0)
    for width, r in rows:
        total += width*sum(map(abs, r))/GRID
        for v in r:
            if abs(v) > 1e-6*top:
                signs.add(v > 0)
            elif abs(v) > 1e-13*top:
                return None
    return signs, total


def solve(rows, rhs):
    """Un sistema quadrato; None se è singolare."""
    n = len(rows)
    a = [r[:]+[b] for r, b in zip(rows, rhs)]
    for i in range(n):
        p = next((r for r in range(i, n) if a[r][i]), None)
        if p is None:
            return None
        a[i], a[p] = a[p], a[i]
        a[i] = [x/a[i][i] for x in a[i]]
        for r in range(n):
            if r != i and a[r][i]:
                a[r] = [x-a[r][i]*y for x, y in zip(a[r], a[i])]
    return [r[n] for r in a]


# --- La scrittura.

def number(c):
    c = Q(c)
    if c.denominator == 1:
        return str(c.numerator) if c >= 0 else f"-{-c.numerator}"
    return ("-" if c < 0 else "")+f"\\frac{{{abs(c.numerator)}}}{{{c.denominator}}}"


def scaled(c, unit, power):
    """|c| unit^power, come fattore; la stringa vuota se vale uno."""
    c = abs(Q(c))
    text = unit if len(unit) == 1 else f"({unit})"
    top = text if power == 1 else f"{text}^{{{power}}}" if power > 1 else ""
    bottom = text if power == -1 else f"{text}^{{{-power}}}" if power < -1 else ""
    if bottom:
        return f"\\frac{{{c.numerator}}}{{{'' if c.denominator == 1 else c.denominator}{bottom}}}"
    return ("" if c == 1 and top else number(c))+top


def call(m, at, f):
    mark = "'"*m if m < 4 else f"^{{({m})}}"
    return f"{f}{mark}({at})"


def join(parts):
    """Somma di (segno, testo)."""
    text = "".join(("-" if s < 0 else "+")+t for s, t in parts)
    return text[1:] if text.startswith("+") else text


def place(base, x, unit):
    """Il punto base + x unit."""
    if unit is None:
        return number(x)
    if not x:
        return base
    return base+("-" if x < 0 else "+")+("" if abs(x) == 1 else number(abs(x)))+(unit if len(unit) == 1 or abs(x) == 1 and x > 0 else f"({unit})")


def written(error, base, unit, shift, f):
    """L'errore con i nodi base + x unit; l'addendo di ordine m porta unit^(m+shift)."""
    parts = []
    for t in error:
        w = t[-1]
        if not w:
            continue
        power = 0 if unit is None else t[0]+shift-(len(t) == 4)
        c = scaled(w, unit or "h", power)
        c = "" if c == "1" else c
        body = call(t[0], place(base, t[1], unit), f) if len(t) == 3 else \
            f"\\int_{{{place(base, t[1], unit)}}}^{{{place(base, t[2], unit)}}} {call(t[0], 's', f)}\\,ds"
        parts.append((w, c+body))
    return join(parts)


def claims(rng, error, k, before, inside, base, unit, shift, f, factor=""):
    """(enunciato, verità, gemello di verità opposta o None, tipo, costante)."""
    exact = all(moment(error, j) == 0 for j in range(k))
    seen = balance(error, k) if exact else (set(), 0.0)
    total = moment(error, k)/factorial(k)
    if seen is None or exact and not seen[0]:
        return None
    signs, norm = seen
    if exact and len(signs) == 1:
        norm = abs(total)
    text = written(error, base, unit, shift, f)
    size = lambda c: ("" if unit is None else scaled(c, unit, k+shift)) or "1"
    kind = rng.choice("bbmmsz" if unit is None or not factor else "bbms")
    head = f"{before}{inside}"
    if kind == "z":
        s = f"{head}\\ ((\\forall t \\in J\\ ({call(k, 't', f)} = 0)) \\implies {text} = 0)"
        return s, exact, None, kind, None
    if kind == "s":
        up = rng.random() < .5
        s = lambda le: f"{head}\\ ((\\forall t \\in J\\ ({call(k, 't', f)} \\ge 0)) \\implies {text} {'\\le' if le else '\\ge'} 0)"
        truth = exact and signs == {not up}
        other = exact and signs == {up}
        return s(up), truth, s(not up) if other != truth else None, kind, None
    if kind == "m":
        good = total if total else Q(1, 7)
        c = good if rng.random() < .6 else good*rng.choice([Q(-1), Q(1, 2), Q(11, 10), Q(2)])
        s = lambda c: f"{head}\\ \\exists \\xi \\in J\\ ({text} = {'-' if c < 0 else ''}{one(size(c) if unit else number(abs(c)))}{factor}{call(k, chr(92)+'xi', f)})"
        truth = exact and len(signs) == 1 and c == total
        twin = s(good*Q(9, 8)) if truth else s(good) if exact and len(signs) == 1 and total else None
        return s(c), truth, twin, kind, c
    # Con una costante irrazionale si sta lontani dal valore esatto.
    exactly = exact and len(signs) == 1
    near = norm if exactly else rounded(norm)
    c = near*rng.choice([Q(1), Q(1), Q(21, 20), Q(3, 2), Q(19, 20), Q(1, 2)] if exactly else [Q(11, 10), Q(3, 2), Q(9, 10), Q(1, 2)])
    truth = exact and c >= norm
    twin = near*(Q(17, 20) if truth else Q(23, 20))
    m = rng.random() < .3
    def s(c):
        c = one(size(c) if unit else number(c))+factor
        if m:
            return f"{head}\\ (|{text}| \\le {c}\\max_{{t \\in J}}|{call(k, 't', f)}|)"
        return f"{head}\\ \\forall M \\in \\mathbb{{R}}\\ ((\\forall t \\in J\\ (|{call(k, 't', f)}| \\le M)) \\implies |{text}| \\le {c}M)"
    return s(c), truth, s(twin) if exact else None, kind, c


def rounded(x):
    """Un numero scritto con tre cifre vicino a x, piccolo quanto x."""
    return Q(f"{x:.3g}")


def one(t):
    return "" if t == "1" else t


def formula(rng, k, nodes, target):
    """target meno una combinazione dei dati nei nodi, nulla sui gradi minori di k."""
    data = []
    for x in nodes:
        data.append((0, x))
        if k > 1 and rng.random() < .25:
            data.append((1, x))
    rng.shuffle(data)
    if len(data) < k:
        return None
    main, extra = data[:k], data[k:]
    rest = [(m, x, Q(rng.randint(-3, 3), rng.choice([1, 2, 3]))) for m, x in extra]
    rows = [[moment([(m, x, Q(1))], j) for m, x in main] for j in range(k)]
    w = solve(rows, [moment([target]+[(m, x, -c) for m, x, c in rest], j) for j in range(k)])
    if w is None:
        return None
    error = [target]+[(m, x, -c) for (m, x), c in zip(main, w)]+[(m, x, -c) for m, x, c in rest]
    return [t for t in error if t[-1]]


def simple(rng):
    """Una formula su nodi numerici, o x + \\lambda h, o a + \\lambda (b-a)."""
    exact, mode = rng.randint(1, 5), rng.choice(["numbers", "step", "ends", "line"])
    pool = [Q(i, d) for d in (1, 2, 3) for i in range(0, 3*d+1)] if mode in ("numbers", "line") else \
        [Q(i, d) for d in (1, 2) for i in range(-2*d, 2*d+1)] if mode == "step" else [Q(i, d) for d in (2, 3, 4) for i in range(0, d+1)]
    nodes = rng.sample(sorted(set(pool)), min(len(set(pool)), rng.randint(max(1, exact-1), exact+1)))
    if mode == "ends":
        nodes = sorted(set(nodes) | {Q(0), Q(1)})[:exact+2]
    lo, hi = min(nodes), max(nodes)
    if lo == hi:
        return None
    if rng.random() < .55:
        target = (0, lo, hi, Q(1))
    else:
        m = rng.randint(0, min(2, exact-1))
        target = (m, rng.choice(nodes+[(lo+hi)/2]), Q(1))
    error = formula(rng, exact, nodes, target)
    if not error:
        return None
    # I dati si riuniscono: lo stesso valore di f può comparire due volte.
    if rng.random() < .15:
        i = rng.randrange(len(error))
        error[i] = error[i][:-1]+(error[i][-1]*Q(8, 7),)
    used = [x for t in error for x in t[1:len(t)-1]]
    lo, hi = min(used), max(used)
    if lo == hi:
        return None
    k = rng.randint(max(t[0] for t in error)+1, max(exact, max(t[0] for t in error)+1))
    smooth = rng.choice([str(k), str(k), str(k+1), "\\infty"])
    f = rng.choice("fgy")
    if mode in ("numbers", "line"):
        J = "\\mathbb{R}" if mode == "line" else f"[{number(lo)},{number(hi)}]"
        r = claims(rng, error, k, "", f"\\forall {f} \\in C^{{{smooth}}}({J})", "", None, 0, f)
    elif mode == "step":
        J = f"[{place('x', lo, 'h')},{place('x', hi, 'h')}]"
        before = rng.choice(["\\forall x \\in \\mathbb{R}\\ \\forall h \\in (0,+\\infty)\\ ", "\\forall x \\in \\mathbb{R}\\ \\forall h \\in \\mathbb{R}_{>0}\\ "])
        r = claims(rng, error, k, before, f"\\forall {f} \\in C^{{{smooth}}}({J})", "x", "h", rng.randint(-2, 1), f)
    else:
        if (lo, hi) != (0, 1):
            return None
        J = "[a,b]"
        r = claims(rng, error, k, "\\forall a,b \\in \\mathbb{R}\\ (a<b \\implies ", f"\\forall {f} \\in C^{{{smooth}}}({J})", "a", "b-a", rng.randint(0, 1), f)
        r = r and (r[0]+")", r[1], r[2] and r[2]+")", *r[3:])
    if not r or "\\max" in r[0] and J == "\\mathbb{R}":
        return None
    return r[0].replace("\\in J", "\\in "+J), r[1], r[2] and r[2].replace("\\in J", "\\in "+J), r[3], r[4], error, k


def composite(rng):
    """Una quadratura composta su n passi uguali."""
    k = rng.randint(1, 4)
    inner = rng.sample([Q(1, 2), Q(1, 3), Q(2, 3), Q(1, 4), Q(3, 4)], rng.randint(0, 2))
    ends = rng.choice([[Q(0)], [Q(1)], [Q(0), Q(1)], [Q(0), Q(1)]]) if inner or k > 1 else [Q(rng.randint(0, 1))]
    nodes = ends+inner
    if len(nodes) < k:
        return None
    rows = [[x**j for x in nodes[:k]] for j in range(k)]
    free = [Q(rng.randint(0, 2), 4) for _ in nodes[k:]]
    w = solve(rows, [Q(1, j+1)-sum(c*x**j for c, x in zip(free, nodes[k:])) for j in range(k)])
    if w is None:
        return None
    weight = dict(zip(nodes, w+free))
    error = [(0, Q(0), Q(1), Q(1))]+[(0, x, -c) for x, c in weight.items() if c]
    L, R = weight.get(Q(0), Q(0)), weight.get(Q(1), Q(0))
    joint, spoiled = L+R, rng.random() < .2
    if spoiled:
        joint += Q(1, 5)
    step = "h" if rng.random() < .6 else "\\frac{b-a}{n}"
    parts = [(1, "\\int_{a}^{b} f(x)\\,dx")]
    if L:
        parts.append((-L, scaled(L, step, 1).replace("(", "").replace(")", "")+"f(a)"))
    if R:
        parts.append((-R, scaled(R, step, 1).replace("(", "").replace(")", "")+"f(b)"))
    if joint:
        parts.append((-joint, scaled(joint, step, 1).replace("(", "").replace(")", "")+f"\\sum_{{i=1}}^{{n-1}} f(a+i{step})"))
    for x in inner:
        c = weight[x]
        if c:
            parts.append((-c, scaled(c, step, 1).replace("(", "").replace(")", "")+f"\\sum_{{i=0}}^{{n-1}} f(a+(i+{number(x)}){step})"))
    text = join(parts)
    exact = not spoiled
    seen = balance(error, k)
    if seen is None or not seen[0]:
        return None
    signs, norm = seen
    total = moment(error, k)/factorial(k)
    single = len(signs) == 1
    if single:
        norm = abs(total)
    head = "\\forall a,b \\in \\mathbb{R}\\ \\forall n \\in \\mathbb{N}\\ "+("\\forall h \\in \\mathbb{R}\\ ((a<b \\land h = \\frac{b-a}{n}) \\implies " if step == "h" else "(a<b \\implies ")
    head += f"\\forall f \\in C^{{{k}}}([a,b])\\ "
    size = lambda c: ("-" if c < 0 else "")+f"\\frac{{{abs(c.numerator)}(b-a)^{{{k+1}}}}}{{{c.denominator}n^{{{k}}}}}"
    if rng.random() < .5:
        good = total if single else Q(1, 9)
        c = good if rng.random() < .6 else good*rng.choice([Q(-1), Q(1, 2), Q(2)])
        s = lambda c: f"{head}\\exists \\xi \\in [a,b]\\ ({text} = {size(c)}{call(k, chr(92)+'xi', 'f')}))"
        truth = exact and single and c == total
        return s(c), truth, s(good*Q(9, 8)) if truth else None, "m", c, None, k
    near = norm if single else rounded(norm)
    c = near*rng.choice([Q(1), Q(5, 4), Q(1, 2)] if single else [Q(11, 10), Q(9, 10)])
    truth = exact and c >= norm
    s = lambda c: f"{head}\\forall M \\in \\mathbb{{R}}\\ ((\\forall t \\in [a,b]\\ (|{call(k, 't', 'f')}| \\le M)) \\implies |{text}| \\le {size(c)}M))"
    return s(c), truth, s(near*(Q(17, 20) if truth else Q(23, 20))) if exact else None, "b", c, None, k


def symbolic(rng):
    """Nodi qualsiasi: l'interpolazione e le differenze divise."""
    k = rng.randint(1, 3)
    names = [f"x_{{{i}}}" for i in range(k)]
    order = "<".join(names)
    J = f"[{names[0]},{names[-1]}]"
    if k == 1:
        J, order = "[x_{0},x]", "x_{0}<x"
    ahead = f"\\forall {','.join(names)},x \\in \\mathbb{{R}}\\ (({order}" + (f" \\land {names[0]} \\le x \\le {names[-1]}" if k > 1 else "")+f") \\implies \\forall f \\in C^{{{k}}}({J})\\ "
    parts = [(1, "f(x)")]
    for i, a in enumerate(names):
        top = "".join(f"(x-{b})" for b in names if b != a)
        low = "".join(f"({a}-{b})" for b in names if b != a)
        parts.append((-1, (f"\\frac{{{top}}}{{{low}}}" if top else "")+f"f({a})"))
    gap = "".join(f"(x-{b})" for b in names)
    right = rng.random() < .55
    divide = factorial(k) if right else factorial(k)+rng.choice([1, -1, 2]) or 5
    text = join(parts)
    if rng.random() < .5:
        s = lambda d: f"{ahead}\\exists \\xi \\in {J}\\ ({text} = \\frac{{{gap}}}{{{d}}}{call(k, chr(92)+'xi', 'f')}))"
        return s(divide), divide == factorial(k), s(factorial(k) if not right else factorial(k)+1), "m", None, None, k
    s = lambda d: f"{ahead}\\forall M \\in \\mathbb{{R}}\\ ((\\forall t \\in {J}\\ (|{call(k, 't', 'f')}| \\le M)) \\implies |{text}| \\le \\frac{{M}}{{{d}}}|{gap}|))"
    return s(divide), divide <= factorial(k), s(factorial(k) if divide > factorial(k) else factorial(k)+1), "b", None, None, k


def request(rng):
    """La costante migliore di una formula."""
    p = None
    while not p or p[3] not in "bm" or "\\max" in p[0] or not p[5] or not all(moment(p[5], j) == 0 for j in range(p[6])):
        p = simple(rng)
    s, _, _, kind, c, error, k = p
    seen = balance(error, k)
    if seen is None or not seen[0]:
        return None
    signs, norm = seen
    total = moment(error, k)/factorial(k)
    single = len(signs) == 1
    # La costante è l'ultimo fattore scritto: la si moltiplica per la lettera cercata.
    at = s.rindex("\\le " if kind == "b" else " = ")+(4 if kind == "b" else 3)
    tail = s[at:]
    if tail.startswith("-"):
        at, tail = at+1, tail[1:]
    body = s[:at]+"C\\cdot "+tail if tail[0].isdigit() or tail.startswith("\\frac") else s[:at]+"C"+tail
    if kind == "b":
        least = abs(total)/c if single else Q(norm)/c
        return f"\\min\\{{C \\in \\mathbb{{R}} \\mid {body}\\}}", least, single, "S", c, error, k
    return f"\\{{C \\in \\mathbb{{R}} \\mid {body}\\}}", total/c if single else None, True, "S", c, error, k


def problem(rng):
    while True:
        make = rng.choice([simple, simple, simple, composite, symbolic, request])
        p = make(rng)
        if p:
            return p


# --- La prova diretta, i certificati, il giro.

def contradicts(rng, p):
    """Un polinomio che smentisce un enunciato dichiarato vero con nodi ridotti."""
    _, _, _, kind, c, error, k = p
    if not error or kind not in "bm" or c is None:
        return False
    used = [x for t in error for x in t[1:len(t)-1]]
    lo, hi = min(used), max(used)
    for _ in range(6):
        f = [Q(rng.randint(-9, 9)) for _ in range(k+rng.randint(1, 4))]
        d = derivative(f, k)
        seen = [float(value(d, lo+(hi-lo)*Q(i, GRID))) for i in range(GRID+1)]
        e = float(apply(error, f))
        slack = 1e-3*(max(seen)-min(seen)+abs(max(seen)))+1e-12
        if kind == "b" and abs(e) > float(c)*(max(map(abs, seen))+slack):
            return True
        # f^{(k)} si guarda tra i nodi: è lì che sta \xi.
        if kind == "m" and not min(seen)-slack <= e/float(c) <= max(seen)+slack:
            return True
    return False


def altered(text, source=None, answer=None, method=None, point=None):
    for word, new in (("source", source), ("answer", answer)):
        if new is not None:
            text = re.sub(rf"(?m)^{word} \d+ [0-9a-f]+$", lambda _: f"{word} {len(new)} {new.encode().hex()}", text)
    if method:
        text = re.sub(r"(?m)^method \w+$", "method "+method, text)
    if point is not None:
        text = re.sub(r"(?m)^point .*$", "point "+point, text)
    return text


def accepted(checker, path, text):
    path.write_text(text)
    out = subprocess.run([checker, str(path)], text=True, capture_output=True)
    return out.returncode == 0


def main():
    engine, checker, seed, count, folder = sys.argv[1:]
    work, rng = Path(folder), random.Random(int(seed))
    work.mkdir(parents=True, exist_ok=True)
    data = [problem(rng) for _ in range(int(count))]
    tex_file, proof_file, forged = work/"errors.tex", work/"errors.cert", work/"forged.cert"
    tex_file.write_text("\\begin{enumerate}\n"+"".join(f"\\item $\\displaystyle {p[0]}$\n" for p in data)+"\\end{enumerate}\n")
    run = subprocess.run([engine, "--certificates", str(proof_file), str(tex_file)], text=True, capture_output=True)
    (work/"errors.log").write_text(run.stdout+run.stderr)
    verdict = {int(k): (v, rest) for k, v, rest in re.findall(r"^ *(\d+)\. (PROVED|FALSE|SOLVED|NOT PROVED|UNSUPPORTED)(.*)$", run.stdout, re.M)}
    if run.returncode < 0 or len(verdict) != len(data):
        raise SystemExit(f"BUG: incomplete run for seed {seed}: {len(verdict)}/{len(data)}, exit {run.returncode}")
    bugs = open_ = irrational = 0
    if "did not pass the independent check" in run.stdout+run.stderr:
        print(f"BUG: the checker rejected a certificate of the engine for seed {seed}")
        bugs += 1
    decided = [k for k in sorted(verdict) if verdict[k][0] in ("PROVED", "FALSE", "SOLVED")]
    texts = re.findall(r"^certificate .*?\nend\n", proof_file.read_text(), re.S | re.M)
    if len(texts) != len(decided):
        raise SystemExit(f"BUG: {len(decided)} verdicts and {len(texts)} certificates for seed {seed}")
    tally, tried, passed = {}, 0, 0
    for k, text in zip(decided, texts):
        p, (v, rest) = data[k-1], verdict[k]
        shown = "\\displaystyle "+p[0]
        if (v == "SOLVED") != (p[3] == "S") or p[3] != "S" and (v == "PROVED") != p[1]:
            print(f"BUG: {v} against the oracle {k}: {p[0]}")
            bugs += 1
        elif v == "SOLVED":
            got = rest.rsplit("checked: ", 1)[1].strip()
            nothing = got == "\\emptyset"
            found = re.fullmatch(r"(?:\\\{)?(-?)(?:\\frac\{(\d+)\}\{(\d+)\}|(\d+))(?:\\\})?", got)
            x = None if nothing or not found else Q(int(found[4] or found[2]), int(found[3] or 1))*(-1 if found[1] else 1)
            if (p[1] is None) != nothing or x is not None and (x != p[1] if p[2] else abs(x-p[1]) > Q(1, 500)*p[1]) or x is None and not nothing:
                print(f"BUG: {got} instead of {p[1]} {k}: {p[0]}")
                bugs += 1
        elif v == "PROVED" and contradicts(rng, p):
            print(f"BUG: a polynomial contradicts {k}: {p[0]}")
            bugs += 1
        # I certificati rovinati: la risposta opposta, l'enunciato gemello con la
        # verità opposta, un'altra strada, un altro punto.
        other = [m for m in ("instance", "uniform", "divided")]
        size = int(re.search(r"(?m)^point (\d+)", text)[1])
        point = f"{size}"+"".join(f" {rng.randint(1, 9)} {rng.randint(1, 4)}" for _ in range(size))
        if v == "SOLVED":
            answer = bytes.fromhex(re.search(r"(?m)^answer \d+ ([0-9a-f]+)$", text)[1]).decode()
            spots = [i for i, c in enumerate(answer) if c.isdigit()]
            bad = "\\{0\\}" if not spots else answer[:spots[0]]+str(int(answer[spots[0]]) % 9+1)+answer[spots[0]+1:]
            wrong = [altered(text, answer=bad), altered(text, answer="true"), altered(text, answer=bad, method="divided")]
        else:
            flipped = "false" if v == "PROVED" else "true"
            wrong = [altered(text, answer=flipped, method=m) for m in other]+[altered(text, answer=flipped, method="instance", point=point)]
            if p[2]:
                twin = "\\displaystyle "+p[2]
                kept = "true" if v == "PROVED" else "false"
                wrong += [altered(text, source=twin, answer=kept, method=m) for m in other]
        assert shown.encode().hex() in text
        for w in wrong:
            tried += 1
            if accepted(checker, forged, w):
                print(f"BUG: a forged certificate passed for {k}: {p[0]}\n{w}")
                passed += 1
    for k, (v, _) in verdict.items():
        tally[v] = tally.get(v, 0)+1
        # La costante migliore di un nucleo che cambia segno può essere irrazionale.
        if v == "NOT PROVED" and data[k-1][3] == "S" and not data[k-1][2]:
            irrational += 1
        elif v in ("NOT PROVED", "UNSUPPORTED"):
            open_ += 1
            print(f"open {k} {v} ({data[k-1][1]}): {data[k-1][0]}")
    bugs += passed
    print(f"seed {seed}: {len(data)} statements, "+", ".join(f"{v} {tally[v]}" for v in sorted(tally))+
          f"; {open_} open, {irrational} constants not written; {tried} forged certificates, {passed} accepted; {bugs} BUG")
    return bugs > 0


if __name__ == "__main__":
    sys.exit(main())
