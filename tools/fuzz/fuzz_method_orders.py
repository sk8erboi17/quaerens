"""Enunciati casuali sull'ordine di un metodo, per ogni funzione (capitolo 453).

Uso: python3 -I fuzz_method_orders.py <motore> <checker> <seme> <numero> <cartella>

Ogni enunciato parla di una formula di differenze, di un metodo a più passi, di
una quadratura, di un metodo di Runge-Kutta o di un'iterazione per gli zeri. I
coefficienti si trovano risolvendo le condizioni, e una parte si guasta apposta;
l'ordine affermato è quello giusto, uno più alto o uno più basso.

L'oracolo non conosce getti né condizioni d'ordine. Prende al posto delle
funzioni polinomi casuali con coefficienti esatti, calcola la formula come serie
di potenze di h e guarda la prima potenza che non si annulla. Se per un
polinomio la potenza è troppo bassa l'enunciato è falso; se per molti polinomi
casuali non lo è mai, l'enunciato è vero, salvo una coincidenza che con numeri
presi tra migliaia non si presenta. Le condizioni sui parametri si controllano
nello stesso modo, in punti che le soddisfano e in punti che non lo fanno.

Stampa BUG se un verdetto contraddice l'oracolo, se il verificatore rifiuta un
certificato del motore, o se ne accetta uno rovinato.
"""
import random
import re
import subprocess
import sys
from fractions import Fraction as Q
from math import factorial
from pathlib import Path

TERMS = 12          # coefficienti tenuti in una serie


# --- Le serie h^low (c0 + c1 h + ...), troncate dopo TERMS coefficienti -------

def strip(low, c):
    k = 0
    while k < len(c) and not c[k]:
        k += 1
    return (low+k, c[k:]) if k < len(c) else (low+k, [])


def plus(a, b):
    low = min(a[0], b[0])
    end = min(a[0]+len(a[1]), b[0]+len(b[1]))
    at = lambda s, e: s[1][e-s[0]] if 0 <= e-s[0] < len(s[1]) else Q(0)
    return low, [at(a, e)+at(b, e) for e in range(low, end)]


def times(a, b):
    n = min(len(a[1]), len(b[1]))
    return a[0]+b[0], [sum((a[1][i]*b[1][k-i] for i in range(k+1)), Q(0)) for k in range(n)]


def over(a, b):
    b = strip(*b)
    if not b[1]:
        raise ZeroDivisionError
    n, r = min(len(a[1]), len(b[1])), []
    for k in range(n):
        r.append((a[1][k]-sum((b[1][i]*r[k-i] for i in range(1, k+1)), Q(0)))/b[1][0])
    return a[0]-b[0], r


def constant(v):
    return 0, [Q(v)]+[Q(0)]*(TERMS-1)


def slope(p, axis):
    r = {}
    for e, c in p.items():
        if e[axis]:
            r[tuple(k-(i == axis) for i, k in enumerate(e))] = c*e[axis]
    return r


def at(p, args):
    """Il polinomio p, dizionario esponenti -> coefficiente, in argomenti serie."""
    total, powers = constant(0), []
    for i, a in enumerate(args):
        row = [constant(1)]
        for _ in range(max((e[i] for e in p), default=0)):
            row.append(times(row[-1], a))
        powers.append(row)
    for e, c in p.items():
        term = constant(c)
        for i, k in enumerate(e):
            term = times(term, powers[i][k])
        total = plus(total, term)
    return total


# --- Le espressioni: numeri, lettere, somme, prodotti, quozienti, funzioni ----

def value(e, env):
    kind = e[0]
    if kind == "n":
        return constant(e[1])
    if kind == "v":
        return env[e[1]]
    if kind == "+":
        r = constant(0)
        for x in e[1:]:
            r = plus(r, value(x, env))
        return r
    if kind == "*":
        r = constant(1)
        for x in e[1:]:
            r = times(r, value(x, env))
        return r
    if kind == "/":
        return over(value(e[1], env), value(e[2], env))
    if kind == "int":
        p = env[e[1]]
        whole = {(k[0]+1,): c/(k[0]+1) for k, c in p.items()}
        return plus(at(whole, [value(e[3], env)]), times(constant(-1), at(whole, [value(e[2], env)])))
    p = env[e[1]]
    if callable(p):
        return p(value(e[3], env))
    for axis, n in enumerate(e[2]):
        for _ in range(n):
            p = slope(p, axis)
    return at(p, [value(x, env) for x in e[3:]])


def number(c):
    s, c = "-" if c < 0 else "", abs(c)
    return s+(str(c.numerator) if c.denominator == 1 else rf"\frac{{{c.numerator}}}{{{c.denominator}}}")


def tex(e, tight=False):
    """La formula; tight se finisce in un prodotto."""
    kind = e[0]
    if kind == "n":
        return f"({number(e[1])})" if tight and e[1] < 0 else number(e[1])
    if kind == "v":
        return e[1]
    if kind == "+":
        s = ""
        for x in e[1:]:
            t = tex(x)
            s += t if not s or t[0] == "-" else "+"+t
        return f"({s})" if tight else s
    if kind == "*":
        s, parts = "", list(e[1:])
        if parts[0] == ("n", Q(-1)):
            s, parts = "-", parts[1:]
        elif parts[0] == ("n", Q(1)) and len(parts) > 1:
            parts = parts[1:]
        for i, x in enumerate(parts):
            # Anche un segno solo davanti a una somma vuole la parentesi.
            t = tex(x, i > 0 or x[0] == "+" and (len(parts) > 1 or s == "-"))
            if s and s[-1].isalpha() and "\\" in s and t[0].isalpha():
                t = " "+t
            s += r"\cdot "+t if s and (t[0].isdigit() or t.startswith("\\frac")) and s != "-" else t
        return f"({s})" if tight and s[0] == "-" else s
    if kind == "/":
        return rf"\frac{{{tex(e[1])}}}{{{tex(e[2])}}}"
    if kind == "int":
        return rf"\int_{{{tex(e[2])}}}^{{{tex(e[3])}}} {e[1]}(s)\,ds"
    if len(e[2]) == 1:
        n = e[2][0]
        name = e[1]+("'"*n if n < 4 else f"^{{({n})}}")
    else:
        name = "".join(rf"\partial_{{{i+1}}}"*n for i, n in enumerate(e[2]))
        name += (" " if name else "")+e[1]
    return name+"("+",".join(tex(x) for x in e[3:])+")"


def n(c):
    return "n", Q(c)


H, X, A = ("v", "h"), ("v", "x"), ("v", "a")


def scaled(c, *rest):
    return ("*", n(c))+rest if rest else n(c)


def shifted(base, r):
    """base + r h."""
    return base if not r else ("+", base, scaled(r, H))


# --- I problemi. Un problema è un dizionario: head i quantificatori, given le
# ipotesi, gap la differenza che deve essere O(h^q), sample una funzione che dà
# un ambiente casuale, shape come scrivere la conclusione. ----------------------

def random_poly(rng, arity, degree):
    p = {}
    def walk(prefix, left):
        if len(prefix) == arity:
            p[tuple(prefix)] = Q(rng.randint(-997, 997), rng.randint(1, 9))
            return
        for k in range(left+1):
            walk(prefix+[k], left-k)
    walk([], degree)
    return p


STEP = (1, [Q(1)]+[Q(0)]*(TERMS-1))


def solve(rows, rhs):
    m = [list(map(Q, r))+[Q(b)] for r, b in zip(rows, rhs)]
    size = len(rows[0])
    for i in range(size):
        p = next((k for k in range(i, len(m)) if m[k][i]), None)
        if p is None:
            return None
        m[i], m[p] = m[p], m[i]
        m[i] = [v/m[i][i] for v in m[i]]
        for k in range(len(m)):
            if k != i and m[k][i]:
                m[k] = [a-m[k][i]*b for a, b in zip(m[k], m[i])]
    return [m[i][size] for i in range(size)] if all(not r[size] for r in m[size:]) else None


def term(k, r):
    """h^k y^{(k)}(x + r h)."""
    f = ("f", "y", (k,), shifted(X, r))
    return ("*",)+(H,)*k+(f,) if k else f


def power_h(k):
    return H if k == 1 else ("v", f"h^{{{k}}}")


def linear(rng):
    """Una formula lineare nei valori e nelle derivate di una funzione."""
    while True:
        size = rng.randint(2, 5)
        spots = rng.sample([(k, Q(r, d)) for k in (0, 0, 1, 1, 2) for r in range(-3, 4) for d in (1, 1, 2)], size+1)
        if len(set(spots)) <= size:
            continue
        row = lambda s, j: Q(factorial(j), factorial(j-s[0]))*s[1]**(j-s[0]) if j >= s[0] else Q(0)
        found = solve([[row(s, j) for s in spots[1:]] for j in range(size)], [-row(spots[0], j) for j in range(size)])
        if found and any(found) and max(abs(c.denominator) for c in found) < 400:
            break
    weights = [Q(1)]+found
    if rng.random() < .3:
        weights[rng.randrange(1, size+1)] += Q(rng.choice([-1, 1]), rng.randint(1, 6))
    weights = [(c, s) for c, s in zip(weights, spots) if c]
    left = [t for t in weights if rng.random() < .5] or weights[:1]
    right = [(-c, s) for c, s in weights if (c, s) not in left]
    side = lambda l: ("+",)+tuple(scaled(c, term(*s)) for c, s in l) if l else n(0)
    def sample(rng):
        return {"y": random_poly(rng, 1, 9), "x": constant(Q(rng.randint(-9, 9), 2)), "h": STEP}
    return dict(head=r"\forall y \in C^{%s}(\mathbb{R})\ \forall x \in \mathbb{R}\ ", given="", left=side(left), right=side(right),
                sample=sample, weights=weights, need=lambda q: max(q, *(k for _, (k, _) in weights)), small="h", to="0")


def quadrature(rng):
    """Un integrale su [x, x+h] o vicino e una combinazione di valori."""
    size, lo, hi = rng.randint(1, 3), Q(rng.randint(-2, 0)), Q(rng.randint(1, 2))
    nodes = sorted(rng.sample([Q(k, d) for d in (1, 2, 3) for k in range(-3, 4) if Q(k, d).denominator == d], size))
    w = solve([[r**j for r in nodes] for j in range(size)], [(hi**(j+1)-lo**(j+1))/(j+1) for j in range(size)])
    if rng.random() < .3:
        w[rng.randrange(size)] += Q(1, rng.randint(1, 6))
    rule = ("*", H, ("+",)+tuple(scaled(c, ("f", "f", (0,), shifted(X, r))) for c, r in zip(w, nodes) if c)) if any(w) else n(0)
    def sample(rng):
        return {"f": random_poly(rng, 1, 9), "x": constant(Q(rng.randint(-9, 9), 2)), "h": STEP}
    return dict(head=r"\forall f \in C^{%s}(\mathbb{R})\ \forall x \in \mathbb{R}\ ", given="", left=("int", "f", shifted(X, lo), shifted(X, hi)), right=rule,
                sample=sample, need=lambda q: max(q-1, 0), small="h", to="0")


def solution(f, x, y):
    """La serie in h della soluzione di y' = f(t, y) che in x vale y."""
    c = [Q(y)]
    for k in range(TERMS-1):
        s = (0, c+[Q(0)]*(TERMS-len(c)))
        c.append(at(f, [(0, [x, Q(1)]+[Q(0)]*(TERMS-2)), s])[1][k]/(k+1))
    local = {(k,): v for k, v in enumerate(c)}
    return lambda t: at(local, [plus(t, constant(-x))])


def stages(rng):
    """Un metodo di Runge-Kutta esplicito: (pesi, nodi, matrice)."""
    kind = rng.randint(0, 5)
    third = Q(1, 3)
    if kind == 0:
        return [Q(1, 6), third, third, Q(1, 6)], [Q(0), Q(1, 2), Q(1, 2), Q(1)], [[], [Q(1, 2)], [Q(0), Q(1, 2)], [Q(0), Q(0), Q(1)]]
    if kind == 1:
        return [Q(1, 8), 3*Q(1, 8), 3*Q(1, 8), Q(1, 8)], [Q(0), third, 2*third, Q(1)], [[], [third], [-third, Q(1)], [Q(1), Q(-1), Q(1)]]
    if kind in (2, 3):
        while True:
            u, v = (Q(rng.randint(1, 6), rng.randint(2, 6)) for _ in range(2))
            if u != v and 3*u != 2:
                break
        b2, b3 = (3*v-2)/(6*u*(v-u)), (2-3*u)/(6*v*(v-u))
        a = v*(v-u)/(u*(2-3*u))
        return [1-b2-b3, b2, b3], [Q(0), u, v], [[], [u], [v-a, a]]
    u = Q(rng.randint(1, 6), rng.randint(1, 4))
    return [1-1/(2*u), 1/(2*u)], [Q(0), u], [[], [u]]


def runge(rng):
    b, c, a = stages(rng)
    if rng.random() < .3:
        where = rng.choice("bca")
        i = rng.randrange(1, len(b))
        bad = Q(rng.choice([-1, 1]), rng.randint(2, 5))
        if where == "b":
            b[i] += bad
        elif where == "c":
            c[i] += bad
        else:
            a[i][rng.randrange(i)] += bad
    y0 = ("f", "y", (0,), X)
    defined = len(b) > 2 or rng.random() < .3
    names = [f"k_{{{i+1}}}" for i in range(len(b))]
    def stage(i, step, use):
        inner = [scaled(w, step, use(j)) for j, w in enumerate(a[i]) if w]
        return ("f", "f", (0, 0), shifted(X, c[i]) if step == H else (X if not c[i] else ("+", X, scaled(c[i], step))), ("+", y0)+tuple(inner) if inner else y0)
    direct = [None]*len(b)
    for i in range(len(b)):
        direct[i] = stage(i, H, lambda j: direct[j])
    use = (lambda i: ("v", names[i]+"(h)")) if defined else (lambda i: direct[i])
    increment = [scaled(w, H, use(i)) for i, w in enumerate(b) if w]
    given = r"y'(t) = f(t,y(t))"
    if defined:
        t = ("v", "t")
        given += "".join(rf" \land {names[i]}(t) = {tex(stage(i, t, lambda j: ('v', names[j]+'(t)')))}" for i in range(len(b)))
    def sample(rng):
        f, x, y = random_poly(rng, 2, 5), Q(rng.randint(-3, 3)), Q(rng.randint(-3, 3))
        env = {"f": f, "x": constant(x), "h": STEP, "y": solution(f, x, y)}
        if defined:
            for i in range(len(b)):
                env[names[i]+"(h)"] = value(direct[i], env)
        return env
    many = r"\forall "+",".join(names)+r" \in \mathbb{R}^{\mathbb{R}}\ " if defined else ""
    return dict(head=r"\forall f \in C^{%s}(\mathbb{R}^{2})\ \forall y \in C^{1}(\mathbb{R})\ \forall x \in \mathbb{R}\ "+many, given=rf"(\forall t \in \mathbb{{R}}\ ({given}))",
                left=("f", "y", (0,), shifted(X, Q(1))), right=("+", y0)+tuple(increment), sample=sample, need=lambda q: max(q-1, 0), small="h", to="0")


def root(rng):
    """Un'iterazione vicino a uno zero di f."""
    d = lambda k, p=X: ("f", "f", (k,), p)
    many = rng.random() < .25
    kind = rng.randint(0, 0 if many else 3)
    c = rng.choice([Q(1), Q(1), Q(2), Q(1, 2), Q(3, 2)])
    if kind == 0:
        step, need = scaled(c, ("/", d(0), d(1))), 2
    elif kind == 1:
        step, need = ("/", scaled(2, d(0), d(1)), ("+", scaled(rng.choice([Q(2), Q(2), Q(3)]), d(1), d(1)), scaled(-1, d(0), d(2)))), 3
    elif kind == 2:
        step, need = ("+", ("/", d(0), d(1)), scaled(rng.choice([Q(1, 2), Q(1, 2), Q(1)]), ("/", ("*", d(0), d(0), d(2)), ("*", d(1), d(1), d(1))))), 3
    else:
        step, need = ("/", scaled(c, d(0), d(0)), ("+", d(0, ("+", X, scaled(c, d(0)))), scaled(-1, d(0)))), 2
    def sample(rng):
        p, a = random_poly(rng, 1, 7), Q(rng.randint(-3, 3))
        for k in (0, 1) if many else (0,):
            p[(k,)] = Q(0)
        # p è scritto in x - a: si sposta.
        moved = {}
        for (k,), v in p.items():
            for i in range(k+1):
                moved[(i,)] = moved.get((i,), Q(0))+v*Q(factorial(k), factorial(i)*factorial(k-i))*(-a)**(k-i)
        return {"f": moved, "a": constant(a), "x": (0, [a, Q(1)]+[Q(0)]*(TERMS-2)), "h": STEP}
    given = r"f(a) = 0 \land f'(a) = 0 \land f''(a) \ne 0" if many else r"f(a) = 0 \land f'(a) \ne 0"
    return dict(head=r"\forall f \in C^{%s}(\mathbb{R})\ \forall a \in \mathbb{R}\ ", given=given, left=("+", X, ("*", n(-1), step)), right=A,
                sample=sample, need=lambda q: max(q, need), small="x", to="a")


def order(p, rng, trials=6):
    """La prima potenza che non si annulla per qualche scelta delle funzioni."""
    lowest = TERMS
    for _ in range(trials):
        env = p["sample"](rng)
        try:
            low, c = strip(*plus(value(p["left"], env), times(constant(-1), value(p["right"], env))))
        except ZeroDivisionError:
            continue
        if c:
            lowest = min(lowest, low)
    return lowest


def statement(p, q, shape, spare):
    """L'enunciato che la differenza è O(h^q), in una delle sue forme."""
    small, to = p["small"], p["to"]
    unit = small if to == "0" else f"({small}-{to})"
    left, right = tex(p["left"]), tex(p["right"])
    if shape == "constants":
        body = rf"\exists C,\delta \in (0,+\infty)\ \forall h \in (0,\delta)\ (|{left}-({right})| \le Ch^{{{q}}})"
    elif shape == "limit":
        # O(h^q) con un termine in più nella classe è o(h^{q-1}).
        body = rf"\lim_{{{small} \to {to}}} \frac{{{left}-({right})}}{{{unit}^{{{q-1}}}}} = 0"
    else:
        body = rf"{left} = {right}+O({unit}^{{{q}}})\ ({small} \to {to})"
    return p["head"] % (p["need"](q)+spare)+(rf"({p['given']} \implies {body})" if p["given"] else f"({body})")


def plain(rng):
    p = rng.choice([linear, linear, quadrature, runge, runge, root])(rng)
    best = order(p, rng)
    if best >= 7 or best < 1:
        return plain(rng)
    q = max(1, best+rng.choice([0, 0, 0, 1, 1, -1]))
    shape = rng.choice(["big", "big", "limit", "constants"] if p["to"] == "0" else ["big", "big", "limit"])
    spare = rng.choice([0, 0, 1, 2])
    truth = q <= best
    twin = statement(p, best+1 if truth else best, "big", spare)
    return dict(tex=statement(p, q, shape, spare), truth=truth, twin=twin, kind="V", check=None)


def highest(rng):
    p = rng.choice([linear, quadrature, runge])(rng)
    best = order(p, rng)
    if best >= 7 or best < 1:
        return highest(rng)
    head = p["head"] % r"\infty"
    core = rf"{tex(p['left'])} = {tex(p['right'])}+O(h^{{p}})\ (h \to 0)"
    body = head+(rf"({p['given']} \implies {core})" if p["given"] else f"({core})")
    return dict(tex=rf"\max\{{p \in \mathbb{{N}} \mid {body}\}}", truth=str(best), twin=None, kind="S", check=lambda got, rng: got == str(best))


def weights(rng):
    """Chiede i pesi di una formula lineare: la risposta è un punto."""
    while True:
        p = linear(rng)
        best = order(p, rng)
        size = len(p["weights"])
        if 1 <= best <= 5 and size >= 3:
            break
    names = ["a", "b", "c"][:rng.randint(1, min(3, size-1))]
    chosen = rng.sample(range(size), len(names))
    parts = [("*", ("v", names[chosen.index(i)]), term(*s)) if i in chosen else scaled(c, term(*s)) for i, (c, s) in enumerate(p["weights"])]
    q = min(best, rng.randint(max(1, best-1), best))
    gap = ("+",)+tuple(parts)
    body = p["head"] % p["need"](q)+rf"({tex(gap)} = O(h^{{{q}}})\ (h \to 0))"
    group = "("+",".join(names)+")" if len(names) > 1 else names[0]
    space = r"\mathbb{R}"+(f"^{{{len(names)}}}" if len(names) > 1 else "")
    exact = {names[chosen.index(i)]: p["weights"][i][0] for i in chosen}
    def holds(point, rng):
        for _ in range(4):
            env = p["sample"](rng)
            env.update({k: constant(v) for k, v in point.items()})
            low, c = strip(*value(gap, env))
            if c and low < q:
                return False
        return True
    def check(got, rng):
        # Nei punti che la soddisfano l'ordine c'è, negli altri no.
        points = [dict(exact)]
        for _ in range(8):
            points.append({k: v+Q(rng.randint(-2, 2), rng.randint(1, 3)) for k, v in exact.items()})
        return all(member(got, names, z) == holds(z, rng) for z in points)
    return dict(tex=rf"\{{{group} \in {space} \mid {body}\}}", truth="set", twin=None, kind="S", check=check)


def polynomial(text, point):
    """Il valore di un polinomio scritto dal motore."""
    s = re.sub(r"\\frac\{(\d+)\}\{(\d+)\}", r"(Q(\1,\2))", text).replace(r"\cdot", "*").replace("\\", "")
    s = re.sub(r"\^\{(\d+)\}", r"**\1", s).replace(" ", "")
    names = sorted(point, key=len, reverse=True)
    tokens = re.findall(r"Q\(\d+,\d+\)|"+"|".join(names)+r"|\d+|\*\*|[-+*()]", s)
    if "".join(tokens) != s:
        raise ValueError(text)
    out, before = "", False
    for i, t in enumerate(tokens):
        atom = t[0] in "Q(" or t in point or t.isdigit()
        if before and atom:
            out += "*"
        out += f"Q({t})" if t.isdigit() and (i == 0 or tokens[i-1] != "**") else f"point['{t}']" if t in point else t
        before = t == ")" or (atom and t != "(")
    return eval(out, {"Q": Q, "point": point})


def member(got, names, point):
    if got == r"\emptyset":
        return False
    if got.startswith(r"\mathbb{R}"):
        return True
    inside = got[2:-2]
    if r"\mid" in inside:
        for part in inside.split(r"\mid")[1].split(r"\land"):
            left, right = part.split("=")
            if polynomial(left.strip(), point) != polynomial(right.strip(), point):
                return False
        return True
    values = inside.strip("()") if len(names) > 1 else inside
    return [polynomial(v, point) for v in values.split(",")] == [point[k] for k in names]


FAMILY = (r"\forall f \in C^{2}(\mathbb{R}^{2})\ \forall y \in C^{1}(\mathbb{R})\ \forall x \in \mathbb{R}\ ((\forall t \in \mathbb{R}\ (y'(t) = f(t,y(t)))) \implies "
          r"y(x+h) = y(x)+h(af(x,y(x))+bf(x+ch,y(x)+chf(x,y(x))))+O(h^{%d})\ (h \to 0))")


def family(rng):
    """La famiglia di ordine 2, con condizioni giuste, mancanti o sbagliate."""
    right = [r"a+b = 1", r"bc = \frac{1}{2}"]
    kind = rng.randint(0, 5)
    given, same, enough = list(right), True, True
    if kind == 1:
        given, same, enough = right[:1], False, False
    elif kind == 2:
        given, same = right+[f"c = {rng.randint(1, 4)}"], False
    elif kind == 3:
        given, same, enough = [right[0], rf"bc = \frac{{1}}{{{rng.randint(3, 6)}}}"], False, False
    elif kind == 4:
        given = [r"2bc-1 = 0", r"b = 1-a"]
    elif kind == 5:
        given, same, enough = [r"a+b = 1", r"b^{2}c = \frac{b}{2}"], False, False
    rng.shuffle(given)
    text, body = r" \land ".join(given), FAMILY % 3
    head = r"\forall a,b,c \in \mathbb{R}\ "
    both = rng.random() < .5
    truth = same if both else enough
    flip = r" \land ".join(right[:1] if truth else right)
    make = lambda s: rf"{head}(({body}) \iff {s})" if both else rf"{head}({s} \implies {body})"
    return dict(tex=make(text), truth=truth, twin=make(flip), kind="V", check=None)


def problem(rng):
    return rng.choice([plain]*7+[highest, weights, weights, family])(rng)


def altered(text, source=None, answer=None, route=None):
    for word, new in (("source", source), ("answer", answer)):
        if new is not None:
            text = re.sub(rf"(?m)^{word} \d+ [0-9a-f]+$", lambda _: f"{word} {len(new)} {new.encode().hex()}", text)
    return re.sub(r"(?m)^route \w+$", "route "+route, text) if route else text


def accepted(checker, path, text):
    path.write_text(text)
    return subprocess.run([checker, str(path)], text=True, capture_output=True).returncode == 0


def main():
    engine, checker, seed, count, folder = sys.argv[1:]
    work, rng = Path(folder), random.Random(int(seed))
    work.mkdir(parents=True, exist_ok=True)
    data = [problem(rng) for _ in range(int(count))]
    tex_file, proof_file, forged = work/"orders.tex", work/"orders.cert", work/"forged.cert"
    tex_file.write_text("\\begin{enumerate}\n"+"".join(f"\\item $\\displaystyle {p['tex']}$\n" for p in data)+"\\end{enumerate}\n")
    run = subprocess.run([engine, "--certificates", str(proof_file), str(tex_file)], text=True, capture_output=True)
    (work/"orders.log").write_text(run.stdout+run.stderr)
    verdict = {int(k): (v, rest) for k, v, rest in re.findall(r"^ *(\d+)\. (PROVED|FALSE|SOLVED|NOT PROVED|UNSUPPORTED)(.*)$", run.stdout, re.M)}
    if run.returncode < 0 or len(verdict) != len(data):
        raise SystemExit(f"BUG: incomplete run for seed {seed}: {len(verdict)}/{len(data)}, exit {run.returncode}")
    bugs = open_ = 0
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
        shown = "\\displaystyle "+p["tex"]
        assert shown.encode().hex() in text
        if (v == "SOLVED") != (p["kind"] == "S"):
            print(f"BUG: {v} for the kind {p['kind']} {k}: {p['tex']}")
            bugs += 1
            continue
        if v == "SOLVED":
            answer = bytes.fromhex(re.search(r"(?m)^answer \d+ ([0-9a-f]+)$", text)[1]).decode()
            if not p["check"](answer, rng):
                print(f"BUG: the answer {answer} is wrong for {k}: {p['tex']}")
                bugs += 1
            spots = [i for i, c in enumerate(answer) if c.isdigit()]
            bad = "\\{0\\}" if not spots else answer[:spots[-1]]+str(int(answer[spots[-1]]) % 9+1)+answer[spots[-1]+1:]
            size = p["tex"].count(",", 0, p["tex"].index("\\mid"))+1
            space = "\\mathbb{R}" if size == 1 else rf"\mathbb{{R}}^{{{size}}}"
            fewer = re.sub(r" \\land (?:(?!\\land).)*\\}$", r"\\}", answer)
            wrong = [altered(text, answer=s) for s in (bad, "true", "\\emptyset", space, fewer) if s != answer]
        else:
            if (v == "PROVED") != p["truth"]:
                print(f"BUG: {v} against the oracle {k}: {p['tex']}")
                bugs += 1
            kept, flipped = ("true", "false") if v == "PROVED" else ("false", "true")
            twin = "\\displaystyle "+p["twin"]
            wrong = [altered(text, answer=flipped, route=r) for r in ("proof", "fails", "holds")]
            wrong += [altered(text, source=twin, answer=kept, route=r) for r in ("proof", "fails", "holds")]
            if v == "FALSE":
                # Una smentita che non dice quali funzioni.
                wrong.append(re.sub(r"(?m)^choices 1\nat .*$", "choices 0", text))
        for w in wrong:
            tried += 1
            if accepted(checker, forged, w):
                print(f"BUG: a forged certificate passed for {k}: {p['tex']}\n{w}")
                passed += 1
    for k, (v, rest) in verdict.items():
        tally[v] = tally.get(v, 0)+1
        if v in ("NOT PROVED", "UNSUPPORTED"):
            open_ += 1
            print(f"open {k} {v} ({data[k-1]['truth']}): {data[k-1]['tex']}\n    {rest[:200]}")
    bugs += passed
    print(f"seed {seed}: {len(data)} statements, "+", ".join(f"{v} {tally[v]}" for v in sorted(tally))+
          f"; {open_} open; {tried} forged certificates, {passed} accepted; {bugs} BUG")
    return bugs > 0


if __name__ == "__main__":
    sys.exit(main())
