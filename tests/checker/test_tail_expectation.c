/* Regole per le code di un'attesa ordinaria o condizionata. Dalla radice:
 * cc -std=c11 -O2 -Wall -Wextra -Werror tests/checker/test_tail_expectation.c -o /tmp/test_tail_expectation && /tmp/test_tail_expectation
 */
#define main standalone_checker_main
#include "../../checker.c"
#undef main

/* Rilegge il modello, il valore in zero, il peso delle code e il tipo
 * di evento dichiarato. Un supporto reale richiede entrambe le code. */
static int tail(const char *support, const char *mode, const char *g, int c, const char *d, const char *tails, int good) {
    char text[1024];
    snprintf(text,sizeof text,"certificate tail-expectation\nobservation X\n%s\n%s\nfunction %s\n"
             "at-zero %d 1\nderivative %s\n%s\nend\n",support,mode,g,c,d,tails);
    const char *at=text,*why=NULL;
    if ((ck_check(&at,&why,100000)==CK_ACCEPTED)==good) return 1;
    fprintf(stderr,"Unexpected tail verdict for %s on %s with weight %s\n",g,support,d);
    return 0;
}

/* X² non è una costante. La variabile in questi certificati deve restare
 * distinta dal segno (-1)^n delle induzioni, per cui il quadrato sarebbe 1. */
int main(void) {
    const char *both="upper-survival minus-lower-cdf", *upper="upper-survival no-lower-tail";
    return !(tail("real","ordinary","X",0,"1",both,1) && tail("nonnegative","conditional A","X",0,"1",upper,1) &&
             tail("real","conditional A","(+ (^ X 2) 1)",1,"(* 2 t)",both,1) &&
             tail("real","ordinary","(^ X 2)",1,"0",both,0) && tail("real","ordinary","X",0,"1",upper,0) &&
             tail("nonnegative","conditional A","(* 2 (^ X 3))",0,"(* 4 (^ t 2))",upper,0) &&
             tail("real","ordinary","(+ X 1)",0,"1",both,0) &&
             tail("real","ordinary","(/ X X)",1,"0",both,0) &&
             tail("real","conditional 2","X",0,"1",both,0));
}
