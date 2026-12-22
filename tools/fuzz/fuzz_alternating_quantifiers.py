"""Aritmetica lineare con quantificatori, contro quattro oracoli.

Uso: python3 -I fuzz_alternating_quantifiers.py <eseguibile> <verificatore> <seme> <quanti> <cartella> [tipo]

Si generano <quanti> enunciati per ogni tipo, o solo per il [tipo] dato. Gli
oracoli non chiamano il programma, e nessuno elimina quantificatori come lui:

  - windows: due o tre lettere su domini finiti, scritti come insiemi o con
    disuguaglianze, e una lettera senza limiti nel posto più interno, in una
    formula a caso con prodotti delle altre. Fissate le altre, la formula è
    periodica fuori da una finestra: si prova ogni valore.
  - lattices: inclusioni, uguaglianze e congruenze tra reticoli generati da
    colonne intere a caso. La verità si legge nella forma normale di Hermite.
  - mixed: disuguaglianze tra due lettere reali con una lettera intera come
    parametro, decise per ogni valore del parametro con l'eliminazione di
    Fourier e Motzkin su frazioni.
  - polynomials: congruenze tra polinomi, provate su tutti i resti, e
    disuguaglianze con polinomi crescenti, decise nei valori più piccoli.

Righe stampate: BUG se il verdetto è sbagliato, o se il verificatore da solo
accetta un certificato con la risposta o la sorgente cambiate in modo da dire il
falso. In fondo, quanti enunciati di ogni tipo sono stati decisi.
"""
from fractions import Fraction
from itertools import product as cartesian
from math import lcm
from pathlib import Path
import random
import re
import subprocess
import sys


def linear(terms, constant=0):
    """La scrittura di \\sum c x + constant, con terms una lista di coppie (coefficiente, nome)."""
    out = ""
    for c, name in terms:
        if c:
            out += ("-" if c < 0 else "+" if out else "") + ("" if abs(c) == 1 else str(abs(c))) + name
    if constant or not out:
        out += ("+" if constant >= 0 and out else "") + str(constant)
    return out


# ---------------------------------------------------------------- windows
TEX = {"=": "=", "!": "\\ne", "<": "<", "l": "\\le", ">": ">", "g": "\\ge"}
HOLDS = {"=": lambda a, b: a == b, "!": lambda a, b: a != b, "<": lambda a, b: a < b, "l": lambda a, b: a <= b, ">": lambda a, b: a > b, "g": lambda a, b: a >= b}


def atom(rng, outer, inner):
    """Un atomo: (testo, funzione dei valori, modulo). inner è la lettera senza limiti."""
    c = rng.choice([-3, -2, -1, 1, 1, 2, 3]) if rng.random() < 0.8 else 0
    name = rng.choice(outer)
    d, k = rng.choice([-2, -1, 1, 1, 2]), rng.randint(-4, 4)
    square = rng.random() < 0.25
    other = rng.choice(outer)
    term = f"{name}{other}" if square and name != other else f"{name}^{{2}}" if square else name
    if rng.random() < 0.35:
        m = rng.randint(2, 6)
        body = linear([(c, inner), (d, term)], k)
        value = lambda v, c=c, d=d, k=k, m=m: (c * v[inner] + d * v[name] * (v[other] if square else 1) + k) % m == 0
        if rng.random() < 0.3:
            return f"{m} \\nmid {body}", lambda v: not value(v), m
        return (f"{m} \\mid {body}" if rng.random() < 0.6 else f"{linear([(c, inner), (d, term)])} \\equiv {-k} \\pmod{{{m}}}"), value, m
    r = rng.choice(list(TEX))
    left, right = (linear([(c, inner), (d, term)]), str(-k)) if rng.random() < 0.5 else (linear([(c, inner)], k) if c else str(k), linear([(-d, term)]))
    return f"{left} {TEX[r]} {right}", lambda v, c=c, d=d, k=k: HOLDS[r](c * v[inner] + d * v[name] * (v[other] if square else 1) + k, 0), 1


def formula(rng, outer, inner, depth):
    """Una formula a caso: (testo, funzione, modulo comune)."""
    if depth == 0 or rng.random() < 0.2:
        text, value, m = atom(rng, outer, inner)
        return (f"\\lnot({text})", lambda v: not value(v), m) if rng.random() < 0.1 else (text, value, m)
    a, f, m = formula(rng, outer, inner, depth - 1)
    b, g, n = formula(rng, outer, inner, depth - 1)
    word = rng.choice(["\\land", "\\land", "\\lor", "\\implies", "\\iff"])
    join = {"\\land": lambda v: f(v) and g(v), "\\lor": lambda v: f(v) or g(v), "\\implies": lambda v: not f(v) or g(v), "\\iff": lambda v: f(v) == g(v)}[word]
    return f"({a}) {word} ({b})", join, lcm(m, n)


def windows(rng):
    outer = rng.sample(["a", "b", "m"], rng.randint(1, 3))
    text, value, period = formula(rng, outer, "z", rng.randint(1, 2))
    # Fuori da [-reach, reach] ogni confronto in z ha il suo valore limite: |c| \ge 1 e il resto è al più 2*16+4+4.
    reach = 45 + 2 * period
    inner = rng.choice(["\\forall", "\\exists"])
    head, evaluate = f"{inner} z \\in \\mathbb{{Z}}\\ ({text})", lambda v: (all if inner == "\\forall" else any)(value({**v, "z": z}) for z in range(-reach, reach + 1))
    for name in reversed(outer):
        low, high = (lambda p: (min(p), max(p)))([rng.randint(-4, 4), rng.randint(-4, 4)])
        kind = rng.choice(["\\forall", "\\exists"])
        if rng.random() < 0.5:
            head = f"{kind} {name} \\in \\{{{','.join(map(str, range(low, high + 1)))}\\}}\\ {head}" if rng.random() < 0.7 or high - low < 2 else f"{kind} {name} \\in \\{{{low},\\ldots,{high}\\}}\\ {head}"
        else:
            head = f"{kind} {name} \\in \\mathbb{{Z}}\\ ({low} \\le {name} \\le {high} {'\\implies' if kind == '\\forall' else '\\land'} {head})"
        evaluate = lambda v, e=evaluate, n=name, r=range(low, high + 1), q=all if kind == "\\forall" else any: q(e({**v, n: x}) for x in r)
    return head, evaluate({})


# ---------------------------------------------------------------- lattices
def hermite(columns, rows):
    """La forma normale di Hermite, per colonne, del reticolo generato: unica per ogni reticolo."""
    basis, rest = [], [list(c) for c in columns]
    for i in range(rows):
        while True:
            live = sorted((c for c in rest if c[i]), key=lambda c: abs(c[i]))
            if len(live) < 2:
                break
            for c in live[1:]:
                q = c[i] // live[0][i]
                for k in range(rows):
                    c[k] -= q * live[0][k]
        if not live:
            continue
        pivot = [x if live[0][i] > 0 else -x for x in live[0]]
        rest = [c for c in rest if c is not live[0]]
        for b in basis:
            q = b[i] // pivot[i]
            for k in range(rows):
                b[k] -= q * pivot[k]
        basis.append(pivot)
    return sorted(map(tuple, basis))


def generated(rng, names, columns, letters):
    """\\exists ... (x = ... \\land y = ...) per il reticolo generato da columns."""
    return f"\\exists {','.join(letters)} \\in \\mathbb{{Z}}\\ (" + " \\land ".join(f"{x} = {linear([(c[i], l) for c, l in zip(columns, letters)])}" for i, x in enumerate(names)) + ")"


def lattices(rng):
    rows = rng.randint(1, 3)
    names = ["x", "y", "w"][:rows]
    first = [[rng.randint(-3, 3) for _ in range(rows)] for _ in range(rng.randint(1, 3))]
    a = generated(rng, names, first, ["a", "b", "c"][: len(first)])
    space = f"\\forall {','.join(names)} \\in \\mathbb{{Z}}\\ "
    kind = rng.randrange(3)
    if kind == 0:  # tutto Z^r
        return space + a, hermite(first, rows) == hermite([[int(i == j) for i in range(rows)] for j in range(rows)], rows)
    if kind == 1:  # una congruenza
        m, c = rng.randint(2, 4), [rng.randint(0, 2) for _ in range(rows)]
        if not any(c):
            c[0] = 1
        inside = [[m * int(i == j) for i in range(rows)] for j in range(rows)] + [v for v in map(list, cartesian(range(m), repeat=rows)) if sum(p * q for p, q in zip(c, v)) % m == 0]
        b, second = f"{m} \\mid {linear(list(zip(c, names)))}", inside
    else:
        second = [list(c) for c in first]
        for _ in range(rng.randint(0, 3)):  # operazioni che non cambiano il reticolo, e qualcuna che lo cambia
            i, j = rng.randrange(len(second)), rng.randrange(len(second))
            if i != j:
                second[i] = [p + rng.choice([-1, 1]) * q for p, q in zip(second[i], second[j])]
        if rng.random() < 0.5:
            i = rng.randrange(len(second))
            second[i] = [rng.choice([1, 2]) * p + rng.choice([0, 0, 1]) for p in second[i]]
        b = generated(rng, names, second, ["p", "q", "r"][: len(second)])
    one, two, both = hermite(first, rows), hermite(second, rows), hermite(first + second, rows)
    word = rng.choice(["\\iff", "\\implies"])
    return f"{space}(({a}) {word} ({b}))", one == two if word == "\\iff" else both == two


# ---------------------------------------------------------------- mixed
def feasible(rows):
    """Se le disuguaglianze (coefficienti, termine noto, stretta), cioè \\sum c x + k \\le 0 o < 0, hanno una soluzione reale."""
    width = len(rows[0][0])
    for x in range(width):
        up, down, out = [r for r in rows if r[0][x] > 0], [r for r in rows if r[0][x] < 0], [r for r in rows if r[0][x] == 0]
        for p, n in cartesian(up, down):
            s, t = Fraction(1, 1) / p[0][x], Fraction(-1, 1) / n[0][x]
            out.append(([s * u + t * v for u, v in zip(p[0], n[0])], s * p[1] + t * n[1], p[2] or n[2]))
        rows = out
    return all(k < 0 or (k == 0 and not strict) for _, k, strict in rows)


def mixed(rng):
    """\\forall m \\in S \\forall x,y \\in \\mathbb{R} (H \\implies C), o la sua \\exists."""
    values = list(range(rng.randint(-3, 0), rng.randint(1, 3) + 1))
    rows = []
    for _ in range(rng.randint(2, 4)):
        c = [rng.randint(-2, 2), rng.randint(-2, 2)]
        if not any(c):
            c[rng.randrange(2)] = 1
        rows.append((c, rng.randint(-2, 2), rng.randint(-3, 3), rng.random() < 0.5))
    if rng.random() < 0.4 and len(rows) > 2:  # la tesi segue spesso dalle ipotesi
        (c, m, k, s), (d, n, j, t) = rows[0], rows[1]
        rows[-1] = ([-(p + q) for p, q in zip(c, d)], -(m + n), -(k + j) + rng.choice([0, 0, -1, 1]), rng.random() < 0.5)
    text = [f"{linear([(c[0], 'x'), (c[1], 'y'), (m, 'm')], k)} {'<' if strict else '\\le'} 0" for c, m, k, strict in rows]
    possible = [feasible([([Fraction(v) for v in c], Fraction(m * value + k), strict) for c, m, k, strict in rows]) for value in values]
    domain = f"m \\in \\{{{','.join(map(str, values))}\\}}"
    if rng.random() < 0.5:
        # \lnot(L \le 0) si scrive -L < 0
        c, m, k, strict = rows[-1]
        goal = f"{linear([(-c[0], 'x'), (-c[1], 'y'), (-m, 'm')], -k)} {'\\le' if strict else '<'} 0"
        return f"\\forall {domain}\\ \\forall x,y \\in \\mathbb{{R}}\\ ({' \\land '.join(text[:-1])} \\implies {goal})", not any(possible)
    return f"\\forall {domain}\\ \\exists x,y \\in \\mathbb{{R}}\\ ({' \\land '.join(text)})", all(possible)


# ---------------------------------------------------------------- polynomials
def polynomials(rng):
    names = ["a", "b"][: rng.randint(1, 2)]
    factors, k = [], rng.randint(0, 3)
    for _ in range(rng.randint(2, 4)):
        factors.append([rng.randint(0, 2) for _ in names] + [rng.randint(0, 3)])
        if not any(factors[-1][:-1]):
            factors[-1][0] = 1
    text = "".join(f"({linear(list(zip(f, names)), f[-1])})" for f in factors)

    def value(v):
        p = 1
        for f in factors:
            p *= sum(c * x for c, x in zip(f, v)) + f[-1]
        return p
    if rng.random() < 0.5:
        m = rng.choice([2, 3, 4, 6, 12, 24])
        shift = rng.choice([0, 0, 0, 1])
        domain = rng.choice(["\\mathbb{Z}", "\\mathbb{N}", "\\mathbb{N}_{0}"])
        return f"\\forall {','.join(names)} \\in {domain}\\ ({m} \\mid {text}{f'+{shift}' if shift else ''})", all((value(v) + shift) % m == 0 for v in cartesian(range(m), repeat=len(names)))
    # Un prodotto di forme non negative crescenti ha il minimo, con a+b \ge k, dove a+b = k.
    low = rng.choice([0, 1])
    least = min(value(v) for v in cartesian(range(low, low + k + 4), repeat=len(names)) if sum(v) >= k)
    bound = least + rng.choice([-1, 0, 0, 1])
    domain = "\\mathbb{N}" if low else "\\mathbb{N}_{0}"
    return f"\\forall {','.join(names)} \\in {domain}\\ ({'+'.join(names)} \\ge {k} \\implies {text} \\ge {bound})", least >= bound


KINDS = {"windows": windows, "lattices": lattices, "mixed": mixed, "polynomials": polynomials}


def verdicts(text):
    """Per ogni enunciato: True PROVED, False FALSE, None altrimenti."""
    found = re.findall(r"^\s*\d+\. (PROVED|FALSE|NOT PROVED|UNSUPPORTED|SOLVED)", text, re.M)
    return [{"PROVED": True, "FALSE": False}.get(v) for v in found]


def main():
    program, checker, seed, count, folder = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), Path(sys.argv[5])
    folder.mkdir(parents=True, exist_ok=True)
    bugs, forged, tried = 0, 0, 0
    for kind in [sys.argv[6]] if len(sys.argv) > 6 else KINDS:
        rng = random.Random(f"{kind} {seed}")
        decided, kept = [0, 0, 0], []
        for start in range(0, count, 25):
            batch = [KINDS[kind](rng) for _ in range(min(25, count - start))]
            source, certificates = folder / f"{kind}.tex", folder / f"{kind}.cert"
            source.write_text("\\begin{enumerate}\n" + "".join(rf"\item $\displaystyle {f}$" + "\n" for f, _ in batch) + "\\end{enumerate}\n")
            certificates.unlink(missing_ok=True)
            run = subprocess.run([program, "--certificates", str(certificates), str(source)], capture_output=True, text=True)
            answers = verdicts(run.stdout)
            if len(answers) != len(batch):
                print("BUG", kind, "the program answered", len(answers), "of", len(batch), "statements; exit", run.returncode)
                bugs += 1
                continue
            for (formula_, truth), answer in zip(batch, answers):
                decided[0 if answer is None else 1 if answer else 2] += 1
                if answer is None and "--open" in sys.argv:
                    print("open", truth, formula_)
                if answer is not None and answer != truth:
                    print("BUG", kind, "truth", truth, "answer", answer, formula_)
                    bugs += 1
            kept += re.findall(r"certificate linear-arithmetic\n.*?^end\n", certificates.read_text() if certificates.exists() else "", re.S | re.M)
        # Falsi: la risposta rovesciata, da sola, con altri valori delle lettere, con celle di
        # un'altra larghezza; e la sorgente di un enunciato con l'altra risposta.
        rng.shuffle(kept)
        for i, c in enumerate(kept[: 2 * count // 5]):
            answer = re.search(r"^answer (true|false)$", c, re.M).group(1)
            line = lambda t: re.search(r"^source .*\n", t, re.M).group()
            turned = re.sub(r"^answer .*$", "answer " + ("false" if answer == "true" else "true"), c, flags=re.M)
            bare = re.sub(r"^(instance|cells) .*\n", "", turned, flags=re.M)
            forgeries = [turned, bare]
            forgeries += [bare.replace(line(bare), line(bare) + extra) for extra in (f"cells {rng.randint(1, 6)}\n", "instance " + " ".join(str(rng.randint(-3, 3)) for _ in range(rng.randint(1, 3))) + "\n")]
            other = next((d for d in kept[i + 1:] if f"\nanswer {answer}\n" not in d), None)
            if other:
                forgeries.append(c.replace(line(c), line(other)))
            for f in forgeries:
                path = folder / "forged.cert"
                path.write_text(f)
                tried += 1
                if subprocess.run([checker, str(path)], capture_output=True, text=True).returncode == 0:
                    print("BUG the checker accepted a forged certificate:", f[:3000])
                    forged += 1
        print(f"{kind}: {decided[1]} proved, {decided[2]} refuted, {decided[0]} without an answer; {len(kept)} certificates")
    print(f"seed {seed}: {bugs} BUG, {forged} forged certificates accepted of {tried}")
    return 1 if bugs or forged else 0


if __name__ == "__main__":
    sys.exit(main())
