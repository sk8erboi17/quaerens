/* test_attach.c - image paths in a chat line: words, escapes, URLs, folds. */
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

#include "qwen4.h"

static int failures;
#define CHECK(c, ...) do { if (!(c)) { failures++; fprintf(stderr, "FAIL %s:%d: ", __FILE__, __LINE__); \
                                       fprintf(stderr, __VA_ARGS__); fputc('\n', stderr); } } while (0)

static char dir[256];

static void touch(const char *name) {
    char p[512];
    snprintf(p, sizeof p, "%s/%s", dir, name);
    FILE *f = fopen(p, "w");
    if (f) { fputs("x", f); fclose(f); }
}

/* splits line; checks the image count, the text and the first path's name */
static void split(const char *line, int max, int want_n, const char *want_text, const char *want_first) {
    char *paths[4] = { 0 }, *text = NULL;
    const int n = q4_attach_split(line, paths, max, &text);
    CHECK(n == want_n, "'%s': %d images, want %d", line, n, want_n);
    CHECK(text && strcmp(text, want_text) == 0, "'%s': text '%s', want '%s'", line, text ? text : "(null)", want_text);
    if (want_first) {
        char p[512];
        snprintf(p, sizeof p, "%s/%s", dir, want_first);
        CHECK(n > 0 && strcmp(paths[0], p) == 0, "'%s': first path '%s', want '%s'", line, n > 0 ? paths[0] : "", p);
    }
    for (int i = 0; i < n; i++) free(paths[i]);
    free(text);
}

static void fold(const char *buf, const char *from, const char *to, const char *want) {
    const char *a = strstr(buf, from), *b = strstr(buf, to);
    char display[64];
    const size_t n = q4_attach_fold(buf, strlen(buf), (size_t) (a - buf), (size_t) (b - buf) + strlen(to), display,
                                    sizeof display);
    if (!want) { CHECK(n == 0, "fold of '%s' shown as '%.*s'", buf, (int) n, display); return; }
    CHECK(n == strlen(want) && memcmp(display, want, n) == 0, "fold shown as '%.*s', want '%s'", (int) n, display, want);
}

#ifdef __APPLE__
/* Runs a line of JavaScript for Automation on the pasteboard named pb (cleared first). */
static bool jxa(const char *where, const char *pb, const char *body) {
    char path[600], cmd[700];
    snprintf(path, sizeof path, "%s/pb.js", where);
    FILE *f = fopen(path, "w");
    if (!f) return false;
    fprintf(f, "ObjC.import('AppKit');\nvar pb = $.NSPasteboard.pasteboardWithName('%s');\npb.clearContents;\n%s\n", pb, body);
    fclose(f);
    snprintf(cmd, sizeof cmd, "/usr/bin/osascript -l JavaScript '%s' >/dev/null 2>&1", path);
    return system(cmd) == 0;
}
#endif

int main(void) {
    const char *tmp = getenv("TMPDIR");
    snprintf(dir, sizeof dir, "%s/q4attach.XXXXXX", tmp && *tmp ? tmp : "/tmp");
    if (!mkdtemp(dir)) { perror("mkdtemp"); return 1; }
    touch("a.png");
    touch("my photo.JPG");
    touch("notes.txt");
    touch("a-very-long-file-name-for-a-picture-taken-on-holiday-2026.jpeg");

    char line[1024], want[1024];
    const char *M = Q4_MEDIA_MARKER;

    snprintf(line, sizeof line, "%s/a.png describe it", dir);
    snprintf(want, sizeof want, "%sdescribe it", M);
    split(line, 4, 1, want, "a.png");

    /* a dropped file: spaces escaped; a quoted one; the text between them trimmed */
    snprintf(line, sizeof line, "  compare %s/my\\ photo.JPG  and '%s/a.png' ", dir, dir);
    snprintf(want, sizeof want, "compare%sand%s", M, M);
    split(line, 4, 2, want, "my photo.JPG");

    snprintf(line, sizeof line, "\"%s/my photo.JPG\"", dir);
    split(line, 4, 1, M, "my photo.JPG");

    snprintf(line, sizeof line, "file://%s/my%%20photo.JPG what is it", dir);
    snprintf(want, sizeof want, "%swhat is it", M);
    split(line, 4, 1, want, "my photo.JPG");

    /* ~/ is the home directory */
    const char *home = getenv("HOME");
    char *saved = home ? strdup(home) : NULL;
    setenv("HOME", dir, 1);
    split("~/a.png", 4, 1, M, "a.png");
    if (saved) { setenv("HOME", saved, 1); free(saved); }

    /* not images, missing files and words past the limit stay text */
    snprintf(line, sizeof line, "read %s/notes.txt and %s/missing.png", dir, dir);
    split(line, 4, 0, line, NULL);
    snprintf(line, sizeof line, "%s/a.png %s/a.png", dir, dir);
    snprintf(want, sizeof want, "%s%s/a.png", M, dir);
    split(line, 1, 1, want, "a.png");
    split("just text", 4, 0, "just text", NULL);

    /* a paste is folded when it holds image paths only */
    snprintf(line, sizeof line, "%s/a.png %s/my\\ photo.JPG ", dir, dir);
    CHECK(q4_attach_fold(line, strlen(line), 0, strlen(line), NULL, 0) != 0, "paste of two images");
    snprintf(line, sizeof line, "look %s/a.png", dir);
    CHECK(q4_attach_fold(line, strlen(line), 0, strlen(line), NULL, 0) == 0, "paste with text");
    snprintf(line, sizeof line, "%s/notes.txt", dir);
    CHECK(q4_attach_fold(line, strlen(line), 0, strlen(line), NULL, 0) == 0, "paste of a text file");

    /* the fold reads as its images, numbered from the line's start */
    snprintf(line, sizeof line, "x %s/a.png %s/my\\ photo.JPG z", dir, dir);
    char first[600];
    snprintf(first, sizeof first, "%s/my", dir);
    fold(line, first, "photo.JPG", "[Image #2]");
    snprintf(first, sizeof first, "%s/a.png", dir);
    fold(line, first, "photo.JPG", "[Image #1] [Image #2]");
    fold(line, "/a.png", "photo.JPG", "[Image #2]");                 /* a word cut by the start counts as earlier */
    fold(line, "x", "photo.JPG", NULL);                              /* text in the fold: linenoise's own label */
    fold(line, "z", "z", NULL);
    snprintf(line, sizeof line, "some pasted text\nwith %s/a.png inside\n", dir);
    fold(line, "some", "inside", NULL);
    /* many images in one fold: a range, which always fits */
    char d[64];
    size_t ln = 0;
    for (int i = 0; i < 7; i++) ln += (size_t) snprintf(line + ln, sizeof line - ln, "%s/a.png ", dir);
    size_t n = q4_attach_fold(line, ln, 0, ln, d, sizeof d);
    CHECK(n == 15 && memcmp(d, "[Images #1-#7] ", 15) == 0,     /* the blank the fold ends with is shown */ "seven images shown as '%.*s'", (int) n, d);

    /* a whole line as the agent shows it outside the line editor */
    snprintf(line, sizeof line, "look at %s/a.png and %s/my\\ photo.JPG not %s/notes.txt", dir, dir, dir);
    char want2[700];
    snprintf(want2, sizeof want2, "look at [Image #1] and [Image #2] not %s/notes.txt", dir);
    char *shown = q4_attach_display(line);
    CHECK(strcmp(shown, want2) == 0, "display '%s'", shown);
    free(shown);
    shown = q4_attach_display("no image here. Really.");
    CHECK(strcmp(shown, "no image here. Really.") == 0, "display of plain text '%s'", shown);
    free(shown);

#ifdef __APPLE__
    /* Ctrl-V. A private pasteboard stands for the clipboard, which the test never touches. */
    char pb[64], js[1600];
    snprintf(pb, sizeof pb, "q4-test-%ld", (long) getpid());
    setenv("Q4_PASTEBOARD", pb, 1);
    /* 1. nothing but text on it */
    if (jxa(dir, pb, "pb.setStringForType('hello', 'public.utf8-plain-text');")) {
        char *t = q4_attach_paste();
        CHECK(t == NULL, "text on the clipboard gave '%s'", t);
        free(t);
        /* 2. two files copied, as the Finder copies them: the image is taken, the text file is not */
        snprintf(js, sizeof js, "pb.writeObjects($([$.NSURL.fileURLWithPath('%s/my photo.JPG'), $.NSURL.fileURLWithPath('%s/notes.txt')]));", dir, dir);
        CHECK(jxa(dir, pb, js), "could not put files on the test pasteboard");
        t = q4_attach_paste();
        snprintf(want2, sizeof want2, "%s/my\\ photo.JPG ", dir);
        CHECK(t && strcmp(t, want2) == 0, "copied files gave '%s', expected '%s'", t ? t : "(none)", want2);
        if (t) CHECK(q4_attach_fold(t, strlen(t), 0, strlen(t), NULL, 0) != 0, "the pasted path must fold");
        free(t);
        /* a terminal that pastes the name alone for a copied file: the name becomes the path */
        t = q4_attach_pasted("my photo.JPG", 12);
        CHECK(t && strcmp(t, want2) == 0, "a pasted name gave '%s'", t ? t : "(none)");
        free(t);
        t = q4_attach_pasted("my\\ photo.JPG\r", 14);
        CHECK(t && strcmp(t, want2) == 0, "a pasted escaped name gave '%s'", t ? t : "(none)");
        free(t);
        t = q4_attach_pasted("other.jpg", 9);              /* not the copied file */
        CHECK(t == NULL, "another name gave '%s'", t);
        free(t);
        t = q4_attach_pasted("notes.txt", 9);              /* copied, but not an image */
        CHECK(t == NULL, "a text file's name gave '%s'", t);
        free(t);
        t = q4_attach_pasted("some words, pasted", 18);
        CHECK(t == NULL, "plain text gave '%s'", t);
        free(t);
        /* one file copied and its name pasted on each of 16 lines, the most a
         * paste names: a path for each line, 16 times what the copy holds */
        snprintf(js, sizeof js, "pb.writeObjects($([$.NSURL.fileURLWithPath('%s/my photo.JPG')]));", dir);
        CHECK(jxa(dir, pb, js), "could not put a file on the test pasteboard");
        char names16[16 * 16], want16[16 * 700];
        size_t nn = 0, wn = 0;
        for (int i = 0; i < 16; i++) {
            nn += (size_t) snprintf(names16 + nn, sizeof names16 - nn, "my photo.JPG\n");
            wn += (size_t) snprintf(want16 + wn, sizeof want16 - wn, "%s", want2);
        }
        t = q4_attach_pasted(names16, nn);
        CHECK(t && strcmp(t, want16) == 0, "a name pasted 16 times gave '%s'", t ? t : "(none)");
        free(t);
        /* a copied image file the decoder does not read: the picture the Finder puts beside it */
        snprintf(js, sizeof js, "pb.writeObjects($([$.NSURL.fileURLWithPath('%s/notes.txt')])); "
                 "var im = $.NSImage.alloc.initWithSize($.NSMakeSize(8, 6)); im.lockFocus; $.NSColor.greenColor.set; "
                 "$.NSBezierPath.fillRect($.NSMakeRect(0, 0, 8, 6)); im.unlockFocus; "
                 "pb.addTypesOwner($(['public.tiff']), null); pb.setDataForType(im.TIFFRepresentation, 'public.tiff');", dir);
        CHECK(jxa(dir, pb, js), "could not put a file and a picture on the test pasteboard");
        t = q4_attach_paste();
        CHECK(t && strstr(t, "/q4-clip-") && strstr(t, ".png "), "a copied file with a picture gave '%s'", t ? t : "(none)");
        free(t);
        /* 3. a picture copied as data (TIFF, as most programs copy it): saved as a PNG that names an image */
        CHECK(jxa(dir, pb, "var im = $.NSImage.alloc.initWithSize($.NSMakeSize(8, 6)); im.lockFocus; $.NSColor.redColor.set; "
                           "$.NSBezierPath.fillRect($.NSMakeRect(0, 0, 8, 6)); im.unlockFocus; pb.setDataForType(im.TIFFRepresentation, 'public.tiff');"),
              "could not put a picture on the test pasteboard");
        t = q4_attach_paste();
        CHECK(t && strstr(t, "/q4-clip-") && strstr(t, ".png "), "a copied picture gave '%s'", t ? t : "(none)");
        if (t) {
            char *paths2[2], *text2;
            const int k = q4_attach_split(t, paths2, 2, &text2);
            CHECK(k == 1, "the saved picture is not an image file: '%s'", t);
            if (k == 1) {
                FILE *f = fopen(paths2[0], "rb");
                unsigned char sig[8] = { 0 };
                const size_t got = f ? fread(sig, 1, 8, f) : 0;
                if (f) fclose(f);
                CHECK(got == 8 && memcmp(sig, "\x89PNG\r\n\x1a\n", 8) == 0, "the saved picture is not a PNG");
                free(paths2[0]);
            }
            free(text2);
        }
        free(t);
        if (!jxa(dir, pb, "pb.releaseGlobally;")) fprintf(stderr, "could not release the test pasteboard\n");
    } else {
        fprintf(stderr, "attach: osascript is not usable here, the clipboard test is skipped\n");
    }
    unsetenv("Q4_PASTEBOARD");
#endif

    char cmd[600];
    snprintf(cmd, sizeof cmd, "rm -rf '%s'", dir);
    if (system(cmd) != 0) fprintf(stderr, "could not remove %s\n", dir);
    if (failures) { fprintf(stderr, "%d failures\n", failures); return 1; }
    printf("attach: ok\n");
    return 0;
}
