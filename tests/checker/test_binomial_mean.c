/* Certificati dei momenti binomiali: il controllo degli argomenti e dei
 * divisori precede qualsiasi cancellazione fra i polinomi. Dalla radice:
 * cc -std=c11 -O2 -Wall -Wextra -Werror tests/checker/test_binomial_mean.c -o /tmp/test_binomial_mean && /tmp/test_binomial_mean
 */
#define main standalone_checker_main
#include "../../checker.c"
#undef main

/* Rilegge un momento di X~Bin(n,p) e confronta l'accettazione con quella
 * attesa; entrambe le funzioni provengono dal certificato. */
static int check_mean(const char *g, const char *result, int accepted) {
    char text[1024];
    snprintf(text,sizeof text,"certificate binomial-mean\ncount X\nsize n\nprobability p\nfunction %s\nresult %s\nend\n",g,result);
    const char *at=text,*why=NULL;
    if ((ck_check(&at,&why,100000)==CK_ACCEPTED)==accepted) return 1;
    fprintf(stderr,"Unexpected expectation verdict for %s, result %s\n",g,result);
    return 0;
}

/* Per X<c, X=c, X>c i valori sono 0,1,X. Occorre tenere l'ultimo
 * incremento sotto il segno di somma e usare la massa intera, inclusi
 * i conteggi zero e n. I parametri consentono di alterare ciascun dato. */
static int check_threshold(const char *cut, const char *mass, const char *tie, const char *tail, int accepted) {
    char text[1024];
    snprintf(text,sizeof text,"certificate binomial-mean\ncount X\nsize n\nprobability p\nfunction 0\nresult 0\n"
             "threshold %s\nmass %s\nequal 1\nfactor %s\nabove X\n%s\nend\n",cut,mass,tie,tail);
    const char *at=text,*why=NULL;
    if ((ck_check(&at,&why,100000)==CK_ACCEPTED)==accepted) return 1;
    fprintf(stderr,"Unexpected threshold verdict for %s, %s and %s\n",cut,tie,tail);
    return 0;
}

/* I confronti falsi cambiano una varianza, introducono nell'attesa un
 * valore campionario o tentano di cancellare una singolarità interna. */
int main(void) {
    const char *squared="(^ (- (/ X n) p) 2)", *risk="(/ (* p (- 1 p)) n)";
    const char *mass="(* (* (binom n X) (^ p X)) (^ (- 1 p) (- n X)))";
    return !(check_threshold("(/ n 2)",mass,"1","inside X",1) &&
             check_threshold("X",mass,"1","inside X",0) && check_threshold("n",mass,"2","inside X",0) &&
             check_threshold("n",mass,"1","factor X",0) && check_threshold("n",mass,"1","inside (+ X 1)",0) &&
             check_threshold("n","(* (* (binom n X) (^ p X)) (^ (- 1 p) n))","1","inside X",0) &&
             check_mean(squared,risk,1) && check_mean(squared,"(/ (* p (+ 1 p)) n)",0) &&
             check_mean("(* p X)","(* n (^ p 2))",1) && check_mean("X","(* n p)",1) &&
             check_mean("X","X",0) && check_mean("X","(/ (* n p) (- n 1))",0) &&
             check_mean("(/ X X)","1",0) && check_mean("(/ 0 (- (* 2 p) 1))","0",0) &&
             check_mean("(^ (- n 1) -1)","(^ (- n 1) -1)",0) && check_mean("(/ X p)","n",1));
}
