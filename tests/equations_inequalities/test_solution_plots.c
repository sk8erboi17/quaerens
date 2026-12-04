/* Regressioni per i grafici degli insiemi di soluzioni. Dalla radice:
 * cc -std=c11 -O2 -Wall -Wextra -o /tmp/test_solution_plots tests/equations_inequalities/test_solution_plots.c && /tmp/test_solution_plots
 */
#include "../statement_checks.h"

/* Verifica insieme il verdetto, i valori esclusi e il numero di pagine
 * necessarie per mostrare sistemi lunghi e sezioni con parametro. */
int main(void) {
    engine_init();
    figures_wanted = explanations_wanted = 1;
    Verdict v = prove("\\{x \\in \\mathbb{R} \\mid x^{2} < 4\\}", 'n', 0, 0);
    int ok = check_result(v.outcome == SOLVED && !strcmp(v.detail, "-2 < x < 2")
                          && !strcmp(excluded_text, "x \\le -2 \\lor x \\ge 2") && figure,
                          "the open interval and both closed excluded rays are reported");
    v = prove("\\{x \\in \\mathbb{R} \\mid \\frac{1}{x} > 0\\}", 'n', 0, 0);
    ok &= check_result(v.outcome == SOLVED && !strcmp(excluded_text, "x \\le 0") && v.proof && strstr(v.proof, "non definita"),
                       "zero is excluded and the undefined difference is reported");
    v = prove("\\{x \\in \\mathbb{R} \\mid x > -3 \\land x < 3 \\land x < 4 \\land x > -5 \\land x < 6\\}", 'n', 0, 0);
    ok &= check_result(v.outcome == SOLVED && figure && solution_pages && !solution_pages->next,
                       "five comparisons span two pages with a common solution line");
    v = prove("\\forall a \\in \\mathbb{R}\\ \\{x \\in \\mathbb{R} \\mid ax > 0\\}", 'n', 0, 0);
    int pages = 0;
    for (SolutionPage *page = solution_pages; page; page = page->next) pages += strstr(page->caption, "$a=") != NULL;
    ok &= check_result(v.outcome == SOLVED && pages == 3 && !figure, "each sign of the parameter has a labeled slice");
    v = prove("\\{k \\in \\mathbb{R} \\mid \\forall x \\in \\mathbb{R}\\ (x^{2} - 2kx + 7 > 0)\\}", 'n', 0, 0);
    ok &= check_result(v.outcome == SOLVED && solution_pages && !solution_pages->next && strstr(solution_pages->caption, "$k$"),
                       "a request for parameter values yields a single parameter axis");
    const char *empty = "no formula";
    v = prove_item(empty, empty + strlen(empty));
    ok &= check_result(v.outcome != SOLVED && !figure && !solution_pages && !circles.count && !*excluded_text,
                       "an unreadable item cannot inherit plots or excluded values");
    return !ok;
}
