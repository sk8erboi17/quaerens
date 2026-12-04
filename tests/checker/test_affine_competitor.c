/* Certificati dei confronti di rischio. Si alterano il coefficiente,
 * l'intercetta, il ramo con miglioramento e il punto fisso. Un polinomio
 * quadratico coincide con una retta nei due punti dell'interpolazione.
 * Dalla radice:
 * cc -std=c11 -O2 -Wall -Wextra -Werror tests/checker/test_affine_competitor.c -o /tmp/test_affine_competitor && /tmp/test_affine_competitor
 */
#define main standalone_checker_main
#include "../../checker.c"
#undef main

/* Ogni prova ricontrolla sia la regola iniziale sia il concorrente da
 * consegnare; un dominio perso per cancellazione invalida il verdetto. */
static int check_affine(const char *rule, const char *slope, const char *offset, const char *choice, int accepted) {
    char text[1024];
    snprintf(text, sizeof text, "certificate affine-competitor\nobservation x\nrule %s\nslope %s\noffset %s\nchoice %s\nend\n",
             rule, slope, offset, choice);
    const char *cursor = text, *why = NULL;
    CkAnswer result = ck_check(&cursor, &why, 100000);
    if ((result == CK_ACCEPTED) == accepted) return 1;
    fprintf(stderr, "Unexpected affine certificate verdict for %s and %s: %s\n", rule, choice, why ? why : "accepted");
    return 0;
}

/* Nel test con coefficiente -2 il punto fisso è 2; cambiarlo peggiora
 * il rischio per la popolazione degenere di media 2. */
int main(void) {
    const char *general = "(+ (* a x) b)";
    const char *negative = "(+ (* -2 x) 6)";
    return !(check_affine(general, "a", "b", "cases\nfixed (/ b (- 1 a))", 1) &&
             check_affine(general, "a", "b", "cases\nfixed (/ b (+ 1 a))", 0) &&
             check_affine(general, "a", "b", "mean", 0) &&
             check_affine(negative, "-2", "6", "anchor\nfixed 2", 1) &&
             check_affine(negative, "-2", "6", "anchor\nfixed 3", 0) &&
             check_affine(negative, "-2", "6", "anchor\nfixed (/ (* 2 q) q)", 0) &&
             check_affine(negative, "-2", "7", "anchor\nfixed 2", 0) &&
             check_affine("(+ x b)", "1", "b", "shift", 1) &&
             check_affine("(+ x b)", "1", "b", "mean", 0) &&
             check_affine("x", "1", "0", "mean", 0) &&
             check_affine("(+ (* x x) (- 1 (* 2 x)))", "-1", "1", "anchor\nfixed (/ 1 2)", 0) &&
             check_affine("(/ x x)", "0", "1", "none", 0) &&
             check_affine("(* x x)", "x", "0", "cases\nfixed 0", 0) &&
             check_affine("(+ (/ x 2) 1)", "(/ 1 2)", "1", "none", 1) &&
             check_affine("(+ (/ x 2) 1)", "(/ 1 2)", "1", "mean", 0));
}
