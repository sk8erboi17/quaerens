/* qwen4_cdp.c - the agent's browser: a Chrome driven over the DevTools Protocol.
 *
 * The web tools open pages in a real, visible Chrome and read what it
 * rendered, so pages built by scripts work and the user sees where the agent
 * goes. By default it is a Chrome of the agent's own: a separate instance
 * with its own profile ($HOME/.q4/browser, no accounts, no cookies of the
 * user), started on the first web call after the user allowed it and closed
 * when q4 exits. With attach set the agent uses the Chrome that is already
 * running instead, with the user's logged-in sessions; that is opt-in.
 *
 * The protocol (CDP) is JSON over one WebSocket. Chrome writes the port and
 * the path of its browser endpoint to the file DevToolsActivePort in its
 * profile directory, so no HTTP discovery is needed (it is also what works
 * when remote debugging was enabled from chrome://inspect). The agent keeps
 * one tab: Target.createTarget, Target.attachToTarget with flatten, and then
 * Page.navigate and Runtime.evaluate in that tab's session. The page is
 * turned into Markdown by a script that walks the rendered DOM.
 *
 * A tab of the agent's must not stay behind in the user's Chrome. One the
 * agent lost hold of (the connection dropped, the tab stopped answering, a
 * Ctrl-C cut the call that opened it or attached to it) becomes an orphan:
 * its id is kept, across a new connection too, and it is closed at the next
 * web call or when q4 exits (close_orphans). A Ctrl-C while Chrome opens a
 * tab leaves no id at all: the reply that carries it comes later, and is
 * recognized by the id of the command given up on (late_reply).
 *
 * What a page says is data. It reaches the model as a tool result, tokenized
 * without control tokens, under a line that says so. */
#include <arpa/inet.h>
#include <ctype.h>
#include <errno.h>
#include <fcntl.h>
#include <netinet/in.h>
#include <poll.h>
#include <spawn.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <unistd.h>

#include "qwen4.h"

extern char **environ;

/* WS_MAX_MESSAGE: the largest message ws_read accepts, all its frames
 * together. CDP_TIMEOUT_MS: the wait for a command's reply where no other
 * is given. LOAD_TIMEOUT_MS: the wait for Page.navigate's reply, and then
 * for the page to be ready (wait_ready); docs/AGENT.md, section 5, says
 * 25 s. */
#define WS_MAX_MESSAGE  (64u << 20)
#define CDP_TIMEOUT_MS  20000
#define LOAD_TIMEOUT_MS 25000

/* The most orphan tabs, and calls given up on, that are remembered: a tab
 * is lost to each web call cut short at most, so a few are enough; past
 * that the oldest is forgotten. */
#define MAX_ORPHANS 8

struct q4_web {
    q4_web_params p;
    char   profile[PATH_MAX];     /* Chrome's user data directory */
    int    fd;                    /* the browser's WebSocket, -1 when closed */
    unsigned char *rb;            /* owned: bytes received and not yet consumed */
    size_t rn, rcap;              /* bytes in rb, and its size */
    int    next_id;               /* the id of the next command (cdp) */
    char  *target, *session;      /* owned: the agent's tab and its session */
    char  *orphan[MAX_ORPHANS];   /* owned: tabs of the agent's to close (close_orphans) */
    int    n_orphan;
    int    lost[MAX_ORPHANS];     /* ids of Target.createTarget calls given up on (late_reply) */
    int    n_lost;
    bool   started;               /* this session started the browser */
    bool   allowed;               /* the user said yes */
    pid_t  child;                 /* the browser when it was started directly (Q4_CHROME) */
};

/* ============================================================================
 * JSON, as far as the protocol needs it
 * ========================================================================== */

/* The reader builds no tree. A value is a pointer into the message's text,
 * which must end with a NUL; a key is found by skipping the values before
 * it, and only strings are decoded, into a q4_buf. */

/* Skips JSON's whitespace: space, tab, newline, carriage return. */
static const char *jws(const char *p) {
    while (*p == ' ' || *p == '\t' || *p == '\n' || *p == '\r') p++;
    return p;
}

/* p at the opening quote: the byte after the closing one. NULL when the
 * text ends before it. */
static const char *skip_string(const char *p) {
    for (p++; *p && *p != '"'; p++) if (*p == '\\' && p[1]) p++;
    return *p == '"' ? p + 1 : NULL;
}

/* How: a string ends at its closing quote; an object or an array at the
 * bracket that brings the nesting back to zero, the strings inside skipped
 * whole so that their brackets do not count; a number, true, false or null
 * at the next ',', '}', ']' or whitespace. Only the end is looked for:
 * brackets are counted, not matched, and a scalar is not checked. The
 * whitespace before the value is skipped, the whitespace after it is not. */
const char *q4_json_skip(const char *p) {
    p = jws(p);
    if (*p == '"') return skip_string(p);
    if (*p == '{' || *p == '[') {
        for (int depth = 0;;) {
            if (*p == '"') {
                p = skip_string(p);
                if (!p) return NULL;
                continue;
            }
            if (*p == '\0') return NULL;
            if (*p == '{' || *p == '[') depth++;
            else if ((*p == '}' || *p == ']') && --depth == 0) return p + 1;
            p++;
        }
    }
    const char *q = p;
    while (*q && *q != ',' && *q != '}' && *q != ']' && !isspace((unsigned char) *q)) q++;
    return q > p ? q : NULL;
}

/* How: the members of the object at obj are walked in order, and the value
 * of each key that is not the one asked for is skipped whole, so that a key
 * of a nested object never matches. A key is compared with the raw text
 * between its quotes: one written with escapes would not match (CDP's keys
 * are plain names). The pointer returned is into obj, at the value's first
 * byte; NULL also when obj is not an object, or is malformed before the
 * key. */
const char *q4_json_get(const char *obj, const char *key) {
    const char *p = jws(obj);
    if (*p != '{') return NULL;
    const size_t kn = strlen(key);
    for (p = jws(p + 1); *p == '"';) {
        const char *ke = skip_string(p);
        if (!ke) return NULL;
        const bool hit = (size_t) (ke - p) == kn + 2 && memcmp(p + 1, key, kn) == 0;
        p = jws(ke);
        if (*p != ':') return NULL;
        p = jws(p + 1);
        if (hit) return p;
        p = q4_json_skip(p);
        if (!p) return NULL;
        p = jws(p);
        if (*p == ',') p = jws(p + 1);
    }
    return NULL;
}

/* The value of the four hex digits at p; -1 at the first byte that is not
 * one, so it never reads past the NUL that ends the text. */
static int hex4(const char *p) {
    int v = 0;
    for (int i = 0; i < 4; i++) {
        const int c = (unsigned char) p[i];
        if (!isxdigit(c)) return -1;
        v = v * 16 + (isdigit(c) ? c - '0' : tolower(c) - 'a' + 10);
    }
    return v;
}

/* Appends code point cp (at most U+10FFFF) in UTF-8: up to U+007F one byte
 * 0xxxxxxx; up to U+07FF 110xxxxx 10xxxxxx; up to U+FFFF 1110xxxx and two
 * 10xxxxxx; beyond, 11110xxx and three 10xxxxxx. The bits of cp fill the
 * x's from the left, most significant first. */
static void put_utf8(q4_buf *b, unsigned cp) {
    char u[4];
    size_t n;
    if (cp < 0x80)         { u[0] = (char) cp; n = 1; }
    else if (cp < 0x800)   { u[0] = (char) (0xc0 | (cp >> 6)); u[1] = (char) (0x80 | (cp & 0x3f)); n = 2; }
    else if (cp < 0x10000) { u[0] = (char) (0xe0 | (cp >> 12)); u[1] = (char) (0x80 | ((cp >> 6) & 0x3f));
                             u[2] = (char) (0x80 | (cp & 0x3f)); n = 3; }
    else                   { u[0] = (char) (0xf0 | (cp >> 18)); u[1] = (char) (0x80 | ((cp >> 12) & 0x3f));
                             u[2] = (char) (0x80 | ((cp >> 6) & 0x3f)); u[3] = (char) (0x80 | (cp & 0x3f)); n = 4; }
    q4_buf_put(b, u, n);
}

/* How: every byte but the backslash is copied as it is, so UTF-8 stays
 * UTF-8. JSON's escapes are \" \\ \/ \b \f \n \r \t and \uXXXX, which names
 * one UTF-16 code unit: a character beyond U+FFFF is written as two, a high
 * surrogate (D800-DBFF) then a low one (DC00-DFFF), and its code point is
 * 0x10000 + ((hi - 0xD800) << 10) + (lo - 0xDC00). A surrogate without its
 * partner stands for no character and becomes U+FFFD. Any other escaped
 * byte stands for itself. false when p is not at a string, at a \u without
 * four hex digits, or when the text ends before the closing quote; out may
 * then hold a part of the string. */
bool q4_json_string(const char *p, q4_buf *out) {
    p = jws(p);
    if (*p != '"') return false;
    /* so that out->s is a string even when this one is empty */
    q4_buf_put(out, "", 0);
    for (p++; *p && *p != '"'; p++) {
        if (*p != '\\') { q4_buf_put(out, p, 1); continue; }
        switch (*++p) {
            case 'n': q4_buf_put(out, "\n", 1); break;
            case 't': q4_buf_put(out, "\t", 1); break;
            case 'r': q4_buf_put(out, "\r", 1); break;
            case 'b': q4_buf_put(out, "\b", 1); break;
            case 'f': q4_buf_put(out, "\f", 1); break;
            case 'u': {
                int cp = hex4(p + 1);
                if (cp < 0) return false;
                p += 4;
                if (cp >= 0xd800 && cp <= 0xdbff && p[1] == '\\' && p[2] == 'u') {     /* a surrogate pair */
                    const int lo = hex4(p + 3);
                    if (lo >= 0xdc00 && lo <= 0xdfff) { cp = 0x10000 + ((cp - 0xd800) << 10) + (lo - 0xdc00); p += 6; }
                }
                if (cp >= 0xd800 && cp <= 0xdfff) cp = 0xfffd;                         /* a lone surrogate */
                put_utf8(out, (unsigned) cp);
                break;
            }
            case '\0': return false;
            default: q4_buf_put(out, p, 1);                 /* \" \\ \/ */
        }
    }
    return *p == '"';
}

/* How: '"' and the backslash get a backslash before them; newline, tab and
 * carriage return their letter escapes; the other control characters
 * \u00XX. Every other byte, UTF-8 included, is copied as it is, which JSON
 * allows. */
void q4_json_quote(q4_buf *out, const char *s) {
    q4_buf_put(out, "\"", 1);
    for (; *s; s++) {
        const unsigned char c = (unsigned char) *s;
        if (c == '"' || c == '\\') { q4_buf_put(out, "\\", 1); q4_buf_put(out, s, 1); }
        else if (c == '\n') q4_buf_puts(out, "\\n");
        else if (c == '\t') q4_buf_puts(out, "\\t");
        else if (c == '\r') q4_buf_puts(out, "\\r");
        else if (c < 0x20) q4_buf_printf(out, "\\u%04x", c);
        else q4_buf_put(out, s, 1);
    }
    q4_buf_put(out, "\"", 1);
}

/* The string at KEY1 (or KEY1.KEY2) of a reply's "result"; NULL if absent. */
static char *reply_str(const char *msg, const char *k1, const char *k2) {
    const char *v = q4_json_get(msg, "result");
    if (v) v = q4_json_get(v, k1);
    if (v && k2) v = q4_json_get(v, k2);
    q4_buf b = { 0 };
    if (!v || !q4_json_string(v, &b)) { q4_buf_free(&b); return NULL; }
    return q4_buf_take(&b);
}

/* ============================================================================
 * WebSocket (RFC 6455)
 * ========================================================================== */

/* Just what a client of Chrome needs. A frame is a header, a masking key
 * when there is one, and the payload:
 *
 *   byte 0    FIN (bit 7: the last frame of its message), three reserved
 *             bits (0, as no extension was negotiated), the opcode (bits 0-3)
 *   byte 1    MASK (bit 7) and a length: 0-125 is the length; 126: it is in
 *             the next 2 bytes; 127: in the next 8 (big-endian, top bit 0)
 *   4 bytes   the masking key, when MASK is set
 *
 * A client masks every frame it sends, with a fresh unpredictable key, and
 * the server closes the connection on a frame that is not masked; the
 * server masks none. Payload byte i is XORed with key byte i % 4, which
 * masks and unmasks alike. Our messages go out as one text frame each;
 * what comes in may be split in fragments, with control frames between
 * them: ws_read joins the one and answers the other. */

/* Appends one frame to out: FIN set, opcode, the shortest length form that
 * holds len, mask, and the payload XORed with mask. */
static void frame(q4_buf *out, int opcode, const char *payload, size_t len, const unsigned char mask[4]) {
    unsigned char h[14];
    size_t n = 0;
    h[n++] = (unsigned char) (0x80 | opcode);              /* FIN: one frame per message */
    if (len < 126) {
        h[n++] = (unsigned char) (0x80 | len);             /* a client always masks */
    } else if (len < 65536) {
        h[n++] = 0x80 | 126;
        h[n++] = (unsigned char) (len >> 8);
        h[n++] = (unsigned char) len;
    } else {
        h[n++] = 0x80 | 127;
        for (int i = 7; i >= 0; i--) h[n++] = (unsigned char) ((uint64_t) len >> (8 * i));
    }
    memcpy(h + n, mask, 4);
    n += 4;
    q4_buf_put(out, (const char *) h, n);
    const size_t at = out->n;
    q4_buf_put(out, payload, len);
    for (size_t i = 0; i < len; i++) out->s[at + i] = (char) ((unsigned char) out->s[at + i] ^ mask[i & 3]);
}

void q4_ws_frame(q4_buf *out, const char *payload, size_t len, const unsigned char mask[4]) {
    frame(out, 0x1, payload, len, mask);
}

/* How: bytes 0 and 1, then the extended length when byte 1 announces one.
 * The size returned does not count the masking key: when *masked, its 4
 * bytes follow the header (ws_read adds them). The reserved bits are not
 * checked, nor the top bit of a 64-bit length. */
size_t q4_ws_header(const unsigned char *b, size_t n, bool *fin, int *opcode, bool *masked, uint64_t *len) {
    if (n < 2) return 0;
    *fin = (b[0] & 0x80) != 0;
    *opcode = b[0] & 0x0f;
    *masked = (b[1] & 0x80) != 0;
    const unsigned l7 = b[1] & 0x7f;
    if (l7 < 126) { *len = l7; return 2; }
    if (l7 == 126) {
        if (n < 4) return 0;
        *len = ((uint64_t) b[2] << 8) | b[3];
        return 4;
    }
    if (n < 10) return 0;
    *len = 0;
    for (int i = 0; i < 8; i++) *len = (*len << 8) | b[2 + i];
    return 10;
}

/* Takes id (owned) into the orphans, to be closed by close_orphans. When
 * the list is full the oldest is forgotten. */
static void add_orphan(q4_web *w, char *id) {
    if (!id) return;
    if (w->n_orphan == MAX_ORPHANS) {
        free(w->orphan[0]);
        memmove(w->orphan, w->orphan + 1, (MAX_ORPHANS - 1) * sizeof *w->orphan);
        w->n_orphan--;
    }
    w->orphan[w->n_orphan++] = id;
}

/* Closes the connection and drops what belonged to it: the bytes not yet
 * read, the tab's session and the calls given up on, which mean nothing on
 * another connection. The tab itself may still be open in the browser: it
 * becomes an orphan, which the next connection closes, and the next
 * tab_ready opens another. */
static void ws_close(q4_web *w) {
    if (w->fd >= 0) close(w->fd);
    w->fd = -1;
    w->rn = 0;
    w->n_lost = 0;
    free(w->session);
    add_orphan(w, w->target);
    w->session = w->target = NULL;
}

/* Sends all n bytes, in as many send() calls as that takes. The socket
 * blocks, so this waits while its send buffer is full, with no deadline.
 * On failure the connection is closed and err says it was lost. */
static bool ws_send(q4_web *w, const char *data, size_t n, char *err, size_t err_size) {
    for (size_t off = 0; off < n;) {
        const ssize_t s = send(w->fd, data + off, n - off, 0);
        if (s < 0 && errno == EINTR) continue;
        if (s <= 0) {
            snprintf(err, err_size, "the connection to the browser was lost");
            ws_close(w);
            return false;
        }
        off += (size_t) s;
    }
    return true;
}

/* Receives at least one more byte; false at the deadline, on Ctrl-C or when
 * the browser closed the connection.
 *
 * deadline is a q4_now_ms time. The bytes go to the end of w->rb, which
 * grows so that each recv has 64 KiB free at least. The wait is cut in
 * polls of 100 ms at most, so that a Ctrl-C is seen while nothing comes.
 * When the browser closed, the connection is closed here too; at the
 * deadline and on Ctrl-C it stays open. */
static bool ws_fill(q4_web *w, double deadline, char *err, size_t err_size) {
    for (;;) {
        if (q4_agent_interrupted) { snprintf(err, err_size, "interrupted by the user"); return false; }
        const double left = deadline - q4_now_ms();
        if (left <= 0) { snprintf(err, err_size, "the browser did not answer in time"); return false; }
        struct pollfd pfd = { .fd = w->fd, .events = POLLIN };
        if (poll(&pfd, 1, left > 100 ? 100 : (int) left + 1) <= 0) continue;
        if (w->rcap - w->rn < 65536) {
            w->rcap = w->rcap ? 2 * w->rcap : 1 << 17;
            w->rb = realloc(w->rb, w->rcap);
            if (!w->rb) q4_die("out of memory");
        }
        const ssize_t r = recv(w->fd, w->rb + w->rn, w->rcap - w->rn, 0);
        if (r > 0) { w->rn += (size_t) r; return true; }
        if (r < 0 && (errno == EINTR || errno == EAGAIN)) continue;
        snprintf(err, err_size, "the browser closed the connection");
        ws_close(w);
        return false;
    }
}

static void ws_consume(q4_web *w, size_t n) {
    memmove(w->rb, w->rb + n, w->rn - n);
    w->rn -= n;
}

/* Base64 (RFC 4648) of in[0..n), with '=' padding, as a string in out,
 * which needs 4 * ((n + 2) / 3) + 1 bytes. */
static void base64(const unsigned char *in, size_t n, char *out) {
    static const char tab[] = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    size_t o = 0;
    for (size_t i = 0; i < n; i += 3) {
        const unsigned v = ((unsigned) in[i] << 16) | (i + 1 < n ? (unsigned) in[i + 1] << 8 : 0) | (i + 2 < n ? in[i + 2] : 0);
        out[o++] = tab[v >> 18];
        out[o++] = tab[(v >> 12) & 63];
        out[o++] = i + 1 < n ? tab[(v >> 6) & 63] : '=';
        out[o++] = i + 2 < n ? tab[v & 63] : '=';
    }
    out[o] = '\0';
}

/* Connects to ws://127.0.0.1:port/path and upgrades the connection.
 *
 * The opening handshake (RFC 6455, section 4) is an HTTP/1.1 GET with
 * "Upgrade: websocket", "Connection: Upgrade", version 13 and a
 * Sec-WebSocket-Key of 16 random bytes in base64. The server agrees with
 * status 101 (Switching Protocols) and a Sec-WebSocket-Accept header, the
 * base64 of the SHA-1 of the key followed by the GUID
 * 258EAFA5-E914-47DA-95CA-C5AB0DC85B11; from the blank line that ends its
 * response on, both sides speak in frames. Only the status line is checked
 * here, not the accept value. No extension is offered, so none is used.
 *
 * timeout_ms bounds the wait for the response; a port where nothing listens
 * fails at once. On failure err says why and the socket is closed. */
static bool ws_open(q4_web *w, int port, const char *path, int timeout_ms, char *err, size_t err_size) {
    const int fd = socket(AF_INET, SOCK_STREAM, 0);
    if (fd < 0) { snprintf(err, err_size, "socket: %s", strerror(errno)); return false; }
    struct sockaddr_in sa;
    memset(&sa, 0, sizeof sa);
    sa.sin_family = AF_INET;
    sa.sin_port = htons((uint16_t) port);
    sa.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    const int one = 1;
    /* a send on a connection the browser closed fails with EPIPE, instead
     * of raising SIGPIPE, whose default action would end q4 */
    setsockopt(fd, SOL_SOCKET, SO_NOSIGPIPE, &one, sizeof one);
    if (connect(fd, (struct sockaddr *) &sa, sizeof sa) != 0) {
        snprintf(err, err_size, "no browser listens on port %d", port);
        close(fd);
        return false;
    }
    w->fd = fd;
    w->rn = 0;

    /* the request */
    unsigned char key[16];
    char key64[32];
    arc4random_buf(key, sizeof key);
    base64(key, sizeof key, key64);
    q4_buf req = { 0 };
    q4_buf_printf(&req, "GET %s HTTP/1.1\r\nHost: 127.0.0.1:%d\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                        "Sec-WebSocket-Key: %s\r\nSec-WebSocket-Version: 13\r\n\r\n", path, port, key64);
    bool ok = ws_send(w, req.s, req.n, err, err_size);
    q4_buf_free(&req);

    /* the response, up to its blank line; what follows it is frames already,
     * and stays in the buffer */
    const double deadline = q4_now_ms() + timeout_ms;
    size_t head = 0;
    while (ok && head == 0) {
        for (size_t i = 0; i + 4 <= w->rn && head == 0; i++) if (memcmp(w->rb + i, "\r\n\r\n", 4) == 0) head = i + 4;
        if (head == 0) ok = ws_fill(w, deadline, err, err_size);
    }
    if (ok && (w->rn < 12 || memcmp(w->rb, "HTTP/1.1 101", 12) != 0)) {
        size_t n = 0;
        while (n < w->rn && n < 60 && w->rb[n] != '\r' && w->rb[n] != '\n') n++;
        snprintf(err, err_size, "the browser refused the debugging connection (%.*s)", (int) n, (const char *) w->rb);
        ok = false;
    }
    if (!ok) { ws_close(w); return false; }
    ws_consume(w, head);
    return true;
}

/* The next whole message (owned by the caller), control frames answered.
 *
 * Opcodes (RFC 6455, section 5): 0x1 text and 0x2 binary begin a message,
 * 0x0 continues it, and the frame with FIN set ends it. 0x8 close, 0x9 ping
 * and 0xA pong are control frames: never fragmented, they may come between
 * the fragments of a message. A ping is answered with a pong that carries
 * its payload; a close ends the connection, without the close frame the RFC
 * would have us send back; pongs and unknown opcodes are dropped. A masked
 * frame, which a server must not send, is unmasked rather than refused.
 *
 * NULL with err at the deadline (a q4_now_ms time) and on Ctrl-C, with the
 * connection left open; and when the connection is lost, the browser closes
 * it, or a frame or a message is larger than WS_MAX_MESSAGE, with the
 * connection closed. */
static char *ws_read(q4_web *w, double deadline, char *err, size_t err_size) {
    q4_buf msg = { 0 };
    for (;;) {
        bool fin = false, masked = false;
        int op = 0;
        uint64_t len = 0;
        size_t h;
        /* until the buffer holds a whole frame: header, masking key, payload.
         * The length is checked before it is added to anything: a 64-bit one
         * with its top bit set would wrap the sum. */
        while ((h = q4_ws_header(w->rb, w->rn, &fin, &op, &masked, &len)) == 0 || len > WS_MAX_MESSAGE ||
               w->rn < h + (masked ? 4 : 0) + len) {
            if (h != 0 && len > WS_MAX_MESSAGE) {
                snprintf(err, err_size, "the browser sent a message of %llu bytes", (unsigned long long) len);
                ws_close(w);
                q4_buf_free(&msg);
                return NULL;
            }
            if (!ws_fill(w, deadline, err, err_size)) { q4_buf_free(&msg); return NULL; }
        }
        /* the payload, unmasked in place with the key after the header */
        unsigned char *pl = w->rb + h + (masked ? 4 : 0);
        if (masked) for (uint64_t i = 0; i < len; i++) pl[i] ^= w->rb[h + (i & 3)];
        if (op == 0x9) {                                   /* ping: answer with its payload */
            unsigned char mask[4];
            q4_buf pong = { 0 };
            arc4random_buf(mask, sizeof mask);
            frame(&pong, 0xA, (const char *) pl, (size_t) len, mask);
            char e2[64];
            const bool sent = ws_send(w, pong.s, pong.n, e2, sizeof e2);
            q4_buf_free(&pong);
            if (!sent) { snprintf(err, err_size, "%s", e2); q4_buf_free(&msg); return NULL; }
        } else if (op == 0x8) {
            snprintf(err, err_size, "the browser closed the connection");
            ws_close(w);
            q4_buf_free(&msg);
            return NULL;
        } else if (op <= 0x2) {
            /* the limit holds for the message, its fragments together; both
             * terms are within it here, so the sum cannot wrap */
            if (len > WS_MAX_MESSAGE - msg.n) {
                snprintf(err, err_size, "the browser sent a message of %llu bytes", (unsigned long long) (msg.n + len));
                ws_close(w);
                q4_buf_free(&msg);
                return NULL;
            }
            q4_buf_put(&msg, (const char *) pl, (size_t) len);
        }
        ws_consume(w, h + (masked ? 4 : 0) + (size_t) len);
        if (op <= 0x2 && fin) return q4_buf_take(&msg);
    }
}

/* ============================================================================
 * The DevTools Protocol: commands and their replies
 * ========================================================================== */

/* A message that carries the id of a Target.createTarget given up on
 * (cdp): the tab it opened is taken into the orphans. Other messages are
 * left alone. */
static void late_reply(q4_web *w, const char *msg, int id) {
    for (int i = 0; i < w->n_lost; i++) {
        if (w->lost[i] != id) continue;
        add_orphan(w, reply_str(msg, "targetId", NULL));
        w->lost[i] = w->lost[--w->n_lost];
        return;
    }
}

/* Sends a command and returns its reply (owned), skipping events; NULL with
 * the protocol's message in err when the command failed. session is NULL for
 * browser-level commands.
 *
 * A command is {"id", "method", "params"}; its reply carries the same id and
 * either "result" or "error" ({"code", "message"}). A message without an id
 * is an event ({"method", "params"}): nothing here waits for one (readiness
 * is polled, see wait_ready), so events are read and dropped. The commands
 * for a tab go over this same connection with the "sessionId" of a
 * flattened session (see tab_ready).
 *
 * params is the text of a JSON object (NULL: {}), and method a plain name:
 * both are written as they are. timeout_ms bounds the wait for the reply.
 * After a timeout or a Ctrl-C the connection stays open, and the late reply
 * is dropped by a later call, as its id is not the one that call waits for;
 * but the command was sent and the browser carries it out. That is why the
 * id of a Target.createTarget given up on is kept: its reply names a tab
 * that nobody would close (late_reply). */
static char *cdp(q4_web *w, const char *session, const char *method, const char *params, int timeout_ms,
                 char *err, size_t err_size) {
    if (w->fd < 0) { snprintf(err, err_size, "the browser is not connected"); return NULL; }
    const int id = w->next_id++;
    q4_buf m = { 0 }, f = { 0 };
    q4_buf_printf(&m, "{\"id\":%d,\"method\":\"%s\",\"params\":%s", id, method, params ? params : "{}");
    if (session) { q4_buf_puts(&m, ",\"sessionId\":"); q4_json_quote(&m, session); }
    q4_buf_puts(&m, "}");
    unsigned char mask[4];
    /* a fresh, unpredictable key for every frame (RFC 6455, 5.3) */
    arc4random_buf(mask, sizeof mask);
    q4_ws_frame(&f, m.s, m.n, mask);
    const bool sent = ws_send(w, f.s, f.n, err, err_size);
    q4_buf_free(&m);
    q4_buf_free(&f);
    if (!sent) return NULL;
    /* the reply: the first message that carries this id */
    const double deadline = q4_now_ms() + timeout_ms;
    for (;;) {
        char *msg = ws_read(w, deadline, err, err_size);
        if (!msg) {
            if (w->fd >= 0 && strcmp(method, "Target.createTarget") == 0) {
                if (w->n_lost == MAX_ORPHANS) {             /* forget the oldest */
                    memmove(w->lost, w->lost + 1, (MAX_ORPHANS - 1) * sizeof *w->lost);
                    w->n_lost--;
                }
                w->lost[w->n_lost++] = id;
            }
            return NULL;
        }
        const char *v = q4_json_get(msg, "id");
        if (!v || atoi(v) != id) {                          /* an event, or the reply to a call given up on */
            if (v) late_reply(w, msg, atoi(v));
            free(msg);
            continue;
        }
        const char *e = q4_json_get(msg, "error");
        if (!e) return msg;
        q4_buf text = { 0 };
        const char *em = q4_json_get(e, "message");
        if (em && q4_json_string(em, &text)) snprintf(err, err_size, "%s: %s", method, text.s);
        else snprintf(err, err_size, "%s failed", method);
        q4_buf_free(&text);
        free(msg);
        return NULL;
    }
}

/* Evaluates a script in the agent's tab; its string value, owned ("" when
 * the value is not a string).
 *
 * With returnByValue, Runtime.evaluate sends the value itself back as JSON,
 * not a handle to an object in the page; with awaitPromise, a promise is
 * waited for and what it resolves to is the value. The reply's result holds
 * the value at result.value, and exceptionDetails when the script threw:
 * then NULL, with the exception's description in err. */
static char *eval(q4_web *w, const char *expr, int timeout_ms, char *err, size_t err_size) {
    q4_buf p = { 0 };
    q4_buf_puts(&p, "{\"expression\":");
    q4_json_quote(&p, expr);
    q4_buf_puts(&p, ",\"returnByValue\":true,\"awaitPromise\":true}");
    char *msg = cdp(w, w->session, "Runtime.evaluate", p.s, timeout_ms, err, err_size);
    q4_buf_free(&p);
    if (!msg) return NULL;
    const char *res = q4_json_get(msg, "result");
    const char *exc = res ? q4_json_get(res, "exceptionDetails") : NULL;
    if (exc) {
        char *what = NULL;
        const char *ex = q4_json_get(exc, "exception");
        const char *d = ex ? q4_json_get(ex, "description") : NULL;
        q4_buf b = { 0 };
        if (d && q4_json_string(d, &b)) what = q4_buf_take(&b); else q4_buf_free(&b);
        snprintf(err, err_size, "the script that reads the page failed: %.200s", what ? what : "exception");
        free(what);
        free(msg);
        return NULL;
    }
    char *s = reply_str(msg, "result", "value");
    free(msg);
    if (!s) s = strdup("");
    if (!s) q4_die("out of memory");
    return s;
}

/* Waits ms milliseconds; false when the user interrupted. */
static bool nap(int ms) {
    for (const double end = q4_now_ms() + ms; q4_now_ms() < end;) {
        if (q4_agent_interrupted) return false;
        usleep(20 * 1000);
    }
    return !q4_agent_interrupted;
}

/* ============================================================================
 * The browser: finding, starting or attaching to Chrome
 * ========================================================================== */

/* How: Chrome writes DevToolsActivePort in its user data directory when its
 * debugging port is open: a line with the port, then the path of the
 * browser's WebSocket endpoint (/devtools/browser/ and an id). The port
 * must be 1-65535 and end its line with '\n'; the path must begin with '/'
 * and fit in path_size with its NUL. */
bool q4_web_parse_active_port(const char *text, int *port, char *path, size_t path_size) {
    char *e;
    const long p = strtol(text, &e, 10);
    if (e == text || p < 1 || p > 65535 || *e != '\n') return false;
    const char *s = e + 1;
    const size_t n = strcspn(s, "\r\n");
    if (n == 0 || n >= path_size || s[0] != '/') return false;
    memcpy(path, s, n);
    path[n] = '\0';
    *port = (int) p;
    return true;
}

/* Port and path from the profile's DevToolsActivePort; false when there is
 * no such file or it does not parse. A file left by a Chrome that is gone
 * parses as well: only a connection tells. */
static bool read_active_port(const q4_web *w, int *port, char *path, size_t path_size) {
    char file[PATH_MAX + 32], text[512];
    snprintf(file, sizeof file, "%s/DevToolsActivePort", w->profile);
    FILE *f = fopen(file, "r");
    if (!f) return false;
    const size_t n = fread(text, 1, sizeof text - 1, f);
    fclose(f);
    text[n] = '\0';
    return q4_web_parse_active_port(text, port, path, path_size);
}

/* A line for the user on stderr, indented, in grey unless stderr is not a
 * terminal or NO_COLOR is set. */
static void say(const char *text) {
    const bool color = isatty(STDERR_FILENO) && !getenv("NO_COLOR");
    fprintf(stderr, "%s  %s%s\n", color ? "\033[90m" : "", text, color ? "\033[0m" : "");
}

/* With p.verbose, a line of the browser's steps on stderr ("q4: browser:
 * "): how it was reached, the tabs opened and closed, the pages loaded.
 * Nothing otherwise. */
static void step(const q4_web *w, const char *fmt, ...) __attribute__((format(printf, 2, 3)));
static void step(const q4_web *w, const char *fmt, ...) {
    if (!w->p.verbose) return;
    char line[512];
    va_list ap;
    va_start(ap, fmt);
    vsnprintf(line, sizeof line, fmt, ap);
    va_end(ap);
    q4_log("q4: browser: %s", line);
}

/* Starts the agent's own Chrome on a free debugging port and connects.
 *
 * With Q4_CHROME set that executable is spawned, and stays a child of q4
 * (w->child); otherwise the first of apps found in /Applications is
 * launched through open(1), which returns once it has launched it. Then
 * DevToolsActivePort is looked for every 200 ms, 100 times at most, until a
 * connection to the port it names works. Ctrl-C stops the wait. On success
 * w->started is set, so that q4_web_free closes this browser; false with
 * err otherwise.
 *
 * Checklist: docs/AGENT.md lists apps (Q4_CHROME, in the table of
 * variables) and quotes the first two flags of the command line (section
 * 5). */
static bool chrome_start(q4_web *w, char *err, size_t err_size) {
    static const char *const apps[] = { "Google Chrome", "Chromium", "Google Chrome Canary", "Brave Browser", "Microsoft Edge", NULL };
    char file[PATH_MAX + 32], dir_arg[PATH_MAX + 32], app[128] = "";
    /* the profile directory and the ones above it */
    for (char *s = w->profile + 1;; s++) {
        if (*s != '/' && *s != '\0') continue;
        const char c = *s;
        *s = '\0';
        mkdir(w->profile, 0700);
        *s = c;
        if (c == '\0') break;
    }
    snprintf(file, sizeof file, "%s/DevToolsActivePort", w->profile);
    unlink(file);                                           /* a stale one would name a dead port */
    snprintf(dir_arg, sizeof dir_arg, "--user-data-dir=%s", w->profile);

    const char *argv[24];
    int a = 0;
    const char *bin = getenv("Q4_CHROME");
    const bool direct = bin && *bin;
    if (direct) {
        argv[a++] = bin;
    } else {
        for (int i = 0; apps[i] && !app[0]; i++) {
            char p[256];
            snprintf(p, sizeof p, "/Applications/%s.app", apps[i]);
            if (access(p, F_OK) == 0) snprintf(app, sizeof app, "%s", apps[i]);
        }
        if (!app[0]) {
            snprintf(err, err_size, "no Chrome in /Applications: set Q4_CHROME to the executable of a Chromium-based browser");
            return false;
        }
        /* open -g: in the background, the terminal keeps the focus; -n: a new instance */
        bin = "/usr/bin/open";
        argv[a++] = "open"; argv[a++] = "-g"; argv[a++] = "-n"; argv[a++] = "-a"; argv[a++] = app; argv[a++] = "--args";
    }
    /* port 0: Chrome takes a free port, and names it in DevToolsActivePort */
    argv[a++] = "--remote-debugging-port=0";
    argv[a++] = dir_arg;
    argv[a++] = "--no-first-run";
    argv[a++] = "--no-default-browser-check";
    argv[a++] = "--disable-sync";
    argv[a++] = "--use-mock-keychain";
    argv[a++] = "--password-store=basic";
    argv[a++] = "--mute-audio";
    argv[a++] = "about:blank";
    argv[a] = NULL;

    /* the process spawned (Chrome, or open) gets /dev/null for its standard
     * streams and, with POSIX_SPAWN_CLOEXEC_DEFAULT (an Apple extension),
     * none of q4's other descriptors */
    posix_spawn_file_actions_t fa;
    posix_spawnattr_t at;
    posix_spawn_file_actions_init(&fa);
    posix_spawn_file_actions_addopen(&fa, 0, "/dev/null", O_RDONLY, 0);
    posix_spawn_file_actions_addopen(&fa, 1, "/dev/null", O_WRONLY, 0);
    posix_spawn_file_actions_addopen(&fa, 2, "/dev/null", O_WRONLY, 0);
    posix_spawnattr_init(&at);
    posix_spawnattr_setpgroup(&at, 0);                      /* Ctrl-C in the terminal is not for the browser */
    posix_spawnattr_setflags(&at, POSIX_SPAWN_SETPGROUP | POSIX_SPAWN_CLOEXEC_DEFAULT);
    pid_t pid;
    const int rc = posix_spawn(&pid, bin, &fa, &at, (char *const *) argv, environ);
    posix_spawn_file_actions_destroy(&fa);
    posix_spawnattr_destroy(&at);
    if (rc != 0) { snprintf(err, err_size, "cannot start %s: %s", bin, strerror(rc)); return false; }
    if (direct) w->child = pid; else waitpid(pid, NULL, 0);

    /* wait for DevToolsActivePort, and connect to the port it names */
    say("starting the agent's Chrome (its own profile) ...");
    for (int i = 0; i < 100; i++) {
        int port;
        char path[256], e2[160];
        if (!nap(200)) { snprintf(err, err_size, "interrupted by the user"); return false; }
        if (read_active_port(w, &port, path, sizeof path) && ws_open(w, port, path, 3000, e2, sizeof e2)) {
            w->started = true;
            step(w, "started Chrome with the profile %s, port %d", w->profile, port);
            return true;
        }
    }
    snprintf(err, err_size, "Chrome did not open its debugging port (profile %s)", w->profile);
    return false;
}

/* Makes sure the WebSocket to the browser is open. Unless p.approved or an
 * earlier answer was yes, the user is asked first (without p.confirm the
 * answer is no); the question for attach says that pages load with the
 * user's sessions. Then the browser that the profile's DevToolsActivePort
 * names is tried: with attach that is the only way, as the user's Chrome
 * is never started. Otherwise, when nothing answers there, the agent's own
 * Chrome is started (chrome_start). The connection waits 60 s at most with
 * attach, where Chrome may first ask the user to allow it, else 3 s, then
 * chrome_start's time. false with err on a refusal or a failure. */
static bool browser_connect(q4_web *w, char *err, size_t err_size) {
    if (w->fd >= 0) return true;
    if (!w->p.approved && !w->allowed) {
        const char *q = w->p.attach
            ? "Let the agent open pages in YOUR Chrome? They load with your logged-in sessions."
            : "Start a Chrome window for the web tools? It has its own profile, none of your accounts.";
        bool always = false;
        if (!w->p.confirm) {
            snprintf(err, err_size, "the browser needs the user's approval and this session cannot ask for it (q4 --yes approves it)");
            return false;
        }
        if (!w->p.confirm(w->p.confirm_user, q, &always)) {
            snprintf(err, err_size, "the user did not allow the browser. Do not retry: go on without the web or ask the user");
            return false;
        }
        w->allowed = true;
    }
    /* first the browser already running on the profile, if there is one */
    int port;
    char path[256], e2[200] = "";
    if (read_active_port(w, &port, path, sizeof path)) {
        if (w->p.attach) say("connecting to Chrome: allow the remote debugging request if it asks ...");
        if (ws_open(w, port, path, w->p.attach ? 60000 : 3000, e2, sizeof e2)) {
            step(w, "connected to the Chrome running with the profile %s, port %d", w->profile, port);
            return true;
        }
    }
    if (w->p.attach) {
        snprintf(err, err_size, "cannot reach the running Chrome (%s). Remote debugging must be on: chrome://inspect/#remote-debugging",
                 e2[0] ? e2 : "no DevToolsActivePort in its profile");
        return false;
    }
    return chrome_start(w, err, err_size);
}

/* Closes the orphan tabs (see the top of the file), 1 s at most each and
 * whatever the answer: a tab that is gone already gives an error, which is
 * as good. First the replies to the Target.createTarget calls given up on
 * are waited for, 1 s at most in all, as they name tabs to close too.
 *
 * A Ctrl-C does not stop the closing: it cuts each wait short, but the
 * command was sent by then. An orphan stays in the list only when the
 * connection is lost, for the next one. */
static void close_orphans(q4_web *w) {
    char e2[200];
    for (const double end = q4_now_ms() + 1000; w->fd >= 0 && w->n_lost > 0;) {
        char *m = ws_read(w, end, e2, sizeof e2);
        if (!m) break;
        const char *v = q4_json_get(m, "id");
        if (v) late_reply(w, m, atoi(v));
        free(m);
    }
    while (w->fd >= 0 && w->n_orphan > 0) {
        char *id = w->orphan[--w->n_orphan];
        q4_buf c = { 0 };
        q4_buf_puts(&c, "{\"targetId\":");
        q4_json_quote(&c, id);
        q4_buf_puts(&c, "}");
        char *m = cdp(w, NULL, "Target.closeTarget", c.s, 1000, e2, sizeof e2);
        q4_buf_free(&c);
        step(w, "tab %s, left from before: %s", id, m ? "closed" : e2);
        free(m);
        if (w->fd < 0) { add_orphan(w, id); break; }       /* perhaps not sent: for the next connection */
        free(id);
    }
}

/* Asks the browser for a tab; the reply, or NULL. The tab is asked for in
 * the background, so that it does not come to the front. */
static char *new_tab(q4_web *w, char *err, size_t err_size) {
    char e2[200];
    char *m = cdp(w, NULL, "Target.createTarget", "{\"url\":\"about:blank\",\"background\":true}", CDP_TIMEOUT_MS, e2, sizeof e2);
    /* A browser left without windows refuses a background tab: then ask for
     * a window. Not after a Ctrl-C: the browser is opening the tab already,
     * and the window would be one more to close. */
    if (!m && w->fd >= 0 && !q4_agent_interrupted)
        m = cdp(w, NULL, "Target.createTarget", "{\"url\":\"about:blank\",\"newWindow\":true}", CDP_TIMEOUT_MS, err, err_size);
    else if (!m) snprintf(err, err_size, "%s", e2);
    return m;
}

/* Makes sure the agent has a tab to work in.
 *
 * A tab known from before is probed with a trivial Runtime.evaluate (5 s at
 * most); when that fails, it is closed or stuck, and becomes an orphan.
 * Then the browser is connected if need be (browser_connect: it may ask the
 * user and start Chrome), the orphans are closed, a tab is opened and a
 * session attached to it. On success w->target and w->session are set;
 * false with err otherwise, with no tab of the agent's left unaccounted
 * for: one opened but not attached to is an orphan too. */
static bool tab_ready(q4_web *w, char *err, size_t err_size) {
    char e2[200];
    if (w->fd >= 0 && w->session) {
        char *m = cdp(w, w->session, "Runtime.evaluate", "{\"expression\":\"1\"}", 5000, e2, sizeof e2);
        if (m) { free(m); return true; }
        if (q4_agent_interrupted) { snprintf(err, err_size, "interrupted by the user"); return false; }
        /* the tab does not answer: closed, or stuck (with attach it would
         * stay in the user's Chrome); target is NULL, and an orphan
         * already, when the probe lost the connection */
        step(w, "tab %s does not answer", w->target ? w->target : "(connection lost)");
        free(w->session);
        add_orphan(w, w->target);
        w->session = w->target = NULL;
    }
    /* a new tab, in a browser connected (or started) first */
    if (!browser_connect(w, err, err_size)) return false;
    close_orphans(w);
    /* a Ctrl-C meanwhile: asking for a tab now would leave one */
    if (q4_agent_interrupted) { snprintf(err, err_size, "interrupted by the user"); return false; }
    char *m = new_tab(w, err, err_size);
    if (!m && !w->p.attach && !w->started && !q4_agent_interrupted) {
        /* a browser found running that opens no tab is one that is closing (a
         * session that just ended): wait for its port to go, start another */
        int port;
        char path[256];
        ws_close(w);
        for (int i = 0; i < 50 && read_active_port(w, &port, path, sizeof path) && ws_open(w, port, path, 1000, e2, sizeof e2); i++) {
            ws_close(w);
            if (!nap(100)) break;
        }
        if (!chrome_start(w, err, err_size)) return false;
        m = new_tab(w, err, err_size);
    }
    if (!m) return false;
    w->target = reply_str(m, "targetId", NULL);
    free(m);
    if (!w->target) { snprintf(err, err_size, "the browser did not open a tab"); return false; }
    step(w, "tab %s opened", w->target);
    /* Target.attachToTarget gives a session on the tab. With flatten the
     * session's messages travel on this same WebSocket, marked with its
     * sessionId (see cdp); without it each would have to be wrapped in
     * Target.sendMessageToTarget. */
    q4_buf p = { 0 };
    q4_buf_puts(&p, "{\"targetId\":");
    q4_json_quote(&p, w->target);
    q4_buf_puts(&p, ",\"flatten\":true}");
    m = cdp(w, NULL, "Target.attachToTarget", p.s, CDP_TIMEOUT_MS, err, err_size);
    q4_buf_free(&p);
    w->session = m ? reply_str(m, "sessionId", NULL) : NULL;
    if (m && !w->session) snprintf(err, err_size, "the browser did not attach to the tab");
    free(m);
    if (!w->session) {                                      /* a tab with no session is of no use: close it */
        add_orphan(w, w->target);
        w->target = NULL;
        close_orphans(w);
        return false;
    }
    close_orphans(w);                                       /* those the late replies named meanwhile */
    return true;
}

/* Waits until the document is loaded and its text stopped growing.
 *
 * A script run again and again, 250 ms apart, reads document.readyState
 * ("loading", then "interactive" once the document is parsed, then
 * "complete" once its resources are loaded too) and the length of the
 * body's text. The page is ready when it is complete, or still interactive
 * 8 s into the wait, and the length read the same three times in a row; a
 * page with 200 characters or less must also be 4 s into the wait. After
 * LOAD_TIMEOUT_MS the page is read as it is if the script ever answered.
 * false with err otherwise, on Ctrl-C, and when the connection is lost. */
static bool wait_ready(q4_web *w, char *err, size_t err_size) {
    const double t0 = q4_now_ms();
    long last = -1;
    int stable = 0;
    bool seen = false;
    for (;;) {
        char e2[200];
        /* while the page navigates its script context goes away: such errors are retried */
        char *s = eval(w, "document.readyState + '|' + (document.body ? document.body.innerText.length : 0)", 5000, e2, sizeof e2);
        const double el = q4_now_ms() - t0;
        if (s && *s) {
            seen = true;
            const char *bar = strchr(s, '|');
            const long len = bar ? atol(bar + 1) : 0;
            const bool complete = strncmp(s, "complete", 8) == 0;
            if (complete || (strncmp(s, "interactive", 11) == 0 && el > 8000)) {
                stable = len == last ? stable + 1 : 0;
                if (stable >= 2 && (len > 200 || el > 4000)) { free(s); return true; }
            }
            last = len;
        }
        free(s);
        if (w->fd < 0) { snprintf(err, err_size, "the connection to the browser was lost"); return false; }
        if (el > LOAD_TIMEOUT_MS) {
            if (seen) return true;                          /* read what there is */
            snprintf(err, err_size, "the page did not load in %d s", LOAD_TIMEOUT_MS / 1000);
            return false;
        }
        if (!nap(250)) { snprintf(err, err_size, "interrupted by the user"); return false; }
    }
}

/* The wait of q4_web_render: the new document has loaded, and that is
 * all. A page to measure is measured as it stands after its load (then its
 * fonts and two frames, in q4_web_render), not after its text has held
 * still, which wait_ready asks of a page to read and which costs a short
 * page 4 s. q4_web_render marks the document it leaves (__q4_old), so that
 * the "complete" of the old document is not taken for the new one's: each
 * width loads the same address again. */
static bool wait_loaded(q4_web *w, char *err, size_t err_size) {
    const double t0 = q4_now_ms();
    for (;;) {
        char e2[200];
        char *s = eval(w, "window.__q4_old ? 'old' : document.readyState", 5000, e2, sizeof e2);
        const bool done = s && strcmp(s, "complete") == 0;
        free(s);
        if (done) return true;
        if (w->fd < 0) { snprintf(err, err_size, "the connection to the browser was lost"); return false; }
        if (q4_now_ms() - t0 > LOAD_TIMEOUT_MS) {
            snprintf(err, err_size, "the page did not load in %d s", LOAD_TIMEOUT_MS / 1000);
            return false;
        }
        if (!nap(50)) { snprintf(err, err_size, "interrupted by the user"); return false; }
    }
}

/* Loads url in the agent's tab and waits until the page is ready
 * (wait_ready, or with rendered wait_loaded). Page.navigate's reply does
 * not wait for the load; a navigation that failed (net::ERR_NAME_NOT_RESOLVED
 * and the like) is a reply with errorText, which becomes the error here. */
static bool navigate_to(q4_web *w, const char *url, bool rendered, char *err, size_t err_size) {
    const double t0 = q4_now_ms();
    q4_buf p = { 0 };
    q4_buf_puts(&p, "{\"url\":");
    q4_json_quote(&p, url);
    q4_buf_puts(&p, "}");
    char *m = cdp(w, w->session, "Page.navigate", p.s, LOAD_TIMEOUT_MS, err, err_size);
    q4_buf_free(&p);
    if (!m) return false;
    char *et = reply_str(m, "errorText", NULL);
    free(m);
    if (et && *et) {
        snprintf(err, err_size, "cannot load %.300s: %s", url, et);
        free(et);
        return false;
    }
    free(et);
    const bool ok = rendered ? wait_loaded(w, err, err_size) : wait_ready(w, err, err_size);
    step(w, "%.300s %s in %.1f s", url, ok ? "loaded" : "not loaded", (q4_now_ms() - t0) / 1e3);
    return ok;
}

static bool navigate(q4_web *w, const char *url, char *err, size_t err_size) { return navigate_to(w, url, false, err, err_size); }

/* ============================================================================
 * Reading the pages
 * ========================================================================== */

/* Clicks through a consent page that stands before the results: "reject all"
 * if it is offered, else "accept all". Returns the label clicked. */
static const char js_consent[] =
    "(() => {"
    "const clean = s => (s || '').replace(/\\s+/g, ' ').trim().toLowerCase();"
    "const no = ['reject all','rifiuta tutto','tout refuser','alle ablehnen','rechazar todo','alles afwijzen','rejeitar tudo'];"
    "const yes = ['accept all','accetta tutto','tout accepter','alle akzeptieren','aceptar todo','alles accepteren','aceitar tudo','i agree'];"
    "const els = [...document.querySelectorAll('button, [role=button], input[type=submit]')];"
    "for (const list of [no, yes]) for (const el of els) {"
    "  const t = clean(el.innerText || el.value);"
    "  if (t && list.includes(t)) { el.click(); return t; }"
    "}"
    "return '';"
    "})()";

/* The results of a search page: the links that lead away from the engine,
 * each with the text around it (its snippet). When few are found the page's
 * own text follows, so that a refusal or an unknown layout is still readable.
 *
 * Checklist: tool_web_search (qwen4_agent.c) counts the results by the
 * "- [" that begins their lines, and docs/AGENT.md (section 2) says that
 * there are 15 at most. */
static const char js_search[] =
    "(() => {"
    "const clean = s => (s || '').replace(/\\s+/g, ' ').trim();"
    "const reg = h => { const p = h.split('.'); return p.slice(p.length > 2 && p[p.length - 2].length <= 3 ? -3 : -2).join('.'); };"
    "const mine = reg(location.hostname);"
    "const own = h => reg(h) === mine || /(^|\\.)(gstatic|googleusercontent|googleadservices|doubleclick)\\./.test(h);"
    "const seen = new Set(), lines = [];"
    "for (const a of document.querySelectorAll('a[href]')) {"
    "  const r = a.getBoundingClientRect();"
    "  if (r.width === 0 || r.height === 0) continue;"
    "  let u; try { u = new URL(a.href); } catch (e) { continue; }"
    "  if (own(u.hostname)) {"                               /* a redirect through the engine */
    "    const v = u.searchParams.get('uddg') || u.searchParams.get('q') || u.searchParams.get('url');"
    "    if (v && /^https?:/.test(v)) { try { u = new URL(v); } catch (e) { continue; } }"
    "  }"
    "  if (!/^https?:$/.test(u.protocol) || own(u.hostname)) continue;"
    "  const h3 = a.querySelector('h3');"
    "  const text = clean(h3 ? h3.innerText : a.innerText).replace(/[\\[\\]]/g, ' ');"
    "  if (text.length < 3 || seen.has(u.href)) continue;"
    "  seen.add(u.href);"
    "  let box = a.parentElement;"                           /* the smallest box that holds more than the title */
    "  for (let i = 0; i < 5 && box && clean(box.innerText).length < text.length + 60; i++) box = box.parentElement;"
    "  let snip = box ? clean(box.innerText) : '';"
    "  snip = snip.length > 1500 ? '' : snip.replace(clean(h3 ? h3.innerText : a.innerText), ' ').replace(/\\s+/g, ' ').trim().slice(0, 320);"
    "  lines.push('- [' + text.slice(0, 160) + '](' + u.href + ')' + (snip ? '\\n  ' + snip : ''));"
    "  if (lines.length >= 15) break;"
    "}"
    "let text = '# Search results\\nURL: ' + location.href + '\\n\\n' + (lines.join('\\n') || '(no result links were found)');"
    "if (lines.length < 5 && document.body) {"
    "  const copy = document.body.cloneNode(true);"
    "  for (const el of copy.querySelectorAll('select, script, style, noscript, template')) el.remove();"
    "  text += '\\n\\n## Text of the page\\n' + clean(copy.textContent).slice(0, 2000);"
    "}"
    "return text;"
    "})()";

/* The rendered document as Markdown: a walk over the visible DOM in which
 * block elements end a line, headings, list items and quotes get their
 * marker, links keep their address (only the path when it is on the same
 * site, which the visit_page tool accepts back), and <pre> stays verbatim.
 * Unless FULL, navigation, sidebars and footers are left out. The text is a
 * function's body: q4_web_visit wraps it in a function that defines FULL.
 *
 * Checklist: tool_visit_page (qwen4_agent.c) takes the site from the
 * "URL: " line and turns a path given back into an address of that site;
 * the visit_page schema there tells the model about such paths. */
static const char js_page[] =
    "const SKIP = new Set(['SCRIPT','STYLE','NOSCRIPT','TEMPLATE','SVG','CANVAS','IFRAME','VIDEO','AUDIO','OBJECT','EMBED','HEAD',"
    "                      'INPUT','TEXTAREA','SELECT']);"
    "const CHROME = new Set(['NAV','FOOTER','ASIDE']);"
    "const ROLES = /^(navigation|banner|contentinfo|complementary|search)$/;"
    "const here = location.href.split('#')[0];"
    "const short = h => h.startsWith(location.origin + '/') ? h.slice(location.origin.length) : h;"   /* same site: the path */
    "const out = [];"
    "let line = '', size = 0;"
    "const flush = () => {"
    "  const t = line.replace(/[ \\t\\u00a0]+/g, ' ').trim();"
    "  line = '';"
    "  if (!t) return;"
    "  if (/^(-|>|#{1,6})$/.test(t)) { line = t + ' '; return; }"   /* a marker waits for its text */
    "  if (out.length && out[out.length - 1] === t) return;"
    "  out.push(t); size += t.length + 1;"
    "};"
    "const walk = node => {"
    "  if (size > 600000) return;"
    "  if (node.nodeType === 3) { line += node.nodeValue.replace(/\\s+/g, ' '); return; }"
    "  if (node.nodeType !== 1) return;"
    "  const tag = node.tagName.toUpperCase();"
    "  if (SKIP.has(tag) || node.getAttribute('aria-hidden') === 'true') return;"
    "  if (!FULL && (CHROME.has(tag) || ROLES.test(node.getAttribute('role') || ''))) return;"
    "  const cs = getComputedStyle(node);"
    "  if (cs.display === 'none' || cs.visibility === 'hidden') return;"
    "  if (tag === 'BR') { flush(); return; }"
    "  if (tag === 'HR') { flush(); out.push('---'); return; }"
    "  if (tag === 'PRE') { flush(); const t = node.innerText.replace(/\\s+$/, ''); out.push('```\\n' + t + '\\n```'); size += t.length; return; }"
    "  if (tag === 'IMG') { const alt = (node.getAttribute('alt') || '').trim(); if (alt) line += '[image: ' + alt + ']'; return; }"
    "  const cell = tag === 'TD' || tag === 'TH';"
    "  const block = !cell && !/^(inline|contents|ruby)/.test(cs.display);"
    "  if (block) flush();"
    "  const h = /^H([1-6])$/.exec(tag);"
    "  if (h) line += '#'.repeat(Number(h[1])) + ' ';"
    "  else if (tag === 'LI') line += '- ';"
    "  else if (tag === 'BLOCKQUOTE') line += '> ';"
    "  const mark = line.length, rows = out.length;"
    "  for (const c of node.childNodes) walk(c);"
    "  if (node.shadowRoot) for (const c of node.shadowRoot.childNodes) walk(c);"
    "  if (tag === 'A') {"
    "    const href = node.href || '';"
    "    if (/^https?:/.test(href) && href.split('#')[0] !== here) {"
    "      const t = out.length === rows ? line.slice(mark).trim() : '';"
    "      if (t) line = line.slice(0, mark) + '[' + t + '](' + short(href) + ')';"
    "      else if (out.length > rows) out[rows] = '[' + out[rows] + '](' + short(href) + ')';"   /* a link around blocks: its first line */
    "    }"
    "  }"
    "  if (cell) line += ' | ';"
    "  if (block) flush();"
    "};"
    "walk(document.body || document.documentElement);"
    "flush();"
    "const title = (document.title || '').replace(/\\s+/g, ' ').trim();"
    "let text = '# ' + (title || location.href) + '\\nURL: ' + location.href + '\\n';"
    "if (document.contentType && !/html/.test(document.contentType)) text += 'Content type: ' + document.contentType + '\\n';"
    "text += '\\n' + (out.length ? out.join('\\n') : '(the page has no readable text)');"
    "if (size > 600000) text += '\\n[the page is longer: the rest was left out]';"
    "return text;";

/* Appends s percent-encoded: every byte but RFC 3986's unreserved ones
 * (ASCII letters and digits, '-', '_', '.', '~') becomes %XX, a space %20. */
static void url_encode(q4_buf *b, const char *s) {
    for (; *s; s++) {
        const unsigned char c = (unsigned char) *s;
        if (isalnum(c) || c == '-' || c == '_' || c == '.' || c == '~') q4_buf_put(b, s, 1);
        else q4_buf_printf(b, "%%%02X", c);
    }
}

/* How: the engine's result page is loaded: Q4_SEARCH_URL (default
 * DuckDuckGo's HTML page) followed by the percent-encoded query. Two of
 * Google's obstacles are handled: a cookie consent page, on a host whose
 * name begins with "consent.", is clicked through (js_consent); a CAPTCHA
 * page (a /sorry/ path) is left to the user, who has 2 minutes to solve it
 * in the window when q4 runs on a terminal. Then js_search reads the
 * results. It blocks for the load and that wait; Ctrl-C ends it.
 *
 * Checklist: docs/AGENT.md names the default engine (Q4_SEARCH_URL, and
 * section 5). */
char *q4_web_search(q4_web *w, const char *query, char *err, size_t err_size) {
    if (!tab_ready(w, err, err_size)) return NULL;
    const char *base = getenv("Q4_SEARCH_URL");
    q4_buf url = { 0 };
    q4_buf_puts(&url, base && *base ? base : "https://html.duckduckgo.com/html/?q=");
    url_encode(&url, query);
    const bool ok = navigate(w, url.s, err, err_size);
    q4_buf_free(&url);
    if (!ok) return NULL;

    char *href = eval(w, "location.href", 5000, err, err_size);
    if (!href) return NULL;
    if (strstr(href, "://consent.")) {
        char *label = eval(w, js_consent, 5000, err, err_size);
        const bool clicked = label && *label;
        free(label);
        /* the pause lets the click's navigation begin, so that wait_ready
         * does not find the consent page itself still there and complete */
        if (clicked && (!nap(1500) || !wait_ready(w, err, err_size))) { free(href); return NULL; }
        free(href);
        href = eval(w, "location.href", 5000, err, err_size);
        if (!href) return NULL;
    }
    if (strstr(href, "/sorry/")) {
        /* the engine wants a human: the window is visible, so the user can be one */
        const int wait_s = isatty(STDERR_FILENO) ? 120 : 0;
        if (wait_s) say("the search engine shows a CAPTCHA in the agent's Chrome window: solve it there (waiting up to 2 minutes) ...");
        for (int i = 0; i < wait_s && strstr(href, "/sorry/"); i++) {
            free(href);
            if (!nap(1000)) { snprintf(err, err_size, "interrupted by the user"); return NULL; }
            href = eval(w, "location.href", 5000, err, err_size);
            if (!href) return NULL;
        }
        if (strstr(href, "/sorry/")) {
            free(href);
            snprintf(err, err_size, "the search engine refused the search (it asks for a CAPTCHA). Do not retry now: "
                                    "visit a known address instead, or tell the user");
            return NULL;
        }
        if (!wait_ready(w, err, err_size)) { free(href); return NULL; }
    }
    free(href);
    return eval(w, js_search, CDP_TIMEOUT_MS, err, err_size);
}

/* How: the address is checked before anything else (no browser is started
 * for another scheme), the page is loaded with navigate, and js_page runs
 * wrapped in a function that defines FULL. */
char *q4_web_visit(q4_web *w, const char *url, bool full, char *err, size_t err_size) {
    if (strncmp(url, "http://", 7) != 0 && strncmp(url, "https://", 8) != 0) {
        snprintf(err, err_size, "only http:// and https:// addresses can be visited");
        return NULL;
    }
    if (!tab_ready(w, err, err_size) || !navigate(w, url, err, err_size)) return NULL;
    q4_buf js = { 0 };
    q4_buf_printf(&js, "(() => { const FULL = %s; %s })()", full ? "true" : "false", js_page);
    char *text = eval(w, js.s, CDP_TIMEOUT_MS, err, err_size);
    q4_buf_free(&js);
    return text;
}

/* ============================================================================
 * Rendering pages for the design tools
 * ============================================================================
 *
 * The agent's design tools (qwen4_agent.c, "Design") look at a page the way
 * a visitor would at a given width: design_check measures its layout at
 * 1280, 768 and 390 CSS pixels, and see_page takes a screenshot that the
 * vision projector reads. Both use the agent's tab.
 *
 * The width comes from Emulation.setDeviceMetricsOverride, which gives the
 * page a viewport of exactly that many CSS pixels whatever the size of the
 * window. DStudio, whose checks these are, renders with a headless Chrome
 * window instead, and needs an iframe of the exact width because macOS
 * clamps such a window to 500 px; an override has no such floor.
 * deviceScaleFactor 1 keeps one image pixel per CSS pixel, so a page 1280
 * wide gives an image 1280 wide, not 2560 on a Retina screen: the
 * projector's tokens grow with the pixels. mobile stays false: the
 * viewport is the width asked for, as a narrow window would give it, and a
 * page without a viewport meta tag is caught by the source check rather
 * than zoomed out. Scroll bars are hidden, so that the viewport keeps the
 * whole width on a system that shows them.
 *
 * Every width is a fresh load, not a resize of the page loaded before: a
 * script that lays the page out once, at load, would otherwise be measured
 * at the wrong width. The cache is off for these loads, so that a
 * stylesheet the agent has just edited is read again. The page is told
 * that the user prefers reduced motion: a page that honours it (the source
 * check asks for that) shows its final state at once, and a screenshot is
 * not taken halfway through an entrance animation.
 *
 * The agent's tab is opened in the background, and a hidden page runs no
 * rendering steps: no requestAnimationFrame, no IntersectionObserver
 * callback, so a section that a script reveals as it scrolls into view
 * would stay hidden. Emulation.setFocusEmulationEnabled makes the page
 * believe it is the focused, visible one: on Chrome 158 a background tab
 * then reported visibilityState "visible", ran its frames, and revealed
 * such a section after a scroll. Bringing the tab to the front would do
 * the same, but it could raise Chrome over the terminal while the user
 * types, and with attach it would switch the user's own tab. The emulation
 * leaves both alone, in either Chrome. Page.captureScreenshot works on a
 * background tab (checked on the same version). */

/* The value of a base64 digit (RFC 4648, the standard alphabet), -1 for a
 * byte that is none. */
static int b64_digit(unsigned char c) {
    if (c >= 'A' && c <= 'Z') return c - 'A';
    if (c >= 'a' && c <= 'z') return c - 'a' + 26;
    if (c >= '0' && c <= '9') return c - '0' + 52;
    return c == '+' ? 62 : c == '/' ? 63 : -1;
}

/* How: four digits carry three bytes, six bits each, the first digit in the
 * high bits; a last group of two or three digits carries one or two bytes.
 * Padding ('=') ends the data; white space is skipped. */
size_t q4_base64_decode(const char *s, size_t n, unsigned char *out) {
    uint32_t acc = 0;
    int bits = 0;
    size_t o = 0;
    for (size_t i = 0; i < n; i++) {
        const unsigned char c = (unsigned char) s[i];
        if (c == '=') break;
        if (c == '\n' || c == '\r' || c == ' ' || c == '\t') continue;
        const int d = b64_digit(c);
        if (d < 0) return (size_t) -1;
        acc = (acc << 6) | (uint32_t) d;
        bits += 6;
        if (bits >= 8) {
            bits -= 8;
            out[o++] = (unsigned char) (acc >> bits);
            acc &= (1u << bits) - 1;
        }
    }
    return o;
}

/* A command for the tab whose reply is not needed: false with err when it failed. */
static bool tab_cmd(q4_web *w, const char *method, const char *params, char *err, size_t err_size) {
    char *m = cdp(w, w->session, method, params, CDP_TIMEOUT_MS, err, err_size);
    free(m);
    return m != NULL;
}

/* How: the tab is made ready (tab_ready may start the browser or attach to
 * it, asking the user first), the focus emulation, the viewport, the motion
 * preference and the cache are set, and the page is loaded with navigate,
 * which waits until it is ready. Then the fonts: a
 * page measured before its web fonts arrive has the fallback's metrics.
 * Network.setCacheDisabled works without Network.enable (checked on Chrome
 * 158: a stylesheet changed between two loads was read again). */
bool q4_web_render(q4_web *w, const char *url, int width, int height, char *err, size_t err_size) {
    if (strncmp(url, "file://", 7) != 0 && strncmp(url, "http://", 7) != 0 && strncmp(url, "https://", 8) != 0) {
        snprintf(err, err_size, "only file://, http:// and https:// pages can be rendered");
        return false;
    }
    if (!tab_ready(w, err, err_size)) return false;
    char p[160], e2[200];
    if (!tab_cmd(w, "Emulation.setFocusEmulationEnabled", "{\"enabled\":true}", err, err_size)) return false;
    snprintf(p, sizeof p, "{\"width\":%d,\"height\":%d,\"deviceScaleFactor\":1,\"mobile\":false}", width, height);
    if (!tab_cmd(w, "Emulation.setDeviceMetricsOverride", p, err, err_size)) return false;
    (void) tab_cmd(w, "Emulation.setScrollbarsHidden", "{\"hidden\":true}", e2, sizeof e2);   /* not every Chrome has it */
    (void) tab_cmd(w, "Emulation.setEmulatedMedia", "{\"features\":[{\"name\":\"prefers-reduced-motion\",\"value\":\"reduce\"}]}",
                   e2, sizeof e2);
    if (!tab_cmd(w, "Network.setCacheDisabled", "{\"cacheDisabled\":true}", err, err_size)) return false;
    free(eval(w, "window.__q4_old = 1", 5000, e2, sizeof e2));
    if (!navigate_to(w, url, true, err, err_size)) return false;
    /* the fonts, then two frames for what the load set going (the timer is
     * there in case frames do not run) */
    free(eval(w, "(document.fonts ? document.fonts.ready : Promise.resolve()).then(() => new Promise(r => {"
                 " requestAnimationFrame(() => requestAnimationFrame(() => r('ok'))); setTimeout(() => r('ok'), 1000); }))",
              10000, e2, sizeof e2));
    return true;
}

char *q4_web_eval(q4_web *w, const char *expr, int timeout_ms, char *err, size_t err_size) {
    if (w->fd < 0 || !w->session) { snprintf(err, err_size, "no page is loaded"); return NULL; }
    return eval(w, expr, timeout_ms, err, err_size);
}

/* How: the viewport is captured as PNG, and the base64 data of the reply is
 * decoded into the file, written whole or not at all (a temporary name,
 * then rename). */
bool q4_web_screenshot(q4_web *w, const char *png, char *err, size_t err_size) {
    if (w->fd < 0 || !w->session) { snprintf(err, err_size, "no page is loaded"); return false; }
    char *m = cdp(w, w->session, "Page.captureScreenshot", "{\"format\":\"png\"}", CDP_TIMEOUT_MS, err, err_size);
    if (!m) return false;
    char *data = reply_str(m, "data", NULL);
    free(m);
    if (!data) { snprintf(err, err_size, "the browser sent no image"); return false; }
    const size_t n = strlen(data);
    unsigned char *bytes = malloc(n / 4 * 3 + 3);
    if (!bytes) q4_die("out of memory");
    const size_t len = q4_base64_decode(data, n, bytes);
    free(data);
    char tmp[PATH_MAX + 8];
    snprintf(tmp, sizeof tmp, "%s.part", png);
    FILE *f = len == (size_t) -1 ? NULL : fopen(tmp, "wb");
    const bool ok = f && fwrite(bytes, 1, len, f) == len && fclose(f) == 0 && rename(tmp, png) == 0;
    if (!ok) {
        if (len == (size_t) -1) snprintf(err, err_size, "the browser's image is not valid base64");
        else snprintf(err, err_size, "cannot write %s: %s", png, strerror(errno));
        if (f) unlink(tmp);
    }
    free(bytes);
    return ok;
}

/* How: each override is taken back; a failure is ignored, as the next web
 * call probes the tab anyway (tab_ready). */
void q4_web_render_end(q4_web *w) {
    if (w->fd < 0 || !w->session) return;
    char err[200];
    (void) tab_cmd(w, "Emulation.clearDeviceMetricsOverride", NULL, err, sizeof err);
    (void) tab_cmd(w, "Emulation.setFocusEmulationEnabled", "{\"enabled\":false}", err, sizeof err);
    (void) tab_cmd(w, "Emulation.setScrollbarsHidden", "{\"hidden\":false}", err, sizeof err);
    (void) tab_cmd(w, "Emulation.setEmulatedMedia", "{\"features\":[]}", err, sizeof err);
    (void) tab_cmd(w, "Network.setCacheDisabled", "{\"cacheDisabled\":false}", err, sizeof err);
}

/* How: the overrides are taken back and the page is loaded as any page is.
 * In the agent's own Chrome the tab then comes to the front: this is the
 * moment the user is shown the work. In the user's Chrome (attach) it
 * stays behind the user's tab. */
bool q4_web_present(q4_web *w, const char *url, char *err, size_t err_size) {
    q4_web_render_end(w);
    if (!tab_ready(w, err, err_size) || !navigate(w, url, err, err_size)) return false;
    char e2[200];
    if (!w->p.attach) (void) tab_cmd(w, "Page.bringToFront", NULL, e2, sizeof e2);
    return true;
}

/* ============================================================================
 * Lifetime
 * ========================================================================== */

/* How: nothing is started or connected here; that waits for the first web
 * call. The profile is p->profile_dir when given; else, with attach, the
 * default user data directory of Google Chrome on macOS; else
 * $HOME/.q4/browser (/tmp/.q4/browser without HOME).
 *
 * Checklist: q4_web_params (qwen4.h) and docs/AGENT.md (Q4_BROWSER_DIR)
 * describe these defaults too. */
q4_web *q4_web_new(const q4_web_params *p) {
    q4_web *w = calloc(1, sizeof *w);
    if (!w) q4_die("out of memory");
    w->p = *p;
    w->fd = -1;
    w->next_id = 1;
    const char *home = getenv("HOME");
    if (p->profile_dir && *p->profile_dir) snprintf(w->profile, sizeof w->profile, "%s", p->profile_dir);
    else if (p->attach) snprintf(w->profile, sizeof w->profile, "%s/Library/Application Support/Google/Chrome", home ? home : "");
    else snprintf(w->profile, sizeof w->profile, "%s/.q4/browser", home && *home ? home : "/tmp");
    return w;
}

/* How, while the browser is connected: the browser this session started is
 * sent Browser.close, and the connection is then read until Chrome hangs
 * up; of any other browser only the agent's tab is closed
 * (Target.closeTarget), and its orphans (close_orphans), so a Chrome found
 * running keeps running. Each step waits 3 s at most, close_orphans' 1 s a
 * tab. A Ctrl-C pending from before does not cut them short:
 * the flag is cleared meanwhile, and restored after. A Chrome started
 * directly (Q4_CHROME) is reaped if it has already exited. */
void q4_web_free(q4_web *w) {
    if (!w) return;
    const sig_atomic_t was = q4_agent_interrupted;
    q4_agent_interrupted = 0;                               /* a Ctrl-C from before does not cut the goodbyes short */
    if (w->fd >= 0) {
        char err[160];
        if (w->started) {
            free(cdp(w, NULL, "Browser.close", "{}", 3000, err, sizeof err));
            /* until it hangs up, so that its profile is free for the next session */
            for (const double end = q4_now_ms() + 3000; w->fd >= 0 && q4_now_ms() < end;) free(ws_read(w, end, err, sizeof err));
        } else if (w->target) {
            q4_buf p = { 0 };
            q4_buf_puts(&p, "{\"targetId\":");
            q4_json_quote(&p, w->target);
            q4_buf_puts(&p, "}");
            char *m = cdp(w, NULL, "Target.closeTarget", p.s, 3000, err, sizeof err);
            q4_buf_free(&p);
            step(w, "tab %s: %s", w->target, m ? "closed" : err);
            free(m);
        }
        if (!w->started) close_orphans(w);
    }
    q4_agent_interrupted = was;
    ws_close(w);
    if (w->child > 0) waitpid(w->child, NULL, WNOHANG);
    for (int i = 0; i < w->n_orphan; i++) free(w->orphan[i]);
    free(w->rb);
    free(w);
}
