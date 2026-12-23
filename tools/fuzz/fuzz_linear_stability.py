#!/usr/bin/env python3
"""Fuzz della stabilità lineare (capitolo 455).

    python3 -I tools/fuzz/fuzz_linear_stability.py <programma> <checker> <seme> <quanti> <cartella>

Genera enunciati su moduli, parti reali e zeri: fattori di stabilità su semipiani e
dischi, dischi dentro dischi, polinomi con radici scelte, metodi a più passi. L'oracolo
è scritto qui e non chiama mai il programma. La verità di un enunciato viene da
- un criterio esatto della famiglia (i centri e i raggi, le radici scelte, il parametro
  del metodo);
- un punto con coordinate esatte in cui le ipotesi valgono e la tesi no;
- altrimenti non si sa: se il programma dice FALSE si ricontrolla qui il suo punto, se
  dice PROVED si cerca più a lungo un punto che lo smentisca.

Per ogni certificato prova anche quelli falsi: la risposta opposta, le altre strade,
punti a caso, e lo stesso certificato sull'enunciato gemello, di verità opposta.
Stampa BUG se un verdetto contraddice l'oracolo, se il verificatore rifiuta un
certificato del programma o ne accetta uno falso."""
import cmath
import random
import re
import subprocess
import sys
from fractions import Fraction as Q
from math import factorial, isqrt
from pathlib import Path


class Num:
    """Il numero a + b sqrt(d) + i (c + e sqrt(d))."""

    def __init__(self, a=0, c=0, b=0, e=0, d=1):
        self.v, self.d = (Q(a), Q(b), Q(c), Q(e)), d if b or e else 1

    @staticmethod
    def of(x):
        return x if isinstance(x, Num) else Num(x)

    def _with(self, o):
        assert self.d == 1 or o.d == 1 or self.d == o.d
        return max(self.d, o.d)

    def __add__(self, o):
        o = Num.of(o)
        a, b, c, e = (x+y for x, y in zip(self.v, o.v))
        return Num(a, c, b, e, self._with(o))

    __radd__ = __add__

    def __neg__(self):
        a, b, c, e = self.v
        return Num(-a, -c, -b, -e, self.d)

    def __sub__(self, o):
        return self+(-Num.of(o))

    def __rsub__(self, o):
        return Num.of(o)-self

    def __mul__(self, o):
        o = Num.of(o)
        d, (a, b, c, e), (p, q, r, s) = self._with(o), self.v, o.v
        real = lambda x, y, u, v: (x*u+d*y*v, x*v+y*u)
        (k, l), (m, n) = real(a, b, p, q), real(c, e, r, s)
        (t, u), (w, z) = real(a, b, r, s), real(c, e, p, q)
        return Num(k-m, t+w, l-n, u+z, d)

    __rmul__ = __mul__

    def bar(self):
        a, b, c, e = self.v
        return Num(a, -c, b, -e, self.d)

    def __truediv__(self, o):
        o = Num.of(o)
        size = o*o.bar()
        a, b, _, _ = size.v
        norm = a*a-size.d*b*b
        return self*o.bar()*Num(a/norm, 0, -b/norm, 0, size.d)

    def zero(self):
        return not any(self.v)

    def sign(self):
        """Il segno della parte reale."""
        a, b, _, _ = self.v
        s, t = (a > 0)-(a < 0), (b > 0)-(b < 0)
        if s*t >= 0:
            return s or t
        return s if a*a > self.d*b*b else t

    def size(self):
        """Il quadrato del modulo."""
        return self*self.bar()

    def __complex__(self):
        a, b, c, e = map(float, self.v)
        return complex(a+b*self.d**.5, c+e*self.d**.5)


I = Num(0, 1)


# --- Il testo.

def number(q):
    return str(q.numerator) if q.denominator == 1 else rf"\frac{{{q.numerator}}}{{{q.denominator}}}"


def constant(x):
    """Un numero, con le parentesi se è una somma o ha un segno."""
    a, b, c, e = Num.of(x).v
    parts = []
    for v, unit in ((a, ""), (b, rf"\sqrt{{{Num.of(x).d}}}"), (c, "i"), (e, rf"i\sqrt{{{Num.of(x).d}}}")):
        if v:
            parts.append(("-" if v < 0 else "+")+("" if abs(v) == 1 and unit else number(abs(v)))+unit)
    text = "".join(parts).lstrip("+") or "0"
    return text if len(parts) <= 1 and not text.startswith("-") else f"({text})"


def poly_text(c, x):
    """Il polinomio con coefficienti c, dal grado zero."""
    out = ""
    for k in sorted(range(len(c)), reverse=True):
        v = Num.of(c[k])
        if v.zero():
            continue
        power = "" if not k else x if k == 1 else f"{x}^{{{k}}}"
        plain = not any(v.v[1:])
        if plain:
            q = v.v[0]
            piece = ("-" if q < 0 else "+")+("" if abs(q) == 1 and k else number(abs(q)))+power
        else:
            piece = "+"+constant(v)+power
        out += piece
    return out.lstrip("+") or "0"


def value(c, z):
    r = Num(0)
    for v in reversed(c):
        r = r*z+v
    return r


def times(a, b):
    r = [Num(0)]*(len(a)+len(b)-1)
    for i, x in enumerate(a):
        for j, y in enumerate(b):
            r[i+j] = r[i+j]+Num.of(x)*y
    return r


def from_roots(roots, lead=1):
    p = [Num.of(lead)]
    for r in roots:
        p = times(p, [-Num.of(r), Num(1)])
    return p


# --- Le regioni. Una regione è (testo, prova): prova(z) dice se z le appartiene.

OPS = {r"\le": lambda s: s <= 0, "<": lambda s: s < 0, r"\ge": lambda s: s >= 0, ">": lambda s: s > 0, "=": lambda s: s == 0, r"\ne": lambda s: s != 0}


def half(x, op=r"\le", at=Q(0)):
    return rf"\operatorname{{Re}}({x}) {op} {constant(at).strip('()')}", lambda z: OPS[op]((z-at).sign())


def disc(x, center, radius, op=r"\le"):
    inside = poly_text([-Num.of(center), 1], x)
    return rf"|{inside}| {op} {number(radius)}", lambda z: OPS[op](((z-center).size()-radius*radius).sign())


def small(rng, top=4, deep=4):
    return Q(rng.randint(1, top), rng.randint(1, deep))


def signed(rng, top=4, deep=3):
    return Q(rng.randint(-top, top), rng.randint(1, deep))


TRIPLES = [(3, 4, 5), (5, 12, 13), (8, 15, 17), (7, 24, 25), (20, 21, 29), (0, 1, 1), (1, 0, 1)]


def unit_point(rng):
    a, b, c = rng.choice(TRIPLES)
    if rng.random() < .5:
        a, b = b, a
    return Num(Q(a, c)*rng.choice([1, -1]), Q(b, c)*rng.choice([1, -1]))


def points(rng, count, center=Num(0), radius=Q(1)):
    """Punti esatti: sull'asse immaginario, sul cerchio dato e vicino a tutti e due."""
    for k in range(count):
        kind = k % 5
        near = rng.choice([Q(0), Q(0), Q(1, 100), Q(1, 10), Q(1, 2)])*rng.choice([1, -1])
        far = Q(rng.randint(0, 60), rng.choice([1, 5, 10, 20]))*rng.choice([1, -1])
        if kind <= 1:
            yield Num(near, far)
        elif kind <= 3:
            yield center+unit_point(rng)*(radius*(1+near))
        else:
            yield Num(signed(rng, 12, 6), signed(rng, 12, 6))


# --- Le famiglie. Ognuna dà un problema: tex, truth (True, False o None) e fails, che
# dice se un punto smentisce l'enunciato; twin è un enunciato di verità opposta, o None.

def problem(tex, truth, fails, twin=None, letters=1, near=(Num(0), Q(1))):
    return dict(tex=tex, truth=truth, fails=fails, twin=twin, letters=letters, near=near)


def bounded(x, region, top, bottom, op, form, head=None):
    """region implica |top/bottom| op 1, scritta come quoziente o senza."""
    text, inside = region
    if form == "ratio":
        goal = rf"|\frac{{{poly_text(top, x)}}}{{{poly_text(bottom, x)}}}| {op} 1"
    else:
        goal = rf"|{poly_text(top, x)}| {op} |{poly_text(bottom, x)}|"
    def fails(z):
        d = value(bottom, z)
        if not inside(z) or form == "ratio" and d.zero():
            return False
        return not OPS[op]((value(top, z).size()-d.size()).sign())
    return (head or rf"\forall {x} \in \mathbb{{C}}\ ")+rf"({text} \implies {goal})", fails


def pade(p, q):
    n = [Q(factorial(p+q-k)*factorial(p), factorial(p+q)*factorial(k)*factorial(p-k)) for k in range(p+1)]
    d = [Q((-1)**k*factorial(p+q-k)*factorial(q), factorial(p+q)*factorial(k)*factorial(q-k)) for k in range(q+1)]
    return n, d


def stretch(c, k):
    """p(kz)."""
    return [Num.of(v)*(k**i) for i, v in enumerate(c)]


def factor(rng):
    """Un fattore di stabilità e se è A-stabile, con un criterio noto."""
    kind = rng.randint(0, 3)
    if kind == 0:
        q = rng.randint(1, 3)
        p = rng.randint(max(0, q-3), q+1)
        return pade(p, q), q-2 <= p <= q
    if kind == 1:
        t = Q(rng.randint(0, 8), rng.choice([4, 6, 8]))
        return ([Q(1), 1-t], [Q(1), -t]), t >= Q(1, 2)
    if kind == 2:
        g = Q(rng.randint(1, 8), rng.choice([4, 6, 10, 16]))
        return ([Q(1), 1-2*g, Q(1, 2)-2*g+g*g], [Q(1), -2*g, g*g]), g >= Q(1, 4)
    s = Num(1, 0, rng.choice([1, -1])*Q(1, 2), 0, 2)
    return ([Num(1), 1-2*s], [Num(1), -2*s, s*s]), True


def one_step(rng):
    """|R(z)| <= 1 per Re z <= 0. Il prodotto di fattori A-stabili lo è."""
    x = rng.choice("zws")
    (n, d), good = factor(rng)
    if rng.random() < .3:
        (n2, d2), good2 = factor(rng)
        if len(n)+len(n2) < 6 and max((Num.of(v).d for v in n2), default=1) == 1:
            k = small(rng, 3, 2)
            n, d, good = times(n, stretch(n2, k)), times(d, stretch(d2, k)), good and good2 or None
    form = rng.choice(["ratio", "ratio", "plain"])
    strict = rng.random() < .3
    region = half(x, "<" if strict else r"\le")
    op = "<" if strict else r"\le"
    if rng.random() < .15:
        # Il semipiano opposto, con il segno di z cambiato.
        region, n, d = half(x, ">" if strict else r"\ge"), stretch(n, -1), stretch(d, -1)
    tex, fails = bounded(x, region, n, d, op, form)
    twin = bounded(x, half(x), n, d, "<", form)[0] if good and not strict else None
    return problem(tex, True if good else None, fails, twin)


def step_size(rng):
    """L'equazione di prova con il passo: h lambda è un numero qualunque."""
    t = Q(rng.randint(0, 6), 6)
    strict = rng.random() < .5
    top, bottom = [Num(1), Num(1-t)], [Num(1), Num(-t)]
    write = lambda c: poly_text(c, r"h\lambda ").replace(r"\lambda +", r"\lambda+").replace(r"\lambda -", r"\lambda-").replace(r"\lambda }", r"\lambda}").rstrip()
    ops = ("<", "<") if strict else (r"\le", r"\le")
    tex = rf"\forall h \in \mathbb{{R}}_{{>0}}\ \forall \lambda \in \mathbb{{C}}\ (\operatorname{{Re}}(\lambda) {ops[0]} 0 \implies |\frac{{{write(top)}}}{{{write(bottom)}}}| {ops[1]} 1)"
    fails = bounded("z", half("z", ops[0]), top, bottom, ops[1], "ratio")[1]
    return problem(tex, t >= Q(1, 2), fails)


def discs(rng):
    """Un disco dentro un altro: |c-c'| <= r'-r."""
    x = rng.choice("zwu")
    axis = rng.random() < .5
    spot = lambda: Num(signed(rng), 0 if axis else signed(rng))
    c, k, r = spot(), spot(), small(rng)
    gap = (c-k).size().v[0]
    root = Q(isqrt(gap.numerator*gap.denominator), gap.denominator)
    exact = root*root == gap
    R = r+root+(0 if exact and rng.random() < .5 else rng.choice([-1, 1, 1])*small(rng, 1, 6))
    if R <= 0:
        R = r+root+1
    a, b = rng.choice([(r"\le", r"\le"), ("<", "<"), ("<", r"\le"), (r"\le", "<")])
    room = R-r
    truth = room > 0 and (gap < room*room if (a, b) == (r"\le", "<") else gap <= room*room)
    if room == 0:
        truth = gap == 0 and (a, b) != (r"\le", "<")
    inner, outer = disc(x, c, r, a), disc(x, k, R, b)
    tex = rf"\forall {x} \in \mathbb{{C}}\ ({inner[0]} \implies {outer[0]})"
    return problem(tex, truth, lambda z: inner[1](z) and not outer[1](z), near=(c, r))


def disc_half(rng):
    """Un disco in un semipiano, o la stabilità di Eulero."""
    x = rng.choice("zwu")
    c, r = Num(signed(rng), signed(rng)), small(rng)
    edge = c.v[0]+r+rng.choice([Q(0), Q(0), Q(1, 7), Q(-1, 7)])
    a, b = rng.choice([(r"\le", r"\le"), ("<", "<"), (r"\le", "<")])
    slack = edge-c.v[0]-r
    truth = slack > 0 or slack == 0 and (a, b) != (r"\le", "<")
    inner, outer = disc(x, c, r, a), half(x, b, edge)
    tex = rf"\forall {x} \in \mathbb{{C}}\ ({inner[0]} \implies {outer[0]})"
    return problem(tex, truth, lambda z: inner[1](z) and not outer[1](z), near=(c, r))


def mirror(rng):
    """|z-p| <= |z-q| se e solo se 2 Re(z conj(q-p)) <= |q|^2-|p|^2."""
    x = rng.choice("zwu")
    p, q = Num(signed(rng), signed(rng)), Num(signed(rng), signed(rng))
    if (p-q).zero():
        q = q+1
    d, level = (q-p).bar(), ((q*q.bar()-p*p.bar())/2).v[0]
    if rng.random() < .4:
        level += rng.choice([-1, 1])*Q(1, 5)
    truth = level*2 == (q*q.bar()-p*p.bar()).v[0]
    left = lambda z: ((z-p).size()-(z-q).size()).sign() <= 0
    right = lambda z: (d*z-level).sign() <= 0
    tex = rf"\forall {x} \in \mathbb{{C}}\ (|{poly_text([-p, 1], x)}| \le |{poly_text([-q, 1], x)}| \iff \operatorname{{Re}}({poly_text([0, d], x)}) \le {constant(level).strip('()')})"
    return problem(tex, truth, lambda z: left(z) != right(z), near=(p, Q(1)))


def zeros(rng):
    """Le radici scelte di un polinomio stanno o no nella regione."""
    x = rng.choice("zws")
    where = rng.choice(["disc", "half"])
    roots = []
    while len(roots) < rng.randint(2, 5):
        r = unit_point(rng) if where == "disc" else Num(0, signed(rng))
        r = r*rng.choice([Q(1, 2), Q(2, 3), Q(1), Q(1), Q(3, 4), Q(6, 5)]) if where == "disc" else r-rng.choice([Q(0), Q(1), Q(1, 2), Q(2), Q(-1, 3)])
        roots += [r] if not r.v[2] else [r, r.bar()]
    if rng.random() < .15:
        roots = roots[:-1]       # Anche coefficienti complessi.
    op = rng.choice([r"\le", r"\le", "<", "=", r"\ne"])
    goal = disc(x, 0, Q(1), op) if where == "disc" else half(x, op)
    p = from_roots(roots, rng.choice([1, 1, 2, 6]))
    truth = all(goal[1](r) for r in roots)
    tex = rf"\forall {x} \in \mathbb{{C}}\ ({poly_text(p, x)} = 0 \implies {goal[0]})"
    if rng.random() < .3 and op != "=":
        # La stessa cosa detta con un polinomio che non si annulla fuori.
        other = {r"\le": ">", "<": r"\ge", r"\ne": "="}[op]
        out = disc(x, 0, Q(1), other) if where == "disc" else half(x, other)
        tex = rf"\forall {x} \in \mathbb{{C}}\ ({out[0]} \implies {poly_text(p, x)} \ne 0)"
    sure = [r for r in roots if not goal[1](r)]
    def fails(z):
        return value(p, z).zero() and not goal[1](z)
    return dict(problem(tex, truth, fails), known=sure, roots=roots)


def several_steps(rng):
    """rho(w) = z sigma(w): A-stabile se |w| > 1 dà Re z > 0."""
    kind = rng.randint(0, 3)
    if kind == 0:
        t = Q(rng.randint(0, 8), 8)
        rho, sigma, truth = [-1, 1], [1-t, t], t >= Q(1, 2)
    elif kind == 1:
        rho, sigma, truth = [Q(1, 2), -2, Q(3, 2)], [0, 0, 1], True
    elif kind == 2:
        # Il grado massimo di sigma dà la parte implicita: tutti i metodi di ordine 2.
        a, t = Q(rng.randint(0, 3), 4), Q(rng.randint(0, 6), 4)
        rho = [a, -(1+a), 1]
        sigma = [t-(1+a)/2, (3-a)/2-2*t, t]
        truth = None
    else:
        rho, sigma, truth = [signed(rng), signed(rng), Q(1)], [signed(rng), signed(rng), Q(1)], None
    pair = rng.choice([("<", "<"), (r"\le", r"\le"), (r"\le", r"\le")])
    right = poly_text(sigma, "w")
    right = f"z({right})" if "+" in right or "-" in right else f"z{right}" if right[0] == "w" else f"z({right})"
    tex = rf"\forall z, w \in \mathbb{{C}}\ ({poly_text(rho, 'w')} = {right} \land \operatorname{{Re}}(z) {pair[0]} 0 \implies |w| {pair[1]} 1)"
    def fails(w):
        d, n = value(sigma, w), value(rho, w)
        if d.zero():
            return False
        return OPS[pair[0]]((n/d).sign()) and not OPS[pair[1]]((w.size()-1).sign())
    return problem(tex, truth, fails, letters=2)


def wide(rng):
    """Un polinomio qualunque in una regione qualunque."""
    x = rng.choice("zws")
    exact = rng.random() < .5
    top = [Q(1)]+[Q(1, factorial(k)) if exact else signed(rng, 2) for k in range(1, rng.randint(2, 5))]
    bottom = [Q(1)] if exact or rng.random() < .3 else [Q(1), signed(rng, 2), Q(rng.randint(0, 2), 4)]
    center, radius = Num(-small(rng, 2, 2)), small(rng, 2, 4)
    parts = [disc(x, center, radius), half(x)]
    region = parts[0] if rng.random() < .5 else (" \\land ".join(p[0] for p in parts), lambda z: all(p[1](z) for p in parts))
    tex, fails = bounded(x, region, top, bottom, r"\le", "ratio" if len(bottom) > 1 else "plain")
    return problem(tex, None, fails, near=(center, radius))


def real_axis(rng):
    """Il fattore lungo l'asse immaginario, con una lettera reale."""
    p, c = rng.randint(2, 4), Q(rng.randint(1, 15), 5)
    coefficient = [Num(Q(1, factorial(k)))*[Num(1), I, Num(-1), -I][k % 4] for k in range(p+1)]
    fails = lambda z: not z.v[2] and z.v[0]**2 <= c*c and (value(coefficient, z).size()-1).sign() > 0
    tex = rf"\forall y \in \mathbb{{R}}\ (|y| \le {number(c)} \implies |{poly_text(coefficient, 'y')}| \le 1)"
    # |1+iy-y^2/2| > 1 sempre; per p = 3 il limite è sqrt 3, per p = 4 è 2 sqrt 2.
    truth = {2: False, 3: c*c <= 3, 4: c*c <= 8}[p]
    return dict(problem(tex, truth, fails), known=[Num(c)] if not truth else [])


FAMILIES = [one_step, one_step, one_step, step_size, discs, disc_half, mirror, zeros, zeros, several_steps, several_steps, wide, wide, real_axis]


def broken(p, rng, count):
    """Un punto esatto che smentisce l'enunciato, o None."""
    for z in p.get("known", []):
        if p["fails"](z):
            return z
    for z in points(rng, count, *p["near"]):
        if p["fails"](z):
            return z
    return None


def make(rng):
    p = rng.choice(FAMILIES)(rng)
    found = broken(p, rng, 200)
    if found is not None and p["truth"]:
        raise SystemExit(f"BUG in the script: {complex(found)} breaks a statement meant to be true: {p['tex']}")
    if found is not None:
        p["truth"] = False
    return p


def altered(text, source=None, answer=None, tail=None):
    for word, new in (("source", source), ("answer", answer)):
        if new is not None:
            text = re.sub(rf"(?m)^{word} \d+ [0-9a-f]+$", lambda _: f"{word} {len(new)} {new.encode().hex()}", text)
    return re.sub(r"(?s)^route .*\Z", lambda _: tail+"end\n", text, flags=re.M | re.S) if tail else text


def accepted(checker, path, text):
    path.write_text(text)
    return subprocess.run([checker, str(path)], text=True, capture_output=True).returncode == 0


def certified_point(text, d):
    """I numeri scritti in un certificato con la strada point."""
    lines = re.search(r"(?ms)^route point\n(.*?)^end$", text)
    out = []
    for line in lines[1].splitlines() if lines else []:
        v = line.split()
        a, b, c, e = (Q(int(n), int(m)) for n, m in zip(v[::2], v[1::2]))
        out.append(Num(a, c, b, e, d))
    return out


def main():
    engine, checker, seed, count, folder = sys.argv[1:]
    work, rng = Path(folder), random.Random(int(seed))
    work.mkdir(parents=True, exist_ok=True)
    data = [make(rng) for _ in range(int(count))]
    tex_file, proof_file, forged = work/"stability.tex", work/"stability.cert", work/"forged.cert"
    tex_file.write_text("\\begin{enumerate}\n"+"".join(f"\\item $\\displaystyle {p['tex']}$\n" for p in data)+"\\end{enumerate}\n")
    run = subprocess.run([engine, "--certificates", str(proof_file), str(tex_file)], text=True, capture_output=True)
    (work/"stability.log").write_text(run.stdout+run.stderr)
    verdict = {int(k): (v, rest) for k, v, rest in re.findall(r"^ *(\d+)\. (PROVED|FALSE|SOLVED|NOT PROVED|UNSUPPORTED)(.*)$", run.stdout, re.M)}
    if run.returncode < 0 or len(verdict) != len(data):
        raise SystemExit(f"BUG: incomplete run for seed {seed}: {len(verdict)}/{len(data)}, exit {run.returncode}")
    bugs = 0
    if "did not pass the independent check" in run.stdout+run.stderr:
        print(f"BUG: the checker rejected a certificate of the engine for seed {seed}")
        bugs += 1
    texts = {}
    for text in re.findall(r"^certificate .*?\nend\n", proof_file.read_text(), re.S | re.M):
        m = re.search(r"(?m)^source \d+ ([0-9a-f]+)$", text)
        if m:
            texts[bytes.fromhex(m[1]).decode().replace("\\displaystyle ", "")] = text
    tally, tried, passed, bare, unknown = {}, 0, 0, 0, 0
    for k, (v, rest) in sorted(verdict.items()):
        p = data[k-1]
        tally[v] = tally.get(v, 0)+1
        if v in ("NOT PROVED", "UNSUPPORTED"):
            print(f"open {k} {v} ({p['truth']}): {p['tex']}\n    {rest[:160]}")
            continue
        text = texts.get(p["tex"], "")
        mine = "certificate linear-stability" in text
        if p["truth"] is None and v == "FALSE" and mine:
            point = certified_point(text, 2 if r"\sqrt{2}" in p["tex"] else 1)
            if not point or not p["fails"](point[-1]):
                print(f"BUG: the point of the engine does not refute {k}: {p['tex']}")
                bugs += 1
        elif p["truth"] is None:
            unknown += 1
            if v == "FALSE" or broken(p, rng, 4000) is not None:
                print(f"BUG: {v} against the oracle {k}: {p['tex']}")
                bugs += 1
        elif v == "SOLVED" or (v == "PROVED") != p["truth"]:
            print(f"BUG: {v} against the oracle {k}: {p['tex']}")
            bugs += 1
        if not mine:
            bare += 1       # Un altro capitolo ha deciso, con un'altra lingua di certificato.
            continue
        letters = p["letters"]
        tail = re.search(r"(?ms)^route .*?(?=^end$)", text)[0]
        pair = lambda x: f"{x.numerator} {x.denominator}"
        random_points = ["route point\n"+"".join(f"{pair(signed(rng))} 0 1 {pair(signed(rng))} 0 1\n" for _ in range(letters)) for _ in range(3)]
        if v == "PROVED":
            wrong = [altered(text, answer="false", tail=t) for t in ["route zeros\n", "route region\n"]+random_points]
        else:
            wrong = [altered(text, answer="true"), altered(text, answer="true", tail="route region\n")]
            if tail.startswith("route point"):
                wrong.append(altered(text, tail="route region\n"))
        if p["twin"]:
            # Il gemello di un enunciato vero è falso.
            wrong.append(altered(text, source="\\displaystyle "+p["twin"]))
        for w in wrong:
            tried += 1
            if accepted(checker, forged, w):
                print(f"BUG: a forged certificate passed for {k}: {p['tex']}\n{w}")
                passed += 1
    bugs += passed
    print(f"seed {seed}: {len(data)} statements, "+", ".join(f"{v} {tally[v]}" for v in sorted(tally))+
          f"; {bare} without a certificate of this chapter, {unknown} proved with an unknown truth and searched again; {tried} forged certificates, {passed} accepted; {bugs} BUG")
    return bugs > 0


if __name__ == "__main__":
    sys.exit(main())
