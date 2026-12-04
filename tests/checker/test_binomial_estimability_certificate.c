/* Certificati sul modello binomiale: soglie giuste, errori di un grado,
 * poli esterni e singolarità interne che una cancellazione nasconderebbe.
 * Dalla radice:
 * cc -std=c11 -O2 -Wall -Wextra -Werror tests/checker/test_binomial_estimability_certificate.c -o /tmp/test_binomial_certificate && /tmp/test_binomial_certificate
 */
#define main standalone_checker_main
#include "../../checker.c"
#undef main

/* Controlla il verdetto sul certificato completo, ricostruito dal bersaglio
 * e dalla soglia dichiarata. Stampa il caso che non ha l'esito atteso. */
static int check_threshold(const char *target, int minimum, int accepted) {
    char text[512];
    snprintf(text, sizeof text, "certificate binomial\nparameter p\ntarget %s\nminimum %d\nend\n", target, minimum);
    const char *input = text, *why = NULL;
    CkAnswer result = ck_check(&input, &why, 100000);
    if ((result == CK_ACCEPTED) == accepted) return 1;
    fprintf(stderr, "Unexpected threshold verdict for %s at %d: %s\n", target, minimum, why ? why : "accepted");
    return 0;
}

/* Esegue i casi nello stesso processo, come il verificatore sulla CLI. */
int main(void) {
    return !(check_threshold("(/ 1 p)", -1, 1) &&
             check_threshold("(/ 1 p)", 1, 0) &&
             check_threshold("(^ p 4)", 4, 1) &&
             check_threshold("(^ p 4)", 3, 0) &&
             check_threshold("(^ p 4)", -1, 0) &&
             check_threshold("(/ (- 1 (^ p 3)) (- 1 p))", 2, 1) &&
             check_threshold("(/ (- 1 (^ p 3)) (- 1 p))", 3, 0) &&
             check_threshold("(/ (^ p 4) (^ p 4))", 1, 1) &&
             check_threshold("(/ 1 (+ 1 (^ p 2)))", -1, 1) &&
             check_threshold("(/ 1 (- (* 2 p) 1))", -1, 0) &&
             check_threshold("(* 0 (/ 1 (^ (- (* 2 p) 1) 2)))", 1, 0) &&
             check_threshold("(/ 0 0)", 1, 0) &&
             check_threshold("(- q q)", 1, 0) &&
             check_threshold("(abs p)", 1, 0));
}
