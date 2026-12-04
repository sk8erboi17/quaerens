/* Due successioni reali verso lo stesso infinito. Dalla radice:
 * cc -std=c11 -O2 -Wall -Wextra -o /tmp/test_witness_limits tests/limits/test_periodic_witnesses.c && /tmp/test_witness_limits
 */
#include "../statement_checks.h"

int main(void) {
    engine_init();
    int ok = 1;
    Verdict v = prove("\\lim_{x \\to +\\infty} \\sin(3x)", 'n', 0, 0);
    ok &= check_result(v.outcome == SOLVED && v.detail && strstr(v.detail, "\\nexists") && v.proof && strstr(v.proof, "f(a_0)=1") &&
                           strstr(v.proof, "f(b_0)=-1") && !v.certificate,
                       "two distinct exact values disprove a common limit");
    v = prove("\\nexists \\lim_{x \\to -\\infty} (2+\\cos(2x)+\\sin(4x))", 'n', 0, 0);
    ok &= check_result(v.outcome == PROVED && v.proof && strstr(v.proof, "-\\infty"),
                       "commensurate frequencies have witnesses at negative infinity");
    v = prove("\\lim_{x \\to +\\infty} \\sin(3x)=0", 'n', 0, 0);
    ok &= check_result(v.outcome == REFUTED, "a false finite limit is refuted");
    v = prove("\\lim_{x \\to +\\infty} \\cos(2x)=+\\infty", 'n', 0, 0);
    ok &= check_result(v.outcome == REFUTED, "a false infinite limit is refuted");
    v = prove("\\nexists \\lim_{n \\to +\\infty} \\sin(2\\pi n)", 'n', 0, 0);
    ok &= check_result(v.outcome != PROVED, "real phase witnesses cannot disprove convergence on integer indices");
    v = prove("\\nexists \\lim_{x \\to +\\infty} \\frac{\\sin x}{x}", 'n', 0, 0);
    ok &= check_result(v.outcome != PROVED, "damped oscillations do not give distinct subsequential limits");
    v = prove("\\nexists \\lim_{x \\to +\\infty} (\\sin^2 x+\\cos^2 x)", 'n', 0, 0);
    ok &= check_result(v.outcome != PROVED, "a periodic constant has no pair of distinct witnesses");
    return !ok;
}
