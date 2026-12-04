/* Ricontrollo delle leggi di conteggio dopo una selezione indipendente.
 * Dalla radice:
 * cc -std=c11 -O2 -Wall -Wextra -Werror tests/checker/test_thinning.c -o /tmp/test_thinning && /tmp/test_thinning
 */
#define main standalone_checker_main
#include "../../checker.c"
#undef main

/* Costruisce un certificato dai dati del caso e verifica l'accettazione. */
static int check_law(const char *source, const char *keep, const char *result, int accepted) {
    char text[1024];
    snprintf(text, sizeof text, "certificate thinning\nsource %s\nretention %s\nresult %s\nend\n", source, keep, result);
    const char *cursor = text, *why = NULL;
    if ((ck_check(&cursor, &why, 100000) == CK_ACCEPTED) == accepted) return 1;
    fprintf(stderr, "Unexpected thinning verdict: %s with %s -> %s\n", source, keep, result);
    return 0;
}

/* Le alterazioni riguardano il dominio, il parametro ricavato e la legge
 * restituita, compresa la numerosità che deve ancora valere dopo la selezione. */
int main(void) {
    int ok = check_law("Poisson t", "p", "Poisson (* t p)", 1);
    ok &= check_law("Bin n q", "p", "Bin n (* q p)", 1);
    ok &= check_law("NegBin r q", "p", "NegBin r (/ q (+ q (* p (- 1 q))))", 1);
    ok &= check_law("NegBin r p", "p", "NegBin r (/ 1 (- 2 p))", 1);
    ok &= check_law("NegBin 4 (/ 1 4)", "(/ 2 3)", "NegBin 4 (/ 1 3)", 1);
    ok &= check_law("NegBin r q", "0", "NegBin r 1", 1);
    ok &= check_law("Poisson t", "p", "Poisson (+ t p)", 0);
    ok &= check_law("Bin n q", "p", "Bin n (/ (* (* q p) p) p)", 0);
    ok &= check_law("NegBin r q", "p", "NegBin r (/ q (+ p q))", 0);
    ok &= check_law("NegBin r q", "p", "NegBin r (/ (* q (- p 1)) (* (+ q (* p (- 1 q))) (- p 1)))", 0);
    ok &= check_law("NegBin r q", "p", "NegBin n (/ q (+ q (* p (- 1 q))))", 0);
    ok &= check_law("NegBin r q", "p", "Bin r (* q p)", 0);
    ok &= check_law("NegBin r 0", "1", "NegBin r 0", 0);
    ok &= check_law("Poisson 1", "2", "Poisson 2", 0);
    ok &= check_law("Bin (/ 3 2) q", "p", "Bin (/ 3 2) (* q p)", 0);
    /* Ciascun certificato ha una sola lettera; insieme superano il budget
     * delle indeterminate di un singolo certificato. L'ordine non conta. */
    for (char name = 'a'; name <= 'z'; name++) {
        if (name == 'e') continue;
        char law[32];
        snprintf(law, sizeof law, "Poisson %c", name);
        ok &= check_law(law, "1", law, 1);
    }
    return !ok;
}
