/* Controllo indipendente della decomposizione di un costo di trasporto.
 * Dalla radice:
 * cc -std=c11 -O2 -Wall -Wextra -Werror tests/checker/test_transport_cost.c -o /tmp/test_transport_cost && /tmp/test_transport_cost
 */
#define main standalone_checker_main
#include "../../checker.c"
#undef main

/* La prima ripartizione è traslata in avanti nel conto dell'area; cambiare
 * il segno del nodo equivale a cambiare la funzione di costo originaria. */
static int check_cost(const char *loss, const char *marginals, const char *affine, const char *terms, int good) {
    char text[1024];
    snprintf(text,sizeof text,"certificate transport-cost\nfirst F\nsecond G\nloss %s\n%s\naffine %s\ndistances %s\nend\n",
             loss,marginals,affine,terms);
    const char *p=text,*why=NULL;
    if ((ck_check(&p,&why,100000)==CK_ACCEPTED)==good) return 1;
    fprintf(stderr,"Unexpected transport certificate verdict for %s and %s\n",loss,terms);
    return 0;
}

/* Si alterano nodi, pesi, termini affini e ordine dei quantili. La
 * costante del costo conta anche quando i due spostamenti si cancellano. */
int main(void) {
    const char *q="first-quantile F\nsecond-quantile G",*zero="0 1 0 1";
    const char *loss="(+ (abs (- u 2)) (* 3 (abs (+ u 1))))";
    const char *two="2\nfirst-cdf-shift 2 1 1 1\nfirst-cdf-shift -1 1 3 1";
    return !(check_cost(loss,q,zero,two,1) && check_cost(loss,q,"1 1 0 1",two,0) &&
             check_cost(loss,"first-quantile G\nsecond-quantile F",zero,two,0) &&
             check_cost("(abs (- u 2))",q,zero,"1\nfirst-cdf-shift -2 1 1 1",0) &&
             check_cost("(neg (abs u))",q,zero,"1\nfirst-cdf-shift 0 1 -1 1",0) &&
             check_cost("(+ 2 (* 3 u))",q,"2 1 3 1","0",1) &&
             check_cost("(+ 2 (* 3 u))",q,"2 1 2 1","0",0) &&
             check_cost("(^ u 2)",q,zero,"1\nfirst-cdf-shift 0 1 1 1",0));
}
