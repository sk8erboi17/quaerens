"""Fuzzing differenziale delle triple di Hoare (Quaerens CS, in main.c).

Uso:
    python3 -I fuzz_programs.py <mathresearcher> <seme> <quante> <cartella di lavoro>

Le triple le decide Quaerens CS, cioè mathresearcher con --cs come prima
opzione (fino al 7 dicembre 2026 era il programma a sé quaerens-cs).

Genera triple

    \\forall a, b \\in S\\ \\forall x, y, ... \\in T\\ \\{P\\}\\ C\\ \\{Q\\}

(o con le quadre, la correttezza totale) e richieste di queste famiglie:

  - programmi senza cicli, assegnamenti e asserzioni, con la
    postcondizione calcolata qui per sostituzione e a volte spostata di
    poco;
  - un \\mathbf{if} con i due rami, e la postcondizione che dice cosa fa
    ciascuno;
  - cicli dei libri, con l'invariante e la misura giusti: somme
    con passo costante e lineare, moltiplicazione per somme, divisione per
    sottrazioni, conto alla rovescia, due cicli annidati; con i coefficienti
    a caso, e a volte un errore (la postcondizione spostata di uno, un
    coefficiente dell'invariante cambiato, una misura che non scende, il
    passo del corpo o la guardia cambiati);
  - quoziente e resto della divisione euclidea, per un numero o per una
    lettera che può valere zero, con la loro definizione come
    postcondizione, a volte sbagliata come se la divisione fosse quella
    troncata del C;
  - lo scambio con lo xor, a volte con un passo in meno;
  - l'assegnamento simultaneo, con la postcondizione calcolata con i
    valori di prima;
  - la dichiarazione \\mathbf{var}, con una postcondizione che deve valere
    per ogni valore della lettera dichiarata;
  - un test che divide solo dove il divisore non è zero, a volte con i due
    membri del \\land scambiati (allora divide per zero);
  - le richieste: la precondizione più debole [?] C [Q] o liberale
    \\{?\\} C \\{Q\\}, la postcondizione più forte \\{P\\} C \\{?\\} e
    \\operatorname{Def}(E), di programmi senza cicli.

L'oracolo non calcola condizioni di verifica: esegue il programma, con gli
interi di Python, da tutti gli ingressi di una finestra in cui vale la
precondizione, e guarda due cose.

  - Una violazione vera: la postcondizione falsa alla fine, un'asserzione
    falsa, una lettera fuori dal suo insieme. La tripla è falsa.
  - Una violazione delle annotazioni in uno stato raggiunto: un invariante
    falso in testa al ciclo, una misura negativa o che non scende (con le
    quadre). La tripla può essere vera, ma il generatore delle condizioni di
    verifica è corretto: se tutte le condizioni valgono, ogni esecuzione da
    P rispetta le annotazioni (Nipkow e Klein, Concrete Semantics, 12.4).
    Quindi una condizione è falsa, e DIMOSTRATO sarebbe un errore.

Nessuna violazione nella finestra non dimostra nulla: la finestra è finita.

Per una richiesta l'oracolo legge la risposta (un lettore delle condizioni,
scritto qui) e la confronta con l'esecuzione. Per la precondizione: in
ogni stato della finestra la risposta deve valere esattamente dove
l'esecuzione finisce bene con Q (con una dichiarazione, per ogni valore
della lettera dichiarata nella finestra larga). Per la postcondizione: gli
stati finali raggiunti dagli stati iniziali di una finestra larga in cui
vale P devono rendere vera la risposta, e uno stato della finestra stretta
che la rende vera senza essere raggiunto è sospetto (può venire da fuori).
Per \\operatorname{Def}(E): la risposta vale esattamente dove E si calcola
senza dividere per zero, valutando da sinistra.

Le famiglie con le dichiarazioni (lo stadio 2): una funzione ricorsiva
F(n) = \\mathbf{if}\\ n \\le 0\\ \\mathbf{then}\\ c\\ \\mathbf{else}\\ F(n - 1) + k\\ \\mathbf{fi}
con la misura n e la postcondizione n \\ge 0 \\implies F(n) = c + kn,
chiamata da una tripla; un metodo r := ka + m con una precondizione,
chiamato da una tripla con un argomento che a volte esce dalla
precondizione; le richieste con una chiamata di una funzione non
ricorsiva o di un metodo dalla postcondizione esatta, e
\\operatorname{Def} di una chiamata di una funzione con la precondizione.
Gli errori: la postcondizione sbagliata di uno, una misura che non scende
o che manca, la ricorsione che va verso l'alto (non finisce), un corpo
che non rispetta la postcondizione, un contratto troppo debole per chi
chiama, la postcondizione della tripla spostata.

I buchi (lo stadio S, capitolo C14 di main.c): nelle famiglie dei cicli,
a volte l'invariante, e con le quadre la misura, diventano un punto
interrogativo, \\mathbf{invariant}\\ ? e \\mathbf{decreases}\\ ?, e il motore
deve trovarli; nella famiglia della funzione ricorsiva lo sono la misura
e a volte la postcondizione, \\mathbf{ensures}\\ ?. Le esecuzioni dell'oracolo non guardano i buchi; se il
verdetto è DIMOSTRATO, l'oracolo legge dal motivo l'invariante e la misura
trovati ("the invariant of loop 1, $...$", "the measure of loop 1, $...$"),
li rimette al posto dei buchi e rifà le esecuzioni: un invariante falso in
testa a un giro raggiunto, o una misura negativa o che non scende, è un BUG,
come un'annotazione scritta sbagliata con DIMOSTRATO. È il controllo
indipendente di ciò che la sintesi trova, fatto qui senza le condizioni di
verifica.

L'oracolo esegue le chiamate con i corpi veri, e controlla da sé:

  - ogni dichiarazione con un corpo, da ogni ingresso della finestra in
    cui vale la sua precondizione: il corpo finisce, senza uscire da una
    precondizione, con la postcondizione vera; se no la voce è falsa (e
    Quaerens CS può dirlo con l'ingresso della dichiarazione, che si riesegue);
  - a ogni chiamata ricorsiva, la misura del chiamato è minore di quella
    del chiamante, che è \\ge 0 (Leino, Program Proofs, 3.1): se no, o se
    una dichiarazione ricorsiva non ha misura, una condizione di verifica
    è falsa;
  - per un metodo, la tripla con ogni risultato della finestra larga che
    la postcondizione del metodo permette, non solo quello del corpo: chi
    chiama conosce solo il contratto, e un risultato permesso che rompe
    la tripla rende falsa una sua condizione.

Gli array (lo stadio 3, capitolo C3b di main.c): le lettere di
\\mathbb{Z}^{*}, lette a[i] e aggiornate a[i] := E, con le condizioni
"per ogni k" sui loro elementi. Le famiglie: riempire un array, con un
valore o con una funzione dell'indice; copiarne uno in un altro con uno
spostamento; il massimo o il minimo; la ricerca lineare con la guardia che
legge a[i]; il conto degli elementi sopra una soglia; riempire scendendo
dall'ultimo elemento. Gli errori: la guardia che lascia leggere o
scrivere fuori dall'array, la postcondizione spostata, l'invariante che
dice un elemento di troppo, una misura che non scende, la precondizione
sulle lunghezze tolta, la guardia con i due membri del \\land scambiati.
L'oracolo esegue con le liste di Python, da tutti gli array di lunghezza
fino a 3 con elementi tra -1 e 2: una lettura o una scrittura fuori
dall'array in un comando è una violazione vera; in un'annotazione la
lettura non ha valore e l'esecuzione non conta. Un "per ogni k" si
valuta qui provando ogni k tra -12 e 12, senza guardare i limiti della
guardia (gli array sono corti: fuori la guardia è falsa), cioè con un
metodo diverso da quello di Quaerens CS. Anche l'invariante trovato dalla
sintesi si rilegge con quantificatori ed elementi, e si controlla in ogni
stato raggiunto.

Le funzioni sugli array (capitolo C3c di main.c): F(a, n), la somma dei
primi n elementi trasformati (c a[k] + d) o il conto di quelli sopra una
soglia, definita per ricorrenza con la misura n e la precondizione
n \\le len(a), e un ciclo che la calcola, in avanti o all'indietro, con
l'invariante s = F(a, k) (o s + F(a, k) = F(a, len(a))). Gli errori: la
postcondizione spostata, il passo del corpo con un uno in più, l'inizio da
1, l'invariante con un uno in più. L'oracolo esegue la funzione con il suo
corpo sull'array intero, e controlla la dichiarazione da ogni array della
finestra (lunghezza fino a 2, elementi tra -1 e 2) e ogni n tra -4 e 4.

Le famiglie dell'audit di consolidamento (9 dicembre 2026), da sole con
le variabili d'ambiente DEFINEDNESS=1, NONTERMINATION=1, LOOP_REQUESTS=1
e UPDATE_REQUESTS=1 (e MULTISETS=1 per i multinsiemi, uguali e diversi):

  - defined_operands: la condizione di un comando con un operando che può
    non essere definito (un quoziente per zero, una lettura o un tratto o
    un aggiornamento fuori dall'array) prima di una costante che decide
    il valore, A \\lor \\mathbf{true}; l'oracolo esegue da sinistra, come
    Quaerens CS dice di fare, e un'esecuzione che fallisce rende falsa la
    tripla;
  - nonterminating: cicli con le quadre che a volte non finiscono;
    l'oracolo vede uno stato che torna uguale in testa al ciclo (le
    esecuzioni qui sono deterministiche), e DIMOSTRATO è un BUG;
  - loop_request: [?] e \\{?\\} di un ciclo annotato; dove la risposta vale
    ogni esecuzione deve finire bene, e la precondizione delle annotazioni
    (annotated_pre(), calcolata eseguendo il corpo da ogni valore delle
    lettere assegnate in una finestra larga) non deve avere testimoni
    contro;
  - loop_sp_request: \\{P\\}\\ C\\ \\{?\\} di un ciclo annotato (con
    LOOP_REQUESTS=1 anche lei); ogni esecuzione da P che finisce deve
    finire dove la risposta vale, e nessun giro raggiunto deve avere
    l'invariante falso;
  - update_request: \\{P\\}\\ C\\ \\{?\\} dopo uno o due aggiornamenti di un
    array; gli stati finali raggiunti da una finestra larga devono rendere
    vera la risposta.

BUG: DIMOSTRATO con una violazione, vera o delle annotazioni; FALSO con un
ingresso che, rieseguito qui, non manca la promessa (o non sta negli
insiemi, o non soddisfa P); un passo scartato dal controllo indipendente;
un numero di risposte diverso da quello delle triple.
SUSPECT: DIMOSTRATO con le quadre, ma un'esecuzione supera il tetto dei
passi qui (BUG se torna allo stesso stato: non finisce mai).
NOTE: NON DIMOSTRATO mentre la finestra trova un ingresso piccolo che
smentisce la tripla (la finestra di Quaerens CS lo avrebbe dovuto trovare); una
tripla che Quaerens CS non legge (un errore di questo generatore).

Per le richieste, BUG: una risposta RISOLTA che la finestra smentisce, o
che il lettore di qui non legge; SUSPECT: uno stato della finestra stretta
in cui vale la postcondizione più forte data senza che la finestra larga lo
raggiunga, o una precondizione con una dichiarazione falsa in uno stato
che la finestra larga non smentisce. Una richiesta NON DIMOSTRATA si conta
soltanto: la semplificazione non è completa.
"""
import itertools
import os
import random
import re
import subprocess
import sys

QCS, SEED, COUNT, WORK = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
rnd = random.Random(SEED)

# Gli insiemi: il nome LaTeX e il più piccolo elemento (None per Z).
SETS = {"Z": (r"\mathbb{Z}", None), "N0": (r"\mathbb{N}_{0}", 0), "N": (r"\mathbb{N}", 1), "A": (r"\mathbb{Z}^{*}", None)}
RADIUS = 4          # la finestra: gli interi da -RADIUS a RADIUS, nei loro insiemi
STEPS = 20000       # tetto dei passi di un'esecuzione dell'oracolo


# ---------------------------------------------------------------------------
# Gli alberi: espressioni, condizioni, comandi. Tuple, con il tipo in testa.
# ---------------------------------------------------------------------------

def num(n):
    return ("num", n)


def var(x):
    return ("var", x)


def add(a, b):
    return ("add", a, b)


def sub(a, b):
    return ("sub", a, b)


def mul(a, b):
    return ("mul", a, b)


def div(a, b):
    return ("div", a, b)


def mod(a, b):
    return ("mod", a, b)


def xor(a, b):
    return ("xor", a, b)


def cmp(rel, a, b):
    return ("cmp", rel, a, b)


def conj(*cs):
    out = cs[0]
    for c in cs[1:]:
        out = ("and", out, c)
    return out


TRUE = ("true",)
FALSE = ("false",)


def call(name, *args):
    """La chiamata della funzione name, dentro un'espressione."""
    return ("call", name, list(args))


def read(a, i):
    """L'elemento a[i] dell'array a (capitolo C3b di main.c)."""
    return ("read", a, i)


def length(a):
    r"""\operatorname{len}(a)."""
    return ("len", a)


def mset(term, lo=None, hi=None):
    r"""Il multinsieme \operatorname{mset}(term) degli elementi di term, o
    quello degli indici k con lo <= k < hi; term è un array o un array
    aggiornato (update())."""
    return ("mset", term, lo, hi)


def update(term, i, v):
    r"""L'array term aggiornato: term[i \leftarrow v]."""
    return ("upd", term, i, v)


def forall(letters, body):
    """Per ogni valore intero delle lettere letters vale body."""
    return ("forall", letters, body)


def exists(letters, body):
    """Per qualche valore intero delle lettere letters vale body."""
    return ("exists", letters, body)


def ite(c, a, b):
    r"""L'espressione condizionale \mathbf{if}\ c\ \mathbf{then}\ a\ \mathbf{else}\ b\ \mathbf{fi}."""
    return ("ite", c, a, b)


# ---------------------------------------------------------------------------
# La scrittura nella notazione di Quaerens CS (INSTRUCTION.md, 5.12). Ogni
# sottoespressione composta va tra parentesi: la precedenza non è ciò che si
# vuole mettere alla prova qui, e una parentesi in più si legge sempre.
# ---------------------------------------------------------------------------

def tex_expr(e, top=True):
    kind = e[0]
    if kind == "hole":
        return "?"
    if kind == "num":
        return str(e[1]) if e[1] >= 0 else "(-%d)" % -e[1]
    if kind == "var":
        return e[1]
    if kind == "read":
        return "%s[%s]" % (e[1], tex_expr(e[2]))
    if kind == "len":
        return "\\operatorname{len}(%s)" % e[1]
    if kind == "upd":
        return "%s[%s \\leftarrow %s]" % (tex_expr(e[1]), tex_expr(e[2]), tex_expr(e[3]))
    if kind == "mset":
        bounds = "" if e[2] is None else ", %s, %s" % (tex_expr(e[2]), tex_expr(e[3]))
        return "\\operatorname{mset}(%s%s)" % (tex_expr(e[1]), bounds)
    if kind == "pow":
        return "%s^{%d}" % (tex_expr(e[1], False), e[2])
    if kind == "call":
        return "\\operatorname{%s}(%s)" % (e[1], ", ".join(tex_expr(a) for a in e[2]))
    if kind == "ite":
        text = "\\mathbf{if}\\ %s\\ \\mathbf{then}\\ %s\\ \\mathbf{else}\\ %s\\ \\mathbf{fi}" % (
            tex_cond(e[1]), tex_expr(e[2]), tex_expr(e[3]))
        return text if top else "(" + text + ")"
    op = {"add": " + ", "sub": " - ", "mul": " \\cdot ", "div": " \\operatorname{div} ", "mod": " \\bmod ",
          "xor": " \\operatorname{xor} "}[kind]
    text = tex_expr(e[1], False) + op + tex_expr(e[2], False)
    return text if top else "(" + text + ")"


RELATIONS = {"=": "=", "ne": "\\ne", "<": "<", "le": "\\le", ">": ">", "ge": "\\ge"}


def tex_cond(c):
    kind = c[0]
    if kind == "hole":
        return "?"
    if kind == "true":
        return "\\mathbf{true}"
    if kind == "false":
        return "\\mathbf{false}"
    if kind == "cmp":
        return "%s %s %s" % (tex_expr(c[2]), RELATIONS[c[1]], tex_expr(c[3]))
    if kind == "not":
        return "\\lnot (%s)" % tex_cond(c[1])
    if kind in ("forall", "exists"):
        return "\\%s %s \\in \\mathbb{Z}\\ (%s)" % (kind, ", ".join(c[1]), tex_cond(c[2]))
    op = {"and": " \\land ", "or": " \\lor ", "implies": " \\implies "}[kind]
    return "(%s)%s(%s)" % (tex_cond(c[1]), op, tex_cond(c[2]))


def tex_command(c):
    kind = c[0]
    if kind == "assign":
        return "%s := %s" % (c[1], tex_expr(c[2]))
    if kind == "store":
        return "%s[%s] := %s" % (c[1], tex_expr(c[2]), tex_expr(c[3]))
    if kind == "multi":
        return "%s := %s" % (", ".join(c[1]), ", ".join(tex_expr(e) for e in c[2]))
    if kind == "var":
        return "\\mathbf{var}\\ %s" % c[1] + (" := %s" % tex_expr(c[2]) if len(c) > 2 else "")
    if kind == "seq":
        return "%s;\\ %s" % (tex_command(c[1]), tex_command(c[2]))
    if kind == "if":
        return "\\mathbf{if}\\ %s\\ \\mathbf{then}\\ %s\\ \\mathbf{else}\\ %s\\ \\mathbf{fi}" % (
            tex_cond(c[1]), tex_command(c[2]), tex_command(c[3]))
    if kind == "while":
        text = "\\mathbf{while}\\ %s\\ \\mathbf{invariant}\\ %s" % (tex_cond(c[1]), tex_cond(c[2]))
        if c[3] is not None:
            text += "\\ \\mathbf{decreases}\\ %s" % tex_expr(c[3])
        return text + "\\ \\mathbf{do}\\ %s\\ \\mathbf{od}" % tex_command(c[4])
    if kind in ("assert", "assume"):
        return "\\mathbf{%s}\\ %s" % (kind, tex_cond(c[1]))
    if kind == "callm":
        head = "\\operatorname{%s}(%s)" % (c[2], ", ".join(tex_expr(a) for a in c[3]))
        return "%s := %s" % (", ".join(c[1]), head) if c[1] else head
    return "\\mathbf{skip}"


def tex_declaration(d):
    """Una dichiarazione: un dizionario con kind ("function" o "method"),
    name, params, results, sets (l'insieme di ogni parametro e risultato),
    body (un'espressione, un comando o None), requires, ensures e
    decreases (None se mancano)."""
    head = "\\operatorname{%s}(%s)" % (d["name"], ", ".join(d["params"]))
    if d["kind"] == "function":
        text = "\\mathbf{function}\\ " + head + (" = " + tex_expr(d["body"]) if d["body"] is not None else "")
    else:
        text = "\\mathbf{method}\\ %s\\ \\mathbf{returns}\\ (%s)" % (head, ", ".join(d["results"]))
    for word in ("requires", "ensures"):
        if d[word] is not None:
            text += "\\ \\mathbf{%s}\\ %s" % (word, tex_cond(d[word]))
    if d["decreases"] is not None:
        text += "\\ \\mathbf{decreases}\\ %s" % tex_expr(d["decreases"])
    if d["kind"] == "method" and d["body"] is not None:
        text += "\\ \\mathbf{do}\\ %s\\ \\mathbf{od}" % tex_command(d["body"])
    return text


def seq(*cs):
    out = cs[0]
    for c in cs[1:]:
        out = ("seq", out, c)
    return out


def tex_triple(t):
    groups = {}
    for letter, kind in t["letters"]:
        groups.setdefault(kind, []).append(letter)
    prefix = "\\ ".join("\\forall %s \\in %s" % (", ".join(ls), SETS[k][0]) for k, ls in groups.items())
    prefix += "".join("\\ " + tex_declaration(d) + ";" for d in t.get("decls", []))
    ask = t.get("ask")
    if ask == "def":
        return "%s\\ \\operatorname{Def}(%s)" % (prefix, tex_cond(t["expr"]) if t["expr"][0] in CONDITIONS else tex_expr(t["expr"]))
    open_, close = ("[", "]") if t["total"] else ("\\{", "\\}")
    pre = "?" if ask in ("wp", "wlp") else tex_cond(t["pre"])
    post = "?" if ask == "sp" else tex_cond(t["post"])
    return "%s\\ %s%s%s\\ %s\\ %s%s%s" % (prefix, open_, pre, close, tex_command(t["body"]), open_, post, close)


# ---------------------------------------------------------------------------
# L'esecuzione. Gli esiti: ("ok", stato), ("blocked",), ("fail", perché),
# ("steps",); un'annotazione violata si annota in flags, senza fermare.
# ---------------------------------------------------------------------------

class OutOfSteps(Exception):
    pass


class Failed(Exception):
    pass


class Blocked(Exception):
    pass


class NeverEnds(OutOfSteps):
    """Un ciclo è tornato in testa con lo stesso stato di un giro prima:
    l'esecuzione, che qui è deterministica, non finisce mai. È un caso di
    OutOfSteps, così chi non lo distingue lo conta come un'esecuzione che
    non arriva in fondo."""
    pass


CONDITIONS = ("true", "false", "cmp", "not", "and", "or", "implies", "forall", "exists")


class NoValue(Exception):
    """Un'annotazione che legge fuori da un array: non ha valore, e
    l'esecuzione non conta (come in Quaerens CS)."""
    pass


QUANTIFIED = range(-12, 13)  # i valori che l'oracolo prova per una lettera legata


def euclid(a, b, strict):
    """Quoziente e resto della divisione euclidea, 0 \\le r < |b|. Per
    b = 0: con strict la divisione fallisce (in un comando), altrimenti vale
    la convenzione delle annotazioni, a div 0 = 0 e a mod 0 = a."""
    if b == 0:
        if strict:
            raise Failed("a division by zero")
        return 0, a
    r = a % abs(b)
    return (a - r) // b, r


# Le dichiarazioni della voce che si esegue (il nome e la dichiarazione),
# la pila delle chiamate aperte (il nome e il valore della misura), le
# annotazioni violate dell'esecuzione in corso, i passi rimasti alle
# chiamate e, per un metodo eseguito con il solo contratto, i risultati
# scelti (vuoto: si esegue il corpo).
DECLS = {}
FRAMES = []
FLAGS = [set()]
CALLS = [0]
HAVOC = []


def use_declarations(t, flags):
    """Prepara l'esecuzione di una voce di t: le sue dichiarazioni, la
    pila vuota, flags per le annotazioni violate."""
    DECLS.clear()
    DECLS.update({d["name"]: d for d in t.get("decls", [])})
    FRAMES.clear()
    FLAGS[0] = flags
    CALLS[0] = STEPS


def enter(d, frame):
    """Apre la chiamata di d con i parametri in frame. Fallisce se un
    argomento esce dal suo insieme o la precondizione è falsa; a una
    chiamata ricorsiva annota la misura che non scende (Leino, 3.1: d
    precede D se d < D e 0 \\le D) o che manca."""
    CALLS[0] -= 1
    if CALLS[0] < 0 or len(FRAMES) > 150:
        raise OutOfSteps()
    if not all(in_set(d["sets"][x], frame[x]) for x in d["params"]):
        raise Failed("an argument leaves its set")
    if d["requires"] is not None and not holds(d["requires"], frame, True):
        raise Failed("a call outside the precondition")
    if d["decreases"] == HOLE:
        # Una misura da trovare: non c'è nulla da controllare.
        FRAMES.append((d["name"], None))
        return
    measure = value(d["decreases"], frame) if d["decreases"] is not None else None
    if FRAMES and FRAMES[-1][0] == d["name"]:
        above = FRAMES[-1][1]
        if above is None or measure is None or not (measure < above and above >= 0):
            FLAGS[0].add("measure")
    FRAMES.append((d["name"], measure))


def call_function(name, args):
    """Il valore della funzione name agli argomenti args, con il corpo."""
    d = DECLS[name]
    frame = dict(zip(d["params"], args))
    enter(d, frame)
    try:
        return value(d["body"], frame, True)
    finally:
        FRAMES.pop()


def value(e, s, strict=False):
    kind = e[0]
    if kind == "num":
        return e[1]
    if kind == "call":
        return call_function(e[1], [value(a, s, strict) for a in e[2]])
    if kind == "ite":
        return value(e[2] if holds(e[1], s, strict) else e[3], s, strict)
    if kind == "var":
        return s[e[1]]
    if kind == "len":
        return len(s[e[1]])
    if kind == "mset":
        # Il multinsieme come elenco ordinato: due multinsiemi sono uguali
        # se e solo se lo sono i loro elenchi ordinati. Un punto del tratto
        # fuori dall'array che nessun aggiornamento scrive non ha valore.
        term, written = e[1], {}
        while term[0] == "upd":
            written.setdefault(value(term[2], s, strict), value(term[3], s, strict))
            term = term[1]
        array = s[term[1]]
        lo = 0 if e[2] is None else value(e[2], s, strict)
        hi = len(array) if e[3] is None else value(e[3], s, strict)
        # In un comando (strict) un aggiornamento fuori dall'array, o un
        # tratto non vuoto che ne esce, fa fallire l'esecuzione, come una
        # lettura fuori.
        if strict and (any(not 0 <= k < len(array) for k in written) or (lo < hi and (lo < 0 or hi > len(array)))):
            raise Failed("an index outside the array")
        values = []
        for k in range(lo, hi):
            if k in written:
                values.append(written[k])
            elif 0 <= k < len(array):
                values.append(array[k])
            else:
                raise NoValue()
        return tuple(sorted(values))
    if kind == "read":
        array, index = s[e[1]], value(e[2], s, strict)
        if not 0 <= index < len(array):
            if strict:
                raise Failed("an index outside the array")
            raise NoValue()
        return array[index]
    if kind == "pow":
        return value(e[1], s, strict) ** e[2]
    if kind == "neg":
        return -value(e[1], s, strict)
    a, b = value(e[1], s, strict), value(e[2], s, strict)
    if kind in ("div", "mod"):
        return euclid(a, b, strict)[kind == "mod"]
    if kind == "xor":
        return a ^ b  # gli interi di Python sono in complemento a due infinito
    return a + b if kind == "add" else a - b if kind == "sub" else a * b


def holds(c, s, strict=False):
    """c nello stato s. I connettivi si valutano da sinistra e si fermano
    appena il valore è deciso, come in Quaerens CS: con strict una divisione per
    zero nel membro non valutato non conta."""
    kind = c[0]
    if kind == "true":
        return True
    if kind == "false":
        return False
    if kind == "cmp":
        a, b = value(c[2], s, strict), value(c[3], s, strict)
        return {"=": a == b, "ne": a != b, "<": a < b, "le": a <= b, ">": a > b, "ge": a >= b}[c[1]]
    if kind == "not":
        return not holds(c[1], s, strict)
    if kind in ("forall", "exists"):
        # "C'è" vale se il corpo vale in qualche punto della finestra; gli
        # array sono corti, e fuori dalla finestra il corpo, che li legge,
        # non ha valore.
        inner = dict(s)
        for values in itertools.product(QUANTIFIED, repeat=len(c[1])):
            inner.update(zip(c[1], values))
            try:
                inside = holds(c[2], inner, strict)
            except NoValue:
                if kind == "forall":
                    raise
                inside = False
            if inside != (kind == "forall"):
                return kind == "exists"
        return kind == "forall"
    if kind == "and":
        return holds(c[1], s, strict) and holds(c[2], s, strict)
    if kind == "or":
        return holds(c[1], s, strict) or holds(c[2], s, strict)
    return not holds(c[1], s, strict) or holds(c[2], s, strict)


def in_set(kind, v):
    low = SETS[kind][1]
    return low is None or v >= low


def execute(c, s, domains, total, flags, budget):
    budget[0] -= 1
    if budget[0] < 0:
        raise OutOfSteps()
    kind = c[0]
    if kind in ("assign", "multi"):
        letters, values = ([c[1]], [c[2]]) if kind == "assign" else (c[1], c[2])
        computed = [value(e, s, True) for e in values]
        for x, v in zip(letters, computed):
            if not in_set(domains[x], v):
                raise Failed("the letter %s leaves its set" % x)
        for x, v in zip(letters, computed):
            s[x] = v
    elif kind == "store":
        index, new = value(c[2], s, True), value(c[3], s, True)
        if not 0 <= index < len(s[c[1]]):
            raise Failed("an index outside the array")
        s[c[1]] = s[c[1]][:index] + [new] + s[c[1]][index + 1:]
    elif kind == "var":
        # La lettera dichiarata tiene il valore dell'ingresso, uno dei
        # valori qualsiasi che la dichiarazione permette; per le richieste
        # l'oracolo sceglie il valore (CHOICE).
        if CHOICE:
            s[c[1]] = CHOICE[0]
        if len(c) > 2:
            execute(("assign", c[1], c[2]), s, domains, total, flags, budget)
    elif kind == "seq":
        execute(c[1], s, domains, total, flags, budget)
        execute(c[2], s, domains, total, flags, budget)
    elif kind == "if":
        execute(c[2] if holds(c[1], s, True) else c[3], s, domains, total, flags, budget)
    elif kind == "while":
        seen = set()
        while True:
            budget[0] -= 1
            if budget[0] < 0:
                raise OutOfSteps()
            # Lo stesso stato in testa al ciclo due volte: l'esecuzione
            # ripete per sempre gli stessi giri.
            key = tuple(sorted((x, tuple(v) if isinstance(v, list) else v) for x, v in s.items()))
            if key in seen:
                raise NeverEnds()
            seen.add(key)
            # Un buco non è un'annotazione: non c'è nulla da controllare.
            if c[2][0] != "hole" and not holds(c[2], s):
                flags.add("invariant")
            if not holds(c[1], s, True):
                return
            measure = value(c[3], s) if total and c[3] is not None and c[3][0] != "hole" else None
            if measure is not None and measure < 0:
                flags.add("measure")
            execute(c[4], s, domains, total, flags, budget)
            if measure is not None and value(c[3], s) >= measure:
                flags.add("measure")
    elif kind == "assert":
        if not holds(c[1], s, True):
            raise Failed("an assertion fails")
    elif kind == "assume":
        if not holds(c[1], s, True):
            raise Blocked()
    elif kind == "callm":
        d = DECLS[c[2]]
        frame = dict(zip(d["params"], [value(a, s, True) for a in c[3]]))
        enter(d, frame)
        try:
            if HAVOC:
                # Il chiamante conosce solo il contratto: un risultato che
                # la postcondizione non permette non è un'esecuzione.
                frame.update(zip(d["results"], HAVOC))
                if not all(in_set(d["sets"][x], frame[x]) for x in d["results"]) or \
                        (d["ensures"] is not None and d["ensures"] != HOLE and not holds(d["ensures"], frame)):
                    raise Blocked()
            else:
                frame.update({x: SETS[d["sets"][x]][1] or 0 for x in d["results"]})
                execute(d["body"], frame, d["sets"], total, flags, budget)
        finally:
            FRAMES.pop()
        computed = [frame[x] for x in d["results"]]
        for x, v in zip(c[1], computed):
            if not in_set(domains[x], v):
                raise Failed("the letter %s leaves its set" % x)
        for x, v in zip(c[1], computed):
            s[x] = v


# Il valore scelto per la dichiarazione di una richiesta, o vuoto.
CHOICE = []


def run(t, state):
    """Esegue la tripla t da state. Ritorna (esito, flags): esito è None
    se la promessa tiene (o P è falsa, o un assume ferma), "steps" se il
    tetto è superato, "never" se un ciclo ripete uno stato (non finisce
    mai), altrimenti la violazione vera."""
    domains = dict(t["letters"])
    if not all(in_set(domains[x], v) for x, v in state.items()) or not holds(t["pre"], state):
        return "outside", set()
    s, flags = dict(state), set()
    use_declarations(t, flags)
    try:
        execute(t["body"], s, domains, t["total"], flags, [STEPS])
        return (None if holds(t["post"], s) else "the postcondition fails"), flags
    except NeverEnds:
        return "never", flags
    except (OutOfSteps, NoValue):
        return "steps", flags
    except Blocked:
        return None, flags
    except Failed as why:
        return str(why), flags


def window(t):
    """Tutti gli ingressi della finestra: le lettere che il programma legge
    prima di scriverle variano, le altre stanno al loro valore più piccolo
    (o a 0 in Z), perché il programma le assegna prima di leggerle."""
    ranges = []
    for letter, kind in t["letters"]:
        low = SETS[kind][1]
        if kind == "A":
            # Gli array piccoli: lunghezza fino a 3, elementi tra -1 e 2.
            ranges.append([list(v) for n in range(4) for v in itertools.product(range(-1, 3), repeat=n)])
            continue
        if letter in t["inputs"]:
            ranges.append(range(-RADIUS if low is None else low, RADIUS + 1))
        else:
            ranges.append([0 if low is None else low])
    names = [l for l, _ in t["letters"]]
    for values in itertools.product(*ranges):
        yield dict(zip(names, values))


# ---------------------------------------------------------------------------
# La lettura delle risposte di RISOLTO: un lettore delle condizioni della
# notazione (INSTRUCTION.md, 4.4 e 5.12), scritto qui e indipendente da
# quello di Quaerens CS. Le stesse precedenze: \operatorname{div} e \bmod legano
# come \cdot, un segno davanti vale per tutto il termine, lo xor solo tra
# fattori; una catena di confronti è la congiunzione dei confronti vicini.
# ---------------------------------------------------------------------------

TOKEN = re.compile(r"\s*(\\operatorname\{div\}|\\operatorname\{xor\}|\\operatorname\{[A-Za-z][A-Za-z0-9']*\}|,|\\mathbf\{true\}|\\mathbf\{false\}|\\mathbb\{Z\}|\\ |\\[a-z]+|\^\{\d+\}|\d+|[a-zA-Z]|[()<>=+\-\[\]])")
RELATION_TOKENS = {"=": "=", "\\ne": "ne", "<": "<", "\\le": "le", ">": ">", "\\ge": "ge"}


class Unreadable(Exception):
    pass


class AnswerReader:
    def __init__(self, text):
        self.tokens, at = [], 0
        while at < len(text.rstrip()):
            m = TOKEN.match(text, at)
            if not m:
                raise Unreadable(text[at:])
            if m.group(1) == "\\ ":
                pass
            elif m.group(1) != "\\cdot":
                self.tokens.append(m.group(1))
            else:
                self.tokens.append("*")
            at = m.end()
        self.at = 0

    def peek(self):
        return self.tokens[self.at] if self.at < len(self.tokens) else None

    def take(self, token=None):
        t = self.peek()
        if t is None or (token is not None and t != token):
            raise Unreadable("expected %s at %s" % (token, t))
        self.at += 1
        return t

    def condition(self):
        c = self.disjunction()
        if self.peek() == "\\implies":
            self.take()
            c = ("implies", c, self.condition())
        return c

    def disjunction(self):
        c = self.conjunction()
        while self.peek() == "\\lor":
            self.take()
            c = ("or", c, self.conjunction())
        return c

    def conjunction(self):
        c = self.unary()
        while self.peek() == "\\land":
            self.take()
            c = ("and", c, self.unary())
        return c

    def unary(self):
        t = self.peek()
        if t == "\\lnot":
            self.take()
            return ("not", self.unary())
        if t == "\\mathbf{true}":
            self.take()
            return ("true",)
        if t == "\\mathbf{false}":
            self.take()
            return ("false",)
        if t in ("\\forall", "\\exists"):
            # \forall k, j \in \mathbb{Z}\ (B), o \exists: il corpo tra parentesi.
            self.take()
            letters = [self.take()]
            while self.peek() == ",":
                self.take()
                letters.append(self.take())
            self.take("\\in")
            self.take("\\mathbb{Z}")
            self.take("(")
            body = self.condition()
            self.take(")")
            return (forall if t == "\\forall" else exists)(letters, body)
        if t == "(":
            # Una parentesi può aprire una condizione o un'espressione: si
            # prova la condizione, e si torna indietro se dopo la chiusa
            # viene un'operazione o una relazione.
            start = self.at
            try:
                self.take("(")
                c = self.condition()
                self.take(")")
                if self.peek() not in RELATION_TOKENS and self.peek() not in ("+", "-", "*", "\\operatorname{div}", "\\bmod",
                                                                             "\\operatorname{xor}") and not self.starts_factor():
                    return c
            except Unreadable:
                pass
            self.at = start
        return self.comparison()

    def comparison(self):
        left = self.expression()
        parts = []
        while self.peek() in RELATION_TOKENS:
            relation = RELATION_TOKENS[self.take()]
            right = self.expression()
            parts.append(("cmp", relation, left, right))
            left = right
        if not parts:
            raise Unreadable("a comparison has no relation")
        c = parts[0]
        for p in parts[1:]:
            c = ("and", c, p)
        return c

    def starts_factor(self):
        t = self.peek()
        call = t is not None and t.startswith("\\operatorname{") and t not in ("\\operatorname{div}", "\\operatorname{xor}")
        return t is not None and (t == "(" or call or re.fullmatch(r"[a-zA-Z]", t) is not None)

    def expression(self):
        if self.peek() == "-":
            self.take()
            e = ("neg", self.term())
        else:
            e = self.term()
            if self.peek() == "\\operatorname{xor}":
                while self.peek() == "\\operatorname{xor}":
                    self.take()
                    e = xor(e, self.factor())
                return e
        while self.peek() in ("+", "-"):
            op = "add" if self.take() == "+" else "sub"
            e = (op, e, self.term())
        return e

    def term(self):
        e = self.factor()
        while True:
            t = self.peek()
            if t in ("*", "\\operatorname{div}", "\\bmod"):
                self.take()
                e = ({"*": "mul", "\\operatorname{div}": "div", "\\bmod": "mod"}[t], e, self.factor())
            elif self.starts_factor():
                e = mul(e, self.factor())
            else:
                return e

    def factor(self):
        t = self.take()
        if t == "(":
            e = self.expression()
            self.take(")")
        elif re.fullmatch(r"\d+", t):
            e = num(int(t))
        elif re.fullmatch(r"[a-zA-Z]", t) and self.peek() == "[":
            self.take("[")
            e = read(t, self.expression())
            self.take("]")
        elif re.fullmatch(r"[a-zA-Z]", t):
            e = var(t)
        elif t == "\\operatorname{len}":
            self.take("(")
            e = length(self.take())
            self.take(")")
        elif t == "\\operatorname{mset}":
            # Il multinsieme: l'array, i suoi aggiornamenti, gli estremi.
            self.take("(")
            term = var(self.take())
            while self.peek() == "[":
                self.take("[")
                index = self.expression()
                self.take("\\leftarrow")
                term = update(term, index, self.expression())
                self.take("]")
            lo = hi = None
            if self.peek() == ",":
                self.take()
                lo = self.expression()
                self.take(",")
                hi = self.expression()
            self.take(")")
            e = mset(term, lo, hi)
        elif t.startswith("\\operatorname{"):
            self.take("(")
            args = [self.expression()]
            while self.peek() == ",":
                self.take()
                args.append(self.expression())
            self.take(")")
            e = ("call", t[len("\\operatorname{"):-1], args)
        else:
            raise Unreadable("unexpected %s" % t)
        if self.peek() and self.peek().startswith("^{"):
            e = ("pow", e, int(self.take()[2:-1]))
        return e


def read_answer(text):
    """La condizione scritta in text, come albero; Unreadable se non si
    legge tutta."""
    r = AnswerReader(text)
    c = r.condition()
    if r.peek() is not None:
        raise Unreadable("text after the condition: %s" % r.peek())
    return c


# ---------------------------------------------------------------------------
# I polinomi, per calcolare la postcondizione dei programmi senza cicli:
# un dizionario dai monomi (tuple di esponenti, nell'ordine di NAMES) ai
# coefficienti.
# ---------------------------------------------------------------------------

NAMES = "abn"


def p_var(x):
    return {tuple(1 if y == x else 0 for y in NAMES): 1}


def p_num(n):
    return {(0,) * len(NAMES): n} if n else {}


def p_add(p, q, sign=1):
    out = dict(p)
    for m, c in q.items():
        out[m] = out.get(m, 0) + sign * c
        if not out[m]:
            del out[m]
    return out


def p_mul(p, q):
    out = {}
    for m1, c1 in p.items():
        for m2, c2 in q.items():
            m = tuple(a + b for a, b in zip(m1, m2))
            out[m] = out.get(m, 0) + c1 * c2
            if not out[m]:
                del out[m]
    return out


def p_expr(p):
    """Il polinomio p come espressione."""
    terms = []
    for m, c in sorted(p.items(), reverse=True):
        factors = [num(c)] if c != 1 or not any(m) else []
        for x, k in zip(NAMES, m):
            if k:
                factors.append(var(x) if k == 1 else ("pow", var(x), k))
        term = factors[0]
        for f in factors[1:]:
            term = mul(term, f)
        terms.append(term)
    if not terms:
        return num(0)
    out = terms[0]
    for term in terms[1:]:
        out = add(out, term)
    return out


def poly_of(e, env):
    kind = e[0]
    if kind == "num":
        return p_num(e[1])
    if kind == "var":
        return env[e[1]]
    if kind == "pow":
        out = p_num(1)
        for _ in range(e[2]):
            out = p_mul(out, poly_of(e[1], env))
        return out
    a, b = poly_of(e[1], env), poly_of(e[2], env)
    return p_add(a, b) if kind == "add" else p_add(a, b, -1) if kind == "sub" else p_mul(a, b)


# ---------------------------------------------------------------------------
# Le famiglie.
# ---------------------------------------------------------------------------

def small():
    return rnd.choice([-3, -2, -1, 1, 2, 3, 4])


def random_expr(letters, depth=2):
    if depth == 0 or rnd.random() < 0.3:
        return var(rnd.choice(letters)) if rnd.random() < 0.7 else num(small())
    kind = rnd.choice(["add", "add", "sub", "mul"])
    if kind == "mul" and rnd.random() < 0.5:
        return mul(num(small()), random_expr(letters, depth - 1))
    return (kind, random_expr(letters, depth - 1), random_expr(letters, depth - 1))


def random_comparison(letters):
    return cmp(rnd.choice(list(RELATIONS)), random_expr(letters, 1), random_expr(letters, 1))


def nudge(post):
    """Un errore piccolo nella postcondizione x = E: E + 1, o una relazione
    vicina."""
    rel, left, right = post[1], post[2], post[3]
    if rnd.random() < 0.5:
        return cmp(rel, left, add(right, num(rnd.choice([-1, 1]))))
    return cmp(rnd.choice(["<", ">", "ne"]), left, right)


def straight():
    """Assegnamenti a x e y da a e b, poi x = E con E calcolato qui."""
    kind_in, kind_work = rnd.choice(["Z", "Z", "N0"]), rnd.choice(["Z", "Z", "N0"])
    env = {x: p_var(x) for x in "ab"}
    commands, known = [], ["a", "b"]
    for x in rnd.sample(["x", "y", "x"], rnd.choice([1, 2, 3])):
        e = random_expr(known)
        commands.append(("assign", x, e))
        env[x] = poly_of(e, env)
        if x not in known:
            known.append(x)
    target = commands[-1][1]
    if rnd.random() < 0.3:
        commands.append(("assert", random_comparison(known)))
    post = cmp("=", var(target), p_expr(env[target]))
    if rnd.random() < 0.4:
        post = nudge(post)
    pre = TRUE if rnd.random() < 0.5 else random_comparison(["a", "b"])
    return dict(letters=[("a", kind_in), ("b", kind_in), ("x", kind_work), ("y", kind_work)], inputs="ab",
                total=rnd.random() < 0.3, pre=pre, body=seq(*commands), post=post)


def branch():
    """if B then x := E1 else x := E2 fi, con la postcondizione dei due
    rami."""
    test = random_comparison(["a", "b"])
    e1, e2 = random_expr(["a", "b"]), random_expr(["a", "b"])
    env = {x: p_var(x) for x in "ab"}
    post1, post2 = cmp("=", var("x"), p_expr(poly_of(e1, env))), cmp("=", var("x"), p_expr(poly_of(e2, env)))
    if rnd.random() < 0.4:
        if rnd.random() < 0.5:
            post1 = nudge(post1)
        else:
            post2 = nudge(post2)
    post = conj(("implies", test, post1), ("implies", ("not", test), post2))
    return dict(letters=[("a", "Z"), ("b", "Z"), ("x", "Z")], inputs="ab", total=rnd.random() < 0.3,
                pre=TRUE, body=("if", test, ("assign", "x", e1), ("assign", "x", e2)), post=post)


def counting():
    """i := 0; s := c; while i < n: s := s + k i + m; i := i + 1, con
    2s = k i (i - 1) + 2 m i + 2c."""
    k, m, c = rnd.choice([0, 0, 1, 2, -1, 3]), small(), rnd.choice([0, 1, -2, 5])
    i, n, s = var("i"), var("n"), var("s")
    def value_at(x):
        return add(add(mul(mul(num(k), x), sub(x, num(1))), mul(num(2 * m), x)), num(2 * c))
    invariant = conj(cmp("le", num(0), i), cmp("le", i, n), cmp("=", mul(num(2), s), value_at(i)))
    body = seq(("assign", "s", add(add(s, mul(num(k), i)), num(m))), ("assign", "i", add(i, num(1))))
    guard, measure, post = cmp("<", i, n), sub(n, i), cmp("=", mul(num(2), s), value_at(n))
    return mutate(dict(letters=[("n", "N0"), ("i", "Z"), ("s", "Z")], inputs="n", total=rnd.random() < 0.5, pre=TRUE,
                       post=post), [("assign", "i", num(0)), ("assign", "s", num(c))], guard, invariant, measure, body)


def multiplication():
    """r := 0; j := 0; while j < b: r := r + a; j := j + 1, con r = a j."""
    a, b, j, r = var("a"), var("b"), var("j"), var("r")
    invariant = conj(cmp("le", num(0), j), cmp("le", j, b), cmp("=", r, mul(a, j)))
    body = seq(("assign", "r", add(r, a)), ("assign", "j", add(j, num(1))))
    return mutate(dict(letters=[("a", "Z"), ("b", "N0"), ("j", "Z"), ("r", "Z")], inputs="ab", total=rnd.random() < 0.5,
                       pre=TRUE, post=cmp("=", r, mul(a, b))),
                  [("assign", "r", num(0)), ("assign", "j", num(0))], cmp("<", j, b), invariant, sub(b, j), body)


def division():
    """q := 0; r := a; while r \\ge d: r := r - d; q := q + 1, con d
    costante."""
    d = rnd.choice([1, 2, 3, 5])
    a, q, r = var("a"), var("q"), var("r")
    invariant = conj(cmp("=", a, add(mul(q, num(d)), r)), cmp("ge", r, num(0)))
    body = seq(("assign", "r", sub(r, num(d))), ("assign", "q", add(q, num(1))))
    post = conj(cmp("=", a, add(mul(q, num(d)), r)), cmp("le", num(0), r), cmp("<", r, num(d)))
    return mutate(dict(letters=[("a", "N0"), ("q", "Z"), ("r", "Z")], inputs="a", total=rnd.random() < 0.5, pre=TRUE,
                       post=post), [("assign", "q", num(0)), ("assign", "r", a)], cmp("ge", r, num(d)), invariant, r, body)


def countdown():
    """x := n; y := 0; while x > 0: x := x - 1; y := y + 1, con
    x + y = n."""
    n, x, y = var("n"), var("x"), var("y")
    invariant = conj(cmp("ge", x, num(0)), cmp("=", add(x, y), n))
    body = seq(("assign", "x", sub(x, num(1))), ("assign", "y", add(y, num(1))))
    return mutate(dict(letters=[("n", "N0"), ("x", rnd.choice(["Z", "N0"])), ("y", "Z")], inputs="n",
                       total=rnd.random() < 0.5, pre=TRUE, post=cmp("=", y, n)),
                  [("assign", "x", n), ("assign", "y", num(0))], cmp(">", x, num(0)), invariant, x, body)


def nested():
    """Due cicli annidati che contano n m, con l'invariante interno che
    porta ciò che serve al ciclo esterno."""
    n, m, i, j, r = var("n"), var("m"), var("i"), var("j"), var("r")
    inner_inv = conj(cmp("le", num(0), i), cmp("<", i, n), cmp("le", num(0), j), cmp("le", j, m),
                     cmp("=", r, add(mul(i, m), j)))
    inner = ("while", cmp("<", j, m), inner_inv, sub(m, j), seq(("assign", "r", add(r, num(1))), ("assign", "j", add(j, num(1)))))
    outer_inv = conj(cmp("le", num(0), i), cmp("le", i, n), cmp("=", r, mul(i, m)))
    body = seq(("assign", "j", num(0)), inner, ("assign", "i", add(i, num(1))))
    return mutate(dict(letters=[("n", "N0"), ("m", "N0"), ("i", "Z"), ("j", "Z"), ("r", "Z")], inputs="nm",
                       total=rnd.random() < 0.5, pre=TRUE, post=cmp("=", r, mul(n, m))),
                  [("assign", "r", num(0)), ("assign", "i", num(0))], cmp("<", i, n), outer_inv, sub(n, i), body)


# ---------------------------------------------------------------------------
# Le famiglie degli array (lo stadio 3). Ognuna dà il programma giusto, con
# l'invariante e la misura giusti, e al più un errore; un terzo delle volte
# l'invariante e la misura sono buchi.
# ---------------------------------------------------------------------------

K = "k"  # la lettera legata dei quantificatori


def prefix(lo, hi, body):
    """Per ogni k con lo <= k < hi vale body."""
    return forall([K], ("implies", conj(cmp("le", lo, var(K)), cmp("<", var(K), hi)), body))


def array_loop(letters, inputs, pre, start, guard, invariant, measure, body, post, wrong):
    """La tripla con il ciclo, e l'errore wrong già scelto dalla famiglia
    (o "none"); con le quadre la misura conta."""
    t = dict(letters=letters, inputs=inputs, total=rnd.random() < 0.6, pre=pre, post=post)
    if rnd.random() < 0.35:
        invariant, measure, wrong = HOLE, HOLE if t["total"] else measure, wrong + "+hole"
    t["body"] = seq(*start, ("while", guard, invariant, measure, body))
    t["mutation"] = wrong
    return t


def array_fill():
    """i := 0; while i < len(a): a[i] := c (o i + c); i := i + 1."""
    c = rnd.choice([0, 1, -1, 2])
    a, i = "a", var("i")
    by_index = rnd.random() < 0.4
    element = lambda x: add(x, num(c)) if by_index else num(c)
    wrong = rnd.choice(["none", "none", "guard", "post", "invariant", "measure"])
    guard = cmp("le" if wrong == "guard" else "<", i, length(a))
    shape = "le" if wrong == "invariant" else "<"
    invariant = conj(cmp("le", num(0), i), cmp("le", i, length(a)),
                     forall([K], ("implies", conj(cmp("le", num(0), var(K)), cmp(shape, var(K), i)), cmp("=", read(a, var(K)), element(var(K))))))
    measure = i if wrong == "measure" else sub(length(a), i)
    post = prefix(num(0), length(a), cmp("=", read(a, var(K)), element(var(K)) if wrong != "post" else add(element(var(K)), num(1))))
    body = seq(("store", a, i, element(i)), ("assign", "i", add(i, num(1))))
    return array_loop([("a", "A"), ("i", "Z")], "a", TRUE, [("assign", "i", num(0))], guard, invariant, measure, body, post, wrong)


def array_copy():
    """a[i] := b[i + s] + c, con len(a) + s = len(b)... qui s è 0 o un errore."""
    c = rnd.choice([0, 1, 3])
    i = var("i")
    wrong = rnd.choice(["none", "none", "shift", "post", "pre"])
    pre = TRUE if wrong == "pre" else cmp("=", length("a"), length("b"))
    source = read("b", add(i, num(1)) if wrong == "shift" else i)
    same = cmp("=", length("a"), length("b"))
    invariant = conj(cmp("le", num(0), i), cmp("le", i, length("a")), same,
                     prefix(num(0), i, cmp("=", read("a", var(K)), add(read("b", var(K)), num(c)))))
    post = prefix(num(0), length("a"), cmp("=", read("a", var(K)), add(read("b", var(K)), num(c + (wrong == "post")))))
    body = seq(("store", "a", i, add(source, num(c))), ("assign", "i", add(i, num(1))))
    return array_loop([("a", "A"), ("b", "A"), ("i", "Z")], "ab", pre, [("assign", "i", num(0))], cmp("<", i, length("a")),
                      invariant, sub(length("a"), i), body, post, wrong)


def array_extreme():
    """Il massimo (o il minimo) degli elementi."""
    rel = rnd.choice(["le", "ge"])
    a, i, m = "a", var("i"), var("m")
    wrong = rnd.choice(["none", "none", "pre", "post", "invariant"])
    pre = TRUE if wrong == "pre" else cmp(">", length(a), num(0))
    better = cmp(">" if rel == "le" else "<", read(a, i), m)
    invariant = conj(cmp("le", num(1), i), cmp("le", i, length(a)),
                     prefix(num(0), add(i, num(1)) if wrong == "invariant" else i, cmp(rel, read(a, var(K)), m)))
    post = prefix(num(0), length(a), cmp(({"le": "<", "ge": ">"} if wrong == "post" else {"le": "le", "ge": "ge"})[rel], read(a, var(K)), m))
    body = seq(("if", better, ("assign", "m", read(a, i)), ("skip",)), ("assign", "i", add(i, num(1))))
    return array_loop([("a", "A"), ("i", "Z"), ("m", "Z")], "a", pre, [("assign", "m", read(a, num(0))), ("assign", "i", num(1))],
                      cmp("<", i, length(a)), invariant, sub(length(a), i), body, post, wrong)


def array_search():
    """La ricerca lineare di x, con la guardia che legge a[i]."""
    a, i, x = "a", var("i"), var("x")
    wrong = rnd.choice(["none", "none", "order", "post", "measure"])
    inside, differs = cmp("<", i, length(a)), cmp("ne", read(a, i), x)
    guard = conj(differs, inside) if wrong == "order" else conj(inside, differs)
    invariant = conj(cmp("le", num(0), i), cmp("le", i, length(a)), prefix(num(0), i, cmp("ne", read(a, var(K)), x)))
    post = conj(cmp("le", num(0), i), cmp("le", i, length(a)), prefix(num(0), i, cmp("ne", read(a, var(K)), x)),
                ("implies", cmp("<", i, length(a)), cmp("=" if wrong != "post" else "ne", read(a, i), x)))
    measure = add(i, num(1)) if wrong == "measure" else sub(length(a), i)
    return array_loop([("a", "A"), ("i", "Z"), ("x", "Z")], "ax", TRUE, [("assign", "i", num(0))], guard, invariant, measure,
                      ("assign", "i", add(i, num(1))), post, wrong)


def array_count():
    """Il conto degli elementi sopra la soglia t."""
    a, i, c = "a", var("i"), var("c")
    wrong = rnd.choice(["none", "none", "post", "body"])
    invariant = conj(cmp("le", num(0), c), cmp("le", c, i), cmp("le", i, length(a)))
    step = add(c, num(2 if wrong == "body" else 1))
    body = seq(("if", cmp(">", read(a, i), var("t")), ("assign", "c", step), ("skip",)), ("assign", "i", add(i, num(1))))
    post = conj(cmp("le", num(0), c), cmp("<" if wrong == "post" else "le", c, length(a)))
    return array_loop([("a", "A"), ("i", "Z"), ("c", "Z"), ("t", "Z")], "at", TRUE, [("assign", "c", num(0)), ("assign", "i", num(0))],
                      cmp("<", i, length(a)), invariant, sub(length(a), i), body, post, wrong)


def array_down():
    """i := len(a); while i > 0: i := i - 1; a[i] := x, con gli elementi
    dopo i già scritti."""
    a, i, x = "a", var("i"), var("x")
    wrong = rnd.choice(["none", "none", "order", "post", "invariant"])
    invariant = conj(cmp("le", num(0), i), cmp("le", i, length(a)),
                     prefix(sub(i, num(1)) if wrong == "invariant" else i, length(a), cmp("=", read(a, var(K)), x)))
    steps = [("store", a, i, x), ("assign", "i", sub(i, num(1)))] if wrong == "order" else [("assign", "i", sub(i, num(1))), ("store", a, i, x)]
    post = prefix(num(0), length(a), cmp("=" if wrong != "post" else "ne", read(a, var(K)), x))
    return array_loop([("a", "A"), ("i", "Z"), ("x", "Z")], "ax", TRUE, [("assign", "i", length(a))], cmp(">", i, num(0)),
                      invariant, i, seq(*steps), post, wrong)


def array_permutation():
    """Un programma che scambia elementi e promette una permutazione:
    mset(a) = mset(b), con b che il programma non cambia (capitolo C3b di
    main.c, i multinsiemi). Tre forme: uno o due scambi con una lettera di
    appoggio, il rovesciamento, una passata dell'ordinamento a bolle. Gli
    errori: una copia al posto dello scambio, lo scambio senza la lettera di
    appoggio, l'invariante senza il multinsieme, la postcondizione con un
    aggiornamento in più."""
    a, b, i, j, t = "a", "b", var("i"), var("j"), var("t")
    same = cmp("=", mset(var(a)), mset(var(b)))
    shape = rnd.choice(["swaps", "reverse", "bubble", "differs"])
    if shape == "differs":
        return array_difference()
    wrong = rnd.choice(["none", "none", "none", "copy", "temp", "post"] + (["invariant"] if shape != "swaps" else []))

    def swap(x, y):
        if wrong == "copy":
            return ("store", a, x, read(a, y))
        if wrong == "temp":
            return seq(("store", a, x, read(a, y)), ("store", a, y, read(a, x)))
        return seq(("assign", "t", read(a, x)), ("store", a, x, read(a, y)), ("store", a, y, t))

    post = same if wrong != "post" else cmp("=", mset(update(var(a), num(0), num(rnd.choice([0, 1])))), mset(var(b)))
    letters = [("a", "A"), ("b", "A"), ("i", "Z"), ("j", "Z"), ("t", "Z")]
    if shape == "swaps":
        inside = lambda x: conj(cmp("le", num(0), x), cmp("<", x, length(a)))
        pre = conj(inside(i), inside(j), same)
        two = rnd.random() < 0.4
        body = seq(swap(i, j), swap(j, num(0))) if two else swap(i, j)
        if two:
            pre = conj(pre, cmp("<", num(0), length(a)))
        return dict(letters=letters, inputs="ab", total=rnd.random() < 0.5, pre=pre, body=body, post=post, mutation=wrong)
    invariant_mset = TRUE if wrong == "invariant" else same
    if shape == "reverse":
        start = [("assign", "i", num(0)), ("assign", "j", sub(length(a), num(1)))]
        invariant = conj(cmp("le", num(0), i), cmp("<", j, length(a)), invariant_mset)
        body = seq(swap(i, j), ("assign", "i", add(i, num(1))), ("assign", "j", sub(j, num(1))))
        return array_loop(letters, "ab", same, start, cmp("<", i, j), invariant, sub(j, i), body, post, wrong)
    start = [("assign", "i", num(0))]
    invariant = conj(cmp("le", num(0), i), invariant_mset)
    body = seq(("if", cmp("<", read(a, add(i, num(1))), read(a, i)), swap(i, add(i, num(1))), ("skip",)), ("assign", "i", add(i, num(1))))
    return array_loop(letters, "ab", same, start, cmp("<", add(i, num(1)), length(a)), invariant, sub(length(a), i), body, post, wrong)


def array_difference():
    r"""I multinsiemi diversi, \operatorname{mset}(a) \ne
    \operatorname{mset}(b) (la regola 18p-180a di main.c): un aggiornamento
    che cambia un elemento li rende diversi, uno scambio lascia diversi due
    multinsiemi diversi, e un ciclo con la guardia \ne non entra mai nel
    ramo che cancella se l'invariante dice che sono uguali. Gli errori: un
    aggiornamento che riscrive lo stesso valore, una copia al posto dello
    scambio, l'invariante senza il multinsieme (giusto, ma non basta)."""
    a, b, i, x = "a", "b", var("i"), var("x")
    same, differ = cmp("=", mset(var(a)), mset(var(b))), cmp("ne", mset(var(a)), mset(var(b)))
    inside = conj(cmp("le", num(0), i), cmp("<", i, length(a)))
    letters = [("a", "A"), ("b", "A"), ("i", "Z"), ("t", "Z"), ("x", "Z")]
    form = rnd.choice(["change", "keep", "guard"])
    if form == "change":
        step = rnd.choice([-2, -1, 1, 2, 0])
        return dict(letters=letters, inputs="abix", total=rnd.random() < 0.5, pre=conj(inside, same),
                    body=("store", a, i, add(read(a, i), num(step))), post=differ, mutation="change" if step else "same")
    if form == "keep":
        wrong = rnd.random() < 0.3
        body = ("store", a, i, read(a, num(0))) if wrong else \
            seq(("assign", "t", read(a, i)), ("store", a, i, read(a, num(0))), ("store", a, num(0), var("t")))
        return dict(letters=letters, inputs="abi", total=rnd.random() < 0.5, pre=conj(inside, differ), body=body, post=differ,
                    mutation="copy" if wrong else "keep")
    wrong = rnd.random() < 0.3
    invariant = conj(cmp("le", num(0), x), cmp("le", x, length(a))) if wrong else conj(cmp("le", num(0), x), cmp("le", x, length(a)), same)
    body = seq(("if", differ, ("store", a, x, num(0)), ("skip",)), ("assign", "x", add(x, num(1))))
    loop = ("while", cmp("<", x, length(a)), invariant, sub(length(a), x), body)
    return dict(letters=letters, inputs="ab", total=rnd.random() < 0.5, pre=same, body=seq(("assign", "x", num(0)), loop), post=same,
                mutation="guard+weak" if wrong else "guard")


def array_witness():
    """Il minimo (o il massimo) di un array non vuoto è uno dei suoi
    elementi: l'invariante e la postcondizione dicono "c'è un k con
    m = a[k]" (Leino, Program Proofs, 13.3). Gli errori: il minimo che
    parte da 0 invece che da a[0], l'invariante senza il "c'è", la
    postcondizione con m + 1."""
    rel = rnd.choice(["<", ">"])
    a, n, m = "a", var("n"), var("m")
    wrong = rnd.choice(["none", "none", "none", "start", "invariant", "post"])
    seen = lambda hi: exists([K], conj(cmp("le", num(0), var(K)), cmp("<", var(K), hi), cmp("=", m, read(a, var(K)))))
    bound = lambda hi: forall([K], ("implies", conj(cmp("le", num(0), var(K)), cmp("<", var(K), hi)),
                                    cmp("le" if rel == "<" else "ge", m, read(a, var(K)))))
    invariant = conj(cmp("le", num(1), n), cmp("le", n, length(a)), bound(n), *([] if wrong == "invariant" else [seen(n)]))
    post_seen = seen(length(a)) if wrong != "post" else exists([K], conj(cmp("le", num(0), var(K)), cmp("<", var(K), length(a)),
                                                                        cmp("=", add(m, num(1)), read(a, var(K)))))
    post = conj(bound(length(a)), post_seen)
    start = [("assign", "m", num(0) if wrong == "start" else read(a, num(0))), ("assign", "n", num(1))]
    body = seq(("if", cmp(rel, read(a, n), m), ("assign", "m", read(a, n)), ("skip",)), ("assign", "n", add(n, num(1))))
    t = dict(letters=[("a", "A"), ("m", "Z"), ("n", "Z")], inputs="a", total=rnd.random() < 0.6, pre=cmp("<", num(0), length(a)), post=post)
    t["body"] = seq(*start, ("while", cmp("<", n, length(a)), invariant, sub(length(a), n), body))
    t["mutation"] = wrong
    return t


def array_function():
    """Una funzione sugli array (capitolo C3c di main.c): F(a, n) la somma
    dei primi n elementi trasformati, c a[k] + d, o il conto di quelli
    sopra la soglia d; un ciclo la calcola, in avanti (s = F(a, k)) o
    all'indietro (s + F(a, k) = F(a, len(a))). Gli errori: la
    postcondizione spostata, un uno in più nel passo, l'inizio da 1,
    l'invariante con un uno in più."""
    kind, c, d = rnd.choice(["sum", "count"]), rnd.choice([1, 2, -1]), rnd.choice([0, 1])
    a, n, k, s = "a", var("n"), var("k"), var("s")
    term = (lambda x: add(mul(num(c), x), num(d))) if kind == "sum" else (lambda x: ite(cmp(">", x, num(d)), num(1), num(0)))
    body = ite(cmp("le", n, num(0)), num(0), add(call("F", var(a), sub(n, num(1))), term(read(a, sub(n, num(1))))))
    decl = declaration_of("function", "F", ["a", "n"], [], body, requires=cmp("le", n, length(a)), decreases=n)
    decl["sets"]["a"] = "A"
    wrong = rnd.choice(["none", "none", "none", "post", "step", "start", "invariant"])
    total = call("F", var(a), length(a))
    extra = num(1) if wrong == "step" else num(0)
    if rnd.random() < 0.5:
        start = [("assign", "s", num(1 if wrong == "start" else 0)), ("assign", "k", num(0))]
        guard, measure = cmp("<", k, length(a)), sub(length(a), k)
        kept = cmp("=", s, add(call("F", var(a), k), num(1 if wrong == "invariant" else 0)))
        step = seq(("assign", "s", add(add(s, term(read(a, k))), extra)), ("assign", "k", add(k, num(1))))
    else:
        start = [("assign", "s", num(1 if wrong == "start" else 0)), ("assign", "k", length(a))]
        guard, measure = cmp("<", num(0), k), k
        kept = cmp("=", add(s, call("F", var(a), k)), add(total, num(1 if wrong == "invariant" else 0)))
        step = seq(("assign", "s", add(add(s, term(read(a, sub(k, num(1))))), extra)), ("assign", "k", sub(k, num(1))))
    invariant = conj(cmp("le", num(0), k), cmp("le", k, length(a)), kept)
    post = cmp("=", s, add(total, num(1)) if wrong == "post" else total)
    t = dict(letters=[("a", "A"), ("k", "Z"), ("s", "Z"), ("n", "Z")], inputs="a", total=rnd.random() < 0.6, pre=TRUE, post=post,
             decls=[decl])
    t["body"] = seq(*start, ("while", guard, invariant, measure, step))
    t["mutation"] = kind + "." + wrong
    return t


def change_number(e):
    """e con un numero cambiato di uno, se ne ha; altrimenti e + 1."""
    spots = []
    def walk(x, path):
        if x[0] == "num":
            spots.append(path)
        elif x[0] in ("add", "sub", "mul"):
            walk(x[1], path + (1,))
            walk(x[2], path + (2,))
    walk(e, ())
    if not spots:
        return add(e, num(1))
    target = rnd.choice(spots)
    def rebuild(x, path):
        if path == target:
            return num(x[1] + rnd.choice([-1, 1]))
        if x[0] in ("add", "sub", "mul"):
            return (x[0], rebuild(x[1], path + (1,)), rebuild(x[2], path + (2,)))
        return x
    return rebuild(e, ())


# Il buco, al posto di un invariante o di una misura.
HOLE = ("hole",)


def fill_holes(c, found):
    """Il comando c con i buchi dei cicli riempiti, nell'ordine dei cicli
    (il primo che si incontra scrivendo), da found: un dizionario dal numero
    del ciclo a (invariante, misura), come li scrive il motore."""
    count = [0]
    def walk(c):
        if c[0] == "seq":
            return ("seq", walk(c[1]), walk(c[2]))
        if c[0] == "if":
            return ("if", c[1], walk(c[2]), walk(c[3]))
        if c[0] != "while":
            return c
        count[0] += 1
        invariant, measure = found.get(count[0], (None, None))
        return ("while", c[1], invariant if c[2] == HOLE and invariant else c[2],
                measure if c[3] == HOLE and measure else c[3], walk(c[4]))
    return walk(c)


def fill_declarations(t, text):
    """Le dichiarazioni di t con i buchi riempiti da ciò che il motivo di
    un DIMOSTRATO dice trovato: la misura e la postcondizione di ogni
    funzione, lette con il lettore di qui; Unreadable se una non si legge."""
    decls = []
    for d in t.get("decls", []):
        d = dict(d)
        for word, key, read in (("measure", "decreases", "expression"), ("postcondition", "ensures", "condition")):
            if d[key] != HOLE:
                continue
            found = re.search(r"the %s of \\operatorname\{%s\}, \$(.*?)\$, " % (word, d["name"]), text)
            if not found:
                raise Unreadable("no %s of %s in the verdict" % (word, d["name"]))
            r = AnswerReader(found.group(1))
            d[key] = getattr(r, read)()
            if r.peek() is not None:
                raise Unreadable("text after the %s: %s" % (word, r.peek()))
        decls.append(d)
    return dict(t, decls=decls)


def synthesized(text):
    """L'invariante e la misura di ogni ciclo che il motivo di un
    DIMOSTRATO dice trovati, letti con il lettore di qui; Unreadable se uno
    non si legge."""
    found = {}
    for number, what in re.findall(r"the invariant of loop (\d+), \$(.*?)\$, by", text):
        found.setdefault(int(number), [None, None])[0] = read_answer(what)
    for number, what in re.findall(r"the measure of loop (\d+), \$(.*?)\$, ", text):
        r = AnswerReader(what)
        e = r.expression()
        if r.peek() is not None:
            raise Unreadable("text after the measure: %s" % r.peek())
        found.setdefault(int(number), [None, None])[1] = e
    return {k: tuple(v) for k, v in found.items()}


def mutate(t, start, guard, invariant, measure, body):
    """Il ciclo dei libri, con al più un errore: la postcondizione, un
    numero dell'invariante, la misura, il corpo o la guardia."""
    what = rnd.choice(["none", "none", "post", "invariant", "measure", "body", "guard"])
    post = t["post"]
    if what == "post":
        post = ("cmp", post[1], post[2], add(post[3], num(1))) if post[0] == "cmp" else ("and", post[1], nudge(post[2]) if post[2][0] == "cmp" else post[2])
    elif what == "invariant":
        parts = []
        def split(c):
            if c[0] == "and":
                split(c[1])
                split(c[2])
            else:
                parts.append(c)
        split(invariant)
        k = rnd.randrange(len(parts))
        parts[k] = ("cmp", parts[k][1], parts[k][2], change_number(parts[k][3]))
        invariant = conj(*parts)
    elif what == "measure":
        measure = rnd.choice([num(5), ("sub", num(0), measure), add(measure, var(t["letters"][-1][0]))])
    elif what == "body":
        body = seq(body[1], ("assign", body[2][1], change_number(body[2][2])))
    elif what == "guard":
        guard = (guard[0], {"<": "le", "ge": ">", ">": "ge"}.get(guard[1], guard[1]), guard[2], guard[3])
    t["post"] = post
    # Un terzo delle volte l'invariante, e con le quadre la misura, sono
    # buchi che il motore deve riempire.
    if rnd.random() < 0.35:
        invariant = HOLE
        if t["total"]:
            measure = HOLE
        what += "+hole"
    t["body"] = seq(*start, ("while", guard, invariant, measure, body))
    t["mutation"] = what
    return t


def quotient():
    r"""q := a div d; r := a mod d, con d un numero o la lettera b, e la
    definizione della divisione euclidea come postcondizione. Gli errori:
    la precondizione che lascia b = 0 (la divisione per zero), il resto
    preso minore del divisore anche quando il divisore è negativo, il
    quoziente preso come quello troncato del C (2q \ge a per a negativo)."""
    a, b, q, r = var("a"), var("b"), var("q"), var("r")
    d = rnd.choice([num(2), num(3), num(-2), num(5), b, b])
    letters = [("a", "Z"), ("b", "Z"), ("q", "Z"), ("r", rnd.choice(["Z", "N0"]))]
    below = ("or", cmp("<", r, d), cmp("<", r, ("sub", num(0), d)))
    post = conj(cmp("=", a, add(mul(q, d), r)), cmp("le", num(0), r), below)
    pre = cmp("ne", b, num(0)) if d == b else TRUE
    what = rnd.choice(["none", "none", "zero", "sign", "truncated"])
    if what == "zero" and d == b:
        pre = rnd.choice([TRUE, cmp("ge", b, num(0))])
    elif what == "sign":
        post = conj(cmp("=", a, add(mul(q, d), r)), cmp("<", r, d))
    elif what == "truncated" and d == num(2):
        post = cmp("ge", mul(num(2), q), a)
    body = seq(("assign", "q", div(a, d)), ("assign", "r", mod(a, d)))
    return dict(letters=letters, inputs="ab", total=rnd.random() < 0.3, pre=pre, body=body, post=post, mutation=what)


def xor_swap():
    """Lo scambio con lo xor, a volte con un passo in meno o la
    postcondizione spostata."""
    x, y, a, b = var("x"), var("y"), var("a"), var("b")
    steps = [("assign", "x", xor(x, y)), ("assign", "y", xor(x, y)), ("assign", "x", xor(x, y))]
    post = conj(cmp("=", x, b), cmp("=", y, a))
    what = rnd.choice(["none", "none", "step", "post"])
    if what == "step":
        del steps[rnd.randrange(3)]
    elif what == "post":
        post = conj(cmp("=", x, b), cmp("=", y, add(a, num(1))))
    return dict(letters=[("x", "Z"), ("y", "Z"), ("a", "Z"), ("b", "Z")], inputs="xyab", total=rnd.random() < 0.3,
                pre=conj(cmp("=", x, a), cmp("=", y, b)), body=seq(*steps), post=post, mutation=what)


def simultaneous():
    """x, y := E_1, E_2 con E_1, E_2 in x e y, e la postcondizione
    calcolata con i valori di prima (la sostituzione simultanea), che la
    precondizione chiama c e d; a volte spostata di poco."""
    global NAMES
    e1, e2 = random_expr(["x", "y"]), random_expr(["x", "y"])
    # I polinomi di questo file sono nelle lettere di NAMES: per un momento
    # sono c e d, i valori di x e y prima dell'assegnamento.
    saved, NAMES = NAMES, "cd"
    env = {"x": p_var("c"), "y": p_var("d")}
    post = conj(cmp("=", var("x"), p_expr(poly_of(e1, env))), cmp("=", var("y"), p_expr(poly_of(e2, env))))
    NAMES = saved
    what = "none"
    if rnd.random() < 0.4:
        what = "post"
        post = (post[0], nudge(post[1]), post[2])
    return dict(letters=[(x, "Z") for x in "xycd"], inputs="xycd", total=rnd.random() < 0.3,
                pre=conj(cmp("=", var("x"), var("c")), cmp("=", var("y"), var("d"))), body=("multi", ["x", "y"], [e1, e2]),
                post=post, mutation=what)


def declaration():
    r"""\mathbf{var}\ y e poi x calcolata con y: la postcondizione deve
    valere per ogni valore di y. Gli errori: una postcondizione che vale
    solo per qualche y."""
    a, x, y = var("a"), var("x"), var("y")
    kind = rnd.choice(["square", "assume", "init"])
    what = rnd.choice(["none", "none", "post"])
    if kind == "square":
        body = seq(("var", "y"), ("assign", "x", add(a, mul(y, y))))
        post = cmp(">" if what == "post" else "ge", x, a)
    elif kind == "assume":
        body = seq(("var", "y"), ("assume", cmp(">", y, num(0))), ("assign", "x", add(a, y)))
        post = cmp(">", x, add(a, num(1))) if what == "post" else cmp(">", x, a)
    else:
        k = small()
        body = seq(("var", "y", add(a, num(k))), ("assign", "x", sub(y, a)))
        post = cmp("=", x, num(k + 1 if what == "post" else k))
    return dict(letters=[("a", "Z"), ("x", "Z"), ("y", rnd.choice(["Z", "Z", "N0"]))], inputs="ay", total=rnd.random() < 0.3,
                pre=TRUE, body=body, post=post, mutation=what)


def guarded():
    r"""Un test che divide solo dove il divisore non è zero; l'errore scambia
    i due membri del \land, e allora il test divide per zero."""
    a, b, x = var("a"), var("b"), var("x")
    safe, risky = cmp("ne", b, num(0)), cmp(rnd.choice([">", "ge", "="]), rnd.choice([div, mod])(a, b), num(small()))
    what = rnd.choice(["none", "none", "order"])
    test = ("and", risky, safe) if what == "order" else ("and", safe, risky)
    body = ("if", test, ("assign", "x", num(1)), ("assign", "x", num(0)))
    post = ("implies", cmp("=", x, num(1)), cmp("ne", b, num(0)))
    return dict(letters=[("a", "Z"), ("b", "Z"), ("x", "Z")], inputs="ab", total=rnd.random() < 0.3, pre=TRUE, body=body,
                post=post, mutation=what)


def small_linear(letters):
    """Una forma di primo grado piccola nelle lettere, a volte con un
    quoziente o un resto per una costante."""
    e = random_expr(letters, 1)
    r = rnd.random()
    if r < 0.15:
        return div(e, num(rnd.choice([2, 3])))
    if r < 0.3:
        return mod(e, num(rnd.choice([2, 3])))
    return e


def request():
    r"""Una richiesta su un programma senza cicli di una, due o tre parti:
    assegnamenti (anche simultanei o con un quoziente per una lettera),
    un \mathbf{if}, un'asserzione, un'ipotesi, una dichiarazione."""
    ask = rnd.choice(["wp", "wp", "wlp", "sp", "sp", "def"])
    names = ["x", "y"] + (["z"] if rnd.random() < 0.4 else [])
    letters = [(x, rnd.choice(["Z", "Z", "Z", "N0"]) if x == "z" else "Z") for x in names]
    if ask == "def":
        e1 = rnd.choice([div, mod])(var(rnd.choice(names)), rnd.choice([var(rnd.choice(names)), sub(var(names[0]), var(names[1]))]))
        if rnd.random() < 0.5:
            expr = cmp(rnd.choice(list(RELATIONS)), e1, num(small()))
            other = cmp("ne", var(rnd.choice(names)), num(0))
            expr = rnd.choice([("and", other, expr), ("or", expr, other), ("or", other, expr), ("implies", other, expr)])
        else:
            expr = add(e1, var(rnd.choice(names)))
        return dict(letters=letters, inputs="".join(names), total=True, ask="def", expr=expr, pre=TRUE, post=TRUE, body=None)
    parts, declared = [], False
    for _ in range(rnd.choice([1, 1, 2, 3])):
        kind = rnd.choice(["assign", "assign", "multi", "if", "assert", "assume", "var", "divide"])
        target = rnd.choice(names)
        if kind == "assign":
            parts.append(("assign", target, small_linear(names)))
        elif kind == "multi":
            parts.append(("multi", ["x", "y"], [small_linear(names), small_linear(names)]))
        elif kind == "if":
            parts.append(("if", random_comparison(names), ("assign", target, small_linear(names)), ("assign", target, small_linear(names))))
        elif kind in ("assert", "assume"):
            parts.append((kind, random_comparison(names)))
        elif kind == "var" and not declared:
            # Una dichiarazione al più: l'oracolo prova ogni suo valore.
            declared = True
            parts.append(("var", target))
        elif kind == "divide":
            parts.append(("assign", target, div(var(rnd.choice(names)), var(rnd.choice(names)))))
    if not parts:
        parts.append(("assign", names[0], small_linear(names)))
    pre, post = TRUE, TRUE
    if ask == "sp":
        x = rnd.choice(names)
        pre = rnd.choice([conj(cmp("le", num(small()), var(x)), cmp("<", var(x), num(small() + 5))), random_comparison(names),
                          cmp("=", mod(var(x), num(2)), num(rnd.choice([0, 1])))])
    else:
        post = random_comparison(names) if rnd.random() < 0.7 else conj(random_comparison(names), random_comparison(names))
    return dict(letters=letters, inputs="".join(names), total=ask == "wp", ask=ask, pre=pre, body=seq(*parts), post=post)


def declaration_of(kind, name, params, results, body, requires=None, ensures=None, decreases=None):
    """Una dichiarazione con i parametri e i risultati in Z (vedi
    tex_declaration())."""
    return dict(kind=kind, name=name, params=params, results=results, sets={x: "Z" for x in params + results},
                body=body, requires=requires, ensures=ensures, decreases=decreases)


def recursive_function():
    r"""F(n) = \mathbf{if}\ n \le 0\ \mathbf{then}\ c\ \mathbf{else}\ F(n - 1) + k\ \mathbf{fi},
    con n \ge 0 \implies F(n) = c + kn, e [x \ge 0]\ y := F(x) + e\ [y = c + kx + e]."""
    c, k = rnd.choice([0, 1, -2, 5]), rnd.choice([0, 1, 2, 3])
    n, x, y = var("n"), var("x"), var("y")
    def closed(constant):
        return ("implies", cmp("ge", n, num(0)), cmp("=", call("F", n), add(num(constant), mul(num(k), n))))
    step, ensures, decreases, mutation = sub(n, num(1)), closed(c), n, "-"
    r = rnd.random()
    if r < 0.15:
        ensures, mutation = closed(c + rnd.choice([-1, 1])), "ensures"
    elif r < 0.25:
        decreases, mutation = sub(num(0), n), "measure"
    elif r < 0.32:
        decreases, mutation = None, "no measure"
    elif r < 0.4:
        step, mutation = add(n, num(1)), "endless"
    elif r < 0.5:
        ensures, mutation = cmp("ge", call("F", n), num(c)), "weak"
    body = ite(cmp("le", n, num(0)), num(c), add(call("F", step), num(k)))
    e = rnd.choice([num(0), x, num(small())])
    post = cmp("=", y, add(add(num(c), mul(num(k), x)), e))
    if rnd.random() < 0.3:
        post, mutation = nudge(post), mutation + "+post"
    # A volte la misura, o anche la postcondizione, sono buchi.
    if decreases is not None and rnd.random() < 0.35:
        decreases, mutation = HOLE, mutation + "+hole"
        if rnd.random() < 0.5:
            ensures = HOLE
    return dict(letters=[("x", "Z"), ("y", "Z"), ("n", "Z")], inputs="x", total=rnd.random() < 0.5, pre=cmp("ge", x, num(0)),
                body=("assign", "y", add(call("F", x), e)), post=post, mutation=mutation,
                decls=[declaration_of("function", "F", ["n"], [], body, ensures=ensures, decreases=decreases)])


def method_call():
    r"""\mathbf{method}\ M(a)\ \mathbf{returns}\ (r)\ \mathbf{requires}\ a \ge L\ \mathbf{ensures}\ r = ka + m,
    con il corpo r := ka + m, e [x \ge L']\ y := M(E)\ [y = kE + m]."""
    k, m, low = rnd.choice([1, 2, 3, -1]), small(), rnd.choice([0, 1, -2])
    a, x, y = var("a"), var("x"), var("y")
    ensures, body, mutation = cmp("=", var("r"), add(mul(num(k), a), num(m))), ("assign", "r", add(mul(num(k), a), num(m))), "-"
    q = rnd.random()
    if q < 0.15:
        body, mutation = ("assign", "r", add(mul(num(k), a), num(m + 1))), "body"
    elif q < 0.3:
        ensures, mutation = cmp("ge", var("r"), add(mul(num(k), a), num(m - 1))), "weak"
    elif q < 0.4:
        ensures, mutation = None, "no ensures"
    requires = cmp("ge", a, num(low)) if rnd.random() < 0.6 else None
    arg = rnd.choice([x, add(x, num(small())), mul(num(2), x)])
    pre = cmp("ge", x, num(low + rnd.choice([0, 0, 2, -1])))
    post = cmp("=", y, add(mul(num(k), arg), num(m)))
    if rnd.random() < 0.3:
        post, mutation = nudge(post), mutation + "+post"
    return dict(letters=[("x", "Z"), ("y", "Z"), ("a", "Z"), ("r", "Z")], inputs="x", total=rnd.random() < 0.5, pre=pre,
                body=("callm", ["y"], "M", [arg]), post=post, mutation=mutation, havoc=True,
                decls=[declaration_of("method", "M", ["a"], ["r"], body, requires, ensures)])


def call_request():
    r"""Una richiesta con una chiamata: [?]\ y := F(E)\ [Q] con F non
    ricorsiva (a volte con un'espressione condizionale o una
    precondizione), [?]\ y := M(E)\ [Q] con M dalla postcondizione esatta,
    o \operatorname{Def}(F(E) + x)."""
    n, x, y = var("n"), var("x"), var("y")
    form = rnd.choice(["function", "function", "method", "def"])
    requires = cmp("ge", n, num(rnd.choice([0, 1, -1]))) if form == "def" or rnd.random() < 0.3 else None
    body = add(mul(num(rnd.choice([1, 2, -1])), n), num(small()))
    if rnd.random() < 0.4:
        body = ite(cmp(rnd.choice(["<", "le"]), n, num(small())), add(n, num(small())), sub(num(small()), n))
    arg = rnd.choice([x, add(x, num(small())), sub(num(small()), x)])
    letters = [("x", "Z"), ("y", "Z"), ("n", "Z")]
    if form == "def":
        decl = declaration_of("function", "F", ["n"], [], body, requires)
        return dict(letters=letters, inputs="x", total=True, ask="def", expr=add(call("F", arg), x), pre=TRUE, post=TRUE,
                    body=None, decls=[decl])
    post = cmp(rnd.choice(list(RELATIONS)), y, rnd.choice([num(small()), x, add(x, num(small()))]))
    if form == "function":
        decl, command = declaration_of("function", "F", ["n"], [], body, requires), ("assign", "y", call("F", arg))
    else:
        exact = cmp("=", var("r"), body)
        decl = declaration_of("method", "M", ["n"], ["r"], ("assign", "r", body), requires, exact)
        command = ("callm", ["y"], "M", [arg])
        letters.append(("r", "Z"))
    return dict(letters=letters, inputs="x", total=True, ask="wp", pre=TRUE, body=command, post=post, decls=[decl])


def check_declarations(t):
    """Esegue ogni dichiarazione con un corpo di t da ogni ingresso della
    finestra in cui vale la sua precondizione. Ritorna (rotta, annotazioni,
    senza fine): rotta è (ingresso, perché) del primo ingresso da cui la
    dichiarazione non mantiene il contratto, o None."""
    broken, flags, endless = None, set(), False
    for d in t.get("decls", []):
        if d["body"] is None:
            continue
        arrays = [list(v) for n in range(3) for v in itertools.product(range(-1, 3), repeat=n)]
        ranges = [arrays if d["sets"][p] == "A" else range(-RADIUS if SETS[d["sets"][p]][1] is None else SETS[d["sets"][p]][1], RADIUS + 1)
                  for p in d["params"]]
        for values in itertools.product(*ranges):
            frame = dict(zip(d["params"], values))
            use_declarations(t, flags)
            try:
                if d["requires"] is not None and not holds(d["requires"], frame):
                    continue
                why = declaration_outcome(d, frame)
            except OutOfSteps:
                endless = True
                continue
            if why and broken is None:
                broken = ("\\operatorname{%s}(%s)" % (d["name"], ", ".join("%s = %s" % kv for kv in frame.items())), why)
    return broken, flags, endless


def declaration_outcome(d, frame):
    """Esegue il corpo di d da frame (dove vale la precondizione): None se
    finisce con la postcondizione vera, altrimenti perché no.
    OutOfSteps se non finisce entro il tetto."""
    try:
        if d["kind"] == "function":
            call_function(d["name"], [frame[p] for p in d["params"]])
            final = frame
        else:
            # Il metodo si apre come una chiamata, perché le sue chiamate
            # ricorsive confrontino la misura con la sua.
            final = dict(frame)
            final.update({x: SETS[d["sets"][x]][1] or 0 for x in d["results"]})
            FRAMES.append((d["name"], value(d["decreases"], frame) if d["decreases"] is not None else None))
            try:
                execute(d["body"], final, d["sets"], True, FLAGS[0], [STEPS])
            finally:
                FRAMES.pop()
        if d["ensures"] is not None and d["ensures"] != HOLE and not holds(d["ensures"], final):
            return "the postcondition fails"
    except Failed as why:
        return str(why)
    except Blocked:
        return None
    return None


def rerun_declaration(t, name, frame):
    """Il problema del controesempio "da name(frame)" di Quaerens CS, o None se
    l'esecuzione di qui conferma che la dichiarazione non mantiene il
    contratto."""
    d = {d["name"]: d for d in t.get("decls", [])}.get(name)
    if d is None or sorted(frame) != sorted(d["params"]):
        return "BUG: the input of the refutation names no declaration of the item, or not all its parameters"
    use_declarations(t, set())
    if not all(in_set(d["sets"][p], frame[p]) for p in d["params"]) or (d["requires"] is not None and not holds(d["requires"], frame)):
        return "BUG: the input of the refutation is outside the precondition of the declaration"
    try:
        why = declaration_outcome(d, frame)
    except OutOfSteps:
        why = None
    return None if why else "BUG: the declaration keeps its contract from the input of the refutation"


# ---------------------------------------------------------------------------
# Le famiglie dell'audit di consolidamento (9 dicembre 2026): gli operandi
# calcolati prima di una costante, le richieste sui cicli annotati, la
# postcondizione più forte dopo un aggiornamento, i cicli che non finiscono.
# ---------------------------------------------------------------------------

def partial_atom(arrays, multisets):
    r"""Un confronto che un'esecuzione può non saper calcolare: un
    quoziente o un resto per una lettera o per zero, una lettura di a fuori
    dall'array e, con multisets, un tratto \operatorname{mset}(a, l, h) che
    ne esce o un aggiornamento a[i \leftarrow v] fuori; i multinsiemi uguali
    a se stessi, veri dove sono definiti."""
    x, y = var("x"), var("y")
    kind = rnd.choice(["div", "mod", "zero"] + (["read", "read"] if arrays else []) + (["slice", "update"] if multisets else []))
    rel = rnd.choice(list(RELATIONS))
    if kind == "div":
        return cmp(rel, div(x, rnd.choice([y, sub(x, y)])), num(small()))
    if kind == "mod":
        return cmp(rel, mod(x, rnd.choice([y, sub(y, num(1))])), num(small()))
    if kind == "zero":
        return cmp(rel, div(num(rnd.choice([1, 7])), num(0)), num(0))
    if kind == "read":
        return cmp(rel, read("a", rnd.choice([x, length("a"), sub(length("a"), num(1)), num(0)])), num(small()))
    if kind == "slice":
        side = mset(var("a"), rnd.choice([num(0), x, num(1)]), rnd.choice([length("a"), add(length("a"), num(1)), y, num(2)]))
        return cmp("=", side, side)
    side = mset(update(var("a"), rnd.choice([x, length("a"), num(0)]), num(1)))
    return cmp("=", side, side)


def constant_condition(arrays, multisets, depth=2):
    r"""Una condizione con operandi che possono non essere definiti e
    costanti \mathbf{true} e \mathbf{false} a destra o a sinistra dei
    connettivi, a volte negata. Con multisets anche la negazione di un
    confronto di multinsiemi, \ne, che Quaerens Math legge dal 9 dicembre
    2026 (la regola 18p-180a di main.c); prima queste condizioni non si
    negavano."""
    r = rnd.random()
    if depth == 0 or r < 0.25:
        if rnd.random() < 0.65:
            return partial_atom(arrays, multisets)
        return cmp(rnd.choice(list(RELATIONS)), var(rnd.choice("xy")), num(small()))
    if r < 0.35:
        return ("not", constant_condition(arrays, multisets, depth - 1))
    op = rnd.choice(["and", "or", "implies"])
    a, b = constant_condition(arrays, multisets, depth - 1), constant_condition(arrays, multisets, depth - 1)
    c = rnd.random()
    if c < 0.45:
        b = rnd.choice([TRUE, FALSE])
    elif c < 0.6:
        a = rnd.choice([TRUE, FALSE])
    return (op, a, b)


def defined_operands():
    r"""La condizione di un comando (\mathbf{assert}, \mathbf{assume}, la
    guardia di un \mathbf{if} o di un \mathbf{while}, un'espressione
    condizionale) con un operando che può non essere definito prima di una
    costante che decide il valore: l'esecuzione lo calcola, e se non è
    definito fallisce. La precondizione a volte lo rende definito. I
    multinsiemi anche nelle guardie, che nel ramo \mathbf{else} e
    all'uscita di un ciclo si negano (vedi constant_condition())."""
    arrays = rnd.random() < 0.5
    letters = [("x", "Z"), ("y", "Z"), ("z", "Z")] + ([("a", "A")] if arrays else [])
    where = rnd.choice(["assert", "assume", "if", "ite", "while"])
    c = constant_condition(arrays, arrays and rnd.random() < 0.5)
    if where in ("assert", "assume"):
        body = (where, c)
    elif where == "if":
        body = ("if", c, ("assign", "z", num(1)), ("assign", "z", num(2)))
    elif where == "ite":
        body = ("assign", "z", ite(c, num(1), num(2)))
    else:
        # La guardia è falsa dove è definita: il ciclo non fa giri.
        body = ("while", rnd.choice([("and", c, FALSE), ("and", FALSE, c)]), TRUE, num(0), ("skip",))
    pre = rnd.choice([TRUE, TRUE, cmp("ne", var("y"), num(0))] + ([cmp("<", num(0), length("a"))] if arrays else []))
    return dict(letters=letters, inputs="xya" if arrays else "xy", total=rnd.random() < 0.5, pre=pre, body=body, post=TRUE, mutation=where)


def nonterminating():
    r"""Un ciclo con le quadre che a volte non finisce: un passo che salta
    l'uscita, un passo nel verso sbagliato, \mathbf{while}\ \mathbf{true},
    una guardia che resta vera; accanto, le forme che finiscono. L'oracolo
    vede un'esecuzione che non finisce quando lo stato torna uguale in testa
    al ciclo; allora DIMOSTRATO è un errore."""
    x, y = var("x"), var("y")
    shape = rnd.choice(["jump", "wrong_way", "forever", "chase", "count"])
    invariant = rnd.choice([TRUE, cmp("ge", x, num(0))])
    measure = rnd.choice([x, sub(y, x), num(0), add(x, num(1))])
    pre = rnd.choice([TRUE, cmp("ge", x, num(0))])
    if shape == "jump":
        guard, body = cmp("ne", x, num(0)), ("assign", "x", sub(x, num(rnd.choice([1, 2, 3]))))
    elif shape == "wrong_way":
        guard, body = cmp(">", x, num(0)), ("assign", "x", add(x, num(rnd.choice([0, 1]))))
    elif shape == "forever":
        guard, body = TRUE, rnd.choice([("skip",), ("assign", "y", y)])
    elif shape == "chase":
        guard, body = cmp("ne", x, y), ("assign", "x", add(x, num(1)))
    else:
        guard, body = cmp(">", x, num(0)), ("assign", "x", sub(x, num(1)))
    return dict(letters=[("x", "Z"), ("y", "Z")], inputs="xy", total=True, pre=pre, body=("while", guard, invariant, measure, body),
                post=TRUE, mutation=shape)


def assigned_letters(c):
    """Le lettere che il comando c assegna, in ordine."""
    if c[0] in ("assign", "store"):
        return [c[1]]
    if c[0] == "multi":
        return list(c[1])
    if c[0] == "seq":
        return assigned_letters(c[1]) + [x for x in assigned_letters(c[2]) if x not in assigned_letters(c[1])]
    if c[0] == "if":
        return assigned_letters(c[2]) + [x for x in assigned_letters(c[3]) if x not in assigned_letters(c[2])]
    return []


WIDE = 8  # i valori che l'oracolo dei cicli annotati prova per una lettera assegnata dal ciclo


def annotated_pre(t, s):
    r"""La precondizione del ciclo annotato della richiesta t nello stato s,
    calcolata qui eseguendo, senza condizioni di verifica: dopo i comandi
    prima del ciclo vale l'invariante J e, per ogni valore delle lettere che
    il corpo assegna nella finestra larga in cui vale J, la guardia si
    calcola; dove vale, la misura (con le quadre) non è negativa, il corpo
    si esegue senza errori e riporta J, con la misura scesa; dove non vale,
    vale la postcondizione. Ritorna (valore, testimone): False con il valore
    delle lettere che lo smentisce, o True (nella finestra)."""
    body = t["body"]
    init, loop = (body[1], body[2]) if body[0] == "seq" else (None, body)
    guard, invariant, measure, inside = loop[1], loop[2], loop[3], loop[4]
    domains = dict(t["letters"])
    start = dict(s)
    if init is not None:
        try:
            execute(init, start, domains, t["total"], set(), [STEPS])
        except (Failed, Blocked, OutOfSteps):
            return False, start
    if not holds(invariant, start):
        return False, start
    moved = assigned_letters(inside)
    for values in itertools.product(range(-WIDE, WIDE + 1), repeat=len(moved)):
        w = dict(start)
        w.update(zip(moved, values))
        if not all(in_set(domains[x], w[x]) for x in moved) or not holds(invariant, w):
            continue
        try:
            going = holds(guard, w, True)
        except Failed:
            return False, w
        if not going:
            if not holds(t["post"], w):
                return False, w
            continue
        before = value(measure, w) if t["total"] else None
        if before is not None and before < 0:
            return False, w
        after = dict(w)
        try:
            execute(inside, after, domains, t["total"], set(), [STEPS])
        except Blocked:
            continue
        except (Failed, OutOfSteps):
            return False, w
        if not holds(invariant, after) or (before is not None and not value(measure, after) < before):
            return False, w
    return True, None


def loop_request():
    r"""La precondizione più debole [?] o liberale \{?\} di un ciclo
    annotato (capitolo C10 di main.c, il ciclo di Leino): un conto alla
    rovescia, un conto fino a y, un conto con un secondo contatore; con
    l'invariante giusto, \mathbf{true} o spostato, la misura giusta o no.
    L'oracolo (loop_oracle()) controlla che dove la risposta vale ogni
    esecuzione finisca bene, e la confronta con annotated_pre()."""
    ask = rnd.choice(["wp", "wp", "wlp"])
    x, y, z = var("x"), var("y"), var("z")
    shape = rnd.choice(["down", "up", "pair"])
    init = None
    if shape == "down":
        step = rnd.choice([1, 1, 2])
        guard, inside, measure = cmp(">", x, num(0)), ("assign", "x", sub(x, num(step))), rnd.choice([x, x, add(x, num(1))])
        invariant = rnd.choice([TRUE, cmp("ge", x, num(0)), cmp("ge", x, num(-1)), cmp("ge", x, num(1))])
        post = rnd.choice([cmp("=", x, num(0)), cmp("le", x, num(0)), cmp("ge", x, num(-1))])
        letters, inputs = [("x", "Z")], "x"
    elif shape == "up":
        guard, inside, measure = cmp("<", x, y), ("assign", "x", add(x, num(1))), rnd.choice([sub(y, x), sub(y, x), x])
        invariant = rnd.choice([TRUE, cmp("le", x, y), cmp("le", x, add(y, num(1)))])
        post = rnd.choice([cmp("=", x, y), cmp("ge", x, y), cmp("le", x, add(y, num(1)))])
        letters, inputs = [("x", "Z"), ("y", "Z")], "xy"
    else:
        init = ("assign", "z", num(0))
        guard, inside, measure = cmp(">", x, num(0)), seq(("assign", "x", sub(x, num(1))), ("assign", "z", add(z, num(1)))), x
        invariant = rnd.choice([conj(cmp("ge", x, num(0)), cmp("ge", z, num(0))), cmp("ge", x, num(0)), TRUE])
        post = rnd.choice([cmp("ge", z, num(rnd.choice([0, 2, 3]))), cmp("=", x, num(0))])
        letters, inputs = [("x", "Z"), ("z", "Z")], "x"
    loop = ("while", guard, invariant, measure if ask == "wp" else None, inside)
    body = seq(init, loop) if init else loop
    return dict(letters=letters, inputs=inputs, total=ask == "wp", ask=ask, pre=TRUE, body=body, post=post, oracle=loop_oracle,
                mutation=shape)


def loop_oracle(t, answer):
    """Il problema della risposta answer alla richiesta t su un ciclo
    annotato, o None. Dove la risposta vale, ogni esecuzione deve finire
    bene (con la postcondizione vera; con [?] anche finire, e un ciclo che
    ripete uno stato non finisce): se no BUG.
    Dove vale, la precondizione delle annotazioni non deve avere un
    testimone contro nella finestra larga: se lo ha, BUG; dove non vale e
    la finestra non trova testimoni, SUSPECT (la finestra è finita)."""
    domains = dict(t["letters"])
    for s in states(t, RADIUS):
        if any(x not in t["inputs"] and s[x] != 0 for x, _ in t["letters"]):
            continue
        got = holds(answer, s)
        if got:
            end = dict(s)
            use_declarations(t, set())
            try:
                execute(t["body"], end, domains, t["total"], set(), [STEPS])
                good = holds(t["post"], end)
            except Blocked:
                good = True
            except NeverEnds:
                good = not t["total"]
            except OutOfSteps:
                # Oltre il tetto dei passi non si sa: lo stato non conta.
                good = True
            except Failed:
                good = False
            if not good:
                return "BUG: at %s the answer holds, but the run does not end well" % s
        pre, witness = annotated_pre(t, s)
        if got and not pre:
            return "BUG: at %s the answer holds, but the annotations fail at %s" % (s, witness)
        if not got and pre:
            return "SUSPECT: at %s the answer is false, but the annotations hold for every value in the window" % s
    return None


def loop_sp_request():
    r"""La postcondizione più forte \{P\}\ C\ \{?\} di un programma con un
    ciclo annotato (capitolo C10 di main.c, cs_sp_rule()): le forme di
    loop_request(), con una precondizione che a volte non dà l'invariante
    e invarianti a volte non induttivi. L'oracolo (loop_sp_oracle())
    esegue da una finestra larga."""
    x, y, z = var("x"), var("y"), var("z")
    shape = rnd.choice(["down", "up", "pair"])
    init = None
    if shape == "down":
        step = rnd.choice([1, 1, 2])
        guard, inside = cmp(">", x, num(0)), ("assign", "x", sub(x, num(step)))
        invariant = rnd.choice([TRUE, cmp("ge", x, num(0)), cmp("ge", x, num(-1)), cmp("ge", x, num(1))])
        pre = rnd.choice([TRUE, cmp("ge", x, num(0)), cmp("ge", x, num(2)), cmp("=", x, num(5))])
        letters, inputs = [("x", "Z")], "x"
    elif shape == "up":
        guard, inside = cmp("<", x, y), ("assign", "x", add(x, num(1)))
        invariant = rnd.choice([TRUE, cmp("le", x, y), cmp("le", x, add(y, num(1)))])
        pre = rnd.choice([TRUE, cmp("le", x, y), conj(cmp("=", x, num(0)), cmp("ge", y, num(0)))])
        letters, inputs = [("x", "Z"), ("y", "Z")], "xy"
    else:
        init = ("assign", "z", num(0))
        guard, inside = cmp(">", x, num(0)), seq(("assign", "x", sub(x, num(1))), ("assign", "z", add(z, num(1))))
        invariant = rnd.choice([conj(cmp("ge", x, num(0)), cmp("ge", z, num(0))), cmp("ge", z, num(0)), TRUE])
        pre = rnd.choice([TRUE, cmp("ge", x, num(0))])
        letters, inputs = [("x", "Z"), ("z", "Z")], "x"
    loop = ("while", guard, invariant, None, inside)
    return dict(letters=letters, inputs=inputs, total=False, ask="sp", pre=pre, body=seq(init, loop) if init else loop, post=TRUE,
                oracle=loop_sp_oracle, mutation=shape)


def loop_sp_oracle(t, answer):
    """Il problema della risposta answer alla richiesta sp t su un ciclo
    annotato, o None. Da ogni stato della finestra larga in cui vale P:
    un'esecuzione che finisce deve finire dove la risposta vale; e poiché la
    risposta vale solo con le condizioni delle annotazioni dimostrate, un
    invariante falso in testa a un giro raggiunto è anche lui un BUG. Uno
    stato in cui la risposta vale senza essere raggiunto non conta: la
    risposta è quella delle annotazioni, più debole di quella vera."""
    domains = dict(t["letters"])
    for s in states(t, WIDE):
        if any(x not in t["inputs"] and s[x] != 0 for x, _ in t["letters"]) or not holds(t["pre"], s):
            continue
        end, flags = dict(s), set()
        try:
            execute(t["body"], end, domains, False, flags, [STEPS])
        except (Blocked, Failed, OutOfSteps):
            continue
        if "invariant" in flags:
            return "BUG: solved, but from %s a turn of the loop is reached where the invariant is false" % s
        try:
            if not holds(answer, end):
                return "BUG: from %s a run ends at %s, where the answer is false" % (s, end)
        except NoValue:
            continue
    return None


def update_request():
    r"""La postcondizione più forte \{P\}\ C\ \{?\} dopo uno o due
    aggiornamenti di un array (capitolo C10 di main.c): una costante, un
    valore che legge l'elemento cancellato, una lettera a un indice
    qualsiasi. L'oracolo (update_oracle()) esegue da tutti gli stati di una
    finestra larga in cui vale P e confronta gli stati finali con la
    risposta in una finestra stretta."""
    a, i, x = "a", var("i"), var("x")
    inside = conj(cmp("le", num(0), i), cmp("<", i, length(a)))
    pre = rnd.choice([cmp("=", length(a), num(1)), cmp("=", length(a), num(2)), inside, conj(inside, cmp(">", read(a, i), num(0))),
                      conj(inside, cmp("=", read(a, num(0)), num(1))), TRUE])
    one = lambda: rnd.choice([("store", a, num(0), num(rnd.choice([0, 1, 2]))), ("store", a, i, x), ("store", a, i, add(read(a, i), num(1))),
                              ("store", a, i, num(0)), ("store", a, num(0), add(read(a, num(0)), x))])
    body = one() if rnd.random() < 0.6 else seq(one(), one())
    return dict(letters=[("a", "A"), ("i", "Z"), ("x", "Z")], inputs="aix", total=False, ask="sp", pre=pre, body=body, post=TRUE,
                oracle=update_oracle, mutation="updates")


def update_oracle(t, answer):
    """Il problema della risposta answer alla richiesta sp t dopo gli
    aggiornamenti, o None: uno stato finale raggiunto dalla finestra larga
    (array lunghi fino a 2 con elementi tra -6 e 7, abbastanza perché ogni
    elemento cancellato di uno stato stretto ci stia, anche dopo due
    aggiornamenti a[0] + x con |x| al più 2 e uno a[i] + 1) in cui la risposta è
    falsa è un BUG; uno stato della finestra stretta (elementi tra -1 e 2)
    in cui la risposta vale senza essere raggiunto è SUSPECT. Una risposta
    che legge fuori dall'array non ha valore lì, e quello stato non conta."""
    domains = dict(t["letters"])

    def frozen(s):
        return (tuple(s["a"]), s["i"], s["x"])

    def window_of(lo, hi):
        for n in range(3):
            for arr in itertools.product(range(lo, hi + 1), repeat=n):
                for iv in range(-2, 3):
                    for xv in range(-2, 3):
                        yield {"a": list(arr), "i": iv, "x": xv}

    reached = set()
    for s in window_of(-6, 7):
        try:
            if not holds(t["pre"], s):
                continue
        except NoValue:
            continue
        end = dict(s)
        try:
            execute(t["body"], end, domains, False, set(), [STEPS])
        except (Failed, Blocked):
            continue
        reached.add(frozen(end))
    for f in window_of(-1, 2):
        try:
            got = holds(answer, f)
        except NoValue:
            continue
        if frozen(f) in reached and not got:
            return "BUG: a run ends at %s, where the answer is false" % f
        if got and frozen(f) not in reached:
            return "SUSPECT: the answer holds at %s, which no run from the wide window reaches" % f
    return None


# ---------------------------------------------------------------------------
# I costrutti tradotti nel nucleo (capitolo C20 di main.c): famiglie con un
# oracolo proprio, che non usa gli alberi di sopra. Una famiglia così ritorna
# la voce già scritta ("text") e la funzione che giudica il verdetto
# ("check"): l'oracolo esegue il programma con i suoi valori (un record è un
# dizionario di Python, non le lettere dei campi), da tutti gli ingressi di
# una finestra, e confronta. Con RECORDS=1 solo queste.
# ---------------------------------------------------------------------------

class RecordFailure(Exception):
    """Un'esecuzione fallisce: un quoziente per zero, un campo fuori dal suo insieme."""


REC_TYPE = r"\langle x \colon \mathbb{Z}, y \colon \mathbb{N}_{0} \rangle"
REC_SETS = {"x": None, "y": 0}


def rec_tex(e):
    """Un'espressione dell'oracolo dei record, scritta nella notazione."""
    kind = e[0]
    if kind == "num":
        return str(e[1]) if e[1] >= 0 else "(-%d)" % -e[1]
    if kind == "int":
        return e[1]
    if kind == "field":
        return "%s.%s" % (e[1], e[2])
    if kind == "ite":
        return r"(\mathbf{if}\ %s\ \mathbf{then}\ %s\ \mathbf{else}\ %s\ \mathbf{fi})" % (rec_tex_cond(e[1]), rec_tex(e[2]), rec_tex(e[3]))
    op = {"add": "+", "sub": "-", "mul": r"\cdot", "div": r"\operatorname{div}"}[kind]
    return "(%s %s %s)" % (rec_tex(e[1]), op, rec_tex(e[2]))


def rec_tex_cond(c):
    if c[0] == "eq":
        return "%s = %s" % (rec_tex(c[1]), rec_tex(c[2]))
    if c[0] == "receq":
        return "%s %s %s" % (c[1], "=" if c[3] else r"\ne", c[2])
    if c[0] == "not":
        return r"\lnot (%s)" % rec_tex_cond(c[1])
    return r"(%s \land %s)" % (rec_tex_cond(c[1]), rec_tex_cond(c[2]))


def rec_value(e, s):
    """Il valore di e nello stato s (record come dizionari); la divisione
    euclidea, e RecordFailure per un divisore zero."""
    kind = e[0]
    if kind == "num":
        return e[1]
    if kind == "int":
        return s[e[1]]
    if kind == "field":
        return s[e[1]][e[2]]
    if kind == "ite":
        return rec_value(e[2] if rec_holds(e[1], s) else e[3], s)
    a, b = rec_value(e[1], s), rec_value(e[2], s)
    if kind == "add":
        return a + b
    if kind == "sub":
        return a - b
    if kind == "mul":
        return a * b
    if b == 0:
        raise RecordFailure("a division by zero")
    return euclid(a, b, True)[0]


def rec_holds(c, s):
    if c[0] == "eq":
        return rec_value(c[1], s) == rec_value(c[2], s)
    if c[0] == "receq":
        return (s[c[1]] == s[c[2]]) == c[3]
    if c[0] == "not":
        return not rec_holds(c[1], s)
    return rec_holds(c[1], s) and rec_holds(c[2], s)


def rec_assign(s, name, record):
    """Assegna il record intero record (un dizionario nuovo) alla lettera name."""
    for f, low in REC_SETS.items():
        if low is not None and record[f] < low:
            raise RecordFailure("a field leaves its set")
    s[name] = record


def rec_execute(c, s):
    """Esegue il comando c dell'oracolo dei record nello stato s."""
    kind = c[0]
    if kind == "setf":
        rec_assign(s, c[1], dict(s[c[1]], **{c[2]: rec_value(c[3], s)}))
    elif kind == "setr":
        values = {f: rec_value(e, s) for f, e in sorted(c[2].items())}
        rec_assign(s, c[1], values)
    elif kind == "copy":
        rec_assign(s, c[1], dict(s[c[2]]))
    elif kind == "swap":
        s[c[1]], s[c[2]] = s[c[2]], s[c[1]]
    elif kind == "if":
        rec_execute(c[2] if rec_holds(c[1], s) else c[3], s)
    else:
        for part in c[1:]:
            rec_execute(part, s)


def rec_tex_command(c):
    kind = c[0]
    if kind == "setf":
        return "%s.%s := %s" % (c[1], c[2], rec_tex(c[3]))
    if kind == "setr":
        return r"%s := \langle %s \rangle" % (c[1], ", ".join("%s = %s" % (f, rec_tex(e)) for f, e in sorted(c[2].items())))
    if kind == "copy":
        return "%s := %s" % (c[1], c[2])
    if kind == "swap":
        return "%s, %s := %s, %s" % (c[1], c[2], c[2], c[1])
    if kind == "if":
        return r"\mathbf{if}\ %s\ \mathbf{then}\ %s\ \mathbf{else}\ %s\ \mathbf{fi}" % (rec_tex_cond(c[1]), rec_tex_command(c[2]), rec_tex_command(c[3]))
    return r";\ ".join(rec_tex_command(part) for part in c[1:])


def rec_symbolic(c, s):
    """Esegue c sui valori simbolici s (alberi nelle lettere fantasma a, b,
    c, d), senza controllare nulla: dà le espressioni dei campi alla fine.
    Una condizione diventa un'espressione condizionale."""
    def sub(e):
        if e[0] == "field":
            return s[e[1]][e[2]]
        if e[0] in ("num", "int"):
            return e
        if e[0] == "ite":
            return ("ite", subc(e[1]), sub(e[2]), sub(e[3]))
        return (e[0], sub(e[1]), sub(e[2]))

    def subc(k):
        if k[0] == "eq":
            return ("eq", sub(k[1]), sub(k[2]))
        if k[0] == "receq":
            both = ("and", ("eq", s[k[1]]["x"], s[k[2]]["x"]), ("eq", s[k[1]]["y"], s[k[2]]["y"]))
            return both if k[3] else ("not", both)
        return ("and", subc(k[1]), subc(k[2]))
    kind = c[0]
    if kind == "setf":
        s[c[1]] = dict(s[c[1]], **{c[2]: sub(c[3])})
    elif kind == "setr":
        s[c[1]] = {f: sub(e) for f, e in c[2].items()}
    elif kind == "copy":
        s[c[1]] = dict(s[c[2]])
    elif kind == "swap":
        s[c[1]], s[c[2]] = s[c[2]], s[c[1]]
    elif kind == "if":
        test = subc(c[1])
        yes, no = {k: dict(v) for k, v in s.items()}, {k: dict(v) for k, v in s.items()}
        rec_symbolic(c[2], yes)
        rec_symbolic(c[3], no)
        for r in s:
            s[r] = {f: yes[r][f] if yes[r][f] == no[r][f] else ("ite", test, yes[r][f], no[r][f]) for f in s[r]}
    else:
        for part in c[1:]:
            rec_symbolic(part, s)


def rec_random_expr(depth=1):
    choices = [("field", rnd.choice("pq"), rnd.choice("xy")), ("num", rnd.randint(-3, 3))]
    if depth > 0:
        a, b = rec_random_expr(depth - 1), rec_random_expr(depth - 1)
        choices.append((rnd.choice(["add", "sub", "mul"]), a, b))
    return rnd.choice(choices)


def rec_natural():
    """Un valore che non è mai negativo: un campo y più un numero naturale."""
    return ("add", ("field", rnd.choice("pq"), "y"), ("num", rnd.randint(0, 2)))


def rec_random_command(mutation):
    kind = rnd.choice(["setf", "setf", "setr", "copy", "swap", "if"])
    if kind == "setf":
        # Il campo y in \mathbb{N}_{0}: un valore non negativo, tranne nella
        # mutazione "nat", che può portarlo sotto lo zero.
        field = rnd.choice("xy")
        value = rec_random_expr()
        if field == "y" and mutation != "nat":
            value = rec_natural()
        return ("setf", rnd.choice("pq"), field, value)
    if kind == "setr":
        return ("setr", rnd.choice("pq"), {"x": rec_random_expr(), "y": rec_natural() if mutation != "nat" else rec_random_expr()})
    if kind == "copy":
        return ("copy", "p", "q") if rnd.random() < 0.5 else ("copy", "q", "p")
    if kind == "swap":
        return ("swap", "p", "q")
    test = ("receq", "p", "q", rnd.random() < 0.5) if rnd.random() < 0.5 else ("eq", ("field", "p", "x"), ("num", rnd.randint(-2, 2)))
    return ("if", test, ("setf", "p", "x", rec_random_expr()), ("setf", "q", "x", rec_random_expr()))


def rec_check_factory(program, post, inputs_of):
    """La funzione che giudica il verdetto di una voce con i record: esegue
    program da ogni ingresso della finestra e confronta con il verdetto."""
    def outcome(s):
        s = {k: dict(v) if isinstance(v, dict) else v for k, v in s.items()}
        try:
            rec_execute(program, s)
        except RecordFailure as why:
            return str(why)
        return None if rec_holds(post, s) else "the postcondition fails"

    def check(text):
        broken = None
        for s in inputs_of():
            why = outcome(s)
            if why:
                broken = (s, why)
                break
        verdict = text.split(":", 1)[0]
        if verdict == "PROVED" and broken:
            return "BUG: proved, but from %s %s" % broken
        if verdict == "FALSE":
            found = dict(re.findall(r"([a-z](?:\.[a-z])?) = (-?\d+)", text.split(" the run ")[0].split(" a division")[0].split(" the letter")[0]))
            s = {"p": {}, "q": {}}
            for name, v in found.items():
                if "." in name:
                    s[name[0]][name[2]] = int(v)
                else:
                    s[name] = int(v)
            for x in "abcd":
                s.setdefault(x, 0)
            if any(set(s[r]) != {"x", "y"} for r in "pq"):
                return "BUG: the input of the refutation is not readable: %s" % text
            if s["p"]["y"] < 0 or s["q"]["y"] < 0 or not (s["p"] == {"x": s["a"], "y": s["b"]} and s["q"] == {"x": s["c"], "y": s["d"]}):
                return "BUG: the input of the refutation is outside the sets or the precondition"
            if outcome(s) is None:
                return "BUG: the run from the input of the refutation keeps the promise here"
        if verdict == "NOT PROVED" and broken:
            return "NOTE: not proved, but the window breaks it from %s (%s)" % broken
        if verdict == "UNSUPPORTED":
            return "NOTE: the generator wrote a triple that Quaerens CS does not read: %s" % text
        return None
    return check


def records():
    """Programmi di record senza cicli: campi, record interi, copie, scambi,
    condizionali con un confronto di record. La precondizione lega i campi
    alle lettere fantasma a, b, c, d; la postcondizione dice i campi alla
    fine, calcolati qui per esecuzione simbolica, a volte spostata di uno
    (post), a volte con un campo di \\mathbb{N}_{0} che può diventare
    negativo (nat) o un quoziente per un campo che può essere zero (div)."""
    mutation = rnd.choice(["-", "-", "post", "nat", "div"])
    # Al più un condizionale: con più di uno le espressioni condizionali
    # della postcondizione si annidano, e le condizioni di verifica hanno
    # centinaia di casi (il 9 dicembre 2026 Quaerens Math ne scartava qualche
    # passo al controllo indipendente: si annota, ma non è ciò che questa
    # famiglia prova).
    commands = []
    for _ in range(rnd.randint(1, 4)):
        c = rec_random_command(mutation)
        while c[0] == "if" and any(d[0] == "if" for d in commands):
            c = rec_random_command(mutation)
        commands.append(c)
    program = ("seq",) + tuple(commands)
    if mutation == "div":
        program = program + (("setf", "p", "x", ("div", ("num", 6), ("field", "q", "y"))),)
    symbolic = {"p": {"x": ("int", "a"), "y": ("int", "b")}, "q": {"x": ("int", "c"), "y": ("int", "d")}}
    rec_symbolic(program, symbolic)
    parts = [("eq", ("field", r, f), symbolic[r][f]) for r in "pq" for f in "xy"]
    if mutation == "post":
        r, f = rnd.choice("pq"), rnd.choice("xy")
        parts[("pq".index(r)) * 2 + "xy".index(f)] = ("eq", ("field", r, f), ("add", symbolic[r][f], ("num", 1)))
    post = parts[0]
    for part in parts[1:]:
        post = ("and", post, part)
    pre = r"p = \langle x = a, y = b \rangle \land q = \langle x = c, y = d \rangle"
    text = r"\forall p, q \in %s\ \forall a, b, c, d \in \mathbb{Z}\ [%s]\ %s\ [%s]" % (REC_TYPE, pre, rec_tex_command(program), rec_tex_cond(post))

    def inputs():
        for a, b, c, d in itertools.product(range(-2, 3), range(0, 3), range(-2, 3), range(0, 3)):
            yield {"p": {"x": a, "y": b}, "q": {"x": c, "y": d}, "a": a, "b": b, "c": c, "d": d}
    return {"custom": True, "text": text, "check": rec_check_factory(program, post, inputs), "mutation": mutation}


# ---------------------------------------------------------------------------
# Le sequenze intere e i flussi (capitolo C3b di main.c), con SEQUENCES=1:
# l'oracolo esegue con le liste di Python. Un termine di sequenza è
# ("arr", lettera), ("lit", [valori]), ("cat", A, B), ("sub", A, l, h) con l
# e h lettere intere o numeri.
# ---------------------------------------------------------------------------

def seq_tex(term):
    kind = term[0]
    if kind == "arr":
        return term[1]
    if kind == "lit":
        return r"\langle %s \rangle" % ", ".join(str(v) if isinstance(v, int) and v >= 0 else "(%s)" % v if isinstance(v, int) else v for v in term[1]) \
            if term[1] else r"\langle \rangle"
    if kind == "cat":
        return r"(%s \frown %s)" % (seq_tex(term[1]), seq_tex(term[2]))
    return r"\operatorname{sub}(%s, %s, %s)" % (seq_tex(term[1]), term[2], term[3])


def seq_value(term, s):
    """La lista del termine nello stato s; RecordFailure per un tratto fuori."""
    kind = term[0]
    if kind == "arr":
        return list(s[term[1]])
    if kind == "lit":
        return [v if isinstance(v, int) else s[v] for v in term[1]]
    if kind == "cat":
        return seq_value(term[1], s) + seq_value(term[2], s)
    whole = seq_value(term[1], s)
    low, high = (v if isinstance(v, int) else s[v] for v in term[2:4])
    if not 0 <= low <= high <= len(whole):
        raise RecordFailure("a slice outside the sequence")
    return whole[low:high]


def seq_substitute(term, env):
    """Il termine con le lettere di array sostituite dai termini di env
    (l'esecuzione simbolica dei programmi senza tratti)."""
    if term[0] == "arr":
        return env.get(term[1], term)
    if term[0] == "cat":
        return ("cat", seq_substitute(term[1], env), seq_substitute(term[2], env))
    return term


def seq_check_factory(run, inputs, readable):
    """La funzione che giudica il verdetto: run(s) esegue da s e ritorna la
    violazione o None; readable(dict) completa e controlla un ingresso letto
    dal verdetto, o None se non sta nella precondizione."""
    def check(text):
        broken = None
        for s in inputs():
            why = run(s)
            if why:
                broken = (s, why)
                break
        verdict = text.split(":", 1)[0]
        if verdict == "PROVED" and broken:
            return "BUG: proved, but from %s %s" % broken
        if verdict == "FALSE":
            head = re.split(r" (?:the run|a division|a slice|an index|the letter|an assertion)", text, maxsplit=1)[0]
            found = {x: ([int(w) for w in v[1:-1].split(",") if w.strip()] if v.startswith("[") else int(v))
                     for x, v in re.findall(r"([A-Za-z]) = (-?\d+|\[[-\d, ]*\])", head)}
            s = readable(found)
            if s is None:
                return "BUG: the input of the refutation is not readable or outside the precondition: %s" % text
            if run(s) is None:
                return "BUG: the run from the input of the refutation keeps the promise here"
        if verdict == "NOT PROVED" and broken:
            return "NOTE: not proved, but the window breaks it from %s (%s)" % broken
        if verdict == "UNSUPPORTED":
            return "NOTE: the generator wrote a triple that Quaerens CS does not read: %s" % text
        return None
    return check


SEQ_LISTS = [[], [0], [1], [2, 0], [1, 1], [0, 2, 1]]


def sequences():
    """Assegnamenti di sequenze intere: concatenazioni, elenchi, testi,
    copie e tratti, con la precondizione che lega c e d alle copie di s e t.
    La postcondizione dice u come termine nelle copie (senza tratti) o la sua
    lunghezza (con un tratto); a volte è sbagliata (post), a volte un tratto
    può uscire (slice)."""
    mutation = rnd.choice(["-", "-", "post", "slice"])
    program, env, has_slice = [], {"s": ("arr", "c"), "t": ("arr", "d"), "u": ("arr", "u0")}, False
    for _ in range(rnd.randint(1, 3)):
        target = rnd.choice("stu")
        choice = rnd.choice(["cat", "lit", "text", "copy", "front"] + (["sub"] if mutation != "post" else []))
        if choice == "cat":
            term = ("cat", ("arr", rnd.choice("st")), ("arr", rnd.choice("tu")))
        elif choice == "lit":
            term = ("lit", [rnd.randint(-2, 3) for _ in range(rnd.randint(0, 2))])
        elif choice == "text":
            term = ("lit", [ord(ch) for ch in rnd.choice(["a", "ab", "x"])])
            choice = "text"
        elif choice == "copy":
            term = ("arr", rnd.choice("st"))
        elif choice == "front":
            term = ("cat", ("lit", [rnd.randint(0, 2)]), ("arr", target))
        else:
            term = ("sub", ("arr", rnd.choice("st")), "i", "j")
            has_slice = True
        program.append((target, term, choice == "text"))
        env = dict(env, **{target: seq_substitute(term, env)}) if choice != "sub" else env
    guard = r" \land 0 \le i \le j \le \operatorname{len}(s) \land j \le \operatorname{len}(t)" if has_slice and mutation != "slice" else ""

    def run_program(s):
        s = {k: list(v) if isinstance(v, list) else v for k, v in s.items()}
        try:
            for target, term, _ in program:
                s[target] = seq_value(term, s)
        except RecordFailure as why:
            return str(why), s
        return None, s

    if has_slice:
        post_text, post = r"\operatorname{len}(u) \ge 0", lambda s: len(s["u"]) >= 0
    else:
        final = env["u"]
        if mutation == "post":
            final = ("cat", final, ("lit", [1]))
        post_text = "u = %s" % seq_tex(final).replace("u0", "u")
        if "u0" in seq_tex(final):
            post_text, post = r"\operatorname{len}(u) \ge 0", lambda s: True
        else:
            post = lambda s, final=final: s["u"] == seq_value(final, s)
    lines = []
    for target, term, text in program:
        lines.append("%s := %s" % (target, r"\texttt{%s}" % "".join(chr(v) for v in term[1]) if text else seq_tex(term)))
    # Le copie c e d solo dove la postcondizione le nomina: con loro gli
    # array sono cinque, e la finestra di Quaerens CS ne prova pochi valori
    # (cs_window_size()), troppo pochi per smentire un tratto.
    copies = not has_slice
    pre = (r"c = s \land d = t" if copies else r"\mathbf{true}") + guard
    arrays = "s, t, u, c, d" if copies else "s, t, u"
    formula = r"\forall %s \in \mathbb{Z}^{*}\ \forall i, j \in \mathbb{Z}\ [%s]\ %s\ [%s]" % (arrays, pre, r";\ ".join(lines), post_text)

    def holds_pre(s):
        return (not copies or s["c"] == s["s"] and s["d"] == s["t"]) and (not guard or 0 <= s["i"] <= s["j"] <= len(s["s"]) and s["j"] <= len(s["t"]))

    def run(s):
        why, end = run_program(s)
        return why or (None if post(dict(end, c=s["c"], d=s["d"])) else "the postcondition fails")

    def inputs():
        for a, b, u, i, j in itertools.product(SEQ_LISTS, SEQ_LISTS, SEQ_LISTS[:3], range(-1, 4), range(-1, 4)):
            s = {"s": a, "t": b, "u": u, "c": a, "d": b, "i": i, "j": j}
            if holds_pre(s):
                yield s

    def readable(found):
        if set(found) != ({"s", "t", "u", "c", "d", "i", "j"} if copies else {"s", "t", "u", "i", "j"}):
            return None
        found.setdefault("c", found["s"])
        found.setdefault("d", found["t"])
        return found if holds_pre(found) else None
    return {"custom": True, "text": formula, "check": seq_check_factory(run, inputs, readable), "mutation": mutation}


def streams():
    """Letture e scritture dei flussi: ogni valore letto da i, più k, si
    scrive su o. La precondizione dice che i ha abbastanza valori e dà
    l'ultimo letto (v), tranne nella mutazione empty, dove i può essere più
    corto; la postcondizione dice la lunghezza di o e l'ultimo valore
    scritto, a volte spostato di uno (post). Poche lettere, e una intera
    invece di una copia di i, perché la finestra delle esecuzioni di
    Quaerens CS (cs_window_size()) prende meno valori per lettera quando le
    lettere sono tante."""
    # Al più due letture: gli array piccoli della finestra di Quaerens CS con
    # quattro lettere arrivano a due elementi, e una tripla sbagliata con tre
    # letture non sarebbe smentita (NOTE).
    mutation = rnd.choice(["-", "-", "post", "empty"])
    reads, k = rnd.randint(1, 2), rnd.randint(-1, 2)
    shift = 1 if mutation == "post" else 0
    write = (r"x + %d" % k) if k >= 0 else (r"x - %d" % -k)
    lines = [r"\mathbf{read}\ x\ \mathbf{from}\ i;\ \mathbf{write}\ %s\ \mathbf{to}\ o" % write for _ in range(reads)]
    pre = r"o = \langle \rangle" + (r" \land \operatorname{len}(i) \ge %d \land i[%d] = v" % (reads, reads - 1) if mutation != "empty" else "")
    last = k + shift
    post = r"\operatorname{len}(o) = %d" % reads
    if mutation != "empty":
        post += r" \land o[%d] = v %s %d" % (reads - 1, "+" if last >= 0 else "-", abs(last))
    formula = r"\forall i, o \in \mathbb{Z}^{*}\ \forall v, x \in \mathbb{Z}\ [%s]\ %s\ [%s]" % (pre, r";\ ".join(lines), post)

    def holds_pre(s):
        return s["o"] == [] and (mutation == "empty" or len(s["i"]) >= reads and s["i"][reads - 1] == s["v"])

    def run(s):
        i, o = list(s["i"]), []
        for _ in range(reads):
            if not i:
                return "an index outside the array"
            o.append(i.pop(0) + k)
        good = len(o) == reads and (mutation == "empty" or o[reads - 1] == s["v"] + last)
        return None if good else "the postcondition fails"

    def inputs():
        for a in SEQ_LISTS:
            for v in range(-2, 3):
                s = {"i": a, "o": [], "v": v, "x": 0}
                if holds_pre(s):
                    yield s

    def readable(found):
        if set(found) != {"i", "o", "v", "x"}:
            return None
        return found if holds_pre(found) else None
    return {"custom": True, "text": formula, "check": seq_check_factory(run, inputs, readable), "mutation": mutation}


# ---------------------------------------------------------------------------
# Gli oggetti e i riferimenti (capitolo C20 di main.c), con HEAP=1: l'oracolo
# esegue con un dizionario di Python per lo heap, dallo heap vuoto, come le
# esecuzioni di Quaerens CS, e sceglie il primo indirizzo libero.
# ---------------------------------------------------------------------------

def heap():
    """Programmi con due riferimenti p, q a oggetti con un campo v:
    allocazioni, alias, scritture e letture dei campi, \\mathbf{free}. La
    postcondizione dice il valore di x calcolato dall'oracolo, a volte
    spostato di uno (post); a volte il programma usa un riferimento senza
    oggetto (dangling)."""
    mutation = rnd.choice(["-", "-", "post", "dangling"])
    commands = [("new", "p", rnd.randint(-2, 3))]
    if mutation == "dangling" or rnd.random() < 0.5:
        commands.append(("new", "q", rnd.randint(-2, 3)) if mutation != "dangling" else rnd.choice([("free", "p"), ("null", "q")]))
    else:
        commands.append(("alias", "q", "p"))
    for _ in range(rnd.randint(1, 3)):
        kind = rnd.choice(["write", "write", "read", "alias"])
        if kind == "write":
            commands.append(("write", rnd.choice("pq"), rnd.choice("pq"), rnd.randint(-2, 2)))
        elif kind == "read":
            commands.append(("read", rnd.choice("pq")))
        else:
            commands.append(("alias", rnd.choice("pq"), rnd.choice("pq")))
    commands.append(("read", rnd.choice("pq")))

    def run_from(s):
        h, alloc, used, s = {}, set(), set(), dict(s)
        for c in commands:
            if c[0] == "new":
                # Il primo indirizzo mai usato, come le esecuzioni di
                # Quaerens CS dal 9 dicembre 2026 (un indirizzo liberato non
                # si riprende finché ce ne sono di nuovi, fino a 11).
                address = 1
                while address in used and address < 12:
                    address += 1
                if address == 12:
                    address = 1
                    while address in alloc:
                        address += 1
                alloc.add(address)
                used.add(address)
                h[address] = c[2]
                s[c[1]] = address
            elif c[0] == "alias":
                s[c[1]] = s[c[2]]
            elif c[0] == "null":
                s[c[1]] = 0
            elif c[0] == "free":
                if s[c[1]] not in alloc:
                    return "a free of a null or dangling reference", s
                alloc.discard(s[c[1]])
            elif c[0] == "write":
                if s[c[1]] not in alloc or s[c[2]] not in alloc:
                    return "a field of a null or dangling reference", s
                h[s[c[1]]] = h[s[c[2]]] + c[3]
            else:
                if s[c[1]] not in alloc:
                    return "a field of a null or dangling reference", s
                s["x"] = h[s[c[1]]]
        return None, s

    why, end = run_from({"p": 0, "q": 0, "x": 0})
    target = end["x"] + (1 if mutation == "post" else 0)
    texts = []
    for c in commands:
        if c[0] == "new":
            texts.append(r"%s := \mathbf{new}\ \langle v = %d \rangle" % (c[1], c[2]) if c[2] >= 0 else r"%s := \mathbf{new}\ \langle v = -%d \rangle" % (c[1], -c[2]))
        elif c[0] == "alias":
            texts.append("%s := %s" % (c[1], c[2]))
        elif c[0] == "null":
            texts.append(r"%s := \mathbf{null}" % c[1])
        elif c[0] == "free":
            texts.append(r"\mathbf{free}\ %s" % c[1])
        elif c[0] == "write":
            texts.append("%s.v := %s.v %s %d" % (c[1], c[2], "+" if c[3] >= 0 else "-", abs(c[3])))
        else:
            texts.append("x := %s.v" % c[1])
    post = "x = %d" % target if target >= 0 else "x = -%d" % -target
    formula = r"\forall p, q \in \mathbf{ref}\ \langle v \colon \mathbb{Z} \rangle\ \forall x \in \mathbb{Z}\ [\mathbf{true}]\ %s\ [%s]" % (r";\ ".join(texts), post)

    def run(s):
        why, end = run_from(s)
        return why or (None if end["x"] == target else "the postcondition fails")

    def inputs():
        for p, q, x in itertools.product(range(-1, 3), range(-1, 3), range(-1, 2)):
            yield {"p": p, "q": q, "x": x}

    def readable(found):
        return found if set(found) == {"p", "q", "x"} else None
    return {"custom": True, "text": formula, "check": seq_check_factory(run, inputs, readable), "mutation": mutation}


# ---------------------------------------------------------------------------
# I metodi sullo heap (capitolo C20 di main.c), con HEAP_METHODS=1. L'oracolo
# esegue con un dizionario per lo heap, come heap(), e alla fine di ogni
# chiamata controlla da sé la postcondizione del metodo e la cornice: ogni
# oggetto allocato alla chiamata è ancora allocato, e quelli che
# \mathbf{modifies} non nomina hanno gli stessi campi.
# ---------------------------------------------------------------------------

def heap_methods():
    """Un metodo M(p) o M(p, q) che cambia il campo v dei suoi oggetti (a
    volte anche di uno che \\mathbf{modifies} non nomina: la cornice rotta),
    con la postcondizione giusta o spostata; la tripla alloca due oggetti, a
    volte uno alias dell'altro, chiama M e dice il valore di un campo,
    giusto o spostato."""
    mutation = rnd.choice(["-", "-", "-", "frame", "contract", "post"])
    two = rnd.random() < 0.5
    step, other = rnd.randint(-2, 3), rnd.randint(-2, 2)
    writes_q = two and (mutation == "frame" or rnd.random() < 0.4)
    modifies = ["p"] + (["q"] if writes_q and mutation != "frame" else [])
    claimed = step + (1 if mutation == "contract" else 0)
    alias = rnd.random() < 0.3
    a0, b0 = rnd.randint(-2, 3), rnd.randint(-2, 3)
    watched = rnd.choice(["p", "q"])

    def call(h, alloc, p, q):
        """Il corpo da (p, q); ritorna l'errore o None."""
        before = {k: h[k] for k in alloc}
        allocated = set(alloc)
        if p not in alloc or (two and q not in alloc):
            return "the precondition of M fails at a call"
        h[p] = h[p] + step
        if writes_q:
            h[q] = h[q] + other
        # La postcondizione: con q = p e due scritture non dice nulla.
        if not (writes_q and q == p) and h[p] != before[p] + claimed:
            return "the postcondition of M fails at its return"
        named = {p} | ({q} if "q" in modifies else set())
        for k in allocated:
            if k not in alloc or (k not in named and h[k] != before[k]):
                return "the postcondition of M fails at its return"
        return None

    def run_from(s):
        h, alloc, s = {}, set(), dict(s)
        for name, value in (("p", a0), ("q", b0)):
            if name == "q" and alias:
                s["q"] = s["p"]
                continue
            address = 1
            while address in alloc:
                address += 1
            alloc.add(address)
            h[address] = value
            s[name] = address
        why = call(h, alloc, s["p"], s["q"])
        return why, h[s[watched]] if not why else None

    why, value = run_from({"p": 0, "q": 0})
    target = (value if value is not None else 0) + (1 if mutation == "post" else 0)
    params = "p, q" if two else "p"
    ensures = r"p.v = \operatorname{old}(p.v) %s %d" % ("+" if claimed >= 0 else "-", abs(claimed))
    if writes_q:
        ensures = r"p \ne q \implies %s" % ensures
    body = "p.v := p.v %s %d" % ("+" if step >= 0 else "-", abs(step))
    if writes_q:
        body += r";\ q.v := q.v %s %d" % ("+" if other >= 0 else "-", abs(other))
    requires = r"\operatorname{alloc}(p) = 1" + (r" \land \operatorname{alloc}(q) = 1" if two else "")
    method = r"\mathbf{method}\ \operatorname{M}(%s)\ \mathbf{requires}\ %s\ \mathbf{modifies}\ %s\ \mathbf{ensures}\ %s\ \mathbf{do}\ %s\ \mathbf{od}" % (
        params, requires, ", ".join(modifies), ensures, body)
    def new(name, value):
        return r"%s := \mathbf{new}\ \langle v = %s \rangle" % (name, str(value) if value >= 0 else "-%d" % -value)
    program = [new("p", a0), "q := p" if alias else new("q", b0), r"\operatorname{M}(%s)" % params]
    post = "%s.v = %s" % (watched, str(target) if target >= 0 else "-%d" % -target)
    formula = r"\forall p, q \in \mathbf{ref}\ \langle v \colon \mathbb{Z} \rangle\ %s;\ [\mathbf{true}]\ %s\ [%s]" % (method, r";\ ".join(program), post)

    def run(s):
        why, value = run_from(s)
        return why or (None if value == target else "the postcondition fails")

    def inputs():
        for p, q in itertools.product(range(-1, 3), range(-1, 3)):
            yield {"p": p, "q": q}

    def readable(found):
        return found if set(found) == {"p", "q"} else None
    return {"custom": True, "text": formula, "check": seq_check_factory(run, inputs, readable), "mutation": mutation + ("+alias" if alias else "")}


# ---------------------------------------------------------------------------
# Le catene di chiamate sullo heap, con MANY_MAPS=1: le condizioni di
# verifica di un corpo che chiama più volte un metodo sullo heap nominano
# molte mappe (l'allocazione e i campi prima e dopo ogni chiamata), oltre le
# quattro che Quaerens Math prendeva fino al 10 dicembre 2026. L'oracolo
# esegue con dizionari, come heap_methods(), e alla fine di ogni chiamata
# controlla da sé la postcondizione e la cornice del metodo chiamato.
# ---------------------------------------------------------------------------

def heap_chains():
    """Un metodo M(p) che somma step al campo v (e lascia w), e un metodo
    N(p, q) che chiama M due, tre o quattro volte su p o su q; la tripla
    alloca p e q (a volte q alias di p), chiama N e dice il valore di un
    campo. Gli errori: il contratto di M o di N spostato (inner, outer), la
    postcondizione della tripla spostata (post), N che chiama M(q) senza
    nominare q in \\mathbf{modifies} (frame)."""
    mutation = rnd.choice(["-", "-", "-", "inner", "outer", "post", "frame"])
    fields = rnd.random() < 0.4
    k = rnd.randint(2, 4)
    step = rnd.randint(-2, 3)
    on_q = [mutation == "frame" or rnd.random() < 0.3 for _ in range(k)]
    if mutation == "frame" and not any(on_q):
        on_q[0] = True
    alias = mutation != "frame" and rnd.random() < 0.25
    uses_q = any(on_q)
    modifies_n = ["p"] + (["q"] if uses_q and mutation != "frame" else [])
    claim_m = step + (1 if mutation == "inner" else 0)
    claim_n = step * on_q.count(False) + (1 if mutation == "outer" else 0)
    a0, b0, w0 = rnd.randint(-2, 3), rnd.randint(-2, 3), rnd.randint(-2, 3)
    watched = rnd.choice(["p", "q"])

    def frame_ok(before, allocated, alloc, h, named):
        for key in allocated:
            if key not in alloc or (key not in named and h[key] != before[key]):
                return False
        return True

    def call_m(h, alloc, p):
        if p not in alloc:
            return "the precondition of M fails at a call"
        before = {key: dict(h[key]) for key in alloc}
        allocated = set(alloc)
        h[p]["v"] += step
        if h[p]["v"] != before[p]["v"] + claim_m or (fields and h[p]["w"] != before[p]["w"]):
            return "the postcondition of M fails at its return"
        return None if frame_ok(before, allocated, alloc, h, {p}) else "the postcondition of M fails at its return"

    def call_n(h, alloc, p, q):
        if p not in alloc or (uses_q and q not in alloc):
            return "the precondition of N fails at a call"
        before = {key: dict(h[key]) for key in alloc}
        allocated = set(alloc)
        for target in on_q:
            why = call_m(h, alloc, q if target else p)
            if why:
                return why
        # La postcondizione di N parla di p solo dove q non è p.
        if (not uses_q or q != p) and h[p]["v"] != before[p]["v"] + claim_n:
            return "the postcondition of N fails at its return"
        named = {p} | ({q} if "q" in modifies_n else set())
        return None if frame_ok(before, allocated, alloc, h, named) else "the postcondition of N fails at its return"

    def run_from(s):
        h, alloc, s = {}, set(), dict(s)
        for name, value in (("p", a0), ("q", b0)):
            if name == "q" and alias:
                s["q"] = s["p"]
                continue
            address = 1
            while address in alloc:
                address += 1
            alloc.add(address)
            h[address] = {"v": value, "w": w0}
            s[name] = address
        why = call_n(h, alloc, s["p"], s["q"])
        return why, h[s[watched]]["v"] if not why else None

    why, value = run_from({"p": 0, "q": 0})
    target = (value if value is not None else 0) + (1 if mutation == "post" else 0)
    num = lambda x: str(x) if x >= 0 else "-%d" % -x
    sign = lambda x: "+ %d" % x if x >= 0 else "- %d" % -x
    ref = r"\langle v \colon \mathbb{Z}, w \colon \mathbb{Z} \rangle" if fields else r"\langle v \colon \mathbb{Z} \rangle"
    ensures_m = r"p.v = \operatorname{old}(p.v) %s" % sign(claim_m) + (r" \land p.w = \operatorname{old}(p.w)" if fields else "")
    method_m = (r"\mathbf{method}\ \operatorname{M}(p)\ \mathbf{requires}\ \operatorname{alloc}(p) = 1\ \mathbf{modifies}\ p\ \mathbf{ensures}\ %s\ "
                r"\mathbf{do}\ p.v := p.v %s\ \mathbf{od}") % (ensures_m, sign(step))
    ensures_n = r"p.v = \operatorname{old}(p.v) %s" % sign(claim_n)
    if uses_q:
        ensures_n = r"p \ne q \implies " + ensures_n
    requires_n = r"\operatorname{alloc}(p) = 1" + (r" \land \operatorname{alloc}(q) = 1" if uses_q else "")
    params_n = "p, q" if uses_q else "p"
    body_n = r";\ ".join(r"\operatorname{M}(%s)" % ("q" if t else "p") for t in on_q)
    method_n = r"\mathbf{method}\ \operatorname{N}(%s)\ \mathbf{requires}\ %s\ \mathbf{modifies}\ %s\ \mathbf{ensures}\ %s\ \mathbf{do}\ %s\ \mathbf{od}" % (
        params_n, requires_n, ", ".join(modifies_n), ensures_n, body_n)
    def new(name, value):
        return r"%s := \mathbf{new}\ \langle v = %s%s \rangle" % (name, num(value), ", w = %s" % num(w0) if fields else "")
    program = [new("p", a0), "q := p" if alias else new("q", b0), r"\operatorname{N}(%s)" % params_n]
    post = "%s.v = %s" % (watched, num(target))
    formula = r"\forall p, q \in \mathbf{ref}\ %s\ %s;\ %s;\ [\mathbf{true}]\ %s\ [%s]" % (ref, method_m, method_n, r";\ ".join(program), post)

    def run(s):
        why, value = run_from(s)
        return why or (None if value == target else "the postcondition fails")

    def inputs():
        for p, q in itertools.product(range(-1, 3), range(-1, 3)):
            yield {"p": p, "q": q}

    def readable(found):
        return found if set(found) == {"p", "q"} else None
    return {"custom": True, "text": formula, "check": seq_check_factory(run, inputs, readable),
            "mutation": "%s.k%d%s%s" % (mutation, k, "+alias" if alias else "", "+w" if fields else "")}


# ---------------------------------------------------------------------------
# Le postcondizioni più forti dopo un assegnamento intero e dopo \mathbf{new}
# (cs_sp_rule() di main.c, dal 10 dicembre 2026), con SP_WHOLE=1. L'oracolo
# ha un suo lettore della risposta (congiunzioni, disgiunzioni, negazioni e
# confronti di somme e prodotti di numeri, lettere, \operatorname{len}(t),
# t[E], \operatorname{alloc}(E) ed E.v) e una sua esecuzione: un array è una
# lista di Python, lo heap un dizionario, e l'indirizzo nuovo si prova in
# più modi (il primo libero e uno lontano), perché sp vale per ogni scelta.
# Uno stato finale raggiunto in cui la risposta è falsa è un BUG; uno stato
# vicino (un elemento o un campo spostato di uno, una lunghezza diversa, p
# uguale a q) in cui la risposta vale senza essere raggiunto è SUSPECT.
# ---------------------------------------------------------------------------

class SpReader:
    """Il lettore delle risposte di sp_whole(): ritorna alberi di tuple."""

    def __init__(self, text):
        self.t, self.p = text, 0

    def accept(self, word):
        while self.p < len(self.t) and self.t[self.p] == " ":
            self.p += 1
        if self.t.startswith(word, self.p):
            self.p += len(word)
            return True
        return False

    def cond(self):
        c = self.conj()
        while self.accept("\\lor"):
            c = ("or", c, self.conj())
        return c

    def conj(self):
        c = self.unit()
        while self.accept("\\land"):
            c = ("and", c, self.unit())
        return c

    def unit(self):
        if self.accept("\\lnot"):
            return ("not", self.unit())
        start = self.p
        if self.accept("("):
            try:
                c = self.cond()
                if self.accept(")"):
                    return c
            except ValueError:
                pass
            self.p = start
        left = self.sum()
        chain = []
        while True:
            for word, rel in (("\\le", "le"), ("\\ge", "ge"), ("\\ne", "ne"), ("<", "lt"), (">", "gt"), ("=", "eq")):
                if self.accept(word):
                    chain.append((rel, self.sum()))
                    break
            else:
                break
        if not chain:
            raise ValueError("no relation at %r" % self.t[self.p:self.p + 20])
        c, prev = None, left
        for rel, right in chain:
            one = ("cmp", rel, prev, right)
            c = one if c is None else ("and", c, one)
            prev = right
        return c

    def sum(self):
        neg = self.accept("-")
        e = self.prod()
        if neg:
            e = ("neg", e)
        while True:
            if self.accept("+"):
                e = ("add", e, self.prod())
            elif self.accept("-"):
                e = ("sub", e, self.prod())
            else:
                return e

    def prod(self):
        e = self.atom()
        while True:
            while self.p < len(self.t) and self.t[self.p] == " ":
                self.p += 1
            if self.p < len(self.t) and (self.t[self.p].isalpha() or self.t[self.p] == "(" or self.t.startswith("\\operatorname", self.p)):
                e = ("mul", e, self.atom())
            else:
                return e

    def atom(self):
        if self.accept("\\operatorname{len}("):
            name = self.letter()
            self.accept(")")
            return ("len", name)
        if self.accept("\\operatorname{alloc}("):
            e = self.sum()
            self.accept(")")
            return self.field(("alloc", e))
        if self.accept("("):
            e = self.sum()
            self.accept(")")
            return self.field(e)
        while self.p < len(self.t) and self.t[self.p] == " ":
            self.p += 1
        m = re.match(r"\d+", self.t[self.p:])
        if m:
            self.p += len(m.group(0))
            return ("num", int(m.group(0)))
        name = self.letter()
        if self.accept("["):
            e = self.sum()
            self.accept("]")
            return ("at", name, e)
        return self.field(("var", name))

    def field(self, e):
        while self.t.startswith(".v", self.p):
            self.p += 2
            e = ("field", e)
        return e

    def letter(self):
        while self.p < len(self.t) and self.t[self.p] == " ":
            self.p += 1
        if self.p >= len(self.t) or not self.t[self.p].isalpha():
            raise ValueError("a letter expected at %r" % self.t[self.p:self.p + 20])
        self.p += 1
        return self.t[self.p - 1]


def sp_value(e, s):
    """Il valore dell'espressione e nello stato s (lettere, array, heap)."""
    kind = e[0]
    if kind == "num":
        return e[1]
    if kind == "var":
        return s[e[1]]
    if kind == "len":
        return len(s[e[1]])
    if kind == "at":
        k, arr = sp_value(e[2], s), s[e[1]]
        if not 0 <= k < len(arr):
            raise NoValue()
        return arr[k]
    if kind == "alloc":
        return 1 if sp_value(e[1], s) in s["heap"] else 0
    if kind == "field":
        at = sp_value(e[1], s)
        if at not in s["heap"]:
            raise NoValue()
        return s["heap"][at]
    if kind == "neg":
        return -sp_value(e[1], s)
    a, b = sp_value(e[1], s), sp_value(e[2], s)
    return a + b if kind == "add" else a - b if kind == "sub" else a * b


def sp_holds(c, s):
    kind = c[0]
    if kind == "and":
        return sp_holds(c[1], s) and sp_holds(c[2], s)
    if kind == "or":
        return sp_holds(c[1], s) or sp_holds(c[2], s)
    if kind == "not":
        return not sp_holds(c[1], s)
    a, b = sp_value(c[2], s), sp_value(c[3], s)
    return {"eq": a == b, "ne": a != b, "lt": a < b, "le": a <= b, "gt": a > b, "ge": a >= b}[c[1]]


def compare_sequence_image(result, label, rows):
    """Confronta la risposta certificata con (stato, raggiungibile) dell'oracolo."""
    match = re.match(r"SOLVED: \$(.*)\$ \((\d+) conditions? of equivalence, (\d+) with a checked certificate\)", result)
    if not match:
        return f"SUSPECT: {label} request has no certified answer"
    empty = match[1] == r"\mathbf{false}"
    if match[2] != match[3] or (int(match[2]) == 0 and not empty):
        return f"BUG: {label} answer has unchecked conditions"
    try:
        reader = SpReader(match[1])
        answer = None if empty else reader.cond()
        if answer is not None and reader.p != len(reader.t):
            return f"BUG: trailing text after a {label} answer"
    except ValueError:
        return f"SUSPECT: could not read the {label} answer"
    for state, reachable in rows:
        try:
            holds = answer is not None and sp_holds(answer, state)
        except NoValue:
            holds = False
        if holds != reachable:
            return f"BUG: {label} answer disagrees with the finite image at {state}"
    return None


def old_array_length():
    """Immagine finita di tutte le lunghezze intere ammesse prima della scrittura."""
    lo = rnd.randint(0, 5)
    hi = rnd.randint(lo, lo + 6)
    shift = rnd.randint(-4, 4)
    adjust = f" + {shift}" if shift >= 0 else f" - {-shift}"
    length = r"\operatorname{len}(t)"
    cell = length + adjust
    source = (rf"\forall t \in \mathbb{{Z}}^{{*}}\ \{{{lo} \le {length} \land {length} \le {hi}\}}\ "
              rf"t := \langle {cell}, {length} \rangle\ \{{?\}}")
    image = {(h + shift, h) for h in range(lo, hi + 1)}

    def compare(result):
        candidates = [(), (2,), (1, 2, 3)]
        candidates.extend((a, b) for a in range(lo + shift - 2, hi + shift + 3) for b in range(lo - 2, hi + 3))
        return compare_sequence_image(result, "preceding-length",
                                      (({"t": cells}, cells in image) for cells in candidates))

    return {"custom": True, "text": source, "check": compare, "mutation": "finite old lengths"}


def old_array_cells():
    """Confronta l'immagine di assegnamenti interi che leggono celle vecchie."""
    low = rnd.randint(0, 3)
    high = rnd.randint(low, 3)
    length = r"\operatorname{len}(t)"
    terms = []
    for _ in range(2):
        index = rnd.randrange(3)
        sign = rnd.choice((-1, 1))
        offset = rnd.randint(-3, 3)
        guard = None if rnd.randrange(2) else (rnd.randrange(4), rnd.randint(-3, 3))
        terms.append((index, sign, offset, guard))

    def expression(term):
        index, sign, offset, guard = term
        value = ("-" if sign < 0 else "") + f"t[{index}]"
        if offset:
            value += f" + {offset}" if offset > 0 else f" - {-offset}"
        if guard:
            bound, fallback = guard
            value = rf"\mathbf{{if}}\ {length} < {bound}\ \mathbf{{then}}\ {fallback}\ \mathbf{{else}}\ {value}\ \mathbf{{fi}}"
        return value

    def execute(term, cells):
        index, sign, offset, guard = term
        if guard and len(cells) < guard[0]:
            return guard[1]
        if index >= len(cells):
            raise NoValue()
        return sign * cells[index] + offset

    source = (rf"\forall t \in \mathbb{{Z}}^{{*}}\ \{{{low} \le {length} \le {high}\}}\ "
              rf"t := \langle {expression(terms[0])}, {expression(terms[1])} \rangle\ \{{?\}}")

    # Per uscite in [-3,3], una cella letta ha valore al più 6 in
    # modulo. Ogni cella non letta può valere zero: questo rettangolo
    # dell'immagine si calcola per enumerazione completa degli ingressi.
    image = set()
    for size in range(low, high + 1):
        for cells in itertools.product(range(-6, 7), repeat=size):
            try:
                image.add(tuple(execute(term, cells) for term in terms))
            except NoValue:
                continue

    def compare(result):
        candidates = [(), (2,), (1, 2, 3)]
        candidates.extend(itertools.product(range(-3, 4), repeat=2))
        return compare_sequence_image(result, "preceding-cell",
                                      (({"t": cells}, cells in image) for cells in candidates))

    return {"custom": True, "text": source, "check": compare, "mutation": "finite old cells"}



def affine_old_array_cells():
    """Enumera fibre dell'immagine per indici affini liberi di coincidere."""
    lo = rnd.randint(0, 3)
    hi = rnd.randint(lo, 3)
    length = r"\operatorname{len}(t)"
    terms = []
    for k in range(2):
        variable = "i" if k == 0 else rnd.choice(("i", "j"))
        coefficient = rnd.choice((-2, -1, 1, 2)) if k == 0 else rnd.choice((-2, -1, 0, 1, 2))
        shift = rnd.randint(-2, 2)
        offset = rnd.randint(-3, 3)
        limit = None if rnd.randrange(2) else (rnd.randrange(4), rnd.randint(-3, 3))
        terms.append((variable, coefficient, shift, offset, limit))

    def expression(term):
        variable, coefficient, shift, offset, limit = term
        index = str(shift)
        if coefficient:
            index = f"{coefficient}{variable}"
            if shift:
                index += f" + {shift}" if shift > 0 else f" - {-shift}"
        value = f"t[{index}]"
        if offset:
            value += f" + {offset}" if offset > 0 else f" - {-offset}"
        if limit:
            required, fallback = limit
            value = rf"\mathbf{{if}}\ {length} < {required}\ \mathbf{{then}}\ {fallback}\ \mathbf{{else}}\ {value}\ \mathbf{{fi}}"
        return value

    def execute(term, indices, cells):
        variable, coefficient, shift, offset, limit = term
        if limit and len(cells) < limit[0]:
            return limit[1]
        index = coefficient * indices[variable] + shift
        if not 0 <= index < len(cells):
            raise NoValue()
        return cells[index] + offset

    source = (rf"\forall t \in \mathbb{{Z}}^{{*}}\ \forall i,j \in \mathbb{{Z}}\ \{{{lo} \le {length} \le {hi}\}}\ "
              rf"t:=\langle {expression(terms[0])}, {expression(terms[1])} \rangle\ \{{?\}}")

    def rows():
        # Per uscite in [-3,3] bastano celle vecchie in [-6,6]:
        # ogni letto entra con coefficiente 1 e un'aggiunta in [-3,3].
        previous = [cells for size in range(lo, hi + 1) for cells in itertools.product(range(-6, 7), repeat=size)]
        candidates = [(), (2,), (1, 2, 3), *itertools.product(range(-3, 4), repeat=2)]
        for i, j in itertools.product(range(-2, 3), repeat=2):
            indices = {"i": i, "j": j}
            image = set()
            for cells in previous:
                try:
                    image.add(tuple(execute(term, indices, cells) for term in terms))
                except NoValue:
                    continue
            for cells in candidates:
                yield {"t": cells, **indices}, cells in image

    def compare(result):
        return compare_sequence_image(result, "affine preceding-cell", rows())

    return {"custom": True, "text": source, "check": compare, "mutation": "affine old cells"}


def multiset_sum():
    """Confronta somme annidate assegnando a ciascun array una sola etichetta distinta."""
    left = [rnd.choice("abc") for _ in range(rnd.randint(2, 6))]
    right = list(left)
    rnd.shuffle(right)
    if rnd.randrange(2):
        i = rnd.randrange(len(right))
        right[i] = rnd.choice("abc".replace(right[i], ""))

    def expression(terms):
        if len(terms) == 1:
            return rf"\operatorname{{mset}}({terms[0]})"
        cut = rnd.randrange(1, len(terms))
        return "(" + expression(terms[:cut]) + "+" + expression(terms[cut:]) + ")"

    # L'uguaglianza universale vale se le liste delle etichette sono
    # permutazioni; altrimenti gli array con le tre etichette la smentiscono.
    holds = sorted(left) == sorted(right)
    source = rf"\forall a,b,c\in\mathbb{{Z}}^{{*}}\ [\mathbf{{true}}]\ \mathbf{{skip}}\ [{expression(left)}={expression(right)}]"

    def compare(result):
        if holds and not result.startswith("PROVED"):
            return ("BUG" if result.startswith("FALSE") else "SUSPECT") + ": a true multiset sum was not proved"
        if not holds and not result.startswith("FALSE"):
            return ("BUG" if result.startswith("PROVED") else "SUSPECT") + ": a changed multiset sum was not refuted"
        return None

    return {"custom": True, "text": source, "check": compare, "mutation": "multiset sum"}


def multiset_ranges():
    """Confronta intervalli con un oracolo che enumera le posizioni etichettate."""
    array = rnd.choice("ab")
    other = "ab".replace(array, "")
    opposite = rnd.randrange(2)
    start = rnd.choice(["0", "l"])
    last = rnd.choice(["p+1", "1+p"])
    end = last if rnd.randrange(2) else "p"
    extra = rnd.choice([(array, "p", last), (array, "p", "p"), (other, "p", last)])

    def values(name, low, high, l, p):
        bounds = {"0": 0, "l": l, "p": p, "p+1": p + 1, "1+p": p + 1}
        return [(name, k) for k in range(bounds[low], bounds[high])]

    # Un'etichetta diversa per ogni coppia (array, posizione) distingue
    # tutte le molteplicità. Bastano un prefisso vuoto e uno non vuoto:
    # i tratti comuni si cancellano e resta al più la posizione p.
    holds = all(sorted(values(array, start, end, l, p)) ==
                sorted(values(array, start, "p", l, p) + values(*extra, l, p))
                for l, p in ((0, 0), (0, 1), (1, 1)))

    def bag(name, low, high):
        return rf"\operatorname{{mset}}({name},{low},{high})"

    left = bag(array, start, end)
    right = bag(array, start, "p") + "+" + bag(*extra)
    if opposite:
        left, right = right, left
    pre = r"0\le l\le p\land p<\operatorname{len}(a)\land p<\operatorname{len}(b)"
    source = rf"\forall a,b\in\mathbb{{Z}}^{{*}}\ \forall l,p\in\mathbb{{Z}}\ [{pre}]\ \mathbf{{skip}}\ [{left}={right}]"

    def compare(result):
        if holds and not result.startswith("PROVED"):
            return ("BUG" if result.startswith("FALSE") else "SUSPECT") + ": a true range identity was not proved"
        if not holds and not result.startswith("FALSE"):
            return ("BUG" if result.startswith("PROVED") else "SUSPECT") + ": a changed range was not refuted"
        return None

    return {"custom": True, "text": source, "check": compare, "mutation": "array range"}


def fresh_array_result():
    """Confronta lunghezze, scritture e identità con due oggetti Python distinti."""
    n = rnd.randrange(1, 4)
    old, new = rnd.sample(range(-6, 7), 2)
    before = [old]
    after = [None] * n
    after[0] = new
    target = rnd.choice(["r", "s"])
    claims = [(rf"\operatorname{{len}}({target})={n}", len(after) == n),
              (rf"\operatorname{{len}}({target})={n + 1}", len(after) == n + 1),
              (rf"{target}[0]={old}", after[0] == old), (rf"{target}[0]={new}", after[0] == new),
              (rf"{target}=b", after is before), (rf"{target}\ne b", after is not before),
              (rf"b[0]={new}", before[0] == new), (rf"b[0]={old}", before[0] == old)]
    claim, holds = rnd.choice(claims)
    source = (r"\forall a,b,c,r,s\in\mathbf{ref}\ \mathbb{Z}^{*}\ \forall x\in\mathbb{Z}\ "
              r"\mathbf{method}\ \operatorname{Make}(a,x)\ \mathbf{returns}\ (c)\ "
              r"\mathbf{requires}\ 0\le x\ \mathbf{ensures}\ \operatorname{len}(c)=x\ "
              r"\mathbf{do}\ c:=\mathbf{new}\ \mathbb{Z}[x]\ \mathbf{od};\ "
              rf"[\operatorname{{len}}(s)>0\land b=s\land s[0]={old}]\ "
              rf"{target}:=\operatorname{{Make}}(s,{n});\ {target}[0]:={new}\ [{claim}]")

    def compare(result):
        if holds and not result.startswith("PROVED"):
            return ("BUG" if result.startswith("FALSE") else "SUSPECT") + ": a true array result did not close"
        if not holds and result.startswith("PROVED"):
            return "BUG: an array result disagrees with the separate caller object"
        return None

    return {"custom": True, "text": source, "check": compare, "mutation": "fresh array result"}


def dynamic_heap_frame():
    """Valuta i permessi sullo heap iniziale e confronta i campi al ritorno."""
    permission = rnd.choice(["z=p", "z=p.n", "z=q", r"z=p\lor z=p.n", r"z=p\lor z=q", r"z=p.n\lor z=q"])
    switch = bool(rnd.randrange(2))
    target = rnd.choice(["p", "q", "p.n"])
    delta = rnd.choice([-2, -1, 1, 2])
    entry = {"p": [0, "s"], "q": [5, "s"], "s": [-1, "s"]}
    after = {key: value.copy() for key, value in entry.items()}
    if switch:
        after["p"][1] = "q"
    address = after["p"][1] if target == "p.n" else target
    after[address][0] += delta
    names = [name.split("=")[1] for name in permission.split(r"\lor ")]
    allowed = {entry["p"][1] if name == "p.n" else name for name in names}
    holds = all(entry[key] == after[key] for key in entry if key not in allowed)
    refs = r"\forall p,q,s\in\mathbf{ref}\ \langle v\colon\mathbb{Z},n\colon\mathbf{ref}\rangle\ "
    requires = (r"\operatorname{alloc}(p)=1\land \operatorname{alloc}(q)=1\land \operatorname{alloc}(p.n)=1"
                r"\land p\ne q\land p\ne p.n\land q\ne p.n")
    frame = r"\mathbf{modifies}\ \{z\in\mathbb{Z}\mid " + permission + r"\}\ "
    body = (r"p.n:=q;\ " if switch else "") + rf"{target}.v:={target}.v+({delta})"
    source = (refs + r"\mathbf{method}\ \operatorname{Touch}(p,q)\ \mathbf{requires}\ " + requires + r"\ " + frame +
              r"\mathbf{do}\ " + body + r"\ \mathbf{od};\ [\mathbf{true}]\ s:=\mathbf{new}\ \langle v=-1,n=\mathbf{null}\rangle;\ "
              r"q:=\mathbf{new}\ \langle v=5,n=s\rangle;\ p:=\mathbf{new}\ \langle v=0,n=s\rangle;\ "
              r"\operatorname{Touch}(p,q)\ [\mathbf{true}]")

    def compare(result):
        if holds and not result.startswith("PROVED"):
            return ("BUG" if result.startswith("FALSE") else "SUSPECT") + ": a write within the entry frame did not close"
        if not holds and not result.startswith("FALSE"):
            return ("BUG" if result.startswith("PROVED") else "SUSPECT") + ": a changed object outside the entry frame was missed"
        return None

    return {"custom": True, "text": source, "check": compare, "mutation": "entry frame"}


def finite_integer_sets():
    """Genera e valuta gli insiemi come insiemi di Python, compresi elementi negativi."""
    a = [rnd.randint(-2, 2) for _ in range(rnd.randint(0, 5))]
    b = [rnd.randint(-2, 2) for _ in range(rnd.randint(0, 5))]
    x = rnd.randint(-4, 6)
    def atom():
        members = [rnd.randint(-3, 5) for _ in range(rnd.randrange(5))]
        choices = [(r"\{" + ",".join(map(str, members)) + r"\}", set(members)), (r"\emptyset", set())]
        for name, array in [("a", a), ("b", b)]:
            choices.append((r"\operatorname{support}(" + name + ")", {i for i, v in enumerate(array) if v}))
        return rnd.choice(choices)
    def expression(depth):
        if not depth or not rnd.randrange(3):
            return atom()
        left, ls = expression(depth - 1)
        right, rs = expression(depth - 1)
        op, result = rnd.choice([(r"\cup ", ls | rs), (r"\cap ", ls & rs), (r"\setminus ", ls - rs)])
        return "(" + left + op + right + ")", result
    text, values = expression(3)
    positive = rnd.choice([True, False])
    holds = (x in values) == positive
    def literal(xs):
        return r"\langle " + ",".join(map(str, xs)) + r"\rangle"
    source = (r"\forall a,b\in\mathbb{Z}^{*}\ \forall x\in\mathbb{Z}\ [\mathbf{true}]\ a:=" + literal(a) +
              r";\ b:=" + literal(b) + r";\ x:=" + str(x) + r"\ [x" + (r"\in " if positive else r"\notin ") + text + "]")
    def compare(result):
        if holds and not result.startswith("PROVED"):
            return ("BUG" if result.startswith("FALSE") else "SUSPECT") + ": a finite-set membership differs from the native set oracle"
        if not holds and not result.startswith("FALSE"):
            return ("BUG" if result.startswith("PROVED") else "SUSPECT") + ": a false finite-set membership escaped execution"
        return None
    return {"custom": True, "text": source, "check": compare, "mutation": "finite integer sets"}


def resizable_sequences():
    """Confronta lunghezze e dati dopo il ritorno con l'aggiornamento di una lista indipendente."""
    items = [rnd.randint(-3, 3) for _ in range(rnd.randrange(5))]
    extra = rnd.randint(-4, 4)
    error = rnd.choice([0, 0, 1, -1])
    old = r"\operatorname{old}(\operatorname{len}(a))"
    size = r"\operatorname{len}(a)"
    mode = rnd.choice(["append", "clear", "remember"])
    if mode == "append":
        result = items + [extra]
        body = r"a:=a\frown \langle v\rangle"
        post = size + "=" + old + "+1" + r"\land a[" + old + "]=v"
    elif mode == "clear":
        result = []
        body = r"a:=\langle\rangle"
        post = size + "=0"
    else:
        result = [len(items)]
        body = r"a:=\langle\rangle;\ a:=\langle " + old + r"\rangle"
        post = size + "=1" + r"\land a[0]=" + old
    pre = r"\forall a,b\in\mathbb{Z}^{*}\ \forall v\in\mathbb{Z}\ "
    m = (r"\mathbf{method}\ \operatorname{Resize}(a,v)\ \mathbf{modifies}\ a," + size + r"\ \mathbf{ensures}\ " + post +
         r"\ \mathbf{do}\ " + body + r"\ \mathbf{od}")
    observation = r"\operatorname{len}(b)=" + str(len(result) + error)
    if result:
        observation += r"\land b[" + str(len(result) - 1) + "]=" + str(result[-1])
    source = (pre + m + r";\ [\mathbf{true}]\ b:=\langle " + ",".join(map(str, items)) + r"\rangle;\ " +
              r"\operatorname{Resize}(b," + str(extra) + r")\ [" + observation + "]")
    def compare(result):
        holds = not error
        if holds and not result.startswith("PROVED"):
            return ("BUG" if result.startswith("FALSE") else "SUSPECT") + ": a resizing method lost a value on return"
        if not holds and not result.startswith("FALSE"):
            return ("BUG" if result.startswith("PROVED") else "SUSPECT") + ": an incorrect updated length escaped execution"
        return None
    return {"custom": True, "text": source, "check": compare, "mutation": "resizable sequences"}


def forward_method_effects():
    """Confronta l'effetto sul chiamante con un'esecuzione di una catena disposta in ordine arbitrario."""
    depth = rnd.randint(1, 3)
    names = ["First", "Second", "Third", "Last"][:depth + 1]
    delta = rnd.randint(-3, 3)
    bad = rnd.choice([0, 0, -1, 1])
    start = rnd.randint(-6, 6)
    middle = [rnd.randint(-2, 2) for _ in range(depth)]
    value = start + delta
    for extra in reversed(middle):
        value += extra
    methods = []
    for k, name in enumerate(names):
        if k == depth:
            body, effect = "a[0]:=a[0]+(" + str(delta) + ")", delta
        else:
            body = r"\operatorname{" + names[k + 1] + r"}(a);\ a[0]:=a[0]+(" + str(middle[k]) + ")"
            effect = delta + sum(middle[k:])
        claimed = effect + (bad if k == 0 else 0)
        methods.append(r"\mathbf{method}\ \operatorname{" + name + r"}(a)\ \mathbf{requires}\ \operatorname{len}(a)>0\ "
                       r"\mathbf{modifies}\ a\ \mathbf{ensures}\ a[0]=\operatorname{old}(a[0])+(" + str(claimed) +
                       r")\ \mathbf{do}\ " + body + r"\ \mathbf{od}")
    rnd.shuffle(methods)
    source = (r"\forall a\in\mathbb{Z}^{*}\ " + r";\ ".join(methods) + r";\ [\mathbf{true}]\ a:=\langle " +
              str(start) + r"\rangle;\ \operatorname{" + names[0] + r"}(a)\ [a[0]=" + str(value) + "]")
    def compare(result):
        holds = not bad
        if holds and not result.startswith("PROVED"):
            return ("BUG" if result.startswith("FALSE") else "SUSPECT") + ": a call lost a write when declarations were shuffled"
        if not holds and not result.startswith("FALSE"):
            return ("BUG" if result.startswith("PROVED") else "SUSPECT") + ": an incorrect transmitted effect was not refuted"
        return None
    return {"custom": True, "text": source, "check": compare, "mutation": "forward method effects"}


def nested_heap_snapshots():
    """Confronta ogni old di una chiamata annidata con uno stato conservato a parte."""
    delta = rnd.choice([-3, -2, -1, 1, 2, 3])
    calls, after = rnd.randint(1, 3), rnd.choice([-2, 0, 3])
    outer_change = rnd.choice([0, 0, 1, -1])
    start = rnd.randint(-8, 8)
    value = start
    for _ in range(calls):
        entry = value
        value = entry + delta
    value += after
    promised = calls * delta + after + outer_change
    holds = value == start + promised
    def method(name, body, offset):
        return (r"\mathbf{method}\ \operatorname{" + name + r"}(p)\ \mathbf{requires}\ \operatorname{alloc}(p)=1\ "
                r"\mathbf{modifies}\ p\ \mathbf{ensures}\ p.v=\operatorname{old}(p.v)+(" + str(offset) + r")\ "
                r"\mathbf{do}\ " + body + r"\ \mathbf{od}")

    inner = method("Update", "p.v:=p.v+(" + str(delta) + ")", delta)
    body = r";\ ".join([r"\operatorname{Update}(p)"] * calls + ["p.v:=p.v+(" + str(after) + ")"])
    outer = method("Repeat", body, promised)
    source = (r"\forall p\in\mathbf{ref}\ \langle v\colon\mathbb{Z}\rangle\ " + inner + r";\ " + outer +
              r";\ [\mathbf{true}]\ p:=\mathbf{new}\ \langle v=" + str(start) + r"\rangle;\ "
              r"\operatorname{Repeat}(p)\ [p.v=" + str(value) + "]")

    def compare(result):
        if holds and not result.startswith("PROVED"):
            return ("BUG" if result.startswith("FALSE") else "SUSPECT") + ": a nested old-value contract did not close"
        if not holds and not result.startswith("FALSE"):
            return ("BUG" if result.startswith("PROVED") else "SUSPECT") + ": a changed entry snapshot did not produce the failing call"
        return None

    return {"custom": True, "text": source, "check": compare, "mutation": "nested heap snapshots"}


def sequence_order():
    """Confronta l'ordine del programma con quello delle liste di interi di Python."""
    prefix = [rnd.randint(-5, 5) for _ in range(rnd.randint(0, 7))]
    left = prefix + [rnd.randint(-7, 7) for _ in range(rnd.randint(0, 3))]
    right = prefix + [rnd.randint(-7, 7) for _ in range(rnd.randint(0, 3))]
    relation, holds = rnd.choice([("<", left < right), (r"\le", left <= right),
                                  (">", left > right), (r"\ge", left >= right)])

    def literal(values):
        return r"\langle " + ", ".join(str(x) for x in values) + r" \rangle"

    def operand(values):
        if not values or rnd.randrange(2):
            return literal(values)
        cut = rnd.randrange(len(values) + 1)
        return literal(values[:cut]) + r" \frown " + literal(values[cut:])

    source = rf"\forall x \in \mathbb{{Z}}\ [\mathbf{{true}}]\ \mathbf{{skip}}\ [{operand(left)} {relation} {operand(right)}]"

    def compare(result):
        if holds:
            if result.startswith("FALSE"):
                return "BUG: a true order of finite integer sequences was refuted"
            if not result.startswith("PROVED") or "end-to-end certificate checked" not in result:
                return "SUSPECT: a true order of literals has no checked end-to-end certificate"
        elif not result.startswith("FALSE"):
            return ("BUG" if result.startswith("PROVED") else "SUSPECT") + ": a false order of literals was not refuted"
        return None

    return {"custom": True, "text": source, "check": compare, "mutation": "signed prefix"}


def sp_quotient():
    """Immagine completa di un intervallo intero finito, anche con divisore negativo."""
    low = rnd.randint(-12, 4)
    high = rnd.randint(low, low + 16)
    divisor = rnd.choice([-7, -4, -3, -2, 2, 3, 5, 6])
    shift = rnd.randint(-5, 5)
    offset = rnd.randint(-4, 4)
    before = rf"{low} \le x \land x \le {high}"
    dividend = f"(x + {shift})" if shift >= 0 else f"(x - {-shift})"
    expression = rf"({dividend} \operatorname{{div}} ({divisor}))"
    expression += f" + {offset}" if offset >= 0 else f" - {-offset}"
    source = rf"\forall x \in \mathbb{{Z}}\ \{{{before}\}}\ x := {expression}\ \{{?\}}"
    image = {euclid(v + shift, divisor, True)[0] + offset for v in range(low, high + 1)}

    def compare(result):
        match = re.match(r"SOLVED: \$(.*)\$ \((\d+) conditions? of equivalence, (\d+) with a checked certificate\)", result)
        if not match:
            return "SUSPECT: quotient postcondition has no certified answer"
        if match[2] != match[3] or int(match[2]) == 0:
            return "BUG: quotient postcondition has unchecked equivalence conditions"
        try:
            answer = read_answer(match[1])
        except Unreadable:
            return "BUG: quotient postcondition cannot be read"
        for x in range(min(image) - 6, max(image) + 7):
            if holds(answer, {"x": x}) != (x in image):
                return f"BUG: quotient postcondition disagrees with the finite image at {x}"
        return None

    return {"custom": True, "text": source, "check": compare, "mutation": "signed interval"}


def sp_whole():
    """Una richiesta \\{P\\}\\ C\\ \\{?\\}: C assegna t intero (un elenco, un testo
    e un elenco uniti, la sequenza vuota) e a volte poi x, oppure alloca p
    (e a volte scrive il suo campo dopo), con P su x o sull'oggetto q già
    allocato. L'oracolo è descritto sopra."""
    kind = rnd.choice(["whole", "whole", "new", "new"])
    if kind == "whole":
        c0 = rnd.randint(-2, 3)
        pre_choice = rnd.choice(["x = %d" % c0 if c0 >= 0 else "x = -%d" % -c0, "x \\ge %d" % max(c0, 0), "\\mathbf{true}"])
        pre = (lambda x: x == c0) if pre_choice.startswith("x =") else (lambda x: x >= max(c0, 0)) if "ge" in pre_choice else (lambda x: True)
        pieces = rnd.choice([["list"], ["text", "list"], ["empty"], ["list", "list"]])
        consts = [rnd.randint(0, 4) for _ in range(3)]
        texts, values = [], []
        for piece in pieces:
            if piece == "list":
                k = rnd.randint(1, 2)
                items = rnd.sample(["x", "x + 1", str(consts[0]), str(consts[1])], k)
                texts.append("\\langle %s \\rangle" % ", ".join(items))
                values.append(items)
            elif piece == "text":
                texts.append("\\texttt{ab}")
                values.append(["97", "98"])
            else:
                texts.append("\\langle \\rangle")
                values.append([])
        flat = [v for part in values for v in part]
        program = "t := %s" % " \\frown ".join(texts)
        then_x = rnd.random() < 0.3 and len(flat) >= 1
        if then_x:
            program += ";\\ x := t[0] + 1"
        formula = "\\forall s, t \\in \\mathbb{Z}^{*}\\ \\forall x \\in \\mathbb{Z}\\ \\{%s\\}\\ %s\\ \\{?\\}" % (pre_choice, program)

        def final(x):
            t = [eval(v, {}, {"x": x}) for v in flat]
            return {"t": t, "x": (t[0] + 1) if then_x else x, "s": [], "heap": {}}

        def starts(wide=False):
            # Gli ingressi vicini (-4..5) danno gli stati da cui si guarda
            # intorno; quelli larghi (-60..60) dicono quali stati vicini sono
            # raggiunti: x si può sovrascrivere, e un t spostato di uno viene
            # da un x appena fuori dalla finestra stretta.
            return [x for x in (range(-60, 61) if wide else range(-4, 6)) if pre(x)]

        def near(state):
            out = []
            for i in range(len(state["t"])):
                for d in (-1, 1):
                    t = list(state["t"])
                    t[i] += d
                    out.append(dict(state, t=t))
            out.append(dict(state, t=state["t"] + [0]))
            if state["t"]:
                out.append(dict(state, t=state["t"][:-1]))
            # x + 1 solo dentro la finestra degli ingressi: fuori, uno stato
            # con x libero sarebbe raggiunto da un ingresso che non si prova.
            if state["x"] + 1 <= 60:
                out.append(dict(state, x=state["x"] + 1))
            return out
    else:
        before = rnd.random() < 0.6
        c0, c1 = rnd.randint(-2, 3), rnd.randint(-2, 3)
        num_tex = lambda v: str(v) if v >= 0 else "-%d" % -v
        pre_choice = "\\operatorname{alloc}(q) = 1 \\land q.v = %s" % num_tex(c0) if before else "\\mathbf{true}"
        write = rnd.random() < 0.3
        program = "p := \\mathbf{new}\\ \\langle v = %s \\rangle" % num_tex(c1) + (";\\ p.v := p.v + 1" if write else "")
        formula = "\\forall p, q \\in \\mathbf{ref}\\ \\langle v \\colon \\mathbb{Z} \\rangle\\ \\{%s\\}\\ %s\\ \\{?\\}" % (pre_choice, program)

        def starts(wide=False):
            # q allocato a 1 o 3 (con a volte un altro oggetto a 2), p qualsiasi.
            out = []
            for q in ([1, 3] if before else [0, 1]):
                for others in ([], [2]):
                    for p0 in (0, 1, 5):
                        heap = {q: c0} if before else ({q: 0} if q else {})
                        for o in others:
                            heap.setdefault(o, 7)
                        out.append((p0, q, heap))
            return out

        def final(start, choice):
            p0, q, heap = start
            heap = dict(heap)
            free = [a for a in range(1, 12) if a not in heap]
            address = free[0] if choice == 0 else free[-1]
            heap[address] = c1 + (1 if write else 0)
            return {"p": address, "q": q, "heap": heap}

        def near(state):
            # Mai raggiunti: p non allocato, p.v spostato; con q allocato
            # prima (before), anche p uguale a q e q.v spostato. Senza, q è
            # un riferimento qualsiasi, e p = q o un altro q.v sono stati
            # raggiunti da ingressi che qui non si provano.
            out = [dict(state, heap={k: v for k, v in state["heap"].items() if k != state["p"]})]
            heap = dict(state["heap"])
            heap[state["p"]] += 1
            out.append(dict(state, heap=heap))
            if before:
                out.append(dict(state, p=state["q"]))
                heap = dict(state["heap"])
                heap[state["q"]] += 1
                out.append(dict(state, heap=heap))
            return out

    def check(text):
        verdict = text.split(":", 1)[0]
        if verdict in ("PROVED", "FALSE"):
            return "BUG: a request answered %s" % verdict
        if verdict != "SOLVED":
            return None
        m = re.match(r"SOLVED: \$(.*?)\$ \(", text)
        try:
            answer = SpReader(m.group(1)).cond()
        except (ValueError, AttributeError) as error:
            return "SUSPECT: the answer does not read here: %s" % error
        if kind == "whole":
            reached, everywhere = [final(x) for x in starts()], [final(x) for x in starts(True)]
        else:
            reached = everywhere = [final(st, choice) for st in starts() for choice in (0, 1)]
        for state in everywhere:
            try:
                if not sp_holds(answer, state):
                    return "BUG: a run ends at %s, where the answer is false" % state
            except NoValue:
                continue
        for state in reached:
            for other in near(state):
                if other in everywhere:
                    continue
                try:
                    if sp_holds(answer, other):
                        return "SUSPECT: the answer holds at %s, which no run reaches" % other
                except NoValue:
                    continue
        return None
    return {"custom": True, "text": formula, "check": check, "mutation": kind}


# ---------------------------------------------------------------------------
# I numeri binary64 (capitolo C3d di main.c), con BINARY64=1. L'oracolo non
# usa il ragionamento del motore: esegue con le frazioni esatte di Python e
# un suo arrotondamento al binary64 più vicino (pareggi verso il pari),
# scritto qui con gli interi, e lo confronta a ogni operazione con il float
# di Python, che è il binary64 della macchina: due metodi indipendenti. Un
# disaccordo tra i due è un errore dell'oracolo (ORACLE), non del motore.
# ---------------------------------------------------------------------------

from fractions import Fraction
import math

FP_MAX = Fraction((2 ** 53 - 1) * 2 ** 971)
FP_LIMIT = Fraction(2 ** 1024 - 2 ** 970)


class Overflow(Exception):
    pass


def fp_round(v):
    """Il binary64 più vicino alla frazione v, pareggi verso il pari;
    Overflow se il risultato trabocca (|v| >= 2^1024 - 2^970)."""
    if v == 0:
        return Fraction(0)
    sign, a = (-1, -v) if v < 0 else (1, v)
    if a >= FP_LIMIT:
        raise Overflow()
    # L'esponente e: 2^e <= a < 2^(e+1).
    e = a.numerator.bit_length() - a.denominator.bit_length()
    if Fraction(2) ** e > a:
        e -= 1
    unit = max(e - 52, -1074)
    scaled = a / Fraction(2) ** unit
    q, r = divmod(scaled.numerator, scaled.denominator)
    twice = 2 * r
    if twice > scaled.denominator or (twice == scaled.denominator and q % 2 == 1):
        q += 1
    return sign * q * Fraction(2) ** unit


def fp_check(exact, rounded, a, b, op):
    """Il secondo metodo: il float di Python sugli stessi operandi."""
    try:
        x, y = float(a), float(b)
        z = {"+": x + y, "-": x - y, "*": x * y, "/": x / y}[op]
    except (OverflowError, ZeroDivisionError):
        return
    if math.isinf(z):
        raise AssertionError("ORACLE: Python overflows where the exact rounding does not, %s %s %s" % (a, op, b))
    if Fraction(z) != rounded:
        raise AssertionError("ORACLE: Python gives %r, the exact rounding %s, for %s %s %s" % (z, rounded, a, op, b))


def fp_apply(op, a, b):
    if op == "/" and b == 0:
        return None, "a binary64 division by zero"
    exact = {"+": a + b, "-": a - b, "*": a * b, "/": (a / b) if b else 0}[op]
    try:
        r = fp_round(exact)
    except Overflow:
        try:
            z = {"+": float(a) + float(b), "-": float(a) - float(b), "*": float(a) * float(b), "/": float(a) / float(b)}[op]
            if not math.isinf(z):
                raise AssertionError("ORACLE: Python does not overflow where the exact rounding does, %s %s %s" % (a, op, b))
        except OverflowError:
            pass
        return None, "a binary64 result that overflows"
    fp_check(exact, r, a, b, op)
    return r, None


FP_CONSTANTS = [("0.5", Fraction(1, 2)), ("0.1", Fraction(1, 10)), ("2", Fraction(2)), ("3", Fraction(3)), ("\\frac{1}{3}", Fraction(1, 3)),
                ("10^{300}", Fraction(10) ** 300), ("2^{-1074}", Fraction(1, 2 ** 1074)), ("1", Fraction(1))]
FP_OPS = [("+", r"\oplus"), ("-", r"\ominus"), ("*", r"\otimes"), ("/", r"\oslash")]


def fp_tex(f):
    """Una frazione nella notazione delle annotazioni."""
    sign, f = ("-", -f) if f < 0 else ("", f)
    return sign + (str(f.numerator) if f.denominator == 1 else r"\frac{%d}{%d}" % (f.numerator, f.denominator))


def fp_expression(letters, depth):
    """Un'espressione arrotondata: ("var", x), ("const", testo, valore) o
    (op, a, b)."""
    if depth == 0 or rnd.random() < 0.3:
        if rnd.random() < 0.7:
            return ("var", rnd.choice(letters))
        text, value = rnd.choice(FP_CONSTANTS)
        return ("const", text, fp_round(value))
    op = rnd.choice(FP_OPS)
    return (op[0], fp_expression(letters, depth - 1), fp_expression(letters, depth - 1))


def fp_expr_tex(e, wrap=False):
    if e[0] == "var":
        return e[1]
    if e[0] == "const":
        return e[1]
    tex = dict(FP_OPS)[e[0]]
    left = fp_expr_tex(e[1], e[1][0] in "+-" if e[0] in "*/" else False)
    right = fp_expr_tex(e[2], e[2][0] in "+-*/" if e[0] in "*/-+" else False)
    text = "%s %s %s" % (left, tex, right)
    return "(%s)" % text if wrap else text


def fp_eval(e, s):
    """Il valore di e nello stato s: (valore, None) o (None, errore); da
    sinistra, come dice la semantica del nucleo."""
    if e[0] == "var":
        return s[e[1]], None
    if e[0] == "const":
        return e[2], None
    a, why = fp_eval(e[1], s)
    if why:
        return None, why
    b, why = fp_eval(e[2], s)
    if why:
        return None, why
    return fp_apply(e[0], a, b)


def fp_exact(e):
    """L'espressione esatta (senza arrotondare le operazioni) in LaTeX, o
    None se ha un quoziente per una lettera (le annotazioni non hanno la
    divisione tra lettere)."""
    if e[0] == "var":
        return e[1]
    if e[0] == "const":
        return fp_tex(e[2])
    a, b = fp_exact(e[1]), fp_exact(e[2])
    if a is None or b is None:
        return None
    if e[0] == "/":
        if e[2][0] != "const" or e[2][2] == 0:
            return None
        return r"%s \cdot (%s)" % (fp_tex(1 / e[2][2]), a)
    return "(%s %s %s)" % (a, {"+": "+", "-": "-", "*": r"\cdot"}[e[0]], b)


def fp_exact_value(e, s):
    if e[0] == "var":
        return s[e[1]]
    if e[0] == "const":
        return e[2]
    a, b = fp_exact_value(e[1], s), fp_exact_value(e[2], s)
    return {"+": a + b, "-": a - b, "*": a * b, "/": (a / b) if b else Fraction(0)}[e[0]]


def fp_samples(lo, hi):
    """Gli ingressi di una lettera tra lo e hi (None: senza limiti): gli
    estremi, lo zero, binary64 a caso nell'intervallo e i valori speciali."""
    if lo is None:
        values = [Fraction(0), Fraction(1), Fraction(-1), FP_MAX, -FP_MAX, Fraction(1, 2 ** 1074), fp_round(Fraction(1, 10)), Fraction(2 ** 53)]
    else:
        values = [lo, hi] + ([Fraction(0)] if lo <= 0 <= hi else [])
        for _ in range(12):
            values.append(fp_round(lo + (hi - lo) * Fraction(rnd.randint(0, 10 ** 6), 10 ** 6)))
    return [v for v in values if lo is None or lo <= v <= hi]


def binary64():
    """Due assegnamenti con operazioni arrotondate tra le lettere x, y e
    delle costanti, con una precondizione che limita x e y (a volte
    nessuna); la postcondizione è un intervallo calcolato qui sugli
    ingressi provati (largo o stretto), un limite dell'errore rispetto al
    conto esatto (largo o stretto), o l'uguaglianza con il conto esatto."""
    bounds = [None, (Fraction(0), Fraction(1)), (Fraction(-1), Fraction(1)), (Fraction(1), Fraction(2)), (Fraction(0), Fraction(10))]
    bx, by = rnd.choice(bounds), rnd.choice(bounds)
    first = fp_expression(["x", "y"], 2)
    second = fp_expression(["x", "y", "s"], 1) if rnd.random() < 0.5 else None
    kind = rnd.choice(["interval", "interval", "error", "exact"])
    margin = rnd.choice([Fraction(1, 2 ** 40), Fraction(0)])
    target = second or first
    pre = []
    for name, b in (("x", bx), ("y", by)):
        if b:
            pre.append(r"%s \le %s \le %s" % (fp_tex(b[0]), name, fp_tex(b[1])))
    inputs = [dict(x=x, y=y, s=Fraction(0), t=Fraction(0)) for x in fp_samples(*(bx or (None, None))) for y in fp_samples(*(by or (None, None)))]

    def execute(s):
        s = dict(s)
        v, why = fp_eval(first, s)
        if why:
            return None, why
        s["s"] = v
        if second:
            v, why = fp_eval(second, s)
            if why:
                return None, why
            s["t"] = v
        return s, None

    finals = [end for end, why in (execute(s) for s in inputs) if end]
    letter = "t" if second else "s"
    exact = fp_exact(target) if kind != "interval" else None
    if exact is None or (second and "s" in exact):
        kind = "interval"
    if kind == "interval":
        values = [end[letter] for end in finals] or [Fraction(0)]
        low, high = min(values) - margin, max(values) + margin
        post = r"%s \le %s \le %s" % (fp_tex(low), letter, fp_tex(high))
        holds = lambda end: low <= end[letter] <= high
    elif kind == "error":
        errors = [abs(end[letter] - fp_exact_value(target, end)) for end in finals] or [Fraction(0)]
        bound = max(errors) + margin if rnd.random() < 0.5 else Fraction(1, 2 ** 40)
        post = r"-%s \le %s - %s \le %s" % (fp_tex(bound), letter, exact, fp_tex(bound))
        holds = lambda end: abs(end[letter] - fp_exact_value(target, end)) <= bound
    else:
        post = r"%s = %s" % (letter, exact)
        holds = lambda end: end[letter] == fp_exact_value(target, end)
    body = "s := %s" % fp_expr_tex(first) + (r";\ t := %s" % fp_expr_tex(second) if second else "")
    formula = r"\forall x, y, s, t \in \mathbb{F}\ \{%s\}\ %s\ \{%s\}" % (r" \land ".join(pre) or r"\mathbf{true}", body, post)

    def run(s):
        end, why = execute(s)
        return why or (None if holds(end) else "the postcondition fails")

    def check(text):
        broken = None
        for s in inputs:
            why = run(s)
            if why:
                broken = (s, why)
                break
        verdict = text.split(":", 1)[0]
        if verdict == "PROVED" and broken:
            return "BUG: proved, but from %s %s" % broken
        if verdict == "FALSE":
            head = re.split(r" (?:the run|a binary64|an assertion)", text, maxsplit=1)[0]
            found = {x: Fraction(int(p), int(q or 1)) for x, p, q in re.findall(r"([A-Za-z]) = (-?\d+)(?:/(\d+))?", head)}
            if set(found) != {"x", "y", "s", "t"}:
                return "BUG: the input of the refutation is not readable: %s" % text[:200]
            if any(fp_round(v) != v for v in found.values()) or (bx and not bx[0] <= found["x"] <= bx[1]) or (by and not by[0] <= found["y"] <= by[1]):
                return "BUG: the input of the refutation is not binary64 or outside the precondition"
            if run(found) is None:
                return "BUG: the run from the input of the refutation keeps the promise here"
        if verdict == "NOT PROVED" and broken:
            return "NOTE: not proved, but the samples break it from %s (%s)" % broken
        if verdict == "UNSUPPORTED":
            return "NOTE: the generator wrote a triple that Quaerens CS does not read: %s" % text
        return None
    return {"custom": True, "text": formula, "check": check, "mutation": kind + ("0" if margin == 0 else "")}


# ---------------------------------------------------------------------------
# Le operazioni non definite nascoste dietro le costanti che assorbono, con
# HIDDEN=1 (la revisione del 9 dicembre 2026): un quoziente, un resto o una
# lettura di array che può non avere valore, dentro A \land \mathbf{false},
# A \lor \mathbf{true}, A \implies \mathbf{true}, 0 \cdot E, un'espressione
# condizionale, da una parte o dall'altra, in un \mathbf{if}, un
# \mathbf{assert}, un \mathbf{assume}, la guardia di un ciclo, un valore
# assegnato, a volte dopo un assegnamento che rende zero il divisore.
# L'oracolo calcola da sinistra, come dice la semantica del nucleo, e un
# errore fa fallire l'esecuzione: DIMOSTRATO con un'esecuzione che fallisce
# è un BUG.
# ---------------------------------------------------------------------------

class Hidden(Exception):
    """Un'operazione senza valore: l'esecuzione fallisce."""


def hidden():
    """Una voce con un'operazione che può non essere definita (vedi sopra)."""
    c = rnd.choice([0, 2, 50])
    op = rnd.choice(["div", "mod", "read"])
    via_y = rnd.random() < 0.3
    letter = "y" if via_y else "x"
    if op == "read":
        partial_tex, partial = r"a[%s - %d]" % (letter, c), ("read", letter, c)
    else:
        partial_tex = r"7 %s (%s - %d)" % (r"\operatorname{div}" if op == "div" else r"\bmod", letter, c)
        partial = (op, letter, c)
    atom_tex, atom = r"(%s = 1)" % partial_tex, ("eq", partial, 1)
    wrapper = rnd.choice(["and_false", "false_and", "or_true", "true_or", "implies_true", "false_implies", "plain"])
    cond_tex = {"and_false": r"%s \land \mathbf{false}", "false_and": r"\mathbf{false} \land %s", "or_true": r"%s \lor \mathbf{true}",
                "true_or": r"\mathbf{true} \lor %s", "implies_true": r"%s \implies \mathbf{true}", "false_implies": r"\mathbf{false} \implies %s",
                "plain": "%s"}[wrapper] % atom_tex
    context = rnd.choice(["if", "assert", "assume", "while", "times_zero", "ite_then", "ite_else"])
    if context == "while" and wrapper not in ("and_false", "false_and"):
        context = "if"
    body = {"if": r"\mathbf{if}\ %s\ \mathbf{then}\ z := 1\ \mathbf{else}\ z := 2\ \mathbf{fi}" % cond_tex,
            "assert": r"\mathbf{assert}\ %s" % cond_tex, "assume": r"\mathbf{assume}\ %s" % cond_tex,
            "while": r"\mathbf{while}\ %s\ \mathbf{invariant}\ \mathbf{true}\ \mathbf{decreases}\ 0\ \mathbf{do}\ \mathbf{skip}\ \mathbf{od}" % cond_tex,
            "times_zero": r"z := 0 \cdot (%s)" % partial_tex,
            "ite_then": r"z := \mathbf{if}\ %s\ \mathbf{then}\ 1\ \mathbf{else}\ %s\ \mathbf{fi}" % (cond_tex if wrapper != "plain" else r"\mathbf{true}", partial_tex),
            "ite_else": r"z := \mathbf{if}\ %s\ \mathbf{then}\ %s\ \mathbf{else}\ 1\ \mathbf{fi}" % (cond_tex if wrapper != "plain" else r"\mathbf{false}", partial_tex)}[context]
    if via_y:
        body = r"y := %d;\ %s" % (c if rnd.random() < 0.5 else c + 1, body)

    def value(e, s):
        kind = e[0]
        if kind == "read":
            i = s[e[1]] - e[2]
            if not 0 <= i < len(s["a"]):
                raise Hidden("an index outside the array")
            return s["a"][i]
        d = s[e[1]] - e[2]
        if d == 0:
            raise Hidden("a division by zero")
        return euclid(7, d, True)[0 if kind == "div" else 1]

    def test(s):
        """La condizione, da sinistra, con le costanti che decidono."""
        def a():
            return value(partial, s) == 1
        return {"and_false": lambda: a() and False, "false_and": lambda: False, "or_true": lambda: a() or True, "true_or": lambda: True,
                "implies_true": lambda: (not a()) or True, "false_implies": lambda: True, "plain": a}[wrapper]()

    def run(s):
        s = dict(s, a=list(s["a"]))
        try:
            if via_y:
                s["y"] = int(body.split(":= ", 1)[1].split(";", 1)[0])
            if context in ("if", "assert", "assume", "while"):
                holds = test(s)
                if context == "assert" and not holds:
                    return "an assertion fails"
                if context == "while" and holds:
                    return None
            elif context == "times_zero":
                value(partial, s)
            elif context == "ite_then":
                if not (test(s) if wrapper != "plain" else True):
                    value(partial, s)
            else:
                if test(s) if wrapper != "plain" else False:
                    value(partial, s)
        except Hidden as why:
            return str(why)
        return None

    formula = r"\forall a \in \mathbb{Z}^{*}\ \forall x, y, z \in \mathbb{Z}\ \{\operatorname{len}(a) = 2\}\ %s\ \{\mathbf{true}\}" % body

    def inputs():
        for x in sorted(set(range(-3, 6)) | {c - 1, c, c + 1, c + 2}):
            for y in (0, c, c + 1):
                for arr in ([0, 0], [1, 1]):
                    yield {"a": arr, "x": x, "y": y, "z": 0}

    def readable(found):
        if not {"a", "x", "y", "z"} <= set(found) or len(found["a"]) != 2:
            return None
        return found
    return {"custom": True, "text": formula, "check": seq_check_factory(run, inputs, readable), "mutation": "%s.%s" % (context, wrapper)}


FAMILIES = [straight, branch, counting, multiplication, division, countdown, nested, quotient, xor_swap, simultaneous,
            declaration, guarded, request, request, recursive_function, method_call, call_request,
            array_fill, array_copy, array_extreme, array_search, array_count, array_down, array_permutation, array_witness, array_function,
            defined_operands, nonterminating, loop_request, loop_sp_request, update_request]

# Con ARRAYS=1 nell'ambiente solo le famiglie degli array (con
# ARRAY_FUNCTIONS=1 solo quella delle funzioni sugli array); con MULTISETS=1
# solo quella dei multinsiemi.
if os.environ.get("ARRAYS") == "1":
    FAMILIES = [array_fill, array_copy, array_extreme, array_search, array_count, array_down, array_permutation, array_witness, array_function]
if os.environ.get("MULTISETS") == "1":
    FAMILIES = [array_permutation]
if os.environ.get("WITNESSES") == "1":
    FAMILIES = [array_witness]
if os.environ.get("ARRAY_FUNCTIONS") == "1":
    FAMILIES = [array_function]
# Con DEFINEDNESS=1 solo gli operandi prima di una costante; con
# NONTERMINATION=1 solo i cicli che a volte non finiscono; con
# LOOP_REQUESTS=1 solo le richieste sui cicli annotati (precondizioni e
# postcondizioni); con
# UPDATE_REQUESTS=1 solo le postcondizioni dopo gli aggiornamenti.
if os.environ.get("DEFINEDNESS") == "1":
    FAMILIES = [defined_operands]
if os.environ.get("NONTERMINATION") == "1":
    FAMILIES = [nonterminating]
if os.environ.get("LOOP_REQUESTS") == "1":
    FAMILIES = [loop_request, loop_sp_request]
if os.environ.get("UPDATE_REQUESTS") == "1":
    FAMILIES = [update_request]
# Con RECORDS=1 solo i record (capitolo C20); con SEQUENCES=1 solo le
# sequenze intere e i flussi (capitolo C3b).
if os.environ.get("RECORDS") == "1":
    FAMILIES = [records]
if os.environ.get("SEQUENCES") == "1":
    FAMILIES = [sequences, streams]
# Con HEAP=1 solo gli oggetti e i riferimenti (capitolo C20); con HIDDEN=1
# solo le operazioni non definite dietro le costanti che assorbono.
if os.environ.get("HEAP") == "1":
    FAMILIES = [heap]
if os.environ.get("HIDDEN") == "1":
    FAMILIES = [hidden]
# Con BINARY64=1 solo i numeri binary64 (capitolo C3d).
if os.environ.get("BINARY64") == "1":
    FAMILIES = [binary64]
# Con HEAP_METHODS=1 solo i metodi sullo heap (capitolo C20).
if os.environ.get("HEAP_METHODS") == "1":
    FAMILIES = [heap_methods]
# Con MANY_MAPS=1 solo le catene di chiamate sullo heap, le cui condizioni
# nominano molte mappe.
if os.environ.get("MANY_MAPS") == "1":
    FAMILIES = [heap_chains]
# Con SP_WHOLE=1 solo le postcondizioni più forti dopo un assegnamento
# intero e dopo \mathbf{new}.
if os.environ.get("SP_WHOLE") == "1":
    FAMILIES = [sp_whole]

# Con SP_QUOTIENT=1 solo le immagini intere di divisioni euclidee.
if os.environ.get("SP_QUOTIENT") == "1":
    FAMILIES = [sp_quotient]

# Con SEQUENCE_ORDER=1 solo i confronti lessicografici delle sequenze.
if os.environ.get("SEQUENCE_ORDER") == "1":
    FAMILIES = [sequence_order]

# Con MULTISET_SUM=1 solo le somme di multinsiemi con ripetizioni.
if os.environ.get("MULTISET_SUM") == "1":
    FAMILIES = [multiset_sum]

# Con MULTISET_RANGES=1 solo i tratti vuoti e le estensioni di un indice.
if os.environ.get("MULTISET_RANGES") == "1":
    FAMILIES = [multiset_ranges]

# Con FRESH_ARRAY_RESULT=1 solo le chiamate che restituiscono un array nuovo.
if os.environ.get("FRESH_ARRAY_RESULT") == "1":
    FAMILIES = [fresh_array_result]

# Con DYNAMIC_HEAP_FRAME=1 solo i permessi determinati dallo heap iniziale.
if os.environ.get("DYNAMIC_HEAP_FRAME") == "1":
    FAMILIES = [dynamic_heap_frame]

# Con FINITE_INTEGER_SETS=1 solo appartenenza e algebra degli insiemi finiti.
if os.environ.get("FINITE_INTEGER_SETS") == "1":
    FAMILIES = [finite_integer_sets]

# Con RESIZABLE_SEQUENCES=1 solo crescite e riduzioni di sequenze passate ai metodi.
if os.environ.get("RESIZABLE_SEQUENCES") == "1":
    FAMILIES = [resizable_sequences]

# Con FORWARD_METHOD_EFFECTS=1 solo catene di scritture con dichiarazioni permutate.
if os.environ.get("FORWARD_METHOD_EFFECTS") == "1":
    FAMILIES = [forward_method_effects]

# Con NESTED_HEAP_SNAPSHOTS=1 solo gli stati di entrata di metodi annidati.
if os.environ.get("NESTED_HEAP_SNAPSHOTS") == "1":
    FAMILIES = [nested_heap_snapshots]

# Con OLD_ARRAY_LENGTH=1 solo le immagini esatte delle lunghezze prima di una scrittura.
if os.environ.get("OLD_ARRAY_LENGTH") == "1":
    FAMILIES = [old_array_length]

# Con OLD_ARRAY_CELL=1 solo le immagini esatte degli accessi alle celle vecchie.
if os.environ.get("OLD_ARRAY_CELL") == "1":
    FAMILIES = [old_array_cells]

# Con AFFINE_OLD_ARRAY_CELL=1 le letture vecchie hanno indici affini.
if os.environ.get("AFFINE_OLD_ARRAY_CELL") == "1":
    FAMILIES = [affine_old_array_cells]


# ---------------------------------------------------------------------------
# Il confronto.
# ---------------------------------------------------------------------------

def answers(path, count):
    result = subprocess.run([QCS, "--cs", path], capture_output=True, text=True, timeout=7200)
    lines = [l.split(". ", 1)[1] for l in result.stdout.splitlines() if re.match(r"\s*\d+\. ", l)]
    if len(lines) != count or result.returncode not in (0, 1):
        print("BUG: the program answered %d of %d triples (exit %d)\n%s" % (len(lines), count, result.returncode,
                                                                           (result.stdout + result.stderr)[-2000:]))
        sys.exit(1)
    if "WARNING" in result.stdout:
        print("BUG: a step failed its independent check: %s" % [l for l in result.stdout.splitlines() if "WARNING" in l][0])
    return lines


BIG = 8  # la finestra larga delle richieste


def states(t, radius):
    """Gli stati con ogni lettera tra -radius e radius, nel suo insieme."""
    names = [l for l, _ in t["letters"]]
    ranges = [range(-radius if SETS[k][1] is None else SETS[k][1], radius + 1) for _, k in t["letters"]]
    for values in itertools.product(*ranges):
        yield dict(zip(names, values))


def declared_letter(c):
    """La lettera della dichiarazione del programma c, o None."""
    if c is None:
        return None
    if c[0] == "var":
        return c[1]
    if c[0] == "seq":
        return declared_letter(c[1]) or declared_letter(c[2])
    return None


def finish(t, state, choice):
    """Esegue il programma della richiesta t da state, con choice valore
    della dichiarazione. Ritorna lo stato finale, "blocked" o "fail"."""
    domains = dict(t["letters"])
    s = dict(state)
    CHOICE[:] = [choice] if choice is not None else []
    use_declarations(t, set())
    try:
        execute(t["body"], s, domains, True, set(), [STEPS])
    except Blocked:
        return "blocked"
    except (Failed, OutOfSteps):
        return "fail"
    finally:
        CHOICE[:] = []
    return s


def check_request(t, text):
    """Il problema della risposta text alla richiesta t, o None."""
    m = re.match(r"SOLVED: \$(.*)\$ \(", text)
    if not m:
        return None
    try:
        answer = read_answer(m.group(1))
    except Unreadable as why:
        return "BUG: the answer does not read here (%s)" % why
    if t.get("oracle"):
        return t["oracle"](t, answer)
    domains = dict(t["letters"])
    x = declared_letter(t["body"])
    choices = [v for v in range(-BIG, BIG + 1) if in_set(domains[x], v)] if x else [None]
    if t["ask"] == "def":
        use_declarations(t, set())
        for s in states(t, RADIUS):
            try:
                (holds if t["expr"][0] in CONDITIONS else value)(t["expr"], s, True)
                defined = True
            except Failed:
                defined = False
            if holds(answer, s) != defined:
                return "BUG: at %s the answer says %s, the expression is %sdefined" % (s, holds(answer, s), "" if defined else "not ")
        return None
    if t["ask"] in ("wp", "wlp"):
        for s in states(t, RADIUS):
            ends = [finish(t, s, v) for v in choices]
            good = all(e == "blocked" or (e != "fail" and holds(t["post"], e)) for e in ends)
            if holds(answer, s) and not good:
                return "BUG: at %s the answer holds, but a run fails" % s
            if not holds(answer, s) and good:
                return "%s: at %s the answer is false, but every run%s ends well" % ("SUSPECT" if x else "BUG", s, " tried" if x else "")
        return None
    reached = set()
    names = [l for l, _ in t["letters"]]
    for s in states(t, BIG):
        if holds(t["pre"], s):
            for v in choices:
                e = finish(t, s, v)
                if isinstance(e, dict):
                    reached.add(tuple(e[n] for n in names))
    for f in states(t, RADIUS):
        hit = tuple(f[n] for n in names) in reached
        if hit and not holds(answer, f):
            return "BUG: a run ends at %s, where the answer is false" % f
        if not hit and holds(answer, f):
            return "SUSPECT: the answer holds at %s, which no run from the wide window reaches" % f
    return None


def main():
    cases = []
    for _ in range(COUNT):
        family = rnd.choice(FAMILIES)
        t = family()
        t["family"] = family.__name__
        cases.append(t)
    path = os.path.join(WORK, "programs_%d.tex" % SEED)
    with open(path, "w", encoding="utf-8") as out:
        out.write("\\begin{enumerate}\n")
        for t in cases:
            out.write("\\item $\\displaystyle %s$\n" % (t["text"] if t.get("custom") else tex_triple(t)))
        out.write("\\end{enumerate}\n")

    tally = {}
    for number, (text, t) in enumerate(zip(answers(path, COUNT), cases), 1):
        if t.get("custom"):
            # Le famiglie con un oracolo proprio (i costrutti tradotti nel nucleo).
            verdict = text.split(":", 1)[0]
            key = (t["family"] + "." + t.get("mutation", "-"), "-", verdict)
            tally[key] = tally.get(key, 0) + 1
            problem = t["check"](text)
            if problem:
                print("%s\n   %d (%s, %s): %s\n   %s" % (problem, number, t["family"], t.get("mutation", "-"), t["text"], text[:300]))
            continue
        if t.get("ask"):
            verdict = text.split(":", 1)[0]
            key = ("request." + t["ask"], "-", verdict)
            tally[key] = tally.get(key, 0) + 1
            problem = check_request(t, text) if verdict == "SOLVED" else None
            if verdict in ("PROVED", "FALSE"):
                problem = "BUG: a request answered %s" % verdict
            elif verdict == "UNSUPPORTED":
                problem = "NOTE: the generator wrote a request that Quaerens CS does not read: %s" % text
            if problem:
                print("%s\n   %d (request %s): %s\n   %s" % (problem, number, t["ask"], tex_triple(t), text[:300]))
            continue
        broken, annotation, endless, cycled = None, False, False, None
        for state in window(t):
            outcome, flags = run(t, state)
            if outcome == "outside":
                continue
            annotation |= bool(flags)
            endless |= outcome in ("steps", "never")
            if outcome == "never" and cycled is None:
                cycled = state
            if outcome not in (None, "steps", "never") and broken is None:
                broken = (state, outcome)
        if t.get("decls"):
            declared, flags, never = check_declarations(t)
            broken, annotation, endless = broken or declared, annotation or bool(flags), endless or never
        if t.get("havoc"):
            # Il metodo con il solo contratto: ogni risultato permesso.
            for state in window(t):
                for choice in range(-BIG, BIG + 1):
                    HAVOC[:] = [choice]
                    outcome, flags = run(t, state)
                    annotation |= bool(flags) or outcome not in (None, "steps", "outside")
            HAVOC[:] = []
        verdict = text.split(":", 1)[0]
        key = (t["family"] + "." + t.get("mutation", "-"),
               "false" if broken else "annotations" if annotation else "endless" if cycled is not None and t["total"] else "fine", verdict)
        tally[key] = tally.get(key, 0) + 1

        problem = None
        if verdict == "PROVED" and "+hole" in t.get("mutation", ""):
            # Ciò che la sintesi ha trovato, rimesso al posto dei buchi e
            # rieseguito: deve valere in ogni stato raggiunto.
            try:
                filled = fill_declarations(dict(t, body=fill_holes(t["body"], synthesized(text))), text)
                for state in window(filled):
                    outcome, flags = run(filled, state)
                    if outcome != "outside" and flags:
                        problem = "BUG: proved, but from %s a reachable state breaks the synthesized %s" % (state, " and ".join(sorted(flags)))
                        break
                if not problem and filled.get("decls"):
                    declared, flags, _ = check_declarations(filled)
                    if declared or flags:
                        problem = "BUG: proved, but the synthesized contract or measure fails: %s" % (declared or sorted(flags),)
            except Unreadable as why:
                problem = "BUG: the synthesized annotation does not read here (%s)" % why
        if problem:
            pass
        elif verdict == "PROVED" and (broken or annotation):
            problem = "BUG: proved, but %s" % ("from %s %s" % broken if broken else "a reachable state breaks an annotation")
        elif verdict == "PROVED" and t["total"] and cycled is not None:
            problem = "BUG: proved totally correct, but from %s a loop comes back to the same state: the run never ends" % cycled
        elif verdict == "PROVED" and t["total"] and endless:
            problem = "SUSPECT: proved totally correct, but a run exceeds %d steps here" % STEPS
        elif verdict == "FALSE" and text.startswith("FALSE: from \\operatorname{"):
            found = re.match(r"FALSE: from \\operatorname\{(\w+)\}\(((?:[A-Za-z] = -?\d+(?:, )?)*)\)", text)
            problem = rerun_declaration(t, found.group(1), {x: int(v) for x, v in re.findall(r"([A-Za-z]) = (-?\d+)", found.group(2))}) \
                if found else "BUG: the input of the refutation is not readable"
        elif verdict == "FALSE":
            found = re.match(r"FALSE: from ((?:[A-Za-z] = (?:-?\d+|\[[-\d, ]*\])(?:, )?)+) ", text)
            state = {x: (int(v) if v[0] != "[" else [int(w) for w in v[1:-1].split(",") if w.strip()])
                     for x, v in re.findall(r"([A-Za-z]) = (-?\d+|\[[-\d, ]*\])", found.group(1))} if found else None
            names = [l for l, _ in t["letters"]]
            # Le lettere che solo le dichiarazioni usano (parametri e
            # risultati) non sono nell'ingresso: stanno al valore della
            # finestra, che la tripla non legge.
            own = {x for d in t.get("decls", []) for x in d["params"] + d["results"]} - set(t["inputs"]) - {"x", "y"}
            if not state or not set(state) <= set(names) or set(names) - set(state) - own:
                problem = "BUG: the input of the refutation is not readable or not complete"
            else:
                state.update({x: [] if k == "A" else SETS[k][1] or 0 for x, k in t["letters"] if x not in state})
                outcome, _ = run(t, state)
                if outcome == "outside":
                    problem = "BUG: the input of the refutation is outside the sets or the precondition"
                elif outcome in (None, "steps"):
                    problem = "BUG: the run from the input of the refutation keeps the promise here"
        elif verdict == "NOT PROVED" and broken:
            problem = "NOTE: not proved, but the window breaks it from %s (%s)" % broken
        elif verdict == "UNSUPPORTED":
            problem = "NOTE: the generator wrote a triple that Quaerens CS does not read: %s" % text
        if problem:
            print("%s\n   %d (%s, %s): %s\n   %s" % (problem, number, t["family"], t.get("mutation", "-"), tex_triple(t), text[:300]))
    print("programs seed %d:" % SEED, ", ".join("%s/%s/%s=%d" % (f, o, v, n) for (f, o, v), n in sorted(tally.items())))


main()
