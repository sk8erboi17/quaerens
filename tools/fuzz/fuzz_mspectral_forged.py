#!/usr/bin/env python3
"""Certificati alterati delle famiglie con uno o più parametri (capitoli 297 e
298 di checker.c): il verificatore non deve accettarne uno falso.

Uso: python3 -I fuzz_mspectral_forged.py <mathresearcher> <checker> <seme> <problemi> <mutanti per problema> <cartella di lavoro> [systems|vectors|letters]

Prende i problemi a caso di fuzz_mspectral_cells.py, o con `systems` quelli
di fuzz_mspectral_systems.py, con `vectors` quelli di
fuzz_mspectral_vectors.py, con `letters` quelli di fuzz_mspectral_letters.py,
che stanno nella stessa cartella, e il certificato che il motore scrive per ognuno. Ogni mutante cambia una o due cose: un
numero, una riga tolta, ripetuta o scambiata con la successiva, un blocco
(uno strato, un fattore speciale, una radice) tolto con il suo conteggio
aggiornato, una lettera o una cifra della sorgente o della risposta. Altri
mutanti cambiano il modo in cui la sorgente si legge: un numero diventa due
numeri accostati, o la lettera legata prende il nome I e davanti alla matrice
compare una I, che allora non è l'identità.

Un mutante accettato con la stessa sorgente e la stessa risposta dimostra lo
stesso teorema: può succedere, per esempio con un punto campione diverso
dello stesso intervallo. Se sorgente o risposta cambiano, l'oracolo
dell'altro script decide se la nuova affermazione è vera.

BUG: un mutante accettato la cui affermazione è falsa per l'oracolo, o con
due numeri accostati o la I legata letta come identità nella sorgente.
SUSPECT: un mutante accettato che l'oracolo non sa leggere, o un certificato
di partenza rifiutato.
"""
import importlib.util
import random
import re
import subprocess
import sys
from fractions import Fraction as Q
from pathlib import Path

sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location('letters', Path(__file__).resolve().with_name('fuzz_mspectral_letters.py'))
letters = importlib.util.module_from_spec(spec)
spec.loader.exec_module(letters)
vectors = letters.vectors
systems, cells = vectors.systems, vectors.cells


def text_line(lines, word):
    """Il testo scritto in esadecimale nella riga source o answer."""
    k = next(i for i, x in enumerate(lines) if x.startswith(word + ' '))
    return k, bytes.fromhex(lines[k].split()[2]).decode()


def write_text(lines, word, text):
    k, _ = text_line(lines, word)
    raw = text.encode()
    lines[k] = f'{word} {len(raw)} {raw.hex()}'


def mutate_text(rng, text):
    places = [m for m in re.finditer(r'(?<![\^{_])\d+|\\le|\\ge|\\ne|<|>|\\mathbb\{[RC]\}\}\(|\\lor|\\land| [+-] |-', text)]
    if not places:
        return text + ' '
    m = rng.choice(places)
    w = m.group()
    if w.isdigit():
        new = str(max(0, int(w) + rng.choice([-1, 1, 2])))
    elif w.startswith('\\mathbb'):
        new = w.replace('R', 'C') if 'R' in w else w.replace('C', 'R')
    else:
        new = rng.choice(['\\le', '\\ge', '<', '>', '\\ne', '\\lor', '\\land', ' + ', ' - ', ''])
    return text[:m.start()] + new + text[m.end():]


def misread(rng, lines):
    """La sorgente scritta in modo che solo un lettore che sbaglia vi ritrovi
    la matrice di partenza."""
    lines = list(lines)
    source, answer = text_line(lines, 'source')[1], text_line(lines, 'answer')[1]
    bound = re.search(r'(?:\\forall|\\exists|\\\{)\s*([a-z])', source)
    if rng.random() < 0.5 and bound and '\\begin{pmatrix}' in source:
        name = lambda text: re.sub(rf'(?<![A-Za-z\\]){bound.group(1)}(?![A-Za-z])', 'I', text)
        write_text(lines, 'source', name(source).replace('\\begin{pmatrix}', 'I \\begin{pmatrix}', 1))
        write_text(lines, 'answer', name(answer))
        return lines
    m = rng.choice(list(re.finditer(r'(?<![\^{_\d])\d+', source)) or [None])
    if m:
        factor = rng.choice(['1 ' + m.group(), m.group() + '\\,1', '1~' + m.group(), m.group() + ' 1', m.group() + '\\frac{1}{1}'])
        write_text(lines, 'source', source[:m.start()] + factor + source[m.end():])
    return lines


def misreading(source):
    """Perché nessun lettore deve accettare questa sorgente, o None."""
    if re.search(r'\d(?:\s|~|\\[,;:! ])+\d', source):
        return 'two numbers next to each other'
    if re.search(r'(?<![\^_{\d])\d+(?:\s|\\,)*\\[dt]?frac\{\d+\}\{\d+\}', source):
        return 'a mixed number read as a product'
    if re.search(r'(?:\\forall|\\exists|\\\{)[^\\]*I', source) and 'I \\begin' in source:
        return 'the bound I is read as the identity'
    return None


def mutate(rng, lines):
    if rng.random() < 0.05:
        return misread(rng, lines)
    lines = list(lines)
    for _ in range(rng.choice([1, 1, 1, 2, 2, 3])):
        kind = rng.random()
        body = [i for i, x in enumerate(lines) if i > 2 and not x.startswith(('answer', 'end'))]
        numbered = [i for i in body if re.search(r'\d', lines[i])]
        # Un polinomio caratteristico da solo ha poche righe oltre ai testi.
        if not numbered:
            kind = 1
        if kind < 0.45:
            k = rng.choice(numbered)
            numbers = list(re.finditer(r'-?\d+', lines[k]))
            m = rng.choice(numbers)
            new = str(rng.choice([int(m.group()) + rng.choice([-2, -1, 1, 2]), -int(m.group()), 0, 1]))
            lines[k] = lines[k][:m.start()] + new + lines[k][m.end():]
        elif kind < 0.55:
            del lines[rng.choice(body)]
        elif kind < 0.60:
            k = rng.choice(body)
            lines.insert(k, lines[k])
        elif kind < 0.65:
            k = rng.choice(body)
            lines[k], lines[k + 1] = lines[k + 1], lines[k]
        elif kind < 0.73:
            # Una radice in meno, con il suo intervallo.
            k = next((i for i, x in enumerate(lines) if x.startswith('roots ')), None)
            n = int(lines[k].split()[1]) if k is not None and lines[k].split()[1:] and lines[k].split()[1].isdigit() else 0
            if n:
                j = rng.randrange(n)
                if k + 1 + n + j < len(lines):
                    del lines[k + 1 + n + j]
                del lines[k + 1 + j]
                lines[k] = f'roots {n - 1}'
        elif kind < 0.78:
            # Un fattore speciale in meno.
            k = next((i for i, x in enumerate(lines) if x.startswith('exceptional ')), None)
            starts = [i for i, x in enumerate(lines) if x.startswith('modulus ')]
            stop = next((i for i, x in enumerate(lines) if x.startswith('roots ')), None)
            if k is not None and starts and stop:
                j = rng.randrange(len(starts))
                del lines[starts[j]:(starts + [stop])[j + 1]]
                lines[k] = f'exceptional {len(starts) - 1}'
        elif kind < 0.92:
            write_text(lines, 'answer', mutate_text(rng, text_line(lines, 'answer')[1]))
        else:
            write_text(lines, 'source', mutate_text(rng, text_line(lines, 'source')[1]))
    return lines


ENTRY = re.compile(r'([+-]?)(\d*)(a?)(?:\^\{(\d+)\})?')


def read_matrix(text, square=True):
    rows = []
    for row in text.split('\\\\'):
        rows.append([])
        for cell in row.split('&'):
            cell = cell.replace(' ', '')
            p = []
            if not cell or not re.fullmatch(r'(?:[+-]?(?:\d+(?:a(?:\^\{\d+\})?)?|a(?:\^\{\d+\})?))+', cell):
                raise ValueError(cell)
            for sg, c, a, e in ENTRY.findall(cell):
                if c or a:
                    p = cells.padd(p, [Q(0)] * (int(e) if e else 1 if a else 0) + [Q(int(c) if c else 1) * (-1 if sg == '-' else 1)])
            rows[-1].append(p)
    if len({len(r) for r in rows} | ({len(rows)} if square else set())) != 1:
        raise ValueError('shape')
    return rows


def false_claim(source, answer, rng):
    """None se l'oracolo conferma l'affermazione, altrimenti il motivo."""
    source = source.replace('\\displaystyle ', '')
    matrix = r'\\operatorname\{(\w+)\}_\{\\mathbb\{([RC])\}\}\(\\begin\{pmatrix\}(.*)\\end\{pmatrix\}\)'
    m = re.fullmatch(r'\\\{a \\in \\mathbb\{R\} \\mid ' + matrix + r'\\\}', source)
    names, answer = cells.read_names(answer)
    if m:
        a = read_matrix(m.group(3))
        holds, ends = cells.read_condition(answer, names)
        wrong = [t for t in cells.points(ends + cells.special(a), rng) if holds(t) != cells.diagonalizable(a, t, m.group(2))]
        return f'wrong at {float(wrong[0])}' if wrong else None
    m = re.fullmatch(r'\\forall a \\in \\mathbb\{R\}\\ \(' + matrix + r'\)', source)
    shown = re.fullmatch(r'\\left\(a \\mapsto (.*)\\right\)', answer)
    if not m or not shown:
        raise ValueError(source)
    a, shown = read_matrix(m.group(3)), shown.group(1)
    rows = [(shown, '\\mathbb{R}')]
    if shown.startswith('\\begin{cases}'):
        rows = [r.rsplit(' & ', 1) for r in shown[len('\\begin{cases}'):-len('\\end{cases}')].split(' \\\\ ')]
    read = [(v, *cells.read_condition(c, names)) for v, c in rows]
    for t in cells.points([e for r in read for e in r[2]] + cells.special(a), rng):
        here = [v for v, holds, _ in read if holds(t)]
        if len(here) != 1:
            return f'{len(here)} rows hold at {float(t)}'
        reason = cells.check_value(here[0], a, t, m.group(1), m.group(2))
        if reason:
            return f'{reason} at {float(t)}'
    return None


def false_vectors(source, answer, rng):
    """Come false_claim(), per i vettori e le fattorizzazioni."""
    source = source.replace('\\displaystyle ', '')
    m = re.fullmatch(r'\\forall a \\in \\mathbb\{R\}\\ \(\\operatorname\{(\w+)\}_\{\\mathbb\{([RC])\}\}\(\\begin\{pmatrix\}(.*)\\end\{pmatrix\}\)\)', source)
    op = m.group(1)
    return vectors.problem(answer, op, read_matrix(m.group(3), op != 'LU'), m.group(2), rng)


class Form:
    """Una forma di primo grado nelle incognite con coefficienti polinomi in
    a: part[0] è il termine noto, part[i] il coefficiente dell'incognita i."""

    def __init__(self, part):
        self.part = part

    def __add__(self, other, k=1):
        return Form([cells.padd(x, y, k) for x, y in zip(self.part, other.part)])

    def __sub__(self, other):
        return self.__add__(other, -1)

    def __neg__(self):
        return Form([[-c for c in p] for p in self.part])

    def __pos__(self):
        return self

    def __mul__(self, other):
        if any(self.part[1:]) and any(other.part[1:]):
            raise ValueError('not linear')
        if any(self.part[1:]):
            self, other = other, self
        return Form([cells.pmul(self.part[0], p) for p in other.part])


def read_system(names, body):
    """Le righe (coefficienti, termine noto) del sistema scritto in body."""
    if body.startswith('\\begin{cases}'):
        body = body[len('\\begin{cases}'):-len('\\end{cases}')]
        lines = body.split('\\\\')
    else:
        lines = body.split('\\land')
    zero = [[] for _ in range(len(names) + 1)]
    known = {'a': Form([[Q(0), Q(1)]] + zero[1:]), 'N': lambda k: Form([cells.trim([Q(k)])] + zero[1:])}
    for i, x in enumerate(names):
        known[f'u{i}'] = Form(zero[:i + 1] + [[Q(1)]] + zero[i + 2:])
    rows = []
    for line in lines:
        s = re.sub(r'\^\{(\d+)\}', r'^\1', line).replace(' ', '')
        for i, x in sorted(enumerate(names), key=lambda p: -len(p[1])):
            s = s.replace(x, f'<{i}>')
        s = re.sub(r'(?<![\^\d<])(\d+)(?!>)', r'N(\1)', s)
        s = re.sub(r'<(\d+)>', r'u\1', s)
        s = re.sub(r'a\^(\d+)', lambda m: '*'.join('a' * int(m.group(1))) if int(m.group(1)) else 'N(1)', s)
        s = re.sub(r'(\)|a|u\d)(?=[aNu(])', r'\1*', s)
        if not re.fullmatch(r'[N0-9au()+\-*=]+', s) or s.count('=') != 1 or '**' in s:
            raise ValueError(line)
        left, right = (eval(x, {'__builtins__': {}}, known) for x in s.split('='))
        d = left - right
        rows.append(d.part[1:] + [[-c for c in d.part[0]]])
    return rows


def false_system(source, answer, rng):
    """Come false_claim(), per una famiglia o un insieme di sistemi."""
    source = source.replace('\\displaystyle ', '')
    system = r'\\\{\(([^()]*)\) \\in \\mathbb\{R\}\^\{(\d)\} \\mid (.*)\\\}'
    names, answer = cells.read_names(answer)
    family = re.fullmatch(r'\\forall a \\in \\mathbb\{R\}\\ ' + system, source)
    chosen = re.fullmatch(r'\\\{a \\in \\mathbb\{R\} \\mid ' + system + r' (=|\\ne) \\emptyset\\\}', source)
    m = family or chosen
    letters = [x.strip() for x in m.group(1).split(',')]
    if len(letters) != int(m.group(2)):
        raise ValueError(source)
    rows = read_system(letters, m.group(3))
    if chosen:
        holds, ends = cells.read_condition(answer, names)
        wrong = [t for t in cells.points(ends + systems.special(rows), rng) if holds(t) != (systems.empty(rows, t) == (m.group(4) == '='))]
        return f'wrong at {float(wrong[0])}' if wrong else None
    lines = [(answer, '\\mathbb{R}')]
    if answer.startswith('\\begin{cases}'):
        lines = [r.rsplit(' & ', 1) for r in answer[len('\\begin{cases}'):-len('\\end{cases}')].split(' \\\\ ')]
    read = [(v, *cells.read_condition(c, names)) for v, c in lines]
    for t in cells.points([e for r in read for e in r[2]] + systems.special(rows), rng):
        here = [v for v, holds, _ in read if holds(t)]
        if len(here) != 1:
            return f'{len(here)} rows hold at {float(t)}'
        reason = systems.check_set(here[0], rows, t)
        if reason:
            return f'{reason} at {float(t)}'
    return None


def ask(checker, work, texts):
    path = work / 'mutants.cert'
    path.write_text('\n\n'.join(texts) + '\n')
    out = subprocess.run([checker, str(path)], capture_output=True, text=True, timeout=900).stdout
    got = re.findall(r'^ *\d+\. (\w+)', out, re.M)
    return got if len(got) == len(texts) else None


def main():
    engine, checker = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
    seed, count, each, work = int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5]), Path(sys.argv[6]).resolve()
    work.mkdir(parents=True, exist_ok=True)
    rng, mode = random.Random(seed), (sys.argv[7:] or ['spectra'])[0]
    judge = {'spectra': false_claim, 'systems': false_system, 'vectors': false_vectors, 'letters': letters.false_letters}[mode]
    tally = {'problems': 0, 'mutants': 0, 'rejected': 0, 'same theorem': 0, 'another true theorem': 0, 'SUSPECT': 0, 'BUG': 0}
    while tally['problems'] < count:
        m, field = cells.random_matrix(rng), rng.choice('RRC')
        a = cells.matrix_tex(m)
        if mode == 'vectors':
            op, field, m = vectors.random_request(rng)
            request = f'\\forall a \\in \\mathbb{{R}}\\ (\\operatorname{{{op}}}_{{\\mathbb{{{field}}}}}({cells.matrix_tex(m)}))'
        elif mode == 'letters':
            names, op, field, m = letters.random_request(rng)
            request = letters.request_tex(names, op, field, letters.matrix_tex(m))
        elif mode == 'systems':
            rows = systems.random_system(rng)
            s = systems.system_tex(rows, rng.choice(systems.NAMES[len(rows[0]) - 1]), rng)
            request = f'\\forall a \\in \\mathbb{{R}}\\ {s}' if rng.random() < 0.6 else f'\\{{a \\in \\mathbb{{R}} \\mid {s} {rng.choice(["=", chr(92) + "ne"])} \\emptyset\\}}'
        elif rng.random() < 0.6:
            request = f'\\{{a \\in \\mathbb{{R}} \\mid \\operatorname{{Diagonalizable}}_{{\\mathbb{{{field}}}}}({a})\\}}'
        else:
            op = rng.choice(['Spec', 'AlgebraicMultiplicities', 'GeometricMultiplicities'])
            request = f'\\forall a \\in \\mathbb{{R}}\\ (\\operatorname{{{op}}}_{{\\mathbb{{{field}}}}}({a}))'
        path, cert = work / 'in.tex', work / 'in.cert'
        path.write_text('\\begin{enumerate}\n\\item $\\displaystyle ' + request + '$\n\\end{enumerate}\n')
        cert.write_text('')
        subprocess.run([str(engine), '--certificates', str(cert), str(path)], capture_output=True, timeout=300, cwd=work)
        original = cert.read_text().strip()
        if not re.search(r'family parameter-(cells|letters)-v1', original):
            continue
        tally['problems'] += 1
        lines = original.split('\n')
        mutants = [lines] + [mutate(rng, lines) for _ in range(each)]
        got = ask(str(checker), work, ['\n'.join(x) for x in mutants])
        if got is None:
            # Un'alterazione ha cambiato il numero dei certificati letti: uno alla volta.
            got = [(ask(str(checker), work, ['\n'.join(x)]) or ['REJECTED'])[0] for x in mutants]
        if got[0] != 'ACCEPTED':
            tally['SUSPECT'] += 1
            print(f'SUSPECT the original certificate is {got[0]}: {request}')
        theorem = text_line(lines, 'source')[1], text_line(lines, 'answer')[1]
        for x, verdict in list(zip(mutants, got))[1:]:
            tally['mutants'] += 1
            if verdict != 'ACCEPTED':
                tally['rejected'] += 1
                continue
            claim = text_line(x, 'source')[1], text_line(x, 'answer')[1]
            if misreading(claim[0]):
                tally['BUG'] += 1
                print(f'BUG accepted {claim}: {misreading(claim[0])}')
                continue
            if claim == theorem:
                tally['same theorem'] += 1
                continue
            try:
                reason = judge(*claim, rng)
            except (ValueError, AttributeError, IndexError, SyntaxError, TypeError, KeyError, NameError) as e:
                tally['SUSPECT'] += 1
                print(f'SUSPECT unreadable accepted mutant {claim}: {e!r}')
                continue
            tally['BUG' if reason else 'another true theorem'] += 1
            if reason:
                print(f'BUG accepted {claim}: {reason}')
    print(', '.join(f'{k}: {v}' for k, v in tally.items()))


if __name__ == '__main__':
    main()
