/* Certificati del condizionamento sul totale. Si cambiano separatamente i
 * pesi, l'evento, gli estremi e i nomi legati della somma.
 * Dalla radice:
 * cc -std=c11 -O2 -Wall -Wextra -Werror tests/checker/test_bernoulli_blocks.c -o /tmp/test_bernoulli_blocks && /tmp/test_bernoulli_blocks
 */
#define main standalone_checker_main
#include "../../checker.c"
#undef main

/* Ogni corpo dichiara il bersaglio e la statistica. Non si può cambiare
 * il bersaglio o un vincolo e conservare il certificato precedente. */
static int check_block(const char *population, const char *body, int accepted) {
    char text[1024];
    snprintf(text, sizeof text, "certificate bernoulli-blocks\npopulation %s\n%s\nend\n", population, body);
    const char *cursor = text, *why = NULL;
    CkAnswer result = ck_check(&cursor, &why, 100000);
    if ((result == CK_ACCEPTED) == accepted) return 1;
    fprintf(stderr, "Unexpected Bernoulli certificate verdict for %s: %s\n", body, why ? why : "accepted");
    return 0;
}

/* Nel blocco con A<B la condizione sotto la somma è j<t-j. I due mezzi
 * del campione sono a priori distinti e gli estremi 0 e m sono inclusi. */
int main(void) {
    const char *event = "block m\nevent (< A B)\n";
    const char *limits = "lower 0\nupper m\nwhere (< j (- t j))\n";
    const char *weight = "weight (/ (* (binom m j) (binom (- n m) (- t j))) (binom n t))";
    static const char *const altered[] = {
        "lower 1\nupper m\nwhere (< j (- t j))\n", "lower 0\nupper n\nwhere (< j (- t j))\n",
        "lower 0\nupper m\nwhere (<= j (- t j))\n", "lower 0\nupper m\nwhere (< j t)\n",
        "lower 0\nupper m\nwhere (< (- t j) j)\n", "point k\n"
    };
    char body[512];
    snprintf(body, sizeof body, "%s%s%s", event, limits, weight);
    int ok = check_block("n", body, 1);
    for (size_t i = 0; i < sizeof altered / sizeof *altered; i++) {
        snprintf(body, sizeof body, "%s%s%s", event, altered[i], weight);
        ok &= check_block("n", body, 0);
    }
    snprintf(body, sizeof body, "%s%sweight (/ (* (binom m j) (binom n (- t j))) (binom n t))", event, limits);
    ok &= check_block("n", body, 0);
    snprintf(body, sizeof body, "%s%sweight (/ (* (binom m j) (binom (- n m) (- t j))) (binom n j))", event, limits);
    ok &= check_block("n", body, 0);
    ok &= check_block("n", "block m\nevent (= A k)\npoint k\nweight (/ (* (binom m k) (binom (- n m) (- t k))) (binom n t))", 1);
    ok &= check_block("n", "block m\nevent (= A k)\npoint j\nweight (/ (* (binom m j) (binom (- n m) (- t j))) (binom n t))", 0);
    ok &= check_block("n", "block m\nevent (= B k)\npoint k\nweight (/ (* (binom m k) (binom (- n m) (- t k))) (binom n t))", 0);
    ok &= check_block("n", "power r\nweight (/ (binom t r) (binom n r))", 1);
    ok &= check_block("n", "power r\nweight (/ (binom t r) (binom t r))", 0);
    ok &= check_block("n", "power (/ r r)\nweight (/ (binom t (/ r r)) (binom n (/ r r)))", 0);
    ok &= check_block("n", "power p\nweight (/ (binom t p) (binom n p))", 0);
    ok &= check_block("j", "power r\nweight (/ (binom t r) (binom j r))", 0);
    return !ok;
}
