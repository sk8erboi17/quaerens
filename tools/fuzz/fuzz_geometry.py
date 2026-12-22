"""Fuzzing differenziale della geometria in coordinate.

Uso: python3 -I fuzz_geometry.py <eseguibile> <seme> <quanti> <cartella di lavoro> [famiglia] [verificatore]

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
             SOLVED (capitolo 96 di main.c, il testimone);
  deductions figure costruite a passi (triangoli, quadrilateri, parallele,
             punti medi, piedi di altezze e bisettrici, intersezioni) e una
             tesi letta sulla figura: lunghezze e ampiezze uguali o date,
             parallele, perpendicolari, triangoli congruenti, punti di una
             circonferenza e tangenti (la deduzione, capitoli 680-686);
  chase      le stesse figure contro il solo verificatore (l'eseguibile di
             checker.c, ultimo argomento): si compiono tutti i passi che
             accetta, poi gli si propongono le tesi false;
  refutations tesi sbagliate o d'ordine sulle stesse figure, anche con
             un'ipotesi in meno: la figura di ogni FALSE (capitolo 685, 680h di
             checker.c) si rilegge e si misura, e i suoi certificati si
             guastano a caso; quelli ancora accettati devono smentire
             l'enunciato guastato (vuole il verificatore, ultimo argomento).

Per deductions e chase l'oracolo rifà la figura molte volte con altri
parametri, controlla che ogni ipotesi valga, e misura la tesi: falsa in una
figura, è falsa; vera in tutte, è vera quasi sicuramente.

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
import cmath
import itertools
import math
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


# -----------------------------------------------------------------------------
# Le famiglie della deduzione (680-684): figure costruite a passi.
#
# Una figura è una ricetta: un triangolo, un quadrilatero o due parallele, e
# poi punti medi, punti di un segmento, piedi di altezze e di bisettrici,
# intersezioni. Ogni passo dà le sue ipotesi (atomi della notazione) e un modo
# di mettere il punto, con i parametri liberi estratti di nuovo a ogni
# campione: due campioni sono due figure delle stesse ipotesi. Una tesi falsa
# in un campione è falsa; una tesi vera in tutti è vera quasi sicuramente.

GE_SAMPLES = 14
GE_NEAR = 1e-7


def ge_length(z, p, q):
    return abs(z[p] - z[q])


def ge_angle(z, p, v, q):
    """L'ampiezza in gradi di PVQ, o None se un lato è nullo."""
    a, b = z[p] - z[v], z[q] - z[v]
    if abs(a) < GE_NEAR or abs(b) < GE_NEAR:
        return None
    return math.degrees(abs(cmath.phase(b / a)))


def ge_cross(a, b):
    return a.real * b.imag - a.imag * b.real


def ge_dot(a, b):
    return a.real * b.real + a.imag * b.imag


def ge_value(z, x):
    """Il valore di un termine numerico: ('num', q), ('length', p, q),
    ('angle', p, v, q), ('*', k, t), ('+', t, u); None se non è definito."""
    if x[0] == 'num':
        return float(x[1])
    if x[0] == 'length':
        return ge_length(z, x[1], x[2])
    if x[0] == 'angle':
        return ge_angle(z, x[1], x[2], x[3])
    if x[0] == '*':
        v = ge_value(z, x[2])
        return None if v is None else float(x[1]) * v
    a, b = ge_value(z, x[1]), ge_value(z, x[2])
    return None if a is None or b is None else a + b


def ge_holds(z, atom):
    """L'atomo vale nella figura z? Con le condizioni di esistenza."""
    w, a = atom[0], atom[1:]
    if w == 'ne' and isinstance(a[0], int):
        return abs(z[a[0]] - z[a[1]]) > GE_NEAR
    if w == 'triangle':
        return abs(ge_cross(z[a[1]] - z[a[0]], z[a[2]] - z[a[0]])) > GE_NEAR
    if w == 'convex':
        n, areas = len(a), []
        for i in range(n):
            j = (i + 1) % n
            areas += [ge_cross(z[a[j]] - z[a[i]], z[a[k]] - z[a[i]]) for k in range(n) if k not in (i, j)]
        return min(areas) > GE_NEAR or max(areas) < -GE_NEAR
    if w in ('parallel', 'perp'):
        u, v = z[a[1]] - z[a[0]], z[a[3]] - z[a[2]]
        if abs(u) < GE_NEAR or abs(v) < GE_NEAR:
            return False
        return abs(ge_cross(u, v) if w == 'parallel' else ge_dot(u, v)) < GE_NEAR
    if w in ('on-segment', 'on-ray', 'on-line'):
        p, q, r = z[a[0]], z[a[1]], z[a[2]]
        if abs(q - r) < GE_NEAR:
            return abs(p - q) < GE_NEAR if w == 'on-segment' else False
        t = (p - q) / (r - q)
        return abs(t.imag) < GE_NEAR and (w == 'on-line' or t.real > -GE_NEAR) and (w != 'on-segment' or t.real < 1 + GE_NEAR)
    if w == 'in-angle':
        p, q, v, r = (z[k] for k in a)
        d = ge_cross(q - v, r - v)
        if abs(d) < GE_NEAR:
            return False
        return ge_cross(p - v, r - v) / d > GE_NEAR and ge_cross(q - v, p - v) / d > GE_NEAR
    if w == 'midpoint':
        return abs(2 * z[a[0]] - z[a[1]] - z[a[2]]) < GE_NEAR
    if w == 'congruent':
        return all(abs(ge_length(z, a[i], a[(i + 1) % 3]) - ge_length(z, a[3 + i], a[3 + (i + 1) % 3])) < GE_NEAR for i in range(3))
    x, y = ge_value(z, a[0]), ge_value(z, a[1])
    if x is None or y is None:
        return False
    if w in ('lt', 'le'):
        return x < y - GE_NEAR if w == 'lt' else x < y + GE_NEAR
    return abs(x - y) < GE_NEAR if w == 'eq' else abs(x - y) > GE_NEAR


def ge_tex(x):
    """Un atomo o un termine in LaTeX."""
    w, a = x[0], x[1:]
    points = ''.join(name(k) for k in a) if w != 'num' and all(isinstance(k, int) for k in a) else ''
    if w == 'num':
        return latex_fraction(Fraction(a[0]))
    if w == 'length':
        return '|%s|' % points
    if w == 'angle':
        return '\\angle ' + points
    if w == '*':
        return '%s %s' % (latex_fraction(Fraction(a[0])), ge_tex(a[1]))
    if w == '+':
        return '%s + %s' % (ge_tex(a[0]), ge_tex(a[1]))
    if w == 'triangle':
        return '\\triangle ' + points
    if w == 'congruent':
        return '\\triangle %s \\cong \\triangle %s' % (points[:3], points[3:])
    if w == 'convex':
        return '\\operatorname{convex}(%s)' % points
    if w in ('parallel', 'perp'):
        return '%s \\%s %s' % (points[:2], w, points[2:])
    if w in ('on-segment', 'on-ray', 'on-line'):
        line = {'on-segment': 'overline', 'on-ray': 'overrightarrow', 'on-line': 'overleftrightarrow'}[w]
        return '%s \\in \\%s{%s}' % (points[0], line, points[1:])
    if w == 'in-angle':
        return '%s \\in \\operatorname{int}\\angle %s' % (points[0], points[1:])
    if w == 'midpoint':
        return '%s = \\frac{%s + %s}{2}' % tuple(points)
    if w == 'ne' and points:
        return '%s \\ne %s' % tuple(points)
    # Un'uguaglianza tra ampiezze e numeri: i numeri sono gradi.
    degrees = 'angle' in str(a)
    return {'eq': ' = ', 'ne': ' \\ne ', 'lt': ' < ', 'le': ' \\le '}[w].join(ge_tex(t) + ('^{\\circ}' if degrees and t[0] == 'num' else '') for t in a)


def ge_lisp(x, degrees=False):
    """Un atomo o un termine nella notazione dei certificati."""
    w, a = x[0], x[1:]
    if w == 'num':
        q = Fraction(a[0])
        text = str(q.numerator) if q.denominator == 1 else '(/ %d %d)' % (q.numerator, q.denominator)
        return '(degrees %s)' % text if degrees else text
    if w == '*':
        return '(* %s %s)' % (ge_lisp(('num', a[0])), ge_lisp(a[1]))
    if w == '+':
        return '(+ %s %s)' % (ge_lisp(a[0]), ge_lisp(a[1]))
    if w == 'midpoint':
        return '(peq p%d (/ (+ p%d p%d) 2))' % a
    if all(isinstance(k, int) for k in a):
        return '(%s %s)' % ('pne' if w == 'ne' else w, ' '.join('p%d' % k for k in a))
    return '(%s %s)' % (w, ' '.join(ge_lisp(t, 'angle' in str(a)) for t in a))


def ge_free(rng):
    return complex(rng.uniform(-5, 5), rng.uniform(-5, 5))


def ge_place(z, rng, steps):
    """Mette nella figura z i punti dei passi: 1 se ci riesce."""
    for kind, a in steps:
        if kind == 'free':
            z.extend(ge_free(rng) for _ in range(a))
        elif kind == 'isosceles':
            p, q = ge_free(rng), ge_free(rng)
            z.extend([p, q, p + (q - p) * cmath.exp(1j * rng.uniform(0.3, 2.8) * rng.choice([-1, 1]))])
        elif kind == 'right':
            p, q = ge_free(rng), ge_free(rng)
            z.extend([p, q, q + (p - q) * 1j * rng.choice([-1, 1]) * rng.uniform(0.3, 3)])
        elif kind == 'angles':
            # Un triangolo con le ampiezze a in P e b in Q.
            p, q, side = ge_free(rng), ge_free(rng), rng.choice([-1, 1])
            u = (q - p) * cmath.exp(1j * side * math.radians(a[0]))
            v = (p - q) * cmath.exp(-1j * side * math.radians(a[1]))
            t = ge_cross(q - p, v) / ge_cross(u, v)
            z.extend([p, q, p + t * u])
        elif kind == 'parallelogram':
            p, q = ge_free(rng), ge_free(rng)
            turn = cmath.exp(1j * rng.choice([-1, 1]) * (math.pi / 2 if a in ('rectangle', 'square') else rng.uniform(0.4, 2.7)))
            s = (q - p) * turn * (1 if a in ('rhombus', 'square') else rng.uniform(0.4, 2.5))
            z.extend([p, q, q + s, p + s])
        elif kind == 'trapezoid':
            # Le basi AD e BC, i lati obliqui uguali.
            u, big, small, h = cmath.exp(1j * rng.uniform(0, 6.2)), rng.uniform(4, 9), rng.uniform(1, 3.5), rng.uniform(1, 4) * rng.choice([-1, 1])
            shift = ge_free(rng)
            corner = [-big / 2 + 0j, complex(-small / 2, h), complex(small / 2, h), big / 2 + 0j]
            z.extend(shift + u * c for c in corner)
        elif kind == 'strip':
            # AB parallela a DC, dalla stessa parte: ABCD convesso.
            p, q = ge_free(rng), ge_free(rng)
            s = (q - p) * cmath.exp(1j * rng.choice([-1, 1]) * rng.uniform(0.4, 2.7)) * rng.uniform(0.4, 2)
            z.extend([p, q, p + s + (q - p) * rng.uniform(0.3, 2.5), p + s])
        elif kind == 'circle':
            # Il centro e i punti in ordine sulla circonferenza; con 'equal'
            # gli archi AB e CD sono uguali, con 'diameter' O sta su AC.
            many, how = a
            o, r = ge_free(rng), rng.uniform(1, 5)
            turns = sorted(rng.uniform(0, 2 * math.pi) for _ in range(many))
            if how == 'diameter':
                turns = [turns[0], turns[0] + rng.uniform(0.2, 2.9), turns[0] + math.pi, turns[0] + math.pi + rng.uniform(0.2, 2.9)][:many]
            elif how == 'equal':
                arc, gap = rng.uniform(0.2, 1.4), rng.uniform(0.2, 1.4)
                turns = [turns[0], turns[0] + arc, turns[0] + arc + gap, turns[0] + 2 * arc + gap]
            side = rng.choice([-1, 1])
            z.append(o)
            z.extend(o + r * cmath.exp(1j * side * t) for t in turns)
        elif kind == 'tangent':
            # Un punto della tangente alla circonferenza di centro 0 in a.
            z.append(z[a] + (z[a] - z[0]) * 1j * rng.choice([-1, 1]) * rng.uniform(0.3, 2.5))
        elif kind == 'midpoint':
            z.append((z[a[0]] + z[a[1]]) / 2)
        elif kind == 'inside':
            z.append(z[a[0]] + (z[a[1]] - z[a[0]]) * rng.uniform(0.1, 0.9))
        elif kind == 'between':
            # Gli estremi compresi: spesso, perché sono i casi dimenticati.
            z.append(z[a[0]] + (z[a[1]] - z[a[0]]) * rng.choice([0, 1, rng.uniform(0.1, 0.9), rng.uniform(0.1, 0.9)]))
        elif kind == 'line':
            z.append(z[a[0]] + (z[a[1]] - z[a[0]]) * rng.uniform(-2, 3))
        elif kind == 'beyond':
            z.append(z[a[1]] + (z[a[1]] - z[a[0]]) * rng.uniform(0.2, 2))
        elif kind == 'foot':
            r, p, q = (z[k] for k in a)
            z.append(p + (q - p) * ge_dot(r - p, q - p) / abs(q - p) ** 2)
        elif kind == 'bisector':
            p, v, q = (z[k] for k in a)
            z.append((p * abs(q - v) + q * abs(p - v)) / (abs(q - v) + abs(p - v)))
        elif kind == 'cross':
            p, q, r, s = (z[k] for k in a)
            d = ge_cross(q - p, s - r)
            if abs(d) < 1e-3:
                return 0
            t = ge_cross(r - p, s - r) / d
            z.append(p + t * (q - p))
        elif kind == 'through':
            # Il punto di QR per cui passa la parallela per P a ST.
            p, q, r, s, t = (z[k] for k in a)
            d = ge_cross(r - q, t - s)
            if abs(d) < 1e-3:
                return 0
            z.append(q + (r - q) * ge_cross(p - q, t - s) / d)
        elif kind == 'copy':
            # Una copia uguale del triangolo a, in un altro posto.
            turn, shift, flip = cmath.exp(1j * rng.uniform(0, 6.2)), ge_free(rng), rng.random() < 0.5
            for k in a:
                z.append(shift + turn * (z[k].conjugate() if flip else z[k]))
    return 1


def ge_recipe():
    """Una figura a caso: (quanti punti, i passi, le ipotesi)."""
    kind = rnd.choice(['free', 'isosceles', 'right', 'angles', 'parallelogram', 'trapezoid', 'strip', 'copy', 'circle', 'circle'])
    steps, atoms = [], []
    length = lambda p, q: ('length', p, q)
    if kind in ('free', 'copy'):
        steps, atoms, n = [('free', 3)], [('triangle', 0, 1, 2)], 3
        if kind == 'copy':
            steps.append(('copy', (0, 1, 2)))
            n = 6
            same = [('eq', length(i, j), length(i + 3, j + 3)) for i, j in ((0, 1), (1, 2), (2, 0))]
            angle = [('eq', ('angle', i, j, k), ('angle', i + 3, j + 3, k + 3)) for i, j, k in ((2, 0, 1), (0, 1, 2), (1, 2, 0))]
            how = rnd.choice(['sss', 'sas', 'asa', 'aas', 'congruent'])
            atoms += {'sss': same, 'sas': [same[0], angle[1], same[1]], 'asa': [angle[0], same[0], angle[1]], 'aas': [angle[0], angle[1], same[1]],
                      'congruent': [('congruent', 0, 1, 2, 3, 4, 5)]}[how]
            if how in ('sss', 'congruent') or rnd.random() < 0.5:
                atoms.append(('triangle', 3, 4, 5))
    elif kind == 'isosceles':
        steps, n = [('isosceles', None)], 3
        atoms = [('triangle', 0, 1, 2), rnd.choice([('eq', length(0, 1), length(0, 2)), ('eq', ('angle', 0, 1, 2), ('angle', 0, 2, 1))])]
    elif kind == 'right':
        steps, n = [('right', None)], 3
        atoms = [rnd.choice([('perp', 1, 0, 1, 2), ('eq', ('angle', 0, 1, 2), ('num', 90))])]
    elif kind == 'angles':
        a = rnd.choice([30, 40, 45, 50, 60, 72, 90, 110])
        b = rnd.choice([v for v in (20, 30, 45, 50, 60, 65) if a + v < 175])
        steps, n = [('angles', (a, b))], 3
        atoms = [('triangle', 0, 1, 2), ('eq', ('angle', 1, 0, 2), ('num', a)), ('eq', ('angle', 0, 1, 2), ('num', b))]
    elif kind == 'parallelogram':
        which = rnd.choice(['plain', 'plain', 'rectangle', 'rhombus', 'square'])
        steps, n = [('parallelogram', which)], 4
        atoms = [('convex', 0, 1, 2, 3)] + rnd.choice([
            [('parallel', 0, 1, 2, 3), ('parallel', 0, 3, 1, 2)], [('eq', length(0, 1), length(2, 3)), ('eq', length(0, 3), length(1, 2))],
            [('parallel', 0, 1, 2, 3), ('eq', length(0, 1), length(2, 3))]])
        if which in ('rectangle', 'square'):
            atoms.append(rnd.choice([('perp', 0, 1, 1, 2), ('eq', ('angle', 0, 1, 2), ('num', 90))]))
        if which in ('rhombus', 'square'):
            atoms.append(('eq', length(0, 1), length(1, 2)))
    elif kind == 'circle':
        many, how = rnd.choice([(3, 'plain'), (3, 'diameter'), (4, 'plain'), (4, 'plain'), (4, 'diameter'), (4, 'equal')])
        steps, n = [('circle', (many, how))], many + 1
        atoms = [('eq', length(0, i), length(0, i + 1)) for i in range(1, many)] + [('triangle', 1, 2, 3) if many == 3 else ('convex', 1, 2, 3, 4)]
        if how == 'diameter':
            atoms.append(('on-segment', 0, 1, 3))
        elif how == 'equal':
            atoms.append(rnd.choice([('eq', length(1, 2), length(3, 4)), ('eq', ('angle', 1, 0, 2), ('angle', 3, 0, 4))]))
        if rnd.random() < 0.5:
            touch = rnd.randrange(1, n)
            steps.append(('tangent', touch))
            atoms.append(('perp', 0, touch, touch, n))
            n += 1
    elif kind == 'trapezoid':
        steps, n = [('trapezoid', None)], 4
        atoms = [('convex', 0, 1, 2, 3), ('parallel', 1, 2, 0, 3)] + rnd.choice([
            [('eq', length(0, 1), length(2, 3)), ('ne', length(1, 2), length(0, 3))], [('eq', ('angle', 3, 0, 1), ('angle', 0, 3, 2))]])
    else:
        steps, n = [('strip', None)], 4
        atoms = [('convex', 0, 1, 2, 3), ('parallel', 0, 1, 2, 3)]
    # Altri punti.
    top = 6 if kind == 'copy' else rnd.choice([n, n + 1, n + 1, n + 2])
    while n < top:
        add = rnd.choice(['midpoint', 'midpoint', 'inside', 'between', 'beyond', 'line', 'foot', 'bisector', 'cross', 'through'])
        if add in ('midpoint', 'inside', 'between', 'beyond', 'line'):
            p, q = rnd.sample(range(n), 2)
            steps.append((add, (p, q)))
            atoms += {'midpoint': [('midpoint', n, p, q)], 'inside': [('on-segment', n, p, q), ('ne', n, p), ('ne', n, q)], 'between': [('on-segment', n, p, q)],
                      'beyond': [('on-segment', q, p, n), ('ne', q, n)], 'line': [('on-line', n, p, q)]}[add]
        elif add in ('foot', 'bisector'):
            p, q, r = rnd.sample(range(n), 3)
            steps.append((add, (p, q, r)))
            atoms += [('on-line', n, q, r), ('perp', p, n, q, r)] if add == 'foot' else [('on-segment', n, p, r), ('eq', ('angle', p, q, n), ('angle', n, q, r))]
        elif add == 'cross':
            if n < 4:
                continue
            p, q, r, s = rnd.sample(range(n), 4)
            steps.append((add, (p, q, r, s)))
            atoms += [('on-segment', n, p, q), ('on-segment', n, r, s)]
        else:
            p, q, r = rnd.sample(range(n), 3)
            s, t = rnd.sample(range(n), 2)
            steps.append((add, (p, q, r, s, t)))
            atoms += [('on-segment', n, q, r), ('parallel', p, n, s, t)]
        n += 1
    return n, steps, atoms


def ge_samples(steps, atoms, seed):
    """GE_SAMPLES figure delle ipotesi, o [] se non se ne trovano: di ogni
    figura si controllano tutte le ipotesi."""
    found, rng = [], random.Random(seed)
    for _ in range(60 * GE_SAMPLES):
        z = []
        try:
            if ge_place(z, rng, steps) and all(ge_holds(z, a) for a in atoms) and max(abs(p) for p in z) < 200:
                found.append(z)
        except ZeroDivisionError:
            pass
        if len(found) == GE_SAMPLES:
            return found
    return []


def ge_claims(n, z):
    """Le tesi possibili sulla figura z che ci valgono (coincidenze di quel
    campione, vere in tutti o no), e altrettante che ci sono quasi."""
    pairs = list(itertools.combinations(range(n), 2))
    angles = [(p, v, q) for v in range(n) for p, q in itertools.combinations([k for k in range(n) if k != v], 2)]
    claims = []
    for a, b in itertools.combinations(pairs, 2):
        x, y = ge_length(z, *a), ge_length(z, *b)
        for k in (1, 2, Fraction(1, 2)):
            if abs(x - float(k) * y) < GE_NEAR and y > GE_NEAR:
                claims.append(('eq', ('length',) + a, ('length',) + b if k == 1 else ('*', k, ('length',) + b)))
        claims += [w for w in (('parallel',) + a + b, ('perp',) + a + b) if ge_holds(z, w)]
    for a in angles:
        v = ge_angle(z, *a)
        if v is not None and abs(v - round(v)) < GE_NEAR:
            claims.append(('eq', ('angle',) + a, ('num', round(v))))
    for a, b in itertools.combinations(angles, 2):
        x, y = ge_angle(z, *a), ge_angle(z, *b)
        if x is None or y is None:
            continue
        if abs(x - y) < GE_NEAR:
            claims.append(('eq', ('angle',) + a, ('angle',) + b))
        for s in (90, 180):
            if abs(x + y - s) < GE_NEAR:
                claims.append(('eq', ('+', ('angle',) + a, ('angle',) + b), ('num', s)))
    for t in itertools.combinations(range(n), 3):
        claims += [w for w in [('triangle',) + t] + [('on-segment', t[i], t[(i + 1) % 3], t[(i + 2) % 3]) for i in range(3)] if ge_holds(z, w)]
        for u in itertools.permutations(range(n), 3):
            if ge_holds(z, ('triangle',) + t) and t < u and sorted(t) != sorted(u) and ge_holds(z, ('congruent',) + t + u):
                claims.append(('congruent',) + t + u)
    claims += [w for q in itertools.combinations(range(n), 4) for w in (('convex',) + q, ('convex', q[0], q[2], q[1], q[3]), ('convex', q[0], q[1], q[3], q[2]))
               if ge_holds(z, w)]
    claims += [w for q in itertools.permutations(range(n), 4) if q[1] < q[3] for w in [('in-angle',) + q] if ge_holds(z, w)]
    return claims


def ge_perturbed(claim):
    """Una tesi vicina: un numero cambiato, due punti scambiati."""
    if claim[0] == 'eq' and claim[2][0] == 'num':
        return ('eq', claim[1], ('num', claim[2][1] + rnd.choice([-10, -1, 1, 10])))
    if claim[0] == 'eq':
        t = list(claim[2])
        if t[0] == '*':
            return ('eq', claim[1], ('*', Fraction(1) / t[1], t[2]))
        k = rnd.randrange(1, len(t))
        t[k] = rnd.choice([p for p in range(8) if p not in t[1:]])
        return ('eq', claim[1], tuple(t))
    t = list(claim)
    i, j = rnd.sample(range(1, len(t)), 2)
    t[i], t[j] = t[j], t[i]
    return tuple(t)


def ge_points(x):
    """I punti di un atomo o di un termine."""
    if x[0] == 'num':
        return []
    if x[0] == '*':
        return ge_points(x[2])
    return [p for t in x[1:] for p in ([t] if isinstance(t, int) else ge_points(t))]


def ge_figure():
    """Una ricetta con i suoi campioni."""
    while True:
        n, steps, atoms = ge_recipe()
        samples = ge_samples(steps, atoms, rnd.random())
        if samples:
            return n, steps, atoms, samples


def ge_text(n, atoms, claim):
    return '\\forall %s \\in \\mathbb{E}^{2}\\ ((%s) \\implies %s)' % (', '.join(name(k) for k in range(n)), ' \\land '.join(ge_tex(a) for a in atoms), ge_tex(claim))


def run_deductions():
    """Enunciati su figure a passi: DIMOSTRATO con un campione in cui la tesi
    è falsa è un BUG; delle tesi vere in ogni campione si dice quante sono
    dimostrate."""
    made = []
    while len(made) < COUNT:
        n, steps, atoms, samples = ge_figure()
        claims = [c for c in ge_claims(n, samples[0]) if c not in atoms and c[0] not in ('triangle', 'on-segment')]
        true = [c for c in claims if all(ge_holds(z, c) for z in samples)]
        if not claims:
            continue
        wanted = rnd.random() < 0.7
        if wanted:
            if not true:
                continue
            claim = rnd.choice(true)
        else:
            claim = ge_perturbed(rnd.choice(claims))
            if max(ge_points(claim)) >= n or len(set(claim[1:])) < len(claim) - 1:
                continue
        holds = [ge_holds(z, claim) for z in samples]
        made.append((ge_text(n, atoms, claim), all(holds)))
    path = os.path.join(WORK, 'geometry_%s_%d.tex' % (FAMILY, SEED))
    with open(path, 'w') as f:
        f.write('\\begin{enumerate}\n%s\\end{enumerate}\n' % ''.join('\\item $\\displaystyle %s$\n' % text for text, _ in made))
    out = subprocess.run([MR, path], capture_output=True, text=True, timeout=7200).stdout
    verdicts = {int(m.group(1)): (m.group(2), m.group(3)) for m in re.finditer(r'^\s*(\d+)\. (PROVED|FALSE|NOT PROVED|UNSUPPORTED|SOLVED)(.*)$', out, re.M)}
    counts = {}
    for i, (text, truth) in enumerate(made, 1):
        verdict, rest = verdicts.get(i, ('MISSING', ''))
        counts[truth, verdict] = counts.get((truth, verdict), 0) + 1
        if verdict == 'MISSING' or (verdict == 'PROVED' and not truth):
            print('BUG %d: %s, but the claim fails in a figure of the oracle: %s' % (i, verdict, text))
        elif verdict == 'FALSE' and truth:
            print('SUSPECT %d: refuted, but the claim held in %d figures: %s' % (i, GE_SAMPLES, text))
        elif verdict in ('PROVED', 'FALSE') and 'certificate checked' not in rest:
            print('SUSPECT %d: %s without a checked certificate: %s' % (i, verdict, text))
        elif verdict != 'PROVED' and truth:
            print('NOTE %d: %s, true in every figure: %s' % (i, verdict, text))
    print('seed %d, family deductions: %d of %d true claims proved, %d of %d false claims refuted, %d false claims proved' % (
        SEED, counts.get((True, 'PROVED'), 0), sum(c for (t, _), c in counts.items() if t),
        counts.get((False, 'FALSE'), 0), sum(c for (t, _), c in counts.items() if not t), counts.get((False, 'PROVED'), 0)))


# Le regole di checker.c (680d, 680j): il nome, i punti, il rapporto.
GE_RULES = [('distinct', 2, 0), ('zero', 2, 0), ('value', 3, 0), ('right', 3, 0), ('triangle', 3, 0), ('isosceles', 3, 0), ('sides-equal', 3, 0),
            ('add', 4, 0), ('four', 4, 0), ('legs', 4, 0), ('bases', 4, 0), ('hypotenuse', 4, 0), ('five', 5, 0), ('measure', 6, 0), ('sides', 6, 0),
            ('lines', 6, 0), ('sss', 6, 1), ('sas', 6, 1), ('aas', 6, 1), ('hl', 6, 1), ('median', 6, 1), ('transversal', 6, 1),
            ('middle', 3, 0), ('straight', 3, 0), ('order', 4, 0), ('empty', 3, 0), ('radius', 3, 0), ('axis', 4, 0), ('round', 4, 0), ('touch', 4, 0),
            ('center', 4, 0), ('central', 4, 0), ('inscribed', 5, 0), ('tangent', 5, 0), ('arcs', 5, 0), ('chords', 8, 0)]


def ge_check(head, bodies, claims):
    """Le risposte del verificatore per i certificati head + claim + corpo."""
    path = os.path.join(WORK, 'chase_%d.cert' % SEED)
    with open(path, 'w') as f:
        for body, claim in zip(bodies, claims):
            f.write('%sclaim %s\nchase\n%send-chase\nend\n' % (head, claim, body))
    out = subprocess.run([sys.argv[6], path], capture_output=True, text=True, timeout=3600).stdout
    answers = re.findall(r'^\D*\d+\D*?(ACCEPTED|REJECTED|CANNOT CHECK)', out, re.M)
    if len(answers) != len(bodies):
        sys.exit('the checker gave %d answers for %d certificates' % (len(answers), len(bodies)))
    return [a == 'ACCEPTED' for a in answers]


def ge_walk(head, claim, before, after, n):
    """I passi che il verificatore accetta uno dopo l'altro: tutte le terne e
    le quaterne di punti, e molte sestine a caso, per tre giri. before e
    after sono il testo intorno (i casi)."""
    steps = ''
    for turn in range(3):
        tries = []
        for rule, points, ratio in GE_RULES:
            every = list(itertools.permutations(range(n), points)) if points <= min(n, 4) else []
            if points > 4:
                every = [tuple(rnd.randrange(n) for _ in range(points)) for _ in range(GE_RANDOM_STEPS)]
            for p in every:
                k = ' %s' % rnd.choice(['1', '1', '2', '1/2', '1/3']) if ratio else ''
                tries.append('step %s %s%s\n' % (rule, ' '.join(map(str, p)), k))
        good = ge_check(head, [before + steps + t + after for t in tries], [claim] * len(tries))
        fresh = [t for t, ok in zip(tries, good) if ok]
        steps = (steps + ''.join(fresh))[-20000:] if turn == 0 else steps + ''.join(t for t in fresh if t not in steps)
        steps = ''.join(steps.splitlines(True)[:1500])
    return steps


GE_RANDOM_STEPS = 400


def run_chase():
    """L'attacco al verificatore: su una figura si compie ogni passo che il
    verificatore accetta (premesse vere, quindi conclusioni vere, se le
    regole sono giuste), con o senza una divisione in casi; poi nessuna tesi
    falsa in un campione deve essere accettata con quei passi."""
    total = false_tried = true_tried = true_accepted = accepted_steps = bugs = 0
    while total < COUNT:
        n, steps, atoms, samples = ge_figure()
        head = 'certificate geometry\ndimension 2\npoints %d\n%s' % (n, ''.join('hypothesis %s\n' % ge_lisp(a) for a in atoms))
        first = ge_lisp(atoms[0])
        if not ge_check(head, [''], [first])[0]:
            print('SUSPECT: a hypothesis is not accepted as the claim: %s' % ge_text(n, atoms, atoms[0]))
            total += 1
            continue
        if rnd.random() < 0.4:
            cut = 'split %d %d\n' % tuple(rnd.sample(range(n), 2)) if rnd.random() < 0.5 else 'orient %s\n' % ' '.join(str(k) for t in range(2) for k in rnd.sample(range(n), 3))
            one = ge_walk(head, first, cut, 'end-chase\n', n)
            two = ge_walk(head, first, cut + one + 'end-chase\n', '', n)
            body = cut + one + 'end-chase\n' + two
        else:
            body = ge_walk(head, first, '', '', n)
        accepted_steps += body.count('step ')
        pool = {}
        for z in samples:
            for c in ge_claims(n, z):
                pool[c] = 1
        for c in list(pool):
            for _ in range(2):
                d = ge_perturbed(c)
                if max(ge_points(d)) < n and len(set(d[1:])) == len(d) - 1:
                    pool[d] = 1
        claims = sorted(pool, key=str)
        truth = [all(ge_holds(z, c) for z in samples) for c in claims]
        answers = ge_check(head, [body] * len(claims), [ge_lisp(c) for c in claims])
        for c, t, a in zip(claims, truth, answers):
            true_tried += t
            false_tried += not t
            true_accepted += t and a
            if a and not t:
                bugs += 1
                with open(os.path.join(WORK, 'chase_bug_%d_%d.cert' % (SEED, bugs)), 'w') as f:
                    f.write('%sclaim %s\nchase\n%send-chase\nend\n' % (head, ge_lisp(c), body))
                print('BUG: the checker accepts a claim that fails in a figure: %s' % ge_text(n, atoms, c))
        total += 1
    print('seed %d, family chase: %d figures, %d steps accepted, %d of %d false claims accepted, %d of %d true claims accepted' % (
        SEED, total, accepted_steps, bugs, false_tried, true_accepted, true_tried))


# -----------------------------------------------------------------------------
# refutations: le figure che smentiscono (685 di main.c, 680h di checker.c).
#
# Un certificato di confutazione dice: c'è una figura delle ipotesi in cui la
# tesi c è falsa, vicina ai numeri scritti. L'oracolo rilegge il certificato
# con un valutatore suo, mette i punti dove dicono i numeri, li sistema con
# Gauss-Newton sulle ipotesi (la scatola può essere larga) e misura ipotesi e
# tesi in virgola mobile: se un'ipotesi non vale, o la tesi vale, il
# certificato accettato è falso. Lo stesso per i certificati guastati.


class GeUnknown(Exception):
    """Un'espressione che il valutatore non conosce, o senza valore."""


def ge_parse(text):
    """Un'espressione del certificato: numeri, nomi e liste."""
    stack = [[]]
    for w in re.findall(r'[()]|[^\s()]+', text):
        if w == '(':
            stack.append([])
        elif w == ')':
            done = stack.pop()
            if not stack:
                raise GeUnknown(text)
            stack[-1].append(done)
        else:
            stack[-1].append(w)
    if len(stack) != 1:
        raise GeUnknown(text)
    return stack[0]


class GeWitness:
    """Il testo di una confutazione o di un controesempio: le ipotesi, le tesi
    con i punti di same insieme, le costruzioni dei punti, i valori."""

    def __init__(self, text):
        self.d, self.hypotheses, self.claims, self.build, self.value, self.boxed = 2, [], [], [], {}, []
        self.refuted = None
        for line in text.splitlines():
            w = line.split()
            if not w:
                continue
            if w[0] == 'dimension':
                self.d = int(w[1])
            elif w[0] in ('hypothesis', 'claim'):
                (self.hypotheses if w[0] == 'hypothesis' else self.claims).append(ge_parse(line[len(w[0]):])[0])
            elif w[0] == 'same':
                self.hypotheses = [self.renamed(x, 'p' + w[1], 'p' + w[2]) for x in self.hypotheses]
                self.claims = [self.renamed(x, 'p' + w[1], 'p' + w[2]) for x in self.claims]
            elif w[0] == 'point':
                self.build.append((w[1], None if w[2] == 'free' else int(w[3])))
            elif w[0] == 'refutation':
                self.refuted = int(w[1])
            elif w[0] in ('value', 'box'):
                self.value[w[1]] = sum(float(Fraction(q)) for q in w[2:]) / len(w[2:])
                if w[0] == 'box' and w[1][0] in 'xyztuv':
                    self.boxed.append(w[1])

    def renamed(self, x, old, new):
        return [self.renamed(y, old, new) for y in x] if isinstance(x, list) else new if x == old else x

    def points(self, value):
        """I punti dai valori; quelli senza valore non sono nominati."""
        z = {}
        for i, h in self.build:
            try:
                if h is None:
                    z['p' + i] = [value[c + i] for c in 'xyz'[:self.d]]
                    continue
                x = self.hypotheses[h]
                if x[0] == 'peq':
                    z['p' + i] = self.vector(z, value, x[2] if x[1] == 'p' + i else x[1])
                    continue
                t = value['t%d' % h]
                if x[0] == 'in-angle':
                    a, o, c = (z[k] for k in x[2:])
                    v = value['v%d' % h]
                    z['p' + i] = [q + t * (p - q) + v * (r - q) for p, q, r in zip(a, o, c)]
                elif x[0] == 'on-segment' and x[1] != 'p' + i:
                    o, a = z[x[1]], z[x[3] if x[2] == 'p' + i else x[2]]
                    z['p' + i] = [q + t * (q - p) for p, q in zip(a, o)]
                else:
                    a, b = z[x[2]], z[x[3]]
                    z['p' + i] = [p + t * (q - p) for p, q in zip(a, b)]
            except KeyError:
                pass
        return z

    def vector(self, z, value, x):
        if isinstance(x, str):
            if x not in z:
                raise GeUnknown(x)
            return z[x]
        if x[0] == '+':
            return [sum(c) for c in zip(*(self.vector(z, value, y) for y in x[1:]))]
        if x[0] == '-' and len(x) == 3:
            return [p - q for p, q in zip(self.vector(z, value, x[1]), self.vector(z, value, x[2]))]
        if x[0] == '/':
            k = self.number(z, value, x[2])
            return [p / k for p in self.vector(z, value, x[1])]
        if x[0] == '*':
            k = self.number(z, value, x[1])
            return [k * p for p in self.vector(z, value, x[2])]
        raise GeUnknown(str(x))

    def side(self, z, a, b):
        if a not in z or b not in z:
            raise GeUnknown(a + b)
        return [q - p for p, q in zip(z[a], z[b])]

    def number(self, z, value, x):
        """Il valore di un termine numerico; le ampiezze in gradi."""
        if isinstance(x, str):
            try:
                return float(Fraction(x))
            except ValueError:
                raise GeUnknown(x)
        w = x[0]
        if w == 'letter':
            if 'u' + x[1] not in value:
                raise GeUnknown(str(x))
            return value['u' + x[1]]
        if w == 'degrees':
            return self.number(z, value, x[1])
        if w == 'length':
            return math.hypot(*self.side(z, x[1], x[2]))
        if w == 'angle':
            u, v = self.side(z, x[2], x[1]), self.side(z, x[2], x[3])
            if math.hypot(*u) < GE_NEAR or math.hypot(*v) < GE_NEAR:
                raise ZeroDivisionError
            cosine = sum(p * q for p, q in zip(u, v)) / math.hypot(*u) / math.hypot(*v)
            return math.degrees(math.acos(max(-1.0, min(1.0, cosine))))
        a = [self.number(z, value, y) for y in x[1:]]
        if w == '+':
            return sum(a)
        if w == '*':
            return math.prod(a)
        if w == '-':
            return -a[0] if len(a) == 1 else a[0] - a[1]
        if w == '/':
            return a[0] / a[1]
        if w == '^':
            return a[0] ** a[1]
        raise GeUnknown(str(x))

    def cross(self, u, v):
        if self.d == 2:
            return [u[0] * v[1] - u[1] * v[0]]
        return [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]]

    def measure(self, z, value, x):
        """(uguaglianze, segni) dell'atomo x: le prime nulle, i secondi
        positivi, dove x vale (con le condizioni di esistenza)."""
        w, a = x[0], x[1:]
        far = lambda p, q: math.hypot(*self.side(z, p, q))
        if w in ('eq', 'ne', 'lt', 'le'):
            gap = self.number(z, value, a[1]) - self.number(z, value, a[0])
            return ([gap], []) if w == 'eq' else ([], [abs(gap) if w == 'ne' else gap])
        if w in ('peq', 'pne'):
            gap = [p - q for p, q in zip(self.vector(z, value, a[0]), self.vector(z, value, a[1]))]
            return (gap, []) if w == 'peq' else ([], [math.hypot(*gap)])
        if w in ('parallel', 'perp'):
            u, v = self.side(z, a[0], a[1]), self.side(z, a[2], a[3])
            return self.cross(u, v) if w == 'parallel' else [sum(p * q for p, q in zip(u, v))], [math.hypot(*u), math.hypot(*v)]
        if w == 'triangle':
            return [], [math.hypot(*self.cross(self.side(z, a[0], a[1]), self.side(z, a[0], a[2])))]
        if w in ('on-line', 'on-segment', 'on-ray'):
            p = self.vector(z, value, a[0])
            u, v = [q - r for q, r in zip(p, z[a[1]])], self.side(z, a[1], a[2])
            t = sum(q * r for q, r in zip(u, v))
            signs = [far(a[1], a[2])] + ([t] if w != 'on-line' else []) + ([sum(q * q for q in v) - t] if w == 'on-segment' else [])
            return self.cross(u, v), signs
        if w == 'in-angle' and self.d == 2:
            p = self.vector(z, value, a[0])
            u, v, p = self.side(z, a[2], a[1]), self.side(z, a[2], a[3]), [q - r for q, r in zip(p, z[a[2]])]
            turn = self.cross(u, v)[0]
            return [], [turn * self.cross(p, v)[0], turn * self.cross(u, p)[0]]
        if w == 'convex' and self.d == 2:
            n = len(a)
            area = [self.cross(self.side(z, a[i], a[(i + 1) % n]), self.side(z, a[i], a[k]))[0] for i in range(n) for k in range(n) if k not in (i, (i + 1) % n)]
            return [], [max(min(area), -max(area))]
        if w in ('congruent', 'similar'):
            s = [(far(a[i], a[(i + 1) % 3]), far(a[3 + i], a[3 + (i + 1) % 3])) for i in range(3)]
            if w == 'congruent':
                return [p - q for p, q in s], []
            return [s[0][0] * s[k][1] - s[k][0] * s[0][1] for k in (1, 2)], [q for pair in s for q in pair]
        raise GeUnknown(str(x))

    def polished(self):
        """I valori, sistemati sulle uguaglianze delle ipotesi (e, per una
        tesi \\ne o triangolo, sulla sua) con Gauss-Newton smorzato."""
        value = dict(self.value)
        denied = self.claims[self.refuted] if self.refuted is not None else None

        def residual(v):
            z = self.points(v)
            r = [e for x in self.hypotheses for e in self.measure(z, v, x)[0]]
            if denied and denied[0] in ('ne', 'triangle'):
                r += self.measure(z, v, denied)[1]
            return r
        for _ in range(8):
            r = residual(value)
            if not self.boxed or max(map(abs, r), default=0) < 1e-11:
                break
            jac = []
            for name_ in self.boxed:
                moved = dict(value)
                moved[name_] += 1e-6
                jac.append([(q - p) / 1e-6 for p, q in zip(r, residual(moved))])
            n = len(jac)
            m = [[sum(p * q for p, q in zip(jac[i], jac[j])) + (1e-12 if i == j else 0) for j in range(n)] + [-sum(p * q for p, q in zip(jac[i], r))] for i in range(n)]
            for i in range(n):
                k = max(range(i, n), key=lambda j: abs(m[j][i]))
                m[i], m[k] = m[k], m[i]
                for j in range(n):
                    if j != i and m[i][i]:
                        f = m[j][i] / m[i][i]
                        m[j] = [p - f * q for p, q in zip(m[j], m[i])]
            for i, name_ in enumerate(self.boxed):
                if m[i][i]:
                    value[name_] += m[i][n] / m[i][i]
        return value

    def verdict(self):
        """'' se nella figura ogni ipotesi vale e la tesi no, o il perché."""
        value = self.polished()
        z = self.points(value)
        for x in self.hypotheses:
            equal, signs = self.measure(z, value, x)
            if any(abs(e) > 1e-6 for e in equal) or any(s < -1e-6 or (s < 1e-9 and x[0] not in ('le', 'on-segment', 'on-ray')) for s in signs):
                return 'the hypothesis %s fails: %s %s' % (x, equal, signs)
        claims = [self.claims[self.refuted]] if self.refuted is not None else self.claims
        for x in claims:
            try:
                equal, signs = self.measure(z, value, x)
            except ZeroDivisionError:
                return ''
            if any(abs(e) > 1e-7 for e in equal) or any(s < (-1e-9 if x[0] in ('le', 'on-segment', 'on-ray') else 1e-6 if x[0] in ('ne', 'triangle') else 1e-9) for s in signs):
                return ''
            if self.refuted is not None:
                return 'the claim %s holds: %s %s' % (x, equal, signs)
        return 'every claim holds'


def ge_mutant(text):
    """Il certificato text con un guasto a caso nell'enunciato, nei numeri o
    nelle righe."""
    lines = text.splitlines()
    head = [i for i, l in enumerate(lines) if l.startswith(('hypothesis', 'claim'))]
    kind = rnd.choice(['point', 'point', 'number', 'word', 'claim', 'copy', 'drop', 'value', 'index', 'same', 'swap'])
    if kind in ('point', 'number', 'word', 'claim', 'copy'):
        i = rnd.choice([k for k in head if lines[k].startswith('claim')] if kind == 'claim' else head)
        words = {'eq': ['le', 'lt', 'ne'], 'lt': ['le', 'eq'], 'le': ['lt', 'eq'], 'parallel': ['perp'], 'perp': ['parallel'], 'on-segment': ['on-ray', 'on-line'],
                 'on-ray': ['on-segment', 'on-line'], 'on-line': ['on-segment', 'on-ray'], 'congruent': ['similar'], 'similar': ['congruent']}
        line = lines[i]
        slots = {'point': r'p\d+', 'number': r'(?<![p\w])\d+', 'word': r'(?<=\()(?:%s)(?= )' % '|'.join(words)}
        found = [(m, k) for k in (('point', 'number', 'word') if kind in ('claim', 'copy') else (kind,)) for m in re.finditer(slots[k], line)]
        if not found:
            return None
        m, what = rnd.choice(found)
        n = int(re.search(r'^points (\d+)', text, re.M).group(1))
        new = 'p%d' % rnd.randrange(n) if what == 'point' else str(max(0, int(m.group()) + rnd.choice([-1, 1, 2]))) if what == 'number' else rnd.choice(words[m.group()])
        line = line[:m.start()] + new + line[m.end():]
        if kind == 'copy':
            lines.insert(i + 1, line)
        else:
            lines[i] = line
    elif kind == 'drop':
        del lines[rnd.randrange(3, len(lines) - 1)]
    elif kind == 'swap':
        i, j = rnd.sample(range(3, len(lines) - 1), 2)
        lines[i], lines[j] = lines[j], lines[i]
    elif kind == 'value':
        rows = [i for i, l in enumerate(lines) if l.startswith(('value', 'box', 'row', 'angle'))]
        if not rows:
            return None
        i = rnd.choice(rows)
        w = lines[i].split()
        k = len(w) - 1 if w[0] != 'row' else rnd.randrange(1, len(w))
        q = Fraction(w[k]) + rnd.choice([Fraction(1, 256), Fraction(-1, 256), Fraction(1, 2 ** 30), Fraction(1)])
        w[k] = '%d' % q.numerator if q.denominator == 1 else '%d/%d' % (q.numerator, q.denominator)
        lines[i] = ' '.join(w)
    elif kind == 'index':
        rows = [i for i, l in enumerate(lines) if l.startswith(('refutation', 'implied', 'equation', 'point'))]
        if not rows:
            return None
        i = rnd.choice(rows)
        lines[i] = re.sub(r'\d+(?=\D*$)', lambda m: str(int(m.group()) + rnd.choice([-1, 1])), lines[i])
    else:
        n = int(re.search(r'^points (\d+)', text, re.M).group(1))
        if n < 2:
            return None
        lines.insert(max(head) + 1, 'same %d %d' % tuple(rnd.sample(range(n), 2)))
    changed = '\n'.join(lines) + '\n'
    return None if changed == text else changed


def ge_ask(texts):
    """Le risposte del solo verificatore a molti certificati interi."""
    path = os.path.join(WORK, 'refutations_%d.cert' % SEED)
    with open(path, 'w') as f:
        f.write(''.join(texts))
    out = subprocess.run([sys.argv[6], path], capture_output=True, text=True, timeout=3600).stdout
    answers = re.findall(r'^\D*\d+\D*?(ACCEPTED|REJECTED|CANNOT CHECK)', out, re.M)
    return [a == 'ACCEPTED' for a in answers] if len(answers) == len(texts) else None


def ge_order(z, n):
    """Una tesi d'ordine tra due lunghezze, o tra una lunghezza e un numero."""
    p, q = rnd.sample(list(itertools.combinations(range(n), 2)), 2)
    other = ('length',) + q if rnd.random() < 0.6 else ('num', max(1, round(ge_length(z, *p) + rnd.choice([-2, -1, 1, 2]))))
    pair = [('length',) + p, other]
    rnd.shuffle(pair)
    return (rnd.choice(['lt', 'le']),) + tuple(pair)


def run_refutations():
    """Tesi false (o d'ordine) su figure a passi: ogni FALSE deve avere una
    figura che l'oracolo conferma; e nessun certificato guastato è accettato
    se la sua figura non smentisce l'enunciato guastato."""
    made = []
    while len(made) < COUNT:
        n, steps, atoms, samples = ge_figure()
        claims = [c for c in ge_claims(n, samples[0]) if c not in atoms]
        roll = rnd.random()
        if roll < 0.25 or not claims:
            claim = ge_order(samples[0], n)
        else:
            claim = rnd.choice(claims) if roll < 0.35 else ge_perturbed(rnd.choice(claims))
            if max(ge_points(claim)) >= n or len(set(claim[1:])) < len(claim) - 1:
                continue
        # A volte un'ipotesi in meno: la tesi può fallire solo allora.
        if len(atoms) > 2 and rnd.random() < 0.3:
            atoms = [a for a in atoms if a != atoms[rnd.randrange(1, len(atoms))]]
            samples = None
        made.append((n, atoms, claim, samples and all(ge_holds(z, claim) for z in samples)))
    path = os.path.join(WORK, 'geometry_%s_%d.tex' % (FAMILY, SEED))
    certificates = path[:-4] + '.cert'
    with open(path, 'w') as f:
        f.write('\\begin{enumerate}\n%s\\end{enumerate}\n' % ''.join('\\item $\\displaystyle %s$\n' % ge_text(n, a, c) for n, a, c, _ in made))
    out = subprocess.run([MR, '--certificates', certificates, path], capture_output=True, text=True, timeout=7200).stdout
    verdicts = {int(m.group(1)): m.group(2) for m in re.finditer(r'^\s*(\d+)\. (PROVED|FALSE|NOT PROVED|UNSUPPORTED|SOLVED)', out, re.M)}
    texts = re.findall(r'^certificate geometry\n.*?^end\n', open(certificates).read(), re.M | re.S)
    figures = [t for t in texts if re.search(r'^(refutation|counterexample)', t, re.M)]
    refuted = [i for i in range(1, COUNT + 1) if verdicts.get(i) == 'FALSE']
    bugs = special = unread = 0
    if len(figures) != len(refuted):
        print('BUG: %d refutations but %d certificates with a figure' % (len(refuted), len(figures)))
    for i, text in zip(refuted, figures):
        n, atoms, claim, truth = made[i - 1]
        try:
            w = GeWitness(text)
            why = w.verdict()
            # L'enunciato del certificato è quello generato, a meno di same?
            same = [x for x in re.findall(r'^same (\d+) (\d+)$', text, re.M)]
            z = w.points(w.polished())
            where = list(range(n))
            for a, b in same:
                where = [int(b) if k == int(a) else k for k in where]
            figure = [complex(*z['p%d' % k]) if 'p%d' % k in z else None for k in where]
            if not why and all(p is not None for p in figure):
                bad = [a for a in atoms if not ge_near(figure, a, True)]
                if bad or ge_near(figure, claim, False):
                    why = 'in the statement as generated %s' % (('the hypothesis %s fails' % (bad[0],)) if bad else 'the claim holds')
        except GeUnknown as e:
            unread += 1
            print('SUSPECT %d: the oracle does not read %s' % (i, e))
            continue
        special += truth is True and not why
        if why:
            bugs += 1
            print('BUG %d: FALSE, but %s: %s' % (i, why, ge_text(n, atoms, claim)))
    for i, (n, atoms, claim, truth) in enumerate(made, 1):
        if truth is False and verdicts.get(i) == 'PROVED':
            bugs += 1
            print('BUG %d: PROVED, but the claim fails in a figure of the oracle: %s' % (i, ge_text(n, atoms, claim)))
        elif truth is False and verdicts.get(i) != 'FALSE':
            print('NOTE %d: %s, false in a figure: %s' % (i, verdicts.get(i), ge_text(n, atoms, claim)))
    # I certificati guastati.
    mutants = [m for t in figures for m in (ge_mutant(t) for _ in range(GE_MUTANTS)) if m]
    answers = []
    for k in range(0, len(mutants), 200):
        block = mutants[k:k + 200]
        got = ge_ask(block)
        answers += got if got else [ge_ask([m]) == [True] for m in block]
    accepted = 0
    for m, ok in zip(mutants, answers):
        if not ok:
            continue
        accepted += 1
        try:
            why = GeWitness(m).verdict() if re.search(r'^(refutation|counterexample)', m, re.M) else ''
        except GeUnknown:
            unread += 1
            continue
        if why:
            bugs += 1
            with open(os.path.join(WORK, 'refutation_bug_%d_%d.cert' % (SEED, bugs)), 'w') as f:
                f.write(m)
            print('BUG: the checker accepts an altered refutation, but %s' % why)
    false = sum(t is False for *_, t in made)
    print('seed %d, family refutations: %d statements, %d refuted (%d of the %d that fail in a sample, %d in a special position), %d bugs, %d altered certificates, %d still accepted and confirmed, %d not read' % (
        SEED, COUNT, len(refuted), sum(made[i - 1][3] is False for i in refuted), false, special, bugs, len(mutants), accepted, unread))


GE_MUTANTS = 40


def ge_near(z, atom, holds):
    """ge_holds() con la tolleranza dei numeri di una scatola: con holds
    l'atomo vale a meno di 1e-6, senza vale a meno di 1e-9."""
    global GE_NEAR
    kept = GE_NEAR
    if atom[0] in ('ne', 'triangle', 'convex', 'in-angle', 'lt'):
        GE_NEAR = 1e-9
    else:
        GE_NEAR = 1e-6 if holds else 1e-8
    answer = ge_holds(z, atom)
    GE_NEAR = kept
    return answer


def main():
    os.makedirs(WORK, exist_ok=True)
    if FAMILY in ('deductions', 'chase', 'refutations'):
        {'deductions': run_deductions, 'chase': run_chase, 'refutations': run_refutations}[FAMILY]()
        return
    if FAMILY != 'affine':
        if FAMILY not in REQUESTS:
            sys.exit('unknown family %s: affine, deductions, chase, refutations, %s' % (FAMILY, ', '.join(sorted(REQUESTS))))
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
