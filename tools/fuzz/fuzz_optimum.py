"""Problemi di minimo e di massimo: risposte del programma e certificati falsificati contro un oracolo esatto.

Uso: python3 -I fuzz_optimum.py <eseguibile> <verificatore> <seme> <quanti> <cartella>

Si estraggono a caso <quanti> enunciati su un minimo, un estremo inferiore, un
punto di minimo o l'unico punto di minimo (e gli stessi per il massimo). Le
funzioni sono di tre famiglie:

  quadratic  \\frac12 x^T P x + q^T x, con P = B^T B anche nulla, su un poliedro in una,
             due o tre variabili, anche vuoto, illimitato o con disuguaglianze strette
  pieces     somme di valori assoluti e di massimi di forme affini su un poliedro
  smooth     c h(x) + m x con h trascendente, irrazionale o razionale, su un intervallo

A volte la prima variabile è spostata di un parametro a, che non cambia la risposta.

L'oracolo non chiama il programma. Per le prime due famiglie risolve il problema con
le frazioni: su ogni faccia del poliedro cerca i punti stazionari con
l'eliminazione di Gauss, e tra quelli del poliedro prende il più basso. È completo:
se il minimo di una faccia non sta nel poliedro, o ci sta un altro punto stazionario
della stessa faccia, o il minimo sta su una faccia più piccola. Che la funzione non
scenda senza fondo, che il minimo sia unico e che esista un punto con le
disuguaglianze strette sono altri problemi della stessa forma. Per la terza il punto
di minimo z si sceglie prima, e m = -c h'(z); i valori si calcolano con 60 cifre.

  BUG  il programma ha provato un enunciato falso o ha dichiarato falso un enunciato
       vero, si è fermato, o il verificatore ha accettato un certificato per un
       enunciato falso

Le falsificazioni: il certificato di un enunciato vero si presenta per un altro
enunciato, falso per l'oracolo, sullo stesso problema o su uno con un numero
cambiato; com'è, e con il valore vecchio sostituito dappertutto.

L'ultima riga dice quanti enunciati veri sono stati provati e quanti falsi sono
stati dichiarati falsi: è la misura di ciò che manca.
"""

import itertools
import os
import random
import re
import subprocess
import sys
from decimal import Decimal, getcontext
from fractions import Fraction

getcontext().prec = 60
NAMES = "xyz"


# --- L'oracolo esatto --------------------------------------------------------


def eliminate(rows, width):
    """Una soluzione del sistema lineare, con zero nelle incognite libere, e il rango; o None."""
    rows, pivots = [list(r) for r in rows], []
    for c in range(width):
        k = next((k for k in range(len(pivots), len(rows)) if rows[k][c]), None)
        if k is None:
            continue
        p = len(pivots)
        rows[p], rows[k] = rows[k], rows[p]
        lead = rows[p][c]
        rows[p] = [v / lead for v in rows[p]]
        for j in range(len(rows)):
            if j != p and rows[j][c]:
                lead = rows[j][c]
                rows[j] = [a - lead * b for a, b in zip(rows[j], rows[p])]
        pivots.append(c)
    if any(r[width] for r in rows[len(pivots):]):
        return None
    out = [Fraction(0)] * width
    for k, c in enumerate(pivots):
        out[c] = rows[k][width]
    return out, len(pivots)


def dot(a, b):
    return sum((x * y for x, y in zip(a, b)), Fraction(0))


def lowest(P, q, more, same, corners=False):
    """Un punto di minimo di \\frac12 x^T P x + q^T x con a x >= b per (a, b) in more e a x = b in same.

    Il minimo deve esistere, o il poliedro essere vuoto: allora ritorna None. Con
    corners il poliedro è limitato e P è nulla: bastano i vertici."""
    n, best = len(q), None
    same = [(a, b) for a, b in same if any(a) or b]
    free = eliminate([a + [b] for a, b in same], n)
    if free is None:
        return None
    free = n - free[1]
    for size in range(free if corners else 0, min(free, len(more)) + 1):
        for active in itertools.combinations(more, size):
            tight = list(active) + same
            width = n + len(tight)
            if corners:
                x = eliminate([a + [b] for a, b in tight], n)
            else:
                rows = [P[i] + [-a[i] for a, _ in tight] + [-q[i]] for i in range(n)]
                x = eliminate(rows + [a + [Fraction(0)] * len(tight) + [b] for a, b in tight], width)
            if x is None or (corners and x[1] < n):
                continue
            x = x[0][:n]
            if all(dot(a, x) >= b for a, b in more) and all(dot(a, x) == b for a, b in same):
                v = dot(x, [dot(row, x) for row in P]) / 2 + dot(q, x)
                if best is None or v < best[0]:
                    best = (v, x)
    return best


def unit(n, k, v=1):
    return [Fraction(v if i == k else 0) for i in range(n)]


def boxed(n, m):
    return [(unit(n, k, s), Fraction(-m)) for k in range(n) for s in (1, -1)]


def solve(P, q, more, same, strict):
    """(esito, valore, punto, unico, preso) del problema con le disuguaglianze strette di strict.

    esito è "void", "deep" o "done"; preso è 1 se il valore si raggiunge in un punto
    che rispetta anche le disuguaglianze strette, e allora il punto è uno di quelli."""
    n, zero = len(q), [[Fraction(0)] * len(q) for _ in q]
    wide = more + strict

    def inside(same):
        """Un punto con le disuguaglianze strette lontane da zero quanto si può, e quella distanza."""
        lift = [(a + [Fraction(0)], b) for a, b in more] + [(a + [Fraction(-1)], b) for a, b in strict] + [(unit(n + 1, n, -1), Fraction(-1))]
        lift += [(a + [Fraction(0)], b) for a, b in boxed(n, 10 ** 6)]
        got = lowest([[Fraction(0)] * (n + 1)] * (n + 1), unit(n + 1, n, -1), lift, [(a + [Fraction(0)], b) for a, b in same], True)
        return got and (got[1][:n], got[1][n])

    start = inside(same)
    if not start or start[1] <= 0:
        return "void", None, None, 0, 0
    fall = lowest(zero, q, [(a, Fraction(0)) for a, _ in wide] + boxed(n, 1), [(a, Fraction(0)) for a, _ in same] + [(row, Fraction(0)) for row in P], True)
    if fall[0] < 0:
        return "deep", None, None, 0, 0
    v, x = lowest(P, q, wide, same)

    # I punti di minimo sono quelli con lo stesso P x e lo stesso q^T x.
    face = same + [(row, dot(row, x)) for row in P] + [(q, dot(q, x))]
    held = inside(face)
    taken = bool(held and held[1] > 0)
    one = taken and all(lowest(zero, unit(n, k), wide + boxed(n, 10 ** 6), face, True)[1][k] == lowest(zero, unit(n, k, -1), wide + boxed(n, 10 ** 6), face, True)[1][k] for k in range(n))
    return "done", v, held[0] if taken else x, one, taken


# --- Gli enunciati -----------------------------------------------------------


def num(q):
    q = Fraction(q)
    if q.denominator == 1:
        return str(q.numerator)
    return ("-" if q < 0 else "") + r"\frac{%d}{%d}" % (abs(q.numerator), q.denominator)


def linear(a, c, names):
    """La forma affine a x + c."""
    out = ""
    for k, name in zip(a, names):
        if k:
            out += ("+" if k > 0 and out else "-" if k == -1 else "") + ("" if abs(k) == 1 else num(k)) + name
    if c or not out:
        out += ("+" if c > 0 and out else "") + num(c)
    return out


def small(r, top=4):
    return Fraction(r.randint(-top, top), r.choice((1, 1, 1, 2, 3)))


class Problem:
    """Un problema: la funzione, l'insieme e ciò che l'oracolo ne sa.

    shift è 1 se la prima variabile è spostata del parametro a. Le condizioni
    sono terne (a, b, op) e dicono a x op b."""

    def __init__(self, r, form=None):
        if form:
            self.__dict__.update(form)
        else:
            self.kind = r.choice(("quadratic", "quadratic", "pieces", "smooth"))
            self.n = 1 if self.kind == "smooth" else r.choice((1, 2, 2, 3) if self.kind == "quadratic" else (1, 2, 2))
            self.shift = r.random() < 0.25
            self.rows = [([small(r, 3) if r.random() < 0.75 else Fraction(0) for _ in range(self.n)], small(r, 5), r.choice((r"\ge", r"\ge", r"\le", r"\le", "=", "<", ">") if r.random() < 0.5 else (r"\ge", r"\le")))
                         for _ in range(r.choice((0, 1, 2, 2, 3, 3, 4)) if self.n > 1 else r.choice((0, 1, 2)))]
            self.rows = [(a, b, op) for a, b, op in self.rows if any(a)]
            self.q = [small(r) for _ in range(self.n)]
            B = [[Fraction(r.randint(-2, 2)) for _ in range(self.n)] for _ in range(r.choice((0, 1, self.n)))] if self.kind == "quadratic" else []
            self.P = [[2 * sum((b[i] * b[j] for b in B), Fraction(0)) for j in range(self.n)] for i in range(self.n)]
            self.pieces = [[([small(r, 3) for _ in range(self.n)], small(r)) for _ in range(r.choice((1, 2)))] for _ in range(r.choice((1, 2)))] if self.kind == "pieces" else []
            if self.kind == "smooth":
                self.draw(r)
        self.find()

    def draw(self, r):
        """Una funzione della terza famiglia con il punto stazionario scelto."""
        self.name = r.choice(list(SMOOTH))
        positive = SMOOTH[self.name][3]
        self.stop = Fraction(r.randint(1, 6), r.choice((1, 2, 3))) if positive else small(r, 3)
        self.scale = Fraction(r.randint(1, 4), r.choice((1, 1, 2)))
        low = Fraction(r.randint(1, 4), r.choice((1, 2))) if positive else small(r, 3)
        self.rows = [] if r.random() < 0.4 else [([Fraction(1)], low, r.choice((r"\ge", r"\ge", ">")))] + ([([Fraction(1)], low + Fraction(r.randint(1, 6), 2), r.choice((r"\le", r"\le", "<")))] if r.random() < 0.6 else [])
        self.shift = 0

    def find(self):
        """Quello che l'oracolo sa: esito, valore, punto, se è unico, se è preso."""
        if self.kind == "smooth":
            # Dopo una mutazione due vincoli possono puntare nello stesso
            # verso. Intersechiamo tutti i semiretti, compreso il dominio
            # della funzione. A parità di estremo basta un vincolo stretto
            # per escluderlo. La proiezione del punto stazionario sulla
            # chiusura dà l'estremo, poi si controlla se appartiene.
            lower = [b for _, b, op in self.rows if op in (r"\ge", ">")]
            upper = [b for _, b, op in self.rows if op in (r"\le", "<")]
            if SMOOTH[self.name][3]:
                lower.append(Fraction(0))
            lo, hi = max(lower, default=None), min(upper, default=None)
            if lo is not None and hi is not None and (lo > hi or (lo == hi and not self.holds([lo]))):
                self.state = ("void", None, None, 0, 0)
            else:
                z = self.stop
                if lo is not None:
                    z = max(z, lo)
                if hi is not None:
                    z = min(z, hi)
                taken = self.holds([z])
                self.state = ("done", None, [z], taken, taken)
            return
        more, same, strict = [], [], []
        extra = len(self.pieces)
        for a, b, op in self.rows:
            s = -1 if op in (r"\le", "<") else 1
            (same if op == "=" else strict if op in "<>" else more).append(([s * v for v in a] + [Fraction(0)] * extra, s * b))
        for k, piece in enumerate(self.pieces):
            ways = piece if len(piece) > 1 else [piece[0], ([-v for v in piece[0][0]], -piece[0][1])]
            more += [([-v for v in a] + unit(extra, k), c) for a, c in ways]
        zero = [Fraction(0)] * extra
        self.state = solve([row + zero for row in self.P] + [[Fraction(0)] * (self.n + extra)] * extra, self.q + [Fraction(1)] * extra, more, same, strict)

    def names(self):
        return ["(x-a)" if self.shift else "x"] + list(NAMES[1:self.n])

    def function(self):
        x = self.names()
        if self.kind == "smooth":
            h, slope = SMOOTH[self.name][:2]
            return "%s+(%s)x" % (h("x", self.scale), slope(self.stop, -self.scale))
        out = []
        for i in range(self.n):
            for j in range(i, self.n):
                c = self.P[i][j] / (2 if i == j else 1)
                if c:
                    out.append((c, x[i] + "^{2}" if i == j else x[i] + x[j]))
        text = "".join(("+" if c > 0 else "-") + ("" if abs(c) == 1 else num(abs(c))) + t for c, t in out).lstrip("+")
        tail = linear(self.q, 0, x) if any(self.q) else ""
        text += ("+" if text and tail and tail[0] != "-" else "") + tail
        for piece in self.pieces:
            text += ("+" if text else "") + (r"|%s|" % linear(*piece[0], x) if len(piece) == 1 else r"\max(%s)" % ", ".join(linear(a, c, x) for a, c in piece))
        return text or "0"

    def place(self):
        """Il dominio, e il legame della lettera."""
        x, room = ("x", r"\mathbb{R}") if self.n == 1 else ("(%s)" % ",".join(NAMES[:self.n]), r"\mathbb{R}^{%d}" % self.n)
        if self.kind == "smooth" and SMOOTH[self.name][3]:
            room = r"\mathbb{R}^{+}"
        if not self.rows:
            return r"%s \in %s" % (x, room)
        return r"%s \in \{%s \in %s \mid %s\}" % (x, x, room, r" \land ".join("%s %s %s" % (linear(a, 0, self.names()), op, num(b)) for a, b, op in self.rows))

    def value(self, z):
        """Il valore scritto, nel punto z."""
        if self.kind == "smooth":
            h, slope = SMOOTH[self.name][:2]
            return "%s+(%s)\\cdot(%s)" % (h("(%s)" % num(z[0]), self.scale), slope(self.stop, -self.scale), num(z[0]))
        return num(self.at(z))

    def at(self, z):
        """Il valore nel punto z: una frazione, o un numero con 60 cifre."""
        if self.kind == "smooth":
            h, slope = SMOOTH[self.name][4:]
            z, s, c = (Decimal(v.numerator) / Decimal(v.denominator) for v in (z[0], self.stop, self.scale))
            return c * h(z) - c * slope(s) * z
        z = z[:self.n]
        total = dot(z, [dot(row, z) for row in self.P]) / 2 + dot(self.q, z)
        for piece in self.pieces:
            total += abs(dot(piece[0][0], z) + piece[0][1]) if len(piece) == 1 else max(dot(a, z) + c for a, c in piece)
        return total

    def holds(self, z):
        """1 se z sta nell'insieme."""
        if self.kind == "smooth" and SMOOTH[self.name][3] and z[0] <= 0:
            return False
        table = {r"\ge": lambda u, v: u >= v, r"\le": lambda u, v: u <= v, "=": lambda u, v: u == v, "<": lambda u, v: u < v, ">": lambda u, v: u > v}
        return all(table[op](dot(a, z), b) for a, b, op in self.rows)

    def point(self, z):
        out = [num(v) for v in z[:self.n]]
        if self.shift:
            out[0] = "a" if not z[0] else "a%s%s" % ("+" if z[0] > 0 else "", num(z[0]))
        return out[0] if self.n == 1 else "(%s)" % ",".join(out)

    def altered(self, r):
        """Lo stesso problema con un numero cambiato."""
        form = {k: v for k, v in self.__dict__.items() if k != "state"}
        if self.rows and r.random() < 0.6:
            k = r.randrange(len(self.rows))
            a, b, op = self.rows[k]
            form["rows"] = self.rows[:k] + [(a, b + r.choice((-1, 1, 2)), op) if r.random() < 0.7 else (a, b, {r"\ge": r"\le", r"\le": r"\ge", "=": r"\ge", "<": ">", ">": "<"}[op])] + self.rows[k + 1:]
        elif self.kind == "smooth":
            form["stop"] = self.stop + r.choice((1, 2))
        else:
            k = r.randrange(self.n)
            form["q"] = self.q[:k] + [self.q[k] + r.choice((-1, 1))] + self.q[k + 1:]
        return Problem(r, form)


def exponential(k):
    """h = e^{kx}, con la sua derivata, scritte e calcolate."""
    q = num(k) if k not in (1, -1) else "-" if k == -1 else ""
    d = Decimal(k.numerator) / Decimal(k.denominator)
    return (lambda x, c: r"%se^{%s%s}" % (num(c), q, x), lambda z, c: r"%se^{%s}" % (num(c * k), num(k * z)), None, 0, lambda x: (d * x).exp(), lambda z: d * (d * z).exp())


# Per ogni funzione: c h(x) scritta, c h'(z) scritta, niente, 1 se vuole x > 0, h, h'.
SMOOTH = {
    "exp": exponential(Fraction(1)),
    "exp2": exponential(Fraction(-2)),
    "ln": (lambda x, c: r"%s\ln(%s)" % (num(-c), x), lambda z, c: num(-c / z), None, 1, lambda x: -x.ln(), lambda z: -1 / z),
    "xlnx": (lambda x, c: r"%s%s\ln(%s)" % (num(c), x, x), lambda z, c: r"%s(1+\ln(%s))" % (num(c), num(z)), None, 1, lambda x: x * x.ln(), lambda z: 1 + z.ln()),
    "inverse": (lambda x, c: r"%s\frac{1}{%s}" % (num(c), x), lambda z, c: num(-c / z / z), None, 1, lambda x: 1 / x, lambda z: -1 / z / z),
    "fourth": (lambda x, c: r"%s%s^{4}" % (num(c), x), lambda z, c: num(4 * c * z ** 3), None, 0, lambda x: x ** 4, lambda z: 4 * z ** 3),
    "root": (lambda x, c: r"%s\sqrt{1+%s^{2}}" % (num(c), x), lambda z, c: r"\frac{%s}{\sqrt{%s}}" % (num(c * z), num(1 + z * z)), None, 0, lambda x: (1 + x * x).sqrt(), lambda z: z / (1 + z * z).sqrt()),
}


def claims(p, r):
    """Gli enunciati sul problema p, ognuno con la sua verità: (testo, 1 se è vero)."""
    f, where = p.function(), p.place()
    low = r.random() < 0.7
    if not low:
        f = "-(%s)" % f
    least, bottom, best = (r"\min", r"\inf", "argmin") if low else (r"\max", r"\sup", "argmax")
    signed = (lambda t: t) if low else (lambda t: "-(%s)" % t)
    deep, void = (r"-\infty", r"+\infty") if low else (r"+\infty", r"-\infty")
    state, _, z, one, taken = p.state
    out = [(r"%s_{%s}(%s) = %s" % (bottom, where, f, deep), state == "deep"), (r"%s_{%s}(%s) = %s" % (bottom, where, f, void), state == "void")]
    if state != "done":
        out += [(r"%s_{%s}(%s) = %s" % (name, where, f, num(small(r))), False) for name in (least, bottom)]
        z = [small(r) for _ in range(p.n)]
        if p.kind == "smooth" and SMOOTH[p.name][3]:
            z = [abs(z[0]) + 1]
        out.append((r"%s \in \operatorname{%s}_{%s}(%s)" % (p.point(z), best, where, f), False))
    else:
        v, wrong = p.value(z), p.value(z) + r.choice(("+1", "-1", r"+\frac{1}{100}", r"-\frac{1}{100}"))
        out += [(r"%s_{%s}(%s) = %s" % (least, where, f, signed(v)), bool(taken)), (r"%s_{%s}(%s) = %s" % (bottom, where, f, signed(v)), True)]
        out += [(r"%s_{%s}(%s) = %s" % (r.choice((least, bottom)), where, f, signed(wrong)), False)]
        out += [(r"%s \in \operatorname{%s}_{%s}(%s)" % (p.point(z), best, where, f), bool(taken)), (r"%s \notin \operatorname{%s}_{%s}(%s)" % (p.point(z), best, where, f), not taken)]
        out.append((r"\operatorname{%s}_{%s}(%s) = %s" % (best, where, f, p.point(z)), bool(one)))
        other = [v + (r.choice((-1, 1, Fraction(1, 2))) if r.random() < 0.6 else 0) for v in z[:p.n]]
        if other != z[:p.n] and not (p.kind == "smooth" and SMOOTH[p.name][3] and other[0] <= 0):
            gap = p.at(other) - p.at(z)
            also = p.holds(other) and (gap < Decimal(10) ** -40 if p.kind == "smooth" else gap <= 0)
            out.append((r"%s \in \operatorname{%s}_{%s}(%s)" % (p.point(other), best, where, f), also))
    head = r"\forall a \in \mathbb{R}\ " if p.shift else ""
    return [(head + "(%s)" % text if head else text, true) for text, true in out]


# --- Il programma e il verificatore -----------------------------------------


def source_line(text):
    raw = text.encode()
    return "source %d %s" % (len(raw), raw.hex())


def certificates(text):
    """I certificati di un file, ognuno con il suo enunciato."""
    out = {}
    for block in re.split(r"\n(?=certificate )", "\n" + text):
        m = re.search(r"^source \d+ ([0-9a-f]+)$", block, re.M)
        if m:
            out[bytes.fromhex(m.group(1)).decode().replace(r"\displaystyle ", "").strip()] = block.strip() + "\n"
    return out


def accepted(checker, folder, text):
    path = os.path.join(folder, "forged.cert")
    with open(path, "w") as f:
        f.write(text)
    r = subprocess.run([checker, path], capture_output=True, text=True, timeout=120)
    return bool(re.search(r"^ *1\. ACCEPTED", r.stdout, re.M))


def main():
    if len(sys.argv) != 6:
        sys.exit(__doc__)
    program, checker, seed, count, folder = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]), sys.argv[5]
    os.makedirs(folder, exist_ok=True)
    r = random.Random(seed)
    tally = dict(bug=0, true=0, proved=0, false=0, refuted=0, forged=0)
    kinds = {}
    log = open(os.path.join(folder, "optimum_%d.txt" % seed), "w")

    def bug(text, why):
        tally["bug"] += 1
        print("BUG", text, "|", why, flush=True)

    done = 0
    while done < count:
        group = []
        while len(group) < min(20, count - done):
            p = Problem(r)
            every = claims(p, r)
            rows = [c for c in every if c[1]] if r.random() < 0.6 else [c for c in every if not c[1]]
            if rows:
                group.append((p,) + r.choice(rows))
        done += len(group)
        source, certs = os.path.join(folder, "optimum.tex"), os.path.join(folder, "optimum.cert")
        with open(source, "w") as f:
            f.write("\\begin{enumerate}\n" + "".join("\\item $\\displaystyle %s$\n" % text for _, text, _ in group) + "\\end{enumerate}\n")
        if os.path.exists(certs):
            os.remove(certs)
        run = subprocess.run([program, "--certificates", certs, source], capture_output=True, text=True, timeout=3000)
        answers = dict((int(k), v) for k, v in re.findall(r"^ *(\d+)\. (.*)$", run.stdout, re.M))
        written = certificates(open(certs).read()) if os.path.exists(certs) else {}
        if len(answers) != len(group):
            bug(source, "the program stopped (exit %d)" % run.returncode)
            os.replace(source, source + ".%d" % done)
            continue
        for k, (p, text, true) in enumerate(group, 1):
            answer, block = answers[k], written.get(text, "")
            log.write("%s\t%s\t%s\n" % ("true" if true else "false", answer[:150], text))
            tally["true" if true else "false"] += 1
            kind = kinds.setdefault((p.kind, true), [0, 0])
            kind[1] += 1
            if answer.startswith("PROVED"):
                tally["proved"] += true
                kind[0] += true
                if not true:
                    bug(text, answer[:120])
            elif answer.startswith("FALSE"):
                tally["refuted"] += not true
                kind[0] += not true
                if true:
                    bug(text, answer[:120])

            # Le falsificazioni, dal certificato di un enunciato provato.
            if not block or "answer true" not in block:
                continue
            for _ in range(3):
                other = p if r.random() < 0.4 else p.altered(r)
                lies = [t for t, holds in claims(other, r) if not holds]
                if not lies:
                    continue
                lie = r.choice(lies)
                forged = [re.sub(r"^source .*$", source_line(lie), block, flags=re.M)]
                old, new = re.findall(r"\d+", text), re.findall(r"\d+", lie)
                swaps = [(a, b) for a, b in zip(old, new) if a != b]
                if swaps:
                    a, b = swaps[0]
                    body = re.sub(r"(?<=[ ])%s(?=[ )\n])" % a, b, block).replace("version %s\n" % b, "version 1\n")
                    forged.append(re.sub(r"^source .*$", source_line(lie), body, flags=re.M))
                for cert in forged:
                    tally["forged"] += 1
                    if accepted(checker, folder, cert):
                        with open(os.path.join(folder, "accepted_%d_%d.cert" % (seed, tally["forged"])), "w") as f:
                            f.write(cert)
                        bug(lie, "forged certificate accepted")
    log.close()
    print("seed %d: %d BUG; true %d, proved %d; false %d, refuted %d; %d forged certificates; %s" %
          (seed, tally["bug"], tally["true"], tally["proved"], tally["false"], tally["refuted"], tally["forged"],
           ", ".join("%s %s %d/%d" % (k, "proved" if t else "refuted", *v) for (k, t), v in sorted(kinds.items()))))
    if tally["bug"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
