"""Oracolo per la persistenza: ranghi delle inclusioni per enumerazione di catene su F2.

Uso: python3 -I tools/fuzz/fuzz_persistence.py MOTORE CHECKER SEME NUMERO CARTELLA [--compare]

L'oracolo evita la riduzione per pivot. Enumera cicli e bordi nel medesimo
spazio ambiente e ricava le molteplicità degli intervalli per differenze
dei ranghi tra tutte le coppie di stadi. Le distanze dei punti sono esatte.
"""

from fractions import Fraction
from itertools import combinations
from math import isqrt
from pathlib import Path
from statistics import median
from time import perf_counter
import csv
import random
import re
import subprocess
import sys


def span(generators):
    """Genera tutti i vettori del sottospazio per somme su F2."""
    elements = {0}
    for v in generators:
        elements |= {u ^ v for u in elements}
    return elements


def closure(facets):
    """Chiude i generatori per sottoinsiemi non vuoti."""
    return {f for facet in facets for size in range(1, len(facet) + 1)
            for f in combinations(sorted(facet), size)}


def barcode(stages, k):
    """Calcola rho(i,j) per cardinalità, poi la molteplicità di ogni barra."""
    coordinates = sorted(f for f in stages[-1] if len(f) == k + 1)
    def vector(faces):
        return sum(1 << coordinates.index(f) for f in faces)

    cycles, boundaries = [], []
    for faces in stages:
        cells = [f for f in coordinates if f in faces]
        kernel = set()
        for subset in range(1 << len(cells)):
            chain = [f for i, f in enumerate(cells) if subset & (1 << i)]
            boundary = set()
            if k:
                for f in chain:
                    boundary.symmetric_difference_update(combinations(f, k))
            if not boundary:
                kernel.add(vector(chain))
        cycles.append(kernel)
        boundaries.append(span(vector(combinations(f, k + 1)) for f in faces if len(f) == k + 2))
    def rank(i, j):
        if i < 0:
            return 0
        intersection = cycles[i] & boundaries[j]
        return len(cycles[i]).bit_length() - len(intersection).bit_length()

    bars = []
    for i in range(len(stages)):
        previous = rank(i, i) - rank(i - 1, i)
        for j in range(i + 1, len(stages)):
            current = rank(i, j) - rank(i - 1, j)
            assert previous >= current
            bars += [(i, j)] * (previous - current)
            previous = current
        bars += [(i, None)] * previous
    return bars


def scale_text(square):
    """Scrive la radice esatta del razionale ridotto."""
    a, b = square.numerator, square.denominator
    x, y = isqrt(a), isqrt(b)
    radical = x*x != a or y*y != b
    if not radical:
        a, b = x, y
    text = str(a) if b == 1 else rf"\frac{{{a}}}{{{b}}}"
    return rf"\sqrt{{{text}}}" if radical else text


def planar_events(points, subsets):
    """Helly nel piano e raggio circoscritto dei soli triangoli acuti."""
    def squared(i, j):
        return sum((x-y)**2 for x, y in zip(points[i], points[j]))
    def triple(i, j, k):
        a, b, c = sorted((squared(i, j), squared(i, k), squared(j, k)))
        if c >= a+b:
            return Fraction(c, 4)
        x, y = points[i]
        u, v = points[j]
        m, n = points[k]
        cross = (u-x)*(n-y)-(v-y)*(m-x)
        return Fraction(a*b*c, 4*cross*cross)
    radii = {}
    for face in subsets:
        if len(face) == 1:
            radii[face] = Fraction(0)
        elif len(face) == 2:
            radii[face] = Fraction(squared(*face), 4)
        else:
            radii[face] = max(triple(*t) for t in combinations(face, 3))
    events = sorted(set(radii.values()))
    return events, [{f for f, r in radii.items() if r <= t} for t in events]


def cubical_sample(rng):
    """Triangola ogni quadrato solo quando tutti e quattro i vertici sono presenti."""
    width = rng.randrange(1, 3)
    points = [(x, y) for x in range(width + 1) for y in range(2)]
    heights = [rng.randrange(-2, 4) for _ in points]
    events = sorted(set(heights))
    edges = [(i, j) for i, j in combinations(range(len(points)), 2)
             if sum(abs(a-b) for a, b in zip(points[i], points[j])) == 1]
    squares = [(2*x, 2*x+1, 2*x+2, 2*x+3) for x in range(width)]
    stages = []
    for level in events:
        active = {i for i, h in enumerate(heights) if h <= level}
        facets = [(i,) for i in active] + [e for e in edges if active.issuperset(e)]
        for a, b, c, d in squares:
            if active.issuperset((a, b, c, d)):
                facets.extend(((a, b, d), (a, c, d)))
        stages.append(closure(facets))
    cubes = ",".join(f"([{x},{x+1}],[0,1])" for x in range(width))
    source = (r"\operatorname{CubicalLowerStar}(\operatorname{CubicalComplex}(\{" + cubes
              + r"\}),\operatorname{VertexValues}(" + ",".join(map(str, heights)) + "))")
    return list(map(str, events)), stages, source


def sample(rng):
    """Genera una filtrazione simpliciale, cubicale oppure un insieme di punti euclidei."""
    n = rng.randrange(1, 5)
    field = r"\mathbb{F}_{2}"
    k = rng.randrange(3)
    known = list(range(n))
    subsets = [f for size in range(1, n + 1) for f in combinations(known, size)]
    truncated = False
    family = rng.randrange(5)
    if family == 0:
        values, stages, text = cubical_sample(rng)
    elif family <= 2:
        points = rng.sample([(i, j) for i in range(4) for j in range(4)], n)
        constructor = rng.choice(("RipsFiltration", "CechFiltration", "AlphaFiltration"))
        if constructor == "RipsFiltration":
            distances = {(i, j): sum((x-y)**2 for x, y in zip(points[i], points[j]))
                         for i, j in combinations(known, 2)}
            events = sorted({0, *distances.values()})
            stages = [{f for f in subsets if all(distances[e] <= t for e in combinations(f, 2))}
                      for t in events]
        else:
            # I due nervi convessi hanno la stessa persistenza della comune unione di dischi.
            events, stages = planar_events(points, subsets)
        values = [scale_text(t) for t in events]
        matrix = r"\begin{pmatrix}" + r"\\".join(f"{x}&{y}" for x, y in points) + r"\end{pmatrix}"
        text = rf"\operatorname{{{constructor}}}(" + matrix + ")"
    else:
        truncated = bool(rng.randrange(2))
        facets, stages, source, times = [], [], [], []
        for t in sorted(rng.randrange(-2, 5) for _ in range(rng.randrange(1, 8))):
            facets.extend(rng.sample(subsets, rng.randrange(min(3, len(subsets))+1)))
            closed = closure(facets)
            if times and times[-1] == t:
                stages[-1] = closed
            else:
                times.append(t)
                stages.append(closed)
            ordered = list(set(facets))
            rng.shuffle(ordered)
            rendered = []
            for facet in ordered:
                vertices = list(facet)
                rng.shuffle(vertices)
                rendered.append(r"\{" + ",".join(map(str, vertices)) + r"\}")
            source.append("(" + str(t) + r",\{" + ",".join(rendered) + r"\})")
        values = list(map(str, times))
        op = "TruncatedFiltration" if truncated else "Filtration"
        text = rf"\operatorname{{{op}}}(" + ",".join(source) + ")"
    bars = barcode(stages, k)
    strategy = rng.choice((None, "Clearing", "Compression", "ImplicitCohomology"))
    if strategy:
        text = rf"\operatorname{{{strategy}}}({text})"
    mode = rng.choice(("Persistence", "Persistence", "PersistenceDiagram", "PersistentBetti"))
    if mode == "PersistentBetti":
        j = rng.randrange(len(values))
        active = sum(a <= j and (b is None or j < b) for a, b in bars)
        return rf"\operatorname{{{mode}}}_{{{field}}}({k},{values[j]},{text})", str(active)
    intervals = []
    for a, b in bars:
        if truncated and b is None:
            intervals.append(rf"\operatorname{{Alive}}({values[a]},{values[-1]})")
        else:
            end = values[b] if b is not None else r"+\infty"
            opening = "[" if mode == "Persistence" else "("
            intervals.append(opening + values[a] + "," + end + ")")
    return rf"\operatorname{{{mode}}}_{{{field}}}({k},{text})", "(" + ",".join(intervals) + ")"


def compare_strategies(engine, checker, folder):
    """Confronta i costi su strisce triangolate; ogni triangolo crea e poi chiude una barra."""
    def facets(cells):
        return r"\{" + ",".join(r"\{" + ",".join(map(str, f)) + r"\}" for f in cells) + r"\}"

    def timed(args):
        samples = []
        for _ in range(3):
            start = perf_counter()
            result = subprocess.run(args, cwd=folder, capture_output=True, text=True, check=True)
            samples.append(perf_counter()-start)
        return result.stdout, median(samples)

    with (folder / "strategy-comparison.csv").open("w", newline="") as stream:
        rows = csv.writer(stream)
        rows.writerow(("cells", "strategy", "cancellations", "cleared", "certificate_bytes",
                       "engine_including_checker_seconds", "standalone_checker_seconds"))
        for width in (2, 4, 8, 16):
            triangles = [(2*j, 2*j+1, 2*j+3) for j in range(width)]
            triangles += [(2*j, 2*j+2, 2*j+3) for j in range(width)]
            closed = closure(triangles)
            vertices, edges = (sorted(f for f in closed if len(f) == k) for k in (1, 2))
            filtr = (r"\operatorname{Filtration}((0," + facets(vertices) + "),(1," + facets(edges)
                     + "),(2," + facets(triangles) + "))")
            for strategy in ("Standard", "Clearing", "Compression", "ImplicitCohomology"):
                operand = filtr if strategy == "Standard" else rf"\operatorname{{{strategy}}}({filtr})"
                q = r"\operatorname{Persistence}_{\mathbb{F}_{2}}(1," + operand + ")"
                tex = folder / f"strip-{width}-{strategy}.tex"
                cert = tex.with_suffix(".cert")
                tex.write_text(r"\begin{enumerate}" + "\n" + r"\item $\displaystyle " + q + "$\n" + r"\end{enumerate}" + "\n")
                answer, elapsed = timed([engine, "--certificates", str(cert), str(tex)])
                wanted = "(" + ",".join(["[1,2)"] * len(triangles)) + ")"
                if f"certificate checked: {wanted}\n" not in answer:
                    raise SystemExit(f"BUG or coverage loss in strip of width {width}, {strategy}")
                replay, replay_elapsed = timed([checker, str(cert)])
                if "1. ACCEPTED" not in replay:
                    raise SystemExit("incomplete strip certificate replay")
                body = cert.read_bytes()
                rows.writerow((len(closed), strategy, body.count(b"\ncancel "), body.count(b"\nclear "),
                               len(body), f"{elapsed:.6f}", f"{replay_elapsed:.6f}"))


def main():
    """Confronta tutti i risultati e modifica indipendentemente ciascun certificato."""
    if len(sys.argv) not in (6, 7) or (len(sys.argv) == 7 and sys.argv[6] != "--compare"):
        raise SystemExit("usage: fuzz_persistence.py ENGINE CHECKER SEED COUNT WORK_DIRECTORY [--compare]")
    engine, checker = (str(Path(x).resolve()) for x in sys.argv[1:3])
    seed, count = map(int, sys.argv[3:5])
    if count <= 0:
        raise SystemExit("count must be positive")
    folder = Path(sys.argv[5]).resolve()
    folder.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)
    queries = [sample(rng) for _ in range(count)]
    tex, cert = folder / "filtration.tex", folder / "filtration.cert"
    tex.write_text(r"\begin{enumerate}" + "\n" + "\n".join(r"\item $\displaystyle " + q + "$" for q, _ in queries)
                   + "\n" + r"\end{enumerate}" + "\n")
    proc = subprocess.run([engine, "--certificates", str(cert), str(tex)], cwd=folder, capture_output=True, text=True)
    (folder / "engine.log").write_text(proc.stdout + proc.stderr)
    results = re.findall(r"^\s*(\d+)\. SOLVED [^\n]*?certificate checked: (.*)$", proc.stdout, re.M)
    for i, (_, wanted) in enumerate(queries):
        if i >= len(results) or results[i] != (str(i+1), wanted):
            raise SystemExit(f"BUG or coverage loss at item {i+1}: expected {wanted}")
    checked = subprocess.run([checker, str(cert)], cwd=folder, capture_output=True, text=True)
    (folder / "checker.log").write_text(checked.stdout + checked.stderr)
    if checked.returncode or len(re.findall(r"^\s*\d+\. ACCEPTED$", checked.stdout, re.M)) != count:
        raise SystemExit("incomplete standalone replay")
    forged = []
    for block in cert.read_text().strip().split("\n\n"):
        variant = rng.randrange(5)
        if variant == 4 and "\nclear " in block:
            block = re.sub(r"\nclear \d+ \d+", "\nclear -1 -1", block, count=1)
        elif "\nwitness nonintersection " in block:
            block = re.sub(r"(\nwitness nonintersection \d+ 1\n)((?:entry [^\n]+\n)+)",
                           lambda m: m[1] + "entry 0 1 0 1\n" * m[2].count("\n"), block, count=1)
        elif variant == 4 and "\nwitness weights " in block:
            block = re.sub(r"(\nwitness weights \d+ 1\n)((?:entry [^\n]+\n)+)",
                           lambda m: m[1] + "entry 0 1 0 1\n" * m[2].count("\n"), block, count=1)
        elif variant == 0 and "\ncancel " in block:
            block = re.sub(r"\ncancel \d+", "\ncancel -1", block, count=1)
        elif variant == 1 and "\ncolumn " in block:
            block = re.sub(r"\nlow -?\d+", "\nlow 2147483647", block, count=1)
        elif variant == 2 and "\npair " in block:
            block = re.sub(r"\npair \d+ -?\d+", "\npair -1 -1", block, count=1)
        else:
            block = block.replace("\nanswer ", "\nanswer wrong", 1)
        forged.append(block)
    path = folder / "altered.cert"
    for i, block in enumerate(forged):
        path.write_text(block + "\n")
        denied = subprocess.run([checker, str(path)], cwd=folder, capture_output=True, text=True)
        if not denied.returncode or "REJECTED" not in denied.stdout:
            raise SystemExit(f"BUG or unverified mutation at item {i+1}")
    print(f"PASS: {count} persistence results, {count} standalone replays and {count} rejected mutations, seed {seed}")
    if len(sys.argv) == 7:
        compare_strategies(engine, checker, folder)
        print(f"PASS: 16 strategy comparisons, results in {folder / 'strategy-comparison.csv'}")


if __name__ == "__main__":
    main()
