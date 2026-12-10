/* test_vision.c - image preprocessing: target sizes and bicubic resampling.
 * The sizes are the ones libmtmd chose for the same images (tools/llama_mtmd);
 * the whole encoder is checked against it by its embeddings (docs/VISION.md).
 * And where q4 looks for a model's projector, on projectors of metadata only. */
#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

#include "qwen4.h"

static int failures;
#define CHECK(c, ...) do { if (!(c)) { failures++; fprintf(stderr, "FAIL %s:%d: ", __FILE__, __LINE__); \
                                       fprintf(stderr, __VA_ARGS__); fputc('\n', stderr); } } while (0)

static char root[PATH_MAX];

/* A file under root; with name, a projector of metadata only: its type,
 * general.name and output width. */
static void put(const char *rel, const char *type, const char *name, uint32_t dim) {
    char p[PATH_MAX];
    snprintf(p, sizeof p, "%s/%s", root, rel);
    char *slash = strrchr(p, '/');
    *slash = '\0';
    mkdir(p, 0755);
    *slash = '/';
    if (!name) {
        FILE *f = fopen(p, "wb");
        if (f) fclose(f);
        return;
    }
    struct gguf_context *g = gguf_init_empty();
    gguf_set_val_str(g, "general.architecture", "clip");
    gguf_set_val_str(g, "general.name", name);
    gguf_set_val_str(g, "clip.projector_type", type);
    gguf_set_val_u32(g, "clip.vision.projection_dim", dim);
    if (!gguf_write_to_file(g, p, false)) fprintf(stderr, "cannot write %s\n", p);
    gguf_free(g);
}

/* The projector q4 finds for root/rel: its path below root, or "(none)". */
static const char *found(const char *rel, const char *name, uint32_t n_embd) {
    static char out[PATH_MAX];
    char p[PATH_MAX], real[PATH_MAX], real_root[PATH_MAX];
    snprintf(p, sizeof p, "%s/%s", root, rel);
    char *f = q4_vision_find(p, name, n_embd);
    if (!f || !realpath(f, real) || !realpath(root, real_root)) snprintf(out, sizeof out, "(none)");
    else snprintf(out, sizeof out, "%s", real + strlen(real_root) + 1);
    free(f);
    return out;
}

static void test_find(void) {
    const char *tmp = getenv("TMPDIR");
    snprintf(root, sizeof root, "%s/q4vision.XXXXXX", tmp && *tmp ? tmp : "/tmp");
    if (!mkdtemp(root)) { perror("mkdtemp"); failures++; return; }
    const char *const qwen = "Qwen4-35B-A3B";
    put("ds4/single.gguf", NULL, NULL, 0);
    put("A-Other-GGUF/mmproj-F16.gguf", "qwen3vl_merger", "Other-7B", 2048);       /* another model */
    put("B-Wide-GGUF/mmproj-F16.gguf", "qwen3vl_merger", qwen, 4096);              /* the name, not the width */
    put("C-Qwen4-GGUF/mmproj-BF16.gguf", "qwen2vl_merger", qwen, 2048);            /* a type the encoder does not take */
    put("C-Qwen4-GGUF/mmproj-F16.gguf", "qwen3vl_merger", qwen, 2048);
    put("C-Qwen4-GGUF/UD-Q4_K_M/model-00001-of-00002.gguf", NULL, NULL, 0);
    const char *got = found("ds4/single.gguf", qwen, 2048);
    CHECK(strcmp(got, "C-Qwen4-GGUF/mmproj-F16.gguf") == 0, "beside: %s", got);
    got = found("ds4/single.gguf", NULL, 2048);
    CHECK(strcmp(got, "(none)") == 0, "beside without the model's name: %s", got);
    got = found("ds4/single.gguf", "Other-7B", 4096);
    CHECK(strcmp(got, "(none)") == 0, "beside, the name of one and the width of another: %s", got);
    /* the parent comes first, as before: there the first by name is taken */
    got = found("C-Qwen4-GGUF/UD-Q4_K_M/model-00001-of-00002.gguf", qwen, 2048);
    CHECK(strcmp(got, "C-Qwen4-GGUF/mmproj-BF16.gguf") == 0, "parent: %s", got);
    /* the model's own directory comes before the rest */
    put("ds4/mmproj-own.gguf", "qwen3vl_merger", "Other-7B", 2048);
    got = found("ds4/single.gguf", qwen, 2048);
    CHECK(strcmp(got, "ds4/mmproj-own.gguf") == 0, "own directory: %s", got);
    char cmd[PATH_MAX + 16];
    snprintf(cmd, sizeof cmd, "rm -rf '%s'", root);
    if (system(cmd) != 0) fprintf(stderr, "could not remove %s\n", root);
}

int main(void) {
    test_find();

    /* qwen3vl: 32-pixel alignment, 8 to 4096 tiles of 32x32 */
    static const int cases[][4] = {
        { 640,  488,  640,  480 },   /* rounded to the alignment */
        { 512,  512,  512,  512 },
        { 768,  768,  768,  768 },
        { 3000, 2000, 2496, 1664 },  /* over the pixel limit: scaled down, floored */
        { 60,   40,   128,  96 },    /* under it: scaled up, ceiled */
        { 333,  900,  320,  896 },
        { 1,    1,    96,   96 },
    };
    for (size_t i = 0; i < sizeof cases / sizeof cases[0]; i++) {
        int w, h;
        q4_vision_target_size(cases[i][0], cases[i][1], 32, 8 * 1024, 4096 * 1024, &w, &h);
        CHECK(w == cases[i][2] && h == cases[i][3], "%dx%d -> %dx%d, want %dx%d", cases[i][0], cases[i][1], w, h,
              cases[i][2], cases[i][3]);
    }

    /* the same size copies; a flat image stays flat however it is scaled */
    enum { W = 37, H = 23 };
    uint8_t src[W * H * 3], dst[100 * 80 * 3];
    for (int i = 0; i < W * H * 3; i++) src[i] = (uint8_t) (i * 7);
    CHECK(q4_vision_resize(src, W, H, dst, W, H) && memcmp(src, dst, sizeof src) == 0, "identity");
    memset(src, 173, sizeof src);
    const int sizes[][2] = { { 100, 80 }, { 10, 5 }, { 37, 80 }, { 100, 23 }, { 1, 1 } };
    for (size_t k = 0; k < sizeof sizes / sizeof sizes[0]; k++) {
        const int dw = sizes[k][0], dh = sizes[k][1];
        CHECK(q4_vision_resize(src, W, H, dst, dw, dh), "resize to %dx%d", dw, dh);
        int bad = 0;
        for (int i = 0; i < dw * dh * 3; i++) bad += dst[i] != 173;
        CHECK(bad == 0, "flat image to %dx%d: %d values changed", dw, dh, bad);
    }

    /* a horizontal ramp scaled down stays a ramp: non-decreasing along x */
    for (int y = 0; y < H; y++)
        for (int x = 0; x < W; x++)
            for (int c = 0; c < 3; c++) src[(y * W + x) * 3 + c] = (uint8_t) (x * 7);
    CHECK(q4_vision_resize(src, W, H, dst, 12, 9), "ramp");
    for (int y = 0; y < 9; y++)
        for (int x = 1; x < 12; x++) CHECK(dst[(y * 12 + x) * 3] >= dst[(y * 12 + x - 1) * 3], "ramp at %d,%d", x, y);

    CHECK(!q4_vision_resize(src, W, H, dst, 0, 5), "an empty target is refused");

    if (failures) { fprintf(stderr, "%d failures\n", failures); return 1; }
    printf("vision: ok\n");
    return 0;
}
