/* test_sampler.c - sampler semantics on hand-made candidate sets. */
#include <math.h>
#include <stdio.h>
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

int main(void) {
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
