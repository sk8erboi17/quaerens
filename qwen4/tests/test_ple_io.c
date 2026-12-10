/* test_ple_io.c - the parallel n-gram gather returns the serial gather's bytes,
 * with and without the page-cache warmer, on a small Q8_0 table in a file. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <unistd.h>

#include "ggml.h"
#include "qwen4.h"

static int failures;
#define CHECK(c, ...) do { if (!(c)) { failures++; fprintf(stderr, "FAIL %s:%d: ", __FILE__, __LINE__); \
                                       fprintf(stderr, __VA_ARGS__); fputc('\n', stderr); } } while (0)

enum { WIDTH = 128, ROWS = 4096, MAX_GATHER = 9000 };

int main(void) {
    /* a file: some header bytes, then the table, as in a GGUF shard */
    const size_t header = 4096 + 100, row_bytes = ggml_row_size(GGML_TYPE_Q8_0, WIDTH);
    const size_t size = header + (size_t) ROWS * row_bytes;
    const char *tmp = getenv("TMPDIR");
    char path[512];
    snprintf(path, sizeof path, "%s/q4_test_ple_XXXXXX", tmp && *tmp ? tmp : "/tmp");
    const int fd = mkstemp(path);
    if (fd < 0) { perror("mkstemp"); return 1; }
    uint8_t *bytes = malloc(size);
    uint32_t x = 12345;
    for (size_t i = 0; i < size; i++) { x = x * 1664525u + 1013904223u; bytes[i] = (uint8_t) (x >> 24); }
    if (write(fd, bytes, size) != (ssize_t) size) { perror("write"); return 1; }
    free(bytes);

    q4_shard s;
    memset(&s, 0, sizeof s);
    s.path = path;
    s.fd = fd;
    s.map_size = size;
    s.map = mmap(NULL, size, PROT_READ, MAP_SHARED, fd, 0);
    if (s.map == MAP_FAILED) { perror("mmap"); return 1; }

    struct ggml_init_params ip = { .mem_size = ggml_tensor_overhead() * 2, .mem_buffer = NULL, .no_alloc = true };
    struct ggml_context *ctx = ggml_init(ip);
    struct ggml_tensor *t = ggml_new_tensor_2d(ctx, GGML_TYPE_Q8_0, WIDTH, ROWS);
    t->data = s.map + header;

    int32_t *rows = malloc(MAX_GATHER * sizeof *rows);
    for (int i = 0; i < MAX_GATHER; i++) { x = x * 1664525u + 1013904223u; rows[i] = (int32_t) (x % ROWS); }
    rows[1] = rows[0];   /* a repeated row */
    float *ref = malloc((size_t) MAX_GATHER * WIDTH * sizeof *ref);
    float *got = malloc((size_t) MAX_GATHER * WIDTH * sizeof *got);

    const q4_ple_io_params serial = { .warm = 0, .n_readers = 1 };
    const q4_ple_io_params par    = { .warm = 0, .n_readers = 7 };    /* uneven parts */
    const q4_ple_io_params warm   = { .warm = 1, .n_readers = 16 };
    q4_ple_io *a = q4_ple_io_start(&s, t, 0, &serial);
    q4_ple_io *b = q4_ple_io_start(&s, t, 0, &par);
    q4_ple_io *c = q4_ple_io_start(&s, t, 0, &warm);
    CHECK(!q4_ple_io_warm_wait(a), "no warmer was asked for");
    CHECK(q4_ple_io_warm_wait(c), "the warmer read the whole table");

    const int counts[] = { 1, 2, 3, 7, 16, 255, 256, 1000, MAX_GATHER };
    for (size_t k = 0; k < sizeof counts / sizeof counts[0]; k++) {
        const int n = counts[k];
        const size_t bytes_out = (size_t) n * WIDTH * sizeof(float);
        q4_ple_io_gather(a, rows, n, ref);
        for (int rep = 0; rep < 3; rep++) {   /* the pool is reused */
            memset(got, 0xff, bytes_out);
            q4_ple_io_gather(b, rows, n, got);
            CHECK(memcmp(ref, got, bytes_out) == 0, "parallel gather of %d rows differs (rep %d)", n, rep);
            memset(got, 0xff, bytes_out);
            q4_ple_io_gather(c, rows, n, got);
            CHECK(memcmp(ref, got, bytes_out) == 0, "warm gather of %d rows differs (rep %d)", n, rep);
        }
    }
    /* the gather is the type's own dequantization of the row */
    float row0[WIDTH];
    ggml_get_type_traits(GGML_TYPE_Q8_0)->to_float(s.map + header + (size_t) rows[5] * row_bytes, row0, WIDTH);
    CHECK(memcmp(row0, ref + 5 * WIDTH, sizeof row0) == 0, "row 5 is not the dequantized table row");

    q4_ple_io_free(a);
    q4_ple_io_free(b);
    q4_ple_io_free(c);
    ggml_free(ctx);
    munmap(s.map, size);
    close(fd);
    unlink(path);
    free(rows);
    free(ref);
    free(got);
    if (failures) { fprintf(stderr, "ple_io: %d failure(s)\n", failures); return 1; }
    puts("ple_io: all tests passed");
    return 0;
}
