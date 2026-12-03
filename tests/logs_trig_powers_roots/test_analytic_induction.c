/* Controlli delle stime analitiche e degli integrali con indice intero.
 * Le varianti false cambiano il dominio, il ramo o un coefficiente. Alcuni
 * errori sono invisibili ai primi indici verificati numericamente.
 *
 * Dalla radice del progetto:
 * cc -std=c11 -O2 -Wall -Wextra -o /tmp/test_analytic_induction tests/logs_trig_powers_roots/test_analytic_induction.c && /tmp/test_analytic_induction
 */
#include "../statement_checks.h"

/* Verifica il verdetto passando dallo stesso lettore usato dal documento. */
static int analytic_case(const char *item, int positive, const char *description) {
    Verdict verdict = prove_item(item, item + strlen(item));
    return check_result(positive ? verdict.outcome == PROVED && verdict.proof && *verdict.proof : verdict.outcome != PROVED, description);
}

int main(void) {
    engine_init();
    int ok = 1;
    ok &= analytic_case("\\[ (\\sum_{j=2}^{m}\\sqrt{j})^2 \\le (m-1)(m(m+1)/2-1) \\] per ogni $m\\ge2$.", 1,
                        "Cauchy bound counts terms from the given lower endpoint");
    ok &= analytic_case("\\[ (\\sum_{j=1}^{m}\\sqrt{j})^2 \\le (m-1)\\sum_{j=1}^{m}j \\] per ogni $m\\ge1$.", 0,
                        "one fewer term invalidates Cauchy's bound");
    ok &= analytic_case("\\[ \\sum_{j=1}^{m}\\ln(1+1/j^2) \\le 1-1/m \\] per ogni $m\\ge1$.", 0,
                        "a decreased logarithmic majorant is rejected");
    ok &= analytic_case("\\[ H_m \\le \\ln(m) \\] per ogni $m\\ge1$.", 0, "a missing endpoint in a harmonic estimate is rejected");
    ok &= analytic_case("\\[ |\\sin(m y)| \\le m|\\sin y| \\] per ogni $m\\ge1$.", 1, "the sine bound allows renamed indices and angles");
    ok &= analytic_case("\\[ |\\sin(m y)| \\le m|\\sin(2y)| \\] per ogni $m\\ge1$.", 0, "different angles on the two sides are rejected");
    ok &= analytic_case("\\[ ((\\sin y+\\cos y)/2)^m \\le (\\sin^m y+\\cos^m y)/2 \\] per ogni $m\\ge1$, con $0<y<\\pi/2$.", 1,
                        "midpoint convexity uses the supplied positive quadrant");
    ok &= analytic_case("\\[ ((\\sin y+\\cos y)/2)^m \\le (\\sin^m y+\\cos^m y)/2 \\] per ogni $m\\ge1$.", 0,
                        "midpoint convexity for odd powers requires a domain restriction");
    ok &= analytic_case("\\[ \\sum_{j=1}^m \\cos^j(y)/j \\le -\\ln(1-\\cos y) \\] per ogni $m\\ge1$, con $0<y<\\pi/2$ oppure $y=\\pi$.", 0,
                        "a disjunction does not imply the positive quadrant");
    ok &= analytic_case("\\[ \\int_0^1 x^{2m}(1-x)^m dx=(2m)!m!/(3m+1)! \\] per ogni $m\\ge0$.", 1,
                        "a beta integral with different exponent slopes is proved");
    ok &= analytic_case("\\[ \\int_0^1 x^m(1-x)^m dx=(m!)^2/(2m+1)!+m(m-1)(m-2) \\] per ogni $m\\ge0$.", 0,
                        "matching initial beta values alone is insufficient");
    ok &= analytic_case("\\[ \\int_0^{\\pi}\\cos^{2m+1}(x)dx=\\pi\\binom{2m}{m}/4^m \\] per ogni $m\\ge0$.", 0,
                        "a reflection cannot double an odd cosine moment");
    ok &= analytic_case("\\[ \\int_0^{\\pi} (\\sin((m+1)x)/\\sin x)^2 dx=(m+1)\\pi \\] per ogni $m\\ge0$.", 1,
                        "the squared sine quotient counts the shifted frequency");
    ok &= analytic_case("\\[ \\int_0^{\\pi} (\\sin((m+1)x)/\\sin x)^2 dx=m\\pi \\] per ogni $m\\ge0$.", 0,
                        "an incorrect Fourier coefficient is rejected");
    ok &=
        analytic_case("$(\\cos y+i\\sin y)^m=\\cos(my)-i\\sin(my)$ per ogni $m\\ge0$.", 0, "conjugating only the proposed power is rejected");
    ok &= analytic_case("$\\dfrac{d^m}{dy^m}(1-2y)^{-1/2}=(2m+1)!!(1-2y)^{-m-1/2}$ per ogni $m\\ge0$.", 0,
                        "a double factorial shifted by two is rejected");
    ok &= analytic_case("\\[ \\int_0^1 x^m(1-x)^m dx=(m!)^2/(2m+1)! \\cdot (m-19)/(m-19) \\] per ogni $m\\ge0$.", 0,
                        "a removable hole in the proposed beta result still excludes an index");
    ok &= analytic_case("\\[ \\int_0^1 x^m(1-x)^{(m-19)/(m-19)} dx=1/((m+1)(m+2)) \\] per ogni $m\\ge0$.", 0,
                        "a hidden pole in an integral exponent is preserved");
    ok &= analytic_case("\\[ \\int_0^{\\pi/2} (\\sin(2m x)/\\sin x)dx=0 \\] per ogni $m\\ge1$.", 0,
                        "odd cosine modes need a full interval for cancellation");
    ok &= analytic_case("Sia $a_0=1$ e $a_{m+1}=\\sqrt{(1+a_m)/2}$. Allora $a_m=-\\cos(0/2^m)$ per ogni $m\\ge0$.", 0,
                        "squaring a root identity cannot change the sign of the initial state");
    ok &= analytic_case("Sia $a_0=\\cos y$ e $a_{m+1}=\\sqrt{(1+a_m)/2}$. Allora $a_m=\\cos(y/2^m)$ per ogni $m\\ge0$.", 0,
                        "a cosine half-angle formula requires a sector hypothesis");
    ok &= analytic_case("Sia $a_0=4$ e $a_{m+1}=a_m^2-2$. Allora $a_m=(2+\\sqrt{3})^{2^m}+(2-\\sqrt{3})^{2^m}$ per ogni $m\\ge0$.", 1,
                        "the conjugate trace update accepts different reciprocal roots");
    ok &= analytic_case("Sia $a_0=4$ e $a_{m+1}=a_m^2-3$. Allora $a_m=(2+\\sqrt{3})^{2^m}+(2-\\sqrt{3})^{2^m}$ per ogni $m\\ge0$.", 0,
                        "changing the constant in the trace update invalidates the recurrence");
    ok &= analytic_case("Per ogni $m\\ge0$ il numero $(1+\\sqrt{2})^m+(1-\\sqrt{2})^m$ è un intero pari.", 1,
                        "quadratic traces allow another discriminant");
    ok &= analytic_case("Per ogni $m\\ge0$ il numero $(1+\\sqrt{2})^m+(1-\\sqrt{2})^m$ è un intero dispari.", 0,
                        "the opposite trace parity is rejected");
    ok &= analytic_case("Per ogni $m\\ge1$ la parte intera $\\left\\lfloor(1+\\sqrt{2})^m\\right\\rfloor$ è dispari.", 0,
                        "a negative conjugate does not justify subtracting one from every trace");
    ok &= analytic_case("Per ogni $m\\ge0$, $3^m$ divide l'intero $(3+\\sqrt{5})^m+(3-\\sqrt{5})^m$.", 0,
                        "dividing conjugate roots by an incorrect base is rejected");
    ok &= analytic_case("Sia $b_0>0$ e $b_{m+1}=b_m^3$. Allora $\\ln b_m=3^m\\ln b_0$ per ogni $m\\ge0$.", 1,
                        "the logarithmic recurrence derives a different power multiplier");
    ok &= analytic_case("Sia $b_0>0$ e $b_{m+1}=b_m^3$. Allora $\\ln b_m=2^m\\ln b_0$ per ogni $m\\ge0$.", 0,
                        "a false logarithmic step is rejected");
    ok &= analytic_case("Sia $t_1=t$ e $t_{m+1}=(t_m+t)/(1+t_m t)$. Allora $t_m=\\tan(m\\arctan t)$ per ogni $m\\ge1$.", 0,
                        "a changed sign in the tangent addition denominator is rejected");
    ok &= analytic_case("$(\\cos y+i\\sin y)^m=\\cos(my)+i\\sin(my)$ per ogni $m\\ge0$, con $i>0$.", 0,
                        "a declared real parameter cannot be replaced by the imaginary unit");
    ok &= analytic_case("$\\dfrac{d^m}{dy^m}(e^y\\sin y)=2^{m/2}e^y\\sin(y+m\\pi/3)$ per ogni $m\\ge0$.", 0,
                        "the derivative rotation must have the right phase");
    ok &= analytic_case("$\\dfrac{d^m}{dy^m}(y^m\\ln y)=m!(\\ln y+H_m+1)$ per ogni $m\\ge0$.", 0,
                        "a shifted derivative diagonal fails at the initial order");
    ok &= analytic_case("$\\dfrac{d^m}{dy^m}\\sqrt{y}=(-1)^{m-1}(2m-3)!!y^{1/2-m}/2^m$ per ogni $m\\ge1$ (con $(-1)!!=2$).", 0,
                        "an incorrect double-factorial convention is rejected");
    ok &= analytic_case("\\[ \\sum_{j=1}^{m}\\arctan(1/F_{2j+1})=\\pi/4-\\arctan(1/F_{2m+3}) \\] per ogni $m\\ge1$.", 0,
                        "the offset in the Fibonacci arctangent sum matters");
    ok &= analytic_case("\\[ (\\cos y+\\mathrm{i}\\sin y)^m=\\cos(my)+\\mathrm{i}\\sin(my) \\] per ogni $m\\ge0$.", 1,
                        "explicit imaginary units also work in display mathematics");
    ok &= analytic_case("\\[ \\sum_{j=1}^m \\ln(1+(j-21)/(j-21)) \\le m \\] per ogni $m\\ge1$.", 0,
                        "termwise comparison retains a hidden singularity at a later index");
    ok &= analytic_case("Sia $b_0>0$ e $b_{m+1}=b_m^3$. Allora $\\ln b_m=3^m(\\ln b_0)^2/(\\ln b_0)$ per ogni $m\\ge0$.", 0,
                        "the logarithmic formula must also exist for an initial state of one");
    ok &= analytic_case("\\[ \\prod_{j=1}^m \\cos(jy) \\ge 1-y^2/2 \\sum_{k=1}^m k^2 \\] per ogni $m\\ge1$.", 1,
                        "the cosine product estimate accepts arbitrary angles and renamed dummy indices");
    ok &= analytic_case("\\[ \\prod_{j=1}^m \\cos(jy) \\ge 1-y^2/3 \\sum_{k=1}^m k^2 \\] per ogni $m\\ge1$.", 0,
                        "termwise algebra rejects an insufficient coefficient in the cosine deficit");
    return !ok;
}
