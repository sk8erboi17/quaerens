/* Certificati per l'inversione di un sottolivello con coefficienti liberi.
 * Dalla radice:
 * cc -std=c11 -O2 -Wall -Wextra -Werror tests/checker/test_quadratic_sets.c -o /tmp/test_quadratic_sets && /tmp/test_quadratic_sets
 */
#define main standalone_checker_main
#include "../../checker.c"
#undef main

/* Rilegge un certificato completo. Le aspettative negative includono errori
 * di dominio anche quando l'espressione semplificata sembra corretta. */
static int check_set(const char *model, const char *a, const char *b, const char *c,
                     const char *delta, const char *choice, int accepted) {
    char text[2048], rows[1024] = "";
    int up = strstr(choice," up ") != NULL, down = strstr(choice," down ") != NULL, linear = strstr(choice," linear ") != NULL;
    if (!linear) strcat(rows,"roots \\frac{-B\\pm\\sqrt D}{2A}\n");
    strcat(rows,strstr(choice,"all-real") ? "apply unrestricted\n" : "apply intersection\n");
    const char *const intervals[] = {"[r_-,r_+]","\\varnothing","(-\\infty,r_+]\\cup[r_-,\\infty)","\\mathbb R",
        "(-\\infty,-C/B]","{}[-C/B,\\infty)","\\mathbb R","\\varnothing"};
    const char *const tests[] = {"D\\ge0","D<0","D>0","D\\le0","B>0","B<0","B=0,\\ C\\le0","B=0,\\ C>0"};
    for (int i=down ? 2 : linear ? 4 : 0; i<(up ? 2 : down ? 4 : 8); i++) {
        size_t used = strlen(rows);
        const char *prefix = up || down || linear ? "" : i<2 ? "A>0,\\ " : i<4 ? "A<0,\\ " : "A=0,\\ ";
        snprintf(rows+used,sizeof rows-used,"case %s & %s%s\n",intervals[i],prefix,tests[i]);
    }
    snprintf(text,sizeof text,"certificate quadratic-set\nvariable x\n%s\nquadratic %s\nlinear %s\n"
             "constant %s\ndiscriminant %s\n%s\n%send\n",model,a,b,c,delta,choice,rows);
    const char *position = text, *why = NULL;
    if ((ck_check(&position,&why,100000) == CK_ACCEPTED) == accepted) return 1;
    fprintf(stderr,"Unexpected quadratic set verdict for %s with %s (%s)\n",model,choice,why ? why : "accepted");
    return 0;
}

/* Alterazioni del testo di una soluzione mantenendo corretti tutti i
 * coefficienti, per verificare la rilettura di estremi, segni e dominio. */
static int rejects_layout(const char *roots, const char *apply, const char *interval, const char *guard) {
    char text[512];
    snprintf(text,sizeof text,"certificate quadratic-set\nvariable x\npolynomial-on (^ x 2)\nlower 0\nupper 1\n"
             "quadratic 1\nlinear 0\nconstant 0\ndiscriminant 0\nclosed-sublevel up closed-domain\nroots %s\n"
             "apply %s\ncase %s & %s\ncase \\varnothing & D<0\nend\n",roots,apply,interval,guard);
    const char *p = text, *why = NULL;
    if (ck_check(&p,&why,100000) != CK_ACCEPTED) return 1;
    fprintf(stderr,"Accepted incorrect interval %s with guard %s\n",interval,guard);
    return 0;
}

/* Una parabola orientata in ciascun verso, il caso affine e i due pivot.
 * Un termine cubico nullo in -1,0,1 smaschera una verifica per campioni. */
int main(void) {
    const char *up = "closed-sublevel up all-real", *down = "closed-sublevel down all-real";
    const char *normal = "normal-mean n\nmean x\nvariance x";
    const char *pivot = "closed-sublevel up positive-variance";
    const char *b = "(- (neg (* 2 t)) k)", *c = "(^ t 2)", *d = "(+ (* (* 4 t) k) (^ k 2))";
    int ok = check_set("polynomial (- (^ x 2) 1)","1","0","-1","4",up,1);
    ok &= check_set("polynomial (neg (^ x 2))","-1","0","0","0",down,1);
    ok &= check_set("polynomial (+ (* b x) 2)","0","b","2","(^ b 2)","closed-sublevel linear all-real",1);
    ok &= check_set("polynomial (* a (^ x 2))","a","0","0","0","closed-sublevel cases all-real",1);
    ok &= check_set("polynomial-on (^ x 2)\nlower 0\nupper 1","1","0","0","0","closed-sublevel up closed-domain",1);
    ok &= check_set("polynomial-on (^ x 2)\nlower 0\nupper 1","1","0","0","0",up,0);
    ok &= check_set("polynomial-on (^ x 2)\nlower x\nupper 1","1","0","0","0","closed-sublevel up closed-domain",0);
    ok &= check_set("polynomial-on (^ x 2)\nlower 0\nupper (/ a a)","1","0","0","0","closed-sublevel up closed-domain",0);
    ok &= check_set(normal,"1",b,c,d,pivot,1);
    ok &= check_set("student-contrast 2\nmean (- x 1)\nvariance 0","1","-2","1","0",pivot,1);
    ok &= check_set(normal,"1",b,c,d,up,0);
    ok &= check_set(normal,"1",b,c,d,"open-sublevel up positive-variance",0);
    ok &= check_set(normal,"1",b,c,"(^ k 2)",pivot,0);
    ok &= check_set(normal,"1","(neg (* 2 t))",c,d,pivot,0);
    ok &= check_set("normal-mean 0\nmean x\nvariance x","1",b,c,d,pivot,0);
    ok &= check_set("normal-mean x\nmean x\nvariance x","1",b,c,d,pivot,0);
    ok &= check_set("normal-mean 1\nmean x\nvariance 0","1","(neg (* 2 t))",c,"0",pivot,0);
    ok &= check_set("student-contrast 1\nmean (- x 1)\nvariance 0","1","-2","1","0",pivot,0);
    ok &= check_set("polynomial (* x (- (^ x 2) 1))","0","0","0","0","closed-sublevel linear all-real",0);
    ok &= check_set("polynomial (/ (^ x 3) x)","1","0","0","0",up,0);
    ok &= check_set("polynomial (^ x 2)","(/ a a)","0","0","0",up,0);
    ok &= check_set("polynomial (^ x 2)","1","x","0","0",up,0);
    ok &= check_set("polynomial (* a (^ x 2))","a","0","0","0",up,0);
    ok &= check_set("polynomial (- (^ x 2) 1)","1","0","-1","4",down,0);
    const char *roots = "\\frac{-B\\pm\\sqrt D}{2A}";
    ok &= rejects_layout(roots,"intersection","(r_-,r_+]","D\\ge0");
    ok &= rejects_layout(roots,"intersection","[r_+,r_-]","D\\ge0");
    ok &= rejects_layout(roots,"intersection","[r_-,r_+]","D>0");
    ok &= rejects_layout(roots,"unrestricted","[r_-,r_+]","D\\ge0");
    ok &= rejects_layout("\\frac{B\\pm\\sqrt D}{2A}","intersection","[r_-,r_+]","D\\ge0");
    return !ok;
}
