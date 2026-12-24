"""Varietà omologiche contro l'omologia dei link, calcolata su insiemi di facce.
Uso: python3 -I fuzz_manifolds.py MOTORE CHECKER SEME NUMERO CARTELLA

I complessi nascono da sfere, palle, prodotti, spazi proiettivi e sospensioni,
con suddivisioni e contrazioni che non cambiano lo spazio, e poi con facce
tolte, aggiunte o vertici identificati, che lo rovinano. L'oracolo costruisce
ogni link come insieme di insiemi e ne calcola l'omologia ridotta con le
frazioni o modulo p. Della forma d'intersezione calcola i segni su tutti i
cocicli, senza scegliere una base della coomologia.
"""

import argparse
from fractions import Fraction
import itertools
from pathlib import Path
import random
import re
import subprocess


def closure(facets):
    return {frozenset(c) for f in facets for k in range(1, len(f) + 1) for c in itertools.combinations(sorted(f), k)}


def reduce_rows(rows, p):
    """Le righe a scala {pivot: riga}, su Q se p è zero."""
    steps = {}
    for row in rows:
        row = {k: v.numerator * pow(v.denominator, -1, p) % p if p else Fraction(v) for k, v in row.items()}
        row = {k: v for k, v in row.items() if v}
        while row:
            k = min(row)
            if k not in steps:
                inverse = pow(row[k], -1, p) if p else 1 / row[k]
                steps[k] = {a: b * inverse % p if p else b * inverse for a, b in row.items()}
                break
            factor = row[k]
            for a, b in steps[k].items():
                value = row.get(a, 0) - factor * b
                value = value % p if p else value
                if value:
                    row[a] = value
                else:
                    row.pop(a, None)
    return steps


def boundary(face):
    return {tuple(sorted(face - {v})): (-1) ** i for i, v in enumerate(sorted(face))}


def betti(faces, p):
    """Betti ridotti dal grado -1 in su; l'insieme vuoto dà [1]."""
    top = max(map(len, faces), default=0)
    count = [1] + [sum(len(f) == k for f in faces) for k in range(1, top + 1)]
    rank = [0] + [len(reduce_rows([boundary(f) for f in faces if len(f) == k], p)) for k in range(1, top + 1)] + [0]
    return [count[k] - rank[k] - rank[k + 1] for k in range(top + 1)]


def link_kind(faces, s, n, p):
    """1 per la sfera di dimensione n-dim(s)-1, 0 per un punto, -1 altrimenti."""
    numbers = betti({f - s for f in faces if s < f}, p)
    place = n - len(s) + 1
    if not any(numbers):
        return 0
    return 1 if sum(numbers) == 1 and place < len(numbers) and numbers[place] else -1


def parts(faces):
    """Numero di componenti connesse."""
    label = {v: v for f in faces for v in f}
    for f in faces:
        for a, b in itertools.combinations(f, 2):
            label = {v: label[a] if x == label[b] else x for v, x in label.items()}
    return len(set(label.values()))


def orientation(faces, n):
    """Facce massime in ordine, segni o None, facce massime intorno a ogni faccia di dimensione n-1."""
    top = sorted((f for f in faces if len(f) == n + 1), key=sorted)
    around = {}
    for f in top:
        for v in f:
            around.setdefault(f - {v}, []).append((f, (-1) ** sorted(f).index(v)))
    sign, consistent = {}, True
    for start in top:
        if start in sign:
            continue
        sign[start], queue = 1, [start]
        while queue and n:
            f = queue.pop()
            for v in f:
                near = around[f - {v}]
                if len(near) != 2:
                    continue
                (a, x), (b, y) = near if near[0][0] == f else near[::-1]
                want = -sign[f] * x * y
                if b not in sign:
                    sign[b] = want
                    queue.append(b)
                consistent &= sign[b] == want
    return top, sign if consistent else None, around


def invariants(facets, p):
    """La cinquina, o None se il complesso non è una varietà omologica."""
    faces = closure(facets)
    n = max(map(len, faces)) - 1
    top, sign, around = orientation(faces, n)
    border = closure([f for f, near in around.items() if len(near) == 1]) if n else set()
    for s in faces:
        if link_kind(faces, s, n, p) != (0 if s in border else 1) or (s in border and link_kind(border, s, n - 1, p) != 1):
            return None
    return n, parts(faces), int(sign is not None), parts(border), sum((-1) ** (len(f) - 1) for f in faces)


def cycle(facets, p):
    """I segni delle facce massime, o None se non sono un ciclo che genera gli altri."""
    faces = closure(facets)
    n = max(map(len, faces)) - 1
    # Un punto è una varietà chiusa di dimensione zero, e il suo ciclo è 1; con due punti H_0 non ha un solo generatore.
    if not n:
        return [1] if len(faces) == 1 else None
    top, sign, around = orientation(faces, n)
    if closure(top) != faces or any(len(near) != 2 for near in around.values()):
        return None
    reached, queue = {top[0]}, [top[0]]
    while queue:
        f = queue.pop()
        for v in f:
            for g, _ in around[f - {v}]:
                if g not in reached:
                    reached.add(g)
                    queue.append(g)
    if len(reached) < len(top) or (sign is None and p != 2):
        return None
    return [1 if p == 2 else sign[f] % p if p else sign[f] for f in top]


def cocycles(faces, k, p):
    """Una base dei cocicli di grado k, come dizionari sulle facce."""
    low = sorted(tuple(sorted(f)) for f in faces if len(f) == k + 1)
    steps = reduce_rows([boundary(f) for f in faces if len(f) == k + 2], p)
    for a in sorted(steps, reverse=True):
        for b in steps:
            if b != a and a in steps[b]:
                factor = steps[b][a]
                for c, value in steps[a].items():
                    rest = steps[b].get(c, 0) - factor * value
                    steps[b][c] = rest % p if p else rest
    out = []
    for free in low:
        if free not in steps:
            out.append({free: 1, **{a: -row[free] % p if p else -row[free] for a, row in steps.items() if row.get(free)}})
    return out


def intersection(facets, k, p):
    """L'accoppiamento su tutti i cocicli di gradi k e n-k: i cobordi danno righe e colonne nulle."""
    faces = closure(facets)
    n = max(map(len, faces)) - 1
    weight = cycle(facets, p)
    top = sorted((sorted(f) for f in faces if len(f) == n + 1))
    rows = []
    for a in cocycles(faces, k, p):
        value = {}
        for sign, f in zip(weight, top):
            back = tuple(f[k:])
            value[back] = value.get(back, 0) + sign * a.get(tuple(f[:k + 1]), 0)
        rows.append([sum(value.get(f, 0) * x for f, x in b.items()) % p if p else sum(value.get(f, 0) * x for f, x in b.items()) for b in cocycles(faces, n - k, p)])
    return rows


def inertia(form):
    """Segni di una forma simmetrica razionale, per completamento dei quadrati."""
    form, count = [[Fraction(x) for x in row] for row in form], [0, 0]
    while any(any(row) for row in form):
        i = next((i for i in range(len(form)) if form[i][i]), None)
        if i is None:
            i, j = next((i, j) for i in range(len(form)) for j in range(len(form)) if form[i][j])
            form[i] = [x + y for x, y in zip(form[i], form[j])]
            for row in form:
                row[i] += row[j]
        pivot = form[i][i]
        count[pivot < 0] += 1
        form = [[form[a][b] - form[a][i] * form[i][b] / pivot for b in range(len(form)) if b != i] for a in range(len(form)) if a != i]
    return tuple(count)


# Triangolazioni di partenza, come liste di facce massime.

def sphere(n):
    return [set(range(n + 2)) - {v} for v in range(n + 2)]


def product(first, second):
    """Prodotto a scala: una faccia per ogni cammino crescente fra due facce massime."""
    out = []
    for f in first:
        for g in second:
            f1, g1 = sorted(f), sorted(g)
            steps = len(f1) + len(g1) - 2
            for ups in itertools.combinations(range(steps), len(f1) - 1):
                i = 0
                path = [(f1[0], g1[0])]
                for s in range(steps):
                    i += s in ups
                    path.append((f1[i], g1[s + 1 - i]))
                out.append(set(path))
    return rename(out)


def projective(n):
    """Spazio proiettivo: suddivisione baricentrica del bordo del cubo croce, a meno dell'antipodo."""
    cells = [s for s in itertools.product((-1, 0, 1), repeat=n + 1) if any(s)]
    chains = [[c] for c in cells if sum(map(abs, c)) == 1]
    for size in range(2, n + 2):
        chains = [c + [d] for c in chains for d in cells if sum(map(abs, d)) == size and all(x in (0, y) for x, y in zip(c[-1], d))]
    return rename([set(max(s, tuple(-x for x in s)) for s in c) for c in chains])


def rename(facets, rng=None):
    """Vertici numerati da zero, in ordine o a caso, senza facce ripetute o contenute in altre."""
    names = sorted({v for f in facets for v in f})
    if rng:
        rng.shuffle(names)
    place = {v: k for k, v in enumerate(names)}
    unique = {frozenset(place[v] for v in f) for f in facets}
    return [set(f) for f in sorted(unique, key=sorted) if not any(f < g for g in unique)]


def contract(facets, rng, least):
    """Contrae spigoli dove il link comune lo permette, finché restano più di least vertici."""
    facets = [frozenset(f) for f in facets]
    while len(set().union(*facets)) > least:
        faces = closure(facets)
        link = lambda s: {f - s for f in faces if s < f}
        edges = sorted((tuple(sorted(f)) for f in faces if len(f) == 2))
        rng.shuffle(edges)
        for a, b in edges:
            if link(frozenset([a])) & link(frozenset([b])) == link(frozenset([a, b])):
                facets = [frozenset(a if v == b else v for v in f) for f in facets if not {a, b} <= f]
                break
        else:
            break
    return rename(facets)


def subdivide(facets, rng):
    """Suddivisione stellare in una faccia scelta a caso."""
    face = rng.choice(sorted(map(sorted, closure(facets))))
    new = max(v for f in facets for v in f) + 1
    out = [f for f in facets if not set(face) <= f]
    return out + [f - {v} | {new} for f in facets if set(face) <= f for v in face]


def space(rng, base):
    """Uno spazio della lista, trasformato, e a volte rovinato."""
    facets = [set(f) for f in rng.choice(base)]
    if rng.random() < 0.2 and max(map(len, facets)) < 5:
        a = max(v for f in facets for v in f) + 1
        facets = [f | {a} for f in facets] + ([f | {a + 1} for f in facets] if rng.random() < 0.6 else [])
    for _ in range(rng.randrange(3)):
        facets = subdivide(facets, rng)
    harm = rng.random()
    if harm < 0.35 and len(facets) > 1:
        facets.remove(rng.choice(facets))
        if rng.random() < 0.3 and len(facets) > 1:
            facets.remove(rng.choice(facets))
    elif harm < 0.45 and len(set().union(*facets)) > 1:
        a, b = rng.sample(sorted({v for f in facets for v in f}), 2)
        facets = [{a if v == b else v for v in f} for f in facets]
    elif harm < 0.55:
        facets.append(set(rng.sample(range(max(v for f in facets for v in f) + 2), min(3, len(facets[0])))))
    elif harm < 0.6:
        far = max(v for f in facets for v in f) + 1
        facets += [{v + far for v in f} for f in sphere(len(facets[0]) - 1)]
    return rename(facets, rng)


def show_set(items):
    return r"\{" + ",".join(items) + r"\}"


def determinant_rank(matrix, p):
    return len(reduce_rows([dict(enumerate(row)) for row in matrix], p))


def read_matrix(text):
    """Le righe di una matrice di numeri scritta dal motore, vuota se ha una dimensione nulla."""
    body = re.fullmatch(r"\\begin\{pmatrix\}(.*)\\end\{pmatrix\}", text)
    if not body:
        return []
    value = lambda x: Fraction(*map(int, re.findall(r"-?\d+", x)))
    return [[value(x) for x in row.split("&")] for row in body.group(1).split(r"\\")]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("engine", type=Path)
    parser.add_argument("checker", type=Path)
    parser.add_argument("seed", type=int)
    parser.add_argument("count", type=int)
    parser.add_argument("work", type=Path)
    args = parser.parse_args()
    work = args.work.resolve()
    repo = Path(__file__).resolve().parents[2]
    if args.count < 1 or work == repo or repo in work.parents:
        parser.error("use a positive count and an output directory outside the repository")
    work.mkdir(parents=True, exist_ok=True)
    rng = random.Random(args.seed)
    torus = contract(product(sphere(1), sphere(1)), rng, 7)
    base = [sphere(n) for n in range(5)] + [[set(range(n + 1))] for n in range(5)] + [
        torus, contract(projective(2), rng, 6), contract(product(sphere(2), sphere(1)), rng, 10), contract(product(sphere(1), [{0, 1}]), rng, 5),
        contract(product([{0, 1, 2}], sphere(1)), rng, 7), contract(projective(3), rng, 11), contract(product(sphere(2), [{0, 1}]), rng, 8),
        contract(product(sphere(2), sphere(2)), rng, 9)]
    questions, wanted = [], []
    while len(questions) < args.count:
        # Le etichette si ordinano come testo, come dice il manuale: 10 viene prima di 2.
        facets = [set(map(str, f)) for f in space(rng, base)]
        if len(facets) > 90:
            continue
        listed = show_set([show_set(sorted(f)) for f in facets])
        n, p = max(map(len, facets)) - 1, rng.choice([0, 0, 2, 3, 5])
        field = r"\mathbb{F}_{%d}" % p if p else r"\mathbb{Q}"
        value = invariants(facets, p)
        closed = value and value[1] == 1 and not value[3] and (value[2] or p == 2)
        kind = rng.randrange(5)
        if kind < 2 or (kind == 3 and (n % 4 or p or not closed)):
            questions.append(r"\operatorname{ManifoldInvariants}_{%s}(%s)" % (field, listed))
            wanted.append(("text", r"\varnothing" if value is None else "(%d,%d,%d,%d,%d)" % value))
            if rng.random() < 0.5:
                claim = value
                if rng.random() < 0.6:
                    claim = tuple(x + rng.choice([0, 0, 1]) for x in value or (n, 1, 1, 0, 0)) if rng.random() < 0.8 else None
                questions[-1] += "=" + (r"\varnothing" if claim is None else "(%d,%d,%d,%d,%d)" % claim)
                wanted[-1] = ("claim", claim == value)
        elif n == 2 and kind > 1:
            continue
        elif kind == 2:
            ring, q = rng.choice([(r"\mathbb{Z}", 0), (field, p)])
            sign = cycle(facets, q)
            questions.append(r"\operatorname{FundamentalCycle}_{%s}(%s)" % (ring, listed))
            wanted.append(("none", 0) if sign is None else ("text", r"\begin{pmatrix}" + r"\\".join(map(str, sign)) + r"\end{pmatrix}"))
        elif kind == 3:
            questions.append(r"\operatorname{IntersectionInertia}(%s)" % listed)
            wanted.append(("text", "(%d,%d)" % inertia(intersection(facets, n // 2, 0))))
        else:
            k = rng.randrange(n + 1)
            questions.append(r"\operatorname{PoincarePairing}_{%s}(%d,%s)" % (field, k, listed))
            wanted.append(("rank", determinant_rank(intersection(facets, k, p), p), p) if closed else ("none", 0))

    tex, cert, bad = work / "spaces.tex", work / "spaces.cert", work / "forged.cert"
    tex.write_text(r"\begin{enumerate}" + "\n" + "".join(r"\item $\displaystyle " + q + "$\n" for q in questions) + r"\end{enumerate}" + "\n")
    result = subprocess.run([args.engine.resolve(), "--certificates", cert, tex], cwd=work, text=True, capture_output=True)
    (work / "engine.log").write_text(result.stdout + result.stderr)
    results = re.findall(r"^\s*(\d+)\. (NOT PROVED|UNSUPPORTED|PROVED|FALSE|SOLVED)([^\n]*)", result.stdout, re.M)
    if len(results) != len(questions):
        raise SystemExit(f"Incomplete output: {len(results)} of {len(questions)}")
    errors = decided = 0
    for i, (question, want, (index, verdict, tail)) in enumerate(zip(questions, wanted, results), 1):
        got = re.sub(r"\s*\\\\\s*", r"\\\\", tail.split("checked: ")[-1].strip())
        decided += verdict in ("PROVED", "FALSE", "SOLVED")
        if want[0] == "none":
            good = verdict in ("NOT PROVED", "UNSUPPORTED")
        elif want[0] == "claim":
            good = verdict == ("PROVED" if want[1] else "FALSE")
        elif want[0] == "text":
            good = verdict == "SOLVED" and got == want[1]
        else:
            matrix = read_matrix(got)
            good = verdict == "SOLVED" and len(matrix) == want[1] and all(len(row) == want[1] for row in matrix) and determinant_rank(matrix, want[2]) == want[1]
        if int(index) != i or not good:
            print(f"BUG {i} {question}: got {verdict} {tail}, wanted {want}")
            errors += 1
    replayed = subprocess.run([args.checker.resolve(), cert], cwd=work, text=True, capture_output=True)
    accepted = len(re.findall(r"^\s*\d+\. ACCEPTED$", replayed.stdout, re.M))
    if replayed.returncode or accepted != decided:
        raise SystemExit(f"Standalone checked {accepted} certificates, expected {decided}")

    # Falsi: un numero cambiato nella risposta, una faccia tolta, un coefficiente di un testimone cambiato.
    forged = []
    for text in re.findall(r"^certificate homology-manifold\n.*?^end\n", cert.read_text(), re.M | re.S):
        head, answer, tail = re.fullmatch(r"(.*^answer )([^\n]*)(\n.*)", text, re.M | re.S).groups()
        digits = [m for m in re.finditer(r"\d+", answer) if answer[:m.start()][-6:] != "matrix"]
        if answer == r"\varnothing":
            forged.append(head + "(2,1,1,0,2)" + tail)
        elif digits and not answer.startswith("0_"):
            m = rng.choice(digits)
            forged.append(head + answer[:m.start()] + str(int(m.group()) + 1) + answer[m.end():] + tail)
        lines = text.splitlines(True)
        places = [k for k, line in enumerate(lines) if line.startswith("face ")]
        forged.append("".join(lines[:places[-1]] + lines[places[-1] + 1:]))
        entries = [k for k, line in enumerate(lines) if re.fullmatch(r"entry -?\d+ 1 0 1\n", line)]
        if entries:
            k = rng.choice(entries)
            forged.append("".join(lines[:k] + ["entry %d 1 0 1\n" % (int(lines[k].split()[1]) + 1)] + lines[k + 1:]))
    bad.write_text("".join(forged))
    replayed = subprocess.run([args.checker.resolve(), bad], cwd=work, text=True, capture_output=True)
    (work / "forged.log").write_text(replayed.stdout + replayed.stderr)
    rejected = len(re.findall(r"^\s*\d+\. REJECTED", replayed.stdout, re.M))
    if rejected != len(forged):
        print(f"BUG the checker rejected {rejected} of {len(forged)} forged certificates")
        errors += 1
    print(f"Seed {args.seed}: {len(questions)} requests, {accepted} certificates, {rejected} forgeries rejected, {errors} discrepancies")
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(main())
