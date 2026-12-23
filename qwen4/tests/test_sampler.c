/* Campionamento su dati sintetici e, facoltativamente, sui pesi Mistral. */
#include <float.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "qwen4.h"

static int failures;
#define CHECK(c, ...) do { if (!(c)) { failures++; fprintf(stderr, "FAIL %s:%d: ", __FILE__, __LINE__); \
                                       fprintf(stderr, __VA_ARGS__); fputc('\n', stderr); } } while (0)

static q4_candidates cands(const int32_t *id, const float *l, int n) {
    q4_candidates c;
    memset(&c, 0, sizeof c);
    for (int i = 0; i < n; i++) { c.id[i] = id[i]; c.logit[i] = l[i]; }
    c.n = n;
    return c;
}

/* Quattro classi, di cui due congelate: il calcolo diretto controlla la
 * normalizzazione, le differenze finite entrambi i fattori dell'adattatore. */
static void check_sft(void) {
    /* Il quarto token è il terminatore nella risposta corta. Il contesto
     * comune non può nascondere né assorbire una differenza nei dati. */
    int32_t seq_a[] = {7, 4, 8, 1}, seq_b[] = {7, 4, 8, 6, 1};
    q4_tokens a0 = {seq_a, 4, 4}, b0 = {seq_b, 5, 5};
    CHECK(q4_same_context(a0,3,b0,3), "response tokens do not change the prompt");
    CHECK(q4_same_context(a0,4,a0,4), "an unsampled rollout can end at its prefix");
    CHECK(!q4_same_context(a0,3,b0,2), "different context lengths");
    CHECK(!q4_same_context(a0,5,b0,5), "context exceeds available tokens");
    CHECK(!q4_same_context(a0,-1,b0,-1), "negative context size");
    CHECK(!q4_same_context((q4_tokens){.n=1},1,b0,1), "missing context data");
    CHECK(q4_sft_fork(a0,b0,2) == 1, "detect a different end token");
    q4_tokens suffix = { .data = a0.data+2, .n = a0.n-2 };
    CHECK(q4_same_reply(a0,2,suffix,0), "match replies after different prompt lengths");
    CHECK(!q4_same_reply(a0,2,b0,2) && !q4_same_reply(a0,2,suffix,1) &&
          !q4_same_reply(a0,-1,b0,0) && !q4_same_reply(a0,a0.n,b0,b0.n) &&
          !q4_same_reply((q4_tokens){.n=1},0,a0,a0.n-1), "require exact nonempty replies");
    CHECK(q4_sft_fork(a0,b0,3) == 0, "detect immediate alternative");
    CHECK(q4_sft_fork(b0,a0,0) == 3, "detect divergence without prompt");
    CHECK(q4_sft_fork(a0,b0,4) == -1, "reject empty first reply");
    CHECK(q4_sft_fork(b0,a0,4) == -1, "reject empty second reply");
    CHECK(q4_sft_fork(a0,a0,2) == -1, "identical alternatives have no fork");
    CHECK(q4_sft_fork(a0,b0,-1) == -1, "reject negative starting offset");
    b0.n = 3;
    CHECK(q4_sft_fork(a0,b0,2) == -1, "reject an unterminated prefix");
    b0.n = 5;
    seq_b[1] = 9;
    CHECK(!q4_same_context(a0,2,b0,2), "different tool evidence under the same question");
    CHECK(q4_sft_fork(a0,b0,2) == -1, "reject changed evidence before reply");

    enum { R = Q4_SFT_RANK, N = 4*R };
    const float h[] = { .75f, -.5f }, base[] = { .25f, -.7f };
    const float rest = (float)log(exp(.3)+exp(-.2));
    float ab[N] = { 0 }, grad[N] = { 0 }, work[2];
    bool hit;
    double loss = q4_sft_loss(2, 2, h, base, -1, .3f, rest, .3f, ab, work, NULL, &hit);
    CHECK(hit && fabs(loss - (log(exp(.25)+exp(-.7)+exp(.3)+exp(-.2))-.3)) < 1e-6,
          "unseen validation target and unchanged frozen logits");
    for (int j = 0; j < N; j++) ab[j] = (j%7-3)*.125f;
    loss = q4_sft_loss(2, 2, h, base, 1, base[1], rest, .3f, ab, work, grad, &hit);
    CHECK(!hit && isfinite(loss), "active target score");
    /* A parità di peso per risposta, una risposta di un token e una di
     * nove apportano la stessa massa. Anche la miscela conserva il totale. */
    CHECK(q4_sft_token_weight(10, 2, 1, 0) == 1, "token weighting is the default");
    CHECK(q4_sft_token_weight(10, 2, 1, 1) == 5, "short reply normalization");
    CHECK(q4_sft_token_weight(10, 2, 9, 1)*9 == 5, "long reply normalization");
    CHECK(q4_sft_token_weight(7, 1, 7, .5) == 1, "single reply weight");
    CHECK(isnan(q4_sft_token_weight(1, 2, 1, .5)) && isnan(q4_sft_token_weight(10, 2, 10, .5)) &&
          isnan(q4_sft_token_weight(10, 2, 0, .5)) && isnan(q4_sft_token_weight(10, 0, 1, 0)),
          "reject inconsistent turn lengths");
    CHECK(isnan(q4_sft_token_weight(10, 2, 1, -1)) && isnan(q4_sft_token_weight(10, 2, 1, 1.1)) &&
          isnan(q4_sft_token_weight(10, 2, 1, NAN)), "reject invalid turn balances");
    for (int i = 0; i <= 4; i++) {
        double balance = .25*i;
        double a = q4_sft_token_weight(10, 2, 1, balance);
        double b = q4_sft_token_weight(10, 2, 9, balance);
        CHECK(fabs(a+9*b-10) < 1e-12 && a == 1+i, "weight conservation %d", i);
        float actual[N];
        for (int j = 0; j < N; j++) actual[j] = .125f;
        double weighted = q4_sft_weighted_loss(2, 2, h, base, 1, base[1], rest, .3f,
                                             ab, work, actual, &hit, a);
        CHECK(!hit && fabs(weighted-a*loss) < 1e-12, "weighted loss %d", i);
        for (int j = 0; j < N; j++)
            CHECK(fabs(actual[j]-.125-a*grad[j]) < 1e-6, "weighted gradient accumulation %d/%d", i, j);
    }
    CHECK(isnan(q4_sft_weighted_loss(2, 2, h, base, 1, base[1], rest, .3f,
                                     ab, work, NULL, NULL, NAN)), "reject nonfinite loss weight");
    for (int j = 0; j < N; j++) {
        float old = ab[j];
        ab[j] = old+.001f;
        double plus = q4_sft_loss(2, 2, h, base, 1, base[1], rest, .3f, ab, work, NULL, NULL);
        ab[j] = old-.001f;
        double minus = q4_sft_loss(2, 2, h, base, 1, base[1], rest, .3f, ab, work, NULL, NULL);
        ab[j] = old;
        CHECK(fabs((plus-minus)/.002-grad[j]) < .00025, "SFT gradient %d", j);
    }

    /* I due token di validazione possono essere entrambi congelati,
     * oppure avere soltanto uno dei due logit corretto dalla proiezione. */
    const float logits[] = { -3.f, 2.f };
    CHECK(q4_sft_fork_margin(logits, 2, 1, NAN, 0, NAN) == 5., "active preference margin");
    CHECK(q4_sft_fork_margin(logits, 2, -1, 1.f, 1, NAN) == -1., "preferred token frozen");
    CHECK(q4_sft_fork_margin(logits, 2, 0, NAN, -1, -3.f) == 0., "local tie with frozen alternative");
    CHECK(q4_sft_fork_margin(logits, 2, -1, 4.f, -1, 6.f) == -2., "two distinct frozen tokens");
    CHECK(isnan(q4_sft_fork_margin(logits, 2, 1, 0, 1, 0)), "reject identical active rows");
    CHECK(isnan(q4_sft_fork_margin(logits, 2, 2, 0, 0, 0)), "reject invalid row");
    CHECK(isnan(q4_sft_fork_margin(logits, 2, 0, 0, -1, NAN)), "reject invalid frozen alternative");

    /* Al bivio confrontiamo la probabilità condizionata calcolata dalla
     * softmax completa. Poi perturbiamo A e B, anche con una riga fissa. */
    for (int other = -1; other <= 0; other++) {
        double good = q4_sft_loss(2, 2, h, base, 1, base[1], rest, .3f, ab, work, NULL, NULL);
        double bad = q4_sft_loss(2, 2, h, base, other, .3f, rest, .3f, ab, work, NULL, NULL);
        for (int j = 0; j < N; j++) grad[j] = .125f;
        double local = q4_choice_loss(2, 2, h, base, 1, other, .3f, ab, work, grad, 0);
        CHECK(fabs(local-log1p(exp(good-bad))) < 1e-6, "conditional token probability %d", other);
        for (int j = 0; j < N; j++) CHECK(grad[j] == .125f, "zero local weight %d", j);
        q4_choice_loss(2, 2, h, base, 1, other, .3f, ab, work, grad, .75);
        for (int j = 0; j < N; j++) {
            float old = ab[j];
            ab[j] = old+.001f;
            double plus = q4_choice_loss(2, 2, h, base, 1, other, .3f, ab, work, NULL, 0);
            ab[j] = old-.001f;
            double minus = q4_choice_loss(2, 2, h, base, 1, other, .3f, ab, work, NULL, 0);
            ab[j] = old;
            CHECK(fabs(.125+.75*(plus-minus)/.002-grad[j]) < .00025, "choice gradient %d/%d", other, j);
        }
    }
    CHECK(isnan(q4_choice_loss(2, 2, h, base, 1, 1, 0, ab, work, NULL, 1)), "reject identical choices");
    CHECK(isnan(q4_choice_loss(2, 2, h, base, 1, 2, 0, ab, work, NULL, 1)), "reject out-of-range choice");
    CHECK(isnan(q4_choice_loss(2, 2, h, base, 1, -1, NAN, ab, work, NULL, 1)), "reject invalid frozen logit");
    CHECK(isnan(q4_choice_loss(2, 2, h, base, 1, 0, 0, ab, work, NULL, -1)), "reject negative weight");

    /* I denominatori delle due softmax si cancellano nel rapporto fra le
     * due assegnazioni. Una sola preferenza corretta non basta per entrambe. */
    const float h2[] = { -.25f, .5f }, base2[] = { 2, -1 };
    q4_choice_input x = {h,base,1,0,NAN,NAN}, y = {h2,base2,0,1,NAN,NAN};
    float zero[N] = {0};
    double margin;
    bool both;
    loss = q4_swap_loss(2,2,x,y,zero,work,NULL,0,&margin,&both);
    CHECK(!both && fabs(margin-2.05) < 1e-6 && fabs(loss-log1p(exp(-2.05))) < 1e-6,
          "joint assignment is correct despite one wrong local choice");
    CHECK(q4_swap_loss(2,2,y,x,zero,work,NULL,0,NULL,NULL) == loss, "swap symmetry");
    q4_choice_input tie = {h,base,0,1,NAN,NAN};
    CHECK(q4_swap_loss(2,2,x,tie,ab,work,NULL,0,&margin,&both) == log(2.) && !both && margin == 0,
          "a shared preference cancels");
    q4_choice_input frozen = {h,base,-1,0,3,NAN}, other_frozen = {h2,base2,0,-1,NAN,-1};
    CHECK(isfinite(q4_swap_loss(2,2,frozen,other_frozen,zero,work,NULL,0,&margin,&both)) &&
          both && margin == 5.75, "evaluate a frozen token without updating it");
    CHECK(isnan(q4_swap_loss(2,2,frozen,other_frozen,ab,work,grad,1,NULL,NULL)) &&
          isnan(q4_swap_loss(2,2,x,x,ab,work,NULL,0,NULL,NULL)) &&
          isnan(q4_swap_loss(2,2,x,y,ab,work,NULL,-1,NULL,NULL)) &&
          isnan(q4_swap_loss(2,2,x,y,ab,NULL,NULL,0,NULL,NULL)), "invalid reciprocal choices");
    for (int j = 0; j < N; j++) grad[j] = .125f;
    q4_swap_loss(2,2,x,y,ab,work,grad,0,NULL,NULL);
    for (int j = 0; j < N; j++) CHECK(grad[j] == .125f, "zero swap weight %d", j);
    q4_swap_loss(2,2,x,y,ab,work,grad,.75,NULL,NULL);
    for (int j = 0; j < N; j++) {
        float old = ab[j];
        ab[j] = old+.001f;
        double plus = q4_swap_loss(2,2,x,y,ab,work,NULL,0,NULL,NULL);
        ab[j] = old-.001f;
        double minus = q4_swap_loss(2,2,x,y,ab,work,NULL,0,NULL,NULL);
        ab[j] = old;
        CHECK(fabs(.125+.75*(plus-minus)/.002-grad[j]) < .00025, "joint gradient %d", j);
    }
}

/* Per stringhe brevi l'oracolo conserva l'intera tabella dei costi.
 * La prova delle maschere comprende anche la prima posizione dopo
 * una cancellazione e due modifiche separate dallo stesso contesto. */
static void check_edit_balance(void) {
    int32_t a[8], b[8];
    uint8_t mask[8];
    for (int n = 0; n <= 6; n++) for (int m = 1; m <= 6; m++)
    for (int u = 0; u < (1<<n); u++) for (int v = 0; v < (1<<m); v++) {
        int cost[7][7];
        for (int i = 0; i < n; i++) a[i] = (u>>i)&1;
        for (int j = 0; j < m; j++) b[j] = (v>>j)&1;
        for (int i = 0; i <= n; i++) for (int j = 0; j <= m; j++) {
            if (!i || !j) cost[i][j] = i+j;
            else {
                int gap = 1 + (cost[i-1][j] < cost[i][j-1] ? cost[i-1][j] : cost[i][j-1]);
                int diagonal = cost[i-1][j-1] + (a[i-1] != b[j-1]);
                cost[i][j] = gap < diagonal ? gap : diagonal;
            }
        }
        memset(mask, 7, sizeof mask);
        int d = q4_sft_edit_mask(a,n,b,m,mask);
        CHECK(d == cost[n][m] && mask[m] == 7, "edit distance and bounds");
        int k = 0;
        for (int j = 0; j < m; j++) k += mask[j];
        CHECK(k <= d && k >= m-n && ((k == 0) == (d == 0)), "edit coverage");
        for (int p = 0; p <= 4; p++) {
            double sum = 0;
            for (int j = 0; j < m; j++) {
                double w = q4_sft_edit_weight(m,k,mask[j],p*.25);
                CHECK(w >= 0 && (p || w == 1), "edit weight range");
                sum += w;
            }
            CHECK(fabs(sum-m) < 1e-12, "unchanged total weight");
        }
    }
    int32_t x[] = {7,8,2,3,4,9}, y[] = {7,2,3,6,9};
    CHECK(q4_sft_edit_mask(x,6,y,5,mask)==2 && !memcmp(mask,(uint8_t[]){0,1,0,1,0},5),
          "delete then substitute");
    CHECK(q4_sft_edit_mask(y,5,x,6,mask)==2 && !memcmp(mask,(uint8_t[]){0,1,0,0,1,0},6),
          "insert then substitute");
    CHECK(q4_sft_edit_mask(x,6,x,4,mask)==2 && !memcmp(mask,(uint8_t[]){0,0,0,1},4),
          "deletion at the end");
    CHECK(q4_sft_edit_mask(x,6,x,6,mask)==0 && !memcmp(mask,(uint8_t[6]){0},6),
          "equal input and target");
    CHECK(q4_sft_edit_mask(NULL,0,y,5,mask)==5 && !memcmp(mask,(uint8_t[]){1,1,1,1,1},5),
          "insert into empty input");
    CHECK(q4_sft_edit_mask(NULL,1,y,5,mask)<0 && q4_sft_edit_mask(x,6,y,0,mask)<0 &&
          q4_sft_edit_mask(x,6,y,5,NULL)<0, "invalid edit inputs");
    CHECK(isnan(q4_sft_edit_weight(0,0,false,0)) && isnan(q4_sft_edit_weight(3,4,true,.5)) &&
          isnan(q4_sft_edit_weight(3,1,true,NAN)) && isnan(q4_sft_edit_weight(3,0,false,1.1)),
          "invalid edit weights");
}

/* Enumeriamo tutte le coppie di prestazioni su piccoli insiemi.
 * La media delle frazioni è un oracolo separato dal confronto intero.
 * Un successo in meno può anche rappresentare un pareggio. */
static void check_route_selection(void) {
    for (int c = 1; c <= 8; c++) for (int t = 1; t <= 8; t++) {
        q4_sft_validation base = {c,t,0,0,1.0};
        for (int a = 0; a <= c; a++) for (int b = 0; b <= t; b++) {
            q4_sft_validation best = {c,t,a,b,.6};
            for (int i = 0; i <= c; i++) for (int j = 0; j <= t; j++) {
                q4_sft_validation x = {c,t,i,j,.7};
                double gap = ((double)i/c + (double)j/t) - ((double)a/c + (double)b/t);
                CHECK(q4_sft_prefer_route(base,best,x) == (gap > 1e-10), "balanced route gain");
                x.nll = .5;
                CHECK(q4_sft_prefer_route(base,best,x) == (gap > -1e-10), "validation loss tie-break");
            }
        }
    }
    q4_sft_validation base = {3,20,1,16,1};
    CHECK(!q4_sft_prefer_route(base,base,(q4_sft_validation){3,20,3,15,.5}), "protect text");
    CHECK(!q4_sft_prefer_route(base,base,(q4_sft_validation){3,20,0,20,.5}), "protect calls");
    CHECK(!q4_sft_prefer_route(base,base,(q4_sft_validation){3,20,3,20,1}), "strict loss gate");
    CHECK(!q4_sft_prefer_route(base,base,(q4_sft_validation){3,20,3,20,NAN}), "finite loss");
    CHECK(!q4_sft_prefer_route(base,base,(q4_sft_validation){3,21,3,20,.4}), "fixed split");
    CHECK(!q4_sft_prefer_route(base,base,(q4_sft_validation){3,20,4,20,.4}), "invalid count");
    CHECK(!q4_sft_prefer_route(base,base,(q4_sft_validation){0,20,0,20,.4}), "missing class");
    q4_sft_validation large = {1000000000,1000000000,999999999,999999999,1};
    q4_sft_validation next = large;
    next.opened++;
    next.nll = .9;
    CHECK(q4_sft_prefer_route(large,large,next), "wide class products");
    CHECK(!q4_sft_prefer_route(large,next,next), "prefer earlier epoch on exact tie");
}

/* Tre logit modificabili e due congelati. Confrontiamo la probabilità
 * binaria con il rapporto esplicito su tutte e cinque le classi, anche
 * quando le due righe congelate insieme battono il miglior token. */
static void check_route(void) {
    /* A parità di peso complessivo la classe meno frequente riceve più
     * peso per turno. Verifichiamo tutte le partizioni non vuote. */
    for (int n = 2; n < 48; n++) for (int calls = 1; calls < n; calls++) {
        double call = q4_sft_token_weight(n, 2, calls, 1);
        double text = q4_sft_token_weight(n, 2, n-calls, 1);
        CHECK(fabs(calls*call-n*.5) < 1e-12 && fabs((n-calls)*text-n*.5) < 1e-12,
              "equal class mass %d/%d", calls, n);
        CHECK(q4_sft_token_weight(n,2,calls,0) == 1 && q4_sft_token_weight(n,2,n-calls,0) == 1,
              "equal reply mass %d/%d", calls, n);
    }
    enum { R = Q4_SFT_RANK, N = 5*R };
    const float h[] = { .75f, -.5f }, base[] = { -.25f, .5f, -.75f };
    const float rest = (float)log(exp(.3)+exp(.2));
    float ab[N] = { 0 }, g[N], work[3];
    double gap;
    double value = q4_sft_route_loss(2, 3, h, base, 1, true, rest, .3f, ab, work, NULL, 0, &gap);
    double p = exp(.5)/(exp(.5)+exp(-.25)+exp(-.75)+exp(.3)+exp(.2));
    CHECK(fabs(value+log(p)) < 1e-6 && fabs(gap-.2) < 1e-6, "frozen winner and total mass");
    value = q4_sft_route_loss(2, 3, h, base, 0, false, rest, .3f, ab, work, NULL, 0, &gap);
    p = exp(-.25)/(exp(.5)+exp(-.25)+exp(-.75)+exp(.3)+exp(.2));
    CHECK(fabs(value+log1p(-p)) < 1e-6 && gap == -.75, "all other tokens count as text");
    for (int j = 0; j < N; j++) ab[j] = (j%7-3)*.125f;
    for (int want = 0; want <= 1; want++) {
        for (int j = 0; j < N; j++) g[j] = .125f;
        value = q4_sft_route_loss(2, 3, h, base, 1, want, rest, .3f, ab, work, g, 0, NULL);
        for (int j = 0; j < N; j++) CHECK(g[j] == .125f, "zero route weight %d", j);
        CHECK(value == q4_sft_route_loss(2, 3, h, base, 1, want, rest, .3f, ab, work, g, .75, NULL),
              "unchanged reported route loss %d", want);
        for (int j = 0; j < N; j++) {
            float old = ab[j];
            ab[j] = old+.001f;
            double plus = q4_sft_route_loss(2, 3, h, base, 1, want, rest, .3f, ab, work, NULL, 0, NULL);
            ab[j] = old-.001f;
            double minus = q4_sft_route_loss(2, 3, h, base, 1, want, rest, .3f, ab, work, NULL, 0, NULL);
            ab[j] = old;
            CHECK(fabs(.125+.75*(plus-minus)/.002-g[j]) < .00025, "route gradient %d/%d", want, j);
        }
    }
    /* Gli esponenziali non devono annullare la classe minoritaria prima
     * di averne calcolato la perdita, neppure con uno scarto enorme. */
    memset(ab, 0, sizeof ab);
    const float far[] = { -1000.f, 1000.f };
    for (int i = 0; i <= 1; i++) {
        double x = q4_sft_route_loss(2, 2, h, far, i, !i, -INFINITY, -INFINITY, ab, work, NULL, 0, &gap);
        CHECK(x == 2000 && gap == (i ? 2000 : -2000), "stable saturated route %d", i);
    }
    CHECK(q4_sft_route_loss(2, 1, h, base, 0, true, -.25f, -.25f, ab, work, NULL, 0, &gap) == log(2.) &&
          gap == 0, "tie with a single frozen competitor");
    CHECK(isnan(q4_sft_route_loss(2, 1, h, base, 0, true, -INFINITY, -INFINITY, ab, work, NULL, 0, NULL)) &&
          isnan(q4_sft_route_loss(2, 3, h, base, 3, false, rest, .3f, ab, work, NULL, 0, NULL)) &&
          isnan(q4_sft_route_loss(2, 3, h, base, 1, true, rest, .3f, ab, work, g, -1, NULL)) &&
          isnan(q4_sft_route_loss(2, 3, h, base, 1, false, .1f, .3f, ab, work, NULL, 0, NULL)),
          "reject impossible competitors, rows, weights and frozen mass");
}

/* Verifichiamo il confronto fra due prefissi diversi sia con rapporti
 * calcolati a mano sia perturbando tutte le componenti di A e B. */
static void check_evidence(void) {
    enum { N = 5*Q4_SFT_RANK };
    const float h[] = { .25f, -.75f }, h2[] = { -.625f, .5f };
    const float a[] = { -.5f, 1.f, -.25f }, b[] = { -.25f, -.5f, 0.f };
    const float z[] = { -1000.f, 1000.f }, y[] = { 1000.f, -1000.f };
    float ab[N] = { 0 }, g[N], work[3];
    q4_route_input call = { h, a, .25f, .25f }, text = { h2, b, -INFINITY, -INFINITY };
    bool both;
    double margin;
    double expected = 1.5-log(exp(-.5)+exp(-.25)+exp(.25))+log(exp(-.25)+1);
    double loss = q4_evidence_loss(2, 3, 1, call, text, ab, work, NULL, 0, &margin, &both);
    CHECK(fabs(margin-expected)<1e-6 && both && fabs(loss-log1p(exp(-expected)))<1e-6,
          "order and correct greedy choices across different contexts");
    q4_route_input wrong = { h, a, 2, 2 };
    loss = q4_evidence_loss(2, 3, 1, wrong, text, ab, work, NULL, 0, &margin, &both);
    CHECK(margin < 0 && !both && loss > log(2.), "a strong frozen competitor reverses the order");
    wrong.rest = wrong.largest = 1.5f;
    loss = q4_evidence_loss(2, 3, 1, wrong, text, ab, work, NULL, 0, &margin, &both);
    CHECK(margin > 0 && !both && loss < log(2.), "ordering alone is insufficient");
    CHECK(q4_evidence_loss(2, 3, 1, call, call, ab, work, NULL, 0, &margin, &both) == log(2.) &&
          margin == 0 && !both, "identical evidence has no preference");
    q4_route_input high = { h, z, -INFINITY, -INFINITY }, low = { h2, y, -INFINITY, -INFINITY };
    CHECK(q4_evidence_loss(2, 2, 1, low, high, ab, work, NULL, 0, &margin, &both) == 4000 &&
          margin == -4000 && !both, "stable opposing saturated decisions");
    CHECK(q4_evidence_loss(2, 2, 1, high, low, ab, work, NULL, 0, &margin, &both) == 0 &&
          margin == 4000 && both, "stable saturated correct decisions");
    for (int j = 0; j < N; j++) { ab[j] = .125f*(j%7-3); g[j] = .25f; }
    loss = q4_evidence_loss(2, 3, 1, call, text, ab, work, g, 0, NULL, NULL);
    for (int j = 0; j < N; j++) CHECK(g[j] == .25f, "zero evidence weight %d", j);
    CHECK(q4_evidence_loss(2, 3, 1, call, text, ab, work, g, .75, NULL, NULL) == loss,
          "evidence weights leave reported loss unchanged");
    for (int j = 0; j < N; j++) {
        float old = ab[j];
        ab[j] = old+.001f;
        double plus = q4_evidence_loss(2, 3, 1, call, text, ab, work, NULL, 0, NULL, NULL);
        ab[j] = old-.001f;
        double minus = q4_evidence_loss(2, 3, 1, call, text, ab, work, NULL, 0, NULL, NULL);
        ab[j] = old;
        CHECK(fabs(.25+.75*(plus-minus)/.002-g[j]) < .00025, "evidence gradient %d", j);
    }
    CHECK(isnan(q4_evidence_loss(2,3,1,call,text,ab,work,g,-1,NULL,NULL)) &&
          isnan(q4_evidence_loss(2,3,3,call,text,ab,work,g,1,NULL,NULL)) &&
          isnan(q4_evidence_loss(2,3,1,call,(q4_route_input){0},ab,work,g,1,NULL,NULL)),
          "reject invalid evidence comparisons");
}

/* Il riferimento resta fisso. Il rapporto diretto delle probabilità
 * verifica il segno e le differenze finite controllano la derivata. */
static void check_preferences(void) {
    double weight = -1;
    CHECK(q4_training_value("0", false, &weight) && weight == 0, "supervised control");
    CHECK(q4_training_value("2.5e-2", false, &weight) && weight == .025, "fractional preference weight");
    CHECK(!q4_training_value("-1", false, &weight) && !q4_training_value("nan", false, &weight) &&
          !q4_training_value("inf", false, &weight) && !q4_training_value("1x", false, &weight) &&
          !q4_training_value("", false, &weight) && !q4_training_value("1e500", false, &weight) &&
          weight == .025, "invalid preferences leave the last valid weight unchanged");
    CHECK(!q4_training_value("0", true, &weight) && !q4_training_value("1e-80", true, &weight) &&
          !q4_training_value("1e70", true, &weight) && weight == .025, "reject unrepresentable Adam rate");
    CHECK(q4_training_value("1e-4", true, &weight) && weight == .0001, "positive Adam rate");
    CHECK(q4_dialogue_turns("6x-3=0") == 0, "ordinary prompt");
    CHECK(q4_dialogue_turns("@dialogue\tFind a limit\tWhich one?\t@user\tThe previous ratio") == 1, "one prior turn");
    CHECK(q4_dialogue_turns("@dialogue\tA\tB\tC\tD\t@user\tE") == 2, "two prior turns");
    CHECK(q4_dialogue_turns("@dialogue\tA\tB\t@user\tC\ttext\tanswer") < 0, "reject labelled dialogue in RL");
    CHECK(q4_dialogue_turns("@dialogue\tA\tB\tC") < 0, "missing user marker");
    CHECK(q4_dialogue_turns("@dialogue\tA\t@user\tC") < 0, "unpaired prior user");
    CHECK(q4_dialogue_turns("@dialogue\tA\tB\t@user\t  ") < 0, "empty final message");
    CHECK(q4_dialogue_turns("input\texplain\tanswer") < 0, "reject unmarked label leakage");
    CHECK(q4_dialogue_turns("@dialogue\tquestion\tanswer") < 0, "missing final question");
    CHECK(q4_dialogue_turns("@dialogue\ta\t   \t@user\tb") < 0, "missing historical reply");
    CHECK(q4_dialogue_turns("@dialogue\ta\tb\t@user\tc\t") < 0, "extra tab");
    CHECK(q4_dialogue_turns("@dialogue\tA\t@solve\texplain\tS\tB\t@user\tC") == 1,
          "past solver exchange");
    CHECK(q4_dialogue_turns("@dialogue\tA\tB\tC\t@solve\tprogram\tP\tD\tE\t@solve\tdecide\tS\tF\t@user\tG") == 3,
          "mixed exchanges with multiple prior results");
    CHECK(q4_dialogue_turns("@dialogue\tA\t@solve\ttext\tS\tB\t@user\tC") < 0,
          "no supplied verdict as a historical tool message");
    CHECK(q4_dialogue_turns("@dialogue\tA\t@solve\tother\tS\tB\t@user\tC") < 0,
          "only local solver modes in history");
    CHECK(q4_dialogue_turns("@dialogue\tA\t@solve\texplain\t  \tB\t@user\tC") < 0,
          "reject empty historical statement");
    CHECK(q4_dialogue_turns("@dialogue\tA\t@solve\texplain\tS\t@user\tC") < 0,
          "past solver exchange requires a prior assistant answer");
    CHECK(q4_dialogue_turns("@dialogue\tA\t@solve\tdecide\tS\tB\t@user\tC\ttext\tD") < 0,
          "no future target in historical RL prompt");
    CHECK(q4_dialogue_turns("@dialogue\tA\t@solve\texplain\t@user\tB\t@user\tC") < 0,
          "reject reserved marker in historical statement");
    CHECK(q4_dialogue_turns("@dialogue\tA\t@solve\tdecide\tS") < 0, "truncated historical call");
    /* I tentativi respinti fanno parte dello stesso scambio. La storia
     * deve comunque includere il risultato e il messaggio già mostrato. */
    CHECK(q4_dialogue_turns("@dialogue\tA\t@failed\tprogram\tP\t@solve\tprogram\tQ\tB\t@user\tC") == 1,
          "previous repaired call counts as a single turn");
    CHECK(q4_dialogue_turns("@dialogue\tA\t@failed\texplain\tP\t@failed\tdecide\tQ\t@solve\texplain\tR\tB\tD\tE\t@user\tC") == 2,
          "multiple rejected attempts followed by a plain exchange");
    CHECK(q4_dialogue_turns("@dialogue\tA\t@failed\tdecide\tP\tB\t@user\tC") < 0,
          "a prior rejected call needs a checked correction");
    CHECK(q4_dialogue_turns("@dialogue\tA\t@failed\tdecide\tP\t@user\tC") < 0,
          "a new message cannot end the repair history");
    CHECK(q4_dialogue_turns("@dialogue\tA\t@failed\texplain\t@solve\tdecide\tQ\tB\t@user\tC") < 0,
          "the correction marker cannot stand in for the failed statement");
    CHECK(q4_dialogue_turns("@dialogue\tA\t@failed\ttext\tB\t@solve\tdecide\tQ\tB\t@user\tC") < 0,
          "only local solver calls can precede a historical correction");
    CHECK(q4_dialogue_turns("@dialogue\tA\t@solve\tdecide\tP\t@failed\tdecide\tQ\tB\t@user\tC") < 0,
          "a prior result requires an answer before more calls");
    CHECK(q4_dialogue_turns("@dialogue\tq\ta\t@user\tu\ritem") < 0, "embedded line break");
    /* Un confronto tra adattatori deve lasciare fuori l'esito atteso. */
    {
        char plain[] = "Check this\tprogram\tP", *mode = NULL, *statement = NULL;
        CHECK(q4_extract_evidence(plain, &mode, &statement) && !strcmp(plain, "Check this") &&
              !strcmp(mode, "program") && !strcmp(statement, "P"), "single probe call");
        char history[] = "@dialogue\tA\t@solve\tdecide\tS\tB\t@user\tC\texplain\tT";
        CHECK(q4_extract_evidence(history, &mode, &statement) && q4_dialogue_turns(history) == 1 &&
              !strcmp(mode, "explain") && !strcmp(statement, "T"), "preserve earlier calls in probe input");
        char leak[] = "A\texplain\tS\ttext\tanswer", extra[] = "A\tprogram\tP\tdecide\tS";
        char blank[] = "A\tdecide\t  ", missing[] = "A\tdecide", split[] = "A\tdecide\tS\nB";
        CHECK(!q4_extract_evidence(leak, &mode, &statement) && !strcmp(leak, "A\texplain\tS\ttext\tanswer"),
              "reject a supervised target in probe input");
        CHECK(!q4_extract_evidence(extra, &mode, &statement) && !strcmp(extra, "A\tprogram\tP\tdecide\tS"),
              "reject a second current call and restore the row");
        CHECK(!q4_extract_evidence(blank, &mode, &statement) && !q4_extract_evidence(missing, &mode, &statement) &&
              !q4_extract_evidence(split, &mode, &statement) && !strcmp(statement, "T"),
              "invalid probe evidence leaves outputs unchanged");
    }
    /* La richiesta iniziale e la correzione sono due chiamate distinte.
     * I loro due esiti vanno ricostruiti, senza accettare etichette. */
    {
        q4_evidence_fields f = { 0 };
        char chain[] = "A\t@retry\tprogram\tP\tprogram\tQ";
        CHECK(!q4_followup_fields(chain, Q4_ADAPTER_REPAIR, &f) &&
              !q4_followup_fields(chain, Q4_ADAPTER_CALL, &f), "reject future repair outcome in earlier phases");
        CHECK(q4_followup_fields(chain, Q4_ADAPTER_ANSWER, &f) && !strcmp(chain, "A") &&
              f.prior_phase == Q4_ADAPTER_REPAIR && !strcmp(f.prior_mode, "program") && !strcmp(f.prior_statement, "P") &&
              !strcmp(f.mode, "program") && !strcmp(f.statement, "Q"), "recover both calls and strip the prompt key");
        char past[] = "@dialogue\tA\tB\t@user\tC\t@retry\tdecide\tD\texplain\tE";
        char both[] = "@dialogue\tA\t@failed\tdecide\tP\t@solve\tdecide\tQ\tB\t@user\tC\t@retry\tdecide\tD\texplain\tE";
        CHECK(q4_followup_fields(both, Q4_ADAPTER_ANSWER, &f) && q4_dialogue_turns(both) == 1 &&
              !strcmp(f.prior_statement, "D") && !strcmp(f.statement, "E"),
              "distinguish past repairs from the current correction");
        CHECK(q4_followup_fields(past, Q4_ADAPTER_ANSWER, &f) && !strcmp(past, "@dialogue\tA\tB\t@user\tC") &&
              !strcmp(f.prior_mode, "decide") && !strcmp(f.mode, "explain"), "dialogue before failed call");
        char revised[] = "X\t@recheck\tdecide\tP\texplain\tQ";
        CHECK(!q4_followup_fields(revised, Q4_ADAPTER_REPAIR, &f) &&
              !q4_followup_fields(revised, Q4_ADAPTER_CALL, &f), "prevent exposure of a future checked correction");
        CHECK(q4_followup_fields(revised, Q4_ADAPTER_ANSWER, &f) && !strcmp(revised, "X") &&
              f.prior_phase == Q4_ADAPTER_ANSWER && !strcmp(f.prior_mode, "decide") &&
              !strcmp(f.prior_statement, "P") && !strcmp(f.statement, "Q"),
              "distinguish an established result on another statement from syntax failure");
        /* Il marcatore di revisione è consentito solo nel bersaglio
         * supervisionato e non costituisce una modalità dello strumento. */
        CHECK(!strcmp(q4_answer_target("text", "P", "A"), "text") &&
              !strcmp(q4_answer_target("revise-explain", "P", "Q"), "explain") &&
              !strcmp(q4_answer_target("revise-decide", "P", "Q"), "decide") &&
              !strcmp(q4_answer_target("revise-program", "P", "Q"), "program"),
              "reviewed corrections use ordinary solver modes");
        CHECK(!q4_answer_target("explain", "P", "Q") && !q4_answer_target("revise-text", "P", "Q") &&
              !q4_answer_target("revise-explain", "P", "P") && !q4_answer_target("revise-program", "P", "  ") &&
              !q4_answer_target("revise-other", "P", "Q") && !q4_answer_target(NULL, "P", "Q"),
              "reject unmarked, unrelated, empty and repeated tool targets");
        char direct[] = "A\tdecide\tD";
        CHECK(q4_followup_fields(direct, Q4_ADAPTER_ANSWER, &f) && !f.prior_mode && !f.prior_statement &&
              f.prior_phase == Q4_ADAPTER_OFF &&
              !strcmp(f.statement, "D"), "plain evidence has no stale rejection");
        char bad[][96] = { "A\t@recheck\tdecide\tD\texplain\tD", "A\t@recheck\tdecide\tD\ttext\tanswer",
            "A\t@retry\tdecide\tD", "A\t@retry\tdecide\t \texplain\tE",
            "A\t@retry\ttext\tD\texplain\tE", "A\t@retry\tdecide\tD\ttext\tanswer",
            "A\t@retry\tdecide\tD\texplain\tE\ttext\tanswer", "A\t@retry\tdecide\tD\texplain\t",
            "A\tB\t@retry\tdecide\tD\tdecide\tE", "A\t@retry\tdecide\tD\t@retry\tdecide\tF\tdecide\tE" };
        for (size_t i = 0; i < sizeof bad / sizeof *bad; i++) {
            char original[sizeof *bad];
            strcpy(original, bad[i]);
            CHECK(!q4_followup_fields(bad[i], Q4_ADAPTER_ANSWER, &f) && !strcmp(original, bad[i]) &&
                  !f.prior_mode && !strcmp(f.statement, "D"), "reject malformed retry record without mutating input");
        }
    }
    double slope = 0;
    const double beta = .1;
    double same = q4_preference_loss(-13., -13., beta, &slope);
    CHECK(fabs(same-log(2.)) < 1e-14 && fabs(slope-.05) < 1e-14, "neutral reference");
    const double chosen = .12*.3, rejected = .8*.2*.25;
    const double ref_chosen = .2*.4, ref_rejected = .6*.2*.5;
    double diff = log(rejected)-log(chosen), ref = log(ref_rejected)-log(ref_chosen);
    double observed = q4_preference_loss(diff, ref, beta, &slope);
    double expected = log1p(pow((rejected/chosen)/(ref_rejected/ref_chosen), beta));
    CHECK(fabs(observed-expected) < 1e-13, "full response log ratios");
    double up = q4_preference_loss(diff+1e-5, ref, beta, NULL);
    double down = q4_preference_loss(diff-1e-5, ref, beta, NULL);
    CHECK(down < observed && up > observed && fabs((up-down)/2e-5-slope) < 1e-9, "preference gradient sign");
    CHECK(q4_preference_loss(100000., 0, beta, &slope) == 10000. && slope == beta, "large negative margin");
    CHECK(q4_preference_loss(-100000., 0, beta, &slope) == 0. && slope == 0., "large positive margin");
    CHECK(isnan(q4_preference_loss(0, NAN, beta, NULL)), "reject invalid reference");
    CHECK(isnan(q4_preference_loss(0, 0, 0, NULL)), "reject invalid scaling");
}

/* La base non deve contenere il voto della risposta corrente. Un gruppo
 * con tutti i voti uguali non produce alcun gradiente. */
static void check_policy_gradient(void) {
    double grade = 0;
    CHECK(q4_rl_read_grade("000000000000000a\t-0.25\tDomain omitted", 10, &grade) && grade == -.25, "signed grade");
    CHECK(!q4_rl_read_grade("000000000000000a\t1\tValid", 11, &grade), "reject stale reward ID");
    CHECK(!q4_rl_read_grade("000000000000000a\t1\t  ", 10, &grade), "reject blank rationale");
    CHECK(!q4_rl_read_grade("000000000000000a\t\t1\tUnexpected", 10, &grade), "reject shifted columns");
    CHECK(!q4_rl_read_grade("000000000000000a\tnan\tInvalid", 10, &grade), "reject NaN grade");
    CHECK(!q4_rl_read_grade("0", 0, &grade) && grade == -.25, "invalid grades leave the result untouched");
    double adv[3], rewards[] = { -1, .5, 1 };
    CHECK(q4_rl_advantages(rewards, 3, adv), "valid reward group");
    CHECK(adv[0] == -1.75 && adv[1] == .5 && adv[2] == 1.25, "leave-one-out baseline");
    /* A parità delle altre risposte, il voto corrente meno il vantaggio
     * deve restare costante anche quando il voto corrente cambia. */
    CHECK(q4_rl_mixed_advantages(rewards, 3, adv, .25) && adv[0] == -1.5625 &&
          adv[1] == .5 && adv[2] == 1.1875, "partial reward baseline");
    rewards[0] = 1;
    CHECK(q4_rl_mixed_advantages(rewards, 3, adv, .25) && adv[0] == .4375,
          "the baseline excludes the current action");
    CHECK(q4_rl_mixed_advantages(rewards, 3, adv, 1) && !memcmp(rewards, adv, sizeof adv),
          "full raw rewards");
    CHECK(!q4_rl_mixed_advantages(rewards, 3, adv, 1.01) &&
          !q4_rl_mixed_advantages(rewards, 3, adv, -1) &&
          !q4_rl_mixed_advantages(rewards, 3, adv, NAN), "reject invalid reward mixes");
    CHECK(!q4_rl_advantages(rewards, 1, adv), "a single response has no baseline");
    rewards[0] = rewards[1] = 1;
    CHECK(q4_rl_advantages(rewards, 3, adv) && !adv[0] && !adv[1] && !adv[2], "tied rewards");
    CHECK(q4_rl_mixed_advantages(rewards, 3, adv, .125) &&
          adv[0] == .125 && adv[1] == .125 && adv[2] == .125, "equal positive rewards");
    rewards[0] = rewards[1] = rewards[2] = -1;
    CHECK(q4_rl_mixed_advantages(rewards, 3, adv, .125) &&
          adv[0] == -.125 && adv[1] == -.125 && adv[2] == -.125, "equal negative rewards");
    rewards[0] = rewards[1] = rewards[2] = 0;
    CHECK(q4_rl_mixed_advantages(rewards, 3, adv, .125) &&
          !adv[0] && !adv[1] && !adv[2], "neutral rewards remain neutral");
    rewards[2] = NAN;
    CHECK(!q4_rl_advantages(rewards, 3, adv), "reject NaN rewards");
    rewards[2] = 1.01;
    CHECK(!q4_rl_advantages(rewards, 3, adv), "reject rewards outside the scale");

    /* Espansione diretta delle classi aggregate. Una traslazione anche
     * grande dei logit non cambia le due distribuzioni. */
    const float a[] = { 0, 1, -2, 3 }, b[] = { 1, -1, -2, 3 };
    const float rest = (float)log(exp(-2)+exp(3));
    double p = 0, q = 0, exact = 0;
    for (int j = 0; j < 4; j++) { p += exp(a[j]); q += exp(b[j]); }
    for (int j = 0; j < 4; j++) exact += exp(a[j])/p * log((exp(a[j])/p)/(exp(b[j])/q));
    CHECK(fabs(q4_rl_kl(2, a, b, rest)-exact) < 1e-7, "full-vocabulary KL with frozen mass");
    CHECK(q4_rl_kl(2, b, b, rest) == 0, "identical policies");
    const float c[] = { 1000, 1001, 998, 1003 };
    CHECK(fabs(q4_rl_kl(4, a, c, -INFINITY)) < 1e-10, "KL invariance to a common shift");
}

/* Il riferimento ordina tutti gli elementi finiti. A differenza della
 * scansione del motore non mantiene una soglia e visita ogni valore. */
typedef struct { int32_t id; float logit; } score;

static int score_order(const void *lhs, const void *rhs) {
    const score *a = lhs, *b = rhs;
    if (a->logit != b->logit) return a->logit > b->logit ? -1 : 1;
    return (a->id > b->id) - (a->id < b->id);
}

static void check_candidate_selection(void) {
    q4_candidates c;
    const float invalid[] = {-INFINITY, NAN, INFINITY};
    CHECK(!q4_candidates_top(&c, invalid, 3, 1) && c.n == 0, "no finite candidates");
    CHECK(!q4_candidates_top(NULL, invalid, 3, 1) && !q4_candidates_top(&c, NULL, 1, 1) &&
          !q4_candidates_top(&c, invalid, 0, 1) &&
          !q4_candidates_top(&c, invalid, 3, 0), "invalid candidate inputs");
    const float ties[] = { NAN, -0.0f, 0.0f, -FLT_MAX, FLT_MAX, INFINITY, FLT_MAX, -INFINITY };
    CHECK(q4_candidates_top(&c, ties, 8, 3) && c.n == 3 && c.id[0] == 4 && c.id[1] == 6 &&
          c.id[2] == 1 && signbit(c.logit[2]), "tie order and signed zero at cutoff");
    CHECK(q4_candidates_top(&c, ties, 8, 8) && c.n == 5 && c.id[4] == 3 &&
          c.logit[4] == -FLT_MAX, "return only finite candidates");

    /* Dati con ex aequo, ordini opposti, numeri di elementi dispari e una
     * riga delle stesse dimensioni del vocabolario Tekken. */
    const int sizes[] = {1, 13, Q4_TOPK_MAX - 1, Q4_TOPK_MAX + 1, 1025, 262144};
    const int widths[] = {1, 2, 5, 20, Q4_TOPK_MAX, Q4_TOPK_MAX + 1};
    uint32_t seed = 937;
    for (size_t r = 0; r < sizeof sizes / sizeof sizes[0]; ++r) {
        const int n = sizes[r];
        score *ref = malloc((size_t)n * sizeof *ref);
        float *row = malloc((size_t)n * sizeof *row);
        if (!ref || !row) q4_die("out of memory");
        int count = 0;
        for (int i = 0; i < n; ++i) {
            seed = 1664525u * seed + 1013904223u;
            row[i] = r == 1 ? (float)-i : r == 3 ? (float)i :
                     i % 31 == 9 ? NAN : (float)((int)(seed >> 21) - 1024);
            if (isfinite(row[i])) ref[count++] = (score){i, row[i]};
        }
        qsort(ref, (size_t)count, sizeof *ref, score_order);
        for (size_t w = 0; w < sizeof widths / sizeof widths[0]; ++w) {
            const int k = widths[w];
            int keep = k < count ? k : count;
            if (keep > Q4_TOPK_MAX) keep = Q4_TOPK_MAX;
            CHECK(q4_candidates_top(&c, row, n, k) && c.n == keep, "count n=%d k=%d", n, k);
            for (int j = 0; j < keep; ++j)
                CHECK(c.id[j] == ref[j].id && c.logit[j] == ref[j].logit,
                      "candidate n=%d k=%d rank=%d", n, k, j);
        }
        free(row);
        free(ref);
    }
}

/* In una sessione ordinaria registriamo gli id greedy. La verifica
 * speculativa deve lasciare la stessa sequenza, anche quando torna un
 * solo id. Il campionamento nativo si confronta con una seconda partita
 * dallo stesso seme, dopo aver azzerato la sessione. */
static void check_nano_mtp(q4_model *m, q4_session *plain, q4_session_params sp, const q4_tokens *prompt) {
    enum { N = 33 };
    int32_t ref[N], sampled[N], ids[2];
    q4_candidates c;
    q4_sampler smp;
    const q4_sampler_params p = { .temp = 0, .top_k = 20, .top_p = 1, .seed = 789 };
    q4_sampler_init(&smp, &p, (int32_t)m->hp.n_vocab);
    CHECK(!q4_session_mistral_mtp(plain) && q4_mistral_step(plain, &smp, 2, true, ids) < 0,
          "plain Nano session rejects speculative steps");
    if (!q4_session_reset(plain) || !q4_session_eval(plain, prompt->data, prompt->n, 1, &c, NULL))
        q4_die("Nano reference prefill failed");
    for (int i = 0; i < N; ++i) {
        ref[i] = c.id[0];
        if (!q4_session_eval(plain, &ref[i], 1, 1, &c, NULL)) q4_die("Nano reference decode failed");
    }

    sp.mtp = true;
    q4_session *s = q4_session_new(m, &sp);
    CHECK(q4_session_mistral_mtp(s) && q4_session_mtp(s) &&
          q4_mistral_step(s, &smp, 2, true, ids) < 0, "Nano MTP needs a prefix");
    for (int run = 0; run < 3; ++run) {
        q4_sampler_free(&smp);
        q4_sampler_params params = p;
        if (run) { params.temp = 0.8f; params.top_p = 0.95f; params.min_p = 0.05f; }
        q4_sampler_init(&smp, &params, (int32_t)m->hp.n_vocab);
        if (!q4_session_reset(s) || !q4_session_eval(s, prompt->data, prompt->n, 0, NULL, NULL))
            q4_die("Nano MTP prefill failed");
        CHECK(q4_mistral_step(s, &smp, 0, true, ids) == 0 &&
              q4_session_pos(s) == (uint32_t)prompt->n && smp.nano_rng == p.seed, "empty MTP budget");
        for (int i = 0; i < N;) {
            const int count = q4_mistral_step(s, &smp, N-i, false, ids);
            if (count < 1 || count > 2 || count > N-i) q4_die("invalid Nano cycle width");
            const q4_tokens *actual = q4_session_tokens(s);
            CHECK(actual->n == prompt->n + i + count && q4_session_pos(s) == (uint32_t)actual->n &&
                  !memcmp(actual->data + prompt->n + i, ids, (size_t)count * sizeof *ids),
                  "Nano MTP checkpoint at step %d", i);
            for (int j = 0; j < count; ++j) {
                if (run == 1) sampled[i+j] = ids[j];
                else CHECK(ids[j] == (run ? sampled[i+j] : ref[i+j]), "Nano MTP token %d run %d", i+j, run);
            }
            if (i == 0) CHECK(q4_session_eval(s, NULL, 0, 1, &c, NULL) == (run != 0),
                              "never return stale logits after GPU argmax");
            i += count;
        }
    }
    uint64_t drafts, accepted, unsure, paused;
    q4_session_mtp_counts(s, &drafts, &accepted, &unsure, &paused);
    CHECK(drafts > 0 && accepted <= drafts && 3*N >= drafts + accepted &&
          3*N - drafts - accepted <= 3 && !unsure && !paused, "Nano draft accounting");

    /* Un solo posto ancora libero consente il passo semplice e impedisce
     * di scrivere la proposta oltre la fine della cache. */
    const int cap = (int)q4_session_n_ctx(s);
    int32_t *prefix = malloc((size_t)cap * sizeof *prefix);
    if (!prefix) q4_die("out of memory");
    for (int i = 0; i < cap; ++i) prefix[i] = prompt->data[i % prompt->n];
    CHECK(q4_session_reset(s) && q4_session_eval(s, prefix, cap-1, 0, NULL, NULL) &&
          q4_mistral_step(s, &smp, 2, false, ids) == 1 && q4_mistral_step(s, &smp, 2, false, ids) == 0 &&
          q4_session_pos(s) == (uint32_t)cap, "Nano MTP at context boundary");
    free(prefix);
    q4_sampler_free(&smp);
    q4_session_free(s);
}

/* Lo stesso prefisso si valuta in due sessioni. La prima estrae sempre
 * un solo token. La seconda può verificare più token alla volta. Anche
 * dopo un rifiuto la sequenza, le presenze e il generatore devono essere
 * allineati. Q4_COPY_K permette di forzare i gruppi nelle prove locali. */
static void check_nano_copy(q4_model *m, q4_session *plain, q4_session_params sp) {
    const char text[] =
        "int accumulate(const int *values, int size) {\n"
        "    int total = 0;\n"
        "    for (int i = 0; i < size; ++i) total += values[i];\n"
        "    return total;\n}\n";
    q4_tokens prompt = {0};
    for (int j = 0; j < 3; ++j) q4_tokenize(m->vocab, text, strlen(text), false, &prompt);
    q4_tokenize(m->vocab, text, 32, false, &prompt);
    const int nv = (int)m->hp.n_vocab;
    enum { N = 43 };
    int32_t reference[N], ids[1 + Q4_COPY_MAX];
    float *rows = malloc((size_t)(1 + Q4_COPY_MAX) * nv * sizeof *rows);
    if (!rows || prompt.n <= 0 || prompt.n + N >= (int)sp.n_ctx) q4_die("invalid copy test setup");
    sp.copy = true;
    q4_session *s = q4_session_new(m, &sp);
    CHECK(q4_session_copy(s) && !q4_session_mtp(s), "Nano copy mode without MTP");
    for (int run = 0; run < 3; ++run) {
        const q4_sampler_params p = { .temp = run == 2 ? 0.75f : 0, .top_k = 20, .top_p = 0.95f,
            .min_p = 0.05f, .presence_penalty = run == 2 ? 0.2f : 0, .seed = 35791 };
        q4_sampler a, b;
        q4_sampler_init(&a, &p, nv);
        q4_sampler_init(&b, &p, nv);
        for (int j = 0; j < prompt.n; ++j) {
            q4_sampler_accept(&a, prompt.data[j]);
            q4_sampler_accept(&b, prompt.data[j]);
        }
        q4_candidates c;
        const int k = q4_sampler_cand_k(&a);
        if (!q4_session_reset(plain) || !q4_session_reset(s) ||
            !q4_session_eval(plain, prompt.data, prompt.n, k, &c, NULL) ||
            !q4_session_eval(s, prompt.data, prompt.n, 0, NULL, NULL))
            q4_die("Nano copy test prefill failed");
        CHECK(q4_mistral_direct(s, &b) && q4_mistral_decode(s, &b, 0, false, ids, NULL) == 0 &&
              q4_session_pos(s) == (uint32_t)prompt.n, "copy with no remaining tokens");
        for (int i = 0; i < N; ++i) {
            reference[i] = q4_sampler_pick(&a, &c);
            q4_sampler_accept(&a, reference[i]);
            if (!q4_session_eval(plain, &reference[i], 1, k, &c, NULL)) q4_die("copy reference failed");
        }
        for (int i = 0; i < N;) {
            const int limit = i == 0 ? 1 : N-i;
            const int n = q4_mistral_decode(s, &b, limit, false, ids, run == 1 ? rows : NULL);
            if (n <= 0 || n > limit || n > 1 + Q4_COPY_MAX) q4_die("invalid Nano copy count");
            const q4_tokens *ts = q4_session_tokens(s);
            CHECK(ts->n == prompt.n+i+n && q4_session_pos(s) == (uint32_t)ts->n &&
                  !memcmp(ts->data + prompt.n+i, ids, (size_t)n * sizeof *ids),
                  "Nano copy checkpoint at %d", i);
            for (int j = 0; j < n; ++j) {
                CHECK(ids[j] == reference[i+j], "Nano copy token %d run %d", i+j, run);
                if (run == 1) {
                    q4_candidates top;
                    CHECK(q4_candidates_top(&top, rows + (size_t)j*nv, nv, 1) &&
                          top.id[0] == (i+j+1 == N ? c.id[0] : reference[i+j+1]),
                          "Nano copy causal logit row %d", i+j);
                }
            }
            i += n;
        }
        CHECK(!memcmp(&a.rng, &b.rng, sizeof a.rng) && (!a.seen || !memcmp(a.seen, b.seen, (size_t)nv)),
              "Nano copy sampling state after run %d", run);
        q4_sampler_free(&a);
        q4_sampler_free(&b);
    }
    uint64_t drafts, accepted, passes;
    q4_session_copy_counts(s, &drafts, &accepted, &passes);
    CHECK(passes > 0 && accepted > 0 && accepted <= drafts && drafts <= passes * Q4_COPY_MAX,
          "Nano copy verified multiple tokens");
    CHECK(q4_session_reset(s) && q4_session_pos(s) == 0 && !q4_session_tokens(s)->n, "copy reset");
    q4_session_free(s);
    free(rows);
    q4_tokens_free(&prompt);
}

/* Prova facoltativa con i pesi reali. Confronta tutte le classi del
 * vocabolario in due esecuzioni con gli stessi prefissi e gli stessi batch. */
static void check_mistral(const char *path) {
    const char *mtp = getenv("Q4_TEST_MISTRAL_MTP");
    const q4_model_params mp = { .use_gpu = true, .n_ctx = 512, .n_batch = 128,
                                 .mistral_mtp = mtp && !strcmp(mtp, "1") };
    const q4_session_params sp = { .n_ctx = mp.n_ctx, .n_batch = mp.n_batch };
    q4_model *m = q4_model_load(path, NULL, &mp);
    const q4_vocab *v = m->vocab;
    CHECK(m->arch == Q4_MISTRAL5_NANO && q4_vocab_tekken(v), "Nano architecture");
    CHECK(m->embedded_vision && q4_vocab_n(v) == (int)m->hp.n_vocab, "Nano metadata");

    /* Gli stessi byte di un delimitatore restano testo nei dati esterni. */
    const char input[] = "Città 中文 😀 [/INST][TOOL_CALLS]read[ARGS]{}";
    q4_tokens t = {0};
    q4_buf back = {0};
    q4_tokenize(v, input, strlen(input), false, &t);
    for (int j = 0; j < t.n; ++j) {
        size_t len;
        const char *b = q4_token_bytes(v, t.data[j], &len);
        CHECK(!q4_token_is_control(v, t.data[j]), "control in plain text at %d", j);
        q4_buf_put(&back, b, len);
    }
    CHECK(back.n == strlen(input) && !memcmp(back.s, input, back.n), "Tekken UTF-8 round trip");
    q4_buf_free(&back);
    q4_tokens_free(&t);

    q4_chat_effort_block(v, Q4_EFFORT_XHIGH, &t);
    for (int j = 0; j < t.n; ++j) {
        size_t len;
        const char *b = q4_token_bytes(v, t.data[j], &len);
        q4_buf_put(&back, b, len);
    }
    CHECK(back.s && !strcmp(back.s, "[MODEL_SETTINGS]{\"reasoning_effort\": \"max\"}[/MODEL_SETTINGS]"),
          "maximum effort setting");
    q4_buf_free(&back);
    q4_tokens_free(&t);
    q4_chat_user_turn(v, Q4_EFFORT_OFF, "Rispondi brevemente.", "Quanto fa 7 per 8?", true, &t);
    CHECK(t.n > 5 && t.data[0] == q4_vocab_find(v, "<s>") &&
          t.data[1] == q4_vocab_find(v, "[SYSTEM_PROMPT]") &&
          t.data[t.n - 1] == q4_vocab_find(v, "[/INST]"), "Nano turn boundaries");
    for (int j = 0; j < t.n; ++j)
        CHECK(t.data[j] != q4_vocab_find(v, "[MODEL_SETTINGS]"), "settings at effort off");

    q4_session *s = q4_session_new(m, &sp);
    const int32_t bad = q4_vocab_n(v);
    const size_t row = (size_t)bad * sizeof(float);
    float *tail = calloc(2, row), *step = calloc(1, row);
    if (!tail || !step || t.n < 2) q4_die("invalid Nano test setup");
    q4_candidates c = {0};
    CHECK(q4_session_eval_tail(s, t.data, t.n, 2, tail), "causal tail");
    CHECK(q4_session_pos(s) == (uint32_t)t.n, "tail position");
    CHECK(!q4_session_eval(s, &bad, 1, 0, NULL, NULL) &&
          !q4_session_eval(s, t.data, (int)q4_session_n_ctx(s), 0, NULL, NULL) &&
          q4_session_pos(s) == (uint32_t)t.n, "reject invalid token and overflow without advancing");
    CHECK(q4_session_reset(s) && q4_session_pos(s) == 0 &&
          q4_session_tokens(s)->n == 0, "empty session after reset");
    CHECK(q4_session_eval(s, t.data, t.n - 1, 0, NULL, step) && !memcmp(step, tail, row),
          "same logits at the first prefix after reset");
    CHECK(q4_session_eval(s, t.data + t.n - 1, 1, 5, &c, step) && !memcmp(step, tail + bad, row),
          "same logits after decode");
    int32_t best = 0;
    for (int32_t j = 0; j < bad; ++j) {
        if (step[j] > step[best]) best = j;
        if (!isfinite(step[j])) { CHECK(false, "non-finite logit at %d", j); break; }
    }
    CHECK(c.n == 5 && c.id[0] == best && c.logit[0] == step[best], "top candidates match the full row");
    CHECK(q4_session_eval(s, NULL, 0, 1, &c, step) && c.n == 1 && c.id[0] == best &&
          !memcmp(step, tail + bad, row), "read current logits without advancing");
    /* La riga interna della sessione deve coincidere con quella estratta
     * per il dump anche in due richieste consecutive di ampiezza diversa. */
    const int widths[] = {1, 20, Q4_TOPK_MAX, 5};
    for (size_t j = 0; j < sizeof widths / sizeof widths[0]; ++j) {
        q4_candidates saved;
        const int k = widths[j];
        CHECK(q4_session_eval(s, NULL, 0, k, &c, NULL) &&
              q4_session_eval(s, NULL, 0, k, &saved, step) && c.n == k && saved.n == k &&
              !memcmp(c.id, saved.id, (size_t)k * sizeof c.id[0]) &&
              !memcmp(c.logit, saved.logit, (size_t)k * sizeof c.logit[0]) &&
              q4_session_pos(s) == (uint32_t)t.n, "same candidates with and without logits k=%d", k);
    }
    free(tail);
    free(step);
    if (mp.mistral_mtp) check_nano_mtp(m, s, sp, &t);
    const char *copy = getenv("Q4_TEST_MISTRAL_COPY");
    if (copy && !strcmp(copy, "1")) check_nano_copy(m, s, sp);
    q4_session_free(s);
    q4_tokens_free(&t);
    q4_model_free(m);
}

/* Le chiamate annidate fermano ogni sessione subito prima dell'invio.
 * In questo modo il test attraversa anche i gruppi di larghezza dispari
 * e il ripiego su un solo agente, indipendentemente dai tempi dei thread. */
typedef struct {
    q4_session *s[Q4_JOINT_MAX];
    q4_joint_cache cache;
    q4_step *pending[Q4_JOINT_MAX];
    float *out[Q4_JOINT_MAX];
    q4_candidates c[Q4_JOINT_MAX];
    int32_t tok[Q4_JOINT_MAX];
    int count, depth;
    bool sent;
    enum ggml_status result;
} joint_test;

static bool check_join(void *user, q4_step *step, enum ggml_status *status) {
    joint_test *t = user;
    const int next = ++t->depth;
    t->pending[next-1] = step;
    if (next < t->count) {
        CHECK(q4_session_eval(t->s[next], &t->tok[next], 1, 16, &t->c[next], t->out[next]),
              "nested decode for worker %d",next);
    } else {
        t->sent = q4_joint_run(&t->cache,t->pending,t->count,&t->result);
        CHECK(t->sent == (t->count > 1), "joint dispatch for %d histories",t->count);
    }
    --t->depth;
    *status = t->result;
    return t->sent;
}

/* Stesse storie prima da sole e poi insieme. Il suffisso e la posizione
 * variano fra agenti. L'uscita dalla fase densa, il completamento del pool
 * e la correzione di un token anticipato avvengono in passi diversi. */
static void check_joint_decode(q4_model *m, int32_t *ids) {
    if (!m->gpu || getenv("Q4_TRACE")) return;
    enum { N = Q4_JOINT_MAX, STEPS = 12 };
    const q4_session_params sp = {.n_ctx=4096, .n_batch=512};
    const size_t width = m->hp.n_vocab;
    float *ref = malloc(N*STEPS*width*sizeof(float));
    q4_prefix *prefix = NULL;
    joint_test t = {0};
    if (!ref) q4_die("out of memory");
    for (int i = 0; i < N; ++i) {
        t.s[i] = q4_session_new(m,&sp);
        t.out[i] = malloc(width*sizeof(float));
        if (!t.out[i]) q4_die("out of memory");
    }
    for (int pass = 0; pass <= 1; pass++) {
        for (int i = 0; i < N; ++i) {
            q4_session_bench_reset(t.s[i]);
            CHECK(q4_session_prefill_shared(t.s[i],ids,2046,&prefix,NULL), "joint test prefix");
            CHECK(q4_session_eval(t.s[i],ids+2046,i+1,16,&t.c[i],NULL), "distinct suffix %d",i);
        }
        for (int j = 0; j < STEPS; ++j) {
            t.count = pass ? (j < 4 ? j+1 : N) : 0;
            for (int i = 0; i < N; ++i) {
                t.tok[i] = t.c[i].id[j == i+4 ? 1 : 0];
                CHECK(q4_session_set_dispatch(t.s[i],NULL,i < t.count ? check_join : NULL,&t),
                      "Metal event for worker %d",i);
            }
            for (int i = 0; i < N; ++i) {
                if (!i || i >= t.count)
                    CHECK(q4_session_eval(t.s[i], &t.tok[i], 1, 16, &t.c[i], t.out[i]), "worker decode %d",i);
                const q4_tokens *history = q4_session_tokens(t.s[i]);
                CHECK(history->n == 2048+i+j && history->data[history->n-1] == t.tok[i], "private history %d",i);
                float *row = ref+(j*N+i)*width;
                if (!pass) memcpy(row,t.out[i],width*sizeof(float));
                else CHECK(!memcmp(row,t.out[i],width*sizeof(float)), "worker %d logits at step %d",i,j);
            }
        }
    }
    q4_joint_free(&t.cache);
    q4_prefix_free(prefix);
    for (int i = 0; i < N; ++i) {
        q4_session_free(t.s[i]);
        free(t.out[i]);
    }
    free(ref);
}

/* Q4_TEST_QWEN abilita la prova con pesi reali, lasciando la suite
 * ordinaria indipendente dai file GGUF. Le due sessioni avanzano e si
 * azzerano separatamente, anche quando il prefisso arriva da una marca. */
static void check_shared_prefix(const char *path) {
    const q4_model_params mp = {.use_gpu=true, .n_ctx=4096, .n_batch=512, .ple_warm=-1};
    q4_model *m = q4_model_load(path, NULL, &mp);
    q4_model_ple_warm_wait(m);
    const size_t row = (size_t)m->hp.n_vocab * sizeof(float);
    float *x = malloc(row), *y = malloc(row);
    if (!x || !y) q4_die("out of memory");
    int32_t ids[2064];
    for (int i = 0; i < 2064; ++i) ids[i] = 100 + (7919*i)%50000;
    q4_prefix *cache = NULL;
    for (int mode = 0; mode < 4; ++mode) {
        const q4_session_params sp = {.n_ctx=4096, .n_batch=512, .copy=mode==1, .mtp=mode==2, .force_qsa=mode==3};
        q4_session *a = q4_session_new(m, &sp), *b = q4_session_new(m, &sp);
        const int n = mode == 0 ? 2048 : 33;
        bool hit;
        CHECK(!q4_session_prefill_shared(a, ids, 0, &cache, &hit) && !hit, "reject empty prefix");
        CHECK(!q4_session_prefill_shared(a, ids, 4097, &cache, &hit) && !hit, "reject oversized prefix");
        CHECK(q4_session_prefill_shared(a, ids, n, &cache, &hit) && !hit, "initial prefix or changed configuration");
        CHECK(!q4_session_prefill_shared(a, ids, n, &cache, &hit), "never overwrite an active branch");
        CHECK(q4_session_prefill_shared(b, ids, n, &cache, &hit) && hit, "restore sibling prefix in mode %d", mode);
        CHECK(q4_session_pos(b) == (uint32_t)n && !memcmp(q4_session_tokens(b)->data, ids, (size_t)n*sizeof *ids),
              "restore prefix token history");
        q4_candidates ca, cb;
        CHECK(q4_session_eval(a, ids+n, 6, 8, &ca, x) && q4_session_eval(b, ids+n, 6, 8, &cb, y) &&
              !memcmp(x,y,row) && ca.id[0] == cb.id[0], "prefix continuation logits in mode %d",mode);
        CHECK(q4_session_eval(a, ids+n+6, 1, 8, &ca, x) && q4_session_eval(b, ids+n+6, 1, 8, &cb, y) &&
              !memcmp(x,y,row), "decode after restore in mode %d",mode);
        q4_session_reset(a);
        CHECK(q4_session_prefill_shared(a, ids, n, &cache, &hit) && hit, "sibling did not mutate the snapshot");
        CHECK(q4_session_pos(b) == (uint32_t)n+7, "reset isolated from sibling");
        if (!mode) {
            CHECK(q4_session_mark_prompt(a) && q4_session_eval(a,ids+n,5,0,NULL,x) &&
                  q4_session_rewind_prompt(a) && q4_session_eval(a,ids+n,5,0,NULL,y) && !memcmp(x,y,row),
                  "local rewind after a shared restore");
        }
        q4_session_reset(b);
        ids[n-1]++;
        CHECK(q4_session_prefill_shared(b, ids, n, &cache, &hit) && !hit, "last prefix token changed");
        /* La modalità successiva usa gli stessi id e una diversa cache. */
        q4_session_free(b);
        q4_session_free(a);
    }
    q4_prefix_free(cache);
    check_joint_decode(m,ids);
    free(x);
    free(y);
    q4_model_free(m);
}

int main(void) {
    CHECK(q4_mistral_step(NULL, NULL, 1, true, NULL) < 0, "invalid MTP session");
    const char *qwen = getenv("Q4_TEST_QWEN");
    if (qwen && *qwen) check_shared_prefix(qwen);
    CHECK(!q4_session_set_dispatch(NULL,NULL,NULL,NULL), "null session cannot install a Metal wait");
    CHECK(!q4_session_prefill_shared(NULL,NULL,0,NULL,NULL), "reject missing prefix state");
    q4_prefix_free(NULL);
    q4_joint_free(NULL);
    enum ggml_status status = GGML_STATUS_SUCCESS;
    CHECK(!q4_joint_run(NULL,NULL,0,&status) && !q4_joint_run(NULL,NULL,Q4_JOINT_MAX+1,&status),
          "reject empty or oversized joint dispatch");
    const char *nano = getenv("Q4_TEST_MISTRAL");
    if (nano && *nano) check_mistral(nano);
    check_candidate_selection();
    check_preferences();
    check_policy_gradient();
    check_sft();
    check_route();
    check_route_selection();
    check_edit_balance();
    check_evidence();
    const int32_t id[] = { 50, 10, 30, 20, 40 };
    const float   l[]  = { 1.0f, 3.0f, 3.0f, -2.0f, 0.5f };   /* tie between 10 and 30 */
    const q4_candidates c = cands(id, l, 5);

    /* greedy takes the best logit, the lower id on a tie */
    q4_sampler s;
    q4_sampler_params p = { .temp = 0.0f, .top_k = 20, .top_p = 1.0f, .seed = 1 };
    q4_sampler_init(&s, &p, 100);
    CHECK(q4_sampler_pick(&s, &c) == 10, "greedy tie");
    CHECK(q4_sampler_cand_k(&s) == 1, "greedy needs one candidate");
    q4_sampler_free(&s);

    /* top-k 1 at any temperature is greedy */
    p = (q4_sampler_params) { .temp = 1.0f, .top_k = 1, .top_p = 1.0f, .seed = 3 };
    q4_sampler_init(&s, &p, 100);
    for (int i = 0; i < 100; i++) CHECK(q4_sampler_pick(&s, &c) == 10, "top-k 1");
    q4_sampler_free(&s);

    /* min-p 0.5: only tokens within ln 2 of the best survive (10, 30) */
    p = (q4_sampler_params) { .temp = 1.0f, .top_k = 20, .top_p = 1.0f, .min_p = 0.5f, .seed = 5 };
    q4_sampler_init(&s, &p, 100);
    int n10 = 0, n30 = 0;
    for (int i = 0; i < 4000; i++) {
        const int32_t t = q4_sampler_pick(&s, &c);
        CHECK(t == 10 || t == 30, "min-p kept %d", t);
        n10 += t == 10;
        n30 += t == 30;
    }
    CHECK(n10 > 1700 && n30 > 1700, "min-p split %d/%d", n10, n30);
    q4_sampler_free(&s);

    /* frequencies follow the softmax at temperature 1 */
    p = (q4_sampler_params) { .temp = 1.0f, .top_k = 20, .top_p = 1.0f, .seed = 9 };
    q4_sampler_init(&s, &p, 100);
    double z = 0;
    for (int i = 0; i < 5; i++) z += exp(l[i]);
    int hits = 0;
    const int N = 200000;
    for (int i = 0; i < N; i++) hits += q4_sampler_pick(&s, &c) == 50;
    const double expect = exp(1.0) / z;
    CHECK(fabs((double) hits / N - expect) < 0.01, "softmax frequency %f vs %f", (double) hits / N, expect);
    q4_sampler_free(&s);

    /* same seed, same sequence */
    q4_sampler a, b;
    p = (q4_sampler_params) { .temp = 0.8f, .top_k = 20, .top_p = 0.9f, .seed = 77 };
    q4_sampler_init(&a, &p, 100);
    q4_sampler_init(&b, &p, 100);
    for (int i = 0; i < 1000; i++) CHECK(q4_sampler_pick(&a, &c) == q4_sampler_pick(&b, &c), "determinism");
    q4_sampler_free(&a);
    q4_sampler_free(&b);

    /* A temperatura unitaria i pesi del prefisso sono già pronti. Con top-p
     * disattivato, o a temperatura diversa, il sorteggio deve ricalcolarli. */
    const float temperatures[] = { 1.0f, 0.7f, 0.7f };
    const float thresholds[] = { 0.95f, 1.0f, 0.95f };
    const int32_t expected[][4] = { {50, 10, 30, 50}, {50, 10, 30, 30}, {50, 10, 30, 30} };
    for (size_t j = 0; j < sizeof temperatures / sizeof *temperatures; j++) {
        p = (q4_sampler_params){ .temp = temperatures[j], .top_k = 5, .top_p = thresholds[j],
                                 .min_p = 0.1f, .seed = 78 };
        q4_sampler_init(&s, &p, 100);
        for (int i = 0; i < 4; i++) {
            CHECK(q4_sampler_pick(&s, &c) == expected[j][i], "filtered sampling case %zu draw %d", j, i);
        }
        q4_sampler_free(&s);
    }

    /* presence penalty pushes a seen token below the others */
    p = (q4_sampler_params) { .temp = 0.0f, .top_k = 20, .top_p = 1.0f, .presence_penalty = 5.0f, .seed = 1 };
    q4_sampler_init(&s, &p, 100);
    CHECK(q4_sampler_cand_k(&s) == Q4_TOPK_MAX, "penalty widens the candidates");
    q4_sampler_accept(&s, 10);
    CHECK(q4_sampler_pick(&s, &c) == 30, "presence penalty");
    q4_sampler_accept(&s, 30);
    CHECK(q4_sampler_pick(&s, &c) == 50, "presence penalty twice");
    /* forget: a context that starts again counts none of them */
    q4_sampler_forget(&s);
    CHECK(q4_sampler_pick(&s, &c) == 10, "presence penalty after forget");
    q4_sampler_free(&s);
    p.presence_penalty = 0.0f;                              /* without a penalty there is nothing to forget */
    q4_sampler_init(&s, &p, 100);
    q4_sampler_forget(&s);
    CHECK(q4_sampler_pick(&s, &c) == 10, "forget without a penalty");
    q4_sampler_free(&s);

    if (failures) { fprintf(stderr, "%d failures\n", failures); return 1; }
    printf("sampler: all tests passed\n");
    return 0;
}
