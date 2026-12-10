/* weight_budget.c - weight bytes a decode step reads, grouped by tensor role.
 *
 *   weight_budget [--by-type] MODEL-00001-of-0000N.gguf [more shards]
 *
 * --by-type splits each role by quantization type (mixed-type roles).
 * Experts count 8/256 of their size (top-8 routing), gathered tables (token
 * embedding, PLE) and the MTP block count zero. This is the numerator of the
 * bandwidth roof: bytes per token / measured GB/s = the floor of a step. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "ggml.h"
#include "gguf.h"

typedef struct { char name[96]; double per_tok, total; char types[64]; long long ne0, ne1; } row;

static int cmp(const void *a, const void *b) {
    const double x = ((const row *) a)->per_tok, y = ((const row *) b)->per_tok;
    return x < y ? 1 : x > y ? -1 : 0;
}

/* "blk.17.ffn_up_exps.weight" -> "blk.N.ffn_up_exps.weight" */
static void role(const char *in, char *out, size_t cap) {
    if (strncmp(in, "blk.", 4) == 0) {
        const char *p = in + 4;
        while (*p >= '0' && *p <= '9') p++;
        snprintf(out, cap, "blk.N%s", p);
    } else {
        snprintf(out, cap, "%s", in);
    }
}

int main(int argc, char **argv) {
    if (argc < 2) { fprintf(stderr, "usage: %s MODEL.gguf [more shards]\n", argv[0]); return 2; }
    row *rows = calloc(4096, sizeof *rows);
    int n_rows = 0;
    const int by_type = strcmp(argv[1], "--by-type") == 0;
    for (int a = 1 + by_type; a < argc; a++) {
        struct gguf_init_params gp = { .no_alloc = true, .ctx = NULL };
        struct ggml_context *meta = NULL;
        gp.ctx = &meta;
        struct gguf_context *g = gguf_init_from_file(argv[a], gp);
        if (!g) { fprintf(stderr, "cannot read %s\n", argv[a]); return 1; }
        for (int64_t i = 0; i < gguf_get_n_tensors(g); i++) {
            const char *name = gguf_get_tensor_name(g, i);
            const struct ggml_tensor *t = ggml_get_tensor(meta, name);
            const double bytes = (double) ggml_nbytes(t);
            double per_tok = bytes;
            if (strstr(name, "_exps")) per_tok = bytes * 8.0 / 256.0;
            if (strstr(name, "token_embd")) per_tok = 0;   /* token and PLE tables: a few gathered rows */
            if (strncmp(name, "mtp", 3) == 0 || strstr(name, "nextn")) per_tok = 0;
            char key[96];
            role(name, key, sizeof key);
            if (by_type) {
                const size_t l = strlen(key);
                snprintf(key + l, sizeof key - l, " %s", ggml_type_name(t->type));
            }
            int k = 0;
            while (k < n_rows && strcmp(rows[k].name, key) != 0) k++;
            if (k == n_rows) {
                snprintf(rows[k].name, sizeof rows[k].name, "%s", key);
                rows[k].ne0 = t->ne[0];   /* K of the mat-vec */
                rows[k].ne1 = t->ne[1];   /* M */
                n_rows++;
            }
            rows[k].per_tok += per_tok;
            rows[k].total += bytes;
            const char *tn = ggml_type_name(t->type);
            if (!strstr(rows[k].types, tn) && strlen(rows[k].types) + strlen(tn) + 2 < sizeof rows[k].types) {
                if (rows[k].types[0]) strcat(rows[k].types, ",");
                strcat(rows[k].types, tn);
            }
        }
        gguf_free(g);
        ggml_free(meta);
    }
    qsort(rows, (size_t) n_rows, sizeof *rows, cmp);
    double tot = 0, all = 0;
    for (int k = 0; k < n_rows; k++) { tot += rows[k].per_tok; all += rows[k].total; }
    printf("%-44s %9s %6s  %-13s %s\n", "tensor (all layers)", "MB/token", "share", "K x M", "types");
    for (int k = 0; k < n_rows && rows[k].per_tok > 0; k++) {
        char shape[32];
        snprintf(shape, sizeof shape, "%lldx%lld", rows[k].ne0, rows[k].ne1);
        printf("%-44s %9.1f %5.1f%%  %-13s %s\n", rows[k].name, rows[k].per_tok / 1e6, 100 * rows[k].per_tok / tot, shape, rows[k].types);
    }
    printf("read per token: %.3f GB of %.2f GB in the files\n", tot / 1e9, all / 1e9);
    free(rows);
    return 0;
}
