/* Test di dominio per i calcoli matriciali di Golub e Van Loan.
 * Ogni esercizio si presenta da risolvere, poi con la risposta proposta
 * corretta o errata. Le tre raccolte passano dal lettore degli item.
 *
 * Dalla radice del progetto:
 * cc -std=c11 -O2 -Wall -Wextra -Werror tests/linear_algebra/test_matrix_computations.c -o /tmp/test_matrix_computations && /tmp/test_matrix_computations
 */

#include "../statement_checks.h"

/* Esegue sia le richieste senza risposta sia i confronti con i risultati. */
int main(void) {
    engine_init();
    int solved = check_book_requests("tests/linear_algebra/matrix_computations_requests.tex", 500);
    int checked = check_book_exercises("tests/linear_algebra/matrix_computations.tex",
                                       "tests/linear_algebra/false_matrix_computations.tex",
                                       500, 0);
    return solved && checked ? 0 : 1;
}
