#!/usr/bin/env python3
"""Fuzzing delle identità con lettere complesse (capitoli 500-504 di main.c,
capitolo 500 di checker.c).

Uso, dalla cartella del progetto, con Python 3 e la sola libreria standard:

    python3 -I tools/fuzz/fuzz_complex_identities.py PROGRAMMA VERIFICATORE CARTELLA [--seed N] [--count N]

Si inventa un'espressione come albero e la si scrive due volte, scegliendo a caso
in ogni nodo una fra le sue forme equivalenti: \\overline{ab} o \\overline{a}\\,\\overline{b},
|ab| o |a||b|, \\operatorname{Re}(a) o \\frac{a+\\overline{a}}{2}, e^{a+b} o e^{a}e^{b}. Le due
scritture uguagliate sono un'identità vera; una parte si altera, e può diventare falsa.

L'oracolo non usa le riscritture. Rilegge l'enunciato e calcola i due lati, in doppia
precisione, in molti punti scelti a caso fra quelli che rispettano le ipotesi; di
z^{n} = 1 si provano tutte le radici. Due espressioni analitiche nelle parti reali e
immaginarie che coincidono in punti generici sono uguali; una differenza in un punto
basta a smentire.

BUG, SUSPECT e i certificati alterati hanno il significato di fuzz_complex.py, di cui
si usano il lettore delle formule e il ciclo principale."""

import cmath
import itertools
import math
import random
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fuzz_complex as base

Unknown = base.Unknown
RELATION = re.compile(r"\\leq?(?![a-zA-Z])|\\geq?(?![a-zA-Z])|\\neq?(?![a-zA-Z])|<|>|=")


# ---- Le espressioni e le loro scritture ----

def tree(rng, letters, depth):
    """Un albero: una tupla con l'operazione e gli argomenti."""
    if depth == 0 or rng.random() < 0.12:
        return ("letter", rng.choice(letters)) if rng.random() < 0.75 else ("number", rng.choice(["1", "2", "3", "i", "2i", "(1+i)"]))
    kind = rng.choice(["add", "add", "sub", "mul", "mul", "mul", "bar", "abs", "square", "norm", "re", "im", "exp", "over", "sin", "cos"])
    if kind in ("exp", "sin", "cos"):
        return (kind, tree(rng, letters, min(depth - 1, 1)))
    arguments = 2 if kind in ("add", "sub", "mul", "over") else 1
    return (kind,) + tuple(tree(rng, letters, depth - 1) for _ in range(arguments))


def write(rng, t, facts, divisors):
    """Una scrittura di t. facts dà le forme equivalenti di una lettera sotto le
    ipotesi; in divisors vanno le scritture che non devono annullarsi."""
    go = lambda x: write(rng, x, facts, divisors)
    pick = rng.random()
    kind, a = t[0], t[1]
    b = t[2] if len(t) > 2 else None
    if kind == "letter":
        return rng.choice(facts.get(a, [a]))
    if kind == "number":
        return a
    if kind == "add":
        return f"({go(a)}+{go(b)})" if pick < 0.6 else f"({go(b)}+{go(a)})"
    if kind == "sub":
        return f"({go(a)}-{go(b)})" if pick < 0.7 else f"(-{go(b)}+{go(a)})"
    if kind == "mul":
        if b[0] == "add" and pick < 0.5:
            return f"({go(a)}{go(b[1])}+{go(a)}{go(b[2])})"
        return f"{go(a)}\\cdot {go(b)}" if pick < 0.75 else f"({go(b)})({go(a)})"
    if kind == "square":
        if a[0] == "add" and pick < 0.4:
            return f"({go(a[1])}^{{2}}+2{go(a[1])}{go(a[2])}+{go(a[2])}^{{2}})" if a[1][0] == a[2][0] == "letter" else f"({go(a)})({go(a)})"
        return f"({go(a)})^{{2}}" if pick < 0.7 else f"({go(a)})({go(a)})"
    if kind == "bar":
        if a[0] in ("add", "sub", "mul") and pick < 0.7:
            left, right = write(rng, ("bar", a[1]), facts, divisors), write(rng, ("bar", a[2]), facts, divisors)
            return f"({left}{ {'add': '+', 'sub': '-', 'mul': ' '}[a[0]] }{right})"
        if a[0] == "exp" and pick < 0.7:
            return write(rng, ("exp", ("bar", a[1])), facts, divisors)
        if a[0] == "bar" and pick < 0.7:
            return go(a[1])
        return f"\\overline{{{go(a)}}}"
    if kind == "abs":
        if a[0] in ("mul", "over") and pick < 0.6:
            left, right = write(rng, ("abs", a[1]), facts, divisors), write(rng, ("abs", a[2]), facts, divisors)
            if a[0] == "mul":
                return f"{left}\\cdot {right}"
            divisors.append(go(a[2]))
            return f"\\frac{{{left}}}{{{right}}}"
        if a[0] == "exp" and pick < 0.7:
            return f"e^{{{write(rng, ('re', a[1]), facts, divisors)}}}"
        if a[0] in ("bar",) and pick < 0.7:
            return write(rng, ("abs", a[1]), facts, divisors)
        return f"|{go(a)}|"
    if kind == "norm":
        return f"|{go(a)}|^{{2}}" if pick < 0.5 else f"({go(a)})({write(rng, ('bar', a), facts, divisors)})"
    if kind == "re":
        return f"\\operatorname{{Re}}({go(a)})" if pick < 0.5 else f"\\frac{{{go(a)}+{write(rng, ('bar', a), facts, divisors)}}}{{2}}"
    if kind == "im":
        return f"\\operatorname{{Im}}({go(a)})" if pick < 0.5 else f"\\frac{{{go(a)}-{write(rng, ('bar', a), facts, divisors)}}}{{2i}}"
    if kind == "exp":
        if a[0] in ("add", "sub") and pick < 0.5:
            return f"e^{{{go(a[1])}}}e^{{{'-' if a[0] == 'sub' else ''}{go(a[2])}}}"
        return f"e^{{{go(a)}}}"
    if kind == "sin":
        if a[0] == "add" and pick < 0.5:
            return f"(\\sin({go(a[1])})\\cos({go(a[2])})+\\cos({go(a[1])})\\sin({go(a[2])}))"
        return f"\\sin({go(a)})" if pick < 0.7 else f"\\frac{{e^{{i{go(a)}}}-e^{{-i{go(a)}}}}}{{2i}}"
    if kind == "cos":
        return f"\\cos({go(a)})" if pick < 0.6 else f"\\frac{{e^{{i{go(a)}}}+e^{{-i{go(a)}}}}}{{2}}"
    below = go(b)
    divisors.append(below)
    if pick < 0.6:
        return f"\\frac{{{go(a)}}}{{{below}}}"
    return f"\\frac{{{go(a)}\\cdot {write(rng, ('bar', b), facts, divisors)}}}{{{write(rng, ('norm', b), facts, divisors)}}}"


def alter(rng, text):
    """Una scrittura cambiata in un punto."""
    moves = [("\\overline", ""), ("+", "-"), ("-", "+"), ("2", "3"), ("Re", "Im"), ("Im", "Re"), ("\\cos", "\\sin"), ("i", "1"), ("|", None)]
    old, new = rng.choice([m for m in moves if m[0] in text] or [("", "2")])
    if new is None or not old:
        return rng.choice(["2", "-", "1+"]) + text
    spots = [m.start() for m in re.finditer(re.escape(old), text) if old != "i" or not re.search(r"\\[a-zA-Z]*$", text[:m.start()])]
    if not spots:
        return "1+" + text
    k = rng.choice(spots)
    if old == "\\overline":
        depth, end = 1, k + len(old) + 1
        while depth:
            depth += (text[end] == "{") - (text[end] == "}")
            end += 1
        return text[:k] + "(" + text[k + len(old) + 1:end - 1] + ")" + text[end:]
    return text[:k] + new + text[k + len(old):]


def random_statement(rng):
    letters = rng.sample(["z", "w", "u"], rng.choice([1, 2, 2]))
    real = ["t"] if rng.random() < 0.25 else []
    facts, premises, divisors = {}, [], []
    if rng.random() < 0.35:
        x = letters[0]
        premise, forms = rng.choice([
            (f"|{x}| = 1", [x, x, f"\\frac{{1}}{{\\overline{{{x}}}}}"]),
            (f"{x}^{{3}} = 1", [x, f"{x}^{{4}}", f"\\overline{{{x}^{{2}}}}"]),
            (f"{x}^{{2}} = -1", [x, f"(-{x}^{{3}})"]),
            (f"\\overline{{{x}}} = {x}", [x, f"\\overline{{{x}}}"]),
            (f"\\overline{{{x}}} = -{x}", [x, f"(-\\overline{{{x}}})"]),
            (f"{x}^{{2}}+{x}+1 = 0", [x, f"(-1-{x}^{{2}})", f"{x}^{{4}}"])])
        premises.append(premise)
        facts[x] = forms
    t = tree(rng, letters + real, rng.choice([2, 2, 3]))
    left, right = write(rng, t, facts, divisors), write(rng, t, facts, divisors)
    if rng.random() < 0.35:
        right = alter(rng, right)
    for d in dict.fromkeys(divisors):
        if re.search("[zwut]", re.sub(r"\\[a-zA-Z]+", "", d)) and rng.random() < 0.95:
            premises.append(f"{d} \\ne 0")
    head = f"\\forall {','.join(letters)} \\in \\mathbb{{C}}\\ " + (f"\\forall {','.join(real)} \\in \\mathbb{{R}}\\ " if real else "")
    claim = f"{left} = {right}"
    if rng.random() < 0.15:
        claim += f" \\land {letters[0]}+1 = 1+{letters[0]}"
    return head + (f"({' \\land '.join(premises)} \\implies {claim})" if premises else claim)


# ---- L'oracolo ----

def split(text, word):
    """text diviso a word fuori da ogni parentesi."""
    parts, depth, start, k = [], 0, 0, 0
    while k < len(text):
        depth += (text[k] in "{(") - (text[k] in "})")
        if not depth and text.startswith(word, k):
            parts.append(text[start:k])
            start = k = k + len(word)
            continue
        k += 1
    return parts + [text[start:]]


def relation(text, env):
    """(gap, size, segno) di una relazione nei valori env."""
    signs = RELATION.findall(text)
    if len(signs) != 1:
        raise Unknown("relation")
    a, b = (base.read(p, env) for p in RELATION.split(text))
    return a - b, 1 + abs(a) + abs(b), signs[0]


def values(name, premises, rng):
    """I valori da provare per una lettera complessa, secondo le ipotesi su di lei."""
    generic = [complex(rng.uniform(-1.6, 1.6), rng.uniform(-1.6, 1.6)) for _ in range(7)]
    for p in premises:
        q = re.sub(r"\s", "", p)
        if m := re.fullmatch(rf"\|{name}\|=(\d+)", q):
            return [int(m.group(1)) * cmath.exp(1j * rng.uniform(-3, 3)) for _ in range(7)]
        if m := re.fullmatch(rf"{name}\^\{{(\d)\}}=(-?\d)", q):
            n, c = int(m.group(1)), complex(int(m.group(2)))
            if n == 0:
                raise Unknown("premise")
            return [c ** (1 / n) * cmath.exp(2j * math.pi * k / n) for k in range(n)]
        if m := re.fullmatch(rf"{name}\^\{{2\}}\+{name}\+(\d)=(\d)", q):
            c = int(m.group(1)) - int(m.group(2))
            root = cmath.sqrt(1 - 4 * c)
            return [(-1 + root) / 2, (-1 - root) / 2]
        if re.fullmatch(rf"\\overline\{{{name}\}}={name}", q):
            return [complex(v.real) for v in generic]
        if re.fullmatch(rf"\\overline\{{{name}\}}=-{name}", q):
            return [1j * v.imag for v in generic]
    return generic


def truth(statement):
    """1 vero, 0 falso, None non si sa."""
    body = statement.replace("\\displaystyle", "").strip()
    letters = []
    while m := re.match(r"\\forall\s*([a-zA-Z,\s]+?)\s*\\in\s*\\mathbb\{([RC])\}\s*(?:\\ )?\s*(.*)$", body, re.S):
        letters += [(x.strip(), m.group(2)) for x in m.group(1).split(",")]
        body = m.group(3)
    premises = []
    if body.startswith("(") and len(sides := split(body[1:-1], "\\implies")) == 2:
        premises, body = split(sides[0], "\\land"), sides[1]
    claims = split(body, "\\land")
    # I punti dipendono solo dall'enunciato: lo stesso enunciato ha la stessa risposta.
    rng = random.Random(statement)
    pools = [values(x, premises, rng) if field == "C" else [complex(rng.uniform(-2, 2)) for _ in range(5)] for x, field in letters]
    points = list(itertools.product(*pools))
    rng.shuffle(points)
    tried = 0
    for point in points[:60]:
        env = {x: v for (x, _), v in zip(letters, point)}
        good = True
        for p in premises:
            try:
                gap, size, sign = relation(p, env)
            except (ZeroDivisionError, OverflowError):
                good = False   # la condizione non è definita: si cambia punto
                break
            near = abs(gap) < 1e-9 * size
            good &= near if sign == "=" else not near if sign.startswith("\\ne") else (gap.real < 0) == (sign == "<")
        if not good:
            continue
        tried += 1
        for c in claims:
            try:
                gap, size, sign = relation(c, env)
            except ZeroDivisionError:
                return None   # l'enunciato non è definito dappertutto
            if 1e-10 * size < abs(gap) < 1e-7 * size or size > 1e12:
                raise Unknown("the numbers do not decide")
            if (abs(gap) < 1e-8 * size) != (sign == "="):
                return 0
    return 1 if tried > 1 or (tried and len(points) == 1) else None


# ---- I certificati alterati ----

PLAIN_FORGE = base.forge   # main replaces base.forge with the function below


def forge(rng, certificate):
    lines = certificate.rstrip("\n").split("\n")
    where = [k for k, l in enumerate(lines) if re.match("sample|value|branch|split|case|order", l)]
    if rng.random() < 0.55 or not where:
        return PLAIN_FORGE(rng, certificate)
    k = rng.choice(where)
    word, *rest = lines[k].split()
    if word == "sample":
        if rng.random() < 0.2:
            del lines[k]
        else:
            lines[k] = f"sample {rng.choice([-2, -1, 0, 0, 1, 1, 3])} {rng.randint(1, 3)}"
    elif word == "value":
        lines[k] = rng.choice(["value -(" + " ".join(rest) + ")", "value " + " ".join(rest) + "+1", "value 1", "value 0"])
    elif word == "branch":
        del lines[k:k + 2]
    elif word == "order":
        lines.insert(k + 1, rng.choice(["void", "branch 2 z\\overline{z}\nvalue z", "branch 2 w\\overline{w}\nvalue 1"]))
    else:
        del lines[k]
    return "\n".join(lines) + "\n", base.field(certificate, "source"), base.field(certificate, "answer")


if __name__ == "__main__":
    base.random_value = base.random_parametric = random_statement
    base.truth, base.forge = truth, forge
    base.main()
