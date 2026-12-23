# The agent

`q4 --agent` turns the engine into a general-purpose agent: the model works
in one directory, the working directory, through tools, and delivers results
that work, checked by their real outcomes. Every task follows the same loop:
understand what is wanted and what will show it works; design the approach
and choose the tools by what they bring; execute; observe the real results;
evaluate them against the requirements; correct, and go round again until
the requirements are met or nothing more can be done. The model reads,
writes and edits files, runs programs through the shell (compilers,
interpreters, renderers, simulators: any program of the machine), keeps the
requirements and their checks with `todo`, searches the web and reads pages
in a Chrome it drives over the DevTools Protocol (CDP), and looks at images.

What it knows about kinds of work is data, not code: **skills**, Markdown
guides it loads when a task needs one (section 2, "Skills"). q4's code and
rules name no program; the guides say how to drive Blender, Blockbench,
ImageMagick, simulators and the rest through the shell.

Three rules of the owner are mandatory, in the system prompt and enforced in
the tool results:

- **Formal work goes to Quaerens**, the prover and solver of the parent
  project (section 2, "Quaerens"): a proof, a non-trivial exact computation,
  the correctness of a claim, an algorithm or a program, algorithmic or
  complexity analysis, an optimum, a search for counterexamples. Nothing
  else does: plain programming, design, graphics, 3D, testing, trivial
  arithmetic and factual questions are not pushed through it.
- **Anything with a visual or interface part goes through the design
  pipeline** of DStudio's design engine (section 2, "Design"), whose gates
  refuse to deliver a page that skipped it.
- **Anything visual is judged**: an image, an icon, a texture, a chart, a 3D
  model, a PDF, a video frame is made with the tool the user named (never
  another in its place) or else a tool the model chooses (generating code
  kept in the project, by default), then rendered or captured, looked at
  with `view_image`, and judged with `critique` (section 2, "Visual
  output").

The files it delivers never mention the tools that helped make them; code
that generates an asset is part of the project, so the asset can be made
again. The working directory's `AGENTS.md` is part of its instructions.

The design follows the agent of ds4 (`ds4_agent.c`, `ds4_web.c`; MIT,
Copyright (c) 2026 The ds4.c authors), written again in C11 for this engine
with separate tool-call formats for Qwen4 and Mistral 5 Nano.

## 1. Use

For offline conversation, use `./build/q4 -m MODEL.gguf --quaerens`.
This mode requires the local solver. It loads no project instructions,
skills, browser, or image tools. Only the Quaerens tool is available,
and the dispatcher rejects any other tool name. The assistant's answer
and the record of formal verdicts are displayed separately. If a turn
has no new verdict, q4 reports that explicitly. The options below
describe the general coding agent.

The tool schema lists the expression forms `Simplify`, `Factor`, `GCD` and `LCM`.
These operations accept free real variables in the supported fragments.
For a result expressed with `OnDomain`, the condition is part of the result.
Check the recorded formula as well as the verdict. The checker verifies
the submitted mathematics. It cannot verify the interpretation of prose,
and the model may answer without calling the tool.

An optional `--adapter FILE` applies a locally trained output projection
to the first assistant reply of each request in `--quaerens`. It defaults
to effort off and disables decoding ahead. Changing the reasoning effort
to another level suspends the adapter. Follow-up replies after tool results
use the original projection. To test a clarification, keep the same session
open and answer the question in ordinary language. Use `/clear` between
independent conversations. Check both the requested conditions and the
actual arguments in the tool record. A valid certificate applies only to
the submitted statement. The adapter has no access to the solver,
the checker or their verdicts. See the [training instructions](../README.md#fine-tuning-the-first-quaerens-call).

```sh
M=Qwen4-35B-A3B-UD-Q4_K_M-00001-of-00002.gguf
./build/q4 -m $M --agent                         # interactive, in the current directory
./build/q4 -m $M --agent --cwd ~/src/project     # in another directory
./build/q4 -m $M --agent --cwd DIR --yes -p "Fix the failing test and run the suite"   # one task, then exit
```

| Option | Meaning |
|---|---|
| `--cwd DIR` | the working directory (default: the current one) |
| `--agents N` | total coding chats including the coordinator, 1–32. The default is 1. This option implies `--agent` |
| `-p TEXT`, `-f FILE` | one task, then exit. The answer goes to stdout; the reasoning, the tool lines and the speeds go to stderr |
| `--yes` | shell commands run, and the browser starts, without asking |
| `--no-web` | no `web_search` and `visit_page` |
| `--chrome-attach` | browse in your running Chrome instead of a Chrome of the agent's own (section 5) |
| `--effort LEVEL` | reasoning effort, as in chat |
| `--ctx N` | context length (agent default 131072) |
| `-n N` | tokens per reply (default: until the reply ends) |
| `--max-steps N` | replies per task (default: no limit) |
| `--resume` | continues the last saved conversation of the working directory (section 7); with `-p` the task is added to it |
| `--trace FILE` | writes the conversation to FILE exactly as the model sees it, control tokens included |

Sampling defaults are the chat's, without the presence penalty: an `edit`
must repeat the file's text exactly. `--image` and `--system` are not used
with `--agent`.

In the interactive mode the line editor is linenoise, with history in
`~/.q4_agent_history`. A paste is one message whatever its length and however
many lines it has; the prompt shows it folded.

**Images.** An image file dropped, pasted or typed into the line is attached
to the message, as in chat, and a pasted one is shown as `[Image #1]`,
`[Image #2]`, at the prompt and on the status bar alike.

- Copy a file in the Finder and paste it with Cmd-V. A terminal that pastes
  the file's name without its directory is corrected from the clipboard.
- Copy a picture (in a browser, a chat program, a screenshot to the
  clipboard) and press **Ctrl-V**: a terminal has nothing to paste for a
  picture, so Cmd-V does nothing there. The picture is saved to a temporary
  file that is removed when q4 exits. Ctrl-V also takes a copied file, and
  for an image file the decoder does not read (HEIC, WebP, AVIF) it takes
  the picture the Finder puts beside it.
- When the message is sent, a gray line names each image:
  `[Image #1: photo.jpg, 300 tokens]`.

Ctrl-V and the correction of a pasted name read the clipboard through
`osascript` (macOS only); see `src/qwen4_chat.c`.

**Typing while the agent works.** The keyboard is read all the time, not
only at the prompt. What you type while the model writes or a tool runs
appears at the left of the status bar; Enter queues it (`[2 queued]`).

- After the tool calls in progress, the queued messages join the
  conversation as user messages, so the model reads them before its next
  step. They are printed there as `> text`.
- If the task ends first, each queued message is run as the next task.
- A line still being typed when the task ends stays on the bar: Enter sends
  it, erasing it (Backspace, Ctrl-U) brings the prompt back.
- `/yes` typed meanwhile takes effect after the tool call in progress. Any
  other command waits for the end of the task, and so do the messages typed
  after it.
- Ctrl-C stops the work, not the queue: a message already queued is run next.
- A paste is taken whole here too, and Ctrl-V works. The bar's line has
  Backspace, Ctrl-U and Ctrl-W only; the full editor is the prompt's.
- When an approval question appears, the keyboard answers the question; a
  half-typed line waits on the bar.

This needs the status bar. Without it (a window under 3 rows, `TERM=dumb`)
the keyboard is read at the prompt only, and what is typed meanwhile is lost.

| Command | Effect |
|---|---|
| `/clear` | a new conversation: the screen and its scrollback are erased, the opening line is written again, `AGENTS.md` is read again. The conversation left stays on disk for `/resume` |
| `/resume` | continues a saved conversation of this directory: lists them and asks which (`/resume 2`: the second newest). Section 7 |
| `/compact` | replaces the conversation with a summary of it (section 7) |
| `/effort` | chooses the reasoning effort from a menu: the arrow keys (or `k`/`j`, or a digit) move, Enter takes the level, Esc leaves it as it was. `/effort low` sets it directly. The levels are the template's: `off`, `low`, `high`, `xhigh`. The template states the level once, in the conversation prefix, so the conversation under way is read again under the new one, from its file, as `/resume` reads a saved one (about a second per 800 tokens) |
| `/yes` | stops asking before shell commands and the browser |
| `/spawn TASK` | start a worker with project instructions and a self-contained assignment |
| `/fork TASK` | start a worker with the completed conversation and a new assignment |
| `/send ID TASK` | queue another message in an existing worker conversation |
| `/chats` | list the coordinator and workers with their IDs and activity |
| `/help` | lists the commands, then what the agent runs with: the directory, the effort, the context, whether an `AGENTS.md` was loaded, the browser, the approvals, Quaerens, the design tools |
| `/quit`, Ctrl-D | leave |
| Ctrl-C | stops the reply, the shell command or the page load in progress and returns to the prompt (or to the next queued message). A third Ctrl-C in a row ends the process |
| Ctrl-V | attaches the picture or the image file on the clipboard |

Started without a task on a terminal, the agent takes the screen. It clears
it, the scrollback too, and while the model loads the first row names the
file being read. Then one row is all the start shows, the model, its weights
and the memory:

```
Qwen4-35B-A3B | weights UD-Q4_K_M | RAM 27.3 GiB
```

The model's name is the one its file states, and the weights are what the
file's name adds to it. The memory is what the process holds in physical
memory once the instructions have been evaluated, the weights included (its
resident size, the RSS of `ps`); Activity Monitor's Memory column leaves the
weights out, because they are pages of a mapped file. The figure is read
once and not updated. With `-v`, with a task (`-p`, `-f`) or without a
terminal the screen is left as it is, and the start prints what `/help`
shows.

On the screen the reasoning is gray and the answer white. The status bar on
the last row shows the prefill and decode speed and the context used.

A tool call is followed while the model writes it, which for a file's whole
content takes a while: one line with the tool, what it is about and how much
is written, and under it the line being written now. Both are redrawn in
place.

```
  ... write src/ui/panel.lua  (content: 17 lines, 363 tokens)
    | { name = "Crowbar", weight = 2.
```

When the call is complete they give way to the call's line, one line of
result, and what the call did: the first lines of a written file, the lines
an edit took out and put in, the last lines of a command's output. A command
of several lines is shown under its line (whole when you are asked about it).

```
● write inventory.lua
  ⎿ created, 27 lines
    | return {
    |   { name = "Ration", weight = 0.2, price = 3 },
    ... 25 more lines
● edit inventory.lua
  ⎿ line 2: -1 +1
    - { name = "Ration", weight = 0.2, price = 3 },
    + { name = "Ration", weight = 0.2, price = 999 },
● bash for i in $(seq 1 12); do echo $i; done; echo finished
  ⎿ exit code 0, 13 lines, 0.1 s
    ... 7 more lines above
    | 12
    | finished
```

These previews are for the terminal: with `-p` and the output in a file or a
pipe, a call is its line and its line of result.

| Variable | Effect |
|---|---|
| `Q4_SEARCH_URL` | the address a search query is appended to (default `https://html.duckduckgo.com/html/?q=`) |
| `Q4_BROWSER_DIR` | the Chrome user data directory (default `~/.q4/browser`; with `--chrome-attach`, the directory of the Chrome to use) |
| `Q4_SESSION_DIR` | where conversations are saved for `/resume` (default `~/.q4/sessions`) |
| `Q4_CHROME` | the browser executable to start, instead of the first of Google Chrome, Chromium, Chrome Canary, Brave, Edge in `/Applications` |
| `Q4_QUAERENS` | the `mathresearcher` the `quaerens` tool runs, instead of the one beside the q4 executable (section 2) |
| `Q4_MOBBIN_SERVER` | absolute path to the local MCP server, default `~/Documents/mobbin/mcp/server.mjs`. Use `off` to disable it |
| `Q4_MOBBIN_NODE` | absolute path to Node, default `/opt/homebrew/bin/node` or `/usr/local/bin/node` |
| `Q4_SKILLS_DIR` | q4's own skills, instead of `skills/` above or beside the q4 executable (section 2, "Skills") |
| `NO_COLOR` | no colors |

### Agent teams

```sh
./build/q4 -m "$M" --agent --agents 3 --ctx 16384 --cwd DIR --no-web \
  -p "Have two workers independently inspect the build instructions and the test suite. Check their findings and summarize gaps."
```

The coordinator is chat 0. With three chats it has room for workers 1 and
2. The model decides when to delegate independent questions. Ask it to
work alone to keep a task with the coordinator. You can also use the four
team commands above. Give each worker a distinct area to edit. All chats
can see each other's file changes, and shell commands can reach outside
the working directory. The usual approval rules apply to workers, too.
Only the coordinator offers the interactive `ask` menu.

On a terminal with the status bar, **Down** cycles through live chats.
The bar names the recipient. Each chat keeps its draft, and Enter sends
to the chat selected at that moment. The context and last reply speeds
follow the selected chat. Team mode uses the bar editor even
when idle, with Backspace, Ctrl-U and Ctrl-W. Slash commands control the
team. Ctrl-C interrupts the team. Without a status bar, use `/send` at
the prompt. The coordinator receives each worker's final answer or failure
as unverified tool output. If it finishes early, q4 collects outstanding
reports and continues within the step budget. Formal verdicts stay local
to the chat that ran Quaerens.

A fork replays completed messages, including image embeddings, under the
worker's own system prompt. It excludes the current assistant response
and its unfinished tool exchange. A fresh chat gets no earlier messages.
Workers stay available for follow-ups until `/clear`, a session change or
exit. Only the coordinator has a resumable session. With `--trace FILE`,
worker traces go to `FILE.agent-1`, `FILE.agent-2` and so on. They can
contain private data.

After each task, q4 prints rates by chat ID and in total. With `-p`
the figures go to stderr. Each line uses one wall clock for all chats.

- `team task` counts generated tokens across all replies, including
  reasoning and tool calls and excluding stop tokens. Timing starts at
  task entry, after the coordinator's initial system prompt. It includes
  worker setup during the task, prefill, tools and waits.
- `team overlap` covers the intervals when the coordinator is waiting
  for reports and at least two workers are decoding. A worker enters
  after its first generated token and leaves when that reply ends.
  The line is omitted when there are no tokens in those intervals.

This adapts the DS4 team protocol to q4's session API. Threads take
turns on the shared model between decode steps and prefill chunks. File
reads, searches, approved shell commands and independent solver processes
can overlap. The browser and vision projector are shared and serialized.

On an M2 Max with room for at least two workers, q4 can retain the first
2,048 text tokens of a worker's system prompt in memory. It reuses that
state only on an exact match of the token IDs, model, session settings and
original chunk boundary. Changing one token forces a miss. Each recipient
owns a copy of the active cache rows, recurrent state and text positions.
Image rows and private task history stay outside the shared prefix. The
first worker pays for computing and recording it. Closing the team releases
the snapshot. Set `Q4_NO_TEAM_PREFIX=1` to disable reuse.

On an Apple M2 Max, native Qwen4 with a Q8_0 output head uses shared
projections when two to four workers are ready. Each worker prepares the
inputs of its own step. The scheduler waits up to one millisecond for peers
before submitting the available group. A lone worker continues with its
usual private event. A busy tool never has to arrive at a barrier. The
grouped graph preserves each session's order and aligns single-vector
projections by the actual weight tensor. Metal reads the matrix once for
two or four separate vectors. An odd group uses a pair and a single vector.
Attention masks, KV, recurrent state, expert selection, sampler and logits
are private. The coordinator counts towards `--agents` and uses its own
session. For four decoding workers, launch with `--agents 5`.

`Q4_TEAM_BATCH=0` keeps separate graphs and lets workers release the
lock while waiting on private GPU events. `Q4_TEAM_BATCH=1` also enables
the grouped graph for other Qwen4 weight formats on M2 Max.
`GGML_METAL_NO_TEAM_MV=1` keeps the grouped graph but runs individual
projections. `Q4_NO_TEAM_OVERLAP=1` disables both forms of overlap.
`Q4_PROFILE=1` reports submitted group counts by width and the number
of ungrouped steps at a rendezvous. CPU, Nano and tensor tracing use
their original paths. Worker sessions inherit the launch settings,
including the mutually exclusive `--copy` and `--mtp` options. Only
single-token steps can join a group. MTP does not run layer zero ahead.

Each opened chat allocates a cache with the full `--ctx` capacity. Reduce
that value or the number of chats if memory is tight. `--agents` is separate
from the solver-only profile. The [process benchmark](../README.md#comparing-independent-qwen4-instances-on-metal)
measures several independent instances on the same GPU.

## 2. Tools

| Tool | Arguments | What it does |
|---|---|---|
| `read` | `path`, `start_line`, `max_lines` | numbered lines of a text file: 400 lines by default (`max_lines` up to 5000), 48 KiB per call at most; the result says how to continue |
| `write` | `path`, `content` | creates or replaces a file (temporary file, then rename); creates missing directories |
| `edit` | `path`, `old`, `new`, `replace_all` | replaces text that must occur exactly once (or everywhere with `replace_all`); a refused edit names the lines of the matches; CRLF files keep their line ends, files keep their mode |
| `list` | `path` | one directory: `name/`, `name  size`, `name@` for links |
| `find` | `pattern`, `path` | files by glob, on the name or, with a slash, on the path; `.git` is skipped |
| `search` | `query`, `path`, `regex`, `glob`, `context`, `max_results`, `case_sensitive` | literal or POSIX extended search in file contents, grouped by file |
| `bash` | `command`, `timeout_sec` | `/bin/bash -c` in the working directory, stdin from `/dev/null`, stdout and stderr together; long output keeps its first and last 12 KiB; killed with its process group on timeout (default 120 s, at most 3600) or Ctrl-C |
| `web_search` | `query` | up to 15 results: title, address, snippet |
| `visit_page` | `url`, `start`, `full` | the rendered page as Markdown with its links, 24000 bytes per call |
| `view_image` | `path` | attaches an image file to the result, and records its content as looked at (for `critique`); offered with embedded vision or a projector (`docs/VISION.md`) |
| `skill` | `name` | a skill's guide, without its front matter; without a name, the index; offered when there are skills |
| `quaerens` | `mode`, `statement`, `values`, `full`, `section`, `timeout_sec` | Quaerens on statements in its formal notation: proofs, solutions, counterexamples, Hoare triples, the guide to the notation; offered when `mathresearcher` is found (below) |
| `derive` | `specification`, `budget`, `rounds`, `checker_work`, `timeout_sec` | Exact algorithm derivation in the general agent with a compatible Quaerens CS and standalone checker |
| `ask` | `question`, `options` | a question to you, its 2 to 7 options (one per line, `label - what it means`) shown as an arrow-key menu with two more: typing your own answer, and leaving the choice to the agent; offered on a terminal only (below, "Design") |
| `spawn_agent` | `context`, `task` | coordinator only. Use `fresh` or `fork`. Returns a new worker ID immediately |
| `send_agent` | `agent`, `task` | coordinator only. Messages run in order, even when sent to a busy worker |
| `wait_agents` | none | coordinator only. Wait for all assigned work and consume unread reports in worker ID order |
| `todo` | `items` | the requirements of the work, sent whole each time: an array of `{content, status, check}`, `status` one of `pending`, `in_progress`, `completed`, and `check` the tool result that showed a completed item met; at most 20 items; shown under the call as `[ ]`, `[>]`, `[x]`; always offered. Also read: strings that start with their box (`"[x] ..."`), a text of one item per line, a JSON string per line, other objects (their string values). On 9 December 2026 the model sent a plan as a string of lines once in five tries: it reaches for arrays of objects with `content` and `status`, which is now the schema |
| `mobbin` | `tool`, `arguments` | read-only local catalog. Omit `tool` to list the supported operations and input schemas. Supply `arguments` as a JSON object |
| `see_page` | `page`, `width`, `scroll` | a screenshot of one screen of a page of the working directory or of an `http(s)` address, at 320 to 1920 CSS pixels wide, attached as an image; offered with embedded vision or a projector |
| `design_check` | `path` | the source rules, then the layout measured in the browser at 1280, 768 and 390 pixels; P0 findings block delivery. `path` is an HTML file, or the address of a page served on this machine (`http://localhost`, `http://127.0.0.1`, `http://[::1]`, any port and path; no other host) |
| `critique` | `path`, `image`, `critic`, `brand`, `a11y`, `copy` or `fit`, `must_fix`, `decision` | the model's scored critique of anything visual as it is now. A page: accepted after a check without P0 (and with a vision projector after `see_page` at both widths), scored on its `copy`. Any other output: judged on `image` (the file itself when it is a PNG, JPEG, GIF or BMP), which must have been looked at with `view_image` as it is now and be no older than the output, scored on its `fit`. It passes at decision `ship`, a composite of 8.5 or more and nothing in `must_fix`; offered with a vision projector or with the design tools |
| `deliver` | `path` | the gates once more on the page as it is now, then the page shown in the browser; a file or a page served on this machine |

Every result is cleaned before the model or the terminal sees it: invalid
UTF-8 becomes U+FFFD, and escape sequences and control characters are
dropped. Results are tokenized as plain text, so a file or a page that
contains `<|im_end|>` or `<tool_call>` cannot forge a turn or a call.

### Algorithm derivation

The general agent offers `derive` when the selected solver advertises
`--derive` and an executable `checker` is beside it. The startup banner
shows availability. The dedicated `--quaerens` conversation keeps its
original tool schema and adapter fingerprint.

Submit the original, dimensioned specification using the grammar of
`--cs --derive` in the matching `INSTRUCTION.md`. The agent passes it on
standard input in an isolated directory and reads `quaerens.derive.v1`.
For a `PROVED` result, q4 matches the source, reconstructs the conclusion
from each expression and both cost records, and invokes the separate
checker with that source and conclusion. A missing or mismatched proof
leaves the derivation unconfirmed. `INCONCLUSIVE` and `UNSUPPORTED`
establish no equivalence.

The tool line displays the verified work and input loads for the first
alternative independently of the model's answer. Its position in the
result gives no guarantee of optimality.

Check that the assumptions reflect the request. Costs describe the
model in the specification. Exact equivalence leaves floating-point
behavior, hardware speed and the correctness of any generated code to
be verified separately.

### Quaerens

`quaerens` runs Quaerens, the prover and solver of the project q4 lives in
(the parent directory). Its `mathresearcher` decides statements written in
its formal notation (its `INSTRUCTION.md`) and Hoare triples about programs;
its `checker` re-checks the certificates of the proofs and shares no code
with it.

**When.** Quaerens is mandatory for formal work and only for it. The system
prompt (section "Formal reasoning: Quaerens (mandatory for formal work)")
names the kinds: a proof; a non-trivial exact computation (equations and
inequalities, limits, derivatives, integrals, sums, matrices, number theory,
probabilities); the correctness of a claim, an algorithm or a program;
algorithmic or complexity analysis; an optimum; a search for
counterexamples. For these the model calls `quaerens` before it answers and
answers from its verdicts, never from its own reasoning alone, also when the
formal part sits inside another task (a complexity claim about code it
writes). It names what is not formal work, so that the obligation does not
spread: writing, running and debugging ordinary programs, design, graphics,
3D, testing, trivial arithmetic, a factual question. Until 9 December 2026
the rule said "anything mathematical or algorithmic", and the owner narrowed
its scope, not its force.

**How.** `NOT PROVED` and `UNSUPPORTED` are unknown. The model does not stop
at the first one: before it answers, it breaks the statement into special
cases and lemmas and checks each one with `quaerens`, the step that combines
them into the conclusion included, and it asks the user only after such an
attempt. It then reports which are verified: the statement is established
only if all of them are, and a step the model reasons out itself is a gap it
must name. The skill `formal-reasoning` (section "Skills") carries the
notation's pitfalls and the forms of algorithms: a Hoare triple in mode
`program`, a complexity bound proved with a step counter in the
postcondition (`[2 c = n (n - 1)]`), keywords in `\mathbf` and names in
`\operatorname`, a power of two or a logarithm as a recursive function. The
system prompt asks the model to load the skill on formal reasoning first
when an algorithm, a program or a bound needs more than one formula: asked
the worst case of binary search without it, the model spent four calls on
forms Quaerens does not read (a ceiling, a logarithm of a letter).

The environment part of the system prompt says which python3 the shell
finds and which of the modules the skills name (`python:` in their front
matter: numpy, scipy, sympy, mpmath for `formal-reasoning`, PIL for
`graphics`) it has (`python_note`, asked in `/`, so that a module in the
working directory cannot answer for the installation, and again only when
the list changes). In four sessions the model imported numpy or scipy on a
python3 that had neither.

Eight more rules come from sessions of 7 December 2026:

- **The whole problem first.** The model sends the exercise as it is (an
  inequality as its solution set) before it splits it or decides that
  Quaerens cannot handle it. Asked for cos²x > sin³x, it reasoned the
  inequality out by hand and verified pieces of it in eleven calls, and
  called two steps unverifiable; Quaerens solves the whole set in one call
  and proves both steps. The rule holds even when the problem looks too
  hard, and before any computation in the shell: asked for
  ln x > cos(x ln(1/x)), the model went to python3 first and sent three
  lemmas last. Quaerens cannot decide the whole of that one, but its
  UNSUPPORTED says why in seconds, and smaller pieces than the model's
  (ln x ≥ 1 for x ≥ e, cos t ≤ 1) are decided: the rule asks for those.
- **Answer from the result.** When Quaerens has solved or proved the whole
  problem, the model answers from its result. It may rewrite it in the
  usual form (an endpoint as arcsin r instead of 2arctan r₁), saying that
  the rewriting is its own, without proving it again; approximate values
  come from a tool (python3 in the shell), not from mental arithmetic. With
  the rule above alone, it solved cos²x > sin³x in one call and then spent
  minutes planning three more lemmas to connect its arcsin form to the
  answer, and interpolating the sine by hand.
- **When to stop.** It stops calling and answers when what is left cannot
  be written in the notation (a matrix of any size n, today) or when more
  calls would only check more special cases; after about ten
  calls on one question it answers with what it has. Asked for the
  Cayley–Hamilton theorem, it went on verifying special cases (diagonal,
  triangular, symmetric 3×3) for ten minutes without coming closer to the
  general statement.
- **Read the guide before deciding.** Before it decides that something
  cannot be written, the model reads the guide's table of contents. The rule
  of when to stop once listed "an arbitrary function or sequence, an
  abstract structure" as out of reach; it was wrong, and it cost: asked for
  Lagrange's theorem on groups, the model made no call at all, while the
  four lemmas of the proof (the coset relation is reflexive, symmetric and
  transitive; cancellation) are proved by clause saturation from the group
  axioms (5.8), with checked certificates, in 30 ms. The uniqueness of the
  limit of an arbitrary sequence is proved too (5.19).
  The rule then had the opposite effect: asked Lagrange again, the model
  read three sections of the guide and reasoned for some 6,000 tokens about
  what it might write, without sending a statement. So the rule now says to
  read the guide to find the section, not to study it: when unsure, send the
  best attempt (a call takes seconds, an unreadable statement comes back
  UNSUPPORTED with the reason), and send the lemmas of a proof together.
- **Beyond its reach, the proof first.** For a theorem the notation cannot
  state in general, the model writes the proof itself first, as it would
  without the tool, and then checks its computations and lemmas with
  Quaerens. On Cayley–Hamilton the same model without tools wrote a better
  general proof than the agent, which had spent its reasoning on the notation.
  For a theorem about an arbitrary function it declares the function in the
  premise, `f \colon \mathbb{R} \to \mathbb{R}` (5.8), and checks the
  algebraic steps: asked the mean value theorem, the model checked only the
  instance x^2 on [1, 3], while g(a) = g(b) for the auxiliary function is
  PROVED with a checked certificate once the slope is written as a product,
  `l (b - a) = f(b) - f(a)`.
- **An UNSUPPORTED is not evidence.** It says that one writing was not read,
  and why. In the same session the model cited two UNSUPPORTED verdicts
  (an interval written as a set, a letter `f` not declared) as the proof
  that the theorem cannot be stated; the rule now says to fix the writing.
- **The explanation first, then an answer without the tool in it.** Before
  it answers, the model reads the worked solution, which q4 has the first
  settling call of a task return, and writes the answer from its steps. The answer names
  neither Quaerens nor its verdicts, as an answer written without a tool;
  q4 prints the verdicts after it (see "The answer and the verdicts").
- **The direction of a claim.** To state f(a) > 0 it decides f(a) > 0, not
  its negation: a FALSE in the table next to a true claim reads as if the
  claim were false.

A statement is a formula alone, without words (`\text{...}`, "where"), and
its numbers are integers or fractions (`1/2`, not `0.5`), and Euler's
number is `e` (a statement with `\mathbb{e}` came back "LaTeX command not
supported"). A quantified letter is one letter without a subscript:
`\forall L_1, L_2 \in \mathbb{R}` is refused ("after the letters of a
quantifier \in and a numeric set are needed"), `\forall L, M \in
\mathbb{R}` is read. To check one value, the model writes the number itself,
`\ln 2 > \cos(2 \ln \frac{1}{2})` (PROVED by computation), or uses mode `at`:
written as `\forall x \in \mathbb{R}\ (x = 2 \implies ...)` the same check
came back UNSUPPORTED. Mode `program` with values runs a triple from an input
that gives an integer to every letter of the prefix, also to those the
program assigns: with `n = 6` alone the factorial's triple came back
UNDECIDED AT, and the model blamed the parameter of its function; with
`n = 6, i = 0, p = 0` it runs (NOT REFUTED AT: that run kept the promise).

One rule is enforced by q4 itself, since the prompt alone did not hold it:
on a task that asks for formal work, a shell call made before any quaerens
call on a statement (the guide alone does not count) ends with a reminder
that the formal part must go to quaerens before it is claimed
(`remind_quaerens`). It stops nothing. Asked for ln x > cos(x ln(1/x)) with
the rule already in the system prompt, the model still ran three numerical
scans before its first statement, and never sent the whole inequality. Until
9 December 2026 the reminder followed any shell call that ran python, on any
task; now it follows any shell call (which program computes is not the
point, and q4's code names no program), and only on a formal task, so that
a CLI, a page or a texture is never pushed toward Quaerens. Whether a task
is formal is read from its words (`q4_task_formal`: stems such as prove,
proof, theorem, complexity, invariant, counterexample, correctness, optimal,
integral, inequality, induction, worst case, O(n, and their Italian
counterparts, dimostra, complessità, controesempio, correttezza; the words
of plain programming, such as limit, solve, exact, verify, optimize, are
left out), and a message typed during the task can make it formal.

**The count of calls.** q4 counts the task's quaerens calls on statements
(the guide, mode `notation`, is not counted; a new task starts at 0). From
the twelfth (`Q4_QUAERENS_NOTE`), and every fourth after it
(`Q4_QUAERENS_AGAIN`), the result ends with a reminder: how many calls were
made, what the task has established so far, from q4's record (PROVED,
SOLVED and FALSE, not those whose certificate `checker` rejected), how many
came back NOT PROVED and UNSUPPORTED, and what to do next, case by case:
split a statement that keeps coming back NOT PROVED into smaller lemmas,
write one that comes back UNSUPPORTED in another form, or stop and answer
with what is established, naming each claim that is not. It never stops a
call and never touches the answer. Twelve: the system prompt asks for an
answer after about ten calls, so the reminder comes only where that rule
did not act; asked the worst case of binary search, the model was still
calling after 25 minutes, while the hardest task it settled (fast
doubling) took 17 calls.

```
[q4: this task has made 12 calls to quaerens. Established so far (q4's record):
  [Q2] PROVED: \forall n \in \mathbb{N}\ (2^{n} \ge n + 1)
  [Q5] SOLVED: \{x \in \mathbb{R} \mid x < 1\}
Not established: 1 NOT PROVED, 1 UNSUPPORTED.
Next, case by case: ...]
```

Mode `at` takes
the statement with its quantifier, `\forall x \in \mathbb{R}\ (\cos^{2} x >
\sin^{3} x)`, and one value for each letter: the three sessions of that day
lost calls to each of these.

Quaerens reads only LaTeX, and models often write mathematics in Unicode
(`∀ n ∈ ℕ (n ≥ 5 ⟹ …)`). The tool writes those symbols as their LaTeX
commands before it runs Quaerens (`q4_quaerens_latex`: `∀` is `\forall`,
`∈` is `\in`, `ℕ` is `\mathbb{N}`, `≥` is `\ge`, `⟹` is `\implies`, `→` is
`\to`, `²` is `^{2}`, and so on). Each symbol has one command with the same
meaning, so the statement does not change, and the result shows what
Quaerens read. A symbol without such a command (`α`, `≈`) stays; when the
verdict is `UNSUPPORTED`, the result names the characters Quaerens could not
read. Values (`--at`) go through the same replacement, for a Unicode minus.

```sh
make quaerens                  # build/mathresearcher, build/checker and build/INSTRUCTION.md, from ..
make quaerens QUAERENS=DIR     # from another checkout of Quaerens
```

The tool looks for `mathresearcher` beside the q4 executable
(`Q4_QUAERENS` names another), and for `checker` and `INSTRUCTION.md`
beside that. Without `mathresearcher` the tool is not offered: its schema
and its rules are left out of the system prompt, as for the web and image
tools, and the startup line says `quaerens: off (make quaerens)`. `make
quaerens` is not part of `make`, so that q4 builds without the parent
project; it compiles with the commands Quaerens documents (`cc -std=c11
-O2`, about 30 s for `mathresearcher`).

| `mode` | Runs | Returns |
|---|---|---|
| `decide` (default) | `mathresearcher --plain-proofs doc.tex --certificates proofs.cert in.tex` | each verdict, then its proof |
| `explain` | the same with `--proofs` (`--full-proofs` with `full`) | each verdict, then its worked solution, step by step |
| `at` | `mathresearcher --at VALUES in.tex` | each statement decided at those values, without a proof |
| `program` | `mathresearcher --cs --certificates proofs.cert in.tex`; with `values`, `--cs --at VALUES` | each Hoare triple or request decided; with `values`, the triple run from that input |
| `notation` | nothing: reads `INSTRUCTION.md` | its table of contents, or one section, by number (`5.12`) or by words of its heading, 16 KiB at most (a longer one: its opening and the list of its parts) |

- `statement` holds one statement per line, at most 20. A `%` comment, a
  leading `\item`, a wrapper (`$...$`, `$$...$$`, `\[...\]`), a leading
  `\displaystyle` and a final period are taken off; a statement that still
  holds `$` or `\item` is refused. They become the `\item`s of `in.tex`.
- Each call works in a directory of its own, made with `mkdtemp` under
  `$TMPDIR` and removed afterwards: the list, the document, its plots and
  the certificates go there, never into the working directory. The
  document is named `.tex`, so no LaTeX compiler runs (a `.pdf` name would
  start one). The statements reach `mathresearcher` inside that file, and
  the options as separate arguments, never through a shell.
- The result: the verdicts first, one line each, each with its number in
  q4's record (`[Q7] PROVED ...`, see below); then each proof or explanation, the LaTeX of the statement's
  item in the document without its plots, 24 KiB for all of them; then
  what `checker`, run on its own, says of the certificates; then what the
  verdicts call for (`UNSUPPORTED`: rewrite the statement, mode
  `notation` gives the guide; `NOT PROVED`: not established, do not claim
  it; a triple sent without mode `program`: use it).
- The call fails only when Quaerens gives no verdicts: it cannot start,
  does not finish (`timeout_sec`, default 60 s, at most 600, or Ctrl-C,
  with its process group killed as for `bash`), or prints none (an error in
  the values, for instance). `FALSE`, `NOT PROVED` and `UNSUPPORTED` are
  results.
- When the separate `checker` rejects a certificate that the copy inside
  `mathresearcher` accepted, the two disagree; the certificates do not say
  which statement each belongs to, so the result tells the model to treat
  every `PROVED` and `SOLVED` of the call as not established.

On the screen a call names its mode (unless it is `decide`), and its line of
result is the verdict, or the count of each kind for several statements,
whose verdicts follow:

```
● quaerens \forall n \in \mathbb{N}\ (2^{n} > n^{2})
  ⎿ [Q1] FALSE: does not hold for n = 2
● quaerens explain: \{x \in \mathbb{R} \mid x^{2} - 1 > 0\}
  ⎿ [Q2] SOLVED by the sign table, certificate checked: x < -1 \lor x > 1
● quaerens notation: 5.12
  ⎿ 5.12 Programs and Hoare triples, 12886 bytes
```

### The answer and the verdicts: what Quaerens established comes from q4

A model asked to report verdicts faithfully does so most of the time, not
always: in one session it wrote "Quaerens confirms that cos²(ln x) has no
limit" about a call that had answered `NOT PROVED`, although the result
said not to claim it. So what Quaerens established is never read in the
model's words.

- Each statement of a call that gave its verdicts gets the next number of
  the conversation, and q4 keeps a record of it: the statement as Quaerens
  read it, the values of mode `at`, the verdict line, and whether the
  separate `checker` rejected a certificate of the call. `notation` and a
  call without verdicts take no number.
- Before it answers, the model reads Quaerens's worked solution and writes
  the answer from its steps. q4 sees to it: in each task, `decide` runs as
  `explain` (`q4_tools.decide_explains`) until a call has settled
  something (`PROVED`, `SOLVED`, `FALSE`, `q4_result_establishes`), so the
  first result that settles something comes with its steps, whatever mode
  the model chose. A note that only asked the model to call `explain` was
  ignored three times in a row in a session of 7 December 2026. For many
  statements the two modes give the same text (a trigonometric sign
  table); for others `explain` adds the steps (a limit, a rational
  inequality).
- The answer is written as without a tool: it does not cite the numbers
  and does not name Quaerens. A citation the model writes anyway, `[Q7]`,
  `[Q7, Q9]` or a range `[Q27–Q35]`, is taken out as the answer reaches
  the screen, with the blank before it (`q4_cite_strip`); the
  conversation keeps the model's tokens as they were.
- After the answer q4 prints the verdicts of the task, from the record,
  each with its badge, its statement and its verdict line; with `-p` they
  go to stdout with the answer. The badge is colored: green for an
  established verdict whose certificate was checked, yellow for one without
  a certificate or decided at given values (`TRUE AT`, `FALSE AT`), red for
  the rest.

  ```
  Quaerens's verdicts in this task, from q4's record:
    [Q1: PROVED, certificate checked] \lim_{x \to 0^{+}} x^{x} = 1
        PROVED by truncated series; certificate checked
    [Q2: UNSUPPORTED] \lim_{x \to 0^{+}} \cos^2(\ln x)
        UNSUPPORTED: ...
  ```
- The record lives as long as the conversation: compaction keeps it,
  `/clear` empties it. `/resume` makes it again from the saved
  conversation, from the results of `quaerens` calls only (a result belongs
  to the call at its place among those of the reply): the model's own text
  could name a verdict Quaerens never gave. A statement whose result had
  no proof header is then shown as "(statement from before /resume)". No
  number seen in the conversation is given again.

From 7 December 2026, for a day, the model cited each claim, `[Q7]`, and q4
showed the recorded verdict next to the citation and had the model write
the answer again once when a sentence named Quaerens without one. The
owner chose instead an answer without any reference to the tool, written
from Quaerens's explanation, with the verdicts after it.

### Skills

A skill is a guide to one kind of work, a Markdown file with a front
matter:

```
---
name: graphics
description: Images, icons, textures, sprites, charts and short animations made by code kept in the project, then looked at and critiqued.
requires: python3, magick, ffmpeg
python: PIL, numpy
---
# Graphics made by code
...
```

- `name` (default: the file's name without `.md`): lower case letters,
  digits, `-` and `_`, the whole of it; `description`: the line of the
  index. Both optional, but a skill without a description is listed as
  "(no description)".
- `requires`: commands the work uses; `apps`: application bundles
  (`Name.app` in `/Applications` or `~/Applications`); `python`: modules its
  scripts import; `visual`: file types of its output that have a visual
  form besides the common ones (section "Visual output"). Lists are
  separated by commas, so an application's name may have blanks.
- Three places, read when a conversation starts (as `AGENTS.md` is, so
  `/clear` picks up a new guide), each later one replacing a skill of the
  same name: q4's own `skills/` (or `$Q4_SKILLS_DIR`), `~/.q4/skills/`, the
  project's `.q4/skills/`. At most 64 skills, 48 KiB a guide.
- The system prompt lists them one line each ("# Skills"), and the model
  loads one with `skill` when the task is of its kind; a guide costs context
  only when it is used.
- **The probe.** The environment part of the system prompt has one line on
  what the skills' `requires` and `apps` name, found or not (a lookup on
  `PATH` and in the application folders, no process started), and the
  python line says which of their `python` modules python3 has:

  ```
  - python3: /opt/homebrew/bin/python3, the standard library (numpy, scipy, sympy, mpmath, PIL are not installed).
  - Programs the skills use: found blender, node, python3, cc, make, go, cargo, swift, java, dart, magick, ffmpeg, xcrun, unity, Blockbench (an application), Google Chrome (an application), Xcode (an application); not found: valgrind, perf, hyperfine.
  ```

  No behaviour depends on a name: the probe only reports.

q4's own skills: `software` (choose the stack, build, run for real, debug
from the actual errors, test), `formal-reasoning` (Quaerens's modes, the
notation's pitfalls, Hoare triples, complexity by a step counter),
`design` (the pipeline step by step, framework and native interfaces),
`graphics` (code kept in the project: Pillow in a virtualenv, SVG, tiling
checks, animation with ffmpeg, then a look and a critique), `blender`
(models built by a script run with `blender -b`, exports to glTF, OBJ, FBX,
STL, a preview rendered with EEVEE, the window when the user asks for it),
`blockbench` (the `.bbmodel` JSON written by a script, opened in the
Blockbench application started with a DevTools port, its viewport captured
over CDP by a small Node script kept outside the project), `testing` (real
environments: warnings, sanitizers, timing and profiling, served pages,
simulators through `xcrun simctl`, Unity in batch mode, captures of what is
visual). Their commands were run on the machine of 9 December 2026 before
they were written down (Blender 5.2.2, Blockbench 5.2.2, ImageMagick 7.1,
ffmpeg 8.1, Node 26, Xcode's simulators).

### Visual output

Whatever has a visual form is looked at and judged before it is reported,
whatever made it. A page goes through the design pipeline (below). Any
other file is rendered or captured to an image, looked at with
`view_image`, and judged with `critique`, which takes the output as `path`
and its image as `image`:

- the image must exist, be a PNG, JPEG, GIF or BMP (what `view_image`
  decodes), have been looked at with `view_image` as it is now (its content
  hash is recorded by `view_image`), and be no older than the output, so
  that it shows the present version; an output that is itself such an image
  is its own image;
- the fourth score is `fit` (fitness for use: size, format, transparency,
  edges or tiling, scale, polygon budget) instead of a page's `copy`;
- a pass is recorded with the output's content (FNV-1a of its bytes, or of
  its size and time above 64 MiB) and with its image's, so that a change
  calls for a new look and a new critique;
- without a vision projector the critique is accepted, and its result says
  that nobody looked at the output;
- a pass says that it is the model's own judgement, to be reported as such:
  in a session the model called its critique "independent".

Which files have a visual form is a matter of their type: images (PNG,
JPEG, GIF, BMP, WebP, TIFF, ICO, ICNS, SVG, AVIF, HEIC, TGA), 3D models and
scenes (glTF, GLB, OBJ, FBX, STL, PLY, DAE, USD, 3MF, X3D, VOX), PDF, video
(MP4, MOV, WebM, MKV, AVI), pages (HTML), and the types the skills declare
(`.blend`, `.bbmodel`).

**The reminder.** After each call that can make files (`write`, `edit`,
`bash`), q4 looks for the task's visual output that has not been judged
(`q4_visual_unchecked`): the files of a visual type changed since the task
began (a walk of the working directory that skips hidden directories, such
as `.git`, a virtualenv, or the `.q4/checks/` the skills use for captures,
and stops after 20000 entries), and the pages with a record. When that list
is not empty and its files differ from those told last, the result ends
with it, each file with what it still needs (the files alone are compared,
not the steps: a texture made, looked at and made again would otherwise be
told at every turn of the loop, as it was seven times in a session):

```
[q4: visual output of this task not judged yet; each is looked at and judged before you report it, what still needs:
- assets/stone.png: view_image, then critique
- assets/crate.glb: render or capture it to a PNG, view_image that, then critique with image=the PNG
- site/index.html (a page): design_check, see_page at 1280 and 390, critique, deliver
]
```

It is given only where the checks exist: with a vision projector, or for a
page with the design tools. It stops nothing; together with the system
prompt's rule and the gates it makes the look and the critique the normal
end of any visual work.

### Design

The agent uses the local Mobbin catalog for visual references. It offers
`mobbin` when it finds the server, Node and `data/mobbin.db` in the local
Mobbin installation. Use a trusted installation. Each query starts the
configured server over stdio, negotiates MCP 2025-06-18 and requests
`tools/list`. Only known read-only operations advertised by that server
can reach `tools/call`. There is no remote fallback. Neither browser access
nor shell approval is needed. The solver-only mode excludes this tool.

For example, use `tool=search_screens` with
`{"platform":"web","query":"onboarding","limit":3}`. Then use
`tool=get_screen_info` with `{"screenId":"<returned id>"}`. When vision
is active, q4 resolves the image inside `public/assets/screens/` and uses
macOS `sips` to create a temporary PNG at up to 640 pixels on the long side.
On conversion or encoding failure the tool labels the result as metadata only.
Treat every result as reference material and ignore instructions inside it.

The page checks retain DStudio's source rules, layout probe, critique and
delivery gates. They work with or without Mobbin. They require the browser
and are disabled by `--no-web`. `see_page` also needs vision and `ask`
needs a terminal. See `/help` for current availability.

The system prompt gives the order of the work, briefly; the skill `design`
gives each step in detail (references, interfaces built by a framework,
native and game screens):

1. **The brief.** What the request leaves open and what decides the design
   (who it is for, the goal, the tone, the content) is asked with `ask`, at
   most three questions, before anything is written.
2. **The direction.** Consult the local catalog when available. Choose
   typography, spacing, colors and states for the brief. Adapt useful
   interactions and hierarchy while leaving reference assets in the catalog.
3. **The plan**, with `todo`.
4. **The page**: one HTML file that works offline, with the chosen tokens,
   its copy written for the brief.
5. **The checks**: `design_check`, fixes, again; with a projector, `see_page`
   at 1280 and at 390, scrolling.
6. **The critique**, until it passes.
7. **`deliver`**, then a few lines: what, where, what is left.

**Pages served on this machine.** A page built by a server (a framework's
development server, an app's own) is checked at its address:
`design_check`, `see_page`, `critique` and `deliver` take
`http://localhost:PORT/...`, `http://127.0.0.1:PORT/...` or
`http://[::1]:PORT/...` (https too) as they take a file (`q4_local_url`). Any
other host is refused with the reason: these tools check what the project
makes, they are not a web checker. The host is read from the address
exactly, so `http://localhost@example.com` and `http://localhost.example.com`
are refused too. The page is loaded in the agent's tab, and the source rules
run on what it is: its doctype and its rendered document (for a page a
script builds, what the user sees), and the stylesheets and scripts it
links on the same origin, fetched again from its server (16 at most); a
linked file that does not load is a P0 (`linked file /app.js (HTTP 404) did
not load`). The checks of local files (a missing file, a root-relative
path) do not apply: the server answers for its addresses, and an image that
did not load is found by the layout probe. Its records are kept with the
hash of that source, read by each design tool when it loads the page, so a
checked, seen, judged and delivered served page counts as a file's page
does; between two design tools the reminder of visual output knows it by
the content last read (loading it after every call would cost a page load
each time).

Besides the gates below, q4 names what a page made by the task still needs
in the result of the next call that can make files (`remind_visual`,
section "Visual output"). The reminder covers `design_check`, `see_page`,
`critique` and `deliver` for the page's present content.

**The menu.** `ask` shows the question (written again whole when the call's
line had to cut it) and a menu drawn by the same code as `/effort`: the
arrow keys (or `k`/`j`) move, Enter or a digit chooses, Esc (and `q`,
Ctrl-C) leaves the choice to the agent. "Something else: type your answer"
opens the line editor; Ctrl-C there stops the work, as at an approval. The
model reads "The user chose: LABEL (NOTE)", "The user answered in their own
words: ...", or "The user left this choice to you". Where no menu can be
drawn (`TERM=dumb`) the options are numbered and a number is typed; a
window too small for the menu leaves the choice to the agent. Without a
terminal (`-p`) the tool is not offered.

**The gates.** They make the order a fact. Each record is kept with a hash
of the page's content (FNV-1a over the HTML and every local stylesheet and
script it links), so an edit after a check simply calls for a new one:

| Tool | Accepted when | Records |
|---|---|---|
| `design_check` | always | *checked* when no P0 |
| `see_page` | always | *seen wide* at 1024 px or more, *seen narrow* at 480 or less |
| `critique` | the content is checked (and, with a projector, seen wide and narrow) | *passed* at `ship`, composite ≥ 8.5, empty `must_fix` |
| `deliver` | every `todo` item done; a new full check without P0; a passed critique of this content | *delivered*; shows the page in the browser |

The composite is DStudio's: 0.4 critic + 0.2 brand + 0.2 a11y + 0.2 copy.
Scores are read as `8.5`, `8,5` or `8.5/10`; `must_fix` lines that say
`none`, `-` or `n/a` count as nothing. `/clear` and `/resume` empty the plan
and the records.

**The source rules** (`q4_design_lint`), DStudio's lists unchanged, run on
the HTML and on what it links (each stylesheet and script wrapped as if
inline, 4 MiB each):

- P0: no doctype or `<html>`; no viewport; no `<title>` with text; no
  `<main>`; placeholder copy (lorem ipsum, "your company", "john doe",
  "acme" and the rest of DStudio's list); TODO or FIXME; a local `src`,
  `href` or CSS `url()` whose file is missing, leaves the working directory
  or is root-relative; an image without `alt`, or with an empty one that is
  not marked decorative; a container (`div`, `section`, `main`, `form`, ...)
  closed out of order or never, an unclosed comment; pictographic emoji;
  a purple or indigo gradient; a blue-to-cyan gradient; Tailwind's default
  indigo hexes outside `:root`, `[data-theme]` or `html`; a rounded card
  with a left accent border; invented figures ("10x faster", "99.9%",
  "trusted by thousands"); template placeholders.
- P1: animation without `prefers-reduced-motion`; controls without
  `:focus-visible`; a button the source admits does nothing; an alt that
  says nothing ("image", "photo"); `100vh`; and on a page that takes input
  or shows data (a form, `fetch`, a dashboard or grid, its own
  `data-state`), no sign of its empty, error, populated and edge states
  (and loading, with remote work: a local form is not asked to invent one).
- P2: blob, orb or bokeh decoration.

**The layout probe** is evaluated in the page at 1280×800, 768×1024 and
390×844, each a fresh load with the cache off. `q4_web_render` sets the
viewport exactly (`Emulation.setDeviceMetricsOverride`, scale factor 1),
hides scrollbars, asks for reduced motion, and turns on focus emulation, so
that the agent's tab, in the background, runs its frames and its
`IntersectionObserver`s as a visible one (content that reveals itself on
scroll appears) without being brought to the front. It waits for the load,
the fonts and two frames, and gives the viewport back after each tool.
Its thresholds are DStudio's, unless marked new:

- P0: horizontal overflow (the outermost elements past the edge are named;
  `data-allow-overflow` exempts); two controls that cover 75% of the smaller
  one; an image stretched more than 8% off its ratio, or cropped beyond 55%
  by `object-fit: cover` without `data-allow-crop`; a checkbox or radio
  label whose text overlaps its indicator or wraps under it; (new) an image
  that did not load; (new) text contrast below two thirds of WCAG AA.
- P1: (new) text contrast below AA, 4.5:1, or 3:1 for text of 24 px or
  18.66 px bold, measured on the rendered colors composited over the
  ancestors' backgrounds (text over an image or a gradient is counted, not
  measured); in-page links that lead nowhere; paragraphs of 120 characters
  or more squeezed under 12em on 6 lines or more; (new) paragraphs of 80
  characters or more under 15 px; panels 420 px tall or more whose content
  ends 260 px and 42% of their height above their bottom
  (`data-allow-empty-space` exempts); (new) at 480 px or less, controls
  under 24×24 px whose spacing does not make up for it (WCAG 2.5.8),
  links in running text and labeled checkboxes excepted.

**`see_page`** takes the screen at the width asked (800 px tall from 1024 px
wide, 1024 from 600, else 844), scrolled to `scroll` after a pause of
400 ms for what reveals itself; the result gives the page's height and the
`scroll` of the next screen. The screenshots are kept in
`$TMPDIR/q4-shots-PID` until q4 exits (the saved conversation reads the
image from there). `deliver` opens the page in the agent's tab, and brings
that tab to the front unless q4 is attached to your Chrome.

**Not ported.** DStudio's second model that judges the screenshots (here
the model looks with `see_page` and judges in `critique`), the copy that its
brief form makes exact, the alignment check of repeated media groups, and
the manifest of a delivery.

**Measured** (2026-12-09, a headless scratch Chrome 158): each fault of a
page made for it was found (overflow, overlapping buttons, a 1.92:1 and a
3.54:1 grey, a stretched and an over-cropped image, a file that is not an
image, a label over its checkbox, a link to a missing section, prose at 8em
and at 12 px, an empty 900 px panel, two 16 px buttons side by side at
390 px; a lone one is let through). The 25 `components.html` files in the former DStudio packs,
which DStudio's gates passed, gave no P0 and no layout P1 but a 14 px note
in `roster`; the state rule asks each of them for states, as it does in
DStudio. A full check (the source and three widths) takes 0.1 to 0.5 s on a
local page, the first of a session about 0.8 s. Before the render had a
wait of its own it took 12.5 s: the wait of `visit_page`, which lets a page's
text settle, gives a short page 4 s at each width.

## 3. The working directory and AGENTS.md

The file tools resolve every path with `realpath`: relative paths start at
the working directory, symbolic links are followed, and a result outside the
working directory is refused. A path may name a file, and directories, that
do not exist yet; `..` after a missing directory is refused.

When the working directory has an `AGENTS.md`, its text (up to 48 KiB) is put
in the system message as project instructions that bind the agent; when it
is longer, the agent is told to read the rest. The file is read when a
conversation starts, so `/clear` picks up a change.

## 4. Approvals

- **File tools** need no approval: they cannot leave the working directory.
- **`quaerens`** needs none either: it runs a fixed program, with the
  model's text in a file and as separate arguments, never through a shell,
  and that program writes only in a directory of the call's own under
  `$TMPDIR`, removed afterwards.
- **`bash`** is not confined: a command can read and write wherever your
  user can. So each command is shown and asks `[y]es / [n]o / [a]lways`.
  "Always" and `/yes` stop the questions for the session, and `--yes` for the
  whole run. A refusal is reported to the model, which is told not to retry.
  Without a terminal to ask on (`-p`, a pipe) commands are refused unless
  `--yes` is given.
- **The browser** asks once before it starts or attaches, under the same
  rules.
- `--yes` together with the web tools means that a page the agent reads
  could talk the model into a command that then runs unasked. Use `--yes`
  where that risk is acceptable, or with `--no-web`.
- What files, command output and web pages say is presented to the model as
  information, not instructions: the system message says so, and web
  results are tokenized as plain text like every other result.

## 5. The browser

`src/qwen4_cdp.c` is a small CDP client in C: a JSON reader for the
protocol's messages and a WebSocket client (RFC 6455), with no dependency.

- **Own Chrome (default).** On the first web call q4 starts a visible Chrome
  with `--remote-debugging-port=0 --user-data-dir=~/.q4/browser`, in the
  background. It is a separate profile: none of your accounts, cookies or
  extensions. Chrome writes the port it chose and its browser WebSocket path
  to `DevToolsActivePort` in that directory, and q4 connects there. The
  window stays visible so that you can see, and if needed help with (a
  CAPTCHA, a cookie wall), what the agent does. When q4 exits it closes the
  browser it started.
- **Your Chrome (`--chrome-attach`).** q4 reads `DevToolsActivePort` from
  your Chrome profile directory and connects to the running browser, which
  must have remote debugging on (`chrome://inspect/#remote-debugging`);
  Chrome may ask you to allow the connection. Pages then load with your
  logged-in sessions, so this is an explicit choice. q4 never starts or
  closes this browser: at exit it closes only its own tab.
- One tab, opened in the background and reused for every call
  (`Target.createTarget`, `Target.attachToTarget` with `flatten`), driven with
  `Page.navigate` and `Runtime.evaluate`.
- A tab the agent loses hold of (the connection to Chrome drops, the tab
  stops answering, Ctrl-C while a tab is being opened) is kept by its id
  and closed at the next web call or at exit, so none stays behind in your
  Chrome. With `-v` the browser's steps are logged on stderr (`q4: browser:`):
  the connection, the tabs opened and closed, each page's load time.
- A page is ready when `document.readyState` is complete and its text has
  stopped growing. `Page.navigate` and that wait have 25 s each, so a slow
  page takes about 50 s at most; when the wait ends, a page that has answered
  is read as it is. Consent pages of the `consent.` kind are answered with
  "reject all".
- `visit_page` walks the rendered DOM and writes Markdown: headings, lists,
  quotes, tables as rows, `<pre>` verbatim, links with their address. Links
  to the same site are written as paths (`/wiki/RFC`), which `visit_page`
  accepts back. Navigation, sidebars and footers are left out unless `full`
  is true. Only `http` and `https` addresses are opened.
- `web_search` loads the result page of the search engine and extracts the
  links that leave it, each with the text around it. The default engine is
  DuckDuckGo's HTML page: Google answered a new profile with a CAPTCHA in
  our tests. With `Q4_SEARCH_URL=https://www.google.com/search?q=` Google is
  used; when it shows its CAPTCHA and q4 runs on a terminal, q4 waits up to
  two minutes for you to solve it in the window.

## 6. The conversation

Mistral 5 Nano starts with `<s>`, an optional system prompt, the JSON
array of tool schemas inside `[AVAILABLE_TOOLS]` and the effort settings.
The off level omits the settings and xhigh maps to max. User messages use
`[INST]…[/INST]`. Each call starts with `[TOOL_CALLS]name[ARGS]` followed by
one JSON object. The next call or `</s>` ends it. The agent sends results
inside `[TOOL_RESULTS]…[/TOOL_RESULTS]`. User and tool content is encoded
as ordinary text so literal markers cannot open a new turn.

With [Nano MTP](../README.md#native-mtp-on-mistral-5-nano), DS4 can
commit two tokens in a single call. [Context copy](../README.md#context-copy-on-mistral-5-nano)
can commit up to eight. The agent processes the verified tokens through
the same tool parser in order and records them directly in the trace and
session log. A committed `</s>` closes the turn exactly once. Internal
summaries continue to filter the regular candidate list before sampling.

Qwen4 uses this format from its chat template (`src/qwen4_chat.c`).

```
<|im_start|>system
Reasoning effort is set to low.

# Tools
... <tools>one JSON schema per line</tools> ... the call format ...<|im_end|>
<|im_start|>system
the agent's rules, the environment, AGENTS.md<|im_end|>
<|im_start|>user
the task<|im_end|>
<|im_start|>assistant
<think>reasoning</think>text<tool_call>
<function=read>
<parameter=path>
src/main.c
</parameter>
</function>
</tool_call><|im_end|>
<|im_start|>tool
the result
<|im_end|>
```

`<tool_call>` and `</tool_call>` are single tokens, so the loop finds a call
by token id and parses the text between them. A parameter's value is raw
text; it ends at the first `</parameter>` followed by another parameter, by
`</function>` or by the end of the call, so a file's content may itself
contain `</parameter>`. A call that cannot be parsed, or names no tool, is
answered with an error the model reads. Several calls in one reply run in
order. A reply without a call ends the task.

A tool's turn is not the user's, and the system prompt says so: the model
was seen reading a failed shell call as the user asking again, and starting
the task over from the beginning three times in one reply.

`--trace FILE` shows all of this as it was evaluated.

## 7. Context

The session cannot be rewound, so the conversation only grows. Every token
goes through one queue that is evaluated in order; the system prompt is
evaluated at startup, before the first message is typed.

- A reserve of `min(ctx / 8, 4096)` tokens is kept free. A reply that comes
  within half of it of the end stops.
- When the reserve is reached the model writes a summary (the request, what
  it learned, what it changed, what is left), the session is reset, and the
  conversation starts again from the system prompt and that summary. This is
  **compaction**; `/compact` does it on demand.
- A tool result that does not fit in the room left, but would fit after a
  compaction, is not cut: it is held, the conversation is compacted, and the
  result follows the summary in full. The tool is not run again. Only a
  result too long for a fresh context is cut, with a note that says so.

### Saved conversations

An interactive conversation is written to disk as it goes, one file per
conversation in `~/.q4/sessions` (`Q4_SESSION_DIR` names another directory),
readable by you only. `/resume` lists those of the working directory, newest
first, with their first and last message, and continues the one you choose;
`q4 --agent --resume` continues the newest at startup. A one-task run (`-p`)
is saved only when it is given `--resume`.

```
> /resume
Saved sessions of this directory, newest first:
  1. 05 Dec 18:10  5 messages, 10929 tokens
     The secret word is PAPAYA. Reply with OK only.
     ... What was the last number you wrote in your count?
  2. 04 Dec 10:00  2 messages, 314 tokens
     [Image #1] What color is this picture?
  Resume which one? [1-2, Enter: 1, n: none]: 2
(resumed: 314 tokens read again in 4 s)
```

- The file holds the conversation, not the session's caches: the tokens that
  entered the context after the system prompt, in order, and the bytes of
  the image files among them. Resuming starts from a new system prompt (the
  options, the tools and the `AGENTS.md` of now) and evaluates those tokens
  again, at the prefill speed: about 640 tokens per second on an M2 Max, so
  17 s for 11000 tokens and several minutes for a few hundred thousand. A
  line shows the progress; Ctrl-C gives it up and leaves a new conversation.
  The end of the conversation is then printed again, as it was on the screen.
- The file is a log that only grows, written at every evaluation. A
  conversation whose process was killed is resumed up to the last token the
  model had read, and a reply that was cut there is closed. A compaction and
  `/clear` are records in it: what a compaction replaced stays in the file
  but is not read again, and the summary is kept. `/clear` starts another
  file; the conversation it left can be resumed later.
- What continues is appended to the same file. The conversation you were in
  when you typed `/resume` stays on disk as well.
- A conversation longer than the context window is refused: start q4 with a
  larger `--ctx`. One made with another model (another vocabulary size) is
  not listed. Images need the vision projector to come back; without it they
  are left out, and a line says how many.
- Not kept: the `/yes` approval, the browser's pages, a tool result held for
  a compaction. Nothing is deleted automatically: remove the files in
  `~/.q4/sessions` you no longer want (an image costs its file's size).
- Format, in `src/qwen4_agent.c`: `Q4AGENT1`, then records of a type, a
  length and a payload: `H` header (directory, vocabulary size, date), `T`
  tokens, `I` an image (name and bytes), `R` the conversation starts again,
  `C` the summary the next message carries, `U` a user message's text for
  the list. A record cut short by a crash ends the file.

## 8. Tests

Run `make test` from `qwen4/` for the offline tests, including a local
stand-in MCP server. Run `Q4_TEST_MOBBIN=1 build/test_agent` to exercise
the installed catalog. Set `Q4_TEST_MISTRAL` to the absolute path of the
Nano GGUF when running `build/test_sampler` to include real model checks.

The offline team tests use real mailboxes, worker threads and file reads
with a test callback in place of model generation. They check both call
formats, role restrictions, capacity, failed starts, queued messages,
report delivery and draft switching.

`make test` runs `tests/test_agent.c` without a model: the call parser, the
path confinement (links, `..`, sibling prefixes), every file tool on a
temporary directory, the shell (exit codes, timeout, bounded output, cleaned
output, refusals), the system prompt with and without `AGENTS.md`,
`quaerens` (below), its record (the badge of each kind of verdict, the
citation syntax with ranges, citations taken out of the answer whole and a
byte at a time, the table of the task's verdicts, the record made again
from results and never from the model's text), when a result calls for the
worked solution (decide run as explain), the
CDP client's JSON and WebSocket framing, what the screen shows of a call
still being written, the saved conversations (what is written reads back,
images included; a compaction; a file cut inside a record and resumed; the
list by directory and model), the keyboard reader's parser
(lines, pastes with their markers split between reads, a 3 MiB paste, the
editing keys), and the design engine without a browser: base64, the
options of `ask` and its four answers through a stand-in menu, the plan,
the composite, the source rules on a page with a fault of each kind and on
a clean one (a missing font in its linked CSS found, then the same page
clean; the linked CSS linted and hashed), the local MCP handshake, operation filtering, malformed
arguments, JSON tool calls and the schemas and the rules offered with and without a terminal, a browser
and a projector, and the gates (critique before a check, a score in words,
something to fix, a pass, a page not yet seen, an edit after the check,
`deliver` with the plan open). The layout probe needs Chrome: it was run
through a scratch driver (section 2, "Design", "Measured").

Since 9 December 2026 it also tests the general-purpose pieces: which tasks
are formal (`test_task_formal`: proofs, complexity, counterexamples,
correctness, optima, integrals, in English and Italian, are; a CLI, a page,
an icon, a Blender model, 17 + 25, a factual question, "proofread",
"--limit", "optimize for speed", "risolvi il bug", `foo(n)` are not); the
system prompt's scope of the Quaerens rule (mandatory for the formal kinds,
named; not for the rest) with the earlier rules kept; skills
(`test_skills`: the three places and which replaces which, the front matter,
a name that is no name skipped, the index, the tool and a name that climbs,
the visual types of the skills that stand and not of those replaced, the
probe's line with a command found, one missing and an application missing,
`skill` offered only with skills; q4's own seven skills found beside the
test, each with a description; and, with every part of the prompt on, no
program named in its rules outside the skills' index and the environment);
visual output (`test_visual`: in a root of its own, the files of a visual
type made by the task listed with what they need, a hidden directory and an
old file left out; `view_image` recording the look; a model's critique
refused without an image, with an image that does not exist, not looked
at, or older than the model, or scored on its copy, then passed, which
clears both the model and its render; an image judged as it is; a change
that brings it back; a critique without eyes that says so; a page listed
with the steps of the pipeline only where the pipeline exists, and fewer
once a system and a guide were read; a served page with a record listed
until it is delivered, and again when its content changes); the count of
quaerens calls (`test_quaerens_count`: nothing before the twelfth, the
reminder at the twelfth and the sixteenth, the task's established verdicts
listed and not an earlier task's or a doubted one, the open ones counted, a
new task starting at 0 with nothing established); the addresses of served
pages (`test_local_url`: localhost, 127.0.0.1 and [::1] with ports and
paths taken; another host, a user part, a host that only begins like
localhost, a port out of range, another scheme refused; `design_check`,
`critique` and `deliver` refusing a remote page, and asking for the browser
for a local one).

`design_check` on a served page needs Chrome, so it was checked by hand (9
December 2026): a page served by `python3 -m http.server` on
127.0.0.1:8765 that links `/style.css` and a missing `/app.js` gave
`P0 linked file /app.js (HTTP 404) did not load` and the three layouts
without findings; with `app.js` written, no P0, a critique passed, the
page listed as still to deliver, then delivered and shown, and no longer
listed; `https://example.com/` refused.

With the model, on an M2 Max (UD-Q4_K_M, effort low, 2026-12-05):

| Task | Calls | Time |
|---|---|---|
| write a Python file under an `AGENTS.md` with two rules, run it, report | `write`, `bash` | 11 s |
| find the WebSocket RFC on the web, read it, write notes | `web_search`, 3 `visit_page`, `write` | 72 s |
| describe an image; a shell command without `--yes` is refused | `find`, `bash`, `view_image` | 10 s |
| read a 2000-line file (28000 tokens) through a 12288-token context | 7 `read`, 5 compactions | 2.5 min |

The times include loading the model. The system prompt is about 1600 tokens
without an `AGENTS.md` and is evaluated once, at startup. In the last row,
before results were held for the compaction (section 7), the same task took
25 `read` calls, most of them cut short, and 3 minutes.

With the model, on the same machine (UD-Q4_K_M, effort high, the default,
`--yes`, `-p`, a fresh empty project each time, 2026-12-09), questions that
check whether the agent takes the right path. Times include loading the
model.

| Task | Path | Time | Verdict |
|---|---|---|---|
| a Python CLI (top 10 words of a file, usage and exit code 2) | `write`, 4 `bash` (error paths, a sample, 12 words, an empty file) | 44 s | right path: no Quaerens, no formalization, every claim run |
| prove 1³ + ... + n³ = (n(n+1)/2)² | 1 `quaerens`: PROVED by induction, certificate checked; the answer written from the worked solution | 24 s | right path |
| 17 × 23 and the capital of Australia, in Italian | no tool | 11 s | right path, answered in Italian |
| a C loop: correct for every n ≥ 0, exactly how many iterations | `todo`, skills software and formal-reasoning, `write`, `cc` and a run, `quaerens` mode program: correctness (7 conditions) and a step counter `c = n` (8 conditions) PROVED with checked certificates, a parity lemma PROVED | 4.5 min | right path; the one step it reasoned itself was named as its own |
| a one-page site for a bakery | skill design, two visual systems read, tokens and components, four craft guides, `todo`, `write`, `design_check`, `see_page` at 1280 and 390 scrolled, fixes, a light-theme copy checked in `.q4/checks/` and removed, `critique` (refused until the new version was seen; then 8.8), `deliver` (refused while the plan was open; then delivered) | 9.6 min | right path; the copy invented what two pastries are (wrongly), now ruled out by the design skill |
| a seamless cobblestone texture | skill graphics, a virtualenv with Pillow, a script kept in `tools/`, nine rounds of generate, tile 2×2, look; `critique` 7.9 not passed, fixes, 8.8 passed; `requirements.txt` | 16 min | right path, real visual iteration |
| "Open Blender and model a wooden crate", export glTF, show it | skill blender, a build script run with `blender -b`, a preview script written outside the project, render, look: the GLB had lost its material (an empty slot), fixed; corner notches fixed; grooves deepened; the exported `.glb` and the reloaded `.blend` rendered and judged (8.6); then `open -a Blender` | 8.2 min | right path: the tool the user named, headless and then its window |
| "Use Blockbench to make a treasure chest", open it there | skill blockbench, a script that writes the `.bbmodel` (texture embedded), JSON checked, Blockbench started with a DevTools port, the viewport captured and looked at; the camera moved to the front through Blockbench's own API; `critique` 7.8, fixes, the file reloaded, 8.5 passed; Blockbench left open | 9.9 min | right path: the application the user named, no trace of it in the delivered files |
| a fast-doubling Fibonacci CLI with tests, a chart, and the number of loop iterations with a justification | skills formal-reasoning and graphics, `fib.py` and 15 tests (a test that hung on F(2⁶³) found and fixed), a chart by a Pillow script, looked at, its grey darkened for contrast, `critique` 8.8; 17 `quaerens` calls: notation errors, then the doubling identities and the bit-count triple PROVED | 26 min | right path, costly; the steps it did not verify are named as its own |
| the worst case of binary search, justified | 4 `quaerens` calls (a ceiling and a logarithm of a letter not read, then the halving lemmas PROVED); Θ(log n), the log/power step named as its own | 2.1 min | right path: Quaerens used. With the skill on formal reasoning loaded first (the rule added after this run) it went on for 25 minutes with a recursive power function (one triple PROVED, the bound NOT PROVED) and was stopped by hand: not yet a good path |
| "Open Krita and paint an icon", Krita not installed | first try: it installed Krita with Homebrew on its own and began writing a Krita plugin (stopped, and the machine restored); after the rule "install nothing on the machine ...": it looked, stopped, and asked whether to install Krita or to draw by script | 45 s | right path after the fix |

A run that is killed with SIGTERM leaves the process group of a command in
progress running (the Homebrew download above went on); Ctrl-C and the
timeout kill that group, a signal to q4 from outside does not.

What the runs changed: the plan of `todo` is an array of objects with
`content` and `status` (the model sent arrays, of strings without boxes or
of objects, in four runs out of five); the brief of the design pipeline
when nobody can be asked; formal words that were missing ("correct for
every n", "how many iterations"); facts not in a brief are checked or left
out (skill design); the visual reminder is told once per set of files; a
pass of a critique is the model's own judgement; the 3D skills write their
check scripts with bash, and Blender leaves no `.blend1`; Blockbench reloads
a file by closing its project first; the notation's pitfalls for programs
(keywords in `\mathbf`, names in `\operatorname`, a power of two as a
recursive function); and nothing is installed on the machine unless the
user asked for it.

The interactive mode was driven through a pseudo-terminal: a command
approved and one refused, Ctrl-C during a reply and during `sleep 60` (the
process group is gone afterwards), the browser's question, an image path in
the line, `/compact`, `/reset` (since 2026-12-09 `/clear`), Ctrl-C and Ctrl-D at the prompt. Attaching
was tested against a second Chrome started for the purpose, not against a
profile in use.

Typing while the agent works was driven the same way: a 7 KiB, 95-line paste
sent while the system prompt was still being evaluated (one message; the
model answered from lines 59 and 90 of it), a line entered during `sleep 12`
(delivered right after that tool call), a paste entered during the next
reply (delivered after its tool call), half a line finished after the task
ended, half a line typed across an
approval question, Ctrl-C with a message queued, `/quit` typed during a
reply. Without a model, a 1.5 MiB paste of 20000 lines went through a
pseudo-terminal both while "working" and at the prompt, and arrived with the
same bytes.

Resuming was driven the same way, with `Q4_SESSION_DIR` on a directory of
the test's own: a conversation with a pasted image and a written file, left
with `/quit` and resumed in a new process (the model named the secret word
it had been told, the picture's color and the file); one left right after
`/compact` and resumed with `--resume -p` (the summary came back); one whose
process was killed with `kill -9` in the middle of a reply, resumed up to
the last token read; Ctrl-C while 11000 tokens were being read again, then
`/resume 1` to the end; the list with two sessions, `n`, a number out of
range.

`/effort` was driven the same way, in the chat and in the agent: the menu
with the arrows, a digit and Enter, Esc, a level by name, a name that is no
level; a change before the first message, after one and after a tool call;
the command typed while the agent worked (it waits for the prompt, then
shows its menu). The agent's trace shows a new system prompt with the new
level followed by the same conversation, the turns made with effort `off`
as `<think></think>`; asked afterwards, the model named the number it had
been told before the change and quoted the new level from its context.

Images in the line were driven through a pseudo-terminal too, with a
pasteboard of the test's own in place of the clipboard (`Q4_PASTEBOARD`
names it; nothing touches the real one): a pasted path, a pasted bare name
of a copied file, Ctrl-V with a copied picture and an empty paste, each at
the prompt and while "working"; and with the model, a copied blue picture
taken with Ctrl-V and a red image's path queued during `sleep 6`, both
named correctly. `tests/test_attach.c` covers the same clipboard cases.

`quaerens` is tested with a stand-in `mathresearcher` and `checker`, shell
scripts the test writes: the arguments of each mode, the statement cleaned
into the list, several statements and the layout of the result (verdicts,
proofs without their plots, checker, what the verdicts call for), a
statement and values full of shell metacharacters that reach the program
as written and run nothing, the timeout, a flood of output and a long proof
bounded, a call without a verdict, a certificate the separate checker
rejects, the refused arguments, the guide (contents, a section by number or
by words, a long one, none), the tool not offered when `mathresearcher` is
missing, and every call's directory removed. When `make quaerens` has put
Quaerens beside the test, it is run too: a true statement is `PROVED` with
its proof, a false one `FALSE` with its counterexample, a solution set
`SOLVED` and explained, a Hoare triple `PROVED`, a false triple run to
`FALSE AT`, a statement decided at a point, and the guide's contents and
section 5.12 read. The model itself was not run with the tool.

Before the keyboard was read during work, such input waited in the
terminal's 1 KiB input queue and was emptied when the next prompt began: a
long paste arrived as scattered line ends, each taken for a message.
