/* Test di dominio per la quantizzazione e la compressione di Gersho e Gray.
 * Ogni esercizio si presenta da risolvere, poi con la risposta proposta
 * corretta o errata. Le tre raccolte passano dal lettore degli item.
 *
 * Dalla radice del progetto:
 * cc -std=c11 -O2 -Wall -Wextra -Werror tests/vector_quantization/test_vector_quantization.c -o /tmp/test_vector_quantization && /tmp/test_vector_quantization
 */

#include "../statement_checks.h"

/* Esegue sia le richieste senza risposta sia i confronti con i risultati. */
int main(void) {
    engine_init();
    int solved = check_book_requests("tests/vector_quantization/vector_quantization_requests.tex", 500);
    /* In quattro gruppi di 25 (integrali di cella, capacità del codice,
     * entropia e allocazione dei bit) si certifica il diverso valore. */
    int checked = check_book_exercises("tests/vector_quantization/vector_quantization.tex",
                                       "tests/vector_quantization/false_vector_quantization.tex",
                                       500, 100);
    return solved && checked ? 0 : 1;
}
