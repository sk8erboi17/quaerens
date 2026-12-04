/* Controlla posizione e appartenenza nel disegno, con punti scelti a mano
 * sulla circonferenza. Compilazione ed esecuzione dalla radice:
 * cc -std=c11 -O2 -Wall -Wextra -o /tmp/test_unit_circles tests/trigonometry/test_unit_circles.c && /tmp/test_unit_circles
 */
#include "../statement_checks.h"

/* Verifica se un tratto blu passa vicino al punto (x,y) o se vi compare un
 * estremo pieno o vuoto. Le tolleranze sono in coordinate del solo disegno. */
static int painted(const CircleTurn *turn, double x, double y, PlKind kind, int filled) {
    for (const PlItem *item = turn->plot->first->first; item; item = item->next) {
        if (item->kind != kind || item->color != PL_BLUE) continue;
        if (kind == PL_MARKER && item->filled == filled) {
            double dx = item->a - x, dy = item->b - y;
            if (dx * dx + dy * dy < 0.00001) return 1;
        }
        if (kind == PL_LINE)
            for (int i = 0; i < item->count; i++) {
                double dx = item->x[i] - x, dy = item->y[i] - y;
                if (dx * dx + dy * dy < 0.0025) return 1;
            }
    }
    return 0;
}

/* Esegue richieste nello stesso motore: ogni figura appartiene soltanto
 * all'enunciato appena deciso e conserva la distinzione tra giri diversi. */
int main(void) {
    engine_init();
    figures_wanted = 1;
    Verdict v = prove("\\{x \\in \\mathbb{R} \\mid 0 \\le x \\le \\frac{2\\pi}{3} \\land \\sin(3x) > 0\\}", 'n', 0, 0);
    int ok = check_result(v.outcome == SOLVED && circles.count == 1, "one full turn needs one circle");
    if (circles.count == 1) {
        const CircleTurn *t = &circles.turns[0];
        ok &= check_result(painted(t, 0, 1, PL_LINE, 0) && !painted(t, 0, -1, PL_LINE, 0), "positive sine colors only the upper semicircle");
        ok &= check_result(painted(t, -1, 0, PL_MARKER, 0) && painted(t, 1, 0, PL_MARKER, 0), "both ends of a strict sine inequality are open");
        ok &= check_result(circles.scale.num == 3 && !strcmp(circles.angles, "0 < u < \\pi"), "the angle bounds precede division by the frequency");
    }
    v = prove("\\{x \\in \\mathbb{R} \\mid \\cos x = 0\\}", 'n', 0, 0);
    ok &= check_result(v.outcome == SOLVED && circles.count == 1 && painted(&circles.turns[0], 0, 1, PL_MARKER, 1)
         && painted(&circles.turns[0], 0, -1, PL_MARKER, 1) && !painted(&circles.turns[0], 1, 0, PL_LINE, 0),
         "cosine zeros are two included isolated points");
    v = prove("\\{x \\in \\mathbb{R} \\mid 0 \\le x < 2\\pi \\land \\cos x \\ge 0\\}", 'n', 0, 0);
    ok &= check_result(v.outcome == SOLVED && circles.count == 1 && circles.turns[0].start && !circles.turns[0].end,
                       "zero and two pi retain distinct membership on a bounded turn");
    if (circles.count == 1) {
        const PlAxes *line = circles.turns[0].plot->first->next;
        int start = -1, end = -1;
        if (line) for (const PlItem *item = line->first; item; item = item->next) {
            if (item->kind == PL_MARKER && item->a == 0) start = item->filled;
            if (item->kind == PL_MARKER && item->a == 2) end = item->filled;
        }
        ok &= check_result(start == 1 && end == 0, "the number line shows the included start and excluded end separately");
    }
    v = prove("\\{x \\in \\mathbb{R} \\mid 0 \\le x \\le 4\\pi \\land \\sin x < 0\\}", 'n', 0, 0);
    ok &= check_result(v.outcome == SOLVED && circles.count == 2 && circles.turns[1].turn == 1, "two bounded turns stay separate");
    v = prove("\\{x \\in \\mathbb{R} \\mid x^{2} < 4\\}", 'n', 0, 0);
    ok &= check_result(v.outcome == SOLVED && !circles.count && figure, "a polynomial has its own Cartesian graph");
    v = prove("\\{x \\in \\mathbb{R} \\mid 0 \\le x \\le 2\\pi \\land \\frac{2\\cos x-1}{\\tan x-\\sqrt{3}}\\le 0\\}", 'n', 0, 0);
    ok &= check_result(v.outcome == SOLVED && circles.count == 1 && painted(&circles.turns[0], 0.5, 0.8660254, PL_MARKER, 0)
                       && painted(&circles.turns[0], -0.5, -0.8660254, PL_MARKER, 0), "both poles stay open even when a numerator also vanishes");
    figures_wanted = 0;
    v = prove("\\{x \\in \\mathbb{R} \\mid \\sin x < 0\\}", 'n', 0, 0);
    ok &= check_result(v.outcome == SOLVED && !circles.count && !figure, "a run without a document allocates no figures");
    return !ok;
}
