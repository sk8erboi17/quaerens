/* Ricontrollo della legge di perdita per gli ordinamenti del rischio e le
 * azioni di Bayes. Le alterazioni cambiano livello, scala, nodi, dominio e
 * pesi. Una perturbazione locale è invisibile nei tre punti -1, 0 e 1.
 * Dalla radice:
 * cc -std=c11 -O2 -Wall -Wextra -Werror tests/checker/test_quantile_risk.c -o /tmp/test_quantile_risk && /tmp/test_quantile_risk
 */
#define main standalone_checker_main
#include "../../checker.c"
#undef main

/* Le coppie di interi nel certificato sono frazioni razionali esatte. */
static int check_loss(const char *loss, const char *level, const char *scale,
                      const char *offset, const char *atoms, int accepted) {
    char text[1024];
    snprintf(text, sizeof text, "certificate quantile-risk\nbayes\nloss %s\nlevel %s\nscale %s\noffset %s\nmixture %s\nend\n",
             loss, level, scale, offset, atoms);
    const char *cursor = text, *why = NULL;
    CkAnswer result = ck_check(&cursor, &why, 100000);
    if ((result == CK_ACCEPTED) == accepted) return 1;
    fprintf(stderr, "Unexpected risk certificate verdict for %s at level %s: %s\n", loss, level, why ? why : "accepted");
    return 0;
}

/* L'oracolo sui due esempi positivi viene dalle pendenze laterali; per
 * quello asimmetrico sono -1 e 3, quindi la soglia è 1/4. */
int main(void) {
    const char *one = "1\natom 0 1 1 1";
    const char *bump = "(+ (abs u) (+ (- (abs (- u 2)) (* 2 (abs (- u 3)))) (abs (- u 4))))";
    return !(check_loss("(abs u)", "1 2", "1 1", "0 1", one, 1) &&
             check_loss("(+ (* 2 (abs u)) u)", "1 4", "2 1", "0 1", one, 1) &&
             check_loss("(abs u)", "1 3", "1 1", "0 1", one, 0) &&
             check_loss("(abs u)", "1 2", "2 1", "0 1", one, 0) &&
             check_loss("(abs u)", "1 2", "1 1", "1 1", one, 0) &&
             check_loss("(abs u)", "1 2", "1 1", "0 1", "1\natom 1 1 1 1", 0) &&
             check_loss("(abs u)", "1 2", "1 1", "0 1", "1\natom 0 1 1 2", 0) &&
             check_loss("(abs u)", "1 2", "1 1", "0 1", "2\natom 0 1 2 1\natom 0 1 -1 1", 0) &&
             check_loss(bump, "1 2", "1 1", "0 1", one, 0) &&
             check_loss("(/ (abs u) 0)", "1 2", "1 1", "0 1", one, 0) &&
             check_loss("(+ (abs u) (* 0 (/ u u)))", "1 2", "1 1", "0 1", one, 0) &&
             check_loss("(* u u)", "1 2", "1 1", "0 1", one, 0) &&
             check_loss("(abs v)", "1 2", "1 1", "0 1", one, 0) &&
             check_loss("(abs u)", "1 0", "1 1", "0 1", one, 0));
}
