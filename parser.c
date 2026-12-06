/* =============================================================================
 * parser.c: la lettura del LaTeX
 * =============================================================================
 *
 * COSA FA
 *
 * Trasforma il testo LaTeX in alberi: è la parte di mathresearcher che
 * legge. Da un file .tex estrae gli enunciati, uno per \item; di ogni
 * enunciato costruisce l'albero che il motore, in main.c, dimostra o
 * smentisce. Qui non c'è nessuna regola di dimostrazione: un errore in questo
 * file fa leggere un enunciato diverso da quello scritto, non dimostrare un
 * enunciato falso con passi sbagliati. Per questo le convenzioni di lettura
 * (che cosa vuol dire `2k`, dove finisce il termine di una somma, che cosa è
 * un insieme e che cosa un numero) sono scritte per esteso in testa ai
 * capitoli: sono l'unico posto in cui il lettore decide qualcosa.
 *
 * COME È FATTO
 *
 * Sei notazioni, sei alberi, una sola tecnica (discesa ricorsiva:
 * una funzione per regola della grammatica):
 *
 *   - le espressioni, con somme, prodotti, potenze e funzioni: Node
 *     (capitoli 8 e 9), su cui poggiano anche gli enunciati sulle derivate
 *     e sugli integrali (9j), e quelli sulle funzioni di più variabili, con
 *     le derivate parziali, il gradiente e l'hessiana (capitolo 34);
 *   - gli enunciati sugli insiemi: SetNode (capitolo 14);
 *   - gli enunciati con quantificatori, gli insiemi numerici e gli insiemi
 *     di soluzioni: Formula (capitolo 17), le cui foglie sono espressioni;
 *   - gli enunciati su insiemi qualsiasi, con elementi, operazioni,
 *     applicazioni e relazioni senza una regola: Sentence (paragrafo 17o,
 *     in fondo al capitolo 17), le cui foglie sono Elem. Vi si scrive anche
 *     come nei libri, con immagini, controimmagini e insiemi di coppie dati
 *     da una regola (SetTerm, 17p); il lettore svolge quella notazione nelle
 *     condizioni sugli elementi (17q), che sono le sole che il motore vede,
 *     insieme ai quantificatori sulle parti di un insieme (17u). Così anche
 *     il numero degli elementi di un insieme confrontato con un numero
 *     scritto, |T| = 3 (17x).
 *     Le relazioni e le applicazioni tra le parti di un insieme si svolgono
 *     invece in un enunciato del capitolo 14 (17r, in fondo a quel
 *     capitolo), quando lì si sanno decidere; altrimenti, e per le famiglie
 *     di parti, le applicazioni a valori parti e gli insiemi di applicazioni,
 *     \mathcal{P}(S) e T^{S} sono insiemi di oggetti di Sentence (17v), come
 *     gli ordini scritti tra gli elementi, x \le y.
 *     I nomi visibili e i metadati delle variabili crescono con il testo.
 *     Un tentativo di lettura salva solo gli slot validi, in uno snapshot
 *     che resta valido anche se quei vettori vengono riallocati.
 *   - gli enunciati sulle matrici scritte per esteso, con i loro prodotti,
 *     determinanti, ranghi e inverse: MatrixNode (capitolo 31), le cui
 *     foglie sono espressioni. Lì stanno anche gli enunciati sull'insieme
 *     delle soluzioni di un sistema lineare (31s): LinearStatement;
 *   - gli enunciati sulle permutazioni di {1, ..., n}, scritte in cicli o
 *     su due righe, con \mathrm{Sym}(n), \mathrm{Alt}(n), i sottogruppi
 *     generati e gli insiemi dati da una condizione: PermNode (capitolo 45).
 *     Qui il lettore fissa la convenzione del prodotto, fg con f che agisce
 *     per prima.
 *
 * Svolgere una definizione è l'unico punto, oltre alle convenzioni di
 * lettura, in cui questo file può cambiare il senso di un enunciato. Lo
 * svolgimento delle relazioni tra numeri (17j), anche tra coppie di numeri
 * (17t), riscrive il testo, e si ricontrolla rifacendolo sull'albero; quelli
 * di 17q e 17r si fanno
 * sull'albero, dove una variabile è un posto e non una lettera, e il motore
 * li ricontrolla calcolando su modelli finiti l'enunciato com'è scritto e
 * quello svolto (28h e parts_check() in main.c). Anche il valore assoluto
 * nella regola di un'applicazione si legge come una definizione per casi
 * (17s), e il motore ricontrolla sui numeri che i casi diano gli stessi
 * valori della regola com'è scritta.
 *
 * Il capitolo 21 legge il documento: trova gli \item e la formula di
 * ognuno, che è tutto l'enunciato: il programma non legge la prosa, e dopo
 * la formula non ci deve essere altro testo. I commenti LaTeX intorno alla
 * formula non sono elementi dell'elenco; la formula mantiene invece la sua
 * grammatica matematica. Una ricorrenza scritta in formula il capitolo 21 la
 * riscrive nella forma che legge il capitolo 26 di main.c.
 *
 * Il capitolo 37 legge un'altra notazione, quella con gli indici del calcolo
 * tensoriale (\delta_{ij}, \varepsilon_{ijk}, a_{i}), in un albero suo,
 * IndexNode: stabilisce quali indici sono liberi e quali sommati
 * (convenzione di Einstein), e in quante dimensioni. Il capitolo 39 legge le
 * ipotesi che dichiarano una metrica, e svolge gli indici alzati e abbassati
 * in contrazioni con la metrica: è uno svolgimento come quelli del capitolo
 * 17, e il motore lo ricontrolla calcolando l'identità scritta e quella
 * svolta in ogni punto (38d in main.c). Legge anche le ipotesi che danno un
 * tensore per componenti, con una tabella o un elenco, e quella che dice da
 * quale numero cominciano i valori degli indici.
 *
 * COME STA NEL PROGRAMMA
 *
 * Non è un programma a sé: è un volume dello stesso libro di main.c, che lo
 * include dopo il suo capitolo 7. Usa ciò che main.c ha già presentato: i
 * limiti (capitolo 1), gli errori e la memoria di lavoro (capitolo 2), e i
 * tipi dei numeri esatti e delle frazioni di polinomi (capitoli 3-7), che
 * compaiono nei nodi degli alberi come annotazioni lasciate dal motore. Del
 * motore, che viene dopo, usa solo eval(), dichiarata nel capitolo 17. I
 * capitoli conservano il numero che avevano quando stavano in main.c, perché
 * i commenti, i test e il README citano le regole per numero (17d, 17h): la
 * numerazione è una sola per main.c, parser.c e output.c.
 *
 * INDICE DEI CAPITOLI
 *
 *    8. Albero sintattico
 *    9. Parsing: dal LaTeX all'albero
 *   14. Insiemi: notazione e albero
 *   17. Quantificatori: notazione e albero
 *   31. Matrici: notazione e albero
 *   21. Lettura degli enunciati, delle ricorrenze e delle etichette da un file .tex
 *   34. Funzioni di più variabili: notazione e albero
 *   37. Indici: notazione e albero
 *   39. Indici: metrica e componenti dichiarate
 *   43. Modelli di campionamento, attese condizionate, rischio e confidenza
 *   45. Permutazioni: notazione e albero
 */

/* =============================================================================
 * 8. ALBERO SINTATTICO
 * ============================================================================
 *
 * La forma in cui un enunciato passa dal parsing alla valutazione. L'albero
 * registra solo com'è scritta la formula: che `F_{k}` sia un numero di
 * Fibonacci o che `!` sia un prodotto lo stabilisce la valutazione,
 * consultando il vocabolario.
 */

/* Tipi di nodo. Tra parentesi i figli usati.
 *
 * Warning: se aggiungi un tipo, aggiungi il ramo che lo costruisce nel parser
 * (capitolo 9) e il suo case in eval() (capitolo 11); se può comparire in un
 * enunciato con quantificatori, anche in term_check() (capitolo 17). */
typedef enum {
    N_NUM,    /* intero letterale: value */
    N_VAR,    /* variabile: name */
    N_SEQ,    /* lettera con pedice, come F_{k}: name, a = pedice */
    N_NEG,    /* -a */
    N_ADD,    /* a + b */
    N_SUB,    /* a - b */
    N_MUL,    /* a * b */
    N_DIV,    /* a / b */
    N_POW,    /* a ^ b */
    N_BIGOP,  /* somma o prodotto: name = indice, a = estremo inferiore,
                 b = estremo superiore, c = corpo, op = 1 se è un prodotto */
    N_CALL,   /* funzione: op = quale (Function), a = argomento, b = secondo
                 argomento se c'è */
    N_APPLY,  /* applicazione dichiarata dall'enunciato, come f(x): name = la
                 lettera f, a = argomento */
    N_DERIV   /* segno di derivata di Leibniz dentro un'espressione (9d):
                 name = la variabile x, value = l'ordine (un numero da 1 in
                 su), a = la funzione da derivare; per una derivata n-esima
                 value = 0 e b = la lettera n dell'ordine, un nodo N_VAR. Lo
                 crea solo il lettore, e il motore lo sostituisce con la
                 derivata prima di ogni conto (27j), tranne la n-esima, che
                 rifiuta: eval() e le altre letture dell'albero non lo
                 trattano */
} NodeKind;

/* Le funzioni che il parser riconosce. Il secondo argomento, quando esiste, è
 * indicato tra parentesi.
 *
 * Warning: se aggiungi una funzione, aggiungi il suo nome in function_names[]
 * (capitolo 9), se è un comando LaTeX che si scrive come \sin, e il suo case
 * in eval_call(). call_name[] di put_node() e function_rule[] di output.c
 * sono indicizzati da Function e si fermano a FN_ARCCOT: una funzione che
 * passa da lì (come FN_GCD, FN_LCM, FN_DIV, FN_MOD e FN_XOR, che put_node()
 * scrive prima e derive() rifiuta) non deve raggiungerli, oppure va aggiunta
 * anche a loro. */
typedef enum {
    FN_FACT,    /* a! */
    FN_BINOM,   /* coefficiente binomiale "a su b" */
    FN_SIN, FN_COS, FN_TAN, FN_COT,
    FN_ARCTAN,
    FN_LN,
    FN_LOG,     /* logaritmo di a in base b */
    FN_ROOT,    /* radice di a di indice b */
    FN_ABS,     /* valore assoluto */
    FN_ARCSIN, FN_ARCCOS,  /* le inverse di seno e coseno, a valori in
                              [-pi/2, pi/2] e in [0, pi] */
    FN_DOUBLE_FACT, /* prodotto degli interi della stessa parità fino ad a */
    FN_ARCCOT,  /* l'inversa della cotangente, a valori in (0, pi) */
    FN_GCD,     /* massimo comun divisore degli interi a e (b), mai negativo */
    FN_LCM,     /* minimo comune multiplo degli interi a e (b), mai negativo */
    FN_DIV,     /* quoziente della divisione euclidea dell'intero a per l'intero (b), 9l */
    FN_MOD,     /* resto della divisione euclidea di a per (b), mai negativo, 9l */
    FN_XOR      /* o esclusivo bit per bit degli interi a e (b), in complemento a due, 9l */
} Function;

/* Un nodo dell'albero: una sotto-espressione dell'enunciato. I figli non usati
 * dal tipo sono NULL. I nodi vivono nell'arena. */
struct Node {
    NodeKind kind;
    long long value;  /* N_NUM */
    int name;         /* N_VAR, N_SEQ, N_BIGOP: una lettera, o VAR_PI */
    int op;           /* N_BIGOP, N_CALL */
    Node *a, *b, *c;
};

/* Ritorna 1 se i due alberi sono scritti allo stesso modo, nodo per nodo. */
static int node_equal(const Node *a, const Node *b) {
    if (a == b) return 1;
    if (!a || !b) return 0;
    return a->kind == b->kind && a->value == b->value && a->name == b->name && a->op == b->op &&
           node_equal(a->a, b->a) && node_equal(a->b, b->b) && node_equal(a->c, b->c);
}

/* Ritorna 1 se le somme (o i prodotti) a e b aggiungono gli stessi termini
 * partendo dallo stesso punto: stessa operazione, stesso indice, stesso
 * estremo inferiore, stesso corpo. L'estremo superiore non si guarda: due
 * somme che differiscono solo lì sono la stessa successione di somme parziali
 * presa in due punti, ed è ciò che un atomo BIGOP rappresenta.
 *
 * È lecito identificarle perché un atomo nasce solo per somme il cui corpo e
 * il cui estremo inferiore non dipendono da variabili legate (lo controlla
 * eval_bigop()): due scritture uguali hanno allora lo stesso valore. */
static int bigop_same(const Node *a, const Node *b) {
    return a == b || (a->op == b->op && a->name == b->name && node_equal(a->a, b->a) && node_equal(a->c, b->c));
}

/* Un insieme di numeri razionali tra quelli che un enunciato può nominare:
 * \mathbb{N}, \mathbb{N}_{0}, \mathbb{Z}, \mathbb{Q}, \mathbb{Q}^{+}, privati
 * eventualmente di qualche punto con \setminus. È l'insieme su cui varia la
 * variabile di un quantificatore, oppure il dominio o il codominio di
 * un'applicazione. Le operazioni sono nel capitolo 17.
 *
 * Invariante: i punti tolti sono distinti e appartengono tutti all'insieme di
 * partenza, così due insiemi uguali hanno gli stessi punti in `hole`. */
typedef struct {
    int integers;             /* 1: solo numeri interi; 0: tutti i razionali */
    int reals;                /* 1: tutti i numeri reali, non solo i razionali */
    int complex;              /* 1: i numeri complessi, che il lettore legge come coppie di
                                 reali (17s): resta 1 solo finché pairs_second() non li divide */
    int bounded;              /* 1: c'è un estremo inferiore, `low` */
    long long low;            /* l'estremo inferiore, se bounded */
    int strict;               /* 1: low è escluso (x > low); 0: è compreso */
    int holes;                /* punti tolti, validi in `hole` */
    Frac hole[MAX_HOLES];
    const char *start, *end;  /* com'è scritto nell'enunciato: [start, end) */
} NumberSet;

/* Un caso di un'applicazione definita per casi (17s): "se vale when, allora
 * f(x) = value". when è una condizione sulla sola variabile x della regola
 * (e sui parametri dell'enunciato), fatta di confronti, divisibilità e
 * appartenenze legati da connettivi; value è un'espressione razionale. Gli
 * alberi stanno nell'arena. Il tipo delle condizioni, Formula, è definito
 * nel capitolo 17: qui basta il nome della struttura. */
typedef struct {
    const struct Formula *when;  /* la condizione del caso */
    Node *value;                 /* il valore di f(x) quando la condizione vale */
} MapCase;

/* Un'applicazione dichiarata dall'enunciato con "f \colon A \to B". La regola
 * che la definisce, "f(x) = espressione", arriva dopo, da un'altra ipotesi:
 * finché manca, body è NULL, cases è 0 e parameter non ha significato.
 *
 * Una regola può essere data per casi (17s): allora i casi stanno in
 * piece[], e il valore di f(x) è quello del caso la cui condizione vale.
 * body resta NULL, salvo quando i casi vengono da una regola sola con dei
 * valori assoluti: allora body è quella regola com'è scritta, e serve solo a
 * ricontrollare sui numeri che i casi dicano lo stesso.
 *
 * Un'operazione binaria, dichiarata con "\ast \colon A \times B \to C", è
 * un'applicazione con due argomenti: la sua regola è "x \ast y = espressione"
 * (vedi 9g). second e parameter2 servono solo a lei. */
typedef struct {
    int name;                    /* la lettera f, oppure il nome interno di un
                                    simbolo di operazione (operation_name()) */
    NumberSet domain, codomain;  /* A e B; per un'operazione A e C */
    int parameter;               /* la variabile x della regola */
    Node *body;                  /* il valore di f(x), nell'arena; NULL se manca */
    int binary;                  /* 1 se è un'operazione binaria */
    NumberSet second;            /* operazione: B, l'insieme del secondo argomento */
    int parameter2;              /* operazione: la variabile y della regola */
    int cases;                   /* definizione per casi: casi validi in piece[]; 0 se non lo è */
    MapCase piece[MAX_MAP_CASES];
    int partner;                 /* valori in coppie (17s): il nome dell'applicazione che dà la
                                    seconda componente; questa dà la prima. 0 se i valori sono numeri */
    int component;               /* 2 se è la seconda componente di un'applicazione a valori in
                                    coppie, nascosta dentro di lei; altrimenti 0 */
    int iterates;                /* le iterate (17s): il bit 1 se le ipotesi dicono f^{c} = f, il
                                    bit 2 se dicono f^{n+1} = f \circ f^{n} per n da step_from in su */
    long long iterate_from;      /* c, il primo indice delle iterate */
    long long step_from;         /* il primo n per cui vale f^{n+1} = f \circ f^{n} */
} Map;

/* I simboli con cui un enunciato può indicare un'operazione binaria che
 * dichiara. Sono comandi LaTeX che per il resto della grammatica non vogliono
 * dire nulla: \cdot e \times, che sono il prodotto, non ci sono. Il nome
 * interno del simbolo di posto i è OPERATION_NAMES + i. */
static const char *const operation_symbols[] = {"ast", "star", "circ", "bullet", "diamond", "perp", "oplus", "otimes", "odot"};

/* Le applicazioni dichiarate dall'enunciato in corso. Chi le dichiara deve
 * svuotare la tabella quando ha finito: finché una lettera è qui, il parser
 * delle espressioni la legge come applicazione e non come variabile. */
static Map maps[MAX_MAPS];
static int map_count;

/* Ritorna l'applicazione di nome name, o NULL se non è stata dichiarata. */
static Map *map_find(int name) {
    for (int i = 0; i < map_count; i++)
        if (maps[i].name == name) return &maps[i];
    return NULL;
}

/* Come sono messi in relazione i due membri di un enunciato. */
typedef enum { REL_EQ, REL_GE, REL_LE, REL_GT, REL_LT } Relation;

/* Un enunciato: membro sinistro, relazione, membro destro. */
typedef struct {
    Node *lhs, *rhs;
    Relation relation;
} Statement;

/* Un enunciato su una successione che l'enunciato stesso definisce per
 * ricorrenza: "se a_0 = 0 e a_{n+1} = \sqrt{6 + a_n}, allora a_n < 3". Le
 * ipotesi sono uguaglianze, i valori iniziali e la ricorrenza, più
 * eventualmente "n \ge q", che dice da quale n la ricorrenza vale; le tesi
 * sono confronti. Che le ipotesi definiscano davvero una successione lo
 * controlla il motore (capitolo 26): qui c'è solo com'è scritto. */
typedef struct {
    int givens;                    /* ipotesi valide in given[] */
    Statement given[MAX_GIVEN];    /* le uguaglianze, nell'ordine in cui sono scritte */
    int has_since;                 /* 1 se tra le ipotesi c'è "n \ge q" */
    int since_name;                /* la lettera n di quell'ipotesi */
    long long since;               /* il numero q */
    int claims;                    /* tesi valide in claim[] */
    Statement claim[MAX_CLAIMS];
} SequenceStatement;

/* Un enunciato sulla derivata di una funzione: "la derivata di ordine n di
 * function, rispetto a variable, è formula". L'ordine è una lettera, quella
 * su cui si fa induzione, oppure è un numero. Nella derivata diagonale
 * del capitolo 27o anche function contiene l'indice. Senza formula è una richiesta: "calcola la
 * derivata di function" (27k). Gli alberi stanno nell'arena. */
typedef struct {
    int variable;     /* la lettera x rispetto a cui si deriva */
    int order;        /* la lettera n dell'ordine di derivazione, o 0 se è un numero */
    long long times;  /* l'ordine, quando è un numero: almeno 1 */
    Node *function;   /* la funzione da derivare */
    Node *formula;    /* ciò che l'enunciato dice della derivata; NULL in una richiesta */
} DerivativeStatement;

/* Che cosa un enunciato su un limite dice del limite (vedi LimitStatement):
 *   LIMIT_ASKED     niente, è una richiesta: "\lim_{x \to a} f";
 *   LIMIT_VALUE     che vale il numero `value`;
 *   LIMIT_PLUS      che vale +\infty;   LIMIT_MINUS  che vale -\infty;
 *   LIMIT_UNSIGNED  che vale \infty senza segno: |f| tende a +\infty;
 *   LIMIT_NONE      che non esiste: "\nexists \lim_{x \to a} f". */
typedef enum { LIMIT_ASKED, LIMIT_VALUE, LIMIT_PLUS, LIMIT_MINUS, LIMIT_UNSIGNED, LIMIT_NONE } LimitClaim;

/* Un enunciato su un limite: "il limite di function per variable che tende
 * al punto è ...". Il punto è un'espressione senza la variabile, oppure
 * +\infty o -\infty; il limite può essere da un lato solo. Con due
 * variabili, \lim_{(x, y) \to (a, b)} f, il punto è (point, second_point),
 * finito e senza lato. Gli alberi stanno nell'arena; che il punto non
 * contenga le variabili lo controlla il motore (capitolo 29). */
typedef struct {
    int variable;         /* la lettera x che tende al punto */
    int second;           /* con due variabili la lettera y; altrimenti 0 */
    Node *second_point;   /* con due variabili la coordinata b del punto; altrimenti NULL */
    int sequence;         /* 1 se la lettera è n: un indice naturale, e il punto è +\infty */
    int infinity;         /* 0 per un punto finito, +1 per +\infty, -1 per -\infty */
    Node *point;          /* il punto finito, o NULL */
    int side;             /* +1 da destra (a^{+}), -1 da sinistra (a^{-}), 0 da tutte e due */
    Node *function;       /* la funzione di cui si fa il limite; NULL con integral */
    LimitClaim claim;     /* che cosa l'enunciato ne dice */
    Node *value;          /* il valore, per LIMIT_VALUE; altrimenti NULL */
    const char *from, *to;  /* il testo "\lim_{...} f" nell'enunciato: [from, to) */
    const char *integral; /* 9i-1: se dopo \lim_{n \to +\infty} viene \int, il
                             testo da \int alla fine, che legge
                             parse_integral_limit() (9j-1); altrimenti NULL */
} LimitStatement;

/* Al più quanti casi ha la risposta di un integrale con un parametro (9j). */
#define MAX_INTEGRAL_CASES 8

/* Un caso della risposta per casi di un integrale con dei parametri reali
 * (9j, 30j-1): "quando le lettere di zero valgono 0 e quelle di nonzero no,
 * l'integrale è answer". Le condizioni si scrivono solo così, L = 0 e
 * L \neq 0, perché sono i casi che nascono quando una primitiva divide per
 * un parametro. Le stringhe hanno ogni lettera al più una volta, e nessuna
 * lettera sta in tutte e due. */
typedef struct {
    Node *answer;       /* il valore, o la primitiva senza la costante; nell'arena */
    char zero[8];       /* le lettere che il caso vuole uguali a zero */
    char nonzero[8];    /* le lettere che il caso vuole diverse da zero */
} IntegralCase;

/* Un enunciato su un integrale (9j): "l'integrale di integrand in
 * d variable è answer". Senza estremi è un integrale indefinito, e answer è
 * una primitiva F, scritta con la sua costante (F + c) che il lettore toglie;
 * con gli estremi è un integrale definito, e answer è un numero. Senza il
 * segno di uguale è una richiesta: answer è NULL, e la risposta la cerca il
 * motore (capitolo 30). Un estremo può essere +\infty o -\infty, e allora il
 * suo albero è NULL; un integrale definito può dire anche di valere
 * +\infty o -\infty, o di convergere (\in \mathbb{R}) o no (\notin
 * \mathbb{R}). Con dei parametri la risposta può essere per casi
 * (IntegralCase). Gli alberi stanno nell'arena. */
typedef struct {
    int variable;         /* la lettera x del differenziale dx */
    Node *integrand;      /* la funzione integranda, senza il dx */
    int definite;         /* 1 se ci sono gli estremi */
    Node *lower, *upper;  /* gli estremi finiti; NULL se l'integrale è indefinito, o l'estremo infinito */
    int lower_infinite, upper_infinite;  /* +1 per +\infty, -1 per -\infty, 0 per un estremo finito */
    Node *answer;         /* F senza la costante, oppure il valore; NULL per una richiesta */
    int answer_infinite;  /* +1 se l'enunciato dice "= +\infty", -1 se "= -\infty", altrimenti 0 */
    int membership;       /* +1 per "\in \mathbb{R}" (converge), -1 per "\notin \mathbb{R}", altrimenti 0 */
    int constant;         /* la lettera della costante di F, se c'è; altrimenti 0 */
    int cases;            /* con la risposta per casi, quanti sono in piece[] (e answer è NULL); altrimenti 0 */
    IntegralCase piece[MAX_INTEGRAL_CASES];
} IntegralStatement;

/* =============================================================================
 * 9. PARSING: DAL LATEX ALL'ALBERO
 * ============================================================================
 *
 * Il sottoinsieme di LaTeX accettato, dalla precedenza più bassa alla più alta:
 *
 *     statement := expr ('=' | \ge | \le | '<' | '>') expr
 *     expr      := sum [ operazione sum ] | sum { \operatorname '{' xor '}' sum }
 *     sum       := ['-' | '+'] term { ('+' | '-') term }
 *     term      := factor { [\cdot | '/' | \operatorname '{' div '}' | \bmod] factor }
 *     factor    := primary { '!' | '^' group }
 *     primary   := numero | lettera ['_' group] | \pi
 *                | applicazione '(' expr ')'
 *                | '(' expr ')' | \left| expr \right| | '|' expr '|'
 *                | leibniz term
 *                | \frac group group | \binom group group
 *                | \sqrt ['[' expr ']'] group
 *                | (\sum | \prod) '_' '{' lettera '=' expr '}' '^' group term
 *                | funzione ['^' group] argomento
 *                | (\gcd | \operatorname '{' lcm '}') '(' expr ',' expr ')' 
 *     leibniz   := \frac '{' 'd' ['^' group] '}' '{' 'd' lettera ['^' group] '}'
 *     group     := '{' expr '}' | un solo token
 *     argomento := '(' expr ')' | factor
 *
 * Una seconda forma di enunciato, per le successioni definite per
 * ricorrenza, mette delle ipotesi davanti alla tesi (vedi
 * parse_sequence_statement()):
 *
 *     sequence  := given { ',' given } \implies statement { \land statement }
 *     given     := expr '=' expr | lettera \ge numero
 *
 * Una terza, per le derivate (vedi parse_derivative_statement()):
 *
 *     derivative := leibniz term [ '=' expr ]
 *
 * Senza '=' è una richiesta: calcolare la derivata.
 *
 * Una quarta, per i limiti (vedi parse_limit_statement(), 9i):
 *
 *     limit  := [\nexists] \lim '_' '{' lettera (\to | \rightarrow) punto '}' expr ['=' valore]
 *             | \lim '_' '{' n (\to | \rightarrow) ['+'] \infty '}' integral
 *     punto  := ['+' | '-'] \infty | expr [ '^' ('+' | '-' | '{+}' | '{-}') ]
 *     valore := ['+' | '-'] \infty | expr
 *
 * Nella seconda riga integral è un integrale definito della quinta forma,
 * con n dentro, e il suo valore è il valore del limite (9j-1).
 *
 * Una quinta, per gli integrali (vedi parse_integral_statement(), 9j):
 *
 *     integral  := \int [ '_' estremo '^' estremo ] expr [ '=' risposta | (\in | \notin) \mathbb{R} ]
 *     estremo   := group | \infty | '{' ['+' | '-'] \infty '}'
 *     risposta  := ['+' | '-'] \infty | expr | casi
 *     casi      := \begin{cases} expr '&' cond { '\\' expr '&' cond } ['\\'] \end{cases}
 *     cond      := lettera ('=' | \neq) 0 { \land lettera ('=' | \neq) 0 }
 *
 * dove nella prima expr compare una volta sola il differenziale dx; un
 * infinito come risposta, \in e \notin solo con gli estremi. Nei casi di
 * un integrale indefinito ogni expr è una primitiva con la sua costante,
 * F + c, la stessa lettera in tutti.
 *
 * Le convenzioni che la grammatica fissa, e che in LaTeX sono implicite:
 *
 *   - Due fattori accostati si moltiplicano: `2k`, `n(n+1)`, `k k!`. Non
 *     due numeri, `1 2`, né un numero e una frazione di numeri,
 *     `3\frac{1}{2}`, che si leggono come 12 e come un numero misto (9k).
 *   - Una somma si estende a tutto il term che la segue: in `\sum f g + h`
 *     il sommando è f g, e h resta fuori.
 *   - L'argomento di una funzione senza parentesi è un solo fattore:
 *     `\sin x y` vale (sin x) y. Fa eccezione un numero seguito da
 *     lettere, che i libri scrivono sempre per intendere il prodotto:
 *     `\sin 2x` vale sin(2x), `\cos^{2} 3x` vale cos(3x)^2.
 *   - Il segno di derivata `\frac{d}{dx}` non è mai una frazione di lettere:
 *     è la derivata del term che lo segue, come il corpo di una somma, in
 *     testa a un enunciato su una derivata o dentro un'espressione (9d).
 *     Dentro un'espressione l'ordine è un numero: `\frac{d^{2}}{dx^{2}}`.
 *   - Un valore assoluto si scrive anche con le sole sbarre, `|x|`. Dentro
 *     una sbarra aperta, la sbarra successiva la chiude: non può aprire un
 *     fattore accostato. Così `x|x|` è x per |x|, e `||x| - 1|` si legge
 *     come si deve; `|a|b|c|`, che si potrebbe leggere in due modi, è un
 *     errore di sintassi.
 *   - `\sin^{2}(x)` è il quadrato di sin(x).
 *   - Senza graffe un esponente o un pedice è un solo token: `x^12` vale
 *     x^1 seguito da 2, come in TeX.
 *   - Un'operazione dichiarata dall'enunciato, come `a \ast b`, non ha una
 *     precedenza: `a + b \ast c` si può leggere in due modi, e i libri non
 *     sono d'accordo su quale. Qui non si sceglie: i due operandi devono
 *     essere fattori soli (una lettera, un numero, una parentesi, f(x)), e
 *     il risultato si combina con altro solo tra parentesi, anche con la
 *     stessa operazione: `(a \ast b) \ast c`. Ogni altra scrittura è un errore
 *     di sintassi (9g).
 *   - `\exp`, `\sinh`, `\cosh`, `\arcsin` e `\arccos` si leggono come le
 *     funzioni che già ci sono, con la loro definizione, e la lettera e è
 *     il numero di Nepero (9h).
 *   - In un limite la funzione è tutta l'espressione che segue \lim, fino
 *     al segno = o alla fine: `\lim_{x \to 0} f + g` è il limite di f + g.
 *     \infty senza segno si accetta come punto solo per la lettera n, che è
 *     l'indice di una successione e tende a +\infty (9i).
 *
 * La tecnica è la discesa ricorsiva: una funzione per regola, e ogni funzione
 * chiama quella della regola di precedenza superiore.
 *
 * Errori: al primo problema syntax() annota il motivo e porta il cursore a
 * fine testo, così tutte le funzioni in corso vedono "fine" e ritornano senza
 * bisogno di propagare un codice.
 */

/* Tipi di token. \left( e ( producono entrambi T_OPEN: per il valore assoluto
 * invece \left| e \right| restano distinti, perché una sbarra da sola non
 * dice se apre o chiude. Un intero che non entra in un long long è
 * T_BIGNUM, e lo accetta solo un'espressione (9a): dove la notazione vuole
 * un intero piccolo (un indice, un esponente di un insieme, un conteggio)
 * resta un errore di sintassi. */
typedef enum { T_END, T_NUM, T_BIGNUM, T_LETTER, T_COMMAND, T_OPEN, T_CLOSE, T_ABS_OPEN, T_ABS_CLOSE, T_CHAR } TokenKind;

/* Il token corrente: l'unità che il parser guarda per decidere. */
typedef struct {
    TokenKind kind;
    long long value;    /* T_NUM */
    int digits;         /* T_NUM, T_BIGNUM: numero di cifre, che per T_BIGNUM cominciano in start */
    int ch;             /* T_LETTER, T_CHAR: il carattere */
    char name[24];      /* T_COMMAND: il nome senza barra */
    const char *start;  /* dove inizia nel testo */
} Token;

/* Stato del parser, valido durante una chiamata a parse_statement() o
 * parse_expression(). */
static const char *cursor;        /* prossimo carattere da leggere */
static Token token;               /* token corrente */
static const char *consumed;      /* dove finisce l'ultimo token già superato */
static const char *syntax_error;  /* primo errore, o NULL */
static const char *syntax_where;  /* dove cominciava il token del primo errore: tra
                                     due tentativi di lettura falliti, quello andato
                                     più avanti ha l'errore più preciso (17p) */

/* Annota message come errore di sintassi (se è il primo) e ferma il parsing. */
static void syntax(const char *message) {
    if (!syntax_error) { syntax_error = message; syntax_where = token.start; }
    cursor = "";
    token.kind = T_END;
}

/* Conta un livello d'albero che la lettura non ha pagato con la pila: un
 * anello di una catena a pettine, o un quantificatore di un elenco di
 * lettere (capitolo 2, la pila di lavoro). Se il budget è finito lo annota
 * come errore subito, e non al token successivo: l'ultimo nodo di un
 * enunciato non è seguito da nessun token. */
static void chain_link(void) {
    stack_chain_levels++;
    if (!stack_room()) syntax(STACK_EXHAUSTED);
}

/* 9j, il lettore di token. Mentre si legge un integrale (vedi
 * parse_integral_statement()) vale una convenzione che altrove non vale,
 * e questo interruttore la accende: dentro la funzione integranda la
 * lettera d seguita da un'altra lettera è il differenziale, dx, un token
 * solo. Fuori da un integrale resta spento, e il lettore è quello di
 * sempre. */
static int differential_open;

/* Valore di Token.ch per il differenziale dx; token.value è la lettera x.
 * "\d" non è un comando che il lettore accetti, quindi ESCAPED + 'd' non si
 * confonde con le graffe e l'a capo. */
#define DIFFERENTIAL (ESCAPED + 'd')

/* Se differential_open è acceso e il cursore è sulla lettera d seguita, dopo
 * eventuali spazi, da un'altra lettera, consuma le due e fa del token
 * corrente il differenziale; ritorna 1. Altrimenti non tocca nulla e
 * ritorna 0. */
static int lex_differential(void) {
    const char *after = cursor + 1;
    while (isspace((unsigned char)*after)) after++;
    if (!differential_open || *cursor != 'd' || !isalpha((unsigned char)*after)) return 0;
    token.kind = T_CHAR;
    token.ch = DIFFERENTIAL;
    token.value = *after;
    cursor = after + 1;
    return 1;
}

/* Legge il prossimo token in `token`. I comandi di sola presentazione
 * (spazi come \, e \!, \displaystyle) vengono saltati. */
static void next_token(void) {
    static const char *const ignored[] = {"displaystyle", "textstyle", "quad", "qquad", "limits"};

    /* Ogni discesa ricorsiva passa di qui a ogni livello: è il solo punto
     * in cui serve chiedere se c'è ancora pila (capitolo 2). Finita quella,
     * il testo finisce qui per ogni lettore, e l'errore lo dice. */
    if (!stack_room()) { syntax(STACK_EXHAUSTED); return; }

    /* Il token che si sta lasciando finisce dove il cursore è adesso: chi ha
     * appena letto un pezzo di enunciato sa così dove quel pezzo termina, e
     * può citarlo nella dimostrazione scritta (capitolo 17). */
    consumed = cursor;
    for (;;) {
        while (isspace((unsigned char)*cursor)) cursor++;
        token.start = cursor;
        unsigned char c = (unsigned char)*cursor;

        /* Fine del testo. */
        if (c == 0) { token.kind = T_END; return; }

        /* Numero intero. Oltre i long long è T_BIGNUM, fino alle cifre che i
         * numeri grandi del capitolo 3 possono tenere. */
        if (isdigit(c)) {
            token.kind = T_NUM;
            token.value = 0;
            token.digits = 0;
            while (isdigit((unsigned char)*cursor)) {
                if (token.kind == T_NUM && token.value > (LLONG_MAX - 9) / 10) token.kind = T_BIGNUM;
                if (token.kind == T_NUM) token.value = token.value * 10 + (*cursor - '0');
                cursor++;
                token.digits++;
            }
            if (token.kind == T_BIGNUM && token.digits > BIG_WORDS * 9) { syntax("number too large"); return; }
            return;
        }

        /* Lettera: ogni lettera è un simbolo a sé, tranne il differenziale
         * di un integrale (9j). */
        if (isalpha(c) && lex_differential()) return;
        if (isalpha(c)) { token.kind = T_LETTER; token.ch = *cursor++; return; }

        /* Comando: barra seguita da lettere, oppure spazio come \, */
        if (c == '\\') {
            cursor++;
            if (!isalpha((unsigned char)*cursor)) {
                if (*cursor && strchr(",;!: ", *cursor)) { cursor++; continue; }
                if (*cursor == '{' || *cursor == '}' || *cursor == '\\') {
                    token.kind = T_CHAR;
                    token.ch = ESCAPED + *cursor++;
                    return;
                }
                syntax("LaTeX command not recognized");
                return;
            }
            size_t length = 0;
            while (isalpha((unsigned char)*cursor)) {
                if (length + 1 < sizeof token.name) token.name[length++] = *cursor;
                cursor++;
            }
            token.name[length] = 0;

            /* \left e \right qualificano il delimitatore che segue. */
            int left = strcmp(token.name, "left") == 0, right = strcmp(token.name, "right") == 0;
            if (left || right) {
                while (isspace((unsigned char)*cursor)) cursor++;
                char d = *cursor;
                if (d == '|') token.kind = left ? T_ABS_OPEN : T_ABS_CLOSE;
                else if (left && (d == '(' || d == '[')) token.kind = T_OPEN;
                else if (right && (d == ')' || d == ']')) token.kind = T_CLOSE;
                else { syntax("delimiter not recognized after \\left or \\right"); return; }
                cursor++;
                return;
            }

            /* Comandi di sola presentazione: non producono token. */
            int skip = 0;
            for (size_t i = 0; i < sizeof ignored / sizeof *ignored; i++)
                if (strcmp(token.name, ignored[i]) == 0) skip = 1;
            if (skip) continue;

            token.kind = T_COMMAND;
            return;
        }

        /* Parentesi tonde e ogni altro carattere singolo. */
        cursor++;
        if (c == '(') token.kind = T_OPEN;
        else if (c == ')') token.kind = T_CLOSE;
        else { token.kind = T_CHAR; token.ch = c; }
        return;
    }
}

/* Ritorna 1 se il token corrente è il carattere c. */
static int is_char(int c) { return token.kind == T_CHAR && token.ch == c; }

/* Ritorna 1 se il token corrente è il comando \name. */
static int is_command(const char *name) { return token.kind == T_COMMAND && strcmp(token.name, name) == 0; }

/* Consuma il carattere c, o segnala che manca. */
static void expect_char(int c, const char *message) {
    if (is_char(c)) next_token(); else syntax(message);
}

/* Lo stato del lettore di token. Rimetterlo com'era fa riprendere la lettura
 * da un punto precedente: serve dove un solo token non basta a decidere quale
 * regola della grammatica applicare (17c e 17d, e in 17r). I nodi creati nel
 * tentativo abbandonato restano nell'arena, inutilizzati. */
typedef struct {
    const char *cursor;
    Token token;
    const char *syntax_error;
} ParserState;

/* Ritorna lo stato attuale del lettore. */
static ParserState parser_save(void) { return (ParserState){cursor, token, syntax_error}; }

/* Riporta il lettore allo stato state, ottenuto da parser_save(). */
static void parser_restore(ParserState state) {
    cursor = state.cursor;
    token = state.token;
    syntax_error = state.syntax_error;
}

/* Se il token corrente è uno dei simboli di operation_symbols[] ritorna il
 * suo nome interno, quello che l'operazione ha nella tabella `maps`;
 * altrimenti ritorna 0. Che l'operazione sia stata dichiarata lo dice poi
 * map_find(). */
static int operation_name(void) {
    for (size_t i = 0; i < sizeof operation_symbols / sizeof *operation_symbols; i++)
        if (is_command(operation_symbols[i])) return OPERATION_NAMES + (int)i;
    return 0;
}

/* Ritorna un nuovo nodo di tipo kind con figli a e b; gli altri campi sono a
 * zero. Se l'arena è piena ritorna un nodo di riserva, così il parser non deve
 * controllare ogni allocazione: l'errore è già in `failure`. */
static Node *node_new(NodeKind kind, Node *a, Node *b) {
    static Node spare;
    Node *node = arena_alloc(sizeof(Node));
    if (!node) node = &spare;
    memset(node, 0, sizeof *node);
    node->kind = kind;
    node->a = a;
    node->b = b;
    return node;
}

/* Ritorna il nodo dell'intero value. */
static Node *node_num(long long value) {
    Node *node = node_new(N_NUM, NULL, NULL);
    node->value = value;
    return node;
}

/* Ritorna il nodo della funzione fn applicata ad a (e b, se serve). */
static Node *node_call(Function fn, Node *a, Node *b) {
    Node *node = node_new(N_CALL, a, b);
    node->op = fn;
    return node;
}

/* Comandi LaTeX che sono funzioni, e la funzione corrispondente. */
static const struct { const char *name; Function fn; } function_names[] = {
    {"sin", FN_SIN}, {"cos", FN_COS}, {"tan", FN_TAN}, {"cot", FN_COT},
    {"arctan", FN_ARCTAN}, {"ln", FN_LN}, {"log", FN_LOG},
    {"arcsin", FN_ARCSIN}, {"arccos", FN_ARCCOS}, {"arccot", FN_ARCCOT},
};

/* Se il token corrente è il comando di una funzione mette la funzione in *fn
 * e ritorna 1. */
static int is_function(Function *fn) {
    for (size_t i = 0; i < sizeof function_names / sizeof *function_names; i++)
        if (is_command(function_names[i].name)) { *fn = function_names[i].fn; return 1; }
    return 0;
}

/* Prototipi in avanti inevitabili: la grammatica è ricorsiva. */
static Node *parse_expr(void);
static Node *parse_term(void);
static Node *parse_factor(void);
static Node *parse_primary(void);
static int starts_factor(void);

/* group := '{' expr '}' | un solo token */
static Node *parse_group(void) {
    if (is_char('{')) {
        next_token();
        Node *inner = parse_expr();
        expect_char('}', "} is missing");
        return inner;
    }

    /* Senza graffe TeX prende un token solo, e per TeX ogni cifra è un token:
     * `\frac12` è un mezzo. Il nostro lettore ha già raggruppato le cifre,
     * quindi ne teniamo una e riportiamo il cursore subito dopo. */
    if ((token.kind == T_NUM || token.kind == T_BIGNUM) && token.digits > 1) {
        Node *digit = node_num(token.start[0] - '0');
        cursor = token.start + 1;
        next_token();
        return digit;
    }
    return parse_primary();
}

/* (\sum | \prod) '_' '{' lettera '=' expr '}' '^' group term
 *
 * Il token corrente è \sum o \prod. */
static Node *parse_bigop(void) {
    int product = is_command("prod");
    next_token();

    /* Pedice: indice ed estremo inferiore. Il segno '=' qui dentro è parte
     * della notazione, non la relazione dell'enunciato. */
    expect_char('_', "\\sum or \\prod needs a subscript with the index");
    expect_char('{', "the subscript of \\sum or \\prod must be in braces");
    if (token.kind != T_LETTER) { syntax("the index of \\sum or \\prod must be a letter"); return node_num(0); }
    int index = token.ch;
    next_token();
    expect_char('=', "= is missing in the subscript of \\sum or \\prod");
    Node *lower = parse_expr();
    expect_char('}', "} is missing in the subscript of \\sum or \\prod");

    /* Apice: estremo superiore. */
    expect_char('^', "the upper bound of \\sum or \\prod is missing");
    Node *upper = parse_group();

    /* Corpo: tutto il term che segue. */
    Node *node = node_new(N_BIGOP, lower, upper);
    node->c = parse_term();
    node->name = index;
    node->op = product;
    return node;
}

/* funzione ['^' group] argomento, con \log che ammette anche '_' group:
 * la base, che se manca è 10.
 *
 * Il token corrente è il comando della funzione fn. */
static Node *parse_function(Function fn) {
    next_token();

    /* Esponente e base, in qualsiasi ordine. */
    Node *exponent = NULL, *base = NULL;
    for (;;) {
        if (is_char('^') && !exponent) { next_token(); exponent = parse_group(); }
        else if (is_char('_') && fn == FN_LOG && !base) { next_token(); base = parse_group(); }
        else break;
    }

    /* Argomento: tra parentesi, oppure un solo fattore. Se quel fattore è
     * un numero seguito da lettere, l'argomento è tutto il monomio: \sin 2x
     * è sin(2x), come in ogni libro, e non (sin 2) x. Le lettere si
     * prendono finché seguono accostate: \sin 2x \cos x è sin(2x) cos(x),
     * perché \cos è un comando e non una lettera. */
    Node *argument;
    if (token.kind == T_OPEN) {
        next_token();
        argument = parse_expr();
        if (token.kind == T_CLOSE) next_token(); else syntax("the closing parenthesis is missing");
    } else {
        int number = token.kind == T_NUM || token.kind == T_BIGNUM;
        argument = parse_factor();
        while (number && (token.kind == T_LETTER || is_command("pi")) && !syntax_error)
            argument = node_new(N_MUL, argument, parse_factor());
    }

    /* \log senza base è il logaritmo in base 10, come nei libri di scuola;
     * il logaritmo naturale si scrive \ln. */
    if (fn == FN_LOG && !base) base = node_num(10);
    Node *call = node_call(fn, argument, base);
    return exponent ? node_new(N_POW, call, exponent) : call;
}

/* (\gcd | \operatorname '{' lcm '}') '(' expr ',' expr ')'
 *
 * Il token corrente è il comando, e per il minimo comune multiplo il
 * cursore è già dopo {lcm}; fn dice quale dei due. Il massimo comun
 * divisore e il minimo comune multiplo hanno due argomenti, tra parentesi e
 * separati da una virgola, come nei libri: \gcd 84, 30 non si legge, perché
 * non si saprebbe dove finisce il secondo. */
static Node *parse_divisor_call(Function fn) {
    static const char *const shape = "\\gcd and \\operatorname{lcm} take two arguments in parentheses, as \\gcd(a, b)";
    next_token();
    if (token.kind != T_OPEN) { syntax(shape); return node_num(0); }
    next_token();
    Node *first = parse_expr();
    if (!is_char(',')) { syntax(shape); return node_num(0); }
    next_token();
    Node *second = parse_expr();
    if (token.kind == T_CLOSE) next_token(); else syntax(shape);
    return node_call(fn, first, second);
}

/* Se il token corrente è \operatorname e dopo c'è {lcm}, ritorna dove
 * finisce la graffa chiusa; altrimenti NULL. Non sposta nulla: serve anche a
 * starts_factor(), che guarda soltanto. */
static const char *lcm_ahead(void) {
    if (!is_command("operatorname")) return NULL;
    const char *p = cursor;
    while (isspace((unsigned char)*p)) p++;
    return strncmp(p, "{lcm}", 5) == 0 ? p + 5 : NULL;
}

/* 9l. DIVISIONE EUCLIDEA, RESTO E XOR
 *
 * I tre operatori degli interi che i libri di programmi usano (Leino,
 * Program Proofs; Dafny li scrive /, % e ^):
 *
 *     a \operatorname{div} b   il quoziente della divisione euclidea,
 *     a \bmod b                il resto, mai negativo,
 *     a \operatorname{xor} b   l'o esclusivo bit per bit, in complemento a due.
 *
 * I primi due legano come \cdot, da sinistra: a \cdot b \bmod c è
 * (a b) \bmod c, a - b \bmod c è a - (b \bmod c), e un segno davanti vale
 * per tutto il termine, come in -a b: -a \bmod b è -(a \bmod b) (chi vuole
 * l'altro scrive (-a) \bmod b). Lo xor lega meno di ogni altra operazione e
 * si scrive solo tra fattori soli, come un'operazione dichiarata (9g):
 * x \operatorname{xor} y + 1 non si legge, perché non si saprebbe quale dei
 * due intende chi lo scrive; una catena x \operatorname{xor} y
 * \operatorname{xor} z sì, da sinistra, perché lo xor è associativo. \oplus
 * non serve a questo: è il simbolo di un'operazione dichiarata (5.8 di
 * INSTRUCTION.md). Il significato (la divisione per zero compresa) è in
 * frac_euclid() e frac_xor() di core.c. */

/* Se il token corrente è \operatorname e dopo c'è {word}, ritorna dove
 * finisce la graffa chiusa; altrimenti NULL. Non sposta nulla, come
 * lcm_ahead(). */
static const char *operator_word_ahead(const char *word) {
    if (!is_command("operatorname")) return NULL;
    const char *p = cursor;
    while (isspace((unsigned char)*p)) p++;
    size_t length = strlen(word);
    return *p == '{' && strncmp(p + 1, word, length) == 0 && p[1 + length] == '}' ? p + 2 + length : NULL;
}

/* 9h. FUNZIONI DEFINITE CON LE ALTRE
 *
 * Esponenziale, seno e coseno iperbolici non sono nodi propri dell'albero:
 * si leggono con la loro definizione, scritta con le funzioni che il motore
 * già tratta. Così ogni metodo del motore li conosce senza una regola in
 * più. Le definizioni valgono su tutto R:
 *
 *     \exp u = e^{u},     \sinh u = (e^{u} - e^{-u}) / 2,     \cosh u = (e^{u} + e^{-u}) / 2.
 *
 * La lettera e è il numero di Nepero. Arcoseno e arcocoseno invece sono
 * funzioni del lettore (FN_ARCSIN, FN_ARCCOS), perché la loro derivata
 * (capitolo 27) si scrive meglio così; i limiti (capitolo 29) li sviluppano
 * con la loro scrittura per mezzo dell'arcotangente.
 *
 * Warning: se aggiungi un nome qui, aggiungi la sua definizione in
 * parse_defined_function(). */
static const char *const defined_functions[] = {"exp", "sinh", "cosh"};

/* Ritorna la posizione in defined_functions[] del comando corrente, o -1. */
static int defined_function(void) {
    for (size_t i = 0; i < sizeof defined_functions / sizeof *defined_functions; i++)
        if (is_command(defined_functions[i])) return (int)i;
    return -1;
}

/* Legge una funzione di defined_functions[] (il token corrente) e ritorna
 * l'albero della sua definizione. L'esponente e l'argomento si leggono come
 * per ogni altra funzione: per questo la si legge prima come un seno, con
 * parse_function(), e poi se ne sostituisce la chiamata. */
static Node *parse_defined_function(void) {
    int which = defined_function();
    Node *read = parse_function(FN_SIN), *call = read->kind == N_POW ? read->a : read, *u = call->a;
    Node *e = node_new(N_VAR, NULL, NULL), *value;
    e->name = 'e';
    Node *up = node_new(N_POW, e, u), *down = node_new(N_POW, e, node_new(N_NEG, u, NULL));

    /* Le posizioni in defined_functions[]: 0 \exp, 1 \sinh, 2 \cosh. */
    if (which == 0) value = up;
    else value = node_new(N_DIV, node_new(which == 1 ? N_SUB : N_ADD, up, down), node_num(2));
    return read->kind == N_POW ? node_new(N_POW, value, read->b) : value;
}

/* Ritorna 1 se text comincia con il segno di derivata di Leibniz: \frac,
 * \dfrac o \tfrac, sopra {d} oppure {d^...}, sotto {d seguito da una
 * lettera. Prima del segno si saltano gli spazi e i comandi di sola
 * presentazione \displaystyle e \textstyle, come fa next_token().
 *
 * Serve in due posti. In testa a un enunciato dice che vale la pena di
 * leggerlo come enunciato su una derivata (capitolo 27). Dentro
 * un'espressione dice che lì c'è un segno di derivata, e il lettore ne fa
 * un nodo N_DERIV (paragrafo 9d), mai una frazione: letto come frazione
 * delle lettere d e x, \frac{d}{dx} x^{2} = x sarebbe un'uguaglianza vera,
 * (1/x) x^2 = x, e il programma "dimostrerebbe" che la derivata di x^2 è x.
 * È successo, con un \displaystyle davanti che questa funzione non saltava:
 * vedi il blocco false_nth_derivatives di tests/all.tex. */
static int starts_with_derivative(const char *text) {
    static const char *const fraction[] = {"\\frac", "\\dfrac", "\\tfrac"};
    static const char *const style[] = {"\\displaystyle", "\\textstyle"};
    for (int skipped = 1; skipped;) {
        skipped = 0;
        while (isspace((unsigned char)*text)) text++;
        for (size_t i = 0; i < sizeof style / sizeof *style; i++) {
            size_t length = strlen(style[i]);
            if (strncmp(text, style[i], length) == 0 && !isalpha((unsigned char)text[length])) { text += length; skipped = 1; }
        }
    }
    for (size_t i = 0; i < sizeof fraction / sizeof *fraction; i++) {
        size_t length = strlen(fraction[i]);
        if (strncmp(text, fraction[i], length) != 0 || text[length] != '{' || text[length + 1] != 'd') continue;

        /* Sopra: {d}, {d^n} con l'esponente di un carattere, o {d^{n}}. */
        const char *below = text + length + 2;
        if (below[0] == '}') {
            below += 1;
        } else if (below[0] == '^' && below[1] == '{') {
            const char *close = strchr(below + 2, '}');
            if (!close || close[1] != '}') return 0;
            below = close + 2;
        } else if (below[0] == '^' && below[1] && below[2] == '}') {
            below += 3;
        } else {
            return 0;
        }

        /* Sotto: {d seguito, dopo eventuali spazi, da una lettera. */
        if (below[0] != '{' || below[1] != 'd') return 0;
        below += 2;
        while (isspace((unsigned char)*below)) below++;
        return isalpha((unsigned char)*below);
    }
    return 0;
}

/* leibniz := \frac '{' 'd' ['^' group] '}' '{' 'd' lettera ['^' group] '}'
 *
 * Il token corrente è \frac, \dfrac o \tfrac, e starts_with_derivative() ha
 * detto che lì comincia un segno di derivata. Mette in *variable la lettera
 * x. L'ordine è l'esponente, lo stesso sopra e sotto: una lettera, che va in
 * *order; un numero da 1 in su, che va in *times con *order a 0; oppure
 * niente, che vuol dire 1. Un segno scritto in un altro modo è un errore di
 * sintassi. Lo usano tutti e due i posti in cui il segno si legge: la testa
 * di un enunciato (parse_derivative_statement()) e l'interno di
 * un'espressione (9d). */
static void parse_leibniz(int *variable, int *order, long long *times) {
    const char *shape = "the derivative sign is written \\frac{d^{n}}{dx^{n}}, with the same order above and below";
    Node *above = NULL, *below = NULL;
    *variable = *order = 0;
    *times = 1;
    next_token();

    /* Sopra: d, o d^n. */
    expect_char('{', shape);
    if (token.kind != T_LETTER || token.ch != 'd') syntax(shape);
    next_token();
    if (is_char('^')) { next_token(); above = parse_group(); }
    expect_char('}', shape);

    /* Sotto: dx, o dx^n con lo stesso n. */
    expect_char('{', shape);
    if (token.kind != T_LETTER || token.ch != 'd') syntax(shape);
    next_token();
    if (token.kind != T_LETTER) syntax(shape);
    *variable = token.ch;
    next_token();
    if (is_char('^')) { next_token(); below = parse_group(); }
    expect_char('}', shape);

    /* L'ordine: niente, una lettera o un numero, uguale nei due posti. */
    if (!above != !below) syntax(shape);
    else if (above && above->kind == N_VAR && below->kind == N_VAR && above->name == below->name) *order = above->name;
    else if (above && above->kind == N_NUM && below->kind == N_NUM && above->value == below->value && above->value >= 1) *times = above->value;
    else if (above) syntax(shape);
}

/* 9d. Legge la funzione che segue un segno di derivata, con il token
 * corrente sul suo inizio: il term che segue il segno, come il corpo di una
 * somma.
 *
 * Tranne quando comincia con una parentesi. Lì chi scrive ha detto dove
 * finisce la funzione: è quel fattore (con il suo esponente, se c'è), e un
 * altro fattore accanto non si sa se sta dentro o fuori dalla derivata.
 * Leggerlo dentro, come un term qualsiasi, faceva dimostrare
 * \frac{d}{dx}(x^{2}) \cdot (x + 1) = 3x^{2} + 2x, che chi scrive così
 * intende di solito come 2x(x + 1), cioè falso: tra le due letture il
 * programma non sceglie, e la scrittura è un errore di sintassi. Si scrive
 * con tutto il prodotto in una parentesi, o con la derivata tra parentesi.
 * Il differenziale di un integrale non è un fattore della funzione: resta
 * fuori, a chi legge l'integrale (9j). */
static Node *parse_derived_function(void) {
    if (token.kind != T_OPEN) return parse_term();
    Node *function = parse_factor();
    if (is_command("cdot") || is_command("times") || is_char('/') || (starts_factor() && !is_char(DIFFERENTIAL)))
        syntax("after the derivative sign a parenthesis says where the function ends: another factor next to it is "
               "ambiguous; write the whole product in a single parenthesis, or put the derivative in parentheses");
    return function;
}

/* 9d. leibniz term dentro un'espressione: il nodo N_DERIV, con la funzione
 * da derivare che segue il segno (parse_derived_function()).
 * Il token corrente è il \frac del segno. L'ordine è un numero, oppure una
 * lettera, \frac{d^{n}}{dx^{n}}: una derivata n-esima, che nessun conto sa
 * fare e che chiede l'induzione del capitolo 27. Il nodo la porta lo stesso,
 * con la lettera in b, perché chi legge un enunciato con i quantificatori
 * deve sapere che n vi compare (18n-2); chi deve calcolarla la rifiuta
 * (27j). Senza una funzione dopo il segno, \frac{d}{dx} = \frac{1}{x},
 * parse_term() trova il simbolo inatteso e l'errore di sintassi resta. */
static Node *parse_derivative_sign(void) {
    int variable, order;
    long long times;
    parse_leibniz(&variable, &order, &times);
    Node *node = node_new(N_DERIV, parse_derived_function(), NULL);
    node->name = variable;
    node->value = order ? 0 : times;
    if (order) {
        node->b = node_new(N_VAR, NULL, NULL);
        node->b->name = order;
    }
    return node;
}

/* Quante sbarre di valore assoluto scritte senza \left e \right sono aperte
 * nel punto in cui si trova il lettore. Dentro una di esse una sbarra la
 * chiude, e non comincia un fattore accostato (vedi le convenzioni in testa
 * al capitolo e starts_factor()). Ogni chiamata che la aumenta la rimette
 * com'era prima di ritornare, anche dopo un errore di sintassi. */
static int open_bars;

/* 9j. Che cosa ha incontrato il lettore dentro la funzione integranda: il
 * nodo che fa le veci del differenziale (vale 1, e conta solo dove sta), la
 * sua lettera, e quanti differenziali ha letto in tutto. Li azzera
 * parse_integral_statement(). */
static Node *differential_node;
static int differential_letter, differentials;

/* 9j. Dentro un integrale, il fattore che altrove non esiste: il
 * differenziale, che diventa il numero 1 (il suo posto lo controlla poi
 * parse_integral_statement()). Ritorna NULL se il token corrente non è il
 * differenziale. Il valore assoluto scritto con le sole sbarre, \ln|x - 2|,
 * lo legge 9c, dentro e fuori da un integrale. */
static Node *parse_integral_piece(void) {
    if (is_char(DIFFERENTIAL)) {
        differentials++;
        differential_letter = (int)token.value;
        next_token();
        differential_node = node_num(1);
        return differential_node;
    }
    return NULL;
}

/* 34. Dentro un enunciato sulle funzioni di più variabili, e solo lì, un
 * primary può essere una derivata parziale, una funzione dichiarata o un
 * determinante: lo
 * legge il capitolo 34, che ritorna NULL se il token corrente non lo è. Il
 * prototipo è in avanti perché quel lettore chiama a sua volta parse_term(). */
static Node *parse_partial_piece(void);

/* 9a. Ritorna l'albero di un intero di digits cifre, che cominciano in
 * digits_at e non entrano in un long long: a blocchi di 18 cifre,
 * ((b_0 10^18 + b_1) 10^18 + b_2) ... Ogni blocco e 10^18 stanno in un
 * long long, e il conto lo fa esatto la valutazione, con i numeri grandi
 * del capitolo 3: l'albero vale l'intero, e chi lo guarda vede
 * un'espressione come le altre, senza un tipo di nodo in più. */
static Node *big_literal(const char *digits_at, int digits) {
    Node *value = NULL;
    for (int at = 0, size = digits % 18 ? digits % 18 : 18; at < digits; at += size, size = 18) {
        long long block = 0;
        for (int i = 0; i < size; i++) block = block * 10 + (digits_at[at + i] - '0');
        Node *part = node_num(block);
        value = value ? node_new(N_ADD, node_new(N_MUL, value, node_new(N_POW, node_num(10), node_num(18))), part) : part;
    }
    return value;
}

/* primary: vedi la grammatica in testa al capitolo. */
static Node *parse_primary(void) {
    Function fn;

    /* 9j. Il differenziale e la sbarra di un integrale. */
    Node *piece = parse_integral_piece();
    if (piece) return piece;

    /* 34. Una derivata parziale o una funzione dichiarata. */
    piece = parse_partial_piece();
    if (piece) return piece;

    /* 9a. Numero. */
    if (token.kind == T_NUM) {
        Node *node = node_num(token.value);
        next_token();
        return node;
    }
    if (token.kind == T_BIGNUM) {
        Node *node = big_literal(token.start, token.digits);
        next_token();
        return node;
    }

    /* 9b. Lettera: un'applicazione dichiarata dall'enunciato, che vuole il suo
     * argomento tra parentesi, oppure una variabile, con eventuale pedice. */
    if (token.kind == T_LETTER) {
        int name = token.ch;
        next_token();
        Node *node;
        if (map_find(name)) {
            /* f^{e}(t), l'iterata e-esima di f calcolata in t (17s):
             * l'esponente va in c. */
            Node *times = NULL;
            if (is_char('^')) {
                next_token();
                times = parse_group();
            }
            if (token.kind != T_OPEN) { syntax("a map must be written with its argument in parentheses, as f(x)"); return node_num(0); }
            next_token();
            node = node_new(N_APPLY, parse_expr(), NULL);
            node->c = times;
            if (token.kind == T_CLOSE) next_token(); else syntax("the closing parenthesis is missing");
        } else if (is_char('_')) {
            next_token();
            node = node_new(N_SEQ, parse_group(), NULL);
        } else {
            node = node_new(N_VAR, NULL, NULL);
        }
        node->name = name;
        return node;
    }

    /* 9c. Parentesi e valore assoluto. */
    if (token.kind == T_OPEN) {
        next_token();
        Node *inner = parse_expr();
        if (token.kind == T_CLOSE) next_token(); else syntax("the closing parenthesis is missing");
        return inner;
    }
    if (token.kind == T_ABS_OPEN) {
        next_token();
        Node *inner = parse_expr();
        if (token.kind == T_ABS_CLOSE) next_token(); else syntax("\\right| is missing");
        return node_call(FN_ABS, inner, NULL);
    }
    if (is_char('|')) {
        next_token();
        open_bars++;
        Node *inner = parse_expr();
        open_bars--;
        if (is_char('|')) next_token(); else syntax("the bar closing the absolute value is missing");
        return node_call(FN_ABS, inner, NULL);
    }

    /* 9d. Comandi con argomenti tra graffe. Il segno di derivata non è una
     * frazione: in testa all'enunciato lo legge parse_derivative_statement(),
     * dentro un'espressione parse_derivative_sign() (vedi
     * starts_with_derivative()). */
    if (is_command("frac") || is_command("dfrac") || is_command("tfrac")) {
        if (starts_with_derivative(token.start)) return parse_derivative_sign();
        next_token();
        Node *above = parse_group();
        return node_new(N_DIV, above, parse_group());
    }
    if (is_command("binom")) {
        next_token();
        Node *upper = parse_group();
        return node_call(FN_BINOM, upper, parse_group());
    }
    if (is_command("sqrt")) {
        next_token();
        Node *index = NULL;
        if (is_char('[')) {
            next_token();
            index = parse_expr();
            expect_char(']', "missing ] in the index of the root");
        }
        Node *radicand = parse_group();
        return node_call(FN_ROOT, radicand, index ? index : node_num(2));
    }

    /* 9e. Somme, prodotti, funzioni, pi greco. */
    if (is_command("sum") || is_command("prod")) return parse_bigop();
    if (is_function(&fn)) return parse_function(fn);
    if (is_command("gcd")) return parse_divisor_call(FN_GCD);
    const char *after_lcm = lcm_ahead();
    if (after_lcm) {
        cursor = after_lcm;
        return parse_divisor_call(FN_LCM);
    }
    if (defined_function() >= 0) return parse_defined_function();
    if (is_command("pi")) {
        next_token();
        Node *node = node_new(N_VAR, NULL, NULL);
        node->name = VAR_PI;
        return node;
    }

    /* 9f. Nient'altro può iniziare un'espressione. \lcm ha un motivo a sé:
     * non è un comando di LaTeX, e chi lo scrive riceve la scrittura giusta. */
    if (is_command("lcm")) syntax("the least common multiple is written \\operatorname{lcm}(a, b): \\lcm is not a LaTeX command");
    syntax(token.kind == T_COMMAND ? "LaTeX command not supported" : "incomplete expression or unexpected symbol");
    return node_num(0);
}

/* 9k. 1 se l'ultimo fattore letto da parse_factor() è un numero scritto da
 * solo, senza potenza e senza fattoriale: parse_term() non gli accosta un
 * altro numero né una frazione di numeri. */
static int bare_number;

/* factor := primary { '!!' | '!' | '^' group } */
static Node *parse_factor(void) {
    int number = token.kind == T_NUM || token.kind == T_BIGNUM;
    Node *node = parse_primary();
    for (;;) {
        if (is_char('!')) {
            number = 0;
            next_token();
            int doubled = is_char('!');
            if (doubled) {
                next_token();
                if (is_char('!')) syntax("more than two consecutive exclamation marks: separate the operations with parentheses");
            }
            node = node_call(doubled ? FN_DOUBLE_FACT : FN_FACT, node, NULL);
        } else if (is_char('^')) {
            number = 0;
            next_token();
            node = node_new(N_POW, node, parse_group());
        } else {
            /* Si scrive all'uscita: i fattori letti dentro il primario o
             * l'esponente lo hanno già scritto, ma conta il fattore intero. */
            bare_number = number;
            return node;
        }
    }
}

/* Ritorna 1 se il token corrente può iniziare un fattore: serve a riconoscere
 * la moltiplicazione implicita. Una sbarra lo può solo fuori da ogni altra
 * sbarra aperta (open_bars). */
static int starts_factor(void) {
    Function fn;
    return token.kind == T_NUM || token.kind == T_BIGNUM || token.kind == T_LETTER || token.kind == T_OPEN ||
           token.kind == T_ABS_OPEN || (is_char('|') && !open_bars) || is_function(&fn) || is_command("frac") ||
           is_command("dfrac") || is_command("tfrac") || is_command("binom") ||
           is_command("sqrt") || is_command("sum") || is_command("prod") || is_command("pi") || defined_function() >= 0 ||
           is_command("gcd") || lcm_ahead() || is_char(DIFFERENTIAL);
}

/* Quanti segni, prodotti e quozienti sono stati letti, fuori da ogni
 * parentesi, nell'espressione in corso: zero vuol dire che finora è un fattore
 * solo. Serve a parse_expr() per sapere se un operando di un'operazione
 * dichiarata è scritto in modo non ambiguo (9g). */
static int joins;

/* term := factor { [\cdot | '/'] factor }
 *
 * 9k. Due fattori accostati si moltiplicano, tranne in due scritture che i
 * libri non usano per un prodotto, e che chi legge intende in un altro modo:
 *
 *   9k-1. un numero subito dopo un numero, anche separati da uno spazio come
 *         `\,`: `1 2` si legge come 12, e `(1\,2\,3)` è un ciclo di una
 *         permutazione, non 1 · 2 · 3 = 6;
 *   9k-2. una frazione di due numeri subito dopo un numero: `3\frac{1}{2}`
 *         è il numero misto 3 + 1/2 dei libri di scuola, non 3 · 1/2.
 *
 * Lette come prodotti, (1\,2\,3) = (1\,2)(1\,3) e 3\frac{1}{2} = \frac{3}{2}
 * risultavano dimostrate. Il prodotto si scrive con \cdot, il numero misto
 * con +. Dopo una potenza o una parentesi un numero resta un prodotto:
 * `2^{3} 3^{2}` è 72 nei libri come qui, e `3\frac{x}{2}` è 3x/2. */
static Node *parse_term(void) {
    Node *node = parse_factor();
    for (;;) {
        if (is_command("cdot") || is_command("times")) {
            next_token();
            node = node_new(N_MUL, node, parse_factor());
        } else if (is_char('/')) {
            next_token();
            node = node_new(N_DIV, node, parse_factor());
        } else if (is_command("bmod") || operator_word_ahead("div")) {
            /* 9l. Quoziente e resto, da sinistra come i prodotti. */
            Function fn = is_command("bmod") ? FN_MOD : FN_DIV;
            if (fn == FN_DIV) cursor = operator_word_ahead("div");
            next_token();
            node = node_call(fn, node, parse_factor());
        } else if (starts_factor()) {
            int after_number = bare_number;
            if (after_number && (token.kind == T_NUM || token.kind == T_BIGNUM))
                syntax("two numbers next to each other are not a product: 1 2 reads as 12, and (1\\,2\\,3) as a cycle; "
                       "write the product with \\cdot");
            int fraction = is_command("frac") || is_command("dfrac") || is_command("tfrac");
            Node *factor = parse_factor();
            if (after_number && fraction && factor->kind == N_DIV && factor->a->kind == N_NUM && factor->b->kind == N_NUM)
                syntax("a fraction of numbers next to a number reads as a mixed number, 3\\frac{1}{2} = 3 + \\frac{1}{2}: "
                       "write the product with \\cdot, or the sum with +");
            node = node_new(N_MUL, node, factor);
        } else {
            return node;
        }
        joins++;
    }
}

/* sum := ['-' | '+'] term { ('+' | '-') term } */
static Node *parse_sum(void) {
    Node *node;
    if (is_char('-')) { next_token(); node = node_new(N_NEG, parse_term(), NULL); joins++; }
    else { if (is_char('+')) next_token(); node = parse_term(); }
    for (;;) {
        if (is_char('+')) { next_token(); node = node_new(N_ADD, node, parse_term()); }
        else if (is_char('-')) { next_token(); node = node_new(N_SUB, node, parse_term()); }
        else return node;
        joins++;
    }
}

/* expr := sum [ operazione sum ]
 *
 * 9g. Un'operazione dichiarata dall'enunciato, tra due operandi. Il nodo è
 * lo stesso di f(x), N_APPLY, con due argomenti. Gli operandi devono essere
 * fattori soli, e dopo il secondo non può seguire un'altra operazione: vedi
 * le convenzioni in testa al capitolo.
 *
 * `joins` conta ciò che questa chiamata legge fuori dalle parentesi: chi è
 * stato chiamato da dentro una parentesi, una graffa o un argomento rimette
 * alla fine il conto di chi sta fuori, per il quale tutto questo è un fattore
 * solo. */
static Node *parse_expr(void) {
    int outside = joins;
    joins = 0;
    Node *node = parse_sum();
    int name = operation_name();
    if (operator_word_ahead("xor")) {
        /* 9l. Una catena di xor tra fattori soli. */
        static const char *const alone = "next to \\operatorname{xor}, sums, products and signs must be in parentheses";
        if (joins) syntax(alone);
        const char *after;
        while ((after = operator_word_ahead("xor"))) {
            cursor = after;
            next_token();
            joins = 0;
            Node *right = parse_sum();
            if (joins) syntax(alone);
            node = node_call(FN_XOR, node, right);
        }
    } else if (name && map_find(name)) {
        if (joins) syntax("next to a declared operation, sums, products and signs must be in parentheses");
        next_token();
        joins = 0;
        Node *right = parse_sum();
        if (joins) syntax("next to a declared operation, sums, products and signs must be in parentheses");
        if (operation_name()) syntax("a declared operation, if repeated, needs parentheses");
        node = node_new(N_APPLY, node, right);
        node->name = name;
    }
    joins = outside;
    return node;
}

/* Analizza text come una sola espressione e ne ritorna l'albero. In caso di
 * errore syntax_error è diverso da NULL. */
static Node *parse_expression(const char *text) {
    syntax_error = NULL;
    cursor = text;
    next_token();
    Node *node = parse_expr();
    if (token.kind != T_END) syntax("unexpected text after the expression");
    return node;
}

/* statement := expr ('=' | \ge | \le | '<' | '>') expr, dal token corrente:
 * lo mette in *statement. */
static void parse_comparison(Statement *statement) {
    statement->lhs = parse_expr();

    /* La relazione tra i due membri. */
    if (is_char('=')) statement->relation = REL_EQ;
    else if (is_command("ge") || is_command("geq")) statement->relation = REL_GE;
    else if (is_command("le") || is_command("leq")) statement->relation = REL_LE;
    else if (is_char('>')) statement->relation = REL_GT;
    else if (is_char('<')) statement->relation = REL_LT;
    else syntax("the relation between the two sides is missing");
    next_token();

    statement->rhs = parse_expr();
}

/* Analizza text come enunciato e lo mette in *statement. Ritorna 1 se riesce;
 * altrimenti ritorna 0 e syntax_error dice perché. */
static int parse_statement(const char *text, Statement *statement) {
    syntax_error = NULL;
    cursor = text;
    next_token();
    parse_comparison(statement);
    if (token.kind != T_END) syntax("unexpected text after the statement");
    return syntax_error == NULL;
}

/* Se text è "A \ne B" (o \neq), due espressioni con il segno tra loro, ne
 * mette i membri in *lhs e *rhs, in *at e *after dove il segno comincia e
 * dove comincia il testo che lo segue, e ritorna 1. Altrimenti ritorna 0, e
 * syntax_error resta NULL: non essere di questa forma non è un errore, lo
 * decide chi chiama (20d di main.c). */
static int parse_distinct(const char *text, Node **lhs, Node **rhs, size_t *at, size_t *after) {
    syntax_error = NULL;
    cursor = text;
    next_token();
    *lhs = parse_expr();
    int distinct = !syntax_error && (is_command("ne") || is_command("neq"));
    if (distinct) {
        *at = (size_t)(token.start - text);
        next_token();
        *after = (size_t)(token.start - text);
        *rhs = parse_expr();
        distinct = !syntax_error && token.kind == T_END;
    }
    syntax_error = NULL;
    return distinct;
}

/* Analizza text come enunciato su una derivata (vedi DerivativeStatement) e
 * lo mette in *out:
 *
 *     \frac{d^{n}}{dx^{n}} \sin x = \sin\left(x + \frac{n \pi}{2}\right)
 *     \frac{d^{2}}{dx^{2}} x^{3} = 6x,        \frac{d}{dx} \ln x = \frac{1}{x}
 *
 * Il segno di derivata è la frazione di Leibniz (parse_leibniz()). La
 * funzione è il term che segue il segno, come per il corpo di una somma, o
 * il solo fattore tra parentesi (parse_derived_function()). Se
 * dopo la funzione il testo finisce, l'enunciato è una richiesta, e formula
 * resta NULL:
 *
 *     \frac{d}{dx}\left( x^{2} \tan x \right)
 *
 * Ritorna 1 se text ha una di queste forme; altrimenti ritorna 0 e
 * syntax_error dice perché. */
static int parse_derivative_statement(const char *text, DerivativeStatement *out) {
    memset(out, 0, sizeof *out);
    syntax_error = NULL;
    cursor = text;
    next_token();
    if (!is_command("frac") && !is_command("dfrac") && !is_command("tfrac")) syntax("the statement does not begin with the derivative sign");
    parse_leibniz(&out->variable, &out->order, &out->times);

    /* La funzione; poi, se non è una richiesta, il segno di uguale e la
     * formula. */
    out->function = parse_derived_function();
    if (token.kind != T_END) {
        expect_char('=', "after the function to differentiate, = and the formula of the derivative are needed");
        out->formula = parse_expr();
    }
    if (token.kind != T_END) syntax("unexpected text after the statement");
    return syntax_error == NULL;
}

/* 9i. I LIMITI
 *
 * Un enunciato su un limite comincia con \lim, o con \nexists \lim, e la
 * grammatica è quella in testa al capitolo. Il punto a cui tende la
 * variabile non si legge con le regole delle espressioni, perché il lato
 * si scrive come un esponente: in 0^{+} il + non è un esponente di 0. Si
 * stacca quindi dal testo l'eventuale ^{+} o ^{-} finale, e ciò che resta è
 * +\infty, -\infty, oppure un'espressione. Lo stesso vale per il valore
 * dopo il segno =. */

/* Ritorna text dopo gli spazi e i comandi di sola presentazione
 * \displaystyle e \textstyle, come li salta next_token(). */
static const char *skip_layout(const char *text) {
    static const char *const style[] = {"\\displaystyle", "\\textstyle"};
    for (int skipped = 1; skipped;) {
        skipped = 0;
        while (isspace((unsigned char)*text)) text++;
        for (size_t i = 0; i < sizeof style / sizeof *style; i++) {
            size_t length = strlen(style[i]);
            if (strncmp(text, style[i], length) == 0 && !isalpha((unsigned char)text[length])) { text += length; skipped = 1; }
        }
    }
    return text;
}

/* Ritorna 1 se text comincia, dopo spazi e comandi di presentazione, con
 * \lim oppure con \nexists \lim: allora è un enunciato su un limite. */
static int starts_with_limit(const char *text) {
    text = skip_layout(text);
    if (strncmp(text, "\\nexists", 8) == 0 && !isalpha((unsigned char)text[8])) text = skip_layout(text + 8);
    return strncmp(text, "\\lim", 4) == 0 && !isalpha((unsigned char)text[4]);
}

/* Se il testo [from, to) è, a meno di spazi, "+\infty" ritorna 1, se è
 * "-\infty" ritorna -1, se è "\infty" senza segno ritorna 2; altrimenti 0. */
static int infinity_text(const char *from, const char *to) {
    int sign = 2;
    while (from < to && isspace((unsigned char)*from)) from++;
    while (to > from && isspace((unsigned char)to[-1])) to--;
    if (from < to && (*from == '+' || *from == '-')) {
        sign = *from == '+' ? 1 : -1;
        for (from++; from < to && isspace((unsigned char)*from); from++) {}
    }
    return to - from == 6 && strncmp(from, "\\infty", 6) == 0 ? sign : 0;
}

/* Ritorna la graffa che chiude quella aperta subito prima di text, o NULL
 * se manca. Le graffe scritte \{ e \} non contano. */
static const char *brace_close(const char *text) {
    for (int depth = 1; *text; text++) {
        if (*text == '\\' && (text[1] == '{' || text[1] == '}')) { text++; continue; }
        if (*text == '{') depth++;
        if (*text == '}' && --depth == 0) return text;
    }
    return NULL;
}

/* Se il punto [point, *end) finisce con il lato, ^{+}, ^{-}, ^+ o ^-, porta
 * *end all'accento circonflesso e ritorna +1 o -1; altrimenti ritorna 0. */
static int side_suffix(const char *point, const char **end) {
    const char *q = *end;
    while (q > point && isspace((unsigned char)q[-1])) q--;
    int braced = q > point && q[-1] == '}';
    if (braced) for (q--; q > point && isspace((unsigned char)q[-1]); q--) {}
    if (q == point || (q[-1] != '+' && q[-1] != '-')) return 0;
    int side = q[-1] == '+' ? 1 : -1;
    for (q--; q > point && isspace((unsigned char)q[-1]); q--) {}
    if (braced && (q == point || q[-1] != '{')) return 0;
    if (braced) for (q--; q > point && isspace((unsigned char)q[-1]); q--) {}
    if (q == point || q[-1] != '^') return 0;
    *end = q - 1;
    return side;
}

/* Analizza text come enunciato su un limite (vedi LimitStatement) e lo
 * mette in *out:
 *
 *     \lim_{x \to 0} \frac{\sin x}{x} = 1,     \lim_{x \to 0^{+}} x^{x},
 *     \lim_{x \to +\infty} x^{2} = +\infty,    \nexists \lim_{x \to 0} \frac{1}{x}.
 *
 * e con due variabili \lim_{(x, y) \to (0, 0)} \frac{xy}{x^{2} + y^{2}}.
 * Ritorna 1 se text ha questa forma; altrimenti ritorna 0 e syntax_error
 * dice perché. */
static int parse_limit_statement(const char *text, LimitStatement *out) {
    static char point_text[MAX_FORMULA];
    const char *shape = "a limit is written \\lim_{x \\to a} f, with a a number, +\\infty or -\\infty, or a^{+} or a^{-}";
    const char *pair = "a limit in two variables is written \\lim_{(x, y) \\to (a, b)} f, with a and b numbers";
    memset(out, 0, sizeof *out);
    syntax_error = NULL;
    cursor = text;
    next_token();
    if (is_command("nexists")) { out->claim = LIMIT_NONE; next_token(); }
    out->from = token.start;
    if (!is_command("lim")) { syntax(shape); return 0; }
    next_token();
    expect_char('_', shape);

    /* Il pedice: la variabile, \to, il punto fino alla graffa che chiude. */
    const char *close = is_char('{') ? brace_close(cursor) : NULL;
    if (!close) { syntax(shape); return 0; }
    next_token();
    int two = token.kind == T_OPEN;
    if (two) next_token();
    if (token.kind != T_LETTER) { syntax(shape); return 0; }
    out->variable = token.ch;
    out->sequence = out->variable == 'n' && !two;
    next_token();
    if (two) {
        /* Le due variabili, diverse, tra parentesi. */
        if (!is_char(',')) { syntax(pair); return 0; }
        next_token();
        if (token.kind != T_LETTER || token.ch == out->variable) { syntax(pair); return 0; }
        out->second = token.ch;
        next_token();
        if (token.kind != T_CLOSE) { syntax(pair); return 0; }
        next_token();
    }
    if (!is_command("to") && !is_command("rightarrow")) { syntax(two ? pair : shape); return 0; }
    const char *point = cursor, *end = close;
    out->side = side_suffix(point, &end);
    if ((size_t)(end - point) >= sizeof point_text) { syntax("statement too long"); return 0; }
    memcpy(point_text, point, (size_t)(end - point));
    point_text[end - point] = 0;

    /* Con due variabili il punto è (a, b): due espressioni, senza lato e
     * senza infiniti. Un errore dentro il punto (un \infty, che le
     * espressioni non conoscono) si dice con la forma attesa. */
    if (two) {
        cursor = point_text;
        next_token();
        if (out->side || token.kind != T_OPEN) { syntax(pair); return 0; }
        next_token();
        out->point = parse_expr();
        if (!syntax_error && is_char(',')) {
            next_token();
            out->second_point = parse_expr();
        }
        if (syntax_error || !out->second_point || token.kind != T_CLOSE) { syntax_error = NULL; syntax(pair); return 0; }
        next_token();
        if (token.kind != T_END) syntax("unexpected text in the point the variables tend to");
        if (syntax_error) return 0;
    }

    /* Il punto: un infinito, oppure un'espressione. Senza segno l'infinito
     * è ambiguo per una variabile reale (+\infty, -\infty, o |x| che
     * cresce?), non per l'indice di una successione. */
    if (!two) out->infinity = infinity_text(point_text, point_text + strlen(point_text));
    if (out->infinity == 2 && !out->sequence) { syntax("\\infty without a sign: write +\\infty or -\\infty"); return 0; }
    if (out->infinity == 2) out->infinity = 1;
    if (out->infinity && out->side) { syntax("+\\infty and -\\infty have no side to approach from"); return 0; }
    if (out->sequence && out->infinity != 1) { syntax("a sequence has a limit only for n \\to +\\infty"); return 0; }
    if (!out->infinity && !two) {
        cursor = point_text;
        next_token();
        out->point = parse_expr();
        if (token.kind != T_END) syntax("unexpected text in the point the variable tends to");
        if (syntax_error) return 0;
    }

    /* 9i-1. Un integrale dopo il pedice: è il limite di una successione di
     * integrali, e il resto, "= valore" compreso, lo legge il lettore degli
     * integrali (parse_integral_limit(), 9j-1). Solo per l'indice n, che è
     * un intero: i libri scrivono così i limiti di \int_{a}^{b} f_{n}. */
    cursor = close + 1;
    next_token();
    if (is_command("int")) {
        if (!out->sequence || out->claim == LIMIT_NONE) {
            syntax("the limit of a sequence of integrals is written \\lim_{n \\to +\\infty} \\int_{a}^{b} f \\, dx, with the index n");
            return 0;
        }
        out->integral = token.start;
        return 1;
    }

    /* La funzione, fino al segno = o alla fine; poi, se c'è, il valore. */
    out->function = parse_expr();
    out->to = token.start;
    if (is_char('=') && out->claim != LIMIT_NONE) {
        int infinite = infinity_text(cursor, cursor + strlen(cursor));
        if (infinite) {
            out->claim = infinite == 2 ? LIMIT_UNSIGNED : infinite > 0 ? LIMIT_PLUS : LIMIT_MINUS;
            cursor = "";
            next_token();
        } else {
            next_token();
            out->claim = LIMIT_VALUE;
            out->value = parse_expr();
        }
    }
    if (token.kind != T_END) syntax("unexpected text after the statement");
    return syntax_error == NULL;
}

/* 9j. GLI INTEGRALI
 *
 *     \int \frac{x + 2}{x^{2} - 4x + 4} \, dx = \ln|x - 2| - \frac{4}{x - 2} + c
 *     \int_{0}^{1} \ln\left(1 + x^{2}\right) dx = \ln 2 - 2 + \frac{\pi}{2}
 *     \int \frac{dx}{\sqrt{x} + \sqrt[3]{x}}        \int_{2}^{3} \frac{2x - 1}{x^{2} - 9x + 20} \, dx
 *
 * Le convenzioni, che i libri lasciano implicite:
 *
 *   - Il differenziale è la lettera d seguita da un'altra lettera, la
 *     variabile: dx, dt. È un token solo, e conta come un fattore che vale
 *     1: può stare in fondo, f \, dx, oppure in un numeratore,
 *     \frac{dx}{g} e \frac{x \, dx}{g}. Deve comparire una volta sola.
 *   - La funzione integranda è tutto ciò che sta tra \int e il dx. Se è una
 *     somma, il dx deve chiudere l'ultimo termine: \int x^{2} + 1 \, dx è
 *     l'integrale di x^2 + 1. Un dx nel mezzo, \int x \, dx + 1, o dentro
 *     l'argomento di una funzione, è un errore di sintassi, non una lettura
 *     da indovinare.
 *   - Gli estremi, \int_{a}^{b} o \int^{b}_{a}, sono gruppi come gli
 *     esponenti: \int_0^1 vale da 0 a 1.
 *   - In tutto l'enunciato una sbarra | dove comincia un fattore apre un
 *     valore assoluto, che la sbarra seguente chiude: \ln|x - 2| come
 *     \ln\left|x - 2\right|. Fuori dagli integrali la sbarra da sola resta un
 *     errore, perché lì i libri la usano anche per altro.
 *   - Una primitiva si scrive con la sua costante, F + c (o + C, + k, + K):
 *     senza, \int f \, dx = F direbbe che l'integrale indefinito è una sola
 *     funzione, e non è ciò che i libri intendono.
 *   - Gli integrali impropri: un estremo può essere +\infty o -\infty, tra
 *     graffe o no; \infty senza segno vale +\infty, ma solo come estremo
 *     superiore, dove i libri lo scrivono così. Un integrale definito può
 *     valere +\infty o -\infty, e "\int_{a}^{b} f \, dx \in \mathbb{R}" dice
 *     che converge, "\notin \mathbb{R}" che non converge.
 *
 *     \int_{1}^{+\infty} \frac{dx}{x^{2}} = 1     \int_{1}^{\infty} \frac{dx}{x} = +\infty
 *     \int_{1}^{+\infty} \sin^{2}\frac{1}{x} \, dx \in \mathbb{R}
 *
 *   - Con un parametro reale la risposta può essere per casi, come nei
 *     libri: \begin{cases} A & a \neq 0 \\ B & a = 0 \end{cases}, ogni
 *     condizione fatta di L = 0 e L \neq 0 uniti da \land. Per una primitiva
 *     ogni caso ha la sua costante, la stessa lettera in tutti (vedi
 *     integral_cases()). Il \forall a \in \mathbb{R} davanti non si legge
 *     qui: lo legge il motore (18n-3), che passa a questo lettore solo
 *     l'integrale.
 *
 * Che cosa vuol dire l'enunciato lo stabilisce il motore (capitolo 30). */

/* 9j. Se l'estremo che comincia al token corrente è un infinito, +\infty,
 * -\infty, oppure \infty senza segno, tra graffe o no, lo salta e ritorna +1,
 * -1 o 2; altrimenti ritorna 0 e lascia il lettore dov'era. */
static int bound_infinity(void) {
    if (is_command("infty")) { next_token(); return 2; }
    if (!is_char('{')) return 0;
    const char *close = brace_close(cursor);
    int sign = close ? infinity_text(cursor, close) : 0;
    if (!sign) return 0;
    cursor = close + 1;
    next_token();
    return sign;
}

/* 9j. Ritorna 1 se il testo text, a meno di spazi, è \mathbb{R}. */
static int is_reals_text(const char *text) {
    static const char reals[] = "\\mathbb{R}";
    const char *r = reals;
    for (; *text; text++) {
        if (isspace((unsigned char)*text)) continue;
        if (*text != *r) return 0;
        r++;
    }
    return *r == 0;
}

/* Ritorna 1 se target è un fattore di tutto tree: ci si arriva scendendo per
 * prodotti, numeratori di frazioni e segni meno. */
static int node_is_factor(const Node *tree, const Node *target) {
    if (tree == target) return 1;
    if (tree->kind == N_MUL) return node_is_factor(tree->a, target) || node_is_factor(tree->b, target);
    return (tree->kind == N_DIV || tree->kind == N_NEG) && node_is_factor(tree->a, target);
}

/* Ritorna una copia di tree senza il fattore target, che node_is_factor()
 * ha trovato: un prodotto per target diventa l'altro fattore. Il resto
 * dell'albero è condiviso. */
static Node *node_without(Node *tree, const Node *target) {
    if (tree->kind == N_MUL && tree->a == target) return tree->b;
    if (tree->kind == N_MUL && tree->b == target) return tree->a;
    if (tree->kind == N_ADD || tree->kind == N_SUB) return node_new(tree->kind, tree->a, node_without(tree->b, target));
    if (tree->kind == N_MUL) return node_is_factor(tree->a, target) ? node_new(N_MUL, node_without(tree->a, target), tree->b)
                                                                   : node_new(N_MUL, tree->a, node_without(tree->b, target));
    if ((tree->kind == N_DIV || tree->kind == N_NEG) && tree->a != target) return node_new(tree->kind, node_without(tree->a, target), tree->b);
    return tree;  /* \frac{dx}{g}: il dx vale già 1, e resta come numeratore */
}

/* Ritorna 1 se il nodo è la lettera della costante di una primitiva. */
static int is_integration_constant(const Node *node) {
    return node->kind == N_VAR && (node->name == 'c' || node->name == 'C' || node->name == 'k' || node->name == 'K');
}

/* Toglie dalla risposta answer di un integrale indefinito, scritta F + c, la
 * costante c, che annota in out->constant, e ritorna F (0 se answer è la
 * costante e basta). Se la costante manca, o non è la stessa di un caso
 * precedente, lo dice syntax_error. */
static Node *without_constant(Node *answer, IntegralStatement *out) {
    int letter = 0;
    if (is_integration_constant(answer)) letter = answer->name, answer = node_num(0);
    else if (answer->kind == N_ADD && is_integration_constant(answer->b)) letter = answer->b->name, answer = answer->a;
    else syntax("the constant is missing: an indefinite integral is written F + c");
    if (letter && out->constant && letter != out->constant) syntax("every case of an antiderivative is written with the same constant");
    if (letter) out->constant = letter;
    return answer;
}

/* 9j. Legge la risposta per casi di un integrale (vedi la grammatica in
 * testa al capitolo), dal token \begin fino a \end{cases} compreso, e la
 * mette in out->piece[]. Ogni caso è una risposta, una & e le sue condizioni
 * unite da \land; le righe sono separate da \\. Se il testo non ha questa
 * forma lo dice syntax_error. */
static void integral_cases(IntegralStatement *out) {
    const char *shape = "an answer by cases is written \\begin{cases} answer & L = 0 \\\\ answer & L \\neq 0 \\end{cases}, with L a letter";
    const char *p = cursor;
    while (isspace((unsigned char)*p)) p++;
    if (strncmp(p, "{cases}", 7)) { syntax(shape); return; }
    cursor = p + 7;
    next_token();
    while (!syntax_error && !is_command("end")) {
        if (out->cases == MAX_INTEGRAL_CASES) { syntax("too many cases in the answer of an integral"); return; }
        IntegralCase *piece = &out->piece[out->cases++];
        piece->answer = parse_expr();
        if (!out->definite && !syntax_error) piece->answer = without_constant(piece->answer, out);
        expect_char('&', shape);

        /* Le condizioni del caso: L = 0 o L \neq 0, unite da \land. */
        do {
            if (is_command("land")) next_token();
            int letter = token.kind == T_LETTER ? token.ch : 0;
            if (!letter || letter == out->variable || strchr(piece->zero, letter) || strchr(piece->nonzero, letter)) { syntax(shape); return; }
            next_token();
            int zero = is_char('=');
            if (!zero && !is_command("neq") && !is_command("ne")) { syntax(shape); return; }
            next_token();
            if (token.kind != T_NUM || token.value != 0) { syntax(shape); return; }
            next_token();
            char *list = zero ? piece->zero : piece->nonzero;
            size_t used = strlen(list);
            if (used + 1 >= sizeof piece->zero) { syntax("too many conditions in a case of an integral"); return; }
            list[used] = (char)letter;
            list[used + 1] = 0;
        } while (!syntax_error && is_command("land"));
        if (is_char(ESCAPED + '\\')) next_token();
    }
    p = cursor;
    while (isspace((unsigned char)*p)) p++;
    if (syntax_error || !out->cases || strncmp(p, "{cases}", 7)) { syntax(shape); return; }
    cursor = p + 7;
    next_token();
}

/* Ritorna 1 se text comincia con \int, dopo eventuali \displaystyle. */
static int starts_with_integral(const char *text) {
    syntax_error = NULL;
    cursor = text;
    next_token();
    int found = is_command("int");
    syntax_error = NULL;
    return found;
}

/* Analizza text come enunciato su un integrale (vedi IntegralStatement e le
 * convenzioni di 9j) e lo mette in *out. Ritorna 1 se riesce; altrimenti
 * ritorna 0 e syntax_error dice perché. */
static int parse_integral_statement(const char *text, IntegralStatement *out) {
    const char *misplaced = "the differential dx must multiply the whole integrand, exactly once";
    memset(out, 0, sizeof *out);
    syntax_error = NULL;
    cursor = text;
    differential_node = NULL;
    differentials = 0;

    /* \int e gli estremi, in qualsiasi ordine. Il differenziale si accende
     * prima del token che segue, che può già essere il dx. */
    next_token();
    if (!is_command("int")) syntax("the statement does not begin with \\int");
    differential_open = 1;
    next_token();
    int has_lower = 0, has_upper = 0;
    for (;;) {
        if (is_char('_') && !has_lower) {
            next_token();
            has_lower = 1;
            int infinite = bound_infinity();
            if (infinite == 2) syntax("\\infty without a sign as lower limit: write +\\infty or -\\infty");
            else if (infinite) out->lower_infinite = infinite;
            else out->lower = parse_group();
        } else if (is_char('^') && !has_upper) {
            next_token();
            has_upper = 1;
            int infinite = bound_infinity();
            if (infinite) out->upper_infinite = infinite == 2 ? 1 : infinite;
            else out->upper = parse_group();
        } else {
            break;
        }
    }
    if (has_lower != has_upper) syntax("a definite integral needs both limits");
    out->definite = has_lower;
    if (differentials) syntax(misplaced);

    /* La funzione integranda, con il suo dx al posto giusto. Un comando che
     * la grammatica non ha la ferma prima del dx, e va detto come tale; \in
     * e \notin no, perché dopo un integrale definito dicono se converge. */
    Node *integrand = parse_expr();
    differential_open = 0;
    int membership = is_command("in") ? 1 : is_command("notin") ? -1 : 0;
    if (token.kind == T_COMMAND && !membership) syntax("LaTeX command not supported");
    if (!syntax_error) {
        const Node *last = integrand;
        while (last->kind == N_ADD || last->kind == N_SUB) last = last->b;
        if (differentials != 1 || !node_is_factor(last, differential_node)) syntax(misplaced);
        else {
            out->integrand = node_without(integrand, differential_node);
            out->variable = differential_letter;
        }
    }

    /* Converge o no: \in \mathbb{R}, \notin \mathbb{R}, dopo un integrale
     * definito e fino alla fine. */
    if (membership && !syntax_error) {
        if (!out->definite || !is_reals_text(cursor)) syntax("after an integral, \\in and \\notin are written only with \\mathbb{R}, and only for a definite integral");
        out->membership = membership;
        cursor = "";
        next_token();
    }

    /* Un integrale definito che vale +\infty o -\infty: come nel valore di
     * un limite (9i), il testo dopo il segno = è l'infinito e nient'altro. */
    int infinite = is_char('=') && out->definite ? infinity_text(cursor, cursor + strlen(cursor)) : 0;
    if (infinite == 2) syntax("\\infty without a sign: write +\\infty or -\\infty");
    if (infinite == 1 || infinite == -1) {
        out->answer_infinite = infinite;
        cursor = "";
        next_token();
    }

    /* La risposta, se c'è: per un integrale indefinito F + c, e la
     * costante si stacca qui; oppure i casi, ognuno con la sua. */
    if (is_char('=')) {
        next_token();
        if (is_command("begin")) {
            integral_cases(out);
        } else {
            Node *answer = parse_expr();
            if (token.kind == T_COMMAND) syntax("LaTeX command not supported");
            if (!syntax_error && !out->definite) answer = without_constant(answer, out);
            out->answer = answer;
        }
        if (out->constant && out->constant == out->variable) syntax("the constant of an antiderivative must be a letter different from the variable");
    }
    if (token.kind != T_END) syntax("unexpected text after the statement");
    return syntax_error == NULL;
}

/* 9j-1. IL LIMITE DI UNA SUCCESSIONE DI INTEGRALI
 *
 *     \lim_{n \to +\infty} \int_{\frac{1}{n}}^{2\pi} \sin x \, dx = 0
 *     \lim_{n \to \infty} \int_{1}^{+\infty} \frac{\sin(nx)}{x^{3}} e^{-n\sqrt{x}} \, dx
 *
 * Il pedice è quello di 9i, con l'indice n; ciò che segue è un enunciato su
 * un integrale definito (9j), con n nella funzione o negli estremi, e il
 * valore che quell'enunciato darebbe all'integrale è il valore del limite:
 * un numero, +\infty o -\infty, oppure niente, e allora è una richiesta.
 * "\in \mathbb{R}" e le risposte per casi non hanno senso per un limite, e
 * sono errori. Che cosa vuol dire l'enunciato lo stabilisce il motore
 * (30p). */

/* 9j-1. Analizza text come limite di una successione di integrali (vedi
 * sopra): mette il limite in *limit, con claim e value dal valore scritto, e
 * l'integrale in *integral, come una richiesta (answer NULL). Ritorna 1 se
 * riesce; altrimenti ritorna 0 e syntax_error dice perché. */
static int parse_integral_limit(const char *text, LimitStatement *limit, IntegralStatement *integral) {
    const char *shape = "the limit of a sequence of integrals is written \\lim_{n \\to +\\infty} \\int_{a}^{b} f \\, dx, followed by = and a "
                        "number, +\\infty or -\\infty, or by nothing";
    if (!parse_limit_statement(text, limit)) return 0;
    if (!limit->integral) { syntax(shape); return 0; }
    if (!parse_integral_statement(limit->integral, integral)) return 0;
    if (!integral->definite || integral->membership || integral->cases) { syntax(shape); return 0; }
    if (integral->variable == limit->variable) { syntax("the variable of integration must be a letter different from the index n"); return 0; }
    limit->claim = integral->answer_infinite > 0 ? LIMIT_PLUS : integral->answer_infinite < 0 ? LIMIT_MINUS
                   : integral->answer ? LIMIT_VALUE : LIMIT_ASKED;
    limit->value = integral->answer;
    integral->answer = NULL;
    integral->answer_infinite = 0;
    return 1;
}

/* Analizza text come enunciato su una successione definita per ricorrenza
 * (vedi SequenceStatement) e lo mette in *out:
 *
 *     sequence := given { ',' given } \implies statement { \land statement }
 *     given    := expr '=' expr | lettera \ge numero
 *
 * per esempio
 *
 *     a_{0} = 0, a_{1} = \sin x, a_{n + 1} = 2\cos x\, a_{n} - a_{n - 1}, n \ge 1 \implies a_{n} = \sin(n x)
 *
 * La virgola separa le ipotesi; \, è uno spazio e non conta. Ritorna 1 se
 * riesce; altrimenti ritorna 0 e syntax_error dice perché. */
static int parse_sequence_statement(const char *text, SequenceStatement *out) {
    memset(out, 0, sizeof *out);
    syntax_error = NULL;
    cursor = text;
    next_token();

    /* Le ipotesi. "n \ge q" si riconosce dopo averla letta: una lettera,
     * la relazione, un numero. */
    for (;;) {
        Statement given;
        parse_comparison(&given);
        if (syntax_error) return 0;
        int number = given.rhs->kind == N_NUM || (given.rhs->kind == N_NEG && given.rhs->a->kind == N_NUM);
        if (given.relation == REL_GE && given.lhs->kind == N_VAR && number && !out->has_since) {
            out->has_since = 1;
            out->since_name = given.lhs->name;
            out->since = given.rhs->kind == N_NUM ? given.rhs->value : -given.rhs->a->value;
        } else if (given.relation != REL_EQ && !(given.relation == REL_GT && given.lhs->kind == N_SEQ &&
                   given.rhs->kind == N_NUM && given.rhs->value == 0)) {
            syntax("the hypotheses on a sequence are equalities, plus at most one of the form n \\ge number");
        } else if (out->givens == MAX_GIVEN) {
            syntax("too many hypotheses on a sequence");
        } else {
            out->given[out->givens++] = given;
        }
        if (!is_char(',')) break;
        next_token();
    }
    if (is_command("implies") || is_command("Rightarrow") || is_command("Longrightarrow")) next_token();
    else syntax("after the hypotheses on a sequence, \\implies and the conclusion are needed");

    /* Le tesi. */
    for (;;) {
        if (out->claims == MAX_CLAIMS) { syntax("too many conclusions on a sequence"); break; }
        parse_comparison(&out->claim[out->claims++]);
        if (!is_command("land") && !is_command("wedge")) break;
        next_token();
    }
    if (token.kind != T_END) syntax("unexpected text after the statement");
    return syntax_error == NULL;
}

/* =============================================================================
 * 14. INSIEMI: NOTAZIONE E ALBERO
 * ============================================================================
 *
 * Seconda famiglia di enunciati: quelli sugli insiemi, per esempio
 *
 *     (S \setminus T) \setminus V = S \setminus (T \cup V)
 *     S \cap T \subseteq V \iff S \subseteq V \cup (S \setminus T)
 *
 * Le lettere maiuscole sono insiemi qualsiasi, e l'enunciato si intende per
 * ogni loro scelta. La grammatica, dalla precedenza più bassa alla più alta:
 *
 *     formula     := implication { \iff implication }
 *     implication := disjunction [ \implies implication ]
 *     disjunction := conjunction { \lor conjunction }
 *     conjunction := negation { \land negation }
 *     negation    := \lnot negation | relation
 *                  | (\exists | \forall) lettera { ',' lettera } [limit] negation
 *     limit       := \subseteq union | \in \mathcal{P} '(' formula ')'
 *     relation    := union [ ('=' | \subseteq | \supseteq | \neq) union ]
 *     union       := inter { (\cup | \setminus | \triangle) inter }
 *     inter       := product { \cap product }
 *     product     := primary { \times primary }
 *     primary     := '(' formula ')' | lettera maiuscola | \emptyset
 *                  | \mathcal{P} '(' formula ')' | \{ \emptyset \}
 *
 * Le parentesi racchiudono una formula intera, così la stessa regola serve per
 * raggruppare sia espressioni tra insiemi sia condizioni. Che ogni operatore
 * riceva operandi del tipo giusto lo controlla, dopo, set_check().
 *
 * I quantificatori. L'albero ne ha uno solo, "esiste un insieme": gli altri
 * modi di scrivere si riducono a quello qui, nel lettore. "Per ogni X vale P"
 * è "non esiste X per cui P non vale". Con un limite, \exists X \subseteq A
 * (o \exists X \in \mathcal{P}(A)) vuol dire "esiste X contenuto in A tale
 * che", e \forall X \subseteq A "per ogni X, se è contenuto in A allora".
 * Più lettere dopo lo stesso quantificatore sono più quantificatori, tutti
 * con lo stesso limite.
 *
 * Gli oggetti sono di tre tipi, e non si mescolano:
 *
 *   - insiemi di elementi: le lettere e ciò che se ne ottiene con unione,
 *     intersezione, differenza e differenza simmetrica;
 *   - collezioni di insiemi: l'insieme delle parti \mathcal{P}(A), cioè
 *     l'insieme di tutti i sottoinsiemi di A, e \{\emptyset\};
 *   - insiemi di coppie: il prodotto cartesiano A \times B.
 */

/* Tipi di nodo di un enunciato sugli insiemi.
 *
 * Warning: se aggiungi un tipo prima di SET_APPLY, aggiungi il ramo che lo
 * costruisce nel parser di questo capitolo, il suo tipo in set_check(), e il
 * suo case in member() o set_holds() (capitolo 15), in concrete() o
 * concrete_holds() e in put_set() (capitolo 16), e in parts_unfold() (17r).
 * SET_APPLY e SET_PAIR_IN sono della notazione dei libri (17r): li ha solo
 * l'enunciato com'è scritto, parts_unfold() li toglie, e i capitoli 15 e 16
 * li vedono solo in concrete() e concrete_holds(), per il controllo dello
 * svolgimento. */
typedef enum {
    SET_VAR,         /* una lettera: var è il suo indice */
    SET_EMPTY,       /* l'insieme vuoto */
    SET_ONLY_EMPTY,  /* la collezione il cui unico elemento è l'insieme vuoto */
    SET_POWER,       /* insieme delle parti di a */
    SET_UNION, SET_INTER, SET_DIFF, SET_SYMDIFF,  /* a op b */
    SET_PRODUCT,     /* a per b */
    SET_EQ, SET_SUBSET, SET_NEQ,                  /* relazioni tra a e b */
    SET_AND, SET_OR, SET_IMPLIES, SET_IFF,        /* connettivi tra a e b */
    SET_NOT,         /* non a */
    SET_EXISTS,      /* esiste un insieme, di indice var, tale che a */
    SET_APPLY,       /* 17r: l'applicazione di posto var in part_rules[]
                        applicata all'insieme a */
    SET_PAIR_IN      /* 17r: la coppia di insiemi (a, b) sta nella relazione
                        di posto var in part_rules[] */
} SetKind;

/* Il tipo di ciò che un nodo denota. TY_ANY è l'insieme vuoto, che può stare
 * al posto di un oggetto di qualunque tipo; TY_ERROR segnala operandi di tipo
 * sbagliato. */
typedef enum { TY_ERROR, TY_ANY, TY_SET, TY_FAMILY, TY_PAIRS, TY_FORMULA } SetType;

/* Un nodo dell'albero di un enunciato sugli insiemi. I nodi vivono nell'arena.
 * support e supports valgono solo per le relazioni e li riempie
 * relation_supports() (capitolo 15). */
typedef struct SetNode SetNode;
struct SetNode {
    SetKind kind;
    SetType type;       /* riempito da set_check() */
    int var;            /* SET_VAR, SET_EXISTS: indice in set_var_name */
    SetNode *a, *b;     /* operandi; NULL se non usati */
    unsigned *support;  /* configurazioni minime in cui la relazione fallisce */
    int supports;       /* quante sono */
};

/* Le lettere usate come insiemi nell'enunciato in corso, in ordine di
 * comparsa: la lettera di indice i è set_var_name[i]. Al più MAX_SET_VARS,
 * tranne mentre si legge un enunciato di 17r (parts_world): lì le lettere
 * delle regole e quelle dei quantificatori di parti diverse della tesi sono
 * di più, e prima del capitolo 15 lo svolgimento le riduce (parts_reindex()). */
static int set_var_name[MAX_SET_LETTERS];
static int set_var_count;

/* 1 mentre si legge un enunciato su relazioni e applicazioni tra le parti di
 * un insieme (17r). */
static int parts_world;

/* Ritorna l'indice della lettera name, registrandola se è nuova. */
static int set_var_index(int name) {
    for (int i = 0; i < set_var_count; i++)
        if (set_var_name[i] == name) return i;
    if (set_var_count == (parts_world ? MAX_SET_LETTERS : MAX_SET_VARS)) {
        syntax(parts_world ? "too many letters in a statement on relations or maps between subsets: at most 12"
                           : "too many distinct sets in a statement: at most 4");
        return 0;
    }
    set_var_name[set_var_count] = name;
    return set_var_count++;
}

/* 17r. Una relazione tra le parti di un insieme, G = \{(X, Y) \in
 * \mathcal{P}(S)^{2} \mid c\}, o un'applicazione di \mathcal{P}(S) in sé con
 * la sua regola, \forall X \in \mathcal{P}(S)\ (f(X) = e). È un nome per la
 * condizione c, o per l'espressione e, nelle lettere param[]: (A, B) \in G
 * vuol dire c con A e B al posto di X e Y, f(A) vuol dire e con A al posto
 * di X. Vedi la testa di 17r per le convenzioni.
 *
 * Invariante: rule non contiene quantificatori, quindi nessuna lettera degli
 * argomenti può esserne catturata; contiene solo le lettere param[] e quelle
 * libere dell'enunciato. */
typedef struct {
    int name;      /* la lettera G o f */
    int arity;     /* 2 per una relazione, 1 per un'applicazione */
    int param[2];  /* le lettere della regola: indici in set_var_name */
    int base;      /* l'insieme S, di cui sono parti gli argomenti */
    SetNode *rule; /* la condizione o l'espressione; NULL per un'applicazione
                      dichiarata di cui non si è ancora letta la regola */
} PartRule;

/* Le relazioni e le applicazioni tra parti dell'enunciato in corso. */
static PartRule part_rules[MAX_PART_RULES];
static int part_rule_count;

/* Ritorna il posto in part_rules[] della relazione o dell'applicazione di
 * nome name, o -1. */
static int part_rule_find(int name) {
    for (int i = 0; i < part_rule_count; i++)
        if (part_rules[i].name == name) return i;
    return -1;
}

/* Ciò che il lettore ritorna al posto di una dichiarazione di 17r: una
 * condizione sempre vera, \emptyset \subseteq \emptyset, che lo svolgimento
 * toglie dalle congiunzioni (parts_unfold()). Si riconosce dall'indirizzo. */
static SetNode parts_declared_empty = {SET_EMPTY, TY_ANY, 0, NULL, NULL, NULL, 0};
static SetNode parts_declared = {SET_SUBSET, TY_ANY, 0, &parts_declared_empty, &parts_declared_empty, NULL, 0};

/* Ritorna un nuovo nodo di tipo kind con operandi a e b. Come node_new(), se
 * l'arena è piena ritorna un nodo di riserva. */
static SetNode *set_node(SetKind kind, SetNode *a, SetNode *b) {
    static SetNode spare;
    SetNode *node = arena_alloc(sizeof(SetNode));
    if (!node) node = &spare;
    memset(node, 0, sizeof *node);
    node->kind = kind;
    node->a = a;
    node->b = b;
    return node;
}

static SetNode *set_formula(void);
static SetNode *set_union(void);

/* primary: vedi la grammatica in testa al capitolo. */
static SetNode *set_primary(void) {
    /* Parentesi. */
    if (token.kind == T_OPEN) {
        next_token();
        SetNode *inner = set_formula();
        if (token.kind == T_CLOSE) next_token(); else syntax("the closing parenthesis is missing");
        return inner;
    }

    /* 17r. Un'applicazione tra parti applicata, f(A). Una relazione tra
     * parti non è un insieme di cui si parli: se ne dice solo (A, B) \in G. */
    int rule = parts_world && token.kind == T_LETTER ? part_rule_find(token.ch) : -1;
    if (rule >= 0 && part_rules[rule].arity == 2) syntax("a relation between subsets is used only as (A, B) \\in G");
    if (rule >= 0 && part_rules[rule].arity == 1) {
        SetNode *node = set_node(SET_APPLY, NULL, NULL);
        node->var = rule;
        next_token();
        if (token.kind == T_OPEN) next_token(); else syntax("a map between subsets must be written with its argument in parentheses, f(X)");
        node->a = set_union();
        if (token.kind == T_CLOSE) next_token(); else syntax("the closing parenthesis is missing");
        return node;
    }

    /* Una lettera maiuscola è un insieme; in 17r anche una minuscola, perché
     * i libri scrivono \forall a, b \in \mathcal{P}(S). */
    if (token.kind == T_LETTER && (isupper(token.ch) || (parts_world && rule < 0))) {
        SetNode *node = set_node(SET_VAR, NULL, NULL);
        node->var = set_var_index(token.ch);
        next_token();
        return node;
    }

    /* Insieme vuoto. */
    if (is_command("emptyset") || is_command("varnothing")) {
        next_token();
        return set_node(SET_EMPTY, NULL, NULL);
    }

    /* Insieme delle parti: \mathcal{P}( ... ). */
    if (is_command("mathcal")) {
        next_token();
        expect_char('{', "after \\mathcal, {P} is needed");
        if (token.kind != T_LETTER || token.ch != 'P') syntax("the only \\mathcal recognized is \\mathcal{P}, the power set");
        next_token();
        expect_char('}', "after \\mathcal, {P} is needed");
        if (token.kind != T_OPEN) { syntax("after \\mathcal{P} the argument in parentheses is needed"); return set_node(SET_EMPTY, NULL, NULL); }
        next_token();
        SetNode *inner = set_formula();
        if (token.kind == T_CLOSE) next_token(); else syntax("the closing parenthesis is missing");
        return set_node(SET_POWER, inner, NULL);
    }

    /* La collezione \{\emptyset\}. */
    if (is_char(ESCAPED + '{')) {
        next_token();
        if (!is_command("emptyset") && !is_command("varnothing")) syntax("between \\{ and \\} only \\emptyset is recognized");
        next_token();
        expect_char(ESCAPED + '}', "\\} is missing");
        return set_node(SET_ONLY_EMPTY, NULL, NULL);
    }

    syntax("incomplete statement on sets or unexpected symbol");
    return set_node(SET_EMPTY, NULL, NULL);
}

/* product := primary { \times primary } */
static SetNode *set_product(void) {
    SetNode *node = set_primary();
    while (is_command("times")) { next_token(); node = set_node(SET_PRODUCT, node, set_primary()); }
    return node;
}

/* inter := product { \cap product } */
static SetNode *set_inter(void) {
    SetNode *node = set_product();
    while (is_command("cap")) { next_token(); node = set_node(SET_INTER, node, set_product()); }
    return node;
}

/* union := inter { (\cup | \setminus | \triangle) inter } */
static SetNode *set_union(void) {
    SetNode *node = set_inter();
    for (;;) {
        SetKind kind;
        if (is_command("cup")) kind = SET_UNION;
        else if (is_command("setminus") || is_command("smallsetminus") || is_command("backslash")) kind = SET_DIFF;
        else if (is_command("triangle") || is_command("bigtriangleup")) kind = SET_SYMDIFF;
        else return node;
        next_token();
        node = set_node(kind, node, set_inter());
    }
}

/* 17r. \mathcal{P}(S): legge l'insieme delle parti di una lettera, di cui il
 * token corrente è \mathcal, e ritorna l'indice della lettera. */
static int parts_of(void) {
    next_token();
    expect_char('{', "after \\mathcal, {P} is needed");
    if (token.kind != T_LETTER || token.ch != 'P') syntax("the only \\mathcal recognized is \\mathcal{P}, the power set");
    next_token();
    expect_char('}', "after \\mathcal, {P} is needed");
    if (token.kind == T_OPEN) next_token(); else syntax("after \\mathcal{P} the set in parentheses is needed");
    int base = token.kind == T_LETTER && isupper(token.ch) ? set_var_index(token.ch) : 0;
    if (token.kind == T_LETTER && isupper(token.ch)) next_token(); else syntax("after \\mathcal{P} the letter of a set in parentheses is needed");
    if (token.kind == T_CLOSE) next_token(); else syntax("the closing parenthesis is missing");
    return base;
}

/* 17r. Ritorna 1 se in n c'è un quantificatore, o una relazione o
 * un'applicazione tra parti: una regola di 17r non deve averne (vedi
 * PartRule). */
static int parts_rule_unfit(const SetNode *n) {
    if (!n) return 0;
    if (n->kind == SET_EXISTS || n->kind == SET_APPLY || n->kind == SET_PAIR_IN) return 1;
    return parts_rule_unfit(n->a) || parts_rule_unfit(n->b);
}

/* 17r. Prova a leggere, in un enunciato su relazioni e applicazioni tra le
 * parti di un insieme, una delle tre scritture che il capitolo 14 non ha:
 *
 *     G = \{(X, Y) \in \mathcal{P}(S)^{2} \mid c\}   una relazione tra parti
 *     f \colon \mathcal{P}(S) \to \mathcal{P}(S)       un'applicazione tra parti
 *     (A, B) \in G, (A, B) \notin G                    l'appartenenza a G
 *
 * Ritorna il nodo (parts_declared per le prime due), oppure NULL, con il
 * lettore dov'era, se ciò che segue è altro. */
static SetNode *parts_relation(void) {
    ParserState before = parser_save();
    const char *kept = consumed;

    /* Una lettera nuova, seguita da = \{ o da \colon. */
    if (token.kind == T_LETTER && part_rule_find(token.ch) < 0) {
        int name = token.ch, base = 0;
        next_token();
        if (is_command("colon")) {
            next_token();
            if (is_command("mathcal")) base = parts_of(); else syntax("in 17r a map goes from \\mathcal{P}(S) to \\mathcal{P}(T)");
            if (is_command("to")) next_token(); else syntax("in a declaration f \\colon A \\to B, \\to is missing");
            if (is_command("mathcal")) parts_of(); else syntax("in 17r a map goes from \\mathcal{P}(S) to \\mathcal{P}(T)");
            if (part_rule_count == MAX_PART_RULES) syntax("too many relations and maps between subsets in a statement");
            if (!syntax_error) part_rules[part_rule_count++] = (PartRule){name, 1, {0, 0}, base, NULL};
            return &parts_declared;
        }
        if (is_char('=')) {
            next_token();
            if (is_char(ESCAPED + '{')) {
                /* (X, Y) \in \mathcal{P}(S)^{2}, o \mathcal{P}(S) \times
                 * \mathcal{P}(S), e la barra. */
                PartRule rule = {name, 2, {0, 0}, 0, NULL};
                next_token();
                if (token.kind == T_OPEN) next_token(); else syntax("a relation between subsets is written G = \\{(X, Y) \\in \\mathcal{P}(S)^{2} \\mid ...\\}");
                for (int i = 0; i < 2 && !syntax_error; i++) {
                    if (token.kind != T_LETTER || part_rule_find(token.ch) >= 0) { syntax("the two components of the pair, in a relation between subsets, are two letters"); break; }
                    rule.param[i] = set_var_index(token.ch);
                    next_token();
                    if (i == 0) expect_char(',', "the two components of the pair, in a relation between subsets, are two letters");
                }
                if (token.kind == T_CLOSE) next_token(); else syntax("the closing parenthesis is missing");
                if (is_command("in")) next_token(); else syntax("in G = \\{(X, Y) \\in \\mathcal{P}(S)^{2} \\mid ...\\} \\in is missing");
                if (is_command("mathcal")) rule.base = parts_of(); else syntax("a relation between subsets is written G = \\{(X, Y) \\in \\mathcal{P}(S)^{2} \\mid ...\\}");
                if (is_command("times")) {
                    next_token();
                    if (!is_command("mathcal") || parts_of() != rule.base) syntax("the two components of a relation between subsets are subsets of the same set");
                } else {
                    expect_char('^', "a relation between subsets is written G = \\{(X, Y) \\in \\mathcal{P}(S)^{2} \\mid ...\\}");
                    int braces = is_char('{');
                    if (braces) next_token();
                    if (token.kind != T_NUM || token.value != 2) syntax("of a set only the square, A^{2}, is recognized");
                    next_token();
                    if (braces) expect_char('}', "} is missing");
                }
                if (is_command("mid") || is_char(':')) next_token(); else syntax("in G = \\{(X, Y) \\in \\mathcal{P}(S)^{2} \\mid ...\\} \\mid is missing");
                rule.rule = set_formula();
                expect_char(ESCAPED + '}', "\\} is missing");
                if (!syntax_error && (rule.param[0] == rule.param[1] || rule.param[0] == rule.base || rule.param[1] == rule.base || parts_rule_unfit(rule.rule)))
                    syntax("the rule of a relation between subsets has two different letters, different from the set, and no quantifier");
                if (part_rule_count == MAX_PART_RULES) syntax("too many relations and maps between subsets in a statement");
                if (!syntax_error) part_rules[part_rule_count++] = rule;
                return &parts_declared;
            }
        }
        parser_restore(before);
        consumed = kept;
    }

    /* (A, B) \in G. */
    if (token.kind == T_OPEN) {
        next_token();
        SetNode *first = set_union();
        if (!syntax_error && is_char(',')) {
            next_token();
            SetNode *second = set_union();
            int closed = token.kind == T_CLOSE;
            if (closed) next_token();
            int negative = is_command("notin");
            if (closed && (negative || is_command("in"))) {
                next_token();
                int rule = token.kind == T_LETTER ? part_rule_find(token.ch) : -1;
                if (rule < 0 || part_rules[rule].arity != 2) syntax("after (A, B) \\in a relation between subsets is needed, declared with G = \\{(X, Y) \\in \\mathcal{P}(S)^{2} \\mid ...\\}");
                next_token();
                SetNode *member = set_node(SET_PAIR_IN, first, second);
                member->var = rule;
                return negative ? set_node(SET_NOT, member, NULL) : member;
            }
        }
        parser_restore(before);
        consumed = kept;
    }
    return NULL;
}

/* relation := union [ ('=' | \subseteq | \supseteq | \neq) union ]
 *
 * In 17r, prima le scritture di parts_relation(). */
static SetNode *set_relation(void) {
    if (parts_world) {
        SetNode *read = parts_relation();
        if (read) return read;
    }
    SetNode *left = set_union();
    if (is_char('=')) { next_token(); return set_node(SET_EQ, left, set_union()); }
    if (is_command("subseteq")) { next_token(); return set_node(SET_SUBSET, left, set_union()); }
    if (is_command("neq") || is_command("ne")) { next_token(); return set_node(SET_NEQ, left, set_union()); }

    /* A contiene B è lo stesso che B contenuto in A. */
    if (is_command("supseteq")) { next_token(); return set_node(SET_SUBSET, set_union(), left); }
    return left;
}

/* negation: vedi la grammatica in testa al capitolo, e lì come ogni
 * quantificatore si riduce a "esiste un insieme". */
static SetNode *set_negation(void) {
    if (is_command("lnot") || is_command("neg")) {
        next_token();
        return set_node(SET_NOT, set_negation(), NULL);
    }
    if (is_command("exists") || is_command("forall")) {
        int every = is_command("forall"), var[MAX_SET_VARS], vars = 0;
        do {
            next_token();  /* supera il quantificatore, poi ogni virgola */
            if (token.kind != T_LETTER || (!isupper(token.ch) && !parts_world) || vars == MAX_SET_VARS) {
                syntax("after \\exists or \\forall the letters of the sets are needed, at most 4");
                return set_node(SET_EMPTY, NULL, NULL);
            }
            var[vars++] = set_var_index(token.ch);
            next_token();
        } while (is_char(','));

        /* Il limite: l'insieme che deve contenere ogni lettera. */
        SetNode *limit = NULL;
        if (is_command("subseteq")) {
            next_token();
            limit = set_union();
        } else if (is_command("in")) {
            next_token();
            SetNode *parts = set_primary();
            if (parts->kind != SET_POWER) syntax("after \\in, in a quantifier over sets, a power set \\mathcal{P}(A) is needed");
            limit = parts->a;
        }

        /* 17r. \forall X \in \mathcal{P}(S)\ (f(X) = e), con f un'applicazione
         * tra parti dichiarata e ancora senza regola, è la sua regola: f(A)
         * vorrà dire e con A al posto di X. */
        SetNode *node = set_negation();
        if (parts_world && every && vars == 1 && limit && limit->kind == SET_VAR && node->kind == SET_EQ && node->a->kind == SET_APPLY &&
            node->a->a->kind == SET_VAR && node->a->a->var == var[0] && !part_rules[node->a->var].rule) {
            PartRule *rule = &part_rules[node->a->var];
            if (limit->var != rule->base || var[0] == rule->base || parts_rule_unfit(node->b))
                syntax("the rule of a map between subsets holds on all the subsets of its domain and has no quantifiers");
            rule->param[0] = var[0];
            rule->rule = node->b;
            return &parts_declared;
        }

        /* Un quantificatore per lettera, dall'ultima alla prima. */
        for (int i = vars - 1; i >= 0 && !syntax_error; i--) {
            if (limit) {
                SetNode *letter = set_node(SET_VAR, NULL, NULL);
                letter->var = var[i];
                node = set_node(every ? SET_IMPLIES : SET_AND, set_node(SET_SUBSET, letter, limit), node);
            }
            if (every) node = set_node(SET_NOT, node, NULL);
            node = set_node(SET_EXISTS, node, NULL);
            node->var = var[i];
            if (every) node = set_node(SET_NOT, node, NULL);
        }
        return node;
    }
    return set_relation();
}

/* conjunction := negation { \land negation } */
static SetNode *set_conjunction(void) {
    SetNode *node = set_negation();
    while (is_command("land") || is_command("wedge")) { next_token(); node = set_node(SET_AND, node, set_negation()); }
    return node;
}

/* disjunction := conjunction { \lor conjunction } */
static SetNode *set_disjunction(void) {
    SetNode *node = set_conjunction();
    while (is_command("lor") || is_command("vee")) { next_token(); node = set_node(SET_OR, node, set_conjunction()); }
    return node;
}

/* implication := disjunction [ \implies implication ]
 *
 * Associa a destra: A \implies B \implies C è A \implies (B \implies C). */
static SetNode *set_implication(void) {
    SetNode *node = set_disjunction();
    if (is_command("implies") || is_command("Rightarrow") || is_command("Longrightarrow")) {
        next_token();
        return set_node(SET_IMPLIES, node, set_implication());
    }
    return node;
}

/* formula := implication { \iff implication } */
static SetNode *set_formula(void) {
    SetNode *node = set_implication();
    while (is_command("iff") || is_command("Leftrightarrow") || is_command("Longleftrightarrow")) {
        next_token();
        node = set_node(SET_IFF, node, set_implication());
    }
    return node;
}

/* Ritorna il tipo comune a due oggetti, o TY_ERROR se sono di tipo diverso.
 * L'insieme vuoto prende il tipo dell'altro. */
static SetType set_join(SetType x, SetType y) {
    if (x == TY_ANY) return y;
    if (y == TY_ANY) return x;
    return x == y ? x : TY_ERROR;
}

/* Calcola il tipo di ogni nodo del sotto-albero, lo annota in type e ritorna
 * quello della radice: TY_ERROR se un operatore riceve operandi sbagliati, per
 * esempio l'unione di un insieme con una collezione di insiemi. */
static SetType set_check(SetNode *n) {
    SetType a = n->a ? set_check(n->a) : TY_ANY, b = n->b ? set_check(n->b) : TY_ANY;
    SetType both = set_join(a, b);
    int collection = both == TY_ANY || both == TY_SET || both == TY_FAMILY || both == TY_PAIRS;
    int plain = (a == TY_SET || a == TY_ANY) && (b == TY_SET || b == TY_ANY);
    int formulas = a == TY_FORMULA && (b == TY_FORMULA || !n->b);

    switch (n->kind) {
    case SET_VAR:        n->type = TY_SET; break;
    case SET_EMPTY:      n->type = TY_ANY; break;
    case SET_ONLY_EMPTY: n->type = TY_FAMILY; break;
    case SET_POWER:      n->type = plain ? TY_FAMILY : TY_ERROR; break;
    case SET_PRODUCT:    n->type = plain ? TY_PAIRS : TY_ERROR; break;
    case SET_UNION: case SET_INTER: case SET_DIFF: case SET_SYMDIFF:
        n->type = collection ? both : TY_ERROR; break;
    case SET_EQ: case SET_SUBSET: case SET_NEQ:
        n->type = collection ? TY_FORMULA : TY_ERROR; break;
    case SET_APPLY:      n->type = plain ? TY_SET : TY_ERROR; break;      /* 17r */
    case SET_PAIR_IN:    n->type = plain ? TY_FORMULA : TY_ERROR; break;  /* 17r */
    default:
        n->type = formulas ? TY_FORMULA : TY_ERROR; break;
    }
    return n->type;
}

/* 17r. RELAZIONI E APPLICAZIONI TRA LE PARTI DI UN INSIEME
 *
 * (Sta qui, in fondo al capitolo 14, perché sono enunciati di quel capitolo;
 * la lettera è venuta dopo quelle di 17p e 17q.)
 *
 * I libri danno relazioni tra le parti di un insieme, G = \{(X, Y) \in
 * \mathcal{P}(S)^{2} \mid X \cap Y = \emptyset\}, e applicazioni di
 * \mathcal{P}(S) in sé, f(X) = S \setminus X, e ne chiedono le proprietà:
 * G è simmetrica, f è iniettiva. Una volta svolte sono enunciati del
 * capitolo 14, con dei quantificatori su insiemi, e il capitolo 15 li decide
 * per regioni. Il lettore di quel capitolo, con parts_world acceso, legge
 * anche:
 *
 *     G = \{(X, Y) \in \mathcal{P}(S)^{2} \mid c\}   (o \mathcal{P}(S) \times \mathcal{P}(S))
 *     f \colon \mathcal{P}(S) \to \mathcal{P}(S)
 *     \forall X \in \mathcal{P}(S)\ (f(X) = e)          (la regola di f)
 *     (A, B) \in G, (A, B) \notin G, f(A)
 *
 * e lettere minuscole per gli insiemi, \forall a, b \in \mathcal{P}(S). Le
 * convenzioni:
 *
 *   - (A, B) \in G vuol dire A \subseteq S \land B \subseteq S \land c[A / X,
 *     B / Y]: la relazione è tra parti di S, e i libri, che scrivono \forall
 *     X, Y\ ((X, Y) \in G \implies ...) senza dire dove variano X e Y,
 *     intendono le parti di S. Con le due inclusioni il quantificatore può
 *     variare su ogni insieme: fuori da \mathcal{P}(S) la condizione è vera
 *     a vuoto, e l'enunciato è lo stesso.
 *   - f(A) vuol dire e[A / X]. Gli esercizi applicano f solo a parti di S.
 *   - Le regole non hanno quantificatori, né altre relazioni o applicazioni:
 *     allora una sostituzione non può catturare una lettera, perché nella
 *     regola nessuna lettera è legata.
 *
 * Lo svolgimento (parts_unfold()) sostituisce sull'albero; poi
 * parts_reindex() dà ai quantificatori di parti diverse della tesi, che
 * nel testo hanno lettere diverse, le stesse lettere, quando non stanno uno
 * dentro l'altro: \forall a, b\ (...) \land \forall y\ \exists x\ (...) usa
 * due lettere, non quattro, e il capitolo 15 regge al più quattro insiemi.
 * Il controllo, come per 17q, è un calcolo: l'enunciato com'è scritto e
 * quello svolto si calcolano con gli insiemi veri su universi piccoli
 * (concrete_holds(), capitolo 16, che per (A, B) \in G e f(A) calcola la
 * regola con A e B al posto delle sue lettere, senza sostituire nulla), e
 * devono dare lo stesso valore (parts_check(), capitolo 16).
 */

/* Mentre si svolge: l'insieme che va al posto di ogni lettera, o NULL dove
 * la lettera resta com'è. */
static SetNode *parts_to[MAX_SET_LETTERS];

/* Ritorna una copia dell'albero n, nodo per nodo. */
static SetNode *set_copy(const SetNode *n) {
    SetNode *copy = set_node(n->kind, n->a ? set_copy(n->a) : NULL, n->b ? set_copy(n->b) : NULL);
    copy->var = n->var;
    return copy;
}

/* 17r. Ritorna una copia dell'albero n svolto: i nodi SET_APPLY e
 * SET_PAIR_IN al posto dei quali c'è la regola, con le lettere sostituite
 * come dice parts_to[], e le dichiarazioni (parts_declared) tolte dalle
 * congiunzioni. Ritorna parts_declared per un albero fatto solo di
 * dichiarazioni.
 *
 * Ogni nodo dell'albero svolto è nuovo, anche quando un argomento compare
 * due volte: parts_reindex() riscrive le lettere sul posto, e un nodo
 * condiviso verrebbe riscritto due volte. */
static SetNode *parts_unfold(const SetNode *n) {
    if (n == &parts_declared) return &parts_declared;
    if (n->kind == SET_VAR && parts_to[n->var]) return set_copy(parts_to[n->var]);
    SetNode *a = n->a ? parts_unfold(n->a) : NULL, *b = n->b ? parts_unfold(n->b) : NULL;

    /* f(A): la regola con A al posto della sua lettera. (A, B) \in G: le due
     * inclusioni in S, e la regola con A e B al posto delle sue lettere. */
    if (n->kind == SET_APPLY || n->kind == SET_PAIR_IN) {
        const PartRule *rule = &part_rules[n->var];
        SetNode *saved[2] = {parts_to[rule->param[0]], parts_to[rule->param[1]]}, *base = set_node(SET_VAR, NULL, NULL);
        parts_to[rule->param[0]] = a;
        if (rule->arity == 2) parts_to[rule->param[1]] = b;
        SetNode *body = parts_unfold(rule->rule);
        parts_to[rule->param[0]] = saved[0];
        parts_to[rule->param[1]] = saved[1];
        if (n->kind == SET_APPLY) return body;
        base->var = rule->base;
        SetNode *within = set_node(SET_AND, set_node(SET_SUBSET, a, base), set_node(SET_SUBSET, b, set_copy(base)));
        return set_node(SET_AND, within, body);
    }

    /* Le dichiarazioni non affermano nulla: in una congiunzione non restano. */
    if (n->kind == SET_AND && (a == &parts_declared || b == &parts_declared)) return a == &parts_declared ? b : a;
    if (n->kind == SET_IMPLIES && a == &parts_declared) return b;
    SetNode *copy = set_node(n->kind, a, b);
    copy->var = n->var;
    return copy;
}

/* 17r. Ritorna 1 se nell'albero svolto è rimasta una dichiarazione: stava
 * dove non è una congiunzione delle ipotesi, per esempio sotto \lnot, e lì
 * \emptyset \subseteq \emptyset direbbe qualcosa che l'enunciato non dice. */
static int parts_declaration_left(const SetNode *n) {
    if (!n) return 0;
    return n == &parts_declared || parts_declaration_left(n->a) || parts_declaration_left(n->b);
}

/* 17r. Lo stato di parts_reindex(): per ogni lettera legata in vista, la
 * vecchia e la nuova, dalla più esterna; e per ogni lettera libera la nuova,
 * o -1. */
static int reindex_old[MAX_SET_LETTERS], reindex_new[MAX_SET_LETTERS], reindex_count;
static int reindex_free[MAX_SET_LETTERS];

/* 17r. Mette in reindex_free[] l'indice nuovo di ogni lettera libera di n,
 * nell'ordine in cui compaiono; *count conta quelle già trovate. bound dice,
 * per ogni lettera, quanti quantificatori in vista la legano. */
static void reindex_find_free(const SetNode *n, int *bound, int *count) {
    if (!n) return;
    if (n->kind == SET_VAR && !bound[n->var] && reindex_free[n->var] < 0) reindex_free[n->var] = (*count)++;
    if (n->kind == SET_EXISTS) bound[n->var]++;
    reindex_find_free(n->a, bound, count);
    reindex_find_free(n->b, bound, count);
    if (n->kind == SET_EXISTS) bound[n->var]--;
}

/* 17r. Riscrive in n gli indici delle lettere: le libere con quelli di
 * reindex_free[], le legate con il più piccolo indice, dopo le libere, che
 * nessun quantificatore in vista usa. *used tiene il più grande indice
 * usato più uno. */
static void reindex_apply(SetNode *n, int frees, int *used) {
    if (!n) return;
    if (n->kind == SET_VAR) {
        int found = -1;
        for (int i = reindex_count - 1; i >= 0 && found < 0; i--)
            if (reindex_old[i] == n->var) found = reindex_new[i];
        n->var = found >= 0 ? found : reindex_free[n->var];
        return;
    }
    if (n->kind != SET_EXISTS) {
        reindex_apply(n->a, frees, used);
        reindex_apply(n->b, frees, used);
        return;
    }
    if (reindex_count == MAX_SET_LETTERS) { syntax("too many nested quantifiers in a statement on sets"); return; }
    int index = frees;
    for (int taken = 1; taken; ) {
        taken = 0;
        for (int i = 0; i < reindex_count; i++) taken = taken || reindex_new[i] == index;
        if (taken) index++;
    }
    if (index + 1 > *used) *used = index + 1;
    reindex_old[reindex_count] = n->var;
    reindex_new[reindex_count++] = index;
    n->var = index;
    reindex_apply(n->a, frees, used);
    reindex_count--;
}

/* 17r. Dà nuovi indici alle lettere dell'albero svolto root (vedi la testa
 * di 17r) e rifà set_var_name[] e set_var_count. Le lettere libere tengono
 * il loro nome; un indice dei quantificatori prende la prima lettera
 * maiuscola che le libere non usano. Se gli indici sono più di
 * MAX_SET_VARS lo annota con syntax(). Mette in free_map[] l'indice nuovo
 * di ogni lettera libera, -1 per le altre: serve al controllo. */
static void parts_reindex(SetNode *root, int *free_map) {
    int bound[MAX_SET_LETTERS] = {0}, frees = 0, used = 0, name[MAX_SET_LETTERS];
    for (int i = 0; i < MAX_SET_LETTERS; i++) reindex_free[i] = -1;
    reindex_find_free(root, bound, &frees);
    memcpy(free_map, reindex_free, sizeof reindex_free);
    for (int i = 0; i < set_var_count; i++)
        if (reindex_free[i] >= 0) name[reindex_free[i]] = set_var_name[i];
    reindex_count = 0;
    used = frees;
    reindex_apply(root, frees, &used);
    if (used > MAX_SET_VARS) { syntax("too many distinct sets in a statement: at most 4"); return; }

    /* I nomi delle lettere nuove, dopo quelle libere. */
    for (int i = frees; i < used; i++) {
        const char *letter = "XYZWVUABCDGHKLMN";
        for (int taken = 1; taken; letter++) {
            taken = 0;
            for (int j = 0; j < i; j++) taken = taken || name[j] == *letter;
        }
        name[i] = letter[-1];
    }
    memcpy(set_var_name, name, sizeof(int) * (size_t)used);
    set_var_count = used;
}

/* =============================================================================
 * 17. QUANTIFICATORI: NOTAZIONE E ALBERO
 * ============================================================================
 *
 * Terza famiglia di enunciati: quelli che dicono qualcosa di tutti i numeri di
 * un insieme, o dell'esistenza di un numero, per esempio
 *
 *     \forall a, b \in \mathbb{N}_{0}\ (a^{2} = b^{2} \implies a = b)
 *     \lnot (\forall y \in \mathbb{Z}\ \exists x \in \mathbb{Z}\ (2x = y))
 *
 * Tra le ipotesi un enunciato può dichiarare un'applicazione e darne la
 * regola, anche per casi, e dichiarare dei parametri (17s); la tesi parla
 * poi di quell'applicazione:
 *
 *     (f \colon \mathbb{Z} \to \mathbb{Z} \land \forall n \in \mathbb{Z}\ (f(n) = n + 5))
 *         \implies \forall y \in \mathbb{Z}\ \exists x \in \mathbb{Z}\ (f(x) = y)
 *
 * È il modo in cui si scrive "f è suriettiva": per esteso, con la sua
 * definizione. Il motore non conosce parole come iniettiva o suriettiva: vede
 * solo quantificatori, connettivi e confronti, e lavora su quelli.
 *
 * La grammatica, dalla precedenza più bassa alla più alta:
 *
 *     statement   := formula
 *                  | [ \forall lettera \in numbers ]
 *                    \{ lettera \in numbers (\mid | ':') formula \}
 *     formula     := implication { \iff implication }
 *     implication := disjunction [ \implies implication ]
 *     disjunction := conjunction { \lor conjunction }
 *     conjunction := unary { \land unary }
 *     unary       := \lnot unary
 *                  | (\forall | \exists) lettera { ',' lettera } [\in numbers] unary
 *                  | (\forall | \exists) lettera { ',' lettera } \in pairs unary  (17t)
 *                  | (\forall | \exists) lettera { ',' lettera } \in lettera unary  (17t-4)
 *                  | \exists '!' lettera \in numbers unary
 *                  | lettera \colon numbers \to (numbers | pairs)   (in coppie: 17s)
 *                  | operazione \colon pairs \to numbers
 *                  | lettera '=' \{ '(' lettera ',' lettera ')' \in pairs
 *                                    (\mid | ':') formula \}
 *                  | lettera '=' \{ '(' couple ',' couple ')' \in quads
 *                                    (\mid | ':') formula \}          (17t)
 *                  | '(' expr ',' expr ')' (\in | \notin) lettera
 *                  | lettera '=' \{ lettera '+' 'i' lettera \mid lettera ',' lettera
 *                                    \in numbers \}                    (17t-4)
 *                  | '(' member ',' member ')' (\in | \notin) lettera  (17t)
 *                  | couple-value ('=' | \neq) couple-value          (17s, 17t-5)
 *                  | expr (\in | \notin) numbers
 *                  | expr (\mid | \nmid) expr
 *                  | expr \equiv expr \pmod group
 *                  | \begin{cases} formula { \\ formula } \end{cases}
 *                  | expr relation expr { relation expr }
 *                  | '(' formula ')'
 *     relation    := '=' | \neq | '<' | '>' | \le | \ge
 *     pairs       := side \times side | side '^' 2
 *     side        := numbers | '(' numbers ')'
 *     couple      := '(' name ',' name ')' | name '+' 'i' name     name := lettera [ '_' cifra ]
 *     quads       := couples '^' 2 | couples \times couples
 *     couples     := pairs | '(' pairs ')' | lettera   (un insieme di complessi, 17t-4)
 *     member      := '(' expr ',' expr ')' | lettera
 *     couple-value := '(' expr ',' expr ')' | lettera che sta per una coppia
 *                   | f '(' expr ')' con f a valori in coppie
 *     numbers     := (\mathbb{N} | \mathbb{N}_{0} | \mathbb{Z} | \mathbb{Q} | \mathbb{Q}^{+}
 *                     | \mathbb{R} | \mathbb{R}^{+})
 *                    { \setminus \{ numero { ',' numero } \} }
 *
 * expr è l'espressione del capitolo 9, che riconosce anche f(x) quando f è
 * un'applicazione dichiarata, e a \ast b quando \ast è un'operazione
 * dichiarata.
 *
 * Definizioni svolte. Tre scritture non sono condizioni nuove ma
 * abbreviazioni, e il lettore le sostituisce con ciò che abbreviano prima
 * che il motore le veda:
 *
 *   - una relazione data da una regola (17i). Dichiarata tra le ipotesi con
 *     R = \{(x, y) \in A \times B \mid c\}, la lettera R è un nome per la
 *     condizione c, e (s, t) \in R vuol dire: s sta in A, t sta in B, e vale
 *     c con s e t al posto di x e y (17j). Una relazione tra coppie di
 *     numeri si svolge allo stesso modo, una componente alla volta, e una
 *     lettera che sta per una coppia diventa le sue due componenti (17t);
 *   - \exists! y \in A\ P, "esiste un solo y": esiste y in A con P, e ogni
 *     z di A con P è uguale a y (17l);
 *   - s \in A con A un insieme numerico resta invece una condizione, F_IN:
 *     il motore sa stabilirla da sé (17k).
 *
 * Divisibilità e congruenze (17n). a \mid b, "a divide b", vuol dire che b
 * è a per un numero intero; a \equiv b \pmod{m} vuol dire che m divide
 * a - b, ed è letto proprio così: un solo tipo di condizione, F_DIVIDES. La
 * barra \mid è anche quella di \{x \in A \mid c\}: lì la consuma chi legge
 * l'insieme, prima che cominci la condizione, quindi non c'è ambiguità.
 *
 * La sostituzione si fa sul testo: si riscrive il pezzo di enunciato con gli
 * argomenti, tra parentesi, al posto delle lettere, e lo si rilegge con
 * questa stessa grammatica (unfold()). Così ogni nodo dell'albero ha ancora
 * il suo pezzo di testo, quello svolto, e la dimostrazione scritta cita ciò
 * che è stato davvero dimostrato. Due cautele rendono la sostituzione fedele:
 * le parentesi intorno a ogni argomento che non sia una lettera sola, e
 * lettere nuove, mai usate nell'enunciato, per ogni variabile legata dentro
 * la regola, così che nessuna lettera degli argomenti venga catturata da un
 * quantificatore della regola.
 *
 * Quantificatori senza insieme (17m). I libri scrivono "R è simmetrica" come
 * \forall x, y\ ((x, y) \in R \implies (y, x) \in R), senza dire dove
 * variano x e y. Lo si accetta solo quando l'insieme non cambia il senso:
 * quando la condizione stessa obbliga la lettera a stare in un insieme, cioè
 * quando fuori da quell'insieme un "per ogni" è vero e un "esiste" è falso
 * comunque. Allora la lettera varia in quell'insieme; in ogni altro caso
 * l'enunciato è respinto, perché letto alla lettera parlerebbe di "ogni
 * oggetto", e non è ciò che un libro intende.
 *
 * Tre scritture dei libri di scuola. Una catena di confronti, a < b \le c,
 * dice a < b e b \le c. Un sistema, \begin{cases} ... \end{cases}, è la
 * congiunzione delle sue righe. E \{x \in \mathbb{R} \mid c\}, l'insieme
 * delle soluzioni di c, non afferma nulla: chiede per quali x vale c, e la
 * risposta del motore è un verdetto RISOLTO. Per questo sta solo in cima a un
 * enunciato (17h). Davanti può avere un solo "per ogni", quello di un
 * parametro: \forall a \in \mathbb{R}\ \{x \in \mathbb{R} \mid c\} chiede le
 * soluzioni in x per ogni valore di a.
 *
 * I numeri reali e le relazioni d'ordine li tratta una regola sola del
 * motore, la tabella dei segni (18p): le altre lavorano sui razionali con =
 * e \neq, e non per caso. La regola 18b, che esclude gli zeri di un
 * polinomio, trova solo le radici razionali, e tra i numeri reali x^2 = 2 ha
 * soluzioni che quella regola non vede. Fa eccezione un enunciato sui reali
 * senza relazioni d'ordine che parla di appartenenza, come a b^{-1} \in
 * \mathbb{Q}: lo trattano le regole del capitolo 18, che per le variabili
 * reali rinunciano a ciò che vale solo per le razionali (18y in main.c).
 *
 * Dopo il parsing, formula_check() controlla ciò che la grammatica non dice:
 * che ogni lettera sia quantificata, e una volta sola; che le espressioni
 * siano razionali; che un'applicazione sia applicata a una variabile del suo
 * dominio.
 *
 * Gli insiemi qualsiasi. Tutto ciò vale quando le lettere variano tra i
 * numeri. Un enunciato in cui variano in un insieme S di cui non si sa
 * nulla, e l'operazione o l'applicazione non hanno una regola, ha una
 * grammatica e un albero suoi: sono in fondo al capitolo, nel paragrafo 17o,
 * con la notazione dei libri (17p) e il suo svolgimento (17q).
 */

/* Ritorna 1 se il numero value appartiene a set. */
static int numbers_contain(const NumberSet *set, Frac value) {
    if (set->integers && !frac_is_int(value)) return 0;
    if (set->bounded) {
        int side = frac_cmp(value, frac_int(set->low));
        if (side < 0 || (side == 0 && set->strict)) return 0;
    }
    for (int i = 0; i < set->holes; i++)
        if (frac_cmp(value, set->hole[i]) == 0) return 0;
    return 1;
}

/* Ritorna 1 se a e b sono lo stesso insieme. Per i punti tolti si conta
 * sull'invariante di NumberSet: a parità di numero, basta che quelli di a
 * manchino anche in b. */
static int numbers_equal(const NumberSet *a, const NumberSet *b) {
    if (a->integers != b->integers || a->reals != b->reals || a->bounded != b->bounded || a->holes != b->holes) return 0;
    if (a->bounded && (a->low != b->low || a->strict != b->strict)) return 0;
    for (int i = 0; i < a->holes; i++)
        if (numbers_contain(b, a->hole[i])) return 0;
    return 1;
}

/* Ritorna 1 se ogni elemento di a è anche un elemento di b. Serve dove a un
 * elemento di a si chiede solo di stare in b: l'argomento di un'applicazione
 * il cui dominio è b (argument_in()), una coppia di una relazione tra
 * elementi di b (member_is_plain()).
 *
 * Si guarda una proprietà alla volta: b può chiedere numeri interi, o
 * razionali; può avere un estremo inferiore, che a deve allora rispettare; e
 * i punti che b esclude non devono stare in a. */
static int numbers_subset(const NumberSet *a, const NumberSet *b) {
    if ((b->integers && !a->integers) || (a->reals && !b->reals)) return 0;
    if (b->bounded && (!a->bounded || a->low < b->low || (a->low == b->low && b->strict && !a->strict))) return 0;
    for (int i = 0; i < b->holes; i++)
        if (numbers_contain(a, b->hole[i])) return 0;
    return 1;
}

/* Mette in out i primi `wanted` elementi di set, in un ordine fisso che parte
 * dai numeri più semplici. Serve a cercare un testimone (18j) e a fare la
 * verifica su un campione (capitolo 19).
 *
 * L'ordine. Ogni razionale si scrive in un solo modo come p/q ridotta, con
 * q > 0; la sua "altezza" è il più grande tra |p| e q. I numeri di altezza h
 * sono in numero finito, quindi elencarli per altezza crescente li raggiunge
 * tutti: prima 0, poi 1 e -1, poi 2, -2, 1/2, -1/2, e così via. Di ogni
 * candidato si tiene solo ciò che appartiene a set; tra gli interi conta solo
 * q = 1. Gli insiemi sono infiniti, quindi `wanted` elementi si trovano
 * sempre. */
static void numbers_sample(const NumberSet *set, Frac *out, int wanted) {
    int count = 0;
    for (long long h = 0; count < wanted; h++) {
        long long widest = (h > 1 && !set->integers) ? h : 1;
        for (long long q = 1; q <= widest; q++) {
            /* Altezza h vuol dire p = h quando q è più piccolo di h; quando
             * q = h, p va da 1 a h. L'altezza 0 è il solo zero. */
            for (long long p = (q < h) ? h : (h ? 1 : 0); p <= h; p++) {
                if (gcd128(p, q) != 1) continue;
                for (int sign = 1; sign >= (p ? -1 : 1); sign -= 2) {
                    Frac value = frac_make(sign * p, q);
                    if (count < wanted && numbers_contain(set, value)) out[count++] = value;
                }
            }
        }
    }
}

/* Tipi di nodo di un enunciato con quantificatori.
 *
 * Warning: se aggiungi un tipo, aggiungi il ramo che lo costruisce nel parser
 * di questo capitolo, il suo case in formula_check(), in junction() o in
 * establish() (capitolo 18) e in sample_holds() (capitolo 19). La tabella
 * dei segni (18p) prende per un confronto ogni nodo che non sia un
 * connettivo: un tipo nuovo che non lo è va fermato prima, in
 * decide_quantified(), come F_IN e F_DIVIDES. */
typedef enum {
    F_EQUAL, F_DISTINCT,              /* left = right, left diverso da right */
    F_LESS, F_LESS_EQ,                /* left < right, left <= right: solo con la
                                         tabella dei segni (18p) */
    F_AND, F_OR, F_IMPLIES, F_IFF,    /* connettivi tra a e b */
    F_NOT,                            /* non a */
    F_FORALL, F_EXISTS,               /* per ogni / esiste variable in numbers: a */
    F_SOLVE,                          /* \{variable \in numbers \mid a\}: non è una
                                         condizione ma una domanda, "per quali
                                         valori vale a?", e sta solo in cima a
                                         un enunciato, o sotto il "per ogni" di
                                         un parametro (17h) */
    F_MAP,                            /* dichiarazione: di un'applicazione, di
                                         un'operazione o di una relazione data
                                         da una regola */
    F_IN,                             /* left appartiene a numbers (17k) */
    F_DIVIDES                         /* left divide right (17n) */
} FormulaKind;

/* Un nodo dell'albero di un enunciato con quantificatori: una condizione, cioè
 * qualcosa che può essere vero o falso. I campi non usati dal tipo sono NULL o
 * zero. I nodi vivono nell'arena.
 *
 * I campi da has_witness a quotient sono i soli scritti dopo il parsing: li
 * riempie la dimostrazione (capitolo 18), perché la verifica indipendente
 * (capitolo 19) possa ricontrollare ciò che ha scelto. Quando un "per ogni"
 * è dimostrato per casi sul resto (regola 18o), il valore scelto per un
 * "esiste" al suo
 * interno cambia da un caso all'altro: per questo i valori sono MAX_CASES, e
 * fuori da una dimostrazione per casi si usa il primo. */
typedef struct Formula Formula;
struct Formula {
    FormulaKind kind;
    Node *left, *right;       /* i confronti (da F_EQUAL a F_LESS_EQ): i due membri.
                                 F_IN: left è l'espressione, right è NULL.
                                 F_DIVIDES: left è il divisore, right ciò che
                                 divide */
    int swapped;              /* F_LESS, F_LESS_EQ: 1 se nell'enunciato c'era > o
                                 \ge, e quindi left è il membro scritto a destra.
                                 Serve solo a chi deve mostrare i membri com'erano
                                 scritti (il grafico, 18q). F_IN, F_DIVIDES: 1
                                 se c'era \notin o \nmid, e la condizione è la
                                 negazione */
    Formula *a, *b;           /* le condizioni componenti */
    int variable;             /* F_FORALL, F_EXISTS, F_SOLVE: la lettera legata */
    NumberSet numbers;        /* F_FORALL, F_EXISTS, F_SOLVE: l'insieme su cui varia.
                                 F_IN: l'insieme a cui left appartiene */
    const char *start, *end;  /* com'è scritto nell'enunciato: [start, end) */
    unsigned has_witness;     /* il bit r dice se witness[r] è stato scelto */
    Rat witness[MAX_CASES];   /* il valore scelto per variable nel caso r: un
                                 numero, o un'espressione nelle variabili più
                                 esterne */
    int modulus;              /* F_FORALL dimostrato per casi sul resto: il
                                 modulo m; altrimenti 0 */
    int quotient;             /* e la lettera t di variable = m t + r */
    int pair;                 /* 17t-2. F_FORALL, F_EXISTS: se variable è la
                                 prima componente di una coppia, la lettera
                                 della coppia (la seconda componente è la
                                 variabile del nodo a); altrimenti 0 */
    int complex;              /* 17t-4: con pair, 1 se la coppia è un numero
                                 complesso, parte reale e coefficiente di i */
};

/* Una variabile quantificata e l'insieme su cui varia. */
typedef struct {
    int name;                  /* la lettera */
    const NumberSet *numbers;  /* l'insieme: sta nel nodo del quantificatore */
} Bound;

/* Ritorna un nuovo nodo di tipo kind con componenti a e b, il cui testo va da
 * start alla fine dell'ultimo token già letto: va quindi chiamata dopo aver
 * letto tutto il pezzo di enunciato che il nodo rappresenta. Come node_new(),
 * se l'arena è piena ritorna un nodo di riserva. */
static Formula *formula_node(FormulaKind kind, Formula *a, Formula *b, const char *start) {
    static Formula spare;
    Formula *node = arena_alloc(sizeof(Formula));
    if (!node) node = &spare;
    memset(node, 0, sizeof *node);
    node->kind = kind;
    node->a = a;
    node->b = b;
    node->start = start;
    node->end = consumed;
    return node;
}

/* Il valore di un'espressione: è definita in main.c (capitolo 11), dopo
 * questo file. È l'unica cosa del motore che il lettore usa, per sapere quale
 * numero è un punto tolto con \setminus, che può essere scritto come
 * \frac{1}{2}: riscrivere qui un secondo calcolatore di costanti sarebbe una
 * duplicazione. */
static Rat eval(const Node *node);

/* Ritorna 1 se il token corrente è l'apice di un quadrato cartesiano, ^2 o
 * ^{2}: non fa parte dell'insieme numerico, e lo legge parse_pairs(). Il
 * lettore resta dov'era. */
static int square_follows(void) {
    ParserState here = parser_save();
    const char *here_consumed = consumed;
    int caret = is_char('^');
    next_token();
    if (is_char('{')) next_token();
    int square = caret && token.kind == T_NUM && token.value == 2 && token.digits == 1;
    parser_restore(here);
    consumed = here_consumed;
    return square;
}

/* numbers: vedi la grammatica in testa al capitolo. */
/* 17s. 1 mentre si legge l'insieme di un quantificatore o di una
 * dichiarazione f \colon A \to B: solo lì \mathbb{C} si legge, come coppie
 * di reali (pairs_second()). Altrove, come insieme di una relazione o in
 * un'appartenenza, i suoi elementi sarebbero presi per reali. */
static int complex_wanted;

static NumberSet parse_numbers(void) {
    NumberSet set = {0};
    set.start = token.start;

    /* La lettera tra graffe. */
    int letter = 0;
    if (!is_command("mathbb")) syntax("a numeric set is needed, such as \\mathbb{N} or \\mathbb{Q}");
    next_token();
    expect_char('{', "after \\mathbb a letter in braces is needed");
    if (token.kind == T_LETTER) letter = token.ch;
    next_token();
    expect_char('}', "after \\mathbb a letter in braces is needed");

    /* Il pedice 0 oppure l'apice +, con o senza graffe. */
    int zero = 0, plus = 0;
    if ((is_char('_') || is_char('^')) && !square_follows()) {
        int subscript = is_char('_');
        next_token();
        int braces = is_char('{');
        if (braces) next_token();
        if (subscript && token.kind == T_NUM && token.value == 0) zero = 1;
        else if (!subscript && is_char('+')) plus = 1;
        else syntax("after a numeric set only the subscript 0 and the superscript + are recognized");
        next_token();
        if (braces) expect_char('}', "} is missing");
    }

    /* Quale insieme è. \mathbb{N} parte da 1, \mathbb{N}_{0} da 0. */
    if (letter == 'N' && !plus) { set.integers = 1; set.bounded = 1; set.low = zero ? 0 : 1; }
    else if (letter == 'Z' && !zero && !plus) set.integers = 1;
    else if ((letter == 'Q' || letter == 'R') && !zero) { set.bounded = set.strict = plus; set.reals = letter == 'R'; }
    else if (letter == 'C' && !zero && !plus && complex_wanted) set.reals = set.complex = 1;
    else syntax("numeric set not handled: \\mathbb{N}, \\mathbb{N}_{0}, \\mathbb{Z}, \\mathbb{Q}, \\mathbb{Q}^{+}, \\mathbb{R} and \\mathbb{R}^{+} are allowed, and "
                "\\mathbb{C} after a quantifier or in a declaration f \\colon A \\to B");

    /* I punti tolti. Devono appartenere all'insieme ed essere distinti: è
     * l'invariante di NumberSet. */
    while (is_command("setminus")) {
        next_token();
        expect_char(ESCAPED + '{', "after \\setminus numbers between \\{ and \\} are needed");
        for (;;) {
            Num value;
            Node *element = parse_expr();
            if (syntax_error) break;
            if (!rat_number(eval(element), &value) || !frac_is_zero(value.im)) { syntax("between \\{ and \\} numbers are needed"); break; }
            if (set.holes == MAX_HOLES || !numbers_contain(&set, value.re)) {
                syntax("the points removed with \\setminus must belong to the set, be distinct and be at most 4");
                break;
            }
            set.hole[set.holes++] = value.re;
            if (!is_char(',')) break;
            next_token();
        }
        expect_char(ESCAPED + '}', "\\} is missing");
    }

    /* Why: \mathbb{C} \setminus \{0\} non è il prodotto di due insiemi di
     * reali, e letto come coppia toglierebbe lo zero da ogni componente. */
    if (set.complex && set.holes) syntax("\\mathbb{C} is read only whole, without removed points");
    set.end = consumed;

    /* Un insieme di interi privato del suo primo elemento comincia da quello
     * dopo: \mathbb{N} \setminus \{1\} sono gli interi da 2 in su. Scriverlo
     * così, e non come punto tolto, serve alla regola dei segni (18c), che
     * ragiona a partire dall'estremo inferiore: altrimenti "n - 1 è almeno 1"
     * non risulterebbe. Dopo ogni spostamento si ricontrollano tutti i punti. */
    for (int i = 0; set.integers && set.bounded && i < set.holes; ) {
        if (frac_cmp(set.hole[i], frac_int(set.low)) != 0) { i++; continue; }
        set.hole[i] = set.hole[--set.holes];
        set.low++;
        i = 0;
    }
    return set;
}

/* Prototipi in avanti inevitabili: la grammatica è ricorsiva. */
static Formula *logic_formula(void);
static Formula *logic_unary(void);

/* Le variabili quantificate visibili in un punto dell'enunciato, dalla più
 * esterna. Servono in due momenti diversi: al lettore, che in 17b le aggiunge
 * mentre legge la condizione di un quantificatore (17j e 17m devono sapere
 * dove varia una lettera), e poi a formula_check(). */
static Bound *scope;
static size_t scope_capacity;
static int scope_count;

/* Aggiunge un legame alla pila dinamica; 0 e failure se manca memoria.
 * Il NumberSet resta posseduto dal nodo o dalla lettura del quantificatore,
 * quindi spostare il vettore non ne invalida l'indirizzo. */
static int scope_push(Bound bound) {
    if (!work_reserve((void **)&scope, &scope_capacity, (size_t)scope_count + 1, sizeof *scope)) return 0;
    scope[scope_count++] = bound;
    return 1;
}

/* Ritorna la variabile quantificata di nome name visibile in questo punto, o
 * NULL se non c'è. */
static const Bound *scope_find(int name) {
    for (int i = 0; i < scope_count; i++)
        if (scope[i].name == name) return &scope[i];
    return NULL;
}

/* Un insieme di coppie dato da una regola, R = \{(x, y) \in A \times B \mid
 * c\} (17i): una corrispondenza tra A e B, o una relazione su A se B = A. Per
 * il programma R è un nome per la condizione c, e ogni (s, t) \in R viene
 * svolto (17j).
 *
 * Una relazione tra coppie di numeri (17t), R = \{((x_{1}, y_{1}), (x_{2},
 * y_{2})) \in (A \times B)^{2} \mid c\}, ha quattro lettere invece di due:
 * le componenti della prima coppia, poi quelle della seconda.
 *
 * Invariante: le lettere sono diverse; [start, end) è il testo di c, com'è
 * scritto o, per una relazione tra coppie, con le lettere rinominate, e resta
 * valido finché dura la lettura dell'enunciato. */
typedef struct {
    int name;                  /* la lettera R */
    int width;                 /* 1 per una relazione tra numeri, 2 tra coppie (17t) */
    int complex;               /* 17t-4: 1 se le coppie sono numeri complessi a + ib */
    int letter[4];             /* x e y; tra coppie le quattro componenti */
    NumberSet numbers[4];      /* A e B; tra coppie l'insieme di ogni componente */
    const char *start, *end;   /* il testo di c */
    const Formula *condition;  /* c letta una volta: serve ai controlli di
                                  pair_sets_check(), non alle dimostrazioni */
    int bound[MAX_RENAMED];    /* le lettere che c lega: variabili di
                                  quantificatori e indici di somme */
    int bounds;                /* quante sono */
} PairSet;

/* Gli insiemi di coppie dichiarati dall'enunciato in corso. */
static PairSet pair_sets[MAX_PAIR_SETS];
static int pair_set_count;

/* 17t-4. Un insieme di numeri complessi dichiarato dall'enunciato, A =
 * \{a + ib \mid a, b \in S\}: per il lettore è l'insieme delle coppie
 * (a, b) di S \times S. */
typedef struct {
    int name;          /* la lettera A */
    NumberSet part;    /* S, l'insieme delle due componenti */
} ComplexSet;

/* Gli insiemi di numeri complessi dichiarati dall'enunciato in corso. */
static ComplexSet complex_sets[MAX_PAIR_SETS];
static int complex_set_count;

/* Ritorna l'insieme di numeri complessi di nome name, o NULL. */
static const ComplexSet *complex_set_find(int name) {
    for (int i = 0; i < complex_set_count; i++)
        if (complex_sets[i].name == name) return &complex_sets[i];
    return NULL;
}

/* Ritorna l'insieme di coppie di nome name, o NULL se non è stato dichiarato. */
static PairSet *pair_set_find(int name) {
    for (int i = 0; i < pair_set_count; i++)
        if (pair_sets[i].name == name) return &pair_sets[i];
    return NULL;
}

/* letter_taken[c] è 1 se la lettera c compare nell'enunciato in corso, o è
 * già stata data da fresh_letter(). */
static char letter_taken[128];

/* Ritorna una lettera che l'enunciato non usa, e la segna come usata. Se sono
 * finite annota l'errore e ritorna una lettera qualsiasi. Mancano dall'elenco
 * e, che senza quantificatore è il numero di Nepero, e le lettere che in
 * stampa si confondono con delle cifre. */
static int fresh_letter(void) {
    for (const char *c = "abcdfghjkmnpqrstuvwxyzABCDFGHJKLMNPQRSTUVWXYZ"; *c; c++)
        if (!letter_taken[(int)*c]) { letter_taken[(int)*c] = 1; return *c; }
    syntax("the letters are not enough to expand the definitions of the statement");
    return 'a';
}

/* Un nome latino riservato dal testo sorgente. index e zero senza pedice,
 * ZERO_INDEX per lo zero esplicito, oppure un intero positivo. Il vettore
 * possiede le coppie, ordinate per ricerca binaria dopo unfolding_reset. */
typedef struct { int letter,index; } FreshName;
static FreshName *fresh_reserved;
static size_t fresh_reserved_count,fresh_reserved_capacity;
static int fresh_used; /* Prossima coppia sintetica; si azzera per enunciato. */

/* Ordina i nomi senza sottrarre indici che possono raggiungere INT_MAX. */
static int fresh_order(const void *left,const void *right) {
    const FreshName *a=left,*b=right;
    if (a->letter!=b->letter) return a->letter<b->letter?-1:1;
    return a->index==b->index?0:a->index<b->index?-1:1;
}

/* Registra un nome del testo; le ripetizioni si eliminano dopo la lettura.
 * Una crescita fallita resta un errore di risorse dell'intero enunciato. */
static int fresh_reserve_name(int letter,int index) {
    if (fresh_reserved_count==(size_t)-1 || !work_reserve((void **)&fresh_reserved,
        &fresh_reserved_capacity,fresh_reserved_count+1,sizeof *fresh_reserved)) {
        work_allocation_failed=1;fail(OUT_OF_MEMORY);return 0;
    }
    fresh_reserved[fresh_reserved_count++]=(FreshName){letter,index};return 1;
}

/* Cerca una coppia nel prefisso ordinato; non confonde x con x_0 o x_12. */
static int fresh_is_reserved(int letter,int index) {
    FreshName key={letter,index};size_t low=0,high=fresh_reserved_count;
    while (low<high) {
        size_t mid=low+(high-low)/2;
        int order=fresh_order(&key,&fresh_reserved[mid]);
        if (!order) return 1;
        if (order<0) high=mid;else low=mid+1;
    }
    return 0;
}

/* Come fresh_letter, poi usa pedici numerici crescenti. Il contatore rende
 * diverse le coppie generate; la ricerca nel testo evita catture anche
 * quando tutte le lettere compaiono nell'input. Nessun tetto di una cifra
 * limita variabili sintetiche o condizioni di non vuotezza. */
static int fresh_name(int *index) {
    static const char letters[]="abcdfghjkmnpqrstuvwxyzABCDFGHJKLMNPQRSTUVWXYZ";
    *index=0;
    for (const char *c=letters;*c;c++)
        if (!letter_taken[(int)*c]) { letter_taken[(int)*c]=1;return *c; }
    while (fresh_used<INT_MAX) {
        int letter=letters[fresh_used%(int)(sizeof letters-1)],digit=1+fresh_used/(int)(sizeof letters-1);
        fresh_used++;
        if (fresh_is_reserved(letter,digit)) continue;
        *index=digit;return letter;
    }
    syntax(OUT_OF_MEMORY);return 'a';
}

/* Un'appartenenza (s, t) \in R che obbliga una lettera a stare in un insieme:
 * `letter` è scritta da sola al posto di una delle due componenti, e
 * l'insieme di quella componente è quello in cui la lettera varia. Chi
 * afferma `atom` afferma quindi anche che la lettera sta nel suo insieme: è
 * ciò che serve a 17m. */
typedef struct {
    const Formula *atom;  /* la condizione che svolge l'appartenenza */
    int letter;           /* la lettera */
} Guard;

/* Le appartenenze di questo tipo lette nell'enunciato in corso. */
static Guard guards[MAX_GUARDS];
static int guard_count;

/* 17m. Ritorna 1 se la condizione f, negata se negated, obbliga la variabile
 * `letter` a stare nell'insieme in cui varia: cioè se ogni volta che f (o la
 * sua negazione) è vera, un'appartenenza di guards[] per quella lettera è
 * vera.
 *
 * Le regole sono quelle della logica, e ognuna è un'implicazione vera: una
 * congiunzione impone ciò che impone una sua parte; una disgiunzione solo ciò
 * che impongono tutte e due; "A implica B" è "non A, oppure B"; "esiste w
 * tale che P" impone ciò che impone P. Un "per ogni w" e un "se e solo se"
 * non impongono nulla: la risposta 0 vuol dire solo "non risulta". */
static int imposes_membership(const Formula *f, int negated, int letter) {
    for (int i = 0; i < guard_count; i++)
        if (guards[i].atom == f && guards[i].letter == letter) return !negated;
    switch (f->kind) {
    case F_NOT:
        return imposes_membership(f->a, !negated, letter);
    case F_AND: case F_OR: case F_IMPLIES: {
        int left = imposes_membership(f->a, f->kind == F_IMPLIES ? !negated : negated, letter);
        int right = imposes_membership(f->b, negated, letter);
        return (f->kind == F_AND) != negated ? left || right : left && right;
    }
    case F_FORALL: case F_EXISTS:
        return (f->kind == F_EXISTS) != negated && imposes_membership(f->a, negated, letter);
    default:
        return 0;
    }
}

/* Il testo che si sta scrivendo per svolgere una definizione, e quanti
 * caratteri sono stati scritti in tutto per l'enunciato in corso: il secondo
 * numero ha un tetto, MAX_UNFOLDED, perché una definizione dentro l'altra
 * moltiplica la lunghezza a ogni livello. */
static char draft[4 * MAX_FORMULA];
static size_t draft_length;
static size_t unfolded;

/* Aggiunge alla bozza i caratteri [from, to). Se non c'è posto annota
 * l'errore. */
static void draft_add(const char *from, const char *to) {
    size_t length = (size_t)(to - from);
    if (length >= sizeof draft - draft_length) { syntax("statement too long, once the definitions are expanded"); return; }
    memcpy(draft + draft_length, from, length);
    draft_length += length;
}

/* Aggiunge alla bozza la stringa word. */
static void draft_word(const char *word) { draft_add(word, word + strlen(word)); }

/* Dove il lettore era arrivato quando ha cominciato a leggere un altro testo:
 * serve a tornarci. */
typedef struct {
    ParserState state;
    const char *consumed;
} Detour;

/* Porta il lettore all'inizio di text, e ritorna il punto in cui era. */
static Detour detour_begin(const char *text) {
    Detour detour = {parser_save(), consumed};
    cursor = text;
    next_token();
    return detour;
}

/* Riporta il lettore dov'era prima di detour_begin(). Un errore incontrato
 * nel frattempo resta: ferma anche la lettura a cui si torna. */
static void detour_end(Detour detour) {
    const char *problem = syntax_error;
    parser_restore(detour.state);
    consumed = detour.consumed;
    if (problem) syntax(problem);
}

/* Aggiunge alla bozza il testo [start, end) dell'enunciato in cui ogni
 * lettera from[i], per i < count, è sostituita dalla stringa to[i].
 *
 * Il testo viene diviso in token dallo stesso lettore che lo leggerà: così
 * una "lettera" è ciò che la grammatica chiama lettera, e la x dentro
 * \exists o \max non viene toccata. Ogni altro token è copiato com'è, con
 * gli spazi che lo precedono: due token che erano separati lo restano.
 *
 * Non sono variabili nemmeno le lettere tra le graffe di \mathbb{Z} e di
 * \begin{cases}, che per il lettore sono token "lettera" come gli altri:
 * dopo uno di quei comandi si copia senza sostituire fino alla graffa
 * chiusa. Prima non era così, e con una relazione le cui due lettere erano
 * (Z, y) e la regola \exists k \in \mathbb{Z}\ (Z + k = y), l'appartenenza
 * (N, 0) \in R diventava \exists k \in \mathbb{N}\ (N + k = 0): un altro
 * enunciato, e ne usciva dimostrato un falso. I due casi sono nei test. */
static void draft_rewrite(const char *start, const char *end, const int *from, const char *const *to, int count) {
    size_t length = (size_t)(end - start);
    char *copy = arena_alloc(length + 1);
    if (!copy) return;
    memcpy(copy, start, length);
    copy[length] = 0;

    Detour detour = detour_begin(copy);
    const char *copied = copy;  /* fin dove il testo è già nella bozza */
    int verbatim = 0;           /* 1 tra \mathbb o \begin e la graffa chiusa */
    while (token.kind != T_END) {
        const char *first = token.start, *replacement = NULL;
        if (is_command("mathbb") || is_command("begin") || is_command("end")) verbatim = 1;
        else if (is_char('}')) verbatim = 0;
        for (int i = 0; i < count && !verbatim; i++)
            if (token.kind == T_LETTER && token.ch == from[i]) replacement = to[i];
        next_token();  /* ora `consumed` è la fine del token appena esaminato */
        draft_add(copied, replacement ? first : consumed);
        if (replacement) draft_word(replacement);
        copied = consumed;
    }
    detour_end(detour);
}

/* Legge come formula il testo della bozza, che è la definizione svolta di un
 * pezzo di enunciato, e ne ritorna l'albero. Il testo viene copiato
 * nell'arena, dove i nodi lo citano; poi il lettore riprende da dov'era. */
static Formula *unfold(void) {
    char *text = arena_alloc(draft_length + 1);
    unfolded += draft_length;
    if (unfolded > MAX_UNFOLDED) syntax("statement too long, once the definitions are expanded");
    if (!text || syntax_error) text = "";
    else { memcpy(text, draft, draft_length); text[draft_length] = 0; }

    Detour detour = detour_begin(text);
    Formula *node = logic_formula();
    if (token.kind != T_END) syntax("unexpected text after an expanded definition");
    detour_end(detour);
    return node;
}

/* Ritorna la condizione "0 = 0" con il testo che comincia in start: è ciò
 * che una regola ritorna dopo un errore di sintassi, quando l'albero non
 * verrà usato. */
static Formula *logic_nothing(const char *start) {
    Formula *nothing = formula_node(F_EQUAL, NULL, NULL, start);
    nothing->left = nothing->right = node_num(0);
    return nothing;
}

/* side := numbers | '(' numbers ')' */
static NumberSet parse_side(void) {
    if (token.kind != T_OPEN) return parse_numbers();
    next_token();
    NumberSet set = parse_numbers();
    if (token.kind == T_CLOSE) next_token(); else syntax("the closing parenthesis is missing");
    return set;
}

/* Legge l'apice di un quadrato cartesiano, ^2 oppure ^{2}. */
static void parse_square(void) {
    if (!is_char('^')) { syntax("a set of pairs is needed: A \\times B or A^{2}"); return; }
    next_token();
    int braces = is_char('{');
    if (braces) next_token();
    if (token.kind != T_NUM || token.value != 2 || token.digits != 1) syntax("of a set only the square, A^{2}, is recognized");
    next_token();
    if (braces) expect_char('}', "} is missing");
}

/* pairs := side \times side | side '^' 2
 *
 * Mette in side[0] e side[1] gli insiemi delle due componenti. */
static void parse_pairs(NumberSet *side) {
    side[0] = parse_side();
    if (is_command("times")) {
        next_token();
        side[1] = parse_side();
        return;
    }
    side[1] = side[0];
    parse_square();
}

/* Aggiunge la lettera legata letter a set->bound, se non c'è già.
 *
 * Why una volta sola: lo svolgimento di (s, t) \in R dà a ogni lettera
 * dell'elenco un nome nuovo, e lo mette al posto di quella lettera in tutta
 * la regola. Una lettera legata da due quantificatori, come p in
 * \exists p\ (p \mid x) \land \exists p\ (p \mid y), elencata due volte
 * riceveva due nomi: il testo riscritto usava il primo, l'albero sostituito
 * il secondo nel quantificatore e il primo nel corpo, e i due svolgimenti
 * non coincidevano. Un nome solo per tutte e due è corretto: ogni
 * quantificatore lega ancora le sue occorrenze, e le lettere libere della
 * regola (le due componenti, i simboli dichiarati) non sono toccate. Una
 * regola che lega anche una delle due componenti, come x = 1 \lor
 * \exists x\ (y = x), resta rifiutata: lì il controllo dello svolgimento
 * (logic_member()) trova due formule diverse. */
static void bound_add(PairSet *set, int letter) {
    for (int i = 0; i < set->bounds; i++)
        if (set->bound[i] == letter) return;
    if (set->bounds == MAX_RENAMED) { syntax("too many bound letters in the rule of a relation"); return; }
    set->bound[set->bounds++] = letter;
}

/* Aggiunge a set->bound l'indice di ogni somma o prodotto dell'espressione
 * node. */
static void bound_indices(const Node *node, PairSet *set) {
    if (!node) return;
    if (node->kind == N_BIGOP) bound_add(set, node->name);
    bound_indices(node->a, set);
    bound_indices(node->b, set);
    bound_indices(node->c, set);
}

/* Aggiunge a set->bound ogni lettera legata nella condizione f: le variabili
 * dei quantificatori e gli indici delle somme. */
static void bound_letters(const Formula *f, PairSet *set) {
    if (!f) return;
    if (f->kind == F_FORALL || f->kind == F_EXISTS) bound_add(set, f->variable);
    bound_indices(f->left, set);
    bound_indices(f->right, set);
    bound_letters(f->a, set);
    bound_letters(f->b, set);
}

/* 17t. COPPIE DI NUMERI
 *
 * Una relazione può legare coppie di numeri invece che numeri:
 *
 *     R = \{((x_{1}, y_{1}), (x_{2}, y_{2})) \in (\mathbb{Z}^{2})^{2} \mid
 *          x_{1} - y_{2} = x_{2} - y_{1}\}
 *
 * e gli enunciati ne parlano con lettere che stanno per coppie: \forall x
 * \in \mathbb{Z}^{2}\ ((x, x) \in R), oppure \forall x, y\ ((x, y) \in R
 * \implies (y, x) \in R), dove x e y variano tra le coppie come in 17m. Per
 * il motore una coppia non è un oggetto: è le sue due componenti, ognuna un
 * numero. Il lettore svolge quindi tutto in componenti:
 *
 *   17t-1. La dichiarazione: le quattro componenti, anche con un pedice,
 *          ricevono lettere nuove, e la regola viene riscritta con quelle
 *          (draft_rename()). La riscrittura si ricontrolla confrontando,
 *          nodo per nodo, la regola letta com'era scritta, dove x_{1} è una
 *          lettera con un pedice, con quella riscritta (formula_parts_renamed()).
 *   17t-2. Una lettera che sta per una coppia riceve due lettere nuove, le
 *          sue componenti (PairVariable). Il suo quantificatore diventa due
 *          quantificatori, uno per componente: "per ogni coppia (a, b) di
 *          A \times B" è "per ogni a di A e ogni b di B". La lettera della
 *          coppia non resta nell'albero: usata altrove, come numero, non
 *          risulterebbe quantificata, e l'enunciato sarebbe respinto.
 *   17t-3. L'appartenenza ((s_{1}, s_{2}), (t_{1}, t_{2})) \in R, o con la
 *          lettera di una coppia al posto di una delle due, si svolge come in
 *          17j, con le quattro componenti al posto delle quattro lettere della
 *          regola, e lo svolgimento si ricontrolla allo stesso modo.
 *   17t-4. I numeri complessi. A = \{a + ib \mid a, b \in S\} dichiara un
 *          insieme di numeri complessi, che per il lettore è S \times S: un
 *          suo elemento è la coppia della parte reale e del coefficiente di
 *          i, e due complessi sono uguali quando lo sono le due parti. Una
 *          relazione tra loro si scrive R = \{(a + ib, c + id) \in A^{2}
 *          \mid c\}, e \forall x \in A dice che x varia tra le coppie di A.
 *          Tutto il resto è 17t-1, 17t-2 e 17t-3.
 *   17t-5. L'uguaglianza x = y tra due lettere che stanno per coppie è
 *          quella delle componenti, x_1 = y_1 \land x_2 = y_2. La legge
 *          pair_comparison(), con i confronti tra coppie di 17s: anche x =
 *          (1, 2), o f(t) = x con f a valori in coppie.
 *
 * Anche \forall z \in \mathbb{C} si legge così, con due componenti reali, e
 * f(z), per un'applicazione di \mathbb{C}, è f calcolata nelle due
 * componenti (17s, "I numeri complessi come coppie").
 *
 * Che cosa non c'è: una coppia come argomento di un'applicazione che non sia
 * di \mathbb{C}, o dentro un'espressione (le operazioni tra numeri
 * complessi fuori dalla regola di un'applicazione), i numeri complessi
 * scritti con dei numeri, come (0, z) \in R o 1 + 2i, una relazione
 * dichiarata con a, b, c, d \in \mathbb{R} dentro la condizione, le coppie
 * di coppie. */

/* 17t. Il nome di una componente nella dichiarazione di una relazione tra
 * coppie: una lettera, con un pedice di una cifra (x_{1}) oppure senza
 * (index 0). */
typedef struct {
    int letter, index;
} PartName;

/* 17t. Ritorna il posto del nome (letter, index) tra i count di part[], o -1. */
static int part_find(const PartName *part, int count, int letter, long long index) {
    for (int i = 0; i < count; i++)
        if (part[i].letter == letter && part[i].index == index) return i;
    return -1;
}

/* 17t-1. Legge un nome: lettera [ '_' cifra | '_' '{' cifra '}' ]. */
static PartName parse_part_name(void) {
    PartName name = {token.ch, 0};
    if (token.kind != T_LETTER) { syntax("in a relation between pairs the components are letters, possibly with a one-digit subscript"); return name; }
    next_token();
    if (!is_char('_')) return name;
    next_token();
    int braces = is_char('{');
    if (braces) next_token();
    if (token.kind != T_NUM || token.digits != 1 || token.value < 1) syntax("in a relation between pairs the subscript of a component is a digit");
    name.index = (int)token.value;
    next_token();
    if (braces) expect_char('}', "} is missing");
    return name;
}

/* 17t. Legge l'insieme di una coppia, pairs oppure '(' pairs ')', e ne mette
 * le due componenti in side[0] e side[1]. */
static void parse_pair_side(NumberSet *side) {
    int open = token.kind == T_OPEN;
    if (open) next_token();
    parse_pairs(side);
    if (open && token.kind == T_CLOSE) next_token();
    else if (open) syntax("the closing parenthesis is missing");
}

/* 17t-1. Aggiunge alla bozza il testo [start, end) in cui ogni nome part[i],
 * per i < count, è sostituito dalla lettera to[i]. Come draft_rewrite(): il
 * testo è diviso in token dallo stesso lettore, e tra le graffe di
 * \mathbb{} e \begin{} nulla cambia; un nome con un pedice sono i token
 * della lettera, del trattino basso e della cifra, con o senza graffe. */
static void draft_rename(const char *start, const char *end, const PartName *part, const int *to, int count) {
    size_t length = (size_t)(end - start);
    char *copy = arena_alloc(length + 1);
    if (!copy) return;
    memcpy(copy, start, length);
    copy[length] = 0;

    Detour detour = detour_begin(copy);
    const char *copied = copy;
    int verbatim = 0;
    while (token.kind != T_END) {
        const char *first = token.start;
        int found = -1;
        if (is_command("mathbb") || is_command("begin") || is_command("end")) verbatim = 1;
        else if (is_char('}')) verbatim = 0;

        /* Una lettera, forse con un pedice: se il nome non è tra quelli da
         * cambiare, il lettore torna sulla lettera. */
        if (!verbatim && token.kind == T_LETTER) {
            ParserState here = parser_save();
            const char *here_consumed = consumed;
            int letter = token.ch;
            long long index = 0;
            next_token();
            if (is_char('_')) {
                next_token();
                int braces = is_char('{');
                if (braces) next_token();
                index = token.kind == T_NUM && token.digits == 1 ? token.value : -1;
                if (index >= 0) next_token();
                if (braces && index >= 0 && is_char('}')) next_token();
                else if (braces) index = -1;
            }
            found = part_find(part, count, letter, index);
            if (found < 0) { parser_restore(here); consumed = here_consumed; }
        }
        if (found < 0) {
            next_token();
            draft_add(copied, consumed);
        } else {
            char written[2] = {(char)to[found], 0};
            draft_add(copied, first);
            draft_word(written);
        }
        copied = consumed;
    }
    detour_end(detour);
}

/* 17t-1. Ritorna 1 se l'espressione b è a con ogni nome part[i] scritto con
 * la lettera to[i]: in a quel nome è una variabile (senza pedice) o una
 * lettera con il pedice di una cifra, in b la variabile to[i]. Tutto il
 * resto deve essere uguale, e le lettere to[] non devono comparire altrove. */
static int node_parts_renamed(const Node *a, const Node *b, const PartName *part, const int *to, int count) {
    if (!a || !b) return a == b;
    int found = -1;
    if (a->kind == N_SEQ && a->a && a->a->kind == N_NUM) found = part_find(part, count, a->name, a->a->value);
    else if (a->kind == N_VAR) found = part_find(part, count, a->name, 0);
    if (found >= 0) return b->kind == N_VAR && b->name == to[found];
    for (int i = 0; i < count; i++)
        if (b->kind == N_VAR && b->name == to[i]) return 0;
    return a->kind == b->kind && a->value == b->value && a->op == b->op && a->name == b->name && node_parts_renamed(a->a, b->a, part, to, count) &&
           node_parts_renamed(a->b, b->b, part, to, count) && node_parts_renamed(a->c, b->c, part, to, count);
}

/* 17t-1. Come node_parts_renamed(), per due condizioni con la stessa forma. */
static int formula_parts_renamed(const Formula *a, const Formula *b, const PartName *part, const int *to, int count) {
    if (!a || !b) return a == b;
    return a->kind == b->kind && a->swapped == b->swapped && a->variable == b->variable && numbers_equal(&a->numbers, &b->numbers) &&
           node_parts_renamed(a->left, b->left, part, to, count) && node_parts_renamed(a->right, b->right, part, to, count) &&
           formula_parts_renamed(a->a, b->a, part, to, count) && formula_parts_renamed(a->b, b->b, part, to, count);
}

static void bound_letters(const Formula *f, PairSet *set);

/* 17t-1. Legge il resto della dichiarazione di una relazione tra coppie,
 * dopo "R = \{(": ((x_{1}, y_{1}), (x_{2}, y_{2})) \in P \mid c\}, con P
 * l'insieme delle coppie di coppie, scritto (A \times B)^{2} o (A \times B)
 * \times (C \times D) (e A^{2} per A \times A). Completa *set, con il nome e
 * width già scritti, e lo registra in pair_sets[]. start è l'inizio della
 * dichiarazione. */
static Formula *logic_pairs_of_pairs(PairSet *set, const char *start) {
    static const char shape[] = "a relation between pairs is written R = \\{((x_{1}, y_{1}), (x_{2}, y_{2})) \\in (A \\times B)^{2} \\mid "
                                "...\\}, and between complex numbers R = \\{(a + ib, c + id) \\in A^{2} \\mid ...\\}";
    PartName part[4];

    /* Le quattro componenti: il token corrente è la seconda parentesi, o la
     * lettera della parte reale di un numero complesso (17t-4). */
    for (int i = 0; i < 2 && !syntax_error; i++) {
        if (set->complex) {
            part[2 * i] = parse_part_name();
            if (is_char('+')) next_token(); else syntax(shape);
            if (token.kind == T_LETTER && token.ch == 'i') next_token(); else syntax(shape);
            part[2 * i + 1] = parse_part_name();
        } else {
            if (token.kind == T_OPEN) next_token(); else syntax(shape);
            part[2 * i] = parse_part_name();
            expect_char(',', shape);
            part[2 * i + 1] = parse_part_name();
            if (token.kind == T_CLOSE) next_token(); else syntax(shape);
        }
        if (i == 0) expect_char(',', shape);
    }
    if (token.kind == T_CLOSE) next_token(); else syntax(shape);
    if (is_command("in")) next_token(); else syntax(shape);

    /* L'insieme: un quadrato di coppie, oppure il prodotto di due; di
     * numeri complessi, quello di un insieme dichiarato (17t-4). */
    for (int side = 0; side < 2 && !syntax_error; side++) {
        if (set->complex) {
            const ComplexSet *complex = token.kind == T_LETTER ? complex_set_find(token.ch) : NULL;
            if (complex) next_token(); else syntax(shape);
            if (complex) set->numbers[2 * side] = set->numbers[2 * side + 1] = complex->part;
        } else {
            parse_pair_side(set->numbers + 2 * side);
        }
        if (side == 1) break;
        if (is_char('^')) {
            parse_square();
            set->numbers[2] = set->numbers[0];
            set->numbers[3] = set->numbers[1];
            break;
        }
        if (is_command("times")) next_token(); else syntax(shape);
    }
    if (is_command("mid") || is_char(':')) next_token(); else syntax(shape);
    if (scope_count) syntax("a relation is declared among the hypotheses, outside the quantifiers");
    else if (pair_set_find(set->name) || map_find(set->name)) syntax("the same letter is declared twice");
    else if (pair_set_count == MAX_PAIR_SETS) syntax("too many relations declared in a statement");
    for (int i = 0; i < 4; i++)
        if (part_find(part, i, part[i].letter, part[i].index) >= 0) syntax("the components of a relation between pairs must have different names");
    if (syntax_error) return logic_nothing(start);

    /* La regola, letta una volta com'è scritta: per sapere dove finisce, e
     * per il controllo della riscrittura. */
    const char *from = token.start;
    const Formula *written = logic_formula();
    const char *to = consumed;
    expect_char(ESCAPED + '}', "\\} is missing");
    if (syntax_error) return logic_nothing(start);

    /* Lettere nuove per le componenti, e la regola riscritta con loro, letta
     * con le quattro lettere in vista. */
    for (int i = 0; i < 4; i++) set->letter[i] = fresh_letter();
    draft_length = 0;
    draft_rename(from, to, part, set->letter, 4);
    char *text = arena_alloc(draft_length + 1);
    if (!text || syntax_error) return logic_nothing(start);
    memcpy(text, draft, draft_length);
    text[draft_length] = 0;
    Detour detour = detour_begin(text);
    for (int i = 0; i < 4; i++) if (!scope_push((Bound){set->letter[i], &set->numbers[i]})) break;
    set->condition = logic_formula();
    scope_count = 0;
    if (token.kind != T_END) syntax("unexpected text after an expanded definition");
    detour_end(detour);
    set->start = text;
    set->end = text + draft_length;

    /* Il controllo della riscrittura (17t-1). */
    if (!syntax_error && !formula_parts_renamed(written, set->condition, part, set->letter, 4))
        syntax("the rewriting of the components of a relation between pairs, rechecked, does not give the same formula");
    bound_letters(set->condition, set);
    if (!syntax_error) pair_sets[pair_set_count++] = *set;
    return formula_node(F_MAP, NULL, NULL, start);
}

/* 17t-4. Ritorna 1 se dopo il token corrente viene un +: la lettera è la
 * parte reale di un numero complesso a + ib. Il lettore resta dov'era. */
static int plus_follows(void) {
    ParserState here = parser_save();
    const char *here_consumed = consumed;
    next_token();
    int plus = is_char('+');
    parser_restore(here);
    consumed = here_consumed;
    return plus;
}

/* 17t-4. Legge ciò che segue "A = \{" nella dichiarazione di un insieme di
 * numeri complessi, A = \{a + ib \mid a, b \in S\}, e lo registra in
 * complex_sets[]: per il lettore A è S \times S, e un suo elemento è la
 * coppia della parte reale e del coefficiente di i. name è la lettera A e
 * start l'inizio della dichiarazione. Le due lettere dopo la barra devono
 * essere quelle del numero, nello stesso ordine. */
static Formula *logic_complex_set(int name, const char *start) {
    static const char shape[] = "a set of complex numbers is written A = \\{a + ib \\mid a, b \\in S\\}, with S a numeric set";
    int letter[2] = {token.ch, 0};
    next_token();
    if (is_char('+')) next_token(); else syntax(shape);
    if (token.kind == T_LETTER && token.ch == 'i') next_token(); else syntax(shape);
    if (token.kind == T_LETTER) { letter[1] = token.ch; next_token(); } else syntax(shape);
    if (is_command("mid") || is_char(':')) next_token(); else syntax(shape);
    for (int i = 0; i < 2 && !syntax_error; i++) {
        if (token.kind != T_LETTER || token.ch != letter[i]) syntax(shape);
        next_token();
        if (i == 0) expect_char(',', shape);
    }
    if (is_command("in")) next_token(); else syntax(shape);
    NumberSet part = parse_numbers();
    expect_char(ESCAPED + '}', "\\} is missing");
    if (letter[0] == letter[1] || letter[0] == 'i') syntax(shape);
    else if (scope_count) syntax("a set is declared among the hypotheses, outside the quantifiers");
    else if (pair_set_find(name) || map_find(name) || complex_set_find(name)) syntax("the same letter is declared twice");
    else if (complex_set_count == MAX_PAIR_SETS) syntax("too many sets of complex numbers declared in a statement");
    if (!syntax_error) complex_sets[complex_set_count++] = (ComplexSet){name, part};
    return formula_node(F_MAP, NULL, NULL, start);
}

/* 17i. Una relazione data da una regola: legge ciò che segue "R = \{" nella
 * dichiarazione R = \{(x, y) \in A \times B \mid c\} e registra R in
 * pair_sets[]. name è la lettera R e start l'inizio della dichiarazione.
 *
 * La condizione c viene letta anche qui, una volta, con x e y visibili: per
 * sapere dove finisce il suo testo, quali lettere lega, e perché
 * pair_sets_check() possa poi controllare che non contenga altre lettere. Le
 * dimostrazioni non useranno quest'albero ma una copia svolta per ogni
 * (s, t) \in R. */
static Formula *logic_pair_set(int name, const char *start) {
    PairSet set;
    memset(&set, 0, sizeof set);
    set.name = name;
    set.width = 1;

    /* (x, y) \in A \times B, e la barra; con una seconda parentesi, una
     * relazione tra coppie (17t). */
    if (token.kind == T_LETTER && plus_follows()) return logic_complex_set(name, start);
    if (token.kind == T_OPEN) next_token(); else syntax("a relation given by a rule is written R = \\{(x, y) \\in A \\times B \\mid ...\\}");
    if (token.kind == T_OPEN || (token.kind == T_LETTER && plus_follows())) {
        set.width = 2;
        set.complex = token.kind == T_LETTER;
        return logic_pairs_of_pairs(&set, start);
    }
    static const char components[] = "the two components of the pair, in a relation given by a rule, must be two letters, or two pairs of letters "
                                     "(17t): complex numbers written a + ib are not handled";
    for (int i = 0; i < 2 && !syntax_error; i++) {
        if (token.kind != T_LETTER) { syntax(components); break; }
        set.letter[i] = token.ch;
        next_token();
        if (i == 0) expect_char(',', components);
    }
    if (token.kind == T_CLOSE) next_token(); else syntax(components);
    if (is_command("in")) next_token(); else syntax("in R = \\{(x, y) \\in A \\times B \\mid ...\\} \\in is missing");
    parse_pairs(set.numbers);
    if (is_command("mid") || is_char(':')) next_token(); else syntax("in R = \\{(x, y) \\in A \\times B \\mid ...\\} \\mid is missing");

    /* Una dichiarazione sta fuori dai quantificatori: la sua regola non può
     * dipendere da una lettera che cambia. */
    if (scope_count) syntax("a relation is declared among the hypotheses, outside the quantifiers");
    else if (set.letter[0] == set.letter[1]) syntax("the two components of the pair must be two different letters");
    else if (pair_set_find(name) || map_find(name)) syntax("the same letter is declared twice");
    else if (pair_set_count == MAX_PAIR_SETS) syntax("too many relations declared in a statement");

    /* La condizione, con le due lettere visibili. */
    set.start = token.start;
    for (int i = 0; i < 2 && !syntax_error; i++) if (!scope_push((Bound){set.letter[i], &set.numbers[i]})) break;
    set.condition = logic_formula();
    scope_count = 0;
    set.end = consumed;
    expect_char(ESCAPED + '}', "\\} is missing");
    bound_letters(set.condition, &set);
    if (!syntax_error) pair_sets[pair_set_count++] = set;
    return formula_node(F_MAP, NULL, NULL, start);
}

/* Ritorna 1 se l'espressione node è fatta solo di numeri e operazioni: è un
 * numero scritto per esteso, come -\frac{1}{2}. */
static int node_is_numeral(const Node *node) {
    if (!node) return 1;
    if (node->kind == N_NUM) return 1;
    if (node->kind != N_NEG && node->kind != N_ADD && node->kind != N_SUB && node->kind != N_MUL && node->kind != N_DIV) return 0;
    return node_is_numeral(node->a) && node_is_numeral(node->b);
}

/* Ritorna 1 se "argument appartiene a numbers" è vero per come l'enunciato è
 * scritto, senza bisogno di dimostrarlo: argument è una variabile che varia
 * in quell'insieme o in una sua parte, oppure un numero che vi appartiene.
 * Se è una variabile che varia proprio in quell'insieme mette la lettera in
 * *letter, altrimenti 0.
 *
 * Una lettera di un quantificatore senza insieme (17m), che ancora non sa
 * dove varia, lo impara qui: il suo insieme diventa numbers. È l'unico punto
 * in cui il lettore scrive nell'insieme di una variabile già in vista, e per
 * questo toglie il const al puntatore di `scope`. */
static int member_is_plain(const Node *argument, const NumberSet *numbers, int *letter) {
    Num value;
    *letter = 0;
    if (argument->kind == N_VAR) {
        const Bound *variable = scope_find(argument->name);
        if (!variable) return 0;
        if (!variable->numbers->start) *(NumberSet *)variable->numbers = *numbers;
        if (numbers_equal(variable->numbers, numbers)) *letter = argument->name;
        return numbers_subset(variable->numbers, numbers);
    }
    return node_is_numeral(argument) && rat_number(eval(argument), &value) && frac_is_zero(value.im) && numbers_contain(numbers, value.re);
}

/* IL CONTROLLO DELLO SVOLGIMENTO (17j)
 *
 * Svolgere "(s, t) \in R" vuol dire riscrivere un testo: la regola di R con
 * gli argomenti al posto delle due lettere. Se la riscrittura sbaglia, il
 * programma dimostra un altro enunciato, e ogni controllo successivo lo
 * conferma, perché controlla l'enunciato riscritto. È già successo: una
 * lettera dentro \mathbb{Z} era stata presa per una variabile.
 *
 * Per questo lo svolgimento si rifà in un secondo modo, che non passa dal
 * testo: nell'albero della regola, letta una volta sola quando R è stata
 * dichiarata, si mettono gli alberi degli argomenti al posto delle due
 * lettere (formula_substitute()), e il risultato deve essere la stessa formula
 * che il lettore ha ricavato dal testo riscritto. "La stessa" a meno dei
 * nomi delle lettere legate (formula_alike()): se nella regola c'è
 * un'altra relazione, svolta anche lei, i suoi quantificatori hanno ricevuto
 * lettere nuove diverse nelle due letture. Le due strade hanno in comune
 * solo il lettore: nell'albero non ci sono né parentesi da aggiungere né
 * lettere da riconoscere dentro un comando.
 */

/* Ritorna una copia dell'espressione node in cui ogni variabile from[i], per
 * i < count, è sostituita dall'albero to[i]. L'indice di una somma che è una
 * delle from[i] prende il nome della variabile to[i]: è il modo di
 * rinominare una lettera legata. Gli alberi to[i] non vengono copiati: gli
 * alberi non si modificano mai. */
static Node *node_substitute(const Node *node, const int *from, const Node *const *to, int count) {
    if (!node) return NULL;
    for (int i = 0; i < count && node->kind == N_VAR; i++)
        if (node->name == from[i]) return (Node *)to[i];
    Node *copy = node_new(node->kind, node_substitute(node->a, from, to, count), node_substitute(node->b, from, to, count));
    copy->c = node_substitute(node->c, from, to, count);
    copy->value = node->value;
    copy->op = node->op;
    copy->name = node->name;
    for (int i = 0; i < count && node->kind == N_BIGOP; i++)
        if (node->name == from[i] && to[i]->kind == N_VAR) copy->name = to[i]->name;
    return copy;
}

/* Ritorna una copia della formula f con la stessa sostituzione di
 * node_substitute() in ogni sua espressione; la lettera di un quantificatore
 * che è una delle from[i] prende il nome della variabile to[i]. Tutto il
 * resto della formula (il testo da cui viene, l'insieme di un
 * quantificatore) passa alla copia com'è. Serve anche al motore, per
 * mettere un numero al posto di un parametro (18t). */
static Formula *formula_substitute(const Formula *f, const int *from, const Node *const *to, int count) {
    if (!f) return NULL;
    Formula *a = formula_substitute(f->a, from, to, count), *b = formula_substitute(f->b, from, to, count);
    Formula *copy = formula_node(f->kind, a, b, f->start);
    *copy = *f;
    copy->a = a;
    copy->b = b;
    copy->left = node_substitute(f->left, from, to, count);
    copy->right = node_substitute(f->right, from, to, count);
    for (int i = 0; i < count; i++)
        if (f->variable == from[i] && to[i]->kind == N_VAR) copy->variable = to[i]->name;
    return copy;
}

/* Una corrispondenza di nomi legati, usata solo per l'alfa-equivalenza:
 * first e il nome nel primo albero, second nel secondo. Le celle sono
 * possedute dalla pila dinamica del confronto, non dagli alberi. */
typedef struct { int first, second; } AlikeName;
static AlikeName *alike_names;
static size_t alike_capacity;
static int alike_count;

/* Aggiunge un livello alla corrispondenza delle variabili legate. */
static int alike_push(int first, int second) {
    if (!work_reserve((void **)&alike_names, &alike_capacity, (size_t)alike_count + 1, sizeof *alike_names)) return 0;
    alike_names[alike_count++] = (AlikeName){first, second};
    return 1;
}

/* Ritorna 1 se le due espressioni sono la stessa a meno dei nomi delle
 * lettere legate: una variabile legata nell'una deve essere legata nello
 * stesso punto nell'altra, una libera deve avere lo stesso nome. */
static int node_alike(const Node *a, const Node *b) {
    if (!a || !b) return a == b;
    if (a->kind != b->kind || a->value != b->value || a->op != b->op) return 0;
    if (a->kind == N_VAR) {
        for (int i = alike_count - 1; i >= 0; i--)
            if (alike_names[i].first == a->name || alike_names[i].second == b->name) return alike_names[i].first == a->name && alike_names[i].second == b->name;
        return a->name == b->name;
    }
    if (a->kind != N_BIGOP) return a->name == b->name && node_alike(a->a, b->a) && node_alike(a->b, b->b) && node_alike(a->c, b->c);

    /* Una somma: gli estremi stanno fuori dal suo indice, il termine dentro. */
    if (!node_alike(a->a, b->a) || !node_alike(a->b, b->b) || !alike_push(a->name, b->name)) return 0;
    int same = node_alike(a->c, b->c);
    alike_count--;
    return same;
}

static int formula_alike(const Formula *a, const Formula *b);

/* Ritorna 1 se le due formule hanno la stessa forma in cima e parti che
 * formula_alike() trova uguali. */
static int formula_alike_here(const Formula *a, const Formula *b) {
    if (!a || !b) return a == b;
    int binder = a->kind == F_FORALL || a->kind == F_EXISTS || a->kind == F_SOLVE;
    if (a->kind != b->kind || a->swapped != b->swapped || !node_alike(a->left, b->left) || !node_alike(a->right, b->right)) return 0;
    if ((binder || a->kind == F_IN) && !numbers_equal(&a->numbers, &b->numbers)) return 0;
    if (!binder) return formula_alike(a->a, b->a) && formula_alike(a->b, b->b);
    if (!alike_push(a->variable, b->variable)) return 0;
    int same = formula_alike(a->a, b->a);
    alike_count--;
    return same;
}

/* Ritorna 1 se f è fatta solo di appartenenze a un insieme numerico. */
static int only_memberships(const Formula *f) {
    return f->kind == F_IN || (f->kind == F_AND && only_memberships(f->a) && only_memberships(f->b));
}

/* Ritorna 1 se le due formule sono la stessa a meno dei nomi delle lettere
 * legate (vedi node_alike()); a è quella letta dal testo riscritto.
 *
 * In a possono esserci, davanti a un pezzo, delle appartenenze che in b
 * mancano. Capita quando la regola di una relazione nomina un'altra
 * relazione: (y, x) \in R, letta dove x e y sono lettere del loro insieme,
 * non ha bisogno di dire che vi appartengono; riletta con 2a al posto di x
 * lo dice. Quelle appartenenze le aggiunge lo svolgimento della relazione
 * interna, che ha il suo controllo. */
static int formula_alike(const Formula *a, const Formula *b) {
    if (formula_alike_here(a, b)) return 1;
    return a && a->kind == F_AND && only_memberships(a->a) && formula_alike(a->b, b);
}

/* 17j. Prova a leggere "(s, t) \in R" oppure "(s, t) \notin R", con R una
 * relazione dichiarata; il token corrente è la parentesi aperta. Ritorna la
 * condizione svolta, o NULL se ciò che segue non ha questa forma: allora il
 * lettore va rimesso dov'era da chi chiama.
 *
 * Svolgere vuol dire scrivere la definizione di R con s e t al posto delle
 * sue due lettere:
 *
 *     s \in A \land t \in B \land (c con s al posto di x e t al posto di y)
 *
 * Le prime due parti si omettono quando sono vere per come l'enunciato è
 * scritto (member_is_plain()). Nel testo di c ogni argomento va tra
 * parentesi, a meno che sia una lettera sola: con y^{2} e t = a + 1 si deve
 * leggere (a + 1)^{2}. E ogni lettera che c lega prende un nome nuovo, mai
 * usato nell'enunciato: se c è \exists k\ (y = kx) e l'argomento s contiene
 * una k, quella k non deve finire sotto il quantificatore di c. */
static Formula *logic_member(const char *start) {
    const Node *argument[2];
    const char *from[2], *to[2];

    /* I due argomenti, il segno di appartenenza, la relazione. */
    next_token();
    for (int i = 0; i < 2; i++) {
        from[i] = token.start;
        argument[i] = parse_expr();
        to[i] = consumed;
        if (syntax_error || (i == 0 ? !is_char(',') : token.kind != T_CLOSE)) return NULL;
        next_token();
    }
    int negative = is_command("notin");
    if (!negative && !is_command("in")) return NULL;
    next_token();
    const PairSet *set = token.kind == T_LETTER ? pair_set_find(token.ch) : NULL;
    if (!set || set->width != 1) return NULL;
    next_token();

    /* Che cosa va al posto di ogni lettera della regola: gli argomenti al
     * posto delle due componenti, lettere nuove al posto di quelle legate. */
    int letter[2 + MAX_RENAMED], count = 0;
    const char *replacement[2 + MAX_RENAMED];
    for (int i = 0; i < 2; i++) {
        int length = (int)(to[i] - from[i]), alone = argument[i]->kind == N_VAR && length == 1;
        char *text = arena_alloc((size_t)length + 3);
        if (!text) return logic_nothing(start);
        snprintf(text, (size_t)length + 3, alone ? "%.*s" : "(%.*s)", length, from[i]);
        letter[count] = set->letter[i];
        replacement[count++] = text;
    }
    for (int i = 0; i < set->bounds; i++) {
        char *text = arena_alloc(2);
        if (!text) return logic_nothing(start);
        text[0] = (char)fresh_letter();
        text[1] = 0;
        letter[count] = set->bound[i];
        replacement[count++] = text;
    }

    /* Il testo svolto, e la sua lettura. */
    int plain[2], variable[2];
    draft_length = 0;
    for (int i = 0; i < 2; i++) {
        plain[i] = member_is_plain(argument[i], &set->numbers[i], &variable[i]);
        if (plain[i]) continue;
        draft_word(replacement[i]);
        draft_word(" \\in ");
        draft_add(set->numbers[i].start, set->numbers[i].end);
        draft_word(" \\land ");
    }
    draft_word("(");
    draft_rewrite(set->start, set->end, letter, replacement, count);
    draft_word(")");
    Formula *atom = unfold();

    /* Il controllo dello svolgimento, sull'albero. Ciò che il testo
     * riscritto ha dato, tolte le appartenenze messe davanti, deve essere
     * la regola con gli argomenti al posto delle due lettere e, al posto
     * di ogni lettera legata, la lettera nuova che ha ricevuto. */
    const Node *tree[2 + MAX_RENAMED] = {argument[0], argument[1]};
    for (int i = 2; i < count; i++) {
        Node *renamed = node_new(N_VAR, NULL, NULL);
        renamed->name = (unsigned char)replacement[i][0];
        tree[i] = renamed;
    }
    const Formula *core = plain[0] && plain[1] ? atom : atom->kind == F_AND ? atom->b : NULL;
    alike_count = 0;
    if (!syntax_error && (!core || !formula_alike(core, formula_substitute(set->condition, letter, tree, count))))
        syntax("the expansion of a relation, redone in a second way, does not give the same formula");

    /* Chi afferma l'appartenenza afferma che le lettere scritte da sole
     * stanno nel loro insieme: lo si annota per 17m. */
    for (int i = 0; i < 2; i++)
        if (plain[i] && variable[i] && guard_count < MAX_GUARDS) guards[guard_count++] = (Guard){atom, variable[i]};
    return negative ? formula_node(F_NOT, atom, NULL, start) : atom;
}

/* 17t-2. Una lettera che sta per una coppia di numeri, e le sue componenti.
 * Si riconosce dal quantificatore: bound è l'insieme della sua variabile in
 * scope[], che per una coppia resta vuoto (start NULL), e identifica il
 * quantificatore finché è in vista. Le componenti sono lettere nuove. */
typedef struct {
    int letter;              /* la lettera della coppia */
    const NumberSet *bound;  /* l'insieme della sua variabile in scope[] */
    int part[2];             /* le lettere delle due componenti */
    NumberSet numbers[2];    /* i loro insiemi */
    int complex;             /* 17t-4: 1 se la coppia è un numero complesso */
} PairVariable;

/* Le lettere che stanno per una coppia, dei quantificatori in vista: le
 * aggiunge chi legge un quantificatore su un insieme di coppie, o chi legge
 * un'appartenenza a una relazione tra coppie, e le toglie il quantificatore
 * quando finisce la sua condizione. */
static PairVariable pair_variables[MAX_PAIR_VARIABLES];
static int pair_variable_count;

/* Tutte le coppie dell'enunciato in corso, anche quelle uscite di vista:
 * servono al motore per scrivere un controesempio come x = (0, 1) invece che
 * con le lettere delle componenti (describe_choices()). */
static PairVariable pairs_seen[2 * MAX_PAIR_VARIABLES];
static int pairs_seen_count;

/* 17t-2. Ritorna la coppia di lettera letter del quantificatore il cui
 * insieme è bound, o NULL. */
static PairVariable *pair_variable_find(int letter, const NumberSet *bound) {
    for (int i = pair_variable_count - 1; i >= 0; i--)
        if (pair_variables[i].letter == letter && pair_variables[i].bound == bound) return &pair_variables[i];
    return NULL;
}

/* 17t-2. Aggiunge la coppia di lettera letter, del quantificatore con
 * insieme bound, con le componenti in side[0] e side[1], un numero
 * complesso se complex; ritorna NULL se non c'è posto. */
static PairVariable *pair_variable_add(int letter, const NumberSet *bound, const NumberSet *side, int complex) {
    if (pair_variable_count == MAX_PAIR_VARIABLES) return NULL;
    PairVariable *v = &pair_variables[pair_variable_count++];
    v->letter = letter;
    v->bound = bound;
    v->part[0] = fresh_letter();
    v->part[1] = fresh_letter();
    v->numbers[0] = side[0];
    v->numbers[1] = side[1];
    v->complex = complex;
    if (pairs_seen_count < 2 * MAX_PAIR_VARIABLES) pairs_seen[pairs_seen_count++] = *v;
    return v;
}

/* 17t-3. La coppia per cui sta la lettera letter, scritta da sola al posto
 * di una coppia di side[0] \times side[1]. Se la lettera è di un
 * quantificatore senza insieme che non lo ha ancora imparato (17m), diventa
 * ora una coppia di quell'insieme. Ritorna NULL se la lettera non è in vista
 * o se è già un numero. */
static PairVariable *pair_variable_for(int letter, const NumberSet *side, int complex) {
    const Bound *variable = scope_find(letter);
    if (!variable || !variable->numbers) return NULL;
    PairVariable *v = pair_variable_find(letter, variable->numbers);
    if (v || variable->numbers->start) return v;
    return pair_variable_add(letter, variable->numbers, side, complex);
}

/* 17t-2. La coppia per cui sta la lettera letter, se è la lettera di un
 * quantificatore su un insieme di coppie in vista in questo punto della
 * lettura; altrimenti NULL. */
static const PairVariable *pair_in_scope(int letter) {
    const Bound *variable = scope_find(letter);
    return variable && variable->numbers ? pair_variable_find(letter, variable->numbers) : NULL;
}

/* Come si sono lette le lettere di coppie dell'enunciato in corso, da
 * riportare accanto al verdetto: "y = (a, b)", "z = c + id". La scrive
 * pairs_note_write(). */
static char pairs_note[200];

/* Scrive in pairs_note le coppie dell'enunciato appena letto, da
 * pairs_seen[]; la lascia vuota se non ce ne sono. Va chiamata prima di
 * leggere un altro enunciato, che svuota pairs_seen[]. */
static void pairs_note_write(void) {
    size_t used = 0;
    pairs_note[0] = 0;
    for (int i = 0; i < pairs_seen_count; i++) {
        const PairVariable *v = &pairs_seen[i];
        int n = snprintf(pairs_note + used, sizeof pairs_note - used, v->complex ? "%s%c = %c + i%c" : "%s%c = (%c, %c)", used ? ", " : "",
                         v->letter, v->part[0], v->part[1]);
        if (n < 0 || (size_t)n >= sizeof pairs_note - used) { pairs_note[used] = 0; break; }
        used += (size_t)n;
    }
}

/* 17t-3. Prova a leggere "((s_1, s_2), (t_1, t_2)) \in R", o con \notin,
 * con R una relazione tra coppie; al posto di una coppia ci può essere la
 * lettera di una coppia (17t-2). Il token corrente è la parentesi aperta.
 * Ritorna la condizione svolta, o NULL se ciò che segue non ha questa
 * forma: allora il lettore va rimesso dov'era da chi chiama.
 *
 * Lo svolgimento è quello di 17j, con quattro argomenti: le componenti al
 * posto delle quattro lettere della regola, lettere nuove al posto di
 * quelle legate, e davanti le appartenenze delle componenti che non stanno
 * nel loro insieme per come l'enunciato è scritto. Il controllo, come in
 * 17j, rifà la sostituzione sull'albero della regola. */
static Formula *logic_pair_member(const char *start) {
    const Node *argument[4];
    const char *from[4], *to[4];
    int alone[2] = {0, 0};

    /* Le due coppie: tra parentesi, o una lettera ciascuna. */
    next_token();
    for (int i = 0; i < 2; i++) {
        if (token.kind == T_LETTER) {
            alone[i] = token.ch;
            next_token();
        } else if (token.kind == T_OPEN) {
            next_token();
            for (int k = 0; k < 2; k++) {
                from[2 * i + k] = token.start;
                argument[2 * i + k] = parse_expr();
                to[2 * i + k] = consumed;
                if (syntax_error || (k == 0 ? !is_char(',') : token.kind != T_CLOSE)) return NULL;
                next_token();
            }
        } else {
            return NULL;
        }
        if (syntax_error || (i == 0 ? !is_char(',') : token.kind != T_CLOSE)) return NULL;
        next_token();
    }
    int negative = is_command("notin");
    if (!negative && !is_command("in")) return NULL;
    next_token();
    const PairSet *set = token.kind == T_LETTER ? pair_set_find(token.ch) : NULL;
    if (!set || set->width != 2) return NULL;
    next_token();

    /* Una coppia scritta con la sua lettera: le sue componenti, che stanno
     * nel loro insieme se quello della relazione lo contiene. */
    int letter[4 + MAX_RENAMED], count = 0, plain[4] = {0};
    const char *replacement[4 + MAX_RENAMED];
    for (int i = 0; i < 2; i++) {
        if (!alone[i]) continue;
        PairVariable *v = pair_variable_for(alone[i], &set->numbers[2 * i], set->complex);
        if (!v) {
            syntax("a letter written in place of a pair must vary among the pairs, and not also be used as a number");
            return logic_nothing(start);
        }
        for (int k = 0; k < 2; k++) {
            Node *component = node_new(N_VAR, NULL, NULL);
            component->name = v->part[k];
            argument[2 * i + k] = component;
            plain[2 * i + k] = numbers_subset(&v->numbers[k], &set->numbers[2 * i + k]);
        }
    }

    /* Che cosa va al posto di ogni lettera della regola, come in 17j. */
    for (int i = 0; i < 4; i++) {
        int length = alone[i / 2] ? 1 : (int)(to[i] - from[i]);
        char *text = arena_alloc((size_t)length + 3);
        if (!text) return logic_nothing(start);
        if (alone[i / 2]) snprintf(text, 2, "%c", argument[i]->name);
        else snprintf(text, (size_t)length + 3, argument[i]->kind == N_VAR && length == 1 ? "%.*s" : "(%.*s)", length, from[i]);
        letter[count] = set->letter[i];
        replacement[count++] = text;
    }
    for (int i = 0; i < set->bounds; i++) {
        char *text = arena_alloc(2);
        if (!text) return logic_nothing(start);
        text[0] = (char)fresh_letter();
        text[1] = 0;
        letter[count] = set->bound[i];
        replacement[count++] = text;
    }

    /* Il testo svolto, e la sua lettura. */
    draft_length = 0;
    for (int i = 0; i < 4; i++) {
        int variable;
        if (!alone[i / 2]) plain[i] = member_is_plain(argument[i], &set->numbers[i], &variable);
        if (plain[i]) continue;
        draft_word(replacement[i]);
        draft_word(" \\in ");
        draft_add(set->numbers[i].start, set->numbers[i].end);
        draft_word(" \\land ");
    }
    draft_word("(");
    draft_rewrite(set->start, set->end, letter, replacement, count);
    draft_word(")");
    Formula *atom = unfold();

    /* Il controllo dello svolgimento, sull'albero, come in 17j. */
    const Node *tree[4 + MAX_RENAMED] = {argument[0], argument[1], argument[2], argument[3]};
    for (int i = 4; i < count; i++) {
        Node *renamed = node_new(N_VAR, NULL, NULL);
        renamed->name = (unsigned char)replacement[i][0];
        tree[i] = renamed;
    }
    int all_plain = plain[0] && plain[1] && plain[2] && plain[3];
    const Formula *core = all_plain ? atom : atom->kind == F_AND ? atom->b : NULL;
    alike_count = 0;
    if (!syntax_error && (!core || !formula_alike(core, formula_substitute(set->condition, letter, tree, count))))
        syntax("the expansion of a relation, redone in a second way, does not give the same formula");

    /* Chi afferma l'appartenenza afferma che la lettera di una coppia
     * scritta da sola sta tra le coppie della relazione: lo si annota per
     * 17m. */
    for (int i = 0; i < 2; i++)
        if (alone[i] && guard_count < MAX_GUARDS) guards[guard_count++] = (Guard){atom, alone[i]};
    return negative ? formula_node(F_NOT, atom, NULL, start) : atom;
}

/* 17l. \exists! y \in A\ P, "esiste un solo y in A tale che P"; il token
 * corrente è il punto esclamativo. Ritorna la definizione svolta:
 *
 *     \exists y \in A\ ((P) \land \forall z \in A\ ((P con z al posto di y) \implies z = y))
 *
 * con z una lettera nuova. P viene letta prima una volta, per sapere dove
 * finisce il suo testo e per avere l'albero con cui ricontrollare lo
 * svolgimento. */
static Formula *logic_unique(const char *start) {
    next_token();
    int name = token.ch;
    if (token.kind != T_LETTER) syntax("after \\exists! a letter, \\in and a numeric set are needed");
    next_token();
    if (is_command("in")) next_token(); else syntax("after \\exists! a letter, \\in and a numeric set are needed");
    NumberSet numbers = parse_numbers();

    /* Dove comincia e dove finisce P. */
    const char *from = token.start;
    int outer = scope_count;
    scope_push((Bound){name, &numbers});
    const Formula *condition = logic_unary();
    scope_count = outer;
    const char *to = consumed;
    if (syntax_error) return logic_nothing(start);

    /* Il testo svolto. */
    char written[2] = {(char)name, 0}, other[2] = {(char)fresh_letter(), 0};
    const char *const replacement[1] = {other};
    draft_length = 0;
    draft_word("\\exists ");
    draft_word(written);
    draft_word(" \\in ");
    draft_add(numbers.start, numbers.end);
    draft_word("\\ ((");
    draft_add(from, to);
    draft_word(") \\land \\forall ");
    draft_word(other);
    draft_word(" \\in ");
    draft_add(numbers.start, numbers.end);
    draft_word("\\ ((");
    draft_rewrite(from, to, &name, replacement, 1);
    draft_word(") \\implies ");
    draft_word(other);
    draft_word(" = ");
    draft_word(written);
    draft_word("))");
    Formula *whole = unfold();

    /* Il controllo dello svolgimento, come per le relazioni: nella formula
     * letta dal testo la prima copia di P deve essere P, e la seconda P con
     * la lettera nuova al posto di y, sostituita sull'albero. */
    Node *renamed = node_new(N_VAR, NULL, NULL);
    renamed->name = (unsigned char)other[0];
    const Node *const tree[1] = {renamed};
    const Formula *both = whole->kind == F_EXISTS ? whole->a : NULL, *every = both && both->kind == F_AND ? both->b : NULL;
    const Formula *step = every && every->kind == F_FORALL ? every->a : NULL;
    alike_count = 0;
    if (!syntax_error && (!step || step->kind != F_IMPLIES || !formula_alike(both->a, condition) ||
                          !formula_alike(step->a, formula_substitute(condition, &name, tree, 1))))
        syntax("the expansion of \\exists!, redone in a second way, does not give the same formula");
    return whole;
}

/* 17s. LE COPPIE COME VALORI
 *
 * f \colon \mathbb{Z} \to \mathbb{Z}^{2} con f(n) = (n + 1, n) è una coppia di
 * applicazioni tra numeri: una per componente. Il lettore le tiene così: f
 * dà la prima componente, e un'applicazione nascosta, che nell'enunciato non
 * ha nome (partner, component), dà la seconda. Una lettera che varia in un
 * insieme di coppie, \forall y \in \mathbb{Z}^{2}, è invece quella di 17t-2:
 * le sue due componenti sono due lettere nuove, ognuna con il suo
 * quantificatore (PairVariable). E un'uguaglianza tra coppie è la
 * congiunzione delle uguaglianze tra le componenti, "diverse" la
 * disgiunzione delle disuguaglianze: è la definizione di coppia ordinata,
 * (a, b) = (c, d) se e solo se a = c e b = d. Vale per le coppie di
 * applicazioni, per quelle scritte per esteso e per le lettere di 17t-2, anche
 * tra due lettere (17t-5). Il motore vede soltanto numeri.
 *
 * Il testo di un confronto tra componenti non c'è nell'enunciato: il lettore
 * lo scrive, con il pedice della componente, f(a)_{1} = f(b)_{1}, e con la
 * lettera della componente di una variabile di coppie, f(x)_{2} = b. Così la
 * dimostrazione scritta dice che cosa ha confrontato. Una coppia si confronta
 * solo con = e \neq, e solo con un'altra coppia.
 *
 * Why: prima dell'unione dei due lavori una lettera di coppie aveva due
 * letture, questa con la maiuscola come seconda componente e quella di
 * 17t-2. Resta la seconda, perché toglie la lettera della coppia
 * dall'albero: usata anche come numero, y + 1, resta senza quantificatore e
 * l'enunciato è respinto, mentre con la prima y avrebbe valso la sua prima
 * componente senza che l'enunciato lo dicesse.
 */

/* Se dopo l'insieme first c'è ^{2} o \times B, lo legge, mette in *second
 * l'insieme della seconda componente e ritorna 1: first era quello della
 * prima. Altrimenti ritorna 0 e non legge nulla. */
static int pairs_second(NumberSet *first, NumberSet *second) {
    /* \mathbb{C} è la coppia della parte reale e di quella immaginaria. */
    static const char *const reals_text = "\\mathbb{R}";
    if (first->complex) {
        first->complex = 0;
        first->start = reals_text;
        first->end = reals_text + strlen(reals_text);
        *second = *first;
        return 1;
    }
    if (is_command("times")) {
        next_token();
        *second = parse_side();
        return 1;
    }
    if (!square_follows()) return 0;
    parse_square();
    *second = *first;
    return 1;
}

/* Se l'espressione node vale una coppia, un'applicazione a valori in coppie
 * o una lettera che sta per una coppia (17t-2), mette le sue due componenti
 * in part[] e ritorna 1. */
static int pair_parts(Node *node, Node **part) {
    if (node->kind == N_VAR) {
        const PairVariable *pair = pair_in_scope(node->name);
        if (!pair) return 0;
        for (int k = 0; k < 2; k++) {
            part[k] = node_new(N_VAR, NULL, NULL);
            part[k]->name = pair->part[k];
        }
        return 1;
    }

    /* f(z), con f un'applicazione di \mathbb{C} e z una lettera che sta per un
     * numero complesso: i due argomenti sono le due componenti di z, la parte
     * reale e il coefficiente di i. */
    const Map *map = node->kind == N_APPLY ? map_find(node->name) : NULL;
    int complex_map = map && map->binary && map->name < OPERATION_NAMES;
    const PairVariable *argument = complex_map && !node->b && node->a->kind == N_VAR ? pair_in_scope(node->a->name) : NULL;
    if (argument && argument->complex) {
        for (int k = 0; k < 2; k++) {
            Node *letter = node_new(N_VAR, NULL, NULL);
            letter->name = argument->part[k];
            if (k) node->b = letter; else node->a = letter;
        }
    }

    /* Con un altro argomento non è una coppia: è la regola, f(a + ib) = E,
     * che legge complex_rule_read(). */
    if (complex_map && !node->b) return 0;
    int partner = map ? map->partner : 0;
    if (!partner) return 0;
    part[0] = node;
    part[1] = node_new(node->kind, node->a, node->b);
    part[1]->name = partner;
    return 1;
}

/* Scrive in *out, nell'arena, il testo della componente k (0 o 1) di un
 * membro di un confronto tra coppie: [from, to) è il testo del membro,
 * oppure, per una coppia scritta per esteso, della sua componente (explicit).
 * node è la componente, come l'ha data pair_parts(): per una lettera di
 * coppie (17t-2) è la lettera della componente, e il testo è quella. */
static void pair_side_text(char **out, size_t *length, const char *from, const char *to, const Node *node, int k, int explicit) {
    char piece[160];
    int n;
    if (explicit) n = snprintf(piece, sizeof piece, "%.*s", (int)(to - from), from);
    else if (node->kind == N_VAR) n = snprintf(piece, sizeof piece, "%c", node->name);
    else n = snprintf(piece, sizeof piece, "%.*s_{%d}", (int)(to - from), from, k + 1);
    if (n < 0 || (size_t)n >= sizeof piece || *length + (size_t)n + 8 > 400) { syntax("component of a pair too long"); return; }
    memcpy(*out + *length, piece, (size_t)n);
    *length += (size_t)n;
}

/* 17s. Legge "= destra" o "\neq destra" dopo il membro sinistro di un
 * confronto, che vale una coppia: left[] sono le sue componenti, e il suo
 * testo va da start a left_end. La destra è una coppia scritta per esteso,
 * (e_1, e_2), o un'altra espressione che vale una coppia. Ritorna la
 * congiunzione delle uguaglianze tra le componenti, o la disgiunzione delle
 * disuguaglianze. */
static Formula *pair_comparison(const char *start, const char *left_end, Node **left) {
    int equal = is_char('=');
    Node *right[2] = {NULL, NULL};
    const char *span[2][2] = {{NULL, NULL}, {NULL, NULL}};
    int explicit = 0;
    next_token();

    /* (e_1, e_2): se dopo la prima espressione non c'è la virgola, la
     * parentesi era di un'espressione, e si rilegge. */
    if (token.kind == T_OPEN) {
        ParserState before = parser_save();
        next_token();
        span[0][0] = token.start;
        right[0] = parse_expr();
        span[0][1] = consumed;
        if (!syntax_error && is_char(',')) {
            next_token();
            span[1][0] = token.start;
            right[1] = parse_expr();
            span[1][1] = consumed;
            if (token.kind == T_CLOSE) { next_token(); explicit = 1; }
            else syntax("the closing parenthesis is missing");
        }
        if (!explicit && !syntax_error) parser_restore(before);
        else if (!explicit) return logic_nothing(start);
    }
    const char *right_start = token.start;
    if (!explicit) {
        Node *whole = parse_expr();
        if (!syntax_error && !pair_parts(whole, right)) syntax("a pair is compared only with another pair");
        span[0][1] = span[1][1] = consumed;
    }
    if (syntax_error) return logic_nothing(start);

    /* Le due componenti, ciascuna con il suo testo. */
    Formula *part[2];
    for (int k = 0; k < 2; k++) {
        char *text = arena_alloc(400);
        size_t length = 0;
        if (!text) return logic_nothing(start);
        pair_side_text(&text, &length, start, left_end, left[k], k, 0);
        const char *relation = equal ? " = " : " \\neq ";
        memcpy(text + length, relation, strlen(relation));
        length += strlen(relation);
        if (explicit) pair_side_text(&text, &length, span[k][0], span[k][1], right[k], k, 1);
        else pair_side_text(&text, &length, right_start, span[0][1], right[k], k, 0);
        text[length] = 0;
        part[k] = formula_node(equal ? F_EQUAL : F_DISTINCT, NULL, NULL, NULL);
        part[k]->left = left[k];
        part[k]->right = right[k];
        part[k]->start = text;
        part[k]->end = text + length;
    }
    return formula_node(equal ? F_AND : F_OR, part[0], part[1], start);
}

/* 17s. LE ITERATE
 *
 * f^{1} = f e \forall n \in \mathbb{N}\ (f^{n + 1} = f \circ f^{n}), tra le
 * ipotesi, definiscono le iterate di f: f^{n} è f composta con se stessa n
 * volte. Il lettore legge le due ipotesi come una dichiarazione (F_MAP), con
 * gli esponenti nei membri: left quello a sinistra, right quello dentro la
 * composizione (NULL per f^{c} = f); swapped vale 1, perché le si distingua
 * dalla dichiarazione di un'applicazione. Le registra poi read_definitions()
 * nell'applicazione. Nella tesi f^{n}(x) è l'iterata calcolata in x: un
 * N_APPLY con l'esponente in c. Il motore la tratta come il termine di una
 * successione definita per ricorrenza (26c).
 */

/* Legge "= f" oppure "= f \circ f^{e'}" dopo f^{e}, con f l'applicazione di
 * nome name ed e = times, e ritorna la dichiarazione F_MAP descritta sopra,
 * il cui testo comincia in start. */
static Formula *logic_iterate(int name, Node *times, const char *start) {
    Node *inner = NULL;
    next_token();
    if (token.kind != T_LETTER || token.ch != name) syntax("after f^{n} = f is needed, or f \\circ f^{m}");
    next_token();
    if (!syntax_error && is_command("circ")) {
        next_token();
        if (token.kind != T_LETTER || token.ch != name) syntax("after f \\circ the same map is needed, f^{m}");
        next_token();
        if (!is_char('^')) syntax("after f \\circ an iterate of f is needed, f^{m}");
        next_token();
        inner = parse_group();
    }
    Formula *node = formula_node(F_MAP, NULL, NULL, start);
    node->variable = name;
    node->left = times;
    node->right = inner;
    node->swapped = 1;
    return node;
}

/* Prepara la lettura dell'enunciato il cui testo comincia in text: nessuna
 * relazione dichiarata, nessuna variabile in vista, e in letter_taken le
 * lettere che il testo usa. Il lettore resta dov'era. */
static void unfolding_reset(const char *text) {
    pair_set_count = guard_count = scope_count = pair_variable_count = pairs_seen_count = complex_set_count = 0;
    unfolded = 0;
    memset(letter_taken, 0, sizeof letter_taken);

    /* Un errore incontrato qui lo ritroverà la lettura vera, nel punto in
     * cui lo riporterà con più precisione: non va conservato. */
    ParserState here = parser_save();
    const char *here_consumed = consumed;
    cursor = text;
    fresh_reserved_count=0;
    for (next_token();token.kind!=T_END;next_token()) if (token.kind==T_LETTER) {
        int letter=token.ch;
        letter_taken[letter&127]=1;

        /* 17p. Una lettera può stare per una coppia, x \in S \times T, e
         * allora le sue componenti si chiamano x_{1} e x_{2} (pair_make())
         * anche se il testo non le scrive: sono nomi dell'enunciato come gli
         * altri. Senza riservarli, un nome sintetico d_{1} nato dentro
         * \forall d \in S \times S prendeva il posto della prima componente
         * nel certificato, che allora parlava di un altro enunciato. */
        if (!fresh_reserve_name(letter,0) || !fresh_reserve_name(letter,1) || !fresh_reserve_name(letter,2)) break;
        ParserState look=parser_save();const char *kept=consumed;
        next_token();
        if (is_char('_')) {
            next_token();if (is_char('{')) next_token();
            if (token.kind==T_NUM && token.value>=0 && token.value<=INT_MAX)
                fresh_reserve_name(letter,token.value?(int)token.value:ZERO_INDEX);
        }
        parser_restore(look);consumed=kept;
    }
    parser_restore(here);
    consumed = here_consumed;

    /* Il deposito non cambia mentre si generano nomi; qsort e deduplica
     * rendono la prova di non cattura logaritmica nella lunghezza del testo. */
    if (fresh_reserved_count>1) qsort(fresh_reserved,fresh_reserved_count,sizeof *fresh_reserved,fresh_order);
    size_t count=0;
    for (size_t i=0;i<fresh_reserved_count;i++)
        if (!count || fresh_order(&fresh_reserved[i],&fresh_reserved[count-1])) fresh_reserved[count++]=fresh_reserved[i];
    fresh_reserved_count=count;fresh_used=0;
}

/* unary: vedi la grammatica in testa al capitolo. */
static Formula *logic_unary(void) {
    const char *start = token.start;

    /* 17a. Negazione. */
    if (is_command("lnot") || is_command("neg")) {
        next_token();
        Formula *inner = logic_unary();
        return formula_node(F_NOT, inner, NULL, start);
    }

    /* 17l. "Esiste un solo": si distingue da "esiste" al token dopo. */
    if (is_command("exists")) {
        ParserState before = parser_save();
        next_token();
        if (is_char('!')) return logic_unique(start);
        parser_restore(before);
    }

    /* 17b. Quantificatore: le lettere, l'insieme, la condizione. */
    if (is_command("forall") || is_command("exists")) {
        FormulaKind kind = is_command("forall") ? F_FORALL : F_EXISTS;
        int *name = NULL, names = 0;
        size_t name_capacity = 0;
        do {
            next_token();  /* supera il quantificatore, poi ogni virgola */
            if (token.kind != T_LETTER) {
                syntax("after a quantifier letters separated by commas are needed");
                break;
            }
            if (!work_reserve((void **)&name, &name_capacity, (size_t)names + 1, sizeof *name)) {
                free(name); return formula_node(F_EQUAL, NULL, NULL, start);
            }
            name[names++] = token.ch;
            next_token();
        } while (is_char(','));

        /* L'insieme, lo stesso per tutte le lettere. Se manca (17m) ogni
         * lettera aspetta il suo: numbers[i].start resta NULL finché
         * un'appartenenza della condizione non glielo dà. */
        size_t number_count = names ? (size_t)names : 1;
        NumberSet *numbers = arena_alloc(number_count * sizeof *numbers);
        if (!numbers) { free(name); return formula_node(F_EQUAL, NULL, NULL, start); }
        memset(numbers, 0, number_count * sizeof *numbers);
        int stated = is_command("in") || !pair_set_count, first_pair = pair_variable_count;
        if (stated) {
            if (!is_command("in")) syntax("after the letters of a quantifier \\in and a numeric set are needed");
            next_token();

            /* 17t-2. Un insieme di coppie, A \times B o A^{2}, o (17t-4) un
             * insieme di numeri complessi dichiarato: ogni lettera sta per
             * una coppia, e il suo insieme in scope[] resta vuoto. */
            const ComplexSet *complex = token.kind == T_LETTER ? complex_set_find(token.ch) : NULL;
            ParserState here = parser_save();
            const char *here_consumed = consumed;
            complex_wanted = 1;
            if (complex) next_token(); else numbers[0] = parse_numbers();
            complex_wanted = 0;

            /* 17s. \mathbb{C}: ogni lettera sta per un numero complesso, la
             * coppia di due reali, come per un insieme dichiarato (17t-4). */
            int complex_numbers = !complex && numbers[0].complex;
            if (!syntax_error && (complex || complex_numbers || square_follows() || is_command("times"))) {
                NumberSet side[2];
                if (complex) {
                    side[0] = side[1] = complex->part;
                } else if (complex_numbers) {
                    pairs_second(&numbers[0], &side[1]);
                    side[0] = numbers[0];
                } else {
                    parser_restore(here);
                    consumed = here_consumed;
                    parse_pairs(side);
                }
                memset(numbers, 0, number_count * sizeof *numbers);
                for (int i = 0; i < names; i++)
                    if (!pair_variable_add(name[i], &numbers[i], side, complex || complex_numbers)) syntax("too many letters standing for a pair");
            }
            for (int i = 1; i < names && numbers[0].start; i++) numbers[i] = numbers[0];
        }

        /* La condizione, letta con le lettere in vista. */
        int outer = scope_count;
        for (int i = 0; i < names; i++) if (!scope_push((Bound){name[i], &numbers[i]})) break;
        Formula *node = logic_unary();
        scope_count = outer;

        /* 17m. Senza insieme, il quantificatore ha senso solo se la
         * condizione obbliga ogni lettera a stare nell'insieme che ha
         * ricevuto: per un "per ogni" deve farlo la negazione della
         * condizione, perché è lì che la lettera potrebbe stare fuori. Così
         * anche per una lettera che è diventata una coppia (17t-2), che però
         * non deve essere stata usata anche come numero. */
        for (int i = 0; i < names && !syntax_error; i++) {
            const PairVariable *pair = pair_variable_find(name[i], &numbers[i]);
            if (pair && numbers[i].start) syntax("a letter is used both as a pair and as a number");
            else if (!stated && ((!numbers[i].start && !pair) || !imposes_membership(node, kind == F_FORALL, name[i])))
                syntax("a quantifier without a set is allowed only if the condition forces the letter to be in a set, by membership in a declared relation");
        }

        /* \forall a, b è \forall a \forall b: un nodo per lettera, costruiti
         * dall'ultima lettera alla prima. Una coppia (17t-2) ha un nodo per
         * componente, e il primo ricorda la lettera della coppia. */
        for (int i = names - 1; i >= 0; i--) {
            const PairVariable *pair = pair_variable_find(name[i], &numbers[i]);
            for (int k = pair ? 1 : 0; k >= 0; k--) {
                node = formula_node(kind, node, NULL, start);
                node->variable = pair ? pair->part[k] : name[i];
                node->numbers = pair ? pair->numbers[k] : numbers[i];
                node->pair = pair && k == 0 ? name[i] : 0;
                node->complex = pair && k == 0 && pair->complex;
            }
        }

        /* Le coppie di questo quantificatore escono di vista; quelle dei
         * quantificatori più esterni, nate leggendo questa condizione,
         * restano. */
        int kept = first_pair;
        for (int i = first_pair; i < pair_variable_count; i++) {
            int own = 0;
            for (int j = 0; j < names; j++) own = own || pair_variables[i].bound == &numbers[j];
            if (!own) pair_variables[kept++] = pair_variables[i];
        }
        pair_variable_count = kept;
        free(name);
        return node;
    }

    /* 17g. Sistema: \begin{cases} c \\ c ... \end{cases} è la congiunzione
     * delle sue righe. Si legge prima l'apertura, poi le righe, poi la
     * chiusura, che ha la stessa forma dell'apertura. */
    if (is_command("begin")) {
        Formula *node = NULL;
        for (int closing = 0; closing < 2 && !syntax_error; closing++) {
            if (!is_command(closing ? "end" : "begin")) { syntax("malformed system \\begin{cases} ... \\end{cases}"); break; }
            next_token();
            expect_char('{', "after \\begin and \\end {cases} is needed");
            for (const char *word = "cases"; *word && !syntax_error; word++) {
                if (token.kind != T_LETTER || token.ch != *word) syntax("of \\begin{...} only cases is recognized");
                next_token();
            }
            expect_char('}', "after \\begin and \\end {cases} is needed");
            if (closing) break;
            node = logic_formula();
            while (!syntax_error && is_char(ESCAPED + '\\')) {
                next_token();
                if (is_command("end")) break;
                node = formula_node(F_AND, node, logic_formula(), start);
            }
        }
        if (node) return node;
        node = formula_node(F_EQUAL, NULL, NULL, start);
        node->left = node->right = node_num(0);
        return node;
    }

    /* 17c. Dichiarazione di un'applicazione, o di un'operazione binaria: al
     * posto della lettera c'è allora un simbolo, e il dominio è un insieme di
     * coppie. Si distingue da un confronto che comincia con una lettera solo
     * al token dopo, \colon: si guarda avanti e, se non c'è, si torna
     * indietro. */
    int symbol = operation_name();
    if (token.kind == T_LETTER || symbol) {
        ParserState before = parser_save();
        int name = symbol ? symbol : token.ch;
        next_token();
        if (is_command("colon")) {
            NumberSet domain[2];
            next_token();
            complex_wanted = !symbol;
            if (symbol) parse_pairs(domain); else domain[0] = domain[1] = parse_numbers();
            complex_wanted = 0;

            /* 17s. Un'applicazione di \mathbb{C} ha per argomento una coppia di
             * reali, ed è di due argomenti, come un'operazione; le altre di
             * due argomenti non sono trattate. */
            int complex_domain = !symbol && domain[0].complex;
            if (!symbol && !syntax_error && pairs_second(&domain[0], &domain[1]) && !complex_domain)
                syntax("a map of two arguments, f \\colon A \\times B \\to C, is not handled: only operations written with "
                       "a symbol, x \\ast y, and maps of \\mathbb{C} are read");
            if (is_command("to") || is_command("rightarrow") || is_command("longrightarrow")) next_token();
            else syntax("in a declaration f \\colon A \\to B, \\to is missing");
            complex_wanted = !symbol;
            NumberSet codomain = parse_numbers(), second;
            complex_wanted = 0;

            /* 17s. A valori in coppie: due applicazioni, una per componente. */
            int paired = !symbol && pairs_second(&codomain, &second);
            if (map_find(name) || pair_set_find(name)) syntax("the same map is declared twice");
            else if (map_count + 1 + paired > MAX_MAPS) syntax("too many maps declared in a statement");
            else if (!syntax_error) {
                int binary = symbol != 0 || complex_domain;
                maps[map_count++] = (Map){name, domain[0], codomain, 0, NULL, binary, domain[1], 0, 0, {{0}}, paired ? PAIR_NAMES + name : 0, 0, 0, 0, 0};
                if (paired) maps[map_count++] = (Map){PAIR_NAMES + name, domain[0], second, 0, NULL, binary, domain[1], 0, 0, {{0}}, 0, 2, 0, 0, 0};
            }
            return formula_node(F_MAP, NULL, NULL, start);
        }

        /* 17s. La definizione delle iterate: f^{c} = f, oppure f^{e} = f \circ
         * f^{e'}. Un esponente seguito da una parentesi è invece l'iterata
         * calcolata in un punto, un'espressione: si torna indietro. */
        if (!symbol && map_find(name) && is_char('^')) {
            next_token();
            Node *times = parse_group();
            if (!syntax_error && is_char('=')) return logic_iterate(name, times, start);
        }

        /* 17i. Una relazione data da una regola: lettera, uguale, \{. */
        if (!symbol && is_char('=')) {
            next_token();
            if (is_char(ESCAPED + '{')) {
                next_token();
                return logic_pair_set(name, start);
            }
        }
        parser_restore(before);
    }

    /* 17j. Appartenenza a una relazione dichiarata: una coppia tra parentesi.
     * Se non lo è si torna indietro, e la parentesi apre un'espressione o
     * una formula (17d, 17e). */
    if (token.kind == T_OPEN && pair_set_count) {
        ParserState before = parser_save();
        Formula *member = logic_member(start);
        if (member) return member;
        parser_restore(before);

        /* 17t-3. Oppure a una relazione tra coppie. */
        member = logic_pair_member(start);
        if (member) return member;
        parser_restore(before);
    }

    /* 17d. Confronto tra due espressioni. Anche un confronto può cominciare
     * con una parentesi, come (n + 1)^{2} = 4, quindi prima si prova a leggere
     * un'espressione seguita da = o \neq; se non riesce, si torna indietro e
     * la parentesi deve aprire una formula (17e). */
    ParserState before = parser_save();
    Node *left = parse_expr();
    const char *problem = syntax_error;
    Formula *chain = NULL;

    /* 17s. Un confronto tra coppie: componente per componente. Anche tra due
     * lettere che stanno per coppie (17t-5). */
    Node *pair[2];
    if (!syntax_error && pair_parts(left, pair) && (is_char('=') || is_command("neq") || is_command("ne")))
        return pair_comparison(start, consumed, pair);

    /* 17s. "a, b \in A" è "a \in A \land b \in A": lettere separate da
     * virgole, poi l'appartenenza, che si legge una volta e vale per tutte. */
    if (!syntax_error && left->kind == N_VAR && is_char(',')) {
        int *letters = NULL, count = 0;
        size_t letter_capacity = 0;
        if (!work_reserve((void **)&letters, &letter_capacity, 1, sizeof *letters)) return logic_nothing(start);
        letters[count++] = left->name;
        while (is_char(',')) {
            next_token();
            if (token.kind != T_LETTER) break;
            if (!work_reserve((void **)&letters, &letter_capacity, (size_t)count + 1, sizeof *letters)) {
                free(letters); return logic_nothing(start);
            }
            letters[count++] = token.ch;
            next_token();
        }
        if (!is_command("in")) { syntax("after letters separated by commas \\in and a numeric set are needed"); free(letters); return logic_nothing(start); }
        next_token();
        NumberSet numbers = parse_numbers();
        Formula *all = NULL;
        for (int i = 0; i < count; i++) {
            Formula *node = formula_node(F_IN, NULL, NULL, start);
            node->left = node_new(N_VAR, NULL, NULL);
            node->left->name = letters[i];
            node->numbers = numbers;
            all = all ? formula_node(F_AND, all, node, start) : node;
        }
        free(letters);
        return all;
    }

    /* 17k. Appartenenza a un insieme numerico: non una catena di confronti
     * ma una condizione a sé, che il motore stabilisce con la regola 18e.
     * Con \notin il nodo è lo stesso, e `swapped` ricorda la negazione. */
    if (!syntax_error && (is_command("in") || is_command("notin"))) {
        int negative = is_command("notin");
        next_token();
        NumberSet numbers = parse_numbers();
        Formula *node = formula_node(F_IN, NULL, NULL, start);
        node->left = left;
        node->numbers = numbers;
        node->swapped = negative;
        return node;
    }

    /* 17n. Divisibilità e congruenza. a \equiv b \pmod{m} è "m divide
     * a - b": il nodo della differenza nasce qui. */
    if (!syntax_error && (is_command("mid") || is_command("nmid") || is_command("equiv"))) {
        int congruence = is_command("equiv"), negative = is_command("nmid");
        next_token();
        Node *right = parse_expr(), *divisor = left;
        if (congruence) {
            if (is_command("pmod")) next_token(); else syntax("after a \\equiv b the modulus is needed, written \\pmod{m}");
            divisor = parse_group();
            right = node_new(N_SUB, left, right);
        }
        Formula *node = formula_node(F_DIVIDES, NULL, NULL, start);
        node->left = divisor;
        node->right = right;
        node->swapped = negative;
        return node;
    }
    while (!syntax_error) {
        /* La relazione: =, \neq, <, >, \le, \ge. Le ultime due coppie sono
         * la stessa cosa a membri scambiati. */
        int greater = is_char('>') || is_command("ge") || is_command("geq");
        int strict = is_char('<') || is_char('>'), loose = is_command("le") || is_command("leq") || is_command("ge") || is_command("geq");
        int equal = is_char('='), distinct = is_command("neq") || is_command("ne");
        if (!equal && !distinct && !strict && !loose) break;
        next_token();
        Node *right = parse_expr();
        Formula *node = formula_node(equal ? F_EQUAL : distinct ? F_DISTINCT : strict ? F_LESS : F_LESS_EQ, NULL, NULL, start);
        node->left = greater ? right : left;
        node->right = greater ? left : right;
        node->swapped = greater;

        /* Una catena come a < b \le c dice a < b e b \le c. */
        chain = chain ? formula_node(F_AND, chain, node, start) : node;
        left = right;
    }
    if (chain) return chain;
    parser_restore(before);

    /* 17e. Formula tra parentesi. */
    if (token.kind == T_OPEN) {
        next_token();
        Formula *inner = logic_formula();
        if (token.kind == T_CLOSE) next_token(); else syntax("the closing parenthesis is missing");
        return inner;
    }

    /* 17f. Nient'altro è una condizione. Se l'espressione era illeggibile si
     * riporta quell'errore, che è il più preciso. */
    syntax(problem ? problem : "after an expression a relation is needed: =, \\neq, <, >, \\le, \\ge");
    Formula *nothing = formula_node(F_EQUAL, NULL, NULL, start);
    nothing->left = nothing->right = node_num(0);
    return nothing;
}

/* conjunction := unary { \land unary } */
static Formula *logic_conjunction(void) {
    const char *start = token.start;
    Formula *node = logic_unary();
    while (is_command("land") || is_command("wedge")) {
        next_token();
        Formula *right = logic_unary();
        node = formula_node(F_AND, node, right, start);
    }
    return node;
}

/* disjunction := conjunction { \lor conjunction } */
static Formula *logic_disjunction(void) {
    const char *start = token.start;
    Formula *node = logic_conjunction();
    while (is_command("lor") || is_command("vee")) {
        next_token();
        Formula *right = logic_conjunction();
        node = formula_node(F_OR, node, right, start);
    }
    return node;
}

/* implication := disjunction [ \implies implication ]
 *
 * Associa a destra, come per gli insiemi (capitolo 14). */
static Formula *logic_implication(void) {
    const char *start = token.start;
    Formula *node = logic_disjunction();
    if (is_command("implies") || is_command("Rightarrow") || is_command("Longrightarrow")) {
        next_token();
        Formula *right = logic_implication();
        node = formula_node(F_IMPLIES, node, right, start);
    }
    return node;
}

/* formula := implication { \iff implication } */
static Formula *logic_formula(void) {
    const char *start = token.start;
    Formula *node = logic_implication();
    while (is_command("iff") || is_command("Leftrightarrow") || is_command("Longleftrightarrow")) {
        next_token();
        Formula *right = logic_implication();
        node = formula_node(F_IFF, node, right, start);
    }
    return node;
}

/* 17h. statement := formula
 *                  | [ \forall lettera \in insieme ] \{ lettera \in insieme (\mid | :) formula \}
 *
 * La seconda forma è l'insieme delle soluzioni di una condizione, come
 * \{x \in \mathbb{R} \mid \frac{x - 2}{x + 3} \ge 0\}. Chi la scrive non
 * afferma nulla: chiede per quali valori la condizione vale, e la risposta è
 * un verdetto RISOLTO. Per questo sta solo in cima: dentro una formula una
 * \{ resta un errore di sintassi.
 *
 * Con un "per ogni" davanti è la richiesta con un parametro, quella degli
 * esercizi "risolvi al variare di a": l'albero è il quantificatore con la
 * richiesta come condizione. Di quantificatori ce ne può stare uno solo, e
 * senza parentesi attorno alla richiesta. */
static Formula *logic_statement(void) {
    const char *start = token.start;
    unfolding_reset(start);

    /* La richiesta con un parametro si distingue da un enunciato che comincia
     * con lo stesso quantificatore solo dopo l'insieme, dalla \{: si guarda
     * avanti e, se non c'è, si torna indietro, come in 17c e 17d. Trovata la
     * \{, la richiesta la legge questa stessa funzione. */
    if (is_command("forall")) {
        ParserState before = parser_save();
        next_token();
        int name = token.ch, letter = token.kind == T_LETTER;
        next_token();
        if (letter && is_command("in")) {
            next_token();
            NumberSet numbers = parse_numbers();
            if (!syntax_error && is_char(ESCAPED + '{')) {
                Formula *node = formula_node(F_FORALL, logic_statement(), NULL, start);
                node->variable = name;
                node->numbers = numbers;
                return node;
            }
        }
        parser_restore(before);
    }
    if (!is_char(ESCAPED + '{')) return logic_formula();
    next_token();
    int name = token.ch;
    if (token.kind != T_LETTER) syntax("in \\{x \\in A \\mid ...\\} a letter is needed after \\{");
    next_token();
    if (!is_command("in")) syntax("in \\{x \\in A \\mid ...\\} after the letter \\in and a numeric set are needed");
    next_token();
    NumberSet numbers = parse_numbers();
    if (is_command("mid") || is_char(':')) next_token(); else syntax("in \\{x \\in A \\mid ...\\} \\mid is missing");
    Formula *node = formula_node(F_SOLVE, logic_formula(), NULL, start);
    node->variable = name;
    node->numbers = numbers;
    expect_char(ESCAPED + '}', "\\} is missing");
    return node;
}

/* Il maggior numero di quantificatori uno dentro l'altro incontrato da
 * formula_check() da quando è stato azzerato. Serve alla verifica sul
 * campione (capitolo 19) per decidere quanti valori provare. */
static int quantifier_depth;

/* Controlla che nell'espressione node ogni lettera abbia un significato;
 * altrimenti annota il motivo con fail().
 *
 * Sono ammesse tutte le espressioni del capitolo 9: le regole del capitolo 18
 * lavorano sui polinomi e lasciano stare ciò che non lo è, mentre l'induzione
 * (18n) e i conti con i numeri trattano anche somme, potenze e funzioni. Una
 * lettera deve essere una variabile quantificata, oppure l'indice di una
 * somma dentro il suo termine. Un'applicazione deve avere per argomento un
 * elemento del suo dominio (argument_in()): è questo a garantire che f(x) sia
 * definito ogni volta che compare, senza doverlo ridimostrare. */
static void term_check(const Node *node);

/* Ritorna 1 se l'espressione node, argomento di un'applicazione, appartiene
 * all'insieme domain per come è scritta. Tre casi, e in nessuno serve una
 * dimostrazione fatta qui:
 *
 *   - una variabile quantificata su quell'insieme, o su una sua parte;
 *   - un numero che vi appartiene;
 *   - il valore di un'applicazione (o di un'operazione) dichiarata con quel
 *     codominio, o con una sua parte: che i suoi valori ci stiano davvero lo
 *     dimostra, una volta per tutte, map_defined() (18m). È ciò che dà senso
 *     a f(g(x)) e a (a \ast b) \ast c.
 *
 * Ogni altra espressione viene respinta: per accettare f(x + 1) bisognerebbe
 * dimostrare che x + 1 sta nel dominio, nel punto in cui compare. */
static int argument_in(const Node *node, const NumberSet *domain) {
    Num value;
    if (node->kind == N_VAR) {
        const Bound *variable = scope_find(node->name);
        return variable && variable->numbers && numbers_subset(variable->numbers, domain);
    }
    if (node->kind == N_APPLY) {
        const Map *inner = map_find(node->name);
        term_check(node);
        return inner && numbers_subset(&inner->codomain, domain);
    }
    return node_is_numeral(node) && rat_number(eval(node), &value) && frac_is_zero(value.im) && numbers_contain(domain, value.re);
}

static void term_check(const Node *node) {
    if (!node || failure) return;
    switch (node->kind) {
    case N_NUM:
        return;
    case N_VAR:
        /* La lettera e, quando nessun quantificatore la lega, è il numero di
         * Nepero. Per le regole che lo trattano come una lettera qualsiasi
         * non cambia nulla: ciò che dimostrano vale per ogni valore, e ciò
         * che smentiscono è un polinomio a coefficienti razionali che non
         * si annulla, e in e non si annulla perché e è trascendente. */
        if (node->name != VAR_PI && node->name != 'e' && !scope_find(node->name)) fail("in statements with quantifiers every letter must be quantified");
        return;
    case N_APPLY: {
        const Map *map = map_find(node->name);
        if (node->c && map->iterates != 3) fail("an iterate f^{n} is used without its definition: f^{c} = f and f^{n+1} = f \\circ f^{n}");
        term_check(node->c);
        if (!map->body && !map->cases) fail("a map is used before the rule that defines it");
        else if (map->binary && !node->b) fail("a map of \\mathbb{C} is evaluated at a variable that ranges over \\mathbb{C}");
        else if (!argument_in(node->a, &map->domain) || (map->binary && !argument_in(node->b, &map->second)))
            fail("a map must be applied to an element of its domain: a variable that ranges over it, a number that belongs to it, or a value of a map that lands in it");
        return;
    }
    case N_BIGOP:
        /* L'indice vale solo nel termine, e non può chiamarsi come una
         * variabile già in uso: nelle regole una lettera è un atomo solo. */
        term_check(node->a);
        term_check(node->b);
        if (scope_find(node->name) || map_find(node->name)) { fail("the same letter has two meanings at the same point of the statement"); return; }
        if (!scope_push((Bound){node->name, NULL})) return;
        term_check(node->c);
        scope_count--;
        return;
    default:
        term_check(node->a);
        term_check(node->b);
    }
}

/* Ritorna 1 se l'espressione node è razionale: numeri, variabili, le quattro
 * operazioni, potenze con esponente intero non negativo scritto in cifre, e
 * applicazioni dichiarate (la cui regola è a sua volta razionale, vedi
 * read_definitions()).
 *
 * È il confine delle regole da 18a a 18h, che ragionano sui polinomi e per
 * cui "definito" vuol dire soltanto "nessun divisore è zero". Per un
 * logaritmo o una radice non basta: lì serve anche il segno di ciò su cui
 * operano, e quelle regole non lo controllano. */
static int term_is_rational(const Node *node) {
    if (!node) return 1;
    switch (node->kind) {
    case N_NUM:
        return 1;
    case N_APPLY:
        /* Gli argomenti: variabili, numeri o altre applicazioni. */
        return term_is_rational(node->a) && term_is_rational(node->b);
    case N_VAR:
        return node->name != VAR_PI;
    case N_NEG:
        return term_is_rational(node->a);
    case N_ADD: case N_SUB: case N_MUL: case N_DIV:
        return term_is_rational(node->a) && term_is_rational(node->b);
    case N_POW:
        return node->b->kind == N_NUM && term_is_rational(node->a);
    default:
        return 0;
    }
}

/* Controlla la condizione f, che non è un'ipotesi: ogni lettera quantificata
 * una volta sola, nessuna dichiarazione, espressioni ammesse da term_check().
 * Annota il primo problema con fail().
 *
 * Perché una lettera non può essere quantificata dentro se stessa. Nelle
 * regole del capitolo 18 una variabile è un atomo, e l'atomo è identificato
 * dalla lettera: due variabili diverse con la stessa lettera, visibili
 * insieme, diventerebbero la stessa. */
static void formula_check(const Formula *f) {
    switch (f->kind) {
    case F_EQUAL: case F_DISTINCT: case F_LESS: case F_LESS_EQ:
        term_check(f->left);
        term_check(f->right);
        return;
    case F_IN:
        if (f->numbers.complex) fail("\\mathbb{C} is read, as pairs of reals, only after a quantifier and in a declaration f \\colon A \\to B");
        term_check(f->left);
        return;
    case F_DIVIDES:
        term_check(f->left);
        term_check(f->right);
        return;
    case F_MAP:
        fail("a map, an operation or a relation can be declared only among the hypotheses");
        return;
    case F_FORALL: case F_EXISTS: case F_SOLVE:
        if (f->numbers.complex) { fail("\\mathbb{C} is read, as pairs of reals, only after a quantifier and in a declaration f \\colon A \\to B"); return; }
        if (scope_find(f->variable) || map_find(f->variable) || pair_set_find(f->variable)) { fail("the same letter has two meanings at the same point of the statement"); return; }
        if (!scope_push((Bound){f->variable, &f->numbers})) return;
        if (scope_count > quantifier_depth) quantifier_depth = scope_count;
        formula_check(f->a);
        scope_count--;
        return;
    default:
        formula_check(f->a);
        if (f->b) formula_check(f->b);
    }
}

/* 17s. DEFINIZIONI PER CASI E PARAMETRI
 *
 * Un'applicazione si definisce spesso per casi:
 *
 *     \forall n \in \mathbb{N}\ ((2 \mid n \implies f(n) = 2n)
 *                                \land (\lnot (2 \mid n) \implies f(n) = 5n))
 *
 * Ogni caso è un'implicazione "condizione implica f(n) = valore", e i casi
 * stanno in una congiunzione, sotto il "per ogni" del dominio. La condizione
 * parla della sola n (e dei parametri, più sotto): confronti (=, \neq, <,
 * \le, >, \ge), divisibilità (\mid, \nmid), appartenenze (\in, \notin) e
 * connettivi. Il valore è un'espressione razionale, come una regola sola.
 *
 * Il valore assoluto è una definizione per casi: |u| vale u dove u \ge 0, e
 * -u dove u < 0. Una regola con dei valori assoluti, come f(x) = 3x - |x|,
 * si legge quindi per casi: uno per ogni scelta dei segni, con la
 * condizione scritta dal lettore (u \ge 0 oppure u < 0 per ogni valore
 * assoluto) e il valore senza sbarre. Si comincia dal valore assoluto più
 * interno, il cui argomento non ne contiene altri: così anche la condizione
 * di quello che lo contiene, letta nel caso, è razionale. È una convenzione
 * di lettura, come le altre di questo file; il motore la ricontrolla sui
 * numeri, calcolando la regola com'è scritta accanto ai casi
 * (map_holds_on_sample()).
 *
 * Che i casi coprano il dominio, che dove si sovrappongono diano lo stesso
 * valore, e che il valore stia nel codominio non lo controlla il lettore:
 * lo dimostra il motore (18v-6), e se non ci riesce l'enunciato non è
 * dimostrato. Qui si controlla solo la forma.
 *
 * Un parametro. "k \in \mathbb{N}" tra le ipotesi, con k una lettera che
 * nessun quantificatore lega, dice che k è un elemento qualsiasi di
 * \mathbb{N}: le regole e la tesi possono nominarlo, e ciò che si dimostra
 * vale per ogni suo valore. Il lettore lo annota in statement_parameters[],
 * e lo mette tra le lettere visibili (scope) dovunque; il motore lo tratta
 * come una variabile generica introdotta prima di tutto il resto. Più
 * parametri si dichiarano anche insieme, "a, b \in \mathbb{Z}", che si legge
 * dove si legge un confronto ed è "a \in \mathbb{Z} \land b \in \mathbb{Z}".
 * Una lettera legata da un quantificatore della tesi con il nome di un
 * parametro è un'altra lettera, che dentro il quantificatore lo nasconde: il
 * lettore le dà un nome nuovo (parameters_unshadowed()), e il verdetto lo
 * dice.
 */

/* I parametri dichiarati dalle ipotesi dell'enunciato in corso, con
 * l'insieme in cui variano (che sta nel nodo dell'ipotesi). Chi legge un
 * enunciato deve azzerare il contatore, come map_count. */
static Bound statement_parameters[MAX_PARAMETERS];
static int statement_parameter_count;

/* Mette in scope, e solo lì, i parametri dell'enunciato: sono le lettere
 * visibili prima di ogni quantificatore. */
static void scope_parameters(void) {
    scope_count = 0;
    for (int i = 0; i < statement_parameter_count; i++) if (!scope_push(statement_parameters[i])) break;
}

/* Ritorna una nuova condizione di tipo kind, senza testo né componenti: la
 * crea il lettore per i casi dei valori assoluti. Il motore scrive le
 * condizioni dei casi con i valori del momento, non con il loro testo
 * (18v-1), quindi non ne serve uno. */
static Formula *condition_new(FormulaKind kind) {
    Formula *node = formula_node(kind, NULL, NULL, NULL);
    node->start = node->end = NULL;
    return node;
}

/* Ritorna una copia di tree in cui il nodo target è sostituito da by. Si
 * copia solo il cammino dalla radice a target: il resto è condiviso, perché
 * gli alberi non si modificano mai. */
static Node *node_replaced(Node *tree, const Node *target, Node *by) {
    if (!tree) return NULL;
    if (tree == target) return by;
    Node *a = node_replaced(tree->a, target, by), *b = node_replaced(tree->b, target, by), *c = node_replaced(tree->c, target, by);
    if (a == tree->a && b == tree->b && c == tree->c) return tree;
    Node *copy = node_new(tree->kind, a, b);
    copy->c = c;
    copy->value = tree->value;
    copy->name = tree->name;
    copy->op = tree->op;
    return copy;
}

/* Ritorna un valore assoluto di tree il cui argomento non ne contiene altri,
 * o NULL se tree non ne ha. */
static Node *abs_innermost(Node *tree) {
    if (!tree) return NULL;
    Node *inside = abs_innermost(tree->a);
    if (!inside) inside = abs_innermost(tree->b);
    if (!inside) inside = abs_innermost(tree->c);
    if (inside) return inside;
    return tree->kind == N_CALL && tree->op == FN_ABS ? tree : NULL;
}

/* Controlla la condizione c di un caso: confronti, divisibilità e
 * appartenenze tra espressioni razionali, legati da connettivi, con le sole
 * lettere in scope. Annota il problema con fail(). */
static void case_condition_check(const Formula *c) {
    switch (c->kind) {
    case F_AND: case F_OR:
        case_condition_check(c->a);
        case_condition_check(c->b);
        return;
    case F_NOT:
        case_condition_check(c->a);
        return;
    case F_EQUAL: case F_DISTINCT: case F_LESS: case F_LESS_EQ: case F_DIVIDES: case F_IN:
        term_check(c->left);
        term_check(c->right);
        if (!term_is_rational(c->left) || !term_is_rational(c->right))
            fail("the conditions of a definition by cases must compare rational expressions");
        return;
    default:
        fail("the condition of a case can contain only comparisons, divisibility, memberships and connectives");
    }
}

/* Aggiunge a map i casi di "se when, allora f(x) = value" (when NULL: sempre),
 * leggendo per casi i valori assoluti di value, dal più interno. Annota con
 * fail() un valore che non è razionale nemmeno senza le sbarre, o troppi
 * casi. */
static void case_add(Map *map, const Formula *when, Node *value) {
    Node *bars = abs_innermost(value);
    if (!bars) {
        if (!term_is_rational(value)) fail("the rule of a map must be a rational expression");
        else if (map->cases == MAX_MAP_CASES) fail("too many cases in the definition of a map");
        else map->piece[map->cases++] = (MapCase){when, value};
        return;
    }

    /* |u| = u dove u \ge 0, e -u dove u < 0: due casi, con la condizione
     * aggiunta a quella che c'era. */
    Node *u = bars->a;
    for (int negative = 0; negative < 2 && !failure; negative++) {
        Formula *sign = condition_new(negative ? F_LESS : F_LESS_EQ);
        sign->left = negative ? u : node_num(0);
        sign->right = negative ? node_num(0) : u;
        Formula *both = sign;
        if (when) {
            both = condition_new(F_AND);
            both->a = (Formula *)when;
            both->b = sign;
        }
        case_add(map, both, node_replaced(value, bars, negative ? node_new(N_NEG, u, NULL) : u));
    }
}

/* Legge un caso, o la congiunzione di casi `rule`, della definizione per
 * casi f, "\forall x \in A\ ((c_1 \implies f(x) = e_1) \land ...)", e lo
 * registra nell'applicazione *map. *map è NULL al primo caso, che dice di
 * quale applicazione si tratta; gli altri devono parlare della stessa.
 * Annota con fail() ogni scrittura diversa. */
static void cases_read(const Formula *f, const Formula *rule, Map **map) {
    /* Si scende nella congiunzione: prima tutti i casi della parte sinistra. */
    if (rule->kind == F_AND) {
        cases_read(f, rule->a, map);
        if (!failure) cases_read(f, rule->b, map);
        return;
    }

    /* Un caso: condizione, implica, f(x) = valore, con x la variabile del
     * "per ogni". */
    const Formula *equation = rule->kind == F_IMPLIES ? rule->b : NULL;
    const Node *applied = equation && equation->kind == F_EQUAL && equation->left->kind == N_APPLY ? equation->left : NULL;
    Map *named = applied ? map_find(applied->name) : NULL;
    if (!named || named->binary || applied->a->kind != N_VAR || applied->a->name != f->variable) {
        fail("in a definition by cases each case is \"condition \\implies f(x) = value\", with x the variable of the \"for all\"");
        return;
    }
    if (*map && named != *map) { fail("the cases of a definition must speak of the same map"); return; }
    if (!*map && (named->body || named->cases)) { fail("a map has two rules"); return; }
    *map = named;
    if (!numbers_equal(&f->numbers, &named->domain)) { fail("the rule of a map must hold on its whole domain"); return; }

    /* Condizione e valore possono nominare solo x e i parametri. */
    scope_parameters();
    if (scope_find(f->variable)) fail("the same letter has two meanings at the same point of the statement");
    if (!scope_push((Bound){f->variable, &f->numbers})) return;
    case_condition_check(rule->a);
    term_check(equation->right);
    scope_count = 0;
    if (failure) return;
    named->parameter = f->variable;
    case_add(named, rule->a, equation->right);
}

/* Se f è la dichiarazione di un parametro, "k \in A" con k una lettera, la
 * registra e ritorna 1. Una lettera dichiarata due volte, o che è già il
 * nome di un'applicazione, viene annotata con fail(). */
static int parameter_read(const Formula *f) {
    if (f->kind != F_IN || f->swapped || f->left->kind != N_VAR || f->left->name == VAR_PI) return 0;
    int name = f->left->name;
    for (int i = 0; i < statement_parameter_count; i++)
        if (statement_parameters[i].name == name) { fail("the same parameter is declared twice"); return 1; }
    if (map_find(name) || pair_set_find(name)) fail("the same letter has two meanings at the same point of the statement");
    else if (statement_parameter_count == MAX_PARAMETERS) fail("too many parameters declared in a statement");
    else statement_parameters[statement_parameter_count++] = (Bound){name, &f->numbers};
    return 1;
}

/* 17s. Una lettera legata che nasconde un parametro. Nella tesi
 *
 *     \forall a, b \in \mathbb{Z}\ (f(a) = f(b) \implies a = b) \iff a \neq 0
 *
 * con a e b parametri, le a e b del "per ogni" sono altre: dentro il
 * quantificatore la lettera legata nasconde il parametro, come sempre in
 * logica, e fuori resta il parametro. Il motore riconosce una variabile dalla
 * sua lettera, quindi la lettera legata si cambia: si riscrive il testo del
 * quantificatore con una lettera nuova al posto di quella (draft_rewrite(),
 * come per 17j) e lo si rilegge. La regola dell'applicazione, che nomina il
 * parametro, non sta in quel testo, e non cambia. */
/* Che cosa parameters_unshadowed() ha rinominato, da riportare accanto al
 * verdetto: "la k legata si chiama a". Vuoto se nulla. */
static char unshadowed_note[200];

/* Rinomina, in ogni quantificatore di f e dei suoi pezzi, le lettere legate
 * che hanno il nome di un parametro, come descritto sopra: il quantificatore
 * si riscrive con una lettera nuova e si rilegge, e *f prende il posto del
 * vecchio. Annota ogni cambio in unshadowed_note; un errore di lettura resta
 * in syntax_error. */
static void parameters_unshadowed(Formula *f) {
    if (!f || syntax_error) return;
    if ((f->kind == F_FORALL || f->kind == F_EXISTS || f->kind == F_SOLVE) && f->start && f->end) {
        int from[MAX_PARAMETERS], hidden = 0;
        char word[MAX_PARAMETERS][2];
        const char *to[MAX_PARAMETERS];
        for (const Formula *q = f; q && (q->kind == F_FORALL || q->kind == F_EXISTS || q->kind == F_SOLVE) && q->start == f->start; q = q->a)
            for (int i = 0; i < statement_parameter_count; i++)
                if (q->variable == statement_parameters[i].name && hidden < MAX_PARAMETERS) {
                    from[hidden] = q->variable;
                    word[hidden][0] = (char)fresh_letter();
                    word[hidden][1] = 0;
                    to[hidden] = word[hidden];
                    size_t used = strlen(unshadowed_note);
                    snprintf(unshadowed_note + used, sizeof unshadowed_note - used, "%sthe bound %c, which hides the parameter, is called %c",
                             used ? "; " : "", q->variable, word[hidden][0]);
                    hidden++;
                }
        if (hidden) {
            draft_length = 0;
            draft_rewrite(f->start, f->end, from, to, hidden);
            Formula *renamed = unfold();
            if (!syntax_error) *f = *renamed;
        }
    }
    parameters_unshadowed(f->a);
    parameters_unshadowed(f->b);
}

/* Registra i parametri dichiarati nella congiunzione di ipotesi f. Si fa
 * prima di leggere le regole, che possono nominarli in qualunque ordine. */
static void parameters_read(const Formula *f) {
    if (f->kind == F_AND) { parameters_read(f->a); parameters_read(f->b); return; }
    parameter_read(f);
}

/* Se f è una delle due ipotesi che definiscono le iterate (17s), f^{c} = f
 * oppure \forall n \in A\ (f^{n + 1} = f \circ f^{n}) con A gli interi da un
 * certo punto in su, la registra nell'applicazione e ritorna 1. Una scrittura
 * diversa viene annotata con fail(), e ritorna 1. */
static int iterates_read(const Formula *f) {
    const Formula *step = f->kind == F_FORALL && f->a->kind == F_MAP && f->a->swapped ? f->a : NULL;
    if (!step && (f->kind != F_MAP || !f->swapped)) return 0;
    Map *map = map_find(step ? step->variable : f->variable);
    Num c;

    /* f^{c} = f, con c un intero. */
    if (!step) {
        if (f->right || !node_is_numeral(f->left) || !rat_number(eval(f->left), &c) || !frac_is_int(c.re) || !frac_is_zero(c.im)) {
            fail("iterates are defined with f^{c} = f, c an integer, and f^{n+1} = f \\circ f^{n}");
            return 1;
        }
        map->iterates |= 1;
        map->iterate_from = frac_num(c.re);
        return 1;
    }

    /* f^{n+1} = f \circ f^{n}, per ogni n intero da un estremo in su. */
    const Node *up = step->left, *inner = step->right;
    int n = f->variable;
    int plus_one = up && up->kind == N_ADD &&
                   ((up->a->kind == N_VAR && up->a->name == n && up->b->kind == N_NUM && up->b->value == 1) ||
                    (up->b->kind == N_VAR && up->b->name == n && up->a->kind == N_NUM && up->a->value == 1));
    if (!plus_one || !inner || inner->kind != N_VAR || inner->name != n || !f->numbers.integers || !f->numbers.bounded || f->numbers.holes) {
        fail("iterates are defined with f^{c} = f and \\forall n \\in \\mathbb{N}\\ (f^{n+1} = f \\circ f^{n})");
        return 1;
    }
    map->iterates |= 2;
    map->step_from = f->numbers.low + f->numbers.strict;
    return 1;
}

/* 17s. I numeri complessi come coppie. Un enunciato su \mathbb{C} si legge
 * con le coppie: una variabile complessa, \forall z \in \mathbb{C}, è la
 * coppia della parte reale e della parte immaginaria, due lettere nuove,
 * come ogni lettera di coppie (17t-2, la stessa lettura degli insiemi di
 * complessi dichiarati di 17t-4); un'applicazione di \mathbb{C} in
 * \mathbb{C} è di due argomenti reali e a valori in coppie, e f(z) è f
 * calcolata nelle due componenti di z (pair_parts()). La sua regola si
 * scrive come nei libri, \forall a, b \in \mathbb{R}\ (f(a + ib) = E), con i
 * l'unità immaginaria: l'argomento deve essere a + ib, e il valore si divide
 * nella parte reale e in quella immaginaria con le regole dell'aritmetica
 * dei complessi, i^{2} = -1 (complex_parts()).
 *
 * \mathbb{C} si legge solo intero, e solo dopo un quantificatore o in una
 * dichiarazione (complex_wanted): \mathbb{C} \setminus \{0\}, letto come
 * coppia, toglierebbe lo zero da ogni componente, e lascerebbe fuori i =
 * (0, 1); così il motore ha dimostrato una volta che nessun z \neq 0 ha
 * f(z) = i per l'identità (false_maps_by_cases.tex, 46). */

/* Ritorna 1 se la lettera name compare in node come variabile. */
static int node_uses_letter_parser(const Node *node, int name) {
    if (!node) return 0;
    if (node->kind == N_VAR && node->name == name) return 1;
    return node_uses_letter_parser(node->a, name) || node_uses_letter_parser(node->b, name) || node_uses_letter_parser(node->c, name);
}

/* Ritorna la somma di a e b, o la differenza se subtract; NULL vale zero, e
 * una somma con zero è l'altro termine. */
static Node *complex_sum(Node *a, Node *b, int subtract) {
    if (!b) return a;
    if (!a) return subtract ? node_new(N_NEG, b, NULL) : b;
    return node_new(subtract ? N_SUB : N_ADD, a, b);
}

/* Il prodotto di a e b; NULL vale zero, e un fattore 1 non si scrive. */
static Node *complex_product(Node *a, Node *b) {
    if (!a || !b) return NULL;
    if (a->kind == N_NUM && a->value == 1) return b;
    if (b->kind == N_NUM && b->value == 1) return a;
    return node_new(N_MUL, a, b);
}

/* Divide l'espressione e, scritta con la lettera i come unità immaginaria,
 * nella parte reale *re e nella parte immaginaria *im (NULL vale zero), e
 * ritorna 1. Somme, differenze, prodotti, divisioni per un reale e potenze
 * con un esponente in cifre seguono (a + ib)(c + id) = (ac - bd) + i(ad + bc);
 * un'altra espressione è reale se non contiene i. Ritorna 0 se e non si sa
 * dividere. */
static int complex_parts(const Node *e, Node **re, Node **im) {
    Node *ar, *ai, *br, *bi;
    if (!e) { *re = *im = NULL; return 1; }
    switch (e->kind) {
    case N_VAR:
        if (e->name == 'i') { *re = NULL; *im = node_num(1); }
        else { *re = (Node *)e; *im = NULL; }
        return 1;
    case N_NUM:
        *re = (Node *)e;
        *im = NULL;
        return 1;
    case N_NEG:
        if (!complex_parts(e->a, &ar, &ai)) return 0;
        *re = ar ? node_new(N_NEG, ar, NULL) : NULL;
        *im = ai ? node_new(N_NEG, ai, NULL) : NULL;
        return 1;
    case N_ADD: case N_SUB:
        if (!complex_parts(e->a, &ar, &ai) || !complex_parts(e->b, &br, &bi)) return 0;
        *re = complex_sum(ar, br, e->kind == N_SUB);
        *im = complex_sum(ai, bi, e->kind == N_SUB);
        return 1;
    case N_MUL:
        if (!complex_parts(e->a, &ar, &ai) || !complex_parts(e->b, &br, &bi)) return 0;
        *re = complex_sum(complex_product(ar, br), complex_product(ai, bi), 1);
        *im = complex_sum(complex_product(ar, bi), complex_product(ai, br), 0);
        return 1;
    case N_DIV:
        if (!complex_parts(e->a, &ar, &ai) || !complex_parts(e->b, &br, &bi) || bi || !br) return 0;
        *re = ar ? node_new(N_DIV, ar, br) : NULL;
        *im = ai ? node_new(N_DIV, ai, br) : NULL;
        return 1;
    case N_POW:
        if (e->b->kind != N_NUM || e->b->value < 1 || e->b->value > 8 || !complex_parts(e->a, &ar, &ai)) return 0;
        if (!ai) { *re = (Node *)e; *im = NULL; return 1; }
        *re = ar;
        *im = ai;
        for (long long k = 1; k < e->b->value; k++) {
            Node *r = complex_sum(complex_product(*re, ar), complex_product(*im, ai), 1);
            *im = complex_sum(complex_product(*re, ai), complex_product(*im, ar), 0);
            *re = r;
        }
        return 1;
    default:
        if (node_uses_letter_parser(e, 'i')) return 0;
        *re = (Node *)e;
        *im = NULL;
        return 1;
    }
}

/* 17s. Se f è la regola \forall a, b \in \mathbb{R}\ (f(a + ib) = E) di
 * un'applicazione di \mathbb{C} (map), la registra, con la parte reale di E
 * per map e quella immaginaria per la sua compagna, e ritorna 1. Annota con
 * fail() una scrittura diversa. */
static int complex_rule_read(const Formula *f, Map *map) {
    const Formula *inner = f->a, *rule = inner->a;
    const Node *applied = rule->left;
    Node *re, *im, *value[2];
    Map *partner = map_find(map->partner);
    if (!partner) {
        fail("a map of \\mathbb{C} is handled only with values in \\mathbb{C}, where the value has a real and an imaginary part");
        return 1;
    }
    if (!complex_parts(applied->a, &re, &im) || !re || !im || re->kind != N_VAR || im->kind != N_VAR ||
        re->name == im->name || re->name == 'i' || im->name == 'i') {
        fail("the rule of a map of \\mathbb{C} is written \\forall a, b \\in \\mathbb{R}\\ (f(a + ib) = \\ldots)");
        return 1;
    }
    int bound[2] = {f->variable, inner->variable};
    if (!((re->name == bound[0] && im->name == bound[1]) || (re->name == bound[1] && im->name == bound[0])) ||
        !numbers_equal(&f->numbers, &map->domain) || !numbers_equal(&inner->numbers, &map->second)) {
        fail("the rule of a map of \\mathbb{C} must hold for every real and imaginary part");
        return 1;
    }
    if (!complex_parts(rule->right, &value[0], &value[1])) { fail("the value of a map of \\mathbb{C} does not split into real and imaginary part"); return 1; }
    for (int k = 0; k < 2; k++) {
        if (!value[k]) value[k] = node_num(0);
        scope_parameters();
        if (!scope_push((Bound){re->name, &map->domain})) return 1;
        if (!scope_push((Bound){im->name, &map->second})) return 1;
        term_check(value[k]);
        scope_count = 0;
        if (!term_is_rational(value[k])) { fail("the rule of a map must be a rational expression"); return 1; }
    }
    map->parameter = partner->parameter = re->name;
    map->parameter2 = partner->parameter2 = im->name;
    map->body = value[0];
    partner->body = value[1];
    return 1;
}

/* Il lavoro di read_definitions(), che ne descrive il contratto, su una
 * parte f delle ipotesi; i parametri sono già stati letti. */
static void definitions_read(const Formula *f) {
    if (f->kind == F_AND) { definitions_read(f->a); definitions_read(f->b); return; }
    if (iterates_read(f)) return;
    if (f->kind == F_MAP || (f->kind == F_IN && !f->swapped && f->left->kind == N_VAR && f->left->name != VAR_PI)) return;

    /* Riconosce la regola e l'applicazione che definisce: sotto uno o due
     * "per ogni" c'è un'uguaglianza il cui primo membro è l'applicazione,
     * con una variabile per argomento. Una congiunzione di implicazioni
     * sotto un solo "per ogni" è invece una definizione per casi (17s). */
    const Formula *inner = f->kind == F_FORALL && f->a->kind == F_FORALL ? f->a : NULL;
    const Formula *rule = f->kind == F_FORALL ? (inner ? inner->a : f->a) : NULL;
    if (rule && !inner && rule->kind == F_AND && rule->a->kind == F_EQUAL && rule->b->kind == F_EQUAL) {
        /* 17s. La regola di un'applicazione a valori in coppie: una regola
         * per componente, sotto lo stesso "per ogni". */
        Formula one = *f;
        one.a = rule->a;
        definitions_read(&one);
        one.a = rule->b;
        if (!failure) definitions_read(&one);
        return;
    }
    if (rule && !inner && (rule->kind == F_AND || rule->kind == F_IMPLIES)) {
        Map *defined = NULL;
        cases_read(f, rule, &defined);
        return;
    }
    const Node *applied = rule && rule->kind == F_EQUAL && rule->left->kind == N_APPLY ? rule->left : NULL;
    Map *map = applied ? map_find(applied->name) : NULL;
    if (map && inner && map->binary && map->name < OPERATION_NAMES && !applied->b && !map->body && complex_rule_read(f, map)) return;
    if (!map || map->binary != (inner != NULL) || applied->a->kind != N_VAR || (inner && applied->b->kind != N_VAR)) {
        fail("hypothesis not handled: allowed are the declaration of a map, of an operation or of a relation, of a "
             "parameter, and the rule of a map or of an operation, also by cases");
        return;
    }
    if (map->body || map->cases) { fail("a map has two rules"); return; }

    /* Ogni argomento è la variabile di uno dei quantificatori, che varia
     * sull'insieme di quell'argomento. Per un'operazione le due variabili
     * possono essere quantificate in un ordine e usate nell'altro. */
    const Formula *first = f, *second = inner;
    if (inner && applied->a->name == inner->variable) { first = inner; second = f; }
    if (applied->a->name != first->variable || (inner && (applied->b->name != second->variable || f->variable == inner->variable))) {
        fail("the arguments, in the rule of a map, must be the variables of its quantifiers");
        return;
    }
    if (!numbers_equal(&first->numbers, &map->domain) || (inner && !numbers_equal(&second->numbers, &map->second))) {
        fail("the rule of a map must hold on its whole domain");
        return;
    }

    /* L'espressione può contenere solo le variabili della regola e i
     * parametri dell'enunciato (17s). La si controlla prima di registrarla:
     * così una regola che cita la propria applicazione trova body ancora
     * NULL e viene respinta da term_check(). */
    scope_parameters();
    if (scope_find(first->variable) || (inner && scope_find(second->variable)))
        fail("the same letter has two meanings at the same point of the statement");
    if (!scope_push((Bound){first->variable, &first->numbers})) return;
    if (inner && !scope_push((Bound){second->variable, &second->numbers})) return;
    term_check(rule->right);
    scope_count = 0;

    /* Che la regola dia un valore per ogni elemento del dominio lo dimostra
     * map_defined() (18m), che sa farlo solo guardando i divisori. Una regola
     * con dei valori assoluti si legge per casi (17s): body resta la regola
     * com'è scritta, per il controllo sui numeri. */
    map->parameter = first->variable;
    if (inner) map->parameter2 = second->variable;
    if (!term_is_rational(rule->right) && !inner && abs_innermost(rule->right)) {
        case_add(map, NULL, rule->right);
        map->body = rule->right;
        return;
    }
    if (!term_is_rational(rule->right)) { fail("the rule of a map must be a rational expression"); return; }
    map->body = rule->right;
}

/* Legge le ipotesi f: una congiunzione di dichiarazioni (di applicazioni,
 * operazioni e relazioni), già registrate dal parser, di parametri (17s) e
 * di regole della forma
 *
 *     \forall x \in A\ (f(x) = espressione)
 *     \forall x \in A\ \forall y \in B\ (x \ast y = espressione)
 *     \forall x \in A\ ((c_1 \implies f(x) = e_1) \land (c_2 \implies f(x) = e_2) ...)
 *
 * dove A è il dominio di f, e A \times B quello dell'operazione \ast.
 * Completa ogni applicazione con la sua regola; un'ipotesi di altro tipo
 * viene annotata con fail(). */
static void read_definitions(const Formula *f) {
    parameters_read(f);
    if (!failure) definitions_read(f);
}

/* Controlla la regola di ogni relazione dichiarata (17i): la condizione deve
 * parlare solo delle due lettere della coppia, e non legarle di nuovo.
 * Annota il primo problema con fail().
 *
 * Senza questo controllo una lettera libera nella regola, che da sola non
 * vuol dire nulla, prenderebbe un significato diverso in ogni punto in cui
 * la relazione è usata: quello della variabile con lo stesso nome che lì si
 * trova in vista. Va chiamata dopo la lettura dell'enunciato. */
static void pair_sets_check(void) {
    for (int i = 0; i < pair_set_count && !failure; i++) {
        const PairSet *set = &pair_sets[i];
        scope_count = 0;
        for (int k = 0; k < 2 * set->width; k++) if (!scope_push((Bound){set->letter[k], &set->numbers[k]})) break;
        formula_check(set->condition);
        scope_count = 0;
    }
}

/* 17o. INSIEMI QUALSIASI: NOTAZIONE E ALBERO
 *
 * Fin qui ogni lettera variava in un insieme di numeri. Molti enunciati di
 * algebra parlano invece di un insieme qualsiasi, con un'operazione, delle
 * applicazioni o una relazione di cui si sa solo ciò che dicono le ipotesi:
 *
 *     (\perp \colon S \times S \to S \land u \in S \land v \in S
 *         \land \forall x \in S\ (u \perp x = x)
 *         \land \forall x \in S\ (x \perp v = x)) \implies u = v
 *
 * Qui non c'è nessuna regola da sostituire e nessun conto da fare: ci sono
 * solo elementi, simboli e uguaglianze. È un altro linguaggio, con il suo
 * albero (Sentence, le cui foglie sono Elem) e il suo capitolo del motore,
 * il 28. Un enunciato vi arriva quando non nomina insiemi numerici e parla
 * di elementi: dichiara qualcosa con \colon, oppure quantifica una lettera
 * minuscola (lo decide prove(), capitolo 20).
 *
 * La grammatica, dalla precedenza più bassa alla più alta:
 *
 *     statement   := { \exists example } formula
 *     example     := Set { ',' Set } [ \neq \emptyset ]
 *                  | name { ',' name } \subseteq Set [ \times Set ]
 *                  | name \colon Set [ \times Set ] \to Set
 *                  | lettera { ',' lettera } \in Set '^' Set
 *     formula     := implication { \iff implication }
 *     implication := disjunction [ \implies implication ]
 *     disjunction := conjunction { \lor conjunction }
 *     conjunction := unary { \land unary }
 *     unary       := \lnot unary
 *                  | (\forall | \exists) lettera { ',' lettera } [ \in range ] unary
 *                  | name \colon Set [ \times Set ] \to Set      (applicazione, operazione)
 *                  | name \subseteq Set [ \times Set ]           (parte, relazione)
 *                  | name \in Set                                (un elemento con un nome)
 *                  | Set \neq \emptyset
 *                  | lato \sim lato                              (17w)
 *                  | side ('=' | \neq) side
 *                  | side (\in | \notin) name
 *                  | '(' formula ')'
 *     range       := Set | name | Set '^' Set
 *     side        := term | '(' term ',' term ')'
 *     term        := factor [ operazione factor ]
 *     factor      := name | name '(' term [ ',' term ] ')' | '(' term ')'
 *     name        := (lettera | lettera greca) [ '_' cifra | '_{' intero '}' ]
 *
 * Set è una lettera maiuscola che non è stata dichiarata come parte o come
 * relazione, anche con un pedice numerico, S_{12} (17w): un insieme
 * qualsiasi, di cui non si sa nulla, nemmeno se è vuoto. Le convenzioni di
 * lettura, che sono tutto ciò che questo paragrafo decide:
 *
 *   - Le dichiarazioni stanno tra le ipotesi, in cima: l'enunciato è
 *     "dichiarazioni e ipotesi implicano tesi", e vale per ogni insieme e
 *     per ogni scelta di ciò che è dichiarato. Una parte X \subseteq S è una
 *     proprietà degli elementi di S, una relazione R \subseteq S \times T
 *     una proprietà delle coppie: di loro si scrive solo x \in X e
 *     (x, y) \in R.
 *   - \forall f \in T^{S}, "per ogni applicazione da S a T", è letto solo
 *     dove equivale a una dichiarazione: in testa alla tesi, o sotto altri
 *     "per ogni" e a destra di un'implicazione. Lì "per ogni f vale P(f)" e
 *     "sia f un'applicazione; allora P(f)" dicono lo stesso. Un quantificatore
 *     sulle parti, \forall X \subseteq S, è letto ovunque (17u).
 *   - \forall x \in X, con X una parte dichiarata di S, è "per ogni x di S,
 *     se x sta in X allora", e \exists x \in X è "esiste x in S che sta in
 *     X e". L'albero contiene la forma svolta.
 *   - Un quantificatore senza insieme, \forall x, y\ ((x, y) \in R \implies
 *     ...), è ammesso come in 17m: solo se la condizione obbliga la lettera
 *     a comparire in un'appartenenza, che ne fissa l'insieme.
 *   - Due coppie sono uguali quando lo sono le componenti: (a, b) = (c, d)
 *     è letto a = c \land b = d.
 *   - Un'operazione dichiarata si scrive tra i suoi operandi e, come in 9g,
 *     non ha precedenza: dentro un'altra va tra parentesi.
 *   - In testa all'enunciato, \exists S \neq \emptyset\ \exists R \subseteq
 *     S \times S\ (...) chiede un esempio: degli insiemi e dei simboli per
 *     cui la condizione vale. È l'unico posto in cui un insieme, una parte o
 *     un'applicazione sono cercati e non dati.
 *
 * Ogni elemento ha un insieme: quello della sua variabile, o il codominio
 * del simbolo. Il lettore lo controlla mentre legge (elem_expect()), così il
 * motore non incontra mai f(x) con x fuori dal dominio di f.
 *
 * La grammatica si allarga con la notazione dei libri, nel paragrafo 17p:
 * insiemi di elementi e di coppie scritti con una regola, immagini e
 * controimmagini, uguaglianze e inclusioni tra insiemi, \exists!, lettere
 * con un pedice, variabili che variano in un prodotto e applicazioni a
 * valori in un prodotto. Quei nodi stanno solo nell'albero letto: 17q li
 * svolge in quelli di questo paragrafo.
 */

/* Il "tipo" di ciò che vale vero o falso: il valore di una parte o di una
 * relazione applicata ai suoi argomenti. Non è un insieme dell'enunciato:
 * ha un tag distinto da ogni indice di insieme rappresentabile. */
#define TRUTH INT_MAX

/* Le lettere greche che possono fare da nome di un'applicazione. Il nome
 * interno di quella di posto i è GREEK_NAMES + i. */
static const char *const greek_letters[] = {"alpha", "beta", "gamma", "delta", "iota", "kappa", "lambda", "mu", "nu", "pi", "rho",
                                             "sigma", "tau", "phi", "varphi", "chi", "psi", "omega", "eta", "theta", "xi", "zeta"};

/* Un simbolo di cui l'enunciato parla senza darne una regola: un elemento
 * con un nome, un'applicazione, un'operazione, una parte di un insieme o una
 * relazione. Anche gli elementi a cui la dimostrazione dà un nome (capitolo
 * 28) sono simboli, aggiunti in coda.
 *
 * Invariante: due simboli diversi non hanno lo stesso nome e lo stesso
 * pedice. */
typedef struct {
    int name;       /* Lettera o codice positivo di operazione, greco, relazione
                       o numero; -1 meno l'indice di insieme per una struttura. */
    int index;      /* 0 senza pedice, ZERO_INDEX per zero, positivo per un numero,
                       LETTER_INDEX meno la lettera per un pedice letterale */
    int arity;      /* quanti argomenti: 0 per un elemento, 1 o 2 */
    int domain[2];  /* l'insieme di ogni argomento: un posto in sort_data[] */
    int range;      /* l'insieme del valore, o TRUTH per parti e relazioni */
    int family;     /* 1 per una famiglia di parti X_{i} (17p): una relazione
                       tra un insieme e quello degli indici, che si scrive
                       x \in X_{i} e non (x, i) \in X */
    int paired;     /* 17p: un'applicazione f a valori in un prodotto,
                       f \colon S \to T \times V, sono due applicazioni, le
                       sue componenti f_{1} e f_{2}: 1 o 2 per quelle, 0 per
                       ogni altro simbolo */
} Symbol;

/* I simboli dell'enunciato in corso, e i suoi insiemi: l'insieme di posto i
 * è la lettera sort_data[i].name, con il pedice sort_data[i].index (17w: S_{12}, positivo
 * e rappresentabile in int; 0 se non c'è). I simboli e i loro ruoli hanno vettori posseduti
 * dinamici: i contatori sono il solo prefisso valido, le capacita contano
 * celle e possono crescere senza un tetto compilato alle dichiarazioni. */
static Symbol *symbols;
static size_t symbol_capacity;
static int symbol_count;
static int sort_count;

/* 17v. LE PARTI, LE APPLICAZIONI E GLI ORDINI COME OGGETTI
 *
 * (Sta qui, tra le prime definizioni di 17o, perché cambia che cosa è un
 * insieme; la lettera è venuta dopo le altre, e le sue funzioni sono sparse
 * nei punti di 17o e 17p dove servono, ognuna con la sua etichetta.)
 *
 * I libri non parlano solo di elementi: una relazione tra le parti di S,
 * R = \{(X, Y) \in \mathcal{P}(S)^{2} \mid X \cap E = Y \cap E\}; una famiglia
 * di parti, F \subseteq \mathcal{P}(S) con \bigcup_{X \in F} X = S;
 * un'applicazione a valori parti, f(x) = S \setminus \{x\}; una relazione tra
 * applicazioni, R \subseteq (S^{S})^{2}; un ordine scritto tra gli elementi,
 * x \le y. Qui \mathcal{P}(S) e T^{S} sono insiemi come gli altri, i cui
 * elementi sono parti e applicazioni, e ognuno ha un simbolo di struttura che
 * dice che cosa sono i suoi elementi: l'appartenenza, t \in X, o
 * l'applicazione, f(x). Il capitolo 28 ragiona su di loro come su ogni altro
 * insieme; ciò che li distingue, le leggi delle parti (due parti con gli
 * stessi elementi sono la stessa, ogni condizione dà una parte), sta in 28n
 * di main.c, e i loro modelli finiti sono le parti e le applicazioni vere
 * (28m). Le convenzioni di lettura, che sono ciò che questo paragrafo
 * decide:
 *
 *   - \mathcal{P}(S) dove serve un insieme, e T^{S} in un prodotto, (S^{S})^{2},
 *     sono insiemi di oggetti. \forall X \in \mathcal{P}(S) e \forall f \in
 *     T^{S} restano una dichiarazione, come in 17o e 17p, finché l'enunciato
 *     non ha nominato quell'insieme come insieme di oggetti; dopo, le lettere
 *     ne sono elementi.
 *   - Un elemento di \mathcal{P}(S) è anche la parte che è: x \in X, X \cap Y,
 *     f(x) = S \setminus \{x\} con f a valori parti. Un elemento di T^{S}
 *     seguito da un argomento è applicato, f(x); seguito da un insieme, f(S),
 *     ne dà l'immagine.
 *   - Un insieme scritto dove serve un elemento di \mathcal{P}(S), \emptyset
 *     \notin F o (\{a\}, X) \in R, è la parte uguale a lui: il lettore gli dà
 *     una variabile nuova Z e scrive \forall Z\ (Z = E \implies ...)
 *     (describe_wrap()). In \mathcal{P}(S) c'è una sola parte uguale a E,
 *     quindi "per ogni Z uguale a E" dice di E quello che l'enunciato dice.
 *   - \{E \mid C\}, con E un insieme o un elemento, è l'insieme degli E al
 *     variare delle lettere nuove di C: \{X \cap Y \mid X \in F_{1} \land Y
 *     \in F_{2}\}. \forall x \in E e \bigcup_{X \in E}, con E un insieme
 *     scritto come nei libri, variano negli elementi di E.
 *   - Una relazione scritta con un comando, \le o \le_{S}, si dichiara come
 *     le altre, {\le} \subseteq S \times S, e si scrive tra gli elementi, x
 *     \le y, o come insieme di coppie, (x, y) \in \le. \le_{S} mai dichiarata
 *     è una relazione tra gli elementi del suo primo uso, come R_{1}: una
 *     lettera con un pedice numerico, usata dopo \in senza essere stata
 *     dichiarata. Un enunciato con un nome libero vale per ogni sua scelta,
 *     come vale per ogni scelta dei suoi insiemi.
 *   - In un esempio, \exists {\le_{S}} cerca una relazione su S, e \exists F\
 *     ((F \subseteq \mathcal{P}(S) \land ...)) una parte, che la condizione
 *     dichiara in testa.
 *   - Un numero scritto dove serve un elemento, come in G_{1} = \{(1, 1),
 *     (1, 2)\}, è un elemento con un nome dell'insieme dei numeri
 *     dell'enunciato (SORT_NUMBERS): numeri diversi sono elementi diversi, e
 *     non ce ne sono altri. È la lettura alla lettera, perché i
 *     quantificatori senza insieme, \forall x, y\ ((x, y) \in G_{1} \implies
 *     ...), sono ammessi solo se un'appartenenza li obbliga (17m), e allora
 *     variano tra i numeri scritti. Un enunciato fatto solo di questi ha un
 *     solo modello, e il capitolo 28 lo decide calcolando.
 *
 * Come in 17p, ciò che si scrive così sta solo nell'albero letto: 17q lo
 * svolge nelle condizioni di 17o, e 28h ricontrolla lo svolgimento sui
 * modelli finiti. */

/* 17v. Che cosa è l'insieme di posto i. Quasi sempre un insieme qualsiasi,
 * con il nome di una lettera; ma può essere anche l'insieme delle parti di
 * un altro, \mathcal{P}(S), o l'insieme delle applicazioni tra due, T^{S},
 * presi come insiemi di oggetti (vedi la testa di 17v). Un insieme di questi
 * due tipi non ha una lettera (sort_data[i].name è 0) e ha un simbolo di
 * struttura, che dice che cosa sono i suoi elementi: l'appartenenza "t sta
 * nella parte X" o l'applicazione "f applicata a x".
 *
 * Warning: se aggiungi un tipo, aggiungi il suo nome in put_sort(),
 * put_model_element() e cert_sort(), la sua grandezza in model_sizes() e
 * le sue tabelle in model_structure() (28m), la sua voce in
 * cert_abstract_head(), e la sua lettura al verificatore (ck_derived_sort()
 * e ck_numbers_sort() in checker.c). */
typedef enum {
    SORT_PLAIN,   /* un insieme qualsiasi, di nome sort_data[i].name */
    SORT_PARTS,   /* le parti di sort_data[i].base */
    SORT_MAPS,    /* le applicazioni da sort_data[i].base a sort_data[i].target */
    SORT_NUMBERS  /* i numeri scritti nell'enunciato, come elementi di una
                     relazione data da un elenco di coppie: ognuno è un
                     elemento con un nome (numeral_symbol()), tutti diversi,
                     e non ce ne sono altri */
} SortKind;
/* Un insieme dell'enunciato, identificato dal suo indice nel vettore.
 * Le dipendenze base/target precedono sempre l'insieme derivato; nessun
 * nodo conserva indirizzi nel vettore che puo essere riallocato. */
typedef struct {
    int name;       /* Lettera maiuscola per SORT_PLAIN, zero per gli altri. */
    int index;      /* Pedice numerico del nome, zero se assente. */
    SortKind kind;  /* Insieme arbitrario, parti, mappe o numeri scritti. */
    int base;       /* Dominio di una costruzione derivata, -1 se assente. */
    int target;     /* Codominio delle mappe, -1 negli altri casi. */
    int symbol;     /* Simbolo di appartenenza o valutazione, -1 se assente. */
} SortData;
static SortData *sort_data;      /* Vettore posseduto dal parser. */
static size_t sort_capacity;    /* Celle allocate; sort_count e il prefisso valido. */
/* 17u. Che cosa è il simbolo di posto i rispetto ai quantificatori su parti.
 * PART_FREE: un simbolo dichiarato, o un nome dato dalla dimostrazione.
 * PART_BOUND: la parte legata da un \forall X \subseteq S o da un \exists X
 * \subseteq S, il cui nome è in vista mentre si legge la condizione del
 * quantificatore. PART_HIDDEN: la stessa, dopo; il nome non vuol più dire
 * nulla, e la stessa lettera può legare un'altra parte. Una parte legata non
 * è dichiarata: non ha una tabella nei modelli né una voce symbol nel
 * certificato. */
enum { PART_FREE, PART_BOUND, PART_HIDDEN };
static int *symbol_bound;
static size_t symbol_bound_capacity;

/* Un'espressione che indica un elemento: una variabile, oppure un simbolo
 * applicato ai suoi argomenti (nessuno, per un elemento con un nome). Per
 * una parte o una relazione applicata, il "valore" è vero o falso. I nodi
 * vivono nell'arena. */
typedef struct Elem Elem;
struct Elem {
    int symbol;    /* il simbolo, posto in symbols[]; -1 per una variabile */
    int slot;      /* variabile: il suo posto nel vettore slot_data */
    Elem *arg[2];  /* gli argomenti; NULL dove non servono */
};

/* Tipi di nodo di un enunciato su insiemi qualsiasi.
 *
 * Warning: se aggiungi un tipo prima di S_MEMBER, aggiungi il ramo che lo
 * costruisce nel lettore di questo paragrafo e i suoi casi nel capitolo 28:
 * in model_holds(), in known_open(), in truth(), in put_sentence() e in
 * cert_sentence(), e la sua parola al lettore del verificatore (capitolo 11
 * di checker.c); e il suo caso in unfold_sentence() (17q) e in book_holds()
 * (28h). Un tipo senza componenti a e b, come S_EQUIPOTENT (17w), va anche
 * tra quelli che sentence_ground(), instance_rewrite() e instance_survey()
 * non attraversano. Un tipo da S_MEMBER in poi è invece della notazione dei
 * libri (17p): va in unfold_sentence(), che lo traduce nei primi, e in
 * book_holds(), e il capitolo 28 non lo vede mai. */
typedef enum {
    S_TRUE,                         /* una dichiarazione: non afferma nulla */
    S_EQUAL,                        /* left = right */
    S_HOLDS,                        /* left, una parte o una relazione
                                       applicata, vale */
    S_NOT,                          /* non a */
    S_AND, S_OR, S_IMPLIES, S_IFF,  /* connettivi tra a e b */
    S_FORALL, S_EXISTS,             /* per ogni / esiste un elemento, la
                                       variabile di posto slot: a */
    S_FORALL_PART, S_EXISTS_PART,   /* 17u: per ogni / esiste una parte, il
                                       simbolo legato part: a */
    S_EQUIPOTENT,                   /* 17w: i due lati, prodotti di insiemi
                                       (side_slot[]), sono equipotenti */
    S_MEMBER,                       /* 17p: gli elementi item[] stanno
                                       nell'insieme set */
    S_INCLUDED,                     /* 17p: set è contenuto in other, e se
                                       proper non è uguale a other */
    S_SAME,                         /* 17p: set e other sono lo stesso insieme */
    S_UNIQUE,                       /* 17p: esiste un solo elemento, la
                                       variabile di posto slot, tale che a */
    S_COUNT                         /* 17x: l'insieme set ha almeno least
                                       elementi e, se most >= 0, al più most */
} SentenceKind;

/* Un insieme di elementi o di coppie scritto come nei libri: è definito
 * nel paragrafo 17p, dove si legge. */
typedef struct SetTerm SetTerm;

/* Un nodo dell'albero di un enunciato su insiemi qualsiasi: una condizione.
 * I campi non usati dal tipo sono NULL o zero. I nodi vivono nell'arena. */
typedef struct Sentence Sentence;
struct Sentence {
    SentenceKind kind;
    Elem *left, *right;          /* S_EQUAL: i due membri. S_HOLDS: left */
    Sentence *a, *b;             /* le condizioni componenti */
    int slot;                    /* S_FORALL, S_EXISTS, S_UNIQUE: la
                                    variabile legata */
    const char *start, *end;     /* com'è scritto nell'enunciato: [start, end) */
    const SetTerm *set, *other;  /* S_MEMBER: set. S_INCLUDED, S_SAME: i due
                                    insiemi */
    Elem *item[MAX_ARITY];       /* S_MEMBER: il membro, una componente per
                                    posto */
    int items;                   /* S_MEMBER: quante componenti */
    int proper;                  /* S_INCLUDED: 1 per l'inclusione propria,
                                    \subsetneq */
    int part;                    /* S_FORALL_PART, S_EXISTS_PART (17u): la
                                    parte legata, un posto in symbols[] */
    int side_slot[2][2];         /* S_EQUIPOTENT (17w): per ogni lato, una
                                    variabile per componente, nel suo insieme
                                    (slot_data): le usano le identità di due
                                    applicazioni inverse (28q) */
    int sides[2];                /* S_EQUIPOTENT: le componenti di ogni lato,
                                    1 o 2 */
    int least, most;             /* S_COUNT (17x): quanti elementi ha almeno
                                    l'insieme set (0 o più), e quanti al più;
                                    most = -1 se non c'è un massimo */
};

/* Una variabile astratta, riconosciuta dal suo posto e non dal nome.
 * letter e index sono i codici della lettera e del pedice (zero se assente);
 * sort e l'insieme, -1 finche l'uso non lo determina; pair e il posto della
 * seconda componente se questa e la prima di una coppia, -1 altrimenti.
 * Il vettore globale possiede le celle; nessun nodo conserva indirizzi al
 * suo interno, perche una crescita puo spostarlo. */
typedef struct { int letter, index, sort, pair; } SlotState;

/* Metadati di tutte le variabili, comprese quelle generate svolgendo gli
 * insiemi e gli assiomi. count e il prefisso valido; capacity la memoria
 * posseduta. unfold_to e l'ambiente di sostituzione di 17q, cresce prima
 * di creare uno slot e contiene NULL dove la variabile resta invariata. */
static SlotState *slot_data;
static size_t slot_capacity, unfold_capacity;
static int slot_count;
static Elem **unfold_to;

/* I posti delle variabili visibili, dalla piu esterna. Il vettore possiede
 * le celle; tornare indietro nella lettura ripristina il prefisso valido. */
static int *visible;
static size_t visible_capacity;
static int visible_count;

/* Mette in vista un posto esistente; una crescita fallita resta un errore
 * anche se il lettore tenta successivamente un'altra interpretazione. */
static void visible_push(int slot) {
    if (!work_reserve((void **)&visible, &visible_capacity, (size_t)visible_count + 1, sizeof *visible)) {
        syntax(OUT_OF_MEMORY); return;
    }
    visible[visible_count++] = slot;
}

/* 1 finché il lettore non è entrato in una negazione o in un "esiste": lì
 * "per ogni applicazione f" non vale quanto una dichiarazione (vedi le
 * convenzioni in testa al paragrafo). map_quantifiers conta quelli letti,
 * per chi deve accorgersi dopo di averne incontrato uno tra le ipotesi. */
static int abstract_positive;
static int map_quantifiers;

/* 1 se l'enunciato in corso chiede un esempio: comincia con degli "esiste"
 * su insiemi, parti o applicazioni. */
static int abstract_example;

/* Un nome letto dopo un quantificatore: letter e il codice della lettera
 * o del comando LaTeX; index e il codice del pedice, zero se assente. Il
 * vettore che contiene questi valori e posseduto dalla lettura corrente. */
typedef struct { int letter, index; } QuantifierName;

/* Ritorna il posto del simbolo di nome name e pedice index, o -1. Una parte
 * legata il cui quantificatore è già stato letto non si trova più (17u). */
static int symbol_find(int name, int index) {
    for (int i = 0; i < symbol_count; i++)
        if (symbols[i].name == name && symbols[i].index == index && symbol_bound[i] != PART_HIDDEN) return i;
    return -1;
}

/* Ritorna il posto della variabile visibile di lettera letter e pedice
 * index, o -1. La seconda componente di una coppia (17p) è visibile quando
 * lo è la prima. */
static int visible_find(int letter, int index) {
    for (int i = visible_count - 1; i >= 0; i--) {
        int slot = visible[i], second = slot_data[slot].pair;
        if (slot_data[slot].letter == letter && slot_data[slot].index == index) return slot;
        if (second >= 0 && slot_data[second].letter == letter && slot_data[second].index == index) return second;
    }
    return -1;
}

/* Ritorna il posto della prima componente della coppia visibile di nome
 * letter (17p), o -1. Se si vede anche una variabile x senza pedice vale la
 * più interna delle due. */
static int pair_find(int letter) {
    for (int i = visible_count - 1; i >= 0; i--) {
        int slot = visible[i];
        if (slot_data[slot].letter != letter) continue;
        if (slot_data[slot].pair >= 0 && slot_data[slot].index == 1) return slot;
        if (slot_data[slot].index == 0) return -1;
    }
    return -1;
}

/* Aggiunge una cella ai simboli e ai ruoli dei quantificatori. I vettori
 * possiedono la memoria e possono spostarsi: i nodi conservano indici,
 * mai indirizzi di Symbol. Ritorna il nuovo indice, oppure -1 con errore
 * di risorse; una crescita fallita non pubblica una cella parziale. */
static int symbol_append(Symbol symbol) {
    if (symbol_count == INT_MAX ||
        !work_reserve((void **)&symbols, &symbol_capacity, (size_t)symbol_count + 1, sizeof *symbols) ||
        !work_reserve((void **)&symbol_bound, &symbol_bound_capacity, (size_t)symbol_count + 1, sizeof *symbol_bound)) {
        syntax(OUT_OF_MEMORY); return -1;
    }
    int id = symbol_count++;
    symbols[id] = symbol; symbol_bound[id] = PART_FREE;
    return id;
}

/* Registra symbol tra i simboli dell'enunciato. Un nome già preso, da un
 * simbolo, da un insieme o da una variabile in vista, è un errore. */
static void symbol_add(Symbol symbol) {
    int taken = symbol_find(symbol.name, symbol.index) >= 0 || visible_find(symbol.name, symbol.index) >= 0;
    for (int i = 0; i < sort_count; i++) taken = taken || (sort_data[i].index == symbol.index && sort_data[i].name == symbol.name);
    if (taken) syntax("the same letter has two meanings in the same statement");
    else symbol_append(symbol);
}

/* 17v. I comandi con cui i libri scrivono una relazione tra gli elementi,
 * x \le y: il nome interno di quello di posto i è RELATION_NAMES + i.
 * \leq è lo stesso segno di \le. */
static const char *const relation_commands[] = {"le", "preceq", "sqsubseteq"};

/* 17v. Legge il nome di una relazione scritta con un comando, \le, con il
 * pedice se c'è, \le_{S} o \le_{1}, e anche tra graffe come lo scrivono i
 * libri quando la relazione è un oggetto, {\le} o {\le_{S}}. Ritorna il
 * nome interno e mette il pedice in *index: un intero positivo, o LETTER_INDEX meno
 * la lettera. Ritorna 0, senza leggere nulla, se ciò che segue non è il
 * nome di una relazione. */
static int relation_name(int *index) {
    ParserState before = parser_save();
    const char *kept = consumed;
    int braces = is_char('{'), name = 0;
    *index = 0;
    if (braces) next_token();
    for (size_t i = 0; i < sizeof relation_commands / sizeof *relation_commands && !name; i++)
        if (is_command(relation_commands[i])) name = RELATION_NAMES + (int)i;
    if (!name && is_command("leq")) name = RELATION_NAMES;
    if (!name) { parser_restore(before); consumed = kept; return 0; }
    next_token();
    if (is_char('_')) {
        next_token();
        int inner = is_char('{');
        if (inner) next_token();
        if (token.kind == T_LETTER) *index = LETTER_INDEX - token.ch;
        else if (token.kind == T_NUM && token.value >= 1 && token.value <= INT_MAX && (inner || token.digits==1)) *index = (int)token.value;
        else syntax("as the subscript of a relation a letter or a representable positive integer is needed; more digits require braces");
        next_token();
        if (inner) expect_char('}', "} is missing");
    }
    if (braces) expect_char('}', "} is missing");
    return name;
}

/* name: legge un nome, con il suo pedice, e lo supera. Ritorna il nome
 * interno e mette il pedice in *index; ritorna 0, senza leggere nulla, se il
 * token corrente non è un nome. Il nome può essere anche quello di una
 * relazione scritta con un comando, \le (relation_name()).
 *
 * Se letter non è NULL, il pedice può essere anche una lettera, X_{i}: è
 * l'indice di una famiglia di parti (17p), e va in *letter, con *index a 0.
 * Altrimenti *letter resta 0. */
static int abstract_name_or_section(int *index, int *letter) {
    int name = token.kind == T_LETTER ? token.ch : 0;
    *index = 0;
    if (letter) *letter = 0;
    for (size_t i = 0; !name && i < sizeof greek_letters / sizeof *greek_letters; i++)
        if (is_command(greek_letters[i])) name = GREEK_NAMES + (int)i;
    if (!name) return relation_name(index);
    next_token();
    if (!is_char('_')) return name;

    /* Il pedice numerico e un indice, non un numero del dominio. Int puo
     * rappresentarlo senza troncamento; piu cifre richiedono le graffe di
     * LaTeX. Lo zero esplicito ha il codice ZERO_INDEX, distinto da nessun
     * pedice. Dove e ammessa, una lettera indica una famiglia di parti. */
    next_token();
    int braces = is_char('{');
    if (braces) next_token();
    if (letter && token.kind == T_LETTER) *letter = token.ch;
    else if (token.kind != T_NUM || token.value < 0 || token.value > INT_MAX || (!braces && token.digits!=1))
        syntax("as the subscript of a name a representable non-negative integer is needed; more digits require braces");
    else *index = token.value ? (int)token.value : ZERO_INDEX;
    next_token();
    if (braces) expect_char('}', "} is missing");
    return name;
}

/* Come abstract_name_or_section(), con il solo pedice numerico. */
static int abstract_name(int *index) { return abstract_name_or_section(index, NULL); }

/* Un nome che l'enunciato dà a un insieme, G = \{...\} (17p): ogni G scritto
 * dopo vuol dire term. starred dice se il nome ha l'asterisco, R^{*}, che lo
 * distingue da R. */
typedef struct {
    int name, index, starred;
    SetTerm *term;
} Definition;

/* Le definizioni dell'enunciato in corso. */
static Definition definitions[MAX_DEFINITIONS];
static int definition_count;

/* Ritorna la definizione del nome name, con pedice index e asterisco se
 * starred, o NULL. */
static const Definition *definition_find(int name, int index, int starred) {
    for (int i = 0; i < definition_count; i++)
        if (definitions[i].name == name && definitions[i].index == index && definitions[i].starred == starred) return &definitions[i];
    return NULL;
}

/* Aggiunge un insieme completo dopo la crescita del deposito. Gli indici
 * validi restano inferiori a TRUTH; un errore non pubblica una cella nuova. */
static int sort_append(SortData value) {
    if (sort_count==INT_MAX || !work_reserve((void **)&sort_data,&sort_capacity,(size_t)sort_count+1,sizeof *sort_data)) {
        syntax(OUT_OF_MEMORY);return -1;
    }
    int id=sort_count++;sort_data[id]=value;return id;
}

/* Ritorna il posto nel vettore degli insiemi della lettera letter e pedice
 * sub (17w: positivo, o 0 se non c'è), registrandolo se è nuovo. Una
 * lettera che non può indicare un insieme è un errore: una minuscola, o il
 * nome di una parte, di una relazione o di un insieme definito (17p). */
static int sort_index_sub(int letter, int sub) {
    if (letter >= 128 || !isupper(letter) || symbol_find(letter, sub) >= 0 || definition_find(letter, sub, 0)) {
        syntax("a set is needed: a capital letter that has not been declared as a subset or as a relation");
        return 0;
    }
    for (int i = 0; i < sort_count; i++)
        if (sort_data[i].kind == SORT_PLAIN && sort_data[i].name == letter && sort_data[i].index == sub) return i;
    int id=sort_append((SortData){letter,sub,SORT_PLAIN,-1,-1,-1});
    return id<0?0:id;
}

/* Come sort_index_sub(), per una lettera senza pedice. */
static int sort_index(int letter) { return sort_index_sub(letter, 0); }

/* 17v. Ritorna il posto dell'insieme qualsiasi di lettera letter, senza
 * pedice, o -1 se l'enunciato non l'ha ancora nominato. Non registra
 * nulla. */
static int sort_index_find(int letter) {
    for (int i = 0; i < sort_count; i++)
        if (sort_data[i].kind == SORT_PLAIN && sort_data[i].name == letter && !sort_data[i].index) return i;
    return -1;
}

/* 17v. Ritorna il posto dell'insieme di tipo kind costruito su base (e
 * target, per le applicazioni; -1 per le parti), o -1 se l'enunciato non lo
 * ha ancora nominato. */
static int sort_derived_find(SortKind kind, int base, int target) {
    for (int i = 0; i < sort_count; i++)
        if (sort_data[i].kind == kind && sort_data[i].base == base && sort_data[i].target == target) return i;
    return -1;
}

/* 17v. Ritorna il posto dell'insieme delle parti di base (kind SORT_PARTS,
 * target -1) o delle applicazioni da base a target (SORT_MAPS),
 * registrandolo, con il suo simbolo di struttura, se è nuovo.
 *
 * Il simbolo di struttura ha due argomenti. Per le parti è l'appartenenza,
 * una relazione tra base e l'insieme nuovo: (t, X) vale quando t sta in X.
 * Per le applicazioni è l'applicazione stessa, dall'insieme nuovo e da base
 * a target: (f, x) vale f(x). Il suo nome interno e -1 meno l'indice
 * dell'insieme: resta distinto dai nomi e dai numerali positivi anche
 * quando il numero di insiemi supera i vecchi intervalli dei codici. */
static int sort_derived(SortKind kind, int base, int target) {
    int found = sort_derived_find(kind, base, target);
    if (found >= 0) return found;
    int i=sort_append((SortData){0,0,kind,base,target,symbol_count});
    if (i<0) return 0;
    Symbol structure = {-1-i, 0, 2, {kind == SORT_PARTS ? base : i, kind == SORT_PARTS ? i : base},
                        kind == SORT_PARTS ? TRUTH : target, 0, 0};
    symbol_add(structure);
    return i;
}

/* 17v. Ritorna il posto dell'insieme di cui il simbolo symbol è il simbolo
 * di struttura, o -1 se non lo è di nessuno. */
static int symbol_structure(int symbol) {
    int sort = symbol >= 0 && symbols[symbol].name<0 ? -1-symbols[symbol].name : -1;
    return sort >= 0 && sort < sort_count && sort_data[sort].symbol == symbol ? sort : -1;
}

static int abstract_power_sort(void);

/* Set: legge la lettera di un insieme qualsiasi, con il suo pedice se c'è
 * (17w: S_{12}, intero positivo), e la supera. Ritorna il suo posto in
 * sort_data[]. Anche \mathcal{P}(Set), l'insieme delle parti preso come
 * insieme di oggetti (17v): il codominio di un'applicazione a valori parti,
 * l'insieme di una famiglia di parti, una componente di un prodotto.
 *
 * Un nome tra graffe, {\le}, che i libri usano per una relazione scritta
 * tra gli elementi, qui non è un insieme: ha un motivo a sé, perché il
 * verdetto dica che cosa manca. */
static int abstract_sort(void) {
    if (is_command("mathcal")) return sort_derived(SORT_PARTS, abstract_power_sort(), -1);
    if (is_char('{'))
        syntax("a relation with a name in braces, {\\le}, written between the elements as x \\le y, is not handled: write (x, y) \\in R");
    int letter = token.kind == T_LETTER ? token.ch : 0, sub = 0;
    if (letter) next_token();
    if (letter && is_char('_')) {
        next_token();
        int braces = is_char('{');
        if (braces) next_token();
        if (token.kind == T_NUM && token.value >= 1 && token.value <= INT_MAX && (braces || token.digits==1)) { sub = (int)token.value; next_token(); }
        else syntax("a set subscript needs a representable positive integer; more digits need braces");
        if (braces) expect_char('}', "} is missing");
    }
    return sort_index_sub(letter, sub);
}

/* Ritorna un nuovo elemento: il simbolo symbol applicato ad a e b, oppure,
 * con symbol = -1, la variabile di posto slot. */
static Elem *elem_new(int symbol, int slot, Elem *a, Elem *b) {
    static Elem spare;
    Elem *e = arena_node(sizeof(Elem));
    if (failure == OUT_OF_MEMORY) syntax(OUT_OF_MEMORY);  /* la lettura finisce qui (sentence_new()) */

    /* Il nodo di riserva è uno solo: non può essere argomento di sé
     * stesso, o chi lo visita non finisce più. */
    if (!e) {
        e = &spare;
        if (a == e || b == e) a = b = NULL;
    }
    *e = (Elem){symbol, slot, {a, b}};
    return e;
}

/* Ritorna l'insieme a cui appartiene e: quello della variabile, che può
 * essere -1 (non ancora noto), o il codominio del simbolo.
 *
 * Una variabile che non esiste non sta in nessun insieme: dopo un errore il
 * lettore ritorna come segnaposto la variabile di posto 0, anche quando
 * l'enunciato non ne ha ancora nessuna. Chi ne chiedeva l'insieme senza
 * guardare l'errore (un elenco tra graffe) leggeva una cella che non c'è:
 * su un enunciato danneggiato, il primo di un file, il programma si fermava. */
static int elem_sort(const Elem *e) {
    if (e->symbol >= 0) return symbols[e->symbol].range;
    return e->slot >= 0 && e->slot < slot_count ? slot_data[e->slot].sort : -1;
}

/* Controlla che e sia un elemento dell'insieme sort. Una variabile che non
 * sa ancora dove varia lo impara qui; una che non esiste (elem_sort()) no. */
static void elem_expect(const Elem *e, int sort) {
    if (e->symbol < 0 && e->slot >= 0 && e->slot < slot_count && slot_data[e->slot].sort < 0) slot_data[e->slot].sort = sort;
    if (elem_sort(e) != sort) syntax("an element is used where an element of another set is needed");
}

/* Ritorna un nuovo nodo di tipo kind con componenti a e b, il cui testo va
 * da start alla fine dell'ultimo token già letto. */
static Sentence *sentence_new(SentenceKind kind, Sentence *a, Sentence *b, const char *start) {
    static Sentence spare;
    Sentence *s = arena_node(sizeof(Sentence));

    /* A memoria finita la lettura finisce qui: il testo non ha altri token,
     * e chi stava leggendo ritorna chiedendo ancora pochi nodi, che la
     * riserva dell'arena gli dà (arena_node()). */
    if (failure == OUT_OF_MEMORY) syntax(OUT_OF_MEMORY);

    /* Ad arena piena il nodo di riserva è uno solo: non può essere una
     * componente di sé stesso. Una congiunzione del nodo di riserva con sé
     * stesso era un albero senza fine (un milione di congiunzioni, o 22
     * \exists! uno dentro l'altro, fermavano il programma in chi lo
     * visitava): allora diventa la condizione vera, senza componenti, che
     * ogni visita sa attraversare. L'errore è in `failure`, e chi ha letto
     * lo controlla prima di usare l'albero. */
    if (!s) {
        s = &spare;
        if (a == s || b == s) { kind = S_TRUE; a = b = NULL; }
    }
    memset(s, 0, sizeof *s);
    s->kind = kind;
    s->a = a;
    s->b = b;
    s->start = start;
    s->end = consumed;
    return s;
}

static Elem *abstract_term(void);
static int abstract_tuple(Elem **out, int count);
static Sentence *abstract_formula(void);
static Sentence *abstract_unary(void);

/* Il simbolo symbol applicato ai suoi argomenti, che seguono: il nome è già
 * stato letto. Ogni argomento sta nel suo insieme; una coppia (17p) dà due
 * argomenti: f(x), con x \in S \times T, è f(x_{1}, x_{2}). */
static Elem *abstract_application(int symbol) {
    Elem *e = elem_new(symbol, 0, NULL, NULL), *arg[MAX_ARITY];
    if (symbols[symbol].arity == 0) return e;
    if (token.kind != T_OPEN) { syntax("a declared map must be written with its arguments, f(x)"); return e; }

    /* Le parentesi sono quelle dell'applicazione: dentro, dei membri
     * separati da virgole, ognuno con le sue componenti. */
    int count = 0;
    next_token();
    for (;;) {
        int got = abstract_tuple(arg, count);
        if (!got) break;
        count = got;
        if (!is_char(',')) break;
        next_token();
    }
    if (token.kind == T_CLOSE) next_token(); else syntax("the closing parenthesis is missing");
    if (!syntax_error && count != symbols[symbol].arity)
        syntax("a map must be written with as many arguments as its declaration has");
    for (int i = 0; i < symbols[symbol].arity && !syntax_error; i++) {
        e->arg[i] = arg[i];
        elem_expect(e->arg[i], symbols[symbol].domain[i]);
    }
    return e;
}

/* 17v. Se e è un elemento di un insieme di applicazioni, T^{S}, ed è
 * seguito da un argomento tra parentesi, f(x), ritorna l'applicazione di e
 * a quell'argomento, scritta con il simbolo di struttura dell'insieme;
 * altrimenti ritorna e. L'argomento sta nel dominio, S. */
static Elem *abstract_apply_object(Elem *e) {
    int sort = elem_sort(e);
    if (sort < 0 || sort>=sort_count || sort_data[sort].kind != SORT_MAPS || token.kind != T_OPEN) return e;
    next_token();
    Elem *point = abstract_term();
    if (token.kind == T_CLOSE) next_token(); else syntax("the closing parenthesis is missing");
    if (!syntax_error) elem_expect(point, sort_data[sort].base);
    return elem_new(sort_data[sort].symbol, 0, e, point);
}

/* 17v. Le parti scritte come insiemi dove serve un elemento di un insieme
 * di parti, \emptyset \notin F o (\{a\}, X) \in R: a ognuna il lettore dà
 * una variabile nuova Z, e quando la condizione elementare in cui sta è
 * letta la avvolge in \forall Z\ (Z = E \implies ...), con E l'insieme
 * scritto (describe_wrap()). describe_allowed è più di 0 mentre si legge una
 * condizione elementare, dove questa lettura è ammessa. */
static int describe_slot[MAX_DESCRIBED];
static SetTerm *describe_term[MAX_DESCRIBED];
static int describe_count, describe_allowed;

/* 17v. Gli insiemi che l'enunciato scrive come parti, dove serve un
 * elemento di un insieme di parti: il capitolo 28 li usa per le sue
 * comprensioni (28n), perché sono le parti di cui l'enunciato parla. */
static const SetTerm *part_template[MAX_TEMPLATES];
static int part_template_count;

static Elem *abstract_described(void);

/* 17v. Le lettere nuove di un insieme dato da una regola come \{X \cap Y
 * \mid X \in F_{1} \land Y \in F_{2}\} (abstract_replacement()): mentre se ne
 * legge la condizione, una lettera che non vuol dire nulla, scritta dove
 * serve un elemento, diventa una variabile di quell'insieme, e impara il
 * suo insieme dall'uso. NULL fuori da una di queste condizioni. */
typedef struct {
    int slot[MAX_ARITY];  /* le variabili nuove, nell'ordine in cui compaiono */
    int slots;
} ReplaceFrame;
static ReplaceFrame *replace_frame;

static int slot_new(int letter, int index, int sort);

/* 17v. Ritorna il simbolo del numero value, scritto dove serve un elemento:
 * un elemento con un nome dell'insieme dei numeri dell'enunciato
 * (SORT_NUMBERS), che nasce con il primo numero. Due numeri diversi sono due
 * elementi diversi; il capitolo 28 lo sa (28m), perché nei modelli la loro
 * tabella è fissata. */
static int numeral_symbol(long long value) {
    if (value < 0 || value >= MAX_NUMERAL) { syntax("a small natural number is recognized as an element"); return 0; }
    int found = symbol_find(NUMERAL_NAMES + (int)value, 0), sort = -1;
    if (found >= 0) return found;
    for (int i = 0; i < sort_count && sort < 0; i++)
        if (sort_data[i].kind == SORT_NUMBERS) sort = i;
    if (sort < 0) {
        sort=sort_append((SortData){0,0,SORT_NUMBERS,-1,-1,-1});
        if (sort<0) return 0;
    }
    symbol_add((Symbol){NUMERAL_NAMES + (int)value, 0, 0, {0, 0}, sort, 0, 0});
    return symbol_find(NUMERAL_NAMES + (int)value, 0);
}



/* factor: vedi la grammatica in testa al paragrafo. */
static Elem *abstract_factor(void) {
    /* 17v. Un insieme scritto dove serve un elemento: una parte. */
    if (describe_allowed && (is_command("emptyset") || is_command("varnothing") || is_char(ESCAPED + '{') || is_command("mathcal")))
        return abstract_described();

    /* 17v. Un numero: un elemento dell'insieme dei numeri dell'enunciato. */
    if (token.kind == T_NUM) {
        int symbol = numeral_symbol(token.value);
        next_token();
        return elem_new(symbol, 0, NULL, NULL);
    }
    if (token.kind == T_OPEN) {
        next_token();
        Elem *inner = abstract_term();
        if (token.kind == T_CLOSE) next_token(); else syntax("the closing parenthesis is missing");
        return inner;
    }

    /* Un nome: una variabile in vista, o un simbolo dichiarato. */
    int index, name = abstract_name(&index);
    int slot = name ? visible_find(name, index) : -1, symbol = name ? symbol_find(name, index) : -1;

    /* 17v. Una lettera nuova nella condizione di \{E \mid C\}. */
    if (slot < 0 && symbol < 0 && replace_frame && name < 128 && name && !definition_find(name, index, 0)) {
        int fresh = 1;
        for (int i = 0; i < sort_count; i++) fresh = fresh && (index != sort_data[i].index || sort_data[i].name != name);
        if (fresh && replace_frame->slots < MAX_ARITY) {
            slot = slot_new(name, index, -1);
            if (slot >= 0) {
                visible_push(slot);
                replace_frame->slot[replace_frame->slots++] = slot;
            }
        }
    }
    if (slot >= 0) return abstract_apply_object(elem_new(-1, slot, NULL, NULL));
    if (symbol < 0 || symbols[symbol].range == TRUTH) {
        syntax(name && !index && (pair_find(name) >= 0 || (symbol_find(name, 1) >= 0 && symbols[symbol_find(name, 1)].paired))
                   ? "a pair is written where an element is needed: its components are x_{1} and x_{2}"
               : name ? "a letter is neither quantified nor declared as an element or a map"
                      : "an element is needed: a letter, a map f(x), or an operation in parentheses");
        return elem_new(-1, 0, NULL, NULL);
    }
    return abstract_application(symbol);
}

/* term := factor [ operazione factor ] */
static Elem *abstract_term(void) {
    Elem *left = abstract_factor();
    int name = operation_name(), symbol = name ? symbol_find(name, 0) : -1;
    if (symbol < 0) return left;
    next_token();
    Elem *right = abstract_factor();
    elem_expect(left, symbols[symbol].domain[0]);
    elem_expect(right, symbols[symbol].domain[1]);
    return elem_new(symbol, 0, left, right);
}

/* side := term | '(' side ',' side ')' | coppia
 *
 * Legge un membro: un elemento, una coppia, una coppia di coppie (17p). Ne
 * mette le componenti in out[], appiattite, dal posto count in poi, e
 * ritorna quante sono in tutto; 0 se ciò che segue non si legge così. Una
 * coppia può avere un nome: una variabile che varia in un prodotto, o il
 * valore di un'applicazione a valori in un prodotto (17p).
 *
 * Una parentesi aperta può cominciare una coppia o un elemento, (a \perp b)
 * \perp c: si prova la coppia e, se dopo il primo membro non c'è la
 * virgola, si torna indietro. */
static int abstract_tuple(Elem **out, int count) {
    size_t levels = stack_chain_levels;  /* Il conto delle catene da rimettere, se si torna indietro. */
    if (token.kind == T_OPEN) {
        ParserState before = parser_save();
        const char *kept = consumed;
        next_token();
        int inner = abstract_tuple(out, count);
        if (inner && !syntax_error && is_char(',')) {
            next_token();
            inner = abstract_tuple(out, inner);
            if (token.kind == T_CLOSE) next_token(); else syntax("the closing parenthesis of a pair is missing");
            return syntax_error ? 0 : inner;
        }

        /* Una coppia con un nome tra parentesi, (x), è ancora una coppia. */
        if (inner > count + 1 && !syntax_error && token.kind == T_CLOSE) {
            next_token();
            return inner;
        }
        parser_restore(before);
        consumed = kept;
        stack_chain_levels = levels;  /* ciò che si rilegge non si conta due volte (reader_back()) */
    }

    /* Una coppia con un nome: la variabile, o l'applicazione f(...) i cui
     * valori sono coppie, che dà le sue due componenti. */
    if (token.kind == T_LETTER) {
        ParserState before = parser_save();
        const char *kept = consumed;
        int index, name = abstract_name(&index), pair = index ? -1 : pair_find(name);
        int map = !index && visible_find(name, 0) < 0 && symbol_find(name, 0) < 0 && pair < 0 ? symbol_find(name, 1) : -1;
        if (pair >= 0 && count + 2 <= MAX_ARITY) {
            out[count] = elem_new(-1, pair, NULL, NULL);
            out[count + 1] = elem_new(-1, slot_data[pair].pair, NULL, NULL);
            return count + 2;
        }
        if (map >= 0 && symbols[map].paired == 1 && count + 2 <= MAX_ARITY) {
            /* f(...) con f a valori in un prodotto: le sue due componenti,
             * f_{1} e f_{2}, con gli stessi argomenti. f_{2} è dichiarata
             * subito dopo f_{1} (abstract_declaration()). */
            Elem *first = abstract_application(map);
            if (syntax_error) return 0;
            out[count] = first;
            out[count + 1] = elem_new(map + 1, 0, first->arg[0], first->arg[1]);
            return count + 2;
        }
        parser_restore(before);
        consumed = kept;
        stack_chain_levels = levels;
    }
    if (count == MAX_ARITY) {
        syntax("a side has at most four components: a pair of pairs");
        return 0;
    }
    out[count] = abstract_term();
    return syntax_error ? 0 : count + 1;
}

static int set_term_lists(const SetTerm *t, int slot);

/* Ritorna 1 se la condizione s, negata se negated, obbliga la variabile di
 * posto slot a comparire come membro di una parte, di una relazione o di un
 * insieme scritto come nei libri (17p): cioè se ogni volta che s (o la sua
 * negazione) è vera, lo è una di quelle appartenenze. Le regole sono quelle
 * di imposes_membership() (17m), e la risposta 0 vuol dire solo "non
 * risulta". Un "esiste un solo x" impone ciò che impone "esiste x". */
static int sentence_forces(const Sentence *s, int negated, int slot) {
    switch (s->kind) {
    case S_HOLDS:
        for (int i = 0; i < 2; i++)
            if (s->left->arg[i] && s->left->arg[i]->symbol < 0 && s->left->arg[i]->slot == slot) return !negated;
        return 0;
    case S_MEMBER:
        /* Ogni insieme di 17p ha i suoi membri in un insieme qualsiasi, o in
         * un prodotto di insiemi: chi vi appartiene sta lì. */
        for (int i = 0; i < s->items; i++)
            if (s->item[i]->symbol < 0 && s->item[i]->slot == slot) return !negated;
        return 0;
    case S_SAME: case S_INCLUDED:
        /* 17v. \{a\} = E e \{a\} \subseteq E dicono che a sta in E, e E = \{a\}
         * lo stesso: a è un membro di un insieme, che sta in un insieme
         * qualsiasi o in un prodotto. */
        return !negated && (set_term_lists(s->set, slot) || (s->kind == S_SAME && set_term_lists(s->other, slot)));
    case S_NOT:
        return sentence_forces(s->a, !negated, slot);
    case S_AND: case S_OR: case S_IMPLIES: {
        int left = sentence_forces(s->a, s->kind == S_IMPLIES ? !negated : negated, slot);
        int right = sentence_forces(s->b, negated, slot);
        return (s->kind == S_AND) != negated ? left || right : left && right;
    }
    case S_FORALL: case S_EXISTS:
        return (s->kind == S_EXISTS) != negated && sentence_forces(s->a, negated, slot);
    case S_FORALL_PART: case S_EXISTS_PART:
        /* 17u. Una parte c'è sempre, anche di un insieme vuoto (il vuoto):
         * vero o falso, "per ogni" o "esiste", il quantificatore lo è per
         * qualche parte, e lì la condizione impone ciò che impone. */
        return sentence_forces(s->a, negated, slot);
    case S_UNIQUE:
        return !negated && sentence_forces(s->a, 0, slot);
    default:
        return 0;
    }
}

/* lettera [ '_' indice ]: legge il nome di una variabile, con il suo pedice,
 * e lo supera. Ritorna la lettera e mette il pedice in *index; ritorna 0,
 * senza leggere nulla, se il token corrente non è una lettera. */
static int abstract_letter(int *index) {
    *index = 0;
    return token.kind == T_LETTER ? abstract_name(index) : 0;
}

/* Quante condizioni di un insieme dato da una regola (17p) il lettore sta
 * leggendo una dentro l'altra. Lì una lettera può legare di nuovo una
 * variabile già in vista: \forall x, y\ ((x, y) \in \{(x, z) \mid \exists
 * y\ ...\}) è come i libri scrivono la composizione. Fuori no, come sempre
 * in 17o: la dimostrazione e il certificato scrivono le variabili con la loro
 * lettera, e due variabili con la stessa lettera una dentro l'altra
 * potrebbero confondersi. Dentro le graffe non succede, perché lo
 * svolgimento (17q) dà a ogni quantificatore di quella condizione una
 * lettera nuova. */
static int builder_depth;

/* Ritorna il posto di una variabile nuova, di lettera letter, pedice index
 * e insieme sort (-1 se lo imparerà dall'uso), senza metterla in vista; -1
 * dopo un errore di allocazione o di rappresentazione degli indici. */
static int slot_new(int letter, int index, int sort) {
    if (slot_count == INT_MAX) {
        work_allocation_failed = 1; fail(OUT_OF_MEMORY); syntax(OUT_OF_MEMORY); return -1;
    }
    size_t need = (size_t)slot_count + 1;
    if (!work_reserve((void **)&slot_data, &slot_capacity, need, sizeof *slot_data) ||
        !work_reserve((void **)&unfold_to, &unfold_capacity, need, sizeof *unfold_to)) {
        syntax(OUT_OF_MEMORY); return -1;
    }
    slot_data[slot_count] = (SlotState){letter, index, sort, -1};
    unfold_to[slot_count] = NULL;
    return slot_count++;
}

/* Ritorna 1 se il nome letter, con il pedice index, ha già un significato
 * nel punto che il lettore sta leggendo: è un simbolo, o una variabile in
 * vista (vedi builder_depth). */
static int name_taken(int letter, int index) {
    return (!builder_depth && visible_find(letter, index) >= 0) || symbol_find(letter, index) >= 0;
}

/* Lega la lettera letter, con il pedice index, a una variabile nuova
 * dell'insieme sort (-1 se lo imparerà dall'uso), e la mette in vista.
 * Ritorna il suo posto, o -1 dopo un errore: una lettera che in quel punto
 * ha già un significato, o troppe variabili. */
static int slot_bind(int letter, int index, int sort) {
    if (name_taken(letter, index)) {
        syntax("the same letter has two meanings at the same point of the statement");
        return -1;
    }
    int slot = slot_new(letter, index, sort);
    if (slot >= 0) visible_push(slot);
    return slot;
}

/* 17p. Fa della variabile di posto slot, che si chiama x, senza pedice, la
 * prima componente di una coppia x \in S \times T: le componenti si
 * chiamano x_{1} e x_{2}, e la seconda varia nell'insieme second (-1 se lo
 * imparerà dall'uso). Ritorna il posto della seconda, o -1 dopo un errore:
 * x con un pedice, o un x_{1} o un x_{2} che ha già un significato. */
static int pair_make(int slot, int second) {
    int letter = slot_data[slot].letter;
    if (slot_data[slot].index || slot_data[slot].pair >= 0 || name_taken(letter, 1) || name_taken(letter, 2)) {
        syntax("a variable ranging over a product, x \\in S \\times T, has components x_{1} and x_{2}: x must not have a subscript, and x_{1} and x_{2} must not already have a meaning");
        return -1;
    }
    int other = slot_new(letter, 2, second);
    if (other < 0) return -1;
    slot_data[slot].index = 1;
    slot_data[slot].pair = other;
    return other;
}

/* 17p. Se il membro items[] ha meno componenti di quante ne chiede un
 * insieme (arity), e le mancanti sono tante quante le sue variabili di cui
 * ancora non si sa l'insieme, quelle variabili sono coppie: \forall x, y\
 * ((x, y) \in R ...), con R una relazione tra coppie. Le trasforma, mette in
 * items[] il membro con tutte le componenti, e ritorna quante sono; se non è
 * così ritorna count, e items[] resta com'era.
 *
 * Il primo uso di una variabile senza insieme è sempre quello che glielo
 * dà, perché ogni altro uso lo chiede (elem_expect()): prima di qui x non è
 * stata letta come elemento da nessuna parte. */
static int tuple_widen(Elem **items, int count, int arity) {
    int unknown = 0, wide_count = 0;
    Elem *wide[MAX_ARITY];
    for (int i = 0; i < count; i++)
        unknown += items[i]->symbol < 0 && slot_data[items[i]->slot].sort < 0 && slot_data[items[i]->slot].pair < 0;
    if (!unknown || count + unknown != arity) return count;
    for (int i = 0; i < count; i++) {
        wide[wide_count++] = items[i];
        if (items[i]->symbol >= 0 || slot_data[items[i]->slot].sort >= 0 || slot_data[items[i]->slot].pair >= 0) continue;
        int second = pair_make(items[i]->slot, -1);
        if (second < 0) return count;
        wide[wide_count++] = elem_new(-1, second, NULL, NULL);
    }
    memcpy(items, wide, sizeof *items * (size_t)wide_count);
    return wide_count;
}

static SetTerm *abstract_range_term(int *sort);

/* \in range: legge l'insieme in cui varia una lettera, dopo \in. È una
 * parte dichiarata (allora *part è il suo simbolo e *sort il suo insieme),
 * oppure, se term non è NULL (17v), un insieme scritto come nei libri, come
 * F_{1} \cup F_{2} o un insieme definito dall'enunciato (allora *term è
 * quell'insieme e *sort l'insieme dei suoi membri), oppure un insieme
 * qualsiasi (*part è -1, e *term NULL). */
static void abstract_range(int *sort, int *part, SetTerm **term) {
    ParserState before = parser_save();
    const char *kept = consumed;
    int index, name = abstract_name(&index);
    *part = name ? symbol_find(name, index) : -1;
    if (term) *term = NULL;
    int operated = term && (is_command("cup") || is_command("cap") || is_command("setminus") || is_command("triangle") || is_char('^'));
    if (*part >= 0 && symbols[*part].range == TRUTH && symbols[*part].arity == 1 && !operated) {
        *sort = symbols[*part].domain[0];
        return;
    }
    *part = -1;
    parser_restore(before);
    consumed = kept;
    if (term && (*term = abstract_range_term(sort)) != NULL) return;
    *sort = abstract_sort();
}

/* \mathcal{P}(Set): legge l'insieme delle parti di un insieme qualsiasi, il
 * cui token corrente è \mathcal, e ritorna il posto dell'insieme. */
static int abstract_power_sort(void) {
    next_token();
    expect_char('{', "after \\mathcal, {P} is needed");
    if (token.kind != T_LETTER || token.ch != 'P') syntax("the only \\mathcal recognized is \\mathcal{P}, the power set");
    next_token();
    expect_char('}', "after \\mathcal, {P} is needed");
    if (token.kind == T_OPEN) next_token(); else syntax("after \\mathcal{P} the set in parentheses is needed");
    int sort = abstract_sort();
    if (token.kind == T_CLOSE) next_token(); else syntax("the closing parenthesis is missing");
    return sort;
}

/* Il punto da cui riprendere un tentativo di lettura. state/consumed
 * conservano il testo; i contatori delimitano i prefissi validi. first
 * copia i primi otto metadati, tail gli altri in un blocco immutabile
 * posseduto dall'arena: anche una copia di ReaderMark resta valida.
 * Le celle visibili e i simboli precedenti non cambiano nei tentativi;
 * i metadati degli slot invece possono imparare un insieme o una coppia. */
typedef struct {
    ParserState state;
    const char *consumed;
    int slots, sorts, visibles, symbols, templates;
    size_t chain_levels;  /* Anelli di catene contati fino a qui (capitolo 2). */
    SlotState first[8];
    const SlotState *tail;
} ReaderMark;

/* Salva il punto corrente e soltanto i metadati validi. I problemi piccoli
 * non allocano: il vecchio snapshot copiava 128 celle anche con un nome. */
static ReaderMark reader_mark(void) {
    ReaderMark mark = {0};
    mark.state = parser_save(); mark.consumed = consumed;
    mark.slots = slot_count; mark.sorts = sort_count;
    mark.visibles = visible_count; mark.symbols = symbol_count;
    mark.templates = part_template_count;
    mark.chain_levels = stack_chain_levels;
    size_t first = slot_count < 8 ? (size_t)slot_count : 8;
    if (first) memcpy(mark.first, slot_data, first * sizeof *slot_data);
    if (slot_count > 8) {
        SlotState *tail = work_arena_array((size_t)slot_count - 8, sizeof *tail);
        if (!tail) syntax(OUT_OF_MEMORY);
        else { memcpy(tail, slot_data + 8, ((size_t)slot_count - 8) * sizeof *tail); mark.tail = tail; }
    }
    return mark;
}

/* Ripristina un punto ottenuto da reader_mark(). Una crescita successiva
 * non invalida lo snapshot: contiene valori, mai indirizzi ai vettori. */
static void reader_back(const ReaderMark *mark) {
    parser_restore(mark->state);
    consumed = mark->consumed;
    slot_count = mark->slots; sort_count = mark->sorts;
    visible_count = mark->visibles; symbol_count = mark->symbols;
    part_template_count = mark->templates;

    /* Ciò che si rilegge dopo essere tornati indietro non va contato due
     * volte: con 15 parentesi una dentro l'altra, ognuna letta in tre
     * modi, 1100 unioni sembravano troppe. */
    stack_chain_levels = mark->chain_levels;
    size_t first = slot_count < 8 ? (size_t)slot_count : 8;
    if (first) memcpy(slot_data, mark->first, first * sizeof *slot_data);
    if (slot_count > 8) {
        if (!mark->tail) { syntax(OUT_OF_MEMORY); return; }
        memcpy(slot_data + 8, mark->tail, ((size_t)slot_count - 8) * sizeof *slot_data);
    }
}

/* 17p. LA NOTAZIONE DEI LIBRI: INSIEMI DI ELEMENTI E DI COPPIE
 *
 * I libri non scrivono "per ogni x, se x sta in X allora x sta in Y", ma
 * X \subseteq Y; non scrivono "t sta in f(X) se e solo se sta in f(Y), per
 * ogni t", ma f(X) = f(Y). Danno una relazione con una regola, R^{*} =
 * \{(y, x) \mid (x, y) \in R\}, ne compongono due come un insieme di coppie,
 * e ne confrontano due come insiemi. Questo paragrafo legge quella
 * notazione; il capitolo 28 non la vede, perché il paragrafo 17q la svolge
 * nelle sole condizioni di 17o, e il capitolo 28 (28h) ricontrolla lo
 * svolgimento calcolando sui modelli finiti tutti e due gli enunciati, quello
 * scritto e quello svolto.
 *
 * Gli insiemi scritti così (SetTerm, "termini d'insieme") sono insiemi di
 * elementi, cioè parti di un insieme qualsiasi, o di coppie, cioè relazioni;
 * i membri di una relazione tra coppie sono coppie di coppie. Un membro si
 * conta componente per componente: un elemento ne ha una, una coppia due,
 * una coppia di coppie quattro. La grammatica che si aggiunge a quella di
 * 17o:
 *
 *     unary     := ...
 *                | \exists! lettera [ \in range ] unary
 *                | Name '=' setterm                       (definizione)
 *                | name '_' '{' lettera '}' \subseteq Set   (famiglia, sotto \forall)
 *                | side (\in | \notin) setterm
 *                | setterm (= | \neq | \subseteq | \subsetneq | \supseteq | \supsetneq) setterm
 *                | '|' setterm '|' ('=' | \neq | \le | \ge | '<' | '>') intero   (17x)
 *     range     := ... | \subseteq Set | \in \mathcal{P}(Set)
 *     setterm   := setinter { (\cup | \setminus | \triangle) setinter }
 *     setinter  := setfactor { \cap setfactor }
 *     setfactor := '(' setterm ')' | \emptyset | Set
 *                | Name [ '^' '{' '*' '}' ]                (dichiarato, o definito)
 *                | name '_' '{' lettera '}'                (una parte di una famiglia)
 *                | name [ '^' '{' -1 '}' ] '(' setterm ')'   (immagine, controimmagine)
 *                | \{ term { ',' term } \}
 *                | \{ pattern [ \in product ] (\mid | ':') formula \}
 *                | (\bigcup | \bigcap) '_' '{' lettera \in range '}' setfactor
 *     pattern   := lettera [ '_' cifra ] | '(' pattern ',' pattern ')'
 *     product   := pfactor { \times pfactor },  pfactor := (Set | '(' product ')') [ '^' 2 ]
 *
 * Le convenzioni di lettura, che sono ciò che questo paragrafo decide:
 *
 *   - Una definizione G = \{...\}, tra le ipotesi, dà un nome a un insieme:
 *     ogni G scritto dopo è quell'insieme. Leggerla come un'ipotesi, "per
 *     ogni G, se G è quell'insieme allora P(G)", darebbe lo stesso
 *     enunciato, P(quell'insieme): l'abbreviazione è ciò che i libri
 *     intendono. È una definizione solo il nome nuovo, maiuscolo, di un
 *     insieme: R = \{...\} con R dichiarata è un'uguaglianza tra insiemi.
 *   - \{(x, y) \mid c\} è l'insieme delle coppie che soddisfano c. Le
 *     lettere dello schema sono legate qui. Il loro insieme, se non è
 *     scritto con \in A \times B, lo fissano le appartenenze di c, come per
 *     un quantificatore senza insieme (17m): c deve obbligare ogni lettera a
 *     stare in un insieme. Lo schema può ripetere una lettera: \{(x, x) \mid
 *     x \in S\} è la diagonale. x \in S, con S un insieme qualsiasi, dice
 *     solo che x è un elemento di S.
 *   - f(E), con E un insieme di elementi del dominio di f, è l'immagine: t
 *     sta in f(E) se t = f(x) per qualche x di E. f^{-1}(E) è la
 *     controimmagine: x vi sta se f(x) sta in E. f(S), con S il dominio, è
 *     l'immagine di tutto S.
 *   - \forall X \subseteq S, o \forall X \in \mathcal{P}(S), dove vale quanto
 *     una dichiarazione (gli stessi posti di \forall f \in T^{S}, 17o),
 *     dichiara una parte qualsiasi di S. Altrove, e \exists X \subseteq S
 *     ovunque, è un quantificatore su parti: vedi 17u.
 *   - \forall i \in I\ (X_{i} \subseteq S) dichiara una famiglia di parti di
 *     S indicizzata da I. Per il capitolo 28 è una relazione tra S e I:
 *     x \in X_{i} vuol dire che x e i sono in relazione. \bigcup_{i \in I}
 *     E è l'insieme di ciò che sta in E per qualche i, \bigcap per ogni i.
 *   - \exists! x \in S\ P: esiste un x di S con P, e ogni z di S con P è x.
 *   - Due insiemi sono uguali quando hanno gli stessi membri. E \subsetneq F
 *     vuol dire E \subseteq F e qualche membro di F che non sta in E.
 *
 * Ogni termine d'insieme ha un'arità e un insieme per ogni componente, e il
 * lettore controlla che due insiemi confrontati, o un insieme e il membro
 * che gli si attribuisce, li abbiano uguali. L'insieme vuoto prende i suoi
 * da ciò con cui è confrontato.
 */

/* Tipi di termine d'insieme.
 *
 * Warning: se aggiungi un tipo, aggiungi il ramo che lo legge in
 * abstract_set_factor(), il suo svolgimento in unfold_member() (17q) e il
 * suo calcolo in book_member() (28h). */
typedef enum {
    ST_SYMBOL,      /* una parte o una relazione dichiarata: symbol */
    ST_SECTION,     /* X_{i}: ciò che la famiglia symbol mette in relazione con
                       l'indice item[0] */
    ST_SORT,        /* un insieme qualsiasi, tutto: sort[0] */
    ST_EMPTY,       /* l'insieme vuoto */
    ST_LIST,        /* \{item[0], ..., item[items - 1]\} */
    ST_BUILDER,     /* \{schema | condition\}: lo schema è item[], una variabile
                       per componente; le variabili, senza ripetizioni, bound[] */
    ST_IMAGE,       /* l'immagine di a attraverso l'applicazione symbol; con
                       items = 1 (17v) l'applicazione è l'elemento item[0] di un
                       insieme T^{S}, e symbol è il simbolo di struttura */
    ST_PREIMAGE,    /* la controimmagine di a, allo stesso modo */
    ST_UNION, ST_INTER, ST_DIFF, ST_SYMDIFF,  /* a op b */
    ST_BIG_UNION,   /* l'unione degli a al variare dell'indice, la variabile
                       bound[0]; se symbol >= 0 l'indice varia nella parte
                       symbol, se b c'è (17v) nell'insieme b */
    ST_BIG_INTER,   /* l'intersezione, allo stesso modo */
    ST_PART,        /* 17v: l'elemento item[0] di un insieme \mathcal{P}(S),
                       preso come la parte di S che è; symbol è l'appartenenza */
    ST_POWERSET,    /* 17v: \mathcal{P}(a), le parti contenute in a, come
                       elementi di \mathcal{P}(S); symbol è l'appartenenza */
    ST_DESCRIBE,    /* 17v: l'insieme b, in cui la variabile bound[0], una
                       parte, è la parte uguale all'insieme a: t vi sta se
                       \forall Z\ (Z = a \implies t \in b). Lo crea un elenco
                       di parti scritte come insiemi, \{\emptyset\} */
    ST_REPLACE,     /* 17v: \{E \mid C\}, gli E al variare delle variabili
                       bound[] che rendono vera condition. E è l'insieme a,
                       e i membri sono parti; oppure, con items = 1, è
                       l'elemento item[0] */
    ST_TUPLES       /* 17v: un elenco di items membri di arity componenti,
                       \{(1, 1), (1, 2)\}: la componente i del membro k è
                       tuple[k * arity + i] */
} SetTermKind;

/* Un termine d'insieme (17p): un insieme di elementi o di coppie scritto
 * come nei libri. I suoi membri hanno `arity` componenti, la componente i
 * nell'insieme sort[i] (un posto in sort_data[]). arity è 0 solo per un
 * insieme vuoto che non è ancora stato confrontato con nulla. I campi non
 * usati dal tipo sono zero, symbol è -1. I nodi vivono nell'arena e non
 * cambiano dopo la lettura: un termine definito si usa dove serve senza
 * copiarlo. */
struct SetTerm {
    SetTermKind kind;
    int arity;
    int sort[MAX_ARITY];
    int symbol;             /* vedi i tipi; -1 dove non serve */
    SetTerm *a, *b;         /* gli operandi */
    Elem *item[MAX_ARITY];  /* ST_LIST: gli elementi. ST_SECTION: l'indice.
                               ST_BUILDER: lo schema */
    int items;
    int bound[MAX_ARITY];   /* ST_BUILDER: le variabili dello schema.
                               ST_BIG_*: l'indice, in bound[0] */
    int bounds;
    Sentence *condition;    /* ST_BUILDER: la condizione */
    Elem **tuple;           /* 17v, ST_TUPLES: i membri, nell'arena */
};

/* 17v. Ritorna 1 se t è un elenco \{a, b\} tra i cui elementi c'è la
 * variabile di posto slot (vedi sentence_forces()). */
static int set_term_lists(const SetTerm *t, int slot) {
    for (int i = 0; t->kind == ST_LIST && i < t->items; i++)
        if (t->item[i]->symbol < 0 && t->item[i]->slot == slot) return 1;
    return 0;
}

/* Il posto dell'indice dell'ultima famiglia di parti dichiarata
 * (\forall i \in I\ (X_{i} \subseteq S)), o -1: serve al quantificatore di
 * i per riconoscere che contiene solo la dichiarazione. */
static int family_slot;

/* Ritorna un nuovo termine d'insieme di tipo kind, senza membri finché chi
 * lo costruisce non gli dà arità e insiemi. Come elem_new(), se l'arena è
 * piena ritorna un nodo di riserva. */
static SetTerm *set_term_new(SetTermKind kind) {
    static SetTerm spare;
    SetTerm *t = arena_node(sizeof(SetTerm));
    if (failure == OUT_OF_MEMORY) syntax(OUT_OF_MEMORY);  /* la lettura finisce qui (sentence_new()) */
    if (!t) t = &spare;
    memset(t, 0, sizeof *t);
    t->kind = kind;
    t->symbol = -1;
    return t;
}

/* Dà a t l'arità e gli insiemi di model. */
static void set_term_shape(SetTerm *t, const SetTerm *model) {
    t->arity = model->arity;
    memcpy(t->sort, model->sort, sizeof t->sort);
}

/* 17v. Quando si sa di quale insieme di parti è elemento la variabile della
 * descrizione d (ST_DESCRIBE), dà all'insieme scritto che la descrive, se è
 * \emptyset, i membri di quell'insieme, e controlla che sia una parte dello
 * stesso insieme. Prima non fa nulla. */
static void describe_settle(SetTerm *d) {
    int sort = slot_data[d->bound[0]].sort;
    if (sort < 0 || syntax_error) return;
    if (sort>=sort_count || sort_data[sort].kind != SORT_PARTS) { syntax("a set is written where an element that is not a subset is needed"); return; }
    if (!d->a->arity) { d->a->arity = 1; d->a->sort[0] = sort_data[sort].base; }
    if (d->a->sort[0] != sort_data[sort].base) syntax("a set is written where a subset of another set is needed");
}

/* 17v. Dà all'elenco t, i cui elementi non sanno ancora in quale insieme
 * stanno, l'insieme sort: lo imparano i suoi elementi. Per un termine che
 * non è un elenco controlla solo che l'insieme sia quello. Un elenco di
 * parti scritte come insiemi (ST_DESCRIBE) lo dà all'elenco che contiene. */
static void set_term_learn(SetTerm *t, int sort) {
    if (t->kind == ST_DESCRIBE) {
        set_term_learn(t->b, sort);
        t->sort[0] = t->b->sort[0];
        describe_settle(t);
        return;
    }
    if (t->kind == ST_LIST && t->sort[0] < 0) t->sort[0] = sort;
    for (int i = 0; t->kind == ST_LIST && i < t->items && !syntax_error; i++) elem_expect(t->item[i], t->sort[0]);
    if (t->sort[0] != sort && !syntax_error) syntax("two sets that are compared, or put together, have members of different types: elements of different sets, or elements and pairs");
}

/* Controlla che a e b abbiano membri dello stesso tipo: la stessa arità e
 * gli stessi insiemi, componente per componente. Un insieme vuoto non
 * ancora confrontato prende quelli dell'altro, e così (17v) un elenco i cui
 * elementi non sanno ancora dove stanno. */
static void set_terms_match(SetTerm *a, SetTerm *b) {
    if (!a->arity) set_term_shape(a, b);
    if (!b->arity) set_term_shape(b, a);
    if (a->arity == 1 && b->arity == 1 && (a->sort[0] < 0) != (b->sort[0] < 0)) {
        if (a->sort[0] < 0) set_term_learn(a, b->sort[0]); else set_term_learn(b, a->sort[0]);
    }
    if (a->arity != b->arity || memcmp(a->sort, b->sort, sizeof a->sort) != 0)
        syntax("two sets compared or combined have members of different kinds: elements of different sets, or elements and pairs");
}

/* Se il token corrente è un apice, lo legge: ritorna 1 per l'asterisco,
 * ^{*}, e -1 per ^{-1}. Ritorna 0, senza leggere nulla, se non c'è un apice
 * o se è un altro. */
static int abstract_superscript(void) {
    if (!is_char('^')) return 0;
    ParserState before = parser_save();
    const char *kept = consumed;
    next_token();
    int braces = is_char('{'), mark = 0;
    if (braces) next_token();
    if (is_char('*')) { mark = 1; next_token(); }
    else if (is_char('-')) {
        next_token();
        if (token.kind == T_NUM && token.value == 1) { mark = -1; next_token(); }
    }
    if (mark && braces && is_char('}')) next_token();
    else if (braces) mark = 0;
    if (!mark) { parser_restore(before); consumed = kept; }
    return mark;
}

static SetTerm *abstract_set_term(void);

/* pattern: legge lo schema di un insieme dato da una regola, da count in
 * poi, e mette le sue lettere, una per componente, in letter[] e i pedici in
 * index[]. Ritorna quante componenti ha in tutto, o 0 se ciò che segue non è
 * uno schema: allora chi chiama rimette il lettore dov'era. */
static int abstract_pattern(int *letter, int *index, int count) {
    if (token.kind == T_LETTER) {
        if (count == MAX_ARITY) return 0;
        letter[count] = abstract_letter(&index[count]);
        return count + 1;
    }
    if (token.kind != T_OPEN) return 0;
    next_token();
    count = abstract_pattern(letter, index, count);
    if (!count || !is_char(',')) return 0;
    next_token();
    count = abstract_pattern(letter, index, count);
    if (!count || token.kind != T_CLOSE) return 0;
    next_token();
    return count;
}

/* product: legge un prodotto di insiemi, S \times T, S^{2}, (S \times
 * T)^{2}, e mette in sort[], da count in poi, gli insiemi delle sue
 * componenti, appiattite. Ritorna quante sono in tutto.
 *
 * 17v. Una componente può essere un insieme definito dall'enunciato, A^{2}
 * con A = \mathcal{P}(S) \setminus \{\emptyset\}: allora il suo insieme è
 * quello dei membri di A, e within[] dice, componente per componente, in
 * quale insieme definito deve stare (NULL per un insieme intero). */
static int abstract_product(int *sort, const SetTerm **within, int count) {
    for (;;) {
        int first = count;
        const Definition *defined = token.kind == T_LETTER ? definition_find(token.ch, 0, 0) : NULL;
        if (token.kind == T_OPEN) {
            next_token();
            count = abstract_product(sort, within, count);
            if (token.kind == T_CLOSE) next_token(); else syntax("the closing parenthesis is missing");
        } else if (count < MAX_ARITY && defined && defined->term->arity == 1) {
            next_token();
            within[count] = defined->term;
            sort[count++] = defined->term->sort[0];
        } else if (count < MAX_ARITY) {
            within[count] = NULL;
            sort[count++] = abstract_sort();
        } else {
            syntax("too many components: at most four, a pair of pairs");
            return count;
        }

        /* Il quadrato: le stesse componenti, due volte. Una lettera
         * all'esponente, T^{S}, è l'insieme delle applicazioni da S a T,
         * come insieme di oggetti (17v): una componente sola. */
        if (is_char('^')) {
            next_token();
            int braces = is_char('{');
            if (braces) next_token();
            if (token.kind == T_LETTER) {
                int domain = abstract_sort();
                if (braces) expect_char('}', "} is missing");
                if (count != first + 1) syntax("the set of maps is not recognized for a product: T^{S} needs a set T");
                else if (!syntax_error) sort[first] = sort_derived(SORT_MAPS, domain, sort[first]);
                if (!is_command("times") || syntax_error) return count;
                next_token();
                continue;
            }
            if (token.kind != T_NUM || token.value != 2) syntax("of a set only the square, A^{2}, is recognized");
            next_token();
            if (braces) expect_char('}', "} is missing");
            for (int i = first, end = count; i < end && !syntax_error; i++) {
                if (count == MAX_ARITY) { syntax("too many components: at most four, a pair of pairs"); break; }
                within[count] = within[i];
                sort[count++] = sort[i];
            }
        }
        if (!is_command("times") || syntax_error) return count;
        next_token();
    }
}

/* Il resto di \{ pattern [\in product] (\mid | :) formula \}, dopo lo
 * schema, che ha `count` lettere in letter[] e index[]. Ritorna l'insieme. */
static SetTerm *abstract_builder(const int *letter, const int *index, int count) {
    SetTerm *t = set_term_new(ST_BUILDER);
    int sort[MAX_ARITY], sorts = 0;
    const SetTerm *within[MAX_ARITY] = {NULL};
    if (is_command("in")) {
        next_token();
        sorts = abstract_product(sort, within, 0);
        if (sorts != count) syntax("the scheme of a set given by a rule and the set it ranges over have different numbers of components");
    }
    if (is_command("mid") || is_char(':')) next_token(); else syntax("in \\{(x, y) \\mid ...\\} \\mid is missing");

    /* Le lettere dello schema, in vista mentre si legge la condizione: una
     * variabile per lettera, anche quando la lettera si ripete. Sono legate
     * qui, come in ogni scrittura \{x \mid ...\}: una lettera già in vista
     * fuori, come la x di \forall x\ ((x, x) \in \{(x, z) \mid ...\}), dentro
     * le graffe è un'altra variabile. Non c'è pericolo di confonderle: lo
     * svolgimento (17q) mette al posto delle lettere dello schema i membri,
     * e nell'enunciato svolto non restano. */
    int outer = visible_count, positive = abstract_positive;
    for (int i = 0; i < count && !syntax_error; i++) {
        int slot = -1;
        for (int j = 0; j < t->bounds && slot < 0; j++)
            if (slot_data[t->bound[j]].letter == letter[i] && slot_data[t->bound[j]].index == index[i]) slot = t->bound[j];
        if (slot < 0) {
            slot = slot_new(letter[i], index[i], sorts ? sort[i] : -1);
            if (slot < 0) break;
            visible_push(slot);
            t->bound[t->bounds++] = slot;
        } else if (sorts && slot_data[slot].sort != sort[i]) {
            syntax("a letter repeated in the scheme must lie in the same set every time");
        }
        t->item[t->items++] = elem_new(-1, slot, NULL, NULL);
    }
    t->arity = count;
    abstract_positive = 0;
    builder_depth++;
    t->condition = abstract_formula();
    builder_depth--;

    /* 17v. Le componenti che stanno in un insieme definito: la loro
     * appartenenza è parte della condizione. */
    for (int i = sorts - 1; i >= 0 && !syntax_error; i--) {
        if (!within[i]) continue;
        Sentence *member = sentence_new(S_MEMBER, NULL, NULL, t->condition->start);
        member->set = within[i];
        member->items = 1;
        member->item[0] = t->item[i];
        t->condition = sentence_new(S_AND, member, t->condition, t->condition->start);
    }
    abstract_positive = positive;
    visible_count = outer;
    expect_char(ESCAPED + '}', "\\} is missing");
    if (syntax_error) return t;

    /* Senza un insieme scritto, quello di ogni lettera lo fissa la
     * condizione, che deve obbligarla a starci (17m). Una lettera dello
     * schema non diventa una coppia: lo schema ne scrive le componenti. */
    for (int i = 0; i < t->bounds && !syntax_error; i++) {
        if (slot_data[t->bound[i]].pair >= 0)
            syntax("in \\{(x, y) \\mid ...\\} a letter of the scheme is an element: a pair is written with its components, ((x_{1}, x_{2}), y)");
        else if (slot_data[t->bound[i]].sort < 0 || (!sorts && !sentence_forces(t->condition, 0, t->bound[i])))
            syntax("in \\{(x, y) \\mid ...\\} without a written set the condition must force every letter of the scheme to lie in a set, with a membership");
    }
    for (int i = 0; i < count && !syntax_error; i++) t->sort[i] = slot_data[t->item[i]->slot].sort;
    return t;
}

/* 17v. Prova a leggere \{E \mid C\}, dopo la graffa aperta: l'insieme degli
 * E al variare delle lettere nuove di C, come \{X \cap Y \mid X \in F_{1}
 * \land Y \in F_{2}\} o \{f(X) \mid X \in F\}. E è un insieme (allora i
 * membri sono parti) o un elemento. Le lettere nuove sono quelle che C usa
 * come elementi senza che vogliano dire nulla (replace_frame): per questo si
 * legge prima C, saltando E, e poi E, con le lettere in vista. Ritorna
 * l'insieme, o NULL, con il lettore dov'era, se ciò che segue non ha questa
 * forma: allora è un elenco. */
static SetTerm *abstract_replacement(void) {
    ReaderMark mark = reader_mark();

    /* La barra al livello più esterno, prima della graffa che chiude. */
    ParserState template = parser_save();
    const char *template_consumed = consumed;
    for (int depth = 0; token.kind != T_END; next_token()) {
        if (is_char(ESCAPED + '{') || token.kind == T_OPEN || is_char('{')) depth++;
        else if (is_char(ESCAPED + '}') || token.kind == T_CLOSE || is_char('}')) { if (--depth < 0) break; }
        else if (depth == 0 && (is_command("mid") || is_char(':'))) break;
    }
    if (!is_command("mid") && !is_char(':')) { reader_back(&mark); return NULL; }
    next_token();

    /* C, con le lettere nuove. */
    ReplaceFrame frame = {{0}, 0}, *outer_frame = replace_frame;
    int outer = visible_count, positive = abstract_positive;
    replace_frame = &frame;
    abstract_positive = 0;
    builder_depth++;
    Sentence *condition = abstract_formula();
    replace_frame = outer_frame;

    /* Un tentativo di lettura tornato indietro può aver tolto di vista una
     * lettera nuova: restano quelle ancora in vista. */
    int kept_slots = 0;
    for (int i = 0; i < frame.slots; i++)
        for (int j = outer; j < visible_count; j++)
            if (visible[j] == frame.slot[i]) { frame.slot[kept_slots++] = frame.slot[i]; break; }
    frame.slots = kept_slots;
    if (syntax_error || !is_char(ESCAPED + '}') || !frame.slots) {
        builder_depth--;
        abstract_positive = positive;
        reader_back(&mark);
        return NULL;
    }
    ParserState end = parser_save();
    const char *end_consumed = consumed;

    /* E, poi la fine. Le lettere nuove restano in vista solo qui. */
    parser_restore(template);
    consumed = template_consumed;
    SetTerm *t = set_term_new(ST_REPLACE), *e = NULL;
    ReaderMark element = reader_mark();
    int describing = describe_allowed;
    describe_allowed = 0;
    Elem *value = abstract_term();
    if (syntax_error || (!is_command("mid") && !is_char(':'))) {
        reader_back(&element);
        e = abstract_set_term();
    }
    describe_allowed = describing;
    builder_depth--;
    abstract_positive = positive;
    visible_count = outer;
    if (syntax_error || (!is_command("mid") && !is_char(':'))) { reader_back(&mark); return NULL; }
    parser_restore(end);
    consumed = end_consumed;
    next_token();

    for (int i = 0; i < frame.slots; i++) {
        if (slot_data[frame.slot[i]].sort < 0) { syntax("in \\{E \\mid C\\} every new letter must lie in a set, with a membership in C"); return t; }
        t->bound[t->bounds++] = frame.slot[i];
    }
    t->condition = condition;
    t->arity = 1;
    if (e) {
        if (e->arity != 1 || e->sort[0] < 0) { syntax("in \\{E \\mid C\\} E is an element or a set of elements"); return t; }
        t->a = e;
        t->sort[0] = sort_derived(SORT_PARTS, e->sort[0], -1);
        t->symbol = sort_data[t->sort[0]].symbol;
        if (part_template_count < MAX_TEMPLATES) part_template[part_template_count++] = e;
    } else {
        t->item[0] = value;
        t->items = 1;
        t->sort[0] = elem_sort(value);
    }
    return t;
}

/* 17v. Prova a leggere un elenco di coppie (o di membri di più
 * componenti), \{(1, 1), (2, 3)\}, dopo la graffa aperta e fino alla graffa
 * chiusa compresa. Ritorna l'insieme, ST_TUPLES, o NULL se ciò che segue non
 * ha questa forma: allora chi chiama rimette il lettore dov'era. */
static SetTerm *abstract_tuple_list(void) {
    SetTerm *t = set_term_new(ST_TUPLES);
    Elem *member[MAX_ARITY], **list = arena_alloc(sizeof(Elem *) * MAX_ARITY * MAX_LISTED_TUPLES);
    if (!list) return NULL;
    for (;;) {
        int count = abstract_tuple(member, 0);
        if (syntax_error || count < 2 || (t->items && count != t->arity) || t->items == MAX_LISTED_TUPLES) return NULL;
        t->arity = count;
        for (int i = 0; i < count; i++) list[t->items * count + i] = member[i];
        t->items++;
        if (!is_char(',')) break;
        next_token();
    }
    if (!is_char(ESCAPED + '}')) return NULL;
    next_token();
    for (int i = 0; i < t->arity; i++) {
        t->sort[i] = elem_sort(list[i]);
        for (int k = 0; k < t->items && !syntax_error; k++) elem_expect(list[k * t->arity + i], t->sort[i]);
        if (t->sort[i] < 0 && !syntax_error) syntax("it is not known which set the components of the pairs written in braces lie in");
    }
    t->tuple = list;
    return t;
}

/* \{ ... \}, dopo la graffa aperta: un insieme dato da una regola, o un
 * elenco di elementi. Si distinguono dal primo token dopo lo schema. */
static SetTerm *abstract_braces(void) {
    /* Uno schema fatto di lettere che non sono simboli, seguito da \in,
     * \mid o due punti, è quello di una regola. Altrimenti si torna
     * indietro, ed è un elenco: \{a\}, \{x, y\}. */
    ParserState before = parser_save();
    const char *kept = consumed;
    int letter[MAX_ARITY], index[MAX_ARITY];
    int count = abstract_pattern(letter, index, 0), fresh = count > 0 && !syntax_error;
    for (int i = 0; i < count && fresh; i++) fresh = symbol_find(letter[i], index[i]) < 0;
    if (fresh && (is_command("in") || is_command("mid") || is_char(':'))) return abstract_builder(letter, index, count);
    parser_restore(before);
    consumed = kept;

    /* 17v. \{E \mid C\}, con E un insieme o un elemento. */
    SetTerm *replaced = abstract_replacement();
    if (replaced) return replaced;

    /* Un elenco: elementi dello stesso insieme. Possono essere parti scritte
     * come insiemi, \{\emptyset\} (17v): la loro descrizione sta intorno
     * all'elenco, in un ST_DESCRIBE, perché l'elenco può essere in una
     * definizione, fuori da ogni condizione elementare. */
    SetTerm *t = set_term_new(ST_LIST);
    int from = describe_count;

    /* 17v. Un elenco di coppie, \{(1, 1), (1, 2)\}: una relazione data
     * dall'elenco delle sue coppie. */
    if (token.kind == T_OPEN) {
        ReaderMark mark = reader_mark();
        SetTerm *pairs = abstract_tuple_list();
        if (pairs) return pairs;
        reader_back(&mark);
    }
    describe_allowed++;
    for (;;) {
        if (t->items == MAX_ARITY) { syntax("too many elements in braces: at most four"); break; }
        t->item[t->items++] = abstract_term();
        if (syntax_error || !is_char(',')) break;
        next_token();
    }
    describe_allowed--;
    expect_char(ESCAPED + '}', "\\} is missing");
    t->arity = 1;
    t->sort[0] = -1;
    for (int i = 0; i < t->items && t->sort[0] < 0; i++) t->sort[0] = elem_sort(t->item[i]);

    /* 17v. Se nessun elemento sa ancora dove sta, come la a di \exists a\
     * (S = \{a\}), lo dirà l'insieme con cui l'elenco è confrontato
     * (set_term_learn()). */
    if (t->sort[0] >= 0) set_term_learn(t, t->sort[0]);
    while (describe_count > from && !syntax_error) {
        SetTerm *d = set_term_new(ST_DESCRIBE);
        d->bound[0] = describe_slot[--describe_count];
        d->bounds = 1;
        d->a = describe_term[describe_count];
        d->b = t;
        set_term_shape(d, t);
        describe_settle(d);
        t = d;
    }
    describe_count = from;
    return t;
}

static SetTerm *abstract_set_factor(void);

/* 17v. Ritorna l'elemento e di un insieme di parti \mathcal{P}(S) preso
 * come la parte di S che è: t vi sta quando vale l'appartenenza (t, e). */
static SetTerm *set_term_part(Elem *e) {
    SetTerm *t = set_term_new(ST_PART);
    int sort = elem_sort(e);
    t->item[0] = e;
    t->items = t->arity = 1;
    t->sort[0] = sort_data[sort].base;
    t->symbol = sort_data[sort].symbol;
    return t;
}

/* 17v. f(E) o f^{-1}(E), con f l'elemento e di un insieme di applicazioni
 * T^{S} e il token corrente sulla parentesi aperta: l'immagine o la
 * controimmagine (mark -1) attraverso apply, il simbolo di struttura. Con T
 * un insieme di parti e x un elemento di S, f(x) è invece la parte f(x). */
static SetTerm *set_term_map(Elem *e, int apply, int mark) {
    int sort = elem_sort(e);
    if (!mark && sort_data[sort_data[sort].target].kind == SORT_PARTS) {
        ReaderMark before = reader_mark();
        Elem *value = abstract_apply_object(e);
        if (!syntax_error && value != e) return set_term_part(value);
        reader_back(&before);
    }
    SetTerm *t = set_term_new(mark ? ST_PREIMAGE : ST_IMAGE), want = {0};
    if (token.kind == T_OPEN) next_token(); else syntax("a map, where a set is needed, must be written with the set in parentheses: f(X), f^{-1}(Y)");
    t->symbol = apply;
    t->item[0] = e;
    t->items = 1;
    t->a = abstract_set_term();
    if (token.kind == T_CLOSE) next_token(); else syntax("the closing parenthesis is missing");
    want.arity = t->arity = 1;
    want.sort[0] = mark ? sort_data[sort].target : sort_data[sort].base;
    t->sort[0] = mark ? sort_data[sort].base : sort_data[sort].target;
    if (!syntax_error) set_terms_match(t->a, &want);
    return t;
}

/* (\bigcup | \bigcap) '_' '{' lettera \in range '}' setfactor, con il token
 * corrente su \bigcup o \bigcap. */
static SetTerm *abstract_big(void) {
    SetTerm *t = set_term_new(is_command("bigcup") ? ST_BIG_UNION : ST_BIG_INTER);
    next_token();
    expect_char('_', "after \\bigcup and \\bigcap the index is needed, as in \\bigcup_{i \\in I}");
    expect_char('{', "after \\bigcup and \\bigcap the index is needed, as in \\bigcup_{i \\in I}");
    int index, sort = -1, letter = abstract_letter(&index);
    if (letter && is_command("in")) { next_token(); abstract_range(&sort, &t->symbol, &t->b); }
    else syntax("after \\bigcup and \\bigcap the index is needed, as in \\bigcup_{i \\in I}");
    expect_char('}', "} is missing");
    if (syntax_error) return t;

    /* L'insieme di cui si fa l'unione, con l'indice in vista. */
    int outer = visible_count;
    t->bound[0] = slot_bind(letter, index, sort);
    t->bounds = 1;
    if (t->bound[0] < 0) return t;
    t->a = abstract_set_factor();
    visible_count = outer;
    set_term_shape(t, t->a);
    if (!t->arity && !syntax_error) syntax("it is not known what the union or intersection of empty sets is a union or intersection of");
    return t;
}

/* setfactor: vedi la grammatica in testa al paragrafo. */
static SetTerm *abstract_set_factor(void) {
    if (token.kind == T_OPEN) {
        next_token();
        SetTerm *inner = abstract_set_term();
        if (token.kind == T_CLOSE) next_token(); else syntax("the closing parenthesis is missing");
        return inner;
    }
    if (is_command("emptyset") || is_command("varnothing")) {
        next_token();
        return set_term_new(ST_EMPTY);
    }
    if (is_char(ESCAPED + '{')) {
        next_token();
        return abstract_braces();
    }
    if (is_command("bigcup") || is_command("bigcap")) return abstract_big();

    /* 17v. \mathcal{P}(E): tutto l'insieme delle parti, se E è un insieme
     * qualsiasi; altrimenti le parti contenute in E. */
    if (is_command("mathcal")) {
        next_token();
        expect_char('{', "after \\mathcal, {P} is needed");
        if (token.kind != T_LETTER || token.ch != 'P') syntax("the only \\mathcal recognized is \\mathcal{P}, the power set");
        next_token();
        expect_char('}', "after \\mathcal, {P} is needed");
        if (token.kind == T_OPEN) next_token(); else syntax("after \\mathcal{P} the set in parentheses is needed");
        SetTerm *inner = abstract_set_term();
        if (token.kind == T_CLOSE) next_token(); else syntax("the closing parenthesis is missing");
        if (syntax_error) return inner;
        if (inner->arity != 1) { syntax("\\mathcal{P}(E) is read for a set of elements"); return inner; }
        SetTerm *t = set_term_new(inner->kind == ST_SORT ? ST_SORT : ST_POWERSET);
        t->arity = 1;
        t->sort[0] = sort_derived(SORT_PARTS, inner->sort[0], -1);
        t->symbol = inner->kind == ST_SORT ? -1 : sort_data[t->sort[0]].symbol;
        t->a = inner->kind == ST_SORT ? NULL : inner;
        return t;
    }

    /* Un nome, con quello che lo segue. */
    int index, letter, name = abstract_name_or_section(&index, &letter);
    if (!name) {
        syntax("a set is needed: a subset or a relation, a set given by a rule, an image f(X), or any set");
        return set_term_new(ST_EMPTY);
    }

    /* Una parte di una famiglia: X_{i}, con i l'indice. */
    if (letter) {
        SetTerm *t = set_term_new(ST_SECTION);
        int slot = visible_find(letter, 0);
        t->symbol = symbol_find(name, 0);
        if (t->symbol < 0 || !symbols[t->symbol].family || slot < 0) {
            syntax("X_{i}, with a letter as subscript, is the subset of index i of a family declared with \\forall i \\in I\\ (X_{i} \\subseteq S)");
            return t;
        }
        t->item[0] = elem_new(-1, slot, NULL, NULL);
        t->items = 1;
        elem_expect(t->item[0], symbols[t->symbol].domain[1]);
        t->arity = 1;
        t->sort[0] = symbols[t->symbol].domain[0];
        return t;
    }

    /* Un nome definito dall'enunciato. */
    int mark = abstract_superscript();
    const Definition *defined = definition_find(name, index, mark == 1);
    if (defined) return defined->term;

    /* 17v. Una variabile che varia in un insieme di parti è una parte; in
     * un insieme di applicazioni, seguita da un insieme tra parentesi, ne
     * dà l'immagine o la controimmagine. */
    int slot = visible_find(name, index), symbol = symbol_find(name, index);
    if (slot >= 0 && slot_data[slot].sort >= 0 && slot_data[slot].sort<sort_count) {
        Elem *e = elem_new(-1, slot, NULL, NULL);
        if (sort_data[slot_data[slot].sort].kind == SORT_PARTS && !mark) return set_term_part(e);
        /* Solo un oggetto applicazione ha un codominio: un numero, o una
         * parte con ^{-1}, non puo passare da set_term_map(). Il fuzz 19046
         * aveva fatto leggere sort_target=-1 come indice di sort_kind. */
        if (sort_data[slot_data[slot].sort].kind == SORT_MAPS && mark != 1) return set_term_map(e, sort_data[slot_data[slot].sort].symbol, mark);
    }

    /* 17v. f(x), con f a valori parti e x un elemento del dominio, è la
     * parte f(x); altrimenti f(E) è un'immagine, qui sotto. */
    if (symbol >= 0 && !mark && symbols[symbol].arity && symbols[symbol].range != TRUTH && sort_data[symbols[symbol].range].kind == SORT_PARTS) {
        ReaderMark before = reader_mark();
        Elem *e = abstract_application(symbol);
        if (!syntax_error) return set_term_part(e);
        reader_back(&before);
    }

    /* Un'applicazione: l'immagine, o con ^{-1} la controimmagine. */
    if (symbol >= 0 && symbols[symbol].range != TRUTH && mark != 1) {
        /* La lettura dell'insieme argomento puo registrare altri simboli:
         * la copia locale resta valida anche se il deposito cresce. */
        Symbol f = symbols[symbol];
        SetTerm *t = set_term_new(mark ? ST_PREIMAGE : ST_IMAGE), want = {0};
        if (f.arity != 1) syntax("images and preimages are read only for maps of one argument");
        if (token.kind == T_OPEN) next_token(); else syntax("a map, where a set is needed, must be written with the set in parentheses: f(X), f^{-1}(Y)");
        t->symbol = symbol;
        t->a = abstract_set_term();
        if (token.kind == T_CLOSE) next_token(); else syntax("the closing parenthesis is missing");
        want.arity = t->arity = 1;
        want.sort[0] = mark ? f.range : f.domain[0];
        t->sort[0] = mark ? f.domain[0] : f.range;
        if (!syntax_error) set_terms_match(t->a, &want);
        return t;
    }
    if (mark) {
        syntax(mark == 1 ? "a name with an asterisk must be defined before it is used: R^{*} = \\{...\\}" : "^{-1} is read only after a map, for the preimage");
        return set_term_new(ST_EMPTY);
    }

    /* Una parte o una relazione dichiarata. */
    if (symbol >= 0) {
        SetTerm *t = set_term_new(ST_SYMBOL);
        t->symbol = symbol;
        t->arity = symbols[symbol].arity;
        for (int i = 0; i < t->arity; i++) t->sort[i] = symbols[symbol].domain[i];
        if (!t->arity) syntax("an element is not a set: for a set of a single element write \\{a\\}");
        return t;
    }

    /* Un insieme qualsiasi, tutto. */
    SetTerm *t = set_term_new(ST_SORT);
    t->arity = 1;
    t->sort[0] = index ? 0 : sort_index(name);
    if (index) syntax("a letter is neither a set nor declared as a subset or a relation");
    return t;
}

/* 17v. Legge un insieme scritto dove serve un elemento di un insieme di
 * parti (vedi describe_slot[]) e ritorna la variabile nuova che lo
 * rappresenta. L'insieme di cui è parte si sa dall'insieme scritto, o, per
 * \emptyset, dall'uso della variabile (elem_expect()). */
static Elem *abstract_described(void) {
    SetTerm *e = abstract_set_factor();
    if (syntax_error) return elem_new(-1, 0, NULL, NULL);
    if (describe_count == MAX_DESCRIBED || e->arity > 1 || (e->arity && e->sort[0] < 0)) {
        syntax("too many subsets written as sets in a condition, or one that is not a set of elements");
        return elem_new(-1, 0, NULL, NULL);
    }
    int index, letter = fresh_name(&index), slot = slot_new(letter, index, e->arity ? sort_derived(SORT_PARTS, e->sort[0], -1) : -1);
    describe_slot[describe_count] = slot < 0 ? 0 : slot;
    describe_term[describe_count++] = e;
    if (part_template_count < MAX_TEMPLATES) part_template[part_template_count++] = e;
    return elem_new(-1, slot < 0 ? 0 : slot, NULL, NULL);
}

/* 17v. Avvolge la condizione s, letta dal punto start, nelle descrizioni
 * delle parti scritte come insiemi dopo la posizione from della pila: per
 * ognuna, dalla più recente, \forall Z\ (Z = E \implies s). È ciò che s
 * dice dell'insieme E, perché in \mathcal{P}(S) c'è una sola parte uguale a
 * E (le leggi di 28n): "per ogni Z uguale a E" e "per la Z uguale a E" sono
 * la stessa cosa. */
static Sentence *describe_wrap(Sentence *s, int from, const char *start) {
    while (describe_count > from && !syntax_error) {
        int slot = describe_slot[--describe_count];
        SetTerm *e = describe_term[describe_count];
        if (slot_data[slot].sort < 0 || sort_data[slot_data[slot].sort].kind != SORT_PARTS) { syntax("a set is written where an element that is not a subset is needed"); break; }
        if (!e->arity) { e->arity = 1; e->sort[0] = sort_data[slot_data[slot].sort].base; }
        if (e->sort[0] != sort_data[slot_data[slot].sort].base) { syntax("a set is written where a subset of another set is needed"); break; }
        Sentence *same = sentence_new(S_SAME, NULL, NULL, start);
        same->set = set_term_part(elem_new(-1, slot, NULL, NULL));
        same->other = e;
        s = sentence_new(S_FORALL, sentence_new(S_IMPLIES, same, s, start), NULL, start);
        s->slot = slot;
    }
    describe_count = from;
    return s;
}

/* 17v. Prova a leggere, come insieme in cui varia una lettera, un insieme
 * scritto come nei libri che non sia un insieme qualsiasi tutto intero:
 * F_{1} \cup F_{2}, un insieme definito, una parte X. Ritorna il termine,
 * o NULL con il lettore dov'era (vedi abstract_range()). */
static SetTerm *abstract_range_term(int *sort) {
    ReaderMark mark = reader_mark();
    SetTerm *t = abstract_set_term();
    if (!syntax_error && t->arity == 1 && t->sort[0] >= 0 && t->kind != ST_SORT) { *sort = t->sort[0]; return t; }
    reader_back(&mark);
    return NULL;
}

/* setinter := setfactor { \cap setfactor } */
static SetTerm *abstract_set_inter(void) {
    SetTerm *t = abstract_set_factor();
    while (is_command("cap") && !syntax_error) {
        chain_link();
        next_token();
        SetTerm *node = set_term_new(ST_INTER);
        node->a = t;
        node->b = abstract_set_factor();
        set_terms_match(node->a, node->b);
        set_term_shape(node, node->a);
        t = node;
    }
    return t;
}

/* setterm := setinter { (\cup | \setminus | \triangle) setinter } */
static SetTerm *abstract_set_term(void) {
    SetTerm *t = abstract_set_inter();
    for (;;) {
        SetTermKind kind;
        if (is_command("cup")) kind = ST_UNION;
        else if (is_command("setminus")) kind = ST_DIFF;
        else if (is_command("triangle")) kind = ST_SYMDIFF;
        else return t;
        if (syntax_error) return t;
        chain_link();
        next_token();
        SetTerm *node = set_term_new(kind);
        node->a = t;
        node->b = abstract_set_inter();
        set_terms_match(node->a, node->b);
        set_term_shape(node, node->a);
        t = node;
    }
}

/* Prova a leggere un confronto tra due insiemi scritti come nei libri
 * (17p): setterm (= | \neq | \subseteq | \subsetneq | \supseteq |
 * \supsetneq) setterm. Ritorna la condizione, o NULL se ciò che segue non ha
 * questa forma: allora il lettore va rimesso dov'era da chi chiama. *seen
 * diventa 1 se il primo insieme si è letto e la relazione c'era: un errore
 * dopo quel punto è di un confronto tra insiemi scritto male. */
static Sentence *abstract_set_relation(const char *start, int *seen) {
    SetTerm *left = abstract_set_term();
    if (syntax_error) return NULL;
    int kind = S_INCLUDED, proper = 0, swap = 0, negate = 0;
    if (is_char('=')) kind = S_SAME;
    else if (is_command("neq") || is_command("ne")) { kind = S_SAME; negate = 1; }
    else if (is_command("subsetneq")) proper = 1;
    else if (is_command("supseteq")) swap = 1;
    else if (is_command("supsetneq")) swap = proper = 1;
    else if (!is_command("subseteq")) return NULL;
    *seen = 1;
    next_token();
    SetTerm *right = abstract_set_term();
    if (syntax_error) return NULL;
    set_terms_match(left, right);
    if (!left->arity && !syntax_error) syntax("it is not known what the two empty sets being compared are sets of");
    if (left->arity == 1 && left->sort[0] < 0 && !syntax_error) syntax("it is not known which set the elements written in braces lie in");
    Sentence *s = sentence_new(kind, NULL, NULL, start);
    s->set = swap ? right : left;
    s->other = swap ? left : right;
    s->proper = proper;
    return negate ? sentence_new(S_NOT, s, NULL, start) : s;
}

/* 17v. Se il nome name, con il pedice index, non vuol dire ancora nulla e
 * può essere quello di una relazione (un comando come \le, o una maiuscola
 * con un pedice numerico, R_{12}), e le count componenti di items[] hanno
 * tutte un insieme, lo dichiara: una relazione tra quegli insiemi, o una
 * parte se la componente è una. Ritorna il posto del simbolo, o -1 se non
 * l'ha dichiarato. Vedi la convenzione in testa a 17v. */
static int relation_declare(int name, int index, Elem *const *items, int count) {
    int fit = name >= RELATION_NAMES || (name < 128 && isupper(name) && index != 0 && index > LETTER_INDEX);
    if (!fit || count < 1 || count > 2 || symbol_find(name, index) >= 0 || visible_find(name, index) >= 0 || definition_find(name, index, 0)) return -1;
    Symbol symbol = {name, index, count, {0, 0}, TRUTH, 0, 0};
    for (int i = 0; i < count; i++) {
        if (elem_sort(items[i]) < 0) return -1;
        symbol.domain[i] = elem_sort(items[i]);
    }
    symbol_add(symbol);
    return syntax_error ? -1 : symbol_find(name, index);
}

/* 17v. Prima di leggere l'insieme dopo \in: se è il nome di una relazione
 * mai dichiarata, la dichiara con relation_declare() sugli insiemi del
 * membro items[]. Non legge nulla. */
static void relation_before_member(Elem *const *items, int count) {
    ParserState before = parser_save();
    const char *kept = consumed;
    int index, name = abstract_name(&index);
    int plain = !syntax_error && abstract_superscript() == 0;
    parser_restore(before);
    consumed = kept;
    if (name && plain) relation_declare(name, index, items, count);
}

/* Prova a leggere un confronto o un'appartenenza:
 *
 *     side ('=' | \neq) side        side (\in | \notin) setterm
 *
 * Ritorna la condizione, o NULL se ciò che segue non ha questa forma: allora
 * il lettore va rimesso dov'era da chi chiama, che decide che altro può
 * essere. start è l'inizio del testo. */
static Sentence *abstract_atom_plain(const char *start) {
    Elem *left[MAX_ARITY], *right[MAX_ARITY];
    int count = abstract_tuple(left, 0);
    if (!count) return NULL;

    /* 17v. x \le y: una relazione scritta con un comando, tra due elementi.
     * Mai dichiarata, è una relazione tra i loro insiemi. */
    int relation_index, relation = count == 1 ? relation_name(&relation_index) : 0;
    if (relation) {
        Elem *other = abstract_term();
        if (syntax_error) return NULL;
        Elem *pair[2] = {left[0], other};
        int symbol = symbol_find(relation, relation_index);
        if (symbol < 0) symbol = relation_declare(relation, relation_index, pair, 2);
        if (symbol < 0 || symbols[symbol].range != TRUTH || symbols[symbol].arity != 2) {
            syntax("x \\le y needs a relation between two known sets, as in {\\le} \\subseteq S \\times S");
            return NULL;
        }
        elem_expect(left[0], symbols[symbol].domain[0]);
        elem_expect(other, symbols[symbol].domain[1]);
        Sentence *holds = sentence_new(S_HOLDS, NULL, NULL, start);
        holds->left = elem_new(symbol, 0, left[0], other);
        return holds;
    }

    /* Appartenenza: a una parte o a una relazione dichiarata, come in 17o,
     * o a un insieme scritto come nei libri (17p). Un insieme vuoto prende i
     * suoi insiemi dal membro; le variabili del membro di cui non si sa
     * ancora l'insieme possono essere coppie (tuple_widen()). Una relazione
     * mai dichiarata lo è qui (17v). */
    if (is_command("in") || is_command("notin")) {
        int negative = is_command("notin");
        next_token();
        relation_before_member(left, count);
        SetTerm *set = abstract_set_term();
        if (syntax_error) return NULL;
        if (!set->arity) {
            set->arity = count;
            for (int i = 0; i < count; i++) set->sort[i] = elem_sort(left[i]);
        }
        count = tuple_widen(left, count, set->arity);
        if (set->arity != count) {
            syntax("an element belongs to a set of elements, a pair to a set of pairs");
            return NULL;
        }
        if (count == 1 && set->sort[0] < 0 && elem_sort(left[0]) >= 0) set_term_learn(set, elem_sort(left[0]));
        if (count == 1 && set->sort[0] < 0 && !syntax_error) syntax("it is not known which set the elements written in braces lie in");
        for (int i = 0; i < count; i++)
            if (set->sort[i] >= 0) elem_expect(left[i], set->sort[i]);
        Sentence *member = sentence_new(set->kind == ST_SYMBOL ? S_HOLDS : S_MEMBER, NULL, NULL, start);
        if (set->kind == ST_SYMBOL) {
            member->left = elem_new(set->symbol, 0, left[0], count == 2 ? left[1] : NULL);
        } else {
            member->set = set;
            member->items = count;
            for (int i = 0; i < count; i++) member->item[i] = left[i];
        }
        return negative ? sentence_new(S_NOT, member, NULL, start) : member;
    }

    /* Uguaglianza, tra elementi o tra coppie: componente per componente. */
    int distinct = is_command("neq") || is_command("ne");
    if (!distinct && !is_char('=')) return NULL;
    next_token();
    if (abstract_tuple(right, 0) != count) {
        syntax("both sides of an equality must be two elements or two pairs");
        return NULL;
    }
    Sentence *all = NULL;
    for (int i = 0; i < count; i++) {
        /* I due membri stanno nello stesso insieme; se di uno solo si sa
         * quale, l'altro lo impara. */
        if (elem_sort(left[i]) < 0 && elem_sort(right[i]) < 0) syntax("it is not known which set both sides of an equality lie in");
        else if (elem_sort(left[i]) < 0) elem_expect(left[i], elem_sort(right[i]));
        else elem_expect(right[i], elem_sort(left[i]));
        Sentence *equal = sentence_new(S_EQUAL, NULL, NULL, start);
        equal->left = left[i];
        equal->right = right[i];
        all = all ? sentence_new(S_AND, all, equal, start) : equal;
    }
    return distinct ? sentence_new(S_NOT, all, NULL, start) : all;
}

/* Come abstract_atom_plain(), e (17v) con le parti scritte come insiemi dove
 * serve un elemento: la condizione letta viene avvolta nelle loro
 * descrizioni (describe_wrap()). Un'uguaglianza con una parte scritta così,
 * f(x) = \emptyset, non si legge qui: è un'uguaglianza tra insiemi, e la
 * legge abstract_set_relation(). */
static Sentence *abstract_atom(const char *start) {
    int from = describe_count;
    describe_allowed++;
    Sentence *s = abstract_atom_plain(start);
    describe_allowed--;
    const Sentence *core = s && s->kind == S_NOT ? s->a : s;
    if (!s || syntax_error || (describe_count > from && (core->kind == S_EQUAL || core->kind == S_AND))) {
        describe_count = from;
        return syntax_error || !s ? s : NULL;
    }
    return describe_wrap(s, from, start);
}

/* Prova a leggere una dichiarazione: di un'applicazione o di un'operazione,
 * di una parte o di una relazione, di un elemento con un nome, o "S non è
 * vuoto". Registra ciò che dichiara e ritorna il suo nodo; ritorna NULL,
 * con il lettore dov'era, se ciò che segue non è una dichiarazione. */
static Sentence *abstract_declaration(const char *start) {
    ParserState before = parser_save();
    const char *kept = consumed;
    Symbol symbol = {0, 0, 0, {0, 0}, 0, 0, 0};
    int section = 0, starred = 0;
    symbol.name = operation_name();
    int operation = symbol.name != 0;
    if (operation) next_token();
    else symbol.name = abstract_name_or_section(&symbol.index, &section);
    if (symbol.name && !operation && !section) starred = abstract_superscript() == 1;

    /* Un nome nuovo: non è già un simbolo, una definizione, una variabile in
     * vista o un insieme. Solo un nome nuovo si dichiara o si definisce; X
     * \subseteq Y, con X già dichiarata, è un'inclusione (17p). Un nome con
     * l'asterisco può essere solo una definizione, e R^{*} è un nome diverso
     * da R. */
    int fresh = symbol.name && !definition_find(symbol.name, symbol.index, starred) &&
                (starred || (symbol_find(symbol.name, symbol.index) < 0 && visible_find(symbol.name, symbol.index) < 0));
    for (int i = 0; i < sort_count && fresh && !starred; i++) fresh = symbol.index != sort_data[i].index || sort_data[i].name != symbol.name;

    /* 17p. X_{i} \subseteq S, sotto \forall i \in I: una famiglia di parti di
     * S, che per il capitolo 28 è una relazione tra S e I. */
    if (section && fresh && is_command("subseteq")) {
        int slot = visible_find(section, 0);
        if (slot < 0 || slot_data[slot].sort < 0) {
            syntax("X_{i} \\subseteq S declares a family of subsets only inside \\forall i \\in I");
            return sentence_new(S_TRUE, NULL, NULL, start);
        }
        next_token();
        symbol.domain[0] = abstract_sort();
        symbol.domain[1] = slot_data[slot].sort;
        symbol.arity = 2;
        symbol.range = TRUTH;
        symbol.family = 1;
        symbol_add(symbol);
        family_slot = slot;
        return sentence_new(S_TRUE, NULL, NULL, start);
    }

    /* 17p. G = \{...\}: un nome per un insieme. Il nome è quello di un
     * insieme, maiuscolo. */
    if (fresh && !section && !operation && symbol.name < 128 && isupper(symbol.name) && is_char('=')) {
        next_token();
        SetTerm *term = abstract_set_term();
        if (!syntax_error && !term->arity) syntax("a definition G = \\emptyset does not say what G is a set of");
        if (definition_count == MAX_DEFINITIONS) syntax("too many sets defined in a statement");
        if (!syntax_error) definitions[definition_count++] = (Definition){symbol.name, symbol.index, starred, term};
        return sentence_new(S_TRUE, NULL, NULL, start);
    }
    if (section || starred) {
        parser_restore(before);
        consumed = kept;
        return NULL;
    }

    /* f \colon S \to T, \perp \colon S \times T \to V. A valori in un
     * prodotto, f \colon S \to T \times V (17p), sono due applicazioni, le
     * componenti f_{1} e f_{2}, dichiarate una dopo l'altra. */
    if (symbol.name && is_command("colon")) {
        next_token();
        symbol.domain[0] = abstract_sort();
        symbol.arity = 1;
        if (is_command("times")) { next_token(); symbol.domain[1] = abstract_sort(); symbol.arity = 2; }
        if (is_command("to") || is_command("rightarrow") || is_command("longrightarrow")) next_token();
        else syntax("in a declaration f \\colon A \\to B, \\to is missing");
        symbol.range = abstract_sort();
        if (operation && symbol.arity != 2) syntax("an operation is declared on a set of pairs, A \\times B");
        if (is_command("times") && !syntax_error) {
            if (operation || symbol.index || name_taken(symbol.name, 1) || name_taken(symbol.name, 2))
                syntax("a map f with values in a product has components f_{1} and f_{2}: f must not have a subscript, and f_{1} and f_{2} must not already have a meaning");
            next_token();
            Symbol second = symbol;
            second.range = abstract_sort();
            symbol.index = symbol.paired = 1;
            second.index = second.paired = 2;
            symbol_add(symbol);
            symbol_add(second);
            return sentence_new(S_TRUE, NULL, NULL, start);
        }
        symbol_add(symbol);
        return sentence_new(S_TRUE, NULL, NULL, start);
    }

    /* X \subseteq S, R \subseteq S \times T. */
    if (fresh && !operation && is_command("subseteq")) {
        next_token();
        symbol.domain[0] = abstract_sort();
        symbol.arity = 1;
        if (is_command("times")) { next_token(); symbol.domain[1] = abstract_sort(); symbol.arity = 2; }
        symbol.range = TRUTH;
        symbol_add(symbol);
        return sentence_new(S_TRUE, NULL, NULL, start);
    }

    /* S \neq \emptyset, o X \neq \emptyset con X una parte dichiarata:
     * "esiste un elemento di S" (che sta in X), scritto con una variabile
     * che prende la minuscola della lettera. Per un insieme la condizione è
     * z = z, sempre vera. Così il motore non ha un caso in più: ne ricava
     * un elemento come da ogni altro "esiste". */
    int plain = symbol.name && !operation && !symbol.index && symbol.name < 128;

    /* 17w. Anche S_{12} \neq \emptyset, con un pedice numerico: un insieme
     * con un pedice, se il nome non vuol dire ancora nulla o è già quello di
     * un insieme, oppure una parte dichiarata con quel nome. */
    int subscripted = 0;
    if (symbol.name && !operation && symbol.name < 128 && isupper(symbol.name) && symbol.index >= 1) {
        int known = symbol_find(symbol.name, symbol.index);
        subscripted = fresh || (known >= 0 && symbols[known].range == TRUTH && symbols[known].arity == 1);
        for (int i = 0; i < sort_count; i++) subscripted = subscripted || (sort_data[i].kind == SORT_PLAIN && sort_data[i].name == symbol.name && sort_data[i].index == symbol.index);
    }
    if ((plain || subscripted) && isupper(symbol.name) && (is_command("neq") || is_command("ne"))) {
        next_token();
        if (is_command("emptyset") || is_command("varnothing")) {
            next_token();
            int part = symbol_find(symbol.name, symbol.index);
            if (part >= 0 && (symbols[part].range != TRUTH || symbols[part].arity != 1)) part = -1;
            int sort = part >= 0 ? symbols[part].domain[0] : sort_index_sub(symbol.name, symbol.index);
            int slot = slot_new(tolower(symbol.name), 0, sort);
            if (slot < 0) return sentence_new(S_TRUE, NULL, NULL, start);
            Elem *some = elem_new(-1, slot, NULL, NULL);
            Sentence *body = sentence_new(part >= 0 ? S_HOLDS : S_EQUAL, NULL, NULL, start);
            body->left = part >= 0 ? elem_new(part, 0, some, NULL) : some;
            body->right = part >= 0 ? NULL : some;
            Sentence *exists = sentence_new(S_EXISTS, body, NULL, start);
            exists->slot = slot;
            return exists;
        }
    }

    /* u_{12} \in S, con un nome che non vuol dire ancora nulla: un
     * elemento di S. Anche qui il pedice distingue i nomi, come nelle
     * mappe e nelle parti; non seleziona una componente di un elemento. */
    if (symbol.name && !operation && symbol.name<128 && islower(symbol.name) &&
        is_command("in") && fresh && !replace_frame) {
        next_token();
        symbol.range = abstract_sort();
        symbol_add(symbol);
        return sentence_new(S_TRUE, NULL, NULL, start);
    }
    parser_restore(before);
    consumed = kept;
    return NULL;
}

/* Ritorna la condizione "la variabile di posto slot sta nell'insieme in cui
 * il suo quantificatore la fa variare": la parte dichiarata part, o (17v)
 * l'insieme range scritto come nei libri. */
static Sentence *range_member(int slot, int part, const SetTerm *range, const char *start) {
    Sentence *member = sentence_new(part >= 0 ? S_HOLDS : S_MEMBER, NULL, NULL, start);
    if (part >= 0) {
        member->left = elem_new(part, 0, elem_new(-1, slot, NULL, NULL), NULL);
    } else {
        member->set = range;
        member->items = 1;
        member->item[0] = elem_new(-1, slot, NULL, NULL);
    }
    return member;
}

/* 17u. I QUANTIFICATORI SU PARTI
 *
 * (Sta qui, dentro 17p, perché la legge il lettore dei quantificatori; la
 * lettera è venuta dopo quella di 17r.)
 *
 * "f è iniettiva se e solo se per ogni X, Y \subseteq S da f(X) \subseteq
 * f(Y) segue X \subseteq Y": qui \forall X, Y \subseteq S è un lato di
 * un'equivalenza, quindi anche un'ipotesi, e non si può leggere come una
 * dichiarazione. È un quantificatore su parti: un nodo S_FORALL_PART (o
 * S_EXISTS_PART) che lega la parte X, e il capitolo 28 lo usa come si usa
 * a mano, scegliendo per X delle parti costruite con ciò che ha davanti
 * (28i-28k di main.c).
 *
 * La parte legata è un simbolo, una parte di S come quelle dichiarate con
 * X \subseteq S: così x \in X, f(X), f^{-1}(X), X \cap Y si leggono e si
 * svolgono (17q) senza nulla di nuovo. Il simbolo però non è dichiarato
 * (symbol_bound[]): il suo nome vale solo dentro la condizione del
 * quantificatore, e la stessa lettera può legare un'altra parte più avanti.
 *
 * Le convenzioni di lettura:
 *
 *   - \forall X \subseteq S, \forall X \in \mathcal{P}(S): per ogni parte X
 *     di S; \exists X \subseteq S: esiste una parte X di S. Parte vuota e S
 *     comprese: è "per ogni sottoinsieme" dei libri.
 *   - Dove "per ogni parte X vale P(X)" e "sia X una parte; allora P(X)"
 *     dicono lo stesso, cioè in testa alla tesi, sotto altri "per ogni", a
 *     destra di un'implicazione e dentro congiunzioni e disgiunzioni, il
 *     quantificatore vale quanto una dichiarazione, e parts_declare() lo
 *     toglie: X diventa una parte dichiarata, come prima di 17u. Che lì le
 *     due letture coincidano è la regola delle forme prenesse: un "per ogni"
 *     su una lettera che non compare altrove esce da una congiunzione, da
 *     una disgiunzione, dalla conclusione di un'implicazione e da un altro
 *     "per ogni". Lo si fa solo a enunciato letto, perché che un pezzo stia a
 *     sinistra di un'implicazione lo si sa solo dopo averlo letto; e mai
 *     quando la stessa lettera è già il nome di un'altra parte dichiarata.
 */

/* Legge la condizione dei quantificatori su parti \forall (kind S_FORALL) o
 * \exists (S_EXISTS) X_1, ..., X_n \subseteq Set, con le lettere in
 * names[] e l'insieme di posto sort; start è l'inizio del testo.
 * Ritorna un nodo per lettera, il più esterno per la prima. */
static Sentence *abstract_part_quantifier(SentenceKind kind, const QuantifierName *names, int letters, int sort, const char *start) {
    int bound = 0, positive = abstract_positive;
    int *part = arena_alloc((letters ? (size_t)letters : 1) * sizeof *part);
    if (!part) return sentence_new(S_TRUE, NULL, NULL, start);
    for (int i = 0; i < letters && !syntax_error; i++) {
        symbol_add((Symbol){names[i].letter, names[i].index, 1, {sort, 0}, TRUTH, 0, 0});
        if (syntax_error) break;
        part[bound] = symbol_count - 1;
        symbol_bound[part[bound++]] = PART_BOUND;
    }

    /* Sotto un "esiste", come per gli elementi, un "per ogni applicazione"
     * non vale più quanto una dichiarazione. */
    if (kind == S_EXISTS) abstract_positive = 0;
    Sentence *node = syntax_error ? sentence_new(S_TRUE, NULL, NULL, start) : abstract_unary();
    abstract_positive = positive;
    for (int i = 0; i < bound; i++) symbol_bound[part[i]] = PART_HIDDEN;
    for (int i = bound - 1; i >= 0 && !syntax_error; i--) {
        node = sentence_new(kind == S_FORALL ? S_FORALL_PART : S_EXISTS_PART, node, NULL, start);
        node->part = part[i];
    }
    return node;
}

/* Toglie dall'enunciato s, letto per intero, i "per ogni parte" che valgono
 * quanto una dichiarazione (vedi la testa di 17u), e ne fa delle parti
 * dichiarate. s è in un punto in cui una dichiarazione è ammessa; ritorna
 * l'enunciato, cambiato sul posto. */
static Sentence *parts_declare(Sentence *s) {
    switch (s->kind) {
    case S_FORALL_PART:
        /* Il nome della parte non deve essere già quello di un'altra parte
         * dichiarata. La parte stessa, letta, è nascosta: symbol_find() non
         * la trova. */
        if (symbol_find(symbols[s->part].name, symbols[s->part].index) >= 0) return s;
        symbol_bound[s->part] = PART_FREE;
        return parts_declare(s->a);
    case S_AND: case S_OR:
        s->a = parts_declare(s->a);
        s->b = parts_declare(s->b);
        return s;
    case S_IMPLIES:
        s->b = parts_declare(s->b);
        return s;
    case S_FORALL:
        s->a = parts_declare(s->a);
        return s;
    default:
        return s;
    }
}

/* Legge un quantificatore, di cui il token corrente è \forall o \exists:
 * le lettere, il loro insieme, la condizione. Vedi le convenzioni in testa
 * al paragrafo, e in 17p, per le forme dell'insieme. */
static Sentence *abstract_quantifier(const char *start) {
    SentenceKind kind = is_command("forall") ? S_FORALL : S_EXISTS;
    QuantifierName *names = NULL;
    size_t name_capacity = 0;
    int letters = 0;
    do {
        next_token();  /* supera il quantificatore, poi ogni virgola */
        if (!work_reserve((void **)&names, &name_capacity, (size_t)letters + 1, sizeof *names)) {
            free(names); return sentence_new(S_TRUE, NULL, NULL, start);
        }
        int read = abstract_letter(&names[letters].index);
        if (!read) {
            syntax(is_char('{') ? "a relation with a name in braces, {\\le}, written between the elements as x \\le y, is not handled: write (x, y) \\in R"
                                : "after a quantifier letters separated by commas are needed");
            break;
        }
        names[letters++].letter = read;

        /* Ogni lettera sarà un livello dell'albero, costruito in fondo
         * senza che la lettura scenda (capitolo 2, la pila di lavoro). Lo
         * si conta qui, leggendola: finito il budget l'elenco non si legge
         * oltre. Contato alla fine, 270.000 lettere venivano prima lette
         * tutte, in mezzo minuto (ogni lettera si confronta con le altre),
         * per poi essere rifiutate. */
        chain_link();
    } while (is_char(','));

    /* Un'applicazione o un'operazione da cercare: in testa all'enunciato è
     * la richiesta di un esempio, che legge abstract_statement(); qui no. */
    if (is_command("colon"))
        syntax("a map to be constructed, \\exists f \\colon S \\to T inside the statement, is not handled: the program searches for elements, or for a whole example at the head of the statement");

    /* L'insieme: una parte dichiarata (allora part è il suo simbolo), un
     * insieme qualsiasi, oppure nessuno. Dopo un insieme, ^ e un altro
     * insieme dicono che le lettere sono applicazioni; \subseteq S e \in
     * \mathcal{P}(S), che sono parti di S (17p). */
    int sort = -1, part = -1, maps = 0, parts = 0, domain = 0, second = -1;
    SetTerm *range = NULL;
    if (is_command("subseteq")) {
        next_token();
        sort = abstract_sort();
        parts = 1;
    } else if (is_command("in")) {
        next_token();
        if (is_command("mathcal")) {
            sort = abstract_power_sort();
            parts = 1;
        } else {
            abstract_range(&sort, &part, &range);
        }
        if (part < 0 && !range && !parts && is_char('^')) {
            next_token();
            int braces = is_char('{');
            if (braces) next_token();
            domain = abstract_sort();
            if (braces) expect_char('}', "} is missing");
            maps = 1;
        }

        /* 17p. Un prodotto, S \times T: le lettere sono coppie. */
        if (part < 0 && !range && !parts && !maps && is_command("times")) {
            next_token();
            second = abstract_sort();
        }
    }

    /* 17v. Se l'enunciato ha già nominato \mathcal{P}(S) o T^{S} come
     * insieme di oggetti, le lettere ne sono elementi, come in ogni altro
     * insieme. È l'unica lettura di \forall X \subseteq S e di \forall X \in
     * \mathcal{P}(S) in quell'enunciato: dice lo stesso del quantificatore
     * su parti di 17u, perché gli elementi di \mathcal{P}(S) sono le parti
     * di S (28m, 28n), ma ragiona con le leggi delle parti invece che con le
     * scelte di 28k. */
    int object = parts ? sort_derived_find(SORT_PARTS, sort, -1) : maps ? sort_derived_find(SORT_MAPS, domain, sort) : -1;
    if (object >= 0) { sort = object; parts = maps = 0; }

    /* 17u. "Per ogni parte" ed "esiste una parte": quantificatori veri e
     * propri, ovunque stiano. */
    if (parts) {
        Sentence *node = abstract_part_quantifier(kind, names, letters, sort, start);
        free(names); return node;
    }

    /* "Per ogni applicazione": una dichiarazione, e poi la condizione. */
    if (maps) {
        if (kind != S_FORALL || !abstract_positive)
            syntax("\\forall f \\in T^{S} is read only at the head of the conclusion, where it counts as declaring f; a map to be searched for is not handled");
        for (int i = 0; i < letters && !syntax_error; i++) symbol_add((Symbol){names[i].letter, names[i].index, 1, {domain, 0}, sort, 0, 0});
        map_quantifiers++;
        free(names);
        return abstract_unary();
    }

    /* Le variabili, in vista mentre si legge la condizione. Una coppia ha
     * due posti, le sue componenti (17p). */
    int outer = visible_count, positive = abstract_positive;
    int *slot = arena_alloc((letters ? (size_t)letters : 1) * sizeof *slot);
    if (!slot) { free(names); return sentence_new(S_TRUE, NULL, NULL, start); }
    for (int i = 0; i < letters && !syntax_error; i++) {
        slot[i] = slot_bind(names[i].letter, names[i].index, sort);
        if (second >= 0 && slot[i] >= 0) pair_make(slot[i], second);
    }
    if (kind == S_EXISTS) abstract_positive = 0;
    family_slot = -1;
    Sentence *node = abstract_unary();
    abstract_positive = positive;
    visible_count = outer;
    if (syntax_error) { free(names); return node; }

    /* 17p. \forall i \in I\ (X_{i} \subseteq S) contiene solo la
     * dichiarazione di una famiglia: è la dichiarazione. */
    if (kind == S_FORALL && letters == 1 && node->kind == S_TRUE && family_slot == slot[0]) { free(names); return node; }

    /* Senza insieme: ogni lettera deve averlo imparato dall'uso, e la
     * condizione deve obbligarla a stare lì (per un "per ogni" deve farlo
     * la sua negazione, come in 17m). Una coppia lo impara per tutte e due
     * le componenti insieme, da un'appartenenza (tuple_widen()). */
    for (int i = 0; i < letters && sort < 0; i++)
        if (slot_data[slot[i]].sort < 0 || (slot_data[slot[i]].pair >= 0 && slot_data[slot_data[slot[i]].pair].sort < 0) ||
            !sentence_forces(node, kind == S_FORALL, slot[i]))
            syntax("a quantifier without a set is allowed only if the condition forces the letter to lie in a set, with a membership in a declared subset or relation");

    /* \in X, con X una parte, o (17v) un insieme scritto come nei libri:
     * la forma svolta. Poi un nodo per lettera, dall'ultima alla prima; per
     * una coppia due, la prima componente fuori. */
    for (int i = letters - 1; i >= 0 && (part >= 0 || range) && !syntax_error; i--) {
        chain_link();
        node = sentence_new(kind == S_FORALL ? S_IMPLIES : S_AND, range_member(slot[i], part, range, start), node, start);
    }
    for (int i = letters - 1; i >= 0 && !syntax_error; i--) {
        /* Un livello per lettera, già contato leggendola
         * (abstract_quantifier()), e uno in più per una coppia: 60.000
         * lettere dopo un solo \forall davano un albero che la pila non
         * reggeva, senza che la lettura fosse scesa di un livello. Finito
         * il budget non si costruisce oltre. */
        if (slot_data[slot[i]].pair >= 0) {
            chain_link();
            node = sentence_new(kind, node, NULL, start);
            node->slot = slot_data[slot[i]].pair;
        }
        node = sentence_new(kind, node, NULL, start);
        node->slot = slot[i];
    }
    free(names);
    return node;
}

/* 17p. \exists! x [\in range]\ P, "esiste un solo x tale che P", con il
 * token corrente sul punto esclamativo. Senza insieme, quello di x lo fissa
 * P, che deve obbligarla a starci, come per un "esiste" (17m). Con una parte
 * X per insieme, è \exists! x \in S\ (x \in X \land P). */
static Sentence *abstract_unique(const char *start) {
    next_token();
    int index, sort = -1, part = -1, letter = abstract_letter(&index);
    if (!letter) syntax("after \\exists! a letter is needed");
    SetTerm *range = NULL;
    if (is_command("in")) { next_token(); abstract_range(&sort, &part, &range); }
    if (syntax_error) return sentence_new(S_TRUE, NULL, NULL, start);

    int outer = visible_count, positive = abstract_positive, slot = slot_bind(letter, index, sort);
    abstract_positive = 0;
    Sentence *body = abstract_unary();
    abstract_positive = positive;
    visible_count = outer;
    if (syntax_error) return body;
    if (slot_data[slot].pair >= 0) syntax("\\exists! is read for an element, not for a pair");
    else if (sort < 0 && (slot_data[slot].sort < 0 || !sentence_forces(body, 0, slot)))
        syntax("\\exists! without a set is allowed only if the condition forces the letter to lie in a set, with a membership");
    if (part >= 0 || range) body = sentence_new(S_AND, range_member(slot, part, range, start), body, start);
    Sentence *unique = sentence_new(S_UNIQUE, body, NULL, start);
    unique->slot = slot;
    return unique;
}

/* 17w. L'EQUIPOTENZA
 *
 * (Sta qui, prima di abstract_unary() che la legge; la lettera è venuta dopo
 * le altre.)
 *
 * A \sim B, "A e B sono equipotenti", vuol dire che c'è una biiezione da A a
 * B. È una definizione, e il programma la usa solo come tale: non conosce il
 * numero degli elementi di un insieme, e non ricava un'equipotenza da altre
 * con regole sulle cardinalità, che sarebbero proprio i teoremi da
 * dimostrare. Il lettore ne fa un nodo S_EQUIPOTENT, e il capitolo 28 lo usa
 * come un "esiste" su due applicazioni, una l'inversa dell'altra (28q di
 * main.c): da un'ipotesi A \sim B nascono una biiezione con un nome e la sua
 * inversa; una tesi A \sim B si dimostra costruendone una.
 *
 * I lati sono insiemi di cui il capitolo 28 conosce gli elementi:
 *
 *     lato    := fattore [ \times fattore ]
 *     fattore := base [ '^' ( '{' fattore '}' | Set ) ]
 *     base    := Set | '(' fattore ')'
 *
 * con Set una lettera, anche con un pedice numerico (S_{12}), o
 * \mathcal{P}(Set). T^{S} è l'insieme delle applicazioni da S a T, e
 * (S^{T})^{V} quello delle applicazioni da V a S^{T}: insiemi di oggetti
 * come in 17v. Un prodotto S \times T non è un insieme dell'enunciato: i
 * suoi elementi sono coppie, cioè due variabili (17p), e un'applicazione da
 * un prodotto è un'applicazione di due argomenti. Per questo un lato ha al
 * più due componenti, e un esponente non può essere un prodotto né
 * un'unione, S^{T \times V} o S^{T \cup V}: le applicazioni di due argomenti,
 * o da un'unione, non sono elementi di un insieme del capitolo 28, e il
 * lettore lo dice.
 *
 * Il nodo porta, per ogni lato, una variabile nuova per componente: sono le
 * variabili con cui il capitolo 28 scrive che due applicazioni sono una
 * l'inversa dell'altra (28q). Le prende da qui perché siano le stesse in
 * ogni ramo della ricerca: crearle lì consumerebbe un posto di slot_data
 * a ogni tentativo. */

/* 17w. Ritorna 1 se tra il token corrente e la fine della condizione che vi
 * comincia (un connettivo o una parentesi chiusa fuori dalle parentesi
 * aperte nel frattempo, o la fine del testo) c'è un \sim, anche lui fuori
 * da quelle parentesi. Non legge nulla. */
static int equipotence_ahead(void) {
    static const char *const ends[] = {"land", "wedge", "lor", "vee", "implies", "Rightarrow", "Longrightarrow",
                                       "iff", "Leftrightarrow", "Longleftrightarrow"};
    ParserState before = parser_save();
    int depth = 0, found = 0;
    for (int end = 0; token.kind != T_END && !found && !end; next_token()) {
        if (token.kind == T_OPEN || is_char('{')) { depth++; continue; }
        if (token.kind == T_CLOSE || is_char('}')) { end = --depth < 0; continue; }
        for (size_t i = 0; i < sizeof ends / sizeof *ends && !depth; i++) end = end || is_command(ends[i]);
        found = !depth && !end && is_command("sim");
    }
    parser_restore(before);
    return found;
}

static int equipotence_factor(void);

/* 17w. Il motivo per un esponente che è un prodotto o un'unione. Lo usa
 * anche prove() (capitolo 20) quando il lettore si ferma prima, su
 * un'ipotesi che non sa leggere, come T \cap V = \emptyset tra i due insiemi
 * dell'unione. */
static const char *const equipotence_exponent_reason =
    "maps from a product or from a union, S^{T \\times V} or S^{T \\cup V}, are not a set of objects of chapter 28: a map of two "
    "arguments, or defined on a union of two sets, is not an element of a set of the statement";

/* 17w. Ritorna 1 se formula ha un esponente tra graffe con dentro \times o
 * \cup, come S^{T \cup V}. Usa il lettore di token, e lascia il suo stato da
 * reimpostare. */
static int equipotence_bad_exponent(const char *formula) {
    int found = 0, depth = 0, inside = 0;
    syntax_error = NULL;
    cursor = formula;
    for (next_token(); token.kind != T_END && !found; next_token()) {
        if (is_char('^')) { next_token(); if (is_char('{')) { inside = 1; depth = 1; } continue; }
        if (!inside) continue;
        if (is_char('{')) depth++;
        if (is_char('}') && --depth == 0) inside = 0;
        found = is_command("times") || is_command("cup");
    }
    syntax_error = NULL;
    return found;
}

/* 17w. base := Set | '(' fattore ')': ritorna il posto dell'insieme. */
static int equipotence_base(void) {
    if (token.kind != T_OPEN) return abstract_sort();
    next_token();
    int sort = equipotence_factor();
    if (token.kind == T_CLOSE) next_token(); else syntax("the closing parenthesis is missing");
    return sort;
}

/* 17w. fattore := base [ '^' ( '{' fattore '}' | Set ) ]: con l'apice è
 * l'insieme delle applicazioni dall'esponente alla base (17v). Ritorna il
 * posto dell'insieme. */
static int equipotence_factor(void) {
    int target = equipotence_base();
    if (!is_char('^') || syntax_error) return target;
    next_token();
    int braces = is_char('{');
    if (braces) next_token();
    int base = braces ? equipotence_factor() : abstract_sort();
    if (braces && (is_command("times") || is_command("cup"))) {
        syntax(equipotence_exponent_reason);
        return target;
    }
    if (braces) expect_char('}', "} is missing");
    return syntax_error ? target : sort_derived(SORT_MAPS, base, target);
}

/* 17w. lato := fattore [ \times fattore ]: mette in sort[] gli insiemi delle
 * componenti e ritorna quante sono. */
static int equipotence_side(int *sort) {
    sort[0] = equipotence_factor();
    if (!is_command("times")) return 1;
    next_token();
    sort[1] = equipotence_factor();
    if (is_command("times")) syntax("a side of an equinumerosity is a set or the product of two: a product of three sets is not handled");
    return 2;
}

/* 17w. Prova a leggere "lato \sim lato" (vedi la testa del paragrafo).
 * Ritorna NULL, senza leggere nulla, se la condizione che comincia qui non
 * ha un \sim; altrimenti il nodo, e gli errori sono annotati con syntax(). */
static Sentence *abstract_equipotence(const char *start) {
    if (!equipotence_ahead()) return NULL;
    Sentence *s = sentence_new(S_EQUIPOTENT, NULL, NULL, start);
    int sort[2][2] = {{0, 0}, {0, 0}};
    s->sides[0] = equipotence_side(sort[0]);
    if (!is_command("sim") && !syntax_error) syntax("in A \\sim B, each of the two sides is a set or the product of two sets");
    if (syntax_error) return s;
    next_token();
    s->sides[1] = equipotence_side(sort[1]);
    for (int k = 0; k < 2 && !syntax_error; k++)
        for (int i = 0; i < s->sides[k]; i++) {
            int index, letter = fresh_name(&index), slot = slot_new(letter, index, sort[k][i]);
            s->side_slot[k][i] = slot < 0 ? 0 : slot;
        }
    s->end = consumed;
    return s;
}

/* 17x. IL NUMERO DEGLI ELEMENTI
 *
 * (Sta qui, prima di abstract_unary() che lo legge; la lettera è venuta dopo
 * le altre.)
 *
 * |T| = 3, "T ha tre elementi", con T un insieme scritto come nei libri
 * (17p): un insieme qualsiasi, una parte, un'immagine, un insieme dato da
 * una regola o da un elenco, \mathcal{P}(S), o una relazione, i cui membri
 * sono coppie. Le sbarre possono essere \left| e \right|.
 *
 * Il numero è scritto, e non una lettera, perché solo così la condizione si
 * dice senza i numeri naturali, con le variabili e l'uguaglianza che il
 * capitolo 28 ha già:
 *
 *   almeno n:  esistono x_1, ..., x_n in T, a due a due diversi;
 *   al più n:  comunque si prendano x_1, ..., x_{n+1} in T, due sono uguali
 *              (per n = 0: nessun elemento sta in T).
 *
 * Sono le definizioni. T ha almeno n elementi quando c'è un'applicazione
 * iniettiva da \{1, ..., n\} a T, cioè quando ha n elementi distinti; ne ha
 * al più n quando non ne ha almeno n + 1. |T| = n è le due insieme,
 * |T| \ge n e |T| \le n una sola; \neq, < e > sono le negazioni di =, \ge e
 * \le. Il lettore ne fa un nodo S_COUNT della notazione dei libri, lo
 * svolgimento (17q, unfold_count()) lo traduce così, e 28h ricontrolla la
 * traduzione contando davvero i membri nei modelli finiti. Il capitolo 28 e
 * il verificatore vedono solo l'enunciato svolto: non hanno regole nuove.
 *
 * Un'alternativa per |T| = n era una sola condizione, "ci sono n elementi
 * distinti di T e ogni altro è uno di loro". È equivalente e più corta, ma
 * vale solo per l'uguaglianza: le due metà servono comunque per \le e \ge, e
 * una regola sola per tutti i confronti è più semplice da ricontrollare.
 *
 * Resta fuori, e il verdetto lo dice (count_reason): |S| = n con n una
 * lettera, 2^{n}, mn, che chiedono i numeri naturali e l'induzione sul
 * numero degli elementi; |S| = \infty e |S| < \infty; due numeri di elementi
 * confrontati tra loro, |S| = |T|, per cui c'è S \sim T (17w).
 *
 * Il costo cresce con il numero scritto, e non c'è un tetto: lo svolgimento
 * ha n variabili e n(n - 1)/2 coppie, e un numero grande riempie la memoria
 * di lavoro; prima ancora finiscono i budget di chi cerca, perché un modello
 * di d elementi ha d^{n+1} scelte da provare per "al più n". Il verdetto è
 * allora quello di una risorsa finita, mai un sì o un no. */

/* 17x. Il motivo per un numero di elementi che non è confrontato con un
 * numero scritto. Lo usa anche prove_core() (capitolo 20), per l'enunciato
 * in cui il lettore si è fermato prima di arrivarci. */
static const char count_reason[] =
    "the number of elements of a set is handled only between arbitrary sets and compared with a written number, as |S| = 3 or |S| "
    "\\le 2: counting with a letter needs induction on the number of elements, which chapter 28 does not do, and calling a set "
    "infinite needs, for its countable subsets, the axiom of choice";

/* 17x. Quanti numeri di elementi il lettore ha incontrato nell'enunciato in
 * corso, anche senza riuscire a leggerli: lo azzera abstract_statement().
 * Se è zero e l'enunciato ne scrive, il lettore si è fermato prima. */
static int count_met;

/* 17x. Legge '|' setterm '|' confronto intero, con il token corrente sulla
 * sbarra aperta, e ritorna il nodo S_COUNT, negato per \neq, < e >. start è
 * l'inizio del testo. Gli errori sono annotati con syntax(). */
static Sentence *abstract_count(const char *start) {
    int left = token.kind == T_ABS_OPEN;
    count_met++;
    next_token();
    SetTerm *set = abstract_set_term();
    if (syntax_error) return sentence_new(S_TRUE, NULL, NULL, start);
    if (left ? token.kind == T_ABS_CLOSE : is_char('|')) next_token();
    else syntax("the bar closing the number of elements of a set, |T|, is missing");
    if (!set->arity && !syntax_error) syntax("it is not known what the empty set whose elements are counted is a set of");
    for (int i = 0; i < set->arity && !syntax_error; i++)
        if (set->sort[i] < 0) syntax("it is not known which set the elements written in braces lie in");

    /* Il confronto. I tre negati si leggono come il loro contrario. */
    int equal = is_char('=') || is_command("neq") || is_command("ne");
    int least = is_command("ge") || is_command("geq") || is_char('<'), most = is_command("le") || is_command("leq") || is_char('>');
    int negate = is_command("neq") || is_command("ne") || is_char('<') || is_char('>');
    if (!equal && !least && !most) syntax(count_reason);
    next_token();

    /* Il numero: scritto, e non l'inizio di un conto come 2^{n} o 2n. Uno
     * che non sta in un int non si può svolgere, perché chiederebbe più
     * memoria di quella di lavoro: è una risorsa finita, e il verdetto è
     * lo stesso che dà unfold_count() per un numero solo grande. */
    if (token.kind != T_NUM) syntax(count_reason);
    else if (token.value >= INT_MAX) { fail(OUT_OF_MEMORY); syntax(OUT_OF_MEMORY); }
    int number = syntax_error ? 0 : (int)token.value;
    next_token();
    if (is_char('^') || is_char('+') || is_char('-') || is_char('!') || is_char('/') || token.kind == T_LETTER ||
        is_command("cdot") || is_command("times")) syntax(count_reason);
    if (syntax_error) return sentence_new(S_TRUE, NULL, NULL, start);

    Sentence *s = sentence_new(S_COUNT, NULL, NULL, start);
    s->set = set;
    s->least = equal || least ? number : 0;
    s->most = equal || most ? number : -1;
    return negate ? sentence_new(S_NOT, s, NULL, start) : s;
}

/* unary: vedi la grammatica in testa al paragrafo, e in 17p. */
static Sentence *abstract_unary(void) {
    const char *start = token.start;
    if (is_command("lnot") || is_command("neg")) {
        int positive = abstract_positive;
        next_token();
        abstract_positive = 0;
        Sentence *inner = abstract_unary();
        abstract_positive = positive;
        return sentence_new(S_NOT, inner, NULL, start);
    }

    /* "Esiste un solo" si distingue da "esiste" al token dopo. */
    if (is_command("exists")) {
        ParserState before = parser_save();
        next_token();
        if (is_char('!')) return abstract_unique(start);
        parser_restore(before);
    }
    if (is_command("forall") || is_command("exists")) return abstract_quantifier(start);

    /* 17x. Una sbarra in testa a una condizione apre un numero di elementi. */
    if (is_char('|') || token.kind == T_ABS_OPEN) return abstract_count(start);

    /* Tra graffe si scrive solo il nome di una relazione (17v), {\le}. */
    ParserState braced = parser_save();
    const char *braced_consumed = consumed;
    int braced_index;
    if (is_char('{') && !relation_name(&braced_index)) {
        syntax("between braces, at the head of a condition, only the name of a relation is read, as {\\le}");
        return sentence_new(S_TRUE, NULL, NULL, start);
    }
    parser_restore(braced);
    consumed = braced_consumed;

    /* 17w. A \sim B. */
    Sentence *equipotent = abstract_equipotence(start);
    if (equipotent) return equipotent;
    Sentence *declared = abstract_declaration(start);
    if (declared) return declared;

    /* Un confronto o un'appartenenza tra elementi; poi un confronto tra
     * insiemi (17p), come f(X) = f(Y), dove i membri sono insiemi e non
     * elementi. Anche loro possono cominciare con una parentesi: se la
     * lettura non riesce si torna indietro, e la parentesi deve aprire una
     * formula. Un tentativo può aver dato un insieme a una variabile che non
     * lo aveva, o aver letto variabili e insiemi nuovi: si rimette tutto
     * com'era (reader_back()). */
    ReaderMark mark = reader_mark();
    Sentence *atom = abstract_atom(start);
    if (atom && !syntax_error) return atom;
    const char *problem = syntax_error, *where = syntax_where;
    reader_back(&mark);
    int seen = 0;
    Sentence *relation = abstract_set_relation(start, &seen);
    if (relation && !syntax_error) return relation;

    /* Il confronto tra insiemi, se è arrivato a leggere la relazione, è
     * andato più avanti: il suo errore è il più preciso. */
    if (seen && syntax_error) { problem = syntax_error; where = syntax_where; }
    reader_back(&mark);
    if (token.kind == T_OPEN) {
        next_token();
        Sentence *inner = abstract_formula();
        if (token.kind == T_CLOSE) next_token(); else syntax("the closing parenthesis is missing");

        /* Se nemmeno così si legge, l'errore più preciso è quello del
         * tentativo arrivato più avanti nel testo: il confronto, se si è
         * fermato dopo la formula tra parentesi; altrimenti questa. */
        if (syntax_error && problem && where >= syntax_where) syntax_error = problem;
        return inner;
    }
    syntax(problem ? problem : "a condition is needed: an equality between elements, a membership, or a formula in parentheses");
    return sentence_new(S_TRUE, NULL, NULL, start);
}

/* Gli operandi delle catene di \land e di \lor che si stanno leggendo, una
 * dentro l'altra: una pila. Ogni catena usa il tratto da dove l'ha trovata
 * fino a chain_count, e la rimette com'era prima di ritornare. Il vettore è
 * posseduto qui e si riusa tra gli enunciati; nessuno ne conserva indirizzi,
 * perché una crescita può spostarlo. */
static Sentence **chain_items;
static size_t chain_count, chain_capacity;

/* Ritorna l'albero degli operandi di posto [from, to), con to > from, uniti
 * a due a due dal connettivo kind: la prima metà (la più lunga, se sono
 * dispari) con la seconda. start è dove comincia la catena nel testo.
 *
 * Perché a metà. \land e \lor sono associativi: comunque si mettano le
 * parentesi la condizione è la stessa. Unendo ogni operando al precedente
 * ("a pettine") n ipotesi danno un albero di n livelli, e ogni funzione
 * ricorsiva che lo visita usa n livelli di pila: con decine di migliaia di
 * ipotesi il programma si fermava (capitolo 2, la pila di lavoro), e il
 * verificatore rifiutava già oltre 4000. A metà i livelli sono il
 * logaritmo di n. */
static Sentence *chain_tree(SentenceKind kind, size_t from, size_t to, const char *start) {
    if (to - from == 1) return chain_items[from];
    size_t middle = from + (to - from + 1) / 2;
    Sentence *a = chain_tree(kind, from, middle, start), *b = chain_tree(kind, middle, to, start);
    return sentence_new(kind, a, b, start);
}

/* Quanti operandi può avere una catena di \land o di \lor che resta a
 * pettine. Più lunga, è unita a metà (chain_tree()). */
#define CHAIN_COMB 64

/* chain := operand { (word | other) operand }
 *
 * Legge una catena di condizioni unite dal connettivo kind, scritto con il
 * comando word o con other, e ne ritorna l'albero. Ogni condizione è letta
 * da operand.
 *
 * Fino a CHAIN_COMB operandi l'albero è a pettine, ogni operando unito ai
 * precedenti, com'è sempre stato: la forma dell'albero decide l'ordine in
 * cui la ricerca prova le cose, e cambiarla sposta, in pochi casi, che
 * cosa si riesce a dimostrare (su 11.200 enunciati generati, 10 dimostrati
 * in più e 4 in meno). Oltre, la catena è unita a metà: sono le lunghe
 * liste di ipotesi, che a pettine costerebbero un livello di pila per
 * ipotesi. La soglia guarda la catena e non l'enunciato: lo stesso
 * enunciato, scritto con più spazi, ha lo stesso albero. I livelli che la
 * catena aggiunge all'albero si contano (chain_link()): quelli del pettine
 * uno per anello, quelli della metà il loro logaritmo. */
static Sentence *abstract_chain(SentenceKind kind, Sentence *(*operand)(void), const char *word, const char *other) {
    const char *start = token.start;
    size_t base = chain_count;
    for (;;) {
        /* L'operando va letto prima di fargli posto: dentro può esserci
         * un'altra catena, che usa e rilascia la stessa pila. */
        Sentence *node = operand();
        if (!work_reserve((void **)&chain_items, &chain_capacity, chain_count + 1, sizeof *chain_items)) { chain_count = base; return node; }
        chain_items[chain_count++] = node;
        if (!is_command(word) && !is_command(other)) break;
        next_token();
    }
    size_t count = chain_count - base;
    Sentence *tree = chain_items[base];
    if (count > CHAIN_COMB) {
        for (size_t half = count; half > 1; half = (half + 1) / 2) chain_link();
        tree = chain_tree(kind, base, chain_count, start);
    } else {
        for (size_t i = base + 1; i < chain_count; i++) {
            chain_link();
            tree = sentence_new(kind, tree, chain_items[i], start);
        }
    }
    chain_count = base;
    return tree;
}

/* conjunction := unary { \land unary } */
static Sentence *abstract_conjunction(void) { return abstract_chain(S_AND, abstract_unary, "land", "wedge"); }

/* disjunction := conjunction { \lor conjunction } */
static Sentence *abstract_disjunction(void) { return abstract_chain(S_OR, abstract_conjunction, "lor", "vee"); }

/* implication := disjunction [ \implies implication ]
 *
 * A sinistra di un'implicazione non si è "in testa alla tesi": lì un "per
 * ogni applicazione" sarebbe un'ipotesi su tutte le applicazioni. Che il
 * primo pezzo sia un'ipotesi lo si sa solo dopo averlo letto, quindi lo si
 * controlla allora, contando quanti ne ha incontrati. */
static Sentence *abstract_implication(void) {
    const char *start = token.start;
    int before = map_quantifiers;
    Sentence *node = abstract_disjunction();
    if (!is_command("implies") && !is_command("Rightarrow") && !is_command("Longrightarrow")) return node;
    if (map_quantifiers != before) syntax("\\forall f \\in T^{S} is read only at the head of the conclusion, where it counts as a declaration: a hypothesis on all maps is not handled");
    next_token();
    Sentence *right = abstract_implication();
    return sentence_new(S_IMPLIES, node, right, start);
}

/* formula := implication { \iff implication }
 *
 * I due lati di un'equivalenza fanno ciascuno anche da ipotesi dell'altro:
 * vale lo stesso controllo. */
static Sentence *abstract_formula(void) {
    const char *start = token.start;
    int before = map_quantifiers;
    Sentence *node = abstract_implication();
    while (is_command("iff") || is_command("Leftrightarrow") || is_command("Longleftrightarrow")) {
        chain_link();
        next_token();
        Sentence *right = abstract_implication();
        node = sentence_new(S_IFF, node, right, start);
        if (map_quantifiers != before) syntax("\\forall f \\in T^{S} is read only at the head of the conclusion, where it counts as a declaration: in an equivalence each of the two sides is also a hypothesis, and a hypothesis on all maps is not handled");
    }
    return node;
}

/* Ritorna 1 se in s c'è una dichiarazione fuori posto. allowed dice se nel
 * punto di s una dichiarazione è ammessa: lo è tra le ipotesi, attraverso
 * le sole congiunzioni. */
static int declaration_misplaced(const Sentence *s, int allowed) {
    if (!s) return 0;
    if (s->kind == S_TRUE) return !allowed;
    if (s->kind == S_AND) return declaration_misplaced(s->a, allowed) || declaration_misplaced(s->b, allowed);
    return declaration_misplaced(s->a, 0) || declaration_misplaced(s->b, 0);
}

/* 17v. Ritorna 1 se ciò che segue, dopo delle parentesi aperte, comincia
 * con "nome \subseteq": la dichiarazione della parte di lettera letter e
 * pedice index, in testa alla condizione. Ripristina tutto lo stato letto. */
static int declared_inside(int letter,int index) {
    ParserState before = parser_save();
    const char *kept=consumed;
    while (token.kind == T_OPEN) next_token();
    int sub=0,found=token.kind==T_LETTER && abstract_name(&sub)==letter && sub==index;
    found = found && is_command("subseteq");
    parser_restore(before);
    consumed=kept;
    return found;
}

/* statement: legge l'enunciato su insiemi qualsiasi che comincia al token
 * corrente e ne ritorna l'albero, lasciando in symbols[] e negli altri
 * elenchi ciò che dichiara. Gli errori sono annotati con syntax(). */
static Sentence *abstract_statement(void) {
    QuantifierName *names = NULL;
    size_t name_capacity = 0;
    SlotSet nonempty=SLOT_EMPTY; /* Indici degli insiemi esplicitamente non vuoti. */
    symbol_count = sort_count = slot_count = visible_count = definition_count = builder_depth = 0;
    /* La prima cella resta un approdo sicuro anche se una regola segnala
     * un errore e restituisce il suo indice di riserva zero. */
    if (!work_reserve((void **)&sort_data,&sort_capacity,1,sizeof *sort_data))
        return sentence_new(S_TRUE,NULL,NULL,token.start);
    describe_count = describe_allowed = part_template_count = count_met = 0;
    if (symbol_bound_capacity) memset(symbol_bound, 0, symbol_bound_capacity * sizeof *symbol_bound);
    abstract_positive = 1;
    abstract_example = map_quantifiers = 0;
    family_slot = -1;

    /* I nomi che il testo usa: lo svolgimento (17q) dà alle variabili che
     * crea nomi che non compaiono, presi con fresh_name(): una lettera
     * libera, o, finite quelle, una lettera con un pedice non scritto. */
    unfolding_reset(token.start);

    /* In testa, gli "esiste" di un esempio: insiemi, parti e relazioni,
     * un'applicazione. Un "esiste" di un altro tipo è già parte della
     * condizione: si torna indietro e lo legge lei. */
    while (is_command("exists") && !syntax_error) {
        ParserState before = parser_save();
        const char *kept = consumed;
        Symbol shape = {0, 0, 1, {0, 0}, TRUTH, 0, 0};
        int count = 0, operation = 0, sets = 1, sorts_before = sort_count, symbols_before = symbol_count;
        do {
            if (!work_reserve((void **)&names, &name_capacity, (size_t)count + 1, sizeof *names)) {
                free(names); return sentence_new(S_TRUE, NULL, NULL, kept);
            }
            next_token();  /* supera il quantificatore, poi ogni virgola */
            names[count].letter = operation_name();
            if (names[count].letter) { operation = 1; names[count].index = 0; next_token(); }
            else names[count].letter = abstract_name(&names[count].index);
            sets = sets && names[count].letter < 128 && isupper(names[count].letter) && names[count].index>=0;
            if (!names[count].letter) break;
            count++;
        } while (is_char(','));
        int parts = count > 0 && !operation && is_command("subseteq"), map = count == 1 && is_command("colon");

        /* 17v. \exists {\le_{S}}, {\le_{T}}: delle relazioni da cercare,
         * scritte con un comando e con l'insieme per pedice. Ognuna è una
         * relazione tra quell'insieme e sé stesso, come \le_{S} vuol dire
         * nei libri; l'insieme deve essere già stato introdotto. */
        int orders = count > 0 && !operation && !parts && !map;
        for (int i = 0; i < count && orders; i++) {
            /* Decodifica solo dopo aver riconosciuto il tag letterale:
             * sottrarre un indice numerico INT_MAX traboccherebbe. */
            orders = names[i].letter >= RELATION_NAMES && names[i].index <= LETTER_INDEX &&
                     sort_index_find(LETTER_INDEX - names[i].index) >= 0;
        }
        if (orders) {
            for (int i = 0; i < count && !syntax_error; i++) {
                int sort = sort_index_find(LETTER_INDEX - names[i].index);
                symbol_add((Symbol){names[i].letter, names[i].index, 2, {sort, sort}, TRUTH, 0, 0});
            }
            abstract_example = 1;
            continue;
        }

        /* \exists f, g \in T^{S}: delle applicazioni da S a T. Si distingue
         * da \exists x \in S, che è già parte della condizione, solo
         * dall'apice dopo l'insieme. */
        if (count > 0 && !operation && !parts && !map && !sets && is_command("in")) {
            next_token();
            shape.range = abstract_sort();
            if (!syntax_error && is_char('^')) {
                next_token();
                int braces = is_char('{');
                if (braces) next_token();
                shape.domain[0] = abstract_sort();
                if (braces) expect_char('}', "} is missing");
                for (int i = 0; i < count && !syntax_error; i++) {
                    shape.name = names[i].letter;
                    shape.index = names[i].index;
                    symbol_add(shape);
                }
                abstract_example = 1;
                continue;
            }
        }
        if (!parts && !map && !(sets && count > 0)) {
            /* Si torna indietro del tutto: anche i simboli. Leggendo
             * \mathcal{P}(S) dopo \exists x \in nasce, con l'insieme delle
             * parti, il suo simbolo di struttura; rimesso il solo numero
             * degli insiemi, quel simbolo restava con un insieme che non
             * c'è più, e i modelli leggevano oltre le loro coordinate. */
            parser_restore(before);
            consumed = kept;
            sort_count = sorts_before;
            symbol_count = symbols_before;
            break;
        }
        abstract_example = 1;

        /* 17v. \exists F\ ((F \subseteq \mathcal{P}(S) \land ...)): la lettera
         * è una parte da cercare, che la condizione dichiara subito, in
         * testa alle sue congiunzioni; non è un insieme. Il quantificatore
         * non dice altro: si salta, e la dichiarazione la legge la
         * condizione. */
        if (!parts && !map && count == 1 && declared_inside(names[0].letter,names[0].index)) continue;

        /* Conserva anche la condizione di non vacuita: la ricerca dei
         * modelli ammette insiemi vuoti, quindi saltarla cambierebbe la
         * richiesta. La condizione diventera un normale esistenziale. */
        if (!parts && !map) {
            if (is_command("neq") || is_command("ne")) {
                for (int i = 0; i < count; i++)
                    nonempty=slot_set_with(nonempty,sort_index_sub(names[i].letter,names[i].index));
                next_token();
                if (is_command("emptyset") || is_command("varnothing")) next_token(); else syntax("after \\exists S \\neq \\emptyset is needed");
            } else for (int i=0;i<count;i++) sort_index_sub(names[i].letter,names[i].index);
            continue;
        }

        /* Il resto della dichiarazione, comune a tutti i nomi letti. */
        next_token();
        shape.domain[0] = abstract_sort();
        if (is_command("times")) { next_token(); shape.domain[1] = abstract_sort(); shape.arity = 2; }
        if (map) {
            if (is_command("to") || is_command("rightarrow") || is_command("longrightarrow")) next_token();
            else syntax("in a declaration f \\colon A \\to B, \\to is missing");
            shape.range = abstract_sort();
            if (operation && shape.arity != 2) syntax("an operation is declared on a set of pairs, A \\times B");
        }
        for (int i = 0; i < count && !syntax_error; i++) {
            shape.name = names[i].letter;
            shape.index = names[i].index;
            symbol_add(shape);
        }
    }

    free(names);

    /* La condizione. Chi chiede un esempio ha già dichiarato tutto, anche
     * gli insiemi: uno che comparisse solo qui non si saprebbe se va
     * cercato anche lui o se l'enunciato vale per ogni sua scelta. Gli
     * insiemi di parti e di applicazioni (17v) non contano: sono fatti di
     * quelli introdotti. */
    int sorts_declared = 0, sorts_used = 0;
    for (int i = 0; i < sort_count; i++) sorts_declared += sort_data[i].kind == SORT_PLAIN;
    Sentence *root = abstract_formula();
    /* S non vuoto equivale a esiste x in S con x=x. Scriverlo nell'albero
     * porta l'ipotesi anche al certificato: un esempio vuoto non puo piu
     * soddisfare per vacuita una condizione chiesta su un insieme non vuoto. */
    for (int i = 0; i < sort_count && !syntax_error; i++) if (slot_set_contains(nonempty,i)) {
        int index,letter=fresh_name(&index);
        int slot=slot_new(letter,index,i);
        if (slot < 0) break;
        Elem *x = elem_new(-1, slot, NULL, NULL);
        Sentence *equal = sentence_new(S_EQUAL, NULL, NULL, root->start);
        equal->left = equal->right = x;
        Sentence *exists = sentence_new(S_EXISTS, equal, NULL, root->start);
        exists->slot = slot;
        chain_link();  /* un livello per ogni insieme non vuoto dell'elenco */
        root = sentence_new(S_AND, exists, root, root->start);
    }
    if (token.kind != T_END) syntax("unexpected text after the statement");
    for (int i = 0; i < sort_count; i++) sorts_used += sort_data[i].kind == SORT_PLAIN;
    if (abstract_example && sorts_used != sorts_declared) syntax("in a statement that asks for an example every set must be introduced with \\exists");

    /* 17u. Dove un "per ogni parte" vale quanto una dichiarazione. Nella
     * condizione di un esempio no: lì ciò che è dichiarato è cercato, e
     * "per ogni" diventerebbe "esiste". */
    if (!abstract_example && !syntax_error && !failure) root = parts_declare(root);

    /* Nella condizione di un esempio una definizione (17p), R = \{...\}, sta
     * tra le congiunzioni più esterne, come tra le ipotesi: dà un nome a un
     * insieme fatto di ciò che l'esempio cerca. */
    /* Dopo un errore l'albero è incompleto: non si visita, e chi chiama
     * trova l'errore in `failure` o in syntax_error. */
    if (failure || syntax_error) return root;
    int misplaced = root->kind == S_IMPLIES && !abstract_example ? declaration_misplaced(root->a, 1) || declaration_misplaced(root->b, 0)
                                                                  : declaration_misplaced(root, abstract_example);
    if (misplaced) syntax("a map, an operation, a subset, an element or a set is declared or defined only among the hypotheses, at the top of the statement");
    return root;
}

/* 17q. LO SVOLGIMENTO DELLA NOTAZIONE DEI LIBRI
 *
 * Il capitolo 28 ragiona con le sole condizioni di 17o: uguaglianze tra
 * elementi, appartenenze a una parte o a una relazione dichiarata,
 * connettivi e quantificatori su elementi. Qui ogni nodo di 17p diventa la
 * condizione che abbrevia, come la scriverebbe chi non usa la notazione degli
 * insiemi:
 *
 *     t \in \{(x, y) \mid c\}       c, con le componenti di t al posto di x e y
 *     t \in f(E)                    \exists u\ (u \in E \land f(u) = t)
 *     t \in f^{-1}(E)               f(t) \in E
 *     t \in E \cup F, \cap, \setminus, \triangle
 *                                   t \in E \lor t \in F, \land, "e non", "o l'uno o l'altro"
 *     t \in \bigcup_{i \in I} E     \exists i \in I\ (t \in E)
 *     t \in \{a, b\}                t = a \lor t = b
 *     t \in S, t \in \emptyset      vero, falso
 *     E = F, E \subseteq F          \forall t\ (t \in E \iff t \in F), \implies
 *     E \subsetneq F                E \subseteq F \land \lnot (F \subseteq E)
 *     \exists! x\ P                 \exists x\ (P \land \forall z\ (P[z / x] \implies z = x))
 *
 * dove le appartenenze a destra si svolgono a loro volta. Uno schema che
 * ripete una lettera, (x, x), dà in più l'uguaglianza delle componenti che
 * vanno al suo posto.
 *
 * La sostituzione si fa sull'albero, non sul testo, e la cattura di una
 * lettera non può succedere: una variabile è un posto (slot), non una
 * lettera. Ogni copia della condizione di un insieme, una per appartenenza,
 * ha i suoi quantificatori con posti nuovi, e così ogni variabile che lo
 * svolgimento crea (la t di un'uguaglianza tra insiemi, la u di
 * un'immagine): due copie non condividono mai un posto, nemmeno una dentro
 * l'altra. Restano le lettere, che servono a scrivere la dimostrazione e il
 * certificato, e lì una cattura sarebbe possibile: per questo ogni posto
 * nuovo riceve un nome che l'enunciato non usa (fresh_name(): una lettera
 * libera o, finite quelle, una lettera con un pedice che il testo non scrive
 * e che non è la componente di una coppia), diverso da quelli di tutte le
 * variabili nuove. I quantificatori
 * scritti nell'enunciato, fuori da ogni insieme, tengono il loro posto e la
 * loro lettera: la dimostrazione li cita come sono scritti.
 *
 * Il controllo indipendente è nel capitolo 28 (28h): l'enunciato com'è
 * scritto, con i nodi di 17p, si calcola su molti modelli finiti con un
 * valutatore che non sostituisce nulla (lega le lettere degli insiemi ai
 * valori, come un ambiente), e deve dare lo stesso valore dell'enunciato
 * svolto.
 */

/* Quante copie della condizione di un insieme si stanno svolgendo una
 * dentro l'altra. Fuori da ogni copia (0) un quantificatore tiene il suo
 * posto. */
static int unfold_copying;

/* Ritorna il posto di una variabile nuova dell'insieme sort, con una lettera
 * che l'enunciato non usa. */
static int unfold_slot(int sort) {
    int index, letter = fresh_name(&index), slot = slot_new(letter, index, sort);
    return slot < 0 ? 0 : slot;
}

/* Ritorna 1 se s è la costante vero, -1 se è la costante falso (vero
 * negato), 0 altrimenti. Lo svolgimento le produce per t \in S e t \in
 * \emptyset. */
static int unfold_constant(const Sentence *s) {
    if (s->kind == S_TRUE) return 1;
    return s->kind == S_NOT && s->a->kind == S_TRUE ? -1 : 0;
}

/* Ritorna un nuovo nodo di tipo kind, con il testo di from.
 *
 * Un connettivo con una costante per operando si semplifica, perché la
 * dimostrazione non debba portarsi dietro "vero e ..." o "... se e solo se
 * falso". Ogni semplificazione è una legge della logica: vero \land x è x,
 * falso \land x è falso; vero \lor x è vero, falso \lor x è x; vero
 * \implies x è x, falso \implies x è vero, x \implies vero è vero, x
 * \implies falso è \lnot x; vero \iff x è x, falso \iff x è \lnot x. */
static Sentence *unfold_node(SentenceKind kind, Sentence *a, Sentence *b, const Sentence *from) {
    int ca = a ? unfold_constant(a) : 0, cb = b ? unfold_constant(b) : 0;
    if (kind == S_IFF && !ca && cb) { Sentence *swap = a; a = b; b = swap; ca = cb; cb = 0; }
    if (kind == S_AND && (ca || cb)) return ca == 1 ? b : cb == 1 ? a : ca ? a : b;
    if (kind == S_OR && (ca || cb)) return ca == -1 ? b : cb == -1 ? a : ca ? a : b;
    /* 17v. \forall x\ \top è vero e \exists x\ \bot falso anche in un
     * insieme vuoto; \exists x\ \top e \forall x\ \bot no, e restano. Una
     * doppia negazione si toglie: così \bot \iff \bot, che è \lnot \bot, è
     * la costante vero, e non una negazione di negazione che il capitolo 28
     * non saprebbe leggere come tale. */
    if ((kind == S_FORALL && ca == 1) || (kind == S_EXISTS && ca == -1)) return a;
    if (kind == S_IMPLIES && (ca == -1 || cb == 1)) return unfold_node(S_TRUE, NULL, NULL, from);
    if (kind == S_IMPLIES && ca == 1) return b;
    if (kind == S_IFF && ca == 1) return b;
    if ((kind == S_IMPLIES && cb == -1) || (kind == S_IFF && ca == -1)) {
        if (kind == S_IFF) a = b;
        kind = S_NOT;
        b = NULL;
    }
    if (kind == S_NOT && a->kind == S_NOT) return a->a;
    Sentence *s = sentence_new(kind, a, b, from->start);
    s->end = from->end;
    return s;
}

/* Ritorna l'uguaglianza left = right, con il testo di from. */
static Sentence *unfold_equal(Elem *left, Elem *right, const Sentence *from) {
    Sentence *s = unfold_node(S_EQUAL, NULL, NULL, from);
    s->left = left;
    s->right = right;
    return s;
}

/* Ritorna la congiunzione di a e b; se uno dei due è NULL, l'altro. */
static Sentence *unfold_and(Sentence *a, Sentence *b, const Sentence *from) {
    return !a ? b : !b ? a : unfold_node(S_AND, a, b, from);
}

/* Ritorna l'elemento e con ogni variabile sostituita come dice unfold_to[].
 * Gli elementi non si modificano mai: dove nulla cambia si riusa e. */
static Elem *unfold_elem(Elem *e) {
    if (e->symbol < 0) return unfold_to[e->slot] ? unfold_to[e->slot] : e;
    Elem *a = e->arg[0] ? unfold_elem(e->arg[0]) : NULL, *b = e->arg[1] ? unfold_elem(e->arg[1]) : NULL;
    return a == e->arg[0] && b == e->arg[1] ? e : elem_new(e->symbol, 0, a, b);
}

/* Ritorna la variabile di posto slot, come elemento. */
static Elem *unfold_variable(int slot) { return elem_new(-1, slot, NULL, NULL); }

static Sentence *unfold_sentence(const Sentence *s);
static Sentence *unfold_inclusion(const SetTerm *set, const SetTerm *other, int iff, const Sentence *from);

/* Ritorna l'elemento f(x), con f l'applicazione dell'immagine o della
 * controimmagine set: un simbolo dichiarato, oppure (17v) un elemento di un
 * insieme T^{S}, applicato con il simbolo di struttura. */
static Elem *set_term_apply(const SetTerm *set, Elem *x) {
    return set->items ? elem_new(set->symbol, 0, unfold_elem(set->item[0]), x) : elem_new(set->symbol, 0, x, NULL);
}

/* Ritorna la condizione "il membro t[] sta nell'insieme set", svolta (vedi
 * la tabella in testa al paragrafo). t[] ha set->arity componenti, già
 * svolte; from dà il testo ai nodi nuovi. */
static Sentence *unfold_member(Elem *const *t, const SetTerm *set, const Sentence *from) {
    Sentence *s, *x, *y;
    if (failure) return unfold_node(S_TRUE, NULL, NULL, from);  /* vedi unfold_sentence() */
    switch (set->kind) {
    case ST_SYMBOL: case ST_SECTION:
        s = unfold_node(S_HOLDS, NULL, NULL, from);
        s->left = elem_new(set->symbol, 0, t[0], set->kind == ST_SECTION ? unfold_elem(set->item[0]) : set->arity == 2 ? t[1] : NULL);
        return s;
    case ST_SORT:
        return unfold_node(S_TRUE, NULL, NULL, from);
    case ST_EMPTY:
        return unfold_node(S_NOT, unfold_node(S_TRUE, NULL, NULL, from), NULL, from);
    case ST_LIST:
        s = NULL;
        for (int i = 0; i < set->items; i++) {
            x = unfold_equal(t[0], unfold_elem(set->item[i]), from);
            s = s ? unfold_node(S_OR, s, x, from) : x;
        }
        return s;
    case ST_BUILDER: {
        /* Le componenti di t vanno al posto delle lettere dello schema; una
         * lettera già sostituita da una componente precedente dà
         * un'uguaglianza. */
        Elem *saved[MAX_ARITY];
        Sentence *equal = NULL;
        for (int i = 0; i < set->bounds; i++) { saved[i] = unfold_to[set->bound[i]]; unfold_to[set->bound[i]] = NULL; }
        for (int i = 0; i < set->arity; i++) {
            int slot = set->item[i]->slot;
            if (!unfold_to[slot]) unfold_to[slot] = t[i];
            else equal = unfold_and(equal, unfold_equal(t[i], unfold_to[slot], from), from);
        }
        unfold_copying++;
        s = unfold_sentence(set->condition);
        unfold_copying--;
        for (int i = 0; i < set->bounds; i++) unfold_to[set->bound[i]] = saved[i];
        return unfold_and(equal, s, from);
    }
    case ST_IMAGE: case ST_PREIMAGE: {
        /* f(E): un u del dominio, che sta in E e va in t. f^{-1}(E): f(t) sta
         * in E. */
        const Symbol *f = &symbols[set->symbol];
        if (set->kind == ST_PREIMAGE) {
            Elem *image = set_term_apply(set, t[0]);
            return unfold_member(&image, set->a, from);
        }
        int u = unfold_slot(f->domain[set->items]);
        Elem *argument = unfold_variable(u);
        x = unfold_member(&argument, set->a, from);
        y = unfold_equal(set_term_apply(set, argument), t[0], from);
        s = unfold_node(S_EXISTS, unfold_node(S_AND, x, y, from), NULL, from);
        s->slot = u;
        return s;
    }
    case ST_UNION: case ST_INTER: case ST_DIFF: case ST_SYMDIFF:
        x = unfold_member(t, set->a, from);
        y = unfold_member(t, set->b, from);
        if (set->kind == ST_UNION) return unfold_node(S_OR, x, y, from);
        if (set->kind == ST_INTER) return unfold_node(S_AND, x, y, from);
        if (set->kind == ST_DIFF) return unfold_node(S_AND, x, unfold_node(S_NOT, y, NULL, from), from);
        return unfold_node(S_NOT, unfold_node(S_IFF, x, y, from), NULL, from);
    case ST_BIG_UNION: case ST_BIG_INTER: {
        /* Un indice nuovo, che per un'unione esiste e per un'intersezione
         * varia, nel suo insieme o nella parte symbol. */
        int index = set->bound[0], fresh = unfold_slot(slot_data[index].sort), every = set->kind == ST_BIG_INTER;
        Elem *saved = unfold_to[index];
        unfold_to[index] = unfold_variable(fresh);
        x = unfold_member(t, set->a, from);
        if (set->symbol >= 0 || set->b) {
            /* L'indice sta nella parte symbol, o (17v) nell'insieme b. */
            if (set->b) {
                /* La chiamata puo creare slot e spostare unfold_to: l'argomento
                 * deve stare nel frame, non dentro il vettore riallocabile. */
                Elem *argument = unfold_to[index];
                y = unfold_member(&argument, set->b, from);
            } else {
                y = unfold_node(S_HOLDS, NULL, NULL, from);
                y->left = elem_new(set->symbol, 0, unfold_to[index], NULL);
            }
            x = unfold_node(every ? S_IMPLIES : S_AND, y, x, from);
        }
        unfold_to[index] = saved;
        s = unfold_node(every ? S_FORALL : S_EXISTS, x, NULL, from);
        s->slot = fresh;
        return s;
    }
    case ST_DESCRIBE: {
        /* 17v. t sta in b, con la parte Z uguale ad a: \forall Z\ (Z = a
         * \implies t \in b), con un posto nuovo per Z a ogni copia. */
        int z = set->bound[0], fresh = unfold_slot(slot_data[z].sort);
        Elem *saved = unfold_to[z];
        unfold_to[z] = unfold_variable(fresh);
        x = unfold_inclusion(set_term_part(unfold_to[z]), set->a, 1, from);
        y = unfold_member(t, set->b, from);
        unfold_to[z] = saved;
        s = unfold_node(S_FORALL, unfold_node(S_IMPLIES, x, y, from), NULL, from);
        s->slot = fresh;
        return s;
    }
    case ST_TUPLES:
        /* 17v. t è uno dei membri dell'elenco: componente per componente. */
        s = NULL;
        for (int k = 0; k < set->items; k++) {
            Sentence *same = NULL;
            for (int i = 0; i < set->arity; i++) same = unfold_and(same, unfold_equal(t[i], unfold_elem(set->tuple[k * set->arity + i]), from), from);
            s = s ? unfold_node(S_OR, s, same, from) : same;
        }
        return s;
    case ST_REPLACE: {
        /* 17v. t sta in \{E \mid C\} se per qualche valore delle lettere
         * nuove vale C e t è E: \exists X\ (C \land t = E), con posti nuovi a
         * ogni copia. Se E è un insieme, t è la parte uguale a E. */
        Elem *saved[MAX_ARITY];
        int fresh[MAX_ARITY];
        for (int i = 0; i < set->bounds; i++) {
            saved[i] = unfold_to[set->bound[i]];
            fresh[i] = unfold_slot(slot_data[set->bound[i]].sort);
            unfold_to[set->bound[i]] = unfold_variable(fresh[i]);
        }
        unfold_copying++;
        x = unfold_sentence(set->condition);
        y = set->items ? unfold_equal(t[0], unfold_elem(set->item[0]), from) : unfold_inclusion(set_term_part(t[0]), set->a, 1, from);
        unfold_copying--;
        for (int i = 0; i < set->bounds; i++) unfold_to[set->bound[i]] = saved[i];
        s = unfold_node(S_AND, x, y, from);
        for (int i = set->bounds - 1; i >= 0; i--) {
            s = unfold_node(S_EXISTS, s, NULL, from);
            s->slot = fresh[i];
        }
        return s;
    }
    case ST_PART:
        /* 17v. t sta nella parte X: l'appartenenza (t, X). */
        s = unfold_node(S_HOLDS, NULL, NULL, from);
        s->left = elem_new(set->symbol, 0, t[0], unfold_elem(set->item[0]));
        return s;
    case ST_POWERSET: {
        /* 17v. La parte t sta in \mathcal{P}(E) se ogni suo elemento sta
         * in E: \forall u\ ((u, t) \implies u \in E). */
        int u = unfold_slot(sort_data[set->sort[0]].base);
        Elem *member = unfold_variable(u);
        x = unfold_node(S_HOLDS, NULL, NULL, from);
        x->left = elem_new(set->symbol, 0, member, t[0]);
        s = unfold_node(S_FORALL, unfold_node(S_IMPLIES, x, unfold_member(&member, set->a, from), from), NULL, from);
        s->slot = u;
        return s;
    }
    }
    return unfold_node(S_TRUE, NULL, NULL, from);
}

/* Ritorna la condizione "ogni membro di set sta in other", svolta: per ogni
 * t, t \in set implica t \in other; con iff, "se e solo se". */
static Sentence *unfold_inclusion(const SetTerm *set, const SetTerm *other, int iff, const Sentence *from) {
    int slot[MAX_ARITY];
    Elem *t[MAX_ARITY];
    if (failure) return unfold_node(S_TRUE, NULL, NULL, from);  /* vedi unfold_sentence() */
    for (int i = 0; i < set->arity; i++) {
        slot[i] = unfold_slot(set->sort[i]);
        t[i] = unfold_variable(slot[i]);
    }
    Sentence *s = unfold_node(iff ? S_IFF : S_IMPLIES, unfold_member(t, set, from), unfold_member(t, other, from), from);
    for (int i = set->arity - 1; i >= 0; i--) {
        s = unfold_node(S_FORALL, s, NULL, from);
        s->slot = slot[i];
    }
    return s;
}

/* 17x. Ritorna le condizioni item[from, to), con to > from, unite a metà
 * dal connettivo kind (\land o \lor, associativi): così n condizioni danno
 * un albero di log n livelli, e non di n (chain_tree()). */
static Sentence *unfold_join(SentenceKind kind, Sentence **item, size_t from, size_t to, const Sentence *origin) {
    if (to - from == 1) return item[from];
    size_t middle = from + (to - from + 1) / 2;
    Sentence *a = unfold_join(kind, item, from, middle, origin), *b = unfold_join(kind, item, middle, to, origin);
    return unfold_node(kind, a, b, origin);
}

/* 17x. Ritorna, svolta, una metà del numero di elementi dell'insieme di s,
 * con count > 0 membri nuovi x_1, ..., x_count, ognuno fatto di una
 * variabile nuova per componente:
 *
 *   distinct = 1, "almeno count":  \exists x_1 ... x_count (tutti stanno
 *                 nell'insieme, e sono a due a due diversi);
 *   distinct = 0, "al più count - 1":  \forall x_1 ... x_count (se tutti
 *                 stanno nell'insieme, due di loro sono uguali).
 *
 * Due membri sono uguali quando lo sono componente per componente. Con
 * count = 1 la seconda è "nessun membro sta nell'insieme". Vedi 17x per il
 * perché di queste due condizioni. Dopo un errore ritorna una condizione
 * qualsiasi: chi svolge la scarta. */
static Sentence *unfold_count(const Sentence *s, int count, int distinct) {
    const SetTerm *set = s->set;
    size_t members = (size_t)count, pairs = members * (members - 1) / 2, written = 0;

    /* I depositi: le variabili e le componenti di ogni membro, le
     * appartenenze e le coppie. Un numero troppo grande si ferma qui, con
     * l'arena piena. */
    int *slot = arena_alloc(members * MAX_ARITY * sizeof *slot);
    Elem **t = arena_alloc(members * MAX_ARITY * sizeof *t);
    Sentence **member = arena_alloc(members * sizeof *member);
    Sentence **pair = arena_alloc((pairs ? pairs : 1) * sizeof *pair);
    if (failure) return unfold_node(S_TRUE, NULL, NULL, s);

    /* I membri, ognuno con la sua copia di "sta nell'insieme". */
    for (size_t i = 0; i < members && !failure && !syntax_error; i++) {
        for (int c = 0; c < set->arity; c++) {
            slot[i * MAX_ARITY + c] = unfold_slot(set->sort[c]);
            t[i * MAX_ARITY + c] = unfold_variable(slot[i * MAX_ARITY + c]);
        }
        member[i] = unfold_member(t + i * MAX_ARITY, set, s);
    }

    /* Le coppie di membri: diversi per "almeno", uguali per "al più". Gli
     * elementi non si modificano mai, e una variabile si riusa com'è. */
    for (size_t i = 0; i < members; i++)
        for (size_t j = i + 1; j < members && !failure && !syntax_error; j++) {
            Sentence *same = NULL;
            for (int c = 0; c < set->arity; c++) same = unfold_and(same, unfold_equal(t[i * MAX_ARITY + c], t[j * MAX_ARITY + c], s), s);
            pair[written++] = distinct ? unfold_node(S_NOT, same, NULL, s) : same;
        }
    if (failure || syntax_error) return unfold_node(S_TRUE, NULL, NULL, s);

    /* La condizione sui membri, poi i quantificatori, dall'ultimo. */
    Sentence *all = unfold_join(S_AND, member, 0, members, s), *body;
    if (distinct) body = pairs ? unfold_node(S_AND, all, unfold_join(S_AND, pair, 0, pairs, s), s) : all;
    else body = pairs ? unfold_node(S_IMPLIES, all, unfold_join(S_OR, pair, 0, pairs, s), s) : unfold_node(S_NOT, all, NULL, s);
    for (size_t i = members; i-- > 0; )
        for (int c = set->arity - 1; c >= 0; c--) {
            body = unfold_node(distinct ? S_EXISTS : S_FORALL, body, NULL, s);
            body->slot = slot[i * MAX_ARITY + c];
        }
    return body;
}

/* Ritorna la condizione s svolta: lo stesso albero, con i nodi di 17p al
 * posto dei quali c'è ciò che abbreviano, e le variabili sostituite come dice
 * unfold_to[]. Dentro una copia (unfold_copying) ogni quantificatore riceve
 * un posto nuovo. */
static Sentence *unfold_sentence(const Sentence *s) {
    Sentence *copy, *x;
    int slot;

    /* Dopo un errore lo svolgimento non prosegue: ciò che ha prodotto non
     * vale più nulla, e a memoria finita ogni passo in più ne chiederebbe
     * altra. \exists! raddoppia la condizione a ogni livello: 22 uno dentro
     * l'altro riempivano l'arena, e lo svolgimento continuava sui nodi di
     * riserva fino a fermare il programma. */
    if (failure) return unfold_node(S_TRUE, NULL, NULL, s);
    switch (s->kind) {
    case S_TRUE:
        return unfold_node(S_TRUE, NULL, NULL, s);
    case S_EQUAL:
        return unfold_equal(unfold_elem(s->left), unfold_elem(s->right), s);
    case S_HOLDS:
        copy = unfold_node(S_HOLDS, NULL, NULL, s);
        copy->left = unfold_elem(s->left);
        return copy;
    case S_NOT: case S_AND: case S_OR: case S_IMPLIES: case S_IFF:
        return unfold_node(s->kind, unfold_sentence(s->a), s->b ? unfold_sentence(s->b) : NULL, s);
    case S_FORALL: case S_EXISTS: {
        Elem *saved = unfold_to[s->slot];
        slot = unfold_copying ? unfold_slot(slot_data[s->slot].sort) : s->slot;
        if (unfold_copying) unfold_to[s->slot] = unfold_variable(slot);
        copy = unfold_node(s->kind, unfold_sentence(s->a), NULL, s);
        copy->slot = slot;
        unfold_to[s->slot] = saved;
        return copy;
    }
    case S_FORALL_PART: case S_EXISTS_PART:
        /* 17u. La parte legata resta la stessa: è un simbolo, e le copie non
         * la confondono con altre (vedi model_part_quantifier(), 28i). */
        copy = unfold_node(s->kind, unfold_sentence(s->a), NULL, s);
        copy->part = s->part;
        return copy;
    case S_EQUIPOTENT:
        /* 17w. Non ha variabili libere: resta com'è, con le sue variabili
         * anche dentro una copia, perché le lega solo il capitolo 28. */
        copy = unfold_node(S_EQUIPOTENT, NULL, NULL, s);
        memcpy(copy->side_slot, s->side_slot, sizeof copy->side_slot);
        memcpy(copy->sides, s->sides, sizeof copy->sides);
        return copy;
    case S_UNIQUE: {
        /* \exists y\ (P \land \forall z\ (P[z / y] \implies z = y)): la
         * seconda copia di P è una copia, con z al posto di y. */
        Elem *saved = unfold_to[s->slot];
        slot = unfold_copying ? unfold_slot(slot_data[s->slot].sort) : s->slot;
        if (unfold_copying) unfold_to[s->slot] = unfold_variable(slot);
        Sentence *first = unfold_sentence(s->a);
        int other = unfold_slot(slot_data[s->slot].sort);
        unfold_to[s->slot] = unfold_variable(other);
        unfold_copying++;
        Sentence *second = unfold_sentence(s->a);
        unfold_copying--;
        unfold_to[s->slot] = saved;
        x = unfold_node(S_FORALL, unfold_node(S_IMPLIES, second, unfold_equal(unfold_variable(other), unfold_variable(slot), s), s), NULL, s);
        x->slot = other;
        copy = unfold_node(S_EXISTS, unfold_node(S_AND, first, x, s), NULL, s);
        copy->slot = slot;
        return copy;
    }
    case S_COUNT: {
        /* 17x. "Almeno least" e "al più most", ognuno se c'è. */
        Sentence *lower = s->least > 0 ? unfold_count(s, s->least, 1) : NULL;
        Sentence *upper = s->most >= 0 ? unfold_count(s, s->most + 1, 0) : NULL;
        if (lower && upper) return unfold_node(S_AND, lower, upper, s);
        return lower ? lower : upper ? upper : unfold_node(S_TRUE, NULL, NULL, s);
    }
    case S_MEMBER: {
        Elem *t[MAX_ARITY];
        for (int i = 0; i < s->items; i++) t[i] = unfold_elem(s->item[i]);
        return unfold_member(t, s->set, s);
    }
    case S_INCLUDED:
        x = unfold_inclusion(s->set, s->other, 0, s);
        if (!s->proper) return x;

        /* Propria: e qualche membro dell'altro insieme non sta nel primo. */
        copy = unfold_inclusion(s->other, s->set, 0, s);
        return unfold_node(S_AND, x, unfold_node(S_NOT, copy, NULL, s), s);
    case S_SAME:
        return unfold_inclusion(s->set, s->other, 1, s);
    }
    return unfold_node(S_TRUE, NULL, NULL, s);
}

/* Ritorna 1 se in s c'è un nodo di 17p: solo allora lo svolgimento cambia
 * qualcosa, e va ricontrollato (28h). */
static int sentence_has_book_notation(const Sentence *s) {
    if (!s) return 0;
    if (s->kind >= S_MEMBER) return 1;
    return sentence_has_book_notation(s->a) || sentence_has_book_notation(s->b);
}

/* Ritorna l'enunciato root svolto (vedi la testa del paragrafo). Le variabili
 * nuove si aggiungono a quelle dell'enunciato; un errore, come troppe
 * variabili o lettere finite, è annotato con syntax(). */
static Sentence *abstract_unfold(const Sentence *root) {
    if (unfold_capacity) memset(unfold_to, 0, unfold_capacity * sizeof *unfold_to);
    unfold_copying = 0;
    return unfold_sentence(root);
}

/* =============================================================================
 * 31. MATRICI: NOTAZIONE E ALBERO
 * ============================================================================
 *
 * Gli enunciati dell'algebra lineare su matrici scritte per esteso, con
 * elementi numerici: "il prodotto di queste due matrici è quest'altra", "il
 * determinante vale -2", "il rango è 2", "l'inversa è questa". Li decide il
 * capitolo 32 di main.c, con un conto esatto sui razionali; qui c'è solo
 * com'è scritto l'enunciato.
 *
 *     matrici     := [ definizione { ',' definizione } \implies ] msum [ relazione msum ]
 *     definizione := Maiuscola '=' msum
 *     relazione   := '=' | \neq | \ne | '<' | '>' | \le | \leq | \ge | \geq
 *     msum        := ['-' | '+'] mterm { ('+' | '-') mterm }
 *     mterm       := mfactor { [\cdot] mfactor }
 *     mfactor     := mprimary { '^' esponente }
 *     esponente   := T | t | \top | cifra
 *                  | '{' (T | t | \top | (\mathrm | \mathsf) '{' T '}' | ['-'] numero) '}'
 *     mprimary    := tabella | '(' msum ')' | \det mfactor | funzione mfactor
 *                  | Maiuscola definita | I ['_' group] | factor del capitolo 9
 *     tabella     := \begin '{' ambiente '}' riga { '\\' riga } ['\\'] \end '{' ambiente '}'
 *     riga        := expr { '&' expr }
 *     funzione    := (\operatorname | \mathrm | \text) '{' (rank | rk | rg | tr | det) '}'
 *
 * L'ambiente è pmatrix, bmatrix, matrix, array (seguito dalle sue colonne,
 * come {ccc}) oppure vmatrix. I primi quattro scrivono la stessa matrice:
 * cambiano solo le parentesi disegnate intorno. vmatrix, le due sbarre, è il
 * determinante della tabella che contiene.
 *
 * Le convenzioni che la grammatica fissa:
 *
 *   - Due fattori accostati si moltiplicano, come nel capitolo 9: è il
 *     prodotto di due matrici, o di un numero per una matrice. \times non è
 *     accettato: tra vettori è il prodotto vettoriale, che qui non c'è, e
 *     non va letto come altro.
 *   - L'argomento di \det, del rango e della traccia è un fattore solo, con
 *     i suoi esponenti, come quello di \sin: `\det A^{-1}` è il determinante
 *     dell'inversa, `\det A B` è (det A) B.
 *   - Una lettera maiuscola è una matrice a cui l'enunciato ha dato un nome,
 *     prima di \implies: "A = ..., B = ... \implies A B = ...", come "date
 *     le matrici A e B" dei libri. Ogni definizione usa solo i nomi che la
 *     precedono, e un nome non si definisce due volte. La sola maiuscola che
 *     vale senza definizione è I, l'identità: I_{3} è quella 3 x 3, e I
 *     senza pedice quella della dimensione che il contesto impone, che
 *     trova il motore (32d). Ogni altra maiuscola è un errore: non c'è una
 *     matrice "qualsiasi" in questo linguaggio.
 *   - Tutto il resto è un numero, letto con le regole del capitolo 9: gli
 *     elementi di una tabella sono expr, e un fattore che non comincia come
 *     una matrice è un factor di quel capitolo, con i suoi esponenti. Che
 *     siano numeri razionali lo controlla il motore: qui una lettera
 *     minuscola si legge, e là si rifiuta.
 *   - Un esponente scritto qui è T (la trasposta) oppure un numero intero;
 *     senza graffe è un solo token, come in TeX: `A^12` è A^1 seguito da 2.
 *   - Due numeri scritti uno dopo l'altro, separati solo da spazi, non si
 *     leggono: `1 2` in una tabella è quasi sempre `1 & 2` scritto male, e
 *     come prodotto varrebbe 2 (parse_matrix_statement()).
 *   - Senza relazione l'enunciato è una richiesta: calcolare l'espressione.
 *
 * CON UNA LETTERA. Un enunciato che dice dove stanno le sue lettere, con un
 * quantificatore o con \{k \in \mathbb{R} \mid ...\}, è dei capitoli 17 e
 * 18, che le matrici non le leggono. Può però contenere, dove quei capitoli
 * leggono un numero, un mfactor di questo capitolo che vale un numero: un
 * determinante o una traccia, anche di una matrice con le lettere negli
 * elementi. Davanti può avere le stesse definizioni:
 *
 *     con lettere := [ definizione { ',' definizione } \implies ] enunciato dei capitoli 17 e 18
 *
 *     A = \begin{pmatrix} 2 & 1 \\ 1 & 2 \end{pmatrix} \implies \{s \in \mathbb{R} \mid \det(A - sI) = 0\}
 *
 * Qui c'è solo come si trovano quei fattori (matrix_starts_here()); che cosa
 * valgono, e come l'enunciato si riscrive con il loro valore, è il
 * paragrafo 32g di main.c.
 *
 * UN CONFRONTO TRA MATRICI CON LE LETTERE. Dove quei capitoli leggono un
 * atomo, un'uguaglianza tra numeri, può stare un confronto tra due matrici
 * i cui elementi hanno le lettere dell'enunciato:
 *
 *     confronto := msum ('=' | \neq | \ne) msum
 *                 | msum \equiv msum \pmod group
 *
 *     \forall a, b, c, d \in \mathbb{Z}\ \exists p, q \in \mathbb{Z}\ \left(
 *         \begin{pmatrix} a & b \\ -b & a \end{pmatrix} \begin{pmatrix} c & d \\ -d & c \end{pmatrix}
 *         = \begin{pmatrix} p & q \\ -q & p \end{pmatrix} \right)
 *
 * È come i libri scrivono "il prodotto di due matrici dell'insieme sta
 * nell'insieme". Con \equiv e un modulo le matrici sono su \mathbb{Z}_{m},
 * scritte con interi che ne rappresentano le classi; il modulo si copia
 * com'è scritto. Il primo membro comincia con una tabella che non è un
 * determinante, o con il nome di una matrice definita
 * (matrix_comparison_starts_here()), e il confronto deve essere un atomo
 * intero: prima del primo membro c'è l'inizio dell'enunciato, una parentesi
 * aperta, lo spazio \ dopo un quantificatore, un connettivo o il \mid di
 * un insieme scritto (saltati gli spazi e \displaystyle); dopo il
 * secondo una parentesi chiusa, un connettivo, la graffa che chiude
 * l'insieme o la fine del testo (matrix_comparison()). Così "2
 * \begin{pmatrix} ... \end{pmatrix} = ..." non si legge a metà, come se il 2
 * stesse fuori dal confronto: si rifiuta, e il multiplo si scrive dopo la
 * matrice o dentro gli elementi. Che cosa vuol dire il confronto (le due
 * matrici hanno gli stessi elementi) e come l'enunciato si riscrive elemento
 * per elemento è il paragrafo 32g-1 di main.c.
 *
 * I SISTEMI LINEARI hanno una grammatica loro, che usa questa: è il
 * paragrafo 31s, in fondo al capitolo.
 *
 * Warning: uses_matrices(), nel capitolo 20 di main.c, manda qui un
 * enunciato quando vi trova uno di questi ambienti. Se ne aggiungi uno a
 * matrix_environments[], lì non serve altro: guarda la stessa tabella.
 */

/* Tipi di nodo di un'espressione tra matrici. Tra parentesi i campi usati.
 *
 * Warning: se aggiungi un tipo, aggiungi il suo caso in matrix_eval() e in
 * matrix_cert_node() (capitolo 32 di main.c), e la sua parola nel capitolo
 * 17 di checker.c. */
typedef enum {
    M_SCALAR,     /* un numero: scalar, la sua espressione */
    M_TABLE,      /* una matrice scritta: rows, cols, entry */
    M_IDENTITY,   /* l'identità: rows, la dimensione; 0 se è scritta senza pedice */
    M_NEG,        /* -a */
    M_ADD,        /* a + b */
    M_SUB,        /* a - b */
    M_MUL,        /* a b */
    M_POWER,      /* a elevata all'intero power, anche negativo o zero */
    M_TRANSPOSE,  /* la trasposta di a */
    M_DET,        /* il determinante di a */
    M_RANK,       /* il rango di a */
    M_TRACE       /* la traccia di a */
} MatrixKind;

/* Un nodo dell'albero di un'espressione tra matrici: una sua
 * sotto-espressione, che vale una matrice oppure un numero. Quale delle due
 * lo stabilisce il motore calcolandola: l'albero registra solo com'è
 * scritta. I nodi stanno nell'arena; i campi che il tipo non usa sono zero.
 *
 * Un nome definito dall'enunciato non ha un nodo suo: dove compare c'è
 * l'albero della sua definizione, lo stesso nodo ogni volta. L'albero è
 * quindi un grafo senza cicli, e chi lo visita può passare più volte dallo
 * stesso nodo. */
typedef struct MatrixNode MatrixNode;
struct MatrixNode {
    MatrixKind kind;
    MatrixNode *a, *b;  /* gli operandi */
    Node *scalar;       /* M_SCALAR: l'espressione del numero (capitolo 8) */
    int rows, cols;     /* M_TABLE: righe e colonne, almeno 1. M_IDENTITY: rows è la
                           dimensione; se vale 0 la mette il motore, quando il
                           contesto la fissa (32d) */
    Node **entry;       /* M_TABLE: le rows * cols espressioni degli elementi, per righe */
    long long power;    /* M_POWER: l'esponente */
};

/* Come sono messi in relazione i due membri di un enunciato sulle matrici;
 * MATRIX_ASKED se il secondo membro non c'è, ed è una richiesta. */
typedef enum { MATRIX_ASKED, MATRIX_EQ, MATRIX_NEQ, MATRIX_LT, MATRIX_LE, MATRIX_GT, MATRIX_GE } MatrixRelation;

/* Un enunciato sulle matrici: i due membri e la loro relazione, con i nomi
 * già sostituiti dalle definizioni. In una richiesta right è NULL. Le
 * definizioni restano anche da sole, nell'ordine in cui sono scritte: il
 * motore controlla che ognuna abbia un valore, anche se nessuno la usa. */
typedef struct {
    MatrixNode *left, *right;
    MatrixRelation relation;
    int definitions;             /* definizioni valide in definition[] */
    MatrixNode *definition[26];  /* gli alberi delle matrici con un nome: al più una per lettera */
    char name[26];               /* la lettera maiuscola di ogni definizione, nello stesso ordine */
} MatrixStatement;

/* Gli ambienti LaTeX che scrivono una tabella di numeri. determinant dice se
 * l'ambiente ne è il determinante (le due sbarre); columns se dopo il nome
 * vuole la descrizione delle colonne, che si salta. */
static const struct { const char *name; int determinant, columns; } matrix_environments[] = {
    {"pmatrix", 0, 0}, {"bmatrix", 0, 0}, {"matrix", 0, 0}, {"array", 0, 1}, {"vmatrix", 1, 0},
};

/* Le matrici a cui l'enunciato in corso ha dato un nome: il posto i è la
 * lettera 'A' + i, e vale NULL finché non è definita. */
static MatrixNode *matrix_named[26];

/* Ritorna un nodo nuovo di tipo kind con operandi a e b, e gli altri campi a
 * zero. Con l'arena piena ritorna un nodo di riserva, come node_new(). */
static MatrixNode *matrix_node(MatrixKind kind, MatrixNode *a, MatrixNode *b) {
    static MatrixNode spare;
    MatrixNode *node = arena_alloc(sizeof *node);
    if (!node) node = &spare;
    memset(node, 0, sizeof *node);
    node->kind = kind;
    node->a = a;
    node->b = b;
    return node;
}

/* Legge una parola tra graffe, {parola}, dal testo che segue il comando
 * corrente, e la copia in word (al più size - 1 lettere). Il lettore di
 * token la darebbe una lettera alla volta: qui serve intera, perché è il
 * nome di un ambiente o di una funzione. Ritorna 1 se c'è, e allora il
 * cursore resta subito dopo la graffa chiusa: chi chiama legge poi il
 * token successivo con next_token(). Altrimenti ritorna 0 e non sposta
 * nulla. */
static int matrix_word(char *word, size_t size) {
    const char *p = cursor;
    size_t length = 0;
    while (isspace((unsigned char)*p)) p++;
    if (*p != '{') return 0;
    for (p++; isalpha((unsigned char)*p); p++)
        if (length + 1 < size) word[length++] = *p;
    word[length] = 0;
    if (*p != '}' || length == 0) return 0;
    cursor = p + 1;
    return 1;
}

static MatrixNode *matrix_sum(void);
static MatrixNode *matrix_factor(void);

/* tabella := \begin '{' ambiente '}' riga { '\\' riga } ['\\'] \end '{' ambiente '}'
 *
 * Il token corrente è \begin. Ritorna il nodo M_TABLE, oppure il suo
 * determinante se l'ambiente è vmatrix. */
static MatrixNode *matrix_table(void) {
    char name[16], closing[16];
    int environment = -1;
    if (matrix_word(name, sizeof name))
        for (size_t i = 0; i < sizeof matrix_environments / sizeof *matrix_environments; i++)
            if (strcmp(name, matrix_environments[i].name) == 0) environment = (int)i;
    if (environment < 0) { syntax("after \\begin an environment that writes a matrix is needed, such as pmatrix"); return matrix_node(M_SCALAR, NULL, NULL); }

    /* Le colonne di array, {ccc} o {rr|r}: dicono solo come allineare. */
    if (matrix_environments[environment].columns) {
        while (isspace((unsigned char)*cursor)) cursor++;
        const char *close = *cursor == '{' ? strchr(cursor, '}') : NULL;
        if (!close) { syntax("after \\begin{array} the columns in braces are needed"); return matrix_node(M_SCALAR, NULL, NULL); }
        cursor = close + 1;
    }
    next_token();

    /* Gli elementi, per righe. Ognuno occupa almeno un carattere del testo
     * che resta: tanti posti bastano di sicuro, senza contare prima. */
    MatrixNode *table = matrix_node(M_TABLE, NULL, NULL);
    table->entry = arena_alloc((strlen(token.start) + 1) * sizeof *table->entry);
    if (!table->entry) { syntax(OUT_OF_MEMORY); return table; }
    for (int count = 0, in_row = 0; !syntax_error;) {
        table->entry[count++] = parse_expr();
        in_row++;
        if (is_char('&')) { next_token(); continue; }

        /* Fine di una riga: tutte devono avere gli stessi elementi. */
        if (table->rows == 0) table->cols = in_row;
        else if (in_row != table->cols) syntax("the rows of a matrix must have the same number of entries");
        table->rows++;
        in_row = 0;
        if (!is_char(ESCAPED + '\\')) break;
        next_token();
        if (is_command("end")) break;  /* un a capo dopo l'ultima riga */
    }

    /* La chiusura, con lo stesso ambiente. */
    if (!is_command("end") || !matrix_word(closing, sizeof closing) || strcmp(closing, name) != 0)
        syntax("a matrix is closed with \\end and the same environment it was opened with");
    else next_token();
    return matrix_environments[environment].determinant ? matrix_node(M_DET, table, NULL) : table;
}

/* Se il token corrente comincia il nome di una funzione delle matrici scritto
 * per esteso, \operatorname{rank} o \mathrm{tr}, lo supera, mette in *kind
 * il tipo del suo nodo e ritorna 1. Altrimenti non tocca nulla e ritorna 0.
 * I nomi del rango sono quelli dei libri italiani e inglesi. */
static int matrix_function(MatrixKind *kind) {
    static const struct { const char *word; MatrixKind kind; } names[] = {
        {"rank", M_RANK}, {"rk", M_RANK}, {"rg", M_RANK}, {"tr", M_TRACE}, {"det", M_DET},
    };
    char word[16];
    if (!is_command("operatorname") && !is_command("mathrm") && !is_command("text")) return 0;
    const char *before = cursor;
    if (!matrix_word(word, sizeof word)) return 0;
    for (size_t i = 0; i < sizeof names / sizeof *names; i++)
        if (strcmp(word, names[i].word) == 0) {
            *kind = names[i].kind;
            next_token();
            return 1;
        }
    cursor = before;
    return 0;
}

/* mprimary: vedi la grammatica in testa al capitolo. */
static MatrixNode *matrix_primary(void) {
    MatrixKind function;
    if (is_command("begin")) return matrix_table();
    if (token.kind == T_OPEN) {
        next_token();
        MatrixNode *inner = matrix_sum();
        if (token.kind == T_CLOSE) next_token(); else syntax("the closing parenthesis is missing");
        return inner;
    }
    if (is_command("det")) {
        next_token();
        return matrix_node(M_DET, matrix_factor(), NULL);
    }
    if (matrix_function(&function)) return matrix_node(function, matrix_factor(), NULL);

    /* Una maiuscola: un nome definito, oppure l'identità. */
    if (token.kind == T_LETTER && isupper(token.ch)) {
        int name = token.ch;
        next_token();
        if (matrix_named[name - 'A']) return matrix_named[name - 'A'];
        if (name != 'I') { syntax("an uppercase letter is a matrix, and must be defined before \\implies: A = ... \\implies ..."); return matrix_node(M_SCALAR, NULL, NULL); }
        MatrixNode *identity = matrix_node(M_IDENTITY, NULL, NULL);
        if (is_char('_')) {
            next_token();
            Node *size = parse_group();
            if (size->kind != N_NUM || size->value < 1 || size->value > INT_MAX) syntax("the subscript of I is its size: a positive integer");
            else identity->rows = (int)size->value;
        }
        return identity;
    }

    /* Un numero, con le regole del capitolo 9. */
    if (starts_factor()) {
        MatrixNode *number = matrix_node(M_SCALAR, NULL, NULL);
        number->scalar = parse_factor();
        return number;
    }
    syntax(token.kind == T_COMMAND ? "LaTeX command not supported in a statement on matrices" : "incomplete expression or unexpected symbol");
    return matrix_node(M_SCALAR, NULL, NULL);
}

/* esponente: il token corrente è '^'. Ritorna base con l'esponente
 * applicato: la trasposta, oppure una potenza intera. */
static MatrixNode *matrix_exponent(MatrixNode *base) {
    const char *shape = "the exponent of a matrix is T, for the transpose, or an integer";
    char word[4];
    next_token();
    int braces = is_char('{');
    if (braces) next_token();

    /* La trasposta: T, t, \top, e tra graffe anche \mathrm{T}. */
    int transpose = (token.kind == T_LETTER && (token.ch == 'T' || token.ch == 't')) || is_command("top");
    if (braces && (is_command("mathrm") || is_command("mathsf")))
        transpose = matrix_word(word, sizeof word) && (strcmp(word, "T") == 0 || strcmp(word, "t") == 0);
    MatrixNode *node = matrix_node(transpose ? M_TRANSPOSE : M_POWER, base, NULL);
    if (transpose) {
        next_token();
    } else {
        /* Un intero. Senza graffe TeX prende una cifra sola (parse_group()). */
        int negative = braces && is_char('-');
        if (negative) next_token();
        if (token.kind != T_NUM) { syntax(shape); return node; }
        node->power = negative ? -token.value : token.value;
        if (!braces && token.digits > 1) {
            node->power = token.start[0] - '0';
            cursor = token.start + 1;
        }
        next_token();
    }
    if (braces) expect_char('}', shape);
    return node;
}

/* mfactor := mprimary { '^' esponente }
 *
 * Un numero letto dal capitolo 9 arriva qui con i suoi esponenti già letti
 * da parse_factor(): un '^' può seguire solo una matrice o una parentesi. */
static MatrixNode *matrix_factor(void) {
    MatrixNode *node = matrix_primary();
    while (is_char('^') && !syntax_error) node = matrix_exponent(node);
    return node;
}

/* Ritorna 1 se il token corrente può iniziare un mfactor: serve a
 * riconoscere il prodotto scritto per accostamento. Sono i modi in cui
 * comincia una matrice, più quelli in cui comincia un fattore del capitolo
 * 9 (starts_factor()), tra i quali ci sono già le lettere e le parentesi. */
static int matrix_starts_factor(void) {
    return is_command("begin") || is_command("det") || is_command("operatorname") || is_command("mathrm") ||
           is_command("text") || starts_factor();
}

/* mterm := mfactor { [\cdot] mfactor } */
static MatrixNode *matrix_term(void) {
    MatrixNode *node = matrix_factor();
    while (!syntax_error) {
        if (is_command("times")) syntax("\\times is not read as a product between matrices: the factors are placed side by side, or \\cdot is written");
        if (is_command("cdot")) next_token();
        else if (!matrix_starts_factor()) break;
        node = matrix_node(M_MUL, node, matrix_factor());
    }
    return node;
}

/* msum := ['-' | '+'] mterm { ('+' | '-') mterm } */
static MatrixNode *matrix_sum(void) {
    MatrixNode *node;
    if (is_char('-')) { next_token(); node = matrix_node(M_NEG, matrix_term(), NULL); }
    else { if (is_char('+')) next_token(); node = matrix_term(); }
    while (!syntax_error) {
        if (is_char('+')) { next_token(); node = matrix_node(M_ADD, node, matrix_term()); }
        else if (is_char('-')) { next_token(); node = matrix_node(M_SUB, node, matrix_term()); }
        else break;
    }
    return node;
}

/* Comincia a leggere text con il lettore di questo capitolo: nessuna matrice
 * ha ancora un nome, e il token corrente è il primo. Se text non si può
 * leggere syntax_error dice perché. */
static void matrix_start(const char *text) {
    memset(matrix_named, 0, sizeof matrix_named);
    syntax_error = NULL;
    cursor = text;
    next_token();

    /* Due numeri separati solo da spazi, "1 2". Per il capitolo 9 sarebbero
     * un prodotto, 2; in una tabella sono quasi sempre due elementi a cui
     * manca &, e stampati da LaTeX si leggono 12. Sono tre letture diverse
     * dello stesso testo: non se ne sceglie una, lo si rifiuta. */
    for (const char *p = text; *p && !syntax_error; p++) {
        const char *next = p + 1;
        if (!isdigit((unsigned char)*p) || !isspace((unsigned char)*next)) continue;
        while (isspace((unsigned char)*next)) next++;
        if (isdigit((unsigned char)*next))
            syntax("two numbers written one after the other: between two entries of a matrix & is needed, and a product is written with \\cdot");
    }
}

/* Legge le definizioni che stanno prima di \implies: Maiuscola =
 * espressione, separate da virgole. Le aggiunge a out, e lascia come token
 * corrente il primo dopo \implies. Il nome vale da dopo la sua definizione,
 * così nessuna può nominare sé stessa o una che la segue. */
static void matrix_definitions(MatrixStatement *out) {
    for (int defining = 1; defining && !syntax_error;) {
        if (token.kind != T_LETTER || !isupper(token.ch)) { syntax("before \\implies matrix definitions are needed: A = ..., B = ..."); break; }
        int name = token.ch;
        next_token();
        if (matrix_named[name - 'A']) syntax("a matrix is defined twice");
        expect_char('=', "= is missing in the definition of a matrix");
        MatrixNode *value = matrix_sum();
        if (syntax_error) break;
        matrix_named[name - 'A'] = value;
        out->name[out->definitions] = (char)name;
        out->definition[out->definitions++] = value;
        if (is_command("implies")) defining = 0;
        else if (!is_char(',')) syntax("after the definition of a matrix a comma or \\implies is needed");
        if (!syntax_error) next_token();
    }
}

/* Ritorna 1 se il token corrente comincia un fattore di questo capitolo che
 * non è un numero del capitolo 9: una tabella, \det, il rango o la traccia.
 * Non sposta nulla. Serve a chi cerca questi fattori dentro un enunciato di
 * un altro linguaggio, per mettere al loro posto il loro valore (32g di
 * main.c): un \begin{cases} non è uno di loro. */
static int matrix_starts_here(void) {
    ParserState here = parser_save();
    const char *here_consumed = consumed;
    MatrixKind kind;
    char name[16];
    int found = is_command("det") || matrix_function(&kind);
    if (!found && is_command("begin") && matrix_word(name, sizeof name))
        for (size_t i = 0; i < sizeof matrix_environments / sizeof *matrix_environments; i++) found |= strcmp(name, matrix_environments[i].name) == 0;
    parser_restore(here);
    consumed = here_consumed;
    return found;
}

/* Un confronto tra due matrici dentro un enunciato con le lettere (vedi "UN
 * CONFRONTO TRA MATRICI CON LE LETTERE" in testa al capitolo): i due membri
 * nell'ordine in cui sono scritti, la relazione (MATRIX_EQ o MATRIX_NEQ) e,
 * per ogni membro, dove comincia e dove finisce nel testo, per citarlo
 * nella dimostrazione. Una congruenza, \equiv ... \pmod{m}, ha relation
 * MATRIX_EQ e in modulus[] l'inizio e la fine del testo del modulo, con la
 * graffa se c'è; un'uguaglianza ha modulus[0] a NULL. I nodi stanno
 * nell'arena; i puntatori al testo puntano dentro l'enunciato letto. */
typedef struct {
    MatrixNode *side[2];
    MatrixRelation relation;
    const char *from[2], *to[2];
    const char *modulus[2];
} MatrixComparison;

/* I comandi che stanno ai bordi di un atomo intero: i connettivi e il \mid
 * di un insieme scritto. Un confronto tra matrici è preceduto da uno di
 * questi (o da una parentesi, o dallo spazio \ di un quantificatore) e
 * seguito da uno di questi tranne \lnot, \neg e \mid. */
static const char *const matrix_atom_borders[] = {"land", "lor", "wedge", "vee", "implies", "iff", "lnot", "neg", "mid"};
#define MATRIX_ATOM_CLOSERS 6  /* i primi sei di matrix_atom_borders[] possono anche seguire un atomo */

/* Ritorna 1 se il token corrente comincia il primo membro di un confronto
 * tra matrici: una tabella che non è un determinante (non vmatrix), o la
 * maiuscola di una matrice definita. Non sposta nulla. */
static int matrix_comparison_starts_here(void) {
    if (token.kind == T_LETTER && isupper(token.ch)) return matrix_named[token.ch - 'A'] != NULL;
    ParserState here = parser_save();
    char name[16];
    int found = 0;
    if (is_command("begin") && matrix_word(name, sizeof name))
        for (size_t i = 0; i < sizeof matrix_environments / sizeof *matrix_environments; i++)
            found |= strcmp(name, matrix_environments[i].name) == 0 && !matrix_environments[i].determinant;
    parser_restore(here);
    return found;
}

/* Ritorna l'inizio (la barra) del comando che nel testo text chiude
 * esattamente prima di end, o NULL se prima di end non c'è un comando
 * fatto di lettere. */
static const char *matrix_command_before(const char *text, const char *end) {
    const char *word = end;
    while (word > text && isalpha((unsigned char)word[-1])) word--;
    return word == end || word == text || word[-1] != '\\' ? NULL : word - 1;
}

/* Ritorna 1 se in name, lungo length, c'è uno dei nomi della lista list,
 * lunga count. */
static int matrix_name_in(const char *name, size_t length, const char *const *list, size_t count) {
    for (size_t i = 0; i < count; i++)
        if (strlen(list[i]) == length && strncmp(name, list[i], length) == 0) return 1;
    return 0;
}

/* Ritorna 1 se il testo che comincia in text e finisce prima di end si
 * chiude, a meno di spazi, con l'inizio di un atomo: niente, una parentesi
 * aperta (anche \left(), lo spazio \ che segue un quantificatore, oppure un
 * comando di matrix_atom_borders[]. Si saltano, come fa next_token(), gli
 * spazi \, \; \: \! e i comandi di sola presentazione: un enunciato che
 * comincia con il confronto arriva qui con \displaystyle davanti. */
static int matrix_atom_opens(const char *text, const char *end) {
    static const char *const presentation[] = {"displaystyle", "textstyle", "quad", "qquad"};
    const char *command;
    for (;;) {
        while (end > text && isspace((unsigned char)end[-1])) end--;
        if (end - text >= 2 && end[-2] == '\\' && strchr(",;:!", end[-1])) { end -= 2; continue; }
        command = matrix_command_before(text, end);
        if (command && matrix_name_in(command + 1, (size_t)(end - command - 1), presentation, sizeof presentation / sizeof *presentation)) {
            end = command;
            continue;
        }
        break;
    }
    if (end == text || end[-1] == '(') return 1;

    /* Lo spazio \ : la barra resta l'ultimo carattere, perché lo spazio che
     * la segue è stato saltato. Due barre, \\, sono invece un a capo. */
    if (end[-1] == '\\') return end - text < 2 || end[-2] != '\\';

    /* Un comando, tra i bordi di un atomo. */
    return command && matrix_name_in(command + 1, (size_t)(end - command - 1), matrix_atom_borders, sizeof matrix_atom_borders / sizeof *matrix_atom_borders);
}

/* confronto := msum ('=' | \neq | \ne) msum | msum \equiv msum \pmod group
 *
 * Il token corrente comincia il primo membro (matrix_comparison_starts_here()),
 * dentro l'enunciato che comincia in text. Legge il confronto e lo mette in
 * *out, lasciando come token corrente il primo dopo il secondo membro.
 * Ritorna 1 se riesce; altrimenti ritorna 0 e syntax_error dice perché:
 * anche quando il confronto non è un atomo intero (vedi la testa del
 * capitolo). */
static int matrix_comparison(const char *text, MatrixComparison *out) {
    const char *border = "a comparison between matrices with letters is a whole atom: it begins at the start of the statement, after a parenthesis, a "
                         "connective, \\mid or the space after a quantifier, and ends before a closing parenthesis or a connective; a multiple is written after the matrix, or inside its entries";
    memset(out, 0, sizeof *out);
    if (!matrix_atom_opens(text, token.start)) { syntax(border); return 0; }

    /* Il primo membro, la relazione, il secondo. */
    out->from[0] = token.start;
    out->side[0] = matrix_sum();
    out->to[0] = consumed;
    if (syntax_error) return 0;
    int order = is_char('<') || is_char('>') || is_command("le") || is_command("leq") || is_command("ge") || is_command("geq");
    int congruence = is_command("equiv");
    if (is_char('=') || congruence) out->relation = MATRIX_EQ;
    else if (is_command("neq") || is_command("ne")) out->relation = MATRIX_NEQ;
    else { syntax(order ? "two matrices are compared only with =, \\neq and \\equiv" : border); return 0; }
    next_token();
    out->from[1] = token.start;
    out->side[1] = matrix_sum();
    out->to[1] = consumed;
    if (syntax_error) return 0;

    /* Il modulo di una congruenza, che si copia com'è scritto. */
    if (congruence) {
        if (!is_command("pmod")) { syntax("after a \\equiv b the modulus is needed, written \\pmod{m}"); return 0; }
        next_token();
        out->modulus[0] = token.start;
        parse_group();
        out->modulus[1] = consumed;
        if (syntax_error) return 0;
    }

    /* Che cosa segue: la fine dell'atomo. */
    int closes = token.kind == T_END || token.kind == T_CLOSE || is_char(ESCAPED + '}');
    for (int i = 0; i < MATRIX_ATOM_CLOSERS && token.kind == T_COMMAND; i++) closes |= is_command(matrix_atom_borders[i]);
    if (!closes) syntax(border);
    return syntax_error == NULL;
}

/* Analizza text come enunciato sulle matrici (vedi la grammatica in testa
 * al capitolo) e lo mette in *out. Ritorna 1 se riesce; altrimenti ritorna
 * 0 e syntax_error dice perché. */
static int parse_matrix_statement(const char *text, MatrixStatement *out) {
    memset(out, 0, sizeof *out);
    matrix_start(text);
    if (strstr(text, "\\implies")) matrix_definitions(out);

    /* Il primo membro, la relazione, il secondo; oppure una richiesta. */
    out->left = matrix_sum();
    if (token.kind != T_END) {
        if (is_char('=')) out->relation = MATRIX_EQ;
        else if (is_command("neq") || is_command("ne")) out->relation = MATRIX_NEQ;
        else if (is_char('<')) out->relation = MATRIX_LT;
        else if (is_char('>')) out->relation = MATRIX_GT;
        else if (is_command("le") || is_command("leq")) out->relation = MATRIX_LE;
        else if (is_command("ge") || is_command("geq")) out->relation = MATRIX_GE;
        else syntax("the relation between the two sides is missing");
        next_token();
        out->right = matrix_sum();
    }
    if (token.kind != T_END) syntax("unexpected text after the statement");
    return syntax_error == NULL;
}

/* 31s. SISTEMI LINEARI: L'INSIEME DELLE SOLUZIONI
 *
 * A che cosa serve. "Risolvere il sistema", "il sistema è impossibile", "le
 * soluzioni sono queste", "questa terna è una soluzione": sono enunciati
 * sull'insieme delle soluzioni di un sistema di equazioni lineari, e
 * l'insieme si scrive come nei libri, con le incognite dichiarate:
 *
 *     \{(x, y, z) \in \mathbb{R}^{3} \mid x + y + z = 1 \land 3x + 3y - 2z = 2\}
 *     \{(x, y) \in \mathbb{R}^{2} \mid \begin{cases} 2x + 3y = 5 \\ 2x - 4y = 5 \end{cases}\}
 *     \{x \in \mathbb{R}^{3} \mid A x = B\}
 *
 * Li decide il capitolo 33 di main.c; qui c'è solo com'è scritto l'enunciato.
 *
 *     sistema    := [ definizione { ',' definizione } \implies ] fatto
 *     fatto      := soluzioni [ ('=' | \neq | \ne) scritto ]
 *                 | vettore (\in | \notin) soluzioni
 *     soluzioni  := \{ incognite \in \mathbb{R} '^' group (\mid | ':') condizione \}
 *     incognite  := '(' lettera { ',' lettera } ')' | lettera
 *     lettera    := minuscola [ '_' group ]
 *     condizione := equazione { (\land | \wedge | ',') equazione }
 *                 | \begin '{' cases '}' equazione { '\\' equazione } ['\\'] \end '{' cases '}'
 *                 | msum '=' msum
 *     equazione  := expr ['&'] '=' ['&'] expr
 *     scritto    := \emptyset | \varnothing
 *                 | \{ vettore [ (\mid | ':') lettera { ',' lettera } \in \mathbb{R} ] \}
 *     vettore    := ['-'] addendo { ('+' | '-') addendo }
 *     addendo    := { factor [\cdot] } tupla
 *     tupla      := '(' expr ',' expr { ',' expr } ')'
 *
 * Le convenzioni che la grammatica fissa:
 *
 *   - Le incognite sono quelle dichiarate, nell'ordine in cui sono dichiarate:
 *     è l'ordine delle componenti di una soluzione. Un sistema scritto senza
 *     dire quali sono le incognite non si legge: in x + ky = 1 nulla dice se
 *     k è un'incognita o un numero dato.
 *   - L'esponente di \mathbb{R} è il numero delle incognite. Con una sola
 *     lettera senza parentesi l'incognita è un vettore di \mathbb{R}^{n}, una
 *     colonna, e la condizione è un'uguaglianza tra espressioni del capitolo
 *     31 in cui quella lettera sta al posto di una matrice n x 1: A x = B.
 *   - Un'incognita è una minuscola, anche con un pedice numerico: x_{1}.
 *   - Un insieme scritto è l'insieme dei vettori che la sua espressione dà al
 *     variare dei parametri dichiarati dopo \mid, ognuno in tutto \mathbb{R}:
 *     \{(1, 0, 3) + t (-2, 1, 0) \mid t \in \mathbb{R}\}, o anche, come in
 *     molti libri, \{(1 - 2t, t, 3) \mid t \in \mathbb{R}\}. Senza parametri è
 *     un punto solo, \{(1, 2)\}.
 *   - Una tupla ha almeno due componenti: (5) è un numero tra parentesi. Un
 *     sistema in una sola incognita è un'equazione, e la risolve il capitolo
 *     18, con \{x \in \mathbb{R} \mid ...\}.
 *   - Che le equazioni siano lineari nelle incognite, e l'insieme scritto nei
 *     suoi parametri, lo controlla il motore: qui si legge anche x y = 1.
 *
 * CON UN PARAMETRO. Un enunciato che mette una lettera in tutto \mathbb{R},
 * con un quantificatore o con \{k \in \mathbb{R} \mid ...\}, è dei capitoli
 * 17 e 18. Può però contenere, dove quei capitoli leggono un confronto, un
 * fatto di questo paragrafo con quella lettera nei coefficienti: un insieme
 * di soluzioni confrontato con un insieme scritto, oppure un rango (capitolo
 * 31) confrontato con un numero. E \forall k \in \mathbb{R}\ seguito solo
 * da un insieme di soluzioni, o da un rango, ne chiede la discussione:
 *
 *     \forall k \in \mathbb{R}\ \{(x, y) \in \mathbb{R}^{2} \mid kx + y = 1 \land x + ky = 1\}
 *     \{k \in \mathbb{R} \mid \{(x, y) \in \mathbb{R}^{2} \mid kx + y = 1 \land x + ky = 1\} = \emptyset\}
 *     \forall k \in \mathbb{R}\ (\operatorname{rank} \begin{pmatrix} k & 1 \\ 1 & k \end{pmatrix} = 2 \iff k \neq 1 \land k \neq -1)
 *
 * Qui c'è solo come si leggono quei fatti (linear_fact(), e linear_unknowns()
 * per riconoscerne l'inizio); come diventano una condizione sulla lettera è
 * il paragrafo 33h di main.c.
 *
 * Warning: uses_linear_systems(), nel capitolo 33 di main.c, manda qui un
 * enunciato quando vi trova \{, le incognite, \in e \mathbb{R} con un
 * esponente: è linear_unknowns() fino all'esponente. Se cambi come comincia
 * un insieme di soluzioni, guarda che la riconosca ancora. */

#define MAX_UNKNOWNS 12          /* incognite di un sistema; parametri e addendi di un insieme scritto */
#define MAX_SYSTEM_EQUATIONS 16  /* equazioni di un sistema */

/* Una lettera di un sistema: un'incognita, o un parametro di un insieme
 * scritto. È una minuscola, con il suo pedice numerico se ne ha uno: index
 * vale -1 per x, 1 per x_{1}. */
typedef struct {
    int name;
    long long index;
} LinearLetter;

/* Un addendo di un vettore scritto: una tupla, moltiplicata per un numero se
 * factor non è NULL, e sottratta invece che sommata se negative vale 1. */
typedef struct {
    Node *factor;
    int negative;
    Node **entry;  /* le componenti della tupla: quante dice VectorSum.size; nell'arena */
} VectorTerm;

/* Un vettore di \mathbb{R}^{size} scritto come somma di tuple: un punto, o
 * l'elemento generico di un insieme scritto, e allora nelle sue espressioni
 * compaiono i parametri dell'insieme. */
typedef struct {
    int size;   /* le componenti di ogni tupla, almeno 2 */
    int terms;  /* addendi validi in term[] */
    VectorTerm term[MAX_UNKNOWNS + 1];
} VectorSum;

/* Come un enunciato parla dell'insieme delle soluzioni di un sistema;
 * LINEAR_ASKED se non dice nulla: è una richiesta. */
typedef enum { LINEAR_ASKED, LINEAR_EQ, LINEAR_NEQ, LINEAR_IN, LINEAR_NOTIN } LinearRelation;

/* Un enunciato sull'insieme delle soluzioni di un sistema lineare: il
 * sistema, e che cosa se ne dice.
 *
 * Il sistema ha due scritture. Con vector a 0 le incognite sono lettere, e
 * le equazioni sono coppie di espressioni del capitolo 9. Con vector a 1
 * l'incognita è una sola, unknown[0], ed è un vettore: l'unica equazione è
 * tra due espressioni del capitolo 31, matrix_left e matrix_right. In tutti
 * e due i casi dimension è l'esponente di \mathbb{R}: il numero delle
 * incognite, o delle componenti del vettore. */
typedef struct {
    int dimension;
    int vector;
    int unknowns;                         /* lettere valide in unknown[]: dimension, oppure 1 */
    LinearLetter unknown[MAX_UNKNOWNS];
    int equations;                        /* con vector a 0: le equazioni valide in left[] e right[] */
    Node *left[MAX_SYSTEM_EQUATIONS], *right[MAX_SYSTEM_EQUATIONS];
    MatrixNode *matrix_left, *matrix_right;
    LinearRelation relation;
    int empty;                            /* LINEAR_EQ, LINEAR_NEQ: 1 se l'insieme scritto è \emptyset */
    VectorSum stated;                     /* LINEAR_EQ, LINEAR_NEQ senza empty: l'elemento generico dell'insieme
                                             scritto; LINEAR_IN, LINEAR_NOTIN: il vettore di cui si parla */
    int parameters;                       /* i parametri dell'insieme scritto, validi in parameter[] */
    LinearLetter parameter[MAX_UNKNOWNS];
    const char *set_start, *set_end;      /* dov'è scritto l'insieme delle soluzioni: [set_start, set_end) */
} LinearStatement;

/* lettera := minuscola [ '_' group ]. La mette in *out; annota un errore se
 * il token corrente non è una minuscola o il pedice non è un numero. */
static void linear_letter(LinearLetter *out) {
    out->name = 0;
    out->index = -1;
    if (token.kind != T_LETTER || !islower(token.ch)) { syntax("an unknown, or a parameter, is a lowercase letter, possibly with a numeric subscript"); return; }
    out->name = token.ch;
    next_token();
    if (!is_char('_')) return;
    next_token();
    Node *index = parse_group();
    if (index->kind != N_NUM) syntax("the subscript of an unknown is a number");
    else out->index = index->value;
}

/* Ritorna 1 se a e b sono la stessa lettera, con lo stesso pedice. */
static int linear_same(LinearLetter a, LinearLetter b) { return a.name == b.name && a.index == b.index; }

/* Legge \mathbb{R}, dal token corrente; annota un errore se non c'è. */
static void linear_reals(void) {
    int reals = is_command("mathbb");
    next_token();
    reals = reals && is_char('{');
    next_token();
    reals = reals && token.kind == T_LETTER && token.ch == 'R';
    next_token();
    if (reals && is_char('}')) next_token();
    else syntax("the unknowns of a system lie in \\mathbb{R}^{n}, and the parameters of a written set in \\mathbb{R}");
}

/* Legge l'inizio di un insieme di soluzioni, dal token \{ fino all'esponente
 * di \mathbb{R} compreso: \{ incognite \in \mathbb{R}^{n}. Mette in st le
 * incognite, la dimensione e la forma del sistema. */
static void linear_unknowns(LinearStatement *st) {
    expect_char(ESCAPED + '{', "a set of solutions begins with \\{");
    st->vector = token.kind != T_OPEN;
    if (st->vector) {
        linear_letter(&st->unknown[st->unknowns++]);
    } else {
        do {
            next_token();
            if (st->unknowns == MAX_UNKNOWNS) { syntax("too many unknowns in a system"); return; }
            linear_letter(&st->unknown[st->unknowns]);
            for (int i = 0; i < st->unknowns && !syntax_error; i++)
                if (linear_same(st->unknown[i], st->unknown[st->unknowns])) syntax("an unknown is declared twice");
            st->unknowns++;
        } while (is_char(',') && !syntax_error);
        if (token.kind == T_CLOSE) next_token(); else syntax("the closing parenthesis after the unknowns is missing");
    }
    if (is_command("in")) next_token(); else syntax("after the unknowns of a system \\in \\mathbb{R}^{n} is needed");
    linear_reals();
    expect_char('^', "the unknowns of a system lie in \\mathbb{R}^{n}: the exponent is missing");
    Node *dimension = syntax_error ? node_num(0) : parse_group();
    if (syntax_error) return;
    if (dimension->kind != N_NUM || dimension->value > MAX_UNKNOWNS) { syntax("the exponent of \\mathbb{R} is the number of unknowns: an integer, not too large"); return; }
    st->dimension = (int)dimension->value;
    if (!st->vector && st->unknowns != st->dimension) syntax("the declared unknowns are not as many as the exponent of \\mathbb{R} says");
    if (st->dimension < 2) syntax("a system in a single unknown is an equation: write \\{x \\in \\mathbb{R} \\mid ...\\}");
}

/* equazione := expr ['&'] '=' ['&'] expr. La aggiunge a st. Il segno & è
 * quello con cui un ambiente allinea le equazioni: non dice nulla. */
static void linear_equation(LinearStatement *st) {
    if (st->equations == MAX_SYSTEM_EQUATIONS) { syntax("too many equations in a system"); return; }
    st->left[st->equations] = parse_expr();
    if (is_char('&')) next_token();
    expect_char('=', "in a system every condition is an equation: = is missing");
    if (is_char('&')) next_token();
    st->right[st->equations++] = parse_expr();
}

/* soluzioni: vedi la grammatica in testa al paragrafo. Il token corrente è
 * \{; alla fine è quello dopo \}. */
static void linear_solutions(LinearStatement *st) {
    char name[16];
    st->set_start = token.start;
    linear_unknowns(st);
    if (is_command("mid") || is_char(':')) next_token(); else syntax("in \\{(x, y) \\in \\mathbb{R}^{2} \\mid ...\\} \\mid is missing");
    if (syntax_error) return;

    /* La condizione, nelle sue tre scritture. */
    if (st->vector) {
        st->matrix_left = matrix_sum();
        expect_char('=', "with a vector as unknown the condition is an equality between matrices: A x = B");
        st->matrix_right = matrix_sum();
    } else if (is_command("begin")) {
        if (!matrix_word(name, sizeof name) || strcmp(name, "cases") != 0) { syntax("the equations of a system are written in \\begin{cases}, or joined by \\land"); return; }
        next_token();
        while (!syntax_error) {
            linear_equation(st);
            if (!is_char(ESCAPED + '\\')) break;
            next_token();
            if (is_command("end")) break;  /* un a capo dopo l'ultima equazione */
        }
        if (!is_command("end") || !matrix_word(name, sizeof name) || strcmp(name, "cases") != 0) syntax("a system opened with \\begin{cases} is closed with \\end{cases}");
        else next_token();
    } else {
        linear_equation(st);
        while (!syntax_error && (is_command("land") || is_command("wedge") || is_char(','))) {
            next_token();
            linear_equation(st);
        }
    }
    st->set_end = token.start + 2;
    expect_char(ESCAPED + '}', "a set of solutions must be closed with \\}");
}

/* Ritorna 1 se il token corrente, una parentesi aperta, comincia una tupla:
 * dopo la prima espressione c'è una virgola. Non sposta nulla. */
static int linear_tuple_here(void) {
    ParserState here = parser_save();
    const char *here_consumed = consumed;
    next_token();
    parse_expr();
    int comma = !syntax_error && is_char(',');
    parser_restore(here);
    consumed = here_consumed;
    return comma;
}

/* vettore: vedi la grammatica in testa al paragrafo. Lo mette in *out. */
static void linear_vector(VectorSum *out) {
    int negative = is_char('-');
    if (negative || is_char('+')) next_token();
    out->size = out->terms = 0;
    while (!syntax_error) {
        if (out->terms == MAX_UNKNOWNS + 1) { syntax("too many summands in a written vector"); return; }
        VectorTerm *term = &out->term[out->terms++];
        term->factor = NULL;
        term->negative = negative;

        /* I numeri che moltiplicano la tupla, poi la tupla. */
        while (!syntax_error && !(token.kind == T_OPEN && linear_tuple_here())) {
            if (!starts_factor()) { syntax("a vector is written in parentheses, with the components separated by commas: (1, 2, 3)"); return; }
            Node *factor = parse_factor();
            term->factor = term->factor ? node_new(N_MUL, term->factor, factor) : factor;
            if (is_command("cdot")) next_token();
        }
        if (syntax_error) return;
        term->entry = arena_alloc(MAX_UNKNOWNS * sizeof *term->entry);
        if (!term->entry) { syntax(OUT_OF_MEMORY); return; }
        int entries = 0;
        do {
            next_token();
            if (entries == MAX_UNKNOWNS) { syntax("too many components in a vector"); return; }
            term->entry[entries++] = parse_expr();
        } while (is_char(',') && !syntax_error);
        if (token.kind == T_CLOSE) next_token(); else syntax("the closing parenthesis of a vector is missing");
        if (out->terms == 1) out->size = entries;
        else if (entries != out->size) syntax("the vectors of a sum must have the same number of components");

        /* Un altro addendo? */
        negative = is_char('-');
        if (!negative && !is_char('+')) break;
        next_token();
    }
}

/* scritto: vedi la grammatica in testa al paragrafo. Mette in st l'insieme
 * scritto: vuoto, oppure il suo elemento generico e i suoi parametri. */
static void linear_written(LinearStatement *st) {
    if (is_command("emptyset") || is_command("varnothing")) {
        st->empty = 1;
        next_token();
        return;
    }
    expect_char(ESCAPED + '{', "the solutions are written as a set: \\emptyset, \\{(1, 2)\\} or \\{(1, 0) + t (2, 1) \\mid t \\in \\mathbb{R}\\}");
    linear_vector(&st->stated);
    if (is_command("mid") || is_char(':')) {
        do {
            next_token();
            if (st->parameters == MAX_UNKNOWNS) { syntax("too many parameters in a written set"); return; }
            linear_letter(&st->parameter[st->parameters]);
            for (int i = 0; i < st->parameters && !syntax_error; i++)
                if (linear_same(st->parameter[i], st->parameter[st->parameters])) syntax("a parameter is declared twice");
            st->parameters++;
        } while (is_char(',') && !syntax_error);
        if (is_command("in")) next_token(); else syntax("after the parameters of a written set \\in \\mathbb{R} is needed");
        linear_reals();
    }
    expect_char(ESCAPED + '}', "a written set must be closed with \\}");
}

/* fatto: vedi la grammatica in testa al paragrafo. Lo legge dal token
 * corrente in *st, e lascia come token corrente il primo dopo di lui. */
static void linear_fact(LinearStatement *st) {
    memset(st, 0, sizeof *st);
    if (!is_char(ESCAPED + '{')) {
        /* Un vettore, e la sua appartenenza. */
        linear_vector(&st->stated);
        if (is_command("in")) st->relation = LINEAR_IN;
        else if (is_command("notin")) st->relation = LINEAR_NOTIN;
        else syntax("a statement on a system is a set of solutions, \\{(x, y) \\in \\mathbb{R}^{2} \\mid ...\\}, or a vector and its membership in that set");
        next_token();
        if (!syntax_error) linear_solutions(st);
        return;
    }
    linear_solutions(st);
    if (syntax_error) return;
    if (is_char('=')) st->relation = LINEAR_EQ;
    else if (is_command("neq") || is_command("ne")) st->relation = LINEAR_NEQ;
    else return;
    next_token();
    linear_written(st);
}

/* Analizza text come enunciato su un sistema lineare (vedi la grammatica in
 * testa al paragrafo) e lo mette in *st; le definizioni che lo precedono
 * danno un nome a delle matrici, come nel resto del capitolo, e i loro alberi
 * vanno in *names. Ritorna 1 se riesce; altrimenti ritorna 0 e syntax_error
 * dice perché. */
static int parse_linear_statement(const char *text, LinearStatement *st, MatrixStatement *names) {
    memset(names, 0, sizeof *names);
    memset(st, 0, sizeof *st);
    matrix_start(text);
    if (token.kind == T_LETTER && isupper(token.ch)) matrix_definitions(names);
    if (!syntax_error) linear_fact(st);
    if (token.kind != T_END) syntax("unexpected text after the statement");
    return syntax_error == NULL;
}

/* =============================================================================
 * 21. LETTURA DEGLI ENUNCIATI DA UN FILE .tex
 * ============================================================================
 *
 * Il formato è quello dei dati in tests/all.tex: un documento LaTeX in cui ogni
 * \item di un elenco è un enunciato. Il programma legge solo la notazione
 * formale di INSTRUCTION.md: un \item contiene una formula in evidenza,
 * preceduta eventualmente da spazi e commenti LaTeX, in una di queste due
 * forme:
 *
 *     \item $\displaystyle FORMULA$
 *     \item \[ FORMULA \]
 *
 * e nient'altro, tranne spazi, commenti e un punto finale (21a). Ogni
 * condizione sta dentro la formula: il dominio di una lettera è l'insieme
 * del suo quantificatore, un'ipotesi è la premessa di un \implies, il caso
 * base di un'induzione è l'insieme, o una premessa n \ge b.
 *
 * Perché niente prosa. Il lettore accettava, dopo la formula, del testo che
 * poteva solo restringere l'enunciato ("per ogni intero $n \ge 2$", "con $a
 * > 0$"), e una prosa fissa che definiva una successione ("Sia ... Allora
 * ..."). Giudicare se un testo restringe o allarga i casi è un giudizio su
 * una lingua, e più di una volta il lettore ha sbagliato verso il lato
 * pericoloso: "\exists x\ x < 0" seguito da "con $x > 0$" risultava
 * dimostrato. In una formula le condizioni hanno la loro grammatica, e
 * non c'è nulla da indovinare: chi trascrive un esercizio scritto a parole
 * lo formalizza (vedi AGENTS.md).
 *
 * Negli studi di funzione la formula può essere preceduta da un'etichetta
 * di sezione, per esempio \item[Positivity] prima di un insieme di
 * soluzioni: è la struttura del documento, non matematica.
 *
 * Un enunciato può anche cominciare con una formula in linea con il segno
 * di derivata, \frac{d^n}{dx^n} o \dfrac{d^n}{dx^n}, anche dopo
 * \textstyle: quel segno in testa a un \item non può essere altro che
 * l'inizio di un enunciato.
 *
 * Fuori dalla formula, % apre una nota fino all'a capo, e non introduce
 * \item o chiusure dell'elenco. Le barre protette non aprono comandi e \%
 * non apre una nota. Dentro la formula, una nota non nasconde il suo
 * delimitatore vero, ma resta fuori dalla grammatica delle espressioni: se
 * il lettore non la capisce, rifiuta l'enunciato intero.
 *
 * Una sola forma il lettore la riscrive prima di darla al motore: la
 * ricorrenza (21b), i valori iniziali e la regola di una successione che
 * implicano una tesi sui suoi termini. Il capitolo 26 la legge nella sua
 * scrittura interna, con le ipotesi separate da virgole.
 */

/* Legge tutto il file path in un blocco terminato da '\0', da liberare con
 * free(). Ritorna NULL se il file non si può leggere. */
static char *read_file(const char *path) {
    FILE *file = fopen(path, "rb");
    if (!file) return NULL;
    size_t size = 0, capacity = 1 << 16;
    char *text = malloc(capacity);
    while (text) {
        size += fread(text + size, 1, capacity - size - 1, file);
        if (size < capacity - 1) break;
        capacity *= 2;
        char *larger = realloc(text, capacity);
        if (!larger) free(text);
        text = larger;
    }
    fclose(file);
    if (text) text[size] = 0;
    return text;
}

/* Cerca il delimitatore non vuoto literal in [from, to), saltando i commenti
 * LaTeX e i caratteri preceduti da una barra. Un comando che finisce con una
 * lettera deve finire davvero: \itemize non è \item. Ritorna NULL se non
 * trova nulla; non modifica il testo né legge oltre to. */
static const char *tex_find(const char *from, const char *to, const char *literal) {
    size_t length = strlen(literal);
    for (const char *p = from; p < to; ) {
        if (*p == '%') {
            while (p < to && *p != '\n' && *p != '\r') p++;
            continue;
        }
        if ((size_t)(to - p) >= length && memcmp(p, literal, length) == 0 &&
            (!isalpha((unsigned char)literal[length - 1]) || p + length == to || !isalpha((unsigned char)p[length]))) return p;
        p += *p == '\\' && p + 1 < to ? 2 : 1;
    }
    return NULL;
}

/* Ritorna 1 se la formula [from, to) è esattamente "lettera \ge numero", con
 * spazi e graffe facoltativi e nient'altro, e allora mette la lettera in
 * *letter e il numero (anche negativo) in *number. */
static int is_lower_bound(const char *from, const char *to, int *letter, long long *number) {
    const char *q = from;
    char *after;
    while (q < to && isspace((unsigned char)*q)) q++;
    if (q == to || !isalpha((unsigned char)*q)) return 0;
    *letter = *q++;
    while (isspace((unsigned char)*q)) q++;
    if (strncmp(q, "\\ge", 3) != 0) return 0;
    q += q[3] == 'q' ? 4 : 3;
    while (isspace((unsigned char)*q) || *q == '{') q++;
    *number = strtoll(q, &after, 10);
    if (after == q) return 0;
    q = after;
    while (isspace((unsigned char)*q) || *q == '}') q++;
    return q == to;
}

/* Al più quante lettere reali accompagnano la n di un'induzione (25f di
 * main.c). */
#define MAX_REAL_PARAMETERS 3

/* Una lettera reale di un'induzione sulle disuguaglianze (25f di main.c):
 * legata da \forall su \mathbb{R} o \mathbb{Q} accanto alla n, con i
 * limiti che le ipotesi le danno, come x \ge -1. Senza il limite inferiore
 * la lettera scende senza fine, senza il superiore sale senza fine. Su
 * \mathbb{Q} è come su \mathbb{R}: una dimostrazione per ogni reale vale
 * per ogni razionale, e i valori di prova sono razionali, così un
 * controesempio vale per entrambi. La riempie il motore, quando riscrive
 * un'induzione con il quantificatore (18n-2). */
typedef struct {
    int letter;                   /* la lettera */
    int lower, upper;             /* 1 se c'è il limite inferiore, il superiore */
    Frac low, high;               /* i limiti, dove ci sono */
    int low_strict, high_strict;  /* 1 se il limite è escluso: x > a, x < b */
} RealParameter;

/* Un enunciato letto da un \item: la formula e ciò che il motore deve sapere
 * su di essa oltre al testo. Il lettore riempie formula, variable, has_base
 * e base, e per una ricorrenza (21b) anche conditional, restricted_angle e
 * quarter_turn; le altre informazioni le aggiunge il motore, quando riscrive
 * un'induzione con il quantificatore (18n-2 di main.c). formula è presa in
 * prestito dal deposito del lettore, fino alla successiva read_item; chi la
 * conserva deve copiarla. */
typedef struct {
    const char *formula;        /* formula LaTeX terminata da '\0', presa in prestito */
    int variable;               /* variabile di induzione */
    int has_base;               /* 1 se l'enunciato dice il caso base */
    long long base;             /* il caso base, se has_base */
    int conditional;            /* 1 se delle ipotesi restringono le lettere, e il
                                   programma non controlla che un controesempio
                                   le rispetti */
    int restricted_angle;       /* la lettera dell'angolo di una ricorrenza
                                   angolare, ristretta a un settore, oppure 0 */
    int quarter_turn;           /* il settore: 1 per (0, pi/2), 0 per [0, pi] */
    int positive_parameter;     /* la lettera p di un'ipotesi p > 0, oppure 0 */
    int imaginary_unit;         /* 1 se la lettera i è l'unità immaginaria */
    int acute_angle;            /* la lettera x dell'unica ipotesi 0 < x < pi/2, oppure 0 */
    int real_parameters;        /* quante lettere reali in real_parameter[] (25f di main.c) */
    RealParameter real_parameter[MAX_REAL_PARAMETERS];
    int bounds_complete;        /* 1 se ogni ipotesi è un limite di una lettera di
                                   real_parameter[], letto lì: allora un
                                   controesempio di 25f rispetta le ipotesi */
} Item;

/* Il bit di una lettera latina in un insieme di lettere: le minuscole nei
 * bit da 0 a 25, le maiuscole in quelli da 26 a 51. Ogni altro carattere non
 * ha bit, e vale 0. */
static unsigned long long letter_bit(int c) {
    if (c >= 'a' && c <= 'z') return 1ULL << (c - 'a');
    if (c >= 'A' && c <= 'Z') return 1ULL << (26 + c - 'A');
    return 0;
}

/* Le lettere della formula [from, to), come insieme di bit (letter_bit()):
 * quelle fuori dai nomi dei comandi, quindi la x di "\cos x" ma non le
 * lettere di \cos. Quelle tra le graffe di un comando contano: la R di
 * \mathbb{R} è una lettera in più, che chi chiama può solo usare per essere
 * più prudente. */
static unsigned long long formula_letters(const char *from, const char *to) {
    unsigned long long letters = 0;
    for (const char *p = from; p < to; p++) {
        if (*p == '\\') {
            while (p + 1 < to && isalpha((unsigned char)p[1])) p++;
            continue;
        }
        letters |= letter_bit((unsigned char)*p);
    }
    return letters;
}

/* Copia riusabile dell'item corrente, indipendente dall'arena che prove()
 * azzera. Cresce con il testo: un limite delle formule numeriche interne
 * non deve diventare un tetto alle dichiarazioni degli insiemi. */
static char *item_formula;
static size_t item_formula_capacity;

/* Cerca il prossimo \item a partire da *position. Se lo trova mette in *item
 * e *end l'inizio e la fine del suo testo, porta *position alla fine e ritorna
 * 1; altrimenti ritorna 0. Il testo finisce al \item successivo o alla
 * chiusura dell'elenco. */
static int next_item(const char **position, const char **item, const char **end) {
    const char *limit = *position + strlen(*position);
    const char *p = tex_find(*position, limit, "\\item");
    if (!p) return 0;
    p += 5;
    const char *stop = tex_find(p, limit, "\\item");
    const char *list_end = tex_find(p, limit, "\\end{enumerate}");
    if (!stop || (list_end && list_end < stop)) stop = list_end;
    if (!stop) stop = limit;
    *item = p;
    *end = *position = stop;
    return 1;
}

/* Le etichette degli esercizi e la sezione cui appartengono. Le tre
 * domande sul segno condividono la quarta sezione; l'ordine in tabella
 * determina l'ordine dei passaggi anche se l'input li presenta mescolati.
 * La nona sezione è costruita dal motore a partire dalla funzione studiata. */
static const struct {
    const char *label; /* etichetta facoltativa dell'item, testo statico */
    int number;        /* sezione dello studio, numerata a partire da uno */
} study_sections[] = {
    {"Domain", 1}, {"Symmetries", 2}, {"Intersections with the axes", 3},
    {"Positivity", 4}, {"Negativity", 4}, {"Zeros", 4},
    {"Limits and continuity", 5}, {"Asymptotes", 6},
    {"First derivative", 7}, {"Second derivative", 8}
};

/* Salta gli spazi e i commenti LaTeX tra l'item, l'etichetta e la formula. */
static const char *item_content(const char *p, const char *end) {
    while (p < end) {
        if (isspace((unsigned char)*p)) { p++; continue; }
        if (*p != '%') break;
        while (p < end && *p != '\n' && *p != '\r') p++;
    }
    return p;
}

/* Riconosce una delle etichette dello studio all'inizio dell'item. Restituisce
 * l'indice, oppure -1 per un enunciato ordinario. In *body lascia l'inizio
 * del testo ancora da leggere, inclusa un'eventuale etichetta sconosciuta. */
static int study_section(const char *item, const char *end, const char **body) {
    *body = item_content(item, end);
    if (*body == end || **body != '[') return -1;
    const char *name = *body + 1;
    for (size_t i = 0; i < sizeof study_sections / sizeof *study_sections; i++) {
        size_t n = strlen(study_sections[i].label);
        if ((size_t)(end - name) > n && name[n] == ']' && memcmp(name, study_sections[i].label, n) == 0) {
            *body = item_content(name + n + 1, end);
            return (int)i;
        }
    }
    return -1;
}

/* I motivi per cui un \item non è un enunciato: non comincia con una
 * formula, o dopo la formula c'è del testo (21a). */
static const char *const NOT_A_FORMULA =
    "the \\item does not start with a formula in display style: write the statement in the formal notation of INSTRUCTION.md";
static const char *const TEXT_AFTER_FORMULA =
    "after the formula there is text: an \\item holds one formula in the formal notation of INSTRUCTION.md, with its conditions "
    "inside it";

/* Aggiunge a out->formula, lunga *length, il testo prefix seguito dai
 * caratteri [from, to), e aggiorna *length. Ritorna 0 per risorse finite.
 * I frammenti vengono dall'input o da buffer locali, mai da item_formula,
 * che una crescita puo spostare. Il risultato non viene mai troncato. */
static int formula_append(Item *out, size_t *length, const char *prefix, const char *from, const char *to) {
    size_t a=strlen(prefix),b=(size_t)(to-from);
    if (a>(size_t)-1-*length || b>(size_t)-1-*length-a || *length+a+b==(size_t)-1) {
        work_allocation_failed=1;fail(OUT_OF_MEMORY);return 0;
    }
    if (!work_reserve((void **)&item_formula,&item_formula_capacity,*length+a+b+1,1)) return 0;
    memcpy(item_formula+*length,prefix,a);
    memcpy(item_formula+*length+a,from,b);
    *length+=a+b;item_formula[*length]=0;
    out->formula=item_formula;
    return 1;
}

/* 21b. Cerca in [from, to) il comando \command, scritto senza barra in
 * command, fuori da ogni parentesi tonda e graffa. Le parentesi di \left( e
 * \right) contano come le altre, e così \{ e \}, che sono appaiate anche
 * loro. Ritorna dove comincia la barra, o NULL. */
static const char *top_level_command(const char *from, const char *to, const char *command) {
    size_t length = strlen(command);
    int depth = 0;
    for (const char *p = from; p < to; p++) {
        if (*p == '(' || *p == '{') depth++;
        else if (*p == ')' || *p == '}') depth--;
        else if (!depth && *p == '\\' && (size_t)(to - p - 1) >= length && !memcmp(p + 1, command, length) &&
                 (p + 1 + length == to || !isalpha((unsigned char)p[1 + length])))
            return p;
    }
    return NULL;
}

/* 21b. Legge [from, to) come "\forall v \in A\ (C)", con A uno tra
 * \mathbb{N} e \mathbb{N}_{0}, le parentesi anche nella forma \left(
 * \right), e C che può cominciare con la guardia "v \ge q \implies". Mette
 * in *letter la lettera v, in *low il primo intero di cui C parla (il più
 * piccolo di A, o q se è più grande), in [*body, *body_end) il testo di C
 * senza la guardia, e ritorna 1; ritorna 0 se il testo non ha questa
 * forma. */
static int integer_quantifier(const char *from, const char *to, int *letter, long long *low, const char **body, const char **body_end) {
    static const char *const sets[] = {"\\mathbb{N}_{0}", "\\mathbb{N}_0", "\\mathbb{N}"};
    const char *p = item_content(from, to);
    if (to - p < 8 || strncmp(p, "\\forall", 7) || isalpha((unsigned char)p[7])) return 0;
    p = item_content(p + 7, to);
    if (p == to || !isalpha((unsigned char)*p)) return 0;
    *letter = *p;
    p = item_content(p + 1, to);
    if (to - p < 4 || strncmp(p, "\\in", 3) || isalpha((unsigned char)p[3])) return 0;
    p = item_content(p + 3, to);
    size_t k = 0;
    while (k < 3 && ((size_t)(to - p) < strlen(sets[k]) || strncmp(p, sets[k], strlen(sets[k])))) k++;
    if (k == 3) return 0;
    *low = k == 2;
    p += strlen(sets[k]);

    /* Gli spazi prima della parentesi, anche quelli scritti \ e \,. */
    while (p < to && (isspace((unsigned char)*p) || (*p == '\\' && p + 1 < to && strchr(" ,;", p[1])))) p += *p == '\\' ? 2 : 1;
    int left = to - p >= 6 && !strncmp(p, "\\left(", 6);
    if (left) p += 5;
    if (p == to || *p != '(') return 0;

    /* La parentesi che chiude, e dopo di lei solo spazi. */
    int depth = 0;
    const char *close = p;
    for (; close < to; close++) {
        if (*close == '(') depth++;
        else if (*close == ')' && --depth == 0) break;
    }
    if (close == to || item_content(close + 1, to) != to) return 0;
    if (left && (close - p < 7 || strncmp(close - 6, "\\right", 6))) return 0;
    *body = p + 1;
    *body_end = left ? close - 6 : close;

    /* La guardia "v \ge q", se c'è. */
    const char *arrow = top_level_command(*body, *body_end, "implies");
    int guarded;
    long long first;
    if (arrow && is_lower_bound(*body, arrow, &guarded, &first) && guarded == *letter) {
        if (first > *low) *low = first;
        *body = arrow + 8;
    }

    /* Il testo di C, senza spazi intorno. */
    *body = item_content(*body, *body_end);
    while (*body_end > *body && isspace((unsigned char)(*body_end)[-1])) (*body_end)--;
    return 1;
}

/* 21b. Ritorna 1 se [from, to) è un'ipotesi su un termine di una
 * successione: comincia con una lettera con pedice, a_{0} o a_{n+1}, e ha
 * un segno = o >. Che sia un'uguaglianza, o a_{k} > 0, lo controlla poi
 * parse_sequence_statement(). */
static int is_sequence_given(const char *from, const char *to) {
    return to - from > 2 && isalpha((unsigned char)from[0]) && from[1] == '_' &&
           (memchr(from, '=', (size_t)(to - from)) || memchr(from, '>', (size_t)(to - from)));
}

/* 21b. Se [from, to) è uno dei due settori in cui le regole sulle
 * ricorrenze angolari (capitolo 26) sanno muovere l'angolo, 0 < x <
 * \frac{\pi}{2} (anche scritto \pi/2) o 0 \le x \le \pi, mette in *quarter 1
 * per il primo e 0 per il secondo e ritorna la lettera x; altrimenti ritorna
 * 0. */
static int angle_sector(const char *from, const char *to, int *quarter) {
    static const char *const open_ends[] = {"<\\frac{\\pi}{2}", "<\\pi/2"}, *const closed_ends[] = {"\\le\\pi", "\\leq\\pi"};
    char text[48];
    size_t used = 0;
    for (; from < to; from++) {
        if (isspace((unsigned char)*from)) continue;
        if (used + 1 >= sizeof text) return 0;
        text[used++] = *from;
    }
    text[used] = 0;
    for (int open = 1; open >= 0; open--) {
        const char *start = open ? "0<" : text[3] == 'q' ? "0\\leq" : "0\\le";
        size_t length = strlen(start);
        if (strncmp(text, start, length) || !isalpha((unsigned char)text[length])) continue;
        const char *const *ends = open ? open_ends : closed_ends;
        for (int i = 0; i < 2; i++)
            if (!strcmp(text + length + 1, ends[i])) {
                *quarter = open;
                return text[length];
            }
    }
    return 0;
}

/* 21b. Legge la formula [from, to) come enunciato su una successione
 * definita per ricorrenza, nella forma formale
 *
 *     H_1 \land ... \land H_k \implies \forall n \in A\ (C)
 *
 * dove tra le ipotesi H_i c'è la regola, \forall n \in B\ (a_{n+r} = ...),
 * e le altre sono i valori iniziali (a_{0} = 0), un segno (a_{0} > 0), o
 * condizioni sui parametri. Per esempio
 *
 *     a_{0} = 0 \land a_{1} = \sin x \land \forall n \in \mathbb{N}\
 *     (a_{n+1} = 2\cos x\, a_{n} - a_{n-1}) \implies \forall n \in
 *     \mathbb{N}_{0}\ (a_{n} = \sin(n x))
 *
 * Se la formula ha questa forma, ne mette in out->formula la scrittura che
 * legge parse_sequence_statement(), con il caso base, e ritorna 1:
 *
 *     a_{0} = 0, a_{1} = \sin x, a_{n+1} = 2\cos x\, a_{n} - a_{n-1}, n \ge 1
 *     \implies a_{n} = \sin(n x)
 *
 * In *problem mette NULL, o il motivo per cui l'enunciato non si può
 * leggere. Ritorna 0, senza toccare *problem, se la formula non ha una
 * regola tra le ipotesi: non è una ricorrenza, e la legge il resto del
 * programma.
 *
 * Che cosa dice ogni pezzo:
 *
 *   - B dice da dove vale la regola: "n \ge q", con q il primo intero di B
 *     (integer_quantifier()). Il motore controlla che sia proprio il primo
 *     n da cui la regola definisce i termini dopo i valori iniziali: una
 *     regola data da più in là, o da prima, non definisce la successione;
 *   - A dice il caso base, e la regola e la tesi devono usare la stessa
 *     lettera;
 *   - un settore dell'angolo (angle_sector()) restringe la lettera
 *     dell'angolo, per le ricorrenze angolari (restricted_angle);
 *   - un'altra condizione, come \forall k \in \mathbb{N}_{0}\ (\cos(2^{k}
 *     x) \neq 0), il programma non la usa. Con una condizione così il
 *     settore non si usa: le regole angolari sanno dimostrare con il
 *     settore solo, e la condizione potrebbe restringere la stessa lettera
 *     in un modo che non conoscono.
 *
 * Il settore e le altre condizioni restringono i valori delle lettere: una
 * dimostrazione che vale per tutti i valori vale anche per quelli, ma un
 * controesempio potrebbe essere uno dei valori esclusi, e allora non basta
 * a dire FALSO (out->conditional). */
static int read_recurrence(const char *from, const char *to, Item *out, const char **problem) {
    static const char *const style = "\\displaystyle";
    from = item_content(from, to);
    if ((size_t)(to - from) > strlen(style) && !strncmp(from, style, strlen(style))) from += strlen(style);
    const char *arrow = top_level_command(from, to, "implies"), *claims, *claims_end, *rule, *rule_end;
    int letter, rule_letter = 0, unread = 0, sector = 0, quarter = 0;
    long long base, since = 0, low;
    if (!arrow || !integer_quantifier(arrow + 8, to, &letter, &base, &claims, &claims_end)) return 0;

    /* Le ipotesi, una alla volta: la regola e le ipotesi sui termini vanno
     * nella scrittura interna, nell'ordine in cui sono scritte. */
    size_t length = 0;
    int givens = 0;
    for (const char *part = from; part < arrow;) {
        const char *next = top_level_command(part, arrow, "land"), *stop = next ? next : arrow;
        const char *first = item_content(part, stop), *last = stop;
        while (last > first && isspace((unsigned char)last[-1])) last--;
        part = next ? next + 5 : arrow;
        int index;
        int ruled = !rule_letter && integer_quantifier(first, last, &index, &low, &rule, &rule_end) && is_sequence_given(rule, rule_end);
        if (ruled) {
            rule_letter = index;
            since = low;
            first = rule;
            last = rule_end;
        }
        if (ruled || is_sequence_given(first, last)) {
            if (!formula_append(out, &length, givens++ ? ", " : "", first, last)) return *problem = OUT_OF_MEMORY, 1;
        } else if (!sector && (sector = angle_sector(first, last, &quarter)) != 0) {
            continue;
        } else {
            unread = 1;
        }
    }
    if (!rule_letter) return 0;
    *problem = rule_letter == letter ? NULL : "the rule of a recurrence and its conclusion must use the same index letter";

    /* Da dove vale la regola, poi la tesi. */
    char bound[48];
    snprintf(bound, sizeof bound, ", %c \\ge %lld \\implies ", letter, since);
    if (!formula_append(out, &length, bound, claims, claims_end)) *problem = OUT_OF_MEMORY;
    out->variable = letter;
    out->base = base;
    out->has_base = 1;
    out->conditional = unread || sector;
    out->restricted_angle = unread ? 0 : sector;
    out->quarter_turn = quarter;
    return 1;
}

/* Estrae in *out l'enunciato contenuto nel testo [item, end) di un \item.
 * Ritorna NULL se riesce; altrimenti il motivo per cui il testo non è un
 * enunciato nella notazione formale. Il testo di out è valido fino alla
 * chiamata successiva, anche se nel frattempo prove azzera l'arena. */
static const char *read_item(const char *item, const char *end, Item *out) {
    memset(out, 0, sizeof *out);
    out->variable = 'n';
    study_section(item, end, &item);

    /* 21a. La formula: \[ ... \], oppure $ ... $ introdotta da
     * \displaystyle o dal segno di derivata. */
    const char *start = NULL, *stop = NULL;
    size_t closing = 1;  /* lunghezza del delimitatore che chiude la formula */
    if (end - item >= 2 && strncmp(item, "\\[", 2) == 0) {
        start = item + 2;
        stop = tex_find(start, end, "\\]");
        closing = 2;
    } else if (item < end && *item == '$') {
        start = item + 1;
        while (start < end && isspace((unsigned char)*start)) start++;
        stop = tex_find(start, end, "$");
        if (strncmp(start, "\\displaystyle", 13) != 0 && !starts_with_derivative(start)) return NOT_A_FORMULA;
    }
    if (!stop) return NOT_A_FORMULA;

    /* 21a. Dopo la formula solo spazi, note e un punto: un'altra parola
     * potrebbe aggiungere una tesi o cambiare i casi, e il programma non la
     * legge. */
    const char *after = item_content(stop + closing, end);
    if (after < end && *after == '.') after = item_content(after + 1, end);
    if (after != end) return TEXT_AFTER_FORMULA;

    /* 21b. Una ricorrenza: la sua scrittura interna. */
    const char *problem = NULL;
    if (read_recurrence(start, stop, out, &problem)) return problem;

    /* Ogni altro enunciato: la formula com'è scritta, in una stringa a sé. */
    size_t length = 0;
    return formula_append(out, &length, "", start, stop) ? NULL : OUT_OF_MEMORY;
}

/* =============================================================================
 * 34. FUNZIONI DI PIÙ VARIABILI: NOTAZIONE E ALBERO
 * ============================================================================
 *
 * A che cosa serve. Gli esercizi di Analisi 2 danno una funzione di due o
 * più variabili e ne chiedono, o ne affermano, le derivate parziali, il
 * gradiente, la matrice hessiana, anche calcolati in un punto, oppure
 * un'uguaglianza che quelle derivate soddisfano:
 *
 *     f(x, y) = x^{2} y + \sin(xy) \implies \frac{\partial f}{\partial x} = 2xy + y \cos(xy)
 *     f(x, y) = x^{3} + y^{3} - 3xy \implies \nabla f(1, 1) = (0, 0) \land H_{f}(1, 1) = \begin{pmatrix} 6 & -3 \\ -3 & 6 \end{pmatrix}
 *     u(x, y) = \ln(x^{2} + y^{2}) \implies u_{xx} + u_{yy} = 0
 *     \frac{\partial^{2}}{\partial x \partial y}\left( e^{xy} \right) = e^{xy} + xy e^{xy}
 *     f(x, y) = x^{2} y \implies \nabla f
 *     f(x, y) = x^{3} + y^{3} - 3xy \implies \nabla f(1, 1) = (0, 0) \land \det H_{f}(1, 1) > 0 \land f_{xx}(1, 1) > 0
 *     f(x, y) = x^{3} + y^{3} - 3xy \implies \{(x, y) \mid \nabla f(x, y) = (0, 0)\}
 *
 * Il quinto, senza il segno di uguale, è una richiesta: calcolare. Il sesto
 * dice, senza parole, che (1, 1) è un punto di minimo: il gradiente vi è
 * nullo e l'hessiana vi è definita positiva (le condizioni del secondo
 * ordine). L'ultimo chiede i punti critici, quelli in cui il gradiente è
 * nullo. Qui c'è solo la lettura: che cosa vale una derivata lo stabilisce il
 * capitolo 35 di main.c, e i punti critici li trova il capitolo 36.
 *
 * La grammatica:
 *
 *     multivariable := [ definition { ',' definition } \implies ] ( claim { \land claim } | critical )
 *     definition    := lettera '(' lettera { ',' lettera } ')' '=' expr
 *     claim         := expr [ relation expr ]
 *                    | \nabla lettera [point] [ '=' ( '(' expr { ',' expr } ')' | '0' ) ]
 *                    | 'H' '_' lettera [point] [ '=' tabella ]
 *                    | 'H' '_' lettera [point] definite '0'
 *     relation      := '=' | \neq | \ne | '<' | '>' | \le | \leq | \ge | \geq
 *     definite      := \succ | \prec | \succeq | \preceq
 *     critical      := \{ '(' lettera { ',' lettera } ')' \mid \nabla lettera [ '(' lettera { ',' lettera } ')' ]
 *                      '=' ( '(' '0' { ',' '0' } ')' | '0' ) \}
 *     point         := '(' expr { ',' expr } ')'
 *
 * dove tabella è quella del capitolo 31 (\begin{pmatrix} ... \end{pmatrix} e
 * gli altri ambienti), con una riga e una colonna per variabile, ed expr è
 * quella del capitolo 9, con un primary in più (lo aggiunge
 * parse_partial_piece(), che parse_primary() chiama):
 *
 *     partial := \frac{\partial^{k} lettera}{\partial x \partial y^{2} ...} [point]
 *              | \frac{\partial^{k}}{\partial x \partial y^{2} ...} factor
 *              | lettera [ '_' pedice ] [point]
 *              | \det 'H' '_' lettera [point]
 *              | \det tabella
 *     pedice  := lettera | '{' lettera { lettera } '}'
 *
 * e in queste regole la lettera, come quelle dopo \nabla e dopo H_, è il
 * nome di una funzione dichiarata da una definition. In critical le lettere
 * tra parentesi sono le variabili di quella funzione, nel loro ordine.
 *
 * Le convenzioni che la grammatica fissa:
 *
 *   - L'ordine delle derivate miste. Nella frazione si deriva per prima
 *     rispetto all'ultima lettera scritta sotto: \frac{\partial^{2} f}{\partial
 *     x \partial y} è la derivata rispetto a x della derivata rispetto a y.
 *     Nel pedice si deriva per prima rispetto alla prima lettera: f_{xy} è la
 *     derivata rispetto a y di f_x. Sono le due convenzioni dei libri, e sono
 *     l'una il rovescio dell'altra; dove le derivate seconde sono continue
 *     danno lo stesso valore (teorema di Schwarz), ma un enunciato dice
 *     quella che scrive, e così viene controllato.
 *   - Dopo una funzione dichiarata, o una sua derivata, una parentesi è il
 *     punto in cui la si calcola, non un fattore: f_{x}(1, 2) è il valore di
 *     f_x in (1, 2). Deve contenere un valore per ogni variabile della
 *     funzione; con le variabili stesse, f(x, y), è la funzione. Le
 *     coordinate non contengono le variabili della funzione.
 *   - Il gradiente è la lista delle derivate prime, nell'ordine delle
 *     variabili della definizione; "= 0" vuol dire che sono tutte zero.
 *     L'hessiana H_{f} ha nella riga r e nella colonna c la derivata
 *     f_{x_r x_c}. Stanno da soli al primo membro, e si svolgono in
 *     un'uguaglianza per componente: il motore vede solo quelle.
 *   - Il segno \frac{\partial}{\partial x} senza funzione sopra deriva il
 *     fattore che lo segue, di solito una parentesi: le altre lettere sono
 *     costanti. Dopo quel fattore non può seguirne un altro. Il segno
 *     \frac{d}{dx} (9d) deriva invece tutto il term, e così legge
 *     \frac{d}{dx}(x^{2}) \cdot (x + 1) come la derivata del prodotto, dove
 *     chi scrive intende di solito il prodotto della derivata: una delle
 *     due letture fa dimostrare un enunciato che per l'altra è falso. Qui
 *     non si sceglie: quella scrittura è un errore di sintassi, e il fattore
 *     si scrive prima del segno, (x + 1) \frac{\partial}{\partial x}(x^{2}).
 *   - La lettera e è il numero di Nepero: non può essere una funzione, una
 *     sua variabile, o la lettera rispetto a cui si deriva.
 *   - Il determinante. \det H_{f}(1, 1) è quello dell'hessiana di f in
 *     (1, 1), e \det seguito da una tabella quello della tabella, che deve
 *     essere quadrata, di lato al più 4: così si scrivono i minori
 *     principali di un'hessiana di tre variabili, o un hessiano orlato. Il
 *     lettore lo svolge nella somma dei prodotti dei suoi elementi
 *     (partial_minor()): il motore, come per il gradiente, vede solo
 *     un'espressione di derivate. L'argomento è solo uno di quei due: \det
 *     seguito da altro è un errore, e un numero che lo moltiplica si scrive
 *     con \cdot.
 *   - Un confronto (<, >, \le, \ge, \neq) sta tra due espressioni, non dopo
 *     un gradiente o un'hessiana, che sono liste: "il gradiente non è nullo"
 *     vorrebbe dire che una componente non lo è, e si scrive con quella. Che
 *     i confronti siano decisi solo tra numeri lo dice il motore (35g).
 *   - La definitezza. H_{f}(1, 1) \succ 0 dice che l'hessiana in (1, 1) è
 *     definita positiva, \prec 0 negativa, \succeq 0 e \preceq 0
 *     semidefinita. È un'abbreviazione: il lettore scrive al suo posto i
 *     confronti sui minori principali che la dicono (34s, più sotto: il
 *     criterio di Sylvester per il segno stretto, tutti i minori principali
 *     per quello largo), e il motore vede solo quelli. Sta solo dopo
 *     l'hessiana di una funzione dichiarata, e solo rispetto a 0.
 *
 * Come arriva al motore. Ogni derivata scritta, e ogni funzione dichiarata
 * usata in un'espressione, diventa un operando (PartialOperand), e nell'albero
 * ha il posto di una variabile dal nome VAR_OPERAND più il suo numero
 * d'ordine. Il motore calcola gli operandi nell'ordine in cui sono stati
 * letti e li mette al loro posto: un operando letto dentro la funzione di un
 * altro (una derivata dentro il segno di un'altra, una funzione nella
 * definizione di un'altra) ha sempre un numero più basso. Una derivata
 * scritta due volte è un operando solo: f_{xx}(1, 1) da sola e dentro
 * \det H_{f}(1, 1) si calcola, e si certifica, una volta.
 */

#define MAX_FUNCTIONS 4            /* funzioni dichiarate da un enunciato */
#define MAX_FUNCTION_VARIABLES 4   /* variabili di una funzione dichiarata */
#define MAX_PARTIAL_ORDER 4        /* ordine di una derivata parziale */
#define MAX_OPERANDS 32            /* derivate e funzioni scritte in un enunciato */
#define MAX_PARTIAL_CLAIMS 20      /* tesi, una per componente: il gradiente e l'hessiana di una funzione di 4 variabili */

/* Il nome interno, fuori dai caratteri e dagli altri nomi interni (capitolo
 * 1 di main.c), della variabile che tiene il posto dell'operando numero 0;
 * gli altri seguono. */
#define VAR_OPERAND 6400

/* Una funzione dichiarata dall'enunciato: "f(x, y) = x^{2} y". Serve a dare
 * un nome all'espressione di cui l'enunciato scrive le derivate, e a dire
 * quali sono le sue variabili e in che ordine: l'ordine delle componenti del
 * gradiente e delle coordinate di un punto. Le altre lettere di body sono
 * parametri. Invariante: le lettere di variable[] sono tutte diverse, e
 * nessuna è il nome di una funzione dichiarata o la lettera e. */
typedef struct {
    int name;                              /* la lettera f */
    int variables;                         /* quante variabili ha: da 1 a MAX_FUNCTION_VARIABLES */
    int variable[MAX_FUNCTION_VARIABLES];  /* le loro lettere, nell'ordine in cui sono scritte */
    Node *body;                            /* l'espressione che la definisce, nell'arena */
} DeclaredFunction;

/* Un operando: una derivata parziale scritta nell'enunciato, o una funzione
 * dichiarata usata in un'espressione (una derivata di ordine 0), se serve
 * calcolata in un punto. Invariante: con function = -1 non c'è un punto, e
 * nessuna lettera di by[] è la lettera e. */
typedef struct {
    int function;                         /* la funzione dichiarata, come indice in PartialStatement.function[]; -1 se la funzione è body */
    Node *body;                           /* con function = -1 l'espressione scritta dopo il segno; altrimenti NULL */
    int order;                            /* quante volte si deriva: da 0 a MAX_PARTIAL_ORDER */
    int by[MAX_PARTIAL_ORDER];            /* le lettere rispetto a cui si deriva, nell'ordine in cui si deriva */
    int at;                               /* 1 se la derivata è calcolata in un punto */
    Node *point[MAX_FUNCTION_VARIABLES];  /* con at = 1 le coordinate, una per variabile della funzione, nel suo ordine */
} PartialOperand;

/* Che cosa chiede un enunciato senza il segno di uguale: nulla (è
 * un'affermazione), il valore di un'espressione, un gradiente, un'hessiana,
 * oppure i punti critici di una funzione. Per le prime tre richieste dice in
 * che forma va scritta la risposta; l'ultima è del capitolo 36 di main.c. */
typedef enum { ASKED_NOTHING, ASKED_VALUE, ASKED_GRADIENT, ASKED_HESSIAN, ASKED_CRITICAL } PartialRequest;

/* Come sono messi in relazione i due membri di una tesi. Non è la Relation
 * del capitolo 8, che non ha il "diverso". */
typedef enum { CLAIM_EQ, CLAIM_NEQ, CLAIM_LT, CLAIM_LE, CLAIM_GT, CLAIM_GE } ClaimRelation;

/* Le scritture della definitezza di un'hessiana che un enunciato può
 * contenere, come bit di PartialStatement.definite: quelle con il segno
 * stretto (\succ, \prec), svolte nei minori principali di testa, e quelle
 * con il segno largo (\succeq, \preceq), svolte in tutti i minori principali
 * (34s). */
#define DEFINITE_STRICT 1
#define DEFINITE_WEAK 2

/* Una tesi di un enunciato sulle funzioni di più variabili: due espressioni,
 * in cui gli operandi compaiono come variabili (VAR_OPERAND + indice), e la
 * loro relazione, com'è scritta (a > b resta a > b: la dimostrazione la
 * riporta così). In una richiesta rhs è NULL e relation non conta. */
typedef struct {
    Node *lhs, *rhs;
    ClaimRelation relation;
} PartialClaim;

/* Un enunciato sulle funzioni di più variabili, com'è scritto: le funzioni
 * dichiarate, gli operandi, e le tesi. Un gradiente o un'hessiana sono già
 * svolti: una tesi per componente, riga per riga. In una richiesta le tesi
 * hanno solo il primo membro (rhs è NULL), e sono le componenti di ciò che
 * si chiede: per i punti critici, quelle del gradiente. Gli alberi stanno
 * nell'arena. */
typedef struct {
    int functions;                          /* funzioni valide in function[] */
    DeclaredFunction function[MAX_FUNCTIONS];
    int operands;                           /* operandi validi in operand[] */
    PartialOperand operand[MAX_OPERANDS];
    int claims;                             /* tesi valide in claim[] */
    PartialClaim claim[MAX_PARTIAL_CLAIMS];
    PartialRequest request;                 /* ASKED_NOTHING, o la forma della risposta chiesta */
    int columns;                            /* in una richiesta: le colonne della risposta (le righe sono claims / columns) */
    const char *asked_from, *asked_to;      /* in una richiesta: il testo di ciò che si chiede, [from, to) nell'enunciato */
    int critical;                           /* ASKED_CRITICAL: la funzione di cui si chiedono i punti critici, come indice in function[] */
    int determinant;                        /* 1 se l'enunciato scrive un determinante: la dimostrazione dice allora che cosa se ne conclude (35g) */
    int definite;                           /* le scritture della definitezza lette (34s): DEFINITE_STRICT, DEFINITE_WEAK, la loro somma, o 0.
                                               Il verdetto e la dimostrazione dicono allora che cosa abbreviavano */
} PartialStatement;

/* L'enunciato che parse_partial_statement() sta leggendo, o NULL: solo
 * mentre non è NULL parse_partial_piece() riconosce derivate parziali e
 * funzioni dichiarate, e ogni altro lettore resta quello di sempre. */
static PartialStatement *partial_statement;

/* Ritorna l'indice della funzione dichiarata di nome name nell'enunciato in
 * lettura, o -1 se non c'è. */
static int partial_function(int name) {
    for (int i = 0; partial_statement && i < partial_statement->functions; i++)
        if (partial_statement->function[i].name == name) return i;
    return -1;
}

/* Aggiunge all'enunciato in lettura l'operando che deriva, rispetto alle
 * order lettere di by[], la funzione dichiarata numero function oppure, con
 * function = -1, l'espressione body; point, se non è NULL, sono le
 * coordinate del punto in cui calcolarla. Ritorna la variabile che ne tiene
 * il posto nell'albero.
 *
 * Un operando uguale in tutto a uno già letto (stessa funzione, stesse
 * lettere nello stesso ordine, stesso punto, scritto allo stesso modo) non
 * si aggiunge: il suo posto è quello del primo. Vale lo stesso numero, e così
 * le condizioni del secondo ordine di una funzione di quattro variabili, che
 * nominano più volte le stesse sedici derivate seconde, stanno in
 * MAX_OPERANDS. Il posto riusato ha un numero più basso di ogni operando
 * letto dopo: l'ordine che il motore vuole resta. */
static Node *partial_operand(int function, Node *body, const int *by, int order, Node *const *point) {
    PartialStatement *st = partial_statement;
    Node *node = node_new(N_VAR, NULL, NULL);
    int variables = point ? st->function[function].variables : 0;
    for (int k = 0; k < st->operands; k++) {
        const PartialOperand *old = &st->operand[k];
        int same = old->function == function && old->order == order && old->at == (point != NULL) && (function >= 0 || node_equal(old->body, body));
        for (int i = 0; same && i < order; i++) same = old->by[i] == by[i];
        for (int i = 0; same && i < variables; i++) same = node_equal(old->point[i], point[i]);
        if (!same) continue;
        node->name = VAR_OPERAND + k;
        return node;
    }
    if (st->operands == MAX_OPERANDS) { syntax("too many partial derivatives in a statement"); return node_num(0); }
    PartialOperand *operand = &st->operand[st->operands];
    memset(operand, 0, sizeof *operand);
    operand->function = function;
    operand->body = body;
    operand->order = order;
    for (int i = 0; i < order; i++) {
        if (by[i] == 'e') syntax("the letter e is Euler's number: one does not differentiate with respect to it");
        operand->by[i] = by[i];
    }
    for (int i = 0; i < variables; i++) operand->point[i] = point[i];
    operand->at = point != NULL;
    node->name = VAR_OPERAND + st->operands++;
    return node;
}

/* point := '(' expr { ',' expr } ')', dopo la funzione dichiarata f o una sua
 * derivata. Ritorna 1 e mette le coordinate in point[] se c'è un punto;
 * ritorna 0 se non c'è la parentesi, o se contiene le variabili stesse della
 * funzione, f(x, y), che è un altro modo di scrivere f. */
static int parse_point(const DeclaredFunction *f, Node **point) {
    const char *shape = "after a declared function the parentheses contain a value for each of its variables, separated by commas";
    int same = 1;
    if (token.kind != T_OPEN) return 0;
    next_token();
    for (int i = 0; i < f->variables; i++) {
        if (i) expect_char(',', shape);
        point[i] = parse_expr();
        same = same && point[i]->kind == N_VAR && point[i]->name == f->variable[i];
    }
    if (token.kind == T_CLOSE) next_token(); else syntax(shape);
    if (same) return 0;

    /* Una coordinata con dentro una variabile della funzione, f(y, x) o
     * f(x + 1, y), sarebbe una composizione: non è trattata. */
    for (int i = 0; i < f->variables; i++)
        for (int j = 0; j < f->variables; j++)
            if (node_uses_letter_parser(point[i], f->variable[j])) syntax("the coordinates of a point cannot contain the variables of the function");
    return 1;
}

/* Ritorna 1 se text comincia con una frazione che ha \partial sopra: il
 * segno di una derivata parziale. Come il segno di Leibniz (vedi
 * starts_with_derivative()), non è mai una frazione di lettere. */
static int starts_with_partial(const char *text) {
    static const char *const fraction[] = {"\\frac", "\\dfrac", "\\tfrac"};
    for (size_t i = 0; i < sizeof fraction / sizeof *fraction; i++) {
        size_t length = strlen(fraction[i]);
        if (strncmp(text, fraction[i], length) != 0) continue;
        const char *above = text + length;
        while (isspace((unsigned char)*above)) above++;
        if (*above != '{') return 0;
        for (above++; isspace((unsigned char)*above); above++) {}
        return strncmp(above, "\\partial", 8) == 0 && !isalpha((unsigned char)above[8]);
    }
    return 0;
}

/* Legge un esponente che deve essere un numero intero scritto, da 1 in su,
 * e lo ritorna; con un altro esponente segnala l'errore shape. Il token
 * corrente è quello dopo il segno ^. */
static long long parse_partial_exponent(const char *shape) {
    Node *exponent = parse_group();
    if (exponent->kind == N_NUM && exponent->value >= 1) return exponent->value;
    syntax(shape);
    return 1;
}

/* partial := \frac{\partial^{k} lettera}{\partial x \partial y^{2} ...} [point]
 *          | \frac{\partial^{k}}{\partial x \partial y^{2} ...} factor
 *
 * Il token corrente è il \frac del segno. L'ordine k scritto sopra (1 se
 * manca) deve essere la somma degli esponenti scritti sotto. */
static Node *parse_partial_fraction(void) {
    const char *shape = "a partial derivative is written \\frac{\\partial^{2} f}{\\partial x \\partial y}, with the same order above and below, at most 4";
    int written[MAX_PARTIAL_ORDER], by[MAX_PARTIAL_ORDER], order = 0, function = -1;
    long long above = 1;
    Node *point[MAX_FUNCTION_VARIABLES];
    next_token();

    /* Sopra: \partial, o \partial^{k}, e la funzione dichiarata se c'è. */
    expect_char('{', shape);
    if (is_command("partial")) next_token(); else syntax(shape);
    if (is_char('^')) { next_token(); above = parse_partial_exponent(shape); }
    if (token.kind == T_LETTER) {
        function = partial_function(token.ch);
        if (function < 0) syntax("the function written above the partial derivative sign is not declared: f(x, y) = ... \\implies is needed before the conclusion");
        next_token();
    }
    expect_char('}', shape);

    /* Sotto: \partial x, \partial y^{2}, ... */
    expect_char('{', shape);
    while (is_command("partial")) {
        next_token();
        if (token.kind != T_LETTER) { syntax(shape); break; }
        int letter = token.ch;
        long long times = 1;
        next_token();
        if (is_char('^')) { next_token(); times = parse_partial_exponent(shape); }
        if (times > MAX_PARTIAL_ORDER - order) { syntax(shape); break; }
        for (long long i = 0; i < times; i++) written[order++] = letter;
    }
    expect_char('}', shape);
    if (order == 0 || order != above) { syntax(shape); return node_num(0); }

    /* Si deriva per prima rispetto all'ultima lettera scritta (vedi le
     * convenzioni in testa al capitolo). */
    for (int i = 0; i < order; i++) by[i] = written[order - 1 - i];

    /* Senza funzione sopra, la funzione è il fattore che segue, e deve
     * finire lì: \frac{\partial}{\partial x}(x^{2}) \cdot (x + 1) si può
     * leggere con il secondo fattore dentro la derivata o fuori, e con la
     * lettura sbagliata un enunciato falso risulterebbe dimostrato. */
    if (function < 0) {
        Node *body = parse_factor();
        if (starts_factor() || is_command("cdot") || is_command("times") || is_char('/'))
            syntax("after the sign \\frac{\\partial}{\\partial x} the function is a single factor, usually in parentheses: another factor next to "
                   "it could be read inside or outside the derivative, and must be written before the sign");
        return partial_operand(-1, body, by, order, NULL);
    }
    int at = parse_point(&partial_statement->function[function], point);
    return partial_operand(function, NULL, by, order, at ? point : NULL);
}

/* Se dal token corrente comincia H_{f} o H_f, con f una funzione dichiarata
 * e H che non lo è, lo supera e ritorna l'indice di f; altrimenti non tocca
 * nulla e ritorna -1: ogni altra scrittura che comincia con H è
 * un'espressione. */
static int parse_hessian_name(void) {
    int function = -1, braces = 0;
    if (token.kind != T_LETTER || token.ch != 'H' || partial_function('H') >= 0) return -1;
    ParserState saved = parser_save();
    next_token();
    if (is_char('_')) {
        next_token();
        braces = is_char('{');
        if (braces) next_token();
        function = token.kind == T_LETTER ? partial_function(token.ch) : -1;
    }
    if (function >= 0) {
        next_token();
        if (braces && is_char('}')) next_token();
        else if (braces) function = -1;
    }
    if (function < 0) parser_restore(saved);
    return function;
}

/* Mette in entry[] gli operandi delle componenti del gradiente (second = 0)
 * o dell'hessiana (second = 1) della funzione dichiarata numero function,
 * calcolati nel punto point se non è NULL, e ritorna quanti sono. Il
 * gradiente ha le derivate prime nell'ordine delle variabili; l'hessiana,
 * per righe, ha nella riga r e nella colonna c la derivata f_{x_r x_c}: si
 * deriva prima rispetto a x_r, poi rispetto a x_c. */
static int partial_components(int function, int second, Node *const *point, Node **entry) {
    const DeclaredFunction *f = &partial_statement->function[function];
    int n = f->variables, count = second ? n * n : n;
    for (int i = 0; i < count; i++) {
        int by[2] = {f->variable[second ? i / n : i], f->variable[i % n]};
        entry[i] = partial_operand(function, NULL, by, second ? 2 : 1, point);
    }
    return count;
}

/* IL DETERMINANTE, SVOLTO
 *
 * Il determinante di una matrice quadrata A di lato n è, per definizione,
 * la somma su tutte le permutazioni s di {1, ..., n} dei prodotti
 * a_{1 s(1)} ... a_{n s(n)}, ognuno con il segno della permutazione. Lo
 * sviluppo di Laplace lungo la prima riga raccoglie quei prodotti secondo
 * l'elemento della prima riga che contengono:
 *
 *     det A = a_11 det A_11 - a_12 det A_12 + a_13 det A_13 - ...
 *
 * dove A_1j è la matrice che resta togliendo la prima riga e la colonna j.
 * Per n = 2 è a d - b c. Qui la matrice che resta non si copia: si
 * ricordano le colonne già tolte, e si scende di una riga. I segni si
 * alternano sulle colonne rimaste, non su tutte: il segno di a_1j nello
 * sviluppo è (-1)^(j - 1) con j il posto della colonna tra quelle rimaste.
 *
 * Ritorna l'albero del determinante della matrice che ha le righe da row in
 * giù, e le colonne non segnate in used, della matrice di lato n i cui
 * elementi, per righe, sono entry[]: chi vuole il determinante intero chiama
 * con row = 0 e used = 0. Gli elementi non si copiano: lo stesso albero
 * compare in più prodotti. Con n = 4 i prodotti sono 24: per questo il lato
 * è al più MAX_FUNCTION_VARIABLES. */
static Node *partial_minor(Node *const *entry, int n, int row, unsigned used) {
    Node *sum = NULL;
    int minus = 0;
    for (int column = 0; column < n; column++) {
        if (used >> column & 1) continue;
        Node *term = entry[row * n + column];
        if (row < n - 1) term = node_new(N_MUL, term, partial_minor(entry, n, row + 1, used | 1u << column));
        sum = !sum ? term : node_new(minus ? N_SUB : N_ADD, sum, term);
        minus = !minus;
    }
    return sum;
}

/* 34s. LA DEFINITEZZA DELL'HESSIANA, SVOLTA
 *
 * A che cosa serve. "In (1, 1) l'hessiana è definita positiva" è la
 * condizione del secondo ordine che fa di un punto critico un minimo, e i
 * libri la scrivono H_{f}(1, 1) \succ 0; \prec 0 è "definita negativa" (un
 * massimo), \succeq 0 e \preceq 0 "semidefinita" (le condizioni necessarie).
 * Con le sole derivate bisogna scrivere un determinante per ogni minore:
 * quattro tesi per una funzione di quattro variabili. Qui la scrittura
 * breve è un'abbreviazione di quelle tesi: il lettore le scrive al suo
 * posto, e il motore, la dimostrazione e il certificato vedono solo
 * confronti tra numeri (35g di main.c).
 *
 * Le definizioni. Una matrice simmetrica A di lato n è definita positiva se
 * x^T A x > 0 per ogni vettore x diverso da zero, semidefinita positiva se
 * x^T A x >= 0 per ogni x; negativa, lo stesso con i versi rovesciati, cioè
 * se lo è -A. Un minore principale è il determinante della sottomatrice
 * fatta dalle righe e dalle colonne di uno stesso insieme S di indici; è di
 * testa (o di nord-ovest) se S = {1, ..., k}, e lo chiamiamo D_k.
 *
 * Criterio di Sylvester. Una matrice simmetrica A è definita positiva
 * esattamente quando D_1, ..., D_n sono tutti positivi.
 *
 *   Perché. Se A è definita positiva lo è ogni sua sottomatrice di testa
 *   A_k (basta prendere x con le ultime n - k coordinate nulle); una matrice
 *   simmetrica definita positiva ha gli autovalori positivi, e il
 *   determinante è il loro prodotto. Viceversa, per induzione su n: A_{n-1}
 *   è definita positiva per ipotesi induttiva. Scritta A a blocchi, con
 *   A_{n-1}, una colonna b e un numero c, e x = (y, t), completando il
 *   quadrato:
 *
 *     x^T A x = (y + t w)^T A_{n-1} (y + t w) + (c - b^T w) t^2,   w = A_{n-1}^{-1} b,
 *
 *   e det A = det A_{n-1} (c - b^T w), quindi c - b^T w = D_n / D_{n-1} > 0.
 *   I due addendi non sono negativi, e sono nulli insieme solo per t = 0 e
 *   y = 0.
 *
 * Definita negativa. A lo è se -A è definita positiva, e il minore di testa
 * di ordine k di -A è (-1)^k D_k: i minori di testa hanno segni alterni, a
 * partire dal negativo (D_1 < 0, D_2 > 0, D_3 < 0, ...).
 *
 * Semidefinita. Qui i minori di testa non bastano: la matrice con le righe
 * (0, 0) e (0, -1) ha D_1 = D_2 = 0, e con x = (0, 1) dà -1. Una matrice
 * simmetrica è semidefinita positiva esattamente quando tutti i suoi minori
 * principali, non solo quelli di testa, sono maggiori o uguali a zero.
 *
 *   Perché. Se A è semidefinita positiva lo è ogni sottomatrice principale
 *   (x con le coordinate nulle fuori da S), che ha gli autovalori non
 *   negativi, e il determinante è il loro prodotto. Viceversa, per e > 0 il
 *   minore di testa di ordine k di A + e I è
 *
 *     det(A_k + e I) = e^k + s_1 e^(k-1) + ... + s_k,
 *
 *   dove s_j è la somma dei minori principali di ordine j di A_k (sono i
 *   coefficienti del polinomio caratteristico): tutti non negativi, quindi
 *   il minore è positivo. Per Sylvester A + e I è definita positiva, cioè
 *   x^T A x > -e |x|^2 per ogni e > 0: quindi x^T A x >= 0.
 *
 * Semidefinita negativa: -A semidefinita positiva, e un minore principale
 * di ordine j di -A è (-1)^j per quello di A: i minori di ordine dispari
 * sono minori o uguali a zero, quelli di ordine pari maggiori o uguali.
 *
 * L'ipotesi. I criteri valgono per una matrice simmetrica. L'hessiana lo è
 * dove la funzione è di classe C^2 (teorema di Schwarz: le derivate miste
 * continue non dipendono dall'ordine), e il motore calcola una derivata in
 * un punto solo dove la funzione è regolare (35b). Per questo la scrittura
 * si legge solo dopo l'hessiana di una funzione dichiarata: una tabella
 * scritta per esteso può non essere simmetrica, e i suoi minori si scrivono
 * con \det.
 *
 * Che cosa si scrive. Con n variabili: per \succ e \prec n tesi, i minori
 * di testa dal primo; per \succeq e \preceq una tesi per ogni minore
 * principale, 2^n - 1 in tutto (15 con quattro variabili), in ordine di
 * lato. Stanno in MAX_PARTIAL_CLAIMS anche insieme al gradiente nullo. */

/* Ritorna 1 se il token corrente è una delle quattro scritture della
 * definitezza: \succ, \prec, \succeq, \preceq. */
static int definiteness_ahead(void) {
    return is_command("succ") || is_command("prec") || is_command("succeq") || is_command("preceq");
}

/* Dove possono stare quelle scritture: il motivo dato a chi le mette
 * altrove (dopo una tabella, un determinante, un gradiente). */
static const char *const definiteness_place =
    "\\succ, \\prec, \\succeq and \\preceq are written only after the Hessian of a declared function and only with respect to 0, as in "
    "H_{f}(1, 2) \\succ 0: the criteria on minors hold for a symmetric matrix, and the minors of an arbitrary table are written with \\det";

/* Ritorna l'albero del minore principale della matrice di lato n i cui
 * elementi, per righe, sono entry[]: il determinante della sottomatrice
 * fatta dalle righe e dalle colonne segnate in keep, lo stesso insieme per
 * le une e per le altre. Con keep = 2^k - 1 è il minore di testa D_k. */
static Node *partial_principal(Node *const *entry, int n, unsigned keep) {
    Node *kept[MAX_FUNCTION_VARIABLES * MAX_FUNCTION_VARIABLES];
    int side = 0, count = 0;
    for (int row = 0; row < n; row++) {
        if (!(keep >> row & 1)) continue;
        side++;
        for (int column = 0; column < n; column++)
            if (keep >> column & 1) kept[count++] = entry[row * n + column];
    }
    return partial_minor(kept, side, 0, 0);
}

/* partial := \det 'H' '_' lettera [point] | \det tabella, e una tabella tra
 * due sbarre (l'ambiente vmatrix del capitolo 31), che è il determinante di
 * ciò che contiene. Il token corrente è \det o \begin. Ritorna l'albero del
 * determinante svolto (partial_minor()). */
static Node *parse_partial_determinant(void) {
    const char *shape = "after \\det the Hessian of a declared function is needed, as in \\det H_{f}(1, 2), or a square table \\begin{pmatrix} a "
                        "& b \\\\ c & d \\end{pmatrix}, of size at most 4; a table alone stands only between two bars (vmatrix)";
    Node *entry[MAX_FUNCTION_VARIABLES * MAX_FUNCTION_VARIABLES], *point[MAX_FUNCTION_VARIABLES];
    int bars = is_command("begin");
    partial_statement->determinant = 1;
    if (!bars) next_token();

    /* L'hessiana di una funzione dichiarata, se serve in un punto. */
    int function = bars ? -1 : parse_hessian_name();
    if (function >= 0) {
        const DeclaredFunction *f = &partial_statement->function[function];
        int at = parse_point(f, point);
        partial_components(function, 1, at ? point : NULL, entry);
        return partial_minor(entry, f->variables, 0, 0);
    }

    /* Una tabella: dopo \det tra parentesi, da sola tra due sbarre. */
    if (!is_command("begin")) { syntax(shape); return node_num(0); }
    MatrixNode *table = matrix_table();
    if (syntax_error) return node_num(0);
    if (bars && table->kind == M_DET) table = table->a;
    else if (bars && table->kind == M_TABLE && definiteness_ahead()) { syntax(definiteness_place); return node_num(0); }
    else if (bars || table->kind != M_TABLE) { syntax(shape); return node_num(0); }
    if (table->rows != table->cols || table->rows > MAX_FUNCTION_VARIABLES) { syntax(shape); return node_num(0); }
    return partial_minor(table->entry, table->rows, 0, 0);
}

/* Vedi la dichiarazione prima di parse_primary(): se il token corrente è
 * l'inizio di una derivata parziale, di un determinante o il nome di una
 * funzione dichiarata, legge l'operando (o l'espressione di operandi) e
 * ritorna l'albero che ne tiene il posto; altrimenti ritorna NULL senza
 * toccare nulla. Fuori da un enunciato sulle funzioni di più variabili
 * ritorna sempre NULL. */
static Node *parse_partial_piece(void) {
    const char *subscript = "the subscript of a declared function lists the letters with respect to which one differentiates, at most 4, as in f_{xy}";
    int by[MAX_PARTIAL_ORDER], order = 0;
    Node *point[MAX_FUNCTION_VARIABLES];
    if (!partial_statement) return NULL;
    if (is_command("nabla")) { syntax("the gradient and the Hessian are written alone on the left side of an equality"); return node_num(0); }
    if ((is_command("frac") || is_command("dfrac") || is_command("tfrac")) && starts_with_partial(token.start)) return parse_partial_fraction();
    if (is_command("det") || is_command("begin")) return parse_partial_determinant();
    int function = token.kind == T_LETTER ? partial_function(token.ch) : -1;
    if (function < 0) return NULL;
    next_token();

    /* Il pedice: una lettera sola, o più lettere tra graffe. */
    if (is_char('_')) {
        next_token();
        int braces = is_char('{');
        if (braces) next_token();
        while (token.kind == T_LETTER && (braces || order == 0)) {
            if (order == MAX_PARTIAL_ORDER) { syntax(subscript); return node_num(0); }
            by[order++] = token.ch;
            next_token();
        }
        if (braces) expect_char('}', subscript);
        if (order == 0) { syntax(subscript); return node_num(0); }
    }
    int at = parse_point(&partial_statement->function[function], point);
    return partial_operand(function, NULL, by, order, at ? point : NULL);
}

/* Ritorna 1 se text comincia con la definizione di una funzione, lettera
 * '(' lettera { ',' lettera } ')' '=': con \implies più avanti, è ciò che
 * dice al capitolo 20 di main.c che l'enunciato è di questo capitolo. Usa il
 * lettore di token, e lascia il suo stato da reimpostare. */
static int starts_with_definition(const char *text) {
    syntax_error = NULL;
    cursor = text;
    next_token();
    int found = token.kind == T_LETTER;
    next_token();
    found = found && token.kind == T_OPEN;
    do {
        next_token();
        found = found && token.kind == T_LETTER;
        next_token();
    } while (found && is_char(','));
    found = found && token.kind == T_CLOSE;
    next_token();
    found = found && is_char('=');
    syntax_error = NULL;
    return found;
}

/* definition := lettera '(' lettera { ',' lettera } ')' '=' expr, dal token
 * corrente: aggiunge la funzione a quelle dichiarate di *out. La funzione è
 * nota solo dopo la sua definizione: non può comparire dentro se stessa. */
static void parse_definition(PartialStatement *out) {
    const char *shape = "a function is declared as f(x, y) = expression, with at most 4 distinct letters in parentheses";
    const char *names = "the name of a declared function cannot be one of its variables, appear in its definition, or be a name already in use";
    const char *euler = "the letter e is Euler's number: it cannot be a declared function or one of its variables";
    DeclaredFunction f;
    memset(&f, 0, sizeof f);
    if (token.kind != T_LETTER) { syntax(shape); return; }
    f.name = token.ch;
    next_token();
    if (token.kind != T_OPEN) { syntax(shape); return; }

    /* Le variabili: lettere diverse tra loro, e che non siano la lettera e
     * o il nome di una funzione. */
    do {
        next_token();
        if (token.kind != T_LETTER || f.variables == MAX_FUNCTION_VARIABLES) { syntax(shape); return; }
        for (int i = 0; i < f.variables; i++)
            if (f.variable[i] == token.ch) { syntax(shape); return; }
        if (token.ch == 'e') { syntax(euler); return; }
        if (token.ch == f.name || partial_function(token.ch) >= 0) { syntax(names); return; }
        f.variable[f.variables++] = token.ch;
        next_token();
    } while (is_char(','));
    if (token.kind != T_CLOSE) { syntax(shape); return; }
    next_token();
    expect_char('=', shape);
    f.body = parse_expr();
    if (f.name == 'e') syntax(euler);
    else if (partial_function(f.name) >= 0 || node_uses_letter_parser(f.body, f.name)) syntax(names);
    else if (out->functions == MAX_FUNCTIONS) syntax("too many functions declared in a statement");
    if (!syntax_error) out->function[out->functions++] = f;
}

/* Aggiunge a *out la tesi "lhs relation rhs" (rhs NULL: una componente di
 * una richiesta). */
static void partial_claim_add(PartialStatement *out, Node *lhs, ClaimRelation relation, Node *rhs) {
    if (out->claims == MAX_PARTIAL_CLAIMS) { syntax("too many conclusions in a statement on functions of several variables"); return; }
    out->claim[out->claims++] = (PartialClaim){lhs, rhs, relation};
}

/* relation := '=' | \neq | \ne | '<' | '>' | \le | \leq | \ge | \geq. Se il
 * token corrente è una relazione la supera, la mette in *relation e ritorna
 * 1; altrimenti non tocca nulla e ritorna 0. */
static int parse_claim_relation(ClaimRelation *relation) {
    if (is_char('=')) *relation = CLAIM_EQ;
    else if (is_command("neq") || is_command("ne")) *relation = CLAIM_NEQ;
    else if (is_char('<')) *relation = CLAIM_LT;
    else if (is_command("le") || is_command("leq")) *relation = CLAIM_LE;
    else if (is_char('>')) *relation = CLAIM_GT;
    else if (is_command("ge") || is_command("geq")) *relation = CLAIM_GE;
    else return 0;
    next_token();
    return 1;
}

/* Il token corrente è una scrittura della definitezza (definiteness_ahead()),
 * dopo l'hessiana di lato n i cui elementi, per righe, sono entry[]: la
 * supera con lo zero che la segue e aggiunge a *out le tesi che abbrevia
 * (34s), annotando in out->definite quale ha letto. */
static void parse_definiteness(PartialStatement *out, Node *const *entry, int n) {
    int positive = is_command("succ") || is_command("succeq"), strict = is_command("succ") || is_command("prec");
    next_token();
    Node *zero = parse_expr();
    if (syntax_error) return;
    if (zero->kind != N_NUM || zero->value != 0) { syntax(definiteness_place); return; }
    out->definite |= strict ? DEFINITE_STRICT : DEFINITE_WEAK;

    /* I minori, in ordine di lato: per il segno stretto solo quelli di
     * testa, in cui keep è 2^k - 1 e quindi keep & (keep + 1) è zero. Il
     * segno voluto è quello del minore se la matrice deve essere positiva,
     * di (-1)^lato per il minore se negativa. */
    for (int side = 1; side <= n; side++)
        for (unsigned keep = 1; keep < 1u << n; keep++) {
            int rows = 0;
            for (int row = 0; row < n; row++) rows += keep >> row & 1;
            if (rows != side || (strict && (keep & (keep + 1)))) continue;
            int above = positive || side % 2 == 0;
            partial_claim_add(out, partial_principal(entry, n, keep), strict ? (above ? CLAIM_GT : CLAIM_LT) : (above ? CLAIM_GE : CLAIM_LE), zero);
        }
}

/* claim: vedi la grammatica in testa al capitolo. Legge una tesi dal token
 * corrente e la aggiunge a *out: un gradiente e un'hessiana come una tesi
 * per componente, la definitezza di un'hessiana come una tesi per minore,
 * una richiesta come le sole componenti. */
static void parse_partial_claim(PartialStatement *out) {
    Node *left[MAX_FUNCTION_VARIABLES * MAX_FUNCTION_VARIABLES], *point[MAX_FUNCTION_VARIABLES];
    PartialRequest shape = ASKED_VALUE;
    ClaimRelation relation;
    int count = 1, columns = 1, function = -1;
    const char *from = token.start;

    /* \nabla f, oppure H_{f}. */
    if (is_command("nabla")) {
        next_token();
        function = token.kind == T_LETTER ? partial_function(token.ch) : -1;
        if (function < 0) { syntax("after \\nabla a declared function is needed, as in f(x, y) = ... \\implies \\nabla f = (..., ...)"); return; }
        next_token();
        shape = ASKED_GRADIENT;
    } else {
        function = parse_hessian_name();
        if (function >= 0) shape = ASKED_HESSIAN;
    }

    /* Il primo membro: un'espressione, o le componenti di un gradiente o di
     * un'hessiana. */
    if (function >= 0) {
        int at = parse_point(&out->function[function], point);
        columns = out->function[function].variables;
        count = partial_components(function, shape == ASKED_HESSIAN, at ? point : NULL, left);
    } else {
        left[0] = parse_expr();
    }
    const char *to = consumed;

    /* H_{f}(1, 1) \succ 0 e le altre scritture della definitezza: al loro
     * posto, le tesi sui minori principali (34s). */
    if (definiteness_ahead()) {
        if (shape == ASKED_HESSIAN) parse_definiteness(out, left, columns);
        else syntax(definiteness_place);
        return;
    }

    /* Senza una relazione è una richiesta, che deve essere la sola tesi: la
     * risposta è una sola. */
    if (!parse_claim_relation(&relation)) {
        if (out->claims || is_command("land") || is_command("wedge")) { syntax("a request, without the equals sign, must be the only conclusion"); return; }
        out->request = shape;
        out->columns = columns;
        out->asked_from = from;
        out->asked_to = to;
        for (int i = 0; i < count; i++) partial_claim_add(out, left[i], CLAIM_EQ, NULL);
        return;
    }

    /* Il secondo membro: un'espressione; per un gradiente una lista, o 0;
     * per un'hessiana una tabella. Un gradiente e un'hessiana sono liste, e
     * di una lista si dice solo che è uguale a un'altra. */
    if (shape == ASKED_VALUE) { partial_claim_add(out, left[0], relation, parse_expr()); return; }
    if (relation != CLAIM_EQ) { syntax("a gradient and a Hessian are compared only with the equals sign: a comparison is written between two numbers, as in f_{x}(1, 2) \\neq 0"); return; }
    const char *form = shape == ASKED_HESSIAN
                           ? "a Hessian is equal to a matrix \\begin{pmatrix} a & b \\\\ c & d \\end{pmatrix}, with as many rows and columns as there are variables"
                           : "a gradient is equal to a list (a, b) with one component per variable, or to 0";
    if (shape == ASKED_HESSIAN) {
        if (!is_command("begin")) { syntax(form); return; }
        MatrixNode *table = matrix_table();
        if (syntax_error) return;
        if (table->kind != M_TABLE || table->rows != columns || table->cols != columns) { syntax(form); return; }
        for (int i = 0; i < count; i++) partial_claim_add(out, left[i], CLAIM_EQ, table->entry[i]);
        return;
    }
    if (token.kind != T_OPEN) {
        Node *zero = parse_expr();
        if (zero->kind != N_NUM || zero->value != 0) { syntax(form); return; }
        for (int i = 0; i < count; i++) partial_claim_add(out, left[i], CLAIM_EQ, zero);
        return;
    }
    next_token();
    for (int i = 0; i < count; i++) {
        if (i) expect_char(',', form);
        partial_claim_add(out, left[i], CLAIM_EQ, parse_expr());
    }
    if (token.kind == T_CLOSE) next_token(); else syntax(form);
}

/* critical: vedi la grammatica in testa al capitolo. Il token corrente è la
 * graffa aperta di \{(x, y) \mid \nabla f(x, y) = (0, 0)\}. Mette in *out la
 * richiesta dei punti critici di f: le componenti del gradiente, come per la
 * richiesta \nabla f, e la funzione in out->critical. Le lettere tra
 * parentesi devono essere le variabili di f, nel loro ordine: sono loro le
 * incognite, e il loro ordine è quello delle coordinate di un punto. */
static void parse_critical(PartialStatement *out) {
    const char *shape = "the critical points are requested with \\{(x, y) \\mid \\nabla f(x, y) = (0, 0)\\}: in parentheses the variables of the "
                        "function, in their order, and the gradient equal to zero";
    int letter[MAX_FUNCTION_VARIABLES], letters = 0;
    Node *left[MAX_FUNCTION_VARIABLES], *point[MAX_FUNCTION_VARIABLES];
    const char *from = token.start;
    next_token();

    /* Le incognite. */
    if (token.kind != T_OPEN) { syntax(shape); return; }
    do {
        next_token();
        if (token.kind != T_LETTER || letters == MAX_FUNCTION_VARIABLES) { syntax(shape); return; }
        letter[letters++] = token.ch;
        next_token();
    } while (is_char(','));
    if (token.kind != T_CLOSE) { syntax(shape); return; }
    next_token();
    if (is_command("mid") || is_char(':')) next_token(); else { syntax(shape); return; }

    /* La condizione: il gradiente di una funzione dichiarata, che ha proprio
     * quelle variabili, non calcolato in un punto. */
    if (!is_command("nabla")) { syntax(shape); return; }
    next_token();
    int function = token.kind == T_LETTER ? partial_function(token.ch) : -1;
    if (function < 0) { syntax("after \\nabla a declared function is needed, as in f(x, y) = ... \\implies \\{(x, y) \\mid \\nabla f(x, y) = (0, 0)\\}"); return; }
    const DeclaredFunction *f = &out->function[function];
    next_token();
    int same = letters == f->variables && !parse_point(f, point);
    for (int i = 0; same && i < letters; i++) same = letter[i] == f->variable[i];
    if (!same) { if (!syntax_error) syntax(shape); return; }
    partial_components(function, 0, NULL, left);

    /* Uguale a zero: 0, oppure una lista di zeri, uno per variabile. */
    expect_char('=', shape);
    int list = token.kind == T_OPEN;
    if (list) next_token();
    for (int i = 0; i < (list ? letters : 1); i++) {
        if (i) expect_char(',', shape);
        Node *zero = parse_expr();
        if (zero->kind != N_NUM || zero->value != 0) { syntax(shape); return; }
    }
    if (list) { if (token.kind == T_CLOSE) next_token(); else { syntax(shape); return; } }
    if (is_char(ESCAPED + '}')) next_token(); else { syntax(shape); return; }
    out->request = ASKED_CRITICAL;
    out->critical = function;
    out->columns = letters;
    out->asked_from = from;
    out->asked_to = consumed;
    for (int i = 0; i < letters; i++) partial_claim_add(out, left[i], CLAIM_EQ, NULL);
}

/* Analizza text come enunciato sulle funzioni di più variabili (vedi
 * PartialStatement e la grammatica in testa al capitolo) e lo mette in *out.
 * Ritorna 1 se riesce; altrimenti ritorna 0 e syntax_error dice perché. */
static int parse_partial_statement(const char *text, PartialStatement *out) {
    memset(out, 0, sizeof *out);
    int defined = starts_with_definition(text);
    syntax_error = NULL;
    cursor = text;
    next_token();
    partial_statement = out;

    /* Le definizioni, se l'enunciato comincia con una. */
    if (defined) {
        for (;;) {
            parse_definition(out);
            if (!is_char(',')) break;
            next_token();
        }
        if (is_command("implies") || is_command("Rightarrow") || is_command("Longrightarrow")) next_token();
        else syntax("after the definitions of the functions \\implies and the conclusion are needed");
    }

    /* La richiesta dei punti critici, che comincia con una graffa, oppure
     * le tesi. */
    if (is_char(ESCAPED + '{')) {
        parse_critical(out);
    } else {
        for (;;) {
            parse_partial_claim(out);
            if (!is_command("land") && !is_command("wedge")) break;
            next_token();
        }
    }
    if (token.kind != T_END) syntax("unexpected text after the statement");

    /* Da qui in poi ogni lettore torna quello di sempre, anche dopo un
     * errore. */
    partial_statement = NULL;
    return syntax_error == NULL;
}

/* =============================================================================
 * 37. INDICI: NOTAZIONE E ALBERO
 * ============================================================================
 *
 * Il calcolo tensoriale si scrive con gli indici: a_{i} è la componente i di
 * un vettore, T_{ij} quella di un tensore, e un'identità come
 *
 *     \varepsilon_{ijk}\varepsilon_{imn} = \delta_{jm}\delta_{kn} - \delta_{jn}\delta_{km}
 *
 * dice 81 uguaglianze insieme, una per ogni valore di j, k, m, n da 1 a 3,
 * ognuna con una somma su i che non è scritta. Questo capitolo legge quelle
 * identità e stabilisce che cosa dicono: quali indici sono liberi, quali
 * sommati, e in quante dimensioni. Il conto lo fa il capitolo 38 di main.c.
 *
 * La grammatica, dalla precedenza più bassa alla più alta:
 *
 *     enunciato := { \forall lettera { ',' lettera } \in valori }
 *                  ( '(' identità ')' | identità )
 *     valori    := \{ 1 ',' 2 ',' ... ',' d \} | \{ 0 ',' 1 ',' ... ',' d - 1 \}
 *     identità  := somma '=' somma
 *     somma     := ['-' | '+'] prodotto { ('+' | '-') prodotto }
 *     prodotto  := { \sum '_' '{' lettera '=' (0 | 1) '}' '^' numero } fattore { [\cdot] fattore }
 *     fattore   := numero | \frac '{' numero '}' '{' numero '}' | '(' somma ')' | simbolo
 *     simbolo   := (\delta | \varepsilon | \epsilon | lettera latina) { gruppo | '{' '}' }
 *     gruppo    := ('_' | '^') ( indice | '{' indice { indice } '}' )
 *     indice    := lettera | cifra, solo in basso
 *     lettera   := lettera latina | lettera greca diversa da \delta e da \varepsilon
 *
 * Le convenzioni che il lettore fissa. Sono scritte per esteso perché sono
 * il solo punto in cui un enunciato può essere letto in un senso diverso da
 * quello di chi lo ha scritto, e un'identità letta male viene poi decisa
 * bene: sarebbe un FALSO, o un DIMOSTRATO, dell'enunciato sbagliato.
 *
 *   37a. I simboli. \delta è la delta di Kronecker e ha due indici;
 *        \varepsilon (o \epsilon) è il simbolo di Levi-Civita, e ha tanti
 *        indici quante sono le dimensioni. Una lettera latina con degli
 *        indici è una componente di un tensore qualsiasi, e senza indici uno
 *        scalare qualsiasi: di loro l'enunciato non sa nulla, e vale per
 *        ogni scelta dei loro valori. Una lettera indica una cosa sola: deve
 *        avere ogni volta lo stesso numero di indici. In fisica a_{i} a_{i}
 *        = a^{2} sottintende che a sia la lunghezza del vettore a_{i}; qui
 *        sarebbero due grandezze indipendenti, e l'identità risulterebbe
 *        falsa. Per questo una lettera con due ranghi è rifiutata, e non
 *        letta in uno dei due modi.
 *
 *   37b. In alto o in basso. Gli indici sono cartesiani, in uno spazio
 *        euclideo: la posizione di un indice non cambia il valore della
 *        componente, e \delta^{i}_{j}, \delta_{ij}, \delta^{ij} sono la stessa
 *        cosa. È la convenzione degli esercizi di notazione a indici (i
 *        prodotti scalare e vettoriale in tre dimensioni). Non è quella
 *        della relatività, dove alzare un indice chiede la metrica: lì
 *        g_{ij} g^{jk} = \delta_{i}^{k} è vera perché g^{jk} è l'inversa di
 *        g_{ij}, mentre letta qui direbbe g_{ij} g_{jk} = \delta_{ik}, che è
 *        falsa. Perché quella lettura non possa avvenire, un tensore deve
 *        avere ogni volta gli indici nelle stesse posizioni: chi lo scrive
 *        sia con un indice in alto sia con lo stesso in basso sta usando una
 *        metrica, e l'enunciato è rifiutato. Lo stesso vale per
 *        \varepsilon: con gli indici in alto e con gli indici in basso
 *        differisce per il determinante della metrica (un segno, nello
 *        spaziotempo: \varepsilon^{ijkl}\varepsilon_{ijkl} vale 24 o -24), e
 *        scegliere quale sarebbe scegliere una metrica per chi scrive. Chi
 *        vuole le due posizioni dichiara la metrica tra le ipotesi (capitolo
 *        39). Gli indici di un tensore si leggono nell'ordine in cui sono
 *        scritti: T^{i}_{j} è la componente (i, j).
 *
 *   37c. La convenzione di Einstein. In un prodotto, una lettera che compare
 *        due volte come indice è sommata da 1 a d; una che compare una volta
 *        è libera, e l'enunciato vale per ogni suo valore. Una lettera che
 *        in un prodotto comparirebbe tre volte o più non ha significato:
 *        (a_{i} b_{i})(c_{i} d_{i}) si può intendere in un modo solo, ma
 *        a_{i} b_{i} c_{i} no, e per non scegliere si rifiutano tutti e
 *        due: basta rinominare l'indice sommato. "In un prodotto" vuol dire
 *        dopo aver svolto le parentesi: in \delta_{ij}(a_{j} + b_{j}) la j è
 *        sommata in tutti e due i prodotti che ne vengono. Gli addendi di
 *        una somma, e i due membri, devono avere gli stessi indici liberi.
 *        Come lo si controlla senza svolgere nulla è in index_scan().
 *
 *   37d. La dimensione. La dice l'enunciato, in uno di tre modi: con i
 *        quantificatori davanti, \forall i, j \in \{1, 2, 3\}, che nominano
 *        proprio gli indici liberi; con un simbolo di Levi-Civita, che ha
 *        tanti indici quante sono le dimensioni; con un segno di somma
 *        scritto, \sum_{i=1}^{3} \delta_{ii} = 3. Il segno di somma non
 *        aggiunge una somma: rende esplicita quella che la convenzione fa
 *        già, e per questo il suo indice deve comparire due volte nel
 *        prodotto che lo segue (la somma di un indice scritto una volta
 *        sola, \sum_{i=1}^{3} a_{i}, non è trattata). Senza nessuno dei tre
 *        (\delta_{ii} = 3) l'enunciato è rifiutato: è vero in tre dimensioni
 *        e falso nelle altre, e il lettore non indovina.
 *
 *        I valori degli indici sono d numeri di seguito: da 1 a d, oppure
 *        da 0 a d - 1, come nei libri di relatività. Da quale numero
 *        cominciano lo dice l'enunciato, scrivendolo: \forall \mu \in
 *        \{0, 1, 2, 3\}, \sum_{\mu=0}^{3}, o un'ipotesi del capitolo 39. Se
 *        nessuno lo dice cominciano da 1, e allora lo 0 scritto come indice
 *        è rifiutato. Dentro il programma i valori sono sempre da 1 a d: il
 *        lettore, finito l'enunciato, sposta di uno i numeri scritti come
 *        indici (index_shift()), e chi scrive un valore lo riporta
 *        all'origine dell'enunciato (IndexStatement.origin). Cambiare nome
 *        ai valori non cambia nessuna somma e nessuna uguaglianza: è la
 *        stessa identità.
 *
 *   37e. I numeri al posto degli indici, \varepsilon_{123} = 1, sono valori
 *        fissi, una cifra per indice. Solo in basso: a^{2} è più spesso un
 *        quadrato che la seconda componente, e le potenze qui non ci sono.
 *        Con una metrica dichiarata (capitolo 39) \varepsilon^{123} si può
 *        scrivere: accanto a \varepsilon, a \delta e alla metrica un numero
 *        in alto non può essere una potenza. Accanto a un tensore resta
 *        rifiutato anche lì; lo scrive solo il motore, nei valori che
 *        mostra (A^{1} B_{1}), che non contengono potenze e che rilegge con
 *        parse_index_values(). Fa eccezione un tensore che un'ipotesi dà
 *        con una tabella (39d): ha sempre due indici, non è mai uno scalare,
 *        e F^{01} può essere solo una sua componente.
 *
 *   37f. Gli indici greci. Una lettera greca fa da indice come una latina:
 *        F_{\mu\nu} F^{\mu\nu}. Il lettore la sostituisce con una lettera
 *        latina che nell'enunciato non compare (index_token_letter()), e da
 *        lì in poi il programma conosce solo lettere latine; la lettera
 *        greca torna quando si scrive un messaggio o un controesempio
 *        (index_label[]). Lettere greche diverse ricevono lettere latine
 *        diverse, e nessuna è già dell'enunciato: l'identità è la stessa,
 *        con un altro nome per gli indici. \delta e \varepsilon restano i
 *        simboli di questo linguaggio, e come indici non si usano. Per
 *        convenzione gli indici greci sono quelli dello spaziotempo, che i
 *        libri contano da 0 a 3 oppure da 1 a 4: con un indice greco
 *        l'enunciato deve dichiarare da dove cominciano i valori (37d).
 *
 * Ciò che resta fuori ha il suo motivo nel verdetto: le derivate (\partial,
 * \nabla, la virgola tra gli indici), i simboli di Christoffel, la notazione
 * con i vettori (\times, \mathbf), le potenze, le lettere greche come nomi
 * di tensori.
 */

/* Un insieme di lettere usate come indici: il bit di posto index_slot(c)
 * dice se la lettera c ne fa parte. Le lettere latine sono 52. */
typedef unsigned long long IndexSet;
#define INDEX_LETTERS 52

/* Ritorna il posto della lettera latina letter tra le INDEX_LETTERS: prima
 * le minuscole, poi le maiuscole. */
static int index_slot(int letter) { return islower(letter) ? letter - 'a' : 26 + letter - 'A'; }

/* Ritorna la lettera di posto slot: l'inversa di index_slot(). */
static int index_letter(int slot) { return slot < 26 ? 'a' + slot : 'A' + slot - 26; }

/* Ritorna il posto della prima lettera dell'insieme set, che non è vuoto. */
static int index_first_slot(IndexSet set) {
    int slot = 0;
    while (!(set >> slot & 1)) slot++;
    return slot;
}

/* Tipi di nodo di un'espressione con gli indici.
 *
 * Warning: se aggiungi un tipo, aggiungi il suo caso in index_scan() (37c)
 * e, in main.c, in index_value() (38c) e in index_cert() (38e); se è un
 * simbolo con gli indici, anche in index_is_leaf(), in index_leaf() (38a),
 * in index_positions() e in index_unfold() (capitolo 39). Il verificatore ha la
 * sua notazione e il suo lettore (capitolo 19 di checker.c): un tipo nuovo
 * va aggiunto anche lì, con la sua giustificazione. */
typedef enum {
    IX_NUM,      /* un numero razionale: number */
    IX_DELTA,    /* la delta di Kronecker: due indici */
    IX_EPSILON,  /* il simbolo di Levi-Civita: rank indici */
    IX_TENSOR,   /* una componente del tensore name: rank indici, anche zero */
    IX_METRIC,   /* la metrica dichiarata, com'è scritta (capitolo 39): due
                    indici, in basso, in alto o uno e uno */
    IX_LOWER,    /* la metrica con i due indici in basso, dopo lo svolgimento
                    (39c): c_i se i due indici coincidono, 0 altrimenti */
    IX_UPPER,    /* la sua inversa, con i due indici in alto: 1/c_i o 0 */
    IX_NEG,      /* -a */
    IX_ADD,      /* a + b */
    IX_SUB,      /* a - b */
    IX_MUL       /* a b */
} IndexKind;

/* Un nodo dell'albero di un'espressione con gli indici: una sotto-espressione
 * dell'identità. Sta nell'arena, come i suoi vettori.
 *
 * index[] e upper[] descrivono gli indici di un simbolo, nell'ordine in cui
 * sono scritti: una lettera vale il suo carattere (per una lettera greca,
 * quello della latina che la rappresenta, 37f), un numero vale sé stesso, e
 * i due casi non si confondono perché un numero è una cifra o al più 10 e
 * ogni lettera vale almeno 'A'. Mentre si legge il numero è la cifra
 * scritta; a enunciato finito è il valore da 1 a d (37d). I tre insiemi li
 * calcola index_scan() (37c). Gli ultimi tre campi
 * sono annotazioni lasciate dal motore (38b in main.c): il lettore li lascia
 * a zero. */
typedef struct IndexNode IndexNode;
struct IndexNode {
    IndexKind kind;
    IndexNode *a, *b;      /* i figli: IX_NEG ha solo a, le foglie nessuno */
    Frac number;           /* IX_NUM: il valore */
    int name;              /* IX_TENSOR: la lettera che lo nomina */
    int rank;              /* simboli: quanti indici */
    int *index;            /* simboli: gli indici */
    unsigned char *upper;  /* simboli: 1 per un indice scritto in alto */
    IndexSet free;         /* le lettere libere: compaiono una volta sola */
    IndexSet bound;        /* le lettere sommate nel nodo o più in basso */
    IndexSet here;         /* le lettere sommate proprio in questo nodo */
    IndexSet up;           /* con una metrica (39b): le lettere libere scritte in alto */
    IndexNode **factor;    /* motore: i fattori del prodotto che comincia qui */
    int factors;           /* motore: quanti sono */
    IndexSet sum;          /* motore: le lettere sommate in quel prodotto */
};

/* Un'identità con gli indici, letta e controllata: i due membri, la
 * dimensione, gli indici liberi (gli stessi nei due membri) e, per ogni
 * lettera, il rango del tensore che nomina: rank[index_slot(c)] è il numero
 * dei suoi indici, o -1 se c non è il nome di un tensore. Con delle ipotesi
 * porta anche ciò che il capitolo 39 ha letto e svolto.
 *
 * Negli alberi i valori degli indici vanno sempre da 1 a dimension; origin
 * è il numero da cui cominciano nell'enunciato, 0 o 1 (37d): un valore v
 * degli alberi vi è scritto v + origin - 1. label[index_slot(c)] è come
 * l'enunciato scrive l'indice che gli alberi chiamano c: la lettera stessa,
 * o il comando della lettera greca che c rappresenta (37f). */
typedef struct {
    IndexNode *left, *right;
    int dimension;
    int origin;
    IndexSet free;
    int rank[INDEX_LETTERS];
    char label[INDEX_LETTERS][12];

    /* 39d. Le componenti dei tensori che un'ipotesi dà con una tabella o
     * con un elenco: given[index_slot(c)] è NULL se c non è uno di loro,
     * altrimenti punta ai suoi dimension elevato a rank elementi, nell'arena,
     * con il primo indice che varia per ultimo (per righe, in una tabella).
     * Ogni elemento è un albero senza lettere tra gli indici e senza tensori
     * dati: un polinomio nelle componenti dei tensori qualsiasi. */
    IndexNode **given[INDEX_LETTERS];

    /* Solo con una metrica dichiarata (capitolo 39); altrimenti metric è
     * NULL e gli altri campi non contano. left e right sono allora
     * l'identità svolta, senza più indici in alto e in basso, e
     * written_left e written_right quella scritta. */
    IndexNode *written_left, *written_right;
    const Frac *metric;         /* i dimension numeri c_i della diagonale di g_{ij}, tutti diversi da zero;
                                   se metric_top non è NULL dice solo che una metrica c'è */
    IndexNode **metric_top;     /* 39f. Se un elemento della diagonale è una funzione delle coordinate: per ogni
                                   elemento di g_{ij} l'albero del numeratore e, in metric_bottom, quello del
                                   denominatore, fatti di numeri e di lettere senza indici; altrimenti NULL */
    IndexNode **metric_bottom;
    Frac epsilon;               /* quanto vale \varepsilon con gli indici 1, 2, ..., d in ordine, se un'ipotesi
                                   lo dichiara: c'è sempre quando \varepsilon compare nell'identità */
    int epsilon_upper;          /* 1 se quel valore è dichiarato con gli indici in alto */
    const unsigned char *reference[INDEX_LETTERS];  /* per ogni lettera di tensore, dove stanno i suoi
                                                       indici nella prima occorrenza (1 = in alto), o NULL */
} IndexStatement;

/* Ciò che il lettore annota mentre legge un'identità, per i controlli di
 * 37a, 37b, 37d e 37e, che riguardano l'enunciato intero. */
static IndexNode *index_first[INDEX_LETTERS];  /* la prima occorrenza del tensore di ogni lettera, o NULL */
static const IndexNode *index_first_epsilon;   /* la prima occorrenza di \varepsilon, o NULL */
static IndexSet index_names;                   /* le lettere che nominano un tensore */
static IndexSet index_used;                    /* le lettere usate come indici */
static int index_epsilon;                      /* quanti indici ha il simbolo di Levi-Civita; 0 se non compare */
static int index_top;                          /* il più grande numero scritto come indice; 0 se non ce ne sono */
static int index_zero;                         /* 1 se tra gli indici è scritto lo 0 */
static int index_summed;                       /* quanti valori percorrono i segni di somma scritti; 0 se non ce ne sono */
static int index_low;                          /* 37d: il numero da cui cominciano i valori degli indici, 0 o 1,
                                                  se una dichiarazione lo dice; altrimenti -1 */
static int index_greek;                        /* 37f: 1 se tra gli indici c'è una lettera greca */
static int index_metric_slot = -1;             /* il posto della lettera che un'ipotesi ha dichiarato metrica
                                                  (capitolo 39), o -1: senza metrica vale il capitolo 37 */
static IndexSet index_given_names;             /* le lettere dei tensori che un'ipotesi dà per componenti (39d) */
static IndexNode **index_given[INDEX_LETTERS]; /* i loro elementi (IndexStatement.given), o NULL */
static int index_engine_text;                  /* 1 mentre si rilegge un testo scritto dal motore
                                                  (parse_index_values()): lì un numero in alto è un indice,
                                                  perché il motore non scrive potenze */
static int index_in_metric;                    /* 39f: 1 mentre si legge un elemento della diagonale della
                                                  metrica: lì una lettera è uno scalare senza indici, e un
                                                  numero in alto è un esponente */

/* 37f. Le lettere greche lette come indici. index_taken sono le lettere
 * latine che non possono rappresentarne una: quelle scritte nell'enunciato
 * e quelle già assegnate. index_alias[i] è la lettera latina che sta per
 * greek_letters[i] (capitolo 17), o 0 se quella non è ancora comparsa.
 * index_label[s] è come si scrive l'indice di posto s in un messaggio: la
 * lettera stessa, o il comando della lettera greca che rappresenta. */
static IndexSet index_taken;
static int index_alias[sizeof greek_letters / sizeof *greek_letters];
static char index_label[INDEX_LETTERS][12];

/* 37d. Un segno di somma scritto davanti a un prodotto, \sum_{i=1}^{3}: la
 * lettera, come posto, e il prodotto che lo segue, in cui la convenzione
 * deve già sommarla. Gli elementi stanno nell'arena, in una lista. */
typedef struct IndexSum IndexSum;
struct IndexSum {
    int slot;
    const IndexNode *term;
    IndexSum *next;
};
static IndexSum *index_sums;

/* Il testo di un errore che nomina una lettera o un numero. Vale fino alla
 * lettura dell'identità successiva. */
static char index_message[320];

/* Annota come errore di sintassi un messaggio composto con la sintassi di
 * printf, se è il primo errore. */
static void index_complain(const char *format, ...) {
    /* Il primo errore resta: può essere proprio il testo in index_message. */
    if (syntax_error) return;
    va_list arguments;
    va_start(arguments, format);
    vsnprintf(index_message, sizeof index_message, format, arguments);
    va_end(arguments);
    syntax(index_message);
}

/* Annota perché il token corrente non può stare dove si trova: ciò che il
 * capitolo non tratta ha un motivo suo, il resto è un errore di scrittura. */
static void index_unexpected(void) {
    static const char *const derivative[] = {"partial", "nabla"}, *const vector[] = {"times", "mathbf", "vec", "boldsymbol", "bm", "hat"};
    static const char *const relation[] = {"neq", "ne", "le", "leq", "ge", "geq", "approx", "equiv"};
    if (token.kind == T_END) { syntax("the identity with indices is incomplete"); return; }
    for (size_t i = 0; i < sizeof derivative / sizeof *derivative; i++)
        if (is_command(derivative[i])) { syntax("derivatives (\\partial, \\nabla) are not yet handled in identities with indices"); return; }
    for (size_t i = 0; i < sizeof vector / sizeof *vector; i++)
        if (is_command(vector[i])) { syntax("the notation with vectors (\\times, \\mathbf) is not handled: the identity must be written with indices"); return; }
    for (size_t i = 0; i < sizeof relation / sizeof *relation; i++)
        if (is_command(relation[i])) { syntax("an identity with indices is an equality: other relations are not handled"); return; }
    if (is_command("Gamma")) { syntax("Christoffel symbols need a metric: they are not yet handled"); return; }
    if (is_command("sum")) { syntax("a summation sign over an index must be written in front of its whole product"); return; }
    if (is_char('^')) { syntax("a power is not handled in identities with indices: write the product, with a different summed index in each factor"); return; }
    if (is_char('<') || is_char('>')) { syntax("an identity with indices is an equality: other relations are not handled"); return; }
    for (size_t i = 0; i < sizeof greek_letters / sizeof *greek_letters; i++)
        if (is_command(greek_letters[i])) { syntax("Greek letters, as names of tensors or scalars, are not yet handled in identities with indices"); return; }
    syntax(token.kind == T_COMMAND ? "LaTeX command not supported in an identity with indices" : "unexpected symbol in an identity with indices");
}

/* 37f. Se il token corrente è una lettera che può fare da indice, ritorna la
 * lettera latina con cui il programma la conosce: sé stessa, o quella che
 * sta per una lettera greca, scelta la prima volta tra le lettere che
 * l'enunciato non usa. Altrimenti ritorna 0. Non supera il token. Se le
 * lettere latine sono finite annota l'errore. */
static int index_token_letter(void) {
    if (token.kind == T_LETTER) return token.ch;
    for (size_t i = 0; i < sizeof greek_letters / sizeof *greek_letters; i++) {
        if (!is_command(greek_letters[i]) || strcmp(greek_letters[i], "delta") == 0) continue;
        if (!index_alias[i]) {
            IndexSet spare = ~index_taken & ((1ULL << INDEX_LETTERS) - 1);
            if (!spare) { syntax("too many indices: there are not enough Latin letters left to represent the Greek ones"); return 0; }
            int slot = index_first_slot(spare);
            index_taken |= 1ULL << slot;
            index_alias[i] = index_letter(slot);
            snprintf(index_label[slot], sizeof index_label[slot], "\\%s", greek_letters[i]);
        }
        index_greek = 1;
        return index_alias[i];
    }
    return 0;
}

/* 37d. Annota che una dichiarazione fa cominciare da first i valori degli
 * indici: da 0 o da 1, e tutte le dichiarazioni devono dire lo stesso. */
static void index_range(long long first) {
    if (first != 0 && first != 1) syntax("index values start from 1, or from 0");
    else if (index_low >= 0 && index_low != first) syntax("index values are declared in two ways that disagree: starting from 0 and starting from 1");
    else index_low = (int)first;
}

/* Ritorna un nodo nuovo di tipo kind con i figli a e b e gli altri campi a
 * zero. Se l'arena è piena ritorna un nodo di riserva: l'errore è già in
 * `failure`, e chi legge non deve controllare ogni allocazione. */
static IndexNode *index_new(IndexKind kind, IndexNode *a, IndexNode *b) {
    static IndexNode spare;
    IndexNode *node = arena_alloc(sizeof *node);
    if (!node) node = &spare;
    memset(node, 0, sizeof *node);
    node->kind = kind;
    node->a = a;
    node->b = b;
    return node;
}

/* Ritorna 1 se node è un simbolo con gli indici: una foglia che non è un
 * numero. */
static int index_is_leaf(const IndexNode *node) {
    return node->kind == IX_DELTA || node->kind == IX_EPSILON || node->kind == IX_TENSOR || node->kind == IX_METRIC ||
           node->kind == IX_LOWER || node->kind == IX_UPPER;
}

/* Ritorna 1 se node è il numero 0 scritto da solo. In un'identità sta per il
 * tensore nullo, \varepsilon_{ijk} a_{j} a_{k} = 0: vale zero in ogni
 * punto, e ha gli indici liberi che ha l'altro membro, o l'altro addendo
 * (37c). */
static int index_is_zero(const IndexNode *node) { return node->kind == IX_NUM && frac_is_zero(node->number); }

/* Legge i gruppi di indici che seguono un simbolo, in basso e in alto, e li
 * mette in leaf nell'ordine in cui sono scritti. Tra due gruppi è ammessa la
 * coppia di graffe vuote con cui si tengono distanti, T^{i}{}_{j}. Un
 * simbolo senza gruppi ha rango zero. */
static void index_groups(IndexNode *leaf) {
    /* Gli indici letti finora. Non possono essere più dei caratteri
     * dell'enunciato, e un enunciato più lungo di MAX_FORMULA non arriva
     * qui (prove_core()): se arrivasse, l'errore lo direbbe. */
    static int entry[MAX_FORMULA];
    static unsigned char above[MAX_FORMULA];
    int count = 0;
    for (;;) {
        /* Le graffe vuote. Una graffa aperta che non si chiude subito non è
         * di questo simbolo: si torna indietro e la vede chi viene dopo. */
        if (is_char('{')) {
            ParserState before = parser_save();
            next_token();
            if (!is_char('}')) { parser_restore(before); break; }
            next_token();
            continue;
        }
        if (!is_char('_') && !is_char('^')) break;
        int upper = is_char('^');
        next_token();
        int braces = is_char('{');
        if (braces) next_token();

        /* Un indice solo, oppure tutti quelli tra le graffe. */
        do {
            int letter = index_token_letter();
            if (letter) {
                if (count == MAX_FORMULA) { syntax("too many indices"); return; }
                index_used |= 1ULL << index_slot(letter);
                entry[count] = letter;
                above[count++] = (unsigned char)upper;
            } else if (token.kind == T_NUM) {
                /* 37e. Una cifra per indice, solo in basso: in alto accanto
                 * a un tensore può essere una potenza, e senza metrica
                 * anche accanto a un simbolo. Nei valori che il motore ha
                 * scritto è un indice, e così accanto a un tensore dato con
                 * una tabella, che ha sempre due indici. Senza graffe un
                 * pedice è un solo token, come in TeX: a_12 è a_{1} seguito
                 * da 2, e non lo si legge in nessuno dei due modi. */
                int table = leaf->kind == IX_TENSOR && (index_given_names >> index_slot(leaf->name) & 1) && index_first[index_slot(leaf->name)]->rank == 2;
                if (upper && !index_engine_text && !table && (index_metric_slot < 0 || leaf->kind == IX_TENSOR)) {
                    syntax("a number in the upper position may be a power: numeric indices are written in the lower position, and powers are not handled");
                    return;
                }
                if (!braces && token.digits > 1) { syntax("several numeric indices must be written in braces, as \\varepsilon_{123}"); return; }
                for (int k = 0; k < token.digits; k++) {
                    /* Se lo 0 e il numero più grande sono tra i valori
                     * degli indici lo si sa a enunciato finito (37d). */
                    int digit = token.start[k] - '0';
                    if (count == MAX_FORMULA) { syntax("too many indices"); return; }
                    if (digit == 0) index_zero = 1;
                    if (digit > index_top) index_top = digit;
                    entry[count] = digit;
                    above[count++] = (unsigned char)upper;
                }
            } else if (is_char(',') || is_char(';')) {
                syntax("a comma or a semicolon between indices denotes a derivative: it is not yet handled");
                return;
            } else if (is_command("delta") || is_command("varepsilon") || is_command("epsilon")) {
                syntax("\\delta and \\varepsilon are symbols of this language: they are not used as indices, and the index is given another letter");
                return;
            } else if (!syntax_error) {
                syntax("only letters and digits are allowed among the indices");
                return;
            }
            next_token();
        } while (braces && !is_char('}') && !syntax_error);
        if (braces) expect_char('}', "the brace closing the indices is missing");
        if (syntax_error) return;
    }

    /* Gli indici letti, in due vettori lunghi quanto serve. */
    leaf->index = arena_alloc(sizeof *leaf->index * (size_t)(count + 1));
    leaf->upper = arena_alloc(sizeof *leaf->upper * (size_t)(count + 1));
    if (!leaf->index || !leaf->upper) return;
    memcpy(leaf->index, entry, sizeof *entry * (size_t)count);
    memcpy(leaf->upper, above, sizeof *above * (size_t)count);
    leaf->rank = count;
}

/* 37a, 37b. Annota la componente leaf del tensore che la sua lettera nomina,
 * e controlla che sia scritta come la prima volta: con lo stesso numero di
 * indici, nelle stesse posizioni. */
static void index_declare(IndexNode *leaf) {
    int slot = index_slot(leaf->name);
    const IndexNode *first = index_first[slot];
    index_names |= 1ULL << slot;
    if (!first) { index_first[slot] = leaf; return; }
    if (first->rank != leaf->rank) {
        index_complain("the letter %c appears with %d and with %d indices: it is not known whether it is the same quantity", leaf->name, first->rank, leaf->rank);
        return;
    }
    if (index_metric_slot < 0 && memcmp(first->upper, leaf->upper, (size_t)leaf->rank) != 0)
        index_complain("the tensor %c appears with indices in different positions, upper and lower: to pass from one to the other a metric is needed, "
                       "which must be declared among the hypotheses, g_{ij} = \\operatorname{diag}(c_1, ..., c_d) \\implies ...", leaf->name);
}

/* Ritorna 1 se il token corrente può cominciare un fattore. */
static int index_starts_factor(void) {
    return token.kind == T_NUM || token.kind == T_LETTER || token.kind == T_OPEN || is_command("delta") || is_command("varepsilon") ||
           is_command("epsilon") || is_command("frac") || is_command("dfrac") || is_command("tfrac");
}

/* Ritorna 1 se il token corrente comincia un numero senza segno. */
static int index_starts_number(void) {
    return token.kind == T_NUM || is_command("frac") || is_command("dfrac") || is_command("tfrac");
}

/* Legge un numero senza segno, un intero o una frazione di due interi, e lo
 * mette in *out. Il token corrente lo comincia (index_starts_number()). */
static void index_number(Frac *out) {
    long long part[2] = {0, 1};
    if (token.kind == T_NUM) {
        part[0] = token.value;
        next_token();
    } else {
        next_token();
        for (int k = 0; k < 2 && !syntax_error; k++) {
            expect_char('{', "after \\frac two numbers in braces are needed");
            if (!syntax_error && token.kind != T_NUM) syntax("in an identity with indices a fraction has two integers as terms");
            if (syntax_error) return;
            part[k] = token.value;
            next_token();
            expect_char('}', "after \\frac two numbers in braces are needed");
        }
        if (syntax_error) return;
        if (part[1] == 0) { syntax("fraction with zero denominator"); return; }
    }
    *out = frac_make(part[0], part[1]);
}

static IndexNode *index_sum(void);

/* 39f. Legge un esponente, in un elemento della diagonale della metrica: il
 * token corrente è '^'. Ritorna base moltiplicata per sé stessa quante volte
 * dice l'esponente, un intero da 1 a 16: il prodotto ripetuto è ciò che il
 * resto del programma conosce, e i suoi fattori sono lo stesso nodo. */
static IndexNode *index_power(IndexNode *base) {
    static const char *const form = "in the diagonal of the metric an exponent is an integer from 1 to 16, as r^{2}";
    next_token();
    int braces = is_char('{');
    if (braces) next_token();
    if (token.kind != T_NUM || token.value < 1 || token.value > 16 || (!braces && token.digits > 1)) { syntax(form); return base; }
    int times = (int)token.value;
    next_token();
    if (braces) expect_char('}', form);
    IndexNode *power = base;
    for (int k = 1; k < times; k++) power = index_new(IX_MUL, power, base);
    return power;
}

/* fattore := numero | \frac{numero}{numero} | '(' somma ')' | simbolo */
static IndexNode *index_factor(void) {
    IndexNode *node = index_new(IX_NUM, NULL, NULL);
    node->number = frac_int(0);

    /* Un numero intero, o una frazione di due interi. */
    if (index_starts_number()) {
        index_number(&node->number);
        return node;
    }

    /* Una somma tra parentesi. Una potenza dopo la parentesi non c'è: il
     * quadrato di a_{i} b_{i} avrebbe la i quattro volte (37c). */
    if (token.kind == T_OPEN) {
        next_token();
        node = index_sum();
        if (syntax_error) return node;
        if (token.kind != T_CLOSE) {
            if (is_char('=') || token.kind == T_END) syntax("the closing parenthesis is missing");
            else index_unexpected();
            return node;
        }
        next_token();
        if (is_char('^') && index_in_metric) node = index_power(node);
        else if (is_char('^')) index_unexpected();
        return node;
    }

    /* Un simbolo con i suoi indici (37a). */
    int delta = is_command("delta"), epsilon = is_command("varepsilon") || is_command("epsilon");
    if (!delta && !epsilon && token.kind != T_LETTER) { index_unexpected(); return node; }
    node->kind = delta ? IX_DELTA : epsilon ? IX_EPSILON : IX_TENSOR;
    node->name = token.kind == T_LETTER ? token.ch : 0;
    if (node->kind == IX_TENSOR && index_slot(node->name) == index_metric_slot) node->kind = IX_METRIC;
    next_token();
    if (index_in_metric && node->kind == IX_TENSOR) {
        /* 39f. Una lettera di un elemento della metrica: uno scalare, senza
         * indici da leggere; ciò che la segue in alto è un esponente. */
        node->index = arena_alloc(sizeof *node->index);
        node->upper = arena_alloc(sizeof *node->upper);
        if (!node->index || !node->upper) return node;
        index_declare(node);
        return is_char('^') && !syntax_error ? index_power(node) : node;
    }
    index_groups(node);
    if (syntax_error || failure) return node;
    if (delta && node->rank != 2) { syntax("the Kronecker delta has two indices"); return node; }
    if (node->kind == IX_METRIC && node->rank != 2) { syntax("the declared metric has two indices"); return node; }
    if (epsilon) {
        if (node->rank < 2) { syntax("the Levi-Civita symbol has as many indices as there are dimensions, at least two"); return node; }
        if (index_epsilon && index_epsilon != node->rank) {
            index_complain("two Levi-Civita symbols have %d and %d indices: the dimension is only one", index_epsilon, node->rank);
            return node;
        }
        index_epsilon = node->rank;

        /* 37b. Senza una metrica \varepsilon ha ogni volta gli indici nelle
         * stesse posizioni, come un tensore qualsiasi. */
        if (index_metric_slot < 0 && index_first_epsilon && memcmp(index_first_epsilon->upper, node->upper, (size_t)node->rank) != 0) {
            syntax("\\varepsilon appears with indices in different positions, upper and lower: the two values differ by the determinant of the "
                   "metric, which must be declared among the hypotheses together with the value of \\varepsilon with the indices in order, g_{ij} = "
                   "\\operatorname{diag}(c_1, ..., c_d) \\land \\varepsilon_{12...d} = 1 \\implies ...");
            return node;
        }
        if (!index_first_epsilon) index_first_epsilon = node;
    }
    if (node->kind == IX_TENSOR) index_declare(node);
    return node;
}

/* 37d. Legge un segno di somma, \sum_{i=1}^{3}, e ne ritorna l'elemento, con
 * la lettera e senza ancora il prodotto; NULL dopo un errore. La somma
 * comincia da 1, o da 0, e arriva a un numero scritto: dice così da dove
 * cominciano i valori degli indici e quanti sono, cioè la dimensione. */
static IndexSum *index_sum_sign(void) {
    static const char *const form = "a summation sign over an index is written \\sum_{i=1}^{3}";
    next_token();
    expect_char('_', form);
    expect_char('{', form);
    int letter = syntax_error ? 0 : index_token_letter();
    if (!letter) syntax(form);
    if (syntax_error) return NULL;
    int slot = index_slot(letter);
    index_used |= 1ULL << slot;
    next_token();
    expect_char('=', form);
    if (!syntax_error && (token.kind != T_NUM || token.value > 1)) syntax("a sum over an index starts from 1, or from 0");
    if (syntax_error) return NULL;
    int first = (int)token.value;
    index_range(first);
    next_token();
    expect_char('}', form);
    expect_char('^', form);
    int braces = is_char('{');
    if (braces) next_token();
    if (!syntax_error && (token.kind != T_NUM || token.value < 1 || token.value > INT_MAX || (!braces && token.digits > 1))) syntax(form);
    if (syntax_error) return NULL;
    int count = (int)token.value - first + 1;
    next_token();
    if (braces) expect_char('}', form);
    if (syntax_error) return NULL;
    if (index_summed && index_summed != count) { syntax("two summation signs go up to different numbers: the dimension is only one"); return NULL; }
    index_summed = count;
    IndexSum *sum = arena_alloc(sizeof *sum);
    if (!sum) return NULL;
    sum->slot = slot;
    sum->term = NULL;
    sum->next = NULL;
    return sum;
}

/* prodotto := { \sum_{i=1}^{d} } fattore { [\cdot] fattore } */
static IndexNode *index_term(void) {
    /* I segni di somma davanti al prodotto: riguardano tutto il prodotto,
     * che ancora non c'è. */
    IndexSum *signs = NULL;
    while (is_command("sum") && !syntax_error) {
        IndexSum *sign = index_sum_sign();
        if (!sign) break;
        sign->next = signs;
        signs = sign;
    }
    IndexNode *left = index_factor();
    while (!syntax_error) {
        if (is_command("cdot")) {
            next_token();
            if (!index_starts_factor()) { index_unexpected(); break; }
        } else if (!index_starts_factor()) {
            break;
        }
        left = index_new(IX_MUL, left, index_factor());
    }

    /* Ora i segni di somma hanno il loro prodotto, e passano all'elenco
     * dell'enunciato. */
    while (signs) {
        IndexSum *next = signs->next;
        signs->term = left;
        signs->next = index_sums;
        index_sums = signs;
        signs = next;
    }
    return left;
}

/* somma := ['-' | '+'] prodotto { ('+' | '-') prodotto } */
static IndexNode *index_sum(void) {
    int negative = is_char('-');
    if (negative || is_char('+')) next_token();
    IndexNode *left = index_term();
    if (negative) left = index_new(IX_NEG, left, NULL);
    while ((is_char('+') || is_char('-')) && !syntax_error) {
        int minus = is_char('-');
        next_token();
        left = index_new(minus ? IX_SUB : IX_ADD, left, index_term());
    }
    return left;
}

/* identità := somma '=' somma. Mette i due membri in *out. */
static void index_identity(IndexStatement *out) {
    out->left = index_sum();
    if (syntax_error) return;
    if (!is_char('=')) { index_unexpected(); return; }
    next_token();
    out->right = index_sum();
}

/* 37d. Legge l'insieme dei valori degli indici, che comincia al token
 * corrente: \{1, 2, 3\} oppure \{0, 1, 2, 3\}, numeri di seguito a partire
 * da 1 o da 0. Annota da dove cominciano (index_range()) e ritorna quanti
 * sono; 0 dopo un errore. */
static int index_values(void) {
    static const char *const form = "the index values are written out in full and in order, starting from 1 or from 0: \\{1, 2, 3\\}";
    if (!is_char(ESCAPED + '{')) { syntax(form); return 0; }
    long long first = 0;
    int count = 0;
    do {
        next_token();
        if (token.kind != T_NUM || (count ? token.value != first + count : token.value > 1)) { syntax(form); return 0; }
        if (!count) first = token.value;
        count++;
        next_token();
    } while (is_char(','));
    if (!is_char(ESCAPED + '}')) { syntax(form); return 0; }
    next_token();
    index_range(first);
    return syntax_error ? 0 : count;
}

/* 37d. Legge i quantificatori davanti all'identità, se ci sono:
 * \forall i, j \in \{1, 2, 3\}, anche più di uno di seguito. Aggiunge a
 * *declared gli indici che nominano e ritorna la dimensione che dichiarano,
 * cioè quanti numeri elenca l'insieme (index_values()), o 0 se non ci sono
 * quantificatori. */
static int index_prefix(IndexSet *declared) {
    int dimension = 0;
    while (is_command("forall") && !syntax_error) {
        /* Le lettere, separate da virgole. */
        do {
            next_token();
            int letter = index_token_letter();
            if (!letter) { syntax("after \\forall the free indices are needed: letters separated by commas"); return 0; }
            *declared |= 1ULL << index_slot(letter);
            next_token();
        } while (is_char(','));
        if (!is_command("in")) { syntax("after the quantified indices \\in and the set of their values are needed, \\{1, 2, 3\\}"); return 0; }
        next_token();
        int count = index_values();
        if (!count) return 0;
        if (dimension && dimension != count) { syntax("the quantified indices range over different sets: the dimension is only one"); return 0; }
        dimension = count;
    }
    return dimension;
}

/* 37c. Calcola in ogni nodo del sottoalbero node gli indici liberi (free),
 * quelli sommati dentro (bound) e quelli sommati proprio lì (here), e
 * controlla la convenzione di Einstein. Un errore è annotato con syntax().
 *
 * La convenzione riguarda i prodotti che si ottengono svolgendo le
 * parentesi: in ognuno una lettera compare una volta (libera), due volte
 * (sommata) o mai. Svolgere non serve, perché le tre regole che seguono
 * dicono la stessa cosa nodo per nodo.
 *
 *   - Un simbolo: una lettera scritta due volte tra i suoi indici è sommata
 *     lì (\delta_{ii}); tre volte è un errore.
 *   - Un prodotto a b: una lettera libera in tutti e due i fattori compare
 *     due volte, ed è sommata qui; una libera in uno solo resta libera. Una
 *     lettera già sommata dentro un fattore non può comparire nell'altro,
 *     né libera né sommata: in qualche prodotto svolto comparirebbe tre o
 *     quattro volte. (È esatto, non solo prudente: se la lettera è sommata
 *     in un addendo di a e compare in un addendo di b, il prodotto di quei
 *     due addendi è tra quelli svolti.)
 *   - Una somma a + b: i due addendi hanno gli stessi indici liberi. Le
 *     lettere sommate dentro l'uno e dentro l'altro possono coincidere: sono
 *     due somme diverse. Il numero 0 scritto da solo fa eccezione: sta per
 *     il tensore nullo, e ha gli indici liberi dell'altro addendo
 *     (index_is_zero()).
 *
 * Con queste regole ogni lettera sommata lo è in un nodo solo lungo ogni
 * prodotto svolto, il più basso che contiene le sue due occorrenze: è lì che
 * chi calcola fa la somma, e per la proprietà distributiva il risultato è
 * quello dei prodotti svolti. */
static void index_scan(IndexNode *node) {
    if (syntax_error || node->kind == IX_NUM) return;
    if (index_is_leaf(node)) {
        IndexSet once = 0, twice = 0;
        for (int i = 0; i < node->rank; i++) {
            if (node->index[i] < 'A') continue;
            IndexSet bit = 1ULL << index_slot(node->index[i]);
            if (twice & bit) { index_complain("the index %c appears more than twice in the same symbol", node->index[i]); return; }
            twice |= once & bit;
            once |= bit;
        }
        node->free = once & ~twice;
        node->here = node->bound = twice;
        return;
    }
    index_scan(node->a);
    if (node->b) index_scan(node->b);
    if (syntax_error) return;
    const IndexNode *a = node->a, *b = node->b;
    if (node->kind == IX_NEG) {
        node->free = a->free;
        node->bound = a->bound;
    } else if (node->kind == IX_MUL) {
        IndexSet clash = (a->bound & (b->free | b->bound)) | (b->bound & a->free);
        if (clash) {
            index_complain("the index %s appears more than twice in a product: an index repeated twice is summed, three have no meaning; rename the "
                           "summed index", index_label[index_first_slot(clash)]);
            return;
        }
        node->here = a->free & b->free;
        node->free = a->free ^ b->free;
        node->bound = a->bound | b->bound | node->here;
    } else {
        if (!index_is_zero(a) && !index_is_zero(b) && a->free != b->free) {
            index_complain("two summands of a sum have different free indices: the index %s is free in only one of the two",
                           index_label[index_first_slot(a->free ^ b->free)]);
            return;
        }
        node->free = index_is_zero(a) ? b->free : a->free;
        node->bound = a->bound | b->bound;
    }
}

/* 37d. Aggiunge by a ogni numero scritto come indice nel sottoalbero node,
 * che può essere NULL: porta i valori dall'origine dell'enunciato a quella
 * del programma, dove vanno da 1 a d. Ogni albero va spostato una volta
 * sola. */
static void index_shift(IndexNode *node, int by) {
    if (!node || !by) return;
    for (int i = 0; i < node->rank; i++)
        if (node->index[i] < 'A') node->index[i] += by;
    index_shift(node->a, by);
    index_shift(node->b, by);
}

/* Prepara il lettore per un enunciato nuovo scritto in formula: azzera ciò
 * che il capitolo annota mentre legge e si porta sul primo token. */
static void index_begin(const char *formula) {
    memset(index_first, 0, sizeof index_first);
    memset(index_given, 0, sizeof index_given);
    memset(index_alias, 0, sizeof index_alias);
    index_first_epsilon = NULL;
    index_names = index_used = index_given_names = 0;
    index_epsilon = index_top = index_zero = index_summed = index_greek = 0;
    index_low = -1;
    index_sums = NULL;
    index_metric_slot = -1;
    index_engine_text = index_in_metric = 0;

    /* 37f. Le lettere latine scritte nell'enunciato, che non possono
     * rappresentare una lettera greca: tutte quelle del testo, tranne i nomi
     * dei comandi. Si guardano i caratteri e non i token, perché l'elenco
     * deve essere completo anche se la lettura si fermerà a metà. Sono di
     * più di quelle che fanno da indice o da nome (ci sono le lettere di
     * {diag} e di {pmatrix}): ne restano comunque abbastanza. */
    index_taken = 0;
    for (const char *p = formula; *p; p++) {
        if (*p == '\\') {
            if (!*++p) break;
            while (isalpha((unsigned char)p[0]) && isalpha((unsigned char)p[1])) p++;
        } else if ((*p >= 'a' && *p <= 'z') || (*p >= 'A' && *p <= 'Z')) {
            index_taken |= 1ULL << index_slot(*p);
        }
    }
    for (int slot = 0; slot < INDEX_LETTERS; slot++) snprintf(index_label[slot], sizeof index_label[slot], "%c", index_letter(slot));
    syntax_error = NULL;
    cursor = formula;
    next_token();
}

/* Legge l'identità con gli indici che comincia al token corrente, con i suoi
 * quantificatori, fino alla fine del testo, e la mette in *out con la
 * dimensione, l'origine dei valori, gli indici liberi e i ranghi dei
 * tensori. dimension, se non è zero, è la dimensione già nota a chi chiama
 * (il motore, che rilegge i valori che ha scritto, o il capitolo 39, che
 * l'ha letta dalle ipotesi): vale quando l'identità non ne dichiara una, e
 * deve coincidere con quella dichiarata. Ritorna 1 se riesce; altrimenti 0,
 * con il motivo in syntax_error o in failure.
 *
 * Chi chiama ha già preparato il lettore (index_begin()) e l'arena, dove
 * stanno i nodi; se sa da dove cominciano i valori degli indici lo ha già
 * detto con index_range(). I numeri scritti come indici nei due membri
 * escono portati ai valori da 1 a d (37d). */
static int index_statement_body(int dimension, IndexStatement *out) {
    memset(out, 0, sizeof *out);

    /* I quantificatori, poi l'identità. Dopo i quantificatori può stare
     * tutta tra parentesi: si prova quella lettura, e se non torna (la
     * parentesi apriva solo il primo fattore) si ricomincia da lì senza. */
    static char first_message[sizeof index_message];
    const char *first_error = NULL, *first_where = NULL;
    IndexSet declared = 0;
    int listed = index_prefix(&declared);
    if (listed && token.kind == T_OPEN) {
        ParserState before = parser_save();
        next_token();
        index_identity(out);
        int wrapped = !syntax_error && token.kind == T_CLOSE;
        if (wrapped) {
            next_token();
            wrapped = token.kind == T_END;
        }
        if (!wrapped) {
            /* L'errore del primo tentativo si tiene da parte, in un testo
             * suo: il secondo può riscrivere index_message. I segni di somma
             * del tentativo abbandonato riguardano nodi che non verranno
             * usati. */
            if (syntax_error) {
                snprintf(first_message, sizeof first_message, "%s", syntax_error);
                first_error = first_message;
                first_where = syntax_where;
            }
            parser_restore(before);
            index_sums = NULL;
            index_identity(out);
        }
    } else if (!syntax_error) {
        index_identity(out);
    }
    if (!syntax_error && token.kind != T_END) {
        if (is_char('=')) syntax("in an identity with indices there is a single = sign");
        else index_unexpected();
    }

    /* Tra due letture fallite, l'errore più preciso è quello della lettura
     * arrivata più avanti: con tutta l'identità tra parentesi la seconda si
     * ferma al segno =, e direbbe solo che manca una parentesi. */
    if (syntax_error && first_error && first_where >= syntax_where) syntax_error = first_error;
    if (syntax_error || failure) return 0;

    /* 37c. Gli indici liberi e quelli sommati; i due membri devono avere gli
     * stessi indici liberi, e i quantificatori devono nominare proprio
     * quelli. */
    index_scan(out->left);
    index_scan(out->right);
    if (syntax_error) return 0;
    out->free = index_is_zero(out->left) ? out->right->free : out->left->free;
    if (!index_is_zero(out->left) && !index_is_zero(out->right) && out->left->free != out->right->free) {
        index_complain("the two sides have different free indices: the index %s is free in only one of the two",
                       index_label[index_first_slot(out->left->free ^ out->right->free)]);
        return 0;
    }

    /* 37d. Un segno di somma scritto riguarda un indice che la convenzione
     * somma già nel suo prodotto. */
    for (const IndexSum *sum = index_sums; sum; sum = sum->next)
        if (!(sum->term->bound >> sum->slot & 1)) {
            index_complain("the summation sign over %s makes explicit the sum of a repeated index: here %s does not appear twice in the product that follows it",
                           index_label[sum->slot], index_label[sum->slot]);
            return 0;
        }
    if (listed && declared != out->free) {
        int slot = index_first_slot(declared ^ out->free);
        index_complain(declared >> slot & 1 ? "the index %s is quantified, but in the identity it is not free" : "the index %s is free in the identity, but it is not quantified",
                       index_label[slot]);
        return 0;
    }

    /* 37a. Una lettera è il nome di una grandezza o un indice, non tutti e
     * due: k \delta_{ik} si leggerebbe in due modi. */
    if (index_names & index_used) {
        index_complain("the letter %s is used both as an index and as the name of a quantity", index_label[index_first_slot(index_names & index_used)]);
        return 0;
    }

    /* 37d. La dimensione: dai quantificatori, dal simbolo di Levi-Civita,
     * dai segni di somma, o da chi chiama; devono essere d'accordo, e una
     * ci deve essere. */
    const int said[] = {listed, index_epsilon, index_summed, dimension};
    for (size_t i = 0; i < sizeof said / sizeof *said; i++) {
        if (!said[i]) continue;
        if (out->dimension && out->dimension != said[i]) {
            index_complain("the dimension is stated in two ways that disagree, %d and %d: by the quantifiers, by the number of indices of the "
                           "Levi-Civita symbol, by a summation sign, by the hypotheses", out->dimension, said[i]);
            return 0;
        }
        out->dimension = said[i];
    }
    if (!out->dimension) {
        syntax("the dimension is not declared: it is stated by the quantifiers in front of the identity, \\forall i, j \\in \\{1, "
               "2, 3\\}, a Levi-Civita symbol, which has as many indices as there are dimensions, or a summation sign, "
               "\\sum_{i=1}^{3}");
        return 0;
    }

    /* 37d, 37f. Da dove cominciano i valori: da 1, se nessuno lo dice; con
     * un indice greco va detto. */
    if (index_greek && index_low < 0) {
        syntax("with Greek indices one must declare where their values start, because books count them from 0 to 3 or from 1 to 4: \\forall \\mu "
               "\\in \\{0, 1, 2, 3\\} in front of the identity, \\sum_{\\mu=0}^{3}, or \\mu, \\nu \\in \\{0, 1, 2, 3\\} among the hypotheses");
        return 0;
    }
    out->origin = index_low < 0 ? 1 : index_low;

    /* 37e. Un numero scritto come indice è uno dei d valori; poi i numeri
     * passano ai valori da 1 a d del programma. */
    int last = out->origin + out->dimension - 1, below = index_zero && out->origin == 1;
    if (below || index_top > last) {
        index_complain("the numeric index %d is outside the values from %d to %d%s", below ? 0 : index_top, out->origin, last,
                       below ? ": if the indices start from 0 the statement must declare it, with \\forall \\mu \\in \\{0, 1, 2, 3\\}, with \\sum_{\\mu=0}^{3} "
                               "or among the hypotheses" : "");
        return 0;
    }
    index_shift(out->left, 1 - out->origin);
    index_shift(out->right, 1 - out->origin);
    for (int slot = 0; slot < INDEX_LETTERS; slot++) out->rank[slot] = index_first[slot] ? index_first[slot]->rank : -1;
    memcpy(out->label, index_label, sizeof out->label);
    return 1;
}

/* Legge l'identità con gli indici scritta in formula, senza ipotesi, e la
 * mette in *out (vedi index_statement_body()). */
static int parse_index_statement(const char *formula, IndexStatement *out) {
    index_begin(formula);
    return index_statement_body(0, out);
}

/* Rilegge un testo che il motore ha scritto, text: i valori dei due membri
 * di un'identità in un punto, "valore = valore", nella dimensione dimension
 * dell'enunciato e con i valori degli indici che cominciano da origin, come
 * lì. È un'identità senza ipotesi, letta come le altre, con una differenza:
 * una componente vi può avere un indice numerico in alto, T^{1}{}_{2}, dove
 * sta l'indice del tensore nell'enunciato (37e spiega perché in un
 * enunciato non si può). Il risultato va in *out, e in index_first[]
 * restano le componenti com'erano scritte. */
static int parse_index_values(const char *text, int dimension, int origin, IndexStatement *out) {
    index_begin(text);
    index_engine_text = 1;
    index_range(origin);
    int read = index_statement_body(dimension, out);
    index_engine_text = 0;
    return read;
}

/* =============================================================================
 * 39. INDICI: METRICA E COMPONENTI DICHIARATE
 * ============================================================================
 *
 * Nel capitolo 37 in alto o in basso è lo stesso. Con una metrica non lo è:
 * A^{i} e A_{i} sono due elenchi di numeri diversi, legati da A_{i} = g_{ij}
 * A^{j}. Le fonti non sono d'accordo su quale metrica sottintendere, né sul
 * segno di \varepsilon, né sul numero da cui contano gli indici: qui non si
 * sottintende nulla. Lo dichiara l'enunciato, tra le ipotesi:
 *
 *     g_{ij} = \operatorname{diag}(-1, 1, 1, 1) \land \varepsilon_{1234} = 1
 *         \implies \varepsilon^{ijkl}\varepsilon_{ijkl} = -24
 *
 * Tra le ipotesi l'enunciato può anche dare un tensore per componenti, come
 * fanno gli esercizi di elettromagnetismo con il tensore del campo:
 *
 *     \mu, \nu \in \{0, 1, 2, 3\} \land g_{\mu\nu} = \operatorname{diag}(1, -1, -1, -1)
 *         \land F_{\mu\nu} = \begin{pmatrix} 0 & E_{1} & E_{2} & E_{3} \\ -E_{1} & 0 & -B_{3} & B_{2} \\
 *                                           -E_{2} & B_{3} & 0 & -B_{1} \\ -E_{3} & -B_{2} & B_{1} & 0 \end{pmatrix}
 *         \implies F_{\mu\nu} F^{\mu\nu} = 2 (B_{1} B_{1} + B_{2} B_{2} + B_{3} B_{3} - E_{1} E_{1} - E_{2} E_{2} - E_{3} E_{3})
 *
 *     enunciato := ipotesi { \land ipotesi } \implies enunciato del capitolo 37
 *     ipotesi   := tensore '=' (\operatorname | \mathrm) '{' diag '}' '(' voce { ',' voce } ')'
 *                | tensore '=' tabella
 *                | tensore '=' '(' elemento { ',' elemento } ')'
 *                | (\varepsilon | \epsilon) ('_' | '^') '{' cifre in ordine '}' '=' numero
 *                | lettera { ',' lettera } \in valori
 *     tensore   := lettera latina { gruppo | '{' '}' }
 *     tabella   := \begin '{' ambiente '}' riga { '\\' riga } ['\\'] \end '{' ambiente '}'
 *     riga      := elemento { '&' elemento }
 *     elemento  := somma del capitolo 37, senza lettere tra gli indici
 *     numero    := ['-'] (intero | \frac '{' intero '}' '{' intero '}')
 *     voce      := numero | funzione | ['-'] \frac '{' funzione '}' '{' funzione '}' [prodotto]
 *     funzione  := somma del capitolo 37 fatta di numeri e di lettere senza indici, dove
 *                  una lettera o una parentesi può avere un esponente intero, r^{2}
 *
 * gruppo, lettera e valori sono quelli del capitolo 37; l'ambiente è pmatrix,
 * bmatrix o matrix; gli indici del tensore di un'ipotesi sono lettere, tutte
 * diverse.
 *
 * Che cosa vuol dire, punto per punto.
 *
 *   39a. La metrica e \varepsilon. La prima forma dichiara la metrica: una
 *        lettera con due indici, e i numeri c_1, ..., c_d della diagonale di
 *        g_{ij}, tutti diversi da zero; fuori dalla diagonale la metrica è
 *        zero. Quanti sono i numeri è la dimensione. Scritta con gli indici
 *        in alto, g^{ij} = diag(...), dichiara l'inversa, e allora i c_i
 *        sono i reciproci. Solo metriche diagonali con numeri razionali: le
 *        altre chiedono un'inversa vera (le matrici) o delle funzioni delle
 *        coordinate, e sono rifiutate. La quarta forma dichiara quanto vale
 *        \varepsilon con gli indici in ordine, e in quale posizione: va
 *        detta, se \varepsilon compare, perché \varepsilon^{1234} e
 *        \varepsilon_{1234} differiscono per il prodotto dei c_i, e i libri
 *        non scelgono allo stesso modo quale dei due vale 1.
 *
 *   39b. Le posizioni. La metrica con due indici in basso vale c_i sulla
 *        diagonale, con due in alto 1/c_i, con uno e uno è la delta di
 *        Kronecker. \delta si scrive solo con un indice in alto e uno in
 *        basso: \delta_{ij} sarebbe la metrica. Un tensore qualsiasi ha i
 *        suoi indici nelle posizioni in cui è scritto la prima volta, e lì
 *        le sue componenti sono lettere indipendenti; scritto con un indice
 *        in un'altra posizione è quel tensore con l'indice alzato o
 *        abbassato. Un indice sommato compare una volta in alto e una in
 *        basso; un indice libero sta nella stessa posizione in ogni addendo
 *        e nei due membri. Ciò che non le rispetta è rifiutato: due indici
 *        in basso sommati non sono una contrazione.
 *
 *   39c. Lo svolgimento. Alzare e abbassare è una contrazione con la
 *        metrica, e scritto così non ha più bisogno delle posizioni:
 *
 *            T^{i} con T dichiarato in basso   diventa   g^{iy} T_{y}
 *            T_{i} con T dichiarato in alto    diventa   g_{iy} T^{y}
 *
 *        con y una lettera nuova, sommata. Dopo lo svolgimento l'identità è
 *        una del capitolo 37 con due simboli in più, la metrica in basso e
 *        la sua inversa: è quella che il motore decide e che il verificatore
 *        ricontrolla. Che dica la stessa cosa di quella scritta non lo vede
 *        il verificatore: lo ricontrolla il motore, che in ogni punto calcola
 *        anche l'identità com'è scritta, moltiplicando ogni componente per
 *        il c_i o l'1/c_i di ogni indice spostato (38d in main.c).
 *
 *   39d. Le componenti date. La seconda e la terza forma danno un tensore
 *        per componenti: con due indici una tabella, con uno un elenco. Dove
 *        stanno gli indici lo dice l'ipotesi, scrivendoli: F_{\mu\nu} = ...
 *        dà le componenti con i due indici in basso, F^{\mu\nu} = ... quelle
 *        con i due in alto, T^{\mu}{}_{\nu} = ... quelle miste. Senza indici
 *        (F = ...) l'ipotesi è rifiutata: una tabella non dice da sé se i
 *        suoi numeri sono le componenti in alto o in basso, e con una
 *        metrica che non è l'identità sono numeri diversi. Il primo indice
 *        scritto è la riga e il secondo la colonna; la prima riga e la prima
 *        colonna sono il primo valore degli indici (39e). Le lettere
 *        dell'ipotesi sono segnaposto: non sono indici dell'identità.
 *
 *        Un elemento è un numero, oppure un polinomio in scalari e in
 *        componenti di tensori qualsiasi scritte con gli indici numerici:
 *        E_{1}, 2 a b - \frac{1}{3}. Non contiene lettere tra gli indici,
 *        né \delta, \varepsilon o la metrica, né un tensore dato: una
 *        tabella che nomina sé stessa, o due che si nominano a vicenda,
 *        possono non avere soluzione. I suoi tensori hanno gli indici in
 *        basso, perché un numero in alto è rifiutato (37e): non c'è quindi
 *        nulla da alzare o abbassare, e l'elemento va nel certificato com'è
 *        scritto. In un elemento un numero sta solo davanti ai fattori che
 *        moltiplica: "1 2" è quasi sempre "1 & 2" scritto male, e come
 *        prodotto varrebbe 2.
 *
 *        Un tensore dato non è più qualsiasi: le sue componenti, nelle
 *        posizioni dell'ipotesi, sono quelle scritte. Nell'identità si usa
 *        come ogni altro tensore: l'ipotesi è la sua prima occorrenza, e
 *        scritto con un indice in un'altra posizione ha quell'indice alzato
 *        o abbassato con la metrica dichiarata (39b, 39c). L'enunciato vale
 *        allora per ogni scelta dei tensori qualsiasi, compresi quelli che
 *        compaiono negli elementi. Le componenti si possono dare anche senza
 *        una metrica: valgono le regole del capitolo 37, e il tensore ha
 *        sempre gli indici dove li ha l'ipotesi.
 *
 *        Perché un lettore di tabelle qui, e non matrix_table() del capitolo
 *        31. Là un elemento è un'espressione del capitolo 9, dove E_{01} è
 *        il termine di posto 1 di una successione (lo zero davanti si perde)
 *        e una lettera è una variabile; qui un elemento è scritto nella
 *        lingua dell'identità, con le stesse componenti e gli stessi
 *        controlli. Del capitolo 31 si usano i nomi degli ambienti
 *        (matrix_environments[]) e matrix_word(), che li legge.
 *
 *   39e. I valori degli indici. L'ultima forma, \mu, \nu \in \{0, 1, 2, 3\},
 *        dice quali sono i valori degli indici: quanti, cioè la dimensione,
 *        e da dove cominciano (37d). Le lettere elencate sono indici, e non
 *        possono nominare un tensore; i valori sono gli stessi per tutti gli
 *        indici dell'enunciato, perché la dimensione è una sola. Da dove
 *        cominciano lo dice anche il valore dichiarato di \varepsilon:
 *        \varepsilon_{0123} = 1.
 *
 *   39f. La metrica con funzioni delle coordinate. Un elemento della
 *        diagonale può essere, invece di un numero, un polinomio o una
 *        frazione di due polinomi in lettere senza indici: le coordinate e
 *        i parametri, come in diag(1, r^{2}) e in diag(1, \frac{1}{1 - k
 *        r^{2}}, r^{2}). Quelle lettere sono scalari qualsiasi, e
 *        l'enunciato vale per ogni loro valore in cui la metrica è
 *        invertibile: dove ogni elemento è definito e diverso da zero. Lo
 *        dicono il verdetto e il certificato; il lettore qui non lo può
 *        controllare, e che un elemento non sia il polinomio nullo lo
 *        guarda il motore. Solo in questi elementi un numero in alto è un
 *        esponente, r^{2}: sono funzioni delle coordinate, non componenti,
 *        e le coordinate si scrivono con lettere diverse (x^{2} è il
 *        quadrato di x, non una seconda coordinata). Le funzioni
 *        goniometriche non sono lette: \sin\theta si scrive con una
 *        lettera.
 *
 * La dimensione la dicono i numeri della metrica, le righe di una tabella,
 * gli elementi di un elenco e i valori degli indici: devono essere
 * altrettanti (index_said()), e d'accordo con ciò che dice l'identità.
 */

/* Ciò che le ipotesi dichiarano, mentre si legge l'enunciato. */
static Frac *index_metric;        /* i numeri c_i della diagonale di g_{ij}, nell'arena; NULL finché non c'è la metrica */
static IndexNode **index_metric_top, **index_metric_bottom;  /* 39f: IndexStatement.metric_top e metric_bottom */
static int index_metric_size;     /* quanti sono */
static int index_epsilon_said;    /* 1 se un'ipotesi dà il valore di \varepsilon */
static Frac index_epsilon_value;  /* quel valore */
static int index_epsilon_upper;   /* 1 se è dato con gli indici in alto */
static int index_epsilon_digits;  /* quanti indici ha la \varepsilon dell'ipotesi */
static int index_said_size;       /* la dimensione che le ipotesi dicono; 0 se nessuna la dice */

/* Le lettere che nell'enunciato non compaiono, per gli indici nuovi dello
 * svolgimento (39c). */
static IndexSet index_spare;

/* Annota che un'ipotesi dice che le dimensioni sono count: tutte quelle che
 * ne dicono una devono dire la stessa. */
static void index_said(int count) {
    if (index_said_size && index_said_size != count)
        index_complain("two hypotheses state two different dimensions, %d and %d: the numbers of the diagonal of the metric, the rows of a "
                       "table, the elements of a list and the index values must be equally many", index_said_size, count);
    else index_said_size = count;
}

/* numero := ['-'] (intero | \frac{intero}{intero}). Lo mette in *out. */
static void index_signed_number(Frac *out) {
    int negative = is_char('-');
    if (negative) next_token();
    if (!index_starts_number()) { syntax("a number is needed in a hypothesis: an integer or a fraction of two integers, possibly with the minus sign"); return; }
    index_number(out);
    if (negative && !syntax_error) *out = frac_neg(*out);
}

/* 39f. Controlla che il sottoalbero node sia una funzione delle coordinate
 * come la vuole un elemento della metrica: numeri e lettere senza indici che
 * non nominano un tensore dato. Un errore è annotato con syntax(). */
static void index_function_check(const IndexNode *node) {
    if (syntax_error || node->kind == IX_NUM) return;
    if (index_is_leaf(node)) {
        if (node->kind != IX_TENSOR || node->rank != 0 || (index_given_names >> index_slot(node->name) & 1))
            syntax("an entry of the diagonal of the metric is a number or a function of the coordinates: numbers and letters without "
                   "indices, as in \\operatorname{diag}(1, r^{2})");
        return;
    }
    index_function_check(node->a);
    if (node->b) index_function_check(node->b);
}

/* 39f. voce := funzione | ['-'] \frac{funzione}{funzione} [prodotto]. Legge
 * un elemento della diagonale che non è un numero, dal token corrente, e ne
 * mette il numeratore in *top e il denominatore in *bottom. */
static void index_metric_entry(IndexNode **top, IndexNode **bottom) {
    static const char *const form = "an entry of the diagonal of the metric is a number, a polynomial in the coordinate letters or a fraction of two polynomials";
    ParserState here = parser_save();
    int negative = is_char('-'), fraction = 0;
    index_in_metric = 1;
    *bottom = index_new(IX_NUM, NULL, NULL);
    (*bottom)->number = frac_int(1);
    if (negative) next_token();
    if (is_command("frac") || is_command("dfrac") || is_command("tfrac")) {
        next_token();
        expect_char('{', form);
        *top = index_sum();
        expect_char('}', form);
        expect_char('{', form);
        IndexNode *below = index_sum();
        expect_char('}', form);
        if (!syntax_error && index_starts_factor()) *top = index_new(IX_MUL, *top, index_term());
        fraction = !syntax_error && (is_char(',') || token.kind == T_CLOSE);
        if (fraction) {
            *bottom = below;
            if (negative) *top = index_new(IX_NEG, *top, NULL);
        }
    }
    if (!fraction) {
        /* Non è una frazione sola: è una somma, e lì una frazione ha per
         * termini due numeri. Si rilegge dall'inizio. */
        parser_restore(here);
        *top = index_sum();
    }
    index_in_metric = 0;
    if (syntax_error || failure) return;
    index_function_check(*top);
    index_function_check(*bottom);
}

/* 39a, 39f. Legge il secondo membro dell'ipotesi che dichiara la metrica: il
 * token corrente è \operatorname o \mathrm, e leaf è la metrica com'è scritta
 * nel primo membro. Mette i numeri della diagonale di g_{ij} in
 * index_metric; se un elemento è una funzione delle coordinate, mette gli
 * alberi di tutti in index_metric_top e index_metric_bottom. */
static void index_metric_hypothesis(const IndexNode *leaf) {
    static const char *const form = "the metric is declared with g_{ij} = \\operatorname{diag}(c_1, ..., c_d), with both indices lower or both upper";
    /* Gli elementi letti: non possono essere più dei caratteri dell'enunciato. */
    static Frac value[MAX_FORMULA];
    static IndexNode *top[MAX_FORMULA], *bottom[MAX_FORMULA];
    int slot = index_slot(leaf->name), count = 0, functions = 0;
    if (index_metric) { syntax("the metric is declared twice"); return; }
    if (leaf->rank != 2 || leaf->upper[0] != leaf->upper[1]) { syntax(form); return; }
    if (index_first[slot]) { index_complain("the letter %c is already the name of a tensor: it cannot also be the metric", leaf->name); return; }
    next_token();
    expect_char('{', form);
    for (const char *word = "diag"; *word && !syntax_error; word++) {
        if (token.kind != T_LETTER || token.ch != *word) syntax(form);
        else next_token();
    }
    expect_char('}', form);
    if (!syntax_error && token.kind != T_OPEN) syntax(form);
    if (syntax_error) return;

    /* Gli elementi della diagonale: dell'inversa, se gli indici sono in
     * alto. Ognuno si prova a leggere come numero; se non lo è, è una
     * funzione delle coordinate (39f), e si rilegge dall'inizio. */
    do {
        next_token();
        if (count == MAX_FORMULA) { syntax("too many numbers in the metric"); return; }
        ParserState here = parser_save();
        index_signed_number(&value[count]);
        if (failure) return;
        if (!syntax_error && (is_char(',') || token.kind == T_CLOSE)) {
            if (frac_is_zero(value[count])) { syntax("a number of the diagonal of the metric is zero: the metric would have no inverse"); return; }
            if (leaf->upper[0]) value[count] = frac_div(frac_int(1), value[count]);
            top[count] = index_new(IX_NUM, NULL, NULL);
            top[count]->number = value[count];
            bottom[count] = index_new(IX_NUM, NULL, NULL);
            bottom[count]->number = frac_int(1);
        } else {
            parser_restore(here);
            functions = 1;
            value[count] = frac_int(1);
            index_metric_entry(leaf->upper[0] ? &bottom[count] : &top[count], leaf->upper[0] ? &top[count] : &bottom[count]);
            if (syntax_error || failure) return;
        }
        count++;
    } while (is_char(','));
    if (token.kind != T_CLOSE) { syntax(form); return; }
    next_token();
    if (index_first[slot]) { index_complain("the letter %c is the metric: it cannot appear among its entries", leaf->name); return; }
    index_metric = arena_alloc(sizeof *index_metric * (size_t)count);
    if (!index_metric) return;
    memcpy(index_metric, value, sizeof *value * (size_t)count);
    if (functions) {
        index_metric_top = arena_alloc(sizeof *top * (size_t)count);
        index_metric_bottom = arena_alloc(sizeof *bottom * (size_t)count);
        if (!index_metric_top || !index_metric_bottom) return;
        memcpy(index_metric_top, top, sizeof *top * (size_t)count);
        memcpy(index_metric_bottom, bottom, sizeof *bottom * (size_t)count);
    }
    index_metric_size = count;
    index_metric_slot = slot;
    index_said(count);
}

/* 39d. Controlla che il sottoalbero node sia un elemento di una tabella o di
 * un elenco: numeri e componenti di tensori qualsiasi con gli indici
 * numerici, con un numero solo davanti ai fattori che moltiplica. Un errore
 * è annotato con syntax(). */
static void index_element_check(const IndexNode *node) {
    if (syntax_error || node->kind == IX_NUM) return;
    if (index_is_leaf(node)) {
        if (node->kind != IX_TENSOR) {
            syntax("an entry of a table is made of numbers, scalars and components of arbitrary tensors: not of \\delta, of \\varepsilon or of the metric");
            return;
        }
        if (index_given_names >> index_slot(node->name) & 1) {
            index_complain("an entry of a table names %c, which is a tensor given by components: a table cannot name itself or another, because the two "
                           "could contradict each other", node->name);
            return;
        }
        for (int i = 0; i < node->rank; i++)
            if (node->index[i] >= 'A') { syntax("an entry of a table is a single component: its indices are numbers, as E_{1}, not letters"); return; }
        return;
    }
    if (node->kind == IX_MUL && node->b->kind == IX_NUM) {
        syntax("in an entry of a table a number stands only in front of the factors it multiplies: two numbers one after the other are almost "
               "always two entries missing the sign that separates them");
        return;
    }
    index_element_check(node->a);
    if (node->b) index_element_check(node->b);
}

/* 39d. elemento := somma del capitolo 37, senza lettere tra gli indici. */
static IndexNode *index_element(void) {
    const IndexSum *sums = index_sums;
    IndexNode *element = index_sum();
    if (!syntax_error && index_sums != sums) syntax("in an entry of a table there is nothing to sum: a summation sign has no place");
    if (!syntax_error && !failure) index_element_check(element);
    return element;
}

/* 39d. Legge il secondo membro dell'ipotesi che dà per componenti il tensore
 * leaf, scritto nel primo membro con i suoi indici: una tabella, se il token
 * corrente è \begin, altrimenti un elenco tra parentesi. Lascia gli elementi
 * in index_given[], per righe, e fa di leaf la prima occorrenza del tensore:
 * dove stanno i suoi indici nell'ipotesi è dove stanno le componenti date. */
static void index_given_hypothesis(IndexNode *leaf) {
    /* Gli elementi letti: ognuno occupa almeno un carattere dell'enunciato. */
    static IndexNode *entry[MAX_FORMULA];
    int slot = index_slot(leaf->name), count = 0, rows = 0;
    if (index_first[slot] || slot == index_metric_slot) {
        index_complain("the letter %c is already used: a tensor given by components is declared only once, before it is named", leaf->name);
        return;
    }

    /* Da qui la lettera nomina un tensore dato, anche per i suoi elementi,
     * che non lo possono nominare. */
    index_first[slot] = leaf;
    index_names |= 1ULL << slot;
    index_given_names |= 1ULL << slot;
    if (token.kind == T_OPEN) {
        /* Un elenco: un indice. */
        if (leaf->rank != 1) {
            syntax("a list in parentheses gives the components of a tensor with one index: with two indices a table is needed, \\begin{pmatrix} ... \\end{pmatrix}");
            return;
        }
        do {
            next_token();
            if (count == MAX_FORMULA) { syntax("too many elements in a list"); return; }
            entry[count++] = index_element();
        } while (is_char(',') && !syntax_error);
        if (!syntax_error && token.kind != T_CLOSE) syntax("a list of components is closed with the parenthesis: A^{i} = (a_1, ..., a_d)");
        if (syntax_error) return;
        next_token();
        rows = count;
    } else {
        /* Una tabella: due indici, il primo per le righe. Gli ambienti sono
         * quelli del capitolo 31 che scrivono una matrice e basta: non il
         * determinante, non array con le sue colonne. */
        char name[16], closing[16];
        int known = 0, cols = 0, in_row = 0;
        if (leaf->rank != 2) {
            syntax("a table gives the components of a tensor with two indices, the first for the rows and the second for the "
                   "columns: with one index a list is needed, A^{i} = (a_1, ..., a_d)");
            return;
        }
        if (matrix_word(name, sizeof name))
            for (size_t i = 0; i < sizeof matrix_environments / sizeof *matrix_environments; i++)
                known |= strcmp(name, matrix_environments[i].name) == 0 && !matrix_environments[i].determinant && !matrix_environments[i].columns;
        if (!known) { syntax("the components of a tensor with two indices are given by a table: \\begin{pmatrix} ... \\end{pmatrix}, or bmatrix or matrix"); return; }
        next_token();
        while (!syntax_error) {
            if (count == MAX_FORMULA) { syntax("too many elements in a table"); return; }
            entry[count++] = index_element();
            in_row++;
            if (is_char('&')) { next_token(); continue; }

            /* Fine di una riga: tutte hanno lo stesso numero di elementi. */
            if (rows == 0) cols = in_row;
            else if (in_row != cols) syntax("the rows of a table must have the same number of entries");
            rows++;
            in_row = 0;
            if (!is_char(ESCAPED + '\\')) break;
            next_token();
            if (is_command("end")) break;  /* un a capo dopo l'ultima riga */
        }
        if (syntax_error) return;
        if (!is_command("end") || !matrix_word(closing, sizeof closing) || strcmp(closing, name) != 0) {
            syntax("a table must be closed with \\end and the same environment it was opened with");
            return;
        }
        next_token();
        if (rows != cols) {
            index_complain("the table of %c has %d rows and %d columns: the components of a tensor with two indices form a square table", leaf->name, rows, cols);
            return;
        }
    }
    if (syntax_error || failure) return;
    index_said(rows);
    index_given[slot] = arena_alloc(sizeof *entry * (size_t)count);
    if (index_given[slot]) memcpy(index_given[slot], entry, sizeof *entry * (size_t)count);
}

/* 39a, 39d. Legge l'ipotesi su un tensore scritto con i suoi indici: la
 * metrica, o le componenti di un tensore dato; il token corrente è la sua
 * lettera. */
static void index_tensor_hypothesis(void) {
    static const char *const form = "a hypothesis on a tensor writes it with its indices, all distinct letters, and gives its metric or its components: "
                                    "g_{ij} = \\operatorname{diag}(c_1, ..., c_d), F_{ij} = \\begin{pmatrix} ... \\end{pmatrix}, A^{i} = (a_1, ..., a_d)";
    if (token.kind != T_LETTER) {
        syntax("Greek letters, as names of tensors, are not yet handled: the metric and the tensors given by components are named by a Latin letter");
        return;
    }
    IndexNode *leaf = index_new(IX_TENSOR, NULL, NULL);
    leaf->name = token.ch;
    next_token();

    /* Gli indici dell'ipotesi sono segnaposto, non indici dell'identità: non
     * restano tra quelli usati. */
    IndexSet used = index_used;
    index_groups(leaf);
    index_used = used;
    if (syntax_error || failure) return;
    if (leaf->rank == 0) {
        index_complain("the hypothesis on %c must be written with its indices, %c_{ij} = ... or %c^{ij} = ...: without them, it does not say whether "
                       "the components are those with the indices lower or upper", leaf->name, leaf->name, leaf->name);
        return;
    }
    for (int i = 0; i < leaf->rank; i++) {
        if (leaf->index[i] < 'A') { syntax(form); return; }
        for (int j = 0; j < i; j++)
            if (leaf->index[j] == leaf->index[i]) { syntax(form); return; }
    }
    expect_char('=', form);
    if (syntax_error) return;
    if (is_command("operatorname") || is_command("mathrm")) index_metric_hypothesis(leaf);
    else if (is_command("begin") || token.kind == T_OPEN) index_given_hypothesis(leaf);
    else syntax(form);
}

/* 39a, 39e. Legge l'ipotesi che dichiara il valore di \varepsilon con gli
 * indici in ordine; il token corrente è \varepsilon. Gli indici in ordine
 * dicono anche da dove cominciano i valori: \varepsilon_{0123}. */
static void index_epsilon_hypothesis(void) {
    static const char *const form = "the value of \\varepsilon is declared with the indices in order, \\varepsilon_{1234} = 1 or \\varepsilon^{1234} = 1";
    if (index_epsilon_said) { syntax("the value of \\varepsilon is declared twice"); return; }
    next_token();
    int upper = is_char('^');
    if (!upper && !is_char('_')) { syntax(form); return; }
    next_token();
    expect_char('{', form);
    if (!syntax_error && token.kind != T_NUM) syntax(form);
    for (int k = 0; !syntax_error && k < token.digits; k++)
        if (token.start[k] != token.start[0] + k) syntax(form);
    if (syntax_error) return;
    index_range(token.start[0] - '0');
    index_epsilon_digits = token.digits;
    next_token();
    expect_char('}', form);
    expect_char('=', form);
    if (syntax_error) return;
    index_signed_number(&index_epsilon_value);
    if (!syntax_error && !failure && frac_is_zero(index_epsilon_value)) syntax("the declared value of \\varepsilon is zero");
    index_epsilon_said = 1;
    index_epsilon_upper = upper;
}

/* 39e. Legge l'ipotesi che dichiara i valori degli indici, \mu, \nu \in
 * \{0, 1, 2, 3\}; il token corrente è la sua prima lettera. */
static void index_values_hypothesis(void) {
    static const char *const form = "the index values are declared by listing the indices and then the values, \\mu, \\nu \\in \\{0, 1, 2, 3\\}";
    for (;;) {
        int letter = index_token_letter();
        if (!letter) { syntax(form); return; }
        index_used |= 1ULL << index_slot(letter);
        next_token();
        if (!is_char(',')) break;
        next_token();
    }
    if (!is_command("in")) { syntax(form); return; }
    next_token();
    int count = index_values();
    if (count) index_said(count);
}

/* Legge le ipotesi, fino a \implies compreso. */
static void index_hypotheses(void) {
    while (!syntax_error && !failure) {
        if (is_command("varepsilon") || is_command("epsilon")) {
            index_epsilon_hypothesis();
        } else if (index_token_letter()) {
            /* Una lettera seguita da una virgola o da \in è il primo di un
             * elenco di indici; altrimenti è il nome di un tensore. */
            ParserState here = parser_save();
            next_token();
            int listed = is_char(',') || is_command("in");
            parser_restore(here);
            if (listed) index_values_hypothesis();
            else index_tensor_hypothesis();
        } else if (!syntax_error) {
            syntax("a hypothesis declares the metric, g_{ij} = \\operatorname{diag}(-1, 1, 1, 1), the components of a tensor, F_{ij} = \\begin{pmatrix} ... "
                   "\\end{pmatrix}, the value of \\varepsilon with the indices in order, \\varepsilon_{1234} = 1, or the index values, \\mu, \\nu \\in \\{0, 1, 2, 3\\}");
        }
        if (syntax_error || failure) return;
        if (is_command("implies")) { next_token(); return; }
        if (!is_command("land")) { syntax("after a hypothesis \\land and another hypothesis are needed, or \\implies and the identity"); return; }
        next_token();
    }
}

/* 39b. Controlla le posizioni degli indici nel sottoalbero node dell'identità
 * scritta, già passato da index_scan(), e mette in ogni nodo le lettere
 * libere scritte in alto (up). Un errore è annotato con syntax().
 *
 * Le regole, nodo per nodo come in index_scan(). In un simbolo una lettera
 * ripetuta, che è sommata lì, sta una volta in alto e una in basso. In un
 * prodotto una lettera sommata lì è in alto in un fattore e in basso
 * nell'altro. In una somma i due addendi hanno le lettere libere nelle
 * stesse posizioni (lo 0 da solo le ha come l'altro). */
static void index_positions(IndexNode *node) {
    if (syntax_error || node->kind == IX_NUM) return;
    if (index_is_leaf(node)) {
        IndexSet above = 0, below = 0;
        if (node->kind == IX_DELTA && node->upper[0] == node->upper[1]) {
            syntax("with a declared metric the Kronecker delta has one upper index and one lower: with two lower or two upper it would be the metric");
            return;
        }
        for (int i = 0; i < node->rank; i++) {
            if (node->index[i] < 'A') continue;
            IndexSet bit = 1ULL << index_slot(node->index[i]);
            if (node->upper[i]) above |= bit;
            else below |= bit;
        }
        if (node->here & ~(above & below)) {
            index_complain("the index %s is summed, but it appears twice in the same position: with a metric an upper index is contracted with a lower one",
                           index_label[index_first_slot(node->here & ~(above & below))]);
            return;
        }
        node->up = above & node->free;
        return;
    }
    index_positions(node->a);
    if (node->b) index_positions(node->b);
    if (syntax_error) return;
    const IndexNode *a = node->a, *b = node->b;
    if (node->kind == IX_NEG) {
        node->up = a->up;
    } else if (node->kind == IX_MUL) {
        IndexSet same = node->here & ~(a->up ^ b->up);
        if (same) {
            index_complain("the index %s is summed, but it appears twice in the same position: with a metric an upper index is contracted with a lower one",
                           index_label[index_first_slot(same)]);
            return;
        }
        node->up = (a->up | b->up) & node->free;
    } else {
        if (!index_is_zero(a) && !index_is_zero(b) && a->up != b->up) {
            index_complain("the free index %s is upper in one summand and lower in another", index_label[index_first_slot(a->up ^ b->up)]);
            return;
        }
        node->up = index_is_zero(a) ? b->up : a->up;
    }
}

/* 39c. Ritorna una lettera che nell'enunciato non compare, e la toglie da
 * quelle disponibili; 0, con l'errore annotato, se sono finite. */
static int index_fresh(void) {
    if (!index_spare) { syntax("too many indices: there are not enough letters left to unfold the raised and lowered ones"); return 0; }
    int slot = index_first_slot(index_spare);
    index_spare &= ~(1ULL << slot);
    return index_letter(slot);
}

/* Ritorna una copia nell'arena del simbolo leaf, con gli stessi indici e le
 * stesse posizioni, o NULL se l'arena è piena. */
static IndexNode *index_copy_leaf(const IndexNode *leaf) {
    IndexNode *copy = index_new(leaf->kind, NULL, NULL);
    copy->name = leaf->name;
    copy->index = arena_alloc(sizeof *copy->index * (size_t)(leaf->rank + 1));
    copy->upper = arena_alloc(sizeof *copy->upper * (size_t)(leaf->rank + 1));
    if (!copy->index || !copy->upper) return NULL;
    memcpy(copy->index, leaf->index, sizeof *copy->index * (size_t)leaf->rank);
    memcpy(copy->upper, leaf->upper, sizeof *copy->upper * (size_t)leaf->rank);
    copy->rank = leaf->rank;
    return copy;
}

/* 39c. Ritorna l'albero svolto del sottoalbero node dell'identità scritta s:
 * senza più posizioni, con la metrica (IX_LOWER) e la sua inversa
 * (IX_UPPER) al posto degli indici alzati e abbassati. I nodi sono nuovi:
 * quelli scritti restano com'erano. Dopo un errore il valore non conta. */
static IndexNode *index_unfold(const IndexNode *node, const IndexStatement *s) {
    if (!index_is_leaf(node)) {
        IndexNode *copy = index_new(node->kind, NULL, NULL);
        copy->number = node->number;
        if (node->kind == IX_ADD || node->kind == IX_SUB) {
            /* I due addendi prendono le lettere nuove dallo stesso insieme:
             * una lettera sommata dentro un addendo non si vede dall'altro
             * (index_scan() non lo vieta), mentre deve restare diversa da
             * tutte quelle dei fattori che moltiplicano la somma. Così le
             * lettere che servono sono quelle del prodotto più lungo, non di
             * tutto l'enunciato: un membro scritto componente per
             * componente ne ha decine, e le lettere sono 52. Dopo, sono
             * disponibili solo le lettere che nessuno dei due ha preso. */
            IndexSet before = index_spare;
            copy->a = index_unfold(node->a, s);
            IndexSet after = index_spare;
            index_spare = before;
            copy->b = index_unfold(node->b, s);
            index_spare &= after;
            return copy;
        }
        if (node->a) copy->a = index_unfold(node->a, s);
        if (node->b) copy->b = index_unfold(node->b, s);
        return copy;
    }
    IndexNode *copy = index_copy_leaf(node);
    if (!copy || syntax_error) return index_new(IX_NUM, NULL, NULL);

    /* La metrica: i tre casi di 39b. La delta resta la delta. */
    if (node->kind == IX_METRIC) copy->kind = node->upper[0] != node->upper[1] ? IX_DELTA : node->upper[0] ? IX_UPPER : IX_LOWER;
    if (node->kind == IX_METRIC || node->kind == IX_DELTA) return copy;

    /* Un tensore, o \varepsilon: ogni indice che non sta dove sta nella
     * dichiarazione passa a una lettera nuova, contratta con la metrica
     * (se è stato abbassato) o con l'inversa (se è stato alzato). */
    IndexNode *result = copy;
    for (int k = 0; k < node->rank; k++) {
        int declared = node->kind == IX_EPSILON ? s->epsilon_upper : s->reference[index_slot(node->name)][k];
        copy->upper[k] = (unsigned char)declared;
        if (node->upper[k] == declared) continue;
        IndexNode moved = {0};
        int pair[2] = {node->index[k], index_fresh()};
        unsigned char place[2] = {node->upper[k], node->upper[k]};
        if (!pair[1]) return result;
        moved.kind = node->upper[k] ? IX_UPPER : IX_LOWER;
        moved.rank = 2;
        moved.index = pair;
        moved.upper = place;
        IndexNode *table = index_copy_leaf(&moved);
        if (!table) return result;
        copy->index[k] = pair[1];
        result = index_new(IX_MUL, table, result);
    }
    return result;
}

/* Legge l'enunciato con le ipotesi scritto in formula (vedi la testa del
 * capitolo) e lo mette in *out, con le componenti dei tensori dati. Con una
 * metrica dichiarata, in più: l'identità svolta in left e right, quella
 * scritta in written_left e written_right, la metrica e ciò che è dichiarato
 * di \varepsilon. Senza, l'identità è una del capitolo 37, e metric è NULL.
 * Ritorna 1 se riesce; altrimenti 0, con il motivo in syntax_error o in
 * failure.
 *
 * I nodi stanno nell'arena, che chi chiama ha già preparato. */
static int parse_index_hypotheses(const char *formula, IndexStatement *out) {
    index_begin(formula);
    index_metric = NULL;
    index_metric_top = index_metric_bottom = NULL;
    index_metric_size = index_epsilon_said = index_said_size = 0;

    /* Le ipotesi, poi l'identità, con la dimensione che le ipotesi dicono. */
    index_hypotheses();
    if (syntax_error || failure) return 0;
    if (index_epsilon_said && !index_metric) {
        syntax("the metric is missing among the hypotheses: the value of \\varepsilon is declared together with g_{ij} = \\operatorname{diag}(c_1, ..., c_d), with the numbers of its diagonal");
        return 0;
    }
    if (index_epsilon_said && index_epsilon_digits != index_metric_size) {
        index_complain("the value of \\varepsilon is declared with %d indices, but the metric has %d numbers on the diagonal", index_epsilon_digits, index_metric_size);
        return 0;
    }
    if (!index_statement_body(index_said_size, out)) return 0;

    /* 39d. Le componenti date: i numeri scritti come indici nei loro
     * elementi passano ai valori da 1 a d, come quelli dell'identità (37d).
     * Gli elementi di un tensore sono d elevato al suo rango, perché la
     * dimensione dell'enunciato è quella che le ipotesi dicono. */
    for (int slot = 0; slot < INDEX_LETTERS; slot++) {
        if (!index_given[slot]) continue;
        int count = out->rank[slot] == 2 ? out->dimension * out->dimension : out->dimension;
        for (int k = 0; k < count; k++) index_shift(index_given[slot][k], 1 - out->origin);
        out->given[slot] = index_given[slot];
    }

    /* Senza una metrica non c'è altro: valgono le regole del capitolo 37. */
    if (!index_metric) return 1;
    if (index_used >> index_metric_slot & 1) {
        index_complain("the letter %s is the metric: it cannot also serve as an index", index_label[index_metric_slot]);
        return 0;
    }
    if (index_epsilon && !index_epsilon_said) {
        syntax("with a declared metric the hypotheses must say what \\varepsilon equals with the indices in order, lower or upper: "
               "\\varepsilon_{1234} = 1 or \\varepsilon^{1234} = 1");
        return 0;
    }

    /* 39b. Le posizioni, nei due membri e tra i due membri. */
    index_positions(out->left);
    index_positions(out->right);
    if (syntax_error) return 0;
    if (!index_is_zero(out->left) && !index_is_zero(out->right) && out->left->up != out->right->up) {
        index_complain("the free index %s is upper in one side and lower in the other", index_label[index_first_slot(out->left->up ^ out->right->up)]);
        return 0;
    }

    /* 39c. Lo svolgimento, con le lettere che l'enunciato non usa; poi gli
     * indici liberi e sommati dell'identità svolta, che è del capitolo 37. */
    out->written_left = out->left;
    out->written_right = out->right;
    out->metric = index_metric;
    out->metric_top = index_metric_top;
    out->metric_bottom = index_metric_bottom;
    out->epsilon = index_epsilon_value;
    out->epsilon_upper = index_epsilon_upper;
    for (int slot = 0; slot < INDEX_LETTERS; slot++) out->reference[slot] = index_first[slot] ? index_first[slot]->upper : NULL;
    IndexSet spare = ~(index_used | index_names | 1ULL << index_metric_slot) & ((1ULL << INDEX_LETTERS) - 1);
    index_spare = spare;
    out->left = index_unfold(out->written_left, out);
    /* I due membri, come due addendi, possono sommare sulle stesse lettere. */
    index_spare = spare;
    out->right = index_unfold(out->written_right, out);
    if (syntax_error || failure) return 0;
    index_scan(out->left);
    index_scan(out->right);
    return !syntax_error;
}

/* =============================================================================
 * 43. MODELLI DI CAMPIONAMENTO, ATTESE CONDIZIONATE, RISCHIO E CONFIDENZA
 * =============================================================================
 *
 * Estimable chiede per quali numerosità intere positive esiste uno stimatore
 * non distorto del bersaglio, su tutto l'intervallo aperto delle probabilità.
 * Nel pedice sono dichiarati l'osservazione, la numerosità e il parametro.
 * La notazione UMVUE elenca le masse di una legge finita; la terza
 * grammatica legge uguaglianze in L^1 fra attese condizionate. RiskOrder
 * e BayesAction leggono una perdita applicata alla differenza u=a-y.
 * BernoulliUMVUE ammette numerosità simboliche e confronti fra conteggi.
 * AffineCompetitor legge la regola da migliorare. Per intervalli e coperture
 * il modello è dato dal quantile delle osservazioni standardizzate.
 * Thin legge una legge di conteggio e la probabilità di conservare un evento.
 * Mean accetta, oltre alla binomiale, le leggi con nome di law_names[]
 * (Poisson, Gamma, Beta, N, Pareto) con parametri qualsiasi espressioni.
 */

/* Legge un singolo simbolo letterale, oppure segnala l'errore nel modello. */
static int sampling_letter(void) {
    if (token.kind != T_LETTER) { syntax("a letter is needed in the statistical model"); return 0; }
    int name = token.ch;
    next_token();
    return name;
}

/* Una soglia definisce tre funzioni del conteggio: il ramo inferiore è
 * l'argomento ordinario dell'attesa. cut è la soglia, at e above sono i
 * rami all'uguaglianza e sopra di essa. I nodi sono posseduti dall'arena;
 * cut nullo indica che non è stata dichiarata una funzione a tratti. */
typedef struct {
    Node *cut, *at, *above;
} BinomialThreshold;

/* Legge un operatore sul modello X~Bin(n,p), per la stimabilità o il
 * valore atteso. Ritorna g (nell'arena) e i nomi X,n,p. Ogni simbolo ha un ruolo distinto
 * e il lettore consuma l'intero enunciato, comprese le parentesi finali. */
static Node *parse_binomial_operator(const char *text, const char *name, int *observed, int *size, int *parameter,
                                     BinomialThreshold *threshold) {
    const char *shape = "the binomial model with distinct sample size and probability is needed";
    char word[32];
    syntax_error = NULL;
    cursor = text;
    next_token();
    if (!is_command("operatorname") || !matrix_word(word, sizeof word) || strcmp(word, name)) {
        syntax("an operator on the binomial model is needed"); return NULL;
    }
    next_token();
    expect_char('_', shape);
    expect_char('{', shape);
    *observed = sampling_letter();
    if (!is_command("sim")) { syntax(shape); return NULL; }
    next_token();
    if (!is_command("operatorname") || !matrix_word(word, sizeof word) || strcmp(word, "Bin")) {
        syntax(shape); return NULL;
    }
    next_token();
    if (token.kind != T_OPEN) { syntax(shape); return NULL; }
    next_token();
    *size = sampling_letter();
    expect_char(',', shape);
    *parameter = sampling_letter();
    if (token.kind != T_CLOSE) { syntax(shape); return NULL; }
    next_token();
    expect_char('}', shape);
    if (*observed == *size || *observed == *parameter || *size == *parameter) syntax(shape);
    if (token.kind != T_OPEN) { syntax("the target of the estimator is missing"); return NULL; }
    next_token();
    if (syntax_error) return NULL;
    Node *target;
    if (threshold && is_command("begin") && matrix_word(word,sizeof word) && !strcmp(word,"cases")) {
        /* Tre confronti della stessa osservazione con la stessa soglia
         * partizionano i suoi possibili valori, anche se la soglia non è intera. */
        Node *branch[3];
        next_token();
        for (int i=0; i<3; i++) {
            if (i) expect_char(ESCAPED+'\\',"the next row of the threshold is missing");
            branch[i]=parse_expr();
            expect_char('&',"the condition of the branch is missing");
            if (sampling_letter()!=*observed) { syntax("the threshold requires the declared count"); return NULL; }
            expect_char("<=>"[i],"the branches less than, equal and greater are needed in order");
            Node *cut=parse_expr();
            if (syntax_error || !cut) return NULL;
            if (i && !node_equal(cut,threshold->cut)) { syntax("the threshold changes between the branches"); return NULL; }
            threshold->cut=cut;
        }
        if (!is_command("end") || !matrix_word(word,sizeof word) || strcmp(word,"cases")) {
            syntax("the end of the piecewise function is missing"); return NULL;
        }
        next_token();
        target=branch[0]; threshold->at=branch[1]; threshold->above=branch[2];
    } else target=parse_expr();
    if (token.kind != T_CLOSE) { syntax("the final parenthesis of the target is missing"); return NULL; }
    next_token();
    if (token.kind != T_END) syntax("unexpected text after the target");
    return syntax_error ? NULL : target;
}

/* Un esperimento con esiti distinti in ordine dichiarato. Le prime count
 * posizioni di mass contengono le probabilità come espressioni nel solo
 * parametro; target ne è la funzione da stimare. Tutti gli alberi sono
 * posseduti dall'arena dell'enunciato. */
typedef struct {
    int parameter, count;
    Node *mass[16], *target;
} SamplingLaw;

/* Consuma la parentesi tonda richiesta, oppure ferma il lettore. */
static void sampling_parenthesis(int opening) {
    if (token.kind != (opening ? T_OPEN : T_CLOSE)) syntax("parenthesis of the statistical model missing");
    else next_token();
}

/* Legge UMVUE_{p\in(0,1)}((w_1,...,w_s),g). I valori di uno stimatore
 * saranno restituiti nello stesso ordine delle masse. Il controllo che
 * queste formino una legge di probabilità è compito del motore. */
static int parse_sampling_law(const char *text, SamplingLaw *law) {
    char name[16];
    *law = (SamplingLaw){0};
    syntax_error = NULL;
    cursor = text;
    next_token();
    if (!is_command("operatorname") || !matrix_word(name, sizeof name) || strcmp(name, "UMVUE")) {
        syntax("the request for a minimum-variance estimator is needed"); return 0;
    }
    next_token();
    expect_char('_', "the parameter of the model is missing");
    expect_char('{', "the declaration of the parameter is missing");
    law->parameter = sampling_letter();
    if (!is_command("in")) { syntax("the open interval of the parameter is needed"); return 0; }
    next_token();
    sampling_parenthesis(1);
    if (token.kind != T_NUM || token.value != 0) { syntax("the parameter must range over (0,1)"); return 0; }
    next_token();
    expect_char(',', "an endpoint of the parameter is missing");
    if (token.kind != T_NUM || token.value != 1) { syntax("the parameter must range over (0,1)"); return 0; }
    next_token();
    sampling_parenthesis(0);
    expect_char('}', "the brace of the parameter is missing");
    sampling_parenthesis(1);
    sampling_parenthesis(1);
    while (!syntax_error) {
        if (law->count == (int)(sizeof law->mass / sizeof *law->mass)) { syntax("too many outcomes of the finite model"); return 0; }
        law->mass[law->count++] = parse_expr();
        if (!is_char(',')) break;
        next_token();
    }
    sampling_parenthesis(0);
    expect_char(',', "the function to be estimated is missing");
    if (syntax_error) return 0;
    law->target = parse_expr();
    sampling_parenthesis(0);
    if (token.kind != T_END) syntax("unexpected text after the finite model");
    return !syntax_error;
}

/* Una richiesta su n prove di Bernoulli indipendenti con probabilità p.
 * total è la numerosità. Con block nullo, left è p^r. Altrimenti block è
 * la numerosità del primo gruppo e left, relation, right descrivono un
 * evento sui due conteggi A e B. Tutti gli alberi appartengono all'arena. */
typedef struct {
    Node *total, *block, *left, *right;
    ClaimRelation relation;
} BernoulliRequest;

/* Legge BernoulliUMVUE_{n}(p^r) oppure BernoulliUMVUE_{n,m}(\Pr(A op B)).
 * Le dimensioni e i membri del confronto possono essere espressioni.
 * La verifica dei domini interi e il condizionamento spettano al motore. */
static int parse_bernoulli_request(const char *text, BernoulliRequest *request) {
    char name[32];
    *request = (BernoulliRequest){0};
    syntax_error = NULL;
    cursor = text;
    next_token();
    if (!is_command("operatorname") || !matrix_word(name, sizeof name) || strcmp(name, "BernoulliUMVUE")) {
        syntax("the estimation request on a Bernoulli sample is needed"); return 0;
    }
    next_token();
    expect_char('_', "the sample size is missing");
    expect_char('{', "the brace of the sample sizes is missing");
    request->total = parse_expr();
    if (is_char(',')) { next_token(); request->block = parse_expr(); }
    expect_char('}', "the final brace of the sample sizes is missing");
    sampling_parenthesis(1);
    if (request->block) {
        if (!is_command("Pr")) { syntax("the probability of an event on the counts A and B is needed"); return 0; }
        next_token();
        sampling_parenthesis(1);
    }
    if (syntax_error) return 0;
    request->left = parse_expr();
    if (request->block) {
        if (!parse_claim_relation(&request->relation)) { syntax("the comparison in the event is missing"); return 0; }
        request->right = parse_expr();
        sampling_parenthesis(0);
    }
    sampling_parenthesis(0);
    if (token.kind != T_END) syntax("unexpected text after the binomial target");
    return !syntax_error;
}

/* Dati di un campionamento indipendente degli eventi. law è il nome LaTeX
 * della legge del conteggio originario; shape è il numero di prove o di
 * successi richiesti (NULL per Poisson), parameter è il parametro della
 * legge e keep la probabilità di inclusione. Gli alberi sono dell'arena. */
typedef struct {
    char law[24];
    Node *shape, *parameter, *keep;
} ThinningRequest;

/* Legge Thin_{p}(Poisson(t)), Thin_{p}(Bin(n,q)) o Thin_{p}(NegBin(r,q)).
 * NegBin conta gli insuccessi prima del successo r-esimo. Gli intervalli
 * ammessi per i parametri sono controllati dal motore e dal verificatore. */
static int parse_thinning(const char *text, ThinningRequest *q) {
    *q = (ThinningRequest){0};
    char word[24];
    syntax_error = NULL;
    cursor = text;
    next_token();
    if (!is_command("operatorname") || !matrix_word(word, sizeof word) || strcmp(word, "Thin")) return 0;
    next_token();
    expect_char('_', "the inclusion probability is missing");
    q->keep = parse_group();
    sampling_parenthesis(1);
    if (!is_command("operatorname") || !matrix_word(q->law, sizeof q->law)) return 0;
    int shaped = !strcmp(q->law, "Bin") || !strcmp(q->law, "NegBin");
    if (!shaped && strcmp(q->law, "Poisson")) return 0;
    next_token();
    sampling_parenthesis(1);
    if (shaped) {
        q->shape = parse_expr();
        expect_char(',', "the parameter of the count law is missing");
    }
    if (syntax_error) return 0;
    q->parameter = parse_expr();
    sampling_parenthesis(0);
    sampling_parenthesis(0);
    if (token.kind != T_END) syntax("unexpected text after the count law");
    return !syntax_error;
}

/* Legge un operatore statistico unario, il suo pedice letterale e
 * l'espressione su cui opera. Il significato del pedice dipende dal nome:
 * una ripartizione per le perdite, l'osservazione per una regola affine.
 * Se second non è NULL si richiedono le due marginali di un accoppiamento. */
static Node *parse_statistical_function(const char *text, char *name, size_t size, int *subscript, int *second) {
    syntax_error = NULL;
    cursor = text;
    next_token();
    if (!is_command("operatorname") || !matrix_word(name, size)) {
        syntax("the name of a statistical operator is needed"); return NULL;
    }
    next_token();
    expect_char('_', "the subscript of the operator is missing");
    int braces = is_char('{');
    if (braces) next_token();
    *subscript = sampling_letter();
    if (second) { expect_char(',',"the second marginal is missing"); *second=sampling_letter(); }
    if (braces) expect_char('}', "the final brace of the subscript is missing");
    sampling_parenthesis(1);
    if (syntax_error) return NULL;
    Node *argument = parse_expr();
    sampling_parenthesis(0);
    if (token.kind != T_END) syntax("unexpected text after the statistical argument");
    return syntax_error ? NULL : argument;
}

/* Legge il parametro aleatorio nel pedice, poi le due forme del nucleo
 * beta a priori, i due conteggi osservati e la quantità da stimare.
 * Gli alberi in arg sono prestati dall'arena, nell'ordine dell'input. */
static int parse_beta_update(const char *text, int *variable, Node *arg[5]) {
    char name[16];
    syntax_error = NULL;
    cursor = text;
    next_token();
    if (!is_command("operatorname") || !matrix_word(name,sizeof name) || strcmp(name,"BetaUpdate")) return 0;
    next_token();
    expect_char('_',"the beta variable is missing");
    expect_char('{',"the brace of the beta variable is missing");
    *variable = sampling_letter();
    expect_char('}',"the end of the subscript is missing");
    sampling_parenthesis(1);
    for (int i=0; i<5 && !syntax_error; i++) {
        if (i) expect_char(',',"an argument of the beta update is missing");
        if (!syntax_error) arg[i]=parse_expr();
    }
    sampling_parenthesis(0);
    if (token.kind!=T_END) syntax("unexpected text after the beta update");
    return !syntax_error;
}

/* Le leggi con nome che Mean sa mediare oltre alla binomiale (44o).
 * Warning: se aggiungi una legge, aggiorna anche law_names[], law_moment()
 * e law_domain() in main.c e ck_law_moments() in checker.c (21n). */
typedef enum { LAW_POISSON, LAW_GAMMA, LAW_BETA, LAW_NORMAL, LAW_PARETO } LawKind;

/* Nome LaTeX, nome nel certificato e numero di parametri di ogni legge,
 * nell'ordine di LawKind. */
static const struct { const char *name, *word; int parameters; } law_names[] = {
    {"Poisson", "poisson", 1}, {"Gamma", "gamma", 2}, {"Beta", "beta", 2}, {"N", "normal", 2}, {"Pareto", "pareto", 2}
};

/* Una richiesta Mean_{X\sim L(first,second)}(function): l'attesa di una
 * funzione dell'osservazione sotto una legge con nome. Gli alberi stanno
 * nell'arena; che i parametri non dipendano dall'osservazione e che la
 * funzione abbia la forma giusta lo controlla il motore. */
typedef struct {
    LawKind kind;                     /* La legge. */
    int observed;                     /* La lettera dell'osservazione, X. */
    Node *first, *second, *function;  /* I parametri (second NULL per Poisson) e g. */
} LawMean;

/* Legge \operatorname{Mean}_{X\sim\operatorname{Gamma}(a,s)}(g) e le
 * forme analoghe delle altre leggi di law_names[]. Ritorna 0 se il testo
 * non ha questa forma; la binomiale resta a parse_binomial_operator(). */
static int parse_law_mean(const char *text, LawMean *q) {
    const char *shape = "a named law, as X\\sim\\operatorname{Gamma}(a,s), is needed in the subscript";
    char word[32];
    *q = (LawMean){0};
    syntax_error = NULL;
    cursor = text;
    next_token();
    if (!is_command("operatorname") || !matrix_word(word, sizeof word) || strcmp(word, "Mean")) return 0;
    next_token();
    expect_char('_', shape);
    expect_char('{', shape);
    q->observed = sampling_letter();
    if (syntax_error || !is_command("sim")) { syntax(shape); return 0; }
    next_token();
    if (!is_command("operatorname") || !matrix_word(word, sizeof word)) { syntax(shape); return 0; }
    size_t kind = 0;
    while (kind < sizeof law_names / sizeof *law_names && strcmp(word, law_names[kind].name)) kind++;
    if (kind == sizeof law_names / sizeof *law_names) { syntax("unknown law: Poisson, Gamma, Beta, N or Pareto is needed"); return 0; }
    q->kind = (LawKind)kind;
    next_token();
    sampling_parenthesis(1);
    if (!syntax_error) q->first = parse_expr();
    if (!syntax_error && law_names[kind].parameters == 2) {
        expect_char(',', "the second parameter of the law is missing");
        if (!syntax_error) q->second = parse_expr();
    }
    sampling_parenthesis(0);
    expect_char('}', "the final brace of the subscript is missing");
    sampling_parenthesis(1);
    if (!syntax_error) q->function = parse_expr();
    sampling_parenthesis(0);
    if (token.kind != T_END) syntax("unexpected text after the function to be averaged");
    return !syntax_error;
}

/* Tre sorgenti di una disequazione quadratica. L'operatore del modello
 * distingue i momenti della popolazione dai riassunti del contrasto. */
typedef enum { QUADRATIC_SUBLEVEL, NORMAL_MEAN_INTERVAL, STUDENT_CONTRAST_INTERVAL } QuadraticModel;

/* Una richiesta di inversione. variable è la lettera reale da isolare.
 * Gli alberi vivono nell'arena: per il sottolivello si leggono polynomial
 * e gli eventuali estremi inclusi lower,upper; per un pivot size è la
 * numerosità, mean e variance sono i due dati del modello indicato. */
typedef struct {
    QuadraticModel model;
    int variable;
    Node *polynomial, *lower, *upper;
    Node *size, *mean, *variance;
} QuadraticRequest;

/* Legge un polinomio in una variabile libera o i due argomenti di un pivot.
 * Il pedice del sottolivello ammette un intervallo chiuso esplicito, utile
 * per stimare probabilità. I vincoli matematici spettano al motore. */
static int parse_quadratic_request(const char *text, QuadraticRequest *q) {
    char name[24];
    *q = (QuadraticRequest){0};
    syntax_error = NULL;
    cursor = text;
    next_token();
    if (!is_command("operatorname") || !matrix_word(name, sizeof name)) return 0;
    if (!strcmp(name, "StudentContrastCI")) q->model = STUDENT_CONTRAST_INTERVAL;
    else if (!strcmp(name, "NormalMeanCI")) q->model = NORMAL_MEAN_INTERVAL;
    else if (strcmp(name, "QuadraticSublevel")) return 0;
    next_token();
    expect_char('_', "the subscript of the sublevel is missing");
    expect_char('{', "the brace of the subscript is missing");
    if (q->model != QUADRATIC_SUBLEVEL) {
        q->size = parse_expr();
        expect_char(',', "the parameter to be estimated is missing");
    }
    q->variable = sampling_letter();
    if (q->model == QUADRATIC_SUBLEVEL && is_command("in")) {
        next_token();
        expect_char('[', "a closed interval is needed");
        q->lower = parse_expr();
        expect_char(',', "the second endpoint is missing");
        q->upper = parse_expr();
        expect_char(']', "the closing of the interval is missing");
    }
    expect_char('}', "the final brace of the subscript is missing");
    sampling_parenthesis(1);
    if (syntax_error) return 0;
    if (q->model == QUADRATIC_SUBLEVEL) q->polynomial = parse_expr();
    else {
        q->mean = parse_expr();
        expect_char(',', "the variance is missing");
        if (syntax_error) return 0;
        q->variance = parse_expr();
    }
    sampling_parenthesis(0);
    if (token.kind != T_END) syntax("unexpected text after the sublevel");
    return !syntax_error;
}

/* Integrale sulla retta della differenza fra due valori della stessa CDF.
 * cdf è la lettera della funzione, variable quella del differenziale;
 * arg conserva nell'arena i due argomenti nell'ordine della sottrazione. */
typedef struct {
    int cdf, variable;
    Node *arg[2];
} CdfDifferenceIntegral;

/* La dichiarazione CDF distingue F(x) dal prodotto F*x. Si leggono
 * esattamente i limiti e il differenziale prima di lasciare al motore il
 * confronto degli argomenti. Una CDF diversa al secondo termine può
 * cambiare l'integrale persino se i due argomenti sono identici. */
static int parse_cdf_integral(const char *text, CdfDifferenceIntegral *out) {
    char name[16];
    syntax_error = NULL;
    cursor = text;
    next_token();
    if (!is_command("operatorname") || !matrix_word(name,sizeof name) || strcmp(name,"CDF")) return 0;
    next_token();
    expect_char('_',"the declared partition is missing");
    expect_char('{',"the brace of the partition is missing");
    out->cdf = sampling_letter();
    expect_char('}',"the final brace of the partition is missing");
    if (!isupper((unsigned char)out->cdf) || !is_command("int")) return 0;
    next_token();
    expect_char('_',"the lower limit is missing");
    if (bound_infinity() != -1) return 0;
    expect_char('^',"the upper limit is missing");
    if (bound_infinity() <= 0) return 0;
    sampling_parenthesis(1);
    for (int i=0; i<2 && !syntax_error; i++) {
        if (i) expect_char('-',"the difference of two partitions is needed");
        if (sampling_letter() != out->cdf) return 0;
        sampling_parenthesis(1);
        out->arg[i]=parse_expr();
        sampling_parenthesis(0);
    }
    sampling_parenthesis(0);
    if (sampling_letter() != 'd') return 0;
    out->variable=sampling_letter();
    return !syntax_error && token.kind == T_END && islower((unsigned char)out->variable);
}

/* Legge l'attesa da esprimere con le code della legge. Il pedice nomina
 * l'osservazione, l'eventuale vincolo X>=0 e la sigma-algebra facoltativa.
 * La funzione restituita è nell'arena; field nullo indica attesa ordinaria. */
static Node *parse_tail_expectation(const char *text, int *variable, int *positive, int *field) {
    char name[32];
    syntax_error=NULL;
    cursor=text;
    next_token();
    if (!is_command("operatorname") || !matrix_word(name,sizeof name) || strcmp(name,"TailExpectation")) return NULL;
    next_token();
    expect_char('_',"the random variable is missing");
    expect_char('{',"the brace of the model is missing");
    *variable=sampling_letter();
    *positive=is_command("ge") || is_command("geq");
    *field=0;
    if (*positive) {
        next_token();
        if (token.kind!=T_NUM || token.value!=0) { syntax("the non-negativity constraint is needed"); return NULL; }
        next_token();
    }
    if (is_command("mid")) {
        next_token();
        if (!is_command("mathcal") || !matrix_word(name,sizeof name) || name[1] || !isupper((unsigned char)name[0])) {
            syntax("the name of a sigma-algebra is needed"); return NULL;
        }
        *field=name[0];
        next_token();
    }
    expect_char('}',"the final brace of the model is missing");
    sampling_parenthesis(1);
    if (syntax_error) return NULL;
    Node *polynomial=parse_expr();
    sampling_parenthesis(0);
    if (token.kind!=T_END) syntax("unexpected text after the function to be averaged");
    return syntax_error ? NULL : polynomial;
}

/* Un intervallo basato su un ordine estremo: size è la numerosità, quantile
 * il quantile di base in u. maximum distingue massimo/minimo e scale il
 * parametro di scala positivo dal parametro di posizione reale; coverage
 * chiede la probabilità di coprire la posizione con due scarti arbitrari. */
typedef struct {
    Node *size, *quantile;
    int maximum, scale, coverage, shortest, percentile; /* percentile chiede solo il quantile dell'estremo. */
} OrderInterval;

/* Legge LocationCI_{n}(\min,Q(u)) e le forme con ScaleCI o \max. Il
 * quantile dichiara la distribuzione dei dati standardizzati. La crescita,
 * il dominio e, per la scala, la positività vanno dimostrati su (0,1). */
static int parse_order_interval(const char *text, OrderInterval *request) {
    char name[32];
    *request = (OrderInterval){0};
    syntax_error = NULL;
    cursor = text;
    next_token();
    if (!is_command("operatorname") || !matrix_word(name, sizeof name) ||
        (strcmp(name, "ScaleCI") && strcmp(name, "LocationCI") && strcmp(name, "LocationCoverage") &&
         strcmp(name, "ShortestLocationCI") && strcmp(name, "OrderQuantile"))) {
        syntax("the request for an interval for location or scale is needed"); return 0;
    }
    request->scale = !strcmp(name, "ScaleCI");
    request->coverage = !strcmp(name, "LocationCoverage");
    request->shortest = !strcmp(name, "ShortestLocationCI");
    request->percentile = !strcmp(name, "OrderQuantile");
    next_token();
    expect_char('_', "the sample size is missing");
    expect_char('{', "the brace of the sample size is missing");
    request->size = parse_expr();
    expect_char('}', "the final brace of the sample size is missing");
    sampling_parenthesis(1);
    request->maximum = is_command("max");
    if (!request->maximum && !is_command("min")) { syntax("the minimum or the maximum of the sample is needed"); return 0; }
    next_token();
    expect_char(',', "the quantile of the standardized population is missing");
    if (syntax_error) return 0;
    request->quantile = parse_expr();
    sampling_parenthesis(0);
    if (token.kind != T_END) syntax("unexpected text after the quantile");
    return !syntax_error;
}

/* Una composizione di attese su una stessa variabile integrabile. Ogni
 * posizione di field è l'indice della sigma-algebra, partendo dall'attesa
 * più interna; length è il numero di operatori, anche zero. */
typedef struct {
    int length;
    unsigned char field[32];
} ConditioningChain;

/* Un'identità in L^1: variable è la lettera della variabile aleatoria;
 * name elenca le sigma-algebre nominate e subset[i][j] le sole inclusioni
 * dichiarate. I membri della tesi sono composizioni applicate a variable. */
typedef struct {
    int variable, count;
    char name[4];
    unsigned char subset[4][4];
    ConditioningChain lhs, rhs;
} ConditioningIdentity;

/* Legge un nome \mathcal{A} e ne ritorna l'indice. I nomi si registrano
 * anche quando compaiono solo nella tesi, perché l'idempotenza non ha
 * bisogno di alcuna inclusione fra sigma-algebre distinte. */
static int sampling_field(ConditioningIdentity *id) {
    char name[8];
    if (!is_command("mathcal") || !matrix_word(name, sizeof name) || name[1]) {
        syntax("the letter of a sigma-algebra in mathcal is needed"); return 0;
    }
    next_token();
    for (int i = 0; i < id->count; i++) if (id->name[i] == name[0]) return i;
    if (id->count == (int)sizeof id->name) { syntax("too many sigma-algebras for this identity"); return 0; }
    id->name[id->count] = name[0];
    return id->count++;
}

/* Legge X o una catena di \mathbb{E}[... \mid \mathcal{A}]. Il numero
 * delle parentesi deve coincidere con il numero delle sigma-algebre. */
static void read_conditioning_chain(ConditioningIdentity *id, ConditioningChain *chain) {
    char name[8];
    while (!syntax_error && is_command("mathbb")) {
        if (!matrix_word(name, sizeof name) || strcmp(name, "E")) { syntax("the expectation is needed"); return; }
        next_token();
        expect_char('[', "the square bracket of the expectation is needed");
        if (chain->length == (int)sizeof chain->field) { syntax("too many nested expectations"); return; }
        chain->length++;
    }
    if (sampling_letter() != id->variable) { syntax("the variable declared integrable is needed"); return; }
    for (int i = 0; i < chain->length && !syntax_error; i++) {
        if (!is_command("mid") && !is_char('|')) { syntax("the condition of the expectation is missing"); return; }
        next_token();
        chain->field[i] = (unsigned char)sampling_field(id);
        expect_char(']', "the closing square bracket of the expectation is missing");
    }
}

/* Legge X\in L^{1}, eventuali inclusioni di sigma-algebre, poi la tesi.
 * In L^1 l'uguaglianza è modulo uguaglianza quasi certa. */
static int parse_conditioning(const char *text, ConditioningIdentity *id) {
    *id = (ConditioningIdentity){0};
    syntax_error = NULL;
    cursor = text;
    next_token();
    id->variable = sampling_letter();
    if (!is_command("in")) { syntax("the variable must belong to L^1"); return 0; }
    next_token();
    if (sampling_letter() != 'L') { syntax("the space L^1 is needed"); return 0; }
    expect_char('^', "the exponent of the space L^1 is missing");
    int braces = is_char('{');
    if (braces) next_token();
    if (token.kind != T_NUM || token.value != 1) { syntax("integrability in L^1 is needed"); return 0; }
    next_token();
    if (braces) expect_char('}', "a brace after the exponent is missing");
    while (is_command("land") && !syntax_error) {
        next_token();
        int smaller = sampling_field(id);
        if (!is_command("subseteq")) { syntax("an inclusion of sigma-algebras is needed"); return 0; }
        next_token();
        int larger = sampling_field(id);
        id->subset[smaller][larger] = 1;
    }
    if (!is_command("implies")) { syntax("the conclusion about the conditional expectation is missing"); return 0; }
    next_token();
    read_conditioning_chain(id, &id->lhs);
    expect_char('=', "an equality in L^1 is needed");
    read_conditioning_chain(id, &id->rhs);
    if (token.kind != T_END) syntax("unexpected text after the identity in L^1");
    return !syntax_error;
}

/* =============================================================================
 * 45. PERMUTAZIONI: NOTAZIONE E ALBERO
 * ============================================================================
 *
 * A che cosa serve. Gli esercizi sui gruppi di permutazioni chiedono conti
 * su permutazioni date: "decomporre f nel prodotto di cicli disgiunti", "il
 * periodo di f", "f è pari", "il sottogruppo generato da (1 2)(3 4) e
 * (1 2 3)", "la classe di coniugio di f in S_7", "<f> non è normale in
 * S_7". Sono enunciati su gruppi finiti che si possono scrivere per intero:
 * il gruppo simmetrico di grado n ha n! elementi, e per i gradi dei libri
 * (fino a 9) si possono provare tutti. Il capitolo 46 di main.c li decide
 * così, con un conto completo; qui c'è solo com'è scritto l'enunciato.
 *
 *     (f = \begin{pmatrix} 1 & 2 & 3 \\ 2 & 3 & 1 \end{pmatrix} \land f \in \mathrm{Sym}(3)) \implies (f = (1\,2\,3) \land |f| = 3)
 *     \forall f \in \mathrm{Sym}(4)\ (f \in \mathrm{Alt}(4) \iff f^{2} \in \mathrm{Alt}(4))
 *     \langle (1\,2)(3\,4), (1\,2\,3) \rangle = \mathrm{Alt}(4)
 *     f = (1\,6\,3)(2\,5\,7) \implies |\{g^{-1} f g \mid g \in \mathrm{Sym}(7)\}| = 280
 *
 * Le convenzioni, che sono quelle del libro di Franciosi e de Giovanni:
 *
 *   - \mathrm{Sym}(n) e \mathrm{Alt}(n) sono il gruppo simmetrico e il
 *     gruppo alterno sui punti 1, ..., n. Non S_n e A_n: S_{12} è già un
 *     insieme qualsiasi con un indice (17w).
 *   - Una permutazione si scrive in cicli, (1\,2\,3)(4\,5), con i punti
 *     separati da \, (due cifre separate solo da uno spazio LaTeX le stampa
 *     attaccate, 12, e il lettore le rifiuta come in 31), oppure su due
 *     righe con pmatrix: la prima riga i punti, la seconda le loro
 *     immagini. \mathrm{id} è l'identità, e così 1 dove si aspetta una
 *     permutazione, come nel libro.
 *   - Il prodotto si legge da sinistra a destra: in fg agisce prima f, poi
 *     g, cioè (fg)(x) = g(f(x)). È la convenzione del libro (x^{fg} =
 *     (x^{f})^{g}): con l'altra (1\,2)(2\,3) sarebbe un'altra permutazione.
 *   - f^{k} è una potenza, con k intero anche negativo o una lettera; |f| è
 *     il periodo di f, |H| il numero degli elementi di H; f(i) è
 *     l'immagine del punto i.
 *   - Ogni permutazione muove un numero finito di punti e fissa gli altri:
 *     \mathrm{Sym}(3) è contenuto in \mathrm{Sym}(4). Così un enunciato ha
 *     lo stesso senso qualunque sia il punto più grande che nomina.
 *
 * 45a. Sottogruppi, quozienti, isomorfismi. Gli esercizi sui gruppi finiti
 * dati chiedono anche "i sottogruppi normali di S_4", "S_4/V è isomorfo a
 * S_3", "D_8 e Q_8 non sono isomorfi", "ogni sottogruppo proprio di A_5 ha
 * ordine al più 12". Si scrivono così:
 *
 *     \forall H \le \mathrm{Alt}(5)\ (H \neq \mathrm{Alt}(5) \implies |H| \le 12)
 *     (V = \{\mathrm{id}, (1\,2)(3\,4), (1\,3)(2\,4), (1\,4)(2\,3)\}) \implies \mathrm{Sym}(4) / V \cong \mathrm{Sym}(3)
 *     \exists N \trianglelefteq \mathrm{Sym}(4)\ (|\mathrm{Sym}(4) : N| = 2)
 *
 *   - H \le G dice che H è un sottogruppo di G, H \trianglelefteq G che è
 *     un sottogruppo normale; \forall H \le G e \exists N \trianglelefteq G
 *     legano una lettera a ogni sottogruppo (normale) di G, che è finito.
 *   - A \cong B (o \simeq) dice che i gruppi A e B sono isomorfi, A \not\cong
 *     B che non lo sono; A e B sono insiemi di permutazioni che devono
 *     essere gruppi, o quozienti G / N con N normale in G.
 *   - |G / N| è l'ordine del quoziente, |G : H| l'indice di H in G.
 *   - \langle H, x \rangle: tra i generatori possono stare insiemi, e
 *     generano tutti i loro elementi.
 *
 * 45b. I gruppi con un nome. Quattro gruppi del libro non sono dati come
 * permutazioni di punti scritti: \mathrm{Q}_{8}, il gruppo dei quaternioni
 * \{\pm 1, \pm i, \pm j, \pm k\}; (\mathbb{Z}_{n}, +), le classi di resti
 * con la somma; (\mathcal{U}(\mathbb{Z}_{n}), \cdot), le classi invertibili
 * con il prodotto; e il prodotto diretto A \times B di due di questi o di
 * \mathrm{Sym}(n), \mathrm{Alt}(n). Il motore li tiene come gruppi di
 * permutazioni, con un'azione fedele scelta una volta per tutte (capitolo
 * 46f): è una rappresentazione, che l'enunciato non deve poter vedere.
 * Per questo ogni insieme e ogni permutazione ha un ambiente: 0 per le
 * permutazioni scritte (cicli, due righe, \mathrm{Sym}, \mathrm{Alt}),
 * un numero proprio per ciascun gruppo con un nome, -1 per l'identità, che
 * è di tutti. Due cose di ambienti diversi non si confrontano, non si
 * moltiplicano e non stanno nello stesso insieme: (1\,2) \in
 * (\mathbb{Z}_{2}, +) direbbe qualcosa della rappresentazione, non del
 * gruppo. Restano i confronti che non dipendono da come il gruppo è
 * scritto: \cong, gli ordini, i periodi. Gli elementi di un gruppo con un
 * nome non si scrivono: li nominano solo le lettere e l'identità.
 *
 * La grammatica:
 *
 *     enunciato    := [ ipotesi (\implies | \Rightarrow) ] formula
 *     ipotesi      := ['('] definizione { (\land | \wedge) (definizione | unaria) } [')']
 *     definizione  := lettera '=' (insieme | permutazione)
 *     formula      := implicazione { (\iff | \Leftrightarrow) implicazione }
 *     implicazione := disgiunzione [ (\implies | \Rightarrow) implicazione ]
 *     disgiunzione := congiunzione { (\lor | \vee) congiunzione }
 *     congiunzione := unaria { (\land | \wedge) unaria }
 *     unaria       := (\lnot | \neg) unaria | quantificatore | '(' formula ')' | atomo
 *     quantificatore := (\forall | \exists) lettera { ',' lettera } (\in dominio | (\le | \trianglelefteq) insieme) unaria
 *     dominio      := insieme | \mathbb{Z} | \mathbb{N} | \mathbb{N}_{0}
 *     atomo        := insieme ('=' | \neq | \subseteq | \subsetneq | \supseteq | \supsetneq | \le | \trianglelefteq) insieme
 *                   | gruppo (\cong | \simeq | \not\cong | \not\simeq) gruppo
 *                   | permutazione ('=' | \neq) permutazione
 *                   | permutazione (\in | \notin) insieme
 *                   | numero ('=' | \neq | '<' | \le | '>' | \ge | \mid | \nmid) numero
 *     gruppo       := insieme [ '/' insieme ]
 *     permutazione := fattore { [\cdot] fattore }
 *     fattore      := primario [ '^' esponente ]
 *     primario     := ciclo | due righe | \mathrm{id} | 1 | lettera | '(' permutazione ')'
 *     ciclo        := '(' punto punto { punto } ')'
 *     esponente    := '{' ['-'] (intero | lettera) '}' | cifra | lettera
 *     insieme      := prodotto { \cap prodotto }
 *     prodotto     := semplice { \times semplice }       (solo tra gruppi con un nome, 45b)
 *     semplice     := \mathrm{Sym}(n) | \mathrm{Alt}(n) | lettera
 *                   | \mathrm{Q}_{8} | (\mathbb{Z}_{n}, +) | (\mathcal{U}(\mathbb{Z}_{n}), \cdot)
 *                   | \langle generatore { ',' generatore } \rangle
 *                   | \{ permutazione { ',' permutazione } \}
 *                   | \{ lettera \in insieme \mid formula \}
 *                   | \{ permutazione \mid lettera \in insieme \}
 *                   | \{1, \ldots, n\} | \{1, 2, \ldots, n\}
 *     generatore   := permutazione | insieme
 *     numero       := intero | '|' (gruppo | insieme ':' insieme | permutazione) '|' | punto
 *     punto        := intero | lettera | fattore '(' punto ')'
 *
 * Le lettere. Ogni lettera è legata: da una definizione, da un
 * quantificatore o da un insieme scritto con una condizione, e il dominio
 * ne dà il tipo: una permutazione (il dominio è un insieme di
 * permutazioni), un punto (\{1, \ldots, n\}), un intero (\mathbb{Z},
 * \mathbb{N}, \mathbb{N}_{0}), un insieme (\forall H \le G, i sottogruppi
 * di G); una definizione dà anche un insieme. Un
 * intero sta solo in un esponente, f^{k} o f^{-k}: è ciò che permette al
 * motore di provarne un numero finito (la periodicità, capitolo 46), e il
 * lettore lo fa rispettare. Un punto sta dove sta un numero, e come
 * argomento di f(i).
 *
 * Le definizioni. "Si consideri nel gruppo S_9 la permutazione f = ...":
 *
 *     (f = \begin{pmatrix} ... \end{pmatrix} \land f \in \mathrm{Sym}(9)) \implies |f| = 6
 *
 * Una definizione, letta come ipotesi, dice "per ogni f, se f = P allora
 * ...": è il resto con P al posto di f. Il lettore non sostituisce il
 * testo: lega la lettera, e l'albero ha un nodo PG_LET, che il motore
 * calcola una volta sola. Le altre ipotesi restano ipotesi, e una
 * definizione può nominare quelle che la precedono.
 *
 * Le ambiguità, e come le scioglie il lettore:
 *   - '(' apre un ciclo se la seguono due numeri, un gruppo con un nome
 *     se la segue \mathbb{Z} o \mathcal{U} (45b); altrimenti una formula,
 *     se dopo la parentesi chiusa viene un connettivo o la fine, e se no
 *     una permutazione o un numero.
 *   - \le tra due insiemi è "sottogruppo di", tra due numeri "minore o
 *     uguale": il primo membro dice quale dei due.
 *   - f(1) è l'immagine del punto 1: un ciclo ha almeno due punti, quindi
 *     (1) non lo è, e il prodotto fg si ferma prima di una parentesi che
 *     racchiude un punto solo.
 *   - \{1, \ldots, n\} sono dei punti; \{1, (1\,2)\} un insieme di
 *     permutazioni, che contiene l'identità.
 *   - Un atomo che comincia come un insieme è un confronto tra insiemi;
 *     altrimenti lo si prova a leggere come confronto tra permutazioni, e
 *     poi tra numeri. Se nessuna lettura riesce, l'errore è quello della
 *     lettura arrivata più avanti.
 *   - 1 è l'identità e anche il numero uno. In 1 = f(4) la lettura come
 *     permutazione si ferma a 1 = f, prima di (4): una lettura che non
 *     arriva a ciò che può seguire una formula non vale, e si prova quella
 *     come numeri, che legge tutto l'atomo.
 */

#define PERM_POINTS 32  /* il punto più grande che una permutazione scritta può muovere */
#define PERM_SLOTS 64   /* lettere legate in un enunciato: una per bit di un unsigned long long (capitolo 46) */
#define PERM_NAME 16    /* caratteri del nome di una lettera, pedice compreso */
#define PERM_AMBIENTS 8 /* gruppi con un nome diversi in un enunciato (45b) */

/* Il tipo di ciò che denota un nodo, o una lettera: una permutazione, un
 * insieme di permutazioni, un punto, un insieme di punti, un intero
 * (lettera di \mathbb{Z}, \mathbb{N}, \mathbb{N}_{0}), un numero, una
 * formula, un dominio di interi (\mathbb{Z} stesso), un quoziente G / N
 * (solo in \cong e in |G / N|), o la famiglia dei sottogruppi di un gruppo
 * (il dominio di \forall H \le G, i cui elementi sono insiemi). */
typedef enum { PG_IS_PERM, PG_IS_SET, PG_IS_POINT, PG_IS_POINTS, PG_IS_INTEGER, PG_IS_NUMBER, PG_IS_FORMULA, PG_IS_DOMAIN,
               PG_IS_QUOTIENT, PG_IS_SUBGROUPS } PermSort;

/* Tipi di nodo. Tra parentesi i campi usati.
 *
 * Warning: se aggiungi un tipo, aggiungi il suo caso in pg_sort() qui
 * sotto, nel calcolo (pg_free(), e la funzione del suo tipo tra
 * pg_value_perm(), pg_value_set(), pg_value_points(), pg_value_number(),
 * pg_holds()) e nel certificato (pg_cert()) del capitolo 46, e la sua
 * parola nel capitolo 22 di checker.c. */
typedef enum {
    /* permutazioni */
    PG_ID,        /* l'identità */
    PG_LITERAL,   /* scritta in cicli o su due righe: image */
    PG_PRODUCT,   /* a b: prima a, poi b */
    PG_POWER,     /* a^b, b un numero (PG_NUMBER, PG_VAR, PG_NEGATE) */
    /* insiemi di permutazioni */
    PG_SYM,       /* \mathrm{Sym}(value) */
    PG_ALT,       /* \mathrm{Alt}(value) */
    PG_GENERATED, /* \langle item \rangle: il sottogruppo generato */
    PG_LIST,      /* \{ item \}: gli elementi scritti */
    PG_FILTER,    /* \{slot \in a \mid b\}; anche di punti, se a lo è */
    PG_IMAGE,     /* \{b \mid slot \in a\} */
    PG_CAP,       /* a \cap b */
    PG_QUATERNION,/* \mathrm{Q}_{8} (45b) */
    PG_RESIDUES,  /* (\mathbb{Z}_{value}, +) */
    PG_UNITS,     /* (\mathcal{U}(\mathbb{Z}_{value}), \cdot) */
    PG_DIRECT,    /* a \times b, tra gruppi con un nome o \mathrm{Sym}, \mathrm{Alt} */
    /* quozienti e famiglie di sottogruppi (45a) */
    PG_QUOTIENT,  /* a / b */
    PG_SUBGROUPS, /* i sottogruppi di a; i soli normali se value è 1 */
    /* insiemi di punti, e i domini degli interi */
    PG_RANGE,     /* \{1, \ldots, value\} */
    PG_INTEGERS,  /* \mathbb{Z}, \mathbb{N}, \mathbb{N}_{0}: value è PG_Z, PG_N, PG_N0 */
    /* numeri */
    PG_NUMBER,    /* l'intero value */
    PG_ORDER,     /* |a|: il periodo della permutazione a */
    PG_CARD,      /* |a|: il numero degli elementi dell'insieme a */
    PG_APPLY,     /* a(b): l'immagine del punto b */
    PG_NEGATE,    /* -a, solo in un esponente */
    PG_INDEX,     /* |a : b|: l'indice del sottogruppo b nel gruppo a */
    /* lettere, di ogni tipo: slot */
    PG_VAR,
    /* formule */
    PG_NOT, PG_AND, PG_OR, PG_IMPLIES, PG_IFF,
    PG_FORALL,    /* per ogni slot in a, b */
    PG_EXISTS,    /* esiste slot in a tale che b */
    PG_LET,       /* slot = a, e allora b */
    PG_EQUAL, PG_DIFFERENT,   /* permutazioni a e b: = e \neq */
    PG_IN, PG_NOTIN,          /* permutazione a, insieme b */
    PG_SAME, PG_OTHER,        /* insiemi a e b: = e \neq */
    PG_SUBSET, PG_PROPER,     /* a \subseteq b, a \subsetneq b */
    PG_SUBGROUP, PG_NORMAL,   /* a \le b, a \trianglelefteq b (45a) */
    PG_ISO, PG_NONISO,        /* gruppi a e b: \cong e \not\cong */
    PG_COMPARE                /* numeri a e b, relazione value (PermRelation) */
} PermKind;

/* I domini degli interi, in PermNode.value di PG_INTEGERS. */
enum { PG_Z, PG_N, PG_N0 };

/* Le relazioni tra due numeri. > e \ge si leggono come < e \le con i membri
 * scambiati; \mid è "divide". */
typedef enum { PG_REL_EQ, PG_REL_NE, PG_REL_LT, PG_REL_LE, PG_REL_DIVIDES, PG_REL_NDIVIDES } PermRelation;

/* Un nodo dell'albero di un enunciato sulle permutazioni: una permutazione,
 * un insieme, un numero o una formula, secondo kind (pg_sort() ne dice il
 * tipo). I nodi stanno nell'arena; l'albero non cambia dopo la lettura,
 * tranne i due campi in fondo, che scrive il motore. */
typedef struct PermNode PermNode;
struct PermNode {
    PermKind kind;
    PermNode *a, *b;        /* i figli, come dice il commento del tipo */
    PermNode **item;        /* PG_GENERATED, PG_LIST: gli elementi scritti */
    int count;              /* quanti sono in item */
    int slot;               /* PG_VAR: la lettera; PG_FORALL, PG_EXISTS, PG_FILTER, PG_IMAGE, PG_LET: la lettera legata */
    long long value;        /* PG_NUMBER: il numero; PG_SYM, PG_ALT, PG_RANGE, PG_RESIDUES, PG_UNITS: n; PG_INTEGERS: il dominio;
                               PG_COMPARE: la relazione; PG_SUBGROUPS: 1 per i soli normali */
    int ambient;            /* insiemi e permutazioni: l'ambiente di 45b (0 le permutazioni scritte, -1 l'identità,
                               k > 0 il k-esimo gruppo con un nome); 0 per gli altri nodi */
    unsigned char *image;   /* PG_LITERAL: image[i - 1] è l'immagine del punto i, per i da 1 a PERM_POINTS */
    const char *from;       /* formule: dove comincia nel testo, per la dimostrazione scritta */
    int length;             /* formule: quanti caratteri occupa; 0 per la congiunzione delle ipotesi in testa */
    unsigned long long free;/* motore: le lettere dei quantificatori da cui dipende il valore, un bit ciascuna */
    void *cache;            /* motore: il valore di un insieme che non dipende da nessuna di loro */
};

/* Un enunciato sulle permutazioni letto: l'albero, il punto più grande che
 * nomina (il grado su cui il motore fa i conti) e le lettere legate,
 * numerate in ordine di comparsa. Una lettera ha il suo posto (slot) anche
 * se il suo nome torna in un altro ambito, come x in due quantificatori
 * fratelli. */
typedef struct {
    PermNode *root;
    int degree;                         /* il punto più grande nominato, da 1 a PERM_POINTS */
    int slots;                          /* lettere legate */
    PermSort sort[PERM_SLOTS];          /* il tipo di ciascuna */
    int ambient[PERM_SLOTS];            /* l'ambiente dei suoi valori (45b), per una permutazione o un insieme */
    char named[PERM_AMBIENTS][32];      /* i gruppi con un nome, per firma (pg_named_ambient()): l'ambiente k è named[k - 1] */
    int nameds;                         /* quanti sono */
    char name[PERM_SLOTS][PERM_NAME];   /* come è scritta, in LaTeX */
    char defined[PERM_SLOTS];           /* 1 per le lettere delle definizioni, il cui valore è fisso */
} PermStatement;

/* L'enunciato che si sta leggendo, e le lettere visibili nel punto in cui
 * si legge: pg_scope[0..pg_depth-1] sono i loro posti, dal più esterno. */
static PermStatement *pg_out;
static int pg_scope[PERM_SLOTS], pg_depth;

/* Lo stato del lettore di questo capitolo: quello dei token, più le lettere
 * visibili, quelle legate e il grado. Rimetterlo com'era annulla un
 * tentativo di lettura (vedi le ambiguità in testa al capitolo). */
typedef struct {
    ParserState parser;
    const char *consumed;
    int depth, slots, degree;
} PermState;

/* Ritorna lo stato attuale del lettore. */
static PermState pg_save(void) {
    return (PermState){parser_save(), consumed, pg_depth, pg_out->slots, pg_out->degree};
}

/* Riporta il lettore allo stato state, ottenuto da pg_save(). */
static void pg_restore(PermState state) {
    parser_restore(state.parser);
    consumed = state.consumed;
    pg_depth = state.depth;
    pg_out->slots = state.slots;
    pg_out->degree = state.degree;
}

/* Ritorna un nodo nuovo di tipo kind con figli a e b, gli altri campi a
 * zero. Se l'arena è piena annota l'errore e ritorna un nodo di riserva. */
static PermNode *pg_node(PermKind kind, PermNode *a, PermNode *b) {
    static PermNode spare;
    PermNode *node = arena_alloc(sizeof *node);
    if (!node) { syntax(OUT_OF_MEMORY); node = &spare; }
    memset(node, 0, sizeof *node);
    node->kind = kind;
    node->a = a;
    node->b = b;
    return node;
}

/* Il tipo di ciò che denota il nodo n. */
static PermSort pg_sort(const PermNode *n) {
    switch (n->kind) {
    case PG_ID: case PG_LITERAL: case PG_PRODUCT: case PG_POWER: return PG_IS_PERM;
    case PG_SYM: case PG_ALT: case PG_GENERATED: case PG_LIST: case PG_IMAGE: case PG_CAP:
    case PG_QUATERNION: case PG_RESIDUES: case PG_UNITS: case PG_DIRECT: return PG_IS_SET;
    case PG_FILTER: return pg_sort(n->a);
    case PG_RANGE: return PG_IS_POINTS;
    case PG_INTEGERS: return PG_IS_DOMAIN;
    case PG_QUOTIENT: return PG_IS_QUOTIENT;
    case PG_SUBGROUPS: return PG_IS_SUBGROUPS;
    case PG_NUMBER: case PG_ORDER: case PG_CARD: case PG_APPLY: case PG_NEGATE: case PG_INDEX: return PG_IS_NUMBER;
    case PG_VAR: return pg_out->sort[n->slot];
    default: return PG_IS_FORMULA;
    }
}

/* Il tipo degli elementi di un dominio del tipo sort. */
static PermSort pg_element(PermSort sort) {
    return sort == PG_IS_SET ? PG_IS_PERM : sort == PG_IS_POINTS ? PG_IS_POINT : sort == PG_IS_SUBGROUPS ? PG_IS_SET : PG_IS_INTEGER;
}

/* L'ambiente comune di due cose (45b): l'identità (-1) sta con tutte, e due
 * ambienti diversi sono un errore, perché il confronto direbbe qualcosa
 * della rappresentazione e non del gruppo. */
static int pg_meet(int a, int b) {
    if (a < 0) return b;
    if (b < 0 || a == b) return a;
    syntax("elements of two different groups are compared, multiplied or put in one set: only \\cong, orders and periods compare them");
    return a;
}

/* Annota che l'enunciato nomina il punto point: il grado è il più grande. */
static void pg_point_named(long long point) {
    if (point > pg_out->degree) pg_out->degree = (int)point;
}

/* Le lettere greche che possono nominare una permutazione o un insieme. */
static const char *const pg_greek[] = {"alpha", "beta", "gamma", "delta", "sigma", "tau", "rho", "varphi", "phi", "psi", "omega"};

/* Se il token corrente comincia una lettera, una minuscola, una maiuscola o
 * una greca, con un pedice facoltativo (f_{1}, g_{i}), ne scrive il nome in
 * name, la supera e ritorna 1. Altrimenti ritorna 0 e non sposta nulla. */
static int pg_letter(char name[PERM_NAME]) {
    if (token.kind == T_LETTER) snprintf(name, PERM_NAME, "%c", token.ch);
    else {
        size_t i = 0;
        while (i < sizeof pg_greek / sizeof *pg_greek && !is_command(pg_greek[i])) i++;
        if (i == sizeof pg_greek / sizeof *pg_greek) return 0;
        snprintf(name, PERM_NAME, "\\%s", pg_greek[i]);
    }
    next_token();
    if (!is_char('_')) return 1;

    /* Il pedice: un numero o una lettera, tra graffe o da solo. */
    next_token();
    int braced = is_char('{');
    size_t used = strlen(name);
    if (braced) next_token();
    if (token.kind == T_NUM && (braced || token.digits == 1) && token.value < 100000)
        snprintf(name + used, PERM_NAME - used, "_{%lld}", token.value);
    else if (token.kind == T_LETTER) snprintf(name + used, PERM_NAME - used, "_{%c}", token.ch);
    else { syntax("the subscript of a letter is a number or a letter"); return 1; }
    next_token();
    if (braced) expect_char('}', "the brace that closes the subscript is missing");
    return 1;
}

/* Il posto della lettera name tra quelle visibili, la più interna; -1 se
 * non è legata. */
static int pg_find(const char *name) {
    for (int i = pg_depth - 1; i >= 0; i--)
        if (strcmp(pg_out->name[pg_scope[i]], name) == 0) return pg_scope[i];
    return -1;
}

/* Lega la lettera name, del tipo sort e dell'ambiente ambient (45b), e la
 * rende visibile; ritorna il suo posto. Una lettera già visibile non si
 * lega di nuovo: dentro il suo ambito il nome indicherebbe due cose. */
static int pg_bind(const char *name, PermSort sort, int ambient) {
    if (pg_find(name) >= 0) { syntax("a letter is bound twice: an inner quantifier or definition needs another letter"); return 0; }
    if (pg_out->slots == PERM_SLOTS) { syntax("too many letters in a statement about permutations"); return 0; }
    int slot = pg_out->slots++;
    snprintf(pg_out->name[slot], PERM_NAME, "%s", name);
    pg_out->sort[slot] = sort;
    pg_out->ambient[slot] = ambient;
    pg_scope[pg_depth++] = slot;
    return slot;
}

/* Il tipo della lettera visibile che comincia al token corrente, o -1 se il
 * token non comincia una lettera visibile. Non sposta nulla. */
static int pg_letter_sort(void) {
    char name[PERM_NAME];
    PermState here = pg_save();
    int slot = pg_letter(name) && !syntax_error ? pg_find(name) : -1;
    pg_restore(here);
    return slot < 0 ? -1 : (int)pg_out->sort[slot];
}

/* Ritorna 1 se il token corrente è \mathrm (o \operatorname) seguito dalla
 * parola word tra graffe. Non sposta nulla. */
static int pg_mathrm(const char *word) {
    if (!is_command("mathrm") && !is_command("operatorname")) return 0;
    const char *p = cursor;
    size_t length = strlen(word);
    while (isspace((unsigned char)*p)) p++;
    return *p == '{' && strncmp(p + 1, word, length) == 0 && p[1 + length] == '}';
}

/* Supera \mathrm{parola}, già riconosciuto da pg_mathrm(). */
static void pg_take_mathrm(void) {
    char word[16];
    matrix_word(word, sizeof word);
    next_token();
}

/* Ritorna 1 se il token corrente è uno dei comandi dati, separati da
 * spazi in names. */
static int pg_command(const char *names) {
    if (token.kind != T_COMMAND) return 0;
    size_t length = strlen(token.name);
    for (const char *p = names; *p; p += strcspn(p, " "), p += *p == ' ')
        if (strncmp(p, token.name, length) == 0 && (p[length] == ' ' || p[length] == 0)) return 1;
    return 0;
}

/* Ritorna 1 se il token corrente apre un ciclo: '(' seguita da due numeri.
 * Non sposta nulla. */
static int pg_cycle_ahead(void) {
    if (token.kind != T_OPEN) return 0;
    PermState here = pg_save();
    next_token();
    int cycle = token.kind == T_NUM;
    if (cycle) next_token();
    cycle = cycle && token.kind == T_NUM;
    pg_restore(here);
    return cycle;
}

/* Ritorna 1 se il token corrente apre una parentesi che racchiude un punto
 * solo, un numero o una lettera di un punto: (1), (i). È l'argomento di
 * f(1), non un fattore del prodotto. Non sposta nulla. */
static int pg_argument_ahead(void) {
    if (token.kind != T_OPEN) return 0;
    PermState here = pg_save();
    next_token();
    int point = token.kind == T_NUM || pg_letter_sort() == PG_IS_POINT;
    if (point) {
        char name[PERM_NAME];
        if (token.kind == T_NUM) next_token();
        else pg_letter(name);
    }
    point = point && token.kind == T_CLOSE;
    pg_restore(here);
    return point;
}

/* Ritorna 1 se il token corrente comincia un gruppo con un nome (45b):
 * \mathrm{Q}_{8}, o '(' seguita da \mathbb{Z} o da \mathcal{U}. Non sposta
 * nulla. */
static int pg_named_ahead(void) {
    if (pg_mathrm("Q")) return 1;
    if (token.kind != T_OPEN) return 0;
    PermState here = pg_save();
    next_token();
    int named = is_command("mathbb") || is_command("mathcal");
    pg_restore(here);
    return named;
}

/* Ritorna 1 se il token corrente comincia un insieme. Non sposta nulla. */
static int pg_starts_set(void) {
    if (is_command("langle") || is_char(ESCAPED + '{') || pg_mathrm("Sym") || pg_mathrm("Alt") || pg_named_ahead()) return 1;
    int sort = pg_letter_sort();
    return sort == PG_IS_SET || sort == PG_IS_POINTS;
}

/* Ritorna 1 se il token corrente comincia una permutazione. Non sposta
 * nulla. */
static int pg_starts_perm(void) {
    if (token.kind == T_OPEN || pg_mathrm("id") || is_command("begin")) return 1;
    if (token.kind == T_NUM && token.value == 1 && token.digits == 1) return 1;
    return pg_letter_sort() == PG_IS_PERM;
}

static PermNode *pg_read_perm(void);
static PermNode *pg_read_set(void);
static PermNode *pg_read_formula(void);
static PermNode *pg_read_unary(void);

/* ciclo := '(' punto punto { punto } ')'
 *
 * Il token corrente è '(' (pg_cycle_ahead()). I punti vanno da 1 a
 * PERM_POINTS, tutti diversi: ognuno va nel successivo, l'ultimo nel
 * primo. */
static PermNode *pg_read_cycle(void) {
    PermNode *node = pg_node(PG_LITERAL, NULL, NULL);
    unsigned char point[PERM_POINTS];
    int count = 0;
    node->image = arena_alloc(PERM_POINTS);
    if (!node->image) { syntax(OUT_OF_MEMORY); return node; }
    next_token();
    while (token.kind == T_NUM && !syntax_error) {
        if (token.value < 1 || token.value > PERM_POINTS) { syntax("a point of a cycle is a number from 1 to 32"); break; }
        for (int i = 0; i < count; i++)
            if (point[i] == token.value) syntax("a point appears twice in a cycle");
        if (count == PERM_POINTS) { syntax("a cycle with too many points"); break; }
        point[count++] = (unsigned char)token.value;
        pg_point_named(token.value);
        next_token();
    }
    if (token.kind != T_CLOSE) syntax("the points of a cycle are numbers separated by \\, and the cycle closes with )");
    if (syntax_error) return node;
    next_token();
    for (int i = 0; i < PERM_POINTS; i++) node->image[i] = (unsigned char)(i + 1);
    for (int i = 0; i < count; i++) node->image[point[i] - 1] = point[(i + 1) % count];
    return node;
}

/* due righe := \begin{pmatrix} punto { & punto } \\ punto { & punto } [\\] \end{pmatrix}
 *
 * Il token corrente è \begin. La prima riga sono i punti, tutti diversi;
 * la seconda le loro immagini, che devono essere gli stessi punti in un
 * altro ordine: altrimenti non è una permutazione. */
static PermNode *pg_read_two_lines(void) {
    PermNode *node = pg_node(PG_LITERAL, NULL, NULL);
    unsigned char row[2][PERM_POINTS];
    int count[2] = {0, 0};
    char name[16];
    node->image = arena_alloc(PERM_POINTS);
    if (!node->image) { syntax(OUT_OF_MEMORY); return node; }
    if (!matrix_word(name, sizeof name) || strcmp(name, "pmatrix") != 0) { syntax("a permutation on two lines is written with pmatrix"); return node; }
    next_token();
    for (int r = 0; r < 2 && !syntax_error; r++) {
        if (r) {
            if (!is_char(ESCAPED + '\\')) { syntax("a permutation on two lines has two rows separated by \\\\"); break; }
            next_token();
        }
        for (;;) {
            if (token.kind != T_NUM || token.value < 1 || token.value > PERM_POINTS) { syntax("the entries of a permutation on two lines are points from 1 to 32"); break; }
            if (count[r] == PERM_POINTS) { syntax("a permutation on two lines with too many points"); break; }
            for (int i = 0; i < count[r]; i++)
                if (row[r][i] == token.value) syntax("a point appears twice in a row of a permutation on two lines");
            row[r][count[r]++] = (unsigned char)token.value;
            pg_point_named(token.value);
            next_token();
            if (!is_char('&')) break;
            next_token();
        }
    }
    if (is_char(ESCAPED + '\\')) next_token();
    if (!syntax_error && (!is_command("end") || !matrix_word(name, sizeof name) || strcmp(name, "pmatrix") != 0))
        syntax("a permutation on two lines closes with \\end{pmatrix}");
    if (syntax_error) return node;
    next_token();

    /* La seconda riga deve avere gli stessi punti della prima: contando
     * quelli che compaiono in entrambe, con le righe senza ripetizioni. */
    int shared = 0;
    for (int i = 0; i < count[1]; i++)
        for (int j = 0; j < count[0]; j++) shared += row[1][i] == row[0][j];
    if (count[0] != count[1] || shared != count[0]) { syntax("the second row of a permutation on two lines must rearrange the points of the first"); return node; }
    for (int i = 0; i < PERM_POINTS; i++) node->image[i] = (unsigned char)(i + 1);
    for (int i = 0; i < count[0]; i++) node->image[row[0][i] - 1] = row[1][i];
    return node;
}

/* esponente := '{' ['-'] (intero | lettera) '}' | cifra | lettera
 *
 * Il token corrente segue '^'. La lettera è un intero o un punto. */
static PermNode *pg_read_exponent(void) {
    int braced = is_char('{'), negative = 0;
    PermNode *node;
    char name[PERM_NAME];
    if (braced) next_token();
    if (braced && is_char('-')) { negative = 1; next_token(); }
    if (token.kind == T_NUM) {
        if (!braced && token.digits > 1) { syntax("an exponent with more digits needs braces: f^{12}"); return pg_node(PG_NUMBER, NULL, NULL); }
        node = pg_node(PG_NUMBER, NULL, NULL);
        node->value = negative ? -token.value : token.value;
        next_token();
    } else {
        int slot = pg_letter(name) ? pg_find(name) : -1;
        if (slot < 0 || (pg_out->sort[slot] != PG_IS_INTEGER && pg_out->sort[slot] != PG_IS_POINT)) {
            syntax("an exponent is an integer, or a letter over \\mathbb{Z}, \\mathbb{N} or \\{1, \\ldots, n\\}");
            return pg_node(PG_NUMBER, NULL, NULL);
        }
        node = pg_node(PG_VAR, NULL, NULL);
        node->slot = slot;
        if (negative) node = pg_node(PG_NEGATE, node, NULL);
    }
    if (braced) expect_char('}', "the brace that closes the exponent is missing");
    return node;
}

/* primario := ciclo | due righe | \mathrm{id} | 1 | lettera | '(' permutazione ')' */
static PermNode *pg_read_primary(void) {
    char name[PERM_NAME];
    if (pg_cycle_ahead()) return pg_read_cycle();
    if (token.kind == T_OPEN) {
        next_token();
        PermNode *inner = pg_read_perm();
        if (token.kind != T_CLOSE) syntax("the parenthesis that closes a product of permutations is missing");
        else next_token();
        return inner;
    }
    if (pg_mathrm("id") || (token.kind == T_NUM && token.value == 1 && token.digits == 1)) {
        if (token.kind == T_NUM) next_token();
        else pg_take_mathrm();
        PermNode *identity = pg_node(PG_ID, NULL, NULL);
        identity->ambient = -1;
        return identity;
    }
    if (is_command("begin")) return pg_read_two_lines();
    int slot = pg_letter(name) ? pg_find(name) : -1;
    if (slot < 0 || pg_out->sort[slot] != PG_IS_PERM) {
        syntax(slot < 0 ? "a permutation is expected: a cycle, two rows in pmatrix, \\mathrm{id}, or a letter bound to a permutation"
                        : "the letter does not stand for a permutation here");
        return pg_node(PG_ID, NULL, NULL);
    }
    PermNode *node = pg_node(PG_VAR, NULL, NULL);
    node->slot = slot;
    node->ambient = pg_out->ambient[slot];
    return node;
}

/* fattore := primario [ '^' esponente ] */
static PermNode *pg_read_factor(void) {
    PermNode *node = pg_read_primary();
    if (is_char('^') && !syntax_error) {
        next_token();
        node = pg_node(PG_POWER, node, pg_read_exponent());
        node->ambient = node->a->ambient;
    }
    return node;
}

/* permutazione := fattore { [\cdot] fattore }
 *
 * Il prodotto si legge da sinistra a destra, ed è associativo: l'albero
 * pende a sinistra. Si ferma prima di una parentesi che racchiude un punto
 * solo, l'argomento di f(1), e prima di un numero. */
static PermNode *pg_read_perm(void) {
    PermNode *node = pg_read_factor();
    while (!syntax_error) {
        if (is_command("cdot")) next_token();
        else if (token.kind == T_NUM || !pg_starts_perm() || pg_argument_ahead()) break;
        chain_link();
        node = pg_node(PG_PRODUCT, node, pg_read_factor());
        node->ambient = pg_meet(node->a->ambient, node->b->ambient);
    }
    return node;
}

/* Legge, dal token corrente, un elenco di permutazioni separate da
 * virgole, e lo mette in node->item, con il loro ambiente comune in
 * node->ambient. Si ferma al primo token che, dopo un elemento, non è una
 * virgola. Con sets = 1 (i generatori di \langle ... \rangle, 45a) un
 * elemento può essere anche un insieme di permutazioni. */
static void pg_read_list(PermNode *node, int sets) {
    PermNode *items[PERM_POINTS * 8];
    node->count = 0;
    node->ambient = -1;
    for (;;) {
        if ((size_t)node->count == sizeof items / sizeof *items) { syntax("too many elements written in a set of permutations"); return; }
        PermNode *item = sets && pg_starts_set() ? pg_read_set() : pg_read_perm();
        if (!syntax_error && pg_sort(item) != PG_IS_PERM && pg_sort(item) != PG_IS_SET) syntax("a generator is a permutation or a set of permutations");
        node->ambient = pg_meet(node->ambient, item->ambient);
        items[node->count++] = item;
        if (!is_char(',') || syntax_error) break;
        next_token();
    }
    node->item = arena_alloc(sizeof *node->item * (size_t)node->count);
    if (!node->item) { syntax(OUT_OF_MEMORY); node->count = 0; return; }
    memcpy(node->item, items, sizeof *node->item * (size_t)node->count);
}

/* Ritorna 1 se, dal token corrente, prima della graffa che chiude
 * l'insieme viene \mid, fuori da ogni parentesi: allora l'insieme è
 * \{E \mid x \in S\}. Non sposta nulla. */
static int pg_mid_ahead(void) {
    PermState here = pg_save();
    int depth = 0, found = 0;
    while (token.kind != T_END && !syntax_error) {
        if (depth == 0 && is_command("mid")) { found = 1; break; }
        if (token.kind == T_OPEN || is_char('{') || is_char(ESCAPED + '{') || is_command("langle") || token.kind == T_ABS_OPEN) depth++;
        if (token.kind == T_CLOSE || is_char('}') || is_char(ESCAPED + '}') || is_command("rangle") || token.kind == T_ABS_CLOSE) {
            if (depth == 0) break;
            depth--;
        }
        next_token();
    }
    pg_restore(here);
    return found;
}

/* Ritorna 1 se il token corrente comincia una lettera seguita da \in. Non
 * sposta nulla. */
static int pg_binder_ahead(void) {
    char name[PERM_NAME];
    PermState here = pg_save();
    int binder = pg_letter(name) && is_command("in");
    pg_restore(here);
    return binder;
}

/* Le forme tra \{ e \}: i punti \{1, \ldots, n\}, un insieme con una
 * condizione, l'immagine \{E \mid x \in S\}, gli elementi scritti. Il
 * token corrente è \{. */
static PermNode *pg_read_braces(void) {
    char name[PERM_NAME];
    next_token();

    /* \{1, \ldots, n\} oppure \{1, 2, \ldots, n\}. */
    if (token.kind == T_NUM && token.value == 1) {
        PermState here = pg_save();
        next_token();
        int range = is_char(',');
        if (range) next_token();
        if (range && token.kind == T_NUM && token.value == 2) {
            next_token();
            range = is_char(',');
            if (range) next_token();
        }
        if (range && pg_command("ldots dots")) {
            next_token();
            expect_char(',', "after \\ldots a comma and the last point are needed");
            if (token.kind != T_NUM || token.value < 1 || token.value > PERM_POINTS) { syntax("the points go from 1 to n, with n from 1 to 32"); return pg_node(PG_RANGE, NULL, NULL); }
            PermNode *node = pg_node(PG_RANGE, NULL, NULL);
            node->value = token.value;
            pg_point_named(token.value);
            next_token();
            expect_char(ESCAPED + '}', "the brace \\} that closes the set is missing");
            return node;
        }
        pg_restore(here);
    }

    /* \{x \in S \mid F\}: la lettera vale dentro la condizione. */
    if (pg_binder_ahead()) {
        pg_letter(name);
        next_token();
        PermNode *domain = pg_read_set();
        if (!is_command("mid")) { syntax("\\mid is expected after the set of a set-builder"); return domain; }
        next_token();
        PermNode *node = pg_node(PG_FILTER, domain, NULL);
        node->slot = pg_bind(name, pg_element(pg_sort(domain)), domain->ambient);
        node->ambient = domain->ambient;
        node->b = pg_read_formula();
        pg_depth--;
        expect_char(ESCAPED + '}', "the brace \\} that closes the set is missing");
        return node;
    }

    /* \{E \mid x \in S\}: si legge prima la lettera e il suo insieme, poi
     * E con la lettera legata, poi si riprende dopo la graffa. */
    if (pg_mid_ahead()) {
        PermState start = pg_save();
        while (!is_command("mid") && !syntax_error) next_token();
        next_token();
        if (!pg_letter(name) || !is_command("in")) { syntax("after \\mid the letter and its set are expected: x \\in S"); return pg_node(PG_LIST, NULL, NULL); }
        next_token();
        PermNode *domain = pg_read_set();
        expect_char(ESCAPED + '}', "the brace \\} that closes the set is missing");
        PermState end = pg_save();
        if (syntax_error) return domain;

        parser_restore(start.parser);
        consumed = start.consumed;
        PermNode *node = pg_node(PG_IMAGE, domain, NULL);
        node->slot = pg_bind(name, pg_element(pg_sort(domain)), domain->ambient);
        node->b = pg_read_perm();
        node->ambient = node->b->ambient;
        pg_depth--;
        if (!is_command("mid")) syntax("the element written before \\mid must be a permutation");
        if (syntax_error) return node;
        parser_restore(end.parser);
        consumed = end.consumed;
        return node;
    }

    /* Gli elementi scritti; il token corrente è già il primo. */
    PermNode *node = pg_node(PG_LIST, NULL, NULL);
    pg_read_list(node, 0);
    expect_char(ESCAPED + '}', "the brace \\} that closes the set is missing");
    return node;
}

/* Legge un pedice numerico, _{n} o _n con una cifra sola, e ritorna n; 0
 * con l'errore annotato se manca. */
static long long pg_read_index(void) {
    if (!is_char('_')) { syntax("the group needs its index: \\mathbb{Z}_{n}"); return 0; }
    next_token();
    int braced = is_char('{');
    if (braced) next_token();
    if (token.kind != T_NUM || (!braced && token.digits > 1)) { syntax("the index is a number, in braces if it has more digits: \\mathbb{Z}_{12}"); return 0; }
    long long n = token.value;
    next_token();
    if (braced) expect_char('}', "the brace after the index is missing");
    return n;
}

/* Il numero dei punti su cui il motore fa agire il gruppo con un nome n
 * (46f): n per \mathrm{Sym}(n), \mathrm{Alt}(n), \mathbb{Z}_{n} e
 * \mathcal{U}(\mathbb{Z}_{n}), 8 per \mathrm{Q}_{8}, la somma dei fattori per
 * un prodotto diretto. Il capitolo 46 di main.c costruisce le azioni con
 * questa stessa funzione. Warning: checker.c ha la sua ck_pg_width(), con
 * gli stessi numeri; se cambiano qui, i certificati con direct vengono
 * respinti finché non cambiano anche là. */
static long long pg_width(const PermNode *n) {
    if (n->kind == PG_QUATERNION) return 8;
    if (n->kind == PG_DIRECT) return pg_width(n->a) + pg_width(n->b);
    return n->value;
}

/* Scrive in out la firma del gruppo con un nome n: "Q8", "Z12", "U15",
 * "S3", "A4", "(Z2xZ4)". Due scritture dello stesso gruppo hanno la
 * stessa firma, quindi lo stesso ambiente. Ritorna la lunghezza della
 * firma intera: se è almeno size la firma non ci sta, e non si usa.
 *
 * Perché il controllo: una firma troncata potrebbe coincidere con quella
 * di un altro gruppo, e gli elementi dei due gruppi verrebbero confrontati
 * come se fossero di un gruppo solo. */
static int pg_signature(const PermNode *n, char *out, size_t size) {
    char left[32], right[32];
    switch (n->kind) {
    case PG_QUATERNION: return snprintf(out, size, "Q8");
    case PG_RESIDUES: return snprintf(out, size, "Z%lld", n->value);
    case PG_UNITS: return snprintf(out, size, "U%lld", n->value);
    case PG_SYM: return snprintf(out, size, "S%lld", n->value);
    case PG_ALT: return snprintf(out, size, "A%lld", n->value);
    default:
        if (pg_signature(n->a, left, sizeof left) >= (int)sizeof left || pg_signature(n->b, right, sizeof right) >= (int)sizeof right)
            return (int)size;
        return snprintf(out, size, "(%sx%s)", left, right);
    }
}

/* Dà al gruppo con un nome n il suo ambiente (45b), lo stesso per la
 * stessa firma, e annota i punti su cui agisce. */
static void pg_named_ambient(PermNode *n) {
    char signature[32];
    long long width = pg_width(n);
    if (width > PERM_POINTS) { syntax("a group with a name acts on at most 32 points: a direct product of larger factors is out of reach"); return; }
    pg_point_named(width);
    if (pg_signature(n, signature, sizeof signature) >= (int)sizeof signature) { syntax("a direct product of this many factors is out of reach"); return; }
    for (int i = 0; i < pg_out->nameds; i++)
        if (strcmp(pg_out->named[i], signature) == 0) { n->ambient = i + 1; return; }
    if (pg_out->nameds == PERM_AMBIENTS) { syntax("too many different groups with a name in one statement"); return; }
    snprintf(pg_out->named[pg_out->nameds], sizeof pg_out->named[0], "%s", signature);
    n->ambient = ++pg_out->nameds;
}

/* gruppo con un nome := \mathrm{Q}_{8} | (\mathbb{Z}_{n}, +) | (\mathcal{U}(\mathbb{Z}_{n}), \cdot)
 *
 * Il token corrente è quello visto da pg_named_ahead(). */
static PermNode *pg_read_named(void) {
    char word[4];
    if (pg_mathrm("Q")) {
        pg_take_mathrm();
        PermNode *node = pg_node(PG_QUATERNION, NULL, NULL);
        if (pg_read_index() != 8 && !syntax_error) syntax("the quaternion group is \\mathrm{Q}_{8}");
        pg_named_ambient(node);
        return node;
    }
    next_token();
    int units = is_command("mathcal");
    PermNode *node = pg_node(units ? PG_UNITS : PG_RESIDUES, NULL, NULL);
    if (units) {
        if (!matrix_word(word, sizeof word) || strcmp(word, "U") != 0) { syntax("the group of the units is written (\\mathcal{U}(\\mathbb{Z}_{n}), \\cdot)"); return node; }
        next_token();
        if (token.kind != T_OPEN) { syntax("the group of the units is written (\\mathcal{U}(\\mathbb{Z}_{n}), \\cdot)"); return node; }
        next_token();
    }
    if (!is_command("mathbb") || !matrix_word(word, sizeof word) || strcmp(word, "Z") != 0) { syntax("a group of residues is written (\\mathbb{Z}_{n}, +) or (\\mathcal{U}(\\mathbb{Z}_{n}), \\cdot)"); return node; }
    next_token();
    node->value = pg_read_index();
    if (syntax_error) return node;
    if (node->value < 1 || node->value > PERM_POINTS) { syntax("the residues are taken modulo a number from 1 to 32"); return node; }
    if (units) {
        if (token.kind != T_CLOSE) { syntax("the parenthesis after \\mathbb{Z}_{n} is missing"); return node; }
        next_token();
    }
    if (!is_char(',')) { syntax("a group of residues names its operation: (\\mathbb{Z}_{n}, +)"); return node; }
    next_token();
    if (units ? !is_command("cdot") : !is_char('+')) { syntax(units ? "the units of \\mathbb{Z}_{n} form a group with \\cdot" : "the residues form a group with +"); return node; }
    next_token();
    if (token.kind != T_CLOSE) { syntax("the parenthesis that closes the group is missing"); return node; }
    next_token();
    pg_named_ambient(node);
    return node;
}

/* semplice := \mathrm{Sym}(n) | \mathrm{Alt}(n) | gruppo con un nome | lettera | \langle ... \rangle | \{ ... \} */
static PermNode *pg_read_simple_set(void) {
    char name[PERM_NAME];
    if (pg_named_ahead()) return pg_read_named();
    if (pg_mathrm("Sym") || pg_mathrm("Alt")) {
        PermNode *node = pg_node(pg_mathrm("Sym") ? PG_SYM : PG_ALT, NULL, NULL);
        pg_take_mathrm();
        if (token.kind != T_OPEN) { syntax("\\mathrm{Sym} and \\mathrm{Alt} need the degree in parentheses: \\mathrm{Sym}(4)"); return node; }
        next_token();
        if (token.kind != T_NUM || token.value < 1 || token.value > PERM_POINTS) { syntax("the degree of \\mathrm{Sym} and \\mathrm{Alt} is a number from 1 to 32"); return node; }
        node->value = token.value;
        pg_point_named(token.value);
        next_token();
        if (token.kind != T_CLOSE) syntax("the parenthesis after the degree is missing");
        else next_token();
        return node;
    }
    if (is_command("langle")) {
        PermNode *node = pg_node(PG_GENERATED, NULL, NULL);
        next_token();
        pg_read_list(node, 1);
        if (!is_command("rangle")) syntax("\\rangle is missing after the generators");
        else next_token();
        return node;
    }
    if (is_char(ESCAPED + '{')) return pg_read_braces();
    int slot = pg_letter(name) ? pg_find(name) : -1;
    if (slot < 0 || (pg_out->sort[slot] != PG_IS_SET && pg_out->sort[slot] != PG_IS_POINTS)) {
        syntax("a set is expected: \\mathrm{Sym}(n), \\mathrm{Alt}(n), \\langle ... \\rangle, \\{ ... \\}, or a letter defined as a set");
        return pg_node(PG_LIST, NULL, NULL);
    }
    PermNode *node = pg_node(PG_VAR, NULL, NULL);
    node->slot = slot;
    node->ambient = pg_out->ambient[slot];
    return node;
}

/* 1 se n può essere un fattore di un prodotto diretto (45b): un gruppo
 * con un nome, \mathrm{Sym}(n) o \mathrm{Alt}(n), di cui il motore sa su
 * quanti punti agisce. */
static int pg_is_factor(const PermNode *n) {
    return n->kind == PG_SYM || n->kind == PG_ALT || n->kind == PG_QUATERNION || n->kind == PG_RESIDUES ||
           n->kind == PG_UNITS || n->kind == PG_DIRECT;
}

/* prodotto := semplice { \times semplice }; il prodotto pende a sinistra. */
static PermNode *pg_read_product(void) {
    PermNode *node = pg_read_simple_set();
    while (is_command("times") && !syntax_error) {
        next_token();
        node = pg_node(PG_DIRECT, node, pg_read_simple_set());
        if (syntax_error) break;
        if (!pg_is_factor(node->a) || !pg_is_factor(node->b)) { syntax("\\times is read only between \\mathrm{Sym}(n), \\mathrm{Alt}(n) and the groups with a name"); break; }
        pg_named_ambient(node);
    }
    return node;
}

/* insieme := prodotto { \cap prodotto }, solo tra insiemi di permutazioni. */
static PermNode *pg_read_set(void) {
    PermNode *node = pg_read_product();
    while (is_command("cap") && !syntax_error) {
        next_token();
        node = pg_node(PG_CAP, node, pg_read_product());
        if (pg_sort(node->a) != PG_IS_SET || pg_sort(node->b) != PG_IS_SET) syntax("\\cap is read only between sets of permutations");
        node->ambient = pg_meet(node->a->ambient, node->b->ambient);
    }
    return node;
}

/* gruppo := insieme [ '/' insieme ]: un insieme di permutazioni, o il
 * quoziente di due (45a), che sta solo accanto a \cong e in |G / N|. */
static PermNode *pg_read_group(void) {
    PermNode *node = pg_read_set();
    if (!is_char('/') || syntax_error) return node;
    next_token();
    node = pg_node(PG_QUOTIENT, node, pg_read_set());
    if (!syntax_error && (pg_sort(node->a) != PG_IS_SET || pg_sort(node->b) != PG_IS_SET)) syntax("a quotient G / N is taken between sets of permutations");
    node->ambient = pg_meet(node->a->ambient, node->b->ambient);
    return node;
}

/* punto := intero | lettera | fattore '(' punto ')'
 *
 * Un intero qui è un punto, da 1 a PERM_POINTS. */
static PermNode *pg_read_point(void) {
    char name[PERM_NAME];
    if (token.kind == T_NUM) {
        if (token.value < 1 || token.value > PERM_POINTS) { syntax("a point is a number from 1 to 32"); return pg_node(PG_NUMBER, NULL, NULL); }
        PermNode *node = pg_node(PG_NUMBER, NULL, NULL);
        node->value = token.value;
        pg_point_named(token.value);
        next_token();
        return node;
    }
    int sort = pg_letter_sort();
    if (sort == PG_IS_POINT) {
        PermNode *node = pg_node(PG_VAR, NULL, NULL);
        pg_letter(name);
        node->slot = pg_find(name);
        return node;
    }
    if (sort == PG_IS_INTEGER) { syntax("a letter over \\mathbb{Z} or \\mathbb{N} stands only in an exponent, f^{k}"); return pg_node(PG_NUMBER, NULL, NULL); }
    if (!pg_starts_perm()) { syntax("a number is expected: an integer, |f|, |H|, f(i) or a letter over \\{1, \\ldots, n\\}"); return pg_node(PG_NUMBER, NULL, NULL); }
    PermNode *perm = pg_read_factor();
    if (token.kind != T_OPEN) { syntax("after a permutation, in a number, the point in parentheses is needed: f(1)"); return perm; }
    if (perm->ambient > 0) { syntax("the image of a point is read only for the permutations written by their points, not for the elements of a group with a name"); return perm; }
    next_token();
    PermNode *node = pg_node(PG_APPLY, perm, pg_read_point());
    if (token.kind != T_CLOSE) syntax("the parenthesis after the point is missing");
    else next_token();
    return node;
}

/* numero := intero | '|' (insieme | permutazione) '|' | punto */
static PermNode *pg_read_number(void) {
    if (is_char('|') || token.kind == T_ABS_OPEN) {
        int left = token.kind == T_ABS_OPEN;
        next_token();
        int set = pg_starts_set();
        PermNode *inside = set ? pg_read_group() : pg_read_perm(), *number;
        if (set && is_char(':') && !syntax_error) {
            /* |G : H|, l'indice (45a). */
            next_token();
            number = pg_node(PG_INDEX, inside, pg_read_set());
            if (!syntax_error && (pg_sort(number->a) != PG_IS_SET || pg_sort(number->b) != PG_IS_SET)) syntax("the index |G : H| is taken between sets of permutations");
            pg_meet(number->a->ambient, number->b->ambient);
        } else number = pg_node(set ? PG_CARD : PG_ORDER, inside, NULL);
        if (left ? token.kind != T_ABS_CLOSE : !is_char('|')) { syntax("the bar that closes |...| is missing"); return inside; }
        next_token();
        return number;
    }
    if (token.kind == T_NUM) {
        PermNode *node = pg_node(PG_NUMBER, NULL, NULL);
        node->value = token.value;
        next_token();
        return node;
    }
    return pg_read_point();
}

/* atomo, primo caso: due insiemi dello stesso tipo e la relazione; o due
 * gruppi e \cong (45a), dove un membro può essere un quoziente e i due
 * ambienti possono differire (l'isomorfismo non guarda come sono scritti). */
static PermNode *pg_read_set_atom(void) {
    PermNode *left = pg_read_group();
    PermKind kind;
    int swap = 0;
    if (is_char('=')) kind = PG_SAME;
    else if (pg_command("neq ne")) kind = PG_OTHER;
    else if (is_command("subseteq")) kind = PG_SUBSET;
    else if (is_command("subsetneq")) kind = PG_PROPER;
    else if (is_command("supseteq")) { kind = PG_SUBSET; swap = 1; }
    else if (is_command("supsetneq")) { kind = PG_PROPER; swap = 1; }
    else if (pg_command("le leq")) kind = PG_SUBGROUP;
    else if (pg_command("trianglelefteq unlhd")) kind = PG_NORMAL;
    else if (pg_command("cong simeq")) kind = PG_ISO;
    else if (is_command("ncong")) kind = PG_NONISO;
    else if (is_command("not")) {
        next_token();
        if (!pg_command("cong simeq")) { syntax("\\not is written before \\cong or \\simeq; a negated formula is \\lnot (...)"); return left; }
        kind = PG_NONISO;
    } else { syntax("a relation between sets is expected: =, \\neq, \\subseteq, \\subsetneq, \\le, \\trianglelefteq or \\cong"); return left; }
    next_token();
    if (kind == PG_ISO || kind == PG_NONISO) {
        PermNode *right = pg_read_group();
        if (!syntax_error && (pg_sort(left) == PG_IS_POINTS || pg_sort(right) == PG_IS_POINTS)) syntax("\\cong compares groups of permutations, not sets of points");
        return pg_node(kind, left, right);
    }
    if (pg_sort(left) == PG_IS_QUOTIENT) { syntax("a quotient G / N stands only beside \\cong or in |G / N|"); return left; }
    PermNode *right = pg_read_set();
    if (!syntax_error && pg_sort(left) != pg_sort(right)) syntax("a set of permutations is compared with a set of points");
    if (!syntax_error && (kind == PG_SUBGROUP || kind == PG_NORMAL) && pg_sort(left) != PG_IS_SET) syntax("\\le and \\trianglelefteq relate sets of permutations");
    pg_meet(left->ambient, right->ambient);
    return swap ? pg_node(kind, right, left) : pg_node(kind, left, right);
}

/* atomo, secondo caso: una permutazione, e un'altra o un insieme. */
static PermNode *pg_read_perm_atom(void) {
    PermNode *left = pg_read_perm();
    if (syntax_error) return left;
    if (is_char('=') || pg_command("neq ne")) {
        PermKind kind = is_char('=') ? PG_EQUAL : PG_DIFFERENT;
        next_token();
        PermNode *node = pg_node(kind, left, pg_read_perm());
        pg_meet(left->ambient, node->b->ambient);
        return node;
    }
    if (pg_command("in notin")) {
        PermKind kind = is_command("in") ? PG_IN : PG_NOTIN;
        next_token();
        PermNode *set = pg_read_set();
        if (!syntax_error && pg_sort(set) != PG_IS_SET) syntax("a permutation belongs to a set of permutations, not of points");
        pg_meet(left->ambient, set->ambient);
        return pg_node(kind, left, set);
    }
    syntax("a relation is expected after the permutation: =, \\neq, \\in or \\notin");
    return left;
}

/* atomo, terzo caso: due numeri e la relazione. */
static PermNode *pg_read_number_atom(void) {
    PermNode *left = pg_read_number();
    PermRelation relation;
    int swap = 0;
    if (is_char('=')) relation = PG_REL_EQ;
    else if (pg_command("neq ne")) relation = PG_REL_NE;
    else if (is_char('<')) relation = PG_REL_LT;
    else if (pg_command("le leq")) relation = PG_REL_LE;
    else if (is_char('>')) { relation = PG_REL_LT; swap = 1; }
    else if (pg_command("ge geq")) { relation = PG_REL_LE; swap = 1; }
    else if (is_command("mid")) relation = PG_REL_DIVIDES;
    else if (is_command("nmid")) relation = PG_REL_NDIVIDES;
    else { syntax("a relation between numbers is expected: =, \\neq, <, \\le, >, \\ge, \\mid"); return left; }
    next_token();
    PermNode *right = pg_read_number();
    PermNode *node = swap ? pg_node(PG_COMPARE, right, left) : pg_node(PG_COMPARE, left, right);
    node->value = relation;
    return node;
}

/* Ritorna 1 se il token corrente può seguire una formula: un connettivo,
 * una parentesi o una graffa che chiude, la fine. */
static int pg_formula_follows(void) {
    return token.kind == T_END || token.kind == T_CLOSE || is_char(ESCAPED + '}') ||
           pg_command("land wedge lor vee implies Rightarrow iff Leftrightarrow");
}

/* atomo := confronto tra insiemi | tra permutazioni | tra numeri
 *
 * Vedi le ambiguità in testa al capitolo: se la lettura come permutazione
 * non riesce si riprova come numero, e l'errore che resta è quello della
 * lettura arrivata più avanti. */
static PermNode *pg_read_atom(void) {
    if (pg_starts_set()) return pg_read_set_atom();
    if (!pg_starts_perm()) return pg_read_number_atom();
    PermState start = pg_save();
    PermNode *node = pg_read_perm_atom();
    if (!syntax_error && pg_formula_follows()) return node;
    if (!syntax_error) syntax("after a comparison a connective, a closing parenthesis or brace, or the end is expected");
    const char *problem = syntax_error, *where = syntax_where;
    pg_restore(start);
    node = pg_read_number_atom();
    if (syntax_error && where > syntax_where) { syntax_error = problem; syntax_where = where; }
    return node;
}

/* dominio := insieme | \mathbb{Z} | \mathbb{N} | \mathbb{N}_{0} */
static PermNode *pg_read_domain(void) {
    char word[4];
    if (!is_command("mathbb")) return pg_read_set();
    PermNode *node = pg_node(PG_INTEGERS, NULL, NULL);
    if (!matrix_word(word, sizeof word) || (strcmp(word, "Z") != 0 && strcmp(word, "N") != 0)) { syntax("a quantifier over numbers ranges over \\mathbb{Z}, \\mathbb{N} or \\mathbb{N}_{0}"); return node; }
    node->value = word[0] == 'Z' ? PG_Z : PG_N;
    next_token();
    if (node->value == PG_N && is_char('_')) {
        next_token();
        int braced = is_char('{');
        if (braced) next_token();
        if (token.kind != T_NUM || token.value != 0) { syntax("the only subscript of \\mathbb{N} is 0"); return node; }
        next_token();
        if (braced) expect_char('}', "the brace after \\mathbb{N}_{0} is missing");
        node->value = PG_N0;
    }
    return node;
}

/* quantificatore := (\forall | \exists) lettera { ',' lettera } \in dominio unaria
 *
 * Il dominio si legge prima di legare le lettere, che non vi compaiono;
 * \forall x, y \in S diventa \forall x \in S\ \forall y \in S, con lo
 * stesso nodo per il dominio. */
static PermNode *pg_read_quantifier(void) {
    PermKind kind = is_command("exists") ? PG_EXISTS : PG_FORALL;
    char names[8][PERM_NAME];
    int count = 0, slot[8];
    do {
        next_token();
        if (count == 8 || !pg_letter(names[count])) { syntax("a quantifier names one letter or a few, separated by commas"); return pg_node(PG_ID, NULL, NULL); }
        count++;
    } while (is_char(','));
    PermNode *domain;
    if (pg_command("le leq trianglelefteq unlhd")) {
        /* \forall H \le G: i sottogruppi di G (45a), o i soli normali. */
        int normal = pg_command("trianglelefteq unlhd");
        next_token();
        domain = pg_node(PG_SUBGROUPS, pg_read_set(), NULL);
        domain->value = normal;
        domain->ambient = domain->a->ambient;
        if (!syntax_error && pg_sort(domain->a) != PG_IS_SET) syntax("the subgroups are those of a set of permutations");
    } else {
        if (!is_command("in")) { syntax("a quantified letter needs its set: \\forall x \\in S, or \\forall H \\le G"); return pg_node(PG_ID, NULL, NULL); }
        next_token();
        domain = pg_read_domain();
    }
    if (syntax_error) return domain;
    if (pg_sort(domain) != PG_IS_SET && pg_sort(domain) != PG_IS_POINTS && pg_sort(domain) != PG_IS_DOMAIN && pg_sort(domain) != PG_IS_SUBGROUPS) { syntax("a quantifier ranges over a set"); return domain; }
    PermSort sort = pg_element(pg_sort(domain));
    for (int i = 0; i < count; i++) slot[i] = pg_bind(names[i], sort, domain->ambient);
    PermNode *node = pg_read_unary();
    pg_depth -= count;
    for (int i = count - 1; i >= 0; i--) {
        node = pg_node(kind, domain, node);
        node->slot = slot[i];
    }
    return node;
}

/* unaria := (\lnot | \neg) unaria | quantificatore | '(' formula ')' | atomo
 *
 * Ogni nodo letto qui ricorda il suo testo, per la dimostrazione scritta. */
static PermNode *pg_read_unary(void) {
    const char *from = token.start;
    PermNode *node;
    if (pg_command("lnot neg")) {
        next_token();
        node = pg_node(PG_NOT, pg_read_unary(), NULL);
    } else if (pg_command("forall exists")) node = pg_read_quantifier();
    else {
        node = NULL;
        if (token.kind == T_OPEN && !pg_cycle_ahead() && !pg_named_ahead()) {
            /* Una formula tra parentesi, se dopo la chiusa viene ciò che
             * segue una formula; altrimenti la parentesi è di un atomo. */
            PermState start = pg_save();
            next_token();
            node = pg_read_formula();
            if (!syntax_error && token.kind == T_CLOSE) {
                next_token();
                if (!pg_formula_follows()) node = NULL;
            } else node = NULL;
            if (!node) {
                const char *problem = syntax_error, *where = syntax_where;
                pg_restore(start);
                node = pg_read_atom();
                if (syntax_error && problem && where > syntax_where) { syntax_error = problem; syntax_where = where; }
            }
        } else node = pg_read_atom();
    }
    node->from = from;
    node->length = (int)(consumed - from);
    return node;
}

/* Il nodo del connettivo kind tra left e right, con il suo testo: va
 * dall'inizio di left alla fine di ciò che è stato letto. La dimostrazione
 * scritta cita le affermazioni con il loro testo, anche quando sono una
 * disgiunzione o un'implicazione. */
static PermNode *pg_join(PermKind kind, PermNode *left, PermNode *right) {
    PermNode *node = pg_node(kind, left, right);
    node->from = left->from;
    node->length = (int)(consumed - left->from);
    return node;
}

/* congiunzione, disgiunzione, implicazione, formula: le regole dei
 * connettivi, dalla precedenza più alta alla più bassa. */
static PermNode *pg_read_conjunction(void) {
    PermNode *node = pg_read_unary();
    while (pg_command("land wedge") && !syntax_error) {
        next_token();
        chain_link();
        node = pg_join(PG_AND, node, pg_read_unary());
    }
    return node;
}

static PermNode *pg_read_disjunction(void) {
    PermNode *node = pg_read_conjunction();
    while (pg_command("lor vee") && !syntax_error) {
        next_token();
        chain_link();
        node = pg_join(PG_OR, node, pg_read_conjunction());
    }
    return node;
}

static PermNode *pg_read_implication(void) {
    PermNode *node = pg_read_disjunction();
    if (pg_command("implies Rightarrow") && !syntax_error) {
        next_token();
        node = pg_join(PG_IMPLIES, node, pg_read_implication());
    }
    return node;
}

static PermNode *pg_read_formula(void) {
    PermNode *node = pg_read_implication();
    while (pg_command("iff Leftrightarrow") && !syntax_error) {
        next_token();
        chain_link();
        node = pg_join(PG_IFF, node, pg_read_implication());
    }
    return node;
}

/* Ritorna 1 se il token corrente comincia una definizione: una lettera non
 * legata seguita da '='. Non sposta nulla. */
static int pg_defines(void) {
    char name[PERM_NAME];
    PermState here = pg_save();
    int definition = pg_letter(name) && !syntax_error && pg_find(name) < 0 && is_char('=');
    pg_restore(here);
    return definition;
}

/* enunciato := [ ipotesi \implies ] formula
 *
 * Le ipotesi con le definizioni (vedi in testa al capitolo): ogni
 * definizione diventa un nodo PG_LET che racchiude tutto ciò che segue;
 * le altre ipotesi, unite da \land, diventano la premessa di
 * un'implicazione, dentro le definizioni. Senza una definizione in testa
 * l'enunciato è una formula qualsiasi. */
static PermNode *pg_read_statement(void) {
    PermState start = pg_save();
    int parenthesis = token.kind == T_OPEN;
    if (parenthesis) next_token();
    if (!pg_defines()) { pg_restore(start); return pg_read_formula(); }

    PermNode *lets[PERM_SLOTS], *hypothesis = NULL;
    int count = 0;
    for (;;) {
        char name[PERM_NAME];
        if (pg_defines()) {
            pg_letter(name);
            next_token();
            int set = pg_starts_set();
            PermNode *value = set ? pg_read_set() : pg_read_perm();
            if (syntax_error) return value;
            PermNode *let = pg_node(PG_LET, value, NULL);
            let->slot = pg_bind(name, set ? pg_sort(value) : PG_IS_PERM, value->ambient);
            pg_out->defined[let->slot] = 1;
            lets[count++] = let;
        } else {
            /* La congiunzione delle ipotesi resta senza testo: tra
             * un'ipotesi e l'altra possono stare definizioni, e la
             * dimostrazione ne scrive le parti una per una. */
            PermNode *condition = pg_read_unary();
            hypothesis = hypothesis ? pg_node(PG_AND, hypothesis, condition) : condition;
        }
        if (syntax_error || !pg_command("land wedge")) break;
        next_token();
    }
    if (syntax_error) return pg_node(PG_ID, NULL, NULL);
    if (parenthesis) {
        if (token.kind != T_CLOSE) { syntax("the parenthesis that closes the definitions is missing"); return pg_node(PG_ID, NULL, NULL); }
        next_token();
    }
    if (!pg_command("implies Rightarrow")) { syntax("after the definitions \\implies and the claim are needed"); return pg_node(PG_ID, NULL, NULL); }
    next_token();
    PermNode *body = pg_read_formula();
    if (hypothesis) body = pg_node(PG_IMPLIES, hypothesis, body);
    for (int i = count - 1; i >= 0; i--) {
        lets[i]->b = body;
        body = lets[i];
    }
    return body;
}

/* Analizza text come enunciato sulle permutazioni (la grammatica è in testa
 * al capitolo) e lo mette in *out. Ritorna 1 se riesce; altrimenti ritorna
 * 0 e syntax_error dice perché. */
static int parse_permutation_statement(const char *text, PermStatement *out) {
    memset(out, 0, sizeof *out);
    pg_out = out;
    pg_depth = 0;
    syntax_error = NULL;
    cursor = text;
    next_token();

    /* Due cifre separate solo da spazi: LaTeX le stampa attaccate, come un
     * numero solo (vedi in testa al capitolo). */
    for (const char *p = text; *p; p++) {
        const char *next = p + 1;
        if (!isdigit((unsigned char)*p) || !isspace((unsigned char)*next)) continue;
        while (isspace((unsigned char)*next)) next++;
        if (isdigit((unsigned char)*next)) { syntax("two numbers written one after the other: the points of a cycle are separated by \\,"); return 0; }
    }

    out->root = pg_read_statement();
    if (!syntax_error && token.kind != T_END) syntax("unexpected text after the statement");
    if (out->degree == 0) out->degree = 1;
    return syntax_error == NULL;
}
