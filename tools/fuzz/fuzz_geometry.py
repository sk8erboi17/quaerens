"""Fuzzing differenziale della geometria in coordinate.

Uso: python3 -I fuzz_geometry.py <eseguibile> <seme> <quanti> <cartella di lavoro> [famiglia]

La famiglia (affine se manca) dice quali problemi si generano; ognuna è
una famiglia di problemi che un metodo generale del motore deve decidere
tutta (capitoli 92-95 di main.c, sezione 5.31 di INSTRUCTION.md):

  affine     punti costruiti come combinazioni affini di altri e una tesi
             tra loro (sotto);
  segments   punti di un segmento, in un ordine dato dalle appartenenze,
             con alcune distanze date; si chiede una distanza, una somma
             o un rapporto (le misure determinate dalle ipotesi, 93e);
  triangles  un triangolo con i tre lati dati; si chiede una mediana,
             l'altezza, l'area o un lato di un triangolo rettangolo
             (valori con una radice quadrata, 93e);
  rays       semirette da un vertice in un ordine dato dagli interni degli
             angoli, con alcune ampiezze date; si chiede un'ampiezza
             (relazioni tra le misure, capitolo 94);
  vertex     gli angoli di un triangolo, l'angolo esterno, gli angoli di
             due rette che si tagliano: alcune ampiezze date, una chiesta;
  congruent  due triangoli con i tre lati uguali a due a due (la
             corrispondenza dei vertici a caso, o un lato in comune);
             l'ampiezza di un angolo di uno è data, quella dell'angolo
             corrispondente dell'altro è (k x + c) gradi: si chiede x
             (gli angoli corrispondenti hanno lo stesso coseno, 94f);
  contradictions
             un problema di una delle quattro famiglie qui sopra, con
             un'ipotesi in più che dà alla quantità chiesta un valore
             diverso da quello che le altre ipotesi determinano: le ipotesi
             non hanno nessuna figura, e la richiesta non deve mai essere
             SOLVED (capitolo 96 di main.c, il testimone).

Per le famiglie con una richiesta l'oracolo costruisce la figura da sé,
con numeri esatti (le distanze sulla retta come razionali; le lunghezze di
un triangolo come radici quadrate di razionali, x + y sqrt(n); gli angoli
in gradi come interi), e confronta il valore che il programma scrive con
quello della figura: un valore diverso è un BUG; una richiesta non decisa
è una NOTE, e il riassunto dice quante sono decise.

Famiglia affine. Genera enunciati a caso nella notazione della sezione
5.31 di INSTRUCTION.md: punti liberi del piano, punti costruiti come
combinazioni a coefficienti razionali di altri (punti medi, baricentri,
punti che dividono un segmento in un rapporto dato), e una tesi tra le
loro: due punti uguali, due rette parallele o perpendicolari, tre punti
allineati, due lunghezze in un rapporto dato. Con probabilità uno su due
la tesi è costruita per essere vera (una identità tra le combinazioni);
altrimenti è perturbata.

L'oracolo, scritto qui, non chiama mai il programma: dà ai punti liberi
coordinate razionali a caso, calcola i punti costruiti con le frazioni
esatte di Python e valuta la tesi; una lunghezza si confronta con il suo
quadrato, che è razionale (|PQ| = k |RS| con k >= 0 se e solo se |PQ|^2 =
k^2 |RS|^2). Se la tesi fallisce in un campione è falsa; se vale in venti
campioni indipendenti, è vera con altissima probabilità (un polinomio non
nullo si annulla in un punto razionale a caso di una finestra larga solo
raramente: lemma di Schwartz-Zippel), e il caso dubbio si segnala come
SUSPECT, mai come BUG.

BUG: DIMOSTRATO quando l'oracolo ha un controesempio, o FALSO quando la
tesi vale in tutti i campioni dell'oracolo ed è vera per costruzione.
SUSPECT: FALSO su una tesi che l'oracolo trova vera nei suoi campioni ma
non per costruzione; un verdetto senza certificato controllato.
NOTE: un enunciato non deciso.
"""
import os
import random
import re
import subprocess
import sys
from fractions import Fraction

MR, SEED, COUNT, WORK = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
FAMILY = sys.argv[5] if len(sys.argv) > 5 else 'affine'
rnd = random.Random(SEED)
NAMES = 'ABCDEFGHJKLMNPQRS'


def latex_fraction(q):
    """Un razionale in LaTeX."""
    if q.denominator == 1:
        return str(q.numerator)
    sign = '-' if q < 0 else ''
    return '%s\\frac{%d}{%d}' % (sign, abs(q.numerator), q.denominator)


def combination_text(weights, names):
    """La combinazione sum w_i P_i come espressione di punti: \\frac{...}{d}."""
    d = 1
    for w in weights.values():
        d = d * w.denominator // gcd(d, w.denominator)
    parts = []
    for p, w in weights.items():
        k = w * d
        if k == 0:
            continue
        coefficient = '' if abs(k) == 1 else str(abs(k.numerator))
        parts.append(('-' if k < 0 else '+') + ' ' + coefficient + names[p])
    body = ' '.join(parts).lstrip('+ ').strip()
    if body.startswith('- '):
        body = '-' + body[2:]
    return body if d == 1 else '\\frac{%s}{%d}' % (body, d)


def gcd(a, b):
    while b:
        a, b = b, a % b
    return a


def make_statement():
    """Un enunciato a caso: ritorna (testo, vero per costruzione, funzione che
    valuta la tesi in un campione)."""
    free = rnd.randint(2, 4)
    points = []          # per ogni punto: None se libero, altrimenti i pesi sui liberi
    for _ in range(free):
        points.append(None)
    defined = rnd.randint(1, 3)
    for _ in range(defined):
        # Una combinazione affine (somma dei pesi 1) di due o tre punti già scritti.
        chosen = rnd.sample(range(len(points)), min(len(points), rnd.randint(2, 3)))
        raw = [Fraction(rnd.randint(1, 3)) for _ in chosen]
        total = sum(raw)
        points.append({p: raw[i] / total for i, p in enumerate(chosen)})
    names = NAMES[:len(points)]

    def expand(p):
        """I pesi del punto p sui punti liberi."""
        if points[p] is None:
            return {p: Fraction(1)}
        result = {}
        for q, w in points[p].items():
            for r, v in expand(q).items():
                result[r] = result.get(r, 0) + w * v
        return result

    hypotheses = []
    for p in range(free, len(points)):
        hypotheses.append('%s = %s' % (names[p], combination_text(points[p], names)))
    kind = rnd.choice(['equal', 'parallel', 'collinear', 'ratio'])
    n = len(points)
    perturb = rnd.random() < 0.5
    if kind == 'equal':
        # Un punto nuovo uguale alla stessa combinazione dei liberi, o perturbata.
        target = rnd.randrange(free, n)
        weights = dict(expand(target))
        if perturb:
            a, b = rnd.sample(range(free), 2)
            shift = Fraction(rnd.choice([1, -1]), rnd.randint(2, 4))
            weights[a] = weights.get(a, 0) + shift
            weights[b] = weights.get(b, 0) - shift
        claim = '%s = %s' % (names[target], combination_text({p: w for p, w in weights.items() if w}, names))
        def holds(coords, target=target, weights=weights):
            x = sum(weights.get(p, 0) * coords[p][0] for p in range(free))
            y = sum(weights.get(p, 0) * coords[p][1] for p in range(free))
            return coords_of(target, coords)[0] == x and coords_of(target, coords)[1] == y
        hypotheses_needed = []
    elif kind in ('parallel', 'collinear'):
        a, b, c, d = [rnd.randrange(n) for _ in range(4)]
        if kind == 'collinear':
            claim = '%s \\in \\overleftrightarrow{%s%s}' % (names[c], names[a], names[b])
            def holds(coords, a=a, b=b, c=c):
                pa, pb, pc = coords_of(a, coords), coords_of(b, coords), coords_of(c, coords)
                return (pb[0] - pa[0]) * (pc[1] - pa[1]) - (pb[1] - pa[1]) * (pc[0] - pa[0]) == 0 and pa != pb
            hypotheses_needed = ['%s \\ne %s' % (names[a], names[b])] if a != b else []
        else:
            claim = '%s%s \\parallel %s%s' % (names[a], names[b], names[c], names[d])
            def holds(coords, a=a, b=b, c=c, d=d):
                pa, pb, pc, pd = (coords_of(x, coords) for x in (a, b, c, d))
                return ((pb[0] - pa[0]) * (pd[1] - pc[1]) - (pb[1] - pa[1]) * (pd[0] - pc[0]) == 0
                        and pa != pb and pc != pd)
            hypotheses_needed = []
            if a != b:
                hypotheses_needed.append('%s \\ne %s' % (names[a], names[b]))
            if c != d:
                hypotheses_needed.append('%s \\ne %s' % (names[c], names[d]))
        if a == b or (kind == 'parallel' and c == d) or (kind == 'collinear' and c in (a, b)):
            return None
    else:
        a, b, c, d = [rnd.randrange(n) for _ in range(4)]
        if a == b or c == d:
            return None
        k = Fraction(rnd.randint(1, 3), rnd.randint(1, 3))
        claim = '|%s%s| = %s|%s%s|' % (names[a], names[b], '' if k == 1 else '\\frac{%d}{%d}' % (k.numerator, k.denominator) if k.denominator != 1 else str(k.numerator), names[c], names[d])
        def holds(coords, a=a, b=b, c=c, d=d, k=k):
            pa, pb, pc, pd = (coords_of(x, coords) for x in (a, b, c, d))
            left = (pb[0] - pa[0]) ** 2 + (pb[1] - pa[1]) ** 2
            right = (pd[0] - pc[0]) ** 2 + (pd[1] - pc[1]) ** 2
            return left == k * k * right
        hypotheses_needed = []
    hypotheses += hypotheses_needed

    def coords_of(p, coords):
        weights = expand(p)
        return (sum(w * coords[q][0] for q, w in weights.items()), sum(w * coords[q][1] for q, w in weights.items()))

    def assumptions_hold(coords):
        # Le ipotesi \ne valgono nel campione.
        for h in hypotheses_needed:
            x, y = h.split(' \\ne ')
            if coords_of(names.index(x), coords) == coords_of(names.index(y), coords):
                return False
        return True

    quantifier = '\\forall %s \\in \\mathbb{E}^{2}\\ ' % ', '.join(names)
    body = '(%s \\implies %s)' % (' \\land '.join('(%s)' % h if '\\land' in h else h for h in hypotheses), claim) if hypotheses else '(%s)' % claim
    text = quantifier + body
    return text, kind, holds, assumptions_hold, free


def oracle(holds, assumptions_hold, free):
    """1 se la tesi vale in venti campioni validi, 0 se fallisce in uno, None
    se i campioni validi non si trovano."""
    valid = 0
    for _ in range(200):
        coords = [(Fraction(rnd.randint(-30, 30), rnd.randint(1, 4)), Fraction(rnd.randint(-30, 30), rnd.randint(1, 4))) for _ in range(free)]
        if not assumptions_hold(coords):
            continue
        valid += 1
        if not holds(coords):
            return 0
        if valid == 20:
            return 1
    return None


# -----------------------------------------------------------------------------
# I numeri x + y sqrt(n): un dizionario {n: coefficiente razionale}, n = 1
# per la parte razionale, n senza fattori quadrati. Un tale numero si scrive
# in un modo solo (le radici dei prodotti di primi distinti sono
# indipendenti su Q), quindi due numeri sono uguali se i dizionari lo sono.

def squarefree(m):
    """m = s^2 n con n senza quadrati: ritorna (s, n)."""
    s, n, p = 1, 1, 2
    while p * p <= m:
        while m % (p * p) == 0:
            m //= p * p
            s *= p
        if m % p == 0:
            m //= p
            n *= p
        p += 1
    return s, n * m


def surd_sqrt(q):
    """La radice del razionale q >= 0 come {n: c}."""
    if q == 0:
        return {}
    s, n = squarefree(q.numerator * q.denominator)
    return {n: Fraction(s, q.denominator)}


def surd_clean(x):
    return {n: c for n, c in x.items() if c != 0}


def parse_number(text):
    """Il valore LaTeX scritto dal programma (5, -\\frac{1}{2}, 3\\sqrt{2},
    \\frac{\\sqrt{15}}{4}, 1 + \\sqrt{3}, 80^{\\circ}) come {n: c}, o None."""
    text = text.strip().replace('^{\\circ}', '')
    terms, depth, start = [], 0, 0
    for i, ch in enumerate(text):
        if ch == '{':
            depth += 1
        elif ch == '}':
            depth -= 1
        elif depth == 0 and ch in '+-' and i > 0 and text[i - 1] == ' ':
            terms.append(text[start:i].strip())
            start = i
    terms.append(text[start:].strip())
    value = {}
    for t in terms:
        t = t.replace(' ', '')
        sign = 1
        while t and t[0] in '+-':
            sign = -sign if t[0] == '-' else sign
            t = t[1:]
        m = re.fullmatch(r'\\frac\{(\d*)(?:\\sqrt\{(\d+)\})?\}\{(\d+)\}', t)
        if m:
            top = Fraction(int(m.group(1)) if m.group(1) else 1)
            n = int(m.group(2)) if m.group(2) else 1
            c = top / int(m.group(3))
        else:
            m = re.fullmatch(r'(\d*)(?:\\sqrt\{(\d+)\})?', t)
            if not m or (not m.group(1) and not m.group(2)):
                return None
            c = Fraction(int(m.group(1)) if m.group(1) else 1)
            n = int(m.group(2)) if m.group(2) else 1
        value[n] = value.get(n, 0) + sign * c
    return surd_clean(value)


def name(i):
    return NAMES[i]


# -----------------------------------------------------------------------------
# Le famiglie con una richiesta: ognuna ritorna (testo, valore atteso) con il
# valore come {n: c}, o None se il problema estratto non va bene.

def make_segments():
    """Punti P_0, ..., P_k di un segmento nell'ordine: P_i sta tra P_{i-1} e
    P_k. Distanze date su un albero che tocca tutti i punti; si chiede una
    distanza, una somma di due o un rapporto."""
    k = rnd.randint(2, 4)
    x = [Fraction(0)]
    for _ in range(k):
        x.append(x[-1] + rnd.randint(1, 12))
    hyps = ['%s \\ne %s' % (name(0), name(k))]
    for i in range(1, k):
        hyps.append('%s \\in \\overline{%s%s}' % (name(i), name(i - 1), name(k)))
    # Un albero: ogni punto si lega a uno prima di lui.
    for i in range(1, k + 1):
        j = rnd.randrange(i)
        hyps.append('|%s%s| = %s' % (name(j), name(i), latex_fraction(x[i] - x[j])))
    rnd.shuffle(hyps)
    a, b = sorted(rnd.sample(range(k + 1), 2))
    kind = rnd.choice(['length', 'length', 'sum', 'ratio'])
    if kind == 'length':
        asked, value = '|%s%s|' % (name(a), name(b)), x[b] - x[a]
    else:
        c, d = sorted(rnd.sample(range(k + 1), 2))
        if kind == 'sum':
            asked, value = '|%s%s| + |%s%s|' % (name(a), name(b), name(c), name(d)), x[b] - x[a] + x[d] - x[c]
        else:
            asked, value = '\\frac{|%s%s|}{|%s%s|}' % (name(a), name(b), name(c), name(d)), (x[b] - x[a]) / (x[d] - x[c])
    names = ', '.join(name(i) for i in range(k + 1))
    text = '\\forall %s \\in \\mathbb{E}^{2}\\ ((%s) \\implies %s)' % (names, ' \\land '.join(hyps), asked)
    return text, surd_clean({1: value})


def make_triangles():
    """Un triangolo ABC con i lati a = |BC|, b = |CA|, c = |AB| dati (o due
    cateti di un triangolo rettangolo); si chiede una mediana, l'altezza su
    BC, l'area o l'ipotenusa."""
    kind = rnd.choice(['median', 'height', 'area', 'right'])
    if kind == 'right':
        p, q = rnd.randint(1, 9), rnd.randint(1, 9)
        text = ('\\forall A, B, C \\in \\mathbb{E}^{2}\\ ((\\angle BAC = 90^{\\circ} \\land |AB| = %d \\land |AC| = %d) '
                '\\implies |BC|)' % (p, q))
        return text, surd_sqrt(Fraction(p * p + q * q))
    while True:
        a, b, c = (rnd.randint(2, 12) for _ in range(3))
        if a < b + c and b < a + c and c < a + b:
            break
    sides = '\\triangle ABC \\land |BC| = %d \\land |CA| = %d \\land |AB| = %d' % (a, b, c)
    s = Fraction(a + b + c, 2)
    area2 = s * (s - a) * (s - b) * (s - c)
    if kind == 'median':
        text = '\\forall A, B, C, M \\in \\mathbb{E}^{2}\\ ((%s \\land M = \\frac{B + C}{2}) \\implies |AM|)' % sides
        return text, surd_sqrt(Fraction(2 * b * b + 2 * c * c - a * a, 4))
    if kind == 'height':
        text = ('\\forall A, B, C, H \\in \\mathbb{E}^{2}\\ ((%s \\land H \\in \\overleftrightarrow{BC} \\land AH \\perp BC) '
                '\\implies |AH|)' % sides)
        return text, surd_sqrt(4 * area2 / (a * a))
    text = '\\forall A, B, C \\in \\mathbb{E}^{2}\\ (%s \\implies \\operatorname{area}(ABC))' % sides
    return text, surd_sqrt(area2)


def make_rays():
    """Semirette OP_1, ..., OP_k da O, in quest'ordine dentro mezzo giro:
    P_i sta nell'interno dell'angolo P_{i-1} O P_k. Ampiezze date per
    alcune coppie, in modo che l'ampiezza chiesta sia determinata."""
    k = rnd.randint(3, 4)
    theta = [0]
    for _ in range(k - 1):
        theta.append(theta[-1] + rnd.randint(5, 170 // (k - 1)))
    O = k
    hyps = []
    for i in range(1, k - 1):
        hyps.append('%s \\in \\operatorname{int}\\angle %s%s%s' % (name(i), name(i - 1), name(O), name(k - 1)))
    # Un albero sulle semirette: ogni semiretta si lega a una prima di lei.
    for i in range(1, k):
        j = rnd.randrange(i)
        hyps.append('\\angle %s%s%s = %d^{\\circ}' % (name(j), name(O), name(i), theta[i] - theta[j]))
    rnd.shuffle(hyps)
    a, b = sorted(rnd.sample(range(k), 2))
    names = ', '.join(name(i) for i in range(k + 1))
    text = '\\forall %s \\in \\mathbb{E}^{2}\\ ((%s) \\implies \\angle %s%s%s)' % (names, ' \\land '.join(hyps), name(a), name(O), name(b))
    return text, {1: Fraction(theta[b] - theta[a])}


def make_vertex():
    """Gli angoli di un triangolo (uno chiesto, due dati), l'angolo esterno
    con un punto oltre un vertice, o gli angoli di due rette che si
    tagliano in O."""
    kind = rnd.choice(['triangle', 'exterior', 'crossing'])
    if kind == 'crossing':
        x = rnd.randint(5, 175)
        angles = {'AOC': x, 'COB': 180 - x, 'BOD': x, 'DOA': 180 - x}
        given, asked = rnd.sample(sorted(angles), 2)
        text = ('\\forall O, A, B, C, D \\in \\mathbb{E}^{2}\\ ((O \\in \\overline{AB} \\land O \\in \\overline{CD} \\land O \\ne A \\land O \\ne B '
                '\\land O \\ne C \\land O \\ne D \\land \\angle %s = %d^{\\circ}) \\implies \\angle %s)' % (given, angles[given], asked))
        return text, {1: Fraction(angles[asked])}
    a = rnd.randint(5, 150)
    b = rnd.randint(5, 175 - a)
    c = 180 - a - b
    angles = {'BAC': a, 'ABC': b, 'BCA': c}
    if kind == 'triangle':
        asked = rnd.choice(sorted(angles))
        given = [g for g in sorted(angles) if g != asked]
        text = ('\\forall A, B, C \\in \\mathbb{E}^{2}\\ ((\\triangle ABC \\land \\angle %s = %d^{\\circ} \\land \\angle %s = %d^{\\circ}) '
                '\\implies \\angle %s)' % (given[0], angles[given[0]], given[1], angles[given[1]], asked))
        return text, {1: Fraction(angles[asked])}
    # D oltre C sulla retta BC: l'angolo esterno ACD = A + B.
    text = ('\\forall A, B, C, D \\in \\mathbb{E}^{2}\\ ((\\triangle ABC \\land C \\in \\overline{BD} \\land C \\ne D \\land \\angle BAC = %d^{\\circ} '
            '\\land \\angle ABC = %d^{\\circ}) \\implies \\angle ACD)' % (a, b))
    return text, {1: Fraction(a + b)}


def make_congruent():
    """Due triangoli con i lati uguali a due a due: ABC e una sua copia,
    con la corrispondenza dei vertici a caso (DEF, oppure ACD con il lato
    AC in comune, come un quadrilatero con la diagonale). L'angolo di ABC
    in un vertice è a gradi, quello corrispondente della copia (k x + c)
    gradi: x = (a - c) / k, il valore della figura."""
    a = rnd.randint(20, 140)
    k = rnd.choice([1, 2, 3])
    x0 = rnd.randint(5, 40)
    c = a - k * x0
    letter = ('%dx' % k if k > 1 else 'x') + (' + %d' % c if c > 0 else ' - %d' % -c if c < 0 else '')
    if rnd.random() < 0.5:
        # Due triangoli separati: A, B, C con D, E, F nell'ordine perm.
        perm = rnd.sample(range(3), 3)
        P, Q = ['A', 'B', 'C'], ['D', 'E', 'F']
        image = {P[i]: Q[perm[i]] for i in range(3)}
        sides = ' \\land '.join('|%s%s| = |%s%s|' % (P[i], P[(i + 1) % 3], image[P[i]], image[P[(i + 1) % 3]]) for i in range(3))
        v = rnd.randrange(3)
        at = (P[(v + 2) % 3], P[v], P[(v + 1) % 3])
        image_at = tuple(image[t] for t in at)
        text = ('\\forall A, B, C, D, E, F \\in \\mathbb{E}^{2}\\ \\forall x \\in \\mathbb{R}\\ ((\\triangle ABC \\land \\triangle DEF \\land %s '
                '\\land \\angle %s%s%s = %d^{\\circ} \\land \\angle %s%s%s = (%s)^{\\circ}) \\implies x)'
                % (sides, at[0], at[1], at[2], a, image_at[0], image_at[1], image_at[2], letter))
        return text, {1: Fraction(x0)}
    # Il lato AC in comune: ABC e CDA con |AB| = |CD|, |BC| = |DA|.
    at = rnd.choice([('B', 'A', 'C', 'D', 'C', 'A'), ('B', 'C', 'A', 'D', 'A', 'C'), ('A', 'B', 'C', 'C', 'D', 'A')])
    text = ('\\forall A, B, C, D \\in \\mathbb{E}^{2}\\ \\forall x \\in \\mathbb{R}\\ ((\\triangle ABC \\land \\triangle ACD \\land |AB| = |CD| '
            '\\land |BC| = |DA| \\land \\angle %s%s%s = %d^{\\circ} \\land \\angle %s%s%s = (%s)^{\\circ}) \\implies x)'
            % (at[0], at[1], at[2], a, at[3], at[4], at[5], letter))
    return text, {1: Fraction(x0)}


def make_contradictions():
    """Un problema di segments, triangles, rays o vertex, H => q con q
    determinata da H (l'oracolo della famiglia conosce il suo valore v),
    con l'ipotesi in più q = w, w diverso da v: H e q = w non hanno nessuna
    figura, perché H dà q = v. Il valore atteso è None: SOLVED è un BUG."""
    family = rnd.choice(['segments', 'triangles', 'rays', 'vertex'])
    made = REQUESTS[family]()
    if not made:
        return None
    text, value = made
    cut = text.rfind(' \\implies ')
    asked = text[cut + len(' \\implies '):-1]
    if asked.startswith('\\angle'):
        v = value[1]
        wrong = '%s^{\\circ}' % latex_fraction(v + rnd.choice([-11, -3, 4, 9, 200]))
    else:
        # Un razionale diverso da v: se v ha una radice ogni razionale va
        # bene; se è razionale si sposta.
        rational = value.get(1, Fraction(0)) if set(value) <= {1} else None
        base = rational if rational is not None else Fraction(int(sum(float(c) * n ** 0.5 for n, c in value.items())))
        wrong = latex_fraction(base + rnd.choice([1, 2, Fraction(1, 2), 5]))
    text = '%s \\land %s = %s%s' % (text[:cut], asked, wrong, text[cut:])
    return text, None


REQUESTS = {'segments': make_segments, 'triangles': make_triangles, 'rays': make_rays, 'vertex': make_vertex,
            'congruent': make_congruent, 'contradictions': make_contradictions}


def run_requests():
    """Le famiglie con una richiesta: il valore scritto contro quello della
    figura."""
    made = []
    while len(made) < COUNT:
        item = REQUESTS[FAMILY]()
        if item:
            made.append(item)
    path = os.path.join(WORK, 'geometry_%s_%d.tex' % (FAMILY, SEED))
    with open(path, 'w') as f:
        f.write('\\begin{enumerate}\n')
        for text, _ in made:
            f.write('\\item $\\displaystyle %s$\n' % text)
        f.write('\\end{enumerate}\n')
    out = subprocess.run([MR, path], capture_output=True, text=True, timeout=7200).stdout
    verdicts = {}
    for line in out.splitlines():
        m = re.match(r'\s*(\d+)\. (PROVED|FALSE|NOT PROVED|UNSUPPORTED|SOLVED)(.*)', line)
        if m:
            verdicts[int(m.group(1))] = (m.group(2), m.group(3))
    decided = 0
    for i, (text, value) in enumerate(made, 1):
        verdict, rest = verdicts.get(i, ('MISSING', ''))
        if value is None:
            # Ipotesi senza figura: nessun valore è una risposta.
            if verdict == 'SOLVED':
                print('BUG %d: solved, but the hypotheses have no figure: %s' % (i, text))
            elif verdict in ('PROVED', 'FALSE', 'MISSING'):
                print('BUG %d: %s on a request: %s' % (i, verdict, text))
            else:
                decided += 1
            continue
        if verdict == 'SOLVED':
            m = re.search(r'certificate checked: (.*?) = (.*)$', rest)
            got = parse_number(m.group(2)) if m else None
            if not m:
                print('SUSPECT %d: solved without a checked certificate: %s' % (i, text))
            elif got is None:
                print('SUSPECT %d: the value %s is not read by the oracle: %s' % (i, m.group(2), text))
            elif got != value:
                print('BUG %d: the value %s differs from the figure (%s): %s' % (i, m.group(2), value, text))
            else:
                decided += 1
        elif verdict in ('PROVED', 'FALSE', 'MISSING'):
            print('BUG %d: %s on a request: %s' % (i, verdict, text))
        else:
            print('NOTE %d: %s: %s' % (i, verdict, text))
    if FAMILY == 'contradictions':
        print('seed %d, family %s: %d of %d requests without a figure left unanswered' % (SEED, FAMILY, decided, len(made)))
    else:
        print('seed %d, family %s: %d of %d requests decided with the value of the figure' % (SEED, FAMILY, decided, len(made)))


def main():
    os.makedirs(WORK, exist_ok=True)
    if FAMILY != 'affine':
        if FAMILY not in REQUESTS:
            sys.exit('unknown family %s: affine, %s' % (FAMILY, ', '.join(sorted(REQUESTS))))
        run_requests()
        return
    statements = []
    while len(statements) < COUNT:
        made = make_statement()
        if made:
            statements.append(made)
    path = os.path.join(WORK, 'geometry_%d.tex' % SEED)
    with open(path, 'w') as f:
        f.write('\\begin{enumerate}\n')
        for s in statements:
            f.write('\\item $\\displaystyle %s$\n' % s[0])
        f.write('\\end{enumerate}\n')
    out = subprocess.run([MR, path], capture_output=True, text=True, timeout=3600).stdout
    verdicts = {}
    for line in out.splitlines():
        m = re.match(r'\s*(\d+)\. (PROVED|FALSE|NOT PROVED|UNSUPPORTED|SOLVED)(.*)', line)
        if m:
            verdicts[int(m.group(1))] = (m.group(2), 'certificate checked' in m.group(3))
    counts = {}
    for i, (text, kind, holds, assumptions_hold, free) in enumerate(statements, 1):
        truth = oracle(holds, assumptions_hold, free)
        verdict, certified = verdicts.get(i, ('MISSING', False))
        counts[verdict] = counts.get(verdict, 0) + 1
        if verdict == 'MISSING':
            print('BUG %d: no verdict: %s' % (i, text))
        elif verdict == 'PROVED' and truth == 0:
            print('BUG %d: proved, but the oracle has a counterexample: %s' % (i, text))
        elif verdict == 'FALSE' and truth == 1:
            print('SUSPECT %d: refuted, but the claim held in 20 samples of the oracle: %s' % (i, text))
        elif verdict in ('PROVED', 'FALSE') and not certified:
            print('SUSPECT %d: %s without a checked certificate: %s' % (i, verdict, text))
        elif verdict in ('NOT PROVED', 'UNSUPPORTED'):
            print('NOTE %d: %s (oracle: %s): %s' % (i, verdict, {1: 'true', 0: 'false', None: 'unknown'}[truth], text))
    print('seed %d: %s' % (SEED, ', '.join('%s %d' % kv for kv in sorted(counts.items()))))


if __name__ == '__main__':
    main()
