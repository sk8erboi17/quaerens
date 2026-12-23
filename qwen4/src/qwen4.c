/* qwen4.c - inferenza da GGUF a token. Qwen4 usa GGML, Mistral 5 Nano
 * usa l'API C di DS4 per il lessico, lo stato ibrido e la visione integrata.
 *
 * The parts, in order:
 *
 *   1. Logging and timing.
 *   2. An arena allocator, for the tokenizer's tables.
 *   3. The model: the GGUF shards mapped read-only, the hyperparameters, the
 *      weights bound to zero-copy GPU buffers, the host gathers of the
 *      embedding rows.
 *   4. The n-gram (PLE) table: a page-cache warmer, and the threads that
 *      gather a batch's rows.
 *   5. Tokenizzazione BPE di Qwen4 e Tekken di Mistral 5 Nano.
 *   6. The forward graph: one pass of the model as a ggml graph, op for op
 *      as llama.cpp builds it.
 *   7. Drafts copied from the context: the index of the context, the record
 *      of how often they were right, the rule that decides how many a pass
 *      carries.
 *   8. The session: the caches, graph reuse, the host side of a pass, and the
 *      first layer of the next token run ahead of time.
 *   9. The sampler, over the GPU's top-k candidates.
 *  10. The vision encoder: an image file to the embeddings of its tokens.
 *
 * Exactness comes before speed (AGENTS.md): the logits match llama.cpp's
 * bit for bit, so the graph keeps the reference's arithmetic, and an
 * optimization stays only if the logits do not change (or change within a
 * tolerance recorded, with its reason, in docs/OPTIMIZATIONS.md). That file
 * also has the measurements behind every choice made here. */

/* La sola unità di compilazione di DS4 aggiunge l'accesso alla verifica
 * di una sequenza esterna. Il ramo normale vede esclusivamente l'API
 * pubblica e le due funzioni dichiarate qui. Nessuna copia del motore. */
#ifdef Q4_DS4_COPY_UNIT
#include "ds4.c"
#endif

#if defined(Q4_MISTRAL5) || defined(Q4_DS4_COPY_UNIT)
#include <stdbool.h>
#include <stdint.h>
struct ds4_session;
typedef bool (*q4_copy_check)(void *, const float *, int32_t);
int q4_ds4_copy_init(struct ds4_session *s, int width);
int q4_ds4_copy_verify(struct ds4_session *s, const int32_t *ids, int n, int32_t *top,
                       float *rows, q4_copy_check check, void *user);
#endif

#ifdef Q4_DS4_COPY_UNIT

/* ============================================================================
 * Verifica di proposte esterne nel grafo Metal di Mistral 5 Nano
 * ============================================================================
 *
 * L'API pubblica di DS4 sceglie da sé la proposta MTP. Per le copie dal
 * contesto usiamo lo stesso passaggio causale, con le righe scelte da q4.
 * Posizione, cache e stato GDP restano di proprietà di DS4. */

/* Il grafo ordinario riserva una o due righe per la testa di uscita.
 * Si estendono solo nelle sessioni --copy, prima del primo passaggio.
 * Per i modelli privi di testa MTP si riservano anche le copie GDP. */
int q4_ds4_copy_init(ds4_session *s, int width) {
    if (!s || !s->m5_graph_ready || s->engine->tp.active || width < 2) return 0;
    ds4_m5_gpu_graph *g = &s->m5_graph;
    if ((uint32_t)width > g->cap_tokens) width = (int)g->cap_tokens;
    if (width < 2) return 0;
    if ((uint32_t)width > g->logit_rows_cap) {
        ds4_gpu_tensor *logits = m5_alloc_f32((uint64_t)width * DS4_N_VOCAB);
        ds4_gpu_tensor *top = m5_alloc_i32((uint32_t)width);
        if (!logits || !top) {
            ds4_gpu_tensor_free(logits);
            ds4_gpu_tensor_free(top);
            return 0;
        }
        ds4_gpu_tensor_free(g->logits);
        ds4_gpu_tensor_free(g->argmax_id);
        g->logits = logits;
        g->argmax_id = top;
        g->logit_rows_cap = (uint32_t)width;
    }
    for (uint32_t i = 0; i < g_ds4_m5.n_blocks; ++i) {
        if (!ds4_m5_is_gdp(i)) continue;
        ds4_gpu_tensor *live[] = {g->gdp_state[i], g->gdp_q_hist[i], g->gdp_k_hist[i], g->gdp_v_hist[i]};
        ds4_gpu_tensor **saved[] = {&g->mtp_snap_gdp_state[i], &g->mtp_snap_gdp_q_hist[i],
                                    &g->mtp_snap_gdp_k_hist[i], &g->mtp_snap_gdp_v_hist[i]};
        for (int j = 0; j < 4; ++j) {
            const uint64_t bytes = ds4_gpu_tensor_bytes(live[j]);
            if (!*saved[j]) *saved[j] = ds4_gpu_tensor_alloc(bytes);
            if (!*saved[j] || ds4_gpu_tensor_bytes(*saved[j]) < bytes) return 0;
        }
    }
    return width;
}

/* Le cache di attenzione sono appendibili: arretrare il cursore basta
 * a escludere la coda. Lo stato ricorrente e le tre convoluzioni invece
 * vengono sovrascritti e richiedono un salvataggio prima del blocco. */
static bool q4_ds4_save_gdp(ds4_m5_gpu_graph *g) {
    if (!ds4_gpu_begin_commands()) return false;
    bool ok = true;
    for (uint32_t i = 0; i < g_ds4_m5.n_blocks && ok; ++i) {
        if (!ds4_m5_is_gdp(i)) continue;
        ds4_gpu_tensor *live[] = {g->gdp_state[i], g->gdp_q_hist[i], g->gdp_k_hist[i], g->gdp_v_hist[i]};
        ds4_gpu_tensor *saved[] = {g->mtp_snap_gdp_state[i], g->mtp_snap_gdp_q_hist[i],
                                   g->mtp_snap_gdp_k_hist[i], g->mtp_snap_gdp_v_hist[i]};
        for (int j = 0; j < 4 && ok; ++j)
            ok = ds4_gpu_tensor_copy(saved[j], 0, live[j], 0, ds4_gpu_tensor_bytes(live[j])) != 0;
    }
    return ds4_gpu_end_commands() && ok;
}

/* La riga i verifica il token i+1. Il primo id è già stato estratto.
 * Per due righe DS4 salva lo stato dopo il primo token nel kernel.
 * Per blocchi più lunghi un rifiuto richiede il ripristino iniziale e
 * una sola rivalutazione del prefisso verificato, mai della coda. */
int q4_ds4_copy_verify(ds4_session *s, const int32_t *ids, int n, int32_t *top,
                       float *rows, q4_copy_check check, void *user) {
    ds4_m5_gpu_graph *g = &s->m5_graph;
    ds4_engine *e = s->engine;
    const uint32_t pos = g->pos;
    if (!s->checkpoint_valid || (int)pos != s->checkpoint.len || n < 2 ||
        (uint32_t)n > g->logit_rows_cap || (uint32_t)n > g->ctx_cap - pos ||
        (!top && (!rows || !check))) return -1;
    const bool pair = n == 2 && g->mtp_h;
    if (!pair && !q4_ds4_save_gdp(g)) return -1;
    s->m5_argmax_valid = false;
    s->checkpoint_valid = false;
    if (!m5_graph_forward_tokens_ex(g, &e->model, &e->weights, ids, (uint32_t)n, true, rows, top)) return -1;
    int keep = 1;
    while (keep < n) {
        const int row = keep - 1;
        if (top ? top[row] != ids[keep] : !check(user, rows + (size_t)row * DS4_N_VOCAB, ids[keep])) break;
        ++keep;
    }
    if (keep < n) {
        m5_graph_snap_restore(g);
        if (pair) {
            g->pos = pos + 1;
            g->mtp_h_rows = 1;
        } else {
            g->pos = pos;
            if (!m5_graph_forward_tokens_ex(g, &e->model, &e->weights, ids, (uint32_t)keep, false,
                    rows ? rows + (size_t)(keep-1) * DS4_N_VOCAB : NULL, top ? top + keep-1 : NULL))
                return -1;
        }
    }
    if (top) {
        if ((uint32_t)top[keep-1] >= DS4_N_VOCAB) return -1;
        s->m5_argmax_tok = top[keep-1];
        s->m5_argmax_valid = true;
    } else {
        memcpy(s->logits, rows + (size_t)(keep-1) * DS4_N_VOCAB, DS4_N_VOCAB * sizeof(float));
    }
    for (int i = 0; i < keep; ++i) token_vec_push(&s->checkpoint, ids[i]);
    s->checkpoint_valid = true;
    return keep;
}

#else
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <float.h>
#include <limits.h>
#include <math.h>
#include <pthread.h>
#include <stdarg.h>
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <time.h>
#include <unistd.h>
#ifdef __APPLE__
#include <dlfcn.h>
#include <mach/mach.h>
#include <pthread/qos.h>
#include <sys/sysctl.h>
#endif

#include "qwen4.h"
#ifdef Q4_MISTRAL5
#include "ds4.h"
#include "ds4_image.h"
#include "third_party/iris/png.h"
#endif
#include "ggml-cpu.h"
#include "stb_image.h"

/* ============================================================================
 * Logging and timing
 * ========================================================================== */

/* One line on stderr: the message, then a newline (fmt needs none). */
void q4_log(const char *fmt, ...) {
    va_list ap;
    va_start(ap, fmt);
    vfprintf(stderr, fmt, ap);
    va_end(ap);
    fputc('\n', stderr);
}

/* "q4: fatal: " and the message on stderr, then exit(1). For what the
 * engine cannot recover from: no memory, a model file it cannot use, a
 * backend that fails to start. Never returns. */
void q4_die(const char *fmt, ...) {
    va_list ap;
    va_start(ap, fmt);
    fputs("q4: fatal: ", stderr);
    vfprintf(stderr, fmt, ap);
    va_end(ap);
    fputc('\n', stderr);
    exit(1);
}

/* I nomi passati a mkstemp e mkdtemp devono essere completi. Una
 * directory relativa cambierebbe significato nel processo figlio. */
bool q4_temp_pattern(char *out, size_t capacity, const char *leaf) {
    const char *tmp = getenv("TMPDIR");
    if (!tmp || !*tmp) tmp = P_tmpdir;
    if (*tmp != '/' || !*leaf || strchr(leaf, '/')) return false;
    int n = snprintf(out, capacity, "%s%s%s", tmp, tmp[strlen(tmp)-1] == '/' ? "" : "/", leaf);
    return n >= 0 && (size_t)n < capacity;
}

/* Milliseconds on the monotonic clock. Its origin is arbitrary: only the
 * difference of two readings means something. */
double q4_now_ms(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (double) ts.tv_sec * 1e3 + (double) ts.tv_nsec * 1e-6;
}

/* The bytes of physical memory the process holds now: what ps calls RSS.
 * The weights are pages of a mapped file, so they are counted here and not
 * in the figure Activity Monitor shows as Memory, which leaves out what the
 * system can read back from a file: 2.5 GiB against 25.2 GiB for
 * Qwen4-35B-A3B-Q4_K-Routed-BF16.gguf (macOS 26.5, 2026-12-09). 0 where
 * the figure is not read: anything but macOS, or a refusal of the kernel. */
uint64_t q4_resident_memory(void) {
#ifdef __APPLE__
    struct mach_task_basic_info info;
    mach_msg_type_number_t n = MACH_TASK_BASIC_INFO_COUNT;
    if (task_info(mach_task_self(), MACH_TASK_BASIC_INFO, (task_info_t) &info, &n) != KERN_SUCCESS) return 0;
    return info.resident_size;
#else
    return 0;
#endif
}

/* Conserva la stessa capacità che avrebbero raggiunto gli inserimenti
 * uno alla volta. Un blocco letto da uno snapshot richiede una sola
 * riallocazione; la crescita si arresta al massimo conteggio rappresentabile. */
static void tokens_grow(q4_tokens *t, int need) {
    int cap = t->cap ? t->cap : 256;
    while (cap < need) cap = cap > INT_MAX / 2 ? INT_MAX : cap * 2;
    if ((size_t) cap > SIZE_MAX / sizeof *t->data) q4_die("token vector too large");
    int32_t *data = realloc(t->data, (size_t) cap * sizeof *data);
    if (!data) q4_die("out of memory");
    t->data = data;
    t->cap = cap;
}

void q4_tokens_push(q4_tokens *t, int32_t tok) {
    if (t->n == t->cap) {
        if (t->n == INT_MAX) q4_die("token vector too large");
        tokens_grow(t, t->n + 1);
    }
    t->data[t->n++] = tok;
}

void q4_tokens_free(q4_tokens *t) {
    free(t->data);
    t->data = NULL;
    t->n = t->cap = 0;
}

/* ============================================================================
 * Arena allocator
 * ============================================================================
 *
 * Following T. Mailund, "Pointers in C Programming" (memory management
 * chapters): instead of many malloc/free pairs with separate ownership, the
 * tokenizer tables and other load-time objects are carved out of a few large
 * blocks that are released together. Allocation is a pointer bump rounded to
 * the requested alignment (a power of two, see q4_round_up), so there is no
 * per-object header and no fragmentation. */

typedef struct q4_arena_block {
    struct q4_arena_block *next;
    size_t size;
    size_t used;
    unsigned char data[];   /* flexible array member */
} q4_arena_block;

typedef struct {
    q4_arena_block *head;
    size_t block_size;
    size_t total;
} q4_arena;

/* Offset of the first address >= data + used aligned to align (absolute
 * address alignment: malloc only guarantees 16 bytes). */
static inline size_t q4_arena_offset(const q4_arena_block *b, size_t used, size_t align) {
    const uintptr_t p = (uintptr_t) (b->data + used);
    return used + (size_t) (q4_round_up(p, align) - p);
}

static inline void q4_arena_init(q4_arena *a, size_t block_size) {
    a->head = NULL;
    a->block_size = block_size;
    a->total = 0;
}

/* size bytes aligned to align (a power of two), not zeroed. Only the newest
 * block is tried; when they do not fit there, a new block of
 * max(block_size, size + align) bytes goes in front, and what was left in
 * the old one is never used. NULL when malloc fails. */
static inline void *q4_arena_alloc(q4_arena *a, size_t size, size_t align) {
    q4_arena_block *b = a->head;
    if (b) {
        const size_t off = q4_arena_offset(b, b->used, align);
        if (off + size <= b->size) {
            b->used = off + size;
            return b->data + off;
        }
    }
    const size_t need = size + align;
    const size_t cap  = need > a->block_size ? need : a->block_size;
    b = malloc(sizeof *b + cap);
    if (!b) return NULL;
    b->next = a->head;
    b->size = cap;
    b->used = 0;
    a->head = b;
    a->total += cap;
    const size_t off = q4_arena_offset(b, 0, align);
    b->used = off + size;
    return b->data + off;
}

static inline void *q4_arena_zalloc(q4_arena *a, size_t size, size_t align) {
    void *p = q4_arena_alloc(a, size, align);
    if (p) memset(p, 0, size);
    return p;
}

static inline char *q4_arena_strndup(q4_arena *a, const char *s, size_t n) {
    char *p = q4_arena_alloc(a, n + 1, 1);
    if (p) { memcpy(p, s, n); p[n] = '\0'; }
    return p;
}

static inline void q4_arena_free(q4_arena *a) {
    q4_arena_block *b = a->head;
    while (b) {
        q4_arena_block *n = b->next;
        free(b);
        b = n;
    }
    a->head = NULL;
    a->total = 0;
}

/* ============================================================================
 * The model: GGUF shards, hyperparameters and weight binding
 * ============================================================================
 *
 * The shards are mapped read-only and the GPU sees the weights through a
 * zero-copy Metal buffer over the same pages (unified memory), so loading is
 * a handful of mmap calls. The token embedding and the n-gram table (11.5 GB
 * at 4 bits, 41 GB in BF16) are only read on the host: a token needs one
 * embedding row and sixteen n-gram rows, so copying the tables to the GPU
 * would only waste memory (ds4 research m349, "embedding table on the
 * host"). The table has a shard of its own in the split files; in a file
 * that is not split it lies beside the weights, and the GPU's buffers stop
 * short of it (q4_shard_bind). */

/* ------------------------------------------------------------ gguf helpers */

static int64_t key_or_die(const struct gguf_context *g, const char *key) {
    const int64_t k = gguf_find_key(g, key);
    if (k < 0) q4_die("missing GGUF key %s", key);
    return k;
}

/* An integer key as uint32, whichever integer type the writer chose (u32,
 * i32 or u64); dies when the key is missing or has another type. */
static uint32_t get_u32(const struct gguf_context *g, const char *key) {
    const int64_t k = key_or_die(g, key);
    switch (gguf_get_kv_type(g, k)) {
        case GGUF_TYPE_UINT32: return gguf_get_val_u32(g, k);
        case GGUF_TYPE_INT32:  return (uint32_t) gguf_get_val_i32(g, k);
        case GGUF_TYPE_UINT64: return (uint32_t) gguf_get_val_u64(g, k);
        default: q4_die("GGUF key %s has an unexpected type", key);
    }
}

static uint32_t get_u32_or(const struct gguf_context *g, const char *key, uint32_t def) {
    return gguf_find_key(g, key) < 0 ? def : get_u32(g, key);
}

static float get_f32(const struct gguf_context *g, const char *key) {
    return gguf_get_val_f32(g, key_or_die(g, key));
}

/* Copy an integer/bool array into out (as uint64), returns its length. */
static size_t get_arr_u64(const struct gguf_context *g, const char *key, uint64_t *out, size_t cap) {
    const int64_t k = key_or_die(g, key);
    if (gguf_get_kv_type(g, k) != GGUF_TYPE_ARRAY) q4_die("GGUF key %s is not an array", key);
    const size_t n = gguf_get_arr_n(g, k);
    if (n > cap) q4_die("GGUF array %s has %zu entries, at most %zu supported", key, n, cap);
    const void *d = gguf_get_arr_data(g, k);
    const enum gguf_type t = gguf_get_arr_type(g, k);
    for (size_t i = 0; i < n; i++) {
        switch (t) {
            case GGUF_TYPE_BOOL:
            case GGUF_TYPE_UINT8:  out[i] = ((const uint8_t  *) d)[i]; break;
            case GGUF_TYPE_INT32:  out[i] = (uint64_t) (int64_t) ((const int32_t *) d)[i]; break;
            case GGUF_TYPE_UINT32: out[i] = ((const uint32_t *) d)[i]; break;
            case GGUF_TYPE_INT64:
            case GGUF_TYPE_UINT64: out[i] = ((const uint64_t *) d)[i]; break;
            default: q4_die("GGUF array %s has an unsupported element type", key);
        }
    }
    return n;
}

/* ------------------------------------------------------------------ shards */

/* Parse the GGUF header (tensor descriptors without data, in s->meta), then
 * map the whole file read-only and shared, so the mapping's pages are the
 * page cache's and reading a weight copies nothing. Dies on any error, so
 * there is never a half-open shard to clean up. */
void q4_shard_open(q4_shard *s, const char *path) {
    struct ggml_context *meta = NULL;
    struct gguf_init_params gp = { .no_alloc = true, .ctx = &meta };
    s->gguf = gguf_init_from_file(path, gp);
    if (!s->gguf) q4_die("cannot parse GGUF %s", path);
    s->meta = meta;
    s->path = strdup(path);
    s->data_offset = gguf_get_data_offset(s->gguf);

    s->fd = open(path, O_RDONLY);
    if (s->fd < 0) q4_die("open %s: %s", path, strerror(errno));
    struct stat st;
    if (fstat(s->fd, &st) != 0) q4_die("stat %s: %s", path, strerror(errno));
    const size_t page = (size_t) sysconf(_SC_PAGESIZE);
    s->map_size = (size_t) q4_round_up((uint64_t) st.st_size, page);
    s->map = mmap(NULL, s->map_size, PROT_READ, MAP_SHARED, s->fd, 0);
    if (s->map == MAP_FAILED) q4_die("mmap %s: %s", path, strerror(errno));

    /* every tensor must lie inside the file */
    const int64_t n = gguf_get_n_tensors(s->gguf);
    for (int64_t i = 0; i < n; i++) {
        const char *name = gguf_get_tensor_name(s->gguf, i);
        const struct ggml_tensor *t = ggml_get_tensor(meta, name);
        const uint64_t end = s->data_offset + gguf_get_tensor_offset(s->gguf, i) + ggml_nbytes(t);
        if (end > (uint64_t) st.st_size) q4_die("%s: tensor %s extends past the end of the file", path, name);
    }
}

/* Unmap and release what q4_shard_open made. The shard is left zeroed, so
 * closing it again does nothing. A buffer made over the map (q4_shard_bind)
 * must not be used after it. */
void q4_shard_close(q4_shard *s) {
    if (s->map && s->map != MAP_FAILED) munmap(s->map, s->map_size);
    if (s->fd > 0) close(s->fd);
    if (s->gguf) gguf_free(s->gguf);
    if (s->meta) ggml_free(s->meta);
    free((void *) s->path);
    memset(s, 0, sizeof *s);
}

/* The address of a tensor's bytes in the mapping. name must be a tensor of
 * this shard: it is not checked. */
void *q4_shard_tensor_addr(const q4_shard *s, const char *name) {
    const int64_t i = gguf_find_tensor(s->gguf, name);
    return s->map + s->data_offset + gguf_get_tensor_offset(s->gguf, i);
}

/* "...-00001-of-00002.gguf" -> the path of shard k (1-based). Owned by the
 * caller; NULL when first does not have that form. */
static char *shard_path(const char *first, int k) {
    char *p = strdup(first);
    char *at = strstr(p, "-00001-of-");
    if (!at) { free(p); return NULL; }
    char num[6];
    snprintf(num, sizeof num, "%05d", k);
    memcpy(at + 1, num, 5);
    return p;
}

/* The tensor called name in any shard, NULL if none; *shard_out, when the
 * pointer is not NULL, gets the shard's index. */
static struct ggml_tensor *find_tensor(q4_model *m, const char *name, int *shard_out) {
    for (int i = 0; i < m->n_shard; i++) {
        struct ggml_tensor *t = ggml_get_tensor(m->shard[i].meta, name);
        if (t) { if (shard_out) *shard_out = i; return t; }
    }
    return NULL;
}

/* req and opt: the tensor whose name is fmt formatted with the layer index
 * il (names without %d ignore it). req dies when it is missing, opt returns
 * NULL. */
static struct ggml_tensor *req(q4_model *m, const char *fmt, int il) {
    char name[128];
    snprintf(name, sizeof name, fmt, il);
    struct ggml_tensor *t = find_tensor(m, name, NULL);
    if (!t) q4_die("missing tensor %s", name);
    return t;
}

static struct ggml_tensor *opt(q4_model *m, const char *fmt, int il) {
    char name[128];
    snprintf(name, sizeof name, fmt, il);
    return find_tensor(m, name, NULL);
}

/* ---------------------------------------------------------- hyperparameters */

/* Read the hyperparameters of a qwen4exp GGUF into hp and check what the
 * engine relies on: at most Q4_MAX_LAYERS layers, one QSA compress ratio for
 * every attention layer (at least 2, dividing the indexer budget), a PLE
 * shape within Q4_MAX_NGRAM and Q4_MAX_PLE, on a DeltaNet layer. The MTP
 * block counts in n_layer_all only: is_recr is false for it (it is an
 * attention block) and only a session that decodes speculatively runs it.
 * Dies on a missing key or a value the engine cannot handle. */
static void load_hparams(q4_hparams *hp, const struct gguf_context *g) {
    const int64_t ka = key_or_die(g, "general.architecture");
    if (strcmp(gguf_get_val_str(g, ka), "qwen4exp") != 0) {
        q4_die("unsupported architecture %s (expected qwen4exp or mistral5 Nano)", gguf_get_val_str(g, ka));
    }
#define K(s) "qwen4exp." s
    hp->n_layer_all   = get_u32(g, K("block_count"));
    const uint32_t nn = get_u32_or(g, K("nextn_predict_layers"), 0);
    hp->n_layer       = hp->n_layer_all - nn;
    hp->n_embd        = get_u32(g, K("embedding_length"));
    hp->n_ctx_train   = get_u32(g, K("context_length"));
    hp->n_head        = get_u32(g, K("attention.head_count"));
    hp->n_head_kv     = get_u32(g, K("attention.head_count_kv"));
    hp->head_dim      = get_u32(g, K("attention.key_length"));
    hp->n_rot         = get_u32(g, K("rope.dimension_count"));
    hp->rope_base     = get_f32(g, K("rope.freq_base"));
    hp->rms_eps       = get_f32(g, K("attention.layer_norm_rms_epsilon"));
    hp->ssm_conv      = get_u32(g, K("ssm.conv_kernel"));
    hp->ssm_state     = get_u32(g, K("ssm.state_size"));
    hp->ssm_k_heads   = get_u32(g, K("ssm.group_count"));
    hp->ssm_v_heads   = get_u32(g, K("ssm.time_step_rank"));
    hp->ssm_inner     = get_u32(g, K("ssm.inner_size"));
    hp->n_expert      = get_u32(g, K("expert_count"));
    hp->n_expert_used = get_u32(g, K("expert_used_count"));
    hp->n_ff_exp      = get_u32(g, K("expert_feed_forward_length"));
    hp->n_ff_shexp    = get_u32(g, K("expert_shared_feed_forward_length"));
    hp->hc            = get_u32(g, K("hyper_connection.count"));
    hp->hc_lowrank    = get_u32(g, K("hyper_connection.low_rank"));
    hp->idx_heads     = get_u32(g, K("attention.indexer.head_count"));
    hp->idx_dim       = get_u32(g, K("attention.indexer.key_length"));
    hp->idx_top_k     = get_u32(g, K("attention.indexer.top_k"));

    if (hp->n_layer_all > Q4_MAX_LAYERS) q4_die("too many layers: %u", hp->n_layer_all);

    uint64_t a[Q4_MAX_LAYERS];
    size_t n = get_arr_u64(g, K("rope.dimension_sections"), a, 4);
    for (size_t i = 0; i < 4; i++) hp->rope_sections[i] = i < n ? (int32_t) a[i] : 0;

    n = get_arr_u64(g, K("attention.recurrent_layers"), a, Q4_MAX_LAYERS);
    for (uint32_t i = 0; i < hp->n_layer_all; i++) hp->is_recr[i] = i < n && a[i] != 0 && i < hp->n_layer;

    n = get_arr_u64(g, K("attention.compress_ratios"), a, Q4_MAX_LAYERS);
    hp->kpool = 0;
    for (size_t i = 0; i < n; i++) {
        if (a[i] == 0) continue;
        if (hp->kpool && hp->kpool != a[i]) q4_die("QSA layers with different compress ratios");
        hp->kpool = (uint32_t) a[i];
    }
    if (hp->kpool < 2 || hp->idx_top_k % hp->kpool) q4_die("bad QSA compress ratio %u", hp->kpool);

    /* PLE */
    hp->ple_layer = -1;
    if (gguf_find_key(g, K("ple.layers")) >= 0) {
        n = get_arr_u64(g, K("ple.layers"), a, 1);
        if (n == 1) hp->ple_layer = (int32_t) a[0];
        hp->ple_ngram           = get_u32(g, K("ple.ngram_size"));
        hp->ple_heads_per_ngram = get_u32(g, K("ple.heads_per_ngram"));
        hp->ple_conv            = get_u32(g, K("ple.conv_kernel"));
        hp->ple_eos             = (int32_t) get_u32(g, K("ple.eos_token_id"));
        /* optional: files written before the key hash image cells as EOS */
        hp->ple_img_tok         = (int32_t) get_u32_or(g, K("ple.image_token_id"), 0);
        if (hp->ple_img_tok == 0) hp->ple_img_tok = hp->ple_eos;
        hp->ple_head_dim        = get_u32(g, K("embedding_length_per_layer_input"));
        hp->ple_n_heads         = (hp->ple_ngram - 1) * hp->ple_heads_per_ngram;
        if (hp->ple_ngram < 2 || hp->ple_ngram > Q4_MAX_NGRAM || hp->ple_n_heads > Q4_MAX_PLE) {
            q4_die("unsupported PLE shape: ngram %u, heads %u", hp->ple_ngram, hp->ple_n_heads);
        }
        if (get_arr_u64(g, K("ple.layer_multipliers"), hp->ple_mult, Q4_MAX_NGRAM) < hp->ple_ngram) {
            q4_die("short ple.layer_multipliers");
        }
        uint64_t vocab[Q4_MAX_PLE];
        if (get_arr_u64(g, K("ple.head_offsets"), hp->ple_offset, Q4_MAX_PLE) < hp->ple_n_heads ||
            get_arr_u64(g, K("ple.head_vocab_sizes"), vocab, Q4_MAX_PLE) < hp->ple_n_heads) {
            q4_die("short PLE head tables");
        }
        /* the n-gram hash reduces modulo each head's vocabulary size
         * (ple_rows_at): divisions by invariant integers, prepared once */
        for (uint32_t h = 0; h < hp->ple_n_heads; h++) {
            if (vocab[h] == 0) q4_die("PLE head %u has an empty vocabulary", h);
            hp->ple_div[h] = q4_divu64_make(vocab[h]);
        }
        if (hp->ple_layer >= 0 && !hp->is_recr[hp->ple_layer]) q4_die("PLE layer is not a DeltaNet layer");
    }
#undef K

    const int64_t ke = gguf_find_key(g, "tokenizer.ggml.eos_token_id");
    const int64_t kp = gguf_find_key(g, "tokenizer.ggml.padding_token_id");
    hp->tok_eos = ke >= 0 ? (int32_t) gguf_get_val_u32(g, ke) : -1;
    hp->tok_pad = kp >= 0 ? (int32_t) gguf_get_val_u32(g, kp) : -1;
    const int64_t kt = key_or_die(g, "tokenizer.ggml.tokens");
    hp->n_vocab = (uint32_t) gguf_get_arr_n(g, kt);
}

/* ------------------------------------------------------------------ weights */

/* The weights of block il, a trunk layer or the MTP block, into
 * m->layer[il]: the mixers, the DeltaNet or attention weights by the
 * block's kind, the n-gram weights on the PLE layer, and the MoE. Dies on
 * a missing tensor; only the shared expert's four are optional. */
static void bind_block(q4_model *m, uint32_t il) {
    const q4_hparams *hp = &m->hp;
    q4_layer *l = &m->layer[il];
    const int i = (int) il;
    l->hc_attn_norm        = req(m, "blk.%d.hc_attn_norm.weight", i);
    l->hc_attn_down_inject = req(m, "blk.%d.hc_attn_down_inject.weight", i);
    l->hc_attn_up          = req(m, "blk.%d.hc_attn_up.weight", i);
    l->hc_ffn_norm         = req(m, "blk.%d.hc_ffn_norm.weight", i);
    l->hc_ffn_down_inject  = req(m, "blk.%d.hc_ffn_down_inject.weight", i);
    l->hc_ffn_up           = req(m, "blk.%d.hc_ffn_up.weight", i);

    if (hp->is_recr[il]) {
        l->qkv_gate   = req(m, "blk.%d.attn_qkv_gate.weight", i);
        l->beta_alpha = req(m, "blk.%d.ssm_beta_alpha.weight", i);
        l->ssm_conv1d = req(m, "blk.%d.ssm_conv1d.weight", i);
        l->ssm_dt     = req(m, "blk.%d.ssm_dt.bias", i);
        l->ssm_a      = req(m, "blk.%d.ssm_a", i);
        l->ssm_norm   = req(m, "blk.%d.ssm_norm.weight", i);
        l->ssm_out    = req(m, "blk.%d.ssm_out.weight", i);
    } else {
        l->wq         = req(m, "blk.%d.attn_q.weight", i);
        l->wk         = req(m, "blk.%d.attn_k.weight", i);
        l->wv         = req(m, "blk.%d.attn_v.weight", i);
        l->wo         = req(m, "blk.%d.attn_output.weight", i);
        l->q_norm     = req(m, "blk.%d.attn_q_norm.weight", i);
        l->k_norm     = req(m, "blk.%d.attn_k_norm.weight", i);
        l->idx_q      = req(m, "blk.%d.indexer.q_proj.weight", i);
        l->idx_k      = req(m, "blk.%d.indexer.k_proj.weight", i);
        l->idx_q_norm = req(m, "blk.%d.indexer.q_norm.weight", i);
        l->idx_k_norm = req(m, "blk.%d.indexer.k_norm.weight", i);
    }
    if ((int32_t) il == hp->ple_layer) {
        l->ple_key        = req(m, "blk.%d.ple_key.weight", i);
        l->ple_value      = req(m, "blk.%d.ple_value.weight", i);
        l->ple_norm_key   = req(m, "blk.%d.ple_norm_key.weight", i);
        l->ple_norm_query = req(m, "blk.%d.ple_norm_query.weight", i);
        l->ple_norm_conv  = req(m, "blk.%d.ple_norm_conv.weight", i);
        l->ple_conv1d     = req(m, "blk.%d.ple_conv1d.weight", i);
    }
    l->gate_inp       = req(m, "blk.%d.ffn_gate_inp.weight", i);
    l->gate_exps      = req(m, "blk.%d.ffn_gate_exps.weight", i);
    l->up_exps        = req(m, "blk.%d.ffn_up_exps.weight", i);
    l->down_exps      = req(m, "blk.%d.ffn_down_exps.weight", i);
    l->gate_inp_shexp = opt(m, "blk.%d.ffn_gate_inp_shexp.weight", i);
    l->gate_shexp     = opt(m, "blk.%d.ffn_gate_shexp.weight", i);
    l->up_shexp       = opt(m, "blk.%d.ffn_up_shexp.weight", i);
    l->down_shexp     = opt(m, "blk.%d.ffn_down_shexp.weight", i);

}

/* Find every weight the graph reads, by its llama.cpp name, and keep the
 * descriptors in m: the head, the trunk layers, and the MTP block when the
 * file ships one (a single block after the trunk, told by its input
 * projection). Dies on a missing tensor. */
static void bind_layers(q4_model *m) {
    const q4_hparams *hp = &m->hp;
    m->tok_embd     = req(m, "token_embd.weight", 0);
    m->output       = req(m, "output.weight", 0);
    m->hc_head_norm = req(m, "output_hc_norm.weight", 0);
    m->hc_head_down = req(m, "output_hc_down.weight", 0);
    m->hc_head_up   = req(m, "output_hc_up.weight", 0);
    if (hp->ple_layer >= 0) m->ple_table = req(m, "per_layer_token_embd.weight", 0);

    for (uint32_t il = 0; il < hp->n_layer; il++) bind_block(m, il);

    const int i = (int) hp->n_layer;
    m->has_mtp = hp->n_layer_all == hp->n_layer + 1 && opt(m, "blk.%d.nextn.eh_proj.weight", i) != NULL;
    if (m->has_mtp) {
        bind_block(m, hp->n_layer);
        m->mtp_eh_proj   = req(m, "blk.%d.nextn.eh_proj.weight", i);
        m->mtp_enorm     = req(m, "blk.%d.nextn.enorm.weight", i);
        m->mtp_hnorm     = req(m, "blk.%d.nextn.hnorm.weight", i);
        m->mtp_head_norm = req(m, "blk.%d.nextn.hc_head_norm.weight", i);
        m->mtp_head_down = req(m, "blk.%d.nextn.hc_head_down.weight", i);
        m->mtp_head_up   = req(m, "blk.%d.nextn.hc_head_up.weight", i);
    }
}

/* Point every tensor of a shard at its bytes in the map and wrap what the GPU
 * reads in zero-copy backend buffers (out, owned by the caller). host_only
 * names a tensor that stays on the host, the n-gram table (NULL: none): it
 * only gets its address, and the rest of the data section is bound in the
 * two runs around it, out[0] the bytes before and out[1] the bytes after,
 * NULL for a run without tensors. So no GPU buffer covers the table, where
 * one buffer over the whole section would ask Metal to keep the table
 * resident as well: in a file that holds it beside the weights (antirez's
 * Qwen4-35B-A3B-Q4_K-Routed-BF16.gguf: a 38 GiB table after 23 GiB of
 * weights) that was 122 GiB of views, because a mapping larger than Metal's
 * buffer limit is split into views that overlap by the largest tensor, and
 * the first command buffer failed for lack of memory. */
void q4_shard_bind(const q4_model *m, q4_shard *s, const char *host_only, ggml_backend_buffer_t out[Q4_SHARD_BUFS]) {
    const int64_t n = gguf_get_n_tensors(s->gguf);
    const size_t page = (size_t) sysconf(_SC_PAGESIZE);
    uint8_t *const data = s->map + s->data_offset, *const end = s->map + s->map_size;

    /* the runs: [data, cut[0]) and [cut[1], end) */
    uint8_t *cut[2] = { end, end };
    struct ggml_tensor *ho = host_only ? ggml_get_tensor(s->meta, host_only) : NULL;
    if (ho) {
        ho->data = q4_shard_tensor_addr(s, host_only);
        cut[0] = ho->data;
        cut[1] = cut[0] + ggml_nbytes(ho);
    }

    for (int r = 0; r < Q4_SHARD_BUFS; r++) {
        uint8_t *const lo = r == 0 ? data : cut[1], *const hi = r == 0 ? cut[0] : end;
        out[r] = NULL;
        /* the run's tensors and the largest of them: Metal splits a mapping
         * larger than its buffer limit into views that overlap by that
         * much, so every tensor lies whole in one */
        size_t max_t = 0;
        int in_run = 0;
        for (int64_t i = 0; i < n; i++) {
            const char *name = gguf_get_tensor_name(s->gguf, i);
            const struct ggml_tensor *t = ggml_get_tensor(s->meta, name);
            const uint8_t *at = q4_shard_tensor_addr(s, name);
            if (t == ho || at < lo || at >= hi) continue;
            in_run++;
            if (ggml_nbytes(t) > max_t) max_t = ggml_nbytes(t);
        }
        if (in_run == 0) continue;

        const size_t size = (size_t) (hi - lo);
        ggml_backend_buffer_t buf = m->gpu_dev ? ggml_backend_dev_buffer_from_host_ptr(m->gpu_dev, lo, size, max_t)
                                               : ggml_backend_cpu_buffer_from_ptr(lo, size);
        if (!buf) q4_die("cannot create a weight buffer over %s", s->path);
        ggml_backend_buffer_set_usage(buf, GGML_BACKEND_BUFFER_USAGE_WEIGHTS);
        for (int64_t i = 0; i < n; i++) {
            const char *name = gguf_get_tensor_name(s->gguf, i);
            struct ggml_tensor *t = ggml_get_tensor(s->meta, name);
            uint8_t *at = q4_shard_tensor_addr(s, name);
            if (t == ho || at < lo || at >= hi) continue;
            if (ggml_backend_tensor_alloc(buf, t, at) != GGML_STATUS_SUCCESS) q4_die("cannot bind tensor %s", name);
        }
        /* the kernel may start reading the weights in before the first pass */
        uint8_t *const lo_page = lo - (size_t) (lo - s->map) % page;
        madvise(lo_page, (size_t) (hi - lo_page), MADV_WILLNEED);
        out[r] = buf;
    }

    /* the table's rows are read at random: no read-ahead past each one (the
     * whole pages inside it, so that the advice does not reach a weight) */
    if (ho) {
        const size_t first = q4_round_up((uint64_t) (cut[0] - s->map), page);
        const size_t last = (size_t) (cut[1] - s->map) / page * page;
        if (last > first) madvise(s->map + first, last - first, MADV_RANDOM);
    }
}

/* ggml_ssm_conv has no dilation, so the PLE convolution (kernel K, dilation D)
 * runs as a dense kernel of length (K-1)*D+1 with zeros between the taps:
 * out[c,t] = sum_k w[k,c] x[c, t + k*D] over the padded history. */
static void fill_ple_conv_kernel(q4_model *m) {
    const q4_hparams *hp = &m->hp;
    const struct ggml_tensor *w = m->layer[hp->ple_layer].ple_conv1d;
    const int64_t K  = hp->ple_conv;
    const int64_t D  = hp->ple_ngram;
    const int64_t C  = (int64_t) hp->hc * hp->n_embd;
    const int64_t KD = (K - 1) * D + 1;

    float *wd = calloc((size_t) (KD * C), sizeof *wd);
    float *ws = malloc((size_t) (K * C) * sizeof *ws);
    if (!wd || !ws) q4_die("out of memory");
    const struct ggml_type_traits *tt = ggml_get_type_traits(w->type);
    if (w->type == GGML_TYPE_F32) memcpy(ws, w->data, (size_t) (K * C) * sizeof *ws);
    else tt->to_float(w->data, ws, K * C);
    for (int64_t c = 0; c < C; c++) {
        for (int64_t k = 0; k < K; k++) wd[c * KD + k * D] = ws[c * K + k];
    }
    ggml_backend_tensor_set(m->ple_conv_dil, wd, 0, ggml_nbytes(m->ple_conv_dil));
    free(wd);
    free(ws);
}

/* w * 2^-e is exact for every finite F32 w that stays normal, which holds for
 * norm weights: the scaled copy lets a decode step drop the 1/hc scale of the
 * mixer (see build_hc_mix). Returns false, and the caller keeps the plain
 * path, if any element would lose a bit. */
static bool fill_scaled_norm(struct ggml_tensor *dst, const struct ggml_tensor *w, float s) {
    const int64_t n = ggml_nelements(w);
    float *v = malloc((size_t) n * sizeof *v);
    if (!v) q4_die("out of memory");
    memcpy(v, w->data, (size_t) n * sizeof *v);
    bool exact = true;
    for (int64_t i = 0; i < n && exact; i++) {
        const float y = v[i] * s;
        exact = isfinite(y) && (y == 0.0f ? v[i] == 0.0f : fabsf(y) >= FLT_MIN) && y / s == v[i];
        v[i] = y;
    }
    if (exact) ggml_backend_tensor_set(dst, v, 0, ggml_nbytes(dst));
    free(v);
    return exact;
}

/* Weights derived at load, in one small device buffer:
 * - the dilated PLE convolution kernel;
 * - the hyper-connection mixer norms times 1/hc, when hc is a power of two. */
static void build_derived_weights(q4_model *m) {
    const q4_hparams *hp = &m->hp;
    const bool ple = hp->ple_layer >= 0;
    /* the scaled norms need hc a power of two (1/hc exact) and F32, contiguous
     * norms: fill_scaled_norm reads them as an array of floats */
    bool hc_s = hp->hc > 0 && (hp->hc & (hp->hc - 1)) == 0;
    for (uint32_t i = 0; i < hp->n_layer && hc_s; i++) {
        const q4_layer *l = &m->layer[i];
        hc_s = l->hc_attn_norm->type == GGML_TYPE_F32 && l->hc_ffn_norm->type == GGML_TYPE_F32 &&
               ggml_is_contiguous(l->hc_attn_norm) && ggml_is_contiguous(l->hc_ffn_norm);
    }
    if (!ple && !hc_s) return;

    /* the descriptors, then one buffer for all, then the values */
    struct ggml_init_params ip = { .mem_size = (2 + 2 * (size_t) hp->n_layer) * ggml_tensor_overhead(), .no_alloc = true };
    m->aux_ctx = ggml_init(ip);
    if (ple) {
        const struct ggml_tensor *w = m->layer[hp->ple_layer].ple_conv1d;
        const int64_t K = hp->ple_conv, C = (int64_t) hp->hc * hp->n_embd;
        if (w->ne[0] != K || ggml_nelements(w) != K * C) q4_die("unexpected ple_conv1d shape");
        m->ple_conv_dil = ggml_new_tensor_2d(m->aux_ctx, GGML_TYPE_F32, (K - 1) * hp->ple_ngram + 1, C);
        ggml_set_name(m->ple_conv_dil, "ple_conv_dilated");
    }
    if (hc_s) {
        for (uint32_t i = 0; i < hp->n_layer; i++) {
            q4_layer *l = &m->layer[i];
            l->hc_attn_norm_s = ggml_dup_tensor(m->aux_ctx, l->hc_attn_norm);
            l->hc_ffn_norm_s  = ggml_dup_tensor(m->aux_ctx, l->hc_ffn_norm);
            ggml_format_name(l->hc_attn_norm_s, "blk.%u.hc_attn_norm_scaled", i);
            ggml_format_name(l->hc_ffn_norm_s,  "blk.%u.hc_ffn_norm_scaled", i);
        }
    }
    m->aux_buf = ggml_backend_alloc_ctx_tensors(m->aux_ctx, m->gpu ? m->gpu : m->cpu);
    if (!m->aux_buf) q4_die("cannot allocate derived weights");

    if (ple) fill_ple_conv_kernel(m);
    if (hc_s) {
        const float s = 1.0f / (float) hp->hc;
        bool exact = true;
        for (uint32_t i = 0; i < hp->n_layer && exact; i++) {
            q4_layer *l = &m->layer[i];
            exact = fill_scaled_norm(l->hc_attn_norm_s, l->hc_attn_norm, s) &&
                    fill_scaled_norm(l->hc_ffn_norm_s,  l->hc_ffn_norm,  s);
        }
        if (!exact) {
            for (uint32_t i = 0; i < hp->n_layer; i++) m->layer[i].hc_attn_norm_s = m->layer[i].hc_ffn_norm_s = NULL;
        }
    }
}

/* --------------------------------------------------------------- host rows */

/* Token tok's embedding row, n_embd floats in out, converted from the
 * mapped file by GGML's to_float for the table's type (CPU code). Dies when
 * tok is out of range. */
void q4_embed_token(const q4_model *m, int32_t tok, float *out) {
    const struct ggml_tensor *t = m->tok_embd;
    if (tok < 0 || tok >= t->ne[1]) q4_die("token %d out of range", tok);
    const uint8_t *row = (const uint8_t *) t->data + (size_t) tok * t->nb[1];
    if (t->type == GGML_TYPE_F32) memcpy(out, row, (size_t) t->ne[0] * sizeof *out);
    else ggml_get_type_traits(t->type)->to_float(row, out, t->ne[0]);
}

/* n_rows rows of the n-gram table (indices in rows) to out, n_rows times the
 * row width (128) floats: through the reader pool when there is one
 * (q4_ple_io_gather), else one row after another on the caller's thread.
 * The bytes are the same either way. Dies on an index out of range. */
void q4_embed_ple_rows(const q4_model *m, const int32_t *rows, int n_rows, float *out) {
    if (m->ple_io) {
        q4_ple_io_gather(m->ple_io, rows, n_rows, out);
        return;
    }
    const struct ggml_tensor *t = m->ple_table;
    const ggml_to_float_t to_float = ggml_get_type_traits(t->type)->to_float;
    const int64_t w = t->ne[0];
    for (int i = 0; i < n_rows; i++) {
        if (rows[i] < 0 || rows[i] >= t->ne[1]) q4_die("PLE row %d out of range", rows[i]);
        const uint8_t *row = (const uint8_t *) t->data + (size_t) rows[i] * t->nb[1];
        if (t->type == GGML_TYPE_F32) memcpy(out + (size_t) i * w, row, (size_t) w * sizeof *out);
        else to_float(row, out + (size_t) i * w, w);
    }
}

/* The token embeddings in F32 on the GPU. Each row is written by the routine the host
 * gather uses (q4_embed_token), so a gather on the GPU returns the same bits. */
#define Q4_EMBD_THREADS 8

typedef struct { const q4_model *m; float *dst; int32_t r0, r1; } embd_job;   /* rows r0..r1 */

struct q4_embd_fill {
    pthread_t th[Q4_EMBD_THREADS];
    embd_job  job[Q4_EMBD_THREADS];
    int       n;                       /* threads started */
};

/* A filling thread's body: rows r0..r1-1 of the F32 table, each written by
 * q4_embed_token. The getter also runs it for the jobs no thread took. */
static void *embd_fill_rows(void *arg) {
    const embd_job *j = arg;
    const size_t w = (size_t) j->m->tok_embd->ne[0];
    for (int32_t r = j->r0; r < j->r1; r++) q4_embed_token(j->m, r, j->dst + (size_t) r * w);
    return NULL;
}

/* One F32 tensor of n_vocab x n_embd in its own GPU buffer, and
 * Q4_EMBD_THREADS threads that write contiguous ranges of its rows straight
 * into it. m->embd_ctx marks that it ran, even when the buffer could not be
 * had (the getter then gives NULL); without a GPU it does nothing. */
void q4_model_embd_f32_start(q4_model *m) {
    if (m->embd_ctx || !m->gpu) return;
    const struct ggml_tensor *t = m->tok_embd;
    struct ggml_init_params ip = { .mem_size = ggml_tensor_overhead(), .no_alloc = true };
    m->embd_ctx = ggml_init(ip);
    struct ggml_tensor *f = ggml_new_tensor_2d(m->embd_ctx, GGML_TYPE_F32, t->ne[0], t->ne[1]);
    ggml_set_name(f, "token_embd_f32");
    m->embd_buf = ggml_backend_alloc_ctx_tensors(m->embd_ctx, m->gpu);
    if (!m->embd_buf || !f->data) { q4_log("q4: no memory for the F32 token embeddings"); return; }   /* the getter gives NULL */

    struct q4_embd_fill *fill = calloc(1, sizeof *fill);
    if (!fill) q4_die("out of memory");
    const int32_t rows = (int32_t) t->ne[1];
    for (int i = 0; i < Q4_EMBD_THREADS; i++) {
        fill->job[i].m = m;
        fill->job[i].dst = f->data;   /* a Metal buffer in shared storage: the host's address of the GPU's bytes */
        fill->job[i].r0 = (int32_t) ((int64_t) rows * i / Q4_EMBD_THREADS);
        fill->job[i].r1 = (int32_t) ((int64_t) rows * (i + 1) / Q4_EMBD_THREADS);
    }
    /* Every job is set before the first thread starts: when a thread cannot
     * be created, the getter writes the rows of that job and of all those
     * after it, so each of them must already know its rows. */
    for (int i = 0; i < Q4_EMBD_THREADS; i++) {
        if (pthread_create(&fill->th[i], NULL, embd_fill_rows, &fill->job[i]) != 0) break;
        fill->n++;
    }
    m->embd_fill = fill;
    m->tok_embd_f32 = f;
}

/* The first call joins the filling threads and writes the rows of the jobs
 * none of them took; later calls only return the tensor. One thread at a
 * time: nothing here is locked. */
struct ggml_tensor *q4_model_embd_f32(q4_model *m) {
    if (!m->embd_ctx) q4_model_embd_f32_start(m);
    struct q4_embd_fill *fill = m->embd_fill;
    if (fill) {
        for (int i = 0; i < fill->n; i++) pthread_join(fill->th[i], NULL);
        for (int i = fill->n; i < Q4_EMBD_THREADS; i++) embd_fill_rows(&fill->job[i]);
        free(fill);
        m->embd_fill = NULL;
    }
    return m->tok_embd_f32;
}

/* -------------------------------------------------------------------- load */

#ifdef Q4_MISTRAL5
/* DS4 mantiene le dimensioni della rete a livello di processo. Una seconda
 * apertura contemporanea potrebbe invalidare lo stato della prima. */
static atomic_bool mistral_busy;
static q4_vocab *load_vocab(const struct gguf_context *g, struct ds4_engine *encoder);

/* La lettura GGUF di q4 controlla i limiti dei tensori. Il backend DS4
 * convalida la topologia ibrida, lega i pesi e gestisce i propri kernel.
 * La mappa dei pesi di q4 non serve più dopo il controllo. */
static void mistral_load(q4_model *m, const q4_model_params *mp) {
    q4_shard *s = &m->shard[0];
    const struct gguf_context *g = s->gguf;
    const int64_t k = key_or_die(g, "mistral5.variant");
    if (gguf_get_kv_type(g, k) != GGUF_TYPE_STRING || strcmp(gguf_get_val_str(g, k), "nano"))
        q4_die("unsupported mistral5 variant (expected Nano)");
    if (mp->n_ctx > INT_MAX || mp->n_batch > INT_MAX) q4_die("invalid Mistral context or batch");
    if (atomic_exchange(&mistral_busy, true)) q4_die("only one active Mistral model per process");
    munmap(s->map, s->map_size);
    s->map = NULL;
    const ds4_engine_options options = {
        .model_path = s->path, .backend = mp->use_gpu && !mp->tokens_only ? DS4_BACKEND_METAL : DS4_BACKEND_CPU,
        .n_threads = mp->n_threads, .context_size = (int)mp->n_ctx, .prefill_chunk = mp->n_batch,
        .glm_mtp = mp->mistral_mtp,
    };
    if (ds4_engine_open(&m->mistral, &options) || !ds4_engine_is_mistral5(m->mistral))
        q4_die("cannot open Mistral 5 Nano");
    m->arch = Q4_MISTRAL5_NANO;
    m->has_mtp = get_u32_or(g, "mistral5.nextn_predict_layers", 0) > 0;
    m->embedded_vision = ds4_engine_has_vision(m->mistral);
    m->hp.n_layer = m->hp.n_layer_all = ds4_engine_layer_count(m->mistral);
    m->hp.n_embd = ds4_engine_embd_dim(m->mistral);
    m->hp.n_vocab = ds4_engine_vocab_size(m->mistral);
    m->hp.n_ctx_train = get_u32(g, "mistral5.context_length");
    m->hp.tok_eos = ds4_token_eos(m->mistral);
    m->vocab = load_vocab(g, m->mistral);
    if (!m->vocab || !q4_vocab_tekken(m->vocab) || q4_vocab_n(m->vocab) != (int)m->hp.n_vocab)
        q4_die("invalid Tekken vocabulary");
    /* Il protocollo non deve mai ricadere nella tokenizzazione ordinaria. */
    static const char *const markers[] = {
        "<s>", "</s>", "[INST]", "[/INST]", "[SYSTEM_PROMPT]", "[/SYSTEM_PROMPT]",
        "[AVAILABLE_TOOLS]", "[/AVAILABLE_TOOLS]", "[TOOL_CALLS]", "[ARGS]",
        "[TOOL_RESULTS]", "[/TOOL_RESULTS]", "[THINK]", "[/THINK]", "[MODEL_SETTINGS]", "[/MODEL_SETTINGS]"
    };
    for (size_t j = 0; j < sizeof markers / sizeof markers[0]; ++j)
        if (!q4_token_is_control(m->vocab, q4_vocab_find(m->vocab, markers[j])))
            q4_die("missing Tekken control token %s", markers[j]);
    if (m->hp.tok_eos != q4_vocab_find(m->vocab, "</s>")) q4_die("inconsistent Tekken end token");
    m->hp.tok_pad = q4_vocab_find(m->vocab, "<pad>");
    if (mp->verbose) q4_log("q4: Mistral 5 Nano, %u layers, vocab %u, %s", m->hp.n_layer,
                            m->hp.n_vocab, ds4_backend_name(options.backend));
}
#endif

/* Dal primo frammento si ricavano iperparametri, vocabolario e nomi dei
 * successivi. La tabella opzionale sostituisce l'ultimo frammento o si
 * aggiunge al file unico. Le mappe sono in sola lettura e si liberano
 * con q4_model_free anche quando non si inizializza alcun dispositivo. */
static q4_model *open_model(const char *path, const char *ple_path, const q4_model_params *mp) {
    q4_model *m = calloc(1, sizeof *m);
    if (!m) q4_die("out of memory");

    /* the shards: the first, with the hyperparameters, then the others */
    q4_shard_open(&m->shard[0], path);
    m->n_shard = 1;
    const struct gguf_context *g = m->shard[0].gguf;
    const int64_t arch = key_or_die(g, "general.architecture");
    if (gguf_get_kv_type(g, arch) != GGUF_TYPE_STRING) q4_die("invalid GGUF architecture");
    if (!strcmp(gguf_get_val_str(g, arch), "mistral5")) {
        if (ple_path || !mp) q4_die("PLE and training replay require Qwen4");
#ifdef Q4_MISTRAL5
        mistral_load(m, mp);
        return m;
#else
        q4_die("Mistral backend unavailable: rebuild with make DS4_DIR=/path/to/ds4-original");
#endif
    }
    m->arch = Q4_QWEN4EXP;
    load_hparams(&m->hp, g);

    const int64_t ks = gguf_find_key(m->shard[0].gguf, "split.count");
    const int n_split = ks >= 0 ? (int) gguf_get_val_u16(m->shard[0].gguf, ks) : 1;
    if (n_split > Q4_MAX_SHARDS) q4_die("too many shards: %d", n_split);
    for (int k = 2; k <= n_split; k++) {
        char *p = shard_path(path, k);
        if (!p) q4_die("%s is split but its name does not follow -00001-of-", path);
        /* --ple replaces the shard that only holds the n-gram table */
        const bool use_ple = ple_path && k == n_split;
        q4_shard_open(&m->shard[m->n_shard++], use_ple ? ple_path : p);
        free(p);
    }
    if (ple_path && n_split == 1) q4_shard_open(&m->shard[m->n_shard++], ple_path);

    m->vocab = q4_vocab_load(m->shard[0].gguf);
    if (!m->vocab) q4_die("cannot load the vocabulary");
    return m;
}

/* Il replay degli adattatori usa solo i metadati Qwen. */
q4_model *q4_model_metadata(const char *path, const char *ple_path) {
    return open_model(path, ple_path, NULL);
}

/* La sola ripetizione di un addestramento su stati già raccolti si
 * ferma ai metadati. Per il calcolo completo si legano anche i pesi. */
q4_model *q4_model_load(const char *path, const char *ple_path, const q4_model_params *mp) {
    const double t0 = q4_now_ms();
    q4_model *m = open_model(path, ple_path, mp);
    if (m->mistral) return m;

    /* backends */
    m->cpu = ggml_backend_init_by_type(GGML_BACKEND_DEVICE_TYPE_CPU, NULL);
    if (!m->cpu) q4_die("cannot initialise the CPU backend");
    ggml_backend_cpu_set_n_threads(m->cpu, mp->n_threads > 0 ? mp->n_threads : 8);
    if (mp->use_gpu) {
        m->gpu_dev = ggml_backend_dev_by_type(GGML_BACKEND_DEVICE_TYPE_GPU);
        if (!m->gpu_dev) m->gpu_dev = ggml_backend_dev_by_type(GGML_BACKEND_DEVICE_TYPE_IGPU);
        if (m->gpu_dev) m->gpu = ggml_backend_dev_init(m->gpu_dev, NULL);
        if (!m->gpu) { q4_log("q4: no GPU backend, running on the CPU"); m->gpu_dev = NULL; }
    }

    /* the n-gram table stays host-only, in a shard of its own or beside
     * the weights; everything else is visible to the GPU */
    for (int i = 0; i < m->n_shard; i++) {
        q4_shard_bind(m, &m->shard[i], "per_layer_token_embd.weight", m->wbuf[i]);
    }
    bind_layers(m);
    build_derived_weights(m);

    /* the n-gram table: warm the page cache, gather rows in parallel */
    if (m->ple_table) {
        /* resident: every mapped byte but the table's, for the warmer's
         * memory check; in an unsplit file the weights share its shard */
        uint64_t resident = 0;
        int ple_shard = -1;
        for (int i = 0; i < m->n_shard; i++) {
            const uint8_t *d = m->ple_table->data;
            if (d >= m->shard[i].map && d < m->shard[i].map + m->shard[i].map_size) {
                ple_shard = i;
                resident += m->shard[i].map_size - ggml_nbytes(m->ple_table);
            } else resident += m->shard[i].map_size;
        }
        if (ple_shard >= 0) {
            const q4_ple_io_params pp = { .warm = mp->ple_warm, .n_readers = mp->ple_readers, .verbose = mp->verbose };
            m->ple_io = q4_ple_io_start(&m->shard[ple_shard], m->ple_table, resident, &pp);
        }
    }

    if (mp->verbose) {
        const q4_hparams *hp = &m->hp;
        q4_log("q4: %u layers (+%u MTP), n_embd %u, vocab %u, experts %u/%u, hc %u, kpool %u, PLE layer %d",
               hp->n_layer, hp->n_layer_all - hp->n_layer, hp->n_embd, hp->n_vocab,
               hp->n_expert_used, hp->n_expert, hp->hc, hp->kpool, hp->ple_layer);
        q4_log("q4: backend %s, %d shard(s), mapped in %.0f ms",
               m->gpu ? ggml_backend_name(m->gpu) : "CPU", m->n_shard, q4_now_ms() - t0);
    }
    return m;
}

bool q4_model_ple_warm_wait(q4_model *m) {
    return m->ple_io && q4_ple_io_warm_wait(m->ple_io);
}

/* general.name of the first shard, the one with the hyperparameters; NULL
 * when the key is missing or not a string. */
const char *q4_model_name(const q4_model *m) {
    const struct gguf_context *g = m->shard[0].gguf;
    const int64_t k = gguf_find_key(g, "general.name");
    return k >= 0 && gguf_get_kv_type(g, k) == GGUF_TYPE_STRING ? gguf_get_val_str(g, k) : NULL;
}

/* True when s starts with "-NNNNN-of-NNNNN", N a digit: what a split set
 * adds to the name of each of its files. */
static bool is_split_suffix(const char *s) {
    for (int i = 0; i < 15; i++) {
        const char want = "-00000-of-00000"[i];
        if (want == '0' ? s[i] < '0' || s[i] > '9' : s[i] != want) return false;
    }
    return true;
}

/* A file's name says which weights it holds after the model's name, by
 * convention: Qwen4-35B-A3B-UD-Q4_K_M-00001-of-00002.gguf. What is taken
 * off, in this order: the directory, ".gguf", the split's suffix, then
 * the model's name when a separator ('-', '.' or '_') and more follow it. A
 * file named otherwise keeps its whole name. The cut to cap - 1 bytes goes
 * back to the start of a character, so the result stays valid UTF-8. */
void q4_weights_name(const char *path, const char *model, char *out, size_t cap) {
    const char *base = strrchr(path, '/');
    base = base ? base + 1 : path;
    size_t n = strlen(base);
    if (n > 5 && strcmp(base + n - 5, ".gguf") == 0) n -= 5;
    if (n > 15 && is_split_suffix(base + n - 15)) n -= 15;
    const size_t k = model ? strlen(model) : 0;
    if (k > 0 && n > k + 1 && strncmp(base, model, k) == 0 && strchr("-._", base[k])) {
        base += k + 1;
        n -= k + 1;
    }
    if (n > cap - 1) {
        n = cap - 1;
        while (n > 0 && ((unsigned char) base[n] & 0xC0) == 0x80) n--;
    }
    memcpy(out, base, n);
    out[n] = '\0';
}

/* In this order: the threads first (the n-gram readers and warmer read the
 * mapped shard; the embedding fill writes a GPU buffer), then the buffers
 * and the backends, and the shards last, once nothing wraps their pages.
 * Safe with NULL. */
void q4_model_free(q4_model *m) {
    if (!m) return;
    for (int i = Q4_ADAPTER_CALL; i < Q4_ADAPTER_COUNT; i++) {
        if (m->adapters[i].buf) ggml_backend_buffer_free(m->adapters[i].buf);
        if (m->adapters[i].ctx) ggml_free(m->adapters[i].ctx);
    }
    q4_ple_io_free(m->ple_io);
    if (m->embd_ctx) (void) q4_model_embd_f32(m);   /* joins the threads still writing the table */
    if (m->embd_buf) ggml_backend_buffer_free(m->embd_buf);
    if (m->embd_ctx) ggml_free(m->embd_ctx);
    if (m->aux_buf) ggml_backend_buffer_free(m->aux_buf);
    if (m->aux_ctx) ggml_free(m->aux_ctx);
    for (int i = 0; i < Q4_MAX_SHARDS; i++) {
        for (int r = 0; r < Q4_SHARD_BUFS; r++) {
            if (m->wbuf[i][r]) ggml_backend_buffer_free(m->wbuf[i][r]);
        }
    }
    if (m->gpu) ggml_backend_free(m->gpu);
    if (m->cpu) ggml_backend_free(m->cpu);
    for (int i = 0; i < m->n_shard; i++) q4_shard_close(&m->shard[i]);
    q4_vocab_free(m->vocab);
#ifdef Q4_MISTRAL5
    if (m->mistral) {
        ds4_engine_close(m->mistral);
        atomic_store(&mistral_busy, false);
    }
#endif
    free(m);
}

/* ============================================================================
 * The n-gram (PLE) table: reading it where it lies
 * ============================================================================
 *
 * The table is 160M rows of 72 bytes (11.5 GB, IQ4_NL; 256 bytes and 41 GB in
 * BF16), in its own shard or after the weights of an unsplit file, and a
 * token needs 16 rows spread over all of it. It is mapped, never copied: a row
 * the page cache holds costs a memory read; a row it does not hold costs a
 * page fault, an SSD read of 16 KB (median 108 us on the M2 Max's internal
 * SSD, measured with mincore + first touch). Gathering a 512-token batch one
 * row after another can then cost more than the GPU's work on that batch.
 *
 * Two measures, after the Engram reader of ds4 (antirez, ds4_engram.c):
 *
 *  - Warmer: when the table fits in memory beside the model with a margin,
 *    background threads read it once, sequentially, which fills the page
 *    cache at the SSD's streaming speed instead of one random 16 KB read per
 *    cold row. The cached pages stay reclaimable: the warmer stops when macOS
 *    reports memory pressure, and the kernel may evict pages later.
 *  - Readers: the rows of a batch are gathered by a pool of threads, so the
 *    page faults of cold rows overlap and the SSD serves them concurrently.
 *
 * Both only change when bytes arrive, never which bytes: the gathered rows,
 * and so the logits, are bit-identical to the serial gather. */

enum { WARM_THREADS = 4, PLE_READERS_MAX = 32 };
#define WARM_CHUNK ((uint64_t) 8 << 20)
#define WARM_RESERVE ((uint64_t) 16 << 30)   /* memory left free beside model + table */

struct q4_ple_io {
    /* the table */
    const uint8_t  *base;      /* row 0 in the mapping */
    size_t          row_bytes;
    int64_t         n_rows_table, width;
    ggml_to_float_t to_float;  /* NULL for F32 rows */

    /* warmer */
    int              fd;
    uint64_t         warm_begin, warm_end;
    _Atomic uint64_t warm_next;
    atomic_bool      warm_stop, warm_done;
    _Atomic int      warm_running;
    pthread_t        warm_th[WARM_THREADS];
    int              n_warm_th;
    double           warm_t0;
    _Atomic uint64_t warm_bytes;
    atomic_bool      warm_complete;   /* every byte read: the whole table was cached */
    bool             warm_pressure_stop, verbose;

    /* readers: the caller is reader 0, workers are 1..n_readers-1 */
    int             n_readers;
    pthread_t       th[PLE_READERS_MAX];
    pthread_mutex_t mu;
    pthread_cond_t  go, done;
    unsigned        gen;
    int             remaining;
    bool            quit;
    const int32_t  *job_rows;
    int             job_n;
    float          *job_out;
};

/* ------------------------------------------------------------------ rows */

/* Entries begin..end-1 of a batch: table row rows[i] to out + i * width, in
 * F32. Reads only fields that never change after start-up, so threads may
 * run it at once on disjoint ranges. Dies on an index out of range. */
static void gather_part(const q4_ple_io *io, const int32_t *rows, int begin, int end, float *out) {
    const int64_t w = io->width;
    for (int i = begin; i < end; i++) {
        if (rows[i] < 0 || rows[i] >= io->n_rows_table) q4_die("PLE row %d out of range", rows[i]);
        const uint8_t *row = io->base + (size_t) rows[i] * io->row_bytes;
        if (io->to_float) io->to_float(row, out + (size_t) i * w, w);
        else memcpy(out + (size_t) i * w, row, (size_t) w * sizeof *out);
    }
}

/* The body of reader k (1..n_readers-1; the caller of q4_ple_io_gather is
 * reader 0). A job is announced by a new value of io->gen, so a spurious
 * wake-up finds the generation it has seen and waits again. The worker
 * gathers its part, rows n*k/N to n*(k+1)/N of the job, without the lock;
 * the last one to finish wakes the caller. io->quit ends the thread. */
static void *reader_main(void *arg) {
    q4_ple_io *io = arg;
    pthread_mutex_lock(&io->mu);
    const int k = io->remaining--;   /* worker index, handed out at start-up */
    pthread_cond_signal(&io->done);
    unsigned seen = io->gen;
    for (;;) {
        /* wait for a job */
        while (io->gen == seen && !io->quit) pthread_cond_wait(&io->go, &io->mu);
        if (io->quit) break;
        seen = io->gen;
        const int32_t *rows = io->job_rows;
        const int n = io->job_n;
        float *out = io->job_out;
        pthread_mutex_unlock(&io->mu);
        /* this worker's part, unlocked */
        gather_part(io, rows, (int) ((int64_t) n * k / io->n_readers), (int) ((int64_t) n * (k + 1) / io->n_readers), out);
        pthread_mutex_lock(&io->mu);
        if (--io->remaining == 0) pthread_cond_signal(&io->done);
    }
    pthread_mutex_unlock(&io->mu);
    return NULL;
}

/* A batch goes to the pool while the table may be cold (warmer not done) or
 * when it is large enough to pay the wake-up (~10-20 us); a warm decode step
 * (16 rows, a few microseconds) stays on the caller. */
enum { PLE_PARALLEL_MIN_WARM = 256 };

/* n_rows rows into out, the same bytes as a serial gather. A batch the
 * caller keeps (see above) is gathered on its thread; any other is posted
 * to the workers, the caller gathers part 0 itself and returns when every
 * part is done. One call at a time: the job lives in io, not in the call. */
void q4_ple_io_gather(q4_ple_io *io, const int32_t *rows, int n_rows, float *out) {
    const bool warm = atomic_load(&io->warm_complete);
    if (io->n_readers < 2 || n_rows < 2 || (warm && n_rows < PLE_PARALLEL_MIN_WARM)) {
        gather_part(io, rows, 0, n_rows, out);
        return;
    }
    pthread_mutex_lock(&io->mu);
    io->job_rows = rows;
    io->job_n = n_rows;
    io->job_out = out;
    io->remaining = io->n_readers - 1;
    io->gen++;
    pthread_cond_broadcast(&io->go);
    pthread_mutex_unlock(&io->mu);
    gather_part(io, rows, 0, (int) ((int64_t) n_rows / io->n_readers), out);
    pthread_mutex_lock(&io->mu);
    while (io->remaining > 0) pthread_cond_wait(&io->done, &io->mu);
    pthread_mutex_unlock(&io->mu);
}

/* ---------------------------------------------------------------- warmer */

/* Bytes of physical memory; 0 when the system does not say. */
static uint64_t physical_memory(void) {
#ifdef __APPLE__
    uint64_t mem = 0;
    size_t len = sizeof mem;
    return sysctlbyname("hw.memsize", &mem, &len, NULL, 0) == 0 ? mem : 0;
#else
    const long pages = sysconf(_SC_PHYS_PAGES), page = sysconf(_SC_PAGESIZE);
    return pages > 0 && page > 0 ? (uint64_t) pages * (uint64_t) page : 0;
#endif
}

/* True while macOS reports memory pressure (warning or critical); always
 * false elsewhere. */
static bool memory_pressure(void) {
#ifdef __APPLE__
    int level = 0;   /* 1 normal, 2 warning, 4 critical */
    size_t len = sizeof level;
    return sysctlbyname("kern.memorystatus_vm_pressure_level", &level, &len, NULL, 0) == 0 && level > 1;
#else
    return false;
#endif
}

/* Run once, by whoever brings warm_running to zero: the last warmer out,
 * or q4_ple_io_start when the threads it did start have all ended before it
 * took off the count of those it could not. Records whether every byte was
 * read (warm_complete, which lets q4_ple_io_gather keep small batches on
 * the caller), sets warm_done and logs. */
static void warm_finish(q4_ple_io *io) {
    const uint64_t b = atomic_load(&io->warm_bytes);
    atomic_store(&io->warm_complete, b >= io->warm_end - io->warm_begin);
    atomic_store(&io->warm_done, true);
    if (io->verbose) {
        const double s = (q4_now_ms() - io->warm_t0) / 1e3;
        q4_log("q4: n-gram table %s: %.2f GB in %.1f s (%.2f GB/s)",
               atomic_load(&io->warm_complete) ? "warmed into the page cache" :
               io->warm_pressure_stop ? "warming stopped by memory pressure" : "warming stopped",
               b / 1e9, s, s > 0 ? b / 1e9 / s : 0.0);
    }
}

/* The body of a warmer thread, at utility QoS so that it yields to the work
 * in the foreground. The threads share one cursor, warm_next, and take
 * WARM_CHUNK bytes at a time from it, so together they read the table once,
 * in order. A chunk that fails to read is skipped (the table then does not
 * count as cached). A thread stops at the end, on warm_stop
 * (q4_ple_io_free), or on memory pressure, which stops the others too. The
 * last one out runs warm_finish. */
static void *warm_main(void *arg) {
    q4_ple_io *io = arg;
#ifdef __APPLE__
    pthread_set_qos_class_self_np(QOS_CLASS_UTILITY, 0);
#endif
    uint8_t *buf = malloc(WARM_CHUNK);
    while (buf && !atomic_load(&io->warm_stop)) {
        /* take the next chunk */
        const uint64_t off = atomic_fetch_add(&io->warm_next, WARM_CHUNK);
        if (off >= io->warm_end) break;
        if (memory_pressure()) {
            io->warm_pressure_stop = true;
            atomic_store(&io->warm_stop, true);
            break;
        }
        uint64_t left = io->warm_end - off < WARM_CHUNK ? io->warm_end - off : WARM_CHUNK;
        uint64_t at = off;
        while (left > 0) {   /* the bytes are discarded: reading them is what fills the cache */
            const ssize_t got = pread(io->fd, buf, (size_t) left, (off_t) at);
            if (got < 0 && errno == EINTR) continue;
            if (got <= 0) { left = 0; break; }
            at += (uint64_t) got;
            left -= (uint64_t) got;
            atomic_fetch_add(&io->warm_bytes, (uint64_t) got);
        }
    }
    free(buf);
    if (atomic_fetch_sub(&io->warm_running, 1) == 1) warm_finish(io);   /* the last warmer out */
    return NULL;
}

/* ----------------------------------------------------------- lifecycle */

/* The I/O of table, a tensor of shard s read in place in its mapping: the
 * reader pool (p->n_readers threads, default 16, the caller included, at
 * most PLE_READERS_MAX) and, when p->warm asks for it or, on auto, when
 * resident_bytes + the table + WARM_RESERVE fit in physical memory, the
 * warmer, which reads the file through a descriptor of its own. Dies when a
 * reader cannot start; a warmer that cannot start simply does not run. The
 * result is owned by the caller (q4_ple_io_free). */
q4_ple_io *q4_ple_io_start(const q4_shard *s, const struct ggml_tensor *table, uint64_t resident_bytes,
                           const q4_ple_io_params *p) {
    q4_ple_io *io = calloc(1, sizeof *io);
    if (!io) q4_die("out of memory");
    io->base = table->data;
    io->row_bytes = table->nb[1];
    io->n_rows_table = table->ne[1];
    io->width = table->ne[0];
    io->to_float = table->type == GGML_TYPE_F32 ? NULL : ggml_get_type_traits(table->type)->to_float;
    io->verbose = p->verbose;
    io->fd = -1;

    /* readers */
    io->n_readers = p->n_readers > 0 ? p->n_readers : 16;   /* 32 is slower on the M2 Max's SSD */
    if (io->n_readers > PLE_READERS_MAX) io->n_readers = PLE_READERS_MAX;
    pthread_mutex_init(&io->mu, NULL);
    pthread_cond_init(&io->go, NULL);
    pthread_cond_init(&io->done, NULL);
    pthread_mutex_lock(&io->mu);
    /* one worker at a time: the loop waits until the new one has taken its
     * index, so the indices are n_readers-1 down to 1, all different */
    io->remaining = io->n_readers - 1;   /* each worker takes the current value as its index */
    for (int k = 1; k < io->n_readers; k++) {
        if (pthread_create(&io->th[k], NULL, reader_main, io) != 0) q4_die("cannot start the n-gram readers");
        while (io->remaining != io->n_readers - 1 - k) pthread_cond_wait(&io->done, &io->mu);
    }
    io->remaining = 0;
    pthread_mutex_unlock(&io->mu);

    /* warmer */
    const uint64_t page = (uint64_t) sysconf(_SC_PAGESIZE);
    const uint64_t begin = (uint64_t) ((const uint8_t *) table->data - s->map);
    const uint64_t end = begin + ggml_nbytes(table);
    const uint64_t phys = physical_memory();
    const bool fits = phys > 0 && resident_bytes + (end - begin) + WARM_RESERVE <= phys;
    const bool warm = p->warm > 0 || (p->warm < 0 && fits);
    if (p->verbose) {
        q4_log("q4: n-gram table %.2f GB, %d readers; memory %.1f GB, model %.1f GB: %s",
               (end - begin) / 1e9, io->n_readers, phys / 1e9, resident_bytes / 1e9,
               warm ? "warming the page cache in the background" : (p->warm == 0 ? "warming off" : "too large to warm"));
    }
    if (warm) io->fd = open(s->path, O_RDONLY);
    if (io->fd >= 0) {
        io->warm_begin = begin / page * page;
        io->warm_end = end;
        atomic_store(&io->warm_next, io->warm_begin);
        io->warm_t0 = q4_now_ms();
        atomic_store(&io->warm_running, WARM_THREADS);
        for (int k = 0; k < WARM_THREADS; k++) {
            if (pthread_create(&io->warm_th[k], NULL, warm_main, io) != 0) {
                /* Take off the ones never started. Until then no warmer
                 * can see itself last, so if the k started have all ended
                 * already, this brings the count to zero and finishes for
                 * them (at once when k is 0). */
                if (atomic_fetch_sub(&io->warm_running, WARM_THREADS - k) == WARM_THREADS - k) warm_finish(io);
                break;
            }
            io->n_warm_th++;
        }
    }
    return io;
}

bool q4_ple_io_warm_wait(q4_ple_io *io) {
    for (int k = 0; k < io->n_warm_th; k++) pthread_join(io->warm_th[k], NULL);
    io->n_warm_th = 0;
    return atomic_load(&io->warm_complete);
}

/* Stop the warmer and join it before its descriptor is closed, then wake
 * the readers with quit and join them. Safe with NULL. */
void q4_ple_io_free(q4_ple_io *io) {
    if (!io) return;
    /* the warmer */
    atomic_store(&io->warm_stop, true);
    q4_ple_io_warm_wait(io);
    if (io->fd >= 0) close(io->fd);
    /* the readers */
    pthread_mutex_lock(&io->mu);
    io->quit = true;
    pthread_cond_broadcast(&io->go);
    pthread_mutex_unlock(&io->mu);
    for (int k = 1; k < io->n_readers; k++) pthread_join(io->th[k], NULL);
    pthread_mutex_destroy(&io->mu);
    pthread_cond_destroy(&io->go);
    pthread_cond_destroy(&io->done);
    free(io);
}

/* ============================================================================
 * Tokenizzazione BPE di Qwen4 e Tekken di Mistral 5 Nano
 * ============================================================================
 *
 * Text -> special-token split -> pre-tokenizer pieces -> BPE on token ids.
 * BPE works on ids, not strings: every merge "A B" is precomputed as
 * (id(A), id(B)) -> (rank, id(AB)) in an open-addressing table keyed by the
 * 64-bit pair, so a merge step is one multiply-shift hash probe.
 *
 * The pre-tokenizer is the Qwen3.5/Qwen4 regex from tokenizer.json, matched
 * by hand (leftmost-first alternation, as Oniguruma and llama.cpp do):
 *   (?:'[sS]|'[tT]|'[rR][eE]|'[vV][eE]|'[mM]|'[lL][lL]|'[dD])
 *   |[^\r\n\p{L}\p{N}]?[\p{L}\p{M}]+ |\p{N}
 *   | ?[^\s\p{L}\p{M}\p{N}]+[\r\n]* |\s*[\r\n]+ |\s+(?!\S) |\s+
 */

/* BEGIN UNICODE TABLES: generated by tools/gen_unicode.py; do not edit. */
/* Unicode 17.0.0: the general-category groups L, M and N as sorted codepoint ranges. */

typedef struct { uint32_t lo, hi; } q4_urange;

static const q4_urange Q4_UNI_LETTER[684] = {
    {0x00041, 0x0005A}, {0x00061, 0x0007A}, {0x000AA, 0x000AA}, {0x000B5, 0x000B5},
    {0x000BA, 0x000BA}, {0x000C0, 0x000D6}, {0x000D8, 0x000F6}, {0x000F8, 0x002C1},
    {0x002C6, 0x002D1}, {0x002E0, 0x002E4}, {0x002EC, 0x002EC}, {0x002EE, 0x002EE},
    {0x00370, 0x00374}, {0x00376, 0x00377}, {0x0037A, 0x0037D}, {0x0037F, 0x0037F},
    {0x00386, 0x00386}, {0x00388, 0x0038A}, {0x0038C, 0x0038C}, {0x0038E, 0x003A1},
    {0x003A3, 0x003F5}, {0x003F7, 0x00481}, {0x0048A, 0x0052F}, {0x00531, 0x00556},
    {0x00559, 0x00559}, {0x00560, 0x00588}, {0x005D0, 0x005EA}, {0x005EF, 0x005F2},
    {0x00620, 0x0064A}, {0x0066E, 0x0066F}, {0x00671, 0x006D3}, {0x006D5, 0x006D5},
    {0x006E5, 0x006E6}, {0x006EE, 0x006EF}, {0x006FA, 0x006FC}, {0x006FF, 0x006FF},
    {0x00710, 0x00710}, {0x00712, 0x0072F}, {0x0074D, 0x007A5}, {0x007B1, 0x007B1},
    {0x007CA, 0x007EA}, {0x007F4, 0x007F5}, {0x007FA, 0x007FA}, {0x00800, 0x00815},
    {0x0081A, 0x0081A}, {0x00824, 0x00824}, {0x00828, 0x00828}, {0x00840, 0x00858},
    {0x00860, 0x0086A}, {0x00870, 0x00887}, {0x00889, 0x0088F}, {0x008A0, 0x008C9},
    {0x00904, 0x00939}, {0x0093D, 0x0093D}, {0x00950, 0x00950}, {0x00958, 0x00961},
    {0x00971, 0x00980}, {0x00985, 0x0098C}, {0x0098F, 0x00990}, {0x00993, 0x009A8},
    {0x009AA, 0x009B0}, {0x009B2, 0x009B2}, {0x009B6, 0x009B9}, {0x009BD, 0x009BD},
    {0x009CE, 0x009CE}, {0x009DC, 0x009DD}, {0x009DF, 0x009E1}, {0x009F0, 0x009F1},
    {0x009FC, 0x009FC}, {0x00A05, 0x00A0A}, {0x00A0F, 0x00A10}, {0x00A13, 0x00A28},
    {0x00A2A, 0x00A30}, {0x00A32, 0x00A33}, {0x00A35, 0x00A36}, {0x00A38, 0x00A39},
    {0x00A59, 0x00A5C}, {0x00A5E, 0x00A5E}, {0x00A72, 0x00A74}, {0x00A85, 0x00A8D},
    {0x00A8F, 0x00A91}, {0x00A93, 0x00AA8}, {0x00AAA, 0x00AB0}, {0x00AB2, 0x00AB3},
    {0x00AB5, 0x00AB9}, {0x00ABD, 0x00ABD}, {0x00AD0, 0x00AD0}, {0x00AE0, 0x00AE1},
    {0x00AF9, 0x00AF9}, {0x00B05, 0x00B0C}, {0x00B0F, 0x00B10}, {0x00B13, 0x00B28},
    {0x00B2A, 0x00B30}, {0x00B32, 0x00B33}, {0x00B35, 0x00B39}, {0x00B3D, 0x00B3D},
    {0x00B5C, 0x00B5D}, {0x00B5F, 0x00B61}, {0x00B71, 0x00B71}, {0x00B83, 0x00B83},
    {0x00B85, 0x00B8A}, {0x00B8E, 0x00B90}, {0x00B92, 0x00B95}, {0x00B99, 0x00B9A},
    {0x00B9C, 0x00B9C}, {0x00B9E, 0x00B9F}, {0x00BA3, 0x00BA4}, {0x00BA8, 0x00BAA},
    {0x00BAE, 0x00BB9}, {0x00BD0, 0x00BD0}, {0x00C05, 0x00C0C}, {0x00C0E, 0x00C10},
    {0x00C12, 0x00C28}, {0x00C2A, 0x00C39}, {0x00C3D, 0x00C3D}, {0x00C58, 0x00C5A},
    {0x00C5C, 0x00C5D}, {0x00C60, 0x00C61}, {0x00C80, 0x00C80}, {0x00C85, 0x00C8C},
    {0x00C8E, 0x00C90}, {0x00C92, 0x00CA8}, {0x00CAA, 0x00CB3}, {0x00CB5, 0x00CB9},
    {0x00CBD, 0x00CBD}, {0x00CDC, 0x00CDE}, {0x00CE0, 0x00CE1}, {0x00CF1, 0x00CF2},
    {0x00D04, 0x00D0C}, {0x00D0E, 0x00D10}, {0x00D12, 0x00D3A}, {0x00D3D, 0x00D3D},
    {0x00D4E, 0x00D4E}, {0x00D54, 0x00D56}, {0x00D5F, 0x00D61}, {0x00D7A, 0x00D7F},
    {0x00D85, 0x00D96}, {0x00D9A, 0x00DB1}, {0x00DB3, 0x00DBB}, {0x00DBD, 0x00DBD},
    {0x00DC0, 0x00DC6}, {0x00E01, 0x00E30}, {0x00E32, 0x00E33}, {0x00E40, 0x00E46},
    {0x00E81, 0x00E82}, {0x00E84, 0x00E84}, {0x00E86, 0x00E8A}, {0x00E8C, 0x00EA3},
    {0x00EA5, 0x00EA5}, {0x00EA7, 0x00EB0}, {0x00EB2, 0x00EB3}, {0x00EBD, 0x00EBD},
    {0x00EC0, 0x00EC4}, {0x00EC6, 0x00EC6}, {0x00EDC, 0x00EDF}, {0x00F00, 0x00F00},
    {0x00F40, 0x00F47}, {0x00F49, 0x00F6C}, {0x00F88, 0x00F8C}, {0x01000, 0x0102A},
    {0x0103F, 0x0103F}, {0x01050, 0x01055}, {0x0105A, 0x0105D}, {0x01061, 0x01061},
    {0x01065, 0x01066}, {0x0106E, 0x01070}, {0x01075, 0x01081}, {0x0108E, 0x0108E},
    {0x010A0, 0x010C5}, {0x010C7, 0x010C7}, {0x010CD, 0x010CD}, {0x010D0, 0x010FA},
    {0x010FC, 0x01248}, {0x0124A, 0x0124D}, {0x01250, 0x01256}, {0x01258, 0x01258},
    {0x0125A, 0x0125D}, {0x01260, 0x01288}, {0x0128A, 0x0128D}, {0x01290, 0x012B0},
    {0x012B2, 0x012B5}, {0x012B8, 0x012BE}, {0x012C0, 0x012C0}, {0x012C2, 0x012C5},
    {0x012C8, 0x012D6}, {0x012D8, 0x01310}, {0x01312, 0x01315}, {0x01318, 0x0135A},
    {0x01380, 0x0138F}, {0x013A0, 0x013F5}, {0x013F8, 0x013FD}, {0x01401, 0x0166C},
    {0x0166F, 0x0167F}, {0x01681, 0x0169A}, {0x016A0, 0x016EA}, {0x016F1, 0x016F8},
    {0x01700, 0x01711}, {0x0171F, 0x01731}, {0x01740, 0x01751}, {0x01760, 0x0176C},
    {0x0176E, 0x01770}, {0x01780, 0x017B3}, {0x017D7, 0x017D7}, {0x017DC, 0x017DC},
    {0x01820, 0x01878}, {0x01880, 0x01884}, {0x01887, 0x018A8}, {0x018AA, 0x018AA},
    {0x018B0, 0x018F5}, {0x01900, 0x0191E}, {0x01950, 0x0196D}, {0x01970, 0x01974},
    {0x01980, 0x019AB}, {0x019B0, 0x019C9}, {0x01A00, 0x01A16}, {0x01A20, 0x01A54},
    {0x01AA7, 0x01AA7}, {0x01B05, 0x01B33}, {0x01B45, 0x01B4C}, {0x01B83, 0x01BA0},
    {0x01BAE, 0x01BAF}, {0x01BBA, 0x01BE5}, {0x01C00, 0x01C23}, {0x01C4D, 0x01C4F},
    {0x01C5A, 0x01C7D}, {0x01C80, 0x01C8A}, {0x01C90, 0x01CBA}, {0x01CBD, 0x01CBF},
    {0x01CE9, 0x01CEC}, {0x01CEE, 0x01CF3}, {0x01CF5, 0x01CF6}, {0x01CFA, 0x01CFA},
    {0x01D00, 0x01DBF}, {0x01E00, 0x01F15}, {0x01F18, 0x01F1D}, {0x01F20, 0x01F45},
    {0x01F48, 0x01F4D}, {0x01F50, 0x01F57}, {0x01F59, 0x01F59}, {0x01F5B, 0x01F5B},
    {0x01F5D, 0x01F5D}, {0x01F5F, 0x01F7D}, {0x01F80, 0x01FB4}, {0x01FB6, 0x01FBC},
    {0x01FBE, 0x01FBE}, {0x01FC2, 0x01FC4}, {0x01FC6, 0x01FCC}, {0x01FD0, 0x01FD3},
    {0x01FD6, 0x01FDB}, {0x01FE0, 0x01FEC}, {0x01FF2, 0x01FF4}, {0x01FF6, 0x01FFC},
    {0x02071, 0x02071}, {0x0207F, 0x0207F}, {0x02090, 0x0209C}, {0x02102, 0x02102},
    {0x02107, 0x02107}, {0x0210A, 0x02113}, {0x02115, 0x02115}, {0x02119, 0x0211D},
    {0x02124, 0x02124}, {0x02126, 0x02126}, {0x02128, 0x02128}, {0x0212A, 0x0212D},
    {0x0212F, 0x02139}, {0x0213C, 0x0213F}, {0x02145, 0x02149}, {0x0214E, 0x0214E},
    {0x02183, 0x02184}, {0x02C00, 0x02CE4}, {0x02CEB, 0x02CEE}, {0x02CF2, 0x02CF3},
    {0x02D00, 0x02D25}, {0x02D27, 0x02D27}, {0x02D2D, 0x02D2D}, {0x02D30, 0x02D67},
    {0x02D6F, 0x02D6F}, {0x02D80, 0x02D96}, {0x02DA0, 0x02DA6}, {0x02DA8, 0x02DAE},
    {0x02DB0, 0x02DB6}, {0x02DB8, 0x02DBE}, {0x02DC0, 0x02DC6}, {0x02DC8, 0x02DCE},
    {0x02DD0, 0x02DD6}, {0x02DD8, 0x02DDE}, {0x02E2F, 0x02E2F}, {0x03005, 0x03006},
    {0x03031, 0x03035}, {0x0303B, 0x0303C}, {0x03041, 0x03096}, {0x0309D, 0x0309F},
    {0x030A1, 0x030FA}, {0x030FC, 0x030FF}, {0x03105, 0x0312F}, {0x03131, 0x0318E},
    {0x031A0, 0x031BF}, {0x031F0, 0x031FF}, {0x03400, 0x04DBF}, {0x04E00, 0x0A48C},
    {0x0A4D0, 0x0A4FD}, {0x0A500, 0x0A60C}, {0x0A610, 0x0A61F}, {0x0A62A, 0x0A62B},
    {0x0A640, 0x0A66E}, {0x0A67F, 0x0A69D}, {0x0A6A0, 0x0A6E5}, {0x0A717, 0x0A71F},
    {0x0A722, 0x0A788}, {0x0A78B, 0x0A7DC}, {0x0A7F1, 0x0A801}, {0x0A803, 0x0A805},
    {0x0A807, 0x0A80A}, {0x0A80C, 0x0A822}, {0x0A840, 0x0A873}, {0x0A882, 0x0A8B3},
    {0x0A8F2, 0x0A8F7}, {0x0A8FB, 0x0A8FB}, {0x0A8FD, 0x0A8FE}, {0x0A90A, 0x0A925},
    {0x0A930, 0x0A946}, {0x0A960, 0x0A97C}, {0x0A984, 0x0A9B2}, {0x0A9CF, 0x0A9CF},
    {0x0A9E0, 0x0A9E4}, {0x0A9E6, 0x0A9EF}, {0x0A9FA, 0x0A9FE}, {0x0AA00, 0x0AA28},
    {0x0AA40, 0x0AA42}, {0x0AA44, 0x0AA4B}, {0x0AA60, 0x0AA76}, {0x0AA7A, 0x0AA7A},
    {0x0AA7E, 0x0AAAF}, {0x0AAB1, 0x0AAB1}, {0x0AAB5, 0x0AAB6}, {0x0AAB9, 0x0AABD},
    {0x0AAC0, 0x0AAC0}, {0x0AAC2, 0x0AAC2}, {0x0AADB, 0x0AADD}, {0x0AAE0, 0x0AAEA},
    {0x0AAF2, 0x0AAF4}, {0x0AB01, 0x0AB06}, {0x0AB09, 0x0AB0E}, {0x0AB11, 0x0AB16},
    {0x0AB20, 0x0AB26}, {0x0AB28, 0x0AB2E}, {0x0AB30, 0x0AB5A}, {0x0AB5C, 0x0AB69},
    {0x0AB70, 0x0ABE2}, {0x0AC00, 0x0D7A3}, {0x0D7B0, 0x0D7C6}, {0x0D7CB, 0x0D7FB},
    {0x0F900, 0x0FA6D}, {0x0FA70, 0x0FAD9}, {0x0FB00, 0x0FB06}, {0x0FB13, 0x0FB17},
    {0x0FB1D, 0x0FB1D}, {0x0FB1F, 0x0FB28}, {0x0FB2A, 0x0FB36}, {0x0FB38, 0x0FB3C},
    {0x0FB3E, 0x0FB3E}, {0x0FB40, 0x0FB41}, {0x0FB43, 0x0FB44}, {0x0FB46, 0x0FBB1},
    {0x0FBD3, 0x0FD3D}, {0x0FD50, 0x0FD8F}, {0x0FD92, 0x0FDC7}, {0x0FDF0, 0x0FDFB},
    {0x0FE70, 0x0FE74}, {0x0FE76, 0x0FEFC}, {0x0FF21, 0x0FF3A}, {0x0FF41, 0x0FF5A},
    {0x0FF66, 0x0FFBE}, {0x0FFC2, 0x0FFC7}, {0x0FFCA, 0x0FFCF}, {0x0FFD2, 0x0FFD7},
    {0x0FFDA, 0x0FFDC}, {0x10000, 0x1000B}, {0x1000D, 0x10026}, {0x10028, 0x1003A},
    {0x1003C, 0x1003D}, {0x1003F, 0x1004D}, {0x10050, 0x1005D}, {0x10080, 0x100FA},
    {0x10280, 0x1029C}, {0x102A0, 0x102D0}, {0x10300, 0x1031F}, {0x1032D, 0x10340},
    {0x10342, 0x10349}, {0x10350, 0x10375}, {0x10380, 0x1039D}, {0x103A0, 0x103C3},
    {0x103C8, 0x103CF}, {0x10400, 0x1049D}, {0x104B0, 0x104D3}, {0x104D8, 0x104FB},
    {0x10500, 0x10527}, {0x10530, 0x10563}, {0x10570, 0x1057A}, {0x1057C, 0x1058A},
    {0x1058C, 0x10592}, {0x10594, 0x10595}, {0x10597, 0x105A1}, {0x105A3, 0x105B1},
    {0x105B3, 0x105B9}, {0x105BB, 0x105BC}, {0x105C0, 0x105F3}, {0x10600, 0x10736},
    {0x10740, 0x10755}, {0x10760, 0x10767}, {0x10780, 0x10785}, {0x10787, 0x107B0},
    {0x107B2, 0x107BA}, {0x10800, 0x10805}, {0x10808, 0x10808}, {0x1080A, 0x10835},
    {0x10837, 0x10838}, {0x1083C, 0x1083C}, {0x1083F, 0x10855}, {0x10860, 0x10876},
    {0x10880, 0x1089E}, {0x108E0, 0x108F2}, {0x108F4, 0x108F5}, {0x10900, 0x10915},
    {0x10920, 0x10939}, {0x10940, 0x10959}, {0x10980, 0x109B7}, {0x109BE, 0x109BF},
    {0x10A00, 0x10A00}, {0x10A10, 0x10A13}, {0x10A15, 0x10A17}, {0x10A19, 0x10A35},
    {0x10A60, 0x10A7C}, {0x10A80, 0x10A9C}, {0x10AC0, 0x10AC7}, {0x10AC9, 0x10AE4},
    {0x10B00, 0x10B35}, {0x10B40, 0x10B55}, {0x10B60, 0x10B72}, {0x10B80, 0x10B91},
    {0x10C00, 0x10C48}, {0x10C80, 0x10CB2}, {0x10CC0, 0x10CF2}, {0x10D00, 0x10D23},
    {0x10D4A, 0x10D65}, {0x10D6F, 0x10D85}, {0x10E80, 0x10EA9}, {0x10EB0, 0x10EB1},
    {0x10EC2, 0x10EC7}, {0x10F00, 0x10F1C}, {0x10F27, 0x10F27}, {0x10F30, 0x10F45},
    {0x10F70, 0x10F81}, {0x10FB0, 0x10FC4}, {0x10FE0, 0x10FF6}, {0x11003, 0x11037},
    {0x11071, 0x11072}, {0x11075, 0x11075}, {0x11083, 0x110AF}, {0x110D0, 0x110E8},
    {0x11103, 0x11126}, {0x11144, 0x11144}, {0x11147, 0x11147}, {0x11150, 0x11172},
    {0x11176, 0x11176}, {0x11183, 0x111B2}, {0x111C1, 0x111C4}, {0x111DA, 0x111DA},
    {0x111DC, 0x111DC}, {0x11200, 0x11211}, {0x11213, 0x1122B}, {0x1123F, 0x11240},
    {0x11280, 0x11286}, {0x11288, 0x11288}, {0x1128A, 0x1128D}, {0x1128F, 0x1129D},
    {0x1129F, 0x112A8}, {0x112B0, 0x112DE}, {0x11305, 0x1130C}, {0x1130F, 0x11310},
    {0x11313, 0x11328}, {0x1132A, 0x11330}, {0x11332, 0x11333}, {0x11335, 0x11339},
    {0x1133D, 0x1133D}, {0x11350, 0x11350}, {0x1135D, 0x11361}, {0x11380, 0x11389},
    {0x1138B, 0x1138B}, {0x1138E, 0x1138E}, {0x11390, 0x113B5}, {0x113B7, 0x113B7},
    {0x113D1, 0x113D1}, {0x113D3, 0x113D3}, {0x11400, 0x11434}, {0x11447, 0x1144A},
    {0x1145F, 0x11461}, {0x11480, 0x114AF}, {0x114C4, 0x114C5}, {0x114C7, 0x114C7},
    {0x11580, 0x115AE}, {0x115D8, 0x115DB}, {0x11600, 0x1162F}, {0x11644, 0x11644},
    {0x11680, 0x116AA}, {0x116B8, 0x116B8}, {0x11700, 0x1171A}, {0x11740, 0x11746},
    {0x11800, 0x1182B}, {0x118A0, 0x118DF}, {0x118FF, 0x11906}, {0x11909, 0x11909},
    {0x1190C, 0x11913}, {0x11915, 0x11916}, {0x11918, 0x1192F}, {0x1193F, 0x1193F},
    {0x11941, 0x11941}, {0x119A0, 0x119A7}, {0x119AA, 0x119D0}, {0x119E1, 0x119E1},
    {0x119E3, 0x119E3}, {0x11A00, 0x11A00}, {0x11A0B, 0x11A32}, {0x11A3A, 0x11A3A},
    {0x11A50, 0x11A50}, {0x11A5C, 0x11A89}, {0x11A9D, 0x11A9D}, {0x11AB0, 0x11AF8},
    {0x11BC0, 0x11BE0}, {0x11C00, 0x11C08}, {0x11C0A, 0x11C2E}, {0x11C40, 0x11C40},
    {0x11C72, 0x11C8F}, {0x11D00, 0x11D06}, {0x11D08, 0x11D09}, {0x11D0B, 0x11D30},
    {0x11D46, 0x11D46}, {0x11D60, 0x11D65}, {0x11D67, 0x11D68}, {0x11D6A, 0x11D89},
    {0x11D98, 0x11D98}, {0x11DB0, 0x11DDB}, {0x11EE0, 0x11EF2}, {0x11F02, 0x11F02},
    {0x11F04, 0x11F10}, {0x11F12, 0x11F33}, {0x11FB0, 0x11FB0}, {0x12000, 0x12399},
    {0x12480, 0x12543}, {0x12F90, 0x12FF0}, {0x13000, 0x1342F}, {0x13441, 0x13446},
    {0x13460, 0x143FA}, {0x14400, 0x14646}, {0x16100, 0x1611D}, {0x16800, 0x16A38},
    {0x16A40, 0x16A5E}, {0x16A70, 0x16ABE}, {0x16AD0, 0x16AED}, {0x16B00, 0x16B2F},
    {0x16B40, 0x16B43}, {0x16B63, 0x16B77}, {0x16B7D, 0x16B8F}, {0x16D40, 0x16D6C},
    {0x16E40, 0x16E7F}, {0x16EA0, 0x16EB8}, {0x16EBB, 0x16ED3}, {0x16F00, 0x16F4A},
    {0x16F50, 0x16F50}, {0x16F93, 0x16F9F}, {0x16FE0, 0x16FE1}, {0x16FE3, 0x16FE3},
    {0x16FF2, 0x16FF3}, {0x17000, 0x18CD5}, {0x18CFF, 0x18D1E}, {0x18D80, 0x18DF2},
    {0x1AFF0, 0x1AFF3}, {0x1AFF5, 0x1AFFB}, {0x1AFFD, 0x1AFFE}, {0x1B000, 0x1B122},
    {0x1B132, 0x1B132}, {0x1B150, 0x1B152}, {0x1B155, 0x1B155}, {0x1B164, 0x1B167},
    {0x1B170, 0x1B2FB}, {0x1BC00, 0x1BC6A}, {0x1BC70, 0x1BC7C}, {0x1BC80, 0x1BC88},
    {0x1BC90, 0x1BC99}, {0x1D400, 0x1D454}, {0x1D456, 0x1D49C}, {0x1D49E, 0x1D49F},
    {0x1D4A2, 0x1D4A2}, {0x1D4A5, 0x1D4A6}, {0x1D4A9, 0x1D4AC}, {0x1D4AE, 0x1D4B9},
    {0x1D4BB, 0x1D4BB}, {0x1D4BD, 0x1D4C3}, {0x1D4C5, 0x1D505}, {0x1D507, 0x1D50A},
    {0x1D50D, 0x1D514}, {0x1D516, 0x1D51C}, {0x1D51E, 0x1D539}, {0x1D53B, 0x1D53E},
    {0x1D540, 0x1D544}, {0x1D546, 0x1D546}, {0x1D54A, 0x1D550}, {0x1D552, 0x1D6A5},
    {0x1D6A8, 0x1D6C0}, {0x1D6C2, 0x1D6DA}, {0x1D6DC, 0x1D6FA}, {0x1D6FC, 0x1D714},
    {0x1D716, 0x1D734}, {0x1D736, 0x1D74E}, {0x1D750, 0x1D76E}, {0x1D770, 0x1D788},
    {0x1D78A, 0x1D7A8}, {0x1D7AA, 0x1D7C2}, {0x1D7C4, 0x1D7CB}, {0x1DF00, 0x1DF1E},
    {0x1DF25, 0x1DF2A}, {0x1E030, 0x1E06D}, {0x1E100, 0x1E12C}, {0x1E137, 0x1E13D},
    {0x1E14E, 0x1E14E}, {0x1E290, 0x1E2AD}, {0x1E2C0, 0x1E2EB}, {0x1E4D0, 0x1E4EB},
    {0x1E5D0, 0x1E5ED}, {0x1E5F0, 0x1E5F0}, {0x1E6C0, 0x1E6DE}, {0x1E6E0, 0x1E6E2},
    {0x1E6E4, 0x1E6E5}, {0x1E6E7, 0x1E6ED}, {0x1E6F0, 0x1E6F4}, {0x1E6FE, 0x1E6FF},
    {0x1E7E0, 0x1E7E6}, {0x1E7E8, 0x1E7EB}, {0x1E7ED, 0x1E7EE}, {0x1E7F0, 0x1E7FE},
    {0x1E800, 0x1E8C4}, {0x1E900, 0x1E943}, {0x1E94B, 0x1E94B}, {0x1EE00, 0x1EE03},
    {0x1EE05, 0x1EE1F}, {0x1EE21, 0x1EE22}, {0x1EE24, 0x1EE24}, {0x1EE27, 0x1EE27},
    {0x1EE29, 0x1EE32}, {0x1EE34, 0x1EE37}, {0x1EE39, 0x1EE39}, {0x1EE3B, 0x1EE3B},
    {0x1EE42, 0x1EE42}, {0x1EE47, 0x1EE47}, {0x1EE49, 0x1EE49}, {0x1EE4B, 0x1EE4B},
    {0x1EE4D, 0x1EE4F}, {0x1EE51, 0x1EE52}, {0x1EE54, 0x1EE54}, {0x1EE57, 0x1EE57},
    {0x1EE59, 0x1EE59}, {0x1EE5B, 0x1EE5B}, {0x1EE5D, 0x1EE5D}, {0x1EE5F, 0x1EE5F},
    {0x1EE61, 0x1EE62}, {0x1EE64, 0x1EE64}, {0x1EE67, 0x1EE6A}, {0x1EE6C, 0x1EE72},
    {0x1EE74, 0x1EE77}, {0x1EE79, 0x1EE7C}, {0x1EE7E, 0x1EE7E}, {0x1EE80, 0x1EE89},
    {0x1EE8B, 0x1EE9B}, {0x1EEA1, 0x1EEA3}, {0x1EEA5, 0x1EEA9}, {0x1EEAB, 0x1EEBB},
    {0x20000, 0x2A6DF}, {0x2A700, 0x2B81D}, {0x2B820, 0x2CEAD}, {0x2CEB0, 0x2EBE0},
    {0x2EBF0, 0x2EE5D}, {0x2F800, 0x2FA1D}, {0x30000, 0x3134A}, {0x31350, 0x33479},
};

static const q4_urange Q4_UNI_MARK[327] = {
    {0x00300, 0x0036F}, {0x00483, 0x00489}, {0x00591, 0x005BD}, {0x005BF, 0x005BF},
    {0x005C1, 0x005C2}, {0x005C4, 0x005C5}, {0x005C7, 0x005C7}, {0x00610, 0x0061A},
    {0x0064B, 0x0065F}, {0x00670, 0x00670}, {0x006D6, 0x006DC}, {0x006DF, 0x006E4},
    {0x006E7, 0x006E8}, {0x006EA, 0x006ED}, {0x00711, 0x00711}, {0x00730, 0x0074A},
    {0x007A6, 0x007B0}, {0x007EB, 0x007F3}, {0x007FD, 0x007FD}, {0x00816, 0x00819},
    {0x0081B, 0x00823}, {0x00825, 0x00827}, {0x00829, 0x0082D}, {0x00859, 0x0085B},
    {0x00897, 0x0089F}, {0x008CA, 0x008E1}, {0x008E3, 0x00903}, {0x0093A, 0x0093C},
    {0x0093E, 0x0094F}, {0x00951, 0x00957}, {0x00962, 0x00963}, {0x00981, 0x00983},
    {0x009BC, 0x009BC}, {0x009BE, 0x009C4}, {0x009C7, 0x009C8}, {0x009CB, 0x009CD},
    {0x009D7, 0x009D7}, {0x009E2, 0x009E3}, {0x009FE, 0x009FE}, {0x00A01, 0x00A03},
    {0x00A3C, 0x00A3C}, {0x00A3E, 0x00A42}, {0x00A47, 0x00A48}, {0x00A4B, 0x00A4D},
    {0x00A51, 0x00A51}, {0x00A70, 0x00A71}, {0x00A75, 0x00A75}, {0x00A81, 0x00A83},
    {0x00ABC, 0x00ABC}, {0x00ABE, 0x00AC5}, {0x00AC7, 0x00AC9}, {0x00ACB, 0x00ACD},
    {0x00AE2, 0x00AE3}, {0x00AFA, 0x00AFF}, {0x00B01, 0x00B03}, {0x00B3C, 0x00B3C},
    {0x00B3E, 0x00B44}, {0x00B47, 0x00B48}, {0x00B4B, 0x00B4D}, {0x00B55, 0x00B57},
    {0x00B62, 0x00B63}, {0x00B82, 0x00B82}, {0x00BBE, 0x00BC2}, {0x00BC6, 0x00BC8},
    {0x00BCA, 0x00BCD}, {0x00BD7, 0x00BD7}, {0x00C00, 0x00C04}, {0x00C3C, 0x00C3C},
    {0x00C3E, 0x00C44}, {0x00C46, 0x00C48}, {0x00C4A, 0x00C4D}, {0x00C55, 0x00C56},
    {0x00C62, 0x00C63}, {0x00C81, 0x00C83}, {0x00CBC, 0x00CBC}, {0x00CBE, 0x00CC4},
    {0x00CC6, 0x00CC8}, {0x00CCA, 0x00CCD}, {0x00CD5, 0x00CD6}, {0x00CE2, 0x00CE3},
    {0x00CF3, 0x00CF3}, {0x00D00, 0x00D03}, {0x00D3B, 0x00D3C}, {0x00D3E, 0x00D44},
    {0x00D46, 0x00D48}, {0x00D4A, 0x00D4D}, {0x00D57, 0x00D57}, {0x00D62, 0x00D63},
    {0x00D81, 0x00D83}, {0x00DCA, 0x00DCA}, {0x00DCF, 0x00DD4}, {0x00DD6, 0x00DD6},
    {0x00DD8, 0x00DDF}, {0x00DF2, 0x00DF3}, {0x00E31, 0x00E31}, {0x00E34, 0x00E3A},
    {0x00E47, 0x00E4E}, {0x00EB1, 0x00EB1}, {0x00EB4, 0x00EBC}, {0x00EC8, 0x00ECE},
    {0x00F18, 0x00F19}, {0x00F35, 0x00F35}, {0x00F37, 0x00F37}, {0x00F39, 0x00F39},
    {0x00F3E, 0x00F3F}, {0x00F71, 0x00F84}, {0x00F86, 0x00F87}, {0x00F8D, 0x00F97},
    {0x00F99, 0x00FBC}, {0x00FC6, 0x00FC6}, {0x0102B, 0x0103E}, {0x01056, 0x01059},
    {0x0105E, 0x01060}, {0x01062, 0x01064}, {0x01067, 0x0106D}, {0x01071, 0x01074},
    {0x01082, 0x0108D}, {0x0108F, 0x0108F}, {0x0109A, 0x0109D}, {0x0135D, 0x0135F},
    {0x01712, 0x01715}, {0x01732, 0x01734}, {0x01752, 0x01753}, {0x01772, 0x01773},
    {0x017B4, 0x017D3}, {0x017DD, 0x017DD}, {0x0180B, 0x0180D}, {0x0180F, 0x0180F},
    {0x01885, 0x01886}, {0x018A9, 0x018A9}, {0x01920, 0x0192B}, {0x01930, 0x0193B},
    {0x01A17, 0x01A1B}, {0x01A55, 0x01A5E}, {0x01A60, 0x01A7C}, {0x01A7F, 0x01A7F},
    {0x01AB0, 0x01ADD}, {0x01AE0, 0x01AEB}, {0x01B00, 0x01B04}, {0x01B34, 0x01B44},
    {0x01B6B, 0x01B73}, {0x01B80, 0x01B82}, {0x01BA1, 0x01BAD}, {0x01BE6, 0x01BF3},
    {0x01C24, 0x01C37}, {0x01CD0, 0x01CD2}, {0x01CD4, 0x01CE8}, {0x01CED, 0x01CED},
    {0x01CF4, 0x01CF4}, {0x01CF7, 0x01CF9}, {0x01DC0, 0x01DFF}, {0x020D0, 0x020F0},
    {0x02CEF, 0x02CF1}, {0x02D7F, 0x02D7F}, {0x02DE0, 0x02DFF}, {0x0302A, 0x0302F},
    {0x03099, 0x0309A}, {0x0A66F, 0x0A672}, {0x0A674, 0x0A67D}, {0x0A69E, 0x0A69F},
    {0x0A6F0, 0x0A6F1}, {0x0A802, 0x0A802}, {0x0A806, 0x0A806}, {0x0A80B, 0x0A80B},
    {0x0A823, 0x0A827}, {0x0A82C, 0x0A82C}, {0x0A880, 0x0A881}, {0x0A8B4, 0x0A8C5},
    {0x0A8E0, 0x0A8F1}, {0x0A8FF, 0x0A8FF}, {0x0A926, 0x0A92D}, {0x0A947, 0x0A953},
    {0x0A980, 0x0A983}, {0x0A9B3, 0x0A9C0}, {0x0A9E5, 0x0A9E5}, {0x0AA29, 0x0AA36},
    {0x0AA43, 0x0AA43}, {0x0AA4C, 0x0AA4D}, {0x0AA7B, 0x0AA7D}, {0x0AAB0, 0x0AAB0},
    {0x0AAB2, 0x0AAB4}, {0x0AAB7, 0x0AAB8}, {0x0AABE, 0x0AABF}, {0x0AAC1, 0x0AAC1},
    {0x0AAEB, 0x0AAEF}, {0x0AAF5, 0x0AAF6}, {0x0ABE3, 0x0ABEA}, {0x0ABEC, 0x0ABED},
    {0x0FB1E, 0x0FB1E}, {0x0FE00, 0x0FE0F}, {0x0FE20, 0x0FE2F}, {0x101FD, 0x101FD},
    {0x102E0, 0x102E0}, {0x10376, 0x1037A}, {0x10A01, 0x10A03}, {0x10A05, 0x10A06},
    {0x10A0C, 0x10A0F}, {0x10A38, 0x10A3A}, {0x10A3F, 0x10A3F}, {0x10AE5, 0x10AE6},
    {0x10D24, 0x10D27}, {0x10D69, 0x10D6D}, {0x10EAB, 0x10EAC}, {0x10EFA, 0x10EFF},
    {0x10F46, 0x10F50}, {0x10F82, 0x10F85}, {0x11000, 0x11002}, {0x11038, 0x11046},
    {0x11070, 0x11070}, {0x11073, 0x11074}, {0x1107F, 0x11082}, {0x110B0, 0x110BA},
    {0x110C2, 0x110C2}, {0x11100, 0x11102}, {0x11127, 0x11134}, {0x11145, 0x11146},
    {0x11173, 0x11173}, {0x11180, 0x11182}, {0x111B3, 0x111C0}, {0x111C9, 0x111CC},
    {0x111CE, 0x111CF}, {0x1122C, 0x11237}, {0x1123E, 0x1123E}, {0x11241, 0x11241},
    {0x112DF, 0x112EA}, {0x11300, 0x11303}, {0x1133B, 0x1133C}, {0x1133E, 0x11344},
    {0x11347, 0x11348}, {0x1134B, 0x1134D}, {0x11357, 0x11357}, {0x11362, 0x11363},
    {0x11366, 0x1136C}, {0x11370, 0x11374}, {0x113B8, 0x113C0}, {0x113C2, 0x113C2},
    {0x113C5, 0x113C5}, {0x113C7, 0x113CA}, {0x113CC, 0x113D0}, {0x113D2, 0x113D2},
    {0x113E1, 0x113E2}, {0x11435, 0x11446}, {0x1145E, 0x1145E}, {0x114B0, 0x114C3},
    {0x115AF, 0x115B5}, {0x115B8, 0x115C0}, {0x115DC, 0x115DD}, {0x11630, 0x11640},
    {0x116AB, 0x116B7}, {0x1171D, 0x1172B}, {0x1182C, 0x1183A}, {0x11930, 0x11935},
    {0x11937, 0x11938}, {0x1193B, 0x1193E}, {0x11940, 0x11940}, {0x11942, 0x11943},
    {0x119D1, 0x119D7}, {0x119DA, 0x119E0}, {0x119E4, 0x119E4}, {0x11A01, 0x11A0A},
    {0x11A33, 0x11A39}, {0x11A3B, 0x11A3E}, {0x11A47, 0x11A47}, {0x11A51, 0x11A5B},
    {0x11A8A, 0x11A99}, {0x11B60, 0x11B67}, {0x11C2F, 0x11C36}, {0x11C38, 0x11C3F},
    {0x11C92, 0x11CA7}, {0x11CA9, 0x11CB6}, {0x11D31, 0x11D36}, {0x11D3A, 0x11D3A},
    {0x11D3C, 0x11D3D}, {0x11D3F, 0x11D45}, {0x11D47, 0x11D47}, {0x11D8A, 0x11D8E},
    {0x11D90, 0x11D91}, {0x11D93, 0x11D97}, {0x11EF3, 0x11EF6}, {0x11F00, 0x11F01},
    {0x11F03, 0x11F03}, {0x11F34, 0x11F3A}, {0x11F3E, 0x11F42}, {0x11F5A, 0x11F5A},
    {0x13440, 0x13440}, {0x13447, 0x13455}, {0x1611E, 0x1612F}, {0x16AF0, 0x16AF4},
    {0x16B30, 0x16B36}, {0x16F4F, 0x16F4F}, {0x16F51, 0x16F87}, {0x16F8F, 0x16F92},
    {0x16FE4, 0x16FE4}, {0x16FF0, 0x16FF1}, {0x1BC9D, 0x1BC9E}, {0x1CF00, 0x1CF2D},
    {0x1CF30, 0x1CF46}, {0x1D165, 0x1D169}, {0x1D16D, 0x1D172}, {0x1D17B, 0x1D182},
    {0x1D185, 0x1D18B}, {0x1D1AA, 0x1D1AD}, {0x1D242, 0x1D244}, {0x1DA00, 0x1DA36},
    {0x1DA3B, 0x1DA6C}, {0x1DA75, 0x1DA75}, {0x1DA84, 0x1DA84}, {0x1DA9B, 0x1DA9F},
    {0x1DAA1, 0x1DAAF}, {0x1E000, 0x1E006}, {0x1E008, 0x1E018}, {0x1E01B, 0x1E021},
    {0x1E023, 0x1E024}, {0x1E026, 0x1E02A}, {0x1E08F, 0x1E08F}, {0x1E130, 0x1E136},
    {0x1E2AE, 0x1E2AE}, {0x1E2EC, 0x1E2EF}, {0x1E4EC, 0x1E4EF}, {0x1E5EE, 0x1E5EF},
    {0x1E6E3, 0x1E6E3}, {0x1E6E6, 0x1E6E6}, {0x1E6EE, 0x1E6EF}, {0x1E6F5, 0x1E6F5},
    {0x1E8D0, 0x1E8D6}, {0x1E944, 0x1E94A}, {0xE0100, 0xE01EF},
};

static const q4_urange Q4_UNI_NUMBER[146] = {
    {0x00030, 0x00039}, {0x000B2, 0x000B3}, {0x000B9, 0x000B9}, {0x000BC, 0x000BE},
    {0x00660, 0x00669}, {0x006F0, 0x006F9}, {0x007C0, 0x007C9}, {0x00966, 0x0096F},
    {0x009E6, 0x009EF}, {0x009F4, 0x009F9}, {0x00A66, 0x00A6F}, {0x00AE6, 0x00AEF},
    {0x00B66, 0x00B6F}, {0x00B72, 0x00B77}, {0x00BE6, 0x00BF2}, {0x00C66, 0x00C6F},
    {0x00C78, 0x00C7E}, {0x00CE6, 0x00CEF}, {0x00D58, 0x00D5E}, {0x00D66, 0x00D78},
    {0x00DE6, 0x00DEF}, {0x00E50, 0x00E59}, {0x00ED0, 0x00ED9}, {0x00F20, 0x00F33},
    {0x01040, 0x01049}, {0x01090, 0x01099}, {0x01369, 0x0137C}, {0x016EE, 0x016F0},
    {0x017E0, 0x017E9}, {0x017F0, 0x017F9}, {0x01810, 0x01819}, {0x01946, 0x0194F},
    {0x019D0, 0x019DA}, {0x01A80, 0x01A89}, {0x01A90, 0x01A99}, {0x01B50, 0x01B59},
    {0x01BB0, 0x01BB9}, {0x01C40, 0x01C49}, {0x01C50, 0x01C59}, {0x02070, 0x02070},
    {0x02074, 0x02079}, {0x02080, 0x02089}, {0x02150, 0x02182}, {0x02185, 0x02189},
    {0x02460, 0x0249B}, {0x024EA, 0x024FF}, {0x02776, 0x02793}, {0x02CFD, 0x02CFD},
    {0x03007, 0x03007}, {0x03021, 0x03029}, {0x03038, 0x0303A}, {0x03192, 0x03195},
    {0x03220, 0x03229}, {0x03248, 0x0324F}, {0x03251, 0x0325F}, {0x03280, 0x03289},
    {0x032B1, 0x032BF}, {0x0A620, 0x0A629}, {0x0A6E6, 0x0A6EF}, {0x0A830, 0x0A835},
    {0x0A8D0, 0x0A8D9}, {0x0A900, 0x0A909}, {0x0A9D0, 0x0A9D9}, {0x0A9F0, 0x0A9F9},
    {0x0AA50, 0x0AA59}, {0x0ABF0, 0x0ABF9}, {0x0FF10, 0x0FF19}, {0x10107, 0x10133},
    {0x10140, 0x10178}, {0x1018A, 0x1018B}, {0x102E1, 0x102FB}, {0x10320, 0x10323},
    {0x10341, 0x10341}, {0x1034A, 0x1034A}, {0x103D1, 0x103D5}, {0x104A0, 0x104A9},
    {0x10858, 0x1085F}, {0x10879, 0x1087F}, {0x108A7, 0x108AF}, {0x108FB, 0x108FF},
    {0x10916, 0x1091B}, {0x109BC, 0x109BD}, {0x109C0, 0x109CF}, {0x109D2, 0x109FF},
    {0x10A40, 0x10A48}, {0x10A7D, 0x10A7E}, {0x10A9D, 0x10A9F}, {0x10AEB, 0x10AEF},
    {0x10B58, 0x10B5F}, {0x10B78, 0x10B7F}, {0x10BA9, 0x10BAF}, {0x10CFA, 0x10CFF},
    {0x10D30, 0x10D39}, {0x10D40, 0x10D49}, {0x10E60, 0x10E7E}, {0x10F1D, 0x10F26},
    {0x10F51, 0x10F54}, {0x10FC5, 0x10FCB}, {0x11052, 0x1106F}, {0x110F0, 0x110F9},
    {0x11136, 0x1113F}, {0x111D0, 0x111D9}, {0x111E1, 0x111F4}, {0x112F0, 0x112F9},
    {0x11450, 0x11459}, {0x114D0, 0x114D9}, {0x11650, 0x11659}, {0x116C0, 0x116C9},
    {0x116D0, 0x116E3}, {0x11730, 0x1173B}, {0x118E0, 0x118F2}, {0x11950, 0x11959},
    {0x11BF0, 0x11BF9}, {0x11C50, 0x11C6C}, {0x11D50, 0x11D59}, {0x11DA0, 0x11DA9},
    {0x11DE0, 0x11DE9}, {0x11F50, 0x11F59}, {0x11FC0, 0x11FD4}, {0x12400, 0x1246E},
    {0x16130, 0x16139}, {0x16A60, 0x16A69}, {0x16AC0, 0x16AC9}, {0x16B50, 0x16B59},
    {0x16B5B, 0x16B61}, {0x16D70, 0x16D79}, {0x16E80, 0x16E96}, {0x16FF4, 0x16FF6},
    {0x1CCF0, 0x1CCF9}, {0x1D2C0, 0x1D2D3}, {0x1D2E0, 0x1D2F3}, {0x1D360, 0x1D378},
    {0x1D7CE, 0x1D7FF}, {0x1E140, 0x1E149}, {0x1E2F0, 0x1E2F9}, {0x1E4F0, 0x1E4F9},
    {0x1E5F1, 0x1E5FA}, {0x1E8C7, 0x1E8CF}, {0x1E950, 0x1E959}, {0x1EC71, 0x1ECAB},
    {0x1ECAD, 0x1ECAF}, {0x1ECB1, 0x1ECB4}, {0x1ED01, 0x1ED2D}, {0x1ED2F, 0x1ED3D},
    {0x1F100, 0x1F10C}, {0x1FBF0, 0x1FBF9},
};
/* END UNICODE TABLES */

enum { TT_NORMAL = 1, TT_UNKNOWN = 2, TT_CONTROL = 3, TT_USER = 4, TT_UNUSED = 5, TT_BYTE = 6 };

typedef struct { uint64_t key; int32_t rank; int32_t merged; } merge_slot;   /* key 0 = empty */

struct q4_vocab {
    bool tekken;
    struct ds4_engine *encoder; /* Preso in prestito per la segmentazione Tekken. */
    q4_arena  arena;
    int32_t   n;
    const char **text;          /* token text as stored in the GGUF */
    uint32_t  *text_len;
    uint8_t   *type;
    const char **bytes;         /* decoded bytes */
    uint32_t  *bytes_len;

    int32_t   *str_slot;        /* string -> id, open addressing, -1 = empty */
    uint64_t   str_mask;

    merge_slot *merge;
    uint64_t    merge_mask;

    int32_t    byte_tok[256];   /* id of the single-character token of each byte */

    int32_t   *special;         /* control/user tokens, longest first */
    int        n_special;
    uint8_t    special_first[256];   /* first bytes of the specials */
};

/* ----------------------------------------------------------------- unicode */

/* Binary search of cp in n sorted, disjoint ranges. */
static bool in_ranges(const q4_urange *r, size_t n, uint32_t cp) {
    size_t lo = 0, hi = n;
    while (lo < hi) {
        const size_t mid = (lo + hi) / 2;
        if (cp < r[mid].lo) hi = mid;
        else if (cp > r[mid].hi) lo = mid + 1;
        else return true;
    }
    return false;
}

#define NELEM(a) (sizeof(a) / sizeof((a)[0]))

/* The character classes of the regex as bits, so that a class such as
 * [^\s\p{L}\p{M}\p{N}] is one mask test: C_L letter, C_M mark, C_N number,
 * C_S white space (\s). */
enum { C_L = 1, C_M = 2, C_N = 4, C_S = 8 };

static uint8_t ascii_class[128];

/* The classes of ASCII in a table, filled once (q4_vocab_load), so that the
 * common characters skip the range searches. */
static void ascii_class_init(void) {
    for (int c = 0; c < 128; c++) {
        uint8_t f = 0;
        if ((unsigned) ((c | 0x20) - 'a') <= 'z' - 'a') f |= C_L;          /* HD 4-1 range check */
        if ((unsigned) (c - '0') <= 9) f |= C_N;
        if (c == ' ' || (unsigned) (c - '\t') <= '\r' - '\t') f |= C_S;
        ascii_class[c] = f;
    }
}

/* \s: the codepoints with Unicode's White_Space property. */
static bool is_space_cp(uint32_t cp) {
    switch (cp) {
        case 0x09: case 0x0A: case 0x0B: case 0x0C: case 0x0D: case 0x20: case 0x85: case 0xA0:
        case 0x1680: case 0x2028: case 0x2029: case 0x202F: case 0x205F: case 0x3000:
            return true;
        default:
            return cp >= 0x2000 && cp <= 0x200A;
    }
}

/* The class bits of a codepoint: at most one of L, M and N (they are
 * general categories), and C_S besides. */
static uint8_t cp_class(uint32_t cp) {
    if (cp < 128) return ascii_class[cp];
    uint8_t f = 0;
    if (in_ranges(Q4_UNI_LETTER, NELEM(Q4_UNI_LETTER), cp)) f |= C_L;
    else if (in_ranges(Q4_UNI_MARK, NELEM(Q4_UNI_MARK), cp)) f |= C_M;
    else if (in_ranges(Q4_UNI_NUMBER, NELEM(Q4_UNI_NUMBER), cp)) f |= C_N;
    if (is_space_cp(cp)) f |= C_S;
    return f;
}

/* Decode one UTF-8 sequence; invalid bytes decode as themselves (one byte). */
static uint32_t utf8_next(const unsigned char *s, size_t len, size_t *adv) {
    const unsigned c = s[0];
    if (c < 0x80) { *adv = 1; return c; }
    const int n = c >= 0xF0 ? 4 : c >= 0xE0 ? 3 : c >= 0xC0 ? 2 : 1;
    if (n == 1 || (size_t) n > len) { *adv = 1; return c; }
    uint32_t cp = c & (0x7F >> n);
    for (int i = 1; i < n; i++) {
        if ((s[i] & 0xC0) != 0x80) { *adv = 1; return c; }
        cp = (cp << 6) | (s[i] & 0x3F);
    }
    *adv = (size_t) n;
    return cp;
}

/* cp in UTF-8 at out (up to 4 bytes); returns the number written. */
static size_t utf8_put(uint32_t cp, char *out) {
    if (cp < 0x80) { out[0] = (char) cp; return 1; }
    if (cp < 0x800) { out[0] = (char) (0xC0 | (cp >> 6)); out[1] = (char) (0x80 | (cp & 0x3F)); return 2; }
    if (cp < 0x10000) {
        out[0] = (char) (0xE0 | (cp >> 12)); out[1] = (char) (0x80 | ((cp >> 6) & 0x3F));
        out[2] = (char) (0x80 | (cp & 0x3F)); return 3;
    }
    out[0] = (char) (0xF0 | (cp >> 18)); out[1] = (char) (0x80 | ((cp >> 12) & 0x3F));
    out[2] = (char) (0x80 | ((cp >> 6) & 0x3F)); out[3] = (char) (0x80 | (cp & 0x3F));
    return 4;
}

/* GPT-2 byte <-> printable codepoint map. */
static uint32_t byte_cp[256];
static int16_t  cp_byte[512];

/* Byte-level BPE writes every byte as a printable character: the 188
 * printable bytes ('!'..'~', 0xA1..0xAC, 0xAE..0xFF) stand for themselves
 * and the other 68 take U+0100 onwards, in order. The token texts of the
 * GGUF are in that alphabet; cp_byte inverts the map (-1: not a byte's
 * character). */
static void byte_map_init(void) {
    int n = 0;
    for (int b = 0; b < 256; b++) {
        const bool keep = (b >= '!' && b <= '~') || (b >= 0xA1 && b <= 0xAC) || (b >= 0xAE && b <= 0xFF);
        byte_cp[b] = keep ? (uint32_t) b : (uint32_t) (256 + n++);
    }
    for (int i = 0; i < 512; i++) cp_byte[i] = -1;
    for (int b = 0; b < 256; b++) cp_byte[byte_cp[b]] = (int16_t) b;
}

/* ------------------------------------------------------------------ hashes */

static uint64_t hash_bytes(const char *s, size_t n) {     /* FNV-1a 64 */
    uint64_t h = 0xcbf29ce484222325ull;
    for (size_t i = 0; i < n; i++) { h ^= (unsigned char) s[i]; h *= 0x100000001b3ull; }
    return h;
}

static uint64_t hash_pair(uint64_t key) {                   /* Fibonacci multiply-shift */
    return (key * 0x9E3779B97F4A7C15ull) ^ (key >> 29);
}

/* The id of the token whose text is the n bytes at s, -1 if none. Linear
 * probing: the table has at least twice as many slots as tokens
 * (q4_vocab_load), so a probe always ends at an empty slot. */
static int32_t find_len(const q4_vocab *v, const char *s, size_t n) {
    for (uint64_t i = hash_bytes(s, n) & v->str_mask;; i = (i + 1) & v->str_mask) {
        const int32_t id = v->str_slot[i];
        if (id < 0) return -1;
        if (v->text_len[id] == n && memcmp(v->text[id], s, n) == 0) return id;
    }
}

int32_t q4_vocab_find(const q4_vocab *v, const char *text) {
    return find_len(v, text, strlen(text));
}

/* The merge of the adjacent pair (a, b), its rank and the merged id; NULL
 * when the pair does not merge. */
static const merge_slot *merge_find(const q4_vocab *v, int32_t a, int32_t b) {
    const uint64_t key = ((uint64_t) (uint32_t) a << 32 | (uint32_t) b) + 1;   /* never 0 */
    for (uint64_t i = hash_pair(key) & v->merge_mask;; i = (i + 1) & v->merge_mask) {
        const merge_slot *s = &v->merge[i];
        if (s->key == key) return s;
        if (s->key == 0) return NULL;
    }
}

/* -------------------------------------------------------------------- load */

/* The tokenizer from the GGUF's tokenizer.ggml arrays: token texts, types
 * and merges. Everything but the merge table lives in the vocab's arena.
 * NULL, with a message, when the file has no BPE vocabulary; the result is
 * owned by the caller (q4_vocab_free). The first call fills the static
 * class and byte tables, unlocked: it must not race with another. */
static q4_vocab *load_vocab(const struct gguf_context *g, struct ds4_engine *encoder) {
    static bool init;
    if (!init) { ascii_class_init(); byte_map_init(); init = true; }

    const int64_t kt = gguf_find_key(g, "tokenizer.ggml.tokens");
    const int64_t ky = gguf_find_key(g, "tokenizer.ggml.token_type");
    const int64_t km = gguf_find_key(g, "tokenizer.ggml.merges");
    const bool tekken = encoder != NULL;
    if (kt < 0 || (!tekken && km < 0)) { q4_log("q4: GGUF has no BPE vocabulary"); return NULL; }

    q4_vocab *v = calloc(1, sizeof *v);
    if (!v) return NULL;
    q4_arena_init(&v->arena, (size_t) 8 << 20);
    q4_arena *a = &v->arena;

    v->tekken = tekken;
    v->encoder = encoder;
    const uint32_t controls = tekken ? get_u32(g, "tokenizer.ggml.tekken_special_count") : 0;
    v->n = (int32_t) gguf_get_arr_n(g, kt);
    if (v->n < 1 || controls > (uint32_t)v->n) q4_die("invalid vocabulary size");
    v->text      = q4_arena_alloc(a, (size_t) v->n * sizeof *v->text, 8);
    v->text_len  = q4_arena_alloc(a, (size_t) v->n * sizeof *v->text_len, 4);
    v->type      = q4_arena_alloc(a, (size_t) v->n, 1);
    v->bytes     = q4_arena_alloc(a, (size_t) v->n * sizeof *v->bytes, 8);
    v->bytes_len = q4_arena_alloc(a, (size_t) v->n * sizeof *v->bytes_len, 4);
    const int32_t *types = ky >= 0 ? gguf_get_arr_data(g, ky) : NULL;

    const uint64_t cap = q4_clp2((uint64_t) v->n * 2);
    v->str_mask = cap - 1;
    v->str_slot = q4_arena_alloc(a, cap * sizeof *v->str_slot, 4);
    memset(v->str_slot, 0xff, cap * sizeof *v->str_slot);

    /* each token: its text, its type, its slot in the text -> id table, and
     * the bytes it stands for */
    int n_special = 0;
    for (int32_t id = 0; id < v->n; id++) {
        const char *s = gguf_get_arr_str(g, kt, id);
        const size_t n = strlen(s);
        v->text[id]     = q4_arena_strndup(a, s, n);
        v->text_len[id] = (uint32_t) n;
        v->type[id]     = tekken ? ((uint32_t)id < controls ? TT_CONTROL : TT_NORMAL) : types ? (uint8_t) types[id] : TT_NORMAL;
        if (v->type[id] == TT_CONTROL || v->type[id] == TT_USER) n_special++;

        uint64_t i = hash_bytes(s, n) & v->str_mask;
        while (v->str_slot[i] >= 0) i = (i + 1) & v->str_mask;
        v->str_slot[i] = id;

        /* decoded bytes: control/user tokens are literal, normal tokens map back through the byte table */
        if (v->type[id] == TT_CONTROL || v->type[id] == TT_USER) {
            v->bytes[id] = v->text[id];
            v->bytes_len[id] = (uint32_t) n;
        } else {
            char *out = q4_arena_alloc(a, n + 1, 1);
            size_t o = 0;
            for (size_t p = 0; p < n;) {
                size_t adv;
                const uint32_t cp = utf8_next((const unsigned char *) s + p, n - p, &adv);
                if (cp < 512 && cp_byte[cp] >= 0) out[o++] = (char) cp_byte[cp];
                else o += utf8_put(cp, out + o);      /* not a byte char: keep it */
                p += adv;
            }
            out[o] = '\0';
            v->bytes[id] = out;
            v->bytes_len[id] = (uint32_t) o;
        }
    }

    /* the single-byte tokens, where BPE starts from (bpe_piece) */
    for (int b = 0; b < 256; b++) {
        char buf[4];
        const size_t n = utf8_put(byte_cp[b], buf);
        v->byte_tok[b] = find_len(v, buf, n);
        if (v->byte_tok[b] < 0) { q4_log("q4: vocabulary lacks byte %d", b); }
    }

    /* specials, longest first (insertion sort: a few hundred entries) */
    v->special = q4_arena_alloc(a, (size_t) (n_special ? n_special : 1) * sizeof *v->special, 4);
    for (int32_t id = 0; id < v->n; id++) {
        if (v->type[id] != TT_CONTROL && v->type[id] != TT_USER) continue;
        if (v->text_len[id] == 0) continue;
        v->special_first[(unsigned char) v->text[id][0]] = 1;
        int j = v->n_special++;
        while (j > 0 && v->text_len[v->special[j - 1]] < v->text_len[id]) { v->special[j] = v->special[j - 1]; j--; }
        v->special[j] = id;
    }

    /* Tekken ordina le fusioni per id, non ha la tabella delle coppie Qwen. */
    if (tekken) return v;

    /* merges: the line "A B" of rank r (its index in the list) becomes
     * (id(A), id(B)) -> (r, id(AB)); a lower rank merges first */
    const size_t n_merge = gguf_get_arr_n(g, km);
    const uint64_t mcap = q4_clp2((uint64_t) n_merge * 2);
    v->merge_mask = mcap - 1;
    v->merge = calloc(mcap, sizeof *v->merge);
    if (!v->merge) { q4_vocab_free(v); return NULL; }
    int missing = 0;
    char *buf = malloc(4096);
    for (size_t r = 0; r < n_merge; r++) {
        const char *s = gguf_get_arr_str(g, km, r);
        const char *sp = strchr(s, ' ');
        if (!sp) { missing++; continue; }
        const size_t la = (size_t) (sp - s), lb = strlen(sp + 1);
        if (la + lb >= 4096) { missing++; continue; }
        const int32_t ia = find_len(v, s, la);
        const int32_t ib = find_len(v, sp + 1, lb);
        memcpy(buf, s, la);
        memcpy(buf + la, sp + 1, lb);
        const int32_t iab = find_len(v, buf, la + lb);
        if (ia < 0 || ib < 0 || iab < 0) { missing++; continue; }
        const uint64_t key = ((uint64_t) (uint32_t) ia << 32 | (uint32_t) ib) + 1;
        uint64_t i = hash_pair(key) & v->merge_mask;
        while (v->merge[i].key != 0 && v->merge[i].key != key) i = (i + 1) & v->merge_mask;
        if (v->merge[i].key == 0) {          /* the first (lowest) rank wins */
            v->merge[i].key = key;
            v->merge[i].rank = (int32_t) r;
            v->merge[i].merged = iab;
        }
    }
    free(buf);
    if (missing) q4_log("q4: %d merges reference tokens outside the vocabulary (skipped)", missing);
    return v;
}

void q4_vocab_free(q4_vocab *v) {
    if (!v) return;
    free(v->merge);
    q4_arena_free(&v->arena);
    free(v);
}

bool q4_vocab_tekken(const q4_vocab *v) { return v->tekken; }

/* Il lessico BPE può vivere da solo. Tekken richiede il modello aperto. */
q4_vocab *q4_vocab_load(const struct gguf_context *g) {
    return load_vocab(g, NULL);
}

int32_t q4_vocab_n(const q4_vocab *v) { return v->n; }

/* An id out of range gives no bytes. */
const char *q4_token_bytes(const q4_vocab *v, int32_t tok, size_t *len) {
    if (tok < 0 || tok >= v->n) { *len = 0; return ""; }
    *len = v->bytes_len[tok];
    return v->bytes[tok];
}

bool q4_token_is_control(const q4_vocab *v, int32_t tok) {
    return tok >= 0 && tok < v->n && (v->type[tok] == TT_CONTROL || v->type[tok] == TT_USER);
}

/* --------------------------------------------------------------------- BPE */

typedef struct {
    size_t prev, next;
    int32_t token, merged;
} bpe_symbol;

/* Dopo una fusione cambiano solo le coppie ai due lati del simbolo risultante. */
static int32_t bpe_edge(const q4_vocab *v, bpe_symbol *sym, size_t i, size_t end) {
    const size_t j = sym[i].next;
    const merge_slot *pair = j == end ? NULL : merge_find(v, sym[i].token, sym[j].token);
    if (!pair) return INT32_MAX;
    sym[i].merged = pair->merged;
    return pair->rank;
}

/* Un minimo invariato chiude la propagazione: i suoi antenati vedono lo stesso rango. */
static void bpe_set_rank(int32_t *tree, size_t leaf, int32_t rank) {
    while (tree[leaf] != rank) {
        tree[leaf] = rank;
        if (leaf == 1) break;
        const int32_t other = tree[leaf ^ 1];
        if (other < rank) rank = other;
        leaf /= 2;
    }
}

/* Le foglie conservano la posizione originale del simbolo sinistro. A parità
 * di rango la discesa a sinistra sceglie la prima coppia ancora presente. */
static bool bpe_long_piece(const q4_vocab *v, const unsigned char *s, size_t n, q4_tokens *out) {
    if (n > SIZE_MAX / sizeof(bpe_symbol)) return false;
    const size_t base = (size_t) q4_clp2(n);
    if (base > SIZE_MAX / (2 * sizeof(int32_t))) return false;
    bpe_symbol *sym = malloc(n * sizeof *sym);
    int32_t *tree = malloc(2 * base * sizeof *tree);
    if (!sym || !tree) { free(sym); free(tree); return false; }

    for (size_t i = 0; i < n; i++) {
        sym[i].prev = i ? i - 1 : n;
        sym[i].next = i + 1;
        sym[i].token = v->byte_tok[s[i]];
    }
    for (size_t i = 0; i < n; i++) tree[base + i] = bpe_edge(v, sym, i, n);
    for (size_t i = n; i < base; i++) tree[base + i] = INT32_MAX;
    for (size_t i = base - 1; i > 0; i--) {
        const int32_t left = tree[2 * i], right = tree[2 * i + 1];
        tree[i] = left <= right ? left : right;
    }

    while (tree[1] != INT32_MAX) {
        size_t node = 1;
        while (node < base) {
            const size_t left = 2 * node;
            node = tree[left] == tree[node] ? left : left + 1;
        }
        const size_t i = node - base, j = sym[i].next;
        const size_t prev = sym[i].prev, next = sym[j].next;
        sym[i].token = sym[i].merged;
        sym[i].next = next;
        if (next != n) sym[next].prev = i;
        bpe_set_rank(tree, base + j, INT32_MAX);
        bpe_set_rank(tree, node, bpe_edge(v, sym, i, n));
        if (prev != n) bpe_set_rank(tree, base + prev, bpe_edge(v, sym, prev, n));
    }
    for (size_t i = 0; i < n; i = sym[i].next) q4_tokens_push(out, sym[i].token);
    free(tree);
    free(sym);
    return true;
}

/* Per le sequenze corte basta la scansione sullo stack. L'albero per le
 * sequenze lunghe esegue al massimo due nuove ricerche per fusione. */
static void bpe_piece(const q4_vocab *v, const unsigned char *s, size_t n, q4_tokens *out) {
    if (n == 0) return;
    int32_t stack[256];
    const size_t stack_count = sizeof stack / sizeof *stack;
    if (n > stack_count && bpe_long_piece(v, s, n, out)) return;
    if (n > SIZE_MAX / sizeof *stack) q4_die("BPE piece too large");
    int32_t *sym = n <= stack_count ? stack : malloc(n * sizeof *sym);
    if (!sym) q4_die("out of memory");
    size_t m = 0;
    for (size_t i = 0; i < n; i++) sym[m++] = v->byte_tok[s[i]];

    /* repeatedly merge the adjacent pair with the lowest rank */
    while (m > 1) {
        int32_t best_rank = INT32_MAX, best_id = -1;
        size_t best_i = 0;
        for (size_t i = 0; i + 1 < m; i++) {
            const merge_slot *ms = merge_find(v, sym[i], sym[i + 1]);
            if (ms && ms->rank < best_rank) { best_rank = ms->rank; best_id = ms->merged; best_i = i; }
        }
        if (best_id < 0) break;
        sym[best_i] = best_id;
        memmove(sym + best_i + 1, sym + best_i + 2, (m - best_i - 2) * sizeof *sym);
        m--;
    }
    for (size_t i = 0; i < m; i++) q4_tokens_push(out, sym[i]);
    if (sym != stack) free(sym);
}

/* -------------------------------------------------------- pre-tokenizer */

/* A codepoint of the text: its value, its byte offset and its class bits. */
typedef struct { uint32_t cp; uint32_t off; uint8_t cls; } cpt;

static bool is_nl(uint32_t cp) { return cp == '\r' || cp == '\n'; }

/* Length (in codepoints) of the pre-token starting at i. Each block below is
 * one alternative of the regex, in its order, and the first that matches
 * wins even when a later one would match more (leftmost-first, not
 * longest). */
static size_t match_at(const cpt *c, size_t n, size_t i) {
    const uint32_t c0 = c[i].cp;
    const uint8_t  f0 = c[i].cls;

    /* contractions */
    if (c0 == '\'' && i + 1 < n) {
        const uint32_t a = c[i + 1].cp | 0x20;
        if (a == 's' || a == 't' || a == 'm' || a == 'd') return 2;
        if (i + 2 < n) {
            const uint32_t b = c[i + 2].cp | 0x20;
            if ((a == 'r' && b == 'e') || (a == 'v' && b == 'e') || (a == 'l' && b == 'l')) return 3;
        }
    }
    /* [^\r\n\p{L}\p{N}]?[\p{L}\p{M}]+ */
    {
        size_t j = i;
        if (!(f0 & (C_L | C_M)) && !(f0 & C_N) && !is_nl(c0) && i + 1 < n && (c[i + 1].cls & (C_L | C_M))) j = i + 1;
        if (c[j].cls & (C_L | C_M)) {
            while (j < n && (c[j].cls & (C_L | C_M))) j++;
            return j - i;
        }
    }
    /* \p{N} */
    if (f0 & C_N) return 1;
    /*  ?[^\s\p{L}\p{M}\p{N}]+[\r\n]* */
    {
        size_t j = i;
        if (c0 == ' ' && i + 1 < n && !(c[i + 1].cls & (C_S | C_L | C_M | C_N))) j = i + 1;
        if (!(c[j].cls & (C_S | C_L | C_M | C_N))) {
            while (j < n && !(c[j].cls & (C_S | C_L | C_M | C_N))) j++;
            while (j < n && is_nl(c[j].cp)) j++;
            return j - i;
        }
    }
    if (f0 & C_S) {
        size_t end = i;
        while (end < n && (c[end].cls & C_S)) end++;
        /* \s*[\r\n]+ : up to the last newline of the whitespace run */
        for (size_t k = end; k > i; k--) {
            if (is_nl(c[k - 1].cp)) return k - i;
        }
        /* \s+(?!\S): the run without its last character, which then
         * starts the next piece; the whole run at the end of the text */
        if (end == n) return end - i;
        if (end - i > 1) return end - i - 1;
        /* \s+ */
        return end - i;
    }
    return 1;
}

/* Pre-tokenize text, taken as having no special tokens, and append the BPE
 * tokens of each piece to out. The text is decoded once into codepoints
 * with their offsets and classes; c[n].off = len closes the last piece. A
 * byte that is not valid UTF-8 goes through as a codepoint of its own
 * value. */
static void pretokenize(const q4_vocab *v, const char *text, size_t len, q4_tokens *out) {
#ifdef Q4_MISTRAL5
    if (v->tekken && len) {
        /* Il confine del frammento può precedere un marcatore di ruolo.
         * Il lettore Tekken riceve una stringa terminata proprio lì. */
        if (!v->encoder || memchr(text, 0, len)) q4_die("invalid Tekken input");
        char *part = strndup(text, len);
        if (!part) q4_die("out of memory");
        ds4_tokens ids = {0};
        ds4_tokenize_text(v->encoder, part, &ids);
        for (int i = 0; i < ids.len; ++i) q4_tokens_push(out, ids.v[i]);
        ds4_tokens_free(&ids);
        free(part);
        return;
    }
#endif
    if (len == 0) return;
    cpt *c = malloc((len + 1) * sizeof *c);
    if (!c) q4_die("out of memory");
    size_t n = 0;
    for (size_t p = 0; p < len;) {
        size_t adv;
        const uint32_t cp = utf8_next((const unsigned char *) text + p, len - p, &adv);
        c[n].cp = cp;
        c[n].off = (uint32_t) p;
        c[n].cls = cp_class(cp);
        n++;
        p += adv;
    }
    c[n].off = (uint32_t) len;
    for (size_t i = 0; i < n;) {
        const size_t k = match_at(c, n, i);
        bpe_piece(v, (const unsigned char *) text + c[i].off, c[i + k].off - c[i].off, out);
        i += k;
    }
    free(c);
}

/* With parse_special every occurrence of a control or user token's text
 * becomes that token, wherever it stands; the text between them is
 * pre-tokenized. At each byte that can start one (special_first) the
 * specials are tried longest first, so the longest that matches wins.
 * Without parse_special that text is tokenized as any other. */
void q4_tokenize(const q4_vocab *v, const char *text, size_t len, bool parse_special, q4_tokens *out) {
    if (!parse_special) { pretokenize(v, text, len, out); return; }
    size_t start = 0;
    for (size_t p = 0; p < len;) {
        int32_t hit = -1;
        if (v->special_first[(unsigned char) text[p]]) {
            for (int k = 0; k < v->n_special; k++) {
                const int32_t id = v->special[k];
                const size_t l = v->text_len[id];
                if (l <= len - p && memcmp(text + p, v->text[id], l) == 0) { hit = id; break; }
            }
        }
        if (hit < 0) { p++; continue; }
        pretokenize(v, text + start, p - start, out);
        q4_tokens_push(out, hit);
        p += v->text_len[hit];
        start = p;
    }
    pretokenize(v, text + start, len - start, out);
}

/* ============================================================================
 * The forward graph: shapes, inputs and caches
 * ============================================================================
 *
 * The types shared by the graph builder and the session below. A graph is
 * built for a shape (q4_shape) and reused while the shape stays the same:
 * then only its inputs (q4_graph_io) are written again. */

/* Everything that changes the graph topology. Two evaluations with equal
 * shapes reuse the same graph: only the input tensors are rewritten. */
typedef struct {
    int  T;            /* tokens in the batch */
    int  ple_cols;     /* colonne da proiettare, zero per il lotto intero */
    int  n_kv;         /* attention cells viewed (bucketed) */
    int  n_out;        /* rows kept after the last token mixer (1 = last token) */
    bool empty_tail;   /* passo singolo che completa l’ultimo blocco QSA */
    bool sparse;       /* QSA block selection instead of the dense causal mask */
    int  n_pool;       /* pools scored by the indexer (sparse) */
    int  n_new;        /* pools whose pooled key is computed in this graph; 0 for one token
                          that completes no pool (eval_impl) */
    int  n_top;        /* pools picked per token (sparse); on a dense batch it only
                          sizes flash attention's n_kv_max hint, as in llama.cpp */
    int  cand_k;       /* GPU top-k candidates per output row (0: none) */
    bool want_logits;  /* also expose the full logits */
    bool features;
    q4_adapter_phase adapt;
    /* the first layer ahead of time (q4_ahead below); both only with T == 1 or n_out == 1 */
    bool rest;         /* start after layer 0, from the residual q4_graph_build_first left */
    bool pick;         /* also leave the most likely candidate's id for q4_graph_build_first */
    /* speculative decoding (q4_mtp below) */
    bool mtp;          /* also write the MTP block's cache rows for the batch's cells, and leave the
                          last token's residual for the block's next draft */
    int  mid;          /* drafts at the end of the batch (T = mid + 1): the graph also leaves every
                          recurrent state as it is after each row before them, and candidates for
                          every row, since the model may not choose a draft */
    int  vocab;        /* q4_graph_build_draft: the ids the draft is picked from, the first vocab of
                          them (0: all). The output matrix is the largest weight a step reads, and
                          the block reads it for a guess: over the ids that text is mostly made of
                          the guess is the same and costs less than half */
} q4_shape;

typedef struct {
    struct ggml_tensor *embd;        /* f32 [n_embd, T]       token embeddings (host gather) */
    struct ggml_tensor *ple;         /* gruppi di righe PLE del lotto compatto */
    struct ggml_tensor *ple_index;   /* indici per ripristinare le colonne originali */
    struct ggml_tensor *pos;         /* i32 [4*T]             IMRoPE positions t,h,w,e */
    struct ggml_tensor *kv_idx;      /* i64 [T]               cache rows written */
    struct ggml_tensor *mask;        /* f16 [n_kv, T]         dense causal mask (shared by all layers) */
    /* QSA */
    struct ggml_tensor *pool_mask;   /* f16 [n_pool, T]       visible complete pools */
    struct ggml_tensor *pool_blocks; /* i32 [kpool, n_pool]   member cells of each pool */
    struct ggml_tensor *tail;        /* i32 [kpool-1, T]      unfinished-pool cells, sentinel = n_kv */
    struct ggml_tensor *keep;        /* f16 [n_kv]            zeros */
    struct ggml_tensor *idx_w;       /* f32 [idx_heads, T]    1/sqrt(idx_dim) */
    struct ggml_tensor *new_members; /* i32 [kpool*n_new]     raw-key rows pooled */
    struct ggml_tensor *new_rows;    /* i64 [n_new]           pooled-cache rows written */
    struct ggml_tensor *new_pos;     /* i32 [4*n_new]         rope position of each pool */
    /* outputs */
    struct ggml_tensor *logits;      /* f32 [n_vocab, n_out] */
    struct ggml_tensor *hidden;      /* Stati congelati prima della proiezione finale. */
    struct ggml_tensor *top_idx;     /* i32 [cand_k, n_out] */
    struct ggml_tensor *top_val;     /* f32 [1, cand_k, n_out] */
    /* q4_shape.mid: the two above hold the first row, these the drafts' rows */
    struct ggml_tensor *draft_idx[Q4_COPY_MAX], *draft_val[Q4_COPY_MAX];
} q4_graph_io;

/* Persistent per-session state, allocated once in one device buffer. */
typedef struct {
    struct ggml_tensor *k, *v;          /* f16 [n_head_kv*head_dim, n_ctx] */
    struct ggml_tensor *idx_raw;        /* f32 [idx_dim, n_ctx]  raw indexer keys */
    struct ggml_tensor *idx_pool;       /* f32 [idx_dim, n_pool_cap] pooled keys */
    struct ggml_tensor *conv;           /* f32 [(ssm_conv-1) * channels] */
    struct ggml_tensor *ssm;            /* f32 [S*S*H_v]; with speculative decoding [S*S*H_v, 1, drafts + 1]:
                                           the state, then the states b tokens back after a pass with
                                           q4_shape.mid drafts, b = 1 .. mid (build_deltanet) */
    struct ggml_tensor *ple_conv;       /* f32 [hist * hc*n_embd] */
    /* the inputs of conv and ple_conv that a pass with q4_shape.mid left, from which the
     * history as it was b tokens back is cut (conv_hist_view); NULL without speculative
     * decoding */
    struct ggml_tensor *conv_hist, *ple_conv_hist;
} q4_layer_cache;

/* The first layer ahead of time (the session, below). Layer 0 of the next token needs nothing from
 * the host but the token: the GPU takes the most likely candidate of the step it has just
 * finished and runs layer 0 for it while the host samples. All NULL when this is off. */
typedef struct {
    struct ggml_tensor *embd;           /* f32 [n_embd, n_vocab]  the token embeddings as the host gathers them */
    struct ggml_tensor *tok;            /* i32 [1]                the most likely candidate of the last step */
    struct ggml_tensor *res;            /* f32 [n_embd * hc]      the residual after layer 0 for that token */
    struct ggml_tensor *conv, *ssm;     /* layer 0's states as they were before that token */
} q4_ahead;

/* Speculative decoding (the session, below). The MTP block reads the trunk's residual after
 * its last layer, for the token before the one whose embedding it is given. Both NULL when
 * this is off; the block's attention caches are those of layer hp.n_layer. */
typedef struct {
    struct ggml_tensor *h;              /* f32 [n_embd * hc]  that residual, for the last cell evaluated */
    struct ggml_tensor *h_mid;          /* the same for the cell before it, left by a pass with q4_shape.mid */
} q4_mtp;

typedef struct {
    q4_layer_cache l[Q4_MAX_LAYERS];    /* l[hp.n_layer]: the MTP block's attention */
    int      drafts;                    /* the most drafts a pass carries (q4_shape.mid; 0: none) */
    uint32_t n_ctx;
    uint32_t n_pool_cap;
    q4_ahead ahead;
    q4_mtp   mtp;
} q4_caches;

/* The input tensors are made in ictx: the caller allocates them on the graph's backend
 * before it allocates the graph, and writes them in place. (Left to the scheduler, inputs
 * live in host memory and are copied to the GPU at every compute, after a wait for
 * everything queued there.) */
struct ggml_cgraph *q4_graph_build(struct ggml_context *ctx, struct ggml_context *ictx, const q4_model *m,
                                   const q4_caches *c, const q4_shape *sh, q4_graph_io *io);
/* Layer 0 for the token c->ahead.tok: saves layer 0's states, then leaves the residual in
 * c->ahead.res. The nodes of layer 0 are those q4_graph_build makes for one token. */
struct ggml_cgraph *q4_graph_build_first(struct ggml_context *ctx, const q4_model *m, const q4_caches *c);
/* Puts back the states q4_graph_build_first saved. */
struct ggml_cgraph *q4_graph_build_undo(struct ggml_context *ctx, const q4_model *m, const q4_caches *c);
/* The MTP block for one token: from its embedding and c->mtp.h, the residual of the token
 * before it, to the id of the token most likely to follow (io->top_idx). Writes the block's
 * cache rows for the token's cell. sh as for q4_graph_build, with T == 1. */
struct ggml_cgraph *q4_graph_build_draft(struct ggml_context *ctx, struct ggml_context *ictx, const q4_model *m,
                                         const q4_caches *c, const q4_shape *sh, q4_graph_io *io);
/* Takes back the last back tokens of a pass with q4_shape.mid >= back drafts: every recurrent
 * state as that pass left it before them, and c->mtp.h (the MTP block's draft: back is 1).
 * Q4_BACK_NODES bounds its nodes and leaves: six or so a delta-net layer. */
#define Q4_BACK_NODES 1024
struct ggml_cgraph *q4_graph_build_reject(struct ggml_context *ctx, const q4_model *m, const q4_caches *c, int back);

/* ============================================================================
 * The forward graph: one pass of Qwen4-35B-A3B as a ggml graph
 * ============================================================================
 *
 * Mirrors llama.cpp src/models/qwen4exp.cpp at the vendored commit, op for
 * op where the arithmetic matters, so that logits can be compared against it.
 * Differences are layout only:
 *   - a single sequence, cache row = token position, pool b = cells 4b..4b+3,
 *     so the pooled-key gather of the reference is a plain view;
 *   - dense causal attention while every token sees at most idx_top_k/kpool
 *     complete pools (the QSA selection is then the full causal set);
 *   - the dilated PLE convolution runs as ggml_ssm_conv with a zero-dilated
 *     kernel instead of im2col + mul_mat;
 *   - token embeddings and n-gram rows are gathered on the host.
 *
 * Every cache write is a ggml_set_rows/ggml_cpy whose result (a view of the
 * cache) is the source of the later reads, so the scheduler orders them. */

/* The state of one graph build, handed to every build_* function. */
typedef struct {
    struct ggml_context *ctx;
    struct ggml_context *ictx;      /* where the inputs are made (see q4_graph_build) */
    struct ggml_cgraph  *gf;
    const q4_model      *m;
    const q4_hparams    *hp;
    const q4_caches     *c;
    const q4_shape      *sh;
    q4_graph_io         *io;
    int64_t              T;
    struct ggml_tensor  *late[2];   /* left by build_attention for q4_graph_build to add (see there) */
    struct ggml_tensor  *beside[2]; /* for build_deltanet to add beside its first mat-vecs (q4_graph_build_first) */
    bool                 sum_apart; /* build_moe: the weighted sum is not one run of nodes (see there) */
} bctx;

/* A graph input, made in b->ictx, named and flagged; 1-D when ne1 <= 0. */
static struct ggml_tensor *input(bctx *b, enum ggml_type type, int64_t ne0, int64_t ne1, const char *name) {
    struct ggml_tensor *t = ne1 > 0 ? ggml_new_tensor_2d(b->ictx, type, ne0, ne1)
                                    : ggml_new_tensor_1d(b->ictx, type, ne0);
    ggml_set_name(t, name);
    ggml_set_input(t);
    return t;
}

/* Ogni flusso legge la stessa riga del token. Il passo nullo sulla seconda
 * dimensione condivide i valori senza materializzare le copie. */
static struct ggml_tensor *stream_view(struct ggml_context *ctx, struct ggml_tensor *rows, int64_t streams) {
    return ggml_view_3d(ctx, rows, rows->ne[0], streams, rows->ne[1], 0, rows->nb[1], 0);
}

static struct ggml_tensor *rms_mul(bctx *b, struct ggml_tensor *x, struct ggml_tensor *w) {
    return ggml_mul(b->ctx, ggml_rms_norm(b->ctx, x, b->hp->rms_eps), w);
}

/* [n_embd*hc] weights are used as [n_embd, hc] */
static struct ggml_tensor *as_streams(bctx *b, struct ggml_tensor *w) {
    return ggml_reshape_2d(b->ctx, w, b->hp->n_embd, b->hp->hc);
}

/* Interleaved M-RoPE (IMROPE) over the first n_rot dims of each head, with
 * the sections and base of the GGUF and no context extension (frequency
 * scale 1, YaRN extrapolation off). pos holds four planes of positions, t,
 * y, x and a fourth whose section is empty. Used for the attention's Q and
 * K, the indexer's queries and the pooled keys. Checklist: the arguments
 * are those of the reference's graph; a change here changes every one of
 * those rotations. */
static struct ggml_tensor *rope(bctx *b, struct ggml_tensor *x, struct ggml_tensor *pos) {
    const q4_hparams *hp = b->hp;
    int sections[GGML_MROPE_SECTIONS] = { 0 };
    for (int i = 0; i < 4 && i < GGML_MROPE_SECTIONS; i++) sections[i] = hp->rope_sections[i];
    return ggml_rope_multi(b->ctx, x, pos, NULL, (int) hp->n_rot, sections, GGML_ROPE_TYPE_IMROPE,
                           (int) hp->n_ctx_train, hp->rope_base, 1.0f, 0.0f, 1.0f, 32.0f, 1.0f);
}

/* ------------------------------------------------------ hyper-connections */

/* The residual is hc streams of n_embd ([n_embd, hc, T]) instead of one.
 * Before each block a mixer reads them: every stream is RMS-normed with its
 * own weights (xn); all of xn goes through a low-rank MLP (down to
 * hc_lowrank and times 1/hc, SiLU, up to hc * n_embd) that gives a gate for
 * every element; the block's input is the mean over the streams of
 * xn * sigmoid(gate). The same down matmul gives hc inject values, the
 * weights with which build_hc_combine adds the block's output back into
 * each stream. The head mixer, before the output matmul, is the model's
 * final norm and has no inject.
 *
 * fused: the gate and the mean as one op (ggml_dsv4_hc_pre_gated), as the
 * reference builds the layers' mixers; its head mixer (il < 0 there) keeps
 * the plain ops, and so does ours. */
typedef struct { struct ggml_tensor *cur, *inject, *xn; } hc_mix;   /* xn: the normed input */

/* x [n_embd, hc, T] -> mixed [n_embd, T] and inject [hc, T] */
/* w_norm_s, when not NULL, is w_norm times 1/hc (a power of two, so exact; see
 * build_derived_weights). In a decode step the mat-vec reads xn in F32, and
 * scaling xn by a power of two scales every product and partial sum exactly:
 * the down matmul then yields the 1/hc-scaled values bit for bit, its SCALE
 * node goes, and hc_pre takes the 1/hc from xn instead of its own scale.
 * Batches keep the plain path: their matmul rounds xn to F16, where a scaled
 * small value can turn subnormal and lose bits. */
static hc_mix build_hc_mix(bctx *b, struct ggml_tensor *x, struct ggml_tensor *w_norm, struct ggml_tensor *w_norm_s,
                           struct ggml_tensor *w_down, struct ggml_tensor *w_up, bool fused) {
    struct ggml_context *ctx = b->ctx;
    const int64_t n_embd = b->hp->n_embd, hc = b->hp->hc, nt = x->ne[2];
    const bool pre = w_norm_s && fused && nt == 1;
    const float inv_hc = 1.0f / (float) hc;
    hc_mix r = { NULL, NULL, NULL };

    struct ggml_tensor *xn = rms_mul(b, x, as_streams(b, pre ? w_norm_s : w_norm));
    r.xn = xn;
    xn = ggml_reshape_2d(ctx, xn, n_embd * hc, nt);

    struct ggml_tensor *lo;
    if (w_down->ne[1] > (int64_t) b->hp->hc_lowrank) {
        /* down | inject in one matmul, both scaled by 1/hc */
        const int64_t n_lo = w_down->ne[1] - hc;
        struct ggml_tensor *li = ggml_mul_mat(ctx, w_down, xn);
        if (!pre) li = ggml_scale(ctx, li, inv_hc);
        lo       = ggml_view_2d(ctx, li, n_lo, nt, li->nb[1], 0);
        r.inject = ggml_view_2d(ctx, li, hc, nt, li->nb[1], ggml_row_size(li->type, n_lo));
    } else {
        lo = ggml_mul_mat(ctx, w_down, xn);
        if (!pre) lo = ggml_scale(ctx, lo, inv_hc);
    }
    lo = ggml_silu(ctx, lo);
    struct ggml_tensor *gate = ggml_mul_mat(ctx, w_up, lo);

    if (fused) {
        r.cur = ggml_dsv4_hc_pre_gated(ctx, ggml_reshape_3d(ctx, xn, n_embd, hc, nt),
                                       ggml_reshape_3d(ctx, gate, n_embd, hc, nt), pre ? 1.0f : inv_hc);
    } else {
        struct ggml_tensor *g = ggml_mul(ctx, xn, ggml_sigmoid(ctx, gate));
        g = ggml_reshape_3d(ctx, g, n_embd, hc, nt);
        const size_t stride = ggml_row_size(g->type, n_embd) * (size_t) hc;
        struct ggml_tensor *mixed = ggml_view_2d(ctx, g, n_embd, nt, stride, 0);
        for (int64_t s = 1; s < hc; s++) {
            mixed = ggml_add(ctx, mixed, ggml_view_2d(ctx, g, n_embd, nt, stride, ggml_row_size(g->type, n_embd) * (size_t) s));
        }
        r.cur = ggml_scale(ctx, mixed, inv_hc);
    }
    return r;
}

/* residual [n_embd, hc, T] += block_out [n_embd, T] * 2*sigmoid(inject) per stream.
 * 2*sigmoid centres the weights on 1: a zero inject is a plain residual add. */
static struct ggml_tensor *build_hc_combine(bctx *b, struct ggml_tensor *res, struct ggml_tensor *out,
                                            struct ggml_tensor *inject) {
    struct ggml_tensor *w = ggml_scale(b->ctx, ggml_sigmoid(b->ctx, inject), 2.0f);
    return ggml_dsv4_hc_post(b->ctx, out, res, w, NULL);
}

/* ------------------------------------------- convolution histories */

/* A short causal convolution that sees its last w inputs keeps them between
 * passes (the history, w columns: tokens on ne[0], rows on ne[1]), and its
 * input in a pass of T rows is [history | T new columns]: row a's input is
 * column w + a, and the history after row a is columns a + 1 .. a + w.
 *
 * A pass whose last mid rows are drafts (q4_shape.mid) must leave what
 * taking back b of them needs, b = 1 .. mid: the history after row
 * mid - b, columns mid - b + 1 .. mid - b + w. Together those are columns
 * 1 .. mid + w - 1, and the pass copies them to the end of a cache of
 * W = drafts + w - 1 columns (q4_caches.drafts, the most a pass carries):
 * input column c lands in column c + W - mid - w, so the history b back
 * starts at column W - b - w + 1 whatever mid was, and one graph per b
 * puts it back (q4_graph_build_reject). With one draft (the MTP block's)
 * W = w and the cache is the history before the last token itself.
 * hist is the cache, 1-D [W * rows]. */
static void conv_hist_write(bctx *b, struct ggml_tensor *in, int64_t w, int64_t rows, struct ggml_tensor *hist) {
    const int64_t mid = b->sh->mid, n = mid + w - 1, W = ggml_nelements(hist) / rows;
    const size_t col = ggml_element_size(hist);
    struct ggml_tensor *src = ggml_view_3d(b->ctx, in, n, rows, 1, in->nb[1], in->nb[2], ggml_row_size(in->type, 1));
    struct ggml_tensor *dst = ggml_view_3d(b->ctx, hist, n, rows, 1, W * col, W * rows * col, (size_t) (W - n) * col);
    ggml_build_forward_expand(b->gf, ggml_cpy(b->ctx, src, dst));
}

/* The history of conv_hist_write's cache hist as it was b tokens back: [w, rows]. */
static struct ggml_tensor *conv_hist_view(struct ggml_context *ctx, struct ggml_tensor *hist, int64_t w, int64_t rows,
                                          int b) {
    const int64_t W = ggml_nelements(hist) / rows;
    const size_t col = ggml_element_size(hist);
    return ggml_view_2d(ctx, hist, w, rows, W * col, (size_t) (W - b - w + 1) * col);
}

/* -------------------------------------------------------------------- PLE */

/* x ([hc * n_embd, T]) RMS-normed stream by stream, times the [n_embd, hc]
 * weight w. */
static struct ggml_tensor *grouped_norm(bctx *b, struct ggml_tensor *x, struct ggml_tensor *w) {
    struct ggml_tensor *t = ggml_reshape_3d(b->ctx, x, b->hp->n_embd, b->hp->hc, b->T);
    return rms_mul(b, t, as_streams(b, w));
}

/* The n-gram embedding block, added to the residual (hidden, [n_embd, hc,
 * T]) before the mixer of layer il. emb holds each token's gathered table
 * rows (16 x 128 floats, fill_inputs). They project to a key for every
 * stream and to one value. A stream's gate is sigmoid(sgn(s) sqrt(|s|)),
 * with s the dot product of its normed key and the normed stream, over
 * sqrt(n_embd). Each stream then receives its gated value, plus a causal
 * depthwise convolution (kernel ple_conv, dilation ple_ngram, SiLU) of the
 * normed gated values over the tokens, whose last (K-1)*D inputs are kept
 * in the layer's ple_conv cache for the next batch. */
static struct ggml_tensor *build_ple(bctx *b, int il, struct ggml_tensor *emb, struct ggml_tensor *hidden) {
    struct ggml_context *ctx = b->ctx;
    const q4_layer *L = &b->m->layer[il];
    const q4_layer_cache *lc = &b->c->l[il];
    const int64_t n_embd = b->hp->n_embd, hc = b->hp->hc, hc_dim = n_embd * hc, T = b->T;

    /* Si espandono i tasselli prima di combinare le chiavi e i valori
     * con gli stati, che possono differire anche a parità di token PLE. */
    struct ggml_tensor *key   = ggml_mul_mat(ctx, L->ple_key, emb);
    struct ggml_tensor *value = ggml_mul_mat(ctx, L->ple_value, emb);

    if (b->io->ple_index) {
        key = ggml_get_rows(ctx, key, b->io->ple_index);
        value = ggml_get_rows(ctx, value, b->io->ple_index);
    }
    key = grouped_norm(b, key, L->ple_norm_key);
    struct ggml_tensor *query = grouped_norm(b, hidden, L->ple_norm_query);

    /* each stream's gate: a signed square root of the scaled dot product */
    struct ggml_tensor *s = ggml_sum_rows(ctx, ggml_mul(ctx, key, query));           /* [1, hc, T] */
    s = ggml_scale(ctx, s, 1.0f / sqrtf((float) n_embd));
    struct ggml_tensor *mag  = ggml_sqrt(ctx, ggml_clamp(ctx, ggml_abs(ctx, s), 1e-6f, INFINITY));
    struct ggml_tensor *gate = ggml_sigmoid(ctx, ggml_mul(ctx, ggml_sgn(ctx, s), mag));

    /* the value, the same for every stream, times the stream's gate */
    struct ggml_tensor *v3 = stream_view(ctx, value, hc);
    struct ggml_tensor *gated = ggml_mul(ctx, v3, gate);                            /* [n_embd, hc, T] */

    struct ggml_tensor *normalized = grouped_norm(b, ggml_reshape_2d(ctx, gated, hc_dim, T), L->ple_norm_conv);
    normalized = ggml_reshape_3d(ctx, normalized, hc_dim, T, 1);

    /* causal history of the earlier batches, then this batch: [hist + T, hc_dim, 1] */
    const int64_t hist = b->m->ple_conv_dil->ne[0] - 1;
    struct ggml_tensor *state = ggml_reshape_3d(ctx, lc->ple_conv, hist, hc_dim, 1);
    struct ggml_tensor *padded = ggml_concat(ctx, state, ggml_transpose(ctx, normalized), 0);
    /* its last hist columns are the history of the next call */
    ggml_build_forward_expand(b->gf, ggml_cpy(ctx,
        ggml_view_3d(ctx, padded, hist, hc_dim, 1, padded->nb[1], padded->nb[2], ggml_row_size(padded->type, T)),
        state));
    if (b->sh->mid) conv_hist_write(b, padded, hist, hc_dim, lc->ple_conv_hist);   /* and the earlier ones, for drafts */

    struct ggml_tensor *conv = ggml_silu(ctx, ggml_ssm_conv(ctx, padded, b->m->ple_conv_dil));  /* [hc_dim, T, 1] */
    ggml_format_name(conv, "ple_conv_out-%d", il);
    conv = ggml_reshape_3d(ctx, conv, n_embd, hc, T);

    return ggml_add(ctx, hidden, ggml_add(ctx, gated, conv));
}

/* -------------------------------------------------------- Gated DeltaNet */

/* L2 normalization as the reference's build_gdn_l2_norm (models.h), op for
 * op: rms_norm with eps/n, then 1/sqrt(n), which is x / sqrt(sum x^2 + eps). */
static struct ggml_tensor *gdn_l2_norm(bctx *b, struct ggml_tensor *x) {
    const float n = (float) x->ne[0];
    return ggml_scale(b->ctx, ggml_rms_norm(b->ctx, x, b->hp->rms_eps / n), 1.0f / sqrtf(n));
}

/* The recurrence of build_deltanet with n states after the outputs: the
 * final one and, behind it, the states 1 .. n - 1 tokens back (the kernel
 * writes slot s when s tokens are left, for any n). GGML offers that only
 * through the entry point it has deprecated in favor of the replay of
 * ggml_gated_delta_net_ext, which would keep rejected drafts out of the
 * state by running the accepted tokens again at the next pass; here the
 * states before the drafts are simply kept, so the op and its kernel stay
 * the ones of an ordinary batch. */
static struct ggml_tensor *gdn_states(struct ggml_context *ctx, struct ggml_tensor *q, struct ggml_tensor *k,
                                      struct ggml_tensor *v, struct ggml_tensor *g, struct ggml_tensor *beta,
                                      struct ggml_tensor *s0, int64_t n) {
#pragma GCC diagnostic push
#pragma GCC diagnostic ignored "-Wdeprecated-declarations"
    return ggml_gated_delta_net(ctx, q, k, v, g, beta, s0, n);
#pragma GCC diagnostic pop
}

/* A Gated DeltaNet layer, the token mixer of three layers in four. One
 * projection gives q and k (Hk heads of S), v (Hv heads of S) and the output
 * gate z; another gives beta and alpha for each value head. q, k and v pass
 * through a short causal convolution (kernel K, SiLU) whose last K-1 inputs
 * are kept in the layer's conv cache. Then each value head carries a state
 * S x S (the ssm cache) through the gated delta rule, token by token:
 *
 *   state *= exp(g),  g = softplus(alpha + dt) * a,  a = -exp(A_log) < 0
 *   state += k (beta (v - state^T k))^T,  beta in (0, 1) by a sigmoid
 *   o = state^T q / sqrt(S)
 *
 * with q and k L2-normalized: the state decays, then its prediction of v
 * from k is corrected by a beta-weighted step, and q reads it. The outputs
 * are RMS-normed, gated by sigmoid(z) and projected back to n_embd. */
static struct ggml_tensor *build_deltanet(bctx *b, int il, struct ggml_tensor *cur) {
    struct ggml_context *ctx = b->ctx;
    const q4_hparams *hp = b->hp;
    const q4_layer *L = &b->m->layer[il];
    const q4_layer_cache *lc = &b->c->l[il];
    const int64_t T = b->T;
    const int64_t S = hp->ssm_state, Hk = hp->ssm_k_heads, Hv = hp->ssm_v_heads;
    const int64_t n_z = S * Hv;
    const int64_t channels = 2 * S * Hk + S * Hv;
    const int64_t K = L->ssm_conv1d->ne[0];

    /* the two projections */
    struct ggml_tensor *qkvz = ggml_mul_mat(ctx, L->qkv_gate, cur);                 /* [qkv | z, T] */
    const int64_t n_qkv = qkvz->ne[0] - n_z;
    struct ggml_tensor *qkv = ggml_view_3d(ctx, qkvz, n_qkv, T, 1, qkvz->nb[1], qkvz->nb[1] * T, 0);
    struct ggml_tensor *z   = ggml_view_2d(ctx, qkvz, n_z, T, qkvz->nb[1], ggml_row_size(qkvz->type, n_qkv));

    struct ggml_tensor *ba = ggml_mul_mat(ctx, L->beta_alpha, cur);                 /* [beta | alpha, T] */
    struct ggml_tensor *beta  = ggml_view_4d(ctx, ba, 1, Hv, T, 1, ggml_element_size(ba), ba->nb[1], ba->nb[1] * T, 0);
    struct ggml_tensor *alpha = ggml_view_3d(ctx, ba, Hv, T, 1, ba->nb[1], ba->nb[1] * T, ggml_row_size(ba->type, Hv));
    ggml_build_forward_expand(b->gf, beta);
    ggml_build_forward_expand(b->gf, alpha);
    if (b->beside[0]) {
        /* the copies of this layer's states (q4_graph_build_first), which the nodes below
         * overwrite: next to the mat-vecs above they are one stage with them for the
         * backend, and the widest mat-vec of the layer hides their time */
        ggml_build_forward_expand(b->gf, qkvz);
        for (int i = 0; i < 2; i++) if (b->beside[i]) ggml_build_forward_expand(b->gf, b->beside[i]);
    }

    /* short convolution over [state | new tokens], tokens on ne[0] */
    struct ggml_tensor *cstate = ggml_reshape_3d(ctx, lc->conv, K - 1, channels, 1);
    struct ggml_tensor *cin = ggml_concat(ctx, cstate, ggml_transpose(ctx, qkv), 0);
    ggml_build_forward_expand(b->gf, ggml_cpy(ctx,
        ggml_view_3d(ctx, cin, K - 1, channels, 1, cin->nb[1], cin->nb[2], ggml_row_size(cin->type, T)),
        cstate));
    if (b->sh->mid) conv_hist_write(b, cin, K - 1, channels, lc->conv_hist);   /* and the earlier ones, for drafts */

    struct ggml_tensor *conv = ggml_silu(ctx, ggml_ssm_conv(ctx, cin, L->ssm_conv1d));  /* [channels, T, 1] */
    const size_t nb1 = ggml_row_size(conv->type, channels);
    struct ggml_tensor *q = ggml_view_4d(ctx, conv, S, Hk, T, 1, ggml_row_size(conv->type, S), nb1, nb1 * T, 0);
    struct ggml_tensor *k = ggml_view_4d(ctx, conv, S, Hk, T, 1, ggml_row_size(conv->type, S), nb1, nb1 * T,
                                         ggml_row_size(conv->type, S * Hk));
    struct ggml_tensor *v = ggml_view_4d(ctx, conv, S, Hv, T, 1, ggml_row_size(conv->type, S), nb1, nb1 * T,
                                         ggml_row_size(conv->type, 2 * S * Hk));
    struct ggml_tensor *z4 = ggml_view_4d(ctx, z, S, Hv, T, 1, ggml_row_size(z->type, S), z->nb[1], z->nb[1] * T, 0);
    /* the state is the cache's first slot; a session that decodes speculatively has one more for
     * each draft a pass can carry (q4_layer_cache.ssm) */
    const int64_t D = S * S * Hv;
    struct ggml_tensor *state = ggml_nelements(lc->ssm) == D ? lc->ssm : ggml_view_1d(ctx, lc->ssm, D, 0);
    struct ggml_tensor *s0 = ggml_reshape_4d(ctx, state, S, S, Hv, 1);

    /* Everything from the q/k norms to the gated output norm is added to the
     * graph as one run of nodes, its inputs first: for one token, GGML's Metal
     * backend runs that run as one kernel (GDN_STEP fusion, GGML patch 0003).
     * The order of the nodes does not change any value. */
    ggml_build_forward_expand(b->gf, q);
    ggml_build_forward_expand(b->gf, k);
    ggml_build_forward_expand(b->gf, v);
    ggml_build_forward_expand(b->gf, z4);
    ggml_build_forward_expand(b->gf, s0);

    q = gdn_l2_norm(b, q);
    k = gdn_l2_norm(b, k);
    ggml_build_forward_expand(b->gf, q);
    ggml_build_forward_expand(b->gf, k);
    /* g, the log of the decay, and beta */
    struct ggml_tensor *gate = ggml_mul(ctx, ggml_softplus(ctx, ggml_add(ctx, alpha, L->ssm_dt)), L->ssm_a);
    gate = ggml_reshape_4d(ctx, gate, 1, Hv, T, 1);
    ggml_build_forward_expand(b->gf, gate);
    beta = ggml_sigmoid(ctx, beta);
    ggml_build_forward_expand(b->gf, beta);

    /* the recurrence: r holds the outputs [S, Hv, T], then the final state,
     * which goes back to the cache. With sh->mid drafts the states before
     * each of them follow it (gdn_states, T = mid + 1 of them), and they go to
     * the cache's first T slots in one copy: of the shape for which GGML's
     * Metal backend lets the recurrence write its states straight into the
     * cache, as it does for the single state, so each costs its bytes written
     * once and no copy. */
    struct ggml_tensor *r, *s1;
    if (b->sh->mid) {
        const size_t slot = ggml_row_size(lc->ssm->type, D);
        r  = gdn_states(ctx, q, k, v, gate, beta, s0, T);
        s1 = ggml_view_3d(ctx, r, D, 1, T, slot, slot, ggml_row_size(r->type, S * Hv * T));
        struct ggml_tensor *slots = ggml_nelements(lc->ssm) == D * T ? lc->ssm : ggml_view_3d(ctx, lc->ssm, D, 1, T, slot, slot, 0);
        ggml_build_forward_expand(b->gf, ggml_cpy(ctx, s1, slots));
    } else {
        r  = ggml_gated_delta_net_ext(ctx, q, k, v, gate, beta, s0, NULL, NULL, NULL, NULL, false);
        s1 = ggml_view_1d(ctx, r, D, ggml_row_size(r->type, S * Hv * T));
        ggml_build_forward_expand(b->gf, ggml_cpy(ctx, s1, state));
    }
    struct ggml_tensor *o  = ggml_view_4d(ctx, r, S, Hv, T, 1, ggml_row_size(r->type, S),
                                          ggml_row_size(r->type, S * Hv), ggml_row_size(r->type, S * Hv * T), 0);
    o = ggml_mul(ctx, rms_mul(b, o, L->ssm_norm), ggml_sigmoid(ctx, z4));   /* sigmoid output gate */
    ggml_build_forward_expand(b->gf, o);

    /* back to n_embd */
    o = ggml_reshape_2d(ctx, o, S * Hv, T);
    o = ggml_mul_mat(ctx, L->ssm_out, o);
    ggml_format_name(o, "linear_attn_out-%d", il);
    return o;
}

/* ------------------------------------------------------------- attention */

/* The nodes of build_qsa_keys, one per kernel, in the order they depend on each other. */
typedef struct { struct ggml_tensor *k_raw, *raw, *rows, *first, *sum, *mean, *norm, *rot, *pool; } qsa_keys;

/* Write this batch's indexer keys and the pools it touches; .pool is the
 * pooled-key cache after the update (a view of the cache, for ordering). With no pool to
 * compute (q4_shape.n_new == 0) only the raw keys are written and .pool is the cache.
 *
 * A pool's key is the mean of its kpool raw keys, RMS-normed and rotated at
 * the position of its first member (fill_inputs). A pool is pooled again
 * from all its members in the raw-key cache, the ones of earlier batches
 * included, so a pool filled by two batches gets the key of one filled at
 * once. Padding slots pool cells 0..kpool-1 into the spare row. */
static qsa_keys build_qsa_keys(bctx *b, int il, struct ggml_tensor *cur) {
    struct ggml_context *ctx = b->ctx;
    const q4_hparams *hp = b->hp;
    const q4_layer *L = &b->m->layer[il];
    const q4_layer_cache *lc = &b->c->l[il];
    const int64_t D = hp->idx_dim, kpool = hp->kpool, n_new = b->sh->n_new;

    qsa_keys r = { 0 };

    /* raw keys: pooling precedes the norm and the rotation */
    r.k_raw = ggml_mul_mat(ctx, L->idx_k, cur);                                        /* [D, T] */
    r.raw = ggml_set_rows(ctx, lc->idx_raw, r.k_raw, b->io->kv_idx);
    if (n_new == 0) {
        r.pool = lc->idx_pool;
        return r;
    }

    struct ggml_tensor *rows = ggml_get_rows(ctx, r.raw, b->io->new_members);           /* [D, kpool*n_new] */
    r.rows = rows;
    rows = ggml_reshape_3d(ctx, rows, D, kpool, n_new);
    struct ggml_tensor *pooled = NULL;
    for (int64_t i = 0; i < kpool; i++) {
        struct ggml_tensor *sl = ggml_view_2d(ctx, rows, D, n_new, rows->nb[2], (size_t) i * rows->nb[1]);
        pooled = pooled ? ggml_add(ctx, pooled, sl) : sl;
        if (i == 0) r.first = pooled;
    }
    r.sum = pooled;
    r.mean = pooled = ggml_scale(ctx, pooled, 1.0f / (float) kpool);
    r.norm = pooled = rms_mul(b, pooled, L->idx_k_norm);
    pooled = ggml_reshape_3d(ctx, pooled, D, 1, n_new);
    r.rot = pooled = rope(b, pooled, b->io->new_pos);
    pooled = ggml_reshape_2d(ctx, pooled, D, n_new);
    r.pool = ggml_set_rows(ctx, lc->idx_pool, pooled, b->io->new_rows);
    return r;
}

/* The nodes of build_qsa_sel, one per kernel, in the order they depend on each other. */
typedef struct { struct ggml_tensor *qp, *qn, *qr, *score, *top, *mask; } qsa_sel;

/* QSA selection mask [n_kv, T] (.mask): the top pools by indexer score plus the tail.
 *
 * Each token's indexer queries (idx_heads heads, normed and rotated) score
 * the first n_pool pooled keys; pool_mask masks (-inf) the pools the token
 * cannot see yet (not complete, or padding). The n_top best are picked, and
 * ggml_top_k_mask opens their cells in the mask, with the cells of the
 * token's unfinished pool (tail); a pick whose score is -inf opens nothing,
 * and a cell index of n_kv, out of range, is an empty slot. */
static qsa_sel build_qsa_sel(bctx *b, int il, struct ggml_tensor *cur, struct ggml_tensor *pool_cache) {
    struct ggml_context *ctx = b->ctx;
    const q4_hparams *hp = b->hp;
    const q4_layer *L = &b->m->layer[il];
    const int64_t D = hp->idx_dim, n_pool = b->sh->n_pool, T = b->T;

    qsa_sel r;

    /* pool b lives in row b: the first n_pool rows. The indexer takes the F16 rows as they
     * are: its kernel works on half-precision keys whatever their type, so the F32 copy
     * of the reference graph (a cast of n_pool rows on every step) gave it the same values. */
    struct ggml_tensor *k = ggml_view_2d(ctx, pool_cache, D, n_pool, pool_cache->nb[1], 0);
    k = ggml_reshape_3d(ctx, k, D, 1, n_pool);

    r.qp = ggml_mul_mat(ctx, L->idx_q, cur);
    struct ggml_tensor *q = ggml_reshape_3d(ctx, r.qp, D, hp->idx_heads, T);
    r.qn = q = rms_mul(b, q, L->idx_q_norm);
    r.qr = q = rope(b, q, b->io->pos);

    r.score = ggml_lightning_indexer(ctx, q, k, b->io->idx_w, b->io->pool_mask);   /* [n_pool, T] */
    ggml_format_name(r.score, "indexer_score-%d", il);   /* trace names as in llama.cpp */
    r.top = ggml_top_k(ctx, r.score, b->sh->n_top);
    r.mask = ggml_top_k_mask(ctx, b->io->keep, r.top, r.score, b->io->pool_blocks, b->io->tail);
    return r;
}

/* A gated attention layer with its QSA indexer. Q (with an output gate per
 * head), K and V are projected; Q and K are RMS-normed per head and rotated;
 * K and V go to the caches at the batch's cells, and flash attention (F32
 * accumulation) runs over the first n_kv cells, through the dense causal
 * mask or, on the QSA path, the mask of the selected pools. The output is
 * gated by sigmoid(gate) and projected. An output-free final layer can
 * return a cache write as its graph root. The indexer keys are written on
 * both paths: a token past the dense regime reads the pools of every
 * earlier one. The end of the function sets the order in which the nodes
 * enter the graph, one case per path. */
static struct ggml_tensor *build_attention(bctx *b, int il, struct ggml_tensor *cur) {
    struct ggml_context *ctx = b->ctx;
    const q4_hparams *hp = b->hp;
    const q4_layer *L = &b->m->layer[il];
    const q4_layer_cache *lc = &b->c->l[il];
    const int64_t T = b->T, hd = hp->head_dim, nh = hp->n_head, nkv = hp->n_head_kv;
    const int64_t n_kv = b->sh->n_kv;

    /* The cache writes are also the observable results of an output-free final layer. */
    const qsa_keys qk = build_qsa_keys(b, il, cur);

    /* K and V: n_head_kv heads, each serving n_head / n_head_kv of Q's */
    struct ggml_tensor *Km = ggml_mul_mat(ctx, L->wk, cur);
    struct ggml_tensor *Kn = rms_mul(b, ggml_reshape_3d(ctx, Km, hd, nkv, T), L->k_norm);
    struct ggml_tensor *V = ggml_reshape_3d(ctx, ggml_mul_mat(ctx, L->wv, cur), hd, nkv, T);

    struct ggml_tensor *K = rope(b, Kn, b->io->pos);
    ggml_format_name(K, "Kcur-%d", il);
    ggml_format_name(V, "Vcur-%d", il);

    /* the batch's rows of the caches; attention reads the first n_kv cells
     * through the results of these writes, which orders them before it */
    struct ggml_tensor *kc = ggml_set_rows(ctx, lc->k, ggml_reshape_2d(ctx, K, hd * nkv, T), b->io->kv_idx);
    struct ggml_tensor *vc = ggml_set_rows(ctx, lc->v, ggml_reshape_2d(ctx, V, hd * nkv, T), b->io->kv_idx);
    if (il + 1 == (int) hp->n_layer && b->sh->n_out == 0 && !b->sh->mtp && !getenv("Q4_TRACE")) {
        /* The caller expands the last root. Keep the cache writes and the order of their
         * projections. MTP consumes the layer output; tracing may request it too. */
        struct ggml_tensor *const order[] = { Km, V, qk.k_raw, qk.raw, Kn, vc, qk.rows, K, qk.first, kc };
        for (size_t i = 0; i < sizeof order / sizeof order[0]; i++) {
            if (order[i]) ggml_build_forward_expand(b->gf, order[i]);
        }
        return b->sh->n_new ? qk.pool : kc;
    }

    struct ggml_tensor *mask = b->io->mask;
    qsa_sel sel = { 0 };
    if (b->sh->sparse) {
        sel = build_qsa_sel(b, il, cur, qk.pool);
        mask = sel.mask;
    }

    /* Q and its gate share one projection: each head's hd query values, then its gate. */
    struct ggml_tensor *qg = ggml_mul_mat(ctx, L->wq, cur);
    const size_t es = ggml_element_size(qg);
    struct ggml_tensor *Q = ggml_view_3d(ctx, qg, hd, nh, T, es * hd * 2, es * hd * 2 * nh, 0);
    struct ggml_tensor *Qn = rms_mul(b, Q, L->q_norm);
    Q = rope(b, Qn, b->io->pos);
    ggml_format_name(Q, "Qcur-%d", il);
    struct ggml_tensor *gate = ggml_view_3d(ctx, qg, hd, nh, T, es * hd * 2, es * hd * 2 * nh, es * hd);
    gate = ggml_cont_2d(ctx, gate, hd * nh, T);

    struct ggml_tensor *kv = ggml_view_3d(ctx, kc, hd, nkv, n_kv, ggml_row_size(kc->type, hd), kc->nb[1], 0);
    struct ggml_tensor *vv = ggml_view_3d(ctx, vc, hd, nkv, n_kv, ggml_row_size(vc->type, hd), vc->nb[1], 0);

    /* attention, the heads moved to ne[2] as flash attention takes them */
    struct ggml_tensor *q = ggml_permute(ctx, Q, 0, 2, 1, 3);
    struct ggml_tensor *k = ggml_permute(ctx, kv, 0, 2, 1, 3);
    struct ggml_tensor *v = ggml_permute(ctx, vv, 0, 2, 1, 3);
    const float scale = 1.0f / sqrtf((float) hd);
    struct ggml_tensor *o = ggml_flash_attn_ext(ctx, q, k, v, mask, scale, 0.0f, 0.0f);
    /* n_kv_max bounds the open cells of a mask row: n_top pools of kpool
     * cells and the kpool - 1 cells of the unfinished pool */
    if (b->sh->n_top > 0) {   /* the sparse path, and the dense one on a batch (the session) */
        ggml_flash_attn_ext_set_n_kv_max(o, (int32_t) (hp->kpool * (uint32_t) b->sh->n_top + hp->kpool - 1));
    }
    ggml_prec_set_acc(o, GGML_PREC_F32);
    struct ggml_tensor *att = o;
    o = ggml_reshape_2d(ctx, o, o->ne[0] * o->ne[1], o->ne[2] * o->ne[3]);
    ggml_format_name(o, "kqv_out-%d", il);

    /* the output gate and projection */
    struct ggml_tensor *sg = ggml_sigmoid(ctx, gate);
    struct ggml_tensor *og = o = ggml_mul(ctx, o, sg);
    o = ggml_mul_mat(ctx, L->wo, o);
    ggml_format_name(o, "attn_output-%d", il);

    if (b->sh->n_new == 0) {
        /* One token that completes no pool: the key chain is the mat-vec and its cache row,
         * and the scores read pools that this step does not write, so they stand beside the
         * K cache's rows. Each line is one stage, as below. */
        struct ggml_tensor *const order[] = {
            qg, Km, V, qk.k_raw, sel.qp,          /* the mat-vecs */
            qk.raw, Qn, Kn, vc, gate, sel.qn,     /* cache rows, the norms */
            Q, K, sg, sel.qr,                     /* the rotations */
            kc, sel.score,                        /* rows of the K cache, the pool scores */
            q, k, v,                              /* views only */
            sel.top, sel.mask, att,               /* one group for the Metal backend (GGML patch 0010) */
            og, o,
        };
        for (size_t i = 0; i < sizeof order / sizeof order[0]; i++) {
            if (order[i]) ggml_build_forward_expand(b->gf, order[i]);   /* the sel nodes: only on the QSA path */
        }
    } else if (!b->sh->sparse) {
        /* The order in which the nodes enter the graph is chosen for the Metal backend
         * (docs/OPTIMIZATIONS.md, section 6); the nodes and their results are the same in any
         * order. Dense attention does not read the indexer keys, so their chain of small
         * kernels (7 after the mat-vec) need not run before it: each line below is one stage,
         * a kernel of the attention beside one of the keys. The gate's two kernels move up
         * beside the norms and rotations. The last two key kernels are left to
         * q4_graph_build, which adds them beside the kernels that follow this layer. */
        struct ggml_tensor *const order[] = {
            qg, Km, V, qk.k_raw,          /* the four mat-vecs */
            qk.raw, Qn, Kn, vc, gate,     /* rows of the raw-key and V caches, the q and k norms */
            qk.rows, Q, K, sg,            /* the rotations */
            qk.first, kc,                 /* rows of the K cache */
            att, qk.sum,                  /* attention */
            og, qk.mean,                  /* its gate */
            o, qk.norm,                   /* the output mat-vec */
        };
        for (size_t i = 0; i < sizeof order / sizeof order[0]; i++) ggml_build_forward_expand(b->gf, order[i]);
        b->late[0] = qk.rot;
        b->late[1] = qk.pool;
    } else {
        /* The QSA path, in the same manner. The scores read the pooled keys, so the whole key
         * chain comes first, beside the attention's inputs while those last. The picks, the
         * mask and the attention then follow each other with nothing between them, views
         * included: that run is one group for the Metal backend (GGML patch 0010), which
         * writes the attention's index lists straight from the scores. */
        struct ggml_tensor *const order[] = {
            qg, Km, V, qk.k_raw, sel.qp,          /* the five mat-vecs */
            qk.raw, Qn, Kn, vc, gate, sel.qn,     /* cache rows, the norms */
            qk.rows, Q, K, sg, sel.qr,            /* the rotations */
            qk.first, kc,
            qk.sum, qk.mean, qk.norm, qk.rot, qk.pool,
            sel.score,
            q, k, v,                              /* views only */
            sel.top, sel.mask, att,
            og, o,
        };
        for (size_t i = 0; i < sizeof order / sizeof order[0]; i++) ggml_build_forward_expand(b->gf, order[i]);
    }
    return o;
}

/* -------------------------------------------------------------------- MoE */

/* The MoE feed-forward. A softmax router over n_expert experts; the top
 * n_expert_used by probability, their weights renormalized to sum 1 (the
 * sum clamped from below at 2^-14, as the reference's build_moe_ffn does);
 * SwiGLU experts, weighted and summed. Plus the shared expert, scaled by the
 * sigmoid of its own router row. */
static struct ggml_tensor *build_moe(bctx *b, int il, struct ggml_tensor *cur) {
    struct ggml_context *ctx = b->ctx;
    const q4_hparams *hp = b->hp;
    const q4_layer *L = &b->m->layer[il];
    const int64_t n_embd = hp->n_embd, ne = hp->n_expert, nu = hp->n_expert_used, nt = cur->ne[1];

    /* The order in which the shared expert's nodes enter the graph is chosen for the Metal
     * backend (docs/OPTIMIZATIONS.md, section 6); the nodes and their results are the same
     * in any order. Its three mat-vecs read cur, as the router does: added before the
     * router, they run with it as one stage (the backend's reorder does not look past the
     * routing nodes). */
    struct ggml_tensor *su = NULL, *sg = NULL, *gi = NULL;
    if (L->up_shexp) {
        sg = ggml_mul_mat(ctx, L->gate_shexp, cur);
        su = ggml_mul_mat(ctx, L->up_shexp, cur);
        gi = ggml_mul_mat(ctx, L->gate_inp_shexp, cur);                                    /* [1, T] */
        ggml_build_forward_expand(b->gf, sg);
        ggml_build_forward_expand(b->gf, su);
        ggml_build_forward_expand(b->gf, gi);
    }

    /* the router: probabilities, the chosen experts, their weights */
    struct ggml_tensor *probs = ggml_soft_max(ctx, ggml_mul_mat(ctx, L->gate_inp, cur));   /* [ne, T] */
    ggml_format_name(probs, "ffn_moe_probs-%d", il);
    struct ggml_tensor *sel = ggml_argsort_top_k(ctx, probs, (int) nu);                     /* [nu, T] */
    struct ggml_tensor *w = ggml_get_rows(ctx, ggml_reshape_3d(ctx, probs, 1, ne, nt), sel); /* [1, nu, T] */
    w = ggml_reshape_2d(ctx, w, nu, nt);
    struct ggml_tensor *wsum = ggml_clamp(ctx, ggml_sum_rows(ctx, w), 6.103515625e-5f, INFINITY);
    w = ggml_reshape_3d(ctx, ggml_div(ctx, w, wsum), 1, nu, nt);
    ggml_build_forward_expand(b->gf, w);

    /* the routed experts: up and gate, SwiGLU, down */
    struct ggml_tensor *x = ggml_reshape_3d(ctx, cur, n_embd, 1, nt);
    struct ggml_tensor *up = ggml_mul_mat_id(ctx, L->up_exps, x, sel);
    struct ggml_tensor *gt = ggml_mul_mat_id(ctx, L->gate_exps, x, sel);
    struct ggml_tensor *ex = ggml_mul_mat_id(ctx, L->down_exps, ggml_swiglu_split(ctx, gt, up), sel);   /* [n_embd, nu, T] */
    ggml_build_forward_expand(b->gf, ex);

    /* The rest of the shared expert, added here: its nodes run in the stages of the routed
     * experts' mat-vecs, and the weighted sum below, the shared expert's MUL and ADD and the
     * hyper-connection combine that follows the block are then one run of nodes, which the
     * backend computes in one kernel (GGML patch 0006). */
    struct ggml_tensor *sh = NULL, *g = NULL;
    if (L->up_shexp) {
        sh = ggml_mul_mat(ctx, L->down_shexp, ggml_swiglu_split(ctx, sg, su));
        g  = ggml_sigmoid(ctx, gi);
        ggml_build_forward_expand(b->gf, sh);
        ggml_build_forward_expand(b->gf, g);
    }

    ex = ggml_mul(ctx, ex, w);
    ggml_build_forward_expand(b->gf, ex);

    /* With the views in the graph first, the weighted sum is one run of nodes (the MUL
     * above, the views, the ADDs below), which the backend computes in one kernel, alone or
     * as the head of patch 0006's. In the whole graph that holds for every layer but the one
     * before the n-gram layer: build_ple's first nodes enter the graph between the views and
     * the ADDs of that layer's sum, which is then computed by a MUL and a chain of ADDs.
     * The fused kernels do not round the products as that MUL does, so the two give
     * different bits. q4_graph_build_first builds that layer on its own and has to give the
     * bits of the whole graph: there the views enter the graph with their ADDs
     * (b->sum_apart), the nodes are not one run, and the backend computes them as it does
     * in the whole graph. */
    struct ggml_tensor *views[Q4_TOPK_MAX];
    if (nu > Q4_TOPK_MAX) q4_die("too many experts per token: %lld", (long long) nu);
    for (int64_t i = 0; i < nu; i++) {
        views[i] = ggml_view_2d(ctx, ex, n_embd, nt, ex->nb[2], (size_t) i * ex->nb[1]);
        if (!b->sum_apart) ggml_build_forward_expand(b->gf, views[i]);
    }
    struct ggml_tensor *moe = views[0];
    for (int64_t i = 1; i < nu; i++) moe = ggml_add(ctx, moe, views[i]);
    if (nu == 1) moe = ggml_cont(ctx, moe);

    if (L->up_shexp) moe = ggml_add(ctx, moe, ggml_mul(ctx, sh, g));
    ggml_format_name(moe, "ffn_out-%d", il);
    return moe;
}

/* -------------------------------------------------------------- MTP block */

/* The MTP block predicts the token after the next one. For the token at
 * cell p it reads the token's embedding and h, the trunk's residual after
 * its last layer at cell p - 1 (zeros before the first cell), and gives the
 * logits of the token at p + 1: with the token at p just sampled and not
 * yet evaluated, a draft of its successor. The embedding and each stream of
 * h are RMS-normed and projected together to one stream of the block's
 * residual; then come one attention layer with its own caches (the block
 * attends to its own keys and values at every earlier cell, so it has to
 * see every token the trunk sees), a MoE, a head mixer of its own and the
 * trunk's output matrix. As llama.cpp's graph_mtp (src/models/qwen4exp.cpp).
 *
 * In q4 the block appears twice. A trunk pass with sh->mtp writes the
 * block's cache rows for the batch's cells (build_mtp_rows): the projection,
 * the mixer and the key and value writes, nothing after them, since those
 * rows are all the block's later steps read. And the draft graph
 * (q4_graph_build_draft) runs the whole block for one token. */

/* e [n_embd, T] and h [n_embd * hc, T] -> the block's residual [n_embd, hc, T] */
static struct ggml_tensor *build_mtp_input(bctx *b, struct ggml_tensor *e, struct ggml_tensor *h) {
    struct ggml_context *ctx = b->ctx;
    const int64_t n_embd = b->hp->n_embd, hc = b->hp->hc, T = e->ne[1];
    struct ggml_tensor *hn = rms_mul(b, ggml_reshape_3d(ctx, h, n_embd, hc, T), as_streams(b, b->m->mtp_hnorm));
    struct ggml_tensor *en = rms_mul(b, e, b->m->mtp_enorm);
    en = stream_view(ctx, en, hc);
    struct ggml_tensor *x = ggml_concat(ctx, en, hn, 0);                              /* [2*n_embd, hc, T] */
    x = ggml_mul_mat(ctx, b->m->mtp_eh_proj, ggml_reshape_2d(ctx, x, 2 * n_embd, hc * T));
    return ggml_reshape_3d(ctx, x, n_embd, hc, T);
}

/* The rest of the last layer for every row of the batch, from its token
 * mixer's output: what q4_graph_build computes only for the rows that give
 * logits, and the MTP block needs for all of them. */
static struct ggml_tensor *build_last_tail(bctx *b, struct ggml_tensor *res, struct ggml_tensor *cur,
                                           struct ggml_tensor *inject) {
    const uint32_t il = b->hp->n_layer - 1;
    const q4_layer *L = &b->m->layer[il];
    res = build_hc_combine(b, res, cur, inject);
    hc_mix fm = build_hc_mix(b, res, L->hc_ffn_norm, L->hc_ffn_norm_s, L->hc_ffn_down_inject, L->hc_ffn_up, true);
    return build_hc_combine(b, res, build_moe(b, (int) il, fm.cur), fm.inject);
}

/* The MTP block's side of a trunk pass. h [n_embd, hc, T] is the trunk's
 * residual after its last layer, for every token of the batch. Each token is
 * paired with the residual of the token before it, the first with the one
 * the last pass left in c->mtp.h, and the block's attention keys, values and
 * indexer keys for the batch's cells are written. Then the batch's last
 * residual replaces c->mtp.h, after everything that reads the old one (and
 * with sh->mid the one before it goes to c->mtp.h_mid, to be put back if
 * the last token is taken back). */
static void build_mtp_rows(bctx *b, struct ggml_tensor *h) {
    struct ggml_context *ctx = b->ctx;
    const q4_hparams *hp = b->hp;
    const int il = (int) hp->n_layer;
    const q4_layer *L = &b->m->layer[il];
    const q4_layer_cache *lc = &b->c->l[il];
    const int64_t T = b->sh->T, hc_dim = (int64_t) hp->n_embd * hp->hc, hd = hp->head_dim, nkv = hp->n_head_kv;
    b->T = T;

    struct ggml_tensor *flat = ggml_reshape_2d(ctx, h, hc_dim, T);
    struct ggml_tensor *prev = ggml_reshape_2d(ctx, b->c->mtp.h, hc_dim, 1);
    if (T > 1) prev = ggml_concat(ctx, prev, ggml_view_2d(ctx, flat, hc_dim, T - 1, flat->nb[1], 0), 1);
    struct ggml_tensor *x = build_mtp_input(b, b->io->embd, prev);
    hc_mix am = build_hc_mix(b, x, L->hc_attn_norm, NULL, L->hc_attn_down_inject, L->hc_attn_up, true);

    /* the cache rows, as build_attention writes them */
    const qsa_keys qk = build_qsa_keys(b, il, am.cur);
    struct ggml_tensor *K = ggml_reshape_3d(ctx, ggml_mul_mat(ctx, L->wk, am.cur), hd, nkv, T);
    K = rope(b, rms_mul(b, K, L->k_norm), b->io->pos);
    struct ggml_tensor *V = ggml_mul_mat(ctx, L->wv, am.cur);
    ggml_build_forward_expand(b->gf, ggml_set_rows(ctx, lc->k, ggml_reshape_2d(ctx, K, hd * nkv, T), b->io->kv_idx));
    ggml_build_forward_expand(b->gf, ggml_set_rows(ctx, lc->v, V, b->io->kv_idx));
    ggml_build_forward_expand(b->gf, qk.raw);
    if (b->sh->n_new > 0) ggml_build_forward_expand(b->gf, qk.pool);

    if (b->sh->mid) {
        ggml_build_forward_expand(b->gf, ggml_cpy(ctx,
            ggml_view_1d(ctx, flat, hc_dim, ggml_row_size(flat->type, hc_dim * (T - 2))), b->c->mtp.h_mid));
    }
    ggml_build_forward_expand(b->gf, ggml_cpy(ctx,
        ggml_view_1d(ctx, flat, hc_dim, ggml_row_size(flat->type, hc_dim * (T - 1))), b->c->mtp.h));
}

/* ------------------------------------------------------------------ graph */

/* The inputs an attention layer reads, for the shape of b: positions and
 * cache rows, the dense mask or the QSA selection's inputs, the pools to
 * compute. */
static void build_attn_inputs(bctx *b) {
    const q4_hparams *hp = b->hp;
    const q4_shape *sh = b->sh;
    q4_graph_io *io = b->io;
    const int64_t T = sh->T;
    io->pos    = input(b, GGML_TYPE_I32, 4 * T, 0, "inp_pos");
    io->kv_idx = input(b, GGML_TYPE_I64, T, 0, "inp_kv_idx");
    if (!sh->sparse) io->mask = input(b, GGML_TYPE_F16, sh->n_kv, T, "inp_mask");
    if (sh->n_new > 0) {
        io->new_members = input(b, GGML_TYPE_I32, (int64_t) hp->kpool * sh->n_new, 0, "inp_pool_members");
        io->new_rows    = input(b, GGML_TYPE_I64, sh->n_new, 0, "inp_pool_rows");
        io->new_pos     = input(b, GGML_TYPE_I32, 4 * (int64_t) sh->n_new, 0, "inp_pool_pos");
    }
    if (sh->sparse) {
        io->pool_mask   = input(b, GGML_TYPE_F16, sh->n_pool, T, "inp_pool_mask");
        io->pool_blocks = input(b, GGML_TYPE_I32, hp->kpool, sh->n_pool, "inp_pool_blocks");
        if (!sh->empty_tail) io->tail = input(b, GGML_TYPE_I32, hp->kpool - 1, T, "inp_tail");
        io->idx_w       = input(b, GGML_TYPE_F32, hp->idx_heads, T, "inp_idx_w");
        io->keep        = input(b, GGML_TYPE_F16, sh->n_kv, 0, "inp_keep");
    }
}

/* One forward pass of shape sh: the inputs, the layers (from layer 1 with
 * sh->rest), the head and the candidates. A prefill chunk without outputs
 * (n_out == 0) ends once the last layer's caches and any MTP state are
 * written. io receives the graph's inputs and outputs. */
struct ggml_cgraph *q4_graph_build(struct ggml_context *ctx, struct ggml_context *ictx, const q4_model *m,
                                   const q4_caches *c, const q4_shape *sh, q4_graph_io *io) {
    const q4_hparams *hp = &m->hp;
    memset(io, 0, sizeof *io);
    bctx b = { ctx, ictx, NULL, m, hp, c, sh, io, sh->T, { NULL, NULL }, { NULL, NULL }, false };
    b.gf = ggml_new_graph_custom(ctx, 16384, false);

    const int64_t T = sh->T, n_embd = hp->n_embd, hc = hp->hc;
    /* sh->mtp: the last layer's residual, mixer output and inject of every row, where the
     * graph goes on with the rows that give logits */
    struct ggml_tensor *h_res = NULL, *h_cur = NULL, *h_inj = NULL;

    /* the inputs this shape needs; the session writes them (fill_inputs) */
    if (!sh->rest) io->embd = input(&b, GGML_TYPE_F32, n_embd, T, "model.input_embed");
    build_attn_inputs(&b);
    if (hp->ple_layer >= 0) {
        const int cols = sh->ple_cols ? sh->ple_cols : T;
        io->ple = input(&b, GGML_TYPE_F32, (int64_t) hp->ple_n_heads * hp->ple_head_dim, cols, "inp_ple");
        if (sh->ple_cols) io->ple_index = input(&b, GGML_TYPE_I32, T, 0, "inp_ple_index");
    }

    /* the wide residual starts as hc copies of the embedding; or, with layer 0 already
     * computed for this token (q4_graph_build_first), as what layer 0 left */
    struct ggml_tensor *res = sh->rest ? ggml_reshape_3d(ctx, c->ahead.res, n_embd, hc, T)
        : ggml_repeat_4d(ctx, ggml_reshape_3d(ctx, io->embd, n_embd, 1, T), n_embd, hc, T, 1);

    /* the layers: the n-gram block on its layer, then mixer, token mixer,
     * combine, mixer, MoE, combine. Checklist: build_recurrent_layer repeats
     * this body for layer 0 run ahead */
    for (uint32_t il = sh->rest ? 1 : 0; il < hp->n_layer; il++) {
        const q4_layer *L = &m->layer[il];
        b.T = T;
        if ((int32_t) il == hp->ple_layer) res = build_ple(&b, (int) il, io->ple, res);

        hc_mix am = build_hc_mix(&b, res, L->hc_attn_norm, L->hc_attn_norm_s, L->hc_attn_down_inject, L->hc_attn_up, true);
        struct ggml_tensor *cur = hp->is_recr[il] ? build_deltanet(&b, (int) il, am.cur)
                                                  : build_attention(&b, (int) il, am.cur);
        if (il == hp->n_layer - 1 && sh->n_out == 0) {
            /* The last root completes the cache writes. MTP also needs the residual. */
            ggml_build_forward_expand(b.gf, cur);
            for (int i = 0; i < 2; i++) if (b.late[i]) ggml_build_forward_expand(b.gf, b.late[i]);
            if (sh->mtp) build_mtp_rows(&b, build_last_tail(&b, res, cur, am.inject));
            return b.gf;
        }

        if (il == hp->n_layer - 1 && sh->n_out > 0 && sh->n_out < T) {
            if (sh->mtp) { h_res = res; h_cur = cur; h_inj = am.inject; }
            /* The output rows are a suffix. The inject view shares the stride of the
             * down/inject projection; each view advances by its own token stride. */
            const size_t first = (size_t) (T - sh->n_out);
            cur = ggml_view_2d(ctx, cur, cur->ne[0], sh->n_out, cur->nb[1], first * cur->nb[1]);
            am.inject = ggml_view_2d(ctx, am.inject, hc, sh->n_out, am.inject->nb[1], first * am.inject->nb[1]);
            res = ggml_view_3d(ctx, res, n_embd, hc, sh->n_out, res->nb[1], res->nb[2], first * res->nb[2]);
            b.T = sh->n_out;
        }
        /* the last two kernels of an attention layer's indexer keys (build_attention): the
         * rotation enters the graph before the combine and the cache write after the mixer's
         * norm, so each runs in the stage of the kernel it stands beside */
        if (b.late[0]) ggml_build_forward_expand(b.gf, b.late[0]);
        res = build_hc_combine(&b, res, cur, am.inject);

        hc_mix fm = build_hc_mix(&b, res, L->hc_ffn_norm, L->hc_ffn_norm_s, L->hc_ffn_down_inject, L->hc_ffn_up, true);
        if (b.late[1]) {
            ggml_build_forward_expand(b.gf, fm.xn);
            ggml_build_forward_expand(b.gf, b.late[1]);
        }
        b.late[0] = b.late[1] = NULL;
        res = build_hc_combine(&b, res, build_moe(&b, (int) il, fm.cur), fm.inject);
        ggml_format_name(res, "l_last-%u", il);
    }

    /* the head mixer is the output norm */
    hc_mix head = build_hc_mix(&b, res, m->hc_head_norm, NULL, m->hc_head_down, m->hc_head_up, false);
    ggml_set_name(head.cur, "result_norm");
    if (sh->features) {
        io->hidden = head.cur;
        ggml_set_output(head.cur);
    }
    struct ggml_tensor *logits = ggml_mul_mat(ctx, m->output, head.cur);              /* [n_vocab, n_out] */
    /* La correzione precede la selezione dei candidati: può promuovere
     * anche un token assente dai migliori del modello congelato. */
    if (sh->adapt) {
        const q4_output_adapter *adapter = &m->adapters[sh->adapt];
        struct ggml_tensor *z = ggml_mul_mat(ctx, adapter->a, head.cur);
        logits = ggml_add(ctx, logits, ggml_mul_mat(ctx, adapter->b, z));
    }
    ggml_set_name(logits, "logits");
    io->logits = logits;
    if (sh->want_logits) ggml_set_output(logits);
    ggml_build_forward_expand(b.gf, logits);

    /* the GPU's top-k candidates and their logits, all the sampler reads */
    if (sh->cand_k > 0) {
        /* A pass with drafts gives a row for each token, and each gets a top-k of its own:
         * GGML's Metal backend has a fast kernel for one row of logits and none for more (9
         * against 323 us for two on an M2 Max; docs/OPTIMIZATIONS.md, section 13). */
        struct ggml_tensor *row = sh->mid ? ggml_view_2d(ctx, logits, logits->ne[0], 1, logits->nb[1], 0) : logits;
        struct ggml_tensor *idx = ggml_top_k(ctx, row, sh->cand_k);                  /* [k, n_out] */
        struct ggml_tensor *val = ggml_get_rows(ctx, ggml_reshape_3d(ctx, row, 1, row->ne[0], row->ne[1]), idx);
        ggml_set_name(idx, "top_idx");
        ggml_set_name(val, "top_val");
        ggml_set_output(idx);
        ggml_set_output(val);
        ggml_build_forward_expand(b.gf, idx);
        ggml_build_forward_expand(b.gf, val);
        io->top_idx = idx;
        io->top_val = val;
        for (int j = 0; j < sh->mid; j++) {   /* the rows after each draft */
            row = ggml_view_2d(ctx, logits, logits->ne[0], 1, logits->nb[1], logits->nb[1] * (size_t) (j + 1));
            io->draft_idx[j] = ggml_top_k(ctx, row, sh->cand_k);
            io->draft_val[j] = ggml_get_rows(ctx, ggml_reshape_3d(ctx, row, 1, row->ne[0], 1), io->draft_idx[j]);
            ggml_format_name(io->draft_idx[j], "draft_idx-%d", j);
            ggml_format_name(io->draft_val[j], "draft_val-%d", j);
            ggml_set_output(io->draft_idx[j]);
            ggml_set_output(io->draft_val[j]);
            ggml_build_forward_expand(b.gf, io->draft_idx[j]);
            ggml_build_forward_expand(b.gf, io->draft_val[j]);
        }
        /* the candidate with the highest logit, for the layer 0 that runs ahead (top_k
         * leaves the candidates in no order): beside the gather above with one candidate,
         * two small kernels after it with more */
        if (sh->pick) {
            struct ggml_tensor *best = ggml_view_1d(ctx, idx, 1, 0);
            if (sh->cand_k > 1) {
                struct ggml_tensor *at = ggml_argmax(ctx, ggml_reshape_2d(ctx, val, sh->cand_k, 1));   /* i32 [1] */
                best = ggml_get_rows(ctx, ggml_reshape_2d(ctx, idx, 1, sh->cand_k), at);
            }
            ggml_build_forward_expand(b.gf, ggml_cpy(ctx, best, c->ahead.tok));
        }
    }

    /* The MTP block's rows last: every node above enters the graph where it does without
     * them, so the backend computes the trunk with the same kernels and gives the same bits. */
    if (sh->mtp) build_mtp_rows(&b, h_res ? build_last_tail(&b, h_res, h_cur, h_inj) : res);
    return b.gf;
}

/* One token through a recurrent layer that is neither the n-gram layer nor the last one:
 * the body of the loop of q4_graph_build for such a layer, call for call.
 * Checklist: a change to that loop body is made here too, or the layer run
 * ahead does not give the bits of the whole graph. */
static struct ggml_tensor *build_recurrent_layer(bctx *b, uint32_t il, struct ggml_tensor *res) {
    const q4_layer *L = &b->m->layer[il];
    hc_mix am = build_hc_mix(b, res, L->hc_attn_norm, L->hc_attn_norm_s, L->hc_attn_down_inject, L->hc_attn_up, true);
    struct ggml_tensor *cur = build_deltanet(b, (int) il, am.cur);
    res = build_hc_combine(b, res, cur, am.inject);
    hc_mix fm = build_hc_mix(b, res, L->hc_ffn_norm, L->hc_ffn_norm_s, L->hc_ffn_down_inject, L->hc_ffn_up, true);
    res = build_hc_combine(b, res, build_moe(b, (int) il, fm.cur), fm.inject);
    ggml_format_name(res, "l_last-%u", il);
    return res;
}

/* Layer 0's delta-net state, the one the layer ahead saves and puts back: the
 * cache's first slot when a session with drafts keeps more (q4_layer_cache). */
static struct ggml_tensor *ahead_state(struct ggml_context *ctx, const q4_caches *c) {
    struct ggml_tensor *ssm = c->l[0].ssm;
    return ggml_nelements(ssm) == ggml_nelements(c->ahead.ssm) ? ssm : ggml_view_1d(ctx, ssm, ggml_nelements(c->ahead.ssm), 0);
}

/* No input from the host: the embedding is gathered on the GPU, from
 * c->ahead.embd at the id in c->ahead.tok, which the last step's graph left
 * there. No positions either: a DeltaNet layer rotates nothing, and layer 0
 * is not the n-gram layer. */
struct ggml_cgraph *q4_graph_build_first(struct ggml_context *ctx, const q4_model *m, const q4_caches *c) {
    const q4_hparams *hp = &m->hp;
    const int64_t n_embd = hp->n_embd, hc = hp->hc;
    /* layer 1 has to be the n-gram layer: that is what decides how the whole graph computes
     * layer 0's weighted sum (build_moe) */
    if (hp->n_layer < 2 || !hp->is_recr[0] || hp->ple_layer != 1) q4_die("layer 0 cannot run ahead in this model");
    q4_shape sh = { .T = 1, .n_out = 1 };
    bctx b = { ctx, NULL, NULL, m, hp, c, &sh, NULL, 1, { NULL, NULL }, { NULL, NULL }, true };   /* no inputs from the host */
    b.gf = ggml_new_graph_custom(ctx, 1024, false);

    /* the layer overwrites its two states: they are copied first (build_deltanet adds
     * these nodes where they cost least) */
    b.beside[0] = ggml_cpy(ctx, c->l[0].conv, c->ahead.conv);
    b.beside[1] = ggml_cpy(ctx, ahead_state(ctx, c), c->ahead.ssm);

    struct ggml_tensor *emb = ggml_get_rows(ctx, c->ahead.embd, c->ahead.tok);        /* [n_embd, 1] */
    ggml_set_name(emb, "model.input_embed");
    struct ggml_tensor *res = ggml_repeat_4d(ctx, ggml_reshape_3d(ctx, emb, n_embd, 1, 1), n_embd, hc, 1, 1);
    res = build_recurrent_layer(&b, 0, res);
    ggml_build_forward_expand(b.gf, ggml_cpy(ctx, res, ggml_reshape_3d(ctx, c->ahead.res, n_embd, hc, 1)));
    return b.gf;
}

struct ggml_cgraph *q4_graph_build_undo(struct ggml_context *ctx, const q4_model *m, const q4_caches *c) {
    (void) m;
    struct ggml_cgraph *gf = ggml_new_graph_custom(ctx, 16, false);
    ggml_build_forward_expand(gf, ggml_cpy(ctx, c->ahead.conv, c->l[0].conv));
    ggml_build_forward_expand(gf, ggml_cpy(ctx, c->ahead.ssm, ahead_state(ctx, c)));
    return gf;
}

/* The whole MTP block for one token (see "MTP block" above). The inputs are
 * those of an attention layer and the token's embedding; the outputs are
 * the most likely id (io->top_idx) and its probability (io->top_val), since
 * a draft is a guess that the trunk then checks, and nothing else of the
 * block's logits is used. The mixers run as the
 * trunk's layers' do (fused), the head's too, as in the reference. */
struct ggml_cgraph *q4_graph_build_draft(struct ggml_context *ctx, struct ggml_context *ictx, const q4_model *m,
                                         const q4_caches *c, const q4_shape *sh, q4_graph_io *io) {
    const q4_hparams *hp = &m->hp;
    const int il = (int) hp->n_layer;
    const q4_layer *L = &m->layer[il];
    memset(io, 0, sizeof *io);
    bctx b = { ctx, ictx, NULL, m, hp, c, sh, io, 1, { NULL, NULL }, { NULL, NULL }, false };
    b.gf = ggml_new_graph_custom(ctx, 1024, false);

    io->embd = input(&b, GGML_TYPE_F32, hp->n_embd, 1, "model.input_embed");
    build_attn_inputs(&b);

    struct ggml_tensor *res = build_mtp_input(&b, io->embd, ggml_reshape_2d(ctx, c->mtp.h, (int64_t) hp->n_embd * hp->hc, 1));
    hc_mix am = build_hc_mix(&b, res, L->hc_attn_norm, NULL, L->hc_attn_down_inject, L->hc_attn_up, true);
    struct ggml_tensor *cur = build_attention(&b, il, am.cur);
    /* the indexer's last two kernels, where q4_graph_build puts a layer's */
    if (b.late[0]) ggml_build_forward_expand(b.gf, b.late[0]);
    res = build_hc_combine(&b, res, cur, am.inject);
    hc_mix fm = build_hc_mix(&b, res, L->hc_ffn_norm, NULL, L->hc_ffn_down_inject, L->hc_ffn_up, true);
    if (b.late[1]) {
        ggml_build_forward_expand(b.gf, fm.xn);
        ggml_build_forward_expand(b.gf, b.late[1]);
    }
    res = build_hc_combine(&b, res, build_moe(&b, il, fm.cur), fm.inject);

    hc_mix head = build_hc_mix(&b, res, m->mtp_head_norm, NULL, m->mtp_head_down, m->mtp_head_up, true);
    /* the first sh->vocab rows of the output matrix (q4_shape) */
    struct ggml_tensor *out = m->output;
    if (sh->vocab > 0 && sh->vocab < out->ne[1]) out = ggml_view_2d(ctx, out, out->ne[0], sh->vocab, out->nb[1], 0);
    io->logits = ggml_mul_mat(ctx, out, head.cur);                                    /* [vocab, 1] */
    io->top_idx = ggml_top_k(ctx, io->logits, 1);
    /* and the probability the block gives it, among the ids scanned: how sure the guess is */
    struct ggml_tensor *probs = ggml_soft_max(ctx, io->logits);
    io->top_val = ggml_get_rows(ctx, ggml_reshape_3d(ctx, probs, 1, probs->ne[0], 1), io->top_idx);
    ggml_set_name(io->top_idx, "draft");
    ggml_set_name(io->top_val, "draft_prob");
    ggml_set_output(io->top_idx);
    ggml_set_output(io->top_val);
    ggml_build_forward_expand(b.gf, io->top_idx);
    ggml_build_forward_expand(b.gf, io->top_val);
    return b.gf;
}

struct ggml_cgraph *q4_graph_build_reject(struct ggml_context *ctx, const q4_model *m, const q4_caches *c, int back) {
    const q4_hparams *hp = &m->hp;
    struct ggml_cgraph *gf = ggml_new_graph_custom(ctx, Q4_BACK_NODES, false);
    for (uint32_t il = 0; il < hp->n_layer; il++) {
        const q4_layer_cache *lc = &c->l[il];
        if (lc->conv_hist) {
            /* the slot back tokens back into the first, the history cut from the inputs kept */
            const int64_t D = ggml_nelements(lc->ssm) / (c->drafts + 1), w = m->layer[il].ssm_conv1d->ne[0] - 1;
            const int64_t rows = ggml_nelements(lc->conv) / w;
            ggml_build_forward_expand(gf, ggml_cpy(ctx, conv_hist_view(ctx, lc->conv_hist, w, rows, back),
                                                   ggml_reshape_2d(ctx, lc->conv, w, rows)));
            ggml_build_forward_expand(gf, ggml_cpy(ctx, ggml_view_1d(ctx, lc->ssm, D, ggml_row_size(lc->ssm->type, D * back)),
                                                   ggml_view_1d(ctx, lc->ssm, D, 0)));
        }
        if (lc->ple_conv_hist) {
            const int64_t w = m->ple_conv_dil->ne[0] - 1, rows = ggml_nelements(lc->ple_conv) / w;
            ggml_build_forward_expand(gf, ggml_cpy(ctx, conv_hist_view(ctx, lc->ple_conv_hist, w, rows, back),
                                                   ggml_reshape_2d(ctx, lc->ple_conv, w, rows)));
        }
    }
    if (c->mtp.h_mid) ggml_build_forward_expand(gf, ggml_cpy(ctx, c->mtp.h_mid, c->mtp.h));
    return gf;
}

/* ============================================================================
 * Drafts copied from the context
 * ============================================================================
 *
 * Speculative decoding needs a guess of the next tokens, and the context is
 * one: a model that writes code, edits a file it read, names a variable
 * again or quotes a tool's output says what the context already said. So
 * the guess is copied (prompt lookup decoding): the longest suffix of the
 * context, Q4_COPY_MIN to Q4_COPY_MATCH tokens, is looked up where it last
 * occurred before, and the tokens that followed it there are the draft. A
 * pass evaluates the decode step's token and k of them as one batch; the
 * caller samples as always, and the drafts it does choose need no pass of
 * their own (the session, below, takes back the others).
 *
 * The index. One hash table maps every n-gram of 2 to 8 tokens to the last
 * position where it ended, and a lookup tries the eight-token suffix first,
 * then shorter ones: seven probes, each checked against the tokens, so a
 * collision can lose a match but never make a wrong one. It is filled as
 * the context grows, one position behind it, so that the suffix finds only
 * occurrences before itself. zlib's hash chains (deflate's longest_match)
 * were the other choice: one table of pairs with a chain per position,
 * walked from the most recent; on long agent conversations, where common
 * pairs have chains of thousands, the walk must be capped and then misses
 * the long match deep in the chain, which is the one that pays.
 *
 * How many drafts a pass carries. A pass of r rows costs C(r) passes of one
 * (copy_rows_cost: the rows share the weights they read), and taking drafts
 * back costs u more. With P_j the probability that the first j drafts are
 * all right, a pass with k drafts gives 1 + E[A] tokens, E[A] = P_1 + ... +
 * P_k, for C(k + 1) + u (1 - P_k). The session wants the most tokens per
 * unit of time over the whole run, a ratio of sums, and by the
 * renewal-reward theorem that is E[tokens of a pass] / E[cost of a pass]
 * when the passes are chosen by a fixed rule. Dinkelbach's method turns
 * the ratio into a sum: with lambda the best rate, the best rule maximizes
 * E[tokens] - lambda E[cost] at every pass, and iterating with lambda = the
 * rate so far converges to it. The pass's own token is the same for every
 * k, so k maximizes
 *
 *     P_1 + ... + P_k - lambda (C(k + 1) - C(1) + u (1 - P_k)),
 *
 * and k = 0 (the token alone) when no k makes that positive. For one draft
 * this is the rule Quaerens proved for the MTP block's draft (verify iff
 * p (tau + u) > c2 - c1 + u, tau the time of a token), and that the bar
 * rises as decoding gets faster: a draft that pays at the plain rate may not
 * pay once copies already give three tokens a pass.
 *
 * P_j is counted, not modeled: by class (the length of the suffix matched,
 * and whether the last draft was right in its first token), the drafts
 * found and how many of them were right in their first j tokens, the
 * estimate being right / (drafts + 2) so that an empty class carries none.
 * Every draft found is counted, the ones the rule left out too: the tokens
 * decoded after a pass say how much of its draft was right whether or not
 * the pass carried it (the drafts not answered yet, q4_copy.pend). Nothing
 * here reads the clock: the costs are a table measured once
 * (docs/OPTIMIZATIONS.md, section 14) and the rate is counted in passes of
 * one token, so the drafts of a run are the tokens' alone and two runs of
 * one command make the same passes. */

/* What a pass of r rows costs, in passes of one row, r = 1 .. Q4_COPY_MAX + 1
 * (Apple M2 Max, UD-Q4_K_M: docs/OPTIMIZATIONS.md, section 14). Two rows are
 * section 13's measure; from three on, the line fitted through the passes of
 * every size that Q4_COPY_K forces, 1.94 + 0.134 (r - 5), within 2.5% of
 * section 13's estimate (the prefill of r rows and the head of every row),
 * which the table keeps. */
static const double copy_rows_cost[Q4_COPY_MAX + 2] = { 0.0, 1.0, 1.503, 1.697, 1.807, 1.938, 2.069, 2.207, 2.338 };
#define Q4_COPY_BACK  0.15   /* taking drafts back, in passes of one row (section 14: 0.15 to 0.23 timed) */
#define Q4_COPY_PRIOR 20.0   /* the rate starts as if 20 tokens had come at one pass each */

void q4_copy_init(q4_copy *c, uint32_t n_ctx, int32_t stop) {
    memset(c, 0, sizeof *c);
    /* every position ends one n-gram of each length: a load of at most one half */
    c->bits = 10;
    while (c->bits < 30 && (1ull << c->bits) < 2ull * (Q4_COPY_MATCH - Q4_COPY_MIN + 1) * n_ctx) c->bits++;
    c->at = calloc((size_t) 1 << c->bits, sizeof *c->at);
    if (!c->at) q4_die("out of memory");
    c->stop = stop;
}

void q4_copy_free(q4_copy *c) {
    free(c->at);
    c->at = NULL;
}

/* The hashes of the n-grams ending at tok[e], one token longer at each step:
 * h[m] for the m tokens tok[e - m + 1 .. e], m = 1 .. mmax. Multiplication by
 * the 64-bit golden ratio (Knuth's multiplicative hashing) after each token
 * mixes it into every bit above; the table takes the top bits. */
static void copy_hashes(const int32_t *tok, uint32_t e, int mmax, uint64_t *h) {
    uint64_t x = 0;
    for (int m = 1; m <= mmax; m++) {
        x = (x ^ (uint32_t) tok[e - (uint32_t) m + 1]) * 0x9E3779B97F4A7C15ull;
        h[m] = x;
    }
}

int q4_copy_find(q4_copy *c, const int32_t *tok, uint32_t n, int32_t *draft, int *match) {
    const int shift = 64 - c->bits;
    uint64_t h[Q4_COPY_MATCH + 1];
    *match = 0;
    /* a context shorter than the one indexed is another one */
    if (n < c->n) q4_copy_forget(c);
    /* the n-grams ending at positions up to n - 2 */
    for (uint32_t e = c->n ? c->n - 1 : 0; e + 2 <= n; e++) {
        const int mmax = e + 1 < Q4_COPY_MATCH ? (int) e + 1 : Q4_COPY_MATCH;
        copy_hashes(tok, e, mmax, h);
        for (int m = Q4_COPY_MIN; m <= mmax; m++) c->at[h[m] >> shift] = e + 1;
    }
    c->n = n;
    if (n < Q4_COPY_MIN + 1) return 0;
    /* the suffix, longest first; an occurrence ends at q <= n - 2 and holds m tokens */
    const int mmax = n - 1 < Q4_COPY_MATCH ? (int) n - 1 : Q4_COPY_MATCH;
    copy_hashes(tok, n - 1, mmax, h);
    for (int m = mmax; m >= Q4_COPY_MIN; m--) {
        const uint32_t at = c->at[h[m] >> shift];
        if (at == 0) continue;
        const uint32_t q = at - 1;
        if (q + 2 > n || q + 1 < (uint32_t) m) continue;
        int i = 0;
        while (i < m && tok[q - (uint32_t) i] == tok[n - 1 - (uint32_t) i]) i++;
        if (i < m) continue;   /* a collision */
        int len = 0;
        while (len < Q4_COPY_MAX && q + 1 + (uint32_t) len < n && tok[q + 1 + (uint32_t) len] != c->stop) {
            draft[len] = tok[q + 1 + (uint32_t) len];
            len++;
        }
        *match = m;
        return len;
    }
    return 0;
}

/* A draft answered: the record of its class counts it, and how far it was right. */
static void copy_record(q4_copy *c, const q4_copy_draft *d) {
    c->cnt[d->cls]++;
    for (int j = 0; j < d->right; j++) c->right[d->cls][j]++;
}

/* tok is the next token decoded: each draft not answered compares its next
 * token with it, and is answered at the first difference or at its end. */
static void copy_answer(q4_copy *c, int32_t tok) {
    int kept = 0;
    for (int i = 0; i < c->n_pend; i++) {
        q4_copy_draft *d = &c->pend[i];
        const bool same = d->tok[d->right] == tok;
        if (d->right == 0) c->prev = same;
        if (same) d->right++;
        if (!same || d->right == d->len) copy_record(c, d);
        else c->pend[kept++] = *d;
    }
    c->n_pend = kept;
}

int q4_copy_next(q4_copy *c, const int32_t *tok, uint32_t n, int k_max, int32_t *draft) {
    copy_answer(c, tok[n - 1]);
    q4_copy_draft d;
    int m, k = 0;
    d.len = q4_copy_find(c, tok, n, d.tok, &m);
    if (d.len > 0) {
        d.cls = 2 * ((m < Q4_COPY_MATCH ? m : Q4_COPY_MATCH) - Q4_COPY_MIN) + c->prev;
        d.right = 0;
        /* the rule (the section's comment) */
        const double lambda = (c->tokens + Q4_COPY_PRIOR) / (c->cost + Q4_COPY_PRIOR);
        const double drafts = c->cnt[d.cls] + 2.0;
        double best = 0.0, sum = 0.0;
        for (int j = 1; j <= d.len && j <= k_max; j++) {
            const double p = c->right[d.cls][j - 1] / drafts;
            sum += p;
            const double v = sum - lambda * (copy_rows_cost[j + 1] - 1.0 + Q4_COPY_BACK * (1.0 - p));
            if (v > best) { best = v; k = j; }
        }
        if (c->force > 0) {   /* Q4_COPY_K: the rule set aside, for measuring passes */
            k = d.len < c->force ? d.len : c->force;
            if (k > k_max) k = k_max;
        }
        memcpy(draft, d.tok, (size_t) k * sizeof *draft);
        /* each draft lives at most Q4_COPY_MAX tokens, so there is room; the oldest goes if not */
        if (c->n_pend == Q4_COPY_MAX + 1) {
            copy_record(c, &c->pend[0]);
            memmove(c->pend, c->pend + 1, (size_t) Q4_COPY_MAX * sizeof *c->pend);
            c->n_pend--;
        }
        c->pend[c->n_pend++] = d;
    }
    c->tokens += 1.0;
    c->cost += copy_rows_cost[k + 1];
    return k;
}

void q4_copy_taken(q4_copy *c, int32_t tok) {
    copy_answer(c, tok);
    c->tokens += 1.0;
}

void q4_copy_back(q4_copy *c) { c->cost += Q4_COPY_BACK; }

void q4_copy_end(q4_copy *c) {
    for (int i = 0; i < c->n_pend; i++) copy_record(c, &c->pend[i]);
    c->n_pend = 0;
}

void q4_copy_forget(q4_copy *c) {
    q4_copy_end(c);
    memset(c->at, 0, ((size_t) 1 << c->bits) * sizeof *c->at);
    c->n = 0;
}

/* ============================================================================
 * The session: caches, graph reuse and the host side of a pass
 * ============================================================================
 *
 * A session owns every piece of per-conversation state in one device buffer:
 * the attention K/V and indexer caches (f16, rows = positions) and the
 * recurrent states (f32). A graph is rebuilt only when its shape changes:
 * the batch size, the attention window bucket (256 cells), the mode (dense or
 * QSA) and the outputs. Decoding therefore rebuilds once every 256 tokens and
 * otherwise only rewrites the small input tensors (ds4 research: graph reuse).
 *
 * Cells and positions: cache cell i holds the i-th evaluated token. A text
 * token's M-RoPE position is [p, p, p] with p one past the previous token's;
 * an image's nx * ny tokens share the temporal position p and carry their row
 * and column, [p, p + r, p + c], and the next token continues at
 * p + max(nx, ny) (llama.cpp's mtmd convention). Masks, pools and n-gram
 * histories follow the cell order: within an image the 2D causal order
 * (row, then column) is the cell order, so the dense mask stays triangular.
 *
 * The first layer ahead of time. Between two decode steps the GPU used to wait
 * about 0.3 ms: for the host to wake up, sample, write the inputs and hand the
 * next step over (docs/OPTIMIZATIONS.md, section 10). Layer 0 is a DeltaNet
 * layer and reads nothing from the host but the token's embedding, so the GPU
 * can run it for the token it is most likely to get, the candidate with the
 * highest logit of the step it has just finished, while the host does all that
 * (greedy decoding always takes that token; a sampler often does): its graph
 * (q4_graph_build_first) is queued right behind the step's, and the host waits
 * only for the step, through an event. If the next evaluation is that one
 * token, its graph starts after layer 0 (q4_shape.rest); if it is anything
 * else, a queued copy puts layer 0's two states back (q4_graph_build_undo) and
 * the evaluation runs as it always did. The kernels and their inputs are the
 * same either way, so are the results. It costs an F32 copy of the token
 * embeddings on the GPU (the gather must give the host's values bit for bit)
 * and five small kernels per step, seven when there is more than one candidate.
 * Nothing the host writes may wait for the GPU on this path: the inputs of a
 * graph live in a buffer of the session's on the graph's backend (ensure_graph),
 * not in host memory that the scheduler copies from after a wait.
 *
 * Speculative decoding (q4_session_params.mtp, off by default). A decode step
 * reads every weight once for one token, and a batch of two reads them once
 * for two: the second token costs a fraction of a step (docs/OPTIMIZATIONS.md,
 * section 13). So when the caller evaluates one token and asks for its
 * candidates, the session first asks the model's MTP block for a draft of the
 * token that will follow it (mtp_draft, one small graph), and evaluates the
 * two as a batch. The caller gets the first row's candidates and samples as it
 * always does. If its next evaluation is the draft, that pass has already run:
 * the second row's candidates are handed over at once (held_take). If it is
 * anything else, the draft is taken back (held_back): the batch also left
 * every recurrent state as it was before its last token (q4_shape.mid), a
 * small graph copies those back, and the draft's rows in the attention caches
 * are simply written again by whatever comes next. The caller's sampling
 * decides, so this is exact at any temperature: the tokens are the ones the
 * model's own logits give. What changes is which kernels compute those logits:
 * a batch of two instead of a decode step, the difference there is between a
 * prompt evaluated in chunks of 1 and of 2. It starts in the last bits, and
 * the MoE routers' near-ties turn some of it into small changes of the logits
 * (section 13: over 3200 steps the top token never changed, the mean KL of a
 * step was 4.3e-5 in the worst run). Hence the switch, and the first layer
 * ahead of time is off with it: a batch of two cannot start after layer 0.
 * Every evaluation then also writes the MTP block's cache rows for its cells
 * (q4_shape.mtp), prompts included, or the block would attend to holes.
 *
 * A wrong draft costs the second row of its batch and the copies that take it
 * back, so not every draft is evaluated: the block's graph also gives the
 * probability of its pick, and below Q4_MTP_PMIN the token goes alone. The
 * draft itself is the price of asking, a tenth of a step, most of it the
 * output matrix: it is read only over the ids most text is written in
 * (Q4_DRAFT_VOCAB, mtp_draft). What speculation gains is therefore the
 * text's: much on code, less than nothing on text the block cannot guess.
 * There the session stops drafting for a while (mtp_score).
 *
 * Drafts copied from the context (q4_session_params.copy, off by default,
 * not with mtp) run on the same path with more drafts: the token goes with
 * up to Q4_COPY_MAX tokens the context suggests (q4_copy, the section above,
 * which also decides how many), as a batch of k + 1, and the pass leaves the
 * recurrent states after every row (q4_shape.mid = k: the recurrence's k + 1
 * states in the cache's slots, the inputs of the two convolutions from which
 * any of their histories is cut). The caller takes the drafts one by one
 * while they are the tokens it chooses; at the first one that is not, the
 * states of the rows after it go back (q4_graph_build_reject, one graph for
 * each number of rows taken back). Nothing is asked of the model for a
 * draft, so there is no draft graph and no pause; the first layer ahead of
 * time stays on for the passes of one token, the states it saves being the
 * first slot's. The tolerance is mtp's: a batch instead of a decode step
 * (docs/OPTIMIZATIONS.md, section 14).
 */

#define Q4_KV_BUCKET   256u
#define Q4_GRAPH_NODES 16384
#define Q4_DRAFT_VOCAB 98304     /* the ids a draft is picked from, most of the time (mtp_draft) */
#define Q4_MTP_PMIN    0.3f      /* the least probability of a draft that is evaluated (eval_impl) */

/* A time the session measures of itself (time_add): the mean, 0 until there is one, and
 * how many values it has seen, up to 2. */
typedef struct { double ms; int n; } q4_time;

/* A graph, allocated by its own scheduler, with its inputs and outputs. */
typedef struct {
    ggml_backend_sched_t   sched;         /* owned */
    struct ggml_context   *gctx;          /* owned: the graph's nodes */
    struct ggml_context   *ictx;          /* owned: the graph's inputs (see q4_graph_build) */
    ggml_backend_buffer_t  ibuf;          /* owned: their memory, on the graph's backend */
    struct ggml_cgraph    *gf;
    q4_graph_io            io;
    q4_shape               shape;
    int                    mask_visible[1 + Q4_COPY_MAX];
    bool                   have;
    uint64_t               revision;
} q4_slot;

typedef struct {
    unsigned char *data;
    size_t capacity;
    uint32_t pos, next_pos;
} q4_cache_image;

struct q4_prefix {
    const q4_model *model;
    q4_session_params params;
    q4_cache_image state;
    int32_t *ids;
    bool pool_lazy;
};

struct q4_session {
#ifdef Q4_MISTRAL5
    ds4_vision_span *frames; /* Copie delle griglie per il replay del prefisso, in ordine di posizione. */
    size_t n_frames;
    float *nano_logits;       /* Una sola riga riutilizzata dal campionatore. */
    bool nano_id_only;       /* Dopo la verifica greedy la GPU restituisce solo l'id. */
#endif
    struct ds4_session *nano; /* Cache GDP e attenzione possedute dalla sessione Mistral. */
    q4_model          *m;
    q4_adapter_phase   adapt;
    q4_session_params  p;
    int                ple_tile;

    q4_caches              c;
    struct ggml_context   *cache_ctx;     /* owned */
    ggml_backend_buffer_t  cache_buf;     /* owned */
    bool                   cache_dirty;  /* un grafo o un caricamento può aver scritto nelle cache */
    q4_cache_image prompt_mark;
    q4_wait_fn wait;
    q4_join_fn join;
    void *wait_user;

    q4_slot                all[2];        /* a whole forward pass; [1]: of one token that completes a pool
                                             (eval_impl), which alternates with the other tokens' graph */
    bool                   pool_lazy;     /* a token's pool is computed when the token completes it */

    /* the first layer ahead of time */
    struct {
        bool    on;
        q4_slot rest[2];                  /* a decode step from layer 1 on; [1] as all[1] */
        q4_slot first;                    /* layer 0 for the GPU's token */
        q4_slot undo;                     /* layer 0's states put back */
        struct ggml_context   *ctx;       /* owned: the tensors of q4_ahead, but the embeddings (the model's) */
        ggml_backend_buffer_t  buf;       /* owned */
        ggml_backend_event_t   ev;        /* owned: signaled when a step's outputs are written */
        bool    done;                     /* layer 0 has run, or is queued, for tok */
        int32_t tok;
        uint64_t used, dropped;           /* how many of those layers the next evaluation took, or put back */
        bool    busy;                     /* the GPU may still be running what an evaluation queued */
        int     queued;                   /* evaluations queued since the backend last released its command buffers */
    } ahead;

    /* speculative decoding */
    struct {
        bool    on;
        q4_slot draft[2];                 /* the MTP block for one token; [1] as all[1] */
        q4_slot pair;                     /* a token and the draft of the next, as a batch of two */
        float   p_min;                    /* guesses below it are not evaluated (eval_impl) */
        uint64_t drafted, accepted;       /* drafts evaluated with their token, and those the model then chose */
        uint64_t unsure;                  /* guesses below p_min */
        /* whether drafting pays on this text (mtp_score) */
        q4_time t_one, t_two, t_draft;    /* running means: a pass of one token, of two, a draft */
        double  score;                    /* what the drafts of this window gained, in passes of one token */
        int     n_score;                  /* the drafts in it */
        int     pause, pause_len;         /* evaluations still to go without a draft; the length of the last pause */
        bool    no_pause;                 /* Q4_MTP_PAUSE=0: it never stops drafting */
        uint64_t paused;                  /* evaluations that went without a draft */
    } mtp;

    /* drafts copied from the context (q4_copy) */
    struct {
        bool    on;
        q4_copy c;
        q4_slot pass[Q4_COPY_MAX];        /* a token and k drafts, as a batch: [k - 1], built when first used */
        uint64_t drafted, accepted;       /* drafts evaluated with their token, and those the model then chose */
        uint64_t passes;                  /* the passes that carried them */
    } copy;

    /* Drafts evaluated after the cells in use and not chosen yet: the MTP block's, one at a
     * time, or those copied from the context. The caches hold them past the cells in use. */
    struct {
        int     n;                        /* drafts held (0: none) */
        int     taken;                    /* of them, the first ones the caller has evaluated since: cells in use */
        int32_t tok[Q4_COPY_MAX];
        q4_candidates cand[Q4_COPY_MAX];  /* what follows each, for the caller that chooses it */
        float  *logits;                   /* owned, [c.drafts][n_vocab]: the rows' logits, when the caller reads them */
        bool    have_logits;              /* logits holds them for the drafts held */
    } held;
    q4_slot back[Q4_COPY_MAX];            /* [b - 1]: the states before the last b tokens of a pass put back */

    q4_tokens tokens;                     /* the token of every cell, in order (images: the PLE image token) */
    int32_t  *cell_pos;                   /* owned: [t, y, x] M-RoPE position of every cell, 3 * n_ctx */
    uint32_t  pos;                        /* cells in use */
    uint32_t  next_pos;                   /* temporal position of the next token */

    /* host staging, sized for n_batch tokens (owned) */
    float    *embd;
    int32_t   embd_first_token;
    float    *ple;
    int32_t  *ple_rows;
    int32_t  *pos_buf;
    int64_t  *kv_idx;
    uint16_t *mask;                       /* f16 bits, [n_kv_max, n_batch] */
    int32_t  *i32;
    int64_t  *i64;
    float    *f32;
};

/* ------------------------------------------------------------------ trace */

/* Q4_TRACE=1: print stats of the last token of the named layer outputs, the
 * same points tools/llama_logits --trace prints, to find the first layer that
 * diverges from the reference. Forces a sync per traced node (debug only). */
/* Q4_PROFILE: host time per phase of eval_impl, printed when the session is freed; and the
 * decode passes by rows (rows[r], the first of each size left out: it compiles kernels) with
 * the graphs that take drafts back, run then without overlap so that they can be timed */
static struct {
    double graph, inputs, compute, readback, draft, back, rows[Q4_COPY_MAX + 2];
    long evals, tokens, rebuilds, drafts, n_back, n_rows[Q4_COPY_MAX + 2];
    int nodes, splits;
} prof;
static bool prof_on;

static int trace_tokens;              /* T of the graph being traced */
static const char *trace_dump_dir;    /* Q4_TRACE_DIR: also dump the traced rows */

/* The scheduler's eval callback. Asked first (ask) whether it wants node t,
 * it answers by the name's prefix (keep[], or the comma-separated list in
 * Q4_TRACE_NAMES). Then, for a wanted F32 contiguous node, it prints the
 * last token's row: sum, sum of |x|, two values, L2 norm and an FNV-1a hash
 * of the bits; Q4_TRACE_DIR also gets the row as a file. Called for a node,
 * it returns true, so the computation goes on. */
static bool trace_cb(struct ggml_tensor *t, bool ask, void *user) {
    (void) user;
    static const char *keep[] = { "l_last-", "attn_output-", "linear_attn_out-", "ffn_out-", "ple_conv_out-",
                                  "ffn_moe_probs-", "result_norm", "model.input_embed", NULL };
    const char *only = getenv("Q4_TRACE_NAMES");   /* comma-separated prefixes instead of keep[] */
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
    if (!buf) return true;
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

/* ------------------------------------------------------------ construction */

/* A scheduler over the GPU, when there is one, and the CPU, for graphs of up
 * to graph_size nodes. The GPU is listed first, so it takes every op it
 * supports. Dies on failure. */
static ggml_backend_sched_t new_sched(const q4_model *m, size_t graph_size) {
    ggml_backend_t backends[2];
    int nb = 0;
    if (m->gpu) backends[nb++] = m->gpu;
    backends[nb++] = m->cpu;
    ggml_backend_sched_t sched = ggml_backend_sched_new(backends, NULL, nb, graph_size, false, true);
    if (!sched) q4_die("cannot create the backend scheduler");
    return sched;
}

/* Release a slot's inputs, graph and scheduler; the slot is left zeroed,
 * with no graph. The GPU must be done with them (settle). */
static void slot_free(q4_slot *g) {
    if (g->ibuf) ggml_backend_buffer_free(g->ibuf);
    if (g->ictx) ggml_free(g->ictx);
    if (g->gctx) ggml_free(g->gctx);
    if (g->sched) ggml_backend_sched_free(g->sched);
    memset(g, 0, sizeof *g);
}

/* Prima di leggere o liberare i buffer di un grafo accodato attendiamo
 * il backend della sessione. Anche una sessione CPU accoda il ripristino
 * dello stato quando una bozza viene rifiutata. */
static void settle(q4_session *s) {
    if (!s->ahead.busy) return;
    ggml_backend_synchronize(s->m->gpu ? s->m->gpu : s->m->cpu);
    s->ahead.busy = false;
    s->ahead.queued = 0;
}

/* A cache tensor named cache_WHAT_IL; 1-D when ne1 <= 0. */
static struct ggml_tensor *cache_tensor(struct ggml_context *ctx, enum ggml_type t, int64_t ne0, int64_t ne1,
                                        const char *what, int il) {
    struct ggml_tensor *x = ne1 > 0 ? ggml_new_tensor_2d(ctx, t, ne0, ne1) : ggml_new_tensor_1d(ctx, t, ne0);
    ggml_format_name(x, "cache_%s_%d", what, il);
    return x;
}

/* GGML Metal usa tasselli da 32 colonne per simdgroup e fino a 128 con
 * la Tensor API. Interroghiamo il backend già caricato: una build che ha
 * soltanto la CPU deve poter funzionare senza la libreria Metal. */
static int ple_projection_tile(const q4_model *m) {
#ifdef __APPLE__
    if (!m->gpu || m->hp.ple_layer < 0 || getenv("Q4_TRACE")) return 0;
    const q4_layer *l = &m->layer[m->hp.ple_layer];
    if (l->ple_key->type != GGML_TYPE_BF16 || l->ple_value->type != GGML_TYPE_BF16 ||
        l->ple_key->ne[0] < 32 || l->ple_key->ne[0] % 32 || !ggml_backend_supports_op(m->gpu, l->ple_key)) return 0;
    if (strcmp(ggml_backend_reg_name(ggml_backend_dev_backend_reg(m->gpu_dev)), "MTL") != 0) return 0;
    bool (*supports_family)(ggml_backend_t, int) = dlsym(RTLD_DEFAULT, "ggml_backend_metal_supports_family");
    if (!supports_family || !supports_family(m->gpu, 7)) return 0;
    return supports_family(m->gpu, 10) || getenv("GGML_METAL_TENSOR_ENABLE") ? 128 : 32;
#else
    (void) m;
    return 0;
#endif
}

/* A session over m (borrowed; it must outlive the session). n_ctx defaults
 * to 16384, is rounded up to the 256-cell bucket and capped at the training
 * context; n_batch defaults to 512. The caches take one device buffer,
 * zeroed; the first layer ahead of time is set up when its conditions hold;
 * the host staging is sized for n_batch tokens. No graph is built yet.
 * Dies when memory runs out; the session is owned by the caller
 * (q4_session_free). */
q4_session *q4_session_new(q4_model *m, const q4_session_params *sp) {
    const q4_hparams *hp = &m->hp;
    q4_session *s = calloc(1, sizeof *s);
    if (!s) q4_die("out of memory");
    s->m = m;
    s->p = *sp;

    if (s->p.n_ctx > INT_MAX || s->p.n_batch > INT_MAX) q4_die("invalid session context or batch");
    if (s->p.n_ctx == 0) s->p.n_ctx = 16384;
    if (s->p.n_batch == 0) s->p.n_batch = 512;
    s->p.n_ctx = (uint32_t) q4_round_up(s->p.n_ctx, Q4_KV_BUCKET);
    if (s->p.n_ctx > hp->n_ctx_train) s->p.n_ctx = hp->n_ctx_train;
    s->c.n_ctx = s->p.n_ctx;
#ifdef Q4_MISTRAL5
    if (m->mistral) {
        if (sp->force_qsa || sp->force_dense || (sp->copy && sp->mtp))
            q4_die("incompatible Mistral attention or speculative decoding options");
        if (sp->mtp && (!m->has_mtp || ds4_engine_mtp_draft_tokens(m->mistral) != 2 || s->p.n_batch < 2))
            q4_die("Nano MTP requires an enabled embedded predictor and a batch of at least two");
        s->mtp.on = sp->mtp;
        if (ds4_session_create(&s->nano, m->mistral, (int)s->c.n_ctx)) q4_die("cannot create Mistral session");
        if (sp->copy) {
            const int width = s->p.n_batch > Q4_COPY_MAX ? Q4_COPY_MAX + 1 : (int)s->p.n_batch;
            const int cap = q4_ds4_copy_init(s->nano, width);
            if (cap < 2) q4_die("Nano --copy requires Metal and space for at least two rows");
            s->copy.on = true;
            s->c.drafts = cap - 1;
            q4_copy_init(&s->copy.c, s->c.n_ctx, q4_vocab_find(m->vocab, "[IMG]"));
            const char *force = getenv("Q4_COPY_K");
            if (force) s->copy.c.force = atoi(force);
        }
        return s;
    }
#endif
    s->ple_tile = ple_projection_tile(m);
    /* the indexer scores n_pool = kpool_pad(complete pools) rows (see eval_impl);
     * row n_pool_cap is the spare that absorbs the padding writes */
    s->c.n_pool_cap = (uint32_t) q4_round_up(s->p.n_ctx / hp->kpool + 1, 64);

    s->mtp.on = s->p.mtp && m->has_mtp;
    s->copy.on = s->p.copy && !s->mtp.on;
    s->c.drafts = s->mtp.on ? 1 : s->copy.on ? Q4_COPY_MAX : 0;   /* the most a pass carries */
    if (s->copy.on) {
        q4_copy_init(&s->copy.c, s->c.n_ctx, (int32_t) hp->ple_img_tok);   /* an image's cells are never copied */
        /* Q4_COPY_K=K: every draft found is carried, K tokens of it at most, whatever the rule
         * says: what measures the passes of every size (docs/OPTIMIZATIONS.md, section 14) */
        const char *force = getenv("Q4_COPY_K");
        if (force) s->copy.c.force = atoi(force);
    }
    /* Q4_MTP_PMIN=P: another least probability for a draft to be evaluated (0: every
     * draft is, 2: none) */
    const char *pmin = getenv("Q4_MTP_PMIN");
    s->mtp.p_min = pmin ? (float) atof(pmin) : Q4_MTP_PMIN;
    /* Q4_MTP_PAUSE=0: draft also where it does not pay (mtp_score) */
    const char *pause = getenv("Q4_MTP_PAUSE");
    s->mtp.no_pause = pause && atoi(pause) == 0;
    /* caches: at most four tensors a layer (K, V, the two indexer caches), with speculative
     * decoding the MTP block's four and three states more */
    const size_t n_tensors = ((size_t) hp->n_layer + 1) * 7 + 8;
    struct ggml_init_params ip = { .mem_size = n_tensors * ggml_tensor_overhead(), .no_alloc = true };
    s->cache_ctx = ggml_init(ip);
    const int64_t kv_row = (int64_t) hp->n_head_kv * hp->head_dim;
    const int64_t channels = 2 * (int64_t) hp->ssm_state * hp->ssm_k_heads + (int64_t) hp->ssm_state * hp->ssm_v_heads;
    for (uint32_t il = 0; il < hp->n_layer; il++) {
        q4_layer_cache *lc = &s->c.l[il];
        if (hp->is_recr[il]) {
            const int64_t K = m->layer[il].ssm_conv1d->ne[0];
            lc->conv = cache_tensor(s->cache_ctx, GGML_TYPE_F32, (K - 1) * channels, 0, "conv", (int) il);
            const int64_t D = (int64_t) hp->ssm_state * hp->ssm_state * hp->ssm_v_heads;
            if (s->c.drafts) {
                /* a slot for each state a pass leaves, the inputs it keeps (q4_layer_cache) */
                lc->ssm = ggml_new_tensor_3d(s->cache_ctx, GGML_TYPE_F32, D, 1, s->c.drafts + 1);
                ggml_format_name(lc->ssm, "cache_ssm_%d", (int) il);
                lc->conv_hist = cache_tensor(s->cache_ctx, GGML_TYPE_F32, (s->c.drafts + K - 2) * channels, 0,
                                             "conv_hist", (int) il);
            } else {
                lc->ssm = cache_tensor(s->cache_ctx, GGML_TYPE_F32, D, 0, "ssm", (int) il);
            }
        } else {
            lc->k        = cache_tensor(s->cache_ctx, GGML_TYPE_F16, kv_row, s->c.n_ctx, "k", (int) il);
            lc->v        = cache_tensor(s->cache_ctx, GGML_TYPE_F16, kv_row, s->c.n_ctx, "v", (int) il);
            lc->idx_raw  = cache_tensor(s->cache_ctx, GGML_TYPE_F16, hp->idx_dim, s->c.n_ctx, "idx_raw", (int) il);
            /* one spare row absorbs the padded pool writes */
            lc->idx_pool = cache_tensor(s->cache_ctx, GGML_TYPE_F16, hp->idx_dim, s->c.n_pool_cap + 1, "idx_pool", (int) il);
        }
        if ((int32_t) il == hp->ple_layer) {
            lc->ple_conv = cache_tensor(s->cache_ctx, GGML_TYPE_F32,
                                        (m->ple_conv_dil->ne[0] - 1) * (int64_t) hp->hc * hp->n_embd, 0, "ple_conv", (int) il);
            if (s->c.drafts) {
                const int64_t hist = m->ple_conv_dil->ne[0] - 1;
                lc->ple_conv_hist = cache_tensor(s->cache_ctx, GGML_TYPE_F32,
                                                 ggml_nelements(lc->ple_conv) / hist * (s->c.drafts + hist - 1), 0,
                                                 "ple_conv_hist", (int) il);
            }
        }
    }
    if (s->mtp.on) {
        /* the MTP block's attention, as a trunk layer's, and the residual it reads */
        const int il = (int) hp->n_layer;
        q4_layer_cache *lc = &s->c.l[il];
        lc->k        = cache_tensor(s->cache_ctx, GGML_TYPE_F16, kv_row, s->c.n_ctx, "k", il);
        lc->v        = cache_tensor(s->cache_ctx, GGML_TYPE_F16, kv_row, s->c.n_ctx, "v", il);
        lc->idx_raw  = cache_tensor(s->cache_ctx, GGML_TYPE_F16, hp->idx_dim, s->c.n_ctx, "idx_raw", il);
        lc->idx_pool = cache_tensor(s->cache_ctx, GGML_TYPE_F16, hp->idx_dim, s->c.n_pool_cap + 1, "idx_pool", il);
        s->c.mtp.h     = cache_tensor(s->cache_ctx, GGML_TYPE_F32, (int64_t) hp->n_embd * hp->hc, 0, "mtp_h", il);
        s->c.mtp.h_mid = cache_tensor(s->cache_ctx, GGML_TYPE_F32, (int64_t) hp->n_embd * hp->hc, 0, "mtp_h_mid", il);
    }
    s->cache_buf = ggml_backend_alloc_ctx_tensors(s->cache_ctx, m->gpu ? m->gpu : m->cpu);
    if (!s->cache_buf) q4_die("cannot allocate the session caches (n_ctx %u)", s->c.n_ctx);
    /* zero: masked cells are still multiplied, and 0 * NaN would poison the softmax */
    ggml_backend_buffer_clear(s->cache_buf, 0);

    /* Q4_POOL_LAZY=0: a decode step pools its token's pool even when the token
     * does not complete it (eval_impl) */
    const char *lazy = getenv("Q4_POOL_LAZY");
    s->pool_lazy = !(lazy && atoi(lazy) == 0);

    /* the first layer ahead of time: Metal with shared buffers (the embeddings are written
     * through the tensor's address), a layer 0 that needs only the embedding, no trace
     * (it computes node by node) */
    const char *env = getenv("Q4_AHEAD");
    s->ahead.on = m->gpu && !s->p.no_ahead && !s->mtp.on && !(env && atoi(env) == 0) && !getenv("Q4_TRACE") &&
                  !getenv("GGML_METAL_SHARED_BUFFERS_DISABLE") &&
                  hp->n_layer >= 2 && hp->is_recr[0] && hp->ple_layer == 1;
    if (s->ahead.on) s->ahead.ev = ggml_backend_event_new(m->gpu_dev);
    s->ahead.on = s->ahead.on && s->ahead.ev != NULL;
    if (s->ahead.on) {
        struct ggml_init_params ap = { .mem_size = 4 * ggml_tensor_overhead(), .no_alloc = true };
        s->ahead.ctx = ggml_init(ap);
        q4_ahead *a = &s->c.ahead;
        a->tok  = ggml_new_tensor_1d(s->ahead.ctx, GGML_TYPE_I32, 1);
        a->res  = ggml_new_tensor_1d(s->ahead.ctx, GGML_TYPE_F32, (int64_t) hp->n_embd * hp->hc);
        a->conv = ggml_new_tensor_1d(s->ahead.ctx, GGML_TYPE_F32, ggml_nelements(s->c.l[0].conv));
        a->ssm  = ggml_new_tensor_1d(s->ahead.ctx, GGML_TYPE_F32, ggml_nelements(s->c.l[0].ssm) / (s->c.drafts + 1));
        ggml_set_name(a->tok, "ahead_tok");
        ggml_set_name(a->res, "ahead_res");
        ggml_set_name(a->conv, "ahead_conv");
        ggml_set_name(a->ssm, "ahead_ssm");
        s->ahead.buf = ggml_backend_alloc_ctx_tensors(s->ahead.ctx, m->gpu);
        if (!s->ahead.buf) q4_die("cannot allocate the session's buffers");
        ggml_backend_buffer_clear(s->ahead.buf, 0);
        q4_model_embd_f32_start(m);   /* filled in the background, waited for at the first decode step */
    }

    /* host staging */
    const size_t B = s->p.n_batch;
    const size_t ple_w = (size_t) hp->ple_n_heads * hp->ple_head_dim;
    s->embd     = malloc(B * hp->n_embd * sizeof *s->embd);
    s->embd_first_token = -1;
    s->ple      = malloc((ple_w ? ple_w : 1) * B * sizeof *s->ple);
    s->ple_rows = malloc((hp->ple_n_heads ? hp->ple_n_heads : 1) * B * sizeof *s->ple_rows);
    s->pos_buf  = malloc(4 * B * sizeof *s->pos_buf);
    s->kv_idx   = malloc(B * sizeof *s->kv_idx);
    s->mask     = malloc((size_t) s->c.n_ctx * B * sizeof *s->mask);
    s->cell_pos = malloc((size_t) s->c.n_ctx * 3 * sizeof *s->cell_pos);
    const size_t n_scratch = (size_t) s->c.n_ctx * 4 + 4 * B + 64;
    const size_t pool_cells = (size_t) hp->kpool * s->c.n_pool_cap;
    s->i32      = malloc((n_scratch < pool_cells ? pool_cells : n_scratch) * sizeof *s->i32);
    s->i64      = malloc(n_scratch * sizeof *s->i64);
    s->f32      = malloc((size_t) hp->idx_heads * B * sizeof *s->f32);
    if (!s->embd || !s->ple || !s->ple_rows || !s->pos_buf || !s->kv_idx || !s->mask || !s->cell_pos ||
        !s->i32 || !s->i64 || !s->f32) {
        q4_die("out of memory");
    }
    return s;
}

/* The Q4_PROFILE summary first; then a wait for the GPU, which may still be
 * running a graph that uses what is freed below; then the graphs, the
 * buffers and the host staging. Safe with NULL. */
void q4_session_free(q4_session *s) {
    if (!s) return;
#ifdef Q4_MISTRAL5
    if (s->nano) {
        q4_session_reset(s);
        ds4_session_free(s->nano);
        if (s->copy.on) q4_copy_free(&s->copy.c);
        free(s->nano_logits);
        q4_tokens_free(&s->tokens);
        free(s);
        return;
    }
#endif
    if (prof_on && prof.evals) {
        const double n = (double) prof.evals;
        fprintf(stderr, "profile: %ld evals, %ld tokens, %ld graph builds, %d nodes, %d splits\n"
                        "  per eval ms: graph %.3f  inputs %.3f  compute %.3f  readback %.3f\n",
                prof.evals, prof.tokens, prof.rebuilds, prof.nodes, prof.splits,
                prof.graph / n, prof.inputs / n, prof.compute / n, prof.readback / n);
        if (prof.drafts) fprintf(stderr, "  %ld drafts, %.3f ms each\n", prof.drafts, prof.draft / (double) prof.drafts);
        for (int r = 1; r <= Q4_COPY_MAX + 1; r++) {
            if (prof.n_rows[r] > 1) fprintf(stderr, "  decode passes of %d rows: %ld, %.3f ms each\n", r, prof.n_rows[r] - 1,
                                            prof.rows[r] / (double) (prof.n_rows[r] - 1));
        }
        if (prof.n_back) fprintf(stderr, "  drafts taken back: %ld, %.3f ms each\n", prof.n_back, prof.back / (double) prof.n_back);
        if (s->copy.on) {
            /* the record of every draft found, carried or not: how many were right in their first j tokens */
            uint64_t found = 0, right[Q4_COPY_MAX] = { 0 };
            for (int c = 0; c < Q4_COPY_CLASSES; c++) {
                found += s->copy.c.cnt[c];
                for (int j = 0; j < Q4_COPY_MAX; j++) right[j] += s->copy.c.right[c][j];
            }
            fprintf(stderr, "  drafts found: %llu; right in their first j tokens, j = 1 ..:", (unsigned long long) found);
            for (int j = 0; j < Q4_COPY_MAX; j++) fprintf(stderr, " %llu", (unsigned long long) right[j]);
            fputc('\n', stderr);
        }
    }
    settle(s);
    free(s->prompt_mark.data);
    /* the graphs, then the buffers they used */
    for (int i = 0; i < 2; i++) {
        slot_free(&s->all[i]);
        slot_free(&s->ahead.rest[i]);
    }
    slot_free(&s->ahead.first);
    slot_free(&s->ahead.undo);
    slot_free(&s->mtp.draft[0]);
    slot_free(&s->mtp.draft[1]);
    slot_free(&s->mtp.pair);
    for (int i = 0; i < Q4_COPY_MAX; i++) {
        slot_free(&s->copy.pass[i]);
        slot_free(&s->back[i]);
    }
    if (s->copy.on) q4_copy_free(&s->copy.c);
    free(s->held.logits);
    if (s->ahead.ev) ggml_backend_event_free(s->ahead.ev);
    if (s->ahead.buf) ggml_backend_buffer_free(s->ahead.buf);
    if (s->ahead.ctx) ggml_free(s->ahead.ctx);
    if (s->cache_buf) ggml_backend_buffer_free(s->cache_buf);
    if (s->cache_ctx) ggml_free(s->cache_ctx);
    q4_tokens_free(&s->tokens);
    free(s->embd); free(s->ple); free(s->ple_rows); free(s->pos_buf); free(s->kv_idx);
    free(s->mask); free(s->cell_pos); free(s->i32); free(s->i64); free(s->f32);
    free(s);
}

uint32_t q4_session_pos(const q4_session *s) { return s->pos; }
uint32_t q4_session_n_ctx(const q4_session *s) { return s->c.n_ctx; }

void q4_session_ahead_counts(const q4_session *s, uint64_t *used, uint64_t *dropped) {
    *used = s->ahead.used;
    *dropped = s->ahead.dropped;
}
const q4_tokens *q4_session_tokens(const q4_session *s) { return &s->tokens; }

bool q4_session_mtp(const q4_session *s) { return s->mtp.on; }
bool q4_session_mistral_mtp(const q4_session *s) { return s->nano && s->mtp.on; }
bool q4_session_copy(const q4_session *s) { return s->copy.on; }
void q4_session_copy_counts(const q4_session *s, uint64_t *drafted, uint64_t *accepted, uint64_t *passes) {
    *drafted = s->copy.drafted;
    *accepted = s->copy.accepted;
    *passes = s->copy.passes;
}
void q4_session_mtp_counts(const q4_session *s, uint64_t *drafted, uint64_t *accepted, uint64_t *unsure,
                           uint64_t *paused) {
    *unsure = s->mtp.unsure;
    *paused = s->mtp.paused;
    *drafted = s->mtp.drafted;
    *accepted = s->mtp.accepted;
}

/* Solo l'attesa dell'evento privato della sessione può cedere il turno.
 * La codifica dei comandi e la lettura dei risultati restano seriali. */
bool q4_session_set_dispatch(q4_session *s, q4_wait_fn fn, q4_join_fn join, void *user) {
    if (!s || !s->ahead.on || !s->ahead.ev) return false;
    s->wait = fn;
    s->join = join;
    s->wait_user = user;
    return true;
}

/* Back to an empty context, as a new session: no cells, caches zeroed. A
 * layer 0 run ahead is forgotten: what it wrote is cleared with the rest. */
bool q4_session_reset(q4_session *s) {
#ifdef Q4_MISTRAL5
    if (s->nano) {
        ds4_session_invalidate(s->nano);
        s->nano_id_only = false;
        if (s->copy.on) q4_copy_forget(&s->copy.c);
        for (size_t i = 0; i < s->n_frames; ++i) ds4_vision_embedding_free(&s->frames[i].embedding);
        free(s->frames);
        s->frames = NULL;
        s->n_frames = 0;
        s->pos = s->tokens.n = 0;
        return true;
    }
#endif
    settle(s);              /* a queued layer 0 would write its state after the clear */
    s->ahead.done = false;
    s->held.n = s->held.taken = 0;   /* the drafts' rows are cleared with the rest */
    if (s->copy.on) q4_copy_forget(&s->copy.c);
    s->mtp.score = 0.0;     /* another text: whether drafting pays is asked again */
    s->mtp.n_score = s->mtp.pause = s->mtp.pause_len = 0;
    s->pos = 0;
    s->next_pos = 0;
    s->tokens.n = 0;
    s->prompt_mark.pos = 0;
    if (s->cache_dirty) {
        ggml_backend_buffer_clear(s->cache_buf, 0);
        s->cache_dirty = false;
    }
    return true;
}

/* Il reset di una chat conserva l'esperienza sulle bozze. Le prove
 * accoppiate devono invece iniziare dalla stessa decisione di copia. */
void q4_session_bench_reset(q4_session *s) {
    if (!q4_session_reset(s)) q4_die("cannot reset benchmark session");
    if (s->copy.on) {
        q4_copy *c = &s->copy.c;
        *c = (q4_copy){.at=c->at, .bits=c->bits, .stop=c->stop, .force=c->force};
    }
}

/* --------------------------------------------------------------- host side */

/* The n-gram rows of the token at position p (its predecessors are in s->tokens).
 *
 * The hash of llama.cpp's llm_graph_input_qwen4exp_ple::set_input. ctx[k]
 * is the token k cells back; an EOS, or the start of the context, ends the
 * history, and every older slot reads as EOS (the token's own EOS does not
 * cut). For each n-gram length n = 2..ple_ngram, mixed is the XOR of
 * ctx[j] * mult[j] over j < n, in wrapping 64-bit arithmetic, and each of
 * that length's heads takes row mixed mod vocab[h] + offset[h]. An image
 * cell is in s->tokens as ple_img_tok (eval_impl). Checklist: this must
 * stay the reference's hash bit for bit, or every row gathered changes. */
static void ple_rows_at(const q4_session *s, uint32_t p, int32_t *rows) {
    const q4_hparams *hp = &s->m->hp;
    int64_t ctx[Q4_MAX_NGRAM];
    ctx[0] = s->tokens.data[p];
    bool cut = false;
    for (uint32_t k = 1; k < hp->ple_ngram; k++) {
        const int64_t t = (cut || p < k) ? -1 : s->tokens.data[p - k];
        cut = cut || t < 0 || t == hp->ple_eos;
        ctx[k] = cut ? hp->ple_eos : t;
    }
    uint64_t mixed = (uint64_t) ctx[0] * hp->ple_mult[0];
    for (uint32_t n = 2; n <= hp->ple_ngram; n++) {
        mixed ^= (uint64_t) ctx[n - 1] * hp->ple_mult[n - 1];
        const uint32_t base = (n - 2) * hp->ple_heads_per_ngram;
        for (uint32_t g = 0; g < hp->ple_heads_per_ngram; g++) {
            const uint32_t h = base + g;
            rows[h] = (int32_t) (q4_divu64_mod(&hp->ple_div[h], mixed) + hp->ple_offset[h]);
        }
    }
}

/* Dopo g token uguali, tutte le finestre di lunghezza fino a g hanno gli
 * stessi elementi. Basta raccogliere una volta le righe dell'ultimo gruppo.
 * Si includono fino a g-1 celle precedenti per riconoscere una sequenza
 * che continua dal blocco precedente. */
static int ple_gather_count(const q4_session *s, uint32_t p0, int count) {
    if (count == 1) return 1;
    const uint32_t history = s->m->hp.ple_ngram - 1;
    const size_t limit = p0 >= history ? p0 - history : 0;
    size_t first = (size_t) p0 + count - 1;
    const int32_t token = s->tokens.data[first];
    while (first > limit && s->tokens.data[first - 1] == token) first--;
    const size_t needed = first + history + 1 - p0;
    return needed < (size_t) count ? (int) needed : count;
}

/* Conserva il prefisso misto, il primo tassello completo di colonne
 * uguali e il tassello finale parziale. Le due GEMM mantengono così il
 * kernel, la posizione nel tassello e i controlli al bordo originali. */
static int ple_projection_cols(int tile, int count, int gathered) {
    if (!tile || !gathered || count - gathered + 1 < 2 * tile) return 0;
    const int first = gathered - 1;
    const int aligned = first + (tile - first % tile) % tile;
    const int last = count - count % tile;
    if (last - aligned < 2 * tile) return 0;
    return aligned + tile + count % tile;
}

/* Write size bytes, which must be the whole tensor, into input t, in place
 * in its buffer. The copy is done when this returns, so the caller may
 * reuse its staging at once. A NULL t (an input this shape does not have)
 * is skipped. */
static void set_input(struct ggml_tensor *t, const void *data, size_t size) {
    if (!t) return;
    if (!t->buffer) return;           /* a guard: ensure_graph gives every input a buffer */
    if (size != ggml_nbytes(t)) q4_die("input %s: %zu bytes for a %zu-byte tensor", t->name, size, ggml_nbytes(t));
    ggml_backend_tensor_set(t, data, 0, size);
}

/* Sparse inputs whose contents depend only on this graph's shape and the model.
 * Their slot owns the input buffer until the graph is rebuilt. */
static void fill_sparse_constants(q4_session *s, const q4_graph_io *io, const q4_shape *sh) {
    const q4_hparams *hp = &s->m->hp;
    const size_t cells = (size_t) hp->kpool * sh->n_pool;
    for (size_t cell = 0; cell < cells; cell++)
        s->i32[cell] = cell < (size_t) sh->n_kv ? (int32_t) cell : sh->n_kv;
    set_input(io->pool_blocks, s->i32, cells * sizeof *s->i32);

    const float w = 1.0f / sqrtf((float) hp->idx_dim);
    const size_t weights = (size_t) hp->idx_heads * sh->T;
    for (size_t i = 0; i < weights; i++) s->f32[i] = w;
    set_input(io->idx_w, s->f32, weights * sizeof *s->f32);
    ggml_backend_tensor_memset(io->keep, 0, 0, ggml_nbytes(io->keep));
}

/* Field by field: q4_shape has padding bytes, which memcmp would compare.
 * Checklist: a field added to q4_shape is compared here, or a graph is
 * reused for a shape it was not built for. */
static bool shape_eq(const q4_shape *a, const q4_shape *b) {
    return a->features == b->features && a->adapt == b->adapt &&
           a->T == b->T && a->ple_cols == b->ple_cols && a->n_kv == b->n_kv && a->n_out == b->n_out && a->sparse == b->sparse &&
           a->n_pool == b->n_pool && a->n_new == b->n_new && a->n_top == b->n_top &&
           a->empty_tail == b->empty_tail && a->cand_k == b->cand_k && a->want_logits == b->want_logits &&
           a->rest == b->rest && a->pick == b->pick && a->mtp == b->mtp && a->mid == b->mid && a->vocab == b->vocab;
}

/* Make slot g hold the graph of shape sh: a forward pass, or (draft) the MTP
 * block's graph for one token. Nothing to do when it already does; else the
 * old graph and its inputs go (after settle), the new graph is built, its
 * inputs get their buffer on the graph's backend, and then the scheduler
 * allocates the graph. Dies when memory runs out. */
static void ensure_graph(q4_session *s, q4_slot *g, const q4_shape *sh, bool draft) {
    if (g->have && shape_eq(&g->shape, sh)) return;
    prof.rebuilds++;
    settle(s);   /* the buffers freed below may be in use by a queued graph */
    /* the scheduler, made once per slot and reset for each graph */
    if (!g->sched) {
        g->sched = new_sched(s->m, Q4_GRAPH_NODES);
        if (getenv("Q4_TRACE")) ggml_backend_sched_set_eval_callback(g->sched, trace_cb, NULL);
    }
    ggml_backend_sched_reset(g->sched);
    /* the old graph's contexts and inputs */
    if (g->ibuf) ggml_backend_buffer_free(g->ibuf);
    if (g->ictx) ggml_free(g->ictx);
    if (g->gctx) ggml_free(g->gctx);
    /* the new graph; its inputs are allocated before it (see q4_graph_build) */
    struct ggml_init_params ip = {
        .mem_size = Q4_GRAPH_NODES * ggml_tensor_overhead() * 2 + ggml_graph_overhead_custom(Q4_GRAPH_NODES, false),
        .no_alloc = true,
    };
    struct ggml_init_params ii = { .mem_size = 32 * ggml_tensor_overhead(), .no_alloc = true };
    g->gctx = ggml_init(ip);
    g->ictx = ggml_init(ii);
    g->gf = draft ? q4_graph_build_draft(g->gctx, g->ictx, s->m, &s->c, sh, &g->io)
                  : q4_graph_build(g->gctx, g->ictx, s->m, &s->c, sh, &g->io);
    g->ibuf = ggml_backend_alloc_ctx_tensors(g->ictx, s->m->gpu ? s->m->gpu : s->m->cpu);
    if (!g->ibuf) q4_die("cannot allocate the graph's inputs");
    if (getenv("Q4_PROFILE") && sh->T == 1 && !draft) {
        /* op histogram of the decode graph: the dispatches Metal will encode */
        int cnt[GGML_OP_COUNT + GGML_UNARY_OP_COUNT] = { 0 }, real = 0;
        for (int i = 0; i < ggml_graph_n_nodes(g->gf); i++) {
            const struct ggml_tensor *t = ggml_graph_node(g->gf, i);
            if (t->op == GGML_OP_VIEW || t->op == GGML_OP_RESHAPE || t->op == GGML_OP_PERMUTE ||
                t->op == GGML_OP_TRANSPOSE || t->op == GGML_OP_NONE) continue;
            real++;
            cnt[t->op == GGML_OP_UNARY ? GGML_OP_COUNT + ggml_get_unary_op(t) : t->op]++;
        }
        fprintf(stderr, "decode graph%s: %d nodes, %d compute ops\n", sh->rest ? " after layer 0" : "", ggml_graph_n_nodes(g->gf), real);
        for (int k = 0; k < GGML_OP_COUNT + GGML_UNARY_OP_COUNT; k++)
            if (cnt[k]) fprintf(stderr, "  %-22s %5d\n", k < GGML_OP_COUNT ? ggml_op_name((enum ggml_op) k)
                                                                   : ggml_unary_op_name((enum ggml_unary_op) (k - GGML_OP_COUNT)), cnt[k]);
    }
    if (!ggml_backend_sched_alloc_graph(g->sched, g->gf)) q4_die("cannot allocate the compute graph");
    if (sh->sparse) fill_sparse_constants(s, &g->io, sh);
    if (g->io.ple_index) {
        const int tile = s->ple_tile;
        const int full = sh->T - sh->T % tile;
        const int keep = sh->ple_cols - sh->T % tile;
        for (int i = 0; i < keep; i++) s->i32[i] = i;
        for (int i = keep; i < full; i++) s->i32[i] = keep - tile + i % tile;
        for (int i = full; i < sh->T; i++) s->i32[i] = keep + (i - full);
        set_input(g->io.ple_index, s->i32, (size_t) sh->T * sizeof *s->i32);
    }
    static _Atomic uint64_t serial;
    g->revision = atomic_fetch_add_explicit(&serial, 1, memory_order_relaxed) + 1;
    g->shape = *sh;
    g->mask_visible[0] = -1;
    g->have = true;
}

/* The two graphs of the layer that runs ahead do not depend on the position: built once. */
static void ensure_ahead_graph(q4_session *s, q4_slot *g, bool first) {
    if (g->have) return;
    settle(s);
    g->sched = new_sched(s->m, 1024);
    struct ggml_init_params ip = {
        .mem_size = 1024 * ggml_tensor_overhead() + ggml_graph_overhead_custom(1024, false),
        .no_alloc = true,
    };
    g->gctx = ggml_init(ip);
    g->gf = first ? q4_graph_build_first(g->gctx, s->m, &s->c) : q4_graph_build_undo(g->gctx, s->m, &s->c);
    if (!ggml_backend_sched_alloc_graph(g->sched, g->gf)) q4_die("cannot allocate the compute graph");
    g->have = true;
}

/* Più storie, una sola consegna a Metal. Il piano contiene unicamente
 * puntatori ai nodi già allocati da ciascuna sessione. Non tocca le forme,
 * il router, le posizioni o gli indirizzi delle cache. Il riuso degli
 * indirizzi dopo una riallocazione non basta a rendere valido un piano. */
struct q4_step {
    q4_session *session;
    q4_slot *slot;
};

struct q4_joint {
    struct ggml_context *ctx;
    struct ggml_cgraph *graph;
    uint64_t revision[Q4_JOINT_MAX];
    int width;
};

void q4_joint_free(q4_joint_cache *cache) {
    if (!cache) return;
    for (size_t i = 0; i < sizeof cache->plan / sizeof cache->plan[0]; i++) {
        q4_joint *plan = cache->plan[i];
        if (!plan) continue;
        if (plan->ctx) ggml_free(plan->ctx);
        free(plan);
        cache->plan[i] = NULL;
    }
}

/* Separiamo solo le proiezioni dense a vettore singolo con gli stessi
 * pesi. Raggruppare ciecamente i nodi spezzerebbe le fusioni di Metal.
 * L'aggancio ai pesi funziona anche se i pool si chiudono in passi diversi.
 * Ricostruiamo prima i conteggi d'uso necessari alle fusioni, poi riportiamo
 * per ciascuna storia l'ordine esatto scelto dal suo allocatore. */
static bool joint_plan(q4_joint_cache *cache, q4_step **steps, int count) {
    /* Promuovere il piano usato salva le combinazioni delle due forme
     * per agente. Una revisione cambia anche riutilizzando l'indirizzo. */
    q4_joint **slot = cache->plan;
    const size_t nplan = sizeof cache->plan / sizeof cache->plan[0];
    size_t index = 0;
    for (; index < nplan; index++) {
        q4_joint *cached = slot[index];
        if (!cached || cached->width != count) continue;
        int i = 0;
        while (i < count && cached->revision[i] == steps[i]->slot->revision) i++;
        if (i == count) break;
    }
    const bool hit = index < nplan;
    if (!hit) index = nplan-1;
    q4_joint *plan = slot[index];
    memmove(slot+1,slot,index*sizeof *slot);
    slot[0] = plan;
    if (hit) return true;
    if (!plan) {
        slot[0] = plan = calloc(1, sizeof *plan);
        if (!plan) return false;
    }
    int size = 0;
    for (int i = 0; i < count; ++i) {
        q4_slot *g = steps[i]->slot;
        const int n = ggml_graph_n_nodes(g->gf);
        size += n;
        if (steps[i]->session->m != steps[0]->session->m || ggml_backend_sched_get_n_splits(g->sched) != 1 ||
            ggml_backend_sched_get_tensor_backend(g->sched, g->io.logits) != steps[i]->session->m->gpu) return false;
    }
    if (plan->ctx) ggml_free(plan->ctx);
    *plan = (q4_joint){0};
    const size_t cap = (size_t)count * Q4_GRAPH_NODES;
    plan->ctx = ggml_init((struct ggml_init_params){
        .mem_size = ggml_graph_overhead_custom(cap, false), .no_alloc = true });
    if (!plan->ctx) return false;
    struct ggml_cgraph *graph = plan->graph = ggml_new_graph_custom(plan->ctx, cap, false);
    for (int i = 0; i < count; i++) {
        q4_slot *g = steps[i]->slot;
        plan->revision[i] = g->revision;
        for (int j = 0; j < ggml_graph_n_nodes(g->gf); j++)
            ggml_build_forward_order(graph, ggml_graph_node(g->gf, j));
    }
    if (ggml_graph_n_nodes(graph) != size) return false;
    int pos[Q4_JOINT_MAX] = {0};
    struct ggml_tensor **nodes = ggml_graph_nodes(graph);
    int out = 0;
    for (int j = 0; j < ggml_graph_n_nodes(steps[0]->slot->gf); j++) {
        struct ggml_tensor *p = ggml_graph_node(steps[0]->slot->gf, j);
        if (p->op != GGML_OP_MUL_MAT || !ggml_is_vector(p)) continue;
        struct ggml_tensor *w = p->src[0];
        if ((w->type != GGML_TYPE_Q8_0 && w->type != GGML_TYPE_BF16) || w->ne[0] < 512) continue;
        int target[Q4_JOINT_MAX] = {j};
        bool common = true;
        for (int i = 1; i < count; ++i) {
            struct ggml_cgraph *gf = steps[i]->slot->gf;
            int k = pos[i], n = ggml_graph_n_nodes(gf);
            for (; k < n; ++k) {
                struct ggml_tensor *q = ggml_graph_node(gf, k);
                if (q->op == GGML_OP_MUL_MAT && q->src[0] == w && ggml_is_vector(q)) break;
            }
            if (k == n) { common = false; break; }
            target[i] = k;
        }
        if (!common) continue;
        for (int i = 0; i < count; i++) {
            struct ggml_cgraph *gf = steps[i]->slot->gf;
            int len = target[i]-pos[i];
            memcpy(nodes+out, ggml_graph_nodes(gf)+pos[i], (size_t)len * sizeof *nodes);
            out += len;
            pos[i] = target[i]+1;
        }
        for (int i = 0; i < count; i++) nodes[out++] = ggml_graph_node(steps[i]->slot->gf, target[i]);
    }
    for (int i = 0; i < count; i++) {
        struct ggml_cgraph *gf = steps[i]->slot->gf;
        int len = ggml_graph_n_nodes(gf)-pos[i];
        memcpy(nodes+out, ggml_graph_nodes(gf)+pos[i], (size_t)len * sizeof *nodes);
        out += len;
    }
    if (out != size) return false;
    plan->width = count;
    return true;
}

/* Il ripiego è lecito solo prima di consegnare il grafo. Dopo la consegna
 * un errore vale per l'intero gruppo: ripeterlo riscriverebbe lo stato.
 * Un evento dopo l'ultima testa protegge i risultati di tutte le storie. */
bool q4_joint_run(q4_joint_cache *cache, q4_step **steps, int count, enum ggml_status *status) {
    if (!cache || !steps || !status || count < 2 || count > Q4_JOINT_MAX) return false;
    for (int i = 0; i < count; ++i) {
        if (!steps[i]) return false;
        for (int j = 0; j < i; ++j)
            if (steps[j]->session == steps[i]->session) return false;
    }
    q4_session *first = steps[0]->session;
    enum ggml_status (*compute)(ggml_backend_t, struct ggml_cgraph *) = NULL;
#ifdef __APPLE__
    compute = dlsym(RTLD_DEFAULT, "ggml_backend_metal_graph_compute_joint");
#endif
    if (!compute || !joint_plan(cache, steps, count)) return false;
    *status = compute(first->m->gpu, cache->plan[0]->graph);
    for (int i = 0; i < count; ++i) {
        q4_session *s = steps[i]->session;
        s->ahead.busy = true;
        s->ahead.queued++;
    }
    if (*status == GGML_STATUS_SUCCESS) {
        ggml_backend_event_record(first->ahead.ev, first->m->gpu);
        for (int i = 0; i < count && *status == GGML_STATUS_SUCCESS; ++i) {
            q4_slot *g = &steps[i]->session->ahead.first;
            *status = ggml_backend_sched_graph_compute_async(g->sched, g->gf);
        }
        ggml_backend_event_synchronize(first->ahead.ev);
    }
    return true;
}

/* The layer 0 that ran ahead is not for the evaluation that follows: its states go back.
 * Queued behind it, so nothing waits. */
static void ahead_drop(q4_session *s) {
    if (!s->ahead.done) return;
    s->ahead.done = false;
    s->ahead.dropped++;
    ensure_ahead_graph(s, &s->ahead.undo, false);
    if (ggml_backend_sched_graph_compute_async(s->ahead.undo.sched, s->ahead.undo.gf) != GGML_STATUS_SUCCESS) {
        q4_die("cannot restore the first layer's state");
    }
    s->ahead.busy = true;
}

/* Ogni riga contiene un prefisso visibile e una coda mascherata. Quando
 * un grafo di decodifica o di verifica delle bozze viene riusato, per
 * ciascuna riga cambia solo l’intervallo fra la vecchia e la nuova
 * frontiera. La prima visita carica tutta la maschera in una volta. */
static void fill_attention_mask(q4_slot *g, uint16_t *staging, uint32_t p0, uint32_t kpool) {
    const bool sparse = g->shape.sparse;
    struct ggml_tensor *mask = sparse ? g->io.pool_mask : g->io.mask;
    const int width = (int) mask->ne[0];
    const int rows = g->shape.T;
    const bool track = rows <= 1 + Q4_COPY_MAX;
    const bool reuse = track && g->mask_visible[0] >= 0;
    for (int i = 0; i < rows; i++) {
        const uint64_t cells = (uint64_t) p0 + (uint32_t) i + 1;
        const uint64_t prefix = sparse ? cells / kpool : cells;
        const int visible = prefix < (uint64_t) width ? (int) prefix : width;
        int first = 0, end = width;
        if (reuse) {
            const int old = g->mask_visible[i];
            first = visible < old ? visible : old;
            end = visible > old ? visible : old;
        }
        uint16_t *row = staging + (size_t) i * width;
        memset(row + first, 0, (size_t) (visible - first) * sizeof *row);
        for (int c = visible; c < end; c++) row[c] = Q4_F16_NEG_INF;
        if (reuse && first < end) {
            const size_t offset = ((size_t) i * width + first) * sizeof *row;
            ggml_backend_tensor_set(mask, row + first, offset, (size_t) (end - first) * sizeof *row);
        }
        if (track) g->mask_visible[i] = visible;
    }
    if (!reuse) set_input(mask, staging, (size_t) width * rows * sizeof *staging);
}

/* p0 is the first cell of the batch; image_rows, when not NULL, are the
 * batch's input embeddings (an image), used as they are in place of the
 * token embeddings.
 *
 * Writes the per-pass inputs from s->tokens and s->cell_pos,
 * which already hold the batch's cells. The staging buffers (s->mask,
 * s->i32, s->pos_buf...) serve one input after another: set_input has
 * copied the last one before the next is filled. */
static void fill_inputs(q4_session *s, q4_slot *g, uint32_t p0, const float *image_rows, int gather) {
    const q4_graph_io *io = &g->io;
    const q4_shape *sh = &g->shape;
    const q4_model *m = s->m;
    const q4_hparams *hp = &m->hp;
    const int T = sh->T;

    /* embeddings and n-gram rows, gathered from the mapped files */
    if (io->embd) {   /* not when layer 0 has already run for this token */
        const float *rows = image_rows;
        if (!rows) {
            /* La prima riga rimane valida fra due passaggi sullo stesso token,
             * anche quando la bozza MTP viene scartata. Le immagini usano un altro buffer. */
            const int32_t first = s->tokens.data[p0];
            const int begin = first == s->embd_first_token ? 1 : 0;
            for (int i = begin; i < T; i++) {
                q4_embed_token(m, s->tokens.data[p0 + i], s->embd + (size_t) i * hp->n_embd);
            }
            s->embd_first_token = first;
            rows = s->embd;
        }
        set_input(io->embd, rows, (size_t) T * hp->n_embd * sizeof *rows);
    }
    if (io->ple) {
        const uint32_t H = hp->ple_n_heads;
        const int cols = (int) io->ple->ne[1];
        const size_t width = (size_t) H * hp->ple_head_dim;
        for (int i = 0; i < gather; i++) ple_rows_at(s, p0 + (uint32_t) i, s->ple_rows + (size_t) i * H);
        q4_embed_ple_rows(m, s->ple_rows, (int) (gather * H), s->ple);
        const float *last = s->ple + (size_t) (gather - 1) * width;
        for (int i = gather; i < cols; i++) memcpy(s->ple + (size_t) i * width, last, width * sizeof *last);
        set_input(io->ple, s->ple, (size_t) cols * width * sizeof *last);
    }

    /* M-RoPE planes t, y, x, and an unused fourth (its section is empty) */
    for (int i = 0; i < T; i++) {
        const int32_t *cp = s->cell_pos + 3 * (size_t) (p0 + (uint32_t) i);
        s->pos_buf[i] = cp[0];
        s->pos_buf[T + i] = cp[1];
        s->pos_buf[2 * T + i] = cp[2];
        s->pos_buf[3 * T + i] = 0;
        s->kv_idx[i] = (int64_t) (p0 + (uint32_t) i);
    }
    set_input(io->pos, s->pos_buf, (size_t) 4 * T * sizeof(int32_t));
    set_input(io->kv_idx, s->kv_idx, (size_t) T * sizeof(int64_t));

    fill_attention_mask(g, s->mask, p0, hp->kpool);

    /* pools touched by this batch are re-pooled; padding writes the spare row */
    {
        const uint32_t kp = hp->kpool;
        const uint32_t b0 = p0 / kp, b1 = (p0 + (uint32_t) T - 1) / kp;
        for (int j = 0; j < sh->n_new; j++) {
            const uint32_t b = b0 + (uint32_t) j;
            const bool live = b <= b1;
            for (uint32_t i = 0; i < kp; i++) s->i32[(size_t) j * kp + i] = (int32_t) (live ? b * kp + i : i);
            s->i64[j] = live ? (int64_t) b : (int64_t) s->c.n_pool_cap;
            /* a pooled key is rotated at its first member's position */
            const int32_t *cp = s->cell_pos + 3 * (size_t) (b * kp);
            s->pos_buf[j]                 = live ? cp[0] : 0;
            s->pos_buf[sh->n_new + j]     = live ? cp[1] : 0;
            s->pos_buf[2 * sh->n_new + j] = live ? cp[2] : 0;
            s->pos_buf[3 * sh->n_new + j] = 0;
        }
        set_input(io->new_members, s->i32, (size_t) kp * sh->n_new * sizeof(int32_t));
        set_input(io->new_rows, s->i64, (size_t) sh->n_new * sizeof(int64_t));
        set_input(io->new_pos, s->pos_buf, (size_t) 4 * sh->n_new * sizeof(int32_t));
    }

    if (io->tail) {
        const uint32_t kp = hp->kpool;
        const int n_kv = sh->n_kv;
        /* the cells of the unfinished pool, n_kv marks an empty slot */
        for (int i = 0; i < T; i++) {
            const uint32_t p = p0 + (uint32_t) i;
            const uint32_t base = (p + 1) / kp * kp;
            for (uint32_t j = 0; j < kp - 1; j++) {
                const uint32_t cell = base + j;
                s->i32[(size_t) i * (kp - 1) + j] = cell <= p ? (int32_t) cell : n_kv;
            }
        }
        set_input(io->tail, s->i32, (size_t) (kp - 1) * T * sizeof(int32_t));
    }
}

/* --------------------------------------------------------------------- eval */

/* The part of a shape that follows from the cells of a batch, T of them
 * from p0: the attention window, the path, the pools. Returns which of a
 * slot pair the graph belongs in (1: one token that completes a pool). */
static int shape_cells(const q4_session *s, uint32_t p0, int T, q4_shape *sh) {
    const q4_hparams *hp = &s->m->hp;
    const uint32_t p_last = p0 + (uint32_t) T - 1;
    /* the first position that sees more than top_k/kpool complete pools (2051):
     * before it the QSA selection is the whole causal set */
    const uint32_t dense_limit = hp->idx_top_k + hp->kpool - 1;
    /* the cells attended to, rounded up to the bucket so that decoding reuses
     * one graph for 256 steps */
    sh->T = T;
    sh->n_kv = (int) q4_round_up(p_last + 1, Q4_KV_BUCKET);
    if ((uint32_t) sh->n_kv > s->c.n_ctx) sh->n_kv = (int) s->c.n_ctx;
    sh->sparse = !s->p.force_dense && (s->p.force_qsa || p_last >= dense_limit);
    /* Pools touched by a batch are pooled again from their raw keys. A pool is read
     * only once it is complete (fill_inputs: the pool mask), so one token pools the
     * pool it belongs to only if it is the pool's last: three decode steps in four
     * leave the chain of seven small kernels out of every attention layer. That is a
     * second graph, kept beside the first since the two alternate. */
    const bool completes = (p_last + 1) % hp->kpool == 0;
    /* Nel grafo riservato alla fine di un blocco la coda inizierebbe
     * dopo il token corrente. Un input assente equivale ai soli indici
     * fuori intervallo; il grafo condiviso di pooling anticipato li conserva. */
    sh->empty_tail = sh->sparse && T == 1 && s->pool_lazy && completes;
    /* (T + kpool - 2) / kpool + 1: the most pools that T consecutive
     * cells can touch, when the first is the last cell of its pool;
     * fill_inputs pads the slots left over */
    const int kp = (int) hp->kpool;
    sh->n_new = T == 1 && s->pool_lazy ? completes : (T + kp - 2) / kp + 1;
    if (sh->sparse || T > 1) {
        /* as llama.cpp's kpool_pad: the complete pools plus one, padded to 64
         * (at least 64). Pools past the complete ones are masked; the count
         * fixes the top-k width and with it flash attention's row order, so
         * it must match the reference for bit-identical logits. The dense
         * path of a batch needs it too: llama.cpp always attends through
         * the QSA selection, whose n_kv_max hint sends Metal to the sparse
         * attention kernel; on a batch the dense kernel rounds differently
         * (KL 0.2 on a 322-token prompt). The hint costs 3% of prefill.
         * Decoding keeps the dense kernel: on one token it differs only
         * past position 1024 and by KL 4.5e-9, and the hint would cost 3%
         * of decode speed (docs/OPTIMIZATIONS.md, section 2). */
        const uint32_t n_complete = (p_last + 1) / hp->kpool;
        uint32_t np = (uint32_t) q4_round_up(n_complete + 1, 64);
        if (np > s->c.n_pool_cap) np = s->c.n_pool_cap;
        sh->n_pool = (int) np;
        const int top = (int) (hp->idx_top_k / hp->kpool);
        sh->n_top = sh->n_pool < top ? sh->n_pool : top;
    }
    return T == 1 && s->pool_lazy && completes;
}

#define Q4_MTP_WINDOW    32      /* the drafts mtp_score decides on */
#define Q4_MTP_MARGIN    0.05    /* what a draft must gain on average, in passes of one token */
#define Q4_MTP_PAUSE     32      /* decode steps without a draft when drafting does not pay, the first time */
#define Q4_MTP_PAUSE_MAX 256     /* and at most, each pause in a row being twice the last */

/* A running mean of a time, weight 1/16 for a new value. The first value is
 * left out: the first run of a graph also compiles its kernels. */
static void time_add(q4_time *t, double ms) {
    if (t->n == 0) { t->n = 1; return; }
    if (t->n == 1) { t->n = 2; t->ms = ms; return; }
    t->ms += (ms - t->ms) / 16.0;
}

/* Whether drafting pays is the text's: on code nine drafts in ten are right,
 * on a novel half of the few the block is sure of, and there every draft is
 * a tenth of a step lost and every wrong one half a step more. So the
 * session keeps the account, in its own times: a draft that came out right
 * gained a pass of one token (right = 1); every draft cost its own time,
 * and one that was evaluated the difference between a pass of two and a
 * pass of one. Every Q4_MTP_WINDOW drafts it looks at their mean: under
 * Q4_MTP_MARGIN (the account leaves out what it cannot time, the copies
 * that take a wrong draft back), the session decodes without drafts for a
 * while, then tries again; each pause in a row is twice the last, so a text
 * that never pays is asked less and less often. A shorter window pauses
 * too often by chance on a text where drafting pays a little (an essay:
 * three drafts in four right, where two in three break even); this one
 * still does now and then.
 *
 * The times are the clock's, so which steps a session drafts is no longer
 * the tokens' alone: two runs of one command may draft different steps, and
 * their logits then differ as a batch of two differs from a step.
 * Q4_MTP_PAUSE=0 turns the pause off for a run that must repeat itself. */
static void mtp_score(q4_session *s, int right, bool evaluated) {
    if (s->mtp.no_pause) return;
    /* no pass of one token timed yet: about two thirds of a pass of two */
    const double one = s->mtp.t_one.ms > 0.0 ? s->mtp.t_one.ms : s->mtp.t_two.ms / 1.5;
    if (one <= 0.0 || s->mtp.t_draft.ms <= 0.0) return;
    s->mtp.score += right - (s->mtp.t_draft.ms + (evaluated ? s->mtp.t_two.ms - one : 0.0)) / one;
    if (++s->mtp.n_score < Q4_MTP_WINDOW) return;
    const bool pays = s->mtp.score >= Q4_MTP_MARGIN * Q4_MTP_WINDOW;
    s->mtp.score = 0.0;
    s->mtp.n_score = 0;
    if (pays) {
        s->mtp.pause_len = 0;
        return;
    }
    s->mtp.pause_len = s->mtp.pause_len ? 2 * s->mtp.pause_len : Q4_MTP_PAUSE;
    if (s->mtp.pause_len > Q4_MTP_PAUSE_MAX) s->mtp.pause_len = Q4_MTP_PAUSE_MAX;
    s->mtp.pause = s->mtp.pause_len;
}

/* The model chose the next draft held: its pass has run, the cell is in use,
 * and what follows it is what that pass left (cand, and logits_out when not
 * NULL). The last one taken leaves nothing held. */
static void held_take(q4_session *s, q4_candidates *cand, float *logits_out) {
    const int j = s->held.taken++;
    const size_t n_vocab = s->m->hp.n_vocab;
    q4_tokens_push(&s->tokens, s->held.tok[j]);
    s->pos++;
    s->next_pos++;
    *cand = s->held.cand[j];
    if (logits_out) memcpy(logits_out, s->held.logits + (size_t) j * n_vocab, n_vocab * sizeof(float));
    if (s->mtp.on) {
        s->mtp.accepted++;
        mtp_score(s, 1, true);
    } else {
        s->copy.accepted++;
        q4_copy_taken(&s->copy.c, s->held.tok[j]);
    }
    if (s->held.taken == s->held.n) s->held.n = s->held.taken = 0;
}

/* The drafts held that are left are not what comes next: the recurrent
 * states, and the residual the MTP block reads, go back to what they were
 * before them (q4_graph_build_reject, a graph for each number of tokens
 * taken back). Queued, so nothing waits; the drafts' rows in the attention
 * caches stay, past the cells in use, until the next evaluation writes
 * those cells. */
static void held_back(q4_session *s) {
    const int back = s->held.n - s->held.taken;
    if (back <= 0) return;
    s->held.n = s->held.taken = 0;
    if (s->mtp.on) mtp_score(s, 0, true);
    else q4_copy_back(&s->copy.c);
    q4_slot *g = &s->back[back - 1];
    if (!g->have) {
        settle(s);
        g->sched = new_sched(s->m, Q4_BACK_NODES);
        struct ggml_init_params ip = {
            .mem_size = Q4_BACK_NODES * ggml_tensor_overhead() + ggml_graph_overhead_custom(Q4_BACK_NODES, false),
            .no_alloc = true,
        };
        g->gctx = ggml_init(ip);
        g->gf = q4_graph_build_reject(g->gctx, s->m, &s->c, back);
        if (!ggml_backend_sched_alloc_graph(g->sched, g->gf)) q4_die("cannot allocate the compute graph");
        g->have = true;
    }
    if (prof_on) {
        const double t0 = q4_now_ms();
        if (ggml_backend_sched_graph_compute(g->sched, g->gf) != GGML_STATUS_SUCCESS) q4_die("cannot take back a draft");
        prof.back += q4_now_ms() - t0;
        prof.n_back++;
        return;
    }
    if (ggml_backend_sched_graph_compute_async(g->sched, g->gf) != GGML_STATUS_SUCCESS) q4_die("cannot take back a draft");
    s->ahead.busy = true;
}

/* The MTP block's guess of the token that will follow tok, which is about
 * to be evaluated at the next cell, and the probability the block gives it
 * (prob). The block's graph reads that cell as a pass does, so the cell is
 * filled for it and released again. False when the GPU computation fails. */
static bool mtp_draft(q4_session *s, int32_t tok, int32_t *draft, float *prob) {
    const uint32_t p = s->pos;
    const double t0 = q4_now_ms();
    q4_tokens_push(&s->tokens, tok);
    int32_t *cp = s->cell_pos + 3 * (size_t) p;
    cp[0] = cp[1] = cp[2] = (int32_t) s->next_pos;

    q4_shape sh = { 0 };
    q4_slot *g = &s->mtp.draft[shape_cells(s, p, 1, &sh)];
    sh.n_out = 1;
    sh.cand_k = 1;
    /* The draft is picked among the first Q4_DRAFT_VOCAB ids, unless the text has left
     * them: two of the last 32 tokens beyond, and it is picked among all. (ds4's rule and
     * numbers for this model: the low ids are the vocabulary most text is written in.) */
    int beyond = 0;
    for (uint32_t i = p >= 31 ? p - 31 : 0; i <= p; i++) beyond += s->tokens.data[i] >= Q4_DRAFT_VOCAB;
    sh.vocab = beyond >= 2 || s->m->hp.n_vocab <= Q4_DRAFT_VOCAB ? 0 : Q4_DRAFT_VOCAB;
    ensure_graph(s, g, &sh, true);
    fill_inputs(s, g, p, NULL, 0);
    const enum ggml_status st = ggml_backend_sched_graph_compute(g->sched, g->gf);
    s->ahead.busy = false;
    s->ahead.queued = 0;
    s->tokens.n--;
    if (st != GGML_STATUS_SUCCESS) return false;
    ggml_backend_tensor_get(g->io.top_idx, draft, 0, sizeof *draft);
    ggml_backend_tensor_get(g->io.top_val, prob, 0, sizeof *prob);
    const double t = q4_now_ms() - t0;
    time_add(&s->mtp.t_draft, t);
    if (prof_on) { prof.draft += t; prof.drafts++; }
    return true;
}

/* Il campionatore vuole solo i k logit maggiori, mai le probabilità
 * normalizzate sull'intero lessico. A lista piena basta un confronto con
 * l'ultimo per scartare quasi tutti i valori. Gli id arrivano in ordine
 * crescente, quindi una parità non sposta mai un candidato precedente. */
bool q4_candidates_top(q4_candidates *out, const float *logits, int n, int k) {
    if (!out) return false;
    out->n = 0;
    if (!logits || n < 1 || k < 1) return false;
    if (k > Q4_TOPK_MAX) k = Q4_TOPK_MAX;
    float cut = -INFINITY;
    int count = 0;
    for (int i = 0; i < n; ++i) {
        const float x = logits[i];
        if (!(x > cut) || !q4_float_is_finite(x)) continue;
        if (count < k) ++count;
        int j = count - 1;
        while (j > 0 && x > out->logit[j - 1]) {
            out->logit[j] = out->logit[j - 1];
            out->id[j] = out->id[j - 1];
            --j;
        }
        out->logit[j] = x;
        out->id[j] = i;
        if (count == k) cut = out->logit[k - 1];
    }
    out->n = count;
    return count > 0;
}

#ifdef Q4_MISTRAL5
/* L'agente può liberare l'immagine appena valutata. Il backend deve
 * poter ricostruire il prefisso anche dopo un successivo turno di testo. */
static bool mistral_frame(q4_session *s, const q4_image *img, int count) {
    if (!img->layout || count <= 0) return false;
    ds4_vision_span *f = realloc(s->frames, (s->n_frames+1) * sizeof *f);
    if (!f) return false;
    s->frames = f;
    size_t bytes = (size_t)count * img->n_embd * sizeof(float);
    float *copy = malloc(bytes);
    if (!copy) return false;
    memcpy(copy, img->embd, bytes);
    ds4_vision_span *span = &f[s->n_frames++];
    *span = (ds4_vision_span){.token_start = s->pos, .embedding = {
        .data = copy, .token_count = (uint32_t)count,
        .grid_width = (uint32_t)img->nx - (img->layout[count-1] == q4_vocab_find(s->m->vocab, "[IMG_END]")),
        .grid_height = img->ny, .width = img->width, .height = img->height,
        .content_width = img->res_w, .content_height = img->res_h }};
    memcpy(span->embedding.fingerprint, img->fingerprint, sizeof img->fingerprint);
    return true;
}

/* Il prefill sincronizza il prefisso in blocco. In decodifica si aggiunge
 * un solo token senza riscansionare la conversazione. Per la perplessità
 * ogni logit richiesto deve riferirsi al proprio prefisso causale. */
static bool mistral_eval(q4_session *s, const int32_t *ids, int n, int tail, int k,
                         q4_candidates *cand, float *logits) {
    char err[256] = {0};
    const int nv = (int)s->m->hp.n_vocab;
    if (n && (!ids || tail < 1 || tail > n)) return false;
    /* La copia della riga precedente resta in memoria durante l'argmax
     * sulla GPU. Non va esposta come se fosse quella corrente. */
    if (!n && s->nano_id_only) return false;
    if (n && s->copy.on) q4_copy_end(&s->copy.c);
    if (!n && (!s->pos || (logits && ds4_session_copy_logits(s->nano, logits, nv) != nv))) return false;
    for (int r = 0; n && r < tail; ++r) {
        const int count = r ? 1 : n - tail + 1;
        for (int j = 0; j < count; ++j) q4_tokens_push(&s->tokens, ids[j]);
        const ds4_tokens prefix = { .v = s->tokens.data, .len = s->tokens.n, .cap = s->tokens.cap };
        int rc = count == 1 && s->pos && (!s->n_frames || s->frames[s->n_frames-1].token_start < s->pos)
               ? ds4_session_eval(s->nano, ids[0], err, sizeof err)
               : ds4_session_sync_multimodal(s->nano, &prefix, s->frames, s->n_frames, err, sizeof err);
        if (rc || ds4_session_pos(s->nano) != prefix.len ||
            (logits && ds4_session_copy_logits(s->nano, logits + (size_t)r * nv, nv) != nv)) {
            q4_log("q4: Mistral evaluation failed: %s", err);
            q4_session_reset(s);
            return false;
        }
        s->pos += count;
        s->nano_id_only = false;
        ids += count;
    }
    if (cand && k > 0) {
        /* Con --dump-steps la copia esiste già. Il percorso normale
         * richiede una sola allocazione per sessione, mai per token. */
        const float *row = logits;
        if (!row) {
            if (!s->nano_logits) s->nano_logits = malloc((size_t)nv * (1 + s->c.drafts) * sizeof(float));
            if (!s->nano_logits || ds4_session_copy_logits(s->nano, s->nano_logits, nv) != nv) return false;
            row = s->nano_logits;
        } else if (tail > 1) {
            row += (size_t)(tail - 1) * nv;
        }
        return q4_candidates_top(cand, row, nv, k);
    }
    return true;
}
#endif

/* Evaluates n tokens, or (tokens NULL) the n = nx * ny embeddings of img.
 * n_tail: logit rows wanted from the last chunk (its last n_tail tokens). */
static bool eval_impl(q4_session *s, const int32_t *tokens, const q4_image *img, int n, int n_tail, int cand_k,
                      q4_candidates *cand, float *logits_out, float *hidden) {
    const q4_hparams *hp = &s->m->hp;
    /* the checks, before any state changes: room in the context, token ids,
     * the image's width, the logit rows */
    if (n <= 0) return true;
    if ((uint32_t)n > s->c.n_ctx - s->pos) {
        q4_log("q4: context full (%u + %d > %u)", s->pos, n, s->c.n_ctx);
        return false;
    }
    if (cand_k > Q4_TOPK_MAX) cand_k = Q4_TOPK_MAX;
    for (int i = 0; tokens && i < n; i++) {
        if (tokens[i] < 0 || (uint32_t) tokens[i] >= hp->n_vocab) { q4_log("q4: token %d out of range", tokens[i]); return false; }
    }
    if (img && (img->n_embd != (int) hp->n_embd || img->nx < 1 || img->ny < 1)) {
        q4_log("q4: an image of %d-wide embeddings for a %u-wide model", img->n_embd, hp->n_embd);
        return false;
    }
    /* the logit rows come from the last chunk, (n - 1) % n_batch + 1 tokens */
    const int t_last = (n - 1) % (int) s->p.n_batch + 1;
    if (n_tail > t_last) { q4_log("q4: %d logit rows asked from a chunk of %d", n_tail, t_last); return false; }
#ifdef Q4_MISTRAL5
    if (s->nano) {
        if (hidden || (img && !mistral_frame(s, img, n))) return false;
        return mistral_eval(s, img ? img->layout : tokens, n, n_tail, cand_k, cand, logits_out);
    }
#endif
    /* Anche un calcolo che fallisce può aver già scritto parte dello stato. */
    s->cache_dirty = true;
    /* drafts from the last pass: this evaluation is the next of them, whose pass has run, or
     * the ones left are taken back */
    if (s->held.n > 0) {
        const int j = s->held.taken;
        if (tokens && n == 1 && tokens[0] == s->held.tok[j] && cand && cand_k == s->held.cand[j].n &&
            (!logits_out || s->held.have_logits)) {
            held_take(s, cand, logits_out);
            return true;
        }
        held_back(s);
    }
    /* one token whose candidates are wanted, a decode step: it may go with drafts of the
     * next ones, as a batch */
    const bool decode = tokens && n == 1 && cand && cand_k > 0;
    int32_t batch[Q4_COPY_MAX + 1];
    int drafts = 0;   /* the drafts the pass carries */
    bool spec = s->mtp.on && decode && s->pos + 2 <= s->c.n_ctx && s->p.n_batch >= 2;
    const bool step = spec;   /* a decode step of a session that drafts: its time is kept (mtp_score) */
    if (spec && s->mtp.pause > 0) {   /* drafting does not pay on this text, for now */
        s->mtp.pause--;
        s->mtp.paused++;
        spec = false;
    }
    if (spec) {
        float prob;
        if (!mtp_draft(s, tokens[0], &batch[1], &prob)) { q4_log("q4: graph compute failed"); return false; }
        /* A guess the block itself gives little to is mostly wrong (of those below 0.3,
         * one in five was right on four texts), and a wrong one costs the second row of
         * the batch for nothing: below p_min the token goes alone. */
        if (prob < s->mtp.p_min) {
            s->mtp.unsure++;
            mtp_score(s, 0, false);
        } else {
            drafts = 1;
        }
    }
    if (s->copy.on && decode) {
        /* the drafts copied from the context, as many as the rule says, room and chunk permitting;
         * the lookup reads the token after the cells in use, so it is there for it */
        int k_max = (int) (s->c.n_ctx - s->pos) - 1;
        if (k_max > (int) s->p.n_batch - 1) k_max = (int) s->p.n_batch - 1;
        if (k_max > Q4_COPY_MAX) k_max = Q4_COPY_MAX;
        q4_tokens_push(&s->tokens, tokens[0]);
        drafts = q4_copy_next(&s->copy.c, s->tokens.data, s->pos + 1, k_max, batch + 1);
        s->tokens.n--;
        if (drafts) {
            s->copy.drafted += (uint64_t) drafts;
            s->copy.passes++;
        }
    } else if (s->copy.on) {
        q4_copy_end(&s->copy.c);   /* a batch, or a token without candidates: no decode step */
    }
    if (drafts) {
        batch[0] = tokens[0];
        tokens = batch;
        n = n_tail = drafts + 1;
    }
    const int32_t t_image = (int32_t) s->next_pos;   /* an image's tokens share it */

    /* layer 0 may have run ahead for one token: this one, or its states go back */
    const bool rest = s->ahead.done && tokens && n == 1 && tokens[0] == s->ahead.tok;
    if (rest) s->ahead.used++;
    else ahead_drop(s);
    s->ahead.done = false;
    q4_slot *g = NULL;
    bool pick = false;

    /* chunks of at most n_batch; only the last one gives outputs */
    for (int done = 0; done < n;) {
        const int T = (n - done) < (int) s->p.n_batch ? (n - done) : (int) s->p.n_batch;
        const bool last = done + T == n;
        const uint32_t p0 = s->pos, p_last = p0 + (uint32_t) T - 1;

        /* the chunk's cells: their tokens (for the n-gram hash) and M-RoPE
         * positions; an image's row and column offsets come from the grid */
        for (int i = 0; i < T; i++) {
            int32_t *cp = s->cell_pos + 3 * (size_t) (p0 + (uint32_t) i);
            if (img) {
                const int k = done + i;
                q4_tokens_push(&s->tokens, hp->ple_img_tok);
                cp[0] = t_image;
                cp[1] = t_image + k / img->nx;
                cp[2] = t_image + k % img->nx;
            } else {
                q4_tokens_push(&s->tokens, tokens[done + i]);
                cp[0] = cp[1] = cp[2] = (int32_t) s->next_pos + i;
            }
        }

        /* the chunk's shape: the cells it attends to, rounded up to the bucket
         * so that decoding reuses one graph for 256 steps; the outputs; the
         * path; the pools to compute */
        q4_shape sh = { 0 };
        const int variant = shape_cells(s, p0, T, &sh);
        /* a pass with drafts has a slot of its own: it alternates with passes of one token */
        g = drafts ? (s->mtp.on ? &s->mtp.pair : &s->copy.pass[drafts - 1]) : rest ? &s->ahead.rest[variant]
                   : &s->all[variant];
        sh.n_out = last && (cand || logits_out) ? n_tail : 0;
        sh.cand_k = last && cand ? cand_k : 0;
        sh.mtp = s->mtp.on;
        sh.mid = drafts;
        sh.want_logits = last && logits_out != NULL;
        sh.features = last && hidden != NULL;
        sh.adapt = sh.n_out ? s->adapt : Q4_ADAPTER_OFF;
        sh.rest = rest;
        const int gather = hp->ple_layer >= 0 ? ple_gather_count(s, p0, T) : 0;
        sh.ple_cols = ple_projection_cols(s->ple_tile, T, gather);
        /* run layer 0 ahead for the most likely candidate when the step gives candidates
         * for one row and a token can follow it */
        pick = s->ahead.on && sh.cand_k > 0 && sh.n_out == 1 && p_last + 1 < s->c.n_ctx;
        if (pick && !s->c.ahead.embd) {
            s->c.ahead.embd = q4_model_embd_f32(s->m);   /* waits for the table the first time */
            if (!s->c.ahead.embd) pick = s->ahead.on = false;
        }
        sh.pick = pick;

        /* the graph (built or reused), its inputs, the computation */
        prof_on = getenv("Q4_PROFILE") != NULL;
        double t0 = q4_now_ms();
        ensure_graph(s, g, &sh, false);
        if (pick) ensure_ahead_graph(s, &s->ahead.first, true);
        double t1 = q4_now_ms();
        trace_tokens = T;
        trace_dump_dir = getenv("Q4_TRACE_DIR");
        fill_inputs(s, g, p0, img ? img->embd + (size_t) done * hp->n_embd : NULL, gather);
        const double t2 = q4_now_ms();
        enum ggml_status st;
        if (pick && T == 1) {
            /* the step, an event, layer 0 for the next token: the host wakes at the event
             * while the GPU goes on. Every so often it waits for all of it instead, so
             * that the backend releases the command buffers it has kept */
            if (s->ahead.queued >= 64) settle(s);
            q4_step request = {s,g};
            if (!s->join || !s->join(s->wait_user, &request, &st)) {
                st = ggml_backend_sched_graph_compute_async(g->sched, g->gf);
                s->ahead.busy = true;
                s->ahead.queued++;
                if (st == GGML_STATUS_SUCCESS) {
                    ggml_backend_event_record(s->ahead.ev, s->m->gpu);
                    st = ggml_backend_sched_graph_compute_async(s->ahead.first.sched, s->ahead.first.gf);
                    if (s->wait) s->wait(s->wait_user, s->ahead.ev);
                    else ggml_backend_event_synchronize(s->ahead.ev);
                }
            }
        } else if (pick) {
            /* the end of a prompt: it can take long (the first one reads the weights from
             * the disk) and GGML's wait for an event gives up after a minute, so the host
             * waits for the chunk as it always did and queues layer 0 after it */
            st = ggml_backend_sched_graph_compute(g->sched, g->gf);
            s->ahead.busy = false;
            s->ahead.queued = 0;
            if (st == GGML_STATUS_SUCCESS) {
                st = ggml_backend_sched_graph_compute_async(s->ahead.first.sched, s->ahead.first.gf);
                s->ahead.busy = true;
                s->ahead.queued = 1;
            }
        } else {
            st = ggml_backend_sched_graph_compute(g->sched, g->gf);   /* waits for all that is queued */
            s->ahead.busy = false;
            s->ahead.queued = 0;
        }
        if (st != GGML_STATUS_SUCCESS) {
            q4_log("q4: graph compute failed");
            s->tokens.n -= T;
            return false;
        }
        s->pos += (uint32_t) T;
        if (!img) s->next_pos += (uint32_t) T;
        done += T;
        if (step) time_add(drafts ? &s->mtp.t_two : &s->mtp.t_one, q4_now_ms() - t2);
        if (prof_on) {
            const double t3 = q4_now_ms();
            prof.graph += t1 - t0; prof.inputs += t2 - t1; prof.compute += t3 - t2;
            prof.evals++; prof.tokens += T;
            if (decode && T <= Q4_COPY_MAX + 1 && prof.n_rows[T]++ > 0) prof.rows[T] += t3 - t2;
            prof.nodes = ggml_graph_n_nodes(g->gf);
            prof.splits = ggml_backend_sched_get_n_splits(g->sched);
        }
    }
    if (img) s->next_pos = (uint32_t) t_image + (uint32_t) (img->nx > img->ny ? img->nx : img->ny);
    const double t_rb = q4_now_ms();

    /* the outputs, from the last chunk's graph */
    const size_t row_bytes = (size_t) hp->n_vocab * sizeof(float);
    if (logits_out) ggml_backend_tensor_get(g->io.logits, logits_out, 0, (drafts ? 1 : (size_t) n_tail) * row_bytes);
    if (hidden) {
        if (g->io.hidden->type != GGML_TYPE_F32 || !ggml_is_contiguous(g->io.hidden) ||
            ggml_nelements(g->io.hidden) != (int64_t)hp->n_embd * n_tail) return false;
        ggml_backend_tensor_get(g->io.hidden, hidden, 0, (size_t)hp->n_embd * n_tail * sizeof(float));
    }
    if (cand && cand_k > 0) {
        ggml_backend_tensor_get(g->io.top_idx, cand->id, 0, (size_t) cand_k * sizeof(int32_t));
        ggml_backend_tensor_get(g->io.top_val, cand->logit, 0, (size_t) cand_k * sizeof(float));
        cand->n = cand_k;
    } else if (cand) {
        cand->n = 0;
    }
    if (drafts) {
        /* the rows after the first are the drafts': their candidates are kept, and their cells
         * are not in use until the caller evaluates those tokens */
        for (int j = 0; j < drafts; j++) {
            q4_candidates *c = &s->held.cand[j];
            ggml_backend_tensor_get(g->io.draft_idx[j], c->id, 0, (size_t) cand_k * sizeof(int32_t));
            ggml_backend_tensor_get(g->io.draft_val[j], c->logit, 0, (size_t) cand_k * sizeof(float));
            c->n = cand_k;
            s->held.tok[j] = tokens[j + 1];
        }
        s->held.have_logits = logits_out != NULL;
        if (logits_out) {
            if (!s->held.logits) s->held.logits = malloc((size_t) s->c.drafts * row_bytes);
            if (!s->held.logits) q4_die("out of memory");
            ggml_backend_tensor_get(g->io.logits, s->held.logits, row_bytes, (size_t) drafts * row_bytes);
        }
        s->held.n = drafts;
        s->held.taken = 0;
        if (s->mtp.on) s->mtp.drafted++;
        s->tokens.n -= (uint32_t) drafts;
        s->pos -= (uint32_t) drafts;
        s->next_pos -= (uint32_t) drafts;
    }
    /* The token is read back from the GPU, not picked again on the host from
     * the candidates: with a tie, the two could choose different tokens. */
    if (pick) {   /* the last chunk queued layer 0 for the token its graph left in ahead.tok */
        s->ahead.done = true;
        ggml_backend_tensor_get(s->c.ahead.tok, &s->ahead.tok, 0, sizeof s->ahead.tok);
    }
    if (prof_on) prof.readback += q4_now_ms() - t_rb;
    return true;
}

bool q4_session_eval(q4_session *s, const int32_t *tokens, int n, int cand_k,
                     q4_candidates *cand, float *logits_out) {
#ifdef Q4_MISTRAL5
    /* Un prompt grezzo può finire con una griglia Pixtral. */
    if (s->nano && !n && (cand || logits_out))
        return mistral_eval(s, NULL, 0, 0, cand_k > Q4_TOPK_MAX ? Q4_TOPK_MAX : cand_k, cand, logits_out);
#endif
    return eval_impl(s, tokens, NULL, n, 1, cand_k, cand, logits_out, NULL);
}

bool q4_session_eval_image(q4_session *s, const q4_image *img) {
    if (!img || !img->embd) return false;
    return eval_impl(s, NULL, img, img->nx * img->ny, 1, 0, NULL, NULL, NULL);
}

bool q4_session_eval_tail(q4_session *s, const int32_t *tokens, int n, int n_tail, float *logits_out) {
    if (n_tail < 1 || !logits_out) return false;
    return eval_impl(s, tokens, NULL, n, n_tail, 0, NULL, logits_out, NULL);
}

/* La supervisione chiede le righe di una sequenza nota, senza bozze. */
bool q4_session_features(q4_session *s, const int32_t *tokens, int n, int tail, float *logits, float *hidden) {
    if (tail < 1 || tail > n || !logits || !hidden || s->mtp.on || s->copy.on) return false;
    return eval_impl(s, tokens, NULL, n, tail, 0, NULL, logits, hidden);
}

/* La cache del trasformatore non dipende dalla proiezione finale. */
void q4_session_adapter(q4_session *s, q4_adapter_phase phase) {
    s->adapt = phase > Q4_ADAPTER_OFF && phase < Q4_ADAPTER_COUNT && s->m->adapters[phase].buf
             ? phase : Q4_ADAPTER_OFF;
}

/* Carica una volta i fattori sullo stesso dispositivo dei pesi di base. */
bool q4_model_adapter(q4_model *m, q4_adapter_phase phase, int rank, const float *a, const float *b) {
    if (m->mistral || phase <= Q4_ADAPTER_OFF || phase >= Q4_ADAPTER_COUNT || rank <= 0 || !a || !b) return false;
    q4_output_adapter *adapter = &m->adapters[phase];
    if (adapter->ctx) return false;
    struct ggml_init_params params = { .mem_size = 2 * ggml_tensor_overhead(), .no_alloc = true };
    adapter->ctx = ggml_init(params);
    if (!adapter->ctx) return false;
    adapter->a = ggml_new_tensor_2d(adapter->ctx, GGML_TYPE_F32, m->hp.n_embd, rank);
    adapter->b = ggml_new_tensor_2d(adapter->ctx, GGML_TYPE_F32, rank, m->hp.n_vocab);
    adapter->buf = ggml_backend_alloc_ctx_tensors(adapter->ctx, m->gpu ? m->gpu : m->cpu);
    if (!adapter->buf) return false;
    ggml_backend_tensor_set(adapter->a, a, 0, ggml_nbytes(adapter->a));
    ggml_backend_tensor_set(adapter->b, b, 0, ggml_nbytes(adapter->b));
    return true;
}

/* ---------------------------------------------------------------- snapshots */

/* File: magic, version, key, n_ctx, cells in use, next position,
 * tokens[cells], positions[3 * cells], then for every cache tensor the rows
 * in use (all rows for recurrent states). Version 2; 3 from a session that
 * decodes speculatively, which has more cache tensors (the MTP block's, the
 * states before a draft), so the two do not load each other's files. */
#define Q4_SNAP_MAGIC 0x50414e5334510000ull   /* "Q4SNAP" */
#define Q4_SNAP_VERSION(s) ((s)->mtp.on ? 3u : (s)->copy.on ? 4u : 2u)

/* The bytes of cache tensor t a snapshot holds: a recurrent state whole,
 * per-cell rows up to the cells in use, and pos / kpool + 1 rows of pooled
 * keys, which cover every pool begun. */
static size_t bytes_in_use(const q4_session *s, const struct ggml_tensor *t) {
    if (t->ne[1] <= 1) return ggml_nbytes(t);                         /* recurrent state */
    const size_t rows = (uint32_t) t->ne[1] == s->c.n_ctx ? s->pos     /* per-position rows */
                                                          : s->pos / s->m->hp.kpool + 1;   /* pools */
    return rows * t->nb[1];
}

/* La marca locale e quella della squadra hanno la stessa rappresentazione.
 * Il chiamante ha terminato le scritture e rimosso ogni bozza pendente. */
static bool cache_pack(q4_session *s, q4_cache_image *image) {
    size_t size = 0;
    for (struct ggml_tensor *t = ggml_get_first_tensor(s->cache_ctx); t; t = ggml_get_next_tensor(s->cache_ctx,t)) {
        size_t n = bytes_in_use(s,t);
        if (n > ggml_nbytes(t) || n > SIZE_MAX-size) return false;
        size += n;
    }
    if (size > image->capacity) {
        unsigned char *p = realloc(image->data, size);
        if (!p) return false;
        image->data = p;
        image->capacity = size;
    }
    size_t offset = 0;
    for (struct ggml_tensor *t = ggml_get_first_tensor(s->cache_ctx); t; t = ggml_get_next_tensor(s->cache_ctx,t)) {
        size_t n = bytes_in_use(s,t);
        if (n) ggml_backend_tensor_get(t, image->data+offset, 0, n);
        offset += n;
    }
    image->pos = s->pos;
    image->next_pos = s->next_pos;
    return true;
}

static void cache_unpack(q4_session *s, const q4_cache_image *image) {
    s->pos = image->pos;
    s->next_pos = image->next_pos;
    size_t offset = 0;
    for (struct ggml_tensor *t = ggml_get_first_tensor(s->cache_ctx); t; t = ggml_get_next_tensor(s->cache_ctx,t)) {
        size_t n = bytes_in_use(s,t);
        if (n) ggml_backend_tensor_set(t, image->data+offset, 0, n);
        offset += n;
    }
    s->cache_dirty = true;
}

/* Il ramo di addestramento non usa bozze. In questa modalità la sessione
 * aggiunge solo in coda i token e le posizioni, che restano disponibili
 * anche dopo un riallocamento. */
bool q4_session_mark_prompt(q4_session *s) {
    if (!s || s->nano || s->mtp.on || s->copy.on) return false;
    s->prompt_mark.pos = 0;
    ahead_drop(s);
    settle(s);
    if (!s->pos || s->pos != (uint32_t)s->tokens.n) return false;
    return cache_pack(s, &s->prompt_mark);
}

bool q4_session_rewind_prompt(q4_session *s) {
    if (!s || s->nano || !s->prompt_mark.pos || s->prompt_mark.pos > s->pos) return false;
    /* Azzera anche la coda della risposta precedente. Il ripristino di
     * questa stessa marca è l'unico azzeramento che la conserva. */
    uint32_t pos = s->prompt_mark.pos;
    q4_session_reset(s);
    s->tokens.n = (int)pos;
    s->prompt_mark.pos = pos;
    cache_unpack(s, &s->prompt_mark);
    return true;
}

void q4_prefix_free(q4_prefix *cache) {
    if (!cache) return;
    free(cache->state.data);
    free(cache->ids);
    free(cache);
}

/* Una frontiera solo testuale da posizione zero, senza candidati né
 * immagini. Confrontiamo tutti gli id prima di scrivere nella sessione.
 * Anche cambiando soltanto la suddivisione in lotti gli arrotondamenti
 * potrebbero cambiare. Il chiamante serializza l'accesso alla marca.
 * La posizione delle celle testuali è deterministica. Ciascun agente
 * mantiene i propri tensori, il campionatore e l'indice delle copie. */
bool q4_session_prefill_shared(q4_session *s, const int32_t *ids, int n, q4_prefix **cache, bool *hit) {
    if (hit) *hit = false;
    if (!s || !ids || n <= 0 || !cache || s->pos || s->tokens.n || s->nano ||
        (uint32_t)n > s->c.n_ctx || s->adapt != Q4_ADAPTER_OFF) return false;
    q4_prefix *p = *cache;
    if (p && p->model == s->m && p->state.pos == (uint32_t)n &&
        p->params.n_ctx == s->p.n_ctx && p->params.n_batch == s->p.n_batch &&
        p->params.mtp == s->p.mtp && p->params.copy == s->p.copy &&
        p->params.force_dense == s->p.force_dense && p->params.force_qsa == s->p.force_qsa &&
        p->params.no_ahead == s->p.no_ahead && p->pool_lazy == s->pool_lazy &&
        !memcmp(p->ids, ids, (size_t)n * sizeof *ids)) {
        if (s->tokens.cap < n) tokens_grow(&s->tokens, n);
        memcpy(s->tokens.data, ids, (size_t)n * sizeof *ids);
        s->tokens.n = n;
        for (size_t i = 0; i < (size_t)n; ++i)
            s->cell_pos[3*i] = s->cell_pos[3*i+1] = s->cell_pos[3*i+2] = (int32_t)i;
        cache_unpack(s, &p->state);
        if (hit) *hit = true;
        return true;
    }
    if (!q4_session_eval(s, ids, n, 0, NULL, NULL)) return false;
    if (!p) p = *cache = calloc(1, sizeof *p);
    if (!p) return true;
    int32_t *copy = realloc(p->ids, (size_t)n * sizeof *ids);
    if (!copy) return true;
    p->ids = copy;
    p->state.pos = 0;
    memcpy(p->ids, ids, (size_t)n * sizeof *ids);
    p->model = s->m;
    p->params = s->p;
    p->pool_lazy = s->pool_lazy;
    if (!cache_pack(s, &p->state)) p->state.pos = 0;
    return true;
}

/* A layer 0 run ahead is put back first and the GPU drained, so the states
 * saved are those of the cells in use. key is the caller's: a load accepts
 * the file only with the same key and n_ctx. On a write error the file is
 * removed and false returned. Checklist: the cache tensors are written in
 * the order of cache_ctx, as q4_session_new creates them, and read back in
 * that order: a change there changes the format (and its version). */
bool q4_session_save(q4_session *s, const char *path, uint64_t key) {
    if (s->nano) return false;
    ahead_drop(s);
    held_back(s);
    settle(s);
    FILE *f = fopen(path, "wb");
    if (!f) { q4_log("q4: cannot write %s: %s", path, strerror(errno)); return false; }
    const uint64_t hdr[6] = { Q4_SNAP_MAGIC, Q4_SNAP_VERSION(s), key, s->c.n_ctx, s->pos, s->next_pos };
    bool ok = fwrite(hdr, sizeof hdr, 1, f) == 1;
    ok = ok && (s->pos == 0 || fwrite(s->tokens.data, sizeof(int32_t), s->pos, f) == s->pos);
    ok = ok && (s->pos == 0 || fwrite(s->cell_pos, 3 * sizeof(int32_t), s->pos, f) == s->pos);
    void *buf = NULL;
    size_t cap = 0;
    for (struct ggml_tensor *t = ggml_get_first_tensor(s->cache_ctx); ok && t; t = ggml_get_next_tensor(s->cache_ctx, t)) {
        const size_t bytes = bytes_in_use(s, t);
        if (bytes > cap) { free(buf); cap = bytes; buf = malloc(cap); if (!buf) { ok = false; break; } }
        if (bytes) ggml_backend_tensor_get(t, buf, 0, bytes);
        ok = fwrite(&bytes, sizeof bytes, 1, f) == 1 && (bytes == 0 || fwrite(buf, 1, bytes, f) == bytes);
    }
    free(buf);
    ok = fclose(f) == 0 && ok;
    if (!ok) { q4_log("q4: error while writing %s", path); remove(path); }
    return ok;
}

/* Restore a snapshot of q4_session_save. A missing file, or a header that
 * does not match (magic, version, key, n_ctx) or counts more cells than
 * fit, is a quiet miss: false, the session untouched. A file that matches
 * but is short or damaged is reported, and the session is left empty. */
bool q4_session_load(q4_session *s, const char *path, uint64_t key) {
    if (s->nano) return false;
    FILE *f = fopen(path, "rb");
    if (!f) return false;
    /* the header */
    uint64_t hdr[6];
    bool ok = fread(hdr, sizeof hdr, 1, f) == 1 && hdr[0] == Q4_SNAP_MAGIC && hdr[1] == Q4_SNAP_VERSION(s) && hdr[2] == key &&
              hdr[3] == s->c.n_ctx && hdr[4] <= s->c.n_ctx && hdr[4] <= INT_MAX && hdr[5] <= hdr[4];
    if (!ok) { fclose(f); return false; }
    /* the cells: tokens and positions */
    q4_session_reset(s);
    const uint32_t pos = (uint32_t) hdr[4];
    if (pos) {
        if ((int) pos > s->tokens.cap) tokens_grow(&s->tokens, (int) pos);
        ok = fread(s->tokens.data, sizeof *s->tokens.data, pos, f) == pos;
        if (ok) s->tokens.n = (int) pos;
    }
    ok = ok && (pos == 0 || fread(s->cell_pos, 3 * sizeof(int32_t), pos, f) == pos);
    s->pos = pos;
    s->next_pos = (uint32_t) hdr[5];
    /* the caches, each at most its tensor's size */
    void *buf = NULL;
    size_t cap = 0;
    for (struct ggml_tensor *t = ggml_get_first_tensor(s->cache_ctx); ok && t; t = ggml_get_next_tensor(s->cache_ctx, t)) {
        size_t bytes;
        ok = fread(&bytes, sizeof bytes, 1, f) == 1 && bytes <= ggml_nbytes(t);
        if (!ok) break;
        if (bytes > cap) { free(buf); cap = bytes; buf = malloc(cap); if (!buf) { ok = false; break; } }
        ok = bytes == 0 || fread(buf, 1, bytes, f) == bytes;
        if (ok && bytes) {
            s->cache_dirty = true;
            ggml_backend_tensor_set(t, buf, 0, bytes);
        }
    }
    free(buf);
    fclose(f);
    if (!ok) { q4_log("q4: snapshot %s is damaged, ignoring it", path); q4_session_reset(s); }
    return ok;
}

/* ============================================================================
 * Campionamento sui migliori k candidati
 * ============================================================================
 *
 * Qwen sceglie i candidati nel grafo sulla GPU (ds4 m459), Mistral sulla
 * riga dei logit copiata dalla sessione. In entrambi i casi si applicano
 * penalità, top-k, top-p, min-p, temperatura ed estrazione in quest'ordine.
 * A parità di punteggio precede l'id minore per riprodurre le estrazioni
 * a parità di seme. */

/* top_k outside 1..Q4_TOPK_MAX means Q4_TOPK_MAX. The presence bitmap is
 * allocated only with a nonzero penalty; dies when memory runs out. */
void q4_sampler_init(q4_sampler *s, const q4_sampler_params *p, int32_t n_vocab) {
    memset(s, 0, sizeof *s);
    s->p = *p;
    s->nano_rng = p->seed;
    if (s->p.top_k <= 0 || s->p.top_k > Q4_TOPK_MAX) s->p.top_k = Q4_TOPK_MAX;
    s->n_vocab = n_vocab;
    q4_rng_seed(&s->rng, p->seed);
    if (p->presence_penalty != 0.0f) {
        s->seen = calloc((size_t) n_vocab, 1);
        if (!s->seen) q4_die("out of memory");
    }
}

void q4_sampler_free(q4_sampler *s) {
    free(s->seen);
    s->seen = NULL;
}

/* Record tok for the presence penalty; nothing without one. */
void q4_sampler_accept(q4_sampler *s, int32_t tok) {
    if (s->seen && tok >= 0 && tok < s->n_vocab) s->seen[tok] = 1;
}

/* No token counts as seen any more; the random sequence goes on. */
void q4_sampler_forget(q4_sampler *s) {
    if (s->seen) memset(s->seen, 0, (size_t) s->n_vocab);
}

int q4_sampler_cand_k(const q4_sampler *s) {
    /* a penalty can lift a candidate from below the top-k cut: fetch the widest set */
    if (s->seen) return Q4_TOPK_MAX;
    if (s->p.temp <= 0.0f) return 1;
    return s->p.top_k;
}

/* La prima estrazione e la verifica devono usare lo stesso campionatore.
 * DS4 avanza il suo generatore per la proposta solo se viene confermata.
 * L'eventuale ripristino dello stato ricorrente è interno a DS4. Qui si
 * registrano soltanto gli id che appartengono al prefisso confermato. */
int q4_mistral_step(q4_session *s, q4_sampler *sampler, int remaining, bool stop, int32_t ids[2]) {
#ifdef Q4_MISTRAL5
    if (!s || !sampler || !ids || !q4_session_mistral_mtp(s) || !s->pos ||
        sampler->p.presence_penalty != 0 || sampler->n_vocab != (int)s->m->hp.n_vocab) return -1;
    if (remaining <= 0 || s->pos >= s->c.n_ctx) return 0;
    const q4_sampler_params *p = &sampler->p;
    const q4_hparams *hp = &s->m->hp;
    if (s->nano_id_only && p->temp > 0) return -1;
    uint64_t rng = sampler->nano_rng;
    const int first = ds4_session_sample(s->nano, p->temp, p->top_k, p->top_p, p->min_p, &rng);
    if (first < 0 || (uint32_t)first >= hp->n_vocab) return -1;

    /* Anche il primo token di fine turno va registrato, senza generarne
     * un altro dopo di lui. L'ultimo posto utile richiede la stessa cura. */
    const bool terminal = stop && (first == hp->tok_eos || first == hp->tok_pad);
    const int cap = !terminal && remaining >= 2 && s->c.n_ctx - s->pos >= 2 ? 2 : 1;
    char err[256] = {0};
    int accepted[2];
    const int n = ds4_session_eval_speculative(s->nano, first, cap, hp->tok_eos,
        p->temp, p->top_k, p->top_p, p->min_p, &rng, accepted, cap, err, sizeof err);
    if (n < 1 || n > cap || accepted[0] != first ||
        (n == 2 && (uint32_t)accepted[1] >= hp->n_vocab) ||
        ds4_session_pos(s->nano) != (int)s->pos + n) {
        q4_log("q4: Mistral MTP verification failed: %s", *err ? err : "invalid checkpoint");
        q4_session_reset(s);
        return -1;
    }
    sampler->nano_rng = rng;
    s->nano_id_only = cap == 2 && p->temp <= 0 && ds4_session_can_eval_argmax(s->nano);
    for (int i = 0; i < n; ++i) {
        ids[i] = accepted[i];
        q4_tokens_push(&s->tokens, ids[i]);
    }
    s->pos += (uint32_t)n;
    if (cap == 2) {
        s->mtp.drafted++;
        if (n == 2) s->mtp.accepted++;
    }
    return n;
#else
    (void)s; (void)sampler; (void)remaining; (void)stop; (void)ids;
    return -1;
#endif
}

/* Nella generazione greedy senza penalità basta l'id. Il percorso che
 * richiede i logit espliciti rimane separato dall'argmax di DS4. */
bool q4_mistral_direct(const q4_session *s, const q4_sampler *sampler) {
    return s && s->nano && sampler && (s->mtp.on || s->copy.on ||
           (sampler->p.temp <= 0 && !sampler->seen));
}

#ifdef Q4_MISTRAL5
/* Una proposta consuma un'estrazione solo se coincide con il token di
 * q4. Su un rifiuto la stessa estrazione sceglierà il primo id del
 * gruppo seguente. La mappa delle presenze cambia solo all'accettazione. */
static bool nano_copy_check(void *user, const float *row, int32_t id) {
    q4_sampler *sampler = user;
    q4_candidates c;
    if (!q4_candidates_top(&c, row, sampler->n_vocab, q4_sampler_cand_k(sampler))) return false;
    q4_sampler trial = *sampler;
    if (q4_sampler_pick(&trial, &c) != id) return false;
    sampler->rng = trial.rng;
    q4_sampler_accept(sampler, id);
    return true;
}
#endif

/* Cerca la continuazione nel contesto solo dopo aver scelto il primo
 * token. Il limite di generazione e lo spazio nella sessione vincolano
 * il gruppo prima della verifica, inclusa l'eventuale fine del turno. */
int q4_mistral_decode(q4_session *s, q4_sampler *sampler, int remaining, bool stop,
                      int32_t ids[1 + Q4_COPY_MAX], float *dump) {
#ifdef Q4_MISTRAL5
    if (!q4_mistral_direct(s, sampler) || !ids || !s->pos ||
        sampler->n_vocab != (int)s->m->hp.n_vocab || (dump && !s->copy.on)) return -1;
    if (s->mtp.on) return q4_mistral_step(s, sampler, remaining, stop, ids);
    if (remaining <= 0 || s->pos >= s->c.n_ctx) return 0;
    const q4_hparams *hp = &s->m->hp;
    const bool greedy = sampler->p.temp <= 0 && !sampler->seen && !dump;
    if (greedy) {
        ids[0] = ds4_session_argmax(s->nano);
    } else {
        q4_candidates c;
        if (!mistral_eval(s, NULL, 0, 0, q4_sampler_cand_k(sampler), &c, NULL)) return -1;
        ids[0] = q4_sampler_pick(sampler, &c);
    }
    if ((uint32_t)ids[0] >= hp->n_vocab) return -1;

    int drafts = 0;
    if (s->copy.on) {
        int k = (int)(s->c.n_ctx - s->pos) - 1;
        if (k >= remaining) k = remaining - 1;
        if (k > s->c.drafts) k = s->c.drafts;
        if (stop && (ids[0] == hp->tok_eos || ids[0] == hp->tok_pad)) k = 0;
        q4_tokens_push(&s->tokens, ids[0]);
        drafts = q4_copy_next(&s->copy.c, s->tokens.data, s->tokens.n, k, ids + 1);
        s->tokens.n--;
        for (int j = 1; stop && j <= drafts; ++j) {
            if (ids[j] == hp->tok_eos || ids[j] == hp->tok_pad) drafts = j;
        }
    }
    char err[256] = {0};
    int n = 1;
    q4_sampler_accept(sampler, ids[0]);
    if (drafts) {
        int32_t top[1 + Q4_COPY_MAX];
        float *rows = dump ? dump : s->nano_logits;
        n = q4_ds4_copy_verify(s->nano, ids, drafts + 1, greedy ? top : NULL,
                               greedy ? NULL : rows, nano_copy_check, sampler);
    } else if (greedy) {
        if (ds4_session_eval_argmax(s->nano, ids[0], err, sizeof err) < 0) n = -1;
    } else if (ds4_session_eval(s->nano, ids[0], err, sizeof err) ||
               (dump && ds4_session_copy_logits(s->nano, dump, sampler->n_vocab) != sampler->n_vocab)) {
        n = -1;
    }
    if (n < 1 || n > drafts + 1 || ds4_session_pos(s->nano) != (int)s->pos + n) {
        q4_log("q4: Mistral decode failed: %s", *err ? err : "invalid verification or checkpoint");
        q4_session_reset(s);
        return -1;
    }
    if (drafts) {
        s->copy.passes++;
        s->copy.drafted += (uint64_t)drafts;
        s->copy.accepted += (uint64_t)(n - 1);
        for (int i = 1; i < n; ++i) q4_copy_taken(&s->copy.c, ids[i]);
        if (n <= drafts) q4_copy_back(&s->copy.c);
    }
    s->nano_id_only = greedy && ds4_session_can_eval_argmax(s->nano);
    for (int i = 0; i < n; ++i) q4_tokens_push(&s->tokens, ids[i]);
    s->pos += (uint32_t)n;
    return n;
#else
    (void)s; (void)sampler; (void)remaining; (void)stop; (void)ids; (void)dump;
    return -1;
#endif
}

/* descending by logit, then ascending by id (insertion sort: K <= 64) */
static void sort_cands(int32_t *id, float *l, int n) {
    for (int i = 1; i < n; i++) {
        const int32_t ti = id[i];
        const float tl = l[i];
        int j = i - 1;
        while (j >= 0 && (l[j] < tl || (l[j] == tl && id[j] > ti))) {
            id[j + 1] = id[j];
            l[j + 1] = l[j];
            j--;
        }
        id[j + 1] = ti;
        l[j + 1] = tl;
    }
}

/* The next token from the GPU's candidates. Non-finite logits become -inf,
 * the presence penalty is subtracted, and the candidates are sorted (logit
 * descending, id ascending). Greedy (temp <= 0) takes the first. Otherwise
 * top-k, top-p over the untempered probabilities and min-p cut the list,
 * and a draw from the tempered probabilities of what is left, with the
 * sampler's RNG, picks the token. Dies when there are no candidates. */
int32_t q4_sampler_pick(q4_sampler *s, const q4_candidates *c) {
    if (c->n <= 0) q4_die("sampler: no candidates");
    int32_t id[Q4_TOPK_MAX];
    float   l[Q4_TOPK_MAX];
    int n = c->n;
    /* the penalties, then the order */
    for (int i = 0; i < n; i++) {
        id[i] = c->id[i];
        l[i] = c->logit[i];
        if (!q4_float_is_finite(l[i])) l[i] = -INFINITY;
        if (s->seen && id[i] >= 0 && id[i] < s->n_vocab && s->seen[id[i]]) l[i] -= s->p.presence_penalty;
    }
    sort_cands(id, l, n);
    if (s->p.temp <= 0.0f) return id[0];

    /* top-k */
    if (n > s->p.top_k) n = s->p.top_k;

    /* top-p over the untempered distribution */
    float p[Q4_TOPK_MAX];
    const bool top_p = s->p.top_p < 1.0f;
    if (top_p) {
        double sum = 0.0;
        for (int i = 0; i < n; i++) { p[i] = expf(l[i] - l[0]); sum += p[i]; }
        double acc = 0.0;
        for (int i = 0; i < n; i++) {
            acc += p[i] / sum;
            if (acc >= s->p.top_p) { n = i + 1; break; }
        }
    }
    /* min-p without exp: keep i while l_i - l_max >= ln(min_p) */
    if (s->p.min_p > 0.0f) {
        const float cut = logf(s->p.min_p);
        int k = 1;
        while (k < n && l[k] - l[0] >= cut) k++;
        n = k;
    }

    /* temperature, then draw */
    const bool reuse = top_p && s->p.temp == 1.0f;
    double sum = 0.0;
    for (int i = 0; i < n; i++) {
        if (!reuse) p[i] = expf((l[i] - l[0]) / s->p.temp);
        sum += p[i];
    }
    const double r = q4_rng_uniform(&s->rng) * sum;
    double acc = 0.0;
    for (int i = 0; i < n; i++) {
        acc += p[i];
        if (r < acc) return id[i];
    }
    return id[n - 1];
}

/* ============================================================================
 * Immagini dal proiettore Qwen o dal codificatore Pixtral integrato
 * ============================================================================
 *
 * The projector type is qwen3vl_merger: a 27-block SigLIP-style ViT and a
 * 2x2 patch merger.
 *
 * An image goes through the same steps as in llama.cpp's libmtmd (tools/mtmd,
 * the reference), so its embeddings match bit for bit:
 *
 *  1. decode: stb_image, 8-bit RGB;
 *  2. size: Qwen's smart_resize: each edge rounded (half to even) to a
 *     multiple of 32 = patch 16 x merge 2, then the area scaled into
 *     [8, 4096] merged tokens (8192 .. 4194304 pixels), keeping the aspect;
 *  3. resample: Pillow's bicubic filter (a = -0.5) in 22-bit fixed point,
 *     horizontal pass first; then x / 255 and (x - mean) / std per channel,
 *     stored planar (R plane, G plane, B plane);
 *  4. encode on the GPU: the 3D patch embedding of a still image (two 16x16
 *     convolutions over the same frame, summed), the tokens reordered so the
 *     four patches of each 2x2 block are adjacent, the 48x48 learned position
 *     embeddings resized bilinearly (align corners) to the patch grid, 27
 *     pre-LayerNorm blocks with 2D M-RoPE (rows and columns) and flash
 *     attention, a final LayerNorm, and the merger MLP over each 2x2 block
 *     (4 x 1152 -> 4608, GELU, -> 2048 = the text model's width).
 *
 * The graph is the reference's node for node (mtmd's qwen3vl.cpp and
 * mtmd-graph.cpp), in the same order, so the Metal backend fuses the same
 * runs. Projector weights stay in the mapped file (F16), behind a zero-copy
 * buffer like the model's. */

#define VIT_MAX_LAYERS  64
#define VIT_GRAPH_NODES 8192
#define VIT_MAX_EDGE    65536    /* the reference's resize limit */

typedef struct {
    struct ggml_tensor *ln1_w, *ln1_b, *qkv_w, *qkv_b, *o_w, *o_b;
    struct ggml_tensor *ln2_w, *ln2_b, *up_w, *up_b, *down_w, *down_b;
} vit_layer;

struct q4_vision {
    struct ds4_engine *mistral; /* Preso in prestito per il proiettore incluso nel GGUF. */
    q4_shard              shard;
    ggml_backend_buffer_t wbuf;       /* owned */
    ggml_backend_sched_t  sched;      /* owned */
    int  n_embd, n_head, d_head, n_ff, n_layer, patch, merge, proj_dim, n_embd_out;
    int  min_pixels, max_pixels;
    float eps, mean[3], std[3];
    bool gelu;

    struct ggml_tensor *patch_w0, *patch_w1, *patch_b, *pos_embd;
    struct ggml_tensor *pre_ln_w, *pre_ln_b, *post_ln_w, *post_ln_b;
    struct ggml_tensor *mm0_w, *mm0_b, *mm2_w, *mm2_b;
    vit_layer layer[VIT_MAX_LAYERS];
};

/* ------------------------------------------------------------------ trace */

/* Q4_TRACE_VIT=1: stats of whole tensors, the line tools/llama_mtmd
 * --trace-vit prints; Q4_TRACE_NAMES selects comma-separated name prefixes. */
static bool vit_trace_cb(struct ggml_tensor *t, bool ask, void *user) {
    (void) user;
    static const char *keep[] = { "inp_pos_emb", "layer_out-", "norm_b-", "ffn_gelu", NULL };
    const char *only = getenv("Q4_TRACE_NAMES");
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

/* ------------------------------------------------------------------- load */

/* Readers of the projector's GGUF. Each dies, naming the file, when a key or
 * a required tensor is missing or has another type. */
static const struct gguf_context *G(const q4_vision *v) { return v->shard.gguf; }

static int64_t need_key(const q4_vision *v, const char *key) {
    const int64_t k = gguf_find_key(G(v), key);
    if (k < 0) q4_die("%s: missing key %s", v->shard.path, key);
    return k;
}

static uint32_t key_u32(const q4_vision *v, const char *key) {
    const int64_t k = need_key(v, key);
    switch (gguf_get_kv_type(G(v), k)) {
        case GGUF_TYPE_UINT32: return gguf_get_val_u32(G(v), k);
        case GGUF_TYPE_INT32:  return (uint32_t) gguf_get_val_i32(G(v), k);
        default: q4_die("%s: key %s has an unexpected type", v->shard.path, key);
    }
}

static void key_f32_arr(const q4_vision *v, const char *key, float *out, size_t n) {
    const int64_t k = need_key(v, key);
    if (gguf_get_kv_type(G(v), k) != GGUF_TYPE_ARRAY || gguf_get_arr_type(G(v), k) != GGUF_TYPE_FLOAT32 ||
        gguf_get_arr_n(G(v), k) != n) {
        q4_die("%s: key %s is not %zu floats", v->shard.path, key, n);
    }
    memcpy(out, gguf_get_arr_data(G(v), k), n * sizeof *out);
}

static struct ggml_tensor *tensor(q4_vision *v, const char *fmt, int il, bool required) {
    char name[128];
    snprintf(name, sizeof name, fmt, il);
    struct ggml_tensor *t = ggml_get_tensor(v->shard.meta, name);
    if (!t && required) q4_die("%s: missing tensor %s", v->shard.path, name);
    return t;
}

/* Map the projector at path, read its hyperparameters, check that it is a
 * qwen3vl_merger the encoder handles (GELU, merge 2, no deepstack layers)
 * and that it outputs m's n_embd, bind its weights zero-copy for m's GPU,
 * and make its scheduler. Dies on any mismatch; the result is owned by the
 * caller (q4_vision_free), and m must outlive it. */
q4_vision *q4_vision_load(const char *path, const q4_model *m) {
    q4_vision *v = calloc(1, sizeof *v);
    if (!v) q4_die("out of memory");
    if (m->mistral) {
        if (!m->embedded_vision || path) q4_die("Mistral requires the embedded image encoder");
        v->mistral = m->mistral;
        return v;
    }
    q4_shard_open(&v->shard, path);

    /* the projector's type and shape */
    const int64_t kp = need_key(v, "clip.projector_type");
    const char *proj = gguf_get_val_str(G(v), kp);
    if (strcmp(proj, "qwen3vl_merger") != 0) q4_die("%s: projector type %s is not supported (qwen3vl_merger)", path, proj);

    v->n_embd   = (int) key_u32(v, "clip.vision.embedding_length");
    v->n_ff     = (int) key_u32(v, "clip.vision.feed_forward_length");
    v->n_layer  = (int) key_u32(v, "clip.vision.block_count");
    v->n_head   = (int) key_u32(v, "clip.vision.attention.head_count");
    v->patch    = (int) key_u32(v, "clip.vision.patch_size");
    v->proj_dim = (int) key_u32(v, "clip.vision.projection_dim");
    v->merge    = gguf_find_key(G(v), "clip.vision.spatial_merge_size") >= 0
                ? (int) key_u32(v, "clip.vision.spatial_merge_size") : 2;
    v->eps      = gguf_get_val_f32(G(v), need_key(v, "clip.vision.attention.layer_norm_epsilon"));
    key_f32_arr(v, "clip.vision.image_mean", v->mean, 3);
    key_f32_arr(v, "clip.vision.image_std", v->std, 3);
    const int64_t kg = gguf_find_key(G(v), "clip.use_gelu");
    v->gelu = kg >= 0 && gguf_get_val_bool(G(v), kg);
    if (!v->gelu) q4_die("%s: only the GELU feed-forward is supported", path);
    if (v->n_layer > VIT_MAX_LAYERS || v->n_head <= 0 || v->n_embd % v->n_head || v->merge != 2) {
        q4_die("%s: unsupported vision shape (%d layers, %d heads, merge %d)", path, v->n_layer, v->n_head, v->merge);
    }
    v->d_head = v->n_embd / v->n_head;
    const int64_t kd = gguf_find_key(G(v), "clip.vision.is_deepstack_layers");
    if (kd >= 0) {
        const bool *ds = gguf_get_arr_data(G(v), kd);
        for (size_t i = 0; i < gguf_get_arr_n(G(v), kd); i++) {
            if (ds[i]) q4_die("%s: deepstack layers are not supported", path);
        }
    }
    /* 8 to 4096 tokens unless the file says otherwise (mtmd's limits for Qwen-VL) */
    const int area = v->patch * v->patch * v->merge * v->merge;
    v->min_pixels = 8 * area;
    v->max_pixels = 4096 * area;
    if (gguf_find_key(G(v), "clip.vision.image_min_pixels") >= 0) v->min_pixels = (int) key_u32(v, "clip.vision.image_min_pixels");
    if (gguf_find_key(G(v), "clip.vision.image_max_pixels") >= 0) v->max_pixels = (int) key_u32(v, "clip.vision.image_max_pixels");

    /* the tensors; the LayerNorms around the blocks are optional */
    v->patch_w0  = tensor(v, "v.patch_embd.weight", 0, true);
    v->patch_w1  = tensor(v, "v.patch_embd.weight.1", 0, true);
    v->patch_b   = tensor(v, "v.patch_embd.bias", 0, true);
    v->pos_embd  = tensor(v, "v.position_embd.weight", 0, true);
    v->pre_ln_w  = tensor(v, "v.pre_ln.weight", 0, false);
    v->pre_ln_b  = tensor(v, "v.pre_ln.bias", 0, false);
    v->post_ln_w = tensor(v, "v.post_ln.weight", 0, false);
    v->post_ln_b = tensor(v, "v.post_ln.bias", 0, false);
    v->mm0_w     = tensor(v, "mm.0.weight", 0, true);
    v->mm0_b     = tensor(v, "mm.0.bias", 0, true);
    v->mm2_w     = tensor(v, "mm.2.weight", 0, true);
    v->mm2_b     = tensor(v, "mm.2.bias", 0, true);
    for (int il = 0; il < v->n_layer; il++) {
        vit_layer *L = &v->layer[il];
        L->ln1_w  = tensor(v, "v.blk.%d.ln1.weight", il, true);
        L->ln1_b  = tensor(v, "v.blk.%d.ln1.bias", il, true);
        L->qkv_w  = tensor(v, "v.blk.%d.attn_qkv.weight", il, true);
        L->qkv_b  = tensor(v, "v.blk.%d.attn_qkv.bias", il, true);
        L->o_w    = tensor(v, "v.blk.%d.attn_out.weight", il, true);
        L->o_b    = tensor(v, "v.blk.%d.attn_out.bias", il, true);
        L->ln2_w  = tensor(v, "v.blk.%d.ln2.weight", il, true);
        L->ln2_b  = tensor(v, "v.blk.%d.ln2.bias", il, true);
        L->up_w   = tensor(v, "v.blk.%d.ffn_up.weight", il, true);
        L->up_b   = tensor(v, "v.blk.%d.ffn_up.bias", il, true);
        L->down_w = tensor(v, "v.blk.%d.ffn_down.weight", il, true);
        L->down_b = tensor(v, "v.blk.%d.ffn_down.bias", il, true);
    }
    /* checks against the text model and the position grid */
    v->n_embd_out = (int) v->mm2_w->ne[1];
    if (v->n_embd_out != (int) m->hp.n_embd) {
        q4_die("%s: the projector outputs %d-wide embeddings, the model takes %u", path, v->n_embd_out, m->hp.n_embd);
    }
    const int side = (int) sqrt((double) v->pos_embd->ne[1]);
    if ((int64_t) side * side != v->pos_embd->ne[1]) q4_die("%s: position embeddings are not a square grid", path);

    /* the weights, and a scheduler of its own (GPU first, then CPU) */
    ggml_backend_buffer_t bufs[Q4_SHARD_BUFS];
    q4_shard_bind(m, &v->shard, NULL, bufs);
    v->wbuf = bufs[0];   /* nothing host-only: the data section is one run */
    ggml_backend_t backends[2];
    int nb = 0;
    if (m->gpu) backends[nb++] = m->gpu;
    backends[nb++] = m->cpu;
    v->sched = ggml_backend_sched_new(backends, NULL, nb, VIT_GRAPH_NODES, false, true);
    if (!v->sched) q4_die("cannot create the vision scheduler");
    if (getenv("Q4_TRACE_VIT")) ggml_backend_sched_set_eval_callback(v->sched, vit_trace_cb, NULL);
    return v;
}

void q4_vision_free(q4_vision *v) {
    if (!v) return;
    if (v->sched) ggml_backend_sched_free(v->sched);
    if (v->wbuf) ggml_backend_buffer_free(v->wbuf);
    q4_shard_close(&v->shard);
    free(v);
}

void q4_image_free(q4_image *img) {
    if (!img) return;
    free(img->layout);
    free(img->embd);
    memset(img, 0, sizeof *img);
}

/* Whether the projector at path is one for the model named name, whose
 * embeddings are n_embd wide: from its metadata alone (no tensor is read),
 * a type the encoder takes, an output as wide as the model's, and the
 * model's own general.name. */
static bool projector_fits(const char *path, const char *name, uint32_t n_embd) {
    struct gguf_init_params gp = { .no_alloc = true, .ctx = NULL };
    struct gguf_context *g = gguf_init_from_file(path, gp);
    if (!g) return false;
    const int64_t kt = gguf_find_key(g, "clip.projector_type"), kd = gguf_find_key(g, "clip.vision.projection_dim");
    const int64_t kn = gguf_find_key(g, "general.name");
    const bool fits = kt >= 0 && gguf_get_kv_type(g, kt) == GGUF_TYPE_STRING &&
                      strcmp(gguf_get_val_str(g, kt), "qwen3vl_merger") == 0 &&
                      kd >= 0 && gguf_get_kv_type(g, kd) == GGUF_TYPE_UINT32 && gguf_get_val_u32(g, kd) == n_embd &&
                      kn >= 0 && gguf_get_kv_type(g, kn) == GGUF_TYPE_STRING && strcmp(gguf_get_val_str(g, kn), name) == 0;
    gguf_free(g);
    return fits;
}

static int cmp_names(const void *a, const void *b) { return strcmp(*(char *const *) a, *(char *const *) b); }

/* The entries of dir, sorted, that keep(dir, entry) accepts; at most cap.
 * Returns how many are in names (each owned by the caller). */
static int dir_entries(const char *dir, bool (*keep)(const char *dir, const char *entry), char **names, int cap) {
    DIR *d = opendir(dir);
    if (!d) return 0;
    int n = 0;
    for (struct dirent *e; n < cap && (e = readdir(d));) {
        if (e->d_name[0] == '.' || !keep(dir, e->d_name)) continue;
        if ((names[n] = strdup(e->d_name)) != NULL) n++;
    }
    closedir(d);
    if (n > 1) qsort(names, (size_t) n, sizeof *names, cmp_names);
    return n;
}

static bool is_mmproj(const char *dir, const char *entry) {
    (void) dir;
    const size_t n = strlen(entry);
    return strncmp(entry, "mmproj", 6) == 0 && n >= 5 && strcmp(entry + n - 5, ".gguf") == 0;
}

static bool is_subdir(const char *dir, const char *entry) {
    char p[PATH_MAX];
    struct stat st;
    snprintf(p, sizeof p, "%s/%s", dir, entry);
    return stat(p, &st) == 0 && S_ISDIR(st.st_mode);
}

/* A directory's "mmproj*.gguf": the first by name, or with name the first
 * that projector_fits that model; NULL if none. */
static char *find_in_dir(const char *dir, const char *name, uint32_t n_embd) {
    char *names[64], *found = NULL;
    const int n = dir_entries(dir, is_mmproj, names, 64);
    for (int i = 0; i < n; i++) {
        if (!found) {
            const size_t len = strlen(dir) + 1 + strlen(names[i]) + 1;
            char *path = malloc(len);
            if (path) snprintf(path, len, "%s/%s", dir, names[i]);
            if (path && (!name || projector_fits(path, name, n_embd))) found = path;
            else free(path);
        }
        free(names[i]);
    }
    return found;
}

/* The directories beside dir (the other subdirectories of its parent, by
 * name): the first projector there that fits the model. */
static char *find_beside(const char *dir, const char *name, uint32_t n_embd) {
    char parent[PATH_MAX], self[PATH_MAX], sub[PATH_MAX * 2], real[PATH_MAX];   /* the path found is resolved */
    snprintf(parent, sizeof parent, "%s/..", dir);
    if (!realpath(dir, self)) return NULL;
    char *names[256], *found = NULL;
    const int n = dir_entries(parent, is_subdir, names, 256);
    for (int i = 0; i < n; i++) {
        snprintf(sub, sizeof sub, "%s/%s", parent, names[i]);
        if (!found && realpath(sub, real) && strcmp(real, self) != 0) found = find_in_dir(real, name, n_embd);
        free(names[i]);
    }
    return found;
}

/* The model's directory ("." for a bare file name, "/" for a file at the
 * root), then its parent, then the directories beside the model's, where
 * only a projector made for this model is taken. */
char *q4_vision_find(const char *model_path, const char *model_name, uint32_t n_embd) {
    char *dir = strdup(model_path);
    if (!dir) return NULL;
    char *slash = strrchr(dir, '/');
    if (!slash) { free(dir); dir = strdup("."); if (!dir) return NULL; }
    else if (slash == dir) slash[1] = '\0';
    else *slash = '\0';
    char *found = find_in_dir(dir, NULL, 0);
    if (!found) {   /* the parent: quantizations in subdirectories, the projector beside them */
        const size_t len = strlen(dir) + 4;
        char *parent = malloc(len);
        if (parent) { snprintf(parent, len, "%s/..", dir); found = find_in_dir(parent, NULL, 0); free(parent); }
    }
    /* beside: a model kept in a directory of its own (antirez's single file in
     * ~/models/ds4) next to the directory of the set it was made from, which
     * holds the projector (~/models/Qwen4-35B-A3B-GGUF/mmproj-F16.gguf). A
     * guess, so the projector must be for this model by name and width. */
    if (!found && model_name) found = find_beside(dir, model_name, n_embd);
    free(dir);
    return found;
}

/* ----------------------------------------------------------- preprocessing */

/* mtmd's calc_size_preserved_ratio with round_half_even, in float as there.
 * Each edge goes to the nearest multiple of align (at least align). If the
 * area is then over max_px, both edges are recomputed from the original
 * size scaled by sqrt(max_px / (w * h)) and rounded down to multiples; if
 * under min_px, scaled by sqrt(min_px / (w * h)) and rounded up. */
void q4_vision_target_size(int w, int h, int align, int min_px, int max_px, int *out_w, int *out_h) {
    const float f = (float) align;
    int w_bar = (int) nearbyintf((float) w / f) * align;
    int h_bar = (int) nearbyintf((float) h / f) * align;
    if (w_bar < align) w_bar = align;
    if (h_bar < align) h_bar = align;
    if (max_px > 0 && h_bar * w_bar > max_px) {
        const float beta = sqrtf((float) h * (float) w / (float) max_px);
        h_bar = (int) floorf((float) h / beta / f) * align;
        w_bar = (int) floorf((float) w / beta / f) * align;
        if (h_bar < align) h_bar = align;
        if (w_bar < align) w_bar = align;
    } else if (min_px > 0 && h_bar * w_bar < min_px) {
        const float beta = sqrtf((float) min_px / ((float) h * (float) w));
        h_bar = (int) ceilf((float) h * beta / f) * align;
        w_bar = (int) ceilf((float) w * beta / f) * align;
    }
    *out_w = w_bar;
    *out_h = h_bar;
}

/* Pillow's fixed point (Resample.c): of the 32 bits of a sum, 8 are for the
 * 8-bit result and 2 for the sign and the overshoot of the filter's
 * negative lobes; the other 22 are the fraction. */
enum { PRECISION_BITS = 32 - 8 - 2 };

/* Keys' cubic convolution kernel with a = -0.5, Pillow's bicubic filter:
 * (a+2)|x|^3 - (a+3)|x|^2 + 1 on [0, 1), a(|x|^3 - 5|x|^2 + 8|x| - 4) on
 * [1, 2), 0 beyond. */
static double bicubic(double x) {
    const double a = -0.5;
    if (x < 0.0) x = -x;
    if (x < 1.0) return ((a + 2.0) * x - (a + 3.0)) * x * x + 1;
    if (x < 2.0) return (((x - 5) * x + 8) * x - 4) * a;
    return 0.0;
}

static uint8_t clip8(int v) { return v < 0 ? 0 : v > 255 ? 255 : (uint8_t) v; }

/* Pillow's precompute_coeffs: for each output pixel, the first input pixel,
 * the count, and ksize fixed-point weights. Returns ksize, 0 on failure.
 *
 * The filter reaches 2 pixels each side of the output pixel's center when
 * enlarging, 2 * scale when shrinking, so that every input pixel counts.
 * Each pixel's weights are normalized to sum 1 in double, then rounded to
 * fixed point. *bounds and *weights are malloc'd for the caller to free,
 * on failure too (either may then be NULL). */
static int precompute(int in, int out, int **bounds, int32_t **weights) {
    const double scale = (double) in / out;
    const double filterscale = scale < 1.0 ? 1.0 : scale;
    const double support = 2.0 * filterscale;
    const int ksize = (int) ceil(support) * 2 + 1;
    double *pre = malloc((size_t) out * ksize * sizeof *pre);
    *bounds = malloc((size_t) out * 2 * sizeof **bounds);
    *weights = malloc((size_t) out * ksize * sizeof **weights);
    if (!pre || !*bounds || !*weights) { free(pre); return 0; }
    for (int xx = 0; xx < out; xx++) {
        const double center = (xx + 0.5) * scale, ss = 1.0 / filterscale;
        double ww = 0.0;
        int xmin = (int) (center - support + 0.5);
        if (xmin < 0) xmin = 0;
        int xmax = (int) (center + support + 0.5);
        if (xmax > in) xmax = in;
        xmax -= xmin;
        int x;
        for (x = 0; x < xmax; x++) {
            const double w = bicubic((x + xmin - center + 0.5) * ss);
            pre[(size_t) xx * ksize + x] = w;
            ww += w;
        }
        for (x = 0; x < xmax; x++) {
            if (ww != 0.0) pre[(size_t) xx * ksize + x] /= ww;
        }
        for (; x < ksize; x++) pre[(size_t) xx * ksize + x] = 0;
        (*bounds)[xx * 2 + 0] = xmin;
        (*bounds)[xx * 2 + 1] = xmax;
    }
    const double fxp = ldexp(1.0, PRECISION_BITS);
    for (size_t i = 0; i < (size_t) out * ksize; i++) {
        /* Pillow adds +/- 0.5 and truncates toward zero */
        (*weights)[i] = (int32_t) (pre[i] * fxp + (pre[i] < 0 ? -0.5 : 0.5));
    }
    free(pre);
    return ksize;
}

/* The horizontal pass over h rows of RGB: each output pixel is the
 * fixed-point sum of its input pixels times their weights, started at one
 * half for rounding, shifted back and clipped to 0..255, channel by
 * channel. */
static void resample_h(const uint8_t *src, int in_w, int h, uint8_t *dst, int out_w,
                       int ksize, const int *bounds, const int32_t *w) {
    for (int yy = 0; yy < h; yy++) {
        const uint8_t *row = src + (size_t) yy * in_w * 3;
        uint8_t *o = dst + (size_t) yy * out_w * 3;
        for (int xx = 0; xx < out_w; xx++) {
            const int xmin = bounds[xx * 2], xcnt = bounds[xx * 2 + 1];
            const int32_t *k = w + (size_t) xx * ksize;
            const uint8_t *p = row + (size_t) xmin * 3;
            int32_t s0 = 1 << (PRECISION_BITS - 1), s1 = s0, s2 = s0;
            for (int x = 0; x < xcnt; x++, p += 3) {
                s0 += p[0] * k[x];
                s1 += p[1] * k[x];
                s2 += p[2] * k[x];
            }
            o[xx * 3 + 0] = clip8(s0 >> PRECISION_BITS);
            o[xx * 3 + 1] = clip8(s1 >> PRECISION_BITS);
            o[xx * 3 + 2] = clip8(s2 >> PRECISION_BITS);
        }
    }
}

/* The vertical pass, the same sums down the columns, a whole row at a time;
 * false when the row of accumulators cannot be allocated. */
static bool resample_v(const uint8_t *src, int w, uint8_t *dst, int out_h,
                       int ksize, const int *bounds, const int32_t *wt) {
    const size_t row = (size_t) w * 3;
    int32_t *acc = malloc(row * sizeof *acc);
    if (!acc) return false;
    for (int yy = 0; yy < out_h; yy++) {
        const int ymin = bounds[yy * 2], ycnt = bounds[yy * 2 + 1];
        const int32_t *k = wt + (size_t) yy * ksize;
        for (size_t i = 0; i < row; i++) acc[i] = 1 << (PRECISION_BITS - 1);
        for (int y = 0; y < ycnt; y++) {
            const uint8_t *s = src + (size_t) (ymin + y) * row;
            const int32_t c = k[y];
            for (size_t i = 0; i < row; i++) acc[i] += s[i] * c;
        }
        uint8_t *o = dst + (size_t) yy * row;
        for (size_t i = 0; i < row; i++) o[i] = clip8(acc[i] >> PRECISION_BITS);
    }
    free(acc);
    return true;
}

/* The horizontal pass first, into a temporary image, then the vertical one;
 * as in Pillow, a pass whose size does not change is skipped, and with
 * neither the pixels are copied. False when a size is not positive or the
 * target is over VIT_MAX_EDGE, or when memory runs out. */
bool q4_vision_resize(const uint8_t *src, int sw, int sh, uint8_t *dst, int dw, int dh) {
    if (sw <= 0 || sh <= 0 || dw <= 0 || dh <= 0 || dw > VIT_MAX_EDGE || dh > VIT_MAX_EDGE) return false;
    const bool horiz = dw != sw, vert = dh != sh;
    if (!horiz && !vert) { memcpy(dst, src, (size_t) sw * sh * 3); return true; }
    int *bh = NULL, *bv = NULL;
    int32_t *wh = NULL, *wv = NULL;
    uint8_t *tmp = NULL;
    bool ok = true;
    const int kh = horiz ? precompute(sw, dw, &bh, &wh) : 0;
    const int kv = vert ? precompute(sh, dh, &bv, &wv) : 0;
    if ((horiz && !kh) || (vert && !kv)) ok = false;
    if (ok && horiz && vert) {
        tmp = malloc((size_t) dw * sh * 3);
        ok = tmp != NULL;
        if (ok) {
            resample_h(src, sw, sh, tmp, dw, kh, bh, wh);
            ok = resample_v(tmp, dw, dst, dh, kv, bv, wv);
        }
    } else if (ok && horiz) {
        resample_h(src, sw, sh, dst, dw, kh, bh, wh);
    } else if (ok) {
        ok = resample_v(src, sw, dst, dh, kv, bv, wv);
    }
    free(bh); free(bv); free(wh); free(wv); free(tmp);
    return ok;
}

/* ------------------------------------------------------------------ graph */

/* tensor names as mtmd's cb(): "name-il", or "name" outside the blocks */
static void name(struct ggml_tensor *t, const char *s, int il) {
    if (il >= 0) ggml_format_name(t, "%s-%d", s, il);
    else ggml_set_name(t, s);
}

/* LayerNorm, then the weight and the bias when there are, named as mtmd
 * names them. */
static struct ggml_tensor *layer_norm(struct ggml_context *ctx, struct ggml_tensor *x, struct ggml_tensor *w,
                                      struct ggml_tensor *b, float eps, int il) {
    x = ggml_norm(ctx, x, eps);
    if (w) { x = ggml_mul(ctx, x, w); name(x, "norm_w", il); }
    if (b) { x = ggml_add(ctx, x, b); name(x, "norm_b", il); }
    return x;
}

/* The 2x2 merge order: [n_embd, npx, npy] -> the four patches of each block adjacent.
 * Each pair of horizontal neighbours is taken as one row, then a block's two
 * pairs (its top and bottom) are brought together: top-left, top-right,
 * bottom-left, bottom-right, block after block in raster order. */
static struct ggml_tensor *merge_order(struct ggml_context *ctx, struct ggml_tensor *x, int n_embd, int npx, int npy) {
    x = ggml_cont_4d(ctx, x, n_embd * 2, npx / 2, npy, 1);
    x = ggml_reshape_4d(ctx, x, n_embd * 2, npx / 2, 2, npy / 2);
    x = ggml_permute(ctx, x, 0, 2, 1, 3);
    return ggml_cont_3d(ctx, x, n_embd, npx * npy, 1);
}

/* A built encoder graph: its two inputs and its output. */
typedef struct {
    struct ggml_cgraph *gf;
    struct ggml_tensor *raw, *positions, *out;
} vit_graph;

/* The encoder's graph for a W x H image (multiples of patch * merge), with
 * the nodes, their order and their names of mtmd's (see the section
 * comment). The inputs are left for the scheduler to allocate: raw, the
 * planar RGB floats, and positions, four planes of n_patches each. The
 * output is [n_embd_out, the merged tokens]. */
static vit_graph build(q4_vision *v, struct ggml_context *ctx, int W, int H) {
    vit_graph g = { 0 };
    const int npx = W / v->patch, npy = H / v->patch, n_pos = npx * npy;
    const int n_embd = v->n_embd, d_head = v->d_head, n_head = v->n_head;
    const float kq_scale = 1.0f / sqrtf((float) d_head);
    g.gf = ggml_new_graph_custom(ctx, VIT_GRAPH_NODES, false);

    /* the temporal patch embedding of a still image: both kernels on the same frame */
    g.raw = ggml_new_tensor_4d(ctx, GGML_TYPE_F32, W, H, 3, 1);
    ggml_set_name(g.raw, "inp_raw");
    ggml_set_input(g.raw);
    struct ggml_tensor *inp = ggml_add(ctx,
        ggml_conv_2d(ctx, v->patch_w0, g.raw, v->patch, v->patch, 0, 0, 1, 1),
        ggml_conv_2d(ctx, v->patch_w1, g.raw, v->patch, v->patch, 0, 0, 1, 1));
    inp = ggml_permute(ctx, inp, 1, 2, 0, 3);              /* [w, h, c] -> [c, w, h] */
    inp = merge_order(ctx, inp, n_embd, npx, npy);
    inp = ggml_add(ctx, inp, v->patch_b);
    name(inp, "patch_bias", -1);

    /* learned position embeddings, resized from the side x side grid */
    struct ggml_tensor *pe = v->pos_embd;
    const int side = (int) sqrt((double) pe->ne[1]);
    if (npx != side || npy != side) {
        pe = ggml_reshape_3d(ctx, pe, n_embd, side, side);
        pe = ggml_permute(ctx, pe, 2, 0, 1, 3);
        pe = ggml_interpolate(ctx, pe, npx, npy, n_embd, 1, GGML_SCALE_MODE_BILINEAR | GGML_SCALE_FLAG_ALIGN_CORNERS);
        pe = ggml_permute(ctx, pe, 1, 2, 0, 3);
        pe = ggml_cont_2d(ctx, pe, n_embd, npx * npy);
    }
    pe = merge_order(ctx, pe, n_embd, npx, npy);
    inp = ggml_add(ctx, inp, pe);
    name(inp, "inp_pos_emb", -1);

    /* the rope positions: four planes of n_pos (q4_vision_encode_rgb) */
    g.positions = ggml_new_tensor_1d(ctx, GGML_TYPE_I32, (int64_t) n_pos * 4);
    ggml_set_name(g.positions, "positions");
    ggml_set_input(g.positions);

    struct ggml_tensor *inpL = inp;
    if (v->pre_ln_w) inpL = layer_norm(ctx, inpL, v->pre_ln_w, v->pre_ln_b, v->eps, -1);

    int sections[GGML_MROPE_SECTIONS] = { 0 };
    for (int i = 0; i < 4 && i < GGML_MROPE_SECTIONS; i++) sections[i] = d_head / 4;

    /* the blocks: pre-norm attention with 2D M-RoPE, pre-norm GELU MLP */
    for (int il = 0; il < v->n_layer; il++) {
        const vit_layer *L = &v->layer[il];
        struct ggml_tensor *cur = layer_norm(ctx, inpL, L->ln1_w, L->ln1_b, v->eps, il);
        name(cur, "ln1", il);

        /* Q, K and V from one projection, rotated by the reference's
         * arguments (vision type, d_head / 2 dims, base 10000) */
        cur = ggml_mul_mat(ctx, L->qkv_w, cur);
        cur = ggml_add(ctx, cur, L->qkv_b);
        struct ggml_tensor *Q = ggml_view_3d(ctx, cur, d_head, n_head, n_pos, ggml_row_size(cur->type, d_head), cur->nb[1], 0);
        struct ggml_tensor *K = ggml_view_3d(ctx, cur, d_head, n_head, n_pos, ggml_row_size(cur->type, d_head), cur->nb[1],
                                             ggml_row_size(cur->type, n_embd));
        struct ggml_tensor *V = ggml_view_3d(ctx, cur, d_head, n_head, n_pos, ggml_row_size(cur->type, d_head), cur->nb[1],
                                             ggml_row_size(cur->type, 2 * n_embd));
        name(Q, "Qcur", il); name(K, "Kcur", il); name(V, "Vcur", il);
        Q = ggml_rope_multi(ctx, Q, g.positions, NULL, d_head / 2, sections, GGML_ROPE_TYPE_VISION,
                            32768, 10000, 1, 0, 1, 32, 1);
        K = ggml_rope_multi(ctx, K, g.positions, NULL, d_head / 2, sections, GGML_ROPE_TYPE_VISION,
                            32768, 10000, 1, 0, 1, 32, 1);
        name(Q, "Qcur_rope", il); name(K, "Kcur_rope", il);

        /* as mtmd's build_attn: the three inputs enter the graph together */
        ggml_build_forward_order(g.gf, Q);
        ggml_build_forward_order(g.gf, K);
        ggml_build_forward_order(g.gf, V);
        struct ggml_tensor *q = ggml_permute(ctx, Q, 0, 2, 1, 3);
        struct ggml_tensor *k = ggml_permute(ctx, K, 0, 2, 1, 3);
        struct ggml_tensor *vv = ggml_permute(ctx, V, 0, 2, 1, 3);
        /* K and V in F16, as mtmd's build_attn hands them to flash attention */
        k = ggml_cast(ctx, k, GGML_TYPE_F16);
        vv = ggml_cast(ctx, vv, GGML_TYPE_F16);
        cur = ggml_flash_attn_ext(ctx, q, k, vv, NULL, kq_scale, 0.0f, 0.0f);
        ggml_prec_set_acc(cur, GGML_PREC_F32);
        cur = ggml_reshape_2d(ctx, cur, cur->ne[0] * cur->ne[1], cur->ne[2] * cur->ne[3]);
        name(cur, "kqv_out", il);
        cur = ggml_mul_mat(ctx, L->o_w, cur);
        cur = ggml_add(ctx, cur, L->o_b);
        name(cur, "attn_out", il);

        cur = ggml_add(ctx, cur, inpL);
        inpL = cur;
        name(cur, "ffn_inp", il);

        /* the MLP */
        cur = layer_norm(ctx, cur, L->ln2_w, L->ln2_b, v->eps, il);
        name(cur, "ffn_inp_normed", il);
        cur = ggml_mul_mat(ctx, L->up_w, cur);
        name(cur, "ffn_up", il);
        cur = ggml_add(ctx, cur, L->up_b);
        name(cur, "ffn_up_b", il);
        cur = ggml_gelu(ctx, cur);
        name(cur, "ffn_gelu", il);
        cur = ggml_mul_mat(ctx, L->down_w, cur);
        name(cur, "ffn_down", il);
        cur = ggml_add(ctx, cur, L->down_b);
        name(cur, "ffn_out", il);

        cur = ggml_add(ctx, inpL, cur);
        name(cur, "layer_out", il);
        inpL = cur;
    }
    if (v->post_ln_w) inpL = layer_norm(ctx, inpL, v->post_ln_w, v->post_ln_b, v->eps, v->n_layer);

    /* the merger: each 2x2 block's four patches side by side, then the MLP */
    struct ggml_tensor *e = ggml_reshape_3d(ctx, inpL, (int64_t) n_embd * 4, n_pos / 4, 1);
    e = ggml_mul_mat(ctx, v->mm0_w, e);
    name(e, "ffn_up", -1);
    e = ggml_add(ctx, e, v->mm0_b);
    name(e, "ffn_up_b", -1);
    e = ggml_gelu(ctx, e);
    name(e, "ffn_gelu", -1);
    e = ggml_mul_mat(ctx, v->mm2_w, e);
    name(e, "ffn_down", -1);
    e = ggml_add(ctx, e, v->mm2_b);
    name(e, "mm_out", -1);
    ggml_set_output(e);
    ggml_build_forward_expand(g.gf, e);
    g.out = e;
    return g;
}

/* ----------------------------------------------------------------- encode */

/* The encoder's error path: the message in err, when there is room for it,
 * and false. */
static bool fail(char *err, size_t n, const char *fmt, const char *arg) {
    if (err && n) snprintf(err, n, fmt, arg);
    return false;
}

#ifdef Q4_MISTRAL5
/* L'API di DS4 riceve JPEG o PNG. Per i pixel RGB usiamo lo stesso
 * codificatore PNG già compilato in ds4_image, in una cartella privata.
 * Il file viene rimosso dopo la lettura anche se Pixtral fallisce. */
static bool nano_rgb(q4_vision *v, const uint8_t *rgb, int w, int h,
                     ds4_vision_embedding *pixels, char *err, size_t cap) {
    char dir[PATH_MAX], path[sizeof dir + 16];
    if (!q4_temp_pattern(dir, sizeof dir, "q4-pixtral-XXXXXX") || !mkdtemp(dir)) return fail(err, cap, "%s", "cannot create private image directory");
    snprintf(path, sizeof path, "%s/image.png", dir);
    const png_image image = { .width = w, .height = h, .channels = 3, .data = (uint8_t *)rgb };
    bool ok = png_save(&image, path) == 0;
    if (ok) ok = ds4_engine_vision_encode_file(v->mistral, path, pixels, err, cap);
    else fail(err, cap, "%s", "cannot write private PNG");
    unlink(path);
    rmdir(dir);
    return ok;
}

/* Si mantiene la risoluzione nativa quando possibile. Alcune griglie
 * generano valori non finiti su Metal. Solo in quel caso si ritenta con
 * una griglia minore, segnalando la perdita di risoluzione. */
static bool nano_vision(q4_vision *v, const char *path, const uint8_t *rgb, int w, int h,
                        q4_image *out, char *err, size_t cap) {
    ds4_vision_embedding pixels = {0};
    ds4_vision_span frame = {0};
    ds4_tokens layout = {0};
    char why[256] = "";
    bool ok = path ? ds4_engine_vision_encode_file(v->mistral, path, &pixels, why, sizeof why)
                   : nano_rgb(v, rgb, w, h, &pixels, why, sizeof why);
    if (!ok && strstr(why, "non-finite")) {
        ds4_image original = {0};
        if (path && ds4_image_decode_file(&original, path, why, sizeof why)) {
            rgb = original.rgb;
            w = (int)original.width;
            h = (int)original.height;
        }
        const int edge = w > h ? w : h;
        const int sizes[] = {640, 448};
        for (size_t i = 0; rgb && !ok && i < sizeof sizes / sizeof sizes[0]; ++i) {
            if (edge <= sizes[i]) continue;
            const int rw = (w * sizes[i] + edge/2) / edge;
            const int rh = (h * sizes[i] + edge/2) / edge;
            if (rw < 1 || rh < 1) break;
            uint8_t *small = malloc((size_t)rw * rh * 3);
            if (!small || !q4_vision_resize(rgb, w, h, small, rw, rh)) { free(small); break; }
            ds4_vision_embedding_free(&pixels);
            q4_log("q4: non-finite Pixtral output at %dx%d, retrying at %dx%d", w, h, rw, rh);
            ok = nano_rgb(v, small, rw, rh, &pixels, why, sizeof why);
            free(small);
            if (!ok && !strstr(why, "non-finite")) break;
        }
        ds4_image_free(&original);
    }
    if (!ok || !ds4_prompt_append_vision(v->mistral, &layout, &frame, &pixels, why, sizeof why)) {
        ds4_vision_embedding_free(&pixels);
        ds4_tokens_free(&layout);
        return fail(err, cap, "%s", why);
    }

    /* La griglia serializzata include IMG_BREAK e IMG_END. I contatori
     * di contesto e il replay usano la larghezza con questi separatori. */
    const ds4_vision_embedding *e = &frame.embedding;
    if (!e->grid_height || e->token_count % e->grid_height || e->token_count != (uint32_t)layout.len) {
        ds4_vision_embedding_free(&frame.embedding);
        ds4_tokens_free(&layout);
        return fail(err, cap, "%s", "invalid Pixtral layout");
    }
    *out = (q4_image){ .width = e->width, .height = e->height, .res_w = e->content_width, .res_h = e->content_height,
        .nx = e->token_count / e->grid_height, .ny = e->grid_height, .n_embd = ds4_engine_embd_dim(v->mistral),
        .embd = e->data, .layout = layout.v };
    memcpy(out->fingerprint, e->fingerprint, sizeof out->fingerprint);
    return true;
}
#endif

/* Resize to the target size, normalize to planar floats, compute the rope
 * positions in merge order, build the graph for that size (a new one for
 * every image), run it on the vision scheduler and copy the merged tokens'
 * embeddings to out. On failure out is left empty and err says why. */
bool q4_vision_encode_rgb(q4_vision *v, const uint8_t *rgb, int w, int h, q4_image *out, char *err, size_t err_size) {
    memset(out, 0, sizeof *out);
    if (!rgb || w < 1 || h < 1) return fail(err, err_size, "%s", "the image has no pixels");
#ifdef Q4_MISTRAL5
    if (v->mistral) {
        if ((uint32_t)w > DS4_IMAGE_MAX_DIMENSION || (uint32_t)h > DS4_IMAGE_MAX_DIMENSION ||
            (size_t)w*h > DS4_IMAGE_MAX_PIXELS) return fail(err, err_size, "%s", "image exceeds Pixtral limits");
        return nano_vision(v, NULL, rgb, w, h, out, err, err_size);
    }
#endif
    /* the size the encoder sees, and the resampling */
    const int align = v->patch * v->merge;
    int W, H;
    q4_vision_target_size(w, h, align, v->min_pixels, v->max_pixels, &W, &H);
    if (W > VIT_MAX_EDGE || H > VIT_MAX_EDGE) return fail(err, err_size, "%s", "the image is too elongated");

    uint8_t *px = malloc((size_t) W * H * 3);
    float *planar = malloc((size_t) W * H * 3 * sizeof *planar);
    if (!px || !planar || !q4_vision_resize(rgb, w, h, px, W, H)) {
        free(px); free(planar);
        return fail(err, err_size, "%s", "out of memory while resizing");
    }
    /* x / 255, then (x - mean) / std, one plane per channel */
    const size_t n = (size_t) W * H;
    for (size_t i = 0; i < n; i++) {
        for (int c = 0; c < 3; c++) {
            const float x = (float) px[i * 3 + c] / 255.0f;
            planar[(size_t) c * n + i] = (x - v->mean[c]) / v->std[c];
        }
    }
    free(px);

    /* the rope positions of each patch, in merge order: rows, columns, rows, columns */
    const int npx = W / v->patch, npy = H / v->patch, n_pos = npx * npy;
    int32_t *pos = malloc((size_t) n_pos * 4 * sizeof *pos);
    if (!pos) { free(planar); return fail(err, err_size, "%s", "out of memory"); }
    int ptr = 0;
    for (int ty = 0; ty < npy / v->merge; ty++)
        for (int tx = 0; tx < npx / v->merge; tx++)
            for (int dy = 0; dy < v->merge; dy++)
                for (int dx = 0; dx < v->merge; dx++, ptr++) {
                    const int y = ty * v->merge + dy, x = tx * v->merge + dx;
                    pos[ptr] = y;
                    pos[n_pos + ptr] = x;
                    pos[2 * n_pos + ptr] = y;
                    pos[3 * n_pos + ptr] = x;
                }

    /* the graph, its inputs, the run */
    struct ggml_init_params ip = {
        .mem_size = VIT_GRAPH_NODES * ggml_tensor_overhead() + ggml_graph_overhead_custom(VIT_GRAPH_NODES, false),
        .no_alloc = true,
    };
    struct ggml_context *ctx = ggml_init(ip);
    bool ok = ctx != NULL;
    vit_graph g = { 0 };
    if (ok) {
        g = build(v, ctx, W, H);
        ggml_backend_sched_reset(v->sched);
        ok = ggml_backend_sched_alloc_graph(v->sched, g.gf);
    }
    if (ok) {
        ggml_backend_tensor_set(g.raw, planar, 0, ggml_nbytes(g.raw));
        ggml_backend_tensor_set(g.positions, pos, 0, ggml_nbytes(g.positions));
        ok = ggml_backend_sched_graph_compute(v->sched, g.gf) == GGML_STATUS_SUCCESS;
    }
    /* the result: one embedding per merged token, row-major over the grid */
    if (ok) {
        out->n_embd = (int) g.out->ne[0];
        out->nx = npx / v->merge;
        out->ny = npy / v->merge;
        out->width = w;
        out->height = h;
        out->res_w = W;
        out->res_h = H;
        out->embd = malloc(ggml_nbytes(g.out));
        ok = out->embd != NULL;
        if (ok) ggml_backend_tensor_get(g.out, out->embd, 0, ggml_nbytes(g.out));
    }
    /* the scheduler's allocation and the graph go, whatever happened */
    ggml_backend_sched_reset(v->sched);
    if (ctx) ggml_free(ctx);
    free(planar);
    free(pos);
    if (!ok) { q4_image_free(out); return fail(err, err_size, "%s", "the vision encoder failed"); }
    return true;
}

bool q4_vision_encode_file(q4_vision *v, const char *path, q4_image *out, char *err, size_t err_size) {
    memset(out, 0, sizeof *out);
#ifdef Q4_MISTRAL5
    if (v->mistral) return nano_vision(v, path, NULL, 0, 0, out, err, err_size);
#endif
    int w, h, c;
    uint8_t *rgb = stbi_load(path, &w, &h, &c, 3);
    if (!rgb) {
        char msg[256];
        snprintf(msg, sizeof msg, "cannot decode %s: %s", path, stbi_failure_reason());
        return fail(err, err_size, "%s", msg);
    }
    const bool ok = q4_vision_encode_rgb(v, rgb, w, h, out, err, err_size);
    stbi_image_free(rgb);
    return ok;
}
#endif
