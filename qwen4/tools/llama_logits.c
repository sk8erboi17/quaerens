/* llama_logits.c - correctness oracle: llama.cpp's tokens and last-token logits.
 *
 *   llama_logits MODEL.gguf PROMPT_FILE [OUT.f32] [--ctx N] [--ubatch N]
 *
 * Prints the prompt token ids on stdout; when OUT.f32 is given, evaluates
 * the prompt and writes the logits of the last token as raw float32. Links
 * the llama.cpp checkout in ref/llama.cpp (the reference, not our engine). */
#include <stdio.h>
#include <stdlib.h>
#include <math.h>
#include <stdint.h>
#include <string.h>

#pragma clang diagnostic ignored "-Wdeprecated-declarations"
#include "llama.h"

static char *read_file(const char *path, size_t *len) {
    FILE *f = fopen(path, "rb");
    if (!f) { fprintf(stderr, "cannot open %s\n", path); exit(1); }
    fseek(f, 0, SEEK_END);
    const long n = ftell(f);
    fseek(f, 0, SEEK_SET);
    char *s = malloc((size_t) n + 1);
    if (!s || fread(s, 1, (size_t) n, f) != (size_t) n) { fprintf(stderr, "cannot read %s\n", path); exit(1); }
    s[n] = '\0';
    fclose(f);
    *len = (size_t) n;
    return s;
}

static int trace_on;
static int trace_tokens;              /* 1 with --ubatch 1 */
static const char *trace_dump_dir;    /* LL_TRACE_DIR: also dump the traced rows */

/* stats of the last token of tensors named like the q4 trace (see src/qwen4.c) */
static bool trace_cb(struct ggml_tensor *t, bool ask, void *user) {
    (void) user;
    static const char *keep[] = { "l_last-", "attn_output-", "linear_attn_out-", "ffn_out-", "ple_conv_out-",
                                  "hc_mixed-", "hc_combine-", "ffn_moe_probs-", "result_norm", "model.input_embed", NULL };
    const char *only = getenv("LL_TRACE_NAMES");   /* comma-separated prefixes instead of keep[] */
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
    /* the batch is the outermost dim of the shapes traced; with one token, the whole tensor */
    const int nd = ggml_n_dims(t);
    const int64_t T = trace_tokens == 1 ? 1 : t->ne[nd - 1], per = ggml_nelements(t) / T;
    float *buf = malloc((size_t) per * sizeof *buf);
    ggml_backend_tensor_get(t, buf, (size_t) (T - 1) * per * sizeof *buf, (size_t) per * sizeof *buf);
    double sum = 0, sa = 0;
    for (int64_t i = 0; i < per; i++) { sum += buf[i]; sa += fabs(buf[i]); }
    double sq = 0;
    for (int64_t i = 0; i < per; i++) sq += (double) buf[i] * buf[i];
    uint64_t h = 1469598103934665603ull;   /* FNV-1a of the bits: exact equality across engines */
    for (size_t i = 0; i < (size_t) per * sizeof *buf; i++) h = (h ^ ((const uint8_t *) buf)[i]) * 1099511628211ull;
    printf("TRACE %-22s n=%-6lld sum=% .6e abs=%.6e v0=% .5f v1=% .5f l2=%.9e h=%016llx\n", t->name, (long long) per, sum, sa, buf[0], buf[per > 1], sqrt(sq), (unsigned long long) h);
    if (trace_dump_dir) {
        char path[512];
        snprintf(path, sizeof path, "%s/%s.f32", trace_dump_dir, t->name);
        FILE *df = fopen(path, "wb");
        if (df) { fwrite(buf, sizeof *buf, (size_t) per, df); fclose(df); }
    }
    free(buf);
    return true;
}

static int log_all;   /* LL_VERBOSE: every ggml/llama log line (e.g. Metal fusion stats) */

static void quiet(enum ggml_log_level level, const char *text, void *user) {
    (void) user;
    if (log_all || level == GGML_LOG_LEVEL_ERROR) fputs(text, stderr);
}

int main(int argc, char **argv) {
    if (argc < 3) { fprintf(stderr, "usage: %s MODEL PROMPT_FILE [OUT.f32] [--ctx N] [--ubatch N]\n", argv[0]); return 2; }
    const char *model_path = argv[1], *prompt_path = argv[2], *out = NULL;
    int n_ctx = 8192, n_ubatch = 512, n_keep = 0;
    for (int i = 3; i < argc; i++) {
        if (strcmp(argv[i], "--ctx") == 0 && i + 1 < argc) n_ctx = atoi(argv[++i]);
        else if (strcmp(argv[i], "--ubatch") == 0 && i + 1 < argc) n_ubatch = atoi(argv[++i]);
        else if (strcmp(argv[i], "--trace") == 0) trace_on = 1;
        else if (strcmp(argv[i], "--n") == 0 && i + 1 < argc) n_keep = atoi(argv[++i]);
        else out = argv[i];
    }

    log_all = getenv("LL_VERBOSE") != NULL;
    llama_log_set(quiet, NULL);
    llama_backend_init();
    struct llama_model_params mp = llama_model_default_params();
    struct llama_model *model = llama_model_load_from_file(model_path, mp);
    if (!model) { fprintf(stderr, "cannot load %s\n", model_path); return 1; }
    const struct llama_vocab *vocab = llama_model_get_vocab(model);

    size_t len;
    char *text = read_file(prompt_path, &len);
    int cap = (int) len + 16;
    llama_token *tok = malloc((size_t) cap * sizeof *tok);
    int n = llama_tokenize(vocab, text, (int32_t) len, tok, cap, false, true);
    if (n < 0) { fprintf(stderr, "tokenize failed\n"); return 1; }
    if (n_keep > 0 && n_keep < n) n = n_keep;
    if (!trace_on) for (int i = 0; i < n; i++) printf("%d%c", tok[i], i + 1 < n ? ' ' : '\n');
    if (!out) {   /* tokens only; free the model so Metal's exit-time checks pass */
        llama_model_free(model);
        free(tok);
        free(text);
        return 0;
    }

    struct llama_context_params cp = llama_context_default_params();
    cp.n_ctx = (uint32_t) (n + 256 > n_ctx ? n + 256 : n_ctx);
    cp.n_batch = (uint32_t) (n > 512 ? n : 512);
    cp.n_ubatch = (uint32_t) n_ubatch;
    cp.flash_attn_type = LLAMA_FLASH_ATTN_TYPE_ENABLED;
    if (trace_on) { cp.cb_eval = trace_cb; cp.cb_eval_user_data = NULL; }
    trace_tokens = n_ubatch == 1 ? 1 : 0;
    trace_dump_dir = getenv("LL_TRACE_DIR");
    struct llama_context *ctx = llama_init_from_model(model, cp);
    if (!ctx) { fprintf(stderr, "cannot create the context\n"); return 1; }

    if (llama_decode(ctx, llama_batch_get_one(tok, n)) != 0) { fprintf(stderr, "decode failed\n"); return 1; }
    const float *logits = llama_get_logits_ith(ctx, -1);
    const int n_vocab = llama_vocab_n_tokens(vocab);
    FILE *f = fopen(out, "wb");
    if (!f || fwrite(logits, sizeof *logits, (size_t) n_vocab, f) != (size_t) n_vocab) { fprintf(stderr, "cannot write %s\n", out); return 1; }
    fclose(f);

    int best = 0;
    for (int i = 1; i < n_vocab; i++) if (logits[i] > logits[best]) best = i;
    fprintf(stderr, "llama.cpp: %d tokens, argmax %d logit %.4f\n", n, best, logits[best]);

    llama_free(ctx);
    llama_model_free(model);
    free(tok);
    free(text);
    return 0;
}
