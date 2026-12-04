/* Ricerca delle primitive e dei valori, con controlli sull'intervallo
 * chiuso, sulla non esistenza del limite e su risultati falsi vicini.
 * Dalla radice del progetto:
 * cc -std=c11 -O2 -Wall -Wextra -o /tmp/test_integral_families tests/integrals/test_radical_quartic_oscillatory.c && /tmp/test_integral_families
 */
#include "../statement_checks.h"

/* Verifica le richieste senza risposte suggerite. Le primitive stampate
 * rientrano come enunciati; per l'area si confronta il semicerchio di
 * raggio uno, per la divergenza si richiedono le due successioni. */
static int check_requests(void) {
    char *file = read_file("tests/integrals/radical_quartic_oscillatory_requests.tex");
    if (!file) return 0;
    const char *pos = file, *item, *end;
    int count = 0, ok = 1;
    while (next_item(&pos, &item, &end)) {
        Item input;
        if (read_item(item, end, &input)) { ok = 0; break; }
        Verdict v = prove(input.formula, 'n', 0, 0);
        count++;
        int valid = v.outcome == SOLVED && v.proof && v.detail && !explanation.steps;
        if (valid && count <= 3) {
            char statement[2 * MAX_FORMULA];
            snprintf(statement, sizeof statement, "%s = %s", input.formula, v.detail);
            const char *step = count == 1 ? "Confrontando i coefficienti" : count == 2 ? "fratti semplici" : "Integriamo per parti";
            valid = strstr(v.proof, step) && (count != 2 || v.certificate) && prove(statement, 'n', 0, 0).outcome == PROVED;
        } else if (valid && count == 4) {
            valid = strstr(v.proof, "integrale è proprio") && !strcmp(v.detail, "\\frac{1}{2}\\,\\pi");
        } else if (valid && count == 5) {
            valid = strstr(v.detail, "non esiste") && strstr(v.proof, "a_n=") && strstr(v.proof, "b_n=");
        }
        if (!valid) { printf("Request %d did not return the checked result\n", count); ok = 0; }
    }
    free(file);
    return ok && count == 5;
}

int main(void) {
    engine_init();
    explanations_wanted = compact_proofs = 1;
    int ok = check_requests();
    explanations_wanted = compact_proofs = 0;
    /* Cambiano il centro, il raggio, la variabile, il numeratore, il verso
     * dell'integrale e il segno sbagliato della costante moltiplicativa.
     * Un integrale periodico su un periodo finito può invece valere zero. */
    const char *true_cases[] = {
        "\\int \\sqrt{4-(t-1)^2}\\,dt=(t-1)\\sqrt{4-(t-1)^2}/2+2\\arcsin((t-1)/2)+c",
        "\\int \\arccos(2t)\\,dt=t\\arccos(2t)-\\sqrt{1-4t^2}/2+c",
        "\\int_{1}^{-1}\\sqrt{1-x^2}\\,dx=-\\pi/2",
        "\\int_0^1 x^2/\\sqrt{1-x^2}\\,dx=\\pi/4",
        "\\int_{-\\infty}^0 \\cos(3t)\\,dt\\notin\\mathbb{R}",
        "\\int_0^{2\\pi}\\cos x\\,dx=0",
        "\\int_0^{\\infty} e^{-x}\\,dx=1"
    };
    const char *false_cases[] = {
        "\\int \\sqrt{1-x^2}\\,dx=(x\\sqrt{1-x^2}-\\arcsin x)/2+c",
        "\\int \\arcsin x\\,dx=x\\arcsin x-\\sqrt{1-x^2}+c",
        "\\int \\frac{dx}{x^4+1}=\\arctan(x^2)+c",
        "\\int_{-1}^1\\sqrt{1-x^2}\\,dx=\\pi",
        "\\int_0^{\\infty}\\cos x\\,dx=0",
        "\\int_0^{\\infty}\\cos(2t)\\,dt=+\\infty",
        "\\int_{+\\infty}^{0}\\cos(t)\\,dt=-\\infty",
        "\\int_0^{\\infty}\\cos x\\,dx\\in\\mathbb{R}"
    };
    for (size_t i = 0; i < sizeof true_cases / sizeof *true_cases; i++)
        if (prove(true_cases[i], 'n', 0, 0).outcome != PROVED) { printf("True identity %zu was not proved\n", i + 1); ok = 0; }
    for (size_t i = 0; i < sizeof false_cases / sizeof *false_cases; i++)
        if (prove(false_cases[i], 'n', 0, 0).outcome != REFUTED) { printf("False identity %zu was not refuted\n", i + 1); ok = 0; }
    Verdict quartic = prove("\\int (x^2+3)/(x^4+x^2+4)\\,dx", 'n', 0, 0);
    if (quartic.outcome != SOLVED || !quartic.certificate) { puts("The scaled quartic needs a checked primitive"); ok = 0; }
    Verdict outside = prove("\\int_{-2}^2\\sqrt{1-x^2}\\,dx=\\pi/2", 'n', 0, 0);
    if (outside.outcome == PROVED || outside.outcome == SOLVED || unjustified_steps) { puts("Domain or independent checks failed"); ok = 0; }
    return ok ? 0 : 1;
}
