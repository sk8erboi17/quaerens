/* llama_mtmd.c - correctness oracle for image input: llama.cpp with libmtmd.
 *
 *   llama_mtmd MODEL MMPROJ PROMPT_FILE [OUT.f32] --image FILE [--image FILE ...]
 *              [--batch N] [--ctx N] [--embd-out FILE] [--trace-vit] [--trace]
 *
 * The prompt holds one <__media__> marker per image; libmtmd replaces each
 * with <|vision_start|>, the image's embeddings and <|vision_end|>. Prints the
 * chunk layout on stdout (text chunks as token ids, images as their grid);
 * with OUT.f32 it evaluates the prompt and writes the last-token logits;
 * --embd-out writes the projected embeddings of the first image as raw
 * float32 [n_tokens][n_embd] and prints the encode time on stderr.
 * --trace-vit and --trace print the vision encoder's and the text model's
 * tensor statistics (the last token's, per batch), the lines q4 prints with
 * Q4_TRACE_VIT=1 and Q4_TRACE=1; LL_TRACE_NAMES selects them by comma-
 * separated name prefixes. The vision attention runs with flash attention,
 * as q4's does, and --batch sets n_batch = n_ubatch: an image must fit in one
 * batch for the n-gram history of its tokens to be in order (see
 * docs/VISION.md). Links the llama.cpp checkout in ref/llama.cpp. */
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#pragma clang diagnostic ignored "-Wdeprecated-declarations"
#include "llama.h"
#include "mtmd.h"
#include "mtmd-helper.h"

#define MAX_IMAGES 16

static char *read_file(const char *path) {
    FILE *f = fopen(path, "rb");
    if (!f) { fprintf(stderr, "cannot open %s\n", path); exit(1); }
    fseek(f, 0, SEEK_END);
    const long n = ftell(f);
    fseek(f, 0, SEEK_SET);
    char *s = malloc((size_t) n + 1);
    if (!s || fread(s, 1, (size_t) n, f) != (size_t) n) { fprintf(stderr, "cannot read %s\n", path); exit(1); }
    s[n] = '\0';
    fclose(f);
    return s;
}

static int log_all;   /* LL_VERBOSE */

static void quiet(enum ggml_log_level level, const char *text, void *user) {
    (void) user;
    if (log_all || level == GGML_LOG_LEVEL_ERROR) fputs(text, stderr);
}

/* --trace-vit: stats of whole vision tensors, the same line q4's Q4_TRACE_VIT
 * prints (src/qwen4.c); LL_TRACE_NAMES selects comma-separated name prefixes */
static bool vit_trace_cb(struct ggml_tensor *t, bool ask, void *user) {
    (void) user;
    static const char *keep[] = { "inp_pos_emb", "layer_out-", "norm_b-", "ffn_gelu", NULL };
    const char *only = getenv("LL_TRACE_NAMES");
    bool want = false;
    if (only) {
        for (const char *p = only; *p;) {
            const char *e = strchr(p, ',');
            const size_t n = e ? (size_t) (e - p) : strlen(p);
            want = want || (n && strncmp(t->name, p, n) == 0);
            p += n + (e != NULL);
        }
    } else {
        for (int i = 0; keep[i]; i++) want = want || strncmp(t->name, keep[i], strlen(keep[i])) == 0;
    }
    if (ask) return want;
    if (!want || t->type != GGML_TYPE_F32 || !ggml_is_contiguous(t)) return true;
    const int64_t n = ggml_nelements(t);
    float *buf = malloc((size_t) n * sizeof *buf);
    if (!buf) return true;
    ggml_backend_tensor_get(t, buf, 0, (size_t) n * sizeof *buf);
    double sum = 0, sq = 0;
    for (int64_t i = 0; i < n; i++) { sum += buf[i]; sq += (double) buf[i] * buf[i]; }
    uint64_t h = 1469598103934665603ull;
    for (size_t i = 0; i < (size_t) n * sizeof *buf; i++) h = (h ^ ((const uint8_t *) buf)[i]) * 1099511628211ull;
    printf("VTRACE %-22s n=%-9lld sum=% .6e l2=%.9e h=%016llx\n", t->name, (long long) n, sum, sqrt(sq), (unsigned long long) h);
    free(buf);
    return true;
}

/* --trace: the text model's per-layer stats of the last token of each batch,
 * the lines q4 prints with Q4_TRACE=1 (src/qwen4.c) */
static bool text_trace_cb(struct ggml_tensor *t, bool ask, void *user) {
    (void) user;
    static const char *keep[] = { "l_last-", "attn_output-", "linear_attn_out-", "ffn_out-", "ple_conv_out-",
                                  "ffn_moe_probs-", "result_norm", "model.input_embed", NULL };
    const char *only = getenv("LL_TRACE_NAMES");
    bool want = false;
    if (only) {
        for (const char *p = only; *p;) {
            const char *e = strchr(p, ',');
            const size_t n = e ? (size_t) (e - p) : strlen(p);
            want = want || (n && strncmp(t->name, p, n) == 0);
            p += n + (e != NULL);
        }
    } else {
        for (int i = 0; keep[i]; i++) want = want || strncmp(t->name, keep[i], strlen(keep[i])) == 0;
    }
    if (ask) return want;
    if (!want || t->type != GGML_TYPE_F32 || !ggml_is_contiguous(t)) return true;
    const int nd = ggml_n_dims(t);
    const int64_t T = t->ne[nd - 1], per = ggml_nelements(t) / T;
    float *buf = malloc((size_t) per * sizeof *buf);
    if (!buf) return true;
    ggml_backend_tensor_get(t, buf, (size_t) (T - 1) * per * sizeof *buf, (size_t) per * sizeof *buf);
    double sum = 0, sa = 0, sq = 0;
    for (int64_t i = 0; i < per; i++) { sum += buf[i]; sa += fabs(buf[i]); sq += (double) buf[i] * buf[i]; }
    uint64_t h = 1469598103934665603ull;
    for (size_t i = 0; i < (size_t) per * sizeof *buf; i++) h = (h ^ ((const uint8_t *) buf)[i]) * 1099511628211ull;
    printf("TRACE %-22s n=%-6lld sum=% .6e abs=%.6e v0=% .5f v1=% .5f l2=%.9e h=%016llx\n", t->name, (long long) per,
           sum, sa, buf[0], buf[per > 1], sqrt(sq), (unsigned long long) h);
    free(buf);
    return true;
}

int main(int argc, char **argv) {
    if (argc < 4) {
        fprintf(stderr, "usage: %s MODEL MMPROJ PROMPT_FILE [OUT.f32] --image FILE [--batch N] [--ctx N] [--embd-out FILE] [--trace-vit]\n", argv[0]);
        return 2;
    }
    const char *model_path = argv[1], *mmproj_path = argv[2], *prompt_path = argv[3];
    const char *out = NULL, *embd_out = NULL, *images[MAX_IMAGES];
    int n_images = 0, n_batch = 4096, n_ctx = 16384, trace = 0, ttrace = 0;
    for (int i = 4; i < argc; i++) {
        if (strcmp(argv[i], "--image") == 0 && i + 1 < argc) {
            if (n_images == MAX_IMAGES) { fprintf(stderr, "too many images\n"); return 2; }
            images[n_images++] = argv[++i];
        }
        else if (strcmp(argv[i], "--batch") == 0 && i + 1 < argc) n_batch = atoi(argv[++i]);
        else if (strcmp(argv[i], "--ctx") == 0 && i + 1 < argc) n_ctx = atoi(argv[++i]);
        else if (strcmp(argv[i], "--embd-out") == 0 && i + 1 < argc) embd_out = argv[++i];
        else if (strcmp(argv[i], "--trace-vit") == 0) trace = 1;
        else if (strcmp(argv[i], "--trace") == 0) ttrace = 1;
        else out = argv[i];
    }

    log_all = getenv("LL_VERBOSE") != NULL;
    llama_log_set(quiet, NULL);
    mtmd_helper_log_set(quiet, NULL);
    llama_backend_init();
    struct llama_model_params mp = llama_model_default_params();
    struct llama_model *model = llama_model_load_from_file(model_path, mp);
    if (!model) { fprintf(stderr, "cannot load %s\n", model_path); return 1; }

    struct mtmd_context_params vp = mtmd_context_params_default();
    vp.use_gpu = true;
    vp.print_timings = false;
    vp.n_threads = 8;
    vp.flash_attn_type = LLAMA_FLASH_ATTN_TYPE_ENABLED;
    if (trace) { vp.cb_eval = vit_trace_cb; vp.cb_eval_user_data = NULL; }
    mtmd_context *vctx = mtmd_init_from_file(mmproj_path, model, vp);
    if (!vctx) { fprintf(stderr, "cannot load %s\n", mmproj_path); return 1; }

    mtmd_bitmap *bitmaps[MAX_IMAGES];
    for (int i = 0; i < n_images; i++) {
        struct mtmd_helper_bitmap_wrapper w =
            mtmd_helper_bitmap_init_from_file(vctx, images[i], false, mtmd_helper_init_opt_default());
        if (!w.bitmap) { fprintf(stderr, "cannot decode %s\n", images[i]); return 1; }
        bitmaps[i] = w.bitmap;
    }

    char *text = read_file(prompt_path);
    mtmd_input_text in = { .text = text, .text_len = strlen(text), .add_special = false, .parse_special = true };
    mtmd_input_chunks *chunks = mtmd_input_chunks_init();
    if (mtmd_tokenize(vctx, chunks, &in, (const mtmd_bitmap **) bitmaps, (size_t) n_images) != 0) {
        fprintf(stderr, "mtmd_tokenize failed\n");
        return 1;
    }

    /* the layout: "T id id ..." for text, "I nx ny n_tokens n_pos" for an image */
    const size_t n_chunks = mtmd_input_chunks_size(chunks);
    const mtmd_input_chunk *first_image = NULL;
    for (size_t c = 0; c < n_chunks; c++) {
        const mtmd_input_chunk *ch = mtmd_input_chunks_get(chunks, c);
        if (mtmd_input_chunk_get_type(ch) == MTMD_INPUT_CHUNK_TYPE_TEXT) {
            size_t n;
            const llama_token *t = mtmd_input_chunk_get_tokens_text(ch, &n);
            if (!trace && !ttrace) { printf("T"); for (size_t i = 0; i < n; i++) printf(" %d", t[i]); printf("\n"); }
        } else {
            const mtmd_image_tokens *it = mtmd_input_chunk_get_tokens_image(ch);
            if (!trace && !ttrace) printf("I %zu %zu %zu %d\n", mtmd_image_tokens_get_nx(it), mtmd_image_tokens_get_ny(it),
                               mtmd_input_chunk_get_n_tokens(ch), (int) mtmd_input_chunk_get_n_pos(ch));
            if (!first_image) first_image = ch;
        }
    }
    fflush(stdout);

    if (embd_out && first_image) {
        const int64_t t0 = ggml_time_us();
        if (mtmd_encode_chunk(vctx, first_image) != 0) { fprintf(stderr, "encode failed\n"); return 1; }
        fprintf(stderr, "llama.cpp: image encoded in %.0f ms\n", (ggml_time_us() - t0) / 1e3);
        const float *e = mtmd_get_output_embd(vctx);
        const size_t n = mtmd_input_chunk_get_n_tokens(first_image) * (size_t) llama_model_n_embd_inp(model);
        FILE *f = fopen(embd_out, "wb");
        if (!f || fwrite(e, sizeof *e, n, f) != n) { fprintf(stderr, "cannot write %s\n", embd_out); return 1; }
        fclose(f);
        fprintf(stderr, "llama.cpp: image embeddings %zu floats\n", n);
    }

    if (out) {
        struct llama_context_params cp = llama_context_default_params();
        cp.n_ctx = (uint32_t) n_ctx;
        cp.n_batch = (uint32_t) n_batch;
        cp.n_ubatch = (uint32_t) n_batch;
        cp.flash_attn_type = LLAMA_FLASH_ATTN_TYPE_ENABLED;
        if (ttrace) { cp.cb_eval = text_trace_cb; cp.cb_eval_user_data = NULL; }
        struct llama_context *ctx = llama_init_from_model(model, cp);
        if (!ctx) { fprintf(stderr, "cannot create the context\n"); return 1; }
        llama_pos n_past = 0;
        if (mtmd_helper_eval_chunks(vctx, ctx, chunks, 0, 0, n_batch, true, &n_past) != 0) {
            fprintf(stderr, "evaluation failed\n");
            return 1;
        }
        const float *logits = llama_get_logits_ith(ctx, -1);
        const int n_vocab = llama_vocab_n_tokens(llama_model_get_vocab(model));
        FILE *f = fopen(out, "wb");
        if (!f || fwrite(logits, sizeof *logits, (size_t) n_vocab, f) != (size_t) n_vocab) {
            fprintf(stderr, "cannot write %s\n", out);
            return 1;
        }
        fclose(f);
        int best = 0;
        for (int i = 1; i < n_vocab; i++) if (logits[i] > logits[best]) best = i;
        fprintf(stderr, "llama.cpp: n_past %d, argmax %d logit %.4f\n", (int) n_past, best, logits[best]);
        llama_free(ctx);
    }

    mtmd_input_chunks_free(chunks);
    for (int i = 0; i < n_images; i++) mtmd_bitmap_free(bitmaps[i]);
    mtmd_free(vctx);
    llama_model_free(model);
    free(text);
    return 0;
}
