/* test_copy.c - drafts copied from the context (q4_copy): the lookup of the
 * longest earlier occurrence of the context's suffix, and the rule that
 * decides how many of the tokens after it a pass carries. No model: the
 * engine's loop is played here on token arrays. */
#include <stdio.h>
#include <string.h>

#include "qwen4.h"

static int failures;
#define CHECK(c, ...) do { if (!(c)) { failures++; fprintf(stderr, "FAIL %s:%d: ", __FILE__, __LINE__); \
                                       fprintf(stderr, __VA_ARGS__); fputc('\n', stderr); } } while (0)

/* q4_copy_find on a fresh index over tok[0..n-1]: the draft, its length, the
 * suffix matched. */
static int find(const int32_t *tok, uint32_t n, int32_t *draft, int *match) {
    q4_copy c;
    q4_copy_init(&c, 64, -1);
    const int len = q4_copy_find(&c, tok, n, draft, match);
    q4_copy_free(&c);
    return len;
}

static bool same(const int32_t *a, const int32_t *b, int n) { return memcmp(a, b, (size_t) n * sizeof *a) == 0; }

static void test_find(void) {
    int32_t d[Q4_COPY_MAX];
    int m;

    /* the suffix 1 2 3 was seen at 0..2: the draft is what followed, up to the last token */
    const int32_t a[] = { 1, 2, 3, 4, 5, 9, 9, 1, 2, 3 };
    const int32_t da[] = { 4, 5, 9, 9, 1, 2, 3 };
    CHECK(find(a, 10, d, &m) == 7 && m == 3 && same(d, da, 7), "longest suffix, draft to the end");

    /* two occurrences of the same length: the most recent */
    const int32_t b[] = { 5, 1, 2, 6, 5, 1, 2, 7, 3, 1, 2 };
    const int32_t db[] = { 7, 3, 1, 2 };
    CHECK(find(b, 11, d, &m) == 4 && m == 2 && same(d, db, 4), "most recent of equal matches");

    /* a longer match wins over a more recent one */
    const int32_t c[] = { 4, 1, 2, 6, 9, 1, 2, 7, 4, 1, 2 };
    const int32_t dc[] = { 6, 9, 1, 2, 7, 4, 1 };
    CHECK(find(c, 11, d, &m) == 7 && m == 3 && same(d, dc, 7), "longest before most recent");

    /* one token in common is not a match */
    const int32_t e[] = { 1, 2, 3, 1 };
    CHECK(find(e, 4, d, &m) == 0, "a single token does not match");

    /* a run: the occurrence may end just before the last token, the draft is that token */
    const int32_t f[] = { 5, 5, 5, 5 };
    CHECK(find(f, 4, d, &m) == 1 && m == 3 && d[0] == 5, "a run drafts its last token");

    /* the match reported is capped at Q4_COPY_MATCH */
    int32_t g[40];
    for (int i = 0; i < 20; i++) g[i] = g[20 + i] = 100 + i;
    CHECK(find(g, 40, d, &m) == Q4_COPY_MAX && m == Q4_COPY_MATCH && d[0] == 100, "capped match");

    /* the stop token (an image's cells) never enters a draft */
    const int32_t h[] = { 1, 2, 3, 77, 4, 1, 2 };
    q4_copy x;
    q4_copy_init(&x, 64, 77);
    CHECK(q4_copy_find(&x, h, 7, d, &m) == 1 && d[0] == 3, "a draft stops before the stop token");
    q4_copy_free(&x);

    /* nothing yet: no draft */
    CHECK(find(a, 1, d, &m) == 0 && find(a, 0, d, &m) == 0, "empty context");
}

/* The index grows with the context and starts again when the context is
 * shorter than what it has seen (a reset, a snapshot loaded). */
static void test_index_follows_context(void) {
    int32_t d[Q4_COPY_MAX];
    int m;
    q4_copy c;
    q4_copy_init(&c, 64, -1);
    const int32_t a[] = { 1, 2, 3, 4, 1, 2 };
    CHECK(q4_copy_find(&c, a, 6, d, &m) == 4 && d[0] == 3, "first context");
    /* another context, shorter: the old n-grams are gone */
    const int32_t b[] = { 8, 9, 1, 2 };
    CHECK(q4_copy_find(&c, b, 4, d, &m) == 0, "a shorter context forgets the longer one");
    /* and grows again from there */
    const int32_t b2[] = { 8, 9, 1, 2, 5, 8, 9 };
    CHECK(q4_copy_find(&c, b2, 7, d, &m) == 5 && m == 2 && d[0] == 1, "the index grows with the context");
    /* another context, longer than the last: only q4_copy_forget says so */
    q4_copy_forget(&c);
    const int32_t z[] = { 3, 4, 7, 7, 7, 7, 3, 4 };
    CHECK(q4_copy_find(&c, z, 8, d, &m) == 6 && m == 2 && d[0] == 7, "a context forgotten is indexed again");
    q4_copy_free(&c);
}

/* The engine's loop on a known continuation: each decode step asks for k
 * drafts, the drafts that agree with the text are taken, a wrong one is
 * taken back. Returns the tokens the drafts gave; *passes the passes run,
 * *evaluated the drafts evaluated. */
static int play(q4_copy *c, const int32_t *text, int n0, int n, int *passes, int *evaluated) {
    int32_t d[Q4_COPY_MAX];
    int got = 0;
    *passes = *evaluated = 0;
    for (int i = n0; i < n;) {
        const int k = q4_copy_next(c, text, (uint32_t) i + 1, Q4_COPY_MAX, d);
        CHECK(k >= 0 && k <= Q4_COPY_MAX, "k in range");
        (*passes)++;
        *evaluated += k;
        int a = 0;
        while (a < k && i + 1 + a < n && d[a] == text[i + 1 + a]) a++;
        for (int j = 0; j < a; j++) q4_copy_taken(c, text[i + 1 + j]);
        if (a < k) q4_copy_back(c);
        got += a;
        i += 1 + a;
    }
    return got;
}

/* A text that repeats itself: after the first copies the rule carries long
 * drafts, and nearly every token of the last repetition comes from one. */
static void test_rule_copies_repeated_text(void) {
    int32_t text[300];
    uint32_t x = 12345;
    for (int i = 0; i < 50; i++) { x = x * 1103515245u + 12345u; text[i] = (int32_t) (x >> 16) % 5000; }
    for (int i = 50; i < 300; i++) text[i] = text[i - 50];
    q4_copy c;
    q4_copy_init(&c, 512, -1);
    int passes, evaluated;
    play(&c, text, 0, 250, &passes, &evaluated);
    const int got = play(&c, text, 250, 300, &passes, &evaluated);
    CHECK(got >= 40, "repeated text: %d of 50 tokens from drafts", got);
    CHECK(passes <= 12, "repeated text: %d passes for 50 tokens", passes);
    q4_copy_free(&c);
}

/* A text whose earlier pairs are followed by something else every time: the
 * rule learns that the copies are wrong and stops evaluating them. */
static void test_rule_stops_on_wrong_copies(void) {
    int32_t text[2000];
    uint32_t x = 777;
    for (int i = 0; i < 2000; i++) { x = x * 1103515245u + 12345u; text[i] = (int32_t) ((x >> 16) % 6); }
    q4_copy c;
    q4_copy_init(&c, 4096, -1);
    int passes, evaluated;
    play(&c, text, 0, 1000, &passes, &evaluated);
    play(&c, text, 1000, 2000, &passes, &evaluated);
    CHECK(evaluated <= passes / 10, "random text: %d drafts evaluated in %d passes", evaluated, passes);
    q4_copy_free(&c);
}

/* The same tokens give the same decisions: nothing depends on the clock. */
static void test_rule_is_deterministic(void) {
    int32_t text[400];
    uint32_t x = 99;
    for (int i = 0; i < 400; i++) { x = x * 1103515245u + 12345u; text[i] = (int32_t) ((x >> 16) % 40); }
    for (int i = 200; i < 400; i += 3) text[i] = text[i - 150];
    int r[2][2];
    for (int t = 0; t < 2; t++) {
        q4_copy c;
        q4_copy_init(&c, 512, -1);
        play(&c, text, 0, 400, &r[t][0], &r[t][1]);
        q4_copy_free(&c);
    }
    CHECK(r[0][0] == r[1][0] && r[0][1] == r[1][1], "two runs, the same decisions");
}

int main(void) {
    test_find();
    test_index_follows_context();
    test_rule_copies_repeated_text();
    test_rule_stops_on_wrong_copies();
    test_rule_is_deterministic();
    if (failures) { fprintf(stderr, "test_copy: %d failures\n", failures); return 1; }
    printf("test_copy: ok\n");
    return 0;
}
