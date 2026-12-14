/* qwen4_chat.c - the chat: the program's command line, and what the user
 * sees around the model's text.
 *
 * The parts, in order:
 *
 *   1. The chat template: Qwen4's turns, images and tool calls as tokens,
 *      and the reasoning effort levels.
 *   2. The status bar on the terminal's last row, and the arrow-key menu.
 *   3. Images named in a chat line: paths typed, pasted or dropped on the
 *      terminal, shown as "[Image #N]".
 *   4. The clipboard's files and picture (macOS, through osascript).
 *   5. The command line: main(), completion, the chat loop, the dumps the
 *      validation reads, the benchmark, perplexity, and the way into the
 *      agent (qwen4_agent.c).
 *
 * The unit tests link this file for parts 1 to 4 and have a main() of their
 * own, so they build it with Q4_NO_MAIN, which leaves part 5 out. */
#include <ctype.h>
#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <math.h>
#include <poll.h>
#include <pthread.h>
#include <signal.h>
#include <spawn.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <sys/ioctl.h>
#include <sys/wait.h>
#include <termios.h>
#include <time.h>
#include <unistd.h>

#include "qwen4.h"
#include "linenoise.h"

/* ============================================================================
 * The chat template (the GGUF's tokenizer.chat_template)
 * ============================================================================
 *
 *   <|im_start|>system\nReasoning effort is set to {effort}.<|im_end|>\n
 *   [<|im_start|>system\n{system}<|im_end|>\n]
 *   <|im_start|>user\n{message}<|im_end|>\n      (an image: <|vision_start|>{image}<|vision_end|>)
 *   <|im_start|>assistant\n<think>          (+ "</think>" when effort is off)
 *
 * A finished assistant turn ends with <|im_end|> followed by "\n".
 *
 * With tools (the agent, qwen4_agent.c) the first block also lists them, the model
 * calls one with
 *
 *   <tool_call>\n<function=NAME>\n<parameter=ARG>\nvalue\n</parameter>\n</function>\n</tool_call>
 *
 * and each result comes back as  <|im_start|>tool\n{result}\n<|im_end|>\n . */

const char *q4_effort_name(q4_effort e) {
    switch (e) {
        case Q4_EFFORT_OFF:   return "off";
        case Q4_EFFORT_LOW:   return "low";
        case Q4_EFFORT_HIGH:  return "high";
        case Q4_EFFORT_XHIGH: return "xhigh";
    }
    return "high";
}

/* The levels the template takes, in the enum's order. */
static const q4_effort effort_levels[] = { Q4_EFFORT_OFF, Q4_EFFORT_LOW, Q4_EFFORT_HIGH, Q4_EFFORT_XHIGH };
enum { N_EFFORT = (int) (sizeof effort_levels / sizeof effort_levels[0]) };

bool q4_effort_parse(const char *name, q4_effort *out) {
    for (int i = 0; i < N_EFFORT; i++) {
        if (strcmp(name, q4_effort_name(effort_levels[i])) == 0) { *out = effort_levels[i]; return true; }
    }
    return false;
}

/* The /effort command of the chat and of the agent. arg is what follows the
 * command: a level's name, or nothing, and then the level is chosen from a
 * menu with the arrow keys. Returns 1 with the level in *out (it may be the
 * current one), 0 when the menu was left without a choice, -1 for a name
 * that is no level, -2 when there is no terminal to show the menu on. */
int q4_effort_choose(const char *arg, q4_effort current, q4_effort *out) {
    while (*arg == ' ' || *arg == '\t') arg++;
    char name[16];
    size_t n = strlen(arg);
    while (n > 0 && (arg[n - 1] == ' ' || arg[n - 1] == '\t')) n--;
    if (n > 0) {
        if (n >= sizeof name) return -1;
        memcpy(name, arg, n);
        name[n] = '\0';
        return q4_effort_parse(name, out) ? 1 : -1;
    }
    static const char *const notes[N_EFFORT] = { "no reasoning", "short reasoning", "the model's default", "the longest reasoning" };
    const char *items[N_EFFORT];
    int cur = 0;
    for (int i = 0; i < N_EFFORT; i++) {
        items[i] = q4_effort_name(effort_levels[i]);
        if (effort_levels[i] == current) cur = i;
    }
    if (!q4_term_menu_possible()) return -2;
    const int pick = q4_term_menu("Reasoning effort (arrows to move, Enter to choose, Esc to leave it as it is):", items, notes, N_EFFORT, cur);
    if (pick < 0) return 0;
    *out = effort_levels[pick];
    return 1;
}

/* Template text: the control tokens in it (<|im_start|>, <think>) are
 * matched as the single tokens they are. Appends to out, as every function
 * of this section does. */
static void append(const q4_vocab *v, const char *text, q4_tokens *out) {
    q4_tokenize(v, text, strlen(text), true, out);
}

/* user text is tokenized without special-token parsing, so a message cannot
 * forge a turn boundary */
static void append_plain(const q4_vocab *v, const char *text, q4_tokens *out) {
    q4_tokenize(v, text, strlen(text), false, out);
}

/* The conversation's first block, which states the effort: a chat that
 * changes the level replaces these tokens and reads the rest again. */
void q4_chat_effort_block(const q4_vocab *v, q4_effort e, q4_tokens *out) {
    char head[128];
    snprintf(head, sizeof head, "<|im_start|>system\nReasoning effort is set to %s.<|im_end|>\n", q4_effort_name(e));
    append(v, head, out);
}

/* The tokens before a user message: on the conversation's first turn the
 * effort block and the system message (when there is one, tokenized as
 * plain text like the message), then the user turn's header. */
static void turn_head(const q4_vocab *v, q4_effort e, const char *system, bool first_turn, q4_tokens *out) {
    if (first_turn) {
        q4_chat_effort_block(v, e, out);
        if (system && *system) {
            append(v, "<|im_start|>system\n", out);
            append_plain(v, system, out);
            append(v, "<|im_end|>\n", out);
        }
    }
    append(v, "<|im_start|>user\n", out);
}

/* Closes the user turn and opens the assistant's inside <think>: the model
 * begins with its reasoning. With effort off the reasoning is closed at
 * once, empty, and the model begins with the answer. */
static void turn_tail(const q4_vocab *v, q4_effort e, q4_tokens *out) {
    append(v, "<|im_end|>\n<|im_start|>assistant\n<think>", out);
    if (e == Q4_EFFORT_OFF) append(v, "</think>", out);
}

void q4_chat_user_turn(const q4_vocab *v, q4_effort e, const char *system, const char *user,
                       bool first_turn, q4_tokens *out) {
    turn_head(v, e, system, first_turn, out);
    append_plain(v, user, out);
    turn_tail(v, e, out);
}

/* The text between markers is tokenized part by part, as libmtmd does; each
 * marker becomes <|vision_start|> <|vision_end|> with the image between.
 * at[k] gets the index of the k-th image's <|vision_end|>, the token the
 * image goes before. Returns the number of markers, or -1 at a marker past
 * max_at (out then holds the tokens up to it). */
static int append_with_images(const q4_vocab *v, const char *text, bool parse_special, q4_tokens *out,
                              int *at, int max_at) {
    const size_t marker_len = strlen(Q4_MEDIA_MARKER);
    int n = 0;
    for (const char *p = text;;) {
        const char *mk = strstr(p, Q4_MEDIA_MARKER);
        const size_t len = mk ? (size_t) (mk - p) : strlen(p);
        if (len) q4_tokenize(v, p, len, parse_special, out);
        if (!mk) break;
        if (n == max_at) return -1;
        append(v, "<|vision_start|>", out);
        at[n++] = out->n;
        append(v, "<|vision_end|>", out);
        p = mk + marker_len;
    }
    return n;
}

int q4_chat_user_turn_images(const q4_vocab *v, q4_effort e, const char *system, const char *user,
                             bool first_turn, q4_tokens *out, int *at, int max_at) {
    turn_head(v, e, system, first_turn, out);
    const int n = append_with_images(v, user, false, out, at, max_at);
    turn_tail(v, e, out);
    return n;
}

int q4_tokenize_images(const q4_vocab *v, const char *text, q4_tokens *out, int *at, int max_at) {
    return append_with_images(v, text, true, out, at, max_at);
}

void q4_chat_close_assistant(const q4_vocab *v, q4_tokens *out) {
    append(v, "\n", out);
}

/* ------------------------------------------------- the agent's conversation */

/* The template's text around the tool list. The block is tokenized whole and
 * with control tokens, as the rendered template is: the <tool_call> of the
 * format example is the token the model will emit. The effort line opens
 * this block: with tools there is no block of its own for it. */
void q4_chat_tools_header(const q4_vocab *v, q4_effort e, const char *tools, q4_tokens *out) {
    static const char before[] =
        "<|im_start|>system\nReasoning effort is set to %s.\n\n# Tools\n\n"
        "You may call one or more functions to assist with the user query.\n\n"
        "You are provided with function signatures within <tools></tools> XML tags:\n<tools>\n";
    static const char after[] =
        "</tools>\n\nIf you choose to call a function, use exactly this format:\n"
        "<tool_call>\n<function={function-name}>\n<parameter={parameter-name}>\n{parameter-value}\n"
        "</parameter>\n</function>\n</tool_call><|im_end|>\n";
    /* the 16 bytes are room for the effort's name in place of %s */
    const size_t n = sizeof before + strlen(tools) + sizeof after + 16;
    char *text = malloc(n);
    if (!text) q4_die("out of memory");
    int at = snprintf(text, n, before, q4_effort_name(e));
    snprintf(text + at, n - (size_t) at, "%s%s", tools, after);
    append(v, text, out);
    free(text);
}

void q4_chat_begin(const q4_vocab *v, const char *role, q4_tokens *out) {
    char head[64];
    snprintf(head, sizeof head, "<|im_start|>%s\n", role);
    append(v, head, out);
}

void q4_chat_text(const q4_vocab *v, const char *text, q4_tokens *out) {
    append_plain(v, text, out);
}

int q4_chat_image(const q4_vocab *v, q4_tokens *out) {
    append(v, "<|vision_start|>", out);
    const int at = out->n;
    append(v, "<|vision_end|>", out);
    return at;
}

void q4_chat_end(const q4_vocab *v, q4_tokens *out) {
    append(v, "<|im_end|>\n", out);
}

void q4_chat_open_assistant(const q4_vocab *v, q4_effort e, q4_tokens *out) {
    append(v, "<|im_start|>assistant\n<think>", out);
    if (e == Q4_EFFORT_OFF) append(v, "</think>", out);
}

/* ============================================================================
 * The status bar on the terminal's last row, and the arrow-key menu (/effort)
 * ============================================================================
 *
 * VT100 sequences: DECSTBM (ESC [ top ; bottom r) limits scrolling to the
 * rows above the bar, so the conversation scrolls and the bar stays put;
 * DECSC / DECRC (ESC 7 / ESC 8) save and restore the cursor with its colors,
 * so the bar is drawn without disturbing the text being printed. The window
 * size comes from TIOCGWINSZ and is read again on SIGWINCH.
 *
 * A resize leaves the old bar on the screen, and where is the terminal's
 * business: it adds rows at the bottom or takes them back from its
 * scrollback, it wraps the lines again or cuts them. What does not depend on
 * the terminal is that the bar was below the cursor and nothing else was, so
 * a resize erases every row below the cursor's before the bar is drawn on
 * the new last row (draw, `resized`).
 *
 * Two families of terminals differ in one case, a window that loses rows.
 * xterm and its kin keep the cursor's row on the screen and cut the rows
 * below it, the bar included: the cursor can then be on the last row, on
 * its own text. Apple's Terminal (measured on 2.15, macOS 26.5: a program
 * that asks for the cursor's position after each resize) keeps the last
 * written row, the bar's, at the bottom and pushes the top rows into its
 * scrollback; when the cursor's row goes with them, which a window with a
 * few lines of text at the top does as soon as it loses more rows than
 * that, the cursor is left on the last row, on the old bar, and stays there
 * when the window grows again. On the last row the first family wants the
 * row kept and the second wants it erased, and no sequence can tell the
 * two apart, so the bar remembers which terminal it is in (bar_is_last).
 *
 * Everything that writes the bar is async-signal-safe (write(2), ioctl(2),
 * no stdio, no allocation), because the SIGWINCH and SIGINT handlers redraw
 * or remove it. A thread blocks SIGWINCH while it changes the text, and the
 * threads that change it (the agent's keyboard reader sets the note) take a
 * mutex; a redraw from the signal handler may at worst show a half-written
 * text once. */

#define BAR_MAX 512

/* The bar's state. on, rows and cols are what the signal handlers read or
 * write, hence sig_atomic_t. The texts are written under bar_mu and read
 * without it by draw(). Their lengths come from snprintf, which returns the
 * length the text would have had: a length past its buffer means the text
 * was cut, and draw() then leaves that text out. */
static struct {
    volatile sig_atomic_t on;
    volatile sig_atomic_t rows, cols;
    volatile sig_atomic_t bar_is_last;   /* the terminal keeps the bar's row when a window loses rows (Apple's Terminal) */
    char   text[BAR_MAX];      /* the colored bar */
    size_t len, width;         /* bytes, and columns on screen */
    char   compact[BAR_MAX];   /* without labels, for narrow windows */
    size_t compact_len, compact_width;
    char   note[2 * BAR_MAX];  /* shown at the left when set: what the user types while the agent works */
    size_t note_len, note_width;
} statusbar;

/* Orders the threads that rewrite the texts (q4_bar_set, q4_bar_note). The
 * signal handlers never take it: pthread_mutex_lock is not async-signal-safe,
 * and a handler that waited for a lock its own thread holds would wait
 * forever. */
static pthread_mutex_t bar_mu = PTHREAD_MUTEX_INITIALIZER;

/* ------------------------------------------------- signal-safe formatting */

/* The bytes of one redraw, built on the stack and sent with one write(2).
 * snprintf and stdio are not async-signal-safe, so the handlers' path uses
 * these: put() copies (and drops what does not fit), putu() writes a
 * number in decimal. */
typedef struct { char b[4 * BAR_MAX + 64]; size_t n; } outbuf;

static void put(outbuf *o, const char *s, size_t n) {
    if (o->n + n > sizeof o->b) n = sizeof o->b - o->n;
    memcpy(o->b + o->n, s, n);
    o->n += n;
}
static void puts_(outbuf *o, const char *s) { put(o, s, strlen(s)); }
static void putu(outbuf *o, unsigned v) {
    char t[12];
    int i = 0;
    do { t[i++] = (char) ('0' + v % 10); v /= 10; } while (v);
    while (i) put(o, &t[--i], 1);
}
/* All n bytes to stdout past stdio, a short write continued; it gives up at
 * the first error (an EINTR included). */
static void write_all(const char *s, size_t n) {
    while (n > 0) {
        const ssize_t w = write(STDOUT_FILENO, s, n);
        if (w <= 0) return;
        s += w;
        n -= (size_t) w;
    }
}

/* The window's size into statusbar.rows and .cols. False when it cannot be
 * asked or is too small for a bar (under 3 rows or 10 columns), and then
 * the old size stays. Signal-safe: one ioctl(2). */
static bool read_size(void) {
    struct winsize ws;
    if (ioctl(STDOUT_FILENO, TIOCGWINSZ, &ws) != 0 || ws.ws_row < 3 || ws.ws_col < 10) return false;
    statusbar.rows = ws.ws_row;
    statusbar.cols = ws.ws_col;
    return true;
}

/* Sets the scrolling region (when asked) and draws the bar: centered, or,
 * with a note, the note at the left and the bare figures at the right.
 * After a resize it first clears what the old bar left (resized).
 *
 * The bytes: ESC 7 saves the cursor; ESC [ 1 ; rows-1 r is DECSTBM, which
 * also moves the cursor home, so it must come after the save; ESC [ rows ; 1 H
 * goes to the last row, ESC [ 0 m resets the colors and ESC [ 2 K erases the
 * row; ESC [ n G moves to column n; ESC 8 puts the cursor and colors back.
 * A text never goes past the row's end: the bar falls back to its compact
 * form, then to nothing; the figures beside a note are shown only when
 * both fit. Async-signal-safe (on_winch calls it): it reads the texts
 * without the lock.
 *
 * The bytes after a resize, before those: ESC 7, ESC [ r, ESC 8 give
 * scrolling back to the whole screen with the cursor where it was. Then two
 * steps, in the order the terminal needs.
 *
 * Off the last row: ESC D (index) and ESC [ A take the cursor a row down
 * and back up, which changes nothing unless it is on the last row, where
 * the index scrolls the screen once. The cursor must not stay there: it is
 * the row the bar takes, and the text would be printed over the bar,
 * outside the region. Both keep the column, and an index is not a newline
 * the tty could turn into a carriage return as well.
 *
 * Erase below: ESC 7, ESC [ 0 m, ESC [ B, ESC [ G, ESC [ J, ESC 8. From the
 * first column of the next row everything to the end of the screen is
 * erased, without colors, and the cursor put back. On the last row ESC [ B
 * does not move, and the row erased is the cursor's own. In Apple's
 * Terminal an ESC [ J comes before the ESC [ B as well, which erases from
 * the cursor on: after a narrower window wrapped the old bar over two
 * rows, Terminal was seen to leave the cursor on the first of them (on a
 * row that had been empty), and the bar's text is right of it.
 *
 * In an xterm the cursor on the last row is on its text: first off the last
 * row, which takes the text up with it, then erase below. In Apple's
 * Terminal it is on the old bar: first erase, which takes the old bar
 * away, then off the last row, onto an empty one. There the index runs
 * with scrolling limited to the last two rows (ESC [ rows-1 ; rows r), so
 * that it drops the row above the last instead of pushing the top row into
 * the scrollback: a narrower window wraps the old bar over two rows, and
 * the first of them is that row. Nothing is lost by it: with the cursor's
 * own row gone from the screen, every row left is below it.
 *
 * What this can take from the screen besides the old bar is part of a line
 * being edited with the cursor moved back: the rows of it below the
 * cursor, and in Terminal what is right of the cursor too. The editor
 * draws them again at the next key. */
static void draw(bool region, bool resized) {
    outbuf o = { .n = 0 };
    const unsigned rows = (unsigned) statusbar.rows, cols = (unsigned) statusbar.cols;
    if (resized) {
        static const char off_last[] = "\033D\033[A", erase_below[] = "\0337\033[0m\033[B\033[G\033[J\0338",
                          erase_on[] = "\0337\033[0m\033[J\033[B\033[G\033[J\0338";
        puts_(&o, "\0337\033[r\0338");
        if (statusbar.bar_is_last) {
            puts_(&o, erase_on);
            puts_(&o, "\0337\033["); putu(&o, rows - 1); puts_(&o, ";"); putu(&o, rows); puts_(&o, "r\0338");
            puts_(&o, off_last);
        } else {
            puts_(&o, off_last);
            puts_(&o, erase_below);
        }
    }
    puts_(&o, "\0337");                                       /* save cursor and colors */
    if (region) { puts_(&o, "\033["); putu(&o, 1); puts_(&o, ";"); putu(&o, rows - 1); puts_(&o, "r"); }
    puts_(&o, "\033["); putu(&o, rows); puts_(&o, ";1H\033[0m\033[2K");
    const char *t = statusbar.text;
    size_t len = statusbar.len, width = statusbar.width;
    const size_t nlen = statusbar.note_len, nwidth = statusbar.note_width;
    if (nlen > 0 && nlen <= sizeof statusbar.note && nwidth < cols) {
        put(&o, statusbar.note, nlen);
        if (statusbar.compact_len <= sizeof statusbar.compact && nwidth + 2 + statusbar.compact_width < cols) {
            puts_(&o, "\033["); putu(&o, (unsigned) (cols - statusbar.compact_width)); puts_(&o, "G");
            put(&o, statusbar.compact, statusbar.compact_len);
        }
    } else {
        if (width >= cols) { t = statusbar.compact; len = statusbar.compact_len; width = statusbar.compact_width; }
        if (width < cols && len <= sizeof statusbar.text) {
            puts_(&o, "\033["); putu(&o, (unsigned) ((cols - width) / 2 + 1)); puts_(&o, "G");
            put(&o, t, len);
        }
    }
    puts_(&o, "\0338");                                       /* restore */
    write_all(o.b, o.n);
}

/* SIGWINCH: the window changed size. What is left of the old bar is erased,
 * the region set again for the new number of rows and the bar drawn on the
 * new last row. */
static void on_winch(int sig) {
    (void) sig;
    if (statusbar.on && read_size()) draw(true, true);
}

/* ------------------------------------------------------------------- API */

/* Takes the last row: installs the SIGWINCH handler, registers q4_bar_stop
 * to run at exit, sets the region and draws an empty bar. False while the
 * bar is on already. SIGINT is the caller's: the chat and the agent install
 * handlers that call q4_bar_stop. */
bool q4_bar_start(void) {
    if (statusbar.on || !isatty(STDOUT_FILENO) || !isatty(STDIN_FILENO)) return false;
    const char *term = getenv("TERM");
    if (term && strcmp(term, "dumb") == 0) return false;
    if (!read_size()) return false;
    const char *prog = getenv("TERM_PROGRAM");
    statusbar.bar_is_last = prog && strcmp(prog, "Apple_Terminal") == 0;
    fflush(stdout);
    /* if the cursor is on the last row, scroll once so it is above the bar */
    write_all("\n\033[1A", 5);
    statusbar.on = 1;
    struct sigaction sa;
    memset(&sa, 0, sizeof sa);
    sa.sa_handler = on_winch;
    sa.sa_flags = SA_RESTART;      /* the read(2) of the line editor must not fail */
    sigemptyset(&sa.sa_mask);
    sigaction(SIGWINCH, &sa, NULL);
    atexit(q4_bar_stop);
    draw(true, false);
    return true;
}

/* Builds "prefill X tok/s | decode Y tok/s | ctx used/max", each part in its
 * own color; a negative speed prints as "-". Also the compact form, the
 * figures alone, and the width of each without its escapes. Any thread may
 * call it: SIGWINCH is blocked in the calling thread while the texts change,
 * so its own handler cannot redraw them half written, and bar_mu orders it
 * against the other writers. */
void q4_bar_set(double prefill, double decode, uint32_t used, uint32_t max) {
    if (!statusbar.on) return;
    char p[32], d[32];
    if (prefill >= 0) snprintf(p, sizeof p, "%.1f", prefill); else strcpy(p, "-");
    if (decode >= 0) snprintf(d, sizeof d, "%.1f", decode); else strcpy(d, "-");

    sigset_t block, old;
    sigemptyset(&block);
    sigaddset(&block, SIGWINCH);
    pthread_sigmask(SIG_BLOCK, &block, &old);
    pthread_mutex_lock(&bar_mu);
    const int n = snprintf(statusbar.text, sizeof statusbar.text,
        Q4_BAR_PREFILL "prefill %s tok/s" Q4_BAR_SEP " | " Q4_BAR_DECODE "decode %s tok/s"
        Q4_BAR_SEP " | " Q4_BAR_CTX "ctx %u/%u\033[0m", p, d, used, max);
    statusbar.len = n > 0 ? (size_t) n : 0;
    char plain[BAR_MAX];
    statusbar.width = (size_t) snprintf(plain, sizeof plain, "prefill %s tok/s | decode %s tok/s | ctx %u/%u", p, d, used, max);
    const int c = snprintf(statusbar.compact, sizeof statusbar.compact,
        Q4_BAR_PREFILL "%s" Q4_BAR_SEP " | " Q4_BAR_DECODE "%s" Q4_BAR_SEP " | " Q4_BAR_CTX "%u/%u\033[0m",
        p, d, used, max);
    statusbar.compact_len = c > 0 ? (size_t) c : 0;
    statusbar.compact_width = (size_t) snprintf(plain, sizeof plain, "%s | %s | %u/%u", p, d, used, max);
    /* the text stdio still holds goes out first: the bar's bytes bypass it */
    fflush(stdout);
    draw(false, false);
    pthread_mutex_unlock(&bar_mu);
    pthread_sigmask(SIG_SETMASK, &old, NULL);
}

/* Columns a code point takes: 2 for the wide East Asian and emoji ranges. */
static unsigned cp_width(unsigned cp) {
    return (cp >= 0x1100 && cp <= 0x115f) || (cp >= 0x2e80 && cp <= 0xa4cf) || (cp >= 0xac00 && cp <= 0xd7a3) ||
           (cp >= 0xf900 && cp <= 0xfaff) || (cp >= 0xfe30 && cp <= 0xfe6f) || (cp >= 0xff00 && cp <= 0xff60) ||
           (cp >= 0x1f300 && cp <= 0x1faff) || (cp >= 0x20000 && cp <= 0x3fffd) ? 2 : 1;
}

/* The bytes of s (len of them) that fit in cols columns, on whole characters,
 * and in *width the columns they take. The lead byte gives a character's
 * length; a byte that leads no sequence counts as one character of one
 * column. */
static size_t clip(const char *s, size_t len, size_t cols, size_t *width) {
    const unsigned char *p = (const unsigned char *) s;
    size_t i = 0, used = 0;
    while (i < len) {
        size_t l = p[i] < 0x80 ? 1 : (p[i] >> 5) == 6 ? 2 : (p[i] >> 4) == 14 ? 3 : (p[i] >> 3) == 30 ? 4 : 1;
        if (i + l > len) break;                             /* a character cut short */
        const unsigned cp = l == 1 ? p[i] : l == 2 ? ((p[i] & 0x1fu) << 6) | (p[i + 1] & 0x3fu)
                          : l == 3 ? ((p[i] & 0x0fu) << 12) | ((p[i + 1] & 0x3fu) << 6) | (p[i + 2] & 0x3fu)
                          : ((p[i] & 0x07u) << 18) | ((p[i + 1] & 0x3fu) << 12) | ((p[i + 2] & 0x3fu) << 6) | (p[i + 3] & 0x3fu);
        const unsigned w = cp_width(cp);
        if (used + w > cols) break;
        used += w;
        i += l;
    }
    *width = used;
    return i;
}

/* The bytes of s that fit in cols columns: clip() without the width. */
size_t q4_term_clip(const char *s, size_t len, size_t cols) {
    size_t width;
    return clip(s, len, cols, &width);
}

/* The terminal's width in columns (80 when it cannot be asked). */
size_t q4_term_cols(void) {
    struct winsize ws;
    if (ioctl(STDOUT_FILENO, TIOCGWINSZ, &ws) != 0 || ws.ws_col < 10) return 80;
    return ws.ws_col;
}

/* Erases the screen and the scrollback and leaves the cursor at the top
 * left; written to stdout. ESC [ H and ESC [ 2 J home the cursor and erase
 * the screen, then ESC [ 3 J erases the scrollback: in this order, where
 * clear(1) sends the last first. Apple's Terminal moves an erased screen
 * into the scrollback, and what is left there comes back onto the screen
 * when the window is made taller (Terminal 2.15, macOS 26.5: after clear's
 * bytes, 14 of the old lines when 29 rows became 45). A status bar that is
 * on is drawn again: the scrolling region survives an erase, the bar's text
 * does not (the agent's /clear). */
void q4_term_clear(void) {
    fflush(stdout);
    fputs("\033[H\033[2J\033[3J", stdout);
    fflush(stdout);
    if (statusbar.on) draw(false, false);                   /* the bar's row was erased with the rest; its region stays */
}

/* A note at the left of the bar: label in full, then the end of text (as
 * much as fits, newlines shown as a mark) and a cursor. NULL label and text
 * remove the note. May be called from any thread.
 *
 * The text is decoded first, outside the lock, into tmp: one entry per
 * character, at[] its byte offset and w[] its columns. Then, under the
 * lock, the characters that fit after the label are taken from the end,
 * with an ellipsis in front when some are left out. The label's columns
 * are counted as clip() counts them; its bytes bound only the buffer. */
void q4_bar_note(const char *label, const char *text) {
    if (!statusbar.on) return;
    enum { MAX_CP = 1024 };
    static const char cut_mark[] = "\xe2\x80\xa6", nl_mark[] = "\xe2\x8f\x8e";   /* an ellipsis, a return sign */
    char tmp[4 * MAX_CP + 8];
    unsigned short at[MAX_CP + 1];
    unsigned char w[MAX_CP];
    int n = 0;
    size_t tn = 0;
    bool cut = false;
    if (text) {
        const size_t tl = strlen(text);
        const unsigned char *p = (const unsigned char *) text;
        if (tl > 2 * MAX_CP) {                              /* only the end can be shown anyway */
            p += tl - 2 * MAX_CP;
            while ((*p & 0xc0) == 0x80) p++;
            cut = true;
        }
        /* a newline becomes the return sign, a control character (C0, DEL,
         * C1: U+009B is a CSI to some terminals) or a broken sequence a
         * blank: nothing in the note moves the cursor */
        for (; *p; n++) {
            if (n == MAX_CP) {                              /* drop the oldest half and go on */
                const int half = MAX_CP / 2;
                const size_t off = at[half];
                memmove(tmp, tmp + off, tn - off);
                tn -= off;
                for (int i = half; i < MAX_CP; i++) { at[i - half] = (unsigned short) (at[i] - off); w[i - half] = w[i]; }
                n = half;
                cut = true;
            }
            size_t l = *p < 0x80 ? 1 : (*p >> 5) == 6 ? 2 : (*p >> 4) == 14 ? 3 : (*p >> 3) == 30 ? 4 : 0;
            for (size_t k = 1; k < l; k++) if ((p[k] & 0xc0) != 0x80) { l = 0; break; }
            at[n] = (unsigned short) tn;
            w[n] = 1;
            if (*p == '\n') {
                memcpy(tmp + tn, nl_mark, 3);
                tn += 3;
                p++;
            } else if (l == 0 || *p < 0x20 || *p == 0x7f || (l == 2 && *p == 0xc2 && p[1] < 0xa0)) {
                tmp[tn++] = ' ';                            /* a stray byte, a control character */
                p += l ? l : 1;
            } else {
                const unsigned cp = l == 1 ? *p : l == 2 ? ((p[0] & 0x1fu) << 6) | (p[1] & 0x3fu)
                                  : l == 3 ? ((p[0] & 0x0fu) << 12) | ((p[1] & 0x3fu) << 6) | (p[2] & 0x3fu)
                                  : ((p[0] & 0x07u) << 18) | ((p[1] & 0x3fu) << 12) | ((p[2] & 0x3fu) << 6) | (p[3] & 0x3fu);
                w[n] = (unsigned char) cp_width(cp);
                memcpy(tmp + tn, p, l);
                tn += l;
                p += l;
            }
        }
    }
    at[n] = (unsigned short) tn;

    sigset_t block, old;
    sigemptyset(&block);
    sigaddset(&block, SIGWINCH);
    pthread_sigmask(SIG_BLOCK, &block, &old);
    pthread_mutex_lock(&bar_mu);
    const size_t cols = (size_t) statusbar.cols, ll = label ? strlen(label) : 0;
    size_t lw = 0;                                                /* the label's columns */
    if (label) clip(label, ll, SIZE_MAX, &lw);
    statusbar.note_len = 0;                                       /* nothing shown while it is rewritten */
    if ((ll > 0 || n > 0) && cols > lw + 6 && ll < BAR_MAX / 2) {
        size_t room = cols - lw - 3, width = 0;             /* a cursor and a free column at the end */
        int first = n;
        while (first > 0 && width + w[first - 1] <= room) width += w[--first];
        if (first > 0 || cut) {                             /* make room for the mark that says so */
            while (first < n && width + 1 > room) width -= w[first++];
            cut = true;
        }
        size_t len = 0;
        char *o = statusbar.note;
        len += (size_t) snprintf(o + len, sizeof statusbar.note - len, "\033[90m%s\033[0m", label ? label : "");
        if (cut) { memcpy(o + len, cut_mark, 3); len += 3; }
        size_t bytes = tn - at[first];
        /* more bytes than the note holds, possible in a window of some 250
         * columns or more showing multibyte text: the label alone */
        if (bytes > sizeof statusbar.note - len - 32) bytes = 0;
        memcpy(o + len, tmp + at[first], bytes);
        len += bytes;
        len += (size_t) snprintf(o + len, sizeof statusbar.note - len, "\033[7m \033[0m");
        statusbar.note_width = lw + (cut ? 1 : 0) + (bytes ? width : 0) + 1;
        statusbar.note_len = len;
    }
    fflush(stdout);
    draw(false, false);
    pthread_mutex_unlock(&bar_mu);
    pthread_sigmask(SIG_SETMASK, &old, NULL);
}

/* Gives the row back: full-screen scrolling, the bar erased. Signal-safe.
 * ESC [ r without numbers is DECSTBM's default, the whole screen; the
 * cursor is saved and restored around it as in draw(). `on` drops first, so
 * a SIGWINCH from here on draws nothing. The SIGWINCH handler stays. */
void q4_bar_stop(void) {
    if (!statusbar.on) return;
    statusbar.on = 0;
    outbuf o = { .n = 0 };
    puts_(&o, "\0337\033[r\033[");
    putu(&o, (unsigned) statusbar.rows);
    puts_(&o, ";1H\033[0m\033[2K\0338");
    write_all(o.b, o.n);
}

/* ------------------------------------------------------------------ menu */

/* One key of a menu of n items in which item cur is marked; key holds the
 * bytes the terminal sent for it. Returns the item marked after the key, or
 * -1 when the key leaves the menu without a choice (Esc alone, q, Ctrl-C,
 * Ctrl-D). *done is set when the key takes the marked item (Enter). The
 * arrows, k and j, Ctrl-P and Ctrl-N and Tab move, around the ends; a digit
 * marks that item. */
int q4_menu_key(int n, int cur, const unsigned char *key, size_t len, bool *done) {
    *done = false;
    if (len == 0 || n <= 0) return -1;
    if (key[0] == '\r' || key[0] == '\n') { *done = true; return cur; }
    if (key[0] == 0x03 || key[0] == 0x04 || key[0] == 'q' || (key[0] == 0x1b && len == 1)) return -1;
    int move = 0;
    if (key[0] == 0x1b) {                                   /* ESC [ A, ESC O A, ESC [ 1 ; 2 A: the last byte says which */
        if (len >= 3 && (key[1] == '[' || key[1] == 'O')) move = key[len - 1] == 'A' ? -1 : key[len - 1] == 'B' ? 1 : 0;
    } else if (key[0] == 'k' || key[0] == 0x10) {
        move = -1;
    } else if (key[0] == 'j' || key[0] == 0x0e || key[0] == '\t') {
        move = 1;
    } else if (key[0] >= '1' && key[0] <= '9') {
        return key[0] - '1' < n ? key[0] - '1' : cur;
    }
    return (cur + move + n) % n;
}

/* The bytes of one key. An escape sequence arrives at once, so what follows
 * an ESC within 50 ms belongs to it; an ESC alone is the Esc key. The end
 * of the input reads as Ctrl-D. Blocks for the first byte; returns the
 * number of bytes in key (at most cap). */
static size_t read_key(unsigned char *key, size_t cap) {
    ssize_t r;
    do r = read(STDIN_FILENO, key, 1); while (r < 0 && errno == EINTR);
    if (r <= 0) { key[0] = 0x04; return 1; }
    size_t n = 1;
    while (key[0] == 0x1b && n < cap) {
        struct pollfd p = { .fd = STDIN_FILENO, .events = POLLIN };
        if (poll(&p, 1, 50) <= 0 || read(STDIN_FILENO, key + n, 1) != 1) break;
        n++;
        if (n == 2 && key[1] != '[' && key[1] != 'O') break;            /* Alt and a key */
        if (n >= 3 && key[n - 1] >= 0x40 && key[n - 1] <= 0x7e) break;  /* the sequence's last byte */
    }
    return n;
}

bool q4_term_menu_possible(void) {
    const char *term = getenv("TERM");
    return isatty(STDIN_FILENO) && isatty(STDOUT_FILENO) && !(term && strcmp(term, "dumb") == 0);
}

/* A menu on the terminal: the title, then the items one per line (notes[i],
 * when not NULL, is shown gray beside item i) with item `current` marked.
 * The keys are those of q4_menu_key. The menu is erased when it is left.
 * Returns the item taken, or -1 when none was or when there is no terminal
 * to show a menu on (or one too small for it). The caller must hold the
 * keyboard: the agent stops its reader first (q4_input_off). Ctrl-C is a key
 * here, not a signal. */
int q4_term_menu(const char *title, const char *const *items, const char *const *notes, int n, int current) {
    enum { LINE = 256 };
    struct termios old;
    struct winsize ws;
    /* at most 9 items: a digit key marks each */
    if (n <= 0 || n > 9 || !q4_term_menu_possible()) return -1;
    if (tcgetattr(STDIN_FILENO, &old) != 0 || ioctl(STDOUT_FILENO, TIOCGWINSZ, &ws) != 0) return -1;
    size_t w_item = 0, w_note = 0;
    for (int i = 0; i < n; i++) {
        if (strlen(items[i]) > w_item) w_item = strlen(items[i]);
        if (notes && notes[i] && strlen(notes[i]) > w_note) w_note = strlen(notes[i]);
    }
    /* the lines must not wrap, and the menu must fit above the status bar */
    if (ws.ws_row < n + 3 || ws.ws_col < 4 + w_item + 1 || strlen(title) >= ws.ws_col || strlen(title) > LINE ||
        4 + w_item + 2 + w_note + 16 > LINE) return -1;
    const bool with_notes = w_note > 0 && ws.ws_col > 4 + w_item + 2 + w_note;
    const bool color = !getenv("NO_COLOR");

    /* Raw input: each byte as it is typed (ICANON off, VMIN 1, VTIME 0),
     * no echo, Ctrl-C and Ctrl-Z as bytes rather than signals (ISIG), Ctrl-V
     * and Ctrl-O as bytes (IEXTEN), Ctrl-S and Ctrl-Q as bytes rather than
     * flow control (IXON). What stdio holds goes out before the menu's
     * write(2)s. */
    struct termios raw = old;
    raw.c_lflag &= ~(tcflag_t) (ICANON | ECHO | ISIG | IEXTEN);
    raw.c_iflag &= ~(tcflag_t) IXON;
    raw.c_cc[VMIN] = 1;
    raw.c_cc[VTIME] = 0;
    fflush(stdout);
    fflush(stderr);
    if (tcsetattr(STDIN_FILENO, TCSANOW, &raw) != 0) return -1;

    char line[LINE + 64];
    int len = snprintf(line, sizeof line, "\r\033[2K%s%s%s\n", color ? "\033[90m" : "", title, color ? "\033[0m" : "");
    write_all(line, (size_t) len);
    int cur = current >= 0 && current < n ? current : 0;
    bool done = false;
    /* the items, a key, then the cursor back up over them (ESC [ n A) to
     * draw them again in place with the new mark */
    for (;;) {
        for (int i = 0; i < n; i++) {
            const char *note = with_notes && notes[i] ? notes[i] : "";
            len = snprintf(line, sizeof line, "\r\033[2K%s%s %-*s%s  %s%s%s\n", i == cur ? (color ? "\033[1m" : "") : "",
                           i == cur ? "  >" : "   ", (int) w_item, items[i], color ? "\033[0m" : "",
                           color ? "\033[90m" : "", note, color ? "\033[0m" : "");
            write_all(line, (size_t) len);
        }
        unsigned char key[16];
        const size_t nk = read_key(key, sizeof key);
        const int next = q4_menu_key(n, cur, key, nk, &done);
        if (done || next < 0) { if (next < 0) cur = -1; break; }
        cur = next;
        len = snprintf(line, sizeof line, "\033[%dA", n);
        write_all(line, (size_t) len);
    }
    /* erase the title and the items, line by line (an erase to the end of the screen would take the status bar) */
    len = snprintf(line, sizeof line, "\033[%dA", n + 1);
    write_all(line, (size_t) len);
    for (int i = 0; i <= n; i++) write_all("\r\033[2K\n", 6);
    len = snprintf(line, sizeof line, "\033[%dA\r", n + 1);
    write_all(line, (size_t) len);
    tcsetattr(STDIN_FILENO, TCSANOW, &old);
    return cur;
}

/* ============================================================================
 * Images named in a chat line
 * ============================================================================
 *
 * The chat attaches an image when its path is in the line: typed, pasted or
 * dropped on the terminal (macOS terminals insert a dropped file as its path,
 * with a backslash before each space). A word is a path when it names a
 * readable file with an image extension; q4_attach_split() replaces those
 * words with Q4_MEDIA_MARKER, and q4_attach_fold() is the linenoise fold
 * callback that shows a pasted path as "[Image #N]". q4_attach_display()
 * does the same for a whole line shown outside the line editor, and
 * q4_attach_paste() turns the clipboard's image into such a path (Ctrl-V). */

/* True when the file name ends in the extension (any case) of a format the
 * decoder reads. Keep the list in step with the formats of
 * q4_vision_encode_file (stb_image). A dot in a directory name is no
 * extension. */
static bool has_image_ext(const char *p) {
    static const char *ext[] = { "jpg", "jpeg", "png", "bmp", "gif", "tga", "psd", "hdr", "pic", "pnm", "ppm", "pgm", NULL };
    const char *dot = strrchr(p, '.');
    if (!dot || strchr(dot, '/')) return false;
    for (int i = 0; ext[i]; i++) if (strcasecmp(dot + 1, ext[i]) == 0) return true;
    return false;
}

static int hexval(char c) { return isdigit((unsigned char) c) ? c - '0' : (tolower((unsigned char) c) - 'a' + 10); }

/* One word of a line: a quoted string ('...' or "..."), or a run of
 * non-blank characters in which a backslash escapes the next one (macOS
 * terminals insert a dropped file as /path/My\ Photo.png). [*start, *end)
 * is its range; out gets its text without quotes and escapes, a file:// URL
 * decoded and a leading ~/ expanded. False at the end of the line. A word
 * longer than out (cap bytes) is cut, and a ~/ that would not fit stays. */
static bool next_word(const char *s, size_t len, size_t *pos, size_t *start, size_t *end, char *out, size_t cap) {
    size_t i = *pos, o = 0;
    while (i < len && isspace((unsigned char) s[i])) i++;
    if (i >= len) return false;
    *start = i;
    if (s[i] == '\'' || s[i] == '"') {
        const char q = s[i++];
        for (; i < len && s[i] != q; i++) {
            if (q == '"' && s[i] == '\\' && i + 1 < len) i++;
            if (o + 1 < cap) out[o++] = s[i];
        }
        if (i < len) i++;
    } else {
        for (; i < len && !isspace((unsigned char) s[i]); i++) {
            if (s[i] == '\\' && i + 1 < len) i++;
            if (o + 1 < cap) out[o++] = s[i];
        }
    }
    out[o] = '\0';
    *end = *pos = i;
    if (strncmp(out, "file://", 7) == 0) {
        const char *r = out + 7;
        /* file://localhost/p is file:///p; %XX is the byte XX */
        if (strncmp(r, "localhost/", 10) == 0) r += 9;
        char *w = out;
        while (*r) {
            if (r[0] == '%' && isxdigit((unsigned char) r[1]) && isxdigit((unsigned char) r[2])) {
                *w++ = (char) (hexval(r[1]) * 16 + hexval(r[2]));
                r += 3;
            } else {
                *w++ = *r++;
            }
        }
        *w = '\0';
    }
    const char *home = getenv("HOME");
    if (out[0] == '~' && out[1] == '/' && home && strlen(home) + strlen(out) < cap) {
        memmove(out + strlen(home), out + 1, strlen(out));
        memcpy(out, home, strlen(home));
    }
    return true;
}

static bool is_image_file(const char *path) {
    return has_image_ext(path) && access(path, R_OK) == 0;
}

/* The image files named in a chat line, in order (at most max). text gets
 * the line with each replaced by Q4_MEDIA_MARKER and the text pieces between
 * them trimmed. Returns the number of images. The paths and the text are
 * the caller's to free; once max images are found, the rest of the line is
 * text, paths included. A word that names no readable image stays text. */
int q4_attach_split(const char *line, char **paths, int max, char **text) {
    const size_t len = strlen(line), mlen = strlen(Q4_MEDIA_MARKER);
    char *t = malloc(len + 1 + (size_t) max * mlen);
    if (!t) q4_die("out of memory");
    size_t tn = 0, pos = 0, a, b, cur = 0;
    int n = 0;
    char word[PATH_MAX];
    for (;;) {
        const bool more = n < max && next_word(line, len, &pos, &a, &b, word, sizeof word);
        if (more && !is_image_file(word)) continue;
        /* the text before this image (or the rest of the line), trimmed */
        size_t x = cur, y = more ? a : len;
        while (x < y && isspace((unsigned char) line[x])) x++;
        while (y > x && isspace((unsigned char) line[y - 1])) y--;
        memcpy(t + tn, line + x, y - x);
        tn += y - x;
        if (!more) break;
        memcpy(t + tn, Q4_MEDIA_MARKER, mlen);
        tn += mlen;
        paths[n++] = strdup(word);
        cur = b;
    }
    t[tn] = '\0';
    *text = t;
    return n;
}

/* linenoise fold callback: a paste made only of image paths is folded, and a
 * fold over image paths reads "[Image #N]" ("[Image #1] [Image #2]", or
 * "[Images #N-#M]" when there are many), N counting the images earlier in
 * the line.
 *
 * linenoise calls it in two ways. With display NULL, buf is the paste and
 * the answer is whether to fold it (every word an image file). Otherwise buf
 * is the whole line and [start, end) a folded range: the words are read from
 * the line's start, so that the images before the fold are counted, and the
 * label goes into display (size bytes); its length is returned, 0 for
 * linenoise's own label. */
size_t q4_attach_fold(const char *buf, size_t len, size_t start, size_t end, char *display, size_t size) {
    char word[PATH_MAX];
    size_t pos = 0, a, b;
    if (!display) {
        int n = 0;
        while (next_word(buf, len, &pos, &a, &b, word, sizeof word)) {
            if (!is_image_file(word)) return 0;
            n++;
        }
        return n > 0;
    }
    /* a fold with other text in it keeps linenoise's "[... N pasted ...]" */
    int before = 0, inside = 0;
    while (next_word(buf, end, &pos, &a, &b, word, sizeof word)) {
        const bool image = is_image_file(word);
        if (a < start) { before += image; continue; }   /* earlier in the line, or cut by the fold's start */
        if (!image) return 0;
        inside++;
    }
    if (inside == 0) return 0;
    /* up to 4 images a label each, more in one range; the range too when
     * the labels do not fit in display */
    size_t n = 0;
    for (int i = 0; i < inside && inside <= 4; i++) {
        const int w = snprintf(display + n, size - n, "%s[Image #%d]", i ? " " : "", before + i + 1);
        if (w < 0 || (size_t) w >= size - n) { n = 0; break; }
        n += (size_t) w;
    }
    if (n == 0) {
        const int w = snprintf(display, size, "[Images #%d-#%d]", before + 1, before + inside);
        n = w > 0 && (size_t) w < size ? (size_t) w : 0;
    }
    /* the blank the fold ends with stays visible: two folds, or a fold and the text typed after it, do not touch */
    if (n > 0 && n + 1 < size && end > start && end <= len && isspace((unsigned char) buf[end - 1])) {
        display[n++] = ' ';
        display[n] = '\0';
    }
    return n;
}

/* The line as it is shown outside the line editor (the agent's status bar
 * and its transcript): each image path replaced by "[Image #N]". Owned by
 * the caller. */
char *q4_attach_display(const char *line) {
    const size_t len = strlen(line);
    size_t dots = 0;                                    /* every image path has one, and grows by less than 16 bytes */
    for (size_t i = 0; i < len; i++) dots += line[i] == '.';
    char *out = malloc(len + 16 * dots + 1);
    if (!out) q4_die("out of memory");
    size_t o = 0, pos = 0, a, b, cur = 0;
    int n = 0;
    char word[PATH_MAX];
    while (next_word(line, len, &pos, &a, &b, word, sizeof word)) {
        if (!is_image_file(word)) continue;
        memcpy(out + o, line + cur, a - cur);
        o += a - cur;
        /* the number taken modulo 10000 keeps the label within 16 bytes */
        o += (size_t) snprintf(out + o, 16, "[Image #%d]", ++n % 10000);
        cur = b;
    }
    memcpy(out + o, line + cur, len - cur);
    out[o + len - cur] = '\0';
    return out;
}

/* The file name: what follows the last '/' (all of path when it has none). */
static const char *base_name(const char *path) {
    const char *b = strrchr(path, '/');
    return b ? b + 1 : path;
}

/* Appends path to out as a word of the line: a backslash before the
 * characters next_word() would stop at, and a blank after it, so that what
 * is typed next is not taken for part of the name. out is written from
 * offset o, with no terminator, and must have room for 2 * strlen(path) + 1
 * bytes more; returns the new offset. */
static size_t put_path(char *out, size_t o, const char *path) {
    for (const char *c = path; *c; c++) {
        if (isspace((unsigned char) *c) || *c == '\\' || *c == '\'' || *c == '"') out[o++] = '\\';
        out[o++] = *c;
    }
    out[o++] = ' ';
    return o;
}

/* The clipboard's image as text for the line: the path of each image file
 * copied there, or of the file its picture was saved to (also when the
 * copied file is an image the decoder does not read). NULL when the
 * clipboard holds no image. Owned by the caller.
 *
 * q4_clipboard_files() gives the copied files, or the saved picture when no
 * file was copied. Only when there were files but none of them is an image
 * the decoder reads is the picture asked for on its own: the Finder puts
 * one beside a copied HEIC, WebP or AVIF file. */
char *q4_attach_paste(void) {
    char *files = q4_clipboard_files();
    if (!files) return NULL;
    char *out = malloc(2 * strlen(files) + 2);
    if (!out) q4_die("out of memory");
    size_t o = 0;
    for (char *p = files; *p;) {
        char *e = strchr(p, '\n');
        if (e) *e = '\0';
        if (is_image_file(p)) o = put_path(out, o, p);
        if (!e) break;
        p = e + 1;
    }
    free(files);
    if (o == 0) {                                       /* files, none of them an image we read: their picture, if any */
        char *pic = q4_clipboard_picture();
        if (pic && !strchr(pic, '\n') && is_image_file(pic)) {
            char *grown = realloc(out, 2 * strlen(pic) + 2);
            if (!grown) q4_die("out of memory");
            out = grown;
            o = put_path(out, 0, pic);
        }
        free(pic);
    }
    out[o] = '\0';
    if (o == 0) { free(out); return NULL; }
    return out;
}

/* linenoise paste callback, and the same question for a paste taken while
 * the agent works. With pasted == NULL (Ctrl-V, an empty paste): the
 * clipboard's image. With a paste: when each of its lines is the bare name
 * of an image file, not a file here, and a file with that name is copied on
 * the clipboard, the paths of those files. A terminal may paste the name
 * alone for a file copied in the Finder, and the name alone names nothing. */
char *q4_attach_pasted(const char *pasted, size_t len) {
    if (!pasted) return q4_attach_paste();
    /* the paste's lines, escapes removed: each must be a bare name (no '/')
     * with an image extension that names no file in the current directory */
    if (len == 0 || len >= PATH_MAX || memchr(pasted, '/', len)) return NULL;
    char text[PATH_MAX], *names[16];
    int n = 0;
    size_t t = 0;
    for (size_t i = 0; i < len; i++) if (!(pasted[i] == '\\' && i + 1 < len)) text[t++] = pasted[i];   /* "my\ photo.jpg" */
    text[t] = '\0';
    for (char *p = text; *p;) {
        char *e = p + strcspn(p, "\r\n");
        const bool last = *e == '\0';
        *e = '\0';
        while (isspace((unsigned char) *p)) p++;
        for (char *r = p + strlen(p); r > p && isspace((unsigned char) r[-1]);) *--r = '\0';
        if (*p) {
            if (n == 16 || !has_image_ext(p) || access(p, F_OK) == 0) return NULL;
            names[n++] = p;
        }
        if (last) break;
        p = e + 1;
    }
    if (n == 0) return NULL;
    /* each name must be the file name of an image file on the clipboard;
     * one that is not keeps the whole paste as it was */
    char *files = q4_clipboard_files();
    if (!files) return NULL;
    /* a name may come more than once, and each adds a path: room for n of
     * them, each at most all of files with escapes and a blank */
    char *out = malloc((size_t) n * (2 * strlen(files) + 1) + 1);
    if (!out) q4_die("out of memory");
    size_t o = 0;
    int found = 0;
    for (int k = 0; k < n; k++) {
        for (char *p = files; p && *p;) {
            char *e = strchr(p, '\n');
            const size_t pl = e ? (size_t) (e - p) : strlen(p);
            char path[PATH_MAX];
            if (pl < sizeof path) {
                memcpy(path, p, pl);
                path[pl] = '\0';
                if (strcmp(base_name(path), names[k]) == 0 && is_image_file(path)) { o = put_path(out, o, path); found++; break; }
            }
            p = e ? e + 1 : NULL;
        }
    }
    free(files);
    out[o] = '\0';
    if (found != n) { free(out); return NULL; }
    return out;
}

/* ============================================================================
 * The clipboard's image, for Ctrl-V in the line
 * ============================================================================
 *
 * A terminal pastes text. When a picture was copied (from a browser, a chat
 * program, a screenshot) Cmd-V sends nothing, and when a file was copied in
 * the Finder some terminals paste its name without the directory. So Ctrl-V
 * asks the system: the files on the clipboard, or else its picture, which is
 * saved to a temporary file (PNG; JPEG data is kept as it is). The line then
 * names that file like any other image (above). The Finder puts a
 * picture of a copied image file on the clipboard too, which serves for the
 * formats the decoder does not read (HEIC, WebP, AVIF).
 *
 * macOS only. The pasteboard is read by osascript (JavaScript for
 * Automation with the AppKit bridge), which every macOS has: the engine has
 * no Objective-C in it. Q4_PASTEBOARD names another pasteboard than the
 * general one; the tests use it so that they never touch the clipboard. */

#ifdef __APPLE__

extern char **environ;

/* The JavaScript run by osascript. Its arguments: argv[0] the path, without
 * extension, to save a picture at; argv[1] a pasteboard's name ("" for the
 * general one); argv[2] "files" or "picture". It prints the files' paths,
 * one per line, unless asked for the picture; else the path of the saved
 * picture, or nothing. The picture is the pasteboard's PNG, else its JPEG
 * (saved as .jpg), else its TIFF converted to PNG. */
static const char script[] =
    "ObjC.import('AppKit');\n"
    "function run(argv) {\n"
    "  var pb = argv[1] ? $.NSPasteboard.pasteboardWithName(argv[1]) : $.NSPasteboard.generalPasteboard;\n"
    "  var items = pb.pasteboardItems, paths = [];\n"
    "  for (var i = 0; !items.isNil() && i < items.count; i++) {\n"
    "    var s = items.objectAtIndex(i).stringForType('public.file-url');\n"
    "    if (s.isNil()) continue;\n"
    "    var u = $.NSURL.URLWithString(s);\n"
    "    if (u.isNil()) continue;\n"
    "    var f = u.filePathURL;\n"                          /* the Finder copies a file reference: file:///.file/id=... */
    "    if (!f.isNil()) u = f;\n"
    "    if (!u.path.isNil()) paths.push(ObjC.unwrap(u.path));\n"
    "  }\n"
    "  if (paths.length && argv[2] != 'picture') return paths.join('\\n');\n"
    "  var out = argv[0] + '.png', d = pb.dataForType('public.png');\n"
    "  if (d.isNil()) {\n"
    "    var j = pb.dataForType('public.jpeg');\n"
    "    if (!j.isNil()) { d = j; out = argv[0] + '.jpg'; }\n"
    "  }\n"
    "  if (d.isNil()) {\n"
    "    var t = pb.dataForType('public.tiff');\n"
    "    if (!t.isNil()) {\n"
    "      var r = $.NSBitmapImageRep.imageRepWithData(t);\n"
    "      if (!r.isNil()) d = r.representationUsingTypeProperties($.NSBitmapImageFileTypePNG, $.NSDictionary.dictionary);\n"
    "    }\n"
    "  }\n"
    "  if (d.isNil()) return '';\n"
    "  return d.writeToFileAtomically(out, true) ? out : '';\n"
    "}\n";

/* The pictures saved for the line are removed when the process ends through
 * exit() (an atexit handler: not after a fatal signal or _exit). Those past
 * the first 64 stay in the temporary directory. */
enum { MAX_SAVED = 64 };
static char *saved[MAX_SAVED];
static int n_saved;
static void remove_saved(void) {
    for (int i = 0; i < n_saved; i++) unlink(saved[i]);
}

/* Runs the script and returns what it printed, the trailing newlines cut,
 * owned by the caller. NULL when osascript cannot be started, fails, prints
 * nothing, or is still running after about 6 s (it is then killed). With
 * picture the files are not asked for. A picture's file is recorded for
 * removal at exit. Blocks the calling thread meanwhile. */
static char *clipboard(bool picture) {
    /* where a picture goes: TMPDIR/q4-clip-PID-N, unique in this process,
     * the script adding .png or .jpg */
    static int serial;
    const char *tmp = getenv("TMPDIR");
    char base[PATH_MAX];
    const int bl = snprintf(base, sizeof base, "%s/q4-clip-%ld-%d", tmp && *tmp ? tmp : "/tmp", (long) getpid(), ++serial);
    if (bl < 0 || (size_t) bl >= sizeof base - 8) return NULL;
    const char *name = getenv("Q4_PASTEBOARD");

    /* osascript with stdin and stderr on /dev/null and stdout on a pipe; a
     * process group of its own keeps the terminal's Ctrl-C away from it, and
     * an empty signal mask keeps it from inheriting the caller's blocked
     * signals */
    int fd[2];
    if (pipe(fd) != 0) return NULL;
    posix_spawn_file_actions_t fa;
    posix_spawn_file_actions_init(&fa);
    posix_spawn_file_actions_addopen(&fa, STDIN_FILENO, "/dev/null", O_RDONLY, 0);
    posix_spawn_file_actions_adddup2(&fa, fd[1], STDOUT_FILENO);
    posix_spawn_file_actions_addopen(&fa, STDERR_FILENO, "/dev/null", O_WRONLY, 0);
    posix_spawn_file_actions_addclose(&fa, fd[0]);
    posix_spawn_file_actions_addclose(&fa, fd[1]);
    posix_spawnattr_t at;                                   /* its own signal mask and group: Ctrl-C is the caller's */
    posix_spawnattr_init(&at);
    sigset_t none;
    sigemptyset(&none);
    posix_spawnattr_setsigmask(&at, &none);
    posix_spawnattr_setpgroup(&at, 0);
    posix_spawnattr_setflags(&at, POSIX_SPAWN_SETSIGMASK | POSIX_SPAWN_SETPGROUP);
    char *argv[] = { "osascript", "-l", "JavaScript", "-e", (char *) script, base, (char *) (name ? name : ""),
                     picture ? "picture" : "files", NULL };
    pid_t pid;
    const int rc = posix_spawn(&pid, "/usr/bin/osascript", &fa, &at, argv, environ);
    posix_spawn_file_actions_destroy(&fa);
    posix_spawnattr_destroy(&at);
    close(fd[1]);
    if (rc != 0) { close(fd[0]); return NULL; }

    /* its output up to the end of the pipe, polled every 200 ms so that the
     * deadline is checked while it prints nothing; then its exit status */
    char *out = NULL;
    size_t n = 0, cap = 0;
    const time_t until = time(NULL) + 6;                    /* a few tenths of a second, normally */
    for (;;) {
        struct pollfd p = { .fd = fd[0], .events = POLLIN };
        const int pr = poll(&p, 1, 200);
        if (pr < 0 && errno != EINTR) break;
        if (pr <= 0) {
            if (time(NULL) > until) { kill(pid, SIGKILL); break; }
            continue;
        }
        if (n + 4096 + 1 > cap) {
            cap = cap ? 2 * cap : 8192;
            char *nb = realloc(out, cap);
            if (!nb) q4_die("out of memory");
            out = nb;
        }
        const ssize_t r = read(fd[0], out + n, 4096);
        if (r < 0 && errno == EINTR) continue;
        if (r <= 0) break;
        n += (size_t) r;
    }
    close(fd[0]);
    int status;
    while (waitpid(pid, &status, 0) < 0 && errno == EINTR) {}
    while (n > 0 && (out[n - 1] == '\n' || out[n - 1] == '\r')) n--;
    if (n == 0 || !WIFEXITED(status) || WEXITSTATUS(status) != 0) { free(out); return NULL; }
    out[n] = '\0';

    if (strncmp(out, base, (size_t) bl) == 0 && !strchr(out, '\n')) {   /* the picture was saved: ours to remove */
        if (n_saved == 0) atexit(remove_saved);
        if (n_saved < MAX_SAVED && (saved[n_saved] = strdup(out)) != NULL) n_saved++;
    }
    return out;
}

char *q4_clipboard_files(void) { return clipboard(false); }
char *q4_clipboard_picture(void) { return clipboard(true); }

#else

char *q4_clipboard_files(void) { return NULL; }
char *q4_clipboard_picture(void) { return NULL; }

#endif

/* ============================================================================
 * The command line
 * ============================================================================
 *
 * Completion, the chat loop, the agent's entry, the logit and token dumps
 * tools/compare.sh reads, the benchmark and perplexity. Left out with
 * Q4_NO_MAIN (see the top of the file). */

/* Il prefisso della chat matematica espone solo lo schema del risolutore
 * e non carica le istruzioni della cartella di lavoro. */
void q4_quaerens_prefix(const q4_vocab *v, q4_effort effort, q4_tokens *p) {
    q4_tools t = { .quaerens_only = true };
    char *schema = q4_tools_schema(false, false, true, false, false, &t);
    char *sys = q4_agent_system_prompt(&t, false, NULL);
    q4_chat_tools_header(v, effort, schema, p);
    q4_chat_begin(v, "system", p);
    q4_chat_text(v, sys, p);
    q4_chat_end(v, p);
    free(schema);
    free(sys);
}

#ifndef Q4_NO_MAIN

#define MAX_IMAGES 16

/* The command line's options. A new option needs a field here, its default
 * and its branch in parse(), and its line in usage(); an agent's option
 * goes on into q4_agent_params in main() and into the table of options in
 * docs/AGENT.md. Not obvious from the names: n_keep is --n-prompt;
 * ple_warm is -1 auto, 0 off, 1 on; ppl_chunks 0 means all of them; the
 * *_set flags say that the option was given: the chat's and the agent's
 * own defaults (in parse(), and for -n in chat_repl() and main()) apply
 * only to the options that were not. */
typedef struct {
    const char *model, *ple, *prompt, *prompt_file, *system, *dump_logits, *dump_steps, *prompt_cache, *ppl_file, *ppl_dump;
    const char *mmproj, *dump_image_embd, *images[MAX_IMAGES];
    const char *cwd, *trace;
    int   n_images;
    int   n_predict, n_threads, bench_pp, bench_tg, bench_reps, n_keep, ppl_ctx, ppl_chunks, ple_warm, ple_readers;
    uint32_t n_ctx, n_batch;
    bool  chat, cpu, verbose, dump_tokens, bench, force_qsa, force_dense, no_display_prompt, no_ahead, mtp, copy;
    bool  temp_set, top_p_set, presence_set, n_predict_set, ctx_set;
    bool  agent, quaerens_only, yes, no_web, chrome_attach, resume;
    int   max_steps;
    q4_effort effort;
    q4_sampler_params sp;
} opts;

/* Prints the options to stderr and exits with status 2. Every option of
 * parse() has its line here. */
static void usage(const char *argv0) {
    fprintf(stderr,
        "usage: %s -m MODEL-00001-of-0000N.gguf [options]\n"
        "  -p TEXT            prompt (raw completion; with --chat, one chat turn)\n"
        "  -f FILE            read the prompt from FILE\n"
        "  -n N               tokens to generate (default 512; interactive chat: until the reply ends)\n"
        "  --chat             chat template; interactive when no prompt is given\n"
        "  --system TEXT      system message for --chat\n"
        "  --agent            coding agent: the model works in a directory with tools (files,\n"
        "                     shell, web); interactive, or one task with -p / -f\n"
        "  --quaerens         offline conversation with Quaerens as the only tool\n"
        "  --cwd DIR          the agent's working directory (default: the current one); its\n"
        "                     AGENTS.md, if any, is part of the agent's instructions\n"
        "  --yes              the agent runs shell commands and starts its browser without asking\n"
        "  --no-web           the agent has no web tools\n"
        "  --chrome-attach    the agent browses in your running Chrome (remote debugging on,\n"
        "                     logged-in sessions included) instead of a Chrome of its own\n"
        "  --resume           the agent continues the last saved conversation of the directory\n"
        "                     (in the agent, /resume lists them)\n"
        "  --max-steps N      replies per agent task (default: no limit)\n"
        "  --trace FILE       write the agent's conversation, as the model sees it, to FILE\n"
        "  --effort E         reasoning effort: off, low, high (default), xhigh\n"
        "                     (in the chat and the agent, /effort changes it: a menu with the arrow keys)\n"
        "  --temp T --top-k K --top-p P --min-p P --presence X --seed S\n"
        "  --ctx N            context length (default 16384; agent: 131072)\n"
        "  --batch N          prefill chunk (default 512)\n"
        "  --ple FILE         n-gram table shard (default: found next to MODEL)\n"
        "  --image FILE       an image for the prompt (repeatable); each <__media__> in the\n"
        "                     prompt marks where one goes, else they precede the text\n"
        "  --mmproj FILE      vision projector (default: mmproj*.gguf next to MODEL, in its\n"
        "                     parent directory, or one made for MODEL in a directory beside\n"
        "                     MODEL's; loaded at the first image)\n"
        "  --dump-image-embd F write the first image's embeddings (float32) and exit\n"
        "  --ple-warm W       read the n-gram table into the page cache in the background:\n"
        "                     auto (default: when it fits in memory), on, off\n"
        "  --ple-readers N    threads gathering n-gram rows (default 16, 1 = serial)\n"
        "  --cpu              do not use the GPU\n"
        "  -t N               CPU threads\n"
        "  --dump-logits FILE write the last-token logits (float32) and exit\n"
        "  --dump-steps FILE  write the logits of every decode step (float32, a row for each\n"
        "                     generated token after the first) (validation)\n"
        "  --dump-tokens      print the prompt token ids and exit\n"
        "  --prompt-cache F   reuse the state of an identical prompt from F\n"
        "  --bench            prefill/decode throughput (--bench-pp, --bench-tg, --bench-reps)\n"
        "  --ppl FILE         perplexity of FILE, scored like llama-perplexity (--ppl-ctx, --ppl-chunks)\n"
        "  --ppl-dump OUT     with --ppl: a line per scored token (NLL, token, the model's top token)\n"
        "  --force-qsa        use the QSA indexer path at every length (validation)\n"
        "  --force-dense      never use the QSA indexer path\n"
        "  --no-ahead         do not run the next token's first layer on the GPU while the host\n"
        "                     samples (it takes 2 GB for an F32 copy of the token embeddings)\n"
        "  --mtp              speculative decoding: the model's MTP block drafts the token after\n"
        "                     the next, and the two are evaluated as one batch (faster when the\n"
        "                     drafts are right, as on code; the logits are the model's own, from\n"
        "                     other kernels: same top token, small differences, see the README)\n"
        "  --copy             speculative decoding: drafts copied from the context (where the\n"
        "                     text last said what it ends with), up to 7 a pass, as many as pay\n"
        "                     (faster where the model repeats the context, as when it edits code;\n"
        "                     the logits come from other kernels, as with --mtp; not with --mtp)\n"
        "  --n-prompt N       keep only the first N prompt tokens (debug)\n"
        "  -v                 verbose\n", argv0);
    exit(2);
}

/* The value that follows option argv[i]; exits with status 2 when there is
 * none. */
static const char *need(int i, int argc, char **argv) {
    if (i + 1 >= argc) { fprintf(stderr, "missing value for %s\n", argv[i]); exit(2); }
    return argv[i + 1];
}

/* The options, with their defaults. An unknown option, or no -m, prints the
 * usage and exits; a missing value exits too (need()). The numbers are read
 * unchecked (atoi, atof, strtoull). Each option here has its line in
 * usage(). */
static opts parse(int argc, char **argv) {
    /* the defaults (usage() names most of them); completion samples greedily */
    opts o = { 0 };
    o.n_predict = 512;
    o.n_ctx = 16384;
    o.n_batch = 512;
    o.effort = Q4_EFFORT_HIGH;
    o.bench_pp = 512;
    o.bench_tg = 128;
    o.bench_reps = 3;
    o.ppl_ctx = 512;
    o.ple_warm = -1;
    o.sp = (q4_sampler_params) { .temp = 0.0f, .top_k = 20, .top_p = 0.95f, .min_p = 0.0f, .seed = 0x5eed };
    /* the options; one with a value takes the next argument (need(), i++) */
    for (int i = 1; i < argc; i++) {
        const char *a = argv[i];
#define ARG(s) (strcmp(a, s) == 0)
        if      (ARG("-m"))             o.model = need(i++, argc, argv);
        else if (ARG("--ple"))          o.ple = need(i++, argc, argv);
        else if (ARG("--ple-warm")) {
            const char *w = need(i++, argc, argv);
            o.ple_warm = strcmp(w, "on") == 0 ? 1 : strcmp(w, "off") == 0 ? 0 : -1;
            if (strcmp(w, "on") && strcmp(w, "off") && strcmp(w, "auto")) q4_die("--ple-warm: auto, on or off");
        }
        else if (ARG("--ple-readers"))  o.ple_readers = atoi(need(i++, argc, argv));
        else if (ARG("-p"))             o.prompt = need(i++, argc, argv);
        else if (ARG("--mmproj"))       o.mmproj = need(i++, argc, argv);
        else if (ARG("--image")) {
            if (o.n_images == MAX_IMAGES) q4_die("at most %d images", MAX_IMAGES);
            o.images[o.n_images++] = need(i++, argc, argv);
        }
        else if (ARG("--dump-image-embd")) o.dump_image_embd = need(i++, argc, argv);
        else if (ARG("-f"))             o.prompt_file = need(i++, argc, argv);
        else if (ARG("-n"))             { o.n_predict = atoi(need(i++, argc, argv)); o.n_predict_set = true; }
        else if (ARG("--chat"))         o.chat = true;
        else if (ARG("--system"))       o.system = need(i++, argc, argv);
        else if (ARG("--effort")) {
            if (!q4_effort_parse(need(i++, argc, argv), &o.effort)) q4_die("--effort: off, low, high or xhigh");
        }
        else if (ARG("--temp"))         { o.sp.temp = (float) atof(need(i++, argc, argv)); o.temp_set = true; }
        else if (ARG("--top-k"))        o.sp.top_k = atoi(need(i++, argc, argv));
        else if (ARG("--top-p"))        { o.sp.top_p = (float) atof(need(i++, argc, argv)); o.top_p_set = true; }
        else if (ARG("--min-p"))        o.sp.min_p = (float) atof(need(i++, argc, argv));
        else if (ARG("--presence"))     { o.sp.presence_penalty = (float) atof(need(i++, argc, argv)); o.presence_set = true; }
        else if (ARG("--seed"))         o.sp.seed = strtoull(need(i++, argc, argv), NULL, 0);
        else if (ARG("--ctx"))          { o.n_ctx = (uint32_t) atoi(need(i++, argc, argv)); o.ctx_set = true; }
        else if (ARG("--agent"))        o.agent = true;
        else if (ARG("--quaerens"))    o.quaerens_only = o.agent = true;
        else if (ARG("--cwd"))          o.cwd = need(i++, argc, argv);
        else if (ARG("--yes"))          o.yes = true;
        else if (ARG("--no-web"))       o.no_web = true;
        else if (ARG("--chrome-attach")) o.chrome_attach = true;
        else if (ARG("--resume"))       o.resume = true;
        else if (ARG("--max-steps"))    o.max_steps = atoi(need(i++, argc, argv));
        else if (ARG("--trace"))        o.trace = need(i++, argc, argv);
        else if (ARG("--batch"))        o.n_batch = (uint32_t) atoi(need(i++, argc, argv));
        else if (ARG("--cpu"))          o.cpu = true;
        else if (ARG("-t"))             o.n_threads = atoi(need(i++, argc, argv));
        else if (ARG("--dump-logits"))  o.dump_logits = need(i++, argc, argv);
        else if (ARG("--dump-steps"))   o.dump_steps = need(i++, argc, argv);
        else if (ARG("--dump-tokens"))  o.dump_tokens = true;
        else if (ARG("--prompt-cache")) o.prompt_cache = need(i++, argc, argv);
        else if (ARG("--bench"))        o.bench = true;
        else if (ARG("--bench-pp"))     o.bench_pp = atoi(need(i++, argc, argv));
        else if (ARG("--bench-tg"))     o.bench_tg = atoi(need(i++, argc, argv));
        else if (ARG("--bench-reps"))   o.bench_reps = atoi(need(i++, argc, argv));
        else if (ARG("--n-prompt"))     o.n_keep = atoi(need(i++, argc, argv));
        else if (ARG("--ppl"))          o.ppl_file = need(i++, argc, argv);
        else if (ARG("--ppl-ctx"))      o.ppl_ctx = atoi(need(i++, argc, argv));
        else if (ARG("--ppl-dump"))     o.ppl_dump = need(i++, argc, argv);
        else if (ARG("--ppl-chunks"))   o.ppl_chunks = atoi(need(i++, argc, argv));
        else if (ARG("--force-qsa"))    o.force_qsa = true;
        else if (ARG("--force-dense"))  o.force_dense = true;
        else if (ARG("--no-ahead"))     o.no_ahead = true;
        else if (ARG("--mtp"))          o.mtp = true;
        else if (ARG("--copy"))         o.copy = true;
        else if (ARG("-v"))             o.verbose = true;
        else usage(argv[0]);
#undef ARG
    if (o.mtp && o.copy) q4_die("--copy is not used with --mtp: a pass carries the drafts of one of them");
    }
    if (!o.model) usage(argv[0]);
    if (o.quaerens_only && (o.yes || o.chrome_attach || o.chat))
        q4_die("--quaerens cannot be combined with --yes, --chrome-attach or --chat");
    /* Qwen4 recommendations: thinking 1.0/0.95/20, non-thinking 0.7/0.8/20 + presence 1.5 */
    if (o.chat || o.agent) {
        const bool think = o.effort != Q4_EFFORT_OFF;
        if (!o.temp_set) o.sp.temp = think ? 1.0f : 0.7f;
        if (!o.top_p_set) o.sp.top_p = think ? 0.95f : 0.8f;
        /* no presence penalty for the agent: an edit must repeat the file's text exactly */
        if (!o.presence_set) o.sp.presence_penalty = think || o.agent ? 0.0f : 1.5f;
    }
    /* an agent's context holds the files it reads and the pages it visits */
    if (o.agent && !o.ctx_set) o.n_ctx = 131072;
    return o;
}

/* The whole file, NUL-terminated, owned by the caller; exits through q4_die
 * when it cannot be read. It is read to its end into a buffer that doubles
 * when full, not sized by seeking: a pipe (-f /dev/stdin, --ppl <(...)) has
 * no size to seek to. */
static char *read_file(const char *path) {
    FILE *f = fopen(path, "rb");
    if (!f) q4_die("cannot open %s", path);
    size_t n = 0, cap = 1 << 16;
    char *s = malloc(cap);
    if (!s) q4_die("out of memory");
    for (;;) {
        const size_t want = cap - 1 - n, got = fread(s + n, 1, want, f);
        n += got;
        if (got < want) break;                              /* the end, or an error */
        cap *= 2;
        char *grown = realloc(s, cap);
        if (!grown) q4_die("out of memory");
        s = grown;
    }
    if (ferror(f)) q4_die("cannot read %s", path);
    s[n] = '\0';
    fclose(f);
    return s;
}

/* ggml logs only warnings and errors unless -v */
static void quiet_log(enum ggml_log_level level, const char *text, void *user) {
    (void) user;
    if (level == GGML_LOG_LEVEL_WARN || level == GGML_LOG_LEVEL_ERROR) fputs(text, stderr);
}

/* The key of a --prompt-cache snapshot: FNV-1a's constants over the token
 * ids, one id a step, and the count mixed in at the end. */
static uint64_t hash_tokens(const int32_t *t, int n) {
    uint64_t h = 0xcbf29ce484222325ull;
    for (int i = 0; i < n; i++) { h ^= (uint32_t) t[i]; h *= 0x100000001b3ull; }
    return h ^ (uint64_t) n;
}

/* The tokens that end a reply: <|im_end|> and <|endoftext|>. */
static bool is_stop(const q4_model *m, int32_t tok) {
    return tok == m->hp.tok_eos || tok == m->hp.tok_pad;
}

/* Chat output: the <think> and </think> tags are not printed, and the answer
 * starts on a new line after the reasoning. On a terminal the reasoning is
 * gray and the answer white (not when stdout is a file or pipe, or NO_COLOR
 * is set). The tags are single tokens, so the switch follows the token ids,
 * not the text. */
#define Q4_GRAY  "\033[90m"
#define Q4_WHITE "\033[97m"
#define Q4_RESET "\033[0m"

typedef struct {
    bool    color;
    int32_t tok_open, tok_close;    /* <think>, </think>; -1 if the vocabulary lacks them */
    bool    at_line_start;          /* the last byte printed was a newline */
    bool    skip_newlines;          /* a section just began: drop its leading newlines */
} display;

/* Ctrl-C while a reply streams ends the process: put the terminal back
 * first (colors, and the row the status bar holds). A signal handler, so
 * only write(2) and the signal-safe q4_bar_stop; then the default action is
 * put back and the signal raised again, so that the process ends as killed
 * by SIGINT (its parent sees that, not an exit status). */
static void reset_terminal_and_die(int sig) {
    static const char reset[] = Q4_RESET "\n";
    ssize_t r = write(STDOUT_FILENO, reset, sizeof reset - 1);
    (void) r;
    q4_bar_stop();
    signal(sig, SIG_DFL);
    raise(sig);
}

/* Colors on a terminal without NO_COLOR, and only when the vocabulary has
 * both tags. With colors, Ctrl-C goes through reset_terminal_and_die. */
static display display_init(const q4_model *m) {
    display d = { .color = isatty(STDOUT_FILENO) && !getenv("NO_COLOR"),
                  .tok_open = q4_vocab_find(m->vocab, "<think>"),
                  .tok_close = q4_vocab_find(m->vocab, "</think>") };
    if (d.tok_open < 0 || d.tok_close < 0) d.color = false;   /* and the tags print as text */
    if (d.color) signal(SIGINT, reset_terminal_and_die);
    return d;
}

/* The chat template opens the reasoning in the prompt (and closes it at once
 * when effort is off), so the prompt's last token says which section starts. */
static void display_begin(display *d, const q4_tokens *prompt) {
    if (!d) return;
    const bool thinking = prompt->n > 0 && prompt->data[prompt->n - 1] == d->tok_open;
    if (d->color) fputs(thinking ? Q4_GRAY : Q4_WHITE, stdout);
    d->at_line_start = true;
    d->skip_newlines = true;
}

/* Prints one token's bytes (b, len). A tag is not printed: it switches the
 * color, and </think> also puts the answer on a line of its own. The
 * newlines that open a section are dropped. With d NULL the bytes go out as
 * they are. */
static void display_token(display *d, int32_t tok, const char *b, size_t len) {
    if (!d) { fwrite(b, 1, len, stdout); return; }
    if (tok >= 0 && tok == d->tok_open) {
        if (d->color) fputs(Q4_GRAY, stdout);
        d->skip_newlines = true;
        return;
    }
    if (tok >= 0 && tok == d->tok_close) {   /* end of the reasoning: the answer on a new line */
        if (!d->at_line_start) fputc('\n', stdout);
        if (d->color) fputs(Q4_WHITE, stdout);
        d->at_line_start = true;
        d->skip_newlines = true;
        return;
    }
    if (d->skip_newlines) {
        while (len > 0 && (*b == '\n' || *b == '\r')) { b++; len--; }
        if (len == 0) return;
        d->skip_newlines = false;
    }
    fwrite(b, 1, len, stdout);
    d->at_line_start = b[len - 1] == '\n';
}

static void display_end(const display *d) {
    if (d && d->color) fputs(Q4_RESET, stdout);
    fflush(stdout);
}

/* ------------------------------------------------------------------ images */

/* The images of a prompt, encoded: image k goes before prompt token at[k]. */
typedef struct {
    int      n;
    int      at[MAX_IMAGES];
    q4_image img[MAX_IMAGES];
} images;

static void images_free(images *im) {
    for (int k = 0; k < im->n; k++) q4_image_free(&im->img[k]);
    im->n = 0;
}

/* The session cells the images take: nx * ny each (0 for im NULL). */
static int image_tokens(const images *im) {
    int n = 0;
    for (int k = 0; im && k < im->n; k++) n += im->img[k].nx * im->img[k].ny;
    return n;
}

/* Evaluate prompt tokens [from, n) with the images spliced in; the last call
 * (always text: <|vision_end|> follows an image) yields cand / logits. An
 * image that goes before `from` counts as evaluated already. False when an
 * evaluation fails or nothing follows the last image. */
static bool eval_prompt(q4_session *s, const q4_tokens *prompt, int from, const images *im,
                        int cand_k, q4_candidates *cand, float *logits) {
    int cur = from;
    for (int k = 0; im && k < im->n; k++) {
        if (im->at[k] < cur) continue;
        if (im->at[k] > cur && !q4_session_eval(s, prompt->data + cur, im->at[k] - cur, 0, NULL, NULL)) return false;
        cur = im->at[k];
        if (!q4_session_eval_image(s, &im->img[k])) return false;
    }
    if (cur >= prompt->n) { q4_log("q4: the prompt ends with an image"); return false; }
    return q4_session_eval(s, prompt->data + cur, prompt->n - cur, cand_k, cand, logits);
}

/* The vision projector, loaded at the first image. */
static q4_vision *vision_ctx;

/* The projector: --mmproj, or the one found beside the model. NULL, with a
 * message, when there is none; a projector that cannot be used ends the
 * process (q4_vision_load). main() frees it. */
static q4_vision *vision(const q4_model *m, const opts *o) {
    if (vision_ctx) return vision_ctx;
    char *path = o->mmproj ? strdup(o->mmproj) : q4_vision_find(o->model, q4_model_name(m), m->hp.n_embd);
    if (!path) {
        fprintf(stderr, "no vision projector: pass --mmproj FILE (an mmproj-*.gguf for this model)\n");
        return NULL;
    }
    const double t0 = q4_now_ms();
    vision_ctx = q4_vision_load(path, m);
    if (o->verbose) q4_log("q4: vision projector %s loaded in %.0f ms", path, q4_now_ms() - t0);
    free(path);
    return vision_ctx;
}

/* The agent's view_image tool and the images attached to its prompt. */
typedef struct {
    q4_model   *m;
    const opts *o;
} image_loader;

/* The agent's q4_load_image_fn, user an image_loader: the projector is
 * loaded at the first image the agent sees. */
static bool agent_load_image(void *user, const char *path, q4_image *out, char *err, size_t err_size) {
    const image_loader *l = user;
    q4_vision *v = vision(l->m, l->o);
    if (!v) { snprintf(err, err_size, "no vision projector was found"); return false; }
    return q4_vision_encode_file(v, path, out, err, err_size);
}

/* Encode the image files into im (appended); false after printing the error.
 * The images encoded before an error stay in im, for the caller to free.
 * report: a line on stderr for each image (gray on a terminal). */
static bool load_images(const q4_model *m, const opts *o, const char *const *paths, int n, images *im, bool report) {
    q4_vision *v = vision(m, o);
    if (!v) return false;
    const bool color = isatty(STDERR_FILENO) && !getenv("NO_COLOR");
    for (int k = 0; k < n; k++) {
        if (im->n == MAX_IMAGES) { fprintf(stderr, "at most %d images\n", MAX_IMAGES); return false; }
        char err[512];
        const double t0 = q4_now_ms();
        q4_image *img = &im->img[im->n];
        if (!q4_vision_encode_file(v, paths[k], img, err, sizeof err)) { fprintf(stderr, "%s\n", err); return false; }
        im->n++;
        if (report) {
            fprintf(stderr, "%s[Image #%d: %s, %dx%d -> %dx%d, %d tokens, %.0f ms]%s\n", color ? "\033[90m" : "",
                    im->n, base_name(paths[k]), img->width, img->height, img->res_w, img->res_h,
                    img->nx * img->ny, q4_now_ms() - t0, color ? "\033[0m" : "");
        }
    }
    return true;
}

/* Evaluate the prompt (from a snapshot when possible), then sample up to n tokens.
 * `d` colors the chat output; NULL prints the bytes as they are. im: the
 * prompt's images (NULL or empty for text; a prompt with images is not cached).
 * steps_path: NULL, or where the logits of every decode step go (--dump-steps).
 * Returns the number of tokens sampled, a final stop token included, or -1
 * when the prompt could not be evaluated; generated (when not NULL) gets
 * them. A stop token is not evaluated, so the caller closes the turn with
 * it. The two times are in milliseconds. */
static int generate(q4_model *m, q4_session *s, q4_sampler *smp, const q4_tokens *prompt, const images *im,
                    int n_predict, const char *cache_path, const char *steps_path, display *d, q4_tokens *generated,
                    double *t_prompt_ms, double *t_gen_ms) {
    q4_candidates cand;
    const int k = q4_sampler_cand_k(smp);
    double t0 = q4_now_ms();
    int start = 0;
    /* The snapshot holds the state after all the prompt's tokens but the
     * last, keyed by their hash: a snapshot has no logits, so the last token
     * is always evaluated, and that gives the first candidates. */
    if (cache_path && !(im && im->n) && q4_session_pos(s) == 0 && prompt->n > 1) {
        const uint64_t key = hash_tokens(prompt->data, prompt->n - 1);
        if (q4_session_load(s, cache_path, key)) start = prompt->n - 1;
        else {
            if (!q4_session_eval(s, prompt->data, prompt->n - 1, 0, NULL, NULL)) return -1;
            q4_session_save(s, cache_path, key);
            start = prompt->n - 1;
        }
    }
    if (!eval_prompt(s, prompt, start, im, k, &cand, NULL)) return -1;
    /* the presence penalty counts the prompt's tokens too */
    for (int i = 0; i < prompt->n; i++) q4_sampler_accept(smp, prompt->data[i]);
    *t_prompt_ms = q4_now_ms() - t0;

    FILE *steps = steps_path ? fopen(steps_path, "wb") : NULL;
    float *step_logits = steps ? malloc((size_t) m->hp.n_vocab * sizeof *step_logits) : NULL;
    if (steps_path && !step_logits) q4_die("cannot write %s", steps_path);

    /* each step samples a token, prints it and evaluates it for the next
     * candidates; a stop token ends the reply before its evaluation. A
     * context about to fill ends it before the next token is sampled, so
     * that every token printed is in the session. */
    t0 = q4_now_ms();
    int n_gen = 0;
    display_begin(d, prompt);
    while (n_gen < n_predict) {
        /* keep room to close the turn (stop token, <|im_end|>, newline) */
        if (q4_session_pos(s) + 8 >= q4_session_n_ctx(s)) break;
        const int32_t tok = q4_sampler_pick(smp, &cand);
        q4_sampler_accept(smp, tok);
        if (generated) q4_tokens_push(generated, tok);
        n_gen++;
        if (is_stop(m, tok)) break;
        size_t len;
        const char *b = q4_token_bytes(m->vocab, tok, &len);
        display_token(d, tok, b, len);
        fflush(stdout);
        if (!q4_session_eval(s, &tok, 1, k, &cand, step_logits)) break;
        if (steps && fwrite(step_logits, sizeof *step_logits, m->hp.n_vocab, steps) != m->hp.n_vocab) q4_die("cannot write %s", steps_path);
    }
    display_end(d);
    if (steps) fclose(steps);
    free(step_logits);
    *t_gen_ms = q4_now_ms() - t0;
    return n_gen;
}

/* One round of the benchmark in session s, from an empty state: the prefill
 * of the n_pp tokens of pp, then n_tg decode steps that each take the top
 * candidate. The times of both, in milliseconds. */
static void bench_round(q4_session *s, const int32_t *pp, int n_pp, int n_tg, double *t_pp, double *t_tg) {
    q4_candidates cand;
    q4_session_reset(s);
    double t0 = q4_now_ms();
    q4_session_eval(s, pp, n_pp, 1, &cand, NULL);
    *t_pp = q4_now_ms() - t0;
    int32_t tok = cand.id[0];
    t0 = q4_now_ms();
    for (int i = 0; i < n_tg; i++) {
        q4_session_eval(s, &tok, 1, 1, &cand, NULL);
        tok = cand.id[0];
    }
    *t_tg = q4_now_ms() - t0;
}

/* The drafts of a session that makes them, for the benchmark: evaluated, chosen, and with --mtp
 * those left out as unsure and the steps in a pause, with --copy the passes that carried them. */
static void spec_counts(const q4_session *s, uint64_t c[4]) {
    if (q4_session_mtp(s)) {
        q4_session_mtp_counts(s, &c[0], &c[1], &c[2], &c[3]);
    } else {
        q4_session_copy_counts(s, &c[0], &c[1], &c[2]);
        c[3] = 0;
    }
}

/* --bench: in a session of its own, rounds of bench_round: the prefill of
 * bench_pp fixed tokens (in chunks of --batch), then bench_tg decode steps;
 * the tokens per second of both, a line a round. The first round is the
 * warm-up and is not printed (AGENTS.md: warm-up excluded). The evaluations'
 * results are not checked.
 *
 * With -p or -f the prefill is the prompt instead, its first bench_pp
 * tokens. That is what speculative decoding is measured on: how often a
 * draft is right depends on the text, and the fixed tokens are not one.
 *
 * With --mtp or --copy the benchmark is the comparison itself. Two
 * sessions, one without speculation and one with it, and every line is an
 * ABBA block of four rounds (without, with, with, without): the decode
 * speed of each, what speculation gains, and the drafts of one round
 * (evaluated, the share the model chose; with --mtp those left out as
 * unsure and the steps that went without one because drafting was not
 * paying, with --copy the passes that carried them). The last line is the
 * mean gain and its standard error over the blocks. Alternating inside one
 * process is what makes the gain readable on a machine that other programs
 * are using. */
static void run_bench(q4_model *m, const opts *o) {
    int n_pp = o->bench_pp;
    int32_t *pp = malloc((size_t) n_pp * sizeof *pp);
    char *text = o->prompt_file ? read_file(o->prompt_file) : (o->prompt ? strdup(o->prompt) : NULL);
    if (text) {
        q4_tokens tok = { 0 };
        q4_tokenize(m->vocab, text, strlen(text), true, &tok);
        if (tok.n < 1) q4_die("the prompt has no tokens");
        if ((int) tok.n < n_pp) n_pp = (int) tok.n;
        memcpy(pp, tok.data, (size_t) n_pp * sizeof *pp);
        q4_tokens_free(&tok);
        free(text);
    } else {
        for (int i = 0; i < n_pp; i++) pp[i] = 1000 + (int32_t) ((i * 7919u) % 50000u);   /* fixed, non-repeating */
    }
    q4_session_params sp = { .n_ctx = (uint32_t) (n_pp + o->bench_tg + 256), .n_batch = o->n_batch,
                             .force_qsa = o->force_qsa, .force_dense = o->force_dense, .no_ahead = o->no_ahead };
    q4_session *s = q4_session_new(m, &sp);
    sp.mtp = o->mtp;
    sp.copy = o->copy;
    q4_session *spec = o->mtp || o->copy ? q4_session_new(m, &sp) : NULL;
    if (spec && o->mtp && !q4_session_mtp(spec)) q4_die("--mtp: the model file has no MTP block");
    double t_pp, t_tg;

    if (!spec) {
        printf("rep  pp%-5d tok/s  tg%-5d tok/s\n", n_pp, o->bench_tg);
        for (int r = -1; r < o->bench_reps; r++) {           /* rep -1 is the warm-up, not reported */
            bench_round(s, pp, n_pp, o->bench_tg, &t_pp, &t_tg);
            if (r >= 0) printf("%3d  %12.2f  %12.2f\n", r, n_pp * 1e3 / t_pp, o->bench_tg * 1e3 / t_tg);
        }
    } else {
        if (o->mtp) printf("rep  tg%-5d tok/s  with --mtp      gain  drafts  right  unsure  paused   (after %d tokens)\n", o->bench_tg, n_pp);
        else        printf("rep  tg%-5d tok/s  with --copy     gain  drafts  right  passes   (after %d tokens)\n", o->bench_tg, n_pp);
        double sum = 0.0, sum2 = 0.0;
        for (int r = -1; r < o->bench_reps; r++) {
            double t[2] = { 0.0, 0.0 };                      /* decode time without and with */
            uint64_t c0[4], c1[4];
            spec_counts(spec, c0);
            for (int i = 0; i < 4; i++) {
                const int arm = i == 1 || i == 2;
                bench_round(arm ? spec : s, pp, n_pp, o->bench_tg, &t_pp, &t_tg);
                t[arm] += t_tg;
                if (r < 0 && i == 1) break;                  /* the warm-up is one round of each */
            }
            if (r < 0) continue;
            spec_counts(spec, c1);
            const double gain = 100.0 * (t[0] / t[1] - 1.0);
            sum += gain;
            sum2 += gain * gain;
            printf("%3d  %12.2f  %10.2f  %+7.2f%%  %6llu  %4.1f%%  %6llu", r, 2 * o->bench_tg * 1e3 / t[0],
                   2 * o->bench_tg * 1e3 / t[1], gain, (unsigned long long) ((c1[0] - c0[0]) / 2),
                   c1[0] > c0[0] ? 100.0 * (double) (c1[1] - c0[1]) / (double) (c1[0] - c0[0]) : 0.0,
                   (unsigned long long) ((c1[2] - c0[2]) / 2));
            if (o->mtp) printf("  %6llu", (unsigned long long) ((c1[3] - c0[3]) / 2));
            printf("\n");
        }
        const int n = o->bench_reps;
        if (n > 1) {
            const double mean = sum / n, var = (sum2 - n * mean * mean) / (n - 1);
            printf("gain %+.2f%% +/- %.2f over %d blocks\n", mean, sqrt(var > 0.0 ? var / n : 0.0), n);
        }
    }
    free(pp);
    q4_session_free(s);
    if (spec) q4_session_free(spec);
}

/* Perplexity with the convention of llama.cpp's llama-perplexity: the text is
 * cut into chunks of ppl_ctx tokens, each evaluated from an empty state, and
 * only the second half of each chunk is scored (the first half is context).
 * Prints the running estimate per chunk and the final PPL with its standard
 * error (delta method on the mean NLL). With ppl_dump, also writes a line per
 * scored token (its NLL, the token, the model's most likely token), so that
 * two model files can be compared token by token (tools/ppl_diff.py).
 *
 * Scoring the second half alone gives every scored token at least ppl_ctx/2
 * tokens of context. As in llama-perplexity, the logits at positions
 * first .. ppl_ctx-2 are scored against the token after each, ppl_ctx/2 - 1
 * tokens a chunk (for an even ppl_ctx); the text's tail that does not fill
 * a chunk is not evaluated. The text is tokenized without control tokens
 * and without a BOS. */
static void run_ppl(q4_model *m, const opts *o, const char *text) {
    const int n_ctx = o->ppl_ctx, first = n_ctx / 2, n_tail = n_ctx - first;
    q4_tokens tok = { 0 };
    q4_tokenize(m->vocab, text, strlen(text), false, &tok);
    int n_chunks = tok.n / n_ctx;
    if (o->ppl_chunks > 0 && o->ppl_chunks < n_chunks) n_chunks = o->ppl_chunks;
    if (n_chunks < 1) q4_die("need at least %d tokens, the text has %d", n_ctx, tok.n);

    /* the scored rows must all come from the last prefill chunk
     * (q4_session_eval_tail): --batch is kept when it divides the chunk and
     * holds the scored half, else the chunk is one batch */
    const uint32_t nb = o->n_batch >= (uint32_t) n_tail && o->n_batch < (uint32_t) n_ctx && n_ctx % o->n_batch == 0
                      ? o->n_batch : (uint32_t) n_ctx;
    q4_session_params sp = { .n_ctx = (uint32_t) n_ctx, .n_batch = nb,
                             .force_qsa = o->force_qsa, .force_dense = o->force_dense };
    q4_session *s = q4_session_new(m, &sp);
    const size_t nv = m->hp.n_vocab;
    float *logits = malloc((size_t) n_tail * nv * sizeof *logits);
    if (!logits) q4_die("out of memory");

    FILE *dump = o->ppl_dump ? fopen(o->ppl_dump, "w") : NULL;
    if (o->ppl_dump && !dump) q4_die("cannot write %s", o->ppl_dump);

    fprintf(stderr, "ppl: %d tokens, %d chunks of %d, scoring %d tokens per chunk\n", tok.n, n_chunks, n_ctx, n_tail - 1);
    double nll = 0, nll2 = 0;
    long count = 0;
    const double t0 = q4_now_ms();
    for (int c = 0; c < n_chunks; c++) {
        const int32_t *t = tok.data + (size_t) c * n_ctx;
        q4_session_reset(s);
        if (!q4_session_eval_tail(s, t, n_ctx, n_tail, logits)) q4_die("evaluation failed");
        /* row i is position first + i and predicts the token at first + i + 1 */
        for (int i = 0; i + 1 < n_tail; i++) {
            /* NLL = log(sum exp(row)) - row[target], the sum taken as
             * mx + log(sum exp(row - mx)) so that no exp overflows; the
             * argmax comes from the same pass */
            const float *row = logits + (size_t) i * nv;
            float mx = row[0];
            size_t best = 0;
            for (size_t v = 1; v < nv; v++) if (row[v] > mx) { mx = row[v]; best = v; }
            double z = 0;
            for (size_t v = 0; v < nv; v++) z += exp((double) row[v] - mx);
            const double l = log(z) + mx - row[t[first + i + 1]];
            if (dump) fprintf(dump, "%.9g %d %zu\n", l, t[first + i + 1], best);
            nll += l;
            nll2 += l * l;
            count++;
        }
        printf("[%d]%.4f%s", c + 1, exp(nll / count), c + 1 < n_chunks ? "," : "\n");
        fflush(stdout);
    }
    /* PPL = exp(mean NLL); its error is exp(mean) times the standard error
     * of the mean, sqrt(var / (count - 1)), as llama-perplexity prints it */
    const double mean = nll / count, var = nll2 / count - mean * mean;
    const double ppl = exp(mean), err = ppl * sqrt(var / (count - 1));
    printf("PPL = %.4f +/- %.5f   (%ld tokens, %.1f s)\n", ppl, err, count, (q4_now_ms() - t0) / 1e3);
    if (dump && fclose(dump) != 0) q4_die("cannot write %s", o->ppl_dump);
    free(logits);
    q4_tokens_free(&tok);
    q4_session_free(s);
}

/* History file in the home directory, NULL when HOME is unset. */
static char *history_path(void) {
    const char *home = getenv("HOME");
    if (!home || !*home) return NULL;
    const size_t n = strlen(home) + sizeof "/.q4_history";
    char *p = malloc(n);
    if (p) snprintf(p, n, "%s/.q4_history", home);
    return p;
}

/* The images of the chat's conversation, kept so that it can be read again
 * (/effort): image k begins at cell at[k] of the session. */
typedef struct {
    int       n, cap;
    uint32_t *at;
    q4_image *img;
} kept_images;

static void kept_free(kept_images *kp) {
    for (int k = 0; k < kp->n; k++) q4_image_free(&kp->img[k]);
    kp->n = 0;
}

/* Takes the images of a turn that was evaluated from cell `base` on. im's
 * at[] counts the turn's tokens only, so each image's cell is shifted by the
 * cells of the images before it. im is left empty: its embeddings belong
 * to kp now. */
static void kept_take(kept_images *kp, images *im, uint32_t base) {
    for (int k = 0; k < im->n; k++) {
        if (kp->n == kp->cap) {
            kp->cap = kp->cap ? 2 * kp->cap : 8;
            kp->at = realloc(kp->at, (size_t) kp->cap * sizeof *kp->at);
            kp->img = realloc(kp->img, (size_t) kp->cap * sizeof *kp->img);
            if (!kp->at || !kp->img) q4_die("out of memory");
        }
        kp->at[kp->n] = base + (uint32_t) im->at[k];
        kp->img[kp->n++] = im->img[k];
        base += (uint32_t) (im->img[k].nx * im->img[k].ny);
    }
    im->n = 0;
}

/* The chat template states the effort once, in the conversation's first
 * block. To change it in a conversation under way, the block is replaced and
 * everything after it is evaluated again, which is what rendering the
 * template with the new level does. False when that cannot be done (the
 * conversation is then as it was) or failed (it is then a new one: *lost). */
static bool chat_reread(q4_model *m, q4_session *s, q4_effort from, q4_effort to, kept_images *kp, bool bar, bool *lost) {
    enum { STEP = 2048 };
    const uint32_t n_ctx = q4_session_n_ctx(s);
    const q4_tokens *now = q4_session_tokens(s);
    q4_tokens head_old = { 0 }, head_new = { 0 }, rest = { 0 };
    q4_chat_effort_block(m->vocab, from, &head_old);
    q4_chat_effort_block(m->vocab, to, &head_new);
    *lost = false;
    /* the session must begin with the old block, and the conversation fit
     * with the new one */
    bool ok = now->n >= head_old.n && memcmp(now->data, head_old.data, (size_t) head_old.n * sizeof *now->data) == 0;
    if (!ok) {
        fprintf(stderr, "(the conversation does not start with the effort block: it cannot be read again)\n");
    } else if ((uint32_t) (now->n - head_old.n + head_new.n) + 16 > n_ctx) {
        fprintf(stderr, "(the context is too full to read the conversation again: %d of %u tokens used)\n", now->n, n_ctx);
        ok = false;
    }
    if (!ok) {
        q4_tokens_free(&head_old);
        q4_tokens_free(&head_new);
        return false;
    }
    for (int i = head_old.n; i < now->n; i++) q4_tokens_push(&rest, now->data[i]);    /* a copy: the reset empties the session's */
    /* from an empty session: the new block, then the rest in steps of at most
     * STEP tokens, each followed by a progress line and the bar, and each
     * kept image at its cell */
    const bool tty = isatty(STDERR_FILENO);
    const double t0 = q4_now_ms();
    q4_session_reset(s);
    ok = q4_session_eval(s, head_new.data, head_new.n, 0, NULL, NULL);
    int cur = 0, k = 0;
    while (ok && cur < rest.n) {
        /* an image's cells are in the token list as placeholders: its embeddings go there */
        while (k < kp->n && kp->at[k] < (uint32_t) (head_old.n + cur)) k++;
        if (k < kp->n && kp->at[k] == (uint32_t) (head_old.n + cur)) {
            ok = q4_session_eval_image(s, &kp->img[k]);
            cur += kp->img[k].nx * kp->img[k].ny;
            k++;
            continue;
        }
        int stop = k < kp->n && kp->at[k] - (uint32_t) head_old.n < (uint32_t) rest.n ? (int) (kp->at[k] - (uint32_t) head_old.n) : rest.n;
        if (stop > cur + STEP) stop = cur + STEP;
        ok = q4_session_eval(s, rest.data + cur, stop - cur, 0, NULL, NULL);
        cur = stop;
        if (tty) fprintf(stderr, "\r\033[2K(reading the conversation again: %d of %d tokens)", cur, rest.n);
        if (bar) q4_bar_set(-1, -1, q4_session_pos(s), n_ctx);
    }
    if (tty) fprintf(stderr, "\r\033[2K");
    if (ok) {
        const double ms = q4_now_ms() - t0;
        /* the images move by the difference of the blocks' lengths (unsigned
         * arithmetic wraps to the right cell when the new block is shorter) */
        for (int i = 0; i < kp->n; i++) kp->at[i] += (uint32_t) head_new.n - (uint32_t) head_old.n;
        fprintf(stderr, "(reasoning effort: %s; the conversation was read again, %d tokens in %.1f s)\n", q4_effort_name(to),
                head_new.n + rest.n, ms / 1e3);
        if (bar) q4_bar_set((head_new.n + rest.n) * 1e3 / ms, -1, q4_session_pos(s), n_ctx);
    } else {
        q4_session_reset(s);
        kept_free(kp);
        *lost = true;
        fprintf(stderr, "(the conversation could not be read again: this is a new conversation, effort %s)\n", q4_effort_name(to));
        if (bar) q4_bar_set(-1, -1, q4_session_pos(s), n_ctx);
    }
    q4_tokens_free(&head_old);
    q4_tokens_free(&head_new);
    q4_tokens_free(&rest);
    return ok;
}

/* The interactive chat (--chat without a prompt): a line, a reply, until
 * Ctrl-D, or Ctrl-C at the prompt. The session holds the whole conversation
 * and each turn is appended to it; only /reset, or a re-reading for /effort
 * that fails, starts it anew. /reset and /effort are the commands; image
 * paths in a line are attached. The line editor is linenoise, with its
 * history in ~/.q4_history and the attachment callbacks of this file. */
static void chat_repl(q4_model *m, q4_session *s, const opts *o) {
    /* set-up: one sampler for the whole chat, the colors, the history, the
     * line editor's callbacks and the status bar. first: the next turn
     * opens the conversation (effort block and system message). */
    q4_sampler smp;
    q4_sampler_init(&smp, &o->sp, (int32_t) m->hp.n_vocab);
    display d = display_init(m);
    bool first = true;
    q4_effort effort = o->effort;                           /* /effort changes it */
    kept_images kept = { 0 };
    char *hist = history_path();
    linenoiseHistorySetMaxLen(1000);
    if (hist) linenoiseHistoryLoad(hist);
    linenoiseSetFoldCallback(q4_attach_fold);
    linenoiseSetPasteCallback(q4_attach_pasted);            /* Ctrl-V: the clipboard's image */
    fprintf(stderr, "q4 chat (effort %s). Ctrl-D or Ctrl-C to quit, /reset for a new conversation, /effort to choose\n"
                    "the reasoning effort. Drop or paste an image file into the line to attach it; Ctrl-V pastes a copied picture.\n",
            q4_effort_name(effort));
    /* a reply runs until the model ends it, unless -n was given */
    const int n_predict = o->n_predict_set ? o->n_predict : INT_MAX;
    const uint32_t n_ctx = q4_session_n_ctx(s);
    const bool bar = q4_bar_start();
    if (bar) {
        signal(SIGINT, reset_terminal_and_die);
        q4_bar_set(-1, -1, q4_session_pos(s), n_ctx);
    }
    for (;;) {
        fputc('\n', stderr);
        char *line = linenoise("> ");
        if (!line) break;                                  /* Ctrl-D, Ctrl-C or end of input */
        if (line[0] == '\0') { linenoiseFree(line); continue; }
        linenoiseHistoryAdd(line);
        if (hist) linenoiseHistorySave(hist);
        /* the commands */
        if (strcmp(line, "/reset") == 0) {
            q4_session_reset(s);
            kept_free(&kept);
            first = true;
            /* the sampler starts over as at start-up: no token of the old
             * conversation counts for the presence penalty, and the random
             * sequence begins again from the seed */
            q4_sampler_free(&smp);
            q4_sampler_init(&smp, &o->sp, (int32_t) m->hp.n_vocab);
            fprintf(stderr, "(new conversation)\n");
            q4_bar_set(-1, -1, q4_session_pos(s), n_ctx);
            linenoiseFree(line);
            continue;
        }
        if (strcmp(line, "/effort") == 0 || strncmp(line, "/effort ", 8) == 0) {
            q4_effort e = effort;
            const int r = q4_effort_choose(line + 7, effort, &e);
            if (r == -1) {
                fprintf(stderr, "(%s is no reasoning effort: off, low, high or xhigh)\n", line + 8);
            } else if (r == -2) {
                fprintf(stderr, "(reasoning effort: %s. /effort off, low, high or xhigh sets it)\n", q4_effort_name(effort));
            } else if (r == 0) {
                fprintf(stderr, "(reasoning effort: %s, as it was. /effort off, low, high or xhigh sets it directly)\n", q4_effort_name(effort));
            } else if (e == effort) {
                fprintf(stderr, "(reasoning effort: %s, as it was)\n", q4_effort_name(effort));
            } else if (first) {
                /* the session is empty: the next turn states the level */
                effort = e;
                fprintf(stderr, "(reasoning effort: %s)\n", q4_effort_name(effort));
            } else {
                bool lost = false;
                if (chat_reread(m, s, effort, e, &kept, bar, &lost)) effort = e;
                else if (lost) {                            /* a new conversation, the sampler too, as with /reset */
                    effort = e;
                    first = true;
                    q4_sampler_free(&smp);
                    q4_sampler_init(&smp, &o->sp, (int32_t) m->hp.n_vocab);
                }
                else fprintf(stderr, "(reasoning effort: %s, as it was)\n", q4_effort_name(effort));
            }
            linenoiseFree(line);
            continue;
        }
        /* image files named in the line are attached where they appear */
        char *paths[MAX_IMAGES], *text = NULL;
        const int n_img = q4_attach_split(line, paths, MAX_IMAGES, &text);
        images im = { 0 };
        q4_tokens turn = { 0 };
        bool ok = n_img == 0 || load_images(m, o, (const char *const *) paths, n_img, &im, true);
        if (ok && n_img > 0) {
            ok = q4_chat_user_turn_images(m->vocab, effort, o->system, text, first, &turn, im.at, MAX_IMAGES) == n_img;
            if (!ok) fprintf(stderr, "(the message contains the text %s, which marks images: remove it)\n", Q4_MEDIA_MARKER);
        } else if (ok) {
            q4_chat_user_turn(m->vocab, effort, o->system, line, first, &turn);
        }
        for (int k = 0; k < n_img; k++) free(paths[k]);
        free(text);
        /* the turn and its images must fit, 16 cells to spare; a line that
         * fails here leaves the conversation as it was */
        const int n_img_tok = image_tokens(&im);
        if (ok && q4_session_pos(s) + (uint32_t) (turn.n + n_img_tok) + 16 > n_ctx) {
            fprintf(stderr, "(the context is full: %u of %u tokens used; /reset starts a new conversation)\n",
                    q4_session_pos(s), n_ctx);
            ok = false;
        }
        if (!ok) {
            images_free(&im);
            q4_tokens_free(&turn);
            linenoiseFree(line);
            continue;
        }
        /* the reply, then its close and the speeds */
        first = false;
        double tp, tg;
        q4_tokens gen = { 0 };
        const uint32_t base = q4_session_pos(s);
        const int ng = generate(m, s, &smp, &turn, &im, n_predict, NULL, NULL, &d, &gen, &tp, &tg);
        if (ng >= 0) kept_take(&kept, &im, base);           /* the conversation holds them now */
        images_free(&im);
        /* the stop token is sampled but not yet in the cache: close the turn */
        q4_tokens close = { 0 };
        if (ng > 0 && is_stop(m, gen.data[gen.n - 1])) q4_tokens_push(&close, gen.data[gen.n - 1]);
        q4_chat_close_assistant(m->vocab, &close);
        q4_session_eval(s, close.data, close.n, 0, NULL, NULL);
        /* a prompt not evaluated (ng < 0) has no times: "-" on the bar */
        const double pf = ng >= 0 ? (turn.n + n_img_tok) * 1e3 / tp : -1, dec = ng > 0 ? ng * 1e3 / tg : ng < 0 ? -1 : 0.0;
        if (bar) {
            fputc('\n', stderr);
            q4_bar_set(pf, dec, q4_session_pos(s), n_ctx);
        } else if (ng >= 0) {
            fprintf(stderr, "\n[prefill %.1f tok/s | decode %.1f tok/s | ctx %u/%u]\n", pf, dec, q4_session_pos(s), n_ctx);
        }
        if (ng > 0 && !is_stop(m, gen.data[gen.n - 1]) && (n_predict == INT_MAX || ng < n_predict))
            fprintf(stderr, "(the context is full; /reset starts a new conversation)\n");
        q4_tokens_free(&turn);
        q4_tokens_free(&gen);
        q4_tokens_free(&close);
        linenoiseFree(line);
    }
    q4_bar_stop();
    kept_free(&kept);
    free(kept.at);
    free(kept.img);
    free(hist);
    q4_sampler_free(&smp);
}

/* One mode a run, chosen in this order: --bench, --ppl, --agent, the
 * interactive chat (--chat without -p or -f), then a prompt: its dumps
 * (--dump-tokens, --dump-image-embd, --dump-logits), or a completion or one
 * chat turn. Exits 0, or with the agent's status; 2 for a usage error and
 * 1 for a fatal one (q4_die). */
int main(int argc, char **argv) {
    opts o = parse(argc, argv);
    if (!o.verbose) ggml_log_set(quiet_log, NULL);

    /* An agent without a task, on a terminal, has the screen to itself
     * (q4_agent_params.own_screen). It is cleared here, before the load,
     * which takes seconds, and names the file being loaded until the agent
     * writes its opening. -v leaves the screen as it is, for the load's log. */
    const bool own_screen = o.agent && !o.prompt && !o.prompt_file && !o.verbose && q4_term_menu_possible();
    if (own_screen) {
        char file[128];
        q4_weights_name(o.model, NULL, file, sizeof file);
        q4_term_clear();
        printf("loading %s ...\n", file);
        fflush(stdout);
    }

    /* the model, and the modes that use their own sessions */
    q4_model_params mp = { .n_threads = o.n_threads, .use_gpu = !o.cpu, .verbose = o.verbose,
                           .ple_warm = o.ple_warm, .ple_readers = o.ple_readers };
    q4_model *m = q4_model_load(o.model, o.ple, &mp);

    /* measurements start with the warmer done, so it cannot share their time */
    if (o.bench || o.ppl_file) q4_model_ple_warm_wait(m);

    if (o.bench) { run_bench(m, &o); q4_model_free(m); return 0; }

    if (o.ppl_file) {
        char *text = read_file(o.ppl_file);
        run_ppl(m, &o, text);
        free(text);
        q4_model_free(m);
        return 0;
    }

    /* the others share one session; -f wins over -p */
    char *prompt_text = o.prompt_file ? read_file(o.prompt_file) : (o.prompt ? strdup(o.prompt) : NULL);

    q4_session_params sp = { .n_ctx = o.n_ctx, .n_batch = o.n_batch, .force_qsa = o.force_qsa, .force_dense = o.force_dense,
                             .no_ahead = o.no_ahead, .mtp = o.mtp, .copy = o.copy };
    q4_session *s = q4_session_new(m, &sp);

    if (o.agent) {
        if (o.n_images > 0) q4_die("--image is not used with --agent: name the file in the task (the agent has a view_image tool)");
        if (o.system) q4_die("--system is not used with --agent: the instructions are the working directory's AGENTS.md");
        image_loader loader = { m, &o };
        /* has_vision says whether a projector is there; it is loaded at the
         * first image (agent_load_image) */
        char *proj = o.quaerens_only ? NULL : o.mmproj ? strdup(o.mmproj) : q4_vision_find(o.model, q4_model_name(m), m->hp.n_embd);
        const q4_agent_params ap = {
            .quaerens_only = o.quaerens_only,
            .cwd = o.cwd, .prompt = prompt_text, .effort = o.effort, .sp = o.sp,
            .n_predict = o.n_predict_set ? o.n_predict : INT_MAX, .max_steps = o.max_steps, .yes = o.yes,
            .no_web = o.no_web, .chrome_attach = o.chrome_attach, .resume = o.resume, .trace = o.trace, .verbose = o.verbose,
            .own_screen = own_screen, .has_vision = proj != NULL, .load_image = agent_load_image, .image_user = &loader,
        };
        free(proj);
        const int rc = q4_agent_run(m, s, &ap);
        free(prompt_text);
        q4_session_free(s);
        q4_vision_free(vision_ctx);
        q4_model_free(m);
        return rc;
    }

    if (o.chat && !prompt_text) {
        chat_repl(m, s, &o);
        q4_session_free(s);
        q4_vision_free(vision_ctx);
        q4_model_free(m);
        return 0;
    }
    if (!prompt_text) usage(argv[0]);

    /* one prompt: its images, then its tokens (a chat turn with --chat, else
     * raw text with control tokens parsed) */
    images im = { 0 };
    if (o.n_images > 0 && !load_images(m, &o, o.images, o.n_images, &im, o.verbose)) q4_die("cannot load the images");
    if (o.dump_image_embd) {
        if (im.n == 0) q4_die("--dump-image-embd needs --image");
        const q4_image *img = &im.img[0];
        const size_t n = (size_t) img->nx * img->ny * img->n_embd;
        FILE *f = fopen(o.dump_image_embd, "wb");
        if (!f || fwrite(img->embd, sizeof *img->embd, n, f) != n) q4_die("cannot write %s", o.dump_image_embd);
        fclose(f);
        fprintf(stderr, "q4: image %dx%d -> %dx%d, grid %dx%d, %zu floats\n", img->width, img->height,
                img->res_w, img->res_h, img->nx, img->ny, n);
    }

    q4_tokens prompt = { 0 };
    if (im.n > 0) {
        /* without markers the images precede the text */
        const size_t ml = strlen(Q4_MEDIA_MARKER);
        char *t = malloc(strlen(prompt_text) + (size_t) im.n * ml + 1);
        if (!t) q4_die("out of memory");
        t[0] = '\0';
        if (!strstr(prompt_text, Q4_MEDIA_MARKER)) for (int k = 0; k < im.n; k++) strcat(t, Q4_MEDIA_MARKER);
        strcat(t, prompt_text);
        const int n = o.chat ? q4_chat_user_turn_images(m->vocab, o.effort, o.system, t, true, &prompt, im.at, MAX_IMAGES)
                             : q4_tokenize_images(m->vocab, t, &prompt, im.at, MAX_IMAGES);
        if (n != im.n) q4_die("the prompt marks %d images, %d were given", n, im.n);
        free(t);
    } else if (o.chat) {
        q4_chat_user_turn(m->vocab, o.effort, o.system, prompt_text, true, &prompt);
    } else {
        q4_tokenize(m->vocab, prompt_text, strlen(prompt_text), true, &prompt);
    }
    if (prompt.n == 0) q4_die("empty prompt");
    if (o.n_keep > 0 && o.n_keep < prompt.n && im.n == 0) prompt.n = o.n_keep;   /* debug: truncate to N tokens */

    /* the dumps tools/compare.sh reads, each ending the run */
    if (o.dump_tokens) {
        if (im.n == 0) {
            for (int i = 0; i < prompt.n; i++) printf("%d%c", prompt.data[i], i + 1 < prompt.n ? ' ' : '\n');
        } else {   /* the layout tools/llama_mtmd prints: text chunks, then each image's grid */
            int cur = 0;
            for (int k = 0; k <= im.n; k++) {
                const int stop = k < im.n ? im.at[k] : prompt.n;
                if (stop > cur) {
                    printf("T");
                    for (int i = cur; i < stop; i++) printf(" %d", prompt.data[i]);
                    printf("\n");
                }
                cur = stop;
                if (k < im.n) {
                    const q4_image *img = &im.img[k];
                    printf("I %d %d %d %d\n", img->nx, img->ny, img->nx * img->ny, img->nx > img->ny ? img->nx : img->ny);
                }
            }
        }
        goto done;
    }
    if (o.dump_image_embd) goto done;
    if (o.dump_logits) {
        float *logits = malloc((size_t) m->hp.n_vocab * sizeof *logits);
        if (!logits) q4_die("out of memory");
        const double t0 = q4_now_ms();
        if (!eval_prompt(s, &prompt, 0, &im, 0, NULL, logits)) q4_die("evaluation failed");
        const double dt = q4_now_ms() - t0;
        FILE *f = fopen(o.dump_logits, "wb");
        if (!f || fwrite(logits, sizeof *logits, m->hp.n_vocab, f) != m->hp.n_vocab) q4_die("cannot write %s", o.dump_logits);
        fclose(f);
        int best = 0;
        for (uint32_t i = 1; i < m->hp.n_vocab; i++) if (logits[i] > logits[best]) best = (int) i;
        size_t len;
        const char *b = q4_token_bytes(m->vocab, best, &len);
        fprintf(stderr, "q4: %d tokens in %.0f ms, argmax %d (%.*s) logit %.4f\n", prompt.n + image_tokens(&im), dt, best,
                (int) len, b, logits[best]);
        free(logits);
        goto done;
    }

    /* completion (the prompt echoed, then the text that follows it) or one
     * chat turn; the speeds go to stderr */
    {
        q4_sampler smp;
        q4_sampler_init(&smp, &o.sp, (int32_t) m->hp.n_vocab);
        if (!o.chat) fputs(prompt_text, stdout);
        display d = o.chat ? display_init(m) : (display) { .color = false };
        double tp, tg;
        const int ng = generate(m, s, &smp, &prompt, &im, o.n_predict, o.prompt_cache, o.dump_steps,
                                o.chat ? &d : NULL, NULL, &tp, &tg);
        const int n_in = prompt.n + image_tokens(&im);
        /* ng < 0: the prompt was not evaluated, and there are no times */
        if (ng >= 0) {
            fprintf(stderr, "\n\nq4: prompt %d tok, %.1f tok/s | generated %d tok, %.1f tok/s\n",
                    n_in, n_in * 1e3 / tp, ng, ng > 0 ? ng * 1e3 / tg : 0.0);
        }
        if (q4_session_mtp(s)) {
            uint64_t drafted, accepted, unsure, paused;
            q4_session_mtp_counts(s, &drafted, &accepted, &unsure, &paused);
            q4_log("q4: %llu drafts, %llu right (%.1f%%), %llu more left out as unsure, %llu steps without one",
                   (unsigned long long) drafted, (unsigned long long) accepted,
                   drafted ? 100.0 * (double) accepted / (double) drafted : 0.0, (unsigned long long) unsure,
                   (unsigned long long) paused);
        }
        if (q4_session_copy(s)) {
            uint64_t drafted, accepted, passes;
            q4_session_copy_counts(s, &drafted, &accepted, &passes);
            q4_log("q4: %llu drafts copied from the context in %llu passes, %llu right (%.1f%%)",
                   (unsigned long long) drafted, (unsigned long long) passes, (unsigned long long) accepted,
                   drafted ? 100.0 * (double) accepted / (double) drafted : 0.0);
        }
        if (o.verbose) {
            uint64_t used, dropped;
            q4_session_ahead_counts(s, &used, &dropped);
            if (used + dropped > 0) {
                q4_log("q4: the first layer ran ahead for %llu tokens: %llu taken, %llu put back",
                       (unsigned long long) (used + dropped), (unsigned long long) used, (unsigned long long) dropped);
            }
        }
        q4_sampler_free(&smp);
    }

done:
    images_free(&im);
    q4_tokens_free(&prompt);
    free(prompt_text);
    q4_session_free(s);
    q4_vision_free(vision_ctx);
    q4_model_free(m);
    return 0;
}

#endif /* !Q4_NO_MAIN */
