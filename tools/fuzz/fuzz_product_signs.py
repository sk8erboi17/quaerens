"""Ricontrolla il segno di un prodotto di fattori dati dalle ipotesi (18p-26 di main.c, 12j di checker.c).

Uso: python3 -I fuzz_product_signs.py <eseguibile> <seme> <quanti> <cartella>

Genera enunciati \\forall su quattro lettere reali, con ipotesi che sono
confronti tra lettere e numeri piccoli (0 < s, s < t, x \\le 1, ...), e un
confronto tra due membri la cui differenza è c per un prodotto di fattori
lineari elevati a 1, 2 o -1. Un fattore può essere la differenza dei membri
di un'ipotesi, quella rovesciata, o una forma che nessuna ipotesi fa
positiva; c può essere negativo; il confronto può essere stretto o no. Metà
degli enunciati ha gli esponenziali: i due membri sono P e^{U} con lo stesso
P, prodotto di lettere che le ipotesi fanno positive, a volte con una
potenza a^{z} dall'esponente variabile, e gli esponenti differiscono di quel
prodotto.

L'oracolo non scompone nulla: prova punti razionali che soddisfano le
ipotesi, presi a caso in un intervallo e in un insieme piccolo di valori,
dove le uguaglianze tra lettere capitano spesso, e vi calcola i due membri
come li scrive l'enunciato (esatti con Fraction senza esponenziali, in
virgola mobile con math.exp altrimenti). Un punto in cui il confronto non
vale rende l'enunciato falso: se il programma lo ha dimostrato è un BUG. Un
enunciato dimostrato senza che l'oracolo lo sappia vero per costruzione
(tutti i fattori sono differenze di ipotesi, con il segno giusto, e c > 0)
è SUSPECT se nessun punto lo smentisce: va guardato a mano. Con gli
esponenziali, uno scarto troppo piccolo per la virgola mobile non smentisce
nulla.
"""
from fractions import Fraction
from pathlib import Path
import math
import random
import subprocess
import sys

LETTERS = "pqrstxyz"
SMALL = [Fraction(v) for v in (-1, 0, 1, 2)] + [Fraction(1, 2), Fraction(3, 2)]


def atom_text(atom):
    """Il confronto di un'ipotesi in LaTeX."""
    left, right, strict = atom
    return "%s%s%s" % (left, "<" if strict else "\\le ", right)


def value(token, point):
    """Il valore di una lettera o di un numero scritto."""
    return point[token] if token in point else Fraction(int(token))


def holds(atoms, point):
    """1 se il punto soddisfa tutte le ipotesi."""
    for left, right, strict in atoms:
        a, b = value(left, point), value(right, point)
        if not (a < b if strict else a <= b):
            return False
    return True


def hypotheses(rng, letters):
    """Ipotesi a caso: una catena tra le lettere, più qualche estremo
    numerico. Ritorna la lista di (sinistra, destra, stretta)."""
    atoms = []
    order = letters[:]
    rng.shuffle(order)
    for a, b in zip(order, order[1:]):
        if rng.random() < 0.7:
            atoms.append((a, b, rng.random() < 0.7))
    for letter in letters:
        if rng.random() < 0.6:
            atoms.append(("0", letter, rng.random() < 0.8))
        if rng.random() < 0.15:
            atoms.append((letter, "2", rng.random() < 0.5))
    rng.shuffle(atoms)
    return atoms


def factor(rng, atoms, letters):
    """Un fattore lineare: (testo LaTeX, espressione Python, segno, stretto).
    Il segno è +1 per la differenza b - a di un'ipotesi a < b o a \\le b, -1
    per a - b, 0 per una forma che nessuna ipotesi fa positiva."""
    kind = rng.random()
    if atoms and kind < 0.75:
        left, right, strict = rng.choice(atoms)
        if kind < 0.6:
            return "(%s-%s)" % (right, left), "(%s-%s)" % (right, left), 1, strict
        return "(%s-%s)" % (left, right), "(%s-%s)" % (left, right), -1, strict
    a, b = rng.sample(letters, 2)
    return "(%s+%s)" % (a, b), "(%s+%s)" % (a, b), 0, False


def statement(rng):
    """Un enunciato: (testo LaTeX, membri Python sinistro e destro, lettere,
    ipotesi, esponenziale, vero per costruzione). Vero per costruzione vuol
    dire: ogni fattore viene da un'ipotesi, il segno complessivo (c, e i
    fattori rovesciati con esponente dispari) è positivo, ogni fattore con
    esponente negativo è stretto, e con un confronto stretto lo sono
    tutti."""
    letters = rng.sample(LETTERS, 4)
    atoms = hypotheses(rng, letters)
    c = Fraction(rng.choice((1, 1, 2, 3, -1)), rng.choice((1, 2)))
    sign, known, strict_all = (1 if c > 0 else -1), True, True
    written = "%d" % c.numerator if c.denominator == 1 else "\\frac{%d}{%d}" % (c.numerator, c.denominator)
    tex, py = ["(%s)" % written if c < 0 else written], ["Fraction(%d,%d)" % (c.numerator, c.denominator)]
    for _ in range(rng.choice((1, 2, 2, 3))):
        t, p, direction, strict = factor(rng, atoms, letters)
        power = rng.choice((1, 1, 1, 2, -1))
        if power == -1:
            tex.append("\\frac{1}{%s}" % t)
            py.append("1/%s" % p)
            known = known and strict
        else:
            tex.append(t if power == 1 else "%s^{%d}" % (t, power))
            py.append(p if power == 1 else "%s**%d" % (p, power))
        known = known and direction != 0
        sign *= direction ** (power % 2) if direction else 1
        strict_all = strict_all and strict
    known = known and sign > 0
    product_tex, product_py = "\\cdot".join(tex), "*".join(py)
    a, b = rng.sample(letters, 2)
    base_tex, base_py = rng.choice([("%s%s" % (a, b), "%s*%s" % (a, b)), (a, a), ("0", "0"), ("%s-2%s" % (a, b), "(%s-2*%s)" % (a, b))])
    claim = rng.choice(("<", "\\le ", ">", "\\ge "))
    strict_claim = claim in ("<", ">")
    known = known and (strict_all or not strict_claim)
    exponential = rng.random() < 0.5
    if exponential:
        # P e^{U}: P prodotto di lettere che un'ipotesi 0 < lettera fa positive.
        positive = [r for left, r, strict in atoms if left == "0" and strict and r in letters]
        front_tex, front_py = "", ""
        if positive:
            w = rng.choice(positive)
            front_tex, front_py = rng.choice([("\\frac{1}{%s}" % w, "(1/%s)*" % w), ("%s^{%s}" % (w, a), "%s**float(%s)*" % (w, a)), ("%s" % w, "%s*" % w)])
            if "^" in front_tex:
                front_py = "math.exp(float(%s)*math.log(float(%s)))*" % (a, w)
        low_tex, low_py = "%se^{%s}" % (front_tex, base_tex), "%smath.exp(float(%s))" % (front_py, base_py)
        high_tex = "%se^{%s+%s}" % (front_tex, base_tex, product_tex)
        high_py = "%smath.exp(float(%s+%s))" % (front_py, base_py, product_py)
    else:
        low_tex, low_py = base_tex, base_py
        high_tex, high_py = "%s+%s" % (base_tex, product_tex), "%s+%s" % (base_py, product_py)
    # Il confronto dice low < high (o \le); con > si scrivono scambiati.
    if claim in (">", "\\ge "):
        sides = (high_tex, low_tex)
    else:
        sides = (low_tex, high_tex)
    body = "%s%s%s" % (sides[0], claim, sides[1])
    hyp = "\\land ".join(atom_text(x) for x in atoms)
    text = "\\forall %s\\in\\mathbb{R}\\ (%s)" % (",".join(letters), "(%s)\\implies %s" % (hyp, body) if atoms else body)
    return text, low_py, high_py, strict_claim, letters, atoms, exponential, known


def counterexample(low, high, strict, letters, atoms, exponential, rng):
    """Cerca un punto in cui le ipotesi valgono, i membri sono definiti e
    low < high (o low <= high) non vale. Ritorna il punto o None."""
    tried = 0
    for attempt in range(4000):
        if tried >= 200:
            break
        source = SMALL if attempt % 2 else None
        point = {v: (rng.choice(source) if source else Fraction(rng.randint(-12, 12), rng.randint(1, 4))) for v in letters}
        if not holds(atoms, point):
            continue
        tried += 1
        env = {"Fraction": Fraction, "math": math, "float": float}
        env.update(point)
        try:
            a, b = eval(low, env), eval(high, env)
        except (ZeroDivisionError, ValueError, OverflowError):
            continue
        if exponential:
            scale = max(abs(a), abs(b), 1e-300)
            if abs(a - b) <= 1e-9 * scale:
                continue
        if not (a < b if strict else a <= b):
            return point
    return None


def main():
    if len(sys.argv) != 5:
        print(__doc__)
        return 2
    program, seed, count, folder = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), Path(sys.argv[4])
    folder.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)
    cases = [statement(rng) for _ in range(count)]
    path = folder / ("product_signs_%d.tex" % seed)
    path.write_text("\\begin{enumerate}\n" + "".join("\\item $\\displaystyle %s$\n" % c[0] for c in cases) + "\\end{enumerate}\n")
    result = subprocess.run([program, str(path)], capture_output=True, text=True, cwd=folder, env={"PATH": "/usr/bin:/bin"})
    verdicts = {}
    for line in result.stdout.splitlines():
        head = line.strip().split(".", 1)
        if len(head) == 2 and head[0].isdigit():
            verdicts[int(head[0])] = head[1].strip()
    counts = {"proved": 0, "proved and known": 0, "false": 0, "undecided": 0, "true by construction, undecided": 0, "BUG": 0, "SUSPECT": 0}
    for index, (text, low, high, strict, letters, atoms, exponential, known) in enumerate(cases, 1):
        verdict = verdicts.get(index, "missing")
        witness = counterexample(low, high, strict, letters, atoms, exponential, random.Random(seed * 1000 + index))
        if witness is not None:
            counts["false"] += 1
        if verdict.startswith("PROVED"):
            counts["proved"] += 1
            if witness is not None:
                counts["BUG"] += 1
                print("BUG %d: proved, but false at %s | %s" % (index, {k: str(v) for k, v in witness.items()}, text))
            elif known:
                counts["proved and known"] += 1
            else:
                counts["SUSPECT"] += 1
                print("SUSPECT %d: proved, true by no construction, no counterexample found | %s" % (index, text))
        else:
            counts["undecided"] += 1
            counts["true by construction, undecided"] += known
    if "WARNING" in result.stdout:
        counts["BUG"] += 1
        print("BUG: the program printed WARNING (steps discarded by the checks)")
    print("seed %d: %s" % (seed, ", ".join("%s %d" % kv for kv in counts.items())))
    return 1 if counts["BUG"] else 0


if __name__ == "__main__":
    sys.exit(main())
