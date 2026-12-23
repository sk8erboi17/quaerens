/* test_agent.c - the agent's tools without a model: the call parser, paths
 * confined to the working directory, the file tools, the shell, quaerens
 * (with stand-ins for Quaerens's programs, and the real ones when `make
 * quaerens` has put them beside the test) and the citations of its
 * verdicts, the pieces of the DevTools client (JSON, WebSocket frames),
 * and the design engine without a browser (ask, the plan, the packs, the
 * source rules, the gates).
 * La squadra usa gli stessi thread e le stesse code della chat reale.
 * Al posto della generazione, ciascun turno legge il file assegnato. */
#include <dirent.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/time.h>
#include <time.h>
#include <unistd.h>

#include "qwen4.h"

static int failures;
#define CHECK(c, ...) do { if (!(c)) { failures++; fprintf(stderr, "FAIL %s:%d: ", __FILE__, __LINE__); \
                                       fprintf(stderr, __VA_ARGS__); fputc('\n', stderr); } } while (0)

static char dir[PATH_MAX];
static q4_tools tools;

static void put_file(const char *name, const char *content) {
    char p[PATH_MAX];
    snprintf(p, sizeof p, "%s/%s", dir, name);
    FILE *f = fopen(p, "wb");
    if (f) { fputs(content, f); fclose(f); }
}

static char *get_file(const char *name) {
    static char buf[4096];
    char p[PATH_MAX];
    snprintf(p, sizeof p, "%s/%s", dir, name);
    FILE *f = fopen(p, "rb");
    if (!f) return NULL;
    const size_t n = fread(buf, 1, sizeof buf - 1, f);
    fclose(f);
    buf[n] = '\0';
    return buf;
}

/* Runs the call written as "name", then argument name and value pairs, NULL. */
static q4_tool_result run(const char *name, ...) {
    q4_tool_call c = { .name = (char *) name };
    va_list ap;
    va_start(ap, name);
    for (const char *k; (k = va_arg(ap, const char *)) != NULL;) {
        c.arg_name[c.n_args] = (char *) k;
        c.arg_val[c.n_args++] = va_arg(ap, char *);
    }
    va_end(ap);
    q4_tool_result r;
    q4_tool_run(&tools, &c, &r);
    return r;
}

#define HAS(r, s)  CHECK(strstr((r).text, s) != NULL, "result lacks '%s': %s", s, (r).text)
#define LACKS(r, s) CHECK(strstr((r).text, s) == NULL, "result has '%s': %s", s, (r).text)
#define STARTS(r, s) CHECK(strncmp((r).text, s, strlen(s)) == 0, "result does not start with '%s': %s", s, (r).text)

/* La preparazione è sincrona: una copia vede solo lo stato pubblicato
 * quando è partita, non le modifiche successive del coordinatore. */
typedef struct {
    int current, inherited[3], turns[3];
    int steps[3], max_gap;
    bool reject;
} team_fixture;

static bool test_open_chat(void *user, int id, bool forked, char *error, size_t cap) {
    team_fixture *f = user;
    if (f->reject) { snprintf(error, cap, "cannot inherit"); return false; }
    f->inherited[id] = forked ? f->current : 0;
    return true;
}

static char *test_worker_turn(void *user, int id, const char *task, bool *failed) {
    team_fixture *f = user;
    q4_tools child = {.team = tools.team, .agent_id = id};
    /* I due primi incarichi sono pronti insieme. Lo scarto fra due
     * sequenze sempre pronte non deve superare un passo, anche se il
     * sistema concede subito la stessa serratura allo stesso thread. */
    if (!f->turns[id]) {
        for (int step = 0; step < 32; step++) {
            q4_team_yield(child.team, id);
            f->steps[id]++;
            int gap = abs(f->steps[1] - f->steps[2]);
            if (gap > f->max_gap) f->max_gap = gap;
        }
    }
    strcpy(child.root, tools.root);
    q4_tool_call c = { .name = "read", .n_args = 1, .arg_name = {"path"}, .arg_val = {(char *)task} };
    q4_tool_result r;
    q4_tool_run(&child, &c, &r);
    *failed = r.failed;
    q4_buf out = {0};
    q4_buf_printf(&out, "turn %d inherited %d: %s", ++f->turns[id], f->inherited[id], r.text);
    q4_tool_result_free(&r);
    return q4_buf_take(&out);
}

static void test_team(void) {
    team_fixture f = {.current = 7};
    CHECK(!q4_team_new(1, test_open_chat, test_worker_turn, &f) &&
          !q4_team_new(Q4_TEAM_MAX + 1, test_open_chat, test_worker_turn, &f), "invalid team sizes");
    q4_tool_result r = run("spawn_agent", "task", "one", "context", "fresh", NULL);
    CHECK(r.failed, "no team in the default agent");
    q4_tool_result_free(&r);
    tools.team = q4_team_new(3, test_open_chat, test_worker_turn, &f);
    char *schema = q4_tools_schema(false, false, false, false, false, &tools);
    CHECK(strstr(schema, "spawn_agent") && strstr(schema, "send_agent") && strstr(schema, "wait_agents"), "team schemas");
    free(schema);
    tools.agent_id = 1;
    schema = q4_tools_schema(false, false, false, false, false, &tools);
    CHECK(!strstr(schema, "spawn_agent") && !strstr(schema, "wait_agents"), "workers cannot see delegation tools");
    free(schema);
    r = run("wait_agents", NULL);
    CHECK(r.failed, "workers cannot collect other workers' reports");
    q4_tool_result_free(&r);
    tools.agent_id = 0;
    tools.quaerens_only = true;
    r = run("spawn_agent", "context", "fresh", "task", "one", NULL);
    CHECK(r.failed, "no team in solver-only mode");
    q4_tool_result_free(&r);
    tools.quaerens_only = false;
    r = run("spawn_agent", "context", "fresh", "task", " \n ", NULL);
    CHECK(r.failed, "empty task");
    q4_tool_result_free(&r);
    r = run("spawn_agent", "context", "copy", "task", "one", NULL);
    CHECK(r.failed, "unknown context");
    q4_tool_result_free(&r);
    f.reject = true;
    r = run("spawn_agent", "context", "fork", "task", "one", NULL);
    CHECK(r.failed, "failed fork");
    HAS(r, "cannot inherit");
    q4_tool_result_free(&r);
    f.reject = false;
    put_file("job-a", "one");
    put_file("job-b", "two");
    q4_tool_call c;
    char err[160];
    const char *spawn = "<function=spawn_agent>\n<parameter=context>fork</parameter>\n"
                        "<parameter=task>job-b</parameter>\n</function>";
    CHECK(q4_tool_call_parse(spawn, strlen(spawn), &c, err, sizeof err), "parse delegation: %s", err);
    q4_tool_run(&tools, &c, &r);
    q4_tool_call_free(&c);
    HAS(r, "Started agent 1 (fork)");
    q4_tool_result_free(&r);
    f.current = 9;
    r = run("spawn_agent", "context", "fresh", "task", "job-a", NULL);
    HAS(r, "Started agent 2 (fresh)");
    q4_tool_result_free(&r);
    r = run("spawn_agent", "context", "fresh", "task", "job-a", NULL);
    CHECK(r.failed, "exhausted team");
    q4_tool_result_free(&r);
    const char *bad[] = {"0", "-1", "3", "2x", "999999999999999999999999"};
    for (size_t i = 0; i < sizeof bad / sizeof *bad; i++) {
        r = run("send_agent", "agent", bad[i], "task", "wrong", NULL);
        CHECK(r.failed, "invalid destination %s", bad[i]);
        q4_tool_result_free(&r);
    }
    const char *send = "send_agent[ARGS]{\"agent\":1,\"task\":\"job-a\"}";
    CHECK(q4_mistral_call_parse(send, strlen(send), &c, err, sizeof err), "parse follow-up: %s", err);
    q4_tool_run(&tools, &c, &r);
    q4_tool_call_free(&c);
    CHECK(!r.failed, "queue to busy worker");
    q4_tool_result_free(&r);
    r = run("wait_agents", NULL);
    HAS(r, "Unverified reports");
    HAS(r, "[Report from agent 1]\nturn 1 inherited 7: 1\ttwo");
    HAS(r, "[Report from agent 1]\nturn 2 inherited 7: 1\tone");
    HAS(r, "[Report from agent 2]\nturn 1 inherited 0: 1\tone");
    CHECK(f.turns[1] == 2 && f.turns[2] == 1, "all and only assigned turns ran");
    CHECK(f.steps[1] == 32 && f.steps[2] == 32 && f.max_gap == 1, "fair scheduling of ready workers");
    q4_tool_result_free(&r);
    r = run("wait_agents", NULL);
    HAS(r, "No new reports.");
    q4_tool_result_free(&r);
    r = run("send_agent", "agent", "2", "task", "../unavailable", NULL);
    CHECK(!r.failed, "reuse an idle chat");
    q4_tool_result_free(&r);
    r = run("wait_agents", NULL);
    HAS(r, "[Report from agent 2, failed]");
    LACKS(r, "agent 1");
    q4_tool_result_free(&r);
    q4_team_free(tools.team);
    tools.team = NULL;
    char path[PATH_MAX];
    snprintf(path, sizeof path, "%s/job-a", dir);
    unlink(path);
    snprintf(path, sizeof path, "%s/job-b", dir);
    unlink(path);
}

static void test_parse(void) {
    q4_tool_call c;
    char err[200];
    const char *t = "\n<function=read>\n<parameter=path>\nsrc/main.c\n</parameter>\n<parameter=start_line>\n10\n</parameter>\n</function>\n";
    CHECK(q4_tool_call_parse(t, strlen(t), &c, err, sizeof err), "parse: %s", err);
    CHECK(strcmp(c.name, "read") == 0 && c.n_args == 2, "name %s, %d args", c.name, c.n_args);
    CHECK(strcmp(q4_tool_arg(&c, "path"), "src/main.c") == 0, "path '%s'", q4_tool_arg(&c, "path"));
    CHECK(strcmp(q4_tool_arg(&c, "start_line"), "10") == 0, "start_line");
    CHECK(q4_tool_arg(&c, "nope") == NULL, "absent argument");
    q4_tool_call_free(&c);

    /* a value keeps its inner newlines and blank lines, and may hold a closing tag */
    t = "<function=write>\n<parameter=path>\na.txt\n</parameter>\n<parameter=content>\nline 1\n\n  indented </parameter> here\n\n</parameter>\n</function>";
    CHECK(q4_tool_call_parse(t, strlen(t), &c, err, sizeof err), "parse: %s", err);
    CHECK(strcmp(q4_tool_arg(&c, "content"), "line 1\n\n  indented </parameter> here\n") == 0, "content '%s'", q4_tool_arg(&c, "content"));
    q4_tool_call_free(&c);

    /* an empty value, a value on the tag's line, no </function>, the last </parameter> left out */
    t = "<function=edit>\n<parameter=new>\n</parameter>\n<parameter=old>x</parameter>";
    CHECK(q4_tool_call_parse(t, strlen(t), &c, err, sizeof err), "parse: %s", err);
    CHECK(strcmp(q4_tool_arg(&c, "new"), "") == 0 && strcmp(q4_tool_arg(&c, "old"), "x") == 0, "empty and inline values");
    q4_tool_call_free(&c);
    t = "<function=bash>\n<parameter=command>\nls -la\n</function>";
    CHECK(q4_tool_call_parse(t, strlen(t), &c, err, sizeof err), "parse: %s", err);
    CHECK(strcmp(q4_tool_arg(&c, "command"), "ls -la") == 0, "command '%s'", q4_tool_arg(&c, "command"));
    q4_tool_call_free(&c);
    t = "<function=list>\n</function>";
    CHECK(q4_tool_call_parse(t, strlen(t), &c, err, sizeof err) && c.n_args == 0, "no arguments");
    q4_tool_call_free(&c);

    t = "{\"name\": \"read\"}";
    CHECK(!q4_tool_call_parse(t, strlen(t), &c, err, sizeof err) && err[0], "JSON is not the format");
    t = "<function=read>\n<parameter=path>\nx";
    CHECK(!q4_tool_call_parse(t, strlen(t), &c, err, sizeof err), "an open parameter");
    t = "<function=read>\nsome text\n</function>";
    CHECK(!q4_tool_call_parse(t, strlen(t), &c, err, sizeof err), "text between the tags");
}

static void test_paths(void) {
    char out[PATH_MAX], err[PATH_MAX + 256], want[PATH_MAX];
    CHECK(q4_tools_resolve(&tools, "a.txt", out, err, sizeof err), "relative: %s", err);
    snprintf(want, sizeof want, "%s/a.txt", tools.root);
    CHECK(strcmp(out, want) == 0, "'%s', want '%s'", out, want);
    CHECK(q4_tools_resolve(&tools, want, out, err, sizeof err) && strcmp(out, want) == 0, "absolute inside");
    CHECK(q4_tools_resolve(&tools, "new/deep/file.c", out, err, sizeof err), "missing directories: %s", err);
    snprintf(want, sizeof want, "%s/new/deep/file.c", tools.root);
    CHECK(strcmp(out, want) == 0, "'%s', want '%s'", out, want);
    snprintf(want, sizeof want, "%s/sub", dir);
    mkdir(want, 0755);
    CHECK(q4_tools_resolve(&tools, "sub/../a.txt", out, err, sizeof err), "dot-dot inside: %s", err);
    CHECK(q4_tools_resolve(&tools, ".", out, err, sizeof err) && strcmp(out, tools.root) == 0, "the directory itself");

    CHECK(!q4_tools_resolve(&tools, "../outside.txt", out, err, sizeof err), "dot-dot out");
    CHECK(!q4_tools_resolve(&tools, "/etc/passwd", out, err, sizeof err), "absolute outside");
    CHECK(!q4_tools_resolve(&tools, "missing/../../x", out, err, sizeof err), "dot-dot after a missing directory");
    CHECK(!q4_tools_resolve(&tools, "", out, err, sizeof err), "empty");
    /* a link that leaves the directory is followed, and refused */
    char link[PATH_MAX];
    snprintf(link, sizeof link, "%s/escape", dir);
    CHECK(symlink("/etc", link) == 0, "symlink");
    CHECK(!q4_tools_resolve(&tools, "escape/passwd", out, err, sizeof err), "through a link");
    q4_tool_result r = run("read", "path", "escape/passwd", NULL);
    CHECK(r.failed, "read through a link");
    HAS(r, "outside the working directory");
    q4_tool_result_free(&r);
    r = run("write", "path", "../q4_agent_test_escape.txt", "content", "x", NULL);
    CHECK(r.failed, "write outside");
    q4_tool_result_free(&r);
    /* a sibling whose name starts with the directory's name is outside too */
    snprintf(want, sizeof want, "%s-sibling/x", tools.root);
    CHECK(!q4_tools_resolve(&tools, want, out, err, sizeof err), "sibling prefix");
}

static void test_files(void) {
    q4_tool_result r = run("write", "path", "src/hello.c", "content", "int main(void) {\n    return 0;\n}", NULL);
    CHECK(!r.failed, "write: %s", r.text);
    HAS(r, "Created src/hello.c (3 lines");
    q4_tool_result_free(&r);
    CHECK(strcmp(get_file("src/hello.c"), "int main(void) {\n    return 0;\n}\n") == 0, "written '%s'", get_file("src/hello.c"));

    r = run("read", "path", "src/hello.c", NULL);
    HAS(r, "1\tint main(void) {\n2\t    return 0;\n3\t}\n");
    HAS(r, "lines 1-3 of 3");
    LACKS(r, "continue with");
    q4_tool_result_free(&r);
    r = run("read", "path", "src/hello.c", "start_line", "2", "max_lines", "1", NULL);
    HAS(r, "2\t    return 0;\n");
    LACKS(r, "int main");
    HAS(r, "lines 2-2 of 3; continue with start_line=3");
    q4_tool_result_free(&r);
    r = run("read", "path", "src/hello.c", "start_line", "9", NULL);
    HAS(r, "past the end");
    q4_tool_result_free(&r);
    r = run("read", "path", "src", NULL);
    CHECK(r.failed, "read of a directory");
    q4_tool_result_free(&r);
    r = run("read", "path", "src/hello.c", "start_line", "two", NULL);
    CHECK(r.failed, "a start_line that is no number");
    q4_tool_result_free(&r);

    r = run("edit", "path", "src/hello.c", "old", "    return 0;", "new", "    puts(\"hi\");\n    return 0;", NULL);
    CHECK(!r.failed, "edit: %s", r.text);
    HAS(r, "line 2");
    q4_tool_result_free(&r);
    CHECK(strcmp(get_file("src/hello.c"), "int main(void) {\n    puts(\"hi\");\n    return 0;\n}\n") == 0, "edited '%s'", get_file("src/hello.c"));
    r = run("edit", "path", "src/hello.c", "old", "return 1;", "new", "x", NULL);
    CHECK(r.failed, "edit of text that is not there");
    HAS(r, "not found");
    q4_tool_result_free(&r);

    put_file("twice.txt", "a = 1\nb = 2\na = 1\n");
    r = run("edit", "path", "twice.txt", "old", "a = 1", "new", "a = 3", NULL);
    CHECK(r.failed, "an ambiguous edit");
    HAS(r, "2 times");
    HAS(r, "lines 1, 3");
    q4_tool_result_free(&r);
    CHECK(strcmp(get_file("twice.txt"), "a = 1\nb = 2\na = 1\n") == 0, "a refused edit changes nothing");
    r = run("edit", "path", "twice.txt", "old", "a = 1", "new", "a = 3", "replace_all", "true", NULL);
    CHECK(!r.failed, "replace_all: %s", r.text);
    q4_tool_result_free(&r);
    CHECK(strcmp(get_file("twice.txt"), "a = 3\nb = 2\na = 3\n") == 0, "replace_all '%s'", get_file("twice.txt"));

    /* a file with CRLF line ends is edited with the text read shows */
    put_file("dos.txt", "one\r\ntwo\r\nthree\r\n");
    r = run("edit", "path", "dos.txt", "old", "one\ntwo", "new", "1\n2", NULL);
    CHECK(!r.failed, "CRLF edit: %s", r.text);
    q4_tool_result_free(&r);
    CHECK(strcmp(get_file("dos.txt"), "1\r\n2\r\nthree\r\n") == 0, "CRLF kept: '%s'", get_file("dos.txt"));

    /* the mode of a script survives an edit */
    char p[PATH_MAX];
    struct stat st;
    put_file("run.sh", "#!/bin/sh\necho one\n");
    snprintf(p, sizeof p, "%s/run.sh", dir);
    chmod(p, 0755);
    r = run("edit", "path", "run.sh", "old", "one", "new", "two", NULL);
    q4_tool_result_free(&r);
    CHECK(stat(p, &st) == 0 && (st.st_mode & 0777) == 0755, "mode %o", (unsigned) (st.st_mode & 0777));

    put_file("bin.dat", "ab");
    snprintf(p, sizeof p, "%s/bin.dat", dir);
    FILE *f = fopen(p, "wb");
    fwrite("a\0b", 1, 3, f);
    fclose(f);
    r = run("read", "path", "bin.dat", NULL);
    CHECK(r.failed, "read of a binary file");
    q4_tool_result_free(&r);

    r = run("list", NULL);
    HAS(r, "src/\n");
    HAS(r, "sub/\n");
    HAS(r, "twice.txt  18\n");
    HAS(r, "escape@\n");
    q4_tool_result_free(&r);

    put_file("src/util.h", "#define UTIL 1\n");
    r = run("find", "pattern", "*.c", NULL);
    HAS(r, "src/hello.c\n");
    LACKS(r, "util.h");
    q4_tool_result_free(&r);
    r = run("find", "pattern", "src/*.h", NULL);
    HAS(r, "src/util.h\n");
    q4_tool_result_free(&r);
    r = run("find", "pattern", "*.h", "path", "src", NULL);
    HAS(r, "src/util.h\n");
    q4_tool_result_free(&r);
    r = run("find", "pattern", "*.zig", NULL);
    HAS(r, "No file");
    q4_tool_result_free(&r);

    put_file("notes.md", "alpha\nbeta RETURN gamma\ndelta\nreturn here\nepsilon\n");
    r = run("search", "query", "return", NULL);
    HAS(r, "src/hello.c:\n3:     return 0;\n");
    HAS(r, "notes.md:\n4: return here\n");
    LACKS(r, "RETURN");
    HAS(r, "2 matches in 2 files");
    q4_tool_result_free(&r);
    r = run("search", "query", "return", "case_sensitive", "false", "glob", "*.md", "context", "1", NULL);
    HAS(r, "1- alpha\n2: beta RETURN gamma\n3- delta\n4: return here\n5- epsilon\n");
    LACKS(r, "hello.c");
    q4_tool_result_free(&r);
    r = run("search", "query", "^(alpha|delta)$", "regex", "true", "path", "notes.md", NULL);
    HAS(r, "1: alpha\n");
    HAS(r, "3: delta\n");
    HAS(r, "2 matches in 1 file");
    q4_tool_result_free(&r);
    r = run("search", "query", "a(", "regex", "true", NULL);
    CHECK(r.failed, "a bad regular expression");
    q4_tool_result_free(&r);
    r = run("search", "query", "return", "max_results", "1", NULL);
    HAS(r, "stopped at max_results=1");
    q4_tool_result_free(&r);
    r = run("search", "query", "no such text anywhere", NULL);
    HAS(r, "No match");
    q4_tool_result_free(&r);

    r = run("teleport", "to", "mars", NULL);
    CHECK(r.failed, "an unknown tool");
    HAS(r, "no tool named teleport");
    q4_tool_result_free(&r);
}

static bool said_no;
static bool say_no(void *user, const char *question, bool *always) {
    (void) user; (void) question; (void) always;
    said_no = true;
    return false;
}

static void test_bash(void) {
    q4_tool_result r = run("bash", "command", "echo out; echo err >&2; pwd; exit 3", NULL);
    HAS(r, "exit code 3");
    HAS(r, "out\nerr\n");
    HAS(r, tools.root);                                    /* it runs in the working directory */
    CHECK(r.failed, "a non-zero exit is marked");
    q4_tool_result_free(&r);

    r = run("bash", "command", "sleep 30", "timeout_sec", "1", NULL);
    HAS(r, "killed after the 1 s timeout");
    q4_tool_result_free(&r);

    r = run("bash", "command", "head -c 100000 /dev/zero | tr '\\0' 'x'; echo; echo THE_END", NULL);
    HAS(r, "bytes of output left out");
    HAS(r, "THE_END");
    CHECK(strlen(r.text) < 30000, "long output is bounded: %zu bytes", strlen(r.text));
    q4_tool_result_free(&r);

    r = run("bash", "command", "printf 'a\\033[31mred\\033[0m\\r\\nb\\377c'", NULL);
    HAS(r, "ared\nb\xef\xbf\xbd" "c");                    /* escapes and bad bytes do not reach the model */
    q4_tool_result_free(&r);

    r = run("bash", "command", "sleep 20 >/dev/null 2>&1 & echo started", NULL);
    HAS(r, "started");                                     /* a background job does not hold the call */
    q4_tool_result_free(&r);

    /* without approval nothing runs */
    tools.approve_all = false;
    tools.confirm = NULL;
    r = run("bash", "command", "touch should_not_exist", NULL);
    CHECK(r.failed && get_file("should_not_exist") == NULL, "no one to ask: refused");
    q4_tool_result_free(&r);
    tools.confirm = say_no;
    r = run("bash", "command", "touch should_not_exist", NULL);
    CHECK(r.failed && said_no && get_file("should_not_exist") == NULL, "the user said no: refused");
    q4_tool_result_free(&r);
    tools.approve_all = true;
}

static void test_text(void) {
    q4_buf b = { 0 };
    q4_buf_puts(&b, "ok \xc3\xa8 \xe2\x82\xac \xf0\x9f\x98\x80 | bad \xc3 \xe2\x82 \xed\xa0\x80 \xc0\xaf | \033]0;title\007x\033[1;31my\tz\n");
    q4_buf_sanitize(&b);
    CHECK(strcmp(b.s, "ok \xc3\xa8 \xe2\x82\xac \xf0\x9f\x98\x80 | bad \xef\xbf\xbd \xef\xbf\xbd\xef\xbf\xbd "
                      "\xef\xbf\xbd\xef\xbf\xbd\xef\xbf\xbd \xef\xbf\xbd\xef\xbf\xbd | xy\tz\n") == 0, "sanitized '%s'", b.s);
    q4_buf_free(&b);
    /* C1 controls (U+0080-U+009F; U+009B is a CSI) go, U+00A0 stays */
    q4_buf_puts(&b, "a\xc2\x80" "b\xc2\x9b" "31mc\xc2\x9f" "d\xc2\xa0" "e");
    q4_buf_sanitize(&b);
    CHECK(strcmp(b.s, "ab31mcd\xc2\xa0" "e") == 0, "C1 controls sanitized '%s'", b.s);
    q4_buf_free(&b);

    q4_tool_call c = { .name = "bash", .n_args = 1, .arg_name = { "command" }, .arg_val = { "make test\nmake clean" } };
    char what[128];
    q4_tool_describe(&c, what, sizeof what);
    CHECK(strcmp(what, "make test ...") == 0, "described '%s'", what);

    char *schema = q4_tools_schema(true, false, false, false, false, NULL);
    CHECK(strstr(schema, "\"name\": \"visit_page\"") && !strstr(schema, "view_image"), "schema with web, without vision");
    int lines = 0;
    for (const char *p = schema; *p; p++) lines += *p == '\n';
    CHECK(lines == 10, "%d schema lines", lines);
    /* every line is one JSON object */
    for (const char *p = schema; *p;) {
        const char *e = q4_json_skip(p);
        CHECK(e && *e == '\n' && q4_json_get(p, "function"), "schema line is not an object: %.60s", p);
        if (!e) break;
        p = e + 1;
    }
    free(schema);

    put_file("AGENTS.md", "# Rules\nAlways answer in rhyme.\n");
    bool has = false;
    char *sys = q4_agent_system_prompt(&tools, true, &has);
    CHECK(has && strstr(sys, "Always answer in rhyme.") && strstr(sys, tools.root), "AGENTS.md in the system prompt");
    free(sys);
    char p[PATH_MAX];
    snprintf(p, sizeof p, "%s/AGENTS.md", dir);
    unlink(p);
    sys = q4_agent_system_prompt(&tools, false, &has);
    CHECK(!has && strstr(sys, "no AGENTS.md") && !strstr(sys, "web_search"), "no AGENTS.md, no web");
    free(sys);
}

static void test_cdp(void) {
    const char *msg = "{\"id\": 7, \"result\": {\"result\": {\"type\": \"string\", \"value\": \"a\\\"b\\n\\u00e8 \\ud83d\\ude00 }{\"}, "
                      "\"list\": [1, {\"id\": 9}, \"]\"]}, \"sessionId\": \"S1\"}";
    const char *v = q4_json_get(msg, "id");
    CHECK(v && atoi(v) == 7, "id");
    CHECK(q4_json_get(msg, "error") == NULL, "absent key");
    const char *res = q4_json_get(msg, "result");
    const char *val = q4_json_get(q4_json_get(res, "result"), "value");
    q4_buf b = { 0 };
    CHECK(val && q4_json_string(val, &b) && strcmp(b.s, "a\"b\n\xc3\xa8 \xf0\x9f\x98\x80 }{") == 0, "string '%s'", b.s ? b.s : "");
    b.n = 0;
    CHECK(q4_json_string(q4_json_get(msg, "sessionId"), &b) && strcmp(b.s, "S1") == 0, "a key after nested values");
    CHECK(q4_json_get(res, "id") == NULL, "keys of nested objects are not this object's");
    b.n = 0;
    q4_json_quote(&b, "tab\t \"q\" back\\slash\nnl \x01 \xc3\xa8");
    CHECK(strcmp(b.s, "\"tab\\t \\\"q\\\" back\\\\slash\\nnl \\u0001 \xc3\xa8\"") == 0, "quoted %s", b.s);
    q4_buf round = { 0 };
    CHECK(q4_json_string(b.s, &round) && strcmp(round.s, "tab\t \"q\" back\\slash\nnl \x01 \xc3\xa8") == 0, "quote then parse");
    q4_buf_free(&round);
    q4_buf_free(&b);
    CHECK(q4_json_skip("{\"a\": [1, 2") == NULL && q4_json_skip("\"open") == NULL, "malformed values");

    /* frames: a short one, a 16-bit length, a 64-bit length */
    const unsigned char mask[4] = { 0x11, 0x22, 0x33, 0x44 };
    static char big[70000];
    memset(big, 'x', sizeof big);
    const size_t sizes[] = { 5, 300, sizeof big }, heads[] = { 2, 4, 10 };
    for (int i = 0; i < 3; i++) {
        q4_buf f = { 0 };
        q4_ws_frame(&f, big, sizes[i], mask);
        bool fin, masked;
        int op;
        uint64_t len;
        const size_t h = q4_ws_header((const unsigned char *) f.s, f.n, &fin, &op, &masked, &len);
        CHECK(h == heads[i] && fin && op == 1 && masked && len == sizes[i], "frame of %zu: header %zu, len %llu", sizes[i], h,
              (unsigned long long) len);
        CHECK(f.n == h + 4 + sizes[i], "frame size %zu", f.n);
        CHECK(memcmp(f.s + h, mask, 4) == 0 && (unsigned char) f.s[h + 4] == ('x' ^ 0x11) && (unsigned char) f.s[h + 5] == ('x' ^ 0x22),
              "masked payload");
        CHECK(q4_ws_header((const unsigned char *) f.s, heads[i] - 1, &fin, &op, &masked, &len) == 0, "an incomplete header");
        q4_buf_free(&f);
    }

    int port;
    char path[128];
    CHECK(q4_web_parse_active_port("9222\n/devtools/browser/abc-123\n", &port, path, sizeof path) && port == 9222 &&
          strcmp(path, "/devtools/browser/abc-123") == 0, "DevToolsActivePort");
    CHECK(!q4_web_parse_active_port("9222\n", &port, path, sizeof path), "no path");
    CHECK(!q4_web_parse_active_port("hello\n/x\n", &port, path, sizeof path), "no port");
}

static long long end_of(const char *path) {
    q4_saved sv;
    char err[256];
    if (!q4_saved_load(path, 1000, &sv, err, sizeof err)) return 0;
    const long long end = sv.end;
    q4_saved_free(&sv);
    return end;
}

/* The conversation on disk: what is written is what is read back. */
static void test_sessions(void) {
    char sdir[PATH_MAX], pic[PATH_MAX], err[256];
    snprintf(sdir, sizeof sdir, "%s/sessions", dir);
    setenv("Q4_SESSION_DIR", sdir, 1);
    snprintf(pic, sizeof pic, "%s/pic.png", dir);
    FILE *f = fopen(pic, "wb");
    fwrite("\x89PNG-not-really\0\1\2", 1, 19, f);
    fclose(f);
    q4_saved_info list[4];
    CHECK(q4_saved_list("/work/a", 1000, NULL, list, 4) == 0, "sessions before any was written");

    q4_slog *l = q4_slog_new("/work/a", 1000, NULL, -1);
    CHECK(q4_slog_path(l) == NULL, "a log has no file before its first record");
    q4_slog_reset(l);                                       /* nothing to forget: still no file */
    q4_slog_carry(l, "");
    CHECK(q4_slog_path(l) == NULL, "a reset made a file");
    const int32_t t1[] = { 1, 2, 3 }, t2[] = { 4, 5 }, t3[] = { 6 }, t4[] = { 7, 8 }, t5[] = { 9, 10, 11, 12 };
    q4_slog_user(l, "first message\nwith two lines");
    q4_slog_tokens(l, t1, 3);
    q4_slog_image(l, pic);
    q4_slog_tokens(l, t2, 2);
    char path[PATH_MAX];
    snprintf(path, sizeof path, "%s", q4_slog_path(l) ? q4_slog_path(l) : "");
    CHECK(path[0] != '\0', "the log has no file after its first record");
    q4_slog_close(l);

    CHECK(q4_saved_list("/work/a", 1000, NULL, list, 4) == 1, "one session expected");
    CHECK(list[0].tokens == 5 && list[0].turns == 1 && strcmp(list[0].first, "first message with two lines") == 0 && strcmp(list[0].path, path) == 0,
          "listed: %ld tokens, %d turns, '%s'", list[0].tokens, list[0].turns, list[0].first);
    CHECK(q4_saved_list("/work/b", 1000, NULL, list, 4) == 0, "another directory's session was listed");
    CHECK(q4_saved_list("/work/a", 999, NULL, list, 4) == 0, "another model's session was listed");
    CHECK(q4_saved_list("/work/a", 1000, path, list, 4) == 0, "the session being written was listed");

    q4_saved sv;
    CHECK(q4_saved_load(path, 1000, &sv, err, sizeof err), "load: %s", err);
    CHECK(sv.n_tok == 5 && sv.tok[0] == 1 && sv.tok[4] == 5 && sv.n_img == 1 && sv.img[0].at == 3 && strcmp(sv.img[0].name, "pic.png") == 0 &&
          sv.img[0].len == 19 && sv.carry == NULL && sv.turns == 1, "loaded: %zu tokens, %d images, %d turns", sv.n_tok, sv.n_img, sv.turns);
    char tmp[PATH_MAX];
    if (sv.n_img == 1) {
        CHECK(q4_saved_image_file(path, &sv.img[0], tmp, sizeof tmp), "the saved image could not be written out");
        char got[32] = "";
        f = fopen(tmp, "rb");
        const size_t n = f ? fread(got, 1, sizeof got, f) : 0;
        if (f) fclose(f);
        CHECK(n == 19 && memcmp(got, "\x89PNG-not-really\0\1\2", 19) == 0 && strstr(tmp, ".png"), "the saved image came back as %zu bytes in %s", n, tmp);
        struct stat st = { 0 };
        CHECK(stat(tmp, &st) == 0 && (st.st_mode & 0777) == 0600, "the image's temporary file is not private: %o", (unsigned) st.st_mode);
        unlink(tmp);
    }
    q4_saved_free(&sv);
    CHECK(!q4_saved_load(path, 1001, &sv, err, sizeof err) && strstr(err, "another model"), "another vocabulary was accepted: %s", err);

    /* the session goes on in its file: a compaction (reset, summary), then more */
    l = q4_slog_new("/work/a", 1000, path, end_of(path));
    q4_slog_tokens(l, t3, 1);
    q4_slog_reset(l);
    q4_slog_carry(l, "THE SUMMARY");
    q4_slog_tokens(l, t4, 2);
    q4_slog_user(l, "second");
    q4_slog_close(l);
    CHECK(q4_saved_load(path, 1000, &sv, err, sizeof err), "load: %s", err);
    CHECK(sv.n_tok == 2 && sv.tok[0] == 7 && sv.n_img == 0 && sv.carry && strcmp(sv.carry, "THE SUMMARY") == 0 && sv.turns == 1,
          "after a reset: %zu tokens, %d images, carry '%s', %d turns", sv.n_tok, sv.n_img, sv.carry ? sv.carry : "(none)", sv.turns);
    q4_saved_free(&sv);
    CHECK(q4_saved_list("/work/a", 1000, NULL, list, 4) == 1 && list[0].tokens == 2 && list[0].turns == 2 &&
          strncmp(list[0].first, "first", 5) == 0 && strcmp(list[0].last, "second") == 0, "listed after a reset: %ld tokens, %d turns", list[0].tokens, list[0].turns);

    /* a compaction and nothing after it: the summary alone is a conversation */
    l = q4_slog_new("/work/a", 1000, path, end_of(path));
    q4_slog_reset(l);
    q4_slog_carry(l, "ONLY A SUMMARY");
    q4_slog_close(l);
    CHECK(q4_saved_list("/work/a", 1000, NULL, list, 4) == 1 && list[0].tokens == 0, "a session that is only a summary was not listed");
    CHECK(q4_saved_load(path, 1000, &sv, err, sizeof err) && sv.n_tok == 0 && sv.carry && strcmp(sv.carry, "ONLY A SUMMARY") == 0 && sv.turns == 0,
          "a session that is only a summary: %zu tokens, %d turns", sv.n_tok, sv.turns);
    q4_saved_free(&sv);
    l = q4_slog_new("/work/a", 1000, path, end_of(path));
    q4_slog_tokens(l, t4, 2);
    q4_slog_close(l);

    /* many sessions: the newest are listed, and one token at a time reads back whole */
    char *many_path[6];
    for (int k = 0; k < 6; k++) {
        char other[PATH_MAX];
        q4_slog *o = q4_slog_new(k % 2 ? "/work/a" : "/work/c", 1000, NULL, -1);
        for (int32_t t = 0; t < 500; t++) q4_slog_tokens(o, &t, 1);
        snprintf(other, sizeof other, "%s", q4_slog_path(o));
        q4_slog_close(o);
        CHECK(strcmp(other, path) != 0, "two sessions of one process and one second share a file");
        many_path[k] = strdup(other);
    }
    q4_saved_info many[2];
    CHECK(q4_saved_list("/work/a", 1000, NULL, list, 4) == 4, "four sessions of /work/a expected");
    CHECK(q4_saved_list("/work/a", 1000, NULL, many, 2) == 2, "the list was not cut at its limit");
    CHECK(q4_saved_list("/work/c", 1000, NULL, list, 4) == 3 && list[0].tokens == 500, "three sessions of /work/c expected");
    CHECK(q4_saved_load(list[0].path, 1000, &sv, err, sizeof err) && sv.n_tok == 500 && sv.tok[499] == 499, "500 single tokens came back as %zu", sv.n_tok);
    q4_saved_free(&sv);
    for (int k = 0; k < 6; k++) {
        unlink(many_path[k]);
        free(many_path[k]);
    }

    /* the summary went into a message; then the process is killed while it writes a record */
    l = q4_slog_new("/work/a", 1000, path, end_of(path));
    q4_slog_carry(l, "");
    q4_slog_tokens(l, t5, 4);
    q4_slog_close(l);
    struct stat st;
    CHECK(stat(path, &st) == 0 && truncate(path, st.st_size - 5) == 0, "could not cut the session file");
    CHECK(q4_saved_load(path, 1000, &sv, err, sizeof err), "load of a cut file: %s", err);
    CHECK(sv.n_tok == 2 && sv.tok[1] == 8 && sv.carry == NULL, "a cut file gave %zu tokens, carry '%s'", sv.n_tok, sv.carry ? sv.carry : "(none)");
    q4_saved_free(&sv);
    /* it is resumed: what is written then follows the last whole record */
    l = q4_slog_new("/work/a", 1000, path, end_of(path));
    q4_slog_tokens(l, t3, 1);
    q4_slog_close(l);
    CHECK(q4_saved_load(path, 1000, &sv, err, sizeof err) && sv.n_tok == 3 && sv.tok[1] == 8 && sv.tok[2] == 6, "after a cut record: %zu tokens", sv.n_tok);
    q4_saved_free(&sv);

    /* a token the vocabulary does not have: the file is refused */
    l = q4_slog_new("/work/a", 1000, path, end_of(path));
    const int32_t bad[] = { 5000 };
    q4_slog_tokens(l, bad, 1);
    q4_slog_close(l);
    CHECK(!q4_saved_load(path, 1000, &sv, err, sizeof err), "a damaged session was accepted");
    snprintf(tmp, sizeof tmp, "%s/notes.q4s", sdir);
    f = fopen(tmp, "w");
    fputs("not a session at all", f);
    fclose(f);
    CHECK(!q4_saved_load(tmp, 1000, &sv, err, sizeof err), "a text file was accepted as a session");
    unsetenv("Q4_SESSION_DIR");
}

/* A tool call still being written, as the screen follows it. */
static void expect_progress(const char *text, const char *name, const char *what, const char *arg, int lines, const char *tail, int line_no) {
    q4_call_progress p;
    q4_tool_call_progress(text, strlen(text), &p);
    CHECK(strcmp(p.name, name) == 0 && strcmp(p.what, what) == 0 && strcmp(p.arg, arg) == 0 && p.lines == lines && strcmp(p.tail, tail) == 0,
          "line %d: progress is name '%s' what '%s' arg '%s' lines %d tail '%s'", line_no, p.name, p.what, p.arg, p.lines, p.tail);
}
#define PROGRESS(text, name, what, arg, lines, tail) expect_progress(text, name, what, arg, lines, tail, __LINE__)

static void test_progress(void) {
    PROGRESS("", "", "", "", 0, "");
    PROGRESS("\n<function=wri", "", "", "", 0, "");                          /* the name is not complete */
    PROGRESS("\n<function=write>\n<parameter=pa", "write", "", "", 0, "");
    PROGRESS("\n<function=write>\n<parameter=path>\nsrc/ui/pan", "write", "src/ui/pan", "path", 1, "");
    PROGRESS("\n<function=write>\n<parameter=path>\nsrc/ui/panel.lua\n</para", "write", "src/ui/panel.lua", "path", 1, "");
    PROGRESS("\n<function=write>\n<parameter=path>\nsrc/ui/panel.lua\n</parameter>\n<parameter=content>\n", "write", "src/ui/panel.lua", "content", 0, "");
    PROGRESS("\n<function=write>\n<parameter=path>\nsrc/ui/panel.lua\n</parameter>\n<parameter=content>\nlocal M = {}\n\n\tfunction M.draw(x, y)\n\n",
             "write", "src/ui/panel.lua", "content", 4, "function M.draw(x, y)");
    PROGRESS("\n<function=write>\n<parameter=path>\na.txt\n</parameter>\n<parameter=content>\nperch\xc3\xa9 s\xc3", "write", "a.txt", "content", 1, "perch\xc3\xa9 s");
    PROGRESS("\n<function=write>\n<parameter=path>\na.txt\n</parameter>\n<parameter=content>\nx\n</parameter>\n</function>\n", "write", "a.txt", "", 0, "");
    /* the command of a shell call: its first line, then the line being written */
    PROGRESS("\n<function=bash>\n<parameter=command>\ncd build &&", "bash", "cd build &&", "command", 1, "");
    PROGRESS("\n<function=bash>\n<parameter=command>\ncd build && \\\n  make -j8 2>&1 | tail", "bash", "cd build && \\ ...", "command", 2, "make -j8 2>&1 | tail");
    /* an edit is known by its path while old and new are written */
    PROGRESS("\n<function=edit>\n<parameter=path>\nsrc/a.c\n</parameter>\n<parameter=old>\nint x = 1;\n</parameter>\n<parameter=new>\nint x = 2;\nint y",
             "edit", "src/a.c", "new", 2, "int y");
    /* an escape sequence in a value never reaches the screen; an unknown tool is known by its first argument */
    PROGRESS("\n<function=zap>\n<parameter=target>\n\033[31mred\033[0m thing\n</parameter>\n<parameter=more>\nA", "zap", "red thing", "more", 1, "A");
}

/* The keyboard while the agent works: bytes as a terminal sends them. */
static void feed(const char *b) { q4_input_feed((const unsigned char *) b, strlen(b)); }
static void expect_line(const char *want, int line_no) {
    char *got = q4_input_pop();
    CHECK(got && strcmp(got, want) == 0, "line %d: queued '%s', expected '%s'", line_no, got ? got : "(none)", want);
    free(got);
}
#define EXPECT_LINE(want) expect_line(want, __LINE__)
#define EXPECT_NONE() do { char *g_ = q4_input_pop(); CHECK(g_ == NULL, "an unexpected line: '%s'", g_); free(g_); } while (0)

static void test_input(void) {
    EXPECT_NONE();
    q4_input_chats(3);
    feed("lead\033[");
    feed("Bfirst\033[Bsecond\r\033[B!\r\033[B\r");
    EXPECT_LINE("/send 2 second");
    EXPECT_LINE("lead!");
    EXPECT_LINE("/send 1 first");
    feed("/chats\r");
    EXPECT_LINE("/chats");
    q4_input_chats(0);
    EXPECT_NONE();
    feed("  hello there \r");                              /* Enter queues, the blanks around are cut */
    feed("\r   \r");                                       /* empty lines are not messages */
    feed("second\n");
    EXPECT_LINE("hello there");
    EXPECT_LINE("second");
    EXPECT_NONE();

    /* a paste is one message, its newlines kept (CR, LF and CRLF are one newline) */
    feed("see: \033[200~line 1\r\nline 2\rline 3\n\n\tend\033[201~");
    CHECK(!q4_input_pending() || q4_input_pop() == NULL, "a paste alone must not queue a line");
    CHECK(strcmp(q4_input_text(), "see: line 1\nline 2\nline 3\n\n\tend") == 0, "pasted text '%s'", q4_input_text());
    feed(" ok\r");
    EXPECT_LINE("see: line 1\nline 2\nline 3\n\n\tend ok");

    /* the markers may be split between two reads; a false end inside the paste is text */
    feed("\033[2");
    feed("00~a\033[20");
    feed("1x b\033");
    feed("[201");
    feed("~\r");
    EXPECT_LINE("a[201x b");

    /* editing: Backspace over a two-byte character, Ctrl-W, Ctrl-U; arrows and other sequences do nothing */
    feed("caff\xc3\xa8\x7f\x7f" "fe\033[A\033[1;5C\033OP\r");
    EXPECT_LINE("caffe");
    feed("one two three\x17\x17" "2\r");
    EXPECT_LINE("one 2");
    feed("dropped\x15kept\r");
    EXPECT_LINE("kept");
    feed("\x01\x04\x1bx" "tab\there\r");                 /* control characters and Alt-x are ignored, a tab is a blank */
    EXPECT_LINE("tab here");

    feed("\033");                                          /* the Esc key alone, then a pause: the next key is a key */
    q4_input_feed(NULL, 0);
    feed("hello\r");
    EXPECT_LINE("hello");

    /* no size limit: a 3 MiB paste of 60000 lines arrives whole, in pieces of any size */
    enum { LINES = 60000, PER = 52 };
    char *big = malloc((size_t) LINES * PER + 1), *w = big;
    for (int i = 0; i < LINES; i++) w += sprintf(w, "line %06d of a long pasted document, unchanged.\r", i);
    const size_t total = (size_t) (w - big);
    feed("\033[200~");
    for (size_t off = 0; off < total;) {
        size_t n = 1 + (off * 7919) % 4096;
        if (n > total - off) n = total - off;
        q4_input_feed((const unsigned char *) big + off, n);
        off += n;
    }
    feed("\033[201~\r");
    char *got = q4_input_pop();
    CHECK(got != NULL, "the long paste was not queued");
    if (got) {
        CHECK(strlen(got) == total - 1, "long paste: %zu bytes of %zu", strlen(got), total - 1);
        int nl = 0;
        for (const char *c = got; *c; c++) nl += *c == '\n';
        CHECK(nl == LINES - 1, "long paste: %d newlines", nl);
        CHECK(strncmp(got, "line 000000 of", 14) == 0 && strstr(got, "\nline 059999 of a long pasted document, unchanged.") != NULL, "long paste: ends");
        CHECK(strchr(got, '\r') == NULL, "long paste: a CR was kept");
    }
    free(got);
    free(big);
    EXPECT_NONE();

    /* a line put back is the next one out */
    feed("a\rb\r");
    char *first = q4_input_pop();
    q4_input_unpop(first);
    EXPECT_LINE("a");
    EXPECT_LINE("b");
    CHECK(!q4_input_pending(), "the queue must be empty");
}

/* ------------------------------------------------------------------ quaerens */

/* Stand-ins for Quaerens's programs. The fake mathresearcher writes its
 * directory, its arguments and the list it was given to $FAKE_LOG, then
 * answers each \item with a verdict chosen by a word in it, as the real one
 * prints them, and writes the document and the certificates it is asked
 * for. The document has what the real one puts around a proof: a nested
 * itemize, a plot and its caption. */
static const char fake_mathresearcher[] =
    "#!/bin/sh\n"
    "if [ \"$1\" = --help ]; then echo '--cs --derive'; exit 0; fi\n"
    "if [ \"$2\" = --derive ]; then\n"
    "  IFS= read -r spec || exit 1\n"
    "  [ \"$spec\" = 'formal request' ] || exit 1\n"
    "  printf '%s\\n' \"$Q4_TEST_RECORD\"; exit 0\n"
    "fi\n"
    "for a in \"$@\"; do last=$a; done\n"
    "{ printf 'cwd %s\\n' \"$(pwd -P)\"; for a in \"$@\"; do printf 'arg %s\\n' \"$a\"; done; cat \"$last\"; } >> \"$FAKE_LOG\"\n"
    "doc= cert= at=\n"
    "while [ $# -gt 1 ]; do\n"
    "  case \"$1\" in\n"
    "    --plain-proofs|--proofs|--full-proofs) doc=$2; shift 2 ;;\n"
    "    --certificates) cert=$2; shift 2 ;;\n"
    "    --at) at=$2; shift 2 ;;\n"
    "    *) shift ;;\n"
    "  esac\n"
    "done\n"
    "grep -q SLOW \"$last\" && sleep 30\n"
    "grep -q NOVERDICT \"$last\" && { echo 'ERROR: the fake has no verdict'; exit 1; }\n"
    "grep -q FLOOD \"$last\" && head -c 300000 /dev/zero | tr '\\0' 'z'\n"
    "echo \"$last\"\n"
    "[ -n \"$doc\" ] && printf '%s\\n' '\\documentclass{article}' '\\begin{document}' '\\begin{enumerate}' > \"$doc\"\n"
    "k=0\n"
    "while IFS= read -r line; do\n"
    "  case \"$line\" in '\\item'*) ;; *) continue ;; esac\n"
    "  k=$((k + 1))\n"
    "  v='PROVED by the fake; certificate checked'\n"
    "  case \"$line\" in\n"
    "    *FALSEHOOD*) v='FALSE: does not hold for n = 2' ;;\n"
    "    *MYSTERY*) v='NOT PROVED: no method closes it' ;;\n"
    "    *GIBBERISH*) v='UNSUPPORTED: the relation between the two sides is missing' ;;\n"
    "  esac\n"
    "  [ -n \"$at\" ] && v=\"TRUE AT $at\"\n"
    "  printf '%4d. %s\\n' \"$k\" \"$v\"\n"
    "  [ -z \"$doc\" ] && continue\n"
    "  printf '%s\\n\\n' \"$line\" >> \"$doc\"\n"
    "  case \"$line\" in\n"
    "    *FALSEHOOD*) printf '%s\\n\\n' '\\textbf{No proof.} FALSE: does not hold for n = 2' >> \"$doc\" ;;\n"
    "    *HUGE*) { echo 'HUGE START'; head -c 100000 /dev/zero | tr '\\0' 'y'; printf '\\nHUGE END\\n\\n'; } >> \"$doc\" ;;\n"
    "    *) printf '%s\\n' \"PROOF OF $k\" '\\begin{itemize}' '\\item an inner step' '\\end{itemize}' '\\begin{center}' \\\n"
    "         '\\includegraphics[page=1,width=0.8\\textwidth]{doc-plots.pdf}' '\\end{center}' '{\\small \\textbf{Graph.} The plot.}' '' \\\n"
    "         \"END OF $k\" '' >> \"$doc\" ;;\n"
    "  esac\n"
    "done < \"$last\"\n"
    "[ -n \"$doc\" ] && printf '%s\\n' '\\end{enumerate}' '\\end{document}' >> \"$doc\"\n"
    "if [ -n \"$cert\" ]; then if grep -q BADCERT \"$last\"; then echo 'certificate BAD' > \"$cert\"; else echo 'certificate fake' > \"$cert\"; fi; fi\n"
    "if grep -q SPLITCHECK \"$last\"; then\n"
    "  printf 'OK\\nBAD\\nUNKNOWN\\n' > \"$cert\"\n"
    "  printf '%s\\n' '{\"record\":\"header\",\"schema\":\"quaerens-search-measures\",\"version\":1}' > records.jsonl\n"
    "  j=0; for bytes in 3 4 8; do j=$((j+1));\n"
    "    printf '{\"record\":\"item\",\"item\":%d,\"outcome\":\"PROVED\",\"certificate\":1,\"certificate_bytes\":%d}\\n' \"$j\" \"$bytes\" >> records.jsonl\n"
    "  done\n"
    "  if grep -q BROKENSPAN \"$last\"; then printf '\\n' >> \"$cert\"; fi\n"
    "fi\n"
    "grep -q FALSEHOOD \"$last\" && exit 1\n"
    "exit 0\n";

static const char fake_checker[] =
    "#!/bin/sh\n"
    "if [ \"$1\" = --expect ]; then\n"
    "  [ \"$2\" = 'formal request' ] && [ \"$3\" = '(result x (1 2 3 4 5) (0 1 1 0 1))' ] || exit 1\n"
    "  if grep -q BAD \"$4\"; then echo REJECTED; exit 1; fi\n"
    "  echo ACCEPTED; exit 0\n"
    "fi\n"
    "if grep -q UNKNOWN \"$1\"; then printf '   1. CANNOT CHECK\\nSummary: 0 certificates accepted, 1 not.\\n'; exit 1; fi\n"
    "if grep -q BAD \"$1\"; then printf '   1. REJECTED: the step does not hold\\nSummary: 0 certificates accepted, 1 not.\\n'; exit 1; fi\n"
    "printf '   1. ACCEPTED\\nSummary: 1 certificates accepted, 0 not.\\n'\n";

/* The whole of a file, owned by the caller; NULL when it cannot be read. */
static char *slurp(const char *path) {
    FILE *f = fopen(path, "rb");
    if (!f) return NULL;
    char *s = NULL;
    size_t n = 0, cap = 0;
    for (int c; (c = fgetc(f)) != EOF;) {
        if (n + 2 > cap) s = realloc(s, cap = cap ? 2 * cap : 4096);
        s[n++] = (char) c;
    }
    fclose(f);
    if (!s) s = malloc(1);
    s[n] = '\0';
    return s;
}

static char qlog[PATH_MAX], qtmp[PATH_MAX];

static bool empty_dir(const char *path) {
    DIR *d = opendir(path);
    if (!d) return false;
    bool empty = true;
    for (struct dirent *e; (e = readdir(d)) != NULL;) empty &= strcmp(e->d_name, ".") == 0 || strcmp(e->d_name, "..") == 0;
    closedir(d);
    return empty;
}

/* A quaerens call, its arguments as for run(); the fake's log is emptied
 * first, and afterwards the call's own directory (under qtmp, the TMPDIR
 * of these tests) must be gone. */
static q4_tool_result quaerens(const char *first, ...) {
    q4_tool_call c = { .name = "quaerens" };
    va_list ap;
    va_start(ap, first);
    for (const char *k = first; k != NULL; k = va_arg(ap, const char *)) {
        c.arg_name[c.n_args] = (char *) k;
        c.arg_val[c.n_args++] = va_arg(ap, char *);
    }
    va_end(ap);
    unlink(qlog);
    q4_tool_result r;
    q4_tool_run(&tools, &c, &r);
    CHECK(empty_dir(qtmp), "a quaerens call left its directory in %s", qtmp);
    return r;
}

/* The file name beside the mathresearcher of the tools, in out. */
static void beside_quaerens(const char *name, char out[PATH_MAX]) {
    snprintf(out, PATH_MAX, "%s", tools.quaerens);
    char *slash = strrchr(out, '/');
    if (slash) snprintf(slash + 1, PATH_MAX - (size_t) (slash + 1 - out), "%s", name);
}

/* What the fake was given: its log, with "arg X" for each argument. */
static bool logged(const char *s) {
    char *l = slurp(qlog);
    const bool has = l && strstr(l, s) != NULL;
    free(l);
    return has;
}

static void test_quaerens(void) {
    char fake[PATH_MAX], p[PATH_MAX], found[PATH_MAX];
    const char *binary = getenv("Q4_QUAERENS");
    char *saved_binary = binary ? strdup(binary) : NULL;
    const char *old_tmp = getenv("TMPDIR");
    char *saved_tmp = old_tmp ? strdup(old_tmp) : NULL;
    snprintf(qtmp, sizeof qtmp, "%s/qtmp", dir);                 /* the calls' directories go here, to be seen gone */
    mkdir(qtmp, 0755);
    setenv("TMPDIR", qtmp, 1);
    snprintf(qlog, sizeof qlog, "%s/fake.log", dir);
    setenv("FAKE_LOG", qlog, 1);
    snprintf(fake, sizeof fake, "%s/fakeq", dir);
    mkdir(fake, 0755);
    put_file("fakeq/mathresearcher", fake_mathresearcher);
    put_file("fakeq/checker", fake_checker);
    put_file("fakeq/INSTRUCTION.md", "# Guide\n## 1. First\nthe first section\n```sh\n# not a heading\n```\n"
                                     "## 2. Second\nthe opening of two\n### 2.1 Sub one\nin sub one\n## 3. Long\nthe opening of three\n");
    snprintf(p, sizeof p, "%s/mathresearcher", fake);
    chmod(p, 0755);
    snprintf(p, sizeof p, "%s/checker", fake);
    chmod(p, 0755);

    /* not found, not offered: no schema, no rules, and a call is refused */
    setenv("Q4_QUAERENS", "/nonexistent/mathresearcher", 1);
    CHECK(!q4_quaerens_find(found) && found[0] == '\0', "a missing mathresearcher was found: '%s'", found);
    snprintf(p, sizeof p, "%s/fakeq/INSTRUCTION.md", dir);
    setenv("Q4_QUAERENS", p, 1);
    CHECK(!q4_quaerens_find(found), "a file that is not executable was taken for mathresearcher");
    tools.quaerens[0] = '\0';
    char *schema = q4_tools_schema(false, false, false, false, false, NULL);
    CHECK(!strstr(schema, "quaerens"), "the schema offers quaerens without it");
    free(schema);
    bool has = false;
    char *sys = q4_agent_system_prompt(&tools, false, &has);
    CHECK(!strstr(sys, "Quaerens"), "the system prompt has Quaerens's rules without it");
    free(sys);
    q4_tool_result r = quaerens("statement", "\\forall x \\in \\mathbb{R}\\ (x^{2} + 1 > 0)", NULL);
    CHECK(r.failed && strstr(r.text, "not available"), "a call without mathresearcher: %s", r.text);
    q4_tool_result_free(&r);

    /* found through Q4_QUAERENS, offered: one schema line more, valid JSON, and the rules */
    snprintf(p, sizeof p, "%s/mathresearcher", fake);
    setenv("Q4_QUAERENS", p, 1);
    CHECK(q4_quaerens_find(tools.quaerens) && strstr(tools.quaerens, "/fakeq/mathresearcher"), "Q4_QUAERENS: '%s'", tools.quaerens);
    if (saved_binary) setenv("Q4_QUAERENS", saved_binary, 1); else unsetenv("Q4_QUAERENS");
    free(saved_binary);

    /* Lo schema e l'esecuzione devono ammettere lo stesso unico strumento,
     * anche se tutte le altre funzionalità sono disponibili nel processo. */
    tools.derive = q4_can_derive(tools.quaerens);
    CHECK(tools.derive, "derive capability not detected");
    tools.quaerens_only = true;
    schema = q4_tools_schema(true, true, true, true, true, &tools);
    const char *after = q4_json_skip(schema);
    CHECK(after && !strcmp(after, "\n") && strstr(schema, "\"name\": \"quaerens\""), "unexpected solver tools");
    CHECK(!strstr(schema, "\"name\": \"derive\""), "changed mathematical profile");
    CHECK(strstr(schema, "{Simplify}(E)") && strstr(schema, "{Factor}(E)") &&
          strstr(schema, "{GCD}(E,F)") && strstr(schema, "{LCM}(E,F)") && strstr(schema, "OnDomain"),
          "missing algebra operation notation");
    free(schema);
    has = true;
    sys = q4_agent_system_prompt(&tools, true, &has);
    CHECK(!has && !strstr(sys, "Working directory") && strstr(sys, "solution set"), "solver received project instructions");
    free(sys);
    r = run("bash", "command", "true", NULL);
    CHECK(r.failed && strstr(r.text, "Only the quaerens tool"), "shell access in solver mode");
    q4_tool_result_free(&r);
    r = run("read", "path", "AGENTS.md", NULL);
    CHECK(r.failed && strstr(r.text, "Only the quaerens tool"), "file access in solver mode");
    q4_tool_result_free(&r);
    r = quaerens("mode", "notation", NULL);
    CHECK(!r.failed && strstr(r.text, "2. Second"),
          "the notation guide was unavailable in solver mode: %s", r.text);
    q4_tool_result_free(&r);
    tools.quaerens_only = false;
    /* Il trasporto deve respingere un attestato riferito ad altri costi
     * o a un'altra richiesta prima che il modello possa riutilizzarlo. */
    schema = q4_tools_schema(false, false, true, false, false, &tools);
    CHECK(strstr(schema, "\"name\": \"derive\"") && strstr(schema, "\"specification\""), "missing derivation schema");
    free(schema);
    sys = q4_agent_system_prompt(&tools, false, &has);
    CHECK(strstr(sys, "the first tool is derive") && strstr(sys, "Hoare triples") &&
          !strstr(sys, "call quaerens BEFORE"), "ambiguous derivation instructions");
    free(sys);
    const char *record =
        "{\"schema\":\"quaerens.derive.v1\",\"status\":\"PROVED\",\"source\":\"formal request\","
        "\"source_cost\":{\"work\":1,\"reads\":2,\"slots\":3,\"span\":4,\"cells\":5},"
        "\"alternatives\":[{\"certificate_id\":1,\"expression\":\"x\",\"answer\":\"(result x (1 2 3 4 5) (0 1 1 0 1))\","
        "\"cost\":{\"work\":0,\"reads\":1,\"slots\":1,\"span\":0,\"cells\":1},"
        "\"certificate\":\"certificate cs-derive\\nOK\\n\"}],\"frontier\":[1]}";
    setenv("Q4_TEST_RECORD", record, 1);
    r = run("derive", "specification", "formal request", "budget", "100", NULL);
    CHECK(!r.failed && !strcmp(r.text, record), "derivation record: %s", r.text);
    CHECK(strstr(r.note, "work 1 -> 0, reads 2 -> 1"), "checked cost display: %s", r.note);
    q4_tool_result_free(&r);
    const char *mutations[] = { "formal request", "\"work\":0", "OK\\n", "\"certificate_id\":1", "\"frontier\":[1" };
    for (size_t j = 0; j < sizeof mutations/sizeof *mutations; j++) {
        char *bad = strdup(record);
        char *loc = strstr(bad, mutations[j]);
        if (j == 2) {
            q4_buf replace = { 0 };
            q4_buf_put(&replace, bad, (size_t)(loc-bad));
            q4_buf_puts(&replace, "BAD");
            q4_buf_puts(&replace, loc+2);
            free(bad);
            bad = q4_buf_take(&replace);
        } else loc[strlen(mutations[j])-1] = '7';
        setenv("Q4_TEST_RECORD", bad, 1);
        free(bad);
        r = run("derive", "specification", "formal request", NULL);
        CHECK(r.failed && !strstr(r.text, "PROVED"), "accepted derivation mutation %zu", j);
        CHECK(!strstr(r.note, "Alternative 1"), "displayed unchecked costs for mutation %zu", j);
        q4_tool_result_free(&r);
    }
    setenv("Q4_TEST_RECORD", "{\"schema\":\"quaerens.derive.v1\",\"status\":\"INCONCLUSIVE\"}", 1);
    r = run("derive", "specification", "formal request", NULL);
    CHECK(!r.failed && strstr(r.text, "INCONCLUSIVE"), "inconclusive search");
    q4_tool_result_free(&r);
    setenv("Q4_TEST_RECORD", "{}", 1);
    r = run("derive", "specification", "formal request", NULL);
    CHECK(r.failed, "accepted a record without a protocol");
    q4_tool_result_free(&r);
    unsetenv("Q4_TEST_RECORD");
    tools.derive = false;
    schema = q4_tools_schema(false, false, true, false, false, NULL);
    int lines = 0;
    for (const char *s = schema; *s; s++) lines += *s == '\n';
    CHECK(lines == 9, "%d schema lines with quaerens", lines);
    const char *line = strstr(schema, "{\"type\": \"function\", \"function\": {\"name\": \"quaerens\"");
    const char *e = line ? q4_json_skip(line) : NULL;
    CHECK(e && *e == '\n', "the quaerens schema is not one JSON object");
    q4_buf desc = { 0 };
    const char *props = line ? q4_json_get(q4_json_get(q4_json_get(line, "function"), "parameters"), "properties") : NULL;
    const char *stmt = props ? q4_json_get(q4_json_get(props, "statement"), "description") : NULL;
    CHECK(stmt && q4_json_string(stmt, &desc) && strstr(desc.s, "for all: \\forall x \\in \\mathbb{R}\\ (x^{2} + 1 > 0)\n")
          && strstr(desc.s, "They show the form only: send the problem you were given, not an example.\n")
          && !strstr(desc.s, "2 \\sin x > 1"),
          "the examples of the schema do not decode to LaTeX: %s", desc.s ? desc.s : "(none)");
    q4_buf_free(&desc);
    const char *vals = props ? q4_json_get(q4_json_get(props, "values"), "description") : NULL;
    CHECK(vals && q4_json_string(vals, &desc) && strstr(desc.s, "not decimals); the statement keeps its quantifier, \\forall x")
          && strstr(desc.s, "an integer for every letter of the prefix, also those the program assigns"),
          "the values of mode at: %s", desc.s ? desc.s : "(none)");
    q4_buf_free(&desc);
    free(schema);
    sys = q4_agent_system_prompt(&tools, false, &has);
    /* the obligation stays, and is scoped: mandatory for the formal kinds of work, named; absent for the rest */
    CHECK(strstr(sys, "# Formal reasoning: Quaerens (mandatory for formal work)") && strstr(sys, "It is mandatory whenever a task, or a part of it, needs a proof")
          && strstr(sys, "the correctness of a claim, an algorithm or a program; algorithmic or complexity analysis; an optimum; a search for counterexamples")
          && strstr(sys, "call quaerens BEFORE you answer") && strstr(sys, "never from your own reasoning or arithmetic alone")
          && strstr(sys, "A complexity or correctness claim about code you write is formal work too")
          && strstr(sys, "It is not used for anything else: writing, running and debugging ordinary programs, design, graphics, 3D, testing, trivial arithmetic, a factual question")
          && !strstr(sys, "for everything mathematical or algorithmic") && !strstr(sys, "for anything mathematical or algorithmic"),
          "the scope of the Quaerens rule");
    CHECK(strstr(sys, "- The whole problem first:") && strstr(sys, "even when it looks too hard")
          && strstr(sys, "before any computation in the shell") && strstr(sys, "Euler's number is e")
          && strstr(sys, "To check one value") == NULL && strstr(sys, "\n- python3: ")
          && strstr(sys, "after about ten calls on one question") && strstr(sys, "send your best attempt")
          && strstr(sys, "send them together, one per line")
          && strstr(sys, "it is not evidence that the claim cannot be stated")
          && strstr(sys, "never *") && strstr(sys, "(1/2, not 0.5)")
          && strstr(sys, "comes back with its worked solution")
          && strstr(sys, "do not cite statements ([Q7]) and do not name Quaerens")
          && !strstr(sys, "In your answer, cite") && !strstr(sys, "my reasoning, not verified")
          && strstr(sys, "write the proof yourself first")
          && strstr(sys, "Ask in the direction you claim") && strstr(sys, "Mode at decides a statement, which keeps its quantifier"),
          "Quaerens's rules");
    free(sys);

    /* decide: the verdict with its number, then the proof without its plot, then checker; nothing written in the
     * working directory; the statement is recorded as Quaerens read it */
    q4_claims_clear(&tools.claims);
    r = quaerens("statement", "  $\\forall x \\in \\mathbb{R}\\ (x^{2} + 1 > 0)$. % why not", NULL);
    CHECK(!r.failed, "decide: %s", r.text);
    STARTS(r, "[Q1] PROVED by the fake; certificate checked\n\nPROOF OF 1\n\\begin{itemize}\n\\item an inner step\n");
    HAS(r, "END OF 1");
    LACKS(r, "includegraphics");
    LACKS(r, "Graph.");
    HAS(r, "checker, run on its own, checked the 1 certificate again and accepted it.");
    CHECK(strcmp(r.note, "[Q1] PROVED by the fake; certificate checked") == 0, "note '%s'", r.note);
    const q4_claim *q1 = q4_claims_find(&tools.claims, 1);
    CHECK(tools.claims.n == 1 && tools.claims.last == 1 && q1 && strcmp(q1->statement, "\\forall x \\in \\mathbb{R}\\ (x^{2} + 1 > 0)") == 0
          && strcmp(q1->verdict, "PROVED by the fake; certificate checked") == 0 && !q1->values && !q1->doubted, "the record of Q1");
    CHECK(logged("arg --plain-proofs\narg doc.tex\narg --search-measures\narg records.jsonl\narg --certificates\narg proofs.cert\narg in.tex\n"), "decide's arguments");
    CHECK(logged("\\item $\\displaystyle \\forall x \\in \\mathbb{R}\\ (x^{2} + 1 > 0)$\n"), "the statement, cleaned, in the list");
    CHECK(get_file("in.tex") == NULL && get_file("doc.tex") == NULL, "the call wrote into the working directory");
    q4_tool_result_free(&r);

    /* Unicode symbols: Quaerens gets the LaTeX, and the result says what it read */
    r = quaerens("statement", "\u2200 n \u2208 \u2115 (n \u2265 5 \u27f9 2^{n} > n^{2})", NULL);
    CHECK(!r.failed, "Unicode: %s", r.text);
    CHECK(logged("\\item $\\displaystyle \\forall n \\in \\mathbb{N} (n \\ge 5 \\implies 2^{n} > n^{2})$\n"), "the statement, in LaTeX");
    HAS(r, "Unicode symbols were written as LaTeX commands, which is the only notation Quaerens reads. It read:\n"
           "\\forall n \\in \\mathbb{N} (n \\ge 5 \\implies 2^{n} > n^{2})");
    q4_tool_result_free(&r);

    /* a symbol without a command stays, and an UNSUPPORTED names it */
    r = quaerens("statement", "GIBBERISH \u03b1 \u2248 1", NULL);
    HAS(r, "These characters are not LaTeX, and Quaerens cannot read them: \u03b1 \u2248.");
    LACKS(r, "It read:");
    q4_tool_result_free(&r);

    /* several statements: the verdicts first, then the proofs that say more than the verdict; what NOT PROVED calls for */
    q4_claims_clear(&tools.claims);
    r = quaerens("statement", "x > 0\n\n% a comment line\nFALSEHOOD\nMYSTERY", NULL);
    CHECK(!r.failed, "several: %s", r.text);
    STARTS(r, "[Q1] PROVED by the fake; certificate checked\n[Q2] FALSE: does not hold for n = 2\n[Q3] NOT PROVED: no method closes it\n\n"
              "--- [Q1] x > 0\nPROOF OF 1\n");
    LACKS(r, "--- [Q2]");                                  /* "No proof." says no more than the verdict */
    HAS(r, "--- [Q3] MYSTERY\nPROOF OF 3");
    HAS(r, "NOT PROVED: this is not established");
    CHECK(strcmp(r.note, "3 statements, [Q1] to [Q3]: 1 proved, 1 false, 1 not proved") == 0, "note '%s'", r.note);
    CHECK(tools.claims.n == 3 && strcmp(q4_claims_find(&tools.claims, 3)->statement, "MYSTERY") == 0, "the records of several");
    q4_tool_result_free(&r);

    /* UNSUPPORTED is no answer, and a triple outside mode program is pointed there */
    r = quaerens("statement", "GIBBERISH x := 1", NULL);
    CHECK(!r.failed, "unsupported is a result");
    HAS(r, "UNSUPPORTED is no answer");
    HAS(r, "only to the submitted statement");
    HAS(r, "mode notation gives the guide");
    HAS(r, "A Hoare triple goes with mode program.");
    q4_tool_result_free(&r);

    /* the statement and the values reach the program literally: no shell sees them */
    char evil[3 * PATH_MAX], values[2 * PATH_MAX], pwned[PATH_MAX];
    snprintf(pwned, sizeof pwned, "%s/pwned", dir);
    snprintf(evil, sizeof evil, "x > 0 ; touch %s1 ; `touch %s2` | cat > %s3 & 'q' \"dq\" * ~ \\(", pwned, pwned, pwned);
    snprintf(values, sizeof values, "x = 1, $(touch %s4) `touch %s5`; touch %s6", pwned, pwned, pwned);
    r = quaerens("mode", "program", "statement", evil, "values", values, NULL);
    CHECK(!r.failed, "metacharacters: %s", r.text);
    char want[4 * PATH_MAX];
    snprintf(want, sizeof want, "\\item $\\displaystyle %s$\n", evil);
    CHECK(logged(want), "the statement did not reach the program as written");
    snprintf(want, sizeof want, "arg --cs\narg --at\narg %s\narg in.tex\n", values);
    CHECK(logged(want), "the values did not reach the program as one argument");
    for (int i = 1; i <= 6; i++) {
        snprintf(p, sizeof p, "%s%d", pwned, i);
        CHECK(access(p, F_OK) != 0, "%s exists: a shell ran the model's text", p);
    }
    q4_tool_result_free(&r);

    /* the other modes' arguments */
    r = quaerens("mode", "explain", "statement", "x > 0", NULL);
    CHECK(logged("arg --proofs\narg doc.tex\n") && strstr(r.text, "PROOF OF 1"), "explain: %s", r.text);
    q4_tool_result_free(&r);
    r = quaerens("mode", "explain", "full", "true", "statement", "x > 0", NULL);
    CHECK(logged("arg --full-proofs\narg doc.tex\n"), "explain with full");
    q4_tool_result_free(&r);
    /* while the agent asks for a worked solution, decide runs as explain; at and program do not change */
    tools.decide_explains = true;
    r = quaerens("statement", "x > 0", NULL);
    CHECK(logged("arg --proofs\narg doc.tex\n"), "decide while a worked solution is due");
    q4_tool_result_free(&r);
    r = quaerens("mode", "decide", "statement", "x > 0", NULL);
    CHECK(logged("arg --proofs\narg doc.tex\n"), "mode decide while a worked solution is due");
    q4_tool_result_free(&r);
    /* A parità di turno, il secondo controllo eredita la politica
     * aggiornata dal primo. Una domanda nuova richiede di nuovo i passaggi. */
    q4_quaerens_begin(&tools);
    r = quaerens("mode", "decide", "statement", "x > 0", NULL);
    CHECK(q4_quaerens_observe(&tools, "decide", &r) && !tools.decide_explains &&
          tools.quaerens_calls == 1 && strstr(r.text, "PROOF OF 1"), "first decision supplies the steps");
    q4_tool_result_free(&r);
    r = quaerens("mode", "decide", "statement", "x > 1", NULL);
    CHECK(logged("arg --plain-proofs\narg doc.tex\n") && !logged("arg --proofs") &&
          q4_quaerens_observe(&tools, "decide", &r) && tools.quaerens_calls == 2,
          "second decision requests plain proofs");
    q4_tool_result_free(&r);
    r = quaerens("mode", "explain", "statement", "x > 1", NULL);
    CHECK(logged("arg --proofs") && strstr(r.text, "PROOF OF 1"), "explicit explanation remains available");
    q4_tool_result_free(&r);
    q4_quaerens_begin(&tools);
    CHECK(tools.decide_explains && !tools.quaerens_calls && tools.quaerens_since == tools.claims.last,
          "a new message resets the proof request but preserves claim numbers");
    tools.decide_explains = false;
    q4_claims_clear(&tools.claims);
    r = quaerens("mode", "at", "values", "x = 1/2", "statement", "x > 0", NULL);
    CHECK(!r.failed && strstr(r.text, "[Q1] TRUE AT x = 1/2\nQuaerens record ") == r.text, "at: %s", r.text);
    CHECK(q4_claims_find(&tools.claims, 1) && strcmp(q4_claims_find(&tools.claims, 1)->values, "x = 1/2") == 0, "at's values recorded");
    {
        q4_claims history = {0};
        q4_claims_recall(&history, r.text, true);
        const q4_claim *point = q4_claims_find(&history, 1);
        CHECK(point && point->values && point->statement && !strcmp(point->values, "x = 1/2") &&
              !strcmp(point->statement, "x > 0"), "the statement and point must survive replay");
        q4_claims_clear(&history);
    }
    CHECK(logged("arg --at\narg x = 1/2\narg in.tex\n") && !logged("--certificates"), "at's arguments");
    q4_tool_result_free(&r);
    r = quaerens("mode", "program", "statement", "x > 0", NULL);
    CHECK(logged("arg --cs\narg --certificates\narg proofs.cert\narg in.tex\n"), "program's arguments");
    q4_tool_result_free(&r);

    /* the arguments refused before anything runs */
    const char *refused[][6] = {
        { "mode", "at", "statement", "x > 0", NULL, NULL },                       /* at needs values */
        { "mode", "decide", "values", "x = 1", "statement", "x > 0" },            /* values without at or program */
        { "mode", "prove", "statement", "x > 0", NULL, NULL },                    /* no such mode */
        { "statement", "\\item x > 0 $ y > 0", NULL, NULL, NULL, NULL },          /* a $ inside */
        { "statement", " \n % nothing\n", NULL, NULL, NULL, NULL },               /* no statement */
        { "timeout_sec", "soon", "statement", "x > 0", NULL, NULL },
    };
    for (size_t i = 0; i < sizeof refused / sizeof refused[0]; i++) {
        r = quaerens(refused[i][0], refused[i][1], refused[i][2], refused[i][3], refused[i][4], refused[i][5], NULL);
        CHECK(r.failed && strncmp(r.text, "Tool error: ", 12) == 0 && !logged("arg"), "refused call %zu: %s", i, r.text);
        q4_tool_result_free(&r);
    }
    char longv[700];
    memset(longv, '1', sizeof longv - 1);
    longv[sizeof longv - 1] = '\0';
    r = quaerens("mode", "at", "values", longv, "statement", "x > 0", NULL);
    CHECK(r.failed && strstr(r.text, "values is longer") && !logged("arg"), "long values are cut or run: %s", r.text);
    q4_tool_result_free(&r);
    char many[1024] = "";
    for (int i = 0; i < 21; i++) strcat(many, "x > 0\n");
    r = quaerens("statement", many, NULL);
    CHECK(r.failed && strstr(r.text, "more than 20"), "21 statements: %s", r.text);
    q4_tool_result_free(&r);

    /* no verdict: the call fails with what the program said; a rejection by checker puts the verdicts in doubt */
    const int before = tools.claims.last;
    r = quaerens("statement", "NOVERDICT", NULL);
    CHECK(r.failed, "no verdict is a failure");
    HAS(r, "ERROR: the fake has no verdict");
    CHECK(tools.claims.last == before, "a call without verdicts took a number");
    q4_tool_result_free(&r);
    r = quaerens("statement", "BADCERT", NULL);
    HAS(r, "It REJECTED a certificate");
    CHECK(tools.claims.n > 0 && tools.claims.v[tools.claims.n - 1].doubted, "a rejected certificate left its record trusted");
    q4_tool_result_free(&r);

    /* Un rifiuto non si propaga a due voci indipendenti. Un controllo
     * inconcludente non vale come un'accettazione. */
    {
        int begin = tools.claims.last+1;
        r = quaerens("statement", "SPLITCHECK\nBADCERT\nTHIRD", NULL);
        q4_claims stored = {0};
        q4_claims_recall(&stored, r.text, true);
        const q4_cite_kind kinds[] = {Q4_CITE_CERTIFIED, Q4_CITE_OPEN, Q4_CITE_ESTABLISHED};
        const q4_recheck checks[] = {Q4_CHECK_ACCEPTED, Q4_CHECK_REJECTED, Q4_CHECK_INCONCLUSIVE};
        for (int j = 0; j < 3; j++) {
            q4_buf rendered = {0};
            const q4_claim *restored = q4_claims_find(&stored, begin+j);
            CHECK(!r.failed && q4_cite_badge(&tools.claims, begin+j, &rendered) == kinds[j], "per-item check %d", j);
            q4_buf_free(&rendered);
            CHECK(restored && restored->recheck == checks[j] &&
                  q4_cite_badge(&stored, begin+j, &rendered) == kinds[j], "per-item replay %d", j);
            q4_buf_free(&rendered);
        }
        q4_claims_clear(&stored);
        q4_tool_result_free(&r);
        r = quaerens("statement", "SPLITCHECK\nBROKENSPAN\nTHIRD", NULL);
        CHECK(!r.failed && tools.claims.v[tools.claims.n-3].coverage == Q4_COVERAGE_NONE,
              "an inconsistent certificate stream must not authorize a badge");
        q4_tool_result_free(&r);
    }

    /* the timeout, the output and the proofs are bounded */
    const double t0 = q4_now_ms();
    r = quaerens("statement", "SLOW", "timeout_sec", "1", NULL);
    CHECK(r.failed && strstr(r.text, "did not finish (killed after the 1 s timeout"), "timeout: %s", r.text);
    CHECK(q4_now_ms() - t0 < 10000, "the timeout took %.0f ms", q4_now_ms() - t0);
    q4_tool_result_free(&r);
    r = quaerens("statement", "FLOOD", NULL);
    STARTS(r, "[Q");
    HAS(r, "] PROVED by the fake");
    CHECK(!r.failed && strlen(r.text) < 4096, "a flood of output: %zu bytes", strlen(r.text));
    q4_tool_result_free(&r);
    r = quaerens("statement", "HUGE", NULL);
    HAS(r, "HUGE START");
    HAS(r, "more bytes left out]");
    LACKS(r, "HUGE END");
    CHECK(strlen(r.text) < 24 * 1024 + 1024, "a long proof: %zu bytes", strlen(r.text));
    q4_tool_result_free(&r);

    /* notation: the contents (a # in a block of code is no heading), a section by number or by words, a long one;
     * the guide decides nothing, so it takes no number */
    const int guide_before = tools.claims.last;
    r = quaerens("mode", "notation", NULL);
    CHECK(!r.failed && strstr(r.text, "1. First\n2. Second\n  2.1 Sub one\n3. Long\n") && !strstr(r.text, "not a heading"),
          "contents: %s", r.text);
    CHECK(tools.claims.last == guide_before, "the guide took a number");
    q4_tool_result_free(&r);
    r = quaerens("mode", "notation", "section", "2.", NULL);
    CHECK(strcmp(r.text, "## 2. Second\nthe opening of two\n### 2.1 Sub one\nin sub one") == 0, "section 2: %s", r.text);
    q4_tool_result_free(&r);
    r = quaerens("mode", "notation", "section", "SUB ONE", NULL);
    CHECK(strcmp(r.text, "### 2.1 Sub one\nin sub one") == 0, "section by words: %s", r.text);
    q4_tool_result_free(&r);
    r = quaerens("mode", "notation", "section", "zebra", NULL);
    CHECK(!r.failed && strstr(r.text, "No heading of the guide matches \"zebra\".\n") && strstr(r.text, "2.1 Sub one"), "%s", r.text);
    q4_tool_result_free(&r);
    q4_buf md = { 0 };
    q4_buf_puts(&md, "# Guide\n## 1. Long\nopening\n### 1.1 A\n");
    for (int i = 0; i < 2000; i++) q4_buf_puts(&md, "some text of the subsection, long enough\n");
    put_file("fakeq/INSTRUCTION.md", md.s);
    q4_buf_free(&md);
    r = quaerens("mode", "notation", "section", "1", NULL);
    CHECK(strcmp(r.text, "## 1. Long\nopening\n\nThis section is longer than one result. Its parts:\n  1.1 A\nAsk for one of them with section.") == 0,
          "a long section: %.300s", r.text);
    q4_tool_result_free(&r);
    r = quaerens("mode", "notation", "section", "1.1", NULL);
    STARTS(r, "### 1.1 A\nsome text");
    HAS(r, "more bytes left out]");
    CHECK(strlen(r.text) < 16 * 1024 + 256, "a long section without parts: %zu bytes", strlen(r.text));
    q4_tool_result_free(&r);
    snprintf(p, sizeof p, "%s/fakeq/INSTRUCTION.md", dir);
    unlink(p);
    r = quaerens("mode", "notation", NULL);
    CHECK(r.failed && strstr(r.text, "make quaerens"), "no guide: %s", r.text);
    q4_tool_result_free(&r);

    /* the screen's line names the mode, and in mode notation the section */
    char what[256];
    q4_tool_call c = { .name = "quaerens", .n_args = 2, .arg_name = { "mode", "statement" }, .arg_val = { "explain", "x > 0" } };
    q4_tool_describe(&c, what, sizeof what);
    CHECK(strcmp(what, "explain: x > 0") == 0, "described '%s'", what);
    c.arg_val[0] = "decide";
    q4_tool_describe(&c, what, sizeof what);
    CHECK(strcmp(what, "x > 0") == 0, "described '%s'", what);
    c = (q4_tool_call) { .name = "quaerens", .n_args = 2, .arg_name = { "mode", "section" }, .arg_val = { "notation", "5.12" } };
    q4_tool_describe(&c, what, sizeof what);
    CHECK(strcmp(what, "notation: 5.12") == 0, "described '%s'", what);

    /* Quaerens itself, when `make quaerens` has put it beside the test (build/) */
    if (!q4_quaerens_find(tools.quaerens)) {
        fprintf(stderr, "agent: Quaerens not found beside the test (make quaerens): its end-to-end checks are skipped\n");
    } else {
        q4_claims_clear(&tools.claims);
        if ((tools.derive = q4_can_derive(tools.quaerens))) {
            r = run("derive", "specification",
                    "(derive (dims) (inputs (x) (y) (z)) (objective work) (add (mul x y) (mul x z)))", NULL);
            CHECK(!r.failed && strstr(r.text, "PROVED") && strstr(r.text, "certificate_id"),
                  "real derivation was not independently checked: %s", r.text);
            q4_tool_result_free(&r);
            r = run("derive", "specification",
                    "(derive (dims (n 8) (m 9)) (inputs (a n)) (objective work) (sum i m (at a i)))", NULL);
            CHECK(!r.failed && strstr(r.text, "UNSUPPORTED"), "incompatible dimensions: %s", r.text);
            q4_tool_result_free(&r);
            tools.derive = false;
        }
        r = quaerens("statement", "\\forall n \\in \\mathbb{N}\\ (n \\ge 5 \\implies 2^{n} > n^{2})", NULL);
        STARTS(r, "[Q1] PROVED by induction on n >= 5; certificate checked");
        q4_buf badge = { 0 };
        CHECK(q4_cite_badge(&tools.claims, 1, &badge) == Q4_CITE_CERTIFIED, "Quaerens's own proof: %s", badge.s);
        q4_buf_free(&badge);
        CHECK(!r.failed && strstr(r.text, "\\textbf{Proof.} By induction"), "a true statement: %s", r.text);
        q4_tool_result_free(&r);
        r = quaerens("statement", "\\forall n \\in \\mathbb{N}\\ (2^{n} > n^{2})", NULL);
        CHECK(!r.failed && strstr(r.text, "[Q2] FALSE: does not hold for n = 2\nQuaerens record ") == r.text, "a false statement: %s", r.text);
        q4_tool_result_free(&r);
        r = quaerens("mode", "explain", "statement", "\\{x \\in \\mathbb{R} \\mid x^{2} - 1 > 0\\}", NULL);
        STARTS(r, "[Q3] SOLVED by the sign table, certificate checked: x < -1 \\lor x > 1\n\n");
        CHECK(!r.failed && strstr(r.text, "Step 1"), "a solution set, explained: %s", r.text);
        q4_tool_result_free(&r);
        r = quaerens("mode", "program", "statement", "\\forall x, n \\in \\mathbb{Z}\\ [n \\ge 0]\\ x := 0;\\ \\mathbf{while}\\ x < n\\ "
                     "\\mathbf{invariant}\\ x \\le n\\ \\mathbf{decreases}\\ n - x\\ \\mathbf{do}\\ x := x + 1\\ \\mathbf{od}\\ [x = n]", NULL);
        STARTS(r, "[Q4] PROVED: 5 verification conditions, 5 with a checked certificate");
        CHECK(!r.failed, "a triple: %s", r.text);
        CHECK(q4_cite_badge(&tools.claims, 4, &badge) == Q4_CITE_CERTIFIED, "a triple's proof: %s", badge.s);
        q4_buf_free(&badge);
        q4_tool_result_free(&r);
        r = quaerens("mode", "program", "values", "x = 1, y = 0",
                     "statement", "\\forall x, y \\in \\mathbb{Z}\\ \\{\\mathbf{true}\\}\\ y := x + 1\\ \\{y > x + 1\\}", NULL);
        STARTS(r, "[Q5] FALSE AT x = 1, y = 0: the run ends with");
        CHECK(!r.failed, "a triple run: %s", r.text);
        q4_tool_result_free(&r);
        r = quaerens("mode", "at", "values", "x = 0", "statement", "\\forall x \\in \\mathbb{R}\\ \\left(\\frac{1}{x} \\ne 0\\right)", NULL);
        CHECK(!r.failed && strstr(r.text, "[Q6] FALSE AT x = 0\nQuaerens record ") == r.text, "at a point: %s", r.text);
        q4_tool_result_free(&r);
        tools.quaerens_only = true;
        r = quaerens("mode", "explain", "statement", "\\{x \\in \\mathbb{R} \\mid \\log_{x} 2 = x\\}", NULL);
        STARTS(r, "[Q7] SOLVED");
        CHECK(!r.failed && q4_cite_badge(&tools.claims, 7, &badge) == Q4_CITE_CERTIFIED,
              "the original equation was not certified: %s", r.text);
        q4_buf_free(&badge);
        q4_tool_result_free(&r);
        r = quaerens("mode", "explain", "statement", "\\operatorname{Simplify}(\\ln(uv)-\\ln u-\\ln v)", NULL);
        STARTS(r, "[Q8] SOLVED");
        CHECK(!r.failed && strstr(r.text, "OnDomain") && strstr(r.text, "u>0\\land v>0") &&
              q4_cite_badge(&tools.claims, 8, &badge) == Q4_CITE_CERTIFIED,
              "missing certified domain in symbolic simplification: %s", r.text);
        q4_buf_free(&badge);
        q4_tool_result_free(&r);
        /* La copertura riguarda l'intero enunciato, anche quando una
         * sola congiunzione produce più certificati. */
        const char *scope =
            "\\forall n \\in \\mathbb{N}\\ (n+1>n)\n"
            "\\forall x \\in \\mathbb{Q} \\setminus \\{0\\}\\ (\\frac{x}{x}=1)\n"
            "(\\forall n \\in \\mathbb{N}\\ (n+1>n)) \\land (\\forall x \\in \\mathbb{Q} \\setminus \\{0\\}\\ (\\frac{x}{x}=1))\n"
            "(\\forall x \\in \\mathbb{Q} \\setminus \\{0\\}\\ (\\frac{x}{x}=1)) \\land (\\forall n \\in \\mathbb{N}\\ (n+1>n))\n"
            "(1+1=2) \\land (\\forall n \\in \\mathbb{N}\\ (n+1>n))\n"
            "(1+1=2) \\land (\\forall a \\in \\mathbb{R}\\ \\forall x \\in \\mathbb{R}\\ (\\tan x > a \\iff \\frac{\\sin x}{\\cos x}>a))";
        int first = tools.claims.last + 1;
        r = quaerens("statement", scope, NULL);
        q4_claims replay = {0};
        q4_claims_recall(&replay, r.text, true);
        for (int j = 0; j < 6; j++) {
            q4_cite_kind expected_kind = j == 0 || j == 4 ? Q4_CITE_CERTIFIED : Q4_CITE_ESTABLISHED;
            CHECK(!r.failed && q4_cite_badge(&tools.claims, first+j, &badge) == expected_kind, "live coverage for item %d: %s", j+1, badge.s);
            q4_buf_free(&badge);
            CHECK(q4_cite_badge(&replay, first+j, &badge) == expected_kind, "restored coverage for item %d: %s", j+1, badge.s);
            q4_buf_free(&badge);
        }
        q4_claims_clear(&replay);
        q4_tool_result_free(&r);

        /* Le cifre di ogni numero formano una sola unità, anche in apice. */
        const char *expressions[] = {"√16=4", "√16=6", "√100=0", "2²³=8388608", "2²³=64", "√(16)=4"};
        const bool holds[] = {true, false, false, true, false, true};
        for (size_t j = 0; j < sizeof holds/sizeof *holds; j++) {
            r = quaerens("statement", expressions[j], NULL);
            const q4_claim *live = q4_claims_find(&tools.claims, tools.claims.last);
            CHECK(!r.failed && live && !strncmp(live->verdict, holds[j] ? "PROVED" : "FALSE", holds[j] ? 6 : 5),
                  "wrong grouping of %s: %s", expressions[j], r.text);
            q4_claims_recall(&replay, r.text, true);
            const q4_claim *restored = q4_claims_find(&replay, tools.claims.last);
            CHECK(restored && restored->statement && live && !strcmp(live->statement, restored->statement) &&
                  !strcmp(restored->original ? restored->original : restored->statement, expressions[j]) &&
                  !strcmp(restored->verdict, live->verdict) && restored->recheck == live->recheck,
                  "lost statement %s on replay", expressions[j]);
            q4_claims_clear(&replay);
            q4_tool_result_free(&r);
        }
        tools.quaerens_only = false;
        beside_quaerens("INSTRUCTION.md", p);
        if (access(p, R_OK) == 0) {
            r = quaerens("mode", "notation", NULL);
            CHECK(!r.failed && strstr(r.text, "4. The formal notation\n  4.1 Sets of numbers\n") && strstr(r.text, "5.12 Programs and Hoare triples"),
                  "the guide's contents: %s", r.text);
            q4_tool_result_free(&r);
            r = quaerens("mode", "notation", "section", "5.12", NULL);
            STARTS(r, "### 5.12 Programs and Hoare triples\n");
            q4_tool_result_free(&r);
        }
    }

    tools.quaerens[0] = '\0';
    unsetenv("FAKE_LOG");
    if (saved_tmp) setenv("TMPDIR", saved_tmp, 1); else unsetenv("TMPDIR");
    free(saved_tmp);
}

/* /effort: the level names, and the keys of the menu the level is chosen from. */
static void test_effort(void) {
    q4_effort e = Q4_EFFORT_HIGH;
    CHECK(q4_effort_parse("off", &e) && e == Q4_EFFORT_OFF, "off");
    CHECK(q4_effort_parse("low", &e) && e == Q4_EFFORT_LOW, "low");
    CHECK(q4_effort_parse("high", &e) && e == Q4_EFFORT_HIGH, "high");
    CHECK(q4_effort_parse("xhigh", &e) && e == Q4_EFFORT_XHIGH, "xhigh");
    CHECK(!q4_effort_parse("medium", &e) && e == Q4_EFFORT_XHIGH, "a name that is no level leaves the value");
    CHECK(!q4_effort_parse("", &e) && !q4_effort_parse("High", &e), "empty, other case");
    for (int i = 0; i < 4; i++) {
        q4_effort back = Q4_EFFORT_OFF;
        CHECK(q4_effort_parse(q4_effort_name((q4_effort) i), &back) && back == (q4_effort) i, "name and parse agree on level %d", i);
    }
    /* the command's argument: a name is taken without a menu, around blanks */
    e = Q4_EFFORT_HIGH;
    CHECK(q4_effort_choose(" low", Q4_EFFORT_HIGH, &e) == 1 && e == Q4_EFFORT_LOW, "/effort low");
    CHECK(q4_effort_choose("  xhigh  ", Q4_EFFORT_HIGH, &e) == 1 && e == Q4_EFFORT_XHIGH, "/effort xhigh, blanks around");
    CHECK(q4_effort_choose(" high", Q4_EFFORT_HIGH, &e) == 1 && e == Q4_EFFORT_HIGH, "the current level is a choice too");
    CHECK(q4_effort_choose(" max", Q4_EFFORT_HIGH, &e) == -1 && e == Q4_EFFORT_HIGH, "/effort max");
    CHECK(q4_effort_choose(" a-very-long-word-that-is-no-level", Q4_EFFORT_HIGH, &e) == -1, "a long word");

    bool done = true;
    #define KEY(n, cur, bytes) q4_menu_key(n, cur, (const unsigned char *) (bytes), sizeof (bytes) - 1, &done)
    CHECK(KEY(4, 2, "\033[A") == 1 && !done, "up");
    CHECK(KEY(4, 2, "\033[B") == 3 && !done, "down");
    CHECK(KEY(4, 3, "\033[B") == 0 && KEY(4, 0, "\033[A") == 3, "around the ends");
    CHECK(KEY(4, 1, "\033OA") == 0 && KEY(4, 1, "\033OB") == 2, "the application-mode arrows");
    CHECK(KEY(4, 1, "\033[1;2B") == 2, "an arrow with a modifier");
    CHECK(KEY(4, 1, "\033[C") == 1 && KEY(4, 1, "\033[D") == 1 && !done, "left and right do nothing");
    CHECK(KEY(4, 1, "k") == 0 && KEY(4, 1, "j") == 2 && KEY(4, 1, "\x10") == 0 && KEY(4, 1, "\x0e") == 2 && KEY(4, 3, "\t") == 0, "k, j, Ctrl-P, Ctrl-N, Tab");
    CHECK(KEY(4, 0, "3") == 2 && !done && KEY(4, 0, "9") == 0, "a digit marks that item, one past the end does nothing");
    CHECK(KEY(4, 2, "\r") == 2 && done, "Enter takes the marked item");
    CHECK(KEY(4, 1, "\n") == 1 && done, "a line feed too");
    CHECK(KEY(4, 2, "\033") == -1 && !done, "Esc alone leaves");
    CHECK(KEY(4, 2, "q") == -1 && KEY(4, 2, "\x03") == -1 && KEY(4, 2, "\x04") == -1, "q, Ctrl-C, Ctrl-D leave");
    CHECK(KEY(4, 2, "x") == 2 && !done, "any other key changes nothing");
    CHECK(KEY(4, 2, "") == -1, "no bytes: the input ended");
    #undef KEY
}

/* q4_task_formal: the words of formal work, in English and Italian, at a
 * word's start (whole words where marked), and the symbols; plain
 * programming, design and graphics tasks are not formal. */
static void test_task_formal(void) {
    static const char *const formal[] = {
        "Prove that the sum of the first n odd numbers is n^2.", "Give a proof of Lagrange's theorem",
        "What is the time complexity of this merge sort? Is O(n log n) right?", "Find a counterexample to 2^n > n^2",
        "Show the loop invariant holds and the function terminates (termination)", "Compute the integral of x e^x",
        "Solve the inequality x^2 - 5x + 6 < 0", "Is this sorting algorithm correct? Check its correctness.",
        "Minimize f(x) = x^2 - 4x subject to x >= 0", "Dimostra che la successione converge",
        "Qual è la complessità di questo algoritmo?", "Trova un controesempio", "Calcola la derivata di sin(x)/x",
        "\\forall n \\in \\mathbb{N}\\ (n^{2} \\ge n)", "Implement binary search in Go and state its worst-case bound",
        "Is the loop correct for every n >= 0, and how many iterations does it perform?", "Quante iterazioni fa il ciclo?",
        "tell me how many loop iterations fast doubling performs for a given n",
    };
    static const char *const plain[] = {
        "Write a CLI in Python that counts words in a file", "Make a landing page for a bakery",
        "Generate a 64x64 icon of a crate", "Model a wooden crate in Blender and export it to glTF",
        "What is 17 + 25?", "Who wrote The Name of the Rose?", "Fix the failing test in src/parser.c",
        "Proofread the README", "Add a --limit flag to the tool", "Optimize the image loading for speed",
        "Risolvi il bug nel parser", "the function foo(n) crashes on empty input", "for every name in the list, print it",
    };
    for (size_t i = 0; i < sizeof formal / sizeof formal[0]; i++) CHECK(q4_task_formal(formal[i]), "not formal: %s", formal[i]);
    for (size_t i = 0; i < sizeof plain / sizeof plain[0]; i++) CHECK(!q4_task_formal(plain[i]), "taken for formal: %s", plain[i]);
    CHECK(!q4_task_formal(NULL) && !q4_task_formal(""), "no task");
}

/* Anche l'esito negativo dopo la prima riga deve arrivare al revisore.
 * La stringa decodificata ricostruisce l'intero messaggio e le righe
 * interne non si confondono con l'apertura di un altro campione. */
static void test_review_action(void) {
    q4_buf report = { 0 }, decoded = { 0 };
    q4_tool_result result = { .text = "[Q1] SOLVED\nIt REJECTED a certificate of this call.\nEND\nSAMPLE 5\t\"value\"" };
    q4_review_action(&report, &result);
    const char prefix[] = "\nTOOL result [Q1] SOLVED\nACTION_RECORD ";
    CHECK(!strncmp(report.s, prefix, sizeof prefix-1), "missing action summary");
    const char *record = strstr(report.s, "ACTION_RECORD ");
    if (record) {
        record += strlen("ACTION_RECORD ");
        CHECK(!strchr(record, '\n') && q4_json_skip(record) == report.s+report.n, "broken review framing");
        CHECK(q4_json_string(record, &decoded) && decoded.s && !strcmp(decoded.s, result.text),
              "incomplete action evidence");
    }
    q4_buf_free(&decoded);
    q4_buf_free(&report);

    /* Il limite del riassunto cade dentro un carattere di tre byte. */
    char message[600];
    memset(message, 'x', 511);
    strcpy(message+511, "\xe2\x80\x94" "details\n[Q2] FALSE");
    result.text = message;
    result.failed = true;
    q4_review_action(&report, &result);
    record = strstr(report.s, "\nACTION_RECORD ");
    CHECK(record && record-report.s == (int)strlen("\nTOOL error ")+511, "split multibyte summary");
    CHECK(record && q4_json_string(record+strlen("\nACTION_RECORD "), &decoded) &&
          decoded.s && !strcmp(decoded.s, message), "lost long error detail");
    q4_buf_free(&decoded);
    size_t before = report.n;
    result.text = NULL;
    q4_review_action(&report, &result);
    CHECK(!strcmp(report.s+before, "\nTOOL error \nACTION_RECORD \"\""), "missing empty result in second action");
    q4_buf_free(&report);
}

/* q4_quaerens_count: the calls of a task counted, nothing before the
 * threshold, the reminder at Q4_QUAERENS_NOTE and every Q4_QUAERENS_AGAIN
 * calls after it, listing the task's established verdicts from the record
 * (not those of an earlier task, not a doubted one) and counting the open
 * ones; a new task starts the count again. */
static void test_quaerens_count(void) {
    q4_tools t2 = { 0 };
    q4_buf note = { 0 };
    /* an earlier task's verdict, then the task's own */
    q4_claims_recall(&t2.claims, "[Q1] PROVED by an earlier task\n\n--- [Q1] \\forall x \\in \\mathbb{R}\\ (x^{2} \\ge 0)\n", true);
    q4_quaerens_begin(&t2);
    CHECK(t2.quaerens_calls == 0 && t2.quaerens_since == 1, "begin: %d calls since %d", t2.quaerens_calls, t2.quaerens_since);
    q4_claims_recall(&t2.claims, "[Q2] PROVED by induction; certificate checked\n[Q3] NOT PROVED: no method\n[Q4] UNSUPPORTED: x\n"
                                 "[Q5] SOLVED by the sign table: x < 1\n\n--- [Q2] \\forall n \\in \\mathbb{N}\\ (2^{n} \\ge n + 1)\n"
                                 "--- [Q3] lemma three\n--- [Q4] lemma four\n--- [Q5] \\{x \\in \\mathbb{R} \\mid x < 1\\}\n", true);
    q4_claims_recall(&t2.claims, "[Q6] FALSE: counterexample n = 2\n\nIt REJECTED a certificate of this call.\n", true);
    for (int i = 1; i < Q4_QUAERENS_NOTE; i++) CHECK(!q4_quaerens_count(&t2, &note), "a reminder at call %d", i);
    CHECK(note.n == 0, "a note before the threshold: %s", note.s);
    CHECK(q4_quaerens_count(&t2, &note) && t2.quaerens_calls == Q4_QUAERENS_NOTE, "no reminder at the threshold");
    CHECK(note.s && strstr(note.s, "[q4: this task has made 12 calls to quaerens.")
          && strstr(note.s, "  [Q2] PROVED: \\forall n \\in \\mathbb{N}\\ (2^{n} \\ge n + 1)\n")
          && strstr(note.s, "  [Q5] SOLVED: \\{x \\in \\mathbb{R} \\mid x < 1\\}\n")
          && !strstr(note.s, "[Q1]") && !strstr(note.s, "[Q6]") && !strstr(note.s, "[Q3]")
          && strstr(note.s, "Not established: 1 NOT PROVED, 1 UNSUPPORTED.")
          && strstr(note.s, "split into smaller lemmas") && strstr(note.s, "write in another form")
          && strstr(note.s, "stop and answer now with what is established, naming each claim that is not"),
          "the reminder: %s", note.s ? note.s : "(none)");
    q4_buf_free(&note);
    for (int i = 1; i < Q4_QUAERENS_AGAIN; i++) CHECK(!q4_quaerens_count(&t2, &note), "a reminder %d calls after the first", i);
    CHECK(q4_quaerens_count(&t2, &note) && strstr(note.s, "made 16 calls"), "no reminder again after %d more calls", Q4_QUAERENS_AGAIN);
    q4_buf_free(&note);
    /* a new task: the count starts again, and its verdicts are none yet */
    q4_quaerens_begin(&t2);
    CHECK(t2.quaerens_calls == 0 && t2.quaerens_since == 6, "a new task: %d calls since %d", t2.quaerens_calls, t2.quaerens_since);
    for (int i = 1; i < Q4_QUAERENS_NOTE; i++) q4_quaerens_count(&t2, &note);
    CHECK(note.n == 0 && q4_quaerens_count(&t2, &note) && strstr(note.s, "Nothing is established yet.") && !strstr(note.s, "Not established"),
          "the reminder of a new task: %s", note.s ? note.s : "(none)");
    q4_buf_free(&note);
    q4_claims_clear(&t2.claims);
}

/* q4_result_establishes: a verdict line PROVED, SOLVED or FALSE at a line's
 * start; NOT PROVED, UNSUPPORTED, a verdict inside a sentence and no result
 * are nothing. */
static void test_result_establishes(void) {
    /* Un rifiuto o un esito relativo a un programma non consuma la
     * prima spiegazione matematica di questa richiesta. */
    q4_tools session = { 0 };
    q4_quaerens_begin(&session);
    q4_tool_result answer = { .text = "[Q1] UNSUPPORTED: syntax" };
    CHECK(q4_quaerens_observe(&session, "decide", &answer) && session.decide_explains, "unsupported keeps steps due");
    answer.text = "[Q2] NOT PROVED: undecided";
    CHECK(q4_quaerens_observe(&session, "explain", &answer) && session.decide_explains, "unknown keeps steps due");
    answer.text = "[Q3] PROVED by a program certificate";
    CHECK(!q4_quaerens_observe(&session, "notation", &answer) && session.quaerens_calls == 2, "ignore notation");
    CHECK(q4_quaerens_observe(&session, "program", &answer) && session.decide_explains, "program keeps steps due");
    answer.text = "[Q4] FALSE: checked";
    CHECK(q4_quaerens_observe(&session, NULL, &answer) && !session.decide_explains, "default decision refutes");
    q4_quaerens_begin(&session);
    answer.text = "[Q5] SOLVED by computation";
    CHECK(q4_quaerens_observe(&session, "EXPLAIN", &answer) && !session.decide_explains, "explicit explanation solves");
    CHECK(q4_result_establishes("[Q1] PROVED by computation; certificate checked\n"), "PROVED");
    CHECK(q4_result_establishes("2 statements, [Q1] to [Q2]: 1 proved\n[Q1] NOT PROVED: x\n[Q2] SOLVED by the sign table: x = 1\n"),
          "SOLVED, second line");
    CHECK(q4_result_establishes("[Q12] FALSE: counterexample n = 2; certificate checked"), "FALSE");
    CHECK(!q4_result_establishes("[Q1] NOT PROVED: no method\n[Q2] UNSUPPORTED: x\n"), "nothing established");
    CHECK(!q4_result_establishes("see [Q1] PROVED in the text"), "a verdict not at a line's start");
    CHECK(!q4_result_establishes(NULL), "no result");
    CHECK(!q4_result_establishes("[Q3] PROVED by a method\nIt REJECTED a certificate.\n"), "a rejected proof cannot trigger a follow-up");
    q4_claim claim = { .id = 4, .statement = "x=0", .verdict = "SOLVED: x = 0" };
    q4_claims records = { .last = 4, .v = &claim, .n = 1 };
    CHECK(q4_answer_ready(&records, 3), "new solution");
    CHECK(q4_followup_phase(&records, 3) == Q4_ADAPTER_ANSWER, "solution selects explanation");
    CHECK(!q4_answer_ready(&records, 4), "old solution");
    CHECK(!q4_answer_ready(&records, 2), "multiple results");
    claim.verdict = "FALSE: counterexample";
    CHECK(q4_answer_ready(&records, 3), "refuting run");
    claim.doubted = true;
    CHECK(!q4_answer_ready(&records, 3), "checker rejection");
    claim.doubted = false;
    claim.verdict = "UNSUPPORTED: [Q4] PROVED";
    CHECK(!q4_answer_ready(&records, 3), "unresolved claim with a quoted verdict");
    CHECK(q4_followup_phase(&records, 3) == Q4_ADAPTER_REPAIR, "unsupported record selects repair");
    CHECK(q4_followup_phase(&records, 4) == Q4_ADAPTER_OFF, "no retry for old records");
    CHECK(q4_followup_phase(&records, 2) == Q4_ADAPTER_OFF, "no retry on multiple records");
    claim.doubted = true;
    CHECK(q4_followup_phase(&records, 3) == Q4_ADAPTER_OFF, "checker doubt disables repair");
    claim.doubted = false;
    claim.verdict = "NOT PROVED: UNSUPPORTED in a quote";
    CHECK(q4_followup_phase(&records, 3) == Q4_ADAPTER_OFF, "no retry for inconclusive proofs");
    claim.verdict = "UNSUPPORTEDness";
    CHECK(q4_followup_phase(&records, 3) == Q4_ADAPTER_OFF, "unsupported must be a complete verdict");
    claim.verdict = "PROVED";
    claim.statement = NULL;
    CHECK(!q4_answer_ready(&records, 3), "citation without original statement");
}

/* q4_quaerens_latex on its own: each symbol becomes its command, a space
 * only where a letter, a digit or another symbol follows, what has no
 * command stays, and plain LaTeX is left as it is. */
static void test_quaerens_latex(void) {
    static const char *const cases[][2] = {
        { "\u2200 n \u2208 \u2115 (n \u2265 5 \u27f9 2^{n} > n^{2})", "\\forall n \\in \\mathbb{N} (n \\ge 5 \\implies 2^{n} > n^{2})" },
        { "\u2200n\u2208\u2115", "\\forall n\\in \\mathbb{N}" },
        { "x\u00b2\u22121 \u2260 0", "x^{2}-1 \\neq 0" },
        { "\u2211_{k=1}^{n} k", "\\sum_{k=1}^{n} k" },
        { "\u2200 x \u2208 \u211d (x > 0 \u2227 x \u2264 1 \u2228 \u00acx \u2208 \u2124)", "\\forall x \\in \\mathbb{R} (x > 0 \\land x \\le 1 \\lor \\lnot x \\in \\mathbb{Z})" },
        { "\\lim_{x \u2192 0} \\frac{\\sin x}{x}", "\\lim_{x \\to 0} \\frac{\\sin x}{x}" },
        { "\u2115\u2080", "\\mathbb{N}_{0}" },
    };
    for (size_t i = 0; i < sizeof cases / sizeof cases[0]; i++) {
        bool changed = false;
        char *s = q4_quaerens_latex(cases[i][0], &changed);
        CHECK(changed && strcmp(s, cases[i][1]) == 0, "'%s' became '%s', not '%s'", cases[i][0], s, cases[i][1]);
        free(s);
    }
    bool changed = true;
    char *s = q4_quaerens_latex("\\forall x \\in \\mathbb{R}\\ (x^{2} + 1 > 0)", &changed);
    CHECK(!changed && strcmp(s, "\\forall x \\in \\mathbb{R}\\ (x^{2} + 1 > 0)") == 0, "plain LaTeX changed: '%s'", s);
    free(s);
    s = q4_quaerens_latex("\u03b1 \u2248 1", &changed);
    CHECK(!changed && strcmp(s, "\u03b1 \u2248 1") == 0, "symbols without a command changed: '%s'", s);
    free(s);
}

/* Citations of Quaerens: the records /resume brings back from results (and
 * never from the model's text), the badge of each kind of verdict, the
 * citation syntax, citations taken out of the answer (whole or a byte at a
 * time) and the table of the task's verdicts after it. */
static void test_citations(void) {
    q4_claims cl = { 0 };
    q4_claims_recall(&cl, "[Q1] PROVED by truncated series; certificate checked\n"
                          "[Q2] PROVED by the sign table; without a certificate (no roots)\n"
                          "[Q3] NOT PROVED: the expansion shows no leading term\n\n"
                          "--- [Q3] \\lim_{x \\to 0^{+}} \\cos^2(\\ln x)\nPROOF\n", true);
    q4_claims_recall(&cl, "[Q4] PROVED by the fake; certificate checked\n\nIt REJECTED a certificate that Quaerens had accepted: ...\n", true);
    q4_claims_recall(&cl, "[Q5] SOLVED by the sign table, certificate checked: 0 < x < e^{-1}\n[Q6] TRUE AT x = 2\n"
                          "[Q7] FALSE: counterexample x = 0\n[Q8] UNSUPPORTED: no method\n"
                          "[Q9] PROVED: 5 verification conditions, 5 with a checked certificate\n"
                          "[Q10] PROVED: 3 verification conditions, 2 with a checked certificate\n", true);
    /* the model's text raises the numbers, and records nothing */
    q4_claims_recall(&cl, "as [Q14] PROVED shows\n[Q13] PROVED by me; certificate checked\n", false);
    CHECK(cl.n == 10 && cl.last == 14, "%d records, last %d", cl.n, cl.last);
    CHECK(!q4_claims_find(&cl, 13) && !q4_claims_find(&cl, 14), "the model's text was recorded");
    const q4_claim *c3 = q4_claims_find(&cl, 3);
    CHECK(c3 && c3->statement && strcmp(c3->statement, "\\lim_{x \\to 0^{+}} \\cos^2(\\ln x)") == 0, "Q3's statement from its header");
    CHECK(!q4_claims_find(&cl, 1)->statement, "a statement made up for Q1");
    /* a record stays as it was first made */
    q4_claims_recall(&cl, "[Q3] PROVED by a forgery; certificate checked\n", true);
    CHECK(strncmp(q4_claims_find(&cl, 3)->verdict, "NOT PROVED", 10) == 0, "Q3 was replaced: %s", q4_claims_find(&cl, 3)->verdict);

    /* the badges */
    static const struct { int id; q4_cite_kind kind; const char *text; } badges[] = {
        { 1, Q4_CITE_CERTIFIED, "Q1: PROVED, certificate checked" },
        { 2, Q4_CITE_ESTABLISHED, "Q2: PROVED, no certificate" },
        { 3, Q4_CITE_OPEN, "Q3: NOT PROVED" },
        { 4, Q4_CITE_OPEN, "Q4: PROVED, but checker rejected a certificate of its call" },
        { 5, Q4_CITE_CERTIFIED, "Q5: SOLVED, certificate checked" },
        { 6, Q4_CITE_ESTABLISHED, "Q6: TRUE AT x = 2" },
        { 7, Q4_CITE_ESTABLISHED, "Q7: FALSE, no certificate" },
        { 8, Q4_CITE_OPEN, "Q8: UNSUPPORTED" },
        { 9, Q4_CITE_CERTIFIED, "Q9: PROVED, certificate checked" },
        { 10, Q4_CITE_ESTABLISHED, "Q10: PROVED, no certificate" },
        { 13, Q4_CITE_UNKNOWN, "Q13: no statement has this number" },
    };
    for (size_t i = 0; i < sizeof badges / sizeof badges[0]; i++) {
        q4_buf b = { 0 };
        const q4_cite_kind k = q4_cite_badge(&cl, badges[i].id, &b);
        CHECK(k == badges[i].kind && b.s && strcmp(b.s, badges[i].text) == 0, "badge of Q%d: %d '%s'", badges[i].id, k, b.s);
        q4_buf_free(&b);
    }

    /* the syntax: [Q7], [Q7, Q9], [Q7;Q9]; a prefix may still become one */
    static const struct { const char *s; int len, n, ids[2]; } scans[] = {
        { "[Q7]", 4, 1, { 7 } }, { "[Q7, Q9] then", 8, 2, { 7, 9 } }, { "[Q7;Q9]", 7, 2, { 7, 9 } },
        { "[", -1, 0, { 0 } }, { "[Q", -1, 0, { 0 } }, { "[Q12", -1, 0, { 0 } }, { "[Q12, ", -1, 0, { 0 } },
        { "[Quaerens]", 0, 0, { 0 } }, { "[Q]", 0, 0, { 0 } }, { "[q7]", 0, 0, { 0 } }, { "[Q7 ]", 0, 0, { 0 } },
        { "[Q7,]", 0, 0, { 0 } }, { "x", 0, 0, { 0 } },
    };
    for (size_t i = 0; i < sizeof scans / sizeof scans[0]; i++) {
        int ids[8], n = 0;
        const int len = q4_cite_scan(scans[i].s, strlen(scans[i].s), ids, 8, &n);
        bool same = len == scans[i].len && (len <= 0 || n == scans[i].n);
        for (int k = 0; same && len > 0 && k < n; k++) same = ids[k] == scans[i].ids[k];
        CHECK(same, "scan '%s': %d, %d numbers", scans[i].s, len, n);
    }

    /* ranges: Q27-Q30 and Q27\u2013Q30 (en dash), the Q after the dash optional; a range counts
       its numbers against max, and a citation with more numbers than max is left as text */
    static const struct { const char *s; int len, n, first, last; } ranges[] = {
        { "[Q27\xe2\x80\x93Q30]", 11, 4, 27, 30 }, { "[Q27-Q30] e", 9, 4, 27, 30 }, { "[Q27\xe2\x80\x93" "30]", 10, 4, 27, 30 },
        { "[Q1, Q3-Q4]", 11, 3, 1, 4 }, { "[Q27\xe2", -1, 0, 0, 0 }, { "[Q27\xe2\x80", -1, 0, 0, 0 }, { "[Q27-", -1, 0, 0, 0 },
        { "[Q27-Q", -1, 0, 0, 0 }, { "[Q27-Q3", -1, 0, 0, 0 }, { "[Q30-Q27]", 0, 0, 0, 0 }, { "[Q7-Q7]", 0, 0, 0, 0 },
        { "[Q27\xe2\x80\x94Q30]", 0, 0, 0, 0 }, { "[Q7-]", 0, 0, 0, 0 }, { "[Q1-Q9]", 0, 0, 0, 0 },
    };
    for (size_t i = 0; i < sizeof ranges / sizeof ranges[0]; i++) {
        int ids[8], n = 0;
        const int len = q4_cite_scan(ranges[i].s, strlen(ranges[i].s), ids, 8, &n);
        bool same = len == ranges[i].len && (len <= 0 || (n == ranges[i].n && ids[0] == ranges[i].first && ids[n - 1] == ranges[i].last));
        CHECK(same, "range '%s': %d, %d numbers", ranges[i].s, len, n);
    }
    q4_claims run = { 0 };
    q4_claims_recall(&run, "come in [Q40-Q42]\n", false);
    CHECK(run.last == 42, "a range raises the numbers: %d", run.last);
    q4_claims_clear(&run);

    /* the answer as shown: a citation the model writes anyway is taken out, with the blank before it,
       whether the answer comes whole or a byte at a time (a fresh buffer each time, as on the screen) */
    const char *said = "Il limite non esiste [Q3]; vale 1 [Q1, Q2]. Somme [Q27\xe2\x80\x93Q30], [Quaerens] e [Q";
    const char *shown = "Il limite non esiste; vale 1. Somme, [Quaerens] e [Q";
    q4_cite_stream st = { 0 };
    q4_buf out = { 0 };
    q4_cite_strip(&st, said, strlen(said), &out);
    q4_cite_flush(&st, &out);
    CHECK(out.s && strcmp(out.s, shown) == 0, "shown whole: '%s'", out.s);
    q4_buf_free(&out);
    for (const char *p = said; *p; p++) {
        q4_buf o = { 0 };
        q4_cite_strip(&st, p, 1, &o);
        if (o.n > 0) q4_buf_put(&out, o.s, o.n);
        q4_buf_free(&o);
    }
    q4_cite_flush(&st, &out);
    CHECK(out.s && strcmp(out.s, shown) == 0, "shown a byte at a time: '%s'", out.s);
    q4_buf_free(&out);
    q4_cite_strip(&st, "a  b [x] c ", 11, &out);
    q4_cite_flush(&st, &out);
    CHECK(out.s && strcmp(out.s, "a  b [x] c ") == 0, "blanks and brackets kept: '%s'", out.s);
    q4_buf_free(&out);

    /* the table: every statement the task decided, in order */
    q4_claims_table(&cl, 7, NULL, &out);
    CHECK(out.s && strcmp(out.s, "Quaerens's verdicts in this task, from q4's record:\n"
                                 "  [Q8: UNSUPPORTED] (statement from before /resume)\n"
                                 "      UNSUPPORTED: no method\n"
                                 "  [Q9: PROVED, certificate checked] (statement from before /resume)\n"
                                 "      PROVED: 5 verification conditions, 5 with a checked certificate\n"
                                 "  [Q10: PROVED, no certificate] (statement from before /resume)\n"
                                 "      PROVED: 3 verification conditions, 2 with a checked certificate\n") == 0, "table: '%s'", out.s);
    q4_buf_free(&out);
    q4_claims_table(&cl, 2, NULL, &out);
    CHECK(out.s && strstr(out.s, "  [Q3: NOT PROVED] \\lim_{x \\to 0^{+}} \\cos^2(\\ln x)\n"
                                 "      NOT PROVED: the expansion shows no leading term\n"), "a row with its statement: '%s'", out.s);
    q4_buf_free(&out);
    q4_claims_table(&cl, cl.last, NULL, &out);
    CHECK(!out.s, "a table for a task that decided nothing: '%s'", out.s);
    q4_claims_clear(&cl);
    CHECK(cl.n == 0 && cl.last == 0 && !cl.v, "cleared");
}

/* ask's answer, chosen by the test: the option index, or -1, -2 (with the
 * typed text) or -3; the question and the options seen are kept. */
static int ask_answer;
static char ask_seen[1024];
static int fake_ask(void *user, const char *question, const char *const *labels, const char *const *notes, int n, char *typed,
                    size_t typed_size) {
    (void) user;
    int o = snprintf(ask_seen, sizeof ask_seen, "%s|%d", question, n);
    for (int i = 0; i < n && o > 0 && (size_t) o < sizeof ask_seen; i++)
        o += snprintf(ask_seen + o, sizeof ask_seen - (size_t) o, "|%s=%s", labels[i], notes[i] ? notes[i] : "-");
    if (ask_answer == -2) snprintf(typed, typed_size, "a darker one, with green");
    return ask_answer;
}

/* An image as the projector would give it, without one: 4 x 3 tokens. */
static bool fake_image(void *user, const char *path, q4_image *out, char *err, size_t err_size) {
    (void) user;
    (void) path;
    (void) err;
    (void) err_size;
    *out = (q4_image) { .nx = 4, .ny = 3, .n_embd = 1, .embd = calloc(12, sizeof(float)) };
    return out->embd != NULL;
}

static int lines_of(const char *s) {
    int n = 0;
    for (; *s; s++) n += *s == '\n';
    return n;
}

/* The design engine without a browser: its parsers, the source rules on
 * pages with known faults, the plan, ask, and the gates of
 * critique and deliver (the layout probe needs Chrome: tools/design_probe). */
static void test_design(void) {
    /* base64, which carries the screenshots */
    unsigned char out[64];
    size_t n = q4_base64_decode("aGVs\nbG8=", 9, out);
    CHECK(n == 5 && memcmp(out, "hello", 5) == 0, "base64: %zu", n);
    n = q4_base64_decode("iVBORw0KGgo=", 12, out);
    CHECK(n == 8 && memcmp(out, "\x89PNG\r\n\x1a\n", 8) == 0, "base64 of a PNG signature: %zu", n);
    CHECK(q4_base64_decode("aGV*bG8=", 8, out) == (size_t) -1, "base64 took a bad byte");

    /* the options of ask */
    char label[128], note[160];
    CHECK(q4_ask_option("- **Editorial** \xe2\x80\x94 a quiet reading layout", label, sizeof label, note, sizeof note) &&
          strcmp(label, "Editorial") == 0 && strcmp(note, "a quiet reading layout") == 0, "option '%s' / '%s'", label, note);
    CHECK(q4_ask_option("2) Bold - big type, few words", label, sizeof label, note, sizeof note) && strcmp(label, "Bold") == 0 &&
          strcmp(note, "big type, few words") == 0, "numbered option '%s' / '%s'", label, note);
    CHECK(q4_ask_option("Dark-mode first", label, sizeof label, note, sizeof note) && strcmp(label, "Dark-mode first") == 0 &&
          note[0] == '\0', "a hyphen inside a word cut the label: '%s' / '%s'", label, note);
    CHECK(!q4_ask_option("  - ", label, sizeof label, note, sizeof note), "an empty option");

    /* the plan */
    char err[200];
    int open = -1;
    char *plan = q4_todo_parse("- [x] Brief\n\n* [>] Sections\n3. [ ] Check\nDeliver\n", &open, err, sizeof err);
    CHECK(plan && strcmp(plan, "[x] Brief\n[>] Sections\n[ ] Check\n[ ] Deliver\n") == 0 && open == 3, "plan '%s', %d open",
          plan ? plan : err, open);
    free(plan);
    char many[2048] = "";
    for (int i = 0; i < Q4_TODO_MAX + 1; i++) snprintf(many + strlen(many), sizeof many - strlen(many), "item %d\n", i);
    CHECK(!q4_todo_parse(many, &open, err, sizeof err) && strstr(err, "more than"), "a plan of 21 items");
    CHECK(!q4_todo_parse("\n  \n", &open, err, sizeof err), "an empty plan");
    /* a plan written as JSON: strings, objects (their string values), and a box line that only looks like an array */
    plan = q4_todo_parse("[{\"x\": \"[>] Write it\", \"note\": \"now\"}, {\"x\": \"[ ] Run it\", \"note\": \"\"}, \"[x] Plan\"]",
                         &open, err, sizeof err);
    CHECK(plan && strcmp(plan, "[>] Write it - now\n[ ] Run it\n[x] Plan\n") == 0 && open == 2, "a JSON plan '%s'", plan ? plan : err);
    free(plan);
    plan = q4_todo_parse("[{\"content\": \"Write it\", \"status\": \"completed\", \"check\": \"ran it\"}, "
                         "{\"content\": \"Test it\", \"status\": \"in_progress\"}, {\"status\": \"pending\", \"task\": \"Ship it\"}]",
                         &open, err, sizeof err);
    CHECK(plan && strcmp(plan, "[x] Write it - ran it\n[>] Test it\n[ ] Ship it\n") == 0 && open == 2, "a plan with statuses '%s'",
          plan ? plan : err);
    free(plan);
    plan = q4_todo_parse("[\"[x] Write it\"]\n[\"[ ] Run it\"],\n\"[>] Check it\",", &open, err, sizeof err);
    CHECK(plan && strcmp(plan, "[x] Write it\n[ ] Run it\n[>] Check it\n") == 0 && open == 2, "JSON strings by line '%s'", plan ? plan : err);
    free(plan);
    plan = q4_todo_parse("[ ] Run it\n[x] Write it", &open, err, sizeof err);
    CHECK(plan && strcmp(plan, "[ ] Run it\n[x] Write it\n") == 0 && open == 1, "boxes taken for JSON '%s'", plan ? plan : err);
    free(plan);

    double c = q4_design_composite(9, 8, 8, 8);
    CHECK(c > 8.39 && c < 8.41, "composite %.3f", c);

    /* the source rules: a page with a fault of each kind */
    char sub[PATH_MAX];
    snprintf(sub, sizeof sub, "%s/site", dir);
    mkdir(sub, 0755);
    put_file("site/logo.png", "png");
    put_file("site/bad.html",
             "<html><head>\n<style>\n"
             ".hero { background: linear-gradient(90deg, #6366f1, #a855f7); }\n"
             ".band { background: linear-gradient(#2563eb, #06b6d4); min-height: 100vh; }\n"
             ".note-card { border-left: 4px solid #4f46e5; border-radius: 12px; }\n"
             ".glow-blob { animation: spin 2s; }\n@keyframes spin { to { transform: rotate(1turn); } }\n"
             "</style></head>\n<body>\n"
             "<div class=\"wrap\">\n<h1>\xf0\x9f\x9a\x80 Lorem ipsum, 10x faster</h1>\n"
             "<img src=\"logo.png\">\n<img src=\"logo.png\" alt=\"\">\n<img src=\"logo.png\" alt=\"photo\">\n"
             "<img src=\"missing.png\" alt=\"A chart of the year\">\n<a href=\"/etc/hosts\">hosts</a>\n"
             "<form><input name=q><button>Go</button></form>\n<p>TODO: Name to confirm</p>\n"
             "<section></div>\n</body></html>\n");
    q4_buf rep = { 0 };
    int p1 = -1;
    char path[PATH_MAX];
    snprintf(path, sizeof path, "%s/site/bad.html", tools.root);
    const int p0 = q4_design_lint(&tools, path, &rep, &p1);
    static const char *const want[] = {
        "P0 the page needs <meta name=\"viewport\"", "P0 the page needs a <title>", "P0 the page needs a <main>",
        "P0 placeholder copy is left: \"lorem ipsum\"", "P0 a TODO or FIXME", "P0 src missing.png: the file is missing",
        "P0 href /etc/hosts is a root-relative path", "P0 1 image has no alt attribute", "P0 1 meaningful image has an empty alt",
        "P0 </div> on line", "P0 1 pictographic emoji", "P0 a purple or indigo gradient", "P0 a blue-to-cyan trust gradient",
        "P0 Tailwind's default indigo or purple (#6366f1)", "P0 a rounded card or panel with a left accent border",
        "P0 a marketing figure nobody gave", "P0 a template placeholder is left",
        "P1 1 image has an alt that says nothing", "P1 motion without a prefers-reduced-motion", "P1 the controls need a visible :focus-visible",
        "P1 the page takes input or shows data, and its source shows no empty, error, populated, edge state",
        "P1 100vh", "P2 decorative blob", NULL };
    for (int i = 0; want[i]; i++) CHECK(rep.s && strstr(rep.s, want[i]), "the lint missed '%s':\n%s", want[i], rep.s ? rep.s : "");
    CHECK(p0 == 17 && p1 == 5, "%d P0, %d P1:\n%s", p0, p1, rep.s ? rep.s : "");
    q4_buf_free(&rep);

    /* a clean page, its CSS in a linked file whose url() is checked, the palette's hexes in :root */
    put_file("site/style.css", ":root { --accent: #4f46e5; }\nbody { font: 18px/1.5 Georgia, serif; }\n"
                               "button:focus-visible { outline: 2px solid var(--accent); }\n"
                               "@font-face { font-family: X; src: url(\"fonts/x.woff2\"); }\n");
    put_file("site/good.html",
             "<!doctype html>\n<html lang=\"en\"><head><meta charset=\"utf-8\">\n"
             "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n<title>Field notes</title>\n"
             "<link rel=\"stylesheet\" href=\"style.css?v=2\"></head>\n<body><main>\n<!-- a <div> in a comment -->\n"
             "<h1>Field notes</h1><img src=\"logo.png\" alt=\"The notebook's cover, in green cloth\">\n"
             "<img src=\"logo.png\" alt=\"\" aria-hidden=\"true\"><p>Three walks, written down.</p>\n"
             "<button type=\"button\">Read the first</button>\n<script>const s = '<div>';</script>\n</main></body></html>\n");
    snprintf(path, sizeof path, "%s/site/good.html", tools.root);
    CHECK(q4_design_lint(&tools, path, &rep, &p1) == 1 && rep.s && strstr(rep.s, "P0 url() fonts/x.woff2: the file is missing"),
          "the missing font of the linked CSS:\n%s", rep.s ? rep.s : "");
    q4_buf_free(&rep);
    snprintf(sub, sizeof sub, "%s/site/fonts", dir);
    mkdir(sub, 0755);
    put_file("site/fonts/x.woff2", "font");
    CHECK(q4_design_lint(&tools, path, &rep, &p1) == 0 && p1 == 0 && !rep.s, "the clean page:\n%s", rep.s ? rep.s : "");
    q4_buf_free(&rep);
    /* the linked CSS is linted as the page's own */
    const uint64_t h1 = q4_design_hash(&tools, path);
    put_file("site/style.css", ":root { --accent: #4f46e5; }\nbutton:focus-visible { outline: 2px solid; }\n"
                               ".hero { background: linear-gradient(violet, white); }\n");
    CHECK(q4_design_lint(&tools, path, &rep, &p1) == 1 && rep.s && strstr(rep.s, "purple or indigo gradient"),
          "the linked CSS was not linted:\n%s", rep.s ? rep.s : "");
    q4_buf_free(&rep);
    CHECK(h1 && q4_design_hash(&tools, path) != h1, "the hash does not cover the linked CSS");
    put_file("site/notes.txt", "x");
    snprintf(path, sizeof path, "%s/site/notes.txt", tools.root);
    CHECK(q4_design_lint(&tools, path, &rep, NULL) == 1 && strstr(rep.s, "not an HTML file"), "a text file was linted");
    q4_buf_free(&rep);

    /* I controlli delle pagine restano disponibili anche senza il catalogo locale. */
    char *schema = q4_tools_schema(true, true, false, true, true, NULL);
    CHECK(lines_of(schema) == 16, "%d schema lines with every design tool", lines_of(schema));
    for (const char *p = schema; *p;) {
        const char *e = q4_json_skip(p);
        CHECK(e && *e == '\n' && q4_json_get(p, "function"), "schema line is not an object: %.60s", p);
        if (!e) break;
        p = e + 1;
    }
    CHECK(strstr(schema, "\"name\": \"ask\"") && strstr(schema, "\"name\": \"see_page\"") && strstr(schema, "\"name\": \"deliver\""),
          "the design schema");
    free(schema);
    schema = q4_tools_schema(true, false, false, false, true, NULL);
    CHECK(strstr(schema, "\"name\": \"design_check\"") && !strstr(schema, "see_page") && !strstr(schema, "\"name\": \"ask\""),
          "without vision and a terminal");
    free(schema);
    schema = q4_tools_schema(false, false, false, true, true, NULL);
    CHECK(!strstr(schema, "design_check"), "the design tools without the browser");
    free(schema);
    tools.ask = fake_ask;
    bool has = false;
    char *sys = q4_agent_system_prompt(&tools, true, &has);
    CHECK(strstr(sys, "# Visual work (mandatory)\n") && strstr(sys, "ask with ask, at most three questions") &&
          strstr(sys, "instead: they pick from a menu") && strstr(sys, "never write a page past it") && !strstr(sys, "see_page") &&
          !strstr(sys, "Any other output with a visual form"), "the design rules: %s", sys);
    free(sys);
    tools.ask = NULL;
    sys = q4_agent_system_prompt(&tools, true, &has);
    CHECK(strstr(sys, "decide from the request itself, nobody can be asked now") && !strstr(sys, "ask with ask"),
          "the brief without a terminal: %s", sys);
    free(sys);
    tools.ask = fake_ask;
    sys = q4_agent_system_prompt(&tools, false, &has);
    CHECK(!strstr(sys, "# Visual work"), "the design rules without the browser");
    free(sys);

    q4_tool_call call = { .name = "see_page", .n_args = 2, .arg_name = { "page", "width" }, .arg_val = { "site/good.html", "390" } };
    char what[128];
    q4_tool_describe(&call, what, sizeof what);
    CHECK(strcmp(what, "site/good.html @390") == 0, "described '%s'", what);

    /* ask */
    ask_answer = 1;
    q4_tool_result r = run("ask", "question", "Which direction?", "options",
                           "- Editorial - quiet, serif\n- **Bold** \xe2\x80\x94 big type\n\n- Plain\n", NULL);
    CHECK(!r.failed && strcmp(r.text, "The user chose: Bold (big type)") == 0, "ask: %s", r.text);
    CHECK(strcmp(ask_seen, "Which direction?|3|Editorial=quiet, serif|Bold=big type|Plain=-") == 0, "asked: %s", ask_seen);
    q4_tool_result_free(&r);
    ask_answer = -2;
    r = run("ask", "question", "Q?", "options", "A\nB", NULL);
    CHECK(!r.failed && strstr(r.text, "own words: a darker one, with green"), "typed: %s", r.text);
    q4_tool_result_free(&r);
    ask_answer = -1;
    r = run("ask", "question", "Q?", "options", "A\nB", NULL);
    CHECK(!r.failed && strstr(r.text, "left this choice to you"), "left: %s", r.text);
    q4_tool_result_free(&r);
    ask_answer = -3;
    r = run("ask", "question", "Q?", "options", "A\nB", NULL);
    CHECK(r.failed && strstr(r.text, "interrupted"), "interrupted: %s", r.text);
    q4_tool_result_free(&r);
    r = run("ask", "question", "Q?", "options", "A", NULL);
    CHECK(r.failed && strstr(r.text, "at least 2"), "one option: %s", r.text);
    q4_tool_result_free(&r);
    r = run("ask", "question", "Q?", "options", "1\n2\n3\n4\n5\n6\n7\n8", NULL);
    CHECK(r.failed && strstr(r.text, "at most 7"), "eight options: %s", r.text);
    q4_tool_result_free(&r);
    tools.ask = NULL;
    r = run("ask", "question", "Q?", "options", "A\nB", NULL);
    CHECK(!r.failed && strstr(r.text, "Nobody can answer now"), "no terminal: %s", r.text);
    q4_tool_result_free(&r);

    /* the gates: no browser here, so the record of a check is written by hand */
    r = run("todo", "items", "[x] Brief\n[>] Page\n[ ] Check", NULL);
    CHECK(!r.failed && strstr(r.text, "(1 of 3 done)"), "todo: %s", r.text);
    q4_tool_result_free(&r);
    r = run("deliver", "path", "site/good.html", NULL);
    CHECK(r.failed && strstr(r.text, "2 items not done:\n  [>] Page\n  [ ] Check."), "deliver with the plan open: %s", r.text);
    q4_tool_result_free(&r);
    r = run("design_check", "path", "site/good.html", NULL);
    CHECK(r.failed && strstr(r.text, "needs the browser"), "design_check without a browser: %s", r.text);
    q4_tool_result_free(&r);
    r = run("design_check", "path", "site/notes.txt", NULL);
    CHECK(r.failed && strstr(r.text, "not an HTML file"), "design_check on a text file: %s", r.text);
    q4_tool_result_free(&r);
    const char *const scores[] = { "critic", "9", "brand", "8,5", "a11y", "9/10", "copy", "9" };
    r = run("critique", "path", "site/good.html", scores[0], scores[1], scores[2], scores[3], scores[4], scores[5], scores[6], scores[7],
            "decision", "ship", NULL);
    CHECK(r.failed && strstr(r.text, "run design_check on it first"), "critique before a check: %s", r.text);
    q4_tool_result_free(&r);
    snprintf(path, sizeof path, "%s/site/good.html", tools.root);
    tools.design.page[0] = (q4_design_page) { .checked = q4_design_hash(&tools, path) };
    snprintf(tools.design.page[0].path, sizeof tools.design.page[0].path, "%s", path);
    r = run("critique", "path", "site/good.html", "critic", "eleven", "brand", "9", "a11y", "9", "copy", "9", "decision", "ship", NULL);
    CHECK(r.failed && strstr(r.text, "critic must be a score"), "a score in words: %s", r.text);
    q4_tool_result_free(&r);
    r = run("critique", "path", "site/good.html", "critic", "9", "brand", "9", "a11y", "9", "copy", "9", "decision", "ship",
            "must_fix", "- the footer is cramped at 390", NULL);
    CHECK(!r.failed && strstr(r.text, "NOT PASSED: 1 item must be fixed;"), "critique with something to fix: %s", r.text);
    q4_tool_result_free(&r);
    r = run("critique", "path", "site/good.html", "critic", "9", "brand", "8,5", "a11y", "9/10", "copy", "9", "decision", "ship",
            "must_fix", "None.", NULL);
    CHECK(!r.failed && strstr(r.text, "Composite 8.90") && strstr(r.text, "PASSED: deliver"), "critique: %s", r.text);
    CHECK(tools.design.page[0].passed == tools.design.page[0].checked, "the pass was not recorded");
    q4_tool_result_free(&r);
    /* with eyes, the page must have been seen at both widths */
    tools.load_image = fake_image;
    r = run("critique", "path", "site/good.html", "critic", "9", "brand", "9", "a11y", "9", "copy", "9", "decision", "ship", NULL);
    CHECK(r.failed && strstr(r.text, "see_page at width 1280 and at 390"), "critique unseen: %s", r.text);
    q4_tool_result_free(&r);
    tools.load_image = NULL;
    /* an edit after the check: the record no longer holds */
    put_file("site/good.html", get_file("site/good.html"));
    put_file("site/style.css", ":root { --accent: #4f46e5; }\nbutton:focus-visible { outline: 3px solid; }\n");
    r = run("critique", "path", "site/good.html", "critic", "9", "brand", "9", "a11y", "9", "copy", "9", "decision", "ship", NULL);
    CHECK(r.failed && strstr(r.text, "has changed since design_check passed"), "critique after an edit: %s", r.text);
    q4_tool_result_free(&r);
    r = run("todo", "items", "[x] Brief\n[x] Page\n[x] Check", NULL);
    CHECK(!r.failed && strstr(r.text, "Every item is done."), "todo done: %s", r.text);
    q4_tool_result_free(&r);
    r = run("deliver", "path", "site/good.html", NULL);
    CHECK(r.failed && strstr(r.text, "deliver needs the browser"), "deliver without a browser: %s", r.text);
    q4_tool_result_free(&r);
    q4_design_end(&tools.design);
    CHECK(!tools.design.todo && !tools.design.page[0].path[0], "q4_design_end left a record");
}

/* q4_local_url: the pages served on this machine that the design tools
 * take (localhost, 127.0.0.1, [::1], any port and path, http or https),
 * and the addresses they refuse (another host, a user part, a host that
 * only begins like a local one, a port out of range, another scheme); then
 * the design tools on such addresses without a browser. */
static void test_local_url(void) {
    static const char *const local[][2] = {
        { "http://localhost", "http://localhost" },
        { "  http://localhost:5173/  ", "http://localhost:5173/" },
        { "http://127.0.0.1:8080/app/index.html?x=1#top", "http://127.0.0.1:8080/app/index.html?x=1#top" },
        { "http://[::1]:3000/", "http://[::1]:3000/" },
        { "HTTP://LOCALHOST:80/Page", "HTTP://LOCALHOST:80/Page" },
        { "https://localhost:8443/", "https://localhost:8443/" },
    };
    static const char *const remote[] = {
        "https://example.com/", "http://localhost.example.com/", "http://localhost@example.com/", "http://user@localhost/",
        "http://127.0.0.2/", "http://localhost:99999/", "http://localhost:0/", "http://localhost:/", "http://localhost:80a/",
        "http://example.com/localhost", "ftp://localhost/", "file:///tmp/x.html", "localhost:5173", "http://[::2]:80/",
    };
    char out[PATH_MAX], err[512];
    for (size_t i = 0; i < sizeof local / sizeof local[0]; i++)
        CHECK(q4_local_url(local[i][0], out, sizeof out, err, sizeof err) && strcmp(out, local[i][1]) == 0, "'%s' refused or read as '%s': %s",
              local[i][0], out, err);
    for (size_t i = 0; i < sizeof remote / sizeof remote[0]; i++) {
        err[0] = '\0';
        CHECK(!q4_local_url(remote[i], out, sizeof out, err, sizeof err) && err[0], "'%s' taken for a local page", remote[i]);
    }
    CHECK(!q4_local_url("https://example.com/", out, sizeof out, err, sizeof err) && strstr(err, "they are not a web checker"),
          "the refusal says what the tools are for: %s", err);
    CHECK(!q4_local_url("http://localhost:8080/x", out, 10, err, sizeof err) && strstr(err, "longer"), "a cut address");

    /* the tools: another host refused first, a local page asks for the browser */
    q4_tool_result r = run("design_check", "path", "https://example.com/", NULL);
    CHECK(r.failed && strstr(r.text, "not a web checker"), "design_check on a remote page: %s", r.text);
    q4_tool_result_free(&r);
    r = run("design_check", "path", "http://localhost:5173/", NULL);
    CHECK(r.failed && strstr(r.text, "needs the browser"), "design_check on a served page without a browser: %s", r.text);
    q4_tool_result_free(&r);
    r = run("critique", "path", "http://127.0.0.1:8000/", "critic", "9", "brand", "9", "a11y", "9", "copy", "9", "decision", "ship", NULL);
    CHECK(r.failed && strstr(r.text, "needs the browser"), "critique of a served page without a browser: %s", r.text);
    q4_tool_result_free(&r);
    r = run("critique", "path", "http://example.org/", "critic", "9", "brand", "9", "a11y", "9", "copy", "9", "decision", "ship", NULL);
    CHECK(r.failed && strstr(r.text, "not a web checker"), "critique of a remote page: %s", r.text);
    q4_tool_result_free(&r);
    r = run("deliver", "path", "http://localhost.example.com/", NULL);
    CHECK(r.failed && strstr(r.text, "not a web checker"), "deliver of a remote page: %s", r.text);
    q4_tool_result_free(&r);
}

/* A file of the test's directory with its time set: seconds before now. */
static void age_file(const char *name, int seconds) {
    char p[PATH_MAX];
    snprintf(p, sizeof p, "%s/%s", dir, name);
    struct timeval tv[2] = { { .tv_sec = time(NULL) - seconds }, { .tv_sec = time(NULL) - seconds } };
    utimes(p, tv);
}

/* Skills: the three places and their order, the front matter, the index
 * and the tool, the types of visual output they add, the probe of what
 * they use; q4's own skills; and no program named in the rules. */
static void test_skills(void) {
    char p[PATH_MAX], home[PATH_MAX], bin[PATH_MAX];
    const char *old_home = getenv("HOME"), *old_path = getenv("PATH");
    char *saved_home = old_home ? strdup(old_home) : NULL, *saved_path = old_path ? strdup(old_path) : NULL;
    snprintf(p, sizeof p, "%s/builtin", dir);
    mkdir(p, 0755);
    snprintf(home, sizeof home, "%s/home", dir);
    mkdir(home, 0755);
    snprintf(p, sizeof p, "%s/home/.q4", dir);
    mkdir(p, 0755);
    snprintf(p, sizeof p, "%s/home/.q4/skills", dir);
    mkdir(p, 0755);
    snprintf(p, sizeof p, "%s/.q4", dir);
    mkdir(p, 0755);
    snprintf(p, sizeof p, "%s/.q4/skills", dir);
    mkdir(p, 0755);
    snprintf(bin, sizeof bin, "%s/bin", dir);
    mkdir(bin, 0755);
    put_file("builtin/alpha.md", "---\nname: alpha\ndescription: the built-in alpha\nrequires: q4replacedcmd\n"
                                 "visual: .q4replaced\n---\n# Alpha\nbody of alpha\n");
    put_file("builtin/beta.md", "# Beta without front matter\n");
    put_file("builtin/notes.txt", "not a skill\n");
    put_file("builtin/Bad Name!.md", "---\ndescription: a name that is no name\n---\n");
    put_file("home/.q4/skills/alpha.md", "---\nname: alpha\ndescription: the user's alpha\nrequires: q4fakecmd, q4missingcmd\n"
                                         "apps: Q4 No Such App\nvisual: .q4mdl, Q4X\n---\nthe user's body\n");
    put_file(".q4/skills/gamma.md", "---\nname: gamma\ndescription: the project's gamma\n---\ngamma body\n");
    put_file("bin/q4fakecmd", "#!/bin/sh\n");
    snprintf(p, sizeof p, "%s/bin/q4fakecmd", dir);
    chmod(p, 0755);
    setenv("HOME", home, 1);
    setenv("PATH", bin, 1);

    q4_tools t2 = tools;
    t2.skill = NULL;
    t2.n_skills = 0;
    snprintf(t2.skills_dir, sizeof t2.skills_dir, "%s/builtin", dir);
    CHECK(q4_skills_load(&t2) == 3, "%d skills", t2.n_skills);
    q4_buf idx = { 0 };
    q4_skills_index(&t2, &idx);
    CHECK(idx.s && strcmp(idx.s, "- alpha: the user's alpha\n- beta: (no description)\n- gamma: the project's gamma\n") == 0,
          "the index: %s", idx.s ? idx.s : "(none)");
    q4_buf_free(&idx);
    CHECK(q4_visual_file(&t2, "/x/model.q4mdl") && q4_visual_file(&t2, "/x/MODEL.Q4X") && q4_visual_file(&t2, "/x/a.png") &&
          q4_visual_file(&t2, "/x/scene.glb") && q4_visual_file(&t2, "/x/doc.pdf") && !q4_visual_file(&t2, "/x/notes.txt") &&
          !q4_visual_file(&t2, "/x/q4mdl") && !q4_visual_file(&t2, "/x/a.q4replaced"), "the types of visual output: '%s'", t2.visual_ext);
    q4_buf note = { 0 };
    q4_machine_note(&t2, &note);
    CHECK(note.s && strcmp(note.s, "- Programs the skills use: found q4fakecmd; not found: q4missingcmd, Q4 No Such App (an application).\n") == 0,
          "the probe: %s", note.s ? note.s : "(none)");
    q4_buf_free(&note);

    /* the tool, through the table: the guide without its front matter, the index, an unknown name */
    q4_tools keep = tools;
    tools = t2;
    q4_tool_result r = run("skill", "name", "alpha", NULL);
    CHECK(!r.failed && strcmp(r.text, "the user's body") == 0, "skill alpha: %s", r.text);
    q4_tool_result_free(&r);
    r = run("skill", "name", "gamma", NULL);
    CHECK(!r.failed && strcmp(r.text, "gamma body") == 0, "skill gamma: %s", r.text);
    q4_tool_result_free(&r);
    r = run("skill", NULL);
    CHECK(!r.failed && strstr(r.text, "- beta: (no description)"), "skill without a name: %s", r.text);
    q4_tool_result_free(&r);
    r = run("skill", "name", "../alpha", NULL);
    CHECK(r.failed && strstr(r.text, "no skill named"), "a name that climbs: %s", r.text);
    q4_tool_result_free(&r);
    char *schema = q4_tools_schema(false, false, false, false, false, &tools);
    CHECK(strstr(schema, "\"name\": \"skill\"") && strstr(schema, "\"name\": \"todo\""), "skill and todo in the schema");
    free(schema);
    bool has = false;
    char *sys = q4_agent_system_prompt(&tools, false, &has);
    CHECK(strstr(sys, "# Skills\n") && strstr(sys, "- gamma: the project's gamma\n") &&
          strstr(sys, "- Programs the skills use: found q4fakecmd;"), "the skills in the system prompt");
    free(sys);
    tools = keep;
    q4_skills_free(&t2);
    schema = q4_tools_schema(false, false, false, false, false, &t2);
    CHECK(!strstr(schema, "\"name\": \"skill\""), "skill offered without skills");
    free(schema);

    /* q4's own skills, found beside the test (build/../skills), each with a name and a description */
    if (saved_home) setenv("HOME", saved_home, 1);
    if (saved_path) setenv("PATH", saved_path, 1);
    unsetenv("Q4_SKILLS_DIR");
    t2 = tools;
    t2.skill = NULL;
    t2.n_skills = 0;
    snprintf(t2.root, sizeof t2.root, "%s/builtin", dir);   /* a root without .q4/skills */
    if (q4_skills_find(t2.skills_dir)) {
        snprintf(p, sizeof p, "%s/builtin", dir);
        setenv("HOME", p, 1);                               /* no user skills either */
        const int n = q4_skills_load(&t2);
        static const char *const names[] = { "blender", "blockbench", "design", "formal-reasoning", "graphics", "software", "testing" };
        CHECK(n == (int) (sizeof names / sizeof names[0]), "%d skills of q4's own", n);
        for (int i = 0; i < n && i < (int) (sizeof names / sizeof names[0]); i++)
            CHECK(strcmp(t2.skill[i].name, names[i]) == 0 && strcmp(t2.skill[i].desc, "(no description)") != 0, "skill %d: %s", i,
                  t2.skill[i].name);
        CHECK(q4_visual_file(&t2, "/x/crate.blend") && q4_visual_file(&t2, "/x/crate.bbmodel"), "the skills' visual types: %s",
              t2.visual_ext);
        /* The rules name no program (the owner's rule): the prompt with every part on, the skills' index and the
         * environment taken out, mentions none of the programs the skills know. */
        t2.load_image = fake_image;
        t2.ask = fake_ask;
        snprintf(t2.quaerens, sizeof t2.quaerens, "/bin/true");
        sys = q4_agent_system_prompt(&t2, true, &has);
        char *skills = strstr(sys, "# Skills\n"), *visual = strstr(sys, "\n# Visual work"), *env = strstr(sys, "# Environment\n");
        CHECK(skills && visual && env && skills < visual && visual < env, "the parts of the prompt");
        if (skills && visual && env) {
            q4_buf rules = { 0 };
            q4_buf_put(&rules, sys, (size_t) (skills - sys));
            q4_buf_put(&rules, visual, (size_t) (env - visual));
            static const char *const programs[] = { "blender", "Blender", "Blockbench", "blockbench", "Pillow", "PIL", "magick",
                                                   "ImageMagick", "ffmpeg", "Unity", "unity", "xcrun", "node ", "Chrome", "numpy" };
            for (size_t i = 0; i < sizeof programs / sizeof programs[0]; i++)
                CHECK(!strstr(rules.s, programs[i]), "the rules name a program: %s", programs[i]);
            CHECK(strstr(rules.s, "the one the user names, never another in its place") && strstr(rules.s, "by default code that generates it")
                  && strstr(rules.s, "it is always judged: render or capture it to an image, look at it with view_image, and critique it")
                  && strstr(rules.s, "goes through the design pipeline") && strstr(rules.s, "never write a page past it")
                  && strstr(rules.s, "The files you deliver do not mention the tools that helped make them")
                  && strstr(rules.s, "Install nothing on the machine") && strstr(rules.s, "even when the task seems to need it")
                  && strstr(rules.s, "stop that part and tell the user, who decides whether to install it or to use another"),
                  "the rules of visual work");
            q4_buf_free(&rules);
        }
        free(sys);
        q4_skills_free(&t2);
    } else {
        fprintf(stderr, "test_agent: q4's skills/ not found beside the test, not checked\n");
    }
    if (saved_home) setenv("HOME", saved_home, 1);
    if (saved_path) setenv("PATH", saved_path, 1);
    free(saved_home);
    free(saved_path);
    snprintf(p, sizeof p, "rm -rf '%s/.q4' '%s/home' '%s/builtin' '%s/bin'", dir, dir, dir, dir);
    if (system(p) != 0) fprintf(stderr, "could not clean the skills' files\n");
}

/* Visual output: what the task made of a visual type and has not judged,
 * view_image recording what it showed, and critique on things that are not
 * pages: an image judged as it is, a model judged on its render (looked at,
 * newer than the model), a pass undone by a change, the pages' steps. */
static void test_visual(void) {
    char p[PATH_MAX], saved_root[PATH_MAX];
    snprintf(p, sizeof p, "%s/vis", dir);                   /* a root of its own: the other tests' files are new too */
    mkdir(p, 0755);
    snprintf(saved_root, sizeof saved_root, "%s", tools.root);
    if (!realpath(p, tools.root)) snprintf(tools.root, sizeof tools.root, "%s", p);    /* the root is always a real path */
    snprintf(p, sizeof p, "%s/vis/art", dir);
    mkdir(p, 0755);
    snprintf(p, sizeof p, "%s/vis/.hidden", dir);
    mkdir(p, 0755);
    q4_design_clear(&tools.design);
    tools.design.since = time(NULL) - 2;
    put_file("vis/art/old.png", "old");
    age_file("vis/art/old.png", 3600);
    put_file("vis/art/icon.png", "png one");
    put_file("vis/art/model.glb", "glb");
    put_file("vis/.hidden/shot.png", "hidden");
    put_file("vis/art/notes.txt", "notes");
    tools.load_image = fake_image;
    q4_buf out = { 0 };
    int n = q4_visual_unchecked(&tools, &out);
    CHECK(n == 2 && strstr(out.s, "- art/icon.png: view_image, then critique\n") &&
          strstr(out.s, "- art/model.glb: render or capture it to a PNG, view_image that, then critique with image=the PNG\n"),
          "%d unchecked: %s", n, out.s ? out.s : "");
    q4_buf_free(&out);

    q4_tool_result r = run("view_image", "path", "art/icon.png", NULL);
    CHECK(!r.failed && r.has_image, "view_image: %s", r.text);
    q4_tool_result_free(&r);
    n = q4_visual_unchecked(&tools, &out);
    CHECK(n == 2 && strstr(out.s, "- art/icon.png: critique\n"), "after the look: %s", out.s ? out.s : "");
    q4_buf_free(&out);

    /* a model: an image of it is needed, which exists, was looked at, and is newer */
    const char *scores[] = { "critic", "9", "brand", "9", "a11y", "9", "fit", "9", "decision", "ship" };
    r = run("critique", "path", "art/model.glb", scores[0], scores[1], scores[2], scores[3], scores[4], scores[5], scores[6], scores[7],
            scores[8], scores[9], NULL);
    CHECK(r.failed && strstr(r.text, "cannot be looked at as it is"), "a model without its image: %s", r.text);
    q4_tool_result_free(&r);
    r = run("critique", "path", "art/model.glb", "image", "art/render.png", scores[0], scores[1], scores[2], scores[3], scores[4],
            scores[5], scores[6], scores[7], scores[8], scores[9], NULL);
    CHECK(r.failed && strstr(r.text, "image must be"), "a render that does not exist: %s", r.text);
    q4_tool_result_free(&r);
    put_file("vis/art/render.png", "render");
    r = run("critique", "path", "art/model.glb", "image", "art/render.png", scores[0], scores[1], scores[2], scores[3], scores[4],
            scores[5], scores[6], scores[7], scores[8], scores[9], NULL);
    CHECK(r.failed && strstr(r.text, "with view_image first"), "a render not looked at: %s", r.text);
    q4_tool_result_free(&r);
    age_file("vis/art/render.png", 600);
    r = run("view_image", "path", "art/render.png", NULL);
    q4_tool_result_free(&r);
    r = run("critique", "path", "art/model.glb", "image", "art/render.png", scores[0], scores[1], scores[2], scores[3], scores[4],
            scores[5], scores[6], scores[7], scores[8], scores[9], NULL);
    CHECK(r.failed && strstr(r.text, "is older than art/model.glb"), "a render older than the model: %s", r.text);
    q4_tool_result_free(&r);
    put_file("vis/art/render.png", "render");                    /* rendered again */
    r = run("view_image", "path", "art/render.png", NULL);
    q4_tool_result_free(&r);
    r = run("critique", "path", "art/model.glb", "image", "art/render.png", scores[0], scores[1], scores[2], scores[3], scores[4],
            scores[5], "copy", "9", scores[8], scores[9], NULL);
    CHECK(r.failed && strstr(r.text, "critique needs fit"), "a model scored on its copy: %s", r.text);
    q4_tool_result_free(&r);
    r = run("critique", "path", "art/model.glb", "image", "art/render.png", scores[0], scores[1], scores[2], scores[3], scores[4],
            scores[5], scores[6], scores[7], scores[8], scores[9], NULL);
    CHECK(!r.failed && strstr(r.text, "PASSED: this version of art/model.glb is accepted on your own judgement") && strstr(r.text, "0.2 x fit 9.0"),
          "the model's critique: %s", r.text);
    q4_tool_result_free(&r);
    n = q4_visual_unchecked(&tools, &out);
    CHECK(n == 1 && strstr(out.s, "art/icon.png") && !strstr(out.s, "model.glb") && !strstr(out.s, "render.png"),
          "after the model passed: %s", out.s ? out.s : "");
    q4_buf_free(&out);

    /* an image judged as it is; a change undoes the pass */
    r = run("critique", "path", "art/icon.png", "critic", "9", "brand", "8", "a11y", "9", "fit", "9", "decision", "ship", "must_fix", "none", NULL);
    CHECK(!r.failed && strstr(r.text, "PASSED"), "the icon's critique: %s", r.text);
    q4_tool_result_free(&r);
    n = q4_visual_unchecked(&tools, &out);
    CHECK(n == 0, "left after both passed: %s", out.s ? out.s : "");
    q4_buf_free(&out);
    put_file("vis/art/icon.png", "png two");
    n = q4_visual_unchecked(&tools, &out);
    CHECK(n == 1 && strstr(out.s, "- art/icon.png: view_image, then critique\n"), "after a change: %s", out.s ? out.s : "");
    q4_buf_free(&out);

    /* without eyes the critique is accepted, and says that nobody looked */
    tools.load_image = NULL;
    r = run("critique", "path", "art/icon.png", "critic", "9", "brand", "9", "a11y", "9", "fit", "9", "decision", "ship", NULL);
    CHECK(!r.failed && strstr(r.text, "Nobody looked at it"), "a critique without eyes: %s", r.text);
    q4_tool_result_free(&r);

    /* a page made by the task: listed with the steps of the pipeline, where the pipeline exists */
    put_file("vis/art/index.html", "<!doctype html><html><head><title>x</title></head><body><main>x</main></body></html>\n");
    n = q4_visual_unchecked(&tools, &out);
    CHECK(n == 0, "a page listed without the design tools: %s", out.s ? out.s : "");
    q4_buf_free(&out);
    tools.web = (q4_web *) &out;                            /* only its presence is asked: nothing is called through it */
    tools.load_image = fake_image;
    n = q4_visual_unchecked(&tools, &out);
    CHECK(n == 1 && strstr(out.s, "- art/index.html (a page): design_check, see_page at 1280 and 390, critique, deliver\n"),
          "a page: %s", out.s ? out.s : "");
    q4_buf_free(&out);
    n = q4_visual_unchecked(&tools, &out);
    CHECK(n == 1 && strstr(out.s, "(a page): design_check, see_page"), "a page on a second check: %s", out.s ? out.s : "");
    q4_buf_free(&out);
    /* a served page counts like a page: its record, kept with the content a design tool last read */
    put_file("vis/art/index.html", "delivered elsewhere\n");
    age_file("vis/art/index.html", 3600);
    q4_design_page *sp = &tools.design.page[Q4_DESIGN_PAGES - 1];
    *sp = (q4_design_page) { .served = 77, .checked = 77, .seen_wide = 77, .seen_narrow = 77 };
    snprintf(sp->path, sizeof sp->path, "http://localhost:5173/");
    n = q4_visual_unchecked(&tools, &out);
    CHECK(n == 1 && strstr(out.s, "- http://localhost:5173/ (a served page): critique, deliver\n"), "a served page checked and seen: %s",
          out.s ? out.s : "");
    q4_buf_free(&out);
    sp->passed = sp->delivered = 77;
    n = q4_visual_unchecked(&tools, &out);
    CHECK(n == 0, "a served page delivered: %s", out.s ? out.s : "");
    q4_buf_free(&out);
    sp->served = 78;                                        /* read again by a design tool, changed */
    n = q4_visual_unchecked(&tools, &out);
    CHECK(n == 1 && strstr(out.s, "(a served page): design_check, see_page at 1280 and 390, critique, deliver"),
          "a served page that changed: %s", out.s ? out.s : "");
    q4_buf_free(&out);
    tools.web = NULL;
    tools.load_image = NULL;
    q4_design_clear(&tools.design);
    tools.design.since = 0;
    snprintf(tools.root, sizeof tools.root, "%s", saved_root);
    snprintf(p, sizeof p, "rm -rf '%s/vis'", dir);
    if (system(p) != 0) fprintf(stderr, "could not clean the visual files\n");
}

static void test_aside_filter(void) {
    /* Control tokens dominating top-k must be dropped during compaction so
     * greedy or sampled decoding writes text instead of a tool call or empty stop. */
    const int32_t CALL = 100, CALL_END = 101, THINK = 102, THINK_END = 103;
    const int32_t IM_END = 104, EOS = 105, PAD = 106;
    q4_sampler_params sp = { .temp = 0.0f, .top_k = 16, .top_p = 1.0f, .min_p = 0.0f, .presence_penalty = 0.0f, .seed = 1 };
    q4_sampler smp;
    q4_sampler_init(&smp, &sp, 256);

    /* Tool call, reasoning and end-of-turn all outrank text while allow_end is false. */
    q4_candidates c = {
        .id    = { CALL, THINK, IM_END, EOS, PAD, CALL_END, THINK_END, 42, 43 },
        .logit = { 12.0f, 11.0f, 10.5f, 10.0f, 9.5f, 9.0f, 8.5f, 4.0f, 3.0f },
        .n     = 9,
    };
    q4_candidates_filter_aside(&c, CALL, CALL_END, THINK, THINK_END, IM_END, EOS, PAD, false);
    CHECK(c.n == 2 && c.id[0] == 42 && c.id[1] == 43, "filter keeps only text before allow_end (n=%d)", c.n);
    CHECK(q4_sampler_pick(&smp, &c) == 42, "greedy pick takes top text token");

    /* Once allow_end is true, end-of-turn is allowed again while tool/think stay banned. */
    q4_candidates c2 = {
        .id    = { CALL, THINK, IM_END, 42 },
        .logit = { 12.0f, 11.0f, 10.5f, 4.0f },
        .n     = 4,
    };
    q4_candidates_filter_aside(&c2, CALL, CALL_END, THINK, THINK_END, IM_END, EOS, PAD, true);
    CHECK(c2.n == 2 && c2.id[0] == IM_END && c2.id[1] == 42, "allow_end permits IM_END while banning CALL/THINK (n=%d)", c2.n);
    CHECK(q4_sampler_pick(&smp, &c2) == IM_END, "greedy pick stops once summary is long enough");

    /* If every candidate would be dropped, leave the candidate set non-empty. */
    q4_candidates c3 = {
        .id    = { CALL, IM_END },
        .logit = { 9.0f, 8.0f },
        .n     = 2,
    };
    q4_candidates_filter_aside(&c3, CALL, CALL_END, THINK, THINK_END, IM_END, EOS, PAD, false);
    CHECK(c3.n == 2 && c3.id[0] == CALL, "all-banned set stays non-empty (n=%d)", c3.n);

    /* Unset (-1) control token ids never match valid tokens. */
    q4_candidates c4 = {
        .id    = { 0, 1, 2 },
        .logit = { 3.0f, 2.0f, 1.0f },
        .n     = 3,
    };
    q4_candidates_filter_aside(&c4, -1, -1, -1, -1, -1, -1, -1, false);
    CHECK(c4.n == 3, "negative control ids keep all candidates (n=%d)", c4.n);

    q4_sampler_free(&smp);
}
/* Contratti alternativi dell'agente. I valori passano al medesimo
 * esecutore, senza trasformare il JSON di Mistral in pseudo-XML. */
static void test_mistral_calls(void) {
    q4_tool_call c;
    char err[160];
    const char *good = "mobbin[ARGS]{\"tool\":\"search_screens\",\"arguments\":{\"limit\":1,\"patterns\":[\"Login\"]}}";
    bool ok = q4_mistral_call_parse(good, strlen(good), &c, err, sizeof err);
    CHECK(ok && !strcmp(c.name, "mobbin") && c.n_args == 2 &&
          !strcmp(c.arg_val[1], "{\"limit\":1,\"patterns\":[\"Login\"]}"), "nested arguments");
    q4_tool_call_free(&c);
    const char *escaped = "write[ARGS]{\"path\":\"a\",\"content\":\"a\\nb [ARGS] \\u03c0\"}";
    ok = q4_mistral_call_parse(escaped, strlen(escaped), &c, err, sizeof err);
    CHECK(ok && !strcmp(c.arg_val[1], "a\nb [ARGS] π"), "escaped content");
    q4_tool_call_free(&c);
    const char *bad[] = {
        "", "bash[ARGS]", "read[ARGS][]", "read[ARGS]{\"p\":0,}", "read[ARGS]{\"p\":01}",
        "read[ARGS]{\"p\":\"a\\u0000b\"}", "read[ARGS]{\"p\":1,\"\\u0070\":2}",
        "bash[ARGS]{}extra", "read[ARGS]{\"p\":\"\\x\"}", "read[ARGS]{\"p\":[1,2}}"
    };
    for (size_t i = 0; i < sizeof bad / sizeof *bad; ++i) {
        CHECK(!q4_mistral_call_parse(bad[i], strlen(bad[i]), &c, err, sizeof err) && !c.name,
              "accepted malformed call %zu", i);
        q4_tool_call_free(&c);
    }
}

/* Server stdio di prova nello stesso eseguibile, senza Node o database.
 * Una notifica può condividere la lettura con la risposta. */
static int test_mcp_server(void) {
    char line[2048];
    if (!fgets(line, sizeof line, stdin) || !strstr(line, "\"initialize\"")) return 1;
    puts("{\"jsonrpc\":\"2.0\",\"method\":\"notifications/message\"}");
    puts("{\"jsonrpc\":\"2.0\",\"id\":1,\"result\":{\"protocolVersion\":\"2025-06-18\",\"capabilities\":{\"tools\":{}}}}");
    fflush(stdout);
    if (!fgets(line, sizeof line, stdin) || !strstr(line, "notifications/initialized") ||
        !fgets(line, sizeof line, stdin) || !strstr(line, "tools/list")) return 1;
    puts("{\"jsonrpc\":\"2.0\",\"id\":2,\"result\":{\"tools\":[{\"name\":\"search_screens\",\"inputSchema\":{}},"
         "{\"name\":\"save_content\",\"inputSchema\":{}}]}}");
    fflush(stdout);
    if (!fgets(line, sizeof line, stdin)) return 0;
    if (!strstr(line, "tools/call") || !strstr(line, "\"name\":\"search_screens\"")) return 2;
    if (strstr(line, "\"limit\":1}"))
        puts("{\"jsonrpc\":\"2.0\",\"id\":3,\"result\":{\"content\":[{\"type\":\"text\",\"text\":\"test screen\"}]}}");
    else if (strstr(line, "\"limit\":2}"))
        puts("{\"jsonrpc\":\"2.0\",\"id\":3,\"result\":{\"content\":[{\"text\":\"invalid input\"}],\"isError\":true}}");
    else puts("{\"jsonrpc\":\"2.0\",\"id\":4,\"result\":{}}");
    return 0;
}

/* Esercita anche le configurazioni senza browser e il profilo isolato.
 * Il test facoltativo del server reale usa solo letture. */
static void test_mobbin(const char *binary) {
    q4_tool_result r = run("mobbin", NULL);
    CHECK(r.failed, "unconfigured MCP");
    q4_tool_result_free(&r);
    CHECK(realpath(binary, tools.mobbin_node), "test executable path");
    strcpy(tools.mobbin_server, "--test-mcp");
    char *schema = q4_tools_schema(false, false, false, false, false, &tools);
    CHECK(strstr(schema, "\"name\": \"mobbin\"") && !strstr(schema, "design_system"), "offline MCP missing");
    free(schema);
    bool has;
    char *sys = q4_agent_system_prompt(&tools, false, &has);
    CHECK(strstr(sys, "Offline Mobbin") && !strstr(sys, "pack_file"), "offline prompt");
    free(sys);
    tools.quaerens_only = true;
    schema = q4_tools_schema(true, true, true, true, true, &tools);
    CHECK(!strstr(schema, "mobbin"), "solver saw MCP");
    free(schema);
    r = run("mobbin", NULL);
    CHECK(r.failed, "solver called MCP");
    q4_tool_result_free(&r);
    tools.quaerens_only = false;
    r = run("mobbin", NULL);
    CHECK(!r.failed && strstr(r.text, "search_screens") && !strstr(r.text, "save_content"), "catalog: %s", r.text);
    q4_tool_result_free(&r);
    r = run("mobbin", "tool", "search_screens", "arguments", "{\n \"limit\": 1\n}", NULL);
    CHECK(!r.failed && !strcmp(r.text, "test screen"), "MCP call: %s", r.text);
    q4_tool_result_free(&r);
    const char *bad[] = { "{\"limit\":2}", "{}", "{}\n{}", "{\"x\": [true}", "{\"x\": \"bad\nline\"}" };
    for (size_t i = 0; i < sizeof bad/sizeof *bad; ++i) {
        r = run("mobbin", "tool", "search_screens", "arguments", bad[i], NULL);
        CHECK(r.failed, "ignored MCP error %zu", i);
        q4_tool_result_free(&r);
    }
    r = run("mobbin", "tool", "get_stats", NULL);
    CHECK(r.failed && strstr(r.text, "advertise"), "unadvertised tool");
    q4_tool_result_free(&r);
    r = run("mobbin", "tool", "save_content", NULL);
    CHECK(r.failed && strstr(r.text, "non-read-only"), "write capability");
    q4_tool_result_free(&r);
    tools.mobbin_node[0] = tools.mobbin_server[0] = 0;
    if (getenv("Q4_TEST_MOBBIN")) {
        CHECK(q4_mobbin_find(&tools), "missing offline server");
        r = run("mobbin", "tool", "get_stats", NULL);
        CHECK(!r.failed && strstr(r.text, "\"screens\""), "live stats: %.160s", r.text);
        q4_tool_result_free(&r);
        r = run("mobbin", "tool", "search_screens", "arguments", "{\"platform\":\"web\",\"limit\":1}", NULL);
        const char *arr = q4_json_get(r.text, "screens");
        const char *first = arr ? strchr(arr, '{') : NULL;
        const char *id = first ? q4_json_get(first, "id") : NULL;
        q4_buf arg = {0};
        if (id) q4_buf_printf(&arg, "{\"screenId\":%.*s}", (int)(q4_json_skip(id)-id), id);
        CHECK(!r.failed && arg.n, "live search: %.160s", r.text);
        q4_tool_result_free(&r);
        tools.load_image = fake_image;
        r = run("mobbin", "tool", "get_screen_info", "arguments", arg.s ? arg.s : "{}", NULL);
        CHECK(!r.failed && r.has_image && !access(r.image_path, R_OK), "live reference: %.160s", r.text);
        q4_tool_result_free(&r);
        q4_buf_free(&arg);
        q4_design_end(&tools.design);
        tools.load_image = NULL;
        tools.mobbin_node[0] = tools.mobbin_server[0] = 0;
    }
}

int main(int argc, char **argv) {
    if (argc == 2 && !strcmp(argv[1], "--test-mcp")) return test_mcp_server();
    char scratch[PATH_MAX];
    CHECK(q4_temp_pattern(scratch, sizeof scratch, "temp.XXXXXX") && scratch[0] == '/' && strstr(scratch, "/temp.XXXXXX"),
          "private temporary template");
    CHECK(!q4_temp_pattern(scratch, 4, "temp.XXXXXX") && !q4_temp_pattern(scratch, sizeof scratch, "../temp.XXXXXX"),
          "reject truncated or nested temporary templates");
    const char *tmp = getenv("TMPDIR");
    snprintf(dir, sizeof dir, "%s/q4agent.XXXXXX", tmp && *tmp ? tmp : "/tmp");
    if (!mkdtemp(dir)) { perror("mkdtemp"); return 1; }
    char err[PATH_MAX + 128];
    if (!q4_tools_init(&tools, dir, err, sizeof err)) { fprintf(stderr, "%s\n", err); return 1; }
    tools.approve_all = true;

    test_parse();
    test_team();
    test_mistral_calls();
    test_mobbin(argv[0]);
    test_paths();
    test_files();
    test_bash();
    test_text();
    test_cdp();
    test_progress();
    test_sessions();
    test_input();
    test_effort();
    test_quaerens_latex();
    test_task_formal();
    test_review_action();
    test_quaerens_count();
    test_skills();
    test_visual();
    test_local_url();
    test_result_establishes();
    test_citations();
    test_quaerens();
    test_design();
    test_aside_filter();

    char cmd[PATH_MAX + 16];
    snprintf(cmd, sizeof cmd, "rm -rf '%s'", dir);
    if (system(cmd) != 0) fprintf(stderr, "could not remove %s\n", dir);
    if (failures) { fprintf(stderr, "%d failures\n", failures); return 1; }
    printf("agent: ok\n");
    return 0;
}
