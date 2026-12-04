/* Ricontrollo delle due code di un intervallo esatto da minimo o massimo:
 * l'ordine degli estremi, il quantile originario e il suo dominio sono
 * parte del certificato. Dalla radice:
 * cc -std=c11 -O2 -Wall -Wextra -Werror tests/checker/test_order_interval.c -o /tmp/test_order_interval && /tmp/test_order_interval
 */
#define main standalone_checker_main
#include "../../checker.c"
#undef main

/* Ogni prova usa una popolazione standardizzata Q(U). In particolare,
 * con Q(u)=u il quantile riletto dev'essere proprio L o H. */
static int check_interval(const char *model, const char *q, const char *ranks, const char *limits, int accepted) {
    char text[1024];
    snprintf(text,sizeof text,"certificate order-interval\n%s\nsize n\nquantile %s\n%s\n%s\nend\n",model,q,ranks,limits);
    const char *p=text,*why=NULL;
    CkAnswer result=ck_check(&p,&why,100000);
    if ((result==CK_ACCEPTED)==accepted) return 1;
    fprintf(stderr,"Unexpected interval certificate verdict for %s, %s: %s\n",model,q,why ? why : "accepted");
    return 0;
}

/* Nel massimo P(V<=u)=u^n; prendendo il minimo si scambiano le code della
 * sopravvivenza. Una massa negativa rende illegale dividere per il quantile. */
int main(void) {
    const char *maximum="rank-low (^ (/ p 2) (/ 1 n))\nrank-high (^ (- 1 (/ p 2)) (/ 1 n))";
    const char *minimum="rank-low (- 1 (^ (- 1 (/ p 2)) (/ 1 n)))\nrank-high (- 1 (^ (/ p 2) (/ 1 n)))";
    const char *scale="lower (/ T H)\nupper (/ T L)", *location="lower (- T H)\nupper (- T L)";
    const char *line="slope 2\noffset 1";
    const char *low_edge="rank-low 0\nrank-high (- 1 (^ p (/ 1 n)))";
    const char *high_edge="rank-low (^ p (/ 1 n))\nrank-high 1";
    const char *rank = "rank (- 1 (^ (- 1 p) (/ 1 n)))";
    return !(check_interval("percentile minimum","u",rank,"result (- 1 (^ (- 1 p) (/ 1 n)))",1) &&
             check_interval("percentile minimum","u",rank,"result (^ p (/ 1 n))",0) &&
             check_interval("percentile maximum","u",rank,"result (- 1 (^ (- 1 p) (/ 1 n)))",0) &&
             check_interval("percentile maximum","(- 1 u)","rank (^ p (/ 1 n))","result (- 1 (^ p (/ 1 n)))",0) &&
             check_interval("percentile maximum","(* 2 u)","rank (^ p (/ 1 n))","result (* 2 (^ p (/ 1 n)))",1) &&
             check_interval("shortest-location minimum","(neg (ln (- 1 u)))",low_edge,
                            "lower (+ T (ln (- 1 H)))\nupper (+ T (ln (- 1 L)))",1) &&
             check_interval("shortest-location maximum","(ln u)",high_edge,"lower (- T (ln H))\nupper (- T (ln L))",1) &&
             check_interval("shortest-location minimum","u",minimum,location,0) &&
             check_interval("shortest-location maximum","u",low_edge,location,0) &&
             check_interval("shortest-location maximum","(^ u 2)",high_edge,"lower (- T (^ H 2))\nupper (- T (^ L 2))",0) &&
             check_interval("shortest-location minimum","(+ u (* 0 (ln u)))",low_edge,
                            "lower (- T (+ H (* 0 (ln H))))\nupper (- T (+ L (* 0 (ln L))))",0) &&
             check_interval("location-coverage maximum","(+ (* 2 u) 1)",line,"inverse (/ (- Y 1) 2)\nrank-cdf (^ V n)",1) &&
             check_interval("location-coverage maximum","(+ (* 2 u) 1)",line,"inverse (/ (+ Y 1) 2)\nrank-cdf (^ V n)",0) &&
             check_interval("location-coverage minimum","(+ (* 2 u) 1)",line,"inverse (/ (- Y 1) 2)\nrank-cdf (^ V n)",0) &&
             check_interval("location-coverage maximum","(+ (* 3 u) 1)",line,"inverse (/ (- Y 1) 2)\nrank-cdf (^ V n)",0) &&
             check_interval("scale maximum","u",maximum,scale,1) &&
             check_interval("location minimum","u",minimum,location,1) &&
             check_interval("location maximum","u",minimum,location,0) &&
             check_interval("scale minimum","u",minimum,location,0) &&
             check_interval("scale maximum","u",maximum,"lower (/ T L)\nupper (/ T H)",0) &&
             check_interval("location minimum","u",minimum,"lower (+ T H)\nupper (+ T L)",0) &&
             check_interval("location minimum","(neg (ln (- 1 u)))",minimum,
                            "lower (+ T (ln (- 1 H)))\nupper (+ T (ln (- 1 L)))",1) &&
             check_interval("location minimum","(neg (ln (- 1 u)))",minimum,
                            "lower (+ T (ln H))\nupper (+ T (ln L))",0) &&
             check_interval("scale maximum","(- u 1)",maximum,"lower (/ T (- H 1))\nupper (/ T (- L 1))",0) &&
             check_interval("location maximum","(- 1 u)",maximum,"lower (- T (- 1 H))\nupper (- T (- 1 L))",0) &&
             check_interval("location maximum","(+ u (* 0 (ln (- u 1))))",maximum,location,0) &&
             check_interval("location maximum","p",maximum,location,0) &&
             check_interval("scale maximum","u","rank-low (^ (/ p 3) (/ 1 n))\nrank-high (^ (- 1 (/ p 2)) (/ 1 n))",scale,0));
}
