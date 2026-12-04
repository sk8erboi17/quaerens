/* Controlli delle soluzioni statistiche: leggi congiunte, numerosità,
 * stimatori ottimi, ordinamento dei rischi e azioni di Bayes. Un dato senza le ipotesi
 * necessarie deve restare senza soluzione certificata.
 * Dalla radice:
 * cc -std=c11 -O2 -Wall -Wextra -Werror tests/mathematical_statistics/test_statistical_solutions.c -o /tmp/test_statistical_solutions && /tmp/test_statistical_solutions
 */
#include "../statement_checks.h"

/* Verifica le richieste come sono lette da file, compresi prova e certificato.
 * La stringa vuota chiede una soluzione con testo, controllata altrove
 * sui singoli valori; NULL chiede che l'esempio sia rifiutato. */
static int check_statistical_answers(const char *path, const char *const *expected, size_t count) {
    char *text = read_file(path);
    if (!text) return check_result(0, "could not read the estimation exercises");
    const char *position = text, *item, *end;
    size_t i = 0;
    int passed = 1;
    while (i < count && next_item(&position, &item, &end)) {
        Verdict v = prove_item(item, end);
        int right = expected[i] ? v.outcome == SOLVED && v.detail && *v.detail && (!*expected[i] || !strcmp(v.detail, expected[i])) &&
                                  v.certificate && v.proof && *v.proof
                                : (v.outcome == UNSUPPORTED || v.outcome == NOT_PROVED) && !v.certificate;
        if (!right) { fprintf(stderr, "Unexpected answer in %s, item %zu\n", path, i + 1); passed = 0; }
        i++;
    }
    passed = passed && i == count && !next_item(&position, &item, &end);
    free(text);
    return check_result(passed, path);
}

/* I risultati di riferimento derivano dalle equazioni di momento per gli
 * stimatori e dal confronto delle pendenze laterali per i quantili. */
int main(void) {
    static const char *const sizes[] = {"\\varnothing", "m \\ge 4", "m \\ge 2", "n \\ge 1", "\\varnothing", NULL};
    static const char *const affine[] = {
        "\\begin{cases}x & a>1\\ \\lor\\ (a=1\\ \\land\\ b\\ne 0),\\\\ \\frac{b}{1 - a} & a<0,\\\\ \\varnothing & \\text{otherwise}.\\end{cases}",
        "\\begin{cases}x & b\\ne 0,\\\\ \\varnothing & b=0.\\end{cases}",
        "x", "\\varnothing", "2", "\\varnothing", "x", NULL, NULL,
        "\\begin{cases}x & a>1,\\\\ 0 & a<0,\\\\ \\varnothing & \\text{otherwise}.\\end{cases}",
        "\\frac{1}{2} \\cdot b", "x"
    };
    static const char *const confidence[] = {
        "\\left[\\frac{T}{H^{\\frac{1}{a}}},\\ \\frac{T}{L^{\\frac{1}{a}}}\\right]\\quad L=\\left(\\frac{p}{2}\\right)^{\\frac{1}{n}},\\quad H=\\left(1 - \\frac{p}{2}\\right)^{\\frac{1}{n}}",
        "\\left[T + \\ln\\left(1 - H\\right),\\ T + \\ln\\left(1 - L\\right)\\right]\\quad L=1 - \\left(1 - \\frac{p}{2}\\right)^{\\frac{1}{n}},\\quad H=1 - \\left(\\frac{p}{2}\\right)^{\\frac{1}{n}}",
        "\\left[\\frac{T}{1 + H},\\ \\frac{T}{1 + L}\\right]\\quad L=1 - \\left(1 - \\frac{p}{2}\\right)^{\\frac{1}{2}},\\quad H=1 - \\left(\\frac{p}{2}\\right)^{\\frac{1}{2}}",
        "\\left[T - \\left(3H - 2\\right),\\ T - \\left(3L - 2\\right)\\right]\\quad L=\\left(\\frac{p}{2}\\right)^{\\frac{1}{k}},\\quad H=\\left(1 - \\frac{p}{2}\\right)^{\\frac{1}{k}}",
        NULL, NULL, NULL, NULL, NULL, NULL, NULL,
        "\\left[\\frac{T}{\\frac{H}{1 - H}},\\ \\frac{T}{\\frac{L}{1 - L}}\\right]\\quad L=\\left(\\frac{p}{2}\\right)^{\\frac{1}{n}},\\quad H=\\left(1 - \\frac{p}{2}\\right)^{\\frac{1}{n}}",
        "\\left[T - \\left(H - \\frac{1}{2}\\right),\\ T - \\left(L - \\frac{1}{2}\\right)\\right]\\quad L=1 - \\left(1 - \\frac{p}{2}\\right)^{\\frac{1}{n}},\\quad H=1 - \\left(\\frac{p}{2}\\right)^{\\frac{1}{n}}"
    };
    static const char *const shortest[] = {
        "\\left[T + \\ln\\left(1 - H\\right),\\ T + \\ln\\left(1 - L\\right)\\right]\\quad L=0,\\quad H=1 - p^{\\frac{1}{n}}",
        "\\left[T - \\ln\\left(H\\right),\\ T - \\ln\\left(L\\right)\\right]\\quad L=p^{\\frac{1}{n}},\\quad H=1",
        "\\left[T - H^{2},\\ T - L^{2}\\right]\\quad L=0,\\quad H=1 - p^{\\frac{1}{2}}",
        NULL, NULL, NULL
    };
    static const char *const integrals[] = {"a", "-\\frac{3}{2}", "0", NULL, NULL, NULL, NULL, NULL};
    static const char *const means[] = {"\\frac{1}{4n + 4}", "\\frac{-p^{2} + p}{n}", "mq",
                                        NULL, NULL, NULL, NULL, NULL, NULL};
    static const char *const tails[] = {
        "\\int_{0}^{\\infty}\\left(1-F_{X}(t)\\right)\\,dt - \\int_{-\\infty}^{0}F_{X}(t)\\,dt",
        "\\int_{0}^{\\infty}\\Pr(X>t\\mid\\mathcal{A})\\,dt",
        "1 + \\int_{0}^{\\infty}\\left(2t\\right)\\Pr(Y>t\\mid\\mathcal{B})\\,dt - \\int_{-\\infty}^{0}\\left(2t\\right)\\Pr(Y\\le t\\mid\\mathcal{B})\\,dt",
        "\\int_{0}^{\\infty}\\left(6t^{2}\\right)\\left(1-F_{Y}(t)\\right)\\,dt",
        "3", NULL, NULL, NULL, NULL
    };
    static const char *const transport[] = {
        "\\int_0^1 \\left|F^{-1}(v) - G^{-1}(v)\\right|\\,dv = \\int_{-\\infty}^{\\infty}\\left|F(t)-G(t)\\right|\\,dt",
        "\\int_0^1 2\\left|A^{-1}(v) - B^{-1}(v) - 3\\right|\\,dv = 2\\int_{-\\infty}^{\\infty}\\left|A(t+3)-B(t)\\right|\\,dt",
        "\\int_0^1 \\left(1 + \\left(F^{-1}(v) - G^{-1}(v)\\right)\\right)\\,dv = 1 + \\left(\\mu_{F}-\\mu_{G}\\right)",
        "\\int_0^1 0\\,dv = 0", NULL, NULL, NULL
    };
    static const char *const coverage[] = {
        "F(-C)-F(-D)\\quad F(Y)=\\min\\!\\left(1,\\max\\!\\left(0,\\frac{Y - \\left(-\\frac{1}{2}\\right)}{1}\\right)\\right),\\quad P_{\\mathrm{interior}}=D-C",
        "\\left[T - \\left(H - \\frac{1}{2}\\right),\\ T - \\left(L - \\frac{1}{2}\\right)\\right]\\quad L=\\frac{p}{2},\\quad H=1 - \\frac{p}{2}",
        "G(F(-C))-G(F(-D))\\quad F(Y)=\\min\\!\\left(1,\\max\\!\\left(0,\\frac{Y - \\left(-3\\right)}{2}\\right)\\right),\\quad G(V)=1 - \\left(1 - V\\right)^{2}",
        "G(F(-C))-G(F(-D))\\quad F(Y)=\\min\\!\\left(1,\\max\\!\\left(0,\\frac{Y - b}{a}\\right)\\right),\\quad G(V)=V^{n}",
        NULL,NULL
    };
    static const char *const blocks[] = {
        "\\begin{cases}\\frac{\\binom{t}{m}}{\\binom{n}{m}} & 0\\le m\\le n,\\\\ \\text{no unbiased estimator} & \\text{otherwise}.\\end{cases}",
        "\\frac{\\binom{m}{k} \\cdot \\binom{n - m}{t - k}}{\\binom{n}{t}}",
        "\\sum_{j=0}^{1}\\mathbf{1}_{\\{t - j>j\\}}\\frac{\\binom{1}{j} \\cdot \\binom{n - 1}{t - j}}{\\binom{n}{t}}",
        "\\sum_{j=0}^{n - 1}\\mathbf{1}_{\\{j>t - j\\}}\\frac{\\binom{n - 1}{j} \\cdot \\binom{n - \\left(n - 1\\right)}{t - j}}{\\binom{n}{t}}",
        "\\frac{\\binom{2}{1} \\cdot \\binom{6 - 2}{t - 1}}{\\binom{6}{t}}",
        "\\sum_{j=0}^{2}\\mathbf{1}_{\\{j^{2} + \\left(t - j\\right)\\ne k\\}}\\frac{\\binom{2}{j} \\cdot \\binom{6 - 2}{t - j}}{\\binom{6}{t}}",
        NULL, NULL,
        "\\begin{cases}\\frac{\\binom{t}{-2}}{\\binom{n}{-2}} & 0\\le -2\\le n,\\\\ \\text{no unbiased estimator} & \\text{otherwise}.\\end{cases}",
        NULL, NULL, NULL, NULL, NULL
    };
    static const char *const coupling[] = {
        "\\{(\\frac{1}{9}, 0, \\frac{2}{9}, \\frac{2}{9}, \\frac{1}{9}, 0, 0, \\frac{2}{9}, \\frac{1}{9})\\}",
        "\\emptyset"
    };
    static const char *const finite[] = {
        "\\varnothing", "\\left(\\frac{1}{3},0,\\frac{1}{3},\\frac{1}{3},0\\right)",
        "\\left(0,1\\right)", "\\varnothing", "\\left(1,1,0\\right)", "\\varnothing", "\\left(3,3\\right)",
        NULL, NULL, NULL, NULL
    };
    static const char *const quantile[] = {
        "F(m-)\\le \\frac{1}{2}\\le F(m)\\quad\\Longrightarrow\\quad "
        "\\mathcal{R}(b)\\le\\mathcal{R}(a)\\ (a\\le b\\le m),\\quad \\mathcal{R}(a)\\le\\mathcal{R}(b)\\ (m\\le a\\le b)",
        "F^{-1}\\!\\left(\\frac{1}{2}\\right)",
        "G^{-1}\\!\\left(\\frac{2}{3}\\right)\\quad G(a)=F(a-2)",
        "G(m-)\\le \\frac{1}{2}\\le G(m)\\quad\\Longrightarrow\\quad "
        "\\mathcal{R}(b)\\le\\mathcal{R}(a)\\ (a\\le b\\le m),\\quad \\mathcal{R}(a)\\le\\mathcal{R}(b)\\ (m\\le a\\le b)"
        "\\quad G(a)=\\frac{1}{3}P(a+1)+\\frac{2}{3}P(a-2)",
        "F^{-1}\\!\\left(\\frac{1}{4}\\right)", NULL, NULL, NULL
    };
    engine_init();
    int binomial = check_statistical_answers("tests/mathematical_statistics/binomial_estimability.tex", sizes, sizeof sizes / sizeof *sizes);
    int optimal = check_statistical_answers("tests/mathematical_statistics/finite_unbiased_estimation.tex", finite, sizeof finite / sizeof *finite);
    int bayes = check_statistical_answers("tests/mathematical_statistics/quantile_risk.tex", quantile, sizeof quantile / sizeof *quantile);
    int joint = check_statistical_answers("tests/mathematical_statistics/characteristic_coupling.tex", coupling, sizeof coupling / sizeof *coupling);
    int trials = check_statistical_answers("tests/mathematical_statistics/bernoulli_blocks.tex", blocks, sizeof blocks / sizeof *blocks);
    int dominates = check_statistical_answers("tests/mathematical_statistics/affine_risk.tex", affine, sizeof affine / sizeof *affine);
    int interval = check_statistical_answers("tests/mathematical_statistics/order_confidence.tex", confidence, sizeof confidence / sizeof *confidence);
    int offsets = check_statistical_answers("tests/mathematical_statistics/location_coverage.tex", coverage, sizeof coverage / sizeof *coverage);
    int widths = check_statistical_answers("tests/mathematical_statistics/shortest_location.tex", shortest, sizeof shortest / sizeof *shortest);
    int areas = check_statistical_answers("tests/mathematical_statistics/cdf_integrals.tex", integrals, sizeof integrals / sizeof *integrals);
    int moments = check_statistical_answers("tests/mathematical_statistics/binomial_means.tex", means, sizeof means / sizeof *means);
    int costs = check_statistical_answers("tests/mathematical_statistics/transport_cost.tex", transport, sizeof transport / sizeof *transport);
    int layers = check_statistical_answers("tests/mathematical_statistics/tail_expectations.tex", tails, sizeof tails / sizeof *tails);
    static const char *const uniform_moments[] = {"0", "\\frac{1}{2}"};
    int uniform = check_statistical_answers("tests/mathematical_statistics/uniform_completeness.tex", uniform_moments, 2);
    static const char *const retained[] = {
        "\\operatorname{Poisson}\\left(pt\\right)", "\\operatorname{NegBin}\\left(r,\\frac{-q}{pq - p - q}\\right)",
        "\\operatorname{Bin}\\left(n,pq\\right)", "\\operatorname{NegBin}\\left(3,\\frac{1}{3}\\right)",
        "\\operatorname{NegBin}\\left(3,1\\right)", "\\operatorname{NegBin}\\left(r,q\\right)",
        "\\operatorname{NegBin}\\left(r,\\frac{-1}{p - 2}\\right)", "\\operatorname{Poisson}\\left(0\\right)",
        "\\operatorname{Bin}\\left(0,0\\right)", NULL, NULL, NULL, NULL, NULL
    };
    int thinning = check_statistical_answers("tests/mathematical_statistics/thinned_counts.tex", retained, sizeof retained / sizeof *retained);
    static const char *const pivot[] = {"","","","",NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL};
    int sets = check_statistical_answers("tests/mathematical_statistics/normal_pivot_sets.tex",pivot,sizeof pivot / sizeof *pivot);
    return !(binomial && optimal && bayes && joint && trials && dominates && interval && offsets && widths && areas && moments && costs && layers && uniform && thinning && sets);
}
