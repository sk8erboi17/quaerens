/* requant.c - a copy of a GGUF with some of its tensors at another quantization type.
 *
 *   requant IN-00001-of-0000N.gguf OUT-00001-of-0000N.gguf TYPE SUBSTRING...
 *
 * Every tensor whose name contains one of the SUBSTRINGs (or starts with it, when the
 * SUBSTRING is written ^PREFIX) is dequantized to float and quantized again as TYPE (as
 * ggml names it: q6_K, q5_K, q4_K, q8_0, f16, ...), if it has two dimensions or more, a
 * row length that TYPE's block divides, and a type that takes more bytes now (a tensor
 * is never moved to a larger type: that would only keep its present rounding in more
 * bytes). Every other tensor and all the metadata are copied as they are, plus one key,
 * "q4.requant", that says what was done. A shard with no such tensor is cloned (on APFS
 * no bytes are written). IN and OUT may also be single files.
 *
 * Why: a decode step is bound by the bytes it reads (docs/OPTIMIZATIONS.md, section 1),
 * and the largest tensors of the Q4_K_M file are Q8_0. This changes the model's
 * arithmetic, unlike everything else in this repository: measure the perplexity of the
 * result against the original (q4 --ppl), and validate the engine on the new file
 * against llama.cpp on the same file (tools/compare.sh), before using it.
 *
 * Requantizing starts from the weights the file holds, not from the float original:
 * the result is TYPE's rounding of the present rounding. From Q8_0 (127 steps a side)
 * to Q6_K (31) the first rounding is about a quarter of the second; a mat-vec's error
 * is bounded by the perturbation of its matrix (Golub and Van Loan, Matrix
 * Computations, 2.7), here the sum of the two, and independent roundings add in
 * quadrature: about 3% more than Q6_K's own. */
#include <errno.h>
#include <fcntl.h>
#include <pthread.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <sys/clonefile.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <unistd.h>

#include "ggml.h"
#include "gguf.h"

#define N_THREADS 8

static void die(const char *what, const char *arg) {
    fprintf(stderr, "requant: %s%s%s%s%s\n", what, arg ? " " : "", arg ? arg : "", errno ? ": " : "", errno ? strerror(errno) : "");
    exit(1);
}

/* "...-00001-of-00002.gguf" -> the path of shard k (1-based); a copy of path when it has no shard number */
static char *shard_path(const char *path, int k, int *n_out) {
    char *p = strdup(path);
    char *q = strstr(p, "-of-");
    int n = 1;
    if (q && q - p >= 6 && q[-6] == '-' && strlen(q) >= 9) {
        n = atoi(q + 4);
        char num[6];
        snprintf(num, sizeof num, "%05d", k);
        memcpy(q - 5, num, 5);
    }
    if (n_out) *n_out = n;
    return p;
}

typedef struct {
    const uint8_t *src;
    uint8_t *dst;
    enum ggml_type st, dt;
    int64_t n_per_row, r0, r1;
    size_t rs_in, rs_out;
} job;

/* rows r0..r1 of one tensor: to float, then to the new type */
static void *convert_rows(void *arg) {
    const job *j = arg;
    const int64_t chunk = 64;
    float *f = malloc((size_t) (chunk * j->n_per_row) * sizeof *f);
    const struct ggml_type_traits *tr = ggml_get_type_traits(j->st);
    for (int64_t r = j->r0; r < j->r1; r += chunk) {
        const int64_t n = r + chunk <= j->r1 ? chunk : j->r1 - r;
        const uint8_t *s = j->src + (size_t) r * j->rs_in;
        if (j->st == GGML_TYPE_F32) memcpy(f, s, (size_t) n * j->rs_in);
        else tr->to_float(s, f, n * j->n_per_row);
        ggml_quantize_chunk(j->dt, f, j->dst + (size_t) r * j->rs_out, 0, n, j->n_per_row, NULL);
    }
    free(f);
    return NULL;
}

/* a SUBSTRING that starts with '^' must start the name */
static int wanted(const char *name, char **subs, int n_subs) {
    for (int i = 0; i < n_subs; i++) {
        if (subs[i][0] == '^' ? strncmp(name, subs[i] + 1, strlen(subs[i] + 1)) == 0 : strstr(name, subs[i]) != NULL) return 1;
    }
    return 0;
}

static void pad_to(FILE *f, size_t n) {
    static const char zeros[64];
    while (n > 0) {
        const size_t k = n < sizeof zeros ? n : sizeof zeros;
        if (fwrite(zeros, 1, k, f) != k) die("write", NULL);
        n -= k;
    }
}

int main(int argc, char **argv) {
    if (argc < 5) {
        fprintf(stderr, "usage: %s IN-00001-of-0000N.gguf OUT-00001-of-0000N.gguf TYPE SUBSTRING...\n", argv[0]);
        return 2;
    }
    enum ggml_type target = GGML_TYPE_COUNT;
    for (int t = 0; t < GGML_TYPE_COUNT; t++) {
        const char *nm = ggml_type_name((enum ggml_type) t);
        if (nm && strcasecmp(nm, argv[3]) == 0) target = (enum ggml_type) t;
    }
    if (target == GGML_TYPE_COUNT || ggml_quantize_requires_imatrix(target)) die("not a type this tool writes:", argv[3]);
    char **subs = argv + 4;
    const int n_subs = argc - 4;

    int n_shards = 1, n_out = 1;
    free(shard_path(argv[1], 1, &n_shards));
    free(shard_path(argv[2], 1, &n_out));
    if (n_out != n_shards) die("IN and OUT name a different number of shards", NULL);

    char note[512];
    int len = snprintf(note, sizeof note, "%s:", ggml_type_name(target));
    for (int i = 0; i < n_subs && len < (int) sizeof note - 1; i++) len += snprintf(note + len, sizeof note - (size_t) len, "%s%s", i ? "," : "", subs[i]);

    double total_in = 0, total_out = 0;
    int total_changed = 0;
    for (int k = 1; k <= n_shards; k++) {
        char *in_path = shard_path(argv[1], k, NULL), *out_path = shard_path(argv[2], k, NULL);
        if (access(out_path, F_OK) == 0) { errno = 0; die("will not overwrite", out_path); }
        errno = 0;

        struct ggml_context *meta = NULL;
        struct gguf_init_params gp = { .no_alloc = true, .ctx = &meta };
        struct gguf_context *in = gguf_init_from_file(in_path, gp);
        if (!in) die("cannot read", in_path);
        const int64_t n = gguf_get_n_tensors(in);

        char *change = calloc((size_t) n + 1, 1);
        int n_change = 0;
        for (int64_t i = 0; i < n; i++) {
            const char *name = gguf_get_tensor_name(in, i);
            const struct ggml_tensor *t = ggml_get_tensor(meta, name);
            const struct ggml_type_traits *tr = ggml_get_type_traits(t->type);
            if (wanted(name, subs, n_subs) && ggml_n_dims(t) >= 2 && t->type != target &&
                t->ne[0] % ggml_blck_size(target) == 0 && (t->type == GGML_TYPE_F32 || tr->to_float) &&
                ggml_row_size(target, t->ne[0]) < ggml_row_size(t->type, t->ne[0])) {
                change[i] = 1;
                n_change++;
            }
        }

        if (n_change == 0) {   /* nothing to do in this shard */
            if (clonefile(in_path, out_path, 0) != 0) {
                errno = 0;
                FILE *a = fopen(in_path, "rb"), *b = fopen(out_path, "wb");
                if (!a || !b) die("cannot copy", in_path);
                char *buf = malloc(1 << 22);
                size_t got;
                while ((got = fread(buf, 1, 1 << 22, a)) > 0) if (fwrite(buf, 1, got, b) != got) die("write", out_path);
                free(buf); fclose(a); fclose(b);
            }
            printf("shard %d: no tensor to change, copied\n", k);
            free(change); gguf_free(in); ggml_free(meta); free(in_path); free(out_path);
            continue;
        }

        const int fd = open(in_path, O_RDONLY);
        struct stat sb;
        if (fd < 0 || fstat(fd, &sb) != 0) die("cannot open", in_path);
        const uint8_t *map = mmap(NULL, (size_t) sb.st_size, PROT_READ, MAP_PRIVATE, fd, 0);
        if (map == MAP_FAILED) die("cannot map", in_path);
        const uint8_t *data = map + gguf_get_data_offset(in);

        struct gguf_context *out = gguf_init_empty();
        gguf_set_kv(out, in);
        gguf_set_val_str(out, "q4.requant", note);
        for (int64_t i = 0; i < n; i++) {
            const char *name = gguf_get_tensor_name(in, i);
            gguf_add_tensor(out, ggml_get_tensor(meta, name));
            if (change[i]) gguf_set_tensor_type(out, name, target);
        }

        FILE *f = fopen(out_path, "wb");
        if (!f) die("cannot create", out_path);
        const size_t meta_size = gguf_get_meta_size(out);
        void *mbuf = malloc(meta_size);
        gguf_get_meta_data(out, mbuf);
        if (fwrite(mbuf, 1, meta_size, f) != meta_size) die("write", out_path);
        free(mbuf);

        const size_t align = gguf_get_alignment(out);
        size_t pos = 0;   /* in the data section */
        for (int64_t i = 0; i < n; i++) {
            const char *name = gguf_get_tensor_name(in, i);
            const struct ggml_tensor *t = ggml_get_tensor(meta, name);
            const uint8_t *src = data + gguf_get_tensor_offset(in, i);
            const size_t size_in = gguf_get_tensor_size(in, i);
            const size_t off = gguf_get_tensor_offset(out, i);
            if (off < pos) die("tensor offsets out of order at", name);
            pad_to(f, off - pos);
            pos = off;
            if (!change[i]) {
                if (fwrite(src, 1, size_in, f) != size_in) die("write", out_path);
                pos += size_in;
                continue;
            }
            const int64_t n_per_row = t->ne[0], nrows = ggml_nelements(t) / n_per_row;
            const size_t rs_in = ggml_row_size(t->type, n_per_row), rs_out = ggml_row_size(target, n_per_row);
            const size_t size_out = rs_out * (size_t) nrows;
            if (size_out != gguf_get_tensor_size(out, i) || rs_in * (size_t) nrows != size_in) die("size mismatch at", name);
            uint8_t *dst = malloc(size_out);
            pthread_t th[N_THREADS];
            job jobs[N_THREADS];
            for (int w = 0; w < N_THREADS; w++) {
                jobs[w] = (job) { src, dst, t->type, target, n_per_row, nrows * w / N_THREADS, nrows * (w + 1) / N_THREADS, rs_in, rs_out };
                if (pthread_create(&th[w], NULL, convert_rows, &jobs[w]) != 0) die("cannot start a thread", NULL);
            }
            for (int w = 0; w < N_THREADS; w++) pthread_join(th[w], NULL);
            if (fwrite(dst, 1, size_out, f) != size_out) die("write", out_path);
            free(dst);
            pos += size_out;
            total_in += (double) size_in; total_out += (double) size_out; total_changed++;
            printf("  %-44s %-6s -> %-6s %8.1f -> %8.1f MB\n", name, ggml_type_name(t->type), ggml_type_name(target),
                   (double) size_in / 1e6, (double) size_out / 1e6);
            fflush(stdout);
        }
        pad_to(f, (align - pos % align) % align);
        if (fclose(f) != 0) die("write", out_path);
        printf("shard %d: %d of %lld tensors changed\n", k, n_change, (long long) n);

        munmap((void *) map, (size_t) sb.st_size);
        close(fd);
        free(change); gguf_free(out); gguf_free(in); ggml_free(meta); free(in_path); free(out_path);
    }
    ggml_quantize_free();
    printf("%d tensors, %.1f -> %.1f MB (%s)\n", total_changed, total_in / 1e6, total_out / 1e6, note);
    return 0;
}
