#!/usr/bin/env python3
"""Fuzz delle stime per induzione (capitolo 454).

    python3 -I tools/fuzz/fuzz_recursive_bounds.py <programma> <checker> <seme> <quanti> <cartella>

Genera enunciati su successioni che soddisfano una ricorrenza (errori di un metodo,
prodotti di fattori vicini a 1, progressioni, iterazioni che convergono) con una
stima giusta o ritoccata. L'oracolo è scritto qui e non chiama mai il programma:

- un enunciato è vero solo se nasce da una stima che ha una dimostrazione breve,
  ricordata accanto alla famiglia;
- è falso solo se una simulazione con numeri razionali esatti trova lettere e
  termini che soddisfano le ipotesi e non la tesi (l'esponenziale è racchiuso tra
  due razionali, e conta solo una differenza più grande dell'incertezza);
- altrimenti la sua verità non si sa, e si controlla solo che il programma non dica
  una cosa contraria a una delle due.

Per ogni certificato prova anche quelli falsi: la risposta opposta, e lo stesso
certificato sull'enunciato gemello, che ha la verità opposta.
Stampa BUG se un verdetto contraddice l'oracolo, se il verificatore rifiuta un
certificato del programma o ne accetta uno falso."""
import random
import re
import subprocess
import sys
from fractions import Fraction as Q
from pathlib import Path

LAST = 14        # Ultimo indice simulato.
FINE = Q(1, 10**30)


# --- I numeri. Un valore è una coppia (basso, alto) di razionali: è un punto finché
# non compare un esponenziale.

def exp_point(x):
    """Due razionali che racchiudono e^x."""
    halves = 0
    while abs(x) > Q(1, 2):
        x, halves = x/2, halves+1
    total = term = Q(1)
    for k in range(1, 40):
        term = term*x/k
        total += term
        total, term = (Q(round(v*10**60), 10**60) for v in (total, term))
    low, high = total-Q(1, 10**50), total+Q(1, 10**50)
    for _ in range(halves):
        low, high = low*low, high*high
        low, high = Q(int(low*10**70), 10**70), Q(int(high*10**70)+1, 10**70)
    return low, high


def add(a, b):
    return a[0]+b[0], a[1]+b[1]


def mul(a, b):
    v = [x*y for x in a for y in b]
    return min(v), max(v)


class Term:
    """Un'espressione: il testo, quanto lega (0 somma, 1 prodotto, 2 atomo) e il
    valore, una funzione dell'ambiente (lettere, successioni, indice)."""

    def __init__(self, text, level, value):
        self.text, self.level, self.value = text, level, value

    def inside(self, level):
        return self.text if self.level >= level else f"({self.text})"

    def __add__(self, other):
        other = wrap(other)
        t = other.text if other.text.startswith("-") else "+"+other.text
        return Term(self.text+t, 0, lambda env: add(self.value(env), other.value(env)))

    def __radd__(self, other):
        return wrap(other)+self

    def __rsub__(self, other):
        return wrap(other)-self

    def __sub__(self, other):
        other = wrap(other)
        return Term(self.text+"-"+other.inside(1), 0, lambda env: add(self.value(env), mul((Q(-1), Q(-1)), other.value(env))))

    def __mul__(self, other):
        other = wrap(other)
        if self.text == "1":
            return other
        right = other.inside(1)
        a = self.inside(1)
        glue = r"\cdot " if right[0].isdigit() or right.startswith(r"\frac{") and a[-1].isdigit() else " " if a[-1].isalpha() and "\\" in a[-8:] else ""
        return Term(a+glue+right, 1, lambda env: mul(self.value(env), other.value(env)))

    def __rmul__(self, other):
        return wrap(other)*self

    def __truediv__(self, other):
        other = wrap(other)
        def value(env):
            low, high = other.value(env)
            if low <= 0 <= high:
                raise ZeroDivisionError
            return mul(self.value(env), (1/high, 1/low))
        return Term(rf"\frac{{{self.text}}}{{{other.text}}}", 2, value)

    def __pow__(self, other):
        """Potenza con esponente naturale."""
        other = wrap(other)
        base = self.text if self.level == 2 and re.fullmatch(r"[A-Za-z]|\d+", self.text) else f"({self.text})"
        def value(env):
            k, x = other.value(env)[0], self.value(env)
            assert k == int(k)
            if k < 0:
                x, k = (1/x[1], 1/x[0]), -k
            out = (Q(1), Q(1))
            for _ in range(int(k)):
                out = mul(out, x)
            return out
        return Term(f"{base}^{{{other.text}}}", 2, value)


def wrap(v):
    if isinstance(v, Term):
        return v
    v = Q(v)
    text = str(abs(v.numerator)) if v.denominator == 1 else rf"\frac{{{abs(v.numerator)}}}{{{v.denominator}}}"
    return Term(("-" if v < 0 else "")+text, 2 if v >= 0 else 0, lambda env: (v, v))


def letter(name):
    return Term(name, 2, lambda env: (env[name],)*2)


def at(name, index):
    """Il termine di una successione."""
    return Term(f"{name}_{{{index.text}}}", 2, lambda env: (env[name][int(index.value(env)[0])],)*2)


def size(t):
    def value(env):
        low, high = t.value(env)
        return (Q(0) if low <= 0 <= high else min(abs(low), abs(high))), max(abs(low), abs(high))
    return Term(f"|{t.text}|", 2, value)


def exp(t):
    def value(env):
        low, high = t.value(env)
        return exp_point(low)[0], exp_point(high)[1]
    return Term(f"e^{{{t.text}}}", 2, value)


def series(kind, body, index, name="k"):
    """La somma o il prodotto di body per name da 0 a index-1."""
    top = (index-1).text
    def value(env):
        out = (Q(0),)*2 if kind == "sum" else (Q(1),)*2
        for k in range(int(index.value(env)[0])):
            out = (add if kind == "sum" else mul)(out, body.value({**env, name: Q(k)}))
        return out
    # Il lettore prende tutto il prodotto a destra del simbolo. Le parentesi
    # separano i fattori esterni, anche quando il prodotto indicizzato è vuoto.
    return Term(rf"\{kind}_{{{name}=0}}^{{{top}}} {body.inside(1)}", 0, value)


N = letter("n")

# --- I problemi. Una famiglia dà un dizionario:
#   head       i quantificatori;
#   given      le ipotesi già scritte;
#   op, left, right   la tesi giusta;
#   wrong      altri secondi membri (o altre tesi) probabilmente falsi;
#   sample     una funzione che dà lettere e successioni che soddisfano le ipotesi;
#   guard      una condizione sull'indice davanti alla tesi, o None.


def small(rng, top=4, deep=4):
    return Q(rng.randint(1, top), rng.randint(1, deep))


def signed(rng, top=4):
    return Q(rng.randint(-top, top), rng.randint(1, 3))


def run(step, first, slack, rng):
    """I termini della successione: step dà il massimo permesso al passo k."""
    out = [first]
    for k in range(LAST+2):
        bound = step(k, out)
        out.append(bound-(Q(rng.randint(0, 3), 2) if slack else 0))
    return out


def names(rng, *kinds):
    """Nomi diversi per successioni ('s') e lettere ('r')."""
    pools = {"s": list("abdgpuvwz"), "r": list("ABCDHKLMPRTUV")}
    for p in pools.values():
        rng.shuffle(p)
    return [pools[k].pop() for k in kinds]


def linear(rng):
    """e_{n+1} <= A e_n + B, con A > 1: per induzione e_n <= A^n e_0 + B (A^n-1)/(A-1)."""
    s, a, b = names(rng, "s", "r", "r")
    A, B, e, e0, e1 = letter(a), letter(b), at(s, N), at(s, wrap(0)), at(s, N+1)
    bars = rng.random() < .4
    if bars:
        e, e0, e1 = size(e), size(e0), size(e1)
    op = r"\le"
    right = A**N*e0+B*((A**N-1)/(A-1))
    if rng.random() < .4:
        right = A**N*(e0+B/(A-1))-B/(A-1)
    def sample(rng):
        x, y, slack = 1+small(rng, 3, 3), small(rng, 3, 3), rng.random() < .4
        seq = run(lambda k, o: x*(abs(o[-1]) if bars else o[-1])+y, signed(rng), slack and not bars, rng)
        return {a: x, b: y, s: seq}
    return dict(head=rf"\forall {s} \in \mathbb{{R}}^{{\mathbb{{N}}_{{0}}}}\ \forall {a}, {b} \in \mathbb{{R}}_{{>0}}\ ",
                given=[f"{a} > 1", rf"(\forall n \in \mathbb{{N}}_{{0}}\ ({e1.text} \le {(A*e+B).text}))"], op=op, left=e, right=right,
                wrong=[A**N*e0+B*((A**N-1)/A), A**N*e0, e0+B*((A**N-1)/(A-1)), A**N*e0+B*(A**N-1)], sample=sample, guard=None)


def method(rng):
    """L'errore di un metodo a un passo: |e_{n+1}| <= (1+hK)|e_n|+T, con
    (1+hK)^n <= e^{nhK}."""
    s, k, t = names(rng, "s", "r", "r")
    h, K, T = letter("h"), letter(k), letter(t)
    p, c = rng.randint(1, 3), small(rng, 3, 4)
    local = c*(T*h**wrap(p+1))
    gain = c*(T*h**wrap(p) if p > 1 else T*h)
    e, e0, e1 = (size(at(s, i)) for i in (N, wrap(0), N+1))
    zero = rng.random() < .6
    grow = exp(N*h*K)
    if rng.random() < .3:
        grow = (1+h*K)**N
    right = gain/K*(grow-1)
    if not zero:
        right = grow*e0+right
    def sample(rng):
        x, y, z = small(rng, 3, 4), small(rng, 3, 3), small(rng, 5, 3)
        local_value = local.value({"h": x, t: z})[0]
        seq = run(lambda i, o: (1+x*y)*abs(o[-1])+local_value, Q(0) if zero else signed(rng), False, rng)
        return {"h": x, k: y, t: z, s: [v*rng.choice([1, 1, 1, -1]) for v in seq]}
    given = ([f"{s}_{{0}} = 0"] if zero else [])+[rf"(\forall n \in \mathbb{{N}}_{{0}}\ ({e1.text} \le (1+h{k}){e.text}+{local.text}))"]
    base = [] if zero else [e0]
    plus = lambda v: grow*e0+v if not zero else v
    return dict(head=rf"\forall {s} \in \mathbb{{R}}^{{\mathbb{{N}}_{{0}}}}\ \forall h, {k}, {t} \in \mathbb{{R}}_{{>0}}\ ", given=given, op=r"\le", left=e, right=right,
                wrong=[plus(wrap(Q(1, 2))*(gain/K)*(grow-1)), plus(gain*(grow-1)), plus(N*local)]+[v+gain/K*(grow-1) for v in base], sample=sample, guard=None)


def numbers(rng):
    """e_{n+1} op a e_n + b con numeri: il punto fisso x = b/(1-a) dà
    e_n - x op a^n (e_0 - x)."""
    s, = names(rng, "s")
    a, b = rng.choice([Q(2), Q(3), Q(1, 2), Q(1, 3), Q(3, 2), Q(2, 3), Q(5)]), Q(rng.randint(-3, 5))
    first, op = Q(rng.randint(-2, 4)), rng.choice([r"\le", r"\le", r"\ge", "="])
    x = b/(1-a)
    e = at(s, N)
    step = a*e+b if b else a*e
    right = (first-x)*wrap(a)**N+x if first != x else wrap(x)
    def sample(rng):
        slack = Q(rng.randint(0, 2), 2)*(0 if op == "=" else 1 if op == r"\le" else -1)
        return {s: run(lambda k, o: a*o[-1]+b-slack*rng.randint(0, 1), first-(slack if rng.random() < .3 else 0), False, rng)}
    other = [(first-x)*wrap(a)**N+x+rng.choice([-1, 1])*small(rng, 1, 4), (first-x)*wrap(a)**(N+1)+x, wrap(first)+N*wrap(b)]
    return dict(head=rf"\forall {s} \in \mathbb{{R}}^{{\mathbb{{N}}_{{0}}}}\ ", given=[f"{s}_{{0}} {op} {wrap(first).text}", rf"(\forall n \in \mathbb{{N}}_{{0}}\ ({s}_{{n+1}} {op} {step.text}))"],
                op=op, left=e, right=right, wrong=other, sample=sample, guard=None)


def variable(rng):
    """e_{n+1} <= (1+a_n) e_n + t_n con a_n, t_n >= 0: e_n <= prodotto (1+a_k) per
    (|e_0| + somma t_k), e il prodotto è al più l'esponenziale della somma."""
    s, a, t, k = names(rng, "s", "s", "s", "r")
    K = letter(k)
    e, e0 = size(at(s, N)), size(at(s, wrap(0)))
    j = letter("k")
    many = rng.random() < .7
    total = series("sum", at(t, j), N)
    grow = exp(K*series("sum", at(a, j), N)) if rng.random() < .7 else series("prod", 1+K*at(a, j), N)
    right = grow*(e0+total) if many else grow*e0
    def sample(rng):
        x, y, z = small(rng, 3, 3), [Q(rng.randint(0, 3), 4) for _ in range(LAST+3)], [Q(rng.randint(0, 3), 2) if many else Q(0) for _ in range(LAST+3)]
        seq = run(lambda i, o: (1+x*y[i])*abs(o[-1])+z[i], signed(rng), False, rng)
        return {k: x, a: y, t: z, s: seq}
    given = [rf"(\forall n \in \mathbb{{N}}_{{0}}\ (|{s}_{{n+1}}| \le (1+{k}{a}_{{n}})|{s}_{{n}}|{f'+{t}_{{n}}' if many else ''}))", rf"(\forall n \in \mathbb{{N}}_{{0}}\ (0 \le {a}_{{n}}))"]
    if many:
        given.append(rf"(\forall n \in \mathbb{{N}}_{{0}}\ (0 \le {t}_{{n}}))")
    rng.shuffle(given)
    seqs = ", ".join([s, a]+([t] if many else []))
    return dict(head=rf"\forall {seqs} \in \mathbb{{R}}^{{\mathbb{{N}}_{{0}}}}\ \forall {k} \in \mathbb{{R}}_{{>0}}\ ", given=given, op=r"\le", left=e, right=right,
                wrong=[grow*e0+total, grow*total, e0+total, (1+N*K)*e0+total] if many else [e0, (1+N*K)*e0, grow*e0-grow+1], sample=sample, guard=None)


def product(rng):
    """Prodotti di 1+d_k con |d_k| <= u, o 0 <= d_k <= 1."""
    d, = names(rng, "s")
    u, j = letter("u"), letter("k")
    prod = series("prod", 1+at(d, j), N)
    fall = series("prod", 1-at(d, j), N)
    total = series("sum", at(d, j), N)
    kind = rng.randint(0, 4)
    head = rf"\forall {d} \in \mathbb{{R}}^{{\mathbb{{N}}_{{0}}}}\ "
    if kind <= 1:
        def sample(rng):
            x = small(rng, 1, 9)
            return {"u": x, d: [x*rng.choice([-1, 1, 1, Q(1, 2)]) for _ in range(LAST+3)]}
        both = [rf"(\forall k \in \mathbb{{N}}_{{0}}\ (|{d}_{{k}}| \le u))"]
        if kind == 0:
            power = (1+u)**N
            return dict(head=head+r"\forall u \in \mathbb{R}_{>0}\ ", given=both, op=r"\le", left=size(prod-1), right=power-1,
                        wrong=[N*u, power-1-u, exp(u)-1], sample=sample, guard=None)
        return dict(head=head+r"\forall u \in \mathbb{R}_{>0}\ ", given=both, op=r"\le", left=size(prod-1), right=(N*u)/(1-N*u),
                    wrong=[N*u, u/(1-N*u), (N*u)/(1+N*u)], sample=sample, guard=("nu < 1", lambda env: env["n"]*env["u"] < 1))
    def sample(rng):
        return {d: [Q(rng.randint(0, 4), 4) for _ in range(LAST+3)]}
    if kind == 2:
        return dict(head=head, given=[rf"(\forall k \in \mathbb{{N}}_{{0}}\ (0 \le {d}_{{k}}))"], op=r"\le", left=prod, right=exp(total), wrong=[1+total, exp(total)-total], sample=sample, guard=None)
    if kind == 3:
        return dict(head=head, given=[rf"(\forall k \in \mathbb{{N}}_{{0}}\ (0 \le {d}_{{k}}))"], op=r"\ge", left=prod, right=1+total, wrong=[exp(total), 1+2*total], sample=sample, guard=None)
    return dict(head=head, given=[rf"(\forall k \in \mathbb{{N}}_{{0}}\ (0 \le {d}_{{k}} \le 1))"], op=r"\ge", left=fall, right=1-total, wrong=[1-Q(1, 2)*total, wrap(1)/(1+total)], sample=sample, guard=None)


def power(rng):
    """Bernoulli, l'esponenziale e le somme geometriche."""
    x = letter("x")
    base = 1+x
    kind = rng.randint(0, 3)
    if kind == 0:
        c = rng.choice([1, 1, 2])
        return dict(head=r"\forall n \in \mathbb{N}_{0}\ \forall x \in \mathbb{R}\ ", given=[r"x \ge -1"], op=r"\ge", left=base**N, right=1+N*x,
                    wrong=[1+(c+1)*(N*x), 1+N*x+x*x], sample=lambda rng: {"x": Q(rng.randint(-4, 8), 4)}, guard=None)
    if kind == 1:
        return dict(head=r"\forall n \in \mathbb{N}_{0}\ \forall x \in \mathbb{R}\ ", given=[r"x \ge -1"], op=r"\le", left=base**N, right=exp(N*x),
                    wrong=[1+N*x, exp(N*x)-x*x], sample=lambda rng: {"x": Q(rng.randint(-4, 8), 4)}, guard=None)
    a, = names(rng, "r")
    A, k = letter(a), letter("k")
    total = series("sum", A**k, N)
    if kind == 2:
        return dict(head=rf"\forall n \in \mathbb{{N}}_{{0}}\ \forall {a} \in \mathbb{{R}}\ ", given=[f"{a} > 1"], op="=", left=total, right=(A**N-1)/(A-1),
                    wrong=[(A**(N+1)-1)/(A-1), (A**N-1)/A], sample=lambda rng: {a: 1+small(rng)}, guard=None)
    return dict(head=rf"\forall n \in \mathbb{{N}}_{{0}}\ \forall {a} \in \mathbb{{R}}\ ", given=[f"0 < {a} < 1"], op=r"\le", left=total, right=wrap(1)/(1-A),
                wrong=[wrap(1)/A, 1+A], sample=lambda rng: {a: Q(rng.randint(1, 7), 8)}, guard=None)


def second(rng):
    """e_{n+2} <= p e_{n+1} + q e_n con p, q >= 0: se r^2 >= p r + q e le prime due
    sono al più M r^n, lo sono tutte."""
    s, m = names(rng, "s", "r")
    p, q, r = rng.choice([(1, 1, 2), (Q(1, 2), Q(1, 2), 1), (Q(1, 3), Q(2, 3), 1), (1, 2, 2), (2, 3, 3), (Q(1, 4), Q(1, 4), 1), (3, 4, 4)])
    M, e = letter(m), at(s, N)
    p, q, r = Q(p), Q(q), Q(r)
    bound = M if r == 1 else M*wrap(r)**N
    step = p*at(s, N+1)+q*e
    def sample(rng):
        x = small(rng)
        first, then = x-Q(rng.randint(0, 3), 2)*rng.randint(0, 1), x*r-Q(rng.randint(0, 3), 2)*rng.randint(0, 1)
        out = [first, then]
        for _ in range(LAST+1):
            out.append(p*out[-1]+q*out[-2])
        return {m: x, s: out}
    return dict(head=rf"\forall {s} \in \mathbb{{R}}^{{\mathbb{{N}}_{{0}}}}\ \forall {m} \in \mathbb{{R}}_{{>0}}\ ",
                given=[rf"{s}_{{0}} \le {m}", rf"{s}_{{1}} \le {(M if r == 1 else wrap(r)*M).text}", rf"(\forall n \in \mathbb{{N}}_{{0}}\ ({s}_{{n+2}} \le {step.text}))"],
                op=r"\le", left=e, right=bound, wrong=[Q(1, 2)*bound, at(s, wrap(0)), M*wrap(Q(1, 2))**N], sample=sample, guard=None)


def quadratic(rng):
    """0 <= e_{n+1} <= C e_n^2: C e_n <= (C e_0)^{2^n}."""
    s, c = names(rng, "s", "r")
    C, e, e0 = letter(c), at(s, N), at(s, wrap(0))
    top = wrap(2)**N
    def sample(rng):
        x, out = small(rng, 3, 3), [small(rng, 2, 4)]
        for _ in range(4):
            out.append(x*out[-1]**2)
        return {c: x, s: out}
    return dict(head=rf"\forall {s} \in \mathbb{{R}}^{{\mathbb{{N}}_{{0}}}}\ \forall {c} \in \mathbb{{R}}_{{>0}}\ ",
                given=[rf"(\forall n \in \mathbb{{N}}_{{0}}\ (0 \le {s}_{{n}}))", rf"(\forall n \in \mathbb{{N}}_{{0}}\ ({s}_{{n+1}} \le {c}{s}_{{n}}^{{2}}))"],
                op=r"\le", left=C*e, right=(C*e0)**top, wrong=[(C*e0)**(N+1), C*e0], sample=sample, guard=None)


def contraction(rng):
    """|x_{n+1}-s| <= q |x_n-s|: |x_n-s| <= q^n |x_0-s|."""
    x, l, q = names(rng, "s", "r", "r")
    L, P = letter(l), letter(q)
    gap = lambda i: size(at(x, i)-L)
    less = rng.random() < .5
    def sample(rng):
        y, z = signed(rng), small(rng, 3, 4)
        z = z/(1+z) if less else z
        d = signed(rng)
        return {l: y, q: z, x: [y+d*z**k*rng.choice([1, -1]) for k in range(LAST+3)]}
    right = P**N*gap(wrap(0)) if not less or rng.random() < .5 else gap(wrap(0))
    return dict(head=rf"\forall {x} \in \mathbb{{R}}^{{\mathbb{{N}}_{{0}}}}\ \forall {l} \in \mathbb{{R}}\ \forall {q} \in \mathbb{{R}}_{{>0}}\ ",
                given=([f"{q} < 1"] if less else [])+[rf"(\forall n \in \mathbb{{N}}_{{0}}\ ({gap(N+1).text} \le {q}{gap(N).text}))"], op=r"\le", left=gap(N), right=right,
                wrong=[P**(N+1)*gap(wrap(0)), P**(2*N)*gap(wrap(0)), wrap(Q(1, 2))*gap(wrap(0))], sample=sample, guard=None)


def implicit(rng):
    """(1+hK)|e_{n+1}| <= |e_n|+T: |e_n| <= |e_0| + T/(hK)."""
    s, k, t = names(rng, "s", "r", "r")
    h, K, T = letter("h"), letter(k), letter(t)
    zero = rng.random() < .5
    e, e0 = size(at(s, N)), size(at(s, wrap(0)))
    right = T*h/K if zero else e0+T*h/K
    def sample(rng):
        x, y, z = small(rng, 3, 4), small(rng, 3, 3), small(rng, 5, 3)
        return {"h": x, k: y, t: z, s: run(lambda i, o: (abs(o[-1])+z*x*x)/(1+x*y), Q(0) if zero else signed(rng), False, rng)}
    return dict(head=rf"\forall {s} \in \mathbb{{R}}^{{\mathbb{{N}}_{{0}}}}\ \forall h, {k}, {t} \in \mathbb{{R}}_{{>0}}\ ",
                given=([f"{s}_{{0}} = 0"] if zero else [])+[rf"(\forall n \in \mathbb{{N}}_{{0}}\ ((1+h{k})|{s}_{{n+1}}| \le |{s}_{{n}}|+{t}h^{{2}}))"], op=r"\le", left=e, right=right,
                wrong=[(T*h/K)/(1+h*K)] if zero else [e0, e0+wrap(Q(1, 2))*(T*h/K), T*h/K], sample=sample, guard=None)


FAMILIES = [linear, method, method, numbers, numbers, variable, product, product, power, second, quadratic, contraction, implicit]


def body(p, op, left, right):
    """L'enunciato con quella tesi."""
    goal = f"{left.text} {op} {right.text}"
    if p["guard"]:
        goal = f"{p['guard'][0]} \\implies {goal}"
    given = r" \land ".join(p["given"])
    if r"\forall n" in p["head"]:
        return p["head"]+rf"({given} \implies {goal})"
    return p["head"]+rf"({given} \implies \forall n \in \mathbb{{N}}_{{0}}\ ({goal}))"


def broken(p, op, left, right, rng, trials=60):
    """Vero se numeri esatti smentiscono la tesi."""
    for _ in range(trials):
        env = p["sample"](rng)
        size_ = min([len(v) for v in env.values() if isinstance(v, list)]+[LAST+3])
        for n in range(size_-2):
            env["n"] = Q(n)
            if p["guard"] and not p["guard"][1](env):
                continue
            try:
                a, b = left.value(env), right.value(env)
            except ZeroDivisionError:
                continue
            if op in (r"\le", "=") and a[0]-b[1] > FINE or op in (r"\ge", "=") and b[0]-a[1] > FINE:
                return True
    return False


def problem(rng):
    p = rng.choice(FAMILIES)(rng)
    good = body(p, p["op"], p["left"], p["right"])
    if broken(p, p["op"], p["left"], p["right"], rng):
        raise SystemExit(f"BUG in the script: a statement meant to be true is false: {good}")
    wrong = [w for w in p["wrong"] if broken(p, p["op"], p["left"], w, rng)]
    bad = body(p, p["op"], p["left"], rng.choice(wrong)) if wrong else None
    if bad and rng.random() < .45:
        return dict(tex=bad, truth=False, twin=good)
    return dict(tex=good, truth=True, twin=bad)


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
    tex_file, proof_file, forged = work/"bounds.tex", work/"bounds.cert", work/"forged.cert"
    tex_file.write_text("\\begin{enumerate}\n"+"".join(f"\\item $\\displaystyle {p['tex']}$\n" for p in data)+"\\end{enumerate}\n")
    run_ = subprocess.run([engine, "--certificates", str(proof_file), str(tex_file)], text=True, capture_output=True)
    (work/"bounds.log").write_text(run_.stdout+run_.stderr)
    verdict = {int(k): (v, rest) for k, v, rest in re.findall(r"^ *(\d+)\. (PROVED|FALSE|SOLVED|NOT PROVED|UNSUPPORTED)(.*)$", run_.stdout, re.M)}
    if run_.returncode < 0 or len(verdict) != len(data):
        raise SystemExit(f"BUG: incomplete run for seed {seed}: {len(verdict)}/{len(data)}, exit {run_.returncode}")
    bugs = 0
    if "did not pass the independent check" in run_.stdout+run_.stderr:
        print(f"BUG: the checker rejected a certificate of the engine for seed {seed}")
        bugs += 1
    texts = {}
    for text in re.findall(r"^certificate .*?\nend\n", proof_file.read_text(), re.S | re.M):
        m = re.search(r"(?m)^source \d+ ([0-9a-f]+)$", text)
        if m:
            texts[bytes.fromhex(m[1]).decode().replace("\\displaystyle ", "")] = text
    tally, tried, passed, bare = {}, 0, 0, 0
    for k, (v, rest) in sorted(verdict.items()):
        p = data[k-1]
        tally[v] = tally.get(v, 0)+1
        if v in ("NOT PROVED", "UNSUPPORTED"):
            print(f"open {k} {v} ({p['truth']}): {p['tex']}\n    {rest[:160]}")
            continue
        if v == "SOLVED" or (v == "PROVED") != p["truth"]:
            print(f"BUG: {v} against the oracle {k}: {p['tex']}")
            bugs += 1
        text = texts.get(p["tex"])
        if not text:
            bare += 1       # Un altro capitolo ha deciso, con un'altra lingua di certificato.
            continue
        kept, flipped = ("true", "false") if v == "PROVED" else ("false", "true")
        if text.startswith("certificate recursive-bound\n"):
            routes = ("proof", "fails")
            wrong = [altered(text, answer=flipped, route=r) for r in routes]
            if p["twin"]:
                wrong += [altered(text, source="\\displaystyle "+p["twin"], answer=kept, route=r) for r in routes]
        elif text.startswith("certificate exponential-calculus\n"):
            # Il calcolo esponenziale scrive l'esito in chiaro e non ha
            # una riga di percorso. Alterare «answer» lascerebbe tutto intatto.
            wrong = [re.sub(rf"(?m)^result {kept}$", "result "+flipped, text)]
            if p["twin"]:
                wrong.append(altered(text, source="\\displaystyle "+p["twin"]))
        else:
            bare += 1
            continue
        for w in wrong:
            if w == text:
                raise ValueError(f"Unchanged certificate in mutation test {k}")
            tried += 1
            if accepted(checker, forged, w):
                print(f"BUG: a forged certificate passed for {k}: {p['tex']}\n{w}")
                passed += 1
    bugs += passed
    print(f"seed {seed}: {len(data)} statements, "+", ".join(f"{v} {tally[v]}" for v in sorted(tally))+
          f"; {bare} without a certificate of this chapter; {tried} forged certificates, {passed} accepted; {bugs} BUG")
    return bugs > 0


if __name__ == "__main__":
    sys.exit(main())
