/* =============================================================================
 * output.c: la generazione del documento finale
 * =============================================================================
 *
 * COSA FA
 *
 * Scrive il risultato del programma come documento: per ogni enunciato letto
 * la formula, poi la dimostrazione o le soluzioni che il motore ha trovato,
 * oppure il verdetto quando una dimostrazione non c'è, e sotto il grafico
 * quando il motore ne ha fatto uno. Il documento è un file LaTeX, con il
 * preambolo di tests/all.tex; su richiesta lo fa compilare in PDF.
 * Negli studi di funzione raccoglie gli esercizi sotto i titoli del percorso
 * e chiude con la curva cartesiana che il motore ha ricontrollato.
 *
 * Qui non si decide nulla e non si calcola nulla: si riporta ciò che il
 * motore ha già stabilito e ricontrollato. Se scrivere un risultato
 * richiedesse un conto, quel conto va fatto nel motore, dove viene
 * verificato, e consegnato qui come testo.
 *
 * COME È FATTO
 *
 * Due file, scritti insieme. Il documento .tex, una riga alla volta, con
 * fprintf. E il PDF dei grafici, che ha lo stesso nome con "-plots.pdf" in
 * fondo e una pagina per grafico: lo scrive plot.c, e il documento include
 * ogni pagina con \includegraphics. Il PDF dei grafici si apre al primo
 * grafico, così un documento senza grafici non lascia un file vuoto accanto.
 *
 * L'unica cosa che qui si sceglie è la disposizione delle formule: una
 * troppo larga per stare in una riga (una derivata non semplificata, un
 * intervallo con estremi di sedici cifre) va in evidenza, e \fitmath la
 * rimpicciolisce se ancora non ci sta (put_proof()). Il testo della formula
 * resta quello del motore.
 *
 * PERCHÉ IL PDF FINALE PASSA DA LATEX
 *
 * I grafici sono linee e poche scritte, e plot.c li scrive in PDF da solo.
 * Il documento invece è fatto di formule: comporle (frazioni, radici, indici,
 * allineamenti, andate a capo) è il mestiere di un compilatore LaTeX, e
 * riscriverne uno non sarebbe codice minimale. Per questo il PDF finale si
 * ottiene chiamando un compilatore già installato, l'unica cosa esterna su
 * cui il programma si appoggia; senza, resta il documento .tex, completo.
 *
 * LA SPIEGAZIONE
 *
 * Di un enunciato di cui il motore ha registrato i passaggi (capitolo 40 di
 * main.c) il documento non riporta solo la dimostrazione: prima spiega, come
 * alla lavagna. Che cosa si chiede, la figura, poi un passo alla volta, e in
 * fondo la dimostrazione di sempre, in piccolo, come registro. È ciò che
 * --full-proofs conserva integralmente. Con --proofs si stampa il cammino
 * scelto per le derivate, la tabella completa delle soluzioni razionali
 * certificate o il rinvio a una tabella già letta. Dove il motore non ha
 * registrato nulla, la voce resta quella di prima, carattere per carattere;
 * e così tutto il documento con --plain-proofs, che non fa registrare
 * nulla (main(), capitolo 23): qui non c'è un secondo modo di scrivere, c'è
 * la stessa funzione che riceve una spiegazione vuota.
 *
 * Il motore consegna dati: passi con un tipo e delle formule, e una tabella
 * di segni. Qui ogni tipo di passo ha la sua frase, sempre la stessa
 * (capitolo 41): nessuna frase è scritta per un esercizio, e nessun numero
 * viene calcolato. La lingua è quella del resto del documento.
 *
 * COME STA NEL PROGRAMMA
 *
 * È un volume dello stesso libro di main.c, che lo include dopo il suo
 * capitolo 20. Usa ciò che main.c ha già presentato: il verdetto (capitolo
 * 13), la riga che lo riassume, verdict_line() (capitolo 20), e la
 * spiegazione (capitolo 40). Di plot.c usa l'apertura del PDF e l'aggiunta
 * di una pagina. I capitoli hanno i numeri 41 e 22: la numerazione è una
 * sola per main.c, parser.c e output.c, e il 41, nato dopo, sta prima
 * perché il 22 lo usa.
 *
 * INDICE DEI CAPITOLI
 *
 *   41. La spiegazione scritta
 *   22. Il documento finale
 */

/* =============================================================================
 * 41. LA SPIEGAZIONE SCRITTA
 * ============================================================================
 *
 * Trasforma in testo la spiegazione che il motore ha registrato (Explanation,
 * capitolo 40): una frase per ogni tipo di passo, e la tabella dei segni
 * come tabella. Le formule sono quelle dei passi, copiate; di suo questo
 * capitolo mette le parole, la numerazione dei passi e la disposizione
 * (quante colonne di tabella per riga).
 *
 * È diviso in due funzioni perché in mezzo va la figura, che è del capitolo
 * 22: put_explanation_opening() dice che cosa si chiede (e per un'induzione
 * mostra subito i primi valori, in una tabellina), poi viene il grafico,
 * poi put_explanation_steps() fa il resto. Si parte dal problema, da un
 * esempio e dal disegno; il meccanismo viene dopo.
 *
 * Un integrale ha i passi dei libri, uno per metodo (30c-11): la
 * linearità, un fattore costante, una sostituzione (che cosa si pone, il
 * differenziale, il nuovo integrale) e il ritorno alla variabile di prima,
 * le parti con la loro formula, la scrittura come somma di termini, la
 * riduzione di P/\sqrt{Q}; per una funzione razionale (30d-7) il
 * denominatore in fattori, la divisione, il metodo di Hermite, i fratti
 * semplici. Le primitive che si sanno vanno in un elenco, un integrale più
 * piccolo comincia con il suo testo e finisce con la sua primitiva, e in
 * fondo la risposta e F(b) - F(a). Anche qui nessun conto: la frase cambia
 * con i campi del passo (il tipo di sostituzione, il segno del
 * discriminante, se un fratto ha la parte costante), e i numeri sono
 * quelli del passo; ogni formula è scritta nella variabile del suo
 * integrale (ExplainStep.letter).
 *
 * Un sistema lineare (33e-1) ha la matrice completa nell'apertura, poi una
 * riga per colonna lavorata, con le sue operazioni sulle righe e la matrice
 * che danno, il ritorno alle equazioni (la riga 0 = c, oppure le equazioni
 * risolte e le incognite libere) e l'insieme delle soluzioni. La verità di
 * un'affermazione è quella del verdetto, certificato: qui si riporta.
 *
 * Warning: le formule in evidenza usano \fitmath, definita nel preambolo
 * (document_open(), capitolo 22), e i segni \checkmark e \nexists di
 * amssymb, che il preambolo carica.
 */

/* Quante colonne della tabella dei segni si scrivono, al più, in una riga
 * del documento: di più, con intestazioni come -\frac{3}{2} < x < -1, non
 * starebbero nella pagina; una tabella più larga va a capo in più pezzi, e
 * \fitmath stringe quello che ancora non ci sta. */
#define TABLE_COLUMNS 6

/* Ritorna il sostegno da mettere in una casella con la formula text: una
 * riga invisibile, più alta se la formula ha una frazione, che tiene la
 * riga della tabella staccata da quelle accanto e dalle linee. */
static const char *table_strut(const char *text) {
    return strstr(text, "\\frac") ? "\\rule[-2.6ex]{0pt}{6.4ex}" : "\\rule[-1.4ex]{0pt}{4.4ex}";
}

/* Ritorna la frase che dice il piano di un integrale, dal suo primo passo
 * first: il metodo che lo ha risolto. */
static const char *integral_plan(const ExplainStep *first) {
    switch (first->kind) {
    case EXPLAIN_RATIONAL: case EXPLAIN_DIVISION: case EXPLAIN_HERMITE: case EXPLAIN_PARTIAL: case EXPLAIN_TRINOMIAL:
        return "The integrand is a quotient of two polynomials, a rational function. Every rational function has an antiderivative "
               "made of a polynomial, fractions, logarithms and arctangents, and one method always finds it: write the function as a "
               "sum of simple pieces whose antiderivatives are known, then add those up.";
    case EXPLAIN_LINEARITY:
        return "The integral of a sum is the sum of the integrals: each term is integrated on its own.";
    case EXPLAIN_CONSTANT_OUT:
        return "A constant factor comes out of the integral, and what is left is integrated.";
    case EXPLAIN_SUBSTITUTE:
        switch ((ExplainSubstitution)first->flag) {
        case EXPLAIN_SUBSTITUTE_PLAIN:
            return "The integrand contains a function together with its derivative, up to a constant factor: taking that function as "
                   "the new variable turns the integral into a simpler one.";
        case EXPLAIN_SUBSTITUTE_ROOT:
            return "The integrand contains a root of a first-degree polynomial: taking that root as the new variable removes it.";
        case EXPLAIN_SUBSTITUTE_LOGARITHM:
            return "The integrand is a function of the logarithm of the variable: taking the logarithm as the new variable, the "
                   "variable becomes an exponential.";
        case EXPLAIN_SUBSTITUTE_EXPONENTIAL:
            return "The integrand is built from one exponential: taking it as the new variable leaves a function without exponentials.";
        case EXPLAIN_SUBSTITUTE_TANGENT: case EXPLAIN_SUBSTITUTE_TANGENT_FULL:
            return "The integrand is a rational function of sine and cosine: a substitution with the tangent turns it into a rational "
                   "function of the new variable.";
        }
        break;
    case EXPLAIN_PARTS:
        return "The integrand is a product, and one of its factors becomes simpler when differentiated: integration by parts moves "
               "the derivative onto it.";
    case EXPLAIN_LINEARIZE:
        return "The integrand is made of powers of the variable, exponentials, sines and cosines: written as a sum of simple terms, "
               "each term is integrated on its own.";
    case EXPLAIN_REDUCTION:
        return "The integrand is a polynomial over the square root of a second-degree polynomial: a polynomial times the root is "
               "split off, and what is left gives an arcsine.";
    case EXPLAIN_PIECE:
        /* Più pezzi di fila: una somma di termini noti. */
        if (first[1].kind == EXPLAIN_PIECE)
            return "The integral of a sum is the sum of the integrals, and the antiderivative of each term is known.";
        switch ((ExplainPiece)first->flag) {
        case EXPLAIN_PIECE_POLYNOMIAL:
            return "The integrand is a polynomial: its antiderivative is found term by term.";
        case EXPLAIN_PIECE_BY_PARTS:
            return "The integrand is a power of the variable times an exponential, a sine or a cosine: each integration by parts "
                   "lowers the power by one.";
        case EXPLAIN_PIECE_CYCLIC:
            return "The integrand is an exponential times a sine or a cosine: two integrations by parts bring back the same integral.";
        case EXPLAIN_PIECE_ARCSINE:
            return "The integrand is a number over the square root of a second-degree polynomial that is positive between its roots: "
                   "completing the square gives an arcsine.";
        case EXPLAIN_PIECE_POWER:
            return "The integrand is a power of the variable, or of a first-degree polynomial, with an exponent that is not an "
                   "integer: the power rule gives its antiderivative.";
        default:
            return "The antiderivative of the integrand is one of the known ones.";
        }
    default:
        break;
    }
    return "";
}

/* Ritorna il passo della tabella dei giri (40h, h10), o NULL se la
 * condizione spiegata non è ristretta a un intervallo. */
static const ExplainStep *turns_step(const Explanation *explanation) {
    for (int s = 0; s < explanation->steps; s++)
        if (explanation->step[s].kind == EXPLAIN_TURNS) return &explanation->step[s];
    return NULL;
}

/* Scrive su out l'apertura della spiegazione: che cosa chiede l'enunciato,
 * con la condizione in evidenza, e il piano del lavoro. */
static void put_explanation_opening(FILE *out, const Explanation *explanation) {
    const ExplainStep *ask = &explanation->step[0];
    int x = explanation->variable;
    fprintf(out, "\\textbf{Worked solution.}\n\n");
    if (explanation->request == EXPLAIN_INDUCTION) {
        /* Che cosa si afferma, e subito i primi casi, in una tabellina: i
         * passi EXPLAIN_VALUE, che per questo put_explanation_steps() salta. */
        fprintf(out, "\\emph{What is claimed.} That for every integer $%c \\ge %s$\n\\[ \\fitmath{%s} \\]\nBoth sides are numbers that depend on $%c$. "
                     "Before proving anything, compute them for the first values of $%c$:\n\\[ \\begin{array}{c|cc}\n"
                     "%c & \\text{left side} & \\text{right side} \\\\ \\hline\n", x, ask->text[1], ask->text[0], x, x, x);
        for (int i = 1; i < explanation->steps; i++) {
            const ExplainStep *step = &explanation->step[i];
            if (step->kind == EXPLAIN_VALUE) fprintf(out, "%s%s & %s & %s \\\\\n", table_strut(step->text[1]), step->text[0], step->text[1], step->text[2]);
        }
        fprintf(out, "\\end{array} \\]\nIn every row the two sides are the same number. A table cannot reach every $%c$: the proof does.\n\n", x);
        return;
    }
    if (explanation->request == EXPLAIN_DERIVATIVE) {
        if (ask->count > 1) {
            fprintf(out, "We compute the derivative of order %d with respect to $%c$. At each step we differentiate the previous result.\n\\[ \\fitmath{%s} \\]\n",
                    ask->count, x, ask->text[0]);
            return;
        }
        fprintf(out, "\\emph{What is asked.} The derivative with respect to $%c$ of\n\\[ \\fitmath{%s} \\]\nthat is, the function that gives the slope of "
                     "its graph at each $%c$. The expression is built from smaller pieces, and each rule of differentiation gives the derivative "
                     "of a piece from the derivatives of the pieces inside it. So the plan is: start from the innermost pieces and work outwards, "
                     "one rule at a time.\n\n", x, ask->text[0], x);
        return;
    }
    if (explanation->request == EXPLAIN_DERIVATIVE_CLAIM) {
        if (ask->count > 1)
            fprintf(out, "\\emph{What is claimed.} That the derivative of order %d with respect to $%c$ of\n\\[ \\fitmath{%s} \\]\nis\n"
                         "\\[ \\fitmath{%s} \\]\nSo we compute it: at each step we differentiate the previous result, one rule at a time, "
                         "and at the end we compare the result with the formula of the statement.\n\n", ask->count, x, ask->text[0], ask->text[1]);
        else
            fprintf(out, "\\emph{What is claimed.} That the derivative with respect to $%c$ of\n\\[ \\fitmath{%s} \\]\nis\n\\[ \\fitmath{%s} \\]\n"
                         "So we differentiate: the expression is built from smaller pieces, and each rule of differentiation gives the derivative "
                         "of a piece from the derivatives of the pieces inside it. At the end we compare the result with the formula of the "
                         "statement.\n\n", x, ask->text[0], ask->text[1]);
        return;
    }
    if (explanation->request == EXPLAIN_ANTIDERIVATIVE) {
        fprintf(out, "\\emph{What is claimed.} That\n\\[ \\fitmath{F(%c) = %s} \\]\nis an antiderivative of\n\\[ \\fitmath{f(%c) = %s} \\]\n"
                     "that is, that the derivative of $F$ with respect to $%c$ is $f$ on every interval where both are defined. So we "
                     "differentiate $F$: it is built from smaller pieces, and each rule of differentiation gives the derivative of a piece "
                     "from the derivatives of the pieces inside it.\n\n", x, ask->text[0], x, ask->text[1], x);
        return;
    }
    if (explanation->request == EXPLAIN_INTEGRAL) {
        /* Il piano dipende dal primo passo, cioè dal metodo che ha risolto
         * l'integrale chiesto. */
        const ExplainStep *first = &explanation->step[1];
        if (ask->text[1])
            fprintf(out, "\\emph{What is asked.} The integral from $%s$ to $%s$ of\n\\[ \\fitmath{f(%c) = %s} \\]\n", ask->text[1], ask->text[2], x, ask->text[0]);
        else if (ask->flag)
            fprintf(out, "\\emph{What is asked.} An integral of\n\\[ \\fitmath{f(%c) = %s} \\]\nthat is improper: its value comes from an antiderivative "
                         "$F$, a function whose derivative with respect to $%c$ is $f$, and from the limits of $F$ at the ends of the interval.\n",
                    x, ask->text[0], x);
        else
            fprintf(out, "\\emph{What is asked.} An antiderivative of\n\\[ \\fitmath{f(%c) = %s} \\]\nthat is, a function whose derivative with respect to $%c$ "
                         "is $f$.\n", x, ask->text[0], x);
        fprintf(out, "%s", integral_plan(first));
        if (ask->text[1]) fprintf(out, " The integral is then $F(%s) - F(%s)$, with $F$ the antiderivative.", ask->text[2], ask->text[1]);
        fprintf(out, "\n\n");
        return;
    }
    if (explanation->request == EXPLAIN_LIMIT) {
        /* Che cosa si afferma, poi il metodo: gli sviluppi un pezzo alla
         * volta (29r). */
        if (ask->flag == LIMIT_ASKED) fprintf(out, "\\emph{What is asked.} The limit\n\\[ \\fitmath{%s} \\]\n", ask->text[0]);
        else if (ask->flag == LIMIT_NONE) fprintf(out, "\\emph{What is claimed.} That the limit\n\\[ \\fitmath{%s} \\]\ndoes not exist.\n", ask->text[0]);
        else fprintf(out, "\\emph{What is claimed.} That\n\\[ \\fitmath{%s = %s} \\]\n", ask->text[0], ask->text[1]);
        fprintf(out, "Near the point each piece of the function is written as a polynomial in a small quantity plus a remainder, from the "
                     "innermost pieces outwards (Taylor's formula with Peano's remainder); the leading term of the whole function then gives "
                     "the limit. A remainder $o(t^{n})$ is a function that, divided by $t^{n}$, tends to $0$: it is negligible with respect "
                     "to every term written before it.\n\n");
        return;
    }
    if (explanation->request == EXPLAIN_SYSTEM) {
        /* Che cosa si chiede o si afferma, la matrice completa, e perché le
         * operazioni sulle righe non cambiano le soluzioni (33e-1). */
        if (ask->flag == LINEAR_ASKED)
            fprintf(out, "\\emph{What is asked.} Every $%s$ that satisfies all the equations of the system.\n", ask->text[1]);
        else
            fprintf(out, "\\emph{What is claimed.} That the vectors $%s$ that satisfy all the equations of the system %s the set written on the "
                         "right.\n", ask->text[1], ask->flag == LINEAR_EQ ? "are exactly those of" : "are not exactly those of");
        fprintf(out, "Each equation becomes a row of numbers: its coefficients, in the order of $%s$, then, after the bar, its right side. "
                     "The system becomes its augmented matrix\n\\[ \\fitmath{%s} \\]\nThree operations on the rows do not change the solutions, "
                     "because each of them can be undone: exchanging two rows, multiplying a row by a number other than $0$, and adding to a row "
                     "a multiple of another row. The plan is to use them, one column at a time, to reach a matrix from which the solutions can "
                     "be read at once (Gaussian elimination).\n\n", ask->text[1], ask->text[0]);
        return;
    }
    if (explanation->request == EXPLAIN_MATRIX) {
        /* Che cosa si chiede o si afferma, con le definizioni, e il piano:
         * un'operazione alla volta, dalla più interna (33e-2). */
        static const char *const relation[] = {[MATRIX_EQ] = "=", [MATRIX_NEQ] = "\\neq", [MATRIX_LT] = "<", [MATRIX_LE] = "\\le",
                                               [MATRIX_GT] = ">", [MATRIX_GE] = "\\ge"};
        int eliminations = 0;
        for (int i = 1; i < explanation->steps; i++) eliminations += explanation->step[i].kind == EXPLAIN_ELIMINATION;
        if (ask->flag == MATRIX_ASKED) fprintf(out, "\\emph{What is asked.} The value of\n\\[ \\fitmath{%s} \\]\n", ask->text[0]);
        else fprintf(out, "\\emph{What is claimed.} That\n\\[ \\fitmath{%s %s %s} \\]\n", ask->text[0], relation[ask->flag], ask->text[1]);
        if (ask->text[2]) fprintf(out, "where\n\\[ \\fitmath{%s} \\]\n", ask->text[2]);
        fprintf(out, "The plan is to compute the operations one at a time, from the innermost outwards, each from the values already "
                     "found.%s\n\n", eliminations ? " An inverse, a determinant or a rank comes from operations on the rows of a matrix, "
                                                     "one column at a time, as in Gaussian elimination." : "");
        return;
    }
    if (explanation->request == EXPLAIN_SOLVE)
        fprintf(out, "\\emph{What is asked.} Find every $%c$ in $%s$ for which this condition is true:\n\\[ \\fitmath{%s} \\]\n", x, ask->text[1], ask->text[0]);
    else if (explanation->equivalence)
        fprintf(out, "\\emph{What is claimed.} That for every $%c$ in $%s$ the condition\n\\[ \\fitmath{%s} \\]\nis true exactly when this one is:\n"
                     "\\[ \\fitmath{%s} \\]\nIn other words, that the second line describes the solutions of the first.\n",
                x, ask->text[1], ask->text[0], ask->text[2]);
    else
        fprintf(out, "\\emph{What is claimed.} That this condition is true for %s $%c$ in $%s$:\n\\[ \\fitmath{%s} \\]\n",
                explanation->request == EXPLAIN_FORALL ? "every" : "at least one", x, ask->text[1], ask->text[0]);
    /* Un dominio (40f): i due membri sono la stessa espressione, e il
     * piano è quello delle condizioni di esistenza. */
    if (explanation->steps > 1 && explanation->step[1].kind == EXPLAIN_DEFINED) {
        fprintf(out, "The two sides are the same expression, so wherever they have a value they are equal: the condition is true exactly "
                     "where the expression has a value. So the plan is: write the conditions for every piece of the expression to have a "
                     "value, solve each of them, and keep the values of $%c$ that satisfy them all.\n\n", x);
        return;
    }
    /* Con le funzioni goniometriche (40h) il piano passa da un giro e
     * dalla lettera t = \tan\frac{u}{2}. */
    for (int i = 1; i < explanation->steps; i++)
        if (explanation->step[i].kind == EXPLAIN_HALF_ANGLE && turns_step(explanation)) {
            /* Con le finestre (h10): prima la parte periodica, poi un giro
             * alla volta. */
            fprintf(out, "Some comparisons of the condition only keep $%c$ in an interval; the rest is made of goniometric functions, which "
                         "repeat when the angle grows by a full turn. So the plan is: study the rest on one turn, writing every function as a "
                         "fraction in one letter and looking at each piece between the points where its truth can change; then bring in the "
                         "interval one turn at a time, with a table that has a row for each turn.%s\n\n", x,
                    explanation->equivalence ? " The second condition is computed in each cell of that table, and the two must say the "
                                               "same everywhere." : "");
            return;
        } else if (explanation->step[i].kind == EXPLAIN_HALF_ANGLE) {
            fprintf(out, "The functions of the condition repeat when the angle grows by a full turn, so it is enough to study one turn and "
                         "then add the multiples of the period. On that turn every function is written as a fraction in one letter, and the "
                         "truth of the condition can change only where a side stops having a value or the two sides meet. So the plan is: "
                         "write everything with that letter, find those points, look at each piece between them, and go back to the angle.%s\n\n",
                    explanation->equivalence ? " The second condition is then computed at the angle of each piece, and the two must say the same "
                                               "everywhere." : "");
            return;
        }
    fprintf(out, "A comparison is true at a value of $%c$ only when both of its sides have a value there. Its truth can change only "
                 "where a side stops having a value or the two sides meet. So the plan is: find those points, then look at each "
                 "piece of the line between them.\n\n", x);
}

/* Scrive su out il titolo del prossimo passo, numerato: *number è il numero
 * dell'ultimo già scritto. */
static void put_step_title(FILE *out, int *number, const char *title) {
    fprintf(out, "\\emph{Step %d. %s}", ++*number, title);
}

/* Scrive su out, tra due $, l'elenco di formule text, separate da ",\ ",
 * con dopo ogni virgola un punto in cui LaTeX può andare a capo. Perché: una
 * formula in linea si spezza solo dopo una relazione o un'operazione, e un
 * elenco lungo, come i quattordici punti scritti come tangenti di una
 * tabella in t (40h, h11), uscirebbe dal margine. \allowbreak permette di
 * andare a capo senza cambiare ciò che si legge. */
static void put_formula_list(FILE *out, const char *text) {
    fputc('$', out);
    for (const char *comma; (comma = strstr(text, ",\\ ")) != NULL; text = comma + 3) fprintf(out, "%.*s,\\ \\allowbreak ", (int)(comma - text), text);
    fprintf(out, "%s$", text);
}

/* Scrive su out la tabella dei segni della spiegazione: una colonna per
 * ogni punto e per ogni intervallo, una riga per ogni fattore, poi le righe
 * dei confronti. Una tabella con più di TABLE_COLUMNS colonne si scrive in
 * più pezzi di larghezza simile, uno sotto l'altro, ognuno con le sue
 * intestazioni. */
static void put_explanation_table(FILE *out, const Explanation *explanation) {
    static const char *const sign[] = {"-", "0", "+", "\\nexists", ""};
    int pieces = (explanation->columns + TABLE_COLUMNS - 1) / TABLE_COLUMNS, width = (explanation->columns + pieces - 1) / pieces;
    /* Con la lettera t = \tan\frac{u}{2} (40h) le colonne sono in t, e
     * sotto ognuna c'è l'arco di u che le corrisponde. */
    int arcs = explanation->columns > 0 && explanation->arc[0], letter_of_columns = explanation->variable;
    for (int s = 0; s < explanation->steps; s++)
        if (explanation->step[s].kind == EXPLAIN_HALF_ANGLE) letter_of_columns = explanation->step[s].letter;
    for (int first = 0; first < explanation->columns; first += width) {
        int last = first + width < explanation->columns ? first + width : explanation->columns;
        fprintf(out, "\\[ \\fitmath{\\begin{array}{l|");
        for (int column = first; column < last; column++) fputc('c', out);
        fprintf(out, "}\n");

        /* Le intestazioni: una tabella senza punti ha una colonna sola. */
        for (int column = first; column < last; column++) {
            if (explanation->head[column]) fprintf(out, " & %s\\displaystyle {%s}", table_strut(explanation->head[column]), explanation->head[column]);
            else fprintf(out, " & \\text{every } %c", letter_of_columns);
        }
        if (arcs) {
            fprintf(out, " \\\\\n");
            for (int column = first; column < last; column++) fprintf(out, " & %s\\displaystyle {%s}", table_strut(explanation->arc[column]), explanation->arc[column]);
        }
        fprintf(out, " \\\\ \\hline\n");

        /* Le righe. Una linea separa i fattori da ciò che se ne ricava. */
        for (int l = 0; l < explanation->lines; l++) {
            const ExplainLine *line = &explanation->line[l];
            int truth = line->kind != EXPLAIN_LINE_FACTOR && line->kind != EXPLAIN_LINE_VALUE;
            if (l > 0 && line->kind != EXPLAIN_LINE_FACTOR && explanation->line[l - 1].kind == EXPLAIN_LINE_FACTOR) fprintf(out, "\\hline\n");
            /* \displaystyle: in una casella le frazioni sarebbero piccole.
             * Le graffe: dopo la riga invisibile di table_strut() un meno
             * iniziale sarebbe letto come sottrazione, con gli spazi di
             * un'operazione. */
            if (line->label) fprintf(out, "%s\\displaystyle {%s}", table_strut(line->label), line->label);
            else if (line->kind == EXPLAIN_LINE_CONDITION)
                fprintf(out, "\\text{%s}", turns_step(explanation) ? "without the interval" : explanation->equivalence ? "first condition" : "whole condition");
            else if (line->kind == EXPLAIN_LINE_CLAIM) fprintf(out, "\\text{second condition}");
            else fprintf(out, "\\text{the two agree}");
            for (int column = first; column < last; column++)
                fprintf(out, " & %s", truth ? (line->cell[column] ? "\\checkmark" : "\\times") : sign[line->cell[column] + 1]);
            fprintf(out, l + 1 < explanation->lines ? " \\\\\n" : "\n");
        }
        fprintf(out, "\\end{array}} \\]\n");
    }
    /* Una casella vuota c'è solo nella riga di un caso (40c). Con una
     * lettera nuova (40d) le righe in lei si calcolano nella x della
     * colonna. */
    int blank = 0;
    const ExplainStep *letter = NULL;
    for (int l = 0; l < explanation->lines; l++)
        for (int column = 0; column < explanation->columns; column++) blank |= explanation->line[l].kind == EXPLAIN_LINE_VALUE && explanation->line[l].cell[column] == EXPLAIN_OTHER_CASE;
    for (int s = 0; s < explanation->steps && !letter; s++)
        if (explanation->step[s].kind == EXPLAIN_LETTER) letter = &explanation->step[s];
    fprintf(out, "{\\small $+$, $-$, $0$: the sign of that line's expression in that column");
    if (letter) fprintf(out, ", with $%c = %s$ at the $%c$ of the column", letter->letter, letter->text[0], explanation->variable);
    if (arcs) fprintf(out, "; under each column of $t$, the arc of $u$ where $\\tan\\frac{u}{2}$ takes those values");
    /* La seconda condizione di un'equivalenza (40h) non si calcola in t:
     * si dice dove la si calcola. */
    if (arcs && explanation->equivalence && !turns_step(explanation))
        fprintf(out, "; the second condition is computed at the $%c$ of the angle under the column (on an arc, of the value of $t$ tried "
                     "there), trying the integers $k$ near it", explanation->variable);
    fprintf(out, "; $\\nexists$: it has no value there; %s$\\checkmark$: true; $\\times$: false.}\n\n", blank ? "a blank: another case holds there; " : "");
}

/* Scrive su out la tabella dei giri (40h, h10): una riga per giro, con il
 * tratto di x che il giro copre, e in un'equivalenza una seconda riga per
 * la seconda condizione; una colonna per ogni colonna della tabella dei
 * segni, con il suo arco di u, più u = \pi. Come la tabella dei segni, con
 * molte colonne si scrive in più pezzi, uno sotto l'altro. */
static void put_turns_table(FILE *out, const Explanation *explanation, const ExplainStep *step) {
    int columns = explanation->columns + 1, pieces = (columns + TABLE_COLUMNS - 1) / TABLE_COLUMNS, width = (columns + pieces - 1) / pieces;
    for (int first = 0; first < columns; first += width) {
        int last = first + width < columns ? first + width : columns;
        fprintf(out, "\\[ \\fitmath{\\begin{array}{l|");
        for (int column = first; column < last; column++) fputc('c', out);
        fprintf(out, "}\n");
        for (int column = first; column < last; column++) {
            const char *arc = column < explanation->columns ? explanation->arc[column] : "u = \\pi";
            fprintf(out, " & %s\\displaystyle {%s}", table_strut(arc), arc);
        }
        fprintf(out, " \\\\ \\hline\n");
        for (int j = 0; j < explanation->turns; j++)
            for (int member = 0; member < (step->flag ? 2 : 1); member++) {
                if (member) fprintf(out, "\\quad\\text{second}");
                else fprintf(out, "%s\\displaystyle {%s}", table_strut(explanation->turn_head[j]), explanation->turn_head[j]);
                for (int column = first; column < last; column++)
                    fprintf(out, " & %s", explanation->turn_cell[j][column][member] ? "\\checkmark" : "\\times");
                fprintf(out, j + 1 < explanation->turns || member + 1 < (step->flag ? 2 : 1) ? " \\\\\n" : "\n");
            }
        fprintf(out, "\\end{array}} \\]\n");
    }
    fprintf(out, "{\\small Each row is a turn, named by the values of $%c$ it covers; the first row stands for every turn before it, and the "
                 "last for every turn after it. Under each arc of $u$, the whole condition at the $%c$ of that arc in that turn%s; "
                 "$\\checkmark$: true; $\\times$: false.}\n\n", explanation->variable, explanation->variable,
            step->flag ? ", and on the line below the second condition" : "");
}

/* La frase di ogni regola di derivazione (DerivativeRule, 27n), e per
 * RULE_FUNCTION quella di ogni funzione (Function): la regola generale,
 * scritta con u, v e c, mai con l'espressione dell'esercizio. Le formule
 * sono quelle di 27c-27f, in testa al capitolo 27 di main.c.
 *
 * Warning: se aggiungi una regola o una funzione a derive(), aggiungi qui la
 * sua frase. */
static const char *const derivative_rule[] = {
    [RULE_SUM] = "term by term: the derivative of a sum is the sum of the derivatives",
    [RULE_FACTOR] = "a constant factor stays in front: $(c\\,u)' = c\\,u'$",
    [RULE_PRODUCT] = "product rule: $(u\\,v)' = u'v + u\\,v'$",
    [RULE_QUOTIENT] = "quotient rule: $\\left(\\frac{u}{v}\\right)' = \\frac{u'v - u\\,v'}{v^{2}}$",
    [RULE_POWER] = "power rule: $(u^{c})' = c\\,u^{c-1}u'$",
    [RULE_EXPONENTIAL] = "exponential rule: $(c^{u})' = c^{u}\\ln c\\cdot u'$",
    [RULE_TOWER] = "written as $e^{v \\ln u}$: $(u^{v})' = u^{v}\\left(v'\\ln u + \\frac{v\\,u'}{u}\\right)$",
};
static const char *const function_rule[] = {
    [FN_FACT] = "", [FN_BINOM] = "",
    [FN_SIN] = "$(\\sin u)' = \\cos u\\cdot u'$",
    [FN_COS] = "$(\\cos u)' = -\\sin u\\cdot u'$",
    [FN_TAN] = "$(\\tan u)' = \\frac{u'}{\\cos^{2} u}$",
    [FN_COT] = "$(\\cot u)' = -\\frac{u'}{\\sin^{2} u}$",
    [FN_ARCTAN] = "$(\\arctan u)' = \\frac{u'}{1 + u^{2}}$",
    [FN_LN] = "$(\\ln u)' = \\frac{u'}{u}$",
    [FN_LOG] = "$\\log_{b} u = \\frac{\\ln u}{\\ln b}$, and $(\\ln u)' = \\frac{u'}{u}$",
    [FN_ROOT] = "$(\\sqrt[m]{u})' = \\frac{\\sqrt[m]{u}\\,u'}{m\\,u}$",
    [FN_ABS] = "$|u|' = \\frac{u'u}{|u|}$",
    [FN_ARCSIN] = "$(\\arcsin u)' = \\frac{u'}{\\sqrt{1 - u^{2}}}$",
    [FN_ARCCOS] = "$(\\arccos u)' = -\\frac{u'}{\\sqrt{1 - u^{2}}}$",
    [FN_ARCCOT] = "$(\\arccot u)' = -\\frac{u'}{1 + u^{2}}$",
};

/* La frase di ogni regola con cui una riga dello svolgimento di un limite
 * viene dalle righe dei suoi pezzi (ExpandRule, 29r), e per
 * EXPAND_FUNCTION quella di ogni funzione (Function): la formula di Taylor
 * nel punto 0, che il conto usa dopo aver tolto all'argomento il suo limite
 * (le formule di addizione, o il termine principale, fanno il resto: 29e).
 *
 * Warning: se aggiungi una regola a ExpandRule, o una funzione a
 * limit_call(), aggiungi qui la sua frase. */
static const char *const expansion_rule[] = {
    [EXPAND_POLYNOMIAL] = "a polynomial: powers and products carried out",
    [EXPAND_SUM] = "the lines of its terms, added term by term",
    [EXPAND_PRODUCT] = "the product of the lines of its factors, up to the order of the remainder",
    [EXPAND_QUOTIENT] = "the quotient of the lines of numerator and denominator: the leading term of the denominator comes out, "
                        "and $\\frac{1}{1 + w} = 1 - w + w^{2} - \\dots$ for $w \\to 0$",
    [EXPAND_POWER] = "a power: the leading term comes out, and $(1 + w)^{q} = 1 + q\\,w + \\frac{q(q - 1)}{2}\\,w^{2} + \\dots$ for $w \\to 0$",
    [EXPAND_EXPONENTIAL] = "an exponential: $c^{u} = e^{u \\ln c}$, and $e^{w} = 1 + w + \\frac{w^{2}}{2} + \\dots$ for $w \\to 0$, "
                           "with $w$ the exponent minus its limit",
    [EXPAND_EXP_LOG] = "a power with the variable in the exponent: $f^{g} = e^{g \\ln f}$, with the line of $g \\ln f$ above, "
                       "and $e^{w} = 1 + w + \\frac{w^{2}}{2} + \\dots$ for $w \\to 0$, with $w$ the exponent minus its limit",
};
static const char *const function_expansion[] = {
    [FN_FACT] = "", [FN_BINOM] = "", [FN_ARCCOT] = "",
    [FN_SIN] = "Taylor: $\\sin w = w - \\frac{w^{3}}{6} + \\dots$ for $w \\to 0$, with the line of the argument",
    [FN_COS] = "Taylor: $\\cos w = 1 - \\frac{w^{2}}{2} + \\frac{w^{4}}{24} - \\dots$ for $w \\to 0$, with the line of the argument",
    [FN_TAN] = "Taylor: $\\tan w = w + \\frac{w^{3}}{3} + \\dots$ for $w \\to 0$, with the line of the argument",
    [FN_COT] = "$\\cot w = \\frac{1}{w} - \\frac{w}{3} - \\dots$ for $w \\to 0$, with the line of the argument",
    [FN_ARCTAN] = "Taylor: $\\arctan w = w - \\frac{w^{3}}{3} + \\dots$ for $w \\to 0$, with the line of the argument",
    [FN_LN] = "the leading term of the argument comes out, and $\\ln(1 + w) = w - \\frac{w^{2}}{2} + \\dots$ for $w \\to 0$",
    [FN_LOG] = "$\\log_{b} u = \\frac{\\ln u}{\\ln b}$, and $\\ln(1 + w) = w - \\frac{w^{2}}{2} + \\dots$ for $w \\to 0$",
    [FN_ROOT] = "a root is a power: the leading term comes out, and $(1 + w)^{\\frac{1}{m}} = 1 + \\frac{w}{m} + \\dots$ for $w \\to 0$",
    [FN_ABS] = "$|u| = u$ where $u > 0$ and $-u$ where $u < 0$: the sign of the leading term of the argument decides",
    [FN_ARCSIN] = "Taylor: $\\arcsin w = w + \\frac{w^{3}}{6} + \\dots$ for $w \\to 0$, with the line of the argument",
    [FN_ARCCOS] = "Taylor: $\\arccos w = \\frac{\\pi}{2} - w - \\frac{w^{3}}{6} - \\dots$ for $w \\to 0$, with the line of the argument",
};

/* La frase di ogni passaggio della catena di un passo induttivo
 * (ExplainRewrite, 40b). */
static const char *const rewrite_reason[] = {
    [REWRITE_SPLIT_SUM] = "split off the last term of the sum",
    [REWRITE_SPLIT_PRODUCT] = "split off the last factor of the product",
    [REWRITE_HYPOTHESIS] = "inductive hypothesis",
    [REWRITE_EXPAND] = "carry out the operations",
};

/* Scrive su out text, tra parentesi se serve (needs_parentheses(), nel
 * capitolo 30 di main.c): dopo un segno di integrale o accanto a un
 * fattore. */
static void put_grouped(FILE *out, const char *text) {
    fprintf(out, needs_parentheses(text) ? "\\left(%s\\right)" : "%s", text);
}

/* Scrive su out la riga di un pezzo (EXPLAIN_PIECE) nella variabile v: la
 * sua primitiva e perché. */
static void put_piece(FILE *out, const ExplainStep *step, int v) {
    const char *why = "";
    switch ((ExplainPiece)step->flag) {
    case EXPLAIN_PIECE_POLYNOMIAL:
        fprintf(out, "\\item $\\displaystyle \\int ");
        put_grouped(out, step->text[0]);
        fprintf(out, " \\, d%c = %s$, term by term, since $\\int %c^{k}\\,d%c = \\frac{%c^{k+1}}{k+1}$.\n", v, step->text[1], v, v, v);
        return;
    case EXPLAIN_PIECE_LINEAR:
        fprintf(out, "\\item $\\displaystyle \\int %s \\, d%c = %s$, since the derivative of $\\ln|u|$ is $\\frac{u'}{u}$.\n", step->text[0], v, step->text[1]);
        return;
    case EXPLAIN_PIECE_QUADRATIC: {
        const char *rest = step->count < 0 ? "completing the square in the denominator, an arctangent"
                                           : "with the two roots of the denominator, the logarithm of a ratio";
        if (step->text[2] && !step->count)
            fprintf(out, "\\item For $\\displaystyle %s$ the numerator is a multiple of the derivative of the denominator:\n"
                         "\\[ \\fitmath{%s = %s} \\]\nSo $\\displaystyle \\int %s \\, d%c = %s$, a logarithm.\n",
                    step->text[0], step->text[0], step->text[2], step->text[0], v, step->text[1]);
        else if (step->text[2])
            fprintf(out, "\\item For $\\displaystyle %s$ the numerator is written as a multiple of the derivative of the denominator, plus "
                         "a constant:\n\\[ \\fitmath{%s = %s} \\]\nThe first part has a logarithm as antiderivative, and the second, %s. "
                         "So $\\displaystyle \\int %s \\, d%c = %s$.\n", step->text[0], step->text[0], step->text[2], rest, step->text[0], v, step->text[1]);
        else
            fprintf(out, "\\item $\\displaystyle \\int %s \\, d%c = %s$: the numerator is a constant, and the antiderivative is, %s.\n",
                    step->text[0], v, step->text[1], rest);
        return;
    }
    case EXPLAIN_PIECE_CONSTANT:
        why = ", the integral of a constant";
        break;
    case EXPLAIN_PIECE_TABLE:
        why = ": differentiating the right side gives back the integrand";
        break;
    case EXPLAIN_PIECE_BY_PARTS:
        fprintf(out, "\\item $\\displaystyle \\int ");
        put_grouped(out, step->text[0]);
        fprintf(out, " \\, d%c = %s$, integrating by parts ", v, step->text[1]);
        if (step->count <= 2) fprintf(out, step->count == 1 ? "once" : "twice");
        else fprintf(out, "%d times", step->count);
        fprintf(out, ": each time the power of $%c$ is differentiated and the other factor integrated.\n", v);
        return;
    case EXPLAIN_PIECE_CYCLIC:
        why = ": integrating by parts twice, the same integral comes back with another coefficient, and solving for it gives the right side";
        break;
    case EXPLAIN_PIECE_ARCSINE:
        why = ": completing the square under the root, and since the derivative of $\\arcsin u$ is $\\frac{u'}{\\sqrt{1 - u^{2}}}$";
        break;
    case EXPLAIN_PIECE_POWER: {
        /* La regola della potenza nella variabile, o in u = a x + b. */
        int u = step->text[3] ? 'u' : v;
        fprintf(out, "\\item $\\displaystyle \\int ");
        put_grouped(out, step->text[0]);
        fprintf(out, " \\, d%c = %s$", v, step->text[1]);
        if (strcmp(step->text[2], step->text[0])) fprintf(out, ": the integrand is $%s$, and", step->text[2]);
        else fprintf(out, ", since");
        fprintf(out, " $\\int %c^{r}\\,d%c = \\frac{%c^{r+1}}{r+1}$ for $r \\neq -1$", u, u, u);
        if (step->text[3]) fprintf(out, ", with $%s$", step->text[3]);
        fprintf(out, ".\n");
        return;
    }
    case EXPLAIN_PIECE_ABOVE:
        break;
    }
    fprintf(out, "\\item $\\displaystyle \\int ");
    put_grouped(out, step->text[0]);
    fprintf(out, " \\, d%c = %s$%s.\n", v, step->text[1], why);
}

/* Scrive su out il passo di una sostituzione (EXPLAIN_SUBSTITUTE) da v
 * alla nuova variabile: che cosa si pone, il differenziale, e il nuovo
 * integrale. */
static void put_substitution(FILE *out, int *number, const ExplainStep *step, int v) {
    int t = step->count;
    put_step_title(out, number, "Substitution.");
    switch ((ExplainSubstitution)step->flag) {
    case EXPLAIN_SUBSTITUTE_PLAIN:
        fprintf(out, " Let $%c = %s$. Then $d%c = ", t, step->text[0], t);
        put_grouped(out, step->text[1]);
        fprintf(out, " \\, d%c$", v);
        break;
    case EXPLAIN_SUBSTITUTE_ROOT: case EXPLAIN_SUBSTITUTE_LOGARITHM:
        fprintf(out, " Let $%c = %s$, so that $%c = %s$ and $d%c = ", t, step->text[0], v, step->text[1], v);
        put_grouped(out, step->text[2]);
        fprintf(out, " \\, d%c$", t);
        break;
    case EXPLAIN_SUBSTITUTE_EXPONENTIAL:
        fprintf(out, " Let $%c = %s$. Then $d%c = ", t, step->text[0], v);
        put_grouped(out, step->text[2]);
        fprintf(out, " \\, d%c$", t);
        break;
    case EXPLAIN_SUBSTITUTE_TANGENT:
        /* Un angolo che non è la variabile: le formule di bisezione e di
         * Werner riscrivono l'integranda con il seno e il coseno di quello. */
        if (strlen(step->text[1]) != 1 || step->text[1][0] != v)
            fprintf(out, " The integrand can be written with $\\sin\\left(%s\\right)$ and $\\cos\\left(%s\\right)$.", step->text[1], step->text[1]);
        fprintf(out, " Let $%c = %s$. Then\n\\[ \\sin\\left(%s\\right) = \\frac{2%c}{1 + %c^{2}}, \\quad \\cos\\left(%s\\right) = "
                     "\\frac{1 - %c^{2}}{1 + %c^{2}}, \\quad d%c = %s \\, d%c \\]\n",
                t, step->text[0], step->text[1], t, t, step->text[1], t, t, v, step->text[2], t);
        break;
    case EXPLAIN_SUBSTITUTE_TANGENT_FULL:
        fprintf(out, " The integrand does not change when $\\pi$ is added to $%s$, so let $%c = %s$. Then\n\\[ \\sin^{2}\\left(%s\\right) = "
                     "\\frac{%c^{2}}{1 + %c^{2}}, \\quad \\cos^{2}\\left(%s\\right) = \\frac{1}{1 + %c^{2}}, \\quad \\sin\\left(%s\\right)"
                     "\\cos\\left(%s\\right) = \\frac{%c}{1 + %c^{2}}, \\quad d%c = %s \\, d%c \\]\n",
                step->text[1], t, step->text[0], step->text[1], t, t, step->text[1], t, step->text[1], step->text[1], t, t, v, step->text[2], t);
        break;
    }
    fprintf(out, "%s and the integral becomes\n\\[ \\fitmath{\\int ", step->flag == EXPLAIN_SUBSTITUTE_TANGENT || step->flag == EXPLAIN_SUBSTITUTE_TANGENT_FULL ? "" : ",");
    put_grouped(out, step->text[3]);
    fprintf(out, " \\, d%c} \\]\n\n", t);
}

/* Ritorna 1 se step c'è ed è un anello della catena di un confronto: le
 * sue righe si scrivono in un solo blocco allineato. */
static int is_chain_step(const ExplainStep *step) {
    return step && (step->kind == EXPLAIN_MOVE || step->kind == EXPLAIN_COMBINE || step->kind == EXPLAIN_FACTOR ||
                    step->kind == EXPLAIN_POWERS || step->kind == EXPLAIN_EXPONENTS || step->kind == EXPLAIN_LOGS ||
                    step->kind == EXPLAIN_LOG_SIGN);
}

/* Ritorna 1 se nella spiegazione c'è il punto u = \pi (40h) e la condizione
 * vi vale. */
static int at_pi_holds(const Explanation *explanation) {
    for (int s = 0; s < explanation->steps; s++)
        if (explanation->step[s].kind == EXPLAIN_AT_PI) return explanation->step[s].flag;
    return 0;
}

/* Scrive su out il passo step di un calcolo con le matrici (33e-2), che è
 * il valore di un'operazione o l'eliminazione che lo prepara: il titolo,
 * il metodo in una frase, e il conto. next è il passo dopo, NULL se non
 * c'è. */
static void put_matrix_step(FILE *out, int *number, const ExplainStep *step, const ExplainStep *next) {
    if (step->kind == EXPLAIN_ELIMINATION) {
        /* L'operando si nomina, se non è la tabella stessa: quella si vede
         * subito sotto. */
        char operand[64] = "the matrix";
        int none = !next || next->kind != EXPLAIN_PIVOT;
        if (strncmp(step->text[1], "\\begin{pmatrix}", 15) != 0) snprintf(operand, sizeof operand, "$%s$", step->text[1]);
        if (strlen(step->text[1]) > 40) snprintf(operand, sizeof operand, "the matrix");
        if (step->flag == M_POWER) {
            put_step_title(out, number, "Inverse by Gauss--Jordan elimination.");
            fprintf(out, " Write the identity beside %s:\n\\[ \\fitmath{%s} \\]\nTogether, the operations on the rows multiply on the "
                         "left by one matrix $E$. Those that turn the left half into the identity make $E$ times the matrix equal to the "
                         "identity, so $E$ is the inverse; and on the right they turn the identity into $E$ itself.", operand, step->text[0]);
        } else if (step->flag == M_DET) {
            put_step_title(out, number, "Determinant by elimination.");
            fprintf(out, " Exchanging two rows changes the sign of the determinant, and subtracting from a row a multiple of another "
                         "leaves it as it is. With these operations, one column at a time, %s becomes triangular, with zeros below the "
                         "diagonal:\n\\[ \\fitmath{%s} \\]\n", operand, step->text[0]);
        } else {
            put_step_title(out, number, "Rank by elimination.");
            fprintf(out, " Operations on the rows do not change the rank: each of them can be undone, and the rows it gives are "
                         "combinations of the rows it starts from. With them %s is brought to reduced form:\n\\[ \\fitmath{%s} \\]\n",
                    operand, step->text[0]);
        }
        fprintf(out, "%s\n\n", none ? "No operation is needed: the matrix already has that form." : "");
        return;
    }

    /* Il valore: il titolo e il metodo, secondo l'operazione. */
    switch ((MatrixKind)step->flag) {
    case M_MUL:
        put_step_title(out, number, "A product.");
        /* count dice quanti dei due fattori sono matrici. */
        fprintf(out, "%s", step->count == 2 ? " Each entry is a row of the first factor times a column of the second: the products of "
                                              "their entries in the same place, added up."
                           : step->count == 1 ? " Each entry of the matrix is multiplied by the number." : " It is the product of two numbers.");
        break;
    case M_ADD: case M_SUB:
        put_step_title(out, number, step->flag == M_ADD ? "A sum." : "A difference.");
        fprintf(out, " Entry by entry.");
        break;
    case M_NEG:
        put_step_title(out, number, "The opposite.");
        fprintf(out, " Every entry changes sign.");
        break;
    case M_TRANSPOSE:
        put_step_title(out, number, "A transpose.");
        fprintf(out, " The rows become the columns.");
        break;
    case M_POWER: {
        /* Una potenza negativa di un numero (una traccia, un determinante)
         * è il suo reciproco, e non passa per un'eliminazione: solo quella
         * di una matrice ha l'inversa nella metà destra dell'ultima tabella.
         * Il valore dice quale delle due è, perché una matrice si scrive
         * con un ambiente \begin e un numero no. */
        int scalar = !strstr(step->text[1], "\\begin");
        if (step->count == -1) {
            put_step_title(out, number, scalar ? "The reciprocal." : "The inverse.");
            fprintf(out, "%s", scalar ? " One divided by the number." : " It is the right half of the last matrix.");
        } else {
            put_step_title(out, number, "A power.");
            if (step->count < 0 && scalar) fprintf(out, " One divided by the power with exponent $%d$.", -step->count);
            else if (step->count < 0)
                fprintf(out, " The inverse is the right half of the last matrix, and this is the product of %d factors equal to it.", -step->count);
            else if (step->count == 0) fprintf(out, " The power with exponent $0$ is the product of no factors.");
            else fprintf(out, " The product of %d equal factors.", step->count);
        }
        break;
    }
    case M_TRACE:
        put_step_title(out, number, "A trace.");
        fprintf(out, " The sum of the entries on the diagonal:\n\\[ \\fitmath{%s = %s = %s} \\]\n\n", step->text[0], step->text[2], step->text[1]);
        return;
    case M_DET:
        put_step_title(out, number, "The determinant.");
        fprintf(out, " The last matrix is triangular, so its determinant is the product of its diagonal. The determinant asked has "
                     "the same value, with the sign changed once for each exchange of rows:\n\\[ \\fitmath{%s = %s = %s} \\]\n\n",
                step->text[0], step->text[2], step->text[1]);
        return;
    case M_RANK:
        put_step_title(out, number, "The rank.");
        fprintf(out, " The rows of the last matrix that are not zero are independent, since each has a $1$ where the others have "
                     "$0$; the rows that are zero add nothing:\n\\[ \\fitmath{%s = %s} \\]\n\n", step->text[0], step->text[1]);
        return;
    default:
        break;
    }
    fprintf(out, "\n\\[ \\fitmath{%s = %s} \\]\n\n", step->text[0], step->text[1]);
}

/* Scrive su out i passi della spiegazione dopo l'apertura: per ogni
 * confronto, o per ogni suo caso dei valori assoluti, la catena delle sue
 * forme, poi gli zeri dei fattori, la tabella, i valori di prova e la
 * risposta; per una derivata una riga per regola, e la risposta; per
 * un'induzione l'idea, il caso base, l'ipotesi, il passo e la conclusione. Ogni tipo di passo ha qui la sua frase.
 *
 * I passi dello stesso tipo arrivano uno dopo l'altro, nell'ordine in cui
 * il motore li registra (explain_signs()): un gruppo si apre al primo e si
 * chiude quando il tipo cambia. */
static void put_explanation_steps(FILE *out, const Explanation *explanation, int short_table) {
    int x = explanation->variable, number = 0;
    const ExplainStep *half = NULL;  /* 40h: la lettera t = \tan\frac{u}{2}, se c'è */
    for (int s = 0; s < explanation->steps && !half; s++)
        if (explanation->step[s].kind == EXPLAIN_HALF_ANGLE) half = &explanation->step[s];
    const char *fraction = NULL;  /* di un integrale: la frazione che resta da integrare, com'è scritta */
    const ExplainStep *pivot = NULL;  /* di un sistema: la colonna di cui si scrivono le operazioni */
    for (int i = 1; i < explanation->steps; i++) {
        const ExplainStep *step = &explanation->step[i], *next = i + 1 < explanation->steps ? step + 1 : NULL;
        int first = explanation->step[i - 1].kind != step->kind, last = !next || next->kind != step->kind;
        int v = step->letter ? step->letter : x;  /* di un integrale: la sua variabile */
        switch (step->kind) {
        case EXPLAIN_ASK:
            break;
        case EXPLAIN_COMPARISON: {
            /* Il campo di esistenza, poi la catena: le righe che seguono
             * sono i suoi passi, fino al prossimo confronto. Con valori
             * assoluti (40c) seguono invece i loro argomenti, e una catena
             * per caso. */
            int chained = is_chain_step(next);
            int absolute = next && next->kind == EXPLAIN_ABSOLUTE, radical = next && next->kind == EXPLAIN_RADICAL;
            if (step->group == 1) {
                put_step_title(out, &number, absolute ? "The absolute values."
                                             : radical ? "The square root."
                                             : next && next->kind == EXPLAIN_POWERS ? "One base, then the exponents."
                                             : step->text[2] ? "Where the logarithms have a value, one logarithm per factor, the signs."
                                                             : "One side, one fraction, factors.");
                fputc(' ', out);
            }
            if (explanation->comparisons > 1) fprintf(out, "\\emph{Comparison %d}, $%s$. ", step->group, step->text[0]);
            /* Con la lettera di un logaritmo (40g), o con i logaritmi di
             * 40j, un membro non ha un valore anche dove l'argomento di un
             * logaritmo non è positivo. */
            int logarithm = step->text[2] != NULL;
            for (int s = 0; s < explanation->steps; s++) logarithm |= explanation->step[s].kind == EXPLAIN_LETTER && explanation->step[s].flag;
            if (step->count)
                fprintf(out, "The comparison has no value for $%s$, where %s: there it counts as false. ", step->text[1],
                        logarithm ? "a denominator is zero or the argument of a logarithm is not positive"
                        : step->flag ? "a denominator is zero or the radicand is negative" : "a denominator is zero");
            else if (half) fprintf(out, "Both sides have a value for every real $%c$. ", half->letter);
            else fprintf(out, "Both sides have a value for every $%c$ of the set. ", x);
            /* Con la lettera t (40h) il confronto con i valori assoluti si
             * scrive prima com'è in t: i casi sono i suoi. */
            if (absolute && step->letter)
                fprintf(out, "Written with $%c$, the comparison is\n\\[ \\fitmath{%s} \\]\nIt contains absolute values, which are not polynomials. "
                             "Each one is removed by its definition:\n\\begin{itemize}\n", step->letter, step->text[0]);
            else if (absolute)
                fprintf(out, "The comparison contains absolute values, which are not polynomials. Each one is removed by its definition:\n\\begin{itemize}\n");
            /* Una radice di un'espressione (40i): la regola segue nel suo
             * passo, EXPLAIN_RADICAL. */
            if (radical && step->letter)
                fprintf(out, "Written with $%c$, the comparison is\n\\[ \\fitmath{%s} \\]\nIt contains the square root of an expression with $%c$, "
                             "which is not a polynomial. ", step->letter, step->text[0], step->letter);
            else if (radical)
                fprintf(out, "The comparison contains the square root of an expression with $%c$, which is not a polynomial. ", x);
            if (absolute || radical) break;
            /* Scritto con la lettera nuova (40d): la prima riga è già in t. */
            if (step->letter && !chained) {
                fprintf(out, "Written with $%c$, the comparison is\n\\[ \\fitmath{%s} \\]\nwhich needs no more rewriting: one side is already $0$, "
                             "and the other is already written with factors that cannot be split further.\n\n", step->letter, step->text[0]);
                break;
            }
            if (step->letter) {
                fprintf(out, "Written with $%c$, the comparison is the first line below, and where both sides have a value each line says the "
                             "same as the one above it:\n\\[ \\fitmath{\\begin{aligned}\n & %s", step->letter, step->text[0]);
                break;
            }
            /* 40j: dove i logaritmi hanno un valore, e le regole che si usano. */
            if (step->text[2])
                fprintf(out, "The logarithms have a value where $%s$. There\n"
                             "\\[ \\fitmath{\\log_{b} u + \\log_{b} v = \\log_{b} (uv), \\qquad k \\log_{b} u = \\log_{b} u^{k}, \\qquad "
                             "\\log_{b^{m}} u = \\frac{1}{m} \\log_{b} u, \\qquad \\log_{\\frac{1}{b}} u = -\\log_{b} u,} \\]\n"
                             "and with a base $b > 1$ the logarithm $\\log_{b} u$ has the sign of $u - 1$: it is positive where $u > 1$, zero where $u = 1$ "
                             "and negative where $0 < u < 1$. ", step->text[2]);
            if (!chained) {
                fprintf(out, "Nothing needs rewriting: one side is already $0$, and the other is already written with factors that cannot be split further.\n\n");
                break;
            }
            fprintf(out, "Where both sides have a value, each line says the same as the one above it:\n"
                         "\\[ \\fitmath{\\begin{aligned}\n & %s", step->text[0]);
            break;
        }
        case EXPLAIN_MOVE: case EXPLAIN_COMBINE: case EXPLAIN_FACTOR: {
            const char *why = step->kind == EXPLAIN_MOVE ? (step->flag == 0 ? "subtract the right side from both sides"
                                                            : step->flag == 1 ? "the derivative, computed above"
                                                            : "the derivative computed above; subtract the right side")
                            : step->kind == EXPLAIN_COMBINE ? (step->flag ? "bring everything to one fraction, with a common denominator" : "carry out the operations and collect like terms")
                            : (step->flag ? "split numerator and denominator into factors" : "split into factors");
            fprintf(out, " \\\\\n \\iff\\quad & %s %s 0 && \\text{(%s)}", step->text[0], step->text[1], why);
            if (!is_chain_step(next)) fprintf(out, "\n\\end{aligned}} \\]\n\n");
            break;
        }
        case EXPLAIN_LOGS: case EXPLAIN_LOG_SIGN:
            /* 40j: le regole sono scritte all'apertura del confronto. */
            fprintf(out, " \\\\\n \\iff\\quad & %s %s 0 && \\text{(%s)}", step->text[0], step->text[1],
                    step->kind == EXPLAIN_LOGS ? "one logarithm for each factor" : "each $\\log_{b} u$ replaced by $u - 1$, which has its sign");
            if (!is_chain_step(next)) fprintf(out, "\n\\end{aligned}} \\]\n\n");
            break;
        case EXPLAIN_SURD:
            /* 40a-1: il numeratore A + B\sqrt{m}, il cui segno si legge da
             * quelli di A, B e N = A^2 - m B^2 (la regola di 18p-7); o il
             * fattore C + D\sqrt{m} del denominatore, con la stessa regola. */
            if (step->flag == 2) {
                put_step_title(out, &number, "The sign of a factor of the denominator.");
                fprintf(out, " The factor\n\\[ \\fitmath{%s} \\]\nof the denominator is not a polynomial with integer coefficients, but it is $C + D\\sqrt{%d}$ with\n"
                             "\\[ \\fitmath{C = %s, \\qquad D = %s,} \\]\nand its sign follows from theirs, as for a numerator. Where $D = 0$ it is the sign of $C$, where $C = 0$ that of $D$, "
                             "and where $C$ and $D$ have the same sign it is that sign. Where they have opposite signs, the larger of $|C|$ and $|D|\\sqrt{%d}$ wins, "
                             "and their squares decide which: the sign is that of $C$ times that of\n\\[ \\fitmath{C^{2} - %d D^{2} = %s.} \\]\n"
                             "Where the factor is zero the fraction has no value. The table gives the signs of the three polynomials in each column, "
                             "and from them the sign of the factor.\n\n",
                        step->text[0], step->count, step->text[1], step->text[2], step->count, step->count, step->text[3]);
                break;
            }
            put_step_title(out, &number, "The sign of the numerator.");
            if (step->flag) {
                fprintf(out, " The numerator\n\\[ \\fitmath{%s} \\]\nis $\\sqrt{%d}$, which is positive, times $%s$: it has the sign of $%s$, "
                             "which the table gives in each column.\n\n", step->text[0], step->count, step->text[2], step->text[2]);
                break;
            }
            fprintf(out, " The numerator\n\\[ \\fitmath{%s} \\]\nis not a polynomial with integer coefficients, but it is $A + B\\sqrt{%d}$ with\n"
                         "\\[ \\fitmath{A = %s, \\qquad B = %s,} \\]\nand its sign follows from theirs. Where $B = 0$ it is the sign of $A$, where $A = 0$ that of $B$, "
                         "and where $A$ and $B$ have the same sign it is that sign. Where they have opposite signs, the larger of $|A|$ and $|B|\\sqrt{%d}$ wins, "
                         "and their squares decide which: the sign is that of $A$ times that of\n\\[ \\fitmath{N = A^{2} - %d B^{2} = %s.} \\]\n"
                         "The table gives the signs of $A$, $B$ and $N$ in each column, and from them the sign of the numerator.\n\n",
                    step->text[0], step->count, step->text[1], step->text[2], step->count, step->count, step->text[3]);
            break;
        case EXPLAIN_POWERS: case EXPLAIN_EXPONENTS:
            /* Le righe di 40e: i membri come potenze di una base, o divisi
             * per il secondo; poi gli esponenti, con la ragione per cui il
             * confronto non cambia. */
            fprintf(out, " \\\\\n \\iff\\quad & %s && ", step->text[0]);
            if (step->kind == EXPLAIN_EXPONENTS)
                fprintf(out, "\\text{(the base $%s$ is greater than $1$, so a larger exponent gives a larger power)}", step->text[1]);
            else if (step->text[1]) fprintf(out, "\\text{(write both sides as powers of $%s$)}", step->text[1]);
            else fprintf(out, "\\text{(divide both sides by the right side, which is positive)}");
            if (!is_chain_step(next)) fprintf(out, "\n\\end{aligned}} \\]\n\n");
            break;
        case EXPLAIN_DEFINED:
            /* 40f: le condizioni seguono, una per voce dell'elenco. */
            put_step_title(out, &number, "The conditions of existence.");
            if (!step->count) {
                fprintf(out, " Every operation in\n\\[ \\fitmath{%s} \\]\nhas a value for every real $%c$: there is no condition.\n\n", step->text[0], x);
                break;
            }
            fprintf(out, " The expression\n\\[ \\fitmath{%s} \\]\nhas a value exactly where all these conditions hold: a denominator is not "
                         "zero, the argument of a logarithm is positive, a radicand of even index is not negative. Each condition, solved on "
                         "its own:\n\\begin{itemize}\n", step->text[0]);
            break;
        case EXPLAIN_DOMAIN:
            if (step->count == 1) fprintf(out, "\\item $%s$ holds for every $%c$.\n", step->text[0], x);
            else if (step->count == 2) fprintf(out, "\\item $%s$ holds for no $%c$.\n", step->text[0], x);
            else fprintf(out, "\\item $%s \\iff %s$.\n", step->text[0], step->text[1]);
            if (last) fprintf(out, "\\end{itemize}\n\n");
            break;
        case EXPLAIN_DOMAIN_ALL: {
            /* L'insieme chiesto; per un'equivalenza, il confronto con quello
             * dell'enunciato, che la dimostrazione registrata fa davvero. */
            const ExplainStep *ask = &explanation->step[0];
            put_step_title(out, &number, "All the conditions together.");
            if (step->count == 1) fprintf(out, " They hold for every real $%c$: the expression has a value on the whole line.\n\n", x);
            else if (step->count == 2) fprintf(out, " No real $%c$ satisfies them all: the expression has a value nowhere.\n\n", x);
            else fprintf(out, " The values of $%c$ that satisfy them all are\n\\[ \\fitmath{%s} \\]\n", x, step->text[0]);
            if (explanation->equivalence)
                fprintf(out, "The statement says that they are those of $%s$. %s\n\n", ask->text[2],
                        step->flag ? "So it is true: the two descriptions may be written in different ways, and the proof on record below "
                                     "checks that they say the same."
                                   : "So it is false: the proof on record below shows a value where the two differ.");
            break;
        }
        case EXPLAIN_ABSOLUTE:
            fprintf(out, "\\item $\\left|%s\\right| = %s$ where $%s \\ge 0$, and $\\left|%s\\right| = -\\left(%s\\right)$ where $%s < 0$.\n",
                    step->text[0], step->text[0], step->text[0], step->text[0], step->text[0], step->text[0]);
            if (last) fprintf(out, "\\end{itemize}\nSo each choice of the signs of the arguments is a case: where its signs hold, the comparison says "
                                   "the same as one without absolute values. Only the cases that hold somewhere on the line are needed.\n\n");
            break;
        case EXPLAIN_RADICAL:
            /* 40i: il radicando A e l'altro membro B, e perché i casi sono
             * quelli dei loro segni. */
            fprintf(out, "Call\n\\[ \\fitmath{A = %s, \\qquad B = %s} \\]\nthe radicand and the other side. The root $\\sqrt{A}$ has a value only where "
                         "$A \\ge 0$, and there it is never negative. Where $B < 0$ the side with the root is therefore the larger one. Where $B \\ge 0$ "
                         "both sides are not negative, and squaring them keeps their order: $\\sqrt{A} - B$ and $A - B^{2} = (\\sqrt{A} - B)(\\sqrt{A} + B)$ "
                         "have the same sign, because $\\sqrt{A} + B$ is positive, or zero together with $\\sqrt{A} - B$. So each choice of the signs of "
                         "$A$ and $B$ is a case, and only the cases that hold somewhere on the line are needed.\n\n",
                    step->text[0], step->text[1]);
            break;
        case EXPLAIN_CASE: {
            /* Il caso, poi la sua catena: le righe che seguono, fino al
             * prossimo caso. */
            int chained = is_chain_step(next);
            if (explanation->step[i - 1].kind == EXPLAIN_ABSOLUTE || explanation->step[i - 1].kind == EXPLAIN_RADICAL) {
                put_step_title(out, &number, "Case by case.");
                fputc('\n', out);
            }
            /* Un caso di una radice con il segno fisso (40i, i2). */
            if (step->flag == 2) {
                fprintf(out, "\\emph{Where $%s$} the root is not negative and the other side is negative, so the side with the root is the larger one: "
                             "the comparison is %s there.\n\n", step->text[0], step->count ? "true" : "false");
                break;
            }
            if (step->flag) {
                fprintf(out, "\\emph{Where $%s$} the comparison says the same as\n\\[ \\fitmath{%s} \\]\nwhere a denominator is zero for every "
                             "$%c$: in this case the comparison has no value.\n\n", step->text[0], step->text[1], v);
                break;
            }
            if (!chained) {
                fprintf(out, "\\emph{Where $%s$} the comparison says the same as\n\\[ \\fitmath{%s} \\]\nwhich needs no rewriting.\n\n", step->text[0], step->text[1]);
                break;
            }
            fprintf(out, "\\emph{Where $%s$} the comparison says the same as the first line below, and where both sides have a value each "
                         "line says the same as the one above it:\n\\[ \\fitmath{\\begin{aligned}\n & %s", step->text[0], step->text[1]);
            break;
        }
        case EXPLAIN_ZERO: {
            /* Con la lettera nuova (40d) ogni fattore è seguito dai ritorni
             * dei suoi zeri, nella stessa voce dell'elenco: l'elenco si apre
             * al primo fattore e si chiude dopo l'ultimo ritorno. */
            int opening = explanation->step[i - 1].kind != EXPLAIN_ZERO && explanation->step[i - 1].kind != EXPLAIN_RETURN;
            if (opening) {
                put_step_title(out, &number, "Where each factor is zero.");
                fprintf(out, " A product or a quotient can change sign only where one of its factors is zero.\n\\begin{itemize}\n");
            }
            if (step->count == 0) fprintf(out, "\\item $%s$ is never zero: it is %s for every $%c$.%s", step->text[0], step->flag > 0 ? "positive" : "negative", v,
                                          step->polynomial ? " It has no real root: the independent checker counted them with Sturm's theorem." : "");
            else if (step->count == 1) fprintf(out, "\\item $%s$ is zero only for $%c = %s$.", step->text[0], v, step->text[1]);
            else if (step->count == 2) fprintf(out, "\\item $%s$ is zero only for $%c = %s$ and for $%c = %s$.", step->text[0], v, step->text[1], v, step->text[2]);
            else {
                fprintf(out, "\\item $%s$ is zero only for these %d values of $%c$, as many as its degree: ", step->text[0], step->count, v);
                put_formula_list(out, step->text[1]);
                fprintf(out, ".%s", step->flag ? " They are written as tangents of rational multiples of $\\pi$: each was put into the factor and the result "
                                                 "checked to be exactly zero." : "");
            }

            /* Un binomio a t^{n} + c di grado n \ge 3 (40a-2): perché non
             * ha altri zeri. */
            if (step->count && step->flag == 2)
                fprintf(out, step->count == 1 ? " It is a number times $%c$ to an odd power plus a number, and an odd power takes each real value once."
                                              : " It is a number times $%c$ to an even power plus a number, and an even power takes each positive value at two "
                                                "opposite points.", v);
            if (!next || next->kind != EXPLAIN_RETURN) fprintf(out, "\n");
            if (!next || (next->kind != EXPLAIN_ZERO && next->kind != EXPLAIN_RETURN)) fprintf(out, "\\end{itemize}\n\n");
            break;
        }
        case EXPLAIN_RETURN:
            /* Con la lettera di un logaritmo (40g) si passa da A = b^{r}. */
            if (step->flag && step->text[3])
                fprintf(out, " Since $%c = %s$, the value $%c = %s$ gives $%s = %s$, that is $%s$, so $%c = %s$.", v, step->text[2], v, step->text[0], step->text[2],
                        step->text[0], step->text[3], x, step->text[1]);
            else if (step->flag) fprintf(out, " Since $%c = %s$, the value $%c = %s$ gives $%s = %s$, that is $%c = %s$.", v, step->text[2], v, step->text[0], step->text[2], step->text[0], x, step->text[1]);
            else fprintf(out, " No $%c$ gives $%c = %s$: $%c = %s$ is positive for every $%c$.", x, v, step->text[0], v, step->text[2], x);
            if (!next || next->kind != EXPLAIN_RETURN) fprintf(out, "\n");
            if (!next || (next->kind != EXPLAIN_ZERO && next->kind != EXPLAIN_RETURN)) fprintf(out, "\\end{itemize}\n\n");
            break;
        case EXPLAIN_LETTER:
            /* La lettera, perché si può tornare indietro, poi le potenze
             * EXPLAIN_POWER che seguono, in una riga sola. */
            put_step_title(out, &number, "A new letter.");
            /* La lettera di un logaritmo (40g): text[1] il suo argomento A,
             * di primo grado, text[2] la base sotto un esponente. */
            if (step->flag) {
                fprintf(out, " Put $%c = %s$. It has a value only where $%s > 0$, and there $%c = %s$ means $%s = %s^{%c}$: ", v, step->text[0],
                        step->text[1], v, step->text[0], step->text[1], step->text[2], v);
                if (step->text[1][0] != x || step->text[1][1]) fprintf(out, "since $%s$ has degree one in $%c$, ", step->text[1], x);
                fprintf(out, "each real value of $%c$ comes from exactly one $%c$. ", v, x);
                if (step->count) fprintf(out, "Each logarithm with $%c$ in its argument is a number times a power of $%c$:\n\\[ \\fitmath{", x, v);
                else fprintf(out, "\n\n");
                break;
            }
            fprintf(out, " Put $%c = %s$. Its base is greater than $1$, so $%c$ is positive and grows with $%c$: each value $%c > 0$ comes from "
                         "exactly one $%c$, and no $%c$ gives $%c \\le 0$. ", v, step->text[0], v, x, v, x, x, v);
            if (step->count) fprintf(out, "Each power with $%c$ in the exponent is a number times a power of $%c$:\n\\[ \\fitmath{", x, v);
            else fprintf(out, "\n\n");
            break;
        case EXPLAIN_POWER:
            fprintf(out, "%s%s = %s", first ? "" : ",\\qquad ", step->text[0], step->text[1]);
            if (last && half) fprintf(out, "} \\]\nSo the condition is solved in $%c$; then each value of $%c$ found is brought back to the angle $u$, "
                                           "and from $u$ to $%c$.\n\n", v, v, x);
            else if (last) fprintf(out, "} \\]\nSo the condition is solved in $%c$, and then each value of $%c$ found is brought back to $%c$.\n\n", v, v, x);
            break;
        case EXPLAIN_HALF_ANGLE:
            /* 40h: la lettera, perché un giro basta, poi le funzioni
             * EXPLAIN_POWER che seguono, in una riga sola. */
            put_step_title(out, &number, "The half-angle letter.");
            fprintf(out, " Put $u = %s$ and $%c = \\tan\\frac{u}{2}$. Then\n\\[ \\sin u = \\frac{2%c}{1 + %c^{2}}, \\qquad \\cos u = \\frac{1 - %c^{2}}{1 + %c^{2}}, \\]\n"
                         "and with the addition formulas every sine, cosine, tangent and cotangent of a multiple of $u$ is a fraction in $%c$. "
                         "The functions repeat when $u$ grows by $2\\pi$, so one turn is enough. As $u$ goes once around, from $-\\pi$ to $\\pi$, "
                         "$%c$ grows from $-\\infty$ to $+\\infty$ and takes each real value exactly once; only $u = \\pi$, where "
                         "$\\tan\\frac{u}{2}$ has no value, is left out, and it is computed on its own below. ",
                    step->text[0], v, v, v, v, v, v, v);
            if (step->count) fprintf(out, "Every function of the condition is a fraction in $%c$:\n\\[ \\fitmath{", v);
            else fprintf(out, "\n\n");
            break;
        case EXPLAIN_ANGLE: {
            /* 40h: dal punto t_0 all'angolo u_0 = 2 \arctan t_0, nel giro. */
            static const char *const branch[] = {
                "$%c < -1$ puts $u$ between $-\\pi$ and $-\\frac{\\pi}{2}$, so $\\pi$ is taken from the arctangent",
                "$-1 < %c < 1$ puts $u$ between $-\\frac{\\pi}{2}$ and $\\frac{\\pi}{2}$, where the arctangent takes its values",
                "$%c > 1$ puts $u$ between $\\frac{\\pi}{2}$ and $\\pi$, so $\\pi$ is added to the arctangent"};
            if (first) {
                put_step_title(out, &number, "Back from $t$ to the angle.");
                fprintf(out, " Each point of the table is a value of $%c$, and the angle of the turn with $\\tan\\frac{u}{2} = %c$ is "
                             "$u = 2\\arctan %c$. When it is a known angle it is found exactly: its sine is $\\frac{2%c}{1 + %c^{2}}$ and its "
                             "cosine $\\frac{1 - %c^{2}}{1 + %c^{2}}$.\n\\begin{itemize}\n", v, v, v, v, v, v, v);
            }
            if (step->flag == 0) fprintf(out, "\\item The value $%c = %s$ is $\\tan\\frac{u}{2}$ for $u = %s$.\n", v, step->text[0], step->text[1]);
            else if (step->flag == 1) {
                fprintf(out, "\\item The value $%c = %s$ gives $\\tan u = \\frac{2%c}{1 - %c^{2}} = %s$, and ", v, step->text[0], v, v, step->text[2]);
                fprintf(out, branch[step->count + 1], v);
                fprintf(out, ": so $u = %s$.\n", step->text[1]);
            } else fprintf(out, "\\item The value $%c = %s$ gives $u = 2\\arctan %c = %s$.\n", v, step->text[0], v, step->text[1]);
            if (last) fprintf(out, "\\end{itemize}\n\n");
            break;
        }
        case EXPLAIN_AT_PI:
            /* 40h: il punto che la tabella non ha. */
            put_step_title(out, &number, "The point $u = \\pi$.");
            fprintf(out, " The table leaves out $u = \\pi$");
            if (step->text[0]) fprintf(out, ", that is $%c = %s$", x, step->text[0]);
            fprintf(out, ", where $%c$ has no value. There each function is computed directly: ", v);
            if (step->text[1]) fprintf(out, "$%s$%s", step->text[1], step->text[2] ? "; " : "");
            if (step->text[2]) fprintf(out, "$%s$ %s no value", step->text[2], strstr(step->text[2], ",\\ ") ? "have" : "has");
            if (turns_step(explanation))
                fprintf(out, ". So the condition without the interval %s there.\n\n", step->flag ? "holds" : "fails");
            else if (explanation->equivalence)
                fprintf(out, ". So the first condition %s there, and the second %s there.\n\n", step->flag ? "holds" : "fails", step->count ? "holds" : "fails");
            else fprintf(out, ". So the condition %s there.\n\n", step->flag ? "holds" : "fails");
            break;
        case EXPLAIN_ENDS:
            /* 40h (h10a): con le finestre, i loro estremi e quelli degli
             * intervalli della seconda condizione. */
            if (turns_step(explanation)) {
                put_step_title(out, &number, "Where the interval can change.");
                fprintf(out, " A comparison that keeps $%c$ in an interval%s changes truth only at its end. With $u$ in the turn, from $-\\pi$ "
                             "to $\\pi$, ", x, explanation->equivalence ? ", in the condition or in the claimed answer," : "");
                if (step->count) fprintf(out, "the ends fall at $%s$%s.", step->text[0], step->flag ? ", and at $u = \\pi$" : "");
                else fprintf(out, "the ends fall %s.", step->flag ? "only at $u = \\pi$" : "nowhere");
                fprintf(out, " The table keeps these points and those where the rest of the condition can change: where a comparison has "
                             "difference zero or no value, or where a polynomial whose sign it reads is zero.\n\n");
                break;
            }
            /* 40h (h9): dove la seconda condizione di un'equivalenza può
             * cambiare, gli unici punti che le servono. */
            put_step_title(out, &number, "Where the second condition can change.");
            fprintf(out, " Each family in $k$ of the second condition holds or fails on a whole arc, and can change only where it begins, ends or has a point.");
            if (step->count) fprintf(out, " In the turn, from $-\\pi$ to $\\pi$, this happens at $%s$%s.", step->text[0], step->flag ? ", and at $u = \\pi$" : "");
            else fprintf(out, " In the turn, from $-\\pi$ to $\\pi$, this happens %s.", step->flag ? "only at $u = \\pi$" : "nowhere");
            fprintf(out, " The table keeps these points and those where the first condition can change: where a comparison has difference zero or no value, "
                         "or where a polynomial whose sign it reads is zero. On each arc between them neither condition changes.\n\n");
            break;
        case EXPLAIN_TURNS:
            /* 40h (h10): l'intervallo, un giro alla volta. */
            put_step_title(out, &number, "Turn by turn.");
            fprintf(out, " The table above holds on every turn of $u$. The interval does not: on each turn $u$ runs once from $-\\pi$ to $\\pi$, "
                         "and $%c$ runs over a different stretch. Before the turn of an end of the interval a comparison that keeps $%c$ in "
                         "it is always true or always false, and so it is after: the turns from the one before the first end to the one after "
                         "the last end say everything.\n", x, x);
            put_turns_table(out, explanation, step);
            break;
        case EXPLAIN_POINTS:
            put_step_title(out, &number, "The sign table.");
            if (step->count > 1) {
                fprintf(out, " In increasing order, the points where something can change are ");
                put_formula_list(out, step->text[0]);
                fprintf(out, ". Between two consecutive points no factor is zero, so no sign changes: one column for each point and one for each piece "
                             "between them tell everything.\n");
            }
            else if (step->count) fprintf(out, " The only point where something can change is $%s$. On each side of it no factor is zero, so no sign changes: "
                                               "one column for the point and one for each side tell everything.\n", step->text[0]);
            else fprintf(out, " There is no point where something can change, so the table has a single column.\n");
            break;
        case EXPLAIN_TABLE:
            put_explanation_table(out, explanation);
            break;
        case EXPLAIN_TEST:
            if (short_table) break;
            if (first) {
                put_step_title(out, &number, "One value in each piece.");
                fprintf(out, " The table can be checked by hand: put a value of each piece in place of $%c$ and compute the two sides.\n\\begin{itemize}\n", v);
            }
            fprintf(out, "\\item $%c = %s$", v, step->text[0]);
            if (explanation->comparisons > 1) fprintf(out, ", comparison %d", step->group);
            fprintf(out, ": the left side is $%s$, the right side is $%s$, and $%s %s %s$ is %s.\n", step->text[1], step->text[2],
                    step->text[1], step->text[3], step->text[2], step->flag ? "true" : "false");
            if (last) fprintf(out, "\\end{itemize}\n\n");
            break;
        case EXPLAIN_DERIVATIVE_ORDER:
            fprintf(out, "\\par\\textbf{Derivative of order %d.}\n\\[ \\fitmath{\\frac{d}{d%c}\\left(%s\\right) = %s} \\]\n",
                    step->count, x, step->text[0], step->text[1]);
            break;
        case EXPLAIN_DERIVE:
            if (first) {
                put_step_title(out, &number, "One rule at a time.");
                fprintf(out, " Each line is the derivative of one piece; a piece that contains others uses the lines above it.\n\\begin{itemize}\n");
            }
            fprintf(out, "\\item $\\displaystyle \\frac{d}{d%c}\\left(%s\\right) = %s$\\quad %s", x, step->text[0], step->text[1],
                    step->flag == RULE_FUNCTION ? function_rule[step->count] : derivative_rule[step->flag]);
            if (step->flag == RULE_POWER || step->flag == RULE_EXPONENTIAL || step->flag == RULE_FUNCTION)
                fprintf(out, step->group ? ", with $u$ the inner expression (chain rule)" : ", with $u = %c$ and $u' = 1$", x);
            fprintf(out, ".\n");
            if (last) fprintf(out, "\\end{itemize}\n\n");
            break;
        case EXPLAIN_DERIVATIVE_SIGN:
            /* Il segno di derivata di uno studio (27j): le righe che
             * seguono la calcolano, e la catena del confronto parte da lei. */
            put_step_title(out, &number, step->group > 1 ? "Another derivative." : "The derivative.");
            fprintf(out, " The comparison uses the derivative ");
            if (step->count > 1) fprintf(out, "of order %d ", step->count);
            fprintf(out, "of $%s$ with respect to $%c$. It has a value where %s one, and there it is", step->text[0], step->letter,
                    step->count > 1 ? "the function and the derivatives before it have" : "the function has");
            if (!step->flag) {
                fprintf(out, "\n\\[ \\fitmath{%s} \\]\nas the lines below compute, one rule at a time.\n\n", step->text[1]);
                break;
            }

            /* Già svolta in una voce dello studio: le sue righe si tacciono. */
            fprintf(out, ", as computed in exercise~%d:\n\\[ \\fitmath{%s} \\]\n\n", step->flag, step->text[1]);
            while (i + 1 < explanation->steps && (explanation->step[i + 1].kind == EXPLAIN_DERIVE || explanation->step[i + 1].kind == EXPLAIN_DERIVATIVE_ORDER)) i++;
            break;
        case EXPLAIN_APPROACH: {
            /* Il riferimento (29r-1): con più riferimenti, uno per lato. */
            int frames = 0, letter = step->letter;
            for (int k = 1; k < explanation->steps; k++) frames += explanation->step[k].kind == EXPLAIN_APPROACH;
            put_step_title(out, &number, frames < 2 ? "The small quantity." : step->flag ? (step->count > 0 ? "At $+\\infty$." : "At $-\\infty$.")
                                                     : step->count > 0 ? "From the right." : "From the left.");
            if (step->text[0])
                fprintf(out, " Put $%s$, with $%s$: the expansions are in powers of $%c$.\n\n", step->text[0], step->text[1], letter);
            else if (step->flag)
                fprintf(out, " As $%s$ the quantity $\\frac{1}{%c}$ tends to $0$: the expansions are in powers of $\\frac{1}{%c}$, "
                             "and the leading term is the one with the highest power of $%c$.\n\n",
                        step->text[1], letter, letter, letter);
            else
                fprintf(out, " The variable itself tends to $0$%s: the expansions are in powers of $%c$, with $%s$.\n\n",
                        step->count ? (step->count > 0 ? " from the right" : " from the left") : ", from both sides", letter, step->text[1]);
            break;
        }
        case EXPLAIN_EXPAND:
            if (first) {
                put_step_title(out, &number, "One piece at a time.");
                fprintf(out, " Each line expands one piece of the function; a piece made of others uses the lines above it, and is expanded "
                             "only as far as the next line needs.\n\\begin{itemize}\n");
            }
            fprintf(out, "\\item $\\displaystyle %s = ", step->text[0]);
            if (step->text[1]) fprintf(out, "%s", step->text[1]);
            if (step->text[2]) fprintf(out, "%s%s", step->text[1] ? " + " : "", step->text[2]);
            if (!step->text[1] && !step->text[2]) fprintf(out, "0");
            fprintf(out, "$\\quad (%s).\n", step->flag == EXPAND_FUNCTION ? function_expansion[step->count] : expansion_rule[step->flag]);
            if (last) fprintf(out, "\\end{itemize}\n\n");
            break;
        case EXPLAIN_TENDS:
            put_step_title(out, &number, "The limit.");
            if (!step->text[0])
                fprintf(out, " From the %s the function has no values near the point: only the other side counts.\n\n", step->count > 0 ? "right" : "left");
            else if (step->text[2])
                fprintf(out, " The leading term of the function is $%s$, and the rest is negligible with respect to it. From the right it tends "
                             "to $%s$, from the left to $%s$.\n\n", step->text[0], step->text[1], step->text[2]);
            else
                fprintf(out, " The leading term of the function is $%s$, and the rest is negligible with respect to it: the function tends "
                             "to $%s$.\n\n", step->text[0], step->text[1]);
            break;
        case EXPLAIN_VALUE:
            break;
        case EXPLAIN_BASE: {
            /* Prima l'idea, che è di ogni induzione; poi il caso base, che è
             * la prima riga della tabella. Un membro che è già un numero non
             * ha bisogno di "= valore". */
            const char *base = explanation->step[0].text[1];
            put_step_title(out, &number, "The idea: induction.");
            fprintf(out, " Two facts are enough. The claim is true for the first value, $%c = %s$: the base case. And whenever it is true for some "
                         "$%c$, it is true for $%c + 1$ as well: the inductive step. Then it is true for $%s$, hence for the value after it, hence "
                         "for the next one, and so on: for every $%c \\ge %s$.\n\n", x, base, x, x, base, x, base);
            put_step_title(out, &number, "Base case.");
            fprintf(out, " For $%c = %s$", x, base);
            for (int s = 0; s < 2; s++) {
                fprintf(out, s ? " and the right side is $" : " the left side is $");
                if (strcmp(step->text[s], step->text[2 + s]) != 0) fprintf(out, "%s = ", step->text[s]);
                fprintf(out, "%s$", step->text[2 + s]);
            }
            fprintf(out, ": the first row of the table.\n\n");
            break;
        }
        case EXPLAIN_HYPOTHESIS:
            put_step_title(out, &number, "Inductive hypothesis.");
            fprintf(out, " Suppose the claim is true for some $%c \\ge %s$:\n\\[ \\fitmath{%s} \\]\n", x, explanation->step[0].text[1], step->text[0]);
            break;
        case EXPLAIN_TARGET:
            if (step->group == 1) {
                put_step_title(out, &number, "Inductive step.");
                fprintf(out, " Compute the two sides of the claim for $%c + 1$; the hypothesis is used where it says so.\n\n", x);
            }
            fprintf(out, "%s side:\n\\[ \\fitmath{\\begin{aligned}\n & %s", step->group == 1 ? "Left" : "Right", step->text[0]);
            break;
        case EXPLAIN_REWRITE:
            fprintf(out, " \\\\\n ={} & %s && \\text{(%s)}", step->text[0], rewrite_reason[step->flag]);
            if (last) fprintf(out, "\n\\end{aligned}} \\]\n");
            if (last && next && next->kind != EXPLAIN_TARGET) fprintf(out, "Both sides become the same expression, so the claim is true for $%c + 1$.\n\n", x);
            break;
        case EXPLAIN_RATIONAL:
            put_step_title(out, &number, step->count > 0 ? "The denominator in factors." : "Numerator and denominator.");
            if (step->flag)
                fprintf(out, " Numerator and denominator have common factors. Cancelling them changes the function only where it is not "
                             "defined.");
            if (step->count == 0)
                fprintf(out, " The integrand is the polynomial\n");
            else if (step->count < 0)
                fprintf(out, " The integrand, as a quotient of polynomials without common factors, is\n");
            else
                fprintf(out, " With the denominator split into factors that cannot be split further, the integrand is\n");
            fprintf(out, "\\[ \\fitmath{%s} \\]\n\n", step->text[0]);
            fraction = step->text[0];
            break;
        case EXPLAIN_TRINOMIAL:
            if (first) fprintf(out, "\\begin{itemize}\n");
            fprintf(out, "\\item $%s$ has discriminant $\\Delta = %s %s 0$: %s.\n", step->text[0], step->text[1], step->flag < 0 ? "<" : ">",
                    step->flag < 0 ? "it has no real roots, so it cannot be split, and it has the same sign for every value"
                                   : "its roots are irrational, so it is not split into factors with rational coefficients");
            if (last) fprintf(out, "\\end{itemize}\n\n");
            break;
        case EXPLAIN_DIVISION:
            put_step_title(out, &number, "Division.");
            fprintf(out, " The numerator does not have a lower degree than the denominator, so we divide them: the quotient is $%s$, and the "
                         "remainder stays over the denominator.\n\\[ \\fitmath{%s} \\]\nThe new fraction has a numerator of lower degree than its "
                         "denominator.\n\n", step->text[1], step->text[0]);
            fraction = step->text[2];
            break;
        case EXPLAIN_HERMITE:
            put_step_title(out, &number, "The repeated factors: Hermite's method.");
            fprintf(out, " Some factors of the denominator are repeated. Hermite's method separates a part that is already a derivative. Let "
                         "$D_1 = %s$ hold the repeated factors, each with one power less, and $D_2 = %s$ every factor once. Then there are "
                         "polynomials $P$ and $S$, of degree less than $D_1$ and $D_2$, such that\n\\[ \\fitmath{%s = \\frac{d}{d%c}\\left("
                         "\\frac{P}{D_1}\\right) + \\frac{S}{D_2}.} \\]\nWrite the %d coefficients of $P$ and $S$ as unknowns, differentiate, and "
                         "bring everything to the common denominator: the two numerators must be equal. That is a linear system with as many "
                         "equations as unknowns, and its solution gives\n\\[ \\fitmath{%s = \\frac{d}{d%c}\\left(%s\\right) + %s} \\]\n"
                         "The first term is a derivative, so its antiderivative is $%s$ itself.%s\n\n",
                    step->text[2], step->text[3], fraction, v, step->count, fraction, v, step->text[0], step->text[1], step->text[0],
                    strcmp(step->text[1], "0") ? " What is left to integrate is the last fraction, whose denominator has no repeated factors."
                                               : " Nothing else is left to integrate.");
            if (strcmp(step->text[1], "0")) fraction = step->text[1];
            break;
        case EXPLAIN_PARTIAL:
            put_step_title(out, &number, "Simple fractions.");
            fprintf(out, " The denominator of the fraction left has no repeated factors. Such a fraction is a sum of simple fractions, one for "
                         "each factor: a constant over each first-degree factor, a first-degree polynomial over each second-degree factor. "
                         "Multiply by the denominator: the numerators must be equal, a linear system in the %d unknown coefficients. Its "
                         "solution gives\n\\[ \\fitmath{%s = %s} \\]\n\n", step->count, step->text[0], step->text[1]);
            break;
        case EXPLAIN_PIECE:
            if (first) {
                /* I pezzi di una scomposizione, o integrali che si sanno. */
                const ExplainKind before = explanation->step[i - 1].kind;
                int split = before == EXPLAIN_PARTIAL || before == EXPLAIN_DIVISION || before == EXPLAIN_HERMITE || before == EXPLAIN_RATIONAL ||
                            before == EXPLAIN_TRINOMIAL || before == EXPLAIN_LINEARIZE || before == EXPLAIN_REDUCTION;
                put_step_title(out, &number, split ? "The antiderivative of each piece." : last ? "An integral that is known." : "Integrals that are known.");
                fprintf(out, " Each line can be checked by differentiating its right side.\n\\begin{itemize}\n");
            }
            put_piece(out, step, v);
            if (last) fprintf(out, "\\end{itemize}\n\n");
            break;
        case EXPLAIN_INTEGRATE:
            fprintf(out, "We now compute $\\displaystyle \\int ");
            put_grouped(out, step->text[0]);
            fprintf(out, " \\, d%c$.\n\n", v);
            fraction = NULL;
            break;
        case EXPLAIN_RESULT:
            fprintf(out, "So\n\\[ \\fitmath{\\int ");
            put_grouped(out, step->text[0]);
            fprintf(out, " \\, d%c = %s} \\]\n\n", v, step->text[1]);
            break;
        case EXPLAIN_LINEARITY:
            put_step_title(out, &number, "Linearity.");
            fprintf(out, " The integral of a sum is the sum of the integrals:\n\\[ \\fitmath{\\int ");
            put_grouped(out, step->text[0]);
            fprintf(out, " \\, d%c = %s} \\]\n\n", v, step->text[1]);
            break;
        case EXPLAIN_CONSTANT_OUT:
            put_step_title(out, &number, "A constant factor.");
            fprintf(out, " The constant $%s$ comes out of the integral:\n\\[ \\fitmath{\\int ", step->text[1]);
            put_grouped(out, step->text[0]);
            fprintf(out, " \\, d%c = ", v);
            if (strcmp(step->text[1], "-1") == 0) fprintf(out, "-");
            else put_grouped(out, step->text[1]);
            fprintf(out, " \\int ");
            put_grouped(out, step->text[2]);
            fprintf(out, " \\, d%c} \\]\n\n", v);
            break;
        case EXPLAIN_SUBSTITUTE:
            put_substitution(out, &number, step, v);
            break;
        case EXPLAIN_BACK: {
            char title[32];
            snprintf(title, sizeof title, "Back to $%c$.", v);
            put_step_title(out, &number, title);
            fprintf(out, " Putting $%c = %s$ back into $%s$, and simplifying, gives the antiderivative\n\\[ \\fitmath{%s} \\]\n\n",
                    step->count, step->text[1], step->text[0], step->text[2]);
            break;
        }
        case EXPLAIN_PARTS:
            put_step_title(out, &number, "By parts.");
            fprintf(out, " Since $(u v)' = u' v + u v'$, an antiderivative of $u v'$ is $u v$ minus an antiderivative of $v u'$:\n"
                         "\\[ \\int u \\, v' \\, d%c = u \\, v - \\int v \\, u' \\, d%c. \\]\nTake $u = %s$, which becomes simpler when "
                         "differentiated, and $v' = %s$. Then $u' = %s$, and $v$ is an antiderivative of $v'$.\n\n",
                    v, v, step->text[0], step->text[1], step->text[2]);
            break;
        case EXPLAIN_PARTS_RULE:
            fprintf(out, "With $v = %s$ the formula gives\n\\[ \\fitmath{\\int u \\, v' \\, d%c = %s - \\int ", step->text[2], v, step->text[0]);
            put_grouped(out, step->text[1]);
            fprintf(out, " \\, d%c} \\]\n\n", v);
            break;
        case EXPLAIN_REDUCTION:
            put_step_title(out, &number, "Splitting off a derivative.");
            fprintf(out, " The integrand is $\\frac{P}{\\sqrt{Q}}$ with $P = %s$ and $Q = %s$. For a polynomial $S$, "
                         "$\\left(S \\sqrt{Q}\\right)' = \\frac{Q S' + \\frac{1}{2} Q' S}{\\sqrt{Q}}$: look for $S$, of degree one less than $P$, "
                         "and a number $k$ with $P = Q S' + \\frac{1}{2} Q' S + k$. Comparing the coefficients from the highest down gives $S = %s$ "
                         "and $k = %s$, so\n\\[ \\fitmath{\\int \\frac{P}{\\sqrt{Q}} \\, d%c = ",
                    step->text[1], step->text[0], step->text[2], step->text[3], v);
            put_grouped(out, step->text[2]);
            fprintf(out, " \\sqrt{%s}", step->text[0]);
            if (strcmp(step->text[3], "0") != 0) fprintf(out, " + \\int \\frac{%s}{\\sqrt{%s}} \\, d%c", step->text[3], step->text[0], v);
            fprintf(out, "} \\]\n\n");
            break;
        case EXPLAIN_MATRIX_VALUE: case EXPLAIN_ELIMINATION:
            put_matrix_step(out, &number, step, next);
            break;
        case EXPLAIN_PIVOT:
            /* Il metodo si dice una volta, alla prima colonna; poi le
             * operazioni della colonna, e la matrice che danno. In un
             * calcolo con le matrici l'ha detto l'eliminazione. */
            pivot = step;
            if (explanation->request == EXPLAIN_MATRIX) {
                fprintf(out, "\\emph{Column %d}, with the pivot in row %d: ", step->count + 1, step->group);
                break;
            }
            if (explanation->step[i - 1].kind == EXPLAIN_ASK) {
                put_step_title(out, &number, "Gaussian elimination.");
                fprintf(out, " In each column in turn, a row with an entry other than $0$ there becomes the pivot row: it is moved up, just "
                             "below the pivot rows already used, divided by its entry so that the pivot becomes $1$, and subtracted from every "
                             "other row as many times as it takes to make their entries in that column equal to $0$. $R_{2} \\to R_{2} - 3R_{1}$ means "
                             "that row $2$ is replaced by row $2$ minus $3$ times row $1$, and $R_{1} \\leftrightarrow R_{2}$ that the two "
                             "rows are exchanged.\n\n");
            }
            fprintf(out, "\\emph{Column of $%s$}, with the pivot in row %d: ", step->text[0], step->group);
            break;
        case EXPLAIN_ROW:
            if (!first) fprintf(out, ", ");
            if (step->flag == ROW_SWAP) fprintf(out, "$R_{%d} \\leftrightarrow R_{%d}$", step->group, step->count);
            else fprintf(out, "$R_{%d} \\to %s$", step->group, step->text[0]);
            if (last) fprintf(out, ". The matrix becomes\n\\[ \\fitmath{%s} \\]\n", pivot ? pivot->text[1] : "");
            break;
        case EXPLAIN_IMPOSSIBLE:
            put_step_title(out, &number, "Back to the equations.");
            fprintf(out, " Row %d of the last matrix has $0$ in the column of every unknown and $%s$ after the bar: it is the equation "
                         "$0 = %s$, which no vector satisfies. So this system has no solutions, and since the operations did not change the "
                         "solutions, neither has the one we started from.\n\n", step->group, step->text[0], step->text[0]);
            break;
        case EXPLAIN_SOLVED:
            put_step_title(out, &number, "Back to the equations.");
            if (step->flag == 1) fprintf(out, " The last row of the last matrix is all zeros: it is the equation $0 = 0$, true for every vector, and it is dropped.");
            if (step->flag > 1) fprintf(out, " The last %d rows of the last matrix are all zeros: they are the equation $0 = 0$, true for every vector, and they are dropped.", step->flag);
            fprintf(out, " %s $1$ in the column of its own unknown and $0$ in the columns of the other pivots, so it gives %s:\n\\[ \\fitmath{%s} \\]\n",
                    step->count == 1 ? "The row that is left has" : "Each row that is left has",
                    next && next->kind == EXPLAIN_FREE ? "that unknown in terms of the unknowns without a pivot" : "the value of that unknown", step->text[0]);
            break;
        case EXPLAIN_FREE:
            if (first) fprintf(out, "The unknowns without a pivot can take any value: let ");
            fprintf(out, "%s$%s = %s$", first ? "" : last ? " and " : ", ", step->text[0], step->text[1]);
            if (last) fprintf(out, ", with any real values. Every choice gives exactly one solution, and every solution comes from one choice.\n\n");
            break;
        case EXPLAIN_LINEARIZE:
            put_step_title(out, &number, "A sum of simple terms.");
            fprintf(out, " With the distributive law, and the formulas that turn powers and products of sines and cosines into sums, "
                         "the integrand becomes\n\\[ \\fitmath{%s = %s} \\]\n\n", step->text[0], step->text[1]);
            break;
        case EXPLAIN_ANSWER:
            if (short_table) break;
            put_step_title(out, &number, explanation->request == EXPLAIN_INDUCTION || explanation->request == EXPLAIN_ANTIDERIVATIVE ||
                                         explanation->request == EXPLAIN_DERIVATIVE_CLAIM ? "Conclusion." : "The answer.");
            if (explanation->request == EXPLAIN_INDUCTION)
                fprintf(out, " %s the claim for every integer $%c \\ge %s$.\n\n", step->count ? "The base case and the inductive step give"
                        : "The inductive step is carried out in the proof on record below. With the base case, it gives", x, explanation->step[0].text[1]);
            else if (explanation->request == EXPLAIN_DERIVATIVE && explanation->step[0].count > 1) {
                int order = explanation->step[0].count;
                fprintf(out, "\\[ \\fitmath{\\frac{d^{%d}}{d%c^{%d}}\\left(%s\\right) = %s} \\]\n",
                        order, x, order, explanation->step[0].text[0], step->text[0]);
            } else if (explanation->request == EXPLAIN_ANTIDERIVATIVE) {
                /* Che la derivata sia f lo dice il certificato della
                 * primitiva (30c-12): qui si riporta. */
                fprintf(out, " The last line is the derivative of $F$:\n\\[ \\fitmath{F'(%c) = %s} \\]\n%s the integrand $f(%c) = %s$ wherever both are "
                             "defined: their difference reduces to zero, as the proof on record shows. So\n\\[ \\fitmath{\\int f(%c) \\, d%c = %s + c} \\]\n"
                             "with $c$ constant on every interval where $F$ is defined.\n\n", x, step->text[0],
                        strcmp(step->text[0], step->text[1]) ? "Simplified, it is" : "It is", x, step->text[1], x, x, explanation->step[0].text[0]);
            } else if (explanation->request == EXPLAIN_DERIVATIVE_CLAIM) {
                /* Che la derivata raggiunta sia la formula lo dice il
                 * certificato dell'enunciato (27n): qui si riporta. */
                const ExplainStep *ask = &explanation->step[0];
                if (ask->count > 1)
                    fprintf(out, " The last derivative is the one of order %d:\n\\[ \\fitmath{\\frac{d^{%d}}{d%c^{%d}}\\left(%s\\right) = %s} \\]\n",
                            ask->count, ask->count, x, ask->count, ask->text[0], step->text[0]);
                else
                    fprintf(out, " The last line is the derivative of the whole expression:\n\\[ \\fitmath{\\frac{d}{d%c}\\left(%s\\right) = %s} \\]\n",
                            x, ask->text[0], step->text[0]);
                if (step->flag)
                    fprintf(out, "%s the formula of the statement, $%s$, wherever both are defined: their difference reduces to zero, as the proof "
                                 "on record shows. So the claim holds.\n\n", strcmp(step->text[0], step->text[1]) ? "Simplified, it is" : "It is", step->text[1]);
                else
                    fprintf(out, "It is not the formula of the statement, $%s$: at $%s$ the two have different values, computed with interval "
                                 "arithmetic from the texts above. So the claim is false.\n\n", step->text[1], step->text[2]);
            } else if (explanation->request == EXPLAIN_LIMIT) {
                if (step->text[0]) fprintf(out, " The limit is $%s$.", step->text[0]);
                else fprintf(out, " The limits from the right and from the left are different, so the limit does not exist.");
                if (explanation->step[0].flag != LIMIT_ASKED)
                    fprintf(out, "%s", step->flag ? " This is what the statement says." : " The statement says otherwise, so it is false.");
                fprintf(out, "\n\n");
            } else if (explanation->request == EXPLAIN_DERIVATIVE)
                fprintf(out, " The last line is the derivative that was asked:\n\\[ \\fitmath{\\frac{d}{d%c}\\left(%s\\right) = %s} \\]\n", x, explanation->step[0].text[0], step->text[0]);
            else if (explanation->request == EXPLAIN_INTEGRAL) {
                /* Le parti da sommare, se l'integrale chiesto è stato diviso
                 * in pezzi: i pezzi, e la parte razionale di Hermite se c'è
                 * stata. Altrimenti la primitiva è l'ultima trovata. */
                const ExplainStep *ask = &explanation->step[0], *hermite = NULL;
                int pieces = 0;
                for (int k = 1; k < i; k++) {
                    if (explanation->step[k].kind == EXPLAIN_HERMITE) hermite = &explanation->step[k];
                    pieces += explanation->step[k].kind == EXPLAIN_PIECE && explanation->step[k].letter == x;
                }
                if (explanation->step[1].kind == EXPLAIN_LINEARITY || explanation->step[1].kind == EXPLAIN_CONSTANT_OUT ||
                    explanation->step[1].kind == EXPLAIN_SUBSTITUTE || explanation->step[1].kind == EXPLAIN_PARTS || (pieces < 2 && !hermite))
                    fprintf(out, " Putting the steps together:\n");
                else
                    fprintf(out, " Adding up the antiderivatives of the pieces%s%s:\n", hermite ? ", and the rational part found with Hermite's method" : "",
                            hermite && !strstr(step->text[0], hermite->text[0]) ? " (here with its denominator multiplied out)" : "");
                if (step->text[1])
                    fprintf(out, "\\[ \\fitmath{F = %s} \\]\nBy the fundamental theorem of calculus the integral is $F(%s) - F(%s)$; the proof on record "
                                 "checks that $F$ is defined on the whole interval and the integrand continuous there:\n"
                                 "\\[ \\fitmath{\\int_{%s}^{%s} f(%c) \\, d%c = %s} \\]\n\n",
                            step->text[0], ask->text[2], ask->text[1], ask->text[1], ask->text[2], x, x, step->text[1]);
                else if (ask->flag)
                    fprintf(out, "\\[ \\fitmath{F = %s} \\]\nIts limits at the ends of the interval give the integral: they are computed in the "
                                 "proof on record.\n\n", step->text[0]);
                else
                    fprintf(out, "\\[ \\fitmath{\\int f(%c) \\, d%c = %s + c} \\]\nwith $c$ constant on every interval where the antiderivative is defined.\n\n",
                            x, x, step->text[0]);
            } else if (explanation->request == EXPLAIN_SYSTEM) {
                /* La verità dell'enunciato è quella del verdetto, che il
                 * verificatore ha certificato: qui si riporta. */
                int relation = explanation->step[0].flag, equal = (relation == LINEAR_EQ) == (step->flag != 0);
                int empty = strcmp(step->text[0], "\\emptyset") == 0;
                fprintf(out, " The set of the solutions is\n\\[ \\fitmath{%s} \\]\n", step->text[0]);
                if (relation != LINEAR_ASKED)
                    fprintf(out, "%s So the statement is %s.\n", !equal ? "It is not the set written in the statement: the proof on record below "
                                                                          "shows where the two differ."
                                                                 : empty ? "It is the set written in the statement."
                                                                         : "It is the set written in the statement, perhaps written in another way: "
                                                                           "the proof on record below checks that the two are equal.",
                            step->flag ? "true" : "false");
                fprintf(out, "\n");
            } else if (explanation->request == EXPLAIN_MATRIX) {
                /* I due valori, e la verità: quella del verdetto, che il
                 * verificatore ha certificato. */
                const ExplainStep *ask = &explanation->step[0];
                int relation = ask->flag;
                if (relation == MATRIX_ASKED) {
                    fprintf(out, " The value asked is\n\\[ \\fitmath{%s = %s} \\]\n\n", ask->text[0], step->text[0]);
                    break;
                }
                /* I valori, già trovati nei passi: un numero nella riga, una
                 * matrice a sé. */
                for (int side = 0; side < 2; side++) {
                    const char *value = step->text[side];
                    fprintf(out, "%s", side ? " and the right side is" : " The left side is");
                    if (strstr(value, "\\begin")) fprintf(out, "\n\\[ \\fitmath{%s} \\]\n", value);
                    else fprintf(out, " $%s$%s", value, side ? ". " : "");
                }
                if (relation == MATRIX_EQ || relation == MATRIX_NEQ)
                    fprintf(out, "The two values are %s.", (relation == MATRIX_EQ) == (step->flag != 0) ? "equal" : "different");
                fprintf(out, " So the statement is %s.\n\n", step->flag ? "true" : "false");
            } else if (turns_step(explanation)) {
                /* 40h (h10d): la risposta dalla tabella dei giri. */
                if (explanation->request == EXPLAIN_SOLVE && step->count == 0)
                    fprintf(out, " The condition holds in the cells marked $\\checkmark$ in the table of the turns. Going back from each of those "
                                 "arcs of $u$ to the $%c$ of its turn, the solutions are\n\\[ \\fitmath{%s} \\]\n", x, step->text[0]);
                else if (explanation->request == EXPLAIN_SOLVE)
                    fprintf(out, " Every cell of the table of the turns is $%s$: %s $%c$ satisfies the condition.\n\n",
                            step->count == 1 ? "\\checkmark" : "\\times", step->count == 1 ? "every" : "no", x);
                else if (step->count == 3)
                    fprintf(out, " In the row $%s$ of the table of the turns, under $%s$, %s: there the claim fails, so the statement is "
                                 "false.\n\n", step->text[0], step->text[1],
                            explanation->equivalence ? "the two conditions disagree" : "the condition fails");
                else
                    fprintf(out, " In every cell of the table of the turns %s: the statement is true.\n\n",
                            explanation->equivalence ? "the two conditions agree" : "the condition holds");
            } else if (explanation->request == EXPLAIN_SOLVE && step->count == 0 && half) {
                /* 40h: gli archi delle colonne, e il punto u = \pi; poi x,
                 * con i multipli del periodo. */
                fprintf(out, " On the turn the condition holds on the arcs of $u$ under the columns marked $\\checkmark$ on the last line of the "
                             "table, and %s at $u = \\pi$. ", at_pi_holds(explanation) ? "also" : "not");
                if (half->text[0][1]) fprintf(out, "Going back from $u = %s$ to $%c$, and adding", half->text[0], x);
                else fprintf(out, "Adding");
                fprintf(out, " the multiples of the period, the solutions are, with $k$ any integer,\n\\[ \\fitmath{%s} \\]\n", step->text[0]);
            } else if (explanation->request == EXPLAIN_SOLVE && step->count == 0)
                fprintf(out, " The condition is true exactly in the columns marked $\\checkmark$ on the last line of the table:\n\\[ \\fitmath{%s} \\]\n", step->text[0]);
            else if (explanation->request == EXPLAIN_SOLVE)
                fprintf(out, " The last line of the table is $%s$ in every column%s: %s $%c$ of the set satisfies the condition.\n\n",
                        step->count == 1 ? "\\checkmark" : "\\times", half ? ", and the same holds at $u = \\pi$" : "", step->count == 1 ? "every" : "no", x);
            else if (half && step->count == 0)
                fprintf(out, " The last line of the table is $\\checkmark$ in every column, and at $u = \\pi$ %s as well: the statement is true.\n\n",
                        explanation->equivalence ? "the two conditions agree" : "the condition holds");
            else if (step->count == 2)
                fprintf(out, " The last line of the table is $\\checkmark$ in every column, but at $u = \\pi$ %s: there the claim fails, so the "
                             "statement is false.\n\n", explanation->equivalence ? "the two conditions disagree" : "the condition fails");
            else if (!step->count)
                fprintf(out, " The last line of the table is $%s$ in every column: the statement is %s.\n\n", step->flag ? "\\checkmark" : "\\times", step->flag ? "true" : "false");
            else {
                fprintf(out, " The last line of the table is $%s$ ", step->flag ? "\\checkmark" : "\\times");
                if (step->text[0]) fprintf(out, "in the column $%s$", step->text[0]); else fprintf(out, "in its only column");
                fprintf(out, ": %s, so the statement is %s.\n\n", step->flag ? "a value with the property exists" : "there the claim fails", step->flag ? "true" : "false");
            }
            break;
        }
    }
}

/* =============================================================================
 * 22. IL DOCUMENTO FINALE
 * ============================================================================
 *
 * L'ordine delle chiamate: document_open(), poi per ogni file di enunciati
 * document_section(), document_list() che apre l'elenco, un document_item()
 * per enunciato, document_list() che lo chiude; alla fine document_close().
 * Una voce con la spiegazione (capitolo 41) la scrive document_item() intorno
 * al grafico: l'apertura, il grafico, i passi, la dimostrazione. In uno
 * studio document_study_list() apre le sezioni e document_study_graph()
 * scrive l'ultima, con il grafico della funzione.
 *
 * Il documento scrive tre file: il suo .tex, il PDF dei grafici e, se lo si
 * chiede, il PDF compilato (document_names()). Nessuno dei tre deve essere
 * un file da leggere: main() lo controlla con document_overwrites() prima
 * di aprire qualcosa, perché fopen() tronca il file subito.
 */

/* Il documento finale in corso di scrittura, con il PDF dei suoi grafici. */
typedef struct {
    FILE *tex;              /* il documento LaTeX, aperto in scrittura */
    char tex_path[1024];    /* il suo percorso */
    int want_pdf;           /* 1 se alla fine va compilato in PDF */
    PlPdf *plots;           /* il PDF dei grafici; NULL finché non ce n'è uno */
    char plots_path[1040];  /* il suo percorso: quello del documento, con
                               "-plots.pdf" al posto dell'estensione */
    int plots_pages;        /* pagine scritte finora nel PDF dei grafici */
    int plots_failed;       /* 1 se un grafico non si è potuto scrivere */
} Document;

/* Scrive su out il testo, sostituendo i caratteri che in LaTeX hanno un
 * significato speciale: serve per riportare in un documento un nome di file o
 * un messaggio del programma, che possono contenere barre e graffe. */
static void put_escaped(FILE *out, const char *text) {
    for (; *text; text++) {
        if (*text == '\\') fputs("\\textbackslash{}", out);
        else if (*text == '^') fputs("\\^{}", out);
        else if (*text == '~') fputs("\\~{}", out);
        else if (strchr("{}_$%&#", *text)) fprintf(out, "\\%c", *text);
        else fputc(*text, out);
    }
}

/* Oltre quanti caratteri di sorgente una formula in linea di una
 * dimostrazione va in evidenza (put_proof()). È una stima della larghezza:
 * una formula più corta sta quasi sempre in una riga, una più lunga quasi
 * mai, e in evidenza \fitmath la stringe se ancora non ci sta. */
#define LONG_INLINE_FORMULA 120

/* Scrive su out il testo LaTeX di una formula, già in modo matematico, in
 * evidenza e stretta alla larghezza della riga se serve (vedi \fitmath nel
 * preambolo, document_open()). Il segno di punteggiatura che la seguiva nel
 * testo, se c'è (punctuation diverso da 0), va dentro la formula, come nei
 * libri: altrimenti comincerebbe la riga dopo. */
static void put_display(FILE *out, const char *formula, size_t length, char punctuation) {
    /* La punteggiatura sta dentro la scatola di \fitmath: fuori, una formula
     * già stretta alla riga la supererebbe proprio di quel segno. */
    fprintf(out, "\n\\[ \\fitmath{%.*s", (int)length, formula);
    if (punctuation) fprintf(out, "\\,%c", punctuation);
    fprintf(out, "} \\]\n");
}

/* Ritorna 1 se la formula, di length caratteri di sorgente, è troppo larga
 * per stare in linea: più lunga di LONG_INLINE_FORMULA, oppure non corta e
 * con un numero di almeno 10 cifre, come gli estremi decimali degli
 * intervalli dei controlli con i numeri, che LaTeX non sa spezzare. */
static int long_formula(const char *formula, size_t length) {
    if (length > LONG_INLINE_FORMULA) return 1;
    int run = 0;
    for (size_t i = 0; i < length && length > LONG_INLINE_FORMULA / 2; i++) {
        run = isdigit((unsigned char)formula[i]) ? run + 1 : 0;
        if (run >= 10) return 1;
    }
    return 0;
}

/* Scrive su out la dimostrazione proof, così com'è tranne la disposizione
 * delle formule. Le derivate scritte dai capitoli 27 e 30 e gli sviluppi del
 * capitolo 29 sono formule lunghe, che in linea uscirebbero dal margine:
 * dentro \left( ... \right) e \frac LaTeX non sa andare a capo. Una formula
 * in linea, $...$, troppo larga (long_formula()) va quindi in
 * evidenza, e ogni formula in evidenza, \[ ... \], passa da \fitmath, che la
 * rimpicciolisce solo se è più larga della riga. Il contenuto delle formule
 * non cambia: qui si decide solo dove stanno.
 *
 * Un dollaro preceduto da una barra (\$) non apre una formula. Una formula
 * non chiusa, che il motore non scrive mai, viene copiata com'è. */
static void put_proof(FILE *out, const char *proof) {
    const char *p = proof;
    while (*p) {
        const char *open = NULL, *close = NULL;
        int display = 0;
        /* \[ apre una formula in evidenza; \\[2pt], un a capo con uno spazio
         * dentro un allineamento, no. */
        if (p[0] == '\\' && p[1] == '[' && (p == proof || p[-1] != '\\')) {
            open = p + 2;
            close = strstr(open, "\\]");
            display = 1;
        } else if (p[0] == '$' && (p == proof || p[-1] != '\\') && p[1] != '$') {
            open = p + 1;
            for (close = open; *close && !(*close == '$' && close[-1] != '\\'); close++) {}
            if (!*close) close = NULL;
        }
        if (!open || !close) {
            /* Testo, o una barra che non apre una formula. */
            fputc(*p++, out);
            if (open && !close) { fputs(p, out); return; }
            continue;
        }
        size_t length = (size_t)(close - open);
        p = close + (display ? 2 : 1);
        if (display || long_formula(open, length)) {
            char punctuation = strchr(",.;:", *p) && *p ? *p : 0;
            put_display(out, open, length, punctuation);
            if (punctuation) p++;
        } else {
            fprintf(out, "$%.*s$", (int)length, open);
        }
    }
}

/* Scrive su out, come testo LaTeX, la riga del verdetto. */
static void put_plain_text(FILE *out, const Verdict *verdict) {
    char line[512];
    if (verdict_line(verdict, line, sizeof line)) put_escaped(out, line);
}

/* Compila in PDF il documento LaTeX tex_path, mettendo il PDF nella stessa
 * cartella. Ritorna 1 se riesce.
 *
 * È l'unico punto in cui il programma si appoggia a qualcosa di esterno: un
 * compilatore LaTeX già installato, chiamato con system(). Si provano in
 * ordine i comandi di compilers[]; il documento .tex resta comunque, e chi
 * non ha un compilatore lo può usare altrove.
 *
 * Il compilatore lavora dentro la cartella del documento. Così il PDF dei
 * grafici, che il documento nomina senza cartella, viene trovato da tutti e
 * due i compilatori: uno cerca i file accanto al documento, l'altro nella
 * cartella da cui è stato lanciato. */
static int compile_pdf(const char *tex_path) {
    static const char *const compilers[] = {
        "cd '%s' && tectonic '%s' > /dev/null 2>&1",
        "cd '%s' && pdflatex -interaction=batchmode -halt-on-error '%s' > /dev/null 2>&1",
    };
    char directory[1024], command[4096];

    /* I percorsi vanno tra apici nel comando: uno che ne contiene non si può
     * passare in sicurezza. */
    if (strchr(tex_path, '\'') || strlen(tex_path) >= sizeof directory) return 0;
    strcpy(directory, tex_path);
    char *slash = strrchr(directory, '/');
    const char *name = slash ? tex_path + (slash - directory) + 1 : tex_path;
    if (slash) *slash = 0; else strcpy(directory, ".");

    for (size_t i = 0; i < sizeof compilers / sizeof *compilers; i++) {
        snprintf(command, sizeof command, compilers[i], directory, name);
        if (system(command) == 0) return 1;
    }
    return 0;
}

/* Azzera *document e vi mette i nomi dei file che il documento chiesto come
 * path scriverà: il documento LaTeX (con un nome che finisce in .pdf, lo
 * stesso nome con l'estensione .tex) e il PDF dei grafici. Ritorna NULL se
 * il nome va bene, altrimenti il motivo, in italiano. */
static const char *document_names(Document *document, const char *path) {
    memset(document, 0, sizeof *document);
    size_t length = strlen(path);
    if (length < 5 || length >= sizeof document->tex_path) return "invalid document name";
    strcpy(document->tex_path, path);
    document->want_pdf = strcmp(path + length - 4, ".pdf") == 0;
    if (document->want_pdf) strcpy(document->tex_path + length - 4, ".tex");
    strcpy(document->plots_path, document->tex_path);
    strcpy(document->plots_path + length - 4, "-plots.pdf");
    return NULL;
}

/* Ritorna 1 se il percorso path è uno dei count percorsi di inputs, scritto
 * allo stesso modo a meno di "./" in testa. Con la sola libreria standard
 * non si riconosce lo stesso file scritto in un altro modo (un percorso
 * assoluto, un ".."): il controllo prende il caso comune, lo stesso nome
 * dato due volte sulla riga di comando. */
static int path_among(const char *path, char *const *inputs, int count) {
    while (strncmp(path, "./", 2) == 0) path += 2;
    for (int i = 0; i < count; i++) {
        const char *input = inputs[i];
        while (strncmp(input, "./", 2) == 0) input += 2;
        if (strcmp(path, input) == 0) return 1;
    }
    return 0;
}

/* Ritorna 1 se il documento chiesto come path scriverebbe sopra uno dei
 * count file da leggere di inputs: il suo .tex, il PDF dei grafici o il PDF
 * compilato. Aprirlo lo troncherebbe subito, prima di averlo letto. */
static int document_overwrites(const char *path, char *const *inputs, int count) {
    Document names;
    if (document_names(&names, path)) return 0;
    return path_among(names.tex_path, inputs, count) || path_among(names.plots_path, inputs, count) ||
           (names.want_pdf && path_among(path, inputs, count));
}

/* Comincia il documento *document nel file path e ne scrive il preambolo,
 * che è quello di tests/all.tex più il pacchetto per includere i grafici.
 * Con un nome che finisce in .pdf scrive il documento LaTeX con lo stesso
 * nome e l'estensione .tex, e document_close() poi lo compila. Ritorna NULL
 * se riesce, altrimenti il motivo, in italiano. Chi chiama controlla prima
 * che il documento non scriva sopra un file da leggere
 * (document_overwrites()). */
static const char *document_open(Document *document, const char *path) {
    const char *problem = document_names(document, path);
    if (problem) return problem;
    document->tex = fopen(document->tex_path, "w");
    if (!document->tex) return "cannot write the document";
    fprintf(document->tex, "\\documentclass[11pt,a4paper]{article}\n\\usepackage[T1]{fontenc}\n"
                           "\\usepackage[utf8]{inputenc}\n\\usepackage[english]{babel}\n"
                           "\\usepackage{amsmath,amssymb}\n\\usepackage{graphicx}\n\\usepackage[margin=2cm]{geometry}\n"
                           "\\setlength{\\parindent}{0pt}\n\\setlength{\\emergencystretch}{3em}\n"
                           "\\allowdisplaybreaks\n\n"
                           /* \arccot non è un comando di LaTeX né di amsmath, ma gli
                            * enunciati e le derivate lo scrivono (capitolo 27): senza
                            * questa riga un documento che lo contiene non si compila. */
                           "\\DeclareMathOperator{\\arccot}{arccot}\n"
                           /* \fitmath{f}: la formula f in una scatola, rimpicciolita
                            * alla larghezza della riga solo se ne è più larga
                            * (put_proof()). Usa solo graphicx, già caricato. */
                           "\\newsavebox{\\fitbox}\n"
                           "\\newcommand{\\fitmath}[1]{\\sbox{\\fitbox}{$\\displaystyle #1$}%%\n"
                           "  \\ifdim\\wd\\fitbox>\\linewidth\\resizebox{\\linewidth}{!}{\\usebox{\\fitbox}}\\else\\usebox{\\fitbox}\\fi}\n\n"
                           "\\title{Proofs}\n\\author{}\n\\date{}\n"
                           "\\begin{document}\n\\maketitle\n");
    return NULL;
}

/* Scrive il titolo di una parte del documento: il nome del file di enunciati
 * che sta per essere letto. */
static void document_section(Document *document, const char *title) {
    fprintf(document->tex, "\n\\section*{");

    /* Il titolo è un percorso, una parola sola per LaTeX: dopo ogni / e ogni
     * _ gli si permette di andare a capo, o uscirebbe dal margine. */
    for (const char *c = title; *c; c++) {
        char one[2] = {*c, 0};
        put_escaped(document->tex, one);
        if (*c == '/' || *c == '_') fputs("\\allowbreak{}", document->tex);
    }
    fprintf(document->tex, "}\n");
}

/* Apre (opening = 1) o chiude (opening = 0) l'elenco degli enunciati di un
 * file. */
static void document_list(Document *document, int opening) {
    fprintf(document->tex, opening ? "\\begin{enumerate}\n" : "\\end{enumerate}\n");
}

/* Apre una sezione dello studio con la numerazione che prosegue dal
 * resoconto: completed enunciati sono già stati stampati nello stesso file. */
static void document_study_list(Document *document, int number, const char *title, int completed) {
    fprintf(document->tex, "\n\\subsection*{%d. %s}\n", number, title);
    document_list(document, 1);
    if (completed) fprintf(document->tex, "\\setcounter{enumi}{%d}\n", completed);
}

/* Aggiunge plot al PDF vettoriale e include la pagina alla frazione width
 * della larghezza del testo. Un errore viene segnalato da document_close(). */
static void document_plot_page(Document *document, const PlFigure *plot, const char *width) {
    /* La pagina del grafico, e la sua inclusione. Il nome è senza cartella:
     * i due file stanno insieme (vedi compile_pdf()). */
    if (!document->plots) document->plots = pl_pdf_open(document->plots_path);
    if (!document->plots || !pl_pdf_savefig(document->plots, plot)) { document->plots_failed = 1; return; }
    const char *slash = strrchr(document->plots_path, '/');
    fprintf(document->tex, "\\begin{center}\n\\includegraphics[page=%d,width=%s\\textwidth]{%s}\n\\end{center}\n",
            ++document->plots_pages, width, slash ? slash + 1 : document->plots_path);
}

/* Chiude lo studio con la curva della funzione effettivamente controllata;
 * se il motore non l'ha ottenuta, ne dà conto nello stesso posto. */
static void document_study_graph(Document *document, int variable, const char *expression, const PlFigure *curve) {
    fprintf(document->tex, curve ? "\n\\clearpage\n\\subsection*{9. Final graph}\n" : "\n\\subsection*{9. Final graph}\n");
    if (curve) {
        fprintf(document->tex, "\\[\\fitmath{f(%c)=%s}\\]\n", variable, expression);
        document_plot_page(document, curve, "0.9");
        for (int d = 0; d < 2; d++) for (int i = 0; i < study_counts[d]; i++) {
            const StudyPoint *p = &study_points[d][i];
            const char *label = p->color == PL_GREEN ? "Local minimum (green)" :
                                p->color == PL_RED ? "Local maximum (red)" : "Inflection point (orange)";
            fprintf(document->tex, "%s at $%c=%s$.\\par\n", label, variable, p->label);
        }
    } else {
        fputs("Plot not available: a sign study with a checked table for the function is missing.\n", document->tex);
    }
}

/* Aggiunge il grafico cartesiano della condizione o i valori di un'induzione
 * e ne descrive i segni grafici al lettore. */
static void document_figure(Document *document, const PlFigure *plot, int values) {
    document_plot_page(document, plot, "0.8");
    if (values)
        fprintf(document->tex, "{\\small \\textbf{Graph.} The rows of the table: a dot for each value of the left side, and a line that joins the values "
                               "of the right side. Every dot lies on the line, because the two sides are the same number.}\n\n");
    else
        fprintf(document->tex, "{\\small \\textbf{Graph.} Each panel shows the two sides of one comparison, or one side and the axis when the other is $0$. "
                               "Green bands: where that comparison holds. Gray bands and dashed lines: where a side has no value. "
                               "Bottom line: where the whole condition holds.}\n\n");
}

/* Stampa i cerchi prima della tabella di verifica. L'angolo percorre la
 * circonferenza in senso antiorario; il motore fornisce già gli archi e
 * le due letture della stessa soluzione, prima in u e poi nell'incognita. */
static void document_circles(Document *document, const CircleStudy *study, const char *solution) {
    FILE *out = document->tex;
    char coefficient[64];
    if (frac_is_int(study->scale)) snprintf(coefficient, sizeof coefficient, "%lld", frac_num(study->scale));
    else snprintf(coefficient, sizeof coefficient, "\\frac{%lld}{%lld}", frac_num(study->scale), frac_den(study->scale));
    if (study->preimage_degree)
        fprintf(out, "On the circle we use $%c=%c^{%d}$. ", study->variable, study->preimage_variable, study->preimage_degree);
    fprintf(out, "\\textbf{Unit circle.} Let $%c=%s%c$. Starting from the right, go around the circle counterclockwise. ",
            study->variable == 'u' ? 'v' : 'u', strcmp(coefficient, "1") ? coefficient : "", study->variable);
    fprintf(out, "The cosine is the horizontal coordinate and the sine the vertical one. Blue marks the solutions and grey "
                 "the excluded angles. A filled dot is included, an open dot is excluded. On the green line the ticks are "
                 "multiples of $\\pi$.\n\n");
    for (int i = 0; i < study->count; i++) {
        const CircleTurn *turn = &study->turns[i];
        if (study->count > 1 || turn->turn)
            fprintf(out, "\\noindent The turn from $%lld\\pi$ to $%lld\\pi$. ", 2 * turn->turn, 2 * turn->turn + 2);
        document_plot_page(document, turn->plot, "0.52");
        if (turn->start != turn->end)
            fprintf(out, "On the right half-axis the direction of the two endpoints coincides. The dot represents "
                         "the start of the turn (%s) and the end is %s.\\par\n", turn->start ? "included" : "excluded", turn->end ? "included" : "excluded");
    }
    if (study->angles[0])
        fprintf(out, "In terms of the angle we obtain\\[\\fitmath{%s}.\\]\n", study->angles);
    if (strcmp(coefficient, "1"))
        fprintf(out, "We divide by $%s$, which is positive and keeps the direction of the inequalities. ", coefficient);
    if (study->preimage_degree)
        fprintf(out, "Back to the two branches of $%c$, with $k=0,1,2,\\ldots$. ", study->preimage_variable);
    fprintf(out, "The solutions in $%c$ are\\[\\fitmath{%s}.\\]\n",
            study->preimage_degree ? study->preimage_variable : study->variable, solution);
}

/* Scrive il cammino scelto in 27n. Ogni ordine ha un risultato; per una
 * sostituzione si mostra anche la derivata interna. Un gruppo polinomiale
 * più lungo usa la linearità e la regola di potenza in una sola riga. */
static void document_short_derivative(FILE *out, const Explanation *work, const Verdict *verdict) {
    static const char *const rules[] = {
        [RULE_SUM] = "Linearity", [RULE_FACTOR] = "Constant factor",
        [RULE_PRODUCT] = "Product rule", [RULE_QUOTIENT] = "Quotient rule",
        [RULE_POWER] = "Derivative of a power", [RULE_EXPONENTIAL] = "Derivative of the exponential",
        [RULE_TOWER] = "Logarithmic differentiation", [RULE_FUNCTION] = "Derivative of the function"
    };
    int x = work->variable;
    for (int i = 1; i < work->steps && work->step[i].kind == EXPLAIN_DERIVATIVE_ORDER;) {
        const ExplainStep *round = &work->step[i++];
        int end = i;
        while (end < work->steps && work->step[end].kind == EXPLAIN_DERIVE) end++;
        if (round->group) {
            fprintf(out, "We return to the first derivative computed in exercise~%d.\\par\n", round->group);
            if (work->step[0].count == 1)
                fprintf(out, "\\[\\fitmath{f'(%c) = %s}\\]\n", x, round->text[3] ? round->text[3] : round->text[1]);
        } else if (round->text[3]) {
            if (round->count == 1) fputs("We write $f=P e^G$. By the product and chain rules, $(P "
                                         "e^G)'=(P'+P G')e^G$.\\par\n", out);
            fputs("\\[\\fitmath{f", out);
            if (round->count <= 2) fputs(round->count == 1 ? "'" : "''", out);
            else fprintf(out, "^{(%d)}", round->count);
            fprintf(out, "(%c) = %s", x, round->text[2]);
            if (strcmp(round->text[2], round->text[3])) fprintf(out, " = %s", round->text[3]);
            fputs("}\\]\n", out);
        } else {
            if (work->step[0].count > 1) fprintf(out, "\\par\\textbf{Derivative of order %d.}\\par\n", round->count);
            if (i == end)
                fprintf(out, "\\[\\fitmath{\\frac{d}{d%c}\\left(%s\\right) = %s}\\]\n", x, round->text[0], round->text[1]);
            for (int start = i; start < end;) {
                int next = work->step[start].next;
                const ExplainStep *last = &work->step[next - 1];
                fputs(next > start + 2 ? "We differentiate the polynomial term by term" : rules[last->flag], out);
                if (last->group && next <= start + 2) fputs(" and chain rule", out);
                fputs(".\n\\[\\fitmath{", out);
                if (next == start + 2)
                    fprintf(out, "\\left(%s\\right)' = %s,\\qquad ", work->step[start].text[0], work->step[start].text[1]);
                fprintf(out, "\\frac{d}{d%c}\\left(%s\\right) = %s}\\]\n", x, last->text[0], next == end ? round->text[1] : last->text[1]);
                start = next;
            }
        }
        i = end;
    }
    if (verdict->note) {
        fputs("The formula holds ", out);
        put_escaped(out, verdict->note);
        fputs(".\\par\n", out);
    }
}

/* Scrive una voce dell'elenco: l'enunciato com'è scritto nel file (formula,
 * o NULL se l'\item non ha una formula leggibile), poi la dimostrazione del
 * verdetto, o in sua mancanza il verdetto stesso, e infine il grafico plot,
 * se non è NULL.
 *
 * Se il motore ha registrato una spiegazione dell'enunciato (explanation
 * con dei passi, e un verdetto che ha la sua dimostrazione) la voce comincia
 * da lì: che cosa si chiede, il grafico, i passi; la dimostrazione viene in
 * fondo, in piccolo, come registro di ciò che i passi hanno spiegato. Senza
 * spiegazione la voce è quella di sempre. */
static void document_item(Document *document, const char *formula, const Verdict *verdict, const PlFigure *plot, const Explanation *explanation) {
    FILE *tex = document->tex;
    int explained = explanation && explanation->steps > 0 && verdict->proof;
    fprintf(tex, "\\item ");

    /* La formula letta da "$\displaystyle ...$" comincia già con quel
     * comando: non lo si scrive due volte. Una troppo larga per la riga va in
     * evidenza, stretta se serve, come nelle dimostrazioni (put_proof()). */
    if (formula && long_formula(formula, strlen(formula))) put_display(tex, formula, strlen(formula), 0);
    else if (formula) fprintf(tex, strncmp(formula, "\\displaystyle", 13) == 0 ? "$%s$\n\n" : "$\\displaystyle %s$\n\n", formula);
    if (verdict->outcome == SOLVED && circles.count && verdict->detail == solution_text)
        document_circles(document, &circles, verdict->detail);
    else if (verdict->outcome == SOLVED && circles.requested && verdict->detail == solution_text)
        fputs("The full circle is not available for this table. The points and intervals are given in the working.\\par\n", tex);
    int derivative = compact_proofs && explained && explanation->request == EXPLAIN_DERIVATIVE &&
                     verdict->outcome == SOLVED && verdict->certificate;
    int short_table = compact_proofs && explained && explanation->request == EXPLAIN_SOLVE && explanation->short_table;
    int reference = study_table.reference && compact_study_item && verdict->outcome == SOLVED &&
                    verdict->detail == solution_text && excluded_text[0] && !verdict->note;
    if (reference) {
        fprintf(tex, "From the sign table of exercise~%d we read the columns that satisfy the "
                     "required comparison.\\par\n", study_table.reference);
    } else if (derivative) {
        document_short_derivative(tex, explanation, verdict);
    } else if (short_table) {
        put_explanation_steps(tex, explanation, 1);
    } else if (explained) {
        put_explanation_opening(tex, explanation);
    } else if (verdict->proof) {
        put_proof(tex, verdict->proof);
        fprintf(tex, "\n\n");
    } else {
        fprintf(tex, "\\textbf{No proof.} ");
        put_plain_text(tex, verdict);
        fprintf(tex, "\n\n");
    }
    if (plot && verdict->proof) document_figure(document, plot, explained && explanation->request == EXPLAIN_INDUCTION);
    if (verdict->proof) for (const SolutionPage *page = solution_pages; page; page = page->next) {
        if (page->caption[0]) {
            fprintf(tex, "\\par\\noindent %s\\par\\nobreak\n", page->caption);
            document_plot_page(document, page->plot, "0.8");
        } else document_figure(document, page->plot, 0);
    }
    if (verdict->outcome == SOLVED && verdict->detail == solution_text && excluded_text[0])
        fprintf(tex, "\\textbf{Reading the line.} In the required set the condition holds "
                     "for\\[\\fitmath{%s}\\] and is excluded for\\[\\fitmath{%s}.\\]\n", verdict->detail, excluded_text);
    if (!explained || reference || derivative || short_table) return;

    /* I passi, e poi la dimostrazione: il \par chiude l'ultimo capoverso
     * prima che finisca il carattere piccolo, che altrimenti non varrebbe
     * per la sua interlinea. */
    put_explanation_steps(tex, explanation, 0);
    fprintf(tex, "{\\small \\textbf{The proof on record.} ");
    put_proof(tex, verdict->proof);
    fprintf(tex, "\\par}\n\n");
}

/* Finisce il documento: chiude il file LaTeX e il PDF dei grafici e, se era
 * stato chiesto un PDF, lo fa compilare. Ritorna NULL se tutto è riuscito,
 * altrimenti che cosa non è riuscito, in italiano: il testo vale fino alla
 * chiamata successiva. */
static const char *document_close(Document *document) {
    static char problem[1200];
    problem[0] = '\0';
    fprintf(document->tex, "\\end{document}\n");
    if (fclose(document->tex) != 0) snprintf(problem, sizeof problem, "the document %s was not written in full", document->tex_path);
    if ((document->plots && !pl_pdf_close(document->plots)) || document->plots_failed)
        snprintf(problem, sizeof problem, "the PDF of the plots %s was not written in full", document->plots_path);
    else if (!problem[0] && document->want_pdf && !compile_pdf(document->tex_path))
        snprintf(problem, sizeof problem, "no LaTeX compiler produced the PDF; the document %s remains", document->tex_path);
    return problem[0] ? problem : NULL;
}
