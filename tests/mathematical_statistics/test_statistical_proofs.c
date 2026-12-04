/* Enunciati di probabilità, ammissibilità e distribuzione dei quantili.
 * Ogni prova e ogni controesempio portano un certificato.
 * Dalla radice:
 * cc -std=c11 -O2 -Wall -Wextra -Werror tests/mathematical_statistics/test_statistical_proofs.c -o /tmp/test_statistical_proofs && /tmp/test_statistical_proofs
 */
#include "../statement_checks.h"

/* Verifica tutti i verdetti tramite la lettura ordinaria delle richieste. */
static int check_statistical_statements(const char *path, Outcome expected, int count) {
    char *text = read_file(path);
    if (!text) return check_result(0, "could not read the statistical statements");
    const char *position = text, *item, *end;
    int seen = 0, right = 0;
    while (next_item(&position, &item, &end)) {
        Verdict v = prove_item(item, end);
        seen++;
        if (v.outcome == expected && v.certificate && (expected == REFUTED || (v.proof && *v.proof))) right++;
    }
    free(text);
    return check_result(seen == count && right == count, path);
}

/* Le ipotesi sono parte del problema: eliminarne una può dare un modello contrario. */
int main(void) {
    engine_init();
    int proved = check_statistical_statements("tests/mathematical_statistics/conditional_expectation.tex", PROVED, 4);
    int refuted = check_statistical_statements("tests/mathematical_statistics/false_conditional_expectation.tex", REFUTED, 3);
    int admissible = check_statistical_statements("tests/mathematical_statistics/admissibility.tex", PROVED, 1);
    int undominated = check_statistical_statements("tests/mathematical_statistics/false_admissibility.tex", REFUTED, 1);
    int tails = check_statistical_statements("tests/mathematical_statistics/cdf_tail_bounds.tex", PROVED, 1);
    int reversed = check_statistical_statements("tests/mathematical_statistics/false_cdf_tail_bounds.tex", REFUTED, 2);
    int trace = check_statistical_statements("tests/mathematical_statistics/trace_sigma_field.tex", PROVED, 2);
    int ambient = check_statistical_statements("tests/mathematical_statistics/false_trace_sigma_field.tex", REFUTED, 1);
    int weakened = check_statistical_statements("tests/mathematical_statistics/false_complete_sufficiency.tex", REFUTED, 2);
    return !(proved && refuted && admissible && undominated && tails && reversed && trace && ambient && weakened);
}
