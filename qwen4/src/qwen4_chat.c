/* qwen4_chat.c - the chat: the program's command line, and what the user
 * sees around the model's text.
 *
 * The parts, in order:
 *
 *   1. Formati di chat Qwen4 e Tekken, immagini, chiamate e livelli di ragionamento.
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
#include <float.h>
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
#include <sys/socket.h>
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
    if (q4_vocab_tekken(v)) {
        if (e == Q4_EFFORT_OFF) return;
        append(v, "[MODEL_SETTINGS]", out);
        char settings[64];
        snprintf(settings, sizeof settings, "{\"reasoning_effort\": \"%s\"}",
                 e == Q4_EFFORT_XHIGH ? "max" : q4_effort_name(e));
        append_plain(v, settings, out);
        append(v, "[/MODEL_SETTINGS]", out);
        return;
    }
    char head[128];
    snprintf(head, sizeof head, "<|im_start|>system\nReasoning effort is set to %s.<|im_end|>\n", q4_effort_name(e));
    append(v, head, out);
}

/* The tokens before a user message: on the conversation's first turn the
 * effort block and the system message (when there is one, tokenized as
 * plain text like the message), then the user turn's header. */
static void turn_head(const q4_vocab *v, q4_effort e, const char *system, bool first_turn, q4_tokens *out) {
    if (first_turn) q4_chat_system(v, e, NULL, system, out);
    q4_chat_begin(v, "user", out);
}

/* Gli stessi confini di turno dell'agente anche senza strumenti. */
static void turn_tail(const q4_vocab *v, q4_effort e, q4_tokens *out) {
    q4_chat_end(v, "user", out);
    q4_chat_open_assistant(v, e, out);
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
        at[n++] = q4_chat_image(v, out);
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
    if (q4_vocab_tekken(v)) {
        const int eos = q4_vocab_find(v, "</s>");
        if (!out->n || out->data[out->n-1] != eos) q4_tokens_push(out, eos);
        return;
    }
    append(v, "\n", out);
}

/* ------------------------------------------------- the agent's conversation */

/* The template's text around the tool list. The block is tokenized whole and
 * with control tokens, as the rendered template is: the <tool_call> of the
 * format example is the token the model will emit. The effort line opens
 * this block: with tools there is no block of its own for it. */
static void qwen_tools_header(const q4_vocab *v, q4_effort e, const char *tools, q4_tokens *out) {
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

/* Un solo prefisso per chat e agente. In Tekken gli schemi sono un
 * vettore JSON dopo il sistema, prima delle impostazioni. Solo i marcatori
 * aggiunti qui sono speciali, anche se un documento contiene gli stessi byte. */
void q4_chat_system(const q4_vocab *v, q4_effort e, const char *tools, const char *system, q4_tokens *out) {
    const bool nano = q4_vocab_tekken(v);
    if (nano) append(v, "<s>", out);
    else if (tools) qwen_tools_header(v, e, tools, out);
    else q4_chat_effort_block(v, e, out);
    if (system && *system) {
        q4_chat_begin(v, "system", out);
        append_plain(v, system, out);
        q4_chat_end(v, "system", out);
    }
    if (!nano) return;
    if (tools && *tools) {
        q4_buf array = {0};
        q4_buf_puts(&array, "[");
        for (const char *p = tools; *p;) {
            const char *end = q4_json_skip(p);
            if (!end || *p != '{') q4_die("invalid tool schema");
            if (array.n > 1) q4_buf_puts(&array, ", ");
            q4_buf_put(&array, p, (size_t)(end-p));
            p = end + strspn(end, " \t\n\r");
        }
        q4_buf_puts(&array, "]");
        append(v, "[AVAILABLE_TOOLS]", out);
        append_plain(v, array.s, out);
        append(v, "[/AVAILABLE_TOOLS]", out);
        q4_buf_free(&array);
    }
    q4_chat_effort_block(v, e, out);
}

void q4_chat_begin(const q4_vocab *v, const char *role, q4_tokens *out) {
    if (q4_vocab_tekken(v)) {
        append(v, !strcmp(role, "system") ? "[SYSTEM_PROMPT]" :
                  !strcmp(role, "tool") ? "[TOOL_RESULTS]" : "[INST]", out);
        return;
    }
    char head[64];
    snprintf(head, sizeof head, "<|im_start|>%s\n", role);
    append(v, head, out);
}

void q4_chat_text(const q4_vocab *v, const char *text, q4_tokens *out) {
    append_plain(v, text, out);
}

/* La fine del testo e il ritorno a capo possono formare un unico token.
 * La chat e il docente devono presentare al modello gli stessi byte. */
void q4_chat_result_text(const q4_vocab *v, q4_buf *text, q4_tokens *out) {
    if (!q4_vocab_tekken(v)) q4_buf_put(text, "\n", 1);
    q4_chat_text(v, text->s, out);
}

int q4_chat_image(const q4_vocab *v, q4_tokens *out) {
    if (q4_vocab_tekken(v)) return out->n; /* I marcatori fanno parte della griglia. */
    append(v, "<|vision_start|>", out);
    const int at = out->n;
    append(v, "<|vision_end|>", out);
    return at;
}

void q4_chat_end(const q4_vocab *v, const char *role, q4_tokens *out) {
    if (q4_vocab_tekken(v)) {
        append(v, !strcmp(role, "system") ? "[/SYSTEM_PROMPT]" :
                  !strcmp(role, "tool") ? "[/TOOL_RESULTS]" : "[/INST]", out);
        return;
    }
    append(v, "<|im_end|>\n", out);
}

void q4_chat_open_assistant(const q4_vocab *v, q4_effort e, q4_tokens *out) {
    if (q4_vocab_tekken(v)) {
        if (e != Q4_EFFORT_OFF) append(v, "[THINK]", out);
        return;
    }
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

extern char **environ;

#ifdef __APPLE__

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
    const char *script_host = getenv("Q4_OSASCRIPT");
    if (!script_host || !*script_host) script_host = "/usr/bin/osascript";
    const int rc = *script_host == '/' ? posix_spawn(&pid, script_host, &fa, &at, argv, environ) : EINVAL;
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
    q4_chat_system(v, effort, schema, sys, p);
    free(schema);
    free(sys);
}

/* Stessa proiezione per la supervisione e il campionamento delle azioni. */
static void sft_logits(int d, int k, const float *h, const float *base,
                       const float *ab, float *work, float *z) {
    const float *b = ab+(size_t)Q4_SFT_RANK*d;
    memset(z, 0, Q4_SFT_RANK*sizeof(float));
    for (int r = 0; r < Q4_SFT_RANK; r++)
        for (int j = 0; j < d; j++) z[r] += ab[r*d+j]*h[j];
    for (int a = 0; a < k; a++) {
        float l = base[a];
        for (int r = 0; r < Q4_SFT_RANK; r++) l += b[a*Q4_SFT_RANK+r]*z[r];
        work[a] = l;
    }
}

/* Mescolando uniformemente N token, una risposta lunga L pesa L/N.
 * Per darle peso 1/M come alle altre M-1, si moltiplica ogni sua perdita
 * per N/(M L). La combinazione convessa conserva la somma dei pesi N. */
double q4_sft_token_weight(int total, int turns, int length, double balance) {
    if (turns < 1 || total < turns || length < 1 || length > total-turns+1 ||
        !(balance >= 0 && balance <= 1)) return NAN;
    return (1-balance) + balance*total/((double)turns*length);
}

/* Ultima riga delle distanze di Levenshtein per tutti i prefissi del
 * bersaglio. Percorrere entrambe le stringhe al contrario dà i costi
 * dei suffissi senza dover copiare i token. */
static void sft_distances(const int32_t *a, int n, const int32_t *b, int m, bool reverse, int *row) {
    for (int j = 0; j <= m; j++) row[j] = j;
    for (int i = 0; i < n; i++) {
        int diagonal = row[0];
        row[0] = i+1;
        int32_t token = a[reverse ? n-1-i : i];
        for (int j = 1; j <= m; j++) {
            int cost = diagonal + (token != b[reverse ? m-j : j-1]);
            diagonal = row[j];
            if (cost > row[j]+1) cost = row[j]+1;
            if (cost > row[j-1]+1) cost = row[j-1]+1;
            row[j] = cost;
        }
    }
}

/* Allineamento per divisione a metà come in Hirschberg. Un cammino
 * minimo attraversa la riga centrale in una colonna che minimizza la
 * somma dei due costi. Scelto il primo minimo, i due sottoproblemi
 * riusano le stesse righe. Tempo O(n*m), memoria lineare.
 *
 * L'inserimento e la sostituzione cambiano il token da emettere.
 * La cancellazione richiede di passare subito al token successivo:
 * si marca quello, anche se coincide con una chiusura. Una posizione
 * può servire più modifiche, ma riceve il peso aggiuntivo una volta. */
static int sft_align(const int32_t *a, int n, const int32_t *b, int m, int offset,
                     int length, uint8_t *mask, int *left, int *right) {
    while (n && m && *a == *b) { a++; b++; offset++; n--; m--; }
    while (n && m && a[n-1] == b[m-1]) { n--; m--; }
    if (!n) {
        if (m) memset(mask+offset, 1, (size_t)m);
        return m;
    }
    if (!m) {
        mask[offset < length ? offset : length-1] = 1;
        return n;
    }
    if (n == 1) {
        int matched = 0;
        for (int j = 0; j < m; j++) {
            if (!matched && *a == b[j]) matched = 1;
            else mask[offset+j] = 1;
        }
        return m-matched;
    }
    int half = n/2, cut = 0;
    sft_distances(a, half, b, m, false, left);
    sft_distances(a+half, n-half, b, m, true, right);
    for (int j = 1; j <= m; j++)
        if (left[j]+right[m-j] < left[cut]+right[m-cut]) cut = j;
    int before = sft_align(a, half, b, cut, offset, length, mask, left, right);
    int after = sft_align(a+half, n-half, b+cut, m-cut, offset+cut, length, mask, left, right);
    return before+after;
}

int q4_sft_edit_mask(const int32_t *source, int n, const int32_t *target, int m, uint8_t *mask) {
    if (n < 0 || m < 1 || n > INT_MAX-m || (n && !source) || !target || !mask ||
        (size_t)m+1 > SIZE_MAX/(2*sizeof(int))) return -1;
    int *rows = malloc(2*((size_t)m+1)*sizeof(*rows));
    if (!rows) return -1;
    memset(mask, 0, (size_t)m);
    int distance = sft_align(source, n, target, m, 0, m, mask, rows, rows+m+1);
    free(rows);
    return distance;
}

/* A parità di turno la somma dei moltiplicatori resta la lunghezza
 * del bersaglio, anche quando si concentra il peso su pochi token. */
double q4_sft_edit_weight(int length, int edits, bool marked, double balance) {
    if (length <= 0 || edits < 0 || edits > length || !(balance >= 0 && balance <= 1)) return NAN;
    if (!edits) return 1;
    return (1-balance) + (marked ? balance*length/edits : 0);
}

/* A parità di insieme di validazione, la media dei due tassi di
 * successo ha denominatore costante 2*chiamate*testi. Per confrontarla
 * basta il numeratore intero. I due prodotti di interi a 32 bit non
 * negativi entrano insieme nei 63 bit utili. */
static int64_t sft_route_numerator(q4_sft_validation x) {
    return (int64_t)x.opened*x.texts + (int64_t)x.answered*x.calls;
}

static bool sft_validation_valid(q4_sft_validation x) {
    return x.calls > 0 && x.texts > 0 && x.opened >= 0 && x.opened <= x.calls &&
           x.answered >= 0 && x.answered <= x.texts && isfinite(x.nll) && x.nll >= 0;
}

/* La prima epoca di riferimento è quella senza aggiornamenti.
 * Escludiamo perdite peggiori e regressioni in una delle due azioni.
 * A parità di accuratezza teniamo la perdita minore, poi l'epoca
 * precedente. Il confronto non assegna premi alle risposte generate. */
bool q4_sft_prefer_route(q4_sft_validation base, q4_sft_validation best, q4_sft_validation x) {
    if (!sft_validation_valid(base) || !sft_validation_valid(best) || !sft_validation_valid(x) ||
        x.calls != base.calls || x.texts != base.texts || best.calls != base.calls ||
        best.texts != base.texts || x.nll >= base.nll || x.opened < base.opened ||
        x.answered < base.answered) return false;
    int64_t candidate = sft_route_numerator(x), current = sft_route_numerator(best);
    return candidate > current || (candidate == current && x.nll < best.nll);
}

/* Lo stato osservato finisce prima della risposta da apprendere. Per
 * distinguere due esiti sulla stessa domanda si confrontano i prefissi
 * reali, compresi i risultati del motore, senza usare i token bersaglio. */
bool q4_same_context(q4_tokens a, int a_start, q4_tokens b, int b_start) {
    if (a_start != b_start || a_start < 0 || a_start > a.n || b_start > b.n)
        return false;
    return !a_start || (a.data && b.data &&
           !memcmp(a.data, b.data, (size_t)a_start*sizeof(*a.data)));
}

/* La risposta comprende la chiusura. I due prefissi possono avere
 * lunghezze diverse e non partecipano a questo confronto. */
bool q4_same_reply(q4_tokens a, int begin_a, q4_tokens b, int begin_b) {
    if (!a.data || !b.data || begin_a < 0 || begin_b < 0 ||
        begin_a >= a.n || begin_b >= b.n || a.n-begin_a != b.n-begin_b) return false;
    return !memcmp(a.data+begin_a, b.data+begin_b, (size_t)(a.n-begin_a)*sizeof(*a.data));
}

/* Anche il terminatore è un token. Se manca un token da un lato non
 * esiste un confronto a due vie. Il contesto deve essere identico. */
int q4_sft_fork(q4_tokens preferred, q4_tokens other, int start) {
    if (!preferred.data || !other.data || start < 0 ||
        start >= preferred.n || start >= other.n) return -1;
    if (!q4_same_context(preferred, start, other, start)) return -1;
    for (int j = start; j < preferred.n && j < other.n; j++)
        if (preferred.data[j] != other.data[j]) return j-start;
    return -1;
}

/* La derivata della perdita rispetto ai logit attivi è p - y. Il peso
 * scala solo il contributo corrente, senza riscalare quelli accumulati. */
double q4_sft_weighted_loss(int d, int k, const float *h, const float *base, int label,
                           float frozen_target, float rest, float largest,
                           const float *ab, float *work, float *grad, bool *hit, double weight) {
    if (!(weight >= 0 && weight <= FLT_MAX)) return NAN;
    const float *b = ab+(size_t)Q4_SFT_RANK*d;
    float z[Q4_SFT_RANK], dz[Q4_SFT_RANK] = { 0 };
    sft_logits(d, k, h, base, ab, work, z);
    float y = label < 0 ? frozen_target : work[label], peak = largest;
    for (int a = 0; a < k; a++) if (work[a] > peak) peak = work[a];
    if (hit) *hit = y == peak;
    double sum = exp(rest-peak);
    for (int a = 0; a < k; a++) sum += (work[a] = expf(work[a]-peak));
    if (grad) {
        float *gb = grad+(size_t)Q4_SFT_RANK*d;
        for (int a = 0; a < k; a++) {
            float err = (float)weight*((float)(work[a]/sum) - (a == label));
            for (int r = 0; r < Q4_SFT_RANK; r++) {
                gb[a*Q4_SFT_RANK+r] += err*z[r];
                dz[r] += err*b[a*Q4_SFT_RANK+r];
            }
        }
        for (int r = 0; r < Q4_SFT_RANK; r++)
            for (int j = 0; j < d; j++) grad[r*d+j] += dz[r]*h[j];
    }
    return weight*(log(sum) + (peak-y));
}

double q4_sft_loss(int d, int k, const float *h, const float *base, int label,
                   float frozen_target, float rest, float largest,
                   const float *ab, float *work, float *grad, bool *hit) {
    return q4_sft_weighted_loss(d, k, h, base, label, frozen_target, rest, largest,
                                ab, work, grad, hit, 1);
}

/* Preferenza fra due risposte allo stesso messaggio. Con D = NLL scelta
 * meno NLL scartata, il rapporto di probabilità logaritmico è -D.
 * La perdita DPO è softplus(beta*(D-D0)), dove D0 proviene dalla politica
 * iniziale fissa. Il calcolo separa i segni per evitare overflow. */
double q4_preference_loss(double diff, double reference, double beta, double *slope) {
    if (!isfinite(diff) || !isfinite(reference) || !(beta > 0) || !isfinite(beta)) return NAN;
    const double x = beta*(diff-reference);
    const double r = exp(-fabs(x));
    if (slope) *slope = beta*(x >= 0 ? 1 : r)/(1+r);
    return fmax(0, x) + log1p(r);
}

/* Anche il token preferito può mancare dalle righe apprese quando si
 * misura la validazione. Due indici -1 possono riferirsi a token diversi:
 * la distinzione è già stata accertata sulle sequenze originali. */
double q4_sft_fork_margin(const float *active, int k, int chosen, float frozen_chosen,
                          int rejected, float frozen_rejected) {
    if (!active || k < 1 || chosen < -1 || chosen >= k || rejected < -1 || rejected >= k ||
        (chosen >= 0 && chosen == rejected)) return NAN;
    double a = chosen < 0 ? frozen_chosen : active[chosen];
    double b = rejected < 0 ? frozen_rejected : active[rejected];
    return isfinite(a) && isfinite(b) ? a-b : NAN;
}

static void sft_choice_backward(int d, const float *h, const float *z, int chosen,
                                int rejected, const float *ab, float *grad, float scale) {
    const float *b = ab+(size_t)Q4_SFT_RANK*d;
    float *gb = grad+(size_t)Q4_SFT_RANK*d;
    for (int r = 0; r < Q4_SFT_RANK; r++) {
        int c = chosen*Q4_SFT_RANK+r;
        float db = -b[c];
        gb[c] -= scale*z[r];
        if (rejected >= 0) {
            int a = rejected*Q4_SFT_RANK+r;
            db += b[a];
            gb[a] += scale*z[r];
        }
        for (int j = 0; j < d; j++) grad[r*d+j] += scale*db*h[j];
    }
}

/* Al primo bivio le alternative hanno la medesima storia. Condizionando
 * la scelta ai due token, il denominatore sull'intero vocabolario si
 * cancella. La perdita è softplus(logit scartato - logit scelto).
 * La derivata moltiplica la differenza delle due righe di B. Se il token
 * scartato è fuori dalle righe attive, il suo logit è quello congelato
 * raccolto sullo stesso prefisso e la sua derivata è nulla. */
double q4_choice_loss(int d, int k, const float *h, const float *base, int chosen,
                      int rejected, float frozen, const float *ab, float *work,
                      float *grad, double weight) {
    if (chosen < 0 || chosen >= k || rejected < -1 || rejected >= k || chosen == rejected ||
        !isfinite(weight) || weight < 0 || weight > FLT_MAX) return NAN;
    float z[Q4_SFT_RANK];
    sft_logits(d, k, h, base, ab, work, z);
    double other = rejected < 0 ? frozen : work[rejected], slope;
    double loss = q4_preference_loss(other-work[chosen], 0, 1, &slope);
    if (!grad || !weight || !isfinite(loss)) return loss;
    sft_choice_backward(d, h, z, chosen, rejected, ab, grad, (float)(slope*weight));
    return loss;
}

/* Condizioniamo sulle due assegnazioni dei token alle due domande.
 * Il logaritmo del rapporto fra assegnazione corretta e invertita è
 * la somma dei margini orientati. Si cancella una preferenza fissa
 * per un token in entrambi i contesti. Il margine congiunto può essere
 * positivo anche quando una scelta singola è sbagliata: le contiamo
 * separatamente. Una riga congelata è ammessa solo nella valutazione. */
double q4_swap_loss(int d, int k, q4_choice_input a, q4_choice_input b,
                    const float *ab, float *work, float *grad, double weight,
                    double *margin, bool *both) {
    if (d < 1 || k < 1 || !a.h || !b.h || !a.base || !b.base || !ab || !work ||
        a.chosen != b.rejected || a.rejected != b.chosen || !(weight >= 0 && weight <= FLT_MAX) ||
        (grad && weight && (a.chosen < 0 || b.chosen < 0))) return NAN;
    float x[Q4_SFT_RANK], y[Q4_SFT_RANK];
    sft_logits(d, k, a.h, a.base, ab, work, x);
    double u = q4_sft_fork_margin(work,k,a.chosen,a.frozen_chosen,a.rejected,a.frozen_rejected);
    sft_logits(d, k, b.h, b.base, ab, work, y);
    double v = q4_sft_fork_margin(work,k,b.chosen,b.frozen_chosen,b.rejected,b.frozen_rejected);
    if (!isfinite(u) || !isfinite(v)) return NAN;
    if (margin) *margin = u+v;
    if (both) *both = u > 0 && v > 0;
    double slope;
    double loss = q4_preference_loss(-(u+v), 0, 1, &slope);
    if (grad && weight && isfinite(loss)) {
        float scale = (float)(weight*slope);
        sft_choice_backward(d,a.h,x,a.chosen,a.rejected,ab,grad,scale);
        sft_choice_backward(d,b.h,y,b.chosen,b.rejected,ab,grad,scale);
    }
    return loss;
}

/* Alla prima posizione la scelta binaria è tra il token di apertura e
 * tutti gli altri token insieme. Se L è il logaritmo della loro massa,
 * la probabilità di apertura è la sigmoide di z_tool - L. La derivata
 * rispetto a z_tool è p - y. Per ogni altra riga attiva è l'opposto,
 * moltiplicato per la probabilità della riga condizionata alla mancata
 * apertura. Le righe congelate influiscono su L ma non si aggiornano.
 * Il margine invece usa il massimo, come la decodifica deterministica. */
typedef struct {
    float z[Q4_SFT_RANK];
    double peak, mass, gap;
} sft_route_state;

static double sft_odds(int d, int k, int tool, q4_route_input x, const float *ab,
                       float *work, sft_route_state *s) {
    float rest = x.rest, largest = x.largest;
    if (d < 1 || tool < 0 || tool >= k || !x.h || !x.base || !ab || !work ||
        !((isfinite(rest) && isfinite(largest) && rest >= largest) ||
          (rest == -INFINITY && largest == -INFINITY))) return NAN;
    sft_logits(d, k, x.h, x.base, ab, work, s->z);
    double other = largest;
    for (int a = 0; a < k; a++) {
        if (!isfinite(work[a])) return NAN;
        if (a != tool && work[a] > other) other = work[a];
    }
    if (!isfinite(other)) return NAN;
    double peak = fmax(rest, other), mass = exp(rest-peak);
    for (int a = 0; a < k; a++)
        if (a != tool) mass += exp(work[a]-peak);
    s->peak = peak;
    s->mass = mass;
    s->gap = work[tool]-other;
    return (work[tool]-peak)-log(mass);
}

/* Moltiplica la derivata del logaritmo del rapporto di probabilità
 * per la derivata esterna, comune alle due perdite che lo usano. */
static void sft_odds_backward(int d, int k, int tool, const float *h, const float *ab,
                              const float *work, float *grad, double scale, const sft_route_state *s) {
    const float *b = ab+(size_t)Q4_SFT_RANK*d;
    float *gb = grad+(size_t)Q4_SFT_RANK*d;
    double dz[Q4_SFT_RANK] = { 0 };
    for (int a = 0; a < k; a++) {
        double delta = a == tool ? scale : -scale*exp(work[a]-s->peak)/s->mass;
        for (int r = 0; r < Q4_SFT_RANK; r++) {
            gb[a*Q4_SFT_RANK+r] += (float)(delta*s->z[r]);
            dz[r] += delta*b[a*Q4_SFT_RANK+r];
        }
    }
    for (int r = 0; r < Q4_SFT_RANK; r++)
        for (int j = 0; j < d; j++) grad[r*d+j] += (float)(dz[r]*h[j]);
}

double q4_sft_route_loss(int d, int k, const float *h, const float *base, int tool,
                         bool expected, float rest, float largest, const float *ab,
                         float *work, float *grad, double weight, double *gap) {
    if (!(weight >= 0 && weight <= FLT_MAX)) return NAN;
    sft_route_state s;
    double slope, odds = sft_odds(d, k, tool, (q4_route_input){h, base, rest, largest}, ab, work, &s);
    if (!isfinite(odds)) return NAN;
    double loss = q4_preference_loss(expected ? -odds : odds, 0, 1, &slope);
    if (gap) *gap = s.gap;
    if (grad && weight && isfinite(loss))
        sft_odds_backward(d, k, tool, h, ab, work, grad, (expected ? -slope : slope)*weight, &s);
    return loss;
}

/* La stessa domanda può richiedere una nuova chiamata con un esito
 * e una risposta diretta con l'altro. Dati i log-rapporti c e t, la
 * perdita log(1 + exp(t-c)) confronta i due contesti. Il gradiente
 * spinge in versi opposti: un incremento costante di entrambi i log-
 * rapporti non migliora la perdita. I due margini di decodifica dicono
 * separatamente se entrambe le decisioni sarebbero corrette. */
double q4_evidence_loss(int d, int k, int tool, q4_route_input call, q4_route_input text,
                        const float *ab, float *work, float *grad, double weight,
                        double *margin, bool *both) {
    if (!(weight >= 0 && weight <= FLT_MAX)) return NAN;
    sft_route_state a, b;
    double c = sft_odds(d, k, tool, call, ab, work, &a);
    double t = sft_odds(d, k, tool, text, ab, work, &b);
    if (!isfinite(c) || !isfinite(t)) return NAN;
    double slope, loss = q4_preference_loss(t-c, 0, 1, &slope);
    if (margin) *margin = c-t;
    if (both) *both = a.gap > 0 && b.gap < 0;
    if (grad && weight && isfinite(loss)) {
        sft_odds_backward(d, k, tool, text.h, ab, work, grad, weight*slope, &b);
        /* Ricalcolare le poche righe attive evita un secondo vettore. */
        sft_logits(d, k, call.h, call.base, ab, work, a.z);
        sft_odds_backward(d, k, tool, call.h, ab, work, grad, -weight*slope, &a);
    }
    return loss;
}

/* Lo zero tiene i medesimi dati e passi per il confronto supervisionato.
 * Il passo di Adam richiede invece un numero positivo anche dopo la
 * conversione alla precisione effettiva usata per l'aggiornamento. */
bool q4_training_value(const char *text, bool learning_rate, double *out) {
    if (!text || !*text || !out) return false;
    char *end;
    errno = 0;
    double value = strtod(text, &end);
    if (errno || end == text || *end || !isfinite(value) || value < 0) return false;
    if (learning_rate && (value > FLT_MAX || (float)value <= 0)) return false;
    *out = value;
    return true;
}

/* I voti non possono migrare da una risposta all'altra. Anche una riga
 * con motivazione vuota, campi aggiuntivi o valori fuori scala è invalida. */
bool q4_rl_read_grade(const char *line, uint64_t expected, double *out) {
    char id[18], *end;
    snprintf(id, sizeof id, "%016llx\t", (unsigned long long)expected);
    if (strncmp(line, id, 17) || isspace((unsigned char)line[17])) return false;
    errno = 0;
    double value = strtod(line+17, &end);
    if (errno || end == line+17 || *end != '\t' || !isfinite(value) || fabs(value) > 1) return false;
    const char *why = end+1;
    if (strpbrk(why, "\t\r\n") || !why[strspn(why, " \f\v")]) return false;
    *out = value;
    return true;
}

/* Ogni ricompensa è confrontata con le altre dello stesso quesito.
 * La media esclude l'azione valutata, così il termine sottratto è
 * indipendente dalla scelta di quell'azione. Una frazione fissa del voto
 * assoluto riduce il peso della media. Si sceglie prima dei campioni e si
 * applica anche ai gruppi discordi, senza selezionare in base all'esito. */
bool q4_rl_mixed_advantages(const double *rewards, int n, double *out, double mix) {
    if (n < 2 || !(mix >= 0 && mix <= 1)) return false;
    double sum = 0;
    for (int i = 0; i < n; i++) {
        if (!isfinite(rewards[i]) || fabs(rewards[i]) > 1) return false;
        sum += rewards[i];
    }
    for (int i = 0; i < n; i++) {
        double relative = (n*rewards[i]-sum)/(n-1);
        out[i] = mix ? (1-mix)*relative + mix*rewards[i] : relative;
    }
    return true;
}

bool q4_rl_advantages(const double *rewards, int n, double *out) {
    return q4_rl_mixed_advantages(rewards, n, out, 0);
}

/* KL della politica iniziale rispetto alla proposta su uno stato.
 * Tutte le classi congelate hanno lo stesso rapporto di probabilità,
 * quindi il loro contributo è esatto anche dopo l'aggregazione. */
double q4_rl_kl(int k, const float *old, const float *next, float rest) {
    double a = rest, b = rest;
    for (int i = 0; i < k; i++) {
        if (old[i] > a) a = old[i];
        if (next[i] > b) b = next[i];
    }
    double x = exp(rest-a), y = exp(rest-b), diff = 0;
    for (int i = 0; i < k; i++) {
        double p = exp(old[i]-a);
        x += p;
        y += exp(next[i]-b);
        diff += p*((double)old[i]-next[i]);
    }
    return diff/x + (b-a) + log(y/x);
}

/* Consuma un campo non vuoto della cronologia. I marcatori sono
 * riservati: una risposta o una formula non possono aprire un altro turno. */
static const char *dialogue_next(const char *p) {
    if (!p || !strncmp(p, "@user\t", 6) || !strncmp(p, "@solve\t", 7) ||
        !strncmp(p, "@failed\t", 8)) return NULL;
    p += strspn(p, " \f\v");
    const char *end = strchr(p, '\t');
    return end && end != p ? end+1 : NULL;
}

/* Dopo il marcatore ci sono solo modalità ed enunciato. Un tentativo
 * respinto deve essere seguito da una correzione nello stesso turno. */
static const char *dialogue_call(const char *p) {
    if (strncmp(p, "decide\t", 7) && strncmp(p, "explain\t", 8) &&
        strncmp(p, "program\t", 8)) return NULL;
    return dialogue_next(dialogue_next(p));
}

/* La cronologia contiene i dati delle chiamate, mai i verdetti.
 * La sequenza dei tentativi termina con una sola chiamata risolutiva. */
int q4_dialogue_turns(const char *line) {
    if (!line || strpbrk(line, "\r\n")) return -1;
    if (!strchr(line, '\t')) return line[strspn(line, " \f\v")] ? 0 : -1;
    if (strncmp(line, "@dialogue\t", 10)) return -1;
    const char *p = line+10;
    int turns = 0;
    for (;;) {
        if (!strncmp(p, "@user\t", 6)) {
            p += 6;
            return turns && !strchr(p, '\t') && p[strspn(p, " \f\v")] ? turns : -1;
        }
        if (turns == INT_MAX || !(p = dialogue_next(p))) return -1;
        bool failed = !strncmp(p, "@failed\t", 8);
        while (!strncmp(p, "@failed\t", 8))
            if (!(p = dialogue_call(p+8))) return -1;
        if (!strncmp(p, "@solve\t", 7)) p = dialogue_call(p+7);
        else if (failed) return -1;
        if (!(p = dialogue_next(p))) return -1;
        turns++;
    }
}

/* Anche per le prove a storia fissata la riga deve finire con una
 * chiamata, mai con il verdetto, la risposta attesa o una seconda
 * chiamata. In caso di errore il testo originario resta disponibile. */
bool q4_extract_evidence(char *line, char **mode, char **statement) {
    if (!line || !mode || !statement || strpbrk(line, "\r\n")) return false;
    char *b = strrchr(line, '\t');
    if (!b || !b[1+strspn(b+1, " \f\v")]) return false;
    *b = 0;
    char *a = strrchr(line, '\t');
    if (!a || (strcmp(a+1, "decide") && strcmp(a+1, "explain") && strcmp(a+1, "program"))) {
        *b = '\t';
        return false;
    }
    *a = 0;
    if (q4_dialogue_turns(line) < 0) {
        *a = *b = '\t';
        return false;
    }
    *mode = a+1;
    *statement = b+1;
    return true;
}

/* Il primo esito può riguardare un'altra domanda, pur essendo accertato.
 * La chiave degli insiemi resta la stessa domanda con la sua storia.
 * Solo il marcatore esplicito separa i due tentativi, i cui esiti
 * devono ancora essere prodotti e controllati dal motore locale. */
bool q4_followup_fields(char *line, q4_adapter_phase phase, q4_evidence_fields *out) {
    q4_evidence_fields parts = { 0 };
    if (!line || !out || (phase != Q4_ADAPTER_ANSWER && phase != Q4_ADAPTER_REPAIR)) return false;
    if (q4_extract_evidence(line, &parts.mode, &parts.statement)) {
        *out = parts;
        return true;
    }
    if (phase != Q4_ADAPTER_ANSWER || strpbrk(line, "\r\n")) return false;
    char *tag = strstr(line, "\t@retry\t");
    q4_adapter_phase prior = Q4_ADAPTER_REPAIR;
    if (!tag) {
        tag = strstr(line, "\t@recheck\t");
        prior = Q4_ADAPTER_ANSWER;
    }
    if (!tag) return false;
    char *fields[4], *p = strchr(tag+1, '\t')+1;
    for (int i = 0; i < 3; i++) {
        fields[i] = p;
        p = strchr(p, '\t');
        if (!p || p == fields[i]+strspn(fields[i], " \f\v")) return false;
        p++;
    }
    fields[3] = p;
    if (strchr(fields[3], '\t') || !fields[3][strspn(fields[3], " \f\v")]) return false;
    for (int i = 0; i <= 2; i += 2)
        if (strncmp(fields[i], "decide\t", 7) && strncmp(fields[i], "program\t", 8) &&
            strncmp(fields[i], "explain\t", 8)) return false;
    size_t first_len = (size_t)(fields[2]-fields[1]-1);
    if (prior == Q4_ADAPTER_ANSWER && first_len == strlen(fields[3]) &&
        !memcmp(fields[1], fields[3], first_len)) return false;
    *tag = 0;
    if (q4_dialogue_turns(line) < 0) { *tag = '\t'; return false; }
    for (int i = 1; i < 4; i++) fields[i][-1] = 0;
    *out = (q4_evidence_fields){ fields[0], fields[1], fields[2], fields[3], prior };
    return true;
}

/* La revisione è un'etichetta del supervisore. Non compare fra i token
 * della domanda e non viene suggerita al modello durante il campionamento.
 * Un cambio di modalità sullo stesso enunciato non corregge la domanda. */
const char *q4_answer_target(const char *label, const char *previous, const char *target) {
    if (!label || !previous || !target || !target[strspn(target, " \f\v")]) return NULL;
    if (!strcmp(label, "text")) return label;
    if (strncmp(label, "revise-", 7) || !strcmp(previous, target)) return NULL;
    const char *mode = label+7;
    if (strcmp(mode, "decide") && strcmp(mode, "explain") && strcmp(mode, "program")) return NULL;
    return mode;
}

/* Il primo rigo è un indice per la lettura, non l'intero esito. Un rifiuto
 * del certificato può essere scritto dopo il verdetto. Conserviamo anche
 * il messaggio dello strumento su una sola riga, compresa nel calcolo
 * dell'identificativo da abbinare al voto del revisore. */
void q4_review_action(q4_buf *out, const q4_tool_result *result) {
    const char *text = result->text ? result->text : "";
    size_t n = strcspn(text, "\r\n");
    if (n > 512) {
        n = 512;
        while (n && ((unsigned char)text[n] & 0xc0) == 0x80) n--;
    }
    q4_buf_printf(out, "\nTOOL %s %.*s\nACTION_RECORD ", result->failed ? "error" : "result", (int)n, text);
    q4_json_quote(out, text);
}

#ifndef Q4_NO_MAIN

/* 5a. Supervisione delle chiamate a Quaerens.
 *
 * Il trasformatore quantizzato è congelato. Con il prefisso vero e i token
 * precedenti dell'assistente noti, h e i logit di base sono costanti. Un
 * aggiornamento di rango basso B A h impara sia l'apertura della chiamata
 * sia gli argomenti. La validazione non decide quali righe di B allenare.
 * Le altre righe restano nulle: la loro massa nella softmax si conserva
 * esattamente in un solo logaritmo per posizione. */
enum { SFT_R = Q4_SFT_RANK };
/* Una sequenza occupa righe consecutive da offset. Solo una sequenza
 * scartata indica il turno scelto a cui confrontarsi. Il turno positivo
 * apre la lista delle alternative. Gli indici restano validi anche se
 * la lettura di un altro esempio sposta il vettore dei turni. */
typedef struct {
    q4_tokens seq;
    int start, offset, preferred, choice;
    int failed_start, failed_length;
    int next_negative, alternatives, forks, next_context;
    bool new_fork;
    char *prompt;
    char *evidence;
    char *tool_record;
    q4_buf history;
    int last_claim;
    bool decide_explains;
    double reference;
} sft_turn;

typedef struct {
    int y, first;
    float rest, target, largest;
} sft_label;

typedef struct {
    int d, v, k, count, train, n;
    q4_adapter_phase phase;
    int *map;
    sft_turn *turn;
    sft_label *labels;
    float *h, *base;
} sft_data;

static void *sft_alloc(size_t count, size_t width) {
    void *p = calloc(count, width);
    if (!p) q4_die("SFT allocation failed");
    return p;
}

/* La stessa serializzazione della conversazione, compresi i token speciali.
 * Confrontiamo anche gli argomenti riletti dal parser usato in esecuzione. */
static void sft_target(const q4_vocab *v, const char *mode, const char *text, q4_tokens *seq, q4_tool_call *call) {
    if (!strcmp(mode, "text")) {
        if (call) q4_die("a tool statement is required before the answer");
        q4_chat_text(v, text, seq);
    } else {
        if (strcmp(mode, "explain") && strcmp(mode, "decide") && strcmp(mode, "program"))
            q4_die("unknown SFT target mode: %s", mode);
        q4_buf body = { 0 };
        q4_buf_printf(&body, "\n<function=quaerens>\n<parameter=mode>\n%s\n</parameter>\n"
                      "<parameter=statement>\n%s\n</parameter>\n</function>\n", mode, text);
        char err[256];
        q4_tool_call c = { 0 };
        if (!q4_tool_call_parse(body.s, body.n, &c, err, sizeof err) || c.n_args != 2 ||
            strcmp(c.name, "quaerens") || !q4_tool_arg(&c, "mode") || !q4_tool_arg(&c, "statement") ||
            strcmp(q4_tool_arg(&c, "mode"), mode) || strcmp(q4_tool_arg(&c, "statement"), text))
            q4_die("SFT call did not round-trip");
        if (call) *call = c;
        else q4_tool_call_free(&c);
        append(v, "<tool_call>", seq);
        q4_chat_text(v, body.s, seq);
        append(v, "</tool_call>", seq);
        q4_buf_free(&body);
    }
    append(v, "<|im_end|>", seq);
}

/* Il file contiene la chiamata e mai il verdetto. Lo si ricava eseguendo
 * il motore locale con la stessa politica del primo passo della chat.
 * La risposta dello strumento entra solo nel contesto. */
static void sft_evidence(const q4_vocab *v, sft_turn *t, q4_tools *tools, const char *mode, const char *statement,
                         q4_adapter_phase phase, const char *next_mode, const char *next_statement,
                         bool record) {
    q4_tool_call call = { 0 };
    int begin = t->seq.n;
    sft_target(v, mode, statement, &t->seq, &call);
    if (phase == Q4_ADAPTER_REPAIR && next_mode && strcmp(next_mode, "text")) {
        t->failed_start = begin;
        t->failed_length = t->seq.n-begin;
    }
    if (!tools->quaerens[0]) {
        char err[256];
        if (!q4_tools_init(tools, ".", err, sizeof err)) q4_die("%s", err);
        if (!q4_quaerens_find(tools->quaerens)) q4_die("answer training needs the local Quaerens tool");
    }
    q4_tool_result result = { 0 };
    q4_tool_run(tools, &call, &result);
    if (result.failed || !result.text || q4_followup_phase(&tools->claims, t->last_claim) != phase)
        q4_die("training requires one %s Quaerens result for %s: %.180s",
               phase == Q4_ADAPTER_REPAIR ? "UNSUPPORTED" : "established",
               statement, result.text ? result.text : result.note);
    q4_quaerens_observe(tools, mode, &result);
    q4_chat_close_assistant(v, &t->seq);
    q4_chat_begin(v, "tool", &t->seq);
    q4_buf payload = { 0 };
    q4_buf_puts(&payload, result.text);
    q4_chat_result_text(v, &payload, &t->seq);
    q4_buf_free(&payload);
    q4_chat_end(v, "tool", &t->seq);
    q4_chat_open_assistant(v, Q4_EFFORT_OFF, &t->seq);
    t->start = t->seq.n;
    /* Anche il revisore deve vedere l'enunciato effettivo, non soltanto
     * il verdetto. Una chiamata successiva conserva la numerazione. */
    t->last_claim = tools->claims.last;
    const q4_claim *claim = q4_claims_find(&tools->claims, t->last_claim);
    q4_buf evidence = { 0 };
    q4_buf_printf(&evidence, "[Q%d] %s %s\nVERDICT %s", claim->id, mode, claim->statement, claim->verdict);
    t->evidence = q4_buf_take(&evidence);
    /* Il verdetto breve non elenca tutti i controlli accessori. Nei soli
     * campioni da rivedere conserviamo anche il messaggio dello strumento.
     * Una riga JSON impedisce di confonderne le righe con nuovi campioni. */
    if (record) {
        q4_buf message = { 0 };
        q4_json_quote(&message, result.text);
        t->tool_record = q4_buf_take(&message);
    }
    q4_tool_result_free(&result);
    q4_tool_call_free(&call);
    /* Eseguiamo anche la correzione positiva. Il secondo esito resta fuori
     * dal prefisso, altrimenti il modello vedrebbe in anticipo il risultato
     * della propria azione. La fedeltà all'intento è compito del revisore. */
    if (next_mode && strcmp(next_mode, "text")) {
        q4_tool_call retry = { 0 };
        q4_tool_result checked = { 0 };
        q4_tokens tmp = { 0 };
        sft_target(v, next_mode, next_statement, &tmp, &retry);
        q4_tokens_free(&tmp);
        q4_tool_run(tools, &retry, &checked);
        if (checked.failed || !checked.text || !q4_answer_ready(&tools->claims, t->last_claim))
            q4_die("repair target has no established Quaerens result for %s: %.180s",
                   next_statement, checked.text ? checked.text : checked.note);
        q4_tool_result_free(&checked);
        q4_tool_call_free(&retry);
    }
}

/* La riga è già validata. Il cursore lavora su una copia per conservare
 * intatta la chiave dell'esempio e la domanda mostrata al revisore. */
static char *sft_field(char **cursor) {
    char *value = *cursor, *end = strchr(value, '\t');
    if (!end) q4_die("incomplete dialogue record");
    *end = 0;
    *cursor = end+1;
    return value;
}

/* Una chiamata precedente si riesegue davvero: domanda, strumento,
 * esito e risposta hanno gli stessi ruoli della chat. Le etichette
 * cominciano dopo l'ultima domanda. La numerazione dei risultati resta
 * progressiva anche se cambia il turno sottoposto a supervisione. */
static void sft_prompt(const q4_vocab *v, const char *line, sft_turn *t, q4_tools *tools, bool review) {
    int turns = q4_dialogue_turns(line);
    if (turns < 0) q4_die("expected a message or @dialogue with prior exchanges and @user before the final message");
    t->prompt = strdup(line);
    char *copy = turns ? strdup(line+10) : NULL;
    if (!t->prompt || (turns && !copy)) q4_die("out of memory");
    char *p = copy;
    for (int i = 0; ; i++) {
        const char *user = i < turns ? sft_field(&p) : turns ? p+6 : line;
        q4_quaerens_begin(tools);
        q4_chat_begin(v, "user", &t->seq);
        q4_chat_text(v, user, &t->seq);
        q4_chat_end(v, "user", &t->seq);
        q4_chat_open_assistant(v, Q4_EFFORT_OFF, &t->seq);
        if (i == turns) break;
        while (!strncmp(p, "@failed\t", 8) || !strncmp(p, "@solve\t", 7)) {
            bool failed = !strncmp(p, "@failed\t", 8);
            p += failed ? 8 : 7;
            const char *mode = sft_field(&p);
            const char *statement = sft_field(&p);
            sft_evidence(v, t, tools, mode, statement, failed ? Q4_ADAPTER_REPAIR : Q4_ADAPTER_ANSWER,
                         NULL, NULL, review);
            if (review) q4_buf_printf(&t->history, "HISTORY_RECORD %s\n", t->tool_record);
            free(t->tool_record);
            free(t->evidence);
            t->tool_record = t->evidence = NULL;
            if (!failed) break;
        }
        sft_target(v, "text", sft_field(&p), &t->seq, NULL);
        q4_chat_close_assistant(v, &t->seq);
    }
    free(copy);
    t->start = t->seq.n;
}

/* La chiave tra insiemi è il messaggio con la sua storia. Cambiare la
 * formula proposta non permette di riusare lo stesso caso in validazione. */
static q4_evidence_fields sft_extract_call(char *line, q4_adapter_phase phase) {
    q4_evidence_fields fields = { 0 };
    if (phase != Q4_ADAPTER_CALL && !q4_followup_fields(line, phase, &fields))
        q4_die("expected a message or dialogue with Quaerens evidence for the selected phase");
    return fields;
}

/* Nella risposta successiva a una correzione, anche la prima chiamata e
 * il suo rifiuto fanno parte del contesto, mai del bersaglio. La seconda
 * chiamata deve ottenere un nuovo esito accertato nel turno corrente. */
static void sft_context(const q4_vocab *v, const char *line, sft_turn *t, q4_adapter_phase phase,
                        q4_evidence_fields fields, const char *next_mode, const char *next_statement, bool review) {
    q4_tools tools = { .quaerens_only = true };
    sft_prompt(v, line, t, &tools, review);
    if (fields.prior_mode) {
        sft_evidence(v, t, &tools, fields.prior_mode, fields.prior_statement, fields.prior_phase, NULL, NULL, review);
        const char *kind = fields.prior_phase == Q4_ADAPTER_REPAIR ? "RETRY" : "RECHECK";
        if (review) q4_buf_printf(&t->history, "%s_EVIDENCE %s\n%s_RECORD %s\n", kind, t->evidence, kind, t->tool_record);
        free(t->evidence);
        free(t->tool_record);
        t->tool_record = t->evidence = NULL;
    }
    if (fields.mode)
        sft_evidence(v, t, &tools, fields.mode, fields.statement, phase, next_mode, next_statement, review);
    t->decide_explains = tools.decide_explains;
    q4_claims_clear(&tools.claims);
}

/* Una continuazione sbagliata può condividere con un'altra il primo
 * errore. Entrambe contano per il confronto delle sequenze complete.
 * La scelta locale, invece, vede lo stesso stato e gli stessi due token
 * e deve ricevere un solo contributo per quel bivio. */
static void sft_link_alternative(sft_data *ds, int index, const char *path, int line) {
    sft_turn *neg = &ds->turn[index], *pos = &ds->turn[neg->preferred];
    if (pos->start != neg->start)
        q4_die("different tool evidence in preference pair at %s:%d", path, line);
    neg->choice = q4_sft_fork(pos->seq, neg->seq, neg->start);
    if (neg->choice < 0)
        q4_die("preference replies need identical context and a distinct token at %s:%d", path, line);
    neg->new_fork = true;
    int at = neg->start+neg->choice;
    for (int i = pos->next_negative; i >= 0; i = ds->turn[i].next_negative) {
        const sft_turn *previous = &ds->turn[i];
        if (previous->choice != neg->choice || previous->seq.data[at] != neg->seq.data[at]) continue;
        if (previous->seq.n == neg->seq.n &&
            !memcmp(previous->seq.data+at, neg->seq.data+at, (size_t)(neg->seq.n-at)*sizeof(*neg->seq.data)))
            q4_die("duplicate rejected reply at %s:%d", path, line);
        neg->new_fork = false;
    }
    neg->next_negative = pos->next_negative;
    pos->next_negative = index;
    pos->alternatives++;
    pos->forks += neg->new_fork;
}

/* Le risposte scartate devono avere un bersaglio positivo con lo stesso
 * ingresso, senza coincidere con esso. Non introducono nuovi pesi. */
typedef enum { SFT_POSITIVE, SFT_REJECTED, SFT_VALIDATION } sft_split;
static void sft_read(sft_data *ds, const q4_vocab *v, const char *path, sft_split split, int match_from) {
    const bool training = split == SFT_POSITIVE;
    FILE *f = fopen(path, "r");
    if (!f) q4_die("cannot open %s", path);
    char *line = NULL;
    size_t cap = 0;
    int begin = ds->count;
    ssize_t len;
    while ((len = getline(&line, &cap, f)) >= 0) {
        if ((size_t)len != strlen(line)) q4_die("NUL in %s", path);
        if (len && line[len-1] == '\n') line[--len] = 0;
        if (len && line[len-1] == '\r') line[--len] = 0;
        char *b = strrchr(line, '\t');
        if (b) *b++ = 0;
        char *a = strrchr(line, '\t');
        if (!a || a == line || !b || !a[1] || !*b || strchr(b, '\r'))
            q4_die("expected prompt, mode and target at %s:%d", path, ds->count - begin + 1);
        *a++ = 0;
        q4_evidence_fields fields = sft_extract_call(line, ds->phase);
        /* Le alternative negative si serializzano senza eseguirle.
         * Una nuova chiamata positiva richiede invece revisione esplicita
         * e controllo autonomo, anche quando il primo esito era valido. */
        const char *mode = a;
        if (ds->phase == Q4_ADAPTER_ANSWER && split != SFT_REJECTED) {
            mode = q4_answer_target(a, fields.statement, b);
            if (!mode) q4_die("after-tool targets require text or a distinct reviewed revision at %s:%d",
                              path, ds->count-begin+1);
        }
        /* La separazione fra insiemi riguarda la domanda intera. Dentro
         * lo stesso insieme due esiti diversi possono invece richiedere
         * azioni opposte: rispondere o correggere la chiamata. Si associa
         * ogni scarto al solo contesto osservato a cui appartiene. */
        sft_turn incoming = { .offset = ds->n, .preferred = -1, .next_negative = -1 };
        sft_context(v, line, &incoming, ds->phase, fields, split == SFT_REJECTED ? NULL : mode, b, false);
        int match = -1;
        int candidates = split == SFT_REJECTED ? begin : ds->count;
        for (int i = 0; i < candidates; i++) {
            if (strcmp(line, ds->turn[i].prompt)) continue;
            if (split == SFT_VALIDATION && i < begin)
                q4_die("duplicate SFT prompt across splits in %s", path);
            if (i < match_from) q4_die("rejected reply belongs to a different split at %s:%d", path, ds->count-begin+1);
            if (!q4_same_context(ds->turn[i].seq, ds->turn[i].start, incoming.seq, incoming.start)) continue;
            if (split != SFT_REJECTED) q4_die("duplicate SFT prompt in %s", path);
            match = i;
            break;
        }
        if (split == SFT_REJECTED && match < 0)
            q4_die("rejected reply has no %s prompt at %s:%d", match_from ? "validation" : "training",
                   path, ds->count - begin + 1);
        if (ds->count == INT_MAX) q4_die("too many SFT turns");
        ds->turn = realloc(ds->turn, (size_t)(ds->count+1)*sizeof(*ds->turn));
        if (!ds->turn) q4_die("out of memory");
        sft_turn *t = &ds->turn[ds->count++];
        *t = incoming;
        t->preferred = match;
        sft_target(v, mode, b, &t->seq, NULL);
        if (match >= 0) sft_link_alternative(ds, ds->count-1, path, ds->count-begin);
        for (int j = t->start; j < t->seq.n; j++) {
            int id = t->seq.data[j];
            if (id < 0 || id >= ds->v || ds->n == INT_MAX) q4_die("invalid SFT sequence");
            if (training && ds->map[id] < 0) ds->map[id] = ds->k++;
            ds->n++;
        }
    }
    if (ferror(f) || ds->count == begin) q4_die("empty or unreadable SFT file: %s", path);
    free(line);
    fclose(f);
    if (training) ds->train = ds->n;
}

/* Campionamento dei frammenti GGUF per evitare scambi accidentali di modello.
 * Il prefisso e tutto il contenuto dell'adattatore sono controllati per intero. */
static uint64_t sft_hash(uint64_t h, const void *buf, size_t n) {
    const unsigned char *p = buf;
    while (n--) h = (h ^ *p++) * UINT64_C(1099511628211);
    return h;
}

static uint64_t sft_key(const q4_model *m, q4_tokens p) {
    uint64_t h = sft_hash(UINT64_C(14695981039346656037), p.data, (size_t)p.n*sizeof(*p.data));
    for (int i = 0; i < m->n_shard; i++) {
        const q4_shard *s = &m->shard[i];
        h = sft_hash(h, &s->map_size, sizeof(s->map_size));
        size_t size = s->map_size < 4096 ? s->map_size : 4096;
        for (size_t j = 0; j <= 32; j++)
            h = sft_hash(h, s->map + (s->map_size-size)*j/32, size);
    }
    return h;
}

/* Manteniamo le chiavi esistenti. A parità di modello e rango la chiave
 * impedisce di caricare una proiezione nella fase sbagliata. */
static uint64_t sft_phase_key(const q4_model *m, q4_tokens p, q4_adapter_phase phase) {
    uint64_t key = sft_key(m, p);
    static const char tag[] = "quaerens-answer-v2";
    static const char retry[] = "quaerens-repair-v1";
    if (phase == Q4_ADAPTER_ANSWER) return sft_hash(key, tag, sizeof tag);
    if (phase == Q4_ADAPTER_REPAIR) return sft_hash(key, retry, sizeof retry);
    if (phase != Q4_ADAPTER_CALL) q4_die("invalid training phase");
    return key;
}

/* Per confrontare due politiche si può ripetere l'ottimizzazione sugli
 * stessi stati del trasformatore congelato. L'adattatore agisce soltanto
 * dopo questi stati. Valgono anche i logit raccolti se coincidono le
 * righe attive, nel medesimo ordine. Ogni altro caso richiede una nuova
 * raccolta. La firma rileva scambi accidentali, non è autenticazione. */
static uint64_t sft_feature_key(const sft_data *ds, const q4_model *m, q4_tokens prefix,
                                const q4_session_params *sp, int chunk, bool gpu) {
    uint64_t config[] = { 1, sizeof(sft_label), ds->d, ds->v, ds->k, ds->n,
                          ds->count, ds->train, chunk, sp->n_ctx, sp->n_batch,
                          sp->force_dense, sp->force_qsa, gpu };
    uint64_t key = sft_hash(sft_phase_key(m, prefix, ds->phase), config, sizeof config);
    key = sft_hash(key, ds->map, (size_t)ds->v*sizeof(*ds->map));
    for (int i = 0; i < ds->count; i++) {
        const sft_turn *t = &ds->turn[i];
        int fields[] = { t->start, t->seq.n, t->preferred };
        key = sft_hash(key, fields, sizeof fields);
        key = sft_hash(key, t->seq.data, (size_t)t->seq.n*sizeof(*t->seq.data));
    }
    return key;
}

/* La dimensione di ogni blocco si ricava dai dati correnti, mai dal file.
 * La pubblicazione con link evita di rimpiazzare un file preesistente o
 * mostrare un file parziale a un secondo addestramento. */
static bool sft_features_file(sft_data *ds, const char *path, uint64_t key, bool save) {
    uint64_t header[] = { UINT64_C(0x5134534654460001), key };
    void *blocks[] = { header, ds->labels, ds->h, ds->base };
    const size_t sizes[] = { sizeof header, (size_t)ds->n*sizeof(*ds->labels),
                             (size_t)ds->n*ds->d*sizeof(float), (size_t)ds->n*ds->k*sizeof(float) };
    FILE *f;
    char *tmp = NULL;
    if (save) {
        tmp = sft_alloc(strlen(path)+8, 1);
        sprintf(tmp, "%s.XXXXXX", path);
        int fd = mkstemp(tmp);
        if (fd < 0) q4_die("cannot create SFT cache beside %s", path);
        f = fdopen(fd, "wb");
        if (!f) { close(fd); unlink(tmp); q4_die("cannot write SFT cache"); }
    } else {
        f = fopen(path, "rb");
        if (!f && errno == ENOENT) return false;
        if (!f) q4_die("cannot read SFT cache: %s", path);
    }
    uint64_t hash = key, stored;
    bool ok = true;
    for (size_t i = 0; ok && i < sizeof sizes/sizeof *sizes; i++) {
        ok = save ? fwrite(blocks[i], sizes[i], 1, f) == 1 : fread(blocks[i], sizes[i], 1, f) == 1;
        if (ok && !i) ok = header[0] == UINT64_C(0x5134534654460001) && header[1] == key;
        if (ok) hash = sft_hash(hash, blocks[i], sizes[i]);
    }
    if (ok) ok = save ? fwrite(&hash, sizeof hash, 1, f) == 1 :
        fread(&stored, sizeof stored, 1, f) == 1 && hash == stored && fgetc(f) == EOF && !ferror(f);
    if (fclose(f)) ok = false;
    if (save) {
        if (ok && link(tmp, path)) ok = false;
        unlink(tmp);
        free(tmp);
        if (!ok) q4_die("cannot publish SFT cache: %s", path);
    } else {
        if (!ok) q4_die("incompatible or damaged SFT cache: %s", path);
        int row = 0;
        for (int i = 0; i < ds->count; i++) {
            const sft_turn *t = &ds->turn[i];
            for (int j = t->start; j < t->seq.n; j++, row++) {
                const sft_label *e = &ds->labels[row];
                if (e->y != ds->map[t->seq.data[j]] || e->first != (j == t->start))
                    q4_die("misaligned SFT cache at turn %d", i+1);
            }
        }
    }
    fprintf(stderr, "SFT frozen features %s %s\n", save ? "saved to" : "loaded from", path);
    return true;
}

/* Si può visitare subito ogni alternativa dopo la risposta preferita.
 * La posizione di scrittura resta quella originale: l'ordine di visita
 * non cambia le righe del file, la normalizzazione o i lotti di Adam. */
static int *sft_prompt_order(const sft_data *ds) {
    int *order = sft_alloc(ds->count, sizeof(int));
    int count = 0;
    for (int i = 0; i < ds->count; i++) {
        const sft_turn *pos = &ds->turn[i];
        if (pos->preferred >= 0) continue;
        order[count++] = i;
        for (int j = pos->next_negative; j >= 0; j = ds->turn[j].next_negative) {
            const sft_turn *neg = &ds->turn[j];
            if (neg->preferred != i || !q4_same_context(pos->seq,pos->start,neg->seq,neg->start))
                q4_die("inconsistent SFT alternative context");
            order[count++] = j;
        }
    }
    if (count != ds->count) q4_die("incomplete SFT alternative order");
    return order;
}

/* La marca finisce prima dell'ultimo token della domanda: a quel token
 * corrispondono i primi logit supervisionati. Nessun token della risposta
 * preferita entra nello stato di partenza di un'alternativa. */
static void sft_collect(sft_data *ds, q4_session *s, q4_tokens p, int chunk,
                        const char *cache, uint64_t key, bool share) {
    ds->labels = sft_alloc(ds->n, sizeof(sft_label));
    ds->base = sft_alloc(ds->n, (size_t)ds->k*sizeof(float));
    ds->h = sft_alloc(ds->n, (size_t)ds->d*sizeof(float));
    if (cache && sft_features_file(ds, cache, key, false)) return;
    if (!s) q4_die("SFT replay requires an existing matching feature cache");
    float *logits = sft_alloc(chunk, (size_t)ds->v*sizeof(float));
    char path[PATH_MAX];
    if (!q4_temp_pattern(path, sizeof path, "q4-sft-XXXXXX")) q4_die("invalid temporary directory for SFT");
    int fd = mkstemp(path);
    if (fd < 0) q4_die("cannot create SFT prefix cache");
    close(fd);
    if (!q4_session_eval(s, p.data, p.n, 0, NULL, NULL) || !q4_session_save(s, path, 0)) {
        unlink(path);
        q4_die("cannot store SFT prefix");
    }
    int *order = share ? sft_prompt_order(ds) : NULL;
    int collected = 0, reused = 0;
    for (int i = 0; i < ds->count; i++) {
        int index = share ? order[i] : i;
        sft_turn t = ds->turn[index];
        int row = t.offset;
        if (share && t.preferred >= 0) {
            if (!q4_session_rewind_prompt(s)) {
                unlink(path);
                q4_die("cannot restore SFT prompt for alternative %d", index+1);
            }
            reused++;
        } else if ((i && !q4_session_load(s, path, 0)) ||
                   !q4_session_eval(s, t.seq.data, t.start-1, 0, NULL, NULL) ||
                   (share && t.alternatives && !q4_session_mark_prompt(s))) {
            unlink(path);
            q4_die("SFT prompt failed at turn %d", index+1);
        }
        for (int j = t.start; j < t.seq.n;) {
            int n = t.seq.n-j < chunk ? t.seq.n-j : chunk;
            if (!q4_session_features(s, t.seq.data+j-1, n, n, logits, ds->h+(size_t)row*ds->d)) {
                unlink(path);
                q4_die("SFT teacher forcing failed at turn %d", index+1);
            }
            for (int r = 0; r < n; r++, j++, row++) {
                float *l = logits+(size_t)r*ds->v;
                int id = t.seq.data[j];
                sft_label *e = &ds->labels[row];
                *e = (sft_label){ .y = ds->map[id], .first = j == t.start, .target = l[id], .largest = -INFINITY };
                for (int a = 0; a < ds->v; a++) {
                    if (ds->map[a] >= 0) ds->base[(size_t)row*ds->k+ds->map[a]] = l[a];
                    else if (l[a] > e->largest) e->largest = l[a];
                }
                double mass = 0;
                for (int a = 0; a < ds->v; a++)
                    if (ds->map[a] < 0) mass += expf(l[a]-e->largest);
                e->rest = mass ? e->largest + log(mass) : -INFINITY;
            }
        }
        collected += row-t.offset;
        if (!i || (i+1)%10 == 0 || i+1 == ds->count)
            fprintf(stderr, "SFT frozen features %d/%d, %d target tokens\n", i+1, ds->count, collected);
    }
    unlink(path);
    if (share) fprintf(stderr, "SFT shared prompts=%d fresh=%d\n", reused, ds->count-reused);
    free(order);
    free(logits);
    if (cache) sft_features_file(ds, cache, key, true);
}

static double sft_weighted(const sft_data *ds, int row, const float *ab, float *work,
                           float *grad, bool *hit, double weight) {
    const sft_label e = ds->labels[row];
    return q4_sft_weighted_loss(ds->d, ds->k, ds->h+(size_t)row*ds->d, ds->base+(size_t)row*ds->k,
                               e.y, e.target, e.rest, e.largest, ab, work, grad, hit, weight);
}

static double sft_loss(const sft_data *ds, int row, const float *ab, float *work, float *grad, bool *hit) {
    return sft_weighted(ds, row, ab, work, grad, hit, 1);
}

/* La supervisione riguarda solo la prima posizione della risposta
 * positiva. Anche qui una singola chiamata è un'etichetta, non un voto. */
static double sft_route(const sft_data *ds, int row, int tool, const float *ab, float *work,
                        float *grad, double weight, double *gap) {
    const sft_label e = ds->labels[row];
    double loss = q4_sft_route_loss(ds->d, ds->k, ds->h+(size_t)row*ds->d,
                                   ds->base+(size_t)row*ds->k, tool, e.y == tool,
                                   e.rest, e.largest, ab, work, grad, weight, gap);
    if (!isfinite(loss)) q4_die("invalid SFT tool decision at token %d", row);
    return loss;
}

/* All'interno di un solo insieme, raggruppiamo le risposte positive
 * per domanda e storia. Due liste per domanda separano le azioni.
 * La memoria resta lineare: le coppie si attraversano senza copiarle.
 * Le risposte scartate non entrano mai in queste liste. */
typedef struct {
    const char *prompt;
    int head[2], count[2];
} sft_context_group;

static sft_context_group *sft_context_groups(sft_data *ds, int first, int end, int tool, int *n) {
    *n = 0;
    if (ds->phase != Q4_ADAPTER_ANSWER || tool < 0 || tool >= ds->v || ds->map[tool] < 0)
        return NULL;
    sft_context_group *group = sft_alloc(end-first, sizeof(*group));
    int total = 0;
    for (int i = first; i < end; i++) {
        sft_turn *t = &ds->turn[i];
        int j = 0;
        while (j < total && strcmp(t->prompt, group[j].prompt)) j++;
        if (j == total) {
            group[j].prompt = t->prompt;
            group[j].head[0] = group[j].head[1] = -1;
            total++;
        }
        int action = t->seq.data[t->start] == tool;
        t->next_context = group[j].head[action];
        group[j].head[action] = i;
        group[j].count[action]++;
    }
    for (int i = 0; i < total; i++)
        if (group[i].count[0] && group[i].count[1]) group[(*n)++] = group[i];
    return group;
}

static q4_route_input sft_opening(const sft_data *ds, int i) {
    int row = ds->turn[i].offset;
    return (q4_route_input){ ds->h+(size_t)row*ds->d, ds->base+(size_t)row*ds->k,
                             ds->labels[row].rest, ds->labels[row].largest };
}

typedef struct { long long pairs, ordered, both; } sft_context_counts;

/* Qui colleghiamo gli scarti, mentre il confronto degli esiti collega
 * solo le risposte positive. Le due liste usano nodi disgiunti.
 * Serve l'intera risposta scambiata in entrambe le direzioni, non
 * soltanto due token uguali per caso. Un gruppo per coppia di risposte
 * mantiene lineare la memoria quando più domande hanno lo stesso esito. */
static bool sft_equal_reply(const sft_turn *a, const sft_turn *b) {
    return q4_same_reply(a->seq, a->start, b->seq, b->start);
}

static sft_context_group *sft_swaps(sft_data *ds, int first, int end, int *n) {
    *n = 0;
    if (first == end) return NULL;
    sft_context_group *groups = sft_alloc(end-first, sizeof(*groups));
    int total = 0;
    for (int i = first; i < end; i++) {
        sft_turn *a = &ds->turn[i];
        const sft_turn *p = &ds->turn[a->preferred];
        int j = 0, side = 0;
        for (; j < total; j++) {
            const sft_turn *b = &ds->turn[groups[j].head[0]], *q = &ds->turn[b->preferred];
            if (sft_equal_reply(a,b) && sft_equal_reply(p,q)) break;
            if (sft_equal_reply(a,q) && sft_equal_reply(p,b)) { side = 1; break; }
        }
        if (j == total) groups[total++] = (sft_context_group){ .head = {-1,-1} };
        a->next_context = groups[j].head[side];
        groups[j].head[side] = i;
        groups[j].count[side]++;
    }
    for (int j = 0; j < total; j++)
        if (groups[j].count[1]) groups[(*n)++] = groups[j];
    return groups;
}

static q4_choice_input sft_swap_input(const sft_data *ds, int i) {
    const sft_turn *neg = &ds->turn[i], *pos = &ds->turn[neg->preferred];
    int at = pos->offset+neg->choice;
    const sft_label a = ds->labels[at], b = ds->labels[neg->offset+neg->choice];
    return (q4_choice_input){ ds->h+(size_t)at*ds->d, ds->base+(size_t)at*ds->k,
                              a.y, b.y, a.target, b.target };
}

static double sft_swap_group(const sft_data *ds, const sft_context_group *group,
                             const float *ab, float *work, float *grad, double weight,
                             sft_context_counts *counts) {
    double sum = 0, pairs = (double)group->count[0]*group->count[1];
    for (int a = group->head[0]; a >= 0; a = ds->turn[a].next_context) {
        for (int b = group->head[1]; b >= 0; b = ds->turn[b].next_context) {
            double margin;
            bool both;
            double loss = q4_swap_loss(ds->d, ds->k, sft_swap_input(ds,a), sft_swap_input(ds,b),
                                        ab, work, grad, weight/pairs, &margin, &both);
            if (!isfinite(loss)) q4_die("invalid reciprocal preference at rows %d and %d", a+1, b+1);
            sum += loss;
            if (counts) {
                counts->pairs++;
                counts->ordered += margin > 0;
                counts->both += both;
            }
        }
    }
    return sum/pairs;
}

static void sft_swap_report(const sft_data *ds, const sft_context_group *groups, int n,
                            const float *ab, float *work, const char *set) {
    if (!n) return;
    sft_context_counts c = { 0 };
    double sum = 0;
    for (int i = 0; i < n; i++)
        sum += sft_swap_group(ds,&groups[i],ab,work,NULL,0,&c);
    fprintf(stderr, " %s_swap_loss=%.6f %s_swap_order=%lld/%lld %s_swap_both=%lld/%lld",
            set, sum/n, set, c.ordered, c.pairs, set, c.both, c.pairs);
}

static double sft_group_loss(const sft_data *ds, const sft_context_group *group, int tool,
                             const float *ab, float *work, float *grad, double weight,
                             sft_context_counts *counts) {
    double sum = 0, pairs = (double)group->count[0]*group->count[1];
    for (int a = group->head[1]; a >= 0; a = ds->turn[a].next_context) {
        for (int b = group->head[0]; b >= 0; b = ds->turn[b].next_context) {
            double margin;
            bool both;
            double loss = q4_evidence_loss(ds->d, ds->k, tool, sft_opening(ds,a), sft_opening(ds,b),
                                            ab, work, grad, weight/pairs, &margin, &both);
            if (!isfinite(loss)) q4_die("invalid evidence contrast at turns %d and %d", a+1, b+1);
            sum += loss;
            if (counts) {
                counts->pairs++;
                counts->ordered += margin > 0;
                counts->both += both;
            }
        }
    }
    return sum/pairs;
}

static void sft_group_report(const sft_data *ds, const sft_context_group *group, int count,
                             int tool, const float *ab, float *work) {
    if (!count) return;
    sft_context_counts c = { 0 };
    double total = 0;
    for (int i = 0; i < count; i++)
        total += sft_group_loss(ds, &group[i], tool, ab, work, NULL, 0, &c);
    fprintf(stderr, " evidence_loss=%.6f evidence_order=%lld/%lld evidence_both=%lld/%lld",
            total/count, c.ordered, c.pairs, c.both, c.pairs);
}

/* Sommiamo le log-verosimiglianze di tutta la risposta, incluso il
 * terminatore. Ogni alternativa usa i propri stati dopo il bivio. */
static double sft_sequence_loss(const sft_data *ds, const sft_turn *t, const float *ab, float *work, float *grad) {
    double sum = 0;
    int rows = t->seq.n - t->start;
    for (int i = 0; i < rows; i++) sum += sft_loss(ds, t->offset+i, ab, work, grad, NULL);
    return sum;
}

/* Confronto fuori campione. Con lo stesso contesto si misura il logaritmo
 * del rapporto tra le probabilità di due risposte intere, terminatore
 * compreso. La lunghezza conta. Né il gradiente né la scelta dell'epoca
 * vedono questa statistica. Non si presume che la prima risposta generata
 * sia una delle due alternative. */
static void sft_compare(const sft_data *ds, int first, const float *ab, float *work) {
    int wins = 0, ties = 0, groups = 0, all = 0;
    int forks = 0, local_wins = 0, local_ties = 0, local_all = 0;
    double total = 0;
    for (int i = first; i < ds->count; i++) {
        if (ds->turn[i].next_negative >= 0) continue;
        const sft_turn *pos = &ds->turn[ds->turn[i].preferred];
        double chosen = sft_sequence_loss(ds, pos, ab, work, NULL);
        bool above_all = true, local_above_all = true;
        for (int j = pos->next_negative; j >= 0; j = ds->turn[j].next_negative) {
            double gap = sft_sequence_loss(ds, &ds->turn[j], ab, work, NULL) - chosen;
            if (!isfinite(gap)) q4_die("nonfinite validation preference");
            wins += gap > 0;
            ties += gap == 0;
            total += gap;
            if (gap <= 0) above_all = false;
            /* Il rapporto sulle risposte intere dipende anche dalla lunghezza
             * e dalla facilità di copiare il testo successivo. Qui isoliamo
             * la scelta prima che le storie divergano, una volta per bivio. */
            const sft_turn *neg = &ds->turn[j];
            if (!neg->new_fork) continue;
            int row = pos->offset+neg->choice;
            sft_label a = ds->labels[row], b = ds->labels[neg->offset+neg->choice];
            float z[Q4_SFT_RANK];
            sft_logits(ds->d, ds->k, ds->h+(size_t)row*ds->d, ds->base+(size_t)row*ds->k, ab, work, z);
            double margin = q4_sft_fork_margin(work, ds->k, a.y, a.target, b.y, b.target);
            if (!isfinite(margin)) q4_die("nonfinite validation choice");
            forks++;
            local_wins += margin > 0;
            local_ties += margin == 0;
            if (margin <= 0) local_above_all = false;
        }
        groups++;
        all += above_all;
        local_all += local_above_all;
    }
    int n = ds->count-first;
    if (n) fprintf(stderr, " valid_preferred=%d/%d pair_ties=%d mean_log_ratio=%.6f", wins, n, ties, total/n);
    if (groups < n) fprintf(stderr, " valid_above_all=%d/%d", all, groups);
    if (forks) fprintf(stderr, " valid_fork=%d/%d fork_ties=%d valid_fork_all=%d/%d",
                       local_wins, forks, local_ties, local_all, groups);
}

/* Un solo accumulatore temporaneo: negando il gradiente della risposta
 * scartata prima di aggiungere quello della scelta si ottiene grad D. */
static double sft_preference(const sft_data *ds, const sft_turn *neg, const float *ab, float *work,
                             float *grad, float *scratch, size_t np, double weight) {
    if (scratch) memset(scratch, 0, np*sizeof(float));
    double rejected = sft_sequence_loss(ds, neg, ab, work, scratch);
    if (scratch) for (size_t j = 0; j < np; j++) scratch[j] = -scratch[j];
    double chosen = sft_sequence_loss(ds, &ds->turn[neg->preferred], ab, work, scratch);
    double slope = 0;
    double loss = q4_preference_loss(chosen-rejected, neg->reference, .1, &slope);
    if (!isfinite(loss)) q4_die("nonfinite preference loss");
    if (grad) for (size_t j = 0; j < np; j++) grad[j] += weight*slope*scratch[j];
    return loss;
}

/* Solo il primo bivio usa stati comuni. Le continuazioni divergenti
 * entrano nella preferenza sulla sequenza, mai nella scelta locale. */
static double sft_choice(const sft_data *ds, const sft_turn *neg, const float *ab,
                         float *work, float *grad, double weight) {
    int row = ds->turn[neg->preferred].offset+neg->choice;
    sft_label other = ds->labels[neg->offset+neg->choice];
    double loss = q4_choice_loss(ds->d, ds->k, ds->h+(size_t)row*ds->d,
                                  ds->base+(size_t)row*ds->k, ds->labels[row].y,
                                  other.y, other.target, ab, work, grad, weight);
    if (!isfinite(loss)) q4_die("invalid local preference");
    return loss;
}

/* La prima parola può cambiare senza cambiare l'intento. Si distingue
 * l'apertura dello strumento dalla corrispondenza letterale della risposta.
 * La storia è quella attesa: nessuna statistica sostituisce la verifica
 * delle chiamate effettivamente generate e nessuna produce un premio. */
static q4_sft_validation sft_eval(const sft_data *ds, int start, int end, const float *ab, float *work,
                                  int call_row, const uint8_t *edit_mask) {
    double loss = 0, current = 0, means = 0;
    int length = 0;
    int hits = 0, first = 0, count = 0, whole = 0;
    int edits = 0, edit_hits = 0;
    double edit_loss = 0;
    int calls = 0, opened = 0, unwanted = 0, ties = 0, answered = 0;
    double route_loss[2] = { 0 }, route_gap[2] = { 0 };
    bool exact = true;
    for (int i = start; i < end; i++) {
        bool hit;
        double token = sft_loss(ds, i, ab, work, NULL, &hit);
        if (edit_mask && edit_mask[i]) {
            edits++;
            edit_hits += hit;
            edit_loss += token;
        }
        loss += token;
        current += token;
        length++;
        hits += hit;
        if (ds->labels[i].first) {
            first += hit;
            count++;
            if (call_row >= 0) {
                double gap;
                bool expected = ds->labels[i].y == call_row;
                route_loss[expected] += sft_route(ds, i, call_row, ab, work, NULL, 0, &gap);
                route_gap[expected] += gap;
                calls += expected;
                if (gap == 0) ties++;
                else if (gap > 0) {
                    if (expected) opened++;
                    else unwanted++;
                } else if (!expected) answered++;
            }
        }
        exact = exact && hit;
        if (i+1 == end || ds->labels[i+1].first) {
            whole += exact;
            exact = true;
            means += current/length;
            current = 0;
            length = 0;
        }
    }
    if (!isfinite(loss)) q4_die("nonfinite SFT objective");
    loss /= end-start;
    fprintf(stderr, " %s nll=%.6f top1=%d/%d first=%d/%d whole=%d/%d", start ? "valid" : "train",
            loss, hits, end-start, first, count, whole, count);
    if (call_row >= 0)
        fprintf(stderr, " opened=%d/%d unwanted=%d/%d ties=%d", opened, calls, unwanted, count-calls, ties);
    fprintf(stderr, " turn_nll=%.6f", means/count);
    if (edits) fprintf(stderr, " edit_top1=%d/%d edit_nll=%.6f", edit_hits, edits, edit_loss/edits);
    if (call_row >= 0) {
        if (calls) fprintf(stderr, " call_gap=%.6f call_bce=%.6f",
                           route_gap[1]/calls, route_loss[1]/calls);
        if (count > calls) fprintf(stderr, " text_gap=%.6f text_bce=%.6f",
                                   route_gap[0]/(count-calls), route_loss[0]/(count-calls));
    }
    return (q4_sft_validation){ calls, count-calls, opened, answered, loss };
}

/* La media può nascondere due errori che si scambiano di posto. Nel
 * solo riesame riportiamo le righe positive della validazione nello
 * stesso ordine del file. Una discordanza locale presuppone il prefisso
 * corretto, non è una valutazione della risposta generata liberamente.
 * La cache non conserva l'identità di ogni concorrente congelato: se
 * manca la riga dello strumento non si può dedurne il margine. */
static void sft_validation_report(const sft_data *ds, int first, int end, int tool,
                                  const float *ab, float *work, const char *stage, int epoch) {
    int active = tool >= 0 && tool < ds->v ? ds->map[tool] : -1;
    for (int i = first; i < end; i++) {
        const sft_turn *t = &ds->turn[i];
        int n = t->seq.n - t->start, matches = 0, miss = 0;
        double sum = 0;
        for (int j = 0; j < n; j++) {
            bool hit;
            sum += sft_loss(ds, t->offset+j, ab, work, NULL, &hit);
            matches += hit;
            if (!hit && !miss) miss = j+1;
        }
        if (n <= 0 || !isfinite(sum)) q4_die("invalid validation report at row %d", i-first+1);
        printf("%s\t%d\t%d\t%s\t", stage, epoch, i-first+1,
               t->seq.data[t->start] == tool ? "call" : "text");
        if (active >= 0) {
            double gap;
            sft_route(ds, t->offset, active, ab, work, NULL, 0, &gap);
            printf("%s\t%.17g", gap > 0 ? "call" : gap < 0 ? "text" : "tie", gap);
        } else printf("unknown\tNA");
        printf("\t%d\t%d\t%d\t%.17g\n", n, matches, miss, sum/n);
    }
    if (fflush(stdout) || ferror(stdout)) q4_die("cannot write validation report");
}

static uint32_t sft_random(uint32_t *state) {
    uint32_t x = *state;
    x ^= x << 13;
    x ^= x >> 17;
    return *state = x ^ (x << 5);
}

/* Si memorizzano solo i pesi, senza esempi né risposte. La scala di
 * normalizzazione degli stati viene assorbita nel primo fattore. */
static void sft_export(const char *path, const sft_data *ds, uint64_t key, const float *ab, float scale) {
    const size_t na = (size_t)ds->d*SFT_R, total = na+(size_t)ds->v*SFT_R;
    float *out = sft_alloc(total, sizeof(float));
    for (size_t i = 0; i < na; i++) out[i] = ab[i]*scale;
    for (int i = 0; i < ds->v; i++)
        if (ds->map[i] >= 0)
            memcpy(out+na+(size_t)i*SFT_R, ab+na+(size_t)ds->map[i]*SFT_R, SFT_R*sizeof(float));
    uint64_t header[] = { UINT64_C(0x5134534654000001), key, ds->d, ds->v, SFT_R,
                          sft_hash(key, out, total*sizeof(float)) };
    /* La ripetizione diagnostica ha gli stessi pesi in memoria ma non
     * una sessione per verificarli. Non può pubblicare un adattatore. */
    if (!path) {
        fprintf(stderr, "SFT replay weight checksum=%016llx\n", (unsigned long long)header[5]);
        free(out);
        return;
    }
    FILE *f = fopen(path, "wbx");
    if (!f) q4_die("cannot create new adapter %s: %s", path, strerror(errno));
    bool ok = fwrite(header, sizeof header, 1, f) == 1 && fwrite(out, sizeof(float), total, f) == total;
    if (fclose(f) || !ok) { unlink(path); q4_die("adapter write failed"); }
    free(out);
}

static float *sft_weights(q4_model *m, const char *path, q4_adapter_phase phase) {
    q4_tokens p = { 0 };
    q4_quaerens_prefix(m->vocab, Q4_EFFORT_OFF, &p);
    uint64_t header[6], key = sft_phase_key(m, p, phase);
    q4_tokens_free(&p);
    FILE *f = fopen(path, "rb");
    if (!f || fread(header, sizeof header, 1, f) != 1 || header[0] != UINT64_C(0x5134534654000001) ||
        header[1] != key || header[2] != m->hp.n_embd || header[3] != m->hp.n_vocab || header[4] != SFT_R)
        q4_die("incompatible adapter, phase, model or Quaerens prompt: %s", path);
    size_t na = (size_t)m->hp.n_embd*SFT_R, total = na+(size_t)m->hp.n_vocab*SFT_R;
    float *ab = sft_alloc(total, sizeof(float));
    if (fread(ab, sizeof(float), total, f) != total || fgetc(f) != EOF || ferror(f) ||
        header[5] != sft_hash(key, ab, total*sizeof(float))) q4_die("damaged adapter: %s", path);
    fclose(f);
    for (size_t i = 0; i < total; i++)
        if (!isfinite(ab[i])) q4_die("nonfinite adapter weight");
    return ab;
}

static void sft_load(q4_model *m, const char *path, q4_adapter_phase phase) {
    float *ab = sft_weights(m, path, phase);
    if (!q4_model_adapter(m, phase,
                          SFT_R, ab, ab+(size_t)m->hp.n_embd*SFT_R)) q4_die("cannot bind adapter");
    free(ab);
    fprintf(stderr, "Loaded Quaerens adapter %s, rank %d (%s, effort off)\n",
            path, SFT_R, phase == Q4_ADAPTER_ANSWER ? "after tool" :
                         phase == Q4_ADAPTER_REPAIR ? "after unsupported" : "first reply");
}

/* Riapre il file prodotto e confronta sul primo input di validazione
 * tutti i logit del grafo con la correzione calcolata qui in doppia
 * precisione. Nessun token di risposta entra in questo controllo. */
static void sft_verify(q4_model *m, q4_session *s, const char *path, const sft_data *ds,
                       q4_tokens prefix, int index, const float *ab, double scale) {
    sft_load(m, path, ds->phase);
    const sft_turn t = ds->turn[index];
    float *raw = sft_alloc(ds->v, sizeof(float)), *tuned = sft_alloc(ds->v, sizeof(float));
    float *h = sft_alloc(ds->d, sizeof(float));
    for (int pass = 0; pass < 2; pass++) {
        q4_session_adapter(s, !pass ? Q4_ADAPTER_OFF : ds->phase);
        if (!q4_session_reset(s) || !q4_session_eval(s, prefix.data, prefix.n, 0, NULL, NULL) ||
            !q4_session_eval(s, t.seq.data, t.start-1, 0, NULL, NULL) ||
            !q4_session_features(s, t.seq.data+t.start-1, 1, 1, pass ? tuned : raw, h))
            q4_die("failed to replay SFT validation input");
    }
    q4_session_adapter(s, Q4_ADAPTER_OFF);
    double z[SFT_R] = { 0 }, max_error = 0, max_delta = 0;
    for (int r = 0; r < SFT_R; r++)
        for (int j = 0; j < ds->d; j++) z[r] += (double)ab[r*ds->d+j]*scale*h[j];
    for (int i = 0; i < ds->v; i++) {
        double delta = 0;
        if (ds->map[i] >= 0)
            for (int r = 0; r < SFT_R; r++)
                delta += ab[(size_t)ds->d*SFT_R+ds->map[i]*SFT_R+r]*z[r];
        double error = fabs(tuned[i]-((double)raw[i]+delta));
        if (!isfinite(error)) q4_die("nonfinite SFT replay");
        if (error > max_error) max_error = error;
        if (fabs(delta) > max_delta) max_delta = fabs(delta);
    }
    fprintf(stderr, "SFT replay logits=%d max_delta=%.8g max_error=%.8g\n", ds->v, max_delta, max_error);
    if (max_error > .001*(1+max_delta)) q4_die("SFT adapter replay mismatch");
    free(raw); free(tuned); free(h);
}

/* Per riprendere da un adattatore si conservano anche i token appresi in
 * precedenza che non compaiono fra i nuovi bersagli. Una nuova stima della
 * scala degli stati non deve cambiare la funzione iniziale. */
static void sft_active_rows(sft_data *ds, const float *weights) {
    for (int i = 0; i < ds->v; i++) {
        if (ds->map[i] >= 0) continue;
        for (int r = 0; r < SFT_R; r++)
            if (weights[((size_t)ds->d+i)*SFT_R+r] != 0) {
                ds->map[i] = ds->k++;
                break;
            }
    }
}

static void sft_unpack(const sft_data *ds, const float *weights, float scale, float *ab) {
    const size_t na = (size_t)ds->d*SFT_R;
    for (size_t i = 0; i < na; i++) ab[i] = weights[i]/scale;
    for (int i = 0; i < ds->v; i++)
        if (ds->map[i] >= 0)
            memcpy(ab+na+(size_t)ds->map[i]*SFT_R, weights+na+(size_t)i*SFT_R, SFT_R*sizeof(float));
}

/* Adam su minibatch delle sole posizioni supervisionate, mescolate con
 * seme riproducibile. Di norma si conserva il minimo della perdita di
 * validazione. Se richiesto si privilegia la scelta dell'azione fra i
 * miglioramenti ammissibili. Il riferimento resta sempre l'epoca zero. */
static void sft_train(q4_model *m, q4_session *s, const char *train, const char *valid,
                      const char *path, int epochs, const q4_session_params *sp, const char *init,
                      const char *rejected, const char *cache, double weight, const char *valid_rejected,
                      double learning_rate, q4_adapter_phase phase, double choice_weight, double balance,
                      double route_weight, double route_balance, double evidence_weight,
                      double swap_weight, bool swap_report, bool gpu, bool report, bool share,
                      bool select_route, bool edit_report, double edit_balance) {
    if (!s && (path || !cache)) q4_die("SFT replay requires a cache and no adapter output");
    if (path && access(path, F_OK) == 0) q4_die("output already exists: %s", path);
    q4_tokens prefix = { 0 };
    q4_quaerens_prefix(m->vocab, Q4_EFFORT_OFF, &prefix);
    sft_data ds = { .v = m->hp.n_vocab, .d = m->hp.n_embd, .phase = phase };
    ds.map = sft_alloc(ds.v, sizeof(int));
    for (int i = 0; i < ds.v; i++) ds.map[i] = -1;
    sft_read(&ds, m->vocab, train, SFT_POSITIVE, 0);
    int tool = q4_vocab_find(m->vocab, "<tool_call>");
    double route_scale[2] = { 0 };
    if (route_weight) {
        if (tool < 0 || tool >= ds.v || ds.map[tool] < 0)
            q4_die("--route-weight needs supervised tool calls");
        int calls = 0;
        for (int i = 0; i < ds.count; i++) {
            const sft_turn *t = &ds.turn[i];
            calls += t->seq.data[t->start] == tool;
        }
        if (!calls || calls == ds.count)
            q4_die("--route-weight needs both calls and text in training");
        /* Una decisione per turno, due classi. La stessa normalizzazione
         * usata per la lunghezza qui ripartisce il peso fra le classi.
         * Le frequenze si stimano solo dai bersagli di addestramento. */
        for (int action = 0; action < 2; action++) {
            int count = action ? calls : ds.count-calls;
            double factor = q4_sft_token_weight(ds.count, 2, count, route_balance);
            route_scale[action] = (route_weight*ds.train/ds.count)*factor;
            if (!(route_scale[action] >= 0 && route_scale[action] <= FLT_MAX))
                q4_die("scaled route weight exceeds float range");
        }
        fprintf(stderr, "SFT route_weight=%.9g calls=%d text=%d\n", route_weight, calls, ds.count-calls);
        if (route_balance)
            fprintf(stderr, "SFT route_balance=%.9g call_weight=%.12g text_weight=%.12g\n",
                    route_balance, route_scale[1], route_scale[0]);
    }
    float *weights = init ? sft_weights(m, init, phase) : NULL;
    if (weights) {
        sft_active_rows(&ds, weights);
        fprintf(stderr, "SFT warm start %s (fresh Adam moments)\n", init);
    }
    const int first_negative = ds.count;
    if (rejected) sft_read(&ds, m->vocab, rejected, SFT_REJECTED, 0);
    const int first_valid = ds.count, validation_row = ds.n, pairs = first_valid-first_negative;
    sft_read(&ds, m->vocab, valid, SFT_VALIDATION, 0);
    const int first_comparison = ds.count, validation_end = ds.n;
    if (select_route) {
        if (tool < 0 || tool >= ds.v || ds.map[tool] < 0)
            q4_die("--select-route needs an active tool token");
        int calls = 0;
        for (int i = first_valid; i < first_comparison; i++) {
            const sft_turn *t = &ds.turn[i];
            calls += t->seq.data[t->start] == tool;
        }
        if (!calls || calls == first_comparison-first_valid)
            q4_die("--select-route needs both calls and text in validation");
    }
    if (valid_rejected) sft_read(&ds, m->vocab, valid_rejected, SFT_REJECTED, first_valid);
    int matched, valid_matched;
    sft_context_group *contrast = sft_context_groups(&ds, 0, first_negative, tool, &matched);
    sft_context_group *held = sft_context_groups(&ds, first_valid, first_comparison, tool, &valid_matched);
    int swaps = 0, valid_swaps = 0;
    sft_context_group *train_swap = NULL, *held_swap = NULL;
    if (swap_report) {
        train_swap = sft_swaps(&ds, first_negative, first_valid, &swaps);
        held_swap = sft_swaps(&ds, first_comparison, ds.count, &valid_swaps);
        if (swap_weight && !swaps) q4_die("--swap-weight needs reciprocal training alternatives");
        fprintf(stderr, "SFT swap_weight=%.9g training_groups=%d validation_groups=%d\n",
                swap_weight, swaps, valid_swaps);
    }
    double swap_scale = swaps ? swap_weight*ds.train/swaps : 0;
    if (swap_scale > FLT_MAX) q4_die("scaled swap weight exceeds float range");
    if (evidence_weight && !matched)
        q4_die("--evidence-weight needs opposite actions for the same training question");
    double evidence_scale = matched ? evidence_weight*ds.train/matched : 0;
    if (evidence_scale > FLT_MAX) q4_die("scaled evidence weight exceeds float range");
    if (matched || valid_matched)
        fprintf(stderr, "SFT evidence_weight=%.9g training_groups=%d validation_groups=%d\n",
                evidence_weight, matched, valid_matched);
    size_t context = s ? q4_session_n_ctx(s) : sp->n_ctx;
    for (int i = 0; i < ds.count; i++)
        if ((size_t)prefix.n+ds.turn[i].seq.n-1 > context)
            q4_die("SFT turn %d exceeds context capacity; increase --ctx", i+1);
    /* Gli intervalli sono già nella sequenza. Non si ritokenizza e
     * nessuna parte della risposta entra nel contesto della chiamata.
     * La validazione si allinea soltanto per misurare gli errori. */
    uint8_t *edit_mask = edit_report ? sft_alloc(validation_end, sizeof(*edit_mask)) : NULL;
    if (edit_mask) {
        int training = 0, development = 0;
        for (int i = 0; i < first_comparison; i++) {
            const sft_turn *t = &ds.turn[i];
            if (t->preferred >= 0 || !t->failed_length) continue;
            int n = t->seq.n-t->start;
            uint8_t *mask = edit_mask+t->offset;
            int distance = q4_sft_edit_mask(t->seq.data+t->failed_start, t->failed_length,
                                            t->seq.data+t->start, n, mask);
            if (distance < 0) q4_die("cannot align SFT correction at turn %d", i+1);
            int marked = 0;
            for (int j = 0; j < n; j++) marked += mask[j];
            if (i < first_negative) training += marked;
            else development += marked;
        }
        if (!training && edit_balance) q4_die("--edit-balance needs corrected training calls");
        fprintf(stderr, "SFT edit_balance=%.9g training_edits=%d validation_edits=%d\n",
                edit_balance, training, development);
    }
    size_t np = ((size_t)ds.d+ds.k)*SFT_R;
    fprintf(stderr, "SFT prefix=%d dim=%d rows=%d trainable=%zu train=%d valid=%d\n",
            prefix.n, ds.d, ds.k, np, ds.train, validation_end-validation_row);
    int batch = sp->n_batch < 64 ? (int)sp->n_batch : 64;
    uint64_t key = cache ? sft_feature_key(&ds, m, prefix, sp, batch, gpu) : 0;
    sft_collect(&ds, s, prefix, batch, cache, key, share);
    double ss = 0;
    for (size_t i = 0; i < (size_t)ds.train*ds.d; i++) ss += (double)ds.h[i]*ds.h[i];
    if (!isfinite(ss) || ss <= 0) q4_die("invalid SFT features");
    float scale = sqrt((double)ds.train*ds.d/ss);
    for (size_t i = 0; i < (size_t)ds.n*ds.d; i++) ds.h[i] *= scale;

    float *ab = sft_alloc(np, sizeof(float)), *best = sft_alloc(np, sizeof(float));
    float *g = sft_alloc(np, sizeof(float)), *u = sft_alloc(np, sizeof(float)), *v = sft_alloc(np, sizeof(float));
    float *work = sft_alloc(ds.k, sizeof(float));
    int *order = sft_alloc(ds.train, sizeof(int));
    /* I pesi seguono gli indici prima del mescolamento. Solo le risposte
     * positive del gruppo di apprendimento contribuiscono alle lunghezze. */
    double *row_weights = (balance || edit_balance) ? sft_alloc(ds.train, sizeof(double)) : NULL;
    if (row_weights) {
        fprintf(stderr, "SFT turn_balance=%.9g\n", balance);
        for (int i = 0; i < first_negative; i++) {
            const sft_turn *t = &ds.turn[i];
            int length = t->seq.n - t->start;
            double w = q4_sft_token_weight(ds.train, first_negative, length, balance);
            if (!isfinite(w)) q4_die("invalid positive reply length at turn %d", i+1);
            int marked = 0;
            if (edit_balance)
                for (int j = 0; j < length; j++) marked += edit_mask[t->offset+j];
            for (int j = 0; j < length; j++) {
                int row = t->offset+j;
                row_weights[row] = marked ? w*q4_sft_edit_weight(length, marked, edit_mask[row], edit_balance) : w;
            }
        }
    }
    uint32_t seed = 0x7d1ac23u;
    for (int j = 0; j < ds.d*SFT_R; j++)
        ab[j] = (2.0*sft_random(&seed)/UINT32_MAX - 1.0)*sqrt(3.0/ds.d);
    if (weights) {
        sft_unpack(&ds, weights, scale, ab);
        free(weights);
    }
    float *scratch = pairs ? sft_alloc(np, sizeof(float)) : NULL;
    int *pair_order = pairs ? sft_alloc(pairs, sizeof(int)) : NULL;
    uint32_t pair_seed = 0xca2189bu, context_seed = 0x7d27bb41u, swap_seed = 0x396efd29u;
    int groups = 0, forks = 0;
    for (int j = 0; j < pairs; j++) {
        sft_turn *neg = &ds.turn[first_negative+j];
        /* Il primo elemento letto resta in coda alla sua lista. Conserva
         * l'ordine del vecchio mescolamento con un solo scarto per turno. */
        if (neg->next_negative < 0) {
            pair_order[groups++] = neg->preferred;
            forks += ds.turn[neg->preferred].forks;
        }
        neg->reference = sft_sequence_loss(&ds, &ds.turn[neg->preferred], ab, work, NULL)
                       - sft_sequence_loss(&ds, neg, ab, work, NULL);
    }
    if (pairs) fprintf(stderr, "DPO pairs=%d rejected_tokens=%d beta=0.1 weight=%.9g\n",
                       pairs, validation_row-ds.train, weight);
    if (groups < pairs) fprintf(stderr, "SFT preference_prompts=%d distinct_forks=%d\n", groups, forks);
    const float rate = learning_rate ? (float)learning_rate : (init ? .0006f : .002f);
    fprintf(stderr, "SFT learning_rate=%.7g\n", rate);
    int call_row = tool >= 0 && tool < ds.v ? ds.map[tool] : -1;
    for (int i = 0; i < ds.train; i++) order[i] = i;
    q4_sft_validation initial = {0}, chosen = {0};
    int selected = 0, steps = 0;
    if (report) {
        puts("stage\tepoch\trow\texpected\topening\tgap\ttokens\tmatches\tfirst_miss\tmean_nll");
        sft_validation_report(&ds, first_valid, first_comparison, tool, ab, work, "initial", 0);
    }
    for (int e = 0; e <= epochs; e++) {
        if (e) {
            for (int i = ds.train-1; i > 0; i--) {
                int j = sft_random(&seed) % (i+1), tmp = order[i];
                order[i] = order[j];
                order[j] = tmp;
            }
            /* Il mescolamento delle coppie non modifica l'ordine del
             * confronto solo SFT a parità di dati e passi. */
            for (int i = groups-1; i > 0; i--) {
                int j = sft_random(&pair_seed) % (i+1), tmp = pair_order[i];
                pair_order[i] = pair_order[j];
                pair_order[j] = tmp;
            }
            /* Il seme indipendente preserva gli altri due ordini, anche
             * nel controllo a peso nullo. Mai mescolare la validazione. */
            for (int i = matched-1; i > 0; i--) {
                int j = sft_random(&context_seed) % (i+1);
                sft_context_group tmp = contrast[i];
                contrast[i] = contrast[j];
                contrast[j] = tmp;
            }
            if (swap_weight) for (int i = swaps-1; i > 0; i--) {
                int j = sft_random(&swap_seed) % (i+1);
                sft_context_group tmp = train_swap[i];
                train_swap[i] = train_swap[j];
                train_swap[j] = tmp;
            }
            for (int i = 0; i < ds.train;) {
                int n = ds.train-i < 64 ? ds.train-i : 64;
                memset(g, 0, np*sizeof(float));
                /* Tutte le alternative dello stesso turno vedono gli stessi
                 * parametri. Ogni turno ha la stessa massa complessiva,
                 * ripartita sulle sequenze o sui bivi distinti. */
                int begin = (int)((int64_t)i*groups/ds.train);
                int end = (int)((int64_t)(i+n)*groups/ds.train);
                for (int j = begin; j < end; j++) {
                    const sft_turn *pos = &ds.turn[pair_order[j]];
                    double sequence = weight*ds.train/groups/pos->alternatives;
                    double local = choice_weight*ds.train/groups/pos->forks;
                    for (int k = pos->next_negative; k >= 0; k = ds.turn[k].next_negative) {
                        sft_preference(&ds, &ds.turn[k], ab, work, g, scratch, np, sequence);
                        if (choice_weight && ds.turn[k].new_fork)
                            sft_choice(&ds, &ds.turn[k], ab, work, g, local);
                    }
                }
                if (evidence_weight) {
                    int from = (int)((int64_t)i*matched/ds.train);
                    int to = (int)((int64_t)(i+n)*matched/ds.train);
                    for (int j = from; j < to; j++)
                        sft_group_loss(&ds, &contrast[j], call_row, ab, work, g, evidence_scale, NULL);
                }
                if (swap_weight) {
                    int from = (int)((int64_t)i*swaps/ds.train);
                    int to = (int)((int64_t)(i+n)*swaps/ds.train);
                    for (int j = from; j < to; j++)
                        sft_swap_group(&ds, &train_swap[j], ab, work, g, swap_scale, NULL);
                }
                for (int j = 0; j < n; j++) {
                    int row = order[i++];
                    sft_weighted(&ds, row, ab, work, g, NULL, row_weights ? row_weights[row] : 1);
                    if (route_weight && ds.labels[row].first)
                        sft_route(&ds, row, call_row, ab, work, g, route_scale[ds.labels[row].y == call_row], NULL);
                }
                steps++;
                float c1 = 1.0/(1.0-pow(0.9, steps)), c2 = 1.0/(1.0-pow(0.999, steps));
                for (size_t j = 0; j < np; j++) {
                    float x = g[j]/n;
                    u[j] = .9f*u[j] + .1f*x;
                    v[j] = .999f*v[j] + .001f*x*x;
                    ab[j] -= rate*c1*u[j]/(sqrtf(c2*v[j])+1e-8f);
                }
            }
        }
        fprintf(stderr, "SFT epoch=%d steps=%d", e, steps);
        sft_eval(&ds, 0, ds.train, ab, work, call_row, edit_mask);
        sft_group_report(&ds, contrast, matched, call_row, ab, work);
        q4_sft_validation current = sft_eval(&ds, validation_row, validation_end, ab, work, call_row, edit_mask);
        sft_group_report(&ds, held, valid_matched, call_row, ab, work);
        sft_compare(&ds, first_comparison, ab, work);
        sft_swap_report(&ds, train_swap, swaps, ab, work, "train");
        sft_swap_report(&ds, held_swap, valid_swaps, ab, work, "valid");
        if (pairs) {
            double pair_loss = 0, choices = 0;
            for (int j = first_negative; j < first_valid; j++) {
                const sft_turn *neg = &ds.turn[j], *pos = &ds.turn[neg->preferred];
                pair_loss += sft_preference(&ds, neg, ab, work, NULL, NULL, np, 0)/pos->alternatives;
                if (choice_weight && neg->new_fork)
                    choices += sft_choice(&ds, neg, ab, work, NULL, 0)/pos->forks;
            }
            fprintf(stderr, " train_preference_loss=%.6f", pair_loss/groups);
            if (choice_weight)
                fprintf(stderr, " choice_weight=%.8g train_choice_loss=%.6f", choice_weight, choices/groups);
        }
        if (!e) initial = current;
        if (select_route) {
            if (!sft_validation_valid(current)) q4_die("invalid route validation measurements");
            fprintf(stderr, " balanced_opening=%.9g",
                    sft_route_numerator(current)/(2.0*current.calls*current.texts));
        }
        if (!e || (select_route ? q4_sft_prefer_route(initial, chosen, current) : current.nll < chosen.nll)) {
            chosen = current;
            selected = e;
            memcpy(best, ab, np*sizeof(float));
            fprintf(stderr, " *");
        }
        fputc('\n', stderr);
    }
    if (!selected && s) q4_die("no improvement over base on validation data");
    if (report)
        sft_validation_report(&ds, first_valid, first_comparison, tool, best, work, "selected", selected);
    sft_export(path, &ds, sft_phase_key(m, prefix, phase), best, scale);
    if (s) {
        sft_verify(m, s, path, &ds, prefix, first_valid, best, scale);
        fprintf(stderr, "Saved %s at epoch %d (validation NLL %.6f)\n", path, selected, chosen.nll);
    } else {
        fprintf(stderr, "SFT diagnostic replay best epoch=%d valid_nll=%.6f, no inference or export\n", selected, chosen.nll);
    }
    for (int i = 0; i < ds.count; i++) {
        q4_tokens_free(&ds.turn[i].seq);
        free(ds.turn[i].prompt);
        free(ds.turn[i].evidence);
        free(ds.turn[i].tool_record);
        q4_buf_free(&ds.turn[i].history);
    }
    free(ds.turn); free(ds.map); free(ds.labels); free(ds.h); free(ds.base);
    free(scratch); free(pair_order); free(row_weights); free(edit_mask);
    free(contrast); free(held);
    free(train_swap); free(held_swap);
    free(order); free(ab); free(best); free(g); free(u); free(v); free(work);
    q4_tokens_free(&prefix);
}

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
    const char *sft, *valid, *save_adapter, *adapter, *init_adapter, *rejected, *sft_cache;
    const char *valid_rejected;
    const char *answer_adapter, *repair_adapter;
    bool after_tool, after_unsupported, sft_replay, sft_report, sft_share, select_route;
    bool edit_balance_set;
    double edit_balance;
    double preference_weight, sft_rate, choice_weight, route_weight, route_balance, evidence_weight, turn_balance, reward_mix;
    bool route_balance_set, swap_weight_set;
    double swap_weight;
    bool preference_weight_set, choice_weight_set, route_weight_set, evidence_weight_set, turn_balance_set, reward_mix_set;
    const char *rl, *rewards, *probe;
    int samples;
    int epochs;
    bool effort_set;
    int   n_images;
    int   n_predict, n_threads, bench_pp, bench_tg, bench_reps, n_keep, ppl_ctx, ppl_chunks, ple_warm, ple_readers;
    uint32_t n_ctx, n_batch;
    bool  chat, cpu, verbose, dump_tokens, bench, force_qsa, force_dense, no_display_prompt, no_ahead, mtp, copy;
    bool  temp_set, min_p_set, top_p_set, presence_set, n_predict_set, ctx_set;
    bool  agent, quaerens_only, yes, no_web, chrome_attach, resume;
    int   agents, bench_prefix, bench_extend, bench_streams, bench_batch, bench_window;
    int   instances, participant, instance_arg;
    const char *peer;
    int   max_steps;
    q4_effort effort;
    q4_sampler_params sp;
} opts;

/* Prints the options to stderr and exits with status 2. Every option of
 * parse() has its line here. */
static void usage(const char *argv0) {
    fprintf(stderr,
        "usage: %s -m MODEL.gguf [options]\n"
        "  -m FILE            Qwen4 or Mistral 5 Nano GGUF (first shard for split Qwen files)\n"
        "  -p TEXT            prompt (raw completion; with --chat, one chat turn)\n"
        "  -f FILE            read the prompt from FILE\n"
        "  -n N               tokens to generate (default 512; interactive chat: until the reply ends)\n"
        "  --chat             chat template; interactive when no prompt is given\n"
        "  --system TEXT      system message for --chat\n"
        "  --agent            coding agent: the model works in a directory with tools (files,\n"
        "                     shell, web); interactive, or one task with -p / -f\n"
        "  --quaerens         offline conversation with Quaerens as the only tool\n"
        "  --adapter FILE     load an output adapter for --quaerens (effort off)\n"
        "  --answer-adapter FILE  adapt explanations after a Quaerens result\n"
        "  --repair-adapter FILE  adapt retries after an unsupported Quaerens statement\n"
        "  --after-tool       train or probe replies to established Quaerens results\n"
        "  --after-unsupported train or probe retries after an unsupported statement\n"
        "  --probe PROMPTS    one greedy Quaerens reply per fixed history, without training\n"
        "  --sft TRAIN.tsv --valid DEV.tsv --save-adapter FILE [--epochs N]   train an adapter\n"
        "  --init-adapter FILE    start a new training round from saved weights\n"
        "  --rejected FILE        reviewed rejected replies for preference training alongside SFT\n"
        "  --preference-weight W  nonnegative preference weight (default 0.1, zero for control)\n"
        "  --choice-weight W      first differing token pair loss with --rejected (default 0)\n"
        "  --swap-weight W        rank reciprocal alternatives across prompts (default 0)\n"
        "  --sft-share-prompts    reuse a prompt state for its SFT alternatives on a cache miss\n"
        "  --select-route         rank lower-NLL checkpoints by balanced call and text accuracy\n"
        "  --route-weight W       SFT first-token tool vs text loss per reply (default 0)\n"
        "  --route-balance B      interpolate equal per-turn and equal per-action weights (0 to 1)\n"
        "  --evidence-weight W    rank tool vs text across matched after-tool contexts (default 0)\n"
        "  --turn-balance B       SFT mix from equal token to equal reply weight (0 to 1, default 0)\n"
        "  --edit-balance B       SFT weight shifted to edited tokens of a repair (0 to 1)\n"
        "  --sft-rate R           positive Adam step size (default 0.0006 warm, 0.002 cold)\n"
        "  --valid-rejected FILE  compare held-out responses without updating on them\n"
        "  --sft-cache FILE       save or reuse frozen features for an identical data split\n"
        "  --sft-replay           use existing --sft-cache for diagnostics only, no export\n"
        "  --sft-report           write initial and selected validation rows to stdout during replay\n"
        "  --reinforce PROMPTS --samples N --rewards FILE    review sampled replies and update the policy\n"
        "  --reward-mix M         fraction of raw reward in every RL advantage (0 to 1, default 0)\n"
        "  --agents N         coding team with N chats including the lead (1-32, default 1)\n"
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
        "  --bench-window N   continuous decode in windows of N tokens per stream, including RSS\n"
        "  --bench-batch N    compare --batch to N, requiring identical logits and greedy tokens\n"
        "  --bench-instances N  synchronize N local q4 processes (one stream each by default)\n"
        "  --bench-peer FILE    use a second Qwen4 checkpoint in even-numbered processes\n"
        "  --bench-streams N  compare worker GPU waits in ABBA order (2-31 streams)\n"
        "  --bench-prefix N   ABBA comparison of recomputing vs sharing N initial text tokens\n"
        "  --bench-extend N   time the last N prompt tokens after restoring the preceding state\n"
        "  --ppl FILE         perplexity of FILE, scored like llama-perplexity (--ppl-ctx, --ppl-chunks)\n"
        "  --ppl-dump OUT     with --ppl: a line per scored token (NLL, token, the model's top token)\n"
        "  --force-qsa        use the QSA indexer path at every length (validation)\n"
        "  --force-dense      never use the QSA indexer path\n"
        "  --no-ahead         do not run the next token's first layer on the GPU while the host\n"
        "                     samples (it takes 2 GB for an F32 copy of the token embeddings)\n"
        "  --mtp              speculative decoding: the model's MTP block drafts the token after\n"
        "                     the next, and the two are evaluated as one batch (faster when the\n"
        "                     drafts are right, with possible numerical differences). Nano uses\n"
        "                     DS4 sampling and requires --batch >= 2, --presence 0 and no --dump-steps\n"
        "  --copy             speculative decoding: drafts copied from the context (where the\n"
        "                     text last said what it ends with), up to 7 a pass, as many as pay\n"
        "                     (faster where the model repeats the context, as when it edits code;\n"
        "                     Nano requires Metal and --batch >= 2. Incompatible with --mtp)\n"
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
    o.preference_weight = .1;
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
            o.effort_set = true;
            if (!q4_effort_parse(need(i++, argc, argv), &o.effort)) q4_die("--effort: off, low, high or xhigh");
        }
        else if (ARG("--temp"))         { o.sp.temp = (float) atof(need(i++, argc, argv)); o.temp_set = true; }
        else if (ARG("--top-k"))        o.sp.top_k = atoi(need(i++, argc, argv));
        else if (ARG("--top-p"))        { o.sp.top_p = (float) atof(need(i++, argc, argv)); o.top_p_set = true; }
        else if (ARG("--min-p"))      { o.min_p_set = true; o.sp.min_p = (float) atof(need(i++, argc, argv)); }
        else if (ARG("--presence"))     { o.sp.presence_penalty = (float) atof(need(i++, argc, argv)); o.presence_set = true; }
        else if (ARG("--seed"))         o.sp.seed = strtoull(need(i++, argc, argv), NULL, 0);
        else if (ARG("--ctx"))          { o.n_ctx = (uint32_t) atoi(need(i++, argc, argv)); o.ctx_set = true; }
        else if (ARG("--agent"))        o.agent = true;
        else if (ARG("--agents")) {
            char *end;
            long n = strtol(need(i++, argc, argv), &end, 10);
            if (*end || n < 1 || n > Q4_TEAM_MAX) q4_die("--agents expects an integer from 1 to %d", Q4_TEAM_MAX);
            o.agents = (int)n;
            o.agent = true;
        }
        else if (ARG("--quaerens"))    o.quaerens_only = o.agent = true;
        else if (ARG("--sft"))          o.sft = need(i++, argc, argv);
        else if (ARG("--rejected"))     o.rejected = need(i++, argc, argv);
        else if (ARG("--valid-rejected")) o.valid_rejected = need(i++, argc, argv);
        else if (ARG("--preference-weight")) {
            if (!q4_training_value(need(i++, argc, argv), false, &o.preference_weight))
                q4_die("expected a finite nonnegative preference weight");
            o.preference_weight_set = true;
        }
        else if (ARG("--choice-weight")) {
            if (!q4_training_value(need(i++, argc, argv), false, &o.choice_weight) || o.choice_weight > FLT_MAX)
                q4_die("expected a finite nonnegative choice weight");
            o.choice_weight_set = true;
        }
        else if (ARG("--sft-share-prompts")) o.sft_share = true;
        else if (ARG("--select-route")) o.select_route = true;
        else if (ARG("--swap-weight")) {
            if (!q4_training_value(need(i++, argc, argv), false, &o.swap_weight) || o.swap_weight > FLT_MAX)
                q4_die("expected a finite nonnegative swap weight");
            o.swap_weight_set = true;
        }
        else if (ARG("--route-weight")) {
            if (!q4_training_value(need(i++, argc, argv), false, &o.route_weight) || o.route_weight > FLT_MAX)
                q4_die("expected a finite nonnegative route weight");
            o.route_weight_set = true;
        }
        else if (ARG("--route-balance")) {
            if (!q4_training_value(need(i++, argc, argv), false, &o.route_balance) || o.route_balance > 1)
                q4_die("expected a route balance between zero and one");
            o.route_balance_set = true;
        }
        else if (ARG("--evidence-weight")) {
            if (!q4_training_value(need(i++, argc, argv), false, &o.evidence_weight) || o.evidence_weight > FLT_MAX)
                q4_die("expected a finite nonnegative evidence weight");
            o.evidence_weight_set = true;
        }
        else if (ARG("--edit-balance")) {
            if (!q4_training_value(need(i++, argc, argv), false, &o.edit_balance) || o.edit_balance > 1)
                q4_die("expected an edit balance between zero and one");
            o.edit_balance_set = true;
        }
        else if (ARG("--turn-balance")) {
            if (!q4_training_value(need(i++, argc, argv), false, &o.turn_balance) || o.turn_balance > 1)
                q4_die("expected a turn balance between zero and one");
            o.turn_balance_set = true;
        }
        else if (ARG("--sft-rate")) {
            if (!q4_training_value(need(i++, argc, argv), true, &o.sft_rate))
                q4_die("expected a finite positive SFT learning rate");
        }
        else if (ARG("--sft-cache"))    o.sft_cache = need(i++, argc, argv);
        else if (ARG("--sft-replay"))   o.sft_replay = true;
        else if (ARG("--sft-report"))   o.sft_report = true;
        else if (ARG("--reinforce"))    o.rl = need(i++, argc, argv);
        else if (ARG("--probe"))        o.probe = need(i++, argc, argv);
        else if (ARG("--reward-mix")) {
            if (!q4_training_value(need(i++, argc, argv), false, &o.reward_mix) || o.reward_mix > 1)
                q4_die("expected a reward mix between zero and one");
            o.reward_mix_set = true;
        }
        else if (ARG("--rewards"))      o.rewards = need(i++, argc, argv);
        else if (ARG("--samples")) {
            char *end;
            long num = strtol(need(i++, argc, argv), &end, 10);
            if (*end || num < 2 || num >= INT_MAX) q4_die("RL needs at least two samples per prompt");
            o.samples = (int)num;
        }
        else if (ARG("--init-adapter")) o.init_adapter = need(i++, argc, argv);
        else if (ARG("--valid"))        o.valid = need(i++, argc, argv);
        else if (ARG("--save-adapter")) o.save_adapter = need(i++, argc, argv);
        else if (ARG("--adapter"))      o.adapter = need(i++, argc, argv);
        else if (ARG("--answer-adapter")) o.answer_adapter = need(i++, argc, argv);
        else if (ARG("--repair-adapter")) o.repair_adapter = need(i++, argc, argv);
        else if (ARG("--after-tool"))   o.after_tool = true;
        else if (ARG("--after-unsupported")) o.after_unsupported = true;
        else if (ARG("--epochs")) {
            char *end;
            long num = strtol(need(i++, argc, argv), &end, 10);
            if (*end || num <= 0 || num >= INT_MAX) q4_die("invalid epoch count");
            o.epochs = (int)num;
        }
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
        else if (ARG("--bench-instances") || ARG("--bench-participant")) {
            if (o.instances || o.participant) q4_die("duplicate instance count");
            o.instance_arg = i;
            char *end;
            long n = strtol(need(i++, argc, argv), &end, 10);
            if (*end || n < 1 || n > Q4_TEAM_MAX) q4_die("invalid instance count");
            if (ARG("--bench-instances")) o.instances = (int)n;
            else o.participant = (int)n;
        }
        else if (ARG("--bench-peer")) o.peer = need(i++, argc, argv);
        else if (ARG("--bench-streams")) {
            char *end;
            long n = strtol(need(i++, argc, argv), &end, 10);
            if (*end || n < 1 || n >= Q4_TEAM_MAX) q4_die("invalid stream count");
            o.bench_streams = (int)n;
        }
        else if (ARG("--bench-prefix") || ARG("--bench-extend") || ARG("--bench-batch") || ARG("--bench-window")) {
            char *end;
            long n = strtol(need(i++, argc, argv), &end, 10);
            if (*end || n < 1 || n > INT_MAX) q4_die("expected a positive benchmark length");
            if (ARG("--bench-window")) o.bench_window = (int)n;
            else if (ARG("--bench-batch")) o.bench_batch = (int)n;
            else if (ARG("--bench-prefix")) o.bench_prefix = (int)n;
            else o.bench_extend = (int)n;
        }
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
    if (o.peer && ((!o.participant && o.instances < 2) || o.ple))
        q4_die("--bench-peer requires multiple instances and automatic n-gram shard selection");
    if (o.instances || o.participant) {
        if (!o.bench || o.cpu || o.no_ahead || o.n_images || o.agent || o.sft || o.rl || o.probe || o.ppl_file)
            q4_die("instance measurements require --bench on Metal");
        if (!o.bench_streams) o.bench_streams = 1;
        if (o.participant && o.peer && !(o.participant % 2)) o.model = o.peer;
    } else if (o.bench_streams == 1) q4_die("use at least two streams for the comparison");
    if (o.bench_window) {
        if (o.instances || o.participant || o.bench_window > o.bench_tg)
            q4_die("choose a window up to --bench-tg in a single process");
        if (!o.bench_streams) o.bench_streams = 1;
    }
    const int comparisons = !!o.bench_streams + !!o.bench_prefix + !!o.bench_extend + !!o.bench_batch;
    if (comparisons && (!o.bench || comparisons > 1)) q4_die("choose one comparison with --bench");
    if (o.bench && (o.bench_pp <= 0 || o.bench_tg < (comparisons ? 1 : 0) || o.bench_reps < (comparisons ? 1 : 0) ||
                    o.bench_tg > INT_MAX-256-o.bench_pp))
        q4_die("invalid benchmark size");
    if (!o.rl && (o.samples || o.rewards)) q4_die("reward options require --reinforce");
    if (o.reward_mix_set && !o.rl) q4_die("--reward-mix requires --reinforce");
    if (!o.sft && (o.valid || o.epochs)) q4_die("validation and epochs require --sft");
    if (o.rejected && (!o.sft || !o.init_adapter)) q4_die("--rejected requires --sft and --init-adapter");
    if (o.preference_weight_set && !o.rejected) q4_die("--preference-weight requires --rejected");
    if (o.choice_weight_set && !o.rejected) q4_die("--choice-weight requires --rejected");
    if (o.swap_weight_set && !o.rejected) q4_die("--swap-weight requires --rejected");
    if (o.edit_balance_set && (!o.sft || !o.after_unsupported))
        q4_die("--edit-balance requires --sft and --after-unsupported");
    if (o.select_route && !o.sft) q4_die("--select-route requires --sft");
    if (o.sft_share && (o.sft_replay || !o.sft || !o.rejected))
        q4_die("--sft-share-prompts requires --sft and --rejected with live feature collection");
    if (o.route_weight_set && !o.sft) q4_die("--route-weight requires --sft");
    if (o.route_balance_set && !o.route_weight) q4_die("--route-balance requires positive --route-weight");
    if (o.evidence_weight_set && (!o.sft || !o.after_tool))
        q4_die("--evidence-weight requires --sft and --after-tool");
    if (o.turn_balance_set && !o.sft) q4_die("--turn-balance requires --sft");
    if (o.valid_rejected && !o.sft) q4_die("--valid-rejected requires --sft");
    if (o.sft_rate && !o.sft) q4_die("--sft-rate requires --sft");
    if (o.sft_report && !o.sft_replay) q4_die("--sft-report requires --sft-replay");
    if (o.sft_replay && (!o.sft || !o.sft_cache || o.save_adapter))
        q4_die("--sft-replay requires --sft and --sft-cache without --save-adapter");
    if (o.sft_cache && !o.sft_replay && (!o.sft || !o.save_adapter || !strcmp(o.save_adapter, o.sft_cache)))
        q4_die("--sft-cache requires --sft and a separate output adapter");
    if (!o.sft && !o.rl && (o.save_adapter || o.init_adapter)) q4_die("training options require --sft or --reinforce");
    if (o.rl && (!o.init_adapter || !o.save_adapter || !o.samples || !o.rewards || o.sft ||
                 o.adapter || o.prompt || o.prompt_file || o.resume || o.n_predict < 1 ||
                 o.temp_set || o.top_p_set || o.presence_set))
        q4_die("--reinforce requires --init-adapter, --samples, --rewards and --save-adapter with full softmax sampling");
    if (o.probe && (!o.quaerens_only || o.rl || o.sft || o.prompt || o.prompt_file || o.resume ||
                    o.system || o.n_images || o.n_predict < 1 || o.temp_set || o.top_p_set || o.presence_set))
        q4_die("--probe requires --quaerens and fixed greedy decoding without training or other prompts");
    if (o.probe && ((o.adapter && (o.after_tool || o.after_unsupported)) ||
                    (o.answer_adapter && !o.after_tool) || (o.repair_adapter && !o.after_unsupported)))
        q4_die("--probe accepts only the adapter for the selected phase");
    if ((o.after_tool || o.after_unsupported) && !o.sft && !o.rl && !o.probe)
        q4_die("follow-up phases require --sft, --reinforce or --probe");
    if (o.after_unsupported && o.after_tool) q4_die("choose only one follow-up training phase");
    if (o.answer_adapter && (!o.quaerens_only || o.sft || o.rl))
        q4_die("--answer-adapter requires --quaerens inference");
    if (o.repair_adapter && (!o.quaerens_only || o.sft || o.rl))
        q4_die("--repair-adapter requires --quaerens inference");
    if (o.sft || o.adapter || o.answer_adapter || o.repair_adapter || o.rl || o.probe) {
        if (o.sft && (!o.valid || (!o.sft_replay && !o.save_adapter) || o.adapter || o.prompt || o.prompt_file || o.resume))
            q4_die("--sft requires --valid and --save-adapter, without inference options");
        if (o.adapter && !o.quaerens_only) q4_die("--adapter requires --quaerens");
        if (o.mtp || o.copy || o.chat || o.bench || o.ppl_file || !o.n_batch ||
            (o.effort_set && o.effort != Q4_EFFORT_OFF))
            q4_die("adapters require effort off and regular decoding");
        o.effort = Q4_EFFORT_OFF;
        o.no_ahead = true;
        if (o.sft && !o.epochs) o.epochs = 10;
    }
    if (o.agents && (o.chat || o.bench || o.ppl_file || o.sft || o.rl || o.probe || o.quaerens_only))
        q4_die("--agents is available only in the coding agent");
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
    if (!o.ctx_set && (o.sft || o.rl)) o.n_ctx = 4096;
    else if (o.agent && !o.ctx_set) o.n_ctx = 131072;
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

/* 5b. REINFORCE con base leave-one-out su risposte complete.
 *
 * Per ogni domanda si generano più traiettorie indipendenti dalla stessa
 * politica. La proiezione congelata resta sul dispositivo. I logit attivi
 * usano il riferimento C anche per il campionamento, così la probabilità
 * differenziata è quella che ha effettivamente generato l'azione.
 * Il verificatore legge ogni risposta e il risultato dello strumento.
 * I giudizi sono dati esterni, mai dedotti da un nome o da un verdetto. */
typedef struct {
    int begin, end;
    uint64_t id;
    double advantage;
} rl_sample;

static void rl_render(q4_tools *tools, const q4_vocab *v, const q4_tokens *reply,
                      const sft_turn *t, bool complete, q4_buf *out) {
    const int open = q4_vocab_find(v, "<tool_call>"), close = q4_vocab_find(v, "</tool_call>");
    q4_buf body = { 0 }, evidence = { 0 };
    bool inside = false;
    q4_claims_clear(&tools->claims);
    tools->claims.last = t->last_claim;
    q4_quaerens_begin(tools);
    tools->decide_explains = t->decide_explains;
    for (int i = 0; i < reply->n; i++) {
        int32_t tok = reply->data[i];
        size_t len;
        const char *b = q4_token_bytes(v, tok, &len);
        q4_buf_put(out, b, len);
        /* Come in chat, un turno interrotto per lunghezza non esegue
         * chiamate, neppure se il delimitatore della prima è completo. */
        if (!complete) continue;
        if (tok == open) {
            inside = true;
            q4_buf_free(&body);
        } else if (tok == close && inside) {
            inside = false;
            q4_tool_call c = { 0 };
            char err[256];
            if (q4_tool_call_parse(body.s ? body.s : "", body.n, &c, err, sizeof err)) {
                q4_tool_result result = { 0 };
                q4_tool_run(tools, &c, &result);
                if (!strcmp(c.name, "quaerens"))
                    q4_quaerens_observe(tools, q4_tool_arg(&c, "mode"), &result);
                q4_review_action(&evidence, &result);
                q4_tool_result_free(&result);
                q4_tool_call_free(&c);
            } else q4_buf_printf(&evidence, "\nPARSE %s", err);
        } else if (inside && !q4_token_is_control(v, tok)) q4_buf_put(&body, b, len);
    }
    if (inside) q4_buf_puts(&evidence, "\nPARSE incomplete tool call");
    /* Un controllo di terminale incompleto nella risposta non deve
     * consumare l'inizio del registro indipendente. */
    q4_buf_sanitize(out);
    q4_buf_sanitize(&evidence);
    if (evidence.n) q4_buf_put(out, evidence.s, evidence.n);
    q4_buf_free(&body);
    q4_buf_free(&evidence);
}

/* Per confrontare due adattatori isoliamo una sola decisione. La storia
 * viene riletta dai messaggi e dalle chiamate, mai da verdetti forniti nel
 * file. Ripartiamo da zero per ogni riga e usiamo la proiezione della
 * chat anche per la prima previsione. Non si caricano etichette o premi.
 * La risposta può contenere una chiamata: registriamo il nuovo esito,
 * senza darlo in ingresso al turno successivo o usarlo come voto. */
static void probe_replies(q4_model *m, q4_session *s, const char *path, int limit, q4_adapter_phase phase) {
    FILE *f = fopen(path, "r");
    if (!f) q4_die("cannot open probe input: %s", path);
    q4_tools tools = { .quaerens_only = true, .decide_explains = true };
    char err[256];
    if (!q4_tools_init(&tools, ".", err, sizeof err)) q4_die("%s", err);
    if (!q4_quaerens_find(tools.quaerens)) q4_die("probe needs the local Quaerens tool");
    q4_sampler sampler;
    q4_sampler_params greedy = { .temp = 0, .top_k = 1 };
    q4_sampler_init(&sampler, &greedy, m->hp.n_vocab);
    const int end = q4_vocab_find(m->vocab, "<|im_end|>");
    char *line = NULL;
    size_t cap = 0, row = 0;
    ssize_t len;
    while ((len = getline(&line, &cap, f)) >= 0) {
        row++;
        if ((size_t)len != strlen(line)) q4_die("NUL in probe input at row %zu", row);
        if (len && line[len-1] == '\n') line[--len] = 0;
        if (len && line[len-1] == '\r') line[--len] = 0;
        q4_evidence_fields fields = sft_extract_call(line, phase);
        sft_turn t = { 0 };
        q4_quaerens_prefix(m->vocab, Q4_EFFORT_OFF, &t.seq);
        sft_context(m->vocab, line, &t, phase, fields, NULL, NULL, true);
        if ((size_t)t.start+limit-1 > q4_session_n_ctx(s))
            q4_die("probe row %zu exceeds context capacity; increase --ctx", row);
        q4_session_reset(s);
        q4_session_adapter(s, phase);
        q4_tokens reply = { 0 };
        q4_candidates cand;
        bool complete = false;
        int32_t tok = 0;
        for (int i = 0; i < limit; i++) {
            if (!q4_session_eval(s, i ? &tok : t.seq.data, i ? 1 : t.start, 1, &cand, NULL))
                q4_die("probe evaluation failed at row %zu", row);
            tok = q4_sampler_pick(&sampler, &cand);
            q4_tokens_push(&reply, tok);
            if (is_stop(m, tok) || tok == end) { complete = true; break; }
        }
        q4_session_adapter(s, Q4_ADAPTER_OFF);
        q4_buf report = { 0 };
        rl_render(&tools, m->vocab, &reply, &t, complete, &report);
        printf("PROBE %zu %d %s\nPROMPT %s\n", row, reply.n, complete ? "complete" : "truncated", t.prompt);
        if (t.history.n) fputs(t.history.s, stdout);
        if (t.evidence) printf("EVIDENCE %s\n", t.evidence);
        if (t.tool_record) printf("TOOL_RECORD %s\n", t.tool_record);
        printf("REPLY %s\nEND\n", report.s ? report.s : "");
        if (fflush(stdout) || ferror(stdout)) q4_die("cannot write probe output");
        q4_buf_free(&report);
        q4_tokens_free(&reply);
        q4_tokens_free(&t.seq);
        q4_buf_free(&t.history);
        free(t.prompt); free(t.evidence); free(t.tool_record);
    }
    if (ferror(f) || !row) q4_die("empty or unreadable probe input");
    free(line);
    fclose(f);
    q4_sampler_free(&sampler);
    q4_claims_clear(&tools.claims);
}

/* Una riga per ogni azione, incluse le chiusure effettivamente estratte.
 * Il limite di generazione non aggiunge una fine artificiale alla traiettoria. */
static int rl_draw(sft_data *ds, const float *ab, float *logits, float *work, q4_rng *rng, bool first) {
    int row = ds->n++;
    float *base = ds->base+(size_t)row*ds->k;
    float *h = ds->h+(size_t)row*ds->d;
    float z[SFT_R], largest = -INFINITY;
    for (int i = 0; i < ds->v; i++) {
        if (ds->map[i] >= 0) base[ds->map[i]] = logits[i];
        else if (logits[i] > largest) largest = logits[i];
    }
    sft_logits(ds->d, ds->k, h, base, ab, work, z);
    float peak = largest;
    for (int a = 0; a < ds->k; a++) if (work[a] > peak) peak = work[a];
    double mass = 0, rest = 0;
    for (int i = 0; i < ds->v; i++) {
        const int a = ds->map[i];
        if (a >= 0) logits[i] = work[a];
        else rest += expf(logits[i]-largest);
        mass += expf(logits[i]-peak);
    }
    if (!isfinite(mass) || mass <= 0) q4_die("nonfinite policy");
    double r = (q4_rng_next(rng) >> 11)*0x1.0p-53*mass;
    int id = 0;
    for (; id < ds->v-1; id++) {
        r -= expf(logits[id]-peak);
        if (r < 0) break;
    }
    ds->labels[row] = (sft_label){ .first = first, .y = ds->map[id], .target = logits[id],
                                    .largest = largest, .rest = rest ? largest+log(rest) : -INFINITY };
    return id;
}

/* La firma lega ogni voto all'adattatore, alla domanda, alla sequenza
 * generata e all'esito mostrato. Un file di altri tentativi viene rifiutato. */
static void rl_review(const char *path, rl_sample *samples, int total, int group, double mix) {
    fprintf(stderr, "Review %d samples. Expected ID, reward in [-1,1], reason (tab-separated).\n", total);
    FILE *f = fopen(path, "r");
    if (!f) q4_die("cannot open rewards %s", path);
    char *line = NULL;
    size_t cap = 0;
    double *reward = sft_alloc(group, sizeof(double)), *adv = sft_alloc(group, sizeof(double));
    int informative = 0, distinct = 0;
    for (int i = 0; i < total; i++) {
        ssize_t len = getline(&line, &cap, f);
        if (len <= 0 || (size_t)len != strlen(line)) q4_die("missing reward %d", i+1);
        if (len && line[len-1] == '\n') line[--len] = 0;
        if (len && line[len-1] == '\r') line[--len] = 0;
        if (!q4_rl_read_grade(line, samples[i].id, &reward[i%group]))
            q4_die("mismatched ID, invalid reward or missing rationale at row %d", i+1);
        if ((i+1)%group == 0) {
            if (!q4_rl_mixed_advantages(reward, group, adv, mix)) q4_die("invalid reward group");
            bool useful = false, differs = false;
            for (int j = 0; j < group; j++) {
                samples[i+1-group+j].advantage = adv[j];
                if (fabs(adv[j]) > 1e-12) useful = true;
                if (reward[j] != reward[0]) differs = true;
            }
            informative += useful;
            distinct += differs;
        }
    }
    if (getline(&line, &cap, f) >= 0 || ferror(f)) q4_die("unexpected extra rewards or read error");
    fclose(f);
    free(line); free(reward); free(adv);
    fprintf(stderr, "RL informative groups=%d/%d\n", mix ? distinct : informative, total/group);
    if (mix) fprintf(stderr, "RL groups with nonzero advantages=%d/%d\n", informative, total/group);
    if (!informative) q4_die("%s, policy unchanged", mix ? "no nonzero advantages" : "all groups tied");
}

/* La derivata della perdita di una risposta è la somma sulle posizioni,
 * non la media: la probabilità di una traiettoria è il prodotto. Si calcola
 * un solo gradiente per politica, senza riutilizzare campioni dopo il passo. */
static float rl_update(sft_data *ds, rl_sample *samples, int total, const float *weights, float *ab) {
    const size_t np = ((size_t)ds->d+ds->k)*SFT_R;
    double ss = 0;
    for (size_t i = 0; i < (size_t)ds->n*ds->d; i++) ss += (double)ds->h[i]*ds->h[i];
    if (!isfinite(ss) || ss <= 0) q4_die("invalid rollout states");
    float scale = sqrt((double)ds->n*ds->d/ss);
    for (size_t i = 0; i < (size_t)ds->n*ds->d; i++) ds->h[i] *= scale;
    sft_unpack(ds, weights, scale, ab);
    float *g = sft_alloc(np, sizeof(float)), *one = sft_alloc(np, sizeof(float));
    float *old = sft_alloc(ds->k, sizeof(float)), *next = sft_alloc(ds->k, sizeof(float));
    float *trial = sft_alloc(np, sizeof(float));
    double *loss = sft_alloc(ds->n, sizeof(double));
    for (int i = 0; i < total; i++) {
        memset(one, 0, np*sizeof(float));
        for (int r = samples[i].begin; r < samples[i].end; r++)
            loss[r] = sft_loss(ds, r, ab, old, one, NULL);
        for (size_t j = 0; j < np; j++) g[j] += one[j]*(samples[i].advantage/total);
    }
    double norm = 0;
    for (size_t j = 0; j < np; j++) norm += (double)g[j]*g[j];
    norm = sqrt(norm);
    if (!isfinite(norm) || norm <= 1e-12) q4_die("zero or invalid policy gradient");
    /* Riduzione del passo fino a rispettare la divergenza sui prefissi
     * effettivamente visitati. Non è un limite su quesiti ancora ignoti. */
    bool accepted = false;
    for (double step = .1; step >= 1e-8; step *= .5) {
        for (size_t j = 0; j < np; j++) trial[j] = ab[j]-step*g[j]/norm;
        double gain = 0, kl = 0, worst = 0;
        for (int i = 0; i < total; i++) {
            for (int r = samples[i].begin; r < samples[i].end; r++) {
                float z[SFT_R];
                const float *h = ds->h+(size_t)r*ds->d, *b = ds->base+(size_t)r*ds->k;
                gain += samples[i].advantage*(loss[r]-sft_loss(ds, r, trial, next, NULL, NULL));
                sft_logits(ds->d, ds->k, h, b, ab, old, z);
                sft_logits(ds->d, ds->k, h, b, trial, next, z);
                double div = q4_rl_kl(ds->k, old, next, ds->labels[r].rest);
                kl += div;
                if (div > worst) worst = div;
            }
        }
        kl /= ds->n;
        gain /= total;
        if (isfinite(gain) && gain > 0 && kl >= -1e-9 && kl <= .001 && worst <= .05) {
            fprintf(stderr, "RL tokens=%d gradient=%.8g step=%.8g surrogate_gain=%.8g mean_KL=%.8g max_KL=%.8g\n",
                    ds->n, norm, step, gain, kl, worst);
            memcpy(ab, trial, np*sizeof(float));
            accepted = true;
            break;
        }
    }
    if (!accepted) q4_die("no acceptable policy step, weights unchanged");
    free(loss); free(g); free(one); free(old); free(next); free(trial);
    return scale;
}

static void rl_train(q4_model *m, q4_session *s, const char *input, const char *init,
                     const char *rewards, const char *path, int group, int limit, uint64_t seed, q4_adapter_phase phase,
                     double mix) {
    if (access(path, F_OK) == 0) q4_die("output already exists: %s", path);
    if (mix) fprintf(stderr, "RL reward_mix=%.9g\n", mix);
    q4_tokens prefix = { 0 };
    q4_quaerens_prefix(m->vocab, Q4_EFFORT_OFF, &prefix);
    uint64_t key = sft_phase_key(m, prefix, phase);
    float *weights = sft_weights(m, init, phase);
    uint64_t policy = sft_hash(key, weights, ((size_t)m->hp.n_embd+m->hp.n_vocab)*SFT_R*sizeof(float));
    q4_tools tools = { .quaerens_only = true };
    char err[256];
    if (!q4_tools_init(&tools, ".", err, sizeof err)) q4_die("%s", err);
    if (!q4_quaerens_find(tools.quaerens)) q4_die("RL needs the local Quaerens tool");
    sft_data ds = { .v = m->hp.n_vocab, .d = m->hp.n_embd, .phase = phase };
    ds.map = sft_alloc(ds.v, sizeof(int));
    for (int i = 0; i < ds.v; i++) ds.map[i] = -1;
    sft_active_rows(&ds, weights);
    if (!ds.k) q4_die("RL needs a trained adapter");
    FILE *f = fopen(input, "r");
    if (!f) q4_die("cannot open RL prompts: %s", input);
    char *line = NULL;
    size_t cap = 0;
    ssize_t len;
    while ((len = getline(&line, &cap, f)) >= 0) {
        if ((size_t)len != strlen(line)) q4_die("NUL in RL prompt");
        if (len && line[len-1] == '\n') line[--len] = 0;
        if (len && line[len-1] == '\r') line[--len] = 0;
        if (ds.count >= INT_MAX/group/limit) q4_die("too many rollout tokens");
        q4_evidence_fields fields = sft_extract_call(line, phase);
        ds.turn = realloc(ds.turn, (size_t)(ds.count+1)*sizeof(*ds.turn));
        if (!ds.turn) q4_die("out of memory");
        sft_turn *t = &ds.turn[ds.count++];
        *t = (sft_turn){ 0 };
        sft_context(m->vocab, line, t, phase, fields, NULL, NULL, true);
        for (int i = 0; i < ds.count-1; i++)
            if (!strcmp(ds.turn[i].prompt, line) &&
                q4_same_context(ds.turn[i].seq, ds.turn[i].start, t->seq, t->start))
                q4_die("duplicate RL prompt");
        if ((size_t)prefix.n+t->start+limit > q4_session_n_ctx(s))
            q4_die("rollout exceeds context capacity; increase --ctx");
    }
    if (ferror(f) || !ds.count) q4_die("empty or unreadable RL prompts");
    free(line);
    fclose(f);
    const int total = ds.count*group, rows = total*limit;
    rl_sample *samples = sft_alloc(total, sizeof(*samples));
    ds.h = sft_alloc(rows, (size_t)ds.d*sizeof(float));
    ds.base = sft_alloc(rows, (size_t)ds.k*sizeof(float));
    ds.labels = sft_alloc(rows, sizeof(*ds.labels));
    float *ab = sft_alloc(((size_t)ds.d+ds.k)*SFT_R, sizeof(float));
    float *logits = sft_alloc(ds.v, sizeof(float)), *work = sft_alloc(ds.k, sizeof(float));
    sft_unpack(&ds, weights, 1, ab);
    q4_rng rng;
    q4_rng_seed(&rng, seed);
    char cache[PATH_MAX];
    if (!q4_temp_pattern(cache, sizeof cache, "q4-rl-XXXXXX")) q4_die("invalid temporary directory for RL");
    int fd = mkstemp(cache);
    if (fd < 0) q4_die("cannot create RL prefix cache");
    close(fd);
    if (!q4_session_eval(s, prefix.data, prefix.n, 0, NULL, NULL) || !q4_session_save(s, cache, key)) {
        unlink(cache);
        q4_die("cannot store RL prefix");
    }
    const int im_end = q4_vocab_find(m->vocab, "<|im_end|>");
    fprintf(stderr, "RL policy=%016llx samples=%d group=%d limit=%d seed=%llu\n",
            (unsigned long long)policy, total, group, limit, (unsigned long long)seed);
    for (int i = 0; i < total; i++) {
        const sft_turn t = ds.turn[i/group];
        if ((i && !q4_session_load(s, cache, key)) ||
            !q4_session_eval(s, t.seq.data, t.start-1, 0, NULL, NULL)) {
            unlink(cache);
            q4_die("RL prompt failed");
        }
        int32_t tok = t.seq.data[t.start-1];
        q4_tokens reply = { 0 };
        samples[i].begin = ds.n;
        for (int j = 0; j < limit; j++) {
            if (!q4_session_features(s, &tok, 1, 1, logits, ds.h+(size_t)ds.n*ds.d)) {
                unlink(cache);
                q4_die("policy evaluation failed");
            }
            tok = rl_draw(&ds, ab, logits, work, &rng, !j);
            q4_tokens_push(&reply, tok);
            if (is_stop(m, tok) || tok == im_end) break;
        }
        samples[i].end = ds.n;
        q4_buf report = { 0 };
        const bool complete = is_stop(m, tok) || tok == im_end;
        rl_render(&tools, m->vocab, &reply, &t, complete, &report);
        uint64_t id = sft_hash(policy, &i, sizeof i);
        id = sft_hash(id, t.seq.data, (size_t)t.seq.n*sizeof(int32_t));
        id = sft_hash(id, reply.data, (size_t)reply.n*sizeof(int32_t));
        samples[i].id = sft_hash(id, report.s, report.n);
        printf("SAMPLE %d %016llx %d %s\nPROMPT %s\n", i+1, (unsigned long long)samples[i].id,
               reply.n, complete ? "complete" : "truncated", t.prompt);
        if (t.history.n && i % group == 0) fputs(t.history.s, stdout);
        if (t.evidence) printf("EVIDENCE %s\n", t.evidence);
        if (t.tool_record && i % group == 0) printf("TOOL_RECORD %s\n", t.tool_record);
        printf("REPLY %s\nEND\n", report.s ? report.s : "");
        if (fflush(stdout) || ferror(stdout)) { unlink(cache); q4_die("cannot write review log"); }
        q4_buf_free(&report);
        q4_tokens_free(&reply);
    }
    unlink(cache);
    q4_claims_clear(&tools.claims);
    rl_review(rewards, samples, total, group, mix);
    float scale = rl_update(&ds, samples, total, weights, ab);
    sft_export(path, &ds, key, ab, scale);
    sft_verify(m, s, path, &ds, prefix, 0, ab, scale);
    fprintf(stderr, "Saved RL adapter %s\n", path);
    for (int i = 0; i < ds.count; i++) {
        q4_tokens_free(&ds.turn[i].seq);
        free(ds.turn[i].prompt);
        free(ds.turn[i].evidence);
        free(ds.turn[i].tool_record);
        q4_buf_free(&ds.turn[i].history);
    }
    free(ds.turn); free(ds.map); free(ds.labels); free(ds.h); free(ds.base);
    free(weights); free(work); free(logits); free(samples); free(ab);
    q4_tokens_free(&prefix);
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
                  .tok_open = q4_vocab_find(m->vocab, m->arch == Q4_MISTRAL5_NANO ? "[THINK]" : "<think>"),
                  .tok_close = q4_vocab_find(m->vocab, m->arch == Q4_MISTRAL5_NANO ? "[/THINK]" : "</think>") };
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
    if (m->embedded_vision) return vision_ctx = q4_vision_load(NULL, m);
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
 * them. The two times are in milliseconds. */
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
    const bool native = q4_mistral_direct(s, smp) && (!steps_path || q4_session_copy(s));
    if (!eval_prompt(s, prompt, start, im, native ? 0 : k, native ? NULL : &cand, NULL)) return -1;
    /* the presence penalty counts the prompt's tokens too */
    for (int i = 0; i < prompt->n; i++) q4_sampler_accept(smp, prompt->data[i]);
    *t_prompt_ms = q4_now_ms() - t0;

    FILE *steps = steps_path ? fopen(steps_path, "wb") : NULL;
    const size_t rows = native ? 1 + Q4_COPY_MAX : 1;
    float *step_logits = steps ? malloc(rows * m->hp.n_vocab * sizeof *step_logits) : NULL;
    if (steps_path && !step_logits) q4_die("cannot write %s", steps_path);

    /* Con la decodifica diretta il gruppo è già nella sessione, compreso l'eventuale
     * terminatore. Negli altri casi si valuta il token dopo la stampa
     * e si lascia al chiamante la chiusura del turno. */
    t0 = q4_now_ms();
    int n_gen = 0;
    display_begin(d, prompt);
    while (n_gen < n_predict) {
        const int room = (int)(q4_session_n_ctx(s) - q4_session_pos(s)) - 8;
        if (room <= 0) break;
        int32_t ids[1 + Q4_COPY_MAX];
        int count = 1;
        if (native) {
            const int left = n_predict - n_gen;
            count = q4_mistral_decode(s, smp, left < room ? left : room, true, ids, step_logits);
            if (count < 1) { n_gen = -1; break; }
        } else {
            ids[0] = q4_sampler_pick(smp, &cand);
        }
        for (int j = 0; j < count; ++j) {
            const int32_t tok = ids[j];
            if (!native) q4_sampler_accept(smp, tok);
            if (generated) q4_tokens_push(generated, tok);
            n_gen++;
            if (is_stop(m, tok)) break;
            size_t len;
            const char *b = q4_token_bytes(m->vocab, tok, &len);
            display_token(d, tok, b, len);
        }
        fflush(stdout);
        const bool ended = is_stop(m, ids[count-1]);
        if (!native && !ended && !q4_session_eval(s, ids, 1, k, &cand, step_logits)) { n_gen = -1; break; }
        const size_t values = (size_t)(count - (int)ended) * m->hp.n_vocab;
        if (steps && fwrite(step_logits, sizeof *step_logits, values, steps) != values) q4_die("cannot write %s", steps_path);
        if (ended) break;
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
static void bench_round(const q4_model *m, q4_session *s, const int32_t *pp, int n_pp, int n_tg, double *t_pp, double *t_tg) {
    q4_candidates cand;
    const bool native = m->arch == Q4_MISTRAL5_NANO;
    q4_session_reset(s);
    double t0 = q4_now_ms();
    if (!q4_session_eval(s, pp, n_pp, native ? 0 : 1, native ? NULL : &cand, NULL)) q4_die("benchmark prefill failed");
    *t_pp = q4_now_ms() - t0;
    if (native) {
        q4_sampler sampler;
        const q4_sampler_params p = { .top_k = 1, .top_p = 1 };
        q4_sampler_init(&sampler, &p, (int32_t)m->hp.n_vocab);
        t0 = q4_now_ms();
        for (int done = 0; done < n_tg;) {
            int32_t ids[1 + Q4_COPY_MAX];
            int count = q4_mistral_decode(s, &sampler, n_tg - done, false, ids, NULL);
            if (count < 1) q4_die("Nano benchmark decode failed");
            done += count;
        }
        *t_tg = q4_now_ms() - t0;
        q4_sampler_free(&sampler);
        return;
    }
    int32_t tok = cand.id[0];
    t0 = q4_now_ms();
    for (int i = 0; i < n_tg; i++) {
        if (!q4_session_eval(s, &tok, 1, 1, &cand, NULL)) q4_die("benchmark decode failed");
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

/* Il prefisso è un lotto senza uscite, come nelle chat della squadra.
 * Le sessioni hanno cache separate. Una prova fuori tempo confronta
 * l'intero vocabolario, le altre verificano la sequenza a ogni giro.
 * Nella misura di estensione il ripristino precede il cronometro. */
static void bench_context(q4_model *m, const opts *o, const q4_session_params *sp, const int32_t *pp, int n) {
    const bool paired = !o->bench_extend;
    const int prefix = paired ? o->bench_prefix : n - o->bench_extend;
    if (m->arch != Q4_QWEN4EXP || (prefix <= 0 && !o->bench_batch) || prefix >= n)
        q4_die("context comparisons require Qwen4 and a valid prompt split");
    q4_session_params alt = *sp;
    if (o->bench_batch) alt.n_batch = (uint32_t)o->bench_batch;
    q4_session *sessions[2] = {q4_session_new(m, sp), paired ? q4_session_new(m, &alt) : NULL};
    if (q4_session_n_ctx(sessions[0]) < (uint32_t)(n + o->bench_tg)) q4_die("benchmark exceeds model context");
    if (o->mtp && !q4_session_mtp(sessions[0])) q4_die("model has no MTP block");
    q4_prefix *cache = NULL;
    const size_t row = (size_t)m->hp.n_vocab * sizeof(float);
    float *ref = malloc(row), *logits = malloc(row);
    int32_t *ids = malloc((size_t)o->bench_tg * sizeof *ids);
    if (!ref || !logits || !ids) q4_die("out of memory");
    printf("prefix %d suffix %d tg %d\nrep arm prefix_ms suffix_ms ttft_ms suffix_tps tg_tps\n",
           prefix, n-prefix, o->bench_tg);
    for (int rep = -2; rep < o->bench_reps; ++rep) {
        const int rounds = rep == -2 ? 2 : paired ? (rep < 0 ? 2 : 4) : 1;
        for (int i = 0; i < rounds; ++i) {
            const bool second = paired ? (i == 1 || i == 2) : (rep != -2 || i != 0);
            q4_session *s = sessions[paired && second];
            q4_session_reset(s);
            bool hit = false;
            const double start = q4_now_ms();
            if (prefix && (second || rep == -2)) {
                if (!q4_session_prefill_shared(s, pp, prefix, &cache, &hit) || hit != second)
                    q4_die("could not cache or restore benchmark prefix");
            } else if (prefix && !q4_session_eval(s, pp, prefix, 0, NULL, NULL)) q4_die("benchmark prefix failed");
            const double ready = q4_now_ms();
            q4_candidates cand;
            if (!q4_session_eval(s, pp + prefix, n - prefix, 1, &cand, rep == -2 ? logits : NULL))
                q4_die("benchmark suffix failed");
            const double first = q4_now_ms();
            if (rep == -2 && !i) memcpy(ref, logits, row);
            else if (rep == -2 && memcmp(ref, logits, row)) q4_die("context comparison changed logits");
            for (int j = 0; j < o->bench_tg; ++j) {
                const int32_t tok = cand.id[0];
                if (!q4_session_eval(s, &tok, 1, 1, &cand, NULL)) q4_die("benchmark decode failed");
            }
            const double end = q4_now_ms();
            const q4_tokens *history = q4_session_tokens(s);
            if (history->n != n + o->bench_tg || memcmp(pp, history->data, (size_t)n * sizeof *pp))
                q4_die("benchmark history mismatch");
            if (rep == -2 && !i) memcpy(ids, history->data+n, (size_t)o->bench_tg * sizeof *ids);
            else if (memcmp(ids, history->data+n, (size_t)o->bench_tg * sizeof *ids))
                q4_die("benchmark changed greedy tokens");
            if (rep >= 0) {
                printf("%3d %c %.4f %.4f %.4f %.4f %.4f\n", rep, paired ? (second ? 'B' : 'A') : 'E',
                       ready-start, first-ready, first-(paired ? start : ready), (n-prefix)*1e3/(first-ready),
                       o->bench_tg*1e3/(end-first));
                fflush(stdout);
            }
        }
    }
    q4_prefix_free(cache);
    q4_session_free(sessions[0]);
    if (sessions[1]) q4_session_free(sessions[1]);
    free(ids);
    free(logits);
    free(ref);
}

/* --bench: in a session of its own, rounds of bench_round: the prefill of
 * bench_pp fixed tokens (in chunks of --batch), then bench_tg decode steps;
 * the tokens per second of both, a line a round. The first round is the
 * warm-up and is not printed (AGENTS.md: warm-up excluded).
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
    if (o->bench_streams) {
        sp.mtp = o->mtp;
        sp.copy = o->copy;
        q4_bench_streams(m, &sp, pp, n_pp, o->bench_streams, o->bench_tg, o->bench_reps, o->participant, o->bench_window);
        free(pp);
        return;
    }
    if (o->bench_prefix || o->bench_extend || o->bench_batch) {
        sp.mtp = o->mtp;
        sp.copy = o->copy;
        bench_context(m, o, &sp, pp, n_pp);
        free(pp);
        return;
    }
    q4_session *s = q4_session_new(m, &sp);
    sp.mtp = o->mtp;
    sp.copy = o->copy;
    q4_session *spec = o->mtp || o->copy ? q4_session_new(m, &sp) : NULL;
    if (spec && o->mtp && !q4_session_mtp(spec)) q4_die("--mtp: the model file has no MTP block");
    double t_pp, t_tg;

    if (!spec) {
        printf("rep  pp%-5d tok/s  tg%-5d tok/s\n", n_pp, o->bench_tg);
        for (int r = -1; r < o->bench_reps; r++) {           /* rep -1 is the warm-up, not reported */
            bench_round(m, s, pp, n_pp, o->bench_tg, &t_pp, &t_tg);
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
                bench_round(m, arm ? spec : s, pp, n_pp, o->bench_tg, &t_pp, &t_tg);
                /* Una sequenza diversa può scegliere esperti diversi.
                 * Confrontiamo gli id fuori dalla finestra di misura. */
                if (i && m->arch == Q4_MISTRAL5_NANO) {
                    const q4_tokens *a = q4_session_tokens(s), *b = q4_session_tokens(spec);
                    if (a->n != n_pp + o->bench_tg || a->n != b->n ||
                        memcmp(a->data + n_pp, b->data + n_pp, (size_t)o->bench_tg * sizeof *a->data))
                        q4_die("Nano speculative benchmark diverged from regular greedy decoding");
                }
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
static bool chat_reread(q4_model *m, q4_session *s, q4_effort from, q4_effort to, const char *system, kept_images *kp, bool bar, bool *lost) {
    enum { STEP = 2048 };
    const uint32_t n_ctx = q4_session_n_ctx(s);
    const q4_tokens *now = q4_session_tokens(s);
    q4_tokens head_old = { 0 }, head_new = { 0 }, rest = { 0 };
    /* In Qwen il livello precede il sistema. Manteniamo il confine del
     * primo blocco di prefill anche quando il sistema è molto lungo. */
    const char *prefix = q4_vocab_tekken(m->vocab) ? system : NULL;
    q4_chat_system(m->vocab, from, NULL, prefix, &head_old);
    q4_chat_system(m->vocab, to, NULL, prefix, &head_new);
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
                if (chat_reread(m, s, effort, e, o->system, &kept, bar, &lost)) effort = e;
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
        /* DS4 può avere già registrato la fine del turno come secondo
         * token della coppia. Non aggiungerla due volte. */
        q4_tokens close = { 0 };
        const bool ended = ng > 0 && is_stop(m, gen.data[gen.n - 1]);
        const bool committed = ended && q4_mistral_direct(s, &smp);
        if (ended && !committed) q4_tokens_push(&close, gen.data[gen.n - 1]);
        if (!committed || gen.data[gen.n - 1] != m->hp.tok_eos)
            q4_chat_close_assistant(m->vocab, &close);
        if (ng < 0 || !q4_session_eval(s, close.data, close.n, 0, NULL, NULL)) {
            fprintf(stderr, "\nq4: evaluation failed, starting a new conversation\n");
            q4_session_reset(s);
            q4_sampler_forget(&smp);
            kept_free(&kept);
            first = true;
        }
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

/* Anche un rifiuto dei dati conclude la sessione prima della distruzione
 * dei dispositivi Metal. q4_die passa da exit, quindi da questo gestore. */
static q4_session *training_session;
static q4_model *training_model;
static void release_training(void) {
    q4_session *s = training_session;
    q4_model *m = training_model;
    training_session = NULL;
    training_model = NULL;
    if (s) q4_session_free(s);
    if (m) q4_model_free(m);
}

/* Più processi, ciascuno con il proprio caricatore, modello e squadra.
 * Il padre non apre Metal. Ogni figlio segnala la fine del prefill e
 * aspetta il via su un canale privato. I tempi monotoni sono confrontabili
 * sullo stesso Mac. Si conta una volta sola l'intervallo dal primo inizio
 * all'ultima fine, compreso lo sbilanciamento fra le istanze. */
typedef struct {
    pid_t pid;
    FILE *input;
    double start, end;
    unsigned long long rss;
} instance_run;

static bool start_instance(instance_run *run, char **args) {
    int fd[2];
    if (socketpair(AF_UNIX, SOCK_STREAM, 0, fd)) return false;
    bool ok = false;
    if (fd[0] <= STDERR_FILENO || fd[1] <= STDERR_FILENO || fcntl(fd[0], F_SETFD, FD_CLOEXEC) < 0) goto done;
    posix_spawn_file_actions_t actions;
    if (posix_spawn_file_actions_init(&actions)) goto done;
    if (!posix_spawn_file_actions_adddup2(&actions,fd[1],STDIN_FILENO) &&
        !posix_spawn_file_actions_adddup2(&actions,fd[1],STDOUT_FILENO) &&
        !posix_spawn_file_actions_addclose(&actions,fd[1])) {
        run->input = fdopen(fd[0],"r");
        if (run->input) {
            pid_t pid;
            int rc = posix_spawnp(&pid, args[0], &actions, NULL, args, environ);
            if (!rc) { run->pid = pid; ok = true; }
            else fprintf(stderr,"cannot start q4: %s\n",strerror(rc));
        }
    }
    posix_spawn_file_actions_destroy(&actions);
done:
    close(fd[1]);
    if (!run->input) close(fd[0]);
    return ok;
}

static int bench_instances(const opts *o, int argc, char **argv) {
    instance_run runs[Q4_TEAM_MAX] = {0};
    char **args = malloc(((size_t)argc+1)*sizeof *args);
    if (!args) q4_die("out of memory");
    memcpy(args,argv,((size_t)argc+1)*sizeof *args);
    args[o->instance_arg] = "--bench-participant";
    const int count = o->instances;
    const double tokens = (double)o->bench_tg * o->bench_streams;
    bool ok = false;
    for (int i = 0; i < count; ++i) {
        char number[16];
        snprintf(number,sizeof number,"%d",i+1);
        args[o->instance_arg+1] = number;
        if (!start_instance(&runs[i],args)) goto done;
    }
    signal(SIGPIPE, SIG_IGN);
    printf("instances %d streams_each %d tg %d\nrep wall_ms total_tps mean_stream_tps",count,o->bench_streams,o->bench_tg);
    for (int i = 0; i < count; ++i) printf(" p%d_tps p%d_rss_mib",i+1,i+1);
    putchar('\n');
    for (int rep = 0; rep < o->bench_reps; ++rep) {
        char line[160];
        for (int i = 0; i < count; ++i) {
            if (!fgets(line,sizeof line,runs[i].input) || strcmp(line,"ready\n")) goto done;
        }
        for (int i = 0; i < count; ++i) {
            ssize_t n;
            do n = write(fileno(runs[i].input),"g",1); while (n < 0 && errno == EINTR);
            if (n != 1) goto done;
        }
        double start = INFINITY, end = 0;
        for (int i = 0; i < count; ++i) {
            instance_run *r = &runs[i];
            if (!fgets(line,sizeof line,r->input) ||
                sscanf(line,"%lf %lf %llu",&r->start,&r->end,&r->rss) != 3 ||
                !isfinite(r->start) || !isfinite(r->end) || r->start >= r->end) goto done;
            if (r->start < start) start = r->start;
            if (r->end > end) end = r->end;
        }
        const double total = tokens*count*1e3/(end-start);
        printf("%d %.4f %.4f %.4f",rep,end-start,total,total/(count*o->bench_streams));
        for (int i = 0; i < count; ++i)
            printf(" %.4f %.2f", tokens*1e3/(runs[i].end-runs[i].start),runs[i].rss/1048576.0);
        putchar('\n');
        fflush(stdout);
        /* Nessuna istanza anticipa la preparazione del giro seguente. */
        for (int i = 0; i < count; ++i) {
            ssize_t n;
            do n = write(fileno(runs[i].input),"a",1); while (n < 0 && errno == EINTR);
            if (n != 1) goto done;
        }
    }
    ok = true;
done:
    free(args);
    for (int i = 0; i < count; ++i) {
        if (runs[i].input) fclose(runs[i].input);
        if (!ok && runs[i].pid > 0) kill(runs[i].pid, SIGTERM);
    }
    for (int i = 0; i < count; ++i) {
        if (runs[i].pid <= 0) continue;
        int status;
        pid_t rc;
        do rc = waitpid(runs[i].pid,&status,0); while (rc < 0 && errno == EINTR);
        if (rc < 0 || !WIFEXITED(status) || WEXITSTATUS(status)) ok = false;
    }
    if (!ok) fprintf(stderr,"q4: incomplete multi-process benchmark\n");
    return ok ? 0 : 1;
}

/* One mode a run, chosen in this order: --bench, --ppl, --agent, the
 * interactive chat (--chat without -p or -f), then a prompt: its dumps
 * (--dump-tokens, --dump-image-embd, --dump-logits), or a completion or one
 * chat turn. Exits 0, or with the agent's status; 2 for a usage error and
 * 1 for a fatal one (q4_die). */
int main(int argc, char **argv) {
    opts o = parse(argc, argv);
    if (o.instances) return bench_instances(&o, argc, argv);
    if (!o.verbose) ggml_log_set(quiet_log, NULL);

    /* An agent without a task, on a terminal, has the screen to itself
     * (q4_agent_params.own_screen). It is cleared here, before the load,
     * which takes seconds, and names the file being loaded until the agent
     * writes its opening. -v leaves the screen as it is, for the load's log. */
    const bool own_screen = !o.sft && !o.rl && !o.probe && o.agent && !o.prompt && !o.prompt_file && !o.verbose && q4_term_menu_possible();
    if (own_screen) {
        char file[128];
        q4_weights_name(o.model, NULL, file, sizeof file);
        q4_term_clear();
        printf("loading %s ...\n", file);
        fflush(stdout);
    }

    /* the model, and the modes that use their own sessions */
    q4_model_params mp = { .n_threads = o.n_threads, .use_gpu = !o.cpu, .verbose = o.verbose,
                           .ple_warm = o.ple_warm, .ple_readers = o.ple_readers, .n_ctx = o.n_ctx, .n_batch = o.n_batch,
                           .tokens_only = o.dump_tokens && !o.n_images && !o.agent && !o.bench && !o.ppl_file && (o.prompt || o.prompt_file),
                           .mistral_mtp = o.mtp };
    q4_model *m = o.sft_replay ? q4_model_metadata(o.model, o.ple) : q4_model_load(o.model, o.ple, &mp);
    if (m->arch == Q4_MISTRAL5_NANO) {
        if (o.sft || o.rl || o.probe || o.adapter || o.answer_adapter || o.repair_adapter ||
            o.force_qsa || o.force_dense || o.mmproj || o.prompt_cache)
            q4_die("Mistral 5 Nano uses embedded vision. Qwen options are incompatible");
        if (o.chat || o.agent) {
            if (!o.temp_set) o.sp.temp = 1;
            if (!o.top_p_set) o.sp.top_p = 1;
            if (!o.min_p_set) o.sp.min_p = 0.05f;
            if (!o.presence_set) o.sp.presence_penalty = 0;
        }
        if (o.mtp && o.dump_steps)
            q4_die("Nano MTP does not return every logit row. Remove --mtp for --dump-steps");
        if (o.mtp && o.sp.presence_penalty != 0)
            q4_die("Nano MTP requires --presence 0");
        if (o.mtp && o.n_batch < 2) q4_die("Nano MTP requires --batch >= 2");
        if (o.mtp) q4_log("q4: Mistral 5 Nano native MTP enabled (DS4 sampling)");
        if (o.copy && (o.cpu || o.n_batch < 2)) q4_die("Nano --copy requires Metal and --batch >= 2");
        if (o.copy) q4_log("q4: Mistral 5 Nano context copy enabled (Metal verification)");
    }
    if (o.adapter) sft_load(m, o.adapter, Q4_ADAPTER_CALL);
    if (o.answer_adapter) sft_load(m, o.answer_adapter, Q4_ADAPTER_ANSWER);
    if (o.repair_adapter) sft_load(m, o.repair_adapter, Q4_ADAPTER_REPAIR);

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
    q4_session *s = o.sft_replay || (m->arch == Q4_MISTRAL5_NANO && mp.tokens_only) ? NULL : q4_session_new(m, &sp);

    if (o.rl || o.sft || o.probe) {
        training_session = s;
        training_model = m;
        if (atexit(release_training)) {
            release_training();
            q4_die("cannot register training cleanup");
        }
        q4_adapter_phase phase = o.after_tool ? Q4_ADAPTER_ANSWER :
                                 o.after_unsupported ? Q4_ADAPTER_REPAIR : Q4_ADAPTER_CALL;
        if (o.probe) probe_replies(m, s, o.probe, o.n_predict, phase);
        else if (o.rl) rl_train(m, s, o.rl, o.init_adapter, o.rewards, o.save_adapter, o.samples,
                           o.n_predict, o.sp.seed, phase, o.reward_mix);
        else sft_train(m, s, o.sft, o.valid, o.save_adapter, o.epochs, &sp,
                       o.init_adapter, o.rejected, o.sft_cache, o.preference_weight, o.valid_rejected, o.sft_rate, phase,
                       o.choice_weight, o.turn_balance, o.route_weight, o.route_balance, o.evidence_weight,
                       o.swap_weight, o.swap_weight_set,
                       o.sft_replay ? !o.cpu : m->gpu != NULL, o.sft_report, o.sft_share, o.select_route,
                       o.edit_balance_set, o.edit_balance);
        release_training();
        return 0;
    }
    if (o.agent) {
        if (o.n_images > 0) q4_die("--image is not used with --agent: name the file in the task (the agent has a view_image tool)");
        if (o.system) q4_die("--system is not used with --agent: the instructions are the working directory's AGENTS.md");
        image_loader loader = { m, &o };
        /* has_vision says whether a projector is there; it is loaded at the
         * first image (agent_load_image) */
        char *proj = o.quaerens_only || m->arch == Q4_MISTRAL5_NANO ? NULL : o.mmproj ? strdup(o.mmproj) : q4_vision_find(o.model, q4_model_name(m), m->hp.n_embd);
        const q4_agent_params ap = {
            .agents = o.agents, .session = sp,
            .quaerens_only = o.quaerens_only,
            .cwd = o.cwd, .prompt = prompt_text, .effort = o.effort, .sp = o.sp,
            .n_predict = o.n_predict_set ? o.n_predict : INT_MAX, .max_steps = o.max_steps, .yes = o.yes,
            .no_web = o.no_web, .chrome_attach = o.chrome_attach, .resume = o.resume, .trace = o.trace, .verbose = o.verbose,
            .own_screen = own_screen, .has_vision = !o.quaerens_only && (proj != NULL || m->embedded_vision), .load_image = agent_load_image, .image_user = &loader,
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
        if (ng < 0) q4_die("generation failed");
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
