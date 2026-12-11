"""Oracolo esaustivo per l'omologia ordinaria su piccoli campi primi.

Uso: python3 -I tools/fuzz/fuzz_simplicial.py MOTORE CHECKER SEME NUMERO CARTELLA

L'oracolo enumera i vettori dell'immagine di ciascun bordo. Il numero di
vettori distinti è p^r, dove r è il rango. Le basi sono ricavate provando
tutti i sottoinsiemi dei vertici, indipendentemente dal certificato.
"""

from itertools import combinations
from math import gcd
from pathlib import Path
import random
import re
import subprocess
import sys


def invariants(generators, prime):
    """Calcola i Betti in ogni grado e la caratteristica di Eulero."""
    vertices = sorted(set().union(*generators)) if generators else []
    levels = []
    for width in range(1, len(vertices) + 1):
        faces = [f for f in combinations(vertices, width)
                 if any(set(f) <= g for g in generators)]
        if not faces:
            break
        levels.append(faces)
    ranks = [0]
    images = []
    for rows, columns in zip(levels, levels[1:]):
        span = {tuple(0 for _ in rows)}
        for column in columns:
            boundary = [0] * len(rows)
            for i in range(len(column)):
                face = column[:i] + column[i + 1:]
                boundary[rows.index(face)] = (-1) ** i
            span = {tuple((x + coefficient * b) % prime for x, b in zip(vector, boundary))
                    for vector in span for coefficient in range(prime)}
        rank = 0
        while prime ** rank < len(span):
            rank += 1
        assert prime ** rank == len(span)
        ranks.append(rank)
        images.append(span)
    ranks.append(0)
    betti = [len(faces) - ranks[k] - ranks[k + 1] for k, faces in enumerate(levels)]
    euler = sum((-1) ** k * len(faces) for k, faces in enumerate(levels))
    assert euler == sum((-1) ** k * b for k, b in enumerate(betti))
    return betti, euler, ranks, levels, images


def complex_expression(rng):
    """Genera un'espressione e calcola il suo insieme di facce come insieme Python."""
    def sample():
        facets = [rng.sample(range(5), rng.randrange(4)) for _ in range(rng.randrange(6))]
        rendered = [r"\{" + ",".join(map(str, f)) + r"\}" for f in facets]
        expr = r"\{" + ",".join(rendered) + r"\}"
        faces = {frozenset(f) for n in range(1, 4) for f in combinations(range(5), n)
                 if any(set(f) <= set(g) for g in facets)}
        return expr, faces

    expr, faces = sample()
    for _ in range(rng.randrange(3)):
        operation = rng.choice(("SimplicialUnion", "SimplicialIntersection", "Subcomplex", "Skeleton", "Star", "Link"))
        if operation in ("SimplicialUnion", "SimplicialIntersection"):
            right, others = sample()
            args = expr + "," + right
            faces = faces | others if operation == "SimplicialUnion" else faces & others
        elif operation == "Subcomplex":
            vertex = min(min(f) for f in faces) if faces else None
            left = r"\{\{" + str(vertex) + r"\}\}" if faces else r"\{\}"
            args = left + "," + expr
            faces = {frozenset((vertex,))} if faces else set()
        elif operation == "Skeleton":
            k = rng.randrange(3)
            args = str(k) + "," + expr
            faces = {f for f in faces if len(f) <= k+1}
        else:
            centers = sorted(tuple(sorted(f)) for f in faces)
            center = rng.choice([()] + centers)
            args = r"\{" + ",".join(map(str, center)) + r"\}," + expr
            base = set(center)
            faces = {f for f in faces if f | base in faces and
                     (operation == "Star" or not f & base)}
        expr = rf"\operatorname{{{operation}}}({args})"
    return expr, faces


def integral_query(rng):
    """Oracolo per reticoli: divisori determinantali oppure nucleo primitivo di una riga."""
    def matrix(rows):
        return r"\begin{pmatrix}" + r"\\".join("&".join(map(str, row)) for row in rows) + r"\end{pmatrix}"

    if rng.randrange(2):
        a, b, c, d = (rng.randrange(-5, 6) for _ in range(4))
        divisor = gcd(a, b, c, d)
        determinant = abs(a*d - b*c)
        orders = ([divisor] if divisor else []) + ([determinant//divisor] if determinant else [])
        free = 2 - len(orders)
        source = "0," + r"0_{0\times 2}," + matrix([[a,b],[c,d]])
    else:
        a, b = rng.randrange(1, 7), rng.randrange(-8, 9)
        divisor = gcd(a,b)
        direction = (-b//divisor, a//divisor)
        factors = [rng.randrange(-8, 9) for _ in range(rng.randrange(1,4))]
        index = gcd(*factors)
        orders = [index] if index else []
        free = int(not index)
        columns = [[x*c for c in factors] for x in direction]
        source = "1," + matrix([[a,b]]) + "," + matrix(columns)
    integers = r"\mathbb{Z}"
    parts = [integers + ("^{" + str(free) + "}" if free > 1 else "")] if free else []
    parts += [integers + "/" + str(n) + integers for n in orders if n > 1]
    answer = r"\oplus".join(parts) or r"\{0\}"
    query = r"\operatorname{Homology}_{\mathbb{Z}}(1,\operatorname{ChainComplex}(" + source + "))"
    return query, answer


def pixel_query(rng):
    """Conta componenti e buchi di un'immagine tramite le adiacenze nel piano."""
    pixels = {(i, j) for i in range(3) for j in range(3) if rng.randrange(2)}
    def parts(points, neighbours):
        unseen = set(points)
        count = 0
        while unseen:
            stack = [unseen.pop()]
            count += 1
            while stack:
                x, y = stack.pop()
                for dx, dy in neighbours:
                    other = (x+dx, y+dy)
                    if other in unseen:
                        unseen.remove(other)
                        stack.append(other)
        return count
    cross = ((0, 1), (0, -1), (-1, 0), (1, 0))
    diagonal = cross + ((1, 1), (1, -1), (-1, 1), (-1, -1))
    outside = {(i, j) for i in range(-1, 4) for j in range(-1, 4)} - pixels
    connected = parts(pixels, diagonal)
    holes = parts(outside, cross) - 1
    cells = sorted(pixels)
    rng.shuffle(cells)
    data = r"\{" + ",".join(f"([{i},{i+1}],[{j},{j+1}])" for i, j in cells) + r"\}"
    field = rng.choice((r"\mathbb{Q}", r"\mathbb{F}_{2}", r"\mathbb{F}_{3}"))
    query = rf"\operatorname{{Betti}}_{{{field}}}(\operatorname{{CubicalComplex}}({data}))"
    return query, f"({connected},{holes},0)" if cells else "()"


def map_query(rng, field, prime):
    """Segue i giri sul triangolo orientato o enumera gli stati dei quadrati di catena."""
    def matrix(x):
        return r"\begin{pmatrix}" + str(x) + r"\end{pmatrix}"

    if rng.randrange(2):
        circle = r"\{\{0,1\},\{1,2\},\{2,0\}\}"
        def choose():
            images = [rng.randrange(3) for _ in range(3)]
            pairs = [(v, images[v]) for v in range(3)]
            rng.shuffle(pairs)
            table = ",".join(f"({a},{b})" for a, b in pairs)
            return images, r"\operatorname{VertexMap}(\{" + table + r"\})"

        image, term = choose()
        if rng.randrange(2):
            after, other = choose()
            image = [after[i] for i in image]
            term = rf"\operatorname{{ComposeMaps}}({circle},{term},{other})"
        winding = sum((0, 1, -1)[(image[(v+1)%3]-image[v])%3] for v in range(3))
        assert winding%3 == 0
        query = rf"\operatorname{{InducedMap}}_{{{field}}}(1,{circle},{circle},{term})"
        return query, "SOLVED", matrix(winding//3%prime)
    a, b, f, g = (rng.randrange(-5, 6) for _ in range(4))
    src = r"\operatorname{ChainComplex}(1," + matrix(a) + ")"
    dst = r"\operatorname{ChainComplex}(1," + matrix(b) + ")"
    term = r"\operatorname{GradedMap}(" + matrix(f) + "," + matrix(g) + ")"
    truth = all((b*(g*x)-f*(a*x))%prime == 0 for x in range(prime))
    query = rf"\operatorname{{IsChainMap}}_{{{field}}}({src},{dst},{term})"
    return query, "PROVED" if truth else "FALSE", None


def main():
    """Scrive richieste con verdetto noto e rigioca ogni certificato."""
    if len(sys.argv) != 6:
        raise SystemExit("usage: fuzz_simplicial.py ENGINE CHECKER SEED COUNT WORK_DIRECTORY")
    engine, checker = (str(Path(arg).resolve()) for arg in sys.argv[1:3])
    seed, count = map(int, sys.argv[3:5])
    directory = Path(sys.argv[5]).resolve()
    directory.mkdir(parents=True, exist_ok=True)
    if count <= 0:
        raise SystemExit("count must be positive")
    rng = random.Random(seed)
    queries, expected, values = [], [], {}
    for _ in range(count):
        prime = rng.choice((2, 3))
        complex_text, faces = complex_expression(rng)
        betti, euler, ranks, levels, images = invariants(faces, prime)
        degree = rng.randrange(6)
        operation = rng.randrange(5)
        field = rf"\mathbb{{F}}_{{{prime}}}"
        wrong = rng.randrange(2)
        if rng.randrange(6) == 0:
            query, values[len(expected)] = pixel_query(rng)
            queries.append(r"\item $\displaystyle " + query + "$")
            expected.append("SOLVED")
            continue
        if rng.randrange(5) == 0:
            query, verdict, answer = map_query(rng, field, prime)
            if answer is not None:
                values[len(expected)] = answer
            queries.append(r"\item $\displaystyle " + query + "$")
            expected.append(verdict)
            continue
        if rng.randrange(6) == 0:
            second_text, second_faces = complex_expression(rng)
            union_betti, *_ = invariants(faces | second_faces, prime)
            query = rf"\operatorname{{MayerVietorisBetti}}_{{{field}}}({degree},{complex_text},{second_text})"
            values[len(expected)] = str(union_betti[degree] if degree < len(union_betti) else 0)
            queries.append(r"\item $\displaystyle " + query + "$")
            expected.append("SOLVED")
            continue
        if rng.randrange(4) == 0:
            query, values[len(expected)] = integral_query(rng)
            queries.append(r"\item $\displaystyle " + query + "$")
            expected.append("SOLVED")
            continue
        if operation == 0:
            claim = betti[degree] if degree < len(betti) else 0
            query = rf"\operatorname{{Betti}}_{{{field}}}({degree},{complex_text})={claim + wrong}"
        elif operation == 1:
            query = rf"\operatorname{{EulerCharacteristic}}({complex_text})={euler + wrong}"
        elif operation == 2:
            claim = ranks[degree] if degree < len(ranks) else 0
            query = rf"\operatorname{{BoundaryRank}}_{{{field}}}({degree},{complex_text})={claim + wrong}"
        elif operation == 3 and betti:
            written = betti.copy()
            written[rng.randrange(len(written))] += wrong
            value = "(" + ",".join(map(str, written)) + ")"
            query = rf"\operatorname{{Betti}}_{{{field}}}({complex_text})={value}"
        else:
            edges = levels[1] if len(levels) > 1 else []
            boundary_image = images[1] if len(images) > 1 else {tuple(0 for _ in edges)}
            vector = list(rng.choice(sorted(boundary_image)))
            if levels and rng.randrange(2):
                triangles = [tr for tr in combinations([v[0] for v in levels[0]], 3)
                             if all(edge in edges for edge in combinations(tr, 2))]
                if triangles:
                    triangle = rng.choice(triangles)
                    for i in range(3):
                        edge = triangle[:i] + triangle[i+1:]
                        vector[edges.index(edge)] = (vector[edges.index(edge)] + (-1)**i) % prime
            wrong = tuple(vector) not in boundary_image
            zero = rf"0_{{{len(edges)}\times 1}}"
            col = r"\begin{pmatrix}" + r"\\".join(map(str, vector)) + r"\end{pmatrix}" if vector else zero
            query = rf"\operatorname{{Homologous}}_{{{field}}}(1,{complex_text},{col},{zero})"
        queries.append(r"\item $\displaystyle " + query + "$")
        expected.append("FALSE" if wrong else "PROVED")
    tex = directory / "simplicial.tex"
    proof = directory / "simplicial.cert"
    tex.write_text("\\begin{enumerate}\n" + "\n".join(queries) + "\n\\end{enumerate}\n")
    result = subprocess.run([engine, "--certificates", str(proof), str(tex)], text=True,
                            capture_output=True, cwd=directory)
    (directory / "engine.log").write_text(result.stdout + result.stderr)
    actual = re.findall(r"^\s*\d+\. (PROVED|FALSE|SOLVED|NOT PROVED|UNSUPPORTED)\b", result.stdout, re.M)
    if len(actual) != count:
        raise SystemExit("incomplete engine output in " + str(directory))
    for i, (found, wanted) in enumerate(zip(actual, expected)):
        if found != wanted:
            raise SystemExit(f"BUG or coverage loss at item {i + 1}: {found}, expected {wanted}")
    solved = dict((int(item)-1, answer) for item, answer in
                  re.findall(r"^\s*(\d+)\. SOLVED [^\n]*?certificate checked: (.*)$", result.stdout, re.M))
    for i, wanted in values.items():
        if solved.get(i) != wanted:
            raise SystemExit(f"BUG or coverage loss at item {i + 1}: {solved.get(i)}, expected {wanted}")
    checked = subprocess.run([checker, str(proof)], text=True, capture_output=True, cwd=directory)
    (directory / "checker.log").write_text(checked.stdout + checked.stderr)
    if checked.returncode or len(re.findall(r"^\s*\d+\. ACCEPTED$", checked.stdout, re.M)) != count:
        raise SystemExit("incomplete standalone certificate validation in " + str(directory))
    print(f"PASS: {count} simplicial comparisons and certificates, seed {seed}")


if __name__ == "__main__":
    main()
