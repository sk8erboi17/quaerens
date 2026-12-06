/* core.c: le fondamenta comuni dei motori di Quaerens.
 *
 * CHE COSA CONTIENE
 *
 * Ciò che un motore di Quaerens usa prima ancora di sapere che cosa
 * dimostra: come annota un errore, dove prende la memoria di lavoro, come
 * conta senza arrotondare. Sono due capitoli della numerazione comune a
 * main.c, parser.c e output.c, che stavano in main.c e conservano il loro
 * numero:
 *
 *   2. errori e memoria: la prima causa di un fallimento (failure), l'arena
 *      che si svuota tra un enunciato e il successivo, la pila misurata, gli
 *      insiemi di indici (SlotSet);
 *   3. numeri esatti: gli interi di lavoro a cifre di 32 bit, la memoria dei
 *      numeri grandi, i razionali (Frac) e i razionali complessi (Num).
 *
 * CHI LO USA
 *
 *   main.c  Quaerens Math, il motore matematico: lo include nel punto in cui
 *           stavano i due capitoli, prima di tutto ciò che li usa. È oggi
 *           il solo a includerlo; un altro motore che ne avesse bisogno lo
 *           includerebbe allo stesso modo, senza toccarlo.
 *
 * PERCHÉ UN FILE A SÉ
 *
 * Questi capitoli non sanno nulla degli enunciati: non leggono LaTeX, non
 * conoscono alberi, polinomi o regole di dimostrazione, e servono uguali a
 * chi dimostra un teorema e a chi verifica un programma. Tenerli in un file
 * che si compila da solo, con la sola libreria standard, lo garantisce: se un
 * giorno usassero qualcosa di un motore, la compilazione da sola fallirebbe,
 * e con lei il loro test (capitolo 27 di tests/all_tests.c, compilato con
 * -DCORE_ALONE).
 *
 * Non è un programma e non ha main(). I suoi nomi non hanno un prefisso,
 * come invece ck_ e pl_ in checker.c e plot.c: quelli sono programmi
 * indipendenti che non devono scontrarsi con i nomi del motore, mentre fail,
 * arena_alloc, frac_add e big_mul sono il vocabolario comune dei motori, e si
 * scrivono come si sono sempre scritti.
 *
 * Il verificatore resta fuori. checker.c non include questo file: ha la sua
 * aritmetica e la sua memoria, perché chi controlla una dimostrazione non
 * deve condividere codice con chi l'ha prodotta (vedi checker.c).
 *
 * COMPILAZIONE
 *
 * Non se ne fa un eseguibile: si include. Che basti a se stesso lo
 * controlla il lanciatore dei test, che lo compila senza il resto del
 * programma (tests/all_tests.c con -DCORE_ALONE); a mano:
 *
 *     cc -std=c11 -fsyntax-only core.c
 */

/* Indice
 *
 *   2. Errori e memoria
 *   3. Numeri esatti: razionali e razionali complessi
 *       3a. Gli interi di lavoro
 *       3b. La memoria dei numeri grandi
 *       3c. I razionali
 *       3d. I razionali complessi
 */

/* Solo libreria standard: snprintf, malloc e realloc, memset e memcpy, i
 * limiti degli interi, uintptr_t per misurare la pila. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <limits.h>
#include <stdint.h>

/* =============================================================================
 * 2. ERRORI E MEMORIA
 * ============================================================================
 *
 * Errori. Un conto può uscire dai limiti in molti punti (overflow, divisione
 * per zero, notazione senza regola). Invece di propagare un codice attraverso
 * ogni chiamata, la prima causa viene annotata in `failure` e il conto
 * prosegue producendo valori senza significato: chi lo ha avviato controlla
 * `failure` alla fine e scarta tutto.
 *
 * Memoria. Polinomi e nodi dell'albero vivono in un'unica zona ("arena") da
 * cui si prende spazio in fila e che si svuota tutta insieme tra un enunciato
 * e il successivo. Non c'è free(): i valori intermedi sono tanti e piccoli, e
 * la loro vita finisce comunque con l'enunciato.
 *
 * Pila. Le funzioni che visitano un albero sono ricorsive, e la pila non
 * cresce: un enunciato lungo, che può avere alberi profondi, si legge
 * tenendo il conto di quanta ne chiederà (in fondo al capitolo).
 */

/* Memoria di lavoro per un enunciato, in byte. */
#define ARENA_BYTES ((size_t)256 << 20)

/* Motivo del primo errore del conto in corso, in italiano; NULL se va bene. */
static const char *failure;
/* Una crescita fallita delle strutture dinamiche non puo essere cancellata
 * da un tentativo euristico: il punto d'ingresso scarta comunque l'esito. */
static int work_allocation_failed;

/* Annota reason come causa del fallimento, se è la prima. */
static void fail(const char *reason) { if (!failure) failure = reason; }

/* 1 se il conto in corso è fallito perché un'espressione non è definita nel
 * punto in cui la si calcolava: divisione per zero, logaritmo di un numero non
 * positivo, radice di un numero negativo. Serve a distinguere questo caso dai
 * limiti del programma, come i numeri troppo grandi. Chi vuole la distinzione
 * lo azzera prima del conto, insieme a `failure`. */
static int undefined;

/* Come fail(), per i casi in cui un'espressione non è definita. */
static void fail_undefined(const char *reason) {
    if (!failure) undefined = 1;
    fail(reason);
}

/* Il messaggio dell'arena piena. Ha un nome perché una ricerca che la
 * riempie (capitolo 19) lo riconosce: lì vuol dire "troppi tentativi", non
 * un enunciato fuori portata. */
static const char *const OUT_OF_MEMORY = "working memory exhausted";

/* L'arena: arena_used è il numero di byte già assegnati. */
static _Alignas(16) char arena[ARENA_BYTES];
static size_t arena_used;

/* Arrotonda bytes al multiplo di 16 successivo, l'unità di assegnazione. */
static size_t arena_round(size_t bytes) { return (bytes + 15) & ~(size_t)15; }

/* Ritorna un blocco di bytes byte, allineato a 16 e non inizializzato, oppure
 * NULL (con fail()) se l'arena è piena. */
static void *arena_alloc(size_t bytes) {
    bytes = arena_round(bytes);
    if (bytes > ARENA_BYTES - arena_used) { fail(OUT_OF_MEMORY); return NULL; }
    void *block = arena + arena_used;
    arena_used += bytes;
    return block;
}

/* Come arena_alloc(), per i nodi degli alberi degli enunciati su insiemi
 * qualsiasi (parser.c): entrando negli ultimi ARENA_RESERVE byte annota già
 * "memoria di lavoro esaurita", ma continua a dare blocchi finché ce ne
 * sono.
 *
 * Perché una riserva. Annotato l'errore, chi legge e chi svolge si fermano
 * al primo controllo, ma prima di arrivarci chiedono ancora qualche nodo.
 * Senza riserva quei nodi erano tutti lo stesso nodo di riserva, riscritto
 * a ogni richiesta mentre altri lo stavano ancora riempiendo: un albero che
 * conteneva sé stesso, o un campo azzerato sotto chi lo leggeva, e il
 * programma si fermava. Con la riserva sono nodi veri, distinti; il nodo
 * unico resta per quando finisce anche lei. Le altre parti del programma
 * usano l'arena fino in fondo, come prima. */
#define ARENA_RESERVE ((size_t)8 << 20)
static void *arena_node(size_t bytes) {
    if (ARENA_BYTES - arena_used < ARENA_RESERVE + arena_round(bytes)) fail(OUT_OF_MEMORY);
    return arena_alloc(bytes);
}

/* Allarga un vettore di lavoro posseduto dal chiamante. capacity conta
 * elementi di unit byte; i dati esistenti restano validi per indice, ma
 * gli indirizzi possono cambiare. Le celle nuove sono azzerate. Overflow
 * e memoria esaurita annotano failure e lasciano intatto il vecchio blocco. */
static int work_reserve(void **data, size_t *capacity, size_t need, size_t unit) {
    if (need <= *capacity) return 1;
    size_t cap = *capacity ? *capacity : 16;
    while (cap < need) {
        if (cap > (size_t)-1 / 2) { cap = need; break; }
        cap *= 2;
    }
    if (unit && cap > (size_t)-1 / unit) { work_allocation_failed = 1; fail(OUT_OF_MEMORY); return 0; }
    void *next = realloc(*data, cap * unit);
    if (!next) { work_allocation_failed = 1; fail(OUT_OF_MEMORY); return 0; }
    memset((unsigned char *)next + *capacity * unit, 0, (cap - *capacity) * unit);
    *data = next; *capacity = cap;
    return 1;
}

/* Alloca metadati nell'arena, controllando dimensione e fallimento. Per
 * questi dati un ripiego non puo cancellare l'errore: maschere o snapshot
 * incompleti cambierebbero il significato di una deduzione. Zero elementi
 * non richiedono un blocco; unit deve essere positivo. */
static void *work_arena_array(size_t count, size_t unit) {
    if (!count) return NULL;
    if (!unit || count > ARENA_BYTES / unit) {
        work_allocation_failed = 1; fail(OUT_OF_MEMORY); return NULL;
    }
    void *data = arena_alloc(count * unit);
    if (!data) work_allocation_failed = 1;
    return data;
}

/* LA PILA DI LAVORO
 *
 * Quasi ogni funzione che visita un albero è ricorsiva: scende di un livello
 * di pila per ogni livello dell'albero. A differenza dell'arena e dei vettori
 * di lavoro la pila non cresce, e oltre il suo fondo il programma non dà un
 * esito: si ferma. Finché un enunciato stava in MAX_FORMULA caratteri i suoi
 * alberi non potevano essere abbastanza profondi; da quando il linguaggio
 * degli insiemi qualsiasi (17o-17x) legge enunciati di lunghezza qualsiasi
 * (gli altri linguaggi no: prove_core()) possono esserlo, e 20.000 negazioni
 * una dentro l'altra fermavano il programma. Ora la lettura di un enunciato
 * lungo tiene il conto della pila che i suoi alberi chiederanno, e si ferma
 * prima, con l'esito "pila di lavoro esaurita".
 *
 * Due cose rendono profondo un albero.
 *
 *   - L'annidamento vero: parentesi, negazioni, f(f(f(x))). Lo legge una
 *     discesa ricorsiva, che usa lei stessa la pila: quanta, lo dice la
 *     distanza tra l'indirizzo di una variabile locale e quello preso
 *     all'avvio (stack_used()). Si misura, e non si contano i livelli, perché
 *     il costo di un livello cambia di venti volte tra una compilazione
 *     ottimizzata e una con i sanitizer.
 *   - Le catene e gli elenchi: "a \iff b \iff c", o le lettere di
 *     "\forall x, y, z", si leggono con un ciclo, che non usa pila, ma danno
 *     un albero a pettine, con un livello per anello o per lettera. Chi li
 *     legge conta i livelli in stack_chain_levels (chain_link() in
 *     parser.c), e ognuno vale CHAIN_LEVEL_BYTES. Le catene di \land e di
 *     \lor, le sole che in un enunciato possono essere lunghe quanto si
 *     vuole (le ipotesi), in un enunciato lungo non sono a pettine: il
 *     lettore le unisce a metà (abstract_chain() in parser.c).
 *
 * C'è un terzo modo, che questo budget non conta: un numero scritto. Lo
 * svolgimento di |T| \ge n (17x in parser.c) ha n quantificatori uno dentro
 * l'altro anche in un enunciato corto. Lì il limite è la memoria: le sue
 * n(n - 1)/2 coppie riempiono l'arena poco oltre n = 1000 (misurato: 1150
 * si svolge, 1300 no), e con una pila di 8 MB quei livelli sono stati
 * visitati senza fermarsi anche con i sanitizer.
 *
 * La lettura conta il doppio: chi visiterà l'albero può usare, per livello,
 * più pila di chi lo ha letto. Sono misure fatte (novembre 2026, pila di
 * 8 MB, compilazione ottimizzata): la lettura usa da 600 a 1400 byte per
 * livello di annidamento e le visite meno; un anello di catena costa alle
 * visite da 140 a 210 byte. stack_budget, di default, è metà di quella pila.
 *
 * Non è un tetto alla grandezza dei modelli né al numero delle ipotesi: è
 * il budget di una risorsa che il programma non può allargare, e chi lo
 * esaurisce riceve un NON DIMOSTRATO che lo dice, come per la memoria. */
#define CHAIN_LEVEL_BYTES 256  /* byte di pila che un anello di una catena a pettine costa a chi la visita */

/* Byte di pila concessi agli alberi di un enunciato lungo (--stack-budget):
 * la metà di una pila di 8 MB, quella consueta. Chi lavora con una pila più
 * piccola (ulimit -s) deve abbassarlo, perché in C standard il programma non
 * può sapere quanta ne ha: con 2 MB di pila e il budget di default 2000
 * parentesi annidate lo fermano ancora. */
static size_t stack_budget = (size_t)4 << 20;

/* L'esito di chi esaurisce il budget della pila. Ha un nome perché prove()
 * lo mette nel verdetto al posto di ciò che i lettori, fermati a metà,
 * hanno detto. */
static const char *const STACK_EXHAUSTED = "working stack exhausted: the statement is nested too deeply";

static uintptr_t stack_origin;     /* Indirizzo di una variabile locale di engine_init(): il punto da cui si misura. */
static size_t stack_chain_levels;  /* Anelli delle catene a pettine lette nell'enunciato in corso. */
static int stack_guard;            /* 1 mentre si lavora a un enunciato lungo: solo allora si misura. */
/* 1 se il budget è finito lavorando all'enunciato in corso. Come
 * work_allocation_failed, non lo cancella un tentativo successivo: lo
 * azzera e lo legge solo prove(). */
static int stack_exhausted;

/* Ritorna i byte di pila tra il punto di avvio e chi chiama. La differenza
 * si fa tra interi e in valore assoluto, perché il verso in cui la pila
 * cresce dipende dalla macchina. */
static size_t stack_used(void) {
    char here;
    uintptr_t now = (uintptr_t)(void *)&here;
    return (size_t)(now > stack_origin ? now - stack_origin : stack_origin - now);
}

/* Ritorna 1 se gli alberi dell'enunciato in corso stanno ancora nel budget
 * della pila: il doppio di quella in uso, più quella delle catene lette.
 * Altrimenti annota stack_exhausted e ritorna 0, e così a ogni chiamata
 * successiva: nessun lettore deve proseguire. Per un enunciato corto
 * ritorna sempre 1, senza misurare. */
static int stack_room(void) {
    if (!stack_guard) return 1;
    size_t reading = 2 * stack_used();
    if (reading > stack_budget || stack_chain_levels > (stack_budget - reading) / CHAIN_LEVEL_BYTES) stack_exhausted = 1;
    return !stack_exhausted;
}

/* Un insieme finito di indici: variabili della ricerca o tipi non vuoti
 * del parser, in contesti separati. low conserva le prime due
 * parole senza allocazioni, per non rallentare i problemi gia trattati;
 * extra conta le parole successive, high ne e la coda immutabile,
 * posseduta dall'arena della prova. Fuori da queste parole ogni bit e zero.
 * Copiare la struttura conserva il valore: nessuno modifica una coda gia
 * condivisa, e la sua durata e quella dell'arena da cui proviene. */
typedef struct {
    unsigned long long low[2];
    size_t extra;
    const unsigned long long *high;
} SlotSet;

/* L'insieme vuoto non richiede memoria e puo inizializzare ogni contesto. */
#define SLOT_EMPTY ((SlotSet){0})
#define SLOT_WORD_BITS (sizeof(unsigned long long) * CHAR_BIT)

/* Una parola del bitset, zero oltre la sua fine. L'indice i corrisponde
 * alla parola i/W e al bit i%W: nessuno shift puo raggiungere W. */
static inline unsigned long long slot_set_word(SlotSet set, size_t word) {
    if (word < 2) return set.low[word];
    return word - 2 < set.extra ? set.high[word - 2] : 0;
}

/* Ritorna 1 se la variabile slot appartiene all'insieme. */
static inline int slot_set_contains(SlotSet set, int slot) {
    size_t i = (size_t)slot;
    return (int)(slot_set_word(set, i / SLOT_WORD_BITS) >> (i % SLOT_WORD_BITS) & 1);
}

/* Aggiunge slot (non negativo). Le due parole comuni si copiano nel
 * valore; la coda cresce nell'arena senza cambiare i valori condivisi. */
static inline SlotSet slot_set_with(SlotSet set, int slot) {
    size_t i = (size_t)slot, word = i / SLOT_WORD_BITS;
    unsigned long long bit = 1ULL << (i % SLOT_WORD_BITS);
    if (slot_set_word(set, word) & bit) return set;
    if (word < 2) { set.low[word] |= bit; return set; }
    size_t count = word - 1 > set.extra ? word - 1 : set.extra;
    unsigned long long *tail = work_arena_array(count, sizeof *tail);
    if (!tail) return SLOT_EMPTY;
    if (set.extra) memcpy(tail, set.high, set.extra * sizeof *tail);
    memset(tail + set.extra, 0, (count - set.extra) * sizeof *tail);
    tail[word - 2] |= bit;
    set.high = tail; set.extra = count;
    return set;
}

/* L'insieme contenente soltanto slot, con la stessa regola di crescita. */
static inline SlotSet slot_set_single(int slot) { return slot_set_with(SLOT_EMPTY, slot); }

/* Unione: OR di ogni parola. Si riusa una coda gia immutabile quando
 * l'altro insieme non ne ha una, o quando entrambe sono la stessa. */
static inline SlotSet slot_set_union(SlotSet a, SlotSet b) {
    SlotSet result = a;
    result.low[0] |= b.low[0]; result.low[1] |= b.low[1];
    if (!b.extra) return result;
    if (!a.extra || (a.high == b.high && a.extra == b.extra)) {
        result.high = b.high; result.extra = b.extra; return result;
    }
    size_t count = a.extra > b.extra ? a.extra : b.extra;
    unsigned long long *tail = work_arena_array(count, sizeof *tail);
    if (!tail) return SLOT_EMPTY;
    for (size_t i = 0; i < count; i++) tail[i] = slot_set_word(a, i + 2) | slot_set_word(b, i + 2);
    result.high = tail; result.extra = count;
    return result;
}

/* Ritorna 1 se set contiene tutti i bit di wanted, anche oltre le prime
 * due parole. Un bit mancante basta a smentire l'inclusione. */
static inline int slot_set_includes(SlotSet set, SlotSet wanted) {
    for (size_t i = 0; i < 2 + wanted.extra; i++)
        if (slot_set_word(wanted, i) & ~slot_set_word(set, i)) return 0;
    return 1;
}

/* Ritorna 1 se i due insiemi condividono almeno una variabile. */
static inline int slot_set_intersects(SlotSet a, SlotSet b) {
    size_t count = a.extra < b.extra ? a.extra : b.extra;
    for (size_t i = 0; i < 2 + count; i++)
        if (slot_set_word(a, i) & slot_set_word(b, i)) return 1;
    return 0;
}

/* =============================================================================
 * 3. NUMERI ESATTI: RAZIONALI E RAZIONALI COMPLESSI
 * ============================================================================
 *
 * Nessun numero in virgola mobile: un errore di arrotondamento farebbe
 * sembrare diverso da zero un valore nullo, e la dimostrazione crollerebbe.
 *
 * I coefficienti dei polinomi sono numeri a + b i con a e b razionali. La
 * parte immaginaria serve solo alla trigonometria (capitolo 11): negli
 * enunciati senza seni e coseni resta sempre zero.
 *
 * Le due forme di un razionale (Frac):
 *
 *   - PICCOLA: numeratore e denominatore in due long long, entrambi sotto
 *     COEF_LIMIT in valore assoluto. Il prodotto di due di essi e la somma di
 *     due prodotti stanno in un __int128, quindi ogni operazione è un conto
 *     diretto. È la forma di quasi tutti i numeri del programma.
 *   - GRANDE: numeratore e denominatore sono interi senza un limite fisso,
 *     scritti a cifre di 32 bit (3a) e conservati in una memoria a parte
 *     (3b). Serve dove i conti crescono con il problema, come il passo di una
 *     ricorrenza di ordine alto (capitolo 11r): lì un tetto fisso sui numeri
 *     sarebbe un tetto sull'ordine.
 *
 * Forma canonica: un numero che entra nella forma piccola è sempre scritto
 * piccolo. Così due numeri uguali hanno la stessa forma, e nella stessa
 * forma gli stessi campi o le stesse cifre: è ciò che usa frac_same().
 *
 * Un solo tetto, BIG_WORDS cifre (4096 bit) per numeratore e denominatore.
 * Oltre, il conto annota "numbers too large for exact computation" e si
 * ferma: è un limite di lavoro, come la memoria, non di esattezza. Nessun
 * numero viene mai arrotondato.
 *
 * Perché i numeri grandi non stanno nell'arena. L'arena torna spesso
 * indietro dopo un tentativo (arena_used = mark), e un numero calcolato nel
 * tentativo può sopravvivere al ritorno indietro: lo si ritorna, lo si copia
 * in una struttura più vecchia. Se le sue cifre stessero nell'arena,
 * verrebbero sovrascritte e il numero cambierebbe valore in silenzio. La
 * memoria dei numeri grandi invece cresce soltanto, e si svuota tutta tra un
 * enunciato e il successivo (big_restart(), chiamata dove l'arena torna ad
 * arena_keep). Ogni svuotamento apre un giro nuovo: un numero grande ricorda
 * il giro in cui è nato, e leggerlo in un giro successivo fallisce invece di
 * leggere le cifre di un altro numero.
 *
 * I campi di Frac hanno nomi (num64, den64) che non invitano a leggerli:
 * fuori da questo capitolo si passa sempre per le funzioni di 3c.
 * frac_num() e frac_den() danno il valore di un numero piccolo, e su uno
 * grande falliscono come falliva un conto troppo grande; frac_is_zero(),
 * frac_sign(), frac_is_int(), frac_same() e frac_cmp() valgono per entrambe
 * le forme.
 *
 * I controlli a campione. Alcuni conti non dimostrano nulla: calcolano
 * l'enunciato nei primi valori di n per smentirlo, o per ricontrollare una
 * dimostrazione, e si fermano senza obiezioni quando i numeri escono dai
 * limiti del programma. I loro valori possono crescere senza fine (2^{n^2},
 * o il grado che raddoppia in t_{n+1} = 2 t_n / (1 - t_n^2)), e con i numeri
 * grandi il conto di un valore può costare mille volte quello del
 * precedente senza dire di più. Il loro limite non è la grandezza dei
 * numeri, che può venire dall'enunciato stesso (2^{100} k), ma il lavoro:
 * per ogni valore il controllo dà a sample_work SAMPLE_WORK operazioni su
 * cifre, e quando finiscono il conto fallisce con "numbers too large for
 * exact computation", come falliva prima dei numeri grandi.
 *
 * Il capitolo è diviso in paragrafi: 3a gli interi di lavoro, 3b la memoria
 * dei numeri grandi, 3c i razionali, 3d i razionali complessi. Il
 * verificatore (checker.c) ha i suoi numeri grandi, scritti a parte: chi
 * ricontrolla una dimostrazione non deve condividere codice con chi l'ha
 * trovata.
 */

/* I razionali tengono numeratore e denominatore sotto 2^62, così il prodotto
 * di due di essi e la somma di due prodotti stanno sempre in un __int128. */
#define COEF_LIMIT ((__int128)1 << 62)

/* Un numero razionale: il coefficiente di un termine, un valore, un
 * esponente di un monomio (capitolo 4).
 *
 * Invariante. Forma piccola: den64 >= 1, |num64| e den64 sotto COEF_LIMIT,
 * frazione ridotta ai minimi termini; vale num64 / den64. Forma grande:
 * den64 = 0, e num64 dice dove sta il numero nella memoria di 3b (il giro e
 * la posizione del suo record); il numero, ridotto, ha il numeratore o il
 * denominatore oltre COEF_LIMIT. Si legge solo con le funzioni di 3c. */
typedef struct { long long num64, den64; } Frac;

/* Massimo comun divisore di |a| e |b| con l'algoritmo di Euclide:
 * gcd(a, b) = gcd(b, a mod b), finché il resto è zero. */
static __int128 gcd128(__int128 a, __int128 b) {
    if (a < 0) a = -a;
    if (b < 0) b = -b;
    while (b) { __int128 t = a % b; a = b; b = t; }
    return a;
}

/* L'algoritmo di Euclide esteso: ritorna g, il massimo comun divisore di a
 * e b, mai negativo, e mette in *u e *v due interi con u a + v b = g, i
 * coefficienti di Bézout.
 *
 * Si tengono due righe r = s |a| + t |b|, all'inizio (|a|, 1, 0) e
 * (|b|, 0, 1), e a ogni passo si toglie dalla prima q volte la seconda, con q
 * il quoziente dei due r: la riga nuova vale ancora, perché è una
 * differenza di righe vere, e i resti sono quelli di gcd128(). Quando il
 * secondo resto è zero, il primo è il massimo comun divisore. Nessun s e
 * nessun t supera in valore assoluto il più grande tra |a| e |b|, quindi i
 * conti stanno in long long. Alla fine si rimettono i segni di a e b. Con
 * a = b = 0 ritorna 0, con u = 1 e v = 0. a e b devono essere diversi da
 * LLONG_MIN, il cui opposto non è un long long.
 *
 * Il risultato non si ricontrolla qui: lo ricontrolla il verificatore, che
 * moltiplica (8h di checker.c), e la dimostrazione scritta, che rilegge
 * l'identità (put_divisors()). */
static long long bezout(long long a, long long b, long long *u, long long *v) {
    long long r0 = a < 0 ? -a : a, r1 = b < 0 ? -b : b, s0 = 1, s1 = 0, t0 = 0, t1 = 1;
    while (r1) {
        long long q = r0 / r1, next;
        next = r0 - q * r1; r0 = r1; r1 = next;
        next = s0 - q * s1; s0 = s1; s1 = next;
        next = t0 - q * t1; t0 = t1; t1 = next;
    }
    *u = a < 0 ? -s0 : s0;
    *v = b < 0 ? -t0 : t0;
    return r0;
}

/* -----------------------------------------------------------------------------
 * 3a. Gli interi di lavoro
 *
 * Un intero di lavoro è scritto in base 2^32: le cifre sono uint32_t, e il
 * prodotto di due cifre più due riporti sta in un uint64_t. Le operazioni
 * sono quelle della scuola: somma e differenza cifra per cifra con il
 * riporto, prodotto di ogni cifra per ogni cifra, divisione con l'algoritmo
 * D di Knuth (big_divmod()), massimo comun divisore con Euclide. Bastano:
 * i numeri del programma hanno al più qualche migliaio di bit, e lì i metodi
 * veloci (Karatsuba, Lehmer) non ripagano il codice in più.
 */

/* Le cifre del più grande numeratore, o denominatore, di un numero grande:
 * 128 cifre di 32 bit, 4096 bit. */
#define BIG_WORDS 128

/* Le cifre di un intero di lavoro: il prodotto di due numeri di BIG_WORDS
 * cifre, più una cifra per la somma di due prodotti, più una di margine. */
#define BIG_CAPACITY (2 * BIG_WORDS + 2)

/* Un intero di lavoro: vale (-1)^negative per la somma dei d[i] 2^{32 i},
 * per i da 0 a count - 1. Invariante: d[count - 1] non è zero, e lo zero ha
 * count = 0 e negative = 0. È il tipo dei conti, sulla pila: un numero che
 * si conserva va in un Frac (3b). */
typedef struct {
    int negative;                /* 1 se il numero è minore di zero */
    int count;                   /* cifre valide in d, da 0 a BIG_CAPACITY */
    uint32_t d[BIG_CAPACITY];    /* cifre, dalla meno significativa */
} BigInt;

/* Copia a in out, solo le cifre valide: una BigInt intera è più di un
 * kilobyte, e i conti la copiano spesso. */
static void big_copy(BigInt *out, const BigInt *a) {
    out->negative = a->negative;
    out->count = a->count;
    memcpy(out->d, a->d, sizeof a->d[0] * (size_t)a->count);
}

/* Toglie a a le cifre zero più alte; lo zero non ha segno. */
static void big_trim(BigInt *a) {
    while (a->count > 0 && a->d[a->count - 1] == 0) a->count--;
    if (a->count == 0) a->negative = 0;
}

/* Mette in a l'intero v. Il modulo si calcola in un unsigned __int128, che
 * contiene anche il modulo del più negativo degli __int128. */
static void big_set(BigInt *a, __int128 v) {
    unsigned __int128 size = v < 0 ? -(unsigned __int128)v : (unsigned __int128)v;
    a->negative = v < 0;
    a->count = 0;
    for (; size; size >>= 32) a->d[a->count++] = (uint32_t)size;
}

/* Confronta i moduli: -1, 0 o 1 secondo che |a| sia minore, uguale o
 * maggiore di |b|. */
static int big_compare_size(const BigInt *a, const BigInt *b) {
    if (a->count != b->count) return a->count < b->count ? -1 : 1;
    for (int i = a->count - 1; i >= 0; i--)
        if (a->d[i] != b->d[i]) return a->d[i] < b->d[i] ? -1 : 1;
    return 0;
}

/* Il lavoro sui numeri grandi di un valore di un controllo a campione (in
 * testa al capitolo), in operazioni su cifre: il prodotto di due cifre di
 * 32 bit conta 1, quello di due numeri di 256 bit 64. Bastano trecento di
 * quei prodotti per calcolare nei primi valori di n un enunciato con
 * costanti come 2^{100} o 10^{20}; un conto che cresce senza fine si ferma
 * in meno di un millisecondo. Un tetto più alto rallenta i controlli che
 * finiscono comunque fermati (cos^{2^n} x), senza farne riuscire altri. */
#define SAMPLE_WORK 20000

/* Il lavoro che resta al valore in corso di un controllo a campione; -1
 * fuori dai controlli a campione, dove i conti non hanno un tetto di
 * lavoro ma solo quello di BIG_WORDS. Chi lo mette lo rimette com'era. */
static long long sample_work = -1;

/* Toglie cost dal lavoro che resta al controllo a campione in corso, se ce
 * n'è uno; ritorna 0, con fail(), se il lavoro non basta. */
static int big_charge(long long cost) {
    if (sample_work < 0) return 1;
    if (cost > sample_work) {
        sample_work = 0;
        fail("numbers too large for exact computation");
        return 0;
    }
    sample_work -= cost;
    return 1;
}

/* Mette in out a + b, o a - b se minus vale 1. out può essere a o b.
 * Ritorna 0, con fail(), se il risultato non entra in BIG_CAPACITY cifre.
 *
 * Se a e il secondo addendo hanno lo stesso segno si sommano i moduli e il
 * segno resta; altrimenti si toglie il modulo minore dal maggiore, e il
 * segno è quello del maggiore. */
static int big_add(BigInt *out, const BigInt *a, const BigInt *b, int minus) {
    int b_negative = b->count ? b->negative ^ minus : 0;
    BigInt r;
    if (a->negative == b_negative) {
        int n = a->count > b->count ? a->count : b->count;
        if (n + 1 > BIG_CAPACITY) { fail("numbers too large for exact computation"); return 0; }
        uint64_t carry = 0;
        for (int i = 0; i < n; i++) {
            carry += (uint64_t)(i < a->count ? a->d[i] : 0) + (i < b->count ? b->d[i] : 0);
            r.d[i] = (uint32_t)carry;
            carry >>= 32;
        }
        r.d[n] = (uint32_t)carry;
        r.count = n + 1;
        r.negative = a->negative;
    } else {
        /* Il maggiore in modulo meno il minore: nessun prestito alla fine. */
        int order = big_compare_size(a, b);
        const BigInt *large = order >= 0 ? a : b, *small = order >= 0 ? b : a;
        uint64_t borrow = 0;
        for (int i = 0; i < large->count; i++) {
            uint64_t take = (uint64_t)(i < small->count ? small->d[i] : 0) + borrow;
            borrow = large->d[i] < take;
            r.d[i] = (uint32_t)((uint64_t)large->d[i] + (borrow << 32) - take);
        }
        r.count = large->count;
        r.negative = order >= 0 ? a->negative : b_negative;
    }
    big_trim(&r);
    big_copy(out, &r);
    return 1;
}

/* Mette in out a b. out può essere a o b. Ritorna 0, con fail(), se il
 * prodotto non entra in BIG_CAPACITY cifre. */
static int big_mul(BigInt *out, const BigInt *a, const BigInt *b) {
    if (a->count + b->count > BIG_CAPACITY) { fail("numbers too large for exact computation"); return 0; }
    if (!big_charge((long long)a->count * b->count)) return 0;
    BigInt r;
    r.count = a->count + b->count;
    memset(r.d, 0, sizeof r.d[0] * (size_t)r.count);
    for (int i = 0; i < a->count; i++) {
        /* La riga di a_i: (2^32 - 1)^2 + 2 (2^32 - 1) = 2^64 - 1 non trabocca. */
        uint64_t carry = 0;
        for (int j = 0; j < b->count; j++) {
            carry += (uint64_t)a->d[i] * b->d[j] + r.d[i + j];
            r.d[i + j] = (uint32_t)carry;
            carry >>= 32;
        }
        r.d[i + b->count] = (uint32_t)carry;
    }
    r.negative = a->negative ^ b->negative;
    big_trim(&r);
    big_copy(out, &r);
    return 1;
}

/* Divide a per b, che non è zero: mette in *q il quoziente troncato verso
 * zero, con il segno di a b, e in *r il resto, con il segno di a, così che
 * a = q b + r e |r| < |b|. q e r non possono essere a o b.
 *
 * Teacher: l'algoritmo D di Knuth (The Art of Computer Programming, vol. 2,
 * 4.3.1). Si fa la divisione in colonna in base B = 2^32, una cifra del
 * quoziente per volta, dalla più alta. La cifra si stima dalle due cifre
 * più alte del resto parziale divise per la cifra più alta di b:
 *
 *   D1. si spostano a e b a sinistra degli stessi s bit, così che la cifra
 *       più alta di b abbia il bit alto acceso. Il quoziente non cambia, e
 *       la stima qhat della cifra supera quella vera al più di 2;
 *   D3. la stima si corregge con la seconda cifra di b: finché
 *       qhat v[n-2] > (rhat B + u[j+n-2]) si cala qhat di 1. Dopo, qhat è
 *       giusta o più grande di 1;
 *   D4. si toglie qhat b dal resto parziale; se il risultato è negativo
 *       (succede di rado, con probabilità circa 2 / B), qhat era più grande
 *       di 1:
 *   D6. si cala qhat e si somma b una volta.
 * Alla fine il resto è il resto parziale, spostato a destra degli s bit.
 * Con b di una cifra sola basta la divisione corta, cifra per cifra. */
static void big_divmod(const BigInt *a, const BigInt *b, BigInt *q, BigInt *r) {
    int n = b->count, m = a->count - b->count;
    q->negative = a->negative ^ b->negative;
    r->negative = a->negative;
    if (m < 0) {
        /* |a| < |b|: quoziente zero e resto a. */
        q->count = 0;
        q->negative = 0;
        big_copy(r, a);
        return;
    }

    /* Divisione corta. */
    if (n == 1) {
        uint64_t rest = 0;
        for (int i = a->count - 1; i >= 0; i--) {
            rest = (rest << 32) | a->d[i];
            q->d[i] = (uint32_t)(rest / b->d[0]);
            rest %= b->d[0];
        }
        q->count = a->count;
        r->d[0] = (uint32_t)rest;
        r->count = 1;
        big_trim(q);
        big_trim(r);
        return;
    }

    /* D1. Normalizzazione: v = b << s, u = a << s con una cifra in più. */
    int s = 0;
    while (!(b->d[n - 1] << s & 0x80000000u)) s++;
    uint32_t v[BIG_CAPACITY], u[BIG_CAPACITY + 1];
    for (int i = n - 1; i > 0; i--) v[i] = (b->d[i] << s) | (s ? b->d[i - 1] >> (32 - s) : 0);
    v[0] = b->d[0] << s;
    u[a->count] = s ? a->d[a->count - 1] >> (32 - s) : 0;
    for (int i = a->count - 1; i > 0; i--) u[i] = (a->d[i] << s) | (s ? a->d[i - 1] >> (32 - s) : 0);
    u[0] = a->d[0] << s;

    for (int j = m; j >= 0; j--) {
        /* D3. La stima della cifra j del quoziente, e la sua correzione. */
        uint64_t top = ((uint64_t)u[j + n] << 32) | u[j + n - 1];
        uint64_t qhat = top / v[n - 1], rhat = top % v[n - 1];
        while (qhat > 0xffffffffu || qhat * v[n - 2] > ((rhat << 32) | u[j + n - 2])) {
            qhat--;
            rhat += v[n - 1];
            if (rhat > 0xffffffffu) break;
        }

        /* D4. u[j .. j + n] -= qhat v. Il prestito di una cifra è 1 quando
         * la differenza, presa in un uint64_t, è "negativa": i suoi 32 bit
         * alti sono allora tutti accesi. */
        uint64_t carry = 0, borrow = 0;
        for (int i = 0; i < n; i++) {
            uint64_t product = qhat * v[i] + carry;
            carry = product >> 32;
            uint64_t difference = (uint64_t)u[i + j] - (product & 0xffffffffu) - borrow;
            u[i + j] = (uint32_t)difference;
            borrow = difference >> 63;
        }
        uint64_t difference = (uint64_t)u[j + n] - carry - borrow;
        u[j + n] = (uint32_t)difference;

        /* D6. Il resto parziale è andato sotto zero: qhat era uno di troppo.
         * Sommando v una volta il riporto finale annulla il prestito. */
        if (difference >> 63) {
            qhat--;
            uint64_t sum = 0;
            for (int i = 0; i < n; i++) {
                sum += (uint64_t)u[i + j] + v[i];
                u[i + j] = (uint32_t)sum;
                sum >>= 32;
            }
            u[j + n] += (uint32_t)sum;
        }
        q->d[j] = (uint32_t)qhat;
    }
    q->count = m + 1;
    big_trim(q);

    /* Il resto: le n cifre basse di u, spostate a destra di s bit. */
    for (int i = 0; i < n; i++) r->d[i] = (u[i] >> s) | (s ? u[i + 1] << (32 - s) : 0);
    r->count = n;
    big_trim(r);
}

/* Mette in *g il massimo comun divisore di |a| e |b|, mai negativo: Euclide,
 * gcd(a, b) = gcd(b, a mod b) finché il secondo è zero. */
static void big_gcd(BigInt *g, const BigInt *a, const BigInt *b) {
    /* Tre posti che girano: x, y e il resto; nessuna copia nel ciclo. */
    BigInt place[3], q;
    BigInt *x = &place[0], *y = &place[1], *rest = &place[2];
    big_copy(x, a);
    big_copy(y, b);
    x->negative = y->negative = 0;
    while (y->count) {
        big_divmod(x, y, &q, rest);
        rest->negative = 0;
        BigInt *spare = x;
        x = y;
        y = rest;
        rest = spare;
    }
    big_copy(g, x);
}

/* Ritorna 1, e mette il valore in *v, se |a| è sotto COEF_LIMIT: è la
 * domanda "entra nella forma piccola?". */
static int big_small(const BigInt *a, long long *v) {
    if (a->count > 2 || (a->count == 2 && a->d[1] >= (1u << 30))) return 0;
    long long size = (long long)(a->count > 1 ? (uint64_t)a->d[1] << 32 : 0) + (a->count ? a->d[0] : 0);
    *v = a->negative ? -size : size;
    return 1;
}

/* -----------------------------------------------------------------------------
 * 3b. La memoria dei numeri grandi
 *
 * Un numero grande è un record di uint32_t in big_pool: [negativo, cifre del
 * numeratore, cifre del denominatore, le cifre del numeratore, quelle del
 * denominatore]. La memoria cresce soltanto e si svuota tra un enunciato e il
 * successivo (in testa al capitolo). num64 di un Frac grande è
 * giro << BIG_OFFSET_BITS | posizione: il giro occupa 36 bit, abbastanza
 * perché non torni mai lo stesso.
 */

/* Il massimo della memoria dei numeri grandi: 2^26 parole, 256 MB. */
#define BIG_POOL_WORDS ((size_t)1 << 26)
/* I bit della posizione in num64: bastano per BIG_POOL_WORDS. */
#define BIG_OFFSET_BITS 27
/* Il giro va tenuto sotto 2^36, perché num64 resti positivo. */
#define BIG_ROUND_MASK ((1ULL << 36) - 1)

static uint32_t *big_pool;          /* i record, posseduti da questo paragrafo */
static size_t big_pool_used;        /* parole occupate */
static size_t big_pool_size;        /* parole a disposizione */
static unsigned long long big_round = 1;  /* il giro in corso */

/* Svuota la memoria dei numeri grandi e apre un giro nuovo: i Frac grandi
 * creati prima non si leggono più. Va chiamata dove l'arena torna ad
 * arena_keep, cioè all'inizio di un enunciato nuovo. */
static void big_restart(void) {
    big_round = (big_round + 1) & BIG_ROUND_MASK;
    big_pool_used = 0;
}

/* Ritorna il Frac grande n / d, con d > 0, la frazione ridotta, e almeno uno
 * dei due oltre COEF_LIMIT, ma non oltre BIG_WORDS cifre. Se la memoria non
 * basta annota l'errore e ritorna 0. */
static Frac big_place(const BigInt *n, const BigInt *d) {
    size_t need = 3 + (size_t)n->count + (size_t)d->count;
    if (big_pool_size - big_pool_used < need) {
        size_t size = big_pool_size ? 2 * big_pool_size : (size_t)1 << 16;
        while (size - big_pool_used < need) size *= 2;
        uint32_t *grown = size <= BIG_POOL_WORDS ? realloc(big_pool, size * sizeof *grown) : NULL;
        if (!grown) { fail("working memory for large numbers exhausted"); return (Frac){0, 1}; }
        big_pool = grown;
        big_pool_size = size;
    }
    uint32_t *record = big_pool + big_pool_used;
    record[0] = (uint32_t)n->negative;
    record[1] = (uint32_t)n->count;
    record[2] = (uint32_t)d->count;
    memcpy(record + 3, n->d, sizeof n->d[0] * (size_t)n->count);
    memcpy(record + 3 + n->count, d->d, sizeof d->d[0] * (size_t)d->count);
    Frac x = {(long long)(big_round << BIG_OFFSET_BITS | big_pool_used), 0};
    big_pool_used += need;
    return x;
}

/* Ritorna il record del Frac grande x, o NULL, con fail(), se x è nato in
 * un giro precedente: un numero sopravvissuto al suo enunciato è un errore
 * del programma, e leggerlo darebbe le cifre di un altro numero. Lo stesso
 * per {0, 0}, un Frac azzerato e mai scritto: nessun giro è lo zero. */
static const uint32_t *big_record(Frac x) {
    unsigned long long handle = (unsigned long long)x.num64;
    if (!handle) { fail("internal error: a number with denominator zero"); return NULL; }
    size_t at = (size_t)(handle & (((unsigned long long)1 << BIG_OFFSET_BITS) - 1));
    if (handle >> BIG_OFFSET_BITS != big_round || at >= big_pool_used) {
        fail("internal error: a large number outlived its statement");
        return NULL;
    }
    return big_pool + at;
}

/* Mette in *n e *d il numeratore e il denominatore di x, in qualunque
 * forma. Se x non si legge (big_record()) mette 0 / 1. */
static void big_parts(Frac x, BigInt *n, BigInt *d) {
    if (x.den64) { big_set(n, x.num64); big_set(d, x.den64); return; }
    const uint32_t *record = big_record(x);
    if (!record) { big_set(n, 0); big_set(d, 1); return; }
    n->negative = (int)record[0];
    n->count = (int)record[1];
    d->negative = 0;
    d->count = (int)record[2];
    memcpy(n->d, record + 3, sizeof n->d[0] * (size_t)n->count);
    memcpy(d->d, record + 3 + n->count, sizeof d->d[0] * (size_t)d->count);
}

/* -----------------------------------------------------------------------------
 * 3c. I razionali
 *
 * Ogni operazione prova prima la forma piccola, con il conto in __int128 di
 * sempre; passa agli interi di lavoro solo se un operando è grande o il
 * risultato esce da COEF_LIMIT. Il risultato passa sempre da
 * frac_from_big() o da frac_make(), che riducono e scelgono la forma: così
 * resta canonico.
 */

/* Ritorna n / d come Frac, ridotta e nella forma canonica. Fallisce se d è
 * zero (non definito) o se un termine ridotto supera BIG_WORDS cifre. n e d
 * vengono modificati. */
static Frac frac_from_big(BigInt *n, BigInt *d) {
    if (!d->count) { fail_undefined("division by zero"); return (Frac){0, 1}; }
    if (d->negative) {
        d->negative = 0;
        n->negative = n->count ? !n->negative : 0;
    }

    /* Ai minimi termini. Con il denominatore 1, come per i coefficienti
     * interi, non c'è niente da ridurre. */
    if (d->count != 1 || d->d[0] != 1) {
        if (!big_charge((long long)(n->count + d->count) * (n->count + d->count))) return (Frac){0, 1};
        BigInt g, q, r;
        big_gcd(&g, n, d);
        if (g.count != 1 || g.d[0] != 1) {
            big_divmod(n, &g, &q, &r);
            big_copy(n, &q);
            big_divmod(d, &g, &q, &r);
            big_copy(d, &q);
        }
    }

    /* La forma. */
    long long top, bottom;
    if (big_small(n, &top) && big_small(d, &bottom)) return (Frac){top, bottom};
    if (n->count > BIG_WORDS || d->count > BIG_WORDS) { fail("numbers too large for exact computation"); return (Frac){0, 1}; }
    return big_place(n, d);
}

/* Ritorna num/den ridotta ai minimi termini, nella forma canonica. Fallisce
 * se den è zero. */
static Frac frac_make(__int128 num, __int128 den) {
    if (den == 0) { fail_undefined("division by zero"); return (Frac){0, 1}; }

    /* Il caso di sempre. Sotto 2^126 cambiare segno non trabocca. */
    const __int128 edge = (__int128)1 << 126;
    if (num < edge && num > -edge && den < edge && den > -edge) {
        if (den < 0) { num = -num; den = -den; }
        __int128 g = gcd128(num, den);
        if (g > 1) { num /= g; den /= g; }
        if (num < COEF_LIMIT && num > -COEF_LIMIT && den < COEF_LIMIT) return (Frac){(long long)num, (long long)den};
    }

    /* Fuori dalla forma piccola: il conto con gli interi di lavoro. */
    BigInt n, d;
    big_set(&n, num);
    big_set(&d, den);
    return frac_from_big(&n, &d);
}

/* L'intero v. */
static Frac frac_int(long long v) {
    if (v < COEF_LIMIT && v > -COEF_LIMIT) return (Frac){v, 1};
    return frac_make(v, 1);
}

/* Il numeratore di a, che deve essere piccolo: su un numero grande annota
 * "numbers too large for exact computation" e ritorna 0. Serve dove il
 * valore entra in un conto con gli interi del C (un esponente, un indice,
 * un numero da scrivere): lì un numero grande non entrerebbe comunque. */
static long long frac_num(Frac a) {
    if (a.den64) return a.num64;
    fail("numbers too large for exact computation");
    return 0;
}

/* Il denominatore di a, che deve essere piccolo, come frac_num(): su un
 * numero grande annota l'errore e ritorna 1. */
static long long frac_den(Frac a) {
    if (a.den64) return a.den64;
    fail("numbers too large for exact computation");
    return 1;
}

/* Confronta il numeratore (bottom 0) o il denominatore (bottom 1) di a
 * con v: -1, 0 o 1. A differenza di frac_num() e frac_den() vale per ogni
 * a: un numero grande può avere una parte piccola (1 / 2^{100}), e il
 * confronto con un intero piccolo ha sempre una risposta. È la forma da
 * usare dove si chiede solo se una parte vale 1, 2, o supera un tetto. */
static int frac_part_cmp(Frac a, int bottom, long long v) {
    if (a.den64) {
        long long x = bottom ? a.den64 : a.num64;
        return (x > v) - (x < v);
    }
    BigInt n, d, w;
    big_parts(a, &n, &d);
    big_set(&w, v);
    const BigInt *x = bottom ? &d : &n;
    int sx = x->count ? (x->negative ? -1 : 1) : 0, sw = w.count ? (w.negative ? -1 : 1) : 0;
    if (sx != sw) return (sx > sw) - (sx < sw);
    return sx < 0 ? -big_compare_size(x, &w) : big_compare_size(x, &w);
}

/* Ritorna 1 se a è zero. Lo zero è sempre piccolo. */
static int frac_is_zero(Frac a) { return a.den64 && a.num64 == 0; }

/* Il segno di a: -1, 0 o 1. */
static int frac_sign(Frac a) {
    if (a.den64) return (a.num64 > 0) - (a.num64 < 0);
    const uint32_t *record = big_record(a);
    return !record ? 0 : record[0] ? -1 : 1;
}

/* Ritorna 1 se a è un intero: il denominatore è 1. */
static int frac_is_int(Frac a) {
    if (a.den64) return a.den64 == 1;
    const uint32_t *record = big_record(a);
    return record && record[2] == 1 && record[3 + record[1]] == 1;
}

/* Ritorna 1 se a è nella forma grande: il numeratore o il denominatore
 * ridotti superano COEF_LIMIT. Serve a chi vuole fermare un conto che
 * cresce senza dargli un tetto proprio (vedi 7a). */
static int frac_is_big(Frac a) { return !a.den64; }

/* Ritorna 1 se a e b sono lo stesso numero. Per la forma canonica, numeri
 * uguali hanno la stessa forma e gli stessi campi o lo stesso record. */
static int frac_same(Frac a, Frac b) {
    if (a.den64 || b.den64) return a.num64 == b.num64 && a.den64 == b.den64;
    const uint32_t *x = big_record(a), *y = big_record(b);
    if (!x || !y) return 0;
    return x[0] == y[0] && x[1] == y[1] && x[2] == y[2] && !memcmp(x + 3, y + 3, sizeof *x * (size_t)(x[1] + x[2]));
}

/* -a. */
static Frac frac_neg(Frac a) {
    if (a.den64) return (Frac){-a.num64, a.den64};
    BigInt n, d;
    big_parts(a, &n, &d);
    n.negative = !n.negative;
    return frac_from_big(&n, &d);
}

/* a + b. Con denominatori uguali, come tra due interi, si sommano i soli
 * numeratori; altrimenti a/b + c/d = (a d + c b) / (b d). */
static Frac frac_add(Frac a, Frac b) {
    if (a.den64 && b.den64)
        return frac_make((__int128)a.num64 * b.den64 + (__int128)b.num64 * a.den64, (__int128)a.den64 * b.den64);
    BigInt an, ad, bn, bd;
    big_parts(a, &an, &ad);
    big_parts(b, &bn, &bd);
    if (big_compare_size(&ad, &bd) == 0) {
        if (!big_add(&an, &an, &bn, 0)) return (Frac){0, 1};
        return frac_from_big(&an, &ad);
    }
    if (!big_mul(&an, &an, &bd) || !big_mul(&bn, &bn, &ad) || !big_add(&an, &an, &bn, 0) || !big_mul(&ad, &ad, &bd)) return (Frac){0, 1};
    return frac_from_big(&an, &ad);
}

/* a b. */
static Frac frac_mul(Frac a, Frac b) {
    if (a.den64 && b.den64) return frac_make((__int128)a.num64 * b.num64, (__int128)a.den64 * b.den64);
    BigInt an, ad, bn, bd;
    big_parts(a, &an, &ad);
    big_parts(b, &bn, &bd);
    if (!big_mul(&an, &an, &bn) || !big_mul(&ad, &ad, &bd)) return (Frac){0, 1};
    return frac_from_big(&an, &ad);
}

/* a / b. Fallisce se b è zero. */
static Frac frac_div(Frac a, Frac b) {
    if (a.den64 && b.den64) return frac_make((__int128)a.num64 * b.den64, (__int128)a.den64 * b.num64);
    BigInt an, ad, bn, bd;
    big_parts(a, &an, &ad);
    big_parts(b, &bn, &bd);
    if (!big_mul(&an, &an, &bd) || !big_mul(&ad, &ad, &bn)) return (Frac){0, 1};
    return frac_from_big(&an, &ad);
}

/* Confronto: negativo, zero o positivo secondo che a sia minore, uguale o
 * maggiore di b. Con denominatori positivi, a/b < c/d se e solo se
 * a d < c b. */
static int frac_cmp(Frac a, Frac b) {
    if (a.den64 && b.den64) {
        __int128 left = (__int128)a.num64 * b.den64, right = (__int128)b.num64 * a.den64;
        return (left > right) - (left < right);
    }
    BigInt an, ad, bn, bd;
    big_parts(a, &an, &ad);
    big_parts(b, &bn, &bd);
    if (!big_mul(&an, &an, &bd) || !big_mul(&bn, &bn, &ad) || !big_add(&an, &an, &bn, 1)) return 0;
    return an.count == 0 ? 0 : an.negative ? -1 : 1;
}

/* Lo spazio per scrivere in decimale il numeratore o il denominatore di un
 * Frac: ogni cifra di 32 bit dà al più 10 cifre decimali, più il segno e
 * lo zero finale. */
#define FRAC_DIGITS (BIG_WORDS * 10 + 3)

/* Il massimo comun divisore di due razionali ridotti a/b e c/d, mai
 * negativo: G / M con G = gcd(a, c) e M = mcm(b, d). È il più grande
 * razionale di cui tutti e due sono multipli interi. (a/b) / (G/M) =
 * (a/G) (M/b) è un intero, e lo stesso vale per c/d; i due quozienti non
 * hanno primi comuni: un primo p che li dividesse dividerebbe a/G e c/G, o
 * M/b e M/d (ma M ha l'esponente di p del più grande tra b e d), o a e b, o
 * c e d (p | M/d vuol dire che p divide b), e nessuna di queste coppie ha
 * divisori comuni. Quindi G/M per un t > 1 non va più bene.
 * gcd(0, v) = |v|: lo zero è il punto di partenza di chi accumula il
 * contenuto di un polinomio, il gcd dei suoi coefficienti. */
static Frac frac_gcd(Frac x, Frac y) {
    if (x.den64 && y.den64) {
        __int128 g = gcd128(x.den64, y.den64);
        return frac_make(gcd128(x.num64, y.num64), (__int128)x.den64 / g * y.den64);
    }
    BigInt xn, xd, yn, yd, top, g, q, r;
    big_parts(x, &xn, &xd);
    big_parts(y, &yn, &yd);
    big_gcd(&top, &xn, &yn);
    big_gcd(&g, &xd, &yd);
    big_divmod(&xd, &g, &q, &r);
    if (!big_mul(&q, &q, &yd)) return frac_int(1);
    return frac_from_big(&top, &q);
}

/* Lo spazio per scrivere in LaTeX un Frac qualsiasi, con il segno e
 * \frac{}{} (frac_latex()). */
#define FRAC_LATEX_BYTES (2 * FRAC_DIGITS + 16)

/* Quale parte di un Frac scrivere con frac_digits(): il numeratore con il
 * suo segno, il suo valore assoluto, il denominatore. */
typedef enum { FRAC_TOP, FRAC_SIZE, FRAC_BOTTOM } FracPart;

/* Scrive in text, di FRAC_DIGITS byte, la parte part di v in decimale, e
 * ritorna text. Serve a chi scrive un numero nella dimostrazione o nel
 * certificato: vale per entrambe le forme, senza i limiti di frac_num().
 *
 * Le cifre si ricavano dividendo per 10^9, il più grande potere di dieci
 * che entra in una cifra di 32 bit: ogni resto è un gruppo di nove cifre
 * decimali, dal meno significativo. Il gruppo più alto si scrive senza gli
 * zeri davanti, gli altri con tutte le nove cifre. */
static const char *frac_digits(Frac v, FracPart part, char *text) {
    BigInt n, d;
    big_parts(v, &n, &d);
    BigInt *x = part == FRAC_BOTTOM ? &d : &n;
    uint32_t group[BIG_WORDS * 2 + 2];
    int groups = 0, count = x->count;
    while (count > 0) {
        uint64_t rest = 0;
        for (int i = count - 1; i >= 0; i--) {
            rest = (rest << 32) | x->d[i];
            x->d[i] = (uint32_t)(rest / 1000000000u);
            rest %= 1000000000u;
        }
        group[groups++] = (uint32_t)rest;
        while (count > 0 && x->d[count - 1] == 0) count--;
    }
    size_t used = (size_t)snprintf(text, FRAC_DIGITS, "%s%u", part == FRAC_TOP && x->negative ? "-" : "", groups ? group[groups - 1] : 0);
    for (int i = groups - 2; i >= 0; i--) used += (size_t)snprintf(text + used, FRAC_DIGITS - used, "%09u", group[i]);
    return text;
}

/* Parte intera inferiore di a: il più grande intero non maggiore di a. La
 * divisione del C tronca verso zero, quindi i negativi vanno corretti. Se
 * la parte intera non entra nella forma piccola annota l'errore. */
static long long frac_floor(Frac a) {
    if (a.den64) {
        long long q = a.num64 / a.den64;
        return (a.num64 % a.den64 < 0) ? q - 1 : q;
    }
    BigInt n, d, q, r;
    long long whole;
    big_parts(a, &n, &d);
    big_divmod(&n, &d, &q, &r);
    if (!big_small(&q, &whole)) { fail("numbers too large for exact computation"); return 0; }
    return r.negative ? whole - 1 : whole;
}

/* La divisione euclidea dell'intero a per l'intero d: mette in *q il
 * quoziente e in *r il resto, e ritorna 1; ritorna 0, senza toccare *q e
 * *r, se a o d non è intero.
 *
 * Teacher: per d diverso da zero esistono e sono unici due interi q e r con
 *
 *   a = d q + r   e   0 \le r < |d|.
 *
 * Esistenza: tra gli interi a - d t, al variare di t, ce ne sono di non
 * negativi; il più piccolo è r, ed è minore di |d|, perché altrimenti
 * r - |d| sarebbe un altro dei numeri, non negativo e più piccolo.
 * Unicità: da d q + r = d q' + r' viene d (q - q') = r' - r, e
 * |r' - r| < |d| forza q = q'. È la divisione di Dafny (Leino, Program
 * Proofs): il resto non è mai negativo, anche con a o d negativi, così
 * 7 div -2 = -3 e -7 div 2 = -4, con resto 1 in tutti e due.
 * La divisione del C tronca verso zero e dà un resto con il segno di a: se
 * è negativo, gli si somma |d| e il quoziente si sposta di un passo
 * (d q + r = d (q - sgn d) + (r + |d|)).
 *
 * Per d = 0 il risultato è q = 0, r = a: una convenzione che rende la
 * divisione una funzione totale (a = 0 q + r vale ancora). Chi ragiona sui
 * programmi non la usa mai: lì dividere per zero è un errore di esecuzione
 * (cs.c, capitolo C6), e ogni divisione porta la condizione "divisore
 * diverso da zero". */
static int frac_euclid(Frac a, Frac d, Frac *q, Frac *r) {
    if (!frac_is_int(a) || !frac_is_int(d)) return 0;
    if (frac_is_zero(d)) {
        *q = frac_int(0);
        *r = a;
        return 1;
    }

    /* Il caso di sempre: sotto COEF_LIMIT i conti del C non traboccano. */
    if (a.den64 && d.den64) {
        long long x = a.num64, y = d.num64, t = x / y, s = x % y;
        if (s < 0) {
            s += y < 0 ? -y : y;
            t += y < 0 ? 1 : -1;
        }
        *q = frac_int(t);
        *r = frac_int(s);
        return 1;
    }

    /* Con un numero grande, la divisione troncata degli interi di lavoro
     * (big_divmod()) e la stessa correzione. */
    BigInt an, ad, dn, dd, bq, br, one;
    big_parts(a, &an, &ad);
    big_parts(d, &dn, &dd);
    big_divmod(&an, &dn, &bq, &br);
    int negative = br.negative;
    big_set(&one, 1);
    *q = frac_from_big(&bq, &one);
    big_set(&one, 1);
    *r = frac_from_big(&br, &one);
    if (negative) {
        *r = frac_add(*r, frac_sign(d) < 0 ? frac_neg(d) : d);
        *q = frac_add(*q, frac_int(frac_sign(d) < 0 ? 1 : -1));
    }
    return 1;
}

/* L'o esclusivo bit per bit degli interi a e b: lo mette in *out e ritorna
 * 1; ritorna 0, senza toccare *out, se a o b non è intero.
 *
 * Teacher: un intero si scrive in complemento a due con infiniti bit di
 * segno: un numero non negativo ha da un certo punto in poi solo zeri, uno
 * negativo solo uni (-1 = ...1111, -2 = ...1110). Lo xor confronta i bit
 * posto per posto e vale 1 dove sono diversi; il risultato ha ancora da un
 * certo punto in poi bit tutti uguali, quindi è un intero. Su numeri non
 * negativi è lo xor di sempre (5 xor 3 = 6); con i negativi, -1 xor x =
 * -1 - x. Le leggi che il motore usa (capitolo 18p-23 di main.c) valgono
 * per ogni intero: lo xor è associativo e commutativo, x xor 0 = x e
 * x xor x = 0, cioè gli interi con lo xor sono un gruppo in cui ogni
 * elemento è l'inverso di se stesso.
 *
 * Per i numeri grandi si torna ai non negativi: il complemento di x,
 * ~x = -1 - x, cambia tutti i bit, e ~x xor y = ~(x xor y). Si complementa
 * ogni operando negativo, si fa lo xor cifra per cifra dei moduli, e si
 * complementa il risultato se gli operandi negativi erano uno solo. */
static int frac_xor(Frac a, Frac b, Frac *out) {
    if (!frac_is_int(a) || !frac_is_int(b)) return 0;

    /* Il caso di sempre: |a|, |b| < 2^62, e i bit 62 e 63 di un long long
     * sono copie del segno, quindi anche lo xor sta sotto 2^62. */
    if (a.den64 && b.den64) {
        *out = frac_int((long long)((unsigned long long)a.num64 ^ (unsigned long long)b.num64));
        return 1;
    }

    /* Con un numero grande: i complementi, lo xor dei moduli, il
     * complemento del risultato. */
    BigInt x[2], scrap, one, result;
    Frac v[2] = {a, b};
    int flips = 0;
    for (int i = 0; i < 2; i++) {
        if (frac_sign(v[i]) < 0) {
            v[i] = frac_add(frac_neg(v[i]), frac_int(-1));
            flips ^= 1;
        }
        big_parts(v[i], &x[i], &scrap);
    }
    int count = x[0].count > x[1].count ? x[0].count : x[1].count;
    result.negative = 0;
    result.count = count;
    for (int i = 0; i < count; i++) result.d[i] = (i < x[0].count ? x[0].d[i] : 0) ^ (i < x[1].count ? x[1].d[i] : 0);
    big_trim(&result);
    big_set(&one, 1);
    Frac value = frac_from_big(&result, &one);
    *out = flips ? frac_add(frac_neg(value), frac_int(-1)) : value;
    return 1;
}

/* -----------------------------------------------------------------------------
 * 3d. I razionali complessi
 */

/* Un numero complesso re + im i a coordinate razionali: il coefficiente di un
 * termine di polinomio. */
typedef struct { Frac re, im; } Num;

static Num num_int(long long v) { return (Num){frac_int(v), frac_int(0)}; }
static Num num_frac(Frac v) { return (Num){v, frac_int(0)}; }
static int num_is_zero(Num a) { return frac_is_zero(a.re) && frac_is_zero(a.im); }
static int num_equal(Num a, Num b) { return frac_same(a.re, b.re) && frac_same(a.im, b.im); }
static Num num_neg(Num a) { return (Num){frac_neg(a.re), frac_neg(a.im)}; }
static Num num_add(Num a, Num b) { return (Num){frac_add(a.re, b.re), frac_add(a.im, b.im)}; }

/* (a + b i)(c + d i) = (ac - bd) + (ad + bc) i. */
static Num num_mul(Num a, Num b) {
    return (Num){frac_add(frac_mul(a.re, b.re), frac_neg(frac_mul(a.im, b.im))),
                 frac_add(frac_mul(a.re, b.im), frac_mul(a.im, b.re))};
}

/* 1 / (a + b i) = (a - b i) / (a^2 + b^2): si moltiplica sopra e sotto per il
 * coniugato. Fallisce se a + b i è zero.
 *
 * Un numero reale si inverte da solo, senza passare per a^2: quel quadrato
 * usciva dai limiti del calcolo esatto già per 1 / 11^9, e una radice cubica
 * di 11^9 non veniva calcolata. */
static Num num_inv(Num a) {
    if (frac_is_zero(a.im)) return (Num){frac_div(frac_int(1), a.re), frac_int(0)};
    Frac norm = frac_add(frac_mul(a.re, a.re), frac_mul(a.im, a.im));
    return (Num){frac_div(a.re, norm), frac_neg(frac_div(a.im, norm))};
}
