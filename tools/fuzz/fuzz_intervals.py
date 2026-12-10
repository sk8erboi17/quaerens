"""Fuzzing differenziale dei sistemi di intervalli di Quaerens Math
(capitoli 89 e 115: sezione 4.2 di Principles of Program Analysis).

Uso:
    python3 -I fuzz_intervals.py <mathresearcher> <seme> <quanti> <cartella di lavoro>

I sistemi sono generati a caso: da due a quattro nomi, vincoli X \\sqsupseteq E
con intervalli scritti, interi, nomi, +, -, \\cdot, \\sqcup, \\sqcap, il
segno meno e gli intervalli [\\inf(E) + c, \\sup(E) + c]. Per ogni sistema
si chiedono la soluzione minima (\\operatorname{lfp}), l'approssimazione
(\\operatorname{lfp}_{\\nabla}) e delle affermazioni a caso.

L'oracolo, scritto qui senza guardare il motore, con gli interi di Python:

1. l'iterazione di Kleene da \\bot, a giri (ogni giro calcola tutti i nomi
   dai valori del giro prima), per al piu' 2000 giri: se si ferma, la
   soluzione minima esatta; altrimenti un'iterata, sotto la soluzione;
2. l'allargamento e il restringimento come li definisce il libro (Esempi
   4.15 e 4.18), con K gli interi scritti e N il loro piu' grande valore
   assoluto: la risposta di lfp_nabla deve essere uguale, deve essere un
   punto riduttivo (F(P) contenuto in P, calcolato qui) e deve contenere
   l'iterata di Kleene.

BUG: una soluzione diversa dall'oracolo, un'approssimazione che non e'
riduttiva o non contiene l'iterata, un'affermazione decisa al contrario.
SUSPECT: una richiesta che l'oracolo decide e il motore no.

I file prodotti stanno nella cartella di lavoro data, mai nel repository.
"""

import os
import random
import subprocess
import sys

INF = float("inf")
BOT = None
OVER = [False]  # un conto intermedio ha passato 2^60: il motore si ferma li', e il caso non si confronta


def make(lo, hi):
    if lo > hi or lo == INF or hi == -INF:
        return BOT
    return (lo, hi)


def leq(a, b):
    return a is BOT or (b is not BOT and b[0] <= a[0] and a[1] <= b[1])


def join(a, b):
    if a is BOT:
        return b
    if b is BOT:
        return a
    return (min(a[0], b[0]), max(a[1], b[1]))


def meet(a, b):
    if a is BOT or b is BOT:
        return BOT
    return make(max(a[0], b[0]), min(a[1], b[1]))


def mul_end(a, b):
    if a == 0 or b == 0:
        return 0
    p = a * b
    if p not in (INF, -INF) and abs(p) >= 2 ** 60:
        OVER[0] = True  # il motore controlla ogni prodotto degli estremi, anche quelli che non restano
    return p


def big(x):
    if x is not BOT and any(e not in (INF, -INF) and abs(e) >= 2 ** 60 for e in x):
        OVER[0] = True
    return x


def evaluate(e, v):
    return big(evaluate_raw(e, v))


def evaluate_raw(e, v):
    k = e[0]
    if k == "int":
        return e[1]
    if k == "name":
        return v[e[1]]
    if k == "neg":
        a = evaluate(e[1], v)
        return BOT if a is BOT else (-a[1], -a[0])
    if k == "form":
        lo = e[1] if not isinstance(e[1], tuple) else None
        hi = e[2] if not isinstance(e[2], tuple) else None
        if lo is None:
            a = evaluate(e[1][1], v)
            lo = INF if a is BOT else a[0] + e[1][2]
        if hi is None:
            b = evaluate(e[2][1], v)
            hi = -INF if b is BOT else b[1] + e[2][2]
        return make(lo, hi)
    a, b = evaluate(e[1], v), evaluate(e[2], v)
    if k == "join":
        return join(a, b)
    if k == "meet":
        return meet(a, b)
    if a is BOT or b is BOT:
        return BOT
    if k == "+":
        return (a[0] + b[0], a[1] + b[1])
    if k == "-":
        return (a[0] - b[1], a[1] - b[0])
    q = [mul_end(x, y) for x in a for y in b]
    return (min(q), max(q))


def apply(system, names, v):
    out = {x: BOT for x in names}
    for x, e in system:
        out[x] = join(out[x], evaluate(e, v))
    return out


def too_large(v):
    """1 se un estremo finito, anche di un conto intermedio, esce da
    (-2^60, 2^60): il motore si ferma li'."""
    return OVER[0] or any(x is not BOT and any(e not in (INF, -INF) and abs(e) >= 2 ** 60 for e in x) for x in v.values())


def kleene(system, names):
    v = {x: BOT for x in names}
    for r in range(2000):
        w = apply(system, names, v)
        if too_large(w):
            return None, r, False
        if w == v:
            return v, r, True
        v = w
    return v, 2000, False


def widen_end_low(z1, z3, K):
    if z1 <= z3:
        return z1
    c = [k for k in K if k <= z3]
    return max(c) if c else -INF


def widen_end_high(z2, z4, K):
    if z4 <= z2:
        return z2
    c = [k for k in K if k >= z4]
    return min(c) if c else INF


def widen(a, b, K):
    if a is BOT and b is BOT:
        return BOT
    z1, z2 = (INF, -INF) if a is BOT else a
    z3, z4 = (INF, -INF) if b is BOT else b
    return make(widen_end_low(z1, z3, K), widen_end_high(z2, z4, K))


def narrow(a, b, N):
    if a is BOT or b is BOT:
        return BOT
    lo = a[0] if N < b[0] and b[1] == INF else b[0]
    hi = a[1] if b[0] == -INF and b[1] < -N else b[1]
    return make(lo, hi)


def widening(system, names, K):
    N = max([abs(k) for k in K] or [0])
    v = {x: BOT for x in names}
    for _ in range(2000):
        w = apply(system, names, v)
        if too_large(w):
            return None
        if all(leq(w[x], v[x]) for x in names):
            break
        v = {x: widen(v[x], w[x], K) for x in names}
    for _ in range(2000):
        w = apply(system, names, v)
        if too_large(w):
            return None
        n = {x: narrow(v[x], w[x], N) for x in names}
        if n == v:
            break
        v = n
    return v


class Gen:
    def __init__(self, rng):
        self.rng, self.K = rng, set()

    def num(self, lo=-5, hi=12):
        k = self.rng.randint(lo, hi)
        self.K.add(k)
        return k

    def expr(self, names, depth):
        r = self.rng
        kinds = ["int", "name", "name", "interval"]
        if depth < 3:
            kinds += ["+", "+", "-", "*", "join", "meet", "meet", "form", "neg"]
        k = r.choice(kinds)
        if k == "int":
            n = self.num()
            return ("int", (n, n))
        if k == "interval":
            # K ha gli interi scritti: un estremo infinito non ne scrive
            a = r.randint(-5, 12)
            b = a + r.randint(0, 8)
            lo = -INF if r.random() < 0.2 else a
            hi = INF if r.random() < 0.2 else b
            self.K |= {e for e in (lo, hi) if e not in (INF, -INF)}
            return ("int", (lo, hi))
        if k == "name":
            return ("name", r.choice(names))
        if k == "neg":
            return ("neg", self.expr(names, depth + 1))
        if k == "form":
            lo = ("inf", self.expr(names, depth + 1), self.num(-3, 3)) if r.random() < 0.6 else (-INF if r.random() < 0.4 else self.num())
            hi = ("sup", self.expr(names, depth + 1), self.num(-3, 3)) if r.random() < 0.6 else (INF if r.random() < 0.4 else self.num(0, 20))
            return ("form", lo, hi)
        return ({"*": "*"}.get(k, k), self.expr(names, depth + 1), self.expr(names, depth + 1))


def end_tex(v):
    return "-\\infty" if v == -INF else "+\\infty" if v == INF else str(v)


def interval_tex(v):
    return "\\bot" if v is BOT else "[%s, %s]" % (end_tex(v[0]), end_tex(v[1]))


def tex(e, top=True):
    k = e[0]
    if k == "int":
        lo, hi = e[1]
        return str(lo) if lo == hi and lo != INF and lo != -INF else interval_tex(e[1])
    if k == "name":
        return e[1]
    if k == "neg":
        # -(6), non -6: il lettore legge -6 come l'intero -6, che sta in K
        inner = tex(e[1], False)
        return "-(" + inner + ")" if e[1][0] == "int" else "-" + inner
    if k == "form":
        def side(s, word):
            if isinstance(s, tuple):
                c = s[2]
                return "\\%s(%s)%s" % (word, tex(s[1]), "" if c == 0 else " %s %d" % ("+" if c > 0 else "-", abs(c)))
            return end_tex(s)
        return "[%s, %s]" % (side(e[1], "inf"), side(e[2], "sup"))
    op = {"+": " + ", "-": " - ", "*": " \\cdot ", "join": " \\sqcup ", "meet": " \\sqcap "}[k]
    s = tex(e[1], False) + op + tex(e[2], False)
    return s if top else "(" + s + ")"


def parse_answer(text):
    out = {}
    for part in text.split(" \\land "):
        for rel in (" \\sqsubseteq ", " = "):
            if rel in part:
                name, val = part.split(rel)
                val = val.strip()
                if val == "\\bot":
                    out[name.strip()] = BOT
                else:
                    lo, hi = val[1:-1].split(", ")
                    f = lambda s: -INF if s == "-\\infty" else INF if s == "+\\infty" else int(s)
                    out[name.strip()] = (f(lo), f(hi))
    return out


def decide(program, path, items):
    with open(path, "w") as f:
        f.write("\\begin{enumerate}\n")
        for it in items:
            f.write("\\item $\\displaystyle %s$\n" % it)
        f.write("\\end{enumerate}\n")
    out = subprocess.run([program, path], capture_output=True, text=True, timeout=3600).stdout
    lines = [l.strip() for l in out.splitlines() if l[:5].strip().rstrip(".").isdigit()]
    return [l.split(". ", 1)[1] if ". " in l else l for l in lines]


def main():
    if len(sys.argv) != 5:
        print(__doc__)
        sys.exit(2)
    program, seed, count, work = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
    os.makedirs(work, exist_ok=True)
    rng = random.Random(seed)
    cases, items = [], []
    for _ in range(count):
        g = Gen(rng)
        names = rng.sample(["A", "B", "C", "D"], rng.randint(2, 4))
        system = [(x, g.expr(names, 0)) for x in names for _ in range(rng.randint(1, 2))]
        rng.shuffle(system)
        body = "\\left(" + ",\\ ".join("%s \\sqsupseteq %s" % (x, tex(e)) for x, e in system) + "\\right)"
        x = rng.choice(names)
        a = rng.randint(-6, 6)
        claim = rng.choice(["%s \\sqsubseteq [%d, %d]" % (x, a, a + rng.randint(0, 15)), "[%d, %d] \\sqsubseteq %s" % (a, a + rng.randint(0, 3), x), "%d \\in %s" % (a, x)])
        cases.append((system, names, sorted(g.K), claim))
        items += ["\\operatorname{lfp}" + body, "\\operatorname{lfp}_{\\nabla}" + body, "\\operatorname{lfp}" + body + " \\models " + claim]
    lines = decide(program, os.path.join(work, "intervals.tex"), items)
    bugs = suspects = stopped = compared = 0
    for i, (system, names, K, claim) in enumerate(cases):
        exact_line, widen_line, claim_line = lines[3 * i:3 * i + 3]
        OVER[0] = False
        v, rounds, converged = kleene(system, names)
        W = widening(system, names, K)
        if v is None or W is None:
            continue
        where = items[3 * i][:400]
        stopped += converged
        # 1. La soluzione minima.
        if converged:
            if not exact_line.startswith("SOLVED"):
                print("SUSPECT %d: the least solution is not given: %s\n  %s" % (i + 1, exact_line[:200], where))
                suspects += 1
            elif parse_answer(exact_line.split(": ", 1)[1].rsplit(" (", 1)[0] if "certificate checked: " not in exact_line else exact_line.split("certificate checked: ", 1)[1]) != v:
                print("BUG %d: the least solution differs from the oracle\n  %s\n  %s" % (i + 1, exact_line[:300], where))
                bugs += 1
        elif exact_line.startswith("SOLVED"):
            print("BUG %d: a least solution is given where the iteration does not stop\n  %s" % (i + 1, where))
            bugs += 1
        # 2. L'approssimazione.
        if not widen_line.startswith("SOLVED"):
            print("SUSPECT %d: no approximation: %s\n  %s" % (i + 1, widen_line[:200], where))
            suspects += 1
        else:
            P = parse_answer(widen_line.split("certificate checked: ", 1)[1])
            compared += 1
            FP = apply(system, names, P)
            if P != W or not all(leq(FP[x], P[x]) for x in names) or not all(leq(v[x], P[x]) for x in names):
                print("BUG %d: the approximation %s is not the widening of the book %s, or is not reductive, or misses an iterate\n  %s" % (i + 1, P, W, where))
                bugs += 1
        # 3. L'affermazione, se l'oracolo la decide con la soluzione esatta.
        if converged:
            x = claim
            if " \\in " in x:
                k, n = x.split(" \\in ")
                truth = leq((int(k), int(k)), v[n])
            elif x.startswith("["):
                iv, n = x.split(" \\sqsubseteq ")
                lo, hi = iv[1:-1].split(", ")
                truth = leq((int(lo), int(hi)), v[n])
            else:
                n, iv = x.split(" \\sqsubseteq ")
                lo, hi = iv[1:-1].split(", ")
                truth = leq(v[n], (int(lo), int(hi)))
            got = claim_line.startswith("PROVED") if claim_line.startswith(("PROVED", "FALSE")) else None
            if got is None:
                print("SUSPECT %d: the claim is not decided: %s\n  %s" % (i + 1, claim_line[:200], items[3 * i + 2][:400]))
                suspects += 1
            elif got != truth:
                print("BUG %d: the claim %s is decided wrongly\n  %s" % (i + 1, claim, items[3 * i + 2][:400]))
                bugs += 1
    print("%d systems (%d where the iteration from bot stops, %d approximations compared), %d BUG, %d SUSPECT" % (len(cases), stopped, compared, bugs, suspects))


if __name__ == "__main__":
    main()
