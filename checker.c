/* =============================================================================
 * checker: verificatore indipendente dei certificati di mathresearcher
 * =============================================================================
 *
 * COSA FA
 *
 * mathresearcher (main.c) cerca le dimostrazioni. Quando ne trova una per
 * induzione scrive un certificato: l'enunciato e un solo dato in più, che
 * basta a ricontrollare il passo induttivo senza rifare la ricerca. Per un
 * enunciato sugli insiemi il certificato è il solo enunciato, e questo
 * programma lo decide da capo (capitolo 10). Per un enunciato su insiemi
 * qualsiasi, con operazioni, applicazioni e relazioni di cui si sa solo ciò
 * che dicono le ipotesi, il certificato è un modello finito, su cui si
 * calcola, oppure i nomi e le istanze di una dimostrazione per assurdo, di
 * cui si controlla che portino a una contraddizione (capitolo 11). Per una
 * disequazione, un'equazione o un insieme di soluzioni in una variabile
 * reale il certificato è la tabella dei segni, di cui si ricontrolla ogni
 * riga (capitolo 12). Per una derivata, una primitiva o un integrale
 * definito il certificato porta le espressioni, e questo programma deriva da
 * sé, con regole sue (capitolo 13). Per un limite il certificato è
 * l'enunciato con la sostituzione e l'ordine degli sviluppi in serie, che
 * questo programma rifà da sé (capitolo 14). Per un enunciato su matrici di
 * numeri razionali scritte per esteso il certificato è l'enunciato con un
 * testimone per ogni determinante, rango e inversa, e questo programma ne
 * ricalcola i due membri con soli prodotti; con una lettera negli elementi è
 * lo sviluppo di un determinante in un polinomio; per un sistema lineare è
 * l'insieme delle soluzioni con i testimoni che lo fanno ricontrollare
 * moltiplicando (capitolo 17). Il resto di
 * questo commento riguarda le induzioni; i teoremi degli altri tipi sono più
 * sotto. Questo programma legge il certificato e risponde:
 *
 *   - ACCETTATO: tutti i controlli sono riusciti;
 *   - RESPINTO: un controllo è fallito, il certificato non dimostra nulla;
 *   - NON CONTROLLABILE: il certificato usa qualcosa che questo programma non
 *     conosce, i numeri sono troppo grandi, o è finito il budget dato per
 *     ricalcolare un modello (--model-steps, il terzo argomento di
 *     ck_check()). Non è un sì.
 *
 * Trovare una dimostrazione è difficile, controllarla è facile: qui non c'è
 * nessuna ricerca, solo somme, prodotti e divisioni di polinomi, catene di
 * Sturm e il confronto di due risultati. Per questo il programma è piccolo,
 * e lo si può leggere tutto.
 *
 * PERCHÉ È UN FILE A PARTE
 *
 * Chi controlla non deve condividere codice con chi ha prodotto: un errore
 * nell'aritmetica di main.c, usata da tutti e due, li farebbe sbagliare
 * nello stesso modo. Questo file non include main.c e non ne usa nulla; ha i
 * suoi numeri, i suoi polinomi, il suo lettore. Che in main.c ci sia
 * un'altra somma di polinomi è voluto. main.c include questo file, per
 * chiamare ck_check(), e mai il contrario: tutti i nomi qui cominciano con
 * ck_ (Ck per i tipi, CK_ per le costanti), e il file si compila anche da
 * solo.
 *
 * Un certificato binomial afferma per quali numerosità positive esiste uno
 * stimatore non distorto della funzione indicata, osservando un conteggio
 * binomiale di parametro variabile su tutto (0,1). Il capitolo 21 verifica
 * anche il dominio della funzione originale prima delle cancellazioni.
 * Con finite-estimation (21b) certifica l’esistenza e i valori di uno
 * stimatore uniformemente di varianza minima fra tutti i non distorti,
 * oppure la sua impossibilità, per le masse polinomiali dichiarate.
 * Con quantile-risk controlla i quantili che ordinano il rischio di
 * traslazione e, per una legge a posteriori integrabile, le azioni di Bayes.
 * Con bernoulli-blocks certifica lo stimatore a varianza minima di una
 * probabilità di evento su due conteggi o di una potenza intera di p,
 * per tutti i campioni e i parametri interi ammissibili (21d). Con
 * affine-competitor verifica un concorrente che riduce il rischio quadratico
 * o la sua inesistenza fra le regole affini per tutte le leggi a varianza finita (21e).
 * Con order-interval controlla la copertura esatta 1-p degli intervalli per posizione o
 * scala da un estremo iid, e la lunghezza minima per le richieste di posizione
 * con la curvatura appropriata, oppure il quantile di livello p dell'estremo (21f).
 * Con cdf-integral certifica il valore
 * dell'integrale sulla retta della differenza di una stessa ripartizione
 * in due argomenti affini di uguale pendenza razionale non nulla (21g).
 * Con binomial-mean controlla l'attesa di un polinomio nel conteggio di
 * successi, verificando i divisori dell'espressione prima di semplificarla (21h).
 * Con transport-cost certifica l'infimo di E[h(X-Y)] su tutte le leggi
 * con le due marginali reali date e primo momento assoluto finito (21i).
 * Con tail-expectation scrive l'attesa, anche condizionata, di un polinomio
 * mediante le code della legge; richiede il momento assoluto del suo grado,
 * salvo il caso affine ordinario con media definita in senso esteso (21j).
 * Thinning ricontrolla la legge del conteggio dopo una selezione binomiale
 * indipendente di ogni evento, per tutti i parametri della famiglia (21k).
 * Quadratic-set certifica tutte le soluzioni reali di P(x)<=0, per ogni
 * valore reale degli altri coefficienti. Nel modello normale certifica
 * l'insieme di confidenza esatto sul dominio di varianza positiva, anche
 * per un contrasto normale con varianza stimata dal campione (21l).
 * Beta-update certifica le forme aggiornate dopo conteggi interi non negativi
 * e la media a posteriori di un polinomio, per entrambe le forme positive (21m).
 *
 * IL CERTIFICATO
 *
 * È un testo, una riga per voce:
 *
 *     certificate induction
 *     variable n
 *     base 1
 *     statement (= (sum k 1 n k) (/ (* n (+ n 1)) 2))
 *     factor 1
 *     end
 *
 * Le espressioni sono scritte con l'operatore davanti e tutte le parentesi,
 * così leggerle non richiede regole di precedenza (capitolo 6). Le voci
 * facoltative sono "sequence" e "define", che definiscono una successione
 * (per ricorrenza, o con una formula), "generic" e "defined", descritte più
 * sotto, e "brick", che suggerisce un fattore in cui scomporre gli argomenti
 * dei logaritmi (capitolo 8, 8g): un suggerimento non può far accettare il
 * falso, perché ogni scomposizione usata è controllata con una divisione.
 *
 * IL TEOREMA CHE UN CERTIFICATO ACCETTATO DIMOSTRA
 *
 * Sia L = R l'enunciato, n la variabile, b il caso base. Diciamo che
 * l'enunciato è definito per un valore di n (e dei parametri) se, nel
 * calcolo dei due membri,
 *
 *   - nessuna divisione ha il divisore nullo (una potenza con esponente
 *     negativo è una divisione),
 *   - nessuna potenza con l'esponente che dipende da n ha la base nulla, e
 *   - ogni logaritmo (ln a) ha l'argomento positivo; per (lnabs a), il
 *     logaritmo del valore assoluto, basta che l'argomento non sia zero.
 *
 * Il teorema:
 *
 *     Per ogni intero n >= b e per ogni valore dei parametri tali che
 *       (a) l'enunciato è definito per tutti i valori da b a n, e
 *       (b) ogni espressione "generic" è definita e diversa da zero,
 *     vale L = R.
 *
 * Senza la voce "defined" il certificato NON dice che l'enunciato è
 * definito: quella è un'ipotesi del teorema, e resta da stabilire a chi lo
 * usa. (n - 50)/(n - 50) = 1 ha un certificato valido: dice che i due membri
 * sono uguali per n da 1 a 49. Da 50 in su il teorema non dice più nulla,
 * perché in 50 l'enunciato non è definito.
 *
 * LA VOCE "defined"
 *
 *     defined x 2 y (/ 1 2)
 *
 * afferma in più: con i parametri a questi valori (x = 2, y = 1/2; senza
 * parametri la voce è la sola parola) l'enunciato è definito per ogni
 * intero n >= b, e le espressioni "generic" sono definite e diverse da zero.
 * Se il certificato è accettato, l'ipotesi del teorema è dunque soddisfatta
 * in quel punto, e ne segue un enunciato senza riserve:
 *
 *     Con i parametri a quei valori, per ogni intero n >= b i due membri
 *     sono definiti e uguali.
 *
 * Per un enunciato senza parametri è tutto ciò che c'è da dire. Con i
 * parametri dice che il teorema non è vuoto: c'è almeno un punto in cui vale
 * per ogni n. Come lo si controlla è nel capitolo 9. Se un divisore si
 * annulla per qualche n il certificato è respinto; se le regole del capitolo
 * 9 non bastano a decidere, non è controllabile, e chi l'ha scritto può
 * riproporlo senza la voce.
 *
 * COME LO SI CONTROLLA
 *
 * Sia D(n) = L - R. Scritta come frazione, D(n) = N0/D0; con n + 1 al posto
 * di n, D(n+1) = N1/D1. Il certificato porta una frazione W = Wn/Wd, il
 * "fattore", e afferma che D(n+1) = W D(n). I controlli sono tre.
 *
 *   1. Caso base: con n = b il numeratore di L - R è il polinomio nullo.
 *   2. Passo: N1 D0 Wd = Wn N0 D1, come polinomi. È D(n+1) = W D(n) senza
 *      denominatori: si sviluppano i due prodotti e si confrontano.
 *   3. Wd non può annullarsi dove l'enunciato è definito: Wd divide una
 *      potenza di D0 D1 G, dove G è il prodotto delle espressioni "generic"
 *      e delle potenze di numeri primi, come 2^n, che non valgono mai zero.
 *
 * Perché bastano. Si fissi n >= b con l'enunciato definito da b a n + 1 e
 * vero in n: allora N0 = 0, mentre D0 e D1 non sono zero, e quindi nemmeno
 * Wd lo è (controllo 3). Dal controllo 2, N1 D0 Wd = 0, cioè N1 = 0:
 * l'enunciato vale in n + 1. Con il caso base, è il principio di induzione.
 *
 * Il controllo 3 è ciò che impedisce il trucco più semplice: prendere
 * W = D(n+1)/D(n), che soddisfa sempre il controllo 2 ma ha a denominatore
 * proprio la quantità che l'ipotesi induttiva dice nulla.
 *
 * Con i logaritmi la voce "defined" non è ancora controllabile: servirebbe
 * stabilire il segno degli argomenti.
 *
 * LE DISUGUAGLIANZE
 *
 * L'enunciato può essere anche (>= L R), (> L R), (<= L R) o (< L R).
 * Allora, al posto di factor, il certificato porta "start s", con s >= b, e
 * "step U V P T": D(n) è il membro maggiore meno l'altro, e il passo è
 * l'identità U D(n+1) = V D(n) + P T. I casi da b a s si controllano uno
 * per uno, con i numeri; U, V e P sono polinomi in n, e i loro segni si
 * decidono su tutti gli interi da s in su con un conto finito (il limite
 * delle radici di Cauchy); T è un prodotto di quantità positive, come 2^n
 * e n!. I controlli e il loro perché sono nella sezione 15b. Il teorema:
 *
 *     Per ogni intero n >= b e per ogni valore dei parametri tali che
 *     l'enunciato sia definito per tutti i valori da b a n, vale la
 *     disuguaglianza.
 *
 * Con la voce "defined", controllata come per le uguaglianze, l'enunciato è
 * definito per ogni n >= b, e la disuguaglianza vale per ogni n >= b.
 *
 * Le somme e le potenze. Una somma fino a n non ha una formula, ma non
 * serve: la si tratta come una lettera X, e la somma fino a n + 1 è X più il
 * termine nuovo. Lo stesso per un prodotto, per 2^n (con 2^{n+1} = 2 2^n) e
 * per i termini di una ricorrenza. Un'uguaglianza tra polinomi in cui X è
 * una lettera qualsiasi vale in particolare quando X è la somma vera: per
 * questo trattare queste quantità come indipendenti non può far accettare
 * il falso. Può far respingere il vero, se la dimostrazione usa un legame
 * tra loro che qui non si vede.
 *
 * I TEOREMI DEGLI ALTRI CERTIFICATI
 *
 *   - "certificate sets" (capitolo 10): l'enunciato vale per ogni scelta
 *     degli insiemi indicati dalle lettere.
 *   - "certificate counterexample" (capitolo 11, 11a): l'enunciato su insiemi
 *     qualsiasi è falso nell'interpretazione finita data dalle tabelle; non
 *     vale quindi per ogni scelta degli insiemi e dei simboli.
 *   - "certificate example" (11b): esistono degli insiemi, con il numero di
 *     elementi indicato, e dei simboli per cui l'enunciato vale.
 *     I contesti dei quantificatori e le tabelle sono dinamici; memoria o
 *     lavoro insufficienti danno la terza risposta, non un'accettazione.
 *   - "certificate structure" (11c): l'enunciato vale per ogni scelta degli
 *     insiemi, finiti o infiniti, anche vuoti, e di un'interpretazione dei
 *     simboli dichiarati (un elemento per un elemento con un nome, una
 *     funzione per un'applicazione, un sottoinsieme per una parte o una
 *     relazione). Nei tre teoremi un quantificatore su parti dell'enunciato,
 *     forallpart o existspart (11g), vuol dire "per ogni" o "esiste" un
 *     sottoinsieme qualsiasi dell'insieme, vuoto e insieme intero compresi;
 *     e (equipotent A B) (11j) "c'è una biiezione da A a B", senza che una
 *     voce usi l'assioma della scelta.
 *   - "certificate saturation" (11m): lo stesso teorema di structure,
 *     attraverso clausificazione ricostruita e passi espliciti di
 *     risoluzione, superposizione e fattorizzazione fino alla clausola vuota.
 *     Puo introdurre nomi proposizionali per chiusure universali di
 *     componenti e separare gruppi a variabili disgiunte. Ogni modello
 *     dell'enunciato negato si estende alle nuove definizioni: un'eventuale
 *     clausola vuota continua a escludere tutti i controesempi originali.
 *     Le formule con quantificatori su parti possono restare astratte;
 *     comprehend ne aggiunge istanze universali con comprensioni esplicite.
 *     Un'equipotenza tra due insiemi diventa una proposizione nuova, che
 *     implica che due funzioni nuove si disfano a vicenda (11m-e): così in
 *     una refutazione l'equipotenza si può usare. Per dimostrarla il
 *     certificato deve esibire la biiezione: biject dà due termini, e la
 *     proposizione segue se quei termini si disfano a vicenda tra i due
 *     insiemi, cosa che i passi devono poi mostrare (11m-f).
 *     Non assume un principio induttivo: deve comparire nell'enunciato.
 *     Il controllo non cerca genitori, sostituzioni o unificatori.
 *   - "certificate signs" (capitolo 12): con C la condizione nella variabile
 *     x, e un confronto che vale in x solo dove i suoi due membri sono
 *     definiti, "per ogni x in D vale C", "esiste x in D in cui C non vale",
 *     "esiste x in D in cui vale C" o "per nessun x in D vale C", con D i
 *     reali o i razionali, secondo ciò che il certificato afferma; oppure
 *     "per ogni x reale, C(x) vale se e solo se valgono le soluzioni scritte
 *     W(x)". Il teorema esatto è in testa al capitolo 12.
 *   - "certificate derivative" (capitolo 13): per ogni valore dei parametri,
 *     in ogni x in cui la funzione F è regolare (definita, con i radicandi
 *     diversi da zero) e G è definita, F è derivabile k volte e
 *     F^(k)(x) = G(x); per una derivata n-esima, per ogni intero n >= n0,
 *     dove F e G(n0, x), ..., G(n, x) sono regolari.
 *   - "certificate antiderivative": su ogni intervallo aperto in cui la
 *     primitiva F è regolare e f è definita, le primitive di f sono le F + c.
 *   - "certificate integral": f è continua su [a, b] e il suo integrale da
 *     a a b vale V. "global-integral" attesta lo stesso risultato per tutti
 *     i parametri reali, con funzioni regolari ovunque (13e).
 *   - "certificate limit" (capitolo 14): da ogni lato del punto la funzione,
 *     preso il suo dominio naturale, o non ha valori in un intorno bucato, o
 *     li ha tutti e ha un limite; e il limite nel punto, dentro il dominio,
 *     è (o non è, o non esiste) ciò che il certificato afferma. Il teorema
 *     esatto, con ciò che si cita senza dimostrarlo (il teorema di Taylor con
 *     il resto di Peano, la scala delle crescite), è in testa al capitolo 14.
 *   - "certificate matrices" (capitolo 17): i due membri dell'enunciato,
 *     espressioni tra matrici di numeri razionali scritte per esteso, hanno
 *     un valore, cioè ogni loro operazione è definita, e tra i due valori la
 *     relazione scritta vale, oppure non vale, secondo ciò che il
 *     certificato afferma. Con la voce letters: per ogni valore reale dato
 *     alle lettere dichiarate, i due membri, che hanno quelle lettere negli
 *     elementi, hanno un valore e i due valori sono uguali (17d). Con anche
 *     la voce where, che scrive un polinomio nelle lettere: lo stesso, ma
 *     solo per i valori delle lettere che non annullano quel polinomio; lì
 *     i membri possono dividere per lui e nominare il rango e l'inversa
 *     (17d). Se l'enunciato parla dell'insieme delle soluzioni di un
 *     sistema lineare A x = b: quell'insieme è, o non è, l'insieme scritto
 *     (vuoto, un vettore, i vettori p + U t), oppure contiene, o non
 *     contiene, un vettore dato, secondo ciò che il certificato afferma, e
 *     con le lettere negli stessi valori di cui si è detto (17f). La
 *     notazione, con il significato di ogni parola, è in testa al capitolo
 *     17.
 *   - "certificate partial" (capitolo 18): ogni termine è una derivata
 *     parziale, anche mista, di una funzione di più lettere, e vale la sua
 *     formula G in ogni punto in cui la funzione è regolare e G è definita;
 *     con un punto, lì la funzione è regolare, e il termine è il numero
 *     G(P). Ogni tesi L = R vale dove i termini che nomina esistono e i due
 *     membri sono definiti. Una tesi con un confronto, L < R, L <= R o L
 *     diverso da R, dice che i due membri sono numeri definiti e che il
 *     confronto vale: il segno della differenza si legge dal numero (18s).
 *     Il teorema esatto è in testa al capitolo 18.
 *   - "certificate indices" (capitolo 19): un'identità del calcolo
 *     tensoriale scritta con gli indici, in una dimensione data, vale per
 *     ogni scelta dei tensori che nomina e per ogni valore degli indici
 *     liberi, con gli indici ripetuti sommati; oppure non vale nel punto
 *     indicato. Questo programma rifà il conto su tutti i valori degli
 *     indici. Un tensore può essere dato per componenti, con una voce
 *     given: allora "ogni scelta" riguarda gli altri. Con una metrica i cui
 *     elementi sono funzioni, l'identità vale dove quegli elementi sono
 *     definiti e diversi da zero. Il teorema esatto è in testa al capitolo
 *     19.
 *   - "certificate numbers" (capitolo 20): un enunciato con quantificatori
 *     sui numeri (tutti interi, o tutti razionali, o tutti reali) è vero, o
 *     è falso, e lo mostrano dei numeri scritti nel certificato: per un
 *     "esiste" un valore in cui la condizione vale, per un "per ogni" un
 *     valore in cui fallisce. Questo programma ricalcola l'enunciato su
 *     quei valori, con i conti esatti. Un "per ogni" vero e un "esiste"
 *     falso non si mostrano con un valore: si stabiliscono solo dove,
 *     fissati gli altri numeri, resta una sola variabile intera e una
 *     condizione che basta provare su un numero finito di interi (20e).
 *     Altrimenti un certificato che ne avrebbe bisogno è respinto. Il
 *     teorema esatto è in testa al capitolo 20.
 *   - "certificate arithmetic" (capitolo 20, 20f): un enunciato con
 *     quantificatori sugli interi, nella stessa notazione, è vero tra gli
 *     interi. Il verificatore lo traduce da sé in un enunciato di 11 su un
 *     solo insieme, con somma, opposto, prodotto e minore come simboli di
 *     cui sa solo le leggi degli interi, che aggiunge, e segue una
 *     refutazione per saturazione come in 11m; il solo passo che fa conti
 *     è compute, una clausola chiusa vera tra gli interi. Il teorema esatto
 *     è in testa a 20f.
 *   - "certificate infinite" (capitolo 20, 20g): un enunciato su insiemi
 *     qualsiasi, come in 11, è falso in un'interpretazione sugli interi data
 *     dal certificato (ogni insieme un insieme di interi, o di W-uple di
 *     interi con una condizione, ogni simbolo un'espressione o una
 *     condizione nei suoi argomenti), anche infinita: dunque non vale per
 *     ogni scelta degli insiemi e dei simboli. Il verificatore scrive da sé
 *     l'affermazione sugli interi che lo dice, e la controlla come 20f,
 *     intera o a parti e per casi, ognuno con la sua refutazione. Il
 *     teorema esatto è in testa a 20g.
 *
 * COMPILAZIONE
 *
 *     cc -std=c11 -O2 -Wall -Wextra -o checker checker.c
 *     ./checker certificati.cert
 *
 * Servono GCC o Clang: i numeri sono interi a 128 bit.
 *
 * INDICE DEI CAPITOLI
 *
 *    1. Include, limiti, esiti
 *    2. Memoria
 *    3. Numeri razionali
 *    4. Polinomi
 *    5. Frazioni di polinomi
 *    6. Espressioni: albero e lettura
 *    7. Indeterminate
 *    8. Valutazione
 *    9. Definito per ogni n
 *   10. Enunciati sugli insiemi
 *   11. Insiemi qualsiasi: modelli finiti e dimostrazioni per assurdo
 *   12. Tabelle dei segni
 *   13. Derivate e primitive
 *   14. Limiti
 *   17. Matrici
 *   18. Derivate parziali
 *   19. Identità con gli indici
 *   20. Enunciati sui numeri: testimoni, il conto completo su un intero,
 *       le dimostrazioni dalle leggi degli interi (20f), e i controesempi
 *       infiniti sugli interi (20g)
 *   21. Stimabilità, varianza minima, rischio e intervalli di confidenza
 *   15. Controllo di un certificato (15b: le disuguaglianze)
 *   16. main
 */

/* =============================================================================
 * 1. INCLUDE, LIMITI, ESITI
 * ============================================================================
 */

#include <ctype.h>
#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define CK_ARENA_BYTES ((size_t)48 << 20)  /* memoria per un certificato */
#define CK_MAX_VARS 24       /* indeterminate distinte */
#define CK_MAX_TERMS 40000   /* termini di un polinomio */
#define CK_MAX_EXPONENT 100  /* esponente di un'indeterminata in un monomio */
#define CK_MAX_UNROLL 4096   /* termini di una somma svolta con estremi numerici */
#define CK_MAX_EXTRA 64      /* termini aggiunti a una somma oltre il riferimento */
#define CK_MAX_POWER 512     /* esponente intero costante */
#define CK_MAX_ENV 16        /* indici di somma legati uno dentro l'altro */
#define CK_MAX_GENERIC 8     /* voci "generic" di un certificato */
#define CK_MAX_SEQUENCES 4   /* voci "sequence" e "define" di un certificato */
#define CK_MAX_ORDER 4       /* ordine di una ricorrenza */
#define CK_MAX_NONZERO 4     /* potenza di D0 D1 G provata nel controllo 3 */
#define CK_MAX_DEPTH 4000    /* parentesi una dentro l'altra in un'espressione */
#define CK_MAX_BASE 1000000000LL  /* valore assoluto del caso base */
#define CK_SPARE_BYTES 256   /* blocco di riserva di ck_alloc() */
#define CK_MAX_POINT 8       /* parametri a cui la voce "defined" dà un valore */
#define CK_MAX_DIVISORS 256  /* divisori di cui stabilire che non si annullano */
#define CK_MAX_SCAN 100000   /* valori di n provati uno a uno per un polinomio */
#define CK_MAX_BRICKS 32     /* voci "brick" di un certificato */
#define CK_MAX_FACTORED 1000000000000LL  /* il più grande numero scomposto in fattori primi */
#define CK_MAX_EVAL 100000000LL  /* elementi provati dai quantificatori calcolando su un modello, se chi chiama non dà un budget */
#define CK_MAX_GROUND 4096   /* termini chiusi di un caso */
#define CK_MAX_ATOMS 2048    /* condizioni elementari di un caso */
#define CK_MAX_FORMULAS 2048 /* condizioni supposte vere in un caso */
#define CK_MAX_AXIOMS 32     /* voci axiom di un certificato (11h) */
#define CK_MAX_PAIRS 32      /* voci witness di un'equipotenza in un caso (11j): una per bit di un unsigned */
#define CK_MAX_SEARCH 200000 /* scelte parziali provate cercando un'assegnazione coerente, per certificato */
#define CK_MAX_DEGREE 48     /* grado di un polinomio in una variabile, nel capitolo 12 */
#define CK_MAX_FACTORS 128   /* voci factor di una tabella dei segni */
#define CK_MAX_POINTS 200    /* punti di una tabella dei segni: le righe sono 2 CK_MAX_POINTS + 1 */
#define CK_MAX_ABS 4         /* valori assoluti distinti in un confronto: le scelte dei segni sono 2^4 */
#define CK_MAX_SEEN 1024     /* polinomi annotati calcolando un confronto */
#define CK_MAX_TRIED 1000000 /* razionali provati come radici di un fattore, per una riga (12g) */
#define CK_FLAT 1000000      /* esponente del resto di una funzione più piccola di ogni potenza (14c) */
#define CK_MAX_SERIES 48     /* coefficienti noti di una serie (14c) */
#define CK_MAX_SERIES_DEN 24 /* denominatore degli esponenti di una serie */
#define CK_MAX_TAYLOR 20     /* termini di una serie di Taylor (14d) */
#define CK_MAX_GOAL 64       /* l'ordine di un lato di un limite */

/* La risposta su un certificato. */
typedef enum { CK_ACCEPTED, CK_REJECTED, CK_UNSUPPORTED } CkAnswer;

/* L'esito del controllo in corso, e il perché in italiano. Il primo problema
 * incontrato resta: dopo, i conti proseguono con valori qualsiasi e i loro
 * risultati non contano, così le funzioni non devono propagare un codice. */
static _Thread_local CkAnswer ck_status;
static _Thread_local const char *ck_reason;

/* Annota che il certificato è sbagliato. */
static void ck_reject(const char *reason) {
    if (ck_status != CK_ACCEPTED) return;
    ck_status = CK_REJECTED;
    ck_reason = reason;
}

/* Annota che il certificato non si sa controllare. */
static void ck_unsupported(const char *reason) {
    if (ck_status != CK_ACCEPTED) return;
    ck_status = CK_UNSUPPORTED;
    ck_reason = reason;
}

/* =============================================================================
 * 2. MEMORIA
 * ============================================================================
 *
 * Un'arena: i blocchi si prendono uno dopo l'altro e si restituiscono tutti
 * insieme, all'inizio del certificato successivo.
 */

static _Thread_local char *ck_arena;   /* CK_ARENA_BYTES, presi dalla memoria al primo uso: uno per thread */
static _Thread_local size_t ck_used;

/* Ritorna un blocco di bytes byte allineato a 16, oppure, se l'arena è
 * piena, un blocco di riserva di CK_SPARE_BYTES byte dopo aver annotato il
 * problema: chi chiama può scriverci un elemento solo (un termine, un nodo)
 * senza controllare. Chi ne chiede di più deve guardare ck_status prima di
 * scrivere. */
static void *ck_alloc(size_t bytes) {
    static _Thread_local _Alignas(16) char spare[CK_SPARE_BYTES];
    bytes = (bytes + 15) & ~(size_t)15;
    if ((!ck_arena && !(ck_arena = malloc(CK_ARENA_BYTES))) || bytes > CK_ARENA_BYTES - ck_used) {
        ck_unsupported("memoria del verificatore esaurita");
        return spare;
    }
    void *block = ck_arena + ck_used;
    ck_used += bytes;
    return block;
}

/* Allarga un vettore posseduto dal verificatore, conservando i dati e
 * azzerando il suffisso nuovo. capacity conta elementi di unit byte.
 * Nessun puntatore interno sopravvive a questa chiamata. Overflow e
 * memoria insufficiente danno NON CONTROLLABILE, mai accettazione. */
static int ck_reserve(void **data, size_t *capacity, size_t need, size_t unit) {
    if (ck_status != CK_ACCEPTED) return 0;
    if (need <= *capacity) return 1;
    size_t count = *capacity ? *capacity : 16;
    while (count < need) {
        if (count > (size_t)-1 / 2) { count = need; break; }
        count *= 2;
    }
    if (!unit || count > (size_t)-1 / unit) {
        ck_unsupported("memoria disponibile insufficiente per il certificato"); return 0;
    }
    void *next = realloc(*data, count * unit);
    if (!next) { ck_unsupported("memoria disponibile insufficiente per il certificato"); return 0; }
    memset((unsigned char *)next + *capacity * unit, 0, (count - *capacity) * unit);
    *data = next; *capacity = count;
    return 1;
}

/* =============================================================================
 * 3. NUMERI RAZIONALI
 * ============================================================================
 *
 * Frazioni esatte di interi a 128 bit. Ogni operazione controlla di non
 * uscire dai 128 bit: se succede il certificato non si sa controllare, e
 * nessun risultato arrotondato entra mai in un confronto.
 */

/* Il più grande valore assoluto ammesso per numeratore e denominatore. Sta
 * sotto il massimo dei 128 bit, così cambiare segno a un numero non può mai
 * uscirne. */
#define CK_NUM_LIMIT ((__int128)1 << 126)

/* Il razionale num/den. Invariante: den > 0 e la frazione è ridotta. */
typedef struct {
    __int128 num, den;
} CkNum;

/* Ritorna il massimo comun divisore di |a| e |b| (algoritmo di Euclide). */
static __int128 ck_gcd(__int128 a, __int128 b) {
    if (a < 0) a = -a;
    if (b < 0) b = -b;
    while (b) {
        __int128 r = a % b;
        a = b;
        b = r;
    }
    return a;
}

/* Ritorna num/den ridotta ai minimi termini, con den positivo. */
static CkNum ck_num_make(__int128 num, __int128 den) {
    if (num > CK_NUM_LIMIT || num < -CK_NUM_LIMIT || den > CK_NUM_LIMIT) {
        ck_unsupported("numeri troppo grandi per il verificatore");
        return (CkNum){0, 1};
    }
    __int128 g = ck_gcd(num, den);
    return (CkNum){num / g, den / g};
}

/* Ritorna l'intero v. */
static CkNum ck_num_int(long long v) { return (CkNum){v, 1}; }

/* Ritorna a + b. */
static CkNum ck_num_add(CkNum a, CkNum b) {
    __int128 x, y, den;
    if (__builtin_mul_overflow(a.num, b.den, &x) || __builtin_mul_overflow(b.num, a.den, &y) ||
        __builtin_add_overflow(x, y, &x) || __builtin_mul_overflow(a.den, b.den, &den)) {
        ck_unsupported("numeri troppo grandi per il verificatore");
        return ck_num_int(0);
    }
    return ck_num_make(x, den);
}

/* Ritorna a * b. Si semplifica in croce prima di moltiplicare, così il
 * risultato sta nei 128 bit ogni volta che la frazione ridotta ci sta. I due
 * divisori comuni non sono mai zero, perché i denominatori sono positivi. */
static CkNum ck_num_mul(CkNum a, CkNum b) {
    __int128 g = ck_gcd(a.num, b.den), h = ck_gcd(b.num, a.den), num, den;
    if (__builtin_mul_overflow(a.num / g, b.num / h, &num) || __builtin_mul_overflow(a.den / h, b.den / g, &den)) {
        ck_unsupported("numeri troppo grandi per il verificatore");
        return ck_num_int(0);
    }
    return ck_num_make(num, den);
}

/* Mette in *out a b se il prodotto sta nei numeri del verificatore e ritorna
 * 1; altrimenti ritorna 0, senza annotare nulla. Serve dove uscire dai
 * numeri vuol dire solo fermarsi prima (14b, 14d). */
static int ck_num_mul_fits(CkNum a, CkNum b, CkNum *out) {
    __int128 g = ck_gcd(a.num, b.den), h = ck_gcd(b.num, a.den), num, den;
    if (__builtin_mul_overflow(a.num / g, b.num / h, &num) || __builtin_mul_overflow(a.den / h, b.den / g, &den)) return 0;
    if (num > CK_NUM_LIMIT || num < -CK_NUM_LIMIT || den > CK_NUM_LIMIT) return 0;
    *out = ck_num_make(num, den);
    return 1;
}

/* Ritorna -a. */
static CkNum ck_num_neg(CkNum a) { return (CkNum){-a.num, a.den}; }

/* Ritorna 1/a, con a diverso da zero. */
static CkNum ck_num_inv(CkNum a) { return a.num < 0 ? (CkNum){-a.den, -a.num} : (CkNum){a.den, a.num}; }

/* =============================================================================
 * 4. POLINOMI
 * ============================================================================
 *
 * Polinomi a coefficienti razionali in al più CK_MAX_VARS indeterminate
 * (capitolo 7). Un polinomio è l'elenco dei suoi termini in ordine, senza
 * monomi ripetuti e senza coefficienti nulli: due polinomi sono uguali
 * esattamente quando hanno lo stesso elenco. È l'unica forma di "sono
 * uguali?" di tutto il verificatore.
 *
 * Una sola indeterminata è speciale: s = (-1)^n, per cui vale s^2 = 1. La
 * regola è applicata nel prodotto, tenendo l'esponente di s tra 0 e 1.
 */

/* Un termine: coefficiente per il monomio in cui l'indeterminata v ha
 * esponente e[v], mai negativo. */
typedef struct {
    CkNum coef;
    signed char e[CK_MAX_VARS];
} CkTerm;

/* Un polinomio. Invariante: i termini sono in ordine crescente di monomio
 * (confronto degli esponenti, dalla prima indeterminata), distinti e con
 * coefficiente non nullo. count == 0 è il polinomio nullo. I termini stanno
 * nell'arena. */
typedef struct {
    int count;
    CkTerm *term;
} CkPoly;

_Static_assert(sizeof(CkTerm) <= CK_SPARE_BYTES, "il blocco di riserva di ck_alloc() deve contenere un termine");

/* L'indeterminata che vale (-1)^n, o -1 se il certificato non la usa. */
static _Thread_local int ck_sign_var;

/* Confronta i monomi di due termini: negativo, zero o positivo. */
static int ck_term_cmp(const void *a, const void *b) {
    return memcmp(((const CkTerm *)a)->e, ((const CkTerm *)b)->e, CK_MAX_VARS);
}

/* Ritorna il polinomio dei `count` termini di t, messi in ordine e sommati
 * dove il monomio coincide. Usa t stesso come memoria del risultato. */
static CkPoly ck_poly_build(CkTerm *t, int count) {
    int kept = 0;
    qsort(t, (size_t)count, sizeof *t, ck_term_cmp);
    for (int i = 0; i < count; i++) {
        if (kept > 0 && ck_term_cmp(&t[kept - 1], &t[i]) == 0) t[kept - 1].coef = ck_num_add(t[kept - 1].coef, t[i].coef);
        else t[kept++] = t[i];
        if (t[kept - 1].coef.num == 0) kept--;
    }
    return (CkPoly){kept, t};
}

/* Ritorna il polinomio costante c. */
static CkPoly ck_poly_number(CkNum c) {
    CkTerm *t = ck_alloc(sizeof *t);
    memset(t, 0, sizeof *t);
    t->coef = c;
    return (CkPoly){c.num != 0, t};
}

/* Ritorna il polinomio fatto della sola indeterminata v. */
static CkPoly ck_poly_variable(int v) {
    CkPoly p = ck_poly_number(ck_num_int(1));
    p.term[0].e[v] = 1;
    return p;
}

/* Ritorna a + b, oppure a - b se minus è diverso da zero. */
static CkPoly ck_poly_add(CkPoly a, CkPoly b, int minus) {
    CkTerm *t = ck_alloc(sizeof *t * (size_t)(a.count + b.count + 1));
    if (ck_status != CK_ACCEPTED) return (CkPoly){0, t};
    memcpy(t, a.term, sizeof *t * (size_t)a.count);
    memcpy(t + a.count, b.term, sizeof *t * (size_t)b.count);
    for (int i = 0; minus && i < b.count; i++) t[a.count + i].coef = ck_num_neg(t[a.count + i].coef);
    return ck_poly_build(t, a.count + b.count);
}

/* Ritorna a * b: ogni termine dell'uno per ogni termine dell'altro. */
static CkPoly ck_poly_mul(CkPoly a, CkPoly b) {
    long long size = (long long)a.count * b.count;
    if (size > CK_MAX_TERMS) { ck_unsupported("polinomi troppo grandi per il verificatore"); size = 0; }
    CkTerm *t = ck_alloc(sizeof *t * (size_t)(size + 1));
    if (ck_status != CK_ACCEPTED) return (CkPoly){0, t};
    int count = 0;
    for (int i = 0; i < a.count; i++)
        for (int j = 0; j < b.count; j++) {
            CkTerm *out = &t[count++];
            out->coef = ck_num_mul(a.term[i].coef, b.term[j].coef);
            for (int v = 0; v < CK_MAX_VARS; v++) {
                int e = a.term[i].e[v] + b.term[j].e[v];
                if (v == ck_sign_var) e %= 2;
                if (e > CK_MAX_EXPONENT) { ck_unsupported("esponenti troppo grandi per il verificatore"); e = 0; }
                out->e[v] = (signed char)e;
            }
        }
    return ck_poly_build(t, count);
}

/* Ritorna 1 se a e b sono lo stesso polinomio. */
static int ck_poly_equal(CkPoly a, CkPoly b) {
    if (a.count != b.count) return 0;
    for (int i = 0; i < a.count; i++)
        if (ck_term_cmp(&a.term[i], &b.term[i]) != 0 || a.term[i].coef.num != b.term[i].coef.num || a.term[i].coef.den != b.term[i].coef.den)
            return 0;
    return 1;
}

/* Ritorna 1 se p è una costante, zero compreso. */
static int ck_poly_is_constant(CkPoly p) {
    static const signed char none[CK_MAX_VARS];
    return p.count == 0 || (p.count == 1 && memcmp(p.term[0].e, none, CK_MAX_VARS) == 0);
}

/* Ritorna 1 se l'indeterminata v compare in p. */
static int ck_poly_uses(CkPoly p, int v) {
    for (int i = 0; i < p.count; i++)
        if (p.term[i].e[v]) return 1;
    return 0;
}

/* Ritorna p con il numero sign, che è 1 o -1, al posto dell'indeterminata
 * s = (-1)^n. Se il certificato non usa s ritorna p. */
static CkPoly ck_poly_at_sign(CkPoly p, int sign) {
    if (ck_sign_var < 0) return p;
    CkTerm *t = ck_alloc(sizeof *t * (size_t)(p.count + 1));
    if (ck_status != CK_ACCEPTED) return (CkPoly){0, t};
    memcpy(t, p.term, sizeof *t * (size_t)p.count);
    for (int i = 0; i < p.count; i++) {
        if (t[i].e[ck_sign_var] && sign < 0) t[i].coef = ck_num_neg(t[i].coef);
        t[i].e[ck_sign_var] = 0;
    }
    return ck_poly_build(t, p.count);
}

/* Ritorna 1 se b divide a esattamente, cioè se esiste un polinomio q con
 * a = b q, e allora mette q in *result se result non è NULL. b non è il
 * polinomio nullo. Con l'indeterminata s (s^2 = 1) in uno dei due la
 * risposta "divide" resta certa, ma "non divide" può essere solo prudente.
 *
 * Divisione dei polinomi in più indeterminate: l'ultimo termine di un
 * polinomio, nell'ordine dei monomi, è il suo termine direttivo, e il termine
 * direttivo di un prodotto è il prodotto dei termini direttivi. Finché il
 * resto non è zero, il suo termine direttivo deve essere un multiplo di
 * quello di b: lo si toglie sottraendo il multiplo giusto di b, e si
 * continua. Se a un certo punto non è un multiplo, b non divide a.
 *
 * Senza s, a ogni passo il termine direttivo del resto scende e il ciclo
 * finisce; con s la regola sui termini direttivi può cadere, e per questo i
 * passi hanno un tetto. Il quoziente viene comunque ricontrollato
 * moltiplicando: così la risposta "divide" non dipende dal ragionamento sul
 * ciclo, solo da un prodotto e da un confronto. */
static int ck_poly_divides(CkPoly b, CkPoly a, CkPoly *result) {
    CkPoly rest = a, quotient = ck_poly_number(ck_num_int(0));
    const CkTerm *lead = &b.term[b.count - 1];
    for (int step = 0; rest.count > 0 && ck_status == CK_ACCEPTED; step++) {
        CkTerm *piece = ck_alloc(sizeof *piece);
        const CkTerm *top = &rest.term[rest.count - 1];
        if (step > CK_MAX_TERMS) return 0;
        for (int v = 0; v < CK_MAX_VARS; v++) {
            if (top->e[v] < lead->e[v]) return 0;
            piece->e[v] = (signed char)(top->e[v] - lead->e[v]);
        }
        piece->coef = ck_num_mul(top->coef, ck_num_inv(lead->coef));
        CkPoly single = {1, piece};
        quotient = ck_poly_add(quotient, single, 0);
        rest = ck_poly_add(rest, ck_poly_mul(single, b), 1);
    }
    if (ck_status != CK_ACCEPTED || !ck_poly_equal(ck_poly_mul(b, quotient), a)) return 0;
    if (result) *result = quotient;
    return 1;
}

/* =============================================================================
 * 5. FRAZIONI DI POLINOMI
 * ============================================================================
 *
 * Il valore di un'espressione è una frazione num/den. Le frazioni non si
 * semplificano mai: il denominatore è il prodotto di tutti i divisori
 * incontrati nel conto. È proprio ciò che serve al controllo 3: dove
 * l'espressione è definita ogni divisore è diverso da zero, quindi lo è
 * anche il denominatore.
 */

/* La frazione num/den. Invariante: den non è il polinomio nullo. */
typedef struct {
    CkPoly num, den;
} CkRat;

/* Un divisore incontrato nel conto: il numeratore della frazione per cui si
 * è diviso, e il più piccolo n per cui quella divisione viene fatta. */
typedef struct {
    CkPoly value;
    long long from;
} CkDivisor;

/* I divisori annotati mentre ck_recording è diverso da zero; ck_record_from
 * è il valore di `from` da dare ai prossimi. Servono a stabilire che
 * l'enunciato è definito per ogni n (capitolo 9). */
static _Thread_local CkDivisor ck_divisors[CK_MAX_DIVISORS];
static _Thread_local int ck_divisor_count;
static _Thread_local int ck_recording;
static _Thread_local long long ck_record_from;

/* Annota un divisore. Una costante non si annota: se è zero è già un errore
 * per ck_rat_div(), se non lo è non c'è nulla da stabilire. */
static void ck_record(CkPoly divisor) {
    if (!ck_recording || ck_poly_is_constant(divisor)) return;
    if (ck_divisor_count == CK_MAX_DIVISORS) { ck_unsupported("troppi divisori di cui stabilire che non si annullano"); return; }
    ck_divisors[ck_divisor_count++] = (CkDivisor){divisor, ck_record_from};
}

/* Come vale la variabile di induzione in questo momento (capitolo 8). Sta
 * qui perché una divisione per zero si spiega in modo diverso nel caso base. */
static _Thread_local char ck_variable;   /* il suo nome */
static _Thread_local int ck_numeric;     /* 1: vale il numero ck_point; 0: vale n + ck_shift */
static _Thread_local long long ck_point;
static _Thread_local long long ck_shift;

/* 1 mentre si calcola un certificato del capitolo 13, in cui c'è anche una
 * variabile reale (e ck_variable, se c'è, è l'ordine di una derivata). */
static _Thread_local int ck_real;

/* Ritorna la frazione che vale il polinomio p. */
static CkRat ck_rat_poly(CkPoly p) { return (CkRat){p, ck_poly_number(ck_num_int(1))}; }

/* Ritorna la frazione che vale l'intero v. */
static CkRat ck_rat_int(long long v) { return ck_rat_poly(ck_poly_number(ck_num_int(v))); }

/* Ritorna a + b, oppure a - b se minus è diverso da zero. Con lo stesso
 * denominatore si sommano i numeratori: tiene piccoli i polinomi, e il
 * denominatore resta un prodotto di divisori. */
static CkRat ck_rat_add(CkRat a, CkRat b, int minus) {
    if (ck_poly_equal(a.den, b.den)) return (CkRat){ck_poly_add(a.num, b.num, minus), a.den};
    return (CkRat){ck_poly_add(ck_poly_mul(a.num, b.den), ck_poly_mul(b.num, a.den), minus), ck_poly_mul(a.den, b.den)};
}

/* Ritorna a * b. */
static CkRat ck_rat_mul(CkRat a, CkRat b) { return (CkRat){ck_poly_mul(a.num, b.num), ck_poly_mul(a.den, b.den)}; }

/* Ritorna a / b. Dividere per un'espressione identicamente nulla non ha
 * senso per nessun valore: il certificato è sbagliato. Il nuovo denominatore
 * contiene il numeratore di b, cioè il divisore. */
static CkRat ck_rat_div(CkRat a, CkRat b) {
    if (b.num.count == 0) {
        ck_reject(ck_real        ? "il certificato divide per un'espressione che vale zero"
                  : ck_recording ? "con i valori dati ai parametri l'enunciato divide per zero"
                  : ck_numeric   ? "nel caso base l'enunciato divide per zero"
                                 : "l'enunciato divide per un'espressione che vale sempre zero");
        return ck_rat_int(0);
    }
    ck_record(b.num);
    return (CkRat){ck_poly_mul(a.num, b.den), ck_poly_mul(a.den, b.num)};
}

/* Ritorna a^e per e intero, anche negativo. */
static CkRat ck_rat_power(CkRat a, long long e) {
    CkRat result = ck_rat_int(1);
    if (e > CK_MAX_POWER || e < -CK_MAX_POWER) { ck_unsupported("esponente troppo grande per il verificatore"); return result; }
    if (e < 0) { a = ck_rat_div(ck_rat_int(1), a); e = -e; }
    for (long long i = 0; i < e && ck_status == CK_ACCEPTED; i++) result = ck_rat_mul(result, a);
    return result;
}

/* =============================================================================
 * 6. ESPRESSIONI: ALBERO E LETTURA
 * ============================================================================
 *
 * La notazione del certificato:
 *
 *     espr := intero | lettera | '(' operatore argomenti ')'
 *
 *     (+ a b)  (- a b)  (* a b)  (/ a b)  (neg a)  (^ a b)
 *     (sum k a b f)     somma di f per k da a a b
 *     (prod k a b f)    prodotto di f per k da a a b
 *     (fact a)          fattoriale di a
 *     (binom a b)       coefficiente binomiale "a su b"
 *     (seq F a)         termine di indice a della successione F
 *     (ln a)            logaritmo naturale di a, che deve essere positivo
 *     (lnabs a)         logaritmo naturale del valore assoluto di a
 *
 * Negli enunciati sugli insiemi (capitolo 10) le lettere sono insiemi, e le
 * parole sono altre:
 *
 *     (empty)  (onlyempty)  (power a)
 *     (union a b)  (inter a b)  (diff a b)  (symdiff a b)  (times a b)
 *     (= a b)  (subset a b)  (neq a b)
 *     (and p q)  (or p q)  (implies p q)  (iff p q)  (not p)
 *
 * Le tabelle dei segni (capitolo 12) aggiungono i confronti tra numeri, il
 * valore assoluto e la radice quadrata:
 *
 *     (< a b)  (<= a b)  (abs a)  (sqrt a)
 *
 * Le derivate e le primitive (capitolo 13) le funzioni di una variabile
 * reale, che usano anche i limiti (capitolo 14), con altre quattro:
 *
 *     (exp a)  (sin a)  (cos a)  (atan a)  (root m a)  (pi)
 *     (tan a)  (cot a)  (arcsin a)  (arccos a)
 *
 * (root m a) è la radice di indice m di a, con m un intero scritto prima del
 * radicando; (atan a) l'arcotangente. Una parola sola per ogni funzione, con
 * lo stesso significato nei due capitoli.
 *
 * Un intero può avere il segno meno davanti. Una lettera è un solo
 * carattere: la variabile di induzione, un parametro, o un indice di somma.
 * Gli enunciati su insiemi qualsiasi (capitolo 11) hanno nomi più lunghi e
 * un lettore loro, che costruisce nodi dello stesso tipo.
 */

/* Tipi di nodo. */
typedef enum {
    CK_NUMBER, CK_LETTER, CK_ADD, CK_SUB, CK_MUL, CK_DIV, CK_NEG, CK_POW, CK_SUM, CK_PROD, CK_FACT, CK_BINOM, CK_SEQ, CK_LN, CK_LNABS,
    /* Enunciati sugli insiemi (capitolo 10). */
    CK_EMPTY, CK_ONLYEMPTY, CK_POWER, CK_UNION, CK_INTER, CK_DIFF, CK_SYMDIFF, CK_TIMES,
    CK_EQ, CK_SUBSET, CK_NEQ, CK_AND, CK_OR, CK_IMPLIES, CK_IFF, CK_NOT,
    /* Enunciati su insiemi qualsiasi (capitolo 11). */
    CK_TRUE, CK_FORALL, CK_EXISTS, CK_APP, CK_VAR, CK_ATOM, CK_FORALLPART, CK_EXISTSPART, CK_PARTVAR, CK_EQUIPOTENT,
    /* Tabelle dei segni (capitolo 12). */
    CK_LESS, CK_LESS_EQ, CK_ABS, CK_SQRT,
    /* Le funzioni di una variabile reale: derivate e primitive (capitolo 13)
     * e limiti (capitolo 14). */
    CK_EXP, CK_SIN, CK_COS, CK_ATAN, CK_RADICAL, CK_PI,
    /* Solo nei limiti (capitolo 14).
     *
     * Warning: devono restare fuori dall'intervallo da CK_EXP a CK_PI, che
     * ck_eval() passa a ck_real_eval() del capitolo 13: lì ogni parola che
     * non ha un caso suo è presa per una potenza. */
    CK_TAN, CK_COT, CK_ARCSIN, CK_ARCCOS
} CkKind;

/* Un nodo dell'albero di un'espressione. I nodi stanno nell'arena.
 *   NUMBER: value.            LETTER: name.
 *   ADD, SUB, MUL, DIV, POW, BINOM: i due operandi a e b.
 *   NEG, FACT, LN, LNABS: a.
 *   SUM, PROD: name è l'indice, a e b gli estremi, c il termine.
 *   SEQ: name è la successione, a l'indice.
 * Nel capitolo 11:
 *   APP: value è il simbolo, a e b gli argomenti (NULL dove mancano).
 *   VAR: value è la distanza dal quantificatore che la lega: 0 per il
 *        più vicino che la contiene, 1 per quello prima, e così via.
 *   FORALL, EXISTS: value è l'insieme, a la condizione.
 *   FORALLPART, EXISTSPART (11g): per ogni / esiste una parte dell'insieme
 *        value; a la condizione. La parte legata conta tra le variabili
 *        legate, per le distanze di VAR e PARTVAR.
 *   PARTVAR (11g): la parte legata dal quantificatore a distanza value,
 *        applicata al termine a: "a sta nella parte".
 *   EQ: a = b tra due termini; con b NULL, a è una parte o una relazione
 *       applicata, e la condizione è che valga.
 *   ATOM: value è una condizione elementare (11e), in uno scheletro.
 *   EQUIPOTENT (11j): value e l'indice canonico dei due lati nel deposito
 *        ck_sides, ognuno un insieme o il prodotto di due.
 * Nel capitolo 12:
 *   LESS, LESS_EQ: a < b, a <= b, come EQ e NEQ i due membri a e b.
 *   ABS, SQRT: il valore assoluto, la radice quadrata di a.
 * Nei capitoli 13 e 14:
 *   EXP, SIN, COS, ATAN: e^a, sin a, cos a, arctan a.
 *   RADICAL: la radice di indice a (un intero scritto) di b.
 *   PI: pi greco, senza operandi.
 * Nel capitolo 14:
 *   TAN, COT, ARCSIN, ARCCOS: tan a, cot a, arcsin a, arccos a. */
typedef struct CkNode CkNode;
struct CkNode {
    CkKind kind;
    long long value;
    char name;
    const CkNode *a, *b, *c;
};

_Static_assert(sizeof(CkNode) <= CK_SPARE_BYTES, "il blocco di riserva di ck_alloc() deve contenere un nodo");

/* Il punto del testo in cui si sta leggendo. */
static _Thread_local const char *ck_cursor;

/* Quante parentesi sono aperte nell'espressione che si sta leggendo. Ha un
 * tetto perché leggere e calcolare sono funzioni ricorsive: un testo con
 * milioni di parentesi aperte esaurirebbe la pila. */
static _Thread_local int ck_depth;

/* Ritorna un nodo nuovo di tipo kind, con gli altri campi a zero. */
static CkNode *ck_node(CkKind kind) {
    CkNode *node = ck_alloc(sizeof *node);
    memset(node, 0, sizeof *node);
    node->kind = kind;
    return node;
}

/* Salta spazi e tabulazioni, non le fini di riga: una voce sta su una riga. */
static void ck_skip(void) {
    while (*ck_cursor == ' ' || *ck_cursor == '\t') ck_cursor++;
}

/* Se il testo comincia con la parola word, seguita da uno spazio o dalla
 * fine della riga, la supera e ritorna 1. */
static int ck_word(const char *word) {
    size_t length = strlen(word);
    ck_skip();
    if (strncmp(ck_cursor, word, length) != 0 || (ck_cursor[length] && !isspace((unsigned char)ck_cursor[length]))) return 0;
    ck_cursor += length;
    return 1;
}

/* Legge un intero con segno e lo mette in *value; ritorna 0 se non c'è. */
static int ck_read_integer(long long *value) {
    int negative = 0, digits = 0;
    ck_skip();
    if (*ck_cursor == '-' && isdigit((unsigned char)ck_cursor[1])) { negative = 1; ck_cursor++; }
    *value = 0;
    while (isdigit((unsigned char)*ck_cursor)) {
        if (*value > 100000000000000000LL) { ck_unsupported("numero troppo grande nel certificato"); return 0; }
        *value = *value * 10 + (*ck_cursor++ - '0');
        digits++;
    }
    if (negative) *value = -*value;
    return digits > 0;
}

/* Legge un'espressione e ne ritorna l'albero. Un testo che non segue la
 * notazione rende il certificato sbagliato. */
static const CkNode *ck_read(void) {
    static const struct { const char *word; CkKind kind; int operands; } table[] = {
        {"+", CK_ADD, 2}, {"-", CK_SUB, 2}, {"*", CK_MUL, 2}, {"/", CK_DIV, 2}, {"^", CK_POW, 2}, {"neg", CK_NEG, 1},
        {"fact", CK_FACT, 1}, {"binom", CK_BINOM, 2}, {"sum", CK_SUM, 3}, {"prod", CK_PROD, 3}, {"seq", CK_SEQ, 1},
        {"ln", CK_LN, 1}, {"lnabs", CK_LNABS, 1},
        {"empty", CK_EMPTY, 0}, {"onlyempty", CK_ONLYEMPTY, 0}, {"power", CK_POWER, 1},
        {"union", CK_UNION, 2}, {"inter", CK_INTER, 2}, {"diff", CK_DIFF, 2}, {"symdiff", CK_SYMDIFF, 2}, {"times", CK_TIMES, 2},
        {"=", CK_EQ, 2}, {"subset", CK_SUBSET, 2}, {"neq", CK_NEQ, 2},
        {"and", CK_AND, 2}, {"or", CK_OR, 2}, {"implies", CK_IMPLIES, 2}, {"iff", CK_IFF, 2}, {"not", CK_NOT, 1},
        {"<", CK_LESS, 2}, {"<=", CK_LESS_EQ, 2}, {"abs", CK_ABS, 1}, {"sqrt", CK_SQRT, 1},
        {"exp", CK_EXP, 1}, {"sin", CK_SIN, 1}, {"cos", CK_COS, 1}, {"atan", CK_ATAN, 1}, {"root", CK_RADICAL, 2}, {"pi", CK_PI, 0},
        {"tan", CK_TAN, 1}, {"cot", CK_COT, 1}, {"arcsin", CK_ARCSIN, 1}, {"arccos", CK_ARCCOS, 1},
    };
    long long value;
    CkNode *node = ck_node(CK_NUMBER);
    if (ck_status != CK_ACCEPTED) return node;

    /* Un numero o una lettera. */
    if (ck_read_integer(&value)) { node->value = value; return node; }
    if (isalpha((unsigned char)*ck_cursor)) {
        node->kind = CK_LETTER;
        node->name = *ck_cursor++;
        if (isalnum((unsigned char)*ck_cursor)) ck_reject("certificato scritto male: nome di più lettere");
        return node;
    }

    /* Una parentesi: l'operatore, poi i suoi argomenti. */
    if (*ck_cursor != '(') { ck_reject("certificato scritto male: espressione attesa"); return node; }
    if (ck_depth >= CK_MAX_DEPTH) { ck_unsupported("espressione con troppe parentesi una dentro l'altra"); return node; }
    const char *word = ++ck_cursor;
    while (*ck_cursor && !isspace((unsigned char)*ck_cursor) && *ck_cursor != '(' && *ck_cursor != ')') ck_cursor++;
    size_t length = (size_t)(ck_cursor - word);
    int found = -1;
    for (int i = 0; i < (int)(sizeof table / sizeof *table); i++)
        if (strlen(table[i].word) == length && strncmp(table[i].word, word, length) == 0) found = i;
    if (found < 0) { ck_unsupported("il certificato usa un operatore che il verificatore non conosce"); return node; }
    node->kind = table[found].kind;

    /* Somme, prodotti e successioni hanno prima una lettera. */
    if (node->kind == CK_SUM || node->kind == CK_PROD || node->kind == CK_SEQ) {
        ck_skip();
        if (!isalpha((unsigned char)*ck_cursor)) { ck_reject("certificato scritto male: lettera attesa"); return node; }
        node->name = *ck_cursor++;
    }
    const CkNode **operand[3] = {&node->a, &node->b, &node->c};
    ck_depth++;
    for (int i = 0; i < table[found].operands; i++) *operand[i] = ck_read();
    ck_depth--;
    ck_skip();
    if (*ck_cursor != ')') ck_reject("certificato scritto male: parentesi chiusa attesa");
    else ck_cursor++;
    return node;
}

/* Ritorna 1 se la lettera name compare libera nell'albero: non come indice
 * di una somma che la contiene. */
static int ck_mentions(const CkNode *node, char name) {
    if (!node) return 0;
    if (node->kind == CK_LETTER) return node->name == name;
    if (node->kind == CK_SUM || node->kind == CK_PROD)
        return ck_mentions(node->a, name) || ck_mentions(node->b, name) || (node->name != name && ck_mentions(node->c, name));
    return ck_mentions(node->a, name) || ck_mentions(node->b, name) || ck_mentions(node->c, name);
}

/* Ritorna 1 se i due alberi sono scritti allo stesso modo, nodo per nodo,
 * nomi degli indici compresi. Serve a riconoscere la stessa somma in due
 * punti del certificato. Due somme uguali scritte con indici di nome diverso
 * non vengono riconosciute: è una rinuncia voluta, che evita di dover
 * ragionare su quale lettera sia legata da quale somma. */
static int ck_same(const CkNode *p, const CkNode *q) {
    if (!p || !q) return p == q;
    return p->kind == q->kind && p->value == q->value && p->name == q->name &&
           ck_same(p->a, q->a) && ck_same(p->b, q->b) && ck_same(p->c, q->c);
}

/* =============================================================================
 * 7. INDETERMINATE
 * ============================================================================
 *
 * Le lettere dei polinomi. Sono di cinque tipi.
 *
 *   7a. LETTER: la variabile di induzione n, oppure un parametro.
 *   7b. BIG: una somma o un prodotto fino a un estremo a n + c, per un certo
 *       c fisso detto riferimento. La stessa somma fino a un estremo più alto
 *       è questa lettera più i termini in mezzo (capitolo 8).
 *   7c. EXP: una potenza B^n, con B un numero primo oppure un polinomio
 *       nei soli parametri (spesso un parametro solo, come x^n).
 *   7d. SIGN: (-1)^n, la lettera s con s^2 = 1.
 *   7e. SEQ: un termine X(a n + c + j) di una successione per ricorrenza,
 *       per j da 0 all'ordine meno uno.
 *   7f. LN: il logaritmo ln|B| di un numero primo o di un polinomio B.
 *   7g. Nel capitolo 13, le funzioni di una variabile reale: E = e^u,
 *       S = sin u e C = cos u (sempre in coppia), A = arctan u, R = la radice
 *       m-esima di u, e pi greco. u è una frazione di polinomi nelle lettere
 *       già create.
 *   7h. CONST: nei limiti (capitolo 14), un numero positivo b^{1/m}: b è un
 *       primo, e, pi, il logaritmo di un primo, oppure la lettera L. Sono
 *       costanti, non funzioni di x come quelle di 7g, e hanno la regola loro,
 *       (b^{1/m})^m = b (14a).
 *
 * Il riferimento. Per ogni somma serve l'estremo più basso con cui compare,
 * così ogni altra occorrenza si ottiene aggiungendo termini e mai
 * togliendone (togliere un fattore a un prodotto sarebbe dividere per un
 * fattore che può valere zero). Per trovarlo ogni certificato viene valutato
 * due volte: la prima, di prova, serve solo ad abbassare i riferimenti; la
 * seconda fa i conti veri, e non deve più trovarne uno da abbassare.
 */

typedef enum {
    CK_VAR_LETTER, CK_VAR_BIG, CK_VAR_EXP, CK_VAR_SIGN, CK_VAR_SEQ, CK_VAR_LN,
    /* 7g. */
    CK_VAR_E, CK_VAR_SIN, CK_VAR_COS, CK_VAR_ATAN, CK_VAR_ROOT, CK_VAR_PI,
    /* 7h. */
    CK_VAR_CONST
} CkVarKind;

/* Un'indeterminata. I campi usati dipendono da kind:
 *   LETTER: name.
 *   BIG:    node è la somma o il prodotto, dilation e offset dicono il
 *           riferimento dilation * n + offset, lower è l'estremo inferiore.
 *   EXP, LN: prime è il numero primo che fa da base, oppure 0 e allora la
 *           base è il polinomio `base`, nell'arena.
 *   SEQ:    name è la successione, dilation e offset come per BIG, position
 *           è il j di X(dilation * n + offset + j).
 *   E, SIN, COS, ATAN, ROOT: l'argomento è la frazione base / below, e per
 *           ROOT prime è l'indice m della radice. La COS di una coppia sta
 *           subito dopo la sua SIN.
 *   PI:     nessun campo.
 *   CONST:  il numero b^{1/position} (14a): name dice b, 'p' il primo prime,
 *           'e' il numero di Nepero, 'q' pi greco, 'l' il logaritmo del primo
 *           prime, 'L' la lettera L = ln(1/t); position è l'indice m >= 1.
 * stated vale 1 per una somma o un prodotto che compare nell'enunciato
 * calcolato con i parametri fissati (capitolo 9), e non solo nel fattore.
 *
 * Warning: se aggiungi un tipo, decidi che cosa ne fanno ck_ln_poly() (8g),
 * ck_var_derivative() e ck_certainly_nonzero() (capitolo 13). Le lettere
 * CONST nascono e restano nei certificati dei limiti (ck_check_limit()
 * svuota la tabella), e quelle funzioni non le vedono mai. */
typedef struct {
    CkVarKind kind;
    char name;
    const CkNode *node;
    long long dilation, offset, lower;
    long long prime;
    CkPoly base, below;
    int position;
    int stated;
} CkVar;

static _Thread_local CkVar ck_vars[CK_MAX_VARS];
static _Thread_local int ck_var_count;

/* 1 durante la valutazione di prova, in cui i riferimenti si possono ancora
 * abbassare. */
static _Thread_local int ck_trial;

/* Aggiunge un'indeterminata e ne ritorna il numero d'ordine. */
static int ck_var_new(CkVar v) {
    if (ck_var_count == CK_MAX_VARS) { ck_unsupported("troppe quantità distinte per il verificatore"); return 0; }
    ck_vars[ck_var_count] = v;
    return ck_var_count++;
}

/* Ritorna l'indeterminata della lettera name, creandola se manca. */
static int ck_var_letter(char name) {
    for (int i = 0; i < ck_var_count; i++)
        if (ck_vars[i].kind == CK_VAR_LETTER && ck_vars[i].name == name) return i;
    return ck_var_new((CkVar){.kind = CK_VAR_LETTER, .name = name});
}

/* Ritorna l'indeterminata s = (-1)^n, creandola se manca. */
static int ck_var_sign(void) {
    if (ck_sign_var < 0) ck_sign_var = ck_var_new((CkVar){.kind = CK_VAR_SIGN});
    return ck_sign_var;
}

/* Ritorna l'indeterminata di tipo kind (EXP: B^n; LN: ln|B|) che ha per
 * base il primo `prime` oppure, se prime è 0, il polinomio base. La crea se
 * manca. */
static int ck_var_of_base(CkVarKind kind, long long prime, CkPoly base) {
    for (int i = 0; i < ck_var_count; i++)
        if (ck_vars[i].kind == kind && ck_vars[i].prime == prime && (prime || ck_poly_equal(ck_vars[i].base, base))) return i;
    return ck_var_new((CkVar){.kind = kind, .prime = prime, .base = base});
}

/* Porta il riferimento dell'indeterminata v a offset, se è più basso di
 * quello che ha. Dopo la valutazione di prova non deve più succedere. */
static void ck_lower_reference(int v, long long offset) {
    if (offset >= ck_vars[v].offset) return;
    if (!ck_trial) { ck_unsupported("una somma compare con un estremo più basso del previsto"); return; }
    ck_vars[v].offset = offset;
}

/* Ritorna l'indeterminata della somma o del prodotto node con estremo
 * dilation * n + offset, creandola se manca: stessa operazione, stesso
 * indice, stesso estremo inferiore, stesso termine, stessa dilatazione. Se
 * stated è diverso da zero annota che compare nell'enunciato. */
static int ck_var_big(const CkNode *node, long long lower, long long dilation, long long offset, int stated) {
    for (int i = 0; i < ck_var_count; i++) {
        const CkVar *v = &ck_vars[i];
        if (v->kind != CK_VAR_BIG || v->node->kind != node->kind || v->lower != lower || v->dilation != dilation) continue;
        if (v->node->name != node->name || !ck_same(v->node->c, node->c)) continue;
        ck_lower_reference(i, offset);
        if (stated) ck_vars[i].stated = 1;
        return i;
    }
    return ck_var_new((CkVar){.kind = CK_VAR_BIG, .node = node, .lower = lower, .dilation = dilation, .offset = offset, .stated = stated});
}

/* =============================================================================
 * 8. VALUTAZIONE
 * ============================================================================
 *
 * ck_eval() calcola la frazione di polinomi che è il valore di un albero.
 * La variabile di induzione vale, secondo il momento:
 *
 *   - un numero, il caso base: allora somme e prodotti si svolgono termine
 *     per termine e il risultato contiene solo i parametri;
 *   - n, oppure n + 1: allora somme, prodotti, potenze e successioni
 *     diventano indeterminate, come descritto nel capitolo 7.
 */

/* Una successione definita dal certificato, in uno di due modi.
 *
 *   - Voce "sequence", per ricorrenza: order è almeno 1 e
 *     X(m + order) = coef[0] X(m + order - 1) + ... + coef[order - 1] X(m),
 *     con i valori iniziali X(0), ..., X(order - 1).
 *   - Voce "define", con una formula: order è 0, e X(a) è il valore
 *     dell'albero formula quando la lettera parameter vale a. */
typedef struct {
    char name;
    int order;
    long long coef[CK_MAX_ORDER], init[CK_MAX_ORDER];
    char parameter;
    const CkNode *formula;
} CkSequence;

static _Thread_local CkSequence ck_sequences[CK_MAX_SEQUENCES];
static _Thread_local int ck_sequence_count;

/* Un indice di somma legato al suo valore mentre si calcola il termine. */
typedef struct {
    char name;
    CkRat value;
} CkBinding;

static _Thread_local CkBinding ck_env[CK_MAX_ENV];
static _Thread_local int ck_env_count;

/* Un parametro a cui la voce "defined" dà un valore: il nome, il valore
 * com'è scritto e il numero che è. */
typedef struct {
    char name;
    const CkNode *tree;
    CkRat value;
} CkFixed;

/* I parametri fissati dal certificato in corso. Valgono i loro numeri solo
 * mentre ck_fixing è diverso da zero; altrimenti restano lettere, perché
 * l'uguaglianza si controlla per tutti i valori dei parametri. */
static _Thread_local CkFixed ck_fixed[CK_MAX_POINT];
static _Thread_local int ck_fixed_count;
static _Thread_local int ck_fixing;

/* Con ck_real a 1 (capitolo 13) ck_eval() passa a ck_real_eval() le parole
 * delle funzioni di una variabile reale (exp, sin, cos, atan, root, pi), i
 * logaritmi, di cui annota le condizioni di esistenza, e le potenze, che
 * possono avere un esponente non intero. Il prototipo è in avanti perché
 * quelle regole sono del capitolo 13, che le presenta; qui basta il nome. */
static CkRat ck_real_eval(const CkNode *node);

static CkRat ck_eval(const CkNode *node);

/* Se r vale a n + c, con a e c interi, li mette in *a e *c e ritorna 1. Nel
 * caso base n è un numero e a risulta 0. */
static int ck_affine(CkRat r, long long *a, long long *c) {
    int n = ck_var_letter(ck_variable);
    *a = *c = 0;
    if (!ck_poly_is_constant(r.den) || r.den.count == 0) return 0;
    CkNum scale = ck_num_inv(r.den.term[0].coef);
    for (int i = 0; i < r.num.count; i++) {
        const CkTerm *t = &r.num.term[i];
        CkNum value = ck_num_mul(t->coef, scale);
        int degree = t->e[n];
        for (int v = 0; v < CK_MAX_VARS; v++)
            if (v != n && t->e[v]) return 0;
        if (degree > 1 || value.den != 1 || value.num > 1000000000 || value.num < -1000000000) return 0;
        *(degree ? a : c) = (long long)value.num;
    }
    return 1;
}

/* Ritorna il valore del termine di node con l'indice legato a index. */
static CkRat ck_eval_body(const CkNode *node, CkRat index) {
    if (ck_env_count == CK_MAX_ENV) { ck_unsupported("troppe somme una dentro l'altra"); return ck_rat_int(0); }
    ck_env[ck_env_count++] = (CkBinding){node->name, index};
    CkRat value = ck_eval(node->c);
    ck_env_count--;
    return value;
}

/* Ritorna il valore del termine di node di indice a n + c. */
static CkRat ck_eval_term(const CkNode *node, long long a, long long c) {
    CkPoly index = ck_poly_mul(ck_poly_number(ck_num_int(a)), ck_poly_variable(ck_var_letter(ck_variable)));
    return ck_eval_body(node, ck_rat_poly(ck_poly_add(index, ck_poly_number(ck_num_int(c)), 0)));
}

/* Valuta una somma o un prodotto.
 *
 * 8a. Estremi numerici: si svolge. Senza termini vale 0, o 1 per un
 *     prodotto.
 * 8b. Estremo superiore a n + c: è l'indeterminata con riferimento
 *     a n + r, più (o per) i termini di indice da a n + r + 1 ad a n + c.
 *     Il termine non deve dipendere da n né da un indice più esterno: se
 *     dipendesse da n, passando a n + 1 cambierebbero tutti i termini e non
 *     basterebbe aggiungere gli ultimi; se dipendesse da un indice esterno,
 *     la stessa lettera indicherebbe somme diverse. */
static CkRat ck_eval_big(const CkNode *node) {
    int product = node->kind == CK_PROD;
    long long lower, a, c, zero;
    if (!ck_affine(ck_eval(node->a), &zero, &lower) || zero != 0) { ck_unsupported("estremo inferiore di una somma non costante"); return ck_rat_int(0); }
    if (!ck_affine(ck_eval(node->b), &a, &c) || a < 0) { ck_unsupported("estremo superiore di una somma non della forma a n + c"); return ck_rat_int(0); }
    CkRat total = ck_rat_int(product ? 1 : 0);

    /* 8a. */
    if (a == 0) {
        if (c < lower - 1 || c - lower >= CK_MAX_UNROLL) { ck_unsupported("somma con estremi che il verificatore non tratta"); return total; }
        for (long long k = lower; k <= c && ck_status == CK_ACCEPTED; k++) {
            CkRat value = ck_eval_body(node, ck_rat_int(k));
            total = product ? ck_rat_mul(total, value) : ck_rat_add(total, value, 0);
        }
        return total;
    }

    /* 8b. */
    int bound = ck_mentions(node->c, ck_variable) && node->name != ck_variable;
    for (int i = 0; i < ck_env_count; i++)
        if (ck_env[i].name != node->name && ck_mentions(node->c, ck_env[i].name)) bound = 1;
    if (bound) { ck_unsupported("somma il cui termine dipende dalla variabile di induzione o da un altro indice"); return total; }
    int v = ck_var_big(node, lower, a, c, ck_fixing);
    long long reference = ck_vars[v].offset;
    if (c - reference > CK_MAX_EXTRA) { ck_unsupported("troppi termini tra due estremi della stessa somma"); return total; }
    total = ck_rat_poly(ck_poly_variable(v));
    for (long long j = reference + 1; j <= c && ck_status == CK_ACCEPTED; j++) {
        CkRat value = ck_eval_term(node, a, j);
        total = product ? ck_rat_mul(total, value) : ck_rat_add(total, value, 0);
    }
    return total;
}

/* Toglie da *rest, che è almeno 2, il suo più piccolo fattore primo: lo
 * ritorna, e mette in *times quante volte lo divideva. Si prova a dividere
 * per 2, 3, 4, ...: il primo divisore trovato è per forza primo, e se
 * nessuno fino alla radice quadrata divide, il numero stesso è primo. */
static long long ck_pop_prime(long long *rest, long long *times) {
    long long r = 2;
    while (r * r <= *rest && *rest % r != 0) r++;
    if (r * r > *rest) r = *rest;
    for (*times = 0; *rest % r == 0; (*times)++) *rest /= r;
    return r;
}

/* Ritorna il valore di (base)^(p n + q), con p diverso da zero, quando la
 * base vale la frazione B.
 *
 * Regole delle potenze, valide per esponenti interi e basi non nulle:
 * B^{p n + q} = (B^n)^p B^q, (u v)^n = u^n v^n, (u/v)^n = u^n / v^n. Con
 * queste la potenza si riduce a potenze n-esime di pochi mattoni, scelti in
 * modo che la stessa quantità sia scritta in un modo solo: 6^n = 2^n 3^n,
 * 4^n = (2^n)^2, (2x)^n = 2^n x^n. Numeratore e denominatore di B si
 * trattano separatamente.
 *
 * 8c. Un monomio c x^a y^b ..., con c un numero e x, y parametri. Il segno
 *     di c dà (-1)^n = s; il suo valore assoluto si scompone in fattori
 *     primi, e ogni primo r dà la lettera r^n; ogni parametro x dà la
 *     lettera x^n.
 * 8d. Un polinomio di più termini, nei soli parametri: è lui la base di una
 *     lettera.
 *
 * Una base che contiene n, o una somma, non ha una regola: (n + 1)^n non
 * diventa nulla di più semplice passando da n a n + 1. */
static CkRat ck_eval_power(CkRat base, long long p, long long q) {
    CkRat result = ck_rat_power(base, q);
    CkPoly side[2] = {base.num, base.den};
    if (base.num.count == 0) { ck_unsupported("zero elevato a un esponente che dipende da n"); return result; }
    ck_record(base.num);
    for (int v = 0; v < ck_var_count; v++) {
        /* Nel capitolo 13 fanno da parametri anche i numeri pi greco e
         * ln p: non dipendono da n, come (ln 3)^n. */
        CkVarKind kind = ck_vars[v].kind;
        int parameter = (kind == CK_VAR_LETTER && ck_vars[v].name != ck_variable) || (ck_real && (kind == CK_VAR_PI || (kind == CK_VAR_LN && ck_vars[v].prime)));
        if (!parameter && (ck_poly_uses(base.num, v) || ck_poly_uses(base.den, v))) {
            ck_unsupported("potenza con esponente che dipende da n e base che non è fatta di soli parametri");
            return result;
        }
    }

    /* Il numeratore con esponente p, il denominatore con esponente -p. */
    for (int i = 0; i < 2 && ck_status == CK_ACCEPTED; i++, p = -p) {
        if (side[i].count > 1) {
            /* 8d. */
            result = ck_rat_mul(result, ck_rat_power(ck_rat_poly(ck_poly_variable(ck_var_of_base(CK_VAR_EXP, 0, side[i]))), p));
            continue;
        }

        /* 8c. Il segno del coefficiente, che è una frazione. */
        const CkTerm *t = &side[i].term[0];
        __int128 part[2] = {t->coef.num, t->coef.den};
        if (part[0] < 0) {
            if (p % 2) result = ck_rat_mul(result, ck_rat_poly(ck_poly_variable(ck_var_sign())));
            part[0] = -part[0];
        }

        /* I fattori primi di numeratore e denominatore del coefficiente. */
        for (int j = 0; j < 2; j++) {
            if (part[j] > CK_MAX_FACTORED) { ck_unsupported("numero troppo grande da scomporre in fattori primi"); return result; }
            for (long long rest = (long long)part[j], times; rest > 1;) {
                int letter = ck_var_of_base(CK_VAR_EXP, ck_pop_prime(&rest, &times), (CkPoly){0, NULL});
                result = ck_rat_mul(result, ck_rat_power(ck_rat_poly(ck_poly_variable(letter)), (j ? -times : times) * p));
            }
        }

        /* I parametri. */
        for (int v = 0; v < CK_MAX_VARS; v++) {
            if (!t->e[v]) continue;
            int letter = ck_var_of_base(CK_VAR_EXP, 0, ck_poly_variable(v));
            result = ck_rat_mul(result, ck_rat_power(ck_rat_poly(ck_poly_variable(letter)), t->e[v] * p));
        }
    }
    return result;
}

/* I polinomi delle voci "brick" del certificato in corso: i fattori in cui
 * provare a scomporre l'argomento di un logaritmo (8g). Hanno il termine
 * direttivo di coefficiente 1, e si ricalcolano a ogni valutazione. */
static _Thread_local CkPoly ck_bricks[CK_MAX_BRICKS];
static _Thread_local int ck_brick_count;

/* Ritorna p, che non è il polinomio nullo, diviso per il coefficiente del
 * suo termine direttivo; mette quel coefficiente in *lead. */
static CkPoly ck_poly_monic(CkPoly p, CkNum *lead) {
    *lead = p.term[p.count - 1].coef;
    return ck_poly_mul(p, ck_poly_number(ck_num_inv(*lead)));
}

/* Ritorna ln|p| come polinomio nelle lettere-logaritmo (7f).
 *
 * 8g. Il logaritmo. Le regole ln|u v| = ln|u| + ln|v| e ln|u^e| = e ln|u|
 *     valgono per ogni u e v diversi da zero: per questo si lavora con
 *     ln|.|, senza dover conoscere il segno dei fattori. Dove l'enunciato è
 *     definito l'argomento di (ln a) è positivo, quindi ln a = ln|a|.
 *
 *     Il polinomio si scompone in fattori, e ogni fattore B dà una lettera,
 *     ln|B|:
 *       - il coefficiente del termine direttivo è un numero: va nei suoi
 *         fattori primi, ln|c| = somma degli e ln p;
 *       - una lettera x comune a tutti i termini, con esponente e, dà
 *         e ln|x|. Se la lettera è p^n dà e n ln p, se è B^n dà e n ln|B|,
 *         se è s = (-1)^n non dà nulla, perché |s| = 1; se è e^{m/Q} (7g,
 *         con Q un numero) dà e m / Q, perché ln e^u = u per ogni u reale;
 *       - i fattori che il certificato suggerisce con le voci "brick" si
 *         provano uno per uno, con la divisione esatta;
 *       - ciò che resta, se non è 1, è un fattore anche lui.
 *
 *     Alla correttezza non importa che la scomposizione sia la migliore:
 *     ogni passo è un'uguaglianza vera. Importa per riconoscere uguali due
 *     scritture della stessa quantità, come ln(n + 1) + ln(n + 2) e
 *     ln(n^2 + 3 n + 2): per questo i fattori li suggerisce chi ha trovato
 *     la dimostrazione. depth conta le basi una dentro l'altra. */
static CkPoly ck_ln_poly(CkPoly p, int depth) {
    const CkPoly none = {0, NULL};
    CkPoly result = ck_poly_number(ck_num_int(0));
    CkNum lead;
    if (p.count == 0) { ck_reject("l'enunciato contiene il logaritmo di un'espressione che vale zero"); return result; }
    if (depth > CK_MAX_ENV) { ck_unsupported("logaritmo che il verificatore non tratta"); return result; }

    /* Il coefficiente direttivo, nei suoi fattori primi. */
    p = ck_poly_monic(p, &lead);
    __int128 part[2] = {lead.num < 0 ? -lead.num : lead.num, lead.den};
    for (int j = 0; j < 2; j++) {
        if (part[j] > CK_MAX_FACTORED) { ck_unsupported("numero troppo grande da scomporre in fattori primi"); return result; }
        for (long long rest = (long long)part[j], times; rest > 1;) {
            int letter = ck_var_of_base(CK_VAR_LN, ck_pop_prime(&rest, &times), none);
            result = ck_poly_add(result, ck_poly_mul(ck_poly_number(ck_num_int(j ? -times : times)), ck_poly_variable(letter)), 0);
        }
    }

    /* Le lettere comuni a tutti i termini. Togliere a tutti lo stesso
     * esponente non cambia l'ordine dei termini. Le lettere create qui
     * dentro non compaiono in p: basta guardare quelle che già c'erano. */
    for (int v = 0, known = ck_var_count; v < known && ck_status == CK_ACCEPTED; v++) {
        const CkVar *x = &ck_vars[v];
        int low = p.term[0].e[v];
        for (int i = 1; i < p.count; i++)
            if (p.term[i].e[v] < low) low = p.term[i].e[v];
        if (low == 0) continue;
        CkTerm *t = ck_alloc(sizeof *t * (size_t)p.count);
        if (ck_status != CK_ACCEPTED) break;
        memcpy(t, p.term, sizeof *t * (size_t)p.count);
        for (int i = 0; i < p.count; i++) t[i].e[v] = (signed char)(t[i].e[v] - low);
        p.term = t;

        /* ln|lettera|, secondo il tipo. La lettera n si crea solo se serve:
         * nel capitolo 13 può non esserci una variabile di induzione. */
        CkPoly one;
        if (x->kind == CK_VAR_SIGN) continue;
        if (x->kind == CK_VAR_EXP) {
            CkPoly n = ck_poly_variable(ck_var_letter(ck_variable));
            one = ck_poly_mul(n, x->prime ? ck_poly_variable(ck_var_of_base(CK_VAR_LN, x->prime, none)) : ck_ln_poly(x->base, depth + 1));
        } else if (x->kind == CK_VAR_E && ck_poly_is_constant(x->below)) {
            one = ck_poly_mul(x->base, ck_poly_number(ck_num_inv(x->below.term[0].coef)));
        } else {
            one = ck_poly_variable(ck_var_of_base(CK_VAR_LN, 0, ck_poly_variable(v)));
        }
        result = ck_poly_add(result, ck_poly_mul(ck_poly_number(ck_num_int(low)), one), 0);
    }

    /* I fattori suggeriti: ognuno finché divide. Il grado scende a ogni
     * divisione, quindi il ciclo finisce; il tetto è una cautela. */
    for (int i = 0, steps = 0; i < ck_brick_count && ck_status == CK_ACCEPTED; i++) {
        CkPoly quotient;
        while (steps++ < 4 * CK_MAX_EXPONENT && !ck_poly_is_constant(p) && ck_poly_divides(ck_bricks[i], p, &quotient)) {
            p = quotient;
            result = ck_poly_add(result, ck_poly_variable(ck_var_of_base(CK_VAR_LN, 0, ck_bricks[i])), 0);
        }
    }

    /* Ciò che resta: 1, oppure un ultimo fattore. */
    if (ck_status == CK_ACCEPTED && !ck_poly_is_constant(p))
        result = ck_poly_add(result, ck_poly_variable(ck_var_of_base(CK_VAR_LN, 0, p)), 0);
    return result;
}

/* Ritorna ln|node|, per un argomento diverso da zero.
 *
 * Finché l'argomento è scritto come un prodotto, un quoziente, un opposto, un
 * valore assoluto, una potenza a esponente intero o una radice si applicano
 * le regole di 8g a com'è scritto, con ln|u| = ln|-u| = ln||u|| e
 * ln|u^{1/m}| = (1/m) ln|u|, senza svolgere i conti: di (n + 1)^3 si prende
 * 3 ln|n + 1|, invece di sviluppare il cubo e doverlo poi scomporre di
 * nuovo. Il valore assoluto e la radice compaiono solo nel capitolo 13, ed è
 * l'unico modo in cui lì un valore assoluto si calcola. Il resto si
 * calcola, e va a ck_ln_poly(): numeratore meno denominatore. Per "è
 * definito per ogni n" (capitolo 9) ogni pezzo calcolato conta come un
 * divisore: non deve annullarsi. */
static CkPoly ck_ln_node(const CkNode *node) {
    long long a, c;
    if (ck_status != CK_ACCEPTED) return ck_poly_number(ck_num_int(0));
    if (node->kind == CK_MUL || node->kind == CK_DIV) return ck_poly_add(ck_ln_node(node->a), ck_ln_node(node->b), node->kind == CK_DIV);
    if (node->kind == CK_NEG || (ck_real && node->kind == CK_ABS)) return ck_ln_node(node->a);
    if (ck_real && node->kind == CK_RADICAL && node->a->kind == CK_NUMBER && node->a->value > 0)
        return ck_poly_mul(ck_poly_number(ck_num_make(1, node->a->value)), ck_ln_node(node->b));
    if (node->kind == CK_POW && ck_affine(ck_eval(node->b), &a, &c) && a == 0)
        return ck_poly_mul(ck_poly_number(ck_num_int(c)), ck_ln_node(node->a));
    CkRat x = ck_eval(node);
    ck_record(x.num);
    return ck_poly_add(ck_ln_poly(x.num, 0), ck_ln_poly(x.den, 0), 1);
}

/* Ritorna il termine di indice `index` della successione name.
 *
 * 8e. Definita con una formula: si calcola la formula con il suo parametro
 *     legato all'indice. La formula non nomina altre lettere (lo controlla
 *     ck_read_certificate()), quindi ciò che è legato in questo momento non
 *     la tocca.
 * 8f. Definita per ricorrenza: si tiene una finestra di `order` termini
 *     consecutivi e la si fa scorrere in avanti. Con un indice numerico la
 *     finestra parte dai valori iniziali; con l'indice a n + c parte dalle
 *     indeterminate X(a n + r), ..., X(a n + r + order - 1), dove r è il
 *     riferimento. */
static CkRat ck_eval_sequence(char name, CkRat index) {
    const CkSequence *s = NULL;
    long long a, c, steps;
    CkRat window[CK_MAX_ORDER];
    for (int i = 0; i < ck_sequence_count; i++)
        if (ck_sequences[i].name == name) s = &ck_sequences[i];
    if (!s) { ck_unsupported("successione che il certificato non definisce"); return ck_rat_int(0); }

    /* 8e. */
    if (s->order == 0) {
        if (ck_env_count == CK_MAX_ENV) { ck_unsupported("troppe definizioni una dentro l'altra"); return ck_rat_int(0); }
        ck_env[ck_env_count++] = (CkBinding){s->parameter, index};
        CkRat value = ck_eval(s->formula);
        ck_env_count--;
        return value;
    }

    /* 8f. */
    if (!ck_affine(index, &a, &c) || a < 0) { ck_unsupported("indice di successione non della forma a n + c"); return ck_rat_int(0); }

    /* La finestra di partenza, e di quanti posti farla scorrere. */
    if (a == 0) {
        for (int j = 0; j < s->order; j++) window[j] = ck_rat_int(s->init[j]);
        steps = c;
    } else {
        int first = -1;
        for (int i = 0; i < ck_var_count && first < 0; i++)
            if (ck_vars[i].kind == CK_VAR_SEQ && ck_vars[i].name == name && ck_vars[i].dilation == a && ck_vars[i].position == 0) first = i;
        if (first < 0)
            for (int j = 0; j < s->order; j++) {
                int v = ck_var_new((CkVar){.kind = CK_VAR_SEQ, .name = name, .dilation = a, .offset = c, .position = j});
                if (j == 0) first = v;
            }
        for (int j = 0; j < s->order; j++) ck_lower_reference(first + j, c);
        for (int j = 0; j < s->order; j++) window[j] = ck_rat_poly(ck_poly_variable(first + j));
        steps = c - ck_vars[first].offset;
    }
    if (steps < 0 || steps > CK_MAX_UNROLL) { ck_unsupported("indice di successione che il verificatore non tratta"); return ck_rat_int(0); }

    /* Ogni passo: il termine nuovo, e la finestra un posto più avanti. */
    for (long long step = 0; step < steps && ck_status == CK_ACCEPTED; step++) {
        CkRat next = ck_rat_int(0);
        for (int i = 0; i < s->order; i++) next = ck_rat_add(next, ck_rat_mul(ck_rat_int(s->coef[i]), window[s->order - 1 - i]), 0);
        for (int j = 0; j + 1 < s->order; j++) window[j] = window[j + 1];
        window[s->order - 1] = next;
    }
    return window[0];
}

/* Ritorna il fattoriale dell'espressione node: il prodotto di j per j da 1
 * a node. L'indice si chiama '#', un nome che un certificato non può
 * scrivere: così tutti i fattoriali sono la stessa famiglia di prodotti, e
 * nessun prodotto scritto nel certificato si confonde con loro. */
static CkRat ck_eval_factorial(const CkNode *node) {
    CkNode *product = ck_node(CK_PROD), *one = ck_node(CK_NUMBER), *index = ck_node(CK_LETTER);
    one->value = 1;
    index->name = product->name = '#';
    product->a = one;
    product->b = node;
    product->c = index;
    return ck_eval_big(product);
}

/* Ritorna il valore dell'albero node. */
static CkRat ck_eval(const CkNode *node) {
    long long a, c;
    if (ck_status != CK_ACCEPTED) return ck_rat_int(0);
    if (ck_real && (node->kind == CK_POW || node->kind == CK_LN || node->kind == CK_LNABS || node->kind == CK_ABS || (node->kind >= CK_EXP && node->kind <= CK_PI)))
        return ck_real_eval(node);
    switch (node->kind) {
    case CK_NUMBER:
        return ck_rat_int(node->value);
    case CK_LETTER:
        /* Un indice legato, un parametro con il suo valore fissato, un
         * parametro come lettera, o la variabile di induzione. */
        for (int i = ck_env_count - 1; i >= 0; i--)
            if (ck_env[i].name == node->name) return ck_env[i].value;
        for (int i = 0; i < ck_fixed_count && ck_fixing; i++)
            if (ck_fixed[i].name == node->name) return ck_fixed[i].value;
        if (node->name != ck_variable) return ck_rat_poly(ck_poly_variable(ck_var_letter(node->name)));
        if (ck_numeric) return ck_rat_int(ck_point);
        return ck_rat_poly(ck_poly_add(ck_poly_variable(ck_var_letter(ck_variable)), ck_poly_number(ck_num_int(ck_shift)), 0));
    case CK_NEG:
        return ck_rat_add(ck_rat_int(0), ck_eval(node->a), 1);
    case CK_ADD:
        return ck_rat_add(ck_eval(node->a), ck_eval(node->b), 0);
    case CK_SUB:
        return ck_rat_add(ck_eval(node->a), ck_eval(node->b), 1);
    case CK_MUL:
        return ck_rat_mul(ck_eval(node->a), ck_eval(node->b));
    case CK_DIV:
        return ck_rat_div(ck_eval(node->a), ck_eval(node->b));
    case CK_SUM: case CK_PROD:
        return ck_eval_big(node);
    case CK_SEQ:
        return ck_eval_sequence(node->name, ck_eval(node->a));
    case CK_FACT:
        return ck_eval_factorial(node->a);
    case CK_LN: case CK_LNABS:
        /* 8g. Per "è definito per ogni n" (capitolo 9) l'argomento di ln
         * deve essere positivo, e una regola per stabilirlo qui non c'è. */
        if (ck_fixing && node->kind == CK_LN) { ck_unsupported("non so stabilire che l'argomento di un logaritmo è positivo"); return ck_rat_int(0); }
        return ck_rat_poly(ck_ln_node(node->a));
    case CK_POW: {
        /* Esponente intero: prodotti ripetuti. Esponente p n + q: le regole
         * delle potenze. */
        CkRat base = ck_eval(node->a);
        if (!ck_affine(ck_eval(node->b), &a, &c)) { ck_unsupported("esponente non della forma p n + q"); return ck_rat_int(0); }
        return a == 0 ? ck_rat_power(base, c) : ck_eval_power(base, a, c);
    }
    case CK_BINOM: {
        /* "x su r" con r intero non negativo: il prodotto di (x - r + j)/j
         * per j da 1 a r, un polinomio in x. Altrimenti x!/(r! (x - r)!). */
        if (ck_affine(ck_eval(node->b), &a, &c) && a == 0) {
            CkRat x = ck_eval(node->a), result = ck_rat_int(1);
            if (c < 0 || c > CK_MAX_EXTRA) { ck_unsupported("coefficiente binomiale che il verificatore non tratta"); return result; }
            for (long long j = 1; j <= c && ck_status == CK_ACCEPTED; j++)
                result = ck_rat_div(ck_rat_mul(result, ck_rat_add(x, ck_rat_int(c - j), 1)), ck_rat_int(j));
            return result;
        }
        CkNode *gap = ck_node(CK_SUB);
        gap->a = node->a;
        gap->b = node->b;
        return ck_rat_div(ck_eval_factorial(node->a), ck_rat_mul(ck_eval_factorial(node->b), ck_eval_factorial(gap)));
    }
    case CK_EXP: case CK_SIN: case CK_COS: case CK_ATAN: case CK_RADICAL: case CK_PI:
        ck_unsupported("il certificato di induzione usa un operatore delle funzioni di una variabile reale, che lì il verificatore non conosce");
        break;
    case CK_TAN: case CK_COT: case CK_ARCSIN: case CK_ARCCOS:
        /* Le parole dei soli limiti (capitolo 14): qui arrivano da un
         * certificato di induzione o del capitolo 13, che non le conoscono. */
        ck_unsupported("un operatore dei limiti (tan, cot, arcsin, arccos), che qui il verificatore non conosce");
        break;
    case CK_ABS:
        ck_unsupported("il valore assoluto non si calcola in un certificato di induzione");
        break;
    default:
        ck_unsupported("una parola degli enunciati sugli insiemi in un certificato di induzione");
    }
    return ck_rat_int(0);
}

/* =============================================================================
 * 9. DEFINITO PER OGNI n
 * ============================================================================
 *
 * La voce "defined" afferma che, con i parametri ai valori che indica,
 * l'enunciato è definito per ogni intero n dal caso base b in su. Qui lo si
 * controlla: è vero se nessun divisore del conto dei due membri vale zero.
 *
 * Quali divisori. Sono di due specie.
 *
 *   9a. Quelli che si incontrano calcolando i due membri in n, con le somme
 *       prese come lettere: polinomi in n e nelle altre lettere, che non
 *       devono annullarsi per nessun n >= b.
 *   9b. Quelli nascosti nei termini di una somma o di un prodotto. La
 *       lettera vale la somma fino all'indice a n + r. I termini di indice
 *       fino ad a b + r si calcolano uno per uno, con i numeri. Ogni altro
 *       ha indice a n + r - i per un n >= b + 1 e un i tra 0 e a - 1: il suo
 *       conto, fatto con n lettera, dà divisori che sono polinomi in n e
 *       non devono annullarsi per nessun n >= b + 1.
 *
 * Come si stabilisce che un polinomio non si annulla per nessun n >= m. Le
 * regole sono poche e nessuna cerca: ciascuna è un conto che finisce.
 *
 *   9c. Una lettera che moltiplica tutti i termini si mette da parte, se non
 *       vale mai zero: la potenza p^n di un primo; un prodotto, se nessuno
 *       dei suoi fattori è zero (come in 9b, guardando il valore del
 *       termine invece dei suoi divisori).
 *   9d. Ciò che resta è un polinomio nella sola n: c_0 + c_1 n + ... +
 *       c_d n^d. Limite di Cauchy: ogni sua radice reale x soddisfa
 *       |x| <= 1 + M, dove M è il più grande dei |c_i / c_d|. Infatti se
 *       |x| > 1 + M allora
 *
 *           |c_0 + ... + c_{d-1} x^{d-1}| <= |c_d| M (|x|^d - 1)/(|x| - 1) < |c_d| |x|^d,
 *
 *       e il termine di grado più alto non può essere compensato dagli
 *       altri. Oltre quel limite non ci sono radici; fino a lì gli interi
 *       sono finiti, e si provano uno per uno.
 *   9e. Oppure è un polinomio nella sola lettera T = p^n: stesso limite per
 *       T, e si provano p^m, p^{m+1}, ... finché non lo superano.
 *   9f. Oppure i suoi termini hanno tutti lo stesso segno e sono fatti di n
 *       (con m >= 0) e di potenze di primi, e almeno uno non può valere
 *       zero: una somma di quantità dello stesso segno, di cui una non
 *       nulla, non è zero.
 *
 * La lettera s = (-1)^n si tratta come nel controllo 3: due volte, con 1 e
 * con -1 al suo posto. Con 1 contano solo gli n pari, con -1 i dispari.
 *
 * Le risposte sono tre anche qui: non si annulla mai; si annulla in un n
 * preciso, e allora la voce "defined" dice il falso; non si sa.
 */

/* Le voci di un certificato, come sono state lette. I valori della voce
 * "defined" stanno in ck_fixed[] (capitolo 8). */
typedef struct {
    char variable;
    long long base;
    const CkNode *left, *right;         /* i due membri dell'enunciato */
    int relation;                       /* 0: left = right; 1: left >= right; 2: left > right.
                                           Per (<= L R) e (< L R) i membri sono già scambiati */
    const CkNode *factor;               /* W, per un'uguaglianza */
    long long start;                    /* disuguaglianza: la voce start, s (15b) */
    const CkNode *step[4];              /* disuguaglianza: U, V, P e T della voce step (15b) */
    const CkNode *generic[CK_MAX_GENERIC];
    int generics;
    const CkNode *brick[CK_MAX_BRICKS]; /* i fattori suggeriti per i logaritmi */
    int bricks;
    int defined;                        /* 1 se c'è la voce "defined" */
    char recurrence;                    /* la successione della voce "recurrence" (vedi in testa), o 0 */
    long long first, shift;             /* i0 e r di "recurrence" */
    int order;                          /* d di "recurrence" */
    const CkNode *initial[CK_MAX_ORDER];/* le voci "initial", in ordine */
    int initials;
    const CkNode *rule;                 /* la voce "rule" */
    const CkNode *closed;               /* C, il secondo membro dell'enunciato prima dell'identità */
    const CkNode *sets;                 /* certificato "sets": l'enunciato; altrimenti NULL */
    int checked;                        /* 1 per un certificato dei capitoli 11 e 12, già controllato mentre lo si leggeva */
} CkCertificate;

static int ck_never_zero(CkPoly q, long long from, long long *where, int depth);

/* 9d. Il limite di Cauchy di c[0] + c[1] x + ... + c[degree] x^degree, con
 * c[degree] diverso da zero: 1 più la parte intera del più grande dei
 * |c_i / c_degree|. Per ogni intero x con |x| maggiore del limite, quindi
 * maggiore di 1 + M, il polinomio non è zero e ha il segno di
 * c_degree x^degree (vedi in testa al capitolo). Con degree 0 vale 1. */
static __int128 ck_cauchy_limit(const CkNum *c, int degree) {
    CkNum most = ck_num_int(0);
    for (int i = 0; i < degree; i++) {
        CkNum size = ck_num_mul(c[i], ck_num_inv(c[degree]));
        if (size.num < 0) size = ck_num_neg(size);
        if (ck_num_add(size, ck_num_neg(most)).num > 0) most = size;
    }
    return 1 + most.num / most.den;
}

/* 9c. Ritorna 1 se la lettera v non vale zero per nessun n >= from, 0 se
 * vale zero per n = *where, -1 se non si sa. */
static int ck_letter_never_zero(int v, long long from, long long *where, int depth) {
    CkVar x = ck_vars[v];
    long long last = x.dilation * from + x.offset;
    if (x.kind == CK_VAR_EXP && x.prime) return 1;
    if (x.kind != CK_VAR_BIG || x.node->kind != CK_PROD) return -1;
    if (last - x.lower >= CK_MAX_UNROLL || x.dilation > CK_MAX_EXTRA) return -1;

    /* I fattori di indice fino ad a from + r, uno per uno. Uno nullo
     * annulla il prodotto già per n = from. */
    for (long long k = x.lower; k <= last && ck_status == CK_ACCEPTED; k++) {
        CkRat value = ck_eval_body(x.node, ck_rat_int(k));
        if (!ck_poly_is_constant(value.num)) return -1;
        if (value.num.count == 0) { *where = from; return 0; }
    }

    /* Gli altri, con n lettera. */
    for (long long i = 0; i < x.dilation && ck_status == CK_ACCEPTED; i++) {
        int answer = ck_never_zero(ck_eval_term(x.node, x.dilation, x.offset - i).num, from + 1, where, depth + 1);
        if (answer != 1) return answer;
    }
    return 1;
}

/* Ritorna 1 se il polinomio q non vale zero per nessun intero n >= from, 0
 * se vale zero per n = *where (che è almeno from), -1 se non si sa. depth
 * conta i prodotti uno dentro l'altro, per fermare la ricorsione. */
static int ck_never_zero(CkPoly q, long long from, long long *where, int depth) {
    int n = ck_var_letter(ck_variable), step = ck_sign_var < 0 ? 1 : 2;
    if (depth > CK_MAX_ENV) return -1;
    for (int sign = 1; sign >= (ck_sign_var < 0 ? 1 : -1); sign -= 2) {
        /* Con s al suo valore contano solo gli n pari, o solo i dispari:
         * first è il primo. */
        CkPoly p = ck_poly_at_sign(q, sign);
        long long first = from + (step == 2 && (from % 2 != 0) != (sign < 0));
        if (ck_status != CK_ACCEPTED) return -1;
        if (p.count == 0) { *where = first; return 0; }

        /* 9c. Per ogni lettera l'esponente più basso tra i termini, cioè
         * quanto è comune a tutti. `main` è la lettera, oltre a n, il cui
         * esponente cambia da un termine all'altro; `others` quante sono. */
        signed char low[CK_MAX_VARS] = {0};
        int main = n, others = 0, uses_n = 0, degree = 0;
        for (int v = 0; v < ck_var_count; v++) {
            int high = 0;
            low[v] = v == n ? 0 : p.term[0].e[v];
            for (int i = 0; i < p.count; i++) {
                if (p.term[i].e[v] < low[v]) low[v] = p.term[i].e[v];
                if (p.term[i].e[v] > high) high = p.term[i].e[v];
            }
            if (v == n) { uses_n = high > 0; continue; }
            if (low[v] > 0) {
                int answer = ck_letter_never_zero(v, from, where, depth);
                if (answer != 1) return answer;
            }
            if (high > low[v]) { main = v; others++; }
        }

        /* 9f. Più lettere insieme: termini dello stesso segno. */
        if (others > 1 || (others == 1 && (uses_n || ck_vars[main].kind != CK_VAR_EXP || !ck_vars[main].prime))) {
            int plain = from >= 0, certain = 0;
            for (int i = 0; i < p.count; i++) {
                int positive = 1;
                if ((p.term[i].coef.num > 0) != (p.term[0].coef.num > 0)) plain = 0;
                for (int v = 0; v < ck_var_count; v++) {
                    if (p.term[i].e[v] == low[v]) continue;
                    if (v == n) positive = from >= 1;
                    else if (ck_vars[v].kind != CK_VAR_EXP || !ck_vars[v].prime) plain = 0;
                }
                if (positive) certain = 1;
            }
            if (!plain || !certain) return -1;
            continue;
        }

        /* 9d, 9e. Un polinomio in una sola quantità: i coefficienti per
         * grado, e il limite di Cauchy. */
        CkNum c[CK_MAX_EXPONENT + 1];
        for (int i = 0; i <= CK_MAX_EXPONENT; i++) c[i] = ck_num_int(0);
        for (int i = 0; i < p.count; i++) {
            int e = p.term[i].e[main] - low[main];
            c[e] = p.term[i].coef;
            if (e > degree) degree = e;
        }
        __int128 limit = ck_cauchy_limit(c, degree);
        if (ck_status != CK_ACCEPTED) return -1;
        if (degree == 0) continue;

        /* I valori da provare: n da first in su, finché la quantità (n
         * stessa, oppure p^n) non supera il limite. */
        __int128 value = first, prime = ck_vars[main].prime;
        if (main != n) {
            if (first < 0) return -1;
            value = 1;
            for (long long k = 0; k < first && value <= limit; k++)
                if (__builtin_mul_overflow(value, prime, &value)) value = limit + 1;
        } else if (limit - first > (__int128)CK_MAX_SCAN * step) {
            return -1;
        }
        for (long long x = first; value <= limit && ck_status == CK_ACCEPTED; x += step) {
            /* Schema di Horner, dal grado più alto. */
            CkNum at = ck_num_int(0);
            for (int i = degree; i >= 0; i--) at = ck_num_add(ck_num_mul(at, ck_num_make(value, 1)), c[i]);
            if (ck_status == CK_ACCEPTED && at.num == 0) { *where = x; return 0; }
            for (int k = 0; k < step && value <= limit; k++) {
                if (main == n) value++;
                else if (__builtin_mul_overflow(value, prime, &value)) value = limit + 1;
            }
        }
    }
    return ck_status == CK_ACCEPTED ? 1 : -1;
}

/* 9a, 9b. Annota i divisori dell'enunciato calcolato con i parametri ai
 * valori della voce "defined". È chiamata in tutte e due le valutazioni,
 * quella di prova compresa: anche questi conti possono abbassare un
 * riferimento. */
static void ck_defined_divisors(const CkCertificate *cert) {
    /* I valori dei parametri: numeri, calcolati una volta sola. */
    for (int i = 0; i < ck_fixed_count && ck_trial; i++) {
        ck_fixed[i].value = ck_eval(ck_fixed[i].tree);
        if (!ck_poly_is_constant(ck_fixed[i].value.num) || !ck_poly_is_constant(ck_fixed[i].value.den))
            ck_reject("il valore dato a un parametro non è un numero");
    }
    ck_fixing = ck_recording = 1;
    ck_divisor_count = 0;

    /* 9a. I due membri in n. */
    ck_record_from = cert->base;
    ck_numeric = 0;
    ck_shift = 0;
    ck_eval(cert->left);
    ck_eval(cert->right);

    /* 9b. I termini nascosti. La tabella può crescere mentre la si scorre:
     * un termine può contenere un'altra somma. */
    ck_record_from = cert->base + 1;
    for (int v = 0; v < ck_var_count && ck_status == CK_ACCEPTED; v++) {
        CkVar x = ck_vars[v];
        long long last = x.dilation * cert->base + x.offset;
        if (x.kind != CK_VAR_BIG || !x.stated) continue;
        if (last - x.lower >= CK_MAX_UNROLL || x.dilation > CK_MAX_EXTRA) { ck_unsupported("somma con troppi termini da controllare uno per uno"); break; }
        for (long long k = x.lower; k <= last && ck_status == CK_ACCEPTED; k++) ck_eval_body(x.node, ck_rat_int(k));
        for (long long i = 0; i < x.dilation && ck_status == CK_ACCEPTED; i++) ck_eval_term(x.node, x.dilation, x.offset - i);
    }

    /* Le voci "generic": con quei valori devono essere numeri diversi da
     * zero, o il teorema non si applica al punto. */
    for (int i = 0; i < cert->generics && ck_status == CK_ACCEPTED; i++) {
        CkRat g = ck_eval(cert->generic[i]);
        if (!ck_poly_is_constant(g.num) || !ck_poly_is_constant(g.den) || g.num.count == 0)
            ck_unsupported("con i valori dati ai parametri una voce generic non è un numero diverso da zero");
    }
    ck_fixing = ck_recording = 0;
}

/* Stabilisce, con le regole da 9c a 9f, che nessun divisore annotato si
 * annulla. Uno che si annulla rende falsa la voce "defined"; uno di cui non
 * si sa dire rende il certificato non controllabile. */
static void ck_defined_decide(void) {
    static _Thread_local char text[96];
    ck_fixing = 1;
    for (int i = 0; i < ck_divisor_count && ck_status == CK_ACCEPTED; i++) {
        long long where = 0;
        int answer = ck_never_zero(ck_divisors[i].value, ck_divisors[i].from, &where, 0);
        if (answer < 0) ck_unsupported("non so stabilire che un divisore dell'enunciato non si annulla mai");
        if (answer == 0) {
            snprintf(text, sizeof text, "l'enunciato non è definito per %c = %lld: un divisore vale zero", ck_variable, where);
            ck_reject(text);
        }
    }
    ck_fixing = 0;
}

/* =============================================================================
 * 10. ENUNCIATI SUGLI INSIEMI
 * ============================================================================
 *
 * Un certificato "sets" porta solo l'enunciato:
 *
 *     certificate sets
 *     statement (= (diff (diff S T) V) (diff S (union T V)))
 *     end
 *
 * Non serve altro, perché qui il verificatore non ricontrolla una
 * dimostrazione: decide l'enunciato da capo, con un conto che finisce.
 *
 * IL TEOREMA. Se il certificato è accettato, l'enunciato vale per ogni
 * scelta degli insiemi indicati dalle lettere. Gli oggetti sono di tre tipi
 * che non si mescolano: insiemi di elementi (le lettere e ciò che se ne
 * ottiene con unione, intersezione, differenza); collezioni di insiemi
 * (l'insieme delle parti, e la collezione che contiene solo l'insieme
 * vuoto); insiemi di coppie (i prodotti cartesiani).
 *
 * COME SI DECIDE. Con k lettere ogni elemento sta in una delle 2^k - 1
 * "regioni" del diagramma di Venn: quella degli elementi che appartengono
 * proprio a certe lettere e non alle altre (la regione di chi non appartiene
 * a nessuna non serve: nessuna espressione la contiene).
 *
 *   10a. Un insieme di elementi costruito dalle lettere è un'unione di
 *        regioni. A = B vale se e solo se ogni regione che sta in uno e non
 *        nell'altro è vuota; A incluso in B, se ogni regione di A fuori da B
 *        è vuota. Quindi la verità dell'enunciato dipende solo da QUALI
 *        regioni sono vuote, e ogni scelta di regioni vuote si realizza
 *        davvero: basta mettere un elemento in ciascuna delle altre. Provate
 *        tutte le 2^(2^k - 1) scelte, l'enunciato è deciso.
 *   10b. Coppie. (a, b) sta in A per B se a sta in A e b in B: conta solo in
 *        quali regioni stanno a e b. Due insiemi di coppie sono uguali se
 *        contengono le stesse coppie per ogni scelta di due regioni non
 *        vuote.
 *   10c. Collezioni. Un insieme X sta nell'insieme delle parti di A se è
 *        incluso in A: conta solo quali regioni X tocca, e se ha elementi
 *        fuori da tutte le lettere (e allora non è incluso in nessuna
 *        espressione). X può toccare un insieme qualsiasi di regioni non
 *        vuote; è l'insieme vuoto se non ne tocca nessuna e non ha elementi
 *        fuori. Due collezioni sono uguali se contengono gli stessi X per
 *        ogni scelta di regioni toccate.
 *
 * "Esiste un insieme" non è trattato: lì conta anche quanti elementi ha una
 * regione, e il conto è un altro.
 */

/* Il tipo di ciò che un albero denota. ANY è l'insieme vuoto, che sta al
 * posto di un oggetto di qualunque tipo. */
typedef enum { CK_SET_WRONG, CK_SET_ANY, CK_SET_ELEMENTS, CK_SET_FAMILY, CK_SET_PAIRS } CkSetType;

/* Le lettere dell'enunciato in corso: la lettera ck_set_names[i] è l'insieme
 * di indice i, e la regione r (da 1 a 2^k - 1) è fatta degli elementi che
 * stanno nell'insieme i esattamente quando il bit i di r è 1. */
static _Thread_local char ck_set_names[4];
static _Thread_local int ck_set_count;

/* Mette tra le lettere dell'enunciato quelle dell'albero node. */
static void ck_set_collect(const CkNode *node) {
    if (!node) return;
    if (node->kind == CK_LETTER && !memchr(ck_set_names, node->name, (size_t)ck_set_count)) {
        if (ck_set_count == 4) { ck_unsupported("più di quattro insiemi in un enunciato"); return; }
        ck_set_names[ck_set_count++] = node->name;
    }
    ck_set_collect(node->a);
    ck_set_collect(node->b);
}

/* Ritorna il tipo dell'espressione node, o CK_SET_WRONG se i suoi pezzi sono
 * di tipi che non stanno insieme. */
static CkSetType ck_set_type(const CkNode *node) {
    CkSetType a = node->a ? ck_set_type(node->a) : CK_SET_WRONG, b = node->b ? ck_set_type(node->b) : CK_SET_WRONG;
    int plain = (a == CK_SET_ELEMENTS || a == CK_SET_ANY) && (b == CK_SET_ELEMENTS || b == CK_SET_ANY || node->kind == CK_POWER);
    switch (node->kind) {
    case CK_LETTER:    return CK_SET_ELEMENTS;
    case CK_EMPTY:     return CK_SET_ANY;
    case CK_ONLYEMPTY: return CK_SET_FAMILY;
    case CK_POWER:     return plain ? CK_SET_FAMILY : CK_SET_WRONG;
    case CK_TIMES:     return plain ? CK_SET_PAIRS : CK_SET_WRONG;
    case CK_UNION: case CK_INTER: case CK_DIFF: case CK_SYMDIFF:
        if (a == CK_SET_WRONG || b == CK_SET_WRONG) return CK_SET_WRONG;
        if (a == CK_SET_ANY) return b;
        return (b == CK_SET_ANY || a == b) ? a : CK_SET_WRONG;
    default:           return CK_SET_WRONG;
    }
}

/* Ritorna x unito, intersecato, tolto o in differenza simmetrica con y,
 * secondo kind. Vale bit per bit: per gli insiemi di regioni, e per i valori
 * 0 e 1 di "appartiene". */
static unsigned ck_set_combine(CkKind kind, unsigned x, unsigned y) {
    return kind == CK_UNION ? x | y : kind == CK_INTER ? x & y : kind == CK_DIFF ? x & ~y : x ^ y;
}

/* 10a. Ritorna le regioni di cui è fatto l'insieme di elementi node: il bit
 * r - 1 è 1 se la regione r ne fa parte. */
static unsigned ck_set_regions(const CkNode *node) {
    if (node->kind == CK_EMPTY) return 0;
    if (node->kind != CK_LETTER) return ck_set_combine(node->kind, ck_set_regions(node->a), ck_set_regions(node->b));
    int index = (int)((const char *)memchr(ck_set_names, node->name, (size_t)ck_set_count) - ck_set_names);
    unsigned regions = 0;
    for (unsigned r = 1; r < 1u << ck_set_count; r++)
        if (r >> index & 1) regions |= 1u << (r - 1);
    return regions;
}

/* 10b. Ritorna 1 se una coppia con il primo elemento nella regione first e
 * il secondo nella regione second sta nell'insieme di coppie node. */
static unsigned ck_set_has_pair(const CkNode *node, unsigned first, unsigned second) {
    if (node->kind == CK_EMPTY) return 0;
    if (node->kind == CK_TIMES) return (ck_set_regions(node->a) >> (first - 1) & 1) && (ck_set_regions(node->b) >> (second - 1) & 1);
    return ck_set_combine(node->kind, ck_set_has_pair(node->a, first, second), ck_set_has_pair(node->b, first, second)) & 1;
}

/* 10c. Ritorna 1 se un insieme X che tocca proprio le regioni di `touched`,
 * e che ha elementi fuori da tutte le lettere se outside è 1, sta nella
 * collezione node. */
static unsigned ck_set_has_subset(const CkNode *node, unsigned touched, int outside) {
    if (node->kind == CK_EMPTY) return 0;
    if (node->kind == CK_ONLYEMPTY) return !outside && touched == 0;
    if (node->kind == CK_POWER) return !outside && (touched & ~ck_set_regions(node->a)) == 0;
    return ck_set_combine(node->kind, ck_set_has_subset(node->a, touched, outside), ck_set_has_subset(node->b, touched, outside)) & 1;
}

/* Ritorna 1 se la relazione node (uguale, incluso, diverso) vale quando le
 * regioni non vuote sono quelle di alive, 0 se non vale, -1 se i due membri
 * non sono dello stesso tipo. */
static int ck_set_relation(const CkNode *node, unsigned alive) {
    CkSetType a = ck_set_type(node->a), b = ck_set_type(node->b), type = a == CK_SET_ANY ? b : a;
    int equal = 1, inside = 1;
    if (a == CK_SET_WRONG || b == CK_SET_WRONG || (b != CK_SET_ANY && b != type)) return -1;
    if (type == CK_SET_FAMILY) {
        /* Ogni insieme di regioni non vuote: i sottoinsiemi di alive, dal
         * più grande al vuoto. */
        for (unsigned touched = alive;; touched = (touched - 1) & alive) {
            for (int outside = 0; outside < 2; outside++) {
                unsigned x = ck_set_has_subset(node->a, touched, outside), y = ck_set_has_subset(node->b, touched, outside);
                if (x != y) equal = 0;
                if (x && !y) inside = 0;
            }
            if (touched == 0) break;
        }
    } else if (type == CK_SET_PAIRS) {
        for (unsigned first = 1; first < 1u << ck_set_count; first++)
            for (unsigned second = 1; second < 1u << ck_set_count; second++) {
                if (!(alive >> (first - 1) & 1) || !(alive >> (second - 1) & 1)) continue;
                unsigned x = ck_set_has_pair(node->a, first, second), y = ck_set_has_pair(node->b, first, second);
                if (x != y) equal = 0;
                if (x && !y) inside = 0;
            }
    } else {
        unsigned x = ck_set_regions(node->a) & alive, y = ck_set_regions(node->b) & alive;
        equal = x == y;
        inside = (x & ~y) == 0;
    }
    return node->kind == CK_SUBSET ? inside : node->kind == CK_NEQ ? !equal : equal;
}

/* Ritorna 1 se l'enunciato node è vero quando le regioni non vuote sono
 * quelle di alive, 0 se è falso, -1 se è scritto male. */
static int ck_set_truth(const CkNode *node, unsigned alive) {
    if (node->kind == CK_EQ || node->kind == CK_SUBSET || node->kind == CK_NEQ) return ck_set_relation(node, alive);
    if (node->kind != CK_AND && node->kind != CK_OR && node->kind != CK_IMPLIES && node->kind != CK_IFF && node->kind != CK_NOT) return -1;
    int p = ck_set_truth(node->a, alive), q = node->kind == CK_NOT ? 0 : ck_set_truth(node->b, alive);
    if (p < 0 || q < 0) return -1;
    switch (node->kind) {
    case CK_AND:     return p && q;
    case CK_OR:      return p || q;
    case CK_IMPLIES: return !p || q;
    case CK_IFF:     return p == q;
    default:         return !p;
    }
}

/* Decide l'enunciato sugli insiemi statement: lo accetta se vale per ogni
 * scelta delle regioni vuote, lo respinge se per una non vale. Allora il
 * motivo descrive insiemi per cui è falso: un elemento, chiamato con il
 * numero della sua regione, in ogni regione non vuota. */
static void ck_check_sets(const CkNode *statement) {
    static _Thread_local char text[256];
    ck_set_count = 0;
    ck_set_collect(statement);
    for (unsigned alive = 0; alive < 1u << ((1u << ck_set_count) - 1) && ck_status == CK_ACCEPTED; alive++) {
        int truth = ck_set_truth(statement, alive);
        if (truth < 0) ck_unsupported("enunciato sugli insiemi che il verificatore non sa leggere: tipi diversi, o parole di un altro linguaggio");
        if (truth != 0) continue;

        /* Gli insiemi del controesempio, una lettera alla volta. */
        int length = snprintf(text, sizeof text, "l'enunciato sugli insiemi è falso, per esempio con");
        for (int i = 0; i < ck_set_count; i++) {
            length += snprintf(text + length, sizeof text - (size_t)length, "%s %c = {", i ? "," : "", ck_set_names[i]);
            for (unsigned r = 1, listed = 0; r < 1u << ck_set_count; r++)
                if ((alive >> (r - 1) & 1) && (r >> i & 1)) length += snprintf(text + length, sizeof text - (size_t)length, "%s%u", listed++ ? ", " : "", r);
            length += snprintf(text + length, sizeof text - (size_t)length, "}");
        }
        ck_reject(text);
    }
}

/* =============================================================================
 * 11. INSIEMI QUALSIASI: MODELLI FINITI E DIMOSTRAZIONI PER ASSURDO
 * ============================================================================
 *
 * Gli enunciati del capitolo 28 di mathresearcher parlano di insiemi
 * qualsiasi e di simboli di cui si sa solo ciò che dicono le ipotesi:
 * elementi con un nome, applicazioni di uno o due argomenti (un'operazione
 * è un'applicazione di due), parti di un insieme e relazioni. Il
 * certificato li dichiara, una voce per riga, prima dell'enunciato:
 *
 *     sort S               un insieme; in un modello "sort S 3": tre elementi,
 *                          i numeri 0, 1, 2 (anche "sort S 0": vuoto)
 *     symbol perp S S S    gli insiemi degli argomenti, poi quello del valore,
 *     symbol u S           oppure bool per una parte o una relazione
 *     symbol R S S bool
 *
 * L'enunciato ha l'operatore davanti e tutte le parentesi, come nei capitoli
 * precedenti, ma i nomi sono parole (lettere, cifre e _):
 *
 *     termine    := nome | (nome termine [termine])
 *     condizione := true | (= termine termine) | (nome termine [termine])
 *                 | (not c) | (and c c) | (or c c) | (implies c c) | (iff c c)
 *                 | (forall x S c) | (exists x S c)
 *                 | (forallpart X S c) | (existspart X S c)
 *                 | (equipotent A B)                               (11j)
 *
 * In una condizione, (nome termine...) è una parte o una relazione
 * applicata: "x sta in X", "(x, y) sta in R". Un nome è la variabile legata
 * più interna che si chiama così, altrimenti un simbolo. Il lettore
 * controlla gli insiemi: f(x) solo con x nel dominio di f, un'uguaglianza
 * solo tra due elementi dello stesso insieme. (forallpart X S c) è "per
 * ogni parte X di S vale c", e in c (X t) dice che t sta in X (11g).
 *
 * Un'interpretazione dà a ogni insieme dei suoi elementi, quanti si vuole,
 * anche infiniti, anche nessuno; a ogni simbolo un elemento, una funzione o
 * un sottoinsieme, come dice la dichiarazione. Un quantificatore su parti
 * prova tutti i sottoinsiemi di S, compresi il vuoto e S. I certificati
 * hanno quattro forme; le ultime due dimostrano lo stesso teorema.
 *
 *   11a. "certificate counterexample", con una voce "table" per simbolo:
 *        un'interpretazione finita in cui l'enunciato è falso. TEOREMA: non
 *        è vero che l'enunciato vale per ogni scelta degli insiemi e dei
 *        simboli.
 *   11m. "certificate saturation": come 11c, con clausole e deduzioni
 *        esplicite invece di casi e istanze scelti dal verificatore.
 *   11b. "certificate example", con le stesse voci: un'interpretazione in
 *        cui l'enunciato è vero. TEOREMA: esistono degli insiemi, con il
 *        numero di elementi indicato, e dei simboli per cui vale.
 *   11c. "certificate structure", con le voci case, instance e witness
 *        (11d), part (11g) e define (11j). TEOREMA: l'enunciato vale per
 *        ogni scelta degli insiemi, finiti o infiniti, anche vuoti, e dei
 *        simboli.
 *
 * Per 11a e 11b si calcola: con insiemi finiti un quantificatore prova ogni
 * elemento (uno su parti, ogni sottoinsieme), un simbolo si legge nella sua
 * tabella, e il valore
 * dell'enunciato è un conto finito e completo. Le tabelle hanno una cella
 * per ogni scelta degli argomenti, il primo che cambia più in fretta: per
 * un'operazione su S di 2 elementi le celle sono (0,0), (1,0), (0,1), (1,1).
 * Ogni valore deve stare nel suo insieme: così un elemento con un nome in
 * un insieme vuoto, o un'applicazione da un insieme con elementi a uno
 * vuoto, non si possono scrivere, ed è giusto, perché non esistono.
 *
 * 11h. LE PARTI E LE APPLICAZIONI COME OGGETTI
 *
 * Due voci sort in più dichiarano un insieme fatto di altri, con il suo
 * simbolo di struttura:
 *
 *     sort PS parts S inPS     le parti di S; (inPS t X): t sta nella parte X
 *     sort MST maps S T apMST  le applicazioni da S a T; (apMST f x) è f(x)
 *
 * In un'interpretazione ammessa PS è l'insieme di tutte le parti di S, con
 * l'appartenenza vera, e MST quello di tutte le applicazioni da S a T, con
 * l'applicazione vera. Nei modelli (11a, 11b) la grandezza e la tabella non
 * si scrivono: le calcola il verificatore, 2^n per le parti e m^n per le
 * applicazioni, con S di n elementi e T di m. La parte numero k contiene
 * l'elemento i quando il bit i di k è 1; l'applicazione numero k manda i
 * nella cifra i di k scritto in base m, la cifra 0 essendo quella delle
 * unità. Ogni parte, e ogni applicazione, ha così un solo numero: il
 * modello è quello vero, non uno in cui mancano delle parti.
 *
 * Le dimostrazioni (11c) possono avere, dopo l'enunciato e prima dei casi,
 * delle voci "axiom C": C viene supposta vera in ogni caso, come la
 * negazione dell'enunciato. Il verificatore la accetta solo se è una legge,
 * vera in ogni interpretazione ammessa:
 *
 *   - l'estensionalità di PS, (forall X PS (forall Y PS (implies (forall t
 *     S (iff (inPS t X) (inPS t Y))) (= X Y)))): una parte è l'insieme dei
 *     suoi elementi, e due con gli stessi elementi sono la stessa;
 *   - l'estensionalità di MST, (forall f MST (forall g MST (implies (forall
 *     t S (= (apMST f t) (apMST g t))) (= f g)))): un'applicazione è la
 *     tabella dei suoi valori;
 *   - una comprensione, (forall p1 A1 ... (exists Z PS (forall t S (iff (inPS
 *     t Z) C)))), con C una condizione in cui Z non compare. Fissati i
 *     parametri, \{t \in S \mid C\} è una parte di S, quindi un elemento di
 *     PS, e rende vera la condizione. Se Z comparisse in C non sarebbe una
 *     definizione: con C = (not (inPS t Z)) sarebbe la parte di Russell, che
 *     non esiste, e da lei seguirebbe tutto;
 *   - (11k) un'applicazione con due valori, (forall p S (forall u T (forall
 *     v T (exists h MST (forall x S (and (implies (= x p) (= (apMST h x) u))
 *     (implies (not (= x p)) (= (apMST h x) v))))))). Vedi 11k.
 *
 * Gli insiemi vuoti (11f): PS non lo è mai (c'è la parte vuota), e MST lo è
 * esattamente quando S non è vuoto e T sì; le scelte degli insiemi vuoti
 * che non rispettano queste regole non corrispondono a nessuna
 * interpretazione ammessa, e non si provano.
 *
 * 11i. I NUMERI SCRITTI
 *
 *     sort Num numbers n1 n2 n3   i numeri 1, 2, 3 dell'enunciato: n1, n2, n3
 *                                 sono elementi con un nome, tutti diversi,
 *                                 e Num non ha altri elementi
 *
 * In un modello Num ha tanti elementi quanti i nomi, e il k-esimo nome vale
 * k (da 0): la sua tabella non si scrive. Un'interpretazione ammessa ha i
 * numeri distinti e nient'altro in Num; se un certificato 11b non ha
 * insiemi qualsiasi né altri simboli che i numeri e quelli di 11h, le
 * interpretazioni ammesse sono tutte quella del modello, a meno del nome
 * degli elementi, e "esiste un'interpretazione in cui vale" vuol dire
 * "l'enunciato vale". Num non è mai vuoto. In 11c è un insieme qualsiasi con
 * quei nomi, senza leggi in più: ciò che vi si dimostra vale a maggior
 * ragione.
 *
 * 11j. L'EQUIPOTENZA E LE APPLICAZIONI DEFINITE
 *
 *     (equipotent A B)    A e B sono equipotenti; un lato è un insieme
 *                         dichiarato, o il prodotto di due tra parentesi,
 *                         (equipotent (S T) (T S))
 *
 * In un'interpretazione vuol dire che c'è una biiezione da A a B, o, che è
 * lo stesso, che ci sono due funzioni \varphi da A a B e \psi da B ad A con
 * \psi(\varphi(x)) = x per ogni x di A e \varphi(\psi(y)) = y per ogni y di B.
 * Le due forme si equivalgono senza l'assioma della scelta: l'inversa di una
 * biiezione dà a y l'unico x con \varphi(x) = y, una descrizione e non una
 * scelta; e da \psi(\varphi(x)) = x segue l'iniettività, da \varphi(\psi(y)) =
 * y la suriettività. Con un lato prodotto x è una coppia, e una funzione verso
 * un prodotto sono le sue componenti, ognuna di due argomenti se parte da un
 * prodotto. Le due identità, scritte con i simboli, sono la condizione D che
 * costruisce ck_identities(): per ogni lato i "per ogni" sulle sue
 * componenti, poi un'uguaglianza per componente,
 *
 *     (and (forall x S (= (psi (phi x)) x)) (forall y T (= (phi (psi y)) y)))
 *
 * per (equipotent S T), e componente per componente con i prodotti.
 *
 * Nei modelli (11a, 11b) l'equipotenza vale se i due lati hanno tanti
 * elementi quanti: tra insiemi finiti c'è una biiezione se e solo se è così
 * (numerati da 0 a n - 1 gli elementi dei due, l'i-esimo va nell'i-esimo; e
 * una biiezione accoppia ogni elemento dell'uno con uno solo dell'altro). È un
 * conto finito e completo, e vale solo nei modelli: nelle dimostrazioni il
 * numero degli elementi non entra.
 *
 * Nelle dimostrazioni (11c) un'equipotenza è una condizione elementare, come
 * quelle che cominciano con un quantificatore (11e), e ha tre voci:
 *
 *   witness (equipotent A B) p... q...   nomi nuovi: le componenti di
 *                    \varphi, una per componente di B, ognuna una funzione da
 *                    A, poi quelle di \psi; se ne trae "(equipotent A B)
 *                    implica D". È 11d per un "esiste" su delle funzioni: se
 *                    in M A e B sono equipotenti, ai nomi si danno una
 *                    biiezione e la sua inversa; se no, funzioni qualsiasi, che
 *                    ci sono quando A e B sono vuoti insieme o non vuoti
 *                    insieme (sotto, per gli altri casi).
 *   instance (equipotent A B) g... h...  simboli che ci sono già, con gli
 *                    insiemi giusti: se ne trae "D implica (equipotent A B)",
 *                    vero in ogni M per la definizione stessa.
 *   define G A1 [A2] R C                 un nome nuovo G, una funzione da A1
 *                    [per A2] a R, e la sua definizione C, da cui si trae C.
 *                    C deve essere (forall x1 A1 [(forall x2 A2] S((G x1
 *                    [x2])))) con S(v) una di queste forme, in cui G compare
 *                    solo dove è scritto:
 *
 *       d1. (= v t)                        il valore è il termine t;
 *       d2. (forall y C (iff (inR y v) c))  R è l'insieme delle parti di C, e
 *                                          v la parte degli y per cui vale c;
 *       d3. (forall y E S((apR v y)))       R è l'insieme delle funzioni da E,
 *                                          e v quella con i valori dati da S.
 *
 * Perché una voce define non fa accettare il falso. Per induzione sulla
 * forma, per ogni valore degli argomenti c'è in M uno e un solo oggetto v che
 * rende vera S(v): per d1 il valore di t, che non dipende da G; per d2 la parte
 * {y di C : c}, che è un elemento di R perché in un'interpretazione ammessa R
 * ha tutte le parti di C (11h), e una sola perché due parti con gli stessi
 * elementi sono la stessa; per d3 la funzione che a ogni y di E dà l'unico
 * oggetto della forma interna, che è un elemento di R perché R ha tutte le
 * funzioni da E, e una sola perché due funzioni con gli stessi valori sono la
 * stessa. La funzione G che a ogni argomento dà quel v esiste dunque, come
 * insieme di coppie (per separazione nel prodotto), senza nessuna scelta,
 * perché il valore è unico; G non compariva prima, quindi dargli quel valore
 * non cambia nulla di ciò che c'era, e C è vera in M. Se G comparisse dentro t
 * o c non sarebbe una definizione: (= (G x) (f (G x))) non ha soluzioni se f
 * non ha punti fissi, e (iff (inR y (G x)) (not (inR y (G x)))) mai.
 *
 * Gli insiemi vuoti (11f). Un lato è vuoto quando lo è una sua componente.
 * Un'equipotenza vale falso se uno solo dei due lati è vuoto (nessuna
 * funzione va da un insieme con elementi a uno vuoto), vero se lo sono tutti e
 * due (le funzioni vuote). I nomi di una voce witness equipotent esistono
 * quando i due lati sono vuoti insieme o non vuoti insieme: per gli altri Z le
 * voci che li nominano, lei compresa, sono lasciate fuori, come quelle con un
 * nome di un insieme vuoto, e lì l'equipotenza è falsa in ogni M. Senza
 * questa regola "S non vuoto implica T non vuoto" passerebbe, con una
 * biiezione da S a T vuoto a cui si dà un nome. Un nome di una voce define
 * esiste quando esistono quelli della sua definizione, e ne prende le
 * condizioni (CkSymbol.need e CkSymbol.pairs).
 *
 * 11k. LE APPLICAZIONI CON DUE VALORI
 *
 * Fissati p in S e u, v in T, la regola "x va in u se x = p, in v
 * altrimenti" dà a ogni x di S un valore, uno solo (x = p o no, non tutte e
 * due), e il valore sta in T: è un'applicazione da S a T, quindi un
 * elemento di MST, che le contiene tutte, e rende vera la condizione. Con u
 * = v è l'applicazione costante. Se S è vuoto non c'è nessun p, se T è
 * vuoto nessun u: la legge non dice nulla, ed è vera anche lì. La forma è
 * fissa, lettera per lettera (ck_map_point()): un'altra condizione, anche
 * vera, non si accetta, perché per accettarla servirebbe dimostrarla.
 *
 * TEOREMA, con le voci sort di 11h: per 11c, l'enunciato vale in ogni
 * interpretazione ammessa, cioè con gli insiemi qualsiasi scelti
 * liberamente, anche vuoti o infiniti, e quelli di parti e di applicazioni
 * fatti di tutte le parti e di tutte le applicazioni; per 11a e 11b, quanto
 * detto sopra, nel modello con le parti e le applicazioni vere. Con 11j, in
 * ogni teorema (equipotent A B) vuol dire "c'è una biiezione da A a B", e
 * nessuna voce usa l'assioma della scelta.
 */

/* Un insieme dichiarato da una voce sort: un insieme qualsiasi, oppure
 * (11h) l'insieme delle parti di un altro o delle applicazioni tra due. */
typedef struct {
    const char *name; /* Nome terminato da zero, posseduto dall'arena del certificato. */
    size_t size;  /* 11a, 11b: elementi 0, ..., size-1; nelle prove (size_t)-1. */
    int kind;     /* 0 un insieme qualsiasi, 1 le parti di base, 2 le applicazioni da base a target,
                     3 (11i) i numeri scritti, ognuno con il suo nome */
    int base, target;  /* posti in ck_sorts[]; -1 dove non servono */
    int symbol;   /* 11h: il simbolo di struttura, posto in ck_symbols[]; -1 per un insieme qualsiasi */
} CkSort;

/* Il "valore" di una parte o di una relazione: vero o falso. Occupa il posto
 * distinto da ogni indice di insieme rappresentabile. */
#define CK_BOOL INT_MAX

/* Un simbolo: dichiarato da una voce symbol, oppure un nome nuovo dato da una
 * voce witness (11d) o part (11g), che vale solo nel suo caso. */
typedef struct {
    const char *name; /* Nome terminato da zero, posseduto dall'arena del certificato. */
    int arity;    /* 0, 1 o 2 argomenti */
    int arg[2];   /* gli insiemi degli argomenti: posti in ck_sorts[] */
    int result;   /* l'insieme del valore, o CK_BOOL */
    int witness;  /* 1 per un nome dato da witness, da part (11g) o da define (11j) */
    unsigned need;   /* 11f: gli insiemi (bit i: quello di posto i) che devono avere elementi perché il nome
                        indichi qualcosa: il suo insieme per un elemento dato da witness; per un nome di
                        define quelli della sua definizione; 0 per gli altri */
    unsigned pairs;  /* 11j: le coppie di lati di ck_pairs[] (bit k: la coppia k) che devono essere vuoti
                        insieme, o non vuoti insieme, perché il nome indichi qualcosa */
    size_t *table; /* 11a, 11b: valori delle celle sullo heap del modello; NULL se manca. */
} CkSymbol;

static _Thread_local CkSort *ck_sorts;
static _Thread_local size_t ck_sort_capacity;
static _Thread_local int ck_sort_count;
static _Thread_local CkSymbol *ck_symbols;
static _Thread_local size_t ck_symbol_capacity;
static _Thread_local int ck_symbol_count;
static _Thread_local int ck_declared;  /* i simboli dichiarati: i primi ck_declared di ck_symbols[] */

/* Dimensiona gli insiemi dichiarati; ogni nodo conserva indici e i nomi
 * vivono nell'arena, quindi spostare il vettore non invalida riferimenti.
 * INT_MAX e riservato al tipo booleano, non a un insieme dichiarato. */
static int ck_sorts_reserve(size_t need) {
    if (need>INT_MAX) { ck_unsupported("troppi insiemi per la memoria disponibile");return 0; }
    return ck_reserve((void **)&ck_sorts,&ck_sort_capacity,need,sizeof *ck_sorts);
}

/* Dimensiona il deposito indipendente dei simboli. La memoria e posseduta
 * dal certificato; i nodi conservano soltanto indici, non indirizzi delle
 * celle che realloc puo spostare. Overflow o allocazione fallita danno
 * NON CONTROLLABILE, senza accettare un prefisso delle dichiarazioni. */
static int ck_symbols_reserve(size_t need) {
    if (need > INT_MAX) { ck_unsupported("troppi simboli per la memoria disponibile"); return 0; }
    return ck_reserve((void **)&ck_symbols, &ck_symbol_capacity, need, sizeof *ck_symbols);
}

/* Un blocco posseduto dal modello verificato: data e la tabella allocata,
 * next il blocco successivo. Le tabelle non occupano l'arena fissa usata
 * per l'algebra: la loro grandezza dipende dal certificato e dalla memoria
 * disponibile, senza un limite sulla cardinalita degli insiemi. */
typedef struct CkModelBlock CkModelBlock;
struct CkModelBlock { void *data; CkModelBlock *next; };
static _Thread_local CkModelBlock *ck_model_blocks;

/* Libera le tabelle del certificato precedente, prima di leggerne un altro. */
static void ck_model_clear(void) {
    while (ck_model_blocks) {
        CkModelBlock *b = ck_model_blocks;
        ck_model_blocks = b->next;
        free(b->data); free(b);
    }
}

/* Il prodotto per dimensionare una tabella. Un trabocco indica che il
 * modello non entra nello spazio di indirizzi, non una cardinalita vietata. */
static int ck_model_product(size_t a, size_t b, size_t *out) {
    if (a && b > (size_t)-1 / a) { ck_unsupported("memoria non indirizzabile per il modello"); return 0; }
    *out = a * b;
    return 1;
}

/* Legge un indice o una cardinalita nell'intero spazio indirizzabile,
 * senza passare da un intero con segno piu piccolo. Un overflow non e un
 * certificato falso: e un numero che questa macchina non rappresenta. */
static int ck_model_size(size_t *value) {
    ck_skip();
    if (!isdigit((unsigned char)*ck_cursor)) return 0;
    size_t n = 0;
    while (isdigit((unsigned char)*ck_cursor)) {
        unsigned digit = (unsigned)(*ck_cursor++ - '0');
        if (n > ((size_t)-1 - digit) / 10) { ck_unsupported("indice del modello non indirizzabile"); return 0; }
        n = 10 * n + digit;
    }
    *value = n;
    return 1;
}

/* Alloca count valori del modello e ne registra la proprieta; anche una
 * tabella vuota ha un puntatore, per distinguerla da una tabella mancante. */
static size_t *ck_model_table(size_t count) {
    size_t bytes;
    if (!ck_model_product(count, sizeof(size_t), &bytes)) return NULL;
    CkModelBlock *b = malloc(sizeof *b);
    void *data = b ? malloc(bytes ? bytes : 1) : NULL;
    if (!data) { free(b); ck_unsupported("memoria disponibile insufficiente per il modello"); return NULL; }
    b->data = data; b->next = ck_model_blocks; ck_model_blocks = b;
    return data;
}

/* Un livello dei quantificatori del certificato. Durante la lettura name
 * e il nome, sort l'insieme e part distingue una parte da un elemento.
 * Durante il controllo del modello value e l'elemento legato, bits il
 * vettore della parte, posseduto dal quantificatore attivo e NULL fuori
 * dalla valutazione. Le celle sono possedute dal vettore ck_bound; tutti
 * gli accessi usano indici, perche il vettore puo spostarsi. */
typedef struct {
    const char *name; /* Nome terminato da zero, posseduto dall'arena del certificato. */
    int sort, part;
    size_t value;
    unsigned char *bits;
} CkBound;
static _Thread_local CkBound *ck_bound;
static _Thread_local size_t ck_bound_capacity;
static _Thread_local int ck_bound_count;

/* 11h, 11j. Ritorna un nodo nuovo di tipo kind, con valore value e operandi
 * a e b. */
static CkNode *ck_make(CkKind kind, long long value, const CkNode *a, const CkNode *b) {
    CkNode *node = ck_node(kind);
    node->value = value;
    node->a = a;
    node->b = b;
    return node;
}

/* I due lati di un'equipotenza: ogni riga ha una o due componenti,
 * indicate da indici di insieme; -1 nella seconda cella indica un lato
 * semplice. Il vettore e posseduto dal certificato, i nodi ne tengono solo
 * l'indice canonico. Non si impacchettano identificatori in quattro bit. */
typedef struct { int sort[2][2]; } CkSides;
static _Thread_local CkSides *ck_sides;
static _Thread_local size_t ck_sides_capacity;
static _Thread_local int ck_sides_count;

/* Registra i lati canonici, riusando l'indice quando tutte le componenti
 * coincidono. Cosi l'uguaglianza strutturale dei nodi resta indipendente
 * dall'ordine di lettura delle occorrenze dello stesso enunciato. */
static long long ck_sides_code(int sort[2][2]) {
    for (int n=0;n<ck_sides_count;n++) {
        int same=1;
        for (int k=0;k<2;k++) for (int i=0;i<2;i++) same &= ck_sides[n].sort[k][i]==sort[k][i];
        if (same) return n;
    }
    if (ck_sides_count==INT_MAX || !ck_reserve((void **)&ck_sides,&ck_sides_capacity,
                                             (size_t)ck_sides_count+1,sizeof *ck_sides)) {
        ck_unsupported("memoria del verificatore esaurita per i lati");return 0;
    }
    int id=ck_sides_count++;
    memcpy(ck_sides[id].sort,sort,sizeof ck_sides[id].sort);
    return id;
}

/* Ritorna quante componenti ha il lato k dei lati value: 1 o 2. */
static int ck_side_count(long long value,int k) { return ck_sides[value].sort[k][1]>=0?2:1; }

/* Ritorna l'insieme della componente i del lato k dei lati value. */
static int ck_side_sort(long long value,int k,int i) { return ck_sides[value].sort[k][i]; }

/* 11j. Ritorna gli insiemi del lato k, come bit: il lato è vuoto quando lo è
 * uno di loro. */
static unsigned ck_side_mask(long long value, int k) {
    unsigned mask = 0;
    for (int i = 0; i < ck_side_count(value, k); i++) mask |= 1u << ck_side_sort(value, k, i);
    return mask;
}

/* Legge un nome (una lettera, poi lettere, cifre e _) e mette in *out una
 * copia terminata da zero, valida fino al prossimo certificato. La memoria
 * dell'arena cresce col testo, senza una lunghezza lessicale compilata.
 * Ritorna 0 se il nome manca o le risorse finiscono, con *out=NULL. */
static int ck_name(const char **out) {
    *out = NULL;
    ck_skip();
    if (!isalpha((unsigned char)*ck_cursor)) return 0;
    const char *start=ck_cursor;
    while (isalnum((unsigned char)*ck_cursor) || *ck_cursor=='_') ck_cursor++;
    size_t length=(size_t)(ck_cursor-start);
    if (length>=CK_ARENA_BYTES) { ck_unsupported("memoria del verificatore esaurita per un nome");return 0; }
    char *name=ck_alloc(length+1);
    if (ck_status!=CK_ACCEPTED) return 0;
    memcpy(name,start,length);name[length]=0;
    *out=name;
    return 1;
}

/* Ritorna il posto dell'insieme di nome name, o -1. */
static int ck_sort_of(const char *name) {
    for (int i = 0; i < ck_sort_count; i++)
        if (strcmp(ck_sorts[i].name, name) == 0) return i;
    return -1;
}

/* Ritorna il posto del simbolo di nome name, o -1. */
static int ck_symbol_of(const char *name) {
    for (int i = 0; i < ck_symbol_count; i++)
        if (strcmp(ck_symbols[i].name, name) == 0) return i;
    return -1;
}

/* 11j. Legge i due lati di (equipotent A B), dopo la parola: ognuno il nome
 * di un insieme dichiarato, o due tra parentesi, (S T). Ritorna il valore del
 * nodo (ck_sides_code()). */
static long long ck_read_sides(void) {
    int sort[2][2] = {{-1, -1}, {-1, -1}};
    for (int k = 0; k < 2; k++) {
        const char *name;
        ck_skip();
        int open = *ck_cursor == '(';
        if (open) ck_cursor++;
        for (int i = 0; i < 1 + open; i++)
            if (!ck_name(&name) || (sort[k][i] = ck_sort_of(name)) < 0) {
                ck_reject("certificato scritto male: un lato di equipotent è un insieme dichiarato, o due tra parentesi");
                return 0;
            }
        ck_skip();
        if (open && *ck_cursor != ')') { ck_reject("certificato scritto male: parentesi chiusa attesa"); return 0; }
        if (open) ck_cursor++;
    }
    return ck_sides_code(sort);
}

/* Legge un termine e ne ritorna l'albero; mette in *sort il suo insieme, o
 * CK_BOOL per una parte o una relazione applicata. Un termine scritto male,
 * o con un argomento nell'insieme sbagliato, rende il certificato
 * sbagliato. */
static const CkNode *ck_read_term(int *sort) {
    const char *name;
    CkNode *node = ck_node(CK_APP);
    *sort = -1;
    ck_skip();
    int open = *ck_cursor == '(';
    if (open) ck_cursor++;
    if (ck_status != CK_ACCEPTED || !ck_name(&name)) { ck_reject("certificato scritto male: termine atteso"); return node; }

    /* Una variabile: senza parentesi, la più interna con quel nome. Con le
     * parentesi, una parte legata applicata a un termine (11g). Una parte
     * legata non è un elemento: scritta senza parentesi è un errore. */
    for (int i = ck_bound_count - 1; i >= 0; i--) {
        if (strcmp(ck_bound[i].name, name) != 0) continue;
        if (ck_bound[i].part != open) {
            if (!open) { ck_reject("una parte legata è scritta dove serve un elemento"); return node; }
            break;
        }
        node->value = ck_bound_count - 1 - i;
        if (!open) {
            node->kind = CK_VAR;
            *sort = ck_bound[i].sort;
            return node;
        }
        int got;
        if (ck_depth >= CK_MAX_DEPTH) { ck_unsupported("espressione con troppe parentesi una dentro l'altra"); return node; }
        node->kind = CK_PARTVAR;
        ck_depth++;
        node->a = ck_read_term(&got);
        ck_depth--;
        if (got != ck_bound[i].sort) ck_reject("un argomento non sta nell'insieme che il simbolo chiede");
        *sort = CK_BOOL;
        ck_skip();
        if (*ck_cursor != ')') ck_reject("certificato scritto male: parentesi chiusa attesa");
        else ck_cursor++;
        return node;
    }

    /* Un simbolo, con i suoi argomenti. */
    int s = ck_symbol_of(name);
    if (s < 0) { ck_reject("il certificato nomina un simbolo che non è dichiarato"); return node; }
    if (open != (ck_symbols[s].arity > 0)) { ck_reject("un simbolo è scritto con un numero di argomenti diverso da quello dichiarato"); return node; }
    if (ck_depth >= CK_MAX_DEPTH) { ck_unsupported("espressione con troppe parentesi una dentro l'altra"); return node; }
    node->value = s;
    *sort = ck_symbols[s].result;
    ck_depth++;
    for (int i = 0; i < ck_symbols[s].arity; i++) {
        int got;
        const CkNode *argument = ck_read_term(&got);
        if (got != ck_symbols[s].arg[i]) ck_reject("un argomento non sta nell'insieme che il simbolo chiede");
        if (i == 0) node->a = argument; else node->b = argument;
    }
    ck_depth--;
    ck_skip();
    if (!open) return node;
    if (*ck_cursor != ')') ck_reject("certificato scritto male: parentesi chiusa attesa");
    else ck_cursor++;
    return node;
}

/* Legge una condizione e ne ritorna l'albero (la grammatica è in testa al
 * capitolo). */
static const CkNode *ck_read_condition(void) {
    static const struct { const char *word; CkKind kind; int operands; } table[] = {
        {"not", CK_NOT, 1}, {"and", CK_AND, 2}, {"or", CK_OR, 2}, {"implies", CK_IMPLIES, 2}, {"iff", CK_IFF, 2},
        {"forall", CK_FORALL, 0}, {"exists", CK_EXISTS, 0}, {"forallpart", CK_FORALLPART, 0}, {"existspart", CK_EXISTSPART, 0},
    };
    const char *word;
    CkNode *node = ck_node(CK_TRUE);
    ck_skip();
    const char *start = ck_cursor;
    if (ck_status != CK_ACCEPTED) return node;
    if (*ck_cursor != '(') {
        if (!ck_name(&word) || strcmp(word, "true") != 0) ck_reject("certificato scritto male: condizione attesa");
        return node;
    }
    if (ck_depth >= CK_MAX_DEPTH) { ck_unsupported("espressione con troppe parentesi una dentro l'altra"); return node; }
    ck_cursor++;
    ck_skip();
    ck_depth++;
    int found = -1, sort[2];
    if (*ck_cursor == '=') {
        /* Un'uguaglianza tra due elementi dello stesso insieme. */
        ck_cursor++;
        node->kind = CK_EQ;
        node->a = ck_read_term(&sort[0]);
        node->b = ck_read_term(&sort[1]);
        if (sort[0] != sort[1] || sort[0] == CK_BOOL) ck_reject("un'uguaglianza tra elementi di insiemi diversi");
    } else if (!ck_name(&word)) {
        ck_reject("certificato scritto male: condizione attesa");
    } else if (strcmp(word, "equipotent") == 0) {
        /* 11j. Due insiemi, o prodotti, equipotenti. */
        node->kind = CK_EQUIPOTENT;
        node->value = ck_read_sides();
    } else {
        for (int i = 0; i < (int)(sizeof table / sizeof *table); i++)
            if (strcmp(table[i].word, word) == 0) found = i;
    }
    if (found < 0 && node->kind == CK_TRUE && ck_status == CK_ACCEPTED) {
        /* Una parte o una relazione applicata: si rilegge come termine. */
        ck_cursor = start;
        ck_depth--;
        node->kind = CK_EQ;
        node->a = ck_read_term(&sort[0]);
        if (sort[0] != CK_BOOL) ck_reject("serve una condizione, e il certificato scrive un elemento");
        return node;
    }
    if (found >= 0) {
        node->kind = table[found].kind;
        if (table[found].operands == 0) {
            /* (forall x S c): la variabile e il suo insieme restano in vista
             * mentre si legge c. Lo stesso per una parte (11g). */
            const char *set;
            if (ck_bound_count == INT_MAX) { ck_unsupported("memoria disponibile insufficiente per i quantificatori"); return node; }
            if (!ck_reserve((void **)&ck_bound, &ck_bound_capacity, (size_t)ck_bound_count + 1, sizeof *ck_bound)) return node;
            if (!ck_name(&ck_bound[ck_bound_count].name) || !ck_name(&set) || (node->value = ck_sort_of(set)) < 0) {
                ck_reject("certificato scritto male: dopo forall ed exists servono una variabile e un insieme dichiarato");
                return node;
            }
            ck_bound[ck_bound_count].part = node->kind == CK_FORALLPART || node->kind == CK_EXISTSPART;
            ck_bound[ck_bound_count++].sort = (int)node->value;
            node->a = ck_read_condition();
            ck_bound_count--;
        } else {
            node->a = ck_read_condition();
            if (table[found].operands == 2) node->b = ck_read_condition();
        }
    }
    ck_depth--;
    ck_skip();
    if (*ck_cursor != ')') ck_reject("certificato scritto male: parentesi chiusa attesa");
    else ck_cursor++;
    return node;
}

static _Thread_local long long ck_tried;

/* Quanti elementi i quantificatori possono provare, in tutto, ricalcolando
 * l'enunciato del certificato in corso su un modello: il budget che chi
 * chiama ha dato a ck_check(), o CK_MAX_EVAL.
 *
 * È la sola cosa che chi chiama può regolare, e non cambia che cosa si
 * accetta: il conto su un modello è finito e completo, e un budget più
 * largo lo lascia soltanto arrivare in fondo. Finito il budget la risposta
 * è "non so controllarlo", mai un sì. Prima era solo la costante: un
 * controesempio di 101 elementi sotto quattro quantificatori, che il motore
 * sa trovare, non si poteva certificare con nessuna opzione. */
static _Thread_local long long ck_eval_limit = CK_MAX_EVAL;

/* Ritorna il valore del termine t nel modello, con depth variabili legate;
 * per una parte legata applicata, 1 se l'argomento sta nella parte. */
static size_t ck_value(const CkNode *t, int depth) {
    if (t->kind == CK_VAR) return ck_bound[depth - 1 - t->value].value;
    if (t->kind == CK_PARTVAR) return ck_bound[depth - 1 - t->value].bits[ck_value(t->a, depth)];
    const CkSymbol *s = &ck_symbols[t->value];
    size_t cell = s->arity > 0 ? ck_value(t->a, depth) : 0;
    if (s->arity > 1) cell += ck_value(t->b, depth) * ck_sorts[s->arg[0]].size;
    return s->table[cell];
}

/* Ritorna 1 se la condizione c vale nel modello, con depth variabili legate.
 * Un quantificatore prova ogni elemento del suo insieme: oltre ck_eval_limit
 * prove il certificato non è controllabile. */
static int ck_holds(const CkNode *c, int depth) {
    if (ck_status != CK_ACCEPTED) return 0;
    switch (c->kind) {
    case CK_TRUE:    return 1;
    case CK_EQ:      return c->b ? ck_value(c->a, depth) == ck_value(c->b, depth) : ck_value(c->a, depth);
    case CK_NOT:     return !ck_holds(c->a, depth);
    case CK_AND:     return ck_holds(c->a, depth) && ck_holds(c->b, depth);
    case CK_OR:      return ck_holds(c->a, depth) || ck_holds(c->b, depth);
    case CK_IMPLIES: return !ck_holds(c->a, depth) || ck_holds(c->b, depth);
    case CK_IFF:     return ck_holds(c->a, depth) == ck_holds(c->b, depth);
    case CK_EQUIPOTENT: {
        /* 11j. Lo stesso numero di elementi (vedi la testa del capitolo). */
        size_t size[2] = {1, 1};
        for (int k = 0; k < 2; k++)
            for (int i = 0; i < ck_side_count(c->value, k); i++)
                if (!ck_model_product(size[k], ck_sorts[ck_side_sort(c->value, k, i)].size, &size[k])) return 0;
        return size[0] == size[1];
    }
    default:         break;
    }

    /* Un quantificatore su parti aumenta un vettore binario dalla parte
     * vuota alla piena. Non calcola 2^n in un intero e puo fermarsi anche
     * sulla prima parte, quando basta, indipendentemente dalla grandezza. */
    int every = c->kind == CK_FORALL || c->kind == CK_FORALLPART, parts = c->kind == CK_FORALLPART || c->kind == CK_EXISTSPART;
    size_t values = ck_sorts[c->value].size;
    if (!ck_reserve((void **)&ck_bound, &ck_bound_capacity, (size_t)depth + 1, sizeof *ck_bound)) return 0;
    if (parts) {
        unsigned char *bits = calloc(values ? values : 1, 1);
        if (!bits) { ck_unsupported("memoria disponibile insufficiente per una parte del modello"); return 0; }
        ck_bound[depth].bits = bits;
        int result = every;
        for (;;) {
            if (++ck_tried > ck_eval_limit) { ck_unsupported("lavoro di verifica del modello esaurito"); break; }
            if (ck_holds(c->a, depth + 1) != every) { result = !every; break; }
            if (ck_status != CK_ACCEPTED) break;
            size_t bit = 0;
            while (bit < values && bits[bit]) bits[bit++] = 0;
            if (bit == values) break;
            bits[bit] = 1;
        }
        ck_bound[depth].bits = NULL;
        free(bits);
        return result;
    }
    for (size_t x = 0; x < values && ck_status == CK_ACCEPTED; x++) {
        if (++ck_tried > ck_eval_limit) { ck_unsupported("il modello è troppo grande per calcolarvi l'enunciato"); return 0; }
        ck_bound[depth].value = x;
        if (ck_holds(c->a, depth + 1) != every) return !every;
    }
    return every;
}

/* 11d. LA DIMOSTRAZIONE PER ASSURDO, CON I SOLI ELEMENTI NOMINATI
 *
 * Il certificato 11c porta i dati di una dimostrazione per assurdo: si
 * suppone che l'enunciato E sia falso, e se ne trae una contraddizione. Le
 * voci, dopo l'enunciato, sono di tre tipi:
 *
 *   case A           comincia un caso: si suppone A, una condizione chiusa
 *                    sui simboli dichiarati;
 *   instance Q t...  Q è una condizione già comparsa nel caso, che comincia
 *                    con dei "per ogni" (o con degli "esiste"), e t... sono
 *                    termini chiusi, uno per quantificatore, ognuno nel suo
 *                    insieme. Se ne trae "Q implica C(t...)", dove C(t...)
 *                    è ciò che segue i quantificatori, con i termini al
 *                    posto delle variabili; per gli "esiste", "C(t...)
 *                    implica Q";
 *   witness Q c      Q comincia con un "esiste x in S", e c è un nome che
 *                    nel caso non c'è ancora: diventa un elemento di S, e se
 *                    ne trae "Q implica C(c)". Per un "per ogni x in S",
 *                    "C(c) implica Q": c è un elemento per cui C non vale.
 *
 * Il verificatore calcola da sé la sostituzione, quindi un'istanza scritta
 * con il termine sbagliato non è un'istanza sbagliata: è l'istanza di un
 * altro termine, o di una condizione che non è comparsa, e allora è
 * respinta. Un termine chiuso è fatto solo di simboli dichiarati e di nomi
 * già dati: nessun elemento inventato.
 *
 * Perché le condizioni tratte sono vere. Si fissi un'interpretazione M in
 * cui E è falso, e in cui gli insiemi vuoti sono quelli di un insieme Z.
 *
 *   - Un termine chiuso indica sempre un elemento: i simboli dichiarati
 *     hanno un valore in M, e i nomi lo ricevono quando nascono. Quindi da
 *     "per ogni x in S, C(x)" segue C(t) per ogni t chiuso di S.
 *   - Un nome c nato da Q = "esiste x in S, C(x)": se Q è vera in M, a c si
 *     dà un elemento che la rende vera; se è falsa, un elemento qualsiasi di
 *     S. In tutti e due i casi "Q implica C(c)" è vera, e c non compariva
 *     prima, quindi dargli un valore non cambia nulla di ciò che c'era. Ma
 *     se S è vuoto c non può ricevere nulla: per questo il controllo si
 *     ripete per ogni Z (11f), e quando S sta in Z le voci che nominano un
 *     elemento di S sono lasciate fuori.
 *
 * Il caso giusto. Gli A dei case devono coprire ogni possibilità: "E falso"
 * e "nessun A" insieme devono essere contraddittori, e anche questo si
 * controlla (11f, alla fine). Allora in M vale uno degli A, e le condizioni
 * di quel caso sono tutte vere in M.
 *
 * 11e. LA CONTRADDIZIONE: UN CONTO FINITO E COMPLETO
 *
 * Le condizioni di un caso sono chiuse: si costruiscono con and, or, not,
 * implies e iff a partire da condizioni elementari, che sono di due tipi:
 * le uguaglianze tra termini chiusi (anche "x sta in X", che è X(x) =
 * vero, con un termine "vero" in più) e le condizioni chiuse che cominciano
 * con un quantificatore, trattate come lettere: due sono la stessa solo se
 * sono scritte allo stesso modo, a meno del nome delle variabili legate.
 * Ogni scelta di vero o falso per le condizioni elementari si prova:
 *
 *   - se rende falsa una delle condizioni del caso, è scartata;
 *   - altrimenti si guardano le uguaglianze vere: con la CHIUSURA PER
 *     CONGRUENZA (se a = b allora f(a) = f(b), anche per X(a) = X(b)) se ne
 *     ricavano le classi dei termini uguali, e la scelta è scartata se
 *     un'uguaglianza falsa ha i due termini nella stessa classe.
 *
 * Se ogni scelta è scartata, il caso è impossibile. Perché è un conto
 * completo: in M ogni condizione elementare è vera o falsa, e la scelta che
 * M fa rende vere tutte le condizioni del caso e non è scartata, perché in
 * M uguali al posto di uguali danno uguali. Quindi se M ci fosse, una
 * scelta resterebbe. Le condizioni elementari sono in numero finito, e così
 * le scelte.
 *
 * Le scelte sono 2^k, ma non si elencano una per una: si assegnano le
 * condizioni elementari una alla volta, e una scelta parziale è scartata
 * appena una condizione del caso risulta falsa qualunque cosa valgano le
 * altre, o appena la chiusura mette insieme i due termini di
 * un'uguaglianza falsa. Un'uguaglianza tra termini che la chiusura ha già
 * messo nella stessa classe vale vero senza sceglierla: in M lo è di
 * sicuro. Se le condizioni del caso sono tutte vere prima di aver scelto
 * tutto, le scelte mancanti si completano (vero alle uguaglianze dentro una
 * classe, falso alle altre) senza scartare: c'è una scelta che resta. La
 * prossima condizione elementare da scegliere si prende dalla condizione
 * del caso con meno incognite: è la potatura che fa sì che i passi forzati
 * non moltiplichino i casi. Oltre CK_MAX_SEARCH scelte parziali il
 * certificato non è controllabile.
 *
 * 11f. GLI INSIEMI VUOTI
 *
 * Per ogni Z, insieme degli insiemi vuoti, il conto di 11e si rifà così:
 *
 *   - una condizione elementare "per ogni x in S" con S in Z vale vero, una
 *     "esiste x in S" vale falso: in un insieme vuoto è così;
 *   - le voci instance e witness che nominano un elemento di un insieme di
 *     Z (un nome di Z, o un termine con un nome di Z dentro, anche tra i
 *     termini di un'istanza che poi non compaiono) sono lasciate fuori: in
 *     M quell'elemento non c'è.
 *
 * Le voci che restano sono vere in M come detto in 11d, perché ogni loro
 * termine chiuso indica un elemento di M: è fatto di simboli dichiarati,
 * che in M hanno un valore, e di nomi di insiemi fuori da Z, che lo
 * ricevono. Un termine chiuso di un insieme di Z senza nomi di Z indicherebbe
 * un elemento di un insieme vuoto: quando ce n'è uno, nessuna M ha vuoti
 * proprio gli insiemi di Z, e il conto per quel Z non serve, ma non fa
 * danno. Così "valido anche per gli insiemi vuoti" non è un argomento: è un
 * conto.
 *
 * 11g. LE PARTI
 *
 * L'enunciato può quantificare sulle parti di un insieme: (forallpart X S
 * c), "per ogni sottoinsieme X di S vale c", e (existspart X S c). In M una
 * parte di S è un sottoinsieme qualsiasi di S, vuoto e S compresi. Le voci
 * del 11d valgono anche qui, con una parte al posto di un elemento, e ce
 * n'è una in più:
 *
 *   instance Q D...  Q comincia con dei forallpart (o degli existspart), e
 *                    D... sono nomi di parti, uno per quantificatore, ognuno
 *                    una parte dell'insieme giusto: un simbolo dichiarato
 *                    "symbol D S bool", o un nome dato in questo caso. Se ne
 *                    trae "Q implica C(D...)", con (D t) al posto di (X t)
 *                    (per gli existspart, "C(D...) implica Q");
 *   witness Q C      Q comincia con un existspart (o, negato, con un
 *                    forallpart): C è un nome nuovo, una parte di S;
 *   part D x S c     D è un nome nuovo, la parte degli x di S per cui vale c,
 *                    una condizione in cui l'unica variabile libera è x: se
 *                    ne trae "per ogni x di S, (D x) se e solo se c".
 *
 * Perché le condizioni tratte sono vere in M, come in 11d. Un'istanza: in M
 * ogni nome di parte indica un sottoinsieme di S, e ciò che vale per ogni
 * sottoinsieme vale per quello. Un witness: se Q è vera c'è una parte che la
 * rende vera, e la si dà a C; se è falsa, a C se ne dà una qualsiasi. Una
 * voce part: è l'assioma di separazione, che dà, per ogni insieme S e ogni
 * condizione c, il sottoinsieme degli x di S per cui c vale; D non compariva
 * prima, quindi dargli quel valore non cambia nulla di ciò che c'era.
 *
 * Gli insiemi vuoti (11f). Una parte c'è sempre, anche di un insieme vuoto:
 * è il vuoto. Per questo un nome di parte non porta il bit del suo insieme,
 * e le voci che lo nominano restano dentro qualunque sia Z: valgono per
 * qualunque valore di quel nome, anche quando la voce che glielo dava è
 * stata lasciata fuori. Una voce part con un nome di un insieme di Z nella
 * sua condizione, come \{a\}, è lasciata fuori come ogni altra: in M a non
 * c'è. Un forallpart su un insieme vuoto non vale vero da sé, come un
 * forall: il vuoto è una parte, e la condizione va controllata su di lui. */

/* Un termine chiuso, come lo vede la chiusura per congruenza: un simbolo
 * applicato ad altri termini chiusi. Il posto 0 è "vero", il valore di una
 * parte o di una relazione che vale. */
typedef struct {
    int symbol;  /* posto in ck_symbols[]; -1 per "vero" */
    int arg[2];  /* gli argomenti, posti in ck_grounds[]; -1 dove mancano */
} CkGround;

/* Una condizione elementare di un caso (11e): un'uguaglianza tra due
 * termini chiusi, oppure una condizione chiusa che comincia con un
 * quantificatore. value è il valore scelto dalla ricerca. */
typedef struct {
    const CkNode *quantified;  /* la condizione quantificata, o NULL per un'uguaglianza */
    int left, right;           /* uguaglianza: i due termini, posti in ck_grounds[], left <= right */
    signed char value;         /* 1, 0, oppure -1 se non è ancora scelto */
} CkAtom;

/* I termini chiusi e le condizioni elementari del caso in corso; le sue
 * condizioni, come scheletri (CK_ATOM al posto delle condizioni
 * elementari), ognuna con gli insiemi dei nomi che vi compaiono (bit i:
 * l'insieme di posto i, 11f); il rappresentante della classe di ogni
 * termine (11e). */
static _Thread_local CkGround ck_grounds[CK_MAX_GROUND];
static _Thread_local int ck_ground_count;
static _Thread_local CkAtom ck_atoms[CK_MAX_ATOMS];
static _Thread_local int ck_atom_count;
static _Thread_local const CkNode *ck_formulas[CK_MAX_FORMULAS];
static _Thread_local unsigned ck_masks[CK_MAX_FORMULAS], ck_pair_masks[CK_MAX_FORMULAS];
static _Thread_local int ck_formula_count;
static _Thread_local int ck_rep[CK_MAX_GROUND];
static _Thread_local long long ck_nodes;

/* 11j. Le coppie di lati delle voci witness equipotent del caso in corso,
 * come bit di insiemi (ck_side_mask()): i nomi di una voce esistono quando i
 * suoi due lati sono vuoti insieme o non vuoti insieme (11f). ck_pair_masks[]
 * dice, per ogni condizione del caso, le coppie dei nomi che nomina. */
static _Thread_local unsigned ck_pair_side[CK_MAX_PAIRS][2];
static _Thread_local int ck_pair_count;

/* 11j. Ritorna, come bit, le coppie di ck_pair_side[] dei nomi che compaiono
 * nell'albero t. */
static unsigned ck_pairs_of(const CkNode *t) {
    if (!t) return 0;
    unsigned here = t->kind == CK_APP ? ck_symbols[t->value].pairs : 0;
    return here | ck_pairs_of(t->a) | ck_pairs_of(t->b);
}

/* 11j. Ritorna 1 se, con vuoti gli insiemi dei bit di empty, una delle
 * coppie dei bit di pairs ha un lato vuoto e l'altro no. */
static int ck_pairs_split(unsigned pairs, unsigned empty) {
    for (int k = 0; k < ck_pair_count; k++)
        if ((pairs >> k & 1) && !(empty & ck_pair_side[k][0]) != !(empty & ck_pair_side[k][1])) return 1;
    return 0;
}

/* Ritorna 1 se la condizione c comincia con un quantificatore, su elementi
 * o su parti (11g). */
static int ck_quantifier(const CkNode *c) {
    return c->kind == CK_FORALL || c->kind == CK_EXISTS || c->kind == CK_FORALLPART || c->kind == CK_EXISTSPART;
}

/* Ritorna il posto del termine chiuso t in ck_grounds[], aggiungendolo se
 * manca: due termini scritti allo stesso modo hanno lo stesso posto. */
static int ck_ground_of(const CkNode *t) {
    int a = t->a ? ck_ground_of(t->a) : -1, b = t->b ? ck_ground_of(t->b) : -1;
    for (int i = 0; i < ck_ground_count; i++)
        if (ck_grounds[i].symbol == t->value && ck_grounds[i].arg[0] == a && ck_grounds[i].arg[1] == b) return i;
    if (ck_ground_count == CK_MAX_GROUND) { ck_unsupported("troppi termini per il verificatore"); return 0; }
    ck_grounds[ck_ground_count] = (CkGround){(int)t->value, {a, b}};
    return ck_ground_count++;
}

/* Ritorna lo scheletro della condizione chiusa c: lo stesso albero, con un
 * nodo CK_ATOM al posto di ogni condizione elementare, che viene messa in
 * ck_atoms[] se non c'è già. */
static const CkNode *ck_skeleton(const CkNode *c) {
    CkNode *s = ck_node(c->kind);
    if (ck_status != CK_ACCEPTED || c->kind == CK_TRUE) return s;
    if (c->kind != CK_EQ && c->kind != CK_EQUIPOTENT && !ck_quantifier(c)) {
        s->a = ck_skeleton(c->a);
        if (c->b) s->b = ck_skeleton(c->b);
        return s;
    }
    CkAtom atom = {c->kind == CK_EQ ? NULL : c, 0, 0, -1};
    if (c->kind == CK_EQ) {
        atom.left = ck_ground_of(c->a);
        atom.right = c->b ? ck_ground_of(c->b) : 0;
        if (atom.left > atom.right) { int swap = atom.left; atom.left = atom.right; atom.right = swap; }
    }
    s->kind = CK_ATOM;
    for (s->value = 0; s->value < ck_atom_count; s->value++) {
        const CkAtom *old = &ck_atoms[s->value];
        if (atom.quantified ? old->quantified && ck_same(old->quantified, c) : !old->quantified && old->left == atom.left && old->right == atom.right) return s;
    }
    if (ck_atom_count == CK_MAX_ATOMS) { ck_unsupported("troppe condizioni elementari per il verificatore"); return s; }
    ck_atoms[ck_atom_count++] = atom;
    return s;
}

/* Aggiunge la condizione chiusa c a quelle del caso; mask dice gli insiemi
 * dei nomi che nomina (11f). */
static void ck_suppose(const CkNode *c, unsigned mask) {
    if (ck_formula_count == CK_MAX_FORMULAS) { ck_unsupported("troppe condizioni in un caso"); return; }
    ck_masks[ck_formula_count] = mask;
    ck_pair_masks[ck_formula_count] = ck_pairs_of(c);
    ck_formulas[ck_formula_count++] = ck_skeleton(c);
}

/* Ritorna, come bit, gli insiemi che i nomi che compaiono nell'albero t
 * chiedono non vuoti (CkSymbol.need): per un elemento dato da witness il suo
 * insieme. Un nome di parte non porta bit: una parte c'è sempre, anche di un
 * insieme vuoto (11g). */
static unsigned ck_names(const CkNode *t) {
    if (!t) return 0;
    unsigned here = t->kind == CK_APP ? ck_symbols[t->value].need : 0;
    return here | ck_names(t->a) | ck_names(t->b);
}

/* Ritorna la condizione (o il termine) c con il termine chiuso t al posto
 * della variabile legata dal quantificatore che sta depth quantificatori
 * sopra c, in un albero nuovo. Le altre variabili restano come sono: sono
 * legate da quantificatori dentro c, perché la condizione da cui si parte è
 * chiusa, e t non ne contiene. */
static const CkNode *ck_subst(const CkNode *c, long long depth, const CkNode *t) {
    if (!c) return NULL;
    if (c->kind == CK_VAR) return c->value == depth ? t : c;
    CkNode *copy = ck_node(c->kind);
    *copy = *c;
    copy->a = ck_subst(c->a, depth + ck_quantifier(c), t);
    copy->b = ck_subst(c->b, depth, t);
    return copy;
}

/* 11g. Ritorna la condizione c con la parte di nome symbol al posto della
 * parte legata dal quantificatore che sta depth quantificatori sopra c: ogni
 * (X t) diventa (symbol t), in un albero nuovo. Come in ck_subst(), le altre
 * variabili restano come sono. */
static const CkNode *ck_subst_part(const CkNode *c, long long depth, int symbol) {
    if (!c) return NULL;
    CkNode *copy = ck_node(c->kind);
    *copy = *c;
    if (c->kind == CK_PARTVAR && c->value == depth) {
        copy->kind = CK_APP;
        copy->value = symbol;
    }
    copy->a = ck_subst_part(c->a, depth + ck_quantifier(c), symbol);
    copy->b = ck_subst_part(c->b, depth, symbol);
    return copy;
}

/* Legge la condizione Q di una voce instance o witness. Deve cominciare con
 * un quantificatore ed essere già comparsa nel caso, come condizione
 * elementare. */
static const CkNode *ck_read_available(void) {
    const CkNode *q = ck_read_condition();
    if (ck_status != CK_ACCEPTED) return q;
    if (!ck_quantifier(q) && q->kind != CK_EQUIPOTENT) { ck_reject("instance e witness vogliono una condizione che comincia con un quantificatore, o un'equipotenza"); return q; }
    for (int i = 0; i < ck_atom_count; i++)
        if (ck_atoms[i].quantified && ck_same(ck_atoms[i].quantified, q)) return q;
    ck_reject("instance o witness di una condizione che nel caso non è comparsa");
    return q;
}

/* Ritorna la condizione "premise implica conclusion". */
static const CkNode *ck_implies(const CkNode *premise, const CkNode *conclusion) {
    CkNode *clause = ck_node(CK_IMPLIES);
    clause->a = premise;
    clause->b = conclusion;
    return clause;
}

/* 11g. Legge il nome di una parte dell'insieme sort: un simbolo, dichiarato
 * o dato nel caso, con un solo argomento in sort e valore vero o falso.
 * Ritorna il suo posto, o -1 (e il certificato è respinto). */
static int ck_read_part(int sort) {
    const char *name;
    int s = ck_name(&name) ? ck_symbol_of(name) : -1;
    if (s < 0 || ck_symbols[s].arity != 1 || ck_symbols[s].arg[0] != sort || ck_symbols[s].result != CK_BOOL) {
        ck_reject("un'istanza su parti vuole il nome di una parte dell'insieme giusto");
        return -1;
    }
    return s;
}

/* 11j. Gli insiemi della funzione j di una coppia \varphi, \psi per i lati
 * value: prima le componenti di \varphi, una per componente di B, ognuna da
 * A; poi quelle di \psi, una per componente di A, ognuna da B. Mette gli
 * insiemi degli argomenti in arg[] e ritorna quanti sono; quello del valore
 * in *result. */
static int ck_identity_sorts(long long value, int j, int *arg, int *result) {
    int forward = j < ck_side_count(value, 1), from = forward ? 0 : 1;
    *result = forward ? ck_side_sort(value, 1, j) : ck_side_sort(value, 0, j - ck_side_count(value, 1));
    for (int a = 0; a < ck_side_count(value, from); a++) arg[a] = ck_side_sort(value, from, a);
    return ck_side_count(value, from);
}

/* 11j. Ritorna la condizione D per i lati value e le funzioni map[], nella
 * forma della testa del capitolo: per ogni lato i "per ogni" sulle sue
 * componenti, il primo il più esterno, poi un'uguaglianza per componente
 * (una congiunzione se sono due). Sotto due "per ogni" la prima variabile è a
 * distanza 1, la seconda a distanza 0. */
static const CkNode *ck_identities(long long value, const int *map) {
    const CkNode *half[2];
    int nb = ck_side_count(value, 1);
    for (int k = 0; k < 2; k++) {
        int m = ck_side_count(value, k), n = ck_side_count(value, 1 - k);
        const int *first = k ? map + nb : map, *second = k ? map : map + nb;
        const CkNode *x[2], *inner[2], *body = NULL;
        for (int i = 0; i < m; i++) x[i] = ck_make(CK_VAR, m - 1 - i, NULL, NULL);
        for (int j = 0; j < n; j++) inner[j] = ck_make(CK_APP, first[j], x[0], m > 1 ? x[1] : NULL);
        for (int i = 0; i < m; i++) {
            const CkNode *equal = ck_make(CK_EQ, 0, ck_make(CK_APP, second[i], inner[0], n > 1 ? inner[1] : NULL), x[i]);
            body = body ? ck_make(CK_AND, 0, body, equal) : equal;
        }
        for (int i = m - 1; i >= 0; i--) body = ck_make(CK_FORALL, ck_side_sort(value, k, i), body, NULL);
        half[k] = body;
    }
    return ck_make(CK_AND, 0, half[0], half[1]);
}

/* 11j. La voce instance (equipotent A B) g1 ... h1 ...: i nomi di funzioni
 * che ci sono già, con gli insiemi giusti (ck_identity_sorts()). Se ne trae
 * "D implica (equipotent A B)". */
static void ck_instance_equipotent(const CkNode *q) {
    int map[4], count = ck_side_count(q->value, 0) + ck_side_count(q->value, 1);
    for (int j = 0; j < count; j++) {
        const char *name;
        int arg[2], result, arity = ck_identity_sorts(q->value, j, arg, &result);
        int s = ck_name(&name) ? ck_symbol_of(name) : -1;
        if (s < 0 || ck_symbols[s].arity != arity || ck_symbols[s].result != result || (arity > 0 && ck_symbols[s].arg[0] != arg[0]) ||
            (arity > 1 && ck_symbols[s].arg[1] != arg[1])) {
            ck_reject("un'istanza di un'equipotenza vuole i nomi di funzioni tra gli insiemi giusti");
            return;
        }
        map[j] = s;
    }
    ck_skip();
    if (*ck_cursor && *ck_cursor != '\n') { ck_reject("un'istanza di un'equipotenza ha un nome di troppo"); return; }
    const CkNode *d = ck_identities(q->value, map);
    ck_suppose(ck_implies(d, q), ck_names(d));
}

/* La voce instance Q t1 ... tk (11d); per i quantificatori su parti, i
 * nomi delle parti (11g); per un'equipotenza, i nomi delle funzioni (11j). */
static void ck_instance(void) {
    const CkNode *q = ck_read_available(), *body = q;
    if (ck_status != CK_ACCEPTED) return;
    if (q->kind == CK_EQUIPOTENT) { ck_instance_equipotent(q); return; }
    unsigned mask = ck_names(q);
    int count = 0, parts = q->kind == CK_FORALLPART || q->kind == CK_EXISTSPART;
    for (ck_skip(); ck_status == CK_ACCEPTED && *ck_cursor && *ck_cursor != '\n'; ck_skip(), count++) {
        if (body->kind != q->kind) { ck_reject("un'istanza ha un termine di troppo, o in un altro insieme"); return; }
        if (parts) {
            int part = ck_read_part((int)body->value);
            if (part < 0) return;
            body = ck_subst_part(body->a, 0, part);
            continue;
        }
        int sort;
        const CkNode *t = ck_read_term(&sort);
        if (sort != body->value) { ck_reject("un'istanza ha un termine di troppo, o in un altro insieme"); return; }
        mask |= ck_names(t);
        body = ck_subst(body->a, 0, t);
    }
    if (ck_status != CK_ACCEPTED) return;
    if (count == 0) { ck_reject("un'istanza senza termini"); return; }
    ck_suppose(q->kind == CK_FORALL || q->kind == CK_FORALLPART ? ck_implies(q, body) : ck_implies(body, q), mask);
}

/* La voce witness Q c (11d). Per un quantificatore su parti c è una parte
 * nuova del suo insieme (11g), che non porta il bit di quell'insieme: una
 * parte c'è anche quando l'insieme è vuoto. */
static void ck_witness(void) {
    const CkNode *q = ck_read_available();
    if (ck_status != CK_ACCEPTED) return;
    if (!ck_symbols_reserve((size_t)ck_symbol_count + 1)) return;
    CkSymbol *c = &ck_symbols[ck_symbol_count];
    memset(c, 0, sizeof *c);
    if (!ck_name(&c->name) || ck_symbol_of(c->name) >= 0) { ck_reject("witness: serve un nome che nel caso non c'è ancora"); return; }
    c->witness = 1;
    if (q->kind == CK_EQUIPOTENT) {
        /* 11j. Le funzioni di una biiezione e della sua inversa, nomi nuovi
         * che esistono quando i due lati sono vuoti insieme o non vuoti
         * insieme: la coppia nuova di ck_pair_side[]. */
        int map[4], count = ck_side_count(q->value, 0) + ck_side_count(q->value, 1);
        if (ck_pair_count == CK_MAX_PAIRS) { ck_unsupported("troppe biiezioni in un caso"); return; }
        ck_pair_side[ck_pair_count][0] = ck_side_mask(q->value, 0);
        ck_pair_side[ck_pair_count][1] = ck_side_mask(q->value, 1);
        for (int j = 0; j < count; j++) {
            /* Il primo nome è già letto; gli altri si leggono qui. */
            if (!ck_symbols_reserve((size_t)ck_symbol_count + 1)) return;
            CkSymbol *f = &ck_symbols[ck_symbol_count];
            if (j) memset(f, 0, sizeof *f);
            if (j && (!ck_name(&f->name) || ck_symbol_of(f->name) >= 0)) { ck_reject("witness: serve un nome che nel caso non c'è ancora"); return; }
            f->witness = 1;
            f->pairs = 1u << ck_pair_count;
            f->arity = ck_identity_sorts(q->value, j, f->arg, &f->result);
            map[j] = ck_symbol_count++;
        }
        ck_skip();
        if (*ck_cursor && *ck_cursor != '\n') { ck_reject("witness di un'equipotenza con un nome di troppo"); return; }
        ck_pair_count++;
        ck_suppose(ck_implies(q, ck_identities(q->value, map)), 0);
        return;
    }
    if (q->kind == CK_FORALLPART || q->kind == CK_EXISTSPART) {
        c->arity = 1;
        c->arg[0] = (int)q->value;
        c->result = CK_BOOL;
        const CkNode *body = ck_subst_part(q->a, 0, ck_symbol_count++);
        ck_suppose(q->kind == CK_EXISTSPART ? ck_implies(q, body) : ck_implies(body, q), ck_names(q));
        return;
    }
    c->result = (int)q->value;
    c->need = 1u << q->value;
    CkNode *t = ck_node(CK_APP);
    t->value = ck_symbol_count++;
    const CkNode *body = ck_subst(q->a, 0, t);
    ck_suppose(q->kind == CK_EXISTS ? ck_implies(q, body) : ck_implies(body, q), ck_names(q) | 1u << q->value);
}

/* 11g. La voce part D x S c: D è la parte degli x di S per cui vale c, e se
 * ne trae "per ogni x di S, (D x) se e solo se c", scritta come la scrive il
 * lettore, così che le istanze del motore la ritrovino (ck_same()). D è un
 * nome nuovo, registrato solo dopo aver letto c: c non lo può nominare. Le
 * variabili libere di c possono essere solo x, perché il lettore non conosce
 * altre variabili legate. */
static void ck_part(void) {
    const char *set;
    if (!ck_symbols_reserve((size_t)ck_symbol_count + 1)) return;
    CkSymbol *d = &ck_symbols[ck_symbol_count];
    memset(d, 0, sizeof *d);
    if (!ck_name(&d->name) || ck_symbol_of(d->name) >= 0) { ck_reject("part: serve un nome che nel caso non c'è ancora"); return; }
    if (!ck_reserve((void **)&ck_bound, &ck_bound_capacity, 1, sizeof *ck_bound)) return;
    int sort = !ck_name(&ck_bound[0].name) || !ck_name(&set) ? -1 : ck_sort_of(set);
    if (sort < 0) { ck_reject("certificato scritto male: dopo part servono il nome, una variabile e un insieme dichiarato"); return; }
    ck_bound[0].sort = sort;
    ck_bound[0].part = 0;
    ck_bound_count = 1;
    const CkNode *rule = ck_read_condition();
    ck_bound_count = 0;
    if (ck_status != CK_ACCEPTED) return;
    d->arity = 1;
    d->arg[0] = sort;
    d->result = CK_BOOL;
    d->witness = 1;

    /* (forall x S (iff (D x) c)), nodo per nodo come lo costruisce il
     * lettore: x è la variabile a distanza 0. */
    CkNode *x = ck_node(CK_VAR), *member = ck_node(CK_APP), *holds = ck_node(CK_EQ), *iff = ck_node(CK_IFF), *every = ck_node(CK_FORALL);
    member->value = ck_symbol_count++;
    member->a = x;
    holds->a = member;
    iff->a = holds;
    iff->b = rule;
    every->value = sort;
    every->a = iff;
    ck_suppose(every, ck_names(rule));
}

/* 11j. Ritorna 1 se nell'albero t compare il simbolo symbol. */
static int ck_uses_symbol(const CkNode *t, int symbol) {
    return t && ((t->kind == CK_APP && t->value == symbol) || ck_uses_symbol(t->a, symbol) || ck_uses_symbol(t->b, symbol));
}

/* 11j. Ritorna una copia del termine t con ogni variabile legata a distanza
 * by in più: è t scritto sotto by quantificatori nuovi. */
static const CkNode *ck_lift(const CkNode *t, int by) {
    if (!t) return NULL;
    if (t->kind == CK_VAR) return ck_make(CK_VAR, t->value + by, NULL, NULL);
    return ck_make(t->kind, t->value, ck_lift(t->a, by), ck_lift(t->b, by));
}

/* 11j. Ritorna 1 se c ha la forma S(v) di una definizione (testa del
 * capitolo) per l'oggetto v dell'insieme sort, senza nominare symbol in ciò
 * che gli dà il valore: (= v t), oppure, per un insieme di parti, (forall y
 * C (iff (in y v) c)), oppure, per un insieme di funzioni, (forall y E
 * S((ap v y))). v è scritto con le distanze delle variabili nel punto di c. */
static int ck_spec(const CkNode *c, const CkNode *v, int sort, int symbol) {
    if (c->kind == CK_EQ && c->b) return ck_same(c->a, v) && !ck_uses_symbol(c->b, symbol);
    const CkSort *r = &ck_sorts[sort];
    if (c->kind != CK_FORALL || (r->kind != 1 && r->kind != 2) || c->value != r->base) return 0;
    const CkNode *y = ck_make(CK_VAR, 0, NULL, NULL), *inner = ck_lift(v, 1);
    if (r->kind == 2) return ck_spec(c->a, ck_make(CK_APP, r->symbol, inner, y), r->target, symbol);
    const CkNode *iff = c->a;
    return iff->kind == CK_IFF && iff->a->kind == CK_EQ && !iff->a->b && ck_same(iff->a->a, ck_make(CK_APP, r->symbol, y, inner)) &&
           !ck_uses_symbol(iff->b, symbol);
}

/* 11j. La voce define G A1 [A2] R C: G è un nome nuovo, una funzione da A1
 * [per A2] a R, e C la sua definizione, (forall x1 A1 [(forall x2 A2] S((G x1
 * [x2])))) con S una delle forme di ck_spec(). Se ne trae C. G è registrato
 * prima di leggere C, che lo deve nominare; ck_spec() controlla che lo
 * nomini solo dove va. Il nome esiste quando esistono quelli della sua
 * definizione: ne prende need e pairs. */
static void ck_define(void) {
    const char *names[3];
    int sorts[3], count = 0;
    if (!ck_symbols_reserve((size_t)ck_symbol_count + 1)) return;
    CkSymbol *g = &ck_symbols[ck_symbol_count];
    memset(g, 0, sizeof *g);
    if (!ck_name(&g->name) || ck_symbol_of(g->name) >= 0) { ck_reject("define: serve un nome che nel caso non c'è ancora"); return; }
    for (ck_skip(); *ck_cursor != '(' && count < 3; ck_skip(), count++)
        if (!ck_name(&names[count]) || (sorts[count] = ck_sort_of(names[count])) < 0) { ck_reject("define: dopo il nome servono gli insiemi dichiarati degli argomenti e del valore"); return; }
    if (count < 2 || *ck_cursor != '(') { ck_reject("define: una funzione di uno o due argomenti, poi la sua definizione"); return; }
    g->arity = count - 1;
    g->result = sorts[count - 1];
    for (int a = 0; a < g->arity; a++) g->arg[a] = sorts[a];
    g->witness = 1;
    int symbol = ck_symbol_count++;
    const CkNode *rule = ck_read_condition(), *c = rule, *arg[2] = {NULL, NULL};
    if (ck_status != CK_ACCEPTED) return;
    for (int a = 0; a < g->arity; a++, c = c->a)
        if (c->kind != CK_FORALL || c->value != g->arg[a]) { ck_reject("define: la definizione comincia con un forall per ogni argomento"); return; }
    for (int a = 0; a < g->arity; a++) arg[a] = ck_make(CK_VAR, g->arity - 1 - a, NULL, NULL);
    if (!ck_spec(c, ck_make(CK_APP, symbol, arg[0], arg[1]), g->result, symbol)) { ck_reject("define: la definizione non ha una delle forme ammesse"); return; }
    g->need = ck_names(rule);
    g->pairs = ck_pairs_of(rule);
    ck_suppose(rule, g->need);
}

/* Ritorna il rappresentante della classe del termine t, accorciando la
 * strada per le volte dopo. */
static int ck_find(int t) {
    while (ck_rep[t] != t) t = ck_rep[t] = ck_rep[ck_rep[t]];
    return t;
}

/* 11e. La chiusura per congruenza delle uguaglianze scelte vere: al ritorno
 * due termini hanno lo stesso rappresentante se e solo se la loro
 * uguaglianza segue da quelle, con uguali al posto di uguali.
 *
 * Si uniscono le classi delle uguaglianze vere; poi, a ogni giro, ogni
 * termine entra in una tabella con la sua "firma", il simbolo e le classi
 * degli argomenti: due termini con la stessa firma sono uguali, e se stanno
 * in classi diverse le si unisce. Un'unione cambia le firme, e allora il
 * giro ricomincia; finisce quando un giro intero non unisce nulla. */
static void ck_closure(void) {
    static _Thread_local int table[2 * CK_MAX_GROUND];
    unsigned size = 1;
    while (size < 2u * (unsigned)ck_ground_count) size *= 2;
    for (int t = 0; t < ck_ground_count; t++) ck_rep[t] = t;
    for (int i = 0; i < ck_atom_count; i++)
        if (!ck_atoms[i].quantified && ck_atoms[i].value == 1) ck_rep[ck_find(ck_atoms[i].left)] = ck_find(ck_atoms[i].right);
    for (int changed = 1; changed;) {
        changed = 0;
        for (unsigned h = 0; h < size; h++) table[h] = -1;
        for (int t = 1; t < ck_ground_count; t++) {
            const CkGround *g = &ck_grounds[t];
            if (g->arg[0] < 0) continue;
            int a = ck_find(g->arg[0]), b = g->arg[1] < 0 ? -1 : ck_find(g->arg[1]);
            unsigned h = ((unsigned)g->symbol * 31u + (unsigned)a * 2053u + (unsigned)(b + 1)) & (size - 1);
            for (; table[h] >= 0; h = (h + 1) & (size - 1)) {
                const CkGround *o = &ck_grounds[table[h]];
                if (o->symbol == g->symbol && ck_find(o->arg[0]) == a && (o->arg[1] < 0 ? -1 : ck_find(o->arg[1])) == b) break;
            }
            if (table[h] < 0) table[h] = t;
            else if (ck_find(table[h]) != ck_find(t)) { ck_rep[ck_find(t)] = ck_find(table[h]); changed = 1; }
        }
    }
}

/* Ritorna il valore della condizione elementare atom per la scelta in
 * corso: quello scelto; se non è scelto, vero per un'uguaglianza tra due
 * termini della stessa classe e per un "per ogni" su un insieme vuoto,
 * falso per un "esiste" su un insieme vuoto, altrimenti -1. Gli insiemi con
 * il bit in empty sono vuoti (11f), e lì una condizione quantificata non si
 * sceglie. */
static int ck_atom_value(const CkAtom *atom, unsigned empty) {
    if (atom->value >= 0) return atom->value;
    if (!atom->quantified) return ck_find(atom->left) == ck_find(atom->right) ? 1 : -1;

    /* Su parti no (11g): anche un insieme vuoto ha una parte, il vuoto. */
    const CkNode *q = atom->quantified;
    if (q->kind == CK_EQUIPOTENT) {
        /* 11j. Un lato vuoto e l'altro no: nessuna funzione dall'uno
         * all'altro. Tutti e due vuoti: le funzioni vuote. */
        int a = !!(empty & ck_side_mask(q->value, 0)), b = !!(empty & ck_side_mask(q->value, 1));
        return a != b ? 0 : a ? 1 : -1;
    }
    return (q->kind == CK_FORALL || q->kind == CK_EXISTS) && empty >> q->value & 1 ? q->kind == CK_FORALL : -1;
}

/* Ritorna il valore dello scheletro s per la scelta in corso: 1, 0, oppure
 * -1 se dipende da condizioni elementari non ancora scelte. Conta queste
 * ultime in *unknown, e mette in *pick la prima incontrata. */
static int ck_truth(const CkNode *s, unsigned empty, int *unknown, int *pick) {
    if (s->kind == CK_TRUE) return 1;
    if (s->kind == CK_ATOM) {
        int x = ck_atom_value(&ck_atoms[s->value], empty);
        if (x < 0 && (*unknown)++ == 0) *pick = (int)s->value;
        return x;
    }
    int x = ck_truth(s->a, empty, unknown, pick);
    if (s->kind == CK_NOT) return x < 0 ? -1 : !x;

    /* Il primo operando può bastare: falso in una congiunzione, vero in una
     * disgiunzione, falso come premessa. */
    if ((s->kind == CK_AND && x == 0) || (s->kind == CK_OR && x == 1) || (s->kind == CK_IMPLIES && x == 0)) return s->kind != CK_AND;
    int y = ck_truth(s->b, empty, unknown, pick);
    switch (s->kind) {
    case CK_AND:     return y == 0 ? 0 : x == 1 && y == 1 ? 1 : -1;
    case CK_OR:      return y == 1 ? 1 : x == 0 && y == 0 ? 0 : -1;
    case CK_IMPLIES: return y == 1 ? 1 : x == 1 && y == 0 ? 0 : -1;
    default:         return x < 0 || y < 0 ? -1 : x == y;
    }
}

/* 11e. Ritorna 1 se la scelta in corso si può completare in una che rende
 * vere tutte le condizioni del caso senza essere scartata; 0 se no. Le
 * condizioni con un nome di un insieme vuoto (bit in empty) sono lasciate
 * fuori (11f). Se la ricerca supera CK_MAX_SEARCH ritorna 0, e il
 * certificato non è controllabile. */
static int ck_consistent(unsigned empty) {
    int pick = -1, fewest = 0;
    if (++ck_nodes > CK_MAX_SEARCH) { ck_unsupported("troppe scelte da provare per il verificatore"); return 0; }
    ck_closure();
    for (int i = 0; i < ck_atom_count; i++)
        if (!ck_atoms[i].quantified && ck_atoms[i].value == 0 && ck_find(ck_atoms[i].left) == ck_find(ck_atoms[i].right)) return 0;

    /* Una condizione falsa scarta la scelta; tra quelle che non si sanno, la
     * prossima condizione elementare viene da quella con meno incognite. */
    for (int f = 0; f < ck_formula_count; f++) {
        int unknown = 0, first = -1;
        if ((ck_masks[f] & empty) || ck_pairs_split(ck_pair_masks[f], empty)) continue;
        int truth = ck_truth(ck_formulas[f], empty, &unknown, &first);
        if (truth == 0) return 0;
        if (truth < 0 && (pick < 0 || unknown < fewest)) { pick = first; fewest = unknown; }
    }
    if (pick < 0) return 1;
    for (int value = 1; value >= 0 && ck_status == CK_ACCEPTED; value--) {
        ck_atoms[pick].value = (signed char)value;
        if (ck_consistent(empty)) { ck_atoms[pick].value = -1; return 1; }
    }
    ck_atoms[pick].value = -1;
    return 0;
}

/* 11h. Legge il resto di una voce "sort NOME parts S IN" o "sort NOME maps S
 * T AP", dopo la parola parts o maps (kind 1 o 2), per l'insieme di posto i
 * che si sta dichiarando: gli insiemi su cui è costruito, già dichiarati, e
 * il nome del simbolo di struttura, che viene dichiarato qui. Nei modelli
 * (models = 1) calcola la grandezza e la tabella del simbolo con la
 * numerazione scritta in testa al paragrafo 11h. */
static void ck_derived_sort(int i, int kind, int models) {
    const char *name;
    CkSort *sort = &ck_sorts[i];
    sort->kind = kind;
    sort->base = ck_name(&name) ? ck_sort_of(name) : -1;
    sort->target = kind == 2 && ck_name(&name) ? ck_sort_of(name) : -1;
    /* Le sort derivate sono definizioni in ordine: ogni argomento deve
     * precederle. Per induzione, le sue cardinalita e tabelle sono cosi
     * gia interpretate. Includere la sort corrente leggerebbe una vecchia
     * size e ammetterebbe perfino P=parti(P), impossibile per Cantor. */
    if (sort->base < 0 || sort->base >= i || (kind == 2 && (sort->target < 0 || sort->target >= i))) {
        ck_reject("certificato scritto male: una sort derivata usa solo insiemi dichiarati prima di essa");return;
    }
    if (!ck_symbols_reserve((size_t)ck_symbol_count + 1)) return;
    CkSymbol *y = &ck_symbols[ck_symbol_count];
    memset(y, 0, sizeof *y);
    if (!ck_name(&y->name) || ck_symbol_of(y->name) >= 0) { ck_reject("certificato scritto male: il simbolo di struttura manca, o ha il nome di un altro"); return; }
    y->arity = 2;
    y->arg[0] = kind == 1 ? sort->base : i;
    y->arg[1] = kind == 1 ? i : sort->base;
    y->result = kind == 1 ? CK_BOOL : sort->target;
    sort->symbol = ck_symbol_count++;
    if (!models) { sort->size = -1; return; }

    /* La grandezza: 2^n per le parti, m^n per le applicazioni. */
    size_t n = ck_sorts[sort->base].size, values = kind == 1 ? 2 : ck_sorts[sort->target].size, size = 1;
    for (size_t power = n, factor = values; power; power /= 2) {
        if ((power & 1) && !ck_model_product(size, factor, &size)) return;
        if (power > 1 && !ck_model_product(factor, factor, &factor)) return;
    }
    sort->size = size;

    /* La tabella. Parti: la cella di (a, x) è il bit a di x. Applicazioni:
     * quella di (x, a) è la cifra a di x in base m. */
    size_t cells;
    if (!ck_model_product(n, size, &cells) || !(y->table = ck_model_table(cells))) return;
    for (size_t x = 0; x < sort->size; x++)
        for (size_t a = 0, rest = x; a < n; a++) {
            if (kind == 1) { y->table[a + x * n] = x >> a & 1; continue; }
            y->table[x + a * sort->size] = rest % values;
            rest /= values;
        }
}

/* 11h. Ritorna la legge di estensionalità dell'insieme di posto i, di
 * parti o di applicazioni, scritta come la scrive un certificato: con le
 * variabili legate X (o f), Y (o g), t, dalla più esterna,
 *
 *     (forall X P (forall Y P (implies (forall t S (iff (in t X) (in t Y))) (= X Y))))
 *     (forall f M (forall g M (implies (forall t S (= (ap f t) (ap g t))) (= f g))))
 *
 * Una variabile è la distanza dal suo quantificatore (capitolo 6): sotto i
 * tre quantificatori t è 0, Y è 1, X è 2. */
static const CkNode *ck_extensionality(int i) {
    const CkSort *s = &ck_sorts[i];
    const CkNode *t = ck_make(CK_VAR, 0, NULL, NULL), *y = ck_make(CK_VAR, 1, NULL, NULL), *x = ck_make(CK_VAR, 2, NULL, NULL), *same;
    if (s->kind == 1) same = ck_make(CK_IFF, 0, ck_make(CK_EQ, 0, ck_make(CK_APP, s->symbol, t, x), NULL), ck_make(CK_EQ, 0, ck_make(CK_APP, s->symbol, t, y), NULL));
    else same = ck_make(CK_EQ, 0, ck_make(CK_APP, s->symbol, x, t), ck_make(CK_APP, s->symbol, y, t));
    const CkNode *equal = ck_make(CK_EQ, 0, ck_make(CK_VAR, 1, NULL, NULL), ck_make(CK_VAR, 0, NULL, NULL));
    const CkNode *law = ck_make(CK_IMPLIES, 0, ck_make(CK_FORALL, s->base, same, NULL), equal);
    return ck_make(CK_FORALL, i, ck_make(CK_FORALL, i, law, NULL), NULL);
}

/* 11h. Ritorna 1 se nell'albero c compare la variabile legata dal
 * quantificatore che sta depth quantificatori sopra c. */
static int ck_uses_bound(const CkNode *c, long long depth) {
    if (!c) return 0;
    if (c->kind == CK_VAR) return c->value == depth;
    long long inner = depth + (c->kind == CK_FORALL || c->kind == CK_EXISTS);
    return ck_uses_bound(c->a, inner) || ck_uses_bound(c->b, depth) || ck_uses_bound(c->c, depth);
}

/* 11k. Ritorna la legge delle applicazioni con due valori dell'insieme di
 * posto i, di applicazioni da S a T, come la scrive un certificato, con le
 * variabili legate p, u, v, h, x dalla più esterna:
 *
 *     (forall p S (forall u T (forall v T (exists h M (forall x S
 *         (and (implies (= x p) (= (ap h x) u)) (implies (not (= x p)) (= (ap h x) v))))))))
 *
 * Sotto i cinque quantificatori x è 0, h è 1, v è 2, u è 3, p è 4. */
static const CkNode *ck_map_point(int i) {
    const CkSort *s = &ck_sorts[i];
    const CkNode *x = ck_make(CK_VAR, 0, NULL, NULL), *value = ck_make(CK_APP, s->symbol, ck_make(CK_VAR, 1, NULL, NULL), x);
    const CkNode *here = ck_make(CK_EQ, 0, x, ck_make(CK_VAR, 4, NULL, NULL));
    const CkNode *first = ck_make(CK_IMPLIES, 0, here, ck_make(CK_EQ, 0, value, ck_make(CK_VAR, 3, NULL, NULL)));
    const CkNode *other = ck_make(CK_IMPLIES, 0, ck_make(CK_NOT, 0, here, NULL), ck_make(CK_EQ, 0, value, ck_make(CK_VAR, 2, NULL, NULL)));
    const CkNode *law = ck_make(CK_EXISTS, i, ck_make(CK_FORALL, s->base, ck_make(CK_AND, 0, first, other), NULL), NULL);
    return ck_make(CK_FORALL, s->base, ck_make(CK_FORALL, s->target, ck_make(CK_FORALL, s->target, law, NULL), NULL), NULL);
}

/* 11h. Ritorna 1 se la condizione a è una legge delle parti: la
 * estensionalità di un insieme di parti o di applicazioni dichiarato, o una
 * comprensione,
 *
 *     (forall p1 A1 ... (exists Z P (forall t S (iff (in t Z) C))))
 *
 * con P l'insieme delle parti di S, in il suo simbolo e C una condizione
 * qualsiasi in cui Z non compare: i parametri p1, ... possono comparirvi;
 * oppure (11k) la legge delle applicazioni con due valori. Vedi in testa al
 * paragrafo perché sono vere. */
static int ck_axiom_valid(const CkNode *a) {
    for (int i = 0; i < ck_sort_count; i++)
        if (ck_sorts[i].kind && ck_same(a, ck_extensionality(i))) return 1;
    for (int i = 0; i < ck_sort_count; i++)
        if (ck_sorts[i].kind == 2 && ck_same(a, ck_map_point(i))) return 1;
    while (a->kind == CK_FORALL) a = a->a;
    if (a->kind != CK_EXISTS || ck_sorts[a->value].kind != 1) return 0;
    const CkSort *p = &ck_sorts[a->value];
    const CkNode *every = a->a, *iff = every->a;
    if (every->kind != CK_FORALL || every->value != p->base || iff->kind != CK_IFF) return 0;
    const CkNode *member = iff->a;
    if (member->kind != CK_EQ || member->b || member->a->kind != CK_APP || member->a->value != p->symbol) return 0;
    if (member->a->a->kind != CK_VAR || member->a->a->value != 0 || member->a->b->kind != CK_VAR || member->a->b->value != 1) return 0;
    return !ck_uses_bound(iff->b, 1);
}

/* 11i. Legge il resto di una voce "sort NOME numbers n1 n2 ...", dopo la
 * parola numbers, per l'insieme di posto i: i nomi dei numeri, ognuno un
 * elemento con un nome di quell'insieme, dichiarato qui. Nei modelli
 * (models = 1) l'insieme ha tanti elementi quanti i nomi, e il k-esimo nome
 * vale k: i numeri sono tutti diversi, e non ci sono altri elementi. */
static void ck_numbers_sort(int i, int models) {
    CkSort *sort = &ck_sorts[i];
    sort->kind = 3;
    sort->size = 0;
    for (ck_skip(); *ck_cursor && *ck_cursor != '\n' && ck_status == CK_ACCEPTED; ck_skip()) {
        if (!ck_symbols_reserve((size_t)ck_symbol_count + 1)) return;
        CkSymbol *y = &ck_symbols[ck_symbol_count];
        memset(y, 0, sizeof *y);
        if (!ck_name(&y->name) || ck_symbol_of(y->name) >= 0) { ck_reject("certificato scritto male: un numero senza nome, o con il nome di un altro simbolo"); return; }
        y->result = i;
        if (models) {
            y->table = ck_model_table(1);
            if (!y->table) return;
            y->table[0] = sort->size;
        }
        sort->size++;
        ck_symbol_count++;
    }
    if (!sort->size) { ck_reject("certificato scritto male: un insieme di numeri senza numeri"); return; }
    if (!models) sort->size = -1;
}

/* 11h. Ritorna 1 se in un'interpretazione degli insiemi può essere vuoto
 * proprio l'insieme dei bit di empty: un insieme di parti non è mai vuoto
 * (c'è sempre la parte vuota), e uno di applicazioni da S a T è vuoto
 * esattamente quando S non lo è e T sì. */
static int ck_empty_possible(unsigned empty) {
    for (int i = 0; i < ck_sort_count; i++) {
        const CkSort *s = &ck_sorts[i];
        int is_empty = empty >> i & 1;
        if ((s->kind == 1 || s->kind == 3) && is_empty) return 0;
        if (s->kind == 2 && is_empty != (!(empty >> s->base & 1) && (empty >> s->target & 1))) return 0;
    }
    return 1;
}

/* Svuota il caso, e i nomi dati nel precedente. */
static void ck_case_start(void) {
    ck_symbol_count = ck_declared;
    ck_pair_count = 0;
    ck_grounds[0] = (CkGround){-1, {-1, -1}};
    ck_ground_count = 1;
    ck_atom_count = ck_formula_count = 0;
}

/* 11f. Controlla che il caso appena letto sia impossibile per ogni scelta Z
 * degli insiemi vuoti (bit in empty). Se non lo è, il certificato è
 * sbagliato, e il motivo dice quali insiemi erano vuoti. */
static void ck_check_case(void) {
    for (unsigned empty = 0; empty < 1u << ck_sort_count && ck_status == CK_ACCEPTED; empty++) {
        if (!ck_empty_possible(empty) || !ck_consistent(empty)) continue;
        /* Anche la spiegazione cresce coi nomi. Accumulare il valore di
         * ritorno di snprintf oltre un buffer fisso farebbe diventare
         * negativa la lunghezza residua al nome successivo. */
        const char *prefix=empty?"le condizioni di un caso non sono contraddittorie, con vuoti:":
                                 "le condizioni di un caso non sono contraddittorie";
        size_t length=strlen(prefix);
        for (int i=0;i<ck_sort_count;i++) if (empty>>i&1) {
            size_t n=strlen(ck_sorts[i].name);
            if (length>=CK_ARENA_BYTES-1 || n>CK_ARENA_BYTES-length-2) {
                ck_unsupported("memoria del verificatore esaurita per la spiegazione del caso");return;
            }
            length+=n+1;
        }
        char *text=ck_alloc(length+1);
        if (ck_status!=CK_ACCEPTED) return;
        size_t used=strlen(prefix);memcpy(text,prefix,used);
        for (int i=0;i<ck_sort_count;i++) if (empty>>i&1) {
            size_t n=strlen(ck_sorts[i].name);text[used++]=' ';
            memcpy(text+used,ck_sorts[i].name,n);used+=n;
        }
        text[used]=0;
        ck_reject(text);
    }
}

/* 11m. SATURAZIONE: IL CONTROLLO DI CLAUSOLE E PASSI ESPLICITI
 *
 * Il certificato refuta la negazione dell'enunciato. Per ammettere anche
 * insiemi vuoti, D_S(x) esprime l'appartenenza a S: forall x:S P diventa
 * forall x (non D_S(x) o P), exists x:S P diventa exists x (D_S(x) e P).
 * Le sole funzioni dichiarate hanno assiomi di chiusura sui domini. Per
 * Skolem il vincolo di dominio resta nella formula: renderlo incondizionato
 * inventerebbe elementi di insiemi forse vuoti. Ogni modello originale si
 * immerge in un dominio comune, con elementi estranei aggiuntivi; una
 * contraddizione della traduzione esclude dunque ogni controesempio.
 *
 * La negazione normale, Skolem e i nomi di Tseitin sono conti sintattici
 * finiti. Le nuove funzioni dipendono dagli universali in vista; i nuovi
 * predicati da tutte le variabili libere della sottoformula. Ogni passo
 * successivo porta genitori, letterali, sostituzione e risultato. Qui si
 * applica la sostituzione simultanea e si ricostruisce la deduzione, senza
 * cercare o unificare. L'ultima clausola deve essere vuota. L'ordinamento
 * guida solo il motore: accettare una deduzione valida non lo richiede.
 *
 * component C introduce una proposizione fresca per la chiusura universale
 * di C e aggiunge C OR NOT b. complement j aggiunge NOT C OR b solo per
 * un letterale ground. step split conserva i guardiani proposizionali e
 * astrae una partizione esplicita a variabili disgiunte. I nomi nuovi sono
 * un'estensione conservativa; la verifica del SAT resta una sequenza delle
 * normali risoluzioni, non una risposta UNSAT accettata sulla fiducia.
 *
 * Un quantificatore su parti riceve un nome con i parametri visibili.
 * Senza istanze il nome e libero: e un indebolimento dei vincoli, mai una
 * nuova ipotesi. comprehend j (clause L(v0)) ricostruisce q_j => F(A),
 * con A={x in S | L(x)}, soltanto per una forma normale universale.
 * Il corpo puo produrre altri nomi quantificati, che conservano contesti e
 * comprensioni esterne. I nomi AVATAR e quelli delle istanze possono
 * alternarsi: ogni simbolo dichiara il proprio ruolo, senza un suffisso
 * riservato. La forma opzionale clausify forward usa implicazioni nella
 * direzione positiva della NNF, preservando ogni controesempio originale.
 *
 * Un'equipotenza tra due insiemi e una proposizione nuova con due funzioni
 * nuove (11m-e, in ck_r_formula()). biject j t u ne esibisce la biiezione
 * con due termini, e aggiunge "se t e u si disfano a vicenda tra i due
 * insiemi, la proposizione vale" (11m-f, sopra ck_r_biject()).
 * Riferimenti: Kovacs e Voronkov (2013), First-Order Theorem Proving and
 * Vampire; Bachmair e Ganzinger (1994), Rewrite-based Equational Theorem
 * Proving with Selection and Simplification.
 */

/* Il controllo limita il lavoro effettivo, non il numero di variabili,
 * argomenti o clausole. Le visite comprendono i termini condivisi. */
#define CK_R_WORK 20000000ULL

/* Un termine condiviso: symbol e il simbolo, first/count individuano gli
 * argomenti nel deposito. Un riferimento positivo e un termine; -1-v e la
 * variabile v; zero indica l'assenza di un termine. */
typedef struct { int symbol, first, count; } CkRTerm;

/* Un simbolo della traduzione: arity conta gli argomenti, predicate vale
 * uno per un predicato e zero per una funzione. I simboli dichiarati vengono
 * prima dei domini, dei simboli di Skolem e dei nomi delle sottoformule.
 * component vale indice della componente piu uno, zero per un simbolo
 * ordinario: il ruolo non dipende dalla sua posizione nella firma. */
typedef struct { int arity, predicate, component; } CkRSymbol;

/* Un letterale: left/right sono i membri dell'uguaglianza; con right=0,
 * left e un predicato applicato. left=right=0 significa vero. negative
 * nega l'atomo, compresa questa costante. */
typedef struct { int left, right, negative; } CkRLiteral;

/* Una disgiunzione, con variabili universali. literal e posseduto dall'arena
 * del certificato; count/capacity delimitano le celle valide/allocate.
 * variables e il numero dei nomi normalizzati 0..variables-1. Una clausola
 * conservata nel deposito non viene piu modificata. */
typedef struct {
    int count, variables;
    size_t capacity;
    CkRLiteral *literal;
} CkRClause;

/* Una componente di AVATAR: key e la disgiunzione universalmente chiusa
 * rappresentata dalla proposizione fresca symbol. La chiave normalizzata
 * appartiene all'arena, il simbolo e un predicato senza argomenti. Una
 * componente non puo riferirsi ad altre proposizioni di AVATAR. Una chiave
 * ground e una chiave senza variabili. */
typedef struct { CkRClause key; int symbol; } CkRComponent;

/* Una parte definita durante una comprensione: predicate e una proprieta
 * letterale con la sola variabile segnaposto v0; sort limita la parte al
 * proprio insieme. left=0 indica che quel posto lega invece un elemento.
 * I termini della proprieta appartengono all'arena del certificato. */
typedef struct { CkRLiteral predicate; int sort; } CkRPart;

/* Una formula con quantificatore su parti, astratta da un predicato name.
 * body e l'albero originale; positive la polarita della sua condizione,
 * every indica che la forma normale e universale e ammette istanze.
 * sort e la base delle parti. binding/part e universals sono copie stabili
 * dei contesti, con bound/universal celle, possedute dall'arena. */
typedef struct {
    const CkNode *body;
    int positive, every, sort, bound, universal;
    CkRLiteral name;
    const int *binding, *universals;
    const CkRPart *part;
} CkRSchema;

/* Un'equipotenza incontrata nella clausificazione (11m-e): proposition è
 * il termine della proposizione che ne ha preso il posto, from e to i
 * simboli dei predicati di dominio dei suoi due insiemi. Serve a biject
 * (11m-f), che la nomina con il suo numero d'ordine. */
typedef struct { int proposition, from, to; } CkREquipotence;

/* Stato di un controllo, indipendente dal motore. I contatori delimitano
 * i depositi term/argument/symbol/clause e le pile binding/universals.
 * variable numera i nomi prima della normalizzazione; started distingue
 * le dichiarazioni dalla traduzione eseguita. I suffissi _cap contano le
 * celle allocate sullo heap; hash condivide termini strutturalmente uguali.
 * work e il numero di visite eseguite, non una stima della prova.
 * components conta le definizioni;
 * component/component_cap sono il deposito posseduto e la sua capacita.
 * schema/schema_cap conservano schemas astrazioni; part e parallelo a
 * binding per distinguere elementi e comprensioni. forward seleziona la
 * forma direzionale della clausificazione; zero conserva il protocollo
 * storico con equivalenze complete e gli stessi indici di clausola.
 * whole vale uno solo in 20f, dove l'unico insieme è tutto il dominio:
 * i quantificatori non hanno il letterale del dominio e le funzioni non
 * hanno le clausole di chiusura (il perché è in testa a 20f).
 * equipotence/equipotence_cap conservano le equipotences equipotenze
 * incontrate, nell'ordine in cui la clausificazione le ha incontrate. */
typedef struct {
    int terms, args, symbols, clauses, variable, bound, universal, started;
    int components;
    int forward;                 /* nomi positivi della NNF: solo q=>F */
    int whole;                   /* 20f: un solo insieme, che è tutto il dominio: nessun predicato di dominio */
    CkRSymbol *symbol;
    int *argument, *binding, *universals, *hash;
    CkRTerm *term;
    CkRClause *clause;
    CkRComponent *component;       /* definizioni conservative, possedute dal controllo */
    CkRPart *part;                /* contesto delle parti, parallelo a binding */
    CkRSchema *schema;            /* formule astratte con quantificatori su parti */
    int schemas;                 /* numero delle formule quantificate astratte */
    CkREquipotence *equipotence;  /* equipotenze diventate proposizioni (11m-e) */
    int equipotences;
    size_t symbol_cap, argument_cap, binding_cap, universal_cap, hash_cap;
    size_t term_cap, clause_cap, component_cap;
    size_t part_cap, schema_cap, equipotence_cap;
    unsigned long long work;
} CkRState;
static _Thread_local CkRState ck_r;

/* Libera i depositi posseduti. I letterali e i temporanei nell'arena
 * vengono restituiti col resto del certificato, non cella per cella. */
static void ck_r_clear(void) {
    free(ck_r.symbol); free(ck_r.argument); free(ck_r.binding);
    free(ck_r.universals); free(ck_r.hash); free(ck_r.term); free(ck_r.clause);
    free(ck_r.component);
    free(ck_r.part); free(ck_r.schema); free(ck_r.equipotence);
    memset(&ck_r, 0, sizeof ck_r);
}

/* Registra una visita prima di eseguirla. Un controllo incompleto non puo
 * concludere che la clausola vuota sia stata giustificata. */
static int ck_r_visit(void) {
    if (ck_status != CK_ACCEPTED) return 0;
    if (ck_r.work++ >= CK_R_WORK) { ck_unsupported("lavoro di controllo delle clausole esaurito"); return 0; }
    return 1;
}

/* Alloca un vettore temporaneo nell'arena, con controllo prima di ogni
 * scrittura: il blocco di riserva di ck_alloc non contiene un vettore. */
static void *ck_r_array(size_t count, size_t unit) {
    if (!count || ck_status != CK_ACCEPTED) return NULL;
    if (count > CK_ARENA_BYTES / unit) { ck_unsupported("memoria del verificatore esaurita"); return NULL; }
    void *data = ck_alloc(count * unit);
    return ck_status == CK_ACCEPTED ? data : NULL;
}

/* Registra un simbolo fresco di arita count, oppure segnala il limite. */
static int ck_r_symbol(int count, int predicate) {
    if (ck_r.symbols == INT_MAX || count < 0) { ck_unsupported("troppi simboli nella clausificazione"); return 0; }
    if (!ck_reserve((void **)&ck_r.symbol, &ck_r.symbol_cap, (size_t)ck_r.symbols + 1, sizeof *ck_r.symbol)) return 0;
    int id = ck_r.symbols++;
    ck_r.symbol[id] = (CkRSymbol){.arity=count, .predicate=predicate};
    return id;
}

/* Registra symbol(args), condividendo i termini uguali per costruzione.
 * Il confronto strutturale non unifica e non cerca dimostrazioni. */
static int ck_r_term(int symbol, const int *args) {
    if (!ck_r_visit()) return 0;
    if (symbol < 0 || symbol >= ck_r.symbols) { ck_reject("simbolo di clausola non dichiarato"); return 0; }
    int n = ck_r.symbol[symbol].arity;
    unsigned h = (unsigned)symbol + 1u;
    for (int i = 0; i < n; i++) h = h * 65599u + (unsigned)args[i];
    if (!ck_r.hash_cap || (size_t)ck_r.terms + 1 >= ck_r.hash_cap / 2) {
        size_t before = ck_r.hash_cap;
        if (before > (size_t)-1 / 2) { ck_unsupported("memoria disponibile insufficiente per i termini"); return 0; }
        if (!ck_reserve((void **)&ck_r.hash, &ck_r.hash_cap, before ? 2 * before : 32, sizeof *ck_r.hash)) return 0;
        memset(ck_r.hash, 0, ck_r.hash_cap * sizeof *ck_r.hash);
        for (int id = 1; id <= ck_r.terms; id++) {
            CkRTerm t = ck_r.term[id];
            unsigned code = (unsigned)t.symbol + 1u;
            for (int i = 0; i < t.count; i++) code = code * 65599u + (unsigned)ck_r.argument[t.first + i];
            size_t k = code % ck_r.hash_cap;
            while (ck_r.hash[k]) k = (k + 1) % ck_r.hash_cap;
            ck_r.hash[k] = id;
        }
    }
    size_t k = h % ck_r.hash_cap;
    for (; ck_r.hash[k]; k = (k + 1) % ck_r.hash_cap) {
        if (!ck_r_visit()) return 0;
        int id = ck_r.hash[k];
        CkRTerm t = ck_r.term[id];
        if (t.symbol == symbol && (!n || memcmp(ck_r.argument + t.first, args, (size_t)n * sizeof *args) == 0)) return id;
    }
    if (ck_r.terms == INT_MAX || n > INT_MAX - ck_r.args) { ck_unsupported("troppi termini nelle clausole del certificato"); return 0; }
    if (!ck_reserve((void **)&ck_r.term, &ck_r.term_cap, (size_t)ck_r.terms + 2, sizeof *ck_r.term) ||
        !ck_reserve((void **)&ck_r.argument, &ck_r.argument_cap, (size_t)ck_r.args + (size_t)n, sizeof *ck_r.argument)) return 0;
    int id = ++ck_r.terms;
    ck_r.term[id] = (CkRTerm){symbol, ck_r.args, n};
    if (n) memcpy(ck_r.argument + ck_r.args, args, (size_t)n * sizeof *args);
    ck_r.args += n; ck_r.hash[k] = id;
    return id;
}

/* La negazione del letterale l. */
static CkRLiteral ck_r_not(CkRLiteral l) { l.negative = !l.negative; return l; }

/* Una voce della rinomina: old e il nome originale, fresh il nuovo nome
 * negativo. Il vettore temporaneo e posseduto da ck_r_normal. */
typedef struct { int old, fresh; } CkRName;

/* Rinomina per prima occorrenza, senza attribuire significato ai vecchi
 * indici. La mappa puo crescere durante la ricorsione: si conservano valori. */
static int ck_r_rename(int term, CkRName **names, size_t *capacity, int *used) {
    if (!term || !ck_r_visit()) return 0;
    if (term < 0) {
        for (int i = 0; i < *used; i++) if ((*names)[i].old == term) return (*names)[i].fresh;
        if (*used == INT_MAX) { ck_unsupported("troppi nomi nella clausola"); return 0; }
        if (!ck_reserve((void **)names, capacity, (size_t)*used + 1, sizeof **names)) return 0;
        int fresh = -1 - *used;
        (*names)[(*used)++] = (CkRName){term, fresh};
        return fresh;
    }
    CkRTerm t = ck_r.term[term];
    int *args = ck_r_array((size_t)t.count, sizeof *args);
    if (t.count && !args) return 0;
    for (int i = 0; i < t.count; i++) args[i] = ck_r_rename(ck_r.argument[t.first + i], names, capacity, used);
    return ck_r_term(t.symbol, args);
}

/* Copia una clausola, toglie falso e duplicati e normalizza i nomi.
 * Non modifica mai un genitore gia conservato nel deposito. */
static CkRClause ck_r_normal(CkRClause source) {
    CkRClause c = {0};
    c.literal = ck_r_array((size_t)source.count, sizeof *c.literal);
    if (source.count && !c.literal) return c;
    c.capacity = (size_t)source.count;
    CkRName *names = NULL; size_t capacity = 0;
    for (int i = 0; i < source.count && ck_status == CK_ACCEPTED; i++) {
        CkRLiteral l = source.literal[i];
        if (!l.left && l.negative) continue;
        l.left = ck_r_rename(l.left, &names, &capacity, &c.variables);
        l.right = ck_r_rename(l.right, &names, &capacity, &c.variables);
        int duplicate = 0;
        for (int j = 0; j < c.count; j++)
            duplicate |= c.literal[j].left == l.left && c.literal[j].right == l.right && c.literal[j].negative == l.negative;
        if (!duplicate) c.literal[c.count++] = l;
    }
    free(names);
    return c;
}

/* Conserva una clausola, con un indice indipendente dalle semplificazioni
 * che il motore sceglie durante la ricerca. */
static void ck_r_add(CkRClause c) {
    if (ck_status != CK_ACCEPTED) return;
    if (ck_r.clauses == INT_MAX) { ck_unsupported("troppi passi nel certificato"); return; }
    if (!ck_reserve((void **)&ck_r.clause, &ck_r.clause_cap, (size_t)ck_r.clauses + 1, sizeof *ck_r.clause)) return;
    CkRClause copy = ck_r_normal(c);
    if (ck_status == CK_ACCEPTED) ck_r.clause[ck_r.clauses++] = copy;
}

/* Conserva una clausola di fino a tre letterali, nella clausificazione. */
static void ck_r_emit(CkRLiteral a, CkRLiteral b, CkRLiteral c, int count) {
    CkRLiteral literals[3] = {a, b, c};
    ck_r_add((CkRClause){.count=count, .literal=literals});
}

/* Registra le variabili libere di term in seen. */
static void ck_r_free(int term, int **seen, size_t *capacity, int *count) {
    if (!term || !ck_r_visit()) return;
    if (term < 0) {
        int v = -term - 1;
        for (int i = 0; i < *count; i++) if ((*seen)[i] == v) return;
        if (*count == INT_MAX) { ck_unsupported("troppi parametri della sottoformula"); return; }
        if (!ck_reserve((void **)seen, capacity, (size_t)*count + 1, sizeof **seen)) return;
        (*seen)[(*count)++] = v;
        return;
    }
    CkRTerm t = ck_r.term[term];
    for (int i = 0; i < t.count; i++) ck_r_free(ck_r.argument[t.first + i], seen, capacity, count);
}

/* Ordine crescente dei nomi prima di assegnarli a un predicato nuovo. */
static int ck_r_name_order(const void *a, const void *b) {
    int x = *(const int *)a, y = *(const int *)b;
    return (x > y) - (x < y);
}

/* La riflessivita dell'uguaglianza riduce t=t a vero e t!=t a falso.
 * Non e un confronto fra valori numerici o una valutazione euristica. */
static CkRLiteral ck_r_constant_literal(CkRLiteral l) {
    return l.right && l.left == l.right ? (CkRLiteral){0, 0, l.negative} : l;
}

/* Un nome equivalente ad a AND b oppure a OR b, con tutte le variabili
 * libere come argomenti. Prima si riducono le costanti vere e false.
 * Teacher: nella NNF ogni nome interno fresco compare positivamente:
 * basta q=>F. Un modello originale si estende ponendo q uguale a F;
 * viceversa, dal nome imposto vero si scende fino agli atomi originali.
 * E la clausificazione direzionale di Plaisted e Greenbaum. Le
 * appartenenze alle parti mantengono l'equivalenza perche il chiamante
 * puo negarne il nome. Il checker ricostruisce tutte le clausole, senza
 * fidarsi della traduzione del motore. */
static CkRLiteral ck_r_connect(CkRLiteral a, CkRLiteral b, int conjunction) {
    if (ck_r.forward) { a = ck_r_constant_literal(a); b = ck_r_constant_literal(b); }
    if (!a.left) return a.negative == conjunction ? a : b;
    if (!b.left) return b.negative == conjunction ? b : a;
    int *args = NULL, count = 0; size_t capacity = 0;
    ck_r_free(a.left, &args, &capacity, &count); ck_r_free(a.right, &args, &capacity, &count);
    ck_r_free(b.left, &args, &capacity, &count); ck_r_free(b.right, &args, &capacity, &count);
    if (count) qsort(args, (size_t)count, sizeof *args, ck_r_name_order);
    for (int i = 0; i < count; i++) args[i] = -args[i] - 1;
    CkRLiteral q = {ck_r_term(ck_r_symbol(count, 1), args), 0, 0};
    free(args);
    if (conjunction) {
        ck_r_emit(ck_r_not(q), a, a, 2); ck_r_emit(ck_r_not(q), b, b, 2);
        if (!ck_r.forward) ck_r_emit(q, ck_r_not(a), ck_r_not(b), 3);
    } else {
        if (!ck_r.forward) { ck_r_emit(q, ck_r_not(a), a, 2); ck_r_emit(q, ck_r_not(b), b, 2); }
        ck_r_emit(ck_r_not(q), a, b, 3);
    }
    return q;
}

/* Traduce un termine dell'enunciato con i quantificatori visibili. */
static int ck_r_input_term(const CkNode *n) {
    if (ck_status != CK_ACCEPTED) return 0;
    if (n->kind == CK_VAR) {
        if (n->value < 0 || n->value >= ck_r.bound) { ck_reject("variabile libera nell'enunciato"); return 0; }
        int value = ck_r.binding[ck_r.bound - 1 - (int)n->value];
        if (!value) ck_reject("una parte non e un termine del primo ordine");
        return value;
    }
    if (n->kind != CK_APP || n->value < 0 || n->value >= ck_declared) {
        ck_unsupported("termine fuori dal primo ordine nella saturazione"); return 0;
    }
    int args[2], id = (int)n->value;
    if (ck_symbols[id].arity) args[0] = ck_r_input_term(n->a);
    if (ck_symbols[id].arity == 2) args[1] = ck_r_input_term(n->b);
    return ck_r_term(id, args);
}

/* Sostituisce il solo parametro v0 di una proprieta, o di un termine letto
 * come applicazione (11m-f), con un termine.
 * Il sostituente non viene attraversato: nessuna sua variabile puo essere
 * catturata o risostituita se ha lo stesso numero del segnaposto. */
static int ck_r_parameter(int term, int value) {
    if (!term || !ck_r_visit()) return 0;
    if (term == -1) return value;
    if (term < 0) { ck_reject("una comprensione o una biiezione ha piu di un parametro libero"); return 0; }
    CkRTerm n = ck_r.term[term];
    int *args = ck_r_array((size_t)n.count, sizeof *args);
    if (n.count && !args) return 0;
    for (int i = 0; i < n.count; i++) args[i] = ck_r_parameter(ck_r.argument[n.first + i], value);
    return ck_r_term(n.symbol, args);
}

/* Dà un nome alla formula con quantificatore su parti, senza assumerla.
 * Ogni modello originale si estende dando al nome il valore della formula
 * per ciascuna assegnazione dei parametri universali. La sola astrazione
 * indebolisce i vincoli; soltanto la forma universale ricevera istanze.
 * Tutti i contesti sono copiati prima che una crescita sposti i depositi. */
static CkRLiteral ck_r_schema(const CkNode *n, int positive) {
    CkRLiteral none = {0, 0, 1};
    if (ck_r.schemas == INT_MAX || !ck_reserve((void **)&ck_r.schema, &ck_r.schema_cap,
            (size_t)ck_r.schemas + 1, sizeof *ck_r.schema)) {
        ck_unsupported("troppe formule con quantificatori su parti"); return none;
    }
    int *binding = ck_r_array((size_t)ck_r.bound, sizeof *binding);
    int *universals = ck_r_array((size_t)ck_r.universal, sizeof *universals);
    CkRPart *part = ck_r_array((size_t)ck_r.bound, sizeof *part);
    if (ck_status != CK_ACCEPTED) return none;
    if (ck_r.bound) {
        memcpy(binding, ck_r.binding, (size_t)ck_r.bound * sizeof *binding);
        memcpy(part, ck_r.part, (size_t)ck_r.bound * sizeof *part);
    }
    if (ck_r.universal) memcpy(universals, ck_r.universals, (size_t)ck_r.universal * sizeof *universals);
    int symbol = ck_r_symbol(ck_r.universal, 1);
    CkRLiteral name = {ck_r_term(symbol, universals), 0, 0};
    if (ck_status == CK_ACCEPTED) ck_r.schema[ck_r.schemas++] = (CkRSchema){
        .body=n->a, .positive=positive, .every=(n->kind == CK_FORALLPART) == positive,
        .sort=(int)n->value, .bound=ck_r.bound, .universal=ck_r.universal,
        .name=name, .binding=binding, .universals=universals, .part=part};
    return name;
}

/* Interpreta l'appartenenza alla parte definita: X(t) vale D_S(t) AND P(t).
 * La restrizione al dominio rende la comprensione una parte di S anche
 * quando l'universo comune contiene elementi di altri insiemi. */
static CkRLiteral ck_r_part_member(const CkNode *n) {
    CkRLiteral none = {0, 0, 1};
    if (n->value < 0 || n->value >= ck_r.bound) { ck_reject("parte libera nell'enunciato"); return none; }
    int at = ck_r.bound - 1 - (int)n->value;
    CkRPart part = ck_r.part[at];
    if (ck_r.binding[at] || !part.predicate.left) { ck_reject("la parte non ha una comprensione nel contesto"); return none; }
    int value = ck_r_input_term(n->a);
    CkRLiteral property = part.predicate;
    property.left = ck_r_parameter(property.left, value);
    property.right = ck_r_parameter(property.right, value);
    CkRLiteral domain = {ck_r_term(ck_declared + part.sort, &value), 0, 0};
    if (ck_r.forward) property = ck_r_constant_literal(property);
    int forward = ck_r.forward; ck_r.forward = 0;
    CkRLiteral member = ck_r_connect(domain, property, 1);
    ck_r.forward = forward;
    return member;
}

/* Negazione normale e Skolem, con positive che indica la polarita cercata.
 * I quantificatori tipati mantengono esplicitamente i propri domini. */
static CkRLiteral ck_r_formula(const CkNode *n, int positive) {
    CkRLiteral zero = {0, 0, !positive}, a, b;
    if (ck_status != CK_ACCEPTED) return zero;
    switch (n->kind) {
    case CK_TRUE: return zero;
    case CK_EQ:
        if (!n->b && n->a->kind == CK_PARTVAR) {
            a = ck_r_part_member(n->a);
            return positive ? a : ck_r_not(a);
        }
        a = (CkRLiteral){ck_r_input_term(n->a), n->b ? ck_r_input_term(n->b) : 0, !positive};
        return a;
    case CK_NOT: return ck_r_formula(n->a, !positive);
    case CK_AND: case CK_OR: case CK_IMPLIES:
        a = ck_r_formula(n->a, n->kind == CK_IMPLIES ? !positive : positive);
        if (ck_r.forward) {
            a = ck_r_constant_literal(a);
            if (!a.left && a.negative == ((n->kind == CK_AND) == positive)) return a;
        }
        b = ck_r_formula(n->b, positive);
        return ck_r_connect(a, b, (n->kind == CK_AND) == positive);
    case CK_IFF:
        a = ck_r_formula(n->a, 0); b = ck_r_formula(n->b, positive);
        a = ck_r_connect(a, b, 0);
        b = ck_r_formula(n->a, 1);
        b = ck_r_connect(b, ck_r_formula(n->b, !positive), 0);
        return ck_r_connect(a, b, 1);
    case CK_FORALL: case CK_EXISTS: {
        if (ck_r.variable == INT_MAX || ck_r.bound == INT_MAX) { ck_unsupported("troppi quantificatori nel certificato"); return zero; }
        if (!ck_reserve((void **)&ck_r.binding, &ck_r.binding_cap, (size_t)ck_r.bound + 1, sizeof *ck_r.binding) ||
            !ck_reserve((void **)&ck_r.part, &ck_r.part_cap, (size_t)ck_r.bound + 1, sizeof *ck_r.part) ||
            !ck_reserve((void **)&ck_r.universals, &ck_r.universal_cap, (size_t)ck_r.universal + 1, sizeof *ck_r.universals)) return zero;
        int every = (n->kind == CK_FORALL) == positive;
        int value = every ? -1 - ck_r.variable++ : ck_r_term(ck_r_symbol(ck_r.universal, 0), ck_r.universals);
        ck_r.part[ck_r.bound] = (CkRPart){0};
        ck_r.binding[ck_r.bound++] = value;
        if (every) ck_r.universals[ck_r.universal++] = value;
        if (!ck_r.whole) a = (CkRLiteral){ck_r_term(ck_declared + (int)n->value, &value), 0, every};
        b = ck_r_formula(n->a, positive);
        ck_r.bound--;
        if (every) ck_r.universal--;
        return ck_r.whole ? b : ck_r_connect(a, b, !every);
    }
    case CK_FORALLPART: case CK_EXISTSPART: return ck_r_schema(n, positive);
    case CK_EQUIPOTENT: {
        /* 11m-e. L'EQUIPOTENZA NELLE CLAUSOLE: SI PUÒ USARE, NON DIMOSTRARE
         *
         * "A e B sono equipotenti" dice che esiste una biiezione, cioè (11c)
         * due funzioni \varphi da A a B e \psi da B ad A che si disfano a
         * vicenda. Tra le clausole un "esiste" su delle funzioni non si
         * scrive. Si scrive però questo: una proposizione nuova e, due
         * funzioni nuove \varphi e \psi, e le quattro clausole di
         *
         *     e  implica  per ogni x di A: \varphi(x) è in B e \psi(\varphi(x)) = x
         *     e  implica  per ogni y di B: \psi(y) è in A e \varphi(\psi(y)) = y
         *
         * e al posto dell'equipotenza, in quel punto dell'enunciato, si
         * mette e.
         *
         * Perché non si dimostra nulla di falso. Una refutazione mostra che
         * le clausole non hanno modelli; conclude che la negazione
         * dell'enunciato non ne ha solo se ogni modello di quella si estende
         * a uno delle clausole. Si estende: a e si dà il valore che
         * l'equipotenza ha nel modello. Se è vera c'è una biiezione di A su
         * B: \varphi è quella su A, \psi la sua inversa su B, e fuori (il
         * dominio comune ha altri elementi) valgono qualsiasi cosa; le
         * quattro clausole valgono. Se è falsa, e è falsa e le quattro
         * clausole valgono comunque, con funzioni qualsiasi. In tutti e due
         * i casi e vale esattamente quando vale l'equipotenza, quindi tutto
         * il resto dell'enunciato ha lo stesso valore di prima, qualunque
         * sia il punto, positivo o negativo, in cui l'equipotenza compare.
         *
         * Che cosa non dà. Da queste clausole nulla permette di ricavare e:
         * per dimostrare un'equipotenza serve la biiezione, e la esibisce
         * una riga biject (11m-f, più sotto), come instance in 11c.
         * Ogni occorrenza ha la sua e e le sue funzioni: due scritture della
         * stessa equipotenza non si riconoscono, ed è un altro modo di dire
         * meno, mai di più. I lati che sono prodotti di insiemi (11c) non si
         * trattano qui. */
        if (ck_side_count(n->value, 0) != 1 || ck_side_count(n->value, 1) != 1) {
            ck_unsupported("la saturazione tratta l'equipotenza tra due insiemi, non tra prodotti");
            return zero;
        }
        int from = ck_declared + ck_side_sort(n->value, 0, 0), to = ck_declared + ck_side_sort(n->value, 1, 0);
        int name = ck_r_symbol(0, 1), there = ck_r_symbol(1, 0), back = ck_r_symbol(1, 0);
        if (ck_status != CK_ACCEPTED) return zero;
        int proposition = ck_r_term(name, NULL), x = -1;
        int image = ck_r_term(there, &x), returned = ck_r_term(back, &image);
        int preimage = ck_r_term(back, &x), again = ck_r_term(there, &preimage);
        if (ck_r.equipotences == INT_MAX || !ck_reserve((void **)&ck_r.equipotence, &ck_r.equipotence_cap,
                (size_t)ck_r.equipotences + 1, sizeof *ck_r.equipotence)) {
            ck_unsupported("troppe equipotenze nel certificato"); return zero;
        }
        ck_r.equipotence[ck_r.equipotences++] = (CkREquipotence){proposition, from, to};
        CkRLiteral unless = {proposition, 0, 1};
        ck_r_emit(unless, (CkRLiteral){ck_r_term(from, &x), 0, 1}, (CkRLiteral){ck_r_term(to, &image), 0, 0}, 3);
        ck_r_emit(unless, (CkRLiteral){ck_r_term(from, &x), 0, 1}, (CkRLiteral){returned, x, 0}, 3);
        ck_r_emit(unless, (CkRLiteral){ck_r_term(to, &x), 0, 1}, (CkRLiteral){ck_r_term(from, &preimage), 0, 0}, 3);
        ck_r_emit(unless, (CkRLiteral){ck_r_term(to, &x), 0, 1}, (CkRLiteral){again, x, 0}, 3);
        return (CkRLiteral){proposition, 0, !positive};
    }
    default:
        ck_unsupported("la saturazione non tratta questo nodo dell'enunciato");
        return zero;
    }
}

/* Ricostruisce le clausole iniziali: chiusura delle funzioni dichiarate,
 * negazione della tesi e leggi delle parti gia validate da 11h. forward
 * sceglie implicazioni positive nella NNF, zero equivalenze complete.
 * whole (20f) toglie i letterali del dominio e la chiusura: i simboli dei
 * domini restano, con i loro numeri, e nessuna clausola li usa. */
static void ck_r_prepare_clauses(const CkNode *statement, const CkNode *const *laws, int count, int forward, int whole) {
    ck_r_clear();
    ck_r.started = 1;
    ck_r.forward = forward;
    ck_r.whole = whole;
    for (int i = 0; i < ck_declared; i++) ck_r_symbol(ck_symbols[i].arity, ck_symbols[i].result == CK_BOOL);
    for (int i = 0; i < ck_sort_count; i++) ck_r_symbol(1, 1);
    for (int f = 0; f < ck_declared && ck_status == CK_ACCEPTED && !whole; f++) {
        const CkSymbol *s = &ck_symbols[f];
        if (s->result == CK_BOOL) continue;
        int args[2] = {-1, -2}, value = ck_r_term(f, args);
        CkRLiteral literal[3];
        CkRClause c = {.literal=literal};
        c.literal[c.count++] = (CkRLiteral){ck_r_term(ck_declared + s->result, &value), 0, 0};
        for (int j = 0; j < s->arity; j++) c.literal[c.count++] = (CkRLiteral){ck_r_term(ck_declared + s->arg[j], &args[j]), 0, 1};
        ck_r_add(c);
    }
    CkRLiteral root = ck_r_formula(statement, 0);
    ck_r_emit(root, root, root, 1);
    for (int i = 0; i < count && ck_status == CK_ACCEPTED; i++) {
        root = ck_r_formula(laws[i], 1);
        ck_r_emit(root, root, root, 1);
    }
}

/* Le clausole iniziali con i predicati del dominio, come in tutto 11m. */
static void ck_r_prepare_mode(const CkNode *statement, const CkNode *const *laws, int count, int forward) {
    ck_r_prepare_clauses(statement, laws, count, forward, 0);
}

/* La notazione storica conserva le equivalenze complete e gli indici dei
 * certificati gia scritti. La forma direzionale e una scelta esplicita. */
static void ck_r_prepare(const CkNode *statement, const CkNode *const *laws, int count) {
    ck_r_prepare_mode(statement, laws, count, 0);
}

/* Legge un indice fino a limit-1, oppure respinge il certificato. */
static int ck_r_index(int limit) {
    long long v = -1;
    if (!ck_read_integer(&v) || v < 0 || v >= limit) { ck_reject("indice di clausola, letterale o simbolo fuori limite"); return 0; }
    return (int)v;
}

/* Una parola del linguaggio dei passi puo finire davanti a una parentesi,
 * come in (subst); le voci esterne del certificato restano quelle di ck_word. */
static int ck_r_word(const char *word) {
    ck_skip();
    size_t n = strlen(word);
    if (strncmp(ck_cursor, word, n) != 0 || (ck_cursor[n] && !isspace((unsigned char)ck_cursor[n]) && ck_cursor[n] != ')' && ck_cursor[n] != '(')) return 0;
    ck_cursor += n;
    return 1;
}

/* Consuma una parentesi richiesta dal linguaggio dei passi. */
static void ck_r_delimiter(int ch) {
    ck_skip();
    if (*ck_cursor != ch) ck_reject("parentesi attesa nel passo di saturazione");
    else ck_cursor++;
}

/* Legge (v indice) o (f simbolo argomenti...). Un predicato puo comparire
 * soltanto come atomo, mai come termine dentro una sostituzione. */
static int ck_r_read_term(int depth, int predicate) {
    if (!ck_r_visit()) return 0;
    if (depth >= CK_MAX_DEPTH) { ck_unsupported("termine di saturazione troppo profondo"); return 0; }
    ck_r_delimiter('(');
    int result = 0;
    if (ck_r_word("v")) {
        result = -1 - ck_r_index(INT_MAX);
        if (predicate) ck_reject("un atomo non puo essere una variabile");
    } else if (ck_r_word("f")) {
        int id = ck_r_index(ck_r.symbols);
        if (ck_status != CK_ACCEPTED) return 0;
        CkRSymbol symbol = ck_r.symbol[id];
        int *args = ck_r_array((size_t)symbol.arity, sizeof *args);
        if (symbol.arity && !args) return 0;
        if (symbol.predicate != predicate) ck_reject("predicato e funzione usati nel posto sbagliato");
        for (int i = 0; i < symbol.arity && ck_status == CK_ACCEPTED; i++) args[i] = ck_r_read_term(depth + 1, 0);
        result = ck_r_term(id, args);
    } else ck_reject("termine atteso nel passo di saturazione");
    ck_r_delimiter(')');
    return result;
}

/* Aggiunge un letterale a una clausola temporanea. La crescita nell'arena
 * lascia intatte le copie precedenti; una clausola del deposito e immutabile. */
static void ck_r_push(CkRClause *c, CkRLiteral l) {
    if (!ck_r_visit()) return;
    if (c->count == INT_MAX) { ck_unsupported("clausola troppo grande per la memoria disponibile"); return; }
    if ((size_t)c->count == c->capacity) {
        size_t cap = c->capacity ? 2 * c->capacity : 4;
        CkRLiteral *next = ck_r_array(cap, sizeof *next);
        if (!next) return;
        if (c->count) memcpy(next, c->literal, (size_t)c->count * sizeof *next);
        c->literal = next; c->capacity = cap;
    }
    c->literal[c->count++] = l;
}

/* Legge (clause letterali...), con (eq a b), (ne a b), (pos p), (neg p),
 * (true) e (false). I segni fanno parte del risultato da ricontrollare. */
static CkRClause ck_r_read_clause(void) {
    CkRClause c = {0};
    ck_r_delimiter('(');
    if (!ck_r_word("clause")) ck_reject("clausola risultante attesa");
    for (ck_skip(); *ck_cursor != ')' && ck_status == CK_ACCEPTED; ck_skip()) {
        ck_r_delimiter('(');
        CkRLiteral l = {0};
        int eq = ck_r_word("eq"), ne = !eq && ck_r_word("ne");
        if (eq || ne) {
            l.negative = ne;
            l.left = ck_r_read_term(0, 0); l.right = ck_r_read_term(0, 0);
        } else {
            int pos = ck_r_word("pos"), neg = !pos && ck_r_word("neg");
            if (pos || neg) { l.negative = neg; l.left = ck_r_read_term(0, 1); }
            else if (!ck_r_word("true")) {
                if (ck_r_word("false")) l.negative = 1;
                else ck_reject("letterale atteso nella clausola");
            }
        }
        ck_r_push(&c, l);
        ck_r_delimiter(')');
    }
    ck_r_delimiter(')');
    return c;
}

/* Confronto esatto di clausole gia normalizzate: ordine, segni e termini
 * appartengono al protocollo. Non prova equivalenze logiche ulteriori. */
static int ck_r_same_clause(CkRClause a, CkRClause b) {
    if (a.count != b.count) return 0;
    for (int i = 0; i < a.count && ck_r_visit(); i++)
        if (a.literal[i].left != b.literal[i].left || a.literal[i].right != b.literal[i].right || a.literal[i].negative != b.literal[i].negative) return 0;
    return ck_status == CK_ACCEPTED;
}

/* Riconosce una proposizione introdotta da component attraverso il suo
 * ruolo, anche quando comprensioni successive introducono altri simboli. */
static int ck_r_component_atom(int t) {
    return t > 0 && ck_r.symbol[ck_r.term[t].symbol].component != 0;
}

/* Verifica che un termine della chiave non usi componenti precedenti.
 * Il divieto mantiene esplicita l'indipendenza delle definizioni nuove. */
static int ck_r_component_free(int t) {
    if (t <= 0) return 1;
    if (!ck_r_visit() || ck_r_component_atom(t)) return 0;
    CkRTerm term = ck_r.term[t];
    for (int i = 0; i < term.count; i++)
        if (!ck_r_component_free(ck_r.argument[term.first + i])) return 0;
    return 1;
}

/* comprehend j (clause L(v0)) istanzia la formula universale su parti j
 * con {x in S | L(x)}. L e un solo letterale canonico, con al piu v0
 * libera; gli altri termini sono chiusi. Non viene assunta L.
 *
 * Teacher: se q denota forall X subseteq S F(X), allora q implica F(A)
 * per ogni A subseteq S. Ogni interpretazione totale dei termini definisce
 * A={x | D_S(x) AND L(x)}; quindi anche un modello originale ammette questa
 * istanza, con i suoi parametri e le sue parti esterne immutati. Per un
 * esistenziale la stessa implicazione sarebbe falsa e viene respinta.
 * La traduzione ricostruisce tutti i nuovi nomi di Tseitin e Skolem: il
 * certificato non puo scegliere una clausola piu forte del risultato. */
static void ck_r_comprehend(void) {
    int id = ck_r_index(ck_r.schemas);
    if (ck_status != CK_ACCEPTED) return;
    CkRClause given = ck_r_read_clause(), property = ck_r_normal(given);
    if (ck_status != CK_ACCEPTED) return;
    if (property.count != 1 || property.variables > 1 || !ck_r_same_clause(given, property) ||
        !property.literal[0].left || !ck_r_component_free(property.literal[0].left) || !ck_r_component_free(property.literal[0].right)) {
        ck_reject("una comprensione richiede un letterale canonico con il solo parametro v0"); return;
    }
    CkRSchema schema = ck_r.schema[id];
    if (!schema.every) { ck_reject("un quantificatore esistenziale su parti non ammette questa istanza universale"); return; }
    if (ck_r.bound || ck_r.universal || schema.bound == INT_MAX) { ck_reject("contesto non valido per la comprensione"); return; }
    if (!ck_reserve((void **)&ck_r.binding, &ck_r.binding_cap, (size_t)schema.bound + 1, sizeof *ck_r.binding) ||
        !ck_reserve((void **)&ck_r.part, &ck_r.part_cap, (size_t)schema.bound + 1, sizeof *ck_r.part) ||
        !ck_reserve((void **)&ck_r.universals, &ck_r.universal_cap, (size_t)schema.universal, sizeof *ck_r.universals)) return;
    if (schema.bound) {
        memcpy(ck_r.binding, schema.binding, (size_t)schema.bound * sizeof *ck_r.binding);
        memcpy(ck_r.part, schema.part, (size_t)schema.bound * sizeof *ck_r.part);
    }
    if (schema.universal) memcpy(ck_r.universals, schema.universals, (size_t)schema.universal * sizeof *ck_r.universals);
    ck_r.bound = schema.bound; ck_r.universal = schema.universal;
    ck_r.binding[ck_r.bound] = 0;
    ck_r.part[ck_r.bound++] = (CkRPart){property.literal[0], schema.sort};
    CkRLiteral result = ck_r_formula(schema.body, schema.positive);
    ck_r_emit(ck_r_not(schema.name), result, result, 2);
    ck_r.bound = ck_r.universal = 0;
}

/* 11m-f. biject j t u: L'EQUIPOTENZA SI DIMOSTRA ESIBENDO LA BIIEZIONE
 *
 * j è il numero d'ordine di un'equipotenza tra due insiemi A e B, che la
 * clausificazione ha sostituito con la proposizione e (11m-e). t e u sono
 * due termini scritti con i simboli che ci sono già, con al più la
 * variabile v0: si leggono come le applicazioni x -> t(x) e x -> u(x). Si
 * aggiungono le clausole di
 *
 *     se  per ogni x di A: t(x) è in B e u(t(x)) = x
 *     e   per ogni y di B: u(y) è in A e t(u(y)) = y,   allora e.
 *
 * Cioè, con due costanti nuove a e b al posto di "un x di A per cui non
 * vale" e "un y di B per cui non vale", le quattro clausole di
 *
 *     (a è in A e (t(a) non è in B oppure u(t(a)) != a))  oppure
 *     (b è in B e (u(b) non è in A oppure t(u(b)) != b))  oppure  e.
 *
 * È instance (equipotent A B) g h di 11c, tra le clausole e con termini al
 * posto dei nomi: così la biiezione può essere una composta, o una funzione
 * di Skolem (l'inversa di una funzione suriettiva è quella che sceglie,
 * per ogni y, l'x che l'ipotesi dice che esiste).
 *
 * Perché non si dimostra nulla di falso. Come in 11m-e, si prende un
 * modello M della negazione dell'enunciato già esteso alle clausole che ci
 * sono: lì e vale esattamente quando A e B sono equipotenti, e ogni
 * simbolo di t e di u è una funzione di M, quindi x -> t(x) e x -> u(x)
 * sono due applicazioni del dominio comune in sé. Se le due condizioni
 * scritte sopra valgono in M, la prima dice che t manda A in B ed è
 * iniettiva su A (ha u come inversa a sinistra), la seconda che ogni y di
 * B è t(u(y)) con u(y) in A, cioè che t manda A su tutto B: t ristretta
 * ad A è una biiezione di A su B, A e B sono equipotenti, e è vera e le
 * quattro clausole valgono con a e b qualsiasi. Se una delle due non vale,
 * c'è un x di A, o un y di B, per cui non vale: a (o b) prende quel
 * valore, l'altra costante uno qualsiasi, e le quattro clausole valgono,
 * qualunque sia e. In tutti e due i casi M si estende, senza cambiare
 * nulla di ciò che c'era: una refutazione continua a escludere ogni
 * controesempio dell'enunciato.
 *
 * Che cosa non fa. Non assume che t e u si disfino a vicenda: se non lo
 * fanno, le clausole nuove non dicono nulla di e, e la refutazione deve
 * ricavare le due condizioni dalle ipotesi con i passi di sempre. Non
 * cerca la biiezione: il certificato la porta scritta. Non ne costruisce
 * una per casi: due insiemi di due elementi non hanno, in generale, un
 * termine che mandi l'uno sull'altro. */
static void ck_r_biject(void) {
    int id = ck_r_index(ck_r.equipotences);
    if (ck_status != CK_ACCEPTED) return;
    int there = ck_r_read_term(0, 0), back = ck_r_read_term(0, 0);
    if (ck_status != CK_ACCEPTED) return;
    if (ck_r.bound || ck_r.universal) { ck_reject("contesto non valido per una biiezione"); return; }
    CkREquipotence e = ck_r.equipotence[id];
    int a = ck_r_term(ck_r_symbol(0, 0), NULL), b = ck_r_term(ck_r_symbol(0, 0), NULL);
    if (ck_status != CK_ACCEPTED) return;

    /* Warning: ck_r_parameter() respinge ogni variabile diversa da v0. Chi
     * la togliesse lascerebbe passare un t(x, y), che non è un'applicazione. */
    int image = ck_r_parameter(there, a), returned = ck_r_parameter(back, image);
    int preimage = ck_r_parameter(back, b), again = ck_r_parameter(there, preimage);
    if (ck_status != CK_ACCEPTED) return;
    CkRLiteral holds = {e.proposition, 0, 0};
    CkRLiteral a_in = {ck_r_term(e.from, &a), 0, 0}, b_in = {ck_r_term(e.to, &b), 0, 0};
    CkRLiteral image_out = {ck_r_term(e.to, &image), 0, 1}, not_returned = {returned, a, 1};
    CkRLiteral preimage_out = {ck_r_term(e.from, &preimage), 0, 1}, not_again = {again, b, 1};

    /* (a_in e (image_out o not_returned)) o (b_in e (preimage_out o
     * not_again)) o holds, distribuita: una clausola per ogni scelta di un
     * congiunto a sinistra e di uno a destra. */
    CkRLiteral first[] = {holds, a_in, b_in};
    CkRLiteral second[] = {holds, a_in, preimage_out, not_again};
    CkRLiteral third[] = {holds, image_out, not_returned, b_in};
    CkRLiteral fourth[] = {holds, image_out, not_returned, preimage_out, not_again};
    ck_r_add((CkRClause){.count=3, .literal=first});
    ck_r_add((CkRClause){.count=4, .literal=second});
    ck_r_add((CkRClause){.count=4, .literal=third});
    ck_r_add((CkRClause){.count=5, .literal=fourth});
}

/* component C introduce b come nome di forall(vars(C)) C e aggiunge
 * C OR NOT b. Ogni modello precedente si estende interpretando b con il
 * valore di quella chiusura universale: e un'estensione conservativa,
 * anche se C e falsa. Non si assume mai C. Le chiavi devono essere
 * non vuote, canoniche e prive di proposizioni di componenti precedenti. */
static void ck_r_define_component(void) {
    CkRClause given = ck_r_read_clause(), key = ck_r_normal(given);
    if (ck_status != CK_ACCEPTED) return;
    if (!key.count || !ck_r_same_clause(given, key)) { ck_reject("componente vuota o non normalizzata"); return; }
    for (int i = 0; i < key.count && ck_status == CK_ACCEPTED; i++) {
        CkRLiteral l = key.literal[i];
        if (!l.left || !ck_r_component_free(l.left) || !ck_r_component_free(l.right))
            ck_reject("una componente usa una costante logica o un'altra proposizione di componente");
    }
    if (ck_status != CK_ACCEPTED) return;
    if (ck_r.components == INT_MAX) { ck_unsupported("troppe componenti nel certificato"); return; }
    if (!ck_reserve((void **)&ck_r.component, &ck_r.component_cap, (size_t)ck_r.components + 1, sizeof *ck_r.component)) return;
    int symbol = ck_r_symbol(0, 1);
    if (ck_status != CK_ACCEPTED) return;
    ck_r.component[ck_r.components++] = (CkRComponent){key, symbol};
    ck_r.symbol[symbol].component = ck_r.components;
    CkRClause definition = {0};
    for (int i = 0; i < key.count; i++) ck_r_push(&definition, key.literal[i]);
    ck_r_push(&definition, (CkRLiteral){ck_r_term(symbol, NULL), 0, 1});
    ck_r_add(definition);
}

/* complement j aggiunge NOT A OR b_j solo per una componente ground A
 * con un solo letterale. In questo caso b_j significa proprio A.
 * Per una componente con variabili, NOT forall x C(x) significa exists x
 * NOT C(x), non forall x NOT C(x): una clausola complementata sarebbe
 * falsa e viene respinta. Per piu letterali servirebbe una congiunzione. */
static void ck_r_complement_component(void) {
    int id = ck_r_index(ck_r.components);
    if (ck_status != CK_ACCEPTED) return;
    CkRComponent c = ck_r.component[id];
    if (c.key.variables || c.key.count != 1) { ck_reject("il complemento richiede una componente ground con un solo letterale"); return; }
    CkRClause result = {0};
    ck_r_push(&result, ck_r_not(c.key.literal[0]));
    ck_r_push(&result, (CkRLiteral){ck_r_term(c.symbol, NULL), 0, 0});
    ck_r_add(result);
}

/* Una variabile della clausola genitore puo appartenere a una sola
 * componente della partizione. owner ha variables celle, inizialmente -1.
 * La visita ricostruisce le occorrenze; non cerca una partizione. */
static void ck_r_component_variables(int t, int group, int *owner, int variables) {
    if (!t || !ck_r_visit()) return;
    if (t < 0) {
        int v = -t - 1;
        if (v >= variables || (owner[v] >= 0 && owner[v] != group)) ck_reject("le componenti condividono una variabile");
        else owner[v] = group;
        return;
    }
    CkRTerm term = ck_r.term[t];
    for (int i = 0; i < term.count; i++) ck_r_component_variables(ck_r.argument[term.first + i], group, owner, variables);
}

/* step split p (groups (componente segno indici...) ...) risultato.
 * La partizione copre esattamente i letterali non proposizionali di p,
 * con variabili disgiunte fra gruppi. Ogni gruppo e confrontato con la
 * definizione indicata; segno=1 e ammesso solo per il complemento ground.
 *
 * Teacher: nel dominio comune non vuoto, forall X,Y (C(X) OR D(Y)) equivale
 * a (forall X C(X)) OR (forall Y D(Y)) quando X e Y sono disgiunte. Se nessuna delle due
 * chiusure e vera, si combinano due assegnazioni che le rendono false.
 * L'argomento vale per ogni numero finito di gruppi. I letterali delle
 * proposizioni gia presenti sono condizioni ground e restano nel risultato.
 * Il checker verifica la partizione fornita, senza cercare o chiamare SAT. */
static void ck_r_split(void) {
    int p = ck_r_index(ck_r.clauses);
    if (ck_status != CK_ACCEPTED) return;
    CkRClause parent = ck_r.clause[p], result = {0};
    unsigned char *covered = ck_r_array((size_t)parent.count, 1);
    int *owner = ck_r_array((size_t)parent.variables, sizeof *owner);
    if (ck_status != CK_ACCEPTED) return;
    if (parent.count) memset(covered, 0, (size_t)parent.count);
    for (int i = 0; i < parent.variables; i++) owner[i] = -1;
    ck_r_delimiter('(');
    if (!ck_r_word("groups")) ck_reject("partizione delle componenti attesa");
    int groups = 0;
    for (ck_skip(); *ck_cursor != ')' && ck_status == CK_ACCEPTED; ck_skip()) {
        ck_r_delimiter('(');
        int component = ck_r_index(ck_r.components), negative = ck_r_index(2);
        if (ck_status != CK_ACCEPTED) return;
        CkRClause part = {0};
        for (ck_skip(); *ck_cursor != ')' && ck_status == CK_ACCEPTED; ck_skip()) {
            int at = ck_r_index(parent.count);
            if (ck_status != CK_ACCEPTED) return;
            CkRLiteral l = parent.literal[at];
            if (covered[at] || (!l.right && ck_r_component_atom(l.left))) { ck_reject("letterale ripetuto o proposizionale nella partizione"); return; }
            covered[at] = 1;
            ck_r_component_variables(l.left, groups, owner, parent.variables);
            ck_r_component_variables(l.right, groups, owner, parent.variables);
            ck_r_push(&part, l);
        }
        ck_r_delimiter(')');
        part = ck_r_normal(part);
        CkRComponent c = ck_r.component[component];
        CkRClause expected = c.key;
        CkRLiteral opposite;
        if (negative) {
            if (c.key.variables || c.key.count != 1) { ck_reject("una componente con variabili non ha un complemento proposizionale"); return; }
            opposite = ck_r_not(c.key.literal[0]); expected.literal = &opposite;
        }
        if (!part.count || !ck_r_same_clause(part, expected)) { ck_reject("il gruppo non coincide con la componente dichiarata"); return; }
        ck_r_push(&result, (CkRLiteral){ck_r_term(c.symbol, NULL), 0, negative});
        if (groups == INT_MAX) { ck_unsupported("troppe componenti nella partizione"); return; }
        groups++;
    }
    ck_r_delimiter(')');
    if (!groups) ck_reject("partizione senza componenti");
    for (int i = 0; i < parent.count && ck_status == CK_ACCEPTED; i++) {
        CkRLiteral l = parent.literal[i];
        if (!l.right && ck_r_component_atom(l.left)) ck_r_push(&result, l);
        else if (!covered[i]) ck_reject("la partizione omette un letterale");
    }
    CkRClause given = ck_r_read_clause();
    result = ck_r_normal(result);
    if (ck_status == CK_ACCEPTED && !ck_r_same_clause(result, given)) ck_reject("il risultato dello split non coincide con quello scritto");
    ck_r_add(result);
}

/* Applica una sostituzione simultanea; le variabili del secondo genitore
 * sono traslate oltre il contesto del primo, con un prefisso minimo di 64. Non si risostituiscono i termini sostituenti:
 * x->f(x) e una sostituzione finita, non un invito a una ricorsione infinita. */
static int ck_r_instance(int t, int offset, const int *sub, int count) {
    if (!t || !ck_r_visit()) return 0;
    if (t < 0) {
        long long v = -1LL - t + offset;
        if (v >= count) { ck_reject("variabile di genitore fuori limite"); return 0; }
        return sub[v] ? sub[v] : -(int)v - 1;
    }
    CkRTerm n = ck_r.term[t];
    int *args = ck_r_array((size_t)n.count, sizeof *args);
    if (n.count && !args) return 0;
    for (int i = 0; i < n.count; i++) args[i] = ck_r_instance(ck_r.argument[n.first + i], offset, sub, count);
    return ck_r_term(n.symbol, args);
}

/* Un genitore interamente istanziato, con i segni dei letterali invariati. */
static CkRClause ck_r_instances(int parent, int offset, const int *sub, int count) {
    CkRClause original = ck_r.clause[parent], c = {0};
    for (int i = 0; i < original.count && ck_status == CK_ACCEPTED; i++) {
        CkRLiteral l = original.literal[i];
        l.left = ck_r_instance(l.left, offset, sub, count);
        l.right = ck_r_instance(l.right, offset, sub, count);
        ck_r_push(&c, l);
    }
    return c;
}

/* Uguaglianza strutturale di atomi, con simmetria della sola uguaglianza. */
static int ck_r_same_atom(CkRLiteral a, CkRLiteral b) {
    return (a.left == b.left && a.right == b.right) ||
           (a.right && b.right && a.left == b.right && a.right == b.left);
}

/* Sostituisce il sotto-termine di posto preorder con replacement, solo se
 * coincide con expected e non e una variabile. cursor conta i posti visitati
 * e found distingue un posto assente da una sostituzione senza effetto. */
static int ck_r_replace(int t, int position, int *cursor, int expected, int replacement, int *found) {
    if (!ck_r_visit()) return t;
    if ((*cursor)++ == position) {
        if (t <= 0 || t != expected) ck_reject("la superposizione non coincide col sotto-termine indicato");
        else *found = 1;
        return replacement;
    }
    if (t <= 0) return t;
    const CkRTerm n = ck_r.term[t];
    int *args = ck_r_array((size_t)n.count, sizeof *args);
    if (n.count && !args) return t;
    for (int i = 0; i < n.count; i++) args[i] = ck_r_replace(ck_r.argument[n.first + i], position, cursor, expected, replacement, found);
    return ck_r_term(n.symbol, args);
}

/* Controlla un passo, senza cercare genitori o sostituzioni. I due genitori
 * sono standardizzati separatamente prima di applicare la sostituzione:
 * le loro variabili non possono essere identificate soltanto per nome. */
/* 20f: una clausola chiusa vera tra gli interi, il solo passo che fa conti. */
static void ck_a_compute(void);

static void ck_r_step(void) {
    if (ck_r_word("split")) { ck_r_split(); return; }
    if (ck_r_word("compute")) { ck_a_compute(); return; }
    int kind = ck_r_word("resolve") ? 0 : ck_r_word("reflex") ? 1 : ck_r_word("factor") ? 2 : ck_r_word("super") ? 3 : ck_r_word("equalfactor") ? 4 : -1;
    if (kind < 0) { ck_reject("regola di saturazione sconosciuta"); return; }
    int p = ck_r_index(ck_r.clauses);
    if (ck_status != CK_ACCEPTED) return;
    int lp = ck_r_index(ck_r.clause[p].count), q = p, lq = lp, flip = 0, otherflip = 0, side = 0, position = 0;
    if (ck_status != CK_ACCEPTED) return;
    if (kind == 0 || kind == 3) {
        if (kind == 3) flip = ck_r_index(2);
        q = ck_r_index(ck_r.clauses);
        if (ck_status != CK_ACCEPTED) return;
        lq = ck_r_index(ck_r.clause[q].count);
        if (kind == 3) { side = ck_r_index(2); position = ck_r_index(INT_MAX); }
    } else if (kind == 2 || kind == 4) {
        if (kind == 4) flip = ck_r_index(2);
        lq = ck_r_index(ck_r.clause[p].count);
        if (kind == 4) otherflip = ck_r_index(2);
        if (lp == lq) ck_reject("la fattorizzazione richiede due letterali distinti");
    }
    if (ck_status != CK_ACCEPTED) return;
    /* Il 64 e solo il prefisso storico dei certificati: oltre 64 nomi il
     * secondo genitore parte dopo tutti quelli del primo, senza un tetto. */
    int offset = ck_r.clause[p].variables > 64 ? ck_r.clause[p].variables : 64;
    int pair = kind == 0 || kind == 3;
    if (pair && ck_r.clause[q].variables > INT_MAX - offset) { ck_unsupported("troppi nomi nel passo"); return; }
    int count = pair ? offset + ck_r.clause[q].variables : ck_r.clause[p].variables;
    int *sub = ck_r_array((size_t)count, sizeof *sub);
    if (count && !sub) return;
    if (count) memset(sub, 0, (size_t)count * sizeof *sub);
    ck_r_delimiter('(');
    if (!ck_r_word("subst")) ck_reject("sostituzione esplicita attesa");
    for (ck_skip(); *ck_cursor != ')' && ck_status == CK_ACCEPTED; ck_skip()) {
        ck_r_delimiter('(');
        int v = ck_r_index(count);
        if (ck_status != CK_ACCEPTED) return;
        if (sub[v]) ck_reject("variabile sostituita due volte");
        sub[v] = ck_r_read_term(0, 0);
        ck_r_delimiter(')');
    }
    ck_r_delimiter(')');
    CkRClause given = ck_r_read_clause(), result = {0};
    if (ck_status != CK_ACCEPTED) return;
    CkRClause a = ck_r_instances(p, 0, sub, count), b = ck_r_instances(q, pair ? offset : 0, sub, count);
    if (ck_status != CK_ACCEPTED) return;
    CkRLiteral x = a.literal[lp], y = b.literal[lq];
    if (kind == 0) {
        if (x.negative == y.negative || !ck_r_same_atom(x, y)) ck_reject("i letterali risolti non sono complementari");
        for (int i = 0; i < a.count; i++) if (i != lp) ck_r_push(&result, a.literal[i]);
        for (int i = 0; i < b.count; i++) if (i != lq) ck_r_push(&result, b.literal[i]);
    } else if (kind == 1 || kind == 2) {
        if (kind == 1 && (!x.negative || !x.right || x.left != x.right)) ck_reject("l'ineguaglianza rimossa non e riflessiva");
        if (kind == 2 && (x.negative != y.negative || !ck_r_same_atom(x, y))) ck_reject("i letterali fattorizzati non coincidono");
        for (int i = 0; i < a.count; i++) if (i != lp) ck_r_push(&result, a.literal[i]);
    } else if (kind == 3) {
        if (x.negative || !x.right || (side && !y.right) || (!y.right && position == 0)) ck_reject("uguaglianza o posizione non ammessa nella superposizione");
        int lhs = flip ? x.right : x.left, rhs = flip ? x.left : x.right, cursor = 0, found = 0;
        int target = side ? y.right : y.left;
        target = ck_r_replace(target, position, &cursor, lhs, rhs, &found);
        if (!found) ck_reject("posizione della superposizione assente");
        if (side) y.right = target; else y.left = target;
        for (int i = 0; i < a.count; i++) if (i != lp) ck_r_push(&result, a.literal[i]);
        for (int i = 0; i < b.count; i++) ck_r_push(&result, i == lq ? y : b.literal[i]);
    } else {
        if (x.negative || y.negative || !x.right || !y.right) ck_reject("la fattorizzazione equazionale richiede uguaglianze positive");
        int xl = flip ? x.right : x.left, xr = flip ? x.left : x.right;
        int yl = otherflip ? y.right : y.left, yr = otherflip ? y.left : y.right;
        if (xl != yl) ck_reject("i membri fattorizzati non coincidono");
        for (int i = 0; i < a.count; i++) if (i != lp) ck_r_push(&result, a.literal[i]);
        ck_r_push(&result, (CkRLiteral){xr, yr, 1});
    }
    result = ck_r_normal(result);
    if (result.count != given.count) ck_reject("la clausola scritta non e il risultato del passo");
    for (int i = 0; i < result.count && ck_status == CK_ACCEPTED; i++)
        if (result.literal[i].left != given.literal[i].left || result.literal[i].right != given.literal[i].right || result.literal[i].negative != given.literal[i].negative)
            ck_reject("un letterale scritto non segue dal passo dichiarato");
    ck_r_add(result);
}

/* Condizioni assunte nei rami del certificato structure. Il vettore
 * possiede le celle; i nodi puntati appartengono all'arena del certificato.
 * L'assenza di un limite ai rami non cambia la regola di copertura 11d. */
static _Thread_local const CkNode **ck_assumed;
static _Thread_local size_t ck_assumed_capacity;

/* Libera dichiarazioni, contesti e rami a ogni ingresso/uscita del
 * verificatore. Le parti del modello sono gia liberate dai quantificatori;
 * le tabelle hanno il deposito separato liberato da ck_model_clear(). */
static void ck_structure_clear(void) {
    free(ck_sorts);ck_sorts=NULL;ck_sort_capacity=0;ck_sort_count=0;
    free(ck_sides);ck_sides=NULL;ck_sides_capacity=0;ck_sides_count=0;
    free(ck_symbols); ck_symbols = NULL; ck_symbol_capacity = 0;
    free(ck_bound); ck_bound = NULL; ck_bound_capacity = 0;
    free(ck_assumed); ck_assumed = NULL; ck_assumed_capacity = 0;
    ck_bound_count = 0;
}

/* Legge e controlla un certificato su insiemi qualsiasi, dalla riga dopo
 * l'intestazione fino a "end" compreso. kind è 0 per counterexample (11a),
 * 1 per example (11b), 2 per structure (11c), 3 per saturation (11m). */
static void ck_check_structure(int kind) {
    const CkNode *laws[CK_MAX_AXIOMS];
    const CkNode *statement = NULL;
    int cases = 0, axioms = 0;
    ck_sort_count = ck_symbol_count = ck_declared = ck_bound_count = 0;
    ck_nodes = 0;
    if (kind == 3) ck_r.started = 0;
    for (int ended = 0; !ended && ck_status == CK_ACCEPTED;) {
        const char *name;
        size_t size = (size_t)-1;
        while (isspace((unsigned char)*ck_cursor)) ck_cursor++;
        if (ck_word("end")) {
            ended = 1;
        } else if (!statement && ck_word("sort")) {
            /* Un insieme, con il numero di elementi nei soli modelli. */
            if (!ck_sorts_reserve((size_t)ck_sort_count+1)) return;
            if (!ck_name(&name) || ck_sort_of(name) >= 0) { ck_reject("certificato scritto male: sort senza nome, o due volte"); return; }
            CkSort *sort = &ck_sorts[ck_sort_count];
            sort->name = name;
            sort->kind = 0;
            sort->base = sort->target = sort->symbol = -1;
            int parts = ck_word("parts");
            if (parts || ck_word("maps")) {
                /* 11h: le parti o le applicazioni, con il loro simbolo. */
                ck_derived_sort(ck_sort_count++, parts ? 1 : 2, kind < 2);
                continue;
            }
            if (ck_word("numbers")) {
                /* 11i: i numeri scritti, con i loro nomi. */
                ck_numbers_sort(ck_sort_count++, kind < 2);
                continue;
            }
            if ((kind < 2) != ck_model_size(&size)) { ck_reject("certificato scritto male: il numero di elementi c'è nei soli modelli"); return; }
            ck_sorts[ck_sort_count++].size = size;
        } else if (!statement && ck_word("symbol")) {
            /* Un simbolo: gli insiemi degli argomenti, poi quello del valore. */
            int sort[3], count = 0;
            if (!ck_symbols_reserve((size_t)ck_symbol_count + 1)) return;
            CkSymbol *y = &ck_symbols[ck_symbol_count];
            memset(y, 0, sizeof *y);
            if (!ck_name(&y->name) || ck_symbol_of(y->name) >= 0) { ck_reject("certificato scritto male: symbol senza nome, o due volte"); return; }
            for (ck_skip(); *ck_cursor && *ck_cursor != '\n'; ck_skip()) {
                if (count == 3 || !ck_name(&name)) { ck_reject("certificato scritto male: symbol con troppi insiemi"); return; }
                sort[count++] = strcmp(name, "bool") == 0 ? CK_BOOL : ck_sort_of(name);
            }
            if (count == 0) { ck_reject("certificato scritto male: symbol senza insiemi"); return; }
            y->arity = count - 1;
            y->result = sort[count - 1];
            for (int i = 0; i < count; i++) {
                if (sort[i] < 0 || (sort[i] == CK_BOOL && i < y->arity)) { ck_reject("certificato scritto male: symbol con un insieme non dichiarato"); return; }
                if (i < y->arity) y->arg[i] = sort[i];
            }
            ck_symbol_count++;
        } else if (!statement && ck_word("statement")) {
            statement = ck_read_condition();
            ck_declared = ck_symbol_count;
            /* Solo il vecchio formato structure enumera vuoto/non vuoto
             * con maschere unsigned. Non limita i modelli ne saturation,
             * che verificano anche piu tipi. Un conteggio non rappresentabile
             * non puo diventare una copertura parziale accettata. */
            if (kind==2 && ck_sort_count>=(int)(sizeof(unsigned)*CHAR_BIT)) {
                ck_unsupported("il formato per casi supera la rappresentazione delle sue maschere; usare saturation");return;
            }
            /* Anche un conteggio rappresentabile puo richiedere miliardi
             * di contesti. La quota del calcolo finito limita il formato
             * legacy, senza accettarne un'enumerazione incompleta. */
            if (kind==2 && (1u<<ck_sort_count)>ck_eval_limit/(ck_sort_count+1)) {
                ck_unsupported("i contesti vuoto/non vuoto superano il budget del formato per casi");return;
            }
        } else if (kind < 2 && statement && ck_word("table")) {
            /* I valori di un simbolo, cella per cella. */
            int s = ck_name(&name) ? ck_symbol_of(name) : -1;
            if (s < 0 || ck_symbols[s].table) { ck_reject("table di un simbolo non dichiarato, o due volte"); return; }
            CkSymbol *y = &ck_symbols[s];
            size_t cells = 1, values = y->result == CK_BOOL ? 2 : ck_sorts[y->result].size;
            for (int i = 0; i < y->arity; i++) if (!ck_model_product(cells, ck_sorts[y->arg[i]].size, &cells)) return;
            if (!(y->table = ck_model_table(cells))) return;
            for (size_t c = 0; c < cells && ck_status == CK_ACCEPTED; c++) {
                size_t v;
                if (!ck_model_size(&v) || v >= values) { ck_reject("una tabella ha meno valori delle sue celle, o un valore fuori dal suo insieme"); return; }
                y->table[c] = v;
            }
            ck_skip();
            if (*ck_cursor && *ck_cursor != '\n') { ck_reject("una tabella ha più valori delle sue celle"); return; }
        } else if (kind >= 2 && statement && !cases && (kind != 3 || !ck_r.started) && ck_word("axiom")) {
            /* 11h. Una legge delle parti o delle applicazioni: vale solo se
             * ha la forma di una legge. */
            if (axioms == CK_MAX_AXIOMS) { ck_unsupported("troppe leggi per il verificatore"); return; }
            laws[axioms] = ck_read_condition();
            if (ck_status == CK_ACCEPTED && !ck_axiom_valid(laws[axioms])) { ck_reject("una voce axiom non è una legge delle parti o delle applicazioni"); return; }
            axioms++;
        } else if (kind == 3 && statement && !ck_r.started && ck_word("clausify")) {
            if (ck_word("forward")) ck_r_prepare_mode(statement, laws, axioms, 1);
            else ck_r_prepare(statement, laws, axioms);
        } else if (kind == 3 && ck_r.started && ck_word("component")) {
            ck_r_define_component();
        } else if (kind == 3 && ck_r.started && ck_word("complement")) {
            ck_r_complement_component();
        } else if (kind == 3 && ck_r.started && ck_word("comprehend")) {
            ck_r_comprehend();
        } else if (kind == 3 && ck_r.started && ck_word("biject")) {
            ck_r_biject();
        } else if (kind == 3 && ck_r.started && ck_word("step")) {
            ck_r_step();
        } else if (kind == 2 && statement && ck_word("case")) {
            /* Un caso nuovo: si suppongono "E falso", le leggi (11h) e A. */
            if (cases) ck_check_case();
            if (cases == INT_MAX) { ck_unsupported("memoria disponibile insufficiente per i casi"); return; }
            if (!ck_reserve((void **)&ck_assumed, &ck_assumed_capacity, (size_t)cases + 1, sizeof *ck_assumed)) return;
            CkNode *denied = ck_node(CK_NOT);
            denied->a = statement;
            ck_case_start();
            ck_suppose(denied, 0);
            for (int i = 0; i < axioms; i++) ck_suppose(laws[i], 0);
            ck_assumed[cases] = ck_read_condition();
            /* Una condizione respinta non si suppone: il suo albero può
             * nominare il simbolo 0 anche quando non ce n'è nessuno. */
            if (ck_status != CK_ACCEPTED) return;
            ck_suppose(ck_assumed[cases++], 0);
        } else if (kind == 2 && cases && ck_word("instance")) {
            ck_instance();
        } else if (kind == 2 && cases && ck_word("witness")) {
            ck_witness();
        } else if (kind == 2 && cases && ck_word("part")) {
            ck_part();
        } else if (kind == 2 && cases && ck_word("define")) {
            ck_define();
        } else {
            ck_reject("certificato scritto male: voce sconosciuta o fuori posto, o \"end\" mancante");
        }
    }
    if (ck_status != CK_ACCEPTED) return;
    if (!statement) { ck_reject("certificato incompleto: manca l'enunciato"); return; }
    if (kind == 3) {
        if (!ck_r.started || !ck_r.clauses || ck_r.clause[ck_r.clauses - 1].count)
            ck_reject("la refutazione non termina con la clausola vuota");
        return;
    }

    /* 11a, 11b: il conto sul modello. */
    if (kind < 2) {
        for (int s = 0; s < ck_symbol_count; s++)
            if (!ck_symbols[s].table) { ck_reject("certificato incompleto: un simbolo non ha la sua tabella"); return; }
        ck_tried = 0;
        int truth = ck_holds(statement, 0);
        if (ck_status == CK_ACCEPTED && truth != kind)
            ck_reject(kind ? "nel modello l'enunciato è falso: non è un esempio" : "nel modello l'enunciato è vero: non è un controesempio");
        return;
    }

    /* 11c: l'ultimo caso, poi la copertura (11d): "E falso" e nessun A
     * devono essere contraddittori. */
    if (cases) ck_check_case();
    CkNode *denied = ck_node(CK_NOT);
    denied->a = statement;
    ck_case_start();
    ck_suppose(denied, 0);
    for (int i = 0; i < axioms; i++) ck_suppose(laws[i], 0);
    for (int i = 0; i < cases; i++) {
        CkNode *other = ck_node(CK_NOT);
        other->a = ck_assumed[i];
        ck_suppose(other, 0);
    }
    if (ck_status == CK_ACCEPTED && ck_consistent(0)) ck_reject("i casi non coprono tutti i modi in cui l'enunciato potrebbe essere falso");
}

/* =============================================================================
 * 12. TABELLE DEI SEGNI
 * ============================================================================
 *
 * Gli enunciati della regola 18p di mathresearcher hanno una variabile sola,
 * che varia nei numeri reali o nei razionali, e confrontano espressioni
 * razionali con =, \neq, <, \le: "per ogni x vale C", "esiste x per cui vale
 * C", oppure "le soluzioni di C sono W". Il motore li decide con la tabella
 * dei segni, e il certificato è la tabella:
 *
 *     certificate signs
 *     variable x
 *     domain reals
 *     condition (<= 0 (/ (- x 2) (+ x 3)))
 *     claim solve
 *     solution (or (< x -3) (<= 2 x))
 *     factor (- x 2)
 *     factor (+ x 3)
 *     interval -5 true
 *     point -3 false
 *     interval 0 false
 *     point 2 true
 *     interval 3 true
 *     end
 *
 * Le voci, in quest'ordine:
 *
 *   variable   la variabile, una lettera;
 *   domain     reals oppure rationals: dove varia;
 *   condition  la condizione C: and, or, implies, iff e not di confronti
 *              (= a b), (neq a b), (< a b), (<= a b), i cui membri sono
 *              fatti di interi, della variabile, di + - * /, di neg, di
 *              potenze (^ a k) con k un intero scritto e di (abs a);
 *   claim      forall true, forall false, exists true, exists false, oppure
 *              solve con la voce solution: le soluzioni scritte W, cioè
 *              confronti della variabile con un numero, che può contenere la
 *              radice quadrata di un intero, (sqrt 2); oppure all (ogni
 *              numero) o none (nessuno);
 *   factor     un polinomio nella variabile, quanti se ne vuole;
 *   le righe   da sinistra: "interval s v" è un intervallo aperto, e s un
 *              suo razionale; "point r v" è il razionale r; "root k a b v" è
 *              l'unica radice del fattore numero k (da 1) tra i razionali a e
 *              b. v è true o false: la verità di C dichiarata nella riga.
 *              Intervalli e punti si alternano, e la tabella comincia e
 *              finisce con un intervallo.
 *
 * IL TEOREMA. Un confronto vale in x solo se i suoi due membri sono definiti
 * in x, cioè se nessuna divisione, nel loro calcolo, ha il divisore nullo
 * (una potenza con esponente negativo è una divisione; x^0 vale 1). Sia D
 * l'insieme dei numeri reali, o quello dei razionali. Se il certificato è
 * accettato:
 *
 *   - forall true:  per ogni x in D vale C(x);
 *   - forall false: esiste un x in D in cui C(x) non vale;
 *   - exists true:  esiste un x in D in cui vale C(x);
 *   - exists false: per nessun x in D vale C(x);
 *   - solve, con D i numeri reali: per ogni numero reale x, C(x) vale se e
 *     solo se vale W(x). W descrive esattamente le soluzioni di C.
 *
 * COME LO SI CONTROLLA. È il ragionamento della tabella dei segni: la verità
 * di C in x dipende solo dai segni in x di certi polinomi, un polinomio
 * cambia segno solo passando per una sua radice (teorema degli zeri), e
 * quindi tra due radici consecutive la verità non cambia: basta guardarla in
 * un punto di ogni intervallo e in ogni radice. Il motore ha trovato le
 * radici; qui si controlla che non ne manchi nessuna, e si ricalcola la
 * verità di ogni riga. Nessuna ricerca: divisioni, catene di Sturm e conti
 * esatti.
 *
 *   12a. Polinomi in una variabile e catene di Sturm, che contano le radici
 *        reali tra due numeri.
 *   12b. I fattori: il segno di un polinomio in una radice irrazionale si
 *        ricava dividendolo per i fattori; e si controlla che ogni sua
 *        radice sia un punto della tabella.
 *   12c. La condizione, calcolata in due modi che non hanno nulla in comune:
 *        con un razionale al posto della variabile, e come frazione di
 *        polinomi.
 *   12d. I polinomi da cui dipende la verità di C, ricavati da capo dalla
 *        condizione, hanno tutte le radici reali tra i punti della tabella:
 *        allora la verità è costante tra due punti consecutivi.
 *   12e. Le righe: ogni riga root isola una radice del suo fattore e nessuna
 *        degli altri; ogni campione sta nel suo intervallo; nessuna radice di
 *        un fattore manca. La verità di C in ogni riga, che deve essere
 *        quella dichiarata.
 *   12f. Nei razionali le righe root non contano: si controlla che le loro
 *        radici non siano razionali.
 *   12g. Le soluzioni scritte: ogni loro estremo è un punto della tabella, e
 *        in ogni riga W ha la verità di C.
 *   12h. La lettura del certificato e il verdetto, che segue dalle righe.
 */

/* 12a. POLINOMI IN UNA VARIABILE E CATENE DI STURM */

/* Un polinomio nella variabile della tabella, a coefficienti razionali,
 * scritto per gradi: c[0] + c[1] x + ... + c[degree] x^degree. Serve dove i
 * polinomi dei capitoli 4 e 5, elenchi di termini, sarebbero scomodi: la
 * divisione con resto e il valore in un numero. Invariante: c[degree] non è
 * zero; il polinomio nullo ha degree -1. */
typedef struct {
    int degree;
    CkNum c[CK_MAX_DEGREE + 1];
} CkUni;

/* Ritorna il segno del razionale a: -1, 0 o 1. */
static int ck_num_sign(CkNum a) { return (a.num > 0) - (a.num < 0); }

/* Ritorna il segno di a - b. */
static int ck_num_cmp(CkNum a, CkNum b) { return ck_num_sign(ck_num_add(a, ck_num_neg(b))); }

/* Ristabilisce l'invariante di p, dopo un conto che può averne annullato i
 * coefficienti più alti. */
static void ck_uni_trim(CkUni *p) {
    while (p->degree >= 0 && p->c[p->degree].num == 0) p->degree--;
}

/* Mette in *out il polinomio p, che contiene al più l'indeterminata 0, la
 * variabile della tabella (12c). Un grado oltre CK_MAX_DEGREE rende il
 * certificato non controllabile. */
static void ck_uni_of(CkPoly p, CkUni *out) {
    out->degree = -1;
    for (int i = 0; i < p.count; i++) {
        int e = p.term[i].e[0];
        if (e > CK_MAX_DEGREE) { ck_unsupported("polinomio di grado troppo alto per il verificatore"); out->degree = -1; return; }
        while (out->degree < e) out->c[++out->degree] = ck_num_int(0);
        out->c[e] = p.term[i].coef;
    }
    ck_uni_trim(out);
}

/* Ritorna il valore di p nel razionale x (schema di Horner). */
static CkNum ck_uni_at(const CkUni *p, CkNum x) {
    CkNum value = ck_num_int(0);
    for (int i = p->degree; i >= 0; i--) value = ck_num_add(ck_num_mul(value, x), p->c[i]);
    return value;
}

/* Divide a per b, che non è nullo: al ritorno *a è il resto, di grado minore
 * di quello di b, e *q, se q non è NULL, il quoziente. È la divisione di
 * scuola: a ogni passo si toglie ad a il multiplo di b che ne annulla il
 * termine più alto. */
static void ck_uni_divide(CkUni *a, const CkUni *b, CkUni *q) {
    if (q) {
        q->degree = a->degree >= b->degree ? a->degree - b->degree : -1;
        for (int i = 0; i <= q->degree; i++) q->c[i] = ck_num_int(0);
    }

    /* Dopo un errore i coefficienti non contano, e il primo di b può essere
     * zero: non lo si inverte. */
    if (ck_status != CK_ACCEPTED) return;
    CkNum lead = ck_num_inv(b->c[b->degree]);
    while (a->degree >= b->degree && ck_status == CK_ACCEPTED) {
        int shift = a->degree - b->degree;
        CkNum factor = ck_num_mul(a->c[a->degree], lead);
        if (q) q->c[shift] = factor;
        for (int i = 0; i < b->degree; i++) a->c[i + shift] = ck_num_add(a->c[i + shift], ck_num_neg(ck_num_mul(factor, b->c[i])));

        /* Il termine più alto si annulla per costruzione: lo si azzera senza
         * conto, così il ciclo finisce anche dopo un errore. */
        a->c[a->degree] = ck_num_int(0);
        ck_uni_trim(a);
    }
}

/* Moltiplica p, che non è nullo, per il razionale positivo che ne fa un
 * polinomio a coefficienti interi senza divisori comuni: radici e segni
 * restano quelli, e i numeri di una catena di Sturm restano piccoli. */
static void ck_uni_primitive(CkUni *p) {
    __int128 top = 0, bottom = 1;
    if (ck_status != CK_ACCEPTED) return;
    for (int i = 0; i <= p->degree; i++) {
        top = ck_gcd(top, p->c[i].num);
        if (__builtin_mul_overflow(bottom, p->c[i].den / ck_gcd(bottom, p->c[i].den), &bottom)) {
            ck_unsupported("numeri troppo grandi per il verificatore");
            return;
        }
    }
    if (top == 0) return;
    CkNum scale = ck_num_make(bottom, top);
    for (int i = 0; i <= p->degree; i++) p->c[i] = ck_num_mul(p->c[i], scale);
}

/* Ritorna il massimo comun divisore di a e b, che non sono nulli, a meno di
 * un numero diverso da zero: algoritmo di Euclide, mcd(a, b) = mcd(b, resto
 * di a diviso b). */
static CkUni ck_uni_gcd(CkUni a, CkUni b) {
    while (b.degree >= 0 && ck_status == CK_ACCEPTED) {
        ck_uni_divide(&a, &b, NULL);
        CkUni rest = a;
        a = b;
        b = rest;
        if (b.degree >= 0) ck_uni_primitive(&b);
    }
    return a;
}

/* La catena di Sturm dell'ultimo polinomio passato a ck_roots(). */
static _Thread_local CkUni ck_chain[CK_MAX_DEGREE + 2];
static _Thread_local int ck_chain_length;

/* Ritorna quante radici reali distinte ha p, che non è nullo, tra low e
 * high, che non devono essere sue radici; NULL al posto di low o di high
 * vuol dire meno o più infinito.
 *
 * Teorema di Sturm. Siano p_0 = p, p_1 = p' e p_{i+1} = -(resto della
 * divisione di p_{i-1} per p_i), fino all'ultimo p_m non nullo, che è il
 * massimo comun divisore di p e p' (algoritmo di Euclide). Detto V(t) il
 * numero di cambi di segno della successione p_0(t), ..., p_m(t), saltando
 * gli zeri, se a < b non sono radici di p allora p ha tra a e b esattamente
 * V(a) - V(b) radici reali distinte. Per p senza radici multiple (p_m
 * costante) è la forma classica: V cambia solo dove si annulla un p_i;
 * attraversando una radice di p scende di uno, perché subito prima p e p'
 * hanno segni opposti e subito dopo lo stesso; attraversando una radice di
 * un p_i intermedio non cambia, perché lì p_{i-1} = -p_{i+1}, di segni
 * opposti, e p_{i-1}, p_{i+1} non si annullano. Con radici multiple ogni p_i
 * è un multiplo di p_m, e dividere tutta la successione per p_m non cambia i
 * cambi di segno dove p_m non è zero: si ottiene la successione di p / p_m,
 * che ha le stesse radici di p, ognuna una volta. p_m divide p, quindi non si
 * annulla in a né in b. (Vedi Basu, Pollack, Roy, Algorithms in Real
 * Algebraic Geometry, teorema 2.50.)
 *
 * All'infinito ogni p_i ha il segno del suo termine di grado più alto: a più
 * infinito quello del coefficiente, a meno infinito lo stesso cambiato di
 * segno se il grado è dispari. Moltiplicare i p_i per numeri positivi, come
 * fa ck_uni_primitive(), non cambia i segni: il resto di alpha A diviso
 * beta B, con alpha e beta positivi, è alpha volte quello di A diviso B. */
static int ck_roots(const CkUni *p, const CkNum *low, const CkNum *high) {
    /* La catena: p, p', poi i resti cambiati di segno. */
    ck_chain[0] = *p;
    ck_uni_primitive(&ck_chain[0]);
    ck_chain[1].degree = p->degree - 1;
    for (int i = 1; i <= p->degree; i++) ck_chain[1].c[i - 1] = ck_num_mul(ck_chain[0].c[i], ck_num_int(i));
    ck_chain_length = p->degree > 0 ? 2 : 1;
    while (ck_chain_length > 1 && ck_status == CK_ACCEPTED) {
        CkUni *last = &ck_chain[ck_chain_length - 1], rest = ck_chain[ck_chain_length - 2];
        ck_uni_primitive(last);
        ck_uni_divide(&rest, last, NULL);
        if (rest.degree < 0) break;
        for (int i = 0; i <= rest.degree; i++) rest.c[i] = ck_num_neg(rest.c[i]);
        ck_chain[ck_chain_length++] = rest;
    }

    /* V(low) - V(high). */
    int changes[2] = {0, 0};
    for (int end = 0; end < 2; end++) {
        const CkNum *t = end ? high : low;
        for (int i = 0, last = 0; i < ck_chain_length; i++) {
            const CkUni *q = &ck_chain[i];
            int sign = t ? ck_num_sign(ck_uni_at(q, *t)) : ck_num_sign(q->c[q->degree]) * (!end && q->degree % 2 ? -1 : 1);
            if (sign && last && sign != last) changes[end]++;
            if (sign) last = sign;
        }
    }
    return changes[0] - changes[1];
}

/* 12b. I FATTORI
 *
 * Nelle righe dei punti della tabella si conoscono i segni dei fattori, e
 * ogni radice reale di un fattore è uno di quei punti (12e). Di ogni
 * polinomio p da cui dipende la verità della condizione servono due cose:
 * che anche le sue radici reali siano tutte punti della tabella, e il suo
 * segno in una radice irrazionale, dove non lo si può calcolare con i
 * numeri. Si divide p per un fattore alla volta, finché la divisione è
 * esatta: p = c f_1^e_1 ... f_m^e_m R, con c un numero e R un polinomio che
 * nessun fattore divide (spesso un numero anche lui). Non serve che sia la
 * scomposizione migliore: ogni passo è un'uguaglianza vera.
 *
 *   - Le radici di p sono quelle dei fattori con e_i > 0, che sono punti, e
 *     quelle di R. Di R si contano le radici reali distinte (Sturm), e
 *     devono essere tante quante le righe dei punti in cui R si annulla:
 *     allora sono tutte punti.
 *   - Il segno di p in un punto è quello di c, per quelli dei fattori
 *     elevati ai loro esponenti, per quello di R.
 *   - Se R si annulla nella radice rho di una riga root, del fattore f tra
 *     a e b, lo dice il massimo comun divisore g di R e f: le radici di g
 *     sono radici di f, che tra a e b ne ha una sola, rho; quindi R(rho) = 0
 *     esattamente quando g ha una radice tra a e b (Sturm; g non si annulla
 *     in a né in b, perché f non lo fa). Se R(rho) non è zero, R ha in rho
 *     il segno che ha in a: le sue radici sono punti della tabella, e tra a
 *     e b l'unico punto è rho.
 *
 * Il motore dà come fattori gli elementi della sua base (18p-4 di main.c),
 * che non hanno radici in comune; un polinomio della condizione può
 * contenerne i fattori irriducibili con esponenti diversi, come (x^2 + 1)^2
 * (x^4 - x^3 + x^2 - x + 1) con il fattore (x^2 + 1)(x^4 - x^3 + x^2 - x + 1):
 * è il caso di R. */

/* I fattori del certificato in corso, nell'ordine delle voci factor. */
static _Thread_local CkUni ck_factor[CK_MAX_FACTORS];
static _Thread_local int ck_factor_count;

/* I tre tipi di riga di una tabella. */
typedef enum { CK_INTERVAL, CK_POINT, CK_ROOT } CkRowKind;

/* Una riga della tabella: un intervallo aperto tra due punti consecutivi, o
 * un punto. value è il campione dell'intervallo, il razionale di un punto,
 * l'estremo inferiore dell'intervallo che isola una radice; high ne è
 * l'estremo superiore, e factor il fattore che vi si annulla (da 0). claimed
 * è la verità di C dichiarata nella riga, 1 o 0. */
typedef struct {
    CkRowKind kind;
    CkNum value, high;
    int factor;
    int claimed;
} CkRow;

/* Le righe del certificato in corso; nelle righe dei punti, il segno di ogni
 * fattore (12e). */
static _Thread_local CkRow ck_rows[2 * CK_MAX_POINTS + 1];
static _Thread_local int ck_row_count;
static _Thread_local signed char ck_row_sign[2 * CK_MAX_POINTS + 1][CK_MAX_FACTORS];

/* Ritorna 1 se il polinomio r, non nullo, si annulla nella radice della
 * riga row, una riga root: se il massimo comun divisore di r e del fattore
 * della riga ha una radice tra i suoi estremi (vedi in testa a 12b). */
static int ck_vanishes(const CkUni *r, int row) {
    const CkRow *at = &ck_rows[row];
    CkUni g = ck_uni_gcd(*r, ck_factor[at->factor]);
    return g.degree > 0 && ck_roots(&g, &at->value, &at->high) == 1;
}

/* Ritorna il segno nella riga row, una riga root, del polinomio p
 * nell'indeterminata 0, come spiegato in testa a 12b. Con row negativo
 * controlla invece che ogni radice reale di p sia un punto della tabella, e
 * se non lo è il certificato è sbagliato: alla tabella manca un punto in cui
 * la condizione può cambiare verità. */
static int ck_sign_in_row(CkPoly p, int row) {
    CkUni rest, quotient, left;
    int sign = 1, declared = 0;
    ck_uni_of(p, &rest);
    if (rest.degree < 0 || ck_status != CK_ACCEPTED) return 0;

    /* p = c f_1^e_1 ... f_m^e_m R: i fattori, e il loro segno. */
    for (int i = 0; i < ck_factor_count && rest.degree > 0 && ck_status == CK_ACCEPTED; i++)
        while (rest.degree >= ck_factor[i].degree) {
            left = rest;
            ck_uni_divide(&left, &ck_factor[i], &quotient);
            if (left.degree >= 0 || ck_status != CK_ACCEPTED) break;
            rest = quotient;
            if (row >= 0) sign *= ck_row_sign[row][i];
        }
    if (rest.degree == 0 || ck_status != CK_ACCEPTED) return sign * ck_num_sign(rest.c[0]);

    /* R: nella riga, o le sue radici. */
    if (row >= 0) return ck_vanishes(&rest, row) ? 0 : sign * ck_num_sign(ck_uni_at(&rest, ck_rows[row].value));
    for (int j = 1; j < ck_row_count && ck_status == CK_ACCEPTED; j += 2)
        declared += ck_rows[j].kind == CK_POINT ? ck_uni_at(&rest, ck_rows[j].value).num == 0 : ck_vanishes(&rest, j);
    if (ck_roots(&rest, NULL, NULL) != declared && ck_status == CK_ACCEPTED)
        ck_reject("un polinomio della condizione ha una radice che non è un punto della tabella");
    return 0;
}

/* 12c. LA CONDIZIONE, CALCOLATA IN DUE MODI
 *
 * Il primo sostituisce alla variabile un razionale e fa i conti con i
 * numeri: dà la verità in quel punto senza nessun polinomio. Il secondo
 * calcola i membri di un confronto come frazioni di polinomi nella variabile,
 * che è l'indeterminata 0 dei capitoli 4 e 5, con i valori assoluti sciolti
 * secondo una scelta dei segni, e annota i divisori incontrati: serve dove
 * la variabile è una radice irrazionale, e a sapere da quali polinomi
 * dipende la verità (12d). */

/* La variabile della tabella in corso. */
static _Thread_local char ck_x;

/* Il confronto in corso: i suoi valori assoluti, i più interni per primi
 * (ck_collect_abs()); i numeratori dei divisori annotati calcolandolo come
 * frazione; ck_nowhere è 1 se si è diviso per la frazione nulla, e allora,
 * con quella scelta dei segni, il confronto non ha valore in nessun punto. */
static _Thread_local const CkNode *ck_abs[CK_MAX_ABS];
static _Thread_local int ck_abs_count;
static _Thread_local CkPoly ck_seen[CK_MAX_SEEN];
static _Thread_local int ck_seen_count, ck_nowhere;

/* Mette in *k l'esponente e di una potenza, se è un intero scritto: k
 * oppure (neg k). Altrimenti ritorna 0. */
static int ck_exponent(const CkNode *e, long long *k) {
    if (e->kind == CK_NUMBER) { *k = e->value; return 1; }
    if (e->kind == CK_NEG && e->a->kind == CK_NUMBER) { *k = -e->a->value; return 1; }
    return 0;
}

/* Ritorna 1 se node è un membro di un confronto della condizione (surd = 0):
 * interi, la variabile, + - * /, neg, potenze a esponente intero scritto e
 * valori assoluti. Con surd = 1 è invece un numero delle soluzioni scritte:
 * senza la variabile e senza valori assoluti, ma con la radice quadrata di
 * un intero scritto. */
static int ck_expression_ok(const CkNode *node, int surd) {
    long long k;
    switch (node->kind) {
    case CK_NUMBER: return 1;
    case CK_LETTER: return !surd && node->name == ck_x;
    case CK_NEG:    return ck_expression_ok(node->a, surd);
    case CK_ABS:    return !surd && ck_expression_ok(node->a, surd);
    case CK_SQRT:   return surd && node->a->kind == CK_NUMBER;
    case CK_ADD: case CK_SUB: case CK_MUL: case CK_DIV:
        return ck_expression_ok(node->a, surd) && ck_expression_ok(node->b, surd);
    case CK_POW:
        return ck_exponent(node->b, &k) && k <= CK_MAX_POWER && k >= -CK_MAX_POWER && ck_expression_ok(node->a, surd);
    default:        return 0;
    }
}

/* Ritorna 1 se c è una condizione: and, or, implies, iff, not di confronti.
 * Con written = 1 sono le soluzioni scritte, e ogni confronto ha da una
 * parte la variabile e dall'altra un numero (ck_expression_ok() con surd =
 * 1). */
static int ck_condition_ok(const CkNode *c, int written) {
    switch (c->kind) {
    case CK_AND: case CK_OR: case CK_IMPLIES: case CK_IFF:
        return ck_condition_ok(c->a, written) && ck_condition_ok(c->b, written);
    case CK_NOT:
        return ck_condition_ok(c->a, written);
    case CK_EQ: case CK_NEQ: case CK_LESS: case CK_LESS_EQ:
        if (!written) return ck_expression_ok(c->a, 0) && ck_expression_ok(c->b, 0);
        return (c->a->kind == CK_LETTER && c->a->name == ck_x && ck_expression_ok(c->b, 1)) ||
               (c->b->kind == CK_LETTER && c->b->name == ck_x && ck_expression_ok(c->a, 1));
    default:
        return 0;
    }
}

/* Ritorna 1 se un confronto di tipo kind vale quando la differenza dei suoi
 * membri ha il segno side. */
static int ck_compared(CkKind kind, int side) {
    return kind == CK_EQ ? side == 0 : kind == CK_NEQ ? side != 0 : kind == CK_LESS ? side < 0 : side <= 0;
}

/* Ritorna il valore dell'espressione node, che ck_expression_ok() ha
 * accettato con surd = 0, quando la variabile vale x; mette 0 in *defined
 * se una divisione ha il divisore nullo, e allora il valore non conta. */
static CkNum ck_value_at(const CkNode *node, CkNum x, int *defined) {
    CkNum a, b;
    long long k = 0;
    if (ck_status != CK_ACCEPTED) return ck_num_int(0);
    switch (node->kind) {
    case CK_NUMBER: return ck_num_int(node->value);
    case CK_LETTER: return x;
    case CK_NEG:    return ck_num_neg(ck_value_at(node->a, x, defined));
    case CK_ABS:    a = ck_value_at(node->a, x, defined); return a.num < 0 ? ck_num_neg(a) : a;
    case CK_ADD: case CK_SUB:
        a = ck_value_at(node->a, x, defined);
        b = ck_value_at(node->b, x, defined);
        return ck_num_add(a, node->kind == CK_SUB ? ck_num_neg(b) : b);
    case CK_MUL:
        a = ck_value_at(node->a, x, defined);
        return ck_num_mul(a, ck_value_at(node->b, x, defined));
    case CK_DIV:
        a = ck_value_at(node->a, x, defined);
        b = ck_value_at(node->b, x, defined);
        if (b.num == 0) { *defined = 0; return b; }
        return ck_num_mul(a, ck_num_inv(b));
    default:
        /* Una potenza: un esponente negativo è una divisione. */
        a = ck_value_at(node->a, x, defined);
        ck_exponent(node->b, &k);
        if (k < 0 && a.num == 0) { *defined = 0; return a; }
        if (k < 0) { a = ck_num_inv(a); k = -k; }
        for (b = ck_num_int(1); k > 0 && ck_status == CK_ACCEPTED; k--) b = ck_num_mul(b, a);
        return b;
    }
}

/* Mette in ck_abs[] i valori assoluti dell'espressione node, i più interni
 * per primi, una volta ciascuno: due scritti allo stesso modo hanno lo
 * stesso argomento, quindi lo stesso valore. Così l'argomento del valore
 * assoluto numero i contiene solo valori assoluti di numero minore. */
static void ck_collect_abs(const CkNode *node) {
    if (!node) return;
    ck_collect_abs(node->a);
    ck_collect_abs(node->b);
    if (node->kind != CK_ABS) return;
    for (int i = 0; i < ck_abs_count; i++)
        if (ck_same(ck_abs[i], node)) return;
    if (ck_abs_count == CK_MAX_ABS) { ck_unsupported("troppi valori assoluti in un confronto per il verificatore"); return; }
    ck_abs[ck_abs_count++] = node;
}

/* Ritorna a / b, annotando il numeratore di b tra i divisori; se b è la
 * frazione nulla annota invece che il confronto non ha valore. */
static CkRat ck_divide(CkRat a, CkRat b) {
    if (b.num.count == 0) { ck_nowhere = 1; return a; }
    if (ck_seen_count == CK_MAX_SEEN) { ck_unsupported("condizione troppo complessa per il verificatore"); return a; }
    ck_seen[ck_seen_count++] = b.num;
    return (CkRat){ck_poly_mul(a.num, b.den), ck_poly_mul(a.den, b.num)};
}

/* Ritorna il valore di node, che ck_expression_ok() ha accettato con surd =
 * 0, come frazione di polinomi nella variabile: il valore assoluto numero i
 * di ck_abs[] vale il suo argomento, oppure, se il bit i di pattern è 1, il
 * suo argomento cambiato di segno. Le frazioni non si semplificano: il
 * denominatore è un prodotto di numeratori di divisori annotati.
 *
 * Che cosa vale questo conto in un numero x0. Si supponga che pattern sia la
 * scelta giusta in x0: il bit i è 1 se l'argomento del valore assoluto i è
 * negativo in x0. Allora l'espressione è definita in x0 se e solo se non si
 * è annotata la frazione nulla e nessun divisore annotato si annulla in x0,
 * e il suo valore è num(x0) / den(x0), con den(x0) diverso da zero. Per
 * induzione sull'albero: mettere x0 al posto della variabile rispetta somme
 * e prodotti, quindi una somma o un prodotto di frazioni vale in x0 ciò che
 * vale il conto con i numeri; il denominatore è un prodotto di divisori, che
 * non si annullano; in a / b, con a e b definiti, b vale num_b(x0) /
 * den_b(x0), che è zero esattamente quando lo è num_b(x0), il divisore
 * annotato, e se num_b è il polinomio nullo b vale zero dovunque sia
 * definito; |u| vale u o -u secondo il segno di u, cioè secondo pattern. */
static CkRat ck_fraction(const CkNode *node, unsigned pattern) {
    CkRat a, result;
    long long k = 0;
    int i = 0;
    if (ck_status != CK_ACCEPTED) return ck_rat_int(0);
    switch (node->kind) {
    case CK_NUMBER: return ck_rat_int(node->value);
    case CK_LETTER: return ck_rat_poly(ck_poly_variable(0));
    case CK_NEG:    return ck_rat_add(ck_rat_int(0), ck_fraction(node->a, pattern), 1);
    case CK_ADD: case CK_SUB:
        a = ck_fraction(node->a, pattern);
        return ck_rat_add(a, ck_fraction(node->b, pattern), node->kind == CK_SUB);
    case CK_MUL:
        a = ck_fraction(node->a, pattern);
        return ck_rat_mul(a, ck_fraction(node->b, pattern));
    case CK_DIV:
        a = ck_fraction(node->a, pattern);
        return ck_divide(a, ck_fraction(node->b, pattern));
    case CK_ABS:
        while (i < ck_abs_count - 1 && !ck_same(ck_abs[i], node)) i++;
        a = ck_fraction(node->a, pattern);
        return pattern >> i & 1 ? ck_rat_add(ck_rat_int(0), a, 1) : a;
    default:
        /* Una potenza: con esponente negativo, la potenza di 1 / base. */
        a = ck_fraction(node->a, pattern);
        ck_exponent(node->b, &k);
        if (k < 0) { a = ck_divide(ck_rat_int(1), a); k = -k; }
        for (result = ck_rat_int(1); k > 0 && ck_status == CK_ACCEPTED; k--) result = ck_rat_mul(result, a);
        return result;
    }
}

/* 12d. Controlla che ogni radice reale di ogni polinomio da cui dipende la
 * verità della condizione c sia un punto della tabella (ck_sign_in_row()).
 * I polinomi sono, per ogni confronto e per ogni scelta dei segni dei suoi
 * valori assoluti: numeratore e denominatore di ogni argomento di un valore
 * assoluto, ogni divisore, numeratore e denominatore della differenza dei
 * membri. Dove il conto ha diviso per la frazione nulla (ck_fraction())
 * quel pezzo non ha valore in nessun punto, e i suoi polinomi non contano.
 *
 * Perché basta a dire che la verità di c non cambia su un intervallo aperto
 * I tra due punti consecutivi della tabella. Nessuno di quei polinomi si
 * annulla in I, quindi ognuno vi ha un segno costante: zero se è il
 * polinomio nullo, altrimenti sempre lo stesso, perché un polinomio cambia
 * segno solo passando per una radice. Si fissi un confronto, con i valori assoluti |u_1|,
 * ..., |u_k| dal più interno. Per induzione su i: se le scelte giuste per
 * u_1, ..., u_{i-1} sono costanti in I, u_i è in I una frazione fissa N_i /
 * D_i di polinomi di segno costante, quindi anche la scelta giusta per u_i
 * lo è (dove u_i non ha valore non ce l'ha nemmeno il confronto, e la scelta
 * non conta). Con la scelta giusta, costante, il confronto in I è definito
 * o no a seconda dei segni dei divisori, costanti, e la differenza dei
 * membri ha il segno del numeratore per quello del denominatore, costanti:
 * la verità del confronto è costante, e con lei quella di c. */
static void ck_cover(const CkNode *c) {
    if (c->kind == CK_AND || c->kind == CK_OR || c->kind == CK_IMPLIES || c->kind == CK_IFF || c->kind == CK_NOT) {
        ck_cover(c->a);
        if (c->b) ck_cover(c->b);
        return;
    }
    ck_abs_count = 0;
    ck_collect_abs(c->a);
    ck_collect_abs(c->b);
    for (unsigned pattern = 0; pattern < 1u << ck_abs_count && ck_status == CK_ACCEPTED; pattern++) {
        /* Ciò che si calcola qui non serve più dopo: la memoria si rende. */
        size_t mark = ck_used;
        for (int i = 0; i < ck_abs_count && ck_status == CK_ACCEPTED; i++) {
            ck_seen_count = ck_nowhere = 0;
            CkRat argument = ck_fraction(ck_abs[i]->a, pattern);
            if (ck_nowhere) continue;
            ck_sign_in_row(argument.num, -1);
            ck_sign_in_row(argument.den, -1);
        }
        ck_seen_count = ck_nowhere = 0;
        CkRat gap = ck_rat_add(ck_fraction(c->a, pattern), ck_fraction(c->b, pattern), 1);
        if (!ck_nowhere) {
            ck_sign_in_row(gap.num, -1);
            ck_sign_in_row(gap.den, -1);
            for (int i = 0; i < ck_seen_count; i++) ck_sign_in_row(ck_seen[i], -1);
        }
        ck_used = mark;
    }
}

/* 12e. LE RIGHE */

/* Ritorna 1 se la condizione c vale nella riga row.
 *
 * In un razionale, il campione di un intervallo o un punto, la si calcola
 * con i numeri (ck_value_at()). In una riga root la variabile è una radice
 * irrazionale, e si usano i segni dei fattori (ck_sign_in_row()): prima la
 * scelta dei segni dei valori assoluti, dal più interno, dal segno del loro
 * argomento; poi, con quella scelta, che è la giusta, il confronto è
 * definito se nessun divisore si annulla, e la differenza dei membri ha il
 * segno del suo numeratore per quello del suo denominatore (il perché è in
 * testa a ck_fraction()). */
static int ck_row_truth(const CkNode *c, int row) {
    const CkRow *r = &ck_rows[row];
    switch (c->kind) {
    case CK_AND:     return ck_row_truth(c->a, row) && ck_row_truth(c->b, row);
    case CK_OR:      return ck_row_truth(c->a, row) || ck_row_truth(c->b, row);
    case CK_IMPLIES: return !ck_row_truth(c->a, row) || ck_row_truth(c->b, row);
    case CK_IFF:     return ck_row_truth(c->a, row) == ck_row_truth(c->b, row);
    case CK_NOT:     return !ck_row_truth(c->a, row);
    default:         break;
    }

    /* Un razionale: il conto con i numeri. */
    if (r->kind != CK_ROOT) {
        int defined = 1;
        CkNum left = ck_value_at(c->a, r->value, &defined), right = ck_value_at(c->b, r->value, &defined);
        return defined && ck_compared(c->kind, ck_num_cmp(left, right));
    }

    /* Una radice: la scelta dei segni dei valori assoluti, poi il
     * confronto. */
    size_t mark = ck_used;
    unsigned pattern = 0;
    ck_abs_count = 0;
    ck_collect_abs(c->a);
    ck_collect_abs(c->b);
    for (int i = 0; i < ck_abs_count && ck_status == CK_ACCEPTED; i++) {
        ck_seen_count = ck_nowhere = 0;
        CkRat argument = ck_fraction(ck_abs[i]->a, pattern);
        if (!ck_nowhere && ck_sign_in_row(argument.num, row) * ck_sign_in_row(argument.den, row) < 0) pattern |= 1u << i;
    }
    ck_seen_count = ck_nowhere = 0;
    CkRat gap = ck_rat_add(ck_fraction(c->a, pattern), ck_fraction(c->b, pattern), 1);
    int defined = !ck_nowhere, side = 0;
    for (int i = 0; i < ck_seen_count && defined; i++)
        if (ck_sign_in_row(ck_seen[i], row) == 0) defined = 0;
    if (defined) side = ck_sign_in_row(gap.num, row) * ck_sign_in_row(gap.den, row);
    ck_used = mark;
    return defined && ck_compared(c->kind, side);
}

/* Controlla le righe appena lette e mette in ck_row_sign[] i segni dei
 * fattori nelle righe dei punti:
 *
 *   - una riga root contiene una sola radice del suo fattore, e nessuna
 *     degli altri, e i suoi estremi non sono radici di nessun fattore (Sturm,
 *     ck_roots()): allora il suo fattore vi si annulla, e ogni altro ha lì il
 *     segno che ha nell'estremo inferiore, perché tra i due estremi non
 *     cambia segno;
 *   - in una riga point i segni si calcolano con i numeri;
 *   - ogni campione sta tra i punti che lo chiudono: gli intervalli delle
 *     righe sono in ordine, e non si toccano;
 *   - nessuna radice manca: ogni fattore ha, tra i reali, tante radici
 *     distinte (Sturm, da meno a più infinito) quante sono le righe dei
 *     punti in cui si annulla. Quelle righe sono numeri diversi, ognuno una
 *     sua radice: se sono tante quante le radici, sono tutte. */
static void ck_check_rows(void) {
    /* I punti. */
    for (int row = 1; row < ck_row_count && ck_status == CK_ACCEPTED; row += 2) {
        const CkRow *r = &ck_rows[row];
        if (r->kind == CK_ROOT && ck_num_cmp(r->value, r->high) >= 0) { ck_reject("l'intervallo di una radice ha gli estremi in ordine sbagliato"); return; }
        for (int i = 0; i < ck_factor_count && ck_status == CK_ACCEPTED; i++) {
            const CkUni *f = &ck_factor[i];
            int low = ck_num_sign(ck_uni_at(f, r->value)), wanted = i == r->factor;
            ck_row_sign[row][i] = (signed char)low;
            if (r->kind == CK_POINT) continue;
            if (low == 0 || ck_num_sign(ck_uni_at(f, r->high)) == 0 || ck_roots(f, &r->value, &r->high) != wanted) {
                ck_reject(wanted ? "l'intervallo di una radice non contiene una sola radice del suo fattore"
                                 : "l'intervallo di una radice contiene una radice di un altro fattore");
                return;
            }
            if (wanted) ck_row_sign[row][i] = 0;
        }
    }

    /* L'ordine: ogni campione sta tra i punti vicini. */
    for (int row = 0; row < ck_row_count && ck_status == CK_ACCEPTED; row += 2) {
        const CkRow *r = &ck_rows[row], *before = row > 0 ? &ck_rows[row - 1] : NULL, *after = row + 1 < ck_row_count ? &ck_rows[row + 1] : NULL;
        if ((before && ck_num_cmp(r->value, before->kind == CK_ROOT ? before->high : before->value) <= 0) || (after && ck_num_cmp(r->value, after->value) >= 0))
            ck_reject("il campione di un intervallo non sta tra i punti che lo chiudono");
    }

    /* Nessuna radice manca. */
    for (int i = 0; i < ck_factor_count && ck_status == CK_ACCEPTED; i++) {
        int declared = 0;
        for (int row = 1; row < ck_row_count; row += 2) declared += ck_row_sign[row][i] == 0;
        if (ck_roots(&ck_factor[i], NULL, NULL) != declared && ck_status == CK_ACCEPTED) ck_reject("a un fattore manca una radice tra i punti della tabella");
    }
}

/* 12f. NEI RAZIONALI
 *
 * Ritorna 1 se la radice della riga row, una riga root, non è un numero
 * razionale.
 *
 * Teorema delle radici razionali. Se p/q, ridotta ai minimi termini, è una
 * radice di a_d x^d + ... + a_0 a coefficienti interi, allora q divide a_d:
 * moltiplicando per q^d si ha a_d p^d = -q (a_{d-1} p^{d-1} + ... + a_0
 * q^{d-1}), quindi q divide a_d p^d, e non avendo fattori in comune con p
 * divide a_d. Il fattore, reso a coefficienti interi (ck_uni_primitive()),
 * ha in (a, b) una radice sola: è razionale se e solo se uno dei numeri p/q
 * di (a, b), con q un divisore di a_d, lo annulla. Sono in numero finito, e
 * si provano tutti: è un conto completo. Oltre CK_MAX_TRIED prove il
 * certificato non è controllabile. */
static int ck_irrational(int row) {
    const CkRow *r = &ck_rows[row];
    CkUni f = ck_factor[r->factor];
    long long tried = 0;
    ck_uni_primitive(&f);
    __int128 lead = f.c[f.degree].num < 0 ? -f.c[f.degree].num : f.c[f.degree].num;
    if (ck_status != CK_ACCEPTED || lead > CK_MAX_FACTORED) { ck_unsupported("coefficiente troppo grande per cercarne i divisori"); return 0; }
    for (long long d = 1; d * d <= (long long)lead; d++) {
        if (lead % d) continue;
        for (int twice = 0; twice < 2; twice++) {
            long long q = twice ? (long long)lead / d : d;
            if (twice && q == d) continue;

            /* I numeratori p con a < p/q < b: da floor(a q) + 1 a ceil(b q) - 1. */
            CkNum low = ck_num_mul(r->value, ck_num_int(q)), high = ck_num_mul(r->high, ck_num_int(q));
            __int128 first = low.num / low.den - (low.num % low.den < 0) + 1, last = high.num / high.den + (high.num % high.den > 0) - 1;
            for (__int128 p = first; p <= last && ck_status == CK_ACCEPTED; p++) {
                if (++tried > CK_MAX_TRIED) { ck_unsupported("troppi razionali da provare come radici di un fattore"); return 0; }
                if (ck_uni_at(&f, ck_num_make(p, q)).num == 0) return 0;
            }
        }
    }
    return ck_status == CK_ACCEPTED;
}

/* 12g. LE SOLUZIONI SCRITTE
 *
 * Gli estremi delle soluzioni scritte sono razionali oppure numeri come
 * 1 - sqrt(2) / 2: li si calcola come a + b sqrt(k), con a e b razionali e
 * k un intero che non è un quadrato, una radice per estremo. sqrt(k) è
 * allora irrazionale, e a + b sqrt(k) è zero solo con a = b = 0. Due
 * controlli: ogni estremo è uno dei punti della tabella, così W non cambia
 * verità dentro un intervallo, e si può calcolare nel campione; e in ogni
 * riga W vale esattamente quando vale C. */

/* Il numero a + b sqrt(k). k è 0 per un razionale, e allora b è 0;
 * altrimenti è un intero positivo che non è un quadrato. */
typedef struct {
    CkNum a, b;
    long long k;
} CkSurd;

/* Ritorna x + y, oppure x - y se minus è diverso da zero. */
static CkSurd ck_surd_add(CkSurd x, CkSurd y, int minus) {
    if (x.k && y.k && x.k != y.k) ck_unsupported("un estremo delle soluzioni scritte con radici di numeri diversi");
    if (minus) y = (CkSurd){ck_num_neg(y.a), ck_num_neg(y.b), y.k};
    return (CkSurd){ck_num_add(x.a, y.a), ck_num_add(x.b, y.b), x.k ? x.k : y.k};
}

/* Ritorna x y: (a + b r)(c + d r) = a c + b d k + (a d + b c) r, con r =
 * sqrt(k). */
static CkSurd ck_surd_mul(CkSurd x, CkSurd y) {
    if (x.k && y.k && x.k != y.k) ck_unsupported("un estremo delle soluzioni scritte con radici di numeri diversi");
    long long k = x.k ? x.k : y.k;
    return (CkSurd){ck_num_add(ck_num_mul(x.a, y.a), ck_num_mul(ck_num_int(k), ck_num_mul(x.b, y.b))),
                    ck_num_add(ck_num_mul(x.a, y.b), ck_num_mul(x.b, y.a)), k};
}

/* Ritorna il segno di x = a + b sqrt(k). Se a e b hanno lo stesso segno, o
 * uno dei due è zero, è quello; se hanno segni opposti vince il più grande
 * in valore assoluto tra a e b sqrt(k), cioè, confrontando i quadrati, il
 * segno è quello di a per quello di a^2 - b^2 k. */
static int ck_surd_sign(CkSurd x) {
    int a = ck_num_sign(x.a), b = ck_num_sign(x.b);
    if (b == 0) return a;
    if (a == 0 || a == b) return b;
    return a * ck_num_sign(ck_num_add(ck_num_mul(x.a, x.a), ck_num_neg(ck_num_mul(ck_num_int(x.k), ck_num_mul(x.b, x.b)))));
}

/* Ritorna il razionale r come numero a + b sqrt(k). */
static CkSurd ck_surd_of(CkNum r) { return (CkSurd){r, ck_num_int(0), 0}; }

/* Ritorna il valore del numero node, che ck_expression_ok() ha accettato con
 * surd = 1. Dividere per zero, o la radice di un negativo, rendono sbagliate
 * le soluzioni scritte. 1 / (a + b r) = (a - b r) / (a^2 - b^2 k), e il
 * denominatore non è zero se a + b r non lo è, perché r è irrazionale. */
static CkSurd ck_surd_value(const CkNode *node) {
    CkSurd x, y;
    long long k = 0;
    if (ck_status != CK_ACCEPTED) return ck_surd_of(ck_num_int(0));
    switch (node->kind) {
    case CK_NUMBER: return ck_surd_of(ck_num_int(node->value));
    case CK_NEG:    return ck_surd_add(ck_surd_of(ck_num_int(0)), ck_surd_value(node->a), 1);
    case CK_ADD: case CK_SUB:
        x = ck_surd_value(node->a);
        return ck_surd_add(x, ck_surd_value(node->b), node->kind == CK_SUB);
    case CK_MUL:
        x = ck_surd_value(node->a);
        return ck_surd_mul(x, ck_surd_value(node->b));
    case CK_SQRT: {
        /* La parte intera della radice, per bisezione: se è esatta il
         * numero è razionale. */
        long long n = node->a->value, low = 0, high = 1;
        if (n < 0) { ck_reject("le soluzioni scritte contengono la radice di un numero negativo"); return ck_surd_of(ck_num_int(0)); }
        while (high * high <= n) high *= 2;
        while (high - low > 1) {
            long long middle = low + (high - low) / 2;
            if (middle * middle <= n) low = middle; else high = middle;
        }
        return low * low == n ? ck_surd_of(ck_num_int(low)) : (CkSurd){ck_num_int(0), ck_num_int(1), n};
    }
    default:
        /* Una divisione, o una potenza: entrambe con l'inverso. */
        x = ck_surd_value(node->a);
        y = node->kind == CK_DIV ? ck_surd_value(node->b) : x;
        if (node->kind == CK_POW) ck_exponent(node->b, &k);
        if (node->kind == CK_DIV || k < 0) {
            CkNum norm = ck_num_add(ck_num_mul(y.a, y.a), ck_num_neg(ck_num_mul(ck_num_int(y.k), ck_num_mul(y.b, y.b))));
            if (norm.num == 0) { ck_reject("le soluzioni scritte dividono per zero"); return y; }
            y = ck_surd_mul((CkSurd){y.a, ck_num_neg(y.b), y.k}, ck_surd_of(ck_num_inv(norm)));
        }
        if (node->kind == CK_DIV) return ck_surd_mul(x, y);
        for (x = ck_surd_of(ck_num_int(1)), k = k < 0 ? -k : k; k > 0 && ck_status == CK_ACCEPTED; k--) x = ck_surd_mul(x, y);
        return x;
    }
}

/* Ritorna la riga della tabella, un punto, che è il numero e; -1 se e non è
 * nessuno dei punti. Una riga root ha in (a, b) una radice sola del suo
 * fattore (12e): se e sta in (a, b) e annulla il fattore, è quella. */
static int ck_row_of(CkSurd e) {
    for (int row = 1; row < ck_row_count && ck_status == CK_ACCEPTED; row += 2) {
        const CkRow *r = &ck_rows[row];
        if (r->kind == CK_POINT && ck_surd_sign(ck_surd_add(e, ck_surd_of(r->value), 1)) == 0) return row;
        if (r->kind != CK_ROOT || ck_surd_sign(ck_surd_add(e, ck_surd_of(r->value), 1)) <= 0 || ck_surd_sign(ck_surd_add(ck_surd_of(r->high), e, 1)) <= 0) continue;

        /* Il fattore in e, con lo schema di Horner. */
        const CkUni *f = &ck_factor[r->factor];
        CkSurd value = ck_surd_of(ck_num_int(0));
        for (int i = f->degree; i >= 0; i--) value = ck_surd_add(ck_surd_mul(value, e), ck_surd_of(f->c[i]), 0);
        if (ck_surd_sign(value) == 0) return row;
    }
    return -1;
}

/* Controlla che ogni numero con cui le soluzioni scritte w confrontano la
 * variabile sia un punto della tabella. */
static void ck_check_endpoints(const CkNode *w) {
    if (w->kind == CK_AND || w->kind == CK_OR || w->kind == CK_IMPLIES || w->kind == CK_IFF || w->kind == CK_NOT) {
        ck_check_endpoints(w->a);
        if (w->b) ck_check_endpoints(w->b);
        return;
    }
    if (ck_row_of(ck_surd_value(w->a->kind == CK_LETTER ? w->b : w->a)) < 0) ck_reject("un estremo delle soluzioni scritte non è un punto della tabella");
}

/* Ritorna 1 se le soluzioni scritte w valgono nella riga row. In ogni
 * confronto la variabile sta da una parte, e il numero e dall'altra: conta
 * il segno di x - e. In un razionale lo si calcola; in una radice è zero se
 * e è proprio quella radice, altrimenti è il segno di a - e, con a
 * l'estremo inferiore della riga: e è un altro punto della tabella
 * (ck_check_endpoints()), quindi non sta tra gli estremi. */
static int ck_written(const CkNode *w, int row) {
    switch (w->kind) {
    case CK_AND:     return ck_written(w->a, row) && ck_written(w->b, row);
    case CK_OR:      return ck_written(w->a, row) || ck_written(w->b, row);
    case CK_IMPLIES: return !ck_written(w->a, row) || ck_written(w->b, row);
    case CK_IFF:     return ck_written(w->a, row) == ck_written(w->b, row);
    case CK_NOT:     return !ck_written(w->a, row);
    default:         break;
    }
    int left = w->a->kind == CK_LETTER, side;
    const CkRow *r = &ck_rows[row];
    CkSurd e = ck_surd_value(left ? w->b : w->a);
    if (r->kind != CK_ROOT) side = ck_surd_sign(ck_surd_add(ck_surd_of(r->value), e, 1));
    else if (ck_row_of(e) == row) side = 0;
    else {
        side = ck_surd_sign(ck_surd_add(ck_surd_of(r->value), e, 1));
        if (side != ck_surd_sign(ck_surd_add(ck_surd_of(r->high), e, 1))) ck_reject("un estremo delle soluzioni scritte sta nell'intervallo di una radice");
    }
    return ck_compared(w->kind, left ? side : -side);
}

/* 12h. LA LETTURA E IL VERDETTO */

/* Legge un razionale: un'espressione senza la variabile, che ha un valore. */
static CkNum ck_read_rational(void) {
    int defined = 1;
    const CkNode *node = ck_read();
    if (ck_status != CK_ACCEPTED) return ck_num_int(0);
    if (!ck_expression_ok(node, 0) || ck_mentions(node, ck_x)) { ck_reject("certificato scritto male: numero atteso"); return ck_num_int(0); }
    CkNum value = ck_value_at(node, ck_num_int(0), &defined);
    if (!defined) ck_reject("certificato scritto male: un numero divide per zero");
    return value;
}

/* Legge "true" o "false" e ritorna 1 o 0; altrimenti il certificato è
 * scritto male. */
static int ck_read_truth(void) {
    if (ck_word("true")) return 1;
    if (!ck_word("false")) ck_reject("certificato scritto male: true o false attesi");
    return 0;
}

/* Salta spazi e fini di riga fino alla voce successiva. */
static void ck_next_line(void) {
    while (isspace((unsigned char)*ck_cursor)) ck_cursor++;
}

/* Legge e controlla un certificato signs, dalla riga dopo l'intestazione
 * fino a "end" compreso. */
static void ck_check_signs(void) {
    const CkNode *condition = NULL, *written = NULL;
    int rationals, claim, claimed = 0, everywhere = 0;
    ck_sign_var = -1;
    ck_factor_count = ck_row_count = 0;

    /* La variabile, l'insieme, la condizione, ciò che si afferma. */
    ck_next_line();
    int named = ck_word("variable");
    ck_skip();
    if (!named || !isalpha((unsigned char)*ck_cursor) || isalnum((unsigned char)ck_cursor[1])) { ck_reject("certificato scritto male: manca la variabile"); return; }
    ck_x = *ck_cursor++;
    ck_next_line();
    if (!ck_word("domain")) { ck_reject("certificato scritto male: manca l'insieme"); return; }
    rationals = ck_word("rationals");
    if (!rationals && !ck_word("reals")) { ck_reject("certificato scritto male: domain reals o domain rationals"); return; }
    ck_next_line();
    if (!ck_word("condition")) { ck_reject("certificato scritto male: manca la condizione"); return; }
    condition = ck_read();
    if (ck_status != CK_ACCEPTED) return;
    if (!ck_condition_ok(condition, 0)) { ck_unsupported("la condizione usa qualcosa che il verificatore delle tabelle dei segni non conosce"); return; }
    ck_next_line();
    if (!ck_word("claim")) { ck_reject("certificato scritto male: manca ciò che si afferma"); return; }
    claim = ck_word("forall") ? 0 : ck_word("exists") ? 1 : ck_word("solve") ? 2 : -1;
    if (claim < 0) { ck_reject("certificato scritto male: claim forall, exists o solve"); return; }
    if (claim < 2) claimed = ck_read_truth();

    /* Le soluzioni scritte, che si cercano solo nei reali. */
    if (claim == 2) {
        ck_next_line();
        if (rationals || !ck_word("solution")) { ck_reject("certificato scritto male: solve vuole i reali e le soluzioni"); return; }
        if (ck_word("all")) everywhere = 1;
        else if (!ck_word("none")) {
            written = ck_read();
            if (ck_status == CK_ACCEPTED && !ck_condition_ok(written, 1)) { ck_unsupported("le soluzioni scritte usano qualcosa che il verificatore non conosce"); return; }
        }
    }

    /* I fattori: polinomi non costanti. */
    for (ck_next_line(); ck_status == CK_ACCEPTED && ck_word("factor"); ck_next_line()) {
        const CkNode *node = ck_read();
        size_t mark = ck_used;
        if (ck_status != CK_ACCEPTED) return;
        if (ck_factor_count == CK_MAX_FACTORS) { ck_unsupported("troppi fattori per il verificatore"); return; }
        int plain = ck_expression_ok(node, 0);
        ck_abs_count = ck_seen_count = ck_nowhere = 0;
        if (plain) ck_collect_abs(node);
        if (!plain || ck_abs_count) { ck_reject("certificato scritto male: un fattore non è un polinomio"); return; }
        CkRat value = ck_fraction(node, 0);
        if (ck_nowhere || !ck_poly_is_constant(value.den)) { ck_reject("un fattore non è un polinomio"); return; }
        ck_uni_of(value.num, &ck_factor[ck_factor_count]);
        if (ck_factor[ck_factor_count++].degree < 1 && ck_status == CK_ACCEPTED) { ck_reject("un fattore è un numero"); return; }
        ck_used = mark;
    }

    /* Le righe, fino a "end". */
    while (ck_status == CK_ACCEPTED && !ck_word("end")) {
        CkRow *r = &ck_rows[ck_row_count];
        long long k = 0;
        if (ck_row_count == 2 * CK_MAX_POINTS + 1) { ck_unsupported("tabella troppo lunga per il verificatore"); return; }
        memset(r, 0, sizeof *r);
        if (ck_word("interval")) r->kind = CK_INTERVAL;
        else if (ck_word("point")) r->kind = CK_POINT;
        else if (ck_word("root")) r->kind = CK_ROOT;
        else { ck_reject("certificato scritto male: voce sconosciuta o \"end\" mancante"); return; }
        if (r->kind == CK_ROOT && (!ck_read_integer(&k) || k < 1 || k > ck_factor_count)) { ck_reject("certificato scritto male: una radice nomina un fattore che non c'è"); return; }
        r->factor = (int)k - 1;
        r->value = ck_read_rational();
        if (r->kind == CK_ROOT) r->high = ck_read_rational();
        r->claimed = ck_read_truth();
        if ((r->kind == CK_INTERVAL) != (ck_row_count % 2 == 0)) { ck_reject("certificato scritto male: intervalli e punti devono alternarsi"); return; }
        ck_row_count++;
        ck_next_line();
    }
    if (ck_status != CK_ACCEPTED) return;
    if (ck_row_count % 2 == 0) { ck_reject("certificato scritto male: la tabella deve finire con un intervallo"); return; }

    /* 12e, 12d, 12g: le righe, i polinomi della condizione, gli estremi
     * delle soluzioni scritte; poi la verità in ogni riga. */
    ck_check_rows();
    if (ck_status == CK_ACCEPTED) ck_cover(condition);
    if (written && ck_status == CK_ACCEPTED) ck_check_endpoints(written);
    int all = 1, some = 0, same = 1;
    for (int row = 0; row < ck_row_count && ck_status == CK_ACCEPTED; row++) {
        int truth = ck_row_truth(condition, row);
        if (ck_status != CK_ACCEPTED) return;
        if (truth != ck_rows[row].claimed) { ck_reject("in una riga la condizione non ha la verità dichiarata"); return; }

        /* 12f. Nei razionali una riga root non conta, se la sua radice non è
         * razionale; e se lo è, il certificato doveva dirla con un punto. */
        if (rationals && ck_rows[row].kind == CK_ROOT) {
            if (!ck_irrational(row)) ck_reject("una radice di una riga root è razionale: va scritta con una riga point");
            continue;
        }
        all = all && truth;
        some = some || truth;

        /* 12g. */
        if (claim == 2) same = same && truth == (written ? ck_written(written, row) : everywhere);
    }
    if (ck_status != CK_ACCEPTED) return;

    /* 12h. Il verdetto: le righe che contano coprono D (12d, 12e). */
    if (claim == 0 ? all != claimed : claim == 1 ? some != claimed : !same) ck_reject("la tabella non dà ciò che il certificato afferma");
}

/* =============================================================================
 * 13. DERIVATE E PRIMITIVE
 * ============================================================================
 *
 * Gli enunciati dei capitoli 27 e 30 di mathresearcher: "la derivata di F è
 * G", "le primitive di f sono F + c", "l'integrale di f da a a b vale V". Il
 * certificato porta le espressioni, e il verificatore deriva F da sé, con
 * regole sue, poi decide con l'algebra esatta se la differenza è zero:
 *
 *     certificate derivative            certificate antiderivative
 *     variable x                        variable x
 *     order 2                           integrand (/ 1 x)
 *     function (* x (exp x))            primitive (lnabs x)
 *     derivative (* (+ x 2) (exp x))    end
 *     end
 *
 *     certificate integral
 *     variable x
 *     lower 0
 *     upper 1
 *     integrand (^ x 2)
 *     primitive (/ (^ x 3) 3)
 *     value (/ 1 3)
 *     end
 *
 * L'intestazione "global-integral" richiede anche la regolarità in tutte
 * le variabili reali; consente estremi parametrici in qualsiasi ordine.
 * Una derivata n-esima ha "order n base n0", con n una lettera: allora G
 * può contenere n, F no. Dopo le voci, come nel capitolo 8, possono venire
 * delle voci "brick", fattori in cui provare a scomporre gli argomenti dei
 * logaritmi: un suggerimento non può far accettare il falso.
 *
 * LE PAROLE. Quelle del capitolo 8 (le somme, i prodotti e i fattoriali solo
 * se non dipendono da x), più (exp a), (sin a), (cos a), (atan a), (pi) e
 * (root m a), la radice di indice m, un intero scritto da 2 a CK_MAX_ROOT: per
 * m dispari la radice reale, che ha il segno di a, per m pari quella non
 * negativa di a >= 0, e (abs a), il valore assoluto (in un integrale
 * definito solo dentro l'argomento di un logaritmo). Una potenza (^ a b) con
 * b intero è quella del capitolo 8; con b un razionale p/q non intero è
 * (root q a)^p, con b non costante è e^{b ln a}: in tutti e due i casi vuole
 * a > 0. Le altre lettere oltre x (e n) sono parametri.
 *
 * DEFINITA E REGOLARE. Un'espressione è definita in x se nel suo calcolo
 * nessuna divisione ha il divisore nullo (un esponente intero negativo è una
 * divisione), l'argomento di ln è positivo e quello di lnabs non è zero, la
 * base di una potenza con l'esponente non intero è positiva, il radicando di
 * una radice di indice pari non è negativo. È regolare in x se in più ogni
 * radicando, e ogni argomento di un valore assoluto, è diverso da zero: lì
 * la funzione può non essere derivabile (la radice di x, o |x|, in 0). Senza
 * radici e valori assoluti le due parole coincidono.
 *
 * I TEOREMI. Per ogni valore dei parametri:
 *
 *   - derivative, ordine k: in ogni x in cui F è regolare e G è definita,
 *     F è derivabile k volte e F^(k)(x) = G(x);
 *   - derivative, ordine n da n0: per ogni intero n >= n0, in ogni x in cui
 *     F e G(n0, x), ..., G(n, x) sono regolari, F è derivabile n volte e
 *     F^(n)(x) = G(n, x);
 *   - antiderivative: su ogni intervallo aperto I in cui F è regolare e f è
 *     definita, le primitive di f sono esattamente le F + c, con c una
 *     costante;
 *   - integral: f è continua su [a, b] (o [b, a]), F è derivabile in un
 *     intervallo aperto che lo contiene con F' = f, e l'integrale di f da a
 *     a b vale V.
 *
 * COME LO SI CONTROLLA
 *
 *   13a. Le lettere delle funzioni (7g), e l'unità di angoli ed esponenti.
 *   13b. Il calcolo delle parole: un'espressione diventa una frazione di
 *        polinomi in x e in quelle lettere, e se ne annotano le condizioni
 *        di esistenza.
 *   13c. La derivata, una regola per ogni lettera, e la regola della catena
 *        sui polinomi: è un conto che finisce, senza nessuna ricerca.
 *   13d. Le relazioni tra le lettere (sin^2 + cos^2 = 1, R^m = u) e la
 *        prova dello zero, con le sue tre risposte.
 *   13e. L'intervallo [a, b]: le condizioni di esistenza, con Sturm, e il
 *        valore F(b) - F(a).
 *   13f. La lettura del certificato, e i conti di ognuno dei tre tipi.
 */

#define CK_MAX_UNIT 720720  /* l'unità più grande di angoli ed esponenti (13a) */
#define CK_MAX_ROOT 12      /* l'indice più grande di una radice */
#define CK_MAX_TURNS 64     /* il multiplo più grande di un angolo, o di un esponente, in unità */
#define CK_MAX_DERIVATIVE 8 /* l'ordine più grande di una derivata, o il caso base di una derivata n-esima */

/* 13a. LE LETTERE DELLE FUNZIONI, E L'UNITÀ
 *
 * Ogni lettera di 7g sta per una funzione di x; due espressioni che si
 * scrivono con le stesse lettere in modi diversi devono diventare lo stesso
 * polinomio, almeno nei casi dei libri: e^{2x} = (e^x)^2, sin 2x = 2 sin x
 * cos x. Per questo un esponente, o un angolo, che è un polinomio si divide
 * nei suoi monomi, u = c_1 m_1 + ... + c_k m_k, e
 *
 *     e^u = (e^{m_1/Q})^{c_1 Q} ... (e^{m_k/Q})^{c_k Q},
 *
 * con Q, l'unità, un intero per cui ogni c_i Q è intero: la lettera è
 * e^{m/Q}, e le potenze intere si fanno con i prodotti. Per seno e coseno
 * le formule di addizione, sin(a + b) = sin a cos b + cos a sin b e
 * cos(a + b) = cos a cos b - sin a sin b, ripetute, danno sin(c m) e
 * cos(c m) come polinomi nella coppia di lettere sin(m/Q), cos(m/Q). Q si
 * trova nella prima valutazione del certificato, di prova, allargandolo
 * ogni volta che serve (il minimo comune multiplo dei denominatori); le
 * valutazioni dopo lo usano così com'è.
 *
 * Un argomento che non è un polinomio, u = N/M, si tratta allo stesso modo:
 * i monomi sono quelli di N, e la lettera è e^{m/(Q M)}, con M scritto con il
 * coefficiente direttivo 1; così sin(2/x) = 2 sin(1/x) cos(1/x). E un angolo
 * k pi/2 ha il seno e il coseno esatti, 0 e 1 o -1; ogni altro multiplo di pi
 * greco, come pi/6, ha una coppia di lettere sua.
 *
 * Perché non può far accettare il falso. Ogni scrittura è un'uguaglianza
 * vera: due lettere che stanno per quantità legate (sin x e sin(x/3), se Q
 * fosse diverso) sarebbero solo trattate come indipendenti, e
 * un'uguaglianza tra polinomi in lettere qualsiasi vale in particolare per
 * i loro valori veri. Può soltanto non riconoscere uguali due quantità
 * uguali. */

/* L'unità del certificato in corso, e 1 se la si può ancora allargare. */
static _Thread_local long long ck_unit;
static _Thread_local int ck_learning;

/* Il nome della variabile reale del certificato in corso, che è sempre
 * l'indeterminata 0: le catene di Sturm del capitolo 12 la cercano lì. */
static _Thread_local char ck_dx;

/* Ritorna l'indeterminata di tipo kind (7g) con argomento base / below e,
 * per una ROOT, indice index (0 per gli altri tipi), creandola se manca. Una
 * SIN si crea insieme alla sua COS, che le sta subito dopo. */
static int ck_var_real(CkVarKind kind, CkPoly base, CkPoly below, long long index) {
    for (int i = 0; i < ck_var_count; i++)
        if (ck_vars[i].kind == kind && ck_vars[i].prime == index && ck_poly_equal(ck_vars[i].base, base) && ck_poly_equal(ck_vars[i].below, below)) return i;
    int v = ck_var_new((CkVar){.kind = kind, .prime = index, .base = base, .below = below});
    if (kind == CK_VAR_SIN) ck_var_new((CkVar){.kind = CK_VAR_COS, .base = base, .below = below});
    return v;
}

/* Ritorna r con il denominatore 1, se il denominatore è un numero: così due
 * argomenti uguali hanno la stessa scrittura, e un polinomio si riconosce. */
static CkRat ck_rat_plain(CkRat r) {
    if (!ck_poly_is_constant(r.den) || r.den.count == 0) return r;
    return (CkRat){ck_poly_mul(r.num, ck_poly_number(ck_num_inv(r.den.term[0].coef))), ck_poly_number(ck_num_int(1))};
}

/* Ritorna p^e, per e intero non negativo. */
static CkPoly ck_poly_power(CkPoly p, long long e) {
    CkPoly result = ck_poly_number(ck_num_int(1));
    for (long long i = 0; i < e && ck_status == CK_ACCEPTED; i++) result = ck_poly_mul(result, p);
    return result;
}

/* Ritorna la frazione v^k, con v un'indeterminata che non vale mai zero dove
 * compare (una potenza di e, una radice dove è regolare) e k intero. Il
 * denominatore di v^-k non è una condizione da annotare. */
static CkRat ck_rat_raise(int v, long long k) {
    CkPoly power = ck_poly_power(ck_poly_variable(v), k < 0 ? -k : k), one = ck_poly_number(ck_num_int(1));
    return k < 0 ? (CkRat){one, power} : (CkRat){power, one};
}

/* Ritorna il monomio del termine t, con il coefficiente 1. */
static CkPoly ck_monomial(const CkTerm *t) {
    CkPoly m = ck_poly_number(ck_num_int(1));
    memcpy(m.term[0].e, t->e, CK_MAX_VARS);
    return m;
}

/* Mette in *k il numero intero coef Q, allargando prima l'unità se si può;
 * ritorna 0, con il certificato non controllabile, se non ci si riesce. */
static int ck_turns(CkNum coef, long long *k) {
    if (ck_unit % coef.den != 0) {
        __int128 wider = ck_unit / ck_gcd(ck_unit, coef.den) * coef.den;
        if (!ck_learning || wider > CK_MAX_UNIT) { ck_unsupported("angoli o esponenti con denominatori che il verificatore non tratta"); return 0; }
        ck_unit = (long long)wider;
    }
    __int128 turns = coef.num * (ck_unit / coef.den);
    if (turns > CK_MAX_TURNS || turns < -CK_MAX_TURNS) { ck_unsupported("un angolo o un esponente troppo grande per il verificatore"); return 0; }
    *k = (long long)turns;
    return 1;
}

/* 13b. IL CALCOLO DELLE PAROLE
 *
 * ck_real_eval() calcola, quando ck_real è 1, le parole delle funzioni e le
 * potenze, che ck_eval() le passa; tutto il resto lo fa ck_eval(). Annota le
 * condizioni di esistenza: con ck_recording a 1 i divisori vanno, come nel
 * capitolo 9, in ck_divisors[] (e lì vanno anche gli argomenti di lnabs);
 * le altre in ck_conditions[]. Servono solo agli integrali definiti
 * (13e). */

/* Una condizione di esistenza: il polinomio p deve essere positivo (positive
 * = 1) o diverso da zero. certain è 0 per le condizioni di regolarità delle
 * radici, che sono più severe del necessario per la funzione integranda: se
 * non valgono, il certificato non è sbagliato, solo non controllabile. */
typedef struct {
    CkPoly p;
    int positive, certain;
} CkCondition;

static _Thread_local CkCondition ck_conditions[CK_MAX_DIVISORS];
static _Thread_local int ck_condition_count;

/* La scelta dei segni dei valori assoluti in corso: il bit i è 1 se
 * l'argomento di ck_abs[i] (12c) è preso negativo (13f). */
static _Thread_local unsigned ck_abs_pattern;

/* Annota che la frazione r deve essere positiva (positive = 1) o diversa da
 * zero. r = N / M è positiva esattamente quando lo è N M, perché M non è
 * zero (il suo divisore è già annotato). Un numero si decide subito: una
 * condizione falsa ovunque vuol dire che l'espressione non è definita in
 * nessun punto dell'intervallo. */
static void ck_condition(CkRat r, int positive, int certain) {
    CkPoly p = positive ? ck_poly_mul(r.num, r.den) : r.num;
    if (!ck_recording) return;
    if (ck_poly_is_constant(p)) {
        int holds = p.count > 0 && (!positive || p.term[0].coef.num > 0);
        if (!holds && certain) ck_reject("la funzione non è definita in nessun punto dell'intervallo");
        else if (!holds) ck_unsupported("non so stabilire che la funzione integranda e la primitiva sono definite su tutto l'intervallo");
        return;
    }
    if (ck_condition_count == CK_MAX_DIVISORS) { ck_unsupported("troppe condizioni di esistenza per il verificatore"); return; }
    ck_conditions[ck_condition_count++] = (CkCondition){p, positive, certain};
}

/* Scrive u = N/M con M monico, il coefficiente del termine direttivo 1: così
 * due argomenti uguali hanno la stessa scrittura, e 2/x e 4/(2x) diventano
 * entrambi 2 per il monomio 1 su x (13a). */
static CkRat ck_rat_monic(CkRat u) {
    CkNum lead;
    CkPoly below = ck_poly_monic(u.den, &lead);
    return (CkRat){ck_poly_mul(u.num, ck_poly_number(ck_num_inv(lead))), below};
}

/* Ritorna e^u: vedi 13a. Con u = N/M, ogni monomio m di N dà la lettera
 * e^{m/(Q M)}, alla potenza intera c Q. */
static CkRat ck_real_exp(CkRat u) {
    CkRat result = ck_rat_int(1);
    u = ck_rat_monic(u);
    for (int i = 0; i < u.num.count && ck_status == CK_ACCEPTED; i++) {
        long long k;
        if (!ck_turns(u.num.term[i].coef, &k)) break;
        CkPoly below = ck_poly_mul(u.den, ck_poly_number(ck_num_int(ck_unit)));
        result = ck_rat_mul(result, ck_rat_raise(ck_var_real(CK_VAR_E, ck_monomial(&u.num.term[i]), below, 0), k));
    }
    return result;
}

static CkPoly ck_reduce(CkPoly p, int final);

/* Ritorna sin u (cosine = 0) o cos u (cosine = 1), come polinomio nelle
 * lettere di 13a. Le formule di addizione danno, dalla coppia (s, c) di un
 * angolo e (S, C) di un altro, quella della loro somma, (s C + c S,
 * c C - s S): ripetute k volte con lo stesso (S, C), danno l'angolo k
 * volte, e con S cambiato di segno l'angolo -k volte. */
static CkPoly ck_real_trig(CkRat u, int cosine) {
    CkPoly s = ck_poly_number(ck_num_int(0)), c = ck_poly_number(ck_num_int(1));
    int pi = -1;
    u = ck_rat_monic(u);
    for (int v = 0; v < ck_var_count && ck_poly_is_constant(u.den); v++)
        if (ck_vars[v].kind == CK_VAR_PI) pi = v;
    for (int i = 0; i < u.num.count && ck_status == CK_ACCEPTED; i++) {
        const CkTerm *t = &u.num.term[i];
        CkPoly ts = ck_poly_number(ck_num_int(0)), tc = ck_poly_number(ck_num_int(1)), m = ck_monomial(t);
        CkNum half = ck_num_mul(t->coef, ck_num_int(2));
        long long k;

        /* Un multiplo di pi greco: k pi/2 con i valori esatti, ogni altro con
         * la sua coppia di lettere. */
        if (pi >= 0 && ck_poly_equal(m, ck_poly_variable(pi))) {
            if (half.den == 1) {
                int quarter = (int)(((half.num % 4) + 4) % 4);
                ts = ck_poly_number(ck_num_int(quarter == 1 ? 1 : quarter == 3 ? -1 : 0));
                tc = ck_poly_number(ck_num_int(quarter == 0 ? 1 : quarter == 2 ? -1 : 0));
            } else {
                int v = ck_var_real(CK_VAR_SIN, ck_poly_mul(m, ck_poly_number(t->coef)), ck_poly_number(ck_num_int(1)), 0);
                ts = ck_poly_variable(v);
                tc = ck_poly_variable(v + 1);
            }
        } else {
            /* Ogni altro monomio: l'angolo m/(Q M), k volte. */
            if (!ck_turns(t->coef, &k)) break;
            int v = ck_var_real(CK_VAR_SIN, m, ck_poly_mul(u.den, ck_poly_number(ck_num_int(ck_unit))), 0);
            CkPoly S = ck_poly_variable(v), C = ck_poly_variable(v + 1);
            if (k < 0) S = ck_poly_mul(S, ck_poly_number(ck_num_int(-1)));
            for (long long j = 0; j < (k < 0 ? -k : k) && ck_status == CK_ACCEPTED; j++) {
                CkPoly next = ck_poly_add(ck_poly_mul(ts, C), ck_poly_mul(tc, S), 0);
                tc = ck_reduce(ck_poly_add(ck_poly_mul(tc, C), ck_poly_mul(ts, S), 1), 0);
                ts = ck_reduce(next, 0);
            }
        }

        /* La somma degli angoli. */
        CkPoly next = ck_poly_add(ck_poly_mul(s, tc), ck_poly_mul(c, ts), 0);
        c = ck_reduce(ck_poly_add(ck_poly_mul(c, tc), ck_poly_mul(s, ts), 1), 0);
        s = ck_reduce(next, 0);
    }
    return cosine ? c : s;
}

/* Ritorna arctan u. Con u un numero: arctan 0 = 0 e arctan(1) = pi/4
 * (arctan(-1) = -pi/4), perché tan(pi/4) = 1; ogni altro ha la sua
 * lettera. */
static CkRat ck_real_atan(CkRat u) {
    u = ck_rat_plain(u);
    if (ck_poly_is_constant(u.num) && ck_poly_is_constant(u.den)) {
        CkNum value = u.num.count ? u.num.term[0].coef : ck_num_int(0);
        if (value.num == 0) return ck_rat_int(0);
        if (value.den == 1 && (value.num == 1 || value.num == -1)) {
            CkPoly pi = ck_poly_variable(ck_var_real(CK_VAR_PI, (CkPoly){0, NULL}, (CkPoly){0, NULL}, 0));
            return ck_rat_poly(ck_poly_mul(pi, ck_poly_number(ck_num_make(value.num, 4))));
        }
    }
    return ck_rat_poly(ck_poly_variable(ck_var_real(CK_VAR_ATAN, u.num, u.den, 0)));
}

/* Ritorna 1 e mette in *root l'intero r >= 0 con r^m = n, se c'è; n >= 0.
 * Per bisezione: r^m cresce con r. */
static int ck_exact_root(__int128 n, long long m, __int128 *root) {
    __int128 low = 0, high = 1;
    for (;;) {
        /* high^m, fermandosi appena supera n. */
        __int128 power = 1;
        for (long long i = 0; i < m && power <= n; i++) power *= high;
        if (power > n) break;
        high *= 2;
    }
    while (high - low > 1) {
        __int128 middle = low + (high - low) / 2, power = 1;
        for (long long i = 0; i < m && power <= n; i++) power *= middle;
        if (power <= n) low = middle; else high = middle;
    }
    __int128 power = 1;
    for (long long i = 0; i < m; i++) power *= low;
    *root = low;
    return power == n;
}

/* Le radici di uno stesso radicando con indici diversi, come la radice
 * quadrata, la cubica e la sesta di x, si scrivono con una lettera sola:
 * con L il minimo comune multiplo degli indici, la radice m-esima di u è
 * R^{L/m}, con R la radice L-esima di u. Per L dispari vale per ogni u reale
 * (la radice dispari reale rispetta le potenze: (R^{L/m})^m = R^L = u, e
 * t -> t^m è crescente). Per L pari vuole u >= 0, e c'è: L è pari solo se
 * tra quelle radici ce n'è una di indice pari, che è definita solo dove
 * u >= 0, e le espressioni del certificato si confrontano solo dove sono
 * definite tutte. Per questo il radicando si riconosce dall'albero com'è
 * scritto (ck_same()), che resta lo stesso nelle tre valutazioni, e L si
 * trova nella prima, come l'unità. Le voci brick, che sono solo
 * suggerimenti, non possono contenere radici: una di indice pari lì
 * renderebbe pari L senza che le espressioni vere lo chiedano. */
typedef struct {
    const CkNode *tree;  /* il radicando, com'è scritto nel certificato */
    long long unit;      /* L */
} CkRootUnit;

static _Thread_local CkRootUnit ck_root_units[CK_MAX_BRICKS];
static _Thread_local int ck_root_unit_count;
static _Thread_local int ck_hinting;  /* 1 mentre si calcolano le voci brick */

/* Ritorna (radice m-esima di u)^power, con u il valore del radicando tree.
 * La radice di un numero razionale che è una potenza m-esima è esatta, con
 * il segno per m dispari; quella di indice pari di un numero negativo non
 * esiste. Ogni altra è una potenza di una lettera R, con R^L = u (13d), che
 * non vale zero dove l'espressione è regolare: la potenza negativa non è una
 * condizione da annotare. */
static CkRat ck_real_root(CkRat u, long long m, const CkNode *tree, long long power) {
    if (ck_hinting) { ck_unsupported("una voce brick contiene una radice"); return ck_rat_int(0); }
    u = ck_rat_plain(u);
    if (ck_poly_is_constant(u.num) && ck_poly_is_constant(u.den)) {
        CkNum value = u.num.count ? u.num.term[0].coef : ck_num_int(0);
        __int128 top, bottom, size = value.num < 0 ? -value.num : value.num;
        if (value.num < 0 && m % 2 == 0) { ck_reject("il certificato contiene la radice di indice pari di un numero negativo"); return ck_rat_int(0); }
        if (ck_exact_root(size, m, &top) && ck_exact_root(value.den, m, &bottom)) {
            if (top == 0 && power < 0) { ck_reject("il certificato divide per zero"); return ck_rat_int(0); }
            return ck_rat_power(ck_rat_poly(ck_poly_number(ck_num_make(value.num < 0 ? -top : top, bottom))), power);
        }
    }

    /* L: dalla tabella, che solo la prima valutazione allarga. */
    int i = 0;
    while (i < ck_root_unit_count && !ck_same(ck_root_units[i].tree, tree)) i++;
    if (i == ck_root_unit_count) {
        if (!ck_learning || i == CK_MAX_BRICKS) { ck_unsupported("radici che il verificatore non sa ricondurre a una sola"); return ck_rat_int(0); }
        ck_root_units[ck_root_unit_count++] = (CkRootUnit){tree, m};
    }
    long long unit = ck_root_units[i].unit;
    if (unit % m != 0) {
        if (!ck_learning || unit / ck_gcd(unit, m) * m > CK_MAX_UNIT) { ck_unsupported("radici che il verificatore non sa ricondurre a una sola"); return ck_rat_int(0); }
        unit = ck_root_units[i].unit = unit / (long long)ck_gcd(unit, m) * m;
    }
    return ck_rat_raise(ck_var_real(CK_VAR_ROOT, u.num, u.den, unit), unit / m * power);
}

/* Il valore di node, che è una parola delle funzioni, un logaritmo o una
 * potenza, quando ck_real è 1: vedi in testa al capitolo. */
static CkRat ck_real_eval(const CkNode *node) {
    long long a, c;
    CkRat base, exponent;
    switch (node->kind) {
    case CK_PI:
        return ck_rat_poly(ck_poly_variable(ck_var_real(CK_VAR_PI, (CkPoly){0, NULL}, (CkPoly){0, NULL}, 0)));
    case CK_ABS: {
        /* La scelta dei segni in corso (ck_calculus_pass()). */
        int i = 0;
        while (i < ck_abs_count && !ck_same(ck_abs[i], node)) i++;
        if (i == ck_abs_count) { ck_unsupported("il valore assoluto in un integrale definito si calcola solo dentro l'argomento di un logaritmo"); return ck_rat_int(0); }
        base = ck_eval(node->a);
        return ck_abs_pattern >> i & 1 ? ck_rat_add(ck_rat_int(0), base, 1) : base;
    }
    case CK_EXP:
        return ck_real_exp(ck_eval(node->a));
    case CK_SIN: case CK_COS:
        return ck_rat_poly(ck_real_trig(ck_eval(node->a), node->kind == CK_COS));
    case CK_ATAN:
        return ck_real_atan(ck_eval(node->a));
    case CK_RADICAL: {
        /* La radice m-esima di B^k è la potenza k-esima di quella di B, per
         * m dispari (vedi sopra ck_real_root()) e per k dispari: allora
         * B^k >= 0 esattamente dove B >= 0, e lì le radici rispettano le
         * potenze. Le condizioni si annotano su B, che vale zero, o è
         * negativo, esattamente dove lo è B^k. */
        long long m = node->a->value, k = 1;
        const CkNode *radicand = node->b;
        if (node->a->kind != CK_NUMBER || m < 2 || m > CK_MAX_ROOT) { ck_unsupported("radice con un indice che il verificatore non tratta"); return ck_rat_int(0); }
        if (radicand->kind == CK_POW && radicand->b->kind == CK_NUMBER && radicand->b->value >= 1 && radicand->b->value <= CK_MAX_TURNS && (m % 2 || radicand->b->value % 2)) {
            k = radicand->b->value;
            radicand = radicand->a;
        }
        base = ck_eval(radicand);
        ck_condition(base, m % 2 == 0, 0);
        return ck_real_root(base, m, radicand, k);
    }
    case CK_LN: case CK_LNABS: {
        /* La condizione sull'argomento intero, se si annotano; poi
         * ck_ln_node() ne calcola i pezzi, e le loro condizioni sono già in
         * quella. Così un valore assoluto dentro l'argomento, che si calcola
         * solo così (8g), non chiede di essere calcolato altrove. */
        int recording = ck_recording;
        if (recording) {
            base = ck_eval(node->a);
            if (node->kind == CK_LN) ck_condition(base, 1, 1);
            else ck_record(base.num);
        }
        ck_recording = 0;
        CkPoly value = ck_ln_node(node->a);
        ck_recording = recording;
        return ck_rat_poly(value);
    }
    default: {
        /* Una potenza. Esponente a n + c: il capitolo 8. Altrimenti la base
         * deve essere positiva, e la potenza è una radice o e^{b ln a}. */
        base = ck_eval(node->a);
        exponent = ck_eval(node->b);
        if (ck_affine(exponent, &a, &c)) return a == 0 ? ck_rat_power(base, c) : ck_eval_power(base, a, c);
        ck_condition(base, 1, 1);
        exponent = ck_rat_plain(exponent);
        if (ck_poly_is_constant(exponent.num) && ck_poly_is_constant(exponent.den)) {
            CkNum q = exponent.num.term[0].coef;
            if (q.den > CK_MAX_ROOT || q.num > CK_MAX_TURNS || q.num < -CK_MAX_TURNS) { ck_unsupported("una potenza che il verificatore non tratta"); return ck_rat_int(0); }
            return ck_real_root(base, (long long)q.den, node->a, (long long)q.num);
        }
        int recording = ck_recording;
        ck_recording = 0;
        CkPoly logarithm = ck_ln_node(node->a);
        ck_recording = recording;
        return ck_real_exp(ck_rat_mul(exponent, ck_rat_poly(logarithm)));
    }
    }
}

/* 13c. LA DERIVATA
 *
 * Un'espressione calcolata è una frazione N/M di polinomi nelle lettere, e
 * ogni lettera è una funzione di x. La derivata di un polinomio p nelle
 * lettere v_1, ..., v_k è, per la regola della catena per le funzioni di più
 * variabili,
 *
 *     p' = (dp/dv_1) v_1' + ... + (dp/dv_k) v_k',
 *
 * dove dp/dv è la derivata di p come polinomio nella sola v (ogni termine
 * c v^e ... diventa c e v^(e-1) ...); per una frazione vale la regola del
 * quoziente, (N/M)' = (N' M - N M') / M^2. Le derivate delle lettere:
 *
 *     x' = 1;  un parametro, n, (-1)^n, p^n, n!, pi greco: 0;
 *     (B^n)' = n B^n B'/B, per n intero, dove B non è zero;
 *     (ln|B|)' = B'/B, dove B non è zero (per B < 0, ln|B| = ln(-B), e
 *       (ln(-B))' = -B'/(-B));
 *     (e^u)' = e^u u';  (sin u)' = cos(u) u';  (cos u)' = -sin(u) u';
 *     (arctan u)' = u' / (1 + u^2);
 *     R = la radice m-esima di u: da R^m = u, m R^(m-1) R' = u', e quindi
 *       R' = u' / (m R^(m-1)) = R u' / (m u), dove u non è zero.
 *
 * Perché il risultato è la derivata di F dove F è regolare. Il calcolo di F
 * dà N/M con N/M = F dove F è definita (capitoli 5 e 8), e ogni lettera di
 * N/M viene da un pezzo di F: dove F è regolare il pezzo è definito, e la
 * lettera è derivabile, perché B, u, l'argomento di un logaritmo e il
 * radicando non sono zero lì (B divide l'argomento del suo logaritmo, che è
 * diverso da zero). L'insieme in cui F è regolare è aperto (ogni condizione
 * è stretta, su funzioni continue), quindi N/M = F in un intorno di ogni
 * suo punto, e là la derivata di F è quella di N/M, calcolata con le regole
 * qui sopra. I denominatori di quella derivata sono M^2 e quelli delle
 * lettere, B, u, m u, 1 + u^2, tutti diversi da zero lì. Le lettere della
 * derivata sono ancora quelle di F: si può derivare di nuovo, e per
 * induzione la derivata k-esima di F è quella calcolata k volte, in ogni
 * punto in cui F è regolare. */

/* Le derivate delle lettere: il bit v di ck_derived dice se ck_dvar[v] è
 * già calcolata. Si ricalcolano a ogni valutazione del certificato. */
static _Thread_local CkRat ck_dvar[CK_MAX_VARS];
static _Thread_local unsigned ck_derived;
_Static_assert(CK_MAX_VARS <= 32, "ck_derived ha un bit per ogni indeterminata");

/* Il prototipo è in avanti perché la derivata di una lettera chiede quella
 * del suo argomento, e quella di un polinomio le derivate delle lettere. */
static CkRat ck_var_derivative(int v);

/* Ritorna la derivata del polinomio p, con la regola della catena. */
static CkRat ck_poly_derivative(CkPoly p) {
    CkRat total = ck_rat_int(0);
    for (int v = 0; v < ck_var_count && ck_status == CK_ACCEPTED; v++) {
        if (!ck_poly_uses(p, v)) continue;
        CkRat slope = ck_var_derivative(v);
        if (slope.num.count == 0) continue;

        /* dp/dv. */
        CkTerm *t = ck_alloc(sizeof *t * (size_t)(p.count + 1));
        int count = 0;
        if (ck_status != CK_ACCEPTED) break;
        for (int i = 0; i < p.count; i++) {
            if (!p.term[i].e[v]) continue;
            t[count] = p.term[i];
            t[count].coef = ck_num_mul(t[count].coef, ck_num_int(p.term[i].e[v]));
            t[count++].e[v]--;
        }
        total = ck_rat_add(total, ck_rat_mul(ck_rat_poly(ck_poly_build(t, count)), slope), 0);
    }
    return total;
}

/* Ritorna la derivata della frazione r, con la regola del quoziente. */
static CkRat ck_rat_derivative(CkRat r) {
    CkRat top = ck_poly_derivative(r.num);
    if (ck_poly_is_constant(r.den)) return (CkRat){top.num, ck_poly_mul(top.den, r.den)};
    top = ck_rat_add(ck_rat_mul(top, ck_rat_poly(r.den)), ck_rat_mul(ck_rat_poly(r.num), ck_poly_derivative(r.den)), 1);
    return (CkRat){top.num, ck_poly_mul(top.den, ck_poly_mul(r.den, r.den))};
}

/* Ritorna la derivata della lettera v, con le regole in testa a 13c. */
static CkRat ck_var_derivative(int v) {
    if (ck_derived >> v & 1) return ck_dvar[v];
    const CkVar x = ck_vars[v];
    CkPoly self = ck_poly_variable(v);
    CkRat d = ck_rat_int(0), slope = d;
    if (x.kind == CK_VAR_E || x.kind == CK_VAR_SIN || x.kind == CK_VAR_COS || x.kind == CK_VAR_ATAN || x.kind == CK_VAR_ROOT)
        slope = ck_rat_derivative((CkRat){x.base, x.below});
    switch (x.kind) {
    case CK_VAR_LETTER:
        d = ck_rat_int(x.name == ck_dx);
        break;
    case CK_VAR_BIG:
        if (ck_mentions(x.node->c, ck_dx)) ck_unsupported("la derivata di una somma o di un prodotto il cui termine dipende dalla variabile");
        break;
    case CK_VAR_EXP: case CK_VAR_LN:
        if (x.prime) break;
        slope = ck_poly_derivative(x.base);
        if (x.kind == CK_VAR_EXP) slope.num = ck_poly_mul(slope.num, ck_poly_mul(self, ck_poly_variable(ck_var_letter(ck_variable))));
        d = (CkRat){slope.num, ck_poly_mul(slope.den, x.base)};
        break;
    case CK_VAR_E:
        d = (CkRat){ck_poly_mul(self, slope.num), slope.den};
        break;
    case CK_VAR_SIN: case CK_VAR_COS: {
        CkPoly other = ck_poly_variable(x.kind == CK_VAR_SIN ? v + 1 : v - 1);
        if (x.kind == CK_VAR_COS) other = ck_poly_mul(other, ck_poly_number(ck_num_int(-1)));
        d = (CkRat){ck_poly_mul(other, slope.num), slope.den};
        break;
    }
    case CK_VAR_ATAN: {
        /* u = N/M: u' / (1 + u^2) = u' M^2 / (M^2 + N^2). */
        CkPoly square = ck_poly_mul(x.below, x.below);
        d = (CkRat){ck_poly_mul(slope.num, square), ck_poly_mul(slope.den, ck_poly_add(square, ck_poly_mul(x.base, x.base), 0))};
        break;
    }
    case CK_VAR_ROOT:
        /* u = N/M: R u' / (m u) = R u' M / (m N). */
        d = (CkRat){ck_poly_mul(ck_poly_mul(self, slope.num), x.below), ck_poly_mul(ck_poly_mul(slope.den, x.base), ck_poly_number(ck_num_int(x.prime)))};
        break;
    default:
        break;
    }
    ck_dvar[v] = d;
    ck_derived |= 1u << v;
    return d;
}

/* 13d. LE RELAZIONI E LA PROVA DELLO ZERO
 *
 * Una differenza calcolata vale zero dove le due espressioni sono definite
 * se lo vale il suo numeratore, che è un polinomio nelle lettere. Un
 * polinomio nullo vale zero comunque si scelgano i valori delle lettere,
 * quindi in particolare per quelli veri. Ma le lettere non sono
 * indipendenti, e due relazioni servono a riconoscere zero ciò che lo è:
 *
 *   - sin^2 u + cos^2 u = 1: si sostituisce cos^2 u con 1 - sin^2 u, finché
 *     il coseno ha esponente 0 o 1;
 *   - R^m = u per la radice m-esima R di u = N/M: con M un numero R^m
 *     diventa N/M; altrimenti, alla fine, si moltiplica il polinomio per M,
 *     che dove u è definita non è zero (il numeratore resta zero o no
 *     insieme a lui), e M R^m diventa N.
 *
 * Ogni sostituzione rimpiazza una quantità con una uguale dove le
 * espressioni sono definite: il valore del polinomio, in quei punti, non
 * cambia, oppure è moltiplicato per un numero diverso da zero. Le lettere si
 * trattano dall'ultima alla prima: l'argomento di una lettera contiene solo
 * lettere create prima di lei, e ciò che una sostituzione introduce si
 * tratta dopo.
 *
 * Le tre risposte. Un numeratore che si riduce a zero: la differenza è
 * zero. Uno che non si riduce a zero, se contiene solo lettere algebriche
 * (x, i parametri, n e le quantità dell'induzione), è un polinomio non
 * nullo: le due espressioni sono diverse, e il certificato è respinto. Lo
 * stesso in alcuni casi con una sola funzione trascendente, come e^x o
 * sin x, o un solo numero trascendente, come pi greco o ln 2
 * (ck_certainly_nonzero()). Negli altri un numeratore non nullo può ancora
 * valere zero per una relazione che qui non si conosce, come la radice di
 * x^2 che è |x|, o ln(x^2) che è 2 ln|x|: allora il certificato non è
 * controllabile, e non è un sì. */

/* Ritorna p con le relazioni applicate, come in testa a 13d. Con final = 0
 * solo quelle che non cambiano il valore (tutte tranne R^m = N/M con M non
 * costante): servono a tenere piccoli i polinomi durante i conti. */
static CkPoly ck_reduce(CkPoly p, int final) {
    for (int v = ck_var_count - 1; v >= 0 && ck_status == CK_ACCEPTED; v--) {
        const CkVar *x = &ck_vars[v];
        if (x->kind != CK_VAR_COS && x->kind != CK_VAR_ROOT) continue;
        CkPoly value, multiplier = ck_poly_number(ck_num_int(1));
        long long m = x->kind == CK_VAR_COS ? 2 : x->prime;
        if (x->kind == CK_VAR_COS) {
            value = ck_poly_add(multiplier, ck_poly_mul(ck_poly_variable(v - 1), ck_poly_variable(v - 1)), 1);
        } else if (ck_poly_is_constant(x->below)) {
            value = ck_poly_mul(x->base, ck_poly_number(ck_num_inv(x->below.term[0].coef)));
        } else {
            if (!final) continue;
            value = x->base;
            multiplier = x->below;
        }

        /* p = A v^m + B, con A e B i termini che hanno e quelli che non
         * hanno v^m: p diventa A value + B multiplier. Il più alto
         * esponente di v scende di m a ogni giro. */
        for (int round = 0; round <= CK_MAX_EXPONENT && ck_status == CK_ACCEPTED; round++) {
            CkTerm *high = ck_alloc(sizeof *high * (size_t)(p.count + 1)), *low = ck_alloc(sizeof *low * (size_t)(p.count + 1));
            int highs = 0, lows = 0;
            if (ck_status != CK_ACCEPTED) break;
            for (int i = 0; i < p.count; i++) {
                if (p.term[i].e[v] >= m) { high[highs] = p.term[i]; high[highs++].e[v] -= (signed char)m; }
                else low[lows++] = p.term[i];
            }
            if (highs == 0) break;
            p = ck_poly_add(ck_poly_mul(ck_poly_build(high, highs), value), ck_poly_mul(ck_poly_build(low, lows), multiplier), 0);
        }
    }
    return p;
}

/* Ritorna 1 se il polinomio p, che non è il polinomio nullo, è di sicuro
 * diverso da zero nei valori veri delle sue lettere, per qualche valore dei
 * parametri, in qualche punto di ogni intervallo aperto di x: vedi in testa
 * a 13d. Le lettere algebriche sono x, i parametri, n e le quantità
 * dell'induzione ((-1)^n, p^n, B^n, le somme, le successioni), che il
 * capitolo 8 tratta da indipendenti e per la stessa ragione respinge. I casi:
 *
 *   13d-1. Solo lettere algebriche: un polinomio non nullo in valori
 *          qualsiasi. Come funzione di x vale zero solo in un numero finito
 *          di punti.
 *   13d-2. In più un solo numero trascendente t: pi greco (Lindemann, 1882),
 *          e^r con r razionale non nullo (Hermite-Lindemann), ln p con p
 *          primo (se fosse algebrico, e^{ln p} = p non sarebbe un intero).
 *          p è un polinomio nelle lettere algebriche, con coefficienti
 *          polinomi in t a coefficienti razionali, non tutti nulli; un
 *          numero trascendente non è radice di nessun polinomio non nullo a
 *          coefficienti razionali, quindi qualche coefficiente non è zero,
 *          ed è 13d-1.
 *   13d-3. In più una sola lettera E = e^{x^d/Q}, con d >= 1. Come funzione
 *          di x p(x, E) è analitica su tutta la retta: se valesse zero su un
 *          intervallo varrebbe zero ovunque (principio di identità). Ma
 *          p = c_0(x) + c_1(x) E + ... + c_k(x) E^k, con c_k non nullo, e per
 *          x -> +infinito E = e^{x^d/Q} cresce più di ogni polinomio: il
 *          termine c_k(x) E^k vince su tutti gli altri, e p non è zero.
 *   13d-4. In più la sola coppia S = sin(x^d/Q), C = cos(x^d/Q), d >= 1, con
 *          C di grado 0 o 1 (13d): p = A(x, S) + C B(x, S). Analitica anche
 *          lei; se fosse zero ovunque, A^2 = C^2 B^2 = (1 - S^2) B^2 per ogni
 *          x. Un polinomio Q(x, S) che vale zero per ogni x è il polinomio
 *          nullo: per ogni y0 in (-1, 1) sin(x^d/Q) = y0 in infiniti x, e
 *          Q(x, y0), polinomio in x con infinite radici, è zero; allora lo
 *          sono i coefficienti di ogni potenza di S. Quindi A^2 = (1 - S^2) B^2
 *          come polinomi, e il fattore S - 1, che divide il secondo membro una
 *          volta più di un quadrato, divide il primo un numero pari di volte:
 *          A = B = 0, e p sarebbe nullo.
 *   13d-5. Solo logaritmi di primi, ognuno con esponente 1 e nessun
 *          prodotto tra loro: c_1 ln p_1 + ... + c_k ln p_k + c_0, a
 *          coefficienti razionali non tutti nulli. Se valesse zero,
 *          moltiplicando per un denominatore comune d si avrebbe
 *          p_1^{d c_1} ... p_k^{d c_k} = e^{-d c_0}: razionale a sinistra,
 *          trascendente a destra se c_0 non è zero (13d-2); e con c_0 = 0 la
 *          scomposizione in primi è unica, quindi tutti i c_i sono zero. */
static int ck_certainly_nonzero(CkPoly p) {
    int other = -1, kinds = 0, logarithms = 1;
    for (int v = 0; v < ck_var_count; v++) {
        if (!ck_poly_uses(p, v)) continue;
        const CkVar *x = &ck_vars[v];
        if (!(x->kind == CK_VAR_LN && x->prime)) logarithms = 0;
        if (x->kind == CK_VAR_LETTER || x->kind == CK_VAR_SIGN || x->kind == CK_VAR_BIG || x->kind == CK_VAR_SEQ || x->kind == CK_VAR_EXP) continue;

        /* La lettera non algebrica: una sola, o la coppia sin, cos. */
        int pair = (x->kind == CK_VAR_COS && other == v - 1);
        if (!pair) kinds++;
        other = v;
        int number = x->kind == CK_VAR_PI || (x->kind == CK_VAR_LN && x->prime) || (x->kind == CK_VAR_E && ck_poly_is_constant(x->base) && ck_poly_is_constant(x->below));
        int power = 0;
        for (int w = 1; w < CK_MAX_VARS && (x->kind == CK_VAR_E || x->kind == CK_VAR_SIN || x->kind == CK_VAR_COS); w++)
            if (x->base.count == 1 && x->base.term[0].e[w]) power = -1;
        if (power == 0 && x->base.count == 1) power = x->base.term[0].e[0];
        int function = (x->kind == CK_VAR_E || x->kind == CK_VAR_SIN || x->kind == CK_VAR_COS) && ck_poly_is_constant(x->below) && power >= 1;
        if (!number && !function) kinds = 2;
    }
    for (int i = 0; i < p.count && logarithms; i++) {
        int degree = 0;
        for (int v = 0; v < ck_var_count; v++) degree += p.term[i].e[v];
        if (degree > 1) logarithms = 0;
    }
    return kinds <= 1 || logarithms;
}

/* Controlla che la frazione difference valga zero dove è definita: se non
 * è così il certificato è respinto con il motivo wrong, oppure, quando non
 * si sa dire, non controllabile (vedi in testa a 13d).
 *
 * Con dei valori assoluti la differenza è quella di una scelta dei segni
 * (13f), e la scelta può non capitare in nessun punto in cui le espressioni
 * sono definite: per |x| / sqrt(x) la scelta |x| = -x vorrebbe x < 0, dove
 * la radice non c'è. Lì una differenza non nulla non dice che il
 * certificato è sbagliato, e non lo si respinge. */
static void ck_calculus_zero(CkRat difference, const char *wrong) {
    CkPoly top = ck_reduce(difference.num, 1);
    if (ck_status != CK_ACCEPTED || top.count == 0) return;
    if (ck_abs_count == 0 && ck_certainly_nonzero(top)) ck_reject(wrong);
    else if (ck_abs_count) ck_unsupported("non so stabilire che la differenza è zero: una scelta dei segni dei valori assoluti, che può non capitare in nessun punto, non la annulla");
    else ck_unsupported("non so stabilire che la differenza è zero: le funzioni trascendenti e le radici possono avere relazioni che il verificatore non conosce");
}

/* 13e. L'INTERVALLO [a, b]
 *
 * Il teorema fondamentale del calcolo integrale: se F è derivabile in un
 * intervallo aperto che contiene [a, b], con F' = f, e f è continua su
 * [a, b], allora l'integrale di f da a a b è F(b) - F(a) (anche con b < a,
 * per la convenzione che lo scambio degli estremi cambia il segno). Basta
 * che F sia regolare e f definita in ogni punto di [a, b]: lì F' = f
 * (13c), le espressioni sono continue dove sono definite, e l'insieme dei
 * punti in cui F è regolare e f definita è aperto, quindi contiene un
 * intervallo aperto attorno a [a, b] (un compatto dentro un aperto ne è
 * lontano di una distanza positiva).
 *
 * Le condizioni di esistenza annotate calcolando F e f (13b) sono polinomi:
 * "p diverso da zero" vale su [a, b] se p non vale zero in a né in b e,
 * per il teorema di Sturm (12a), non ha radici tra i due; "p positivo" se
 * in più p(a) > 0, perché un polinomio che non si annulla su un intervallo
 * vi ha sempre lo stesso segno. Si sa fare solo con i polinomi nella sola
 * x: con le altre lettere il certificato non è controllabile.
 *
 * Se l'integranda e la primitiva sono regolari per tutti i reali e gli
 * estremi e il risultato sono ovunque definiti, non occorre ordinare gli
 * estremi: possono essere funzioni dei parametri. Negli altri casi
 * gli estremi sono numeri razionali, oppure c_0 + c_1 pi + c_2 e con i c_j
 * razionali. Allora si controlla un intervallo razionale [l, h] che contiene
 * [a, b], con 333/106 < pi < 355/113 (pi = 3.14159265..., 333/106 =
 * 3.14150943..., 355/113 = 3.14159292...) e 2.718 < e < 2.719 (e =
 * 2.71828182...): una condizione che vale su [l, h] vale anche su [a, b]. Se non vale e gli estremi sono razionali, la
 * funzione non è definita in un punto di [a, b], e il certificato è
 * respinto; con pi o e negli estremi, o per una condizione di regolarità di
 * una radice, non è controllabile.
 *
 * Il valore F(b) - F(a) si calcola con x legata al valore esatto di b e di
 * a, come l'indice di una somma (capitolo 8), e si confronta con V con la
 * prova dello zero di 13d.
 *
 * Prima, però, V e gli estremi devono essere numeri reali: un logaritmo con
 * l'argomento positivo, un divisore e l'argomento di un |.| diversi da zero,
 * una radice di indice pari con il radicando non negativo, una potenza con
 * un esponente che non è un intero con la base positiva (ck_real_number()).
 * L'algebra del verificatore non lo vede da sola: per lei ln(-e) e ln(e)
 * hanno la stessa scrittura, perché il logaritmo di un prodotto si spezza
 * nei fattori, e così il certificato di \int_1^e dx/x = ln(-e) veniva
 * accettato (lo ha trovato tools/fuzz/fuzz_calculus_certificates.py). Il
 * segno di ognuno di quegli argomenti, che è un numero, si legge
 * nell'intervallo razionale di ck_endpoint(): se è certo e sbagliato il
 * certificato è respinto, se non è certo non è controllabile. */

/* Mette in [*low, *high] un intervallo razionale che contiene il valore value
 * di un estremo, c_0 + c_1 pi + c_2 e; ritorna 1 se l'estremo è razionale (e
 * allora *low = *high è lui), 0 se no. Un estremo di un'altra forma rende il
 * certificato non controllabile. e è la lettera e^{1/Q} (13a) alla Q. */
static int ck_endpoint(CkRat value, CkNum *low, CkNum *high) {
    static const long long bounds[3][4] = {{1, 1, 1, 1}, {333, 106, 355, 113}, {2718, 1000, 2719, 1000}};
    CkNum c[3] = {ck_num_int(0), ck_num_int(0), ck_num_int(0)};
    value = ck_rat_plain(value);
    if (!ck_poly_is_constant(value.den)) { ck_unsupported("un estremo che il verificatore non sa confrontare"); return 0; }
    for (int i = 0; i < value.num.count; i++) {
        /* Quale dei tre: nessuna lettera, pi greco, o e. */
        const CkTerm *t = &value.num.term[i];
        int which = 0;
        for (int v = 0; v < ck_var_count; v++) {
            const CkVar *x = &ck_vars[v];
            if (!t->e[v]) continue;
            int euler = x->kind == CK_VAR_E && ck_poly_is_constant(x->base) && ck_poly_is_constant(x->below) && x->base.count && x->base.term[0].coef.num == 1 &&
                        x->base.term[0].coef.den == 1 && t->e[v] == x->below.term[0].coef.num;
            if (which || !(euler || (x->kind == CK_VAR_PI && t->e[v] == 1))) { ck_unsupported("un estremo che il verificatore non sa confrontare"); return 0; }
            which = euler ? 2 : 1;
        }
        c[which] = t->coef;
    }

    /* 333/106 < pi < 355/113 e 2718/1000 < e < 2719/1000: ognuno dei due
     * addendi c_j t sta tra c_j per i due estremi di t, nell'ordine che dà il
     * segno di c_j. */
    *low = *high = c[0];
    for (int j = 1; j < 3; j++) {
        CkNum first = ck_num_mul(c[j], ck_num_make(bounds[j][0], bounds[j][1])), second = ck_num_mul(c[j], ck_num_make(bounds[j][2], bounds[j][3]));
        int order = ck_num_cmp(first, second) <= 0;
        *low = ck_num_add(*low, order ? first : second);
        *high = ck_num_add(*high, order ? second : first);
    }
    return c[1].num == 0 && c[2].num == 0;
}

/* Controlla che il numero scritto da node (il valore V o un estremo, senza
 * la variabile) sia un numero reale: vedi la testa di 13e. Annota il rifiuto
 * se un argomento ha di sicuro il segno sbagliato, la non controllabilità se
 * il suo segno non si sa. */
static void ck_real_number(const CkNode *node) {
    if (!node || ck_status != CK_ACCEPTED) return;
    ck_real_number(node->a);
    ck_real_number(node->b);

    /* Che cosa chiede node del suo argomento: 1 positivo, 2 diverso da zero,
     * 3 non negativo. strict è 0 quando la richiesta è più severa del
     * necessario (una potenza il cui esponente potrebbe valere un intero
     * anche se non è scritto come tale): lì un no vuol dire "non so". */
    int need = 0, strict = 1;
    const CkNode *argument = NULL;
    switch (node->kind) {
    case CK_LN: need = 1; argument = node->a; break;
    case CK_LNABS: need = 2; argument = node->a; break;
    case CK_DIV: need = 2; argument = node->b; break;
    case CK_RADICAL:
        if (node->a->kind != CK_NUMBER || node->a->value % 2 == 0) need = 3;
        argument = node->b;
        break;
    case CK_POW:
        if (node->b->kind == CK_NUMBER) { if (node->b->value < 0) need = 2; }
        else { need = 1; strict = 0; }
        argument = node->a;
        break;
    default:
        break;
    }
    if (!need) return;
    CkNum low, high;
    ck_endpoint(ck_eval(argument), &low, &high);
    if (ck_status != CK_ACCEPTED) return;
    int positive = low.num > 0, negative = high.num < 0, zero = low.num == 0 && high.num == 0;
    int holds = need == 1 ? positive : need == 2 ? positive || negative : positive || zero;
    int fails = need == 1 ? negative || zero : need == 2 ? zero : negative;
    if (holds) return;
    if (fails && strict) ck_reject("il valore o un estremo dell'integrale non è un numero reale");
    else ck_unsupported("non so stabilire che il valore o un estremo dell'integrale è un numero reale");
}

/* Controlla che ogni condizione annotata valga su [low, high], come in
 * testa a 13e; exact è 1 se l'intervallo è proprio [a, b]. */
static void ck_check_interval(CkNum low, CkNum high, int exact) {
    for (int i = 0; i < ck_divisor_count + ck_condition_count && ck_status == CK_ACCEPTED; i++) {
        CkCondition c = i < ck_divisor_count ? (CkCondition){ck_divisors[i].value, 0, 1} : ck_conditions[i - ck_divisor_count];
        CkUni u;
        int plain = 1;
        for (int v = 1; v < ck_var_count; v++)
            if (ck_poly_uses(c.p, v)) plain = 0;
        if (!plain) { ck_unsupported("non so stabilire che la funzione è definita su tutto l'intervallo: una condizione di esistenza non è un polinomio in x"); return; }
        ck_uni_of(c.p, &u);
        if (ck_status != CK_ACCEPTED) return;
        int at_low = ck_num_sign(ck_uni_at(&u, low)), at_high = ck_num_sign(ck_uni_at(&u, high));
        int holds = at_low != 0 && at_high != 0 && (ck_num_cmp(low, high) == 0 || ck_roots(&u, &low, &high) == 0) && (!c.positive || at_low > 0);
        if (ck_status != CK_ACCEPTED || holds) continue;
        if (exact && c.certain) ck_reject("la funzione integranda o la primitiva non è definita in un punto dell'intervallo di integrazione");
        else ck_unsupported("non so stabilire che la funzione integranda e la primitiva sono definite su tutto l'intervallo");
    }
}

/* Maschere dei tre segni reali: si uniscono con OR per registrare tutte
 * le possibilità consentite. Lo zero della maschera segnala dominio incerto. */
enum { CK_NEGATIVE_BIT=1, CK_ZERO_BIT=2, CK_POSITIVE_BIT=4, CK_ALL_SIGNS=7 };

/* Regolarità su tutto lo spazio reale con insieme dei segni possibili:
 * il bit 1<<(s+1) rappresenta il segno s=-1,0,1. La maschera vuota dice
 * che manca la garanzia di dominio. Una somma di termini non negativi
 * con almeno uno positivo è positiva: questo certifica ad esempio un
 * denominatore 1+x^2 senza cancellare un eventuale polo nei sottoalberi. */
static int ck_global_regular(const CkNode *node) {
    if (!node) return 0;
    switch (node->kind) {
    case CK_NUMBER: return node->value < 0 ? CK_NEGATIVE_BIT : node->value ? CK_POSITIVE_BIT : CK_ZERO_BIT;
    case CK_LETTER: return CK_ALL_SIGNS;
    case CK_PI: return CK_POSITIVE_BIT;
    case CK_SIN: case CK_COS: case CK_ATAN: return ck_global_regular(node->a) ? CK_ALL_SIGNS : 0;
    case CK_EXP: return ck_global_regular(node->a) ? CK_POSITIVE_BIT : 0;
    case CK_POW: {
        long long exponent;
        if (!ck_exponent(node->b,&exponent)) return 0;
        int base = ck_global_regular(node->a);
        if (!base || (exponent < 0 && (base & CK_ZERO_BIT))) return 0;
        if (!exponent) return CK_POSITIVE_BIT;
        if (exponent % 2) return base;
        return (base & CK_ZERO_BIT) | ((base & (CK_NEGATIVE_BIT | CK_POSITIVE_BIT)) ? CK_POSITIVE_BIT : 0);
    }
    case CK_NEG: case CK_ADD: case CK_SUB: case CK_MUL: case CK_DIV: {
        int left = ck_global_regular(node->a);
        if (node->kind == CK_NEG) return ((left & CK_NEGATIVE_BIT) << 2) | (left & CK_ZERO_BIT) | ((left & CK_POSITIVE_BIT) >> 2);
        int right = ck_global_regular(node->b), result = 0;
        if (!left || !right || (node->kind == CK_DIV && (right & CK_ZERO_BIT))) return 0;
        for (int a=-1; a<=1; a++) if (left & (1 << (a+1))) {
            for (int b=-1; b<=1; b++) if (right & (1 << (b+1))) {
                int sign;
                if (node->kind == CK_MUL || node->kind == CK_DIV) sign = a*b;
                else {
                    int other = node->kind == CK_SUB ? -b : b;
                    if (a*other < 0) return CK_ALL_SIGNS;
                    sign = a ? a : other;
                }
                result |= 1 << (sign+1);
            }
        }
        return result;
    }
    default: return 0;
    }
}

/* 13f. LA LETTURA E I CONTI
 *
 * Il certificato si calcola tre volte, come quelli di induzione (capitolo
 * 7) ma con una volta in più: la prima trova l'unità (13a); la seconda, da
 * capo con l'unità trovata, i riferimenti delle somme, se ci sono (n! in
 * una derivata n-esima); la terza fa i conti veri, e le prove. */

/* Un certificato del capitolo 13, come è stato letto. */
typedef struct {
    int kind;               /* 0 derivative, 1 antiderivative, 2 integral */
    int global;             /* 1 se il certificato richiede regolarità su tutto lo spazio dei parametri */
    char order_letter;      /* derivative: la lettera n dell'ordine, o 0 */
    long long order;        /* derivative: l'ordine k, o il caso base n0 */
    const CkNode *function; /* F: la funzione da derivare, o la primitiva */
    const CkNode *claim;    /* G: la derivata affermata, o la funzione integranda */
    const CkNode *lower, *upper, *value;  /* integral: a, b e V */
    const CkNode *brick[CK_MAX_BRICKS];
    int bricks;
} CkCalculus;

/* Ritorna la k-esima derivata di r, con le relazioni che non cambiano il
 * valore applicate a ogni passo (13d). */
static CkRat ck_derivative_times(CkRat r, long long k) {
    for (long long i = 0; i < k && ck_status == CK_ACCEPTED; i++) {
        r = ck_rat_derivative(r);
        r = (CkRat){ck_reduce(r.num, 0), ck_reduce(r.den, 0)};
    }
    return r;
}

/* Ritorna il valore di node con la variabile legata al numero value. */
static CkRat ck_eval_at(const CkNode *node, CkRat value) {
    ck_env[0] = (CkBinding){ck_dx, value};
    ck_env_count = 1;
    CkRat result = ck_eval(node);
    ck_env_count = 0;
    return result;
}

/* Le identità di un certificato: F^(k) - G = 0, oppure, per una derivata
 * n-esima, il caso base e il passo da n a n + 1 sulla formula, che è
 * un'identità in n e in x. Con final = 0 si calcola soltanto. Per un
 * integrale si annotano anche le condizioni di esistenza di F e di f, in
 * ogni valutazione: si controllano prima di calcolare F negli estremi, dove
 * altrimenti un polo darebbe un motivo meno chiaro. */
static void ck_calculus_identity(const CkCalculus *cert, int final) {
    if (cert->kind == 0 && cert->order_letter) {
        ck_numeric = 1;
        ck_point = cert->order;
        CkRat start = ck_derivative_times(ck_eval(cert->function), cert->order), formula = ck_eval(cert->claim);
        if (final) ck_calculus_zero(ck_rat_add(start, formula, 1), "nel caso base la derivata calcolata dal verificatore non è la formula");
        ck_numeric = 0;
        CkRat slope = ck_derivative_times(ck_eval(cert->claim), 1);
        ck_shift = 1;
        CkRat next = ck_eval(cert->claim);
        ck_shift = 0;
        if (final) ck_calculus_zero(ck_rat_add(slope, next, 1), "la derivata della formula per n non è la formula per n + 1");
        return;
    }
    ck_recording = cert->kind == 2;
    CkRat function = ck_eval(cert->function), claim = ck_eval(cert->claim);
    ck_recording = 0;
    CkRat derivative = ck_derivative_times(function, cert->kind == 0 ? cert->order : 1);
    if (final) ck_calculus_zero(ck_rat_add(derivative, claim, 1), cert->kind == 0 ? "la derivata calcolata dal verificatore non è quella del certificato"
                                                                                   : "la derivata della primitiva non è la funzione integranda");
}

/* Fa i conti del certificato cert; con final = 0 è una valutazione di prova,
 * di cui contano solo l'unità e i riferimenti.
 *
 * I valori assoluti, in una derivata o in una primitiva, come nel capitolo
 * 12: |u| vale u dove u > 0 e -u dove u < 0, e si fanno i conti per ogni
 * scelta dei segni (ck_abs_pattern). Fissata una scelta, nell'insieme aperto
 * dei punti in cui ogni argomento ha proprio quel segno le espressioni
 * coincidono con quelle senza valore assoluto, che si possono derivare: lì
 * l'identità vale se vale per quella scelta. Ogni punto in cui gli argomenti
 * dei valori assoluti di F non sono zero sta in uno di quegli insiemi (in
 * quelli di G può anche essere zero: lì u = -u, e le due scelte danno lo
 * stesso valore). Per questo F, per essere regolare, vuole anche gli
 * argomenti dei suoi valori assoluti diversi da zero. Si provano anche le
 * scelte che non capitano in nessun punto: si chiede di più, mai di meno; e
 * per questo, con dei valori assoluti, una differenza non nulla rende il
 * certificato non controllabile, non sbagliato (ck_calculus_zero()).
 * Un integrale con un valore assoluto non è controllabile: lì F e f devono
 * essere definite su tutto [a, b], anche dove un argomento vale zero. */
static void ck_calculus_pass(const CkCalculus *cert, int final) {
    ck_real = 1;
    ck_numeric = 0;
    ck_shift = 0;
    ck_env_count = 0;
    ck_derived = 0;
    ck_divisor_count = ck_condition_count = 0;

    /* I fattori suggeriti per i logaritmi (8g), senza radici (vedi
     * ck_real_root()). */
    ck_brick_count = 0;
    ck_hinting = 1;
    for (int i = 0; i < cert->bricks && ck_status == CK_ACCEPTED; i++) {
        CkRat brick = ck_eval(cert->brick[i]);
        CkNum lead;
        if (!ck_poly_is_constant(brick.den) || ck_poly_is_constant(brick.num)) { ck_reject("una voce brick non è un polinomio non costante"); return; }
        ck_bricks[ck_brick_count++] = ck_poly_monic(brick.num, &lead);
    }
    ck_hinting = 0;

    /* Le identità, per ogni scelta dei segni dei valori assoluti. */
    ck_abs_count = 0;
    if (cert->kind != 2) {
        ck_collect_abs(cert->function);
        ck_collect_abs(cert->claim);
    }
    for (ck_abs_pattern = 0; ck_abs_pattern < 1u << ck_abs_count && ck_status == CK_ACCEPTED; ck_abs_pattern++) {
        ck_derived = 0;
        ck_calculus_identity(cert, final);
    }
    ck_abs_pattern = 0;
    if (cert->kind != 2 || ck_status != CK_ACCEPTED) return;

    /* 13e. Gli estremi, le condizioni su [a, b], il valore. */
    CkRat lower = ck_eval(cert->lower), upper = ck_eval(cert->upper);
    if (!(ck_global_regular(cert->function) && ck_global_regular(cert->claim) &&
          ck_global_regular(cert->lower) && ck_global_regular(cert->upper) && ck_global_regular(cert->value))) {
        if (cert->global) {
            ck_unsupported("non è stabilita la regolarità su tutto lo spazio dei parametri");
            return;
        }
        CkNum low[2], high[2];
        int exact = ck_endpoint(lower, &low[0], &high[0]);
        exact = ck_endpoint(upper, &low[1], &high[1]) && exact;
        if (ck_status != CK_ACCEPTED) return;
        int order = ck_num_cmp(low[0], low[1]) <= 0;
        ck_check_interval(order ? low[0] : low[1], ck_num_cmp(high[0], high[1]) >= 0 ? high[0] : high[1], exact);
        if (ck_status != CK_ACCEPTED) return;
        ck_real_number(cert->lower);
        ck_real_number(cert->upper);
        ck_real_number(cert->value);
    }
    CkRat gap = ck_rat_add(ck_eval_at(cert->function, upper), ck_eval_at(cert->function, lower), 1);
    if (final && ck_status == CK_ACCEPTED) ck_calculus_zero(ck_rat_add(ck_eval(cert->value), gap, 1), "il valore dell'integrale non è F(b) - F(a)");
}

/* Legge la voce word, seguita da un'espressione, e ne ritorna l'albero. */
static const CkNode *ck_read_voice(const char *word) {
    ck_next_line();
    if (!ck_word(word)) { ck_reject("certificato scritto male: una voce manca o è fuori posto"); return NULL; }
    return ck_read();
}

/* Legge e controlla un certificato del capitolo 13 di tipo kind (0
 * derivative, 1 antiderivative, 2 integral), dalla riga dopo l'intestazione
 * fino a "end" compreso. */
static void ck_check_calculus(int kind) {
    CkCalculus cert;
    memset(&cert, 0, sizeof cert);
    cert.global = kind == 3;
    if (cert.global) kind = 2;
    cert.kind = kind;
    cert.order = 1;

    /* La variabile, e per una derivata l'ordine. */
    ck_next_line();
    int named = ck_word("variable");
    ck_skip();
    if (!named || !isalpha((unsigned char)*ck_cursor) || isalnum((unsigned char)ck_cursor[1])) { ck_reject("certificato scritto male: manca la variabile"); return; }
    ck_dx = *ck_cursor++;
    if (kind == 0) {
        ck_next_line();
        if (!ck_word("order")) { ck_reject("certificato scritto male: manca l'ordine"); return; }
        ck_skip();
        if (isalpha((unsigned char)*ck_cursor) && !isalnum((unsigned char)ck_cursor[1])) {
            cert.order_letter = *ck_cursor++;
            ck_skip();
            if (cert.order_letter == ck_dx || !ck_word("base") || !ck_read_integer(&cert.order)) { ck_reject("certificato scritto male: order n base n0"); return; }
        } else if (!ck_read_integer(&cert.order)) {
            ck_reject("certificato scritto male: l'ordine è un intero o una lettera");
            return;
        }
        if (cert.order < 0 || cert.order > CK_MAX_DERIVATIVE) { ck_unsupported("ordine di derivazione che il verificatore non tratta"); return; }
    }

    /* Le espressioni, nell'ordine. */
    if (kind == 2) {
        cert.lower = ck_read_voice("lower");
        cert.upper = ck_read_voice("upper");
    }
    if (kind == 0) {
        cert.function = ck_read_voice("function");
        cert.claim = ck_read_voice("derivative");
    } else {
        cert.claim = ck_read_voice("integrand");
        cert.function = ck_read_voice("primitive");
    }
    if (kind == 2) cert.value = ck_read_voice("value");
    for (ck_next_line(); ck_status == CK_ACCEPTED && ck_word("brick"); ck_next_line()) {
        if (cert.bricks == CK_MAX_BRICKS) { ck_unsupported("troppe voci brick"); return; }
        cert.brick[cert.bricks++] = ck_read();
    }
    if (ck_status != CK_ACCEPTED) return;
    if (!ck_word("end")) { ck_reject("certificato scritto male: voce sconosciuta o \"end\" mancante"); return; }

    /* La funzione da derivare non dipende dall'ordine; estremi e valore non
     * dipendono dalla variabile. */
    if (cert.order_letter && ck_mentions(cert.function, cert.order_letter)) { ck_reject("la funzione da derivare contiene la lettera dell'ordine"); return; }
    if (kind == 2 && (ck_mentions(cert.lower, ck_dx) || ck_mentions(cert.upper, ck_dx) || ck_mentions(cert.value, ck_dx))) {
        ck_reject("gli estremi o il valore di un integrale contengono la variabile");
        return;
    }

    /* Le tre valutazioni (in testa a 13f). La prima e la seconda partono da
     * capo, la terza usa le lettere della seconda: la x è sempre la 0. Le
     * unità della prima restano: quella delle radici si riferisce agli
     * alberi letti, che stanno prima di mark. */
    size_t mark = ck_used;
    ck_unit = 1;
    ck_root_unit_count = 0;
    for (int pass = 0; pass < 3 && ck_status == CK_ACCEPTED; pass++) {
        ck_trial = pass < 2;
        ck_learning = pass == 0;
        if (pass < 2) {
            ck_used = mark;
            ck_var_count = 0;
            ck_sign_var = -1;
            ck_var_letter(ck_dx);
        }
        ck_variable = cert.order_letter;
        ck_calculus_pass(&cert, pass == 2);
    }
    ck_real = ck_hinting = 0;

    /* Come nel capitolo 8: una somma o un prodotto fino a a n + r sta per una
     * quantità vera solo se esiste dal caso base in su. */
    for (int v = 0; v < ck_var_count && cert.order_letter && ck_status == CK_ACCEPTED; v++)
        if (ck_vars[v].kind == CK_VAR_BIG && ck_vars[v].dilation * cert.order + ck_vars[v].offset < ck_vars[v].lower - 1)
            ck_unsupported("una somma o un prodotto comincia dopo il suo ultimo termine, nel caso base");
}

/* =============================================================================
 * 14. LIMITI
 * ============================================================================
 *
 * Gli enunciati del capitolo 29 di mathresearcher dicono quanto vale il
 * limite di una funzione di una variabile reale in un punto, da un lato o
 * dai due, oppure a +infinito o a -infinito. Il motore li decide con gli
 * sviluppi in serie troncati, a coefficienti esatti, e il certificato è
 * l'enunciato con la sostituzione e l'ordine di ogni lato:
 *
 *     certificate limit
 *     variable x
 *     point 0
 *     function (/ (- 1 (cos x)) (^ x 2))
 *     claim value (/ 1 2) true
 *     side right a+t 4
 *     side left a-t 4
 *     end
 *
 * Le voci, in quest'ordine:
 *
 *   variable  la variabile, una lettera;
 *   point     il punto, un'espressione costante, seguita da right o left per
 *             un limite da un lato solo; oppure +infinity o -infinity;
 *   function  la funzione: interi, la variabile, + - * / neg ^, e le parole
 *             pi, exp, ln, lnabs, abs, sin, cos, tan, cot, atan, arcsin,
 *             arccos e (root m a) del capitolo 6;
 *   claim     ciò che si afferma, poi true o false: value V, il limite è il
 *             numero V (un'espressione costante); plus, è +infinito; minus,
 *             è -infinito; unsigned, |f| tende a +infinito; none, il limite
 *             non esiste;
 *   side      un lato, la sostituzione e l'ordine. Un punto senza lato vuole
 *             le righe right e left, in quest'ordine; un punto con il lato,
 *             quella sola; un infinito, una riga infinity. Le sostituzioni:
 *             a+t da destra del punto a, a-t da sinistra, 1/t a +infinito,
 *             -1/t a -infinito; e^(-1/t) e -e^(-1/t) da destra e da sinistra
 *             di 0, e^(1/t) e -e^(1/t) a +infinito e a -infinito (14h).
 *             L'ordine N, da 1 a CK_MAX_GOAL, dice dove si fermano gli
 *             sviluppi (14d).
 *
 * IL TEOREMA. Sia f la funzione scritta nel certificato, con il suo dominio
 * naturale D: gli x in cui ogni operazione del suo calcolo ha senso. Ogni
 * divisore è diverso da zero (una potenza con esponente intero negativo è
 * una divisione; x^0 vale 1); ogni argomento di ln è positivo, di lnabs
 * diverso da zero; la base di una potenza con esponente non intero, o non
 * costante, è positiva (o nulla, con un esponente razionale positivo); il
 * radicando di una radice di indice pari non è negativo; l'argomento di
 * arcsin e di arccos sta tra -1 e 1; quello di tan non annulla il coseno,
 * quello di cot il seno. Per ogni lato del certificato sia I_d l'intorno
 * bucato di ampiezza d da quel lato: (a, a + d), (a - d, a), (1/d,
 * +infinito) o (-infinito, -1/d). Il verificatore stabilisce una di due cose:
 *
 *   - per un d > 0, I_d non ha punti di D: da quel lato f non ha valori;
 *   - per un d > 0, I_d sta tutto in D, e da quel lato f ha limite: un
 *     numero, +infinito o -infinito.
 *
 * Il limite di f nel punto è quello di f ristretta a D: se un lato non ha
 * valori conta solo l'altro; se non ne ha nessuno dei due il limite non ha
 * senso, e il certificato è respinto. Se il certificato è accettato, ciò
 * che dice claim, con la verità dichiarata, è vero:
 *
 *   - value V: true, il limite esiste ed è V; false, non è V (è un altro, o
 *     non esiste);
 *   - plus, minus: true, il limite è +infinito, -infinito; false, non lo è;
 *   - unsigned: true, ogni lato con valori ha limite infinito, quindi |f|
 *     tende a +infinito; false, un lato ha un limite finito;
 *   - none: true, i due lati hanno valori e limiti diversi, quindi il limite
 *     non esiste; false, il limite esiste.
 *
 * Il limite di una successione a_n è quello della funzione con n reale,
 * quando questa ha limite (teorema ponte): lo usa chi scrive il
 * certificato, non il verificatore.
 *
 * COME LO SI CONTROLLA. La sostituzione porta la variabile a una t > 0 che
 * tende a 0 (14h). t -> a + t, a - t, 1/t, -1/t sono biiezioni monotone da
 * un intervallo (0, d') all'intorno I_d, e x tende al punto da quel lato se
 * e solo se t tende a 0 da destra: il limite di f da quel lato è il limite
 * di f(x(t)) per t -> 0^{+}. La funzione si sviluppa in potenze di t, anche
 * frazionarie (le radici), con un resto O(t^{E}) (14c), un'operazione alla
 * volta; i coefficienti sono numeri esatti (14a), che possono contenere la
 * lettera L = ln(1/t). Ogni operazione con una condizione la controlla sul
 * termine principale del suo argomento, c t^{e} (1 + o(1)): con c diverso
 * da zero l'argomento non si annulla per t piccolo e ha il segno di c. È
 * così che si stabilisce che I_d sta in D, o che non ne ha punti (un
 * radicando con c < 0). Il limite si legge dal termine principale di f
 * (14i), e da quello di ogni lato la verità di claim (14j).
 *
 * Non c'è nessuna ricerca: l'ordine del certificato fissa ogni sviluppo, e i
 * conti sono somme, prodotti e quozienti di numeri esatti. Ciò che si cita
 * senza dimostrarlo:
 *
 *   - il teorema di Taylor con il resto di Peano: per g una tra exp, sin,
 *     cos, ln(1 + w), arctan, (1 + w)^q e per K >= 1, g(w) = a_0 + a_1 w +
 *     ... + a_{K-1} w^{K-1} + O(w^{K}) per w -> 0, con gli a_k della serie
 *     di Taylor di g in 0 (14d);
 *   - che L = ln(1/t) cresce meno di ogni potenza di 1/t: t^{eps} L^{m}
 *     tende a 0 per ogni eps > 0 e ogni m;
 *   - le identità delle funzioni elementari: e^{u + v} = e^{u} e^{v},
 *     ln(u v) = ln u + ln v e (u v)^q = u^q v^q per u, v > 0; le formule di
 *     addizione di seno e coseno, quella di sottrazione dell'arcotangente e
 *     quella che scrive l'arcoseno con l'arcotangente; i valori di seno,
 *     coseno e arcotangente negli angoli multipli di 30 e di 45 gradi (14e);
 *   - la scala delle crescite: un'esponenziale e^{G}, con G che tende a
 *     +infinito come una potenza negativa di t, cresce più di ogni potenza di
 *     1/t e di L (14g).
 *
 * I paragrafi:
 *
 *   14a. Le costanti: le lettere positive e la loro regola.
 *   14b. Il segno di una costante e il termine principale di un coefficiente.
 *   14c. Le serie troncate: somma, prodotto, il resto.
 *   14d. Le serie di Taylor, l'inverso, le potenze.
 *   14e. Le funzioni delle costanti.
 *   14f. Le funzioni vicino al punto.
 *   14g. Il fattore e^{G}: la scala delle crescite.
 *   14h. Il valore di un'espressione.
 *   14i. Il limite da un lato.
 *   14j. La lettura del certificato e la verità di ciò che afferma.
 */

/* 14a. LE COSTANTI
 *
 * I coefficienti degli sviluppi sono frazioni di polinomi (capitolo 5), le
 * cui indeterminate sono numeri positivi: le lettere CONST di 7h, b^{1/m},
 * con b un primo p (e allora m >= 2: p stesso è un razionale), e, pi, il
 * logaritmo ln p di un primo, oppure la lettera L = ln(1/t). Così \sqrt{2},
 * e^{-7/2} = (e^{1/2}) / e^{4}, \pi / (4 \ln 2) sono frazioni di polinomi.
 *
 * Un coefficiente è zero se il suo numeratore è il polinomio nullo, dopo la
 * sola regola (b^{1/m})^{m} = b, applicata a ogni conto (ck_const_reduce()).
 * È una conclusione vera, perché ogni passo è un'uguaglianza vera; il
 * contrario non vale: \sqrt{2} \sqrt{3} - \sqrt{6} non risulta zero, ed
 * e^{1/2} e^{1/3} non è e^{5/6}, perché le lettere sono diverse. Non è un
 * errore: un numero così il verificatore saprà dirlo diverso da zero solo
 * se le regole del segno (14b) lo provano, e uno zero non lo provano mai;
 * altrimenti il certificato non è controllabile. */

/* Il polinomio 1, comune a tutti i coefficienti del certificato in corso:
 * i polinomi non si modificano mai, quindi si possono condividere. */
static _Thread_local CkPoly ck_one;

/* Ritorna l'indeterminata CONST b^{1/root} (7h), creandola se manca. */
static int ck_const_var(char base, long long prime, int root) {
    for (int i = 0; i < ck_var_count; i++)
        if (ck_vars[i].kind == CK_VAR_CONST && ck_vars[i].name == base && ck_vars[i].prime == prime && ck_vars[i].position == root) return i;
    return ck_var_new((CkVar){.kind = CK_VAR_CONST, .name = base, .prime = prime, .position = root});
}

/* Ritorna 1 se il polinomio p contiene la lettera L, con qualunque indice. */
static int ck_poly_has_ell(CkPoly p) {
    for (int i = 0; i < p.count; i++)
        for (int v = 0; v < ck_var_count; v++)
            if (p.term[i].e[v] && ck_vars[v].kind == CK_VAR_CONST && ck_vars[v].name == 'L') return 1;
    return 0;
}

/* Ritorna 1 se il coefficiente c contiene la lettera L. */
static int ck_c_has_ell(CkRat c) { return ck_poly_has_ell(c.num) || ck_poly_has_ell(c.den); }

/* Ritorna p con la regola (b^{1/m})^{m} = b applicata finché si può: un
 * esponente k >= m diventa k - m, e b entra nel coefficiente se è un primo,
 * altrimenti come la lettera b^{1/1}. Le lettere create qui hanno indice 1,
 * a cui la regola non si applica: un passo basta. */
static CkPoly ck_const_reduce(CkPoly p) {
    int any = 0;
    for (int i = 0; i < p.count && !any; i++)
        for (int v = 0; v < ck_var_count; v++)
            if (ck_vars[v].kind == CK_VAR_CONST && ck_vars[v].position > 1 && p.term[i].e[v] >= ck_vars[v].position) any = 1;
    if (!any) return p;
    CkTerm *t = ck_alloc(sizeof *t * (size_t)(p.count + 1));
    if (ck_status != CK_ACCEPTED) return (CkPoly){0, t};
    memcpy(t, p.term, sizeof *t * (size_t)p.count);
    for (int i = 0; i < p.count; i++)
        for (int v = 0; v < ck_var_count && ck_status == CK_ACCEPTED; v++) {
            int m = ck_vars[v].position, k = t[i].e[v] / (m > 0 ? m : 1);
            if (ck_vars[v].kind != CK_VAR_CONST || m < 2 || k == 0) continue;
            t[i].e[v] = (signed char)(t[i].e[v] - k * m);
            if (ck_vars[v].name == 'p') {
                for (int j = 0; j < k; j++) t[i].coef = ck_num_mul(t[i].coef, ck_num_int(ck_vars[v].prime));
                continue;
            }
            int whole = ck_const_var(ck_vars[v].name, ck_vars[v].prime, 1);
            if (t[i].e[whole] + k > CK_MAX_EXPONENT) { ck_unsupported("esponenti troppo grandi per il verificatore"); break; }
            t[i].e[whole] = (signed char)(t[i].e[whole] + k);
        }
    return ck_poly_build(t, p.count);
}

/* Ritorna il razionale n come coefficiente. */
static CkRat ck_c_num(CkNum n) { return (CkRat){ck_poly_number(n), ck_one}; }

/* Ritorna l'indeterminata v come coefficiente. */
static CkRat ck_c_var(int v) { return (CkRat){ck_poly_variable(v), ck_one}; }

/* Se il coefficiente c è un razionale lo mette in *n e ritorna 1. */
static int ck_c_rational(CkRat c, CkNum *n) {
    if (!ck_poly_is_constant(c.num) || !ck_poly_is_constant(c.den) || c.den.count == 0) return 0;
    *n = c.num.count ? ck_num_mul(c.num.term[0].coef, ck_num_inv(c.den.term[0].coef)) : ck_num_int(0);
    return 1;
}

/* Ritorna c in forma più piccola, con lo stesso valore: la regola di 14a; un
 * denominatore costante passa nel numeratore; un altro si rende monico, e
 * se divide il numeratore la frazione diventa un polinomio. */
static CkRat ck_c_norm(CkRat c) {
    CkNum lead;
    CkPoly quotient;
    c.num = ck_const_reduce(c.num);
    c.den = ck_const_reduce(c.den);
    if (ck_status != CK_ACCEPTED || c.den.count == 0) return (CkRat){ck_poly_number(ck_num_int(0)), ck_one};
    if (ck_poly_is_constant(c.den)) return (CkRat){ck_poly_mul(c.num, ck_poly_number(ck_num_inv(c.den.term[0].coef))), ck_one};
    c.den = ck_poly_monic(c.den, &lead);
    c.num = ck_poly_mul(c.num, ck_poly_number(ck_num_inv(lead)));
    if (c.num.count == 0 || ck_poly_divides(c.den, c.num, &quotient)) return (CkRat){c.num.count ? quotient : c.num, ck_one};
    return c;
}

/* a + b, oppure a - b se minus è diverso da zero. I razionali, che sono la
 * gran parte, si sommano senza polinomi. */
static CkRat ck_c_add(CkRat a, CkRat b, int minus) {
    CkNum x, y;
    if (ck_c_rational(a, &x) && ck_c_rational(b, &y)) return ck_c_num(ck_num_add(x, minus ? ck_num_neg(y) : y));
    return ck_c_norm(ck_rat_add(a, b, minus));
}

/* a b. */
static CkRat ck_c_mul(CkRat a, CkRat b) {
    CkNum x, y;
    if (ck_c_rational(a, &x) && ck_c_rational(b, &y)) return ck_c_num(ck_num_mul(x, y));
    return ck_c_norm(ck_rat_mul(a, b));
}

/* 1 / a, con a diverso da zero. */
static CkRat ck_c_inv(CkRat a) { return ck_c_norm((CkRat){a.den, a.num}); }

/* -a. */
static CkRat ck_c_neg(CkRat a) { return ck_c_mul(a, ck_c_num(ck_num_int(-1))); }

/* 14b. IL SEGNO DI UNA COSTANTE
 *
 * Le lettere CONST sono tutte numeri positivi (L lo è per t < 1). Il segno di
 * un polinomio in queste lettere si stabilisce con tre regole, con conti
 * esatti tra razionali e senza nessun numero approssimato:
 *
 *   14b-1. se tutti i coefficienti hanno lo stesso segno, è quello: una
 *          somma di numeri dello stesso segno ha quel segno;
 *   14b-2. tolto il monomio che divide tutti i termini, che è positivo, resta
 *          una combinazione q_1 ln p_1 + ... + q_k ln p_k di logaritmi di
 *          primi diversi, con i q_i razionali non nulli. Con N il minimo
 *          comune multiplo dei loro denominatori e a_i = N q_i, che sono
 *          interi, ha il segno di ln(p_1^{a_1} ... p_k^{a_k}), cioè di P - Q,
 *          con P il prodotto dei p_i^{a_i} con a_i > 0 e Q quello dei
 *          p_i^{-a_i} con a_i < 0. P e Q sono interi diversi, per l'unicità
 *          della scomposizione in primi: il segno è un confronto tra due
 *          interi. Così ln 2 - ln 3 < 0;
 *   14b-3. tolto il monomio comune, restano le lettere di una base sola b,
 *          tra e, pi (senza radici) e un primo p: b^{1/m_1}, b^{1/m_2}, ...
 *          Con M il minimo comune multiplo degli m_i e Y = b^{1/M}, ognuna è
 *          una potenza di Y, b^{1/m_i} = Y^{M/m_i}, e il polinomio diventa un
 *          polinomio P(Y) in una variabile, a coefficienti razionali. Due
 *          razionali low < Y < high li dà un conto finito (ck_root_bounds());
 *          se P non si annulla in low né in high e non ha radici tra i due
 *          (teorema di Sturm, 12a), P ha lo stesso segno in tutto [low,
 *          high], e in Y ha quello di P(low). Così e^2 - e^3 < 0, e
 *          \sqrt{2}/2 - 1 < 0.
 *
 * Il resto, come \pi - e o 1 - \ln 2, ha un segno che le regole non danno:
 * il certificato che ne ha bisogno non è controllabile. */

/* Ritorna p^k in *out, se non esce dai numeri del verificatore: 0 se esce,
 * senza annotare nulla. */
static int ck_power_fits(long long p, __int128 k, __int128 *out) {
    *out = 1;
    for (__int128 i = 0; i < k; i++)
        if (__builtin_mul_overflow(*out, (__int128)p, out) || *out > CK_NUM_LIMIT) return 0;
    return 1;
}

/* 14b-2. Ritorna il segno di p, tolto il monomio low comune a tutti i suoi
 * termini, se ciò che resta è una combinazione di logaritmi di primi; 2
 * altrimenti. */
static int ck_log_sign(CkPoly p, const signed char *low) {
    /* Ogni termine deve essere q ln p: N è il minimo comune multiplo dei
     * denominatori, top e bottom i prodotti P e Q. */
    __int128 n = 1, top = 1, bottom = 1;
    for (int i = 0; i < p.count; i++) {
        int letter = -1, extra = 0;
        for (int v = 0; v < ck_var_count; v++) {
            int e = p.term[i].e[v] - low[v];
            if (e == 1 && letter < 0) letter = v;
            else if (e) extra = 1;
        }
        if (letter < 0 || extra || ck_vars[letter].kind != CK_VAR_CONST || ck_vars[letter].name != 'l' || ck_vars[letter].position != 1) return 2;
        __int128 g = ck_gcd(n, p.term[i].coef.den);
        if (__builtin_mul_overflow(n / g, p.term[i].coef.den, &n) || n > CK_NUM_LIMIT) return 2;
    }
    for (int i = 0; i < p.count; i++) {
        int letter = 0;
        __int128 a, power;
        for (int v = 0; v < ck_var_count; v++)
            if (p.term[i].e[v] - low[v] == 1) letter = v;
        if (__builtin_mul_overflow(p.term[i].coef.num, n / p.term[i].coef.den, &a)) return 2;
        if (!ck_power_fits(ck_vars[letter].prime, a > 0 ? a : -a, &power)) return 2;
        if (__builtin_mul_overflow(a > 0 ? top : bottom, power, a > 0 ? &top : &bottom) || top > CK_NUM_LIMIT || bottom > CK_NUM_LIMIT) return 2;
    }
    return top > bottom ? 1 : top < bottom ? -1 : 2;
}

/* Le somme parziali dell'arcotangente di x, con 0 < x < 1: la serie
 * x - x^3/3 + x^5/5 - ... ha i termini di segno alterno e in valore
 * assoluto decrescenti, quindi una somma parziale che finisce con un termine
 * positivo sta sopra la somma, una che finisce con un termine negativo sotto
 * (criterio di Leibniz). Mette in *high la somma dei primi 2 terms - 1
 * termini, che finisce con un termine positivo, e in *low quella dei primi
 * 2 terms. */
static void ck_arctan_bounds(CkNum x, int terms, CkNum *low, CkNum *high) {
    CkNum power = x, sum = ck_num_int(0);
    for (int k = 0; k < 2 * terms; k++) {
        if (k == 2 * terms - 1) *high = sum;
        sum = ck_num_add(sum, ck_num_mul(ck_num_make(k % 2 ? -1 : 1, 2 * k + 1), power));
        power = ck_num_mul(power, ck_num_mul(x, x));
    }
    *low = sum;
}

/* 14b-3. Mette in *low e *high due razionali con low < b^{1/m} < high, per
 * b il numero di Nepero ('e'), pi ('q', con m = 1) o il primo prime ('p'), e
 * ritorna 1; ritorna 0 se non li sa dare. I conti possono uscire dai numeri
 * del verificatore: chi chiama se ne accorge da ck_status.
 *
 *   - e^{x} con x = 1/m <= 1: la somma dei x^k/k! per k da 0 a n = 12 è
 *     N/D, con D = n! m^{n} e N = somma di m^{n-k} n!/k!, interi; il resto,
 *     la somma dei termini da k = n + 1, è positivo e al più x^{n+1}/(n+1)!
 *     (1 + x/(n+2) + (x/(n+2))^2 + ...) <= 2 x^{n+1}/(n+1)! = 2 / ((n + 1)
 *     m D) <= 1/D. Quindi N/D < e^{x} < (N + 1)/D;
 *   - pi = 16 arctan(1/5) - 4 arctan(1/239) (formula di Machin), con le
 *     somme parziali di ck_arctan_bounds();
 *   - p^{1/m}: il numero positivo il cui m-esima potenza è p, tra 1 e p;
 *     si dimezza l'intervallo confrontando mid^m con p, in modo esatto. */
static int ck_root_bounds(char base, long long prime, int m, CkNum *low, CkNum *high) {
    if (base == 'e') {
        /* N e D, con m <= CK_MAX_DEGREE: D = 12! 48^{12} sta sotto 10^{29}.
         * Il termine k di N è m^{n-k} n!/k!: lo si costruisce da k = n in
         * giù, moltiplicando per k m. */
        __int128 n = 0, term = 1, den = 1;
        for (int k = 12; k >= 0; k--) {
            n += term;
            term *= (__int128)k * m;
        }
        for (int k = 1; k <= 12; k++) den *= (__int128)k * m;
        *low = ck_num_make(n, den);
        *high = ck_num_make(n + 1, den);
        return 1;
    }
    if (base == 'q' && m == 1) {
        CkNum a_low, a_high, b_low, b_high;
        ck_arctan_bounds(ck_num_make(1, 5), 3, &a_low, &a_high);
        ck_arctan_bounds(ck_num_make(1, 239), 1, &b_low, &b_high);
        *low = ck_num_add(ck_num_mul(ck_num_int(16), a_low), ck_num_mul(ck_num_int(-4), b_high));
        *high = ck_num_add(ck_num_mul(ck_num_int(16), a_high), ck_num_mul(ck_num_int(-4), b_low));
        return 1;
    }
    if (base != 'p') return 0;
    *low = ck_num_int(1);
    *high = ck_num_int(prime);
    for (int step = 0; step < 48 && ck_status == CK_ACCEPTED; step++) {
        CkNum middle = ck_num_mul(ck_num_add(*low, *high), ck_num_make(1, 2)), power = ck_num_int(1);
        for (int i = 0; i < m; i++)
            if (!ck_num_mul_fits(power, middle, &power)) return 1;
        int side = ck_num_cmp(power, ck_num_int(prime));
        if (side == 0) return 0;
        *(side < 0 ? low : high) = middle;
    }
    return 1;
}

/* Ritorna il multiplo di 2^{-bits} più vicino a x da sotto (up = 0) o da
 * sopra (up = 1): la divisione per il denominatore, una cifra binaria alla
 * volta. Il resto sta sotto il denominatore, quindi il suo doppio sta nei
 * 128 bit. */
static CkNum ck_num_round(CkNum x, int bits, int up) {
    __int128 whole = x.num / x.den - (x.num % x.den < 0), rest = x.num - whole * x.den, scaled = whole;
    for (int i = 0; i < bits; i++) {
        rest *= 2;
        scaled = scaled * 2 + (rest >= x.den);
        if (rest >= x.den) rest -= x.den;
    }
    return ck_num_make(scaled + (up && rest), (__int128)1 << bits);
}

/* 14b-3. Ritorna il segno di p, tolto il monomio low comune a tutti i suoi
 * termini, se ciò che resta è un polinomio nelle radici di una base sola; 2
 * altrimenti. Gli estremi low e high si arrotondano verso l'esterno a
 * multipli di 2^{-bits}, con bits tanto più piccolo quanto più alto è il
 * grado di P, perché P(low) e i polinomi della catena di Sturm stiano nei
 * numeri del verificatore. Un conto che ne esce vuol dire solo "non si sa":
 * lo stato del controllo torna com'era. */
static int ck_root_sign(CkPoly p, const signed char *low) {
    char base = 0;
    long long prime = 0;
    int m = 1, sign = 2;
    CkUni u;
    CkNum below, above;

    /* La base, e il minimo comune multiplo M degli indici. */
    for (int i = 0; i < p.count; i++)
        for (int v = 0; v < ck_var_count; v++) {
            if (p.term[i].e[v] == low[v]) continue;
            const CkVar *x = &ck_vars[v];
            if (x->kind != CK_VAR_CONST || (x->name != 'e' && x->name != 'q' && x->name != 'p') || (base && (x->name != base || x->prime != prime))) return 2;
            base = x->name;
            prime = x->prime;
            m = (int)(m / ck_gcd(m, x->position) * x->position);
            if (m > CK_MAX_DEGREE) return 2;
        }
    if (!base) return 2;

    /* P(Y), con b^{1/m_i} = Y^{M/m_i}. */
    u.degree = -1;
    for (int i = 0; i < p.count; i++) {
        int d = 0;
        for (int v = 0; v < ck_var_count; v++) d += (p.term[i].e[v] - low[v]) * (m / (ck_vars[v].position ? ck_vars[v].position : 1));
        if (d > CK_MAX_DEGREE) return 2;
        while (u.degree < d) u.c[++u.degree] = ck_num_int(0);
        u.c[d] = ck_num_add(u.c[d], p.term[i].coef);
    }
    ck_uni_trim(&u);

    /* low < Y < high, e P senza radici in [low, high]. */
    CkAnswer saved = ck_status;
    const char *reason = ck_reason;
    if (u.degree >= 0 && ck_root_bounds(base, prime, m, &below, &above) && ck_status == CK_ACCEPTED) {
        int bits = 110 / (u.degree > 0 ? u.degree : 1);
        for (__int128 top = above.num / above.den + 1; top > 0; top /= 2) bits--;
        if (bits > 64) bits = 64;
        if (bits < 2) return 2;
        below = ck_num_round(below, bits, 0);
        above = ck_num_round(above, bits, 1);
        int at_low = ck_num_sign(ck_uni_at(&u, below)), at_high = ck_num_sign(ck_uni_at(&u, above));
        if (at_low && at_high && ck_roots(&u, &below, &above) == 0 && ck_status == CK_ACCEPTED) sign = at_low;
    }
    if (ck_status != saved) { ck_status = saved; ck_reason = reason; sign = 2; }
    return sign;
}

/* Ritorna il segno del polinomio p nelle lettere CONST: 0 per il polinomio
 * nullo, -1 o 1 se 14b-1, 14b-2 o 14b-3 lo stabiliscono, 2 se non si sa. */
static int ck_poly_sign(CkPoly p) {
    int first, same = 1;
    if (p.count == 0) return 0;
    first = ck_num_sign(p.term[0].coef);
    for (int i = 1; i < p.count; i++)
        if (ck_num_sign(p.term[i].coef) != first) same = 0;
    if (same) return first;

    /* 14b-2. Il monomio comune: l'esponente più basso di ogni lettera. */
    signed char low[CK_MAX_VARS];
    for (int v = 0; v < CK_MAX_VARS; v++) {
        low[v] = p.term[0].e[v];
        for (int i = 1; i < p.count; i++)
            if (p.term[i].e[v] < low[v]) low[v] = p.term[i].e[v];
    }

    int sign = ck_log_sign(p, low);
    return sign != 2 ? sign : ck_root_sign(p, low);
}

/* IL TERMINE PRINCIPALE DI UN COEFFICIENTE
 *
 * Un coefficiente c(L) = P(L) / Q(L) contiene L con esponenti razionali: la
 * lettera L^{1/m} vale 1/m. Si raccolgono i termini di P con la potenza più
 * alta di L, d_P: tolta L, dove hanno tutti lo stesso valore L^{d_P}, danno
 * un polinomio k_P nelle altre costanti. Se k_P è zero quei termini insieme
 * valgono zero, e si passa alla potenza successiva. Allora, per L grande,
 *
 *     c(L) = (k_P L^{d_P} + potenze più basse) / (k_Q L^{d_Q} + ...)
 *          = (k_P / k_Q) L^{d_P - d_Q} (1 + o(1)),
 *
 * perché L^{d - d_P} -> 0 per ogni d < d_P: c(L) ha il segno di k_P / k_Q,
 * non si annulla per L abbastanza grande, cioè per t abbastanza piccolo, e
 * va come L^{d_P - d_Q}. Senza L, c è una costante e la potenza è 0. */

/* Ciò che il termine principale dice del coefficiente c(L). */
typedef struct {
    int known;     /* 1 se si sa se c è zero e, se non lo è, il suo segno */
    int zero;      /* 1 se c vale zero */
    int side;      /* il segno di c(L) per L grande: +1 o -1 */
    CkNum degree;  /* d_P - d_Q */
    CkRat value;   /* k_P / k_Q, senza L */
} CkLead;

/* Ritorna la potenza di L del termine t: la somma degli esponenti delle
 * lettere L^{1/m}, divisi per m. */
static CkNum ck_ell_degree(const CkTerm *t) {
    CkNum degree = ck_num_int(0);
    for (int v = 0; v < ck_var_count; v++)
        if (t->e[v] && ck_vars[v].kind == CK_VAR_CONST && ck_vars[v].name == 'L')
            degree = ck_num_add(degree, ck_num_make(t->e[v], ck_vars[v].position));
    return degree;
}

/* Mette in *degree la potenza più alta di L in p con k_P non nullo, e in
 * *top quel k_P. Ritorna il segno di k_P, 0 se p vale zero, 2 se il segno
 * non si sa. */
static int ck_poly_top(CkPoly p, CkNum *degree, CkPoly *top) {
    while (p.count > 0 && ck_status == CK_ACCEPTED) {
        CkTerm *high = ck_alloc(sizeof *high * (size_t)p.count), *low = ck_alloc(sizeof *low * (size_t)p.count);
        int highs = 0, lows = 0;
        if (ck_status != CK_ACCEPTED) return 2;
        *degree = ck_ell_degree(&p.term[0]);
        for (int i = 1; i < p.count; i++)
            if (ck_num_cmp(ck_ell_degree(&p.term[i]), *degree) > 0) *degree = ck_ell_degree(&p.term[i]);
        for (int i = 0; i < p.count; i++) {
            if (ck_num_cmp(ck_ell_degree(&p.term[i]), *degree) != 0) { low[lows++] = p.term[i]; continue; }
            high[highs] = p.term[i];
            for (int v = 0; v < ck_var_count; v++)
                if (ck_vars[v].kind == CK_VAR_CONST && ck_vars[v].name == 'L') high[highs].e[v] = 0;
            highs++;
        }
        *top = ck_poly_build(high, highs);
        if (top->count) return ck_poly_sign(*top);
        p = ck_poly_build(low, lows);
    }
    return 0;
}

/* Il termine principale del coefficiente c. */
static CkLead ck_lead(CkRat c) {
    CkLead out = {0, 0, 0, {0, 1}, {{0, NULL}, {0, NULL}}};
    CkNum above, below;
    CkPoly top, bottom;
    int up = ck_poly_top(c.num, &above, &top), down;
    if (up == 0) { out.known = out.zero = 1; return out; }
    down = ck_poly_top(c.den, &below, &bottom);
    if (up == 2 || down == 2 || down == 0) return out;
    out.known = 1;
    out.side = up * down;
    out.degree = ck_num_add(above, ck_num_neg(below));
    out.value = ck_c_norm((CkRat){top, bottom});
    return out;
}

/* Ritorna 1 se i coefficienti a e b sono uguali, 0 se sono certamente
 * diversi (14b), -1 se non si sa. */
static int ck_c_equal(CkRat a, CkRat b) {
    CkLead lead = ck_lead(ck_c_add(a, b, 1));
    return !lead.known ? -1 : lead.zero;
}

/* 14c. LE SERIE TRONCATE
 *
 * Una serie in t, con t > 0 piccolo, è una somma finita di termini
 * c_i t^{(low + i)/D} più un resto r(t), con |r(t)| <= C t^{E/D} L^{m} per
 * t abbastanza piccolo, dove C e m sono numeri che non servono, m = 0 se la
 * serie non ha la voce logs. Una serie esatta non ha resto. E = CK_FLAT vuol
 * dire che il resto è più piccolo di ogni potenza di t (14g). Che una serie
 * descriva una funzione g, vicino a 0, è ciò che ogni operazione conserva:
 *
 *   14c-1. somma: i resti si sommano, e vince il più grande, quello con E
 *          più basso;
 *   14c-2. prodotto: (A + r_A)(B + r_B) = A B + A r_B + B r_A + r_A r_B, e
 *          |A| <= C t^{v_A}, con v_A l'esponente più basso di A (o E_A se A
 *          non ha termini): il resto del prodotto ha l'esponente più basso tra
 *          v_A + E_B e v_B + E_A. Un coefficiente che contiene L porta nel
 *          resto una potenza di L: la voce logs;
 *   14c-3. tagliare: un termine c t^{k} con k >= E si può togliere e mettere
 *          nel resto O(t^{E}), perché t^{k} <= t^{E} per t < 1; con c(L) ci
 *          mette anche una potenza di L.
 *
 * Che logs serva lo mostra x x^{\sin(1/x)} da destra di 0: x^{\sin(1/x)} =
 * e^{-L \sin(1/x)}, e -L \sin(1/x) è O(1) a meno di una potenza di L, non
 * limitata. Presa per limitata, e^{O(1)} sarebbe limitata e x x^{\sin(1/x)}
 * tenderebbe a 0, che è falso: in x = 1/(3\pi/2 + 2k\pi) vale 1. */
typedef struct {
    int den;      /* D >= 1: gli esponenti sono multipli di 1/D */
    int low;      /* l'esponente, in unità 1/D, di coef[0] */
    int count;    /* coefficienti noti */
    int end;      /* E: l'esponente del resto, in unità 1/D; CK_FLAT se è più piccolo di ogni potenza */
    int exact;    /* 1 se non c'è resto, e allora end è CK_FLAT */
    int logs;     /* 1 se il resto può avere un fattore L^{m} con m > 0 */
    CkRat *coef;  /* i coefficienti, nell'arena */
} CkSeries;

/* La precisione del lato in corso: l'ordine N del certificato (14d). */
static _Thread_local int ck_goal;

/* Ritorna a + b, esponenti in unità 1/D: CK_FLAT se uno dei due lo è. Due
 * esponenti veri non devono mai avvicinarsi a CK_FLAT. */
static int ck_exp_plus(int a, int b) {
    if (a >= CK_FLAT || b >= CK_FLAT) return CK_FLAT;
    long long sum = (long long)a + b;
    if (sum > CK_FLAT / 16 || sum < -CK_FLAT / 16) { ck_unsupported("esponenti troppo grandi in uno sviluppo"); return 0; }
    return (int)sum;
}

/* Ritorna una serie con i coefficienti tutti zero. */
static CkSeries ck_ser_make(int den, int low, int count, int end, int exact) {
    CkSeries s = {den, low, count > 0 ? count : 0, exact ? CK_FLAT : end, exact, 0, NULL};
    CkRat zero = {ck_poly_number(ck_num_int(0)), ck_one};
    s.coef = ck_alloc(sizeof *s.coef * (size_t)(s.count + 1));
    if (ck_status != CK_ACCEPTED) s.count = 0;
    for (int i = 0; i < s.count; i++) s.coef[i] = zero;
    return s;
}

/* Ritorna la costante c come serie esatta. */
static CkSeries ck_ser_const(CkRat c) {
    CkSeries s = ck_ser_make(1, 0, c.num.count ? 1 : 0, CK_FLAT, 1);
    if (s.count) s.coef[0] = c;
    return s;
}

/* Ritorna una funzione limitata, di cui non si sa altro: O(1). */
static CkSeries ck_ser_bounded(void) { return ck_ser_make(1, 0, 0, 0, 0); }

/* Toglie i primi coefficienti nulli e, da una serie esatta, gli ultimi: la
 * funzione non cambia. */
static CkSeries ck_ser_trim(CkSeries s) {
    while (s.count > 0 && s.coef[0].num.count == 0) { s.coef++; s.count--; s.low++; }
    while (s.exact && s.count > 0 && s.coef[s.count - 1].num.count == 0) s.count--;
    if (s.count == 0) s.low = s.exact ? 0 : s.end;
    return s;
}

/* 14c-3. Ritorna s con il resto O(t^{end/D}), se end è più basso del suo. */
static CkSeries ck_ser_cut(CkSeries s, int end) {
    if (end >= s.end) return s;
    for (int i = end - s.low > 0 ? end - s.low : 0; i < s.count; i++)
        if (ck_c_has_ell(s.coef[i])) s.logs = 1;
    if (s.low + s.count > end) s.count = end > s.low ? end - s.low : 0;
    s.exact = 0;
    s.end = end;
    if (s.count == 0) s.low = end;
    return s;
}

/* Ritorna s con gli esponenti scritti in unità 1/den, multiplo di s.den. */
static CkSeries ck_ser_rescale(CkSeries s, int den) {
    int k = den / s.den;
    if (k == 1) return s;
    CkSeries r = ck_ser_make(den, s.low * k, s.count ? (s.count - 1) * k + 1 : 0, s.end < CK_FLAT ? s.end * k : CK_FLAT, s.exact);
    for (int i = 0; i < s.count && r.count; i++) r.coef[i * k] = s.coef[i];
    r.logs = s.logs;
    if (s.count == 0) r.low = s.exact ? 0 : r.end;
    return r;
}

/* Porta a e b allo stesso denominatore degli esponenti. Ritorna 0, dopo
 * averlo annotato, se sarebbe troppo grande. */
static int ck_ser_common(CkSeries *a, CkSeries *b) {
    long long den = (long long)a->den / ck_gcd(a->den, b->den) * b->den;
    if (den > CK_MAX_SERIES_DEN) { ck_unsupported("denominatori degli esponenti troppo grandi per il verificatore"); return 0; }
    *a = ck_ser_rescale(*a, (int)den);
    *b = ck_ser_rescale(*b, (int)den);
    return 1;
}

/* Ritorna 1 se un coefficiente di s contiene L. */
static int ck_ser_has_ell(CkSeries s) {
    for (int i = 0; i < s.count; i++)
        if (ck_c_has_ell(s.coef[i])) return 1;
    return 0;
}

/* Ritorna c s. Con c che contiene L, anche il resto prende una potenza di L. */
static CkSeries ck_ser_scale(CkSeries s, CkRat c) {
    if (c.num.count == 0) return ck_ser_const(c);
    CkSeries r = ck_ser_make(s.den, s.low, s.count, s.end, s.exact);
    for (int i = 0; i < r.count; i++) r.coef[i] = ck_c_mul(s.coef[i], c);
    r.logs = s.logs || (!s.exact && ck_c_has_ell(c));
    return ck_ser_trim(r);
}

/* Ritorna s t^{shift/D}. */
static CkSeries ck_ser_shift(CkSeries s, int shift) {
    s.low = ck_exp_plus(s.low, shift);
    s.end = ck_exp_plus(s.end, shift);
    return s;
}

/* 14c-1, 14c-3. Ritorna a + b, oppure a - b se minus è diverso da zero; al
 * più CK_MAX_SERIES coefficienti, gli altri vanno nel resto. */
static CkSeries ck_ser_add(CkSeries a, CkSeries b, int minus) {
    if (!ck_ser_common(&a, &b)) return a;
    int end = a.end < b.end ? a.end : b.end, low = CK_FLAT, top = -CK_FLAT;
    if (a.count) { low = a.low; top = a.low + a.count; }
    if (b.count && b.low < low) low = b.low;
    if (b.count && b.low + b.count > top) top = b.low + b.count;
    if (low > top) low = top = end < CK_FLAT ? end : 0;

    /* La somma per esteso, poi i tagli: al resto, e al numero massimo. */
    CkSeries r = ck_ser_make(a.den, low, top - low, CK_FLAT, 1);
    for (int i = 0; i < r.count; i++) {
        int e = low + i, ia = e - a.low, ib = e - b.low;
        CkRat sum = ia >= 0 && ia < a.count ? a.coef[ia] : r.coef[i];
        if (ib >= 0 && ib < b.count) sum = ck_c_add(sum, b.coef[ib], minus);
        r.coef[i] = sum;
    }
    if (!(a.exact && b.exact)) {
        r = ck_ser_cut(r, end);
        r.exact = 0;
        r.end = end;
    }
    if (r.count > CK_MAX_SERIES) r = ck_ser_cut(r, r.low + CK_MAX_SERIES);
    r.logs = r.logs || a.logs || b.logs;
    return ck_ser_trim(r);
}

/* 14c-2, 14c-3. Ritorna a b. */
static CkSeries ck_ser_mul(CkSeries a, CkSeries b) {
    if (!ck_ser_common(&a, &b)) return a;
    if ((a.exact && a.count == 0) || (b.exact && b.count == 0)) return ck_ser_const(ck_c_num(ck_num_int(0)));
    int va = a.count ? a.low : a.end, vb = b.count ? b.low : b.end, exact = a.exact && b.exact;
    int end = ck_exp_plus(va, b.end), other = ck_exp_plus(vb, a.end), low = ck_exp_plus(va, vb);
    if (other < end) end = other;
    int top = a.count && b.count ? a.low + a.count - 1 + b.low + b.count : low;
    if (top > low + CK_MAX_SERIES) top = low + CK_MAX_SERIES;
    if (!exact && top > end) top = end;
    if (top < low) top = low;

    /* I prodotti dei termini, fino a top: quelli oltre vanno nel resto. */
    CkSeries r = ck_ser_make(a.den, low, top - low, CK_FLAT, 1);
    int dropped = 0;
    for (int i = 0; i < a.count; i++)
        for (int j = 0; j < b.count; j++) {
            int k = a.low + i + b.low + j - low;
            if (a.coef[i].num.count == 0 || b.coef[j].num.count == 0) continue;
            if (k >= r.count) { dropped = 1; continue; }
            r.coef[k] = ck_c_add(r.coef[k], ck_c_mul(a.coef[i], b.coef[j]), 0);
        }
    if (!exact || dropped) {
        r.exact = 0;
        r.end = exact ? top : end;
        r.logs = a.logs || b.logs || (!exact && (ck_ser_has_ell(a) || ck_ser_has_ell(b)));
        for (int i = 0; dropped && i < a.count; i++)
            for (int j = 0; j < b.count; j++)
                if (a.low + i + b.low + j >= top && (ck_c_has_ell(a.coef[i]) || ck_c_has_ell(b.coef[j]))) r.logs = 1;
    }
    return ck_ser_trim(r);
}

/* Toglie da *s i primi coefficienti che valgono zero e mette in *lead il
 * termine principale del primo che resta (14b). Ritorna 1 se c'è e non è
 * zero, 0 se non si sa se lo sia, -1 se non resta nessun coefficiente. */
static int ck_ser_settle(CkSeries *s, CkLead *lead) {
    for (;;) {
        *s = ck_ser_trim(*s);
        if (s->count == 0) return -1;
        *lead = ck_lead(s->coef[0]);
        if (!lead->known) return 0;
        if (!lead->zero) return 1;
        s->coef++;
        s->count--;
        s->low++;
    }
}

/* Come ck_ser_settle(), per chi ha bisogno del termine principale: se non si
 * sa il segno del primo coefficiente il certificato non è controllabile, con
 * il motivo unknown; se una serie con il resto non ha nessun coefficiente è
 * respinto, con il motivo missing, perché l'ordine non basta. Una serie
 * esattamente nulla la lascia a chi chiama. Ritorna 1 se il termine c'è. */
static int ck_ser_head(CkSeries *s, CkLead *lead, const char *unknown, const char *missing) {
    int found = ck_ser_settle(s, lead);
    if (found == 0) ck_unsupported(unknown);
    if (found < 0 && !s->exact) ck_reject(missing);
    return found == 1;
}

/* 14d. LE SERIE DI TAYLOR, L'INVERSO, LE POTENZE
 *
 * Per una funzione g tra quelle di 14d-1 e un argomento w che tende a 0,
 * g(w) = a_0 + a_1 w + ... + a_{K-1} w^{K-1} + O(w^{K}) (teorema di Taylor
 * con il resto di Peano). Se |w| <= C t^{v} L^{m}, con v > 0 l'esponente più
 * basso di w, il resto è O(t^{K v}), con un fattore L^{K m} se w contiene L.
 * La somma si calcola con lo schema di Horner, con le operazioni di 14c.
 *
 * Quanti termini, cioè l'ordine. Se w ha un resto O(t^{E}), non serve
 * andare oltre: K è il più piccolo intero con K v >= E. Se w è esatta,
 * l'ordine N del certificato fissa l'esponente a cui fermarsi, che chi
 * chiama dà come target: N per l'esponenziale, il logaritmo, il seno, il
 * coseno, l'arcotangente e (1 + w)^q; N + e per l'inverso di c t^{e} (1 + w),
 * che dopo la moltiplicazione per t^{-e} ha il resto O(t^{N}). Al più
 * CK_MAX_TAYLOR termini, meno se i coefficienti escono dai numeri del
 * verificatore: il resto lo dice.
 *
 *   14d-1. I coefficienti a_k: e^{w}, 1/k!; ln(1 + w), (-1)^{k+1}/k per
 *          k >= 1; sin w e cos w, (-1)^{j}/(2j+1)! e (-1)^{j}/(2j)!;
 *          arctan w, (-1)^{j}/(2j+1); (1 + w)^{q}, q (q - 1) ... (q - k + 1)
 *          / k!.
 *   14d-2. L'inverso. s = c t^{e} (1 + u), con c t^{e} il termine
 *          principale: c(L) non si annulla per t piccolo (14b), e u, la
 *          serie dei termini successivi divisi per c t^{e}, ha esponenti
 *          positivi e tende a 0. Allora 1/s = c^{-1} t^{-e} (1 + u)^{-1}: il
 *          limite di un quoziente è il quoziente dei termini principali.
 *   14d-3. Le potenze. s^{n} con n intero è un prodotto, o l'inverso di un
 *          prodotto; s^{q} con q non intero è c^{q} t^{e q} (1 + u)^{q}, con
 *          c > 0 perché sia definita; con una radice di indice dispari e
 *          c < 0, -((-c)^{q} t^{e q} (1 + u)^{q}). */

typedef enum { CK_TAYLOR_EXP, CK_TAYLOR_LOG, CK_TAYLOR_SIN, CK_TAYLOR_COS, CK_TAYLOR_ATAN, CK_TAYLOR_BINOMIAL } CkTaylor;

/* 14d-1. Mette in a[k] il coefficiente di w^{k} della serie kind, con
 * l'esponente q per la binomiale, e ritorna quanti ne ha messi. */
static int ck_taylor_coefficients(CkTaylor kind, CkNum q, CkNum *a) {
    CkNum factorial = ck_num_int(1), binomial = ck_num_int(1);
    int count = 0;
    for (int k = 0; k < CK_MAX_TAYLOR; k++) {
        if (k > 0) {
            CkNum next = ck_num_add(q, ck_num_int(1 - k));
            if (!ck_num_mul_fits(factorial, ck_num_int(k), &factorial) || !ck_num_mul_fits(binomial, next, &binomial) ||
                !ck_num_mul_fits(binomial, ck_num_make(1, k), &binomial)) break;
        }
        int sign = (k / 2) % 2 ? -1 : 1;
        CkNum c = ck_num_int(0);
        switch (kind) {
        case CK_TAYLOR_EXP: c = ck_num_inv(factorial); break;
        case CK_TAYLOR_LOG: if (k) c = ck_num_make(k % 2 ? 1 : -1, k); break;
        case CK_TAYLOR_SIN: if (k % 2) c = ck_num_mul(ck_num_int(sign), ck_num_inv(factorial)); break;
        case CK_TAYLOR_COS: if (k % 2 == 0) c = ck_num_mul(ck_num_int(sign), ck_num_inv(factorial)); break;
        case CK_TAYLOR_ATAN: if (k % 2) c = ck_num_make(sign, k); break;
        case CK_TAYLOR_BINOMIAL: c = binomial; break;
        }
        a[count++] = c;
    }
    return count;
}

/* Ritorna g(w) per la funzione kind (14d), con w che tende a 0 e target
 * l'esponente, in unità 1/D di w, a cui fermarsi se w è esatta. */
static CkSeries ck_ser_taylor(CkSeries w, CkTaylor kind, CkNum q, int target) {
    CkNum a[CK_MAX_TAYLOR];
    int terms = ck_taylor_coefficients(kind, q, a);
    w = ck_ser_trim(w);
    if (w.exact && w.count == 0) return ck_ser_rescale(ck_ser_const(ck_c_num(a[0])), w.den);
    int v = w.count ? w.low : w.end, end = w.exact ? target : w.end;
    if (v < 1) { ck_reject("uno sviluppo di Taylor con un argomento che non tende a 0"); return w; }
    if (end < v) end = v;
    int used = end / v + (end % v != 0);
    if (used > terms) used = terms;
    if (used < 1) used = 1;

    /* Horner: a_0 + w (a_1 + w (a_2 + ...)). */
    CkSeries sum = ck_ser_rescale(ck_ser_const(ck_c_num(a[used - 1])), w.den);
    for (int k = used - 2; k >= 0 && ck_status == CK_ACCEPTED; k--)
        sum = ck_ser_add(ck_ser_cut(ck_ser_mul(w, sum), end), ck_ser_rescale(ck_ser_const(ck_c_num(a[k])), w.den), 0);

    /* Il resto di Taylor, O(w^{used}); con le potenze di L se w ne ha. */
    long long rest = (long long)used * v;
    sum = ck_ser_cut(sum, rest >= CK_FLAT ? CK_FLAT : (int)rest);
    sum.exact = 0;
    if (sum.end >= CK_FLAT) sum.end = CK_FLAT;
    sum.logs = sum.logs || w.logs || ck_ser_has_ell(w);
    return sum;
}

/* Toglie da s, che ha il primo coefficiente c diverso da zero, il termine
 * principale: s = c t^{low} (1 + u). Mette u in *u e ritorna c. */
static CkRat ck_ser_unit(CkSeries s, CkSeries *u) {
    CkRat c = s.coef[0], inverse = ck_c_inv(c);
    *u = ck_ser_make(s.den, 1, s.count - 1, ck_exp_plus(s.end, -s.low), s.exact);
    for (int i = 1; i < s.count && i - 1 < u->count; i++) u->coef[i - 1] = ck_c_mul(s.coef[i], inverse);
    u->logs = s.logs || (!s.exact && ck_c_has_ell(c));
    *u = ck_ser_trim(*u);
    return c;
}

/* 14d-2. Mette 1/s in *out e ritorna 1; ritorna -1 se s è esattamente zero,
 * e allora 1/s non ha valori; 0 se il conto non si fa, dopo averlo annotato
 * (ck_ser_head()). positive è 1 se chi chiama sa già che il primo
 * coefficiente di s è un numero positivo. */
static int ck_ser_inverse(CkSeries s, CkSeries *out, int positive) {
    CkLead lead;
    s = ck_ser_trim(s);
    if (s.exact && s.count == 0) return -1;
    if (!positive && !ck_ser_head(&s, &lead, "il segno del primo coefficiente di un divisore non si sa stabilire",
                                  "un divisore non ha un termine principale entro l'ordine dato")) return 0;
    if (positive && s.count == 0) { ck_reject("un divisore non ha un termine principale entro l'ordine dato"); return 0; }
    CkSeries u;
    CkRat c = ck_ser_unit(s, &u);
    CkSeries sum = ck_ser_taylor(u, CK_TAYLOR_BINOMIAL, ck_num_int(-1), ck_goal * s.den + s.low);
    *out = ck_ser_shift(ck_ser_scale(sum, ck_c_inv(c)), -s.low);
    return ck_status == CK_ACCEPTED;
}

/* 14d-3. Mette s^{n} in *out, per n intero; ritorna come ck_ser_inverse(). */
static int ck_ser_power_int(CkSeries s, long long n, CkSeries *out) {
    if (n > CK_MAX_POWER || n < -CK_MAX_POWER) { ck_unsupported("esponente troppo grande per il verificatore"); return 0; }
    if (n < 0) {
        int inverted = ck_ser_inverse(s, &s, 0);
        if (inverted <= 0) return inverted;
        n = -n;
    }
    CkSeries result = ck_ser_const(ck_c_num(ck_num_int(1))), square = s;
    for (; n > 0 && ck_status == CK_ACCEPTED; n /= 2) {
        if (n % 2) result = ck_ser_mul(result, square);
        if (n > 1) square = ck_ser_mul(square, square);
    }
    *out = result;
    return ck_status == CK_ACCEPTED;
}

static int ck_const_power(CkRat c, CkNum q, CkRat *out);

/* 14d-3. Mette s^{q} in *out, per q razionale non intero; odd è 1 per una
 * radice di indice dispari, che vale anche per una base negativa. Ritorna 1;
 * -1 se la potenza non ha valori vicino al punto; 0 se il conto non si fa,
 * dopo averlo annotato. */
static int ck_ser_power(CkSeries s, CkNum q, int odd, CkSeries *out) {
    CkLead lead;
    s = ck_ser_trim(s);
    if (s.exact && s.count == 0) {
        *out = s;
        return q.num > 0 ? 1 : -1;
    }
    if (!ck_ser_head(&s, &lead, "il segno della base di una potenza non si sa stabilire", "la base di una potenza non ha un termine principale entro l'ordine dato"))
        return 0;
    if (lead.side < 0 && !odd) return -1;

    /* c^{q}, con il segno tolto e rimesso per una radice dispari. */
    CkSeries u;
    CkRat c = ck_ser_unit(s, &u), cq;
    if (lead.side < 0) c = ck_c_neg(c);
    if (!ck_const_power(c, q, &cq)) return 0;
    if (lead.side < 0) cq = ck_c_neg(cq);

    /* t^{e q}, con e = low/D: il denominatore degli esponenti che serve. */
    CkNum shift = ck_num_mul(ck_num_make(s.low, s.den), q);
    long long den = (long long)s.den / ck_gcd(s.den, shift.den) * (long long)shift.den;
    if (den > CK_MAX_SERIES_DEN || shift.num > CK_FLAT / 16 || shift.num < -CK_FLAT / 16) { ck_unsupported("denominatori degli esponenti troppo grandi per il verificatore"); return 0; }
    CkSeries sum = ck_ser_rescale(ck_ser_taylor(u, CK_TAYLOR_BINOMIAL, q, ck_goal * s.den), (int)den);
    *out = ck_ser_shift(ck_ser_scale(sum, cq), (int)(shift.num * (den / shift.den)));
    return ck_status == CK_ACCEPTED;
}

/* 14e. LE FUNZIONI DELLE COSTANTI
 *
 * Il valore di una funzione nel numero a cui tende il suo argomento, scritto
 * in modo esatto con le lettere di 14a. Le regole, tutte identità vere:
 *
 *   14e-1. b^{r}, con r = n/d razionale positivo: b^{floor(r)} per la
 *          lettera b^{1/d} elevata al resto, e per un primo b^{floor(r)} è un
 *          numero; con r negativo, 1 / b^{-r};
 *   14e-2. e^{a}, con a una somma di termini r (un razionale) e q ln p:
 *          e^{r} per i p^{q}, perché e^{u + v} = e^{u} e^{v} ed e^{q ln p} =
 *          p^{q}. Ogni altra costante all'esponente non ha scrittura;
 *   14e-3. ln c, con c = r b_1^{k_1} ... un monomio positivo: ln r + k_1 ln
 *          b_1 + ..., perché ln(u v) = ln u + ln v per u, v > 0; ln r si
 *          scompone nei primi, ln(p^{1/m}) = (1/m) ln p, ln(e^{1/m}) = 1/m;
 *   14e-4. c^{q} con c monomio positivo: r^{q} b_1^{k_1 q} ..., perché
 *          (u v)^{q} = u^{q} v^{q} per u, v > 0; poi 14e-1;
 *   14e-5. sin e cos di k pi / 12 con k multiplo di 2 o di 3, cioè degli
 *          angoli multipli di 30 e di 45 gradi: dai triangoli con angoli di
 *          30, 60, 90 gradi e di 45, 45, 90, cos(pi/6) = \sqrt{3}/2,
 *          cos(pi/4) = \sqrt{2}/2, cos(pi/3) = 1/2, e gli altri per simmetria;
 *   14e-6. arctan di 0, \pm 1, \pm \sqrt{3}, \pm \sqrt{3}/3: 0, \pm pi/4,
 *          \pm pi/3, \pm pi/6, gli angoli di cui sono le tangenti.
 *
 * Un argomento fuori da queste forme rende il certificato non controllabile. */

/* 14e-1. Ritorna b^{r} come coefficiente: b è 'p' con il primo prime, oppure
 * il nome di una lettera CONST. */
static CkRat ck_const_base_power(char base, long long prime, CkNum r) {
    /* Un esponente negativo dà l'inverso: e^{-1/6} è 1 / e^{1/6}, non
     * e^{1/6}^{5} / e, che ha lo stesso valore ma un grado più alto (14b-3). */
    if (r.num < 0) return ck_c_inv(ck_const_base_power(base, prime, ck_num_neg(r)));
    __int128 whole = r.num / r.den, rest = r.num - whole * r.den;
    CkRat value = ck_c_num(ck_num_int(1));
    if (whole > CK_MAX_POWER || r.den > CK_MAX_EXPONENT) { ck_unsupported("potenza di una costante troppo grande per il verificatore"); return value; }
    for (__int128 i = 0; i < whole && ck_status == CK_ACCEPTED; i++)
        value = ck_c_mul(value, base == 'p' ? ck_c_num(ck_num_int(prime)) : ck_c_var(ck_const_var(base, prime, 1)));
    for (__int128 i = 0; i < rest && ck_status == CK_ACCEPTED; i++) value = ck_c_mul(value, ck_c_var(ck_const_var(base, prime, (int)r.den)));
    return value;
}

/* Mette in *r il razionale numeratore / denominatore del monomio c, cioè di
 * una frazione di due polinomi di un termine solo, e ritorna 1; ritorna 0 se c
 * non è un monomio. */
static int ck_c_monomial(CkRat c, CkNum *r) {
    if (c.num.count != 1 || c.den.count != 1) return 0;
    *r = ck_num_mul(c.num.term[0].coef, ck_num_inv(c.den.term[0].coef));
    return 1;
}

/* 14e-2. Mette e^{a} in *out e ritorna 1; ritorna 0, dopo averlo annotato, se
 * a non ha la forma voluta. */
static int ck_const_exp(CkRat a, CkRat *out) {
    *out = ck_c_num(ck_num_int(1));
    if (!ck_poly_is_constant(a.den)) { ck_unsupported("l'esponenziale di una costante che il verificatore non sa scrivere"); return 0; }
    CkNum scale = ck_num_inv(a.den.term[0].coef);
    for (int i = 0; i < a.num.count && ck_status == CK_ACCEPTED; i++) {
        const CkTerm *t = &a.num.term[i];
        CkNum q = ck_num_mul(t->coef, scale);
        int letter = -1, letters = 0;
        for (int v = 0; v < ck_var_count; v++)
            if (t->e[v]) { letter = v; letters++; }
        if (letters == 0) *out = ck_c_mul(*out, ck_const_base_power('e', 0, q));
        else if (letters == 1 && t->e[letter] == 1 && ck_vars[letter].kind == CK_VAR_CONST && ck_vars[letter].name == 'l' && ck_vars[letter].position == 1)
            *out = ck_c_mul(*out, ck_const_base_power('p', ck_vars[letter].prime, q));
        else { ck_unsupported("l'esponenziale di una costante che il verificatore non sa scrivere"); return 0; }
    }
    return ck_status == CK_ACCEPTED;
}

/* Aggiunge a *sum times volte la quantità di ogni primo di n, moltiplicata per
 * scale: ln n = somma di e_p ln p, se letters è 1; altrimenti n^{scale} =
 * prodotto dei p^{e_p scale} (14e-3, 14e-4). */
static void ck_prime_parts(__int128 n, CkNum scale, int letters, CkRat *sum) {
    if (n > CK_MAX_FACTORED) { ck_unsupported("numero troppo grande da scomporre in fattori primi"); return; }
    for (long long rest = (long long)n, times; rest > 1 && ck_status == CK_ACCEPTED;) {
        long long p = ck_pop_prime(&rest, &times);
        CkNum amount = ck_num_mul(ck_num_int(times), scale);
        if (letters) *sum = ck_c_add(*sum, ck_c_mul(ck_c_num(amount), ck_c_var(ck_const_var('l', p, 1))), 0);
        else *sum = ck_c_mul(*sum, ck_const_base_power('p', p, amount));
    }
}

/* 14e-3. Mette ln c in *out, per c positiva senza L, e ritorna 1; ritorna 0,
 * dopo averlo annotato, se c non è un monomio o contiene pi. */
static int ck_const_ln(CkRat c, CkRat *out) {
    CkNum r;
    *out = ck_c_num(ck_num_int(0));
    if (!ck_c_monomial(c, &r) || r.num <= 0) { ck_unsupported("il logaritmo di una costante che il verificatore non sa scrivere"); return 0; }
    ck_prime_parts(r.num, ck_num_int(1), 1, out);
    ck_prime_parts(r.den, ck_num_int(-1), 1, out);
    for (int v = 0; v < ck_var_count && ck_status == CK_ACCEPTED; v++) {
        int k = c.num.term[0].e[v] - c.den.term[0].e[v];
        if (!k) continue;
        CkNum share = ck_num_make(k, ck_vars[v].position);
        if (ck_vars[v].name == 'p') *out = ck_c_add(*out, ck_c_mul(ck_c_num(share), ck_c_var(ck_const_var('l', ck_vars[v].prime, 1))), 0);
        else if (ck_vars[v].name == 'e') *out = ck_c_add(*out, ck_c_num(share), 0);
        else { ck_unsupported("il logaritmo di una costante che il verificatore non sa scrivere"); return 0; }
    }
    return ck_status == CK_ACCEPTED;
}

/* 14e-4. Mette c^{q} in *out, per c positiva, e ritorna 1; ritorna 0, dopo
 * averlo annotato, se c non è un monomio. */
static int ck_const_power(CkRat c, CkNum q, CkRat *out) {
    CkNum r;
    *out = ck_c_num(ck_num_int(1));
    if (!ck_c_monomial(c, &r) || r.num <= 0) { ck_unsupported("la potenza di una costante che il verificatore non sa scrivere"); return 0; }
    ck_prime_parts(r.num, q, 0, out);
    ck_prime_parts(r.den, ck_num_neg(q), 0, out);
    for (int v = 0; v < ck_var_count && ck_status == CK_ACCEPTED; v++) {
        int k = c.num.term[0].e[v] - c.den.term[0].e[v];
        if (k) *out = ck_c_mul(*out, ck_const_base_power(ck_vars[v].name, ck_vars[v].prime, ck_num_mul(ck_num_make(k, ck_vars[v].position), q)));
    }
    return ck_status == CK_ACCEPTED;
}

/* Ritorna il numero n/d \sqrt{root} (root 1: il razionale n/d). */
static CkRat ck_const_surd(long long n, long long d, int root) {
    CkRat value = ck_c_num(ck_num_make(n, d));
    return root == 1 ? value : ck_c_mul(value, ck_c_var(ck_const_var('p', root, 2)));
}

/* 14e-5. Mette sin u e cos u in *sine e *cosine, per u = k pi / 12 con k
 * multiplo di 2 o di 3, e ritorna 1; ritorna 0, dopo averlo annotato, per
 * ogni altra costante. cos(k pi/12) per k da 0 a 12, come n/d \sqrt{root};
 * per k da 12 a 24 cos(theta) = cos(2 pi - theta), e sin(theta) =
 * cos(pi/2 - theta). */
static int ck_const_sin_cos(CkRat u, CkRat *sine, CkRat *cosine) {
    static const int table[13][3] = {{1, 1, 1}, {0, 0, 0}, {1, 2, 3}, {1, 2, 2}, {1, 2, 1}, {0, 0, 0}, {0, 1, 1},
                                     {0, 0, 0}, {-1, 2, 1}, {-1, 2, 2}, {-1, 2, 3}, {0, 0, 0}, {-1, 1, 1}};
    CkNum r = ck_num_int(0);
    int pi = ck_const_var('q', 0, 1);

    /* u = r pi: un monomio di pi al primo grado, oppure zero. */
    if (u.num.count && (!ck_c_monomial(u, &r) || ck_poly_is_constant(u.num) || u.num.term[0].e[pi] != 1 || u.den.term[0].e[pi] != 0)) r.den = 0;
    for (int v = 0; v < ck_var_count && u.num.count && r.den; v++)
        if (v != pi && (u.num.term[0].e[v] || u.den.term[0].e[v])) r.den = 0;
    CkNum twelfths = r.den ? ck_num_mul(r, ck_num_int(12)) : r;
    if (!r.den || twelfths.den != 1) { ck_unsupported("seno e coseno di una costante che il verificatore non sa scrivere"); return 0; }
    long long k[2] = {(long long)(((twelfths.num % 24) + 24) % 24), 0};
    k[1] = (6 - k[0] + 24) % 24;
    for (int i = 0; i < 2; i++) {
        long long fold = k[i] <= 12 ? k[i] : 24 - k[i];
        if (!table[fold][1]) { ck_unsupported("seno e coseno di una costante che il verificatore non sa scrivere"); return 0; }
        *(i ? sine : cosine) = ck_const_surd(table[fold][0], table[fold][1], table[fold][2]);
    }
    return 1;
}

/* 14e-6. Mette arctan u in *out e ritorna 1; ritorna 0, dopo averlo
 * annotato, se u non è uno dei numeri di 14e-6. */
static int ck_const_arctan(CkRat u, CkRat *out) {
    static const struct { long long n, d; int root; long long angle; } table[] = {
        {0, 1, 1, 0}, {1, 1, 1, 3}, {1, 1, 3, 4}, {1, 3, 3, 2},
    };
    CkRat pi12 = ck_c_mul(ck_c_var(ck_const_var('q', 0, 1)), ck_c_num(ck_num_make(1, 12)));
    for (size_t i = 0; i < sizeof table / sizeof *table; i++)
        for (int sign = 1; sign >= -1; sign -= 2) {
            if (ck_c_equal(u, ck_const_surd(sign * table[i].n, table[i].d, table[i].root)) != 1) continue;
            *out = ck_c_mul(pi12, ck_c_num(ck_num_int(sign * table[i].angle)));
            return 1;
        }
    ck_unsupported("l'arcotangente di una costante che il verificatore non sa scrivere");
    return 0;
}

/* 14f. LE FUNZIONI VICINO AL PUNTO
 *
 * Ciò che si sa di una funzione vicino al punto, da un lato: che non ha
 * valori per nessun t piccolo, oppure e^{G} S, con S una serie (14c) e G un
 * esponente esatto fatto di potenze negative di t (14g; senza termini G è
 * zero e il fattore manca). Una funzione senza valori rende senza valori
 * ogni espressione che la contiene: il suo calcolo non ha senso in nessun
 * punto vicino.
 *
 * Le regole, per una serie s che non ha il fattore:
 *
 *   14f-1. e^{s}. Se s è O(1), e^{s} lo è: e^{-C} <= e^{s} <= e^{C}, purché
 *          s sia limitata davvero (senza logs). Se il resto di s tende a 0,
 *          tutti i termini con esponente negativo sono noti, e sono il
 *          fattore e^{G} (14g); il termine costante a + b L dà
 *          e^{a} t^{-b} (14e-2: e^{b L} = t^{-b}); il resto P tende a 0, ed
 *          e^{P} è una serie di Taylor.
 *   14f-2. ln s, con s = c t^{e} (1 + u) e c > 0 senza L: ln c - e L +
 *          ln(1 + u). Con c < 0 il logaritmo non ha valori.
 *   14f-3. sin e cos di s che tende a un numero u0 senza L: con s = u0 + w,
 *          sin u0 cos w + cos u0 sin w e cos u0 cos w - sin u0 sin w. Se s
 *          non tende a un numero, il seno e il coseno sono comunque limitati,
 *          tra -1 e 1: O(1). La tangente e la cotangente sono quozienti.
 *   14f-4. arctan s. Se s tende a +infinito o -infinito, arctan s =
 *          \pm pi/2 - arctan(1/s), che vale per ogni s diverso da zero con il
 *          segno di s. Se tende a u0: arctan u0 + arctan(w / (1 + u0 s)),
 *          la formula di sottrazione arctan a - arctan b = arctan((a - b) /
 *          (1 + a b)), valida per a b > -1: qui a b = u0 s tende a u0^2 >= 0,
 *          e 1 + u0 s tende a 1 + u0^2 > 0. Altrimenti arctan s è limitato.
 *   14f-5. arcsin u = 2 arctan(u / (1 + \sqrt{1 - u^2})) e arccos u = pi/2 -
 *          arcsin u, per u tra -1 e 1: con a = arcsin u, tra -pi/2 e pi/2,
 *          tan(a/2) = sin a / (1 + cos a) = u / (1 + \sqrt{1 - u^2}), perché
 *          cos a = \sqrt{1 - u^2}, e a/2 sta tra -pi/4 e pi/4, dove
 *          l'arcotangente inverte la tangente. Fuori da [-1, 1] la radice non
 *          c'è: il dominio è lo stesso.
 *   14f-6. |s| è s o -s con il segno del termine principale; una serie senza
 *          coefficienti noti resta com'è, perché il resto è già un valore
 *          assoluto. */

/* Una funzione vicino al punto, da un lato (vedi in testa a 14f). */
typedef struct {
    int undefined;     /* 1 se non ha valori per nessun t piccolo */
    CkSeries series;   /* S */
    CkSeries growth;   /* G (14g): esatta, con i soli esponenti negativi; senza termini se il fattore manca */
} CkNear;

/* Ritorna la funzione e^{growth} s, senza valori se undefined è 1. */
static CkNear ck_near(CkSeries s, CkSeries growth, int undefined) {
    CkNear v = {undefined, s, growth};
    return v;
}

/* L'esponente nullo: nessun fattore e^{G}. */
static CkSeries ck_no_growth(void) { return ck_ser_const(ck_c_num(ck_num_int(0))); }

/* Ritorna la serie s, senza fattore. */
static CkNear ck_near_series(CkSeries s) { return ck_near(s, ck_no_growth(), 0); }

/* Ritorna una funzione senza valori. */
static CkNear ck_near_nowhere(void) { return ck_near(ck_ser_bounded(), ck_no_growth(), 1); }

/* Ritorna la costante c. */
static CkNear ck_near_const(CkRat c) { return ck_near_series(ck_ser_const(c)); }

/* 14g. IL FATTORE e^{G}: LA SCALA DELLE CRESCITE
 *
 * e^{x} / x^{5} a +infinito non ha una serie in t = 1/x: e^{1/t} cresce più
 * di ogni potenza. Lo si scrive allora e^{G} S, con G = somma di g_i(L)
 * t^{-k_i}, k_i > 0, un esponente esatto. I fatti su cui si regge (è la
 * scala delle crescite dei libri: D. Gruntz, "On computing limits in a
 * symbolic manipulation system", ETH Zurigo 1996; G. H. Hardy, "Orders of
 * infinity", 1910):
 *
 *   14g-1. se H = lambda(L) t^{-k} (1 + o(1)) con k > 0 e lambda(L) ~ c L^{j},
 *          c diverso da zero, allora H tende a +infinito o -infinito con il
 *          segno di c, e per ogni e e d, e^{H} t^{e} L^{d} = exp(H - e L +
 *          d ln L) tende a +infinito o a 0, perché H - e L + d ln L = H (1 +
 *          o(1)): t^{-k} L^{j} cresce più di L e di ln L. e^{H} sta sopra o
 *          sotto ogni potenza di t e di L;
 *   14g-2. somma: se G1 - G2 = H come in 14g-1 con c > 0, e^{G1} S1 +
 *          e^{G2} S2 = e^{G1} (S1 + e^{-H} S2), ed e^{-H} S2 è più piccola di
 *          ogni potenza di t: è un resto O(t^{CK_FLAT}). Se G1 - G2 è zero le
 *          serie si sommano;
 *   14g-3. prodotto e quoziente: e^{G1} S1 e^{G2} S2 = e^{G1 + G2} S1 S2, e
 *          1 / (e^{G} S) = e^{-G} / S;
 *   14g-4. potenze, logaritmo, valore assoluto: (e^{G} S)^{q} = e^{q G}
 *          S^{q}, ln(e^{G} S) = G + ln S, |e^{G} S| = e^{G} |S|, perché
 *          e^{G} > 0;
 *   14g-5. per le funzioni che il fattore non lo trattano si usa solo dove
 *          va: con G che tende a -infinito e^{G} S è più piccola di ogni
 *          potenza di t, una serie O(t^{CK_FLAT}); con G che tende a
 *          +infinito seno e coseno restano limitati, l'arcotangente è
 *          \pm pi/2 - arctan(e^{-G} / S) (14f-4), e e^{e^{G} S} con S < 0 è
 *          più piccola di ogni potenza.
 *
 * Il limite di e^{G} S, con il termine principale di S noto: G tende a
 * +infinito, e allora la funzione tende all'infinito con il segno di S, o a
 * -infinito, e allora tende a 0 (14g-1). */

/* Dove va l'esponente g (14g-1): mette in *dir +1 se tende a +infinito, -1
 * se tende a -infinito, e ritorna 1; ritorna 0 se g vale zero; -1 dopo aver
 * annotato che il segno del suo termine principale non si sa. */
static int ck_growth_direction(CkSeries g, int *dir) {
    CkLead lead;
    int found = ck_ser_settle(&g, &lead);
    if (found < 0) return 0;
    if (found == 0) { ck_unsupported("un esponenziale di cui non si sa se cresce o decresce"); return -1; }
    *dir = lead.side;
    return 1;
}

/* Ritorna e^{g} s: un esponente nullo si toglie, e così quello di una serie
 * esattamente nulla. */
static CkNear ck_near_grown(CkSeries s, CkSeries g) {
    int dir;
    g = ck_ser_trim(g);
    s = ck_ser_trim(s);
    if (!g.exact) { ck_unsupported("un esponente con troppi termini"); return ck_near_series(s); }
    if (ck_growth_direction(g, &dir) <= 0 || (s.exact && s.count == 0)) return ck_near_series(s);
    return ck_near(s, g, 0);
}

/* Ritorna 1 se v ha il fattore e^{G}. */
static int ck_near_grows(CkNear v) { return !v.undefined && v.growth.count > 0; }

/* 14g-5. Se v ha il fattore e G tende a -infinito, ritorna la funzione come
 * serie più piccola di ogni potenza, e *dir = -1; con G che tende a
 * +infinito ritorna v e *dir = +1; senza fattore ritorna v e *dir = 0. */
static CkNear ck_near_plain(CkNear v, int *dir) {
    *dir = 0;
    if (!ck_near_grows(v)) return v;
    ck_growth_direction(v.growth, dir);
    if (*dir < 0) return ck_near_series(ck_ser_make(1, CK_FLAT, 0, CK_FLAT, 0));
    return v;
}

/* 14g-2, 14g-3. a + b, a - b, a b, a / b con il fattore in almeno uno dei due:
 * op è CK_ADD, CK_SUB, CK_MUL o CK_DIV. */
static CkNear ck_near_grown_binary(CkKind op, CkNear a, CkNear b) {
    int dir;
    if (op == CK_MUL || op == CK_DIV) {
        CkSeries factor = b.series;
        if (op == CK_DIV) {
            int inverted = ck_ser_inverse(b.series, &factor, 0);
            if (inverted < 0) return ck_near_nowhere();
            if (inverted == 0) return a;
        }
        return ck_near_grown(ck_ser_mul(a.series, factor), ck_ser_add(a.growth, b.growth, op == CK_DIV));
    }

    /* Una somma con uno zero esatto è l'altro addendo. */
    CkSeries sa = ck_ser_trim(a.series), sb = ck_ser_trim(b.series);
    if (sa.exact && sa.count == 0) return op == CK_SUB ? ck_near_grown(ck_ser_scale(b.series, ck_c_num(ck_num_int(-1))), b.growth) : b;
    if (sb.exact && sb.count == 0) return a;

    /* Chi cresce di più, con la differenza degli esponenti. */
    CkSeries delta = ck_ser_add(a.growth, b.growth, 1);
    int known = ck_growth_direction(delta, &dir);
    if (known < 0) return a;
    if (known == 0) return ck_near_grown(ck_ser_add(a.series, b.series, op == CK_SUB), a.growth);
    CkNear big = dir > 0 ? a : b;
    CkSeries s = dir < 0 && op == CK_SUB ? ck_ser_scale(big.series, ck_c_num(ck_num_int(-1))) : big.series;
    return ck_near_grown(ck_ser_add(s, ck_ser_make(1, CK_FLAT, 0, CK_FLAT, 0), 0), big.growth);
}

/* Ritorna a + b, a - b, a b o a / b, secondo op. */
static CkNear ck_near_binary(CkKind op, CkNear a, CkNear b) {
    CkSeries inverse;
    if (a.undefined) return a;
    if (b.undefined) return b;
    if (ck_near_grows(a) || ck_near_grows(b)) return ck_near_grown_binary(op, a, b);
    if (op == CK_ADD || op == CK_SUB) return ck_near_series(ck_ser_add(a.series, b.series, op == CK_SUB));
    if (op == CK_MUL) return ck_near_series(ck_ser_mul(a.series, b.series));
    int inverted = ck_ser_inverse(b.series, &inverse, 0);
    if (inverted < 0) return ck_near_nowhere();
    return ck_near_series(inverted > 0 ? ck_ser_mul(a.series, inverse) : a.series);
}

/* Divide s, che tende a un numero o a 0 (il resto tende a 0), nei suoi
 * termini con esponente negativo, *negative, esatti perché il resto tende a
 * 0, nel termine costante, *constant, e nel resto della serie, *rest, che
 * tende a 0. */
static void ck_ser_split(CkSeries s, CkSeries *negative, CkRat *constant, CkSeries *rest) {
    int count = s.low < 0 ? -s.low : 0;
    if (count > s.count) count = s.count;
    *negative = ck_ser_make(s.den, s.low, count, CK_FLAT, 1);
    for (int i = 0; i < negative->count; i++) negative->coef[i] = s.coef[i];
    *negative = ck_ser_trim(*negative);
    *rest = s;
    rest->coef += count;
    rest->count -= count;
    rest->low += count;
    *constant = ck_c_num(ck_num_int(0));
    if (rest->count && rest->low == 0) {
        *constant = rest->coef[0];
        rest->coef++;
        rest->count--;
        rest->low++;
    }
    if (rest->count == 0) rest->low = rest->exact ? 0 : rest->end;
}

/* 14f-1. e^{v}. */
static CkNear ck_near_exp(CkNear v) {
    int dir;
    if (v.undefined) return v;

    /* 14g-5: e^{e^{G} S} si sa scrivere solo se va a 0, o se G va a -infinito. */
    if (ck_near_grows(v)) {
        CkLead lead;
        CkSeries s = v.series;
        v = ck_near_plain(v, &dir);
        if (dir > 0) {
            if (ck_ser_settle(&s, &lead) == 1 && lead.side < 0) return ck_near_series(ck_ser_make(1, CK_FLAT, 0, CK_FLAT, 0));
            ck_unsupported("l'esponenziale di una funzione che cresce più di ogni potenza");
            return v;
        }
    }
    CkSeries s = ck_ser_trim(v.series), negative, rest;
    if (s.count == 0 && s.end == 0 && !s.logs) return ck_near_series(ck_ser_bounded());
    if (s.end <= 0) { ck_unsupported("l'esponenziale di una funzione di cui lo sviluppo non dice dove va"); return v; }

    /* Il termine costante a + b L: b razionale, a senza L. */
    CkRat constant, a = ck_c_num(ck_num_int(0)), base;
    CkNum b = ck_num_int(0);
    ck_ser_split(s, &negative, &constant, &rest);
    if (ck_c_has_ell(constant)) {
        if (!ck_poly_is_constant(constant.den)) { ck_unsupported("l'esponenziale di una funzione di L che il verificatore non sa scrivere"); return v; }
        for (int i = 0; i < constant.num.count; i++) {
            CkTerm t = constant.num.term[i];
            CkNum degree = ck_ell_degree(&t), c = ck_num_mul(t.coef, ck_num_inv(constant.den.term[0].coef));
            int others = 0;
            for (int w = 0; w < ck_var_count; w++)
                if (t.e[w] && !(ck_vars[w].kind == CK_VAR_CONST && ck_vars[w].name == 'L' && ck_vars[w].position == 1)) others = 1;
            if (degree.num == 0) {
                CkTerm *piece = ck_alloc(sizeof *piece);
                *piece = t;
                a = ck_c_add(a, (CkRat){{1, piece}, constant.den}, 0);
                continue;
            }
            if (others || degree.num != 1 || degree.den != 1) { ck_unsupported("l'esponenziale di una funzione di L che il verificatore non sa scrivere"); return v; }
            b = ck_num_add(b, c);
        }
    } else {
        a = constant;
    }
    if (!ck_const_exp(a, &base)) return v;

    /* e^{a} t^{-b} e^{P}, con il denominatore degli esponenti che serve. */
    long long den = (long long)rest.den / ck_gcd(rest.den, b.den) * (long long)b.den;
    if (den > CK_MAX_SERIES_DEN || b.num > CK_FLAT / 16 || b.num < -CK_FLAT / 16) { ck_unsupported("denominatori degli esponenti troppo grandi per il verificatore"); return v; }
    CkSeries sum = ck_ser_rescale(ck_ser_scale(ck_ser_taylor(rest, CK_TAYLOR_EXP, ck_num_int(0), ck_goal * rest.den), base), (int)den);
    return ck_near_grown(ck_ser_shift(sum, (int)(-b.num * (den / b.den))), negative);
}

/* 14f-2, 14g-4. ln v. */
static CkNear ck_near_ln(CkNear v) {
    CkLead lead;
    CkSeries s = v.series, u;
    CkRat ln_c;
    if (v.undefined) return v;
    /* Un argomento che vale esattamente zero non ha logaritmo, come uno
     * negativo: ln 0 non è un numero. */
    if (!ck_ser_head(&s, &lead, "il segno dell'argomento di un logaritmo non si sa stabilire", "l'argomento di un logaritmo non ha un termine principale entro l'ordine dato"))
        return s.exact && s.count == 0 && ck_status == CK_ACCEPTED ? ck_near_nowhere() : v;
    if (lead.side < 0) return ck_near_nowhere();
    if (ck_c_has_ell(s.coef[0])) { ck_unsupported("il logaritmo di un coefficiente che contiene L"); return v; }
    CkRat c = ck_ser_unit(s, &u);
    if (!ck_const_ln(c, &ln_c)) return v;

    /* ln c - (low/D) L + ln(1 + u), e con il fattore anche G. */
    CkRat ell = ck_c_mul(ck_c_num(ck_num_make(-s.low, s.den)), ck_c_var(ck_const_var('L', 0, 1)));
    CkSeries sum = ck_ser_add(ck_ser_taylor(u, CK_TAYLOR_LOG, ck_num_int(0), ck_goal * u.den), ck_ser_const(ck_c_add(ln_c, ell, 0)), 0);
    return ck_near_series(ck_near_grows(v) ? ck_ser_add(v.growth, sum, 0) : sum);
}

/* 14f-3, 14g-5. sin v, cos v, tan v, cot v: fn dice quale. */
static CkNear ck_near_trig(CkNear v, CkKind fn) {
    int quotient = fn == CK_TAN || fn == CK_COT, dir;
    CkRat u0, sine, cosine;
    CkSeries negative, w, s, c, inverse;
    if (v.undefined) return v;
    v = ck_near_plain(v, &dir);

    /* Se l'argomento non tende a un numero senza L: limitati, tra -1 e 1. */
    s = ck_ser_trim(v.series);
    int converges = dir <= 0 && s.end > 0 && (s.count == 0 || s.low >= 0);
    if (converges) {
        ck_ser_split(s, &negative, &u0, &w);
        converges = !ck_c_has_ell(u0);
    }
    if (!converges) {
        if (quotient) ck_unsupported("la tangente di qualcosa che non tende a un numero");
        return ck_near_series(ck_ser_bounded());
    }
    if (!ck_const_sin_cos(u0, &sine, &cosine)) return v;
    CkSeries ws = ck_ser_taylor(w, CK_TAYLOR_SIN, ck_num_int(0), ck_goal * w.den), wc = ck_ser_taylor(w, CK_TAYLOR_COS, ck_num_int(0), ck_goal * w.den);
    s = ck_ser_add(ck_ser_scale(wc, sine), ck_ser_scale(ws, cosine), 0);
    c = ck_ser_add(ck_ser_scale(wc, cosine), ck_ser_scale(ws, sine), 1);
    if (fn == CK_SIN) return ck_near_series(s);
    if (fn == CK_COS) return ck_near_series(c);
    int inverted = ck_ser_inverse(fn == CK_TAN ? c : s, &inverse, 0);
    if (inverted < 0) return ck_near_nowhere();
    return ck_near_series(inverted > 0 ? ck_ser_mul(fn == CK_TAN ? s : c, inverse) : s);
}

/* 14f-4, 14g-5. arctan v. */
static CkNear ck_near_arctan(CkNear v) {
    CkRat half_pi = ck_c_mul(ck_c_var(ck_const_var('q', 0, 1)), ck_c_num(ck_num_make(1, 2))), u0, angle;
    CkSeries s, negative, w, inverse, z;
    CkLead lead;
    int dir;
    if (v.undefined) return v;

    /* Verso un infinito: \pm pi/2 - arctan(1/v); con il fattore, 1/v =
     * e^{-G} / S è più piccola di ogni potenza. */
    if (ck_near_grows(v)) {
        s = v.series;
        CkNear plain = ck_near_plain(v, &dir);
        if (dir < 0) return ck_near_arctan(plain);
        if (ck_ser_settle(&s, &lead) != 1) { ck_unsupported("l'arcotangente di un esponenziale di cui non si sa il segno"); return v; }
        return ck_near_series(ck_ser_add(ck_ser_const(lead.side > 0 ? half_pi : ck_c_neg(half_pi)), ck_ser_make(1, CK_FLAT, 0, CK_FLAT, 0), 0));
    }
    s = v.series;
    if (ck_ser_settle(&s, &lead) == 1 && s.low < 0) {
        if (ck_ser_inverse(s, &inverse, 0) <= 0) return v;
        CkSeries sum = ck_ser_taylor(inverse, CK_TAYLOR_ATAN, ck_num_int(0), ck_goal * inverse.den);
        return ck_near_series(ck_ser_add(ck_ser_const(lead.side > 0 ? half_pi : ck_c_neg(half_pi)), sum, 1));
    }

    /* Verso un numero u0: la formula di sottrazione. */
    s = ck_ser_trim(v.series);
    if (s.end <= 0 || (s.count && s.low < 0)) return ck_near_series(ck_ser_bounded());
    ck_ser_split(s, &negative, &u0, &w);
    if (ck_c_has_ell(u0)) return ck_near_series(ck_ser_bounded());
    if (!ck_const_arctan(u0, &angle)) return v;
    CkSeries below = ck_ser_add(ck_ser_const(ck_c_num(ck_num_int(1))), ck_ser_scale(s, u0), 0);
    if (ck_ser_inverse(below, &z, 1) <= 0) return v;
    z = ck_ser_mul(w, z);
    return ck_near_series(ck_ser_add(ck_ser_const(angle), ck_ser_taylor(z, CK_TAYLOR_ATAN, ck_num_int(0), ck_goal * z.den), 0));
}

/* 14f-6, 14g-4. |v|. */
static CkNear ck_near_abs(CkNear v) {
    CkLead lead;
    CkSeries s = v.series;
    if (v.undefined) return v;
    int found = ck_ser_settle(&s, &lead);
    if (found == 0) { ck_unsupported("il segno dell'argomento di un valore assoluto non si sa stabilire"); return v; }
    if (found > 0 && lead.side < 0) s = ck_ser_scale(s, ck_c_num(ck_num_int(-1)));
    return ck_near_grows(v) ? ck_near_grown(s, v.growth) : ck_near_series(s);
}

/* 14d-3, 14g-4. v^{n} per n intero. */
static CkNear ck_near_power_int(CkNear v, long long n) {
    CkSeries result;
    if (v.undefined) return v;
    if (n == 0) return ck_near_const(ck_c_num(ck_num_int(1)));
    int done = ck_ser_power_int(v.series, n, &result);
    if (done < 0) return ck_near_nowhere();
    if (!done) return v;
    return ck_near_grows(v) ? ck_near_grown(result, ck_ser_scale(v.growth, ck_c_num(ck_num_int(n)))) : ck_near_series(result);
}

/* 14d-3, 14g-4. v^{q} per q razionale non intero; odd è 1 per una radice
 * di indice dispari. */
static CkNear ck_near_power(CkNear v, CkNum q, int odd) {
    CkSeries result;
    if (v.undefined) return v;
    int done = ck_ser_power(v.series, q, odd, &result);
    if (done < 0) return ck_near_nowhere();
    if (!done) return v;
    return ck_near_grows(v) ? ck_near_grown(result, ck_ser_scale(v.growth, ck_c_num(q))) : ck_near_series(result);
}

/* 14h. IL VALORE DI UN'ESPRESSIONE
 *
 * La variabile vale la sostituzione del lato in corso: a + t, a - t, t^{-1},
 * -t^{-1}, come serie esatte; oppure, salendo di un piano (D. Gruntz, il
 * "moving up"), x = e^{1/t} a +infinito, -e^{1/t} a -infinito, e^{-1/t} e
 * -e^{-1/t} da destra e da sinistra di 0: e^{G} per \pm 1, con G = \pm 1/t.
 * Anche queste sono biiezioni monotone da un (0, d') all'intorno del lato,
 * con x che tende al punto se e solo se t tende a 0^{+}: il limite non
 * cambia. Con x = e^{1/t} un \ln x vale 1/t e un \ln \ln x vale L: i
 * logaritmi scendono di un piano.
 *
 * Per il punto e per il valore dell'affermazione la variabile non c'è
 * (ck_numbers): il risultato deve essere una serie esatta costante. */

/* Il limite in corso: la variabile, la sua sostituzione, e 1 mentre si
 * calcola un numero del certificato, in cui la variabile non è ammessa. */
static _Thread_local char ck_lim_x;
static _Thread_local CkNear ck_lim_value;
static _Thread_local int ck_numbers;

/* Ritorna il valore di node vicino al punto, dal lato in corso. */
static CkNear ck_lim_eval(const CkNode *node) {
    CkNear a, b;
    CkNum q;
    if (ck_status != CK_ACCEPTED) return ck_near_nowhere();
    switch (node->kind) {
    case CK_NUMBER:
        return ck_near_const(ck_c_num(ck_num_int(node->value)));
    case CK_LETTER:
        if (ck_numbers || node->name != ck_lim_x) { ck_unsupported("nei limiti la sola lettera è la variabile, e un numero non la contiene"); return ck_near_nowhere(); }
        return ck_lim_value;
    case CK_PI:
        return ck_near_const(ck_c_var(ck_const_var('q', 0, 1)));
    case CK_NEG:
        return ck_near_binary(CK_SUB, ck_near_const(ck_c_num(ck_num_int(0))), ck_lim_eval(node->a));
    case CK_ADD: case CK_SUB: case CK_MUL: case CK_DIV:
        a = ck_lim_eval(node->a);
        b = ck_lim_eval(node->b);
        return ck_near_binary(node->kind, a, b);
    case CK_POW: {
        /* Un esponente costante razionale è una potenza (14d-3); ogni altro
         * vuol dire e^{b ln a}, definita dove a > 0. */
        b = ck_lim_eval(node->b);
        a = ck_lim_eval(node->a);
        CkSeries e = ck_ser_trim(b.series);
        int constant = !b.undefined && !ck_near_grows(b) && e.exact && (e.count == 0 || (e.count == 1 && e.low == 0));
        if (constant && ck_c_rational(e.count ? e.coef[0] : ck_c_num(ck_num_int(0)), &q)) {
            if (q.den != 1) return ck_near_power(a, q, 0);
            if (q.num > CK_MAX_POWER || q.num < -CK_MAX_POWER) { ck_unsupported("esponente troppo grande per il verificatore"); return a; }
            return ck_near_power_int(a, (long long)q.num);
        }
        if (a.undefined) return a;
        if (b.undefined) return b;
        return ck_near_exp(ck_near_binary(CK_MUL, b, ck_near_ln(a)));
    }
    case CK_RADICAL:
        /* (root m a): l'indice m è un intero scritto, da 2 in su, come nel
         * capitolo 13. */
        if (node->a->kind != CK_NUMBER || node->a->value < 2 || node->a->value > CK_MAX_EXPONENT) {
            ck_unsupported("radice con un indice che il verificatore non tratta");
            return ck_near_nowhere();
        }
        return ck_near_power(ck_lim_eval(node->b), ck_num_make(1, node->a->value), (int)(node->a->value % 2));
    case CK_EXP:
        return ck_near_exp(ck_lim_eval(node->a));
    case CK_LN:
        return ck_near_ln(ck_lim_eval(node->a));
    case CK_LNABS:
        return ck_near_ln(ck_near_abs(ck_lim_eval(node->a)));
    case CK_ABS:
        return ck_near_abs(ck_lim_eval(node->a));
    case CK_SIN: case CK_COS: case CK_TAN: case CK_COT:
        return ck_near_trig(ck_lim_eval(node->a), node->kind);
    case CK_ATAN:
        return ck_near_arctan(ck_lim_eval(node->a));
    case CK_ARCSIN: case CK_ARCCOS: {
        /* 14f-5: 2 arctan(u / (1 + (1 - u^2)^{1/2})), e pi/2 meno quello.
         * L'argomento si calcola una volta sola: riscritto come albero
         * comparirebbe due volte, e un arcoseno dentro l'altro costerebbe il
         * doppio a ogni livello. */
        CkNear u = ck_lim_eval(node->a), one = ck_near_const(ck_c_num(ck_num_int(1)));
        CkNear root = ck_near_power(ck_near_binary(CK_SUB, one, ck_near_power_int(u, 2)), ck_num_make(1, 2), 0);
        CkNear angle = ck_near_arctan(ck_near_binary(CK_DIV, u, ck_near_binary(CK_ADD, one, root)));
        a = ck_near_binary(CK_MUL, ck_near_const(ck_c_num(ck_num_int(2))), angle);
        if (node->kind == CK_ARCSIN) return a;
        return ck_near_binary(CK_SUB, ck_near_const(ck_c_mul(ck_c_var(ck_const_var('q', 0, 1)), ck_c_num(ck_num_make(1, 2)))), a);
    }
    default:
        ck_unsupported("il certificato usa una parola che i limiti non conoscono");
        return ck_near_nowhere();
    }
}

/* Mette in *value il numero scritto in node, senza la variabile, e ritorna 1;
 * ritorna 0, dopo averlo annotato, se non è un numero. */
static int ck_lim_number(const CkNode *node, CkRat *value) {
    ck_numbers = 1;
    ck_goal = 1;
    CkNear v = ck_lim_eval(node);
    ck_numbers = 0;
    CkSeries s = ck_ser_trim(v.series);
    if (ck_status != CK_ACCEPTED) return 0;
    if (v.undefined || ck_near_grows(v) || !s.exact || s.count > 1 || (s.count == 1 && s.low != 0)) { ck_reject("un numero del certificato non ha un valore"); return 0; }
    *value = s.count ? s.coef[0] : ck_c_num(ck_num_int(0));
    return 1;
}

/* 14i. IL LIMITE DA UN LATO
 *
 * Dal termine principale c(L) t^{e} della serie S di f, con c(L) ~ k
 * L^{d} (14b), e il resto O(t^{E}) con E > e: f = k t^{e} L^{d} (1 + o(1)),
 * perché ogni termine successivo e il resto, divisi per t^{e} L^{d}, sono
 * una potenza positiva di t per una di L, che tende a 0. Quindi f tende
 * all'infinito con il segno di k se e < 0, o e = 0 e d > 0; a 0 se e > 0, o
 * e = 0 e d < 0; a k se e = d = 0. Senza coefficienti noti, f = O(t^{E})
 * tende a 0 se E > 0; se E <= 0 l'ordine del certificato non basta, e il
 * certificato è respinto. Con il fattore e^{G}, 14g-1. */

/* Il limite da un lato. */
typedef enum { CK_SIDE_NOWHERE, CK_SIDE_FINITE, CK_SIDE_PLUS, CK_SIDE_MINUS } CkSideKind;

typedef struct {
    CkSideKind kind;
    CkRat value;   /* CK_SIDE_FINITE: il numero */
} CkSideLimit;

/* Ritorna il limite da un lato della funzione f. */
static CkSideLimit ck_side_limit(CkNear f) {
    CkSideLimit out = {CK_SIDE_FINITE, ck_c_num(ck_num_int(0))};
    CkSeries s = f.series;
    CkLead lead;
    int dir = 0;
    if (f.undefined) { out.kind = CK_SIDE_NOWHERE; return out; }

    /* 14g-1: con il fattore che va a 0 il limite è 0; con quello che va
     * all'infinito conta il segno di S. */
    if (ck_near_grows(f)) ck_growth_direction(f.growth, &dir);
    if (dir < 0) return out;
    int found = ck_ser_settle(&s, &lead);
    if (found == 0) ck_unsupported("il segno del primo coefficiente dello sviluppo non si sa stabilire");
    if (ck_status != CK_ACCEPTED) return out;
    if (found < 0) {
        if (dir == 0 && (s.exact || s.end > 0)) return out;
        ck_reject("lo sviluppo non ha un termine principale entro l'ordine dato");
        return out;
    }
    int e = s.low, d = ck_num_sign(lead.degree);
    if (dir > 0 || e < 0 || (e == 0 && d > 0)) { out.kind = lead.side > 0 ? CK_SIDE_PLUS : CK_SIDE_MINUS; return out; }
    if (e > 0 || d < 0) return out;
    out.value = ck_c_has_ell(s.coef[0]) ? lead.value : s.coef[0];
    return out;
}

/* 14j. LA LETTURA DEL CERTIFICATO E LA VERITÀ DI CIÒ CHE AFFERMA
 *
 * Con i limiti dei lati, ciò che claim dice si decide come in testa al
 * capitolo: due limiti finiti sono uguali se la loro differenza è zero (14a),
 * diversi se 14b lo prova; un infinito non è un numero, +infinito non è
 * -infinito. Se la verità che ne viene non è quella dichiarata il
 * certificato è respinto; se dipende da un confronto che non si sa fare non
 * è controllabile. */

/* Ritorna 1 se i limiti a e b sono uguali, 0 se sono diversi, -1 se non si
 * sa. */
static int ck_sides_equal(CkSideLimit a, CkSideLimit b) {
    if (a.kind != b.kind) return 0;
    return a.kind != CK_SIDE_FINITE ? 1 : ck_c_equal(a.value, b.value);
}

/* Le sostituzioni (14h): il nome nel certificato, il lato, e se è quella che
 * sale di un piano. */
static const struct { const char *word; int side; int moved; } ck_substitutions[] = {
    {"a+t", 1, 0}, {"a-t", -1, 0}, {"1/t", 2, 0}, {"-1/t", -2, 0},
    {"e^(-1/t)", 1, 1}, {"-e^(-1/t)", -1, 1}, {"e^(1/t)", 2, 1}, {"-e^(1/t)", -2, 1},
};

/* Legge e controlla un certificato limit, dalla riga dopo l'intestazione
 * fino a "end" compreso. */
static void ck_check_limit(void) {
    static const char *const claims[] = {"value", "plus", "minus", "unsigned", "none"};
    const CkNode *point = NULL, *function, *value = NULL;
    int infinity = 0, side = 0, claim = -1, truth, sides = 0, wanted[2], kinds[2] = {0, 0}, goals[2] = {1, 1};
    CkRat at = {{0, NULL}, {0, NULL}}, number = at;
    CkSideLimit limit[2] = {{CK_SIDE_NOWHERE, at}, {CK_SIDE_NOWHERE, at}};
    ck_var_count = 0;
    ck_sign_var = -1;
    ck_one = ck_poly_number(ck_num_int(1));

    /* La variabile, il punto, la funzione, ciò che si afferma. */
    ck_next_line();
    int named = ck_word("variable");
    ck_skip();
    if (!named || !isalpha((unsigned char)*ck_cursor) || isalnum((unsigned char)ck_cursor[1])) { ck_reject("certificato scritto male: manca la variabile"); return; }
    ck_lim_x = *ck_cursor++;
    ck_next_line();
    if (!ck_word("point")) { ck_reject("certificato scritto male: manca il punto"); return; }
    if (ck_word("+infinity")) infinity = 1;
    else if (ck_word("-infinity")) infinity = -1;
    else {
        point = ck_read();
        side = ck_word("right") ? 1 : ck_word("left") ? -1 : 0;
    }
    ck_next_line();
    if (!ck_word("function")) { ck_reject("certificato scritto male: manca la funzione"); return; }
    function = ck_read();
    ck_next_line();
    if (!ck_word("claim")) { ck_reject("certificato scritto male: manca ciò che si afferma"); return; }
    for (int i = 0; i < 5 && claim < 0; i++)
        if (ck_word(claims[i])) claim = i;
    if (claim < 0) { ck_reject("certificato scritto male: claim value, plus, minus, unsigned o none"); return; }
    if (claim == 0) value = ck_read();
    truth = ck_read_truth();
    if (ck_status != CK_ACCEPTED) return;

    /* I lati: quelli che il punto vuole, in quest'ordine. */
    wanted[0] = infinity ? 2 * infinity : side ? side : 1;
    wanted[1] = -1;
    int needed = infinity || side ? 1 : 2;
    for (ck_next_line(); ck_status == CK_ACCEPTED && ck_word("side"); ck_next_line()) {
        int kind = -1;
        long long goal = 0;
        int named_side = ck_word("right") ? 1 : ck_word("left") ? -1 : ck_word("infinity") ? 2 * infinity : 0;
        for (int i = 0; i < (int)(sizeof ck_substitutions / sizeof *ck_substitutions) && kind < 0; i++)
            if (ck_word(ck_substitutions[i].word)) kind = i;
        if (sides == needed || !named_side || named_side != wanted[sides]) { ck_reject("certificato scritto male: i lati non sono quelli del punto"); return; }
        if (kind < 0 || !ck_read_integer(&goal) || goal < 1 || goal > CK_MAX_GOAL) { ck_reject("certificato scritto male: un lato vuole la sostituzione e l'ordine"); return; }
        kinds[sides] = kind;
        goals[sides++] = (int)goal;
    }
    if (ck_status != CK_ACCEPTED) return;
    if (!ck_word("end")) { ck_reject("certificato scritto male: voce sconosciuta o \"end\" mancante"); return; }
    if (sides != needed) { ck_reject("certificato scritto male: i lati non sono quelli del punto"); return; }

    /* I numeri del certificato: il punto e il valore. */
    if (point && !ck_lim_number(point, &at)) return;
    if (value && !ck_lim_number(value, &number)) return;

    /* Ogni lato: la sostituzione deve portare quel lato del punto in t ->
     * 0^{+}; quella che sale di un piano, in un punto finito, vuole lo 0. */
    for (int i = 0; i < sides && ck_status == CK_ACCEPTED; i++) {
        int k = kinds[i], sign = ck_substitutions[k].side;
        if (sign != wanted[i] || (ck_substitutions[k].moved && point && ck_c_equal(at, ck_c_num(ck_num_int(0))) != 1)) {
            ck_reject("la sostituzione non porta quel lato del punto in t -> 0+");
            return;
        }
        ck_goal = goals[i];
        if (ck_substitutions[k].moved) {
            /* x = \pm e^{\pm 1/t}: e^{G} per \pm 1, con G = \pm t^{-1}. */
            CkSeries g = ck_ser_make(1, -1, 1, CK_FLAT, 1);
            g.coef[0] = ck_c_num(ck_num_int(point ? -1 : 1));
            ck_lim_value = ck_near(ck_ser_const(ck_c_num(ck_num_int(sign > 0 ? 1 : -1))), g, 0);
        } else if (!point) {
            /* x = 1/t o x = -1/t. */
            CkSeries s = ck_ser_make(1, -1, 1, CK_FLAT, 1);
            s.coef[0] = ck_c_num(ck_num_int(sign > 0 ? 1 : -1));
            ck_lim_value = ck_near_series(s);
        } else {
            /* x = a + t o x = a - t. */
            CkSeries s = ck_ser_make(1, 0, 2, CK_FLAT, 1);
            s.coef[0] = at;
            s.coef[1] = ck_c_num(ck_num_int(sign));
            ck_lim_value = ck_near_series(ck_ser_trim(s));
        }
        limit[i] = ck_side_limit(ck_lim_eval(function));
    }
    if (ck_status != CK_ACCEPTED) return;

    /* La verità di claim: dai lati con valori (14j). */
    int defined = 0, all = 1, some = 0, unknown = 0;
    for (int i = 0; i < sides; i++) {
        if (limit[i].kind == CK_SIDE_NOWHERE) continue;
        defined++;
        int here = claim == 0 ? (limit[i].kind == CK_SIDE_FINITE ? ck_c_equal(limit[i].value, number) : 0)
                 : claim == 1 ? limit[i].kind == CK_SIDE_PLUS
                 : claim == 2 ? limit[i].kind == CK_SIDE_MINUS
                 : claim == 3 ? limit[i].kind != CK_SIDE_FINITE : 1;
        if (here < 0) unknown = 1;
        all = all && here == 1;
        some = some || here == 0;
    }
    if (!defined) { ck_reject("da nessun lato la funzione ha valori: il limite non ha senso"); return; }
    int holds = all ? 1 : some ? 0 : -1;
    if (claim == 4) {
        int same = sides == 2 && defined == 2 ? ck_sides_equal(limit[0], limit[1]) : 1;
        holds = same < 0 ? -1 : !same;
    } else if (unknown && !some) {
        holds = -1;
    }
    if (holds < 0) { ck_unsupported("non si sa confrontare il limite calcolato con quello dell'affermazione"); return; }
    if (holds != truth) ck_reject("i limiti calcolati non danno ciò che il certificato afferma");
}

/* =============================================================================
 * 17. MATRICI
 * ============================================================================
 *
 * Il certificato di un enunciato su matrici di numeri razionali scritte per
 * esteso (capitolo 32 di main.c) è l'enunciato, con la verità che chi lo ha
 * scritto afferma e, per ogni determinante, rango e inversa che l'enunciato
 * nomina, un testimone:
 *
 *     certificate matrices
 *     statement (= (det (matrix 2 2 1 2 3 4)) -2)
 *     claim true
 *     witness lu 1 2 (matrix 2 2 1 0 3 1) (matrix 2 2 1 2 0 -2)
 *     end
 *
 * LA NOTAZIONE
 *
 * Un'espressione vale un numero razionale oppure una matrice di numeri
 * razionali, con almeno una riga e una colonna:
 *
 *     intero               il numero scritto, anche con il meno davanti
 *     (matrix r c e...)    la matrice di r righe e c colonne che ha per
 *                          elementi, riga dopo riga, gli r c numeri e
 *     (identity n)         la matrice n x n con 1 sulla diagonale e 0 altrove
 *     (zero r c)           la matrice r x c di tutti zeri
 *     (neg a)              l'opposto di un numero o di una matrice
 *     (+ a b)  (- a b)     di due numeri, o di due matrici con le stesse
 *                          dimensioni, elemento per elemento
 *     (* a b)              di due numeri; di un numero e di una matrice, in
 *                          uno dei due ordini: ogni elemento per il numero;
 *                          di due matrici con le colonne di a quante le
 *                          righe di b: il prodotto righe per colonne
 *     (/ a b)              il quoziente di due numeri, con b diverso da zero
 *     (^ a k)              con k un intero scritto, non negativo: il prodotto
 *                          di k fattori uguali ad a, numero o matrice
 *                          quadrata; con k = 0 vale 1, o l'identità
 *     (transpose a)        la trasposta della matrice a
 *     (trace a)            la traccia della matrice quadrata a
 *     (det a)              il determinante della matrice quadrata a
 *     (rank a)             il rango della matrice a: la dimensione dello
 *                          spazio generato dalle sue righe
 *     (inv a)              l'inversa della matrice quadrata a, se ne ha una
 *
 * Un'espressione ha un valore solo se lo hanno le sue parti e l'operazione
 * è una di quelle descritte: la somma di due matrici di dimensioni diverse,
 * il determinante di una matrice non quadrata, l'inversa di una matrice
 * singolare non hanno un valore. La voce statement mette in relazione due
 * espressioni:
 *
 *     (= a b)  (neq a b)   tra due numeri, oppure tra due matrici, che sono
 *                          uguali quando hanno le stesse dimensioni e gli
 *                          stessi elementi
 *     (< a b)  (<= a b)    tra due numeri
 *
 * IL TEOREMA
 *
 * Un certificato accettato dimostra che i due membri della voce statement
 * hanno un valore e che tra i due valori la relazione scritta vale, se la
 * voce claim dice true, oppure non vale, se dice false. Nient'altro: non
 * dice come l'enunciato in LaTeX è stato letto, e in particolare non dice
 * quale dimensione sia stata data a un'identità scritta senza pedice.
 *
 * COME LO SI CONTROLLA
 *
 * Con sole somme, prodotti e confronti tra numeri razionali esatti (capitolo
 * 3): nessuna eliminazione, nessuna ricerca di un perno, nessuna scelta.
 *
 *   17a. Le matrici e le operazioni che si fanno da sé: somma, prodotto,
 *        multiplo, trasposta, potenza, traccia. Sono conti finiti e
 *        completi: non c'è nulla da trovare, e quindi nessun testimone.
 *   17b. I testimoni. Un determinante, un rango, un'inversa sono il
 *        risultato di un'eliminazione, che è una ricerca: la fa chi scrive
 *        il certificato, e qui arriva solo ciò che basta a ricontrollarla
 *        moltiplicando. Ogni voce witness serve a un'occorrenza di det, rank
 *        o inv dell'enunciato, nell'ordine in cui la lettura le incontra
 *        (prima quelle dentro, poi quella che le contiene; da sinistra a
 *        destra):
 *
 *            witness inverse W             l'inversa: A W è l'identità
 *            witness lu p1 ... pn L U      il determinante: le righe di A
 *                                          nell'ordine p sono L U
 *            witness rank r C F G H        il rango: A = C F, G A H = I
 *            witness rank 0                il rango della matrice nulla
 *
 *        Perché ognuno basta è scritto accanto al suo controllo.
 *   17c. Il valore di un'espressione, calcolato mentre la si legge.
 *   17d. Le lettere. Con la voce letters gli elementi sono polinomi, e il
 *        certificato dimostra un'uguaglianza per ogni valore delle lettere:
 *        il teorema, e il perché, sono in testa a quel paragrafo. Con la
 *        voce where il certificato parla solo dei valori che non annullano
 *        un polinomio dichiarato: lì si può dividere per lui, e il rango e
 *        l'inversa hanno gli stessi testimoni dei numeri.
 *   17e. L'enunciato tra numeri o matrici: la relazione tra i due membri.
 *   17f. I sistemi lineari: l'enunciato sull'insieme delle soluzioni di
 *        A x = b, con i suoi testimoni (una combinazione delle equazioni,
 *        una soluzione, le matrici G e T). La notazione e il teorema sono in
 *        testa a quel paragrafo.
 *   17g. Le voci del certificato: letters, where, statement, claim, witness;
 *        e i testimoni tutti usati.
 *
 * Le risposte. Respinto: la verità calcolata non è quella dichiarata,
 * un'operazione non è definita, un testimone non supera il suo controllo o
 * non è usato, il testo è scritto male. Non controllabile: un testimone
 * manca, i numeri escono dai 128 bit, una matrice o il conto superano i
 * tetti qui sotto, c'è una parola sconosciuta.
 */

#define CK_MAX_SIDE 4096                /* righe, o colonne, di una matrice */
#define CK_MAX_WHERE_POWER 6            /* esponente del polinomio della voce where fino a cui si cerca se un polinomio lo divide (17d) */
#define CK_MAX_MATRIX_WORK 50000000LL   /* prodotti e confronti tra razionali concessi al conto di un certificato */

/* Una matrice di razionali: rows righe e cols colonne, con gli elementi per
 * righe in at[], nell'arena. Con rows e cols a zero è il risultato di un
 * conto che non si è potuto fare: non ha elementi. */
typedef struct {
    int rows, cols;
    CkNum *at;
} CkMatrix;

/* Il valore di un'espressione: un numero (is_matrix a 0, in number) oppure
 * una matrice (is_matrix a 1, in matrix). */
typedef struct {
    int is_matrix;
    CkNum number;
    CkMatrix matrix;
} CkValue;

/* Il valore che ritorna un conto fermato da un errore, già annotato. */
static const CkValue CK_NO_VALUE = {0, {0, 1}, {0, 0, NULL}};

/* Prodotti e confronti tra razionali già contati per il certificato in corso. */
static _Thread_local long long ck_m_work;

/* Conta amount prodotti o confronti tra razionali. Ritorna 1 se il conto sta
 * ancora nel suo tetto; altrimenti il certificato non si sa controllare, e
 * ritorna 0. */
static int ck_m_spend(long long amount) {
    if (ck_status != CK_ACCEPTED) return 0;
    if (amount > CK_MAX_MATRIX_WORK - ck_m_work) { ck_unsupported("conto sulle matrici troppo lungo per il verificatore"); return 0; }
    ck_m_work += amount;
    return 1;
}

/* 17a. LE MATRICI E LE OPERAZIONI CHE SI FANNO DA SÉ */

/* Ritorna una matrice rows x cols con gli elementi non inizializzati, oppure
 * quella senza elementi dopo aver annotato perché. */
static CkMatrix ck_m_new(long long rows, long long cols) {
    CkMatrix m = {0, 0, NULL};
    if (ck_status != CK_ACCEPTED) return m;
    if (rows < 1 || cols < 1) { ck_reject("una matrice ha almeno una riga e una colonna"); return m; }
    if (rows > CK_MAX_SIDE || cols > CK_MAX_SIDE) { ck_unsupported("matrice troppo grande per il verificatore"); return m; }

    /* Più di un elemento: prima di scriverci si guarda che il blocco sia
     * quello chiesto, e non la riserva di ck_alloc(). */
    CkNum *at = ck_alloc((size_t)rows * (size_t)cols * sizeof *at);
    if (ck_status != CK_ACCEPTED) return m;
    m.rows = (int)rows;
    m.cols = (int)cols;
    m.at = at;
    return m;
}

/* Ritorna l'indirizzo dell'elemento di m nella riga i e colonna j, da zero. */
static CkNum *ck_m_at(CkMatrix m, int i, int j) { return &m.at[(size_t)i * (size_t)m.cols + (size_t)j]; }

/* Ritorna 1 se a e b sono lo stesso numero: le frazioni sono ridotte e con
 * il denominatore positivo, quindi basta confrontarne i campi. */
static int ck_num_same(CkNum a, CkNum b) { return a.num == b.num && a.den == b.den; }

/* Ritorna la matrice rows x cols con value sulla diagonale e zero altrove:
 * la matrice nulla, o l'identità se è quadrata e value è 1. */
static CkMatrix ck_m_diagonal(long long rows, long long cols, long long value) {
    CkMatrix m = ck_m_new(rows, cols);
    for (int i = 0; i < m.rows; i++)
        for (int j = 0; j < m.cols; j++) *ck_m_at(m, i, j) = ck_num_int(i == j ? value : 0);
    return m;
}

/* Ritorna il prodotto righe per colonne a b: l'elemento (i, j) è la somma
 * su k di a(i, k) b(k, j). Chi chiama ha controllato che le colonne di a
 * siano quante le righe di b. */
static CkMatrix ck_m_mul(CkMatrix a, CkMatrix b) {
    CkMatrix r = ck_m_new(a.rows, b.cols);
    if (!ck_m_spend((long long)a.rows * b.cols * a.cols)) return (CkMatrix){0, 0, NULL};
    for (int i = 0; i < r.rows && ck_status == CK_ACCEPTED; i++)
        for (int j = 0; j < r.cols; j++) {
            CkNum sum = ck_num_int(0);
            for (int k = 0; k < a.cols; k++) sum = ck_num_add(sum, ck_num_mul(*ck_m_at(a, i, k), *ck_m_at(b, k, j)));
            *ck_m_at(r, i, j) = sum;
        }
    return r;
}

/* Ritorna 1 se a e b hanno le stesse dimensioni e gli stessi elementi. */
static int ck_m_same(CkMatrix a, CkMatrix b) {
    if (a.rows != b.rows || a.cols != b.cols) return 0;
    for (int i = 0; i < a.rows * a.cols; i++)
        if (!ck_num_same(a.at[i], b.at[i])) return 0;
    return 1;
}

/* Ritorna la somma dei valori a e b, o la differenza se subtract è diverso
 * da zero: tra due numeri, o tra due matrici con le stesse dimensioni. */
static CkValue ck_m_sum(CkValue a, CkValue b, int subtract) {
    if (ck_status != CK_ACCEPTED) return CK_NO_VALUE;
    if (a.is_matrix != b.is_matrix) { ck_reject("somma di un numero e di una matrice"); return CK_NO_VALUE; }
    if (!a.is_matrix) return (CkValue){0, ck_num_add(a.number, subtract ? ck_num_neg(b.number) : b.number), {0, 0, NULL}};
    if (a.matrix.rows != b.matrix.rows || a.matrix.cols != b.matrix.cols) { ck_reject("somma di due matrici di dimensioni diverse"); return CK_NO_VALUE; }
    CkMatrix r = ck_m_new(a.matrix.rows, a.matrix.cols);
    for (int i = 0; i < r.rows * r.cols; i++) r.at[i] = ck_num_add(a.matrix.at[i], subtract ? ck_num_neg(b.matrix.at[i]) : b.matrix.at[i]);
    return (CkValue){1, {0, 1}, r};
}

/* Ritorna il prodotto dei valori a e b, in quest'ordine: di due numeri, di
 * un numero e di una matrice, o di due matrici righe per colonne. */
static CkValue ck_m_product(CkValue a, CkValue b) {
    if (ck_status != CK_ACCEPTED) return CK_NO_VALUE;
    if (!a.is_matrix && !b.is_matrix) return (CkValue){0, ck_num_mul(a.number, b.number), {0, 0, NULL}};
    if (a.is_matrix && b.is_matrix) {
        if (a.matrix.cols != b.matrix.rows) { ck_reject("prodotto di due matrici con dimensioni non compatibili"); return CK_NO_VALUE; }
        return (CkValue){1, {0, 1}, ck_m_mul(a.matrix, b.matrix)};
    }

    /* Un numero per una matrice: ogni elemento per il numero. */
    CkMatrix from = a.is_matrix ? a.matrix : b.matrix, r = ck_m_new(from.rows, from.cols);
    CkNum factor = a.is_matrix ? b.number : a.number;
    if (!ck_m_spend((long long)r.rows * r.cols)) return CK_NO_VALUE;
    for (int i = 0; i < r.rows * r.cols; i++) r.at[i] = ck_num_mul(factor, from.at[i]);
    return (CkValue){1, {0, 1}, r};
}

/* Ritorna il valore a elevato all'intero non negativo power: il prodotto di
 * power fattori uguali ad a, che è un numero o una matrice quadrata. */
static CkValue ck_m_power(CkValue a, long long power) {
    if (ck_status != CK_ACCEPTED) return CK_NO_VALUE;
    if (a.is_matrix && a.matrix.rows != a.matrix.cols) { ck_reject("potenza di una matrice non quadrata"); return CK_NO_VALUE; }
    CkValue result = {a.is_matrix, ck_num_int(1), {0, 0, NULL}};
    if (a.is_matrix) result.matrix = ck_m_diagonal(a.matrix.rows, a.matrix.rows, 1);
    for (long long i = 0; i < power && ck_status == CK_ACCEPTED; i++) result = ck_m_product(result, a);
    return result;
}

/* 17b. I TESTIMONI
 *
 * Le voci witness stanno dopo la voce claim, una per riga. Mentre si legge
 * l'enunciato, ogni det, rank e inv va a prendere la prossima, la controlla
 * e ne ricava il proprio valore; alla fine devono essere state usate tutte
 * (17d). Un testimone è fatto di numeri interi e di matrici scritte: dentro
 * non possono esserci altri determinanti, ranghi o inverse, che vorrebbero
 * a loro volta un testimone. */

static CkValue ck_m_read(void);

/* Il primo testimone non ancora usato, e il punto dell'enunciato da cui la
 * lettura riprende dopo averne letto uno. */
static _Thread_local const char *ck_m_witness, *ck_m_resume;

/* 1 mentre si legge un testimone: lì det, rank e inv non hanno posto. */
static _Thread_local int ck_m_plain;

/* Legge un intero scritto e lo ritorna; se manca, il certificato è scritto
 * male. */
static long long ck_m_integer(void) {
    long long value = 0;
    if (!ck_read_integer(&value)) ck_reject("certificato scritto male: numero intero atteso");
    return value;
}

/* Porta la lettura sul prossimo testimone, che deve essere del tipo kind
 * ("inverse", "lu" o "rank"), subito dopo quella parola. Ritorna 1 se c'è;
 * se manca il certificato non si sa controllare, se è di un altro tipo è
 * sbagliato, e ritorna 0. Chi riceve 1 legge il testimone e poi chiama
 * ck_m_witness_close(). */
static int ck_m_witness_open(const char *kind) {
    if (ck_status != CK_ACCEPTED) return 0;
    ck_m_resume = ck_cursor;
    ck_cursor = ck_m_witness;
    while (isspace((unsigned char)*ck_cursor)) ck_cursor++;
    if (!ck_word("witness")) { ck_unsupported("manca il testimone di un determinante, di un rango o di un'inversa"); return 0; }
    if (!ck_word(kind)) { ck_reject("un testimone non è del tipo che l'enunciato chiede in quel punto"); return 0; }
    ck_m_plain = 1;
    return 1;
}

/* Chiude il testimone appena letto, che deve finire con la sua riga, e
 * riporta la lettura sull'enunciato. */
static void ck_m_witness_close(void) {
    ck_skip();
    if (ck_status == CK_ACCEPTED && *ck_cursor && *ck_cursor != '\n') ck_reject("certificato scritto male: testo in più dopo un testimone");
    ck_m_witness = ck_cursor;
    ck_cursor = ck_m_resume;
    ck_m_plain = 0;
}

/* Legge una matrice di un testimone, che deve avere rows righe e cols
 * colonne. */
static CkMatrix ck_m_witness_matrix(int rows, int cols) {
    CkValue value = ck_m_read();
    if (ck_status == CK_ACCEPTED && (!value.is_matrix || value.matrix.rows != rows || value.matrix.cols != cols))
        ck_reject("una matrice di un testimone non ha le dimensioni che deve avere");
    return ck_status == CK_ACCEPTED ? value.matrix : (CkMatrix){0, 0, NULL};
}

/* L'INVERSA: witness inverse W.
 *
 * Se A e W sono matrici n x n e A W è l'identità, W è l'inversa di A. Da
 * A W = I segue det(A) det(W) = 1 (teorema di Binet), quindi det(A) non è
 * zero e A ha un'inversa; moltiplicando A W = I a sinistra per quell'inversa
 * si ottiene che è proprio W. Basta quindi un prodotto, e da un solo lato:
 * per questo A deve essere quadrata. Una matrice 1 x 2 ha un'inversa destra
 * e non un'inversa. */

/* Ritorna l'inversa della matrice quadrata a, letta dal suo testimone e
 * controllata. */
static CkValue ck_m_inverse(CkValue a) {
    if (ck_status != CK_ACCEPTED) return CK_NO_VALUE;
    if (!a.is_matrix || a.matrix.rows != a.matrix.cols) { ck_reject("inversa di ciò che non è una matrice quadrata"); return CK_NO_VALUE; }
    int n = a.matrix.rows;
    if (!ck_m_witness_open("inverse")) return CK_NO_VALUE;
    CkMatrix w = ck_m_witness_matrix(n, n);
    ck_m_witness_close();
    if (!ck_m_same(ck_m_mul(a.matrix, w), ck_m_diagonal(n, n, 1)) && ck_status == CK_ACCEPTED)
        ck_reject("il testimone di un'inversa non lo è: il prodotto non è l'identità");
    return ck_status == CK_ACCEPTED ? (CkValue){1, {0, 1}, w} : CK_NO_VALUE;
}

/* IL DETERMINANTE: witness lu p1 ... pn L U.
 *
 * Il determinante di una matrice quadrata è la funzione delle sue righe che
 * è lineare in ciascuna, cambia segno quando se ne scambiano due, e vale 1
 * sull'identità. Ne seguono tre fatti dei libri, che qui si citano:
 *
 *   (D1) det(X Y) = det(X) det(Y) (teorema di Binet);
 *   (D2) il determinante di una matrice triangolare è il prodotto degli
 *        elementi della sua diagonale;
 *   (D3) mettere le righe in un altro ordine moltiplica il determinante per
 *        il segno della permutazione: +1 se la si ottiene con un numero pari
 *        di scambi di due righe, -1 se dispari. Quel numero ha la parità del
 *        numero delle inversioni, le coppie i < j con p_i > p_j.
 *
 * Il testimone dà una permutazione p_1, ..., p_n dei numeri da 1 a n e due
 * matrici n x n: L triangolare inferiore con tutti 1 sulla diagonale, U
 * triangolare superiore. Sia B la matrice che ha per riga i la riga p_i di
 * A. Se B = L U, allora
 *
 *     det(B) = det(L) det(U) = 1 * u_11 u_22 ... u_nn      per (D1) e (D2),
 *     det(B) = segno(p) det(A)                              per (D3),
 *
 * e quindi det(A) = segno(p) u_11 u_22 ... u_nn, perché segno(p) vale 1 o
 * -1. Ogni matrice quadrata ha un testimone così, anche se è singolare (U
 * ha allora uno zero sulla diagonale): è ciò che resta dell'eliminazione di
 * Gauss con scambi di righe, che qui non si rifà.
 *
 * I controlli sono quindi cinque, e nessuno è una ricerca: p è una
 * permutazione; L ha la sua forma; U ha la sua forma; L U, calcolato, è B;
 * e il valore è il prodotto scritto qui sopra. */

/* Ritorna il determinante della matrice quadrata a, ricavato dal suo
 * testimone dopo averlo controllato. */
static CkValue ck_m_determinant(CkValue a) {
    if (ck_status != CK_ACCEPTED) return CK_NO_VALUE;
    if (!a.is_matrix || a.matrix.rows != a.matrix.cols) { ck_reject("determinante di ciò che non è una matrice quadrata"); return CK_NO_VALUE; }
    int n = a.matrix.rows;
    if (!ck_m_witness_open("lu")) return CK_NO_VALUE;

    /* La permutazione, poi L e U. Il blocco degli interi si usa solo dopo
     * aver visto che è quello chiesto (ck_alloc()). */
    long long *row = ck_alloc((size_t)n * sizeof *row);
    for (int i = 0; i < n && ck_status == CK_ACCEPTED; i++) row[i] = ck_m_integer();
    CkMatrix l = ck_m_witness_matrix(n, n), u = ck_m_witness_matrix(n, n);
    ck_m_witness_close();
    if (!ck_m_spend((long long)n * n)) return CK_NO_VALUE;

    /* p è una permutazione di 1, ..., n: numeri tra 1 e n, tutti diversi.
     * Il segno conta le inversioni nello stesso giro. */
    int sign = 1;
    for (int i = 0; i < n; i++) {
        if (row[i] < 1 || row[i] > n) { ck_reject("il testimone di un determinante non dà una permutazione delle righe"); return CK_NO_VALUE; }
        for (int j = 0; j < i; j++) {
            if (row[j] == row[i]) { ck_reject("il testimone di un determinante non dà una permutazione delle righe"); return CK_NO_VALUE; }
            if (row[j] > row[i]) sign = -sign;
        }
    }

    /* Le due forme: L con zeri sopra la diagonale e 1 sulla diagonale, U
     * con zeri sotto. */
    for (int i = 0; i < n; i++)
        for (int j = 0; j < n; j++) {
            const CkNum in_l = *ck_m_at(l, i, j), in_u = *ck_m_at(u, i, j);
            if ((j > i && in_l.num != 0) || (j == i && !ck_num_same(in_l, ck_num_int(1)))) {
                ck_reject("il testimone di un determinante non ha L triangolare inferiore con 1 sulla diagonale");
                return CK_NO_VALUE;
            }
            if (j < i && in_u.num != 0) { ck_reject("il testimone di un determinante non ha U triangolare superiore"); return CK_NO_VALUE; }
        }

    /* L U è la matrice con le righe nell'ordine p. */
    CkMatrix product = ck_m_mul(l, u);
    if (ck_status != CK_ACCEPTED) return CK_NO_VALUE;
    for (int i = 0; i < n; i++)
        for (int j = 0; j < n; j++)
            if (!ck_num_same(*ck_m_at(product, i, j), *ck_m_at(a.matrix, (int)row[i] - 1, j))) {
                ck_reject("il testimone di un determinante non torna: L U non è la matrice con le righe permutate");
                return CK_NO_VALUE;
            }

    /* Il segno per la diagonale di U. */
    CkNum determinant = ck_num_int(sign);
    for (int i = 0; i < n; i++) determinant = ck_num_mul(determinant, *ck_m_at(u, i, i));
    return ck_status == CK_ACCEPTED ? (CkValue){0, determinant, {0, 0, NULL}} : CK_NO_VALUE;
}

/* IL RANGO: witness rank r C F G H, oppure witness rank 0.
 *
 * Il rango di A, di m righe e n colonne, è la dimensione dello spazio
 * generato dalle sue righe. Servono due fatti, tutti e due immediati:
 *
 *   (R1) le righe di un prodotto X Y sono combinazioni delle righe di Y:
 *        stanno nello spazio generato dalle righe di Y;
 *   (R2) r righe generano uno spazio di dimensione al più r.
 *
 * Il testimone dichiara il rango r e, se r non è zero, quattro matrici: C di
 * m righe e r colonne, F di r righe e n colonne, G di r righe e m colonne,
 * H di n righe e r colonne.
 *
 *   Al più r. Se A = C F, le righe di A stanno nello spazio generato dalle
 *   r righe di F (R1), che ha dimensione al più r (R2).
 *
 *   Almeno r. Se G A H è l'identità r x r, le r righe di G A sono
 *   indipendenti: una loro combinazione nulla, con i coefficienti in una
 *   riga t, è t (G A) = 0, e moltiplicando a destra per H dà t I = t = 0.
 *   Quelle righe stanno nello spazio generato dalle righe di A (R1), che
 *   contiene quindi r righe indipendenti: ha dimensione almeno r.
 *
 * Con r = 0 non c'è nulla da moltiplicare: lo spazio generato dalle righe
 * ha dimensione zero esattamente quando ogni riga è nulla, e lo si guarda.
 * Ogni matrice di rango r > 0 ha un testimone così: C fatta di r sue
 * colonne indipendenti, F con i coefficienti che scrivono ogni colonna con
 * quelle, e due matrici G e H che un'eliminazione trova.
 *
 * I controlli sono due prodotti con due confronti. Un rango dichiarato più
 * alto del vero non ha un G e un H che passino il secondo; uno più basso
 * non ha un C e un F che passino il primo. */

/* Ritorna il rango della matrice a, dichiarato dal suo testimone e
 * controllato da sopra e da sotto. */
static CkValue ck_m_rank(CkValue a) {
    if (ck_status != CK_ACCEPTED) return CK_NO_VALUE;
    if (!a.is_matrix) { ck_reject("rango di ciò che non è una matrice"); return CK_NO_VALUE; }
    int m = a.matrix.rows, n = a.matrix.cols;
    if (!ck_m_witness_open("rank")) return CK_NO_VALUE;
    long long rank = ck_m_integer();
    if (ck_status == CK_ACCEPTED && (rank < 0 || rank > m || rank > n)) ck_reject("il testimone di un rango dichiara un rango che la matrice non può avere");
    if (ck_status != CK_ACCEPTED) return CK_NO_VALUE;

    /* Rango zero: la matrice nulla, e nessuna matrice nel testimone. */
    if (rank == 0) {
        ck_m_witness_close();
        for (int i = 0; i < m * n; i++)
            if (a.matrix.at[i].num != 0) { ck_reject("il testimone di un rango dichiara zero per una matrice che non è nulla"); return CK_NO_VALUE; }
        return ck_status == CK_ACCEPTED ? (CkValue){0, ck_num_int(0), {0, 0, NULL}} : CK_NO_VALUE;
    }
    int r = (int)rank;
    CkMatrix c = ck_m_witness_matrix(m, r), f = ck_m_witness_matrix(r, n), g = ck_m_witness_matrix(r, m), h = ck_m_witness_matrix(n, r);
    ck_m_witness_close();

    /* Al più r: A = C F. */
    if (!ck_m_same(ck_m_mul(c, f), a.matrix) && ck_status == CK_ACCEPTED) ck_reject("il testimone di un rango non torna: C F non è la matrice");

    /* Almeno r: G A H = I. */
    if (!ck_m_same(ck_m_mul(ck_m_mul(g, a.matrix), h), ck_m_diagonal(r, r, 1)) && ck_status == CK_ACCEPTED)
        ck_reject("il testimone di un rango non torna: G A H non è l'identità");
    return ck_status == CK_ACCEPTED ? (CkValue){0, ck_num_int(r), {0, 0, NULL}} : CK_NO_VALUE;
}

/* 17c. IL VALORE DI UN'ESPRESSIONE
 *
 * L'espressione si calcola mentre la si legge: ogni parentesi è una parola
 * con i suoi operandi, e appena letti gli operandi se ne ha il valore.
 * Un'operazione che non è definita rende il certificato sbagliato: chi l'ha
 * scritto afferma qualcosa di un'espressione che non ha un valore. */

/* Le parole della notazione (vedi la testa del capitolo), nell'ordine di
 * ck_m_words[].
 *
 * Warning: le ultime tre, da CK_M_DET in poi, sono quelle che vogliono un
 * testimone, e ck_m_read() le riconosce dal posto: una parola nuova che ne
 * vuole uno va in fondo, una che non ne vuole prima di CK_M_DET. Una parola
 * nuova vuole il suo caso in ck_m_read() e, se ha senso con le lettere, in
 * ck_l_read() (17d). */
typedef enum {
    CK_M_MATRIX, CK_M_IDENTITY, CK_M_ZERO, CK_M_NEG, CK_M_ADD, CK_M_SUB, CK_M_MUL, CK_M_DIV, CK_M_POWER,
    CK_M_TRANSPOSE, CK_M_TRACE, CK_M_DET, CK_M_RANK, CK_M_INV, CK_M_WORDS
} CkMatrixWord;

/* Le parole, e quanti operandi di ognuna sono espressioni: gli altri
 * argomenti, le dimensioni e l'esponente, sono interi scritti. */
static const struct { const char *word; int operands; } ck_m_words[CK_M_WORDS] = {
    [CK_M_MATRIX] = {"matrix", 0}, [CK_M_IDENTITY] = {"identity", 0}, [CK_M_ZERO] = {"zero", 0}, [CK_M_NEG] = {"neg", 1},
    [CK_M_ADD] = {"+", 2}, [CK_M_SUB] = {"-", 2}, [CK_M_MUL] = {"*", 2}, [CK_M_DIV] = {"/", 2}, [CK_M_POWER] = {"^", 1},
    [CK_M_TRANSPOSE] = {"transpose", 1}, [CK_M_TRACE] = {"trace", 1}, [CK_M_DET] = {"det", 1}, [CK_M_RANK] = {"rank", 1},
    [CK_M_INV] = {"inv", 1},
};

/* Legge la parentesi aperta di un'espressione e la parola che la segue.
 * Ritorna il posto della parola in ck_m_words[], oppure -1 dopo aver
 * annotato l'errore. */
static int ck_m_open(void) {
    if (*ck_cursor != '(') { ck_reject("certificato scritto male: espressione attesa"); return -1; }
    if (ck_depth >= CK_MAX_DEPTH) { ck_unsupported("espressione con troppe parentesi una dentro l'altra"); return -1; }
    const char *word = ++ck_cursor;
    while (*ck_cursor && !isspace((unsigned char)*ck_cursor) && *ck_cursor != '(' && *ck_cursor != ')') ck_cursor++;
    size_t length = (size_t)(ck_cursor - word);
    int op = 0;
    while (op < CK_M_WORDS && (strlen(ck_m_words[op].word) != length || strncmp(ck_m_words[op].word, word, length) != 0)) op++;
    if (op == CK_M_WORDS) { ck_unsupported("il certificato usa un operatore che il verificatore non conosce"); return -1; }
    return op;
}

/* Legge la parentesi chiusa di un'espressione. */
static void ck_m_shut(void) {
    ck_skip();
    if (*ck_cursor != ')') ck_reject("certificato scritto male: parentesi chiusa attesa");
    else ck_cursor++;
}

/* Legge l'espressione che comincia in ck_cursor e ne ritorna il valore
 * (vedi la notazione in testa al capitolo). Dopo un errore il valore non ha
 * significato, e ck_status dice quale. */
static CkValue ck_m_read(void) {
    CkValue operand[2] = {CK_NO_VALUE, CK_NO_VALUE}, value = CK_NO_VALUE;
    long long integer;
    if (ck_status != CK_ACCEPTED) return CK_NO_VALUE;

    /* Un numero intero. */
    if (ck_read_integer(&integer)) return (CkValue){0, ck_num_int(integer), {0, 0, NULL}};

    /* Una parentesi: la parola. */
    int op = ck_m_open();
    if (op < 0) return CK_NO_VALUE;
    if (ck_m_plain && op >= CK_M_DET) { ck_reject("un testimone si scrive senza determinanti, ranghi e inverse"); return CK_NO_VALUE; }

    /* Gli operandi che sono espressioni. */
    ck_depth++;
    for (int i = 0; i < ck_m_words[op].operands; i++) operand[i] = ck_m_read();
    const CkValue a = operand[0], b = operand[1];

    /* Il valore, secondo la parola. */
    switch (op) {
    case CK_M_MATRIX: {
        long long rows = ck_m_integer(), cols = ck_m_integer();
        CkMatrix m = ck_m_new(rows, cols);
        for (int i = 0; i < m.rows * m.cols && ck_status == CK_ACCEPTED; i++) {
            CkValue element = ck_m_read();
            if (element.is_matrix) ck_reject("un elemento di una matrice deve essere un numero");
            m.at[i] = element.number;
        }
        value = (CkValue){1, {0, 1}, m};
        break;
    }
    case CK_M_IDENTITY: {
        long long side = ck_m_integer();
        value = (CkValue){1, {0, 1}, ck_m_diagonal(side, side, 1)};
        break;
    }
    case CK_M_ZERO: {
        long long rows = ck_m_integer(), cols = ck_m_integer();
        value = (CkValue){1, {0, 1}, ck_m_diagonal(rows, cols, 0)};
        break;
    }
    case CK_M_NEG:
        value = ck_m_product((CkValue){0, ck_num_int(-1), {0, 0, NULL}}, a);
        break;
    case CK_M_ADD: case CK_M_SUB:
        value = ck_m_sum(a, b, op == CK_M_SUB);
        break;
    case CK_M_MUL:
        value = ck_m_product(a, b);
        break;
    case CK_M_DIV:
        if (ck_status != CK_ACCEPTED) break;
        if (a.is_matrix || b.is_matrix) ck_reject("divisione che non è tra due numeri");
        else if (b.number.num == 0) ck_reject("divisione per zero");
        else value = (CkValue){0, ck_num_mul(a.number, ck_num_inv(b.number)), {0, 0, NULL}};
        break;
    case CK_M_POWER: {
        long long power = ck_m_integer();
        if (power < 0) ck_reject("esponente negativo: una potenza negativa si scrive come potenza dell'inversa");
        else if (power > CK_MAX_POWER) ck_unsupported("esponente troppo grande per il verificatore");
        else value = ck_m_power(a, power);
        break;
    }
    case CK_M_TRANSPOSE: {
        if (ck_status != CK_ACCEPTED) break;
        if (!a.is_matrix) { ck_reject("trasposta di un numero"); break; }
        CkMatrix t = ck_m_new(a.matrix.cols, a.matrix.rows);
        for (int i = 0; i < t.rows; i++)
            for (int j = 0; j < t.cols; j++) *ck_m_at(t, i, j) = *ck_m_at(a.matrix, j, i);
        value = (CkValue){1, {0, 1}, t};
        break;
    }
    case CK_M_TRACE: {
        CkNum trace = ck_num_int(0);
        if (ck_status != CK_ACCEPTED) break;
        if (!a.is_matrix || a.matrix.rows != a.matrix.cols) { ck_reject("traccia di ciò che non è una matrice quadrata"); break; }
        for (int i = 0; i < a.matrix.rows; i++) trace = ck_num_add(trace, *ck_m_at(a.matrix, i, i));
        value = (CkValue){0, trace, {0, 0, NULL}};
        break;
    }
    case CK_M_DET:
        value = ck_m_determinant(a);
        break;
    case CK_M_RANK:
        value = ck_m_rank(a);
        break;
    case CK_M_INV:
        value = ck_m_inverse(a);
        break;
    }
    ck_depth--;
    ck_m_shut();
    return ck_status == CK_ACCEPTED ? value : CK_NO_VALUE;
}

/* 17d. LE LETTERE
 *
 * Un certificato può dichiarare delle lettere, con la voce letters prima
 * dell'enunciato:
 *
 *     certificate matrices
 *     letters k
 *     statement (= (det (matrix 2 2 k 1 1 k)) (- (^ k 2) 1))
 *     claim true
 *     end
 *
 * Allora un'espressione vale un polinomio nelle lettere, a coefficienti
 * razionali, oppure una matrice di polinomi, e il certificato accettato
 * dimostra: PER OGNI VALORE REALE DATO ALLE LETTERE, i due membri hanno un
 * valore e i due valori sono uguali. È il teorema che serve a chi vuole
 * mettere un polinomio al posto di un determinante dentro un altro
 * enunciato.
 *
 * Perché. I due membri si calcolano come polinomi (capitolo 4), con sole
 * somme e prodotti, e si accetta solo se risultano lo stesso polinomio. Dare
 * un valore alle lettere rispetta somme e prodotti: il valore di p + q è la
 * somma dei valori, quello di p q il prodotto. Quindi ogni operazione fatta
 * qui sui polinomi, guardata dopo aver dato i valori, è la stessa operazione
 * fatta sui numeri, e due polinomi uguali danno numeri uguali. Vale per le
 * somme, i prodotti, i multipli, le trasposte, le potenze e le tracce, che
 * sono somme e prodotti di elementi. E vale per il determinante, perché qui
 * lo si calcola con la sua definizione, che è ancora una somma di prodotti
 * di elementi (formula di Leibniz):
 *
 *     det(A) = la somma, su tutte le permutazioni p di 1, ..., n, di
 *              segno(p) a_{1 p_1} a_{2 p_2} ... a_{n p_n},
 *
 * con il segno di (D3), contato dalle inversioni. Non c'è nulla da cercare,
 * e nessun testimone: è un conto finito e completo, di n! prodotti. Cresce
 * in fretta, e oltre il tetto del conto la risposta è "non so controllarlo".
 * Il testimone L U delle matrici di numeri evita quel costo, ma con le
 * lettere chiederebbe di dividere per polinomi che per qualche valore si
 * annullano.
 *
 * Che cosa non c'è con le sole lettere, e allora il certificato non si sa
 * controllare: il rango e l'inversa, che dipendono dal valore delle lettere
 * e non sono un polinomio; una divisione per qualcosa che non sia un numero;
 * una relazione diversa da =; una verità dichiarata diversa da true. Due
 * polinomi diversi non dicono che i due membri siano diversi per ogni
 * valore, e un'uguaglianza che non torna è respinta.
 *
 * LA VOCE WHERE. Il rango e l'inversa di una matrice con una lettera, e le
 * soluzioni di un sistema con una lettera, cambiano con il valore della
 * lettera, ma solo in pochi valori: fuori da quelli sono dati dalle stesse
 * formule. Un certificato lo dice con una voce in più, dopo letters:
 *
 *     certificate matrices
 *     letters k
 *     where (- (^ k 2) 1)
 *     statement (= (inv (matrix 2 2 k 1 1 k)) (* (/ 1 (- (^ k 2) 1)) (matrix 2 2 k -1 -1 k)))
 *     claim true
 *     witness inverse (* (/ 1 (- (^ k 2) 1)) (matrix 2 2 k -1 -1 k))
 *     end
 *
 * La voce scrive un polinomio D nelle lettere, che non è il polinomio nullo,
 * e allora il certificato accettato dimostra il suo enunciato PER OGNI VALORE
 * REALE DELLE LETTERE CHE NON ANNULLA D, e non dice nulla degli altri. In
 * cambio, tra quei valori si può fare di più.
 *
 *   - Dividere per D, e per ogni polinomio q che divide una potenza di D:
 *     se q c = D^j per un polinomio c, dove D non si annulla non si annulla
 *     nemmeno q (il loro prodotto non è zero), e 1 / q = c / D^j. Per questo
 *     un valore è una matrice di polinomi divisa per una potenza di D
 *     (CkForm), e le operazioni portano con sé l'esponente: le somme a
 *     denominatore comune, i prodotti sommando gli esponenti. Dare un valore
 *     alle lettere rispetta ancora somme, prodotti e, tra quei valori,
 *     queste divisioni: ciò che qui risulta uguale è uguale in ogni punto.
 *   - Dire "diverso in ogni punto": due valori lo sono quando, portati allo
 *     stesso denominatore, in un posto la differenza dei numeratori divide
 *     una potenza di D, e quindi non si annulla (ck_l_compare()).
 *   - Nominare il rango e l'inversa, con gli stessi testimoni dei numeri
 *     (17b): le uguaglianze A = C F, G A H = I, A W = I, controllate qui tra
 *     valori con le lettere, valgono in ogni punto, e in ogni punto sono le
 *     uguaglianze tra matrici di numeri da cui 17b ricava il rango e
 *     l'inversa.
 *
 * Il polinomio nullo come voce where è respinto: nessun valore lo rende
 * diverso da zero, il certificato non direbbe nulla, e con lui ogni
 * polinomio "dividerebbe" e ogni controllo passerebbe. Senza la voce where
 * il polinomio è 1, e tutto è come sopra: si divide solo per un numero. */

/* Le lettere della voce letters, nell'ordine in cui sono scritte: la
 * lettera ck_m_letter[v] è l'indeterminata v dei polinomi. ck_m_letters a
 * zero vuol dire che il certificato non ne dichiara. */
static _Thread_local int ck_m_letters;
static _Thread_local char ck_m_letter[CK_MAX_VARS];

/* Il polinomio della voce where (17d), che i valori delle lettere non
 * annullano; il numero 1 se la voce non c'è. Non è mai il polinomio nullo.
 * ck_m_has_where dice se la voce c'è. */
static _Thread_local CkPoly ck_m_where;
static _Thread_local int ck_m_has_where;

/* Il valore di un'espressione con le lettere: un polinomio (rows e cols a
 * zero, il polinomio in at[0]) oppure una matrice di polinomi di rows righe
 * e cols colonne, per righe in at[], nell'arena; il tutto diviso per il
 * polinomio della voce where elevato a scale (17d). Senza quella voce scale
 * è sempre zero, e il valore sono i polinomi. Con at a NULL è il risultato
 * di un conto fermato da un errore, già annotato. */
typedef struct {
    int rows, cols;
    CkPoly *at;
    int scale;
} CkForm;

static const CkForm CK_NO_FORM = {0, 0, NULL, 0};

/* Ritorna una matrice di polinomi rows x cols con gli elementi non
 * inizializzati, oppure il valore senza elementi dopo aver annotato perché. */
static CkForm ck_l_new(long long rows, long long cols) {
    if (ck_status != CK_ACCEPTED) return CK_NO_FORM;
    if (rows < 1 || cols < 1) { ck_reject("una matrice ha almeno una riga e una colonna"); return CK_NO_FORM; }
    if (rows > CK_MAX_SIDE || cols > CK_MAX_SIDE) { ck_unsupported("matrice troppo grande per il verificatore"); return CK_NO_FORM; }
    CkPoly *at = ck_alloc((size_t)rows * (size_t)cols * sizeof *at);
    return ck_status == CK_ACCEPTED ? (CkForm){(int)rows, (int)cols, at, 0} : CK_NO_FORM;
}

/* Ritorna il valore che è il solo polinomio p. */
static CkForm ck_l_scalar(CkPoly p) {
    CkPoly *at = ck_alloc(sizeof *at);
    if (ck_status != CK_ACCEPTED) return CK_NO_FORM;
    at[0] = p;
    return (CkForm){0, 0, at, 0};
}

/* Ritorna quanti polinomi ha il valore f: uno, o gli elementi della matrice. */
static int ck_l_size(CkForm f) { return f.rows ? f.rows * f.cols : 1; }

/* Ritorna un valore della stessa forma di f, un polinomio o una matrice
 * delle stesse dimensioni, con gli elementi da riempire. */
static CkForm ck_l_like(CkForm f) {
    return f.rows ? ck_l_new(f.rows, f.cols) : ck_l_scalar(ck_poly_number(ck_num_int(0)));
}

/* Ritorna la matrice rows x cols con value sulla diagonale e zero altrove. */
static CkForm ck_l_diagonal(long long rows, long long cols, long long value) {
    CkForm m = ck_l_new(rows, cols);
    for (int i = 0; i < m.rows; i++)
        for (int j = 0; j < m.cols; j++) m.at[i * m.cols + j] = ck_poly_number(ck_num_int(i == j ? value : 0));
    return m;
}

/* Ritorna lo stesso valore di f scritto con il polinomio della voce where
 * elevato a scale, che non è meno di f.scale, a denominatore: i polinomi di
 * f moltiplicati per la potenza che manca. Serve a sommare e a confrontare
 * due valori: con lo stesso denominatore si guardano i numeratori. */
static CkForm ck_l_lift(CkForm f, int scale) {
    if (ck_status != CK_ACCEPTED || !f.at || scale == f.scale) return f;
    CkForm r = ck_l_like(f);
    if (!ck_m_spend((long long)ck_l_size(f) * (scale - f.scale))) return CK_NO_FORM;
    for (int i = 0; r.at && i < ck_l_size(r); i++) {
        r.at[i] = f.at[i];
        for (int k = f.scale; k < scale; k++) r.at[i] = ck_poly_mul(r.at[i], ck_m_where);
    }
    r.scale = scale;
    return ck_status == CK_ACCEPTED ? r : CK_NO_FORM;
}

/* Ritorna a + b, o a - b se minus è diverso da zero: tra due polinomi, o
 * tra due matrici con le stesse dimensioni. */
static CkForm ck_l_sum(CkForm a, CkForm b, int minus) {
    if (ck_status != CK_ACCEPTED) return CK_NO_FORM;
    if (!a.rows != !b.rows) { ck_reject("somma di un numero e di una matrice"); return CK_NO_FORM; }
    if (a.rows != b.rows || a.cols != b.cols) { ck_reject("somma di due matrici di dimensioni diverse"); return CK_NO_FORM; }
    int scale = a.scale > b.scale ? a.scale : b.scale;
    a = ck_l_lift(a, scale);
    b = ck_l_lift(b, scale);
    CkForm r = ck_l_like(a);
    for (int i = 0; ck_status == CK_ACCEPTED && i < ck_l_size(r); i++) r.at[i] = ck_poly_add(a.at[i], b.at[i], minus);
    r.scale = scale;
    return ck_status == CK_ACCEPTED ? r : CK_NO_FORM;
}

/* Ritorna il prodotto a b, in quest'ordine: di due polinomi, di un polinomio
 * e di una matrice (ogni elemento per il polinomio), o di due matrici righe
 * per colonne. I denominatori si moltiplicano. */
static CkForm ck_l_product(CkForm a, CkForm b) {
    if (ck_status != CK_ACCEPTED) return CK_NO_FORM;
    if (!a.rows || !b.rows) {
        CkForm from = a.rows ? a : b, r = ck_l_like(from);
        CkPoly factor = a.rows ? b.at[0] : a.at[0];
        if (!ck_m_spend(ck_l_size(from))) return CK_NO_FORM;
        for (int i = 0; i < ck_l_size(r); i++) r.at[i] = ck_poly_mul(factor, from.at[i]);
        r.scale = a.scale + b.scale;
        return r;
    }
    if (a.cols != b.rows) { ck_reject("prodotto di due matrici con dimensioni non compatibili"); return CK_NO_FORM; }
    CkForm r = ck_l_new(a.rows, b.cols);
    if (!ck_m_spend((long long)a.rows * b.cols * a.cols)) return CK_NO_FORM;
    for (int i = 0; i < r.rows && ck_status == CK_ACCEPTED; i++)
        for (int j = 0; j < r.cols; j++) {
            CkPoly sum = ck_poly_number(ck_num_int(0));
            for (int k = 0; k < a.cols; k++) sum = ck_poly_add(sum, ck_poly_mul(a.at[i * a.cols + k], b.at[k * b.cols + j]), 0);
            r.at[i * r.cols + j] = sum;
        }
    r.scale = a.scale + b.scale;
    return r;
}

/* Se il polinomio q, che non è nullo, divide una potenza del polinomio della
 * voce where, con un esponente fino a CK_MAX_WHERE_POWER, mette in *cofactor
 * il quoziente e in *power il più piccolo esponente che va bene, e ritorna 1:
 * q per *cofactor è il polinomio della voce where elevato a *power.
 * Altrimenti ritorna 0. Senza la voce where quel polinomio è 1, e la
 * risposta è 1 solo per un numero.
 *
 * A che cosa serve: se q divide una potenza di un polinomio, in ogni punto
 * in cui quel polinomio non si annulla non si annulla nemmeno q, perché lì
 * il loro prodotto con il quoziente non è zero. È il solo modo in cui il
 * verificatore conclude che un polinomio con le lettere è diverso da zero. */
static int ck_l_divides_where(CkPoly q, CkPoly *cofactor, int *power) {
    CkPoly raised = ck_poly_number(ck_num_int(1));
    for (int j = 0; j <= CK_MAX_WHERE_POWER && ck_status == CK_ACCEPTED; j++) {
        if (ck_poly_divides(q, raised, cofactor)) { *power = j; return ck_status == CK_ACCEPTED; }
        if (!ck_m_has_where) break;
        raised = ck_poly_mul(raised, ck_m_where);
    }
    return 0;
}

/* Ritorna 1 / b per il numero b, che non è una matrice: b è un polinomio q
 * diviso per una potenza di quello della voce where, e si può dividere per
 * lui solo se q divide a sua volta una potenza di quel polinomio
 * (ck_l_divides_where()): allora non si annulla in nessuno dei punti di cui
 * il certificato parla. */
static CkForm ck_l_reciprocal(CkForm b) {
    CkPoly cofactor;
    int power = 0;
    if (ck_status != CK_ACCEPTED) return CK_NO_FORM;
    if (b.at[0].count == 0) { ck_reject("divisione per zero"); return CK_NO_FORM; }
    if (!ck_l_divides_where(b.at[0], &cofactor, &power)) {
        ck_unsupported("con le lettere il verificatore divide solo per un numero o, con la voce where, per un polinomio che divide una potenza di quello dichiarato");
        return CK_NO_FORM;
    }

    /* 1 / (q / D^e) = D^e / q = D^e cofactor / D^power. */
    CkForm r = ck_l_scalar(cofactor);
    for (int k = 0; k < b.scale; k++) r.at[0] = ck_poly_mul(r.at[0], ck_m_where);
    r.scale = power;
    return ck_status == CK_ACCEPTED ? r : CK_NO_FORM;
}

/* Come stanno due valori con le lettere uno rispetto all'altro, nei punti di
 * cui il certificato parla: uguali in tutti, diversi in tutti, oppure né
 * l'uno né l'altro (o non si sa dire). */
typedef enum { CK_SAME, CK_APART, CK_MIXED } CkCompared;

/* Confronta i valori a e b, tutti e due numeri o matrici con le stesse
 * dimensioni (lo controlla chi chiama), e ritorna come stanno.
 *
 * Portati allo stesso denominatore, sono uguali in ogni punto se hanno gli
 * stessi polinomi a numeratore. Sono diversi in ogni punto se in un posto la
 * differenza dei numeratori divide una potenza del polinomio della voce
 * where: lì non si annulla mai (ck_l_divides_where()). Senza lettere i
 * polinomi sono numeri, e i casi sono solo i primi due: un numero diverso da
 * zero divide 1. */
static CkCompared ck_l_compare(CkForm a, CkForm b) {
    CkPoly cofactor;
    int scale = a.scale > b.scale ? a.scale : b.scale, power = 0, same = 1;
    a = ck_l_lift(a, scale);
    b = ck_l_lift(b, scale);
    if (ck_status != CK_ACCEPTED) return CK_MIXED;
    for (int i = 0; i < ck_l_size(a); i++) {
        if (ck_poly_equal(a.at[i], b.at[i])) continue;
        same = 0;
        if (ck_l_divides_where(ck_poly_add(a.at[i], b.at[i], 1), &cofactor, &power)) return CK_APART;
    }
    return same ? CK_SAME : CK_MIXED;
}

/* Aggiunge a *sum i termini della formula di Leibniz della matrice quadrata
 * a in cui le righe prima di row hanno già scelto le colonne p[0], ...,
 * p[row - 1], tutte diverse, e product è il prodotto degli elementi scelti.
 *
 * Ogni permutazione si incontra una volta sola: la riga row prova, una per
 * una, tutte le colonne che le righe prima non hanno preso, e quando le
 * righe sono finite p è una permutazione, diversa per ogni strada. Una
 * colonna il cui elemento è il polinomio nullo si salta: tutti i termini
 * che passano di lì sono nulli. Il segno si conta alla fine, dalle
 * inversioni di p. */
static void ck_l_leibniz(CkForm a, int row, int *p, CkPoly product, CkPoly *sum) {
    int n = a.rows;
    if (ck_status != CK_ACCEPTED) return;
    if (row == n) {
        int sign = 1;
        for (int i = 0; i < n; i++)
            for (int j = 0; j < i; j++)
                if (p[j] > p[i]) sign = -sign;
        *sum = ck_poly_add(*sum, product, sign < 0);
        return;
    }
    for (int c = 0; c < n; c++) {
        int taken = 0;
        for (int i = 0; i < row; i++) taken |= p[i] == c;
        if (taken || a.at[row * n + c].count == 0) continue;
        if (!ck_m_spend(n)) return;
        p[row] = c;
        ck_l_leibniz(a, row + 1, p, ck_poly_mul(product, a.at[row * n + c]), sum);
    }
}

static CkForm ck_l_read(void);

/* Legge una matrice di un testimone con le lettere, che deve avere rows
 * righe e cols colonne. */
static CkForm ck_l_witness_matrix(int rows, int cols) {
    CkForm value = ck_l_read();
    if (ck_status == CK_ACCEPTED && (value.rows != rows || value.cols != cols)) ck_reject("una matrice di un testimone non ha le dimensioni che deve avere");
    return ck_status == CK_ACCEPTED ? value : CK_NO_FORM;
}

/* Ritorna l'inversa della matrice quadrata a, con le lettere, letta dal suo
 * testimone e controllata: witness inverse W, con A W uguale all'identità in
 * ogni punto di cui il certificato parla. In ognuno di quei punti le due
 * matrici sono matrici di numeri, e vale il ragionamento di ck_m_inverse(). */
static CkForm ck_l_inverse(CkForm a) {
    if (ck_status != CK_ACCEPTED) return CK_NO_FORM;
    if (!a.rows || a.rows != a.cols) { ck_reject("inversa di ciò che non è una matrice quadrata"); return CK_NO_FORM; }
    if (!ck_m_witness_open("inverse")) return CK_NO_FORM;
    CkForm w = ck_l_witness_matrix(a.rows, a.rows);
    ck_m_witness_close();
    if (ck_status == CK_ACCEPTED && ck_l_compare(ck_l_product(a, w), ck_l_diagonal(a.rows, a.rows, 1)) != CK_SAME && ck_status == CK_ACCEPTED)
        ck_reject("il testimone di un'inversa non lo è: il prodotto non è l'identità");
    return ck_status == CK_ACCEPTED ? w : CK_NO_FORM;
}

/* Ritorna il rango della matrice a, con le lettere, dichiarato dal suo
 * testimone e controllato da sopra e da sotto: witness rank r C F G H con
 * A = C F e G A H = I, oppure witness rank 0 per la matrice nulla. Le due
 * uguaglianze valgono in ogni punto di cui il certificato parla, e in
 * ognuno sono uguaglianze tra matrici di numeri: lì vale il ragionamento di
 * ck_m_rank(), e il rango è r. */
static CkForm ck_l_rank(CkForm a) {
    if (ck_status != CK_ACCEPTED) return CK_NO_FORM;
    if (!a.rows) { ck_reject("rango di ciò che non è una matrice"); return CK_NO_FORM; }
    int m = a.rows, n = a.cols;
    if (!ck_m_witness_open("rank")) return CK_NO_FORM;
    long long rank = ck_m_integer();
    if (ck_status == CK_ACCEPTED && (rank < 0 || rank > m || rank > n)) ck_reject("il testimone di un rango dichiara un rango che la matrice non può avere");
    if (ck_status != CK_ACCEPTED) return CK_NO_FORM;

    /* Rango zero: ogni elemento è il polinomio nullo. */
    if (rank == 0) {
        ck_m_witness_close();
        for (int i = 0; i < m * n; i++)
            if (a.at[i].count != 0) { ck_reject("il testimone di un rango dichiara zero per una matrice che non è nulla"); return CK_NO_FORM; }
        return ck_status == CK_ACCEPTED ? ck_l_scalar(ck_poly_number(ck_num_int(0))) : CK_NO_FORM;
    }
    int r = (int)rank;
    CkForm c = ck_l_witness_matrix(m, r), f = ck_l_witness_matrix(r, n), g = ck_l_witness_matrix(r, m), h = ck_l_witness_matrix(n, r);
    ck_m_witness_close();
    if (ck_status == CK_ACCEPTED && ck_l_compare(ck_l_product(c, f), a) != CK_SAME && ck_status == CK_ACCEPTED)
        ck_reject("il testimone di un rango non torna: C F non è la matrice");
    if (ck_status == CK_ACCEPTED && ck_l_compare(ck_l_product(ck_l_product(g, a), h), ck_l_diagonal(r, r, 1)) != CK_SAME && ck_status == CK_ACCEPTED)
        ck_reject("il testimone di un rango non torna: G A H non è l'identità");
    return ck_status == CK_ACCEPTED ? ck_l_scalar(ck_poly_number(ck_num_int(r))) : CK_NO_FORM;
}

/* Legge l'espressione con le lettere che comincia in ck_cursor e ne ritorna
 * il valore: le parole sono quelle di ck_m_read(), e in più c'è la lettera,
 * che vale la sua indeterminata. Il rango e l'inversa solo con la voce
 * where. Dopo un errore ck_status dice quale. */
static CkForm ck_l_read(void) {
    CkForm operand[2] = {CK_NO_FORM, CK_NO_FORM}, value = CK_NO_FORM;
    long long integer;
    if (ck_status != CK_ACCEPTED) return CK_NO_FORM;

    /* Un numero intero, o una lettera dichiarata. */
    if (ck_read_integer(&integer)) return ck_l_scalar(ck_poly_number(ck_num_int(integer)));
    for (int v = 0; v < ck_m_letters; v++)
        if (*ck_cursor == ck_m_letter[v] && (isspace((unsigned char)ck_cursor[1]) || ck_cursor[1] == ')')) {
            ck_cursor++;
            return ck_l_scalar(ck_poly_variable(v));
        }

    /* Una parentesi: la parola, e gli operandi che sono espressioni. Il
     * rango e l'inversa cambiano con il valore delle lettere: si trattano
     * solo dove il certificato dice in quali punti parla (17d). */
    int op = ck_m_open();
    if (op < 0) return CK_NO_FORM;
    if ((op == CK_M_RANK || op == CK_M_INV) && !ck_m_has_where) {
        ck_unsupported("con le lettere, e in un enunciato su un sistema, il verificatore tratta il rango e l'inversa solo con la voce where");
        return CK_NO_FORM;
    }
    if (ck_m_plain && op >= CK_M_DET) { ck_reject("un testimone si scrive senza determinanti, ranghi e inverse"); return CK_NO_FORM; }
    ck_depth++;
    for (int i = 0; i < ck_m_words[op].operands; i++) operand[i] = ck_l_read();
    const CkForm a = operand[0], b = operand[1];
    if (ck_status != CK_ACCEPTED) return CK_NO_FORM;

    /* Il valore, secondo la parola. */
    switch (op) {
    case CK_M_MATRIX: {
        /* Gli elementi possono avere denominatori diversi: si portano tutti
         * al più grande, che diventa quello della matrice. */
        long long rows = ck_m_integer(), cols = ck_m_integer();
        value = ck_l_new(rows, cols);
        int *scale = ck_alloc((size_t)(value.rows * value.cols + 1) * sizeof *scale);
        for (int i = 0; i < value.rows * value.cols && ck_status == CK_ACCEPTED; i++) {
            CkForm element = ck_l_read();
            if (ck_status == CK_ACCEPTED && element.rows) ck_reject("un elemento di una matrice deve essere un numero");
            if (ck_status != CK_ACCEPTED) break;
            value.at[i] = element.at[0];
            scale[i] = element.scale;
            if (element.scale > value.scale) value.scale = element.scale;
        }
        for (int i = 0; i < value.rows * value.cols && ck_status == CK_ACCEPTED; i++)
            for (int k = scale[i]; k < value.scale; k++) value.at[i] = ck_poly_mul(value.at[i], ck_m_where);
        break;
    }
    case CK_M_IDENTITY: {
        long long side = ck_m_integer();
        value = ck_l_diagonal(side, side, 1);
        break;
    }
    case CK_M_ZERO: {
        long long rows = ck_m_integer(), cols = ck_m_integer();
        value = ck_l_diagonal(rows, cols, 0);
        break;
    }
    case CK_M_NEG:
        value = ck_l_product(ck_l_scalar(ck_poly_number(ck_num_int(-1))), a);
        break;
    case CK_M_ADD: case CK_M_SUB:
        value = ck_l_sum(a, b, op == CK_M_SUB);
        break;
    case CK_M_MUL:
        value = ck_l_product(a, b);
        break;
    case CK_M_DIV:
        if (a.rows || b.rows) ck_reject("divisione che non è tra due numeri");
        else value = ck_l_product(a, ck_l_reciprocal(b));
        break;
    case CK_M_POWER: {
        /* Il prodotto di power fattori uguali ad a: da 1, o dall'identità. */
        long long power = ck_m_integer();
        if (power < 0) ck_reject("esponente negativo: una potenza negativa si scrive come potenza dell'inversa");
        else if (power > CK_MAX_POWER) ck_unsupported("esponente troppo grande per il verificatore");
        else if (a.rows != a.cols) ck_reject("potenza di una matrice non quadrata");
        else value = a.rows ? ck_l_diagonal(a.rows, a.rows, 1) : ck_l_scalar(ck_poly_number(ck_num_int(1)));
        for (long long i = 0; i < power && ck_status == CK_ACCEPTED; i++) value = ck_l_product(value, a);
        break;
    }
    case CK_M_TRANSPOSE:
        if (!a.rows) { ck_reject("trasposta di un numero"); break; }
        value = ck_l_new(a.cols, a.rows);
        for (int i = 0; i < value.rows; i++)
            for (int j = 0; j < value.cols; j++) value.at[i * value.cols + j] = a.at[j * a.cols + i];
        value.scale = a.scale;
        break;
    case CK_M_TRACE: {
        CkPoly trace = ck_poly_number(ck_num_int(0));
        if (!a.rows || a.rows != a.cols) { ck_reject("traccia di ciò che non è una matrice quadrata"); break; }
        for (int i = 0; i < a.rows; i++) trace = ck_poly_add(trace, a.at[i * a.cols + i], 0);
        value = ck_l_scalar(trace);
        value.scale = a.scale;
        break;
    }
    case CK_M_DET: {
        /* La formula di Leibniz, dalla prima riga e dal prodotto vuoto. Il
         * blocco delle colonne scelte si usa solo se è quello chiesto
         * (ck_alloc()). Ogni termine è un prodotto di tanti elementi quante
         * sono le righe: tante volte si moltiplica il loro denominatore. */
        CkPoly determinant = ck_poly_number(ck_num_int(0));
        if (!a.rows || a.rows != a.cols) { ck_reject("determinante di ciò che non è una matrice quadrata"); break; }
        int *chosen = ck_alloc((size_t)a.rows * sizeof *chosen);
        ck_l_leibniz(a, 0, chosen, ck_poly_number(ck_num_int(1)), &determinant);
        value = ck_l_scalar(determinant);
        value.scale = a.rows * a.scale;
        break;
    }
    case CK_M_RANK:
        value = ck_l_rank(a);
        break;
    case CK_M_INV:
        value = ck_l_inverse(a);
        break;
    }
    ck_depth--;
    ck_m_shut();
    return ck_status == CK_ACCEPTED ? value : CK_NO_FORM;
}

/* 17e. L'ENUNCIATO TRA NUMERI O MATRICI */

/* Porta ck_cursor alla fine della riga in cui si trova. */
static void ck_m_skip_line(void) {
    while (*ck_cursor && *ck_cursor != '\n') ck_cursor++;
}

/* Legge ciò che segue i due membri di un enunciato: la sua parentesi chiusa
 * e la fine della riga. Ritorna 1 se ci sono. */
static int ck_m_statement_end(void) {
    ck_skip();
    if (ck_status == CK_ACCEPTED && *ck_cursor != ')') ck_reject("certificato scritto male: parentesi chiusa attesa");
    if (ck_status != CK_ACCEPTED) return 0;
    ck_cursor++;
    ck_skip();
    if (*ck_cursor != '\n') { ck_reject("certificato scritto male: testo in più dopo l'enunciato"); return 0; }
    return 1;
}

/* Legge l'enunciato che comincia in ck_cursor, "(relazione primo secondo)"
 * fino alla fine della sua riga, calcolandone i due membri con i testimoni
 * che cominciano in ck_m_witness. Ritorna 1 se la relazione vale tra i due
 * valori, 0 se non vale; dopo un errore ck_status dice quale, e ciò che
 * ritorna non conta. */
static int ck_m_statement(void) {
    /* Le relazioni, nell'ordine di words[]: =, neq, <, <=. */
    static const char *const words[] = {"=", "neq", "<", "<="};
    const int relations = (int)(sizeof words / sizeof *words);
    ck_skip();
    if (*ck_cursor != '(') { ck_reject("certificato scritto male: relazione attesa"); return 0; }
    const char *word = ++ck_cursor;
    while (*ck_cursor && !isspace((unsigned char)*ck_cursor) && *ck_cursor != '(' && *ck_cursor != ')') ck_cursor++;
    size_t length = (size_t)(ck_cursor - word);
    int relation = 0;
    while (relation < relations && (strlen(words[relation]) != length || strncmp(words[relation], word, length) != 0)) relation++;
    if (relation == relations) { ck_unsupported("il certificato usa una relazione che il verificatore non conosce"); return 0; }
    CkValue left = ck_m_read(), right = ck_m_read();
    if (!ck_m_statement_end()) return 0;

    /* La relazione tra i due valori. */
    if (left.is_matrix != right.is_matrix) { ck_reject("un numero e una matrice non si confrontano"); return 0; }
    if (left.is_matrix) {
        if (relation > 1) { ck_reject("due matrici si confrontano solo con = e neq"); return 0; }
        return ck_m_same(left.matrix, right.matrix) == (relation == 0);
    }

    /* Il segno della differenza dice l'ordine dei due numeri. */
    CkNum difference = ck_num_add(left.number, ck_num_neg(right.number));
    return relation == 0 ? difference.num == 0 : relation == 1 ? difference.num != 0 : relation == 2 ? difference.num < 0 : difference.num <= 0;
}

/* Legge l'enunciato con le lettere che comincia in ck_cursor, "(= primo
 * secondo)" fino alla fine della sua riga (17d). Ritorna 1 se i due membri
 * sono lo stesso polinomio, o matrici delle stesse dimensioni con gli stessi
 * polinomi; 0 se non lo sono. Dopo un errore ck_status dice quale, e ciò che
 * ritorna non conta. */
static int ck_l_statement(void) {
    ck_skip();
    if (*ck_cursor != '(') { ck_reject("certificato scritto male: relazione attesa"); return 0; }
    ck_cursor++;
    if (!ck_word("=")) { ck_unsupported("con le lettere il verificatore controlla solo un'uguaglianza"); return 0; }
    CkForm left = ck_l_read(), right = ck_l_read();
    if (!ck_m_statement_end()) return 0;
    if (!left.rows != !right.rows) { ck_reject("un numero e una matrice non si confrontano"); return 0; }
    if (left.rows != right.rows || left.cols != right.cols) return 0;

    /* Con lo stesso denominatore, gli stessi numeratori. */
    int scale = left.scale > right.scale ? left.scale : right.scale;
    left = ck_l_lift(left, scale);
    right = ck_l_lift(right, scale);
    if (ck_status != CK_ACCEPTED) return 0;
    for (int i = 0; i < ck_l_size(left); i++)
        if (!ck_poly_equal(left.at[i], right.at[i])) return 0;
    return 1;
}

/* 17f. I SISTEMI LINEARI
 *
 * Un enunciato può parlare dell'insieme delle soluzioni di un sistema di
 * equazioni lineari (capitolo 33 di main.c). Tre parole scrivono un insieme
 * di vettori colonna con n componenti:
 *
 *     (solutions A b)    i vettori x con A x = b: A ha n colonne, b è una
 *                        colonna con le righe di A
 *     (affine p U)       i vettori p + U t, al variare della colonna t: p è
 *                        una colonna, U ha le sue righe
 *     (affine p)         il solo vettore p
 *     (nothing)          l'insieme vuoto
 *
 * e l'enunciato è uno di questi:
 *
 *     (= (solutions A b) S)  (neq (solutions A b) S)    con S scritto con
 *                                                       affine o nothing
 *     (in p (solutions A b))  (notin p (solutions A b))
 *
 * IL TEOREMA. Un certificato accettato dimostra che la relazione scritta tra
 * il vettore, o l'insieme scritto, e l'insieme delle soluzioni vale, se la
 * voce claim dice true, oppure non vale, se dice false. Con le lettere, lo
 * dimostra per ogni valore delle lettere di cui il certificato parla (17d):
 * tutti, oppure quelli che non annullano il polinomio della voce where.
 *
 * COME LO SI CONTROLLA. Le matrici si calcolano come valori di 17d, anche
 * quando di lettere non ce ne sono: un numero è un polinomio senza lettere.
 * Ogni controllo è un prodotto e un confronto (ck_l_compare()), che risponde
 * "uguali in ogni punto", "diversi in ogni punto" oppure nessuno dei due; con
 * i soli numeri il terzo caso non c'è.
 *
 *   (M) Un vettore p è una soluzione quando A p = b: è la definizione, e non
 *       vuole testimoni.
 *
 *   (V) Nessuna soluzione: witness combination y, una riga con y A = 0 e
 *       y b diverso da zero. Se A x = b avesse una soluzione sarebbe
 *       0 = (y A) x = y (A x) = y b. È una combinazione delle equazioni che
 *       dice "0 = c" con c diverso da zero.
 *
 *   (N) Qualche soluzione: witness solution z, con A z = b.
 *
 *   (U) Le soluzioni sono esattamente p + U t: A p = b e A U = 0, che si
 *       calcolano, e witness span G T con G A + U T = I (senza U: witness
 *       span G con G A = I). I primi due dicono che ogni p + U t è una
 *       soluzione: A (p + U t) = A p + (A U) t = b. Il terzo dice che non ce
 *       ne sono altre: se A x = b, il vettore z = x - p ha A z = 0, quindi
 *       z = (G A + U T) z = G (A z) + U (T z) = U (T z), cioè x = p + U t
 *       con t = T z. Serve solo che il prodotto di matrici sia associativo
 *       e distributivo: nessun teorema sul rango.
 *
 *   (D) Le soluzioni non sono p + U t. O p non è una soluzione, o una
 *       colonna di U non è soluzione del sistema omogeneo: lo dice il conto
 *       di A p e di A U, senza testimoni. Oppure witness solution z con
 *       A z = b e, se U c'è, witness combination y con y U = 0 e y (z - p)
 *       diverso da zero: z è una soluzione, e se fosse p + U t sarebbe
 *       y (z - p) = (y U) t = 0. Se U non c'è basta che z sia diverso da p.
 *
 * Quale dei casi (V) o (N), e (U) o (D), valga lo dice il tipo del primo
 * testimone, che il verificatore guarda senza cercare nulla. Dove serve
 * "diverso" (y b, y (z - p), z e p, A p e b) e il confronto non sa dire né
 * uguali né diversi in ogni punto, il certificato non si sa controllare. */

/* Se il testo comincia con una parentesi aperta e la parola word, li supera
 * e ritorna 1; altrimenti non sposta nulla e ritorna 0. */
static int ck_s_open(const char *word) {
    size_t length = strlen(word);
    ck_skip();
    if (*ck_cursor != '(' || strncmp(ck_cursor + 1, word, length) != 0 || (!isspace((unsigned char)ck_cursor[1 + length]) && ck_cursor[1 + length] != ')')) return 0;
    ck_cursor += 1 + length;
    return 1;
}

/* Ritorna 1 se il primo testimone non ancora usato è del tipo kind. Non
 * sposta nulla: lo legge poi ck_m_witness_open(). */
static int ck_s_next_is(const char *kind) {
    const char *here = ck_cursor;
    ck_cursor = ck_m_witness;
    while (isspace((unsigned char)*ck_cursor)) ck_cursor++;
    int found = ck_word("witness") && ck_word(kind);
    ck_cursor = here;
    return found;
}

/* Ritorna la matrice nulla rows x cols, come valore di 17d. */
static CkForm ck_s_zero(int rows, int cols) { return ck_l_diagonal(rows, cols, 0); }

/* Controlla che i valori a e b, con le stesse dimensioni, siano uguali in
 * ogni punto: è ciò che un testimone deve mostrare. Se non lo sono il
 * certificato è sbagliato, con il motivo reason. */
static void ck_s_must_match(CkForm a, CkForm b, const char *reason) {
    if (ck_status == CK_ACCEPTED && ck_l_compare(a, b) != CK_SAME && ck_status == CK_ACCEPTED) ck_reject(reason);
}

/* Controlla che i valori a e b, con le stesse dimensioni, siano diversi in
 * ogni punto. Se sono uguali il certificato è sbagliato, con il motivo
 * reason; se non si sa dire, non si sa controllare. */
static void ck_s_must_differ(CkForm a, CkForm b, const char *reason) {
    if (ck_status != CK_ACCEPTED) return;
    CkCompared compared = ck_l_compare(a, b);
    if (ck_status != CK_ACCEPTED) return;
    if (compared == CK_SAME) ck_reject(reason);
    if (compared == CK_MIXED) ck_unsupported("due valori sono diversi solo per qualche valore delle lettere: il verificatore non sa dire dove");
}

/* Ritorna 1 se l'insieme delle soluzioni di a x = b è l'insieme scritto, 0
 * se non lo è: i casi (V), (N), (U) e (D) in testa al paragrafo. nothing
 * dice se l'insieme scritto è vuoto; altrimenti è point + directions t, e
 * directions non ha elementi se è un punto solo. Le dimensioni sono già
 * state controllate. Dopo un errore ck_status dice quale, e ciò che ritorna
 * non conta. */
static int ck_s_equal(CkForm a, CkForm b, int nothing, CkForm point, CkForm directions) {
    const char *missing = "manca il testimone di un enunciato su un sistema";
    int m = a.rows, n = a.cols, f = directions.cols;

    /* (V) e (N): l'insieme vuoto. */
    if (nothing) {
        if (ck_s_next_is("combination")) {
            if (!ck_m_witness_open("combination")) return 0;
            CkForm y = ck_l_witness_matrix(1, m);
            ck_m_witness_close();
            ck_s_must_match(ck_l_product(y, a), ck_s_zero(1, n), "il testimone di un sistema impossibile non torna: y A non è zero");
            ck_s_must_differ(ck_l_product(y, b), ck_s_zero(1, 1), "il testimone di un sistema impossibile non torna: y b è zero");
            return 1;
        }
        if (!ck_s_next_is("solution")) { ck_unsupported(missing); return 0; }
        if (!ck_m_witness_open("solution")) return 0;
        CkForm z = ck_l_witness_matrix(n, 1);
        ck_m_witness_close();
        ck_s_must_match(ck_l_product(a, z), b, "il testimone di una soluzione non lo è: A z non è b");
        return 0;
    }

    /* (D) senza testimoni: p non è una soluzione, o una colonna di U non
     * risolve il sistema omogeneo. */
    CkCompared solves = ck_l_compare(ck_l_product(a, point), b);
    if (ck_status == CK_ACCEPTED && solves == CK_SAME && f) solves = ck_l_compare(ck_l_product(a, directions), ck_s_zero(m, f));
    if (ck_status != CK_ACCEPTED) return 0;
    if (solves == CK_MIXED) { ck_unsupported("l'insieme scritto risolve il sistema solo per qualche valore delle lettere: il verificatore non sa dire dove"); return 0; }
    if (solves == CK_APART) return 0;

    /* (U): G A + U T = I. */
    if (ck_s_next_is("span")) {
        if (!ck_m_witness_open("span")) return 0;
        CkForm g = ck_l_witness_matrix(n, m), sum = ck_l_product(g, a);
        if (f) sum = ck_l_sum(sum, ck_l_product(directions, ck_l_witness_matrix(f, n)), 0);
        ck_m_witness_close();
        ck_s_must_match(sum, ck_l_diagonal(n, n, 1), "il testimone delle soluzioni non torna: G A + U T non è l'identità");
        return 1;
    }

    /* (D) con una soluzione che l'insieme scritto non contiene. */
    if (!ck_s_next_is("solution")) { ck_unsupported(missing); return 0; }
    if (!ck_m_witness_open("solution")) return 0;
    CkForm z = ck_l_witness_matrix(n, 1);
    ck_m_witness_close();
    ck_s_must_match(ck_l_product(a, z), b, "il testimone di una soluzione non lo è: A z non è b");
    if (!f) {
        ck_s_must_differ(z, point, "il testimone di una soluzione in più è il punto scritto");
        return 0;
    }
    if (!ck_s_next_is("combination")) { ck_unsupported(missing); return 0; }
    if (!ck_m_witness_open("combination")) return 0;
    CkForm y = ck_l_witness_matrix(1, n);
    ck_m_witness_close();
    ck_s_must_match(ck_l_product(y, directions), ck_s_zero(1, f), "il testimone di una soluzione in più non torna: y U non è zero");
    ck_s_must_differ(ck_l_product(y, ck_l_sum(z, point, 1)), ck_s_zero(1, 1), "il testimone di una soluzione in più non torna: y (z - p) è zero");
    return 0;
}

/* Ritorna 1 se la riga dell'enunciato che comincia in ck_cursor nomina un
 * insieme di soluzioni: è un enunciato di questo paragrafo. */
static int ck_s_here(void) {
    for (const char *p = ck_cursor; *p && *p != '\n'; p++)
        if (strncmp(p, "(solutions", 10) == 0 && (isspace((unsigned char)p[10]) || p[10] == '(')) return 1;
    return 0;
}

/* Legge l'enunciato su un sistema che comincia in ck_cursor, fino alla fine
 * della sua riga, con i testimoni che cominciano in ck_m_witness. Ritorna 1
 * se la relazione vale, 0 se non vale; dopo un errore ck_status dice quale,
 * e ciò che ritorna non conta. */
static int ck_s_statement(void) {
    /* Le relazioni, nell'ordine di words[]: =, neq, in, notin. */
    static const char *const words[] = {"=", "neq", "in", "notin"};
    CkForm point = CK_NO_FORM, directions = CK_NO_FORM;
    int relation = -1, nothing = 0;
    ck_skip();
    if (*ck_cursor != '(') { ck_reject("certificato scritto male: relazione attesa"); return 0; }
    ck_cursor++;
    for (int i = 0; i < 4 && relation < 0; i++)
        if (ck_word(words[i])) relation = i;
    if (relation < 0) { ck_unsupported("il certificato usa una relazione che il verificatore non conosce tra insiemi di soluzioni"); return 0; }
    int member = relation >= 2;

    /* Il vettore, se è un'appartenenza; il sistema; l'insieme scritto. */
    if (member) point = ck_l_read();
    if (ck_status == CK_ACCEPTED && !ck_s_open("solutions")) ck_unsupported("il verificatore confronta un insieme di soluzioni, scritto per primo, con un insieme scritto");
    CkForm a = ck_l_read(), b = ck_l_read();
    ck_m_shut();
    if (!member && ck_status == CK_ACCEPTED) {
        if (ck_s_open("nothing")) nothing = 1;
        else if (ck_s_open("affine")) {
            point = ck_l_read();
            ck_skip();
            if (*ck_cursor != ')') directions = ck_l_read();
        } else ck_unsupported("il verificatore confronta un insieme di soluzioni con un insieme scritto con affine o nothing");
        ck_m_shut();
    }
    if (!ck_m_statement_end()) return 0;

    /* Le dimensioni: A ha n colonne; b, il punto e i vettori sono colonne
     * della lunghezza giusta. Un insieme di vettori di un'altra lunghezza
     * non si confronta: chi scrive il certificato afferma qualcosa che non
     * ha senso. */
    int n = a.cols;
    if (!a.rows || b.rows != a.rows || b.cols != 1 || (!nothing && (point.rows != n || point.cols != 1)) || (directions.at && directions.rows != n)) {
        ck_reject("un sistema ha una matrice A, una colonna b con le sue righe, e vettori scritti con tante componenti quante sono le colonne di A");
        return 0;
    }
    if (member) {
        /* (M): A p = b. */
        CkCompared solves = ck_l_compare(ck_l_product(a, point), b);
        if (ck_status == CK_ACCEPTED && solves == CK_MIXED)
            ck_unsupported("il vettore risolve il sistema solo per qualche valore delle lettere: il verificatore non sa dire dove");
        return (solves == CK_SAME) == (relation == 2);
    }
    return ck_s_equal(a, b, nothing, point, directions) == (relation == 0);
}

/* 17g. IL CERTIFICATO: LE SUE VOCI */

/* Legge e controlla il certificato di un enunciato sulle matrici, da dopo
 * l'intestazione fino a "end" compreso: le voci letters e where, se ci
 * sono, le voci statement e claim, poi le voci witness. Calcola i due membri
 * dell'enunciato, e accetta solo se la relazione vale o non vale come dice
 * la voce claim, e se l'enunciato ha usato tutti i testimoni scritti. */
static void ck_check_matrices(void) {
    ck_m_work = 0;
    ck_m_plain = 0;
    ck_m_letters = 0;
    ck_m_has_where = 0;

    /* Nessuna indeterminata dei polinomi di 17d è (-1)^n (capitolo 4). */
    ck_sign_var = -1;
    ck_m_where = ck_poly_number(ck_num_int(1));

    /* letters: le lettere dell'enunciato, una o più, tutte diverse (17d). */
    while (isspace((unsigned char)*ck_cursor)) ck_cursor++;
    if (ck_word("letters")) {
        for (ck_skip(); *ck_cursor && *ck_cursor != '\n'; ck_skip()) {
            int letter = (unsigned char)*ck_cursor, known = 0;
            for (int v = 0; v < ck_m_letters; v++) known |= ck_m_letter[v] == letter;
            if (!isalpha(letter) || (ck_cursor[1] && !isspace((unsigned char)ck_cursor[1])) || known) {
                ck_reject("certificato scritto male: la voce letters elenca lettere singole, tutte diverse");
                return;
            }
            if (ck_m_letters == CK_MAX_VARS) { ck_unsupported("troppe lettere per il verificatore"); return; }
            ck_m_letter[ck_m_letters++] = (char)letter;
            ck_cursor++;
        }
        if (!ck_m_letters) { ck_reject("certificato scritto male: la voce letters non elenca nessuna lettera"); return; }
    }

    /* where: il polinomio che i valori delle lettere non annullano (17d).
     * Mentre lo si legge la voce non c'è ancora: dentro di lui si divide
     * solo per un numero. Il polinomio nullo non lo annulla nessun valore:
     * il certificato non direbbe nulla, e passerebbe ogni controllo. */
    while (isspace((unsigned char)*ck_cursor)) ck_cursor++;
    if (ck_word("where")) {
        if (!ck_m_letters) { ck_reject("certificato scritto male: la voce where vuole prima la voce letters"); return; }
        CkForm where = ck_l_read();
        ck_skip();
        if (ck_status == CK_ACCEPTED && (where.rows || *ck_cursor != '\n')) ck_reject("certificato scritto male: la voce where scrive un polinomio, e nient'altro");
        if (ck_status == CK_ACCEPTED && where.at[0].count == 0) ck_reject("il polinomio della voce where è il polinomio nullo: nessun valore delle lettere lo rende diverso da zero");
        if (ck_status != CK_ACCEPTED) return;
        ck_m_where = where.at[0];
        ck_m_has_where = 1;
    }

    /* statement: dov'è. Lo si calcola dopo aver trovato i testimoni. */
    while (isspace((unsigned char)*ck_cursor)) ck_cursor++;
    if (!ck_word("statement")) { ck_reject("certificato scritto male: manca l'enunciato"); return; }
    const char *statement = ck_cursor;
    ck_m_skip_line();

    /* claim true, oppure claim false. */
    while (isspace((unsigned char)*ck_cursor)) ck_cursor++;
    if (!ck_word("claim")) { ck_reject("certificato scritto male: manca la voce claim"); return; }
    int claim = ck_word("true");
    if (!claim && !ck_word("false")) { ck_reject("certificato scritto male: la voce claim dice true oppure false"); return; }

    /* Le voci witness, una per riga, fino a end. */
    ck_m_witness = ck_cursor;
    for (;;) {
        while (isspace((unsigned char)*ck_cursor)) ck_cursor++;
        if (ck_word("end")) break;
        if (!ck_word("witness")) { ck_reject("certificato scritto male: voce sconosciuta o \"end\" mancante"); return; }
        ck_m_skip_line();
    }
    const char *after = ck_cursor;

    /* Un enunciato su un sistema (17f) ha le sue regole, con o senza
     * lettere. Negli altri, con le lettere si controlla solo un'uguaglianza
     * dichiarata vera: che due polinomi siano diversi non dice per quali
     * valori lo sono (17d). */
    ck_cursor = statement;
    int system = ck_s_here();
    if (ck_m_letters && !claim && !system) { ck_unsupported("con le lettere il verificatore controlla solo un'uguaglianza dichiarata vera"); return; }

    /* L'enunciato, con i suoi testimoni; poi nessun testimone deve restare:
     * uno in più non proverebbe nulla di falso, ma un certificato dice ciò
     * che serve e nient'altro. */
    int holds = system ? ck_s_statement() : ck_m_letters ? ck_l_statement() : ck_m_statement();
    if (ck_status != CK_ACCEPTED) return;
    ck_cursor = ck_m_witness;
    while (isspace((unsigned char)*ck_cursor)) ck_cursor++;
    if (!ck_word("end")) { ck_reject("un testimone non è usato dall'enunciato"); return; }
    ck_cursor = after;
    if (holds && !claim) ck_reject("la relazione vale, e il certificato la dichiara falsa");
    if (!holds && claim) ck_reject("la relazione non vale, e il certificato la dichiara vera");
}

/* =============================================================================
 * 18. DERIVATE PARZIALI
 * ============================================================================
 *
 * Gli enunciati del capitolo 35 di mathresearcher: le derivate parziali di
 * funzioni di più variabili, il gradiente e l'hessiana componente per
 * componente, anche in un punto, e le uguaglianze che quelle derivate
 * soddisfano. Il certificato nomina ogni derivata e poi scrive le tesi con
 * quei nomi:
 *
 *     certificate partial
 *     term A
 *     of (* (^ x 2) y)
 *     by x y
 *     is (* 2 x)
 *     at x 1 y 2
 *     term B
 *     of (ln (+ (^ x 2) (^ y 2)))
 *     by x x
 *     is (/ (- (* 2 (^ y 2)) (* 2 (^ x 2))) (^ (+ (^ x 2) (^ y 2)) 2))
 *     statement (= A 2)
 *     end
 *
 * Una voce term ha un nome (una lettera), la funzione F (of), le lettere
 * rispetto a cui si deriva, nell'ordine in cui si deriva (by, anche nessuna:
 * allora il termine è la funzione), una formula G (is) e, se c'è, un punto
 * P (at: una lettera e la sua coordinata, per le lettere che si vogliono,
 * ognuna una volta sola; le coordinate si calcolano prima di legare le
 * lettere, quindi tutte insieme).
 * Una voce statement è un'uguaglianza tra due espressioni, in cui i nomi dei
 * termini stanno per i termini, oppure un confronto tra due numeri, con le
 * parole <, <= e neq:
 *
 *     statement (< 0 (- (* A D) (* B C)))
 *
 * Le parole e le convenzioni sono quelle del
 * capitolo 13; tutte le lettere che non sono nomi di termini sono variabili
 * reali, senza distinzione tra variabili e parametri.
 *
 * I NOMI. La funzione e le coordinate di un termine possono nominare i
 * termini scritti prima di lui, mai se stesso o quelli dopo; una formula non
 * nomina termini; e il nome di un termine non è mai una lettera rispetto a
 * cui si deriva o di un punto. Così una lettera è, in tutto il certificato,
 * o un termine o una variabile, e non c'è modo di leggerla in due sensi.
 *
 * I TEOREMI. Si dice che un termine esiste in un punto (un valore per ogni
 * lettera) se lì esistono i termini che la sua funzione nomina, la funzione
 * F, con quei termini al posto dei loro nomi, è regolare, e la formula G è
 * definita (le parole "definita" e "regolare" sono quelle del capitolo 13).
 *
 *   - term, senza punto: in ogni punto in cui il termine esiste, la derivata
 *     parziale di F rispetto alle lettere di by, una dopo l'altra, esiste e
 *     vale G. È questo il valore del termine, in quel punto.
 *   - term, con il punto P: il termine esiste in P (con le coordinate di P
 *     al posto delle loro lettere), quindi lì la derivata esiste, e il
 *     termine vale il numero G(P). Se una coordinata o una condizione di
 *     esistenza non è un numero di cui si sa il segno (un razionale, o
 *     c_0 + c_1 pi + c_2 e), il certificato non è controllabile.
 *   - statement (= L R): in ogni punto in cui esistono i termini senza punto
 *     che L e R nominano, e L e R sono definiti, vale L = R.
 *   - statement (< L R), (<= L R), (neq L R): per ogni valore delle lettere
 *     i termini senza punto che L e R nominano esistono, L e R sono
 *     definiti, e vale L < R (L <= R, L diverso da R). Di solito L e R sono
 *     numeri: i loro termini hanno tutti un punto.
 *
 * PERCHÉ. La derivata parziale rispetto a x è, per definizione, la derivata
 * della funzione della sola x che si ottiene tenendo ferme le altre lettere:
 * è ciò che calcola il capitolo 13 (13c), per cui le altre lettere sono
 * parametri, e vale in ogni punto in cui F è regolare. L'insieme di quei
 * punti è aperto in tutte le lettere insieme (ogni condizione è stretta, su
 * funzioni continue), e la derivata calcolata è una frazione di polinomi
 * nelle stesse lettere di F, definita lì: la si può derivare di nuovo,
 * rispetto a un'altra lettera, e per induzione le derivate miste sono quelle
 * calcolate una dopo l'altra. Se la differenza dalla formula G è zero dove
 * le due sono definite (13d), G vale la derivata dove il termine esiste.
 *
 * In un punto il conto è finito e completo: con le coordinate al posto delle
 * lettere ogni condizione di esistenza annotata calcolando F e G (un
 * divisore, l'argomento di un logaritmo, un radicando) è un numero, e il suo
 * segno si legge dal numero stesso o dal suo intervallo razionale
 * (ck_endpoint()). Se sono tutte dalla parte giusta il termine esiste in P,
 * e il primo teorema dà il valore.
 *
 * Una tesi è una differenza che deve valere zero, come nel capitolo 13: i
 * nomi dei termini vi valgono le loro formule (o i numeri, con un punto),
 * che dove i termini esistono sono le derivate.
 *
 * Quando si respinge. La prova dello zero di 13d respinge un polinomio non
 * nullo solo nei casi in cui è di sicuro diverso da zero in qualche punto di
 * ogni aperto: lì il certificato afferma un'uguaglianza falsa. I casi 13d-3
 * e 13d-4 parlano di una funzione della variabile numero 0; qui la numero 0
 * è una lettera qualsiasi, e gli argomenti valgono lo stesso, perché le
 * altre lettere sono per lei dei parametri e un polinomio non nullo resta
 * non nullo per quasi tutti i loro valori.
 *
 * I valori assoluti si trattano come in 13f, con tutte le scelte dei segni;
 * con un punto no: lì servirebbe il segno di ogni argomento nel punto, e il
 * certificato non è controllabile. Lo stesso con un confronto.
 *
 * UN CONFRONTO è il segno di un numero: la differenza L - R. Calcolando L e
 * R si annotano le loro condizioni di esistenza, e quelle dei termini senza
 * punto che nominano: devono essere tutte numeri dalla parte giusta, come in
 * un punto, e allora L e R sono definiti per ogni valore delle lettere. Poi
 * la differenza, che è una frazione di polinomi nelle lettere del capitolo
 * 13, deve essere un numero di cui si sa il segno (18s, più sotto): il
 * confronto è vero o falso secondo quel segno, e se il segno non si sa
 * stabilire il certificato non è controllabile. Il verificatore non cerca
 * nulla: il segno si legge dal numero.
 */

#define CK_MAX_PARTIALS 32  /* voci term di un certificato */
#define CK_MAX_CLAIMS 32    /* voci statement di un certificato */

/* Un termine di un certificato partial, come è stato letto: vedi la testa
 * del capitolo. value è il valore del termine con un punto, nella
 * valutazione in corso: lo calcola ck_partial_term(), e lo usano i termini
 * e le tesi che vengono dopo. */
typedef struct {
    char name;                               /* il nome del termine */
    const CkNode *of, *is;                   /* F e G */
    int order;                               /* quante lettere ha by */
    char by[CK_MAX_DERIVATIVE];              /* le lettere rispetto a cui si deriva, nell'ordine */
    int at;                                  /* quante lettere ha il punto; 0 se non c'è */
    char letter[CK_MAX_POINT];               /* le lettere del punto */
    const CkNode *coordinate[CK_MAX_POINT];  /* le loro coordinate */
    CkRat value;                             /* con un punto: G(P) */
} CkPartial;

static _Thread_local CkPartial ck_partials[CK_MAX_PARTIALS];
static _Thread_local int ck_partial_count;

/* Ritorna il valore di node, in cui i nomi dei primi count termini valgono
 * i termini: il numero G(P) per un termine con un punto, altrimenti la sua
 * formula G calcolata nel contesto in corso (se le lettere di un punto sono
 * legate, lì). Con ck_recording acceso annota anche le condizioni perché
 * ogni termine senza punto nominato esista nel contesto: calcola la sua
 * funzione, che a sua volta nomina solo termini precedenti. */
static CkRat ck_partial_eval(const CkNode *node, int count) {
    int kept = ck_env_count;
    for (int i = 0; i < count && ck_status == CK_ACCEPTED; i++) {
        const CkPartial *t = &ck_partials[i];
        if (!ck_mentions(node, t->name)) continue;
        CkRat value = t->value;
        if (!t->at) {
            if (ck_recording) ck_partial_eval(t->of, i);
            value = ck_eval(t->is);
        }
        if (ck_env_count == CK_MAX_ENV) { ck_unsupported("troppi termini in una sola espressione"); break; }
        ck_env[ck_env_count++] = (CkBinding){t->name, value};
    }
    CkRat result = ck_eval(node);
    ck_env_count = kept;
    return result;
}

/* 18s. IL SEGNO DI UN NUMERO
 *
 * Un numero, qui, è un polinomio a coefficienti razionali nelle lettere del
 * capitolo 13 che stanno per dei numeri: pi greco, le potenze di e, le
 * radici. Il suo segno si stabilisce solo in questi casi, e in ognuno il
 * conto è finito e non cerca nulla:
 *
 *   s1. Le relazioni di 13d che non cambiano il valore (R^m = u con u un
 *       numero, sin^2 + cos^2 = 1) si applicano prima: se resta il polinomio
 *       nullo il numero è zero, perché un polinomio nullo vale zero comunque
 *       si scelgano le lettere.
 *   s2. Un numero razionale: il segno è il suo.
 *   s3. Un termine solo, c per un prodotto di potenze di lettere che valgono
 *       numeri positivi: pi greco, una potenza di e (e^t > 0 per ogni t
 *       reale), la radice di un numero razionale positivo. Il prodotto è
 *       positivo, e il segno è quello di c: così 16 e^{-2} è positivo senza
 *       sapere quanto vale e.
 *   s4. c_0 + c_1 pi + c_2 e, con i c_j razionali: sta nell'intervallo
 *       razionale di ck_endpoint() (13e), e se l'intervallo sta tutto da una
 *       parte dello zero il segno è quello.
 *
 * In ogni altro caso (la radice di 2 meno 1, e^2 - 7, un seno) non si
 * risponde: servirebbe un intervallo per ogni lettera, e un conto che lo
 * stringa finché basta, che è una ricerca. Il motore, che gli intervalli li
 * ha, in quei casi dimostra senza certificato.
 *
 * Mette in *sign il segno (-1, 0 o 1) del polinomio p e ritorna 1; ritorna
 * 0 se non lo sa stabilire, e allora il certificato può risultare già non
 * controllabile: chi chiama mette il suo motivo. */
static int ck_partial_poly_sign(CkPoly p, int *sign) {
    p = ck_reduce(p, 0);
    if (ck_status != CK_ACCEPTED) return 0;

    /* s1, s2. */
    if (p.count == 0) { *sign = 0; return 1; }
    if (ck_poly_is_constant(p)) { *sign = ck_num_sign(p.term[0].coef); return 1; }

    /* s3. */
    int positive = p.count == 1;
    for (int v = 0; v < ck_var_count && positive; v++) {
        const CkVar *x = &ck_vars[v];
        if (!p.term[0].e[v]) continue;
        int radicand = x->kind == CK_VAR_ROOT && ck_poly_is_constant(x->base) && ck_poly_is_constant(x->below) && x->base.count && x->below.count
                           ? ck_num_sign(x->base.term[0].coef) * ck_num_sign(x->below.term[0].coef) : 0;
        positive = x->kind == CK_VAR_PI || x->kind == CK_VAR_E || radicand > 0;
    }
    if (positive) { *sign = ck_num_sign(p.term[0].coef); return 1; }

    /* s4. */
    CkNum low, high;
    ck_endpoint(ck_rat_poly(p), &low, &high);
    if (ck_status != CK_ACCEPTED || (low.num <= 0 && high.num >= 0)) return 0;
    *sign = low.num > 0 ? 1 : -1;
    return 1;
}

/* Controlla che le condizioni di esistenza annotate dall'ultima valutazione
 * (ck_divisors[] e ck_conditions[]) siano numeri dalla parte giusta: il
 * segno di ognuna si legge come in 18s. Una condizione di sicuro violata
 * respinge il certificato, con il motivo wrong; una di cui non si sa il
 * segno, o che non è un numero, lo rende non controllabile, con il motivo
 * unknown.
 *
 * Chi annota le condizioni (capitolo 13) dà motivi che parlano di integrali
 * e di intervalli: qui ciò che non va è in un punto o in un confronto, e il
 * motivo lo dice. Va chiamata con l'esito "accettato": ogni altro esito, al
 * ritorno, viene da qui o da chi ha annotato. */
static void ck_partial_conditions(const char *wrong, const char *unknown) {
    for (int c = 0; c < ck_divisor_count + ck_condition_count && ck_status == CK_ACCEPTED; c++) {
        CkCondition condition = c < ck_divisor_count ? (CkCondition){ck_divisors[c].value, 0, 1} : ck_conditions[c - ck_divisor_count];
        int sign = 0;
        if (!ck_partial_poly_sign(condition.p, &sign)) { ck_unsupported(unknown); break; }
        if (sign > 0 || (sign < 0 && !condition.positive)) continue;
        if (condition.certain) ck_reject(wrong);
        else ck_unsupported(unknown);
    }
    if (ck_status == CK_REJECTED) ck_reason = wrong;
    if (ck_status == CK_UNSUPPORTED) ck_reason = unknown;
}

/* Controlla il termine numero i: l'identità tra la derivata calcolata qui e
 * la formula (con final = 0 si calcola soltanto, come in 13f) e, se ha un
 * punto, che lì esista; ne mette allora il valore in value. */
static void ck_partial_term(int i, int final) {
    CkPartial *t = &ck_partials[i];
    CkRat derivative = ck_partial_eval(t->of, i);
    for (int j = 0; j < t->order && ck_status == CK_ACCEPTED; j++) {
        /* Le derivate delle lettere annotate valgono per la lettera di
         * prima: si ricalcolano. */
        ck_dx = t->by[j];
        ck_derived = 0;
        derivative = ck_derivative_times(derivative, 1);
    }
    CkRat formula = ck_eval(t->is);
    if (final) ck_calculus_zero(ck_rat_add(derivative, formula, 1), "la derivata calcolata dal verificatore non è la formula del certificato");
    if (!t->at || ck_status != CK_ACCEPTED) return;
    if (ck_abs_count) { ck_unsupported("un valore assoluto in un certificato con un punto: lì servirebbe il segno del suo argomento"); return; }

    /* Il punto: le coordinate, poi F e G con le lettere legate, annotando
     * le condizioni di esistenza. Una costante la decide subito chi la
     * annota (ck_condition(), ck_rat_div()); le altre restano annotate. */
    static const char *const irregular = "in un punto la funzione non è regolare, o la formula della derivata non è definita";
    static const char *const unknown = "non so stabilire che in un punto la funzione è regolare e la formula della derivata è definita";
    CkRat coordinate[CK_MAX_POINT];
    for (int j = 0; j < t->at; j++) coordinate[j] = ck_partial_eval(t->coordinate[j], i);
    if (ck_env_count + t->at > CK_MAX_ENV) { ck_unsupported("troppe coordinate"); return; }
    for (int j = 0; j < t->at; j++) ck_env[ck_env_count++] = (CkBinding){t->letter[j], coordinate[j]};
    ck_divisor_count = ck_condition_count = 0;
    ck_recording = 1;
    ck_partial_eval(t->of, i);
    t->value = ck_eval(t->is);
    ck_recording = 0;
    ck_env_count -= t->at;

    /* Le condizioni rimaste. All'ingresso di questo paragrafo l'esito era
     * "accettato". */
    ck_partial_conditions(irregular, unknown);
}

/* Controlla la tesi claim, un confronto (<, <= o neq): vedi "Un confronto"
 * in testa al capitolo. Il segno di una frazione è il prodotto dei segni del
 * numeratore e del denominatore, che non vale zero: i divisori sono tra le
 * condizioni già controllate, e gli altri fattori del denominatore sono
 * potenze di e e radici, che dove sono definite non valgono zero. */
static void ck_partial_compare(const CkNode *claim) {
    static const char *const undefined = "un membro di un confronto non è definito";
    static const char *const unknown = "non so stabilire che i due membri di un confronto sono definiti";
    int top = 0, bottom = 0;
    if (ck_abs_count) { ck_unsupported("un valore assoluto in un certificato con un confronto: lì servirebbe il segno del suo argomento"); return; }

    /* I due membri, annotando le condizioni di esistenza. */
    ck_divisor_count = ck_condition_count = 0;
    ck_recording = 1;
    CkRat gap = ck_rat_add(ck_partial_eval(claim->a, ck_partial_count), ck_partial_eval(claim->b, ck_partial_count), 1);
    ck_recording = 0;

    /* Un rifiuto durante il calcolo è una condizione che è un numero dalla
     * parte sbagliata, decisa da chi l'ha annotata (un divisore nullo, il
     * logaritmo di un numero non positivo): il motivo, qui, è lo stesso. */
    if (ck_status == CK_REJECTED) ck_reason = undefined;
    if (ck_status != CK_ACCEPTED) return;
    ck_partial_conditions(undefined, unknown);
    if (ck_status != CK_ACCEPTED) return;

    /* Il segno della differenza, e il confronto. Se ck_endpoint() ha già
     * detto "non controllabile", il motivo giusto è questo. */
    if (!ck_partial_poly_sign(gap.num, &top) || !ck_partial_poly_sign(gap.den, &bottom) || bottom == 0) {
        static const char *const sign = "non so stabilire il segno della differenza dei due membri di un confronto: non è un numero di cui il verificatore sa "
                                        "leggere il segno";
        ck_unsupported(sign);
        if (ck_status == CK_UNSUPPORTED) ck_reason = sign;
        return;
    }
    int side = top * bottom;
    int holds = claim->kind == CK_NEQ ? side != 0 : claim->kind == CK_LESS ? side < 0 : side <= 0;
    if (!holds) ck_reject("un confronto tra due numeri non vale");
}

/* Fa i conti del certificato, con le tesi claim[]; con final = 0 è una
 * valutazione di prova, di cui contano solo l'unità e i riferimenti (13f).
 * Per ogni scelta dei segni dei valori assoluti (13f): i termini
 * nell'ordine, poi le tesi. */
static void ck_partial_pass(const CkNode *const *claim, int claims, int final) {
    ck_real = 1;
    ck_numeric = 0;
    ck_shift = 0;
    ck_env_count = 0;
    ck_brick_count = 0;
    ck_abs_count = 0;
    for (int i = 0; i < ck_partial_count; i++) {
        ck_collect_abs(ck_partials[i].of);
        ck_collect_abs(ck_partials[i].is);
        for (int j = 0; j < ck_partials[i].at; j++) ck_collect_abs(ck_partials[i].coordinate[j]);
    }
    for (int i = 0; i < claims; i++) ck_collect_abs(claim[i]);
    for (ck_abs_pattern = 0; ck_abs_pattern < 1u << ck_abs_count && ck_status == CK_ACCEPTED; ck_abs_pattern++) {
        for (int i = 0; i < ck_partial_count && ck_status == CK_ACCEPTED; i++) ck_partial_term(i, final);
        for (int i = 0; i < claims && ck_status == CK_ACCEPTED; i++) {
            /* Un confronto si decide solo nella valutazione finale, con
             * l'unità ormai fissata; prima si calcola soltanto. */
            if (final && claim[i]->kind != CK_EQ) { ck_partial_compare(claim[i]); continue; }
            CkRat gap = ck_rat_add(ck_partial_eval(claim[i]->a, ck_partial_count), ck_partial_eval(claim[i]->b, ck_partial_count), 1);
            if (final) ck_calculus_zero(gap, "i due membri di una tesi non sono uguali");
        }
    }
    ck_abs_pattern = 0;
}

/* Legge e controlla un certificato partial, dalla riga dopo l'intestazione
 * fino a "end" compreso. */
static void ck_check_partial(void) {
    static const char *const names = "certificato scritto male: il nome di un termine è usato come lettera, o prima della sua voce";
    const CkNode *claim[CK_MAX_CLAIMS];
    int claims = 0;
    ck_partial_count = 0;

    /* Le voci term. */
    for (ck_next_line(); ck_status == CK_ACCEPTED && ck_word("term"); ck_next_line()) {
        CkPartial *t = &ck_partials[ck_partial_count];
        if (ck_partial_count == CK_MAX_PARTIALS) { ck_unsupported("troppe voci term"); return; }
        memset(t, 0, sizeof *t);
        ck_skip();
        if (!isalpha((unsigned char)*ck_cursor) || isalnum((unsigned char)ck_cursor[1])) { ck_reject("certificato scritto male: il nome di un termine è una lettera"); return; }
        t->name = *ck_cursor++;
        t->of = ck_read_voice("of");
        ck_next_line();
        if (!ck_word("by")) { ck_reject("certificato scritto male: una voce manca o è fuori posto"); return; }
        for (ck_skip(); isalpha((unsigned char)*ck_cursor) && !isalnum((unsigned char)ck_cursor[1]); ck_skip()) {
            if (t->order == CK_MAX_DERIVATIVE) { ck_unsupported("ordine di derivazione che il verificatore non tratta"); return; }
            t->by[t->order++] = *ck_cursor++;
        }
        t->is = ck_read_voice("is");
        ck_next_line();
        if (ck_word("at")) {
            for (ck_skip(); isalpha((unsigned char)*ck_cursor) && ck_status == CK_ACCEPTED; ck_skip()) {
                if (t->at == CK_MAX_POINT) { ck_unsupported("troppe coordinate in un punto"); return; }
                t->letter[t->at] = *ck_cursor++;
                t->coordinate[t->at++] = ck_read();
            }
            if (!t->at) { ck_reject("certificato scritto male: un punto senza coordinate"); return; }
        }
        if (ck_status == CK_ACCEPTED) ck_partial_count++;
    }

    /* Le voci statement, e la fine. */
    for (; ck_status == CK_ACCEPTED && ck_word("statement"); ck_next_line()) {
        if (claims == CK_MAX_CLAIMS) { ck_unsupported("troppe voci statement"); return; }
        claim[claims] = ck_read();
        if (ck_status != CK_ACCEPTED) return;
        CkKind kind = claim[claims]->kind;
        if (kind != CK_EQ && kind != CK_NEQ && kind != CK_LESS && kind != CK_LESS_EQ) { ck_unsupported("una tesi che non è un'uguaglianza né un confronto"); return; }
        claims++;
    }
    if (ck_status != CK_ACCEPTED) return;
    if (!ck_word("end")) { ck_reject("certificato scritto male: voce sconosciuta o \"end\" mancante"); return; }
    if (!ck_partial_count && !claims) { ck_reject("certificato scritto male: non afferma nulla"); return; }

    /* I nomi (vedi la testa del capitolo). */
    for (int i = 0; i < ck_partial_count; i++) {
        char name = ck_partials[i].name;
        for (int j = 0; j < ck_partial_count; j++) {
            const CkPartial *t = &ck_partials[j];
            int clash = (j != i && t->name == name) || ck_mentions(t->is, name) || (j <= i && ck_mentions(t->of, name));
            for (int k = 0; k < t->order; k++) clash |= t->by[k] == name;
            for (int k = 0; k < t->at; k++) clash |= t->letter[k] == name || (j <= i && ck_mentions(t->coordinate[k], name));
            if (clash) { ck_reject(names); return; }
        }

        /* Un punto dà un valore solo a ogni lettera. */
        for (int k = 0; k < ck_partials[i].at; k++)
            for (int m = 0; m < k; m++)
                if (ck_partials[i].letter[m] == ck_partials[i].letter[k]) { ck_reject("certificato scritto male: un punto dà due valori alla stessa lettera"); return; }
    }

    /* Le tre valutazioni, come in 13f. La variabile numero 0 è la prima
     * lettera rispetto a cui si deriva, se ce n'è una: è di lei che parlano
     * i casi 13d-3 e 13d-4 della prova dello zero. */
    size_t mark = ck_used;
    ck_unit = 1;
    ck_root_unit_count = 0;
    ck_variable = 0;
    for (int pass = 0; pass < 3 && ck_status == CK_ACCEPTED; pass++) {
        ck_trial = pass < 2;
        ck_learning = pass == 0;
        if (pass < 2) {
            ck_used = mark;
            ck_var_count = 0;
            ck_sign_var = -1;
            for (int i = 0; i < ck_partial_count && ck_var_count == 0; i++)
                if (ck_partials[i].order) ck_var_letter(ck_partials[i].by[0]);
        }
        ck_partial_pass(claim, claims, pass == 2);
    }
    ck_real = ck_recording = 0;
}

/* =============================================================================
 * 19. IDENTITÀ CON GLI INDICI
 * ============================================================================
 *
 * Le identità del calcolo tensoriale scritte con gli indici, in dimensione
 * fissa: delta di Kronecker, simbolo di Levi-Civita, componenti di tensori
 * qualsiasi, con la convenzione di Einstein sugli indici ripetuti. Il
 * certificato è l'enunciato, la dimensione e ciò che se ne afferma:
 *
 *     certificate indices
 *     dimension 3
 *     statement (= (* (eps i j k) (eps i m n)) (- (* (delta j m) (delta k n)) (* (delta j n) (delta k m))))
 *     holds
 *     end
 *
 * oppure, per un'identità falsa, un punto in cui non vale, con i valori dei
 * due membri in quel punto (le voci left e right sono facoltative):
 *
 *     certificate indices
 *     dimension 3
 *     statement (= (eps i j k) (eps j i k))
 *     fails i 1 j 2 k 3
 *     left 1
 *     right -1
 *     end
 *
 * LA NOTAZIONE
 *
 *     espr := intero | (frac p q) | (neg e) | (+ e e) | (- e e) | (* e e)
 *           | (delta x y) | (eps x ... x) | (t A x ... x)
 *           | (metric x y) | (inverse x y)
 *     x    := una lettera, cioè un indice | un intero positivo, cioè un valore
 *
 * A è una lettera, il nome di un tensore; (t A) senza indici è uno scalare.
 * Le lettere degli indici e quelle dei nomi non si confondono: stanno in
 * posti diversi.
 *
 * IL TEOREMA
 *
 * Sia d la dimensione. Ogni indice varia tra gli interi da 1 a d.
 *
 *   - (delta x y) vale 1 se x = y, 0 altrimenti.
 *   - (eps x1 ... xd), con d indici, vale 0 se due indici coincidono;
 *     altrimenti (x1, ..., xd) è una permutazione di (1, ..., d) e il valore
 *     è il suo segno: 1 se le coppie fuori ordine (i < j con xi > xj) sono
 *     in numero pari, -1 se dispari. In particolare (eps 1 2 ... d) vale 1.
 *   - (t A x1 ... xr) è la componente (x1, ..., xr) di A: A è una funzione
 *     qualsiasi dalle r-uple di interi da 1 a d ai numeri reali. Ha sempre
 *     lo stesso numero r di indici.
 *   - In un prodotto una lettera che compare due volte è sommata da 1 a d;
 *     una che compare una volta è libera (convenzione di Einstein; le regole
 *     esatte sono in ck_ix_scan()). I due membri hanno gli stessi indici
 *     liberi; il numero 0 scritto da solo, come membro o come addendo, sta
 *     per il tensore nullo, e ha gli indici liberi dell'altro.
 *
 * Con la voce "holds": per ogni scelta dei tensori nominati, e per ogni
 * valore da 1 a d di ciascun indice libero, i due membri sono uguali.
 *
 * Con la voce "fails": con gli indici liberi ai valori scritti, i due membri
 * sono due polinomi diversi nelle componenti dei tensori (due numeri diversi,
 * se di tensori non ce n'è). Esistono quindi dei tensori per cui in quel
 * punto l'uguaglianza non vale, e l'enunciato "per ogni scelta dei tensori e
 * degli indici liberi" è falso. Con le voci left e right, in più: in quel
 * punto i due membri sono proprio i polinomi scritti lì.
 *
 * LA METRICA
 *
 * Con la voce in più
 *
 *     metric c1 c2 ... cd
 *
 * (d numeri razionali diversi da zero, interi o (frac p q)) l'enunciato può
 * usare altri due simboli: (metric x y), che vale c_x se x = y e 0
 * altrimenti, e (inverse x y), che vale 1/c_x se x = y e 0 altrimenti. Sono
 * le componenti di una matrice diagonale e della sua inversa: il prodotto
 * delle due, sommato sull'indice comune, è la delta, perché c_x per 1/c_x fa
 * 1. Il teorema è lo stesso, con questi due simboli in più.
 *
 * Il certificato non parla di indici in alto e in basso, né di tensori
 * simmetrici. Un enunciato con una metrica dichiarata, in cui un indice
 * alzato o abbassato è una contrazione con la metrica, arriva qui già
 * svolto: T^{i}, con T dato in basso, è scritto (* (inverse i y) (t T y)).
 * Che lo svolgimento dica la stessa cosa dell'enunciato di partenza non lo
 * controlla questo programma: ne risponde chi ha scritto il certificato.
 * Lo stesso per i valori degli indici: qui vanno da 1 a d, anche se
 * l'enunciato di partenza li contava da 0, e per i nomi degli indici, che
 * qui sono lettere latine.
 *
 * LA METRICA CON FUNZIONI
 *
 * Un numero della voce metric può essere sostituito da
 *
 *     (/ N D)
 *
 * con N e D due espressioni della notazione qui sopra senza lettere tra gli
 * indici, senza tensori dati e senza metrica: due polinomi negli scalari e
 * nelle componenti dei tensori liberi, nessuno dei due il polinomio nullo.
 * Allora (metric x x) vale la frazione N_x / D_x e (inverse x x) vale D_x /
 * N_x. Per esempio "metric 1 (/ (* (t r) (t r)) 1)" è la metrica del piano
 * in coordinate polari, diag(1, r^2), con r uno scalare qualsiasi.
 *
 * Il teorema, con una metrica di funzioni. "Per ogni scelta dei tensori
 * liberi" diventa: per ogni scelta in cui ogni N_x e ogni D_x è diverso da
 * zero, cioè in cui la metrica è definita e invertibile. Con "holds", lì i
 * due membri sono uguali; con "fails", nel punto scritto sono diversi per
 * qualche scelta di quelle. Dove un N_x o un D_x si annulla il certificato
 * non dice nulla.
 *
 * Come si controlla senza dividere. Chiamiamo fattori i polinomi N_1, D_1,
 * ..., N_d, D_d. Ogni valore che il conto incontra è un polinomio diviso
 * per un prodotto di potenze dei fattori (CkIxValue): la metrica e la sua
 * inversa lo sono, e somme e prodotti di valori così lo sono ancora, perché
 * due di loro si portano allo stesso denominatore moltiplicando i
 * numeratori per i fattori che mancano. Non serve mai dividere né
 * semplificare. Alla fine due valori A / F e B / G, con F e G prodotti di
 * potenze dei fattori, si confrontano così: sia H il prodotto con, per
 * ogni fattore, la potenza più alta tra le due; si confrontano i polinomi
 * A (H / F) e B (H / G), dove H / F e H / G sono ancora prodotti di fattori.
 *
 *   Perché è esatto. Sia P il prodotto di tutti i fattori: non è il
 *   polinomio nullo, perché nessun fattore lo è e un prodotto di polinomi
 *   non nulli non è nullo (il termine più alto del prodotto, in un ordine
 *   dei monomi, è il prodotto dei termini più alti). Se A (H / F) e B (H /
 *   G) sono lo stesso polinomio, dove P non vale zero si divide per H e le
 *   due frazioni sono uguali. Viceversa, se le due frazioni sono uguali in
 *   ogni punto in cui P non vale zero, il polinomio (A (H / F) - B (H / G))
 *   P vale zero dappertutto: dove P non vale zero per l'ipotesi, altrove
 *   perché c'è P. Per il Fatto qui sotto è il polinomio nullo, e poiché P
 *   non lo è, lo è A (H / F) - B (H / G). Quindi i due polinomi coincidono
 *   esattamente quando le frazioni sono uguali dove la metrica è definita
 *   e invertibile; e se non coincidono, c'è una scelta di quelle in cui le
 *   frazioni sono diverse.
 *
 * LE COMPONENTI DATE
 *
 * Con una voce in più, anche ripetuta per tensori diversi,
 *
 *     given A r e_1 e_2 ... e_N
 *
 * il tensore A, con r indici, non è più qualsiasi: è dato per componenti.
 * Gli elementi sono N = d^r, tutti sulla stessa riga, e sono espressioni
 * della notazione qui sopra senza lettere tra gli indici e senza tensori
 * dati. La componente (x1, ..., xr) di A vale l'elemento di posto
 * 1 + (x1 - 1) d^(r-1) + ... + (xr - 1): l'ultimo indice varia per primo,
 * come in una tabella letta per righe. Per esempio, in dimensione 2,
 *
 *     given F 2 0 (t b) (neg (t b)) 0
 *
 * dice F_11 = 0, F_12 = b, F_21 = -b, F_22 = 0, con b uno scalare qualsiasi.
 *
 * Il teorema, con le voci given. Chiamiamo liberi i tensori nominati che non
 * hanno una voce given. Ogni elemento è un polinomio nelle componenti dei
 * tensori liberi, e dove l'enunciato scrive una componente di un tensore
 * dato si intende il suo elemento. Con "holds": per ogni scelta dei tensori
 * liberi, e per ogni valore da 1 a d di ciascun indice libero, i due membri
 * sono uguali. Con "fails": nel punto scritto i due membri sono due
 * polinomi diversi nelle componenti dei tensori liberi, quindi per qualche
 * scelta dei tensori liberi lì l'uguaglianza non vale.
 *
 * Perché è lo stesso conto. L'ipotesi "A ha queste componenti" dice proprio
 * che ogni componente di A è il suo elemento: sostituire è usare l'ipotesi,
 * né più né meno. Dopo la sostituzione ogni membro, in un punto, è ancora
 * una somma di prodotti di componenti e di numeri, cioè un polinomio, ma
 * nelle sole componenti dei tensori liberi; e quelle sono davvero
 * indeterminate indipendenti, perché di un tensore libero non si sa nulla.
 * Il Fatto qui sotto si applica a loro, e decide in tutti e due i versi.
 *
 * Perché un elemento non può nominare un tensore dato. Le voci given
 * sarebbero allora un sistema di equazioni tra componenti, A_1 = A_2 + 1 e
 * A_2 = A_1, che può non avere soluzioni: "per ogni scelta dei tensori che
 * hanno queste componenti" sarebbe vero a vuoto, e si dimostrerebbe
 * qualunque cosa. Con elementi fatti solo di tensori liberi le componenti
 * date esistono sempre e sono determinate: non c'è nulla di vuoto.
 *
 * Che gli elementi siano proprio quelli che l'enunciato di partenza
 * intendeva (le righe e le colonne di una tabella, gli indici in alto o in
 * basso) non lo controlla questo programma: riceve gli elementi già letti.
 *
 * PERCHÉ IL CONTO È COMPLETO
 *
 * Qui non c'è nulla da cercare: i valori degli indici liberi sono un numero
 * finito, d elevato al numero degli indici liberi, e in ognuno ogni somma ha
 * un numero finito di addendi. Che provarli tutti decida l'enunciato, in
 * tutti e due i versi, segue da questo fatto.
 *
 *   Fatto. Un polinomio a coefficienti razionali in m indeterminate che vale
 *   zero per ogni scelta di valori reali è il polinomio nullo: non ha
 *   termini. Per induzione su m. Con m = 1, un polinomio non nullo di grado
 *   g ha al più g radici, e i numeri reali sono infiniti. Con m > 1 lo si
 *   scrive come polinomio nell'ultima indeterminata, con coefficienti che
 *   sono polinomi nelle altre: fissati dei valori per le prime m - 1 diventa
 *   un polinomio in una sola indeterminata che vale sempre zero, e allora i
 *   suoi coefficienti sono zero; questo vale per ogni scelta di quei valori,
 *   quindi per l'ipotesi induttiva ogni coefficiente è il polinomio nullo.
 *
 * Fissati gli indici liberi, ogni membro si calcola con somme e prodotti di
 * componenti, di numeri, di 0 e di 1 e -1: è un polinomio nelle componenti,
 * e il capitolo 4 ne dà la forma canonica, in cui due polinomi sono uguali
 * esattamente quando hanno gli stessi termini. Se le due forme coincidono, i
 * due membri sono uguali per ogni scelta delle componenti. Se non
 * coincidono, per il Fatto la differenza non vale zero per qualche scelta
 * delle componenti: lì l'uguaglianza è falsa. Quindi "holds" è accettato
 * solo se l'enunciato è vero, "fails" solo se è falso.
 *
 * Trattare le componenti come indeterminate indipendenti è giusto perché lo
 * sono: di un tensore qualsiasi non si sa nulla.
 *
 * I POLINOMI DI QUESTO CAPITOLO
 *
 * Non sono quelli del capitolo 4. Là ogni termine porta un esponente per
 * ognuna delle indeterminate, che sono al più CK_MAX_VARS: va bene per n, i
 * parametri e qualche somma. Qui le indeterminate sono le componenti dei
 * tensori, e tre matrici in tre dimensioni ne hanno già 27; in compenso in
 * un termine se ne moltiplicano poche, tante quanti sono i simboli scritti
 * in un prodotto. Un termine porta allora l'elenco delle componenti che
 * moltiplica, e le componenti diverse non hanno un tetto.
 *
 * La forma è canonica, e da qui viene l'unica domanda che conta, "sono lo
 * stesso polinomio?". Una componente è un numero intero, che dice quale
 * tensore e quale posto; un monomio è l'elenco delle sue componenti in
 * ordine non decrescente, con le ripetizioni (a_1 a_1 a_2 è a_1 al quadrato
 * per a_2): due prodotti delle stesse componenti, comunque ordinati, danno
 * lo stesso elenco, perché il prodotto è commutativo. Un polinomio è
 * l'elenco dei suoi termini in ordine di monomio, senza monomi ripetuti e
 * senza coefficienti nulli. Ogni polinomio si scrive in un modo solo come
 * somma di monomi diversi con coefficienti non nulli: quindi due polinomi
 * sono uguali esattamente quando i due elenchi coincidono.
 *
 * I limiti: CK_IX_MAX_DEGREE componenti in un termine, CK_MAX_TERMS termini
 * in un prodotto, la memoria, il budget di lavoro. Oltre, la risposta è
 * "non so controllarlo".
 */

/* Tipi di nodo di un'espressione con gli indici. */
typedef enum { CK_IX_NUMBER, CK_IX_DELTA, CK_IX_EPS, CK_IX_TENSOR, CK_IX_METRIC, CK_IX_INVERSE, CK_IX_NEG, CK_IX_ADD, CK_IX_SUB, CK_IX_MUL } CkIxKind;

/* Un insieme di lettere usate come indici: il bit di posto ck_ix_slot(c)
 * dice se c'è la lettera c. Le lettere sono 52. */
typedef unsigned long long CkIxSet;
#define CK_IX_LETTERS 52

/* Un nodo dell'albero di un'espressione con gli indici. Sta nell'arena.
 *   NUMBER: number.
 *   DELTA, EPS, TENSOR, METRIC, INVERSE: i rank indici di index[]; un indice
 *     che è una lettera vale il suo posto, da 0 a 51, uno che è un numero v
 *     vale -v. TENSOR ha anche name, la lettera del tensore.
 *   NEG: a.   ADD, SUB, MUL: a e b.
 * free, bound e here li calcola ck_ix_scan(): le lettere libere nel nodo,
 * quelle sommate nel nodo o più in basso, quelle sommate proprio qui. */
typedef struct CkIx CkIx;
struct CkIx {
    CkIxKind kind;
    CkNum number;
    char name;
    int rank;
    long long *index;
    CkIxSet free, bound, here;
    CkIx *a, *b;
};

/* Quante componenti si possono moltiplicare in un termine. Con 16 un termine
 * sta nel blocco di riserva di ck_alloc(). */
#define CK_IX_MAX_DEGREE 16

/* Un termine di un polinomio nelle componenti: il coefficiente per il
 * prodotto delle prime degree voci di factor[], che sono componenti (vedi
 * ck_ix_symbol()) in ordine non decrescente; le altre voci sono zero. */
typedef struct {
    CkNum coef;
    int degree;
    long long factor[CK_IX_MAX_DEGREE];
} CkIxTerm;

/* Un polinomio nelle componenti. Invariante: i termini sono in ordine
 * crescente di monomio (ck_ix_term_cmp()), con monomi tutti diversi e
 * coefficienti non nulli. count == 0 è il polinomio nullo. I termini stanno
 * nell'arena. */
typedef struct {
    int count;
    CkIxTerm *term;
} CkIxPoly;

_Static_assert(sizeof(CkIxTerm) <= CK_SPARE_BYTES, "il blocco di riserva di ck_alloc() deve contenere un termine");

/* Confronta i monomi di due termini: negativo, zero o positivo. Prima il
 * numero delle componenti, poi le componenti una per una. */
static int ck_ix_term_cmp(const void *a, const void *b) {
    const CkIxTerm *x = a, *y = b;
    if (x->degree != y->degree) return x->degree < y->degree ? -1 : 1;
    for (int i = 0; i < x->degree; i++)
        if (x->factor[i] != y->factor[i]) return x->factor[i] < y->factor[i] ? -1 : 1;
    return 0;
}

/* Ritorna il polinomio dei count termini di t, messi in ordine e sommati
 * dove il monomio coincide. Usa t stesso come memoria del risultato. */
static CkIxPoly ck_ix_poly_build(CkIxTerm *t, int count) {
    int kept = 0;
    qsort(t, (size_t)count, sizeof *t, ck_ix_term_cmp);
    for (int i = 0; i < count; i++) {
        if (kept > 0 && ck_ix_term_cmp(&t[kept - 1], &t[i]) == 0) t[kept - 1].coef = ck_num_add(t[kept - 1].coef, t[i].coef);
        else t[kept++] = t[i];
        if (t[kept - 1].coef.num == 0) kept--;
    }
    return (CkIxPoly){kept, t};
}

/* Ritorna il polinomio costante c. */
static CkIxPoly ck_ix_poly_number(CkNum c) {
    CkIxTerm *t = ck_alloc(sizeof *t);
    memset(t, 0, sizeof *t);
    t->coef = c;
    return (CkIxPoly){c.num != 0, t};
}

/* Ritorna a + b, oppure a - b se minus è diverso da zero. */
static CkIxPoly ck_ix_poly_add(CkIxPoly a, CkIxPoly b, int minus) {
    CkIxTerm *t = ck_alloc(sizeof *t * ((size_t)a.count + (size_t)b.count + 1));
    if (ck_status != CK_ACCEPTED) return (CkIxPoly){0, t};
    memcpy(t, a.term, sizeof *t * (size_t)a.count);
    memcpy(t + a.count, b.term, sizeof *t * (size_t)b.count);
    for (int i = 0; minus && i < b.count; i++) t[a.count + i].coef = ck_num_neg(t[a.count + i].coef);
    return ck_ix_poly_build(t, a.count + b.count);
}

/* Ritorna a * b: ogni termine dell'uno per ogni termine dell'altro. Le
 * componenti dei due termini, già in ordine, si fondono in ordine. */
static CkIxPoly ck_ix_poly_mul(CkIxPoly a, CkIxPoly b) {
    long long size = (long long)a.count * b.count;
    if (size > CK_MAX_TERMS) { ck_unsupported("polinomi troppo grandi per il verificatore"); size = 0; }
    CkIxTerm *t = ck_alloc(sizeof *t * (size_t)(size + 1));
    if (ck_status != CK_ACCEPTED) return (CkIxPoly){0, t};
    int count = 0;
    for (int i = 0; i < a.count; i++)
        for (int j = 0; j < b.count; j++) {
            const CkIxTerm *x = &a.term[i], *y = &b.term[j];
            CkIxTerm *out = &t[count++];
            memset(out, 0, sizeof *out);
            if (x->degree + y->degree > CK_IX_MAX_DEGREE) { ck_unsupported("troppe componenti moltiplicate in un termine per il verificatore"); return (CkIxPoly){0, t}; }
            out->coef = ck_num_mul(x->coef, y->coef);
            for (int p = 0, q = 0; p < x->degree || q < y->degree; )
                out->factor[out->degree++] = q == y->degree || (p < x->degree && x->factor[p] <= y->factor[q]) ? x->factor[p++] : y->factor[q++];
        }
    return ck_ix_poly_build(t, count);
}

/* Ritorna 1 se a e b sono lo stesso polinomio: grazie alla forma canonica,
 * lo stesso elenco di termini. */
static int ck_ix_poly_equal(CkIxPoly a, CkIxPoly b) {
    if (a.count != b.count) return 0;
    for (int i = 0; i < a.count; i++)
        if (ck_ix_term_cmp(&a.term[i], &b.term[i]) != 0 || a.term[i].coef.num != b.term[i].coef.num || a.term[i].coef.den != b.term[i].coef.den)
            return 0;
    return 1;
}

/* Lo stato del controllo in corso: la dimensione; il valore di ogni lettera,
 * da 1 a d, nel punto che si sta calcolando; il rango del tensore di ogni
 * nome, -1 finché non lo si è incontrato; il lavoro fatto, da confrontare
 * con ck_eval_limit; i numeri della voce metric, o NULL se non c'è. */
static _Thread_local long long ck_ix_dimension;
static _Thread_local long long ck_ix_value[CK_IX_LETTERS];
static _Thread_local int ck_ix_rank[CK_IX_LETTERS];
static _Thread_local long long ck_ix_steps;
static _Thread_local const CkNum *ck_ix_metric;

/* Le voci given: per il nome di ogni tensore dato gli alberi dei suoi
 * elementi, nell'ordine in cui sono scritti, e quanti sono; NULL per un
 * tensore libero. ck_ix_in_given vale 1 mentre ck_ix_scan() guarda un
 * elemento, che non può nominare un tensore dato. */
static _Thread_local CkIx **ck_ix_given[CK_IX_LETTERS];
static _Thread_local long long ck_ix_given_count[CK_IX_LETTERS];
static _Thread_local int ck_ix_in_given;

/* Quanti indici può avere un tensore dato. Il limite serve solo a non
 * contare all'infinito in dimensione 1, dove d^r vale 1 per ogni r. */
#define CK_IX_MAX_GIVEN_RANK 64

/* La metrica con funzioni (vedi la testa del capitolo). I fattori sono al
 * più 16: una metrica di funzioni in al più otto dimensioni. ck_ix_factor[]
 * sono i fattori, per l'elemento di posto i (da 0) il numeratore in 2 i e
 * il denominatore in 2 i + 1; ck_ix_factors quanti sono, 0 con una metrica
 * di numeri o senza metrica. ck_ix_has_metric dice se i simboli metric e
 * inverse si possono usare: c'è la voce, e non si sta guardando un suo
 * elemento. */
#define CK_IX_MAX_FACTORS 16
static _Thread_local CkIxPoly ck_ix_factor[CK_IX_MAX_FACTORS];
static _Thread_local int ck_ix_factors;
static _Thread_local int ck_ix_has_metric;

/* Un valore del conto: il polinomio num diviso per il prodotto dei fattori
 * della metrica, il fattore di posto k elevato a power[k]. Senza una metrica
 * di funzioni le potenze sono tutte zero, e il valore è il polinomio. */
typedef struct {
    CkIxPoly num;
    unsigned char power[CK_IX_MAX_FACTORS];
} CkIxValue;

/* Ritorna il valore che è il polinomio p, senza denominatore. */
static CkIxValue ck_ix_plain(CkIxPoly p) {
    CkIxValue v;
    memset(&v, 0, sizeof v);
    v.num = p;
    return v;
}

/* Ritorna il numeratore di v portato al denominatore con le potenze to[],
 * ognuna almeno quella di v: moltiplicato per ogni fattore tante volte
 * quante ne mancano. */
static CkIxPoly ck_ix_lift(CkIxValue v, const unsigned char *to) {
    CkIxPoly p = v.num;
    for (int k = 0; k < ck_ix_factors; k++)
        for (int n = v.power[k]; n < to[k] && ck_status == CK_ACCEPTED; n++) p = ck_ix_poly_mul(p, ck_ix_factor[k]);
    return p;
}

/* Mette in top[] la potenza più alta di ogni fattore tra a e b: il
 * denominatore comune dei due. */
static void ck_ix_common(CkIxValue a, CkIxValue b, unsigned char *top) {
    for (int k = 0; k < CK_IX_MAX_FACTORS; k++) top[k] = a.power[k] > b.power[k] ? a.power[k] : b.power[k];
}

/* Ritorna a + b, oppure a - b se minus è diverso da zero, al denominatore
 * comune. Una somma nulla non ha denominatore. */
static CkIxValue ck_ix_value_add(CkIxValue a, CkIxValue b, int minus) {
    CkIxValue sum;
    ck_ix_common(a, b, sum.power);
    CkIxPoly left = ck_ix_lift(a, sum.power);
    sum.num = ck_ix_poly_add(left, ck_ix_lift(b, sum.power), minus);
    return sum.num.count ? sum : ck_ix_plain(sum.num);
}

/* Ritorna a b: il prodotto dei numeratori, sul prodotto dei denominatori.
 * Un prodotto nullo non ha denominatore. */
static CkIxValue ck_ix_value_mul(CkIxValue a, CkIxValue b) {
    CkIxValue product;
    product.num = ck_ix_poly_mul(a.num, b.num);
    for (int k = 0; k < CK_IX_MAX_FACTORS; k++) {
        if (a.power[k] + b.power[k] > UCHAR_MAX) { ck_unsupported("denominatori troppo grandi per il verificatore"); return ck_ix_plain(product.num); }
        product.power[k] = (unsigned char)(a.power[k] + b.power[k]);
    }
    return product.num.count ? product : ck_ix_plain(product.num);
}

/* Ritorna 1 se a e b sono lo stesso valore dove la metrica è definita e
 * invertibile: portati al denominatore comune, hanno lo stesso numeratore
 * (il perché è in testa al capitolo). */
static int ck_ix_value_equal(CkIxValue a, CkIxValue b) {
    unsigned char top[CK_IX_MAX_FACTORS];
    ck_ix_common(a, b, top);
    CkIxPoly left = ck_ix_lift(a, top);
    return ck_ix_poly_equal(left, ck_ix_lift(b, top));
}

/* Ritorna 1 se node è un simbolo con gli indici. */
static int ck_ix_is_symbol(const CkIx *node) {
    return node->kind == CK_IX_DELTA || node->kind == CK_IX_EPS || node->kind == CK_IX_TENSOR || node->kind == CK_IX_METRIC || node->kind == CK_IX_INVERSE;
}

/* Ritorna 1 se c è una lettera latina. Non usa isalpha(), che dipende dalla
 * lingua del sistema. */
static int ck_ix_is_letter(int c) { return (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z'); }

/* Ritorna il posto della lettera latina c tra le 52: prima le minuscole. */
static int ck_ix_slot(int c) { return c >= 'a' ? c - 'a' : 26 + c - 'A'; }

/* Legge gli indici di un simbolo, fino alla parentesi chiusa, e li mette in
 * node. Ogni indice è una lettera sola o un intero positivo, e dopo viene
 * uno spazio o la parentesi. */
static void ck_ix_read_indices(CkIx *node) {
    /* Quanti sono: le parole fino alla parentesi. */
    int count = 0;
    for (const char *p = ck_cursor; ; count++) {
        while (*p == ' ' || *p == '\t') p++;
        if (!*p || *p == ')' || *p == '\n' || count == INT_MAX - 1) break;
        while (*p && !isspace((unsigned char)*p) && *p != ')') p++;
    }
    node->index = ck_alloc(sizeof *node->index * ((size_t)count + 1));
    if (ck_status != CK_ACCEPTED) return;
    for (int i = 0; i < count; i++) {
        long long value;
        ck_skip();
        if (ck_ix_is_letter(*ck_cursor)) node->index[i] = ck_ix_slot(*ck_cursor++);
        else if (ck_read_integer(&value) && value >= 1) node->index[i] = -value;
        else { ck_reject("certificato scritto male: un indice è una lettera o un intero positivo"); return; }
        if (*ck_cursor != ' ' && *ck_cursor != '\t' && *ck_cursor != ')') { ck_reject("certificato scritto male: un indice è una lettera o un intero positivo"); return; }
    }
    node->rank = count;
}

/* Legge un'espressione con gli indici e ne ritorna l'albero. Un testo che
 * non segue la notazione rende il certificato sbagliato; una parola
 * sconosciuta lo rende non controllabile. */
static CkIx *ck_ix_read(void) {
    static const struct { const char *word; CkIxKind kind; int operands; } table[] = {
        {"neg", CK_IX_NEG, 1}, {"+", CK_IX_ADD, 2}, {"-", CK_IX_SUB, 2}, {"*", CK_IX_MUL, 2},
        {"delta", CK_IX_DELTA, 0}, {"eps", CK_IX_EPS, 0}, {"t", CK_IX_TENSOR, 0}, {"metric", CK_IX_METRIC, 0}, {"inverse", CK_IX_INVERSE, 0},
    };
    long long value, below;
    CkIx *node = ck_alloc(sizeof *node);
    memset(node, 0, sizeof *node);
    node->number = ck_num_int(0);
    if (ck_status != CK_ACCEPTED) return node;

    /* Un numero intero. */
    ck_skip();
    if (ck_read_integer(&value)) { node->number = ck_num_int(value); return node; }
    if (ck_status != CK_ACCEPTED) return node;

    /* Una parentesi: la parola, poi i suoi argomenti. */
    if (*ck_cursor != '(') { ck_reject("certificato scritto male: espressione attesa"); return node; }
    if (ck_depth >= CK_MAX_DEPTH) { ck_unsupported("espressione con troppe parentesi una dentro l'altra"); return node; }
    ck_cursor++;
    ck_depth++;
    if (ck_word("frac")) {
        if (!ck_read_integer(&value) || !ck_read_integer(&below) || below <= 0) ck_reject("certificato scritto male: una frazione ha due interi, con il denominatore positivo");
        else node->number = ck_num_make(value, below);
    } else {
        int found = -1;
        for (int i = 0; i < (int)(sizeof table / sizeof *table) && found < 0; i++)
            if (ck_word(table[i].word)) found = i;
        if (found < 0) { ck_unsupported("il certificato usa un operatore che il verificatore non conosce"); ck_depth--; return node; }
        node->kind = table[found].kind;
        if (table[found].operands > 0) node->a = ck_ix_read();
        if (table[found].operands > 1) node->b = ck_ix_read();
        if (node->kind == CK_IX_TENSOR) {
            /* Il nome del tensore: una lettera sola. */
            ck_skip();
            if (!ck_ix_is_letter(*ck_cursor) || ck_ix_is_letter(ck_cursor[1]) || isdigit((unsigned char)ck_cursor[1])) {
                ck_reject("certificato scritto male: il nome di un tensore è una lettera");
                ck_depth--;
                return node;
            }
            node->name = *ck_cursor++;
        }
        if (table[found].operands == 0) ck_ix_read_indices(node);
    }
    ck_depth--;
    ck_skip();
    if (ck_status == CK_ACCEPTED && *ck_cursor != ')') ck_reject("certificato scritto male: parentesi chiusa attesa");
    else if (ck_status == CK_ACCEPTED) ck_cursor++;
    return node;
}

/* Ritorna 1 se node è il numero 0 scritto da solo: sta per il tensore nullo,
 * che vale zero in ogni punto, e come addendo o come membro ha gli indici
 * liberi dell'altro. */
static int ck_ix_is_zero(const CkIx *node) { return node->kind == CK_IX_NUMBER && node->number.num == 0; }

/* Calcola in ogni nodo di node gli indici liberi, quelli sommati dentro e
 * quelli sommati lì, e controlla che i simboli siano ben formati e che la
 * convenzione di Einstein sia rispettata; altrimenti respinge.
 *
 * Le regole. In un simbolo una lettera scritta due volte è sommata lì, tre
 * volte è un errore. In un prodotto a b una lettera libera in tutti e due i
 * fattori è sommata lì, una libera in uno solo resta libera, e una lettera
 * già sommata dentro un fattore non può comparire nell'altro. In una somma
 * i due addendi hanno gli stessi indici liberi, tranne lo 0 scritto da solo
 * (ck_ix_is_zero()).
 *
 * Perché così ogni espressione ha un solo valore. Svolgendo le parentesi si
 * ottiene una somma di prodotti di simboli e di numeri, e le regole dicono
 * che in ognuno di quei prodotti una lettera compare al più due volte: è
 * la convenzione di Einstein, che dà un senso proprio a quelli. Calcolare
 * ogni somma nel nodo più basso che contiene le due occorrenze della
 * lettera, come fa ck_ix_eval(), dà lo stesso numero dei prodotti svolti,
 * per la proprietà distributiva. */
static void ck_ix_scan(CkIx *node) {
    if (ck_status != CK_ACCEPTED || node->kind == CK_IX_NUMBER) return;
    if (ck_ix_is_symbol(node)) {
        /* La forma del simbolo: due indici per la delta, per la metrica e
         * per la sua inversa, che chiedono la voce metric; d per il simbolo
         * di Levi-Civita; sempre lo stesso numero per lo stesso tensore. */
        if (node->kind == CK_IX_DELTA && node->rank != 2) { ck_reject("la delta di Kronecker ha due indici"); return; }
        if ((node->kind == CK_IX_METRIC || node->kind == CK_IX_INVERSE) && node->rank != 2) { ck_reject("la metrica e la sua inversa hanno due indici"); return; }
        if ((node->kind == CK_IX_METRIC || node->kind == CK_IX_INVERSE) && !ck_ix_has_metric) { ck_reject("il certificato usa la metrica senza la voce metric"); return; }
        if (node->kind == CK_IX_EPS && node->rank != ck_ix_dimension) { ck_reject("il simbolo di Levi-Civita ha tanti indici quante sono le dimensioni"); return; }
        if (node->kind == CK_IX_TENSOR) {
            int *rank = &ck_ix_rank[ck_ix_slot(node->name)];
            if (*rank >= 0 && *rank != node->rank) { ck_reject("un tensore compare con due numeri diversi di indici"); return; }
            *rank = node->rank;
            if (ck_ix_in_given && ck_ix_given[ck_ix_slot(node->name)]) { ck_reject("un elemento di una voce given o della voce metric nomina un tensore dato"); return; }
        }

        /* Gli indici: i numeri tra 1 e d, le lettere una o due volte. */
        CkIxSet once = 0, twice = 0;
        for (int i = 0; i < node->rank; i++) {
            long long x = node->index[i];
            if (x < 0) {
                if (-x > ck_ix_dimension) { ck_reject("un indice numerico è fuori dai valori da 1 alla dimensione"); return; }
                continue;
            }
            CkIxSet bit = 1ULL << x;
            if (twice & bit) { ck_reject("un indice compare più di due volte nello stesso simbolo"); return; }
            twice |= once & bit;
            once |= bit;
        }
        node->free = once & ~twice;
        node->here = node->bound = twice;
        return;
    }
    ck_ix_scan(node->a);
    if (node->b) ck_ix_scan(node->b);
    if (ck_status != CK_ACCEPTED) return;
    const CkIx *a = node->a, *b = node->b;
    if (node->kind == CK_IX_NEG) {
        node->free = a->free;
        node->bound = a->bound;
    } else if (node->kind == CK_IX_MUL) {
        if ((a->bound & (b->free | b->bound)) | (b->bound & a->free)) { ck_reject("un indice compare più di due volte in un prodotto"); return; }
        node->here = a->free & b->free;
        node->free = a->free ^ b->free;
        node->bound = a->bound | b->bound | node->here;
    } else {
        if (!ck_ix_is_zero(a) && !ck_ix_is_zero(b) && a->free != b->free) { ck_reject("due addendi hanno indici liberi diversi"); return; }
        node->free = ck_ix_is_zero(a) ? b->free : a->free;
        node->bound = a->bound | b->bound;
    }
}

/* Ritorna il valore dell'indice x nel punto in corso: il numero scritto, o
 * il valore della lettera. */
static long long ck_ix_at(long long x) { return x < 0 ? -x : ck_ix_value[x]; }

static CkIxValue ck_ix_eval(const CkIx *node);

/* Ritorna il valore del simbolo node nel punto in corso, in cui tutte le
 * sue lettere hanno un valore: 0 o 1 per la delta, 0, 1 o -1 per il simbolo
 * di Levi-Civita (le definizioni sono in testa al capitolo), l'indeterminata
 * della componente per un tensore libero, il valore dell'elemento per un
 * tensore dato, l'elemento della diagonale o il suo inverso per la metrica. */
static CkIxValue ck_ix_symbol(const CkIx *node) {
    if (node->kind == CK_IX_DELTA) return ck_ix_plain(ck_ix_poly_number(ck_num_int(ck_ix_at(node->index[0]) == ck_ix_at(node->index[1]))));
    if (node->kind == CK_IX_METRIC || node->kind == CK_IX_INVERSE) {
        /* La metrica è diagonale: c_x sulla diagonale, 0 fuori; l'inversa di
         * una matrice diagonale ha sulla diagonale i reciproci. */
        long long x = ck_ix_at(node->index[0]);
        int inverse = node->kind == CK_IX_INVERSE;
        if (x != ck_ix_at(node->index[1])) return ck_ix_plain(ck_ix_poly_number(ck_num_int(0)));
        if (!ck_ix_factors) return ck_ix_plain(ck_ix_poly_number(inverse ? ck_num_inv(ck_ix_metric[x - 1]) : ck_ix_metric[x - 1]));

        /* Una metrica di funzioni: N_x / D_x, e per l'inversa D_x / N_x. Il
         * fattore che fa da numeratore è il polinomio del valore, l'altro
         * va al denominatore con la potenza 1. */
        int top = (int)(2 * (x - 1)) + inverse, bottom = (int)(2 * (x - 1)) + !inverse;
        CkIxValue entry = ck_ix_plain(ck_ix_factor[top]);
        entry.power[bottom] = 1;
        return entry;
    }
    if (node->kind == CK_IX_EPS) {
        /* Ogni coppia fuori ordine cambia il segno; due indici uguali lo
         * azzerano, e zero resta. Gli indici sono d, con valori da 1 a d:
         * tutti diversi, sono una permutazione. */
        int sign = 1;
        for (int i = 0; i < node->rank; i++)
            for (int j = i + 1; j < node->rank; j++) {
                long long x = ck_ix_at(node->index[i]), y = ck_ix_at(node->index[j]);
                if (x == y) sign = 0;
                if (x > y) sign = -sign;
            }
        return ck_ix_plain(ck_ix_poly_number(ck_num_int(sign)));
    }

    /* Una componente: il suo posto tra quelle del tensore, scrivendo gli
     * indici meno uno come cifre in base d; e il numero che la indica nei
     * polinomi, il posto per 52 più il posto della lettera del tensore.
     * Componenti diverse hanno numeri diversi: lettere diverse danno resti
     * diversi, posti diversi quozienti diversi, e un tensore ha sempre lo
     * stesso numero di indici (ck_ix_scan()), quindi indici diversi danno
     * posti diversi. */
    long long place = 0;
    for (int i = 0; i < node->rank; i++) {
        long long digit = ck_ix_at(node->index[i]) - 1;
        if (place > (LLONG_MAX / CK_IX_LETTERS - 1 - digit) / ck_ix_dimension) { ck_unsupported("un tensore ha troppe componenti per il verificatore"); return ck_ix_plain(ck_ix_poly_number(ck_num_int(0))); }
        place = place * ck_ix_dimension + digit;
    }

    /* Un tensore dato: il suo elemento di quel posto. Il posto c'è: gli
     * indici sono r, quanti dice la voce given (ck_ix_scan()), ognuno tra 1
     * e d, e gli elementi sono d^r. L'elemento non ha lettere tra gli
     * indici, quindi il suo valore non dipende dal punto e calcolarlo non
     * tocca i valori delle lettere; non nomina tensori dati, quindi il conto
     * non torna qui. */
    CkIx **given = ck_ix_given[ck_ix_slot(node->name)];
    if (given) return ck_ix_eval(given[place]);
    CkIxPoly component = ck_ix_poly_number(ck_num_int(1));
    component.term[0].degree = 1;
    component.term[0].factor[0] = place * CK_IX_LETTERS + ck_ix_slot(node->name);
    return ck_ix_plain(component);
}

/* Riporta l'arena a base e vi lascia il solo numeratore del valore v, i cui
 * termini stanno più in alto; ritorna v con il numeratore nella sua nuova
 * posizione.
 *
 * Perché serve. Una somma su tre indici in dimensione 6 ha 216 addendi, e
 * ognuno lascia nell'arena i suoi polinomi intermedi: senza restituirli, un
 * conto che il budget di lavoro permette finirebbe la memoria. Di tutto ciò
 * che una somma ha calcolato serve solo il totale. */
static CkIxValue ck_ix_keep(CkIxValue v, size_t base) {
    if (ck_status != CK_ACCEPTED) return v;
    CkIxTerm *home = (CkIxTerm *)(void *)(ck_arena + base);
    size_t bytes = sizeof *home * (size_t)(v.num.count ? v.num.count : 1);
    memmove(home, v.num.term, sizeof *home * (size_t)v.num.count);
    ck_used = base + ((bytes + 15) & ~(size_t)15);
    v.num.term = home;
    return v;
}

/* Ritorna la somma, su tutti i valori da 1 a d delle lettere di open, del
 * prodotto o del simbolo node: sono le lettere che la convenzione somma in
 * quel nodo. Ogni addendo conta nel lavoro. */
static CkIxValue ck_ix_sum(const CkIx *node, CkIxSet open) {
    if (ck_status != CK_ACCEPTED) return ck_ix_plain(ck_ix_poly_number(ck_num_int(0)));
    if (!open) {
        if (++ck_ix_steps > ck_eval_limit) { ck_unsupported("lavoro di verifica sugli indici esaurito"); return ck_ix_plain(ck_ix_poly_number(ck_num_int(0))); }
        if (node->kind != CK_IX_MUL) return ck_ix_symbol(node);
        CkIxValue left = ck_ix_eval(node->a);
        return ck_ix_value_mul(left, ck_ix_eval(node->b));
    }

    /* La prima lettera: tutti i suoi valori, e per ognuno le altre. */
    int slot = 0;
    while (!(open >> slot & 1)) slot++;
    size_t base = ck_used;
    CkIxValue total = ck_ix_plain(ck_ix_poly_number(ck_num_int(0)));
    for (long long v = 1; v <= ck_ix_dimension && ck_status == CK_ACCEPTED; v++) {
        ck_ix_value[slot] = v;
        CkIxValue addend = ck_ix_sum(node, open & ~(1ULL << slot));
        total = ck_ix_keep(ck_ix_value_add(total, addend, 0), base);
    }
    return total;
}

/* Ritorna il valore di node nel punto in corso: un polinomio nelle
 * componenti dei tensori, diviso per un prodotto di fattori della metrica
 * se la metrica è di funzioni. Le lettere libere di node hanno già un
 * valore; quelle sommate lo ricevono qui, nel nodo che le somma. */
static CkIxValue ck_ix_eval(const CkIx *node) {
    if (node->kind == CK_IX_NUMBER) return ck_ix_plain(ck_ix_poly_number(node->number));
    if (ck_ix_is_symbol(node) || node->kind == CK_IX_MUL) return ck_ix_sum(node, node->here);
    CkIxValue left = node->kind == CK_IX_NEG ? ck_ix_plain(ck_ix_poly_number(ck_num_int(0))) : ck_ix_eval(node->a);
    return ck_ix_value_add(left, ck_ix_eval(node->kind == CK_IX_NEG ? node->a : node->b), node->kind != CK_IX_ADD);
}

/* Controlla il certificato di un'identità con gli indici che comincia dopo
 * "certificate indices": legge le voci fino a "end", poi rifà il conto (vedi
 * la testa del capitolo). */
static void ck_check_indices(void) {
    static const char *const twice = "certificato scritto male: una voce compare due volte";
    long long dimension = 0, value, diagonal = 0;
    CkIx *side[2] = {NULL, NULL}, *written[2] = {NULL, NULL}, **metric_top = NULL, **metric_bottom = NULL;
    CkIxSet fixed = 0;
    int claim = -1, ended = 0, which, functions = 0;

    ck_ix_steps = 0;
    ck_ix_metric = NULL;
    ck_ix_in_given = ck_ix_factors = ck_ix_has_metric = 0;
    for (int i = 0; i < CK_IX_LETTERS; i++) {
        ck_ix_rank[i] = -1;
        ck_ix_given[i] = NULL;
    }

    /* Le voci. */
    while (ck_status == CK_ACCEPTED && !ended) {
        while (isspace((unsigned char)*ck_cursor)) ck_cursor++;
        if (ck_word("end")) {
            ended = 1;
        } else if (ck_word("dimension")) {
            if (dimension) ck_reject(twice);
            if (!ck_read_integer(&dimension) || dimension < 1) ck_reject("certificato scritto male: la dimensione è un intero positivo");
        } else if (ck_word("metric")) {
            /* I numeri della diagonale, fino alla fine della riga: tutti
             * diversi da zero, perché la metrica abbia un'inversa. Ogni
             * numero occupa almeno due caratteri della riga, con lo spazio
             * che lo precede. */
            if (ck_ix_metric) ck_reject(twice);
            size_t room = strcspn(ck_cursor, "\n") / 2 + 2;
            CkNum *entry = ck_alloc(sizeof *entry * room);
            metric_top = ck_alloc(sizeof *metric_top * room);
            metric_bottom = ck_alloc(sizeof *metric_bottom * room);
            if (ck_status != CK_ACCEPTED) return;
            ck_ix_metric = entry;
            for (ck_skip(); *ck_cursor && *ck_cursor != '\n' && ck_status == CK_ACCEPTED; ck_skip()) {
                if (strncmp(ck_cursor, "(/", 2) == 0 && isspace((unsigned char)ck_cursor[2])) {
                    /* Una funzione: (/ N D), il numeratore e il denominatore. */
                    ck_cursor += 2;
                    metric_top[diagonal] = ck_ix_read();
                    metric_bottom[diagonal] = ck_ix_read();
                    ck_skip();
                    if (ck_status == CK_ACCEPTED && *ck_cursor != ')') ck_reject("certificato scritto male: parentesi chiusa attesa");
                    else if (ck_status == CK_ACCEPTED) ck_cursor++;
                    entry[diagonal++] = ck_num_int(1);
                    functions = 1;
                    continue;
                }
                CkIx *number = ck_ix_read();
                if (ck_status == CK_ACCEPTED && (number->kind != CK_IX_NUMBER || number->number.num == 0)) ck_reject("certificato scritto male: la voce metric ha numeri diversi da zero");
                metric_top[diagonal] = number;
                metric_bottom[diagonal] = NULL;
                entry[diagonal++] = number->number;
            }
        } else if (ck_word("given")) {
            /* Il nome del tensore, quanti indici ha, e gli elementi fino
             * alla fine della riga. Ogni elemento occupa almeno due
             * caratteri della riga, con lo spazio che lo precede. */
            ck_skip();
            if (!ck_ix_is_letter(*ck_cursor) || !isspace((unsigned char)ck_cursor[1])) { ck_reject("certificato scritto male: la voce given comincia con il nome di un tensore, una lettera"); return; }
            int slot = ck_ix_slot(*ck_cursor++);
            if (ck_ix_given[slot]) ck_reject(twice);
            if (!ck_read_integer(&value) || value < 0) { ck_reject("certificato scritto male: dopo il nome, la voce given dice quanti indici ha il tensore"); return; }
            if (value > CK_IX_MAX_GIVEN_RANK) { ck_unsupported("un tensore dato ha troppi indici per il verificatore"); return; }
            CkIx **entry = ck_alloc(sizeof *entry * (strcspn(ck_cursor, "\n") / 2 + 2));
            if (ck_status != CK_ACCEPTED) return;
            ck_ix_given[slot] = entry;
            ck_ix_given_count[slot] = 0;
            ck_ix_rank[slot] = (int)value;
            for (ck_skip(); *ck_cursor && *ck_cursor != '\n' && ck_status == CK_ACCEPTED; ck_skip()) entry[ck_ix_given_count[slot]++] = ck_ix_read();
        } else if (ck_word("statement")) {
            /* (= L R): l'unica relazione ammessa. */
            if (side[0]) ck_reject(twice);
            ck_skip();
            if (strncmp(ck_cursor, "(=", 2) != 0) { ck_unsupported("enunciato che non è un'uguaglianza"); return; }
            ck_cursor += 2;
            side[0] = ck_ix_read();
            side[1] = ck_ix_read();
            ck_skip();
            if (ck_status == CK_ACCEPTED && *ck_cursor != ')') ck_reject("certificato scritto male: parentesi chiusa attesa");
            else if (ck_status == CK_ACCEPTED) ck_cursor++;
        } else if (ck_word("holds")) {
            if (claim >= 0) ck_reject(twice);
            claim = 1;
        } else if (ck_word("fails")) {
            /* Coppie "lettera valore", fino alla fine della riga. */
            if (claim >= 0) ck_reject(twice);
            claim = 0;
            for (ck_skip(); ck_ix_is_letter(*ck_cursor) && ck_status == CK_ACCEPTED; ck_skip()) {
                int slot = ck_ix_slot(*ck_cursor++);
                if (fixed >> slot & 1) ck_reject(twice);
                if (!ck_read_integer(&value) || value < 1) { ck_reject("certificato scritto male: a un indice libero si dà un intero positivo"); break; }
                fixed |= 1ULL << slot;
                ck_ix_value[slot] = value;
            }
        } else if ((which = ck_word("left") ? 0 : ck_word("right") ? 1 : -1) >= 0) {
            if (written[which]) ck_reject(twice);
            written[which] = ck_ix_read();
        } else {
            ck_reject("certificato scritto male: voce sconosciuta o \"end\" mancante");
        }
    }
    if (ck_status != CK_ACCEPTED) return;
    if (!dimension || !side[0] || claim < 0) { ck_reject("certificato incompleto: servono dimension, statement e holds o fails"); return; }
    if (claim && (written[0] || written[1])) { ck_reject("certificato scritto male: le voci left e right accompagnano fails"); return; }
    if (ck_ix_metric && diagonal != dimension) { ck_reject("certificato scritto male: la voce metric ha tanti numeri quante sono le dimensioni"); return; }

    /* Le voci given: d^r elementi per un tensore con r indici, ognuno senza
     * lettere tra gli indici e senza tensori dati (vedi la testa del
     * capitolo). */
    ck_ix_dimension = dimension;
    ck_ix_in_given = 1;

    /* La metrica con funzioni: i fattori, cioè i polinomi dei numeratori e
     * dei denominatori, nessuno il polinomio nullo (vedi la testa del
     * capitolo). Un elemento non ha lettere tra gli indici, non nomina
     * tensori dati e non usa la metrica, che qui non c'è ancora. */
    if (functions && dimension > CK_IX_MAX_FACTORS / 2) { ck_unsupported("metrica con funzioni in troppe dimensioni per il verificatore"); return; }
    for (int i = 0; functions && i < dimension && ck_status == CK_ACCEPTED; i++)
        for (int part = 0; part < 2 && ck_status == CK_ACCEPTED; part++) {
            CkIx *tree = part ? metric_bottom[i] : metric_top[i];
            CkIxPoly factor = ck_ix_poly_number(ck_num_int(1));
            if (tree) {
                ck_ix_scan(tree);
                if (ck_status == CK_ACCEPTED && (tree->free | tree->bound)) ck_reject("un elemento della voce metric ha delle lettere tra gli indici");
                if (ck_status == CK_ACCEPTED) factor = ck_ix_eval(tree).num;
            }
            if (ck_status == CK_ACCEPTED && factor.count == 0) ck_reject("un elemento della voce metric, o il suo denominatore, è il polinomio nullo");
            ck_ix_factor[2 * i + part] = factor;
        }
    if (ck_status != CK_ACCEPTED) return;
    if (functions) ck_ix_factors = (int)(2 * dimension);
    ck_ix_has_metric = ck_ix_metric != NULL;
    for (int slot = 0; slot < CK_IX_LETTERS && ck_status == CK_ACCEPTED; slot++) {
        if (!ck_ix_given[slot]) continue;
        /* d^r, fermandosi appena supera il numero degli elementi: così il
         * prodotto non esce mai dagli interi. */
        long long count = ck_ix_given_count[slot], places = 1;
        for (int r = 0; r < ck_ix_rank[slot] && places <= count; r++) places = places > count / dimension ? count + 1 : places * dimension;
        if (places != count) { ck_reject("una voce given ha tanti elementi quanti sono i posti del tensore: la dimensione elevata al numero degli indici"); break; }
        for (long long k = 0; k < places && ck_status == CK_ACCEPTED; k++) {
            ck_ix_scan(ck_ix_given[slot][k]);
            if (ck_status == CK_ACCEPTED && (ck_ix_given[slot][k]->free | ck_ix_given[slot][k]->bound)) ck_reject("un elemento di una voce given ha delle lettere tra gli indici");
        }
    }
    ck_ix_in_given = 0;
    if (ck_status != CK_ACCEPTED) return;

    /* La convenzione degli indici, nei due membri e nei valori scritti: gli
     * stessi indici liberi nei due membri, nessuno nei valori. */
    ck_ix_scan(side[0]);
    ck_ix_scan(side[1]);
    for (int k = 0; k < 2; k++)
        if (written[k]) ck_ix_scan(written[k]);
    if (ck_status != CK_ACCEPTED) return;
    CkIxSet free = ck_ix_is_zero(side[0]) ? side[1]->free : side[0]->free;
    if (!ck_ix_is_zero(side[0]) && !ck_ix_is_zero(side[1]) && side[0]->free != side[1]->free) { ck_reject("i due membri hanno indici liberi diversi"); return; }
    if ((written[0] && written[0]->free) || (written[1] && written[1]->free)) { ck_reject("i valori scritti dei due membri non possono avere indici liberi"); return; }

    /* "fails": il punto dà un valore a ogni indice libero e solo a quelli;
     * lì i due membri sono diversi, e sono quelli scritti. I valori scritti
     * si calcolano per ultimi: le loro somme possono riusare le lettere
     * degli indici liberi, che fino a quel momento devono restare ferme. */
    if (!claim) {
        if (fixed != free) { ck_reject("la voce fails dà un valore a ogni indice libero, e solo a quelli"); return; }
        for (int slot = 0; slot < CK_IX_LETTERS; slot++)
            if ((free >> slot & 1) && ck_ix_value[slot] > dimension) { ck_reject("la voce fails dà a un indice un valore fuori da 1 alla dimensione"); return; }
        CkIxValue value_of[2];
        value_of[0] = ck_ix_eval(side[0]);
        value_of[1] = ck_ix_eval(side[1]);
        if (ck_status == CK_ACCEPTED && ck_ix_value_equal(value_of[0], value_of[1])) { ck_reject("nel punto indicato i due membri sono uguali"); return; }
        for (int k = 0; k < 2 && ck_status == CK_ACCEPTED; k++) {
            if (!written[k]) continue;
            CkIxValue claimed = ck_ix_eval(written[k]);
            if (ck_status == CK_ACCEPTED && !ck_ix_value_equal(claimed, value_of[k])) ck_reject("il valore scritto di un membro non è quello che ha nel punto indicato");
        }
        return;
    }

    /* "holds": tutti i punti, contando come un contachilometri sulle lettere
     * libere. Ogni punto è un conto a sé: restituisce la memoria che ha
     * usato. */
    for (int slot = 0; slot < CK_IX_LETTERS; slot++) ck_ix_value[slot] = 1;
    for (;;) {
        size_t mark = ck_used;
        CkIxValue left = ck_ix_eval(side[0]);
        CkIxValue right = ck_ix_eval(side[1]);
        if (ck_status != CK_ACCEPTED) return;
        if (!ck_ix_value_equal(left, right)) { ck_reject("i due membri sono diversi per qualche valore degli indici liberi"); return; }
        ck_used = mark;

        /* Il punto successivo: la prima lettera libera che non è a d sale
         * di uno, quelle prima tornano a 1. */
        int slot = 0;
        for (; slot < CK_IX_LETTERS; slot++) {
            if (!(free >> slot & 1)) continue;
            if (ck_ix_value[slot] < dimension) { ck_ix_value[slot]++; break; }
            ck_ix_value[slot] = 1;
        }
        if (slot == CK_IX_LETTERS) return;
    }
}

/* =============================================================================
 * 20. ENUNCIATI SUI NUMERI: TESTIMONI, E IL CONTO COMPLETO SU UN INTERO
 * ============================================================================
 *
 * A che cosa serve. "Per ogni x, y interi: se x = k^2 + 7 per qualche k e
 * y = j^2 + 7 per qualche j, allora x = y." È falso, e per vederlo bastano
 * quattro numeri: x = 7, y = 8, k = 0, j = 1. Chi li ha trovati può aver
 * fatto qualsiasi ricerca; controllare che smentiscano l'enunciato è un
 * conto. Questo capitolo fa quel conto.
 *
 * Il certificato.
 *
 *     certificate numbers
 *     kind int                  int, rat o real: di che numeri si parla
 *     statement (forall (var 120) (set) (forall (var 121) (set) ...))
 *     fails                     oppure holds: che cosa si afferma
 *     witness 0 7               il valore per il quantificatore numero 0
 *     witness 1 8               (contati da 0 nell'ordine in cui sono scritti)
 *     witness 2 0
 *     witness 3 1
 *     end
 *
 * L'enunciato è nella notazione a parentesi:
 *
 *     (forall (var N) SET C)  (exists (var N) SET C)
 *     SET = (set [ge L | gt L] [except P/Q]...)   un estremo, dei punti tolti
 *     (and C C) (or C C) (implies C C) (iff C C) (not C)
 *     (= E E) (neq E E) (less E E) (lesseq E E)
 *     (in E SET)        E sta nell'insieme: l'estremo e i punti tolti
 *     (divides E E)     il secondo è il primo per un intero (solo con int)
 *     E = N | (var N) | (add E E) | (sub E E) | (neg E) | (mul E E)
 *       | (pow E K) | (div E N)
 *
 * con N intero non negativo, K da 1 a 16, (div E N) solo con rat e real e N
 * positivo. Con int ogni variabile è un intero; con rat un razionale; con
 * real un numero reale.
 *
 * TEOREMA. Se il certificato è accettato con "holds", l'enunciato è vero
 * tra i numeri del suo genere; con "fails", è falso.
 *
 * Perché. Il conto dà a ogni condizione uno di tre esiti: vera, falsa,
 * non stabilita. È la logica a tre valori di Kleene, e ha questa proprietà:
 * se l'esito è "vera" o "falsa", la condizione lo è davvero, qualunque cosa
 * valgano le parti non stabilite. Per induzione sulla condizione:
 *
 *   20a. Un confronto, un'appartenenza, una divisibilità tra espressioni
 *        chiuse (ogni variabile ha il valore del testimone del suo
 *        quantificatore): si calcolano i due membri, numeri razionali
 *        esatti, e si confronta. u divide v vuol dire che v è u per un
 *        intero: zero divide solo zero, e altrimenti il quoziente deve
 *        essere intero. I numeri razionali sono anche numeri reali, e le
 *        espressioni sono polinomi: il valore calcolato è quello vero anche
 *        con real.
 *   20b. I connettivi: "e" è falsa se una parte è falsa, vera se lo sono
 *        tutte e due; "o" al contrario; "non" scambia; "implica" è "non A,
 *        oppure B"; "se e solo se" si stabilisce solo con tutte e due le
 *        parti stabilite. Negli altri casi: non stabilita.
 *   20c. "Per ogni x in A, C" con un testimone w: se w è in A e C con x = w
 *        è falsa, allora "per ogni" è falso, perché w è uno degli x. Mai
 *        vero: un valore solo non dice nulla degli altri. Senza testimone:
 *        non stabilita.
 *   20d. "Esiste x in A, C" con un testimone w: se w è in A e C con x = w è
 *        vera, allora "esiste" è vero. Mai falso. Senza testimone: non
 *        stabilita.
 *   20e. Un quantificatore senza testimone, con int, quando C non ha altri
 *        quantificatori e ogni altra variabile ha già un valore: si
 *        stabilisce con un conto finito e completo (sotto, in testa a
 *        ck_n_counted()). È il solo modo in cui un "per ogni" risulta vero
 *        e un "esiste" falso. Serve a chi smentisce "per ogni x esiste m
 *        tale che x = m + 101" con x = 101: che nessun m positivo vada
 *        bene non lo mostra un numero, lo mostra il conto.
 *
 * Un testimone deve stare nell'insieme del suo quantificatore: con int deve
 * essere intero, e deve rispettare l'estremo e i punti tolti. Se non ci sta
 * il certificato è respinto, non ignorato: chi lo ha scritto si è sbagliato.
 *
 * Il certificato è accettato se l'esito dell'enunciato è quello affermato.
 * Se è l'opposto, o non è stabilito, è respinto. Fuori da 20e un "per ogni"
 * vero e un "esiste" falso non si stabiliscono: per quelli servirebbe una
 * dimostrazione, e questo capitolo non ne legge.
 *
 * Qui non si cerca nulla. I soli valori provati oltre a quelli scritti sono
 * quelli del conto di 20e, che li prova tutti.
 */

/* I generi di numeri di un enunciato (voce kind). */
enum { CK_N_INT, CK_N_RAT, CK_N_REAL };

/* I nodi dell'albero di un enunciato sui numeri: condizioni ed espressioni. */
typedef enum {
    CK_N_FORALL, CK_N_EXISTS, CK_N_AND, CK_N_OR, CK_N_IMPLIES, CK_N_IFF, CK_N_NOT,
    CK_N_EQ, CK_N_NEQ, CK_N_LESS, CK_N_LESSEQ, CK_N_IN, CK_N_DIVIDES,
    CK_N_NUMBER, CK_N_VAR, CK_N_ADD, CK_N_SUB, CK_N_NEG, CK_N_MUL, CK_N_POW, CK_N_DIV,
    CK_N_CASES   /* 20g, nelle sole voci define: (cases C E F), E dove vale C, F altrove */
} CkNKind;

/* Un insieme di numeri: tutti quelli del genere dell'enunciato, da un
 * estremo in su se bounded (escluso se strict), meno i punti di hole[]. */
#define CK_N_HOLES 8
typedef struct {
    int bounded, strict;
    long long low;
    int holes;
    CkNum hole[CK_N_HOLES];
} CkNSet;

/* Un nodo: una condizione o un'espressione dell'enunciato. a e b sono le
 * parti; value è il numero scritto (CK_N_NUMBER), la lettera (CK_N_VAR, e
 * la variabile legata di un quantificatore), l'esponente (CK_N_POW) o il
 * divisore (CK_N_DIV); set è l'insieme di un quantificatore o di
 * un'appartenenza; quantifier è il numero d'ordine di un quantificatore,
 * contato da 0 come sono scritti. I nodi vivono nell'arena. */
typedef struct CkNNode {
    CkNKind kind;
    const struct CkNNode *a, *b;
    const struct CkNNode *c;     /* 20g: la condizione di (cases C E F); a e b sono E e F */
    long long value;
    CkNSet set;
    int quantifier;
} CkNNode;

/* Lo stato del controllo: il genere, quanti quantificatori ha l'enunciato,
 * il testimone di ognuno (given dice se c'è), e le variabili che hanno un
 * valore nel punto dell'enunciato che si sta calcolando. */
#define CK_N_QUANTIFIERS 64
#define CK_N_DEPTH 200
static _Thread_local int ck_n_kind, ck_n_quantifiers, ck_n_bound;
static _Thread_local int ck_n_given[CK_N_QUANTIFIERS];
static _Thread_local CkNum ck_n_witness[CK_N_QUANTIFIERS];
static _Thread_local long long ck_n_letter[CK_N_QUANTIFIERS];
static _Thread_local CkNum ck_n_value[CK_N_QUANTIFIERS];

/* Supera il carattere c, dopo gli spazi; altrimenti respinge. */
static void ck_n_expect(char c) {
    ck_skip();
    if (*ck_cursor == c) ck_cursor++;
    else ck_reject("certificato scritto male: parentesi attesa in un enunciato sui numeri");
}

/* Legge una parola fatta di lettere, o il segno =, e la mette in word. */
static void ck_n_word(char *word, size_t size) {
    size_t length = 0;
    ck_skip();
    while ((isalpha((unsigned char)*ck_cursor) || *ck_cursor == '=') && length + 1 < size) word[length++] = *ck_cursor++;
    word[length] = 0;
}

/* Legge P/Q, con Q positivo, e ne ritorna il valore. */
static CkNum ck_n_fraction(void) {
    long long num = 0, den = 1;
    if (!ck_read_integer(&num)) { ck_reject("certificato scritto male: numero atteso"); return ck_num_int(0); }
    if (*ck_cursor == '/') {
        ck_cursor++;
        if (!ck_read_integer(&den) || den <= 0) { ck_reject("certificato scritto male: denominatore atteso"); return ck_num_int(0); }
    }
    return ck_num_make(num, den);
}

/* Legge (set [ge L | gt L] [except P/Q]...). */
static CkNSet ck_n_set(void) {
    CkNSet set = {0};
    char word[16];
    ck_n_expect('(');
    ck_n_word(word, sizeof word);
    if (strcmp(word, "set") != 0) ck_reject("certificato scritto male: insieme di numeri atteso");
    for (ck_skip(); *ck_cursor != ')' && ck_status == CK_ACCEPTED; ck_skip()) {
        ck_n_word(word, sizeof word);
        if ((strcmp(word, "ge") == 0 || strcmp(word, "gt") == 0) && !set.bounded) {
            set.bounded = 1;
            set.strict = word[1] == 't';
            if (!ck_read_integer(&set.low)) ck_reject("certificato scritto male: estremo di un insieme atteso");
        } else if (strcmp(word, "except") == 0 && set.holes < CK_N_HOLES) {
            set.hole[set.holes++] = ck_n_fraction();
        } else {
            ck_reject("certificato scritto male: insieme di numeri non riconosciuto");
        }
    }
    ck_n_expect(')');
    return set;
}

/* Legge (var N) e ritorna la lettera N. */
static long long ck_n_variable(void) {
    char word[16];
    long long letter = 0;
    ck_n_expect('(');
    ck_n_word(word, sizeof word);
    if (strcmp(word, "var") != 0 || !ck_read_integer(&letter) || letter < 0) ck_reject("certificato scritto male: variabile attesa");
    ck_n_expect(')');
    return letter;
}

/* Alloca un nodo dell'albero. Ritorna un nodo vuoto, mai NULL: se la
 * memoria è finita lo stato non è più CK_ACCEPTED e chi chiama si ferma. */
static CkNNode *ck_n_node(CkNKind kind) {
    static _Thread_local CkNNode none;
    CkNNode *node = ck_alloc(sizeof *node);
    if (!node) { none = (CkNNode){0}; return &none; }
    *node = (CkNNode){0};
    node->kind = kind;
    return node;
}

/* 20g: le voci define di un certificato infinite possono scrivere
 * (cases C E F); altrove no. Una condizione sta dentro un'espressione solo
 * lì. */
static _Thread_local int ck_g_cases;
static const CkNNode *ck_n_condition(int depth);

/* Legge un'espressione. */
static const CkNNode *ck_n_term(int depth) {
    static const struct { const char *word; CkNKind kind; } binary[] = {{"add", CK_N_ADD}, {"sub", CK_N_SUB}, {"mul", CK_N_MUL}};
    char word[16];
    CkNNode *node = ck_n_node(CK_N_NUMBER);
    if (depth > CK_N_DEPTH) { ck_unsupported("enunciato sui numeri con troppe parentesi una dentro l'altra"); return node; }
    ck_skip();
    if (*ck_cursor != '(') {
        if (!ck_read_integer(&node->value) || node->value < 0) ck_reject("certificato scritto male: numero atteso in un'espressione");
        return node;
    }
    const char *start = ck_cursor;
    ck_cursor++;
    ck_n_word(word, sizeof word);
    if (strcmp(word, "var") == 0) {
        ck_cursor = start;
        node->kind = CK_N_VAR;
        node->value = ck_n_variable();
        return node;
    }
    for (size_t i = 0; i < sizeof binary / sizeof *binary; i++)
        if (strcmp(word, binary[i].word) == 0) {
            node->kind = binary[i].kind;
            node->a = ck_n_term(depth + 1);
            node->b = ck_n_term(depth + 1);
            ck_n_expect(')');
            return node;
        }
    if (strcmp(word, "neg") == 0) {
        node->kind = CK_N_NEG;
        node->a = ck_n_term(depth + 1);
    } else if (strcmp(word, "pow") == 0) {
        node->kind = CK_N_POW;
        node->a = ck_n_term(depth + 1);
        if (!ck_read_integer(&node->value) || node->value < 1 || node->value > 16) ck_reject("un esponente va da 1 a 16");
    } else if (strcmp(word, "div") == 0) {
        node->kind = CK_N_DIV;
        node->a = ck_n_term(depth + 1);
        if (ck_n_kind == CK_N_INT || !ck_read_integer(&node->value) || node->value < 1)
            ck_reject("una divisione è per un intero positivo scritto, e non tra interi");
    } else if (ck_g_cases && strcmp(word, "cases") == 0) {
        node->kind = CK_N_CASES;
        node->c = ck_n_condition(depth + 1);
        node->a = ck_n_term(depth + 1);
        node->b = ck_n_term(depth + 1);
    } else {
        ck_reject("certificato scritto male: espressione non riconosciuta");
    }
    ck_n_expect(')');
    return node;
}

/* Legge una condizione. I quantificatori ricevono il loro numero d'ordine. */
static const CkNNode *ck_n_condition(int depth) {
    static const struct { const char *word; CkNKind kind; int terms; } form[] = {
        {"and", CK_N_AND, 0}, {"or", CK_N_OR, 0}, {"implies", CK_N_IMPLIES, 0}, {"iff", CK_N_IFF, 0},
        {"=", CK_N_EQ, 1}, {"neq", CK_N_NEQ, 1}, {"less", CK_N_LESS, 1}, {"lesseq", CK_N_LESSEQ, 1}, {"divides", CK_N_DIVIDES, 1}};
    char word[16];
    CkNNode *node = ck_n_node(CK_N_NOT);
    if (depth > CK_N_DEPTH) { ck_unsupported("enunciato sui numeri con troppe parentesi una dentro l'altra"); return node; }
    ck_n_expect('(');
    ck_n_word(word, sizeof word);
    if (ck_status != CK_ACCEPTED) return node;
    for (size_t i = 0; i < sizeof form / sizeof *form; i++)
        if (strcmp(word, form[i].word) == 0) {
            node->kind = form[i].kind;
            if (node->kind == CK_N_DIVIDES && ck_n_kind != CK_N_INT) ck_reject("la divisibilità è tra interi");
            node->a = form[i].terms ? ck_n_term(depth + 1) : ck_n_condition(depth + 1);
            node->b = form[i].terms ? ck_n_term(depth + 1) : ck_n_condition(depth + 1);
            ck_n_expect(')');
            return node;
        }
    if (strcmp(word, "forall") == 0 || strcmp(word, "exists") == 0) {
        node->kind = word[0] == 'f' ? CK_N_FORALL : CK_N_EXISTS;
        if (ck_n_quantifiers == CK_N_QUANTIFIERS) { ck_unsupported("troppi quantificatori in un enunciato sui numeri"); return node; }
        node->quantifier = ck_n_quantifiers++;
        node->value = ck_n_variable();
        node->set = ck_n_set();
        node->a = ck_n_condition(depth + 1);
    } else if (strcmp(word, "not") == 0) {
        node->a = ck_n_condition(depth + 1);
    } else if (strcmp(word, "in") == 0) {
        node->kind = CK_N_IN;
        node->a = ck_n_term(depth + 1);
        node->set = ck_n_set();
    } else {
        ck_reject("certificato scritto male: condizione sui numeri non riconosciuta");
    }
    ck_n_expect(')');
    return node;
}

/* Ritorna a - b come segno: -1, 0, 1. */
static int ck_n_compare(CkNum a, CkNum b) { return ck_num_sign(ck_num_add(a, ck_num_neg(b))); }

/* Ritorna 1 se il numero x sta nell'insieme set (20a): del genere
 * dell'enunciato, sopra l'estremo, e diverso dai punti tolti. */
static int ck_n_member(CkNum x, const CkNSet *set) {
    if (ck_n_kind == CK_N_INT && x.den != 1) return 0;
    if (set->bounded) {
        int side = ck_n_compare(x, ck_num_int(set->low));
        if (side < 0 || (side == 0 && set->strict)) return 0;
    }
    for (int i = 0; i < set->holes; i++) if (ck_n_compare(x, set->hole[i]) == 0) return 0;
    return 1;
}

/* Calcola l'espressione n, le cui variabili hanno tutte un valore. Una
 * variabile senza valore non è di un quantificatore con il suo testimone:
 * il certificato è respinto. */
static CkNum ck_n_number(const CkNNode *n) {
    CkNum zero = ck_num_int(0), a, b;
    if (ck_status != CK_ACCEPTED) return zero;
    switch (n->kind) {
    case CK_N_NUMBER: return ck_num_int(n->value);
    case CK_N_VAR:
        /* La più interna con quella lettera. */
        for (int i = ck_n_bound - 1; i >= 0; i--) if (ck_n_letter[i] == n->value) return ck_n_value[i];
        ck_reject("una variabile di un enunciato sui numeri non ha un valore");
        return zero;
    case CK_N_NEG: return ck_num_neg(ck_n_number(n->a));
    case CK_N_ADD: case CK_N_SUB: case CK_N_MUL:
        a = ck_n_number(n->a); b = ck_n_number(n->b);
        if (ck_status != CK_ACCEPTED) return zero;
        return n->kind == CK_N_MUL ? ck_num_mul(a, b) : ck_num_add(a, n->kind == CK_N_SUB ? ck_num_neg(b) : b);
    case CK_N_POW:
        a = b = ck_n_number(n->a);
        for (long long i = 1; i < n->value && ck_status == CK_ACCEPTED; i++) a = ck_num_mul(a, b);
        return a;
    case CK_N_DIV: return ck_num_mul(ck_n_number(n->a), ck_num_make(1, n->value));
    default:
        ck_reject("certificato scritto male: espressione attesa");
        return zero;
    }
}

/* 20e. UN QUANTIFICATORE SU UN INTERO, STABILITO CON UN CONTO COMPLETO
 *
 * "Per ogni x in A, C(x)" o "esiste x in A, C(x)", con A un insieme di
 * interi, senza testimone, C senza quantificatori, e ogni altra variabile
 * di C con un valore. Allora ogni espressione di C è un polinomio in x a
 * coefficienti interi (numeri scritti, valori interi, somme, prodotti,
 * potenze), e C è fatta di:
 *
 *   - confronti p(x) = 0, p(x) != 0, p(x) < 0, p(x) <= 0, con p la
 *     differenza dei due membri; e così le appartenenze (in E A'), che
 *     dicono E(x) >= l e E(x) != h per l'estremo e i punti tolti di A';
 *   - divisibilità (divides d E) con d un numero, cioè senza x.
 *
 * Due fatti.
 *
 * (1) Limite delle radici (Cauchy). Se p(x) = a_n x^n + ... + a_0 ha
 *     grado n >= 1 e p(r) = 0, allora |r| <= 1 + max |a_i| / |a_n| sugli i
 *     minori di n. (Se |r| <= 1 non c'è nulla da mostrare. Se |r| > 1, da
 *     a_n r^n = -(a_{n-1} r^{n-1} + ... + a_0) viene
 *     |a_n| |r|^n <= M (|r|^n - 1) / (|r| - 1) < M |r|^n / (|r| - 1),
 *     con M quel massimo: quindi |r| - 1 < M / |a_n|.) Qui i coefficienti
 *     sono interi, |a_n| >= 1, e basta R = 1 + M. Oltre R, da una parte e
 *     dall'altra, p non si annulla, quindi non cambia segno: ogni confronto
 *     ha lo stesso valore per tutti gli x > R, e lo stesso per tutti gli
 *     x < -R. Un polinomio costante non dipende da x.
 * (2) Periodo. Se d != 0 e p ha coefficienti interi, p(x + d) - p(x) è un
 *     multiplo di d (ogni (x + d)^k - x^k lo è): "d divide p(x)" ha lo
 *     stesso valore in x e in x + d. Se d = 0, "0 divide p(x)" vuol dire
 *     p(x) = 0: un confronto.
 *
 * Sia R il più grande dei limiti dei confronti (compresi x >= l e x != h
 * dell'insieme A) e L il minimo comune multiplo dei |d|. Per (1) e (2),
 * per x > R il valore di C(x) dipende solo dal resto di x diviso L, e così
 * per x < -R. Gli interi da -(R + L) a R + L contengono tutti quelli tra
 * -R e R e, da ciascuna parte, L interi consecutivi oltre R, cioè un
 * rappresentante di ogni resto: ogni altro intero ha lo stesso valore di
 * uno di loro, e sta in A quando ci sta quello (per x > R ogni x sta in A o
 * nessuno, e così per x < -R). Quindi "per ogni x in A" è vero se e solo se
 * C vale in tutti gli x di A tra -(R + L) e R + L, ed "esiste" è vero se e
 * solo se vale in uno di loro. Il conto li prova tutti.
 *
 * Non si tratta: un genere diverso da int (lì le radici non sono interi da
 * elencare), un divisore che dipende da x, un grado sopra CK_N_DEGREE, una
 * finestra di più di CK_N_WINDOW interi da una parte. In quei casi l'esito
 * resta "non stabilito". */
#define CK_N_DEGREE 32
#define CK_N_WINDOW 100000

/* Un polinomio nella variabile del quantificatore che si sta contando:
 * coef[i] è il coefficiente di x^i, per i da 0 a degree. Invariante:
 * degree è 0 oppure coef[degree] non è zero. */
typedef struct {
    int degree;
    CkNum coef[CK_N_DEGREE + 1];
} CkNPoly;

/* Ritorna 1 se la condizione n contiene un quantificatore. */
static int ck_n_quantified(const CkNNode *n) {
    if (!n || n->kind >= CK_N_EQ) return 0;
    if (n->kind == CK_N_FORALL || n->kind == CK_N_EXISTS) return 1;
    return ck_n_quantified(n->a) || ck_n_quantified(n->b);
}

/* Mette in *p l'espressione n come polinomio nella variabile letter, con
 * ogni altra variabile al suo valore. Ritorna 0 se il grado supera
 * CK_N_DEGREE, o se l'espressione non è un polinomio a coefficienti interi
 * (una divisione). Una variabile senza valore respinge il certificato. */
static int ck_n_poly(const CkNNode *n, long long letter, CkNPoly *p) {
    CkNPoly a, b;
    memset(p, 0, sizeof *p);
    for (int i = 0; i <= CK_N_DEGREE; i++) p->coef[i] = ck_num_int(0);
    if (ck_status != CK_ACCEPTED) return 0;
    switch (n->kind) {
    case CK_N_NUMBER: p->coef[0] = ck_num_int(n->value); return 1;
    case CK_N_VAR:
        /* La variabile del conto nasconde una più esterna con la stessa
         * lettera, come in ck_n_number(). */
        if (n->value == letter) { p->degree = 1; p->coef[1] = ck_num_int(1); }
        else p->coef[0] = ck_n_number(n);
        return ck_status == CK_ACCEPTED;
    case CK_N_NEG: case CK_N_ADD: case CK_N_SUB:
        if (!ck_n_poly(n->a, letter, &a)) return 0;
        if (n->kind == CK_N_NEG) { b = a; memset(&a, 0, sizeof a); for (int i = 0; i <= CK_N_DEGREE; i++) a.coef[i] = ck_num_int(0); }
        else if (!ck_n_poly(n->b, letter, &b)) return 0;
        for (int i = 0; i <= CK_N_DEGREE; i++) {
            p->coef[i] = ck_num_add(a.coef[i], n->kind == CK_N_ADD ? b.coef[i] : ck_num_neg(b.coef[i]));
            if (p->coef[i].num != 0) p->degree = i;
        }
        return ck_status == CK_ACCEPTED;
    case CK_N_MUL: case CK_N_POW:
        if (!ck_n_poly(n->a, letter, &a)) return 0;
        if (n->kind == CK_N_MUL && !ck_n_poly(n->b, letter, &b)) return 0;
        if (n->kind == CK_N_POW) b = a;
        /* Una potenza è un prodotto ripetuto: value - 1 volte per a. */
        for (long long times = n->kind == CK_N_POW ? n->value - 1 : 1; times > 0; times--) {
            if (a.degree + b.degree > CK_N_DEGREE) return 0;
            CkNPoly product;
            memset(&product, 0, sizeof product);
            for (int i = 0; i <= CK_N_DEGREE; i++) product.coef[i] = ck_num_int(0);
            for (int i = 0; i <= a.degree; i++)
                for (int j = 0; j <= b.degree; j++)
                    product.coef[i + j] = ck_num_add(product.coef[i + j], ck_num_mul(a.coef[i], b.coef[j]));
            for (int i = 0; i <= CK_N_DEGREE; i++) if (product.coef[i].num != 0) product.degree = i;
            b = product;
        }
        *p = b;
        return ck_status == CK_ACCEPTED;
    default: return 0;
    }
}

/* Allarga *bound al limite delle radici di p meno il numero shift (fatto
 * (1) di 20e): 1 più il più grande valore assoluto dei coefficienti sotto
 * quello di grado massimo. Ritorna 0 se un coefficiente non è intero, o se
 * il limite supera CK_N_WINDOW. */
static int ck_n_roots(CkNPoly p, CkNum shift, long long *bound) {
    p.coef[0] = ck_num_add(p.coef[0], ck_num_neg(shift));
    if (ck_status != CK_ACCEPTED) return 0;
    for (int i = 0; i <= p.degree; i++) if (p.coef[i].den != 1) return 0;
    for (int i = 0; i < p.degree; i++) {
        __int128 size = p.coef[i].num < 0 ? -p.coef[i].num : p.coef[i].num;
        if (size >= CK_N_WINDOW) return 0;
        if (1 + (long long)size > *bound) *bound = 1 + (long long)size;
    }
    return 1;
}

/* Allarga *bound per le due condizioni che dicono "il polinomio p sta
 * nell'insieme set": sopra l'estremo, diverso dai punti tolti. */
static int ck_n_set_roots(const CkNPoly *p, const CkNSet *set, long long *bound) {
    if (set->bounded && !ck_n_roots(*p, ck_num_int(set->low), bound)) return 0;
    for (int i = 0; i < set->holes; i++)
        if (set->hole[i].den == 1 && !ck_n_roots(*p, set->hole[i], bound)) return 0;
    return 1;
}

/* Guarda le condizioni elementari di n, senza quantificatori, come
 * funzioni della variabile letter: allarga *bound al limite R di 20e e
 * *period al periodo L. Ritorna 0 se una di loro non è tra quelle che 20e
 * tratta, o se R o L superano CK_N_WINDOW. */
static int ck_n_reach(const CkNNode *n, long long letter, long long *bound, long long *period) {
    CkNPoly a, b;
    switch (n->kind) {
    case CK_N_NOT: return ck_n_reach(n->a, letter, bound, period);
    case CK_N_AND: case CK_N_OR: case CK_N_IMPLIES: case CK_N_IFF:
        return ck_n_reach(n->a, letter, bound, period) && ck_n_reach(n->b, letter, bound, period);
    case CK_N_EQ: case CK_N_NEQ: case CK_N_LESS: case CK_N_LESSEQ:
        if (!ck_n_poly(n->a, letter, &a) || !ck_n_poly(n->b, letter, &b)) return 0;
        for (int i = 0; i <= CK_N_DEGREE; i++) {
            a.coef[i] = ck_num_add(a.coef[i], ck_num_neg(b.coef[i]));
            if (a.coef[i].num != 0) a.degree = i;
        }
        while (a.degree > 0 && a.coef[a.degree].num == 0) a.degree--;
        return ck_n_roots(a, ck_num_int(0), bound);
    case CK_N_IN:
        return ck_n_poly(n->a, letter, &a) && ck_n_set_roots(&a, &n->set, bound);
    case CK_N_DIVIDES: {
        if (!ck_n_poly(n->a, letter, &a) || !ck_n_poly(n->b, letter, &b) || a.degree > 0 || a.coef[0].den != 1) return 0;
        __int128 d = a.coef[0].num < 0 ? -a.coef[0].num : a.coef[0].num;
        if (d == 0) return ck_n_roots(b, ck_num_int(0), bound);
        for (int i = 0; i <= b.degree; i++) if (b.coef[i].den != 1) return 0;
        if (d > CK_N_WINDOW) return 0;
        __int128 common = (__int128)*period / ck_gcd(*period, d) * d;
        if (common > CK_N_WINDOW) return 0;
        *period = (long long)common;
        return 1;
    }
    default: return 0;
    }
}

static int ck_n_truth(const CkNNode *n);

/* Stabilisce il quantificatore n, senza testimone, con il conto di 20e:
 * ritorna 1 se è vero, 0 se è falso, -1 se il conto non si applica. */
static int ck_n_counted(const CkNNode *n) {
    long long bound = 0, period = 1;
    CkNPoly x;
    if (ck_n_kind != CK_N_INT || ck_n_quantified(n->a)) return -1;
    memset(&x, 0, sizeof x);
    for (int i = 0; i <= CK_N_DEGREE; i++) x.coef[i] = ck_num_int(0);
    x.degree = 1; x.coef[1] = ck_num_int(1);
    if (!ck_n_set_roots(&x, &n->set, &bound) || !ck_n_reach(n->a, n->value, &bound, &period)) return -1;
    if (ck_status != CK_ACCEPTED || bound + period > CK_N_WINDOW) return -1;
    if (ck_n_bound == CK_N_QUANTIFIERS) { ck_unsupported("troppi quantificatori uno dentro l'altro"); return -1; }

    /* Tutti gli interi dell'insieme tra -(R + L) e R + L. */
    int every = 1, found = 0;
    ck_n_letter[ck_n_bound++] = n->value;
    for (long long v = -(bound + period); v <= bound + period && ck_status == CK_ACCEPTED; v++) {
        if (!ck_n_member(ck_num_int(v), &n->set)) continue;
        ck_n_value[ck_n_bound - 1] = ck_num_int(v);
        int truth = ck_n_truth(n->a);
        if (truth < 0) { every = found = -1; break; }
        if (truth) found = 1;
        else every = 0;
        /* Un valore basta a smentire un "per ogni" e a confermare un
         * "esiste": il resto del conto non cambierebbe l'esito. */
        if (n->kind == CK_N_FORALL ? !every : found) break;
    }
    ck_n_bound--;
    if (ck_status != CK_ACCEPTED || every < 0) return -1;
    return n->kind == CK_N_FORALL ? every : found;
}

/* Calcola la condizione n con la logica a tre valori del capitolo: ritorna
 * 1 se è stabilito che è vera, 0 che è falsa, -1 se non è stabilito. */
static int ck_n_truth(const CkNNode *n) {
    int a, b;
    if (ck_status != CK_ACCEPTED) return -1;
    switch (n->kind) {
    /* 20a. I confronti, l'appartenenza, la divisibilità. */
    case CK_N_EQ: case CK_N_NEQ: case CK_N_LESS: case CK_N_LESSEQ: {
        int side = ck_n_compare(ck_n_number(n->a), ck_n_number(n->b));
        if (ck_status != CK_ACCEPTED) return -1;
        return n->kind == CK_N_EQ ? side == 0 : n->kind == CK_N_NEQ ? side != 0 : n->kind == CK_N_LESS ? side < 0 : side <= 0;
    }
    case CK_N_IN: {
        CkNum x = ck_n_number(n->a);
        return ck_status == CK_ACCEPTED ? ck_n_member(x, &n->set) : -1;
    }
    case CK_N_DIVIDES: {
        CkNum u = ck_n_number(n->a), v = ck_n_number(n->b);
        if (ck_status != CK_ACCEPTED) return -1;
        if (u.num == 0) return v.num == 0;
        CkNum quotient = ck_num_mul(v, ck_num_inv(u));
        return ck_status == CK_ACCEPTED ? quotient.den == 1 : -1;
    }

    /* 20b. I connettivi. */
    case CK_N_NOT:
        a = ck_n_truth(n->a);
        return a < 0 ? -1 : !a;
    case CK_N_AND: case CK_N_OR: case CK_N_IMPLIES:
        a = ck_n_truth(n->a); b = ck_n_truth(n->b);
        if (n->kind == CK_N_IMPLIES && a >= 0) a = !a;
        if (n->kind == CK_N_AND) return a == 0 || b == 0 ? 0 : a == 1 && b == 1 ? 1 : -1;
        return a == 1 || b == 1 ? 1 : a == 0 && b == 0 ? 0 : -1;
    case CK_N_IFF:
        a = ck_n_truth(n->a); b = ck_n_truth(n->b);
        return a < 0 || b < 0 ? -1 : a == b;

    /* 20c, 20d. I quantificatori, con il loro testimone; 20e senza. */
    case CK_N_FORALL: case CK_N_EXISTS: {
        if (!ck_n_given[n->quantifier]) return ck_n_counted(n);
        CkNum witness = ck_n_witness[n->quantifier];
        if (!ck_n_member(witness, &n->set)) { ck_reject("un testimone non sta nell'insieme del suo quantificatore"); return -1; }
        if (ck_n_bound == CK_N_QUANTIFIERS) { ck_unsupported("troppi quantificatori uno dentro l'altro"); return -1; }
        ck_n_letter[ck_n_bound] = n->value;
        ck_n_value[ck_n_bound++] = witness;
        a = ck_n_truth(n->a);
        ck_n_bound--;
        if (n->kind == CK_N_FORALL) return a == 0 ? 0 : -1;
        return a == 1 ? 1 : -1;
    }
    default:
        ck_reject("certificato scritto male: condizione attesa");
        return -1;
    }
}

/* Controlla un certificato numbers, dopo la sua intestazione: legge le voci
 * fino a "end" e poi fa il conto. */
static void ck_check_numbers(void) {
    const CkNNode *statement = NULL;
    int claim = -1, kind = -1;
    ck_n_quantifiers = ck_n_bound = 0;
    memset(ck_n_given, 0, sizeof ck_n_given);
    for (;;) {
        while (isspace((unsigned char)*ck_cursor)) ck_cursor++;
        if (ck_status != CK_ACCEPTED) return;
        if (ck_word("end")) break;
        if (ck_word("kind") && kind < 0 && !statement) {
            kind = ck_word("int") ? CK_N_INT : ck_word("rat") ? CK_N_RAT : ck_word("real") ? CK_N_REAL : -1;
            if (kind < 0) { ck_reject("certificato scritto male: i generi di numeri sono int, rat e real"); return; }
            ck_n_kind = kind;
        } else if (ck_word("statement") && kind >= 0 && !statement) {
            statement = ck_n_condition(0);
        } else if (ck_word("holds") && statement && claim < 0) {
            claim = 1;
        } else if (ck_word("fails") && statement && claim < 0) {
            claim = 0;
        } else if (ck_word("witness") && claim >= 0) {
            long long which = -1;
            if (!ck_read_integer(&which) || which < 0 || which >= ck_n_quantifiers || ck_n_given[which]) {
                ck_reject("un testimone è di un quantificatore dell'enunciato, e uno solo");
                return;
            }
            ck_n_witness[which] = ck_n_fraction();
            ck_n_given[which] = 1;
        } else {
            ck_reject("certificato scritto male: voce sconosciuta o fuori posto, o \"end\" mancante");
            return;
        }
        ck_skip();
        if (*ck_cursor && *ck_cursor != '\n') { ck_reject("certificato scritto male: testo in più alla fine di una voce"); return; }
    }
    if (!statement || claim < 0) { ck_reject("certificato scritto male: mancano l'enunciato o ciò che se ne afferma"); return; }

    /* Il conto. L'esito deve essere quello affermato: l'opposto è un
     * certificato sbagliato, e "non stabilito" è un certificato che non
     * mostra nulla. */
    int truth = ck_n_truth(statement);
    if (ck_status != CK_ACCEPTED) return;
    if (truth < 0) ck_reject("i testimoni non bastano a stabilire se l'enunciato è vero o falso");
    else if (truth != claim) ck_reject("con questi testimoni l'enunciato ha il valore opposto a quello affermato");
}

/* 20f. UNA DIMOSTRAZIONE PER SATURAZIONE DALLE LEGGI DEGLI INTERI
 *
 * A che cosa serve. "Per ogni a, b, c interi: se (ab - 2)(a - b) = 0 e
 * (bc - 2)(b - c) = 0, allora (ac - 2)(a - c) = 0." È vero, e nessun numero
 * lo mostra: serve una dimostrazione per ogni valore, e con tre variabili il
 * conto di 20e non c'è. Ce n'è una per saturazione (11m), se ai passi si
 * danno le leggi degli interi: da ab = 2 e bc = 2 viene b(a - c) = 0, b non
 * è zero, quindi a = c. Chi la trova può aver fatto qualsiasi ricerca;
 * questo capitolo controlla i passi.
 *
 * Il certificato.
 *
 *     certificate arithmetic
 *     kind int                             le leggi sono quelle degli interi
 *     statement (forall (var 97) (set) ...)   l'enunciato, nella notazione di 20
 *     clausify                             oppure clausify forward, come in 11m
 *     step compute (clause (ne (f 4) (f 6)))   una clausola chiusa, vera
 *     step resolve ...                     i passi di 11m, e component, complement
 *     end
 *
 * La traduzione. Il verificatore scrive da sé l'enunciato come un enunciato
 * del capitolo 11 su un solo insieme Z, con questi simboli, nell'ordine dei
 * loro numeri:
 *
 *     0 add: Z Z -> Z, la somma            2 mul: Z Z -> Z, il prodotto
 *     1 neg: Z -> Z, l'opposto             3 less: Z Z -> bool, il minore stretto
 *     4, 5, ...: un elemento di Z per ogni numero che la traduzione scrive,
 *        dal più piccolo, di nome nV se vale V: 0 e 1 sempre, i numeri
 *        delle espressioni, i valori assoluti degli estremi e dei punti
 *        tolti interi
 *
 * e dopo di loro, come in 11m, il predicato del dominio di Z (che qui
 * nessuna clausola usa), i simboli di Skolem e i nomi. Le parti:
 *
 *     (forall (var N) A C)   (forall x Z (implies [x in A] C))
 *     (exists (var N) A C)   (exists x Z (and [x in A] C))
 *     (in E A)               [E in A]
 *     [t in A]               la congiunzione, nell'ordine, di (not (less t L))
 *                            per ge L o di (less L t) per gt L, e di
 *                            (not (= t P)) per ogni punto tolto P intero;
 *                            un estremo negativo -V è (neg nV), e senza
 *                            nulla da scrivere il quantificatore non ha guardia
 *     (sub E F)              (add E (neg F))
 *     (pow E K)              (mul ... (mul (mul E E) E) ... E), K copie di E
 *     (lesseq E F)           (not (less F E))
 *     (neq E F)              (not (= E F))
 *     (divides U V)          (exists k Z (= V (mul U k)))
 *
 * Tra gli interi ogni riga dice lo stesso della parte che traduce: a <= b
 * vuol dire che b < a non vale, perché l'ordine è totale; un punto tolto
 * che non è intero non toglie nessun intero; u divide v se v è u per un
 * intero, e allora zero divide solo zero, come in 20a.
 *
 * Le leggi. Alla traduzione si aggiungono, come le voci axiom di 11c, le
 * leggi di ck_a_laws[] (sotto), nel loro ordine. Ognuna è vera tra gli
 * interi con i simboli letti come sopra: sono quelle di un anello
 * commutativo con unità senza divisori dello zero, di un ordine totale
 * compatibile con la somma e con il prodotto dei positivi, e la sola che
 * distingue gli interi dagli altri anelli ordinati, che tra x e x + 1 non
 * ci sono interi. Alcune seguono dalle altre e ci sono per accorciare le
 * dimostrazioni: una legge vera in più non fa accettare il falso. Non c'è
 * l'induzione, che non è una legge sola: ciò che ne ha bisogno qui non si
 * dimostra.
 *
 * Il passo compute. "step compute (clause L...)" aggiunge una clausola
 * senza variabili, con i termini fatti dei soli add, neg, mul e numeri, se
 * è vera tra gli interi: si calcolano i termini, interi esatti, e almeno un
 * letterale deve valere ((eq s t) se valgono lo stesso, (pos (less s t))
 * se il primo è minore, e i loro contrari). È così che i passi sanno che
 * 0 e 2 sono diversi, o che 1 + 1 = 2. Un simbolo di Skolem, un nome o il
 * predicato del dominio in una clausola di compute: respinta, perché il
 * loro valore non è un conto.
 *
 * TEOREMA. Se il certificato è accettato, l'enunciato è vero tra gli interi.
 *
 * Perché. Sia l'enunciato falso tra gli interi. Gli interi, con i simboli
 * letti come sopra, sono allora un'interpretazione in cui la traduzione è
 * falsa (dice dello stesso intero ciò che dice l'enunciato) e le leggi sono
 * vere. Il suo dominio è Z e nient'altro, e Z non è vuoto: il predicato del
 * dominio varrebbe su tutto, e per questo la clausificazione (whole in
 * ck_r) non lo scrive, né scrive le clausole di chiusura, che direbbero che
 * la somma di due interi è un intero. Con il dominio intero ogni "esiste"
 * ha un testimone, e le funzioni di Skolem e i nomi delle sottoformule si
 * definiscono come in 11m: l'interpretazione si estende a una in cui valgono
 * tutte le clausole iniziali. Ogni passo di 11m porta da clausole vere a una
 * clausola vera; una clausola di compute è vera, perché parla solo dei
 * simboli fissati, che lì hanno il loro valore tra gli interi. La clausola
 * vuota, alla fine, sarebbe vera: impossibile.
 *
 * Non c'è ricerca, e in nessun passo che non sia compute si fa un conto:
 * add e less sono simboli qualsiasi, che sanno solo ciò che dicono le leggi.
 */

/* I simboli dichiarati della traduzione, nell'ordine dei loro numeri; i
 * numeri cominciano da CK_A_NUMERALS. */
enum { CK_A_ADD, CK_A_NEG, CK_A_MUL, CK_A_LESS, CK_A_NUMERALS };

/* Quanti numeri diversi la traduzione di un enunciato può scrivere. */
#define CK_A_MAX_NUMERALS 256

/* I numeri della traduzione, in ordine crescente: il simbolo
 * CK_A_NUMERALS + i vale ck_a_numeral[i]. ck_a_active vale uno dopo la
 * riga clausify di un certificato arithmetic, e solo allora compute è un
 * passo. */
static _Thread_local long long ck_a_numeral[CK_A_MAX_NUMERALS];
static _Thread_local int ck_a_numerals, ck_a_active;

/* Le lettere legate nel punto della traduzione: quelle dei quantificatori
 * e, per una divisibilità, -1 per il suo fattore (le lettere sono >= 0). */
#define CK_A_DEPTH (CK_N_QUANTIFIERS + 1)
static _Thread_local long long ck_a_letter[CK_A_DEPTH];
static _Thread_local int ck_a_depth;

/* Le leggi degli interi, con i simboli di 20f, nella notazione di 11. Le
 * prime otto sono l'anello commutativo con unità; poi x 0 = 0, che ne segue;
 * nessun divisore dello zero; la cancellazione, che segue dalle due prima;
 * x - y = 0 solo se x = y, che segue dall'anello; l'ordine stretto e totale;
 * la somma e il prodotto dei positivi lo rispettano; tra x e x + 1 non c'è
 * nessun intero. Le ultime due, -(x + y) = -x + -y e -(-x) = x, seguono
 * dall'anello: le hanno solo i certificati infinite con un insieme di più
 * componenti (20g), dove servono a Vampire per i conti con gli opposti
 * annidati. Aggiunte a tutti, sposterebbero i numeri delle clausole dei
 * certificati già scritti. */
static const char *const ck_a_laws[] = {
    "(forall x Z (forall y Z (= (add x y) (add y x))))",
    "(forall x Z (forall y Z (forall z Z (= (add (add x y) z) (add x (add y z))))))",
    "(forall x Z (= (add x n0) x))",
    "(forall x Z (= (add x (neg x)) n0))",
    "(forall x Z (forall y Z (= (mul x y) (mul y x))))",
    "(forall x Z (forall y Z (forall z Z (= (mul (mul x y) z) (mul x (mul y z))))))",
    "(forall x Z (= (mul x n1) x))",
    "(forall x Z (forall y Z (forall z Z (= (mul x (add y z)) (add (mul x y) (mul x z))))))",
    "(forall x Z (= (mul x n0) n0))",
    "(forall x Z (forall y Z (implies (= (mul x y) n0) (or (= x n0) (= y n0)))))",
    "(forall x Z (forall y Z (forall z Z (implies (and (= (mul x y) (mul x z)) (not (= x n0))) (= y z)))))",
    "(forall x Z (forall y Z (implies (= (add x (neg y)) n0) (= x y))))",
    "(forall x Z (not (less x x)))",
    "(forall x Z (forall y Z (forall z Z (implies (and (less x y) (less y z)) (less x z)))))",
    "(forall x Z (forall y Z (or (less x y) (or (= x y) (less y x)))))",
    "(forall x Z (forall y Z (forall z Z (implies (less x y) (less (add x z) (add y z))))))",
    "(forall x Z (forall y Z (implies (and (less n0 x) (less n0 y)) (less n0 (mul x y)))))",
    "(forall x Z (forall y Z (implies (less x y) (not (less y (add x n1))))))",
    "(forall x Z (forall y Z (= (neg (add x y)) (add (neg x) (neg y)))))",
    "(forall x Z (= (neg (neg x)) x))",
};
#define CK_A_LAWS ((int)(sizeof ck_a_laws / sizeof *ck_a_laws))
#define CK_A_BASE_LAWS 18   /* le leggi di ogni certificato; le altre due solo con insiemi di più componenti */

/* Registra il numero v, non negativo, tra quelli della traduzione. */
static void ck_a_note(long long v) {
    if (v < 0) v = -v;
    for (int i = 0; i < ck_a_numerals; i++) if (ck_a_numeral[i] == v) return;
    if (ck_a_numerals == CK_A_MAX_NUMERALS) { ck_unsupported("troppi numeri diversi in un enunciato sugli interi"); return; }
    ck_a_numeral[ck_a_numerals++] = v;
}

/* Registra i numeri che [x in A] scrive. */
static void ck_a_note_set(const CkNSet *set) {
    if (set->bounded) ck_a_note(set->low);
    for (int i = 0; i < set->holes; i++)
        if (set->hole[i].den == 1) ck_a_note((long long)set->hole[i].num);
}

/* Registra i numeri che la traduzione di n scrive. L'esponente di una
 * potenza non è un numero dell'enunciato: dice quante copie. */
static void ck_a_collect(const CkNNode *n) {
    if (!n || ck_status != CK_ACCEPTED) return;
    if (n->kind == CK_N_NUMBER) ck_a_note(n->value);
    if (n->kind == CK_N_FORALL || n->kind == CK_N_EXISTS || n->kind == CK_N_IN) ck_a_note_set(&n->set);
    ck_a_collect(n->a);
    ck_a_collect(n->b);
}

/* Il termine dell'intero v: nV, o (neg nV) se v è negativo. */
static const CkNode *ck_a_number(long long v) {
    long long magnitude = v < 0 ? -v : v;
    int place = 0;
    while (place < ck_a_numerals && ck_a_numeral[place] != magnitude) place++;
    if (place == ck_a_numerals) { ck_reject("un numero della traduzione non è tra quelli raccolti"); place = 0; }
    const CkNode *term = ck_make(CK_APP, CK_A_NUMERALS + place, NULL, NULL);
    return v < 0 ? ck_make(CK_APP, CK_A_NEG, term, NULL) : term;
}

/* La condizione elementare (less a b). */
static const CkNode *ck_a_less(const CkNode *a, const CkNode *b) {
    return ck_make(CK_EQ, 0, ck_make(CK_APP, CK_A_LESS, a, b), NULL);
}

/* La negazione di c. */
static const CkNode *ck_a_not(const CkNode *c) { return ck_make(CK_NOT, 0, c, NULL); }

/* [t in A], o NULL se A non toglie nessun intero. */
static const CkNode *ck_a_member(const CkNode *t, const CkNSet *set) {
    const CkNode *result = NULL, *part;
    if (set->bounded) {
        const CkNode *low = ck_a_number(set->low);
        result = set->strict ? ck_a_less(low, t) : ck_a_not(ck_a_less(t, low));
    }
    for (int i = 0; i < set->holes; i++) {
        if (set->hole[i].den != 1) continue;
        part = ck_a_not(ck_make(CK_EQ, 0, t, ck_a_number((long long)set->hole[i].num)));
        result = result ? ck_make(CK_AND, 0, result, part) : part;
    }
    return result;
}

/* La traduzione dell'espressione n. */
static const CkNode *ck_a_term(const CkNNode *n) {
    const CkNode *a, *result;
    if (ck_status != CK_ACCEPTED) return ck_node(CK_TRUE);
    switch (n->kind) {
    case CK_N_NUMBER: return ck_a_number(n->value);
    case CK_N_VAR:
        /* La più interna con quella lettera, a distanza contata come in 11. */
        for (int i = ck_a_depth - 1; i >= 0; i--)
            if (ck_a_letter[i] == n->value) return ck_make(CK_VAR, ck_a_depth - 1 - i, NULL, NULL);
        ck_reject("una variabile di un enunciato sui numeri non è legata da un quantificatore");
        return ck_node(CK_TRUE);
    case CK_N_ADD: return ck_make(CK_APP, CK_A_ADD, ck_a_term(n->a), ck_a_term(n->b));
    case CK_N_SUB: a = ck_a_term(n->a); return ck_make(CK_APP, CK_A_ADD, a, ck_make(CK_APP, CK_A_NEG, ck_a_term(n->b), NULL));
    case CK_N_NEG: return ck_make(CK_APP, CK_A_NEG, ck_a_term(n->a), NULL);
    case CK_N_MUL: return ck_make(CK_APP, CK_A_MUL, ck_a_term(n->a), ck_a_term(n->b));
    case CK_N_POW:
        result = a = ck_a_term(n->a);
        for (long long i = 1; i < n->value; i++) result = ck_make(CK_APP, CK_A_MUL, result, a);
        return result;
    default:
        ck_reject("20f: un'espressione che tra gli interi non si traduce");
        return ck_node(CK_TRUE);
    }
}

/* La traduzione della condizione n. */
static const CkNode *ck_a_condition(const CkNNode *n) {
    static const CkKind connective[] = {[CK_N_AND] = CK_AND, [CK_N_OR] = CK_OR, [CK_N_IMPLIES] = CK_IMPLIES, [CK_N_IFF] = CK_IFF};
    const CkNode *a, *b;
    if (ck_status != CK_ACCEPTED) return ck_node(CK_TRUE);
    switch (n->kind) {
    case CK_N_FORALL: case CK_N_EXISTS: case CK_N_DIVIDES: {
        if (ck_a_depth == CK_A_DEPTH) { ck_unsupported("troppi quantificatori uno dentro l'altro"); return ck_node(CK_TRUE); }
        int every = n->kind == CK_N_FORALL;
        ck_a_letter[ck_a_depth++] = n->kind == CK_N_DIVIDES ? -1 : n->value;
        if (n->kind == CK_N_DIVIDES) {
            /* Il divisore e il diviso, sotto il quantificatore del fattore. */
            a = ck_a_term(n->a);
            b = ck_make(CK_EQ, 0, ck_a_term(n->b), ck_make(CK_APP, CK_A_MUL, a, ck_make(CK_VAR, 0, NULL, NULL)));
        } else {
            a = ck_a_member(ck_make(CK_VAR, 0, NULL, NULL), &n->set);
            b = ck_a_condition(n->a);
            if (a) b = ck_make(every ? CK_IMPLIES : CK_AND, 0, a, b);
        }
        ck_a_depth--;
        return ck_make(every ? CK_FORALL : CK_EXISTS, 0, b, NULL);
    }
    case CK_N_AND: case CK_N_OR: case CK_N_IMPLIES: case CK_N_IFF:
        a = ck_a_condition(n->a);
        return ck_make(connective[n->kind], 0, a, ck_a_condition(n->b));
    case CK_N_NOT: return ck_a_not(ck_a_condition(n->a));
    case CK_N_EQ: case CK_N_NEQ:
        a = ck_a_term(n->a);
        a = ck_make(CK_EQ, 0, a, ck_a_term(n->b));
        return n->kind == CK_N_EQ ? a : ck_a_not(a);
    case CK_N_LESS: a = ck_a_term(n->a); return ck_a_less(a, ck_a_term(n->b));
    case CK_N_LESSEQ: a = ck_a_term(n->a); return ck_a_not(ck_a_less(ck_a_term(n->b), a));
    case CK_N_IN:
        a = ck_a_member(ck_a_term(n->a), &n->set);
        return a ? a : ck_node(CK_TRUE);
    default:
        ck_reject("certificato scritto male: condizione attesa");
        return ck_node(CK_TRUE);
    }
}

/* Dichiara il simbolo name di arity argomenti in Z, con valore in result
 * (0, cioè Z, o CK_BOOL). */
static void ck_a_declare(const char *name, int arity, int result) {
    if (!ck_symbols_reserve((size_t)ck_symbol_count + 1)) return;
    CkSymbol *y = &ck_symbols[ck_symbol_count++];
    memset(y, 0, sizeof *y);
    y->name = name;
    y->arity = arity;
    y->result = result;
}

/* Dichiara Z e i simboli dell'enunciato read, ne scrive la traduzione e
 * mette le leggi in laws[]. Ritorna la traduzione. */
static const CkNode *ck_a_translate(const CkNNode *read, const CkNode **laws) {
    /* Come in ck_check_structure(): ck_structure_clear() libera i vettori
     * ma non azzera i contatori. */
    ck_sort_count = ck_symbol_count = ck_declared = ck_bound_count = 0;
    ck_a_numerals = ck_a_depth = 0;
    ck_a_note(0);
    ck_a_note(1);
    ck_a_collect(read);
    if (ck_status != CK_ACCEPTED || !ck_sorts_reserve(1)) return NULL;
    for (int i = 1; i < ck_a_numerals; i++)
        for (int j = i; j > 0 && ck_a_numeral[j - 1] > ck_a_numeral[j]; j--) {
            long long swap = ck_a_numeral[j];
            ck_a_numeral[j] = ck_a_numeral[j - 1];
            ck_a_numeral[j - 1] = swap;
        }
    ck_sorts[0] = (CkSort){.name = "Z", .size = (size_t)-1, .kind = 0, .base = -1, .target = -1, .symbol = -1};
    ck_sort_count = 1;
    ck_a_declare("add", 2, 0);
    ck_a_declare("neg", 1, 0);
    ck_a_declare("mul", 2, 0);
    ck_a_declare("less", 2, CK_BOOL);
    for (int i = 0; i < ck_a_numerals && ck_status == CK_ACCEPTED; i++) {
        char *name = ck_alloc(24);
        if (ck_status != CK_ACCEPTED) return NULL;
        snprintf(name, 24, "n%lld", ck_a_numeral[i]);
        ck_a_declare(name, 0, 0);
    }
    ck_declared = ck_symbol_count;
    const CkNode *statement = ck_a_condition(read);

    /* Le leggi, lette come un certificato di 11 le leggerebbe. */
    const char *after = ck_cursor;
    for (int i = 0; i < CK_A_LAWS && ck_status == CK_ACCEPTED; i++) {
        ck_cursor = ck_a_laws[i];
        ck_bound_count = 0;
        laws[i] = ck_read_condition();
        ck_skip();
        if (*ck_cursor) ck_reject("una legge degli interi è scritta male");
    }
    ck_cursor = after;
    return ck_status == CK_ACCEPTED ? statement : NULL;
}

/* Il valore del termine chiuso t di una clausola di compute. */
static CkNum ck_a_value(int t) {
    CkNum zero = ck_num_int(0);
    if (!ck_r_visit()) return zero;
    if (t <= 0) { ck_reject("una clausola di compute non ha variabili"); return zero; }
    CkRTerm term = ck_r.term[t];
    if (term.symbol >= CK_A_NUMERALS && term.symbol < CK_A_NUMERALS + ck_a_numerals)
        return ck_num_int(ck_a_numeral[term.symbol - CK_A_NUMERALS]);
    const int *args = ck_r.argument + term.first;
    switch (term.symbol) {
    case CK_A_ADD: return ck_num_add(ck_a_value(args[0]), ck_a_value(args[1]));
    case CK_A_NEG: return ck_num_neg(ck_a_value(args[0]));
    case CK_A_MUL: return ck_num_mul(ck_a_value(args[0]), ck_a_value(args[1]));
    default:
        ck_reject("in una clausola di compute c'è un termine che non è un conto tra interi");
        return zero;
    }
}

/* step compute (clause ...): la clausola si aggiunge se è vera tra gli
 * interi, calcolando. */
static void ck_a_compute(void) {
    if (!ck_a_active) { ck_reject("compute è un passo dei soli certificati arithmetic (20f)"); return; }
    CkRClause c = ck_r_read_clause();
    int holds = 0;
    for (int i = 0; i < c.count && ck_status == CK_ACCEPTED; i++) {
        CkRLiteral l = c.literal[i];
        int truth = 1;    /* (true), e (false) che ne è la negazione */
        if (l.left && l.right) {
            CkNum a = ck_a_value(l.left);
            truth = ck_n_compare(a, ck_a_value(l.right)) == 0;
        } else if (l.left) {
            CkRTerm atom = ck_r.term[l.left];
            if (atom.symbol != CK_A_LESS) { ck_reject("in una clausola di compute c'è un atomo che non è un confronto tra interi"); return; }
            CkNum a = ck_a_value(ck_r.argument[atom.first]);
            truth = ck_n_compare(a, ck_a_value(ck_r.argument[atom.first + 1])) < 0;
        }
        if (truth != l.negative) holds = 1;
    }
    if (ck_status != CK_ACCEPTED) return;
    if (!holds) { ck_reject("la clausola di compute è falsa tra gli interi"); return; }
    ck_r_add(c);
}

/* Traduce l'enunciato read (20f), poi legge le voci clausify, component,
 * complement e step fino a "end" compreso, e fa le clausole e i passi, con
 * le prime law_count leggi. Con until_leaf si ferma prima di una voce leaf,
 * part o end, senza leggerla: è la refutazione di una foglia (20g). Non
 * controlla che l'ultima clausola sia vuota: lo fa chi chiama. */
static void ck_a_block(const CkNNode *read, int law_count, int until_leaf) {
    const CkNode *laws[CK_A_LAWS], *statement = ck_status == CK_ACCEPTED ? ck_a_translate(read, laws) : NULL;
    for (;;) {
        while (isspace((unsigned char)*ck_cursor)) ck_cursor++;
        if (ck_status != CK_ACCEPTED) return;
        const char *at = ck_cursor;
        if (until_leaf && (ck_word("leaf") || ck_word("part") || ck_word("end"))) { ck_cursor = at; return; }
        if (ck_word("end")) return;
        if (statement && !ck_r.started && ck_word("clausify")) {
            ck_r_prepare_clauses(statement, laws, law_count, ck_word("forward"), 1);
            ck_a_active = 1;
        } else if (ck_r.started && ck_word("component")) {
            ck_r_define_component();
        } else if (ck_r.started && ck_word("complement")) {
            ck_r_complement_component();
        } else if (ck_r.started && ck_word("step")) {
            ck_r_step();
        } else {
            ck_reject("certificato scritto male: voce sconosciuta o fuori posto, o \"end\" mancante");
        }
    }
}

/* Legge clausify e i passi di 20f, fino a "end" compreso, con le leggi di
 * ogni certificato. */
static void ck_a_steps(const CkNNode *read) {
    ck_a_block(read, CK_A_BASE_LAWS, 0);
}

/* Legge un certificato arithmetic, dopo la sua intestazione, fino a "end"
 * compreso: le voci kind e statement, poi ck_a_steps(). */
static void ck_a_read(void) {
    ck_n_quantifiers = ck_n_bound = 0;
    ck_a_active = 0;
    while (isspace((unsigned char)*ck_cursor)) ck_cursor++;
    if (!ck_word("kind")) { ck_reject("certificato scritto male: manca la voce kind"); return; }
    if (!ck_word("int")) { ck_unsupported("20f ha le leggi dei soli interi"); return; }
    ck_n_kind = CK_N_INT;
    while (isspace((unsigned char)*ck_cursor)) ck_cursor++;
    if (!ck_word("statement")) { ck_reject("certificato scritto male: manca l'enunciato"); return; }
    const CkNNode *read = ck_n_condition(0);
    ck_a_steps(read);
}

/* 1 se tra le clausole della refutazione in corso ce n'è una vuota: una
 * delle iniziali, quando l'enunciato (o una foglia di 20g) è falso già
 * nella sua traduzione, come "4 < 0", o una dedotta. Ogni clausola è una
 * delle iniziali, equisoddisfacibili con la negazione dell'enunciato e con
 * le leggi, o segue da altre con un passo controllato: una vuota le rende
 * insoddisfacibili. */
static int ck_a_refuted(void) {
    if (!ck_r.started) return 0;
    for (int i = ck_r.clauses - 1; i >= 0; i--)
        if (!ck_r.clause[i].count) return 1;
    return 0;
}

/* Controlla un certificato arithmetic, dopo la sua intestazione. */
static void ck_check_arithmetic(void) {
    ck_a_read();
    ck_a_active = 0;
    if (ck_status != CK_ACCEPTED) return;
    if (!ck_a_refuted()) ck_reject("la refutazione non termina con la clausola vuota");
}

/* 20g. UN CONTROESEMPIO INFINITO: UN'INTERPRETAZIONE SUGLI INTERI
 *
 * A che cosa serve. "Se f: S -> S è iniettiva, allora è suriettiva." Vale
 * in ogni insieme finito, quindi non ha controesempi finiti (11a), ed è
 * falso: S gli interi da 0 in su e f(x) = x + 1, e 0 non è un valore di f.
 * Un modello infinito non si calcola come uno finito. Ma se è fatto di
 * interi, dire che l'enunciato vi è falso è un enunciato sugli interi, e
 * 20f sa controllarne una dimostrazione.
 *
 * Il certificato.
 *
 *     certificate infinite
 *     sort S                          gli insiemi, i simboli e l'enunciato, come in 11
 *     symbol f S S
 *     statement (implies (forall a S (forall b S ...)) (forall y S (exists x S ...)))
 *     interpret S (set ge 0)          ogni insieme: un insieme di interi, come in 20
 *     define f (add (var 0) 1)        ogni simbolo: un'espressione nei suoi argomenti
 *     witness 2 0                     facoltativo: un valore per un quantificatore
 *     clausify                        da qui come 20f: compute e i passi di 11m
 *     step ...
 *     end
 *
 * Una voce define scrive, nella notazione di 20, il valore di un simbolo in
 * funzione dei suoi argomenti, (var 0) e (var 1): un'espressione per un
 * elemento o un'applicazione, una condizione per una parte o una
 * relazione, senza quantificatori e senza altre lettere. In un'espressione
 * di define, e solo lì, (cases C E F) vale E dove vale la condizione C, F
 * altrove: f(x) = x - 1 per x > 0 e f(0) = 0 è
 * (cases (less 0 (var 0)) (sub (var 0) 1) 0). Gli insiemi sono quelli di 11
 * senza parti, applicazioni o numeri scritti (11h, 11i).
 *
 * Un insieme può essere fatto di più interi: "interpret S (tuple W C)",
 * W da 2 a 4, è l'insieme delle W-uple (var 0) ... (var W-1) di interi
 * per cui vale C, una condizione senza quantificatori e senza altre
 * lettere. Allora la define di un simbolo con valore in S scrive W
 * espressioni, una per componente, e in ogni definizione le componenti
 * degli argomenti stanno in fila: per f da S e S, con S di tre
 * componenti, (var 0) (var 1) (var 2) il primo argomento e (var 3) (var 4)
 * (var 5) il secondo. L'interpret di un tale insieme viene prima delle
 * define che lo usano. Il monoide del driver (Math/Driver.cpp,
 * certifyByTriples()) è di questo tipo.
 *
 * L'affermazione. Il verificatore scrive da sé un enunciato sugli interi,
 * la congiunzione, nell'ordine dei simboli, delle chiusure (per f da A e B
 * a C: per ogni x in [A] e y in [B], la definizione di f in x, y sta in
 * [C]; per un elemento: la sua definizione sta in [C]; nessuna se [C] sono
 * tutti gli interi) e della negazione dell'enunciato tradotto:
 *
 *     (forall x S c)       (forall (var L) [S] c), L = 1000 + profondità
 *     (exists x S c)       (exists (var L) [S] c)
 *     (f t u)              la definizione di f con t e u al posto di (var 0), (var 1)
 *     (= t u)              (= t u)
 *     true                 (= 0 0)
 *
 * con le lettere delle chiusure da 2000. Con S di W componenti, "per ogni
 * x in S" sono W quantificatori su tutti gli interi, le lettere L e
 * 3000 + 4 profondità + j per la componente j dopo la prima, con C come
 * premessa: (forall (var L) (set) ... (implies C[L ...] c)); "esiste" lo
 * stesso con (and C[L ...] c); (= t u) è la congiunzione delle uguaglianze
 * delle componenti; nelle chiusure la componente j >= 1 dell'argomento i è
 * la lettera 9000 + 4 i + j, la premessa è C dell'argomento e la tesi è C
 * del valore, componente per componente. Poi ogni condizione elementare A
 * che contiene un (cases C E F) diventa (or (and C A[E]) (and (not C)
 * A[F])), il primo da sinistra per volta, finché non ne restano.
 *
 * I testimoni. "witness K V" dà l'intero V al quantificatore numero K di
 * quell'enunciato, contati da 0 in ordine di scrittura, se lì vale come un
 * "esiste": un exists che vi compare in positivo, o un forall in negativo
 * (sotto un numero dispari di not e di premesse di implies; dentro un iff
 * nessuno dei due). Allora (exists (var L) A c) diventa (and (in V A)
 * c[V]), e (forall (var L) A c) diventa (implies (in V A) c[V]), con V al
 * posto della lettera L nel corpo. Quella è l'affermazione: da clausify in
 * poi il certificato è un certificato arithmetic (20f) di quell'enunciato.
 *
 * Dopo l'interpretazione, invece di clausify, l'affermazione può venire a
 * parti e per casi (vedi LE PARTI E LE FOGLIE, più sotto), ognuno con la
 * sua refutazione.
 *
 * TEOREMA. Se il certificato è accettato, l'enunciato è falso
 * nell'interpretazione in cui ogni insieme è l'insieme di interi (o di
 * W-uple di interi) della sua voce interpret e ogni simbolo è ciò che dice
 * la sua voce define: quindi non vale per ogni scelta degli insiemi e dei
 * simboli. Se l'enunciato è
 * "non E", come 11 scrive una richiesta di esempio di E, in
 * quell'interpretazione vale E: l'esempio c'è.
 *
 * Perché. Per 20f l'affermazione vale tra gli interi (con le parti, per le
 * ragioni scritte lì). Le chiusure dicono che le voci define danno funzioni
 * ed elementi dei loro insiemi: è un'interpretazione di 11, e in essa il
 * valore di un termine è quello della sua traduzione, un quantificatore su
 * S prova gli elementi di [S] (di W componenti: le W-uple per cui vale C, e
 * la premessa o la congiunzione con C dice proprio questo), e
 * un'uguaglianza (due W-uple sono uguali quando lo sono le componenti),
 * una parte o una relazione applicata valgono quando vale la loro
 * traduzione. Quindi la traduzione dell'enunciato vale
 * esattamente dove vale l'enunciato, e l'affermazione dice che non vale.
 * Sostituire non cattura nulla: le definizioni non hanno quantificatori, né
 * lettere diverse da (var 0) e (var 1), e le lettere dell'enunciato e
 * delle chiusure sono da 1000 in su. Espandere un cases è un'equivalenza:
 * A[cases(C, E, F)] vale se e solo se valgono C e A[E] o valgono non C e
 * A[F]; se lo stesso cases compare più volte nell'atomo, lo si sostituisce
 * ovunque insieme, e vale lo stesso, perché è lo stesso termine. Un
 * testimone rende l'affermazione più forte, mai più debole: V in A e c[V]
 * implicano "esiste x in A con c", e in una posizione positiva una formula
 * più forte al posto di una più debole dà un enunciato più forte; in una
 * negativa lo stesso vale per il forall, che lì si nega. Se vale
 * l'affermazione con i testimoni, vale quella senza. Nel corpo nessun
 * quantificatore rilega L: le lettere dell'enunciato crescono con la
 * profondità, e quelle delle chiusure sono altre.
 */

#define CK_G_LETTER 1000    /* la lettera del quantificatore a profondità k dell'enunciato: 1000 + k */
#define CK_G_CLOSURE 2000   /* quelle degli argomenti di una chiusura */
#define CK_G_WORK 1000000   /* nodi scritti espandendo i cases, al più (per foglia, con le parti) */
#define CK_G_WIDTH 4        /* le componenti di un elemento, al più: interpret S (tuple W C), W <= 4 */
#define CK_G_TUPLE 3000     /* la componente j >= 1 del quantificatore a profondità k: 3000 + 4 k + j */
#define CK_G_CLOSURE_TUPLE 9000  /* la componente j >= 1 dell'argomento i di una chiusura: 9000 + 4 i + j */
#define CK_G_PARTS 128      /* le parti dell'affermazione, al più */
#define CK_G_ATOMS 16       /* gli atomi di una parte, al più */
#define CK_G_LEAVES 512     /* le foglie di una parte, al più */

/* L'interpretazione del certificato in corso, nell'arena: per ogni insieme
 * dichiarato l'insieme di interi (ck_g_set) o, per uno di più componenti,
 * quante (ck_g_width) e la condizione che le lega (ck_g_domain); per ogni
 * simbolo s la definizione di ogni componente j del suo valore,
 * ck_g_define[CK_G_WIDTH s + j]. ck_g_claim è l'affermazione dell'ultimo
 * certificato infinite letto, o della sua ultima foglia, per chi lo scrive
 * (Proof/IndependentChecker.c la mostra a chi cerca l'interpretazione), e
 * ck_g_conjunct[] le sue parti. ck_g_partial lo accende solo
 * Proof/IndependentChecker.c, mai un certificato: una parte con una foglia
 * sola, senza copertura, per chi scrive le foglie una per volta. */
static _Thread_local CkNSet *ck_g_set;
static _Thread_local int *ck_g_width;
static _Thread_local const CkNNode **ck_g_domain;
static _Thread_local const CkNNode **ck_g_define;
static _Thread_local const CkNNode *ck_g_claim;
static _Thread_local int ck_g_bound_sort[CK_G_CLOSURE - CK_G_LETTER];
static _Thread_local int ck_g_tuples, ck_g_partial;
static _Thread_local const CkNNode **ck_g_conjunct;
static _Thread_local int ck_g_conjuncts;
static _Thread_local long ck_g_work;
static _Thread_local int ck_g_witnesses;
static _Thread_local int ck_g_witness_quantifier[CK_N_QUANTIFIERS];
static _Thread_local long long ck_g_witness_value[CK_N_QUANTIFIERS];

static CkNNode *ck_g_make(CkNKind kind, const CkNNode *a, const CkNNode *b) {
    CkNNode *node = ck_n_node(kind);
    node->a = a;
    node->b = b;
    return node;
}

static const CkNNode *ck_g_variable(long long letter) {
    CkNNode *node = ck_n_node(CK_N_VAR);
    node->value = letter;
    return node;
}

/* Le componenti di un elemento dell'insieme sort: 1, o W di (tuple W C);
 * una condizione (bool) ne ha una. */
static int ck_g_width_of(int sort) {
    return sort == CK_BOOL || !ck_g_width ? 1 : ck_g_width[sort];
}

/* La lettera della componente j del quantificatore a profondità depth. */
static long long ck_g_letter(int depth, int j) {
    return j ? CK_G_TUPLE + (long long)CK_G_WIDTH * depth + j : CK_G_LETTER + depth;
}

/* La definizione def con gli argomenti args al posto di (var 0), (var 1).
 * Gli argomenti non si copiano: un argomento usato due volte è lo stesso
 * nodo, e così lo è il suo cases (vedi in testa). */
static const CkNNode *ck_g_substitute(const CkNNode *def, const CkNNode *const *args) {
    if (!def || ck_status != CK_ACCEPTED) return def;
    if (def->kind == CK_N_VAR) return args[def->value];
    CkNNode *copy = ck_n_node(def->kind);
    *copy = *def;
    copy->a = ck_g_substitute(def->a, args);
    copy->b = ck_g_substitute(def->b, args);
    copy->c = ck_g_substitute(def->c, args);
    return copy;
}

/* 1 se def nomina solo (var 0) ... (var arity-1) e non ha quantificatori:
 * arity conta le componenti di tutti gli argomenti. */
static int ck_g_definition_ok(const CkNNode *def, int arity) {
    if (!def) return 1;
    if (def->kind == CK_N_FORALL || def->kind == CK_N_EXISTS) return 0;
    if (def->kind == CK_N_VAR && (def->value < 0 || def->value >= arity)) return 0;
    return ck_g_definition_ok(def->a, arity) && ck_g_definition_ok(def->b, arity) && ck_g_definition_ok(def->c, arity);
}

/* L'insieme di un termine di 11 sotto depth quantificatori. */
static int ck_g_sort_of(const CkNode *t, int depth) {
    if (t->kind == CK_VAR) return ck_g_bound_sort[depth - 1 - t->value];
    return t->kind == CK_APP ? ck_symbols[t->value].result : CK_BOOL;
}

/* La traduzione di un termine di 11 sotto depth quantificatori: le sue
 * componenti in out[0], out[1], ... (una per un insieme di interi). */
static void ck_g_term(const CkNode *t, int depth, const CkNNode **out) {
    for (int j = 0; j < CK_G_WIDTH; j++) out[j] = NULL;
    if (ck_status != CK_ACCEPTED) { out[0] = ck_n_node(CK_N_NUMBER); return; }
    if (t->kind == CK_VAR) {
        int at = depth - 1 - (int)t->value;
        for (int j = 0; j < ck_g_width_of(ck_g_bound_sort[at]); j++) out[j] = ck_g_variable(ck_g_letter(at, j));
        return;
    }
    if (t->kind != CK_APP) { ck_unsupported("20g: un termine che non è un simbolo applicato"); out[0] = ck_n_node(CK_N_NUMBER); return; }
    const CkSymbol *y = &ck_symbols[t->value];
    const CkNNode *args[2 * CK_G_WIDTH] = {NULL};
    int count = 0;
    for (int i = 0; i < y->arity; i++) {
        const CkNNode *part[CK_G_WIDTH];
        ck_g_term(i == 0 ? t->a : t->b, depth, part);
        for (int j = 0; j < ck_g_width_of(y->arg[i]); j++) args[count++] = part[j] ? part[j] : ck_n_node(CK_N_NUMBER);
    }
    for (int j = 0; j < ck_g_width_of(y->result); j++) out[j] = ck_g_substitute(ck_g_define[CK_G_WIDTH * t->value + j], args);
}

/* La traduzione di una condizione di 11 sotto depth quantificatori. */
static const CkNNode *ck_g_condition(const CkNode *c, int depth) {
    static const CkNKind connective[] = {[CK_AND] = CK_N_AND, [CK_OR] = CK_N_OR, [CK_IMPLIES] = CK_N_IMPLIES, [CK_IFF] = CK_N_IFF};
    if (ck_status != CK_ACCEPTED) return ck_n_node(CK_N_NOT);
    switch (c->kind) {
    case CK_TRUE: return ck_g_make(CK_N_EQ, ck_n_node(CK_N_NUMBER), ck_n_node(CK_N_NUMBER));
    case CK_EQ: {
        const CkNNode *left[CK_G_WIDTH], *right[CK_G_WIDTH];
        if (!c->b) {
            if (c->a->kind != CK_APP) break;
            ck_g_term(c->a, depth, left);   /* una parte o una relazione: la sua definizione è una condizione */
            return left[0];
        }
        /* Due elementi sono uguali quando lo sono le loro componenti. */
        ck_g_term(c->a, depth, left);
        ck_g_term(c->b, depth, right);
        const CkNNode *all = NULL;
        for (int j = ck_g_width_of(ck_g_sort_of(c->a, depth)) - 1; j >= 0; j--) {
            const CkNNode *equal = ck_g_make(CK_N_EQ, left[j] ? left[j] : ck_n_node(CK_N_NUMBER), right[j] ? right[j] : ck_n_node(CK_N_NUMBER));
            all = all ? ck_g_make(CK_N_AND, equal, all) : equal;
        }
        return all;
    }
    case CK_NOT: return ck_g_make(CK_N_NOT, ck_g_condition(c->a, depth), NULL);
    case CK_AND: case CK_OR: case CK_IMPLIES: case CK_IFF:
        return ck_g_make(connective[c->kind], ck_g_condition(c->a, depth), ck_g_condition(c->b, depth));
    case CK_FORALL: case CK_EXISTS: {
        if (depth >= CK_G_CLOSURE - CK_G_LETTER) { ck_unsupported("20g: troppi quantificatori uno dentro l'altro"); break; }
        /* Su un insieme di W componenti, W quantificatori sugli interi, con
         * la condizione dell'insieme come premessa (per ogni) o come parte
         * (esiste). */
        int sort = (int)c->value, w = ck_g_width_of(sort);
        ck_g_bound_sort[depth] = sort;
        const CkNNode *body = ck_g_condition(c->a, depth + 1);
        if (w > 1) {
            const CkNNode *component[CK_G_WIDTH];
            for (int j = 0; j < w; j++) component[j] = ck_g_variable(ck_g_letter(depth, j));
            body = ck_g_make(c->kind == CK_FORALL ? CK_N_IMPLIES : CK_N_AND, ck_g_substitute(ck_g_domain[sort], component), body);
        }
        for (int j = w - 1; j >= 0; j--) {
            CkNNode *q = ck_n_node(c->kind == CK_FORALL ? CK_N_FORALL : CK_N_EXISTS);
            q->value = ck_g_letter(depth, j);
            q->set = w > 1 ? (CkNSet){0} : ck_g_set[sort];
            q->a = body;
            body = q;
        }
        return body;
    }
    default: break;
    }
    ck_unsupported("20g: l'enunciato ha parti, applicazioni o equipotenze come oggetti, che qui non si interpretano");
    return ck_n_node(CK_N_NOT);
}

/* Il primo (cases ...) di un'espressione da sinistra, il più esterno, o NULL. */
static const CkNNode *ck_g_first_cases(const CkNNode *t) {
    if (!t) return NULL;
    if (t->kind == CK_N_CASES) return t;
    const CkNNode *found = ck_g_first_cases(t->a);
    return found ? found : ck_g_first_cases(t->b);
}

/* t con il nodo which, ovunque compaia, al posto di by. */
static const CkNNode *ck_g_replace(const CkNNode *t, const CkNNode *which, const CkNNode *by) {
    if (!t || ck_status != CK_ACCEPTED) return t;
    if (t == which) return by;
    if (++ck_g_work > CK_G_WORK) { ck_unsupported("20g: troppi casi da espandere"); return t; }
    CkNNode *copy = ck_n_node(t->kind);
    *copy = *t;
    copy->a = ck_g_replace(t->a, which, by);
    copy->b = ck_g_replace(t->b, which, by);
    copy->c = ck_g_replace(t->c, which, by);
    return copy;
}

/* La condizione n senza cases (vedi in testa). */
static const CkNNode *ck_g_expand(const CkNNode *n) {
    if (!n || ck_status != CK_ACCEPTED) return n;
    switch (n->kind) {
    case CK_N_FORALL: case CK_N_EXISTS: case CK_N_NOT: case CK_N_AND: case CK_N_OR: case CK_N_IMPLIES: case CK_N_IFF: {
        CkNNode *copy = ck_n_node(n->kind);
        *copy = *n;
        copy->a = ck_g_expand(n->a);
        if (n->kind != CK_N_FORALL && n->kind != CK_N_EXISTS && n->kind != CK_N_NOT) copy->b = ck_g_expand(n->b);
        return copy;
    }
    default: {
        const CkNNode *which = ck_g_first_cases(n->a);
        if (!which) which = ck_g_first_cases(n->b);
        if (!which) return n;
        const CkNNode *then = ck_g_replace(n, which, which->a), *otherwise = ck_g_replace(n, which, which->b);
        const CkNNode *both = ck_g_make(CK_N_OR, ck_g_make(CK_N_AND, which->c, then),
                                        ck_g_make(CK_N_AND, ck_g_make(CK_N_NOT, which->c, NULL), otherwise));
        return ck_g_expand(both);
    }
    }
}

/* Il corpo t con il numero value al posto della lettera letter. */
static const CkNNode *ck_g_instance(const CkNNode *t, long long letter, const CkNNode *value) {
    if (!t || ck_status != CK_ACCEPTED) return t;
    if (t->kind == CK_N_VAR) return t->value == letter ? value : t;
    if (++ck_g_work > CK_G_WORK) { ck_unsupported("20g: affermazione troppo grande"); return t; }
    CkNNode *copy = ck_n_node(t->kind);
    *copy = *t;
    copy->a = ck_g_instance(t->a, letter, value);
    copy->b = ck_g_instance(t->b, letter, value);
    copy->c = ck_g_instance(t->c, letter, value);
    return copy;
}

/* La condizione n con i testimoni (vedi in testa), letta con la polarità
 * polarity (1 positiva, -1 negativa, 0 dentro un iff); *count conta i
 * quantificatori incontrati, in ordine di scrittura. */
static const CkNNode *ck_g_witnessed(const CkNNode *n, int polarity, int *count) {
    if (!n || ck_status != CK_ACCEPTED) return n;
    switch (n->kind) {
    case CK_N_FORALL: case CK_N_EXISTS: {
        int number = (*count)++, w = -1;
        for (int i = 0; i < ck_g_witnesses; i++) if (ck_g_witness_quantifier[i] == number) w = i;
        const CkNNode *body = ck_g_witnessed(n->a, polarity, count);
        if (w < 0) {
            CkNNode *copy = ck_n_node(n->kind);
            *copy = *n;
            copy->a = body;
            return copy;
        }
        int exists = n->kind == CK_N_EXISTS;
        if (polarity != (exists ? 1 : -1)) { ck_reject("un testimone per un quantificatore che lì non vale come un esiste"); return n; }
        long long v = ck_g_witness_value[w];
        CkNNode *number_node = ck_n_node(CK_N_NUMBER);
        number_node->value = v < 0 ? -v : v;
        const CkNNode *value = v < 0 ? ck_g_make(CK_N_NEG, number_node, NULL) : number_node;
        CkNNode *in = ck_n_node(CK_N_IN);
        in->a = value;
        in->set = n->set;
        return ck_g_make(exists ? CK_N_AND : CK_N_IMPLIES, in, ck_g_instance(body, n->value, value));
    }
    case CK_N_NOT: return ck_g_make(CK_N_NOT, ck_g_witnessed(n->a, -polarity, count), NULL);
    case CK_N_AND: case CK_N_OR: case CK_N_IMPLIES: case CK_N_IFF: {
        int first = n->kind == CK_N_IMPLIES ? -polarity : n->kind == CK_N_IFF ? 0 : polarity;
        const CkNNode *a = ck_g_witnessed(n->a, first, count);
        return ck_g_make(n->kind, a, ck_g_witnessed(n->b, n->kind == CK_N_IFF ? 0 : polarity, count));
    }
    default: return n;
    }
}

/* L'affermazione del certificato prima di espandere i cases: le chiusure e
 * la negazione dell'enunciato. */
static const CkNNode *ck_g_unexpanded_claim(const CkNode *statement) {
    const CkNNode *claim = ck_g_make(CK_N_NOT, ck_g_condition(statement, 0), NULL);
    for (int s = ck_declared - 1; s >= 0 && ck_status == CK_ACCEPTED; s--) {
        const CkSymbol *y = &ck_symbols[s];
        if (y->result == CK_BOOL) continue;
        int w = ck_g_width_of(y->result);
        const CkNSet *target = &ck_g_set[y->result];
        if (w == 1 && !target->bounded && !target->holes) continue;
        /* Le componenti degli argomenti: la prima dell'argomento i è la
         * lettera 2000 + i, le altre 9000 + 4 i + j. */
        const CkNNode *args[2 * CK_G_WIDTH];
        int first[2] = {0, 0}, count = 0;
        for (int i = 0; i < y->arity; i++) {
            first[i] = count;
            for (int j = 0; j < ck_g_width_of(y->arg[i]); j++)
                args[count++] = ck_g_variable(j ? CK_G_CLOSURE_TUPLE + (long long)CK_G_WIDTH * i + j : CK_G_CLOSURE + i);
        }
        const CkNNode *body;
        if (w == 1) {
            CkNNode *in = ck_n_node(CK_N_IN);
            in->a = ck_g_substitute(ck_g_define[CK_G_WIDTH * s], args);
            in->set = *target;
            body = in;
        } else {
            /* Il valore, componente per componente, soddisfa la condizione dell'insieme. */
            const CkNNode *value[CK_G_WIDTH];
            for (int j = 0; j < w; j++) value[j] = ck_g_substitute(ck_g_define[CK_G_WIDTH * s + j], args);
            body = ck_g_substitute(ck_g_domain[y->result], value);
        }
        for (int i = y->arity - 1; i >= 0; i--) {
            int wi = ck_g_width_of(y->arg[i]);
            if (wi > 1) body = ck_g_make(CK_N_IMPLIES, ck_g_substitute(ck_g_domain[y->arg[i]], args + first[i]), body);
            for (int j = wi - 1; j >= 0; j--) {
                CkNNode *q = ck_n_node(CK_N_FORALL);
                q->value = args[first[i] + j]->value;
                q->set = wi > 1 ? (CkNSet){0} : ck_g_set[y->arg[i]];
                q->a = body;
                body = q;
            }
        }
        claim = ck_g_make(CK_N_AND, body, claim);
    }
    return claim;
}

/* L'affermazione del certificato: le chiusure e la negazione dell'enunciato,
 * con i cases espansi e i testimoni. */
static const CkNNode *ck_g_make_claim(const CkNode *statement) {
    const CkNNode *claim = ck_g_expand(ck_g_unexpanded_claim(statement));
    int count = 0;
    claim = ck_g_witnessed(claim, 1, &count);
    for (int i = 0; i < ck_g_witnesses && ck_status == CK_ACCEPTED; i++)
        if (ck_g_witness_quantifier[i] >= count) ck_reject("un testimone per un quantificatore che l'affermazione non ha");
    return claim;
}

/* 20g. LE PARTI E LE FOGLIE
 *
 * Un'affermazione grande si dimostra a pezzi. Le sue parti sono le sue
 * congiunzioni: (and A B) dà le parti di A e quelle di B; (not (implies A
 * B)) quelle di A e di (not B); (not (or A B)) quelle di (not A) e di (not
 * B); (not (not A)) quelle di A. Ognuna di queste è un'equivalenza, quindi
 * l'affermazione vale se e solo se valgono tutte le parti. Le parti sono
 * quelle dell'affermazione prima di espandere i cases, ed è in una parte,
 * poi, che i cases si espandono.
 *
 * Una parte si dimostra per casi. La sua catena è la successione dei suoi
 * (forall (var L) X ...) e delle (implies P ...) con P senza
 * quantificatori, dall'alto: è "per ogni L ... se P ... allora R". Gli
 * atomi della parte sono condizioni senza quantificatori nelle lettere della
 * catena; una foglia dice di ogni atomo se vale (+), se non vale (-) o se
 * non importa (.), e la sua affermazione è la parte con "se valgono gli
 * atomi come dice la foglia, allora R" al posto di R. Il verificatore prova
 * tutte le scelte del vero e del falso per gli atomi, e ognuna deve essere
 * quella di una foglia. Ogni foglia ha la sua refutazione (20f).
 *
 *     part 3
 *     atom (less (var 1002) (var 3004))
 *     atom (= (var 3004) (var 1002))
 *     leaf +.
 *     clausify forward
 *     step ...
 *     leaf -+
 *     ...
 *     leaf --
 *     ...
 *     part 4
 *     leaf
 *     clausify forward
 *     ...
 *     end
 *
 * Le parti vanno date tutte, in ordine; una parte senza atomi ha una foglia
 * sola, che è la parte stessa. Con le parti non ci sono testimoni.
 *
 * Perché. Si prendano valori delle lettere della catena per cui valgono le
 * premesse della catena: gli atomi hanno lì un valore, la copertura dà una
 * foglia che lo prevede, e quella foglia, che vale (20f), dà R. Quindi vale
 * la parte; valgono tutte, e vale l'affermazione. Il resto è il teorema di
 * 20g: a una parte, come all'affermazione intera, si applica 20f.
 */

/* 1 se la condizione n ha un quantificatore. */
static int ck_g_quantified(const CkNNode *n) {
    if (!n) return 0;
    if (n->kind == CK_N_FORALL || n->kind == CK_N_EXISTS) return 1;
    return ck_g_quantified(n->a) || ck_g_quantified(n->b) || ck_g_quantified(n->c);
}

/* Mette in ck_g_conjunct[] le parti della condizione n (vedi in testa). */
static void ck_g_flatten(const CkNNode *n) {
    if (ck_status != CK_ACCEPTED) return;
    if (n->kind == CK_N_AND) { ck_g_flatten(n->a); ck_g_flatten(n->b); return; }
    if (n->kind == CK_N_NOT && n->a->kind == CK_N_NOT) { ck_g_flatten(n->a->a); return; }
    if (n->kind == CK_N_NOT && n->a->kind == CK_N_IMPLIES) {
        ck_g_flatten(n->a->a);
        ck_g_flatten(ck_g_make(CK_N_NOT, n->a->b, NULL));
        return;
    }
    if (n->kind == CK_N_NOT && n->a->kind == CK_N_OR) {
        ck_g_flatten(ck_g_make(CK_N_NOT, n->a->a, NULL));
        ck_g_flatten(ck_g_make(CK_N_NOT, n->a->b, NULL));
        return;
    }
    if (ck_g_conjuncts == CK_G_PARTS) { ck_unsupported("20g: troppe parti"); return; }
    ck_g_conjunct[ck_g_conjuncts++] = n;
}

/* La parte n con "hyp implica R" al posto di R, il resto della sua catena;
 * mette in letters[] le lettere della catena (al più CK_N_QUANTIFIERS). */
static const CkNNode *ck_g_leaf_claim(const CkNNode *n, const CkNNode *hyp, long long *letters, int *count) {
    if (ck_status != CK_ACCEPTED) return n;
    if (n->kind == CK_N_FORALL || (n->kind == CK_N_IMPLIES && !ck_g_quantified(n->a))) {
        CkNNode *copy = ck_n_node(n->kind);
        *copy = *n;
        if (n->kind == CK_N_FORALL) {
            if (*count == CK_N_QUANTIFIERS) { ck_unsupported("20g: una catena troppo lunga"); return n; }
            letters[(*count)++] = n->value;
            copy->a = ck_g_leaf_claim(n->a, hyp, letters, count);
        } else {
            copy->b = ck_g_leaf_claim(n->b, hyp, letters, count);
        }
        return copy;
    }
    return hyp ? ck_g_make(CK_N_IMPLIES, hyp, n) : n;
}

/* 1 se l'atomo n non ha quantificatori né cases, e nomina solo lettere di letters[]. */
static int ck_g_atom_ok(const CkNNode *n, const long long *letters, int count) {
    if (!n) return 1;
    if (n->kind == CK_N_FORALL || n->kind == CK_N_EXISTS || n->kind == CK_N_CASES) return 0;
    if (n->kind == CK_N_VAR) {
        for (int i = 0; i < count; i++) if (letters[i] == n->value) return 1;
        return 0;
    }
    return ck_g_atom_ok(n->a, letters, count) && ck_g_atom_ok(n->b, letters, count);
}

/* Legge le parti e le foglie di un certificato infinite (vedi in testa),
 * fino a "end" compreso, e ne controlla le refutazioni. law_count: le leggi
 * di 20f che hanno. */
static void ck_g_parts(const CkNode *statement, int law_count) {
    if (ck_g_witnesses) { ck_unsupported("20g: parti e testimoni insieme"); return; }
    ck_g_conjunct = ck_alloc(CK_G_PARTS * sizeof *ck_g_conjunct);
    ck_g_conjuncts = 0;
    if (ck_status != CK_ACCEPTED) return;
    ck_g_flatten(ck_g_unexpanded_claim(statement));
    int expected = 0;
    for (;;) {
        while (isspace((unsigned char)*ck_cursor)) ck_cursor++;
        if (ck_status != CK_ACCEPTED) return;
        if (ck_word("end")) break;
        long long number = -1;
        if (!ck_word("part") || !ck_read_integer(&number)) { ck_reject("certificato scritto male: part K attesa"); return; }
        if (number < 0 || number >= ck_g_conjuncts || (!ck_g_partial && number != expected)) {
            ck_reject("una parte che l'affermazione non ha, o fuori ordine");
            return;
        }
        expected++;
        const CkNNode *part = ck_g_conjunct[number];
        long long letters[CK_N_QUANTIFIERS];
        int count = 0;
        ck_g_leaf_claim(part, NULL, letters, &count);
        /* Gli atomi. */
        const CkNNode *atom[CK_G_ATOMS];
        int atoms = 0;
        for (;;) {
            while (isspace((unsigned char)*ck_cursor)) ck_cursor++;
            if (!ck_word("atom")) break;
            if (atoms == CK_G_ATOMS) { ck_unsupported("20g: troppi atomi in una parte"); return; }
            atom[atoms] = ck_n_condition(0);
            if (ck_status != CK_ACCEPTED) return;
            if (!ck_g_atom_ok(atom[atoms], letters, count)) { ck_reject("un atomo con quantificatori, o con lettere che la catena della parte non lega"); return; }
            atoms++;
        }
        /* Le foglie: per ognuna i bit degli atomi che decide (care) e il loro valore (value). */
        unsigned care[CK_G_LEAVES], value[CK_G_LEAVES];
        int leaves = 0;
        for (;;) {
            while (isspace((unsigned char)*ck_cursor)) ck_cursor++;
            if (ck_status != CK_ACCEPTED) return;
            if (!ck_word("leaf")) break;
            if (leaves == CK_G_LEAVES) { ck_unsupported("20g: troppe foglie in una parte"); return; }
            if (ck_g_partial && leaves) { ck_reject("per chi scrive le foglie una per volta, una foglia sola"); return; }
            ck_skip();
            const CkNNode *hyp = NULL;
            care[leaves] = value[leaves] = 0;
            int i = 0;
            for (; *ck_cursor == '+' || *ck_cursor == '-' || *ck_cursor == '.'; ck_cursor++, i++) {
                if (i == atoms) break;
                if (*ck_cursor == '.') continue;
                care[leaves] |= 1u << i;
                const CkNNode *literal = atom[i];
                if (*ck_cursor == '+') value[leaves] |= 1u << i;
                else literal = ck_g_make(CK_N_NOT, literal, NULL);
                hyp = hyp ? ck_g_make(CK_N_AND, hyp, literal) : literal;
            }
            ck_skip();
            if (i != atoms || (*ck_cursor && *ck_cursor != '\n')) { ck_reject("una foglia con un segno per atomo: + - o ."); return; }
            /* La refutazione della foglia, con la memoria che prende resa dopo. */
            size_t mark = ck_used;
            ck_g_work = 0;
            ck_r_clear();
            ck_a_active = 0;
            ck_g_claim = ck_g_expand(ck_g_leaf_claim(part, hyp, letters, &(int){0}));
            ck_a_block(ck_g_claim, law_count, 1);
            ck_a_active = 0;
            if (ck_status != CK_ACCEPTED) return;
            leaves++;
            if (ck_g_partial) continue;
            if (!ck_a_refuted()) { ck_reject("la refutazione di una foglia non arriva alla clausola vuota"); return; }
            ck_used = mark;
            ck_g_claim = NULL;
        }
        if (!leaves) { ck_reject("una parte senza foglie"); return; }
        if (ck_g_partial) continue;
        /* La copertura: ogni scelta del vero e del falso per gli atomi è di una foglia. */
        for (unsigned choice = 0; choice < 1u << atoms; choice++) {
            int covered = 0;
            for (int k = 0; k < leaves && !covered; k++) covered = (choice & care[k]) == value[k];
            if (!covered) { ck_reject("le foglie di una parte non coprono tutti i casi dei suoi atomi"); return; }
        }
    }
    if (!ck_g_partial && expected != ck_g_conjuncts) ck_reject("mancano parti dell'affermazione");
}

/* Legge un certificato infinite, dopo la sua intestazione, fino a "end"
 * compreso: gli insiemi, i simboli, l'enunciato e l'interpretazione, poi
 * l'affermazione va a ck_a_steps() (20f), o le sue parti a ck_g_parts(). */
static void ck_g_read(void) {
    const CkNode *statement = NULL;
    int interpreted = 0, defined = 0, used = 0, parts = 0;
    ck_sort_count = ck_symbol_count = ck_declared = ck_bound_count = 0;
    ck_n_quantifiers = ck_n_bound = 0;
    ck_a_active = ck_g_cases = 0;
    ck_n_kind = CK_N_INT;
    ck_g_claim = NULL;
    ck_g_work = 0;
    ck_g_witnesses = 0;
    ck_g_width = NULL;
    ck_g_domain = NULL;
    ck_g_tuples = 0;
    ck_g_conjuncts = 0;
    for (;;) {
        const char *name;
        while (isspace((unsigned char)*ck_cursor)) ck_cursor++;
        if (ck_status != CK_ACCEPTED) return;
        const char *at = ck_cursor;
        if (ck_word("clausify")) { ck_cursor = at; break; }
        if (statement && ck_word("part")) { ck_cursor = at; parts = 1; break; }
        if (!statement && ck_word("sort")) {
            if (!ck_sorts_reserve((size_t)ck_sort_count + 1)) return;
            if (!ck_name(&name) || ck_sort_of(name) >= 0) { ck_reject("certificato scritto male: sort senza nome, o due volte"); return; }
            ck_skip();
            if (*ck_cursor && *ck_cursor != '\n') { ck_unsupported("20g interpreta solo insiemi qualsiasi"); return; }
            ck_sorts[ck_sort_count++] = (CkSort){.name = name, .size = (size_t)-1, .kind = 0, .base = -1, .target = -1, .symbol = -1};
        } else if (!statement && ck_word("symbol")) {
            int sort[3], count = 0;
            if (!ck_symbols_reserve((size_t)ck_symbol_count + 1)) return;
            CkSymbol *y = &ck_symbols[ck_symbol_count];
            memset(y, 0, sizeof *y);
            if (!ck_name(&y->name) || ck_symbol_of(y->name) >= 0) { ck_reject("certificato scritto male: symbol senza nome, o due volte"); return; }
            for (ck_skip(); *ck_cursor && *ck_cursor != '\n'; ck_skip()) {
                if (count == 3 || !ck_name(&name)) { ck_reject("certificato scritto male: symbol con troppi insiemi"); return; }
                sort[count++] = strcmp(name, "bool") == 0 ? CK_BOOL : ck_sort_of(name);
            }
            if (count == 0) { ck_reject("certificato scritto male: symbol senza insiemi"); return; }
            y->arity = count - 1;
            y->result = sort[count - 1];
            for (int i = 0; i < count; i++) {
                if (sort[i] < 0 || (sort[i] == CK_BOOL && i < y->arity)) { ck_reject("certificato scritto male: symbol con un insieme non dichiarato"); return; }
                if (i < y->arity) y->arg[i] = sort[i];
            }
            ck_symbol_count++;
        } else if (!statement && ck_word("statement")) {
            statement = ck_read_condition();
            ck_declared = ck_symbol_count;
            ck_g_set = ck_alloc((size_t)(ck_sort_count ? ck_sort_count : 1) * sizeof *ck_g_set);
            ck_g_width = ck_alloc((size_t)(ck_sort_count ? ck_sort_count : 1) * sizeof *ck_g_width);
            ck_g_domain = ck_alloc((size_t)(ck_sort_count ? ck_sort_count : 1) * sizeof *ck_g_domain);
            ck_g_define = ck_alloc((size_t)(ck_declared ? ck_declared : 1) * CK_G_WIDTH * sizeof *ck_g_define);
            if (ck_status != CK_ACCEPTED) return;
            for (int i = 0; i < ck_sort_count; i++) { ck_g_set[i] = (CkNSet){0}; ck_g_width[i] = 1; ck_g_domain[i] = NULL; }
            for (int i = 0; i < ck_declared * CK_G_WIDTH; i++) ck_g_define[i] = NULL;
        } else if (statement && ck_word("interpret")) {
            int s = ck_name(&name) ? ck_sort_of(name) : -1;
            if (s < 0 || (interpreted >> s & 1)) { ck_reject("interpret di un insieme non dichiarato, o due volte"); return; }
            if (s >= (int)(sizeof(int) * CHAR_BIT) - 1) { ck_unsupported("20g: troppi insiemi"); return; }
            ck_skip();
            if (strncmp(ck_cursor, "(tuple", 6) == 0 && isspace((unsigned char)ck_cursor[6])) {
                /* Un insieme di W componenti, gli interi (var 0) ... (var W-1) con la condizione C. */
                long long w = 0;
                ck_cursor += 6;
                if (!ck_read_integer(&w) || w < 2 || w > CK_G_WIDTH) { ck_reject("interpret S (tuple W C): W va da 2 a 4"); return; }
                if (used >> s & 1) { ck_reject("un insieme di più componenti interpretato dopo una define che lo usa"); return; }
                const CkNNode *domain = ck_n_condition(0);
                ck_n_expect(')');
                if (ck_status != CK_ACCEPTED) return;
                if (!ck_g_definition_ok(domain, (int)w)) { ck_reject("la condizione di un insieme di più componenti nomina altre lettere, o ha quantificatori"); return; }
                ck_g_width[s] = (int)w;
                ck_g_domain[s] = domain;
                ck_g_tuples = 1;
            } else {
                ck_g_set[s] = ck_n_set();
            }
            interpreted |= 1 << s;
        } else if (statement && ck_word("define")) {
            int s = ck_name(&name) ? ck_symbol_of(name) : -1;
            if (s < 0 || ck_g_define[CK_G_WIDTH * s]) { ck_reject("define di un simbolo non dichiarato, o due volte"); return; }
            /* Una definizione per componente del valore, nelle componenti degli argomenti messe in fila. */
            const CkSymbol *y = &ck_symbols[s];
            int count = 0;
            for (int i = 0; i < y->arity; i++) { count += ck_g_width_of(y->arg[i]); used |= 1 << y->arg[i]; }
            if (y->result != CK_BOOL) used |= 1 << y->result;
            ck_g_cases = 1;
            for (int j = 0; j < ck_g_width_of(y->result) && ck_status == CK_ACCEPTED; j++) {
                const CkNNode *def = y->result == CK_BOOL ? ck_n_condition(0) : ck_n_term(0);
                if (ck_status == CK_ACCEPTED && !ck_g_definition_ok(def, count)) {
                    ck_reject("una definizione nomina lettere che non sono i suoi argomenti, o ha quantificatori");
                }
                ck_g_define[CK_G_WIDTH * s + j] = def;
            }
            ck_g_cases = 0;
            if (ck_status != CK_ACCEPTED) return;
            defined++;
        } else if (statement && ck_word("witness")) {
            long long which = -1, value = 0;
            if (!ck_read_integer(&which) || which < 0 || which >= INT_MAX || !ck_read_integer(&value)) { ck_reject("certificato scritto male: witness K V"); return; }
            for (int i = 0; i < ck_g_witnesses; i++)
                if (ck_g_witness_quantifier[i] == which) { ck_reject("due testimoni per lo stesso quantificatore"); return; }
            if (ck_g_witnesses == CK_N_QUANTIFIERS) { ck_unsupported("20g: troppi testimoni"); return; }
            ck_g_witness_quantifier[ck_g_witnesses] = (int)which;
            ck_g_witness_value[ck_g_witnesses++] = value;
        } else {
            ck_reject("certificato scritto male: voce sconosciuta o fuori posto, o \"end\" mancante");
            return;
        }
    }
    if (!statement) { ck_reject("certificato incompleto: manca l'enunciato"); return; }
    if (interpreted != (int)((1u << ck_sort_count) - 1) || defined != ck_declared) {
        ck_reject("certificato incompleto: un insieme senza interpret o un simbolo senza define");
        return;
    }
    int law_count = ck_g_tuples ? CK_A_LAWS : CK_A_BASE_LAWS;
    if (parts) { ck_g_parts(statement, law_count); return; }
    ck_g_claim = ck_g_make_claim(statement);
    ck_a_block(ck_g_claim, law_count, 0);
}

/* Controlla un certificato infinite, dopo la sua intestazione. */
static void ck_check_infinite(void) {
    ck_g_read();
    ck_a_active = 0;
    if (ck_status != CK_ACCEPTED) return;
    if (!ck_a_refuted()) ck_reject("la refutazione non termina con la clausola vuota");
}

/* =============================================================================
 * 21. STIMABILITÀ, VARIANZA MINIMA, RISCHIO E CONFIDENZA
 * =============================================================================
 *
 * Per X binomiale, E[T(X)] è una somma di termini T(k) C(n,k)p^k(1-p)^(n-k),
 * quindi un polinomio di grado al più n. Viceversa C(X,j)/C(n,j) ha media
 * p^j per j<=n: contando i sottoinsiemi di j prove tutte riuscite, ogni
 * sottoinsieme contribuisce con probabilità p^j. Per linearità si ottengono
 * tutti i polinomi di grado al più n. Due polinomi uguali sull'intervallo
 * aperto sono identici: una funzione razionale A/B vi coincide con un
 * polinomio esattamente quando B divide A, purché il bersaglio sia definito.
 */

/* Verifica che il divisore sia ovunque non nullo in (0,1). Si eliminano
 * tutti i fattori degli estremi perché il conteggio di Sturm qui richiede
 * estremi che non siano radici. Una radice interna, anche doppia, conta. */
static int ck_nonzero_on_unit_interval(CkPoly divisor) {
    CkUni p, q;
    ck_uni_of(divisor, &p);
    if (p.degree < 0) return 0;
    for (int i = 0; i <= 1; i++) {
        CkNum endpoint = ck_num_int(i);
        CkUni factor = {.degree = 1, .c = {ck_num_int(-i), ck_num_int(1)}};
        while (p.degree > 0 && ck_status == CK_ACCEPTED && !ck_uni_at(&p, endpoint).num) {
            ck_uni_divide(&p, &factor, &q);
            p = q;
        }
    }
    CkNum zero = ck_num_int(0), one = ck_num_int(1);
    return ck_status == CK_ACCEPTED && (p.degree == 0 || !ck_roots(&p, &zero, &one));
}

/* Legge il parametro libero della famiglia, disabilitando l'indeterminata
 * dei segni alterni delle induzioni: qui p^2 non si riduce a 1. */
static void ck_sampling_parameter(void) {
    ck_sign_var = -1;
    ck_next_line();
    if (!ck_word("parameter")) { ck_reject("manca il parametro statistico"); return; }
    ck_skip();
    if (!isalpha((unsigned char)*ck_cursor)) { ck_reject("parametro statistico non valido"); return; }
    ck_x = *ck_cursor++;
}

/* Legge un bersaglio o una massa, controlla il suo dominio originale e
 * divide i polinomi. Per le masse questo linguaggio verifica positività
 * stretta in (0,1): senza radici il segno è quello nel punto medio. */
static void ck_sampling_division(CkUni *quotient, CkUni *remainder, int mass) {
    const CkNode *target = ck_read();
    if (ck_status != CK_ACCEPTED) return;
    if (!ck_expression_ok(target, 0)) { ck_unsupported("serve una funzione razionale univariata"); return; }
    ck_abs_count = ck_seen_count = ck_nowhere = 0;
    ck_collect_abs(target);
    if (ck_abs_count) { ck_unsupported("valore assoluto nella funzione razionale"); return; }
    CkRat value = ck_fraction(target, 0);
    if (ck_nowhere) { ck_reject("funzione non definita"); return; }
    for (int i = 0; i < ck_seen_count && ck_status == CK_ACCEPTED; i++)
        if (!ck_nonzero_on_unit_interval(ck_seen[i])) { ck_reject("funzione non definita su tutto (0,1)"); return; }
    CkUni den;
    ck_uni_of(value.num, remainder);
    ck_uni_of(value.den, &den);
    if (ck_status != CK_ACCEPTED) return;
    if (den.degree < 0) { ck_reject("denominatore nullo"); return; }
    if (mass) {
        if (!ck_nonzero_on_unit_interval(value.num)) { ck_unsupported("serve una massa strettamente positiva nell'intervallo"); return; }
        CkNum half = ck_num_make(1, 2);
        if (ck_num_sign(ck_uni_at(remainder, half)) != ck_num_sign(ck_uni_at(&den, half))) {
            ck_reject("massa di probabilità negativa"); return;
        }
    }
    ck_uni_divide(remainder, &den, quotient);
}

/* Confronta la minima numerosità dichiarata (-1: nessuna) con il grado
 * del quoziente esatto, controllando tutti i divisori dell'albero originale. */
static void ck_check_binomial(void) {
    ck_sampling_parameter();
    ck_next_line();
    if (!ck_word("target")) { ck_reject("manca il bersaglio"); return; }
    CkUni num, quotient;
    ck_sampling_division(&quotient, &num, 0);
    if (ck_status != CK_ACCEPTED) return;
    int minimum = num.degree >= 0 ? -1 : quotient.degree > 1 ? quotient.degree : 1;
    ck_next_line();
    if (!ck_word("minimum") || ck_m_integer() != minimum) { ck_reject("numerosità minima errata"); return; }
    ck_next_line();
    if (!ck_word("end")) ck_reject("manca la fine del certificato binomiale");
}

/* 21b. UNA LEGGE SU UN NUMERO FINITO DI ESITI
 *
 * A ha per colonne i coefficienti delle masse. Il vettore dello stimatore
 * t è non distorto per b se At=b, perché sono uguali tutti i coefficienti.
 * Ogni concorrente è t+z con Az=0. Per ogni p, la varianza lungo t+c z è
 * minima in c=0 se e solo se E_p[t z]=0: il termine lineare è 2c E_p[t z],
 * quello quadratico è c^2 E_p[z^2]>=0. Quindi la varianza è minima per
 * tutti i p se e solo se A diag(t) annulla tutto il nucleo di A.
 *
 * Per l'esistenza il testimone D mostra A diag(t)=DA. Per l'impossibilità
 * bastano alcune direzioni V di media nulla e una combinazione impossibile
 * fra le equazioni At=b e A diag(V_j)t=0. Nessuna eliminazione o ricerca
 * viene condivisa con il motore.
 */

/* Legge una coppia numeratore-denominatore di un testimone statistico. */
static CkNum ck_sampling_number(void) {
    long long a = ck_m_integer();
    long long b = ck_m_integer();
    if (b <= 0) { ck_reject("denominatore del testimone non positivo"); return ck_num_int(0); }
    return ck_num_make(a, b);
}

/* Legge una matrice di dimensioni già decise dall'enunciato; ogni entrata
 * è scritta come due interi con denominatore positivo. */
static CkMatrix ck_sampling_matrix(const char *label, int rows, int cols) {
    ck_next_line();
    if (!ck_word(label)) { ck_reject("manca una matrice del testimone statistico"); return (CkMatrix){0}; }
    CkMatrix m = ck_m_new(rows, cols);
    for (int i = 0; i < m.rows * m.cols && ck_status == CK_ACCEPTED; i++) m.at[i] = ck_sampling_number();
    return m;
}

/* Ricontrolla i valori proposti e l'annullamento del nucleo attraverso
 * un'identità tra matrici con lo stesso numero di righe di A. */
static void ck_sampling_optimal(CkMatrix a, CkMatrix b) {
    CkMatrix t = ck_sampling_matrix("values", a.cols, 1);
    CkMatrix d = ck_sampling_matrix("multipliers", a.rows, a.rows);
    if (ck_status != CK_ACCEPTED) return;
    if (!ck_m_same(ck_m_mul(a, t), b)) { ck_reject("stimatore distorto per il bersaglio"); return; }
    CkMatrix da = ck_m_mul(d, a);
    for (int j = 0; j < a.rows && ck_status == CK_ACCEPTED; j++)
        for (int i = 0; i < a.cols; i++)
            if (!ck_num_same(*ck_m_at(da, j, i), ck_num_mul(*ck_m_at(a, j, i), t.at[i]))) {
                ck_reject("il testimone non prova la varianza minima"); return;
            }
}

/* Verifica le direzioni di media nulla e la combinazione delle equazioni.
 * La parte sinistra deve annullarsi per ogni colonna e la destra no. */
static void ck_sampling_impossible(CkMatrix a, CkMatrix b) {
    long long k = ck_m_integer();
    if (k < 0 || k > a.cols) { ck_reject("numero delle direzioni non valido"); return; }
    CkMatrix v = {0};
    if (k) {
        v = ck_sampling_matrix("directions", a.cols, (int)k);
        if (ck_status != CK_ACCEPTED) return;
        CkMatrix av = ck_m_mul(a, v);
        for (int i = 0; i < av.rows * av.cols; i++) if (av.at[i].num) { ck_reject("direzione con media non nulla"); return; }
    }
    CkMatrix y = ck_sampling_matrix("combination", 1, (int)(1 + k) * a.rows);
    if (ck_status != CK_ACCEPTED) return;
    CkNum rhs = ck_num_int(0);
    for (int r = 0; r < a.rows; r++) rhs = ck_num_add(rhs, ck_num_mul(y.at[r], b.at[r]));
    if (!rhs.num) { ck_reject("la combinazione ha termine noto nullo"); return; }
    for (int i = 0; i < a.cols && ck_status == CK_ACCEPTED; i++) {
        CkNum lhs = ck_num_int(0);
        for (int r = 0; r < a.rows; r++) {
            CkNum weight = y.at[r];
            for (int j = 0; j < k; j++)
                weight = ck_num_add(weight, ck_num_mul(y.at[(j + 1) * a.rows + r], *ck_m_at(v, i, j)));
            lhs = ck_num_add(lhs, ck_num_mul(weight, *ck_m_at(a, r, i)));
        }
        if (lhs.num) { ck_reject("la combinazione non annulla tutte le colonne"); return; }
    }
}

/* Rilegge legge e bersaglio. Solo dopo positività, dominio e normalizzazione
 * può accettare un testimone di ottimalità o impossibilità. */
static void ck_check_finite_estimation(void) {
    CkUni polynomials[17], rest;
    ck_m_work = 0;
    ck_sampling_parameter();
    ck_next_line();
    if (!ck_word("masses")) { ck_reject("mancano le masse"); return; }
    long long n = ck_m_integer();
    if (n < 1 || n > 16) { ck_unsupported("numero di esiti fuori limite"); return; }
    int degree = 0;
    for (int i = 0; i <= n; i++) {
        ck_next_line();
        if (!ck_word(i < n ? "mass" : "target")) { ck_reject("manca una massa o il bersaglio"); return; }
        ck_sampling_division(&polynomials[i], &rest, i < n);
        if (ck_status != CK_ACCEPTED) return;
        if (i < n && rest.degree >= 0) { ck_unsupported("massa non polinomiale"); return; }
        if (polynomials[i].degree > degree) degree = polynomials[i].degree;
    }
    CkMatrix a = ck_m_new(degree + 1, n), b = ck_m_new(degree + 1, 1);
    if (ck_status != CK_ACCEPTED) return;
    for (int j = 0; j <= degree; j++) {
        CkNum sum = ck_num_int(0);
        for (int i = 0; i <= n; i++) {
            CkNum c = j <= polynomials[i].degree ? polynomials[i].c[j] : ck_num_int(0);
            if (i < n) { *ck_m_at(a, j, i) = c; sum = ck_num_add(sum, c); }
            else b.at[j] = c;
        }
        if (!ck_num_same(sum, ck_num_int(j == 0))) { ck_reject("le masse non sommano a uno"); return; }
    }
    ck_next_line();
    if (rest.degree >= 0) {
        if (!ck_word("nonpolynomial")) { ck_reject("il bersaglio non è un polinomio"); return; }
    } else if (ck_word("optimal")) ck_sampling_optimal(a, b);
    else if (ck_word("impossible")) ck_sampling_impossible(a, b);
    else { ck_reject("manca il verdetto di stima"); return; }
    ck_next_line();
    if (!ck_word("end")) ck_reject("manca la fine del certificato di stima");
}

/* 21c. RISCHIO DI TRASLAZIONE E QUANTILI
 *
 * Una rappresentazione con W>0, 0<q<1 e probabilità w_j di somma uno,
 *   L(u)=c+W sum_j w_j (|u-k_j|+(1-2q)(u-k_j)),
 * dà, per un'osservazione Y di ripartizione F e a<b,
 *   E[L(b-Y)-L(a-Y)]=2W int_a^b (G(s)-q) ds, G(s)=sum_j w_j F(s-k_j).
 * Infatti la differenza di due parti positive è l'integrale di un indicatore
 * limitato; lo scambio dei due integrali è lecito anche se il rischio è
 * infinito. Dal segno dell'integrando segue l'ordine sui due lati dei
 * quantili. Con primo momento finito i minimi sono tutti e soli i quantili:
 * se G(a)<q, per continuità destra il rischio diminuisce andando a destra;
 * se G(a-)>q diminuisce andando a sinistra. Condizionando sui dati vale per
 * la legge a posteriori; l'inversa generalizzata dà un'azione misurabile
 * che minimizza anche il rischio integrato. Il certificato controlla la
 * rappresentazione della perdita originale, su tutti i reali.
 */

/* Registrazione di tutte le possibili rotture di linearità: fino a count
 * ascisse razionali distinte, dai valori assoluti letti e dalla miscela.
 * Non occorre ordinarle perché si controlla l'identità in ognuna. */
typedef struct {
    int count;
    CkNum at[64];
} CkLossBreaks;

/* Aggiunge un punto se nuovo; una capienza insufficiente non è una prova. */
static void ck_loss_break(CkLossBreaks *points, CkNum x) {
    for (int i = 0; i < points->count; i++) if (ck_num_same(points->at[i], x)) return;
    if (points->count == (int)(sizeof points->at / sizeof *points->at)) { ck_unsupported("troppi nodi della perdita"); return; }
    points->at[points->count++] = x;
}

/* Giustifica che ogni intervallo fra nodi è affine. Ritorna 0 per una
 * costante, 1 per un termine che può dipendere da u. In |h|, h deve
 * essere affine globale e il suo zero si ritrova con h(0) e h(1).
 * Moltiplicazioni e divisioni conservano l'affinità solo per scalari. */
static int ck_loss_partition(const CkNode *node, CkLossBreaks *points, int inside_abs) {
    if (ck_status != CK_ACCEPTED || node->kind == CK_NUMBER) return 0;
    if (node->kind == CK_LETTER) {
        if (node->name != 'u') ck_reject("variabile estranea alla perdita");
        return 1;
    }
    if (node->kind == CK_NEG) return ck_loss_partition(node->a, points, inside_abs);
    if (node->kind == CK_ABS) {
        if (inside_abs) { ck_unsupported("valori assoluti annidati nella perdita"); return 0; }
        int variable = ck_loss_partition(node->a, points, 1), defined = 1;
        if (!variable || ck_status != CK_ACCEPTED) return variable;
        CkNum c = ck_value_at(node->a, ck_num_int(0), &defined);
        CkNum d = ck_num_add(ck_value_at(node->a, ck_num_int(1), &defined), ck_num_neg(c));
        if (!defined) ck_reject("retta della perdita non definita");
        else if (d.num) ck_loss_break(points, ck_num_mul(ck_num_neg(c), ck_num_inv(d)));
        return variable;
    }
    if (node->kind != CK_ADD && node->kind != CK_SUB && node->kind != CK_MUL && node->kind != CK_DIV) {
        ck_unsupported("operazione non affine nella perdita"); return 0;
    }
    int left = ck_loss_partition(node->a, points, inside_abs);
    int right = ck_loss_partition(node->b, points, inside_abs);
    if ((node->kind == CK_MUL && left && right) || (node->kind == CK_DIV && right))
        ck_unsupported("prodotto o quoziente non affine nella perdita");
    return left || right;
}

/* Trova un punto in ciascuna semiretta esterna ai nodi. Senza nodi
 * bastano due punti distinti per identificare un'unica funzione affine. */
static void ck_loss_outer_points(const CkLossBreaks *points, CkNum *left, CkNum *right) {
    CkNum low=points->count ? points->at[0] : ck_num_int(0), high=low;
    for (int i=1; i<points->count; i++) {
        if (ck_num_cmp(points->at[i],low)<0) low=points->at[i];
        if (ck_num_cmp(points->at[i],high)>0) high=points->at[i];
    }
    *left=ck_num_add(low,ck_num_int(-1));
    *right=ck_num_add(high,ck_num_int(1));
}

/* Rilegge il certificato e valuta i due membri ai nodi e in un punto su
 * ciascuna semiretta esterna. Ogni tratto ha così due punti distinti:
 * due funzioni affini che vi coincidono coincidono su tutto il tratto. */
static void ck_check_quantile_risk(void) {
    ck_next_line();
    if (!ck_word("order") && !ck_word("bayes")) { ck_reject("manca il tipo di rischio"); return; }
    ck_next_line();
    if (!ck_word("loss")) { ck_reject("manca la perdita"); return; }
    const CkNode *loss = ck_read();
    CkLossBreaks points = {0};
    ck_loss_partition(loss, &points, 0);
    if (ck_status != CK_ACCEPTED) return;
    ck_next_line();
    if (!ck_word("level")) { ck_reject("manca il livello del quantile"); return; }
    CkNum level = ck_sampling_number(), one = ck_num_int(1);
    ck_next_line();
    if (!ck_word("scale")) { ck_reject("manca la scala della perdita"); return; }
    CkNum scale = ck_sampling_number();
    ck_next_line();
    if (!ck_word("offset")) { ck_reject("manca la costante della perdita"); return; }
    CkNum offset = ck_sampling_number();
    if (level.num <= 0 || ck_num_cmp(level, one) >= 0 || scale.num <= 0) { ck_reject("livello o scala del rischio errati"); return; }
    ck_next_line();
    if (!ck_word("mixture")) { ck_reject("manca la miscela di ripartizioni"); return; }
    long long count = ck_m_integer();
    CkNum knot[32], weight[32], sum = ck_num_int(0);
    if (count < 1 || count > (long long)(sizeof knot / sizeof *knot)) { ck_unsupported("dimensione della miscela fuori limite"); return; }
    for (int j = 0; j < count && ck_status == CK_ACCEPTED; j++) {
        ck_next_line();
        if (!ck_word("atom")) { ck_reject("manca un punto della miscela"); return; }
        knot[j] = ck_sampling_number();
        weight[j] = ck_sampling_number();
        if (weight[j].num <= 0) { ck_reject("peso di miscela non positivo"); return; }
        ck_loss_break(&points, knot[j]);
        sum = ck_num_add(sum, weight[j]);
    }
    if (ck_status != CK_ACCEPTED) return;
    if (!ck_num_same(sum, one)) { ck_reject("la miscela non ha massa uno"); return; }

    CkNum left,right,tilt = ck_num_add(one, ck_num_mul(ck_num_int(-2), level));
    ck_loss_outer_points(&points,&left,&right);
    for (int i = -2; i < points.count && ck_status == CK_ACCEPTED; i++) {
        CkNum u = i == -2 ? left : i == -1 ? right : points.at[i];
        CkNum value = offset;
        for (int j = 0; j < count; j++) {
            CkNum v = ck_num_add(u, ck_num_neg(knot[j]));
            CkNum term = ck_num_add(v.num < 0 ? ck_num_neg(v) : v, ck_num_mul(tilt, v));
            value = ck_num_add(value, ck_num_mul(scale, ck_num_mul(weight[j], term)));
        }
        int defined = 1;
        CkNum original = ck_value_at(loss, u, &defined);
        if (!defined || !ck_num_same(original, value)) { ck_reject("la miscela non ricostruisce la perdita"); return; }
    }
    ck_next_line();
    if (!ck_word("end")) ck_reject("manca la fine del certificato sul rischio");
}

/* 21d. Per n prove iid di Bernoulli, dato il totale t ogni disposizione di
 * t successi ha la stessa probabilità. Su m posizioni il conteggio j ha
 * dunque peso C(m,j) C(n-m,t-j)/C(n,t), con C(a,b)=0 fuori da 0<=b<=a.
 * Il valore dell'indicatore condizionato al totale è non distorto, e la
 * varianza condizionata mostra che il condizionamento non aumenta la varianza.
 * Il totale è completo: dividendo una sua attesa nulla per (1-p)^n si
 * ottiene un polinomio in p/(1-p), nullo su tutti i positivi. Si annullano
 * tutti i coefficienti, quindi due stime non distorte basate su t coincidono.
 * Per p^r si contano i sottoinsiemi di r prove tutte riuscite. Fuori da
 * 0<=r<=n nessun polinomio di grado al più n può valere p^r su (0,1).
 *
 * Il certificato porta l'espressione dei pesi, l'evento originale e quello
 * scritto sotto il segno di somma. Le dimensioni sono intere, n>=1 e, per
 * gli eventi sui blocchi, 0<=m<=n. Indice j e totale osservato t sono legati. */

/* Controlla che l'espressione sia un polinomio intero senza poli né
 * catture degli indici. A e B possono comparire soltanto nell'evento. */
static int ck_block_polynomial(const CkNode *x, int counts) {
    if (!x) return 0;
    switch (x->kind) {
    case CK_NUMBER: return 1;
    case CK_LETTER:
        return (x->name >= 'a' && x->name <= 'z' && !strchr("pjt", x->name)) ||
               (counts && (x->name == 'A' || x->name == 'B'));
    case CK_NEG: return ck_block_polynomial(x->a, counts);
    case CK_ADD: case CK_SUB: case CK_MUL:
        return ck_block_polynomial(x->a, counts) && ck_block_polynomial(x->b, counts);
    case CK_POW:
        return ck_block_polynomial(x->a, counts) && x->b->kind == CK_NUMBER && x->b->value >= 0;
    default: return 0;
    }
}

/* Controlla una sostituzione simultanea su espressioni senza leganti.
 * Ogni lettera di names deve diventare l'albero nella stessa posizione di
 * values; tutte le altre operazioni ed entrambe le parti di ogni confronto
 * devono restare identiche. Il chiamante ha già escluso catture di nomi. */
static int ck_instantiated(const CkNode *before, const CkNode *after, const char *names, const CkNode *const *values) {
    if (!before || !after) return before == after;
    if (before->kind == CK_LETTER) {
        const char *slot = strchr(names, before->name);
        if (slot) return ck_same(after, values[slot - names]);
    }
    return before->kind == after->kind && before->name == after->name && before->value == after->value &&
           ck_instantiated(before->a, after->a, names, values) && ck_instantiated(before->b, after->b, names, values) &&
           ck_instantiated(before->c, after->c, names, values);
}

/* Riconosce un nodo binario col tipo e gli operandi prescritti. */
static int ck_node_has_operands(const CkNode *x, CkKind kind, const CkNode *left, const CkNode *right) {
    return x && x->kind == kind && ck_same(x->a, left) && ck_same(x->b, right);
}

/* Verifica il rapporto di coefficienti binomiali consegnato, e nel caso di
 * una somma anche gli estremi e la sostituzione nell'evento. Per un evento
 * A=k si può conservare il solo termine di indice k, indipendente dai dati. */
static void ck_check_bernoulli_blocks(void) {
    const CkNode t = {.kind=CK_LETTER, .name='t'}, j = {.kind=CK_LETTER, .name='j'};
    const CkNode *n = ck_read_voice("population");
    if (!ck_block_polynomial(n, 0)) { ck_reject("numerosità non intera o dipendente dai conteggi"); return; }
    ck_next_line();
    if (ck_word("power")) {
        const CkNode *r = ck_read(), *value = ck_read_voice("weight");
        if (!ck_block_polynomial(r, 0) || !value || value->kind != CK_DIV ||
            !ck_node_has_operands(value->a, CK_BINOM, &t, r) || !ck_node_has_operands(value->b, CK_BINOM, n, r)) {
            ck_reject("rapporto errato per la potenza della probabilità"); return;
        }
    } else {
        const CkNode *m = ck_read_voice("block"), *event = ck_read_voice("event");
        if (!ck_block_polynomial(m, 0) || !event ||
            (event->kind != CK_EQ && event->kind != CK_NEQ && event->kind != CK_LESS && event->kind != CK_LESS_EQ) ||
            !ck_block_polynomial(event->a, 1) || !ck_block_polynomial(event->b, 1)) {
            ck_reject("dimensione o evento non ammessi"); return;
        }
        ck_next_line();
        const CkNode *index = &j;
        if (ck_word("point")) {
            index = ck_read();
            const CkNode a = {.kind=CK_LETTER, .name='A'};
            if (!ck_block_polynomial(index, 0) ||
                !(ck_node_has_operands(event, CK_EQ, &a, index) || ck_node_has_operands(event, CK_EQ, index, &a))) {
                ck_reject("l'evento non seleziona l'indice scritto"); return;
            }
        } else {
            const CkNode *lower = ck_read_voice("lower"), *upper = ck_read_voice("upper");
            const CkNode *when = ck_read_voice("where");
            const CkNode rest = {.kind=CK_SUB, .a=&t, .b=&j};
            const CkNode *values[] = {&j, &rest};
            if (!lower || lower->kind != CK_NUMBER || lower->value != 0 || !ck_same(upper, m) ||
                !ck_instantiated(event, when, "AB", values)) { ck_reject("limiti o evento condizionato errati"); return; }
        }
        const CkNode *w = ck_read_voice("weight");
        if (!w || w->kind != CK_DIV || !ck_node_has_operands(w->b, CK_BINOM, n, &t) ||
            w->a->kind != CK_MUL || !ck_node_has_operands(w->a->a, CK_BINOM, m, index) ||
            w->a->b->kind != CK_BINOM || !ck_node_has_operands(w->a->b->a, CK_SUB, n, m) ||
            !ck_node_has_operands(w->a->b->b, CK_SUB, &t, index)) {
            ck_reject("pesi ipergeometrici errati"); return;
        }
    }
    ck_next_line();
    if (!ck_word("end")) ck_reject("manca la fine del certificato sul campione");
}

/* 21e. Per una stima x non distorta con media u e varianza v, il rischio
 * quadratico di a*x+b è a^2*v+((a-1)*u+b)^2. Nel modello di tutte le leggi
 * a secondo momento finito sono realizzabili ogni u reale e v>=0, anche
 * se x è la media di n prove iid: si scelgono valori u+-sqrt(n*v).
 * Se a!=1, nel punto u0=b/(1-a), v=0 il rischio è nullo: un concorrente
 * c*x+d deve quindi avere d=(1-c)*u0. Confrontando i coefficienti di v e
 * (u-u0)^2 restano |c|<=|a| e |1-c|<=|1-a|, almeno uno stretto. Per
 * 0<=a<1 questi intervalli si toccano solo in a; per a<0 comprendono 0,
 * per a>1 comprendono 1. Se a=1 il confronto su tutti gli u impone c=1
 * e il solo miglioramento possibile ha |d|<|b|. Questo esclude soltanto
 * concorrenti affini, mentre ogni testimone positivo prova inammissibilità
 * anche fra tutte le regole. */

/* Ammette polinomi in lettere reali con coefficienti razionali. Un
 * divisore deve essere un intero letterale non nullo, per non cancellare
 * un punto in cui la regola di decisione non è definita. */
static int ck_risk_polynomial(const CkNode *x) {
    if (!x) return 0;
    switch (x->kind) {
    case CK_NUMBER: return 1;
    case CK_LETTER: return x->name >= 'a' && x->name <= 'z';
    case CK_NEG: return ck_risk_polynomial(x->a);
    case CK_ADD: case CK_SUB: case CK_MUL: return ck_risk_polynomial(x->a) && ck_risk_polynomial(x->b);
    case CK_DIV: return x->b->kind == CK_NUMBER && x->b->value && ck_risk_polynomial(x->a);
    case CK_POW: return x->b->kind == CK_NUMBER && x->b->value >= 0 && ck_risk_polynomial(x->a);
    default: return 0;
    }
}

/* Verifica su tutti i reali l'identità rule=slope*x+offset. I coefficienti
 * sono indipendenti da x e definiti ovunque; restituisce le forme normali
 * per decidere in seguito quali rami dipendano ancora dai parametri. */
static int ck_risk_line(const CkNode *x, const CkNode *rule, const CkNode *slope, const CkNode *offset,
                        CkRat *a, CkRat *b) {
    if (!x || x->kind != CK_LETTER || !ck_risk_polynomial(x) || !ck_risk_polynomial(rule) ||
        !ck_risk_polynomial(slope) || !ck_risk_polynomial(offset) ||
        ck_mentions(slope, x->name) || ck_mentions(offset, x->name)) {
        ck_reject("regola affine o coefficienti non validi"); return 0;
    }
    ck_sign_var = -1;
    *a = ck_rat_plain(ck_eval(slope)); *b = ck_rat_plain(ck_eval(offset));
    CkRat line = ck_rat_add(ck_rat_mul(*a, ck_eval(x)), *b, 0);
    if (ck_status != CK_ACCEPTED) return 0;
    if (ck_rat_add(ck_eval(rule), line, 1).num.count) { ck_reject("i coefficienti non ricostruiscono la regola"); return 0; }
    return ck_status == CK_ACCEPTED;
}

/* Rilegge la regola e i coefficienti del candidato. L'identità polinomiale
 * è ricontrollata prima di applicare i due confronti di 21e. In particolare
 * non basta che la regola coincida con una retta nei punti 0 e 1. */
static void ck_check_affine_competitor(void) {
    ck_sign_var = -1;
    const CkNode *x = ck_read_voice("observation"), *rule = ck_read_voice("rule");
    const CkNode *slope = ck_read_voice("slope"), *offset = ck_read_voice("offset");
    CkRat a,b;
    if (!ck_risk_line(x, rule, slope, offset, &a, &b)) return;

    /* Controlla se le condizioni del teorema possono essere valutate già
     * per tutti i parametri, e quale concorrente è dichiarato nel risultato. */
    const char *classification = "cases";
    if (ck_poly_is_constant(a.num)) {
        CkNum c = a.num.count ? a.num.term[0].coef : ck_num_int(0);
        if (c.num < 0) classification = "anchor";
        else if (c.num > c.den) classification = "mean";
        else if (c.num < c.den || !b.num.count) classification = "none";
        else classification = ck_poly_is_constant(b.num) ? "mean" : "shift";
    }
    ck_next_line();
    if (!ck_word("choice") || !ck_word(classification)) { ck_reject("classificazione del rischio errata"); return; }
    if (!strcmp(classification, "anchor") || !strcmp(classification, "cases")) {
        const CkNode *fixed = ck_read_voice("fixed");
        const CkNode one = {.kind=CK_NUMBER, .value=1};
        int canonical = fixed && fixed->kind == CK_DIV && ck_same(fixed->a, offset) &&
                        ck_node_has_operands(fixed->b, CK_SUB, &one, slope);
        if (!canonical) {
            /* Un'espressione semplificata deve restare definita per tutti
             * i parametri e verificare (1-a)*u0=b. La regola usa u0 solo
             * quando a<0 e quindi determina un unico punto. */
            if (!ck_risk_polynomial(fixed) || ck_mentions(fixed, x->name) ||
                ck_rat_add(ck_rat_mul(ck_rat_add(ck_rat_int(1), a, 1), ck_eval(fixed)), b, 1).num.count) {
                ck_reject("punto fisso della regola errato"); return;
            }
        }
    }
    ck_next_line();
    if (!ck_word("end")) ck_reject("manca la fine del certificato sul concorrente");
}

/* 21f. Se X ha quantile continuo strettamente crescente Q ed U è uniforme
 * su (0,1), Q(U) ha la legge di X. Per n osservazioni iid il massimo degli
 * U ha ripartizione u^n; il minimo ha ripartizione 1-(1-u)^n. I percentili
 * di ordine p/2 e 1-p/2 racchiudono esattamente massa 1-p. Trasformandoli
 * con Q e isolando il parametro di posizione o di scala si ottiene
 * l'intervallo. Nel secondo caso i due quantili devono essere positivi. */

/* Informazione di segno su un'espressione del quantile. sign, unit,
 * derivative e curvature riguardano Q, Q-1 e le prime due derivate.
 * -1, 0, 1 sono segni certi, 2 è ignoto. Al bordo serve solo il valore. */
typedef struct {
    int sign, unit, derivative, curvature;
} CkQuantileShape;

/* Segno di una somma, senza ipotesi relative sulla grandezza dei termini. */
static int ck_sign_sum(int a, int b) {
    return !a ? b : !b || a == b ? a : 2;
}

/* Nel prodotto un fattore nullo dà zero anche se l'altro segno è ignoto. */
static int ck_sign_product(int a, int b) {
    return !a || !b ? 0 : a == 2 || b == 2 ? 2 : a*b;
}

/* Calcola per induzione i segni necessari alla derivata. I parametri di
 * forma sono reali positivi e costanti rispetto a u. Un segno ignoto non
 * autorizza né una divisione né un logaritmo. La derivata della potenza
 * f^g, per f>0, ha il segno di g' ln(f) + g f'/f. Con g costante la
 * seconda derivata ha il segno di g[(g-1)(f')²+f f'']. Per il logaritmo
 * conta il segno di f f''-(f')². boundary=-1 riguarda l'intero aperto;
 * 0 e 1 controllano solo che il valore al bordo sia definito e continuo. */
static CkQuantileShape ck_quantile_shape(const CkNode *x, int boundary) {
    CkQuantileShape unknown = {2,2,2,2};
    if (!x || ck_status != CK_ACCEPTED) return unknown;
    if (x->kind == CK_NUMBER) return (CkQuantileShape){(x->value>0)-(x->value<0), (x->value>1)-(x->value<1), 0, 0};
    if (x->kind == CK_LETTER) {
        if (x->name == 'u') return (CkQuantileShape){boundary == 0 ? 0 : 1, boundary == 1 ? 0 : -1, 1, 0};
        if (x->name >= 'a' && x->name <= 'z' && x->name != 'p') return (CkQuantileShape){1,2,0,0};
        ck_reject("nome riservato nel quantile"); return unknown;
    }
    if (x->kind != CK_NEG && x->kind != CK_LN && x->kind != CK_ADD && x->kind != CK_SUB &&
        x->kind != CK_MUL && x->kind != CK_DIV && x->kind != CK_POW) {
        ck_unsupported("operazione non coperta dal confronto dei quantili"); return unknown;
    }
    CkQuantileShape a = ck_quantile_shape(x->a,boundary), v = unknown;
    if (x->kind == CK_NEG) {
        v.sign = ck_sign_product(-1,a.sign); v.derivative = ck_sign_product(-1,a.derivative);
        v.curvature = ck_sign_product(-1,a.curvature);
    } else if (x->kind == CK_LN) {
        if (a.sign != 1) { ck_reject("argomento del logaritmo non positivo su (0,1)"); return unknown; }
        v.sign = a.unit; v.derivative = a.derivative;
        v.curvature = ck_sign_sum(a.curvature,ck_sign_product(-1,ck_sign_product(a.derivative,a.derivative)));
    } else {
        CkQuantileShape b = ck_quantile_shape(x->b,boundary);
        if (x->kind == CK_ADD || x->kind == CK_SUB) {
            int k = x->kind == CK_SUB ? -1 : 1;
            v.sign = ck_sign_sum(a.sign, ck_sign_product(k,b.sign));
            v.unit = ck_sign_sum(a.unit, ck_sign_product(k,b.sign));
            v.derivative = ck_sign_sum(a.derivative, ck_sign_product(k,b.derivative));
            v.curvature = ck_sign_sum(a.curvature,ck_sign_product(k,b.curvature));
            if (k == -1 && a.unit == 0) v.sign = ck_sign_product(-1,b.unit);
            if (k == -1 && b.unit == 0) v.sign = a.unit;
        } else if (x->kind == CK_POW) {
            if (boundary >= 0 && a.sign == 0 && b.sign == 1) return (CkQuantileShape){0,-1,2,2};
            if (a.sign != 1) { ck_unsupported("la potenza richiede una base strettamente positiva"); return unknown; }
            v.sign = 1; v.unit = ck_sign_product(a.unit,b.sign);
            v.derivative = ck_sign_sum(ck_sign_product(b.derivative,a.unit),ck_sign_product(b.sign,a.derivative));
            if (b.derivative == 0) {
                int square = ck_sign_product(a.derivative,a.derivative);
                v.curvature = ck_sign_product(b.sign,ck_sign_sum(ck_sign_product(b.unit,square),a.curvature));
            }
        } else {
            int k = x->kind == CK_DIV ? -1 : 1;
            if (k == -1 && (b.sign == 0 || b.sign == 2)) { ck_reject("divisore del quantile non verificato"); return unknown; }
            v.sign = ck_sign_product(a.sign,b.sign);
            v.derivative = ck_sign_sum(ck_sign_product(a.derivative,b.sign),ck_sign_product(k,ck_sign_product(a.sign,b.derivative)));
            if (k == 1) v.curvature = ck_sign_sum(ck_sign_sum(ck_sign_product(a.curvature,b.sign),
                ck_sign_product(a.derivative,b.derivative)),ck_sign_product(a.sign,b.curvature));
            else if (b.derivative == 0) v.curvature = ck_sign_product(a.curvature,b.sign);
            if (k == 1) v.unit = ck_sign_sum(ck_sign_product(a.unit,b.sign),b.unit);
            else v.unit = ck_sign_product(ck_sign_sum(a.unit,ck_sign_product(-1,b.unit)),b.sign);
        }
    }
    if (v.sign == -1 || v.sign == 0) v.unit = -1;
    return v;
}

/* Verifica il percentile s del minimo o del massimo di uniformi. Con la
 * simmetria delle code 1-p/2 e p/2 sono già disponibili come alberi distinti. */
static int ck_order_percentile(const CkNode *rank, const CkNode *tail, const CkNode *size, int maximum) {
    const CkNode one = {.kind=CK_NUMBER, .value=1};
    if (!maximum) {
        if (!rank || rank->kind != CK_SUB || !ck_same(rank->a,&one)) return 0;
        rank = rank->b;
    }
    return rank && rank->kind == CK_POW && ck_same(rank->a,tail) && ck_node_has_operands(rank->b,CK_DIV,&one,size);
}

/* Legge modello, estremi di ordine ed estremi dell'intervallo restituito.
 * L,H sono i percentili uniformi dichiarati nel risultato; T è l'estremo
 * osservato. Cambiare l'ordine degli estremi in una divisione cambia l'evento. */
static void ck_check_order_interval(void) {
    ck_next_line();
    int percentile = ck_word("percentile");
    int coverage = !percentile && ck_word("location-coverage");
    int shortest = !percentile && !coverage && ck_word("shortest-location");
    int scale = !percentile && !coverage && !shortest && ck_word("scale");
    if (!percentile && !coverage && !shortest && !scale && !ck_word("location")) { ck_reject("modello dell'estremo mancante"); return; }
    int maximum = ck_word("maximum");
    if (!maximum && !ck_word("minimum")) { ck_reject("estremo campionario mancante"); return; }
    const CkNode *n=ck_read_voice("size"), *q=ck_read_voice("quantile");
    if (!n || !((n->kind == CK_NUMBER && n->value >= 1) ||
        (n->kind == CK_LETTER && n->name >= 'a' && n->name <= 'z' && !strchr("pu",n->name)))) {
        ck_reject("numerosità non ammessa"); return;
    }
    CkQuantileShape shape = ck_quantile_shape(q,-1);
    if (ck_status != CK_ACCEPTED) return;
    if (shape.derivative != 1 || (scale && shape.sign != 1)) { ck_reject("crescita o positività del quantile non verificata"); return; }
    if (percentile) {
        /* G(r)=r^n per il massimo e 1-(1-r)^n per il minimo. Invertire
         * G su (0,1) dà un unico rango; la crescita di Q conserva l'ordine
         * e porta quel rango nel quantile della popolazione osservata. */
        const CkNode p = {.kind=CK_LETTER,.name='p'}, one = {.kind=CK_NUMBER,.value=1};
        const CkNode complement = {.kind=CK_SUB,.a=&one,.b=&p};
        const CkNode *rank = ck_read_voice("rank"), *written = ck_read_voice("result");
        if (!(ck_same(n,&one) && ck_same(rank,&p)) && !ck_order_percentile(rank,maximum ? &p : &complement,n,maximum)) {
            ck_reject("rango incompatibile con la probabilità cumulata"); return;
        }
        if (!written || !ck_instantiated(q,written,"u",&rank)) { ck_reject("quantile trasformato errato"); return; }
        ck_next_line();
        if (!ck_word("end")) ck_reject("manca la fine del certificato sul percentile");
        return;
    }
    if (coverage) {
        /* Se Q(u)=a*u+b e a>0, la CDF vale (y-b)/a nel supporto, 0 o 1
         * fuori: troncare il rapporto a [0,1] dà la CDF ovunque. L'evento
         * T+C<=theta<=T+D equivale a -D<=T-theta<=-C. Per continuità
         * la differenza delle CDF ai due estremi ne dà la probabilità. */
        const CkNode u={.kind=CK_LETTER,.name='u'}, y={.kind=CK_LETTER,.name='Y'}, v={.kind=CK_LETTER,.name='V'};
        const CkNode one={.kind=CK_NUMBER,.value=1}, complement={.kind=CK_SUB,.a=&one,.b=&v};
        const CkNode *slope=ck_read_voice("slope"), *offset=ck_read_voice("offset");
        CkRat a,b;
        if (!ck_risk_line(&u,q,slope,offset,&a,&b)) return;
        const CkNode *inverse=ck_read_voice("inverse"), *g=ck_read_voice("rank-cdf");
        if (!inverse || inverse->kind != CK_DIV || !ck_same(inverse->b,slope) ||
            !ck_node_has_operands(inverse->a,CK_SUB,&y,offset)) { ck_reject("inversa affine errata"); return; }
        if (!maximum) {
            if (!g || g->kind!=CK_SUB || !ck_same(g->a,&one)) { ck_reject("ripartizione del minimo errata"); return; }
            g=g->b;
        }
        if (!ck_node_has_operands(g,CK_POW,maximum ? &v : &complement,n)) { ck_reject("ripartizione di rango errata"); return; }
        ck_next_line();
        if (!ck_word("end")) ck_reject("manca la fine del certificato di copertura");
        return;
    }
    const CkNode p={.kind=CK_LETTER,.name='p'}, one={.kind=CK_NUMBER,.value=1}, two={.kind=CK_NUMBER,.value=2};
    const CkNode lower={.kind=CK_DIV,.a=&p,.b=&two}, upper={.kind=CK_SUB,.a=&one,.b=&lower};
    const CkNode *l=ck_read_voice("rank-low"), *h=ck_read_voice("rank-high");
    if (shortest) {
        /* H=Q composto con l'inversa della CDF di rango. Per il minimo
         * l'inversa 1-(1-s)^(1/n) è convessa crescente, per il massimo
         * s^(1/n) è concava crescente. Q con la stessa curvatura la conserva.
         * La lunghezza H(s+1-p)-H(s) è allora crescente o decrescente:
         * la differenza delle derivate ai due estremi ne dà il segno.
         * L'intervallo ottimo tocca il bordo inferiore o superiore. */
        const CkNode zero={.kind=CK_NUMBER,.value=0};
        if (shape.curvature != 0 && shape.curvature != (maximum ? -1 : 1)) {
            ck_unsupported("curvatura del quantile insufficiente per l'ottimalità"); return;
        }
        ck_quantile_shape(q,maximum ? 1 : 0);
        const CkNode *interior = maximum ? l : h;
        if (ck_status != CK_ACCEPTED) return;
        if (!ck_same(maximum ? h : l,maximum ? &one : &zero) || !ck_order_percentile(interior,&p,n,maximum)) {
            ck_reject("il rango non assegna tutta la coda esclusa al lato richiesto"); return;
        }
    } else {
        int single = ck_same(n,&one) && ck_same(l,&lower) && ck_same(h,&upper);
        if (!single && (!ck_order_percentile(l, maximum ? &lower : &upper,n,maximum) ||
            !ck_order_percentile(h, maximum ? &upper : &lower,n,maximum))) { ck_reject("percentili del campione errati"); return; }
    }
    const CkNode *left=ck_read_voice("lower"), *right=ck_read_voice("upper");
    const CkNode total={.kind=CK_LETTER,.name='T'}, lo={.kind=CK_LETTER,.name='L'}, hi={.kind=CK_LETTER,.name='H'};
    const CkNode *lv[] = {&lo}, *hv[] = {&hi};
    CkKind op = scale ? CK_DIV : CK_SUB;
    if (!scale && q->kind == CK_NEG && left && left->kind == CK_ADD) { op = CK_ADD; q = q->a; }
    if (!left || !right || left->kind != op || right->kind != op ||
        !ck_same(left->a,&total) || !ck_same(right->a,&total) ||
        !ck_instantiated(q,left->b,"u",hv) || !ck_instantiated(q,right->b,"u",lv)) {
        ck_reject("estremi di confidenza incompatibili con i quantili"); return;
    }
    ck_next_line();
    if (!ck_word("end")) ck_reject("manca la fine del certificato di confidenza");
}

/* 21g. Per Y con ripartizione F, F(sx+h)-F(sx+k) è la media della
 * differenza fra gli indicatori Y<=sx+h e Y<=sx+k. Per Y fissato la
 * differenza ha segno costante e valore assoluto 1 su un intervallo di
 * lunghezza |h-k|/|s|, nullo fuori. Tonelli sull'integrando assoluto
 * autorizza Fubini, anche senza alcun momento di Y. Il valore firmato è
 * (h-k)/|s|. Il certificato porta i due argomenti e le traslazioni,
 * che si ricontrollano prima di usare questa identità. */
static void ck_check_cdf_integral(void) {
    const CkNode *cdf=ck_read_voice("cdf"), *x=ck_read_voice("variable");
    const CkNode *slope=ck_read_voice("slope");
    if (!cdf || cdf->kind != CK_LETTER || !isupper((unsigned char)cdf->name)) {
        ck_reject("ripartizione non dichiarata"); return;
    }
    CkRat a, b[2];
    for (int i=0; i<2; i++) {
        const CkNode *arg=ck_read_voice("argument"), *shift=ck_read_voice("shift");
        if (!ck_risk_line(x,arg,slope,shift,&a,&b[i])) return;
    }
    if (!ck_poly_is_constant(a.num) || !a.num.count) { ck_reject("serve una pendenza numerica non nulla"); return; }
    CkRat absolute=a.num.term[0].coef.num < 0 ? ck_rat_add(ck_rat_int(0),a,1) : a;
    const CkNode *result=ck_read_voice("result");
    if (!ck_risk_polynomial(result) || ck_mentions(result,x->name) ||
        ck_rat_add(ck_rat_mul(ck_eval(result),absolute),ck_rat_add(b[0],b[1],1),1).num.count) {
        ck_reject("l'integrale non ricostruisce la lunghezza con segno"); return;
    }
    ck_next_line();
    if (!ck_word("end")) ck_reject("manca la fine del certificato dell'integrale");
}

/* Un divisore con segno ancora ignoto può dipendere solo da p. I suoi
 * sottoalberi sono già stati verificati. Se il numeratore non ha zeri in
 * (0,1), la continuità permette di leggere il segno in p=1/2. */
static int ck_moment_divisor(const CkNode *x, int sign) {
    if (sign!=2 || ck_status!=CK_ACCEPTED || !ck_expression_ok(x,0)) return sign;
    ck_seen_count=ck_abs_count=ck_nowhere=0;
    CkRat value=ck_fraction(x,0);
    if (ck_status!=CK_ACCEPTED || ck_nowhere || !ck_nonzero_on_unit_interval(value.num)) return 2;
    int defined=1;
    CkNum at=ck_value_at(x,ck_num_make(1,2),&defined);
    return defined ? ck_num_sign(at) : 2;
}

/* Determina un segno certo per i divisori del modello binomiale: n>0,
 * 0<p<1 e gli altri parametri sono reali arbitrari. Anche se moltiplicata
 * per zero, una sottoespressione deve essere definita. Per le potenze
 * intere negative si controlla la base come per una divisione. */
static int ck_moment_sign(const CkNode *x, char size, char probability) {
    if (!x || ck_status != CK_ACCEPTED) return 2;
    if (x->kind==CK_NUMBER) return (x->value>0)-(x->value<0);
    if (x->kind==CK_LETTER) return x->name==size || x->name==probability ? 1 : 2;
    int a=ck_moment_sign(x->a,size,probability);
    if (x->kind==CK_NEG) return ck_sign_product(-1,a);
    if (x->kind==CK_POW) {
        long long exponent;
        if (!ck_exponent(x->b,&exponent) || exponent < -CK_MAX_POWER || exponent > CK_MAX_POWER) {
            ck_unsupported("serve un esponente intero limitato"); return 2;
        }
        if (exponent<0) a=ck_moment_divisor(x->a,a);
        if (exponent<0 && (a==0 || a==2)) ck_reject("base inversa non certamente diversa da zero");
        return exponent==0 ? 1 : exponent%2 || a==2 || a==0 ? a : 1;
    }
    if (x->kind!=CK_ADD && x->kind!=CK_SUB && x->kind!=CK_MUL && x->kind!=CK_DIV) {
        ck_unsupported("il momento richiede espressioni razionali"); return 2;
    }
    int b=ck_moment_sign(x->b,size,probability);
    if (x->kind==CK_ADD) return ck_sign_sum(a,b);
    if (x->kind==CK_SUB) {
        if (x->a->kind==CK_NUMBER && x->a->value==1 && x->b->kind==CK_LETTER && x->b->name==probability) return 1;
        return ck_sign_sum(a,ck_sign_product(-1,b));
    }
    if (x->kind==CK_DIV) {
        b=ck_moment_divisor(x->b,b);
        if (b==0 || b==2) ck_reject("divisore non certamente diverso da zero");
    }
    return ck_sign_product(a,b);
}

/* 21h. Se w_k è la massa binomiale, differenziando il prodotto di potenze
 * che la definisce si ottiene p(1-p)w'_k=(k-np)w_k. Per M_d=E[K^d]
 * segue M_{d+1}=np M_d+p(1-p)M'_d con M_0=1: la somma ha n+1 termini
 * e si può derivare termine per termine a n fissato. I coefficienti della
 * funzione da mediare possono dipendere da p e non vengono mai derivati.
 * La regola vale per ogni n intero positivo e 0<p<1. */
static void ck_check_binomial_mean(void) {
    const CkNode *x=ck_read_voice("count"), *n=ck_read_voice("size"), *p=ck_read_voice("probability");
    const CkNode *g=ck_read_voice("function"), *result=ck_read_voice("result");
    if (!x || !n || !p || !g || !result || x->kind!=CK_LETTER || n->kind!=CK_LETTER || p->kind!=CK_LETTER ||
        x->name==n->name || x->name==p->name || n->name==p->name || ck_mentions(result,x->name)) {
        ck_reject("nomi incompatibili nel momento binomiale"); return;
    }
    ck_x=p->name;
    ck_sign_var=-1;
    ck_moment_sign(g,n->name,p->name);
    ck_moment_sign(result,n->name,p->name);
    if (ck_status!=CK_ACCEPTED) return;
    ck_derived=0;
    ck_dx=p->name;
    CkRat value=ck_eval(g), prob=ck_eval(p);
    int variable=ck_var_letter(x->name);
    if (ck_poly_uses(value.den,variable)) { ck_unsupported("denominatore dipendente dal conteggio"); return; }
    CkPoly moment[CK_MAX_EXTRA+1], weighted=ck_poly_number(ck_num_int(0));
    CkPoly np=ck_poly_mul(ck_eval(n).num,prob.num);
    CkPoly pq=ck_poly_mul(prob.num,ck_rat_add(ck_rat_int(1),prob,1).num);
    moment[0]=ck_poly_number(ck_num_int(1));
    int degree=0;
    for (int i=0; i<value.num.count && ck_status==CK_ACCEPTED; i++) {
        CkTerm term=value.num.term[i];
        int power=term.e[variable];
        if (power<0 || power>CK_MAX_EXTRA) { ck_unsupported("momento oltre il limite di grado"); return; }
        while (degree<power && ck_status==CK_ACCEPTED) {
            CkRat derivative=ck_rat_plain(ck_poly_derivative(moment[degree]));
            if (!ck_poly_equal(derivative.den,moment[0])) { ck_reject("derivata di momento non polinomiale"); return; }
            moment[degree+1]=ck_poly_add(ck_poly_mul(np,moment[degree]),ck_poly_mul(pq,derivative.num),0);
            degree++;
        }
        if (ck_status!=CK_ACCEPTED) return;
        term.e[variable]=0;
        weighted=ck_poly_add(weighted,ck_poly_mul((CkPoly){1,&term},moment[power]),0);
    }
    if (ck_rat_add((CkRat){weighted,value.den},ck_eval(result),1).num.count) {
        ck_reject("valore atteso incompatibile con i momenti binomiali"); return;
    }
    ck_next_line();
    if (ck_word("threshold")) {
        /* Sotto, sulla e sopra la soglia sono eventi disgiunti ed esaustivi.
         * L'attesa del primo ramo su tutto il supporto si corregge sugli
         * altri due eventi con la differenza dal primo, ponderata dalla
         * massa in ciascun conteggio 0,...,n. Solo un incremento indipendente
         * dal conteggio si può mettere fuori dalla somma. */
        const CkNode *cut=ck_read(), *mass=ck_read_voice("mass");
        const CkNode one={.kind=CK_NUMBER,.value=1}, complement={.kind=CK_SUB,.a=&one,.b=p},
                     failures={.kind=CK_SUB,.a=n,.b=x};
        if (!cut || ck_mentions(cut,x->name) || !mass || mass->kind!=CK_MUL || mass->a->kind!=CK_MUL ||
            !ck_node_has_operands(mass->a->a,CK_BINOM,n,x) || !ck_node_has_operands(mass->a->b,CK_POW,p,x) ||
            !ck_node_has_operands(mass->b,CK_POW,&complement,&failures)) {
            ck_reject("soglia o massa binomiale errata"); return;
        }
        ck_moment_sign(cut,n->name,p->name);
        for (int i=0; i<2 && ck_status==CK_ACCEPTED; i++) {
            const CkNode *branch=ck_read_voice(i ? "above" : "equal");
            ck_next_line();
            int outside=ck_word("factor");
            if (!outside && !ck_word("inside")) { ck_reject("posizione della correzione mancante"); return; }
            const CkNode *change=ck_read();
            if (!branch || !change || (outside && ck_mentions(change,x->name))) { ck_reject("correzione di ramo non valida"); return; }
            ck_moment_sign(branch,n->name,p->name);
            ck_moment_sign(change,n->name,p->name);
            if (ck_status!=CK_ACCEPTED) return;
            if (ck_rat_add(ck_rat_add(value,ck_eval(change),0),ck_eval(branch),1).num.count) {
                ck_reject("la correzione non ricostruisce la funzione del ramo"); return;
            }
        }
        ck_next_line();
    }
    if (!ck_word("end")) ck_reject("manca la fine del certificato sul momento");
}

/* 21i. Per ogni accoppiamento, |X-Y-k| è l'integrale in t della
 * differenza assoluta degli indicatori X<=t+k e Y<=t. Tonelli e la
 * disuguaglianza triangolare danno il minorante integrale |F(t+k)-G(t)|.
 * Con X=Q_F(U), Y=Q_G(U) e lo stesso U uniforme, questi eventi sono
 * intervalli iniziali di (0,1), dunque annidati per ogni t e k. Il limite
 * è raggiunto per tutti i nodi contemporaneamente. I termini affini hanno
 * attesa fissata dalle marginali; i pesi positivi conservano il minorante.
 * I quantili sono gli inversi generalizzati e il ragionamento include gli
 * atomi. Il primo momento assoluto finito rende finite tutte le attese. */
static void ck_check_transport_cost(void) {
    const CkNode *f=ck_read_voice("first"), *g=ck_read_voice("second"), *loss=ck_read_voice("loss");
    const CkNode *qf=ck_read_voice("first-quantile"), *qg=ck_read_voice("second-quantile");
    if (!f || !g || !loss || f->kind!=CK_LETTER || g->kind!=CK_LETTER ||
        !isupper((unsigned char)f->name) || !isupper((unsigned char)g->name) ||
        !ck_same(f,qf) || !ck_same(g,qg)) { ck_reject("marginali e quantili incompatibili"); return; }
    CkLossBreaks points={0};
    ck_loss_partition(loss,&points,0);
    if (ck_status!=CK_ACCEPTED) return;
    ck_next_line();
    if (!ck_word("affine")) { ck_reject("parte affine del costo mancante"); return; }
    CkNum c=ck_sampling_number(), slope=ck_sampling_number();
    ck_next_line();
    if (!ck_word("distances")) { ck_reject("numero delle distanze mancante"); return; }
    long long count=ck_m_integer();
    CkNum shift[32],weight[32];
    if (count<0 || count>(long long)(sizeof shift/sizeof *shift)) { ck_unsupported("troppi termini di trasporto"); return; }
    for (int j=0; j<count && ck_status==CK_ACCEPTED; j++) {
        ck_next_line();
        if (!ck_word("first-cdf-shift")) { ck_reject("traslazione della prima ripartizione mancante"); return; }
        shift[j]=ck_sampling_number(); weight[j]=ck_sampling_number();
        if (weight[j].num<=0) { ck_reject("peso di trasporto non positivo"); return; }
        ck_loss_break(&points,shift[j]);
    }
    CkNum left,right;
    ck_loss_outer_points(&points,&left,&right);
    for (int i=-2; i<points.count && ck_status==CK_ACCEPTED; i++) {
        CkNum u=i==-2 ? left : i==-1 ? right : points.at[i];
        CkNum value=ck_num_add(c,ck_num_mul(slope,u));
        for (int j=0; j<count; j++) {
            CkNum v=ck_num_add(u,ck_num_neg(shift[j]));
            value=ck_num_add(value,ck_num_mul(weight[j],v.num<0 ? ck_num_neg(v) : v));
        }
        int defined=1;
        if (!ck_num_same(value,ck_value_at(loss,u,&defined)) || !defined) {
            ck_reject("i termini di costo non ricostruiscono la perdita"); return;
        }
    }
    ck_next_line();
    if (!ck_word("end")) ck_reject("manca la fine del certificato sul trasporto");
}

/* Legge l'espressione nella sola lettera x come polinomio. Le frazioni
 * cancellate sono ammesse solo se definite su tutta la retta: la legge
 * potrebbe avere un atomo proprio in un punto dove si è diviso per zero. */
static int ck_tail_polynomial(const CkNode *node, char x, CkUni *poly) {
    ck_x=x;
    if (!node || !ck_expression_ok(node,0)) { ck_unsupported("serve un polinomio univariato"); return 0; }
    ck_abs_count=ck_seen_count=ck_nowhere=0;
    ck_collect_abs(node);
    if (ck_abs_count) { ck_unsupported("la derivata a tratti non è coperta da questo certificato"); return 0; }
    CkRat value=ck_fraction(node,0);
    if (ck_nowhere) { ck_reject("funzione mai definita"); return 0; }
    for (int i=0; i<ck_seen_count && ck_status==CK_ACCEPTED; i++) {
        CkUni divisor;
        ck_uni_of(ck_seen[i],&divisor);
        if (divisor.degree<0 || (divisor.degree>0 && ck_roots(&divisor,NULL,NULL))) {
            ck_reject("il polinomio scritto ha un divisore con zeri reali"); return 0;
        }
    }
    CkUni numerator,denominator;
    ck_uni_of(value.num,&numerator); ck_uni_of(value.den,&denominator);
    if (ck_status!=CK_ACCEPTED) return 0;
    if (denominator.degree<0) { ck_reject("denominatore nullo nella rappresentazione del momento"); return 0; }
    ck_uni_divide(&numerator,&denominator,poly);
    if (numerator.degree>=0) { ck_unsupported("la funzione razionale non è un polinomio"); return 0; }
    return ck_status==CK_ACCEPTED;
}

/* 21j. Per il teorema fondamentale, g(x)-g(0) è l'integrale di g'(t)
 * su 0<t<x meno quello su x<=t<0. Integrare in x sostituisce a ciascun
 * indicatore P(X>t) o P(X<=t); gli estremi in t hanno misura nulla anche
 * se X ha atomi. Per un polinomio di grado d l'integrale assoluto è
 * limitato da una costante per 1+|X|^d, quindi si applica Fubini.
 * Nel caso affine si può anche applicare Tonelli alle parti positive e
 * negative separatamente. Condizionando, basta moltiplicare per 1_B per
 * ogni evento B della sigma-algebra: la definizione della probabilità
 * condizionata sotto l'integrale dimostra l'identità quasi certamente. */
static void ck_check_tail_expectation(void) {
    /* L'indeterminata della ripartizione è reale. La riduzione s²=1
     * riservata ai segni alterni delle induzioni non vale qui. */
    ck_sign_var=-1;
    const CkNode *x=ck_read_voice("observation");
    if (!x || x->kind!=CK_LETTER) { ck_reject("variabile aleatoria mancante"); return; }
    ck_next_line();
    int positive=ck_word("nonnegative");
    if (!positive && !ck_word("real")) { ck_reject("supporto mancante"); return; }
    ck_next_line();
    if (!ck_word("ordinary")) {
        if (!ck_word("conditional")) { ck_reject("tipo di attesa non valido"); return; }
        const CkNode *field=ck_read();
        if (!field || field->kind!=CK_LETTER || !isupper((unsigned char)field->name)) { ck_reject("sigma-algebra mancante"); return; }
    }
    const CkNode *function=ck_read_voice("function");
    CkUni poly,derivative;
    if (!ck_tail_polynomial(function,x->name,&poly)) return;
    ck_next_line();
    if (!ck_word("at-zero")) { ck_reject("costante di integrazione mancante"); return; }
    CkNum c=ck_sampling_number();
    if (!ck_num_same(c,poly.degree<0 ? ck_num_int(0) : poly.c[0])) { ck_reject("valore all'origine errato"); return; }
    if (!ck_tail_polynomial(ck_read_voice("derivative"),'t',&derivative)) return;
    if (derivative.degree!=(poly.degree<=0 ? -1 : poly.degree-1)) { ck_reject("grado della derivata errato"); return; }
    for (int j=0; j<=derivative.degree; j++)
        if (!ck_num_same(derivative.c[j],ck_num_mul(ck_num_int(j+1),poly.c[j+1]))) {
            ck_reject("peso di coda diverso dalla derivata"); return;
        }
    ck_next_line();
    if (!ck_word("upper-survival") || !ck_word(positive ? "no-lower-tail" : "minus-lower-cdf")) {
        ck_reject("coda, segno o supporto incompatibili"); return;
    }
    ck_next_line();
    if (!ck_word("end")) ck_reject("manca la fine del certificato sulle code");
}

/* 21k. Una lettera ha il dominio del posto che occupa nella legge. I
 * numeri espliciti devono appartenervi: numeratore e denominatore sono
 * letti senza semplificare l'espressione prima di verificare il dominio. */
static int ck_count_parameter(const CkNode *x, int integer, int probability, int positive) {
    if (!x) return 0;
    if (x->kind == CK_LETTER) return x->name >= 'a' && x->name <= 'z' && x->name != 'e';
    long long n, d = 1;
    if (x->kind == CK_NUMBER) n = x->value;
    else if (x->kind == CK_DIV && x->a->kind == CK_NUMBER && x->b->kind == CK_NUMBER) {
        n = x->a->value;
        d = x->b->value;
    } else return 0;
    return d > 0 && n >= positive && (!integer || n % d == 0) && (!probability || n <= d);
}

/* Legge il nome di una delle tre famiglie di conteggi di 21k. */
static const char *ck_count_law(void) {
    if (ck_word("Poisson")) return "Poisson";
    if (ck_word("Bin")) return "Bin";
    if (ck_word("NegBin")) return "NegBin";
    ck_reject("famiglia del conteggio sconosciuta");
    return "";
}

/* Se X dato N ha legge Bin(N,p), la sua generatrice è H(1-p+pz).
 * Per Poisson il logaritmo è affine in z, per Bin è affine la base della
 * potenza n-esima e per NegBin il reciproco della base della potenza
 * r-esima. Tutte sono normalizzate in z=1: confrontarle anche in z=0
 * basta a identificarle per ogni z. Nel terzo caso il denominatore
 * D=q+(1-q)p è strettamente positivo (q>0). Ogni divisore polinomiale di
 * D non si annulla nel dominio: così anche un risultato semplificato si
 * controlla senza ammettere divisioni nascoste per zero. */
static void ck_check_thinning(void) {
    ck_next_line();
    if (!ck_word("source")) { ck_reject("manca la legge del conteggio originario"); return; }
    const char *law = ck_count_law();
    int poisson = !strcmp(law, "Poisson"), negative = !strcmp(law, "NegBin");
    const CkNode *shape = poisson ? NULL : ck_read();
    const CkNode *parameter = ck_read(), *keep = ck_read_voice("retention");
    if (ck_status != CK_ACCEPTED) return;
    if (!ck_count_parameter(parameter, 0, !poisson, negative) || !ck_count_parameter(keep, 0, 1, 0) ||
        (!poisson && !ck_count_parameter(shape, 1, 0, negative))) {
        ck_reject("parametri fuori dal dominio della legge"); return;
    }
    ck_next_line();
    if (!ck_word("result") || strcmp(ck_count_law(), law) || (!poisson && !ck_same(ck_read(), shape))) {
        ck_reject("famiglia o numerosità alterata"); return;
    }
    const CkNode *value = ck_read();
    ck_next_line();
    if (ck_status != CK_ACCEPTED || !ck_word("end")) { ck_reject("risultato incompleto"); return; }
    ck_sign_var = -1;
    CkRat q = ck_eval(parameter), p = ck_eval(keep), one = ck_rat_int(1);
    CkRat top = negative ? q : ck_rat_mul(p, q);
    CkRat denominator = negative ? ck_rat_add(q, ck_rat_mul(ck_rat_add(one, q, 1), p), 0) : one;
    if (!ck_risk_polynomial(value)) {
        if (value->kind != CK_DIV || !ck_risk_polynomial(value->a) || !ck_risk_polynomial(value->b)) {
            ck_reject("il risultato non è un rapporto di polinomi"); return;
        }
        CkRat divisor = ck_eval(value->b);
        if (!divisor.num.count || !ck_poly_divides(divisor.num, denominator.num, NULL)) {
            ck_reject("denominatore del risultato non verificato"); return;
        }
    }
    CkRat difference = ck_rat_add(ck_rat_mul(ck_eval(value), denominator), top, 1);
    if (ck_status == CK_ACCEPTED && difference.num.count) ck_reject("la generatrice non coincide col risultato");
}

/* Controlla le celle dichiarate nell'ordine dei segni di A. Ogni riga è un
 * intervallo del piccolo vocabolario e la sua condizione sui segni.
 * La divisione per 2A inverte l'ordine delle radici per A<0; per delta=0
 * la doppia radice resta inclusa. Per A=B=0 conta il solo termine noto. */
static void ck_quadratic_regions(const char *opening, int restricted) {
    static const char *const intervals[] = {
        "[r_-,r_+]", "\\varnothing", "(-\\infty,r_+]\\cup[r_-,\\infty)", "\\mathbb R",
        "(-\\infty,-C/B]", "{}[-C/B,\\infty)", "\\mathbb R", "\\varnothing"
    };
    static const char *const guards[] = {"D\\ge0","D<0","D>0","D\\le0","B>0","B<0","B=0,\\ C\\le0","B=0,\\ C>0"};
    int up = !strcmp(opening,"up"), down = !strcmp(opening,"down"), linear = !strcmp(opening,"linear");
    if (!linear) {
        ck_next_line();
        if (!ck_word("roots") || !ck_word("\\frac{-B\\pm\\sqrt D}{2A}")) { ck_reject("formula delle radici errata"); return; }
    }
    ck_next_line();
    if (!ck_word("apply") || !ck_word(restricted ? "intersection" : "unrestricted")) { ck_reject("il risultato perde il dominio"); return; }
    int first = down ? 2 : linear ? 4 : 0, last = up ? 2 : down ? 4 : 8;
    for (int i=first; i<last; i++) {
        ck_next_line();
        if (!ck_word("case") || !ck_word(intervals[i]) || !ck_word("&") ||
            (!up && !down && !linear && !ck_word(i<2 ? "A>0,\\" : i<4 ? "A<0,\\" : "A=0,\\")) || !ck_word(guards[i])) {
            ck_reject("intervallo, inclusione degli estremi o condizione di segno errati"); return;
        }
    }
}

/* 21l. Un sottolivello quadratico ha bordi inclusi. Per A diverso da zero
 * vale 4A P(x)=(2Ax+B)^2-D, D=B^2-4AC. Per A>0 la parabola è non
 * positiva fra le radici, per A<0 fuori; se D=0 resta il vertice nel
 * primo caso e tutta la retta nel secondo. Per A=0 si risolve Bx+C<=0
 * col segno di B, compreso B=0. L'identità dei polinomi verifica ogni
 * coefficiente per tutti i valori delle lettere, senza campionamento.
 *
 * Con dati iid normali di media m(x), varianza v(x)>0 e numerosità N,
 * la media t è normale con media m e varianza v/N. Per k=z^2/N e z
 * quantile normale di ordine 1-alpha/2, l'evento di copertura è proprio
 * (t-m)^2-kv<=0. Il certificato conserva il dominio v>0 anche quando
 * una semplificazione algebrica lo farebbe sparire.
 * Per il contrasto di Student, sotto il vero parametro le N>=2 osservazioni
 * sono iid normali centrate con varianza positiva. La media m e la varianza
 * campionaria corretta v sono indipendenti e (N-1)v/sigma^2 è chi-quadro
 * con N-1 gradi di libertà. Quindi sqrt(N)m/sqrt(v) è t di Student, v>0
 * quasi certamente; invertire la disuguaglianza dà la copertura esatta. */
static void ck_check_quadratic_set(void) {
    const CkNode *x = ck_read_voice("variable");
    if (!x || x->kind != CK_LETTER || !ck_risk_polynomial(x)) { ck_reject("variabile reale mancante"); return; }
    ck_next_line();
    int normal = ck_word("normal-mean"), student = !normal && ck_word("student-contrast");
    CkRat target;
    int bounded = 0;
    if (normal || student) {
        const CkNode *size = ck_read(), *mean = ck_read_voice("mean"), *variance = ck_read_voice("variance");
        const char *reserved = normal ? "tk" : "k";
        if (!size || !((size->kind == CK_NUMBER && size->value > student) ||
            (size->kind == CK_LETTER && ck_risk_polynomial(size) && !strchr(reserved, size->name) && size->name != x->name)) ||
            strchr(reserved, x->name) || !ck_risk_polynomial(mean) || !ck_risk_polynomial(variance) ||
            (normal && (ck_mentions(mean,'t') || ck_mentions(variance,'t'))) || ck_mentions(mean,'k') || ck_mentions(variance,'k')) {
            ck_reject("numerosità, parametro o momenti del modello normale non validi"); return;
        }
        if (normal && !(ck_global_regular(variance) & CK_POSITIVE_BIT)) {
            ck_reject("la varianza non può essere positiva"); return;
        }
        CkRat v = ck_rat_plain(ck_eval(variance));
        if (ck_poly_is_constant(v.num) && ((!v.num.count && normal) || (v.num.count && v.num.term[0].coef.num < 0))) {
            ck_reject("varianza costante non positiva"); return;
        }
        const CkNode t = {.kind=CK_LETTER,.name='t'}, k = {.kind=CK_LETTER,.name='k'};
        CkRat d = normal ? ck_rat_add(ck_eval(&t),ck_eval(mean),1) : ck_eval(mean);
        target = ck_rat_add(ck_rat_mul(d,d), ck_rat_mul(ck_eval(&k),v), 1);
    } else {
        bounded = ck_word("polynomial-on");
        if (!bounded && !ck_word("polynomial")) { ck_reject("tipo di sottolivello mancante"); return; }
        const CkNode *polynomial = ck_read();
        if (!ck_risk_polynomial(polynomial)) { ck_reject("il polinomio deve essere definito su tutta la retta"); return; }
        target = ck_eval(polynomial);
        if (bounded) {
            const CkNode *lower = ck_read_voice("lower"), *upper = ck_read_voice("upper");
            if (!ck_risk_polynomial(lower) || !ck_risk_polynomial(upper) ||
                ck_mentions(lower,x->name) || ck_mentions(upper,x->name)) {
                ck_reject("estremi del dominio non validi"); return;
            }
        }
    }

    /* I quattro valori appartengono all'anello dei polinomi nei parametri.
     * Un denominatore simbolico anche cancellabile perderebbe un caso. */
    const char *names[] = {"quadratic", "linear", "constant", "discriminant"};
    CkRat c[4];
    for (int i = 0; i < 4; i++) {
        const CkNode *item = ck_read_voice(names[i]);
        if (!ck_risk_polynomial(item) || ck_mentions(item,x->name)) { ck_reject("coefficiente o discriminante non valido"); return; }
        c[i] = ck_rat_plain(ck_eval(item));
    }
    CkRat variable = ck_eval(x);
    CkRat restored = ck_rat_add(ck_rat_mul(ck_rat_add(ck_rat_mul(c[0],variable),c[1],0),variable),c[2],0);
    CkRat delta = ck_rat_add(ck_rat_mul(c[1],c[1]),ck_rat_mul(ck_rat_int(4),ck_rat_mul(c[0],c[2])),1);
    if (ck_rat_add(target,restored,1).num.count || ck_rat_add(delta,c[3],1).num.count) {
        ck_reject("i coefficienti o il discriminante non corrispondono alla richiesta"); return;
    }
    const char *opening = "cases";
    if (ck_poly_is_constant(c[0].num)) {
        int s = c[0].num.count ? ck_num_sign(c[0].num.term[0].coef) : 0;
        opening = s > 0 ? "up" : s < 0 ? "down" : "linear";
    }
    ck_next_line();
    if (!ck_word("closed-sublevel") || !ck_word(opening) || !ck_word(normal || student ? "positive-variance" : bounded ? "closed-domain" : "all-real")) {
        ck_reject("verso, estremi o dominio del sottolivello errati"); return;
    }
    ck_quadratic_regions(opening,normal || student || bounded);
    if (ck_status != CK_ACCEPTED) return;
    ck_next_line();
    if (!ck_word("end")) ck_reject("manca la fine del certificato sul sottolivello");
}

/* 21m. Per A,B>0 il prodotto x^A(1-x)^B H(x) vale zero a entrambi
 * gli estremi per qualsiasi polinomio H. La sua derivata divisa per
 * x^{A-1}(1-x)^{B-1} è LH=x(1-x)H'+(A-(A+B)x)H. Quindi un'identità
 * D(g-m)=LH implica E[g]=m, se D non si annulla. Si usa il prodotto
 * positivo D=(A+B)...(A+B+grado(g)-1). Il divisore letterale di m deve
 * dividere D: cancellare un polo del risultato sarebbe scorretto. */
static void ck_check_beta_update(void) {
    const CkNode *x=ck_read_voice("variable");
    const char *names[]={"prior-left","prior-right","successes","failures","target",
                         "posterior-left","posterior-right","mean","witness"};
    const CkNode *arg[9];
    if (!x || x->kind!=CK_LETTER || !ck_risk_polynomial(x)) { ck_reject("variabile beta non valida"); return; }
    for (int i=0; i<9; i++) {
        arg[i]=ck_read_voice(names[i]);
        if (!arg[i] || (i!=4 && i!=8 && ck_mentions(arg[i],x->name))) { ck_reject("dipendenza non valida dal parametro beta"); return; }
        if (i==7 && arg[i]->kind==CK_DIV) {
            if (ck_risk_polynomial(arg[i]->a) && ck_risk_polynomial(arg[i]->b)) continue;
        }
        if (!ck_risk_polynomial(arg[i])) { ck_reject("serve un polinomio definito su tutto il supporto"); return; }
    }
    CkRat shape[2];
    for (int i=0; i<2; i++) {
        CkRat count=ck_eval(arg[i+2]);
        CkNum number;
        if (ck_c_rational(count,&number) && (number.num<0 || number.den!=1)) { ck_reject("conteggio non naturale"); return; }
        shape[i]=ck_rat_add(ck_eval(arg[i]),count,0);
        if ((ck_c_rational(shape[i],&number) && number.num<=0) ||
            ck_rat_add(shape[i],ck_eval(arg[i+5]),1).num.count) { ck_reject("forma a posteriori errata"); return; }
    }
    CkRat total=ck_rat_add(shape[0],shape[1],0), variable=ck_eval(x), one=ck_rat_int(1);
    CkRat target=ck_rat_plain(ck_eval(arg[4])), scale=one;
    int v=ck_var_letter(x->name), degree=0;
    for (int i=0; i<target.num.count; i++) if (degree<target.num.term[i].e[v]) degree=target.num.term[i].e[v];
    for (int k=0; k<degree && ck_status==CK_ACCEPTED; k++)
        scale=ck_rat_mul(scale,ck_rat_add(total,ck_rat_int(k),0));
    if (arg[7]->kind==CK_DIV) {
        CkRat denominator=ck_rat_plain(ck_eval(arg[7]->b));
        if (!denominator.num.count || !ck_poly_divides(denominator.num,ck_rat_plain(scale).num,NULL)) {
            ck_reject("il risultato beta introduce un polo"); return;
        }
    }
    ck_derived=0;
    ck_dx=x->name;
    CkRat h=ck_rat_plain(ck_eval(arg[8]));
    CkRat lh=ck_rat_mul(ck_rat_mul(variable,ck_rat_add(one,variable,1)),ck_rat_derivative(h));
    lh=ck_rat_add(lh,ck_rat_mul(ck_rat_add(shape[0],ck_rat_mul(total,variable),1),h),0);
    CkRat difference=ck_rat_mul(scale,ck_rat_add(target,ck_eval(arg[7]),1));
    if (ck_rat_add(difference,lh,1).num.count) { ck_reject("il testimone non verifica il momento beta"); return; }
    ck_next_line();
    if (!ck_word("end")) ck_reject("manca la fine del certificato beta");
}

/* =============================================================================
 * 15. CONTROLLO DI UN CERTIFICATO
 * ============================================================================
 *
 * I tre controlli descritti in testa al file, più le condizioni che rendono
 * lecito trattare somme e successioni come lettere; la voce "recurrence";
 * e, in 15b, i controlli di una disuguaglianza.
 */

/* =============================================================================
 * LA VOCE "recurrence": UNA SUCCESSIONE DEFINITA PER RICORRENZA
 * =============================================================================
 *
 *     certificate induction
 *     variable n
 *     base 0
 *     recurrence a 0 2 2
 *     initial 2
 *     initial 5
 *     rule (- (* 5 (seq a (+ n 1))) (* 6 (seq a n)))
 *     statement (= (seq a n) (+ (^ 2 n) (^ 3 n)))
 *     factor 1
 *     end
 *
 * "recurrence S i0 d r" dice che S è la successione con i d valori iniziali
 * delle voci "initial", S(i0), ..., S(i0 + d - 1), e con S(n + r) uguale
 * all'espressione della voce "rule" per ogni n >= m0 = i0 - (r - d): nella
 * regola S compare solo come (seq S e), con e uguale a n + j e r - d <= j <
 * r, cioè solo con i d termini che precedono S(n + r). L'enunciato è
 * (= (seq S n) C), con C una formula in cui S non compare.
 *
 * Il verificatore controlla:
 *
 *   1. i valori iniziali: C(i0 + j) è il valore iniziale numero j, per
 *      j < d, come il caso base (il numeratore della differenza è nullo);
 *   2. l'identità C(n + r) = la regola con C(n + j) al posto di (seq S
 *      (+ n j)): la scrive da sé, sostituendo, e la controlla come un
 *      certificato di induzione con il caso base m0 (che deve essere la
 *      voce base) e il fattore del certificato.
 *
 * TEOREMA. Se il certificato è accettato, per ogni intero n >= i0 e per
 * ogni valore dei parametri tali che i valori iniziali e C(i0), ...,
 * C(i0 + d - 1) siano definiti e l'identità lo sia da m0 a n - r, vale
 * S(n) = C(n). (Una ricorrenza determina la successione.)
 *
 * Perché. Per n < i0 + d è il controllo 1. Per n = N + r con N >= m0: per
 * induzione tutti i termini da i0 a N + r - 1 sono uguali, quindi la regola
 * calcolata sui termini di S dà lo stesso numero che calcolata sui C(N +
 * j); il primo è S(N + r), il secondo è C(N + r) per l'identità, che vale
 * per il teorema del certificato di induzione. N + r - d >= i0 perché N >=
 * m0: la regola non chiede termini prima dei valori iniziali.
 */

/* Ritorna un nodo nuovo con i campi dati. */
static CkNode *ck_tree(CkKind kind, long long value, char name, const CkNode *a, const CkNode *b, const CkNode *c) {
    CkNode *node = ck_alloc(sizeof *node);
    *node = (CkNode){.kind = kind, .value = value, .name = name, .a = a, .b = b, .c = c};
    return node;
}

/* La copia di t con by al posto della lettera letter libera (non dove una
 * somma o un prodotto la usano come indice). */
static const CkNode *ck_put_letter(const CkNode *t, char letter, const CkNode *by) {
    if (!t || ck_status != CK_ACCEPTED) return t;
    if (t->kind == CK_LETTER) return t->name == letter ? by : t;
    int bound = (t->kind == CK_SUM || t->kind == CK_PROD) && t->name == letter;
    return ck_tree(t->kind, t->value, t->name, ck_put_letter(t->a, letter, by), ck_put_letter(t->b, letter, by),
                   bound ? t->c : ck_put_letter(t->c, letter, by));
}

/* 1 se la successione name compare nell'albero t. */
static int ck_names_sequence(const CkNode *t, char name) {
    if (!t) return 0;
    if (t->kind == CK_SEQ && t->name == name) return 1;
    return ck_names_sequence(t->a, name) || ck_names_sequence(t->b, name) || ck_names_sequence(t->c, name);
}

/* Se l'indice e è la variabile variable più un intero scritto, n, (+ n j),
 * (+ j n) o (- n j), mette lo spostamento in *j e ritorna 1. */
static int ck_index_shift(const CkNode *e, char variable, long long *j) {
    if (e->kind == CK_LETTER && e->name == variable) { *j = 0; return 1; }
    if ((e->kind == CK_ADD || e->kind == CK_SUB) && e->a->kind == CK_LETTER && e->a->name == variable && e->b->kind == CK_NUMBER) {
        *j = e->kind == CK_ADD ? e->b->value : -e->b->value;
        return 1;
    }
    if (e->kind == CK_ADD && e->b->kind == CK_LETTER && e->b->name == variable && e->a->kind == CK_NUMBER) { *j = e->a->value; return 1; }
    return 0;
}

/* La regola t con C(e) al posto di ogni (seq name e); 0 in *bad se un
 * termine non è uno dei d che precedono S(n + r). */
static const CkNode *ck_put_terms(const CkNode *t, const CkCertificate *cert, int *bad) {
    if (!t || ck_status != CK_ACCEPTED) return t;
    if (t->kind == CK_SEQ && t->name == cert->recurrence) {
        long long j = 0;
        if (!ck_index_shift(t->a, cert->variable, &j) || j < cert->shift - cert->order || j >= cert->shift) { *bad = 1; return t; }
        return ck_put_letter(cert->closed, cert->variable, t->a);
    }
    if ((t->kind == CK_SUM || t->kind == CK_PROD) && ck_names_sequence(t->c, cert->recurrence)) { *bad = 1; return t; }
    return ck_tree(t->kind, t->value, t->name, ck_put_terms(t->a, cert, bad), ck_put_terms(t->b, cert, bad), ck_put_terms(t->c, cert, bad));
}

/* Controlla la forma delle voci "recurrence", "initial" e "rule" e mette
 * nel certificato, al posto dell'enunciato, l'identità (vedi in testa). */
static void ck_recurrence(CkCertificate *cert) {
    const char *shape = "certificato con recurrence: servono recurrence, d voci initial, rule, e l'enunciato (= (seq S n) C)";
    if (!cert->recurrence || !cert->rule || cert->initials != cert->order) { ck_reject(shape); return; }
    if (cert->left->kind != CK_SEQ || cert->left->name != cert->recurrence || cert->left->a->kind != CK_LETTER ||
        cert->left->a->name != cert->variable) {
        ck_reject(shape);
        return;
    }
    for (int i = 0; i < ck_sequence_count; i++)
        if (ck_sequences[i].name == cert->recurrence) { ck_reject("la successione di recurrence ha anche una voce sequence o define"); return; }
    if (ck_names_sequence(cert->right, cert->recurrence)) { ck_reject("la formula C nomina la successione che definisce"); return; }
    for (int j = 0; j < cert->order; j++)
        if (ck_names_sequence(cert->initial[j], cert->recurrence) || ck_mentions(cert->initial[j], cert->variable)) {
            ck_reject("un valore iniziale nomina la successione o la variabile");
            return;
        }
    if (cert->recurrence == cert->variable) { ck_reject("la successione di recurrence ha il nome della variabile"); return; }
    if (cert->base != cert->first - (cert->shift - cert->order)) {
        ck_reject("con recurrence il caso base è m0 = i0 - (r - d), il primo n in cui vale la regola");
        return;
    }
    /* L'identità C(n + r) = la regola con C(n + j) al posto dei termini. */
    int bad = 0;
    cert->closed = cert->right;
    const CkNode *step = cert->shift ? ck_tree(CK_ADD, 0, 0, ck_tree(CK_LETTER, 0, cert->variable, NULL, NULL, NULL),
                                              ck_tree(CK_NUMBER, cert->shift, 0, NULL, NULL, NULL), NULL)
                                     : ck_tree(CK_LETTER, 0, cert->variable, NULL, NULL, NULL);
    const CkNode *right = ck_put_terms(cert->rule, cert, &bad);
    if (bad) { ck_reject("la regola nomina un termine della successione che non è uno dei d che precedono S(n + r)"); return; }
    cert->left = ck_put_letter(cert->closed, cert->variable, step);
    cert->right = right;
}

/* Legge le voci del certificato che comincia in ck_cursor, fino a "end"
 * compreso. Una voce sconosciuta o mancante rende il certificato sbagliato. */
static void ck_read_certificate(CkCertificate *cert) {
    static const char *const twice = "certificato scritto male: una voce compare due volte";
    int seen_variable = 0, seen_base = 0, seen_start = 0, ended = 0, recurrence;
    memset(cert, 0, sizeof *cert);
    while (isspace((unsigned char)*ck_cursor)) ck_cursor++;
    if (!ck_word("certificate")) { ck_reject("certificato scritto male: manca l'intestazione"); return; }

    /* Un enunciato sugli insiemi: due voci sole, statement ed end. */
    if (ck_word("sets")) {
        while (isspace((unsigned char)*ck_cursor)) ck_cursor++;
        if (!ck_word("statement")) { ck_reject("certificato scritto male: manca l'enunciato"); return; }
        cert->sets = ck_read();
        while (isspace((unsigned char)*ck_cursor)) ck_cursor++;
        if (!ck_word("end")) ck_reject("certificato scritto male: voce sconosciuta o \"end\" mancante");
        return;
    }

    /* Un enunciato su insiemi qualsiasi: lo si controlla mentre lo si legge
     * (capitolo 11). */
    static const char *const structures[] = {"counterexample", "example", "structure", "saturation"};
    for (int kind = 0; kind < 4; kind++)
        if (ck_word(structures[kind])) {
            cert->checked = 1;
            ck_check_structure(kind);
            return;
        }

    if (ck_word("beta-update")) {
        cert->checked = 1;
        ck_check_beta_update();
        return;
    }
    if (ck_word("quadratic-set")) {
        cert->checked = 1;
        ck_check_quadratic_set();
        return;
    }
    if (ck_word("thinning")) {
        cert->checked = 1;
        ck_check_thinning();
        return;
    }
    if (ck_word("tail-expectation")) {
        cert->checked = 1;
        ck_check_tail_expectation();
        return;
    }
    if (ck_word("transport-cost")) {
        cert->checked = 1;
        ck_check_transport_cost();
        return;
    }
    if (ck_word("binomial-mean")) {
        cert->checked = 1;
        ck_check_binomial_mean();
        return;
    }
    if (ck_word("cdf-integral")) {
        cert->checked = 1;
        ck_check_cdf_integral();
        return;
    }
    if (ck_word("order-interval")) {
        cert->checked = 1;
        ck_check_order_interval();
        return;
    }
    if (ck_word("affine-competitor")) {
        cert->checked = 1;
        ck_check_affine_competitor();
        return;
    }
    if (ck_word("bernoulli-blocks")) {
        cert->checked = 1;
        ck_check_bernoulli_blocks();
        return;
    }
    if (ck_word("quantile-risk")) {
        cert->checked = 1;
        ck_check_quantile_risk();
        return;
    }
    if (ck_word("finite-estimation")) {
        cert->checked = 1;
        ck_check_finite_estimation();
        return;
    }
    if (ck_word("binomial")) {
        cert->checked = 1;
        ck_check_binomial();
        return;
    }

    /* Una tabella dei segni: anche lei si controlla mentre la si legge
     * (capitolo 12). */
    if (ck_word("signs")) {
        cert->checked = 1;
        ck_check_signs();
        return;
    }

    /* Una derivata, una primitiva, un integrale (capitolo 13). */
    static const char *const calculus[] = {"derivative", "antiderivative", "integral", "global-integral"};
    for (int kind = 0; kind < 4; kind++)
        if (ck_word(calculus[kind])) {
            cert->checked = 1;
            ck_check_calculus(kind);
            return;
        }

    /* Un limite (capitolo 14). */
    if (ck_word("limit")) {
        cert->checked = 1;
        ck_check_limit();
        return;
    }

    /* Un enunciato sulle matrici (capitolo 17). */
    if (ck_word("matrices")) {
        cert->checked = 1;
        ck_check_matrices();
        return;
    }

    /* Le derivate parziali (capitolo 18). */
    if (ck_word("partial")) {
        cert->checked = 1;
        ck_check_partial();
        return;
    }

    /* Un'identità con gli indici (capitolo 19). */
    if (ck_word("indices")) {
        cert->checked = 1;
        ck_check_indices();
        return;
    }

    /* Un enunciato sui numeri, con i suoi testimoni (capitolo 20). */
    if (ck_word("numbers")) {
        cert->checked = 1;
        ck_check_numbers();
        return;
    }

    /* Un enunciato sugli interi, dimostrato dalle loro leggi (20f). */
    if (ck_word("arithmetic")) {
        cert->checked = 1;
        ck_check_arithmetic();
        return;
    }

    /* Un enunciato falso in un'interpretazione sugli interi (20g). */
    if (ck_word("infinite")) {
        cert->checked = 1;
        ck_check_infinite();
        return;
    }
    if (!ck_word("induction")) { ck_reject("certificato scritto male: manca l'intestazione"); return; }
    while (ck_status == CK_ACCEPTED && !ended) {
        while (isspace((unsigned char)*ck_cursor)) ck_cursor++;
        if (ck_word("end")) {
            ended = 1;
        } else if (ck_word("variable")) {
            if (seen_variable) ck_reject(twice);
            ck_skip();
            cert->variable = *ck_cursor;
            seen_variable = isalpha((unsigned char)*ck_cursor);
            if (seen_variable) ck_cursor++;
        } else if (ck_word("base")) {
            if (seen_base) ck_reject(twice);
            seen_base = ck_read_integer(&cert->base);
            if (cert->base > CK_MAX_BASE || cert->base < -CK_MAX_BASE) ck_unsupported("caso base troppo grande per il verificatore");
        } else if ((recurrence = ck_word("sequence")) || ck_word("define")) {
            /* "sequence": nome, ordine, coefficienti, valori iniziali.
             * "define": nome, parametro, formula. */
            CkSequence *s = &ck_sequences[ck_sequence_count];
            long long order = 0;
            ck_skip();
            if (ck_sequence_count == CK_MAX_SEQUENCES || !isalpha((unsigned char)*ck_cursor)) { ck_unsupported("troppe successioni, o voce scritta male"); return; }
            memset(s, 0, sizeof *s);
            s->name = *ck_cursor++;
            for (int i = 0; i < ck_sequence_count; i++)
                if (ck_sequences[i].name == s->name) ck_reject(twice);
            ck_skip();
            if (!recurrence) {
                if (!isalpha((unsigned char)*ck_cursor)) { ck_reject("certificato scritto male: lettera attesa"); return; }
                s->parameter = *ck_cursor++;
                s->formula = ck_read();
            } else {
                if (!ck_read_integer(&order) || order < 1 || order > CK_MAX_ORDER) { ck_unsupported("ordine di ricorrenza che il verificatore non tratta"); return; }
                s->order = (int)order;
                for (int i = 0; i < 2 * s->order; i++)
                    if (!ck_read_integer(i < s->order ? &s->coef[i] : &s->init[i - s->order])) { ck_reject("certificato scritto male: ricorrenza incompleta"); return; }
            }
            ck_sequence_count++;
        } else if (ck_word("statement")) {
            /* (= L R), oppure una disuguaglianza (15b): (>= L R), (> L R),
             * (<= L R), (< L R). Le ultime due si tengono come le prime con
             * i membri scambiati, così il membro maggiore è sempre left. */
            static const char *const words[] = {"(>=", "(<=", "(=", "(>", "(<"};
            static const int relations[] = {1, 1, 0, 2, 2};
            int kind = 0;
            if (cert->left) ck_reject(twice);
            ck_skip();
            while (kind < 5 && strncmp(ck_cursor, words[kind], strlen(words[kind])) != 0) kind++;
            if (kind == 5) { ck_unsupported("enunciato che non è un'uguaglianza né una disuguaglianza"); return; }
            ck_cursor += strlen(words[kind]);
            cert->relation = relations[kind];
            cert->left = ck_read();
            cert->right = ck_read();
            if (kind == 1 || kind == 4) {
                const CkNode *smaller = cert->left;
                cert->left = cert->right;
                cert->right = smaller;
            }
            ck_skip();
            if (*ck_cursor != ')') ck_reject("certificato scritto male: parentesi chiusa attesa");
            else ck_cursor++;
        } else if (ck_word("start")) {
            if (seen_start) ck_reject(twice);
            seen_start = ck_read_integer(&cert->start);
        } else if (ck_word("step")) {
            if (cert->step[0]) ck_reject(twice);
            for (int i = 0; i < 4 && ck_status == CK_ACCEPTED; i++) cert->step[i] = ck_read();
        } else if (ck_word("factor")) {
            if (cert->factor) ck_reject(twice);
            cert->factor = ck_read();
        } else if (ck_word("defined")) {
            /* Coppie "lettera valore", fino alla fine della riga. */
            if (cert->defined) ck_reject(twice);
            cert->defined = 1;
            for (ck_skip(); isalpha((unsigned char)*ck_cursor) && ck_status == CK_ACCEPTED; ck_skip()) {
                if (ck_fixed_count == CK_MAX_POINT) { ck_unsupported("troppi parametri con un valore"); return; }
                ck_fixed[ck_fixed_count].name = *ck_cursor++;
                ck_fixed[ck_fixed_count++].tree = ck_read();
            }
        } else if (ck_word("recurrence")) {
            /* "recurrence": nome, i0, d, r (vedi in testa). */
            long long order = 0;
            if (cert->recurrence) { ck_reject(twice); return; }
            ck_skip();
            if (!isalpha((unsigned char)*ck_cursor)) { ck_reject("certificato scritto male: recurrence S i0 d r"); return; }
            cert->recurrence = *ck_cursor++;
            if (!ck_read_integer(&cert->first) || !ck_read_integer(&order) || !ck_read_integer(&cert->shift)) {
                ck_reject("certificato scritto male: recurrence S i0 d r");
                return;
            }
            if (order < 1 || order > CK_MAX_ORDER) { ck_unsupported("ordine di ricorrenza che il verificatore non tratta"); return; }
            if (cert->first > CK_MAX_BASE || cert->first < -CK_MAX_BASE || cert->shift > CK_MAX_BASE || cert->shift < -CK_MAX_BASE) {
                ck_unsupported("indici troppo grandi per il verificatore");
                return;
            }
            cert->order = (int)order;
        } else if (ck_word("initial")) {
            if (cert->initials == CK_MAX_ORDER) { ck_reject("troppe voci initial"); return; }
            cert->initial[cert->initials++] = ck_read();
        } else if (ck_word("rule")) {
            if (cert->rule) { ck_reject(twice); return; }
            cert->rule = ck_read();
        } else if (ck_word("generic")) {
            if (cert->generics == CK_MAX_GENERIC) { ck_unsupported("troppe voci generic"); return; }
            cert->generic[cert->generics++] = ck_read();
        } else if (ck_word("brick")) {
            if (cert->bricks == CK_MAX_BRICKS) { ck_unsupported("troppe voci brick"); return; }
            cert->brick[cert->bricks++] = ck_read();
        } else {
            ck_reject("certificato scritto male: voce sconosciuta o \"end\" mancante");
        }
    }
    /* Le voci del passo: factor per un'uguaglianza; start e step per una
     * disuguaglianza (15b), che non ha le voci di una ricorrenza né
     * "generic", un'ipotesi che il suo teorema non usa. */
    int inequality = cert->relation != 0;
    if (ck_status == CK_ACCEPTED &&
        (!seen_variable || !seen_base || !cert->left ||
         (inequality ? !seen_start || !cert->step[0] || cert->factor || cert->generics || cert->recurrence || cert->initials || cert->rule
                     : !cert->factor || seen_start || cert->step[0])))
        ck_reject("certificato incompleto: servono variable, base, statement e factor, oppure, per una disuguaglianza, "
                  "start e step al posto di factor, senza generic né le voci di una ricorrenza");
    if (ck_status == CK_ACCEPTED && inequality && cert->start < cert->base)
        ck_reject("certificato scritto male: la voce start viene prima del caso base");
    if (ck_status == CK_ACCEPTED && inequality && cert->start - cert->base > CK_MAX_UNROLL)
        ck_unsupported("troppi casi da controllare uno per uno prima del passo induttivo");
    if (ck_status == CK_ACCEPTED && (cert->recurrence || cert->initials || cert->rule)) ck_recurrence(cert);

    /* Un valore si dà a un parametro, una volta sola: non alla variabile di
     * induzione. */
    for (int i = 0; i < ck_fixed_count; i++) {
        if (ck_fixed[i].name == cert->variable) ck_reject("certificato scritto male: la voce defined dà un valore alla variabile di induzione");
        for (int j = 0; j < i; j++)
            if (ck_fixed[j].name == ck_fixed[i].name) ck_reject(twice);
    }

    /* La formula di una voce "define" può nominare una lettera sola: il suo
     * parametro, che non deve essere la variabile di induzione.
     *
     * Una somma si può trattare come una lettera solo se il suo termine non
     * cambia al variare di n (8b), e quel controllo guarda com'è scritto il
     * termine: in "define G m (* n m)" la n è nascosta dietro il nome G, e
     * la somma dei G(k) passerebbe per una somma qualunque. Era un
     * certificato falso accettato: ora è nei test. Vietare ogni altra
     * lettera, e non solo n, toglie anche il dubbio su che cosa indichi
     * nella formula una lettera che altrove è l'indice di una somma. */
    for (int i = 0; i < ck_sequence_count && ck_status == CK_ACCEPTED; i++) {
        const CkSequence *s = &ck_sequences[i];
        for (int letter = 0; letter < 128 && s->order == 0; letter++)
            if (isalpha(letter) && (letter != s->parameter || letter == cert->variable) && ck_mentions(s->formula, (char)letter))
                ck_unsupported("una voce define nomina una lettera che non è il suo parametro");
    }
}

/* =============================================================================
 * 15b. LE DISUGUAGLIANZE
 * =============================================================================
 *
 *     certificate induction
 *     variable n
 *     base 0
 *     start 1
 *     statement (>= (^ 3 n) (+ (* 2 (^ n 2)) 1))
 *     step 1 3 (* 4 (* n (- n 1))) 1
 *     end
 *
 * L'enunciato è una disuguaglianza: (>= L R) o (> L R), oppure (<= L R) e
 * (< L R), che si leggono come (>= R L) e (> R L). Sia D(n) il membro
 * maggiore meno l'altro: l'enunciato dice D(n) >= 0, o D(n) > 0 se è
 * stretto. Al posto di factor il certificato porta la voce "start s", con
 * b <= s, e la voce "step U V P T", quattro espressioni. Il verificatore
 * controlla:
 *
 *   15b-1. i casi da b a s, uno per uno: D(c), calcolato con i numeri, è un
 *          numero >= 0, o > 0 se la disuguaglianza è stretta;
 *   15b-2. U, V e P sono polinomi nella sola n;
 *   15b-3. T, calcolato con le lettere del capitolo 7, è un solo termine,
 *          positivo, fatto di lettere positive per ogni n >= s: le potenze
 *          p^n di un primo, e i prodotti di cui ogni fattore è positivo
 *          (ck_letter_positive());
 *   15b-4. l'identità U D(n+1) = V D(n) + P T, tra frazioni di polinomi
 *          nelle lettere, come il controllo 2;
 *   15b-5. per ogni intero n >= s: U(n) non è zero, U(n) V(n) >= 0,
 *          U(n) P(n) >= 0 e, se la disuguaglianza è stretta, U(n) V(n) > 0
 *          oppure U(n) P(n) > 0 (ck_step_signs()).
 *
 * TEOREMA. Se il certificato è accettato, per ogni intero n >= b e per
 * ogni valore dei parametri tali che l'enunciato sia definito per tutti i
 * valori da b a n, vale la disuguaglianza. Con la voce "defined",
 * controllata come nel capitolo 9, l'enunciato è definito per ogni n >= b,
 * e la disuguaglianza vale per ogni n >= b.
 *
 * Perché. Per n da b a s è 15b-1 (un caso che divide per zero è respinto
 * lì). Sia n >= s, l'enunciato definito da b a n + 1 e, per induzione,
 * D(n) >= 0 (D(n) > 0 se stretta). L'identità 15b-4 tra polinomi vale per
 * ogni valore delle lettere, quindi anche per quelli veri, le somme vere e
 * le potenze vere; dove l'enunciato è definito i denominatori di D(n) e di
 * D(n+1) non sono zero, come nel teorema dell'uguaglianza, e quello di T
 * nemmeno, perché è fatto di lettere positive. Vale allora con i numeri
 * U D(n+1) = V D(n) + P T. Per 15b-5 U non è zero, e dividendo per U
 *
 *     D(n+1) = (V/U) D(n) + (P/U) T,   V/U = U V / U^2 >= 0,   P/U = U P / U^2 >= 0,
 *
 * con T > 0 per 15b-3: una somma di prodotti di numeri non negativi, D(n+1)
 * >= 0. Se la disuguaglianza è stretta D(n) > 0, e U V > 0 rende positivo
 * il primo addendo, U P > 0 il secondo: D(n+1) > 0.
 *
 * I trucchi che i controlli fermano. U = V = P = 0 rende vera ogni identità:
 * 15b-5 chiede U diverso da zero. Il fattore con l'ipotesi al denominatore,
 * che il controllo 3 ferma per le uguaglianze, qui non si può scrivere: U, V
 * e P sono polinomi nella sola n, e non nominano D(n). Un T negativo o di
 * segno ignoto, come (-1)^n, renderebbe P T di segno qualunque: 15b-3.
 *
 * I numeri in virgola mobile non entrano: ogni segno è quello di un numero
 * razionale calcolato esattamente.
 */

/* 15b-2. Mette in *out il polinomio p se nomina al più la variabile di
 * induzione, che in un certificato di induzione è l'indeterminata 0
 * (ck_check() la crea per prima), e ritorna 1; altrimenti ritorna 0. Anche
 * un grado troppo alto ritorna 0, con il certificato non controllabile. */
static int ck_uni_in_n(CkPoly p, CkUni *out) {
    for (int v = 1; v < ck_var_count; v++)
        if (ck_poly_uses(p, v)) return 0;
    ck_uni_of(p, out);
    return ck_status == CK_ACCEPTED;
}

/* 15b-5. 1 se le condizioni del passo valgono quando U, V e P hanno i segni
 * u, v e p (-1, 0 o 1). */
static int ck_step_holds_at(int u, int v, int p, int strict) {
    return u != 0 && u * v >= 0 && u * p >= 0 && (!strict || u * v > 0 || u * p > 0);
}

/* 15b-5. Decide le condizioni del passo per ogni intero n >= from, con
 * side[0], side[1] e side[2] i polinomi U, V e P nella sola n. Ritorna 1 se
 * valgono; 0 se non valgono per n = *where; -1 se i valori da provare
 * sono troppi.
 *
 * Perché il conto è completo. Ogni polinomio non nullo di grado d >= 1 ha il
 * suo limite di Cauchy (9d): per ogni intero n oltre il limite non è zero e
 * ha il segno di c_d n^d, cioè quello di c_d, perché n è positivo. Sia R il
 * più grande dei tre limiti. Oltre R i segni di U, V e P sono quelli dei
 * coefficienti più alti, gli stessi per ogni n: le condizioni o valgono per
 * tutti quegli n o per nessuno, e basta guardarle una volta, con quei segni.
 * Gli interi da from a R sono finiti, e si provano uno per uno, con i numeri
 * razionali esatti. Un polinomio costante ha sempre il suo segno; il
 * polinomio nullo ha segno 0, e se è U le condizioni non valgono mai. */
static int ck_step_signs(const CkUni *side, long long from, int strict, long long *where) {
    __int128 limit = 1;
    for (int i = 0; i < 3; i++)
        if (side[i].degree > 0) {
            __int128 own = ck_cauchy_limit(side[i].c, side[i].degree);
            if (own > limit) limit = own;
        }
    if (ck_status != CK_ACCEPTED || limit - from > CK_MAX_SCAN) return -1;

    /* Gli interi da from al limite, uno per uno; from almeno una volta. */
    for (long long n = from; n == from || n <= limit; n++) {
        int sign[3];
        for (int i = 0; i < 3; i++) sign[i] = ck_num_sign(ck_uni_at(&side[i], ck_num_int(n)));
        if (ck_status != CK_ACCEPTED) return -1;
        if (!ck_step_holds_at(sign[0], sign[1], sign[2], strict)) { *where = n; return 0; }
    }

    /* Oltre il limite: i segni dei coefficienti più alti. */
    int lead[3];
    for (int i = 0; i < 3; i++) lead[i] = side[i].degree < 0 ? 0 : ck_num_sign(side[i].c[side[i].degree]);
    if (ck_step_holds_at(lead[0], lead[1], lead[2], strict)) return 1;
    *where = (long long)(limit >= from ? limit + 1 : from);
    return 0;
}

/* 15b-3. Ritorna 1 se la lettera v è positiva per ogni n >= from, 0 se non
 * lo si sa stabilire. Positive sono la potenza p^n di un primo e un prodotto
 * di cui ogni fattore è positivo: lo è anche quello vuoto, che vale 1.
 * Non è una condizione necessaria: (-2)(-1) è positivo, ma qui non conta. */
static int ck_letter_positive(int v, long long from) {
    CkVar x = ck_vars[v];
    long long last = x.dilation * from + x.offset, where;
    if (x.kind == CK_VAR_EXP && x.prime) return 1;
    if (x.kind != CK_VAR_BIG || x.node->kind != CK_PROD) return 0;
    if (last - x.lower >= CK_MAX_UNROLL || x.dilation > CK_MAX_EXTRA) return 0;

    /* I fattori di indice fino ad a from + r, uno per uno: numeri positivi. */
    for (long long k = x.lower; k <= last && ck_status == CK_ACCEPTED; k++) {
        CkRat value = ck_eval_body(x.node, ck_rat_int(k));
        if (!ck_poly_is_constant(value.num) || !ck_poly_is_constant(value.den) || value.num.count == 0) return 0;
        if (ck_num_sign(value.num.term[0].coef) * ck_num_sign(value.den.term[0].coef) < 0) return 0;
    }

    /* Gli altri hanno indice a n + r - i, con n >= from + 1 e i da 0 ad
     * a - 1, come in 9b. Il fattore è una frazione N/Q in n, positiva dove
     * N Q > 0: è la condizione di 15b-5 con U = 1, V = 0, P = N Q, stretta. */
    for (long long i = 0; i < x.dilation && ck_status == CK_ACCEPTED; i++) {
        CkRat term = ck_eval_term(x.node, x.dilation, x.offset - i);
        CkUni side[3];
        side[0].degree = 0;
        side[0].c[0] = ck_num_int(1);
        side[1].degree = -1;
        if (!ck_uni_in_n(ck_poly_mul(term.num, term.den), &side[2]) || ck_step_signs(side, from + 1, 1, &where) != 1) return 0;
    }
    return ck_status == CK_ACCEPTED;
}

/* 15b. I controlli da 15b-1 a 15b-5 di una disuguaglianza: now e next sono
 * D(n) e D(n+1), step i valori di U, V, P e T calcolati in n. */
static void ck_verify_inequality(const CkCertificate *cert, CkRat now, CkRat next, const CkRat *step) {
    static _Thread_local char text[160];
    int strict = cert->relation == 2;
    long long where = 0;

    /* 15b-3. T, un solo termine positivo di lettere positive: numeratore e
     * denominatore. */
    const CkPoly part[2] = {step[3].num, step[3].den};
    if (part[0].count != 1 || part[1].count != 1 ||
        ck_num_sign(part[0].term[0].coef) * ck_num_sign(part[1].term[0].coef) <= 0) {
        ck_reject("T non è un solo termine positivo, cioè un prodotto di quantità positive");
        return;
    }
    for (int j = 0; j < 2; j++)
        for (int v = 0; v < ck_var_count && ck_status == CK_ACCEPTED; v++)
            if (part[j].term[0].e[v] && !ck_letter_positive(v, cert->start)) {
                if (ck_status == CK_ACCEPTED) ck_unsupported("non so stabilire che T è positivo per ogni n del passo");
                return;
            }

    /* 15b-2. U, V e P, polinomi nella sola n: il numeratore diviso per il
     * denominatore, che deve essere un numero. */
    CkUni side[3];
    for (int i = 0; i < 3 && ck_status == CK_ACCEPTED; i++) {
        CkRat r = step[i];
        int plain = ck_poly_is_constant(r.den) && r.den.count > 0 &&
                    ck_uni_in_n(ck_poly_mul(r.num, ck_poly_number(ck_num_inv(r.den.term[0].coef))), &side[i]);
        if (!plain && ck_status == CK_ACCEPTED) ck_reject("U, V e P devono essere polinomi nella sola variabile di induzione");
    }
    if (ck_status != CK_ACCEPTED) return;

    /* 15b-1. I casi da b a s, con i numeri. */
    for (long long c = cert->base; c <= cert->start; c++) {
        ck_numeric = 1;
        ck_point = c;
        CkRat value = ck_rat_add(ck_eval(cert->left), ck_eval(cert->right), 1);
        ck_numeric = 0;
        if (ck_status != CK_ACCEPTED) return;
        if (!ck_poly_is_constant(value.num) || !ck_poly_is_constant(value.den)) {
            ck_unsupported("non so stabilire il segno di un caso controllato uno per uno: non è un numero");
            return;
        }
        int sign = value.num.count ? ck_num_sign(value.num.term[0].coef) * ck_num_sign(value.den.term[0].coef) : 0;
        if (sign < 0 || (strict && sign == 0)) {
            snprintf(text, sizeof text, "la disuguaglianza non vale per %c = %lld, un caso controllato uno per uno", cert->variable, c);
            ck_reject(text);
            return;
        }
    }

    /* 15b-4. U D(n+1) = V D(n) + P T. */
    CkRat left = ck_rat_mul(step[0], next), right = ck_rat_add(ck_rat_mul(step[1], now), ck_rat_mul(step[2], step[3]), 0);
    if (ck_rat_add(left, right, 1).num.count != 0) {
        if (ck_status == CK_ACCEPTED) ck_reject("il passo induttivo non vale: U D(n+1) e V D(n) + P T sono diversi");
        return;
    }

    /* 15b-5. */
    int answer = ck_step_signs(side, cert->start, strict, &where);
    if (answer < 0 && ck_status == CK_ACCEPTED) ck_unsupported("troppi valori di n da provare uno per uno per i segni del passo induttivo");
    if (answer == 0) {
        snprintf(text, sizeof text, "il passo induttivo non vale per %c = %lld: U, V e P non hanno i segni che servono", cert->variable, where);
        ck_reject(text);
    }
}

/* Ritorna L - R con la variabile di induzione che vale n + shift. */
static CkRat ck_difference(const CkCertificate *cert, long long shift) {
    ck_numeric = 0;
    ck_shift = shift;
    return ck_rat_add(ck_eval(cert->left), ck_eval(cert->right), 1);
}

/* Fa i conti del certificato e i suoi controlli. È chiamata due volte: la
 * prima con ck_trial a 1, solo per fissare i riferimenti (capitolo 7). */
static void ck_verify(const CkCertificate *cert) {
    /* I fattori suggeriti per i logaritmi (8g): polinomi non costanti. Sono
     * solo suggerimenti: uno sbagliato non divide nulla e non ha effetto. */
    ck_numeric = 0;
    ck_shift = 0;
    ck_brick_count = 0;
    for (int i = 0; i < cert->bricks && ck_status == CK_ACCEPTED; i++) {
        CkRat brick = ck_eval(cert->brick[i]);
        CkNum lead;
        if (!ck_poly_is_constant(brick.den) || ck_poly_is_constant(brick.num)) { ck_reject("una voce brick non è un polinomio non costante"); return; }
        ck_bricks[ck_brick_count++] = ck_poly_monic(brick.num, &lead);
    }

    /* D(n) = N0/D0, D(n+1) = N1/D1, W = Wn/Wd; per una disuguaglianza U,
     * V, P e T al posto di W (15b). */
    CkRat now = ck_difference(cert, 0), next = ck_difference(cert, 1), factor = ck_rat_int(0), step[4];
    ck_shift = 0;
    if (cert->relation)
        for (int i = 0; i < 4; i++) step[i] = ck_eval(cert->step[i]);
    else
        factor = ck_eval(cert->factor);

    /* G: i denominatori, le espressioni "generic", e le lettere p^n con p
     * primo, che non valgono mai zero. Una "generic" deve essere un
     * polinomio non nullo nei soli parametri: è un'ipotesi in più del
     * teorema, e non deve poter nascondere una condizione su n. */
    CkPoly nonzero = ck_poly_mul(now.den, next.den);
    for (int i = 0; i < cert->generics && ck_status == CK_ACCEPTED; i++) {
        CkRat g = ck_eval(cert->generic[i]);
        int plain = g.num.count > 0;
        for (int v = 0; v < ck_var_count; v++)
            if ((ck_vars[v].kind != CK_VAR_LETTER || ck_vars[v].name == ck_variable) && (ck_poly_uses(g.num, v) || ck_poly_uses(g.den, v))) plain = 0;
        if (!plain) { ck_reject("una voce generic non è un'espressione non nulla nei soli parametri"); return; }
        nonzero = ck_poly_mul(nonzero, g.num);
    }
    for (int v = 0; v < ck_var_count; v++)
        if (ck_vars[v].kind == CK_VAR_EXP && ck_vars[v].prime) nonzero = ck_poly_mul(nonzero, ck_poly_variable(v));

    /* Caso base: con n = base, e i parametri come lettere. */
    ck_numeric = 1;
    ck_point = cert->base;
    CkRat start = ck_rat_add(ck_eval(cert->left), ck_eval(cert->right), 1);
    ck_numeric = 0;
    if (cert->defined) ck_defined_divisors(cert);
    if (ck_trial || ck_status != CK_ACCEPTED) return;

    /* Le lettere stanno per quantità vere solo se queste esistono per ogni
     * n dal caso base in su: una somma fino a un estremo almeno pari a
     * quello inferiore meno uno (la somma vuota), un termine di successione
     * di indice non negativo. */
    for (int v = 0; v < ck_var_count; v++) {
        const CkVar *x = &ck_vars[v];
        long long first = x->dilation * cert->base + x->offset;
        if ((x->kind == CK_VAR_BIG && first < x->lower - 1) || (x->kind == CK_VAR_SEQ && first < 0)) {
            ck_unsupported("una somma o una successione comincia dopo il suo ultimo termine, nel caso base");
            return;
        }
    }

    /* Una disuguaglianza ha i suoi controlli (15b), poi la voce "defined". */
    if (cert->relation) {
        ck_verify_inequality(cert, now, next, step);
        if (cert->defined && ck_status == CK_ACCEPTED) ck_defined_decide();
        return;
    }

    /* Controllo 1. */
    if (start.num.count != 0) { ck_reject("il caso base non vale: i due membri sono diversi"); return; }

    /* Con "recurrence": i valori iniziali, C(i0 + j) uguale al valore j. */
    for (int j = 0; cert->recurrence && j < cert->order && ck_status == CK_ACCEPTED; j++) {
        ck_numeric = 1;
        ck_point = cert->first + j;
        CkRat value = ck_rat_add(ck_eval(cert->closed), ck_eval(cert->initial[j]), 1);
        ck_numeric = 0;
        if (ck_status == CK_ACCEPTED && value.num.count != 0) { ck_reject("un valore iniziale non è quello della formula C"); return; }
    }

    /* Controllo 2: N1 D0 Wd = Wn N0 D1. */
    CkPoly left = ck_poly_mul(ck_poly_mul(next.num, now.den), factor.den);
    CkPoly right = ck_poly_mul(ck_poly_mul(factor.num, now.num), next.den);
    if (ck_status == CK_ACCEPTED && !ck_poly_equal(left, right)) { ck_reject("il passo induttivo non vale: il fattore non lega i due membri"); return; }

    /* Controllo 3: Wd divide una potenza di G.
     *
     * La lettera s vale 1 per n pari e -1 per n dispari, e mai altro: il
     * controllo si fa due volte, con il numero al posto di s. Così restano
     * polinomi veri, senza la regola s^2 = 1, per i quali la divisione è
     * quella di scuola. Se con uno dei due valori Wd diventa il polinomio
     * nullo, si annulla per metà degli n: respinto. */
    for (int sign = 1; sign >= -1 && ck_status == CK_ACCEPTED; sign -= 2) {
        CkPoly below = ck_poly_at_sign(factor.den, sign), factors = ck_poly_at_sign(nonzero, sign);
        CkPoly power = ck_poly_number(ck_num_int(1));
        int divides = 0;
        for (int j = 0; j <= CK_MAX_NONZERO && below.count > 0 && !divides && ck_status == CK_ACCEPTED; j++) {
            divides = ck_poly_divides(below, power, NULL);
            power = ck_poly_mul(power, factors);
        }
        if (ck_status == CK_ACCEPTED && !divides) ck_reject("il fattore ha un denominatore che può annullarsi dove l'enunciato è definito");
    }

    /* La voce "defined", per ultima: prima ciò che vale per ogni valore dei
     * parametri, poi ciò che vale nel punto. */
    if (cert->defined && ck_status == CK_ACCEPTED) ck_defined_decide();
}

/* Prepara il controllo di un certificato che comincia in text, con il
 * budget steps (vedi ck_check()): libera ciò che il precedente ha lasciato
 * e azzera lo stato. */
static void ck_begin(const char *text, long long steps) {
    ck_eval_limit = steps > 0 ? steps : CK_MAX_EVAL;
    ck_model_clear();
    ck_structure_clear();
    ck_r_clear();
    ck_status = CK_ACCEPTED;
    ck_reason = "";
    ck_used = 0;
    /* Gli indici delle indeterminate e i loro polinomi appartengono alla
     * stessa arena del certificato. Riutilizzarli dopo ck_used=0 farebbe
     * dipendere il dominio e il budget di una prova da quella precedente. */
    ck_var_count = 0;
    ck_sign_var = -1;
    ck_variable = 0;
    ck_numeric = ck_shift = ck_trial = 0;
    ck_sequence_count = 0;
    ck_env_count = 0;
    ck_depth = 0;
    ck_fixed_count = ck_fixing = ck_recording = ck_divisor_count = 0;
    ck_real = 0;
    ck_a_active = 0;
    ck_cursor = text;
}

/* Libera ciò che il controllo ha preso sullo heap. */
static void ck_finish(void) {
    ck_model_clear();
    ck_structure_clear();
    ck_r_clear();
}

/* Controlla il certificato che comincia in *text e porta *text subito dopo
 * il suo "end". Ritorna la risposta, e mette in *why il motivo quando non è
 * CK_ACCEPTED. steps è il budget del ricalcolo sui modelli (ck_eval_limit):
 * quanti elementi i quantificatori possono provare; zero, o meno, chiede
 * quello consueto, CK_MAX_EVAL. È la sola funzione che chi include questo
 * file deve chiamare per un controllo. (Chi scrive un certificato
 * arithmetic, 20f, può volere le clausole da cui il controllo parte: le
 * trova con ck_begin(), ck_a_read() e ck_finish(), e nessuna risposta di
 * questo file dipende da come le ha usate.) */
static CkAnswer ck_check(const char **text, const char **why, long long steps) {
    CkCertificate cert;
    ck_begin(*text, steps);
    ck_read_certificate(&cert);
    *text = ck_cursor;

    /* Un enunciato sugli insiemi si decide con un conto suo. */
    if (ck_status == CK_ACCEPTED && cert.sets) ck_check_sets(cert.sets);

    /* Un'induzione: la valutazione di prova e quella vera. Tra l'una e
     * l'altra restano le indeterminate con i loro riferimenti; i polinomi si
     * ricalcolano. */
    for (int pass = 0; pass < 2 && ck_status == CK_ACCEPTED && !cert.sets && !cert.checked; pass++) {
        ck_trial = pass == 0;
        if (pass == 0) {
            ck_var_count = 0;
            ck_sign_var = -1;
            ck_variable = cert.variable;
            ck_var_letter(ck_variable);
        }
        ck_verify(&cert);
    }
    *why = ck_reason;
    ck_finish();
    return ck_status;
}

/* =============================================================================
 * 16. MAIN
 * ============================================================================
 *
 * Il verificatore come programma a sé: legge un file di certificati, uno
 * dopo l'altro, e dice di ognuno se lo accetta. Il codice di uscita è 0 se
 * li ha accettati tutti e ce n'era almeno uno, 1 altrimenti, 2 se il file
 * non si legge o la riga di comando è sbagliata. Chi include questo file
 * definisce CK_NO_MAIN, e usa solo ck_check().
 *
 *     checker FILE                     controlla i certificati di FILE
 *     checker --model-steps N FILE     con N elementi provati dai
 *                                      quantificatori, al più, ricalcolando
 *                                      ogni modello (100.000.000 di default)
 */

#ifndef CK_NO_MAIN
int main(int argc, char **argv) {
    int accepted = 0, others = 0;
    long long steps = 0;

    /* --model-steps N: un intero positivo scritto con sole cifre, che stia
     * in un long long con un posto libero per il confronto "oltre il budget". */
    if (argc == 4 && strcmp(argv[1], "--model-steps") == 0) {
        const char *digit = argv[2];
        for (; *digit >= '0' && *digit <= '9' && steps < (LLONG_MAX - 9) / 10; digit++) steps = 10 * steps + (*digit - '0');
        if (*digit || steps == 0) { fprintf(stderr, "budget positivo non rappresentabile: %s\n", argv[2]); return 2; }
        argv += 2;
        argc -= 2;
    }
    if (argc != 2) { fprintf(stderr, "uso: checker [--model-steps N] <file di certificati>\n"); return 2; }

    /* Tutto il file in memoria, con uno zero in fondo. */
    FILE *in = fopen(argv[1], "rb");
    long size = -1;
    if (in && fseek(in, 0, SEEK_END) == 0) size = ftell(in);
    char *text = size < 0 ? NULL : malloc((size_t)size + 1);
    if (!text || fseek(in, 0, SEEK_SET) != 0 || fread(text, 1, (size_t)size, in) != (size_t)size) {
        fprintf(stderr, "non riesco a leggere %s\n", argv[1]);
        return 2;
    }
    fclose(in);
    text[size] = 0;

    /* Il testo si legge fino al primo zero: un file che ne contiene uno in
     * mezzo verrebbe controllato solo in parte, senza dirlo. */
    if (strlen(text) != (size_t)size) { fprintf(stderr, "%s contiene un byte nullo: non è un file di certificati\n", argv[1]); return 2; }

    /* Un certificato dopo l'altro. Dopo uno scritto male si riparte dal
     * prossimo "certificate". */
    const char *cursor = text;
    for (int number = 1; ; number++) {
        const char *why, *here = strstr(cursor, "certificate");
        if (!here) break;
        cursor = here;
        CkAnswer answer = ck_check(&cursor, &why, steps);
        if (cursor == here) cursor = here + 1;
        if (answer == CK_ACCEPTED) { printf("%4d. ACCETTATO\n", number); accepted++; }
        else { printf("%4d. %s: %s\n", number, answer == CK_REJECTED ? "RESPINTO" : "NON CONTROLLABILE", why); others++; }
    }
    printf("Riepilogo: %d certificati accettati, %d no.\n", accepted, others);
    free(text);

    /* Un file senza certificati non è un successo: non ha dimostrato nulla. */
    return (accepted > 0 && others == 0) ? 0 : 1;
}
#endif
