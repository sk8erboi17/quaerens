/* Confronta le due branche con famiglie proposte, corrette e alterate.
 * Dalla radice: cc -std=c11 -O2 -Wall -Wextra -o /tmp/test_preimage tests/trigonometry/test_power_preimages.c && /tmp/test_preimage
 */
#include "../statement_checks.h"

/* Verifica con l'ingresso ordinario una famiglia nella potenza quadratica. */
static Outcome check_family(const char *relation, const char *answer) {
    char text[1024];
    snprintf(text, sizeof text, "\\forall x \\in \\mathbb{R}\\ (\\sin(x^2)%s0 \\iff \\exists k \\in \\mathbb{N}_{0}\\ (%s))", relation,
             answer);
    return prove(text, 'n', 0, 0).outcome;
}

int main(void) {
    engine_init();
    figures_wanted = explanations_wanted = 1;
    int ok = 1;
    Verdict v = prove("\\{x \\in \\mathbb{R} \\mid \\sin(x^2)>0\\}", 'n', 0, 0);
    ok &= check_result(v.outcome == SOLVED && strstr(v.detail, "-\\sqrt{") && strstr(v.note, "non negativo") && circles.count == 1 &&
                           circles.preimage_variable == 'x' && solution_pages,
                       "the unit circle and solution line accompany both square-root branches");
    const char *both = "\\sqrt{2k\\pi}<x<\\sqrt{(2k+1)\\pi}\\lor -\\sqrt{(2k+1)\\pi}<x<-\\sqrt{2k\\pi}";
    ok &= check_result(check_family(">", both) == PROVED, "both open branches are proved with equivalent endpoint notation");
    ok &= check_result(check_family(">", "\\sqrt{2k\\pi}<x<\\sqrt{(2k+1)\\pi}") == REFUTED, "a missing negative branch is refuted");
    ok &= check_result(check_family("\\ge", both) == REFUTED, "omitted zeros are refuted");
    ok &= check_result(check_family(">", "\\sqrt{2k\\pi}\\le x<\\sqrt{(2k+1)\\pi}\\lor -\\sqrt{(2k+1)\\pi}<x<-\\sqrt{2k\\pi}") ==
                           REFUTED,
                       "including the origin in one branch changes the set");
    ok &= check_result(check_family(">", "\\sqrt{2k\\pi}<x<\\sqrt{(2k+1)\\pi/2}\\lor -\\sqrt{(2k+1)\\pi}<x<-\\sqrt{2k\\pi}") != PROVED,
                       "changing the period of one endpoint is not accepted");
    ok &= check_result(check_family(">", "\\sqrt{2k\\pi k/k}<x<\\sqrt{(2k+1)\\pi}\\lor "
                                        "-\\sqrt{(2k+1)\\pi}<x<-\\sqrt{2k\\pi}") != PROVED,
                       "a cancelled denominator cannot erase the missing first positive branch");
    v = prove("\\{t \\in \\mathbb{R} \\mid \\cos(2t^4)<0\\}", 'n', 0, 0);
    ok &= check_result(v.outcome == SOLVED && strstr(v.detail, "\\sqrt[4]") && strstr(v.detail, "\\frac{\\pi}{4}"),
                       "a scaled fourth power uses the fourth root and the angular frequency");
    v = prove("\\{x \\in \\mathbb{R} \\mid \\sin(x^2)+x>0\\}", 'n', 0, 0);
    ok &= check_result(v.outcome != SOLVED, "a free occurrence of the old variable blocks the substitution");
    return !ok;
}
