/* Limiti di prodotti oscillanti, segno uniforme e due successioni.
 * Dalla radice: cc -std=c11 -O2 -Wall -Wextra -o /tmp/test_osc_prod tests/limits/test_oscillating_products.c && /tmp/test_osc_prod
 */
#include "../statement_checks.h"

/* Verifica che il programma risolva la domanda senza il risultato, rilegga
 * la risposta e produca i passaggi del metodo usato. */
static int solves_as(const char *request, LimitClaim expected, const char *step) {
    Verdict v = prove(request, 'n', 0, 0);
    LimitStatement read;
    return v.outcome == SOLVED && v.proof && strstr(v.proof, step) && !v.certificate && v.detail &&
           parse_limit_statement(v.detail, &read) && read.claim == expected;
}

/* Esercizi e controesempi indipendenti dalle espressioni del libro. */
int main(void) {
    engine_init();
    int ok = 1;
    ok &= check_result(solves_as("\\lim_{t \\to -\\infty} t(3+\\cos(2t))", LIMIT_MINUS, "P(t)"),
                       "a positive periodic factor preserves divergence at negative infinity");
    ok &= check_result(solves_as("\\lim_{x \\to +\\infty} (1-3^{\\cos x})\\sqrt{x}", LIMIT_NONE, "b_n"),
                       "reversing the product finds distinct subsequential limits");
    ok &= check_result(solves_as("\\lim_{t \\to +\\infty} (2+\\sin(t^2))t", LIMIT_PLUS, "P(t)"),
                       "uniform comparison does not require the phase to be periodic");
    ok &= check_result(prove("\\lim_{x \\to +\\infty} x(1+\\cos^2 x)=+\\infty", 'n', 0, 0).outcome == PROVED,
                       "a square is nonnegative even when the interval contains both signs");
    ok &= check_result(prove("\\lim_{x \\to +\\infty} x(1-\\sin x)=+\\infty", 'n', 0, 0).outcome == REFUTED,
                       "a zero attained once per period rules out positive infinity");
    ok &= check_result(prove("\\lim_{x \\to -\\infty} x\\cos(2x)=\\infty", 'n', 0, 0).outcome == REFUTED,
                       "periodic zeros also rule out unsigned infinity");
    ok &= check_result(prove("\\lim_{x \\to +\\infty} x(3+\\sin x)=\\infty", 'n', 0, 0).outcome == PROVED,
                       "an actual signed divergence implies unsigned infinity");
    ok &= check_result(prove("\\nexists \\lim_{x \\to +\\infty} x(1+\\frac{999}{1000}\\sin x)", 'n', 0, 0).outcome == REFUTED,
                       "a small positive gap must not be rounded to an attained zero");
    ok &= check_result(prove("\\lim_{x \\to +\\infty} \\frac{3^{\\sin x}}{x}=0", 'n', 0, 0).outcome == PROVED,
                       "a bounded factor times a decaying amplitude converges to zero");
    ok &= check_result(prove("\\nexists \\lim_{n \\to +\\infty} n\\sin(2\\pi n)", 'n', 0, 0).outcome != PROVED,
                       "real phase witnesses cannot disprove a limit on the integers");
    ok &= check_result(prove("\\lim_{x \\to -\\infty} \\sqrt{x}(2+\\cos x)=-\\infty", 'n', 0, 0).outcome != PROVED,
                       "a missing half-line in the original domain cannot support divergence");
    ok &= check_result(prove("\\lim_{x \\to +\\infty} x\\frac{1}{1+2\\sin x}=+\\infty", 'n', 0, 0).outcome != PROVED,
                       "a denominator crossing zero cannot supply a uniform positive bound");
    return !ok;
}
