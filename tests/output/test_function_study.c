/* Verifica l'ordine degli studi nel documento e l'identità della curva.
 * Dalla radice del progetto:
 * cc -std=c11 -O2 -Wall -Wextra -o /tmp/test_study tests/output/test_function_study.c && /tmp/test_study
 */
#include "../statement_checks.h"

/* Verifica in sequenza i frammenti richiesti. Il cursore non può tornare
 * indietro e due aspettative distinte non possono usare la stessa voce. */
static int ordered(const char *text, const char *const *items, size_t count) {
    for (size_t i = 0; i < count; i++) {
        const char *found = strstr(text, items[i]);
        if (!found) { fprintf(stderr, "Missing or misplaced text: %s\n", items[i]); return 0; }
        text = found + strlen(items[i]);
    }
    return 1;
}

int main(void) {
    const char *folder = getenv("TMPDIR") ? getenv("TMPDIR") : "/tmp";
    char source[1024], path[1024];
    snprintf(source, sizeof source, "%s/function_study_input.tex", folder);
    snprintf(path, sizeof path, "%s/function_study_output.tex", folder);
    FILE *input = fopen(source, "w");
    if (!input) return 1;
    /* Ogni enunciato esercita una domanda ordinaria del motore. Due studi
     * adiacenti e una voce libera rivelano eventuali perdite di stato. */
    fputs("\\begin{enumerate}\n"
          "\\item[Derivata seconda] $\\displaystyle \\frac{d^2}{dx^2}(x^2-1)$\n"
          "\\item[Zeri] $\\displaystyle \\{x \\in \\mathbb{R} \\mid x^2-1=0\\}$\n"
          "\\item[Derivata prima] $\\displaystyle \\frac{d}{dx}(x^2-1)$\n"
          "\\item[Negatività] $\\displaystyle \\{x \\in \\mathbb{R} \\mid x^2-1<0\\}$\n"
          "\\item[Asintoti] $\\displaystyle \\lim_{x \\to +\\infty} x^2-1$\n"
          "\\item[Limiti e continuità] $\\displaystyle \\lim_{x \\to 0} (x^2-1)$\n"
          "\\item[Positività] $\\displaystyle \\{x \\in \\mathbb{R} \\mid x^2-1>0\\}$\n"
          "\\item[Intersezioni con gli assi] $\\displaystyle \\{x \\in \\mathbb{R} \\mid x^2=1\\}$\n"
          "\\item[Simmetrie] $\\displaystyle \\forall x \\in \\mathbb{R}\\ ((-x)^2=x^2)$\n"
          "\\item[Dominio] $\\displaystyle \\{x \\in \\mathbb{R} \\mid x^2=x^2\\}$\n"
          "\\end{enumerate}\n\\begin{enumerate}\n"
          "\\item[Positività] $\\displaystyle \\{x \\in \\mathbb{R} \\mid x e^{4-x^2}>0\\}$\n"
          "\\item[Derivata prima] $\\displaystyle \\{x \\in \\mathbb{R} \\mid \\frac{d}{dx}(x e^{4-x^2})=0\\}$\n"
          "\\item[Derivata seconda] $\\displaystyle \\{x \\in \\mathbb{R} \\mid \\frac{d^2}{dx^2}(x e^{4-x^2})=0\\}$\n"
          "\\item[Derivata prima] $\\displaystyle \\{x \\in \\mathbb{R} \\mid \\frac{d}{dx}((x-47)^2)=0\\}$\n"
          "\\end{enumerate}\n\\begin{enumerate}\n"
          "\\item[Positività] $\\displaystyle \\{x \\in \\mathbb{R} \\mid x^4>0\\}$\n"
          "\\item[Derivata seconda] $\\displaystyle \\{x \\in \\mathbb{R} \\mid \\frac{d^2}{dx^2}(x^4)=0\\}$\n"
          "\\end{enumerate}\n\\begin{enumerate}\n"
          "\\item[Positività] $\\displaystyle \\{x \\in \\mathbb{R} \\mid 0 \\le x \\le 2\\pi \\land \\sin(x)>0\\}$\n"
          "\\item $\\displaystyle \\{x \\in \\mathbb{R} \\mid x=7\\}$\n"
          "\\item $\\displaystyle \\{E \\in \\mathbb{R} \\mid E e^{E^2}>0\\}$\n"
          "\\item[Positività] unreadable exercise\n"
          "\\end{enumerate}\n", input);
    if (fclose(input)) return 1;

    engine_init();
    figures_wanted = explanations_wanted = 1;
    Document document;
    Report report;
    if (document_open(&document, path) || !prove_file(source, &report, NULL, &document, NULL) || document_close(&document)) return 1;
    char *tex = read_file(path);
    const char *const expected[] = {
        "{1. Dominio}", "{2. Simmetrie}", "{3. Intersezioni con gli assi}",
        "{4. Positività, negatività e zeri}", "x^2-1>0", "x^2-1<0", "x^2-1=0",
        "{5. Limiti e continuità}", "{6. Asintoti}", "{7. Derivata prima}", "{8. Derivata seconda}",
        "{9. Grafico finale}", "f(x)=x", "\\includegraphics", "{4. Positività, negatività e zeri}",
        "Fattore positivo", "1 - 2\\,x^{2}", "{8. Derivata seconda}", "-6\\,x + 4\\,x^{3}",
        "{9. Grafico finale}", "Minimo locale (verde) in $x=-\\frac{\\sqrt{2}}{2}$",
        "Massimo locale (rosso) in $x=\\frac{\\sqrt{2}}{2}$", "Flesso (arancione) in $x=-\\frac{\\sqrt{6}}{2}$",
        "Flesso (arancione) in $x=0$", "Flesso (arancione) in $x=\\frac{\\sqrt{6}}{2}$",
        "{9. Grafico finale}", "f(x)=x^{4}", "{4. Positività, negatività e zeri}",
        "{9. Grafico finale}", "f(x)=\\sin", "\\includegraphics", "x=7", "poniamo $T=e^{E^{2}}>0$",
        "{4. Positività, negatività e zeri}", "{9. Grafico finale}", "Grafico non disponibile", "\\end{document}"
    };
    int ok = tex && ordered(tex, expected, sizeof expected / sizeof *expected) && report.total == 20 && report.unsupported == 1;
    /* Un altro esercizio nella sezione e uno zero senza cambio di segno
     * non devono aggiungere punti alla curva o allo studio seguente. */
    const char *last = tex ? strstr(tex, "f(x)=x^{4}") : NULL;
    if (!last || strstr(last, "Flesso (") || strstr(tex, "locale (verde) in $x=47$")) ok = 0;
    free(tex);
    if (!ok) { fprintf(stderr, "Function study output failed\n"); return 1; }
    puts("Function study order, independent curves and unsupported input passed");
    return 0;
}
