/* compare_logits.c - compare two float32 logit dumps (reference first).
 *
 *   compare_logits REF.f32 TEST.f32
 *
 * Prints the argmax of each, the maximum absolute difference, the RMS
 * difference, the KL divergence KL(ref || test) of the softmaxes and the
 * overlap of the top-10 sets. Exit status 1 when the argmax differs. */
#include <math.h>
#include <stdio.h>
#include <stdlib.h>

static float *load(const char *path, long *n) {
    FILE *f = fopen(path, "rb");
    if (!f) { fprintf(stderr, "cannot open %s\n", path); exit(2); }
    fseek(f, 0, SEEK_END);
    *n = ftell(f) / (long) sizeof(float);
    fseek(f, 0, SEEK_SET);
    float *x = malloc((size_t) *n * sizeof *x);
    if (!x || fread(x, sizeof *x, (size_t) *n, f) != (size_t) *n) { fprintf(stderr, "cannot read %s\n", path); exit(2); }
    fclose(f);
    return x;
}

static void topk(const float *x, long n, int k, long *out) {
    for (int j = 0; j < k; j++) out[j] = -1;
    for (long i = 0; i < n; i++) {
        int j = k;
        while (j > 0 && (out[j - 1] < 0 || x[i] > x[out[j - 1]])) j--;
        if (j >= k) continue;
        for (int t = k - 1; t > j; t--) out[t] = out[t - 1];
        out[j] = i;
    }
}

int main(int argc, char **argv) {
    if (argc != 3) { fprintf(stderr, "usage: %s REF.f32 TEST.f32\n", argv[0]); return 2; }
    long n, m;
    float *a = load(argv[1], &n), *b = load(argv[2], &m);
    if (n != m) { fprintf(stderr, "size mismatch: %ld vs %ld\n", n, m); return 2; }

    double max_abs = 0, sq = 0, ma = -INFINITY, mb = -INFINITY;
    for (long i = 0; i < n; i++) {
        const double d = fabs((double) a[i] - b[i]);
        if (d > max_abs) max_abs = d;
        sq += d * d;
        if (a[i] > ma) ma = a[i];
        if (b[i] > mb) mb = b[i];
    }
    double za = 0, zb = 0;
    for (long i = 0; i < n; i++) { za += exp(a[i] - ma); zb += exp(b[i] - mb); }
    double kl = 0;
    for (long i = 0; i < n; i++) {
        const double pa = exp(a[i] - ma) / za;
        const double lpa = a[i] - ma - log(za), lpb = b[i] - mb - log(zb);
        if (pa > 0) kl += pa * (lpa - lpb);
    }
    long ta[10], tb[10];
    topk(a, n, 10, ta);
    topk(b, n, 10, tb);
    int overlap = 0;
    for (int i = 0; i < 10; i++) for (int j = 0; j < 10; j++) overlap += ta[i] == tb[j];

    printf("argmax ref %ld (%.4f) test %ld (%.4f) | max|d| %.5f rms %.5f | KL %.3e | top10 overlap %d/10 | p_top ref %.4f\n",
           ta[0], a[ta[0]], tb[0], b[tb[0]], max_abs, sqrt(sq / n), kl, overlap, 1.0 / za);
    return ta[0] == tb[0] ? 0 : 1;
}
