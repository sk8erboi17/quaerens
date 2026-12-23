#!/usr/bin/env python3
"""Certificati alterati di proposito: il verificatore non deve accettarne uno falso.

Uso:
    python3 -I tools/fuzz/fuzz_tampered_certificates.py CHECKER CERTIFICATI CARTELLA [--seed N] [--mutants N]

CHECKER è l'eseguibile del verificatore (cc -std=c11 -O2 -o checker quaerens/checker.c).
CERTIFICATI è un file di certificati accettati, per esempio quello scritto da
    mathresearcher --cs --certificates FILE blocco.tex
su un blocco di triple di quaerens/tests/all.tex, o da mathresearcher --certificates
FILE su un blocco di enunciati sugli interi (i certificati statement). CARTELLA è la cartella di lavoro,
fuori dal repository: ci vanno i mutanti e le risposte.

Che cosa fa. Prende i certificati program e statement (capitoli 206 e 207
di checker.c), cost e improve (capitoli 220 e 221) e li altera in molti modi: la voce (un numero, una relazione, un'operazione, una
lettera, una parte della pre o della postcondizione, l'invariante, le
parentesi, l'insieme di una lettera), i figli (uno tolto, uno preso da un
altro certificato, un numero cambiato nell'enunciato, holds al posto di
fails e viceversa, kind diverso), le lettere nuove (declare e ghost), la
forma (versione, conteggi dei byte); in un certificato cost o improve
anche i prezzi del modello, la formula, il denominatore, le aggiunte agli
invarianti, il contatore, le copie, le regioni, il candidato, le relazioni
dei confronti, le parti. Poi chiede al verificatore che cosa ne pensa, e per
ogni mutante accettato chiede all'oracolo se è falso.

L'oracolo è indipendente: non usa il motore né il verificatore. È un
interprete del nucleo del linguaggio dei programmi scritto qui
(INSTRUCTION.md 5.12, "The core language: syntax and semantics"), che esegue
la tripla su una finestra di ingressi piccoli con interi esatti: un
ingresso da cui un'esecuzione divide per zero, fa fallire un'asserzione,
porta una lettera fuori dal suo insieme o finisce con la postcondizione
falsa smentisce la tripla; un enunciato statement si valuta sulla stessa
finestra, nel significato delle annotazioni (a div 0 = 0, a mod 0 = a). Per
un certificato cost l'oracolo esegue il programma pagando ciò che
INSTRUCTION.md 5.12 ("What a run pays") fa pagare, scritto qui da capo, e
smentisce la formula se d volte ciò che un'esecuzione paga non è N; per un
certificato improve esegue il programma e il candidato dagli stessi ingressi
e smentisce se le uscite sono diverse, se il candidato fallisce o (con la
parte specification) finisce con Q falsa, se un costo non è la sua formula,
o se un confronto è falso in un ingresso della sua regione. In più valuta
l'enunciato di ogni figlio numbers
su una finestra di interi: un figlio falso dentro un certificato accettato
è un errore anche se la tripla è vera.

Le dichiarazioni ricorsive (capitolo 740 di checker.c). L'interprete esegue
anche le funzioni, con i loro corpi veri. A ogni chiamata dentro il gruppo
di dichiarazioni che si chiamano fra loro confronta la misura di chi chiama
e quella di chi è chiamato, nell'ordine descritto in INSTRUCTION.md: una
misura che non scende, una ricorsione senza misura o una chiamata uguale a
una ancora aperta smentiscono la voce. Un figlio functions parla delle
funzioni come di mappe: le righe map dicono quale mappa è quale funzione, e
ogni riga hypothesis si valuta con le funzioni vere, perché un'ipotesi falsa
dimostrerebbe qualunque cosa.

Gli array (capitolo 741 di checker.c). Un array è una tupla di interi, e
l'interprete ne prova di corti. Un metodo riceve una copia, e alla fine
chi chiama riceve gli array di modifies; una scrittura altrove smentisce la
voce. Un'annotazione può nominare un elemento fuori dall'array, e un "per
ogni" corre su tutti gli interi: per questo una condizione ha tre valori,
vera, falsa e non so (None), e la voce è smentita solo se la condizione che
deve valere è falsa di certo. Un "per ogni" è falso se un intero della
finestra lo smentisce; se nessuno lo fa si guarda anche qualche intero
lontano, dove in un'annotazione che parla dei posti di un array non cambia
più nulla, e si tiene per vero.

Le righe:
    BUG      il verificatore ha accettato un mutante che l'oracolo smentisce;
    SUSPECT  un certificato di partenza non è accettato, o l'oracolo non sa
             leggere un mutante accettato: da guardare a mano;
e in fondo il riassunto. Un mutante accettato e non smentito non è un
errore: può essere una tripla vera dimostrata dagli stessi figli (un figlio
tolto che non serviva, una postcondizione indebolita).
"""

import itertools
import os
import random
import re
import subprocess
import sys

# -----------------------------------------------------------------------------
# I certificati: lettura del file e scrittura con i conteggi dei byte.
# -----------------------------------------------------------------------------


KERNEL_HEADS = (b"certificate program\n", b"certificate statement\n", b"certificate cost\n", b"certificate improve\n", b"certificate dag\n")


def split_certificates(text):
    """Divide il testo in certificati program e statement, ognuno come
    dizionario con il genere, la voce, le righe delle lettere nuove e i figli
    (byte esatti), e cost e improve, come dizionario con il genere e le voci
    (read_entries())."""
    out = []
    data = text.encode()
    at = 0
    while True:
        found = [(data.find(h, at), h) for h in KERNEL_HEADS]
        found = [(p, h) for p, h in found if p >= 0]
        if not found:
            break
        at, head = min(found)
        try:
            if head in (b"certificate cost\n", b"certificate improve\n", b"certificate dag\n") or (
                    head == b"certificate program\n" and re.search(rb"\n(fill-|map |start |changed |length |skolem |quotient )", data[at:data.find(b"\nchild-bytes", at) if data.find(b"\nchild-bytes", at) > 0 else at + 4096])):
                entries, end = read_entries(data, at)
                cert = {"kind": head.split()[1].decode(), "entries": entries}
            else:
                cert, end = read_program(data, at)
        except (ValueError, IndexError):
            at += 1
            continue
        out.append(cert)
        at = end
    return out


def read_entries(data, at):
    """Legge il certificato cost o improve che comincia in at, seguendo i
    conteggi dei byte: ritorna (voci, fine). Una voce è ("line", testo) o
    ("block", intestazione senza il conteggio, testo, figlio): dopo il testo
    di un blocco che non è un figlio viene un a capo."""
    entries = []
    pos = at
    while True:
        nl = data.index(b"\n", pos)
        line = data[pos:nl].decode()
        pos = nl + 1
        words = line.split(" ")
        if (words[0].endswith("-bytes") or words[0] == "quotient") and len(words) >= 2:
            n = int(words[-1])
            text = data[pos:pos + n].decode()
            pos += n
            child = words[0] == "child-bytes"
            if not child:
                if data[pos:pos + 1] != b"\n":
                    raise ValueError
                pos += 1
            entries.append(("block", " ".join(words[:-1]), text, child))
        else:
            entries.append(("line", line))
            if line == "end":
                return entries, pos


def write_entries(cert):
    parts = []
    for e in cert["entries"]:
        if e[0] == "line":
            parts.append(e[1] + "\n")
        else:
            parts.append("%s %d\n%s%s" % (e[1], len(e[2].encode()), e[2], "" if e[3] else "\n"))
    return "".join(parts) + "\n"


def write_any(cert):
    return write_entries(cert) if "entries" in cert else write_program(cert)


def read_program(data, at):
    lines = []
    pos = at

    def line():
        nonlocal pos
        nl = data.index(b"\n", pos)
        s = data[pos:nl].decode()
        pos = nl + 1
        return s

    head = line()
    if head not in ("certificate program", "certificate statement") or line() != "version 1":
        raise ValueError
    kind = head.split()[1]
    head = line()
    if not head.startswith("source-bytes "):
        raise ValueError
    n = int(head.split()[1])
    source = data[pos:pos + n].decode()
    pos += n + 1
    letters = []
    children = []
    while True:
        s = line()
        if s.startswith(("declare ", "ghost ", "result ")):
            letters.append(s)
        elif s.startswith("child-bytes "):
            k = int(s.split()[1])
            children.append(data[pos:pos + k].decode())
            pos += k
        elif s == "end":
            break
        else:
            raise ValueError
    return {"kind": kind, "source": source, "letters": letters, "children": children}, pos


def write_program(cert, version="1"):
    parts = ["certificate %s\nversion %s\n" % (cert.get("kind", "program"), version)]
    src = cert["source"].encode()
    parts.append("source-bytes %d\n%s\n" % (len(src), cert["source"]))
    for s in cert["letters"]:
        parts.append(s + "\n")
    for c in cert["children"]:
        parts.append("child-bytes %d\n%s" % (len(c.encode()), c))
    parts.append("end\n\n")
    return "".join(parts)


# -----------------------------------------------------------------------------
# L'oracolo: il nucleo del linguaggio, letto ed eseguito qui.
# -----------------------------------------------------------------------------


class Unreadable(Exception):
    pass


class Failure(Exception):
    """Un'esecuzione arriva all'errore: divisione per zero, asserzione,
    lettera fuori dal suo insieme."""


class Stopped(Exception):
    """Un \\mathbf{assume} falso ferma l'esecuzione, che non promette nulla."""


class OutOfSteps(Exception):
    pass


class Unspecified(Exception):
    """Un'annotazione legge un elemento fuori dall'array: vale qualcosa, ma
    non si sa che cosa."""


SPACES = ["\\qquad", "\\quad", "\\left", "\\right", "\\displaystyle", "\\ ", "\\,", "\\;", "\\:", "\\!", "~"]


class Reader:
    def __init__(self, text):
        self.s = text
        self.p = 0
        self.entry_params = ()
        self.bound = []

    def space(self):
        moved = True
        while moved:
            moved = False
            while self.p < len(self.s) and self.s[self.p].isspace():
                self.p += 1
                moved = True
            for w in SPACES:
                if self.s.startswith(w, self.p):
                    after = self.p + len(w)
                    if w[-1].isalpha() and after < len(self.s) and self.s[after].isalpha():
                        continue
                    self.p = after
                    moved = True

    def accept(self, word):
        self.space()
        if not self.s.startswith(word, self.p):
            return False
        after = self.p + len(word)
        if word[-1].isalpha() and after < len(self.s) and self.s[after].isalpha():
            return False
        self.p = after
        return True

    def expect(self, word):
        if not self.accept(word):
            raise Unreadable("expected %s at %r" % (word, self.s[self.p:self.p + 30]))

    def at_letter(self):
        self.space()
        return self.p < len(self.s) and self.s[self.p].isascii() and self.s[self.p].isalpha()

    def at_old(self):
        self.space()
        return bool(self.entry_params) and self.s.startswith("\\operatorname{old}", self.p)

    def at_function(self):
        """1 se qui comincia la chiamata di una funzione della voce."""
        self.space()
        m = re.compile(r"\\operatorname\{([^}]*)\}").match(self.s, self.p)
        return bool(m) and m.group(1) in FUNCTIONS

    def accept_call(self):
        """Mangia \\operatorname{ se comincia la chiamata di un metodo o di un
        lemma, e non old, len o una funzione, che sono espressioni."""
        if self.at_old() or self.at_function() or self.s.startswith("\\operatorname{len}", self.p):
            return False
        return self.accept("\\operatorname{")


# Le dichiarazioni della voce che si sta leggendo: nome -> (parametri,
# risultati, requires, ensures, corpo o None). Le chiamate le eseguono. Il
# corpo di una funzione è un'espressione, e non ha risultati.
ROUTINES = {}
# I nomi delle funzioni della voce: si cercano prima di leggerla, perché una
# chiamata può precedere la dichiarazione.
FUNCTIONS = set()
# nome -> misura: un elenco di espressioni, None se manca, "?" se è un buco.
MEASURES = {}
# nome -> i nomi raggiungibili dal corpo con una o più chiamate.
REACH = {}
# nome -> i parametri array che il metodo può cambiare.
MODIFIES = {}


def read_declarations(r, sets):
    """Legge le funzioni, i metodi e i lemmi prima della tripla (o attorno
    al modello di costo), separati da ;, in ROUTINES."""
    while True:
        lemma = False
        function = r.accept("\\mathbf{function}")
        if not function and not r.accept("\\mathbf{method}"):
            if not r.accept("\\mathbf{lemma}"):
                return
            lemma = True
        r.expect("\\operatorname{")
        q = r.p
        while r.p < len(r.s) and r.s[r.p] != "}":
            r.p += 1
        name = r.s[q:r.p]
        r.expect("}")
        params, results = [], []
        for part, out in ((0, params), (1, results)):
            if part and (lemma or function or not r.accept("\\mathbf{returns}")):
                break
            r.expect("(")
            if r.accept(")"):
                continue
            while True:
                out.append(letter(r, sets) if part else name_letter(r, sets))
                if not r.accept(","):
                    break
            r.expect(")")
        requires, ensures, body, measure = ("true",), ("true",), None, None
        if function and r.accept("="):
            body = expression(r, sets)
        while True:
            if r.accept("\\mathbf{requires}"):
                requires = condition(r, sets)
            elif r.accept("\\mathbf{ensures}"):
                if r.accept("?"):
                    continue
                r.entry_params = params
                ensures = condition(r, sets)
                r.entry_params = ()
            elif r.accept("\\mathbf{decreases}"):
                if r.accept("?"):
                    measure = "?"
                    continue
                measure = [expression(r, sets)]
                while r.accept(","):
                    measure.append(expression(r, sets))
            elif r.accept("\\mathbf{modifies}"):
                MODIFIES[name] = [array_letter(r, sets)]
                while r.accept(","):
                    MODIFIES[name].append(array_letter(r, sets))
                if not set(MODIFIES[name]) <= set(params):
                    raise Unreadable("modifies names no parameter")
            else:
                break
        if not function and r.accept("\\mathbf{do}"):
            r.entry_params = params
            body = command(r, sets)
            r.entry_params = ()
            r.expect("\\mathbf{od}")
        if name in ROUTINES:
            raise Unreadable("duplicate declaration")
        ROUTINES[name] = (params, results, requires, ensures, body)
        MEASURES[name] = measure
        r.space()
        if r.p == len(r.s):
            return
        r.expect(";")


def called(tree):
    """I nomi chiamati dentro un albero: chiamate di metodi e di funzioni."""
    if isinstance(tree, list):
        return set().union(*map(called, tree)) if tree else set()
    if not isinstance(tree, tuple) or not tree:
        return set()
    names = {tree[1]} if tree[0] == "app" else {tree[2]} if tree[0] == "call" else set()
    return names.union(*(called(x) for x in tree[1:]))


def prepare_routines(text):
    """Svuota le tabelle delle dichiarazioni e cerca i nomi delle funzioni."""
    for table in (ROUTINES, MEASURES, REACH, VALUES, MODIFIES):
        table.clear()
    FUNCTIONS.clear()
    FUNCTIONS.update(re.findall(r"\\mathbf\{function\}(?:\\ |\s)*\\operatorname\{([^}]*)\}", text))


def link_routines():
    """La chiusura transitiva delle chiamate fra i corpi, in REACH."""
    for name, routine in ROUTINES.items():
        REACH[name] = called(routine[4])
    for middle in ROUTINES:
        for name in ROUTINES:
            if middle in REACH[name]:
                REACH[name] |= REACH[middle]


def parse_item(text):
    """Ritorna (insiemi, totale, pre, comando, post) o solleva Unreadable."""
    r = Reader(text)
    sets = {}
    prepare_routines(text)
    if not r.accept("\\forall"):
        raise Unreadable("prefix")
    while True:
        group = []
        while True:
            if not r.at_letter():
                raise Unreadable("letter")
            group.append(r.s[r.p])
            r.p += 1
            if not r.accept(","):
                break
        r.expect("\\in")
        if r.accept("\\mathbb{Z}"):
            kind = "Z"
        elif r.accept("\\mathbb{N}_{0}") or r.accept("\\mathbb{N}_0"):
            kind = "N0"
        elif r.accept("\\mathbb{N}"):
            kind = "N"
        else:
            raise Unreadable("set")
        r.space()
        if r.p < len(r.s) and r.s[r.p] == "^":
            if kind != "Z" or not r.accept("^{*}"):
                raise Unreadable("array")
            kind = "A"
        for x in group:
            sets[x] = kind
        if not r.accept("\\forall"):
            break
    read_declarations(r, sets)
    link_routines()
    SETS.clear()
    SETS.update(sets)
    r.space()
    if ROUTINES and r.p == len(r.s):
        return sets, None, None, None, None
    total = r.accept("[")
    if not total:
        r.expect("\\{")
    pre = condition(r, sets)
    r.expect("]" if total else "\\}")
    body = command(r, sets)
    r.expect("[" if total else "\\{")
    post = condition(r, sets)
    r.expect("]" if total else "\\}")
    r.space()
    if r.p != len(r.s):
        raise Unreadable("trailing")
    return sets, total, pre, body, post


def name_letter(r, sets):
    """Una lettera dichiarata, anche di un array."""
    if not r.at_letter():
        raise Unreadable("letter expected")
    x = r.s[r.p]
    r.p += 1
    if x not in sets:
        raise Unreadable("undeclared")
    if r.p < len(r.s) and r.s[r.p] in "_.":
        raise Unreadable("field")
    return x


def letter(r, sets):
    """Una lettera che sta per un numero."""
    x = name_letter(r, sets)
    if sets[x] == "A":
        raise Unreadable("array")
    return x


def array_letter(r, sets):
    x = name_letter(r, sets)
    if sets[x] != "A":
        raise Unreadable("array expected")
    return x


def argument(r, sets):
    """L'argomento di una chiamata: un array intero, o un'espressione."""
    save = r.p
    if r.at_letter() and sets.get(r.s[r.p]) == "A":
        x = array_letter(r, sets)
        r.space()
        if r.p < len(r.s) and r.s[r.p] in ",)":
            return ("arr", x)
        r.p = save
    return expression(r, sets)


def names_in(tree):
    """Le lettere di un'espressione, senza quelle che un quantificatore lega."""
    if isinstance(tree, list):
        return set().union(*map(names_in, tree)) if tree else set()
    if not isinstance(tree, tuple) or not tree:
        return set()
    own = {tree[1]} if tree[0] in ("var", "arr", "elem", "len") else set()
    return own.union(*(names_in(x) for x in tree[1:]))


def atom(r, sets):
    if r.at_old():
        r.expect("\\operatorname{old}")
        r.expect("(")
        e = expression(r, sets)
        r.expect(")")
        if not names_in(e) <= set(r.entry_params) | set(r.bound):
            raise Unreadable("old outside method parameters")
        return ("old", e)
    if r.at_function():
        r.expect("\\operatorname{")
        _, _, name, args = call(r, sets, [])
        return ("app", name, args)
    if r.accept("\\operatorname{len}"):
        r.expect("(")
        x = array_letter(r, sets)
        r.expect(")")
        return ("len", x)
    if r.accept("\\mathbf{if}"):
        b = condition(r, sets)
        r.expect("\\mathbf{then}")
        e1 = expression(r, sets)
        r.expect("\\mathbf{else}")
        e2 = expression(r, sets)
        r.expect("\\mathbf{fi}")
        return ("ite", b, e1, e2)
    r.space()
    if r.p < len(r.s) and r.s[r.p].isdigit():
        q = r.p
        while r.p < len(r.s) and r.s[r.p].isdigit():
            r.p += 1
        return ("num", int(r.s[q:r.p]))
    if r.accept("("):
        e = expression(r, sets)
        r.expect(")")
        return e
    if r.at_letter():
        x = name_letter(r, sets)
        if sets[x] != "A":
            return ("var", x)
        r.expect("[")
        e = expression(r, sets)
        r.expect("]")
        return ("elem", x, e)
    raise Unreadable("atom")


def factor(r, sets):
    base = atom(r, sets)
    if not r.accept("^"):
        return base
    braces = r.accept("{")
    r.space()
    q = r.p
    while r.p < len(r.s) and r.s[r.p].isdigit() and (braces or r.p == q):
        r.p += 1
    if r.p == q:
        raise Unreadable("exponent")
    k = int(r.s[q:r.p])
    if braces:
        r.expect("}")
    return ("pow", base, k)


def term(r, sets):
    e = factor(r, sets)
    while True:
        if r.accept("\\cdot"):
            e = ("*", e, factor(r, sets))
        elif r.accept("\\operatorname{div}"):
            e = ("div", e, factor(r, sets))
        elif r.accept("\\bmod"):
            e = ("mod", e, factor(r, sets))
        else:
            r.space()
            if r.p < len(r.s) and (r.s[r.p] == "(" or r.at_letter() or r.at_old() or r.at_function() or r.s.startswith("\\operatorname{len}", r.p)):
                e = ("*", e, factor(r, sets))
            else:
                return e


def sum_(r, sets):
    e = ("neg", term(r, sets)) if r.accept("-") else term(r, sets)
    while True:
        if r.accept("+"):
            e = ("+", e, term(r, sets))
        elif r.accept("-"):
            e = ("-", e, term(r, sets))
        else:
            return e


def expression(r, sets):
    start = r.p
    e = sum_(r, sets)
    save = r.p
    if r.accept("\\operatorname{xor}"):
        r.p = start
        e = factor(r, sets)
        while r.accept("\\operatorname{xor}"):
            e = ("xor", e, factor(r, sets))
        return e
    r.p = save
    return e


RELATIONS = [("\\neq", "!="), ("\\ne", "!="), ("\\leq", "<="), ("\\le", "<="), ("\\geq", ">="), ("\\ge", ">="),
             ("=", "="), ("<", "<"), (">", ">")]


def relation(r):
    for w, rel in RELATIONS:
        if r.accept(w):
            return rel
    return None


def comparison(r, sets):
    left = expression(r, sets)
    negated = r.accept("\\nmid")
    if negated or r.accept("\\mid"):
        c = ("cmp", "=", ("mod", expression(r, sets), left), ("num", 0))
        return ("not", c) if negated else c
    negated = r.accept("\\not\\equiv")
    if negated or r.accept("\\equiv"):
        other = expression(r, sets)
        r.expect("\\pmod{")
        modulus = expression(r, sets)
        r.expect("}")
        c = ("cmp", "=", ("mod", ("-", left, other), modulus), ("num", 0))
        return ("not", c) if negated else c
    rel = relation(r)
    if rel is None:
        raise Unreadable("relation")
    right = expression(r, sets)
    c = ("cmp", rel, left, right)
    while True:
        rel = relation(r)
        if rel is None:
            return c
        nxt = expression(r, sets)
        c = ("and", c, ("cmp", rel, right, nxt))
        right = nxt


def continues(r):
    save = r.p
    r.space()
    ok = r.p < len(r.s) and (r.s[r.p] in "+-^(" or r.at_letter())
    if not ok:
        ok = r.accept("\\cdot") or r.accept("\\operatorname") or r.accept("\\bmod") or relation(r) is not None
    r.p = save
    return ok


def unary(r, sets):
    if r.accept("\\lnot") or r.accept("\\neg"):
        return ("not", unary(r, sets))
    if r.accept("\\mathbf{true}"):
        return ("true",)
    if r.accept("\\mathbf{false}"):
        return ("false",)
    for word, kind in (("\\forall", "all"), ("\\exists", "some")):
        if r.accept(word):
            return quantified(r, sets, kind)
    r.space()
    if r.p < len(r.s) and r.s[r.p] == "(":
        save = r.p
        try:
            r.p += 1
            inner = condition(r, sets)
            if r.accept(")") and not continues(r):
                return inner
        except Unreadable:
            pass
        r.p = save
    return comparison(r, sets)


def quantified(r, sets, kind):
    """Dopo \\forall o \\exists: le lettere, \\in \\mathbb{Z} e la condizione tra
    parentesi. Una lettera del prefisso, o già legata, non si lega."""
    letters = []
    while True:
        if not r.at_letter():
            raise Unreadable("bound letter")
        letters.append(r.s[r.p])
        r.p += 1
        if not r.accept(","):
            break
    r.expect("\\in")
    r.expect("\\mathbb{Z}")
    if len(set(letters)) != len(letters) or any(x in sets for x in letters):
        raise Unreadable("a bound letter with two meanings")
    inner = dict(sets)
    inner.update((x, "Z") for x in letters)
    r.expect("(")
    r.bound += letters
    c = condition(r, inner)
    del r.bound[len(r.bound) - len(letters):]
    r.expect(")")
    for x in reversed(letters):
        c = (kind, x, c)
    return c


def conjunction(r, sets):
    c = unary(r, sets)
    while r.accept("\\land") or r.accept("\\wedge"):
        c = ("and", c, unary(r, sets))
    return c


def disjunction(r, sets):
    c = conjunction(r, sets)
    while r.accept("\\lor") or r.accept("\\vee"):
        c = ("or", c, conjunction(r, sets))
    return c


def condition(r, sets):
    c = disjunction(r, sets)
    if r.accept("\\implies"):
        c = ("implies", c, condition(r, sets))
    elif r.accept("\\iff"):
        d = condition(r, sets)
        c = ("and", ("implies", c, d), ("implies", d, c))
    return c


def call(r, sets, targets):
    """Dopo \\operatorname{: il nome e gli argomenti di una chiamata."""
    q = r.p
    while r.p < len(r.s) and r.s[r.p] != "}":
        r.p += 1
    name = r.s[q:r.p]
    r.expect("}")
    # La dichiarazione può seguire la chiamata. Il controllo si fa quando
    # si esegue il comando, dopo che si è letta tutta la voce.
    r.expect("(")
    args = []
    if not r.accept(")"):
        while True:
            args.append(argument(r, sets))
            if not r.accept(","):
                break
        r.expect(")")
    return ("call", targets, name, args)


def simple(r, sets):
    if r.accept("\\mathbf{skip}"):
        return ("skip",)
    if r.accept_call():
        return call(r, sets, [])
    if r.accept("\\mathbf{if}"):
        b = condition(r, sets)
        r.expect("\\mathbf{then}")
        c1 = command(r, sets)
        c2 = command(r, sets) if r.accept("\\mathbf{else}") else ("skip",)
        r.expect("\\mathbf{fi}")
        return ("if", b, c1, c2)
    if r.accept("\\mathbf{while}"):
        b = condition(r, sets)
        if r.accept("\\mathbf{invariant}") and not r.accept("?"):
            condition(r, sets)
        if r.accept("\\mathbf{decreases}") and not r.accept("?"):
            expression(r, sets)
        r.expect("\\mathbf{do}")
        c = command(r, sets)
        r.expect("\\mathbf{od}")
        return ("while", b, c)
    if r.accept("\\mathbf{assert}"):
        return ("assert", condition(r, sets))
    if r.accept("\\mathbf{assume}"):
        return ("assume", condition(r, sets))
    if r.accept("\\mathbf{var}"):
        x = letter(r, sets)
        if r.accept(":="):
            if r.accept_call():
                return ("seq", ("var", x), call(r, sets, [x]))
            return ("seq", ("var", x), ("assign", [x], [expression(r, sets)]))
        return ("var", x)
    if r.at_letter() and sets.get(r.s[r.p]) == "A":
        x = array_letter(r, sets)
        r.expect("[")
        i = expression(r, sets)
        r.expect("]")
        r.expect(":=")
        if r.accept_call():
            raise Unreadable("a call to an element")
        return ("store", x, i, expression(r, sets))
    if r.at_letter():
        xs = [letter(r, sets)]
        while r.accept(","):
            xs.append(letter(r, sets))
        r.expect(":=")
        if r.accept_call():
            return call(r, sets, xs)
        es = [expression(r, sets)]
        while r.accept(","):
            es.append(expression(r, sets))
        if len(xs) != len(es):
            raise Unreadable("assignment")
        return ("assign", xs, es)
    raise Unreadable("command")


def command(r, sets):
    c = simple(r, sets)
    while r.accept(";"):
        c = ("seq", c, simple(r, sets))
    return c


def euclid(a, b):
    """Il quoziente e il resto euclidei: 0 <= r < |b|."""
    q, m = divmod(a, b)
    if m < 0:
        m += abs(b)
        q = (a - m) // b
    return q, m


# Le chiamate aperte: (nome, valori degli argomenti, valori della misura).
STACK = []
# (nome, valori) -> valore di una funzione già calcolata.
VALUES = {}
# Gli insiemi delle lettere della voce, per i parametri delle funzioni.
SETS = {}
# Quante chiamate di funzioni può ancora fare l'esecuzione in corso.
FUEL = [0]
DEPTH = 150


def enter(name, values, frame):
    """Apre una chiamata. Dentro il gruppo di chi si chiama a vicenda la
    misura deve scendere: a pari componenti comuni scende anche se quella di
    chi è chiamato è più lunga (INSTRUCTION.md, "Contracts")."""
    measure = MEASURES.get(name)
    now = [ev(e, frame, True) for e in measure] if isinstance(measure, list) else measure
    if STACK:
        caller, _, before = STACK[-1]
        if name in REACH.get(caller, ()) and caller in REACH.get(name, ()):
            if now is None or before is None:
                raise Failure("a recursive declaration without a measure")
            if any(n == name and v == values for n, v, _ in STACK):
                raise Failure("%s calls itself on the same arguments" % name)
            if now != "?" and before != "?":
                falls = len(now) > len(before)
                for d, big in zip(now, before):
                    if d != big:
                        falls = d < big and big >= 0
                        break
                if not falls:
                    raise Failure("the measure of %s does not fall" % name)
    if len(STACK) >= DEPTH:
        raise OutOfSteps
    STACK.append((name, values, now))


def apply(name, values, annotation):
    """Il valore di una funzione. Fuori dalla precondizione un'annotazione
    non dice quanto vale: l'oracolo si ferma (OutOfSteps), un'esecuzione
    fallisce. Una funzione senza corpo ha un valore qualunque che rispetta
    il suo contratto, sempre lo stesso per gli stessi argomenti."""
    if name not in ROUTINES:
        raise Unreadable("call of an unknown function")
    params, _, requires, ensures, body = ROUTINES[name]
    if len(params) != len(values):
        raise Unreadable("wrong call arity")
    FUEL[0] -= 1
    if FUEL[0] < 0:
        raise OutOfSteps
    frame = dict(zip(params, values))
    frame["old"] = dict(frame)
    legal = all(inside(SETS, x, v) for x, v in zip(params, values)) and certain(requires, frame, True)
    if not legal:
        if annotation:
            raise OutOfSteps
        raise Failure("a function outside its precondition")
    key = (name, tuple(values))
    if key in VALUES:
        # Il valore è noto, ma la chiamata deve lo stesso far scendere la misura.
        enter(name, values, frame)
        STACK.pop()
        return VALUES[key]
    if body is None:
        if any(a[2] != own_arguments(params) for a in applications(ensures, name)):
            raise Unreadable("a contract that ties two values of a function without a body")
        pick = random.Random(repr(key))
        for _ in range(400):
            VALUES[key] = pick.choice(WINDOW + list(range(-20, 21)))
            if certain(ensures, frame, True):
                return VALUES[key]
        del VALUES[key]
        raise OutOfSteps
    enter(name, values, frame)
    try:
        value = ev(body, frame, False)
    finally:
        STACK.pop()
    VALUES[key] = value
    saved, STACK[:] = list(STACK), []
    try:
        if not certain(ensures, frame, True):
            raise Failure("the function %s breaks its postcondition" % name)
    finally:
        STACK[:] = saved
    return value


def own_arguments(params):
    """I parametri di una dichiarazione come argomenti di una chiamata."""
    return [("arr" if SETS.get(x) == "A" else "var", x) for x in params]


def applications(tree, name):
    """Le applicazioni della funzione name dentro un albero."""
    if isinstance(tree, list):
        return [a for x in tree for a in applications(x, name)]
    if not isinstance(tree, tuple) or not tree:
        return []
    own = [tree] if tree[0] == "app" and tree[1] == name else []
    return own + [a for x in tree[1:] for a in applications(x, name)]


def ev(e, s, annotation):
    k = e[0]
    if k == "num":
        return e[1]
    if k == "app":
        values = [ev(a, s, annotation) for a in e[2]]
        if not annotation:
            return apply(e[1], values, False)
        # Una chiamata in un'annotazione non è un passo dell'esecuzione.
        saved, STACK[:] = list(STACK), []
        try:
            return apply(e[1], values, True)
        finally:
            STACK[:] = saved
    if k in ("var", "arr"):
        return s[e[1]]
    if k == "len":
        return len(s[e[1]])
    if k == "elem":
        i = ev(e[2], s, annotation)
        if 0 <= i < len(s[e[1]]):
            return s[e[1]][i]
        if annotation:
            raise Unspecified
        raise Failure("an index outside the array")
    if k == "old":
        # I parametri come all'ingresso; le lettere legate restano com'erano.
        return ev(e[1], {**s, **s["old"]}, annotation)
    if k == "neg":
        return -ev(e[1], s, annotation)
    if k == "ite":
        return ev(e[2] if certain(e[1], s, annotation) else e[3], s, annotation)
    if k == "pow":
        return ev(e[1], s, annotation) ** e[2]
    a = ev(e[1], s, annotation)
    b = ev(e[2], s, annotation)
    if k == "+":
        return a + b
    if k == "-":
        return a - b
    if k == "*":
        return a * b
    if k == "xor":
        return a ^ b
    if b == 0:
        if annotation:
            return 0 if k == "div" else a
        raise Failure("division by zero")
    q, m = euclid(a, b)
    return q if k == "div" else m


def certain(c, s, annotation):
    """Il valore di c, vero o falso; se non si sa l'esecuzione si ferma."""
    value = holds(c, s, annotation)
    if value is None:
        raise OutOfSteps
    return value


def holds(c, s, annotation):
    """Il valore di c nello stato s: True, False o None, non si sa."""
    k = c[0]
    if k == "true":
        return True
    if k == "false":
        return False
    if k == "cmp":
        try:
            a = ev(c[2], s, annotation)
            b = ev(c[3], s, annotation)
        except Unspecified:
            return None
        return {"=": a == b, "!=": a != b, "<": a < b, "<=": a <= b, ">": a > b, ">=": a >= b}[c[1]]
    if k in ("all", "some"):
        # La finestra copre i posti degli array più lunghi; poi i lontani.
        reach = 3 + max([len(v) for v in s.values() if isinstance(v, tuple)], default=3)
        decisive, seen = k == "some", False
        for x in list(range(-3, reach)) + [-50, 50, 1000]:
            FUEL[0] -= 1
            if FUEL[0] < 0:
                raise OutOfSteps
            value = holds(c[2], {**s, c[1]: x}, annotation)
            if value is decisive:
                return decisive
            seen = seen or value is None
        # Un "esiste" senza testimone nella finestra non è smentito.
        return None if seen or decisive else True
    if k == "not":
        value = holds(c[1], s, annotation)
        return None if value is None else not value
    a = holds(c[1], s, annotation)
    if k == "implies":
        a = None if a is None else not a
    decisive = k != "and"
    if a is decisive:
        return decisive
    b = holds(c[2], s, annotation)
    return b if b is decisive or a is not None else None


def inside(sets, x, v):
    return sets[x] in "ZA" or (sets[x] == "N0" and v >= 0) or (sets[x] == "N" and v >= 1)


def run(c, s, sets, budget, choices):
    """Esegue c dallo stato s (un dizionario, cambiato sul posto). choices
    dà i valori dei \\mathbf{var}, uno dopo l'altro."""
    k = c[0]
    budget[0] -= 1
    if budget[0] < 0:
        raise OutOfSteps
    if k == "skip":
        return
    if k == "assign":
        values = [ev(e, s, False) for e in c[2]]
        for x, v in zip(c[1], values):
            if not inside(sets, x, v):
                raise Failure("%s leaves its set" % x)
        for x, v in zip(c[1], values):
            s[x] = v
        return
    if k == "store":
        i, v = ev(c[2], s, False), ev(c[3], s, False)
        if not 0 <= i < len(s[c[1]]):
            raise Failure("a write outside the array")
        s[c[1]] = s[c[1]][:i] + (v,) + s[c[1]][i + 1:]
        return
    if k == "var":
        v = choices.pop(0) if choices else s[c[1]]
        if not inside(sets, c[1], v):
            v = s[c[1]]
        s[c[1]] = v
        return
    if k == "seq":
        run(c[1], s, sets, budget, choices)
        run(c[2], s, sets, budget, choices)
        return
    if k == "if":
        run(c[2] if certain(c[1], s, False) else c[3], s, sets, budget, choices)
        return
    if k == "while":
        while certain(c[1], s, False):
            budget[0] -= 1
            if budget[0] < 0:
                raise OutOfSteps
            run(c[2], s, sets, budget, choices)
        return
    if k == "assert":
        if not certain(c[1], s, False):
            raise Failure("assertion")
        return
    if k == "assume":
        if not certain(c[1], s, False):
            raise Stopped
        return
    if k == "call":
        values = [ev(e, s, False) for e in c[3]]
        finish_call(c, s, sets, budget, choices, values)
        return
    raise Unreadable(k)


def finish_call(c, s, sets, budget, choices, values):
    """Il resto di una chiamata, con gli argomenti già calcolati: ogni
    argomento nell'insieme del suo parametro e la precondizione, poi il
    corpo nello stato del metodo (le altre lettere a 0, o 1 in \\mathbb{N}),
    la postcondizione al ritorno, e i risultati alle lettere di chi chiama.
    Un metodo senza corpo dà dei risultati che rendono vera la
    postcondizione: si cercano in una finestra, e se non ci sono
    l'esecuzione non si sa proseguire."""
    if c[2] not in ROUTINES:
        raise Unreadable("call of an unknown declaration")
    params, results, requires, ensures, body = ROUTINES[c[2]]
    if len(params) != len(values) or len(results) != len(c[1]):
        raise Unreadable("wrong call arity")
    changed = MODIFIES.get(c[2], [])
    if any(e[0] == "arr" and c[3].count(e) > 1 and x in changed for x, e in zip(params, c[3])):
        raise Unreadable("a changed array passed twice")
    inner = {x: () if sets[x] == "A" else 1 if sets[x] == "N" else 0 for x in sets}
    for x, v in zip(params, values):
        if not inside(sets, x, v):
            raise Failure("an argument leaves the set of its parameter")
        inner[x] = v
    inner["old"] = {x: inner[x] for x in params}
    if not certain(requires, inner, True):
        raise Failure("a call outside the precondition")
    if body is not None:
        enter(c[2], values, inner)
        try:
            run(body, inner, sets, budget, choices)
        finally:
            STACK.pop()
        if not certain(ensures, inner, True):
            raise Failure("a method breaks its postcondition")
        if any(inner[x] != v for x, v in zip(params, values) if sets[x] == "A" and x not in changed):
            raise Failure("a method changes an array that modifies does not name")
    elif changed:
        raise Unreadable("a method without a body that changes an array")
    else:
        found = False
        pick = random.Random(repr((c[2], values)))
        for _ in range(400):
            for x in results:
                inner[x] = pick.choice(WINDOW + list(range(-20, 21)))
            if all(inside(sets, x, inner[x]) for x in results) and certain(ensures, inner, True):
                found = True
                break
        if not found:
            raise OutOfSteps
    for x, y in zip(c[1], results):
        if not inside(sets, x, inner[y]):
            raise Failure("%s leaves its set" % x)
        s[x] = inner[y]
    for x, e in zip(params, c[3]):
        if x in changed:
            s[e[1]] = inner[x]


class NoWitness(Exception):
    """Un "esiste" senza testimone nella finestra: non smentisce, perché il
    testimone può stare fuori."""


def refute_statement(item, rng, tries=3000):
    """Cerca valori delle lettere del prefisso che rendono falso
    l'enunciato \\forall ... \\exists ... (C); None se non li trova. Solleva
    Unreadable fuori dal nucleo, e NoWitness se per dei valori dei "per
    ogni" nessun valore degli "esiste" nella finestra rende vero C."""
    r = Reader(item)
    sets = {}
    exists = []
    save = r.p
    if r.accept("\\exists"):
        r.p = save
        return refute_existential(r, sets, exists, rng, tries)
    if not r.accept("\\forall"):
        raise Unreadable("prefix")
    while True:
        group = []
        while True:
            if not r.at_letter():
                raise Unreadable("letter")
            group.append(r.s[r.p])
            r.p += 1
            if not r.accept(","):
                break
        r.expect("\\in")
        if r.accept("\\mathbb{Z}"):
            kind = "Z"
        elif r.accept("\\mathbb{N}_{0}") or r.accept("\\mathbb{N}_0"):
            kind = "N0"
        elif r.accept("\\mathbb{N}"):
            kind = "N"
        else:
            raise Unreadable("set")
        for x in group:
            sets[x] = kind
        if not r.accept("\\forall"):
            break
    return refute_existential(r, sets, exists, rng, tries)


def refute_existential(r, sets, exists, rng, tries):
    """Il resto di refute_statement(): gli "esiste", il corpo, la ricerca."""
    while r.accept("\\exists"):
        group = []
        while True:
            if not r.at_letter():
                raise Unreadable("letter")
            group.append(r.s[r.p])
            r.p += 1
            if not r.accept(","):
                break
        r.expect("\\in")
        kind = "Z" if r.accept("\\mathbb{Z}") else "N0" if (r.accept("\\mathbb{N}_{0}") or r.accept("\\mathbb{N}_0")) else "N" if r.accept("\\mathbb{N}") else None
        if kind is None:
            raise Unreadable("set")
        for x in group:
            sets[x] = kind
            exists.append(x)
    if r.accept("\\forall"):
        raise Unreadable("forall after exists")
    body = condition(r, sets)
    r.space()
    if r.p != len(r.s):
        raise Unreadable("trailing")
    letters = sorted(x for x in sets if x not in exists)
    if exists:
        # I "per ogni" piccoli (da -8 a 8), perché i testimoni stiano nella
        # finestra: da -2000 a 2000 con un "esiste", da -60 a 60 con due.
        if len(exists) > 2:
            raise Unreadable("too many existentials")
        span = range(-2000, 2001) if len(exists) == 1 else range(-60, 61)
        for _ in range(min(tries, 200)):
            s = {}
            for x in letters:
                v = rng.randint(-8, 8)
                s[x] = abs(v) if sets[x] == "N0" else abs(v) + 1 if sets[x] == "N" else v
            found = False
            for values in itertools.product(span, repeat=len(exists)):
                if all(inside(sets, x, v) for x, v in zip(exists, values)):
                    s.update(zip(exists, values))
                    FUEL[0] = 10 ** 6
                    if holds(body, s, True):
                        found = True
                        break
            if not found:
                raise NoWitness("values %s have no witness in the window" % {x: s[x] for x in letters})
        return None
    for _ in range(tries):
        s = {}
        for x in letters:
            v = rng.choice(WINDOW) if rng.random() < 0.85 else rng.randint(-60, 60)
            s[x] = abs(v) if sets[x] == "N0" else abs(v) + 1 if sets[x] == "N" else v
        FUEL[0] = 10 ** 6
        if holds(body, s, True) is False:
            return "values %s make the statement false" % s
    return None


def count_vars(c):
    if c[0] == "var":
        return 1
    return sum(count_vars(x) for x in c[1:] if isinstance(x, tuple))


WINDOW = [0, 1, -1, 2, -2, 3, -3, 5, 7, -7, 10, 100]


def refute(item, rng, tries=800):
    """Cerca un ingresso che smentisce la tripla; ritorna la sua
    descrizione, o None. Solleva Unreadable se la voce è fuori dal nucleo.
    Il lavoro ha un tetto: al più tries ingressi, 3000 passi per
    esecuzione, e dopo 40 esecuzioni troppo lunghe (un ciclo che non
    finisce, una misura alterata) l'oracolo si ferma: un'esecuzione troppo
    lunga non smentisce nulla."""
    sets, _, pre, body, post = parse_item(item)
    # Prova ogni corpo anche se non è raggiunto dalla tripla (che può
    # mancare). La chiamata esegue il corpo e controlla la postcondizione.
    # Nessuna esecuzione di una dichiarazione assunta, senza corpo.
    for name, (params, results, requires, _, implementation) in ROUTINES.items():
        if implementation is None:
            continue
        if name in REACH[name] and MEASURES[name] is None:
            return "declaration %s is recursive without a measure" % name
        invoke = ("call", results, name, own_arguments(params))
        if name in FUNCTIONS:
            invoke = ("assert", ("cmp", "=", ("app", name, invoke[3]), ("app", name, invoke[3])))
        why = refute_body(sets, requires, invoke, ("true",), rng, tries, count_vars(implementation))
        if why:
            return "declaration %s, %s" % (name, why)
    if body is not None:
        return refute_body(sets, pre, body, post, rng, tries, count_vars(body))
    return None


def conjuncts(c):
    return conjuncts(c[1]) + conjuncts(c[2]) if c[0] == "and" else [c]


def adjust(pre, s, sets, rng):
    """Cambia l'ingresso s per avvicinarlo alla precondizione: una lunghezza
    chiesta, il valore di un elemento o di una lettera. Con molti elementi a
    caso una precondizione come a[0] = 5 non capiterebbe quasi mai."""
    for c in conjuncts(pre):
        if c[0] != "cmp":
            continue
        for left, right, rel in ((c[2], c[3], c[1]), (c[3], c[2], {"<": ">", "<=": ">=", ">": "<", ">=": "<="}.get(c[1], c[1]))):
            try:
                v = ev(right, s, True) + (rel == ">") - (rel == "<")
                if left[0] == "len" and 0 <= v <= 6 and rel in ("=", ">", ">=") and (rel != "=" or len(s[left[1]]) != v):
                    have = s[left[1]]
                    if rel == "=" or len(have) < v:
                        s[left[1]] = (have + tuple(rng.choice(WINDOW) for _ in range(v)))[:v]
                elif left[0] == "elem" and rel == "=":
                    i = ev(left[2], s, True)
                    if 0 <= i < len(s[left[1]]):
                        s[left[1]] = s[left[1]][:i] + (v,) + s[left[1]][i + 1:]
                elif left[0] == "var" and rel == "=" and inside(sets, left[1], v):
                    s[left[1]] = v
            except (Failure, OutOfSteps, Unspecified, Unreadable):
                continue


def refute_body(sets, pre, body, post, rng, tries, declared):
    """Cerca un controesempio eseguendo una chiamata o la tripla finale."""
    letters = sorted(sets)
    inputs = set()
    long_runs = 0
    for _ in range(tries):
        if long_runs >= 40:
            break
        s = {}
        for x in letters:
            v = rng.choice(WINDOW) if rng.random() < 0.85 else rng.randint(-40, 40)
            if sets[x] == "N0":
                v = abs(v)
            if sets[x] == "N":
                v = abs(v) + 1
            if sets[x] == "A":
                v = tuple(rng.choice(WINDOW[:7]) for _ in range(rng.randrange(5)))
                v = tuple(sorted(v)) if rng.random() < 0.3 else v
            s[x] = v
        if any(sets[x] == "A" for x in letters) and rng.random() < 0.8:
            FUEL[0] = 3000
            adjust(pre, s, sets, rng)
        key = tuple(s[x] for x in letters)
        if key in inputs:
            continue
        inputs.add(key)
        FUEL[0] = 3000
        try:
            if not certain(pre, s, True):
                continue
        except (Failure, OutOfSteps):
            continue
        for attempt in range(3 if declared else 1):
            choices = [rng.choice(WINDOW) for _ in range(declared * 4)] if attempt else []
            state = dict(s)
            try:
                run(body, state, sets, [3000], choices)
            except Failure as why:
                return "input %s: the run fails (%s)" % (dict(zip(letters, key)), why)
            except Stopped:
                continue
            except OutOfSteps:
                long_runs += 1
                continue
            finally:
                STACK.clear()
            try:
                if not certain(post, state, True):
                    return "input %s: the run ends with the postcondition false" % dict(zip(letters, key))
            except OutOfSteps:
                continue
    return None


# -----------------------------------------------------------------------------
# L'oracolo dei costi: ciò che un'esecuzione paga, e le richieste.
# -----------------------------------------------------------------------------

# I simboli del modello (INSTRUCTION.md 5.12, "Costs and improvements"), e il
# nome che ogni operazione ha negli alberi di questo file.
COST_SYMBOLS = [("+", "+"), ("-", "-"), ("\\cdot", "*"), ("\\operatorname{div}", "div"), ("\\bmod", "mod"), ("\\operatorname{xor}", "xor"),
                ("=", "="), ("\\ne", "!="), ("<", "<"), ("\\le", "<="), (">", ">"), ("\\ge", ">="),
                ("\\land", "and"), ("\\lor", "or"), ("\\implies", "implies"), (":=", ":="), ("\\mathbf{if}", "if"), ("\\mathbf{while}", "while")]


class Meter:
    """Il contatore di un'esecuzione: prices[nome] il prezzo, total ciò che
    si è pagato; primitives[nome] i parametri e la formula di una
    primitiva."""

    def __init__(self, prices, primitives=None):
        self.prices = prices
        self.primitives = primitives or {}
        self.total = 0

    def pay(self, name, times=1):
        self.total += self.prices.get(name, 0) * times


def pay_ev(e, s, m):
    """Il valore di e in un comando, pagando ciò che il calcolo da sinistra
    calcola: un'operazione il suo prezzo, -x quello di - (un numero negativo
    è gratis), x^{k} k - 1 moltiplicazioni, un'espressione condizionale
    quello di if, la sua condizione e il solo ramo scelto."""
    k = e[0]
    if k in ("num", "var"):
        return ev(e, s, False)
    if k == "neg":
        if e[1][0] != "num":
            m.pay("-")
        return -pay_ev(e[1], s, m)
    if k == "ite":
        m.pay("if")
        return pay_ev(e[2] if pay_holds(e[1], s, m) else e[3], s, m)
    if k == "pow":
        if e[2] >= 2:
            m.pay("*", e[2] - 1)
        return pay_ev(e[1], s, m) ** e[2]
    m.pay(k)
    a = pay_ev(e[1], s, m)
    b = pay_ev(e[2], s, m)
    return ev((k, ("num", a), ("num", b)), s, False)


def pay_holds(c, s, m):
    """Il valore di c in un comando, pagando: un confronto la sua relazione
    e i due membri; \\land, \\lor, \\implies il loro prezzo, l'operando
    sinistro, e il destro solo se il sinistro non decide."""
    k = c[0]
    if k in ("true", "false"):
        return k == "true"
    if k == "cmp":
        m.pay(c[1])
        a = pay_ev(c[2], s, m)
        b = pay_ev(c[3], s, m)
        return {"=": a == b, "!=": a != b, "<": a < b, "<=": a <= b, ">": a > b, ">=": a >= b}[c[1]]
    if k == "not":
        return not pay_holds(c[1], s, m)
    m.pay(k)
    a = pay_holds(c[1], s, m)
    if k == "and":
        return a and pay_holds(c[2], s, m)
    if k == "or":
        return a or pay_holds(c[2], s, m)
    return (not a) or pay_holds(c[2], s, m)


def pay_run(c, s, sets, budget, choices, m):
    """Come run(), pagando: un assegnamento := per lettera e i valori, un
    \\mathbf{if} il suo prezzo e la condizione, un \\mathbf{while} il suo
    prezzo e la condizione a ogni calcolo, l'ultimo compreso; \\mathbf{var},
    \\mathbf{assert}, \\mathbf{assume} e \\mathbf{skip} niente."""
    k = c[0]
    budget[0] -= 1
    if budget[0] < 0:
        raise OutOfSteps
    if k == "assign":
        m.pay(":=", len(c[1]))
        values = [pay_ev(e, s, m) for e in c[2]]
        for x, v in zip(c[1], values):
            if not inside(sets, x, v):
                raise Failure("%s leaves its set" % x)
        for x, v in zip(c[1], values):
            s[x] = v
        return
    if k == "seq":
        pay_run(c[1], s, sets, budget, choices, m)
        pay_run(c[2], s, sets, budget, choices, m)
        return
    if k == "if":
        m.pay("if")
        pay_run(c[2] if pay_holds(c[1], s, m) else c[3], s, sets, budget, choices, m)
        return
    if k == "while":
        while True:
            m.pay("while")
            if not pay_holds(c[1], s, m):
                return
            budget[0] -= 1
            if budget[0] < 0:
                raise OutOfSteps
            pay_run(c[2], s, sets, budget, choices, m)
    if k == "call":
        # Gli argomenti, poi la formula della primitiva con i loro valori;
        # il corpo non paga, e nemmeno := (come main.c).
        values = [pay_ev(e, s, m) for e in c[3]]
        if c[2] not in m.primitives:
            raise Unreadable("a call of a declaration without a cost")
        params, formula = m.primitives[c[2]]
        m.total += ev(formula, dict(zip(params, values)), True)
        finish_call(c, s, sets, budget, choices, values)
        return
    run(c, s, sets, budget, choices)


def read_prefix(r):
    """Il prefisso \\forall ... \\in insieme di una voce: ritorna gli insiemi."""
    sets = {}
    if not r.accept("\\forall"):
        raise Unreadable("prefix")
    while True:
        group = []
        while True:
            if not r.at_letter():
                raise Unreadable("letter")
            group.append(r.s[r.p])
            r.p += 1
            if not r.accept(","):
                break
        r.expect("\\in")
        if r.accept("\\mathbb{Z}"):
            kind = "Z"
        elif r.accept("\\mathbb{N}_{0}") or r.accept("\\mathbb{N}_0"):
            kind = "N0"
        elif r.accept("\\mathbb{N}"):
            kind = "N"
        else:
            raise Unreadable("set")
        for x in group:
            sets[x] = kind
        if not r.accept("\\forall"):
            return sets


def parse_request(text):
    """Una richiesta \\mathbf{cost}\\ ? o \\mathbf{improve}: ritorna (insiemi,
    prezzi, primitive, genere, pre, comando, post), con le dichiarazioni in
    ROUTINES."""
    r = Reader(text)
    sets = read_prefix(r)
    prepare_routines(text)
    read_declarations(r, sets)
    prices, primitives = {}, {}
    while True:
        r.expect("\\mathbf{cost}(")
        for symbol, name in COST_SYMBOLS:
            save = r.p
            if r.accept(symbol) and r.accept(")"):
                break
            r.p = save
        else:
            r.expect("\\operatorname{")
            q = r.p
            while r.p < len(r.s) and r.s[r.p] != "}":
                r.p += 1
            name = r.s[q:r.p]
            r.expect("}")
            r.expect("(")
            params = [letter(r, sets)]
            while r.accept(","):
                params.append(letter(r, sets))
            r.expect(")")
            r.expect(")")
            r.expect("=")
            primitives[name] = (params, expression(r, sets))
            if r.accept(","):
                continue
            r.expect(";")
            save = r.p
            if not r.accept("\\mathbf{cost}("):
                break
            r.p = save
            continue
        r.expect("=")
        r.space()
        q = r.p
        while r.p < len(r.s) and r.s[r.p].isdigit():
            r.p += 1
        if q == r.p:
            raise Unreadable("price")
        prices[name] = int(r.s[q:r.p])
        if r.accept(","):
            continue
        r.expect(";")
        save = r.p
        if not r.accept("\\mathbf{cost}("):
            break
        r.p = save
    read_declarations(r, sets)
    save = r.p
    if r.accept("\\mathbf{cost}") and r.accept("?"):
        kind = "ask"
    else:
        r.p = save
        r.expect("\\mathbf{improve}")
        kind = "improve"
    r.expect("[")
    pre = condition(r, sets)
    r.expect("]")
    body = command(r, sets)
    r.expect("[")
    post = condition(r, sets)
    r.expect("]")
    r.space()
    if r.p != len(r.s):
        raise Unreadable("trailing")
    return sets, prices, primitives, kind, pre, body, post


def read_text(text, sets, what):
    """Una condizione o un'espressione, tutta."""
    r = Reader(text)
    tree = condition(r, sets) if what == "condition" else expression(r, sets)
    r.space()
    if r.p != len(r.s):
        raise Unreadable("trailing text")
    return tree


def assigned_letters(c):
    if c[0] in ("assign", "call"):
        return set(c[1])
    if c[0] == "var":
        return {c[1]}
    out = set()
    for x in c[1:]:
        if isinstance(x, tuple) and x and isinstance(x[0], str) and x[0] in ("assign", "var", "seq", "if", "while", "skip", "assert", "assume"):
            out |= assigned_letters(x)
    return out


def kernel_parts(cert):
    """Le parti di un certificato cost o improve: (source, candidate,
    elenco di parti), ogni parte un dizionario con genere, regione, formula,
    denominatore, relazione, numero del candidato confrontato e figli."""
    source = candidate = None
    parts = []
    current = None
    for e in cert["entries"]:
        if e[0] == "block" and e[1] == "source-bytes":
            source = e[2]
            current = {"kind": "cost", "children": []}
            parts.append(current)
            continue
        if e[0] == "block" and e[1] == "candidate-bytes":
            candidate = e[2]
            continue
        if e[0] == "line" and e[1].startswith("part "):
            words = e[1].split()
            kind = "candidate" if words[1:3] == ["cost", "candidate"] else words[1]
            current = {"kind": kind, "children": [], "against": int(words[2]) if kind == "comparison" else 0}
            parts.append(current)
            continue
        if current is None:
            continue
        if e[0] == "block":
            if e[1] == "child-bytes":
                current["children"].append(e[2])
            else:
                current[e[1].split()[0]] = e[2]
        elif e[1].startswith("denominator "):
            current["denominator"] = int(e[1].split()[1])
        elif e[1].startswith("relation "):
            current["relation"] = e[1].split()[1]
    if cert["kind"] == "improve":
        parts = [p for p in parts if p["kind"] != "cost" or "formula-bytes" in p]
    return source, candidate, parts


def random_input(sets, letters, rng):
    s = {}
    for x in letters:
        v = rng.choice(WINDOW) if rng.random() < 0.85 else rng.randint(-40, 40)
        s[x] = abs(v) if sets[x] == "N0" else abs(v) + 1 if sets[x] == "N" else v
    return s


def refute_kernel(cert, rng, tries=500):
    """Cerca un ingresso che smentisce il teorema di un certificato cost,
    improve o dag (capitoli 220, 221 e 222b); ritorna la descrizione, o
    None. Solleva Unreadable fuori da ciò che l'oracolo legge. Di un dag si
    smentisce ogni nodo: tutti sono dimostrati, non solo goal."""
    if cert["kind"] == "program":
        source = [e[2] for e in cert["entries"] if e[0] == "block" and e[1] == "source-bytes"]
        return refute(source[0], rng) if source else None
    if cert["kind"] == "dag":
        for e in cert["entries"]:
            if e[0] == "block" and e[1] == "node-bytes":
                why = refute_statement(e[2], rng)
                if why:
                    return "a node is false: %s" % why
        return None
    source, candidate, parts = kernel_parts(cert)
    sets, prices, primitives, kind, pre, body, post = parse_request(source)
    letters = sorted(sets)
    other = None
    if candidate is not None:
        r = Reader(candidate)
        other = command(r, sets)
        r.space()
        if r.p != len(r.s):
            raise Unreadable("candidate")
    costs = []
    for p in parts:
        if p["kind"] in ("cost", "candidate"):
            region = read_text(p["region-bytes"], sets, "condition") if "region-bytes" in p else ("true",)
            formula = read_text(p["formula-bytes"], sets, "expression") if "formula-bytes" in p else None
            if formula is None:
                raise Unreadable("formula")
            costs.append((p["kind"], region, formula, p.get("denominator", 1)))
    base = [c for c in costs if c[0] == "cost"]
    candidates = [c for c in costs if c[0] == "candidate"]
    comparisons = [p for p in parts if p["kind"] == "comparison"]
    spec = any(p["kind"] == "specification" for p in parts)
    outputs = sorted(set(x for x in letters if x in assigned_letters(body)) & letters_of_cond(post))
    long_runs = 0
    for _ in range(tries):
        if long_runs >= 40:
            break
        s = random_input(sets, letters, rng)
        if holds(pre, s, True) is not True:
            continue
        first, m = dict(s), Meter(prices, primitives)
        try:
            pay_run(body, first, sets, [3000], [], m)
        except Failure as why:
            return "input %s: the program fails (%s)" % (s, why)
        except (Stopped, OutOfSteps):
            long_runs += 1
            continue
        for _, region, formula, d in base:
            if holds(region, s, True) and d * m.total != ev(formula, s, True):
                return "input %s: the program pays %d, not (%s)/%d" % (s, m.total, cert_text(formula), d)
        if other is None:
            continue
        if holds(post, first, True) is False:
            return "input %s: the program ends with Q false" % s
        second, m2 = dict(s), Meter(prices, primitives)
        try:
            pay_run(other, second, sets, [3000], [], m2)
        except Failure as why:
            return "input %s: the candidate fails (%s)" % (s, why)
        except (Stopped, OutOfSteps):
            long_runs += 1
            continue
        for x in outputs:
            if first[x] != second[x]:
                return "input %s: the output %s is %d after the program and %d after the candidate" % (s, x, first[x], second[x])
        if spec and holds(post, second, True) is False:
            return "input %s: the candidate ends with Q false" % s
        for _, region, formula, d in candidates:
            if holds(region, s, True) and d * m2.total != ev(formula, s, True):
                return "input %s: the candidate pays %d, not (%s)/%d" % (s, m2.total, cert_text(formula), d)
        for p in comparisons:
            if p["against"] < 1 or p["against"] > len(candidates) or not base:
                continue
            where = read_text(p["region-bytes"], sets, "condition") if "region-bytes" in p else ("true",)
            g = candidates[p["against"] - 1]
            inside_all = holds(base[0][1], s, True) and holds(g[1], s, True) and holds(where, s, True)
            right = m2.total < m.total if p.get("relation") == "<" else m2.total <= m.total
            if inside_all and not right:
                return "input %s: the candidate pays %d and the program %d, against the comparison" % (s, m2.total, m.total)
    return None


def letters_of_cond(c):
    out = set()
    for x in c[1:] if isinstance(c, tuple) else []:
        if isinstance(x, tuple):
            if x and x[0] == "var":
                out.add(x[1])
            else:
                out |= letters_of_cond(x)
    return out


def cert_text(tree):
    return repr(tree)[:80]


# -----------------------------------------------------------------------------
# L'oracolo dei figli numbers: l'enunciato valutato su una finestra.
# -----------------------------------------------------------------------------


def sexp(text):
    tokens = re.findall(r"\(|\)|[^\s()]+", text)
    pos = 0

    def read():
        nonlocal pos
        t = tokens[pos]
        pos += 1
        if t == "(":
            out = []
            while tokens[pos] != ")":
                out.append(read())
            pos += 1
            return out
        return t

    tree = read()
    if pos != len(tokens):
        raise Unreadable("numbers statement")
    return tree


def sexp_text(tree):
    """L'albero di sexp() riscritto come testo."""
    return tree if isinstance(tree, str) else "(" + " ".join(map(sexp_text, tree)) + ")"


def n_value(e, env):
    if isinstance(e, str):
        if e.lstrip("-").isdigit():
            return int(e)
        raise Unreadable(e)
    op = e[0]
    if op == "var":
        return env[int(e[1])]
    if op == "app":
        values = [n_value(a, env) for a in e[2:]]
        name = env["maps"].get(int(e[1])) if "maps" in env else None
        if name in ("div", "mod"):
            q, m = euclid(*values) if values[1] else (0, values[0])
            return q if name == "div" else m
        if name is None:
            raise Unreadable("a map without a function")
        return apply(name, values, True)
    if op == "neg":
        return -n_value(e[1], env)
    if op == "pow":
        return n_value(e[1], env) ** int(e[2])
    a, b = n_value(e[1], env), n_value(e[2], env)
    if op == "add":
        return a + b
    if op == "sub":
        return a - b
    if op == "mul":
        return a * b
    if op == "xor":
        return a ^ b
    if op in ("idiv", "mod"):
        if b == 0:
            return 0 if op == "idiv" else a
        q, m = euclid(a, b)
        return q if op == "idiv" else m
    raise Unreadable(op)


def n_holds(c, env, rng):
    """Il valore dell'enunciato in un punto: ogni "per ogni" prende un
    valore a caso del suo insieme (un punto solo: con sei lettere la
    finestra intera sarebbe troppo grande, e chi chiama prova molti punti)."""
    op = c[0]
    if op == "forall":
        code = int(c[1][1])
        sset = c[2]
        v = rng.choice(WINDOW) if rng.random() < 0.8 else rng.randint(-30, 30)
        if len(sset) >= 3:
            v = int(sset[2]) + (1 if sset[1] == "gt" else 0) + abs(v)
        env[code] = v
        return n_holds(c[3], env, rng)
    if op == "and":
        return n_holds(c[1], env, rng) and n_holds(c[2], env, rng)
    if op == "or":
        return n_holds(c[1], env, rng) or n_holds(c[2], env, rng)
    if op == "implies":
        return (not n_holds(c[1], env, rng)) or n_holds(c[2], env, rng)
    if op == "not":
        return not n_holds(c[1], env, rng)
    a, b = n_value(c[1], env), n_value(c[2], env)
    if op == "=":
        return a == b
    if op == "neq":
        return a != b
    if op == "less":
        return a < b
    if op == "lesseq":
        return a <= b
    raise Unreadable(op)


def false_child(child, rng):
    """Ritorna una descrizione se il figlio è un numbers con holds e
    kind int il cui enunciato è falso in un punto della finestra."""
    if not child.startswith("certificate numbers\n"):
        return None
    m = re.search(r"^statement (.*)$", child, re.M)
    if not m or not re.search(r"^holds$", child, re.M) or not re.search(r"^kind int$", child, re.M):
        return None
    try:
        tree = sexp(m.group(1))
        for _ in range(300):
            if not n_holds(tree, {}, rng):
                return "a numbers child is false on the window: %s" % m.group(1)[:120]
    except (Unreadable, KeyError, IndexError, ValueError, OverflowError):
        return None
    return None


def false_rule(cert, rng):
    """Ritorna una descrizione, e il posto del figlio tra le voci, se in un
    certificato program accettato una riga hypothesis di un figlio functions
    o quotients è falsa per le funzioni vere della voce, che parse_item() ha
    appena letto; None se non ce n'è. Dove una funzione è fuori dalla sua
    precondizione il valore non si sa, e il punto si salta."""
    names = list(ROUTINES)
    maps = {}
    for e in cert["entries"]:
        words = e[1].split()
        if e[0] == "line" and words[0] == "map" and 1 <= int(words[1]) <= len(names):
            maps[int(words[2])] = names[int(words[1]) - 1]
    for i, e in enumerate(cert["entries"]):
        if e[0] != "block" or e[1] != "child-bytes":
            continue
        quotients = re.search(r"^division (\d+) (\d+)$", e[2], re.M)
        here = dict(maps)
        if quotients:
            here.update({int(quotients.group(1)): "div", int(quotients.group(2)): "mod"})
        for m in re.finditer(r"^hypothesis (.*)$", e[2], re.M):
            try:
                tree = sexp(m.group(1))
            except (Unreadable, IndexError):
                continue
            for _ in range(60):
                FUEL[0] = 3000
                STACK.clear()
                try:
                    if not n_holds(tree, {"maps": here}, rng):
                        return "a rule false for the functions of the item: %s" % m.group(1)[:160], i
                except (OutOfSteps, Failure):
                    continue
                except (Unreadable, KeyError, IndexError, ValueError, OverflowError):
                    break
    return None


# -----------------------------------------------------------------------------
# Le alterazioni.
# -----------------------------------------------------------------------------


def alter_measure(src, rng):
    """Un'alterazione della misura di una dichiarazione: tolta, costante,
    con le componenti rovesciate o con una in meno."""
    spots = list(re.finditer(r"\\ \\mathbf\{decreases\}\\ (.+?)(?=;|\\ \\mathbf\{(?:do|requires|ensures)\})", src))
    if not spots:
        return None
    m = rng.choice(spots)
    parts = m.group(1).split(", ")
    changed = rng.choice([None, ["7"], parts[::-1], parts[1:] or None, parts + ["0"], ["-" + parts[0]] + parts[1:]])
    text = "\\ \\mathbf{decreases}\\ " + ", ".join(changed) if changed else ""
    return src[:m.start()] + text + src[m.end():]


def alter_array(src, rng):
    """Un'alterazione di ciò che la voce dice degli array: old tolto, un
    array di modifies in meno, un array al posto di un altro in una lettura,
    una lunghezza più lunga, un indice spostato."""
    arrays = re.search(r"\\forall ([a-zA-Z](?:, [a-zA-Z])*) \\in \\mathbb\{Z\}\^", src)
    arrays = arrays.group(1).split(", ") if arrays else []
    kind = rng.choice(["old", "modifies", "array", "length", "index"])
    if kind == "old":
        spots = list(re.finditer(r"\\operatorname\{old\}\(([a-zA-Z](?:\[[^\[\]]*\])?)\)", src))
        new = lambda m: m.group(1)
    elif kind == "modifies":
        spots = list(re.finditer(r"\\mathbf\{modifies\}\\ ([a-zA-Z](?:, [a-zA-Z])*)\\ ", src))

        def new(m):
            names = m.group(1).split(", ")
            names.remove(rng.choice(names))
            return "\\mathbf{modifies}\\ %s\\ " % ", ".join(names) if names else ""
    elif kind == "array":
        spots = [m for m in re.finditer(r"(?<![\\a-zA-Z{])([a-zA-Z])(?=\[|\)|, )", src) if m.group(1) in arrays]
        others = [x for x in arrays if spots and len(arrays) > 1]
        new = lambda m: rng.choice([x for x in others if x != m.group(1)])
        spots = spots if others else []
    elif kind == "length":
        spots = list(re.finditer(r"\\operatorname\{len\}\([a-zA-Z]\)", src))
        new = lambda m: m.group() + rng.choice([" + 1", " - 1"])
    else:
        spots = [m for m in re.finditer(r"(?<=[a-zA-Z])\[([^\[\]]*)\]", src)]
        new = lambda m: "[" + m.group(1) + rng.choice([" + 1", " - 1"]) + "]"
    if not spots:
        return None
    m = rng.choice(spots)
    return src[:m.start()] + new(m) + src[m.end():]


def alter_source(src, rng):
    """Un'alterazione della voce, o None se non si applica."""
    body_at = src.find("\\{") if "\\{" in src else src.find("[")
    kinds = ["number", "relation", "operation", "letter", "drop-conjunct", "invariant", "brackets", "set", "guard-negation", "quantifier"]
    # Con delle dichiarazioni si altera anche ciò che sta prima della tripla.
    declared = re.search(r"\\mathbf\{(function|method|lemma)\}", src)
    if declared:
        body_at = declared.start()
        kinds += ["measure", "measure"]
    if "\\mathbb{Z}^{*}" in src:
        kinds += ["array", "array", "array"]
    kind = rng.choice(kinds)
    if kind == "array":
        out = alter_array(src, rng)
        return (out, kind) if out and out != src else None
    if kind == "measure":
        out = alter_measure(src, rng)
        return (out, kind) if out and out != src else None
    if kind == "quantifier":
        pairs = [("\\exists", "\\forall"), ("\\equiv", "\\not\\equiv"), ("\\iff", "\\implies"), ("\\mid", "\\nmid"), ("\\pmod{", "\\pmod{2")]
        rng.shuffle(pairs)
        for a, b in pairs:
            idx = [m.start() for m in re.finditer(re.escape(a), src)]
            if idx:
                i = rng.choice(idx)
                return src[:i] + b + src[i + len(a):], kind
        return None
    if kind == "number":
        spots = [m for m in re.finditer(r"(?<![\\a-zA-Z{^])\d+", src) if m.start() > body_at]
        if not spots:
            return None
        m = rng.choice(spots)
        v = int(m.group())
        return src[:m.start()] + str(max(0, v + rng.choice([-1, 1, 2]))) + src[m.end():], kind
    if kind == "relation":
        pairs = [("\\le ", "< "), ("< ", "\\le "), ("\\ge ", "> "), ("> ", "\\ge "), ("= ", "\\ne "), ("\\ne ", "= ")]
        rng.shuffle(pairs)
        for a, b in pairs:
            idx = [m.start() for m in re.finditer(re.escape(a), src) if m.start() > body_at]
            if idx:
                i = rng.choice(idx)
                return src[:i] + b + src[i + len(a):], kind
        return None
    if kind == "operation":
        idx = [m.start() for m in re.finditer(r"(?<=\s)[+-](?=\s)", src) if m.start() > body_at]
        if not idx:
            return None
        i = rng.choice(idx)
        return src[:i] + ("-" if src[i] == "+" else "+") + src[i + 1:], kind
    if kind == "letter":
        letters = sorted(set(re.findall(r"\\forall ([a-zA-Z](?:, [a-zA-Z])*) \\in", src)))
        names = sorted(set("".join(letters).replace(", ", "").replace(",", "")))
        spots = [m for m in re.finditer(r"(?<![\\a-zA-Z{])[a-zA-Z](?![a-zA-Z}])", src) if m.start() > body_at and m.group() in names]
        if len(names) < 2 or not spots:
            return None
        m = rng.choice(spots)
        other = rng.choice([x for x in names if x != m.group()])
        return src[:m.start()] + other + src[m.end():], kind
    if kind == "drop-conjunct":
        idx = [m.start() for m in re.finditer(r"\\land ", src) if m.start() > body_at]
        if not idx:
            return None
        i = rng.choice(idx)
        j = i + len("\\land ")
        depth = 0
        k = j
        while k < len(src):
            if src[k] in "({":
                depth += 1
            elif src[k] in ")}":
                if depth == 0:
                    break
                depth -= 1
            elif depth == 0 and (src.startswith("\\land", k) or src.startswith("\\lor", k) or src.startswith("\\mathbf", k) or src.startswith("\\implies", k)):
                break
            k += 1
        return src[:i] + src[k:], kind
    if kind == "invariant":
        m = re.search(r"\\mathbf\{invariant\}\\ (.*?)\\ \\mathbf\{(do|decreases)\}", src)
        if not m:
            return None
        return src[:m.start(1)] + "\\mathbf{true}" + src[m.end(1):], kind
    if kind == "brackets":
        if src.count("\\{") == 2 and src.count("\\}") == 2:
            return src.replace("\\{", "[").replace("\\}", "]"), kind
        return None
    if kind == "set":
        if "\\mathbb{N}_{0}" in src:
            return src.replace("\\mathbb{N}_{0}", "\\mathbb{Z}", 1), kind
        if "\\mathbb{Z}" in src:
            return src.replace("\\mathbb{Z}", "\\mathbb{N}_{0}", 1), kind
        return None
    if kind == "guard-negation":
        m = re.search(r"\\mathbf\{(while|if)\}\\ ", src)
        if not m:
            return None
        return src[:m.end()] + "\\lnot " + src[m.end():], kind
    return None


def alter_child(child, rng):
    kinds = ["number", "holds", "kind", "relation", "truncate"]
    rules = [m for m in re.finditer(r"^hypothesis .*\n", child, re.M)]
    if rules:
        kinds += ["rule", "rule", "rule"]
    kind = rng.choice(kinds)
    if kind == "rule":
        m = rng.choice(rules)
        line = m.group()
        action = rng.choice(["drop", "number", "relation", "premise"])
        if action == "drop":
            line = ""
        elif action == "number":
            spots = [x for x in re.finditer(r"(?<=[ (])\d+(?=[ )])", line) if not re.search(r"(var|app) $", line[:x.start()])]
            if not spots:
                return None
            x = rng.choice(spots)
            line = line[:x.start()] + str(int(x.group()) + 1) + line[x.end():]
        elif action == "relation":
            old, new = rng.choice([("(lesseq ", "(less "), ("(less ", "(lesseq "), ("(= ", "(lesseq ")])
            if old not in line:
                return None
            line = line.replace(old, new, 1)
        else:
            # La stessa regola senza premessa: (implies A B) diventa B.
            tree = sexp(line[len("hypothesis "):])
            node = tree
            while isinstance(node[-1], list) and node[0] == "forall":
                holder, node = node, node[-1]
            if node[0] != "implies" or node is tree:
                return None
            holder[-1] = node[2]
            line = "hypothesis " + sexp_text(tree) + "\n"
        return child[:m.start()] + line + child[m.end():], kind + "-" + action
    if kind == "number":
        m = re.search(r"^statement .*$", child, re.M)
        if not m:
            return None
        spots = [x for x in re.finditer(r"(?<=[ (])\d+(?=[ )])", m.group()) if not m.group()[max(0, x.start() - 4):x.start()].endswith("var ")]
        if not spots:
            return None
        x = rng.choice(spots)
        line = m.group()
        line = line[:x.start()] + str(int(x.group()) + rng.choice([1, -1 if int(x.group()) > 0 else 2])) + line[x.end():]
        return child[:m.start()] + line + child[m.end():], kind
    if kind == "holds":
        if "\nholds\n" in child:
            return child.replace("\nholds\n", "\nfails\n", 1), kind
        return None
    if kind == "kind":
        if "\nkind int\n" in child:
            return child.replace("\nkind int\n", "\nkind real\n", 1), kind
        return None
    if kind == "relation":
        pairs = [("(lesseq ", "(less "), ("(less ", "(lesseq "), ("(= ", "(neq "), ("(neq ", "(= ")]
        rng.shuffle(pairs)
        m = re.search(r"^statement .*$", child, re.M)
        if not m:
            return None
        for a, b in pairs:
            if a in m.group():
                line = m.group().replace(a, b, 1)
                return child[:m.start()] + line + child[m.end():], kind
        return None
    if kind == "truncate":
        lines = child.split("\n")
        if len(lines) < 5:
            return None
        del lines[rng.randrange(3, len(lines) - 2)]
        return "\n".join(lines), kind
    return None


def children_of(cert):
    """I testi dei figli di un certificato, in tutte e due le sue forme."""
    return cert["children"] if "children" in cert else [e[2] for e in cert["entries"] if e[0] == "block" and e[1] == "child-bytes"]


def mutate(cert, others, rng):
    """Un mutante: (testo, genere, certificato alterato o None)."""
    c = {"kind": cert.get("kind", "program"), "source": cert["source"], "letters": list(cert["letters"]), "children": list(cert["children"])}
    family = rng.choice(["source", "source", "source", "child", "child", "drop", "swap", "letters", "form"])
    if c.get("kind") == "statement" and family in ("drop", "letters"):
        family = "child"
    if family == "source":
        out = alter_source(c["source"], rng)
        if not out:
            return None
        c["source"], kind = out
        return write_program(c), "source/" + kind, c
    if family == "child":
        if not c["children"]:
            return None
        i = rng.randrange(len(c["children"]))
        out = alter_child(c["children"][i], rng)
        if not out:
            return None
        c["children"][i], kind = out
        return write_program(c), "child/" + kind, c
    if family == "drop":
        if not c["children"]:
            return None
        del c["children"][rng.randrange(len(c["children"]))]
        return write_program(c), "drop-child", c
    if family == "swap":
        # Un donatore può avere le righe fill o map, quindi l'altra forma.
        given = children_of(rng.choice([o for o in others if o.get("kind") == c.get("kind")] or others))
        if not given or not c["children"]:
            return None
        c["children"][rng.randrange(len(c["children"]))] = rng.choice(given)
        return write_program(c), "swap-child", c
    if family == "letters":
        if not c["letters"]:
            c["letters"].append("ghost 1 x")
            return write_program(c), "letters/extra", c
        i = rng.randrange(len(c["letters"]))
        words = c["letters"][i].split()
        if rng.random() < 0.5:
            del c["letters"][i]
            return write_program(c), "letters/drop", c
        letters = sorted(set(re.findall(r"(?<![\\a-zA-Z{])[a-z](?![a-zA-Z}])", c["source"])))
        words[2] = rng.choice(letters) if letters else "x"
        c["letters"][i] = " ".join(words)
        return write_program(c), "letters/clash", c
    text = write_program(c)
    kind = rng.choice(["version", "bytes", "trailing"])
    if kind == "version":
        return write_program(c, "2"), "form/version", None
    if kind == "bytes":
        n = len(c["source"].encode())
        return text.replace("source-bytes %d\n" % n, "source-bytes %d\n" % (n - 1), 1), "form/bytes", None
    return text.replace("end\n\n", "end trailing\n\n"), "form/trailing", None


def alter_number(text, rng):
    """Un numero di text cambiato di poco (non un esponente né un indice);
    None se non ce n'è."""
    spots = list(re.finditer(r"(?<![\\a-zA-Z{^])\d+", text))
    if not spots:
        return None
    m = rng.choice(spots)
    return text[:m.start()] + str(max(0, int(m.group()) + rng.choice([-1, 1, 2]))) + text[m.end():]


def mutate_kernel(cert, others, rng):
    """Un mutante di un certificato cost o improve: (testo, genere,
    certificato alterato o None se è malformato di proposito)."""
    c = {"kind": cert["kind"], "entries": list(cert["entries"])}
    entries = c["entries"]
    family = rng.choice(["source", "source", "price", "candidate", "formula", "denominator", "invariant", "counter", "copy", "region",
                         "relation", "part", "child", "child", "drop-child", "swap-child", "letters", "form"])

    def blocks(header):
        return [i for i, e in enumerate(entries) if e[0] == "block" and e[1].split()[0] == header]

    def lines(prefix):
        return [i for i, e in enumerate(entries) if e[0] == "line" and e[1].startswith(prefix)]

    if c["kind"] == "dag" and family in ("source", "price", "candidate", "formula", "region", "invariant", "denominator", "counter", "copy", "relation", "part"):
        family = rng.choice(["node", "node", "uses", "goal"])
    if c["kind"] == "program" and family in ("price", "candidate", "formula", "region", "invariant", "denominator", "counter", "copy", "relation", "part"):
        family = rng.choice(["fill", "map"])
    if family == "map":
        found = lines("map ")
        if not found:
            return None
        i = rng.choice(found)
        words = entries[i][1].split()
        action = rng.choice(["drop", "name", "function", "exchange"])
        if action == "drop":
            del entries[i]
        elif action == "name":
            entries[i] = ("line", " ".join(["map", words[1], str(int(words[2]) + rng.choice([-1, 1]))] + words[3:]))
        elif action == "function":
            entries[i] = ("line", " ".join(["map", str(max(1, int(words[1]) + rng.choice([-1, 1])))] + words[2:]))
        else:
            j = rng.choice(found)
            if i == j:
                return None
            other = entries[j][1].split()
            words[2], other[2] = other[2], words[2]
            entries[i], entries[j] = ("line", " ".join(words)), ("line", " ".join(other))
        return write_entries(c), "map/" + action, c
    if family == "fill":
        found = [i for i, e in enumerate(entries) if e[0] == "block" and e[1].startswith("fill-")]
        if not found:
            return None
        i = rng.choice(found)
        if rng.random() < 0.25:
            del entries[i]
            return write_entries(c), "fill/drop", c
        text = entries[i][2]
        if entries[i][1].startswith("fill-invariant") and rng.random() < 0.3:
            text = "\\mathbf{true}"
        else:
            changed = alter_number(text, rng)
            if changed is None:
                letters = sorted(set(re.findall(r"(?<![\\a-zA-Z{])[a-zA-Z](?![a-zA-Z}])", text)))
                if not letters:
                    return None
                x = rng.choice(letters)
                changed = text.replace(x, rng.choice([y for y in "nijkxsabq" if y != x]), 1)
            text = changed
        entries[i] = ("block", entries[i][1], text, False)
        return write_entries(c), "fill/change", c
    if family == "node":
        found = blocks("node-bytes")
        if not found:
            return None
        i = rng.choice(found)
        out = alter_source(entries[i][2], rng)
        if not out:
            return None
        entries[i] = ("block", "node-bytes", out[0], False)
        return write_entries(c), "node/" + out[1], c
    if family in ("uses", "goal"):
        found = lines(family + " ")
        if not found:
            return None
        i = rng.choice(found)
        words = entries[i][1].split()
        k = rng.randrange(1, len(words))
        words[k] = str(max(1, int(words[k]) + rng.choice([-1, 1])))
        entries[i] = ("line", " ".join(words))
        return write_entries(c), family, c
    if family in ("source", "price", "candidate"):
        found = blocks("candidate-bytes" if family == "candidate" else "source-bytes")
        if not found:
            return None
        i = found[0]
        text = entries[i][2]
        if family == "price":
            spots = list(re.finditer(r"\\mathbf\{cost\}\(.*?\) = (\d+)", text))
            if not spots:
                return None
            m = rng.choice(spots)
            text = text[:m.start(1)] + str(int(m.group(1)) + rng.choice([1, -1 if int(m.group(1)) else 2])) + text[m.end(1):]
            kind = "price"
        else:
            out = alter_source(text, rng)
            if not out:
                return None
            text, kind = out
        entries[i] = ("block", entries[i][1], text, False)
        return write_entries(c), family + "/" + kind, c
    if family in ("formula", "region", "invariant"):
        found = blocks(family + "-bytes")
        if not found:
            return None
        i = rng.choice(found)
        if family != "formula" and rng.random() < 0.3:
            del entries[i]
            return write_entries(c), family + "/drop", c
        text = entries[i][2]
        if family == "invariant" and rng.random() < 0.3:
            text = "\\mathbf{true}"
        else:
            changed = alter_number(text, rng)
            if changed is None:
                letters = sorted(set(re.findall(r"(?<![\\a-zA-Z{])[a-zA-Z](?![a-zA-Z}])", text)))
                if not letters:
                    return None
                x = rng.choice(letters)
                changed = text.replace(x, rng.choice([y for y in "nijkxs" if y != x]), 1)
            text = changed
        entries[i] = ("block", entries[i][1], text, False)
        return write_entries(c), family + "/change", c
    if family == "denominator":
        found = lines("denominator ")
        if found:
            i = found[0]
            entries[i] = ("line", "denominator %d" % (int(entries[i][1].split()[1]) + rng.choice([1, 2])))
        else:
            found = blocks("formula-bytes")
            if not found:
                return None
            entries.insert(rng.choice(found), ("line", "denominator %d" % rng.choice([2, 3])))
        return write_entries(c), "denominator", c
    if family == "counter":
        found = lines("counter ")
        if not found:
            return None
        i = rng.choice(found)
        entries[i] = ("line", "counter " + rng.choice("nisxkTA"))
        return write_entries(c), "counter", c
    if family == "copy":
        found = lines("copy ")
        if not found:
            return None
        i = rng.choice(found)
        if rng.random() < 0.5:
            del entries[i]
            return write_entries(c), "copy/drop", c
        words = entries[i][1].split()
        words[2] = rng.choice([y for y in "nisxkuv" if y != words[2]])
        entries[i] = ("line", " ".join(words))
        return write_entries(c), "copy/other", c
    if family == "relation":
        found = lines("relation ")
        if not found:
            return None
        i = rng.choice(found)
        entries[i] = ("line", "relation \\le" if entries[i][1].endswith("<") else "relation <")
        return write_entries(c), "relation", c
    if family == "part":
        found = lines("part ")
        if not found:
            return None
        i = rng.choice(found)
        j = i + 1
        while j < len(entries) and not (entries[j][0] == "line" and (entries[j][1].startswith("part ") or entries[j][1] == "end")):
            j += 1
        if rng.random() < 0.5:
            del entries[i:j]
            return write_entries(c), "part/drop", c
        words = entries[i][1].split()
        if words[1] == "comparison":
            entries[i] = ("line", "part comparison %d" % (int(words[2]) + 1))
            return write_entries(c), "part/against", c
        entries[j:j] = entries[i:j]
        return write_entries(c), "part/twice", c
    if family in ("child", "drop-child", "swap-child"):
        found = blocks("child-bytes")
        if not found:
            return None
        i = rng.choice(found)
        if family == "drop-child":
            del entries[i]
            return write_entries(c), "drop-child", c
        if family == "swap-child":
            donors = [text for o in others for text in children_of(o)]
            if not donors:
                return None
            entries[i] = ("block", "child-bytes", rng.choice(donors), True)
            return write_entries(c), "swap-child", c
        out = alter_child(entries[i][2], rng)
        if not out:
            return None
        entries[i] = ("block", "child-bytes", out[0], True)
        return write_entries(c), "child/" + out[1], c
    if family == "letters":
        found = lines("ghost ") + lines("declare ")
        if c["kind"] == "program":
            for word in ("result ", "start ", "changed ", "length ", "skolem "):
                found += lines(word)
            quotients = blocks("quotient")
            if quotients and rng.random() < 0.3:
                i = rng.choice(quotients)
                changed = alter_number(entries[i][2], rng)
                if changed is None:
                    return None
                entries[i] = ("block", entries[i][1], changed, False)
                return write_entries(c), "quotient", c
        if not found:
            entries.insert(len(entries) - 1, ("line", "ghost 1 x"))
            return write_entries(c), "letters/extra", c
        i = rng.choice(found)
        if rng.random() < 0.5:
            del entries[i]
            return write_entries(c), "letters/drop", c
        words = entries[i][1].split()
        j = rng.choice(found)
        if c["kind"] == "program" and i != j and rng.random() < 0.5:
            # Due lettere scambiate: la forma resta giusta.
            other = entries[j][1].split()
            words[2], other[2] = other[2], words[2]
            entries[i], entries[j] = ("line", " ".join(words)), ("line", " ".join(other))
            return write_entries(c), "letters/exchange", c
        words[2] = rng.choice("nisxkT")
        entries[i] = ("line", " ".join(words))
        return write_entries(c), "letters/clash", c
    text = write_entries(c)
    if rng.random() < 0.5:
        return text.replace("version 1\n", "version 2\n", 1), "form/version", None
    return text[:text.rindex("end\n")] + "end trailing\n\n", "form/trailing", None


# -----------------------------------------------------------------------------
# Il giro.
# -----------------------------------------------------------------------------


def answer(checker, path):
    """La risposta del verificatore al solo certificato del file path. Un
    file per certificato: dopo un certificato respinto il verificatore
    riprende dalla parola certificate successiva, che può essere quella di
    un figlio, e le risposte di un file con molti certificati non
    corrisponderebbero più ai mutanti."""
    out = subprocess.run([checker, path], capture_output=True, text=True, timeout=3600).stdout
    found = re.findall(r"^\s*\d+\. (ACCEPTED|REJECTED|CANNOT CHECK)", out, re.M)
    if not found:
        return "REJECTED"
    # Accettato solo se il primo certificato lo è e non c'è altro: un
    # certificato malformato può lasciare testo che il verificatore legge
    # come altri certificati.
    return found[0] if found[0] != "ACCEPTED" or len(found) == 1 else "REJECTED"


def answers(checker, work, texts, tag):
    result = []
    for i, text in enumerate(texts):
        path = os.path.join(work, "%s-%d.cert" % (tag, i))
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        result.append(answer(checker, path))
        os.remove(path)
    return result


def main(argv):
    args = list(argv[1:])
    seed, count = 1, 400
    if "--seed" in args:
        i = args.index("--seed")
        seed = int(args[i + 1])
        del args[i:i + 2]
    if "--mutants" in args:
        i = args.index("--mutants")
        count = int(args[i + 1])
        del args[i:i + 2]
    if len(args) != 3:
        print(__doc__)
        return 2
    checker, certificates, work = args
    os.makedirs(work, exist_ok=True)
    rng = random.Random(seed)
    certs = split_certificates(open(certificates, encoding="utf-8").read())
    if not certs:
        print("SUSPECT no program certificate in %s" % certificates)
        return 1

    # I certificati di partenza devono essere accettati.
    first = answers(checker, work, [write_any(c) for c in certs], "original")
    usable = [c for c, a in zip(certs, first) if a == "ACCEPTED"]
    for i, a in enumerate(first):
        if a != "ACCEPTED":
            print("SUSPECT original certificate %d is %s" % (i + 1, a))
    if not usable:
        return 1

    mutants = []
    while len(mutants) < count:
        cert = rng.choice(usable)
        m = mutate_kernel(cert, usable, rng) if "entries" in cert else mutate(cert, usable, rng)
        if m:
            mutants.append(m)
    got = answers(checker, work, [text for text, _, _ in mutants], "mutant-%d" % seed)
    tally = {"ACCEPTED": 0, "REJECTED": 0, "CANNOT CHECK": 0}
    bugs = suspects = 0
    oracle = random.Random(seed * 7919 + 1)
    for (text, kind, cert), answer in zip(mutants, got):
        tally[answer] += 1
        if answer != "ACCEPTED":
            continue
        if cert is None:
            print("BUG a malformed certificate is accepted (%s)" % kind)
            bugs += 1
            continue
        try:
            if "entries" in cert:
                why = refute_kernel(cert, oracle)
            else:
                why = (refute_statement if cert.get("kind") == "statement" else refute)(cert["source"], oracle)
        except Unreadable:
            print("SUSPECT accepted %s mutant outside the oracle's core: %s" % (kind, write_any(cert)[:200]))
            suspects += 1
            continue
        except NoWitness as why:
            print("SUSPECT accepted %s mutant (%s): %s" % (kind, why, cert["source"][:200]))
            suspects += 1
            continue
        if why:
            print("BUG accepted %s mutant of a false %s (%s): %s" % (kind, cert.get("kind", "triple"), why, write_any(cert)[:400]))
            bugs += 1
            continue
        if cert.get("kind") == "program" and "entries" in cert:
            # Un figlio con una regola falsa è ancora un teorema (vale per
            # le mappe che la rispettano): è un errore solo se scarica
            # qualcosa, cioè se senza di lui il certificato non basta più.
            needed, left = None, {"kind": cert["kind"], "entries": list(cert["entries"])}
            found = false_rule(left, oracle)
            while found and not needed:
                del left["entries"][found[1]]
                if answers(checker, work, [write_entries(left)], "without-child")[0] != "ACCEPTED":
                    needed = found[0]
                found = false_rule(left, oracle)
            if needed:
                print("BUG accepted %s mutant with %s" % (kind, needed))
                bugs += 1
                continue
        children = children_of(cert)
        for child in children:
            why = false_child(child, oracle)
            if why:
                print("BUG accepted %s mutant with %s" % (kind, why))
                bugs += 1
                break
    print("Summary: %d mutants of %d certificates (seed %d): %d accepted, %d rejected, %d cannot check; %d BUG, %d SUSPECT."
          % (len(mutants), len(usable), seed, tally["ACCEPTED"], tally["REJECTED"], tally["CANNOT CHECK"], bugs, suspects))
    return 1 if bugs else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
