/* qwen4.h - the interface between the four files of q4.
 *
 * q4 riconosce Qwen4 (GGML) e Mistral 5 Nano (DS4) dai metadati GGUF.
 *
 *   qwen4.c        the engine: the GGUF file, the n-gram table, the tokenizer,
 *                  the forward graph, the session (caches and evaluation), the
 *                  sampler and the vision encoder.
 *   qwen4_chat.c   the chat: the chat template, the status bar, images in a
 *                  chat line, the clipboard, and the command line (main(), the
 *                  chat loop, the benchmark, perplexity).
 *   qwen4_agent.c  the coding agent: its tools, the keyboard while it works,
 *                  its conversations on disk, its loop and its screen.
 *   qwen4_cdp.c    the agent's browser: a Chrome driven over the DevTools
 *                  Protocol (JSON, WebSocket, CDP).
 *
 * Each file includes this header and no other of ours. What a file uses of
 * another is declared here, in sections in the same order as the files;
 * everything else is static inside its file.
 *
 * Ownership convention (Pointers in C, "ownership"): every *_load / *_new
 * function returns an object owned by the caller and released by the
 * matching *_free; pointers stored inside a struct are borrowed unless the
 * field comment says "owned". The engine's functions report errors through a
 * false or NULL return and a message printed with q4_log; the loaders
 * (q4_shard_open, q4_model_load, q4_session_new, q4_vision_load) end the
 * process through q4_die instead. */
#ifndef QWEN4_H
#define QWEN4_H

#include <limits.h>
#include <signal.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <string.h>
#include <time.h>

#include "ggml.h"
#include "ggml-backend.h"
#include "gguf.h"

/* ============================================================================
 * Bit tricks (Hacker's Delight)
 * ============================================================================
 *
 * Most of these come from H. S. Warren, "Hacker's Delight" (2nd ed.):
 *   - rounding up to a multiple of a power of two and to the next power of
 *     two (ch. 3-1 and 3-2),
 *   - unsigned division by an invariant integer through a multiply-high and
 *     a shift (ch. 10-8 and 10-10, the "add indicator" variant for divisors
 *     whose magic number needs 65 bits),
 *   - ordering IEEE floats as unsigned integers (ch. 17-3).
 * The PRNG is SplitMix64 + xoshiro256** (Vigna); the uniform double takes the
 * top 53 bits, which is exact for IEEE binary64.
 */

/* Round x up to a multiple of a, where a is a power of two (HD 3-1). */
static inline uint64_t q4_round_up(uint64_t x, uint64_t a) {
    return (x + a - 1) & ~(a - 1);
}

/* Smallest power of two >= x, for 1 <= x <= 2^63 (HD 3-2, via clz). */
static inline uint64_t q4_clp2(uint64_t x) {
    return x <= 1 ? 1 : (uint64_t) 1 << (64 - __builtin_clzll(x - 1));
}

/* The high 64 bits of the 128-bit product a * b. */
static inline uint64_t q4_mulhi64(uint64_t a, uint64_t b) {
    return (uint64_t) (((unsigned __int128) a * b) >> 64);
}

/* Precomputed unsigned 64-bit division by a runtime-invariant divisor d >= 1.
 *
 * With l = ceil(log2 d) and m = floor(2^64 * (2^l - d) / d) + 1 (it fits in 64
 * bits), q = (t + ((n - t) >> 1)) >> (l - 1) with t = mulhi(m, n) is
 * floor(n / d) for every 64-bit n (HD 10-8, "unsigned division by divisors
 * >= 1", add-indicator form; also Granlund & Montgomery 1994, fig. 4.1).
 * The (n - t) >> 1 step keeps the 65-bit sum from overflowing. */
typedef struct {
    uint64_t d;
    uint64_t m;
    uint32_t sh;     /* l - 1 */
    bool     one;    /* d == 1: the formula needs l >= 1 */
} q4_divu64;

static inline q4_divu64 q4_divu64_make(uint64_t d) {
    q4_divu64 r = { d, 0, 0, d == 1 };
    if (d > 1) {
        const uint32_t l = 64u - (uint32_t) __builtin_clzll(d - 1);
        /* (2^l - d) * 2^64 / d, computed in 128 bits; l <= 64 so 2^l - d fits. */
        const unsigned __int128 num = ((unsigned __int128) ((l == 64 ? 0 : ((uint64_t) 1 << l)) - d)) << 64;
        r.m  = (uint64_t) (num / d) + 1;
        r.sh = l - 1;
    }
    return r;
}

static inline uint64_t q4_divu64_div(const q4_divu64 *dv, uint64_t n) {
    if (dv->one) return n;
    const uint64_t t = q4_mulhi64(dv->m, n);
    return (t + ((n - t) >> 1)) >> dv->sh;
}

static inline uint64_t q4_divu64_mod(const q4_divu64 *dv, uint64_t n) {
    return n - q4_divu64_div(dv, n) * dv->d;
}

/* IEEE float -> unsigned key with the same total order (HD 17-3): flip all
 * bits of negatives, flip only the sign bit of non-negatives. NaNs land at
 * the extremes, which callers filter out first. */
static inline uint32_t q4_float_key(float f) {
    uint32_t u;
    memcpy(&u, &f, sizeof u);
    const uint32_t mask = (uint32_t) ((int32_t) u >> 31) | 0x80000000u;
    return u ^ mask;
}

static inline bool q4_float_is_finite(float f) {
    uint32_t u;
    memcpy(&u, &f, sizeof u);
    return (u & 0x7f800000u) != 0x7f800000u;
}

/* IEEE half bit patterns used to fill attention masks without conversions. */
#define Q4_F16_ZERO    ((uint16_t) 0x0000)
#define Q4_F16_NEG_INF ((uint16_t) 0xFC00)

/* xoshiro256** seeded through SplitMix64. */
typedef struct { uint64_t s[4]; } q4_rng;

static inline uint64_t q4_splitmix64(uint64_t *x) {
    uint64_t z = (*x += 0x9E3779B97F4A7C15ull);
    z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ull;
    z = (z ^ (z >> 27)) * 0x94D049BB133111EBull;
    return z ^ (z >> 31);
}

static inline void q4_rng_seed(q4_rng *r, uint64_t seed) {
    for (int i = 0; i < 4; i++) r->s[i] = q4_splitmix64(&seed);
}

static inline uint64_t q4_rotl64(uint64_t x, int k) {
    return (x << k) | (x >> (64 - k));
}

static inline uint64_t q4_rng_next(q4_rng *r) {
    uint64_t *s = r->s;
    const uint64_t out = q4_rotl64(s[1] * 5, 7) * 9;
    const uint64_t t = s[1] << 17;
    s[2] ^= s[0]; s[3] ^= s[1]; s[1] ^= s[2]; s[0] ^= s[3];
    s[2] ^= t;
    s[3] = q4_rotl64(s[3], 45);
    return out;
}

/* Uniform double in [0, 1) from the top 53 bits. */
static inline double q4_rng_uniform(q4_rng *r) {
    return (double) (q4_rng_next(r) >> 11) * 0x1.0p-53;
}

/* ============================================================================
 * The engine (qwen4.c)
 * ============================================================================
 *
 * The model, the n-gram table, the tokenizer, the session, the sampler and
 * the vision encoder. A session holds one conversation's state: what was
 * evaluated cannot be taken back (see q4_session_reset). */

/* Fixed capacities: layers (MTP block included), GGUF shards, n-gram heads,
 * n-gram length, and GPU candidates per token (the sampler's top-k). */
#define Q4_MAX_LAYERS   64
#define Q4_MAX_SHARDS   4
#define Q4_SHARD_BUFS   2    /* a shard's weights around the n-gram table: before it, after it */
#define Q4_MAX_PLE      16
#define Q4_MAX_NGRAM    4
#define Q4_TOPK_MAX     64

/* ------------------------------------------------------------------ logs */

/* q4_log: the message and a newline on stderr. q4_die: "q4: fatal: ", the
 * message, then exit(1) (atexit handlers run). q4_now_ms: the monotonic
 * clock in milliseconds, for intervals only. q4_resident_memory: the bytes
 * of physical memory the process holds now, the pages of the mapped model
 * files among them; 0 where it is not read (anything but macOS). */
void     q4_log(const char *fmt, ...) __attribute__((format(printf, 1, 2)));
void     q4_die(const char *fmt, ...) __attribute__((format(printf, 1, 2), noreturn));
double   q4_now_ms(void);
bool     q4_temp_pattern(char *out, size_t capacity, const char *leaf);
uint64_t q4_resident_memory(void);

/* ------------------------------------------------------- hyperparameters */

typedef struct {
    uint32_t n_layer;          /* trunk layers (40), the MTP block excluded */
    uint32_t n_layer_all;      /* trunk + MTP blocks (41) */
    uint32_t n_embd;           /* 2048 */
    uint32_t n_vocab;          /* 248320 */
    uint32_t n_ctx_train;

    /* gated GQA attention */
    uint32_t n_head, n_head_kv, head_dim;
    uint32_t n_rot;            /* dims of a head that RoPE rotates: 64 of 256 */
    int32_t  rope_sections[4]; /* IMRoPE sections: [11, 11, 10, 0] */
    float    rope_base;
    float    rms_eps;

    /* Gated DeltaNet */
    uint32_t ssm_conv;         /* 4 */
    uint32_t ssm_state;        /* head dim of q/k/v: 128 */
    uint32_t ssm_k_heads;      /* 16 */
    uint32_t ssm_v_heads;      /* 32 */
    uint32_t ssm_inner;        /* 4096 */

    /* MoE */
    uint32_t n_expert, n_expert_used, n_ff_exp, n_ff_shexp;

    /* hyper-connections */
    uint32_t hc;               /* streams: 4 */
    uint32_t hc_lowrank;       /* 256 */

    /* QSA block indexer: 4 heads of 128; idx_top_k is the budget in tokens
     * (2048), kpool the tokens pooled into one block (4) */
    uint32_t idx_heads, idx_dim, idx_top_k, kpool;

    /* the Gated DeltaNet (recurrent) layers; not attention, not MTP */
    bool     is_recr[Q4_MAX_LAYERS];

    /* per-layer n-gram embedding (PLE) */
    int32_t  ple_layer;        /* -1 when absent */
    uint32_t ple_ngram;        /* 3 */
    uint32_t ple_heads_per_ngram;   /* per n-gram length (2, 3): 8 */
    uint32_t ple_n_heads;      /* (ngram - 1) * heads_per_ngram = 16 */
    uint32_t ple_head_dim;     /* 128 */
    uint32_t ple_conv;         /* kernel 4, dilation = ple_ngram */
    /* in an n-gram's history, an EOS and every token before it hash as
     * ple_eos, and so do the positions before 0 */
    int32_t  ple_eos;
    int32_t  ple_img_tok;      /* the token an image cell hashes as (ple.image_token_id, else EOS) */
    uint64_t ple_mult[Q4_MAX_NGRAM];   /* hash multipliers, per n-gram token */
    uint64_t ple_offset[Q4_MAX_PLE];   /* each head's first table row */
    q4_divu64 ple_div[Q4_MAX_PLE];   /* modulo by the head vocab sizes */

    int32_t  tok_eos;          /* <|im_end|> */
    int32_t  tok_pad;          /* <|endoftext|> */
} q4_hparams;

/* ---------------------------------------------------------------- weights */

typedef struct {
    /* hyper-connection mixers before the token mixer and before the MoE */
    struct ggml_tensor *hc_attn_norm, *hc_attn_down_inject, *hc_attn_up;
    struct ggml_tensor *hc_ffn_norm,  *hc_ffn_down_inject,  *hc_ffn_up;
    /* derived: the two norms times 1/hc, for decode steps (NULL when hc is not a power of two) */
    struct ggml_tensor *hc_attn_norm_s, *hc_ffn_norm_s;

    /* Gated DeltaNet */
    struct ggml_tensor *qkv_gate;      /* [n_embd, 2*key + 2*value] = qkv | z */
    struct ggml_tensor *beta_alpha;    /* [n_embd, 2*v_heads] */
    struct ggml_tensor *ssm_conv1d;    /* [4, conv channels] */
    struct ggml_tensor *ssm_dt;        /* [v_heads] */
    struct ggml_tensor *ssm_a;         /* [v_heads], already -exp(A_log) */
    struct ggml_tensor *ssm_norm;      /* [128] */
    struct ggml_tensor *ssm_out;       /* [value dim, n_embd] */

    /* gated attention */
    struct ggml_tensor *wq;            /* [n_embd, n_head*head_dim*2], q|gate per head */
    struct ggml_tensor *wk, *wv, *wo;
    struct ggml_tensor *q_norm, *k_norm;
    struct ggml_tensor *idx_q, *idx_k, *idx_q_norm, *idx_k_norm;

    /* PLE (one layer) */
    struct ggml_tensor *ple_key, *ple_value;
    struct ggml_tensor *ple_norm_key, *ple_norm_query, *ple_norm_conv;
    struct ggml_tensor *ple_conv1d;    /* [4, 1, hc*n_embd] F16 */

    /* MoE */
    struct ggml_tensor *gate_inp;      /* router [n_embd, n_expert] */
    struct ggml_tensor *gate_exps, *up_exps, *down_exps;
    struct ggml_tensor *gate_inp_shexp;
    struct ggml_tensor *gate_shexp, *up_shexp, *down_shexp;
} q4_layer;

typedef struct {
    const char *path;         /* owned copy */
    int         fd;
    uint8_t    *map;          /* owned mmap of the whole file */
    size_t      map_size;
    size_t      data_offset;  /* start of the tensor data section */
    struct gguf_context *gguf;    /* owned */
    struct ggml_context *meta;    /* owned: tensor descriptors, no data */
} q4_shard;

typedef struct q4_vocab q4_vocab;

/* n-gram table I/O: page-cache warmer and parallel row readers */
typedef struct q4_ple_io q4_ple_io;

typedef struct {
    int  warm;        /* -1 when the table fits in memory beside the model, 0 off, 1 on */
    int  n_readers;   /* threads gathering a batch's rows; 0 = default (16), 1 = serial */
    bool verbose;
} q4_ple_io_params;

/* Le due fasi hanno proiezioni separate. Il grafo conserva la scelta
 * della fase, mentre gli stati ricorrenti e la cache restano comuni. */
typedef enum { Q4_ADAPTER_OFF, Q4_ADAPTER_CALL, Q4_ADAPTER_ANSWER, Q4_ADAPTER_REPAIR, Q4_ADAPTER_COUNT } q4_adapter_phase;
typedef struct {
    struct ggml_context *ctx;
    ggml_backend_buffer_t buf;
    struct ggml_tensor *a, *b;
} q4_output_adapter;

/* Il tipo deriva da general.architecture. Ogni modello possiede un solo
 * backend, mentre token, campionatore e interfaccia di sessione sono comuni. */
typedef enum { Q4_QWEN4EXP, Q4_MISTRAL5_NANO } q4_arch;
typedef struct {
    q4_arch arch;
    bool embedded_vision; /* Il proiettore è già associato al modello. */
    struct ds4_engine *mistral; /* Proprietà del modello, NULL per Qwen. */
    q4_hparams hp;
    q4_shard   shard[Q4_MAX_SHARDS];
    int        n_shard;

    ggml_backend_t       gpu;            /* owned */
    ggml_backend_t       cpu;            /* owned */
    ggml_backend_dev_t   gpu_dev;
    ggml_backend_buffer_t wbuf[Q4_MAX_SHARDS][Q4_SHARD_BUFS];   /* owned: zero-copy views of the maps (q4_shard_bind) */
    ggml_backend_buffer_t aux_buf;       /* owned: weights derived at load */
    struct ggml_context  *aux_ctx;       /* owned */

    struct ggml_tensor *tok_embd;        /* gathered on the host */
    struct ggml_tensor   *tok_embd_f32;  /* the same rows in F32 on the GPU (q4_model_embd_f32); NULL until asked for */
    struct ggml_context  *embd_ctx;      /* owned */
    ggml_backend_buffer_t embd_buf;      /* owned */
    struct q4_embd_fill  *embd_fill;     /* owned: the threads writing it */
    struct ggml_tensor *ple_table;       /* gathered on the host */
    struct ggml_tensor *output;
    q4_output_adapter adapters[Q4_ADAPTER_COUNT];
    struct ggml_tensor *hc_head_norm, *hc_head_down, *hc_head_up;
    /* Il GGUF contiene un predittore? Per Qwen il blocco MTP si trova in
     * layer[hp.n_layer] e i tensori ausiliari qui sotto. Per Nano tutti i
     * pesi del predittore appartengono a DS4. */
    bool                has_mtp;
    struct ggml_tensor *mtp_eh_proj;     /* [2*n_embd, n_embd]: a token's embedding and one stream of the residual */
    struct ggml_tensor *mtp_enorm, *mtp_hnorm;
    struct ggml_tensor *mtp_head_norm, *mtp_head_down, *mtp_head_up;
    struct ggml_tensor *ple_conv_dil;    /* derived: dilated F32 kernel for ggml_ssm_conv */
    q4_layer layer[Q4_MAX_LAYERS];

    q4_vocab  *vocab;                    /* owned */
    q4_ple_io *ple_io;                   /* owned; NULL without an n-gram table */
} q4_model;

typedef struct {
    int  n_threads;      /* CPU threads for the ops Metal does not run */
    bool use_gpu;
    bool verbose;
    int  ple_warm;       /* q4_ple_io_params.warm */
    int  ple_readers;    /* q4_ple_io_params.n_readers */
    uint32_t n_ctx, n_batch; /* Dimensioni richieste al backend al caricamento. */
    bool tokens_only;       /* Evita l'inizializzazione Metal per il solo lessico. */
    bool mistral_mtp;       /* Abilita il predittore integrato nel motore DS4. */
} q4_model_params;

q4_model *q4_model_load(const char *path, const char *ple_path, const q4_model_params *mp);
/* Solo lettura di vocabolario, iperparametri e frammenti per la firma.
 * Questo oggetto non dispone di pesi eseguibili né di dispositivi. */
q4_model *q4_model_metadata(const char *path, const char *ple_path);
void      q4_model_free(q4_model *m);

/* The names to show for a model. q4_model_name: the one its first file
 * states (general.name: "Qwen4-35B-A3B"), owned by the model; NULL when it
 * states none. q4_weights_name: what a model file's name says about its
 * weights, "UD-Q4_K_M" for Qwen4-35B-A3B-UD-Q4_K_M-00001-of-00002.gguf: the
 * name without the directory, ".gguf", the "-00001-of-00002" of a split set
 * and, at its start, the model's name with the separator after it (model
 * may be NULL). Written to out, which has cap bytes (at least 1): cut to fit,
 * on a whole character, and always ended. */
const char *q4_model_name(const q4_model *m);
void        q4_weights_name(const char *path, const char *model, char *out, size_t cap);

/* One GGUF file, mapped read-only (also used for the vision projector).
 * open exits through q4_die when the file cannot be parsed, opened or
 * mapped, or a tensor runs past its end. close releases everything and
 * zeroes s. tensor_addr: the address of a tensor's bytes in the map; the
 * tensor must exist (no check). */
void  q4_shard_open(q4_shard *s, const char *path);
void  q4_shard_close(q4_shard *s);
void *q4_shard_tensor_addr(const q4_shard *s, const char *name);
/* Bind the tensors of s to zero-copy buffers over its mapping, on the
 * model's GPU (or CPU). The tensor called host_only (NULL: none) is left out
 * of them and only gets its address: out[0] is the data before it, out[1]
 * the data after it, NULL where there is none (so out[1] is NULL without a
 * host-only tensor). The buffers are owned by the caller. */
void  q4_shard_bind(const q4_model *m, q4_shard *s, const char *host_only, ggml_backend_buffer_t out[Q4_SHARD_BUFS]);

/* Host gathers straight from the mapped file (no GPU copy of the tables),
 * converted to F32: n_embd floats for a token, the table's width (128) for
 * each n-gram row. An id out of range exits through q4_die. */
void q4_embed_token(const q4_model *m, int32_t tok, float *out);
void q4_embed_ple_rows(const q4_model *m, const int32_t *rows, int n_rows, float *out);
/* Every row of q4_embed_token in one F32 tensor on the GPU, for a gather there that gives
 * the host's values bit for bit (the session's first layer ahead of time). n_vocab x
 * n_embd floats: 2.0 GB for this model. start() begins filling it in the background; the
 * getter waits for that and returns the tensor, NULL when it cannot be had (no GPU, no
 * memory, buffers the host cannot write). */
void q4_model_embd_f32_start(q4_model *m);
struct ggml_tensor *q4_model_embd_f32(q4_model *m);
/* Blocks until the n-gram warmer has finished (benchmarks); false if it did
 * not run or stopped early. */
bool q4_model_ple_warm_wait(q4_model *m);

/* start: the reader threads, and the warmer's when p->warm asks for it;
 * resident_bytes is the model mapped beside the table, for the automatic
 * choice. gather: rows into out (a row of the table's width each), split
 * among the readers when the batch is large or the table may be cold; it
 * returns when all are written. warm_wait: waits for the warmer; true when
 * it read the whole table. free stops the warmer first. */
q4_ple_io *q4_ple_io_start(const q4_shard *s, const struct ggml_tensor *table, uint64_t resident_bytes,
                           const q4_ple_io_params *p);
void       q4_ple_io_gather(q4_ple_io *io, const int32_t *rows, int n_rows, float *out);
bool       q4_ple_io_warm_wait(q4_ple_io *io);
void       q4_ple_io_free(q4_ple_io *io);

/* -------------------------------------------------------------- tokenizer */

/* A growable list of token ids; { 0 } is an empty one. */
typedef struct {
    int32_t *data;           /* owned */
    int      n, cap;
} q4_tokens;

/* push grows the list (q4_die when out of memory); free leaves t empty and
 * ready for use. */
void q4_tokens_push(q4_tokens *t, int32_t tok);
void q4_tokens_free(q4_tokens *t);

q4_vocab   *q4_vocab_load(const struct gguf_context *g);
void        q4_vocab_free(q4_vocab *v);
bool        q4_vocab_tekken(const q4_vocab *v);
int32_t     q4_vocab_n(const q4_vocab *v);
int32_t     q4_vocab_find(const q4_vocab *v, const char *text);   /* exact token text, -1 if absent */
/* Tokenize UTF-8 text; parse_special matches control tokens such as <|im_start|>.
 * The tokens are appended to out; no BOS is added. */
void        q4_tokenize(const q4_vocab *v, const char *text, size_t len, bool parse_special, q4_tokens *out);
/* Bytes of one token (control tokens give their literal text); "" for an id
 * out of range. Borrowed from the vocabulary; *len counts them, since the
 * token of byte 0 holds a NUL. */
const char *q4_token_bytes(const q4_vocab *v, int32_t tok, size_t *len);
/* A control or user-defined token, by the GGUF's token types. */
bool        q4_token_is_control(const q4_vocab *v, int32_t tok);

/* ---------------------------------------------------------------- session */

typedef struct q4_session q4_session;

typedef struct {
    uint32_t n_ctx;          /* positions the caches hold (0: 16384) */
    uint32_t n_batch;        /* prefill chunk (0: 512) */
    bool     force_dense;    /* skip QSA even past the dense regime (debug) */
    bool     force_qsa;      /* use the indexer path even in the dense regime (validation) */
    bool     no_ahead;       /* do not run layer 0 of the next token while the host samples */
    bool     mtp;            /* Usa il predittore del modello. Nano richiede anche mistral_mtp
                                al caricamento e q4_mistral_step durante la generazione. */
    bool     copy;           /* speculative decoding with drafts copied from the context (q4_copy below;
                                ignored with mtp): a pass carries up to Q4_COPY_MAX of them, and the logits
                                are then those of a batch, as with mtp */
} q4_session_params;

/* Drafts copied from the context (the session, qwen4.c). Text says again what
 * it said before: code, names, a file read back, a quotation. So the tokens
 * that followed the last earlier occurrence of the context's longest suffix
 * are a guess of what comes next, which a pass checks as it checks the MTP
 * block's draft. The session keeps one q4_copy: the index of the context,
 * the record of how often such guesses were right, and the rule that decides
 * how many of them a pass carries. Public for the tests. */
#define Q4_COPY_MAX     7    /* the most drafts a pass carries: a pass is at most 8 rows */
#define Q4_COPY_MATCH   8    /* the longest suffix looked up, in tokens */
#define Q4_COPY_MIN     2    /* the shortest that is a match */
#define Q4_COPY_CLASSES (2 * (Q4_COPY_MATCH - Q4_COPY_MIN + 1))

/* A draft the text has not answered yet: its tokens, compared one by one with
 * the tokens decoded after its pass. */
typedef struct {
    int     cls;                       /* its class in q4_copy's record */
    int     len;                       /* tokens in it */
    int     right;                     /* of them, those the text has agreed with so far */
    int32_t tok[Q4_COPY_MAX];
} q4_copy_draft;

typedef struct {
    /* the index: for the hash of an n-gram (Q4_COPY_MIN to Q4_COPY_MATCH tokens), one
     * more than the position of its last token, the last time it was seen (0: none) */
    uint32_t *at;                      /* owned, 1 << bits entries */
    int       bits;
    uint32_t  n;                       /* the n-grams ending before position n - 1 are in it */
    int32_t   stop;                    /* never in a draft: the token of an image's cells */
    int       force;                   /* every draft found is carried, up to force tokens, whatever the rule
                                          says (Q4_COPY_K, for measuring passes; 0: the rule) */
    /* the record, by class (the suffix matched, Q4_COPY_MIN to Q4_COPY_MATCH tokens, and
     * whether the draft answered last was right in its first token): the drafts, and
     * those right in their first j + 1 tokens */
    uint32_t  cnt[Q4_COPY_CLASSES];
    uint32_t  right[Q4_COPY_CLASSES][Q4_COPY_MAX];
    q4_copy_draft pend[Q4_COPY_MAX + 1];   /* the drafts not answered yet, oldest first */
    int       n_pend;
    int       prev;                    /* the draft answered last was right in its first token */
    double    tokens, cost;            /* tokens decoded and what their passes cost, in passes of one token */
} q4_copy;

/* n_ctx sizes the index; stop is a token never copied (-1: none). Dies when memory runs out. */
void q4_copy_init(q4_copy *c, uint32_t n_ctx, int32_t stop);
void q4_copy_free(q4_copy *c);
/* The draft for the context tok[0..n-1]: the tokens that followed the last
 * earlier occurrence of its longest suffix of Q4_COPY_MIN to Q4_COPY_MATCH
 * tokens, up to Q4_COPY_MAX of them and up to tok[n-1]. Returns their number
 * (0: no match), *match the length of the suffix (capped at Q4_COPY_MATCH).
 * The index follows the context: it is filled up to it, and emptied when the
 * context is shorter than what it has seen. */
int  q4_copy_find(q4_copy *c, const int32_t *tok, uint32_t n, int32_t *draft, int *match);
/* A decode step of tok[n-1] is about to run. tok[n-1] answers the drafts not
 * answered yet; then the draft for the context is found and recorded, and the
 * rule decides how many of its tokens the pass carries: up to k_max, the
 * number returned, in draft[0..k-1] (0: the token goes alone). */
int  q4_copy_next(q4_copy *c, const int32_t *tok, uint32_t n, int k_max, int32_t *draft);
/* The caller evaluated the next draft the pass carried, tok: decoded without a pass. */
void q4_copy_taken(q4_copy *c, int32_t tok);
/* The drafts the caller did not choose are taken back. */
void q4_copy_back(q4_copy *c);
/* The decode steps end (a batch follows): the drafts not answered are answered with what they have. */
void q4_copy_end(q4_copy *c);
/* Another context (a reset, a snapshot loaded): q4_copy_end, and the index emptied. The record stays. */
void q4_copy_forget(q4_copy *c);

/* I migliori k candidati per un token. Il campionatore non presuppone
 * alcun ordine dei logit restituiti dal modello. */
typedef struct {
    int32_t id[Q4_TOPK_MAX];
    float   logit[Q4_TOPK_MAX];
    int     n;
} q4_candidates;

/* Selezione esatta sui logit dell'host. Esclude i valori non finiti e
 * ordina a parità di punteggio per identificatore crescente. */
bool q4_candidates_top(q4_candidates *out, const float *logits, int n, int k);

/* new rounds n_ctx up to a multiple of 256 and caps it at the trained
 * length (q4_session_n_ctx gives the result); it exits through q4_die when
 * its buffers cannot be allocated. */
q4_session *q4_session_new(q4_model *m, const q4_session_params *sp);
void        q4_session_free(q4_session *s);
uint32_t    q4_session_pos(const q4_session *s);     /* cache cells in use (tokens, image tokens included) */
uint32_t    q4_session_n_ctx(const q4_session *s);   /* context capacity in tokens */
/* The first layer ahead of time (the session, qwen4.c): how many times the next evaluation was the
 * token layer 0 had run for, and how many times it was not and the layer was put back. */
void        q4_session_ahead_counts(const q4_session *s, uint64_t *used, uint64_t *dropped);
/* Speculative decoding (the session, qwen4.c): whether the session does it, how many drafts of the
 * MTP block were evaluated, how many of those the model then chose, how many drafts were left out
 * because the block gave them too little probability, and how many decode steps went without a
 * draft because drafting was not paying on the text. */
bool        q4_session_mtp(const q4_session *s);
bool        q4_session_mistral_mtp(const q4_session *s);
void        q4_session_mtp_counts(const q4_session *s, uint64_t *drafted, uint64_t *accepted, uint64_t *unsure,
                                  uint64_t *paused);
/* Drafts copied from the context: whether the session makes them, how many were evaluated, how many
 * of those the model then chose, and in how many passes. */
bool        q4_session_copy(const q4_session *s);
void        q4_session_copy_counts(const q4_session *s, uint64_t *drafted, uint64_t *accepted, uint64_t *passes);

/* The token of each cell in use (q4_session_pos of them); an image's cells
 * hold hp.ple_img_tok. Borrowed, and valid until the next evaluation or
 * reset. */
const q4_tokens *q4_session_tokens(const q4_session *s);
/* Empties the session: position 0, no tokens, the caches cleared (a first
 * layer run ahead is waited for and forgotten). Always true. There is no
 * rewind to an earlier position: the recurrent states cannot be taken
 * back, so a shorter conversation is evaluated again from 0. */
bool        q4_session_reset(q4_session *s);

/* Valuta i token dalla posizione corrente in blocchi di n_batch. Per
 * l'ultimo token logits_out riceve, se richiesti, tutti i logit e cand i
 * migliori cand_k candidati. Se manca spazio, un id non è valido o il
 * calcolo fallisce restituisce false e conserva i blocchi già valutati. */
bool q4_session_eval(q4_session *s, const int32_t *tokens, int n, int cand_k,
                     q4_candidates *cand, float *logits_out);
/* Evaluate tokens and copy the logits of the last n_tail of them to logits_out
 * ([n_tail][n_vocab]); n_tail must not exceed the size of the last chunk,
 * n % n_batch (or n_batch). Used by the perplexity mode. */
bool q4_session_eval_tail(q4_session *s, const int32_t *tokens, int n, int n_tail, float *logits_out);
/* Ultimi stati e logit allineati per la supervisione del token successivo. */
bool q4_session_features(q4_session *s, const int32_t *tokens, int n, int tail, float *logits, float *hidden);
void q4_session_adapter(q4_session *s, q4_adapter_phase phase);
bool q4_model_adapter(q4_model *m, q4_adapter_phase phase, int rank, const float *a, const float *b);

/* Entropia incrociata di una posizione. ab contiene A[rank,d] e B[k,rank].
 * work ha k celle; grad, se presente, accumula le derivate nella forma di ab.
 * La massa logaritmica rest include anche il bersaglio se label vale -1. */
enum { Q4_SFT_RANK = 8 };
bool q4_rl_advantages(const double *rewards, int n, double *out);
bool q4_rl_mixed_advantages(const double *rewards, int n, double *out, double mix);
bool q4_rl_read_grade(const char *line, uint64_t expected, double *out);
double q4_preference_loss(double diff, double reference, double beta, double *slope);
/* Confronto locale tra due token dopo lo stesso prefisso. Il gradiente
 * si accumula con il peso dato, la perdita restituita è senza peso. */
double q4_choice_loss(int d, int k, const float *h, const float *base, int chosen,
                      int rejected, float frozen, const float *ab, float *work,
                      float *grad, double weight);
/* Due contesti diversi scelgono in senso opposto al medesimo bivio. */
typedef struct {
    const float *h, *base;
    int chosen, rejected;
    float frozen_chosen, frozen_rejected;
} q4_choice_input;
double q4_swap_loss(int d, int k, q4_choice_input a, q4_choice_input b,
                    const float *ab, float *work, float *grad, double weight,
                    double *margin, bool *both);
bool q4_same_reply(q4_tokens a, int begin_a, q4_tokens b, int begin_b);
/* Primo token: probabilità di chiamare lo strumento e scarto rispetto
 * al miglior concorrente. Le righe congelate restano nel denominatore. */
double q4_sft_route_loss(int d, int k, const float *h, const float *base, int tool,
                         bool expected, float rest, float largest, const float *ab,
                         float *work, float *grad, double weight, double *gap);
/* Le parità tra chiamata e testo restano fuori da entrambi i successi. */
typedef struct {
    int calls, texts, opened, answered;
    double nll;
} q4_sft_validation;
bool q4_sft_prefer_route(q4_sft_validation base, q4_sft_validation best, q4_sft_validation candidate);
bool q4_training_value(const char *text, bool learning_rate, double *out);
int q4_dialogue_turns(const char *line);
/* Separa in loco la chiamata dal messaggio, solo su una riga valida. */
bool q4_extract_evidence(char *line, char **mode, char **statement);
typedef struct {
    char *prior_mode, *prior_statement;
    char *mode, *statement;
    q4_adapter_phase prior_phase;
} q4_evidence_fields;
bool q4_followup_fields(char *line, q4_adapter_phase phase, q4_evidence_fields *out);
const char *q4_answer_target(const char *label, const char *previous, const char *target);
typedef struct {
    const float *h, *base;
    float rest, largest;
} q4_route_input;
double q4_evidence_loss(int d, int k, int tool, q4_route_input call, q4_route_input text,
                        const float *ab, float *work, float *grad, double weight,
                        double *margin, bool *both);
double q4_rl_kl(int k, const float *old, const float *next, float rest);
/* Peso per token se una frazione della supervisione va ripartita per risposta. */
double q4_sft_token_weight(int total, int turns, int length, double balance);
/* Restituisce la distanza minima e marca nel bersaglio le posizioni
 * da predire diversamente dopo una chiamata rifiutata. */
int q4_sft_edit_mask(const int32_t *source, int n, const int32_t *target, int m, uint8_t *mask);
double q4_sft_edit_weight(int length, int edits, bool marked, double balance);
/* Indice del primo bivio nelle risposte, escluso il contesto comune. */
bool q4_same_context(q4_tokens a, int a_start, q4_tokens b, int b_start);
int q4_sft_fork(q4_tokens preferred, q4_tokens other, int start);
/* Scarto dei logit a parità di prefisso. -1 indica un token congelato. */
double q4_sft_fork_margin(const float *active, int k, int chosen, float frozen_chosen,
                          int rejected, float frozen_rejected);
double q4_sft_weighted_loss(int d, int k, const float *h, const float *base, int label,
                           float frozen_target, float rest, float largest,
                           const float *ab, float *work, float *grad, bool *hit, double weight);
double q4_sft_loss(int d, int k, const float *h, const float *base, int label,
                   float frozen_target, float rest, float largest,
                   const float *ab, float *work, float *grad, bool *hit);
/* Evaluate an image's embeddings (q4_vision_encode_*) at the current position,
 * without logits. M-RoPE: with p the next temporal position, row r and column
 * c of the grid sit at [p, p + r, p + c]; the token after the image continues
 * at p + max(nx, ny). Every image cell hashes as hp.ple_img_tok in the n-gram
 * histories. The chat template wraps it in <|vision_start|> <|vision_end|>. */
typedef struct q4_image q4_image;
bool q4_session_eval_image(q4_session *s, const q4_image *img);

/* Snapshot of the whole session state (caches + tokens), for prompt caching.
 * key is the caller's: the file is loaded only when its key, format and
 * n_ctx match, else load returns false and leaves the session as it was. A
 * damaged file is reported and leaves the session reset. save removes a
 * file it could not write whole. */
bool q4_session_save(q4_session *s, const char *path, uint64_t key);
bool q4_session_load(q4_session *s, const char *path, uint64_t key);

/* La squadra conserva un solo prefisso testuale per modello. Un errore
 * di allocazione lascia disponibile il normale calcolo del prefisso. */
typedef struct q4_prefix q4_prefix;
bool q4_session_prefill_shared(q4_session *s, const int32_t *ids, int n, q4_prefix **cache, bool *hit);
void q4_prefix_free(q4_prefix *cache);

/* Il callback deve attendere l'evento prima di restituire il controllo.
 * Può cedere il turno ad altre sessioni, mai alla propria. */
typedef void (*q4_wait_fn)(void *user, ggml_backend_event_t event);
#define Q4_JOINT_MAX 4
typedef struct q4_step q4_step;
/* Il piano più recente di ogni fase di pooling resta disponibile anche
 * quando le sequenze non completano il pool nello stesso passo. */
typedef struct q4_joint q4_joint;
typedef struct { q4_joint *plan[4]; } q4_joint_cache;
typedef bool (*q4_join_fn)(void *user, q4_step *step, enum ggml_status *status);
void q4_session_bench_reset(q4_session *s);
bool q4_session_set_dispatch(q4_session *s, q4_wait_fn wait, q4_join_fn join, void *user);
bool q4_joint_run(q4_joint_cache *cache, q4_step **steps, int count, enum ggml_status *status);
void q4_joint_free(q4_joint_cache *cache);
void q4_bench_streams(q4_model *m, const q4_session_params *sp, const int32_t *ids,
                      int n, int streams, int steps, int reps, int participant, int window);

/* Ramo temporaneo per risposte alternative dello stesso turno SFT.
 * La sessione conserva un solo prefisso e lo invalida al ripristino
 * da file o all'azzeramento. Non è una cache persistente. */
bool q4_session_mark_prompt(q4_session *s);
bool q4_session_rewind_prompt(q4_session *s);

/* --------------------------------------------------------------- sampling */

typedef struct {
    float    temp;          /* <= 0: greedy */
    int      top_k;         /* <= Q4_TOPK_MAX; <= 0 or above it: Q4_TOPK_MAX */
    float    top_p;         /* >= 1: off */
    float    min_p;         /* <= 0: off */
    float    presence_penalty;   /* taken off a seen token's logit; 0: none */
    uint64_t seed;
} q4_sampler_params;

typedef struct {
    q4_sampler_params p;
    q4_rng   rng;
    uint64_t nano_rng;      /* DS4 condivide la stessa sequenza fra estrazione e verifica. */
    uint8_t *seen;          /* owned: presence bitmap over the vocabulary */
    int32_t  n_vocab;
} q4_sampler;

void    q4_sampler_init(q4_sampler *s, const q4_sampler_params *p, int32_t n_vocab);
void    q4_sampler_free(q4_sampler *s);
/* accept: tok joins the tokens the presence penalty counts (nothing without
 * a penalty); forget: none counts any more, for a context that starts
 * again. pick: a token from the candidates; none exits (q4_die). */
void    q4_sampler_accept(q4_sampler *s, int32_t tok);
void    q4_sampler_forget(q4_sampler *s);
int32_t q4_sampler_pick(q4_sampler *s, const q4_candidates *c);
/* Number of GPU candidates the sampler needs (penalties widen it). */
int     q4_sampler_cand_k(const q4_sampler *s);

/* MTP nativo di Nano. Scrive e registra uno o due token già verificati
 * (compresa l'eventuale fine del turno), senza superare il limite. Con
 * stop=false il benchmark prosegue anche oltre la fine del testo.
 * La verifica greedy su GPU lascia disponibile solo il prossimo id.
 * Fino alla successiva valutazione ordinaria non si può chiedere la riga
 * completa né passare al campionamento con temperatura positiva.
 * Restituisce il numero di token, oppure -1 se la sessione non è valida. */
int q4_mistral_step(q4_session *s, q4_sampler *sampler, int remaining, bool stop, int32_t ids[2]);

/* La generazione diretta usa MTP, le copie dal contesto oppure un singolo
 * argmax. Le copie conservano il campionatore di q4. I token restituiti
 * sono già nella sessione. Per --copy il dump facoltativo dispone di
 * (1 + Q4_COPY_MAX) righe da n_vocab logit, una per id confermato. */
bool q4_mistral_direct(const q4_session *s, const q4_sampler *sampler);
int q4_mistral_decode(q4_session *s, q4_sampler *sampler, int remaining, bool stop,
                      int32_t ids[1 + Q4_COPY_MAX], float *dump);

/* ----------------------------------------------------------------- vision */

/* Proiettore Qwen separato o codificatore Pixtral integrato nel GGUF. */
typedef struct q4_vision q4_vision;

struct q4_image {
    int    nx, ny;            /* merged patch grid: nx * ny tokens, row-major */
    int    n_embd;            /* the text model's embedding width */
    int    width, height;     /* the decoded image */
    int    res_w, res_h;      /* the size the encoder saw */
    float *embd;              /* owned: [nx * ny][n_embd] */
    int32_t *layout;          /* Token Pixtral, inclusi i separatori di riga, oppure NULL. */
    uint8_t fingerprint[32];  /* Identità dell'immagine nel prefisso Mistral. */
};

/* load exits through q4_die on a projector it cannot use (another type, a
 * shape it does not support, a width that is not the model's). */
q4_vision *q4_vision_load(const char *path, const q4_model *m);
void       q4_vision_free(q4_vision *v);
/* Decode (stb_image: JPEG, PNG, BMP, GIF, TGA, PSD, HDR, PIC, PNM) and encode
 * an image file; false, with a message in err, on failure. */
bool       q4_vision_encode_file(q4_vision *v, const char *path, q4_image *out, char *err, size_t err_size);
/* Encode 8-bit RGB pixels (row-major, 3 bytes a pixel); errors as above. */
bool       q4_vision_encode_rgb(q4_vision *v, const uint8_t *rgb, int w, int h, q4_image *out, char *err, size_t err_size);
void       q4_image_free(q4_image *img);
/* The projector of a model: "mmproj*.gguf" in the model's directory, else in
 * its parent, else in a directory beside the model's, where only one whose
 * general.name is model_name and whose output is n_embd wide is taken
 * (model_name NULL: not there); NULL if there is none (the string is owned
 * by the caller). */
char      *q4_vision_find(const char *model_path, const char *model_name, uint32_t n_embd);

/* Preprocessing steps, public for the unit tests. */
/* Qwen's smart_resize: edges rounded half-to-even to multiples of align,
 * then scaled into [min_px, max_px] pixels keeping the aspect ratio. */
void q4_vision_target_size(int w, int h, int align, int min_px, int max_px, int *out_w, int *out_h);
/* Pillow's bicubic resampling (a = -0.5) of 8-bit RGB, 22-bit fixed point. */
bool q4_vision_resize(const uint8_t *src, int sw, int sh, uint8_t *dst, int dw, int dh);

/* ============================================================================
 * The chat (qwen4_chat.c)
 * ============================================================================
 *
 * The chat template as tokens, the reasoning effort, the status bar and its
 * menu, images named in a chat line, and the clipboard. */

/* ------------------------------------------------------------------- chat */

typedef enum { Q4_EFFORT_OFF, Q4_EFFORT_LOW, Q4_EFFORT_HIGH, Q4_EFFORT_XHIGH } q4_effort;

const char *q4_effort_name(q4_effort e);
bool        q4_effort_parse(const char *name, q4_effort *out);   /* "off", "low", "high", "xhigh" */
/* The /effort command: the level named in arg, or with an empty arg the one chosen from a menu with the
 * arrow keys. 1: *out is set; 0: the menu was left; -1: arg names no level; -2: no terminal for a menu. */
int         q4_effort_choose(const char *arg, q4_effort current, q4_effort *out);
/* Livello di ragionamento nel formato del lessico in uso. */
void        q4_chat_effort_block(const q4_vocab *v, q4_effort e, q4_tokens *out);
/* Append the prompt prefix (system header), a user turn and the assistant
 * opening to out. system may be NULL. first_turn selects whether the system
 * header is emitted. */
void q4_chat_user_turn(const q4_vocab *v, q4_effort e, const char *system, const char *user,
                       bool first_turn, q4_tokens *out);
/* Images in a prompt: each Q4_MEDIA_MARKER in the text becomes
 * <|vision_start|> (the image) <|vision_end|>; at[k] receives the index of
 * the token the k-th image goes before. Return the number of markers, or -1
 * if there are more than max_at. */
#define Q4_MEDIA_MARKER "<__media__>"
int  q4_chat_user_turn_images(const q4_vocab *v, q4_effort e, const char *system, const char *user,
                              bool first_turn, q4_tokens *out, int *at, int max_at);
/* Raw prompt (control tokens parsed) with markers, as above. */
int  q4_tokenize_images(const q4_vocab *v, const char *text, q4_tokens *out, int *at, int max_at);
/* Chiude la risposta con il ritorno a capo Qwen o il terminatore Tekken. */
void q4_chat_close_assistant(const q4_vocab *v, q4_tokens *out);

/* Il prefisso contiene sistema, schemi JSON e livello nell'ordine del
 * modello. I messaggi sono delimitati per ruolo. I dati esterni e il testo
 * dell'utente non possono introdurre marcatori di controllo. */
void q4_chat_system(const q4_vocab *v, q4_effort e, const char *tools, const char *system, q4_tokens *out);
void q4_chat_begin(const q4_vocab *v, const char *role, q4_tokens *out);
void q4_chat_text(const q4_vocab *v, const char *text, q4_tokens *out);
int  q4_chat_image(const q4_vocab *v, q4_tokens *out);
void q4_chat_end(const q4_vocab *v, const char *role, q4_tokens *out);
void q4_chat_open_assistant(const q4_vocab *v, q4_effort e, q4_tokens *out);

/* ------------------------------------------------------------- status bar */

/* The chat's status bar, centered on the terminal's last row, which is kept
 * out of the scrolling region. start returns false (and the other calls do
 * nothing) when stdin or stdout is not a terminal or TERM is dumb. stop is
 * async-signal-safe and also runs at exit. */
#define Q4_BAR_PREFILL "\033[96m"   /* bright cyan */
#define Q4_BAR_DECODE  "\033[92m"   /* bright green */
#define Q4_BAR_CTX     "\033[95m"   /* bright magenta */
#define Q4_BAR_SEP     "\033[90m"   /* gray */
bool q4_bar_start(void);
void q4_bar_set(double prefill_tok_s, double decode_tok_s, uint32_t ctx_used, uint32_t ctx_max);
void q4_bar_note(const char *label, const char *text);   /* text typed while the agent works; NULL, NULL removes it */
void q4_bar_stop(void);
size_t q4_term_clip(const char *s, size_t len, size_t cols);   /* the bytes of s that fit in cols columns, on whole characters */
size_t q4_term_cols(void);                                      /* the terminal's width (80 when unknown) */
void   q4_term_clear(void);                                     /* erases the screen and the scrollback (the status bar is drawn again); the cursor ends at the top left */
/* A menu the arrow keys choose from: the item taken, or -1 (left with Esc, or no terminal
 * for it). q4_menu_key is its key handling, for the tests. */
int    q4_term_menu(const char *title, const char *const *items, const char *const *notes, int n, int current);
bool   q4_term_menu_possible(void);                             /* stdin and stdout are a terminal that can show one */
int    q4_menu_key(int n, int cur, const unsigned char *key, size_t len, bool *done);

/* ------------------------------------------------------------ attachments */

/* Image files named in a chat line. q4_attach_split: the
 * readable image files among the line's words, in order (at most max, each
 * malloc'd into paths); *text gets the line, malloc'd, with each replaced by
 * Q4_MEDIA_MARKER, the text around them trimmed. Returns their number.
 * Words: 'quoted', "quoted" or backslash-escaped; file:// URLs are decoded
 * and a leading ~/ is expanded. q4_attach_fold: the linenoise fold callback
 * (see linenoiseFoldCallback) that folds a paste of image paths and shows it
 * as "[Image #N]", N counting the images earlier in the line; a fold
 * that holds other text keeps linenoise's own label. */
int    q4_attach_split(const char *line, char **paths, int max, char **text);
size_t q4_attach_fold(const char *buf, size_t len, size_t start, size_t end, char *display, size_t size);
char  *q4_attach_display(const char *line);   /* the line with each image path shown as "[Image #N]"; owned by the caller */
char  *q4_attach_paste(void);                 /* the clipboard's image as text for the line (Ctrl-V); NULL: none; owned */
/* The linenoise paste callback (see linenoisePasteCallback). pasted == NULL:
 * q4_attach_paste(). Otherwise, when the pasted text is the bare name of an
 * image file copied on the clipboard (what a terminal may paste for a file
 * copied in the Finder), the file's path; NULL to keep the paste as it is. */
char  *q4_attach_pasted(const char *pasted, size_t len);

/* -------------------------------------------------------------- clipboard */

/* The clipboard. The files copied there, or the file its
 * picture was saved to: absolute paths, one per line, owned by the caller.
 * NULL when it holds neither, and on systems other than macOS. */
char  *q4_clipboard_files(void);
char  *q4_clipboard_picture(void);            /* the same, for the picture alone even when files are there */

/* ============================================================================
 * The agent (qwen4_agent.c)
 * ============================================================================
 *
 * The coding agent (q4 --agent): its text buffer, tool calls and tools,
 * the keyboard while it works, its conversations on disk, and its loop. */

/* ------------------------------------------------------------- text buffer */

/* A growable string, always NUL-terminated once something was appended. */
typedef struct {
    char  *s;       /* owned */
    size_t n, cap;
} q4_buf;
void q4_chat_result_text(const q4_vocab *v, q4_buf *text, q4_tokens *out);

void  q4_buf_put(q4_buf *b, const char *s, size_t n);
void  q4_buf_puts(q4_buf *b, const char *s);
void  q4_buf_printf(q4_buf *b, const char *fmt, ...) __attribute__((format(printf, 2, 3)));
/* The string (owned by the caller, "" when nothing was appended); b is left empty. */
char *q4_buf_take(q4_buf *b);
void  q4_buf_free(q4_buf *b);
/* Make the text safe to show the model and the terminal: invalid UTF-8 bytes
 * become U+FFFD; escape sequences, carriage returns and other control
 * characters (all but newline and tab) are dropped. */
void  q4_buf_sanitize(q4_buf *b);

/* Set by Ctrl-C while the agent works: the reply, the shell command or the
 * page load in progress stops, and the agent returns to its prompt. */
extern _Atomic sig_atomic_t q4_agent_interrupted;

/* -------------------------------------------------------------- tool calls */

#define Q4_TOOL_MAX_ARGS 12

/* One call, as the model wrote it between <tool_call> and </tool_call>:
 *
 *   <function=NAME>
 *   <parameter=ARG>
 *   value
 *   </parameter>
 *   </function>
 *
 * A value is raw text (the newline after the opening tag and the one before
 * the closing tag are not part of it). It ends at the first </parameter> that
 * is followed by another parameter, by </function> or by the end of the
 * call, so a value may itself contain "</parameter>". */
typedef struct {
    char *name;                          /* owned */
    int   n_args;
    char *arg_name[Q4_TOOL_MAX_ARGS];    /* owned */
    char *arg_val[Q4_TOOL_MAX_ARGS];     /* owned */
} q4_tool_call;

/* Parses the text between <tool_call> and </tool_call> (len bytes) into c;
 * false, with c empty and a message in err, when the call is malformed. */
bool        q4_tool_call_parse(const char *text, size_t len, q4_tool_call *c, char *err, size_t err_size);
bool        q4_mistral_call_parse(const char *text, size_t len, q4_tool_call *c, char *err, size_t err_size);
void        q4_tool_call_free(q4_tool_call *c);
const char *q4_tool_arg(const q4_tool_call *c, const char *name);   /* NULL if absent */

/* ------------------------------------------------------------------- tools */

typedef struct q4_web q4_web;

/* Asks the user a yes/no question; *always is set when the answer covers the
 * rest of the session. */
typedef bool (*q4_confirm_fn)(void *user, const char *question, bool *always);
typedef bool (*q4_load_image_fn)(void *user, const char *path, q4_image *out, char *err, size_t err_size);

/* A statement Quaerens decided in this conversation, as q4 recorded it from
 * Quaerens's own output: the model cites it as [Q7], and the reader is
 * shown this record's verdict next to the citation, never the model's
 * account of it. */
typedef enum { Q4_COVERAGE_LEGACY, Q4_COVERAGE_NONE, Q4_COVERAGE_FULL } q4_coverage;
typedef enum { Q4_CHECK_SKIPPED, Q4_CHECK_ACCEPTED, Q4_CHECK_INCONCLUSIVE, Q4_CHECK_REJECTED } q4_recheck;

typedef struct {
    int   id;            /* the number it is cited by: [Q7] is 7 */
    char *statement;     /* owned: as Quaerens read it; NULL when /resume brought the record back without it */
    char *values;        /* owned: the values of mode at, or of a program's run; NULL: none */
    char *verdict;       /* owned: Quaerens's verdict line */
    bool  doubted;       /* il verificatore autonomo ha rifiutato la prova */
    char *original;      /* forma precedente alla normalizzazione, se diversa */
    q4_coverage coverage;
    q4_recheck recheck;
} q4_claim;

/* The statements of the conversation, numbered in the order Quaerens
 * decided them. last never goes down within a conversation: a number seen
 * once, in a result or in the model's text, is never given again. */
typedef struct {
    q4_claim *v;         /* owned */
    int       n, cap;
    int       last;      /* the highest number given or seen; the next statement gets last + 1 */
} q4_claims;

/* Asks the user to choose among n options (labels[i], with notes[i] beside it
 * when not NULL); the user may also type an answer, or leave the choice to
 * the agent. Returns the option taken (0 to n-1); -1 when the choice was
 * left to the agent (or no menu could be shown); -2 with the typed answer in
 * typed (at most typed_size bytes with the NUL); -3 when the user
 * interrupted (Ctrl-C at the prompt for a typed answer). */
typedef int (*q4_ask_fn)(void *user, const char *question, const char *const *labels, const char *const *notes, int n,
                         char *typed, size_t typed_size);

/* A page, or another file with a visual form (an image, a model, a
 * document, a video: q4_visual_file), that the design tools have seen, and
 * what they found, each finding kept with the content it was made on: for a
 * page the hash of its HTML and of the local stylesheets and scripts it
 * links (q4_design_hash), for any other file the hash of its bytes. An edit
 * changes the hash, which makes every finding about the old content stale
 * without anything having to be forgotten. 0 means none. */
typedef struct {
    char     path[PATH_MAX];     /* absolute; "" for a free slot */
    uint64_t checked;            /* design_check found no P0 in this content (a page) */
    uint64_t seen_wide;          /* see_page showed this content at a width of 1024 or more */
    uint64_t seen_narrow;        /* ... and at 480 or less */
    uint64_t viewed;             /* view_image showed this content (an image file) */
    uint64_t passed;             /* a critique passed for this content */
    uint64_t delivered;          /* deliver handed this content over (a page) */
    uint64_t served;             /* a page served on this machine (path is its address): its content when a design
                                    tool last read it; such a page has no file to hash between two of them */
    double   score;              /* that critique's composite */
} q4_design_page;

#define Q4_DESIGN_PAGES 32

/* The design work of a conversation (qwen4_agent.c, "Design"):
 * the plan the model keeps with todo, and the pages. /clear and /resume
 * start it again; a compaction keeps it, since the task goes on. */
typedef struct {
    char  *todo;                 /* owned: the plan as todo wrote it last, one "[x] ", "[>] " or "[ ] " item per line; NULL: none.
                                    todo is offered for every task: the plan of any work lives here */
    int    todo_open;            /* its items not done */
    q4_design_page page[Q4_DESIGN_PAGES];
    int    next;                 /* the slot the next new page takes when none is free: the oldest */
    char   shots[PATH_MAX];      /* the screenshots' directory, made at the first; "": none yet */
    int    n_shots;
    time_t since;                /* the task's start: a file changed from then on was made by it (q4_visual_unchecked) */
    uint64_t told;               /* the list of unchecked visual output last reported to the model, hashed; 0: none */
} q4_design;

/* A skill: a guide to one kind of work (building and debugging software,
 * formal reasoning, visual design, 3D, graphics, testing in real
 * environments), a Markdown file that the model loads with the skill tool
 * when the task needs it. Its front matter names it and says in one line
 * what it is for; it may also list what the work uses, which the
 * availability probe looks for (q4_machine_note): `requires:` commands,
 * `apps:` application bundles, `python:` modules, and `visual:` file
 * extensions that have a visual form besides the common ones. The knowledge
 * of particular programs lives here, in data, never in q4's code. */
typedef struct {
    char name[64];               /* lower case letters, digits, - and _ */
    char desc[256];              /* the line of the index */
    char path[PATH_MAX];         /* the file */
} q4_skill;

/* Il coordinatore riserva una chat prima di accodare il primo incarico.
 * La preparazione vede ancora la storia del mittente. Ogni turno restituisce
 * un testo di proprietà della squadra, separato dal ragionamento privato. */
#define Q4_TEAM_MAX 32
typedef struct q4_team q4_team;
typedef bool (*q4_team_open_fn)(void *user, int id, bool forked, char *error, size_t cap);
typedef char *(*q4_team_turn_fn)(void *user, int id, const char *task, bool *failed);
q4_team *q4_team_new(int capacity, q4_team_open_fn open_chat, q4_team_turn_fn turn, void *user);
void q4_team_yield(q4_team *team, int id);
void q4_team_free(q4_team *team);

typedef struct {
    q4_team *team;               /* Condivisa, presente soltanto con più chat. */
    int agent_id;                /* Zero per il coordinatore. */
    char   root[PATH_MAX];       /* the working directory, as realpath gives it */
    bool   approve_all;          /* --yes, or the user answered "always" */
    q4_confirm_fn    confirm;    /* NULL: nobody to ask, so what needs approval is refused */
    void            *confirm_user;
    q4_ask_fn        ask;        /* NULL: nobody to ask (no terminal): the ask tool is not offered */
    void            *ask_user;
    q4_load_image_fn load_image; /* NULL: no vision projector */
    void            *image_user;
    q4_web          *web;        /* borrowed; NULL: no web tools */
    char   quaerens[PATH_MAX];   /* the mathresearcher of the quaerens tool; "": the tool is not offered */
    bool   quaerens_only;        /* Anche le chiamate fuori dallo schema passano per questo vincolo. */
    bool   derive;               /* Presenza del protocollo di derivazione e del checker separato. */
    q4_claims claims;            /* what quaerens decided in this conversation */
    bool   decide_explains;      /* a call in mode decide runs as explain: the agent sets it while the task has
                                    not read a worked solution */
    int    quaerens_calls;       /* quaerens calls on statements in this task (q4_quaerens_count) */
    int    quaerens_since;       /* the record's last number when the task began: the task's verdicts come after it */
    q4_design design;
    char mobbin_server[PATH_MAX]; /* Server MCP locale in sola lettura, vuoto se disattivato. */
    char mobbin_node[PATH_MAX];   /* Eseguibile risolto all'avvio, mai indicato dal modello. */
    char   skills_dir[PATH_MAX]; /* the built-in skills (q4_skills_find); "": none */
    q4_skill *skill;             /* owned: the skills of this conversation (q4_skills_load) */
    int    n_skills;
    char   visual_ext[256];      /* the skills' `visual:` extensions, each as ".ext " */
} q4_tools;

typedef struct {
    char    *text;               /* owned: what the model reads */
    char     note[200];          /* one line for the user's screen */
    bool     failed;
    bool     has_image;
    q4_image image;              /* owned when has_image */
    char     image_path[PATH_MAX];   /* the file the image came from */
} q4_tool_result;

/* Sets t->root from dir (NULL or "": the process's working directory). */
bool q4_tools_init(q4_tools *t, const char *dir, char *err, size_t err_size);
/* Runs one call. Never fails as a function: an error is a result the model reads. */
void q4_tool_run(q4_tools *t, const q4_tool_call *c, q4_tool_result *r);
void q4_tool_result_free(q4_tool_result *r);
/* Registro della chiamata generata per chi valuta il campione. */
void q4_review_action(q4_buf *out, const q4_tool_result *result);
/* What a call does, in a few words, for the screen (the path, the command, the query). */
void q4_tool_describe(const q4_tool_call *c, char *out, size_t size);

/* A tool call the model is still writing, for the screen: the text after
 * <tool_call> so far. Everything is one line, cleaned for the terminal. */
typedef struct {
    char name[48];      /* the tool; "" until its name is complete */
    char what[200];     /* the argument the call is known by (a path, a command, a query), as far as it is written */
    char arg[32];       /* the argument being written now; "" between two arguments */
    int  lines;         /* that argument's lines so far */
    char tail[400];     /* its last line with text in it; "" when `what` shows it already */
} q4_call_progress;
void q4_tool_call_progress(const char *text, size_t len, q4_call_progress *p);
/* Schemi delle funzioni, un oggetto JSON per riga, di proprietà del chiamante.
 * L'agente di sviluppo offre sempre file, shell e lista di attività, poi
 * aggiunge gli strumenti disponibili. Il dialogo dedicato espone solo Quaerens. */
char *q4_tools_schema(bool web, bool vision, bool quaerens, bool ask, bool design, const q4_tools *t);

/* The design tools (qwen4_agent.c, "Design").
 * clear: a new conversation resets the plan and pages.
 * end: also removes screenshots and offline references.
 * hash: the content the findings are kept with, FNV-1a over the page and the
 *   local CSS and JS it links; 0 when the page cannot be read.
 * lint: the source check of the page at path (absolute, inside t->root):
 *   one line per finding, "P0 ...", "P1 ..." or "P2 ...", appended to out;
 *   returns the number of P0, and the number of P1 in *p1.
 * composite: DStudio's weighting of a critique's four scores. */
bool     q4_mobbin_find(q4_tools *t);
void     q4_design_clear(q4_design *d);
void     q4_design_end(q4_design *d);
uint64_t q4_design_hash(const q4_tools *t, const char *path);
int      q4_design_lint(const q4_tools *t, const char *path, q4_buf *out, int *p1);
double   q4_design_composite(double critic, double brand, double a11y, double copy);
/* The plan of todo, normalized: one item per line, "[x] " done, "[>] " in
 * progress, "[ ] " open (markdown boxes, bullets and numbers taken off).
 * NULL, with err, for no items or more than Q4_TODO_MAX; *open gets the
 * items not done. Owned by the caller. */
#define Q4_TODO_MAX 20
char    *q4_todo_parse(const char *items, int *open, char *err, size_t err_size);
/* One option line of ask, "Label — note": the label and the note (after an
 * em or en dash, " -- " or " - "; "" when none) into their buffers, with
 * bullets and numbers taken off. False for a blank line. */
bool     q4_ask_option(const char *line, char *label, size_t label_size, char *note, size_t note_size);
/* The mathresearcher binary of the quaerens tool, as an absolute path:
 * $Q4_QUAERENS when it is set, else the one beside the running q4. False,
 * with out "", when it is not an executable file: the tool is then not
 * offered. checker and INSTRUCTION.md are looked for beside it. */
bool q4_quaerens_find(char out[PATH_MAX]);
bool q4_can_derive(const char *binary);
/* A page served on this machine, which the design tools take besides the
 * HTML files of the working directory: an http or https address whose host
 * is localhost, 127.0.0.1 or [::1], with any port and path. Copied into out
 * (size bytes) without the blanks around it; false, with the reason in err,
 * for any other address. */
bool q4_local_url(const char *s, char *out, size_t size, char *err, size_t err_size);
/* The quaerens tool's statement with the Unicode symbols of mathematics
 * (∀, ∈, ℕ, ≥, ⟹, ≠, ...) written as their LaTeX commands, which is the only
 * notation Quaerens reads; owned by the caller. *changed (if not NULL) says
 * whether a symbol was replaced. */
char *q4_quaerens_latex(const char *s, bool *changed);
/* Whether a task asks for formal work, the kind for which quaerens is
 * mandatory: a proof, a non-trivial exact computation, a correctness,
 * complexity or termination claim, an optimum, a counterexample. Read from
 * the task's words (English and Italian), never from tool names; it only
 * decides when q4 reminds the model of quaerens (a shell call made before
 * any statement was sent), the rule itself is in the system prompt. */
bool q4_task_formal(const char *text);
/* The count of a task's quaerens calls and its reminder. begin: a new
 * task (the count to 0, the task's verdicts are those recorded from now
 * on). count: one more call on statements; when the count reaches
 * Q4_QUAERENS_NOTE, and every Q4_QUAERENS_AGAIN calls after it, the
 * reminder is appended to note and true returned: how many calls, what
 * the task established (PROVED, SOLVED, FALSE, from q4's record, not
 * doubted by checker), how many came back NOT PROVED or UNSUPPORTED, and
 * what to do next. It never stops a call. */
#define Q4_QUAERENS_NOTE  12
#define Q4_QUAERENS_AGAIN 4
void q4_quaerens_begin(q4_tools *t);
bool q4_quaerens_count(q4_tools *t, q4_buf *note);
bool q4_quaerens_observe(q4_tools *t, const char *mode, q4_tool_result *result);
/* Whether a result of quaerens established something: a line "[Qn]
 * PROVED", "[Qn] SOLVED" or "[Qn] FALSE". The agent then stops running
 * decide as explain for the task (q4_tools.decide_explains). */
bool q4_result_establishes(const char *result);
bool q4_answer_ready(const q4_claims *claims, int previous);
q4_adapter_phase q4_followup_phase(const q4_claims *claims, int previous);

/* Skills, the machine and visual output (qwen4_agent.c).
 * skills_find: the built-in skills' directory, absolute: $Q4_SKILLS_DIR,
 *   else skills/ above or beside the running q4; false with out "".
 * skills_load: t->skill from t->skills_dir, then $HOME/.q4/skills, then
 *   the working directory's .q4/skills (a later skill of the same name
 *   replaces an earlier one), and t->visual_ext from their front matter;
 *   returns how many. skills_free: none left.
 * skills_index: "- name: description" per skill, sorted by name.
 * machine_note: what the skills' front matter asks to look for, found or
 *   not: one line for the environment, "" when they ask for nothing.
 * visual_file: whether path has a visual form by its type: an image, a
 *   vector drawing, a 3D model or scene, a document, a video, a page, or
 *   an extension a skill declared.
 * visual_unchecked: the visual output of the task (files made since
 *   t->design.since, and pages with a record) whose present content has
 *   no passed critique, or, for a page, was not delivered: one line each
 *   in out, with what it still needs. Returns how many. */
bool  q4_skills_find(char out[PATH_MAX]);
int   q4_skills_load(q4_tools *t);
void  q4_skills_free(q4_tools *t);
void  q4_skills_index(const q4_tools *t, q4_buf *out);
void  q4_machine_note(const q4_tools *t, q4_buf *out);
bool  q4_visual_file(const q4_tools *t, const char *path);
int   q4_visual_unchecked(q4_tools *t, q4_buf *out);

/* The record of Quaerens's verdicts. Each statement the quaerens tool
 * decides is recorded in t->claims with a number, which its result shows
 * as [Q7]. The answer does not cite them: q4 takes out a citation the model
 * writes anyway, and prints the verdicts of the task in a table after the
 * answer. */

/* How far a recorded verdict goes, for its color: certified (an
 * established verdict whose certificate was checked), established (PROVED,
 * SOLVED, FALSE, TRUE AT, FALSE AT without one), open (anything else, or a
 * certificate checker rejected), unknown (no statement has the number). */
typedef enum { Q4_CITE_CERTIFIED, Q4_CITE_ESTABLISHED, Q4_CITE_OPEN, Q4_CITE_UNKNOWN, Q4_CITE_KINDS } q4_cite_kind;

const q4_claim *q4_claims_find(const q4_claims *cl, int id);
void q4_claims_clear(q4_claims *cl);
/* A conversation read again by /resume: every [Qn] in text raises
 * cl->last; with tool (text is a result of quaerens) its "[Qn] VERDICT"
 * lines and "--- [Qn] STATEMENT" headers are recorded again. The model's
 * own text is never recorded: it could name a verdict Quaerens never gave. */
void q4_claims_recall(q4_claims *cl, const char *text, bool tool);
/* The citation at s[0..n): [Q7], [Q7, Q9], or a range [Q27-Q35] or
 * [Q27–Q35] (en dash), alone or in a list. Its length when s starts with a
 * whole one, its numbers in ids (*n_ids of them, ranges spelled out); 0
 * when s does not start with one, or holds more than max numbers; -1 when
 * the n bytes may still become one. Callers pass Q4_CITE_MAX_IDS. */
enum { Q4_CITE_MAX_IDS = 64 };
int  q4_cite_scan(const char *s, size_t n, int ids[], int max, int *n_ids);
/* "Q7: PROVED, certificate checked", from the record, appended to out. */
q4_cite_kind q4_cite_badge(const q4_claims *cl, int id, q4_buf *out);

/* The answer as the reader is shown it, a piece at a time: a citation is
 * taken out, with the blank before it, and the bytes that may still begin
 * one (a blank, a "[") are held until it is known. */
typedef struct { char held[64]; int n; bool blank; } q4_cite_stream;
void q4_cite_strip(q4_cite_stream *st, const char *b, size_t n, q4_buf *out);
void q4_cite_flush(q4_cite_stream *st, q4_buf *out);

/* The table shown after the final answer: each statement decided after
 * number since, in order, with its badge, its statement and its verdict.
 * Nothing when there is none. color: NULL, or the escape that starts each
 * kind and, at [Q4_CITE_KINDS], the one that restores the text's color. */
void q4_claims_table(const q4_claims *cl, int since, const char *const color[], q4_buf *out);

/* Resolves a tool's path: relative paths start at the working directory,
 * symbolic links are followed, and the result must lie inside the working
 * directory. The file itself may not exist yet (its directories may not
 * either). False with a message in err when the path leaves the directory. */
bool q4_tools_resolve(const q4_tools *t, const char *path, char out[PATH_MAX], char *err, size_t err_size);

/* ---------------------------------------------------------------- keyboard */

/* The keyboard while the agent works: a thread reads it, the
 * status bar shows the text, Enter queues the line. */
bool  q4_input_init(void);      /* false without a terminal: the calls below then do nothing */
void  q4_input_images(bool on); /* the model sees images: paths are shown as "[Image #N]", Ctrl-V takes the clipboard's */
void  q4_input_chats(int count);
void  q4_input_on(void);        /* the reader takes the keyboard */
void  q4_input_off(void);       /* and gives it back, the terminal as it was (for the line editor) */
char *q4_input_pop(void);       /* the oldest queued line, owned by the caller; NULL if none */
void  q4_input_unpop(char *line);   /* puts a line back first in the queue (takes ownership) */
bool  q4_input_typing(void);    /* a line is being typed or pasted */
bool  q4_input_pending(void);   /* a line is queued or half typed (meaningful with the reader off) */
void  q4_input_wait(void);      /* until that line is entered or erased (Ctrl-C erases it) */
void  q4_input_restore(void);   /* signal-safe: the terminal's settings back, for the exit paths */
/* The parser, public for the unit tests: bytes as the terminal sends them. */
void  q4_input_feed(const unsigned char *bytes, size_t n);
const char *q4_input_text(void);   /* the line so far; "" when none */

/* ---------------------------------------------------------- saved sessions */

/* The conversation on disk, for /resume. The writer: a
 * log that grows as the conversation goes. Its file is created by the first
 * record; with resume_path it goes on in that file, from resume_end (the end
 * q4_saved_load gave). A write error stops the log, never the agent. */
typedef struct q4_slog q4_slog;
q4_slog    *q4_slog_new(const char *cwd, int n_vocab, const char *resume_path, long long resume_end);
void        q4_slog_close(q4_slog *l);
const char *q4_slog_path(const q4_slog *l);                          /* NULL while there is no file */
void        q4_slog_tokens(q4_slog *l, const int32_t *t, size_t n);  /* tokens that entered the context */
void        q4_slog_image(q4_slog *l, const char *path);             /* an image at this point: the file's bytes */
void        q4_slog_reset(q4_slog *l);                               /* the conversation starts again here */
void        q4_slog_carry(q4_slog *l, const char *text);             /* the summary the next user message carries; "": none */
void        q4_slog_user(q4_slog *l, const char *text);              /* a user message, for the list */

/* A saved conversation as it stands: what followed the last reset. */
typedef struct { size_t at; char name[96]; long offset; size_t len; } q4_saved_image;   /* before token `at`; bytes in the file */
typedef struct {
    int32_t        *tok;        /* owned */
    size_t          n_tok;
    q4_saved_image *img;        /* owned */
    int             n_img;
    char           *carry;      /* owned, or NULL */
    int             turns;      /* user messages in it */
    long long       end;        /* of the file's last whole record */
} q4_saved;
/* load: false, with out empty and a message in err, for a file that is no
 * session, one made with another vocabulary, or a damaged one. */
bool q4_saved_load(const char *path, int n_vocab, q4_saved *out, char *err, size_t err_size);
void q4_saved_free(q4_saved *s);
/* Copies a saved image's bytes from the session file to a new temporary
 * file with the image's extension, its path in tmp (cap bytes), for the
 * decoder; the caller removes it. False when the image has no bytes or a
 * file cannot be read or written. */
bool q4_saved_image_file(const char *session, const q4_saved_image *im, char *tmp, size_t cap);

typedef struct {
    char   path[PATH_MAX];
    time_t mtime;
    long   tokens;              /* of the conversation as it stands */
    int    turns;               /* user messages since it began */
    char   first[304], last[304];   /* the first and the last of them */
} q4_saved_info;
/* The saved conversations of cwd made with this vocabulary, newest first,
 * at most max, without the file skip (the one being written) and without
 * those that hold no conversation. Returns how many are in out. */
int q4_saved_list(const char *cwd, int n_vocab, const char *skip, q4_saved_info *out, int max);

/* -------------------------------------------------------------------- loop */

typedef struct {
    const char *cwd;             /* working directory; NULL: the process's */
    const char *prompt;          /* one task, then exit; NULL: interactive */
    q4_effort   effort;
    q4_sampler_params sp;
    int         n_predict;       /* tokens per reply; INT_MAX: until the reply ends */
    int         max_steps;       /* replies per task; 0: no limit */
    int         agents;          /* Numero massimo di chat, coordinatore compreso. */
    q4_session_params session;   /* Per le sessioni create al primo incarico. */
    bool        yes;             /* approve shell commands and the browser without asking */
    bool        no_web;
    bool        quaerens_only;
    bool        chrome_attach;   /* browse in the user's own Chrome (see qwen4_cdp.c) */
    bool        resume;          /* start from the last saved session of the working directory */
    const char *trace;           /* file that receives the conversation as the model sees it */
    bool        verbose;
    bool        own_screen;      /* the run has the terminal's screen to itself and opens it with the model's line */
    bool        has_vision;      /* a vision projector is available */
    q4_load_image_fn load_image;
    void       *image_user;
} q4_agent_params;

/* Runs the agent until the user leaves (or, with a prompt, until the task ends). */
int q4_agent_run(q4_model *m, q4_session *s, const q4_agent_params *p);

/* The system message: the agent's rules (those of Quaerens when
 * t->quaerens is set), the environment, and the working directory's
 * AGENTS.md when there is one (owned by the caller). */
char *q4_agent_system_prompt(const q4_tools *t, bool web, bool *has_agents_md);
void q4_quaerens_prefix(const q4_vocab *v, q4_effort effort, q4_tokens *p);

/* Drops tokens that must not be sampled during an aside reply (a compaction
 * summary): tool-call and reasoning delimiters are always excluded, and
 * end-of-turn tokens are excluded until `allow_end` is true. Leaves `c`
 * unchanged if every candidate would be dropped. */
void q4_candidates_filter_aside(q4_candidates *c,
                                int32_t tok_call, int32_t tok_call_end,
                                int32_t tok_think, int32_t tok_think_end,
                                int32_t tok_im_end, int32_t tok_eos, int32_t tok_pad,
                                bool allow_end);

/* ============================================================================
 * The browser (qwen4_cdp.c)
 * ============================================================================
 *
 * The agent's web tools drive a Chrome over the DevTools Protocol. The JSON
 * and WebSocket pieces are declared for the unit tests. */

typedef struct {
    /* Chrome's user data directory; NULL: $HOME/.q4/browser, or with
     * attach Chrome's own (~/Library/Application Support/Google/Chrome) */
    const char   *profile_dir;
    bool          attach;        /* use the Chrome that owns profile_dir, never start one */
    bool          approved;      /* start the browser without asking */
    q4_confirm_fn confirm;       /* NULL: refuse to start a browser unless approved */
    void         *confirm_user;
    bool          verbose;       /* log the browser's steps on stderr: connection, tabs, loads */
} q4_web_params;

/* Nothing is started here: the browser is reached at the first search or
 * visit. */
q4_web *q4_web_new(const q4_web_params *p);
/* Closes the agent's tab and the tabs it lost hold of, or the browser when
 * this session started it. */
void    q4_web_free(q4_web *w);
/* Both return Markdown text owned by the caller, or NULL with a message in err. */
char   *q4_web_search(q4_web *w, const char *query, char *err, size_t err_size);
char   *q4_web_visit(q4_web *w, const char *url, bool full, char *err, size_t err_size);

/* The design tools' rendering. render: url (file://, http://, https://) is
 * loaded in the agent's tab with a viewport of width x height CSS pixels at
 * one image pixel per CSS pixel, as if focused and visible (a background
 * tab otherwise runs no frames), reduced motion preferred, the cache off,
 * and waited for until its fonts are loaded. eval: an expression evaluated in the page as it
 * stands (a promise is waited for); its string value, owned. screenshot:
 * the viewport as a PNG file. render_end: the tab back to the window's
 * viewport, for the other web tools. present: the page shown as it is
 * (overrides off), in front in the agent's own Chrome. False or NULL with a
 * message in err. */
bool  q4_web_render(q4_web *w, const char *url, int width, int height, char *err, size_t err_size);
char *q4_web_eval(q4_web *w, const char *expr, int timeout_ms, char *err, size_t err_size);
bool  q4_web_screenshot(q4_web *w, const char *png, char *err, size_t err_size);
void  q4_web_render_end(q4_web *w);
bool  q4_web_present(q4_web *w, const char *url, char *err, size_t err_size);
/* base64 (RFC 4648) from s[0..n) into out (room for 3 * (n / 4) + 3 bytes):
 * the bytes written, or (size_t) -1 for a byte outside the alphabet. */
size_t q4_base64_decode(const char *s, size_t n, unsigned char *out);

/* Pieces of the DevTools client, public for the unit tests. */

/* JSON, as far as the protocol needs it. skip: the first byte after the value
 * at p, NULL if it is malformed. get: the value of key in the object at obj,
 * NULL if absent. string: decodes the string at p (escapes, surrogate pairs)
 * and appends it to out. quote: appends s as a string literal. */
const char *q4_json_skip(const char *p);
const char *q4_json_get(const char *obj, const char *key);
bool        q4_json_string(const char *p, q4_buf *out);
void        q4_json_quote(q4_buf *out, const char *s);

/* A masked client text frame (RFC 6455) holding payload. */
void q4_ws_frame(q4_buf *out, const char *payload, size_t len, const unsigned char mask[4]);
/* The header of the frame at b[0..n): 0 if more bytes are needed, else its
 * size; *fin, *opcode, *masked and the payload length are set. */
size_t q4_ws_header(const unsigned char *b, size_t n, bool *fin, int *opcode, bool *masked, uint64_t *len);
/* Port and browser path from the text of Chrome's DevToolsActivePort file. */
bool q4_web_parse_active_port(const char *text, int *port, char *path, size_t path_size);

#endif
