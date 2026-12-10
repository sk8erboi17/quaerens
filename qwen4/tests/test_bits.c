/* test_bits.c - magic division, rounding helpers and float keys; the name of
 * a file's weights and the memory the process holds (qwen4.h). */
#include <inttypes.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "qwen4.h"

static int failures;
#define CHECK(c, ...) do { if (!(c)) { failures++; fprintf(stderr, "FAIL %s:%d: ", __FILE__, __LINE__); \
                                       fprintf(stderr, __VA_ARGS__); fputc('\n', stderr); } } while (0)

static void test_divu64(void) {
    q4_rng rng;
    q4_rng_seed(&rng, 42);
    /* the PLE head vocabularies, plus edge divisors */
    const uint64_t divisors[] = { 1, 2, 3, 7, 10, 641, 10000019, 10000079, 10000103, 10000339,
                                  (1ull << 32) - 5, (1ull << 63) + 1, UINT64_MAX };
    for (size_t i = 0; i < sizeof divisors / sizeof divisors[0]; i++) {
        const q4_divu64 d = q4_divu64_make(divisors[i]);
        const uint64_t probes[] = { 0, 1, divisors[i] - 1, divisors[i], divisors[i] + 1, UINT64_MAX, UINT64_MAX - 1 };
        for (size_t j = 0; j < sizeof probes / sizeof probes[0]; j++) {
            const uint64_t n = probes[j];
            CHECK(q4_divu64_div(&d, n) == n / divisors[i], "div %" PRIu64 " / %" PRIu64, n, divisors[i]);
            CHECK(q4_divu64_mod(&d, n) == n % divisors[i], "mod %" PRIu64 " %% %" PRIu64, n, divisors[i]);
        }
        for (int k = 0; k < 200000; k++) {
            const uint64_t n = q4_rng_next(&rng);
            if (q4_divu64_mod(&d, n) != n % divisors[i]) {
                CHECK(0, "mod %" PRIu64 " %% %" PRIu64, n, divisors[i]);
                break;
            }
        }
    }
    /* random divisors */
    for (int k = 0; k < 2000; k++) {
        uint64_t dv = q4_rng_next(&rng) >> (q4_rng_next(&rng) % 63);
        if (dv == 0) dv = 1;
        const q4_divu64 d = q4_divu64_make(dv);
        for (int t = 0; t < 200; t++) {
            const uint64_t n = q4_rng_next(&rng);
            if (q4_divu64_div(&d, n) != n / dv) { CHECK(0, "div %" PRIu64 " / %" PRIu64, n, dv); break; }
        }
    }
}

static void test_rounding(void) {
    CHECK(q4_round_up(0, 256) == 0, "round_up 0");
    CHECK(q4_round_up(1, 256) == 256, "round_up 1");
    CHECK(q4_round_up(256, 256) == 256, "round_up 256");
    CHECK(q4_round_up(257, 256) == 512, "round_up 257");
    CHECK(q4_clp2(1) == 1 && q4_clp2(3) == 4 && q4_clp2(4) == 4 && q4_clp2(5) == 8, "clp2");
    CHECK(q4_clp2((1ull << 40) + 1) == 1ull << 41, "clp2 large");
}

static void test_float_keys(void) {
    const float v[] = { -INFINITY, -1e30f, -2.5f, -1.0f, -0.0f, 0.0f, 1e-30f, 1.0f, 2.5f, 1e30f, INFINITY };
    const size_t n = sizeof v / sizeof v[0];
    for (size_t i = 0; i + 1 < n; i++) {
        CHECK(q4_float_key(v[i]) <= q4_float_key(v[i + 1]), "float key order at %zu", i);
    }
    CHECK(!q4_float_is_finite(NAN) && !q4_float_is_finite(INFINITY) && q4_float_is_finite(1.0f), "is_finite");
}

static void test_rng(void) {
    q4_rng a, b;
    q4_rng_seed(&a, 7);
    q4_rng_seed(&b, 7);
    for (int i = 0; i < 1000; i++) CHECK(q4_rng_next(&a) == q4_rng_next(&b), "rng determinism");
    double sum = 0;
    for (int i = 0; i < 100000; i++) {
        const double u = q4_rng_uniform(&a);
        CHECK(u >= 0.0 && u < 1.0, "uniform range");
        sum += u;
    }
    CHECK(fabs(sum / 100000 - 0.5) < 0.01, "uniform mean %f", sum / 100000);
}

static void test_weights_name(void) {
    static const struct { const char *path, *model, *want; } c[] = {
        /* the two layouts in use: a split set and a single file */
        { "/m/UD-Q4_K_M/Qwen4-35B-A3B-UD-Q4_K_M-00001-of-00002.gguf", "Qwen4-35B-A3B", "UD-Q4_K_M" },
        { "/m/ds4/Qwen4-35B-A3B-Q4_K-Routed-BF16.gguf", "Qwen4-35B-A3B", "Q4_K-Routed-BF16" },
        { "Qwen4-35B-A3B.Q8_0.gguf", "Qwen4-35B-A3B", "Q8_0" },
        /* a name that is all there is, or not at the start: the file's whole name */
        { "/m/Qwen4-35B-A3B.gguf", "Qwen4-35B-A3B", "Qwen4-35B-A3B" },
        { "/m/Qwen4-35B-A3Bx-Q8_0.gguf", "Qwen4-35B-A3B", "Qwen4-35B-A3Bx-Q8_0" },
        { "weights.gguf", "Qwen4-35B-A3B", "weights" },
        { "dir.gguf/model-Q8_0-00003-of-00012.gguf", NULL, "model-Q8_0" },
        { "model-Q8_0", "", "model-Q8_0" },
        /* only a split's own suffix is taken off */
        { "a-0001-of-00002.gguf", NULL, "a-0001-of-00002" },
        { "a-00001-of-0000x.gguf", NULL, "a-00001-of-0000x" },
        { "-00001-of-00002.gguf", NULL, "-00001-of-00002" },
        { "", "Qwen4-35B-A3B", "" },
    };
    for (size_t i = 0; i < sizeof c / sizeof c[0]; i++) {
        char out[64];
        memset(out, 'x', sizeof out);
        q4_weights_name(c[i].path, c[i].model, out, sizeof out);
        CHECK(strcmp(out, c[i].want) == 0, "weights name of %s: \"%s\", not \"%s\"", c[i].path, out, c[i].want);
    }
    /* cut to the room there is, on a whole character, and always ended */
    char small[4] = "xxx";
    q4_weights_name("Qwen4-UD-Q4.gguf", "Qwen4", small, sizeof small);
    CHECK(strcmp(small, "UD-") == 0, "weights name cut: \"%s\"", small);
    char utf[4] = "xxx";
    q4_weights_name("ab\xc3\xa8.gguf", NULL, utf, sizeof utf);       /* "ab" and a two-byte character */
    CHECK(strcmp(utf, "ab") == 0, "weights name cut inside a character: \"%s\"", utf);
    char one[1] = { 'x' };
    q4_weights_name("a.gguf", NULL, one, sizeof one);
    CHECK(one[0] == '\0', "weights name with room for the end only");
}

/* The pages of a block that was written are held: the figure rises by about
 * its size (half is asked for, as the system may take other pages back). */
static void test_resident_memory(void) {
#ifdef __APPLE__
    const uint64_t before = q4_resident_memory();
    CHECK(before > 0, "resident memory unknown");
    const size_t n = 64u << 20;
    volatile unsigned char *block = malloc(n);
    CHECK(block != NULL, "no memory for the test");
    if (!block) return;
    for (size_t i = 0; i < n; i += 4096) block[i] = (unsigned char) (i >> 12 | 1);
    const uint64_t after = q4_resident_memory();
    CHECK(after >= before + n / 2, "resident memory %" PRIu64 " -> %" PRIu64 " after writing %zu bytes", before, after, n);
    free((void *) block);
#else
    CHECK(q4_resident_memory() == 0, "resident memory is not read on this system");
#endif
}

int main(void) {
    test_divu64();
    test_rounding();
    test_float_keys();
    test_rng();
    test_weights_name();
    test_resident_memory();
    if (failures) { fprintf(stderr, "%d failures\n", failures); return 1; }
    printf("bits: all tests passed\n");
    return 0;
}
