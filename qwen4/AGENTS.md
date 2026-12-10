# AGENTS.md — q4, a C inference engine for Qwen4-35B-A3B

Read this file before changing anything in this repository. Everything in this
repository (code, comments, documentation, commit messages) is written in
English.

## Hard rules

1. **No C++.** Engine sources are C11 only (`src/*.c`, `src/*.h`, `tools/*.c`,
   `tests/*.c`). Do not add `.cpp`, `.cc`, `.cxx`, `.hpp`, `.mm` files, `extern "C"`
   blocks, or any C++ feature to our code, and do not compile our sources with
   a C++ compiler. The build compiles our code with `cc -std=c11`.
2. **GGML and GGUF are consumed only through their C headers** (`ggml.h`,
   `ggml-backend.h`, `ggml-cpu.h`, `ggml-metal.h`, `gguf.h`). The vendored
   library in `third_party/ggml` is third-party code: it is built as shared
   libraries by its own CMake, so its internal C++/Objective-C/Metal stays
   inside `libggml*.dylib`. Changes to it are allowed only for Metal kernel
   performance (the user's decision of 2026-12-04) and for when the Metal
   backend hands those kernels to the GPU (the user's request of 2026-12-05
   to cut the GPU's idle time between decode steps: patch 0009), and each
   one must:
   keep results bit-identical to the stock kernels (or carry a tolerance the
   user accepted), be switchable off at run time, live in a patch file under
   `third_party/ggml/patches/`, and be recorded in
   `third_party/ggml/VENDORED.txt` with its measurements.
3. **Exactness before speed.** An optimization is accepted only if greedy
   tokens are unchanged and the full-vocabulary logits match the previous
   build bit for bit (or, for a deliberate arithmetic change, within the
   tolerance recorded in `docs/OPTIMIZATIONS.md` together with the reason).
   The reference for correctness is llama.cpp at the commit recorded in
   `third_party/ggml/VENDORED.txt`, built in `ref/llama.cpp/build`.
   `tools/compare.sh` must pass: identical tokens, logits bit-identical to
   llama.cpp one token at a time with `GGML_METAL_FUSION_DISABLE=1`, the QSA
   path bit-identical with `--force-qsa`, perplexity within the error. With
   fusions on, the engines differ in the last bit (different fusion runs),
   and the router's near-ties amplify that over long texts: see
   `docs/OPTIMIZATIONS.md`, "Validation", before chasing such a difference.
4. **Measure, do not guess.** Speed claims need paired, alternating runs
   (ABBA order, at least 8 blocks, warm-up excluded) with `q4 --bench`, on an
   otherwise idle machine. Record every adopted and rejected idea, with
   numbers, in `docs/OPTIMIZATIONS.md`.
5. **Never commit model files** (`*.gguf`) or build output (`build/`).

## Layout

The engine is four C files and one header, each file a sequence of sections
(`/* ==== Title ==== */` followed by the section's design comment). New code
goes into the section it belongs to, or into a new section of the file it
belongs to; it does not get a file of its own.

| Path | Contents |
|---|---|
| `src/qwen4.h` | the interface between the four files, in sections in their order: bit tricks (Hacker's Delight: rounding, magic division, float keys, RNG), then what the engine, the chat, the agent and the browser offer the other files |
| `src/qwen4.c` | the engine: logging; the arena (Pointers in C, "Memory management"); GGUF parsing, mmap of the shards, hyperparameters, weight binding; n-gram table I/O (page-cache warmer, parallel row readers); the byte-level BPE tokenizer and Qwen4 pre-tokenizer, with its Unicode tables (generated, see `tools/gen_unicode.py`); the ggml graph of one forward pass, of layer 0 alone for the token that runs ahead, and of the MTP block that drafts a token; drafts copied from the context (the index of the context, the record of the drafts, the rule that decides how many a pass carries); the session (caches: attention KV, QSA indexer, DeltaNet, convolutions; host gathers; the first layer ahead of time; speculative decoding with the MTP block, `--mtp`, and with drafts copied from the context, `--copy`); sampling over the GPU top-k candidates; the vision projector (image decode, mtmd-identical preprocessing, ViT and merger) |
| `src/qwen4_chat.c` | the chat: the Qwen4 chat template (image markers, the tool-call layout, the reasoning effort levels `--effort`, `/effort`); the status bar on the terminal's last row (VT100 scrolling region), with the note the agent shows typed text in, and the arrow-key menu; image paths in a chat line, the linenoise fold that shows them as `[Image #N]`, the text Ctrl-V inserts; the macOS clipboard through `osascript` (no Objective-C); the command line (`main`, completion, chat REPL, agent entry, dumps, benchmark, perplexity), left out with `-DQ4_NO_MAIN` for the tests |
| `src/qwen4_agent.c` | the agent, general-purpose: the tool-call parser and the tools (files confined to the working directory, shell, the requirements kept with `todo`, the web and image tools' front ends, `quaerens` for Quaerens, the parent project's prover and solver, built beside q4 by `make quaerens`, mandatory for formal work only, and q4's record of its verdicts, shown after the answer; `ask`, a question answered from an arrow-key menu; the design engine of DStudio without its interface: the packs of `design/`, the source rules, the layout probe evaluated in the browser, the critique of any visual output and the gates of delivery; the skills of `skills/` and the probe of the programs they name; the schemas); the keyboard while it works (a reader thread, bracketed pastes taken whole, the queue of messages entered meanwhile); its conversations on disk (`~/.q4/sessions`, `/resume`); the loop and screen (system prompt with the working directory's `AGENTS.md`, replies, tool results, compaction) |
| `src/qwen4_cdp.c` | the agent's browser: a DevTools Protocol client (JSON, WebSocket), Chrome start-up and attach, search and page extraction, pages rendered at a given viewport for the design tools (screenshots, the probe) |
| `design/` | the design packs, copied from DStudio (see `design/VENDORED.txt`): 25 visual systems and 8 craft guides, read by the design tools |
| `skills/` | the agent's skills: Markdown guides to kinds of work (software, formal reasoning, design, graphics, Blender, Blockbench, testing), loaded on demand by the `skill` tool. Knowledge of particular programs lives here, never in the C code (docs/AGENT.md, section 2, "Skills") |
| `tools/llama_logits.c` | the oracle: llama.cpp's tokens, last-token logits and tensor traces |
| `tools/llama_mtmd.c` | the image oracle: libmtmd's token layout, image embeddings, logits and traces |
| `tools/compare.sh` | the validation run against the oracle (tokens, logits, QSA, perplexity), and of the first layer ahead of time against `--no-ahead` |
| `tools/compare_logits.c` | argmax, max abs difference, KL, top-10 overlap of two logit files |
| `tools/dispatch_bench.c` | Metal roofs: dispatch latency, bandwidth, per-shape mat-vec latency (`mv`, `sweep`), bitwise kernel check (`check`) |
| `tools/weight_budget.c` | weight bytes read per decode token, by tensor role |
| `tools/requant.c` | a copy of a GGUF with chosen tensors at another quantization type (optional: it changes the model's arithmetic, see `docs/OPTIMIZATIONS.md`, section 9) |
| `tools/ppl_diff.py` | two model files compared token by token, from `q4 --ppl TEXT --ppl-dump FILE` (paired difference of the perplexities, agreement of the top token) |
| `tools/cb_times.py`, `tools/metal_cb_timing.diff` | GPU busy and idle time per decode step, where the idle time goes (`timeline`), and each kernel's time in place, from Metal's command-buffer timestamps; the diff is a measurement aid for GGML, applied only while measuring |
| `tools/gen_unicode.py` | regenerates the Unicode tables in `src/qwen4.c`, between their BEGIN and END markers |
| `tests/` | unit tests (bits, sampler, n-gram gather, image sizing and resampling, chat attachments, the agent's tools and protocol pieces, the drafts copied from the context); `tests/prompts/` holds the validation prompts |
| `docs/OPTIMIZATIONS.md` | every adopted and rejected idea, with measurements |
| `docs/VISION.md` | image input: use, pipeline, validation against libmtmd |
| `docs/AGENT.md` | the agent: use, tools, the design engine, approvals, browser, conversation format, context management |
| `third_party/ggml` | vendored GGML (MIT); local changes in `patches/`, listed in `VENDORED.txt` |
| `third_party/linenoise` | vendored linenoise (BSD-2); local change in `patches/` (fold callback) |
| `third_party/stb` | vendored stb_image 2.34 (MIT or public domain), the decoder libmtmd uses |
| `ref/llama.cpp` | reference checkout used as the correctness oracle (not part of the build) |

## Code comments

Comments follow antirez, "Writing system software: code comments" (the
comments of Redis): a design comment at the top of every file and section
(how and why the code is built that way, and what was rejected); a function
comment before every function that is not obvious from its name, so that the
reader can treat it as a black box; why comments where the code is clear but
its reason is not; teacher comments for the domain (numerics, the model, the
protocols); checklist comments where a change must be repeated elsewhere;
guide comments that divide long functions into steps. No trivial comments
(the code said again), no debt comments (TODO, FIXME: write the design note
instead), no backup comments (old code commented out). In English.

## Model facts (from the GGUF, arch `qwen4exp`)

40 trunk layers + 1 MTP block (an attention layer with a MoE and a head mixer
of its own, `blk.40`; only a session with `--mtp` runs it). Layer `i` is Gated DeltaNet unless
`(i + 1) % 4 == 0`, which is gated GQA attention (16 Q heads, 2 KV heads,
head dim 256, partial IMRoPE over 64 dims, sections [11, 11, 10, 0],
theta 1e7) with a QSA block indexer (4 heads x 128, pooled keys over blocks of
4 tokens, budget 2048 tokens = 512 blocks + the unfinished tail). Residual is
4 hyper-connection streams (low rank 256). MoE: 256 experts, top 8, softmax
router with renormalized weights, plus one shared expert with a sigmoid gate.
Layer 1 adds the hashed n-gram embedding (PLE): 16 rows of a 160M x 128 table
per token, combined through a gated per-stream dot product and a dilated
causal convolution (kernel 4, dilation 3). Vocabulary 248320.

QSA selection is exactly dense causal attention while a token sees at most 512
complete blocks (context <= 2051 tokens); the engine uses plain dense attention
in that regime and switches to the indexer beyond it. On a batch it still
passes the reference's `n_kv_max` hint to flash attention, which selects
Metal's sparse kernel: without it the batch rounds differently from llama.cpp.

## Workflow

```sh
make                 # builds ggml (once) and the engine
make test            # unit tests, no model needed
./build/q4 -m MODEL.gguf -p "Hello"          # completion
./build/q4 -m MODEL.gguf --chat               # interactive chat
./build/q4 -m MODEL.gguf --agent --cwd DIR    # the agent in DIR (docs/AGENT.md)
./build/q4 -m MODEL.gguf --bench              # decode/prefill throughput
./build/q4 -m MODEL.gguf --ppl TEXT.txt       # perplexity (llama-perplexity's convention)
make tools oracle && tools/compare.sh MODEL.gguf [TEXT.txt]   # validation vs llama.cpp
```

## References

- Qwen4-35B-A3B model card, `Qwen/Qwen4-35B-A3B` on Hugging Face, and the Qwen
  tech report "On the Design of Qwen3.8-Next Architecture".
- llama.cpp `src/models/qwen4exp.cpp` (reference graph), `llama-memory-hybrid-idx.cpp`
  (QSA block bookkeeping).
- H. S. Warren, *Hacker's Delight*, 2nd ed.: ch. 2-3 (rounding, branch-free
  arithmetic), ch. 10 (division by invariant integers), ch. 17 (float tricks).
- T. Mailund, *Pointers in C Programming*, Apress 2021: memory management,
  arenas, `restrict`, opaque types, ownership.
- ds4 research lab (`~/Documents/ds4/research`): adopted optimizations and
  the measurement discipline summarized in `docs/OPTIMIZATIONS.md`. ds4's
  agent (`ds4_agent.c`, `ds4_web.c`, MIT) is the model for `src/qwen4_agent.c` and `src/qwen4_cdp.c`.
- DStudio (`~/Documents/dev/DStudio`, BSD 3-Clause): its design engine
  (`src/harness/design/ds4_design.c`: the source rules, the viewport probe,
  the critique and its gates) is the model for the design tools of
  `src/qwen4_agent.c`, and its packs are `design/`.
- *Metalworking: Apple Metal GPU Performance*: roofline method, dispatch and
  barrier costs, fusion, mat-vec tuning (cited by page in `docs/OPTIMIZATIONS.md`).
- G. H. Golub, C. F. Van Loan, *Matrix Computations*, 4th ed.: gaxpy and
  loop orderings (1.1, 1.5), rounding analysis (2.7), compact WY for the
  chunked DeltaNet recurrence (5.1).
