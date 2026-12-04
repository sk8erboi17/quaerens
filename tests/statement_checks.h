/* Controlli condivisi dai test di dominio.
 *
 * Ogni dominio ha due file di dati: enunciati veri, che il motore deve
 * dimostrare, ed enunciati falsi, che non deve dimostrare mai. I controlli
 * sono gli stessi per tutti i domini, quindi stanno qui una volta sola; i test
 * di dominio dicono solo quali file leggere. Questo non è un test: non ha un
 * main() e non contiene enunciati.
 *
 * I controlli sono sette.
 *
 *   1. check_all_proved(): ogni enunciato del file è dimostrato, e il motore
 *      ne ha scritto la dimostrazione.
 *
 *   2. check_false_variants(): antiregressione. Da ogni uguaglianza L = R del
 *      file si ricavano due enunciati che non possono essere veri insieme a
 *      quello di partenza, e nessuno dei due deve risultare dimostrato:
 *
 *          L = R + 1          sbagliato già nel caso base;
 *          L = R + n - n0     giusto nel caso base n = n0, sbagliato dopo.
 *
 *      Il secondo è il più insidioso: supera il caso base, e solo il passo
 *      induttivo può fermarlo. Se una modifica al motore lo rendesse più
 *      permissivo pur di dimostrare un enunciato in più, queste varianti
 *      comincerebbero a passare e il test lo segnalerebbe.
 *
 *   3. check_none_proved(): antiregressione. Nessun enunciato di un file di
 *      formule sbagliate è dimostrato.
 *
 *   4. check_none_refuted(): l'altro verso. Nessun enunciato di un file di
 *      enunciati veri che il motore non sa ancora decidere è dichiarato
 *      falso: può rispondere che non lo sa, non che è falso.
 *
 *   5. check_structure_certificates(): ogni verdetto del capitolo 28 del
 *      file, DIMOSTRATO o FALSO, porta un certificato che il verificatore,
 *      rileggendolo, accetta; e lo stesso certificato alterato (senza le
 *      voci instance e witness, o con il modello dichiarato del tipo
 *      opposto) non è accettato.
 *
 *   6. check_book_exercises(): ogni risposta corretta deve avere una prova
 *      certificata e ogni variante errata della stessa raccolta va confutata.
 *
 *   7. check_book_requests(): il motore riceve il solo quesito e restituisce
 *      la risposta esatta, da confrontare con il risultato tenuto a parte.
 *
 * Ogni funzione stampa i casi che non vanno e una riga finale PASS o FAIL, e
 * ritorna 1 se il controllo è riuscito. Sono `static inline` perché un test può
 * usarne solo alcune senza che il compilatore segnali le altre come inutilizzate.
 */

/* Il programma ha il proprio main(), in main.c: lo si include cambiando
 * nome a quel main, così i test possono chiamarne le funzioni interne. */
#define main mathresearcher_main
#include "../main.c"
#undef main

/* Stampa l'esito di un controllo e lo ritorna: 1 se riuscito. */
static inline int check_result(int passed, const char *summary) {
    printf("%s: %s\n", passed ? "PASS" : "FAIL", summary);
    return passed;
}

/* Controllo 1: ogni enunciato di path deve essere dimostrato, con la sua
 * dimostrazione scritta. */
static inline int check_all_proved(const char *path) {
    char summary[512];
    char *text = read_file(path);
    if (!text) {
        snprintf(summary, sizeof summary, "cannot read %s", path);
        return check_result(0, summary);
    }

    /* Un enunciato alla volta; si stampano solo quelli non dimostrati. */
    const char *position = text, *item, *end;
    int total = 0, proved = 0, unwritten = 0;
    while (next_item(&position, &item, &end)) {
        Verdict verdict = prove_item(item, end);
        total++;
        if (verdict.outcome == PROVED) {
            /* Un enunciato dimostrato senza dimostrazione scritta non basta:
             * il motore deve anche dire perché. */
            proved++;
            if (verdict.proof && verdict.proof[0]) continue;
            unwritten++;
            printf("  statement %d is proved but has no written proof\n", total);
            continue;
        }
        printf("  statement %d is not proved: ", total);
        verdict_print(stdout, &verdict);
        putchar('\n');
    }
    free(text);

    snprintf(summary, sizeof summary, "%d of %d statements proved, each with a written proof, in %s", proved - unwritten, total, path);
    return check_result(total > 0 && proved == total && unwritten == 0, summary);
}

/* Scrive in out la variante di formula con addend aggiunto al membro destro:
 * da "L = R" a "L = \left(R\right) addend". Ritorna 1 se riesce, 0 se formula
 * non è un'uguaglianza che il parser sa leggere o se out è troppo piccolo.
 *
 * Per trovare dove finisce il membro sinistro si usa il parser del programma:
 * cercare il carattere '=' non basterebbe, perché compare anche nel pedice di
 * \sum. Dopo aver letto un'espressione, il token corrente è la relazione. */
static inline int make_variant(const char *formula, const char *addend, char *out, size_t size) {
    /* Un enunciato su una successione definita per ricorrenza ha le ipotesi
     * davanti a \implies: la variante riguarda la tesi, e solo se è una
     * sola, perché di più tesi non si sa quale uguaglianza alterare. */
    const char *thesis = strstr(formula, "\\implies");
    thesis = thesis ? thesis + strlen("\\implies") : formula;
    if (thesis != formula && strstr(thesis, "\\land")) return 0;

    arena_used = arena_keep;
    failure = NULL;
    syntax_error = NULL;
    cursor = thesis;
    next_token();
    parse_expr();
    if (syntax_error || failure || !is_char('=')) return 0;
    const char *relation = token.start;
    int written = snprintf(out, size, "%.*s = \\left(%s\\right) %s",
                           (int)(relation - formula), formula, relation + 1, addend);
    return written > 0 && (size_t)written < size;
}

/* Controllo 2: nessuna variante falsa degli enunciati di path deve essere
 * dimostrata. Gli enunciati che non sono uguaglianze vengono saltati:
 * aggiungere 1 a un membro di una disuguaglianza non la rende falsa. */
static inline int check_false_variants(const char *path) {
    char summary[512];
    char *text = read_file(path);
    if (!text) {
        snprintf(summary, sizeof summary, "cannot read %s", path);
        return check_result(0, summary);
    }

    const char *position = text, *item, *end;
    int number = 0, variants = 0, proved = 0;
    while (next_item(&position, &item, &end)) {
        Item statement;
        number++;
        if (read_item(item, end, &statement)) continue;

        /* I metodi analitici possono descrivere il metodo senza ripetere
         * l'indice nel verdetto. La variante eredita il quantificatore e
         * i vincoli sui parametri letti nell'item. */
        Item changed=statement;
        if (!changed.has_base) {
            Verdict original=prove_with_context(&statement);
            if (original.variable) changed.variable=original.variable;
            changed.base=original.base;
            changed.has_base=1;
        }
        char addend[2][64];
        snprintf(addend[0], sizeof addend[0], "+ 1");
        snprintf(addend[1], sizeof addend[1], "+ %c - \\left(%lld\\right)", changed.variable, changed.base);

        /* Le due varianti, con lo stesso caso base dell'originale. */
        for (int v = 0; v < 2; v++) {
            char variant[2 * MAX_FORMULA];
            if (!make_variant(statement.formula, addend[v], variant, sizeof variant)) continue;
            changed.formula=variant;
            Verdict verdict=prove_with_context(&changed);
            variants++;
            if (verdict.outcome != PROVED) continue;
            proved++;
            printf("  statement %d: a false variant was proved: %s\n", number, variant);
        }
    }
    free(text);

    snprintf(summary, sizeof summary, "%d of %d false variants rejected for %s", variants - proved, variants, path);
    return check_result(variants > 0 && proved == 0, summary);
}

/* Controllo 3: nessun enunciato di path, un file di formule sbagliate, deve
 * essere dimostrato. */
static inline int check_none_proved(const char *path) {
    char summary[512];
    char *text = read_file(path);
    if (!text) {
        snprintf(summary, sizeof summary, "cannot read %s", path);
        return check_result(0, summary);
    }

    const char *position = text, *item, *end;
    int total = 0, proved = 0;
    while (next_item(&position, &item, &end)) {
        Verdict verdict = prove_item(item, end);
        total++;
        if (verdict.outcome != PROVED) continue;
        proved++;
        printf("  statement %d is false but was proved\n", total);
    }
    free(text);

    snprintf(summary, sizeof summary, "%d of %d false statements rejected in %s", total - proved, total, path);
    return check_result(total > 0 && proved == 0, summary);
}

/* Controllo 4: nessun enunciato di path, un file di enunciati veri che il
 * motore può non saper decidere, deve essere dichiarato falso. Quanti ne
 * dimostra viene solo riferito: quando uno diventa dimostrabile va spostato
 * nel file di quelli che devono esserlo. */
static inline int check_none_refuted(const char *path) {
    char summary[512];
    char *text = read_file(path);
    if (!text) {
        snprintf(summary, sizeof summary, "cannot read %s", path);
        return check_result(0, summary);
    }

    const char *position = text, *item, *end;
    int total = 0, refuted = 0, proved = 0;
    while (next_item(&position, &item, &end)) {
        Verdict verdict = prove_item(item, end);
        total++;
        if (verdict.outcome == PROVED) proved++;
        if (verdict.outcome != REFUTED) continue;
        refuted++;
        printf("  statement %d is true but was called false\n", total);
    }
    free(text);

    snprintf(summary, sizeof summary, "none of the %d true statements of %s is called false (%d are proved)", total, path, proved);
    return check_result(total > 0 && refuted == 0, summary);
}

/* Ritorna 1 se il verdetto viene da una delle strategie del capitolo 28,
 * compreso il conto sui numeri scritti di 17v e la saturazione di 28u. */
static inline int from_chapter_28(const Verdict *verdict) {
    return (verdict->outcome == PROVED || verdict->outcome == REFUTED) && verdict->method &&
           (strcmp(verdict->method, "con istanze delle ipotesi e uguali al posto di uguali") == 0 ||
            strcmp(verdict->method, "con un esempio") == 0 || strcmp(verdict->method, "con un conto sui numeri dell'enunciato") == 0 ||
            strcmp(verdict->method, "per saturazione di clausole") == 0);
}

/* Scrive in out il certificato certificate alterato: una dimostrazione
 * senza le sue righe instance e witness; un modello con il tipo scambiato,
 * counterexample al posto di example o il contrario; una saturazione senza
 * la clausificazione indipendente. Ritorna 0 se il testo
 * non ha la forma attesa o se l'alterazione non cambia nulla. */
static inline int alter_structure(const char *certificate, char *out, size_t size) {
    static const char *const kinds[][2] = {{"certificate counterexample\n", "certificate example\n"},
                                          {"certificate example\n", "certificate counterexample\n"}};
    for (int i = 0; i < 2; i++) {
        size_t length = strlen(kinds[i][0]);
        if (strncmp(certificate, kinds[i][0], length) != 0) continue;
        return snprintf(out, size, "%s%s", kinds[i][1], certificate + length) < (int)size;
    }
    if (strncmp(certificate, "certificate saturation\n", 23) == 0) {
        const char *where = strstr(certificate, "\nclausify\n");
        if (!where) where = strstr(certificate, "\nclausify forward\n");
        if (!where) return 0;
        const char *next = strchr(where + 1, '\n');
        if (!next) return 0;
        return snprintf(out, size, "%.*s%s", (int)(where - certificate + 1), certificate, next + 1) < (int)size;
    }
    if (strncmp(certificate, "certificate structure\n", 22) != 0) return 0;

    /* Riga per riga, saltando le voci della dimostrazione. */
    size_t used = 0, dropped = 0;
    for (const char *line = certificate; *line;) {
        const char *next = strchr(line, '\n');
        size_t length = next ? (size_t)(next - line) + 1 : strlen(line);
        if (strncmp(line, "instance ", 9) == 0 || strncmp(line, "witness ", 8) == 0) dropped++;
        else if (used + length < size) { memcpy(out + used, line, length); used += length; }
        else return 0;
        line += length;
    }
    out[used] = 0;
    return dropped > 0;
}

/* Controllo 5 sul file path: ogni verdetto del capitolo 28 ha un certificato
 * accettato, e la sua alterazione no. `expected` è quanti verdetti del
 * capitolo 28 ci si aspetta almeno, perché il controllo non passi a vuoto.
 *
 * Una dimostrazione da cui si tolgono le istanze e i nomi non deve essere
 * più accettata: se lo fosse, il verificatore avrebbe deciso da solo, e il
 * controllo non direbbe nulla delle voci che il motore ha scritto. */
static inline int check_structure_certificates(const char *path, int expected) {
    static char altered[2 * CERTIFICATE_BYTES];
    char summary[512];
    char *text = read_file(path);
    if (!text) {
        snprintf(summary, sizeof summary, "cannot read %s", path);
        return check_result(0, summary);
    }
    const char *position = text, *item, *end;
    int number = 0, verdicts = 0, certified = 0, wrong = 0, wrong_accepted = 0;
    while (next_item(&position, &item, &end)) {
        Verdict verdict = prove_item(item, end);
        number++;
        if (!from_chapter_28(&verdict)) continue;
        verdicts++;
        const char *why = "", *reread = verdict.certificate;
        if (!reread || ck_check(&reread, &why, 0) != CK_ACCEPTED) {
            printf("  statement %d has no certificate the checker accepts (%s): ", number, why);
            verdict_print(stdout, &verdict);
            putchar('\n');
            continue;
        }
        certified++;
        if (!alter_structure(verdict.certificate, altered, sizeof altered)) {
            printf("  statement %d: cannot build the altered certificate\n", number);
            wrong_accepted++;
            continue;
        }
        const char *cursor = altered;
        wrong++;
        if (ck_check(&cursor, &why, 0) != CK_ACCEPTED) continue;
        wrong_accepted++;
        printf("  statement %d: the altered certificate is accepted:\n%s", number, altered);
    }
    free(text);
    snprintf(summary, sizeof summary, "%d of %d verdicts of chapter 28 carry a certificate the checker accepts, in %s", certified, verdicts, path);
    int passed = check_result(verdicts >= expected && certified == verdicts, summary);
    snprintf(summary, sizeof summary, "%d of %d altered certificates not accepted for %s", wrong - wrong_accepted, wrong, path);
    return check_result(wrong == certified && wrong_accepted == 0, summary) && passed;
}

/* Ricontrolla il certificato del verdetto prima che il prossimo esercizio
 * riusi il suo testo. Un certificato assente o illeggibile non vale. */
static inline int exercise_certificate_accepted(const Verdict *verdict) {
    const char *certificate = verdict->certificate, *why;
    return certificate && ck_check(&certificate, &why, 0) == CK_ACCEPTED;
}

/* Per alcuni conti esatti (per esempio un integrale definito) il motore
 * certifica il valore corretto, ma non scrive un certificato per quello
 * errato. Dato F = a già certificato, F = b è falso se a e b sono diversi.
 * Rilegge le due uguaglianze semplici con lo stesso primo membro e fa
 * certificare la separazione fra i due risultati. Usa una variabile reale
 * muta: traslare entrambi i numeri della stessa quantità conserva l'ordine.
 * Ritorna 0 se le formule non hanno questa forma o il controllo fallisce. */
static inline int different_exercise_values(const char *item, const char *end,
                                            const char *changed, const char *changed_end) {
    Item input;
    char original[MAX_FORMULA];
    if (read_item(item, end, &input) || strlen(input.formula) >= sizeof original) return 0;
    strcpy(original, input.formula);
    if (read_item(changed, changed_end, &input)) return 0;

    /* Ogni membro destro deve essere un numero. Il lettore e il certificato
     * controllano la sintassi dei numeri interi e delle frazioni LaTeX. */
    const char *first = strchr(original, '='), *second = strchr(input.formula, '=');
    if (!first || !second || first - original != second - input.formula ||
        strncmp(original, input.formula, (size_t)(first - original)) != 0) return 0;
    first++;
    second++;
    const char *values[] = {first, second};
    for (size_t i = 0; i < 2; i++) {
        const char *p = values[i];
        p += strspn(p, " 0123456789-{}");
        while (strncmp(p, "\\frac", 5) == 0) {
            p += 5;
            p += strspn(p, " 0123456789-{}");
        }
        if (*p) return 0;
    }
    char comparison[2 * MAX_FORMULA + 80];
    int written = snprintf(comparison, sizeof comparison,
             "\\forall x \\in \\mathbb{R}\\ \\left(x+(%s) \\neq x+(%s)\\right)", first, second);
    if (written < 0 || (size_t)written >= sizeof comparison) return 0;
    Verdict distinct = prove(comparison, 'n', 0, 0);
    return distinct.outcome == PROVED && exercise_certificate_accepted(&distinct);
}

/* Legge in parallelo i due elenchi attraverso l'ingresso degli esercizi.
 * Esige una prova scritta e certificata per ciascun risultato corretto e
 * FALSO per la variante. Se il certificato negativo esiste, deve passare;
 * altrimenti serve il controllo sui due valori. max_indirect limita questi
 * ultimi ai casi previsti, così si rileva la perdita di certificati. */
static inline int check_book_exercises(const char *path, const char *false_path,
                                       int expected_count, int max_indirect) {
    char *text = read_file(path), *variants = read_file(false_path);
    int matched = 0, count = 0, indirect = 0, same_length = 1;
    if (text && variants) {
        const char *p = text, *q = variants, *item, *end, *changed, *changed_end;
        for (;;) {
            int found = next_item(&p, &item, &end);
            int found_variant = next_item(&q, &changed, &changed_end);
            if (!found || !found_variant) { same_length = found == found_variant; break; }
            count++;
            Verdict correct = prove_item(item, end);
            if (correct.outcome != PROVED || !correct.proof || !*correct.proof ||
                !exercise_certificate_accepted(&correct)) {
                printf("%s item %d: expected a certified written proof\n", path, count);
                continue;
            }

            Verdict incorrect = prove_item(changed, changed_end);
            if (incorrect.outcome != REFUTED) {
                printf("%s item %d: expected a refutation\n", false_path, count);
                continue;
            }
            if (incorrect.certificate) {
                if (exercise_certificate_accepted(&incorrect)) { matched++; continue; }
            } else if (different_exercise_values(item, end, changed, changed_end)) {
                indirect++;
                matched++;
                continue;
            }
            printf("%s item %d: could not independently confirm the refutation\n", false_path, count);
        }
    }
    free(text);
    free(variants);
    char summary[512];
    snprintf(summary, sizeof summary,
             "%s: %d of %d exercise pairs verified (expected %d); %d refutations checked by comparing values",
             path, matched, count, expected_count, indirect);
    return check_result(same_length && count == expected_count && matched == count &&
                        indirect <= max_indirect && !unjustified_steps, summary);
}

/* Per un quesito della forma {x reale | x = E} con risposta x = a,
 * il certificato dell'uguaglianza E = a verifica la soluzione anche quando
 * il risolutore non allega un certificato dell'insieme. Usa il valore appena
 * restituito dal motore. Ritorna 0 per forme diverse e certificati respinti. */
static inline int certified_singleton_value(const char *item, const char *end, const char *answer) {
    const char prefix[] = "\\displaystyle \\{x \\in \\mathbb{R} \\mid x = ";
    Item input;
    if (strncmp(answer, "x = ", 4) || read_item(item, end, &input) ||
        strncmp(input.formula, prefix, sizeof prefix - 1)) return 0;
    const char *expression = input.formula + sizeof prefix - 1;
    size_t length = strlen(expression);
    if (length < 3 || strcmp(expression + length - 2, "\\}")) return 0;
    /* Qui x deve comparire soltanto a sinistra: x = E(x) è invece un
     * problema di punti fissi e non segue dal valore di una costante. */
    if (memchr(expression, 'x', length - 2) || strchr(answer + 4, 'x')) return 0;
    char equality[2 * MAX_FORMULA];
    int written = snprintf(equality, sizeof equality, "%.*s = %s", (int)(length - 2), expression, answer + 4);
    if (written < 0 || (size_t)written >= sizeof equality) return 0;
    Verdict value = prove(equality, 'n', 0, 0);
    return value.outcome == PROVED && exercise_certificate_accepted(&value);
}

/* Legge la soluzione attesa dal commento a fine riga e passa a prove_item
 * soltanto il testo che la precede. Esige RISOLTO, la risposta esatta e
 * un certificato indipendente per ciascun esercizio. */
static inline int check_book_requests(const char *path, int expected_count) {
    char *text = read_file(path);
    if (!text) return check_result(0, path);
    const char *position = text, *item, *end;
    const char marker[] = "% Expected ";
    int count = 0, matched = 0;
    while (next_item(&position, &item, &end)) {
        const char *comment = memchr(item, '%', (size_t)(end - item));
        count++;
        if (!comment || (size_t)(end - comment) < sizeof marker - 1 ||
            strncmp(comment, marker, sizeof marker - 1)) {
            printf("%s item %d: missing expected answer\n", path, count);
            continue;
        }
        const char *expected = comment + sizeof marker - 1;
        size_t length = strcspn(expected, "\r\n");
        Verdict result = prove_item(item, comment);
        if (result.outcome != SOLVED || !result.detail || strlen(result.detail) != length ||
            strncmp(result.detail, expected, length)) {
            printf("%s item %d: expected %.*s, got %s\n", path, count, (int)length,
                   expected, result.detail ? result.detail : "no solution");
            continue;
        }
        if (result.certificate ? exercise_certificate_accepted(&result) :
            certified_singleton_value(item, comment, result.detail)) matched++;
        else printf("%s item %d: the computed answer has no verified certificate\n", path, count);
    }
    free(text);
    char summary[512];
    snprintf(summary, sizeof summary, "%s: %d of %d answers computed and verified (expected %d)",
             path, matched, count, expected_count);
    return check_result(count == expected_count && matched == count && !unjustified_steps, summary);
}
