/* Svolgimenti minimi: confronto esaustivo dei piani e prova dal comando pubblico.
 * Dalla radice del progetto:
 * cc -std=c11 -O2 -Wall -Wextra -o /tmp/test_compact tests/output/test_compact_steps.c && /tmp/test_compact
 */
#include "../statement_checks.h"

/* Verifica direttamente un blocco di righe: ogni risultato nascosto deve
 * essere usato dentro e mai fuori. Le sole fusioni sono la sostituzione
 * padre-figlio e la derivazione di un polinomio termine per termine. */
static int admissible(const ExplainStep *steps, int first, int last, int end) {
    if (first == last) return 1;
    int polynomial = 1;
    for (int i = first; i <= last; i++) polynomial &= steps[i].polynomial;
    if (!polynomial && last != first + 1) return 0;
    for (int i = first; i < last; i++) {
        int used = 0;
        for (int j = i + 1; j < end; j++) {
            if (steps[j].child[0] != i && steps[j].child[1] != i) continue;
            if (j > last) return 0;
            used = 1;
        }
        if (!used) return 0;
    }
    return 1;
}

/* Per sei righe esistono solo 32 modi di tagliarle. Li proviamo tutti su
 * grafi con figli condivisi, rami indipendenti e combinazioni di regole.
 * Questo oracolo non usa le distanze né gli ultimi utilizzi del motore. */
static int check_minimum(void) {
    unsigned seed = 19843;
    for (int trial = 0; trial < 1200; trial++) {
        ExplainStep steps[7] = {0};
        for (int i = 1; i <= 6; i++) {
            seed = 1664525u * seed + 1013904223u;
            steps[i].polynomial = (seed >> 12) & 1;
            steps[i].child[0] = (seed >> 20) % i;
            steps[i].child[1] = (seed >> 6) % i;
        }
        int best = 7;
        for (unsigned cuts = 0; cuts < 32; cuts++) {
            int first = 1, count = 0;
            for (int i = 1; i <= 6; i++) {
                if (i < 6 && !(cuts & (1u << (i - 1)))) continue;
                if (!admissible(steps, first, i, 7)) break;
                count++;
                first = i + 1;
            }
            if (first == 7 && count < best) best = count;
        }
        plan_derivative_steps(steps, 1, 7);
        int lines = 0;
        for (int i = 1; i < 7; i = steps[i].next) {
            if (steps[i].next <= i || steps[i].next > 7 || !admissible(steps, i, steps[i].next - 1, 7)) return 0;
            lines++;
        }
        if (lines != best) return 0;
    }
    return 1;
}

/* Conta i rinvii e le formule realmente emessi, senza dipendere dai nomi
 * temporanei dei file o dalla posizione dei grafici sulla pagina. */
static int occurrences(const char *text, const char *part) {
    int count = 0;
    while ((text = strstr(text, part)) != NULL) { count++; text += strlen(part); }
    return count;
}

/* Prova una variabile e un ordine dei fattori diversi dall'esempio del
 * documento. Il controllore deve respingere un raccoglimento quasi giusto;
 * un fattore con un polo deve conservare il percorso ordinario. */
static int check_factoring(void) {
    compact_proofs = explanations_wanted = 1;
    Verdict solved = prove("\\frac{d}{dt}\\left(e^{t^2}(2t+1)\\right)", 't', 0, 0);
    if (solved.outcome != SOLVED || !solved.certificate || explanation.steps < 3 || !explanation.step[1].text[3]) return 0;
    if (!explain_derivative_line("e^{t^2}(2t+1)", "(2+2t+4t^2)e^{t^2}", 't')) return 0;
    if (explain_derivative_line("e^{t^2}(2t+1)", "(2+4t^2)e^{t^2}", 't') || !explain_wrong) return 0;
    Verdict restricted = prove("\\frac{d}{dt}\\left(t e^{1/t}\\right)", 't', 0, 0);
    return restricted.outcome == SOLVED && restricted.note && explanation.steps >= 3 && !explanation.step[1].text[3];
}

int main(void) {
    if (!check_minimum()) { puts("A selected plan is invalid or longer than the exhaustive minimum"); return 1; }
    const char *dir = getenv("TMPDIR") ? getenv("TMPDIR") : "/tmp";
    char source[1024], path[1024], cert[1024];
    snprintf(source, sizeof source, "%s/compact-input.tex", dir);
    snprintf(path, sizeof path, "%s/compact-output.tex", dir);
    snprintf(cert, sizeof cert, "%s/compact-output.cert", dir);
    FILE *f = fopen(source, "w");
    if (!f) return 1;
    /* Dominio bucato e membri scambiati richiedono una tabella propria.
     * Un altro studio non può rinviare al precedente. Le ultime voci
     * esercitano una radice, una soluzione razionale e un'identità falsa. */
    fputs("\\begin{enumerate}\n"
          "\\item[Positività] $\\displaystyle \\{x\\in\\mathbb{R}\\mid x>0\\}$\n"
          "\\item[Negatività] $\\displaystyle \\{x\\in\\mathbb{R}\\mid x<0\\}$\n"
          "\\item[Zeri] $\\displaystyle \\{x\\in\\mathbb{R}\\setminus\\{0\\}\\mid x=0\\}$\n"
          "\\item[Zeri] $\\displaystyle \\{x\\in\\mathbb{R}\\mid 0=x\\}$\n"
          "\\item[Derivata prima] $\\displaystyle \\frac{d}{dx}(x e^{3-x^2})$\n"
          "\\item[Derivata seconda] $\\displaystyle \\frac{d^2}{dx^2}(x e^{3-x^2})$\n"
          "\\end{enumerate}\n\\begin{enumerate}\n"
          "\\item[Zeri] $\\displaystyle \\{x\\in\\mathbb{R}\\mid 0=x\\}$\n"
          "\\item[Derivata seconda] $\\displaystyle \\frac{d^2}{dx^2}(x e^{3-x^2})$\n"
          "\\end{enumerate}\n\\begin{enumerate}\n"
          "\\item $\\displaystyle \\frac{d}{dy}\\sqrt{3y+1}$\n"
          "\\item $\\displaystyle \\{x\\in\\mathbb{R}\\mid \\frac{x-2}{x+3}\\ge 0\\}$\n"
          "\\item $\\displaystyle \\forall x\\in\\mathbb{R}\\ (x^2>0\\iff x\\ge0)$\n"
          "\\end{enumerate}\n", f);
    if (fclose(f)) return 1;
    char *args[] = {"mathresearcher", "--proofs", path, "--certificates", cert, source, NULL};
    if (mathresearcher_main(6, args) != 1) { puts("Expected the false equivalence to fail"); return 1; }
    char *text = read_file(path);
    char *compact_cert = read_file(cert);
    if (!text || !compact_cert) return 1;
    int ok = occurrences(text, "Dalla tabella dei segni dell'esercizio~1 ") == 1 &&
             occurrences(text, "Dalla tabella dei segni dell'esercizio") == 1 &&
             occurrences(text, "Riprendiamo la derivata prima calcolata nell'esercizio~5.") == 1 &&
             occurrences(text, "\\fitmath{f''(x) =") == 2 && occurrences(text, "\\fitmath{f'(x) =") == 2 &&
             strstr(text, "il certificato non copre") && strstr(text, "x < -3 \\lor x \\ge 2") &&
             strstr(text, "Lettura della retta.") && strstr(text, "Grafico finale") && strstr(text, "\\includegraphics");
    if (!ok) puts("A compact result, condition, reference, or graph is incorrect");

    args[1] = "--full-proofs";
    if (mathresearcher_main(6, args) != 1) return 1;
    char *full = read_file(path), *full_cert = read_file(cert);
    if (!full || !full_cert || strcmp(full_cert, compact_cert) || !*compact_cert ||
        !strstr(full, "One rule at a time.") || occurrences(full, "The proof on record.") <= occurrences(text, "The proof on record.") ||
        occurrences(full, "\\includegraphics") != occurrences(text, "\\includegraphics") || unjustified_steps) {
        puts("Detailed and compact modes disagree on verification or figures");
        ok = 0;
    }
    if (!check_factoring()) { puts("A collected derivative or a domain guard failed"); ok = 0; }
    free(full_cert); free(compact_cert); free(full); free(text);
    return ok ? 0 : 1;
}
