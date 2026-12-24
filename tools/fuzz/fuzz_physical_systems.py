r"""Genera sistemi fisici a caso, li risolve per conto proprio e confronta le risposte del programma.

Uso (sempre con python3 -I, un processo alla volta):

  fuzz_physical_systems.py run PROGRAM COUNT SEED FOLDER [--profile natural|small|classes|letters|broken] [--variants N]
        genera COUNT sistemi dal seme SEED, li fa leggere al programma e li giudica; in FOLDER scrive
        systems.txt (i testi), report.txt (il riassunto) e findings.txt (errori e casi dubbi, già rimpiccioliti)
  fuzz_physical_systems.py judge PROGRAM FILE
        giudica i sistemi di FILE, uno per riga; una riga "# titolo | risposta attesa" prima di un sistema
        viene confrontata anche con l'oracolo ("refused" o "refused: motivo" se non deve esserci risposta)
  fuzz_physical_systems.py solve FILE        solo l'oracolo, senza programma: valori con 30 cifre
  fuzz_physical_systems.py catalogue MAIN    confronta il catalogo scritto qui con quello di MAIN (quaerens/main.c)
  fuzz_physical_systems.py selftest          prove interne dell'oracolo su sistemi risolti a mano
  fuzz_physical_systems.py bench PROGRAM [SECONDS]
        famiglie di sistemi sempre più grandi: tempo di processore e memoria, fino al primo senza risposta

PROGRAM è il programma (mathresearcher). Lo script gli dà i sistemi come voci di un documento .tex, scritto in una cartella
temporanea fuori dal repository, con l'opzione --physics, e legge le righe numerate che stampa: "SOLVED ...: risposta (nota)",
"NOT PROVED: motivo" o "UNSUPPORTED: motivo". Le note tra parentesi vengono riscritte nella forma che leggono check_claims()
e false_exclusion(): la nota intera, e una riga "- percorso: with scelta, domanda would be valore" per ogni semplificazione
scartata. I motivi "not usable" dei frammenti stanno solo nel documento con i passaggi (--proofs), e qui non si controllano.

Da dove viene la verità. Tutto parte dal testo del sistema e dalla sezione "Physical systems" di INSTRUCTION.md: il lettore, le classi
del catalogo, la scelta del modello, le equazioni di connessione e la soluzione sono scritti qui e non chiedono nulla
al programma. Il sistema di equazioni differenziali e algebriche viene ridotto con eliminazione esatta su Q[D], dove D
è la derivata; restano gli stati e i loro valori iniziali. I valori a un istante vengono dalla serie di Taylor del
sistema ridotto con un resto maggiorato, il limite all'infinito dal polinomio minimo della funzione e dal criterio di
Routh-Hurwitz. Non c'è nessuna forma chiusa e nessuna formula di un dispositivo.

Un sistema con le lettere si prova su molti valori delle lettere: alcuni a caso, zero e valori negativi dove le condizioni li
permettono, e i valori in cui un perno dell'eliminazione, un denominatore o un radicando della risposta stampata si annulla.

Esiti:
  ok        risposta uguale all'oracolo, a ogni istante provato e per ogni valore provato delle lettere
  refused   il programma non risponde a un sistema che ha una risposta (contati per motivo)
  agreed    il programma non risponde e l'oracolo dice che non deve
  BUG       risposta diversa, o risposta a un sistema senza soluzione o non determinato, o unità sbagliate
  REASON    rifiuto con un motivo falso (per esempio "contradict" su un sistema che ha soluzione)
  CLAIM     una riga di spiegazione ("with X, q would be V", "a simpler model gives the same answer") falsa
  UNSTABLE  lo stesso sistema scritto in un altro modo riceve un esito diverso
  SUSPECT   l'oracolo non sa decidere
"""
import ast
import collections
import contextlib
import copy
import hashlib
import os
import random
import re
import resource
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field, replace
from decimal import Decimal, localcontext
from fractions import Fraction as Q

# ======================================================================================================================
# 1. ERRORI, COSTANTI, NUMERI
# ======================================================================================================================

CONSTANT_DIGITS = 64           # cifre con cui un numero irrazionale diventa una frazione
AGREEMENT = Decimal('1e-28')   # errore relativo oltre il quale due valori sono diversi


class Refused(Exception):
    """L'item non deve avere una risposta. kind è una parola che dice perché, il messaggio la spiega."""

    def __init__(self, kind, message):
        super().__init__(message)
        self.kind = kind


class Unknown(Exception):
    """L'oracolo non sa decidere: il caso non prova nulla, né per né contro il programma."""


def compute_pi(digits):
    """Pi greco con la formula di Machin, 16 arctan(1/5) - 4 arctan(1/239), come Decimal."""
    with localcontext() as context:
        context.prec = digits + 10

        def arctan_inverse(n):
            power, total, k = Decimal(1) / n, Decimal(0), 0
            while power > Decimal(10) ** (-digits - 8):
                total += power / (2 * k + 1) * (-1) ** k
                power /= n * n
                k += 1
            return total
        return 16 * arctan_inverse(5) - 4 * arctan_inverse(239)


PI_LONG = compute_pi(1200)
PI = Q(str(PI_LONG)[:CONSTANT_DIGITS + 2])


def rational_root(q):
    """Radice quadrata di una frazione non negativa: (valore, esatta)."""
    n, d = q.numerator, q.denominator
    for x in (n, d):
        if isqrt(x) ** 2 != x:
            break
    else:
        return Q(isqrt(n), isqrt(d)), True
    scale = 10 ** CONSTANT_DIGITS
    return Q(isqrt(n * d * scale * scale), d * scale), False


def isqrt(n):
    """Parte intera della radice quadrata di un intero non negativo (metodo di Newton)."""
    if n < 2:
        return n
    x = 1 << ((n.bit_length() + 1) // 2)
    while True:
        y = (x + n // x) // 2
        if y >= x:
            return x
        x = y


def to_decimal(q):
    """Una frazione come Decimal, con la precisione del contesto."""
    return Decimal(q.numerator) / Decimal(q.denominator)


def sin_cos(x, digits):
    """Seno e coseno di un Decimal con circa digits cifre: riduzione modulo 2 pi e serie di Taylor."""
    with localcontext() as context:
        context.prec = digits + 15 + max(0, x.adjusted() if x else 0)
        turn = 2 * +PI_LONG
        x = x - turn * (x / turn).to_integral_value()
        x /= 16
        term, s, c, k = Decimal(1), Decimal(0), Decimal(0), 0
        limit = Decimal(10) ** (-context.prec)
        while abs(term) > limit or k < 4:
            if k % 2:
                s += term * (-1) ** (k // 2)
            else:
                c += term * (-1) ** (k // 2)
            k += 1
            term = term * x / k
        for _ in range(4):
            s, c = 2 * s * c, c * c - s * s
        return s, c


# ======================================================================================================================
# 2. UNITÀ DI MISURA E DIMENSIONI
# ======================================================================================================================
#
# Una dimensione è una settupla di esponenti (kg m s A K mol cd), frazioni perché una radice li dimezza.

BASES = ('kg', 'm', 's', 'A', 'K', 'mol', 'cd')
PURE = (Q(0),) * 7
ANY = None                     # dimensione dello zero scritto da solo: va bene con tutte


def dimension(text):
    """La dimensione scritta come 'kg m^2 s^-3'."""
    out = [Q(0)] * 7
    for word in text.split():
        name, _, power = word.partition('^')
        out[BASES.index(name)] += int(power or 1)
    return tuple(out)


def times(a, b, k=1):
    """Dimensione di x * y^k."""
    return tuple(x + k * y for x, y in zip(a, b))


SYMBOLS = {name: (Q(1), dimension(name)) for name in BASES}
SYMBOLS.update({
    'g': (Q(1, 1000), dimension('kg')), 'min': (Q(60), dimension('s')), 'h': (Q(3600), dimension('s')),
    'L': (Q(1, 1000), dimension('m^3')), 'rad': (Q(1), PURE), 'Hz': (Q(1), dimension('s^-1')),
    'N': (Q(1), dimension('kg m s^-2')), 'J': (Q(1), dimension('kg m^2 s^-2')), 'W': (Q(1), dimension('kg m^2 s^-3')),
    'Pa': (Q(1), dimension('kg m^-1 s^-2')), 'C': (Q(1), dimension('A s')), 'V': (Q(1), dimension('kg m^2 s^-3 A^-1')),
    r'\Omega': (Q(1), dimension('kg m^2 s^-3 A^-2')), 'S': (Q(1), dimension('kg^-1 m^-2 s^3 A^2')),
    'F': (Q(1), dimension('kg^-1 m^-2 s^4 A^2')), 'H': (Q(1), dimension('kg m^2 s^-2 A^-2')),
    'Wb': (Q(1), dimension('kg m^2 s^-2 A^-1')), 'T': (Q(1), dimension('kg s^-2 A^-1'))})
PREFIXES = {'G': Q(10) ** 9, 'M': Q(10) ** 6, 'k': Q(1000), 'd': Q(1, 10), 'c': Q(1, 100), 'm': Q(1, 1000),
            r'\mu': Q(1, 10 ** 6), 'n': Q(1, 10 ** 9), 'p': Q(1, 10 ** 12)}
PREFIXED = ('m', 's', 'A', 'K', 'mol', 'g', 'L', 'Hz', 'N', 'J', 'W', 'Pa', 'C', 'V', r'\Omega', 'S', 'F', 'H', 'Wb', 'T')

UNIT_TOKEN = re.compile(r'(?P<space>(?:\s|\\cdot(?![A-Za-z])|\\[,:; ]|~|\\q?quad(?![A-Za-z]))+)'
                        r'|(?P<symbol>(?:\\mu(?![A-Za-z])\s*)?(?:[A-Za-z]*\\Omega(?![A-Za-z])|[A-Za-z]+))'
                        r'(?:\s*\^\s*(?P<power>\d|\{\s*-?\d+\s*\}))?'
                        r'|(?P<sign>[/()])')


def unit_symbol(text):
    """Un simbolo con il suo eventuale prefisso; un simbolo della tabella vince sempre su un prefisso."""
    text = re.sub(r'\s+', '', text)
    if text in SYMBOLS:
        return SYMBOLS[text]
    for prefix, factor in PREFIXES.items():
        if text.startswith(prefix) and text[len(prefix):] in PREFIXED:
            value, dims = SYMBOLS[text[len(prefix):]]
            return factor * value, dims
    raise Refused('read', 'unknown unit ' + text)


def read_unit(text, memory={}):
    """Il contenuto di \\mathrm{...} come (fattore verso le unità coerenti, dimensione)."""
    if text in memory:
        return memory[text]
    tokens, at = [], 0
    while at < len(text):
        found = UNIT_TOKEN.match(text, at)
        if not found:
            raise Refused('read', 'unit ' + text)
        at = found.end()
        if found.group('space') is not None:
            # il solo spazio bianco non separa: "m s" si stampa come "ms"
            tokens.append(('space', bool(found.group('space').strip()) or '\\ ' in found.group('space')))
        elif found.group('symbol'):
            value, dims = unit_symbol(found.group('symbol'))
            power = int((found.group('power') or '1').strip('{} '))
            if not value ** power or abs(power) > 32:
                raise Refused('read', 'unit ' + text)
            tokens.append(('factor', (value ** power, tuple(d * power for d in dims))))
        else:
            tokens.append((found.group('sign'), None))
    at = 0

    def skip():
        nonlocal at
        while at < len(tokens) and tokens[at] == ('space', False):
            at += 1

    def one():
        """Un fattore: (valore, dimensione)."""
        nonlocal at
        skip()
        if at < len(tokens) and tokens[at][0] == 'factor':
            at += 1
            return tokens[at - 1][1]
        raise Refused('read', 'unit ' + text)

    def product():
        """Un prodotto di fattori, con uno spazio stampato o un punto tra l'uno e l'altro."""
        nonlocal at
        value, dims = one()
        while True:
            skip()
            if at < len(tokens) and tokens[at] == ('space', True):
                at += 1
                more, extra = one()
                value, dims = value * more, times(dims, extra)
            else:
                return value, dims
    value, dims = product()
    if at < len(tokens) and tokens[at][0] == '/':
        at += 1
        skip()
        if at < len(tokens) and tokens[at][0] == '(':
            at += 1
            below, extra = product()
            if at >= len(tokens) or tokens[at][0] != ')':
                raise Refused('read', 'unit ' + text)
            at += 1
        else:
            below, extra = one()
        value, dims = value / below, times(dims, extra, -1)
    skip()
    if at != len(tokens):
        raise Refused('read', 'unit ' + text)
    memory[text] = value, dims
    return value, dims


# ======================================================================================================================
# 3. LETTURA DEL TESTO
# ======================================================================================================================
#
# Le espressioni sono tuple:
#   ('num', q) ('unit', fattore, dimensione, testo) ('qty', valore, dimensione) ('pi',) ('t',)
#   ('path', 'c.v', k)            la k-esima derivata di un nome
#   ('at', 'c.v', k, espressione) il suo valore a un istante; None per \infty
#   ('+', a, b) ('-', a, b) ('neg', a) ('*', a, b) ('/', a, b) ('^', a, n) ('sqrt', a) ('fn', nome, a) ('exp', a)
# 'qty' esiste solo in ciò che scrive il generatore: l'unità si sceglie quando si scrive il testo.

GREEK = set('alpha beta gamma delta epsilon varepsilon zeta eta theta vartheta iota kappa lambda mu nu xi rho varrho sigma '
            'varsigma tau upsilon phi varphi chi psi omega Gamma Delta Theta Lambda Xi Pi Sigma Upsilon Phi Psi Omega ell '
            'hbar'.split())
RELATIONS = {'=': '=', r'\ne': '!=', '<': '<', r'\le': '<=', '>': '>', r'\ge': '>='}
FUNCTIONS = ('sin', 'cos', 'tan', 'ln', 'exp')

SPACING = re.compile(r'(?:\\[,;:!\s]|~|\\q?quad(?![A-Za-z])|\\(?:displaystyle|left|right)(?![A-Za-z])|%[^\n]*|\s)+')
TOKEN = re.compile(r'\\mathrm\s*\{(?P<unit>(?:[^{}]|\{[^{}]*\})*)\}|\\mathbf\s*\{(?P<key>\w+)\}'
                   r'|\\operatorname\s*\{(?P<cls>[A-Za-z0-9]+)\}|\\mathit\s*\{(?P<word>[A-Za-z0-9]+)\}|\\cite\s*\{(?P<cite>[^{}]*)\}'
                   r'|(?P<cmd>\\[A-Za-z]+)|(?P<num>\d+(?:\.\d+)?)|(?P<let>[A-Za-z])|(?P<sym>[-+*/^_(){}=<>,;.])')


@dataclass
class Fragment:
    """Un frammento di un fenomeno: una descrizione tra quelle che si escludono."""
    name: str
    approximates: list = field(default_factory=list)
    needs: list = field(default_factory=list)
    ports: list = field(default_factory=list)          # (nome, classe della porta)
    variables: list = field(default_factory=list)      # (nome, unità)
    laws: list = field(default_factory=list)           # (sinistra, destra)
    requires: list = field(default_factory=list)       # (sinistra, relazione, destra)
    valid: list = field(default_factory=list)


@dataclass
class Phenomenon:
    """Un fenomeno: al più un frammento se è facoltativo, altrimenti esattamente uno."""
    name: str
    optional: bool
    fragments: list


@dataclass
class Part:
    """Un'istanza dichiarata in una classe o nel sistema."""
    name: str
    cls: str
    args: list = field(default_factory=list)           # (parametro, espressione)


@dataclass
class Param:
    """Un parametro di una classe; timed se può dipendere da t."""
    name: str
    unit: str
    timed: bool = False
    default: object = None


@dataclass
class Klass:
    """Una classe dell'item o del catalogo. Il corpo del sistema è una Klass senza nome, con i campi in più in fondo."""
    name: str = ''
    params: list = field(default_factory=list)
    base: str = None
    ports: list = field(default_factory=list)
    variables: list = field(default_factory=list)
    laws: list = field(default_factory=list)
    requires: list = field(default_factory=list)
    valid: list = field(default_factory=list)
    parts: list = field(default_factory=list)
    connects: list = field(default_factory=list)       # liste di percorsi
    phenomena: list = field(default_factory=list)
    model: list = field(default_factory=list)          # (percorso del fenomeno, frammento o None)
    initially: list = field(default_factory=list)      # (sinistra, destra)


@dataclass
class Item:
    """Un problema intero. goal è 'find' o 'prove'; asked contiene (espressione, testo nel sorgente)."""
    ports: list = field(default_factory=list)          # (nome, [(variabile, unità, flusso)])
    classes: list = field(default_factory=list)
    system: Klass = field(default_factory=Klass)
    goal: str = 'find'
    asked: list = field(default_factory=list)
    within: object = None


def tokens_of(text):
    """I segni del testo: (genere, valore, inizio, fine)."""
    out, at = [], 0
    while True:
        space = SPACING.match(text, at)
        if space:
            at = space.end()
        if at >= len(text):
            out.append(('end', '', at, at))
            return out
        found = TOKEN.match(text, at)
        if not found:
            raise Refused('read', 'unexpected character at ' + text[at:at + 20])
        out.append((found.lastgroup, found.group(found.lastgroup), at, found.end()))
        at = found.end()


class Reader:
    """Lettore a discesa ricorsiva della notazione, sezioni 1-3 del documento."""

    def __init__(self, text):
        self.text, self.tokens, self.at = text, tokens_of(text), 0
        self.is_variable = None          # nelle domande: dice se un percorso è una variabile

    def peek(self, ahead=0):
        return self.tokens[min(self.at + ahead, len(self.tokens) - 1)][:2]

    def next(self):
        token = self.tokens[self.at]
        self.at = min(self.at + 1, len(self.tokens) - 1)
        return token[:2]

    def sees(self, value, kind='sym'):
        return self.peek() == (kind, value)

    def accepts(self, value, kind='sym'):
        if self.sees(value, kind):
            self.next()
            return True
        return False

    def expects(self, value, kind='sym'):
        if not self.accepts(value, kind):
            self.fail('expected ' + value)

    def fail(self, message):
        start = self.tokens[self.at][2]
        raise Refused('read', '%s at "%s"' % (message, self.text[start:start + 25]))

    # ------------------------------------------------------------------------------------------------ nomi e percorsi
    def name(self):
        """Un nome nella grafia canonica: l'indice sempre tra graffe."""
        kind, value = self.next()
        if kind == 'cmd' and value[1:] in GREEK:
            base = value
        elif kind == 'word':
            base = r'\mathit{%s}' % value
        elif kind == 'let':
            base = value
        else:
            self.at -= 1
            self.fail('expected a name')
        if self.accepts('_'):
            if self.accepts('{'):
                word = ''
                while not self.sees('}'):
                    kind, value = self.next()
                    if kind not in ('let', 'num') or '.' in value:
                        self.fail('subscript')
                    word += value
                self.next()
            else:
                kind, word = self.next()
                if kind not in ('let', 'num') or len(word) != 1:
                    self.fail('subscript')
            base += '_{%s}' % word
        if base in ('e', 't'):
            self.fail('reserved name ' + base)
        return base

    def names(self):
        out = [self.name()]
        while self.accepts(','):
            out.append(self.name())
        return out

    def path(self):
        """Un percorso, nomi separati da punti."""
        out = [self.name()]
        while self.accepts('.'):
            out.append(self.name())
        if len(out) > 12:
            self.fail('path too long')
        return '.'.join(out)

    def unit(self):
        """L'unità di una dichiarazione, come testo; '1' se è un numero puro."""
        kind, value = self.next()
        if kind == 'unit':
            read_unit(value)
            return value
        if (kind, value) == ('num', '1'):
            return '1'
        self.fail('expected a unit')

    # --------------------------------------------------------------------------------------------------- espressioni
    def sum(self):
        """Una somma di prodotti; il segno iniziale vale per il primo prodotto."""
        sign = self.next()[1] if self.peek() in (('sym', '-'), ('sym', '+')) else '+'
        node = self.product()
        if sign == '-':
            node = ('neg', node)
        while self.peek() in (('sym', '-'), ('sym', '+')):
            sign = self.next()[1]
            node = (sign, node, self.product())
        return node

    def starts_factor(self):
        """Il prossimo simbolo può cominciare un fattore?"""
        kind, value = self.peek()
        if kind in ('num', 'unit', 'let', 'word'):
            return True
        if kind == 'cmd':
            return value[1:] in GREEK or value[1:] in FUNCTIONS or value in (r'\frac', r'\sqrt', r'\pi', r'\dot', r'\ddot')
        return (kind, value) == ('sym', '(')

    def product(self):
        """Un prodotto: il segno di moltiplicazione si può omettere, tranne tra due numeri."""
        node = self.factor()
        while True:
            if self.peek() in (('cmd', r'\cdot'), ('cmd', r'\times')):
                self.next()
            elif not self.starts_factor():
                return node
            elif self.peek()[0] == 'num' and self.tokens[self.at - 1][0] == 'num':
                self.fail('two adjacent numbers')
            node = ('*', node, self.factor())

    def integer(self):
        """L'esponente di una potenza: un intero tra graffe, o una sola cifra."""
        if self.accepts('{'):
            sign = -1 if self.accepts('-') else 1
            kind, value = self.next()
            self.expects('}')
        else:
            sign = 1
            kind, value = self.next()
            if len(value) != 1:
                self.fail('exponent')
        if kind != 'num' or '.' in value or int(value) > 32:
            self.fail('exponent')
        return sign * int(value)

    def factor(self):
        """Una base con la sua potenza."""
        node = self.base()
        if self.accepts('^'):
            node = ('^', node, self.integer())
        return node

    def braces(self):
        """Un'espressione tra graffe."""
        self.expects('{')
        node = self.sum()
        self.expects('}')
        return node

    def base(self):
        """Un numero, un'unità, t, un esponenziale, una parentesi, una frazione, una radice, una funzione, un percorso."""
        kind, value = self.peek()
        if kind == 'num':
            self.next()
            return ('num', Q(value))
        if kind == 'unit':
            self.next()
            factor, dims = read_unit(value)
            return ('unit', factor, dims, value)
        if (kind, value) == ('let', 't') and self.peek(1) != ('sym', '_'):
            self.next()
            return ('t',)
        if (kind, value) == ('let', 'e') and self.peek(1) == ('sym', '^'):
            self.next()
            self.next()
            return ('exp', self.braces() if self.sees('{') else self.factor())
        if self.accepts('('):
            node = self.sum()
            self.expects(')')
            return node
        if kind == 'cmd':
            if value == r'\frac':
                self.next()
                above = self.braces()
                return ('/', above, self.braces())
            if value == r'\sqrt':
                self.next()
                return ('sqrt', self.braces())
            if value == r'\pi':
                self.next()
                return ('pi',)
            if value[1:] in FUNCTIONS:
                self.next()
                argument = self.factor()
                return ('exp', argument) if value == r'\exp' else ('fn', value[1:], argument)
            if value in (r'\dot', r'\ddot'):
                self.next()
                braced = self.accepts('{')
                path = self.path()
                if braced:
                    self.expects('}')
                return self.applied(path, 1 if value == r'\dot' else 2)
        if self.starts_factor():
            return self.applied(self.path(), 0)
        self.fail('expected an expression')

    def applied(self, path, order):
        """Un percorso; in una domanda, se è una variabile seguita da una parentesi, il suo valore a un istante."""
        if self.is_variable and self.sees('(') and self.is_variable(path):
            self.next()
            when = None if self.accepts(r'\infty', 'cmd') else self.sum()
            self.expects(')')
            return ('at', path, order, when)
        return ('path', path, order)

    def condition(self):
        """Una relazione tra due espressioni."""
        left = self.sum()
        kind, value = self.next()
        if value not in RELATIONS or kind not in ('sym', 'cmd'):
            self.at -= 1
            self.fail('expected a relation')
        return left, RELATIONS[value], self.sum()

    def equation(self):
        """Una relazione che deve essere un'uguaglianza; il titolo citato dopo di essa non serve."""
        left, relation, right = self.condition()
        if relation != '=':
            self.fail('expected an equation')
        if self.peek()[0] == 'cite':
            self.next()
        return left, right

    def cited_condition(self):
        """Una condizione di validità: come dopo una legge, la pagina citata non serve."""
        out = self.condition()
        if self.peek()[0] == 'cite':
            self.next()
        return out

    def separated(self, read):
        out = [read()]
        while self.accepts(','):
            out.append(read())
        return out

    # ------------------------------------------------------------------------------------------------- dichiarazioni
    def typed_names(self, read_type):
        """names : tipo { , names : tipo }. Un gruppo di variabili può essere un segnale, \\mathbf{input} o \\mathbf{output}
        davanti ai nomi: l'oracolo non modella i segnali e il segno si salta, così il catalogo si legge per intero."""
        out = []
        while True:
            if not self.accepts('input', 'key'):
                self.accepts('output', 'key')
            names = self.names()
            self.expects(r'\colon', 'cmd')
            kind = read_type()
            out += [(name, kind) for name in names]
            if not self.accepts(','):
                return out

    def class_name(self):
        """Il nome di una classe."""
        kind, value = self.next()
        if kind != 'cls':
            self.at -= 1
            self.fail('expected a class')
        return value

    def argument(self):
        """Il valore di un parametro di un componente."""
        name = self.name()
        self.expects('=')
        return name, self.sum()

    def section(self, target, only=None):
        """Una sezione, senza il punto e virgola; target è una Klass o un Fragment."""
        kind, value = self.peek()
        if kind == 'cls' and only is None:
            self.next()
            while True:
                part = Part(self.name(), value)
                if self.accepts('('):
                    part.args = self.separated(self.argument)
                    self.expects(')')
                target.parts.append(part)
                if not self.accepts(','):
                    return
        if kind != 'key' or only is not None and value not in only:
            self.fail('expected a section')
        self.next()
        if value == 'ports':
            target.ports += self.typed_names(self.class_name)
        elif value == 'variables':
            target.variables += self.typed_names(self.unit)
        elif value == 'laws':
            target.laws += self.separated(self.equation)
        elif value == 'requires':
            target.requires += self.separated(self.condition)
        elif value == 'valid':
            target.valid += self.separated(self.cited_condition)
        elif value == 'connect':
            target.connects.append(self.separated(self.path))
            if len(target.connects[-1]) < 2:
                self.fail('connect needs two ports')
        elif value == 'parameters':
            target.params += [Param(name, unit) for name, unit in self.typed_names(self.unit)]
        elif value == 'model':
            def choice():
                path = self.path()
                self.expects('=')
                return path, None if self.accepts('none', 'key') else self.name()
            target.model += self.separated(choice)
        elif value == 'initially':
            target.initially += self.separated(self.equation)
        else:
            self.fail('unknown section ' + value)

    def klass(self):
        """Una classe, dal nome alla parola end: prima le sezioni del corpo, poi i fenomeni."""
        out = Klass(self.class_name())
        if self.accepts('('):
            while True:
                param = Param(self.name(), '')
                if self.accepts('('):
                    if self.next() != ('let', 't'):
                        self.fail('expected t')
                    self.expects(')')
                    param.timed = True
                self.expects(r'\colon', 'cmd')
                param.unit = self.unit()
                if self.accepts('='):
                    param.default = self.sum()
                out.params.append(param)
                if not self.accepts(','):
                    break
            self.expects(')')
        if self.accepts('extends', 'key'):
            out.base = self.class_name()
            self.expects(';')
        while not self.sees('end', 'key') and not self.sees('phenomenon', 'key'):
            if self.peek()[0] == 'key' and self.peek()[1] in ('parameters', 'model', 'initially'):
                self.fail('section of a system in a class')
            self.section(out)
            self.expects(';')
        while self.accepts('phenomenon', 'key'):
            phenomenon = Phenomenon(self.name(), self.accepts('optional', 'key'), [])
            while self.accepts('fragment', 'key'):
                fragment = Fragment(self.name())
                if self.accepts('approximates', 'key'):
                    fragment.approximates = self.names()
                if self.accepts('needs', 'key'):
                    fragment.needs = self.names()
                self.expects(r'\colon', 'cmd')
                while self.peek()[0] == 'key' and self.peek()[1] not in ('fragment', 'phenomenon', 'end'):
                    self.section(fragment, ('ports', 'variables', 'laws', 'requires', 'valid'))
                    self.expects(';')
                phenomenon.fragments.append(fragment)
            if not phenomenon.fragments:
                self.fail('a phenomenon without fragments')
            out.phenomena.append(phenomenon)
        self.expects('end', 'key')
        self.expects(';')
        return out

    def port(self):
        """Una classe di porte: le sue grandezze, con flow se la somma nel nodo è zero."""
        name, variables = self.class_name(), []
        self.expects('(')
        while True:
            flow = self.accepts('flow', 'key')
            variable = self.name()
            self.expects(r'\colon', 'cmd')
            variables.append((variable, self.unit(), flow))
            if not self.accepts(','):
                break
        self.expects(')')
        self.expects(';')
        return name, variables

    def declarations(self):
        """Le classi di porte e le classi che precedono il sistema."""
        out = Item()
        while self.peek() in (('key', 'port'), ('key', 'class')):
            if self.next()[1] == 'port':
                out.ports.append(self.port())
            else:
                out.classes.append(self.klass())
        return out

    def item(self):
        """Un item intero: porte, classi, sistema, domanda."""
        out = self.declarations()
        self.expects('system', 'key')
        while self.peek() not in (('key', 'find'), ('key', 'prove')):
            if self.peek() == ('key', 'ports'):
                self.fail('ports in a system')
            self.section(out.system)
            self.expects(';')
        out.goal = self.next()[1]
        library = Library(out)
        self.is_variable = lambda path: library.kind_of(path) == 'variable'
        while True:
            start = self.tokens[self.at][2]
            node = self.sum() if out.goal == 'find' else self.condition()
            out.asked.append((node, self.text[start:self.tokens[self.at - 1][3]]))
            if not self.accepts(','):
                break
        if self.accepts('within', 'key'):
            out.within = self.sum()
        if self.peek()[0] != 'end':
            self.fail('unexpected text after the question')
        return out


def read_item(text):
    """Il sistema scritto in text."""
    return Reader(text).item()


# ======================================================================================================================
# 4. IL CATALOGO E LE CLASSI
# ======================================================================================================================
#
# Il catalogo è riscritto qui in una notazione diversa da quella del documento, letta da ast di Python: der(x) è la derivata,
# x_0 è x_{0}, theta è \theta. Il comando "catalogue" lo confronta con il testo del documento.

CATALOGUE_PORTS = [('Pin', 'v:V', 'i:A'), ('Flange', 's:m', 'f:N'), ('Shaft', 'theta:rad', r'tau:N \cdot m'),
                   ('HeatPort', 'T:K', 'Q:W'), ('FluidPort', 'p:Pa', 'q:m^3/s')]


def plain_name(text):
    """Il nome canonico di un identificatore Python: theta_0 diventa \\theta_{0}."""
    head, _, tail = text.partition('_')
    if head in GREEK:
        head = '\\' + head
    elif len(head) > 1:
        head = r'\mathit{%s}' % head
    return head + ('_{%s}' % tail if tail else '')


def plain_expression(text):
    """Un'espressione scritta in Python come tupla di questo programma."""
    def convert(node):
        """Un nodo dell'albero di Python; der(x) è la derivata, x.y un percorso."""
        if isinstance(node, ast.BinOp):
            left = convert(node.left)
            if isinstance(node.op, ast.Pow):
                return ('^', left, ast.literal_eval(node.right))
            return ({ast.Add: '+', ast.Sub: '-', ast.Mult: '*', ast.Div: '/'}[type(node.op)], left, convert(node.right))
        if isinstance(node, ast.UnaryOp):
            return ('neg', convert(node.operand))
        if isinstance(node, ast.Constant):
            return ('num', Q(str(node.value)))
        if isinstance(node, ast.Call):
            inner = convert(node.args[0])
            return ('path', inner[1], inner[2] + 1)
        parts = []
        while isinstance(node, ast.Attribute):
            parts.append(node.attr)
            node = node.value
        parts.append(node.id)
        return ('path', '.'.join(plain_name(p) for p in reversed(parts)), 0)
    return convert(ast.parse(text.strip(), mode='eval').body)


def plain_pairs(text):
    """'a, b: Pin; c: Shaft' come lista di (nome, tipo)."""
    out = []
    for group in filter(None, (g.strip() for g in text.split(';'))):
        names, kind = group.split(':')
        out += [(plain_name(n.strip()), kind.strip()) for n in names.split(',')]
    return out


def plain_equations(text):
    """Uguaglianze separate da punto e virgola."""
    return [tuple(plain_expression(side) for side in law.split('=')) for law in filter(None, (x.strip() for x in text.split(';')))]


def plain_conditions(text):
    """Relazioni separate da punto e virgola."""
    out = []
    for piece in filter(None, (x.strip() for x in text.split(';'))):
        left, relation, right = re.match(r'(.*?)\s*(!=|<=|>=|<|>|=)\s*(.*)', piece).groups()
        out.append((plain_expression(left), relation, plain_expression(right)))
    return out


def plain_fragment(name, approximates='', ports='', laws='', requires=''):
    """Un frammento del catalogo."""
    return Fragment(plain_name(name), [plain_name(x) for x in approximates.split()], [], plain_pairs(ports), [],
                    plain_equations(laws), plain_conditions(requires))


def plain_class(name, params='', base=None, ports='', variables='', laws='', requires='', phenomena=()):
    """Una classe del catalogo. params: 'R:\\Omega; V(t):V; l_0:m=0'."""
    out = Klass(name, base=base, ports=plain_pairs(ports), variables=plain_pairs(variables), laws=plain_equations(laws),
                requires=plain_conditions(requires))
    for text in filter(None, (x.strip() for x in params.split(';'))):
        head, _, default = text.partition('=')
        label, unit = head.split(':')
        out.params.append(Param(plain_name(label.replace('(t)', '').strip()), unit.strip(), '(t)' in label,
                                plain_expression(default) if default else None))
    for label, optional, *fragments in phenomena:
        out.phenomena.append(Phenomenon(plain_name(label), optional, list(fragments)))
    return out


CATALOGUE = [
    plain_class('Ground', ports='p:Pin', laws='p.v = 0'),
    plain_class('TwoPin', ports='p, n:Pin', variables='v:V; i:A', laws='v = p.v - n.v; p.i + n.i = 0; i = p.i'),
    plain_class('Resistor', r'R:\Omega', 'TwoPin', laws='v = R*i', requires='R > 0', phenomena=[
        ('heating', True, plain_fragment('joule', ports='h:HeatPort', laws='h.Q = -v*i'))]),
    plain_class('Wire', r'R:\Omega', 'TwoPin', phenomena=[
        ('resistance', False, plain_fragment('ohmic', laws='v = R*i', requires='R > 0'),
         plain_fragment('ideal', 'ohmic', laws='v = 0'))]),
    plain_class('Capacitor', 'C:F', 'TwoPin', requires='C > 0', phenomena=[
        ('charge', False, plain_fragment('storage', laws='i = C*der(v)'), plain_fragment('equilibrium', 'storage', laws='i = 0'))]),
    plain_class('Inductor', 'L:H', 'TwoPin', requires='L > 0', phenomena=[
        ('flux', False, plain_fragment('storage', laws='v = L*der(i)'), plain_fragment('equilibrium', 'storage', laws='v = 0'))]),
    plain_class('Battery', r'E:V; r:\Omega', 'TwoPin', phenomena=[
        ('resistance', False, plain_fragment('internal', laws='v = E + r*i', requires='r > 0'),
         plain_fragment('ideal', 'internal', laws='v = E'))]),
    plain_class('VoltageSource', 'V(t):V', 'TwoPin', laws='v = V'),
    plain_class('CurrentSource', 'I(t):A', 'TwoPin', laws='i = I'),
    plain_class('Fixed', 's_0(t):m=0', ports='p:Flange', laws='p.s = s_0'),
    plain_class('Mass', 'm:kg; g:m/s^2', ports='p:Flange', variables='s:m; v:m/s; a:m/s^2; w:N', requires='m > 0',
                laws='s = p.s; v = der(s); a = der(v)', phenomena=[
        ('weight', False, plain_fragment('gravity', laws='w = m*g'), plain_fragment('weightless', 'gravity', laws='w = 0')),
        ('inertia', False, plain_fragment('newton', laws='m*a = p.f + w'), plain_fragment('static', 'newton', laws='p.f + w = 0'))]),
    plain_class('Link', ports='a, b:Flange', variables='x:m; f:N', laws='x = b.s - a.s; b.f = f; a.f = -f'),
    plain_class('Spring', 'k:N/m; l_0:m=0', 'Link', laws='f = k*(x - l_0)', requires='k > 0'),
    plain_class('Rod', 'l:m; k:N/m', 'Link', phenomena=[
        ('elasticity', False, plain_fragment('elastic', laws='f = k*(x - l)', requires='k > 0'),
         plain_fragment('rigid', 'elastic', laws='x = l'))]),
    plain_class('Damper', r'c:N \cdot s/m', 'Link', laws='f = c*der(x)', requires='c > 0', phenomena=[
        ('heating', True, plain_fragment('friction', ports='h:HeatPort', laws='h.Q = -f*der(x)'))]),
    plain_class('Force', 'F(t):N', ports='p:Flange', laws='p.f = -F'),
    plain_class('FixedShaft', 'theta_0(t):rad=0', ports='p:Shaft', laws='p.theta = theta_0'),
    plain_class('Inertia', r'I:kg \cdot m^2', ports='p:Shaft', variables='theta:rad; omega:rad/s; alpha:rad/s^2', requires='I > 0',
                laws='theta = p.theta; omega = der(theta); alpha = der(omega)', phenomena=[
        ('inertia', False, plain_fragment('newton', laws='I*alpha = p.tau'), plain_fragment('static', 'newton', laws='p.tau = 0'))]),
    plain_class('Coupling', ports='a, b:Shaft', variables=r'theta:rad; tau:N \cdot m',
                laws='theta = b.theta - a.theta; b.tau = tau; a.tau = -tau'),
    plain_class('TorsionSpring', r'kappa:N \cdot m; theta_0:rad=0', 'Coupling', laws='tau = kappa*(theta - theta_0)',
                requires='kappa > 0'),
    plain_class('RotationalDamper', r'c:N \cdot m \cdot s', 'Coupling', laws='tau = c*der(theta)', requires='c > 0'),
    plain_class('Gear', 'r:1', ports='a, b:Shaft', laws='a.theta = r*b.theta; r*a.tau + b.tau = 0', requires='r != 0'),
    plain_class('Torque', r'M(t):N \cdot m', ports='p:Shaft', laws='p.tau = -M'),
    plain_class('Wheel', 'R:m', ports='a:Shaft; b:Flange', laws='b.s = R*a.theta; a.tau = -R*b.f', requires='R > 0'),
    plain_class('ThermalBody', 'C:J/K', ports='p:HeatPort', variables='T:K', laws='T = p.T', requires='C > 0', phenomena=[
        ('energy', False, plain_fragment('storage', laws='p.Q = C*der(T)'), plain_fragment('equilibrium', 'storage', laws='p.Q = 0'))]),
    plain_class('ThermalConductor', 'G:W/K', ports='a, b:HeatPort', variables='P:W', requires='G > 0',
                laws='P = a.Q; a.Q + b.Q = 0; P = G*(a.T - b.T)'),
    plain_class('FixedTemperature', 'T_0(t):K', ports='p:HeatPort', laws='p.T = T_0'),
    plain_class('HeatSource', 'P(t):W', ports='p:HeatPort', laws='p.Q = -P'),
    plain_class('Reservoir', 'p_0(t):Pa=0', ports='a:FluidPort', laws='a.p = p_0'),
    plain_class('Tank', 'A:m^2; rho:kg/m^3; g:m/s^2', ports='a:FluidPort', variables='h:m', requires='A > 0; rho > 0; g > 0',
                laws='a.p = rho*g*h', phenomena=[
        ('level', False, plain_fragment('storage', laws='a.q = A*der(h)'), plain_fragment('steady', 'storage', laws='a.q = 0'))]),
    plain_class('Pipe', r'R:Pa \cdot s/m^3', ports='a, b:FluidPort', variables='q:m^3/s', requires='R > 0',
                laws='q = a.q; a.q + b.q = 0; a.p - b.p = R*q'),
    plain_class('FlowSource', 'R_V(t):m^3/s', ports='a:FluidPort', laws='a.q = -R_V'),
    plain_class('Machine', r'k:V \cdot s', 'TwoPin', ports='b:Shaft', laws='v = k*der(b.theta); b.tau = -k*i', requires='k != 0'),
    plain_class('Piston', 'A:m^2', ports='a:FluidPort; b:Flange', laws='b.f = -A*a.p; a.q = A*der(b.s)', requires='A > 0'),
]


def unit_of(text):
    """(fattore, dimensione) dell'unità di una dichiarazione."""
    return (Q(1), PURE) if text == '1' else read_unit(text)


class Library:
    """Le classi del catalogo e dell'item, con l'eredità già sviluppata."""

    def __init__(self, item):
        """Raccoglie le classi e rifiuta quelle dichiarate due volte e i nomi sconosciuti."""
        self.item, self.ports, self.classes = item, {}, {}
        for name, potential, flow in CATALOGUE_PORTS:
            pairs = [x.split(':') + [k] for k, x in enumerate((potential, flow))]
            self.ports[name] = [(plain_name(n), u, bool(k)) for n, u, k in pairs]
        for klass in CATALOGUE:
            self.classes[klass.name] = klass
        known = set(self.classes)
        for name, variables in item.ports:
            if name in self.ports or name in known:
                raise Refused('read', 'port class declared twice: ' + name)
            if 2 * sum(1 for v in variables if v[2]) != len(variables):
                raise Refused('read', 'as many potentials as flows: ' + name)
            self.ports[name] = variables
        for klass in item.classes:
            if klass.name in self.classes or klass.name in self.ports:
                raise Refused('read', 'class declared twice: ' + klass.name)
            for used in [klass.base] * bool(klass.base) + [p.cls for p in klass.parts]:
                if used not in self.classes:
                    raise Refused('read', 'unknown class ' + used)
            self.classes[klass.name] = klass
        for part in item.system.parts:
            if part.cls not in self.classes:
                raise Refused('read', 'unknown class ' + part.cls)
        for klass in item.classes + [item.system]:
            for body in [klass] + [f for p in klass.phenomena for f in p.fragments]:
                for name, port in body.ports:
                    if port not in self.ports:
                        raise Refused('read', 'the class of the port %s is not a port class: %s' % (name, port))
        self.expanded = {}

    def expand(self, name):
        """La classe con tutto ciò che eredita, prima l'ereditato. Un nome due volte nello stesso ambito è un errore."""
        if name not in self.expanded:
            own = self.classes[name] if name else self.item.system
            out = own
            if own.base:
                base = self.expand(own.base)
                lists = ('params', 'ports', 'variables', 'laws', 'requires', 'valid', 'parts', 'connects', 'phenomena')
                out = replace(own, **{k: getattr(base, k) + getattr(own, k) for k in lists})
            self.check_names(out)
            self.expanded[name] = out
        return self.expanded[name]

    def check_names(self, klass):
        """Un nome non può stare due volte nello stesso ambito: nel corpo, o nel corpo e in un frammento. I nomi scritti dopo
        approximates e needs devono esistere, e le approssimazioni non possono formare un ciclo."""
        body = ([p.name for p in klass.params] + [n for n, _ in klass.ports + klass.variables]
                + [p.name for p in klass.parts] + [p.name for p in klass.phenomena])
        repeated = [n for n in body if body.count(n) > 1]
        for phenomenon in klass.phenomena:
            for fragment in phenomenon.fragments:
                inner = [n for n, _ in fragment.ports + fragment.variables]
                repeated += [n for n in inner if n in body or inner.count(n) > 1]
            labels = [f.name for f in phenomenon.fragments]
            repeated += [n for n in labels if labels.count(n) > 1]
            for fragment in phenomenon.fragments:
                unknown = set(fragment.approximates) - set(labels) or set(fragment.needs) - {p.name for p in klass.phenomena}
                if unknown:
                    raise Refused('read', '%s names %s, which does not exist' % (fragment.name, min(unknown)))
                coarser(phenomenon, fragment)
        if repeated:
            raise Refused('read', 'name declared twice: ' + repeated[0])

    def members(self, klass):
        """Porte e variabili di una classe, comprese quelle dei frammenti: {nome: ('port'|'variable', tipo)}."""
        out = {n: ('port', c) for n, c in klass.ports}
        out.update({n: ('variable', u) for n, u in klass.variables})
        for phenomenon in klass.phenomena:
            for fragment in phenomenon.fragments:
                out.update({n: ('port', c) for n, c in fragment.ports})
                out.update({n: ('variable', u) for n, u in fragment.variables})
        return out

    def find(self, klass, path, chosen=None):
        """Che cosa indica un percorso in una classe: ('variable'|'parameter', unità). È un errore se non esiste.

        Due frammenti di un fenomeno possono dichiarare lo stesso nome, anche con unità diverse: chosen(nome) dà quello che vale qui,
        nella forma ('port'|'variable', tipo), o None se non lo sa. Senza, un nome con due significati è un caso non deciso."""
        head, *rest = path.split('.')
        for part in klass.parts:
            if part.name == head and rest:
                return self.find(self.expand(part.cls), '.'.join(rest))
        for param in klass.params:
            if param.name == head and not rest:
                return 'parameter', param.unit
        meanings = self.meanings(klass, head)
        kind, what = chosen(head) if chosen and len(meanings) > 1 else meanings[0] if meanings else (None, None)
        if len(meanings) > 1 and not chosen:
            raise Unknown('a name that two fragments declare in two ways')
        if kind == 'variable' and not rest:
            return 'variable', what
        if kind == 'port' and len(rest) == 1:
            for variable, unit, _ in self.ports[what]:
                if variable == rest[0]:
                    return 'variable', unit
        raise Refused('read', path + ' is not declared')

    def meanings(self, klass, name):
        """I significati diversi di un nome nel corpo di una classe e nei suoi frammenti."""
        bodies = [klass] + [f for p in klass.phenomena for f in p.fragments]
        found = [('port', c) for b in bodies for n, c in b.ports if n == name]
        found += [('variable', u) for b in bodies for n, u in b.variables if n == name]
        return list(dict.fromkeys(found))

    def kind_of(self, path):
        """'variable' o 'parameter'. Un nome con due significati è dichiarato in due frammenti: non è un parametro."""
        try:
            return self.find(self.expand(''), path)[0]
        except Unknown:
            return 'variable'


# ======================================================================================================================
# 5. LE DIMENSIONI DI UN'ESPRESSIONE
# ======================================================================================================================

def dimension_of(node, lookup):
    """La dimensione di un'espressione; ANY per lo zero scritto da solo. lookup(percorso) dà (genere, dimensione)."""
    kind = node[0]
    if kind == 'projection':
        for scalar in [node[1], *node[3:]]:
            if scalar is not None:
                same_dimension(dimension_of(scalar, lookup), PURE, 'a matrix exponential entry')
        return PURE
    if kind == 'num':
        return PURE if node[1] else ANY
    if kind in ('unit', 'qty'):
        return node[2]
    if kind == 'pi':
        return PURE
    if kind == 't':
        return dimension('s')
    if kind in ('path', 'at'):
        what, dims = lookup(node[1])
        if node[2] and what != 'variable':
            raise Refused('dimension', 'a parameter has no derivative: ' + node[1])
        if kind == 'at' and node[3] is not None:
            same_dimension(dimension_of(node[3], lookup), dimension('s'), 'an instant')
        return times(dims, dimension('s'), -node[2])
    if kind == 'neg':
        return dimension_of(node[1], lookup)
    if kind in '+-':
        return same_dimension(dimension_of(node[1], lookup), dimension_of(node[2], lookup), 'a sum')
    if kind in '*/':
        left, right = (dimension_of(x, lookup) or PURE for x in node[1:])
        return times(left, right, 1 if kind == '*' else -1)
    if kind == '^':
        return tuple(d * node[2] for d in dimension_of(node[1], lookup) or PURE)
    if kind == 'sqrt':
        dims = tuple(d / 2 for d in dimension_of(node[1], lookup) or PURE)
        if any(d.denominator > 2 for d in dims):
            raise Refused('dimension', 'the root of a half dimension')
        return dims
    same_dimension(dimension_of(node[-1], lookup), PURE, 'the argument of a function')
    return PURE


def same_dimension(a, b, where):
    """Le due dimensioni devono coincidere; restituisce quella nota."""
    if a is not ANY and b is not ANY and a != b:
        raise Refused('dimension', 'different dimensions in ' + where)
    return b if a is ANY else a


# ======================================================================================================================
# 6. ISTANZE, PARAMETRI, SCELTA DEL MODELLO
# ======================================================================================================================

class Instance:
    """Una copia di una classe, con il suo percorso dalla radice; la radice è il sistema."""

    def __init__(self, library, klass, path, parent, args):
        """Crea anche le istanze interne, e rifiuta gli argomenti che la classe non ha."""
        self.klass, self.path, self.parent, self.args = klass, path, parent, dict(args)
        self.children = {}
        for part in klass.parts:
            inner = library.expand(part.cls)
            for name, _ in part.args:
                if name not in [p.name for p in inner.params]:
                    raise Refused('read', '%s has no parameter %s' % (part.cls, name))
            if len(dict(part.args)) != len(part.args):
                raise Refused('read', 'argument given twice in ' + part.name)
            self.children[part.name] = Instance(library, inner, self.sub(part.name), self, part.args)

    def sub(self, name):
        """Il percorso assoluto di un nome di questa istanza."""
        return self.path + '.' + name if self.path else name

    def walk(self):
        """Questa istanza e tutte quelle interne, prima la più esterna."""
        yield self
        for child in self.children.values():
            yield from child.walk()


class Flat:
    """Il sistema appiattito: istanze, valori dei parametri, modello scelto, equazioni.

    letters dà un valore (Q, in unità coerenti) a ogni parametro del sistema; forced aggiunge scelte a \\mathbf{model}."""

    def __init__(self, item, letters=None, forced=()):
        self.item, self.library, self.letters = item, Library(item), letters or {}
        self.algebra = Algebra()
        self.root = Instance(self.library, self.library.expand(''), '', None, [])
        self.instances = list(self.root.walk())
        if len(self.instances) > 2000:
            raise Unknown('too many instances')
        self.values, self.exact = {}, True
        self.check_classes()
        for klass in item.classes:             # un nome sbagliato in una classe è un errore anche se nessuno la usa
            self.wire(list(Instance(self.library, self.library.expand(klass.name), '', None, []).walk()))
        self.groups = self.wire(self.instances)
        for instance in self.instances:        # un valore scritto con un parametro che manca è un errore anche se nessuna legge lo legge
            for param in instance.klass.params:
                self.parameter(instance, param)
        chosen = dict(item.system.model)
        for path, choice in item.system.model:
            if chosen[path] != choice:
                raise Refused('model', 'two different choices for ' + path)
        self.model = self.choose(chosen | dict(forced))
        self.check_questions()
        self.unknowns, self.equations = [], []
        self.given = {}                # grandezza calcolata da una legge y = f(...) -> f, con i nomi assoluti
        self.write_equations()

    # ------------------------------------------------------------------------------------------------- dimensioni e nomi
    def check_classes(self):
        """Ogni legge, condizione, argomento e valore predefinito deve essere omogeneo in ogni classe dell'item, usata o no, e in ogni
        frammento, attivo o no: è un errore della classe."""
        library = self.library
        for klass in [library.expand(k.name) for k in self.item.classes] + [library.expand('')]:
            bodies = [(klass, None)] + [(f, f) for p in klass.phenomena for f in p.fragments]
            for body, fragment in bodies:
                def here(path, klass=klass, fragment=fragment):
                    """Un nome letto dentro questa classe; se il frammento lo dichiara vale la sua dichiarazione."""
                    own = fragment and dict([(n, ('port', c)) for n, c in fragment.ports] + [(n, ('variable', u)) for n, u in fragment.variables])
                    what, unit = library.find(klass, path, own and path.split('.')[0] in own and own.get)
                    return what, unit_of(unit)[1]
                pairs = [(l, r, 'a law') for l, r in body.laws]
                pairs += [(l, r, 'a condition') for l, _, r in body.requires + body.valid]
                for param in getattr(body, 'params', []):
                    if param.default is not None:
                        pairs.append((param.default, param, 'a default value'))
                for part in getattr(body, 'parts', []):
                    wanted = {p.name: p for p in library.expand(part.cls).params}
                    pairs += [(value, wanted[name], 'the argument ' + name) for name, value in part.args if name in wanted]
                for left, right, where in pairs:
                    want = unit_of(right.unit)[1] if isinstance(right, Param) else dimension_of(right, here)
                    same_dimension(dimension_of(left, here), want, where)

    def here(self, path):
        """(genere, dimensione) di un nome scritto nel sistema: per una grandezza di un componente vale il frammento del modello."""
        instance, (head, *rest) = self.root, path.split('.')
        while rest and head in instance.children:
            instance = instance.children[head]
            head, *rest = rest

        def chosen(name):
            active = [self.model[(instance.path, p.name)] for p in instance.klass.phenomena]
            found = [('port', c) for f in active if f for n, c in f.ports if n == name]
            found += [('variable', u) for f in active if f for n, u in f.variables if n == name]
            if not found:
                raise Refused('read', instance.sub(name) + ' is not in the model')
            return found[0]
        what, unit = self.library.find(instance.klass, '.'.join([head] + rest), chosen)
        return what, unit_of(unit)[1]

    def check_questions(self):
        """Le condizioni iniziali e le domande sono omogenee."""
        here = self.here
        for left, right in self.item.system.initially:
            same_dimension(dimension_of(left, here), dimension_of(right, here), 'an initial condition')
        for node, _ in self.item.asked:
            if self.item.goal == 'find':
                dims = dimension_of(node, here)
                if dims is not ANY and any(d.denominator > 1 for d in dims):
                    raise Refused('dimension', 'a half dimension in the question')
            else:
                same_dimension(dimension_of(node[0], here), dimension_of(node[2], here), 'a claim')

    def total_order(self):
        """La somma, sulle equazioni, dell'ordine di derivazione più alto di ciascuna."""
        symbols = self.algebra.symbols
        return sum(max((symbols[k][2] for monomial in p for k in monomial if symbols[k][0] == 'u'), default=0) for p, _ in self.equations)

    def locate(self, instance, path):
        """('parameter', istanza, Param) oppure ('variable', nome assoluto)."""
        head, *rest = path.split('.')
        while rest and head in instance.children:
            instance = instance.children[head]
            head, *rest = rest
        for param in instance.klass.params:
            if param.name == head and not rest:
                return 'parameter', instance, param
        return 'variable', instance, '.'.join([head] + rest)

    # ---------------------------------------------------------------------------------------------------- parametri
    def parameter(self, instance, param):
        """Il valore di un parametro, come polinomio nelle funzioni note del tempo; None se manca."""
        key = instance.sub(param.name)
        if key not in self.values:
            self.values[key] = 'being computed'
            if instance is self.root:
                value = self.algebra.constant(self.letters[param.name])
            elif param.name in instance.args:
                value = self.known(instance.args[param.name], instance.parent, param.timed)
            elif param.default is not None:
                value = self.known(param.default, instance, param.timed)
            else:
                value = None
            self.values[key] = value
        if self.values[key] == 'being computed':
            raise Refused('read', 'circular definition of ' + key)
        return self.values[key]

    def known(self, node, instance, timed):
        """Il valore di un'espressione di soli parametri e, se timed, di t."""
        value = self.evaluate(node, instance)
        for monomial in value:
            for symbol in monomial:
                if self.algebra.symbols[symbol][0] == 'u':
                    raise Refused('read', 'a parameter cannot depend on a variable')
                if not timed:
                    raise Refused('read', 'a parameter that is not declared (t) cannot depend on t')
        return value

    def evaluate(self, node, instance):
        """Un'espressione come polinomio nelle incognite (con le loro derivate) e nelle funzioni note del tempo."""
        A, kind = self.algebra, node[0]
        if kind == 'num':
            return A.constant(node[1])
        if kind in ('unit', 'qty'):
            return A.constant(node[1])
        if kind == 'pi':
            self.exact = False
            return A.constant(PI)
        if kind == 't':
            return A.symbol(('T',))
        if kind == 'path':
            what, where, rest = self.locate(instance, node[1])
            if what == 'variable':
                return A.symbol(('u', where.sub(rest), node[2]))
            value = self.parameter(where, rest)
            if value is None:
                raise Refused('parameter', 'missing parameter ' + where.sub(rest.name))
            return value
        if kind == 'neg':
            return A.scale(self.evaluate(node[1], instance), Q(-1))
        if kind in '+-':
            left, right = (self.evaluate(x, instance) for x in node[1:])
            return A.add(left, right, Q(1) if kind == '+' else Q(-1))
        if kind == '*':
            return A.multiply(*(self.evaluate(x, instance) for x in node[1:]))
        if kind == '^':
            base = self.evaluate(node[1], instance)
            if node[2] < 0 or A.is_constant(base):
                if not A.is_constant(base):
                    raise Unknown('a negative power of a function')
                number = A.number(base)
                if not number and node[2] < 0:
                    raise Refused('undefined', 'division by zero')
                return A.constant(number ** node[2] if number or node[2] else Q(1))
            out = A.constant(Q(1))
            for _ in range(node[2]):
                out = A.multiply(out, base)
            return out
        if kind == '/':
            above, below = (self.evaluate(x, instance) for x in node[1:])
            if not A.is_constant(below):
                raise Unknown('a divisor that is not constant')
            if not below:
                raise Refused('undefined', 'division by zero')
            return A.scale(above, 1 / A.number(below))
        if kind == 'at':
            raise Refused('read', 'the value at an instant is only for questions')
        inner = self.evaluate(node[-1], instance)
        if A.is_constant(inner):
            number = A.number(inner)
            if kind == 'sqrt':
                if number < 0:
                    raise Refused('undefined', 'root of a negative number')
                value, exact = rational_root(number)
                self.exact &= exact
                return A.constant(value)
            if not number and (kind == 'exp' or node[1] in ('sin', 'cos', 'tan')):
                return A.constant(Q(int(kind == 'exp' or node[1] == 'cos')))
            self.exact = False
            return A.constant(function_of_constant('exp' if kind == 'exp' else node[1], number))
        slope, start = A.linear_in_time(inner)
        if slope is None or kind == 'sqrt' or kind == 'fn' and node[1] not in ('sin', 'cos'):
            raise Unknown('a function that is not a sum of exponentials')
        if kind == 'exp':
            if start:
                self.exact = False
            return A.scale(A.symbol(('E', slope)), function_of_constant('exp', start) if start else Q(1))
        # il segno della pulsazione si toglie: sin(-x) = -sin(x), cos(-x) = cos(x)
        sign = Q(1)
        if slope < 0:
            slope, start, sign = -slope, -start, Q(-1) if node[1] == 'sin' else Q(1)
        wave = {'sin': A.symbol(('S', slope)), 'cos': A.symbol(('C', slope))}
        if start:
            self.exact = False
            s, c = function_of_constant('sin', start), function_of_constant('cos', start)
            if node[1] == 'sin':
                out = A.add(A.scale(wave['sin'], c), A.scale(wave['cos'], s))
            else:
                out = A.add(A.scale(wave['cos'], c), A.scale(wave['sin'], -s))
        else:
            out = wave[node[1]]
        return A.scale(out, sign)

    # ------------------------------------------------------------------------------------------------------ collegamenti
    def wire(self, instances):
        """Tutte le porte di queste istanze, attive o no, unite da tutti i connect: serve a dire se una porta è attaccata."""
        self.port_class, self.own_ports, self.inner = {}, {}, set()
        for instance in instances:
            ports = {n: (c, None) for n, c in instance.klass.ports}
            for phenomenon in instance.klass.phenomena:
                for fragment in phenomenon.fragments:
                    for name, cls in fragment.ports:
                        ports.setdefault(name, (cls, set()))[1].add((phenomenon.name, fragment.name))
            self.own_ports[instance.path] = ports
            for name, (cls, _) in ports.items():
                self.port_class[instance.sub(name)] = cls
        parent = {p: p for p in self.port_class}

        def top(x):
            while parent[x] != x:
                x = parent[x]
            return x
        for instance in instances:
            for names in instance.klass.connects:
                if len(set(names)) < len(names):
                    raise Refused('connection', 'the same port twice in a connect')
                full = []
                for name in names:
                    head, *rest = name.split('.')
                    if not rest and head in self.own_ports[instance.path]:
                        self.inner.add(instance.sub(head))
                    elif not (len(rest) == 1 and head in instance.children
                              and rest[0] in self.own_ports[instance.children[head].path]):
                        raise Refused('connection', name + ' is not a port of this scope')
                    full.append(instance.sub(name))
                if len({self.port_class[p] for p in full}) > 1:
                    raise Refused('connection', 'ports of different classes: ' + ', '.join(names))
                for p in full[1:]:
                    parent[top(p)] = top(full[0])
        groups = collections.defaultdict(list)
        for p in parent:
            groups[top(p)].append(p)
        return {p: groups[top(p)] for p in parent}

    def attached(self, port):
        return any(p != port and p not in self.inner for p in self.groups[port])

    # ---------------------------------------------------------------------------------------------------------- modello
    def holds(self, condition, instance):
        """Vero o falso per i valori dati; una condizione che dipende da t o da un'incognita non si sa decidere."""
        left, relation, right = condition
        gap = self.algebra.add(self.evaluate(left, instance), self.evaluate(right, instance), Q(-1))
        if not self.algebra.is_constant(gap):
            raise Unknown('a condition that depends on time')
        gap = self.algebra.number(gap)
        return {'=': gap == 0, '!=': gap != 0, '<': gap < 0, '<=': gap <= 0, '>': gap > 0, '>=': gap >= 0}[relation]

    def applicable(self, instance, phenomenon, fragment, forced):
        """Le condizioni (a)-(d) della sezione 6."""
        choice = forced.get(instance.sub(phenomenon.name), '')
        if choice != '' and choice != fragment.name:
            return False
        if not all(self.attached(instance.sub(name)) for name, _ in fragment.ports):
            return False
        for node in [side for law in fragment.laws for side in law] + [c[k] for c in fragment.requires for k in (0, 2)]:
            for path in paths_in(node):
                what, where, param = self.locate(instance, path)
                if what == 'parameter' and self.parameter(where, param) is None:
                    return False
        return all([self.holds(c, instance) for c in fragment.requires])

    def usable_fragments(self, forced):
        """I frammenti applicabili di ogni fenomeno di ogni istanza, condizioni (a)-(e) della sezione 6."""
        usable = {}
        for instance in self.instances:
            for phenomenon in instance.klass.phenomena:
                usable[(instance.path, phenomenon.name)] = [f for f in phenomenon.fragments
                                                            if self.applicable(instance, phenomenon, f, forced)]
        names = {instance.sub(p.name): p for instance in self.instances for p in instance.klass.phenomena}
        for path, choice in forced.items():
            if path not in names or choice is not None and choice not in [f.name for f in names[path].fragments]:
                raise Refused('read', 'no such phenomenon or fragment: ' + path)
        for (path, name), fragments in usable.items():
            # il documento non dice che cosa fare se il frammento scelto per un fenomeno facoltativo non è applicabile:
            # chi lo ha scelto lo vuole nel modello, quindi il modello non c'è
            if not fragments and forced.get(path + '.' + name if path else name):
                raise Refused('model', 'the fragment chosen for %s cannot be used' % name)
        changed = True
        while changed:
            changed = False
            for (path, name), fragments in usable.items():
                kept = [f for f in fragments if all(usable.get((path, n)) for n in f.needs)]
                if len(kept) < len(fragments):
                    usable[(path, name)], changed = kept, True
        return usable

    def choose(self, forced):
        """Il modello di riferimento: per ogni fenomeno il frammento applicabile più accurato."""
        usable, out = self.usable_fragments(forced), {}
        for instance in self.instances:
            for phenomenon in instance.klass.phenomena:
                fragments = usable[(instance.path, phenomenon.name)]
                best = [f for f in fragments if not any(f.name in coarser(phenomenon, g) for g in fragments)]
                if len(best) > 1:
                    raise Refused('model', 'the reference model is not unique')
                if not best and not phenomenon.optional:
                    raise Refused('model', 'no applicable fragment for ' + instance.sub(phenomenon.name))
                out[(instance.path, phenomenon.name)] = best[0] if best else None
        return out

    def noise(self):
        """Sotto questa soglia un numero può essere l'errore delle costanti arrotondate (radici, seni, pi greco), non un numero diverso
        da zero: 45 cifre sotto il più grande coefficiente delle equazioni. Zero se tutte le costanti sono razionali."""
        return Q(0) if self.exact else max((abs(c) for row, _ in self.equations for c in row.values()), default=Q(0)) / 10 ** 45

    # -------------------------------------------------------------------------------------------------------- equazioni
    def explicit(self, node, instance):
        """L'espressione con i nomi assoluti delle variabili e i parametri sostituiti dal loro valore."""
        def named(x):
            what, where, rest = self.locate(instance, x[1])
            if what == 'variable':
                return x[:1] + (where.sub(rest),) + x[2:]
            if where is self.root:
                return ('num', self.letters[rest.name])
            if rest.name in where.args:
                return self.explicit(where.args[rest.name], where.parent)
            if rest.default is None:
                raise Refused('parameter', 'missing parameter ' + where.sub(rest.name))
            return self.explicit(rest.default, where)
        return rebuild(node, named)

    def law(self, left, right, instance):
        """L'equazione di una legge, oppure None se è y = f(...) con una f che l'algebra non tratta (quoziente, radice, logaritmo di una
        grandezza): allora y si calcola dalle altre grandezze e va solo controllato che f sia definita a ogni istante."""
        try:
            return self.algebra.add(self.evaluate(left, instance), self.evaluate(right, instance), Q(-1))
        except Unknown:
            for y, value in ((left, right), (right, left)):
                if y[0] == 'path' and not y[2] and self.locate(instance, y[1])[0] == 'variable' and instance.sub(y[1]) not in self.given:
                    self.given[instance.sub(y[1])] = self.explicit(value, instance)
                    return None
            raise

    def check_given(self):
        """Una grandezza calcolata non può comparire altrove: servirebbe a determinare le altre."""
        used = {self.algebra.symbols[k][1] for row, _ in self.equations for m in row for k in m if self.algebra.symbols[k][0] == 'u'}
        used |= {p for node in self.given.values() for p in paths_in(node)}
        used |= {p for pair in self.item.system.initially for side in pair for p in paths_in(side)}
        if used & set(self.given):
            raise Unknown('a nonlinear law that determines other quantities')
        self.unknowns = [name for name in self.unknowns if name not in self.given]

    def write_equations(self):
        """Incognite ed equazioni del modello scelto, con l'etichetta che dice da dove viene ogni equazione."""
        active = {}
        for instance in self.instances:
            klass, path = instance.klass, instance.path
            chosen = [self.model[(path, p.name)] for p in klass.phenomena]
            bodies = [('', klass)] + [('.%s.%s' % (p.name, f.name), f) for p, f in zip(klass.phenomena, chosen) if f]
            ports = list(klass.ports)
            for label, body in bodies:
                if label:
                    ports += body.ports
                for name, _ in body.variables:
                    self.unknowns.append(instance.sub(name))
                for number, (left, right) in enumerate(body.laws, 1):
                    row = self.law(left, right, instance)
                    if row is not None:
                        self.equations.append((row, '%s%s:%d' % (path, label, number)))
                for condition in body.requires:
                    if not self.holds(condition, instance):
                        raise Refused('condition', 'a condition of %s is false' % (path or 'the system'))
                if body.valid:
                    raise Unknown('a validity condition')
            for name, cls in ports:
                active[instance.sub(name)] = self.library.ports[cls]
                self.unknowns += [instance.sub(name) + '.' + v for v, _, _ in self.library.ports[cls]]
        for instance in self.instances:
            self.connect_scope(instance, active)
        self.active = set(self.unknowns)
        self.check_given()

    def connect_scope(self, instance, active):
        """Gli insiemi di connessione di un ambito: potenziali uguali, flussi con somma nulla."""
        side = {child.sub(name): Q(1) for child in instance.children.values() for name in self.own_ports[child.path]}
        parent = {port: port for port in side}

        def top(x):
            while parent[x] != x:
                x = parent[x]
            return x
        for names in instance.klass.connects:
            full = [instance.sub(n) for n in names]
            for name, port in zip(names, full):
                if '.' not in name:
                    side[port] = Q(-1)
                    parent.setdefault(port, port)
            for port in full[1:]:
                parent[top(port)] = top(full[0])
        # gli insiemi sono quelli generati da tutti i connect; le porte che il modello non contiene si tolgono dopo
        groups = collections.defaultdict(list)
        for port in parent:
            if port in active:
                groups[top(port)].append(port)
        A = self.algebra
        for ports in groups.values():
            for name, _, flow in active[ports[0]]:
                if flow:
                    total = {}
                    for port in ports:
                        total = A.add(total, A.symbol(('u', port + '.' + name, 0)), side[port])
                    self.equations.append((total, 'sum:%s:%s:%s' % (instance.path, ports[0], name)))
                else:
                    for port in ports[1:]:
                        gap = A.add(A.symbol(('u', ports[0] + '.' + name, 0)), A.symbol(('u', port + '.' + name, 0)), Q(-1))
                        self.equations.append((gap, 'equal:%s:%s:%s:%s' % (instance.path, ports[0], port, name)))


def function_of_constant(name, x):
    """sin, cos, tan, ln, exp di una frazione, come frazione con CONSTANT_DIGITS cifre."""
    with localcontext() as context:
        context.prec = CONSTANT_DIGITS
        value = to_decimal(x)
        if name == 'exp':
            return Q(value.exp())
        if name == 'ln':
            if value <= 0:
                raise Refused('undefined', 'logarithm of a number that is not positive')
            return Q(value.ln())
        s, c = sin_cos(value, CONSTANT_DIGITS)
        return Q({'sin': s, 'cos': c}[name] if name != 'tan' else s / c)


def coarser(phenomenon, fragment):
    """I nomi dei frammenti che approssimano fragment, direttamente o no."""
    out, frontier = set(), [fragment.name]
    while frontier:
        name = frontier.pop()
        for other in phenomenon.fragments:
            if name in other.approximates and other.name not in out:
                out.add(other.name)
                frontier.append(other.name)
    if fragment.name in out:
        raise Refused('read', 'a cycle of approximations')
    return out


def paths_in(node):
    """I percorsi nominati in un'espressione."""
    if node[0] in ('path', 'at'):
        yield node[1]
        if node[0] == 'at' and node[3] is not None:
            yield from paths_in(node[3])
    elif node[0] not in ('num', 'unit', 'qty', 'pi', 't'):
        for child in node[1:]:
            if isinstance(child, tuple):
                yield from paths_in(child)


# ======================================================================================================================
# 7. POLINOMI E RIDUZIONE DEL SISTEMA
# ======================================================================================================================
#
# Un polinomio è {monomio: coefficiente}, un monomio la tupla ordinata degli indici dei suoi simboli. I simboli sono
#   ('T',)          il tempo;
#   ('E', a)        e^{a t};  ('S', w) sin(w t);  ('C', w) cos(w t);
#   ('u', nome, k)  la k-esima derivata di un'incognita;
#   ('L', nome, k)  un numero arbitrario: la k-esima derivata a t = 0 di una funzione che il sistema lascia libera.
#
# Riduzione. Ogni equazione lineare a coefficienti costanti è una riga sull'anello Q[D], D = d/dt, che è euclideo: si sceglie
# il perno di grado minimo e si riducono le altre righe della sua colonna con la divisione con resto, come nella forma di
# Hermite. Un perno di grado d sull'incognita x dà gli stati x, Dx, ..., D^{d-1}x e la regola per D^d x; una riga che diventa
# 0 = g(t) è un vincolo; una colonna senza perno è una funzione libera. Le operazioni sono invertibili (matrici unimodulari),
# quindi le soluzioni sono esattamente quelle del sistema di partenza.
#
# Le leggi con un prodotto di incognite (il calore di un resistore) si leggono dopo: quando i fattori sono funzioni già note
# degli stati, il prodotto è un termine noto e la legge torna lineare. Si ripete finché cambia qualcosa.

class Algebra:
    """I polinomi a coefficienti razionali nei simboli di un sistema."""

    def __init__(self):
        self.symbols, self.index = [], {}

    def key(self, symbol):
        if symbol not in self.index:
            self.index[symbol] = len(self.symbols)
            self.symbols.append(symbol)
        return self.index[symbol]

    def symbol(self, symbol):
        return {(self.key(symbol),): Q(1)}

    @staticmethod
    def constant(q):
        return {(): Q(q)} if q else {}

    @staticmethod
    def number(p):
        return p.get((), Q(0))

    @staticmethod
    def is_constant(p):
        return all(not monomial for monomial in p)

    @staticmethod
    def add(a, b, factor=Q(1)):
        """a + factor * b"""
        out = dict(a)
        for monomial, c in b.items():
            c = out.get(monomial, 0) + factor * c
            if c:
                out[monomial] = c
            else:
                out.pop(monomial, None)
        return out

    @staticmethod
    def scale(a, factor):
        """Un polinomio per un numero."""
        return {monomial: factor * c for monomial, c in a.items()} if factor else {}

    @staticmethod
    def multiply(a, b):
        """Il prodotto di due polinomi."""
        out = {}
        for m, c in a.items():
            for n, d in b.items():
                key = tuple(sorted(m + n)) if m and n else m or n
                value = out.get(key, 0) + c * d
                if value:
                    out[key] = value
                else:
                    out.pop(key, None)
        return out

    def linear_in_time(self, p):
        """(a, b) se p = a t + b, altrimenti (None, None)."""
        time_only = (self.key(('T',)),)
        if set(p) - {time_only, ()}:
            return None, None
        return p.get(time_only, Q(0)), self.number(p)


def divide(a, b):
    """Quoziente e resto di due polinomi in D (liste di coefficienti, dal grado zero)."""
    a, quotient = list(a), [Q(0)] * max(0, len(a) - len(b) + 1)
    for k in range(len(a) - len(b), -1, -1):
        quotient[k] = a[k + len(b) - 1] / b[-1]
        for j, c in enumerate(b):
            a[k + j] -= quotient[k] * c
    while a and not a[-1]:
        a.pop()
    return quotient, a


class Reduction:
    """Il sistema ridotto: perni, vincoli, funzioni libere, e gli atomi scritti negli stati."""

    def __init__(self, flat):
        self.flat, self.algebra = flat, flat.algebra
        self.pivots = {}               # incognita -> (grado, riga {incognita: coefficienti in D}, termine noto)
        self.rules = {}                # incognita già nota -> (grado d, D^d dell'incognita negli stati e nelle funzioni note)
        self.functions = {}            # incognite libere -> polinomio in T con coefficienti arbitrari
        self.constraints = []          # polinomi nelle funzioni note che devono essere nulli a ogni istante
        self.free_order = flat.total_order() + 4
        self.atoms = {}
        self.trace = []                # i perni scelti, nell'ordine: ((incognita, forma), coefficienti non nulli)
        self.run([row for row, _ in flat.equations])

    # --------------------------------------------------------------------------------------------------- derivata e atomi
    def rate(self, key):
        """La derivata di un simbolo."""
        symbol = self.algebra.symbols[key]
        if symbol[0] == 'T':
            return {(): Q(1)}
        if symbol[0] == 'E':
            return {(key,): symbol[1]}
        if symbol[0] == 'S':
            return self.algebra.scale(self.algebra.symbol(('C', symbol[1])), symbol[1])
        if symbol[0] == 'C':
            return self.algebra.scale(self.algebra.symbol(('S', symbol[1])), -symbol[1])
        if symbol[0] == 'L':
            return {}
        return self.atom(symbol[1], symbol[2] + 1)

    def derive(self, p):
        """La derivata di un polinomio rispetto al tempo, con la regola del prodotto."""
        out = {}
        for monomial, c in p.items():
            for i, key in enumerate(monomial):
                rest = monomial[:i] + monomial[i + 1:]
                out = self.algebra.add(out, self.algebra.multiply({rest: c}, self.rate(key)))
        return out

    def atom(self, name, k):
        """La k-esima derivata di un'incognita, scritta negli stati, nelle funzioni libere e nelle funzioni note."""
        if (name, k) not in self.atoms:
            degree = self.rules[name][0] if name in self.rules else self.pivots[name][0] if name in self.pivots else None
            if degree is None or k < degree:
                out = self.algebra.symbol(('u', name, k))
            elif k > degree:
                out = self.derive(self.atom(name, k - 1))
            elif name in self.rules:
                out = self.rules[name][1]
            else:
                degree, row, known = self.pivots[name]
                out = known
                for other, coefficients in row.items():
                    for power, c in enumerate(coefficients):
                        if c and (other != name or power < degree):
                            out = self.algebra.add(out, self.atom(other, power), -c)
                out = self.algebra.scale(out, 1 / row[name][degree])
            self.atoms[(name, k)] = out
        return self.atoms[(name, k)]

    def settle(self, p, everything=False):
        """Sostituisce in p le incognite già note (tutte, se everything) con la loro espressione."""
        out = {}
        for monomial, c in p.items():
            term = {(): c}
            for key in monomial:
                symbol = self.algebra.symbols[key]
                if symbol[0] == 'u' and (everything or symbol[1] in self.rules):
                    term = self.algebra.multiply(term, self.atom(symbol[1], symbol[2]))
                else:
                    term = self.algebra.multiply(term, {(key,): Q(1)})
            out = self.algebra.add(out, term)
        return out

    # ------------------------------------------------------------------------------------------------------- eliminazione
    def split(self, p):
        """p = 0 come (riga, termine noto), oppure None se contiene un prodotto di cose non ancora note."""
        row, known = {}, {}
        for monomial, c in p.items():
            open_keys = [k for k in monomial if self.algebra.symbols[k][0] == 'u' and self.algebra.symbols[k][1] not in self.rules]
            if not open_keys:
                known[monomial] = -c
            elif len(monomial) == 1:
                _, name, k = self.algebra.symbols[monomial[0]]
                coefficients = row.setdefault(name, [])
                coefficients.extend([Q(0)] * (k + 1 - len(coefficients)))
                coefficients[k] += c
            else:
                return None
        return row, known

    def eliminate(self, rows):
        """Forma a scala su Q[D]. Restituisce i perni, nell'ordine, e i vincoli 0 = g."""
        active = {i: [row, known] for i, (row, known) in enumerate(rows)}
        users = collections.defaultdict(set)
        for i, (row, _) in active.items():
            for name in row:
                users[name].add(i)
        found = []
        while True:
            best = None
            for i, (row, _) in active.items():
                for name, coefficients in row.items():
                    cost = (len(coefficients), (len(row) - 1) * (len(users[name]) - 1))
                    if best is None or cost < best[0]:
                        best = (cost, i, name)
                if best and best[0] == (1, 0):
                    break
            if best is None:
                break
            _, i, name = best
            row, known = active[i]
            pivot, done = row[name], True
            self.trace.append(((name, tuple(map(bool, pivot))), [c for c in pivot if c]))
            for j in list(users[name]):
                if j == i:
                    continue
                quotient, rest = divide(active[j][0][name], pivot)
                self.subtract(active, users, j, quotient, i)
                done = done and not rest
            if done:
                found.append((name, (len(pivot) - 1, row, known)))
                del active[i]
                for other in row:
                    users[other].discard(i)
        return found, [known for row, known in active.values() if known]

    def subtract(self, active, users, j, quotient, i):
        """Riga j meno quotient(D) per riga i."""
        target, source = active[j][0], active[i][0]
        for name, coefficients in source.items():
            out = target.get(name, [])
            out = out + [Q(0)] * (len(coefficients) + len(quotient) - 1 - len(out))
            for a, x in enumerate(quotient):
                if x:
                    for b, y in enumerate(coefficients):
                        out[a + b] -= x * y
            while out and not out[-1]:
                out.pop()
            if out:
                target[name] = out
                users[name].add(j)
            else:
                target.pop(name, None)
                users[name].discard(j)
        known, power = active[i][1], active[j][1]
        for x in quotient:
            power = self.algebra.add(power, known, -x) if x else power
            known = self.derive(known)
        active[j][1] = power

    def run(self, pending):
        """Elimina, sostituisce ciò che è diventato noto nei prodotti di incognite, e ricomincia finché tutto è noto o arbitrario."""
        while True:
            rows, hard, rest = [], [], []
            for p in pending:
                p = self.settle(p)
                if not p:
                    continue
                parts = self.split(p)
                if parts is None:
                    hard.append(p)
                elif parts[0]:
                    rows.append(parts)
                else:
                    self.constraints.append(parts[1])
                    continue
                rest.append(p)
            found, broken = self.eliminate(rows)
            if not self.flat.exact and any(abs(c) <= self.flat.noise() for _, coefficients in self.trace for c in coefficients):
                raise Unknown('a coefficient that may be only a rounding error')
            self.pivots, self.atoms = dict(found), {}
            for name, (degree, _, _) in reversed(found):
                self.atom(name, degree)
            free = [n for n in self.flat.unknowns if n not in self.pivots and n not in self.rules]
            fresh = self.closed(found)
            if not free and not hard:
                fresh = [name for name, _ in found]
                self.constraints += broken
            # restano funzioni libere: quelle da cui dipende un prodotto per prime, poi le altre, diventano polinomi in t
            # con coefficienti arbitrari, e si ricomincia
            inside = self.influences({self.algebra.symbols[k][1] for p in hard for m in p if len(m) > 1 for k in m
                                      if self.algebra.symbols[k][0] == 'u'})
            for name in fresh:
                self.rules[name] = self.pivots[name][0], self.atoms[(name, self.pivots[name][0])]
            self.pivots, self.atoms = {}, {}
            if not free and not hard:
                return
            pending = rest
            if hard and fresh:
                continue
            chosen = [n for n in free if n in inside] or free
            if not chosen:
                raise Unknown('the products of unknowns do not become known')
            for name in chosen:
                self.functions[name] = self.arbitrary(name)
                self.rules[name] = 0, self.functions[name]

    def influences(self, names):
        """Le incognite da cui queste dipendono, direttamente o attraverso gli stati."""
        seen, frontier = set(), list(names)
        while frontier:
            name = frontier.pop()
            if name not in seen and name not in self.rules:
                seen.add(name)
                if name in self.pivots:
                    frontier += [self.algebra.symbols[k][1] for m in self.atoms[(name, self.pivots[name][0])] for k in m
                                 if self.algebra.symbols[k][0] == 'u']
        return seen

    def closed(self, found):
        """Le incognite con perno che sono ormai funzioni note: né loro né i loro stati dipendono da una funzione libera.
        Si guarda l'espressione risolta, perché la dipendenza può cancellarsi (la distanza tra due punti che si muovono insieme)."""
        def symbols(name):
            return {self.algebra.symbols[k][1] for m in self.atoms[(name, self.pivots[name][0])] for k in m
                    if self.algebra.symbols[k][0] == 'u'}
        table = {name: symbols(name) for name, _ in found}
        states = {name for name, (degree, _, _) in found if degree}
        while True:
            kept = {name for name in states if all(n in states or n in self.rules for n in table[name])}
            if kept == states:
                break
            states = kept
        return [name for name, _ in found if name in states or not self.pivots[name][0]
                and all(n in states or n in self.rules for n in table[name])]

    def arbitrary(self, name):
        """Una funzione libera: un polinomio in t con un coefficiente arbitrario (simbolo L) per ogni grado.

        Il grado deve superare l'ordine di ogni derivata che il problema chiede a una funzione libera f. Eliminate le altre incognite,
        una grandezza q soddisfa d(D) q = N(D) f, dove d e N sono minori della matrice degli operatori: il loro grado è al più la
        somma, sulle equazioni, dell'ordine più alto di ciascuna (total_order). Una condizione iniziale o una domanda può derivare
        ancora due volte; altri due gradi restano così senza condizioni. Con un grado più basso N(D) f sarebbe nullo per ogni
        polinomio e q sembrerebbe determinata: è successo con la derivata quarta di f e un polinomio di secondo grado."""
        out, factorial = {}, 1
        for k in range(self.free_order + 1):
            factorial *= max(1, k)
            term = {(): Q(1, factorial)}
            for _ in range(k):
                term = self.algebra.multiply(term, self.algebra.symbol(('T',)))
            out = self.algebra.add(out, self.algebra.multiply(term, self.algebra.symbol(('L', name, k))))
        return out

    def states(self):
        """I simboli di cui serve il valore iniziale."""
        out = [self.algebra.key(('u', name, k)) for name, (degree, _) in self.rules.items() for k in range(degree)]
        return out + [self.algebra.key(('L', name, k)) for name in self.functions for k in range(self.free_order + 1)]

    def at_zero(self, p):
        """p a t = 0, come polinomio nei soli valori iniziali."""
        out = {}
        for monomial, c in p.items():
            left = []
            for key in monomial:
                kind = self.algebra.symbols[key][0]
                if kind in 'TS':
                    c = Q(0)
                elif kind in 'uL':
                    left.append(key)
            if c:
                out = self.algebra.add(out, {tuple(left): c})
        return out


class Start:
    """I valori iniziali: quelli fissati dalle condizioni, e quelli che restano arbitrari."""

    def __init__(self, reduction, conditions):
        """Risolve le condizioni iniziali, una lineare alla volta, e sostituisce ogni valore trovato nelle altre."""
        A = self.algebra = reduction.algebra
        self.fixed = {}                # simbolo -> polinomio nei simboli liberi
        waiting = [reduction.at_zero(reduction.settle(p, True)) for p in conditions]
        moved = True
        while moved:
            moved, rest = False, []
            for p in waiting:
                p = self.replace(p)
                if A.is_constant(p):
                    if p:
                        raise Refused('initial', 'the initial conditions contradict the model or each other')
                    moved = True
                elif all(len(m) <= 1 for m in p):
                    key = max(m[0] for m in p if m)
                    value = A.scale(A.add(p, {(key,): p[(key,)]}, Q(-1)), -1 / p[(key,)])
                    self.fixed = {k: self.replace(v, {key: value}) for k, v in self.fixed.items()}
                    self.fixed[key] = value
                    moved = True
                else:
                    rest.append(p)
            waiting = rest
        if waiting:
            raise Unknown('initial conditions that are not linear')
        self.free = [k for k in reduction.states() if k not in self.fixed]

    def replace(self, p, values=None):
        """Il polinomio p con i valori già trovati al posto dei simboli."""
        values = self.fixed if values is None else values
        out = {}
        for monomial, c in p.items():
            term = {(): c}
            for key in monomial:
                term = self.algebra.multiply(term, values.get(key) if key in values else {(key,): Q(1)})
            out = self.algebra.add(out, term)
        return out

    def sample(self, rng):
        """Un valore per ogni simbolo: a caso quelli liberi."""
        chosen = {k: Q(rng.randint(-60, 60), rng.choice((7, 11, 13))) for k in self.free}
        out = dict(chosen)
        for key, p in self.fixed.items():
            out[key] = sum((c * (chosen[m[0]] if m else 1) for m, c in p.items()), Q(0))
        return out


# ======================================================================================================================
# 8. IL MOTO: VALORI A UN ISTANTE E LIMITI
# ======================================================================================================================
#
# I monomi negli stati e nelle funzioni note che servono alle domande formano, con le loro derivate, un insieme finito: il
# sistema ridotto è triangolare e lineare a ogni livello. Se m è il vettore di quei monomi, m' = A m con A razionale costante e
# m(0) razionale: tutto il resto è l'esponenziale di A.
#
# Un istante. m(T) si calcola a passi con la serie di Taylor. Con y = S^{-1} m (S diagonale, per bilanciare le unità) e
# a = ||S^{-1} A S|| h, il resto dopo N termini è al più ||y|| a^{N+1}/(N+1)! e^a, e un errore cresce al più di e^{||.|| T}: da qui
# si scelgono N e la precisione, in modo che l'errore finale sia sotto 10^-45 volte la grandezza dei termini.
#
# L'infinito. y(t) = c m(t) soddisfa un'equazione p(D) y = 0 di grado minimo, che si trova dalle derivate a t = 0 (esatte) con
# l'algoritmo di Berlekamp-Massey. Il limite esiste se e solo se p(s) = q(s) o s q(s) con tutte le radici di q a parte reale
# negativa (Routh-Hurwitz, esatto): nel primo caso è 0, nel secondo (q(D) y)(0)/q(0), perché q(D) y è costante.

PRIME = 2 ** 127 - 1            # per i conti in cui conta solo se un numero è zero
WORK = 4 * 10 ** 6             # prodotti di Decimal ammessi per portare una soluzione a un istante


class Motion:
    """Una soluzione: i valori iniziali sono tutti fissati."""

    def __init__(self, reduction, start, polynomials):
        """Il sistema lineare y' = A y più piccolo che contiene i monomi dei polinomi dati e tutte le loro derivate."""
        self.reduction, self.algebra, self.start = reduction, reduction.algebra, start
        self.rates, self.place, self.monomials, self.rows, self.flows = {}, {}, [], [], {}
        self.forms = [self.bind(p) for p in polynomials]
        waiting = []
        for form in self.forms:
            for monomial in form:
                self.enter(monomial, waiting)
        while waiting:
            monomial = waiting.pop()
            row = {}
            for i, key in enumerate(monomial):
                rest = monomial[:i] + monomial[i + 1:]
                row = self.algebra.add(row, self.algebra.multiply({rest: Q(1)}, self.speed(key)))
            for other in row:
                self.enter(other, waiting)
            self.rows[self.place[monomial]] = {self.place[m]: c for m, c in row.items()}
        self.begin = [self.initial(m) for m in self.monomials]
        self.balance()

    def enter(self, monomial, waiting):
        """Un posto nel sistema per un monomio nuovo."""
        if monomial not in self.place:
            if len(self.monomials) >= 700:
                raise Unknown('too many products of states')
            self.place[monomial] = len(self.monomials)
            self.monomials.append(monomial)
            self.rows.append({})
            waiting.append(monomial)

    def bind(self, p):
        """Sostituisce i numeri arbitrari con il valore scelto."""
        out = {}
        for monomial, c in p.items():
            rest = []
            for key in monomial:
                if self.algebra.symbols[key][0] == 'L':
                    c = c * self.start[key]
                else:
                    rest.append(key)
            if c:
                out = self.algebra.add(out, {tuple(rest): c})
        return out

    def speed(self, key):
        """La derivata di un simbolo, calcolata una volta sola."""
        if key not in self.rates:
            self.rates[key] = self.bind(self.reduction.rate(key))
        return self.rates[key]

    def initial(self, monomial):
        """Il valore di un monomio a t = 0."""
        out = Q(1)
        for key in monomial:
            kind = self.algebra.symbols[key][0]
            out *= Q(0) if kind in 'TS' else Q(1) if kind in 'EC' else self.start[key]
        return out

    def balance(self):
        """Una scala, potenza di 2, per ogni monomio: riduce la norma della matrice."""
        n = len(self.rows)
        entries = [(i, j, abs(float(c))) for i, row in enumerate(self.rows) for j, c in row.items() if i != j]
        by_row, by_column = [[] for _ in range(n)], [[] for _ in range(n)]
        for i, j, c in entries:
            by_row[i].append((j, c))
            by_column[j].append((i, c))
        scale = [1.0] * n
        for _ in range(12):
            for i in range(n):
                r = sum(c * scale[j] for j, c in by_row[i]) / scale[i]
                c = sum(c / scale[j] for j, c in by_column[i]) * scale[i]
                if r and c:
                    scale[i] *= (r / c) ** 0.5
        self.scale = []
        for i in range(n):
            exponent = 0
            while 2.0 ** (exponent + 1) <= scale[i]:
                exponent += 1
            while 2.0 ** exponent > scale[i]:
                exponent -= 1
            self.scale.append(Q(2) ** exponent)
        self.norm = max([sum(abs(c) * self.scale[j] for j, c in row.items()) / self.scale[i]
                         for i, row in enumerate(self.rows)] + [Q(0)])

    def flow(self, when):
        """I monomi all'istante when, divisi per la loro scala, e la maggiorazione dell'errore."""
        if when not in self.flows:
            size = float(self.norm * when)
            if size > 400:
                self.flows[when] = self.far_flow(when)
                return self.flows[when]
            steps = max(1, int(size / 8) + 1)
            digits = 60 + int(size * 0.44) + 12
            with localcontext() as context:
                context.prec = digits + 10
                width = to_decimal(self.norm * when / steps)
                goal, terms, tail = Decimal(10) ** -digits, 1, width
                while tail * width.exp() > goal:
                    terms += 1
                    tail *= width / terms
                h = to_decimal(when / steps)
                if terms * steps * sum(map(len, self.rows)) > WORK:
                    raise Unknown('too much work to reach the instant')
                rows = [[(j, h * to_decimal(c * self.scale[j] / self.scale[i])) for j, c in row.items()]
                        for i, row in enumerate(self.rows)]
                y = [to_decimal(v / s) for v, s in zip(self.begin, self.scale)]
                largest = max([abs(v) for v in y] + [Decimal(0)])
                for _ in range(steps):
                    term, total = y, list(y)
                    for k in range(1, terms + 1):
                        term = [sum((c * term[j] for j, c in row), Decimal(0)) / k for row in rows]
                        total = [a + b for a, b in zip(total, term)]
                    y = total
                    largest = max([largest] + [abs(v) for v in y])
                error = largest * goal * 100 * steps * Decimal(size).exp()
            self.flows[when] = y, error
        return self.flows[when]

    def far_flow(self, when):
        """Come flow, per istanti lontani: exp(B T) = (exp(B T / 2^k))^(2^k). Se E ha errore d, il suo quadrato ha errore al più
        2 ||E|| d + d^2 più l'arrotondamento: con le norme vere delle matrici la maggiorazione resta piccola se il sistema è stabile."""
        n = len(self.rows)
        if n > 45:
            raise Unknown('the instant is too far for the fastest mode')
        halvings = 0
        while self.norm * when > 2 ** halvings:
            halvings += 1
        for digits in (120, 400, 1500):
            with localcontext() as context:
                context.prec = digits
                epsilon = Decimal(10) ** (4 - digits) * n
                h = to_decimal(when / 2 ** halvings)
                step = [[Decimal(0)] * n for _ in range(n)]
                for i, row in enumerate(self.rows):
                    for j, c in row.items():
                        step[i][j] = h * to_decimal(c * self.scale[j] / self.scale[i])
                power = [[Decimal(int(i == j)) for j in range(n)] for i in range(n)]
                whole, k, tail = [list(row) for row in power], 0, Decimal(1)
                while tail > epsilon:
                    k += 1
                    tail /= k
                    power = [[sum((step[i][m] * power[m][j] for m in range(n) if step[i][m]), Decimal(0)) / k for j in range(n)]
                             for i in range(n)]
                    whole = [[a + b for a, b in zip(x, y)] for x, y in zip(whole, power)]
                error = 3 * tail + 10 * epsilon
                for _ in range(halvings):
                    norm = max(sum(abs(x) for x in row) for row in whole)
                    columns = list(zip(*whole))
                    whole = [[sum((a * b for a, b in zip(row, column) if a and b), Decimal(0)) for column in columns] for row in whole]
                    error = 2 * norm * error + error * error + epsilon * norm * norm
                start = [to_decimal(v / s) for v, s in zip(self.begin, self.scale)]
                largest = max([abs(v) for v in start] + [Decimal(0)])
                if error < Decimal(10) ** -60:
                    return [sum((a * b for a, b in zip(row, start)), Decimal(0)) for row in whole], error * largest
        raise Unknown('the instant is too far for the fastest mode')

    def value(self, which, when):
        """Il valore di un polinomio chiesto all'inizio: (valore, grandezza dei termini).

        L'istante può essere arrotondato (un multiplo di pi greco): la grandezza tiene conto della velocità, altrimenti uno zero
        che si trova proprio lì sembrerebbe un valore diverso da zero."""
        form = self.forms[which]
        if when == 0:
            exact = sum((c * self.begin[self.place[m]] for m, c in form.items()), Q(0))
            size = max([abs(c * self.begin[self.place[m]]) for m, c in form.items()] + [Q(0)])
            return to_decimal(exact), to_decimal(size)
        y, error = self.flow(when)
        total, size = Decimal(0), Decimal(0)
        for monomial, c in form.items():
            i = self.place[monomial]
            factor = to_decimal(c * self.scale[i])
            total += factor * y[i]
            speed = sum((abs(to_decimal(r * self.scale[j] / self.scale[i]) * y[j]) for j, r in self.rows[i].items()), Decimal(0))
            size = max(size, abs(factor * y[i]), abs(factor) * error * Decimal(10) ** 40,
                       abs(factor) * speed * to_decimal(when) * Decimal('1e-20'))
        return total, size

    def reach(self, which):
        """Gli indici dei monomi da cui dipende una funzione, direttamente o attraverso le derivate."""
        reached, frontier = set(), [self.place[m] for m in self.forms[which]]
        while frontier:
            i = frontier.pop()
            if i not in reached:
                reached.add(i)
                frontier += list(self.rows[i])
        return reached

    def taylor(self, which, count, prime=None):
        """Le prime count derivate a t = 0: esatte, oppure modulo prime."""
        def to(q):
            return q if prime is None else q.numerator * pow(q.denominator, -1, prime) % prime
        reached = self.reach(which)
        weights = [(self.place[m], to(c)) for m, c in self.forms[which].items()]
        rows = {i: [(j, to(c)) for j, c in self.rows[i].items()] for i in reached}
        m, out = {i: to(self.begin[i]) for i in reached}, []
        for _ in range(count):
            value = sum((c * m[i] for i, c in weights), 0 * PRIME)
            out.append(value if prime is None else value % prime)
            m = {i: sum((c * m[j] for j, c in row), 0 * PRIME) for i, row in rows.items()}
            if prime is not None:
                m = {i: v % prime for i, v in m.items()}
        return out

    def vanishes(self, which):
        """La funzione è nulla a ogni istante? Sì se sono nulle le prime n derivate a t = 0, con n i monomi da cui dipende
        (Cayley-Hamilton). Il conto si fa modulo PRIME: un numero diverso da zero ma multiplo di PRIME ha probabilità 2^-127."""
        return not any(self.taylor(which, len(self.reach(which)) + 1, PRIME))

    def limit(self, which):
        """Il limite per t che tende all'infinito, esatto; None se non esiste."""
        residues = self.taylor(which, 2 * len(self.reach(which)) + 2, PRIME)
        if not any(residues):
            return Q(0)
        # il grado del polinomio minimo, trovato modulo PRIME, dice quante derivate esatte bastano
        sequence = self.taylor(which, 2 * len(minimal_polynomial(residues, PRIME)))
        p = minimal_polynomial(sequence)
        if p[0]:
            return Q(0) if hurwitz(p) else None
        q = p[1:]
        if not q[0] or not hurwitz(q):
            return None
        return sum((c * y for c, y in zip(q, sequence)), Q(0)) / q[0]


def minimal_polynomial(sequence, prime=None):
    """Berlekamp-Massey: i coefficienti p_0, ..., p_n (p_n = 1) della ricorrenza più corta della successione, su Q o modulo prime."""
    one = Q(1) if prime is None else 1
    current, previous, length, shift, last = [one], [one], 0, 1, one
    for i, value in enumerate(sequence):
        gap = value + sum(current[k] * sequence[i - k] for k in range(1, min(length, len(current) - 1) + 1))
        if prime is not None:
            gap %= prime
        if not gap:
            shift += 1
            continue
        saved = current
        factor = gap / last if prime is None else gap * pow(last, -1, prime) % prime
        current = current + [0 * one] * (len(previous) + shift - len(current))
        for k, c in enumerate(previous):
            current[k + shift] -= factor * c
            if prime is not None:
                current[k + shift] %= prime
        if 2 * length <= i:
            length, previous, last, shift = i + 1 - length, saved, gap, 1
        else:
            shift += 1
    current += [0 * one] * (length + 1 - len(current))
    return list(reversed(current[:length + 1]))


def hurwitz(p):
    """Tutte le radici di p (coefficienti dal grado zero) hanno parte reale negativa? Tabella di Routh, esatta."""
    p = [c / p[-1] for c in reversed(p)]
    if any(c <= 0 for c in p):
        return False
    above, below = p[0::2], p[1::2]
    while below:
        if below[0] <= 0:
            return False
        ratio = above[0] / below[0]
        fresh = [a - ratio * b for a, b in zip(above[1:], below[1:] + [Q(0)] * len(above))]
        while fresh and not fresh[-1]:
            fresh.pop()
        above, below = below, fresh
        if not below and len(above) > 1:
            return False
    return True


# ======================================================================================================================
# 9. LA RISPOSTA DELL'ORACOLO
# ======================================================================================================================

DIGITS = 60                    # cifre dei conti finali


class Solved:
    """Un sistema con un valore numerico per ogni lettera: ridotto, con i valori iniziali, pronto per le domande."""

    def __init__(self, item, letters=None, forced=(), order=None):
        """order: se non è None, le condizioni iniziali si provano in quell'ordine e quelle che contraddicono il modello
        o le precedenti si lasciano cadere, come può fare un modello più semplice."""
        self.item = item
        self.flat = Flat(item, letters, forced)
        self.root = self.flat.root
        self.reduction = Reduction(self.flat)
        conditions = [self.flat.algebra.add(self.evaluate(left), self.evaluate(right), Q(-1)) for left, right in item.system.initially]
        if order is not None:
            kept = []
            for p in [conditions[i] for i in order]:
                try:
                    Start(self.reduction, kept + [p])
                    kept.append(p)
                except Refused:
                    pass
            conditions = kept
        self.start = Start(self.reduction, conditions)
        rng = random.Random(20261223)
        samples = 3 if self.start.free else 1
        self.starts = [self.start.sample(rng) for _ in range(samples)]
        self.motions = None

    def evaluate(self, node):
        """Un'espressione della domanda come polinomio nei simboli; le sue grandezze devono essere nel modello scelto."""
        p = self.flat.evaluate(node, self.root)
        for monomial in p:
            for key in monomial:
                symbol = self.flat.algebra.symbols[key]
                if symbol[0] == 'u' and symbol[1] not in self.flat.active:
                    raise Refused('read', symbol[1] + ' is not in the model')
        return p

    def leaves(self, node):
        """Le grandezze che servono a una domanda: (percorso, ordine) -> polinomio negli stati."""
        kind = node[0]
        if kind in ('path', 'at'):
            yield (node[1], node[2]), self.reduction.settle(self.evaluate(('path', node[1], node[2])), True)
        elif kind not in ('num', 'unit', 'qty', 'pi', 't'):
            for child in node[1:]:
                if isinstance(child, tuple):
                    yield from self.leaves(child)

    def computed(self, node):
        """La domanda in cui ogni grandezza calcolata da una legge y = f(...) è sostituita da f, allo stesso istante."""
        given = self.flat.given
        if not given or not any(p in given for p in paths_in(node)):
            return node
        if node[0] in ('path', 'at') and node[1] in given:
            if node[2] or node[0] == 'at' and node[3] is None:
                raise Unknown('a derivative or a limit of a computed quantity')
            if node[0] == 'path':
                return given[node[1]]

            def then(x):
                """La stessa espressione all'istante scritto nella domanda."""
                if x[0] in ('path', 't'):
                    return ('at',) + x[1:] + (node[3],) if x[0] == 'path' else node[3]
                return x if x[0] in ('num', 'unit', 'qty', 'pi') else tuple(then(y) if isinstance(y, tuple) else y for y in x)
            return then(given[node[1]])
        return tuple(self.computed(x) if isinstance(x, tuple) and i and node[0] not in ('unit', 'qty') else x for i, x in enumerate(node))

    def same_in_all(self, node):
        """Le grandezze dell'espressione hanno gli stessi valori in tutte le soluzioni provate, cioè non dipendono da ciò che è libero?"""
        for leaf in {(x[1], x[2]) for x in subnodes(node) if x[0] in ('path', 'at')}:
            for now in self.instants()[:3]:
                (first, size), *others = [motion.value(self.names[leaf], now) for motion in self.motions]
                if not all(close(value, first, max(size, other)) for value, other in others):
                    return False
        return True

    def check_domains(self, nodes):
        """Ogni espressione deve avere un valore a ogni istante: vale per le leggi y = f(...), perché la soluzione è fatta di funzioni su
        tutta la semiretta, e per le domande che dipendono da t.

        Si prova a molti istanti. Un divisore, l'argomento di un logaritmo o di una radice, il coseno sotto una tangente devono avere
        sempre lo stesso segno: se cambia tra due istanti, in mezzo si annulla."""
        nodes = [node for node in nodes if any(True for _ in delicate(node))]
        if not nodes:
            return
        unit = self.instants()[1] / 9
        grid = [unit * k * Q(5, 2) for k in range(81)] + self.instants()[2:]
        for motion in self.motions:
            for node in nodes:
                try:
                    signs = collections.defaultdict(set)
                    for now in sorted(grid):
                        self.measure(node, motion, now)
                        for i, part in enumerate(delicate(node)):
                            value, size = self.measure(part, motion, now)
                            signs[i].add(0 if abs(value) <= size * Decimal('1e-28') else 1 if value > 0 else -1)
                    if any(s >= {1, -1} for s in signs.values()):
                        raise Refused('undefined', 'a law without a value at some instant')
                    if any(0 in s for s in signs.values()):
                        raise Unknown('a law that is not smooth at an instant')
                except Refused:
                    if not self.same_in_all(node):
                        raise Unknown('a law that only some solutions satisfy')
                    raise

    def prepare(self, nodes):
        """Costruisce i moti con tutte le grandezze delle domande e controlla i vincoli."""
        table = {}
        for node in nodes + list(self.flat.given.values()):
            table.update(self.leaves(node))
        self.names = {leaf: i for i, leaf in enumerate(table)}
        constraints = self.reduction.constraints
        self.motions = [Motion(self.reduction, start, list(table.values()) + constraints) for start in self.starts]
        for motion in self.motions:
            for i in range(len(constraints)):
                if not motion.vanishes(len(table) + i):
                    if self.start.free and any(self.depends(c) for c in constraints):
                        raise Unknown('a condition that only some solutions satisfy')
                    if not self.flat.exact and not self.certain(motion, len(table) + i):
                        raise Unknown('a contradiction among rounded constants')
                    raise Refused('contradiction', 'the equations contradict each other')
        self.check_domains(list(self.flat.given.values()))

    def certain(self, motion, which):
        """Una grandezza è diversa da zero oltre ogni errore delle costanti arrotondate (seno di un numero, pi greco)?"""
        values = [motion.value(which, now) for now in self.instants()[:3]]
        return any(abs(value) > max(Decimal('1e-15') * size, to_decimal(self.flat.noise())) for value, size in values)

    def depends(self, p):
        """Un vincolo tocca valori iniziali arbitrari?"""
        return any(self.reduction.algebra.symbols[k][0] in 'uL' for m in p for k in m)

    def instants(self):
        """Istanti a cui le diverse esponenziali si distinguono: zero e alcuni dell'ordine del tempo caratteristico."""
        norm = max(motion.norm for motion in self.motions)
        unit = Q(1) if not norm else 1 / norm
        rounded = Q(1)
        while rounded > unit:
            rounded /= 10
        while rounded * 10 <= unit:
            rounded *= 10
        return [Q(0), rounded * Q(9, 10), rounded * Q(33, 7), rounded * Q(191, 11), rounded * 61]

    def instant_of(self, node, now):
        """L'istante scritto in una domanda, con t = now."""
        p, total = self.flat.evaluate(node, self.root), Q(0)
        for monomial, c in p.items():
            for key in monomial:
                if self.flat.algebra.symbols[key] != ('T',):
                    raise Unknown('an instant that is not a number')
                c *= now
            total += c
        if total < 0:
            raise Refused('undefined', 'an instant before zero')
        return total

    def measure(self, node, motion, now, factor=Q(1)):
        """Il valore di una domanda in una soluzione a t = now: (valore, grandezza dei termini). factor accorcia ogni istante."""
        kind = node[0]
        if kind == 'at':
            which = self.names[(node[1], node[2])]
            if node[3] is None:
                limit = motion.limit(which)
                if limit is None:
                    raise Refused('limit', node[1] + ' has no limit')
                return to_decimal(limit), abs(to_decimal(limit))
            return motion.value(which, self.instant_of(node[3], now) * factor)
        if kind == 'path':
            return motion.value(self.names[(node[1], node[2])], now * factor)
        return combine(node, lambda child: self.measure(child, motion, now, factor), now * factor)

    def hidden(self, node):
        """Una dipendenza dai valori iniziali troppo piccola per vedersi all'istante chiesto (e^{-400})?

        Si riprova con gli istanti della domanda accorciati fino al tempo caratteristico del sistema, dove si vede. A un istante
        razionale una somma di esponenziali con esponenti algebrici diversi non si annulla per caso (Lindemann-Weierstrass)."""
        longest = max([self.instant_of(x[3], Q(0)) for x in subnodes(node) if x[0] == 'at' and x[3] is not None] + [Q(0)])
        stretch = max(motion.norm for motion in self.motions) * longest
        if stretch < 30:
            return False
        for factor in (1 / stretch, Q(3, 7) / stretch):
            first, *others = [self.measure(node, motion, Q(0), factor) for motion in self.motions]
            if any(not close(value, first[0], max(size, first[1])) for value, size in others):
                return True
        return False

    def moves(self, node):
        """La domanda dipende dall'istante corrente?"""
        if node[0] in ('t', 'path'):
            return True
        if node[0] == 'at':
            return node[3] is not None and self.moves(node[3])
        return any(self.moves(child) for child in node[1:] if isinstance(child, tuple) and node[0] not in ('unit', 'qty'))

    def values(self, nodes):
        """Per ogni domanda la lista [(istante, valore, grandezza)]; solleva Refused se il valore non è unico."""
        nodes = [self.computed(node) for node in nodes]
        self.prepare(nodes)
        self.check_domains([node for node in nodes if self.moves(node)])
        now = self.instants()
        out = []
        with localcontext() as context:
            context.prec = DIGITS
            for node in nodes:
                rows = []
                for instant in now if self.moves(node) else now[:1]:
                    results = [self.measure(node, motion, instant) for motion in self.motions]
                    for value, size in results[1:]:
                        if not close(value, results[0][0], max(size, results[0][1])):
                            raise Refused('undetermined', 'the question depends on something that is not given')
                    rows.append((instant,) + results[0])
                if len(self.motions) > 1 and self.hidden(node):
                    if not self.flat.exact:
                        raise Unknown('a dependence on the start too small to be seen')
                    raise Refused('undetermined', 'the question depends, very little, on something that is not given')
                out.append(rows)
        return out


def delicate(node):
    """Le parti di un'espressione che non devono mai annullarsi: divisori, argomenti di radici e logaritmi, coseni sotto le tangenti."""
    for x in subnodes(node):
        if x[0] == '/':
            yield x[2]
        elif x[0] == '^' and x[2] < 0:
            yield x[1]
        elif x[0] == 'sqrt':
            yield x[1]
        elif x[0] == 'fn' and x[1] in ('ln', 'tan'):
            yield x[2] if x[1] == 'ln' else ('fn', 'cos', x[2])


def combine(node, measure, now):
    """Un'operazione su valori già calcolati: (valore, grandezza dei termini)."""
    kind = node[0]
    if kind in ('num', 'unit', 'qty'):
        value = to_decimal(node[1])
        return value, abs(value)
    if kind == 'pi':
        return +PI_LONG, +PI_LONG
    if kind == 't':
        return to_decimal(now), abs(to_decimal(now))
    if kind == 'neg':
        value, size = measure(node[1])
        return -value, size
    if kind in '+-*/':
        (a, x), (b, y) = measure(node[1]), measure(node[2])
        if kind == '+':
            return a + b, max(x, y)
        if kind == '-':
            return a - b, max(x, y)
        if kind == '*':
            return a * b, max(abs(a) * y, abs(b) * x)
        if abs(b) <= y * Decimal('1e-28'):
            raise Refused('undefined', 'division by zero')
        return a / b, x / abs(b)
    if kind == '^':
        a, x = measure(node[1])
        if node[2] < 0 and abs(a) <= x * Decimal('1e-28'):
            raise Refused('undefined', 'division by zero')
        if not node[2]:
            return Decimal(1), Decimal(1)
        value = a ** node[2]
        return value, max(abs(value), abs(value / a * x) if a else Decimal(0))
    a, x = measure(node[-1])
    if kind == 'sqrt':
        if a < 0 and abs(a) > x * Decimal('1e-28'):
            raise Refused('undefined', 'root of a negative number')
        value = max(a, Decimal(0)).sqrt()
        return value, value
    if kind == 'exp':
        return a.exp(), a.exp()
    if node[1] == 'ln':
        if a <= 0:
            raise Refused('undefined', 'logarithm')
        return a.ln(), max(abs(a.ln()), Decimal(1))
    s, c = sin_cos(a, DIGITS)
    if node[1] == 'tan':
        return s / c, abs(s / c)
    return (s if node[1] == 'sin' else c), Decimal(1)


def close(a, b, size):
    """Due valori coincidono: 28 cifre, o lo zero rispetto alla grandezza dei termini che si sono cancellati."""
    return abs(a - b) <= AGREEMENT * max(abs(a), abs(b)) + Decimal('1e-36') * size


# ======================================================================================================================
# 10. LE RISPOSTE DEL PROGRAMMA E IL GIUDIZIO
# ======================================================================================================================

@dataclass
class Outcome:
    """Ciò che il programma ha stampato per un sistema."""
    kind: str                  # 'answer', 'refusal', 'crash', 'timeout'
    text: str = ''             # la riga della risposta o il motivo del rifiuto
    notes: list = field(default_factory=list)
    seconds: float = 0.0


@dataclass
class Verdict:
    """Il giudizio su un sistema: kind è uno degli esiti dell'intestazione."""
    kind: str
    detail: str = ''
    reason: str = ''           # il motivo del rifiuto, senza i nomi del sistema
    expected: str = ''         # 'answer' o il genere di rifiuto secondo l'oracolo
    states: int = -1           # numero di valori iniziali liberi del modello, se noto


def ask_program(program, texts, seconds=60):
    """Fa leggere i sistemi al programma, a gruppi; se un gruppo cade o non finisce, uno alla volta."""
    out = []
    for at in range(0, len(texts), 100):
        group = texts[at:at + 100]
        answers = one_call(program, group, seconds)
        if answers is None:
            answers = []
            for text in group:
                single = one_call(program, [text], seconds)
                answers.append(single[0] if single else Outcome('crash' if single is None else 'timeout'))
        out += answers
    return out


def document(texts):
    """Il documento .tex che il programma legge: una voce per sistema, nell'ordine."""
    return '\\begin{enumerate}\n' + ''.join('\\item $\\displaystyle %s$\n' % text for text in texts) + '\\end{enumerate}\n'


def one_call(program, texts, seconds):
    """Una sola esecuzione: la lista degli esiti; None se il programma è caduto, [] se non ha finito in tempo.

    Il programma esce con 1 quando una voce non è risolta: solo un segnale, o un codice diverso da 0 e da 1, vuol dire che
    è caduto."""
    with tempfile.TemporaryDirectory() as folder:
        path = os.path.join(folder, 'systems.tex')
        with open(path, 'w') as out:
            out.write(document(texts))
        before = time.time()
        try:
            done = subprocess.run([program, '--physics', path], capture_output=True, timeout=seconds)
        except subprocess.TimeoutExpired:
            return [] if len(texts) == 1 else None
    spent = (time.time() - before) / len(texts)
    return None if done.returncode not in (0, 1) else read_outcomes(done.stdout.decode(errors='replace'), len(texts), spent)


# Le frasi con cui può cominciare la nota di una risposta, nell'ordine in cui il programma scrive le sue parti.
NOTE_HEADS = ('a simpler model gives the same answer: ', 'laws not used for lack of data: ',
              'rejected simplifications of this model: ', 'validity shown for ')
UNUSED = ' (the answer does not use its laws)'


def read_outcomes(printed, count, spent):
    """Gli esiti delle righe numerate "   1. VERDETTO" che il programma scrive per count voci; None se non ci sono tutte."""
    lines = re.findall(r'(?m)^ *(\d+)\. (.*)$', printed)
    if [int(number) for number, _ in lines] != list(range(1, count + 1)):
        return None
    return [outcome_of(verdict, spent) for _, verdict in lines]


def outcome_of(verdict, spent):
    """L'esito di una riga del programma. Un rifiuto resta la riga intera, "read: motivo -" se il programma non ha letto la
    voce; una risposta perde il metodo e il certificato prima del primo ": ", e la sua nota diventa le righe di notes."""
    if verdict.startswith('NOT PROVED: '):
        return Outcome('refusal', verdict, [], spent)
    if verdict.startswith('UNSUPPORTED: '):
        return Outcome('refusal', 'read: %s -' % verdict[len('UNSUPPORTED: '):], [], spent)
    if not verdict.startswith('SOLVED ') or ': ' not in verdict:
        return Outcome('crash', verdict, [], spent)
    answer, note = split_note(verdict.split(': ', 1)[1])
    if note is None:
        return Outcome('answer', answer, [], spent)
    return Outcome('answer', answer, ['(%s)' % note.replace(UNUSED, '')] + rejection_lines(note), spent)


def split_note(text):
    """La risposta e la nota tra parentesi che la segue, None se non c'è. Una risposta può finire con una parentesi, per
    esempio (5 - 3 \\sqrt{5}): la nota si riconosce dalla frase con cui comincia."""
    starts = [at for at in (text.find(' (' + head) for head in NOTE_HEADS) if at >= 0]
    if not starts or not text.endswith(')'):
        return text, None
    return text[:min(starts)], text[min(starts) + 2:-1]


def rejection_lines(note):
    """Le semplificazioni scartate della nota, una per riga: "- percorso: with scelta, domanda would be valore". Sono separate
    da "; ", e dopo di loro può venire solo la parte sulle condizioni di validità."""
    head = NOTE_HEADS[2]
    if head not in note:
        return []
    out = []
    for piece in note.split(head, 1)[1].split('; '):
        if piece.startswith(NOTE_HEADS[3]):
            break
        found = re.match(r'(\S+) (with .*)$', piece)
        if found:
            out.append('- %s: %s' % found.groups())
    return out


# --------------------------------------------------------------------------------------------- lettura di una risposta

class ProjectionReader:
    """Legge solo la notazione stampata. La verità di confronto resta quella di Solved sulle leggi della voce."""

    def __init__(self, text):
        self.text = text
        self.i = 0

    def take(self, part):
        if not self.text.startswith(part, self.i):
            return False
        self.i += len(part)
        return True

    def need(self, part):
        if not self.take(part):
            raise Refused('format', 'expected ' + part + ' in the matrix exponential')

    def scalar(self):
        self.need('{')
        start, depth = self.i, 1
        while self.i < len(self.text) and depth:
            ch = self.text[self.i]
            depth += int(ch == '{') - int(ch == '}')
            self.i += 1
        if depth:
            raise Refused('format', 'unterminated projection entry')
        return read_value(self.text[start:self.i-1])

    def vector(self):
        entries = [self.scalar()]
        while self.take(','):
            entries.append(self.scalar())
        return entries

    def expression(self):
        if self.take(r'\left('):
            a = self.expression()
            op = next((symbol for text, symbol in [(' + ', '+'), (' - ', '-'), (r' \cdot ', '*')] if self.take(text)), None)
            if not op:
                raise Refused('format', 'missing projection operator')
            b = self.expression()
            self.need(r'\right)')
            return op, a, b
        if self.take('('):
            value = self.scalar()
            self.need(')')
            return value
        self.need(r'\left[\exp\!\left(')
        time = None if self.take(r'\frac{t}{\mathrm{s}}') else self.scalar()
        self.need(r'\,\left(\begin{array}{')
        n = 0
        while self.take('c'):
            n += 1
        self.need('}')
        matrix = []
        for i in range(n):
            if i:
                self.need(r'\\')
            for j in range(n):
                if j:
                    self.need('&')
                matrix.append(('num', Q(0)) if self.take('0') else self.scalar())
        self.need(r'\end{array}\right)\right)(')
        h = self.vector()
        self.need(r')^{\top}\right]_{1}')
        if not n or n != len(h):
            raise Refused('format', 'wrong initial vector size')
        return 'projection', time, n, *matrix, *h

    def read(self):
        result = self.expression()
        if self.i == len(self.text):
            return result
        self.need(r'\,')
        unit = read_value(self.text[self.i:])
        if unit[0] != 'unit' or unit[1] != 1:
            raise Refused('format', 'missing coherent SI unit')
        return '*', result, unit


class PrintedFlow(Motion):
    """Una matrice stampata, indipendente dal moto calcolato dall'oracolo sulle leggi originarie.

    Qui la matrice si prende letteralmente dalla risposta. Per valutarne l'esponenziale
    si riutilizza solo l'integratore in alta precisione, senza ricostruire colonne o stati.
    """

    def __init__(self, node, measure):
        n = node[2]
        self.rows, self.flows = [], {}
        for i in range(n):
            row = node[3+i*n:3+(i+1)*n]
            self.rows.append({j: Q(v) for j, entry in enumerate(row) if (v := measure(entry)[0])})
        self.begin = [Q(measure(entry)[0]) for entry in node[-n:]]
        self.balance()


def projected_value(node, measure, now):
    """Prima coordinata della colonna stampata al tempo specificato."""
    with localcontext() as context:
        context.prec = 100
        time = Q(now) if node[1] is None else Q(measure(node[1])[0])
        if time < 0:
            raise Refused('format', 'negative projection time')
        flow = PrintedFlow(node, measure)
        values, error = flow.flow(time)
        value = values[0] * to_decimal(flow.scale[0])
        return value, max(abs(value), abs(to_decimal(flow.scale[0])) * error * Decimal(10) ** 40)


def read_value(text):
    """Il valore di una risposta: un'espressione con numeri, unità, lettere, t, radici, esponenziali, seni e coseni."""
    if r'\begin{array}{' in text or text.startswith(('({', r'\left(({', r'\left(\left(')):
        return ProjectionReader(text).read()
    reader = Reader(text)
    node = reader.sum()
    if reader.peek()[0] != 'end':
        reader.fail('unexpected text in the answer')
    return node


def split_answer(line, asked):
    """I valori della riga 'q1 = v1, q2 = v2', dove q1, q2 sono i testi delle domande."""
    out = []
    for i, text in enumerate(asked):
        if not line.startswith(text + ' = '):
            raise Refused('format', 'the answer does not repeat the question ' + text)
        line = line[len(text) + 3:]
        if i + 1 < len(asked):
            end = line.find(', ' + asked[i + 1] + ' = ')
            if end < 0:
                raise Refused('format', 'no value for ' + asked[i + 1])
            out.append(line[:end])
            line = line[end + 2:]
        else:
            out.append(line)
    return out


def answer_value(node, letters, now):
    """Il valore numerico di una risposta: (valore, grandezza dei termini)."""
    def measure(part):
        """Il valore di una parte: una lettera del sistema, o un'operazione."""
        if part[0] == 'projection':
            return projected_value(part, measure, now)
        if part[0] == 'path':
            if part[1] not in letters or part[2]:
                raise Refused('format', 'unknown name in the answer: ' + part[1])
            value = to_decimal(letters[part[1]])
            return value, abs(value)
        return combine(part, measure, now)
    return measure(node)


# -------------------------------------------------------------------------------------------------- motivi dei rifiuti

# Ogni riga: espressione regolare, motivo senza nomi, e l'affermazione che il motivo contiene, se si può controllare.
REASONS = [
    (r'^NOT PROVED: the answer .* does not read back', 'the answer found does not read back as itself', None),
    (r'depends on the initial value of', 'an initial value is not given', 'undetermined'),
    (r'the model does not determine', 'the model does not determine a variable', 'undetermined'),
    (r'these equations contradict each other', 'the equations contradict each other', 'contradiction'),
    (r'the initial condition .* contradicts', 'an initial condition contradicts the model', 'initial'),
    (r'the initial condition .* is not linear in the state', 'an initial condition that is not linear in the state', None),
    (r'the modes of the system are the roots of a polynomial of degree (\d+)', 'modes: polynomial of degree {1}', None),
    (r'has no limit that the conditions can show', 'no limit that the conditions can show', None),
    (r'the conditions do not decide the sign of .*two modes', 'sign not decided: two modes may coincide', None),
    (r'the conditions do not decide the sign of', 'sign not decided', None),
    (r'the condition .* does not follow', 'a condition does not follow from the hypotheses', None),
    (r'the condition .* is false', 'a condition is false', 'condition'),
    (r'the parameter .* has no value', 'a parameter has no value', 'parameter'),
    (r'cannot depend on a quantity of the model', 'a parameter that depends on time in a form not read', 'dependence'),
    (r'are not linear in what they should determine', 'equations not linear in what they should determine', None),
    (r'has no closed form', 'the question has no closed form', None),
    (r'the fragment .* cannot be used', 'the fragment chosen by the text cannot be used', 'model'),
    (r'mixes a function of time with a value at an instant', 'the question mixes t with a fixed instant', None),
    (r'is not declared', 'a name is not declared', None),
    (r'depends on itself through a nonlinear law', 'a variable depends on itself through a nonlinear law', None),
    (r'is not a fixed time', 'the instant of the question is not read as a fixed time', None),
    (r'resource limit: ([a-z ]*)', 'resource limit: {1}', None),
    (r'^NOT PROVED: \?', 'no reason given ("?")', None),
    (r'needs \S+, which is not another phenomenon', 'a wrong word read after needs', 'words'),
    (r'do not say that a divisor is not zero', 'sign not decided: a divisor', None),
    (r'do not say that the argument of a square root', 'sign not decided: the argument of a root', None),
    (r'do not say that the time .* is not negative', 'sign not decided: an instant', None),
    (r'has conditions .*valid', 'validity conditions are not checked yet', None),
    (r'a nonlinear law has no closed form', 'a nonlinear law has no closed form', None),
]


def explain(text):
    """Il motivo senza i nomi, e la sua affermazione controllabile."""
    for pattern, label, claim in REASONS:
        found = re.search(pattern, text)
        if found:
            return label.replace('{1}', found.group(1)) if '{1}' in label else label, claim
    label = re.sub(r'\\mathrm\{[^{}]*(\{[^{}]*\}[^{}]*)*\}', 'U', text)
    label = re.sub(r'"[^"]*"', '"..."', label)
    label = re.sub(r'\d+', 'N', label)
    return label[:100], None


# Che cosa smentisce un'affermazione del programma: il genere di verdetto dell'oracolo.
DENIED = {'undetermined': ('answer',), 'contradiction': ('answer', 'undetermined', 'limit'),
          'initial': ('answer', 'undetermined', 'limit'), 'condition': ('answer', 'undetermined', 'limit'),
          'parameter': ('answer', 'undetermined', 'limit'), 'dependence': ('answer', 'undetermined', 'limit'),
          'model': ('answer', 'undetermined', 'limit'), 'words': ('answer', 'undetermined', 'limit')}


# ---------------------------------------------------------------------------------------------------- valori delle lettere

SMALL = [Q(1), Q(2), Q(3), Q(4), Q(1, 2), Q(6), Q(1, 3), Q(9)]


def in_letters(item, node):
    """Un'espressione del sistema in cui ogni parametro di un componente è sostituito dal suo valore, scritto nelle lettere."""
    library = Library(item)
    root = Instance(library, library.expand(''), '', None, [])

    def value(scope, path):
        """Il valore di un nome letto dentro scope; ciò che non è un parametro con un valore resta come è scritto."""
        *steps, name = path.split('.')
        for step in steps:
            scope = scope.children.get(step) if scope else None
        param = next((p for p in scope.klass.params if p.name == name), None) if scope else None
        if param is None or scope is root or name not in scope.args and param.default is None:
            return ('path', path, 0)
        where, given = (scope.parent, scope.args[name]) if name in scope.args else (scope, param.default)
        return rebuild(given, lambda x: value(where, x[1]))
    return rebuild(node, lambda x: value(root, x[1]))


def allowed(item):
    """La prova che un'assegnazione rispetta le condizioni scritte nel sistema, senza calcolare altro."""
    names = [p.name for p in item.system.params]
    written = [(in_letters(item, left), relation, in_letters(item, right)) for left, relation, right in item.system.requires]
    known = [c for c in written if all(p in names for side in (c[0], c[2]) for p in paths_in(side))]
    probe = replace(item, system=replace(item.system, parts=[], connects=[], variables=[], laws=[], initially=[], model=[],
                                         requires=known), asked=[])

    def respects(letters):
        try:
            Flat(probe, letters)
        except Refused as refusal:
            if refusal.kind in ('read', 'dimension'):
                raise                          # un errore della descrizione: non dipende dai valori
            return False
        return True
    return respects


def assignments(item, rng, count=8):
    """Valori per le lettere del sistema che rispettano le sue condizioni. Piccoli, perché le coincidenze siano frequenti; ogni
    lettera è una volta zero e una volta negativa, se le condizioni lo permettono: una lettera senza ipotesi è un numero qualunque."""
    names = [p.name for p in item.system.params]
    if not names:
        return [{}]
    respects, out, seen = allowed(item), [], set()

    def choose(candidates, wanted):
        """I primi valori nuovi che rispettano le condizioni."""
        for values in candidates:
            if wanted > 0 and tuple(values) not in seen:
                seen.add(tuple(values))
                if respects(dict(zip(names, values))):
                    out.append(dict(zip(names, values)))
                    wanted -= 1

    def generic():
        for attempt in range(60 * count):
            if attempt % 3 == 2:
                yield [Q(rng.randint(1, 40), rng.randint(1, 9)) for _ in names]
            else:
                yield [rng.choice(SMALL) * (1 if attempt % 4 or rng.random() < 0.6 else -1) for _ in names]
    choose([[Q(1)] * len(names)], 1)
    for i in range(min(len(names), 6)):
        for value in (Q(0), Q(-2)):
            choose(([value if k == i else rng.choice(SMALL) for k in range(len(names))] for _ in range(12)), 1)
    choose(generic(), max(3, count - len(out)))
    if not out:
        raise Unknown('no values satisfy the conditions of the system')
    return out


# Valori qualunque a cui si guarda una quantità che dipende da una lettera, per ricostruirla.
GENERIC = [Q(7, 5), Q(11, 3), Q(17, 7), Q(23, 11), Q(5, 13), Q(29, 6), Q(31, 9), Q(-7, 3), Q(-19, 8), Q(-3, 11)]


def kernel(rows):
    """Un vettore non nullo che ogni riga annulla, o None."""
    rows, width, pivots = [list(r) for r in rows], len(rows[0]), []
    for column in range(width):
        row = next((r for r in rows[len(pivots):] if r[column]), None)
        if row is None:
            free = column
            break
        i, k = rows.index(row, len(pivots)), len(pivots)
        rows[i], rows[k] = rows[k], [x / row[column] for x in row]
        rows = [r if j == k or not r[column] else [x - r[column] * y for x, y in zip(r, rows[k])] for j, r in enumerate(rows)]
        pivots.append(column)
    else:
        return None
    return [-rows[k][free] for k in range(len(pivots))] + [Q(1)] + [Q(0)] * (width - free - 1)


def rational_roots(p):
    """Le radici razionali di un polinomio (coefficienti dal termine noto): tutte fino al secondo grado, poi solo le più semplici."""
    while p and not p[-1]:
        p = p[:-1]
    if len(p) == 2:
        return [-p[0] / p[1]]
    if len(p) == 3:
        d = p[1] ** 2 - 4 * p[0] * p[2]
        if d < 0:
            return []
        root = Q(isqrt(d.numerator), isqrt(d.denominator))
        return sorted({(-p[1] + root) / (2 * p[2]), (-p[1] - root) / (2 * p[2])}) if root ** 2 == d else []
    simple = {Q(s * a, b) for a in range(13) for b in range(1, 7) for s in (1, -1)}
    return sorted(r for r in simple if not sum(c * r ** k for k, c in enumerate(p))) if len(p) > 3 else []


def zeros(points, values):
    """Gli zeri razionali della funzione razionale più semplice che prende questi valori in questi punti."""
    for top, low in ((1, 0), (1, 1), (2, 0), (2, 1), (1, 2), (2, 2), (3, 1), (3, 2)):
        if top + low + 2 <= len(points):
            found = kernel([[x ** k for k in range(top + 1)] + [-v * x ** k for k in range(low + 1)] for x, v in zip(points, values)])
            if found:
                return [r for r in rational_roots(found[:top + 1]) if sum(c * r ** k for k, c in enumerate(found[top + 1:]))]
    return []


def special_letters(letters, measure):
    """Assegnazioni uguali a questa tranne una lettera, in cui una delle quantità date da measure si annulla.

    measure(lettere) restituisce (forma, numeri). Ogni numero è un quoziente di polinomi in ogni lettera: i suoi valori in
    dieci punti bastano a ricostruirlo. Dove un divisore dell'eliminazione si annulla il sistema può cambiare natura, dove si
    annulla un denominatore della risposta la formula perde significato: sono i valori che un'estrazione a caso non trova."""
    for name in letters:
        shapes = collections.defaultdict(list)
        for x in GENERIC:
            try:
                shape, numbers = measure({**letters, name: x})
                shapes[shape].append((x, numbers))
            except (Refused, Unknown):
                pass
        best = max(shapes.values(), key=len, default=[])
        points = [x for x, _ in best]
        columns = {tuple(v / c[0] for v in c) for c in zip(*(numbers for _, numbers in best)) if None not in c and all(c)}
        for column in sorted(columns):
            if len(set(column)) > 1:
                for root in zeros(points, column):
                    yield {**letters, name: root}


def divisors(item):
    """La misura per special_letters: i coefficienti dei perni dell'eliminazione."""
    def measure(letters):
        trace = Reduction(Flat(item, letters)).trace
        return tuple(shape for shape, _ in trace), [c for _, numbers in trace for c in numbers]
    return measure


def exact_value(node, letters):
    """Il valore esatto di un'espressione; None se contiene t, una radice, un esponenziale, o se divide per zero."""
    kind = node[0]
    if kind in ('num', 'unit', 'qty'):
        return node[1]
    if kind == 'path':
        return letters.get(node[1])
    if kind == 'neg' or kind in ('+', '-', '*', '/'):
        parts = [exact_value(x, letters) for x in node[1:]]
        if None in parts or kind == '/' and not parts[1]:
            return None
        return {'neg': lambda a: -a, '+': lambda a, b: a + b, '-': lambda a, b: a - b, '*': lambda a, b: a * b,
                '/': lambda a, b: a / b}[kind](*parts)
    if kind == '^':
        base = exact_value(node[1], letters)
        return None if base is None or not base and node[2] < 0 else base ** node[2]
    return None


# ------------------------------------------------------------------------------------------------------------- giudizio

@dataclass
class Truth:
    """Ciò che l'oracolo sa di un sistema."""
    expected: str                                  # 'answer', un genere di rifiuto, o 'unknown'
    detail: str = ''
    item: object = None
    cases: list = field(default_factory=list)      # (lettere, valori di Solved.values)
    states: int = -1
    tried: list = field(default_factory=list)      # tutte le assegnazioni provate
    models: set = field(default_factory=set)       # i modelli di riferimento usciti: più d'uno se dipendono dalle lettere


SPECIAL = 16                   # quante assegnazioni speciali per sistema


def find_truth(text, count=8, given=None):
    """Legge il testo, sceglie i valori delle lettere (o usa quelli dati), risolve."""
    rng = random.Random(text)
    try:
        item = read_item(text)
        if item.goal != 'find' or item.within is not None:
            return Truth('unknown', 'prove and within are not judged', item)
        letters_list = assignments(item, rng, count) if given is None else given
    except Refused as error:
        return Truth(error.kind, str(error))
    except Unknown as error:
        return Truth('unknown', str(error))
    nodes, truth = [node for node, _ in item.asked], Truth('answer', '', item)

    def solve(letters):
        """Un caso in più; il primo che non ha risposta decide l'esito."""
        truth.tried.append(letters)
        try:
            solved = Solved(item, letters)
            truth.models.add(frozenset((where, fragment and fragment.name) for where, fragment in solved.flat.model.items()))
            truth.states = max(truth.states, sum(degree for degree, _ in solved.reduction.rules.values()))
            truth.cases.append((letters, solved.values(nodes)))
        except Refused as error:
            if truth.expected == 'answer':
                truth.expected = error.kind
                truth.detail = str(error) + (' for ' + show_letters(letters) if letters else '')
        except Unknown as error:
            truth.expected, truth.detail, truth.cases = 'unknown', str(error), []
    for letters in letters_list:
        if truth.expected != 'unknown':
            solve(letters)
    if given is None and truth.expected == 'answer' and item.system.params:
        for letters in fresh_letters(truth, special_letters(generic_case(truth), divisors(item))):
            if truth.expected == 'answer':
                solve(letters)
    if truth.expected == 'answer' and len(truth.models) > 1:
        # sezione 6 (c): se le ipotesi non decidono la condizione di un frammento, l'item non ha risposta
        truth.expected, truth.detail = 'undecided', 'the conditions on the letters do not decide which fragment is used'
    return truth


def generic_case(truth):
    """Un'assegnazione senza zeri tra quelle provate, l'ultima se si può: le ultime sono le più casuali."""
    return next((x for x in reversed(truth.tried) if all(x.values())), truth.tried[0])


def fresh_letters(truth, candidates):
    """Le assegnazioni nuove e permesse; se si chiede un limite, anche ai due lati di ogni valore speciale."""
    respects, seen, out = allowed(truth.item), [dict(x) for x in truth.tried], []
    limits = any(node[0] == 'at' and node[3] is None for e, _ in truth.item.asked for node in subnodes(e))
    base = generic_case(truth)
    for letters in candidates:
        changed = [n for n in letters if letters[n] != base[n]]
        around = [letters] + [{**letters, n: letters[n] * f} for n in changed for f in (Q(1, 2), Q(2)) if limits]
        for one in around:
            if len(out) < SPECIAL and one not in seen and respects(one):
                seen.append(one)
                out.append(one)
    return out


def subnodes(node):
    """Un'espressione e tutte le sue parti."""
    yield node
    if node[0] not in ('num', 'unit', 'qty', 'path', 'pi', 't'):
        for child in node[1:]:
            if isinstance(child, tuple):
                yield from subnodes(child)


def show_letters(letters):
    return ', '.join('%s = %s' % pair for pair in letters.items())


def judge(text, outcome, truth=None):
    """Confronta l'esito del programma con l'oracolo."""
    truth = truth or find_truth(text)
    verdict = Verdict('', '', '', truth.expected, truth.states)
    if outcome.kind in ('crash', 'timeout'):
        verdict.kind, verdict.detail = 'BUG', outcome.kind
        return verdict
    if outcome.kind == 'refusal':
        verdict.reason, claim = explain(outcome.text)
        verdict.detail = outcome.text
        if truth.expected == 'unknown':
            verdict.kind, verdict.detail = 'SUSPECT', 'refused; oracle: ' + truth.detail
        elif claim and truth.expected in DENIED[claim] and not undetermined_variable(truth, outcome.text):
            verdict.kind = 'REASON'
        else:
            verdict.kind = 'refused' if truth.expected == 'answer' else 'agreed'
        return verdict
    if truth.expected == 'unknown':
        verdict.kind, verdict.detail = 'SUSPECT', 'answered; oracle: ' + truth.detail
        return verdict
    if truth.expected != 'answer':
        verdict.kind = 'BUG'
        verdict.detail = 'answered, but %s: %s' % (truth.expected, truth.detail)
        return verdict
    try:
        verdict.detail = compare(truth, outcome.text) or where_the_formula_fails(text, truth, outcome.text)
    except Refused as error:
        verdict.detail = '%s: %s' % (error.kind, error)
    verdict.kind = 'BUG' if verdict.detail else 'ok'
    return verdict


def where_the_formula_fails(text, truth, line):
    """Il confronto alle lettere che annullano un denominatore o un radicando della risposta stampata; '' se è tutto giusto."""
    if not truth.item.system.params:
        return ''
    fragile = [x for part in split_answer(line, [q for _, q in truth.item.asked]) for x in delicate(read_value(part))]
    given = fresh_letters(truth, special_letters(generic_case(truth), lambda letters: ((), [exact_value(x, letters) for x in fragile])))
    if not given:
        return ''
    more = find_truth(text, given=given)
    truth.tried += given
    if more.expected == 'unknown':
        return ''
    if more.expected != 'answer':
        return 'answered, but %s: %s' % (more.expected, more.detail)
    return compare(more, line)


def undetermined_variable(truth, reason):
    """Il motivo dice che il modello non determina una certa variabile, ed è vero anche se la domanda ha una risposta."""
    found = re.search(r'the model does not determine (.+)$', reason)
    if not found:
        return False
    try:
        node = Reader(found.group(1)).sum()
        Solved(truth.item, truth.cases[0][0]).values([node])
    except Refused as error:
        return error.kind == 'undetermined'
    except Unknown:
        pass
    return False


def compare(truth, line):
    """La prima differenza tra la risposta stampata e l'oracolo, '' se non ce ne sono."""
    item = truth.item
    units = {p.name: unit_of(p.unit)[1] for p in item.system.params}
    here = Flat(item, truth.cases[0][0]).here

    def letter(path):
        if path not in units:
            raise Refused('format', 'unknown name in the answer: ' + path)
        return 'parameter', units[path]
    answers = [read_value(part) for part in split_answer(line, [text for _, text in item.asked])]
    for (node, text), value in zip(item.asked, answers):
        want, got = dimension_of(node, here), dimension_of(value, letter)
        if got is not ANY and want is not ANY and want != got:
            return 'wrong units for ' + text
    with localcontext() as context:
        context.prec = DIGITS
        for letters, values in truth.cases:
            for (node, text), value, rows in zip(item.asked, answers, values):
                for instant, right, size in rows:
                    where = 't = %s%s' % (instant, ''.join(', %s = %s' % x for x in letters.items()))
                    try:
                        given, extent = answer_value(value, letters, instant)
                    except Refused as error:
                        return '%s: the printed value has no meaning (%s) at %s, the oracle gives %.15g' % (
                            text, error, where, right)
                    if not close(given, right, max(size, extent)):
                        return '%s: printed %.20g, oracle %.20g at %s' % (text, given, right, where)
    return ''


# --------------------------------------------------------------------------------- le righe di spiegazione sul modello

NOTE_LENGTH = 520              # il programma tronca le righe più lunghe: una formula troncata può sembrare intera


def false_exclusion(truth, notes):
    """La prima riga "F not usable: motivo" che la sezione 6 smentisce: il frammento è applicabile, o la porta nominata tocca qualcosa."""
    flat = Flat(truth.item, truth.cases[-1][0], ())
    usable = {k: [f.name for f in v] for k, v in flat.usable_fragments(dict(truth.item.system.model)).items()}
    for note in notes:
        found = re.match(r'- (\S+): (\S+) not usable: (.*)$', note)
        if found:
            path, _, phenomenon = Reader(found.group(1)).path().rpartition('.')
            port = re.match(r'the port (\S+) touches nothing$', found.group(3))
            if Reader(found.group(2)).name() in usable[(path, phenomenon)] or port and flat.attached(Reader(port.group(1)).path()):
                return 'false statement: ' + note
    return ''


def check_claims(truth, outcome):
    """Le affermazioni sul modello più semplice: la prima falsa, '' se nessuna si può smentire.

    Il testo non dice quali condizioni iniziali il modello più semplice lascia cadere, né quali semplificazioni erano già fatte
    quando ha provato un frammento: un'affermazione è falsa solo se nessuna scelta la rende vera."""
    if truth.expected != 'answer' or outcome.kind != 'answer':
        return ''
    accepted, trials = {}, []
    for note in outcome.notes:
        # la parentesi può contenere altre frasi, separate da "; ": le leggi non usate, le semplificazioni scartate
        found = re.match(r'\((?:.*; )?a simpler model gives the same answer: ([^;]*)(?:; .*)?\)$', note)
        if found:
            for piece in found.group(1).split(', '):
                path, _, choice = piece.partition(' = ')
                accepted[Reader(path).path()] = None if choice in ('none', r'\mathbf{none}') else Reader(choice).name()
        found = re.match(r'- (\S+): with (\S+), (.*) would be (.*)$', note)
        if found and len(note) - note.index(' with ') < NOTE_LENGTH:
            path, choice, asked, value = found.groups()
            try:
                trials.append((Reader(path).path(), None if choice == 'none' else Reader(choice).name(), asked, read_value(value), note))
            except Refused:
                pass
    letters = truth.cases[-1][0]
    nodes, texts = [node for node, _ in truth.item.asked], [text for _, text in truth.item.asked]
    printed = [read_value(value) for value in split_answer(outcome.text, texts)]
    count = len(truth.item.system.initially)
    orders = [list(range(count))] + [random.Random(k).sample(range(count), count) for k in range(12 if count > 1 else 0)]

    def agrees(value, instant, right, size):
        """Il valore stampato è quello dell'oracolo, rispetto alla più grande delle due grandezze?"""
        mine, extent = answer_value(value, letters, instant)
        return close(mine, right, max(size, extent))

    def possible(bases, wanted):
        """Qualche scelta dà a ogni domanda di wanted il suo valore? None se l'oracolo non sa decidere."""
        unsure = False
        for forced in bases:
            for order in orders:
                try:
                    solved = Solved(truth.item, letters, tuple(forced.items()), order)
                    rows = solved.values([nodes[i] for i in wanted])
                    if all(agrees(value, instant, right, size)
                           for value, row in zip(wanted.values(), rows) for instant, right, size in row):
                        return True
                except Refused:
                    continue
                except Unknown:
                    unsure = True
        return None if unsure else False
    with localcontext() as context:
        context.prec = DIGITS
        if accepted and possible([accepted], dict(enumerate(printed))) is False:
            return 'the simpler model %s does not give the same answer' % accepted
        names = list(accepted)
        subsets = [{n: accepted[n] for n in names[:k]} for k in range(len(names) + 1)]
        subsets += [{n: accepted[n] for k, n in enumerate(names) if mask >> k & 1} for mask in range(1 << min(len(names), 4))]
        for path, choice, asked, value, note in trials:
            if asked in texts:
                bases = [dict(base, **{path: choice}) for base in reversed(subsets)]
                if possible(bases, {texts.index(asked): value}) is False:
                    return 'false statement: ' + note
    return false_exclusion(truth, outcome.notes)


# ======================================================================================================================
# 11. SCRITTURA DI UN SISTEMA
# ======================================================================================================================

# Una frazione di due numeri all'inizio di un testo, come la scrive number(): dopo un numero è il caso della regola 9k.
NUMBER_FRACTION = re.compile(r'\\frac\{\d+\}\{\d+\}')
UNIT_CHOICES = r'''V|mV|kV|\mu V|W/A|J/C|A \cdot \Omega
A|mA|\mu A|kA|C/s|V/\Omega
\Omega|k\Omega|m\Omega|M\Omega|V/A|W/A^2
F|mF|\mu F|nF|C/V|A \cdot s/V|s/\Omega
H|mH|\mu H|V \cdot s/A|Wb/A|\Omega \cdot s
S|mS|A/V|\Omega^{-1}
V/s|mV/s|kV/s
A/s|mA/s|V/H
m|cm|mm|km|dm|\mu m
N|kN|mN|kg \cdot m/s^2|J/m
kg|g|mg|N \cdot s^2/m
m/s|cm/s|km/h|mm/s|m \cdot s^{-1}|m/min
m/s^2|cm/s^2|N/kg|m \cdot s^{-2}
N/m|N/cm|kN/m|mN/mm|kg/s^2|J/m^2
N \cdot s/m|kg/s|kN \cdot s/m|g/s|N\,s/m
N \cdot m|J|mN \cdot m|kN \cdot m|N \cdot cm|W \cdot s
kg \cdot m^2|g \cdot m^2|kg \cdot cm^2|N \cdot m \cdot s^2|J \cdot s^2
N \cdot m \cdot s|J \cdot s|mN \cdot m \cdot s
K|mK
K/s|mK/s|K/min
J/K|kJ/K|W \cdot s/K
W/K|mW/K|J/(s \cdot K)
W|mW|kW|J/s|V \cdot A|N \cdot m/s
Pa|kPa|MPa|mPa|N/m^2|N/cm^2|J/m^3
m^2|cm^2|mm^2|dm^2
kg/m^3|g/cm^3|kg/L|kg/dm^3|g/L
m^3|L|cm^3|dm^3|mL
m^3/s|L/s|L/min|cm^3/s|dm^3/s|mL/s
Pa \cdot s/m^3|kPa \cdot s/L|kg/(m^4 \cdot s)
V \cdot s|Wb|mV \cdot s|T \cdot m^2|N \cdot m/A
s|ms|min|h|\mu s|ks
s^{-1}|Hz|rad/s|kHz|min^{-1}|\mu m/(\mu m \cdot s)
s^{-2}|rad/s^2|Hz^2|Hz/s
A \cdot s|C|mC|\mu C|A \cdot h'''
UNITS = collections.defaultdict(list)
for _line in UNIT_CHOICES.split('\n'):
    for _text in _line.split('|'):
        _factor, _dims = read_unit(_text)
        UNITS[_dims].append((_factor, _text))


def coherent_unit(dims):
    """Il testo di un'unità coerente di quella dimensione, dalle unità di base se la tabella non ne ha."""
    for factor, text in UNITS.get(dims, []):
        if factor == 1:
            return text
    parts = [(name, d) for name, d in zip(BASES, dims) if d]
    return r' \cdot '.join(name if d == 1 else '%s^{%d}' % (name, d) for name, d in parts)


class Writer:
    """Scrive un item come testo. Con rng sceglie a caso unità, spazi, parentesi, grafie e ordine delle sezioni."""

    def __init__(self, rng=None, shuffle=True):
        self.rng, self.shuffle = rng, shuffle and rng is not None

    def pick(self, *options):
        return self.rng.choice(options) if self.rng else options[0]

    def path(self, path):
        def short(found):
            return self.pick('_{%s}', '_%s') % found.group(1)
        return re.sub(r'_\{([A-Za-z0-9])\}', short, path)

    def number(self, q):
        """Una frazione non negativa: intera, decimale o \\frac."""
        if q.denominator == 1:
            return str(q.numerator)
        rest = q.denominator
        for p in (2, 5):
            while rest % p == 0:
                rest //= p
        if rest == 1 and q.denominator <= 10 ** 6 and q.numerator < 10 ** 9 and self.pick(False, True, True):
            text = format(to_decimal(q), 'f')
            return text.rstrip('0') if '.' in text else text
        return r'\frac{%d}{%d}' % (q.numerator, q.denominator)

    def quantity(self, q, dims):
        """Un valore in unità coerenti, scritto con un'unità scelta tra quelle della sua dimensione: (testo, livello)."""
        if q < 0:
            return '-' + self.quantity(-q, dims)[0], 0
        if dims == PURE:
            if self.rng and self.rng.random() < 0.15:
                return self.number(q) + r'\,\mathrm{rad}', 1
            return self.number(q), 3
        if not q and self.pick(True, True, False):
            return '0', 3
        choices = [(1, coherent_unit(dims))]
        if self.rng:
            choices += [(f, u) for f, u in UNITS.get(dims, []) if Q(1, 10 ** 4) <= abs(q / f) <= 10 ** 7]
        factor, unit = self.pick(*choices)
        value = q / factor
        if value == 1 and self.pick(False, True):
            return r'\mathrm{%s}' % unit, 3
        return self.number(value) + self.pick(r'\,', ' ', r'\;') + r'\mathrm{%s}' % unit, 1

    def brackets(self, text):
        return self.pick('(%s)', r'\left(%s\right)') % text

    def show(self, node, need=0):
        """Il testo di un'espressione; tra parentesi se il suo livello (0 somma, 1 prodotto, 2 fattore, 3 base) è sotto need."""
        text, level = self.write(node)
        return self.brackets(text) if level < need else text

    def write(self, node):
        """(testo, livello) di un'espressione; il livello dice quando servono le parentesi (vedi show)."""
        kind = node[0]
        if kind == 'num':
            return (self.number(node[1]), 3) if node[1] >= 0 else ('-' + self.number(-node[1]), 0)
        if kind == 'unit':
            return r'\mathrm{%s}' % node[3], 3
        if kind == 'qty':
            return self.quantity(node[1], node[2])
        if kind == 'pi':
            return r'\pi', 3
        if kind == 't':
            return 't', 3
        if kind in ('path', 'at'):
            text = self.path(node[1])
            if node[2]:
                if node[2] > 2:
                    raise Unknown('a derivative that the notation does not write')
                text = (r'\dot{%s}', r'\ddot{%s}')[node[2] - 1] % text
            if kind == 'at':
                text += '(%s)' % (r'\infty' if node[3] is None else self.show(node[3]))
            return text, 3
        if kind == 'neg':
            return '-' + self.show(node[1], 1), 0
        if kind in '+-':
            return '%s %s %s' % (self.show(node[1]), kind, self.show(node[2], 1)), 0
        if kind == '*':
            left, right = self.show(node[1], 1), self.show(node[2], 1)
            glue = self.pick(r' \cdot ', r'\,', ' ', r' \times ')
            # Un numero accanto a un altro numero, o a una frazione di due numeri, non è un prodotto (regola 9k di main.c):
            # 1\,000 si legge mille e 3\frac{1}{2} tre e mezzo, e il programma rifiuta la scrittura perché ha due letture.
            # Il segno si sceglie lo stesso, così lo stesso seme dà ancora gli stessi sistemi.
            if right[0].isdigit() or '(' in right[:6] or right[0] == '.' or (left[-1].isdigit() and NUMBER_FRACTION.match(right)):
                glue = r' \cdot '
            return left + glue + right, 1
        if kind == '/':
            return r'\frac{%s}{%s}' % (self.show(node[1]), self.show(node[2])), 3
        if kind == '^':
            power = str(node[2]) if 0 <= node[2] <= 9 and self.pick(True, False) else '{%d}' % node[2]
            return self.show(node[1], 3) + '^' + power, 2
        if kind == 'sqrt':
            return r'\sqrt{%s}' % self.show(node[1]), 3
        if kind == 'exp':
            if self.pick(True, True, False):
                return 'e^{%s}' % self.show(node[1]), 2
            return r'\exp' + self.brackets(self.show(node[1])), 2
        return '\\' + node[1] + self.brackets(self.show(node[2])), 2

    # ------------------------------------------------------------------------------------------------------- dichiarazioni
    def typed(self, pairs, wrap):
        """names : tipo, con i nomi vicini dello stesso tipo messi insieme."""
        out, i = [], 0
        while i < len(pairs):
            j = i + 1
            while j < len(pairs) and pairs[j][1] == pairs[i][1] and self.pick(True, True, False):
                j += 1
            out.append('%s \\colon %s' % (', '.join(self.path(n) for n, _ in pairs[i:j]), wrap(pairs[i][1])))
            i = j
        return ', '.join(out)

    @staticmethod
    def unit(text):
        return '1' if text == '1' else r'\mathrm{%s}' % text

    @staticmethod
    def class_name(text):
        return r'\operatorname{%s}' % text

    def relation(self, condition):
        back = {v: k for k, v in RELATIONS.items()}
        return '%s %s %s' % (self.show(condition[0]), back[condition[1]], self.show(condition[2]))

    def equation(self, pair):
        """Il testo di un'uguaglianza."""
        return '%s = %s' % (self.show(pair[0]), self.show(pair[1]))

    def part(self, part):
        """Il testo di un componente con i suoi argomenti."""
        args = list(part.args)
        if self.shuffle:
            self.rng.shuffle(args)
        text = ', '.join('%s = %s' % (self.path(n), self.show(v)) for n, v in args)
        return self.path(part.name) + ('(%s)' % text if args else '')

    def body(self, klass):
        """Le sezioni di una classe, di un frammento o del sistema, senza i fenomeni; a caso nell'ordine e nel raggruppamento."""
        sections = []

        def lists(word, entries, show):
            entries = list(entries)
            while entries:
                size = self.pick(len(entries), len(entries), 1, 2) if self.rng else len(entries)
                sections.append(r'\mathbf{%s}\ %s' % (word, ', '.join(show(x) for x in entries[:size])))
                entries = entries[size:]
        if klass.ports:
            sections.append(r'\mathbf{ports}\ ' + self.typed(klass.ports, self.class_name))
        if getattr(klass, 'params', None) and not klass.name:
            sections.append(r'\mathbf{parameters}\ ' + self.typed([(p.name, p.unit) for p in klass.params], self.unit))
        if klass.variables:
            sections.append(r'\mathbf{variables}\ ' + self.typed(klass.variables, self.unit))
        # l'ordine delle leggi le numera: non si mescola, qui non importa ma il testo resta quello dato
        lists('laws', klass.laws, self.equation)
        lists('requires', klass.requires, self.relation)
        lists('valid', klass.valid, self.relation)
        parts = list(getattr(klass, 'parts', []))
        if self.shuffle:
            self.rng.shuffle(parts)
        while parts:
            same = [p for p in parts if p.cls == parts[0].cls] if self.pick(False, True) else parts[:1]
            sections.append(self.class_name(parts[0].cls) + r'\ ' + ', '.join(self.part(p) for p in same))
            parts = [p for p in parts if not any(p is q for q in same)]
        for names in getattr(klass, 'connects', []):
            names = list(names)
            if self.shuffle:
                self.rng.shuffle(names)
            sections.append(r'\mathbf{connect}\ ' + ', '.join(self.path(n) for n in names))
        lists('model', getattr(klass, 'model', []),
              lambda x: '%s = %s' % (self.path(x[0]), r'\mathbf{none}' if x[1] is None else self.path(x[1])))
        lists('initially', getattr(klass, 'initially', []), self.equation)
        if self.shuffle:
            self.rng.shuffle(sections)
        return sections

    def klass(self, klass):
        """Il testo di una classe."""
        out = r'\mathbf{class}\ ' + self.class_name(klass.name)
        if klass.params:
            out += '(%s)' % ', '.join(
                self.path(p.name) + ('(t)' if p.timed else '') + r' \colon ' + self.unit(p.unit)
                + ('' if p.default is None else ' = ' + self.show(p.default)) for p in klass.params)
        pieces = [out + (r'\ \mathbf{extends}\ %s;' % self.class_name(klass.base) if klass.base else '')]
        pieces += [s + ';' for s in self.body(klass)]
        for phenomenon in klass.phenomena:
            pieces.append(r'\mathbf{phenomenon}\ ' + self.path(phenomenon.name) + (r'\ \mathbf{optional}' if phenomenon.optional else ''))
            for fragment in phenomenon.fragments:
                head = r'\mathbf{fragment}\ ' + self.path(fragment.name)
                if fragment.approximates:
                    head += r'\ \mathbf{approximates}\ ' + ', '.join(map(self.path, fragment.approximates))
                if fragment.needs:
                    head += r'\ \mathbf{needs}\ ' + ', '.join(map(self.path, fragment.needs))
                pieces.append(head + r' \colon ' + r'\ '.join(s + ';' for s in self.body(fragment)))
        return r'\ '.join(pieces) + r'\ \mathbf{end};'

    def item(self, item):
        """Il testo di un item intero: classi di porte, classi, sistema, domande."""
        pieces = []
        for name, variables in item.ports:
            pieces.append(r'\mathbf{port}\ %s(%s);' % (self.class_name(name), ', '.join(
                (r'\mathbf{flow}\ ' if flow else '') + self.path(n) + r' \colon ' + self.unit(u) for n, u, flow in variables)))
        pieces += [self.klass(k) for k in item.classes]
        pieces += [r'\mathbf{system}\ ' + r'\ '.join(s + ';' for s in self.body(item.system))]
        if item.goal == 'find':
            asked = [text or self.show(node) for node, text in item.asked]
        else:
            asked = [text or self.relation(node) for node, text in item.asked]
        goal = r'\mathbf{%s}\ %s' % (item.goal, ', '.join(asked))
        if item.within is not None:
            goal += r'\ \mathbf{within}\ ' + self.show(item.within)
        return r'\ '.join(pieces + [goal])


# ======================================================================================================================
# 12. IL GENERATORE
# ======================================================================================================================
#
# Un sistema nasce come rete: per ogni dominio (E elettrico, M moto su una retta, R rotazione, H calore, F liquidi) alcuni
# nodi; ogni porta di ogni componente cade in un nodo scelto a caso, quindi la topologia è un multigrafo qualunque, con
# componenti in corto, in parallelo, isolati. Una classe composta è una rete con alcuni nodi esportati come porte, e può
# contenerne un'altra. P è il moto nel piano: una classe di porte con due potenziali e due flussi, e classi che la usano, dichiarate
# dall'item perché il catalogo non le ha. L'oracolo sceglie quali valori iniziali mancano e quali domande hanno una risposta; una parte dei
# sistemi resta apposta indeterminata o contraddittoria. Il giudizio non usa nulla di questo: rilegge il testo.

DOMAIN_PORT = {'E': 'Pin', 'M': 'Flange', 'R': 'Shaft', 'H': 'HeatPort', 'F': 'FluidPort', 'P': 'Planar'}
PLANAR = ('Planar', [('x', 'm', False), ('f', 'N', True), ('y', 'm', False), ('g', 'N', True)])


@dataclass
class Spec:
    """Che cosa sa il generatore di una classe: porte (nome -> dominio, con ? se si può lasciare staccata), parametri
    (nome, unità, segno: + positivo, * qualunque, ! diverso da zero, f funzione del tempo, ? facoltativo), grandezze da dare all'inizio."""
    cls: str
    ports: dict
    params: list
    stores: list = field(default_factory=list)     # (percorso, ordine)
    asks: list = field(default_factory=list)       # percorsi
    weight: float = 1.0
    turned: str = ''                               # variabili che cambiano segno scambiando le due porte
    klass: object = None                           # la Klass, se la dichiara l'item


SPECS = {
    'E': [Spec('Ground', {'p': 'E'}, [], [], [], 0.8),
          Spec('Resistor', {'p': 'E', 'n': 'E', 'h': 'H?'}, [('R', r'\Omega', '+')], [], ['v', 'i'], 4.5, 'v i'),
          Spec('Wire', {'p': 'E', 'n': 'E'}, [('R', r'\Omega', '?0')], [], ['i', 'v'], 0.5, 'v i'),
          Spec('Capacitor', {'p': 'E', 'n': 'E'}, [('C', 'F', '+')], [('v', 0)], ['v', 'i'], 2, 'v i'),
          Spec('Inductor', {'p': 'E', 'n': 'E'}, [('L', 'H', '+')], [('i', 0)], ['i', 'v'], 1.3, 'v i'),
          Spec('Battery', {'p': 'E', 'n': 'E'}, [('E', 'V', '*'), ('r', r'\Omega', '?0')], [], ['i', 'v'], 1),
          Spec('VoltageSource', {'p': 'E', 'n': 'E'}, [('V', 'V', 'f')], [], ['i', 'v'], 1.6),
          Spec('CurrentSource', {'p': 'E', 'n': 'E'}, [('I', 'A', 'f')], [], ['v', 'i'], 0.8)],
    'M': [Spec('Fixed', {'p': 'M'}, [('s_{0}', 'm', '?f')], [], ['p.f'], 1.2),
          Spec('Mass', {'p': 'M'}, [('m', 'kg', '+'), ('g', 'm/s^2', '?*')], [('s', 0), ('v', 0)], ['s', 'v', 'a', 'p.f'], 3),
          Spec('Spring', {'a': 'M', 'b': 'M'}, [('k', 'N/m', '+'), ('l_{0}', 'm', '?*')], [('x', 0)], ['x', 'f'], 2.5),
          Spec('Rod', {'a': 'M', 'b': 'M'}, [('l', 'm', '*'), ('k', 'N/m', '?0')], [], ['f', 'x'], 0.6),
          Spec('Damper', {'a': 'M', 'b': 'M', 'h': 'H?'}, [('c', r'N \cdot s/m', '+')], [('x', 0)], ['f', 'x'], 1.7, 'x f'),
          Spec('Force', {'p': 'M'}, [('F', 'N', 'f')], [], ['p.s'], 1.3)],
    'R': [Spec('FixedShaft', {'p': 'R'}, [(r'\theta_{0}', 'rad', '?f')], [], [r'p.\tau'], 0.8),
          Spec('Inertia', {'p': 'R'}, [('I', r'kg \cdot m^2', '+')], [(r'\theta', 0), (r'\omega', 0)],
               [r'\omega', r'\theta', r'\alpha', r'p.\tau'], 2.6),
          Spec('TorsionSpring', {'a': 'R', 'b': 'R'}, [(r'\kappa', r'N \cdot m', '+'), (r'\theta_{0}', 'rad', '?*')],
               [(r'\theta', 0)], [r'\theta', r'\tau'], 1.5),
          Spec('RotationalDamper', {'a': 'R', 'b': 'R'}, [('c', r'N \cdot m \cdot s', '+')], [(r'\theta', 0)],
               [r'\tau', r'\theta'], 1.5, r'\theta \tau'),
          Spec('Gear', {'a': 'R', 'b': 'R'}, [('r', '1', '!')], [], [r'a.\theta', r'b.\tau', r'a.\tau'], 1.2),
          Spec('Torque', {'p': 'R'}, [('M', r'N \cdot m', 'f')], [], [r'p.\theta'], 1.3)],
    'H': [Spec('ThermalBody', {'p': 'H'}, [('C', 'J/K', '+')], [('T', 0)], ['T', 'p.Q'], 2.5),
          Spec('ThermalConductor', {'a': 'H', 'b': 'H'}, [('G', 'W/K', '+')], [], ['P', 'a.T'], 2.5, 'P'),
          Spec('FixedTemperature', {'p': 'H'}, [('T_{0}', 'K', 'f')], [], ['p.Q'], 1.3),
          Spec('HeatSource', {'p': 'H'}, [('P', 'W', 'f')], [], ['p.T'], 0.8)],
    'F': [Spec('Reservoir', {'a': 'F'}, [('p_{0}', 'Pa', '?f')], [], ['a.q'], 1.1),
          Spec('Tank', {'a': 'F'}, [('A', 'm^2', '+'), (r'\rho', 'kg/m^3', '+'), ('g', 'm/s^2', '+')], [('h', 0)],
               ['h', 'a.p', 'a.q'], 2.2),
          Spec('Pipe', {'a': 'F', 'b': 'F'}, [('R', r'Pa \cdot s/m^3', '+')], [], ['q', 'a.p'], 2.6, 'q'),
          Spec('FlowSource', {'a': 'F'}, [('R_{V}', 'm^3/s', 'f')], [], ['a.p'], 0.9)],
}
SPECS['P'] = [
    Spec('Body', {'p': 'P'}, [('m', 'kg', '+')], [('p.x', 0), ('p.x', 1), ('p.y', 0), ('p.y', 1)], ['p.x', 'p.y', 'p.f'], 3, '', plain_class(
        'Body', 'm:kg', ports='p:Planar', laws='m*der(der(p.x)) = p.f; m*der(der(p.y)) = p.g', requires='m > 0')),
    Spec('Anchor', {'p': 'P'}, [('X', 'm', 'f'), ('Y', 'm', '*')], [], ['p.f', 'p.g'], 1, '', plain_class(
        'Anchor', 'X(t):m; Y:m', ports='p:Planar', laws='p.x = X; p.y = Y')),
    Spec('Elastic', {'a': 'P', 'b': 'P'}, [('k', 'N/m', '+')], [], ['a.f', 'b.g'], 2.5, '', plain_class(
        'Elastic', 'k:N/m', ports='a, b:Planar', requires='k > 0',
        laws='a.f = k*(a.x - b.x); a.g = k*(a.y - b.y); a.f + b.f = 0; a.g + b.g = 0')),
    Spec('Viscous', {'a': 'P', 'b': 'P'}, [('c', r'N \cdot s/m', '+')], [('a.x', 0), ('a.y', 0)], ['a.f', 'b.g'], 1.5, '', plain_class(
        'Viscous', r'c:N \cdot s/m', ports='a, b:Planar', requires='c > 0',
        laws='a.f = c*(der(a.x) - der(b.x)); a.g = c*(der(a.y) - der(b.y)); a.f + b.f = 0; a.g + b.g = 0')),
    Spec('Twist', {'p': 'P'}, [('q', r'N \cdot s/m', '*')], [('p.x', 0), ('p.y', 0)], ['p.f', 'p.g'], 1, '', plain_class(
        'Twist', r'q:N \cdot s/m', ports='p:Planar', laws='p.f = -q*der(p.y); p.g = q*der(p.x)'))]
BRIDGES = [Spec('Machine', {'p': 'E', 'n': 'E', 'b': 'R'}, [('k', r'V \cdot s', '!')], [], ['i', 'v', r'b.\tau']),
           Spec('Wheel', {'a': 'R', 'b': 'M'}, [('R', 'm', '+')], [], ['b.f', r'a.\tau']),
           Spec('Piston', {'a': 'F', 'b': 'M'}, [('A', 'm^2', '+')], [], ['b.f', 'a.q'])]

REAL = {r'\Omega': '1 4.7 10 22 47 100 220 1000 2200 10000', 'F': '1e-6 2.2e-6 1e-5 4.7e-5 1e-4 1e-3', 'H': '1e-3 0.01 0.022 0.1 0.5 1',
        'V': '1.5 5 9 12 24 230', 'A': '0.01 0.1 0.5 1 2', 'm': '0.01 0.05 0.1 0.2 0.5 1', 'N': '0.5 1 5 10 50',
        'kg': '0.1 0.25 0.5 1 2 10 80', 'm/s^2': '9.8 9.81 10 1.62', 'N/m': '10 50 100 200 1000', r'N \cdot s/m': '0.5 1 2 5 20',
        'rad': '0.5 1 2', r'kg \cdot m^2': '0.001 0.01 0.05 0.1 1', r'N \cdot m': '0.1 0.5 1 5 10', r'N \cdot m \cdot s': '0.01 0.05 0.1 1',
        '1': '2 3 0.5 5 10 1.5', 'J/K': '10 100 400 4190', 'W/K': '0.1 0.5 1 2 10', 'K': '273.15 290 293 300 350', 'W': '1 5 10 60 100',
        'Pa': '1000 5000 1e4 1e5', 'm^2': '0.01 0.05 0.1 0.5 1 2', 'kg/m^3': '1000 800 998', r'Pa \cdot s/m^3': '1e3 1e4 1e5 1e6',
        'm^3/s': '1e-4 1e-3 0.01', r'V \cdot s': '0.01 0.05 0.1 0.5 1', 'S': '1e-4 1e-3 0.01', 's': '0.01 0.1 1 10'}
TOY = [Q(x) for x in '1 1 1 2 2 2 3 3 4 5 6 8 10 12 1/2 1/2 3/2 1/3 1/4 5/2'.split()]


UNREAD = {'Pi', 'varsigma'}     # nomi che il documento ammette e il programma non legge: fuori dalle statistiche


class Names:
    """Nomi mai usati prima nello stesso ambito, di forme diverse."""

    def __init__(self, rng, taken=()):
        self.rng, self.taken = rng, set(taken) | {'e', 't'}

    def fresh(self, hint=''):
        """Un nome nuovo; hint elenca le lettere preferite."""
        letters = 'abcdfghijklmnopqrsuvwxyzABCDEFGHIJKLMNOPQRSUVWXYZ'
        while True:
            shape = self.rng.random()
            base = self.rng.choice(hint or letters)
            if shape < 0.35:
                name = base
            elif shape < 0.75:
                name = '%s_{%d}' % (base, self.rng.randint(0, 9))
            elif shape < 0.85:
                name = '%s_{%s}' % (base, self.rng.choice(('in', 'out', 'a', 'x1', '12', 'max')))
            elif shape < 0.93:
                name = '\\' + self.rng.choice(sorted(GREEK - {'hbar', 'ell'} - UNREAD))
            else:
                name = r'\mathit{%s}' % self.rng.choice(('load', 'motor', 'body', 'left', 'r2', 'tank1', 'V', 'max'))
            if name not in self.taken:
                self.taken.add(name)
                return name


def quantity(q, unit):
    factor, dims = unit_of(unit)
    return ('qty', Q(q) * factor, dims)


def product(*nodes):
    out = nodes[0]
    for node in nodes[1:]:
        out = ('*', out, node)
    return out


class Generator:
    """Un sistema a caso per ogni chiamata di make(); stesso seme, stessi sistemi."""

    def __init__(self, rng, profile='natural'):
        self.rng, self.profile = rng, profile

    # ------------------------------------------------------------------------------------------------------------- valori
    def number(self, unit, sign='+'):
        """Un valore in unità coerenti, piccolo o realistico."""
        if self.toy or unit not in REAL:
            value = self.rng.choice(TOY)
            if self.toy and unit == 'K':
                value += 300 if self.rng.random() < 0.7 else 0
        else:
            value = Q(self.rng.choice(REAL[unit].split()))
        if sign != '+' and self.rng.random() < 0.3:
            value = -value
        return value

    def constant(self, unit, sign='+'):
        """Un valore costante della dimensione data, ogni tanto scritto come somma, quoziente, radice, potenza o con pi greco."""
        node = quantity(self.number(unit, sign), unit)
        shape = self.rng.random()
        if shape < 0.04:
            return ('+', node, quantity(self.number(unit), unit))
        if shape < 0.07:
            return ('/', node, ('num', Q(self.rng.randint(2, 4))))
        if shape < 0.09:
            return product(('num', Q(self.rng.randint(2, 5))), node)
        if shape < 0.10 and node[1] > 0:
            return ('sqrt', ('qty', node[1] ** 2, tuple(2 * d for d in node[2])))
        if shape < 0.105 and node[1] > 0:
            return ('sqrt', ('qty', node[1], tuple(2 * d for d in node[2])))
        if shape < 0.11:
            return product(('pi',), node)
        if shape < 0.113:
            return product(('fn', self.rng.choice(('ln', 'tan')), ('num', Q(self.rng.randint(2, 5)))), node) if sign != '+' else node
        if shape < 0.12:
            return ('^', ('qty', 1 / node[1], tuple(-d for d in node[2])), -1)
        return node

    def time_function(self, unit):
        """Una funzione del tempo della dimensione data: costanti, rampe, esponenziali, seni e coseni, e loro prodotti."""
        rng = self.rng
        amplitude = quantity(self.number(unit, '*'), unit)
        rate = lambda: self.rng.choice(TOY) * (1 if self.toy else rng.choice((1, 1, 10, 100)))
        turn = lambda: ('qty', rate(), dimension('s^-1'))

        def argument():
            shape = rng.random()
            if shape < 0.6:
                return product(turn(), ('t',))
            if shape < 0.8:
                return ('/', ('t',), ('qty', 1 / rate(), dimension('s')))
            if shape < 0.9:
                return product(('num', Q(2)), ('pi',), turn(), ('t',))
            return product(('t',), turn())
        shape = rng.random()
        if shape < 0.27:
            return product(amplitude, ('fn', rng.choice(('sin', 'cos')), argument()))
        if shape < 0.50:
            return product(amplitude, ('exp', ('neg', argument())))
        if shape < 0.62:
            return product(amplitude, ('/', ('t',), ('qty', 1 / rate(), dimension('s'))))
        if shape < 0.72:
            return ('+', amplitude, product(quantity(self.number(unit, '*'), unit), ('fn', rng.choice(('sin', 'cos')), argument())))
        if shape < 0.80:
            return product(amplitude, ('-', ('num', Q(1)), ('exp', ('neg', argument()))))
        if shape < 0.86:
            return product(amplitude, ('exp', ('neg', argument())), ('fn', rng.choice(('sin', 'cos')), argument()))
        if shape < 0.91:
            return product(amplitude, ('^', ('/', ('t',), ('qty', 1 / rate(), dimension('s'))), 2))
        if shape < 0.95:
            return product(amplitude, ('^', ('fn', rng.choice(('sin', 'cos')), argument()), 2))
        if shape < 0.98:
            return product(amplitude, product(turn(), ('t',)), ('exp', ('neg', argument())))
        return product(amplitude, ('fn', rng.choice(('sin', 'cos')), ('+', argument(), ('num', self.rng.choice(TOY)))))

    def argument(self, unit, kind):
        """L'espressione di un parametro, o None per lasciarlo senza valore."""
        rng = self.rng
        if kind[0] == '?':
            if rng.random() < 0.5:
                return None
            kind = kind[1:]
            if kind == '0':
                return ('num', Q(0)) if rng.random() < 0.3 else self.valued(unit, '+')
        if kind == 'f' and rng.random() < self.moving:
            return self.time_function(unit)
        return self.valued(unit, kind if kind in '+!' else '*')

    def valued(self, unit, sign):
        """Un numero con la sua unità, oppure una lettera del sistema."""
        if self.rng.random() >= self.lettered:
            return self.constant(unit, sign)
        same = [p for p in self.letters if p.unit == unit]
        if same and self.rng.random() < 0.3:
            letter = self.rng.choice(same)
        else:
            letter = Param(self.names.fresh('RCLEVkmABcG'), unit)
            self.letters.append(letter)
        if sign == '+' and letter.name not in self.positive:
            self.positive.append(letter.name)
        if sign == '!' and letter.name not in self.nonzero:
            self.nonzero.append(letter.name)
        node = ('path', letter.name, 0)
        return node if self.rng.random() < 0.85 else product(('num', Q(self.rng.randint(2, 3))), node)

    # --------------------------------------------------------------------------------------------------------------- reti
    def network(self, names, size, domains, composites, root):
        """Una rete: lista di (nome, Spec, argomenti, {porta: nodo o None}) e i nodi usati."""
        rng = self.rng
        nodes = {d: max(1, round(size * rng.uniform(0.25, 0.8) / len(domains))) + 1 for d in domains}
        table = []
        for d in domains:
            table += [(s, s.weight) for s in SPECS[d] if root or rng.random() < 0.8 or s.weight > 2]
        table += [(s, 2.0) for s in BRIDGES if set(s.ports.values()) <= set(domains)]
        table += [(s, 5 if self.profile == 'classes' else 1.5) for s in self.own if {d for d in s.ports.values() if d[-1] != '?'} <= set(domains)]
        table += [(s, 3.0) for s in composites if {d[0] for d in s.ports.values()} <= set(domains)]
        chosen = rng.choices([s for s, _ in table], [w for _, w in table], k=size)
        for bridge in BRIDGES:
            if set(bridge.ports.values()) <= set(domains) and bridge not in chosen and rng.random() < 0.9:
                chosen.append(bridge)
        if root:
            ground = {'E': 'Ground', 'M': 'Fixed', 'R': 'FixedShaft', 'F': 'Reservoir', 'H': 'FixedTemperature', 'P': 'Anchor'}
            for d in domains:
                if rng.random() < (0.75 if d in 'E' else 0.4) and ground[d] not in [s.cls for s in chosen]:
                    chosen.append(next(s for s in SPECS[d] if s.cls == ground[d]))
        parts = []
        for spec in chosen:
            args = []
            for name, unit, kind in spec.params:
                value = self.argument(unit, kind)
                if value is not None:
                    args.append((name, value))
            where, heated = {}, 'H' in domains and rng.random() < 0.8
            for port, d in spec.ports.items():
                if d == 'H?':
                    if heated:
                        where[port] = ('H', rng.randrange(nodes['H']))
                    continue
                options = [('%s' % d, k) for k in range(nodes[d])]
                free = [n for n in options if n not in where.values()] or options
                where[port] = rng.choice(free if rng.random() < 0.95 else options)
                if rng.random() < 0.02:
                    where[port] = None
            hints = {'Resistor': 'Rr', 'Capacitor': 'Cc', 'Inductor': 'Ll', 'Mass': 'mM', 'Spring': 'k'}
            parts.append((names.fresh(hints.get(spec.cls, '') if rng.random() < 0.4 else ''), spec, args, where))
        return parts

    def wires(self, groups):
        """Per ogni nodo un insieme di connect che unisce le sue porte: un albero a caso, a volte con un contatto di troppo."""
        rng, out = self.rng, []
        for ports in groups:
            ports = list(ports)
            rng.shuffle(ports)
            i = 1
            while i < len(ports):
                take = min(len(ports) - i, rng.choice((1, 1, 2, 3)))
                out.append([ports[rng.randrange(i)]] + ports[i:i + take])
                i += take
            if len(ports) > 1 and rng.random() < 0.15:
                out.append(rng.sample(ports, 2))
        return out

    def composite(self, name, domains, inner):
        """Una classe composta e la sua Spec."""
        rng = self.rng
        based = 'E' in domains and rng.random() < 0.25
        names = Names(rng, ('p', 'n', 'v', 'i') if based else ())
        saved = self.names, self.lettered
        self.names, self.lettered = names, 0.0
        parts = self.network(names, rng.randint(1, 4), domains, inner, False)
        self.names, self.lettered = saved
        groups = collections.defaultdict(list)
        for part, spec, _, where in parts:
            for port, node in where.items():
                if node is not None:
                    groups[node].append(part + '.' + port)
        if not groups:
            return self.composite(name, domains, inner)
        used = sorted(groups)
        rng.shuffle(used)
        count = min(len(used), rng.choice((1, 2, 2, 2, 3)))
        klass, spec = Klass(name), Spec(name, {}, [])
        ends = [node for node in used if node[0] == 'E'][:2]
        if based and len(ends) == 2:
            klass.base = 'TwoPin'
            spec.asks += ['v', 'i']
            for port, node in zip('pn', ends):
                groups[node].append(port)
                spec.ports[port] = 'E'
            used = [node for node in used if node not in ends]
            count = min(len(used), rng.choice((0, 0, 1)))
        for node in used[:count] + (used[:1] if rng.random() < 0.05 else []):
            port = names.fresh('abpnxy')
            groups[node].append(port)
            klass.ports.append((port, DOMAIN_PORT[node[0]]))
            spec.ports[port] = node[0]
        for part, inside, args, _ in parts:
            kept = []
            for label, value in args:
                unit, kind = next((u, k) for n, u, k in inside.params if n == label)
                kind = kind.lstrip('?').replace('0', '+')
                if rng.random() < 0.35 and '\\mathrm' not in label:
                    param = Param(names.fresh('ABCGKRkq'), unit, kind == 'f')
                    if rng.random() < 0.3:
                        others = [p.name for p in klass.params if p.unit == unit and not p.timed]
                        param.default = product(('num', Q(2)), ('path', rng.choice(others), 0)) if others and rng.random() < 0.5 else value
                        spec.params.append((param.name, unit, '?' + kind))
                    else:
                        spec.params.append((param.name, unit, kind))
                    klass.params.append(param)
                    value = ('path', param.name, 0)
                    if rng.random() < 0.2:
                        value = product(('num', Q(2)), value)
                kept.append((label, value))
            klass.parts.append(Part(part, inside.cls, kept))
            spec.stores += [(part + '.' + p, k) for p, k in inside.stores]
            spec.asks += [part + '.' + p for p in inside.asks]
        klass.connects = self.wires(groups.values())
        spec.klass = klass
        if rng.random() < 0.15:
            declared = (SPECS['P'] if 'P' in domains else []) + self.own + inner
            probe = Item(ports=[PLANAR] if 'P' in domains else [], classes=[s.klass for s in declared] + [klass])
            self.new_law(klass, Library(probe), spec.asks, names)
        return spec

    def own_classes(self, domains):
        """Classi che l'item dichiara da sé, con leggi che il catalogo non ha."""
        rng, out = self.rng, []
        path = lambda text: ('path', text, 0)
        laws = lambda text: plain_equations(text)
        four = {'a': 'E', 'b': 'E', 'c': 'E', 'd': 'E'}
        pins = [(p, 'Pin') for p in 'abcd']
        made = []
        if 'E' in domains:
            made += [
                Spec('Leak', {'p': 'E', 'n': 'E'}, [('G', 'S', '+')], [], ['v', 'i'], 1, 'v i', Klass(
                    'Leak', [Param('G', 'S')], 'TwoPin', laws=laws('i = G*v'), requires=plain_conditions('G > 0'))),
                Spec('Transformer', four, [('n', '1', '!')], [], ['a.i', 'c.i'], 1, '', Klass(
                    'Transformer', [Param('n', '1')], None, pins, requires=plain_conditions('n != 0'),
                    laws=laws('a.v - b.v = n*(c.v - d.v); n*a.i + c.i = 0; a.i + b.i = 0; c.i + d.i = 0'))),
                Spec('Coupled', four, [('L', 'H', '+'), ('M', 'H', '*')], [('x', 0), ('y', 0)], ['x', 'y'], 1, '', Klass(
                    'Coupled', [Param('L', 'H'), Param('M', 'H')], None, pins, [('x', 'A'), ('y', 'A')],
                    laws('a.v - b.v = L*der(x) + M*der(y); c.v - d.v = M*der(x) + L*der(y); x = a.i; y = c.i; a.i + b.i = 0; c.i + d.i = 0'))),
                Spec('Amplifier', {'a': 'E', 'b': 'E'}, [('k', '1', '*')], [], ['b.v', 'b.i'], 1, '', Klass(
                    'Amplifier', [Param('k', '1')], None, pins[:2], laws=laws('a.i = 0; b.v = k*a.v'))),
                Spec('Filter', {'a': 'E', 'b': 'E'}, [('c', 's', '+')], [('x', 0)], ['x', 'b.i'], 1, '', Klass(
                    'Filter', [Param('c', 's')], None, pins[:2], [('x', 'V')], laws('c*der(x) = a.v - x; b.v = x; a.i = 0'),
                    requires=plain_conditions('c > 0'))),
                Spec('Coil', {'p': 'E', 'n': 'E'}, [('L', 'H', '+'), ('R', r'\Omega', '?0')], [('i', 0)], ['i', 'v'], 1, 'v i', Klass(
                    'Coil', [Param('L', 'H'), Param('R', r'\Omega')], 'TwoPin', requires=plain_conditions('L > 0'), phenomena=[
                        Phenomenon(r'\mathit{winding}', False, [
                            Fragment(r'\mathit{real}', laws=laws('v = L*der(i) + R*i'), requires=plain_conditions('R > 0')),
                            Fragment(r'\mathit{pure}', [r'\mathit{real}'], laws=laws('v = L*der(i)')),
                            Fragment(r'\mathit{short}', [r'\mathit{pure}'], laws=laws('v = 0'))])]))]
            turn = product(path('w'), ('t',))
            shape = rng.choice((('fn', 'sin', turn), ('fn', 'cos', turn), ('exp', ('neg', turn)), turn))
            made.append(Spec('Wave', {'p': 'E', 'n': 'E'}, [('A', 'V', '*'), ('w', 's^{-1}', '+')], [], ['i', 'v'], 1, '', Klass(
                'Wave', [Param('A', 'V'), Param('w', 's^{-1}')], 'TwoPin', laws=[(path('v'), product(path('A'), shape))])))
        if 'M' in domains:
            flanges = [('a', 'Flange'), ('b', 'Flange')]
            made += [
                Spec('Point', {'p': 'M'}, [('m', 'kg', '+')], [('p.s', 0), ('p.s', 1)], ['p.s', 'p.f'], 1, '', Klass(
                    'Point', [Param('m', 'kg')], None, [('p', 'Flange')], requires=plain_conditions('m > 0'),
                    laws=[(('*', path('m'), ('path', 'p.s', 2)), path('p.f'))])),
                Spec('Lever', {'a': 'M', 'b': 'M'}, [('r', '1', '!')], [], ['a.s', 'b.f'], 1, '', Klass(
                    'Lever', [Param('r', '1')], None, flanges, laws=laws('a.s = r*b.s; r*a.f + b.f = 0'),
                    requires=plain_conditions('r != 0'))),
                Spec('Bumper', {'a': 'M', 'b': 'M'}, [('k', 'N/m', '+'), ('c', r'N \cdot s/m', '+')], [('x', 0)], ['x', 'f'], 1, 'x f', Klass(
                    'Bumper', [Param('k', 'N/m'), Param('c', r'N \cdot s/m')], 'Link', laws=laws('f = k*x + c*der(x)'),
                    requires=plain_conditions('k > 0; c > 0')))]
        if 'E' in domains and 'H' in domains:
            made.append(Spec('Heater', {'p': 'E', 'n': 'E', 'w': 'H'}, [('R', r'\Omega', '+')], [], ['i', 'w.Q'], 1, 'v i', Klass(
                'Heater', [Param('R', r'\Omega')], 'TwoPin', [('w', 'HeatPort')], requires=plain_conditions('R > 0'),
                laws=laws('v = R*i; w.Q = -R*i**2'))))
        for spec in made:
            if rng.random() < 0.35:
                out.append(spec)
        layers = [d for d in domains if d in 'EM']
        if layers and rng.random() < (0.85 if self.profile == 'classes' else 0.4):
            out.insert(0, self.layered(rng.choice(layers)))
        out = out[:2]
        parents = [s for s in out if s.klass.base]
        if parents and rng.random() < 0.3:
            parent = rng.choice(parents)
            flow = product(path('v'), path('i')) if parent.klass.base == 'TwoPin' else product(path('f'), ('path', 'x', 1))
            out.append(Spec('Meter', parent.ports, parent.params + [('K_{9}', '1', '*')], parent.stores, parent.asks + ['P_{9}'], 1.5, '', Klass(
                'Meter', [Param('K_{9}', '1')], parent.cls, variables=[('P_{9}', 'W')],
                laws=[(path('P_{9}'), product(path('K_{9}'), flow))])))
        return out

    def layered(self, domain):
        """Un componente a due porte fatto di strati, ognuno un fenomeno con più frammenti: serve a provare la scelta del modello.

        Le tensioni (o le forze) degli strati si sommano. I frammenti mancano di un parametro, hanno una condizione falsa, chiedono
        un altro fenomeno o non sono confrontabili tra loro, secondo il caso: quale modello ne esca lo dice la sezione 6 del documento."""
        rng = self.rng
        path = lambda text, order=0: ('path', text, order)
        electric = domain == 'E'
        total, through, unit = ('v', path('i'), 'V') if electric else ('f', path('x'), 'N')
        rate = ('path', through[1], 1)
        menu = [('R', r'\Omega', through), ('L', 'H', rate), ('E', 'V', None)] if electric else \
               [('k', 'N/m', through), ('c', r'N \cdot s/m', rate), ('F', 'N', None)]
        klass = Klass('Layered', [], 'TwoPin' if electric else 'Link')
        spec = Spec('Layered', {'p': 'E', 'n': 'E', 'h': 'H?'} if electric else {'a': 'M', 'b': 'M', 'h': 'H?'}, [], [(through[1], 0)],
                    [through[1], total, 'P'], 1.5, '', klass)
        count = rng.choice((1, 2, 2))
        for j in range(1, count + 1):
            share, fragments = 'u_{%d}' % j, []
            spec.asks.append(share)
            for n, option in enumerate(rng.sample(menu + [None], rng.choice((2, 2, 3)))):
                needs = [w for w in ('H', 'W') if rng.random() < 0.15]
                before = [f.name for f in fragments]
                if n and rng.random() < 0.92:
                    before = [f for f in before[:-1] if rng.random() < 0.3] + before[-1:]
                else:
                    before = []
                fragment = Fragment('%s_{%d}' % ('ABC'[n], j), before, needs, [], [(share, unit)], [(path(share), ('num', Q(0)))])
                if option:
                    letter, letter_unit, factor = '%s_{%d}' % (option[0], j), option[1], option[2]
                    klass.params.append(Param(letter, letter_unit))
                    spec.params.append((letter, letter_unit, rng.choice(('+', '?0', '?0')) if factor else '*'))
                    fragment.laws = [(path(share), product(path(letter), factor) if factor else path(letter))]
                    fragment.requires = [(path(letter), '>', ('num', Q(0)))] if factor else []
                fragments.append(fragment)
            klass.phenomena.append(Phenomenon('Q_{%d}' % j, False, fragments))
        parts = [path('u_{%d}' % j) for j in range(1, count + 1)]
        klass.laws = [(path(total), parts[0] if count == 1 else ('+', parts[0], parts[1]))]
        power = lambda what: product(what, through if electric else rate)
        heat = [('S', product(path('K'), power(parts[-1]))), ('T', power(parts[-1])), ('N', None)]
        heat = heat[rng.choice((0, 0, 0, 1)):rng.choice((2, 2, 3))]
        fragments = [Fragment(name, [heat[n - 1][0]] if n else [], [], [('h', 'HeatPort')], [],
                              [(path('h.Q'), ('neg', law) if law else ('num', Q(0)))]) for n, (name, law) in enumerate(heat)]
        if heat[0][0] == 'S':
            klass.params.append(Param('K', '1'))
            spec.params.append(('K', '1', rng.choice(('?0', '?0', '+'))))
            fragments[0].requires = [(path('K'), '>', ('num', Q(0)))]
        rng.shuffle(fragments)
        klass.phenomena.append(Phenomenon('H', True, fragments))
        both = [p for p in klass.params if p.name in ('R_{1}', 'R_{2}', 'c_{1}', 'c_{2}')]
        if len(both) == 2 and rng.random() < 0.3:
            # una condizione che confronta due parametri: vale o no secondo i numeri dati
            first = next(f for p in klass.phenomena for f in p.fragments if both[0].name in paths_in(f.laws[0][1]))
            first.requires.append((path(both[0].name), '>', path(both[1].name)))
        klass.phenomena.append(Phenomenon('W', True, [
            Fragment('U', [], ['H'] if rng.random() < 0.5 else [], [], [('P', 'W')], [(path('P'), power(path(total)))])]))
        return spec

    # ------------------------------------------------------------------------------------------------------------- sistema
    def make(self):
        """Un Item con le sue condizioni iniziali e le sue domande. Le classi che il sistema non usa restano, a volte."""
        while True:
            item, stores, asks = self.skeleton()
            letters = {p.name: self.rng.choice(SMALL) for p in item.system.params}
            try:
                solved = Solved(item, letters)
                solved.prepare([])
            except Unknown:
                continue
            except Refused:
                if self.rng.random() < 0.03 and self.finish(item, None, stores, asks):
                    return item
                continue
            if solved.reduction.functions and self.rng.random() < 0.8:
                continue
            if self.finish(item, solved, stores, asks):
                return item

    def skeleton(self):
        """La rete, le classi e le lettere, senza condizioni iniziali e domande."""
        rng = self.rng
        if self.profile == 'letters' and rng.random() < 0.2:
            return self.signs_only()
        if rng.random() < 0.05:
            return self.equations_only()
        small = self.profile in ('small', 'letters', 'classes')
        self.toy = rng.random() < (0.85 if small else 0.55)
        self.moving = rng.choice((0.0, 0.0, 0.3, 0.8))
        self.lettered = 0.0 if self.profile != 'letters' and rng.random() < 0.9 else rng.choice((0.3, 0.6, 1.0))
        self.letters, self.positive, self.nonzero, self.own = [], [], [], []
        self.names = Names(rng)
        roll = rng.random()
        if self.profile == 'classes':
            domains = list(rng.choice(('EH', 'EH', 'MH', 'MH', 'E', 'M', 'ERH', 'FMH')))
        elif roll < 0.05:
            domains = ['P']
        elif roll < 0.40:
            domains = [rng.choice('EEEMMRHF')]
        elif roll < 0.85:
            domains = list(rng.choice(('ER', 'RM', 'FM', 'EH', 'EH', 'MH')))
        else:
            domains = list(rng.choice(('ERM', 'ERH', 'FMH', 'FMR', 'ERMF', 'EHM')))
        size = rng.choice((1, 2, 2, 3, 3, 4)) if small else rng.choice((2, 3, 3, 4, 4, 5, 5, 6, 7, 8, 10))
        size = max(size, len(domains))
        if self.profile == 'classes' or rng.random() < 0.25:
            self.own = self.own_classes(domains)
        composites, labels = [], ['Box', 'Stage', 'Cell', 'Module', 'Unit1', 'Net']
        rng.shuffle(labels)
        if rng.random() < 0.4:
            for depth in range(rng.choice((1, 1, 2, 2, 3))):
                inside = list(rng.sample(domains, min(len(domains), rng.choice((1, 1, 2)))))
                composites.append(self.composite(labels[depth], inside, composites))
        parts = self.network(self.names, size, domains, composites, True)
        item, groups, stores, asks = Item(), collections.defaultdict(list), [], []
        for name, spec, args, where in parts:
            item.system.parts.append(Part(name, spec.cls, args))
            for port, node in where.items():
                if node is not None:
                    groups[node].append(name + '.' + port)
            stores += [(name + '.' + p, k) for p, k in spec.stores]
            asks += [name + '.' + p for p in spec.asks]
        extra = [Part('', s.cls) for s in self.own + composites if rng.random() < 0.1]
        declared = (SPECS['P'] if 'P' in domains else []) + self.own + composites
        used = self.classes_used(item.system.parts + extra, declared)
        item.classes = [s.klass for s in declared if s.cls in used]
        item.ports = [PLANAR] if 'P' in domains else []
        item.system.connects = self.wires(groups.values())
        item.system.params = list(self.letters)
        zero = ('num', Q(0))
        item.system.requires = [(('path', n, 0), '>', zero) for n in self.positive]
        item.system.requires += [(('path', n, 0), '!=', zero) for n in self.nonzero if n not in self.positive]
        if self.letters and rng.random() < 0.05 and item.system.requires:
            item.system.requires.pop(rng.randrange(len(item.system.requires)))
        for unit in dict.fromkeys(p.unit for p in self.letters):      # non un insieme: l'ordine deve essere lo stesso a ogni esecuzione
            same = [p.name for p in self.letters if p.unit == unit]
            if len(same) > 1 and rng.random() < 0.3:
                item.system.requires.append((('path', same[0], 0), rng.choice(('<', '>', '!=')), ('path', same[1], 0)))
        if rng.random() < 0.08:
            self.new_law(item.system, Library(item), asks, self.names)
        if rng.random() < 0.12:
            self.choices(item)
        return item, stores, asks

    def equations_only(self):
        """Un sistema senza componenti: variabili e leggi lineari, in cascata o accoppiate, con qualche variabile senza derivata."""
        rng, item = self.rng, Item()
        self.toy, self.moving, self.lettered = True, 0.5, 0.5 if self.profile == 'letters' else 0.0
        self.letters, self.positive, self.nonzero, self.own = [], [], [], []
        self.names = Names(rng)
        unit, coupled = rng.choice(('m', 'V', 'K', 'A')), rng.random() < 0.3
        variables = [(self.names.fresh('xyzuvw'), rng.choice((0, 1, 1, 2))) for _ in range(rng.choice((1, 2, 2, 3)))]
        stores, zero = [], ('num', Q(0))
        for j, (name, order) in enumerate(variables):
            terms = [('path', name, order)]
            for k in range(order):
                rate = self.valued('s^{%d}' % (k - order), '+' if rng.random() < 0.8 else '*')
                terms.append(product(rate, ('path', name, k)))
                stores.append((name, k))
            for i, (other, _) in enumerate(variables):
                if i < j or coupled and i != j:
                    rate = self.valued('s^{%d}' % -order, '*') if order else ('num', self.number('1', '*'))
                    terms.append(product(rate, ('path', other, 0)))
            drive = coherent_unit(times(unit_of(unit)[1], dimension('s'), -order))
            terms.append(self.time_function(drive) if rng.random() < 0.6 else quantity(self.number(drive, '*'), drive))
            rng.shuffle(terms)
            cut = rng.randint(1, len(terms))
            sides = [zero, zero]
            for side, part in ((0, terms[:cut]), (1, terms[cut:])):
                for term in part:
                    sides[side] = term if sides[side] == zero else (rng.choice('+-'), sides[side], term)
            item.system.variables.append((name, unit))
            item.system.laws.append(tuple(sides))
        rng.shuffle(item.system.laws)
        item.system.params = list(self.letters)
        item.system.requires = [(('path', n, 0), '>', zero) for n in self.positive]
        return item, stores, [name for name, _ in variables]

    def signs_only(self):
        """Un sistema di sole leggi in cui la risposta dipende dal segno, o dal non annullarsi, di un'espressione nelle lettere.

        Le condizioni a volte lo decidono, direttamente o attraverso un'altra disuguaglianza, a volte no: allora non deve esserci risposta."""
        rng, item, zero = self.rng, Item(), ('num', Q(0))
        self.toy, self.moving, self.lettered = True, 0.0, 0.0
        self.letters, self.positive, self.nonzero, self.own = [], [], [], []
        self.names = Names(rng)
        a, b, c = [('path', self.names.fresh('abcdhkmrw'), 0) for _ in range(3)]
        number = lambda: ('num', Q(rng.randint(1, 4)))

        def form():
            return rng.choice((
                ('-', a, b), ('+', a, b), ('-', product(a, b), c), ('-', ('^', a, 2), product(number(), b)), ('+', ('^', a, 2), ('num', Q(1))),
                ('+', ('-', ('^', a, 2), product(a, b)), ('^', b, 2)), ('-', product(number(), a), b), ('+', ('-', a, b), c),
                ('-', a, number()), ('-', number(), a), product(a, b), ('^', ('-', a, b), 2), ('-', ('^', a, 2), ('^', b, 2))))
        value, second = form(), form()
        menu = [(a, '>', zero), (b, '>', zero), (c, '>', zero), (a, '>', b), (a, '!=', b), (a, '>=', b), (b, '<', a), (c, '>', b),
                (a, '>', number()), (b, '<', number()), (product(a, b), '>', c), (('^', a, 2), '>', product(('num', Q(4)), b)),
                (a, '<', zero), (value, '>', zero), (value, '!=', zero), (value, '>=', zero), (second, '>', zero), (('+', a, b), '=', c)]
        item.system.requires = rng.sample(menu, rng.choice((1, 2, 2, 3, 3)))
        self_name, per_second = self.names.fresh('xyzu'), ('qty', Q(1), dimension('s^-1'))
        x = lambda order=0: ('path', self_name, order)
        drive = number() if rng.random() < 0.6 else zero
        shape = rng.randrange(6)
        if shape < 2:
            laws = [(x(1), product(per_second, ('-', drive, product(value, x()))))]
        elif shape == 2:
            laws = [(product(value, x()), number())]
        elif shape == 3:
            laws = [(('+', x(2), product(value, per_second, x(1))), ('neg', product(second, ('^', per_second, 2), x())))]
        elif shape == 4:
            laws = [(x(), product(number(), ('exp', ('neg', product(value, per_second, ('t',))))))]
        else:
            laws = [(x(), rng.choice((('sqrt', value), ('/', number(), value))))]
        item.system.variables, item.system.laws = [(self_name, '1')], laws
        written = {p for l, r in laws for p in [*paths_in(l), *paths_in(r)]}
        written |= {p for l, _, r in item.system.requires for p in [*paths_in(l), *paths_in(r)]}
        self.letters = [Param(n[1], '1') for n in (a, b, c) if n[1] in written]
        item.system.params = list(self.letters)
        return item, [(self_name, k) for k in range(2)], [self_name]

    def choices(self, item):
        """Uno o due fenomeni scelti da chi scrive, con \\mathbf{model}: a volte un frammento che non è applicabile."""
        library, found = Library(item), []

        def visit(klass, path):
            for phenomenon in klass.phenomena:
                names = [f.name for f in phenomenon.fragments] + [None] * phenomenon.optional
                found.append((path + phenomenon.name, names))
            for part in klass.parts:
                visit(library.expand(part.cls), path + part.name + '.')
        visit(library.expand(''), '')
        for path, names in self.rng.sample(found, min(len(found), self.rng.choice((1, 1, 2)))):
            item.system.model.append((path, self.rng.choice(names)))

    def classes_used(self, parts, specs):
        """Le classi dell'item che servono a questi componenti, a qualunque profondità."""
        table, out = {s.cls: s for s in specs}, set()
        frontier = [p.cls for p in parts]
        while frontier:
            name = frontier.pop()
            if name in table and name not in out:
                out.add(name)
                frontier += [p.cls for p in table[name].klass.parts] + [table[name].klass.base]
        return out

    def new_law(self, klass, library, asks, names):
        """Una variabile in più nel corpo di una classe (o del sistema), con la sua legge: una combinazione di grandezze dei componenti,
        a volte con una funzione del tempo."""
        rng, table, whole = self.rng, collections.defaultdict(list), library.expand(klass.name)
        for path in asks:
            if path.split('.')[-1] != 'P':                 # dichiarata solo in un frammento facoltativo: una legge non può usarla
                table[library.find(whole, path)[1]].append(path)
        if not table:
            return
        unit, same = rng.choice(sorted(table.items()))
        name = names.fresh('UXYZ')
        if rng.random() < 0.2:
            # una grandezza calcolata con un quoziente, una radice o un logaritmo: può non avere valore a qualche istante
            one, x = ('num', Q(1)), ('path', rng.choice(same), 0)
            if unit != '1':
                x = ('/', x, ('qty', Q(rng.randint(1, 3)), unit_of(unit)[1]))
            shape = rng.choice((('/', one, x), ('^', x, -1), ('sqrt', x), ('fn', 'ln', x), ('fn', 'tan', x),
                                ('/', one, ('+', one, ('^', x, 2))), ('sqrt', ('+', one, ('^', x, 2))), ('fn', 'ln', ('+', one, ('^', x, 2)))))
            klass.variables.append((name, '1'))
            klass.laws.append((('path', name, 0), shape))
            asks.append(name)
            return
        left, right = ('path', rng.choice(same), 0), ('path', rng.choice(same), 0)
        if rng.random() < 0.4:
            left, right = product(('num', Q(rng.randint(2, 4))), left), self.time_function(unit)
        klass.variables.append((name, unit))
        klass.laws.append((('path', name, 0), (rng.choice('+-'), left, right)))
        asks.append(name)

    def finish(self, item, solved, stores, asks):
        """Condizioni iniziali e domande. solved è None se il sistema è già contraddittorio."""
        rng = self.rng
        library = Library(item)
        klass = library.expand('')
        unit = lambda path: library.find(klass, path)[1]
        if solved is not None:
            asks = [p for p in asks if p in solved.flat.active]
            stores = [(p, k) for p, k in stores if p in solved.flat.active]
        if not asks:
            return False
        conditions = []
        rng.shuffle(stores)
        lazy = rng.random() < 0.12
        for path, order in stores + [(p, 0) for p in rng.sample(asks, min(3, len(asks)))]:
            if solved is not None and path in solved.flat.given:
                continue
            if solved is not None:
                reduction = solved.reduction
                p = solved.start.replace(reduction.at_zero(reduction.settle(solved.evaluate(('path', path, order)), True)))
                known = reduction.algebra.is_constant(p)
                if known and rng.random() < 0.97 or not known and lazy and rng.random() < 0.5:
                    continue
                if not known and any(len(m) > 1 for m in p):
                    continue
            elif rng.random() < 0.5:
                continue
            text = unit(path)
            if order:
                text = coherent_unit(times(unit_of(text)[1], dimension('s'), -order))
            if rng.random() < 0.4 and text != 'K':
                value = ('num', Q(0))
            else:
                value = self.valued(text, '*') if self.letters and rng.random() < 0.3 else quantity(self.number(text, '*'), text)
            if self.letters and value[0] == 'path':
                item.system.params = list(self.letters)
            left = ('path', path, order)
            item.system.initially.append((left, value) if rng.random() < 0.95 else (value, left))
            conditions.append(path)
            if solved is not None:
                letters = {p.name: rng.choice(SMALL) for p in item.system.params}
                letters.update(solved.flat.letters)
                try:
                    solved = Solved(item, letters)
                except Refused:
                    solved = None
                except Unknown:
                    return False
            if not lazy and solved is not None and not solved.start.free:
                break
        item.system.params = list(self.letters)
        self.combine_conditions(item)
        self.numbers = [(p.name + '.' + n) for p in item.system.parts for n, v in p.args if not any_time(v)]
        wanted, tries = rng.choice((1, 1, 1, 2, 2, 3)), 0
        while len(item.asked) < wanted and tries < 12:
            tries += 1
            node = self.question(asks, unit, solved)
            if solved is not None:
                try:
                    solved.values([node])
                except Refused:
                    if rng.random() < 0.85:
                        continue
                except Unknown:
                    continue
            item.asked.append((node, ''))
        return bool(item.asked)

    def combine_conditions(self, item):
        """A volte una condizione iniziale su una differenza di due grandezze: le stesse informazioni, scritte in un altro modo."""
        plain = [k for k, (left, right) in enumerate(item.system.initially) if left[0] == 'path' and right[0] == 'qty']
        same = [(i, j) for i in plain for j in plain if i != j and item.system.initially[i][1][2] == item.system.initially[j][1][2]]
        if same and self.rng.random() < 0.15:
            i, j = self.rng.choice(same)
            (a, x), (b, y) = item.system.initially[i], item.system.initially[j]
            item.system.initially[j] = (('-', b, a), ('qty', y[1] - x[1], x[2]))

    def question(self, asks, unit, solved):
        """Una grandezza, a t, a un istante, all'infinito, una derivata, o una combinazione di due."""
        rng = self.rng
        instants = [Q(0), Q(1), Q(2), Q(1, 2), Q(3), Q(5)]
        norm = 1
        if solved is not None and solved.motions and max(m.norm for m in solved.motions):
            norm = max(m.norm for m in solved.motions)
        ten = Q(1)
        while ten * norm > 10:
            ten /= 10
        while ten * norm < 1 and ten < 10 ** 6:
            ten *= 10

        def leaf(path):
            shape = rng.random()
            order = 0 if rng.random() < 0.85 else rng.choice((1, 1, 2))
            if shape < 0.30:
                return ('path', path, order)
            if shape < 0.62:
                return ('at', path, order, ('t',))
            if shape < 0.82:
                return ('at', path, order, None)
            when = rng.choice(instants) * ten
            return ('at', path, order, ('num', Q(0)) if not when and rng.random() < 0.5 else ('qty', when, dimension('s')))
        first = rng.choice(asks)
        node, shape = leaf(first), rng.random()
        if shape < 0.66:
            return node
        same = [p for p in asks if unit(p) == unit(first)]
        if shape < 0.80:
            other = leaf(rng.choice(same))
            if other[2] == node[2]:
                return (rng.choice('+-'), node, other)
            return node
        if shape < 0.92:
            return product(node, leaf(rng.choice(asks)))
        if shape < 0.96:
            constant = [n for n in self.numbers if n.split('.')[0] == first.split('.')[0]] if rng.random() < 0.5 else []
            half = product(('num', Q(1, 2)), ('path', rng.choice(constant), 0)) if constant else ('num', Q(1, 2))
            return product(half, ('^', node, 2))
        return ('/', product(('num', Q(rng.randint(2, 5))), node), ('num', Q(rng.randint(2, 5))))


def generate(rng, profile):
    """Il testo di un sistema a caso."""
    item = Generator(rng, profile if profile != 'broken' else 'natural').make()
    if profile == 'broken':
        item = copy.deepcopy(item)     # le classi di serie sono condivise: senza copia il danno resterebbe nei sistemi seguenti
        for _ in range(rng.choice((1, 1, 2))):
            damage(item, rng)
    return Writer(rng).item(item)


def damage(item, rng):
    """Un errore plausibile. Può anche non cambiare nulla di importante: chi decide è sempre l'oracolo, sul testo."""
    system = item.system
    kind = rng.randrange(20)
    if kind == 0 and system.parts:
        part = rng.choice(system.parts)
        if part.args:
            i = rng.randrange(len(part.args))
            part.args[i] = (part.args[i][0], ('*', part.args[i][1], ('qty', Q(1), dimension(rng.choice(('m', 's', 'A', 'K'))))))
    elif kind == 1 and system.parts:
        part = rng.choice(system.parts)
        if part.args:
            part.args.pop(rng.randrange(len(part.args)))
    elif kind == 2 and system.parts:
        part = rng.choice(system.parts)
        if part.args:
            i = rng.randrange(len(part.args))
            part.args[i] = (part.args[i][0], ('neg', part.args[i][1]))
    elif kind == 3 and system.connects:
        system.connects.pop(rng.randrange(len(system.connects)))
    elif kind == 4 and len(system.connects) > 1:
        a, b = rng.sample(system.connects, 2)
        system.connects.append([rng.choice(a), rng.choice(b)])
    elif kind == 5 and system.initially:
        system.initially.pop(rng.randrange(len(system.initially)))
    elif kind == 6 and system.initially:
        left, right = rng.choice(system.initially)
        system.initially.append((left, ('+', right, ('qty', Q(1), PURE)) if right[0] == 'num' else ('*', ('num', Q(2)), right)))
    elif kind == 7 and system.parts:
        system.parts.append(replace(rng.choice(system.parts)))
    elif kind == 8 and system.parts:
        part = rng.choice(system.parts)
        if part.args:
            i = rng.randrange(len(part.args))
            part.args[i] = (part.args[i][0], ('num', Q(0)))
    elif kind == 9 and system.parts:
        gone = rng.choice(system.parts).name
        system.parts = [p for p in system.parts if p.name != gone]
        if rng.random() < 0.8:
            system.connects = [c for c in ([p for p in names if p.split('.')[0] != gone] for names in system.connects) if len(c) > 1]
            system.initially = [c for c in system.initially if gone not in [p.split('.')[0] for p in paths_in(c[0])]]
    elif kind == 10 and system.connects:
        names = rng.choice(system.connects)
        names[rng.randrange(len(names))] += '.v'
    elif kind == 11 and system.parts:
        # due sorgenti uguali o quasi sugli stessi nodi
        for part in system.parts:
            if part.cls in ('VoltageSource', 'Battery', 'Fixed', 'FixedTemperature', 'Reservoir', 'FixedShaft'):
                twin = replace(part, name='q_{77}')
                if rng.random() < 0.5 and twin.args:
                    twin.args = [(n, ('*', ('num', Q(rng.choice((1, 2)))), v)) for n, v in twin.args]
                system.parts.append(twin)
                for names in list(system.connects):
                    for name in names:
                        if name.split('.')[0] == part.name:
                            system.connects.append([name, 'q_{77}.' + name.split('.')[1]])
                break
    elif kind == 12 and system.initially:
        i = rng.randrange(len(system.initially))
        left, right = system.initially[i]
        system.initially[i] = (left, ('*', right, ('qty', Q(1), dimension(rng.choice(('m', 's', 'A', 'K'))))))
    elif kind == 13 and item.asked:
        i = rng.randrange(len(item.asked))
        extra = rng.choice((('qty', Q(1), dimension(rng.choice(('m', 's', 'A', 'K')))), ('path', 'q_{77}.v', 0)))
        item.asked[i] = (('+', item.asked[i][0], extra), '')
    elif kind == 14:
        library = Library(copy.deepcopy(item))
        choices = [(p.name + '.' + q.name, name) for p in system.parts for q in library.expand(p.cls).phenomena
                   for name in [f.name for f in q.fragments] + [None]]
        if choices:
            system.model.append(rng.choice(choices))
    elif kind in (15, 16):
        fragments = [(p, f) for k in item.classes for p in k.phenomena for f in p.fragments]
        if fragments:
            phenomenon, fragment = rng.choice(fragments)
            if kind == 15:
                other = rng.choice(phenomenon.fragments).name
                if other not in fragment.approximates:
                    fragment.approximates.append(other)
            elif fragment.laws:
                fragment.laws.pop()
    elif kind == 17 and len(system.connects) > 1:
        # porte di due reti qualsiasi: spesso di classi diverse
        a, b = rng.sample([n for names in system.connects for n in names], 2)
        if a != b:
            system.connects.append([a, b])
    elif kind == 18 and system.laws:
        left, right = rng.choice(system.laws)
        system.laws.append((right, left) if rng.random() < 0.5 else (left, ('*', ('num', Q(2)), right)))
    elif kind == 19 and item.classes:
        klass = rng.choice(item.classes)
        if klass.laws:
            klass.laws.pop(rng.randrange(len(klass.laws)))
        elif klass.connects:
            klass.connects.pop(rng.randrange(len(klass.connects)))


# ======================================================================================================================
# 13. LO STESSO SISTEMA SCRITTO IN UN ALTRO MODO
# ======================================================================================================================
#
# Ogni trasformazione prende un Item e ne restituisce uno che descrive lo stesso problema: le risposte devono avere lo stesso
# valore e il programma non può rispondere a uno e rifiutare l'altro. Non serve sapere la soluzione. Una trasformazione che non si
# applica a un sistema restituisce None. Le domande cambiano solo dove un nome o un verso cambia: chi gira un componente chiede
# l'opposto di ciò che ha cambiato segno, così il valore atteso resta proprio quello.

@dataclass
class Variant:
    """Un sistema equivalente: letters porta il nome di una lettera del primo in quello del secondo; se fixed non è None, le
    lettere sono state sostituite con quei numeri e le risposte vanno confrontate solo lì."""
    name: str
    item: object
    letters: dict = field(default_factory=dict)
    fixed: dict = None


def rebuild(node, leaf):
    """Copia un'espressione applicando leaf a ogni grandezza ('path' o 'at')."""
    if node[0] in ('path', 'at'):
        if node[0] == 'at' and node[3] is not None:
            node = node[:3] + (rebuild(node[3], leaf),)
        return leaf(node)
    if node[0] in ('num', 'unit', 'qty', 'pi', 't'):
        return node
    return node[:1] + tuple(rebuild(x, leaf) if isinstance(x, tuple) else x for x in node[1:])


def fold(node):
    """Unisce numeri e unità in un solo valore 'qty', così chi scrive può cambiare unità. Un prodotto che vale zero resta com'è: lo zero
    scritto da solo andrebbe bene per ogni grandezza."""
    if node[0] in ('path', 'at', 'num', 'qty', 'pi', 't'):
        return node
    if node[0] == 'unit':
        return ('qty', node[1], node[2])
    node = node[:1] + tuple(fold(x) if isinstance(x, tuple) else x for x in node[1:])
    if node[0] in '*/' and node[1][0] in ('num', 'qty') and node[2][0] in ('num', 'qty'):
        (a, da), (b, db) = [(x[1], x[2] if x[0] == 'qty' else PURE) for x in node[1:]]
        if node[0] == '*' or b:
            value = a * b if node[0] == '*' else a / b
            if value == 0:
                return node
            if 'qty' not in (node[1][0], node[2][0]):
                return ('num', value)
            return ('qty', value, times(da, db, 1 if node[0] == '*' else -1))
    if node[0] == 'neg' and node[1][0] in ('num', 'qty'):
        return node[1][:1] + (-node[1][1],) + node[1][2:]
    return node


def change_expressions(klass, change):
    """Applica change a tutte le espressioni di una classe, sul posto."""
    pair, relation = lambda x: (change(x[0]), change(x[1])), lambda x: (change(x[0]), x[1], change(x[2]))
    klass.laws, klass.initially = [pair(x) for x in klass.laws], [pair(x) for x in klass.initially]
    klass.requires, klass.valid = [relation(x) for x in klass.requires], [relation(x) for x in klass.valid]
    klass.parts = [Part(p.name, p.cls, [(n, change(v)) for n, v in p.args]) for p in klass.parts]
    klass.params = [replace(p, default=None if p.default is None else change(p.default)) for p in klass.params]
    for phenomenon in klass.phenomena:
        for fragment in phenomenon.fragments:
            fragment.laws = [pair(x) for x in fragment.laws]
            fragment.requires = [relation(x) for x in fragment.requires]
            fragment.valid = [relation(x) for x in fragment.valid]


def nodes_of(klass):
    """I nodi di un ambito: liste di porte unite dai connect."""
    parent = {}

    def top(x):
        while parent.setdefault(x, x) != x:
            x = parent[x]
        return x
    for names in klass.connects:
        for name in names:
            parent[top(name)] = top(names[0])
    groups = collections.defaultdict(list)
    for name in list(parent):
        groups[top(name)].append(name)
    return list(groups.values())


def other_units(item, rng):
    """Gli stessi valori in altre unità; il testo delle domande non cambia."""
    for klass in item.classes + [item.system]:
        change_expressions(klass, fold)
    return Variant('units', item)


def other_order(item, rng):
    """Gli stessi nodi con altri connect, tutto in un altro ordine, comprese le condizioni iniziali."""
    wire = Generator(rng).wires
    for klass in item.classes + [item.system]:
        klass.connects = wire(nodes_of(klass))
        for entries in (klass.parts, klass.initially, klass.requires, klass.params if not klass.name else []):
            rng.shuffle(entries)
    return Variant('order', item)


def other_names(item, rng):
    """Nomi nuovi per componenti, porte, parametri, variabili e classi dichiarati nel testo."""
    library, tables = Library(copy.deepcopy(item)), {}
    if any(k.base in [c.name for c in item.classes] for k in item.classes):
        return None
    for klass in item.classes + [item.system]:
        whole = library.expand(klass.name)
        body = [p.name for p in klass.params + klass.parts] + [n for n, _ in klass.ports + klass.variables]
        names = Names(rng, set(library.members(whole)) | {p.name for p in whole.phenomena} | set(body))
        tables[klass.name] = {n: names.fresh() for n in body}
    classes = dict(zip([k.name for k in item.classes], rng.sample(OTHER_CLASSES, len(item.classes))))

    def translate(klass, path):
        head, *rest = path.split('.')
        inner = next((library.expand(p.cls) for p in klass.parts if p.name == head), None)
        head = tables.get(klass.name, {}).get(head, head)
        return '.'.join([head] + ([translate(inner, '.'.join(rest))] if inner and rest else rest))
    old = {k.name: library.expand(k.name) for k in item.classes + [item.system]}
    for klass in item.classes + [item.system]:
        here = old[klass.name]
        change_expressions(klass, lambda e: rebuild(e, lambda x: x[:1] + (translate(here, x[1]),) + x[2:]))
        klass.connects = [[translate(here, n) for n in names] for names in klass.connects]
        table = tables[klass.name]
        klass.model = [(translate(here, p), c) for p, c in klass.model]
        klass.params = [replace(p, name=table[p.name]) for p in klass.params]
        klass.ports = [(table[n], c) for n, c in klass.ports]
        klass.variables = [(table[n], u) for n, u in klass.variables]
        klass.parts = [Part(table[p.name], classes.get(p.cls, p.cls), [(tables.get(p.cls, {}).get(n, n), v) for n, v in p.args])
                       for p in klass.parts]
    system = old['']
    item.asked = [(rebuild(e, lambda x: x[:1] + (translate(system, x[1]),) + x[2:]), '') for e, _ in item.asked]
    for klass in item.classes:
        klass.name = classes[klass.name]
    return Variant('names', item, {p.name: tables[''][p.name] for p in system.params})


def flattened(item, rng, only=None):
    """Senza classi composte: ogni componente composto (o solo quelli in only) è sostituito dal suo contenuto."""
    library, done = Library(item), False
    system = item.system
    while True:
        part = next((p for p in system.parts if library.expand(p.cls).parts and (only is None or p.name in only)), None)
        if part is None:
            break
        inner = library.expand(part.cls)
        groups = nodes_of(inner)
        exported = {n for n, _ in inner.ports}
        named = {n for names in inner.connects for n in names}
        used = [p for side in [e for e, _ in item.asked] + [s for pair in system.initially for s in pair]
                + [s for pair in system.laws for s in pair] + [s for c in system.requires for s in (c[0], c[2])] for p in paths_in(side)]
        if (inner.laws or inner.variables or inner.phenomena or inner.requires or exported - named
                or any(u.split('.')[0] == part.name and u.split('.')[1] in exported for u in used)):
            return None
        names = Names(rng, {n for k in [system] for n in [p.name for p in k.params + k.parts] + [n for n, _ in k.variables]})
        table = {p.name: names.fresh() for p in inner.parts}
        given = dict(part.args)
        values = {}
        for param in inner.params:
            value = given.get(param.name, param.default)
            if value is None and any(param.name in paths_in(v) for p in inner.parts for _, v in p.args):
                return None
            values[param.name] = value

        def value_of(x):
            """Un parametro del composto, con il valore dato; un valore predefinito può usare altri parametri."""
            value = values[x[1]]
            return value if x[1] in given else rebuild(value, value_of)
        system.parts = [p for p in system.parts if p is not part]
        system.parts += [Part(table[p.name], p.cls, [(n, rebuild(v, value_of)) for n, v in p.args]) for p in inner.parts]

        def move(path):
            head, *rest = path.split('.')
            return path if head != part.name else '.'.join([table[rest[0]]] + rest[1:])

        def moved(x):
            """Un nome del composto con il suo nuovo nome; un suo parametro con il valore dato."""
            head, _, rest = x[1].partition('.')
            if head == part.name and rest in values:
                if values[rest] is None:
                    raise Unknown('a parameter without a value')
                return value_of(('path', rest, 0))
            return x[:1] + (move(x[1]),) + x[2:]
        shift = lambda e: rebuild(e, moved)
        system.initially = [(shift(a), shift(b)) for a, b in system.initially]
        system.laws = [(shift(a), shift(b)) for a, b in system.laws]
        system.model = [(move(p), c) for p, c in system.model]
        item.asked = [(shift(e), '') for e, _ in item.asked]
        outer = nodes_of(system)
        joined = [[(part.name + '.' + n if '.' not in n else table[n.split('.')[0]] + '.' + n.split('.', 1)[1]) for n in g] for g in groups]
        system.connects = []
        whole = Klass(connects=[g for g in outer + joined if len(g) > 1])
        for group in nodes_of(whole):
            group = [n for n in group if not (n.split('.')[0] == part.name and n.split('.')[1] in exported)]
            if len(group) > 1:
                system.connects.append(group)
        done = True
    if not done:
        return None
    if only is None:
        item.classes = [k for k in item.classes if not k.parts]
    return Variant('flat', item)


def wrapped(item, rng):
    """Alcuni componenti del sistema chiusi in una classe nuova; le lettere che usano ne diventano parametri."""
    system = item.system
    if len(system.parts) < 2 or any(name.count('.') > 1 for names in system.connects for name in names):
        return None
    chosen = rng.sample(system.parts, rng.randint(1, min(4, len(system.parts) - 1)))
    inside = {p.name for p in chosen}
    library = Library(item)
    names = Names(rng, {p.name for p in system.params + system.parts} | {n for n, _ in system.variables})
    klass, shell = Klass('Wrapped'), names.fresh()
    letters = [p for p in system.params if any(p.name in paths_in(v) for part in chosen for _, v in part.args)]
    taken = inside | {p.name for p in letters}
    klass.params = [Param(p.name, p.unit) for p in letters]
    klass.parts = [p for p in system.parts if p.name in inside]
    system.connects, groups = [], nodes_of(system)
    for group in groups:
        mine = [n for n in group if n.split('.')[0] in inside]
        others = [n for n in group if n not in mine]
        if mine and others:
            port = Names(rng, taken).fresh('abpnxyz')
            taken.add(port)
            head, name = mine[0].split('.')
            cls = library.members(library.expand(next(p.cls for p in chosen if p.name == head)))[name][1]
            klass.ports.append((port, cls))
            mine.append(port)
            others.append(shell + '.' + port)
        for names_, target in ((mine, klass), (others, system)):
            if len(names_) > 1:
                target.connects.append(names_)
    move = lambda path: shell + '.' + path if path.split('.')[0] in inside else path
    shift = lambda e: rebuild(e, lambda x: x[:1] + (move(x[1]),) + x[2:])
    system.parts = [p for p in system.parts if p.name not in inside]
    system.parts.append(Part(shell, 'Wrapped', [(p.name, ('path', p.name, 0)) for p in letters]))
    system.initially = [(shift(a), shift(b)) for a, b in system.initially]
    system.laws = [(shift(a), shift(b)) for a, b in system.laws]
    system.model = [(move(p), c) for p, c in system.model]
    item.asked = [(shift(e), '') for e, _ in item.asked]
    item.classes.append(klass)
    return Variant('wrapped', item)


OTHER_CLASSES = ['Block', 'Part', 'Sub1', 'X', 'Device', 'Load', 'W2', 'Ab', 'Cell9', 'Kit', 'Zed', 'Outer', 'Inner', 'Half', 'Whole', 'Tool',
                 'Thing', 'Frame', 'Q1', 'Rig']

# classe -> (porta, porta, variabili che cambiano segno, parametri che cambiano segno)
TURNS = {'Resistor': ('p', 'n', 'v i', ''), 'Wire': ('p', 'n', 'v i', ''), 'Capacitor': ('p', 'n', 'v i', ''),
         'Inductor': ('p', 'n', 'v i', ''), 'Battery': ('p', 'n', 'v i', 'E'), 'VoltageSource': ('p', 'n', 'v i', 'V'),
         'CurrentSource': ('p', 'n', 'v i', 'I'), 'Machine': ('p', 'n', 'v i', 'k'), 'Spring': ('a', 'b', 'x f', 'l_{0}'),
         'Rod': ('a', 'b', 'x f', 'l'), 'Damper': ('a', 'b', 'x f', ''), 'TorsionSpring': ('a', 'b', r'\theta \tau', r'\theta_{0}'),
         'RotationalDamper': ('a', 'b', r'\theta \tau', ''), 'ThermalConductor': ('a', 'b', 'P', ''), 'Pipe': ('a', 'b', 'q', ''),
         'Gear': ('a', 'b', '', '')}


def turned(item, rng):
    """Un componente con due porte attaccato al contrario, con l'opposto delle grandezze che hanno un verso."""
    system = item.system
    options = [p for p in system.parts if p.cls in TURNS]
    if not options:
        return None
    for part in rng.sample(options, min(len(options), rng.choice((1, 2)))):
        first, second, odd, opposite = TURNS[part.cls]
        swap = {'%s.%s' % (part.name, first): '%s.%s' % (part.name, second), '%s.%s' % (part.name, second): '%s.%s' % (part.name, first)}
        signs = {'%s.%s' % (part.name, x) for x in (odd + ' ' + opposite).split()}

        def leaf(x):
            if x[1] in signs:
                return ('neg', x)
            if part.cls == 'Gear' and x[1] == part.name + '.r':
                return ('/', ('num', Q(1)), x)
            head, _, last = x[1].rpartition('.')
            return x[:1] + (swap[head] + '.' + last,) + x[2:] if head in swap else x
        change = lambda e: rebuild(e, leaf)
        system.connects = [[swap.get(n, n) for n in names] for names in system.connects]
        system.initially = [(change(a), change(b)) for a, b in system.initially]
        system.laws = [(change(a), change(b)) for a, b in system.laws]
        item.asked = [(change(e), '') for e, _ in item.asked]
        part.args = [(n, ('/', ('num', Q(1)), v) if part.cls == 'Gear' else ('neg', v) if n in opposite.split() else v) for n, v in part.args]
    return Variant('turned', item)


def with_numbers(item, rng):
    """Le lettere sostituite da numeri che rispettano le condizioni."""
    params = item.system.params
    if not params:
        return None
    try:
        letters = rng.choice([x for x in assignments(item, rng) if all(x.values())] or [None])
    except Unknown:
        letters = None
    if letters is None:
        return None
    units = {p.name: unit_of(p.unit)[1] for p in params}
    change = lambda e: rebuild(e, lambda x: ('qty', letters[x[1]], units[x[1]]) if x[1] in letters else x)
    change_expressions(item.system, change)
    item.system.requires, item.system.params = [], []
    item.asked = [(change(e), '') for e, _ in item.asked]
    return Variant('numbers', item, {}, letters)


TRANSFORMATIONS = [other_units, other_order, other_names, flattened, wrapped, turned, with_numbers]
FAITHFUL = [other_units, other_names]                                 # conservano anche gli errori di un testo sbagliato


def transform(change, item, seed):
    """La variante di un item, senza toccare l'originale; None se la trasformazione non si applica."""
    return change(copy.deepcopy(item), random.Random(seed))


def printed_values(outcome, item):
    """I valori stampati per le domande di un item letto dal testo."""
    return [read_value(v) for v in split_answer(outcome.text, [text for _, text in item.asked])]


def same_answers(item, outcome, variant, written, other, cases):
    """La prima differenza tra le risposte stampate per un sistema e per una sua variante, '' se non ce ne sono."""
    first, second = printed_values(outcome, item), printed_values(other, written)
    if variant.fixed is not None:
        cases = [(variant.fixed, cases[0][1])]
    with localcontext() as context:
        context.prec = DIGITS
        for letters, rows in cases:
            renamed = {variant.letters.get(n, n): v for n, v in letters.items()} if variant.fixed is None else {}
            for (_, text), a, b, row in zip(item.asked, first, second, rows):
                for instant in [r[0] for r in row]:
                    try:
                        (x, m), (y, n) = answer_value(a, letters, instant), answer_value(b, renamed, instant)
                    except Refused as error:
                        return '%s: %s' % (text, error)
                    if not close(x, y, max(m, n)):
                        return '%s = %.20g, in the variant %.20g, at t = %s%s' % (text, x, y, instant, ''.join(
                            ', %s = %s' % z for z in letters.items()))
    return ''


def equation_question(item, rng, letters):
    """Un'equazione del sistema appiattito e le grandezze che contiene, chieste tutte a t: (item, polinomio, nomi) o None.
    Le risposte devono soddisfare quell'equazione: la prova usa solo ciò che il programma ha stampato."""
    flat = Flat(item, letters)
    symbols = flat.algebra.symbols
    options = []
    for row, _ in flat.equations:
        atoms = sorted({symbols[k][1:] for m in row for k in m if symbols[k][0] == 'u'})
        if 1 < len(atoms) <= 6 and all(k <= 2 for _, k in atoms):
            options.append((row, atoms))
    if not options:
        return None
    row, atoms = rng.choice(options)
    asked = [(('at', name, k, ('t',)), '') for name, k in atoms]
    return read_item(Writer().item(replace(item, asked=asked))), row, atoms, flat


def residual(question, outcome, letters):
    """L'equazione con le risposte stampate: '' se vale a ogni istante provato."""
    item, row, atoms, flat = question
    values = printed_values(outcome, item)
    with localcontext() as context:
        context.prec = DIGITS
        for instant in (Q(0), Q(1, 7), Q(3, 2), Q(11)):
            known = {atom: answer_value(v, letters, instant) for atom, v in zip(atoms, values)}
            total, size = Decimal(0), Decimal(0)
            for monomial, c in row.items():
                term, extent = to_decimal(c), abs(to_decimal(c))
                for key in monomial:
                    symbol = flat.algebra.symbols[key]
                    if symbol[0] == 'u':
                        x, m = known[symbol[1:]]
                    elif symbol[0] == 'T':
                        x = m = to_decimal(instant)
                    elif symbol[0] == 'E':
                        x = m = to_decimal(symbol[1] * instant).exp()
                    else:
                        x, m = sin_cos(to_decimal(symbol[1] * instant), DIGITS)['SC'.index(symbol[0])], Decimal(1)
                    term, extent = term * x, extent * m
                total, size = total + term, max(size, extent)
            # le costanti irrazionali dell'equazione hanno CONSTANT_DIGITS cifre: la soglia resta sopra quell'errore
            if abs(total) > Decimal('1e-32') * size:
                return 'the printed values do not satisfy an equation of the system at t = %s: residual %.6g, terms %.6g' % (
                    instant, total, size)
    return ''


# ======================================================================================================================
# 14. IL SISTEMA PIÙ PICCOLO CHE FALLISCE ANCORA
# ======================================================================================================================

def without_part(item, name, join=False):
    """Il sistema senza un componente, None se una domanda lo nomina. Con join i suoi nodi diventano uno solo."""
    system = item.system
    if any(p.split('.')[0] == name for e, _ in item.asked for p in paths_in(e)):
        return None
    system.parts = [p for p in system.parts if p.name != name]
    mine = [[n for n in names if n.split('.')[0] != name] for names in nodes_of(system) if any(n.split('.')[0] == name for n in names)]
    system.connects = [c for c in ([n for n in names if n.split('.')[0] != name] for names in system.connects) if len(c) > 1]
    if join and len(mine) == 2 and mine[0] and mine[1]:
        system.connects.append([mine[0][0], mine[1][0]])
    elif join:
        return None
    keep = lambda *sides: not any(p.split('.')[0] == name for side in sides for p in paths_in(side))
    system.initially = [c for c in system.initially if keep(*c)]
    system.laws = [c for c in system.laws if keep(*c)]
    system.requires = [c for c in system.requires if keep(c[0], c[2])]
    system.model = [c for c in system.model if c[0].split('.')[0] != name]
    return item


def simpler_expressions(node, dims):
    """Espressioni più semplici con la stessa dimensione: un'unità, i pezzi di una somma, meno derivate, un altro istante."""
    if node[0] in ('qty', 'num'):
        for value in (Q(1), Q(2)):
            if abs(node[1]) > value or node[1].denominator > 1 or node[1] < 0:
                yield node[:1] + (value,) + node[2:]
        return
    if dims is not None and not any(True for _ in paths_in(node)):
        yield ('qty', Q(1), dims)
        if any_time(node):
            for text in (r'\sin(\mathrm{s^{-1}} t)', r'\cos(\mathrm{s^{-1}} t)', r'e^{-\mathrm{s^{-1}} t}', r'\frac{t}{\mathrm{s}}'):
                yield ('*', ('qty', Q(1), dims), Reader(text).sum())
    if node[0] in '+-':
        yield node[1]
        yield node[2]
    if node[0] == 'neg':
        yield node[1]
    if node[0] in ('path', 'at') and node[2]:
        yield node[:2] + (node[2] - 1,) + node[3:]
    if node[0] == 'at' and node[3] is not None and node[3] != ('t',):
        yield node[:3] + (('num', Q(0)),) if node[3] != ('num', Q(0)) else ('path', node[1], node[2])
        if node[3][0] != 'qty' or node[3][1] != 1:
            yield node[:3] + (('qty', Q(1), dimension('s')),)
    for i, child in enumerate(node[1:], 1):
        if isinstance(child, tuple) and node[0] not in ('path', 'at'):
            for smaller_child in simpler_expressions(child, None):
                yield node[:i] + (smaller_child,) + node[i + 1:]


def any_time(node):
    return node[0] == 't' or node[0] not in ('num', 'unit', 'qty', 'pi', 'path', 'at') and any(
        any_time(x) for x in node[1:] if isinstance(x, tuple))


def smaller(item):
    """Item più piccoli, dai tagli più grossi ai ritocchi. Possono essere sbagliati: chi li prova li scarta."""
    def edited(change, *args):
        fresh = copy.deepcopy(item)
        return change(fresh, *args)

    def cut(name, i):
        """Senza l'elemento i di una lista del sistema."""
        fresh = copy.deepcopy(item)
        getattr(fresh.system, name).pop(i)
        return fresh
    system = item.system
    if len(item.asked) > 1:
        for question in item.asked:
            yield replace(copy.deepcopy(item), asked=[question])
    names = [p.name for p in system.parts]
    half = len(names) // 2
    for group in ([names[:half], names[half:]] if half > 1 else []) + [[n] for n in names]:
        fresh = copy.deepcopy(item)
        for name in group:
            fresh = fresh and without_part(fresh, name)
        yield fresh
    for name in names:
        yield edited(without_part, name, True)
    for part in system.parts:
        try:
            variant = transform(lambda x, rng: flattened(x, rng, [part.name]), item, 0)
        except Unknown:
            variant = None
        yield variant and variant.item
    used, frontier = set(), [p.cls for p in system.parts]
    table = {k.name: k for k in item.classes}
    while frontier:
        name = frontier.pop()
        if name in table and name not in used:
            used.add(name)
            frontier += [p.cls for p in table[name].parts]
    if len(used) < len(item.classes):
        yield replace(copy.deepcopy(item), classes=[copy.deepcopy(k) for k in item.classes if k.name in used])
    for c, klass in enumerate(item.classes):
        for part in klass.parts:
            fresh = copy.deepcopy(item)
            target = fresh.classes[c]
            target.parts = [p for p in target.parts if p.name != part.name]
            target.connects = [n for n in ([x for x in names if x.split('.')[0] != part.name] for names in target.connects) if len(n) > 1]
            yield fresh
        for i in range(len(klass.connects)):
            fresh = copy.deepcopy(item)
            fresh.classes[c].connects.pop(i)
            yield fresh
        for i, port in enumerate(klass.ports):
            fresh = copy.deepcopy(item)
            target = fresh.classes[c]
            target.ports.pop(i)
            target.connects = [n for n in ([x for x in names if x != port[0]] for names in target.connects) if len(n) > 1]
            holders = [p.name for p in fresh.system.parts if p.cls == klass.name]
            fresh.system.connects = [n for n in ([x for x in names if x not in [h + '.' + port[0] for h in holders]]
                                                 for names in fresh.system.connects) if len(n) > 1]
            yield fresh
    for name in ('model', 'laws', 'variables', 'initially', 'connects', 'requires', 'params'):
        for i in range(len(getattr(system, name))):
            yield cut(name, i)
    for i, group in enumerate(system.connects):
        for j in range(len(group) if len(group) > 2 else 0):
            fresh = copy.deepcopy(item)
            fresh.system.connects[i].pop(j)
            yield fresh
    if system.params:
        for param in system.params:
            fresh = copy.deepcopy(item)
            value = ('qty', Q(1), unit_of(param.unit)[1])
            change = lambda e: rebuild(e, lambda x: value if x[1] == param.name else x)
            change_expressions(fresh.system, change)
            fresh.system.params = [p for p in fresh.system.params if p.name != param.name]
            fresh.system.requires = [c for c, old in zip(fresh.system.requires, system.requires)
                                     if param.name not in list(paths_in(old[0])) + list(paths_in(old[2]))]
            fresh.asked = [(change(e), t if change(e) == e else '') for e, t in fresh.asked]
            yield fresh
    for c, klass in enumerate(item.classes + [system]):
        for i, part in enumerate(klass.parts):
            for j, (label, value) in enumerate(part.args):
                try:
                    dims = unit_of(next(p.unit for p in Library(item).expand(part.cls).params if p.name == label))[1]
                except (Refused, StopIteration):
                    dims = None
                options = [None] + [fold(value)] * (fold(value) != value) + list(simpler_expressions(fold(value), dims))
                for option in options:
                    fresh = copy.deepcopy(item)
                    args = (fresh.classes + [fresh.system])[c].parts[i].args
                    if option is None:
                        args.pop(j)
                    else:
                        args[j] = (label, option)
                    yield fresh
        for i, param in enumerate(klass.params):
            if param.default is not None:
                fresh = copy.deepcopy(item)
                (fresh.classes + [fresh.system])[c].params[i].default = ('qty', Q(1), unit_of(param.unit)[1])
                if fold(param.default) != ('qty', Q(1), unit_of(param.unit)[1]):
                    yield fresh
    for i, (left, right) in enumerate(system.initially):
        options = [('num', Q(0))] * (right != ('num', Q(0)))
        options += list(simpler_expressions(fold(right), None)) if right != ('num', Q(0)) else []
        for option in options:
            fresh = copy.deepcopy(item)
            fresh.system.initially[i] = (left, option)
            yield fresh
    for i, (node, _) in enumerate(item.asked):
        for option in simpler_expressions(node, None):
            fresh = copy.deepcopy(item)
            fresh.asked[i] = (option, '')
            yield fresh
        if node[0] in '*/^':
            for child in node[1:]:
                if isinstance(child, tuple):
                    fresh = copy.deepcopy(item)
                    fresh.asked[i] = (child, '')
                    yield fresh


LETTERS_FOR = {'Resistor': 'r', 'Wire': 'w', 'Capacitor': 'c', 'Inductor': 'l', 'Battery': 'b', 'VoltageSource': 's', 'CurrentSource': 'j',
               'Ground': 'g', 'Mass': 'm', 'Spring': 'k', 'Rod': 'd', 'Damper': 'q', 'Force': 'f', 'Fixed': 'o', 'Inertia': 'i',
               'TorsionSpring': 'k', 'RotationalDamper': 'q', 'Gear': 'z', 'Torque': 'u', 'FixedShaft': 'o', 'Wheel': 'v',
               'ThermalBody': 'b', 'ThermalConductor': 'c', 'FixedTemperature': 'a', 'HeatSource': 'h', 'Tank': 't_{0}', 'Pipe': 'p',
               'Reservoir': 'a', 'FlowSource': 'f', 'Machine': 'm', 'Piston': 'x'}


def tidy(item):
    """Lo stesso sistema con nomi corti e regolari per i componenti del sistema, se bastano."""
    fresh = copy.deepcopy(item)
    system = fresh.system
    taken = {p.name for p in system.params} | {n for n, _ in system.variables}
    count = collections.Counter(LETTERS_FOR.get(p.cls, 'n')[0] for p in system.parts)
    seen, table = collections.Counter(), {}
    for part in system.parts:
        base = LETTERS_FOR.get(part.cls, 'n')[0]
        seen[base] += 1
        name = base if count[base] == 1 and base != 't' else '%s_{%d}' % (base, seen[base])
        while name in taken:
            name = '%s_{%d}' % (base, seen[base] + 10)
            seen[base] += 1
        taken.add(name)
        table[part.name] = name
    move = lambda path: '.'.join([table.get(path.split('.')[0], path.split('.')[0])] + path.split('.')[1:])
    shift = lambda e: rebuild(e, lambda x: x[:1] + (move(x[1]),) + x[2:])
    system.parts = [Part(table[p.name], p.cls, p.args) for p in system.parts]
    system.connects = [[move(n) for n in names] for names in system.connects]
    system.initially = [(shift(a), shift(b)) for a, b in system.initially]
    system.laws = [(shift(a), shift(b)) for a, b in system.laws]
    system.model = [(move(p), c) for p, c in system.model]
    fresh.asked = [(shift(e), '') for e, _ in fresh.asked]
    return fresh


def shrink(text, fails, budget=4000):
    """Il testo più piccolo trovato, provandone al più circa budget, per cui fails(lista di testi) indica ancora un fallimento.
    fails restituisce l'indice del primo testo che fallisce, o None."""
    item = read_item(text)
    while budget > 0:
        trials, texts = [], []
        for candidate in smaller(item):
            if candidate is None:
                continue
            if not all(any(True for _ in paths_in(e)) for e, _ in candidate.asked):
                continue
            try:
                written = Writer().item(candidate)
                read_item(written)
            except (Refused, Unknown, KeyError, IndexError):
                continue
            trials.append(candidate)
            texts.append(written)
        budget -= len(texts)
        which = fails(texts)
        if which is None:
            break
        item = trials[which]
        text = texts[which]
    try:
        short = Writer().item(tidy(item))
        if fails([short]) is not None:
            text = short
    except (Refused, Unknown):
        pass
    return text


# ======================================================================================================================
# 15. LE PROVE E IL RIASSUNTO
# ======================================================================================================================

PROFILES = ('natural', 'small', 'classes', 'letters', 'broken')
SHOWN = 3                      # quanti esempi rimpiccioliti per ogni motivo di errore


@dataclass
class Tally:
    """I conti di una serie di prove."""
    verdicts: collections.Counter = field(default_factory=collections.Counter)
    answerable: int = 0                                # sistemi che secondo l'oracolo hanno una risposta
    reasons: collections.Counter = field(default_factory=collections.Counter)      # perché ne sono stati rifiutati
    states: dict = field(default_factory=lambda: collections.defaultdict(collections.Counter))
    variants: dict = field(default_factory=lambda: collections.defaultdict(collections.Counter))
    checks: collections.Counter = field(default_factory=collections.Counter)
    findings: list = field(default_factory=list)      # (genere, titolo, testo, dettaglio, risposta stampata)
    examples: dict = field(default_factory=dict)       # motivo del rifiuto -> primo testo rifiutato e rifiuto stampato


def failing(program, kind, reason=''):
    """La prova per shrink: il primo testo con lo stesso genere di verdetto e lo stesso motivo."""
    def fails(texts):
        """L'indice del primo testo che sbaglia ancora, o None."""
        for i, (text, outcome) in enumerate(zip(texts, ask_program(program, texts))):
            if kind in ('refused', 'REASON') and (outcome.kind != 'refusal' or explain(outcome.text)[0] != reason):
                continue
            if kind in ('BUG', 'CLAIM') and outcome.kind == 'refusal':
                continue
            truth = find_truth(text)
            verdict = judge(text, outcome, truth)
            if kind == 'CLAIM':
                if verdict.kind == 'ok' and check_claims(truth, outcome):
                    return i
            elif verdict.kind == kind:
                return i
        return None
    return fails


def unstable(program, change, seed):
    """La prova per shrink di un sistema che riceve esiti diversi se scritto in altri modi: la sua trasformazione e l'ordine
    delle sezioni, con qualche seme."""
    def fails(texts):
        """L'indice del primo testo il cui esito dipende ancora da come è scritto, o None."""
        groups = []
        for i, text in enumerate(texts):
            written = [text]
            for k in range(6):
                rng = random.Random('%s %d' % (seed, k))
                try:
                    item = read_item(text)
                    variant = transform(change if k % 2 else other_order, item, '%s %d' % (seed, k))
                    written.append(Writer(rng).item(variant.item if variant else item))
                except (Refused, Unknown, KeyError):
                    pass
            groups.append(written)
        outcomes = iter(ask_program(program, [t for group in groups for t in group]))
        for i, group in enumerate(groups):
            kinds = [next(outcomes).kind for _ in group]
            if 'answer' in kinds and len(set(kinds)) > 1:
                truths = [find_truth(text).expected for text in group]
                if set(truths) == {'answer'}:
                    return i
        return None
    return fails


@contextlib.contextmanager
def guarded(tally, title, text, outcome):
    """Un errore di questo script su un sistema non deve cancellare una serie di ore: diventa un caso da guardare a mano."""
    try:
        yield
    except Exception as error:
        tally.checks['errors of this script'] += 1
        tally.findings.append(('SUSPECT', title, text, 'the script itself fails: %r' % error, outcome.text))


def study(program, texts, titles, tally, seed, variants):
    """Giudica un gruppo di sistemi e le loro varianti."""
    later = []
    for text, title, outcome in zip(texts, titles, ask_program(program, texts)):
        with guarded(tally, title, text, outcome):
            later += study_system(text, title, outcome, tally, seed, variants)
    for (kind, title, text, truth, outcome, extra, written), other in zip(later, ask_program(program, [x[-1] for x in later])):
        with guarded(tally, title, text + '\n' + written, other):
            if kind == 'equation':
                study_equation(title, written, other, extra, tally)
            else:
                study_variant(title, text, truth, outcome, extra, written, other, tally)


def study_system(text, title, outcome, tally, seed, variants):
    """Il verdetto su un sistema. Restituisce le prove da fare dopo: le sue varianti e un'equazione del modello."""
    truth = find_truth(text)
    verdict = judge(text, outcome, truth)
    if truth.item is not None and truth.item.system.params:
        tally.checks['assignments of letters'] += len(truth.tried)
    tally.verdicts[verdict.kind] += 1
    tally.states[min(verdict.states, 9)][verdict.kind] += 1
    tally.answerable += truth.expected == 'answer'
    if verdict.kind in ('refused', 'REASON') and truth.expected == 'answer':
        tally.reasons[verdict.reason] += 1
        tally.examples.setdefault(verdict.reason, (text, outcome.text))
    elif verdict.kind == 'REASON':
        tally.checks['right refusals with a false reason'] += 1
    if verdict.kind in ('BUG', 'REASON', 'SUSPECT'):
        tally.findings.append((verdict.kind, title, text, verdict.detail or verdict.reason, outcome.text))
    if verdict.kind == 'ok':
        claim = check_claims(truth, outcome)
        tally.checks['explanation lines'] += sum(1 for n in outcome.notes if ' would be ' in n or 'simpler model' in n)
        if claim:
            tally.findings.append(('CLAIM', title, text, claim, outcome.text))
    if truth.expected == 'unknown' or truth.item is None or verdict.kind == 'BUG':
        return []
    later, rng = [], random.Random('%s %s' % (seed, title))
    changes = FAITHFUL if truth.expected in ('read', 'connection', 'dimension', 'parameter') else TRANSFORMATIONS
    for change in rng.sample(changes, min(variants, len(changes))):
        try:
            variant = transform(change, truth.item, title)
            if variant:
                later.append(('variant', title, text, truth, outcome, variant, Writer(rng).item(variant.item)))
        except (Refused, Unknown):
            tally.checks['not transformed'] += 1
    if verdict.kind == 'ok' and variants:
        letters = truth.cases[-1][0]
        question = equation_question(truth.item, rng, letters)
        if question:
            later.append(('equation', title, text, truth, outcome, (question, letters), Writer().item(question[0])))
    return later


def study_equation(title, written, other, extra, tally):
    """Un'equazione del modello con i valori stampati dal programma: il residuo deve essere zero."""
    (question, letters) = extra
    if other.kind == 'answer':
        tally.checks['equations satisfied by the printed values'] += 1
        problem = residual(question, other, letters)
        if problem:
            tally.findings.append(('BUG', title, written, problem, other.text))


def study_variant(title, text, truth, outcome, extra, written, other, tally):
    """Lo stesso sistema scritto in un altro modo: stesso oracolo, stessa risposta, stesso esito."""
    renamed = [{extra.letters.get(n, n): v for n, v in x.items()} for x in truth.tried]
    fresh = find_truth(written, given=renamed if extra.fixed is None else None)
    verdict = judge(written, other, fresh)
    line = tally.variants[extra.name]
    if 'unknown' in (fresh.expected, truth.expected):
        line['oracle undecided'] += 1
        return
    if (fresh.expected == 'answer') != (truth.expected == 'answer') and extra.fixed is None:
        tally.findings.append(('SUSPECT', title, text, 'the oracle disagrees with itself on the variant %s: %s, %s %s' % (
            extra.name, truth.expected, fresh.expected, fresh.detail), written))
    elif verdict.kind == 'BUG':
        tally.findings.append(('BUG', title + ' ' + extra.name, written, verdict.detail, other.text))
        line['BUG'] += 1
    elif outcome.kind == other.kind == 'answer':
        problem = same_answers(truth.item, outcome, extra, fresh.item, other, truth.cases)
        line['BUG' if problem else 'same value'] += 1
        line['same text'] += extra.name == 'units' and outcome.text == other.text
        if problem:
            tally.findings.append(('BUG', title + ' ' + extra.name, text + '\n' + written, problem, other.text))
    elif outcome.kind == other.kind:
        line['both refused'] += 1
    elif extra.fixed is not None and outcome.kind != 'answer':
        line['answered with numbers only'] += 1
    elif fresh.expected == 'answer':
        line['UNSTABLE'] += 1
        tally.findings.append(('UNSTABLE', title + ' ' + extra.name, text + '\n' + written,
                               'the text: %s\nthe variant: %s' % (outcome.text[:300], other.text[:300]), other.text))


def report(tally, head, seconds):
    """Il riassunto come testo."""
    lines = list(head)
    lines += ['', 'verdicts: ' + ', '.join('%s %d' % x for x in tally.verdicts.most_common()), 'time: %.0f s' % seconds, '']
    lines += ['refusals of systems that have an answer (%d of %d):' % (sum(tally.reasons.values()), tally.answerable)]
    for reason, count in tally.reasons.most_common():
        lines.append('%6d  %5.2f%%  %s' % (count, 100 * count / max(1, tally.answerable), reason))
    lines += ['', 'by number of states (9 = 9 or more):']
    for states, line in sorted(tally.states.items()):
        lines.append('%4d  %s' % (states, ', '.join('%s %d' % x for x in sorted(line.items()))))
    lines += ['', 'the same system written in another way:']
    for name, line in sorted(tally.variants.items()):
        lines.append('  %-9s %s' % (name, ', '.join('%s %d' % x for x in sorted(line.items()))))
    lines += ['', 'other checks: ' + ', '.join('%s %d' % x for x in sorted(tally.checks.items()))]
    lines += ['', 'findings: ' + (', '.join('%s %d' % x for x in collections.Counter(f[0] for f in tally.findings).items()) or 'none')]
    return '\n'.join(lines) + '\n'


def run(program, count, seed, folder, profile, variants):
    """Genera, giudica, scrive il riassunto; poi rimpicciolisce, che con i sistemi grandi è la parte più lunga."""
    os.makedirs(folder, exist_ok=True)
    tally, before = Tally(), time.time()
    with open(os.path.join(folder, 'systems.txt'), 'w', encoding='utf-8') as systems:
        for at in range(0, count, 100):
            titles = ['%s %s %d' % (profile, seed, k) for k in range(at, min(count, at + 100))]
            texts = [generate(random.Random(title), profile) for title in titles]
            systems.write(''.join('# %s\n%s\n' % x for x in zip(titles, texts)))
            study(program, texts, titles, tally, seed, variants)
    head = ['profile %s, %d systems, seed %s, %d variants each' % (profile, count, seed, variants),
            'program: %s, sha1 %s' % (program, digest(program))]
    summary = report(tally, head, time.time() - before)
    with open(os.path.join(folder, 'report.txt'), 'w', encoding='utf-8') as out:
        out.write(summary)
    print(summary, end='', flush=True)
    with open(os.path.join(folder, 'findings.txt'), 'w', encoding='utf-8', buffering=1) as out:
        done = collections.Counter()
        for kind, title, text, detail, printed in tally.findings:
            label = kind, explain(detail)[0] if kind == 'REASON' else detail.split(':')[0][:20] if kind == 'SUSPECT' else title.split()[-1]
            done[label] += 1
            out.write('%s  # %s\n%s\n%s\n-> %s\n' % (kind, title, text, detail, printed))
            if done[label] <= SHOWN and kind in ('BUG', 'REASON', 'CLAIM', 'UNSTABLE'):
                out.write('smallest: %s\n' % smallest(program, kind, title, text, detail))
            out.write('\n')
        for reason, (text, printed) in tally.examples.items():
            out.write('refused: %s (%d)\n%s\n\n' % (reason, tally.reasons[reason], smallest(program, 'refused', '', text, printed)))
    return any(f[0] == 'BUG' for f in tally.findings)


def smallest(program, kind, title, text, detail):
    """Il sistema rimpicciolito di un errore trovato. Se il rimpicciolimento fallisce resta scritto il sistema intero."""
    try:
        if kind == 'UNSTABLE':
            change = next(c for c in TRANSFORMATIONS if transform_name(c) == title.split()[-1])
            return shrink(text.split('\n')[0], unstable(program, change, ' '.join(title.split()[:-1])))
        return shrink(text.split('\n')[-1], failing(program, kind, explain(detail)[0]), 1000 if kind == 'refused' else 4000)
    except Exception as error:
        return '(not shrunk: %r)' % error


def transform_name(change):
    return {other_units: 'units', other_order: 'order', other_names: 'names', flattened: 'flat', wrapped: 'wrapped',
            turned: 'turned', with_numbers: 'numbers'}[change]


def digest(path):
    with open(path, 'rb') as file:
        return hashlib.sha1(file.read()).hexdigest()


def read_file(path):
    """I sistemi di un file: (titolo, risposta attesa o '', testo)."""
    out, title, wanted = [], '', ''
    with open(path, encoding='utf-8') as file:
        for line in file:
            line = line.strip()
            if line.startswith('#'):
                title, _, wanted = line[1:].partition('|')
            elif line:
                out.append((title.strip(), wanted.strip(), line))
                title = wanted = ''
    return out


def check_expected(wanted, truth):
    """La risposta attesa, scritta a mano, contro l'oracolo: '' se vanno d'accordo o se l'oracolo non sa decidere."""
    if not wanted or truth.expected == 'unknown':
        return ''
    if wanted.startswith('refused'):
        kind = wanted.partition(':')[2].strip()
        if truth.expected == 'answer':
            return 'the oracle finds an answer'
        return '' if not kind or kind == truth.expected else 'the oracle says %s' % truth.expected
    if truth.expected != 'answer':
        return 'the oracle says %s: %s' % (truth.expected, truth.detail)
    try:
        return compare(truth, wanted)
    except Refused as error:
        return str(error)


def judge_file(program, path):
    """Giudica i sistemi di un file: una riga per sistema e i conti alla fine."""
    entries = read_file(path)
    count, bad = collections.Counter(), False
    for (title, wanted, text), outcome in zip(entries, ask_program(program, [e[2] for e in entries])):
        truth = find_truth(text)
        verdict = judge(text, outcome, truth)
        if verdict.kind == 'ok' and check_claims(truth, outcome):
            verdict.kind, verdict.detail = 'CLAIM', check_claims(truth, outcome)
        hand = check_expected(wanted, truth)
        count[verdict.kind] += 1
        bad |= verdict.kind == 'BUG' or bool(hand)
        print('%-8s %s' % (verdict.kind, title))
        if verdict.kind != 'ok':
            print('         oracle: %s%s' % (truth.expected, ' (%s)' % truth.detail if truth.detail else ''))
            print('         program: ' + outcome.text[:400])
            if verdict.kind in ('BUG', 'CLAIM'):
                print('         ' + verdict.detail[:600])
        if hand:
            print('         EXPECTED ANSWER IN THE FILE: ' + hand)
    print(', '.join('%s %d' % x for x in count.most_common()))
    return bad


def solve_file(path):
    """Solo l'oracolo: i valori con 30 cifre a ogni istante provato."""
    for title, _, text in read_file(path):
        print('#', title)
        truth = find_truth(text)
        if truth.expected != 'answer':
            print('  %s: %s' % (truth.expected, truth.detail))
            continue
        for letters, rows in truth.cases[:3]:
            for (_, question), row in zip(truth.item.asked, rows):
                for instant, value, _ in row:
                    print('  %s = %s  (coherent units, t = %s%s)' % (question, '%.30g' % value, instant, ''.join(
                        ', %s = %s' % x for x in letters.items())))
    return False


def catalogue_text(path):
    """Il catalogo del programma: le voci di phy_catalogue[] in main.c, una per riga. Ogni voce è una o più stringhe C
    adiacenti; i commenti si tolgono prima, perché possono contenere virgolette."""
    with open(path, encoding='utf-8') as file:
        source = file.read()
    body = source.split('static const char *const phy_catalogue[] = {', 1)[1].split('\n};', 1)[0]
    body = re.sub(r'/\*.*?\*/', '', body, flags=re.S)
    entries = ['']
    for token in re.finditer(r'"((?:[^"\\]|\\.)*)"|,', body):
        if token.group(0) == ',':
            entries.append('')
        else:
            entries[-1] += ast.literal_eval('"%s"' % token.group(1))     # le sequenze \\ e \n sono quelle del C
    return '\n'.join(entry for entry in entries if entry)


def check_catalogue(path):
    """Le classi del programma, lette dal suo testo, contro quelle scritte qui: legge per legge, nell'ordine."""
    item = Reader(catalogue_text(path)).declarations()
    problems = []
    mine = {k.name for k in CATALOGUE}
    unknown = [k.name for k in item.classes if k.name not in mine]
    if unknown:
        # Le classi che l'oracolo non modella (i sensori, gli attuatori) non sono un errore: non entrano nei sistemi generati.
        print('classes of the program that the oracle does not model: %s' % ', '.join(unknown))
    item.classes = [k for k in item.classes if k.name in mine]
    ports = [(name, [(plain_name(x.split(':')[0]), x.split(':')[1], k == 1) for k, x in enumerate((a, b))]) for name, a, b in CATALOGUE_PORTS]
    if item.ports != ports:
        problems.append('port classes: %s' % (item.ports,))
    if [k.name for k in item.classes] != [k.name for k in CATALOGUE]:
        problems.append('names of the classes: %s' % [k.name for k in item.classes])
    for theirs, mine in zip(item.classes, CATALOGUE):
        for part in ('params', 'base', 'ports', 'variables', 'laws', 'requires', 'valid', 'phenomena'):
            if canonical(getattr(theirs, part)) != canonical(getattr(mine, part)):
                problems.append('%s.%s: %s\n   here %s' % (mine.name, part, getattr(theirs, part), getattr(mine, part)))
    print('\n'.join(problems) or 'the catalogue here is the one of the program: %d classes, %d port classes' % (
        len(CATALOGUE), len(CATALOGUE_PORTS)))
    return bool(problems)


def canonical(x):
    """Una forma confrontabile: le unità per valore, il segno davanti a un prodotto, il resto com'è."""
    if isinstance(x, tuple) and x[:1] == ('*',) and x[1][0] == 'neg':
        x = ('neg', ('*', x[1][1], x[2]))
    if isinstance(x, (Param, Phenomenon, Fragment)):
        return tuple(canonical(getattr(x, f)) for f in x.__dataclass_fields__)
    if isinstance(x, (list, tuple)):
        return tuple(canonical(y) for y in x)
    if isinstance(x, str) and x and (x == '1' or re.fullmatch(r'[A-Za-z\\][A-Za-z\\^/0-9 ().-]*', x)):
        try:
            return unit_of(x)
        except Refused:
            return x
    return x


# Sistemi risolti a mano: la derivazione sta nella riga del titolo, in poche parole.
SELFTEST = r"""
# charge through 2 ohm: tau = 6 s | c.v(t) = 12\,\mathrm{V} - 12\,\mathrm{V} e^{-\frac{t}{6\,\mathrm{s}}}, c.v(\infty) = 12\,\mathrm{V}
\mathbf{system}\ \operatorname{VoltageSource}\ s(V = 12\,\mathrm{V});\ \operatorname{Resistor}\ r(R = 2\,\mathrm{\Omega});\ \operatorname{Capacitor}\ c(C = 3\,\mathrm{F});\ \mathbf{connect}\ s.p, r.p;\ \mathbf{connect}\ r.n, c.p;\ \mathbf{connect}\ c.n, s.n;\ \mathbf{initially}\ c.v = 0;\ \mathbf{find}\ c.v(t), c.v(\infty)
# double mode, m = k = 1, c = 2: s = (1 + t) e^{-t} | m.s = 1\,\mathrm{m} (1 + \frac{t}{1\,\mathrm{s}}) e^{-\frac{t}{1\,\mathrm{s}}}, m.s(\infty) = 0
\mathbf{system}\ \operatorname{Fixed}\ o;\ \operatorname{Mass}\ m(m = 1\,\mathrm{kg});\ \operatorname{Spring}\ k(k = 1\,\mathrm{N/m});\ \operatorname{Damper}\ q(c = 2\,\mathrm{kg/s});\ \mathbf{connect}\ o.p, k.a, q.a;\ \mathbf{connect}\ k.b, q.b, m.p;\ \mathbf{initially}\ m.s = 1\,\mathrm{m}, m.v = 0;\ \mathbf{find}\ m.s, m.s(\infty)
# resonance, m = k = 1, F = cos t: s = (t/2) sin t, no limit but a value at every instant | m.s(2\,\mathrm{s}) = 1\,\mathrm{m} \sin(2)
\mathbf{system}\ \operatorname{Fixed}\ o;\ \operatorname{Mass}\ m(m = 1\,\mathrm{kg});\ \operatorname{Spring}\ k(k = 1\,\mathrm{N/m});\ \operatorname{Force}\ f(F = 1\,\mathrm{N} \cos(1\,\mathrm{s^{-1}} t));\ \mathbf{connect}\ o.p, k.a;\ \mathbf{connect}\ k.b, m.p, f.p;\ \mathbf{initially}\ m.s = 0, m.v = 0;\ \mathbf{find}\ m.s(2\,\mathrm{s})
# two bodies exchange heat: the final temperature is the mean weighted with the capacities | x.T(\infty) = 320\,\mathrm{K}
\mathbf{system}\ \operatorname{ThermalBody}\ x(C = 20\,\mathrm{J/K}), y(C = 10\,\mathrm{J/K});\ \operatorname{ThermalConductor}\ g(G = 3\,\mathrm{W/K});\ \mathbf{connect}\ x.p, g.a;\ \mathbf{connect}\ g.b, y.p;\ \mathbf{initially}\ x.T = 300\,\mathrm{K}, y.T = 360\,\mathrm{K};\ \mathbf{find}\ x.T(\infty)
# motor at regime, torque k i = 3 N m, so i = 6 A and v = R i + k w: 24 = 12 + w/2 | i.\omega(\infty) = 24\,\mathrm{rad/s}
\mathbf{system}\ \operatorname{Battery}\ b(E = 24\,\mathrm{V}, r = 2\,\mathrm{\Omega});\ \operatorname{Machine}\ m(k = \frac{1}{2}\,\mathrm{V \cdot s});\ \operatorname{Inertia}\ i(I = 1\,\mathrm{kg \cdot m^2});\ \operatorname{Torque}\ u(M = -3\,\mathrm{N \cdot m});\ \mathbf{connect}\ b.p, m.p;\ \mathbf{connect}\ m.n, b.n;\ \mathbf{connect}\ m.b, i.p, u.p;\ \mathbf{initially}\ i.\omega = 0, i.\theta = 0;\ \mathbf{find}\ i.\omega(\infty)
# heat of a resistor is 2 i^2 = 2 * 9 W, all into the body: 18 t / 6 | b.T(4\,\mathrm{s}) = 312\,\mathrm{K}
\mathbf{system}\ \operatorname{CurrentSource}\ j(I = 3\,\mathrm{A});\ \operatorname{Resistor}\ r(R = 2\,\mathrm{\Omega});\ \operatorname{ThermalBody}\ b(C = 6\,\mathrm{J/K});\ \mathbf{connect}\ j.p, r.p;\ \mathbf{connect}\ j.n, r.n;\ \mathbf{connect}\ r.h, b.p;\ \mathbf{initially}\ b.T = 300\,\mathrm{K};\ \mathbf{find}\ b.T(4\,\mathrm{s})
# letters: divider | x.v = \frac{E B}{A + B}
\mathbf{system}\ \mathbf{parameters}\ E \colon \mathrm{V}, A, B \colon \mathrm{\Omega};\ \mathbf{requires}\ A > 0, B > 0;\ \operatorname{Battery}\ s(E = E);\ \operatorname{Resistor}\ y(R = A), x(R = B);\ \mathbf{connect}\ s.p, y.p;\ \mathbf{connect}\ y.n, x.p;\ \mathbf{connect}\ x.n, s.n;\ \mathbf{find}\ x.v
# two ideal batteries of 1 V and 2 V in parallel | refused: contradiction
\mathbf{system}\ \operatorname{Battery}\ a(E = 1\,\mathrm{V}), b(E = 2\,\mathrm{V});\ \mathbf{connect}\ a.p, b.p;\ \mathbf{connect}\ a.n, b.n;\ \mathbf{find}\ a.v
# two ideal batteries of 1 V in parallel: the voltage is known, the currents are not | refused: undetermined
\mathbf{system}\ \operatorname{Battery}\ a(E = 1\,\mathrm{V}), b(E = 1\,\mathrm{V});\ \mathbf{connect}\ a.p, b.p;\ \mathbf{connect}\ a.n, b.n;\ \mathbf{find}\ a.v, a.i
# an oscillation has no limit | refused: limit
\mathbf{system}\ \operatorname{Capacitor}\ c(C = 1\,\mathrm{F});\ \operatorname{Inductor}\ l(L = 1\,\mathrm{H});\ \mathbf{connect}\ c.p, l.p;\ \mathbf{connect}\ c.n, l.n;\ \mathbf{initially}\ c.v = 1\,\mathrm{V}, l.i = 0;\ \mathbf{find}\ c.v(\infty)
# capacitor across a battery: its initial voltage is not free | refused: initial
\mathbf{system}\ \operatorname{Battery}\ a(E = 5\,\mathrm{V});\ \operatorname{Capacitor}\ c(C = 1\,\mathrm{F});\ \mathbf{connect}\ a.p, c.p;\ \mathbf{connect}\ a.n, c.n;\ \mathbf{initially}\ c.v = 1\,\mathrm{V};\ \mathbf{find}\ c.v
# nothing determines the motion of a body without inertia: a value of the acceleration at the start says nothing later | refused: undetermined
\mathbf{system}\ \operatorname{Inertia}\ i(I = 1\,\mathrm{kg \cdot m^2});\ \mathbf{model}\ i.\mathit{inertia} = \mathit{static};\ \mathbf{initially}\ i.\alpha = 0;\ \mathbf{find}\ i.\alpha(t)
# the same at the start | i.\alpha(0) = 3\,\mathrm{s^{-2}}
\mathbf{system}\ \operatorname{Inertia}\ i(I = 1\,\mathrm{kg \cdot m^2});\ \mathbf{model}\ i.\mathit{inertia} = \mathit{static};\ \mathbf{initially}\ i.\alpha = 3\,\mathrm{s^{-2}};\ \mathbf{find}\ i.\alpha(0)
# the missing initial value counts for e^{-1000} | refused: undetermined
\mathbf{system}\ \operatorname{Fixed}\ o;\ \operatorname{Mass}\ m(m = 1\,\mathrm{kg});\ \operatorname{Damper}\ q(c = 1000\,\mathrm{kg/s});\ \mathbf{connect}\ o.p, q.a;\ \mathbf{connect}\ q.b, m.p;\ \mathbf{find}\ m.v(1\,\mathrm{s})
# the sign of the internal resistance is not given: which law holds is not decided | refused: undecided
\mathbf{system}\ \mathbf{parameters}\ r \colon \mathrm{\Omega};\ \operatorname{Battery}\ b(E = 2\,\mathrm{V}, r = r);\ \operatorname{Resistor}\ x(R = 1\,\mathrm{\Omega});\ \mathbf{connect}\ b.p, x.p;\ \mathbf{connect}\ b.n, x.n;\ \mathbf{find}\ x.i
# a law gives the second derivative of x, and at the start x, x', z, z' are zero: t^4 is a solution too | refused: undetermined
\mathbf{system}\ \mathbf{variables}\ x \colon \mathrm{m}, z \colon \mathrm{m/s^2};\ \mathbf{laws}\ z = \ddot{x};\ \mathbf{initially}\ x = 0, \dot{x} = 0, z = 0, \dot{z} = 0;\ \mathbf{find}\ x(t)
# the sixth derivative of a function that nothing determines | refused: undetermined
\mathbf{system}\ \mathbf{variables}\ x \colon \mathrm{m}, y \colon \mathrm{m/s^2}, z \colon \mathrm{m/s^4}, w \colon \mathrm{m/s^6};\ \mathbf{laws}\ y = \ddot{x}, z = \ddot{y}, w = \ddot{z};\ \mathbf{find}\ w
# the port of a fragment has the class of a component | refused: read
\mathbf{class}\ \operatorname{Odd}\ \mathbf{phenomenon}\ H\ \mathbf{fragment}\ A \colon \mathbf{ports}\ a \colon \operatorname{Resistor};\ \mathbf{laws}\ a.v = 0;\ \mathbf{end};\ \mathbf{system}\ \operatorname{Odd}\ x;\ \mathbf{find}\ x.a.v
# metres in place of seconds | refused: dimension
\mathbf{system}\ \operatorname{Battery}\ a(E = 5\,\mathrm{V});\ \operatorname{Capacitor}\ c(C = 1\,\mathrm{m});\ \mathbf{connect}\ a.p, c.p;\ \mathbf{connect}\ a.n, c.n;\ \mathbf{find}\ c.v
"""


def selftest():
    """L'oracolo contro risposte scritte a mano; poi ogni sistema contro sé stesso, scritto in tutti gli altri modi."""
    bad = 0
    lines = [line.strip() for line in SELFTEST.strip().split('\n')]
    for head, text in zip(lines[0::2], lines[1::2]):
        title, _, wanted = head[1:].partition('|')
        truth = find_truth(text)
        problem = check_expected(wanted.strip(), truth)
        for change in TRANSFORMATIONS if truth.item else []:
            for seed in range(4):
                variant = transform(change, truth.item, seed)
                if variant and not problem:
                    other = find_truth(Writer(random.Random(seed)).item(variant.item))
                    if truth.expected == 'undecided' and variant.fixed is not None:
                        continue               # un numero al posto della lettera decide quale legge vale
                    if other.expected != truth.expected:
                        problem = 'the variant %s is %s: %s' % (variant.name, other.expected, other.detail)
                    elif variant.fixed is None:
                        problem = same_rows(truth, other, variant)
        bad += bool(problem)
        print('%-4s %s%s' % ('BAD' if problem else 'ok', title.strip(), ': ' + problem if problem else ''))
    print('%d of %d systems with a wrong oracle' % (bad, len(lines) // 2))
    return bool(bad)


def same_rows(truth, other, variant):
    """I valori dell'oracolo per due scritture dello stesso sistema, ricalcolati con le stesse lettere."""
    nodes = [node for node, _ in other.item.asked]
    for letters, rows in truth.cases:
        fresh = Solved(other.item, {variant.letters.get(n, n): v for n, v in letters.items()}).values(nodes)
        for (_, text), row, again in zip(truth.item.asked, rows, fresh):
            for (instant, x, m), (_, y, n) in zip(row, again):
                if not close(x, y, max(m, n)):
                    return 'the variant %s has another value of %s at t = %s: %s, %s' % (variant.name, text, instant, x, y)
    return ''


# ======================================================================================================================
# 16. MISURE: QUANTO CRESCE IL LAVORO CON LA GRANDEZZA
# ======================================================================================================================

# Famiglie di sistemi di grandezza n. Ogni funzione riceve n e il modo di scrivere i parametri, e restituisce il testo:
#   'numbers'   numeri piccoli diversi tra loro;   'letters'   poche lettere ripetute;   'distinct'   una lettera per componente.

class Sketch:
    """Un sistema in costruzione, scritto direttamente come testo."""

    def __init__(self, style):
        self.style, self.letters, self.parts, self.wires, self.rest, self.count = style, {}, [], {}, [], 0

    def value(self, letter, i, number, unit):
        """Il valore di un parametro positivo: un numero, la lettera, o la lettera con l'indice."""
        if self.style == 'numbers':
            return r'%s\,\mathrm{%s}' % (number, unit)
        name = letter if self.style == 'letters' else r'%s_{%d}' % (letter, i)
        self.letters[name] = unit
        return name

    def part(self, cls, name, args='', **ports):
        """Un componente e i nodi a cui sono attaccate le sue porte."""
        self.parts.append(r'\operatorname{%s}\ %s%s;' % (cls, name, '(%s)' % args if args else ''))
        self.count += 1
        for port, node in ports.items():
            self.wires.setdefault(node, []).append('%s.%s' % (name, port))

    def text(self, question):
        """Il testo del sistema costruito finora, con una domanda."""
        head = [r'\mathbf{system}']
        if self.letters:
            head.append(r'\mathbf{parameters}\ %s;' % ', '.join(r'%s \colon \mathrm{%s}' % x for x in self.letters.items()))
            head.append(r'\mathbf{requires}\ %s;' % ', '.join(name + ' > 0' for name in self.letters))
        wires = [r'\mathbf{connect}\ %s;' % ', '.join(names) for names in self.wires.values() if len(names) > 1]
        return r'\ '.join(head + self.parts + wires + self.rest + [r'\mathbf{find}\ ' + question])


def bench_ladder(n, style):
    """n sezioni: una resistenza in serie e una verso il ritorno; la corrente nell'ultima."""
    s = Sketch(style)
    s.part('Battery', 'b', r'E = 12\,\mathrm{V}', p='0', n='g')
    for i in range(1, n + 1):
        s.part('Resistor', 'r_{%d}' % i, 'R = ' + s.value('A', i, i % 3 + 1, r'\Omega'), p=str(i - 1), n=str(i))
        s.part('Resistor', 'q_{%d}' % i, 'R = ' + s.value('B', i, i % 4 + 1, r'\Omega'), p=str(i), n='g')
    return s, 'q_{%d}.i' % n


def bench_mesh(n, style):
    """Una griglia di n per n nodi, con la batteria tra due angoli opposti; la sua corrente."""
    s = Sketch(style)
    s.part('Battery', 'b', r'E = 12\,\mathrm{V}', p='0 0', n='%d %d' % (n - 1, n - 1))
    for i in range(n):
        for j in range(n):
            for di, dj in ((0, 1), (1, 0)):
                if i + di < n and j + dj < n:
                    k = s.count
                    s.part('Resistor', 'r_{%d}' % k, 'R = ' + s.value('AB'[di], k, k % 5 + 1, r'\Omega'),
                           p='%d %d' % (i, j), n='%d %d' % (i + di, j + dj))
    return s, 'b.i'


def bench_graph(n, style):
    """n nodi in cerchio e altrettante corde scelte a caso; la corrente della batteria."""
    rng, s = random.Random('graph %d' % n), Sketch(style)
    s.part('Battery', 'b', r'E = 12\,\mathrm{V}', p='0', n=str(n // 2))
    for i in range(n):
        for a, b in ((i, (i + 1) % n), tuple(rng.sample(range(n), 2))):
            k = s.count
            s.part('Resistor', 'r_{%d}' % k, 'R = ' + s.value('A', k, k % 5 + 1, r'\Omega'), p=str(a), n=str(b))
    return s, 'b.i'


def hung(n, style, moving):
    """n masse appese una sotto l'altra con delle molle."""
    s = Sketch(style)
    s.part('Fixed', 'o', p='0')
    for i in range(1, n + 1):
        s.part('Spring', 'k_{%d}' % i, 'k = ' + s.value('K', i, i % 3 + 1, 'N/m'), a=str(i - 1), b=str(i))
        s.part('Mass', 'm_{%d}' % i, 'm = %s, g = %s' % (s.value('M', i, i % 2 + 1, 'kg'), r'10\,\mathrm{m/s^2}'), p=str(i))
        s.rest.append(r'\mathbf{initially}\ m_{%d}.s = 0, m_{%d}.v = 0;' % (i, i) if moving else
                      r'\mathbf{model}\ m_{%d}.\mathit{inertia} = \mathit{static};' % i)
    return s


def bench_hung(n, style):
    """Masse appese, a riposo: la posizione dell'ultima."""
    return hung(n, style, False), 'm_{%d}.s' % n


def bench_start(n, style):
    """Le stesse masse lasciate andare: l'accelerazione dell'ultima al primo istante, che non chiede i modi."""
    return hung(n, style, True), 'm_{%d}.a(0)' % n


def bench_moving(n, style):
    """Le stesse masse in moto: la posizione dell'ultima, che chiede i modi."""
    return hung(n, style, True), 'm_{%d}.s' % n


def bench_train(n, style):
    """n masse unite da aste rigide, tirate da una forza e frenate: un solo modo, qualunque sia n."""
    s = Sketch(style)
    s.part('Force', 'f', 'F = ' + s.value('F', 0, 6, 'N'), p='1')
    s.part('Fixed', 'o', p='0')
    s.part('Damper', 'd', 'c = ' + s.value('C', 0, 2, r'N \cdot s/m'), a='0', b='1')
    for i in range(1, n + 1):
        s.part('Mass', 'm_{%d}' % i, 'm = ' + s.value('M', i, i % 3 + 1, 'kg'), p=str(i))
        if i > 1:
            s.part('Rod', 'a_{%d}' % i, r'l = 1\,\mathrm{m}', a=str(i - 1), b=str(i))
    s.rest.append(r'\mathbf{initially}\ m_{1}.s = 0, m_{1}.v = 0;')
    return s, 'm_{%d}.v' % n


def bench_cells(n, style):
    """Un filo di n celle, ognuna una resistenza e un condensatore verso il ritorno: la tensione dell'ultima."""
    s = Sketch(style)
    s.part('Battery', 'b', r'E = 12\,\mathrm{V}', p='0', n='g')
    for i in range(1, n + 1):
        s.part('Resistor', 'r_{%d}' % i, 'R = ' + s.value('A', i, i % 3 + 1, r'\Omega'), p=str(i - 1), n=str(i))
        s.part('Capacitor', 'c_{%d}' % i, 'C = ' + s.value('C', i, i % 2 + 1, 'F'), p=str(i), n='g')
        s.rest.append(r'\mathbf{initially}\ c_{%d}.v = 0;' % i)
    return s, 'c_{%d}.v' % n


def bench_apart(n, style):
    """n circuiti separati, ognuno con il suo modo: la somma delle tensioni."""
    s = Sketch(style)
    for i in range(1, n + 1):
        s.part('Resistor', 'r_{%d}' % i, 'R = ' + s.value('A', i, i, r'\Omega'), p='p%d' % i, n='n%d' % i)
        s.part('Capacitor', 'c_{%d}' % i, 'C = ' + s.value('C', i, 1, 'F'), p='p%d' % i, n='n%d' % i)
        s.rest.append(r'\mathbf{initially}\ c_{%d}.v = 1\,\mathrm{V};' % i)
    return s, ' + '.join('c_{%d}.v' % i for i in range(1, n + 1))


SIZES = (1, 2, 3, 4, 5, 10, 20, 50, 100, 200, 400, 800)
FAMILIES = [
    ('ladder', bench_ladder, ('numbers', 'letters', 'distinct')), ('mesh', bench_mesh, ('numbers', 'letters')),
    ('graph', bench_graph, ('numbers', 'letters')), ('hung', bench_hung, ('numbers', 'letters', 'distinct')),
    ('start', bench_start, ('numbers', 'letters', 'distinct')), ('train', bench_train, ('numbers', 'letters', 'distinct')),
    ('apart', bench_apart, ('numbers', 'letters', 'distinct')), ('moving', bench_moving, ('numbers', 'letters')),
    ('cells', bench_cells, ('numbers', 'letters'))]
CHECKED = 60                   # fino a quanti componenti la risposta di una misura viene confrontata con l'oracolo


def one_measure(program, text, limit):
    """Una sola esecuzione con un solo sistema: (esito, secondi di processore, memoria massima in MB). limit in secondi di
    processore, perché la macchina può essere occupata da altri."""
    with tempfile.TemporaryDirectory() as folder, tempfile.TemporaryFile() as printed:
        path = os.path.join(folder, 'system.tex')
        with open(path, 'w') as out:
            out.write(document([text]))
        process = subprocess.Popen([program, '--physics', path], stdout=printed, stderr=subprocess.DEVNULL,
                                   preexec_fn=lambda: resource.setrlimit(resource.RLIMIT_CPU, (limit, limit + 5)))
        _, status, usage = os.wait4(process.pid, 0)
        process.returncode = status
        printed.seek(0)
        found = read_outcomes(printed.read().decode(errors='replace'), 1, 0)
    seconds = usage.ru_utime + usage.ru_stime
    # Il codice 1 dice solo che la voce non è risolta; un segnale, o un altro codice, che il programma è caduto.
    if os.WIFSIGNALED(status) or os.WEXITSTATUS(status) not in (0, 1) or not found:
        found = [Outcome('timeout' if seconds >= limit * 0.98 else 'crash', 'stopped by signal %d' % (status & 127) if status else '')]
    return found[0], seconds, usage.ru_maxrss / (1 << 20 if sys.platform == 'darwin' else 1 << 10)


def bench(program, limit):
    """La tabella delle misure, in Markdown. Ogni famiglia cresce fino al primo sistema senza risposta; poi, per bisezione e a meno di
    un decimo, si cerca la dimensione a cui si ferma."""
    print('program: %s, sha1 %s; at most %d s of processor time per system\n' % (program, digest(program), limit))
    print('| family | parameters | n | components | outcome | oracle | seconds | peak MB | arena KB | answer length |')
    print('|---|---|---|---|---|---|---|---|---|---|')

    def answered(name, make, style, n):
        """Misura il sistema di dimensione n, stampa la sua riga e dice se il programma ha risposto."""
        sketch, question = make(n, style)
        text = sketch.text(question)
        outcome, seconds, memory = one_measure(program, text, limit)
        arena = re.search(r'arena (\d+) KB', ' '.join(outcome.notes))
        checked = judge(text, outcome).kind if outcome.kind == 'answer' and sketch.count <= CHECKED else '-'
        label = explain(outcome.text)[0] if outcome.kind == 'refusal' else outcome.kind
        print('| %s | %s | %d | %d | %s | %s | %.3f | %.0f | %s | %d |' % (
            name, style, n, sketch.count, label, checked, seconds, memory, arena.group(1) if arena else '-', len(outcome.text)))
        sys.stdout.flush()
        return outcome.kind == 'answer'

    for name, make, styles in FAMILIES:
        for style in styles:
            last = 0
            for n in SIZES:
                if n < {'mesh': 2, 'graph': 4}.get(name, 1):
                    continue
                if not answered(name, make, style, n):
                    while last and n - last > max(1, last // 10):
                        middle = (last + n) // 2
                        last, n = (middle, n) if answered(name, make, style, middle) else (last, middle)
                    break
                last = n


def main():
    """Legge i comandi descritti in testa al file."""
    sys.setrecursionlimit(100000)       # una risposta con migliaia di termini è un albero profondo quanto i suoi termini
    arguments = sys.argv[1:]
    options = {'--profile': 'natural', '--variants': '2'}
    for name in options:
        if name in arguments:
            i = arguments.index(name)
            options[name] = arguments[i + 1]
            del arguments[i:i + 2]
    command, *rest = arguments or ['']
    if command == 'run' and len(rest) == 4 and options['--profile'] in PROFILES:
        return run(rest[0], int(rest[1]), rest[2], rest[3], options['--profile'], int(options['--variants']))
    if command == 'judge' and len(rest) == 2:
        return judge_file(*rest)
    if command == 'solve' and len(rest) == 1:
        return solve_file(rest[0])
    if command == 'catalogue' and len(rest) == 1:
        return check_catalogue(rest[0])
    if command == 'selftest' and not rest:
        return selftest()
    if command == 'bench' and len(rest) in (1, 2):
        return bench(rest[0], int(rest[1]) if rest[1:] else 60)
    print(__doc__.split('PROGRAM legge')[0])
    return 2


if __name__ == '__main__':
    sys.exit(main())
