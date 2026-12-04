/* Certificati per l'esistenza e la non esistenza di uno stimatore ottimo.
 * Per la legge con masse p/2,p/2,1-p anche (0,2,0) ha media p, ma non è
 * ottimo: le prime due uscite devono avere lo stesso valore.
 * Dalla radice:
 * cc -std=c11 -O2 -Wall -Wextra -Werror tests/checker/test_finite_estimation_certificate.c -o /tmp/test_finite_certificate && /tmp/test_finite_certificate
 */
#define main standalone_checker_main
#include "../../checker.c"
#undef main

/* Mette insieme il certificato e pretende l'esito dichiarato dal test. */
static int check_witness(const char *law, const char *target, const char *proof, int accepted) {
    char text[1024];
    snprintf(text, sizeof text, "certificate finite-estimation\nparameter p\nmasses %s\ntarget %s\n%s\nend\n", law, target, proof);
    const char *cursor = text, *why = NULL;
    CkAnswer result = ck_check(&cursor, &why, 100000);
    if ((result == CK_ACCEPTED) == accepted) return 1;
    fprintf(stderr, "Unexpected finite estimation verdict for %s: %s\n", target, why ? why : "accepted");
    return 0;
}

/* I testimoni sono scritti a mano; i moltiplicatori esprimono le righe
 * ponderate rispetto alle due righe dei coefficienti, costante e lineare. */
int main(void) {
    const char *bernoulli = "2\nmass (- 1 p)\nmass p";
    const char *split = "3\nmass (/ p 2)\nmass (/ p 2)\nmass (- 1 p)";
    const char *good = "optimal\nvalues 1 1 1 1 0 1\nmultipliers 0 1 0 1 1 1 1 1";
    const char *biased = "optimal\nvalues 1 1 1 1 1 1\nmultipliers 0 1 0 1 1 1 1 1";
    const char *suboptimal = "optimal\nvalues 0 1 2 1 0 1\nmultipliers 0 1 0 1 1 1 1 1";
    const char *wrong_rows = "optimal\nvalues 1 1 1 1 0 1\nmultipliers 0 1 0 1 0 1 1 1";
    return !(check_witness(split, "p", good, 1) &&
             check_witness(split, "p", biased, 0) &&
             check_witness(split, "p", suboptimal, 0) &&
             check_witness(split, "p", wrong_rows, 0) &&
             check_witness(bernoulli, "(^ p 2)", "impossible 0\ncombination 0 1 0 1 1 1", 1) &&
             check_witness(bernoulli, "(^ p 2)", "impossible 0\ncombination 0 1 1 1 1 1", 0) &&
             check_witness(bernoulli, "p", "impossible 1\ndirections 1 1 0 1\ncombination 0 1 1 1 0 1 0 1", 0) &&
             check_witness(bernoulli, "p", "impossible 1\ndirections 0 1 0 1\ncombination 0 1 0 1 0 1 0 1", 0) &&
             check_witness(bernoulli, "(/ 1 p)", "nonpolynomial", 1) &&
             check_witness(bernoulli, "p", "nonpolynomial", 0) &&
             check_witness("2\nmass p\nmass p", "(/ 1 p)", "nonpolynomial", 0) &&
             check_witness("2\nmass (- 0 p)\nmass (+ 1 p)", "(/ 1 p)", "nonpolynomial", 0) &&
             check_witness(bernoulli, "(/ 1 (- (* 2 p) 1))", "nonpolynomial", 0) &&
             check_witness(split, "p", "optimal\nvalues 1 0 1 1 0 1", 0));
}
