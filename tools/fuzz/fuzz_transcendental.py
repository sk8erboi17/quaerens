#!/usr/bin/env python3
"""Oracolo indipendente per le disequazioni trascendenti (capitoli 60-64 di main.c).

Uso:
  python3 -I tools/fuzz/fuzz_transcendental.py --work /percorso/fuori/dal/repository families [--seed N] [--cases N]
  python3 -I tools/fuzz/fuzz_transcendental.py --work /percorso/fuori/dal/repository cancellations [--seed N] [--cases N]
  python3 -I tools/fuzz/fuzz_transcendental.py --work /percorso/fuori/dal/repository logs [--seed N] [--cases N]
  python3 -I tools/fuzz/fuzz_transcendental.py --work /percorso/fuori/dal/repository corpus [--jobs N] [--timeout S] [--items 1-60] [--windows global,1_4]
  python3 -I tools/fuzz/fuzz_transcendental.py --work /percorso/fuori/dal/repository equations [--seed N] [--cases N] [--sets P]
  python3 -I tools/fuzz/fuzz_transcendental.py --work DIR --verdicts DIR/results.json corpus   (ricontrolla, senza rilanciare)

Cinque modi.
  logs: confronti \\ln(c + e^{\\delta}) contro \\ln(c + 1) + \\delta/(c + 1 \\pm 2^{-j} g(x)),
    con \\delta = 2^{-k} u(x): i due lati coincidono al primo ordine, e il segno lo
    decidono c \\delta/2 e 2^{-j} g; il campo delle regole sui logaritmi vicini
    (60c-3). Oracolo decimale a 600 cifre.
  cancellations: confronti (F(\\varepsilon u) - T(\\varepsilon u))/\\varepsilon^m contro il
    loro termine dominante perturbato, con \\varepsilon = 2^{-k} piccolissimo: il
    campo del resto di Taylor e della cancellazione dei termini dominanti
    (60c-1, 60c-2); l'oracolo calcola i due lati con decimali a 600 cifre.
  families: genera richieste {x | finestra e condizione} con una condizione
    trigonometrica di u = g(x), g composta di pezzi monotoni (a u + b, 1/u,
    u^2, u^3, e^u, ln u, \\sqrt u) su una finestra dove g è monotona: è il
    campo del metodo delle famiglie infinite (capitolo 63), ma il motore
    intero sceglie il metodo da sé.
  corpus: legge il blocco transcendental_benchmark di quaerens/tests/all.tex (60
    esercizi) e li prova sull'intera retta e nelle finestre del benchmark.
  equations: genera equazioni F(x) = G(x) delle famiglie dei libri
    (esponenziali, logaritmi, funzioni trigonometriche su una finestra o su
    tutta la retta, miste) insieme alle loro radici, calcolate con i
    decimali a 600 cifre dalla costruzione o con la bisezione; controlla che
    ogni risposta SOLVED abbia tutte e sole le radici vere, ogni numero
    esatto scritto uguale alla sua radice fino a 10^{-40}, e che nessun
    insieme sbagliato (una radice spostata, tolta, in più, un punto fuori
    dal dominio) venga dimostrato; conta le risposte esatte certificate,
    quelle con le radici isolate r_{i} e quelle non date.

L'oracolo è indipendente dal programma: la condizione si calcola in Python
in virgola mobile (per il corpus con le funzioni scritte a mano qui sotto,
per le famiglie con la g generata insieme al testo), con i decimali a 600
cifre per le cancellazioni (il modo cancellations e gli esercizi 41-50 del
corpus), e la risposta scritta
dal programma si legge con un lettore Python delle sole forme che il
programma scrive (catene a < x < b, semirette, x = a, pezzi con k intero,
\\frac, \\sqrt, \\ln, e^{...}, \\pi, \\arcsin, \\arccos, \\arctan). Il
programma serve solo a produrre la risposta, mai a deciderne la verità.
Un punto vicino a un bordo (dove la condizione cambia, o dove un termine non
esiste) si salta: la virgola mobile non decide mai un caso di confine.

Righe stampate: BUG quando una risposta SOLVED (con certificato accettato o
no) discorda dall'oracolo in un punto lontano dai bordi: è il caso più grave,
da correggere prima di tutto; SUSPECT quando la risposta non si legge o i
punti controllabili sono troppo pochi; alla fine un riassunto in JSON.
Usa soltanto la libreria standard di Python; i file prodotti (il banco di
prova in C, i risultati) vanno nella cartella --work, mai nel repository.
"""
import argparse
import concurrent.futures
from fractions import Fraction
import json
import math
from pathlib import Path
import random
import re
import subprocess
import sys

# Il banco di prova: un enunciato da stdin, una riga JSON con il verdetto.
HARNESS = r'''
#define main quaerens_application_main
#include SOURCE
#undef main
static void quoted(const char *s) {
    putchar('"');
    for (; s && *s; s++) {
        if (*s == '"' || *s == '\\') { putchar('\\'); putchar(*s); }
        else if ((unsigned char)*s < 32) printf("\\u%04x", (unsigned char)*s);
        else putchar(*s);
    }
    putchar('"');
}
int main(void) {
    static char line[65536];
    if (!fgets(line, sizeof line, stdin)) return 2;
    line[strcspn(line, "\n")] = 0;
    engine_init();
    Verdict v = prove(line, 'n', 0, 0);
    int accepted = 0;
    if (v.certificate) { const char *at = v.certificate, *why = NULL; accepted = ck_check(&at, &why, 0) == CK_ACCEPTED; }
    static const char *const names[] = {"PROVED", "REFUTED", "NOT_PROVED", "UNSUPPORTED", "SOLVED"};
    printf("{\"outcome\": \"%s\", \"accepted\": %d, \"method\": ", names[v.outcome], accepted);
    quoted(v.method); printf(", \"detail\": "); quoted(v.detail); printf(", \"note\": "); quoted(v.note);
    printf(", \"reason\": "); quoted(v.reason); printf("}\n");
    return 0;
}
'''


class Undefined(Exception):
    """Un termine che nel punto non esiste: la condizione lì è falsa."""


# Le funzioni dell'oracolo: ogni dominio si controlla esplicitamente.
def ln(a):
    if a <= 0: raise Undefined
    return math.log(a)
def sq(a):
    if a < 0: raise Undefined
    return math.sqrt(a)
def div(a, b):
    if b == 0: raise Undefined
    return a / b
def tan(a):
    c = math.cos(a)
    if abs(c) < 1e-300: raise Undefined
    return math.sin(a) / c
def pw(a, b):
    # Una potenza con esponente variabile: base positiva.
    if a <= 0: raise Undefined
    return math.exp(b * math.log(a))
sin, cos, at, E = math.sin, math.cos, math.atan, math.exp

# Le condizioni del corpus, riscritte a mano dalla notazione formale: lato
# sinistro, lato destro, relazione. 41-50 (cancellazioni a 2^{-180} e oltre)
# non si calcolano in virgola mobile: hanno l'oracolo decimale (_df()).
F = {
1: lambda x: (pw(tan(div(1, ln(pw(sq(x*x+1), div(1, pw(x, x*cos(x))))))), pw(x, at(x))),
              pw(div(ln(1+pw(x, sin(x))), sq(1+at(x)**2)), div(E(x*sin(x)), ln(x+1))), '>'),
2: lambda x: (pw(div(ln(1+E(pw(x, cos(x)))), sq(1+sin(pw(x, x))**2)), E(x*at(x))),
              pw(1+cos(div(pw(x, sin(x)), ln(1+x)))**2, div(pw(x, cos(x)), sq(x*x+1))), '>'),
3: lambda x: (pw(sq(1+tan(ln(1+pw(x, x*sin(x))))**2), div(at(x), ln(1+x))),
              pw(1+div(ln(1+pw(x, cos(x))), 1+x*x), E(x*cos(x))), '>'),
4: lambda x: (pw(ln(1+pw(sq(1+x*x), E(sin(x*ln(x))))), pw(x, x*at(x))),
              pw(div(1+cos(pw(x, sin(x)))**2, sq(1+ln(x)**2)), E(x*sin(x))), '>'),
5: lambda x: (E(div(pw(x, x*cos(x))*sin(ln(1+pw(x, at(x)))), sq(1+pw(x, 2*sin(x))))),
              pw(1+ln(1+E(x*cos(x)))**2, div(pw(x, sin(x)), 1+at(x)**2)), '>'),
6: lambda x: (pw(1+at(pw(x, E(x*cos(x))))**2, div(ln(1+pw(x, x)), sq(1+x*x))),
              pw(ln(1+E(pw(x, sin(x)))), pw(x, cos(x*ln(x)))), '>'),
7: lambda x: (pw(sq(1+ln(1+pw(x, pw(x, cos(x))))**2), div(E(sin(x)), at(x))),
              pw(1+pw(x, sin(pw(x, x))), div(ln(1+pw(x, cos(x))), sq(1+x*x))), '<'),
8: lambda x: (pw(ln(1+pw(1+pw(x, sin(x)), pw(x, cos(x)))), E(x*at(x))),
              pw(1+sin(E(x*ln(x)))**2, div(pw(x, x*sin(x)), ln(1+x))), '>'),
9: lambda x: (pw(1+div(at(E(pw(x, cos(x))))**2, ln(1+x)**2), pw(x, sin(x*ln(x)))),
              pw(sq(1+pw(x, 2*x*cos(x))), div(E(x*sin(x)), 1+at(x)**2)), '>'),
10: lambda x: (pw(div(ln(1+E(pw(x, x*cos(x)))), sq(1+at(pw(x, sin(x)))**2)), pw(x, E(cos(x)))),
               E(div(pw(x, x*sin(x))*cos(pw(x, at(x))), ln(1+x*x))), '>'),
11: lambda x: (pw(tan(div(E(x*cos(x)), ln(1+x*x))), pw(x, sin(x))),
               pw(1+div(at(pw(x, x))**2, sq(1+x*x)), div(E(x*sin(x)), ln(1+x))), '>'),
12: lambda x: (div(sin(E(pw(x, cos(x)))), cos(E(pw(x, cos(x))))),
               pw(div(ln(1+pw(x, sin(x))), sq(1+ln(x)**2)), pw(x, at(x))), '>'),
13: lambda x: (div(ln(1+pw(x, x*cos(x))), sin(div(1, ln(1+x)))),
               div(E(x*sin(x)), sq(1+at(x)**2)*cos(div(pw(x, cos(x)), 1+x*x))), '>'),
14: lambda x: (tan(ln(1+E(pw(x, sin(x))))), tan(div(pw(x, cos(x)), sq(1+ln(x)**2))), '>='),
15: lambda x: (pw(div(tan(pw(x, sin(x))), tan(pw(x, cos(x)))), E(x*at(x))),
               pw(1+ln(1+pw(x, x))**2, div(1, 1+x*x)), '>'),
16: lambda x: (div(E(sin(x*x))-E(cos(x*x)), sin(x*x)-cos(x*x)),
               pw(1+div(ln(1+x*x), sq(1+x*x)), at(x)), '>'),
17: lambda x: (div(ln(1+pw(x, sin(x)))-ln(1+pw(x, cos(x))), pw(x, sin(x))-pw(x, cos(x))),
               div(E(x*at(x)), 1+pw(x, x*cos(x))), '>'),
18: lambda x: (pw(div(sin(ln(1+pw(x, x)))**2, 1-cos(ln(1+pw(x, x)))**2), pw(x, at(x))),
               pw(div(ln(1+pw(x, sin(x))), ln(1+pw(x, cos(x)))), E(x*sin(x))), '>='),
19: lambda x: (div(tan(div(pw(x, x*sin(x)), ln(1+x)))-tan(div(pw(x, x*cos(x)), ln(1+x))), sin(x)-cos(x)),
               pw(1+at(pw(x, cos(x)))**2, E(x*sin(x))), '>'),
20: lambda x: (div(sq(1+tan(div(E(x*sin(x)), ln(1+x*x)))**2), ln(1+div(pw(x, cos(x)), (x-1)**2))),
               pw(1+pw(x, sin(x)), div(at(x), sq(1+x*x))), '<='),
21: lambda x: (pw(tan(div(E(x*sin(x)), ln(1+pw(x, 2+cos(x))))), pw(x, at(x))),
               pw(1+ln(1+pw(x, sin(x)))**2, div(1, sq(x))), '>'),
22: lambda x: (sin(div(E(div(1, x)), sq(1+ln(x)**2))),
               div(ln(1+pw(x, cos(x))), 1+E(pw(x, sin(x)))), '>'),
23: lambda x: (pw(1+sin(div(1, pw(x, pw(x, cos(x))))), E(x*at(x))),
               pw(1+pw(x, sin(x)), div(ln(1+x), sq(x))), '>'),
24: lambda x: (tan(div(pw(x, x*cos(x)), ln(1+x**4))), div(E(sin(div(1, x))), sq(1+at(x)**2)), '>'),
25: lambda x: (pw(1+cos(div(ln(1+x), pw(x, 2+sin(x))))**2, pw(x, at(x))),
               pw(1+div(ln(1+pw(x, cos(x))), 1+x*x), E(sin(div(1, x)))), '>'),
26: lambda x: (sin(E(div(1, (x-1)**2))), div(at(ln(1+(x-1)**2)), sq(1+E(cos(x)))), '>'),
27: lambda x: (pw(1+tan(div(E(cos(x)), (x-2)**3))**2, E(sin(x))),
               pw(1+ln(1+(x-2)**2)**2, div(1, sq(1+x*x))), '>'),
28: lambda x: (div(sin(E(E(div(1, x)))), sq(1+cos(div(1, x))**2)), at(div(pw(x, x*sin(x)), 1+E(div(1, x)))), '>'),
29: lambda x: (pw(1+sin(div(1, ln(1+pw(x, 2+sin(div(1, x))))))**2, div(1, x)),
               pw(1+pw(x, cos(div(1, x))), E(x*at(x))), '>'),
30: lambda x: (tan(div(ln(1+pw(x, sin(x))), pw(x, 2+cos(x)))),
               pw(div(1+E(-div(1, x*x)), sq(1+at(x)**2)), div(1, pw(x, cos(x)))), '>'),
31: lambda x: (pw(1+sin(E(pw(x, cos(x))))**2, pw(x, x*sin(x))),
               pw(ln(1+E(x*x)), div(E(x*cos(x)), sq(1+x*x))), '>'),
32: lambda x: (E(div(pw(x, x*sin(x)), 1+pw(x, x*cos(x)))),
               pw(1+ln(1+pw(x, at(x)))**2, E(sin(x*ln(x)))), '>'),
33: lambda x: (sin(E(x*ln(x))), div(ln(1+pw(x, sin(x))), sq(1+pw(x, 2*cos(x)))+E(x*cos(x))), '>'),
34: lambda x: (pw(tan(div(E(pw(x, 2+sin(x))), 1+ln(1+x)**2)), div(1, pw(x, cos(x)))),
               pw(1+pw(x, sin(x)), div(E(x*cos(x)), 1+x*x)), '>'),
35: lambda x: (div(ln(1+E(pw(x, x*cos(x)))), ln(1+E(pw(x, x*sin(x))))),
               pw(1+at(pw(x, cos(x)))**2, div(ln(1+x), 1+x*x)), '>'),
36: lambda x: (pw(1+cos(pw(x, E(x*sin(x))))**2, ln(1+x*x)),
               pw(1+sin(pw(x, E(x*cos(x))))**2, pw(x, at(x))), '>'),
37: lambda x: (E(x*sin(pw(x, x*cos(x)))), pw(1+ln(1+pw(x, E(cos(x)))), sq(1+at(x)**2)), '>'),
38: lambda x: (pw(ln(1+E(E(x*cos(x)))), pw(x, sin(x))), pw(ln(1+E(E(x*sin(x)))), pw(x, cos(x))), '>'),
39: lambda x: (sin(pw(x, pw(x, sin(x)))), at(div(E(-x), 1+ln(1+pw(x, x*cos(x)))**2)), '>'),
40: lambda x: (pw(tan(ln(1+E(pw(x, pw(x, cos(x)))))), div(1, sq(1+x*x))),
               pw(div(ln(1+E(pw(x, sin(x)))), sq(1+at(pw(x, cos(x)))**2)), div(pw(x, at(x)), ln(1+x))), '>'),
51: lambda x: (pw(E(div(sin(x*x), sq(1+at(x)**2))), pw(x, cos(x))), pw(sq(1+x*x), ln(1+x)-ln(1+x)), '>'),
52: lambda x: (pw(E(div(tan(div(1, x)), sq(1+x*x))), pw(x, sin(x))), pw(E(div(1, sq(1+x*x))), pw(x, sin(x))), '>'),
53: lambda x: (pw(1+x*x, div(sin(ln(x)), sq(1+at(x)**2))), E(ln(1+x*x)*sin(x)**2-ln(1+x*x)*sin(x)**2), '>'),
54: lambda x: (pw(E(div(sin(E(E(x))), sq(1+x*x))), E(cos(x))), pw(sq(2+x*x), ln(2+x*x)-ln(2+x*x)), '>'),
55: lambda x: (ln(1+E(div(cos(sq(x)), sq(1+ln(1+x)**2)))), ln(1+pw(sq(1+x*x), sin(x)-sin(x))), '>'),
56: lambda x: (div(ln(1+pw(x, sin(x))), ln(1+pw(x, sin(x))))*div(sin(x*x), sin(x*x))*pw(E(cos(x*x)), pw(x, at(x))),
               E(at(x)-at(x)), '>'),
57: lambda x: (pw(E(div((sin(x)-x)**2, sq(1+ln(1+x*x)**2))), pw(1+x*x, at(x))), pw(sq(2+x*x), sin(x)-sin(x)), '>'),
58: lambda x: (ln(1+E(div(tan(x*x)**2, sq(1+x*x)))), ln(1+pw(sq(1+x*x), cos(x)-cos(x))), '>='),
59: lambda x: (pw(E(div(sin(x*ln(x))-0.5, sq(1+at(x)**2))), pw(x, cos(x))), pw(1+pw(x, sin(x)), ln(1+x)-ln(1+x)), '>'),
60: lambda x: (cos(div(2*pw(x, x*cos(x)), ln(1+x*x)))*sin(div(2*pw(x, x*cos(x)), ln(1+x*x))-at(pw(div(ln(1+pw(x, sin(x))), sq(1+at(x)**2)), div(E(x*sin(x)), pw(x, at(x))*ln(1+x))))),
               0.0, '>'),
}
WINDOWS = {'global': None, 'm10_10': (-10, 10), '1_4': (1, 4), 'h_10': (0.5, 10), 'c_1': (0.01, 1),
           't_c': (0.0001, 0.01), '10_100': (10, 100), '100_1000': (100, 1000)}
WINDOW_TEX = {'global': r'\mathbb{R}', 'm10_10': '[-10, 10]', '1_4': '[1, 4]', 'h_10': r'[\frac{1}{2}, 10]',
              'c_1': r'[\frac{1}{100}, 1]', 't_c': r'[\frac{1}{10000}, \frac{1}{100}]', '10_100': '[10, 100]', '100_1000': '[100, 1000]'}


def corpus_gap(n, x):
    """La differenza dei lati in x, la relazione, e la scala per il
    margine; None se il conto esce dai double."""
    l, r, op = F[n](x)
    if not (math.isfinite(l) and math.isfinite(r)): return None
    return l - r, op, 1 + abs(l) + abs(r)


def corpus_truth(n, x, positive):
    """1 o 0 se la condizione n vale o no in x; None vicino a un bordo, o
    dove il conto in virgola mobile non è affidabile. Il secondo caso si
    riconosce spostando x di poco (da 10^{-13} a 10^{-10} in proporzione):
    se la differenza dei lati cambia di molto, un argomento interno è
    tanto grande che le sue ultime cifre non contano più (sin(e^{e^{x}})
    con x = 3,7 ha l'argomento vicino a 10^{17}, dove un double ha passo 16),
    e il segno calcolato non vuol dire nulla."""
    if positive and x <= 0: return 0
    try:
        got = corpus_gap(n, x)
    except Undefined:
        return 0
    except (OverflowError, ValueError, ZeroDivisionError):
        return None
    if got is None: return None
    d, op, scale = got
    if abs(d) <= 1e-9 * scale: return None
    for eps in (1e-13, -1e-13, 1e-12, -1e-12, 1e-11, -1e-11, 1e-10, -1e-10):
        try:
            near = corpus_gap(n, x * (1 + eps) if x else eps)
        except (Undefined, OverflowError, ValueError, ZeroDivisionError):
            return None
        if near is None or abs(near[0] - d) > 0.25 * abs(d): return None
    return int({'>': d > 0, '>=': d > 0, '<': d < 0, '<=': d < 0}[op])


# --- Il lettore Python delle risposte -------------------------------------
#
# Le forme che il programma scrive (tr_segment(), tf_build(), tr_render()):
# pezzi separati da \lor; un pezzo è una catena A < x < B, una semiretta
# x > A, un punto x = A, oppure \left(pezzo \land condizione su k\right).
# Le espressioni hanno +, -, prodotti per giustapposizione, \frac, \sqrt,
# \sqrt[n], \ln, e^{...}, potenze ^{n}, \pi, k, numeri e le funzioni
# inverse; r_{i} è una radice certificata, che si legge dalla nota.

class Unreadable(Exception):
    """Una risposta che il lettore Python non sa leggere."""


TOKEN = re.compile(r'\\left\(|\\right\)|\\[a-zA-Z]+|[0-9]+|[a-zA-Z]|[{}()\[\]^_+\-]|\s+')


def tokens(text):
    out, at = [], 0
    while at < len(text):
        m = TOKEN.match(text, at)
        if not m: raise Unreadable(text[at:at + 20])
        if not m.group().isspace(): out.append(m.group())
        at = m.end()
    return out


class Expr:
    """Un'espressione letta, da valutare in k (e con i valori delle radici)."""
    def __init__(self, text, roots):
        self.t, self.i, self.roots = tokens(text), 0, roots
        self.tree = self.sum()
        if self.i != len(self.t): raise Unreadable(text)

    def peek(self): return self.t[self.i] if self.i < len(self.t) else None
    def take(self, want=None):
        tok = self.peek()
        if tok is None or (want is not None and tok != want): raise Unreadable(f'expected {want}, found {tok}')
        self.i += 1
        return tok

    def sum(self):
        sign = 1
        if self.peek() == '-': self.take(); sign = -1
        terms = [('neg', self.product()) if sign < 0 else self.product()]
        while self.peek() in ('+', '-'):
            op = self.take()
            p = self.product()
            terms.append(p if op == '+' else ('neg', p))
        return ('sum', terms)

    def product(self):
        factors = [self.power()]
        while self.peek() is not None and self.peek() not in ('+', '-', '}', '\\right)', ']'):
            factors.append(self.power())
        return ('prod', factors)

    def power(self):
        base = self.atom()
        if self.peek() == '^':
            self.take(); self.take('{'); e = self.sum(); self.take('}')
            return ('pow', base, e)
        return base

    def group(self):
        self.take('{'); e = self.sum(); self.take('}')
        return e

    def atom(self):
        tok = self.take()
        if tok.isdigit(): return ('num', Fraction(int(tok)))
        if tok == '\\pi': return ('num', math.pi)
        if tok == 'k': return ('k',)
        if tok == 'e':
            # e^{...}: la potenza la legge power(); qui solo la base.
            return ('num', math.e)
        if tok == 'r':
            self.take('_'); self.take('{'); n = self.take(); self.take('}')
            if n not in self.roots: raise Unreadable('root without its enclosure')
            return ('num', self.roots[n])
        if tok == '\\frac':
            a = self.group(); b = self.group()
            return ('div', a, b)
        if tok == '\\sqrt':
            n = 2
            if self.peek() == '[':
                self.take('['); n = int(self.take()); self.take(']')
            return ('root', n, self.group())
        if tok in ('\\ln', '\\arcsin', '\\arccos', '\\arctan'):
            self.take('\\left('); e = self.sum(); self.take('\\right)')
            return (tok[1:], e)
        if tok == '\\left(':
            e = self.sum(); self.take('\\right)')
            return e
        raise Unreadable(tok)

    def value(self, k=0):
        return self.eval(self.tree, k)

    def eval(self, n, k):
        kind = n[0]
        if kind == 'num': return float(n[1])
        if kind == 'k': return float(k)
        if kind == 'neg': return -self.eval(n[1], k)
        if kind == 'sum': return sum(self.eval(t, k) for t in n[1])
        if kind == 'prod':
            v = 1.0
            for f in n[1]: v *= self.eval(f, k)
            return v
        if kind == 'div': return self.eval(n[1], k) / self.eval(n[2], k)
        if kind == 'pow':
            b, e = self.eval(n[1], k), self.eval(n[2], k)
            return math.exp(e) if n[1] == ('num', math.e) else b ** e
        if kind == 'root':
            v = self.eval(n[2], k)
            if v < 0 and n[1] % 2: return -((-v) ** (1.0 / n[1]))
            if v < 0: raise ValueError('even root of a negative number')
            return v ** (1.0 / n[1])
        if kind == 'ln': return math.log(self.eval(n[1], k))
        if kind == 'arcsin': return math.asin(self.eval(n[1], k))
        if kind == 'arccos': return math.acos(self.eval(n[1], k))
        if kind == 'arctan': return math.atan(self.eval(n[1], k))
        raise Unreadable(kind)

    def uses_k(self):
        return 'k' in self.t


RELATION = re.compile(r' (<|\\le|>|\\ge|=|\\neq) ')


def split_top(text, word):
    r"""Divide text in word fuori dalle parentesi \left( ... \right)."""
    parts, depth, start, at = [], 0, 0, 0
    while at < len(text):
        if text.startswith('\\left(', at): depth += 1; at += 6; continue
        if text.startswith('\\right)', at): depth -= 1; at += 7; continue
        if depth == 0 and text.startswith(word, at):
            parts.append(text[start:at]); at += len(word); start = at; continue
        at += 1
    parts.append(text[start:])
    return parts


class Formula:
    r"""La risposta come formula: \lor e \land di catene di confronti tra x,
    k ed espressioni, con le parentesi \left( \right). Le catene sono quelle
    che il programma scrive: a < x < b, x > a, x = a, k \ge 1, 1 \le k \le 5."""
    def __init__(self, text, roots):
        self.roots, self.exprs = roots, []
        self.tree = self.disjunction(text.strip())

    def disjunction(self, text):
        parts = split_top(text, ' \\lor ')
        return ('or', [self.conjunction(p.strip()) for p in parts]) if len(parts) > 1 else self.conjunction(text)

    def conjunction(self, text):
        parts = split_top(text, ' \\land ')
        return ('and', [self.atom(p.strip()) for p in parts]) if len(parts) > 1 else self.atom(text)

    def atom(self, text):
        if text.startswith('\\left(') and text.endswith('\\right)') and len(split_top(text[6:-7], ' \\lor ')) >= 1:
            inner = text[6:-7]
            # Le parentesi avvolgono tutto solo se si bilanciano dentro.
            depth, whole = 0, True
            for i in range(len(inner)):
                if inner.startswith('\\left(', i): depth += 1
                elif inner.startswith('\\right)', i):
                    depth -= 1
                    if depth < 0: whole = False; break
            if whole and depth == 0: return self.disjunction(inner)
        parts = RELATION.split(text)
        if len(parts) < 3 or len(parts) % 2 == 0: raise Unreadable(text)
        terms = []
        for i, part in enumerate(parts):
            if i % 2: terms.append(part); continue
            part = part.strip()
            if part in ('x', 'k'): terms.append(part)
            else:
                e = Expr(part, self.roots)
                self.exprs.append(e)
                terms.append(e)
        return ('chain', terms)

    def truth(self, node, x, k, slack):
        kind = node[0]
        if kind in ('or', 'and'):
            values = [self.truth(n, x, k, slack) for n in node[1]]
            if kind == 'or': return 1 if 1 in values else None if None in values else 0
            return 0 if 0 in values else None if None in values else 1
        terms, unsure = node[1], False
        values = []
        for t in terms[0::2]:
            if t == 'x': values.append(x)
            elif t == 'k': values.append(float(k))
            else:
                try:
                    values.append(t.value(k))
                except OverflowError:
                    values.append(math.inf)
                except (ValueError, ZeroDivisionError):
                    return 0   # un estremo che per questo k non esiste: il pezzo non c'è
        sides = terms[0::2]
        for i, rel in enumerate(terms[1::2]):
            l, r = values[i], values[i + 1]
            # Un confronto con x a meno di slack da un estremo: non si sa.
            if 'x' in (sides[i], sides[i + 1]) and abs(l - r) <= slack * (1 + abs(l) + abs(r)): unsure = True; continue
            ok = {'<': l < r, '\\le': l <= r, '>': l > r, '\\ge': l >= r, '=': l == r, '\\neq': l != r}[rel]
            if not ok: return 0
        return None if unsure else 1

    def candidates(self, x):
        """I k da provare: per ogni espressione con k, quelli vicini al k in
        cui vale circa x. Gli estremi sono monotoni in k: si cerca per
        bisezione su [-10^15, 10^15] (interi ancora esatti in virgola mobile;
        sin(e^{e^x}) vuole k oltre 2 \\cdot 10^9 già per x = 3,15), con il
        verso letto tra k = 0 e k = 1."""
        out = {0}
        for e in self.exprs:
            if not e.uses_k(): continue
            def at(k):
                try: return e.value(k)
                except OverflowError: return math.inf
                except (ValueError, ZeroDivisionError): return None
            found = False
            for base in (0, 1, -1, 2, -2):
                a, b = at(base), at(base + 1)
                if a is not None and b is not None and a != b: found = True; break
            if not found: out.update(range(-3, 4)); continue
            rising, lo_k, hi_k = b > a, -10**15, 10**15
            while hi_k - lo_k > 1:
                mid = (lo_k + hi_k) // 2
                v = at(mid)
                if v is None: v = (math.inf if mid > base else -math.inf) if rising else (-math.inf if mid > base else math.inf)
                if (v <= x) == rising: lo_k = mid
                else: hi_k = mid
            out.update(range(lo_k - 2, lo_k + 4))
        return sorted(out)


def answer_truth(answer, x, kguess=None, slack=1e-9):
    r"""1 o 0 se x sta nell'insieme scritto, None se è su un bordo scritto.
    kguess è il k che l'oracolo assegna a x (u / 2\pi, con la sua u),
    quando lo conosce: i k vicini si provano oltre a quelli della bisezione,
    che vicino a un polo in k può sbagliare verso."""
    if answer == 'all': return 1
    if answer == 'none': return 0
    unsure = False
    ks = set(answer.candidates(x))
    if kguess is not None: ks.update(range(kguess - 3, kguess + 4))
    for k in sorted(ks):
        h = answer.truth(answer.tree, x, k, slack)
        if h == 1: return 1
        if h is None: unsure = True
    return None if unsure else 0


def read_answer(detail, note):
    if detail.startswith('\\forall'): return 'all', {}
    if detail.startswith('\\nexists'): return 'none', {}
    roots = {}
    for m in re.finditer(r'\((-?[\d.e+-]+) < r_\{(\d+)\} < (-?[\d.e+-]+)\)', note or ''):
        roots[m.group(2)] = (float(m.group(1)) + float(m.group(3))) / 2
    return Formula(detail, roots), roots


# --- L'oracolo decimale delle cancellazioni ----------------------------------
#
# Funzioni a precisione alta con la libreria decimal: la differenza dei lati
# vale circa 2^{-200}, e con 600 cifre l'errore di arrotondamento sta molto
# sotto. Si usano solo in questo modo dello script.

def _dec():
    from decimal import Decimal, getcontext
    getcontext().prec = 600
    return Decimal


def d_exp(y):
    _dec()
    return y.exp()


def d_ln(y):
    # ln e radice quadrata sono quelli di decimal, arrotondati correttamente.
    _dec()
    if y <= 0: raise Undefined
    return y.ln()


def d_sincos(y):
    D = _dec()
    two_pi = 2 * d_pi()
    y = y - two_pi * (y / two_pi).to_integral_value(rounding='ROUND_FLOOR')
    s, t, k = D(0), y, 1
    while abs(t) > D(10) ** -590: s += t; t = -t * y * y / ((k + 1) * (k + 2)); k += 2
    c, t, k = D(0), D(1), 0
    while abs(t) > D(10) ** -590: c += t; t = -t * y * y / ((k + 1) * (k + 2)); k += 2
    return s, c


def d_atan(y):
    D = _dec()
    k = 0
    while abs(y) > D(1) / 8: y = y / (1 + (1 + y * y).sqrt()); k += 1
    s, t, n = D(0), y, 1
    while abs(t) > D(10) ** -590: s += t / n; t = -t * y * y; n += 2
    return s * (2 ** k)


_PI = []
def d_pi():
    if not _PI: _PI.append(4 * d_atan(_dec()(1)))
    return _PI[0]


# Le condizioni 41-50 del corpus, con i decimali: lato sinistro, lato destro,
# relazione, come F più sotto. Le potenze con esponente variabile hanno base
# positiva.
def d_pw(a, b):
    if a <= 0: raise Undefined
    return d_exp(b * d_ln(a))


def d_sin(y): return d_sincos(y)[0]
def d_cos(y): return d_sincos(y)[1]


def _df():
    D = _dec()
    two = D(2)
    at2 = lambda x: d_atan(x) ** 2
    def f41(x):
        e = two ** -180
        return (d_pw((d_exp(e * d_pw(x, d_sin(x))) - 1) / e, 1 / (1 + at2(x))),
                d_pw(d_ln(1 + e * d_pw(x, d_cos(x))) / e, d_exp(d_sin(x)) / (1 + x * x).sqrt()), '>')
    def f42(x):
        e, u = two ** -220, d_pw(x, x * d_cos(x))
        return ((d_sin(e * u) - e * u) / two ** -660, -d_pw(x, 3 * x * d_cos(x)) / (6 * (1 + two ** -100 * at2(x)).sqrt()), '>')
    def f43(x):
        e, u = two ** -200, d_pw(x, d_sin(x))
        return (((1 + e * u).sqrt() - 1) / e, u / (2 + two ** -201 * d_ln(1 + d_pw(x, d_cos(x)))), '>')
    def f44(x):
        w = d_exp(x * d_sin(x))
        return ((1 - d_cos(two ** -180 * w)) / two ** -360, d_exp(2 * x * d_sin(x)) / (2 + two ** -150 * at2(x)), '>')
    def f45(x):
        y, l = d_pw(x, d_atan(x)), d_ln(1 + d_pw(x, d_sin(x)))
        return (d_pw(1 + two ** -250 * l, two ** 250 * y), d_exp(y * l / (1 + two ** -240 * d_pw(x, d_cos(x)))), '>')
    def f46(x):
        e, u = two ** -160, d_pw(x, d_cos(x))
        return ((d_tan(e * u) - e * u) / two ** -480, d_pw(x, 3 * d_cos(x)) / (3 + two ** -155 * d_ln(1 + d_pw(x, d_sin(x)))), '>')
    def f47(x):
        e, w = two ** -190, d_exp(x * d_cos(x))
        return ((d_atan(e * w) - e * w) / two ** -570, -d_exp(3 * x * d_cos(x)) / (3 + two ** -180 * (1 + x * x).sqrt()), '<')
    def f48(x):
        u = two ** -180 * d_pw(x, d_cos(x))
        return (d_sin(two ** 256 * d_pi() + u), u / (1 + two ** -350 * d_ln(1 + d_pw(x, d_sin(x)))), '>')
    def f49(x):
        e, w = two ** -220, d_exp(x * d_sin(x))
        return ((d_ln(1 + e * w) - e * w) / two ** -440, -d_exp(2 * x * d_sin(x)) / (2 + two ** -210 * at2(x)), '>')
    def f50(x):
        u, y = two ** -200 * d_pw(x, d_cos(x)), d_pw(x, d_atan(x))
        return (d_pw(d_ln(1 + d_exp(u)), y), d_pw(d_ln(two) + u / (2 + two ** -200 * d_ln(1 + d_pw(x, d_sin(x)))), y), '>')
    return {41: f41, 42: f42, 43: f43, 44: f44, 45: f45, 46: f46, 47: f47, 48: f48, 49: f49, 50: f50}


def d_tan(y):
    s, c = d_sincos(y)
    if not c: raise Undefined
    return s / c


def decimal_truth(n, x, positive):
    """Come corpus_truth, per le condizioni 41-50: i due lati con 600 cifre
    nel punto x esatto (il double convertito senza arrotondare). Tace se la
    differenza sta sotto 10^{-480} della scala, se un conto esce dai
    decimali, o se il segno cambia spostando x di 10^{-12}: lì x è vicino
    a una radice."""
    D = _dec()
    if positive and x <= 0: return 0
    def gap(v):
        L, R, op = _DF[n](D(v))
        return L - R, op, abs(L) + abs(R)
    try:
        d, op, scale = gap(x)
        if abs(d) <= scale * D(10) ** -480: return None
        for eps in (1e-12, -1e-12):
            near = gap(x * (1 + eps) if x else eps)[0]
            if (near > 0) != (d > 0): return None
    except Undefined:
        return 0
    except (ArithmeticError, ValueError, OverflowError):
        return None
    return int(d > 0) if op in ('>', '>=') else int(d < 0)


_DF = {}


# Le funzioni con il loro polinomio di Taylor scritto, l'ordine m e il
# coefficiente a_m: (nome LaTeX del numeratore, valore, segno di a_m).
CANCEL = {
    'exp': (lambda z: (r'e^{%s} - 1' % z), lambda z: d_exp(z) - 1, 1, (1, 1)),
    'sin': (lambda z: (r'\sin\left(%s\right) - %s' % (z, z)), lambda z: d_sincos(z)[0] - z, 3, (-1, 6)),
    'cos': (lambda z: (r'1 - \cos\left(%s\right)' % z), lambda z: 1 - d_sincos(z)[1], 2, (1, 2)),
    'tan': (lambda z: (r'\tan\left(%s\right) - %s' % (z, z)), lambda z: d_sincos(z)[0] / d_sincos(z)[1] - z, 3, (1, 3)),
    'atan': (lambda z: (r'\arctan\left(%s\right) - %s' % (z, z)), lambda z: d_atan(z) - z, 3, (-1, 3)),
    'ln': (lambda z: (r'\ln\left(1 + %s\right) - %s' % (z, z)), lambda z: d_ln(1 + z) - z, 2, (-1, 2)),
    'sqrt': (lambda z: (r'\sqrt{1 + %s} - 1' % z), lambda z: (1 + z).sqrt() - 1, 1, (1, 2)),
}
# Le basi u(x) > 0: testo LaTeX di u, di u^m (scritto in un altro modo), valore.
BASES = [
    (r'x^{\sin(x)}', lambda m: r'x^{%d \sin(x)}' % m, lambda x: d_exp(d_sincos(x)[0] * d_ln(x))),
    (r'e^{x \cos(x)}', lambda m: r'e^{%d x \cos(x)}' % m, lambda x: d_exp(x * d_sincos(x)[1])),
    (r'x^{\cos(x)}', lambda m: r'x^{%d \cos(x)}' % m, lambda x: d_exp(d_sincos(x)[1] * d_ln(x))),
]
GS = [(r'\arctan^{2}(x)', lambda x: d_atan(x) ** 2), (r'\ln(1 + x^{2})', lambda x: d_ln(1 + x * x)), (r'\sqrt{1 + x^{2}}', lambda x: (1 + x * x).sqrt())]


def random_cancellation(rng):
    """(F(e u) - T(e u))/e^m contro a_m u^m/(1 + d g(x)), con e = 2^{-k} e
    d = \\pm 2^{-j}: il segno della differenza lo decidono il termine
    successivo della serie e d g, che l'oracolo calcola a 600 cifre."""
    D = _dec()
    name = rng.choice(sorted(CANCEL))
    text_of, value_of, m, (an, ad) = CANCEL[name]
    utex, upow, uval = rng.choice(BASES)
    gtex, gval = rng.choice(GS)
    k = rng.choice([100, 150, 180, 200])
    # Il termine successivo vale circa e^{1} (o e^{2} per le funzioni dispari):
    # d si sceglie vicino, così il segno cambia nella finestra o no.
    step = 2 if name in ('sin', 'tan', 'atan') else 1
    j = k * step + rng.choice([-6, -2, 0, 2, 6])
    dsign = rng.choice([1, -1])
    lo, hi = rng.choice([(1, 4), (1, 2), (D(1) / 2, 3)])
    eps = D(2) ** -k
    z = r'2^{-%d} %s' % (k, utex)
    lhs = r'\frac{%s}{2^{-%d}}' % (text_of(z), k * m)
    um = utex if m == 1 else upow(m)
    # a_m = \pm 1/ad per tutte: il lato destro è \pm u^m/(ad \pm 2^{-j} g).
    rhs = (r'\frac{%s}{%d %s 2^{-%d} %s}' % (um, ad, '+' if dsign > 0 else '-', j, gtex))
    if an < 0: rhs = '-' + rhs
    rel = rng.choice(['>', '<'])
    lo_tex = str(lo) if not isinstance(lo, D) else r'\frac{1}{2}'
    statement = r'\{x \in [%s, %s] \mid %s %s %s\}' % (lo_tex, hi, lhs, rel, rhs)

    def truth(x):
        X = D(repr(x))
        u = uval(X)
        L = value_of(eps * u) / eps ** m
        R = (1 if an > 0 else -1) * u ** m / (ad + dsign * D(2) ** -j * gval(X))
        d = L - R
        scale = abs(L) + abs(R)
        if abs(d) <= scale * D(10) ** -500: return None
        return int(d > 0) if rel == '>' else int(d < 0)

    lo_f, hi_f = float(lo), float(hi)
    samples = [lo_f + (hi_f - lo_f) * (i + 0.5) / 60 for i in range(60)]
    return statement, truth, samples


def random_logs(rng):
    """\\ln(c + e^{\\delta}) R \\ln(c + 1) + \\delta/(c + 1 \\pm 2^{-j} g), \\delta =
    2^{-k} u: A - B vale circa \\delta (c \\delta/2 \\pm 2^{-j} g)/(c + 1)^2,
    quindi j vicino a k fa cambiare il segno nella finestra o no."""
    D = _dec()
    c = rng.choice([1, 2, 3])
    utex, _, uval = rng.choice(BASES)
    gtex, gval = rng.choice(GS)
    k = rng.choice([120, 160, 200])
    j = k + rng.choice([-3, -1, 0, 1, 2, 4])
    dsign = rng.choice([1, -1])
    rel = rng.choice(['>', '<'])
    lo, hi = rng.choice([(1, 4), (1, 2), (D(1) / 2, 3)])
    eps = D(2) ** -k
    delta = r'2^{-%d} %s' % (k, utex)
    lhs = r'\ln\left(%d + e^{%s}\right)' % (c, delta)
    rhs = r'\ln(%d) + \frac{%s}{%d %s 2^{-%d} %s}' % (c + 1, delta, c + 1, '+' if dsign > 0 else '-', j, gtex)
    lo_tex = str(lo) if not isinstance(lo, D) else r'\frac{1}{2}'
    statement = r'\{x \in [%s, %s] \mid %s %s %s\}' % (lo_tex, hi, lhs, rel, rhs)

    def truth(x):
        X = D(repr(x))
        dlt = eps * uval(X)
        L = d_ln(c + d_exp(dlt))
        R = d_ln(D(c + 1)) + dlt / (c + 1 + dsign * D(2) ** -j * gval(X))
        d = L - R
        if abs(d) <= (abs(L) + abs(R)) * D(10) ** -500: return None
        return int(d > 0) if rel == '>' else int(d < 0)

    lo_f, hi_f = float(lo), float(hi)
    samples = [lo_f + (hi_f - lo_f) * (i + 0.5) / 60 for i in range(60)]
    return statement, truth, samples


# --- Il programma ----------------------------------------------------------

def build(work, source):
    harness = work / 'transcendental_oracle_harness.c'
    harness.write_text(HARNESS.replace('SOURCE', json.dumps(str(source))))
    binary = work / 'transcendental_oracle_harness'
    run = subprocess.run(['cc', '-std=c11', '-O2', '-Wall', '-Wextra', '-Werror', '-I', str(source.parent), '-o', str(binary), str(harness)],
                         capture_output=True, text=True)
    (work / 'build.log').write_text(run.stdout + run.stderr)
    return binary if run.returncode == 0 else None


def ask(binary, statement, timeout):
    try:
        run = subprocess.run([str(binary)], input=statement + '\n', capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return {'outcome': 'TIMEOUT'}
    if run.returncode: return {'outcome': 'CRASH', 'reason': run.stderr[-400:]}
    try:
        return json.loads(run.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        return {'outcome': 'CRASH', 'reason': run.stdout[-400:]}


def compare(verdict, truth, samples, label, report, kguess=None):
    """Confronta una risposta SOLVED con l'oracolo nei punti samples."""
    if verdict.get('outcome') != 'SOLVED' or not verdict.get('detail'): return
    detail, note = verdict['detail'], verdict.get('note') or ''
    try:
        answer, roots = read_answer(detail, note)
    except Unreadable as why:
        print(f'SUSPECT {label}: the answer cannot be read ({why}): {detail[:200]}')
        report['suspect'] += 1
        return
    # Vicino a una radice certificata il valore medio non basta: si salta.
    widths = []
    for m in re.finditer(r'\((-?[\d.e+-]+) < r_\{\d+\} < (-?[\d.e+-]+)\)', note):
        widths.append((float(m.group(1)), float(m.group(2))))
    checked = 0
    for x in samples:
        if any(a - 1e-6 <= x <= b + 1e-6 for a, b in widths): continue
        want = truth(x)
        if want is None: continue
        try:
            seen = answer_truth(answer, x, kguess(x) if kguess else None)
        except Unreadable as why:
            print(f'SUSPECT {label}: {why}')
            report['suspect'] += 1
            return
        if seen is None: continue
        checked += 1
        if seen != want:
            print(f'BUG {label}: at x = {x!r} the condition is {bool(want)} but the answer says {bool(seen)}; '
                  f'answer {detail[:300]} (certificate {"accepted" if verdict.get("accepted") else "not accepted"})')
            report['bugs'] += 1
            return
    report['checked_points'] += checked
    if checked < 20:
        print(f'SUSPECT {label}: only {checked} points could be compared')
        report['suspect'] += 1
    else:
        report['agreed'] += 1


# --- Le famiglie casuali -----------------------------------------------------

def frac_tex(q):
    q = Fraction(q)
    if q.denominator == 1: return str(q.numerator)
    return ('-' if q < 0 else '') + r'\frac{%d}{%d}' % (abs(q.numerator), q.denominator)


def random_family(rng):
    """Una richiesta: finestra, g composta di pezzi monotoni, condizione su
    T(g(x)). Ritorna (testo, verità in x, campioni) o None se la composizione
    scelta non è monotona sulla finestra."""
    lo, hi = rng.choice([(None, None), (0, None), (None, 0), (1, None), (0, 3), (-2, 0), (1, 5)])
    tex, f = 'x', (lambda x: x)
    image = (lo if lo is not None else -math.inf, hi if hi is not None else math.inf)
    for _ in range(rng.randint(1, 3)):
        kind = rng.choice(['lin', 'inv', 'sq', 'cube', 'exp', 'ln', 'sqrt'])
        a, b = image
        try:
            if kind == 'lin':
                p, q = rng.choice([1, -1, 2, Fraction(1, 2), 3]), rng.choice([0, 1, -1, 2])
                inner, fi = tex, f
                tex = (r'%s\left(%s\right)' % ('' if p == 1 else '-' if p == -1 else frac_tex(p), inner)) + (' + %s' % frac_tex(q) if q > 0 else ' - %s' % frac_tex(-q) if q < 0 else '')
                f = (lambda fi, p, q: lambda x: float(p) * fi(x) + float(q))(fi, p, q)
                ends = sorted([float(p) * a + float(q) if math.isfinite(a) else math.copysign(math.inf, float(p) * a), float(p) * b + float(q) if math.isfinite(b) else math.copysign(math.inf, float(p) * b)])
                image = (ends[0], ends[1])
            elif kind == 'inv':
                if a < 0 < b: return None
                inner, fi = tex, f
                tex, f = r'\frac{1}{%s}' % inner, (lambda fi: lambda x: 1 / fi(x))(fi)
                ends = sorted([1 / a if a != 0 else math.copysign(math.inf, b), 1 / b if b != 0 else math.copysign(math.inf, a)])
                image = (ends[0], ends[1])
            elif kind in ('sq', 'cube'):
                n = 2 if kind == 'sq' else 3
                if n == 2 and a < 0 < b: return None
                inner, fi = tex, f
                tex, f = r'\left(%s\right)^{%d}' % (inner, n), (lambda fi, n: lambda x: fi(x) ** n)(fi, n)
                ends = sorted([a ** n, b ** n])
                image = (ends[0], ends[1])
            elif kind == 'exp':
                if b > 6: return None
                inner, fi = tex, f
                tex, f = r'e^{%s}' % inner, (lambda fi: lambda x: math.exp(fi(x)))(fi)
                image = (math.exp(a), math.exp(b))
            elif kind == 'ln':
                if a < 0: return None
                inner, fi = tex, f
                tex, f = r'\ln\left(%s\right)' % inner, (lambda fi: lambda x: math.log(fi(x)))(fi)
                image = (math.log(a) if a > 0 else -math.inf, math.log(b))
            else:
                if a < 0: return None
                inner, fi = tex, f
                tex, f = r'\sqrt{%s}' % inner, (lambda fi: lambda x: math.sqrt(fi(x)))(fi)
                image = (math.sqrt(a), math.sqrt(b))
        except (OverflowError, ValueError, ZeroDivisionError):
            return None
    if tex == 'x': return None
    fn = rng.choice(['sin', 'cos', 'tan'])
    c = rng.choice([0, Fraction(1, 2), Fraction(-1, 2), 1, -1, Fraction(1, 3), 2])
    rel, check = rng.choice([('>', lambda d: d > 0), (r'\ge', lambda d: d >= 0), ('<', lambda d: d < 0), (r'\le', lambda d: d <= 0), ('=', None)])
    scale = rng.choice([1, 2])
    term = r'\%s\left(%s\right)' % (fn, tex)
    condition = (r'%s %s %s' % (term, rel, frac_tex(c))) if scale == 1 else (r'2%s - %s %s 0' % (term, frac_tex(2 * c), rel))
    window = [r'x > %d' % lo] if lo is not None else []
    window += [r'x < %d' % hi] if hi is not None else []
    statement = r'\{x \in \mathbb{R} \mid %s\}' % r' \land '.join(window + [condition])
    T = {'sin': math.sin, 'cos': math.cos, 'tan': math.tan}[fn]

    def truth(x):
        if (lo is not None and x <= lo) or (hi is not None and x >= hi): return 0
        try:
            u = f(x)
        except (ValueError, ZeroDivisionError):
            return 0
        except OverflowError:
            return None
        if not math.isfinite(u) or abs(u) > 1e7: return None
        if fn == 'tan' and abs(math.cos(u)) < 1e-7: return None if rel != '=' else 0
        d = T(u) - float(c)
        if abs(d) < 1e-7: return None
        return 0 if check is None else int(check(d))

    def kguess(x):
        try:
            u = f(x)
        except (ValueError, ZeroDivisionError, OverflowError):
            return None
        return math.floor(u / (2 * math.pi)) if math.isfinite(u) and abs(u) < 1e12 else None

    if lo is not None and hi is not None: samples = [lo + (hi - lo) * (i + 0.5) / 400 for i in range(400)]
    elif lo is not None: samples = [lo + 10 ** (-3 + 5 * i / 400) for i in range(400)]
    elif hi is not None: samples = [hi - 10 ** (-3 + 5 * i / 400) for i in range(400)]
    else: samples = [s * 10 ** (-3 + 5 * i / 200) for i in range(200) for s in (1, -1)]
    return statement, truth, samples, kguess



# --- Le equazioni trascendenti (modo equations) -------------------------------
#
# Ogni caso è un'equazione F(x) = G(x) di una famiglia dei libri
# (esponenziali, logaritmi, funzioni trigonometriche su una finestra o su
# tutta la retta, miste) costruita insieme alle sue radici: il generatore le
# conosce dalla costruzione (b^{px + q} = b^{m} ha la radice (m - q)/p, sin x = c
# ha \arcsin c e \pi - \arcsin c più i giri), e le calcola con i decimali a
# 600 cifre, senza chiedere nulla al programma. Le radici senza forma chiusa
# (e^{x} = x + 2) le trova la bisezione dell'oracolo sui decimali.
#
# Il controllo di una risposta SOLVED: l'insieme scritto deve essere un
# insieme di punti (un'equazione con radici isolate non ha intervalli di
# soluzioni), ogni radice vera deve esserci e ogni punto scritto deve essere
# una radice vera. Un numero esatto scritto (2, \frac{\pi}{6}, \log_{2} 5,
# 1 + \sqrt{2}) si calcola con i decimali e deve coincidere con la radice
# fino a 10^{-40}: un'etichetta esatta sbagliata è un BUG anche se è vicina.
# Una radice r_{i} deve stare nella sua scatola della nota. Le famiglie con
# k si controllano per k da -3 a 3.
#
# Poi gli insiemi sbagliati (la regola delle soluzioni): per le equazioni con
# radici scritte esatte, l'enunciato \forall x (condizione \iff insieme) con
# l'insieme giusto e con quattro insiemi sbagliati (una radice spostata di
# \frac{1}{7}, una radice tolta, una radice in più, un punto fuori dal dominio
# messo tra le soluzioni): uno sbagliato dimostrato è un BUG.

def eq_tex_rational(q):
    return frac_tex(Fraction(q))


def eq_dec(q):
    D = _dec()
    q = Fraction(q)
    return D(q.numerator) / D(q.denominator)


def eq_log_tex(b, q):
    """Il testo di \\log_{b} q con q razionale positivo."""
    q = Fraction(q)
    arg = str(q.numerator) if q.denominator == 1 else r'\left(\frac{%d}{%d}\right)' % (q.numerator, q.denominator)
    return r'\log_{%s} %s' % (eq_tex_rational(b), arg)


def eq_power_of(b, r):
    """j con r = b^{j}, j intero tra -6 e 6, o None."""
    for j in range(-6, 7):
        if Fraction(b) ** j == Fraction(r): return j
    return None


def eq_bisect(dF, a, b, steps=220):
    """Una radice di dF in [a, b] con segni opposti agli estremi (Decimal)."""
    fa = dF(a)
    for _ in range(steps):
        m = (a + b) / 2
        fm = dF(m)
        if (fm > 0) == (fa > 0): a, fa = m, fm
        else: b = m
    return (a + b) / 2


def random_equation(rng):
    """Un'equazione: (famiglia, testo della richiesta, finestra (lo, hi) in
    float o None, testo della finestra nella condizione, F in Decimal, radici
    come lista di (Decimal, testo LaTeX o None), periodo per le famiglie o
    None, punto fuori dal dominio o None)."""
    D = _dec()
    pi = d_pi()
    family = rng.choice(['exponential', 'exponential', 'logarithmic', 'logarithmic', 'trigonometric', 'periodic', 'mixed'])
    if family == 'exponential':
        b = rng.choice([2, 3, 5])
        kind = rng.choice(['lin', 'log', 'quad', 'ratio'])
        if kind == 'lin':
            p, q, m = rng.choice([1, 2, 3, -1]), rng.randint(-2, 2), rng.randint(0, 4)
            x0 = Fraction(m - q, p)
            lhs = r'%d^{%s}' % (b, ('' if p == 1 else '-' if p == -1 else str(p)) + 'x' + (' + %d' % q if q > 0 else ' - %d' % -q if q < 0 else ''))
            text = r'%s = %d' % (lhs, b ** m)
            F = lambda x: d_exp((p * x + q) * d_ln(D(b))) - b ** m
            return family, text, None, '', F, [(eq_dec(x0), eq_tex_rational(x0))], None, None
        if kind == 'log':
            c = rng.choice([c for c in (3, 5, 6, 7, 10, 11) if eq_power_of(b, c) is None])
            F = lambda x: d_exp(x * d_ln(D(b))) - c
            return family, r'%d^{x} = %d' % (b, c), None, '', F, [(d_ln(D(c)) / d_ln(D(b)), eq_log_tex(b, c))], None, None
        if kind == 'quad':
            r1, r2 = rng.sample([Fraction(1, b), Fraction(1), Fraction(b), Fraction(b * b), Fraction(2), Fraction(3), Fraction(-1), Fraction(-2)], 2)
            s, p = r1 + r2, r1 * r2
            if s == 0: return None
            text = r'%d^{2x} %s %s%d^{x} %s %s = 0' % (b, '-' if s > 0 else '+', '' if abs(s) == 1 else eq_tex_rational(abs(s)) + r' \cdot ', b,
                                                    '+' if p > 0 else '-', eq_tex_rational(abs(p)))
            F = lambda x: d_exp(2 * x * d_ln(D(b))) - eq_dec(s) * d_exp(x * d_ln(D(b))) + eq_dec(p)
            roots = []
            for r in (r1, r2):
                if r <= 0: continue
                j = eq_power_of(b, r)
                roots.append((d_ln(eq_dec(r)) / d_ln(D(b)), str(j) if j is not None else eq_log_tex(b, r)))
            return family, text, None, '', F, roots, None, None
        b2 = rng.choice([c for c in (2, 3, 5, 7) if c != b])
        k = rng.choice([2, 3, 5])
        F = lambda x: d_exp(x * d_ln(D(b))) - k * d_exp(x * d_ln(D(b2)))
        x0 = d_ln(D(k)) / (d_ln(D(b)) - d_ln(D(b2)))
        return family, r'%d^{x} = %d \cdot %d^{x}' % (b, k, b2), None, '', F, [(x0, None)], None, None
    if family == 'logarithmic':
        kind = rng.choice(['lin', 'sum', 'quad'])
        if kind == 'lin':
            b, p, q, m = rng.choice([2, 3, 10]), rng.choice([1, 2, 3]), rng.randint(-3, 3), rng.randint(0, 3)
            x0 = Fraction(b ** m - q, p)
            arg = ('' if p == 1 else str(p)) + 'x' + (' + %d' % q if q > 0 else ' - %d' % -q if q < 0 else '')
            F = lambda x: d_ln(p * x + q) / d_ln(D(b)) - m
            outside = Fraction(-q, p) - 1
            return family, r'\log_{%d}(%s) = %d' % (b, arg, m), None, '', F, [(eq_dec(x0), eq_tex_rational(x0))], None, outside
        if kind == 'sum':
            d, m = rng.choice([1, 2, 3, -1, -2]), rng.randint(2, 12)
            disc = d * d + 4 * m
            F = lambda x: d_ln(x) + d_ln(x + d) - d_ln(D(m))
            roots, outside = [], None
            for sign in (1, -1):
                val = (-d + sign * D(disc).sqrt()) / 2
                if val > 0 and val + d > 0:
                    sq = math.isqrt(disc)
                    tex = eq_tex_rational(Fraction(-d + sign * sq, 2)) if sq * sq == disc else None
                    roots.append((val, tex))
                else:
                    sq = math.isqrt(disc)
                    if sq * sq == disc: outside = Fraction(-d + sign * sq, 2)
            text = r'\ln x + \ln(x %s %d) = \ln %d' % ('+' if d > 0 else '-', abs(d), m)
            return family, text, None, '', F, roots, None, outside
        a, c = rng.sample([-2, -1, 0, 1, 2, 3], 2)
        s, p = a + c, a * c
        middle = '' if s == 0 else (' - ' if s > 0 else ' + ') + ('' if abs(s) == 1 else str(abs(s))) + r'\ln x'
        text = r'(\ln x)^{2}%s%s = 0' % (middle, '' if p == 0 else (' + %d' % p if p > 0 else ' - %d' % -p))
        F = lambda x: d_ln(x) ** 2 - s * d_ln(x) + p
        roots = [(d_exp(D(r)), '1' if r == 0 else 'e' if r == 1 else r'e^{%d}' % r) for r in (a, c)]
        return family, text, None, '', F, roots, None, None
    if family in ('trigonometric', 'periodic'):
        fn = rng.choice(['sin', 'cos', 'tan'])
        values = {'sin': [('0', 0), (r'\frac{1}{2}', Fraction(1, 2)), (r'-\frac{1}{2}', Fraction(-1, 2)), (r'\frac{\sqrt{2}}{2}', 'r2'), (r'-\frac{\sqrt{3}}{2}', '-r3'), ('1', 1)],
                  'tan': [('0', 0), ('1', 1), ('-1', -1), (r'\sqrt{3}', 'r3t'), (r'\frac{\sqrt{3}}{3}', 'r3/3')]}
        values['cos'] = values['sin']
        ctex, c = rng.choice(values[fn])
        cv = {'r2': D(2).sqrt() / 2, '-r3': -D(3).sqrt() / 2, 'r3t': D(3).sqrt(), 'r3/3': D(3).sqrt() / 3}.get(c) if isinstance(c, str) else eq_dec(c)
        if fn == 'sin':
            t = d_atan(cv / (1 - cv * cv).sqrt()) if abs(cv) < 1 else pi / 2 * (1 if cv > 0 else -1)
            base, period = [t, pi - t], 2 * pi
        elif fn == 'cos':
            t = pi / 2 - (d_atan(cv / (1 - cv * cv).sqrt()) if abs(cv) < 1 else pi / 2 * (1 if cv > 0 else -1))
            base, period = [t, -t], 2 * pi
        else:
            base, period = [d_atan(cv)], pi
        F = (lambda fn, cv: lambda x: (d_sin(x) if fn == 'sin' else d_cos(x) if fn == 'cos' else d_tan(x)) - cv)(fn, cv)
        text = r'\%s x = %s' % (fn, ctex)
        if family == 'periodic':
            return family, text, None, '', F, [(v, None) for v in base], period, None
        windows = [(r'[0, 2\pi]', D(0), 2 * pi), (r'[-\pi, \pi]', -pi, pi), (r'[0, \pi]', D(0), pi), ('[0, 6]', D(0), D(6))]
        wtex, lo, hi = rng.choice(windows)
        roots = []
        for v in base:
            k = ((lo - v) / period).to_integral_value(rounding='ROUND_FLOOR') - 1
            for j in range(int(k), int(k) + 6):
                r = v + j * period
                if lo - D(10) ** -50 <= r <= hi + D(10) ** -50 and all(abs(r - s) > D(10) ** -50 for s, _ in roots):
                    # Il testo: le radici di questi valori sono multipli di \pi/12.
                    q = Fraction(int((12 * r / pi).to_integral_value()), 12)
                    tex = None if abs(eq_dec(q) * pi - r) > D(10) ** -50 else ('0' if q == 0 else
                          ('-' if q < 0 else '') + (r'\pi' if abs(q) == 1 else r'%d\pi' % abs(q) if q.denominator == 1 else
                          r'\frac{\pi}{%d}' % q.denominator if abs(q.numerator) == 1 else r'\frac{%d\pi}{%d}' % (abs(q.numerator), q.denominator)))
                    roots.append((r, tex))
        return family, text, (lo, hi), wtex, F, sorted(roots, key=lambda r: r[0]), None, None
    kind = rng.choice(['xx', 'xbx', 'exl', 'lnx', 'xlnx'])
    if kind == 'xx':
        n = rng.choice([2, 3])
        return family, r'x^{x} = %d' % (n ** n), (D(1), D(4)), '[1, 4]', lambda x: d_exp(x * d_ln(x)) - n ** n, [(D(n), str(n))], None, None
    if kind == 'xbx':
        b, n = rng.choice([2, 3]), rng.choice([1, 2, 3])
        return family, r'x \cdot %d^{x} = %d' % (b, n * b ** n), (D(0), D(5)), '[0, 5]', lambda x: x * d_exp(x * d_ln(D(b))) - n * b ** n, [(D(n), str(n))], None, None
    if kind == 'exl':
        c = rng.choice([2, 3])
        F = lambda x: d_exp(x) - x - c
        roots = [(eq_bisect(F, D(-c - 1), D(0)), None), (eq_bisect(F, D(0), D(c)), None)]
        return family, r'e^{x} = x + %d' % c, None, '', F, roots, None, None
    if kind == 'lnx':
        a = rng.choice([1, 2, 3])
        return family, r'\ln x = %s(1 - x)' % ('' if a == 1 else str(a)), (D(1) / 2, D(2)), r'[\frac{1}{2}, 2]', lambda x: d_ln(x) - a * (1 - x), [(D(1), '1')], None, None
    q = rng.choice([1, 2])
    return family, r'x \ln x = %s' % ('e' if q == 1 else r'2e^{2}'), (D(1), D(10)), '[1, 10]', lambda x: x * d_ln(x) - q * d_exp(D(q)), [(d_exp(D(q)), 'e' if q == 1 else r'e^{2}')], None, None


class EqUnreadable(Exception):
    """Una risposta che il lettore delle equazioni non sa leggere."""


def eq_eval(tok, i, k):
    """Legge e calcola (Decimal) un'espressione dai token tok da i; ritorna
    (valore, nuovo i). La grammatica è quella dei testi del programma:
    somme, prodotti per accostamento o \\cdot, potenze ^{...}, \\frac, \\sqrt,
    \\ln, \\log_{b}, \\pi, e, k, gruppi \\left( \\right) e { }."""
    D = _dec()

    def peek(j): return tok[j] if j < len(tok) else None

    def atom(j):
        t = peek(j)
        if t is None: raise EqUnreadable('end')
        if t.isdigit(): return D(int(t)), j + 1
        if t == '\\pi': return d_pi(), j + 1
        if t == 'e': return D(1).exp(), j + 1
        if t == 'k': return D(k), j + 1
        if t == '\\frac':
            a, j = group(j + 1); b, j = group(j)
            return a / b, j
        if t == '\\sqrt':
            n = 2
            j += 1
            if peek(j) == '[': n = int(tok[j + 1]); j += 3
            a, j = group(j)
            return d_exp(d_ln(a) / n) if a > 0 else D(0), j
        if t == '\\ln':
            a, j = arg(j + 1)
            return d_ln(a), j
        if t == '\\log':
            if peek(j + 1) != '_': raise EqUnreadable('log without base')
            if peek(j + 2) == '{': b, j = group(j + 2)
            else: b, j = D(int(tok[j + 2])), j + 3
            a, j = arg(j)
            return d_ln(a) / d_ln(b), j
        if t in ('\\left(', '(', '{'):
            close = {'\\left(': '\\right)', '(': ')', '{': '}'}[t]
            v, j = expr(j + 1)
            if peek(j) != close: raise EqUnreadable('unclosed group')
            return v, j + 1
        raise EqUnreadable(t)

    def arg(j):
        if peek(j) in ('\\left(', '(', '{'): return atom(j)
        return atom(j)

    def group(j):
        if peek(j) != '{': raise EqUnreadable('group')
        v, j = expr(j + 1)
        if peek(j) != '}': raise EqUnreadable('unclosed brace')
        return v, j + 1

    def power(j):
        base_is_e = peek(j) == 'e'
        v, j = atom(j)
        if peek(j) == '^':
            if peek(j + 1) == '{': e, j = group(j + 1)
            else: e, j = D(int(tok[j + 1])), j + 2
            if base_is_e: return d_exp(e), j
            if e == e.to_integral_value(): return v ** int(e), j
            return d_exp(e * d_ln(v)), j
        return v, j

    def product(j):
        v, j = power(j)
        while peek(j) is not None and peek(j) not in ('+', '-', '}', '\\right)', ')'):
            if peek(j) == '\\cdot': j += 1
            w, j = power(j)
            v *= w
        return v, j

    def expr(j):
        sign = 1
        if peek(j) == '-': sign, j = -1, j + 1
        v, j = product(j)
        v *= sign
        while peek(j) in ('+', '-'):
            op = tok[j]
            w, j = product(j + 1)
            v = v + w if op == '+' else v - w
        return v, j

    return expr(i)


def eq_points(detail, note):
    """I punti dell'insieme scritto: [(valore Decimal o funzione di k,
    esatto?, scatola o None)]; None per \\nexists. Un pezzo che non è
    x = E (un intervallo) solleva EqUnreadable con 'interval'."""
    if detail.startswith('\\nexists'): return []
    boxes = {}
    for m in re.finditer(r'\((-?[\d.e+-]+) < r_\{(\d+)\} < (-?[\d.e+-]+)\)', note or ''):
        boxes[m.group(2)] = (float(m.group(1)), float(m.group(3)))
    out = []
    for piece in split_top(detail, ' \\lor '):
        piece = piece.strip()
        if piece.startswith('\\left(') and piece.endswith('\\right)'): piece = piece[6:-7]
        parts = split_top(piece, ' \\land ')
        head = parts[0].strip()
        if not head.startswith('x = '): raise EqUnreadable('interval: ' + piece[:80])
        body = head[4:]
        m = re.fullmatch(r'r_\{(\d+)\}', body)
        if m:
            if m.group(1) not in boxes: raise EqUnreadable('root without box')
            out.append(('box', boxes[m.group(1)]))
            continue
        out.append(('exact', tokens(body), len(parts) > 1 or 'k' in tokens(body)))
    return out


def eq_check(case, verdict, report, label):
    family, text, window, wtex, F, roots, period, outside = case
    detail, note = verdict.get('detail') or '', verdict.get('note') or ''
    D = _dec()
    try:
        points = eq_points(detail, note)
    except (EqUnreadable, Unreadable) as why:
        if 'interval' in str(why):
            print(f'BUG {label}: an equation with isolated roots is answered with an interval: {detail[:200]}')
            report['bugs'] += 1
        else:
            print(f'SUSPECT {label}: the answer cannot be read ({why}): {detail[:200]}')
            report['suspect'] += 1
        return
    # Le radici vere nel tratto controllato: per le famiglie quelle in
    # [-15, 15], dai giri da -8 a 8, contro i punti scritti per k da -12 a 12
    # (un periodo è almeno \pi: bastano tutti e due).
    truth = []
    if period is None: truth = [r for r, _ in roots]
    else:
        for r, _ in roots:
            for j in range(-8, 9): truth.append(r + j * period)
    lo_check, hi_check = (D(-16), D(16)) if period is not None else (D(-10 ** 9), D(10 ** 9))
    written = []
    for p in points:
        if p[0] == 'box':
            written.append((D(repr((p[1][0] + p[1][1]) / 2)), D(repr(p[1][1] - p[1][0])) / 2 + D(10) ** -12, False))
            continue
        ks = range(-12, 13) if p[2] else [0]
        for k in ks:
            try:
                v, end = eq_eval(p[1], 0, k)
                if end != len(p[1]): raise EqUnreadable('trailing text')
            except (EqUnreadable, ArithmeticError, ValueError, Undefined) as why:
                print(f'SUSPECT {label}: a written root cannot be computed ({why}): {detail[:200]}')
                report['suspect'] += 1
                return
            written.append((v, D(10) ** -40, True))
    # Ogni radice vera c'è, ogni punto scritto è una radice vera.
    for t in truth:
        if not (lo_check + 1 <= t <= hi_check - 1): continue
        if not any(abs(v - t) <= tol * (1 + abs(t)) for v, tol, _ in written):
            print(f'BUG {label}: the root {float(t):.12g} is missing from the answer {detail[:200]}')
            report['bugs'] += 1
            return
    for v, tol, exact in written:
        if not (lo_check + 1 <= v <= hi_check - 1): continue
        if not any(abs(v - t) <= tol * (1 + abs(t)) for t in truth):
            print(f'BUG {label}: the written {"exact " if exact else ""}root {float(v):.15g} is not a root ({detail[:200]})')
            report['bugs'] += 1
            return
    report['agreed'] += 1


def eq_wrong_sets(case, rng):
    """L'insieme giusto e quattro insiemi sbagliati, scritti come risposte."""
    family, text, window, wtex, F, roots, period, outside = case
    if period is not None or not roots or any(t is None for _, t in roots): return None
    texts = [t for _, t in sorted(roots, key=lambda r: r[0])]
    def written(ts): return ' \\lor '.join('x = %s' % t for t in ts) if ts else '\\nexists x \\in \\mathbb{R}'
    right = written(texts)
    i = rng.randrange(len(texts))
    moved = texts[:i] + ['%s + \\frac{1}{7}' % texts[i]] + texts[i + 1:]
    missing = texts[:i] + texts[i + 1:]
    extra = texts + ['\\frac{1}{3}' if '\\frac{1}{3}' not in texts else '\\frac{1}{5}']
    wrong = [('a root moved', written(moved)), ('a root missing', written(missing)), ('an extra root', written(extra))]
    if outside is not None: wrong.append(('a point outside the domain included', written(texts + [eq_tex_rational(outside)])))
    return right, wrong


def eq_statement(case, answer):
    family, text, window, wtex, F, roots, period, outside = case
    condition = text if not wtex else {
        r'[0, 2\pi]': r'0 \le x \land x \le 2\pi \land ' + text, r'[-\pi, \pi]': r'-\pi \le x \land x \le \pi \land ' + text,
        r'[0, \pi]': r'0 \le x \land x \le \pi \land ' + text, '[0, 6]': r'0 \le x \land x \le 6 \land ' + text,
        '[1, 4]': r'1 \le x \land x \le 4 \land ' + text, '[0, 5]': r'0 \le x \land x \le 5 \land ' + text,
        r'[\frac{1}{2}, 2]': r'\frac{1}{2} \le x \land x \le 2 \land ' + text, '[1, 10]': r'1 \le x \land x \le 10 \land ' + text}[wtex]
    return r'\forall x \in \mathbb{R}\ \left( \left(%s\right) \iff \left(%s\right) \right)' % (condition, answer)


def run_equations(args, binary):
    rng = random.Random(args.seed)
    cases = []
    while len(cases) < args.cases:
        made = random_equation(rng)
        if made: cases.append(made)
    requests = [r'\{x \in %s \mid %s\}' % (c[3] or r'\mathbb{R}', c[1]) for c in cases]
    sets = [eq_wrong_sets(c, rng) for c in cases]
    statements = []
    for i, s in enumerate(sets):
        if not s or rng.random() > args.sets: continue
        statements.append((i, 'right', eq_statement(cases[i], s[0])))
        for what, w in s[1]: statements.append((i, what, eq_statement(cases[i], w)))
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as pool:
        verdicts = list(pool.map(lambda t: ask(binary, t, args.timeout), requests))
        proofs = list(pool.map(lambda t: ask(binary, t[2], args.timeout), statements))
    report = {'mode': 'equations', 'cases': len(cases), 'bugs': 0, 'suspect': 0, 'agreed': 0,
              'exact_certified': 0, 'exact_uncertified': 0, 'intervals': 0, 'not_solved': 0, 'by_family': {},
              'right_sets_proved': 0, 'right_sets': 0, 'wrong_sets': 0, 'wrong_sets_refuted': 0}
    results = []
    for n, (case, statement, verdict) in enumerate(zip(cases, requests, verdicts)):
        label = f'equation {n + 1} ({case[0]})'
        results.append({**verdict, 'label': label, 'statement': statement})
        fam = report['by_family'].setdefault(case[0], {'exact_certified': 0, 'exact_uncertified': 0, 'intervals': 0, 'not_solved': 0})
        if verdict.get('outcome') != 'SOLVED':
            kind = 'not_solved'
            if verdict.get('outcome') in ('CRASH', 'TIMEOUT'):
                print(f'SUSPECT {label}: {verdict.get("outcome")}: {statement}')
                report['suspect'] += 1
        elif 'r_{' in (verdict.get('detail') or ''): kind = 'intervals'
        else: kind = 'exact_certified' if verdict.get('accepted') else 'exact_uncertified'
        report[kind] += 1; fam[kind] += 1
        if verdict.get('outcome') == 'SOLVED': eq_check(case, verdict, report, f'{label} {statement}')
    for (i, what, statement), verdict in zip(statements, proofs):
        results.append({**verdict, 'label': f'set {what} of equation {i + 1}', 'statement': statement})
        if what == 'right':
            report['right_sets'] += 1
            report['right_sets_proved'] += verdict.get('outcome') == 'PROVED'
            if verdict.get('outcome') == 'REFUTED':
                print(f'BUG set of equation {i + 1}: the right solution set is declared false: {statement}')
                report['bugs'] += 1
            continue
        report['wrong_sets'] += 1
        report['wrong_sets_refuted'] += verdict.get('outcome') == 'REFUTED'
        if verdict.get('outcome') == 'PROVED':
            print(f'BUG set of equation {i + 1}: a wrong solution set ({what}) is proved: {statement}')
            report['bugs'] += 1
    return report, results


def main():
    repository = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--source', type=Path, default=repository / 'quaerens' / 'main.c')
    parser.add_argument('--jobs', type=int, default=4)
    parser.add_argument('--timeout', type=int, default=120)
    parser.add_argument('--verdicts', type=Path, help='a results.json of an earlier run: its verdicts are checked again, without running the program')
    sub = parser.add_subparsers(dest='mode', required=True)
    logs = sub.add_parser('logs')
    logs.add_argument('--seed', type=int, default=20261210)
    logs.add_argument('--cases', type=int, default=30)
    can = sub.add_parser('cancellations')
    can.add_argument('--seed', type=int, default=20261209)
    can.add_argument('--cases', type=int, default=30)
    fam = sub.add_parser('families')
    fam.add_argument('--seed', type=int, default=20261208)
    fam.add_argument('--cases', type=int, default=60)
    equ = sub.add_parser('equations')
    equ.add_argument('--seed', type=int, default=20261211)
    equ.add_argument('--cases', type=int, default=80)
    equ.add_argument('--sets', type=float, default=0.5, help='probability of testing the right and wrong solution sets of an equation')
    cor = sub.add_parser('corpus')
    cor.add_argument('--items', default='1-60')
    cor.add_argument('--windows', default=','.join(WINDOWS))
    args = parser.parse_args()

    source = args.source.resolve()
    work = args.work.resolve()
    if any(work == root or root in work.parents for root in (repository, source.parent)):
        parser.error('--work must be outside the repository')
    work.mkdir(parents=True, exist_ok=True)
    binary = None if args.verdicts else build(work, source)
    if not args.verdicts and not binary:
        print('BUILD FAILED; see', work / 'build.log')
        return 2

    if args.mode == 'equations':
        report, results = run_equations(args, binary)
        (work / 'results.json').write_text(json.dumps(results, indent=1) + '\n')
        (work / 'summary.json').write_text(json.dumps(report, indent=1) + '\n')
        print(json.dumps(report, sort_keys=True))
        return 1 if report['bugs'] else 0

    # I casi: (etichetta, enunciato, verità, campioni).
    cases = []
    if args.mode == 'logs':
        rng = random.Random(args.seed)
        for i in range(args.cases):
            statement, truth, samples = random_logs(rng)
            cases.append((f'logs {i + 1}', statement, truth, samples, None))
    elif args.mode == 'cancellations':
        rng = random.Random(args.seed)
        for i in range(args.cases):
            statement, truth, samples = random_cancellation(rng)
            cases.append((f'cancellation {i + 1}', statement, truth, samples, None))
    elif args.mode == 'families':
        rng = random.Random(args.seed)
        while len(cases) < args.cases:
            made = random_family(rng)
            if made: cases.append((f'family {len(cases) + 1}', made[0], made[1], made[2], made[3]))
    else:
        block = (source.parent / 'tests' / 'all.tex').read_text()
        start = block.index('% FILE: transcendental_benchmark\n')
        end = block.find('\n% FILE: ', start + 10)
        items = re.findall(r'\\item \$\\displaystyle (.*)\$', block[start:end])
        a, _, b = args.items.partition('-')
        chosen = range(int(a), int(b or a) + 1)
        for n in chosen:
            text = items[n - 1]
            m = re.fullmatch(r'\\\{x \\in \\mathbb\{R\} \\mid (.*)\\\}', text)
            if not m: raise SystemExit(f'item {n} has an unexpected form')
            body = m.group(1)
            positive = body.startswith('x > 0 \\land ')
            for w in args.windows.split(','):
                statement = r'\{x \in %s \mid %s\}' % (WINDOW_TEX[w], body)
                window = WINDOWS[w]
                if window: samples = [window[0] + (window[1] - window[0]) * (i + 0.5) / 2000 for i in range(2000)]
                else: samples = [s * 10 ** (-3 + 6 * i / 1000) for i in range(1000) for s in (1, -1)]
                if not _DF: _DF.update(_df())
                # 41-50 con l'oracolo decimale, più lento: 200 punti.
                oracle = corpus_truth if n in F else decimal_truth if n in _DF else None
                if oracle is decimal_truth: samples = samples[::10]
                truth = (lambda n, positive, window, oracle: lambda x: (0 if window and not window[0] <= x <= window[1] else oracle(n, x, positive)))(n, positive, window, oracle) if oracle else None
                cases.append((f'item {n} window {w}', statement, truth, samples, None))

    report = {'mode': args.mode, 'cases': len(cases), 'solved': 0, 'accepted': 0, 'agreed': 0, 'bugs': 0, 'suspect': 0,
              'unchecked_solved': 0, 'checked_points': 0, 'outcomes': {}}
    results = []
    if args.verdicts:
        # I verdetti di un'altra esecuzione, per enunciato.
        stored = {r['statement']: r for r in json.loads(args.verdicts.read_text())}
        verdicts = [stored.get(c[1], {'outcome': 'MISSING'}) for c in cases]
    else:
        with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as pool:
            verdicts = list(pool.map(lambda c: ask(binary, c[1], args.timeout), cases))
    for (label, statement, truth, samples, kguess), verdict in zip(cases, verdicts):
        outcome = verdict.get('outcome')
        report['outcomes'][outcome] = report['outcomes'].get(outcome, 0) + 1
        results.append({**verdict, 'label': label, 'statement': statement})
        if outcome == 'CRASH':
            print(f'SUSPECT {label}: the program stopped: {verdict.get("reason", "")[:200]}')
            report['suspect'] += 1
        if outcome != 'SOLVED': continue
        report['solved'] += 1
        report['accepted'] += verdict.get('accepted', 0)
        if truth is None: report['unchecked_solved'] += 1; continue
        compare(verdict, truth, samples, label, report, kguess)
    (work / 'results.json').write_text(json.dumps(results, indent=1) + '\n')
    (work / 'summary.json').write_text(json.dumps(report, indent=1) + '\n')
    print(json.dumps(report, sort_keys=True))
    return 1 if report['bugs'] else 0


if __name__ == '__main__':
    sys.exit(main())
