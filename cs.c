/* cs.c: Quaerens CS, il motore dei programmi.
 *
 * CHE COSA FA
 *
 * Legge una tripla di Hoare scritta in LaTeX, come
 *
 *     \forall x, n \in \mathbb{Z}\ \{n \ge 0\}\ x := 0;\ \mathbf{while}\ x < n\
 *         \mathbf{invariant}\ x \le n\ \mathbf{do}\ x := x + 1\ \mathbf{od}\ \{x = n\}
 *
 * e decide se il programma mantiene ciò che la tripla promette: partendo da
 * uno stato in cui vale la precondizione, arriva a uno stato in cui vale la
 * postcondizione. Le parentesi graffe chiedono la correttezza parziale (se
 * il programma finisce, finisce bene), le quadre quella totale (finisce, e
 * finisce bene). Il linguaggio è il più piccolo che basta a scrivere gli
 * algoritmi dei libri: assegnamenti, anche simultanei (x, y := y, x),
 * dichiarazioni (\mathbf{var}\ x: x vale un valore qualsiasi del suo
 * insieme), sequenze, \mathbf{if}, \mathbf{while} con invariante e misura,
 * \mathbf{assert} e \mathbf{assume}, su lettere intere; nelle espressioni
 * anche il quoziente e il resto della divisione euclidea
 * (\operatorname{div}, \bmod, come in Dafny) e lo xor bit a bit. Non è il
 * C né un altro linguaggio vero: la notazione non dipende da un
 * linguaggio, come la matematica dei libri, e i dettagli di una macchina
 * (gli interi che traboccano, i puntatori) non sono ciò che qui si vuole
 * dimostrare. Una divisione per zero invece sì: in un programma un
 * quoziente per zero non ha valore, e l'esecuzione che lo calcola fallisce
 * come un'asserzione.
 *
 * Al posto di una condizione la voce può avere un punto interrogativo, e
 * allora chiede la condizione (capitolo C10): [?]\ C\ [Q] la precondizione
 * più debole, \{?\}\ C\ \{Q\} quella liberale, \{P\}\ C\ \{?\} la
 * postcondizione più forte; \operatorname{Def}(E) chiede dove E è
 * definita. Sono gli esercizi "riempi il buco" del libro di Leino.
 *
 * COME LO FA
 *
 * Il metodo è quello dei libri di semantica (Nipkow e Klein, Concrete
 * Semantics, capitolo 12.4): dal programma e dalla postcondizione si
 * calcolano le condizioni di verifica, enunciati di aritmetica senza
 * programmi, che bastano a garantire la tripla (capitolo C7). Le dimostra
 * Quaerens Math, il motore di main.c, una per una (capitolo C8): ognuna
 * diventa un enunciato \forall nella sua notazione, e il verdetto vale solo
 * con un certificato che checker.c ha accettato. Ogni quoziente e ogni
 * resto aggiungono la condizione che il divisore non sia zero dove si
 * calcolano (la definizione D(e) del capitolo C7). Tre controlli
 * indipendenti fanno il resto:
 *
 *   - ogni condizione scritta per Quaerens Math si rilegge con il lettore di
 *     questo file e si confronta con quella calcolata: una parentesi
 *     dimenticata scriverebbe un altro enunciato;
 *   - il programma si esegue con gli interi esatti di core.c (capitolo C6)
 *     sugli ingressi piccoli: se una condizione è dimostrata ma
 *     un'esecuzione manca la promessa, una delle due parti ha sbagliato, e
 *     il verdetto non è DIMOSTRATO;
 *   - una tripla è FALSA solo con un ingresso da cui l'esecuzione manca
 *     davvero la promessa, e chi riceve il verdetto lo può rieseguire
 *     (cs_replay()). L'ingresso viene dai controesempi delle condizioni o
 *     dagli ingressi piccoli: una condizione falsa da sola non basta, perché
 *     può dire che l'invariante è sbagliato, non il programma.
 *
 * IL VERDETTO
 *
 *   DIMOSTRATO  ogni condizione di verifica ha un certificato accettato.
 *               Allora, per ogni stato iniziale con le lettere nei loro
 *               insiemi in cui vale P: ogni esecuzione che finisce (ogni
 *               esecuzione, con le quadre) finisce in uno stato in cui vale
 *               Q, senza che un'asserzione fallisca e senza che una lettera
 *               esca dal suo insieme. Un \mathbf{assume} falso ferma
 *               l'esecuzione, e un'esecuzione ferma non promette nulla.
 *   FALSO       c'è un ingresso, scritto nel verdetto, da cui l'esecuzione
 *               finisce con Q falsa, o fallisce un'asserzione, o porta una
 *               lettera fuori dal suo insieme.
 *   RISOLTO     (solo per una richiesta) la risposta, scritta come la
 *               scriverebbe un libro, è equivalente alla condizione
 *               calcolata, e Quaerens Math lo ha dimostrato con certificati
 *               accettati.
 *   NON DIMOSTRATO  una condizione non è dimostrata e nessun ingresso
 *               trovato smentisce la tripla: di solito un invariante o una
 *               misura troppo deboli. Il motivo nomina la condizione e, se
 *               Quaerens Math la trova falsa, lo stato che l'invariante
 *               lascia passare, ricontrollato con il conto esatto. Per una
 *               richiesta: la risposta non c'è, o non è dimostrata
 *               equivalente, e la condizione calcolata non si presenta mai
 *               al suo posto.
 *   NON SUPPORTATO  la voce non è scritta nella notazione, o chiede ciò che
 *               il motore non calcola (la condizione di un ciclo).
 *
 * PERCHÉ COSÌ
 *
 * Il motore dei programmi non dimostra nulla da sé: calcola enunciati e li
 * passa a chi li sa dimostrare, così ogni passo di aritmetica ha lo stesso
 * verificatore delle dimostrazioni di matematica. Ciò che fa da sé, la
 * sostituzione e i connettivi, è poco e si ricontrolla rileggendo. Anche
 * la semplificazione delle risposte (capitolo C10) non dimostra nulla: è
 * una proposta, che vale solo quando Quaerens Math ne dimostra
 * l'equivalenza.
 * L'esecuzione invece è sua, perché è l'altra metà del controllo: un
 * conto diverso dalle condizioni di verifica, che le può smentire.
 *
 * COMPILAZIONE
 *
 * Un solo comando, come per Quaerens Math:
 *
 *     cc -std=c11 -O2 -o quaerens-cs cs.c
 *
 * Questo file include main.c, che include il resto (capitolo C1). Nei test
 * main.c c'è già, e cs.c lo riconosce dalla macro QUAERENS_MATH.
 */

/* Indice
 *
 *   C1.  Quaerens Math come libreria
 *   C2.  La memoria
 *   C3.  Gli alberi: espressioni, condizioni, comandi
 *   C4.  La lettura della notazione
 *   C5.  La scrittura in LaTeX
 *   C6.  L'esecuzione
 *   C7.  Le condizioni di verifica
 *   C8.  La dimostrazione delle condizioni
 *   C9.  Il verdetto
 *   C10. Le richieste: le condizioni come risposte
 *   C11. La decisione di una voce
 *   C12. Il resoconto e main()
 */

/* =============================================================================
 * C1. QUAERENS MATH COME LIBRERIA
 * ============================================================================
 *
 * Di main.c questo file usa: prove() e il suo Verdict, per dimostrare le
 * condizioni di verifica; engine_init() e unjustified_steps; read_file(),
 * next_item(), item_content() e tex_find() di parser.c, per leggere i file
 * dei test; i Frac di core.c, per eseguire i programmi con interi esatti,
 * e failure, dove core.c annota un conto andato oltre i limiti. Il main()
 * di main.c cambia nome: il programma è questo.
 */

#ifndef QUAERENS_MATH
#define main quaerens_math_main
#include "main.c"
#undef main
#endif

/* I limiti. Un programma che li supera non è deciso: la risposta lo dice. */
#define CS_LETTERS 52           /* lettere dichiarate in una tripla */
#define CS_GOALS 256            /* condizioni di verifica, dopo la divisione */
#define CS_RUN_STEPS 10000      /* comandi eseguiti, al più, in un'esecuzione */
#define CS_WINDOW_INPUTS 4096   /* ingressi piccoli provati, al più */
#define CS_WINDOW_STEPS 2000000 /* comandi eseguiti, al più, su tutti gli ingressi piccoli */
#define CS_EXPONENT 4096        /* esponente più grande che l'esecuzione calcola */

/* =============================================================================
 * C2. LA MEMORIA
 * ============================================================================
 *
 * Gli alberi di una tripla vivono qui, non nell'arena di main.c: prove()
 * svuota l'arena a ogni enunciato, e le condizioni si dimostrano una dopo
 * l'altra con gli alberi ancora in uso. La memoria è un elenco di blocchi
 * presi con malloc(), che si liberano tutti insieme quando comincia la
 * tripla successiva (cs_pool_clear()).
 *
 * Se malloc() fallisce, cs_alloc() dà un blocco di riserva azzerato e
 * annota il guasto: chi costruisce un albero non deve controllare ogni
 * nodo, e chi decide guarda cs_out_of_memory prima di fidarsi del
 * risultato.
 */

/* Un blocco della memoria: next il blocco preso prima, used i byte usati
 * di size; i dati seguono, allineati come vuole qualunque tipo. */
typedef struct CsBlock {
    struct CsBlock *next;
    size_t used, size;
    max_align_t data[];
} CsBlock;

static CsBlock *cs_blocks;    /* l'ultimo blocco preso, o NULL */
static int cs_out_of_memory;  /* 1 se una richiesta non è stata soddisfatta */

/* Ritorna bytes byte azzerati, validi fino a cs_pool_clear(). Se la memoria
 * manca annota cs_out_of_memory e ritorna un blocco di riserva, comune a
 * tutti, se bytes ci sta, altrimenti NULL. */
static void *cs_alloc(size_t bytes) {
    static max_align_t spare[16];
    bytes = (bytes + sizeof(max_align_t) - 1) / sizeof(max_align_t) * sizeof(max_align_t);
    if (!cs_blocks || cs_blocks->size - cs_blocks->used < bytes) {
        size_t size = bytes > 65536 ? bytes : 65536;
        CsBlock *block = malloc(sizeof *block + size);
        if (!block) {
            cs_out_of_memory = 1;
            memset(spare, 0, sizeof spare);
            return bytes <= sizeof spare ? (void *)spare : NULL;
        }
        block->next = cs_blocks;
        block->used = 0;
        block->size = size;
        cs_blocks = block;
    }
    void *p = (char *)cs_blocks->data + cs_blocks->used;
    cs_blocks->used += bytes;
    memset(p, 0, bytes);
    return p;
}

/* Ritorna una copia dei length byte di text, terminata da zero, o "" se la
 * memoria manca. */
static const char *cs_copy(const char *text, size_t length) {
    char *copy = cs_alloc(length + 1);
    if (!copy) return "";
    memcpy(copy, text, length);
    copy[length] = 0;
    return copy;
}

/* Libera tutti i blocchi: gli alberi e i testi della tripla precedente non
 * valgono più. */
static void cs_pool_clear(void) {
    while (cs_blocks) {
        CsBlock *next = cs_blocks->next;
        free(cs_blocks);
        cs_blocks = next;
    }
    cs_out_of_memory = 0;
}

/* =============================================================================
 * C3. GLI ALBERI: ESPRESSIONI, CONDIZIONI, COMANDI
 * ============================================================================
 *
 * Gli alberi non si modificano mai dopo la costruzione: una sostituzione ne
 * costruisce uno nuovo, che condivide le parti rimaste uguali. Si
 * costruiscono solo con le funzioni di questo capitolo, che semplificano
 * poco e sempre allo stesso modo:
 *
 *   - un'operazione tra due costanti diventa la costante (2 + 3 diventa 5,
 *     1 \ge 1 diventa vero); una costante negativa è l'opposto di un
 *     numero, -(5);
 *   - a + (-b) diventa a - b, a - (-b) diventa a + b;
 *   - vero e falso spariscono dai connettivi: P \land vero è P, falso
 *     \implies P è vero, P \implies falso è \lnot P;
 *   - la negazione entra nei confronti (non x < n è x \ge n) e nei
 *     connettivi con le leggi di De Morgan, quindi un albero costruito non
 *     ha mai una negazione.
 *
 * Nient'altro: x + 0 resta x + 0. Le condizioni di verifica restano così
 * vicine al programma, e chi le legge riconosce gli assegnamenti; il resto
 * lo semplifica Quaerens Math, che lo deve dimostrare.
 *
 * Le costanti si scrivono in cifre decimali, non come Frac: un Frac grande
 * vive nella memoria dei numeri grandi di core.c, che prove() svuota a ogni
 * enunciato. Il conto di una costante si fa al momento, con i Frac, e il
 * risultato torna subito in cifre.
 */

/* Il tipo di un nodo di espressione. CS_DIV e CS_MOD sono il quoziente e
 * il resto della divisione euclidea, CS_XOR lo xor bit per bit (9l di
 * parser.c, frac_euclid() e frac_xor() di core.c).
 *
 * Warning: se aggiungi un tipo, aggiorna anche cs_put_expr(), cs_run_value(),
 * cs_expr_fold() e cs_def_expr(). */
typedef enum { CS_NUM, CS_VAR, CS_ADD, CS_SUB, CS_MUL, CS_NEG, CS_POW, CS_DIV, CS_MOD, CS_XOR } CsExprKind;

/* Un'espressione intera: un numero, una lettera, un'operazione.
 * E_NUM: digits sono le cifre, senza segno (un numero negativo è un E_NEG
 * di un E_NUM). E_VAR: letter è la lettera. E_ADD, E_SUB, E_MUL, E_DIV,
 * E_MOD, E_XOR: a e b sono gli operandi. E_NEG: a è l'operando. E_POW: a è
 * la base, b un E_NUM con l'esponente. I nodi stanno nella memoria del
 * capitolo C2. */
typedef struct CsExpr {
    CsExprKind kind;
    const char *digits;
    int letter;
    const struct CsExpr *a, *b;
} CsExpr;

/* Il tipo di un nodo di condizione. Non c'è la negazione: la costruzione la
 * porta dentro i confronti (vedi in testa). */
typedef enum { CS_TRUE, CS_FALSE, CS_CMP, CS_AND, CS_OR, CS_IMPLIES } CsCondKind;

/* Il confronto di un nodo C_CMP, come è scritto. */
typedef enum { CS_EQ, CS_NE, CS_LT, CS_LE, CS_GT, CS_GE } CsRelation;

/* Una condizione: vero, falso, un confronto left relation right, o un
 * connettivo con gli operandi a e b. */
typedef struct CsCond {
    CsCondKind kind;
    CsRelation relation;
    const CsExpr *left, *right;
    const struct CsCond *a, *b;
} CsCond;

/* Il tipo di un comando.
 *
 * Warning: se aggiungi un tipo, aggiorna anche cs_run(), cs_pre(), cs_vc(),
 * cs_assigned() e cs_sp(). */
typedef enum { CS_SKIP, CS_ASSIGN, CS_SEQ, CS_IF, CS_WHILE, CS_ASSERT, CS_ASSUME, CS_DECLARE } CsCommandKind;

/* Le lettere assegnate insieme, al più, da un assegnamento simultaneo. */
#define CS_SIMULTANEOUS 8

/* Un comando.
 *   CS_ASSIGN  letters[0], ..., letters[count - 1] := values[0], ...,
 *             values[count - 1]: tutti i valori si calcolano prima, poi si
 *             assegnano; le lettere sono diverse. count è 1 per x := e;
 *   CS_SEQ     first; second;
 *   CS_IF      \mathbf{if} test \mathbf{then} first \mathbf{else} second
 *             (second è \mathbf{skip} se il ramo non è scritto);
 *   CS_WHILE   \mathbf{while} test \mathbf{invariant} invariant
 *             \mathbf{decreases} measure \mathbf{do} first \mathbf{od}:
 *             invariant è vero se non è scritto, measure NULL; number è il
 *             numero del ciclo nell'ordine di scrittura, da 1;
 *   CS_ASSERT, CS_ASSUME  la condizione test;
 *   CS_DECLARE \mathbf{var}\ letters[0]: la lettera prende un valore
 *             qualsiasi del suo insieme; letters[1] è la sua lettera nuova,
 *             che nelle condizioni sta per quel valore (capitolo C7). */
typedef struct CsCommand {
    CsCommandKind kind;
    int count;
    int letters[CS_SIMULTANEOUS];
    const CsExpr *values[CS_SIMULTANEOUS];
    const CsCond *test, *invariant;
    const CsExpr *measure;
    const struct CsCommand *first, *second;
    int number;
} CsCommand;

/* L'insieme di una lettera: gli interi, i naturali da 0, i naturali da 1
 * (come in Quaerens Math, \mathbb{N} comincia da 1). */
typedef enum { CS_INT, CS_NAT0, CS_NAT } CsDomain;

/* Una tripla letta: le lettere dichiarate dal \forall, nell'ordine, con il
 * loro insieme; index[c] è il posto della lettera c in letter[], o -1.
 * total è 1 per le parentesi quadre; loops i cicli, numerati da 1 nel
 * comando. pre, body e post appartengono alla memoria del capitolo C2.
 * ghost[k - 1], con le parentesi quadre, è la lettera fantasma del ciclo k:
 * una lettera non dichiarata, diversa per ogni ciclo, che fa da valore
 * della misura all'inizio di un giro (capitolo C7); 0 senza le quadre.
 * extra[0..extras - 1] sono le altre lettere nuove, nell'insieme
 * extra_domain[]: quella di ogni \mathbf{var}\ x, nell'insieme di x, che
 * nelle condizioni sta per il valore qualsiasi che x prende lì, e quelle
 * che una richiesta usa per i valori di prima di un assegnamento (capitolo
 * C9). Tutte le lettere, dichiarate, fantasma e nuove, sono diverse.
 *
 * Una richiesta (capitolo C9) ha ask diverso da CS_ASK_NONE: allora la
 * condizione chiesta, scritta ?, è NULL (pre o post), e per
 * \operatorname{Def} il comando manca e la domanda è l'espressione
 * def_expr o la condizione def_cond. */
typedef enum { CS_ASK_NONE, CS_ASK_WP, CS_ASK_WLP, CS_ASK_SP, CS_ASK_DEF } CsAsk;
typedef struct {
    int letters;
    char letter[CS_LETTERS];
    CsDomain domain[CS_LETTERS];
    int index[128];
    int total, loops, extras;
    const CsCond *pre, *post;
    const CsCommand *body;
    char ghost[CS_LETTERS];
    char extra[CS_LETTERS];
    CsDomain extra_domain[CS_LETTERS];
    CsAsk ask;
    const CsExpr *def_expr;
    const CsCond *def_cond;
} CsTriple;

static const CsCond cs_cond_true = {CS_TRUE, CS_EQ, NULL, NULL, NULL, NULL};
static const CsCond cs_cond_false = {CS_FALSE, CS_EQ, NULL, NULL, NULL, NULL};

/* Ritorna un nodo di espressione nuovo. */
static const CsExpr *cs_expr_node(CsExprKind kind, const CsExpr *a, const CsExpr *b) {
    CsExpr *e = cs_alloc(sizeof *e);
    if (!e) return NULL;
    e->kind = kind;
    e->a = a;
    e->b = b;
    return e;
}

/* Ritorna il numero scritto con le length cifre di digits. */
static const CsExpr *cs_expr_number(const char *digits, size_t length) {
    while (length > 1 && *digits == '0') digits++, length--;
    CsExpr *e = (CsExpr *)cs_expr_node(CS_NUM, NULL, NULL);
    if (e) e->digits = cs_copy(digits, length);
    return e;
}

/* Ritorna la lettera letter. */
static const CsExpr *cs_expr_letter(int letter) {
    CsExpr *e = (CsExpr *)cs_expr_node(CS_VAR, NULL, NULL);
    if (e) e->letter = letter;
    return e;
}

/* Ritorna il Frac scritto dalle cifre decimali digits (regola di Horner).
 * Un numero oltre i limiti di core.c lo annota in failure. */
static Frac cs_frac_of_digits(const char *digits) {
    Frac v = frac_int(0), ten = frac_int(10);
    for (const char *p = digits; *p && !failure; p++) v = frac_add(frac_mul(v, ten), frac_int(*p - '0'));
    return v;
}

/* Se e è una costante, un numero o l'opposto di un numero, ne mette il
 * valore in *value e ritorna 1. */
static int cs_expr_constant(const CsExpr *e, Frac *value) {
    int negative = e->kind == CS_NEG;
    if (negative) e = e->a;
    if (e->kind != CS_NUM) return 0;
    *value = cs_frac_of_digits(e->digits);
    if (negative) *value = frac_neg(*value);
    return !failure;
}

/* Ritorna la costante intera v: il numero, o l'opposto del numero. */
static const CsExpr *cs_expr_of_frac(Frac v) {
    char digits[FRAC_DIGITS];
    frac_digits(v, FRAC_SIZE, digits);
    const CsExpr *number = cs_expr_number(digits, strlen(digits));
    return frac_sign(v) < 0 ? cs_expr_node(CS_NEG, number, NULL) : number;
}

/* Il conto di una costante: se a (e b, se c'è) sono costanti, mette in
 * *out il risultato di kind e ritorna 1. Un conto oltre i limiti di core.c
 * non si fa: l'errore si toglie e il nodo resta com'è. */
static int cs_expr_fold(CsExprKind kind, const CsExpr *a, const CsExpr *b, const CsExpr **out) {
    Frac x, y;
    if (failure || !cs_expr_constant(a, &x) || (b && !cs_expr_constant(b, &y))) {
        failure = NULL;
        return 0;
    }
    Frac r = x;
    switch (kind) {
    case CS_ADD: r = frac_add(x, y); break;
    case CS_SUB: r = frac_add(x, frac_neg(y)); break;
    case CS_MUL: r = frac_mul(x, y); break;
    case CS_NEG: r = frac_neg(x); break;
    case CS_POW: {
        long long n = frac_is_int(y) && frac_sign(y) >= 0 && frac_cmp(y, frac_int(64)) <= 0 ? frac_floor(y) : -1;
        if (n < 0) return 0;
        r = frac_int(1);
        for (long long i = 0; i < n && !failure; i++) r = frac_mul(r, x);
        break;
    }
    case CS_DIV: case CS_MOD: {
        /* Un divisore zero non si piega: il nodo resta, perché in un
         * comando la divisione per zero fa fallire l'esecuzione e chiede la
         * sua condizione (capitolo C7), che il valore piegato perderebbe. */
        Frac q, rest;
        if (frac_is_zero(y) || !frac_euclid(x, y, &q, &rest)) return 0;
        r = kind == CS_DIV ? q : rest;
        break;
    }
    case CS_XOR:
        if (!frac_xor(x, y, &r)) return 0;
        break;
    default: return 0;
    }
    if (failure) {
        failure = NULL;
        return 0;
    }
    *out = cs_expr_of_frac(r);
    return 1;
}

/* Ritorna l'opposto di a: un numero si piega, -(-a) è a. */
static const CsExpr *cs_expr_neg(const CsExpr *a) {
    if (a->kind == CS_NEG) return a->a;
    const CsExpr *folded;
    if (a->kind != CS_NUM && cs_expr_fold(CS_NEG, a, NULL, &folded)) return folded;
    return cs_expr_node(CS_NEG, a, NULL);
}

/* Ritorna l'operazione binaria kind (E_ADD, E_SUB, E_MUL, E_POW) tra a e
 * b, con le regole della testa del capitolo. */
static const CsExpr *cs_expr_binary(CsExprKind kind, const CsExpr *a, const CsExpr *b) {
    const CsExpr *folded;
    if (cs_expr_fold(kind, a, b, &folded)) return folded;
    if ((kind == CS_ADD || kind == CS_SUB) && b->kind == CS_NEG) return cs_expr_binary(kind == CS_ADD ? CS_SUB : CS_ADD, a, b->a);
    return cs_expr_node(kind, a, b);
}

/* Ritorna 1 se a e b sono lo stesso albero. */
static int cs_expr_same(const CsExpr *a, const CsExpr *b) {
    if (a == b) return 1;
    if (a->kind != b->kind) return 0;
    switch (a->kind) {
    case CS_NUM: return strcmp(a->digits, b->digits) == 0;
    case CS_VAR: return a->letter == b->letter;
    case CS_NEG: return cs_expr_same(a->a, b->a);
    default: return cs_expr_same(a->a, b->a) && cs_expr_same(a->b, b->b);
    }
}

/* Ritorna e con le count lettere letters[] sostituite, tutte insieme, da
 * values[]: la sostituzione simultanea, in cui un valore non viene a sua
 * volta sostituito. */
static const CsExpr *cs_expr_subst(const CsExpr *e, int count, const int *letters, const CsExpr *const *values) {
    switch (e->kind) {
    case CS_NUM: return e;
    case CS_VAR:
        for (int i = 0; i < count; i++)
            if (e->letter == letters[i]) return values[i];
        return e;
    case CS_NEG: {
        const CsExpr *a = cs_expr_subst(e->a, count, letters, values);
        return a == e->a ? e : cs_expr_neg(a);
    }
    default: {
        const CsExpr *a = cs_expr_subst(e->a, count, letters, values), *b = cs_expr_subst(e->b, count, letters, values);
        return a == e->a && b == e->b ? e : cs_expr_binary(e->kind, a, b);
    }
    }
}

/* Ritorna il confronto a relation b; tra due costanti, vero o falso. */
static const CsCond *cs_cond_compare(CsRelation relation, const CsExpr *a, const CsExpr *b) {
    Frac x, y;
    if (!failure && cs_expr_constant(a, &x) && cs_expr_constant(b, &y)) {
        int side = frac_cmp(x, y);
        static const int holds[6][3] = {{0, 1, 0}, {1, 0, 1}, {1, 0, 0}, {1, 1, 0}, {0, 0, 1}, {0, 1, 1}};
        if (!failure) return holds[relation][side + 1] ? &cs_cond_true : &cs_cond_false;
    }
    failure = NULL;
    CsCond *c = cs_alloc(sizeof *c);
    if (!c) return &cs_cond_false;
    c->kind = CS_CMP;
    c->relation = relation;
    c->left = a;
    c->right = b;
    return c;
}

/* Ritorna il connettivo kind tra a e b, senza semplificare. */
static const CsCond *cs_cond_node(CsCondKind kind, const CsCond *a, const CsCond *b) {
    CsCond *c = cs_alloc(sizeof *c);
    if (!c) return &cs_cond_false;
    c->kind = kind;
    c->a = a;
    c->b = b;
    return c;
}

/* Ritorna la negazione di c, portata dentro (vedi in testa). */
static const CsCond *cs_cond_not(const CsCond *c) {
    static const CsRelation opposite[] = {[CS_EQ] = CS_NE, [CS_NE] = CS_EQ, [CS_LT] = CS_GE, [CS_LE] = CS_GT, [CS_GT] = CS_LE, [CS_GE] = CS_LT};
    switch (c->kind) {
    case CS_TRUE: return &cs_cond_false;
    case CS_FALSE: return &cs_cond_true;
    case CS_CMP: return cs_cond_compare(opposite[c->relation], c->left, c->right);
    case CS_AND: return cs_cond_node(CS_OR, cs_cond_not(c->a), cs_cond_not(c->b));
    case CS_OR: return cs_cond_node(CS_AND, cs_cond_not(c->a), cs_cond_not(c->b));
    case CS_IMPLIES: return cs_cond_node(CS_AND, c->a, cs_cond_not(c->b));
    }
    return c;
}

/* Ritorna a \land b. */
static const CsCond *cs_cond_and(const CsCond *a, const CsCond *b) {
    if (a->kind == CS_FALSE || b->kind == CS_FALSE) return &cs_cond_false;
    if (a->kind == CS_TRUE) return b;
    if (b->kind == CS_TRUE) return a;
    return cs_cond_node(CS_AND, a, b);
}

/* Ritorna a \lor b. */
static const CsCond *cs_cond_or(const CsCond *a, const CsCond *b) {
    if (a->kind == CS_TRUE || b->kind == CS_TRUE) return &cs_cond_true;
    if (a->kind == CS_FALSE) return b;
    if (b->kind == CS_FALSE) return a;
    return cs_cond_node(CS_OR, a, b);
}

/* Ritorna a \implies b. */
static const CsCond *cs_cond_implies(const CsCond *a, const CsCond *b) {
    if (a->kind == CS_FALSE || b->kind == CS_TRUE) return &cs_cond_true;
    if (a->kind == CS_TRUE) return b;
    if (b->kind == CS_FALSE) return cs_cond_not(a);
    return cs_cond_node(CS_IMPLIES, a, b);
}

/* Ritorna c con le count lettere letters[] sostituite, tutte insieme, da
 * values[], ricostruita con le regole della testa: una sostituzione può
 * rendere vero un confronto. */
static const CsCond *cs_cond_subst(const CsCond *c, int count, const int *letters, const CsExpr *const *values) {
    switch (c->kind) {
    case CS_TRUE: case CS_FALSE: return c;
    case CS_CMP: {
        const CsExpr *a = cs_expr_subst(c->left, count, letters, values), *b = cs_expr_subst(c->right, count, letters, values);
        return a == c->left && b == c->right ? c : cs_cond_compare(c->relation, a, b);
    }
    default: {
        const CsCond *a = cs_cond_subst(c->a, count, letters, values), *b = cs_cond_subst(c->b, count, letters, values);
        if (a == c->a && b == c->b) return c;
        return c->kind == CS_AND ? cs_cond_and(a, b) : c->kind == CS_OR ? cs_cond_or(a, b) : cs_cond_implies(a, b);
    }
    }
}

/* Ritorna 1 se a e b sono lo stesso albero. */
static int cs_cond_same(const CsCond *a, const CsCond *b) {
    if (a == b) return 1;
    if (a->kind != b->kind) return 0;
    if (a->kind == CS_TRUE || a->kind == CS_FALSE) return 1;
    if (a->kind == CS_CMP) return a->relation == b->relation && cs_expr_same(a->left, b->left) && cs_expr_same(a->right, b->right);
    return cs_cond_same(a->a, b->a) && cs_cond_same(a->b, b->b);
}

/* Ritorna c con la sola lettera letter sostituita da value. */
static const CsCond *cs_cond_subst1(const CsCond *c, int letter, const CsExpr *value) {
    return cs_cond_subst(c, 1, &letter, &value);
}

/* Segna in used[] le lettere di e, e di c. */
static void cs_expr_letters(const CsExpr *e, char *used) {
    if (e->kind == CS_VAR) used[e->letter] = 1;
    else if (e->kind != CS_NUM) {
        cs_expr_letters(e->a, used);
        if (e->kind != CS_NEG && e->kind != CS_POW) cs_expr_letters(e->b, used);
    }
}
static void cs_cond_letters(const CsCond *c, char *used) {
    if (c->kind == CS_CMP) {
        cs_expr_letters(c->left, used);
        cs_expr_letters(c->right, used);
    } else if (c->kind != CS_TRUE && c->kind != CS_FALSE) {
        cs_cond_letters(c->a, used);
        cs_cond_letters(c->b, used);
    }
}

/* Ritorna un comando nuovo del tipo kind. */
static CsCommand *cs_command_node(CsCommandKind kind) {
    static CsCommand spare;
    CsCommand *c = cs_alloc(sizeof *c);
    if (!c) c = &spare;
    c->kind = kind;
    c->invariant = &cs_cond_true;
    return c;
}

/* =============================================================================
 * C4. LA LETTURA DELLA NOTAZIONE
 * ============================================================================
 *
 * La grammatica, in ordine dall'alto (vedi anche INSTRUCTION.md):
 *
 *   tripla      := prefisso apre condizione chiude comando apre condizione chiude
 *                | prefisso \operatorname{Def}( condizione | espressione )
 *   prefisso    := (\forall lettera, ..., lettera \in insieme)+
 *   insieme     := \mathbb{Z} | \mathbb{N}_{0} | \mathbb{N}
 *   apre/chiude := \{ \} per la correttezza parziale, [ ] per quella totale,
 *                  le stesse per le due condizioni
 *   comando     := semplice (; semplice)*
 *   semplice    := \mathbf{skip}
 *                | lettera, ..., lettera := espressione, ..., espressione
 *                | \mathbf{var} lettera [:= espressione]
 *                | \mathbf{if} condizione \mathbf{then} comando
 *                  [\mathbf{else} comando] \mathbf{fi}
 *                | \mathbf{while} condizione [\mathbf{invariant} condizione]
 *                  [\mathbf{decreases} espressione] \mathbf{do} comando \mathbf{od}
 *                | \mathbf{assert} condizione | \mathbf{assume} condizione
 *   condizione  := disgiunzione [\implies condizione]
 *   disgiunzione:= congiunzione (\lor congiunzione)*
 *   congiunzione:= unaria (\land unaria)*
 *   unaria      := \lnot unaria | \mathbf{true} | \mathbf{false}
 *                | ( condizione ) | confronto
 *   confronto   := espressione relazione espressione (relazione espressione)*
 *   espressione := [-] termine ((+ | -) termine)*
 *                | fattore (\operatorname{xor} fattore)+
 *   termine     := fattore ([\cdot | \operatorname{div} | \bmod] fattore)*
 *   fattore     := atomo [^{cifre}]
 *   atomo       := cifre | lettera | ( espressione )
 *
 * Le richieste (capitolo C10) scrivono ? al posto della condizione chiesta:
 * [?] C [Q] la precondizione più debole, \{?\} C \{Q\} quella liberale,
 * \{P\} C \{?\} la postcondizione più forte.
 *
 * Quoziente, resto e xor si leggono come in Quaerens Math (9l di
 * parser.c): \operatorname{div} e \bmod legano come \cdot, da sinistra,
 * e un segno davanti vale per tutto il termine, -7 \bmod 2 = -(7 \bmod 2);
 * \operatorname{xor} lega meno di tutto e solo tra fattori: accanto a lui
 * somme, prodotti e segni vanno tra parentesi. Così il testo di una
 * condizione si legge allo stesso modo nei due lettori.
 *
 * Un prodotto si scrive anche accostando i fattori, 2x, qy, i(i - 1), ma un
 * numero dopo un fattore vuole \cdot: x2 non si legge. Una catena di
 * confronti, 0 \le i \le n, è la congiunzione dei confronti vicini. Una
 * parentesi tonda dove comincia una condizione può aprire una condizione o
 * un'espressione, (x + 1) \le y: si prova la condizione, e se dopo la
 * parentesi chiusa viene un'operazione o una relazione si torna indietro e
 * si legge un confronto.
 *
 * Le lettere sono una sola lettera latina, dichiarata nel prefisso; e no,
 * perché in Quaerens Math è il numero di Nepero. Gli spazi di LaTeX (\ ,
 * \, \; \quad ...), \left e \right non contano.
 *
 * Il primo errore ferma la lettura: il motivo, in inglese, va nel verdetto.
 */

/* Ritorna la prima lettera libera della tripla t, non dichiarata, non
 * fantasma e non nuova, nell'ordine di un alfabeto senza e, i, n (il
 * numero di Nepero, l'unità immaginaria e la lettera delle induzioni di
 * Quaerens Math), o 0 se non ce ne sono. */
static int cs_free_letter(const CsTriple *t) {
    for (const char *p = "abcdfghjklmopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"; *p; p++) {
        int taken = t->index[(unsigned char)*p] >= 0;
        for (int k = 0; k < t->loops && !taken; k++) taken = t->ghost[k] == *p;
        for (int k = 0; k < t->extras && !taken; k++) taken = t->extra[k] == *p;
        if (!taken) return *p;
    }
    return 0;
}

/* Prende una lettera libera come lettera nuova nell'insieme d e la
 * ritorna; 0 se non ce ne sono. */
static int cs_new_letter(CsTriple *t, CsDomain d) {
    int letter = cs_free_letter(t);
    if (!letter || t->extras == CS_LETTERS) return 0;
    t->extra_domain[t->extras] = d;
    t->extra[t->extras++] = (char)letter;
    return letter;
}

/* Lo stato della lettura: p dove si legge, end dove finisce il testo,
 * problem il primo errore (NULL se non ce ne sono), triple le lettere
 * dichiarate e i cicli contati. */
typedef struct {
    const char *p, *end;
    const char *problem;
    CsTriple *triple;
} CsReader;

/* Il testo dei motivi composti, valido fino al motivo successivo. */
static char cs_problem_text[512];

/* Annota il primo errore, con il pezzo di testo dove la lettura si è
 * fermata. format contiene un solo %s, per quel pezzo. */
static void cs_read_fail(CsReader *r, const char *format) {
    if (r->problem) return;
    char near[40];
    size_t length = (size_t)(r->end - r->p);
    if (length > sizeof near - 1) length = sizeof near - 1;
    memcpy(near, r->p, length);
    near[length] = 0;
    snprintf(cs_problem_text, sizeof cs_problem_text, format, length ? near : "the end of the text");
    r->problem = cs_problem_text;
}

/* Salta gli spazi, i comandi di spazio di LaTeX e \left, \right. */
static void cs_read_space(CsReader *r) {
    static const char *const spaces[] = {"\\qquad", "\\quad", "\\left", "\\right", "\\displaystyle", "\\ ", "\\,", "\\;", "\\:", "\\!", "~"};
    for (int moved = 1; moved;) {
        moved = 0;
        while (r->p < r->end && isspace((unsigned char)*r->p)) r->p++, moved = 1;
        for (size_t i = 0; i < sizeof spaces / sizeof *spaces; i++) {
            size_t n = strlen(spaces[i]);
            if ((size_t)(r->end - r->p) >= n && memcmp(r->p, spaces[i], n) == 0 &&
                (!isalpha((unsigned char)spaces[i][n - 1]) || r->p + n == r->end || !isalpha((unsigned char)r->p[n]))) {
                r->p += n;
                moved = 1;
            }
        }
    }
}

/* Se dopo gli spazi viene word, la salta e ritorna 1. Una parola che finisce
 * con una lettera non può continuare con un'altra lettera: \le non è
 * l'inizio di \left. */
static int cs_read_accept(CsReader *r, const char *word) {
    cs_read_space(r);
    size_t n = strlen(word);
    if ((size_t)(r->end - r->p) < n || memcmp(r->p, word, n) != 0) return 0;
    if (isalpha((unsigned char)word[n - 1]) && r->p + n < r->end && isalpha((unsigned char)r->p[n])) return 0;
    r->p += n;
    return 1;
}

/* Come cs_read_accept(), ma la parola deve esserci: altrimenti annota format. */
static void cs_read_expect(CsReader *r, const char *word, const char *format) {
    if (!cs_read_accept(r, word)) cs_read_fail(r, format);
}

/* Ritorna 1 se dopo gli spazi viene una lettera latina (non un comando). */
static int cs_read_at_letter(CsReader *r) {
    cs_read_space(r);
    return r->p < r->end && isalpha((unsigned char)*r->p) && *r->p > 0;
}

/* Legge una lettera dichiarata e la ritorna; 0 con l'errore annotato. */
static int cs_read_letter(CsReader *r) {
    if (!cs_read_at_letter(r)) {
        cs_read_fail(r, "a letter was expected at %s");
        return 0;
    }
    int letter = (unsigned char)*r->p;
    if (r->triple->index[letter] < 0) {
        snprintf(cs_problem_text, sizeof cs_problem_text, "the letter %c is not declared by the \\forall in front of the triple", letter);
        if (!r->problem) r->problem = cs_problem_text;
        return 0;
    }
    r->p++;
    return letter;
}

/* Le funzioni di questo capitolo si chiamano a vicenda (una condizione tra
 * parentesi dentro un'unaria, un'espressione tra parentesi dentro un
 * atomo): servono le dichiarazioni in avanti. */
static const CsExpr *cs_read_expression(CsReader *r);
static const CsCond *cs_read_condition(CsReader *r);
static const CsCommand *cs_read_command(CsReader *r);

/* atomo := cifre | lettera | ( espressione ) */
static const CsExpr *cs_read_atom(CsReader *r) {
    cs_read_space(r);
    if (r->p < r->end && isdigit((unsigned char)*r->p)) {
        const char *start = r->p;
        while (r->p < r->end && isdigit((unsigned char)*r->p)) r->p++;
        return cs_expr_number(start, (size_t)(r->p - start));
    }
    if (cs_read_accept(r, "(")) {
        const CsExpr *e = cs_read_expression(r);
        cs_read_expect(r, ")", "a closing parenthesis was expected at %s");
        return e;
    }
    if (cs_read_at_letter(r)) {
        int letter = cs_read_letter(r);
        return letter ? cs_expr_letter(letter) : cs_expr_number("0", 1);
    }
    cs_read_fail(r, "an expression was expected at %s");
    return cs_expr_number("0", 1);
}

/* fattore := atomo [^{cifre}] */
static const CsExpr *cs_read_factor(CsReader *r) {
    const CsExpr *base = cs_read_atom(r);
    if (!cs_read_accept(r, "^")) return base;
    int braces = cs_read_accept(r, "{");
    cs_read_space(r);
    const char *start = r->p;
    while (r->p < r->end && isdigit((unsigned char)*r->p) && (braces || r->p == start)) r->p++;

    /* Le cifre si contano prima della graffa che chiude: dopo, r->p è
     * oltre la graffa, che finirebbe tra le cifre. */
    size_t digits = (size_t)(r->p - start);
    if (!digits) cs_read_fail(r, "an exponent made of digits was expected at %s");
    if (braces) cs_read_expect(r, "}", "the exponent is not closed by } at %s");
    return cs_expr_binary(CS_POW, base, digits ? cs_expr_number(start, digits) : cs_expr_number("1", 1));
}

/* termine := fattore ([\cdot | \operatorname{div} | \bmod] fattore)*:
 * senza \cdot, il fattore dopo deve cominciare con una lettera o con una
 * parentesi. */
static const CsExpr *cs_read_term(CsReader *r) {
    const CsExpr *e = cs_read_factor(r);
    for (;;) {
        if (cs_read_accept(r, "\\cdot")) {
            e = cs_expr_binary(CS_MUL, e, cs_read_factor(r));
            continue;
        }
        if (cs_read_accept(r, "\\operatorname{div}")) {
            e = cs_expr_binary(CS_DIV, e, cs_read_factor(r));
            continue;
        }
        if (cs_read_accept(r, "\\bmod")) {
            e = cs_expr_binary(CS_MOD, e, cs_read_factor(r));
            continue;
        }
        cs_read_space(r);
        if (r->problem || r->p >= r->end || !(*r->p == '(' || cs_read_at_letter(r))) return e;
        e = cs_expr_binary(CS_MUL, e, cs_read_factor(r));
    }
}

/* Una somma: [-] termine ((+ | -) termine)*. */
static const CsExpr *cs_read_sum(CsReader *r) {
    const CsExpr *e = cs_read_accept(r, "-") ? cs_expr_neg(cs_read_term(r)) : cs_read_term(r);
    for (;;) {
        if (cs_read_accept(r, "+")) e = cs_expr_binary(CS_ADD, e, cs_read_term(r));
        else if (cs_read_accept(r, "-")) e = cs_expr_binary(CS_SUB, e, cs_read_term(r));
        else return e;
    }
}

/* Legge una somma da r e annota l'errore se non era un fattore solo: lo
 * dice rileggendo lo stesso testo come fattore, su una copia, e guardando
 * se si ferma allo stesso punto. È l'operando di uno xor. */
static const CsExpr *cs_read_xor_operand(CsReader *r) {
    CsReader alone = *r;
    const CsExpr *e = cs_read_sum(r);
    cs_read_factor(&alone);
    if (!r->problem && alone.p != r->p) cs_read_fail(r, "next to \\operatorname{xor}, sums, products and signs must be in parentheses: %s");
    return e;
}

/* espressione := [-] termine ((+ | -) termine)* | fattore (\operatorname{xor} fattore)+ */
static const CsExpr *cs_read_expression(CsReader *r) {
    CsReader start = *r;
    const CsExpr *e = cs_read_sum(r);
    CsReader look = *r;
    if (r->problem || !cs_read_accept(&look, "\\operatorname{xor}")) return e;

    /* Una catena di xor: si rilegge il primo operando come tale. */
    *r = start;
    e = cs_read_xor_operand(r);
    while (!r->problem && cs_read_accept(r, "\\operatorname{xor}")) e = cs_expr_binary(CS_XOR, e, cs_read_xor_operand(r));
    return e;
}

/* Se dopo gli spazi viene una relazione, la salta, la mette in *relation e
 * ritorna 1. */
static int cs_read_relation(CsReader *r, CsRelation *relation) {
    static const struct { const char *word; CsRelation relation; } words[] = {
        {"\\neq", CS_NE}, {"\\ne", CS_NE}, {"\\leq", CS_LE}, {"\\le", CS_LE}, {"\\geq", CS_GE}, {"\\ge", CS_GE},
        {"=", CS_EQ}, {"<", CS_LT}, {">", CS_GT}};
    for (size_t i = 0; i < sizeof words / sizeof *words; i++)
        if (cs_read_accept(r, words[i].word)) {
            *relation = words[i].relation;
            return 1;
        }
    return 0;
}

/* confronto := espressione relazione espressione (relazione espressione)* */
static const CsCond *cs_read_comparison(CsReader *r) {
    const CsExpr *left = cs_read_expression(r);
    CsRelation relation;
    if (!cs_read_relation(r, &relation)) {
        cs_read_fail(r, "a comparison (=, \\ne, <, \\le, >, \\ge) was expected at %s");
        return &cs_cond_false;
    }
    const CsExpr *right = cs_read_expression(r);
    const CsCond *c = cs_cond_compare(relation, left, right);
    while (cs_read_relation(r, &relation)) {
        left = right;
        right = cs_read_expression(r);
        c = cs_cond_and(c, cs_cond_compare(relation, left, right));
    }
    return c;
}

/* Ritorna 1 se dopo gli spazi viene ciò che continua un'espressione o la
 * confronta: allora la parentesi appena chiusa era un'espressione. */
static int cs_read_continues_expression(CsReader *r) {
    CsRelation relation;
    CsReader look = *r;
    cs_read_space(&look);
    if (look.p < look.end && strchr("+-^(", *look.p)) return 1;
    return cs_read_at_letter(&look) || cs_read_accept(&look, "\\cdot") || cs_read_accept(&look, "\\operatorname") ||
           cs_read_accept(&look, "\\bmod") || cs_read_relation(&look, &relation);
}

/* unaria := \lnot unaria | \mathbf{true} | \mathbf{false} | ( condizione ) | confronto */
static const CsCond *cs_read_unary(CsReader *r) {
    if (cs_read_accept(r, "\\lnot") || cs_read_accept(r, "\\neg")) return cs_cond_not(cs_read_unary(r));
    if (cs_read_accept(r, "\\mathbf{true}")) return &cs_cond_true;
    if (cs_read_accept(r, "\\mathbf{false}")) return &cs_cond_false;
    cs_read_space(r);
    if (r->p < r->end && *r->p == '(') {
        CsReader saved = *r;
        r->p++;
        const CsCond *inner = cs_read_condition(r);
        if (!r->problem && cs_read_accept(r, ")") && !cs_read_continues_expression(r)) return inner;
        *r = saved;
    }
    return cs_read_comparison(r);
}

/* congiunzione, disgiunzione, condizione: \land lega più di \lor, che lega
 * più di \implies; \implies si raggruppa a destra. */
static const CsCond *cs_read_conjunction(CsReader *r) {
    const CsCond *c = cs_read_unary(r);
    while (cs_read_accept(r, "\\land") || cs_read_accept(r, "\\wedge")) c = cs_cond_and(c, cs_read_unary(r));
    return c;
}
static const CsCond *cs_read_disjunction(CsReader *r) {
    const CsCond *c = cs_read_conjunction(r);
    while (cs_read_accept(r, "\\lor") || cs_read_accept(r, "\\vee")) c = cs_cond_or(c, cs_read_conjunction(r));
    return c;
}
static const CsCond *cs_read_condition(CsReader *r) {
    const CsCond *c = cs_read_disjunction(r);
    if (cs_read_accept(r, "\\implies")) c = cs_cond_implies(c, cs_read_condition(r));
    return c;
}

/* semplice: uno dei comandi senza ; tra quelli della testa del capitolo. */
static const CsCommand *cs_read_simple(CsReader *r) {
    if (cs_read_accept(r, "\\mathbf{skip}")) return cs_command_node(CS_SKIP);
    if (cs_read_accept(r, "\\mathbf{if}")) {
        CsCommand *c = cs_command_node(CS_IF);
        c->test = cs_read_condition(r);
        cs_read_expect(r, "\\mathbf{then}", "\\mathbf{then} was expected at %s");
        c->first = cs_read_command(r);
        c->second = cs_read_accept(r, "\\mathbf{else}") ? cs_read_command(r) : cs_command_node(CS_SKIP);
        cs_read_expect(r, "\\mathbf{fi}", "the conditional is not closed by \\mathbf{fi}: found %s");
        return c;
    }
    if (cs_read_accept(r, "\\mathbf{while}")) {
        CsCommand *c = cs_command_node(CS_WHILE);
        c->number = ++r->triple->loops;
        c->test = cs_read_condition(r);
        if (cs_read_accept(r, "\\mathbf{invariant}")) c->invariant = cs_read_condition(r);
        if (cs_read_accept(r, "\\mathbf{decreases}")) c->measure = cs_read_expression(r);
        cs_read_expect(r, "\\mathbf{do}", "\\mathbf{do} was expected at %s");
        c->first = cs_read_command(r);
        cs_read_expect(r, "\\mathbf{od}", "the loop is not closed by \\mathbf{od}: found %s");
        return c;
    }
    if (cs_read_accept(r, "\\mathbf{assert}") || cs_read_accept(r, "\\mathbf{assume}")) {
        CsCommand *c = cs_command_node(r->p[-2] == 't' ? CS_ASSERT : CS_ASSUME);
        c->test = cs_read_condition(r);
        return c;
    }
    if (cs_read_accept(r, "\\mathbf{var}")) {
        /* \mathbf{var}\ x := e è \mathbf{var}\ x;\ x := e. */
        CsCommand *c = cs_command_node(CS_DECLARE);
        c->count = 1;
        c->letters[0] = cs_read_letter(r);
        if (!c->letters[0]) return c;
        c->letters[1] = cs_new_letter(r->triple, r->triple->domain[r->triple->index[c->letters[0]]]);
        if (!c->letters[1]) cs_read_fail(r, "there are more declarations than letters left undeclared, which name their values: %s");
        if (!cs_read_accept(r, ":=")) return c;
        CsCommand *assign = cs_command_node(CS_ASSIGN), *sequence = cs_command_node(CS_SEQ);
        assign->count = 1;
        assign->letters[0] = c->letters[0];
        assign->values[0] = cs_read_expression(r);
        sequence->first = c;
        sequence->second = assign;
        return sequence;
    }
    if (cs_read_at_letter(r)) {
        /* x, y := e, f: le lettere, diverse, poi tanti valori quante sono. */
        CsCommand *c = cs_command_node(CS_ASSIGN);
        do {
            int letter = cs_read_letter(r);
            for (int i = 0; i < c->count; i++)
                if (c->letters[i] == letter) cs_read_fail(r, "a letter is assigned twice in one simultaneous assignment: %s");
            if (c->count == CS_SIMULTANEOUS) cs_read_fail(r, "too many letters in one simultaneous assignment: %s");
            if (r->problem) return c;
            c->letters[c->count++] = letter;
        } while (cs_read_accept(r, ","));
        cs_read_expect(r, ":=", "an assignment := was expected at %s");
        for (int i = 0; i < c->count && !r->problem; i++) {
            if (i) cs_read_expect(r, ",", "a simultaneous assignment has as many values as letters: %s");
            c->values[i] = cs_read_expression(r);
        }
        return c;
    }
    cs_read_fail(r, "a command was expected at %s");
    return cs_command_node(CS_SKIP);
}

/* comando := semplice (; semplice)* */
static const CsCommand *cs_read_command(CsReader *r) {
    const CsCommand *c = cs_read_simple(r);
    while (!r->problem && cs_read_accept(r, ";")) {
        CsCommand *sequence = cs_command_node(CS_SEQ);
        sequence->first = c;
        sequence->second = cs_read_simple(r);
        c = sequence;
    }
    return c;
}

/* prefisso := (\forall lettera, ..., lettera \in insieme)+: le lettere
 * vanno in r->triple. Ritorna 1 se ce n'è almeno uno. */
static int cs_read_prefix(CsReader *r) {
    CsTriple *t = r->triple;
    if (!cs_read_accept(r, "\\forall")) {
        cs_read_fail(r, "a triple starts with \\forall, which declares its letters and their sets: found %s");
        return 0;
    }
    do {
        int first = t->letters;
        do {
            if (!cs_read_at_letter(r)) {
                cs_read_fail(r, "a letter was expected after \\forall at %s");
                return 0;
            }
            int letter = (unsigned char)*r->p++;
            if (letter == 'e') {
                cs_read_fail(r, "the letter e is Euler's number in Quaerens Math and cannot name a variable: %s");
                return 0;
            }
            if (t->index[letter] >= 0 || t->letters == CS_LETTERS) {
                cs_read_fail(r, "a letter is declared twice, or there are too many letters: %s");
                return 0;
            }
            t->index[letter] = t->letters;
            t->letter[t->letters++] = (char)letter;
        } while (cs_read_accept(r, ","));
        cs_read_expect(r, "\\in", "\\in was expected at %s");
        CsDomain domain = CS_INT;
        if (cs_read_accept(r, "\\mathbb{Z}")) domain = CS_INT;
        else if (cs_read_accept(r, "\\mathbb{N}_{0}") || cs_read_accept(r, "\\mathbb{N}_0")) domain = CS_NAT0;
        else if (cs_read_accept(r, "\\mathbb{N}")) domain = CS_NAT;
        else cs_read_fail(r, "the set of the letters is \\mathbb{Z}, \\mathbb{N}_{0} or \\mathbb{N}: found %s");
        for (int i = first; i < t->letters; i++) t->domain[i] = domain;
    } while (!r->problem && cs_read_accept(r, "\\forall"));
    return !r->problem;
}

/* Prepara la lettura di [text, end) con le lettere in *t, vuoto. */
static CsReader cs_read_start(const char *text, const char *end, CsTriple *t) {
    memset(t, 0, sizeof *t);
    for (int c = 0; c < 128; c++) t->index[c] = -1;
    return (CsReader){text, end, NULL, t};
}

/* Legge la tripla formula in *t, o la richiesta (capitolo C10): ? al
 * posto di una condizione, o \operatorname{Def}(\ldots) dopo il prefisso.
 * Ritorna NULL, o il motivo per cui non si legge. Con le quadre, le lettere fantasma delle misure sono le prime
 * libere dopo le lettere nuove dei \mathbf{var}, una per ciclo
 * nell'ordine dei cicli. */
static const char *cs_read_triple(const char *formula, CsTriple *t) {
    CsReader r = cs_read_start(formula, formula + strlen(formula), t);
    if (!cs_read_prefix(&r)) return r.problem;

    /* \operatorname{Def}: una condizione, o se non lo è un'espressione. */
    if (cs_read_accept(&r, "\\operatorname{Def}")) {
        t->ask = CS_ASK_DEF;
        cs_read_expect(&r, "(", "\\operatorname{Def} is followed by ( at %s");
        CsReader saved = r;
        t->def_cond = cs_read_condition(&r);
        if (r.problem || !cs_read_accept(&r, ")")) {
            r = saved;
            t->def_cond = NULL;
            t->def_expr = cs_read_expression(&r);
            cs_read_expect(&r, ")", "the argument of \\operatorname{Def} is not closed by ): found %s");
        }
        cs_read_space(&r);
        if (r.p < r.end) cs_read_fail(&r, "there is text after \\operatorname{Def}: %s");
        if (cs_out_of_memory && !r.problem) r.problem = OUT_OF_MEMORY;
        return r.problem;
    }

    int total = cs_read_accept(&r, "[");
    if (!total) cs_read_expect(&r, "\\{", "the precondition opens with \\{ (partial correctness) or [ (total correctness): found %s");
    t->total = total;
    int asked_pre = cs_read_accept(&r, "?");
    t->pre = asked_pre ? NULL : cs_read_condition(&r);
    cs_read_expect(&r, total ? "]" : "\\}", "the precondition is not closed by the bracket that opened it: found %s");
    t->body = cs_read_command(&r);
    if (!r.problem && !cs_read_accept(&r, total ? "[" : "\\{")) {
        cs_read_space(&r);
        if (r.p < r.end && (*r.p == '[' || strncmp(r.p, "\\{", 2) == 0))
            cs_read_fail(&r, "the precondition and the postcondition use different brackets: \\{ \\} for partial correctness, [ ] for total correctness: %s");
        else cs_read_fail(&r, "the postcondition was expected at %s");
    }
    int asked_post = !r.problem && cs_read_accept(&r, "?");
    t->post = asked_post ? NULL : cs_read_condition(&r);
    if (asked_pre && asked_post) cs_read_fail(&r, "a request asks for one condition, the precondition or the postcondition: %s");
    t->ask = asked_pre ? (total ? CS_ASK_WP : CS_ASK_WLP) : asked_post ? CS_ASK_SP : CS_ASK_NONE;
    cs_read_expect(&r, total ? "]" : "\\}", "the postcondition is not closed by the bracket that opened it: found %s");
    cs_read_space(&r);
    if (r.p < r.end) cs_read_fail(&r, "there is text after the postcondition: %s");
    if (cs_out_of_memory && !r.problem) r.problem = OUT_OF_MEMORY;
    int loops = t->loops;
    for (t->loops = 0; t->total && t->loops < loops && !r.problem; t->loops++) {
        t->ghost[t->loops] = (char)cs_free_letter(t);
        if (!t->ghost[t->loops]) r.problem = "there are more loops than letters left undeclared, which name the values of their measures";
    }
    t->loops = loops;
    return r.problem;
}

/* =============================================================================
 * C5. LA SCRITTURA IN LATEX
 * ============================================================================
 *
 * Le condizioni di verifica si scrivono nella notazione di Quaerens Math,
 * che è anche quella di questo file: un \forall per ogni gruppo di lettere
 * vicine dello stesso insieme, poi la condizione tra parentesi, le ipotesi
 * unite da \land e la tesi dopo \implies:
 *
 *     \forall x, n \in \mathbb{Z}\ (x \le n \land x < n \implies x + 1 \le n)
 *
 * Le parentesi seguono gli alberi: si scrivono dove la lettura, che lega
 * \land più di \lor e \lor più di \implies e raggruppa a sinistra, darebbe
 * un altro albero; e anche tra \land e \lor, dove la precedenza non è
 * scritta. Un prodotto si scrive accostando i fattori, con \cdot prima di
 * un fattore che comincia con una cifra. Chi scrive così deve poter
 * rileggere lo stesso albero: il capitolo C8 lo controlla ogni volta.
 */

/* Un testo che cresce: text ha length byte e uno zero, in capacity; broken
 * se la memoria è mancata. Il testo è posseduto dalla struttura. */
typedef struct {
    char *text;
    size_t length, capacity;
    int broken;
} CsText;

/* Aggiunge al testo t, come printf. */
static void cs_put(CsText *t, const char *format, ...) {
    va_list args;
    for (;;) {
        va_start(args, format);
        int need = vsnprintf(t->text ? t->text + t->length : NULL, t->text ? t->capacity - t->length : 0, format, args);
        va_end(args);
        if (need < 0) { t->broken = 1; return; }
        if (t->text && t->length + (size_t)need < t->capacity) { t->length += (size_t)need; return; }
        size_t size = (t->capacity + (size_t)need + 1) * 2;
        char *grown = realloc(t->text, size);
        if (!grown) { t->broken = 1; return; }
        if (!t->text) grown[0] = 0;
        t->text = grown;
        t->capacity = size;
    }
}

/* Svuota il testo t, tenendone la memoria. */
static void cs_text_clear(CsText *t) {
    t->length = 0;
    t->broken = 0;
    if (t->text) t->text[0] = 0;
}

/* Ritorna 1 se e, scritta, comincia con una cifra. */
static int cs_expr_starts_with_digit(const CsExpr *e) {
    return e->kind == CS_NUM || ((e->kind == CS_MUL || e->kind == CS_POW) && cs_expr_starts_with_digit(e->a));
}

static void cs_put_expr(CsText *t, const CsExpr *e);

/* Scrive e, tra parentesi se wrap. */
static void cs_put_operand(CsText *t, const CsExpr *e, int wrap) {
    if (wrap) cs_put(t, "(");
    cs_put_expr(t, e);
    if (wrap) cs_put(t, ")");
}

/* Ritorna 1 se e, scritta, è un fattore: un numero, una lettera, una
 * potenza. */
static int cs_expr_is_factor(const CsExpr *e) {
    return e->kind == CS_NUM || e->kind == CS_VAR || e->kind == CS_POW;
}

/* Scrive l'espressione e. Quoziente, resto e xor (vedi in testa al
 * capitolo C4): dopo \operatorname{div} e \bmod viene un fattore, e un
 * prodotto o un segno davanti si chiudono tra parentesi, anche dove la
 * lettura non lo chiede, perché chi legge -a \bmod 2 non pensi a
 * (-a) \bmod 2; accanto a \operatorname{xor} solo fattori, o lo xor di
 * sinistra della catena. */
static void cs_put_expr(CsText *t, const CsExpr *e) {
    switch (e->kind) {
    case CS_NUM: cs_put(t, "%s", e->digits); return;
    case CS_VAR: cs_put(t, "%c", e->letter); return;
    case CS_NEG:
        cs_put(t, "-");
        cs_put_operand(t, e->a, e->a->kind == CS_ADD || e->a->kind == CS_SUB || e->a->kind == CS_DIV || e->a->kind == CS_MOD || e->a->kind == CS_XOR);
        return;
    case CS_ADD: case CS_SUB:
        cs_put_operand(t, e->a, e->a->kind == CS_XOR);
        cs_put(t, e->kind == CS_ADD ? " + " : " - ");
        cs_put_operand(t, e->b, e->b->kind == CS_ADD || e->b->kind == CS_SUB || e->b->kind == CS_NEG || e->b->kind == CS_XOR);
        return;
    case CS_MUL: {
        int left = e->a->kind != CS_MUL && !cs_expr_is_factor(e->a);
        int right = !cs_expr_is_factor(e->b);
        cs_put_operand(t, e->a, left);
        if (!right && cs_expr_starts_with_digit(e->b)) cs_put(t, " \\cdot ");
        cs_put_operand(t, e->b, right);
        return;
    }
    case CS_DIV: case CS_MOD:
        cs_put_operand(t, e->a, e->a->kind != CS_MUL && e->a->kind != CS_DIV && e->a->kind != CS_MOD && !cs_expr_is_factor(e->a));
        cs_put(t, e->kind == CS_DIV ? " \\operatorname{div} " : " \\bmod ");
        cs_put_operand(t, e->b, !cs_expr_is_factor(e->b));
        return;
    case CS_XOR:
        cs_put_operand(t, e->a, e->a->kind != CS_XOR && !cs_expr_is_factor(e->a));
        cs_put(t, " \\operatorname{xor} ");
        cs_put_operand(t, e->b, !cs_expr_is_factor(e->b));
        return;
    case CS_POW:
        cs_put_operand(t, e->a, e->a->kind != CS_VAR && e->a->kind != CS_NUM);
        cs_put(t, "^{%s}", e->b->digits);
        return;
    }
}

/* Scrive la condizione c, figlia di un connettivo parent (C_TRUE per
 * nessuno); left dice se è l'operando di sinistra. Vedi in testa per le
 * parentesi; due confronti \le o < che si toccano si scrivono a catena,
 * 0 \le i \le n, come li legge il capitolo C4. */
static void cs_put_cond(CsText *t, const CsCond *c, CsCondKind parent, int left) {
    static const char *const relation[] = {"=", "\\ne", "<", "\\le", ">", "\\ge"};
    switch (c->kind) {
    case CS_TRUE: cs_put(t, "\\mathbf{true}"); return;
    case CS_FALSE: cs_put(t, "\\mathbf{false}"); return;
    case CS_CMP:
        cs_put_expr(t, c->left);
        cs_put(t, " %s ", relation[c->relation]);
        cs_put_expr(t, c->right);
        return;
    default: {
        /* Una catena: a \le b < c è il \land dei due confronti vicini, e
         * il lettore la legge come un confronto solo, senza parentesi. */
        if (c->kind == CS_AND && c->a->kind == CS_CMP && c->b->kind == CS_CMP && (c->a->relation == CS_LT || c->a->relation == CS_LE) &&
            (c->b->relation == CS_LT || c->b->relation == CS_LE) && cs_expr_same(c->a->right, c->b->left)) {
            cs_put_cond(t, c->a, CS_TRUE, 0);
            cs_put(t, " %s ", relation[c->b->relation]);
            cs_put_expr(t, c->b->right);
            return;
        }
        int bare = parent == CS_TRUE || (left && (c->kind == parent && c->kind != CS_IMPLIES)) || (left && parent == CS_IMPLIES && c->kind == CS_AND);
        if (!bare) cs_put(t, "(");
        cs_put_cond(t, c->a, c->kind, 1);
        cs_put(t, c->kind == CS_AND ? " \\land " : c->kind == CS_OR ? " \\lor " : " \\implies ");
        cs_put_cond(t, c->b, c->kind, 0);
        if (!bare) cs_put(t, ")");
    }
    }
}

/* Il nome LaTeX dell'insieme d. */
static const char *cs_domain_name(CsDomain d) {
    return d == CS_INT ? "\\mathbb{Z}" : d == CS_NAT0 ? "\\mathbb{N}_{0}" : "\\mathbb{N}";
}

/* Mette in letter[] e domain[] le lettere segnate in used[], con il loro
 * insieme, e ritorna quante sono: prima le dichiarate, nell'ordine della
 * dichiarazione, poi le fantasma, che sono intere, nell'ordine dei cicli,
 * poi le nuove. Sono al più CS_LETTERS, perché sono lettere latine tutte
 * diverse (cs_free_letter()). */
static int cs_prefix_letters(const CsTriple *triple, const char *used, char *letter, CsDomain *domain) {
    int count = 0;
    for (int i = 0; i < triple->letters; i++)
        if (used[(unsigned char)triple->letter[i]]) letter[count] = triple->letter[i], domain[count++] = triple->domain[i];
    for (int k = 0; k < triple->loops; k++)
        if (triple->ghost[k] && used[(unsigned char)triple->ghost[k]]) letter[count] = triple->ghost[k], domain[count++] = CS_INT;
    for (int k = 0; k < triple->extras; k++)
        if (used[(unsigned char)triple->extra[k]]) letter[count] = triple->extra[k], domain[count++] = triple->extra_domain[k];
    return count;
}

/* Scrive il prefisso delle lettere segnate in used[], nell'ordine di
 * cs_prefix_letters(): un \forall per ogni gruppo di lettere vicine dello
 * stesso insieme. */
static void cs_put_prefix(CsText *t, const CsTriple *triple, const char *used) {
    char letter[CS_LETTERS];
    CsDomain domain[CS_LETTERS];
    int count = cs_prefix_letters(triple, used, letter, domain);
    for (int i = 0; i < count; i++) {
        cs_put(t, i == 0 || domain[i] != domain[i - 1] ? "\\forall %c" : ", %c", letter[i]);
        if (i + 1 == count || domain[i + 1] != domain[i]) cs_put(t, " \\in %s\\ ", cs_domain_name(domain[i]));
    }
}

/* =============================================================================
 * C6. L'ESECUZIONE
 * ============================================================================
 *
 * La semantica dei comandi, con gli interi esatti di core.c: nessun intero
 * trabocca, come nella matematica delle condizioni di verifica. Un
 * assegnamento a una lettera di \mathbb{N}_{0} (di \mathbb{N}) di un valore
 * negativo (minore di 1) è un errore, come un'asserzione falsa: la lettera
 * uscirebbe dal suo insieme. Un \mathbf{assume} falso ferma l'esecuzione
 * senza errore: da lì il programma non promette nulla. Le annotazioni,
 * invarianti e misure, non si eseguono: sono affermazioni da dimostrare,
 * non parte del programma.
 *
 * Quoziente e resto sono quelli della divisione euclidea (frac_euclid() di
 * core.c). Dividere per zero in un comando, in un valore assegnato o in
 * una condizione di \mathbf{if}, \mathbf{while}, \mathbf{assert} o
 * \mathbf{assume}, è un errore, come un'asserzione falsa; nelle annotazioni
 * (precondizione, postcondizione, invarianti, misure), che non si eseguono
 * ma si dimostrano, vale la convenzione di Quaerens Math, a \operatorname{div}
 * 0 = 0 e a \bmod 0 = a, perché lì il conto deve dare lo stesso valore
 * che dà nelle condizioni di verifica. Le condizioni si valutano da
 * sinistra e si fermano appena il valore è deciso, come && e || del C: in
 * x \ne 0 \land y \operatorname{div} x > 1 la divisione non si fa se x è 0.
 * \mathbf{var}\ x lascia a x il valore che ha: è uno dei valori qualsiasi
 * che la dichiarazione permette, e l'esecuzione resta un'esecuzione vera.
 *
 * Un'esecuzione fa al più CS_RUN_STEPS comandi; un numero oltre i limiti di
 * core.c (4096 bit) la ferma allo stesso modo. Fermarsi così non dice che
 * il programma non finisce: dice solo che l'esecuzione non è arrivata in
 * fondo, e non conta mai contro la tripla.
 */

/* Come finisce un'esecuzione: in fondo al programma, fermata da un
 * \mathbf{assume} falso, con un errore (un'asserzione falsa, una lettera
 * fuori dal suo insieme), o senza arrivare in fondo. */
typedef enum { CS_RAN, CS_BLOCKED, CS_FAILED, CS_OUT_OF_STEPS } CsRun;

/* Lo stato: il valore di ogni lettera dichiarata, nell'ordine di Triple. */
typedef struct {
    Frac value[CS_LETTERS];
} CsState;

/* Che cosa è andato storto nell'ultima esecuzione fallita. */
static const char *cs_run_error;

/* Ritorna il valore di e nello stato s. Un numero oltre i limiti lo annota
 * in failure. zero è NULL in un'annotazione, dove dividere per zero segue
 * la convenzione; in un comando *zero diventa 1 se e divide per zero. */
static Frac cs_run_value(const CsTriple *t, const CsExpr *e, const CsState *s, int *zero) {
    switch (e->kind) {
    case CS_NUM: return cs_frac_of_digits(e->digits);
    case CS_VAR: return s->value[t->index[e->letter]];
    case CS_NEG: return frac_neg(cs_run_value(t, e->a, s, zero));
    case CS_ADD: return frac_add(cs_run_value(t, e->a, s, zero), cs_run_value(t, e->b, s, zero));
    case CS_SUB: return frac_add(cs_run_value(t, e->a, s, zero), frac_neg(cs_run_value(t, e->b, s, zero)));
    case CS_MUL: return frac_mul(cs_run_value(t, e->a, s, zero), cs_run_value(t, e->b, s, zero));
    case CS_POW: {
        Frac base = cs_run_value(t, e->a, s, zero), n = cs_frac_of_digits(e->b->digits), r = frac_int(1);
        if (frac_cmp(n, frac_int(CS_EXPONENT)) > 0) { fail("an exponent too large to compute"); return r; }
        for (long long i = frac_floor(n); i > 0 && !failure; i--) r = frac_mul(r, base);
        return r;
    }
    case CS_DIV: case CS_MOD: {
        Frac a = cs_run_value(t, e->a, s, zero), b = cs_run_value(t, e->b, s, zero), q = frac_int(0), r = frac_int(0);
        if (zero && frac_is_zero(b)) *zero = 1;
        if (!failure && !frac_euclid(a, b, &q, &r)) fail("a quotient of numbers that are not integers");
        return e->kind == CS_DIV ? q : r;
    }
    case CS_XOR: {
        Frac a = cs_run_value(t, e->a, s, zero), b = cs_run_value(t, e->b, s, zero), r = frac_int(0);
        if (!failure && !frac_xor(a, b, &r)) fail("an exclusive or of numbers that are not integers");
        return r;
    }
    }
    return frac_int(0);
}

/* Ritorna 1 se c vale nello stato s, 0 se no; con un numero oltre i limiti
 * il risultato non conta, e failure lo dice. zero come in cs_run_value():
 * i connettivi valutano il secondo operando solo se serve (vedi in testa). */
static int cs_run_holds(const CsTriple *t, const CsCond *c, const CsState *s, int *zero) {
    switch (c->kind) {
    case CS_TRUE: return 1;
    case CS_FALSE: return 0;
    case CS_CMP: {
        static const int holds[6][3] = {{0, 1, 0}, {1, 0, 1}, {1, 0, 0}, {1, 1, 0}, {0, 0, 1}, {0, 1, 1}};
        Frac left = cs_run_value(t, c->left, s, zero);
        int side = frac_cmp(left, cs_run_value(t, c->right, s, zero));
        return holds[c->relation][side + 1];
    }
    case CS_AND: return cs_run_holds(t, c->a, s, zero) && cs_run_holds(t, c->b, s, zero);
    case CS_OR: return cs_run_holds(t, c->a, s, zero) || cs_run_holds(t, c->b, s, zero);
    case CS_IMPLIES: return !cs_run_holds(t, c->a, s, zero) || cs_run_holds(t, c->b, s, zero);
    }
    return 0;
}

/* La condizione di un comando nello stato s: come cs_run_holds(), ma
 * ritorna -1 se la condizione divide per zero, e annota l'errore. */
static int cs_run_test(const CsTriple *t, const CsCond *c, const CsState *s) {
    int zero = 0, holds = cs_run_holds(t, c, s, &zero);
    if (!zero) return holds;
    cs_run_error = "a division by zero";
    return -1;
}

/* Ritorna 1 se v sta nell'insieme d. */
static int cs_in_domain(CsDomain d, Frac v) {
    return d == CS_INT || frac_cmp(v, frac_int(d == CS_NAT)) >= 0;
}

/* Esegue c dallo stato *s, che diventa lo stato finale; *steps sono i
 * comandi che si possono ancora eseguire. */
static CsRun cs_run(const CsTriple *t, const CsCommand *c, CsState *s, long long *steps) {
    if (--*steps < 0 || failure) return CS_OUT_OF_STEPS;
    switch (c->kind) {
    case CS_SKIP: return CS_RAN;
    case CS_ASSIGN: {
        /* Prima tutti i valori, poi gli assegnamenti: x, y := y, x scambia. */
        Frac v[CS_SIMULTANEOUS];
        int zero = 0;
        for (int k = 0; k < c->count; k++) v[k] = cs_run_value(t, c->values[k], s, &zero);
        if (failure) return CS_OUT_OF_STEPS;
        if (zero) {
            cs_run_error = "a division by zero";
            return CS_FAILED;
        }
        for (int k = 0; k < c->count; k++) {
            int i = t->index[c->letters[k]];
            if (!cs_in_domain(t->domain[i], v[k])) {
                snprintf(cs_problem_text, sizeof cs_problem_text, "the letter %c leaves %s", c->letters[k], cs_domain_name(t->domain[i]));
                cs_run_error = cs_problem_text;
                return CS_FAILED;
            }
        }
        for (int k = 0; k < c->count; k++) s->value[t->index[c->letters[k]]] = v[k];
        return CS_RAN;
    }
    case CS_DECLARE: return CS_RAN;
    case CS_SEQ: {
        CsRun first = cs_run(t, c->first, s, steps);
        return first == CS_RAN ? cs_run(t, c->second, s, steps) : first;
    }
    case CS_IF: {
        int test = cs_run_test(t, c->test, s);
        if (failure) return CS_OUT_OF_STEPS;
        if (test < 0) return CS_FAILED;
        return cs_run(t, test ? c->first : c->second, s, steps);
    }
    case CS_WHILE:
        for (;;) {
            int test = cs_run_test(t, c->test, s);
            if (failure || --*steps < 0) return CS_OUT_OF_STEPS;
            if (test < 0) return CS_FAILED;
            if (!test) return CS_RAN;
            CsRun body = cs_run(t, c->first, s, steps);
            if (body != CS_RAN) return body;
        }
    case CS_ASSERT: case CS_ASSUME: {
        int test = cs_run_test(t, c->test, s);
        if (failure) return CS_OUT_OF_STEPS;
        if (test < 0) return CS_FAILED;
        if (test) return CS_RAN;
        cs_run_error = "an assertion fails";
        return c->kind == CS_ASSERT ? CS_FAILED : CS_BLOCKED;
    }
    }
    return CS_OUT_OF_STEPS;
}

/* Legge l'ingresso text, "x = 7, y = -2", nello stato *s: le lettere non
 * scritte valgono 0, o 1 in \mathbb{N}. Ritorna 0 se text non è scritto
 * così, nomina una lettera non dichiarata o dà un valore fuori dal suo
 * insieme. */
static int cs_read_input(const CsTriple *t, const char *text, CsState *s) {
    for (int i = 0; i < t->letters; i++) s->value[i] = frac_int(t->domain[i] == CS_NAT);
    for (const char *p = text; *p;) {
        while (*p == ' ' || *p == ',') p++;
        if (!*p) break;
        if (!isalpha((unsigned char)*p) || *p < 0 || t->index[(unsigned char)*p] < 0) return 0;
        int i = t->index[(unsigned char)*p++];
        while (*p == ' ') p++;
        if (*p++ != '=') return 0;
        while (*p == ' ') p++;
        int negative = *p == '-';
        if (negative) p++;
        const char *digits = p;
        while (isdigit((unsigned char)*p)) p++;
        if (p == digits || (*p && *p != ',' && *p != ' ')) return 0;
        char number[FRAC_DIGITS];
        if ((size_t)(p - digits) >= sizeof number) return 0;
        memcpy(number, digits, (size_t)(p - digits));
        number[p - digits] = 0;
        Frac v = cs_frac_of_digits(number);
        s->value[i] = negative ? frac_neg(v) : v;
        if (failure || !cs_in_domain(t->domain[i], s->value[i])) return failure = NULL, 0;
    }
    return 1;
}

/* Scrive lo stato s in t: "x = 7, y = 2", tutte le lettere in ordine. */
static void cs_put_state(CsText *t, const CsTriple *triple, const CsState *s) {
    char digits[FRAC_DIGITS];
    for (int i = 0; i < triple->letters; i++)
        cs_put(t, "%s%c = %s", i ? ", " : "", triple->letter[i], frac_digits(s->value[i], FRAC_TOP, digits));
}

/* Esegue la tripla t dall'ingresso *input e ritorna 1 se manca la promessa:
 * la precondizione vale, e l'esecuzione fallisce o finisce con la
 * postcondizione falsa. In *what, che cosa manca, valido fino alla
 * chiamata successiva. */
static int cs_run_violates(const CsTriple *t, const CsState *input, const char **what, long long *steps) {
    static CsText said;
    CsState s = *input;
    big_restart();
    failure = NULL;
    int started = cs_run_holds(t, t->pre, &s, NULL);
    if (failure || !started) return failure = NULL, 0;
    long long budget = *steps < CS_RUN_STEPS ? *steps : CS_RUN_STEPS, left = budget;
    CsRun outcome = cs_run(t, t->body, &s, &left);
    *steps -= budget - (left > 0 ? left : 0);
    int post = outcome == CS_RAN && cs_run_holds(t, t->post, &s, NULL);
    if (failure) return failure = NULL, 0;
    if (outcome == CS_FAILED) {
        *what = cs_run_error;
        return 1;
    }
    if (outcome != CS_RAN || post) return 0;
    cs_text_clear(&said);
    cs_put(&said, "the run ends with ");
    cs_put_state(&said, t, &s);
    cs_put(&said, ", where the postcondition fails");
    *what = said.broken ? "the postcondition fails at the end of the run" : said.text;
    return 1;
}

/* =============================================================================
 * C7. LE CONDIZIONI DI VERIFICA
 * ============================================================================
 *
 * Due funzioni, per induzione sul comando (Nipkow e Klein, Concrete
 * Semantics, 12.4). pre(C, Q) è la precondizione che basta perché Q valga
 * dopo C, se i cicli rispettano i loro invarianti:
 *
 *   pre(skip, Q)                = Q
 *   pre(x := e, Q)              = D(e) \land T(x, e) \land Q[e/x]
 *   pre(x, y := e, f, Q)        = D(e) \land D(f) \land T(x, e) \land T(y, f) \land Q[e/x, f/y]
 *   pre(var x, Q)               = Q[x'/x]
 *   pre(C1; C2, Q)              = pre(C1, pre(C2, Q))
 *   pre(if b then C1 else C2, Q) = D(b) \land (b \implies pre(C1, Q)) \land (\lnot b \implies pre(C2, Q))
 *   pre(while b invariant I ..., Q) = J
 *   pre(assert b, Q)            = D(b) \land b \land Q
 *   pre(assume b, Q)            = D(b) \land (b \implies Q)
 *
 * Q[e/x] è Q con e al posto di x: dopo x := e vale Q esattamente quando
 * prima valeva Q[e/x] (l'assioma dell'assegnamento di Hoare). Con più
 * lettere la sostituzione è simultanea: in Q[y/x, x/y] la x scritta al
 * posto di y non viene sostituita di nuovo, e x, y := y, x scambia. T(x, e)
 * è la condizione dell'insieme di x: e \ge 0 in \mathbb{N}_{0}, e \ge 1 in
 * \mathbb{N}, vero in \mathbb{Z}.
 *
 * x' è la lettera nuova della dichiarazione (capitolo C3): le condizioni
 * valgono per ogni lettera nel suo insieme, quindi Q[x'/x] chiede Q per
 * ogni valore che x può prendere, cioè dopo \mathbf{var}\ x, comunque sia
 * scelto. Una lettera nuova per ogni dichiarazione, perché due
 * dichiarazioni scelgono valori diversi.
 *
 * D(e), la definizione (Leino, Program Proofs, 2.8): e si calcola senza
 * dividere per zero. Ogni quoziente e ogni resto chiedono il divisore
 * diverso da zero, e i connettivi seguono la valutazione di sinistra
 * (capitolo C6), che si ferma appena il valore è deciso:
 *
 *   D(a \operatorname{div} b) = D(a \bmod b) = D(a) \land D(b) \land b \ne 0
 *   D(a op b)  = D(a) \land D(b) per le altre operazioni e i confronti
 *   D(A \land B) = D(A) \land (A \implies D(B))
 *   D(A \lor B)  = D(A) \land (A \lor D(B))
 *   D(A \implies B) = D(A) \land (A \implies D(B))
 *
 * Così un'esecuzione da uno stato in cui vale pre(C, Q) non divide mai per
 * zero: ogni espressione che il comando calcola ha la sua D davanti. Senza
 * divisioni D è vero, e le condizioni sono quelle di prima.
 *
 * dove J è l'invariante del ciclo: I, quello scritto, nella correttezza
 * parziale; con la cornice, nella totale (vedi sotto).
 *
 * vc(C, Q) sono gli obblighi dei cicli di C, che pre non guarda:
 *
 *   vc(C1; C2, Q)   = vc(C1, pre(C2, Q)), vc(C2, Q)
 *   vc(if ..., Q)   = vc(C1, Q), vc(C2, Q)
 *   vc(while b invariant I do C od, Q) =
 *       J \implies D(b)                   (la condizione si calcola)
 *       J \land b \implies pre(C, J)        (il corpo mantiene J)
 *       J \land \lnot b \implies Q          (all'uscita J dà Q)
 *       vc(C, J)
 *   e niente per gli altri comandi.
 *
 * Il teorema (correttezza delle condizioni di verifica): se P \implies
 * pre(C, Q) e ogni condizione di vc(C, Q) valgono in ogni stato, allora
 * ogni esecuzione di C da uno stato in cui vale P, se finisce, finisce in
 * uno stato in cui vale Q. Si dimostra per induzione su C; il passo del
 * ciclo è l'argomento dell'invariante: I vale all'ingresso, ogni giro
 * parte con I \land b e, per la prima condizione e per induzione sul
 * corpo, finisce con I; quando il ciclo esce vale I \land \lnot b, quindi
 * Q. Le asserzioni sono nella precondizione, quindi un'asserzione
 * raggiunta vale; un \mathbf{assume} falso ferma l'esecuzione, e lì
 * b \implies Q non chiede nulla.
 *
 * Gli insiemi. Le condizioni si scrivono "per ogni lettera nel suo
 * insieme", e questo vale perché ogni stato raggiunto ha le lettere nei
 * loro insiemi: all'inizio per ipotesi, e dopo ogni assegnamento per
 * T(x, e), che pre chiede.
 *
 * La correttezza totale ([P] C [Q]). Ogni ciclo vuole una misura t, un
 * intero, e il ciclo
 *
 *       J \land b \implies t \ge 0                       (la misura non è negativa)
 *       J \land b \implies pre(C, J \land t < D)[t/D]     (mantiene J, e t scende)
 *       J \land \lnot b \implies Q
 *       vc(C, J \land t < D)
 *
 * con D una lettera nuova, la lettera fantasma del ciclo: il valore di t
 * prima del giro. Ogni ciclo ha la sua, perché un ciclo dentro il corpo di
 * un altro sostituisce la propria e deve lasciare intatta quella di fuori.
 * pre(C, J \land t < D) non tocca D, che nessun comando assegna;
 * sostituirvi t vuol dire "con D uguale al valore di t all'inizio del
 * giro", perché "per ogni D, D = t \land H \implies P(D)" equivale a
 * "H \implies P(t)" quando D non compare in H (e in J \land b non compare:
 * J viene da fuori del ciclo). Allora a ogni giro t è un intero non
 * negativo che scende almeno di 1: i giri sono al più il valore iniziale
 * di t più uno, e il ciclo finisce. Le condizioni dentro il corpo restano
 * con D, per ogni D: valgono anche per quello giusto.
 *
 * La cornice. Un ciclo annidato deve portare fino in fondo al corpo del
 * ciclo di fuori il fatto t < D, che dice che la misura di fuori è scesa:
 * il suo invariante non lo può scrivere, perché D non ha un nome nel
 * programma. Lo porta la cornice: F(Q) sono le parti della congiunzione Q
 * che non nominano lettere assegnate nel corpo del ciclo, e
 * J = I \land F(Q). Una parte così vale all'uscita se e solo se valeva
 * all'ingresso, perché nessun giro cambia le sue lettere (la regola della
 * costanza di Hoare, o il "loop frame" di Leino, Program Proofs). Chiederla
 * all'ingresso non toglie nulla: con le quadre ogni ciclo finisce, e
 * all'uscita Q, quindi F(Q), deve valere comunque. Nella correttezza
 * parziale no, perché un ciclo che non finisce non deve dare Q, e la
 * cornice chiederebbe all'ingresso ciò che nessuno usa.
 *
 * La cornice non è una regola nuova: è un invariante più forte, e le
 * condizioni lo controllano come ogni altro. Il teorema sopra vale con J al
 * posto di I, qualunque J si scelga; una cornice scelta male toglierebbe al
 * più una dimostrazione, mai ne darebbe una sbagliata.
 *
 * Una condizione si divide (capitolo C8, cs_split_goal()) nelle sue tesi: le
 * congiunzioni della tesi danno condizioni separate, e le premesse delle
 * implicazioni diventano ipotesi.
 */

/* Il tipo di una condizione di verifica, per dire quale non è dimostrata.
 * CS_VC_ASKED è una delle due direzioni dell'equivalenza tra la risposta
 * di una richiesta e la condizione calcolata (capitolo C9).
 *
 * Warning: se aggiungi un tipo, aggiorna anche cs_goal_kind_words(). */
typedef enum { CS_VC_PRE, CS_VC_GUARD, CS_VC_BOUNDED, CS_VC_KEPT, CS_VC_EXIT, CS_VC_MEASURE, CS_VC_ASKED } CsVcKind;

/* Una condizione di verifica, divisa: ipotesi (hypotheses, in hypothesis[])
 * e tesi goal, NULL per un ciclo senza misura (CS_VC_MEASURE). kind e loop
 * dicono da dove viene; il resto è il risultato della dimostrazione
 * (capitolo C8): text il testo dato a Quaerens Math, certified 1 se è
 * dimostrata con un certificato accettato, answer le parole di Quaerens
 * Math, values il controesempio di un REFUTED. Tutto nella memoria del
 * capitolo C2. */
typedef struct {
    CsVcKind kind;
    int loop;
    int hypotheses;
    const CsCond **hypothesis;
    const CsCond *goal;
    const char *text, *answer, *values;
    int certified;
} CsGoal;

/* Le condizioni della tripla in corso: cs_goal_count in cs_goals[]; cs_goal_overflow
 * se erano più di CS_GOALS. */
static CsGoal cs_goals[CS_GOALS];
static int cs_goal_count, cs_goal_overflow;

/* Aggiunge la condizione hypotheses[0..count-1] \implies g. */
static void cs_goal_add(CsVcKind kind, int loop, const CsCond **hypotheses, int count, const CsCond *g) {
    if (cs_goal_count == CS_GOALS) {
        cs_goal_overflow = 1;
        return;
    }
    CsGoal *added = &cs_goals[cs_goal_count++];
    memset(added, 0, sizeof *added);
    added->kind = kind;
    added->loop = loop;
    added->goal = g;
    added->hypotheses = count;
    added->hypothesis = cs_alloc(sizeof *added->hypothesis * (size_t)(count + 1));
    if (added->hypothesis) memcpy(added->hypothesis, hypotheses, sizeof *hypotheses * (size_t)count);
    else added->hypotheses = 0, added->goal = &cs_cond_false;
}

/* Mette in hypotheses[], da *count in poi, le parti della congiunzione c. */
static void cs_flatten_and(const CsCond *c, const CsCond **hypotheses, int *count, int room) {
    if (c->kind == CS_AND) {
        cs_flatten_and(c->a, hypotheses, count, room);
        cs_flatten_and(c->b, hypotheses, count, room);
    } else if (c->kind != CS_TRUE && *count < room) {
        hypotheses[(*count)++] = c;
    }
}

/* Divide la condizione hypotheses \implies g nelle sue tesi (vedi in testa
 * al capitolo) e le aggiunge. */
static void cs_split_goal(CsVcKind kind, int loop, const CsCond **hypotheses, int count, const CsCond *g) {
    switch (g->kind) {
    case CS_TRUE: return;
    case CS_AND:
        cs_split_goal(kind, loop, hypotheses, count, g->a);
        cs_split_goal(kind, loop, hypotheses, count, g->b);
        return;
    case CS_IMPLIES: {
        int room = count + 64, more = count;
        const CsCond **wider = cs_alloc(sizeof *wider * (size_t)room);
        if (!wider) return;
        memcpy(wider, hypotheses, sizeof *hypotheses * (size_t)count);
        cs_flatten_and(g->a, wider, &more, room);
        if (more == room) cs_goal_overflow = 1;
        cs_split_goal(kind, loop, wider, more, g->b);
        return;
    }
    default: cs_goal_add(kind, loop, hypotheses, count, g);
    }
}

/* Aggiunge la condizione di verifica f, divisa. */
static void cs_vc_add(CsVcKind kind, int loop, const CsCond *f) {
    cs_split_goal(kind, loop, NULL, 0, f);
}

/* T(x, e): la condizione dell'insieme di x per il valore e. */
static const CsCond *cs_domain_condition(const CsTriple *t, int letter, const CsExpr *e) {
    CsDomain d = t->domain[t->index[letter]];
    return d == CS_INT ? &cs_cond_true : cs_cond_compare(CS_GE, e, cs_expr_number(d == CS_NAT ? "1" : "0", 1));
}

/* D(e) e D(c), la definizione di un'espressione e di una condizione: vedi
 * in testa al capitolo. */
static const CsCond *cs_def_expr(const CsExpr *e) {
    switch (e->kind) {
    case CS_NUM: case CS_VAR: return &cs_cond_true;
    case CS_NEG: case CS_POW: return cs_def_expr(e->a);
    case CS_DIV: case CS_MOD:
        return cs_cond_and(cs_cond_and(cs_def_expr(e->a), cs_def_expr(e->b)), cs_cond_compare(CS_NE, e->b, cs_expr_number("0", 1)));
    default: return cs_cond_and(cs_def_expr(e->a), cs_def_expr(e->b));
    }
}
static const CsCond *cs_def_cond(const CsCond *c) {
    switch (c->kind) {
    case CS_TRUE: case CS_FALSE: return &cs_cond_true;
    case CS_CMP: return cs_cond_and(cs_def_expr(c->left), cs_def_expr(c->right));
    case CS_OR: return cs_cond_and(cs_def_cond(c->a), cs_cond_or(c->a, cs_def_cond(c->b)));
    default: return cs_cond_and(cs_def_cond(c->a), cs_cond_implies(c->a, cs_def_cond(c->b)));
    }
}

/* Segna in assigned[] le lettere che il comando c assegna, anche nei rami
 * e nei cicli che contiene; \mathbf{var}\ x conta come un assegnamento. */
static void cs_assigned(const CsCommand *c, char *assigned) {
    switch (c->kind) {
    case CS_ASSIGN:
        for (int k = 0; k < c->count; k++) assigned[c->letters[k]] = 1;
        return;
    case CS_DECLARE: assigned[c->letters[0]] = 1; return;
    case CS_SEQ: case CS_IF:
        cs_assigned(c->first, assigned);
        cs_assigned(c->second, assigned);
        return;
    case CS_WHILE: cs_assigned(c->first, assigned); return;
    default: return;
    }
}

/* F(q): le parti della congiunzione q che non nominano lettere segnate in
 * assigned[], unite da \land (vero se non ce ne sono). */
static const CsCond *cs_frame(const CsCond *q, const char *assigned) {
    if (q->kind == CS_AND) return cs_cond_and(cs_frame(q->a, assigned), cs_frame(q->b, assigned));
    char used[128] = {0};
    cs_cond_letters(q, used);
    for (int letter = 0; letter < 128; letter++)
        if (used[letter] && assigned[letter]) return &cs_cond_true;
    return q;
}

/* J, l'invariante del ciclo c davanti a q (vedi in testa al capitolo):
 * quello scritto e, con le quadre, la cornice F(q). */
static const CsCond *cs_loop_invariant(const CsTriple *t, const CsCommand *c, const CsCond *q) {
    if (!t->total) return c->invariant;
    char assigned[128] = {0};
    cs_assigned(c->first, assigned);
    return cs_cond_and(c->invariant, cs_frame(q, assigned));
}

/* pre(c, q): vedi in testa al capitolo. */
static const CsCond *cs_pre(const CsTriple *t, const CsCommand *c, const CsCond *q) {
    switch (c->kind) {
    case CS_SKIP: return q;
    case CS_ASSIGN: {
        const CsCond *needed = &cs_cond_true;
        for (int k = 0; k < c->count; k++) needed = cs_cond_and(needed, cs_def_expr(c->values[k]));
        for (int k = 0; k < c->count; k++) needed = cs_cond_and(needed, cs_domain_condition(t, c->letters[k], c->values[k]));
        return cs_cond_and(needed, cs_cond_subst(q, c->count, c->letters, c->values));
    }
    case CS_DECLARE: return cs_cond_subst1(q, c->letters[0], cs_expr_letter(c->letters[1]));
    case CS_SEQ: return cs_pre(t, c->first, cs_pre(t, c->second, q));
    case CS_IF:
        return cs_cond_and(cs_def_cond(c->test),
                           cs_cond_and(cs_cond_implies(c->test, cs_pre(t, c->first, q)), cs_cond_implies(cs_cond_not(c->test), cs_pre(t, c->second, q))));
    case CS_WHILE: return cs_loop_invariant(t, c, q);
    case CS_ASSERT: return cs_cond_and(cs_def_cond(c->test), cs_cond_and(c->test, q));
    case CS_ASSUME: return cs_cond_and(cs_def_cond(c->test), cs_cond_implies(c->test, q));
    }
    return q;
}

/* vc(c, q): vedi in testa al capitolo. Le condizioni si aggiungono a
 * cs_goals[] nell'ordine in cui il programma è scritto. */
static void cs_vc(const CsTriple *t, const CsCommand *c, const CsCond *q) {
    switch (c->kind) {
    case CS_SEQ:
        cs_vc(t, c->first, cs_pre(t, c->second, q));
        cs_vc(t, c->second, q);
        return;
    case CS_IF:
        cs_vc(t, c->first, q);
        cs_vc(t, c->second, q);
        return;
    case CS_WHILE: {
        const CsCond *invariant = cs_loop_invariant(t, c, q);
        const CsCond *inside = cs_cond_and(invariant, c->test), *after = cs_cond_and(invariant, cs_cond_not(c->test));
        const CsCond *kept = invariant;
        cs_vc_add(CS_VC_GUARD, c->number, cs_cond_implies(invariant, cs_def_cond(c->test)));
        if (t->total && c->measure) {
            int ghost = t->ghost[c->number - 1];
            cs_vc_add(CS_VC_BOUNDED, c->number, cs_cond_implies(inside, cs_cond_compare(CS_GE, c->measure, cs_expr_number("0", 1))));
            kept = cs_cond_and(invariant, cs_cond_compare(CS_LT, c->measure, cs_expr_letter(ghost)));
            cs_vc_add(CS_VC_KEPT, c->number, cs_cond_implies(inside, cs_cond_subst1(cs_pre(t, c->first, kept), ghost, c->measure)));
        } else {
            if (t->total) cs_goal_add(CS_VC_MEASURE, c->number, NULL, 0, NULL);
            cs_vc_add(CS_VC_KEPT, c->number, cs_cond_implies(inside, cs_pre(t, c->first, kept)));
        }
        cs_vc_add(CS_VC_EXIT, c->number, cs_cond_implies(after, q));
        cs_vc(t, c->first, kept);
        return;
    }
    default: return;
    }
}

/* Calcola le condizioni di verifica della tripla t in cs_goals[]: prima
 * P \implies pre(C, Q), poi vc(C, Q). Ritorna 0 se sono troppe o la
 * memoria manca. */
static int cs_conditions_of(const CsTriple *t) {
    cs_goal_count = cs_goal_overflow = 0;
    cs_vc_add(CS_VC_PRE, 0, cs_cond_implies(t->pre, cs_pre(t, t->body, t->post)));
    cs_vc(t, t->body, t->post);
    return !cs_goal_overflow && !cs_out_of_memory;
}

/* =============================================================================
 * C8. LA DIMOSTRAZIONE DELLE CONDIZIONI
 * ============================================================================
 *
 * Ogni condizione si scrive (capitolo C5), si rilegge con il lettore di
 * questo file e si confronta con l'albero da cui è nata, poi va a
 * Quaerens Math con prove(). È dimostrata solo con un certificato che
 * checker.c ha accettato: un "dimostrato senza certificato" non basta, e lo
 * si dice. Se la rilettura dà un altro albero, il testo dice un'altra cosa
 * da ciò che serve: la condizione non conta, e unjustified_steps sale.
 *
 * Una tesi falsa senza ipotesi (succede quando la condizione è un numero
 * falso, come 0 \ge 1 dopo le sostituzioni) non va a Quaerens Math: è
 * falsa e basta.
 */

/* I certificati accettati della tripla in corso, uno dopo l'altro. */
static CsText cs_certificates;

/* Scrive in t la condizione g nella notazione di Quaerens Math. */
static void cs_put_goal(CsText *t, const CsTriple *triple, const CsGoal *g) {
    char used[128] = {0};
    for (int i = 0; i < g->hypotheses; i++) cs_cond_letters(g->hypothesis[i], used);
    cs_cond_letters(g->goal, used);
    cs_put_prefix(t, triple, used);
    cs_put(t, "(");
    for (int i = 0; i < g->hypotheses; i++) {
        cs_put_cond(t, g->hypothesis[i], CS_AND, i == 0 || g->hypothesis[i]->kind != CS_AND);
        cs_put(t, i + 1 < g->hypotheses ? " \\land " : " \\implies ");
    }
    cs_put_cond(t, g->goal, g->hypotheses ? CS_IMPLIES : CS_TRUE, 0);
    cs_put(t, ")");
}

/* Rilegge il testo della condizione g e ritorna 1 se dice la stessa cosa:
 * le stesse lettere negli stessi insiemi, nello stesso ordine, e lo stesso
 * albero. */
static int cs_goal_reads_back(const CsTriple *triple, const CsGoal *g, const char *text) {
    CsTriple read;
    CsReader r = cs_read_start(text, text + strlen(text), &read);
    if (!cs_read_prefix(&r)) return 0;
    const CsCond *c = cs_read_condition(&r);
    cs_read_space(&r);
    if (r.problem || r.p != r.end) return 0;

    /* L'albero atteso: le ipotesi unite da \land a sinistra, poi la tesi. */
    const CsCond *wanted = g->goal;
    if (g->hypotheses) {
        const CsCond *h = g->hypothesis[0];
        for (int i = 1; i < g->hypotheses; i++) h = cs_cond_and(h, g->hypothesis[i]);
        wanted = cs_cond_implies(h, g->goal);
    }
    char used[128] = {0}, letter[CS_LETTERS];
    CsDomain domain[CS_LETTERS];
    cs_cond_letters(wanted, used);
    int count = cs_prefix_letters(triple, used, letter, domain);
    if (count != read.letters) return 0;
    for (int k = 0; k < count; k++)
        if (read.letter[k] != letter[k] || read.domain[k] != domain[k]) return 0;
    return cs_cond_same(c, wanted);
}

/* Dimostra la condizione g della tripla t e ne annota il risultato. */
static void cs_prove_goal(const CsTriple *t, CsGoal *g) {
    static CsText text, said;
    if (!g->goal) {
        g->answer = "total correctness needs a measure, written after \\mathbf{decreases}";
        return;
    }
    if (g->goal->kind == CS_FALSE && !g->hypotheses) {
        g->text = "\\mathbf{false}";
        g->answer = "it is false";
        return;
    }
    cs_text_clear(&text);
    cs_put_goal(&text, t, g);
    if (text.broken) {
        g->answer = OUT_OF_MEMORY;
        return;
    }
    g->text = cs_copy(text.text, text.length);
    if (!cs_goal_reads_back(t, g, g->text)) {
        unjustified_steps++;
        g->answer = "its text does not read back as the condition computed";
        return;
    }

    /* Quaerens Math. Le stringhe del verdetto valgono fino al verdetto
     * dopo: si copiano subito. */
    Verdict v = prove(g->text, 'n', 0, 0);
    failure = NULL;
    cs_text_clear(&said);
    switch (v.outcome) {
    case PROVED:
        if (v.certificate) {
            g->certified = 1;
            cs_put(&cs_certificates, "%s\n", v.certificate);
            cs_put(&said, "proved %s, certificate checked", v.method ? v.method : "");
        } else {
            cs_put(&said, "proved without a certificate");
        }
        break;
    case REFUTED:
        if (v.detail) g->values = cs_copy(v.detail, strlen(v.detail));
        cs_put(&said, "Quaerens Math finds it false%s%s", v.detail ? " at " : "", v.detail ? v.detail : "");
        break;
    default:
        cs_put(&said, "Quaerens Math does not decide it (%s)", v.reason ? v.reason : "no reason given");
        break;
    }
    g->answer = said.broken ? "" : cs_copy(said.text, said.length);
}

/* =============================================================================
 * C9. IL VERDETTO
 * ============================================================================
 *
 * cs_decide_triple() calcola le condizioni della tripla letta, le dimostra,
 * poi esegue il programma: dagli ingressi che i controesempi delle condizioni
 * suggeriscono (quello della prima condizione è proprio un ingresso; gli
 * altri sono stati di metà esecuzione, ma provarli come ingressi non costa
 * nulla), poi dagli ingressi piccoli: ogni lettera tra i valori più vicini a
 * 0 del suo insieme (0, 1, -1, 2, -2, ...), tanti quanti ne stanno in
 * CS_WINDOW_INPUTS combinazioni, al più 9 per lettera. Si prova solo dove
 * vale la precondizione.
 *
 *   - Un'esecuzione che manca la promessa e una condizione non dimostrata:
 *     FALSO, con quell'ingresso.
 *   - Un'esecuzione che manca la promessa con tutte le condizioni
 *     dimostrate: una delle due strade ha sbagliato. Non si sceglie: NON
 *     DIMOSTRATO, e unjustified_steps sale.
 *   - Nessuna esecuzione sbagliata e ogni condizione certificata:
 *     DIMOSTRATO.
 *   - Altrimenti NON DIMOSTRATO, con la prima condizione che manca: un
 *     ciclo che non finisce, una misura o un invariante sbagliati non
 *     diventano mai FALSO, perché nessuna esecuzione li smentisce. Se
 *     Quaerens Math ha trovato falsa quella condizione, il motivo dice
 *     anche perché (cs_explain()): lo stato del controesempio, in cui il
 *     conto esatto del capitolo C6 rende vere tutte le ipotesi e falsa la
 *     tesi, come "the invariant of loop 1 allows i = 101 where the loop
 *     ends". Un invariante troppo debole si vede così: lascia passare uno
 *     stato che il programma non raggiunge, e da cui non segue ciò che
 *     serve.
 *
 * Le funzioni dell'interfaccia (quelle che cominciano con cs_ in questo
 * capitolo e nei capitoli C11 e C12) non sono static, come quelle di
 * plot.c: i test (capitolo 24a di tests/all_tests.c) le chiamano anche
 * dove main() non le usa.
 */

/* Il verdetto su una tripla o su una richiesta (capitolo C10). Le
 * stringhe valgono fino al verdetto dopo.
 *   outcome       PROVED, REFUTED, NOT_PROVED, UNSUPPORTED, o SOLVED per una
 *                 richiesta a cui si è risposto;
 *   conditions    le condizioni di verifica, dopo la divisione (per una
 *                 richiesta, quelle dell'equivalenza della risposta);
 *   certified     quante sono dimostrate con un certificato accettato;
 *   input         REFUTED: l'ingresso, "x = 1, y = 0"; altrimenti NULL;
 *   reason        REFUTED: che cosa manca; NOT_PROVED, UNSUPPORTED: perché;
 *   certificates  i certificati accettati, uno dopo l'altro ("" se nessuno);
 *   answer        SOLVED: la risposta, una condizione in LaTeX; altrimenti NULL. */
typedef struct {
    Outcome outcome;
    int conditions, certified;
    const char *input, *reason, *certificates, *answer;
} CsVerdict;

/* Le parole di un tipo di condizione, per il motivo. */
static const char *cs_goal_kind_words(const CsGoal *g, int total) {
    switch (g->kind) {
    case CS_VC_PRE: return "the precondition gives what the program needs";
    case CS_VC_GUARD: return "the condition of the loop is defined where the invariant holds";
    case CS_VC_ASKED: return "the answer is equivalent to the condition computed";
    case CS_VC_BOUNDED: return "the measure of the loop is not negative when the body runs";
    case CS_VC_KEPT: return total ? "the body of the loop keeps the invariant and lowers the measure" : "the body of the loop keeps the invariant";
    case CS_VC_EXIT: return "the invariant and the exit of the loop give what follows";
    case CS_VC_MEASURE: return "the loop has a measure";
    }
    return "";
}

/* Mette in *s l'ingresso numero k degli ingressi piccoli, con per lettera
 * per valori: le cifre di k in base per, dalla prima lettera. */
static void cs_window_input(const CsTriple *t, long long k, int per, CsState *s) {
    for (int i = 0; i < t->letters; i++, k /= per) {
        long long j = k % per;
        long long v = t->domain[i] == CS_INT ? (j % 2 ? (j + 1) / 2 : -(j / 2)) : j + (t->domain[i] == CS_NAT);
        s->value[i] = frac_int(v);
    }
}

/* Cerca un ingresso da cui la tripla t manca la promessa (vedi in testa).
 * Ritorna 1 e lo scrive in *found, con che cosa manca in *what. */
static int cs_find_violation(const CsTriple *t, CsState *found, const char **what) {
    long long steps = CS_WINDOW_STEPS;

    /* Gli ingressi dei controesempi delle condizioni. */
    for (int i = 0; i < cs_goal_count; i++) {
        if (!cs_goals[i].values) continue;
        CsState s;
        if (!cs_read_input(t, cs_goals[i].values, &s)) {
            failure = NULL;
            continue;
        }
        if (cs_run_violates(t, &s, what, &steps)) {
            *found = s;
            return 1;
        }
    }

    /* Gli ingressi piccoli: per valori per lettera, finché ce ne stanno. */
    int per = 9;
    while (per > 2) {
        long long combinations = 1;
        for (int i = 0; i < t->letters && combinations <= CS_WINDOW_INPUTS; i++) combinations *= per;
        if (combinations <= CS_WINDOW_INPUTS) break;
        per--;
    }
    for (long long k = 0; k < CS_WINDOW_INPUTS && steps > 0; k++) {
        long long rest = k;
        for (int i = 0; i < t->letters; i++) rest /= per;
        if (rest) break;
        CsState s;
        cs_window_input(t, k, per, &s);
        if (cs_run_violates(t, &s, what, &steps)) {
            *found = s;
            return 1;
        }
    }
    return 0;
}

/* Lo spazio dei testi del verdetto, validi fino al verdetto dopo. */
static CsText cs_verdict_input, cs_verdict_reason;

/* Scrive in out perché la condizione g non vale, se Quaerens Math l'ha
 * trovata falsa: lo stato del suo controesempio, con le lettere fantasma e
 * nuove, deve rendere vere tutte le ipotesi di g e falsa la tesi, e lo
 * controlla il conto esatto del capitolo C6. Così una condizione falsa
 * dice quale stato l'invariante lascia passare e che cosa lì non segue (un
 * invariante troppo debole). Ritorna 1 se ha scritto. */
static int cs_explain(const CsTriple *t, const CsGoal *g, CsText *out) {
    if (!g->values || !g->goal) return 0;

    /* Una tripla con le lettere fantasma e nuove dichiarate, per lo stato. */
    CsTriple all = *t;
    for (int k = 0; k < t->loops + t->extras; k++) {
        int letter = k < t->loops ? t->ghost[k] : t->extra[k - t->loops];
        if (!letter || all.index[letter] >= 0) continue;
        all.index[letter] = all.letters;
        all.domain[all.letters] = k < t->loops ? CS_INT : t->extra_domain[k - t->loops];
        all.letter[all.letters++] = (char)letter;
    }
    CsState s;
    big_restart();
    failure = NULL;
    int holds = cs_read_input(&all, g->values, &s);
    for (int i = 0; i < g->hypotheses && holds; i++) holds = cs_run_holds(&all, g->hypothesis[i], &s, NULL);
    if (!holds || cs_run_holds(&all, g->goal, &s, NULL) || failure) return failure = NULL, 0;

    /* Lo stato, le ipotesi che valgono, la tesi che manca. */
    static const char *const where[] = {[CS_VC_EXIT] = " where the loop ends", [CS_VC_KEPT] = " where the body runs",
                                        [CS_VC_BOUNDED] = " where the body runs", [CS_VC_GUARD] = ""};
    if (g->loop && (g->kind == CS_VC_EXIT || g->kind == CS_VC_KEPT || g->kind == CS_VC_BOUNDED || g->kind == CS_VC_GUARD))
        cs_put(out, "the invariant of loop %d allows %s%s: ", g->loop, g->values, where[g->kind]);
    else cs_put(out, "at %s ", g->values);
    for (int i = 0; i < g->hypotheses; i++) {
        cs_put(out, "%s$", i == 0 ? "" : i + 1 < g->hypotheses ? ", " : " and ");
        cs_put_cond(out, g->hypothesis[i], CS_TRUE, 0);
        cs_put(out, "$");
    }
    if (g->hypotheses) cs_put(out, g->hypotheses == 1 ? " holds, and $" : " hold, and $");
    else cs_put(out, "$");
    cs_put_cond(out, g->goal, CS_TRUE, 0);
    cs_put(out, "$ is false");
    return !out->broken;
}

/* Decide la tripla t, letta: vedi in testa al capitolo. */
static CsVerdict cs_decide_triple(CsTriple *t) {
    CsVerdict verdict = {UNSUPPORTED, 0, 0, NULL, NULL, "", NULL};
    if (!cs_conditions_of(t)) {
        verdict.reason = cs_out_of_memory ? OUT_OF_MEMORY : "the program gives too many verification conditions";
        return verdict;
    }

    /* Le condizioni, una per una. */
    int first_missing = -1;
    for (int i = 0; i < cs_goal_count; i++) {
        cs_prove_goal(t, &cs_goals[i]);
        verdict.certified += cs_goals[i].certified;
        if (!cs_goals[i].certified && first_missing < 0) first_missing = i;
    }
    verdict.conditions = cs_goal_count;
    verdict.certificates = cs_certificates.text && !cs_certificates.broken ? cs_certificates.text : "";

    /* L'esecuzione. */
    CsState input;
    const char *what = NULL;
    if (cs_find_violation(t, &input, &what)) {
        cs_put_state(&cs_verdict_input, t, &input);
        if (first_missing < 0) {
            unjustified_steps++;
            verdict.outcome = NOT_PROVED;
            cs_put(&cs_verdict_reason, "every verification condition is proved, but the run from %s fails: %s", cs_verdict_input.text, what);
        } else {
            verdict.outcome = REFUTED;
            verdict.input = cs_verdict_input.text;
            cs_put(&cs_verdict_reason, "%s", what);
        }
        verdict.reason = cs_verdict_reason.broken ? OUT_OF_MEMORY : cs_verdict_reason.text;
        return verdict;
    }
    if (first_missing < 0) {
        verdict.outcome = PROVED;
        return verdict;
    }

    /* La prima condizione che manca, con il suo ciclo e il suo testo. */
    const CsGoal *g = &cs_goals[first_missing];
    verdict.outcome = NOT_PROVED;
    cs_put(&cs_verdict_reason, "verification condition %d", first_missing + 1);
    if (g->loop) cs_put(&cs_verdict_reason, " (loop %d: %s)", g->loop, cs_goal_kind_words(g, t->total));
    else cs_put(&cs_verdict_reason, " (%s)", cs_goal_kind_words(g, t->total));
    cs_put(&cs_verdict_reason, " is not proved: ");
    if (!cs_explain(t, g, &cs_verdict_reason)) {
        if (g->text) cs_put(&cs_verdict_reason, "$%s$: ", g->text);
        cs_put(&cs_verdict_reason, "%s", g->answer ? g->answer : "");
    }
    verdict.reason = cs_verdict_reason.broken ? OUT_OF_MEMORY : cs_verdict_reason.text;
    return verdict;
}

/* Riesegue la tripla formula dall'ingresso input, "x = 1, y = 0". Ritorna 1
 * se la tripla manca la promessa da lì (vedi cs_run_violates()), 0 se no, -1
 * se la tripla o l'ingresso non si leggono. È il controllo di chi riceve un
 * verdetto FALSO. */
int cs_replay(const char *formula, const char *input) {
    CsTriple t;
    CsState s;
    const char *what;
    long long steps = CS_RUN_STEPS;
    cs_pool_clear();
    failure = NULL;
    if (cs_read_triple(formula, &t) || t.ask || !cs_read_input(&t, input, &s)) return failure = NULL, -1;
    return cs_run_violates(&t, &s, &what, &steps);
}

/* Ritorna 1 se la tripla formula si legge. */
int cs_readable(const char *formula) {
    CsTriple t;
    cs_pool_clear();
    return cs_read_triple(formula, &t) == NULL;
}

/* Scrive in out, di size byte, le condizioni di verifica della tripla
 * triple, una per riga, come vanno a Quaerens Math (senza dimostrarle).
 * Ritorna 1 se ci stanno. */
int cs_conditions_text(const char *triple, char *out, size_t size) {
    static CsText all;
    CsTriple t;
    cs_pool_clear();
    if (cs_read_triple(triple, &t) || t.ask || !cs_conditions_of(&t)) return 0;
    cs_text_clear(&all);
    for (int i = 0; i < cs_goal_count; i++) {
        if (cs_goals[i].goal) cs_put_goal(&all, &t, &cs_goals[i]);
        cs_put(&all, "\n");
    }
    if (all.broken || all.length >= size) return 0;
    memcpy(out, all.text, all.length + 1);
    return 1;
}

/* Esegue la tripla triple dall'ingresso input senza guardare le
 * condizioni, e scrive lo stato finale in final, di size byte. Ritorna come
 * è finita l'esecuzione; CS_OUT_OF_STEPS anche se tripla o ingresso non si
 * leggono. */
CsRun cs_run_text(const char *triple, const char *input, char *final, size_t size) {
    static CsText state;
    CsTriple t;
    CsState s;
    cs_pool_clear();
    failure = NULL;
    final[0] = 0;
    if (cs_read_triple(triple, &t) || !t.body || !cs_read_input(&t, input, &s)) return failure = NULL, CS_OUT_OF_STEPS;
    big_restart();
    long long steps = CS_RUN_STEPS;
    CsRun outcome = cs_run(&t, t.body, &s, &steps);
    failure = NULL;
    cs_text_clear(&state);
    cs_put_state(&state, &t, &s);
    if (!state.broken) snprintf(final, size, "%s", state.text);
    return outcome;
}

/* =============================================================================
 * C10. LE RICHIESTE: LE CONDIZIONI COME RISPOSTE
 * ============================================================================
 *
 * Una richiesta chiede una condizione invece di un sì o di un no:
 *
 *   [?] C [Q]       la precondizione più debole wp(C, Q): ogni esecuzione di
 *                   C da uno stato in cui vale finisce, senza errori, con Q;
 *   \{?\} C \{Q\}    la precondizione liberale più debole wlp(C, Q): ogni
 *                   esecuzione che finisce, finisce senza errori con Q;
 *   \{P\} C \{?\}    la postcondizione più forte sp(C, P): vale esattamente
 *                   negli stati in cui un'esecuzione di C da P può finire;
 *   \operatorname{Def}(E)  la definizione D(E) del capitolo C7.
 *
 * IL CALCOLO (Leino, Program Proofs, capitolo 2). In un programma senza
 * cicli wp e wlp coincidono, e sono pre(C, Q) del capitolo C7: senza cicli
 * pre non usa invarianti, e ogni sua regola è un'equivalenza, non solo una
 * condizione che basta. La postcondizione più forte va in avanti:
 *
 *   sp(skip, P)      = P
 *   sp(x := e, P)    = \exists x_0 (P[x_0/x] \land D(e)[x_0/x] \land x = e[x_0/x])
 *   sp(var x, P)     = \exists x_0 P[x_0/x]
 *   sp(C1; C2, P)    = sp(C2, sp(C1, P))
 *   sp(if b ..., P)  = sp(C1, P \land D(b) \land b) \lor sp(C2, P \land D(b) \land \lnot b)
 *   sp(assert b, P)  = sp(assume b, P) = P \land D(b) \land b
 *
 * x_0 è il valore di x prima dell'assegnamento, una lettera nuova nel suo
 * insieme (con più lettere, una per ciascuna). Le lettere nuove sono tutte
 * diverse, quindi gli \exists si portano davanti: sp(C, P) è \exists V M
 * con M senza quantificatori. Allo stesso modo wp di un programma con
 * \mathbf{var} è \forall V M, con V le lettere nuove delle dichiarazioni.
 *
 * LA SEMPLIFICAZIONE. La condizione calcolata è giusta ma illeggibile:
 * (x < 20 \implies x + 3 = 22) \land (x \ge 20 \implies x + 2 = 22) è
 * x = 19 \lor x = 20. La risposta si scrive come la scriverebbe un libro,
 * con un metodo solo, che non riconosce la forma dei casi:
 *
 *   (a) ogni lato di un confronto diventa un polinomio a coefficienti
 *       interi nelle lettere e negli "atomi", i quozienti, i resti e gli
 *       xor che non si calcolano, con dentro polinomi già normali. Un
 *       quoziente per una costante m porta fuori i multipli di m:
 *       (r + m q) \operatorname{div} m = r \operatorname{div} m + q e
 *       (r + m q) \bmod m = r \bmod m, con r a coefficienti tra 0 e m - 1;
 *   (b) un confronto P \le 0, P = 0, P \ne 0 diventa "D sta in S": D è P
 *       senza la costante, diviso per il massimo comun divisore dei
 *       coefficienti e con il primo coefficiente positivo, S un intervallo
 *       di interi con al più CS_HOLES punti tolti. Dividere stringe gli
 *       estremi, perché D è intero: 2x \le 7 è x \le 3, e 2x = 7 è falso;
 *   (c) un resto r \bmod m sta tra 0 e m - 1, e la costante c di r si
 *       sposta nell'insieme: (r' + c) \bmod m \in S se e solo se
 *       r' \bmod m \in S - c, con la differenza presa modulo m (così
 *       (x + 3) \bmod 2 = 0 è x \bmod 2 = 1). Un quoziente per m > 0 si
 *       toglie: r \operatorname{div} m \in [a, b] se e solo se
 *       r \in [a m, b m + m - 1];
 *   (d) la condizione diventa una disgiunzione di casi, ognuno una
 *       congiunzione di "D \in S" (la forma normale disgiuntiva); i
 *       confronti sullo stesso D si intersecano, e un caso con un insieme
 *       vuoto sparisce;
 *   (e) le lettere di V si eliminano caso per caso (sotto);
 *   (f) un caso che ne contiene un altro (meno vincoli, insiemi più
 *       grandi) lo assorbe, e due casi uguali tranne un insieme si
 *       uniscono se l'unione è ancora un intervallo con pochi buchi:
 *       x \le 4 \lor x \ge 6 è x \ne 5;
 *   (g) in ogni caso, le uguaglianze lineari tra lettere sono un sistema:
 *       l'eliminazione di Gauss dice quali lettere fissa a un numero
 *       (x + y = 10 \land x - y = 4 è x = 7 \land y = 3), e il valore
 *       prende il posto della lettera negli altri confronti;
 *   (h) la risposta è la più corta, contando i confronti, tra questa e la
 *       condizione calcolata con i soli confronti riscritti come in (b),
 *       che a volte è già la forma migliore: b \ne 0 \land
 *       (a \operatorname{div} b < 10 \lor d \ne 0).
 *
 * L'eliminazione di una lettera v da un caso (\exists v, sugli interi):
 *
 *   (e1) se il caso ha un'uguaglianza a v + R = c, con v fuori da R, allora
 *        v = (c - R) / a: con a = \pm 1 si sostituisce; altrimenti
 *        v = (\pm(c - R)) \operatorname{div} |a| insieme alla condizione
 *        (\pm(c - R)) \bmod |a| = 0, che dice che la divisione è esatta;
 *   (e2) se v compare solo come \pm v + R in intervalli senza buchi, ogni
 *        confronto dà a v un limite inferiore L_i o superiore U_j, e
 *        \exists v (L_i \le v \le U_j per ogni i, j) vale se e solo se
 *        L_i \le U_j per ogni i e j (Fourier e Motzkin: i limiti sono
 *        interi, e il più grande degli L_i è un v che va bene). Il valore
 *        di v che si annota è l'unico limite inferiore, o l'unico
 *        superiore se di inferiori non ce ne sono;
 *   (e3) altrimenti la richiesta non si semplifica, e il verdetto lo dice.
 *
 * Una lettera di V in \mathbb{N}_{0} o \mathbb{N} riceve prima il
 * confronto del suo insieme, così l'eliminazione resta sugli interi.
 *
 * IL CONTROLLO. La risposta A vale solo se Quaerens Math dimostra, con
 * certificati accettati, che è equivalente alla condizione calcolata.
 * Senza V le condizioni sono M \implies A e A \implies M. Con
 * sp = \exists V M, P_j i casi dopo l'eliminazione e W_j i valori delle
 * lettere eliminate nel caso j (i testimoni: la sostituzione di (e1), il
 * limite di (e2)), le condizioni sono
 *
 *   M \implies A                         (per ogni V: \exists V M \implies A)
 *   A \implies P_1 \lor \ldots \lor P_k
 *   P_j \implies M[W_j/V] \land T(V, W_j)    (per ogni j)
 *
 * e le ultime insieme danno A \implies \exists V M: in ogni caso W_j è un
 * valore di V, nel suo insieme, che rende vera M. Per wp = \forall V M lo
 * stesso con \lnot M e \lnot A. Ogni condizione si rilegge e va a Quaerens
 * Math come quelle del capitolo C7; anche la risposta si rilegge con il
 * lettore di questo file e si confronta con l'albero da cui è scritta.
 * Se una condizione manca il verdetto è NON DIMOSTRATO: la condizione
 * calcolata non si presenta mai come risposta semplificata.
 *
 * Per wp, wlp e \operatorname{Def} senza \mathbf{var} c'è anche il
 * controllo delle esecuzioni: sugli ingressi piccoli il programma, o
 * l'espressione, si esegue, e la risposta deve valere esattamente dove
 * l'esecuzione finisce bene. Un disaccordo vuol dire che il calcolo o la
 * dimostrazione hanno sbagliato: NON DIMOSTRATO, e unjustified_steps sale.
 *
 * Le richieste su programmi con cicli non si calcolano: la condizione di
 * un ciclo è un punto fisso, che i libri chiedono di trovare come
 * invariante, e con l'invariante si scrive la tripla.
 */

#define CS_TERMS 24   /* termini di un polinomio, al più */
#define CS_DEGREE 6   /* fattori di un monomio, al più */
#define CS_ATOMS 96   /* lettere e atomi diversi di una richiesta, al più */
#define CS_CASES 64   /* casi della forma normale disgiuntiva, al più */
#define CS_PARTS 32   /* confronti di un caso, al più */
#define CS_HOLES 8    /* punti tolti da un intervallo, al più */
#define CS_BOUND 32   /* lettere da eliminare, al più */

/* Un monomio: coef per il prodotto degli atomi atom[0..degree - 1], in
 * ordine crescente e ripetuti per le potenze (x^{2} è x, x). Gli atomi sono
 * i posti di cs_atom[]. */
typedef struct {
    Frac coef;
    int degree;
    unsigned char atom[CS_DEGREE];
} CsMono;

/* Un polinomio: terms monomi con coefficiente diverso da zero, in ordine
 * (grado decrescente, poi atomi crescenti: la costante è l'ultima). */
typedef struct {
    int terms;
    CsMono term[CS_TERMS];
} CsPoly;

/* Un insieme di interi: l'intervallo da lo (se low) a hi (se high), senza
 * i punti hole[0..holes - 1], in ordine e strettamente dentro. */
typedef struct {
    int low, high;
    Frac lo, hi;
    int holes;
    Frac hole[CS_HOLES];
} CsSet;

/* Un caso: la congiunzione di "dim[i] \in set[i]" per i < parts, con dim
 * diversi e normali (vedi (b)); dead se è falso. Per l'eliminazione (e):
 * gone[k] è una lettera eliminata, witness[k] il suo valore, k < gones,
 * nell'ordine dell'eliminazione (un valore può nominare le lettere
 * eliminate dopo). */
typedef struct {
    int parts, dead, gones;
    const CsPoly *dim[CS_PARTS];
    CsSet set[CS_PARTS];
    int gone[CS_BOUND];
    const CsExpr *witness[CS_BOUND];
} CsCase;

/* Una disgiunzione di casi. */
typedef struct {
    int count;
    CsCase *item[CS_CASES];
} CsCases;

/* Lo stato di una semplificazione: la tripla, le lettere di V segnate in
 * cs_bound[], quelle che il programma assegna in cs_written[], gli atomi
 * (le lettere della tripla, nell'ordine del prefisso, poi gli atomi
 * nell'ordine in cui si incontrano), e il primo motivo per cui la
 * semplificazione non va avanti. */
static const CsTriple *cs_ask_triple;
static char cs_bound[128], cs_written[128];
static const CsExpr *cs_atom[CS_ATOMS];
static int cs_atoms;
static const char *cs_give_up_why;

/* Annota il primo motivo per cui la semplificazione si ferma. */
static void cs_give_up(const char *why) {
    if (!cs_give_up_why) cs_give_up_why = why;
}

/* Ritorna il posto dell'atomo e (una lettera, o un quoziente, un resto, uno
 * xor normali) in cs_atom[], aggiungendolo se manca. */
static int cs_atom_of(const CsExpr *e) {
    for (int i = 0; i < cs_atoms; i++)
        if (cs_expr_same(cs_atom[i], e)) return i;
    if (cs_atoms == CS_ATOMS) {
        cs_give_up("there are too many different terms");
        return 0;
    }
    cs_atom[cs_atoms] = e;
    return cs_atoms++;
}

/* Confronta i monomi a e b nell'ordine dei polinomi. */
static int cs_mono_cmp(const CsMono *a, const CsMono *b) {
    if (a->degree != b->degree) return b->degree - a->degree;
    for (int i = 0; i < a->degree; i++)
        if (a->atom[i] != b->atom[i]) return a->atom[i] - b->atom[i];
    return 0;
}

/* Aggiunge c per il monomio di m a p, al suo posto. */
static void cs_poly_put(CsPoly *p, Frac c, const CsMono *m) {
    if (frac_is_zero(c)) return;
    int i = 0;
    while (i < p->terms && cs_mono_cmp(&p->term[i], m) < 0) i++;
    if (i < p->terms && cs_mono_cmp(&p->term[i], m) == 0) {
        p->term[i].coef = frac_add(p->term[i].coef, c);
        if (frac_is_zero(p->term[i].coef)) {
            memmove(&p->term[i], &p->term[i + 1], sizeof *p->term * (size_t)(p->terms - i - 1));
            p->terms--;
        }
        return;
    }
    if (p->terms == CS_TERMS) {
        cs_give_up("a polynomial has too many terms");
        return;
    }
    memmove(&p->term[i + 1], &p->term[i], sizeof *p->term * (size_t)(p->terms - i));
    p->term[i] = *m;
    p->term[i].coef = c;
    p->terms++;
}

/* Il polinomio costante c, e quello dell'atomo id. */
static CsPoly cs_poly_number(Frac c) {
    CsPoly p = {0};
    CsMono one = {0};
    cs_poly_put(&p, c, &one);
    return p;
}
static CsPoly cs_poly_atom(int id) {
    CsPoly p = {0};
    CsMono m = {0};
    m.degree = 1;
    m.atom[0] = (unsigned char)id;
    cs_poly_put(&p, frac_int(1), &m);
    return p;
}

/* p += scale q. */
static void cs_poly_add(CsPoly *p, const CsPoly *q, Frac scale) {
    for (int i = 0; i < q->terms; i++) cs_poly_put(p, frac_mul(scale, q->term[i].coef), &q->term[i]);
}

/* Ritorna a b: ogni monomio per ogni monomio, unendo gli atomi in ordine. */
static CsPoly cs_poly_mul(const CsPoly *a, const CsPoly *b) {
    CsPoly p = {0};
    for (int i = 0; i < a->terms; i++)
        for (int j = 0; j < b->terms; j++) {
            const CsMono *x = &a->term[i], *y = &b->term[j];
            CsMono m = {0};
            if (x->degree + y->degree > CS_DEGREE) {
                cs_give_up("a product has too many factors");
                return p;
            }
            int u = 0, v = 0;
            while (u < x->degree || v < y->degree)
                m.atom[m.degree++] = v >= y->degree || (u < x->degree && x->atom[u] <= y->atom[v]) ? x->atom[u++] : y->atom[v++];
            cs_poly_put(&p, frac_mul(x->coef, y->coef), &m);
        }
    return p;
}

/* Se p è una costante la mette in *c e ritorna 1. */
static int cs_poly_constant(const CsPoly *p, Frac *c) {
    if (p->terms > 1 || (p->terms == 1 && p->term[0].degree)) return 0;
    *c = p->terms ? p->term[0].coef : frac_int(0);
    return 1;
}

/* Ritorna 1 se a e b sono lo stesso polinomio. */
static int cs_poly_same(const CsPoly *a, const CsPoly *b) {
    if (a->terms != b->terms) return 0;
    for (int i = 0; i < a->terms; i++)
        if (cs_mono_cmp(&a->term[i], &b->term[i]) || !frac_same(a->term[i].coef, b->term[i].coef)) return 0;
    return 1;
}

/* Ritorna l'espressione del polinomio p: prima i termini positivi, poi i
 * negativi, ognuno nel suo ordine (32 - x, non -x + 32), il coefficiente
 * davanti, le potenze con l'esponente. */
static const CsExpr *cs_expr_of_poly(const CsPoly *p) {
    const CsExpr *sum = NULL;
    for (int n = 0; n < 2 * p->terms; n++) {
        const CsMono *m = &p->term[n % p->terms];
        if ((frac_sign(m->coef) > 0) != (n < p->terms)) continue;
        Frac size = frac_sign(m->coef) < 0 ? frac_neg(m->coef) : m->coef;
        const CsExpr *product = NULL;
        for (int k = 0; k < m->degree;) {
            int power = 1;
            while (k + power < m->degree && m->atom[k + power] == m->atom[k]) power++;
            const CsExpr *factor = cs_atom[m->atom[k]];
            if (power > 1) {
                char digits[4];
                snprintf(digits, sizeof digits, "%d", power);
                factor = cs_expr_binary(CS_POW, factor, cs_expr_number(digits, strlen(digits)));
            }
            product = product ? cs_expr_binary(CS_MUL, product, factor) : factor;
            k += power;
        }
        if (!product) product = cs_expr_of_frac(size);
        else if (!frac_same(size, frac_int(1))) product = cs_expr_binary(CS_MUL, cs_expr_of_frac(size), product);
        if (!sum) sum = frac_sign(m->coef) < 0 ? cs_expr_neg(product) : product;
        else sum = cs_expr_binary(frac_sign(m->coef) < 0 ? CS_SUB : CS_ADD, sum, product);
    }
    return sum ? sum : cs_expr_number("0", 1);
}

static CsPoly cs_poly_of(const CsExpr *e);

/* Il polinomio di un quoziente o di un resto e: vedi (a) in testa. La
 * divisione per zero segue la convenzione di Quaerens Math (capitolo C6),
 * perché le condizioni la dicono già fuori con D. */
static CsPoly cs_poly_division(const CsExpr *e) {
    CsPoly a = cs_poly_of(e->a), b = cs_poly_of(e->b);
    Frac d;
    if (!cs_poly_constant(&b, &d))
        return cs_poly_atom(cs_atom_of(cs_expr_node(e->kind, cs_expr_of_poly(&a), cs_expr_of_poly(&b))));
    if (frac_is_zero(d)) return e->kind == CS_DIV ? cs_poly_number(frac_int(0)) : a;

    /* a = r + m q, con m = |d| e i coefficienti di r tra 0 e m - 1;
     * a \operatorname{div} (-m) = -(a \operatorname{div} m), a \bmod (-m) = a \bmod m. */
    int negative = frac_sign(d) < 0;
    Frac m = negative ? frac_neg(d) : d, c;
    CsPoly r = {0}, q = {0};
    for (int i = 0; i < a.terms; i++) {
        Frac quotient, rest;
        if (!frac_euclid(a.term[i].coef, m, &quotient, &rest)) {
            cs_give_up("a coefficient is not an integer");
            continue;
        }
        cs_poly_put(&r, rest, &a.term[i]);
        cs_poly_put(&q, quotient, &a.term[i]);
    }
    if (e->kind == CS_MOD)
        return cs_poly_constant(&r, &c) ? r : cs_poly_atom(cs_atom_of(cs_expr_node(CS_MOD, cs_expr_of_poly(&r), cs_expr_of_frac(m))));
    if (!cs_poly_constant(&r, &c)) {
        CsPoly atom = cs_poly_atom(cs_atom_of(cs_expr_node(CS_DIV, cs_expr_of_poly(&r), cs_expr_of_frac(m))));
        cs_poly_add(&q, &atom, frac_int(1));
    }
    if (!negative) return q;
    CsPoly opposite = {0};
    cs_poly_add(&opposite, &q, frac_int(-1));
    return opposite;
}

/* Il polinomio di e: vedi (a) in testa. */
static CsPoly cs_poly_of(const CsExpr *e) {
    switch (e->kind) {
    case CS_NUM: return cs_poly_number(cs_frac_of_digits(e->digits));
    case CS_VAR: return cs_poly_atom(cs_atom_of(e));
    case CS_NEG: {
        CsPoly p = {0}, a = cs_poly_of(e->a);
        cs_poly_add(&p, &a, frac_int(-1));
        return p;
    }
    case CS_ADD: case CS_SUB: {
        CsPoly p = cs_poly_of(e->a), b = cs_poly_of(e->b);
        cs_poly_add(&p, &b, frac_int(e->kind == CS_ADD ? 1 : -1));
        return p;
    }
    case CS_MUL: {
        CsPoly a = cs_poly_of(e->a), b = cs_poly_of(e->b);
        return cs_poly_mul(&a, &b);
    }
    case CS_POW: {
        CsPoly base = cs_poly_of(e->a), p = cs_poly_number(frac_int(1));
        Frac n = cs_frac_of_digits(e->b->digits);
        if (frac_cmp(n, frac_int(CS_DEGREE)) > 0) {
            cs_give_up("a power has too large an exponent");
            return p;
        }
        for (long long i = frac_floor(n); i > 0; i--) p = cs_poly_mul(&p, &base);
        return p;
    }
    case CS_DIV: case CS_MOD: return cs_poly_division(e);
    case CS_XOR: {
        CsPoly a = cs_poly_of(e->a), b = cs_poly_of(e->b);
        Frac x, y, r;
        if (cs_poly_constant(&a, &x) && cs_poly_constant(&b, &y) && frac_xor(x, y, &r)) return cs_poly_number(r);
        return cs_poly_atom(cs_atom_of(cs_expr_node(CS_XOR, cs_expr_of_poly(&a), cs_expr_of_poly(&b))));
    }
    }
    return cs_poly_number(frac_int(0));
}

/* Parte intera inferiore e superiore di a / b, con b > 0. */
static Frac cs_floor_div(Frac a, Frac b) {
    return frac_int(frac_floor(frac_div(a, b)));
}
static Frac cs_ceil_div(Frac a, Frac b) {
    return frac_neg(cs_floor_div(frac_neg(a), b));
}

/* Ritorna 1 se v sta nell'insieme s. */
static int cs_set_has(const CsSet *s, Frac v) {
    if ((s->low && frac_cmp(v, s->lo) < 0) || (s->high && frac_cmp(v, s->hi) > 0)) return 0;
    for (int i = 0; i < s->holes; i++)
        if (frac_same(s->hole[i], v)) return 0;
    return 1;
}

/* Ritorna 1 se s è vuoto. */
static int cs_set_empty(const CsSet *s) {
    return s->low && s->high && frac_cmp(s->lo, s->hi) > 0;
}

/* Rimette s in forma: i buchi fuori dall'intervallo spariscono, quelli
 * sugli estremi li spostano, gli altri vanno in ordine e senza doppioni. */
static void cs_set_tidy(CsSet *s) {
    for (int moved = 1; moved && !cs_set_empty(s);) {
        moved = 0;
        for (int i = 0; i < s->holes; i++) {
            if (s->low && frac_same(s->hole[i], s->lo)) s->lo = frac_add(s->lo, frac_int(1)), moved = 1;
            if (s->high && frac_same(s->hole[i], s->hi)) s->hi = frac_add(s->hi, frac_int(-1)), moved = 1;
        }
    }
    int kept = 0;
    for (int i = 0; i < s->holes; i++) {
        Frac h = s->hole[i];
        if ((s->low && frac_cmp(h, s->lo) <= 0) || (s->high && frac_cmp(h, s->hi) >= 0)) continue;
        int j = kept;
        while (j > 0 && frac_cmp(s->hole[j - 1], h) > 0) j--;
        if (j > 0 && frac_same(s->hole[j - 1], h)) continue;
        memmove(&s->hole[j + 1], &s->hole[j], sizeof *s->hole * (size_t)(kept - j));
        s->hole[j] = h;
        kept++;
    }
    s->holes = kept;
}

/* Gli insiemi più semplici: tutti gli interi, un intervallo, un punto. */
static CsSet cs_set_all(void) {
    CsSet s;
    memset(&s, 0, sizeof s);
    return s;
}
static CsSet cs_set_range(int low, Frac lo, int high, Frac hi) {
    CsSet s = cs_set_all();
    s.low = low, s.high = high;
    if (low) s.lo = lo;
    if (high) s.hi = hi;
    return s;
}
static CsSet cs_set_point(Frac v) {
    return cs_set_range(1, v, 1, v);
}

/* Ritorna a \cap b. Troppi buchi fermano la semplificazione. */
static CsSet cs_set_meet(const CsSet *a, const CsSet *b) {
    CsSet s = *a;
    if (b->low && (!s.low || frac_cmp(b->lo, s.lo) > 0)) s.low = 1, s.lo = b->lo;
    if (b->high && (!s.high || frac_cmp(b->hi, s.hi) < 0)) s.high = 1, s.hi = b->hi;
    for (int i = 0; i < b->holes; i++) {
        if (s.holes == CS_HOLES) cs_set_tidy(&s);
        if (s.holes == CS_HOLES) {
            cs_give_up("a set has too many holes");
            break;
        }
        s.hole[s.holes++] = b->hole[i];
    }
    cs_set_tidy(&s);
    return s;
}

/* Ritorna 1 se a \subseteq b (a non vuoto). */
static int cs_set_within(const CsSet *a, const CsSet *b) {
    if (b->low && (!a->low || frac_cmp(a->lo, b->lo) < 0)) return 0;
    if (b->high && (!a->high || frac_cmp(a->hi, b->hi) > 0)) return 0;
    for (int i = 0; i < b->holes; i++)
        if (cs_set_has(a, b->hole[i])) return 0;
    return 1;
}

/* Mette in *out a \cup b e ritorna 1, se è ancora un intervallo con al
 * più CS_HOLES buchi: i buchi possibili sono quelli di a e di b e i punti
 * tra i due intervalli, se sono staccati. */
static int cs_set_join(const CsSet *a, const CsSet *b, CsSet *out) {
    CsSet s = cs_set_range(a->low && b->low, a->low && b->low ? (frac_cmp(a->lo, b->lo) < 0 ? a->lo : b->lo) : frac_int(0), a->high && b->high,
                           a->high && b->high ? (frac_cmp(a->hi, b->hi) > 0 ? a->hi : b->hi) : frac_int(0));
    Frac candidate[3 * CS_HOLES];
    int count = 0;
    for (int i = 0; i < a->holes; i++) candidate[count++] = a->hole[i];
    for (int i = 0; i < b->holes; i++) candidate[count++] = b->hole[i];
    for (int turn = 0; turn < 2; turn++) {
        const CsSet *left = turn ? b : a, *right = turn ? a : b;
        if (!left->high || !right->low || frac_cmp(left->hi, right->lo) >= 0) continue;
        Frac gap = frac_add(right->lo, frac_neg(left->hi));
        if (frac_cmp(gap, frac_int(CS_HOLES + 1)) > 0) return 0;
        for (Frac p = frac_add(left->hi, frac_int(1)); frac_cmp(p, right->lo) < 0; p = frac_add(p, frac_int(1))) candidate[count++] = p;
    }
    for (int i = 0; i < count; i++) {
        if (cs_set_has(a, candidate[i]) || cs_set_has(b, candidate[i])) continue;
        if (s.holes == CS_HOLES) return 0;
        s.hole[s.holes++] = candidate[i];
    }
    cs_set_tidy(&s);
    *out = s;
    return 1;
}

/* Ritorna 1 se a e b sono lo stesso insieme. */
static int cs_set_same(const CsSet *a, const CsSet *b) {
    return cs_set_within(a, b) && cs_set_within(b, a);
}

/* Ritorna \{x : g x + k \in s\}, con g intero diverso da zero (vedi (b) in
 * testa): si toglie k, si cambia verso se g < 0, si divide stringendo. */
static CsSet cs_set_solve(const CsSet *s, Frac g, Frac k) {
    CsSet r = cs_set_all();
    int negative = frac_sign(g) < 0;
    Frac size = negative ? frac_neg(g) : g;
    int low = negative ? s->high : s->low, high = negative ? s->low : s->high;
    Frac lo = frac_int(0), hi = frac_int(0);
    if (low) lo = frac_add(negative ? s->hi : s->lo, frac_neg(k)), lo = negative ? frac_neg(lo) : lo;
    if (high) hi = frac_add(negative ? s->lo : s->hi, frac_neg(k)), hi = negative ? frac_neg(hi) : hi;
    r = cs_set_range(low, low ? cs_ceil_div(lo, size) : lo, high, high ? cs_floor_div(hi, size) : hi);
    for (int i = 0; i < s->holes; i++) {
        Frac h = frac_add(s->hole[i], frac_neg(k));
        if (negative) h = frac_neg(h);
        Frac q = frac_div(h, size);
        if (frac_is_int(q) && r.holes < CS_HOLES) r.hole[r.holes++] = q;
    }
    cs_set_tidy(&r);
    return r;
}

/* L'insieme naturale dei valori di d: tutti gli interi, ma [0, \infty) o
 * [1, \infty) per una lettera libera di \mathbb{N}_{0} o \mathbb{N}, e
 * [0, m - 1] per un resto modulo m. Un vincolo che lo contiene è vero. */
static CsSet cs_natural(const CsPoly *d) {
    if (d->terms != 1 || d->term[0].degree != 1 || !frac_same(d->term[0].coef, frac_int(1))) return cs_set_all();
    const CsExpr *a = cs_atom[d->term[0].atom[0]];
    Frac m;
    if (a->kind == CS_VAR && !cs_bound[a->letter]) {
        const CsTriple *t = cs_ask_triple;
        CsDomain domain = CS_INT;
        if (t->index[a->letter] >= 0) domain = t->domain[t->index[a->letter]];
        if (domain != CS_INT) return cs_set_range(1, frac_int(domain == CS_NAT), 0, frac_int(0));
    }
    if (a->kind == CS_MOD && cs_expr_constant(a->b, &m)) return cs_set_range(1, frac_int(0), 1, frac_add(m, frac_int(-1)));
    return cs_set_all();
}

/* Mette "d \in s" nel caso k: con un altro vincolo sullo stesso d si
 * intersecano; un insieme vuoto uccide il caso, uno che contiene
 * l'insieme naturale di d non si scrive. */
static void cs_case_put(CsCase *k, const CsPoly *d, CsSet s) {
    CsSet natural = cs_natural(d);
    for (int i = 0; i < k->parts; i++)
        if (cs_poly_same(k->dim[i], d)) {
            s = cs_set_meet(&s, &k->set[i]);
            k->parts--;
            memmove(&k->dim[i], &k->dim[i + 1], sizeof *k->dim * (size_t)(k->parts - i));
            memmove(&k->set[i], &k->set[i + 1], sizeof *k->set * (size_t)(k->parts - i));
            break;
        }
    s = cs_set_meet(&s, &natural);
    if (cs_set_empty(&s)) {
        k->dead = 1;
        return;
    }
    if (cs_set_within(&natural, &s)) return;
    if (k->parts == CS_PARTS) {
        cs_give_up("a case has too many comparisons");
        return;
    }
    CsPoly *copy = cs_alloc(sizeof *copy);
    if (!copy) return;
    *copy = *d;
    k->dim[k->parts] = copy;
    k->set[k->parts++] = s;
}

/* Mette "p \in s" nel caso k: vedi (b) e (c) in testa al capitolo. depth
 * conta le regole di (c) già applicate, che non tornano mai indietro. */
static void cs_case_add(CsCase *k, const CsPoly *p, CsSet s, int depth) {
    if (k->dead) return;

    /* p = g D + c, con D normale. */
    CsPoly d = *p;
    Frac c = frac_int(0), g = frac_int(0), m;
    if (d.terms && !d.term[d.terms - 1].degree) c = d.term[--d.terms].coef;
    if (!d.terms) {
        if (!cs_set_has(&s, c)) k->dead = 1;
        return;
    }
    for (int i = 0; i < d.terms; i++) g = frac_gcd(g, d.term[i].coef);
    if (frac_sign(d.term[0].coef) < 0) g = frac_neg(g);
    for (int i = 0; i < d.terms; i++) d.term[i].coef = frac_div(d.term[i].coef, g);
    s = cs_set_solve(&s, g, c);
    if (cs_set_empty(&s)) {
        k->dead = 1;
        return;
    }

    /* (c): un resto o un quoziente per una costante, da solo. */
    const CsExpr *a = cs_atom[d.term[0].atom[0]];
    if (d.terms == 1 && d.term[0].degree == 1 && frac_same(d.term[0].coef, frac_int(1)) && depth < 8 &&
        (a->kind == CS_MOD || a->kind == CS_DIV) && cs_expr_constant(a->b, &m)) {
        CsPoly r = cs_poly_of(a->a);
        Frac shift;
        if (a->kind == CS_DIV && !s.holes) {
            CsSet t = cs_set_range(s.low, s.low ? frac_mul(s.lo, m) : s.lo, s.high,
                                   s.high ? frac_add(frac_mul(s.hi, m), frac_add(m, frac_int(-1))) : s.hi);
            cs_case_add(k, &r, t, depth + 1);
            return;
        }
        if (a->kind == CS_MOD && r.terms && !r.term[r.terms - 1].degree && frac_cmp(m, frac_int(64)) <= 0) {
            /* I resti v di S, spostati: (v - c) \bmod m, raccolti come
             * intervallo [primo, ultimo] con i buchi in mezzo. */
            CsSet natural = cs_natural(&d), t = cs_set_all();
            CsSet within = cs_set_meet(&s, &natural);
            shift = r.term[r.terms - 1].coef;
            char hit[64] = {0};
            long long size = frac_floor(m), first = -1, last = -1;
            for (long long v = 0; v < size; v++)
                if (cs_set_has(&within, frac_int(v))) {
                    Frac q, rest;
                    frac_euclid(frac_add(frac_int(v), frac_neg(shift)), m, &q, &rest);
                    hit[frac_floor(rest)] = 1;
                }
            for (long long v = 0; v < size; v++)
                if (hit[v]) last = v, first = first < 0 ? v : first;
            if (first < 0) {
                k->dead = 1;
                return;
            }
            t = cs_set_range(1, frac_int(first), 1, frac_int(last));
            int missing = 0;
            for (long long v = first; v <= last; v++)
                if (!hit[v] && ++missing <= CS_HOLES) t.hole[t.holes++] = frac_int(v);
            if (missing <= CS_HOLES) {
                r.terms--;
                CsPoly inner = cs_poly_of(cs_expr_node(CS_MOD, cs_expr_of_poly(&r), a->b));
                cs_set_tidy(&t);
                cs_case_add(k, &inner, t, depth + 1);
                return;
            }
        }
    }
    cs_case_put(k, &d, s);
}

/* Ritorna un caso nuovo, copia di k (o vuoto, cioè vero, se k è NULL). */
static CsCase *cs_case_copy(const CsCase *k) {
    CsCase *copy = cs_alloc(sizeof *copy);
    if (!copy) {
        cs_give_up(OUT_OF_MEMORY);
        static CsCase spare;
        memset(&spare, 0, sizeof spare);
        return &spare;
    }
    if (k) *copy = *k;
    return copy;
}

/* Mette il confronto c (un C_CMP) nel caso k. */
static void cs_case_compare(CsCase *k, const CsCond *c) {
    CsPoly p = cs_poly_of(c->left), q = cs_poly_of(c->right);
    CsSet s;
    switch (c->relation) {
    case CS_EQ: s = cs_set_point(frac_int(0)); break;
    case CS_NE: s = cs_set_all(), s.holes = 1, s.hole[0] = frac_int(0); break;
    case CS_LT: s = cs_set_range(0, frac_int(0), 1, frac_int(-1)); break;
    case CS_LE: s = cs_set_range(0, frac_int(0), 1, frac_int(0)); break;
    case CS_GT: s = cs_set_range(1, frac_int(1), 0, frac_int(0)); break;
    default: s = cs_set_range(1, frac_int(0), 0, frac_int(0)); break;
    }
    cs_poly_add(&p, &q, frac_int(-1));
    cs_case_add(k, &p, s, 0);
}

/* Mette in *out i casi di c, la forma normale disgiuntiva di (d) in testa:
 * vero è un caso senza vincoli, falso nessun caso, \land il prodotto dei
 * casi, \lor l'unione, a \implies b è \lnot a \lor b. */
static void cs_cases_of(const CsCond *c, CsCases *out) {
    out->count = 0;
    switch (c->kind) {
    case CS_TRUE: out->item[out->count++] = cs_case_copy(NULL); return;
    case CS_FALSE: return;
    case CS_CMP: {
        CsCase *k = cs_case_copy(NULL);
        cs_case_compare(k, c);
        if (!k->dead) out->item[out->count++] = k;
        return;
    }
    case CS_OR: case CS_IMPLIES: {
        CsCases *b = cs_alloc(sizeof *b);
        if (!b) {
            cs_give_up(OUT_OF_MEMORY);
            return;
        }
        cs_cases_of(c->kind == CS_OR ? c->a : cs_cond_not(c->a), out);
        cs_cases_of(c->b, b);
        for (int i = 0; i < b->count; i++) {
            if (out->count == CS_CASES) {
                cs_give_up("the condition has too many cases");
                return;
            }
            out->item[out->count++] = b->item[i];
        }
        return;
    }
    case CS_AND: {
        CsCases *a = cs_alloc(sizeof *a), *b = cs_alloc(sizeof *b);
        if (!a || !b) {
            cs_give_up(OUT_OF_MEMORY);
            return;
        }
        cs_cases_of(c->a, a);
        cs_cases_of(c->b, b);
        for (int i = 0; i < a->count; i++)
            for (int j = 0; j < b->count; j++) {
                CsCase *k = cs_case_copy(a->item[i]);
                for (int p = 0; p < b->item[j]->parts && !k->dead; p++) cs_case_put(k, b->item[j]->dim[p], b->item[j]->set[p]);
                if (k->dead) continue;
                if (out->count == CS_CASES) {
                    cs_give_up("the condition has too many cases");
                    return;
                }
                out->item[out->count++] = k;
            }
        return;
    }
    }
}

/* Come la lettera v sta nel polinomio p: 0 se non c'è, 1 se solo nel
 * monomio v di grado uno, con il coefficiente in *coef; 2 altrimenti (in
 * un prodotto, in una potenza o dentro un atomo). */
static int cs_poly_letter(const CsPoly *p, int v, Frac *coef) {
    int seen = 0;
    for (int i = 0; i < p->terms; i++)
        for (int f = 0; f < p->term[i].degree; f++) {
            const CsExpr *a = cs_atom[p->term[i].atom[f]];
            char used[128] = {0};
            cs_expr_letters(a, used);
            if (!used[v]) continue;
            if (a->kind != CS_VAR || p->term[i].degree != 1) return 2;
            *coef = p->term[i].coef;
            seen = 1;
        }
    return seen;
}

/* Ritorna il caso k con v al posto di value, senza il vincolo skip (-1 per
 * nessuno): ogni vincolo che nomina v si riscrive e torna normale. */
static CsCase *cs_case_subst(const CsCase *k, int skip, int v, const CsExpr *value) {
    CsCase *r = cs_case_copy(NULL);
    r->gones = k->gones;
    memcpy(r->gone, k->gone, sizeof r->gone);
    memcpy(r->witness, k->witness, sizeof r->witness);
    for (int i = 0; i < k->parts && !r->dead; i++) {
        Frac coef;
        if (i == skip) continue;
        if (!cs_poly_letter(k->dim[i], v, &coef)) {
            cs_case_put(r, k->dim[i], k->set[i]);
            continue;
        }
        CsPoly p = cs_poly_of(cs_expr_subst(cs_expr_of_poly(k->dim[i]), 1, &v, &value));
        cs_case_add(r, &p, k->set[i], 0);
    }
    return r;
}

/* Annota nel caso k che v vale value. */
static void cs_case_witness(CsCase *k, int v, const CsExpr *value) {
    if (k->gones == CS_BOUND) {
        cs_give_up("there are too many letters to eliminate");
        return;
    }
    k->gone[k->gones] = v;
    k->witness[k->gones++] = value;
}

/* Elimina la lettera v dal caso k, \exists v: vedi (e) in testa. Ritorna
 * il caso nuovo, con il valore di v annotato, o NULL se v non si elimina. */
static CsCase *cs_case_eliminate(const CsCase *k, int v) {
    Frac a;

    /* (e1): un'uguaglianza a v + R = c. */
    for (int i = 0; i < k->parts; i++) {
        const CsSet *s = &k->set[i];
        if (!s->low || !s->high || !frac_same(s->lo, s->hi) || cs_poly_letter(k->dim[i], v, &a) != 1) continue;
        CsPoly rest = *k->dim[i], v_alone = cs_poly_atom(cs_atom_of(cs_expr_letter(v)));
        cs_poly_add(&rest, &v_alone, frac_neg(a));
        CsPoly value = cs_poly_number(s->lo);
        cs_poly_add(&value, &rest, frac_int(-1));
        int negative = frac_sign(a) < 0;
        Frac size = negative ? frac_neg(a) : a;
        CsPoly signed_value = {0};
        cs_poly_add(&signed_value, &value, frac_int(negative ? -1 : 1));
        const CsExpr *top = cs_expr_of_poly(&signed_value), *w = top;
        if (!frac_same(size, frac_int(1))) w = cs_expr_node(CS_DIV, top, cs_expr_of_frac(size));
        CsCase *r = cs_case_subst(k, i, v, w);
        if (w != top) {
            CsPoly exact = cs_poly_of(cs_expr_node(CS_MOD, top, cs_expr_of_frac(size)));
            cs_case_add(r, &exact, cs_set_point(frac_int(0)), 0);
        }
        cs_case_witness(r, v, w);
        return r;
    }

    /* (e2): i limiti di \pm v + R negli intervalli. */
    const CsPoly *lower[CS_PARTS], *upper[CS_PARTS];
    int lowers = 0, uppers = 0;
    CsCase *r = cs_case_copy(NULL);
    r->gones = k->gones;
    memcpy(r->gone, k->gone, sizeof r->gone);
    memcpy(r->witness, k->witness, sizeof r->witness);
    for (int i = 0; i < k->parts; i++) {
        int use = cs_poly_letter(k->dim[i], v, &a);
        if (!use) {
            cs_case_put(r, k->dim[i], k->set[i]);
            continue;
        }
        const CsSet *s = &k->set[i];
        if (use == 2 || s->holes || !(frac_same(a, frac_int(1)) || frac_same(a, frac_int(-1)))) return NULL;

        /* a v + R \in [lo, hi]: con a = 1, lo - R \le v \le hi - R; con
         * a = -1, R - hi \le v \le R - lo. */
        CsPoly rest = *k->dim[i], v_alone = cs_poly_atom(cs_atom_of(cs_expr_letter(v)));
        cs_poly_add(&rest, &v_alone, frac_neg(a));
        int positive = frac_sign(a) > 0;
        for (int side = 0; side < 2; side++) {
            int has = side ? s->high : s->low;
            if (!has) continue;
            CsPoly *bound = cs_alloc(sizeof *bound);
            if (!bound) return NULL;
            *bound = cs_poly_number(side ? s->hi : s->lo);
            cs_poly_add(bound, &rest, frac_int(-1));
            if (!positive) {
                CsPoly opposite = {0};
                cs_poly_add(&opposite, bound, frac_int(-1));
                *bound = opposite;
            }
            if ((side == 0) == positive) lower[lowers++] = bound;
            else upper[uppers++] = bound;
        }
    }
    for (int i = 0; i < lowers; i++)
        for (int j = 0; j < uppers; j++) {
            CsPoly gap = *upper[j];
            cs_poly_add(&gap, lower[i], frac_int(-1));
            cs_case_add(r, &gap, cs_set_range(1, frac_int(0), 0, frac_int(0)), 0);
        }
    const CsPoly *chosen = lowers == 1 ? lower[0] : !lowers && uppers == 1 ? upper[0] : NULL;
    if (lowers + uppers && !chosen) return NULL;
    CsPoly zero = cs_poly_number(frac_int(0));
    cs_case_witness(r, v, cs_expr_of_poly(chosen ? chosen : &zero));
    return r;
}

/* I valori finali delle lettere eliminate dal caso k: ogni valore con al
 * posto delle lettere eliminate dopo i loro valori finali. */
static void cs_case_witnesses(CsCase *k) {
    for (int i = k->gones - 2; i >= 0; i--)
        for (int j = i + 1; j < k->gones; j++) k->witness[i] = cs_expr_subst(k->witness[i], 1, &k->gone[j], &k->witness[j]);
}

/* Se il vincolo d \in s è un'uguaglianza che dà il valore di una lettera
 * v senza nominare le lettere che il programma assegna (x = 10, oppure
 * t = X dopo t := x se X non è assegnata), ritorna v e mette il valore in
 * *value; altrimenti ritorna 0. */
static int cs_part_value(const CsPoly *d, const CsSet *s, const CsExpr **value) {
    if (!s->low || !s->high || !frac_same(s->lo, s->hi)) return 0;
    for (int i = 0; i < d->terms; i++) {
        const CsMono *m = &d->term[i];
        const CsExpr *a = cs_atom[m->atom[0]];
        if (m->degree != 1 || a->kind != CS_VAR || frac_cmp(frac_mul(m->coef, m->coef), frac_int(1))) continue;
        if (d->terms > 1 && !cs_written[a->letter]) continue;
        int other_written = 0;
        char used[128] = {0};
        for (int j = 0; j < d->terms; j++)
            for (int f = 0; f < d->term[j].degree; f++)
                if (j != i) cs_expr_letters(cs_atom[d->term[j].atom[f]], used);
        for (int c = 0; c < 128; c++) other_written |= used[c] && cs_written[c];
        if (other_written) continue;

        /* m v + R = c: v = m (c - R), perché m = \pm 1. */
        CsPoly rest = cs_poly_number(s->lo), alone = {0};
        cs_poly_put(&alone, m->coef, m);
        cs_poly_add(&rest, d, frac_int(-1));
        cs_poly_add(&rest, &alone, frac_int(1));
        CsPoly signed_rest = {0};
        cs_poly_add(&signed_rest, &rest, m->coef);
        *value = cs_expr_of_poly(&signed_rest);
        return a->letter;
    }
    return 0;
}

/* (g) in testa: le lettere che le uguaglianze lineari del caso k fissano
 * a un numero. Ogni uguaglianza a_1 x_1 + ... + a_n x_n = c, con le x
 * lettere, è una riga di un sistema; l'eliminazione di Gauss sui razionali
 * la porta a scala ridotta, e una riga con una sola lettera rimasta dice
 * x = c' / a': un intero, che si aggiunge al caso come vincolo x = c'/a',
 * o un numero non intero, e allora il caso non ha soluzioni intere e
 * muore. Le altre righe non dicono nulla di nuovo: il caso resta com'è.
 * Le uguaglianze con prodotti o atomi non entrano nel sistema. */
static void cs_case_solve(CsCase *k) {
    /* Statica: quasi centomila byte, troppi per la pila. */
    static Frac row[CS_PARTS][CS_ATOMS + 1];
    int column[CS_ATOMS], columns = 0, rows = 0, pivot_of[CS_PARTS];

    /* Le righe: una per uguaglianza lineare, la costante in fondo. */
    for (int i = 0; i < k->parts; i++) {
        const CsSet *s = &k->set[i];
        const CsPoly *d = k->dim[i];
        int linear = s->low && s->high && frac_same(s->lo, s->hi);
        for (int m = 0; m < d->terms && linear; m++) linear = d->term[m].degree == 1 && cs_atom[d->term[m].atom[0]]->kind == CS_VAR;
        if (!linear) continue;
        for (int c = 0; c <= CS_ATOMS; c++) row[rows][c] = frac_int(0);
        for (int m = 0; m < d->terms; m++) {
            int c = 0;
            while (c < columns && column[c] != d->term[m].atom[0]) c++;
            if (c == columns) column[columns++] = d->term[m].atom[0];
            row[rows][c] = d->term[m].coef;
        }
        row[rows][CS_ATOMS] = s->lo;
        rows++;
    }

    /* La scala ridotta: per ogni colonna una riga con 1 nel suo posto e 0
     * nelle altre righe. */
    int done = 0;
    for (int c = 0; c < columns && done < rows; c++) {
        int p = done;
        while (p < rows && frac_is_zero(row[p][c])) p++;
        if (p == rows) continue;
        for (int x = 0; x <= CS_ATOMS; x++) {
            Frac swap = row[p][x];
            row[p][x] = row[done][x], row[done][x] = swap;
        }
        Frac lead = row[done][c];
        for (int x = 0; x <= CS_ATOMS; x++) row[done][x] = frac_div(row[done][x], lead);
        for (int r = 0; r < rows; r++) {
            if (r == done || frac_is_zero(row[r][c])) continue;
            Frac factor = frac_neg(row[r][c]);
            for (int x = 0; x <= CS_ATOMS; x++) row[r][x] = frac_add(row[r][x], frac_mul(factor, row[done][x]));
        }
        pivot_of[done++] = c;
    }
    if (failure) return;

    /* Una riga senza lettere con il termine noto diverso da zero dice
     * 0 = c: il sistema non ha soluzioni. */
    for (int r = done; r < rows; r++)
        if (!frac_is_zero(row[r][CS_ATOMS])) {
            k->dead = 1;
            return;
        }

    /* Le righe con una lettera sola: il suo valore. */
    for (int r = 0; r < done && !k->dead; r++) {
        int alone = 1;
        for (int c = 0; c < columns && alone; c++) alone = c == pivot_of[r] || frac_is_zero(row[r][c]);
        if (!alone) continue;
        if (!frac_is_int(row[r][CS_ATOMS])) {
            k->dead = 1;
            return;
        }
        CsPoly letter = cs_poly_atom(column[pivot_of[r]]);
        cs_case_add(k, &letter, cs_set_point(row[r][CS_ATOMS]), 0);
    }
}

/* Porta nel caso k i valori delle lettere che un'uguaglianza fissa (vedi
 * cs_part_value()): ogni altro vincolo con quella lettera si riscrive con
 * il valore al suo posto (y = 2x \land x = 10 diventa y = 20 \land
 * x = 10). Il valore non nomina lettere assegnate, quindi una lettera
 * tolta non torna. Ritorna il caso nuovo, equivalente. */
static CsCase *cs_case_propagate(CsCase *k) {
    for (int changed = 1; changed && !k->dead;) {
        changed = 0;
        for (int i = 0; i < k->parts && !changed; i++) {
            const CsExpr *value;
            Frac coef;
            int v = cs_part_value(k->dim[i], &k->set[i], &value);
            for (int j = 0; j < k->parts && v && !changed; j++) changed = j != i && cs_poly_letter(k->dim[j], v, &coef);
            if (!changed) continue;
            const CsPoly *d = k->dim[i];
            CsSet s = k->set[i];
            CsCase *next = cs_case_subst(k, i, v, value);
            cs_case_put(next, d, s);
            k = next;
        }
    }
    return k;
}

/* Ritorna 1 se il caso a contiene il caso b: ogni vincolo di a c'è in b,
 * con un insieme più piccolo o uguale. */
static int cs_case_within(const CsCase *b, const CsCase *a) {
    for (int i = 0; i < a->parts; i++) {
        int found = 0;
        for (int j = 0; j < b->parts && !found; j++) found = cs_poly_same(a->dim[i], b->dim[j]) && cs_set_within(&b->set[j], &a->set[i]);
        if (!found) return 0;
    }
    return 1;
}

/* Prova a unire i casi a e b, che hanno gli stessi d e gli stessi insiemi
 * tranne al più uno: ritorna il caso unito, o NULL. */
static CsCase *cs_case_join(const CsCase *a, const CsCase *b) {
    if (a->parts != b->parts) return NULL;
    int differ = -1, partner = -1;
    for (int i = 0; i < a->parts; i++) {
        int j = 0;
        while (j < b->parts && !cs_poly_same(a->dim[i], b->dim[j])) j++;
        if (j == b->parts) return NULL;
        if (cs_set_same(&a->set[i], &b->set[j])) continue;
        if (differ >= 0) return NULL;
        differ = i, partner = j;
    }
    CsSet joined;
    if (differ < 0 || !cs_set_join(&a->set[differ], &b->set[partner], &joined)) return NULL;
    CsCase *r = cs_case_copy(NULL);
    for (int i = 0; i < a->parts && !r->dead; i++) cs_case_put(r, a->dim[i], i == differ ? joined : a->set[i]);
    return r;
}

/* (f) in testa: assorbe e unisce i casi di *cases finché si può. */
static void cs_cases_merge(CsCases *cases) {
    for (int changed = 1; changed;) {
        changed = 0;
        for (int i = 0; i < cases->count && !changed; i++)
            for (int j = 0; j < cases->count && !changed; j++) {
                if (i == j) continue;
                CsCase *joined = NULL;
                if (cs_case_within(cases->item[j], cases->item[i]) || (i < j && (joined = cs_case_join(cases->item[i], cases->item[j])))) {
                    if (joined) cases->item[i] = joined;
                    memmove(&cases->item[j], &cases->item[j + 1], sizeof *cases->item * (size_t)(cases->count - j - 1));
                    cases->count--;
                    changed = 1;
                }
            }
    }
}

/* Ritorna 1 se v è "tondo": una cifra diversa da zero seguita da almeno
 * uno zero (10, 200, -3000). */
static int cs_round(Frac v) {
    char digits[FRAC_DIGITS];
    const char *p = frac_digits(frac_sign(v) < 0 ? frac_neg(v) : v, FRAC_TOP, digits);
    if (!p[1]) return 0;
    for (p++; *p; p++)
        if (*p != '0') return 0;
    return 1;
}

/* Ritorna 1 se un limite si scrive meglio stretto, con il numero strict,
 * che largo, con loose: se strict è 0 e loose no, o se strict è tondo e
 * loose no. Così x < 100 e non x \le 99, 0 < x e non 1 \le x, ma
 * x \le 129 e non x < 130, 2 \le x e non 1 < x. È solo la scrittura: i
 * due limiti dicono la stessa cosa sugli interi. */
static int cs_strict_better(Frac strict, Frac loose) {
    if (frac_is_zero(strict)) return !frac_is_zero(loose);
    return !frac_is_zero(loose) && cs_round(strict) && !cs_round(loose);
}

/* Ritorna il confronto "p relation 0", con relation \le, = o \ne, scritto
 * come un libro: i termini positivi a sinistra e quelli negativi a destra,
 * la costante dove resta positiva; un'uguaglianza con da sola una lettera
 * che il programma assegna, l'ultima con coefficiente \pm 1 (z = y - x
 * dopo z := y - x). */
static const CsCond *cs_present_compare(const CsPoly *p, CsRelation relation) {
    if (relation != CS_LE)
        for (int i = p->terms - 1; i >= 0; i--) {
            const CsMono *m = &p->term[i];
            const CsExpr *a = cs_atom[m->atom[0]];
            if (m->degree != 1 || a->kind != CS_VAR || !cs_written[a->letter] || frac_cmp(frac_mul(m->coef, m->coef), frac_int(1))) continue;
            CsPoly alone = {0}, rest = {0};
            cs_poly_put(&alone, frac_int(1), m);
            cs_poly_add(&rest, p, frac_neg(m->coef));
            cs_poly_add(&rest, &alone, frac_int(1));
            return cs_cond_compare(relation, cs_expr_of_poly(&alone), cs_expr_of_poly(&rest));
        }
    CsPoly positive = {0}, negative = {0};
    Frac k = frac_int(0);
    for (int i = 0; i < p->terms; i++) {
        if (!p->term[i].degree) k = p->term[i].coef;
        else if (frac_sign(p->term[i].coef) > 0) cs_poly_put(&positive, p->term[i].coef, &p->term[i]);
        else cs_poly_put(&negative, frac_neg(p->term[i].coef), &p->term[i]);
    }
    Frac minus_k = frac_neg(k);
    if (relation == CS_LE && !negative.terms && cs_strict_better(frac_add(minus_k, frac_int(1)), minus_k))
        return cs_cond_compare(CS_LT, cs_expr_of_poly(&positive), cs_expr_of_frac(frac_add(minus_k, frac_int(1))));
    if (relation == CS_LE && !positive.terms && cs_strict_better(frac_add(k, frac_int(-1)), k))
        return cs_cond_compare(CS_LT, cs_expr_of_frac(frac_add(k, frac_int(-1))), cs_expr_of_poly(&negative));
    if (relation == CS_LE && positive.terms && negative.terms && frac_same(k, frac_int(1)))
        return cs_cond_compare(CS_LT, cs_expr_of_poly(&positive), cs_expr_of_poly(&negative));
    if (frac_sign(k) > 0 && positive.terms) cs_poly_put(&positive, k, &p->term[p->terms - 1]);
    if (frac_sign(k) < 0 && negative.terms) cs_poly_put(&negative, minus_k, &p->term[p->terms - 1]);
    if (!positive.terms) positive = cs_poly_number(frac_sign(k) > 0 ? k : frac_int(0));
    if (!negative.terms) negative = cs_poly_number(frac_sign(k) < 0 ? minus_k : frac_int(0));
    return cs_cond_compare(relation, cs_expr_of_poly(&positive), cs_expr_of_poly(&negative));
}

/* Ritorna il vincolo "d \in s" scritto: un'uguaglianza per un punto, una
 * catena lo \le d \le hi, o un limite solo, poi d \ne h per ogni buco. */
static const CsCond *cs_present_part(const CsPoly *d, const CsSet *s) {
    const CsCond *c = &cs_cond_true;
    CsPoly p;
    if (s->low && s->high && frac_same(s->lo, s->hi)) {
        p = *d;
        CsPoly v = cs_poly_number(s->lo);
        cs_poly_add(&p, &v, frac_int(-1));
        return cs_present_compare(&p, CS_EQ);
    }
    if (s->low && s->high) {
        const CsExpr *e = cs_expr_of_poly(d);
        Frac below = frac_add(s->lo, frac_int(-1)), above = frac_add(s->hi, frac_int(1));
        const CsCond *lower = cs_strict_better(below, s->lo) ? cs_cond_compare(CS_LT, cs_expr_of_frac(below), e)
                                                             : cs_cond_compare(CS_LE, cs_expr_of_frac(s->lo), e);
        const CsCond *upper = cs_strict_better(above, s->hi) ? cs_cond_compare(CS_LT, e, cs_expr_of_frac(above))
                                                             : cs_cond_compare(CS_LE, e, cs_expr_of_frac(s->hi));
        c = cs_cond_and(lower, upper);
    } else if (s->low || s->high) {
        p = cs_poly_number(frac_int(0));
        cs_poly_add(&p, d, frac_int(s->high ? 1 : -1));
        CsPoly bound = cs_poly_number(s->high ? s->hi : s->lo);
        cs_poly_add(&p, &bound, frac_int(s->high ? -1 : 1));
        c = cs_present_compare(&p, CS_LE);
    }
    for (int i = 0; i < s->holes; i++) {
        p = *d;
        CsPoly v = cs_poly_number(s->hole[i]);
        cs_poly_add(&p, &v, frac_int(-1));
        c = cs_cond_and(c, cs_present_compare(&p, CS_NE));
    }
    return c;
}

/* Il primo atomo di d, che dà l'ordine dei vincoli in un caso. */
static int cs_poly_first_atom(const CsPoly *d) {
    int first = CS_ATOMS;
    for (int i = 0; i < d->terms; i++)
        for (int f = 0; f < d->term[i].degree; f++)
            if (d->term[i].atom[f] < first) first = d->term[i].atom[f];
    return first;
}

/* Ritorna il caso k scritto: i vincoli in congiunzione, nell'ordine delle
 * loro prime lettere (cioè del prefisso della tripla). */
static const CsCond *cs_present_case(const CsCase *k) {
    const CsCond *c = &cs_cond_true;
    int done[CS_PARTS] = {0};
    for (int n = 0; n < k->parts; n++) {
        int best = -1;
        for (int i = 0; i < k->parts; i++)
            if (!done[i] && (best < 0 || cs_poly_first_atom(k->dim[i]) < cs_poly_first_atom(k->dim[best]))) best = i;
        done[best] = 1;
        c = cs_cond_and(c, cs_present_part(k->dim[best], &k->set[best]));
    }
    return c;
}

/* Ritorna 1 se il caso a si scrive prima del caso b: si guarda il loro
 * primo vincolo, quello della prima lettera, e prima viene la lettera del
 * prefisso che viene prima, poi l'insieme che comincia più in basso
 * (x \le 3 \lor 5 \le x \le 7 \lor 10 \le x). */
static int cs_case_before(const CsCase *a, const CsCase *b) {
    int i = -1, j = -1;
    for (int k = 0; k < a->parts; k++)
        if (i < 0 || cs_poly_first_atom(a->dim[k]) < cs_poly_first_atom(a->dim[i])) i = k;
    for (int k = 0; k < b->parts; k++)
        if (j < 0 || cs_poly_first_atom(b->dim[k]) < cs_poly_first_atom(b->dim[j])) j = k;
    if (i < 0 || j < 0) return i < 0 && j >= 0;
    int x = cs_poly_first_atom(a->dim[i]), y = cs_poly_first_atom(b->dim[j]);
    if (x != y) return x < y;
    if (!a->set[i].low || !b->set[j].low) return !a->set[i].low && b->set[j].low;
    return frac_cmp(a->set[i].lo, b->set[j].lo) < 0;
}

/* Ritorna i casi scritti, in disgiunzione, nell'ordine di
 * cs_case_before(). */
static const CsCond *cs_present_cases(const CsCases *cases) {
    const CsCase *order[CS_CASES];
    for (int i = 0; i < cases->count; i++) {
        int j = i;
        while (j > 0 && cs_case_before(cases->item[i], order[j - 1])) order[j] = order[j - 1], j--;
        order[j] = cases->item[i];
    }
    const CsCond *c = &cs_cond_false;
    for (int i = 0; i < cases->count; i++) c = cs_cond_or(c, cs_present_case(order[i]));
    return c;
}

/* (h) in testa: c con ogni confronto riscritto come in (b), i connettivi
 * al loro posto. */
static const CsCond *cs_tidy(const CsCond *c) {
    switch (c->kind) {
    case CS_TRUE: case CS_FALSE: return c;
    case CS_CMP: {
        CsCase *k = cs_case_copy(NULL);
        cs_case_compare(k, c);
        return k->dead ? &cs_cond_false : cs_present_case(k);
    }
    case CS_AND: return cs_cond_and(cs_tidy(c->a), cs_tidy(c->b));
    case CS_OR: return cs_cond_or(cs_tidy(c->a), cs_tidy(c->b));
    default: return cs_cond_implies(cs_tidy(c->a), cs_tidy(c->b));
    }
}

/* Il numero di confronti di c, la lunghezza di una risposta. */
static int cs_cond_size(const CsCond *c) {
    if (c->kind == CS_CMP) return 1;
    if (c->kind == CS_TRUE || c->kind == CS_FALSE) return 0;
    return cs_cond_size(c->a) + cs_cond_size(c->b);
}

/* sp(c, p): vedi in testa al capitolo. Le lettere nuove si prendono nella
 * tripla t. Ritorna NULL se le lettere libere finiscono o c ha un ciclo. */
static const CsCond *cs_sp(CsTriple *t, const CsCommand *c, const CsCond *p) {
    switch (c->kind) {
    case CS_SKIP: return p;
    case CS_ASSIGN: case CS_DECLARE: {
        int count = c->kind == CS_ASSIGN ? c->count : 1, old[CS_SIMULTANEOUS];
        const CsExpr *before[CS_SIMULTANEOUS];
        for (int k = 0; k < count; k++) {
            old[k] = cs_new_letter(t, t->domain[t->index[c->letters[k]]]);
            if (!old[k]) return NULL;
            before[k] = cs_expr_letter(old[k]);
        }
        const CsCond *r = cs_cond_subst(p, count, c->letters, before);
        if (c->kind == CS_DECLARE) return r;
        for (int k = 0; k < count; k++) r = cs_cond_and(r, cs_cond_subst(cs_def_expr(c->values[k]), count, c->letters, before));
        for (int k = 0; k < count; k++)
            r = cs_cond_and(r, cs_cond_compare(CS_EQ, cs_expr_letter(c->letters[k]), cs_expr_subst(c->values[k], count, c->letters, before)));
        return r;
    }
    case CS_SEQ: {
        const CsCond *middle = cs_sp(t, c->first, p);
        return middle ? cs_sp(t, c->second, middle) : NULL;
    }
    case CS_IF: {
        const CsCond *defined = cs_cond_and(p, cs_def_cond(c->test));
        const CsCond *a = cs_sp(t, c->first, cs_cond_and(defined, c->test));
        const CsCond *b = a ? cs_sp(t, c->second, cs_cond_and(defined, cs_cond_not(c->test))) : NULL;
        return b ? cs_cond_or(a, b) : NULL;
    }
    case CS_ASSERT: case CS_ASSUME: return cs_cond_and(p, cs_cond_and(cs_def_cond(c->test), c->test));
    case CS_WHILE: return NULL;
    }
    return NULL;
}

/* Controlla la risposta answer della richiesta t sugli ingressi piccoli
 * (vedi in testa al capitolo): ritorna NULL se ogni esecuzione è d'accordo,
 * o il motivo del primo disaccordo. Solo per wp, wlp e
 * \operatorname{Def} senza \mathbf{var}, dove l'esecuzione è una sola. */
static const char *cs_check_answer(const CsTriple *t, const CsCond *answer) {
    static CsText said;
    long long steps = CS_WINDOW_STEPS;
    int per = 9;
    while (per > 2) {
        long long combinations = 1;
        for (int i = 0; i < t->letters && combinations <= CS_WINDOW_INPUTS; i++) combinations *= per;
        if (combinations <= CS_WINDOW_INPUTS) break;
        per--;
    }
    for (long long k = 0; k < CS_WINDOW_INPUTS && steps > 0; k++) {
        long long rest = k;
        for (int i = 0; i < t->letters; i++) rest /= per;
        if (rest) break;
        CsState s, start;
        cs_window_input(t, k, per, &s);
        start = s;
        big_restart();
        failure = NULL;
        int expected, zero = 0;
        if (t->ask == CS_ASK_DEF) {
            if (t->def_cond) cs_run_holds(t, t->def_cond, &s, &zero);
            else cs_run_value(t, t->def_expr, &s, &zero);
            expected = !zero;
        } else {
            long long left = CS_RUN_STEPS;
            CsRun outcome = cs_run(t, t->body, &s, &left);
            steps -= CS_RUN_STEPS - (left > 0 ? left : 0);
            if (outcome == CS_OUT_OF_STEPS) continue;
            expected = outcome == CS_BLOCKED || (outcome == CS_RAN && cs_run_holds(t, t->post, &s, NULL));
        }
        int got = cs_run_holds(t, answer, &start, NULL);
        if (failure) {
            failure = NULL;
            continue;
        }
        if (got == expected) continue;
        cs_text_clear(&said);
        cs_put(&said, "at ");
        cs_put_state(&said, t, &start);
        cs_put(&said, expected ? " the run ends well but the answer is false" : " the answer holds but the run does not end well");
        return said.broken ? "a run disagrees with the answer" : said.text;
    }
    return NULL;
}

/* Lo spazio del testo della risposta, valido fino al verdetto dopo. */
static CsText cs_answer_text;

/* Risponde alla richiesta t: vedi in testa al capitolo. Ritorna SOLVED
 * con la risposta, o NOT_PROVED, UNSUPPORTED con il motivo. Le condizioni
 * dell'equivalenza restano in cs_goals[]. */
static CsVerdict cs_solve(CsTriple *t) {
    static CsText why;
    CsVerdict verdict = {UNSUPPORTED, 0, 0, NULL, NULL, "", NULL};
    cs_text_clear(&why);

    /* La condizione calcolata, e da che parte stanno le lettere nuove. */
    const CsCond *raw;
    int universal = t->ask == CS_ASK_WP || t->ask == CS_ASK_WLP;
    if (t->ask != CS_ASK_DEF && t->loops) {
        verdict.reason = "a request about a program with a loop is not computed: write the loop with its invariant in a triple";
        return verdict;
    }
    if (universal) raw = cs_pre(t, t->body, t->post);
    else if (t->ask == CS_ASK_SP) raw = cs_sp(t, t->body, t->pre);
    else raw = t->def_cond ? cs_def_cond(t->def_cond) : cs_def_expr(t->def_expr);
    if (!raw) {
        verdict.reason = "there are more assignments than letters left undeclared, which name the values before them";
        return verdict;
    }
    verdict.outcome = NOT_PROVED;

    /* Lo stato della semplificazione: le lettere di V e gli atomi. */
    char used[128] = {0};
    int bound[CS_LETTERS], bounds = 0;
    cs_ask_triple = t;
    cs_atoms = 0;
    cs_give_up_why = NULL;
    memset(cs_bound, 0, sizeof cs_bound);
    memset(cs_written, 0, sizeof cs_written);
    if (t->body) cs_assigned(t->body, cs_written);
    cs_cond_letters(raw, used);
    for (int k = 0; k < t->extras; k++)
        if (used[(unsigned char)t->extra[k]]) cs_bound[(unsigned char)t->extra[k]] = 1, bound[bounds++] = t->extra[k];
    for (int i = 0; i < t->letters; i++) cs_atom_of(cs_expr_letter(t->letter[i]));
    for (int k = 0; k < t->extras; k++) cs_atom_of(cs_expr_letter(t->extra[k]));

    /* I casi, le lettere di V eliminate da ognuno, poi la risposta. */
    const CsCond *matrix = universal && bounds ? cs_cond_not(raw) : raw;
    CsCases *cases = cs_alloc(sizeof *cases), *projected = cs_alloc(sizeof *projected), *merged = cs_alloc(sizeof *merged);
    if (!cases || !projected || !merged) {
        verdict.reason = OUT_OF_MEMORY;
        return verdict;
    }
    cs_cases_of(matrix, cases);
    for (int i = 0; i < cases->count && !cs_give_up_why; i++) {
        CsCase *k = cases->item[i];
        for (int b = 0; b < bounds && !k->dead; b++) {
            CsDomain d = CS_INT;
            for (int e = 0; e < t->extras; e++)
                if (t->extra[e] == bound[b]) d = t->extra_domain[e];
            CsPoly v = cs_poly_atom(cs_atom_of(cs_expr_letter(bound[b])));
            if (d != CS_INT) cs_case_add(k, &v, cs_set_range(1, frac_int(d == CS_NAT), 0, frac_int(0)), 0);
        }
        for (int b = 0; b < bounds && k && !k->dead; b++) {
            k = cs_case_eliminate(k, bound[b]);
            if (!k) {
                snprintf(cs_problem_text, sizeof cs_problem_text,
                         "the value of %c before an assignment or a declaration cannot be eliminated: it is not in an equation or in bounds of the form \\pm %c + R",
                         bound[b], bound[b]);
                cs_give_up(cs_problem_text);
            }
        }
        if (!k || k->dead) continue;
        cs_case_solve(k);
        if (k->dead) continue;
        k = cs_case_propagate(k);
        if (k->dead) continue;
        cs_case_witnesses(k);
        projected->item[projected->count++] = k;
    }
    *merged = *projected;
    cs_cases_merge(merged);
    const CsCond *answer = cs_present_cases(merged);
    if (universal && bounds) {
        cs_cases_of(cs_cond_not(answer), merged);
        cs_cases_merge(merged);
        answer = cs_present_cases(merged);
    }
    if (!bounds) {
        const CsCond *tidy = cs_tidy(raw);
        if (cs_cond_size(tidy) < cs_cond_size(answer)) answer = tidy;
    }
    if (cs_give_up_why || failure || cs_out_of_memory) {
        cs_put(&why, "the condition computed cannot be simplified: %s", cs_out_of_memory ? OUT_OF_MEMORY : cs_give_up_why ? cs_give_up_why : failure);
        failure = NULL;
        verdict.reason = why.broken ? OUT_OF_MEMORY : why.text;
        return verdict;
    }

    /* La risposta si scrive e si rilegge. */
    cs_text_clear(&cs_answer_text);
    cs_put_cond(&cs_answer_text, answer, CS_TRUE, 0);
    CsTriple back;
    CsReader r = cs_read_start(cs_answer_text.text, cs_answer_text.text + cs_answer_text.length, &back);
    back.letters = t->letters;
    memcpy(back.letter, t->letter, sizeof back.letter);
    memcpy(back.domain, t->domain, sizeof back.domain);
    memcpy(back.index, t->index, sizeof back.index);
    const CsCond *read = cs_answer_text.broken ? NULL : cs_read_condition(&r);
    cs_read_space(&r);
    if (!read || r.problem || r.p != r.end || !cs_cond_same(read, answer)) {
        unjustified_steps++;
        verdict.reason = "the answer does not read back as the condition written";
        return verdict;
    }

    /* Le condizioni dell'equivalenza (vedi in testa al capitolo). */
    cs_goal_count = cs_goal_overflow = 0;
    if (!bounds) {
        cs_vc_add(CS_VC_ASKED, 0, cs_cond_implies(raw, answer));
        cs_vc_add(CS_VC_ASKED, 0, cs_cond_implies(answer, raw));
    } else {
        cs_vc_add(CS_VC_ASKED, 0, universal ? cs_cond_implies(answer, raw) : cs_cond_implies(raw, answer));
        cs_vc_add(CS_VC_ASKED, 0, cs_cond_implies(universal ? cs_cond_not(answer) : answer, cs_present_cases(projected)));
        for (int j = 0; j < projected->count; j++) {
            const CsCase *k = projected->item[j];
            const CsExpr *value[CS_LETTERS];
            const CsCond *inside = &cs_cond_true;
            for (int b = 0; b < bounds; b++) {
                value[b] = cs_expr_number("0", 1);
                for (int g = 0; g < k->gones; g++)
                    if (k->gone[g] == bound[b]) value[b] = k->witness[g];
                for (int e = 0; e < t->extras; e++)
                    if (t->extra[e] == bound[b] && t->extra_domain[e] != CS_INT)
                        inside = cs_cond_and(inside, cs_cond_compare(CS_GE, value[b], cs_expr_number(t->extra_domain[e] == CS_NAT ? "1" : "0", 1)));
            }
            cs_vc_add(CS_VC_ASKED, 0, cs_cond_implies(cs_present_case(k), cs_cond_and(cs_cond_subst(matrix, bounds, bound, value), inside)));
        }
    }
    if (cs_goal_overflow || cs_out_of_memory) {
        verdict.reason = cs_out_of_memory ? OUT_OF_MEMORY : "the answer gives too many conditions";
        return verdict;
    }
    for (int i = 0; i < cs_goal_count; i++) {
        cs_prove_goal(t, &cs_goals[i]);
        verdict.certified += cs_goals[i].certified;
    }
    verdict.conditions = cs_goal_count;
    verdict.certificates = cs_certificates.text && !cs_certificates.broken ? cs_certificates.text : "";
    for (int i = 0; i < cs_goal_count; i++) {
        if (cs_goals[i].certified) continue;
        cs_put(&why, "the answer $%s$ is not proved equivalent to the condition computed: ", cs_answer_text.text);
        if (cs_goals[i].text) cs_put(&why, "$%s$: ", cs_goals[i].text);
        cs_put(&why, "%s", cs_goals[i].answer ? cs_goals[i].answer : "");
        verdict.reason = why.broken ? OUT_OF_MEMORY : why.text;
        return verdict;
    }

    /* Le esecuzioni, dove ce n'è una sola. */
    const char *disagree = t->ask != CS_ASK_SP && !t->extras ? cs_check_answer(t, answer) : NULL;
    if (disagree) {
        unjustified_steps++;
        cs_put(&why, "every condition is proved, but %s", disagree);
        verdict.reason = why.broken ? OUT_OF_MEMORY : why.text;
        return verdict;
    }
    verdict.outcome = SOLVED;
    verdict.answer = cs_answer_text.text;
    return verdict;
}

/* =============================================================================
 * C11. LA DECISIONE DI UNA VOCE
 * ============================================================================
 *
 * cs_decide() legge il testo e lo passa al capitolo C9, se è una tripla, o
 * al capitolo C10, se è una richiesta; cs_decide_item() prende il testo da
 * una voce di un elenco.
 */

/* Decide la tripla, o risponde alla richiesta, formula. */
CsVerdict cs_decide(const char *formula) {
    CsVerdict verdict = {UNSUPPORTED, 0, 0, NULL, NULL, "", NULL};
    CsTriple t;
    cs_pool_clear();
    cs_text_clear(&cs_certificates);
    cs_text_clear(&cs_verdict_input);
    cs_text_clear(&cs_verdict_reason);
    failure = NULL;
    const char *problem = cs_read_triple(formula, &t);
    if (problem) {
        verdict.reason = problem;
        return verdict;
    }
    return t.ask ? cs_solve(&t) : cs_decide_triple(&t);
}

/* Mette in formula, di size byte, la formula della voce [item, end) di un
 * elenco: ciò che sta tra i due $, dopo \displaystyle. Dopo la formula ci
 * possono essere solo spazi, commenti e un punto. Ritorna NULL, o il
 * motivo per cui la voce non è una tripla scritta così. */
static const char *cs_item_formula(const char *item, const char *end, char *formula, size_t size) {
    const char *start = item_content(item, end);
    if (start >= end || *start != '$') return "the item is not a formula between $ and $";
    start++;
    const char *stop = tex_find(start, end, "$");
    if (!stop) return "the formula of the item is not closed by $";
    const char *after = item_content(stop + 1, end);
    if (after < end && *after == '.') after = item_content(after + 1, end);
    if (after != end) return "there is text after the formula of the item";
    if ((size_t)(stop - start) >= size) return "the formula of the item is too long";
    memcpy(formula, start, (size_t)(stop - start));
    formula[stop - start] = 0;
    return NULL;
}

/* Decide la tripla della voce [item, end) di un file. */
CsVerdict cs_decide_item(const char *item, const char *end) {
    static char formula[1 << 16];
    const char *problem = cs_item_formula(item, end, formula, sizeof formula);
    if (problem) return (CsVerdict){UNSUPPORTED, 0, 0, NULL, problem, "", NULL};
    return cs_decide(formula);
}

/* =============================================================================
 * C12. IL RESOCONTO E MAIN()
 * ============================================================================
 *
 * quaerens-cs [--certificates file] file.tex ...: decide ogni tripla degli
 * elenchi dei file, una riga per tripla e un riassunto per file, come
 * Quaerens Math. Con --certificates scrive nel file i certificati di tutte
 * le condizioni dimostrate, uno dopo l'altro: checker.c li rilegge da solo.
 * Esce con 0 se ogni tripla è dimostrata e ogni richiesta ha la sua
 * risposta.
 */

/* Scrive il verdetto v su una riga. */
void cs_verdict_print(FILE *out, const CsVerdict *v) {
    switch (v->outcome) {
    case PROVED:
        fprintf(out, "PROVED: %d verification condition%s, %d with a checked certificate", v->conditions, v->conditions == 1 ? "" : "s",
                v->certified);
        break;
    case REFUTED: fprintf(out, "FALSE: from %s %s", v->input, v->reason); break;
    case SOLVED:
        fprintf(out, "SOLVED: $%s$ (%d condition%s of equivalence, %d with a checked certificate)", v->answer, v->conditions,
                v->conditions == 1 ? "" : "s", v->certified);
        break;
    case NOT_PROVED: fprintf(out, "NOT PROVED: %s", v->reason); break;
    default: fprintf(out, "UNSUPPORTED: %s", v->reason); break;
    }
}

int main(int argc, char **argv) {
    engine_init();
    FILE *certificates = NULL;
    int first = 1;
    if (argc > 2 && strcmp(argv[1], "--certificates") == 0) {
        for (int i = 3; i < argc; i++)
            if (strcmp(argv[i], argv[2]) == 0) {
                printf("ERROR: the certificate file would overwrite a file to be read: %s\n", argv[2]);
                return 1;
            }
        certificates = fopen(argv[2], "w");
        if (!certificates) {
            printf("ERROR: cannot write %s\n", argv[2]);
            return 1;
        }
        first = 3;
    }
    if (first >= argc) {
        printf("Usage: quaerens-cs [--certificates file] file.tex ...\n");
        if (certificates) fclose(certificates);
        return 1;
    }

    /* Un file per argomento, una tripla per voce. */
    int all_proved = 1;
    for (int i = first; i < argc; i++) {
        printf("%s\n", argv[i]);
        char *text = read_file(argv[i]);
        if (!text) {
            printf("ERROR: cannot read the file\n");
            all_proved = 0;
            continue;
        }
        int count[SOLVED + 1] = {0}, total = 0;
        const char *position = text, *item, *end;
        while (next_item(&position, &item, &end)) {
            CsVerdict v = cs_decide_item(item, end);
            count[v.outcome]++;
            printf("%4d. ", ++total);
            cs_verdict_print(stdout, &v);
            putchar('\n');
            if (certificates) fputs(v.certificates, certificates);
        }
        free(text);
        printf("Summary: %d triples, %d proved, %d solved, %d false, %d not proved, %d unsupported.\n", total, count[PROVED], count[SOLVED],
               count[REFUTED], count[NOT_PROVED], count[UNSUPPORTED]);
        if (count[PROVED] + count[SOLVED] != total) all_proved = 0;
    }
    if (unjustified_steps)
        printf("WARNING: %d steps did not pass the independent check and were discarded\n", unjustified_steps);
    if (certificates) fclose(certificates);
    cs_pool_clear();
    return all_proved ? 0 : 1;
}
