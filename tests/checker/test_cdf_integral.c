/* Certificati per l'integrale di una differenza di ripartizioni.
 * Dalla radice:
 * cc -std=c11 -O2 -Wall -Wextra -Werror tests/checker/test_cdf_integral.c -o /tmp/test_cdf_integral && /tmp/test_cdf_integral
 */
#define main standalone_checker_main
#include "../../checker.c"
#undef main

/* La seconda ripartizione è valutata in -2x+4. Cambiando un coefficiente,
 * il segno del valore o il dominio, il certificato deve essere respinto. */
static int check_area(const char *arg, const char *shift, const char *result, int accepted) {
    char text[512];
    snprintf(text,sizeof text,"certificate cdf-integral\ncdf F\nvariable x\nslope -2\nargument %s\nshift %s\n"
             "argument (+ (* -2 x) 4)\nshift 4\nresult %s\nend\n",arg,shift,result);
    const char *at=text,*why=NULL;
    if ((ck_check(&at,&why,100000)==CK_ACCEPTED)==accepted) return 1;
    fprintf(stderr,"Unexpected integral verdict for %s and value %s\n",arg,result);
    return 0;
}

/* Un secondo argomento affine della stessa pendenza permette atomi o
 * code senza media finita. Una singolarità cancellata resta un errore. */
int main(void) {
    const char *line="(+ (* -2 x) 1)";
    return !(check_area(line,"1","(/ -3 2)",1) && check_area(line,"1","(/ 3 2)",0) &&
             check_area(line,"1","0",0) && check_area(line,"2","-1",0) &&
             check_area("(+ (* -3 x) 1)","1","(/ -3 2)",0) &&
             check_area("(+ (* -2 x) (+ x 1))","(+ x 1)","(/ (- x 3) 2)",0) &&
             check_area("(+ (* -2 x) (/ x x))","1","(/ -3 2)",0));
}
