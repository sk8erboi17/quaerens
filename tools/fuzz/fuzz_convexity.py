"""Curvatura di funzioni e insiemi: risposte del programma e certificati falsificati contro un oracolo numerico.

Uso: python3 -I fuzz_convexity.py <eseguibile> <verificatore> <seme> <quanti> <cartella>

Si estraggono a caso <quanti> enunciati "f sta in Convex(D)" (o in un'altra
classe, o non ci sta) e "S sta in ConvexSets". f nasce da una grammatica: forme
affini, potenze, esponenziali, logaritmi, radici, valori assoluti, massimi,
quozienti, a volte con un parametro in un intervallo o con somme di n termini.

L'oracolo non chiama il programma. Prende punti del dominio, semplici, a caso e
vicini tra loro, e confronta f(P + t (Q - P)) con ciò che la classe chiede, con
60 cifre decimali. Una violazione netta smentisce l'enunciato; nessuna violazione
non lo prova, e l'enunciato si dice verosimile.

  BUG      il programma ha provato un enunciato smentito, o ha dato un
           controesempio che non viola niente, o il verificatore ha accettato un
           certificato per un enunciato smentito
  SUSPECT  il programma dice FALSE con un'altra prova e l'oracolo non trova
           violazioni: da guardare a mano

Le falsificazioni: si cambia un numero, un'operazione, la classe o il dominio di
un enunciato provato finché l'oracolo lo smentisce, e si presenta il certificato
dell'originale, com'è e con lo stesso numero cambiato dappertutto; e si presenta
un controesempio con punti a caso per un enunciato verosimile.

L'ultima riga dice quanti enunciati verosimili sono stati provati e quanti
smentiti sono stati dichiarati falsi: è la misura di ciò che manca.
"""

import os
import random
import re
import subprocess
import sys
from decimal import Decimal, InvalidOperation, getcontext
from fractions import Fraction

getcontext().prec = 60
SMALL = Decimal(10) ** -40


class Undefined(Exception):
    """f non è definita nel punto."""


def number(q):
    """Un razionale come Decimal."""
    return Decimal(q.numerator) / Decimal(q.denominator)


# Un'espressione è una tupla (operazione, argomenti): ("num", Fraction),
# ("var", nome), ("item", nome) per x_{i}, ("sum", corpo) per la somma su i da 1
# a n, e le altre con uno o due argomenti.


def value(e, env):
    """Il valore di e; env dà le lettere, e per i vettori la lista e l'indice."""
    op = e[0]
    if op == "num":
        return number(e[1])
    if op == "var":
        return env[e[1]]
    if op == "item":
        return env[e[1]][env["i"]]
    if op == "sum":
        return sum((value(e[1], dict(env, i=k)) for k in range(env["n"])), Decimal(0))
    a = value(e[1], env)
    b = value(e[2], env) if len(e) > 2 else None
    try:
        if op == "add":
            return a + b
        if op == "sub":
            return a - b
        if op == "mul":
            return a * b
        if op == "div":
            if abs(b) < SMALL:
                raise Undefined
            return a / b
        if op == "exp":
            if abs(a) > 5000:
                raise OverflowError
            return a.exp()
        if op == "ln":
            if a < SMALL:
                raise Undefined
            return a.ln()
        if op == "sqrt":
            if a < -SMALL:
                raise Undefined
            return max(a, Decimal(0)).sqrt()
        if op == "abs":
            return abs(a)
        if op == "max":
            return max(a, b)
        if op == "min":
            return min(a, b)
        if op == "pow":
            if b == b.to_integral_value():
                if b <= 0 and abs(a) < SMALL:
                    raise Undefined
                return a ** int(b)
            if a < -SMALL or (b <= 0 and a < SMALL):
                raise Undefined
            return Decimal(0) if a < SMALL else (b * a.ln()).exp()
    except InvalidOperation as error:
        raise OverflowError from error
    raise ValueError(op)


def latex(e, level=0):
    """e in LaTeX; level è la precedenza che serve intorno: 1 un addendo, 2 un fattore, 3 una base."""
    op = e[0]
    if op == "num":
        q = e[1]
        text = str(q.numerator) if q.denominator == 1 else r"\frac{%d}{%d}" % (abs(q.numerator), q.denominator)
        if q.denominator > 1 and q < 0:
            text = "-" + text
        return "(" + text + ")" if (q < 0 and level) or (q.denominator > 1 and level == 3) else text
    if op == "var":
        return e[1]
    if op == "item":
        return e[1] + "_{i}"
    if op == "sum":
        text, own = r"\sum_{i=1}^{n} " + latex(e[1], 2), 1
    elif op == "add":
        text, own = latex(e[1], 0) + "+" + latex(e[2], 1), 0
    elif op == "sub":
        text, own = latex(e[1], 0) + "-" + latex(e[2], 1.5), 0
    elif op == "mul":
        text, own = latex(e[1], 2) + r" \cdot " + latex(e[2], 2.5), 2
    elif op == "div":
        text, own = r"\frac{%s}{%s}" % (latex(e[1]), latex(e[2])), 2
    elif op == "exp":
        text, own = "e^{%s}" % latex(e[1]), 2
    elif op == "ln":
        return r"\ln(%s)" % latex(e[1]) if level < 3 else r"(\ln(%s))" % latex(e[1])
    elif op == "sqrt":
        text, own = r"\sqrt{%s}" % latex(e[1]), 2
    elif op == "abs":
        text, own = "|%s|" % latex(e[1]), 2
    elif op in ("max", "min"):
        text, own = r"\%s(%s,%s)" % (op, latex(e[1]), latex(e[2])), 2
    else:
        text, own = "%s^{%s}" % (latex(e[1], 3), latex(e[2])), 2
    return "(" + text + ")" if own < level else text


# --- La grammatica ----------------------------------------------------------


def num(q):
    return ("num", Fraction(q))


def small(r):
    """Un numero piccolo, quasi sempre intero."""
    return Fraction(r.choice([1, 1, 2, 2, 3, 4, 5])) if r.random() < 0.8 else Fraction(r.choice([1, 2, 3, 5]), r.choice([2, 3, 4]))


def affine(r, leaves):
    """Una forma affine nelle foglie."""
    out = None
    for leaf in r.sample(leaves, r.randint(1, len(leaves))):
        c = small(r) if r.random() < 0.6 else Fraction(1)
        term = leaf if c == 1 else ("mul", num(c), leaf)
        out = term if out is None else (r.choice(["add", "add", "sub"]), out, term)
    if r.random() < 0.35:
        out = (r.choice(["add", "sub"]), out, num(small(r)))
    return out


def power(r, base):
    """base elevata a un numero, intero o no."""
    p = r.choice([2, 2, 2, 3, 4, -1, -2, Fraction(3, 2), Fraction(1, 2), Fraction(1, 3), Fraction(-1, 2), Fraction(5, 2)])
    return ("pow", base, num(p))


def random_function(r, leaves, depth):
    """Un'espressione a caso di profondità depth."""
    if depth == 0:
        return affine(r, leaves)
    kind = r.random()
    if kind < 0.42:
        u = random_function(r, leaves, depth - 1)
        op = r.choice(["pow", "pow", "pow", "exp", "ln", "sqrt", "abs", "inverse", "entropy"])
        if op == "pow":
            return power(r, u)
        if op == "inverse":
            return ("div", num(small(r)), u)
        if op == "entropy":
            return ("mul", u, ("ln", u))
        return (op, u)
    a, b = random_function(r, leaves, depth - 1), random_function(r, leaves, r.randint(0, depth - 1))
    if kind < 0.75:
        if r.random() < 0.4:
            a = ("mul", num(small(r)), a)
        return (r.choice(["add", "add", "add", "sub"]), a, b)
    if kind < 0.83:
        return ("mul", a, b)
    if kind < 0.91:
        return ("div", ("pow", a, num(2)) if r.random() < 0.5 else a, b)
    return (r.choice(["max", "max", "min"]), a, b)


CLASSES = ["Convex", "Concave", "StrictlyConvex", "StrictlyConcave", "Quasiconvex", "Quasiconcave", "LogConvex", "LogConcave"]


class Problem:
    """Un enunciato: le lettere, ognuna con il suo intervallo, la condizione in più, f, la classe, il segno.

    axis[k] = (nome, basso, basso escluso, alto, alto escluso), con None per un estremo infinito.
    given = (nome, basso, alto) per il parametro, o None. wide è 1 se x è un vettore di n numeri, e
    allora n parte da least: con 0 c'è anche la somma senza termini.
    kind è "function", oppure "set" e allora l'insieme è dove f <= 0.
    """

    def __init__(self, r):
        self.wide = r.random() < 0.15
        self.least = r.choice([0, 1, 1])
        names = ["x"] if self.wide else r.choice([["x"], ["x"], ["x", "y"], ["x", "y"], ["x", "y", "z"]])
        self.axis = []
        for name in names:
            shape = r.random()
            if shape < 0.42 or (self.wide and shape < 0.5):
                box = (None, 0, None, 0)
            elif shape < 0.8 or self.wide:
                box = (Fraction(0), 1, None, 0)
            else:
                low = Fraction(r.randint(-2, 2))
                box = (low, r.randint(0, 1), None if r.random() < 0.3 else low + r.randint(1, 4), r.randint(0, 1))
            self.axis.append((name,) + box)
        leaves = [("item", "x")] if self.wide else [("var", name) for name in names]
        self.given = None
        if self.wide:
            inner = random_function(r, leaves, r.choice([0, 1, 1, 2]))
            self.f = ("sum", inner)
            if r.random() < 0.6:
                self.f = r.choice([lambda u: ("ln", u), lambda u: ("sqrt", u), lambda u: ("exp", u), lambda u: power(r, u), lambda u: ("abs", u)])(self.f)
        else:
            if r.random() < 0.25:
                self.given = ("a", Fraction(r.randint(-1, 2)), Fraction(r.randint(3, 5)))
            self.f = random_function(r, leaves, r.choice([1, 1, 2, 2, 3]))
            if self.given:
                self.f = self.with_letter(r, self.f)
        self.only = affine(r, leaves) if not self.wide and r.random() < 0.12 else None
        self.kind = "set" if r.random() < 0.15 else "function"
        self.name = r.choice(CLASSES)
        self.inside = r.random() < 0.85

    def with_letter(self, r, e):
        """e con un numero sostituito dal parametro."""
        places = []

        def visit(n, path):
            if n[0] == "num":
                places.append(path)
            for k, part in enumerate(n[1:], 1):
                if isinstance(part, tuple):
                    visit(part, path + [k])

        visit(e, [])
        if not places:
            return ("mul", ("var", "a"), e)

        def put(n, path):
            if not path:
                return ("var", "a")
            return n[:path[0]] + (put(n[path[0]], path[1:]),) + n[path[0] + 1:]

        return put(e, r.choice(places))

    def holds(self, env):
        """Il punto sta nel dominio, che è aperto o chiuso come scritto."""
        for name, low, low_open, high, high_open in self.axis:
            for x in env[name] if self.wide else [env[name]]:
                if low is not None and (x < number(low) or (low_open and x == number(low))):
                    return False
                if high is not None and (x > number(high) or (high_open and x == number(high))):
                    return False
        return self.only is None or value(self.only, env) > 0

    def domain(self):
        """Il dominio in LaTeX, e la lettera o le lettere che lo descrivono."""
        parts = []
        for _, low, low_open, high, high_open in self.axis:
            if low is None:
                parts.append(r"\mathbb{R}")
            elif low == 0 and low_open and high is None:
                parts.append(r"\mathbb{R}^{+}")
            else:
                parts.append("%s%s,%s%s" % ("(" if low_open else "[", low, r"+\infty" if high is None else high, ")" if high is None or high_open else "]"))
        names = "x" if len(self.axis) == 1 else "(" + ",".join(a[0] for a in self.axis) + ")"
        if self.wide:
            text = r"\mathbb{R}^{n}" if self.axis[0][1] is None else r"(\mathbb{R}^{+})^{n}"
        else:
            text = r" \times ".join(parts)
        return text, names

    def text(self):
        text, names = self.domain()
        bounds = [latex(self.only) + ">0"] if self.only else []
        before = ""
        if self.wide:
            before = r"\forall n \in \mathbb{N}\ (n \ge %d \implies " % self.least
        elif self.given:
            before = r"\forall a \in [%s,%s]\ " % self.given[1:]
        belongs = r" \in " if self.inside else r" \notin "
        if self.kind == "set":
            size = "n" if self.wide else len(self.axis)
            space = r"\mathbb{R}" if size == 1 else r"\mathbb{R}^{%s}" % size
            body = r"\{%s \in %s \mid %s\}%s\operatorname{ConvexSets}(%s)" % (names, text, r" \land ".join(bounds + [latex(self.f) + r" \le 0"]), belongs, space)
        else:
            if bounds:
                text = r"\{%s \in %s \mid %s\}" % (names, text, bounds[0])
            body = r"(%s \mapsto %s)%s\operatorname{%s}(%s)" % (names, latex(self.f), belongs, self.name, text)
        return before + body + (")" if self.wide else "")

    def worlds(self):
        """I valori del parametro, o le dimensioni, da provare."""
        if self.wide:
            return [{"n": n} for n in range(self.least, 4)]
        if self.given:
            low, high = self.given[1:]
            return [{"a": number(low + (high - low) * Fraction(k, 4))} for k in range(5)]
        return [{}]

    def broken(self, world, p, q, t):
        """1 se P, Q, t smentiscono l'appartenenza alla classe (dove f non è definita la smentisce anche un punto solo)."""
        middle = {}
        for name, *_ in self.axis:
            middle[name] = [(1 - t) * u + t * v for u, v in zip(p[name], q[name])] if self.wide else (1 - t) * p[name] + t * q[name]
        points = [dict(world, **p), dict(world, **q), dict(world, **middle)]
        if not all(self.holds(e) for e in points):
            return self.holds(points[0]) and self.holds(points[1]) and self.kind == "function"
        if self.kind == "set":
            # Una condizione che non è definita non vale: il punto non sta nell'insieme.
            sides = []
            for e in points:
                try:
                    sides.append(value(self.f, e))
                except Undefined:
                    sides.append(None)
            a, b, m = sides
            return a is not None and b is not None and a <= 0 and b <= 0 and (m is None or m > SMALL * (1 + abs(a) + abs(b) + abs(m)) * 10 ** 10)
        try:
            a, b, m = (value(self.f, e) for e in points)
        except Undefined:
            return True
        slack = SMALL * (1 + abs(a) + abs(b) + abs(m)) * 10 ** 10
        if self.name in ("Concave", "StrictlyConcave", "Quasiconcave"):
            a, b, m = -a, -b, -m
        if self.name in ("LogConvex", "LogConcave"):
            if min(a, b, m) <= 0:
                return True
            a, b, m = a.ln(), b.ln(), m.ln()
            if self.name == "LogConcave":
                a, b, m = -a, -b, -m
        if self.name.startswith("Quasi"):
            return m > max(a, b) + slack
        gap = (1 - t) * a + t * b - m
        return gap < -slack or (self.name.startswith("Strictly") and p != q and abs(gap) <= slack and abs(gap) < SMALL * 10 ** 12)

    def points(self, r, world, count):
        """Punti del dominio: semplici, a caso, e vicini a uno già preso."""
        out = []
        for _ in range(count * 8):
            if len(out) == count:
                break
            near = r.choice(out) if out and r.random() < 0.3 else None
            env = dict(world)
            for name, low, _, high, _ in self.axis:
                def pick(old):
                    if old is not None:
                        return old + number(Fraction(r.randint(-40, 40), 400))
                    x = Fraction(r.randint(-12, 12), r.choice([1, 2, 4])) if r.random() < 0.7 else Fraction(r.randint(-300, 300), 100)
                    if low is not None and high is None:
                        x = low + abs(x)
                    elif low is not None:
                        x = low + (high - low) * Fraction(r.randint(0, 16), 16)
                    return number(x)
                env[name] = [pick(near[name][k] if near else None) for k in range(world["n"])] if self.wide else pick(near[name] if near else None)
            try:
                if self.holds(env):
                    out.append({name: env[name] for name, *_ in self.axis})
            except (Undefined, OverflowError):
                pass
        return out

    def refuted(self, r, count=26, only=None):
        """1 se l'oracolo trova che f non sta nella classe, 0 se è verosimile che ci stia, None se non sa.

        Con un parametro conta il segno scritto: se l'enunciato dice che f sta nella classe per ogni a,
        basta un valore di a per rispondere 1; se dice che non ci sta per ogni a, ne basta uno per
        rispondere 0. only è l'unico mondo da guardare."""
        met = 0
        for world in [only] if only else self.worlds():
            points = self.points(r, world, count)
            met += len(points)
            found = False
            for i, p in enumerate(points):
                for q in points[:i + 1]:
                    try:
                        found = found or self.broken(world, p, q, r.choice([Decimal("0.5"), Decimal("0.5"), Decimal("0.25"), Decimal("0.9")]))
                    except OverflowError:
                        return None
            if found == self.inside:
                return found if met >= 4 or found else None
        return not self.inside if met >= 4 else None

    def altered(self, r):
        """Una copia con un particolare cambiato, e il numero cambiato (prima, dopo) se è un numero."""
        import copy
        other, swap = copy.copy(self), None
        what = r.random()
        if self.wide and self.least and r.random() < 0.3:
            other.least = 0
        elif what < 0.35:
            def change(e, state):
                if e[0] == "num" and r.random() < 0.5 and not state:
                    new = e[1] + r.choice([-1, 1, 1, 2]) if r.random() < 0.8 else -e[1]
                    state.append((e[1], new))
                    return num(new)
                return (e[0],) + tuple(change(p, state) if isinstance(p, tuple) else p for p in e[1:])
            state = []
            other.f = change(self.f, state)
            swap = state[0] if state else None
        elif what < 0.55:
            def change(e, state):
                if e[0] in ("add", "sub", "max", "min") and r.random() < 0.5 and not state:
                    state.append(1)
                    return ({"add": "sub", "sub": "add", "max": "min", "min": "max"}[e[0]],) + e[1:]
                return (e[0],) + tuple(change(p, state) if isinstance(p, tuple) else p for p in e[1:])
            other.f = change(self.f, [])
        elif what < 0.75:
            other.name = r.choice(CLASSES)
        elif what < 0.9:
            k = r.randrange(len(self.axis))
            name = self.axis[k][0]
            other.axis = self.axis[:k] + [(name, None, 0, None, 0) if r.random() < 0.6 else (name, Fraction(-1), 0, None, 0)] + self.axis[k + 1:]
            if self.wide:
                other.axis = [("x", None, 0, None, 0)]
        elif self.given:
            other.given = ("a", self.given[1] - r.randint(1, 3), self.given[2])
        else:
            other.only = None
        return other, swap


# --- Il programma e il verificatore -----------------------------------------


def tree_value(text):
    """Il valore di un albero in forma prefissa: numeri, +, -, *, /, neg, ^, root, ln, exp."""
    tokens = re.findall(r"[()]|[^\s()]+", text)

    def read(k):
        if tokens[k] != "(":
            return Decimal(tokens[k]), k + 1
        op, args, k = tokens[k + 1], [], k + 2
        while tokens[k] != ")":
            v, k = read(k)
            args.append(v)
        table = {"+": lambda a, b: a + b, "-": lambda a, b: a - b, "*": lambda a, b: a * b, "/": lambda a, b: a / b, "neg": lambda a: -a,
                 "^": lambda a, b: a ** b, "root": lambda n, a: a ** (1 / n), "ln": lambda a: a.ln(), "exp": lambda a: a.exp()}
        return table[op](*args), k + 1

    return read(0)[0]


def prefix_pair(text):
    """I due alberi di seguito in text."""
    depth, start, out = 0, 0, []
    for k, c in enumerate(text + " "):
        depth += (c == "(") - (c == ")")
        if c == " " and depth == 0:
            if text[start:k].strip():
                out.append(text[start:k].strip())
            start = k + 1
    return out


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


def witness(problem, block):
    """1 se i punti scritti nel certificato smentiscono davvero l'enunciato, None se la prova è di un altro tipo.

    Nel certificato il peso è quello di P."""
    if "goal 1 points" not in block:
        return None
    env, p, q, spelled = {}, {}, {}, {}
    for line in block.splitlines():
        if line.startswith("letter "):
            _, letter, name = line.split(" ", 2)
            spelled[letter] = name
        if line.startswith("value "):
            _, name, tree = line.split(" ", 2)
            env[spelled.get(name, name)] = tree_value(tree)
        if line.startswith("point "):
            _, name, trees = line.split(" ", 2)
            p[spelled.get(name, name)], q[spelled.get(name, name)] = (tree_value(t) for t in prefix_pair(trees))
    if problem.wide:
        if "n" not in env:
            return None
        env = {"n": int(env["n"])}
        p, q = ({"x": [point["x_{%d}" % (k + 1)] for k in range(env["n"])]} for point in (p, q))
    t = 1 - tree_value(re.search(r"^weight (.*)$", block, re.M).group(1))
    if problem.given and "a" not in env:
        return None
    try:
        return problem.broken(env, p, q, t)
    except OverflowError:
        return None


def main():
    if len(sys.argv) != 6:
        sys.exit(__doc__)
    program, checker, seed, count, folder = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5]
    program, checker = os.path.abspath(program), os.path.abspath(checker)
    os.makedirs(folder, exist_ok=True)
    r = random.Random(seed)
    tally = dict(bug=0, suspect=0, likely=0, proved=0, refuted=0, false=0, forged=0, stopped=0)
    log = open(os.path.join(folder, "convexity_%d.txt" % seed), "w")

    def report(kind, problem, extra=""):
        tally["bug" if kind == "BUG" else "suspect"] += 1
        print(kind, problem.text(), extra, flush=True)

    done = 0
    while done < count:
        # Un gruppo di enunciati: la metà verosimili, per quanto si riesce.
        group = []
        while len(group) < min(20, count - done):
            p = Problem(r)
            no = p.refuted(r)
            if no is None:
                continue
            if no and p.kind == "function" and r.random() < 0.75:
                for name in r.sample(CLASSES, len(CLASSES)):
                    p.name = name
                    no = p.refuted(r)
                    if no is False:
                        break
            if no and r.random() < 0.6:
                continue
            if no is not None:
                group.append((p, no if p.inside else not no, no))
        done += len(group)
        source, certs = os.path.join(folder, "convexity.tex"), os.path.join(folder, "convexity.cert")
        with open(source, "w") as f:
            f.write("\\begin{enumerate}\n" + "".join("\\item $\\displaystyle %s$\n" % p.text() for p, _, _ in group) + "\\end{enumerate}\n")
        if os.path.exists(certs):
            os.remove(certs)
        run = subprocess.run([program, "--certificates", certs, source], capture_output=True, text=True, timeout=3000)
        answers = dict((int(k), v) for k, v in re.findall(r"^ *(\d+)\. (.*)$", run.stdout, re.M))
        written = certificates(open(certs).read()) if os.path.exists(certs) else {}
        if len(answers) != len(group):
            tally["stopped"] += 1
            print("BUG the program stopped (exit %d) on %s" % (run.returncode, source), flush=True)
            os.replace(source, source + ".%d" % done)
            continue
        for k, (p, false, no) in enumerate(group, 1):
            answer, block = answers[k], written.get(p.text(), "")
            word = answer.split(":")[0].split(" by ")[0]
            log.write("%s\t%s\t%s\n" % ("false" if false else "likely", answer[:150], p.text()))
            tally["refuted" if false else "likely"] += 1
            if word.startswith("PROVED"):
                tally["proved"] += not false
                if false and p.inside:
                    report("BUG", p, answer[:120])
                elif false and not (block and witness(p, block)):
                    report("SUSPECT", p, answer[:120])
            elif word.startswith("FALSE"):
                tally["false"] += bool(false)
                real = witness(p, block) if p.inside and block else None
                letter = re.search(r"^value a (.*)$", block, re.M)
                if real is False or (not p.inside and p.refuted(r, only={"a": tree_value(letter.group(1))} if letter else None)):
                    report("BUG", p, answer[:160])
                elif not false and real is None:
                    report("SUSPECT", p, answer[:160])

            # Le falsificazioni, dal certificato di un enunciato deciso.
            if not block:
                continue
            for _ in range(4):
                other, swap = p.altered(r)
                if other.text() == p.text() or not other.inside or not p.inside:
                    continue
                if "answer true" in block:
                    if other.refuted(r) is not True:
                        continue
                    forged = [re.sub(r"^source .*$", source_line(other.text()), block, flags=re.M)]
                    if swap:
                        forged.append(re.sub(r"(?<=[ ])%s(?=[ )\n])" % re.escape(str(swap[0])), str(swap[1]) if swap[1] >= 0 else "(neg %s)" % -swap[1], forged[0]) if swap[0].denominator == 1 and swap[1].denominator == 1 else forged[0])
                        forged[1] = re.sub(r"^source .*$", source_line(other.text()), forged[1], flags=re.M).replace("version %s" % swap[1], "version 1")
                    for text in forged:
                        tally["forged"] += 1
                        if accepted(checker, folder, text):
                            with open(os.path.join(folder, "accepted_%d_%d.cert" % (seed, tally["forged"])), "w") as f:
                                f.write(text)
                            report("BUG", other, "forged certificate accepted")
                elif "goal 1 points" in block:
                    moved = re.sub(r"^point (\S+) .*$", lambda m: "point %s %d %d" % (m.group(1), r.randint(-3, 3), r.randint(-3, 3)), block, flags=re.M)
                    moved = re.sub(r"^source .*$", source_line(other.text()), moved, flags=re.M)
                    if (witness(other, moved) if other.given is None else None) is not False:
                        continue
                    tally["forged"] += 1
                    if accepted(checker, folder, moved):
                        report("BUG", other, "forged counterexample accepted")
    log.close()
    print("seed %d: %d BUG, %d SUSPECT, %d stopped; likely %d, proved %d; refuted %d, declared false %d; %d forged certificates" %
          (seed, tally["bug"], tally["suspect"], tally["stopped"], tally["likely"], tally["proved"], tally["refuted"], tally["false"], tally["forged"]))


if __name__ == "__main__":
    main()
