/* Una radice unica, un estremo aperto o chiuso e un caso che cambia verso.
 * Dalla radice: cc -std=c11 -O2 -Wall -Wextra -o /tmp/test_monotone tests/equations_inequalities/test_monotone_comparisons.c && /tmp/test_monotone
 */
#include "../statement_checks.h"

int main(void) {
    engine_init();
    figures_wanted = 1;
    int ok = 1;
    Verdict v = prove("\\{x \\in \\mathbb{R} \\mid x+\\sin x>0\\}", 'n', 0, 0);
    ok &= check_result(v.outcome == SOLVED && !strcmp(v.detail, "x > 0") && solution_pages && !v.certificate,
                       "a nonnegative derivative and a unique crossing give an open half-line");
    v = prove("\\forall t \\in \\mathbb{R}\\ (3t-\\sin(3t)\\le0 \\iff t\\le0)", 'n', 0, 0);
    ok &= check_result(v.outcome == PROVED, "isolated zeros of the derivative preserve strict monotonicity");
    v = prove("\\forall x \\in \\mathbb{R}\\ (x+\\sin x>0 \\iff x\\ge0)", 'n', 0, 0);
    ok &= check_result(v.outcome == REFUTED && strstr(v.detail, "0"), "the endpoint rejects a closed version of an open answer");
    v = prove("\\forall x \\in \\mathbb{R}\\ (x+2^x=0 \\iff x=-1)", 'n', 0, 0);
    ok &= check_result(v.outcome == REFUTED, "a rational approximation is not an exact root");
    v = prove("\\{x \\in \\mathbb{R} \\mid x+2^x=0\\}", 'n', 0, 0);
    ok &= check_result(v.outcome == SOLVED && !strcmp(v.detail, "x = r") && strstr(v.note, "-0.641185745 < r < -0.641185744") &&
                           solution_pages && !v.certificate,
                       "the exponential equation has a verified decimal enclosure");
    v = prove("\\{x \\in \\mathbb{R} \\mid x+2^x>0\\}", 'n', 0, 0);
    ok &= check_result(v.outcome == SOLVED && !strcmp(v.detail, "x > r") && strstr(v.note, "-0.641185745 < r < -0.641185744"),
                       "strict positivity of the mixed exponential starts above the isolated root");
    v = prove("\\{r \\in \\mathbb{R} \\mid 1-r-3^r\\ge0\\}", 'n', 0, 0);
    ok &= check_result(v.outcome == SOLVED && !strcmp(v.detail, "r \\le 0"), "a decreasing exponential sum reverses the half-line");
    v = prove("\\{x \\in \\mathbb{R} \\mid x+5\\sin x=0\\}", 'n', 0, 0);
    ok &= check_result(v.outcome != SOLVED, "a nonmonotone function with several roots is not declared uniquely solvable");
    v = prove("\\{x \\in \\mathbb{R} \\mid x+\\sin(x)+0\\frac{1}{x}=0\\}", 'n', 0, 0);
    ok &= check_result(v.outcome != SOLVED || strcmp(v.detail, "x = 0"),
                       "a removable algebraic cancellation cannot introduce an undefined root");
    return !ok;
}
