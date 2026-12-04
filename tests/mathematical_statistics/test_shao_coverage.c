/* Registro degli esercizi di Mathematical Statistics: Exercises and Solutions
 * di Jun Shao con tutti i sottopunti formalizzati. Una riga conta una volta
 * sola. I teoremi di probabilità usati e le riduzioni fornite sono descritti
 * nei file LaTeX; si certificano gli item, non la trascrizione dal libro.
 * I sottopunti e i lemmi formano un intervallo consecutivo di item;
 * le varianti di controllo delle altre suite restano fuori dal conteggio.
 * Dalla radice:
 * cc -std=c11 -O2 -Wall -Wextra -Werror tests/mathematical_statistics/test_shao_coverage.c -o /tmp/test_shao_coverage && /tmp/test_shao_coverage
 */
#include "../statement_checks.h"

/* Identifica un esercizio del libro e le richieste che insieme lo risolvono.
 * first è il primo item (numerazione da 1); ogni lettera di checks richiede
 * una soluzione S, una dimostrazione P o una confutazione F con
 * controesempio esplicito. Le stringhe sono statiche. */
typedef struct {
    const char *number, *file;
    int first;
    const char *checks;
} BookExercise;

/* Le soluzioni attese e le varianti false si verificano nei test del dominio.
 * Qui si controlla l'intera catena per ogni esercizio: ogni item deve dare il
 * verdetto richiesto e il suo certificato va riletto prima dell'item seguente. */
static int check_exercise(const BookExercise *exercise) {
    char path[256];
    snprintf(path, sizeof path, "tests/mathematical_statistics/%s.tex", exercise->file);
    char *text = read_file(path);
    if (!text) return 0;
    const char *position = text, *item, *end;
    int seen = 0, accepted = 0;
    while (next_item(&position, &item, &end)) {
        if (++seen < exercise->first) continue;
        Verdict result = prove_item(item, end);
        const char *cert = result.certificate, *why = NULL;
        char expected = exercise->checks[accepted];
        int matches = (expected == 'S' && result.outcome == SOLVED) ||
                      (expected == 'P' && result.outcome == PROVED) ||
                      (expected == 'F' && result.outcome == REFUTED);
        const char *explanation = expected == 'F' ? result.detail : result.proof;
        if (!matches || !explanation || !*explanation ||
            !cert || ck_check(&cert, &why, checker_steps()) != CK_ACCEPTED) {
            fprintf(stderr, "Exercise %s, item %d failed (%s)\n", exercise->number, seen, why ? why : path);
            break;
        }
        if (!exercise->checks[++accepted]) break;
    }
    free(text);
    return accepted > 0 && !exercise->checks[accepted];
}

/* Conta gli esercizi completi del registro, senza stimare quelli che non
 * vi sono ancora. Nei sette capitoli del libro gli esercizi numerati sono 400. */
int main(void) {
    static const BookExercise exercises[] = {
        {"1.1", "trace_sigma_field", 1, "PP"},
        {"1.9", "cdf_integrals", 1, "S"},
        {"1.11", "quantile_risk", 1, "S"},
        {"1.12", "independent_moments", 1, "PPPPP"},
        {"1.17", "normal_radius_ratio", 1, "PPPPPSSSS"},
        {"1.18", "exponential_shares", 1, "PPPPPPPPSSS"},
        {"1.20", "self_independence", 1, "SPPPPP"},
        {"1.21", "sine_dependence", 1, "SSPSP"},
        {"1.23", "tail_expectations", 1, "S"},
        {"1.24", "gaussian_maximum", 1, "PPSSPP"},
        {"1.25", "absolute_dependence", 1, "PPPP"},
        {"1.26", "disk_dependence", 1, "SSPSPP"},
        {"1.30", "characteristic_coupling", 1, "S"},
        {"1.34", "thinned_counts", 1, "SS"},
        {"1.35", "conditional_linearity", 1, "PFP"},
        {"1.36", "conditional_expectation", 1, "PP"},
        {"1.37", "conditional_product", 1, "PP"},
        {"1.38", "conditional_monotone_convergence", 1, "PP"},
        {"1.39", "conditional_fatou", 1, "PP"},
        {"1.40", "conditional_symmetry", 1, "PP"},
        {"1.42", "tail_expectations", 2, "S"},
        {"1.49", "weak_constant", 1, "PPP"},
        {"1.51", "divergent_tight_sum", 1, "PPPP"},
        {"1.60", "uniform_geometric_mean", 1, "SSSSS"},
        {"1.61", "binomial_log_limit", 1, "SPPPSSP"},
        {"1.67", "lindeberg_uniform", 1, "SSPSP"},
        {"1.68", "lindeberg_rare_jumps", 1, "PPPPPPSS"},
        {"2.3", "gamma_log_family", 1, "PSPSP"},
        {"2.4", "gaussian_square_shares", 1, "PPPPPPPP"},
        {"2.6", "uniform_sample_range", 1, "SSSSPPSSSS"},
        {"2.20", "complete_sufficiency", 1, "P"},
        {"2.23", "uniform_completeness", 1, "SS"},
        {"2.30", "bernoulli_decisions", 1, "SSSS"},
        {"2.34", "admissibility", 1, "P"},
        {"2.35", "affine_risk", 1, "SS"},
        {"2.42", "binomial_estimability", 1, "S"},
        {"2.44", "quantile_risk", 2, "S"},
        {"3.1", "umvue_uniqueness", 1, "PP"},
        {"3.2", "bernoulli_blocks", 1, "SSS"},
        {"3.15", "finite_unbiased_estimation", 1, "SS"},
        {"3.19", "information_coordinates", 1, "SSSPSPSSPS"},
        {"4.27", "randomized_binomial_risk", 1, "SSPPP"},
        {"5.2", "transport_cost", 1, "S"},
        {"6.1", "power_separation", 1, "PPPPP"},
        {"6.2", "likelihood_thresholds", 1, "PF"},
        {"6.3", "reverse_power", 1, "PPPP"},
        {"7.1", "normal_pivot_sets", 1, "S"},
        {"7.2", "normal_pivot_sets", 2, "S"},
        {"7.3", "cdf_tail_bounds", 1, "P"},
        {"7.4", "order_confidence", 1, "S"},
        {"7.5", "order_confidence", 2, "S"},
        {"7.6", "location_coverage", 1, "SS"},
        {"7.7", "pareto_pivots", 1, "SSSPSPPP"},
        {"7.8", "weibull_pivot", 1, "SSSPSPPP"},
        {"7.9", "mixture_confidence", 1, "SPPS"},
        {"7.18", "order_confidence", 13, "S"},
        {"7.27", "shortest_location", 1, "S"},
        {"7.37", "binomial_score_interval", 1, "SPPPSP"},
        {"7.45", "independent_intervals", 1, "SP"},
        {"7.50", "uniform_simultaneous_band", 1, "SP"}
    };
    engine_init();
    int verified = 0, count = (int)(sizeof exercises / sizeof *exercises);
    for (int i = 0; i < count; i++) verified += check_exercise(&exercises[i]);
    printf("%d of 400 original exercises passed on all formalized items (%d listed).\n", verified, count);
    return verified != count;
}
