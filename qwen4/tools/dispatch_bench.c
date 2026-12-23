/* dispatch_bench.c - cost of one Metal dispatch through GGML.
 *
 *   dispatch_bench [N_OPS]        roofs, then the mat-vec table
 *   dispatch_bench mv [FILTER]    only the mat-vec table (cases containing FILTER)
 *   dispatch_bench sweep [TYPE]   latency of one chained mat-vec against its shape
 *                                 (TYPE as ggml names it: q8_0, f32, q5_K, ...)
 *   dispatch_bench gdn            the gated delta-net recurrence of one token,
 *                                 30 layers chained (us per layer)
 *   dispatch_bench hc [FILE]      q4's hyper-connection mixer of one token, 80
 *                                 chained (us per mixer); with FILE, the stage
 *                                 outputs of the check case instead
 *   dispatch_bench check FILE     each mat-vec case once on fixed pseudo-random
 *                                 data, outputs written to FILE: run it under two
 *                                 settings (e.g. GGML_METAL_MV_TUNE=0,
 *                                 GGML_METAL_SILU_MV=0 for the silu + mat-vec
 *                                 cases, GGML_METAL_GDN_STEP=0 for the delta-net
 *                                 step, GGML_METAL_HC_STEP=0 for the
 *                                 hyper-connection step, GGML_METAL_MOE_TAIL=0
 *                                 for the MoE tail, GGML_METAL_CONV_STEP=0 for
 *                                 the delta-net convolution, GGML_METAL_TOPK_MT=0
 *                                 for the top-k, GGML_METAL_TOPK_ONE=0 for the
 *                                 top-k with k = 1, GGML_METAL_QSA_SELECT=0 for
 *                                 the QSA selection) and cmp; the router's top-k
 *                                 case has no switch
 *   dispatch_bench tail FILE      the "moe tail" check case alone
 *
 * Times graphs of N tiny ops on the GPU backend:
 *   chain:  each op reads the previous one (a barrier between every dispatch)
 *   fan:    N independent ops (concurrent encoding, no barriers)
 * and a streaming read (a mat-vec over a large F16 matrix) for the bandwidth
 * roof. Per-op time of the chain = the latency a dependent stage adds to a
 * decode step (Metalworking ch. 3: measure the roof, do not assume it). */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <time.h>
#include <math.h>

#include "ggml.h"
#include "ggml-alloc.h"
#include "ggml-backend.h"

static double now_ms(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return ts.tv_sec * 1e3 + ts.tv_nsec / 1e6;
}

/* GGML's log: errors only, everything with DISPATCH_BENCH_VERBOSE=1 (e.g. with
 * GGML_METAL_FUSION_DEBUG=1, to see which fusions fired) */
static void quiet(enum ggml_log_level level, const char *text, void *user) {
    (void) user;
    static int verbose = -1;
    if (verbose < 0) verbose = getenv("DISPATCH_BENCH_VERBOSE") != NULL;
    if (verbose || level == GGML_LOG_LEVEL_ERROR) fputs(text, stderr);
}

typedef struct ggml_cgraph *(*build_fn)(struct ggml_context *ctx, int n);

static struct ggml_cgraph *build_chain(struct ggml_context *ctx, int n) {
    struct ggml_cgraph *gf = ggml_new_graph_custom(ctx, n + 16, false);
    struct ggml_tensor *x = ggml_new_tensor_1d(ctx, GGML_TYPE_F32, 1024);
    ggml_set_input(x);
    for (int i = 0; i < n; i++) x = ggml_scale(ctx, x, 1.0f);
    ggml_set_output(x);
    ggml_build_forward_expand(gf, x);
    return gf;
}

static struct ggml_cgraph *build_fan(struct ggml_context *ctx, int n) {
    struct ggml_cgraph *gf = ggml_new_graph_custom(ctx, 2 * n + 16, false);
    struct ggml_tensor *x = ggml_new_tensor_1d(ctx, GGML_TYPE_F32, 1024);
    ggml_set_input(x);
    for (int i = 0; i < n; i++) {
        struct ggml_tensor *y = ggml_scale(ctx, x, 1.0f);
        ggml_set_output(y);
        ggml_build_forward_expand(gf, y);
    }
    return gf;
}

/* rows x 4096 F16 matrix times a vector: bytes read ~= rows * 8 KiB */
static int g_rows = 131072;
static struct ggml_cgraph *build_stream(struct ggml_context *ctx, int n) {
    (void) n;
    struct ggml_cgraph *gf = ggml_new_graph_custom(ctx, 16, false);
    struct ggml_tensor *w = ggml_new_tensor_2d(ctx, GGML_TYPE_F16, 4096, g_rows);
    struct ggml_tensor *x = ggml_new_tensor_1d(ctx, GGML_TYPE_F32, 4096);
    ggml_set_input(w);
    ggml_set_input(x);
    struct ggml_tensor *y = ggml_mul_mat(ctx, w, x);
    ggml_set_output(y);
    ggml_build_forward_expand(gf, y);
    return gf;
}

/* N independent mat-vecs over separate weights of one type and shape, the
 * way a decode step meets them: bytes / time = the kernel's achieved GB/s.
 * Expert cases pick 8 distinct experts per matrix, so the 8 reads do not hit
 * the same cached expert. */
static enum ggml_type g_type;
static int g_k, g_m, g_n_mats, g_experts;
static struct ggml_tensor *g_w[512], *g_ids[512], *g_x, *g_y[512];
static struct ggml_cgraph *build_typed(struct ggml_context *ctx, int n) {
    (void) n;
    struct ggml_cgraph *gf = ggml_new_graph_custom(ctx, 4 * g_n_mats + 16, false);
    struct ggml_tensor *x = ggml_new_tensor_2d(ctx, GGML_TYPE_F32, g_k, 1);
    ggml_set_input(x);
    g_x = x;
    for (int i = 0; i < g_n_mats; i++) {
        struct ggml_tensor *y;
        if (g_experts) {   /* 8 of g_experts experts, as the MoE reads them */
            struct ggml_tensor *w = ggml_new_tensor_3d(ctx, g_type, g_k, g_m, g_experts);
            struct ggml_tensor *ids = ggml_new_tensor_2d(ctx, GGML_TYPE_I32, 8, 1);
            ggml_set_input(w);
            ggml_set_input(ids);
            ggml_set_name(ids, "ids");
            y = ggml_mul_mat_id(ctx, w, ggml_reshape_3d(ctx, x, g_k, 1, 1), ids);
            g_w[i] = w;
            g_ids[i] = ids;
        } else {
            struct ggml_tensor *w = ggml_new_tensor_2d(ctx, g_type, g_k, g_m);
            ggml_set_input(w);
            y = ggml_mul_mat(ctx, w, x);
            g_w[i] = w;
            g_ids[i] = NULL;
        }
        ggml_set_output(y);
        ggml_build_forward_expand(gf, y);
        g_y[i] = y;
    }
    return gf;
}

/* the same mat-vecs as a dependency chain, as a decode step meets them: each
 * one reads the previous output (its first K values, or zero-padded to K; the
 * padding is a dispatch of its own, timed alone by build_pad_chain and taken
 * off) */
static struct ggml_cgraph *build_typed_chain(struct ggml_context *ctx, int n) {
    (void) n;
    struct ggml_cgraph *gf = ggml_new_graph_custom(ctx, 8 * g_n_mats + 16, false);
    struct ggml_tensor *x = ggml_new_tensor_2d(ctx, GGML_TYPE_F32, g_k, 1);
    ggml_set_input(x);
    g_x = x;
    for (int i = 0; i < g_n_mats; i++) {
        struct ggml_tensor *y;
        if (g_experts) {
            struct ggml_tensor *w = ggml_new_tensor_3d(ctx, g_type, g_k, g_m, g_experts);
            struct ggml_tensor *ids = ggml_new_tensor_2d(ctx, GGML_TYPE_I32, 8, 1);
            ggml_set_input(w);
            ggml_set_input(ids);
            y = ggml_mul_mat_id(ctx, w, ggml_reshape_3d(ctx, x, g_k, 1, 1), ids);   /* [M, 8, 1] */
            g_ids[i] = ids;
        } else {
            /* DISPATCH_BENCH_SAME_W=1: every mat-vec reads the first one's weights, which
             * are then warm in the caches and the GPU's TLB: the difference from the
             * default is what cold weights cost a stage */
            static struct ggml_tensor *w0;
            struct ggml_tensor *w = i > 0 && getenv("DISPATCH_BENCH_SAME_W") ? w0 : ggml_new_tensor_2d(ctx, g_type, g_k, g_m);
            if (i == 0) w0 = w;
            ggml_set_input(w);
            y = ggml_mul_mat(ctx, w, x);
            g_ids[i] = NULL;
        }
        const int64_t m = ggml_nelements(y);
        y = ggml_reshape_2d(ctx, y, m, 1);
        x = m >= g_k ? ggml_view_2d(ctx, y, g_k, 1, y->nb[1], 0) : ggml_pad(ctx, y, (int) (g_k - m), 0, 0, 0);
    }
    ggml_set_output(x);
    ggml_build_forward_expand(gf, x);
    return gf;
}

/* 8 distinct experts for matrix i */
static void set_ids(int i) {
    int32_t ids[8];
    for (int j = 0; j < 8; j++) ids[j] = (int32_t) ((i * 37 + j * 29 + 3) % g_experts);
    ggml_backend_tensor_set(g_ids[i], ids, 0, sizeof ids);
}

static uint64_t g_rng = 0x9e3779b97f4a7c15ull;
static float frand(void) {   /* xorshift64*, uniform in [-1, 1) */
    g_rng ^= g_rng >> 12; g_rng ^= g_rng << 25; g_rng ^= g_rng >> 27;
    return (float) ((g_rng * 0x2545f4914f6cdd1dull) >> 40) / (float) (1 << 23) - 1.0f;
}

static double time_graph(ggml_backend_t be, build_fn fn, int n, int reps) {
    struct ggml_init_params ip = { .mem_size = (size_t) (2 * n + 64) * ggml_tensor_overhead() + ggml_graph_overhead_custom(2 * n + 64, false),
                                   .no_alloc = true };
    struct ggml_context *ctx = ggml_init(ip);
    struct ggml_cgraph *gf = fn(ctx, n);
    ggml_backend_buffer_t buf = ggml_backend_alloc_ctx_tensors(ctx, be);
    ggml_backend_buffer_clear(buf, 0);
    if ((fn == build_typed || fn == build_typed_chain) && g_experts) for (int i = 0; i < g_n_mats; i++) set_ids(i);
    ggml_backend_graph_compute(be, gf);   /* warm-up: pipelines compiled, buffers resident */
    /* then ~300 ms of the same work, so the GPU reaches its sustained clock */
    for (const double t_end = now_ms() + 300; now_ms() < t_end; ) ggml_backend_graph_compute(be, gf);
    /* best of `reps` runs, and of at least 100 ms of runs: a short graph needs many samples
     * for its minimum to be free of the machine's other work */
    double best = 1e30;
    const double t_min = now_ms() + 100;
    for (int r = 0; r < reps || now_ms() < t_min; r++) {
        const double t0 = now_ms();
        ggml_backend_graph_compute(be, gf);
        const double dt = now_ms() - t0;
        if (dt < best) best = dt;
    }
    ggml_backend_buffer_free(buf);
    ggml_free(ctx);
    return best;
}

/* the glue of build_typed_chain alone, for a mat-vec with fewer rows than values per row:
 * view the first M values, pad back to K; its latency is subtracted from that chain's */
static struct ggml_cgraph *build_pad_chain(struct ggml_context *ctx, int n) {
    (void) n;
    struct ggml_cgraph *gf = ggml_new_graph_custom(ctx, 8 * g_n_mats + 16, false);
    struct ggml_tensor *x = ggml_new_tensor_2d(ctx, GGML_TYPE_F32, g_k, 1);
    ggml_set_input(x);
    for (int i = 0; i < g_n_mats; i++) x = ggml_pad(ctx, ggml_view_2d(ctx, x, g_m, 1, x->nb[1], 0), g_k - g_m, 0, 0, 0);
    ggml_set_output(x);
    ggml_build_forward_expand(gf, x);
    return gf;
}

static const struct { const char *what; enum ggml_type t; int k, m, n_mats, experts; } cases[] = {
    { "attn_qkv_gate  2048->12288", GGML_TYPE_Q8_0, 2048, 12288, 30, 0 },
    { "ssm_out        4096->2048 ", GGML_TYPE_Q8_0, 4096, 2048, 30, 0 },
    { "output head    2048->248320", GGML_TYPE_Q8_0, 2048, 248320, 1, 0 },
    { "hc down_inject 8192->260  ", GGML_TYPE_Q8_0, 8192, 260, 80, 0 },
    { "hc up q8_0     256->8192  ", GGML_TYPE_Q8_0, 256, 8192, 80, 0 },
    { "hc up q5_K     256->8192  ", GGML_TYPE_Q5_K, 256, 8192, 80, 0 },
    { "router f32     2048->256  ", GGML_TYPE_F32, 2048, 256, 40, 0 },
    { "shexp q8_0     2048->512  ", GGML_TYPE_Q8_0, 2048, 512, 80, 0 },
    { "shexp q5_K     2048->512  ", GGML_TYPE_Q5_K, 2048, 512, 80, 0 },
    { "down_shexp q8_0 512->2048 ", GGML_TYPE_Q8_0, 512, 2048, 40, 0 },
    { "up_exps iq4_xs 2048->512 x8", GGML_TYPE_IQ4_XS, 2048, 512, 40, 256 },
    { "up_exps q4_K   2048->512 x8", GGML_TYPE_Q4_K, 2048, 512, 40, 256 },
    { "up_exps q5_K   2048->512 x8", GGML_TYPE_Q5_K, 2048, 512, 40, 256 },
    { "down_exps q6_K 512->2048 x8", GGML_TYPE_Q6_K, 512, 2048, 40, 256 },
    { "down_exps q5_K 512->2048 x8", GGML_TYPE_Q5_K, 512, 2048, 40, 256 },
    /* the large Q8_0 shapes at fewer bits (docs/OPTIMIZATIONS.md, "Fewer bytes per token") */
    { "qkv_gate q6_K  2048->12288", GGML_TYPE_Q6_K, 2048, 12288, 30, 0 },
    { "qkv_gate q5_K  2048->12288", GGML_TYPE_Q5_K, 2048, 12288, 30, 0 },
    { "qkv_gate q4_K  2048->12288", GGML_TYPE_Q4_K, 2048, 12288, 30, 0 },
    { "ssm_out q6_K   4096->2048 ", GGML_TYPE_Q6_K, 4096, 2048, 30, 0 },
    { "head q6_K      2048->248320", GGML_TYPE_Q6_K, 2048, 248320, 1, 0 },
    { "head q5_K      2048->248320", GGML_TYPE_Q5_K, 2048, 248320, 1, 0 },
};
#define N_CASES ((int) (sizeof cases / sizeof cases[0]))

static void run_table(ggml_backend_t be, const char *filter, double t1) {
    for (int c = 0; c < N_CASES; c++) {
        if (filter && !strstr(cases[c].what, filter)) continue;
        g_type = cases[c].t; g_k = cases[c].k; g_m = cases[c].m; g_n_mats = cases[c].n_mats; g_experts = cases[c].experts;
        const double ts = time_graph(be, build_typed, 4 * g_n_mats, 20) - t1;
        double tc = time_graph(be, build_typed_chain, 8 * g_n_mats, 20) - t1;
        const double rows = (double) g_m * (g_experts ? 8 : 1);
        if (!g_experts && g_m < g_k) tc -= time_graph(be, build_pad_chain, 8 * g_n_mats, 20) - t1;   /* the chain's own glue */
        const double gb = g_n_mats * rows * ggml_row_size(g_type, g_k) / 1e9;
        printf("%-28s %-7s x%-3d %6.1f MB  concurrent %6.1f GB/s  chained %6.1f GB/s %5.1f us/op\n", cases[c].what,
               ggml_type_name(g_type), g_n_mats, gb * 1e3, gb / (ts / 1e3), gb / (tc / 1e3), tc * 1e3 / g_n_mats);
    }
}

/* the latency of one mat-vec in a dependency chain against its shape: what is left after
 * the time its bytes take at the streaming rate is the cost of being a stage of its own */
static void run_sweep(ggml_backend_t be, enum ggml_type type, double t1) {
    static const int ks[] = { 256, 512, 2048, 4096, 8192 }, ms[] = { 64, 256, 1024, 4096, 16384 };
    printf("%s: us per chained mat-vec (bytes at 350 GB/s), K values per row down, M rows across\n       ", ggml_type_name(type));
    for (int j = 0; j < 5; j++) printf("       M=%-6d    ", ms[j]);
    printf("\n");
    for (int i = 0; i < 5; i++) {
        printf("K=%-5d", ks[i]);
        for (int j = 0; j < 5; j++) {
            const double bytes = (double) ms[j] * ggml_row_size(type, ks[i]);
            g_type = type; g_k = ks[i]; g_m = ms[j]; g_experts = 0;
            g_n_mats = bytes * 400 > 1.5e9 ? (int) (1.5e9 / bytes) : 400;   /* long chains: the GPU stays at its sustained clock */
            if (g_n_mats < 4) g_n_mats = 4;
            double tc = time_graph(be, build_typed_chain, 8 * g_n_mats, 20) - t1;
            if (g_m < g_k) tc -= time_graph(be, build_pad_chain, 8 * g_n_mats, 20) - t1;
            printf("  %6.1f (%6.1f)  ", tc * 1e3 / g_n_mats, bytes / 350e9 * 1e6);
            fflush(stdout);
        }
        printf("\n");
    }
}

/* GGML patch 0002: silu fused into the Q8_0 mat-vec of one token (the
 * hyper-connection up projection, 256 -> 8192), on inputs of several
 * magnitudes up to where exp(-x) overflows; outputs appended to f */
static void check_silu_mv(ggml_backend_t be, FILE *f) {
    static const float scales[] = { 1e-3f, 0.1f, 1.0f, 4.0f, 16.0f, 100.0f };
    const int k = 256, m = 8192;
    for (size_t s = 0; s < sizeof scales / sizeof scales[0]; s++) {
        g_rng = 0x2545f4914f6cdd1dull + (uint64_t) s;
        struct ggml_init_params ip = { .mem_size = 16 * ggml_tensor_overhead() + ggml_graph_overhead_custom(16, false), .no_alloc = true };
        struct ggml_context *ctx = ggml_init(ip);
        struct ggml_tensor *w = ggml_new_tensor_2d(ctx, GGML_TYPE_Q8_0, k, m);
        struct ggml_tensor *x = ggml_new_tensor_1d(ctx, GGML_TYPE_F32, k);
        struct ggml_tensor *y = ggml_mul_mat(ctx, w, ggml_silu(ctx, x));
        ggml_set_input(x);
        ggml_set_output(y);
        struct ggml_cgraph *gf = ggml_new_graph_custom(ctx, 16, false);
        ggml_build_forward_expand(gf, y);
        ggml_backend_buffer_t buf = ggml_backend_alloc_ctx_tensors(ctx, be);
        float *src = malloc((size_t) m * k * sizeof *src);
        void *q = malloc(ggml_nbytes(w));
        for (int64_t i = 0; i < (int64_t) m * k; i++) src[i] = frand();
        ggml_quantize_chunk(GGML_TYPE_Q8_0, src, q, 0, m, k, NULL);
        ggml_backend_tensor_set(w, q, 0, ggml_nbytes(w));
        for (int i = 0; i < k; i++) src[i] = frand() * scales[s];
        ggml_backend_tensor_set(x, src, 0, (size_t) k * sizeof *src);
        ggml_backend_graph_compute(be, gf);
        float *out = malloc(ggml_nbytes(y));
        ggml_backend_tensor_get(y, out, 0, ggml_nbytes(y));
        fwrite(out, 1, ggml_nbytes(y), f);
        uint64_t h = 1469598103934665603ull;
        for (size_t i = 0; i < ggml_nbytes(y); i++) h = (h ^ ((const unsigned char *) out)[i]) * 1099511628211ull;
        printf("silu+mv q8_0 256->8192 |x|<%-6g %016llx\n", (double) scales[s], (unsigned long long) h);
        free(out); free(q); free(src);
        ggml_backend_buffer_free(buf);
        ggml_free(ctx);
    }
}

/* Qwen4's gated delta-net recurrence for one token: S_v = 128, 16 key heads,
 * 32 value heads, scalar gate. g_gdn_n layers, each with its own state (as in a
 * decode step); in the chained form the next layer's v is this layer's output,
 * so every recurrence waits for the previous one. */
static int g_gdn_n = 30;
static struct ggml_tensor *g_gq, *g_gk, *g_gv, *g_gg, *g_gb, *g_gs[64], *g_gout[64];
static struct ggml_cgraph *build_gdn(struct ggml_context *ctx, int chained) {
    struct ggml_cgraph *gf = ggml_new_graph_custom(ctx, 8 * g_gdn_n + 16, false);
    const int S = 128, Hk = 16, Hv = 32;
    g_gq = ggml_new_tensor_4d(ctx, GGML_TYPE_F32, S, Hk, 1, 1);
    g_gk = ggml_new_tensor_4d(ctx, GGML_TYPE_F32, S, Hk, 1, 1);
    g_gv = ggml_new_tensor_4d(ctx, GGML_TYPE_F32, S, Hv, 1, 1);
    g_gg = ggml_new_tensor_4d(ctx, GGML_TYPE_F32, 1, Hv, 1, 1);
    g_gb = ggml_new_tensor_4d(ctx, GGML_TYPE_F32, 1, Hv, 1, 1);
    ggml_set_input(g_gq); ggml_set_input(g_gk); ggml_set_input(g_gv); ggml_set_input(g_gg); ggml_set_input(g_gb);
    struct ggml_tensor *v = g_gv;
    for (int i = 0; i < g_gdn_n; i++) {
        g_gs[i] = ggml_new_tensor_4d(ctx, GGML_TYPE_F32, S, S, Hv, 1);
        ggml_set_input(g_gs[i]);
        struct ggml_tensor *r = ggml_gated_delta_net_ext(ctx, g_gq, g_gk, v, g_gg, g_gb, g_gs[i], NULL, NULL, NULL, NULL, false);
        ggml_set_output(r);
        ggml_build_forward_expand(gf, r);
        g_gout[i] = r;
        if (chained) v = ggml_view_4d(ctx, r, S, Hv, 1, 1, ggml_row_size(r->type, S), ggml_row_size(r->type, S * Hv),
                                      ggml_row_size(r->type, S * Hv), 0);
    }
    return gf;
}
static struct ggml_cgraph *build_gdn_chain(struct ggml_context *ctx, int n) { (void) n; return build_gdn(ctx, 1); }

static void set_f32(struct ggml_tensor *t, float scale, float offset) {
    const int64_t n = ggml_nelements(t);
    float *v = malloc((size_t) n * sizeof *v);
    for (int64_t i = 0; i < n; i++) v[i] = frand() * scale + offset;
    ggml_backend_tensor_set(t, v, 0, (size_t) n * sizeof *v);
    free(v);
}

/* the recurrence on fixed data, unchained: outputs (attention and states) to f */
static void check_gdn(ggml_backend_t be, FILE *f) {
    const int n = g_gdn_n;
    g_gdn_n = 4;
    struct ggml_init_params ip = { .mem_size = 64 * ggml_tensor_overhead() + ggml_graph_overhead_custom(64, false), .no_alloc = true };
    struct ggml_context *ctx = ggml_init(ip);
    struct ggml_cgraph *gf = build_gdn(ctx, 0);
    ggml_backend_buffer_t buf = ggml_backend_alloc_ctx_tensors(ctx, be);
    g_rng = 0x51ed2701a3b4c5d6ull;
    set_f32(g_gq, 0.09f, 0.0f); set_f32(g_gk, 0.09f, 0.0f); set_f32(g_gv, 1.0f, 0.0f);
    set_f32(g_gg, 0.5f, -0.6f); set_f32(g_gb, 0.45f, 0.5f);
    for (int i = 0; i < g_gdn_n; i++) set_f32(g_gs[i], 0.05f * (float) (i + 1), 0.0f);
    ggml_backend_graph_compute(be, gf);
    uint64_t h = 1469598103934665603ull;
    for (int i = 0; i < g_gdn_n; i++) {
        float *out = malloc(ggml_nbytes(g_gout[i]));
        ggml_backend_tensor_get(g_gout[i], out, 0, ggml_nbytes(g_gout[i]));
        fwrite(out, 1, ggml_nbytes(g_gout[i]), f);
        for (size_t j = 0; j < ggml_nbytes(g_gout[i]); j++) h = (h ^ ((const unsigned char *) out)[j]) * 1099511628211ull;
        free(out);
    }
    printf("gated delta-net S=128 Hv=32 x%d   %016llx\n", g_gdn_n, (unsigned long long) h);
    ggml_backend_buffer_free(buf);
    ggml_free(ctx);
    g_gdn_n = n;
}

/* GGML patch 0003: one token of a delta-net layer from the q/k norms to the
 * gated output norm, built as src/qwen4.c builds it (same nodes, same order,
 * same views, the state read and written in place). Under GGML_METAL_GDN_STEP
 * unset it runs as one kernel, under =0 as the unfused kernels. The gated
 * output and the state go to f. If stages is not NULL, the intermediates of
 * the unfused kernels go there too (q4_gdn_step_stages layout). */
static void gdn_step_run(ggml_backend_t be, FILE *f, FILE *stages) {
    const int S = 128, Hk = 16, Hv = 32, T = 1;
    const int n_z = S * Hv, n_qkv = 2 * S * Hk + S * Hv, channels = n_qkv;
    const float eps = 1e-6f;
    struct ggml_init_params ip = { .mem_size = 128 * ggml_tensor_overhead() + ggml_graph_overhead_custom(128, false), .no_alloc = true };
    struct ggml_context *ctx = ggml_init(ip);
    struct ggml_cgraph *gf = ggml_new_graph_custom(ctx, 128, false);

    struct ggml_tensor *qkvz = ggml_new_tensor_2d(ctx, GGML_TYPE_F32, n_qkv + n_z, T);   /* the z half is read */
    struct ggml_tensor *ba   = ggml_new_tensor_2d(ctx, GGML_TYPE_F32, 2 * Hv, T);
    struct ggml_tensor *conv = ggml_new_tensor_3d(ctx, GGML_TYPE_F32, channels, T, 1);   /* silu(conv) output */
    struct ggml_tensor *dt   = ggml_new_tensor_1d(ctx, GGML_TYPE_F32, Hv);
    struct ggml_tensor *a    = ggml_new_tensor_1d(ctx, GGML_TYPE_F32, Hv);
    struct ggml_tensor *w    = ggml_new_tensor_1d(ctx, GGML_TYPE_F32, S);
    struct ggml_tensor *ssm  = ggml_new_tensor_1d(ctx, GGML_TYPE_F32, (int64_t) S * S * Hv);
    ggml_set_input(qkvz); ggml_set_input(ba); ggml_set_input(conv); ggml_set_input(ssm);

    struct ggml_tensor *z     = ggml_view_2d(ctx, qkvz, n_z, T, qkvz->nb[1], ggml_row_size(qkvz->type, n_qkv));
    struct ggml_tensor *beta  = ggml_view_4d(ctx, ba, 1, Hv, T, 1, ggml_element_size(ba), ba->nb[1], ba->nb[1] * T, 0);
    struct ggml_tensor *alpha = ggml_view_3d(ctx, ba, Hv, T, 1, ba->nb[1], ba->nb[1] * T, ggml_row_size(ba->type, Hv));
    ggml_build_forward_expand(gf, beta);
    ggml_build_forward_expand(gf, alpha);
    const size_t nb1 = ggml_row_size(conv->type, channels);
    struct ggml_tensor *q  = ggml_view_4d(ctx, conv, S, Hk, T, 1, ggml_row_size(conv->type, S), nb1, nb1 * T, 0);
    struct ggml_tensor *k  = ggml_view_4d(ctx, conv, S, Hk, T, 1, ggml_row_size(conv->type, S), nb1, nb1 * T, ggml_row_size(conv->type, S * Hk));
    struct ggml_tensor *v  = ggml_view_4d(ctx, conv, S, Hv, T, 1, ggml_row_size(conv->type, S), nb1, nb1 * T, ggml_row_size(conv->type, 2 * S * Hk));
    struct ggml_tensor *z4 = ggml_view_4d(ctx, z, S, Hv, T, 1, ggml_row_size(z->type, S), z->nb[1], z->nb[1] * T, 0);
    struct ggml_tensor *s0 = ggml_reshape_4d(ctx, ssm, S, S, Hv, 1);
    ggml_build_forward_expand(gf, q);
    ggml_build_forward_expand(gf, k);
    ggml_build_forward_expand(gf, v);
    ggml_build_forward_expand(gf, z4);
    ggml_build_forward_expand(gf, s0);

    struct ggml_tensor *qn = ggml_scale(ctx, ggml_rms_norm(ctx, q, eps / S), 1.0f / sqrtf((float) S));
    struct ggml_tensor *kn = ggml_scale(ctx, ggml_rms_norm(ctx, k, eps / S), 1.0f / sqrtf((float) S));
    ggml_build_forward_expand(gf, qn);
    ggml_build_forward_expand(gf, kn);
    struct ggml_tensor *add  = ggml_add(ctx, alpha, dt);
    struct ggml_tensor *sp   = ggml_softplus(ctx, add);
    struct ggml_tensor *gate = ggml_mul(ctx, sp, a);
    struct ggml_tensor *gr   = ggml_reshape_4d(ctx, gate, 1, Hv, T, 1);
    ggml_build_forward_expand(gf, gr);
    struct ggml_tensor *bs = ggml_sigmoid(ctx, beta);
    ggml_build_forward_expand(gf, bs);

    struct ggml_tensor *r  = ggml_gated_delta_net_ext(ctx, qn, kn, v, gr, bs, s0, NULL, NULL, NULL, NULL, false);
    struct ggml_tensor *s1 = ggml_view_1d(ctx, r, (int64_t) S * S * Hv, ggml_row_size(r->type, (int64_t) S * Hv * T));
    ggml_build_forward_expand(gf, ggml_cpy(ctx, s1, ssm));
    struct ggml_tensor *o  = ggml_view_4d(ctx, r, S, Hv, T, 1, ggml_row_size(r->type, S), ggml_row_size(r->type, S * Hv),
                                          ggml_row_size(r->type, (int64_t) S * Hv * T), 0);
    struct ggml_tensor *on = ggml_mul(ctx, ggml_rms_norm(ctx, o, eps), w);
    struct ggml_tensor *zs = ggml_sigmoid(ctx, z4);
    struct ggml_tensor *out = ggml_mul(ctx, on, zs);
    ggml_set_output(out);
    ggml_build_forward_expand(gf, out);

    ggml_backend_buffer_t buf = ggml_backend_alloc_ctx_tensors(ctx, be);
    /* magnitudes of Qwen4's layer inputs: conv outputs and gates of order 1, the
     * decay log a negative, the state small */
    set_f32(qkvz, 3.0f, 0.0f); set_f32(ba, 3.0f, 0.0f); set_f32(conv, 1.5f, 0.2f);
    set_f32(dt, 2.0f, 0.0f); set_f32(a, 4.0f, -4.5f); set_f32(w, 0.5f, 1.0f);
    set_f32(ssm, 0.08f, 0.0f);
    ggml_backend_graph_compute(be, gf);

    uint64_t h = 1469598103934665603ull;
    struct ggml_tensor *res[2] = { out, ssm };
    for (int i = 0; i < 2; i++) {
        float *buf_o = malloc(ggml_nbytes(res[i]));
        ggml_backend_tensor_get(res[i], buf_o, 0, ggml_nbytes(res[i]));
        fwrite(buf_o, 1, ggml_nbytes(res[i]), f);
        for (size_t j = 0; j < ggml_nbytes(res[i]); j++) h = (h ^ ((const unsigned char *) buf_o)[j]) * 1099511628211ull;
        free(buf_o);
    }
    printf("gdn step S=128 Hk=16 Hv=32 1 token %016llx\n", (unsigned long long) h);

    if (stages) {
        /* per value head h: q, k (of head h %% Hk), sigmoid(z), norm(o)*w, o, then
         * alpha + dt, softplus, gate, sigmoid(beta) and 124 zeros */
        float *st = calloc((size_t) 6 * S * Hv, sizeof *st);
        float *tmp = malloc((size_t) S * S * Hv * sizeof *tmp);
        ggml_backend_tensor_get(qn, tmp, 0, ggml_nbytes(qn));
        for (int hh = 0; hh < Hv; hh++) memcpy(st + 0 * S * Hv + hh * S, tmp + (hh % Hk) * S, S * sizeof *st);
        ggml_backend_tensor_get(kn, tmp, 0, ggml_nbytes(kn));
        for (int hh = 0; hh < Hv; hh++) memcpy(st + 1 * S * Hv + hh * S, tmp + (hh % Hk) * S, S * sizeof *st);
        ggml_backend_tensor_get(zs, st + 2 * S * Hv, 0, ggml_nbytes(zs));
        ggml_backend_tensor_get(on, st + 3 * S * Hv, 0, ggml_nbytes(on));
        ggml_backend_tensor_get(r,  st + 4 * S * Hv, 0, (size_t) S * Hv * sizeof *st);
        float g4[4][32];
        ggml_backend_tensor_get(add,  g4[0], 0, Hv * sizeof(float));
        ggml_backend_tensor_get(sp,   g4[1], 0, Hv * sizeof(float));
        ggml_backend_tensor_get(gate, g4[2], 0, Hv * sizeof(float));
        ggml_backend_tensor_get(bs,   g4[3], 0, Hv * sizeof(float));
        for (int hh = 0; hh < Hv; hh++) for (int j = 0; j < 4; j++) st[5 * S * Hv + hh * S + j] = g4[j][hh];
        fwrite(st, sizeof *st, (size_t) 6 * S * Hv, stages);
        free(tmp); free(st);
    }
    ggml_backend_buffer_free(buf);
    ggml_free(ctx);
}

static void check_gdn_step(ggml_backend_t be, FILE *f) {
    g_rng = 0x6a09e667f3bcc908ull;
    gdn_step_run(be, f, NULL);
}

/* GGML patch 0004: q4's hyper-connection step of one token, built as
 * src/qwen4.c builds it (build_hc_combine, then build_hc_mix): the combine of
 * a block's output into the 4 streams, the norm, the down mat-vec, silu, the
 * up mat-vec and the gated sum over the streams. g_hc_n mixers chained, each
 * one's output standing for the block output the next combine reads. Under
 * GGML_METAL_HC_STEP unset a mixer is 3 kernels, under =0 the 7 unfused ones. */
#define HC_MAX 96
static int g_hc_n = 80;
static struct ggml_tensor *g_hc_out0, *g_hc_res0, *g_hc_li0, *g_hc_wn[HC_MAX], *g_hc_wd[HC_MAX], *g_hc_wu[HC_MAX];
static struct ggml_tensor *g_hc_res[HC_MAX], *g_hc_xn[HC_MAX], *g_hc_cur[HC_MAX];
static struct ggml_cgraph *build_hc(struct ggml_context *ctx, int n) {
    (void) n;
    const int n_embd = 2048, hc = 4, lo_dim = 256;
    struct ggml_cgraph *gf = ggml_new_graph_custom(ctx, 24 * g_hc_n + 16, false);
    g_hc_out0 = ggml_new_tensor_2d(ctx, GGML_TYPE_F32, n_embd, 1);
    g_hc_res0 = ggml_new_tensor_3d(ctx, GGML_TYPE_F32, n_embd, hc, 1);
    g_hc_li0  = ggml_new_tensor_2d(ctx, GGML_TYPE_F32, lo_dim + hc, 1);
    ggml_set_input(g_hc_out0); ggml_set_input(g_hc_res0); ggml_set_input(g_hc_li0);
    struct ggml_tensor *out = g_hc_out0, *res = g_hc_res0, *li = g_hc_li0;
    for (int i = 0; i < g_hc_n; i++) {
        g_hc_wn[i] = ggml_new_tensor_1d(ctx, GGML_TYPE_F32, n_embd * hc);
        g_hc_wd[i] = ggml_new_tensor_2d(ctx, GGML_TYPE_Q8_0, n_embd * hc, lo_dim + hc);
        g_hc_wu[i] = ggml_new_tensor_2d(ctx, GGML_TYPE_Q8_0, lo_dim, n_embd * hc);
        struct ggml_tensor *inject = ggml_view_2d(ctx, li, hc, 1, li->nb[1], ggml_row_size(li->type, lo_dim));
        struct ggml_tensor *w = ggml_scale(ctx, ggml_sigmoid(ctx, inject), 2.0f);
        res = ggml_dsv4_hc_post(ctx, out, res, w, NULL);
        struct ggml_tensor *xn = ggml_mul(ctx, ggml_rms_norm(ctx, res, 1e-6f), ggml_reshape_2d(ctx, g_hc_wn[i], n_embd, hc));
        struct ggml_tensor *xn2 = ggml_reshape_2d(ctx, xn, n_embd * hc, 1);
        li = ggml_mul_mat(ctx, g_hc_wd[i], xn2);
        struct ggml_tensor *lo = ggml_silu(ctx, ggml_view_2d(ctx, li, lo_dim, 1, li->nb[1], 0));
        struct ggml_tensor *gate = ggml_mul_mat(ctx, g_hc_wu[i], lo);
        out = ggml_dsv4_hc_pre_gated(ctx, ggml_reshape_3d(ctx, xn2, n_embd, hc, 1), ggml_reshape_3d(ctx, gate, n_embd, hc, 1), 1.0f);
        g_hc_res[i] = res; g_hc_xn[i] = xn; g_hc_cur[i] = out;
    }
    ggml_set_output(out);
    ggml_build_forward_expand(gf, out);
    return gf;
}

static void set_q8(struct ggml_tensor *t, float scale) {
    const int64_t k = t->ne[0], m = t->ne[1];
    float *src = malloc((size_t) m * k * sizeof *src);
    void *q = malloc(ggml_nbytes(t));
    for (int64_t i = 0; i < m * k; i++) src[i] = frand() * scale;
    ggml_quantize_chunk(GGML_TYPE_Q8_0, src, q, 0, m, k, NULL);
    ggml_backend_tensor_set(t, q, 0, ggml_nbytes(t));
    free(q); free(src);
}

/* 3 chained mixers on fixed data: every residual, normed residual and mixer
 * output to f. If stages is not NULL they go there too, mixer by mixer. */
static void check_hc_step(ggml_backend_t be, FILE *f, FILE *stages) {
    const int n = 3, saved = g_hc_n;
    g_hc_n = n;
    g_rng = 0xbb67ae8584caa73bull;
    struct ggml_init_params ip = { .mem_size = (size_t) (32 * n + 64) * ggml_tensor_overhead() + ggml_graph_overhead_custom(24 * n + 16, false),
                                   .no_alloc = true };
    struct ggml_context *ctx = ggml_init(ip);
    struct ggml_cgraph *gf = build_hc(ctx, 0);
    ggml_backend_buffer_t buf = ggml_backend_alloc_ctx_tensors(ctx, be);
    /* magnitudes of a decode step: streams and block outputs of order 1 with
     * large outliers, norm weights around 1/4, small mat-vec weights */
    set_f32(g_hc_out0, 3.0f, 0.0f); set_f32(g_hc_res0, 12.0f, 0.1f); set_f32(g_hc_li0, 4.0f, 0.0f);
    for (int i = 0; i < n; i++) {
        set_f32(g_hc_wn[i], 0.2f, 0.25f);
        set_q8(g_hc_wd[i], 0.05f);
        set_q8(g_hc_wu[i], i == 1 ? 2.0f : 0.3f);   /* the second mixer saturates its gates */
    }
    ggml_backend_graph_compute(be, gf);
    uint64_t h = 1469598103934665603ull;
    for (int i = 0; i < n; i++) {
        struct ggml_tensor *res[3] = { g_hc_res[i], g_hc_xn[i], g_hc_cur[i] };
        for (int j = 0; j < 3; j++) {
            float *o = malloc(ggml_nbytes(res[j]));
            ggml_backend_tensor_get(res[j], o, 0, ggml_nbytes(res[j]));
            fwrite(o, 1, ggml_nbytes(res[j]), f);
            if (stages) fwrite(o, 1, ggml_nbytes(res[j]), stages);
            for (size_t b = 0; b < ggml_nbytes(res[j]); b++) h = (h ^ ((const unsigned char *) o)[b]) * 1099511628211ull;
            free(o);
        }
    }
    printf("hc step n_embd=2048 hc=4 lo=256 x%d   %016llx\n", n, (unsigned long long) h);
    ggml_backend_buffer_free(buf);
    ggml_free(ctx);
    g_hc_n = saved;
}

/* GGML patch 0006: the tail of q4's MoE block of one token with the combine that
 * follows it, built as src/qwen4.c builds it (build_moe, build_hc_combine,
 * build_hc_mix): the weighted sum of 8 routed experts, the shared expert times
 * its gate added, the combine into the 4 streams, the norm. 3 of them chained
 * through the streams, on fixed data; every residual and normed residual to f. */
static void check_moe_tail(ggml_backend_t be, FILE *f) {
    enum { N = 3, NU = 8 };
    const int n_embd = 2048, hc = 4, lo_dim = 256;
    g_rng = 0x3c6ef372fe94f82bull;
    struct ggml_init_params ip = { .mem_size = (size_t) (64 * N + 64) * ggml_tensor_overhead() + ggml_graph_overhead_custom(64 * N + 16, false),
                                   .no_alloc = true };
    struct ggml_context *ctx = ggml_init(ip);
    struct ggml_cgraph *gf = ggml_new_graph_custom(ctx, 64 * N + 16, false);
    struct ggml_tensor *ex[N], *wt[N], *sh[N], *g[N], *li[N], *wn[N], *res_o[N], *xn_o[N];
    struct ggml_tensor *res = ggml_new_tensor_3d(ctx, GGML_TYPE_F32, n_embd, hc, 1), *res0 = res;
    ggml_set_input(res);
    for (int i = 0; i < N; i++) {
        ex[i] = ggml_new_tensor_3d(ctx, GGML_TYPE_F32, n_embd, NU, 1);
        wt[i] = ggml_new_tensor_3d(ctx, GGML_TYPE_F32, 1, NU, 1);
        sh[i] = ggml_new_tensor_2d(ctx, GGML_TYPE_F32, n_embd, 1);
        g[i]  = ggml_new_tensor_2d(ctx, GGML_TYPE_F32, 1, 1);
        li[i] = ggml_new_tensor_2d(ctx, GGML_TYPE_F32, lo_dim + hc, 1);
        wn[i] = ggml_new_tensor_1d(ctx, GGML_TYPE_F32, n_embd * hc);
        ggml_set_input(ex[i]); ggml_set_input(wt[i]); ggml_set_input(sh[i]); ggml_set_input(g[i]); ggml_set_input(li[i]); ggml_set_input(wn[i]);
        struct ggml_tensor *m = ggml_mul(ctx, ex[i], wt[i]);
        ggml_build_forward_expand(gf, m);
        struct ggml_tensor *moe = NULL;
        for (int e = 0; e < NU; e++) {
            struct ggml_tensor *v = ggml_view_2d(ctx, m, n_embd, 1, m->nb[2], (size_t) e * m->nb[1]);
            ggml_build_forward_expand(gf, v);
            moe = e == 0 ? v : ggml_add(ctx, moe, v);
        }
        struct ggml_tensor *out = ggml_add(ctx, moe, ggml_mul(ctx, sh[i], g[i]));
        struct ggml_tensor *inject = ggml_view_2d(ctx, li[i], hc, 1, li[i]->nb[1], ggml_row_size(li[i]->type, lo_dim));
        res = ggml_dsv4_hc_post(ctx, out, res, ggml_scale(ctx, ggml_sigmoid(ctx, inject), 2.0f), NULL);
        struct ggml_tensor *xn = ggml_mul(ctx, ggml_rms_norm(ctx, res, 1e-6f), ggml_reshape_2d(ctx, wn[i], n_embd, hc));
        ggml_set_output(xn);
        ggml_build_forward_expand(gf, xn);
        res_o[i] = res; xn_o[i] = xn;
    }
    ggml_set_output(res);
    ggml_backend_buffer_t buf = ggml_backend_alloc_ctx_tensors(ctx, be);
    /* magnitudes of a decode step: expert outputs and streams of order 1 with large
     * outliers, routing weights that sum to 1, a gate in (0, 1) */
    set_f32(res0, 12.0f, 0.1f);
    for (int i = 0; i < N; i++) {
        float w[NU], sum = 0.0f;
        for (int e = 0; e < NU; e++) { w[e] = 0.55f + 0.45f * frand(); sum += w[e]; }
        for (int e = 0; e < NU; e++) w[e] /= sum;
        ggml_backend_tensor_set(wt[i], w, 0, sizeof w);
        const float gate = 0.5f + 0.4f * frand();
        ggml_backend_tensor_set(g[i], &gate, 0, sizeof gate);
        set_f32(ex[i], i == 1 ? 40.0f : 3.0f, 0.0f);
        set_f32(sh[i], 2.0f, 0.0f);
        set_f32(li[i], 4.0f, 0.0f);
        set_f32(wn[i], 0.2f, 0.25f);
    }
    ggml_backend_graph_compute(be, gf);
    uint64_t h = 1469598103934665603ull;
    for (int i = 0; i < N; i++) {
        struct ggml_tensor *o2[2] = { res_o[i], xn_o[i] };
        for (int j = 0; j < 2; j++) {
            float *o = malloc(ggml_nbytes(o2[j]));
            ggml_backend_tensor_get(o2[j], o, 0, ggml_nbytes(o2[j]));
            fwrite(o, 1, ggml_nbytes(o2[j]), f);
            for (size_t b = 0; b < ggml_nbytes(o2[j]); b++) h = (h ^ ((const unsigned char *) o)[b]) * 1099511628211ull;
            free(o);
        }
    }
    printf("moe tail n_embd=2048 experts=8 hc=4 x%d    %016llx\n", N, (unsigned long long) h);
    ggml_backend_buffer_free(buf);
    ggml_free(ctx);
}

/* GGML patch 0007: the causal convolution of one token, built as src/qwen4.c builds
 * it (build_deltanet with K = 4 taps; the n-gram embedding's with 10, dilated):
 * the cached columns and the new one, the cache update, SSM_CONV + silu. 3 steps
 * chained through the cache and through the values (a step's output is the next
 * one's new column), on fixed data with values up to where exp(-x) overflows; the
 * first step of a K that is not 4 has the dilated kernel's zeros (taps 0, 3, 6, ..
 * kept). Every output and the final cache to f. */
static void check_conv_step(ggml_backend_t be, FILE *f, int K) {
    enum { N = 3 };
    const int n_ch = 8192;
    g_rng = 0xbb67ae8584caa73bull + (uint64_t) K;
    struct ggml_init_params ip = { .mem_size = (size_t) (16 * N + 16) * ggml_tensor_overhead() + ggml_graph_overhead_custom(16 * N + 16, false),
                                   .no_alloc = true };
    struct ggml_context *ctx = ggml_init(ip);
    struct ggml_cgraph *gf = ggml_new_graph_custom(ctx, 16 * N + 16, false);
    struct ggml_tensor *cache = ggml_new_tensor_2d(ctx, GGML_TYPE_F32, K - 1, n_ch);
    struct ggml_tensor *x = ggml_new_tensor_2d(ctx, GGML_TYPE_F32, n_ch, 1), *cur = x;
    struct ggml_tensor *w[N], *out[N + 1];
    ggml_set_input(cache); ggml_set_input(x);
    for (int i = 0; i < N; i++) {
        w[i] = ggml_new_tensor_2d(ctx, GGML_TYPE_F32, K, n_ch);
        ggml_set_input(w[i]);
        struct ggml_tensor *cstate = ggml_reshape_3d(ctx, cache, K - 1, n_ch, 1);
        struct ggml_tensor *col = ggml_view_3d(ctx, cur, n_ch, 1, 1, cur->nb[1], cur->nb[1], 0);
        struct ggml_tensor *cin = ggml_concat(ctx, cstate, ggml_transpose(ctx, col), 0);
        ggml_build_forward_expand(gf, ggml_cpy(ctx,
            ggml_view_3d(ctx, cin, K - 1, n_ch, 1, cin->nb[1], cin->nb[2], ggml_row_size(cin->type, 1)), cstate));
        cur = ggml_silu(ctx, ggml_ssm_conv(ctx, cin, w[i]));
        ggml_set_output(cur);
        ggml_build_forward_expand(gf, cur);
        out[i] = cur;
    }
    out[N] = cache;
    ggml_backend_buffer_t buf = ggml_backend_alloc_ctx_tensors(ctx, be);
    set_f32(cache, 6.0f, 0.0f);
    set_f32(x, 6.0f, 0.1f);
    for (int i = 0; i < N; i++) set_f32(w[i], i == 1 ? 12.0f : 1.0f, 0.0f);
    if (K != 4) {
        float *v = malloc(ggml_nbytes(w[0]));
        ggml_backend_tensor_get(w[0], v, 0, ggml_nbytes(w[0]));
        for (int c = 0; c < n_ch; c++) for (int t = 0; t < K; t++) if (t % 3 != 0) v[(size_t) c * K + t] = 0.0f;
        ggml_backend_tensor_set(w[0], v, 0, ggml_nbytes(w[0]));
        free(v);
    }
    ggml_backend_graph_compute(be, gf);
    uint64_t h = 1469598103934665603ull;
    for (int i = 0; i <= N; i++) {
        float *o = malloc(ggml_nbytes(out[i]));
        ggml_backend_tensor_get(out[i], o, 0, ggml_nbytes(out[i]));
        fwrite(o, 1, ggml_nbytes(out[i]), f);
        for (size_t b = 0; b < ggml_nbytes(out[i]); b++) h = (h ^ ((const unsigned char *) o)[b]) * 1099511628211ull;
        free(o);
    }
    printf("conv step n_ch=8192 taps=%-2d x%d             %016llx\n", K, N, (unsigned long long) h);
    ggml_backend_buffer_free(buf);
    ggml_free(ctx);
}

/* GGML patches 0008 and 0011: top-k of one row of 248320 values (the logits of one
 * token) and of 100003 (chunks with a ragged end), for the k of greedy decoding and of
 * sampling, on rows with and without ties: random values; values rounded to 1/4,
 * so that many tie with the k-th; a constant row; a row of -0.0 and +0.0 around a
 * few large values. Then rows whose largest keys are not numbers one would sort: NaNs
 * of both signs among random values; several +inf; -inf everywhere; the NaN whose key
 * is 0 everywhere but in a few columns. The indices to f. */
static void check_top_k(ggml_backend_t be, FILE *f) {
    static const int ks[] = { 1, 8, 40, 64 };
    uint64_t h = 1469598103934665603ull;
    float *v = malloc((size_t) 248320 * sizeof *v);
    for (int kind = 0; kind < 12; kind++) {
        const int n = kind < 4 ? 248320 : 100003;
        g_rng = 0x510e527fade682d1ull + (uint64_t) kind;
        for (int i = 0; i < n; i++) {
            const float r = frand() * 12.0f;
            v[i] = kind % 4 == 0 ? r : kind % 4 == 1 ? floorf(r * 4.0f) * 0.25f : kind % 4 == 2 ? 1.5f : (frand() < 0.0f ? -0.0f : 0.0f);
        }
        if (kind % 4 == 3) for (int j = 0; j < 20; j++) v[(int) ((frand() * 0.5f + 0.5f) * (n - 1))] = 3.0f + (float) (j % 5);
        if (kind >= 8) {
            const uint32_t all_ones = 0xffffffffu, neg_nan = 0xffc00001u, pos_nan = 0x7fc00000u;
            float lowest, nn, pn;   /* the NaN whose key is 0, another negative one, a positive one */
            memcpy(&lowest, &all_ones, sizeof lowest);
            memcpy(&nn, &neg_nan, sizeof nn);
            memcpy(&pn, &pos_nan, sizeof pn);
            if (kind == 10) for (int i = 0; i < n; i++) v[i] = -INFINITY;
            if (kind == 11) for (int i = 0; i < n; i++) v[i] = lowest;
            for (int j = 0; j < 70; j++) {
                const int at = (int) ((frand() * 0.5f + 0.5f) * (n - 1));
                if (kind == 8) v[at] = j % 3 == 0 ? pn : j % 3 == 1 ? nn : lowest;
                if (kind == 9) v[at] = INFINITY;
                if (kind == 11 && j < 3) v[at] = nn;
            }
        }
        for (size_t c = 0; c < sizeof ks / sizeof ks[0]; c++) {
            struct ggml_init_params ip = { .mem_size = 8 * ggml_tensor_overhead() + ggml_graph_overhead_custom(8, false), .no_alloc = true };
            struct ggml_context *ctx = ggml_init(ip);
            struct ggml_cgraph *gf = ggml_new_graph_custom(ctx, 8, false);
            struct ggml_tensor *x = ggml_new_tensor_2d(ctx, GGML_TYPE_F32, n, 1);
            struct ggml_tensor *idx = ggml_top_k(ctx, x, ks[c]);
            ggml_set_input(x);
            ggml_set_output(idx);
            ggml_build_forward_expand(gf, idx);
            ggml_backend_buffer_t buf = ggml_backend_alloc_ctx_tensors(ctx, be);
            ggml_backend_tensor_set(x, v, 0, (size_t) n * sizeof *v);
            ggml_backend_graph_compute(be, gf);
            int32_t o[64];
            ggml_backend_tensor_get(idx, o, 0, (size_t) ks[c] * sizeof o[0]);
            fwrite(o, sizeof o[0], (size_t) ks[c], f);
            for (size_t b = 0; b < (size_t) ks[c] * sizeof o[0]; b++) h = (h ^ ((const unsigned char *) o)[b]) * 1099511628211ull;
            ggml_backend_buffer_free(buf);
            ggml_free(ctx);
        }
    }
    free(v);
    printf("top-k 248320 and 100003 values, k=1..64 x12 rows %016llx\n", (unsigned long long) h);
}

/* GGML patch 0010: the QSA selection as q4 builds it (TOP_K, TOP_K_MASK, flash attention
 * with the n_kv_max hint), on scores with and without ties at the k-th one, with pools
 * masked to -inf (fewer finite scores than picks in some rows), member cells past the
 * cache, tail cells, and cells that `keep` leaves out. One query row, a small batch, a
 * batch past 32 rows (the other layout of the sparse kernel), and a cache whose bitmap
 * takes more than one word per thread, with one row of `keep` per query row. The
 * attention outputs to f. */
static void check_qsa_select(ggml_backend_t be, FILE *f) {
    enum { HD = 256, NH = 16, NKV = 2, KP = 4 };
    static const struct { int T, n_pool, n_top, keep_rows; } cs[] = {
        { 1, 1088, 512, 1 }, { 3, 1088, 512, 1 }, { 40, 320, 128, 1 }, { 3, 16384, 512, 3 },
    };
    uint64_t h = 1469598103934665603ull;
    for (size_t c = 0; c < sizeof cs / sizeof cs[0]; c++) {
        for (int kind = 0; kind < 4; kind++) {
            const int T = cs[c].T, n_pool = cs[c].n_pool, n_top = cs[c].n_top, kr = cs[c].keep_rows;
            const int n_kv = n_pool * KP;
            g_rng = 0x6a09e667f3bcc908ull + (uint64_t) (c * 4 + (size_t) kind);
            struct ggml_init_params ip = { .mem_size = 32 * ggml_tensor_overhead() + ggml_graph_overhead_custom(32, false), .no_alloc = true };
            struct ggml_context *ctx = ggml_init(ip);
            struct ggml_cgraph *gf = ggml_new_graph_custom(ctx, 32, false);
            struct ggml_tensor *score = ggml_new_tensor_2d(ctx, GGML_TYPE_F32, n_pool, T);
            struct ggml_tensor *keep = ggml_new_tensor_2d(ctx, GGML_TYPE_F16, n_kv, kr);
            struct ggml_tensor *blocks = ggml_new_tensor_2d(ctx, GGML_TYPE_I32, KP, n_pool);
            struct ggml_tensor *extra = ggml_new_tensor_2d(ctx, GGML_TYPE_I32, KP - 1, T);
            struct ggml_tensor *q = ggml_new_tensor_3d(ctx, GGML_TYPE_F32, HD, T, NH);
            struct ggml_tensor *k = ggml_new_tensor_3d(ctx, GGML_TYPE_F16, HD, n_kv, NKV);
            struct ggml_tensor *v = ggml_new_tensor_3d(ctx, GGML_TYPE_F16, HD, n_kv, NKV);
            struct ggml_tensor *top = ggml_top_k(ctx, score, n_top);
            struct ggml_tensor *mask = ggml_top_k_mask(ctx, keep, top, score, blocks, extra);
            struct ggml_tensor *o = ggml_flash_attn_ext(ctx, q, k, v, mask, 1.0f / sqrtf((float) HD), 0.0f, 0.0f);
            ggml_flash_attn_ext_set_n_kv_max(o, KP * n_top + KP - 1);
            ggml_prec_set_acc(o, GGML_PREC_F32);
            ggml_set_input(score); ggml_set_input(keep); ggml_set_input(blocks); ggml_set_input(extra);
            ggml_set_input(q); ggml_set_input(k); ggml_set_input(v);
            ggml_set_output(o);
            ggml_build_forward_expand(gf, o);
            ggml_backend_buffer_t buf = ggml_backend_alloc_ctx_tensors(ctx, be);

            /* row t sees n_pool - 1 - 2t complete pools and t % KP tail cells */
            float *sc = malloc((size_t) n_pool * T * sizeof *sc);
            int32_t *ex = malloc((size_t) (KP - 1) * T * sizeof *ex);
            for (int t = 0; t < T; t++) {
                const int n_complete = n_pool - 1 - 2 * t;
                for (int i = 0; i < n_pool; i++) {
                    const float r = frand() * 12.0f;
                    float x = kind == 0 ? r : kind == 1 ? floorf(r * 4.0f) * 0.25f : kind == 2 ? (frand() < 0.4f ? r : -INFINITY) : 1.5f;
                    if (i >= n_complete) x = -INFINITY;
                    sc[(size_t) t * n_pool + i] = x;
                }
                for (int j = 0; j < KP - 1; j++) ex[t * (KP - 1) + j] = j < t % KP ? n_complete * KP + j : n_kv;
            }
            ggml_backend_tensor_set(score, sc, 0, ggml_nbytes(score));
            ggml_backend_tensor_set(extra, ex, 0, ggml_nbytes(extra));

            int32_t *bl = malloc((size_t) KP * n_pool * sizeof *bl);   /* the last cells are past the cache */
            for (int i = 0; i < KP * n_pool; i++) bl[i] = i < n_kv - 6 ? i : n_kv;
            ggml_backend_tensor_set(blocks, bl, 0, ggml_nbytes(blocks));

            ggml_fp16_t *kp = calloc((size_t) n_kv * kr, sizeof *kp);   /* 0, and -inf in a few cells */
            const float ninf = -INFINITY;
            for (int r = 0; r < kr; r++) {
                for (int j = 0; j < 40; j++) {
                    const int cell = (int) ((frand() * 0.5f + 0.5f) * (float) (n_kv - 1));
                    ggml_fp32_to_fp16_row(&ninf, &kp[(size_t) r * n_kv + cell], 1);
                }
                for (int j = 0; j < 7; j++) ggml_fp32_to_fp16_row(&ninf, &kp[(size_t) r * n_kv + 64 + j], 1);
            }
            ggml_backend_tensor_set(keep, kp, 0, ggml_nbytes(keep));

            const size_t nq = (size_t) HD * T * NH, nk = (size_t) HD * n_kv * NKV;
            float *x = malloc((nq > nk ? nq : nk) * sizeof *x);
            ggml_fp16_t *xh = malloc(nk * sizeof *xh);
            for (size_t i = 0; i < nq; i++) x[i] = frand();
            ggml_backend_tensor_set(q, x, 0, ggml_nbytes(q));
            for (size_t i = 0; i < nk; i++) x[i] = frand();
            ggml_fp32_to_fp16_row(x, xh, (int64_t) nk);
            ggml_backend_tensor_set(k, xh, 0, ggml_nbytes(k));
            for (size_t i = 0; i < nk; i++) x[i] = frand();
            ggml_fp32_to_fp16_row(x, xh, (int64_t) nk);
            ggml_backend_tensor_set(v, xh, 0, ggml_nbytes(v));

            ggml_backend_graph_compute(be, gf);
            float *out = malloc(ggml_nbytes(o));
            ggml_backend_tensor_get(o, out, 0, ggml_nbytes(o));
            fwrite(out, 1, ggml_nbytes(o), f);
            for (size_t b = 0; b < ggml_nbytes(o); b++) h = (h ^ ((const unsigned char *) out)[b]) * 1099511628211ull;
            free(out); free(xh); free(x); free(kp); free(bl); free(ex); free(sc);
            ggml_backend_buffer_free(buf);
            ggml_free(ctx);
        }
    }
    printf("qsa select 1/3/40 rows, 4 score kinds x4 shapes  %016llx\n", (unsigned long long) h);
}

/* Dense attention of one query row as q4 builds it for a decode step (16 heads on 2 K/V
 * heads of 256, the K and V rows read through permuted views of the caches, a mask row with
 * -inf in some cells, F32 accumulation), on caches of 1000 to 5000 cells: a last block that
 * is not full, and 1, 2 and 4 simdgroups per threadgroup. The attention outputs to f. No
 * patch changes this kernel (a variant in which the heads of a K/V head share a threadgroup
 * and its loads was bit-identical and slower: docs/OPTIMIZATIONS.md, section 11), so the
 * case has no switch: it is the reference for the next attempt. The sparse kernel's single
 * row is in check_qsa_select. */
static void check_attn_heads(ggml_backend_t be, FILE *f) {
    enum { HD = 256, NH = 16, NKV = 2 };
    static const int cells[] = { 1000, 1024, 2500, 5000 };
    uint64_t h = 1469598103934665603ull;
    for (size_t c = 0; c < sizeof cells / sizeof cells[0]; c++) {
        const int n_kv = cells[c];
        g_rng = 0x3c6ef372fe94f82bull + (uint64_t) c;
        struct ggml_init_params ip = { .mem_size = 32 * ggml_tensor_overhead() + ggml_graph_overhead_custom(32, false), .no_alloc = true };
        struct ggml_context *ctx = ggml_init(ip);
        struct ggml_cgraph *gf = ggml_new_graph_custom(ctx, 32, false);
        struct ggml_tensor *q = ggml_new_tensor_3d(ctx, GGML_TYPE_F32, HD, 1, NH);
        struct ggml_tensor *kc = ggml_new_tensor_2d(ctx, GGML_TYPE_F16, HD * NKV, n_kv + 8);
        struct ggml_tensor *vc = ggml_new_tensor_2d(ctx, GGML_TYPE_F16, HD * NKV, n_kv + 8);
        struct ggml_tensor *mask = ggml_new_tensor_2d(ctx, GGML_TYPE_F16, n_kv, 1);
        struct ggml_tensor *kv = ggml_view_3d(ctx, kc, HD, NKV, n_kv, ggml_row_size(kc->type, HD), kc->nb[1], 0);
        struct ggml_tensor *vv = ggml_view_3d(ctx, vc, HD, NKV, n_kv, ggml_row_size(vc->type, HD), vc->nb[1], 0);
        struct ggml_tensor *k = ggml_permute(ctx, kv, 0, 2, 1, 3);
        struct ggml_tensor *v = ggml_permute(ctx, vv, 0, 2, 1, 3);
        struct ggml_tensor *o = ggml_flash_attn_ext(ctx, q, k, v, mask, 1.0f / sqrtf((float) HD), 0.0f, 0.0f);
        ggml_prec_set_acc(o, GGML_PREC_F32);
        ggml_set_input(q); ggml_set_input(kc); ggml_set_input(vc); ggml_set_input(mask);
        ggml_set_output(o);
        ggml_build_forward_expand(gf, o);
        ggml_backend_buffer_t buf = ggml_backend_alloc_ctx_tensors(ctx, be);

        const size_t nq = (size_t) HD * NH, nk = (size_t) HD * NKV * (size_t) (n_kv + 8);
        float *x = malloc(nk * sizeof *x);
        ggml_fp16_t *xh = malloc(nk * sizeof *xh);
        for (size_t i = 0; i < nq; i++) x[i] = frand() * 3.0f;
        ggml_backend_tensor_set(q, x, 0, ggml_nbytes(q));
        for (size_t i = 0; i < nk; i++) x[i] = frand();
        ggml_fp32_to_fp16_row(x, xh, (int64_t) nk);
        ggml_backend_tensor_set(kc, xh, 0, ggml_nbytes(kc));
        for (size_t i = 0; i < nk; i++) x[i] = frand();
        ggml_fp32_to_fp16_row(x, xh, (int64_t) nk);
        ggml_backend_tensor_set(vc, xh, 0, ggml_nbytes(vc));

        ggml_fp16_t *mk = calloc((size_t) n_kv, sizeof *mk);   /* 0, -inf in a few cells and in one whole block */
        const float ninf = -INFINITY;
        for (int j = 0; j < 30; j++) ggml_fp32_to_fp16_row(&ninf, &mk[(int) ((frand() * 0.5f + 0.5f) * (float) (n_kv - 1))], 1);
        for (int j = 0; j < 32; j++) ggml_fp32_to_fp16_row(&ninf, &mk[320 + j], 1);
        ggml_backend_tensor_set(mask, mk, 0, ggml_nbytes(mask));

        ggml_backend_graph_compute(be, gf);
        float *out = malloc(ggml_nbytes(o));
        ggml_backend_tensor_get(o, out, 0, ggml_nbytes(o));
        fwrite(out, 1, ggml_nbytes(o), f);
        for (size_t b = 0; b < ggml_nbytes(o); b++) h = (h ^ ((const unsigned char *) out)[b]) * 1099511628211ull;
        free(out); free(mk); free(xh); free(x);
        ggml_backend_buffer_free(buf);
        ggml_free(ctx);
    }
    printf("attention of one row, 16 heads on 2 K/V heads x4 caches  %016llx\n", (unsigned long long) h);
}

/* The router's top-k as q4 builds it (SOFT_MAX, ARGSORT, GET_ROWS, SUM_ROWS, CLAMP, DIV:
 * stock GGML fuses them into kernel_topk_moe_f32), for 32 to 1024 experts, 1 to 32 picks and
 * 1 or 3 rows, on logits of every kind the order of the picks depends on: random; rounded to
 * 1/4, so that equal probabilities meet at the last pick; a constant row; a spread so wide
 * that all but a few probabilities are zero (fewer positive ones than picks); NaN and -inf
 * among the logits (the kernel reads a NaN as the lowest value); +inf, which makes every
 * probability a NaN (computed, not compared: the picks of such a row are then whatever
 * memory held, and one run in a few differed from the others on the 1024-expert shape).
 * The picks and their weights to f. No patch changes this kernel (two
 * exact rewrites were slower: docs/OPTIMIZATIONS.md, section 9), so the case has no switch
 * of its own: it is the reference for the next attempt. With GGML_METAL_FUSION_DISABLE=1
 * its output differs: stock GGML's unfused kernels order equal scores differently, treat
 * NaN and inf rows differently and round the weights' last bit differently. */
static void check_topk_moe(ggml_backend_t be, FILE *f) {
    static const struct { int ne, nu, nt; } shapes[] = {
        { 256, 8, 1 }, { 256, 1, 1 }, { 256, 32, 1 }, { 64, 8, 1 }, { 32, 4, 1 }, { 1024, 8, 1 }, { 512, 16, 1 },
        { 300, 8, 1 }, { 256, 8, 3 },
    };
    uint64_t h = 1469598103934665603ull;
    float *v = malloc((size_t) 1024 * 3 * sizeof *v);
    for (size_t c = 0; c < sizeof shapes / sizeof shapes[0]; c++) {
        const int ne = shapes[c].ne, nu = shapes[c].nu, nt = shapes[c].nt;
        for (int kind = 0; kind < 16; kind++) {
            g_rng = 0xbb67ae8584caa73bull + (uint64_t) (kind + 64 * (int) c);
            for (int i = 0; i < ne * nt; i++) {
                const float r = frand() * 6.0f;
                switch (kind % 8) {
                case 0: v[i] = r; break;
                case 1: v[i] = floorf(r * 4.0f) * 0.25f; break;
                case 2: v[i] = 0.75f; break;
                case 3: v[i] = r * 400.0f; break;                                  /* exp underflows: zeros */
                case 4: v[i] = frand() < -0.7f ? NAN : r; break;
                case 5: v[i] = frand() < -0.5f ? -INFINITY : floorf(r) * 0.5f; break;
                case 6: v[i] = i % 97 == 5 ? INFINITY : r; break;
                default: v[i] = frand() < 0.0f ? -0.0f : 0.0f; break;
                }
            }
            if (kind >= 8) for (int j = 0; j < 3 * nt; j++) v[(int) ((frand() * 0.5f + 0.5f) * (float) (ne * nt - 1))] = 9.0f + (float) (j % 2);
            struct ggml_init_params ip = { .mem_size = 24 * ggml_tensor_overhead() + ggml_graph_overhead_custom(24, false), .no_alloc = true };
            struct ggml_context *ctx = ggml_init(ip);
            struct ggml_cgraph *gf = ggml_new_graph_custom(ctx, 24, false);
            struct ggml_tensor *x = ggml_new_tensor_2d(ctx, GGML_TYPE_F32, ne, nt);
            struct ggml_tensor *probs = ggml_soft_max(ctx, x);
            struct ggml_tensor *sel = ggml_argsort_top_k(ctx, probs, nu);
            struct ggml_tensor *w = ggml_get_rows(ctx, ggml_reshape_3d(ctx, probs, 1, ne, nt), sel);
            w = ggml_reshape_2d(ctx, w, nu, nt);
            struct ggml_tensor *wsum = ggml_clamp(ctx, ggml_sum_rows(ctx, w), 6.103515625e-5f, INFINITY);
            w = ggml_reshape_3d(ctx, ggml_div(ctx, w, wsum), 1, nu, nt);
            /* the picks are read through a consumer, as the experts' mat-vecs read them in q4: rows of a
             * table that holds each expert's number (an output flag on the picks would reach the ARGSORT
             * node and keep the nodes from fusing) */
            struct ggml_tensor *numbers = ggml_new_tensor_3d(ctx, GGML_TYPE_F32, 1, ne, nt);
            struct ggml_tensor *picked = ggml_get_rows(ctx, numbers, sel);
            ggml_set_input(x);
            ggml_set_input(numbers);
            ggml_set_output(w);
            ggml_set_output(picked);
            ggml_build_forward_expand(gf, w);
            ggml_build_forward_expand(gf, picked);
            ggml_backend_buffer_t buf = ggml_backend_alloc_ctx_tensors(ctx, be);
            ggml_backend_tensor_set(x, v, 0, (size_t) (ne * nt) * sizeof *v);
            float iota[1024];
            for (int i = 0; i < ne; i++) iota[i] = (float) i;
            for (int t = 0; t < nt; t++) ggml_backend_tensor_set(numbers, iota, (size_t) (t * ne) * sizeof iota[0], (size_t) ne * sizeof iota[0]);
            ggml_backend_graph_compute(be, gf);
            float oi[96], ow[96];
            ggml_backend_tensor_get(picked, oi, 0, (size_t) (nu * nt) * sizeof oi[0]);
            ggml_backend_tensor_get(w, ow, 0, (size_t) (nu * nt) * sizeof ow[0]);
            if (kind % 8 != 6) {
                fwrite(oi, sizeof oi[0], (size_t) (nu * nt), f);
                fwrite(ow, sizeof ow[0], (size_t) (nu * nt), f);
                for (size_t b = 0; b < (size_t) (nu * nt) * sizeof oi[0]; b++) h = (h ^ ((const unsigned char *) oi)[b]) * 1099511628211ull;
                for (size_t b = 0; b < (size_t) (nu * nt) * sizeof ow[0]; b++) h = (h ^ ((const unsigned char *) ow)[b]) * 1099511628211ull;
            }
            ggml_backend_buffer_free(buf);
            ggml_free(ctx);
        }
    }
    free(v);
    printf("router top-k 32..1024 experts, 14 rows x9 shapes  %016llx\n", (unsigned long long) h);
}

/* Verifica l'intero buffer, comprese le celle vicine alla destinazione.
 * La sorgente può iniziare dopo la destinazione o avere righe non contigue. */
static bool check_copy_words(ggml_backend_t be) {
    static const struct {
        int words, offset;
        bool reverse, strided;
    } cases_copy[] = {
        {524284, 0, false, false}, {524288, 0, false, false},
        {524292, 0, true, false},  {524292, 1, false, false},
        {524289, 0, false, false}, {524288, 0, false, true}
    };
    const uint32_t special[] = {0, 0x80000000u, 1, 0x7fa00231u, 0xffc07319u, 0x7f800000u};
    for (size_t c = 0; c < sizeof cases_copy / sizeof cases_copy[0]; c++) {
        const int n = cases_copy[c].words;
        const int row = cases_copy[c].strided ? 4 : n;
        const int stride = row + (cases_copy[c].strided ? 1 : 0);
        const int span = n / row * stride;
        const int high = (span + 7) / 4 * 4;
        const int src = cases_copy[c].reverse ? high : cases_copy[c].offset;
        const int dst = cases_copy[c].reverse ? 0 : high;
        const size_t total = (size_t) high + span + 4;
        struct ggml_context *ctx = ggml_init((struct ggml_init_params){
            .mem_size = 16 * ggml_tensor_overhead() + ggml_graph_overhead_custom(16, false), .no_alloc = true
        });
        struct ggml_tensor *storage = ggml_new_tensor_1d(ctx, GGML_TYPE_F32, total);
        struct ggml_tensor *from = ggml_view_2d(ctx, storage, row, n / row, stride * sizeof(uint32_t), src * sizeof(uint32_t));
        struct ggml_tensor *to = ggml_view_1d(ctx, storage, n, dst * sizeof(uint32_t));
        struct ggml_cgraph *graph = ggml_new_graph_custom(ctx, 16, false);
        ggml_build_forward_expand(graph, ggml_cpy(ctx, from, to));
        ggml_backend_buffer_t buf = ggml_backend_alloc_ctx_tensors(ctx, be);
        uint32_t *expected = malloc(total * sizeof *expected);
        uint32_t *actual = malloc(total * sizeof *actual);
        GGML_ASSERT(buf && expected && actual);
        uint32_t seed = 59;
        for (size_t i = 0; i < total; i++) {
            seed = seed * 1664525u + 1013904223u;
            expected[i] = i % 16 < sizeof special / sizeof special[0] ? special[i % 16] : seed;
        }
        ggml_backend_tensor_set(storage, expected, 0, total * sizeof *expected);
        for (int i = 0; i < n; i++) expected[dst + i] = expected[src + i / row * stride + i % row];
        bool ok = ggml_backend_graph_compute(be, graph) == GGML_STATUS_SUCCESS;
        if (ok) {
            ggml_backend_tensor_get(storage, actual, 0, total * sizeof *actual);
            ok = memcmp(expected, actual, total * sizeof *actual) == 0;
        }
        free(actual);
        free(expected);
        ggml_backend_buffer_free(buf);
        ggml_free(ctx);
        if (!ok) {
            fprintf(stderr, "copy check failed for case %zu (%d words)\n", c, n);
            return false;
        }
    }
    puts("F32 copies: exact words and untouched neighbors");
    return true;
}

/* every case once on fixed data; the outputs, in case order, go to path */
static int run_check(ggml_backend_t be, const char *path) {
    if (!check_copy_words(be)) return 1;
    FILE *f = fopen(path, "wb");
    if (!f) { perror(path); return 1; }
    for (int c = 0; c < N_CASES; c++) {
        g_type = cases[c].t; g_k = cases[c].k; g_n_mats = 1;
        g_m = cases[c].m > 16384 ? 16384 : cases[c].m;
        g_experts = cases[c].experts ? 16 : 0;
        g_rng = 0x9e3779b97f4a7c15ull + (uint64_t) c;
        struct ggml_init_params ip = { .mem_size = 64 * ggml_tensor_overhead() + ggml_graph_overhead_custom(64, false), .no_alloc = true };
        struct ggml_context *ctx = ggml_init(ip);
        struct ggml_cgraph *gf = build_typed(ctx, 0);
        ggml_backend_buffer_t buf = ggml_backend_alloc_ctx_tensors(ctx, be);
        const int64_t nrows = (int64_t) g_m * (g_experts ? g_experts : 1);
        float *src = malloc((size_t) nrows * g_k * sizeof *src);
        for (int64_t i = 0; i < nrows * g_k; i++) src[i] = frand();
        void *q = malloc(ggml_nbytes(g_w[0]));
        if (g_type == GGML_TYPE_F32) memcpy(q, src, ggml_nbytes(g_w[0]));
        else ggml_quantize_chunk(g_type, src, q, 0, nrows, g_k, NULL);
        ggml_backend_tensor_set(g_w[0], q, 0, ggml_nbytes(g_w[0]));
        for (int i = 0; i < g_k; i++) src[i] = frand();
        ggml_backend_tensor_set(g_x, src, 0, (size_t) g_k * sizeof *src);
        if (g_experts) set_ids(0);
        ggml_backend_graph_compute(be, gf);
        float *out = malloc(ggml_nbytes(g_y[0]));
        ggml_backend_tensor_get(g_y[0], out, 0, ggml_nbytes(g_y[0]));
        fwrite(out, 1, ggml_nbytes(g_y[0]), f);
        uint64_t h = 1469598103934665603ull;   /* FNV-1a of the output bits */
        for (size_t i = 0; i < ggml_nbytes(g_y[0]); i++) h = (h ^ ((const unsigned char *) out)[i]) * 1099511628211ull;
        printf("%-28s %-7s %016llx\n", cases[c].what, ggml_type_name(g_type), (unsigned long long) h);
        free(out); free(q); free(src);
        ggml_backend_buffer_free(buf);
        ggml_free(ctx);
    }
    check_silu_mv(be, f);
    check_gdn(be, f);
    check_gdn_step(be, f);
    check_hc_step(be, f, NULL);
    check_moe_tail(be, f);
    check_conv_step(be, f, 4);
    check_conv_step(be, f, 10);
    check_conv_step(be, f, 7);
    check_top_k(be, f);
    check_qsa_select(be, f);
    check_attn_heads(be, f);
    check_topk_moe(be, f);
    fclose(f);
    return 0;
}

int main(int argc, char **argv) {
    ggml_log_set(quiet, NULL);
    ggml_backend_load_all();
    ggml_backend_t be = ggml_backend_init_by_type(GGML_BACKEND_DEVICE_TYPE_GPU, NULL);
    if (!be) { fprintf(stderr, "no GPU backend\n"); return 1; }
    printf("backend %s\n", ggml_backend_name(be));
    if (argc > 2 && strcmp(argv[1], "check") == 0) {
        const int rc = run_check(be, argv[2]);
        ggml_backend_free(be);
        return rc;
    }
    if (argc > 1 && strcmp(argv[1], "gdn") == 0) {
        const double t1 = time_graph(be, build_chain, 1, 20);
        const double tg = time_graph(be, build_gdn_chain, 200, 20) - t1;   /* n sizes the context */
        const double mb = g_gdn_n * 2.0 * 128 * 128 * 32 * 4 / 1e6;
        printf("gated delta-net x%d chained: %.1f us per layer, state %.1f MB read+written -> %.1f GB/s\n",
               g_gdn_n, tg * 1e3 / g_gdn_n, mb, mb / tg);
        ggml_backend_free(be);
        return 0;
    }
    if (argc > 1 && strcmp(argv[1], "hc") == 0) {
        if (argc > 2) {   /* the stages of the check case, to a file */
            FILE *st = fopen(argv[2], "wb"), *nul = fopen("/dev/null", "wb");
            if (!st || !nul) { perror(argv[2]); return 1; }
            check_hc_step(be, nul, st);
            fclose(st); fclose(nul);
            ggml_backend_free(be);
            return 0;
        }
        const double t1 = time_graph(be, build_chain, 1, 20);
        const double th = time_graph(be, build_hc, 16 * g_hc_n, 20) - t1;   /* n sizes the context */
        printf("hyper-connection mixer x%d chained: %.2f us per mixer\n", g_hc_n, th * 1e3 / g_hc_n);
        ggml_backend_free(be);
        return 0;
    }
    if (argc > 2 && strcmp(argv[1], "tail") == 0) {   /* the "moe tail" check case alone, its outputs to FILE */
        FILE *st = fopen(argv[2], "wb");
        if (!st) { perror(argv[2]); return 1; }
        check_moe_tail(be, st);
        fclose(st);
        ggml_backend_free(be);
        return 0;
    }
    if (argc > 1 && strcmp(argv[1], "sweep") == 0) {
        enum ggml_type type = GGML_TYPE_Q8_0;
        for (int t = 0; argc > 2 && t < GGML_TYPE_COUNT; t++) {
            const char *name = ggml_type_name((enum ggml_type) t);
            if (name && strcmp(name, argv[2]) == 0) type = (enum ggml_type) t;
        }
        run_sweep(be, type, time_graph(be, build_chain, 1, 20));
        ggml_backend_free(be);
        return 0;
    }
    if (argc > 1 && strcmp(argv[1], "mv") == 0) {
        run_table(be, argc > 2 ? argv[2] : NULL, time_graph(be, build_chain, 1, 20));
        ggml_backend_free(be);
        return 0;
    }
    const int n = argc > 1 ? atoi(argv[1]) : 2000;

    const double t1 = time_graph(be, build_chain, 1, 20), tn = time_graph(be, build_chain, n, 10);
    printf("chain: 1 op %.3f ms, %d ops %.3f ms -> %.2f us per dependent dispatch\n", t1, n, tn, (tn - t1) * 1e3 / (n - 1));
    const double fn = time_graph(be, build_fan, n, 10);
    printf("fan:   %d independent ops %.3f ms -> %.2f us per independent dispatch\n", n, fn, (fn - t1) * 1e3 / (n - 1));
    for (int rows = 32768; rows <= 262144; rows *= 2) {
        g_rows = rows;
        const double ts = time_graph(be, build_stream, 0, 10);
        const double gb = (double) rows * 4096 * 2 / 1e9;
        printf("stream: %.2f GB in %.3f ms -> %.1f GB/s\n", gb, ts, gb / (ts / 1e3));
    }
    run_table(be, NULL, t1);
    ggml_backend_free(be);
    return 0;
}
